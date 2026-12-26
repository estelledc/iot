---
schema_version: '1.0'
id: watchdog-timer-system-reliability
title: 看门狗定时器与系统可靠性设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - bare-metal-state-machine-pattern
  - mcu-boot-process-secure-boot
tags:
  - 看门狗
  - WDT
  - 可靠性
  - 复位
  - 窗口看门狗
  - 嵌入式
  - 故障恢复
---

# 看门狗定时器与系统可靠性设计

部署在输电铁塔、地下管网或工业机柜里的物联网节点没有复位按键管理员，也没有 Linux 的进程级虚拟内存隔离。只要发生一次 I²C 传感器受静电干扰将 `SCL` 总线死拉为低电平（而驱动层写了无超时的 `while(BUSY)` 死等）、一次 RTOS 双互斥锁 `AB-BA` 死锁、或者一次强电磁脉冲（EFT/Surge）翻转了 SRAM 栈上的返回地址触发 `HardFault_Handler` 空循环，整台设备就会永久失联。

**看门狗定时器（Watchdog Timer, WDT）**是一套独立于 CPU 指令执行流的硬件递减计数复位电路：固件必须在规定时间区间内写入特定解锁键值（Refresh / Kick，“喂狗”）将其重载；一旦控制流卡死、饿死或跑飞脱离预期时序，计数器归零即刻拉低系统内部或外部复位线，强制硬件重启恢复受控初态。但现实中大量量产事故恰恰是因为“装了看门狗却在中断里盲喂”或“没算准内部低速 RC 振荡器的极端温漂导致高温天无故重启”。

---

## 1. 两类片上看门狗的硬件架构与精确超时公式

主流微控制器（以 STM32 系列为代表）同时内置两个时钟源与保护边界互补的看门狗外设：**独立看门狗（IWDG）**与**窗口看门狗（WWDG）**。

```
[独立看门狗 IWDG]  独立低速 RC 时钟 f_LSI (如 32 kHz, 与主晶振/PLL 完全解耦)
   f_LSI ──► 预分频器 P (4..256) ──► 12位递减计数器 (RLR: 0..4095) ──► 计至 0 触发系统硬复位
                                            ▲
                              写入键值 KR = 0xAAAA 重载 (启动后软件无法关闭!)

[窗口看门狗 WWDG]  系统总线时钟 f_PCLK1 (与主时钟同源，时序精度极高)
   f_PCLK1 ─► /4096 ─► /2^WDGTB ─► 7位递减计数器 T[6:0] (初值 T0 <= 0x7F)
                 ├── 若在 T[6:0] > W[6:0] 时过早喂狗 ───────► 立即触发复位 (防跑飞误喂!)
                 ├── 递减至 0x40 时 (若开启 EWI) ──────────► 触发早期唤醒中断做紧急安全关断
                 └── 递减跨越 0x40 -> 0x3F (T6 位清零) ────► 立即触发系统硬复位
```

### 1.1 IWDG 超时公式与 LSI 振荡器 $\pm 47\%$ 容差陷阱

IWDG 由专用低压供电域的片内低速 RC 振荡器（LSI）驱动，即使外部高速晶振（HSE）碎裂停振或 PLL 失锁，IWDG 依然能把芯片救回来。设预分频系数为 $P \in \{4, 8, 16, 32, 64, 128, 256\}$，12 位重载寄存器值为 $\text{RLR} \in [0, 4095]$，则真实超时时间为：

$$
T_{\text{IWDG}} = \frac{P \cdot (\text{RLR} + 1)}{f_{\text{LSI}}}
$$

**工程容差算例（极易踩坑！）**：
查阅 STM32F407 数据手册（DS8626, Electrical Characteristics — LSI oscillator），标称 $f_{\text{LSI,nom}} = 32\text{ kHz}$ 的无校准 RC 振荡器，在 $-40^\circ\text{C}\text{ 至 }105^\circ\text{C}$ 全温区及批次工艺离散下的真实范围宽达 **$[17\text{ kHz},\; 47\text{ kHz}]$**（即使新型 STM32G4/U5 也普遍有 $\pm 5\%\text{–}\pm 10\%$ 漂移）！
假设工程师按标称 $32\text{ kHz}$ 配置 $P = 64, \text{RLR} = 999$，以为超时是：

$$
T_{\text{nom}} = \frac{64 \times (999 + 1)}{32{,}000\text{ Hz}} = 2.000\text{ s}
$$

于是把守护任务的喂狗周期设为 $1.50\text{ s}$。结果到了夏季高温批次芯片上，实测 $f_{\text{LSI,max}} = 47\text{ kHz}$，实际硬件超时缩短到了：

$$
T_{\text{min}} = \frac{64 \times 1000}{47{,}000\text{ Hz}} \approx 1.362\text{ s} < 1.50\text{ s}
$$

系统还没来得及喂第一次狗就被直接复位！而在冬季低温下 $f_{\text{LSI,min}} = 17\text{ kHz}$，最坏故障恢复时间又会拉长到 $T_{\text{max}} = 64{,}000 / 17{,}000 \approx 3.765\text{ s}$。
**设计准则**：最大喂狗间隔 $T_{\text{feed,max}}$（含 RTOS 最大调度抖动）必须严格小于**按数据手册 $f_{\text{LSI,max}}$ 算出的最短超时 $T_{\text{min}}$ 的 $70\%$**（上例中喂狗周期必须 $\le 0.95\text{ s}$），或者在启动阶段利用高精度外部晶振通过定时器输入捕获现场实测校准当前芯片的 $f_{\text{LSI}}$。

### 1.2 WWDG 时间窗口精确计算

IWDG 无法防御一种恶性故障：**程序指针 PC 跑飞后恰好落入包含喂狗语句的小死循环里疯狂高速喂狗**。WWDG 引入上界窗口寄存器 `W[6:0]`（满足 $\text{0x40} \le W \le T_0 \le \text{0x7F}$）：计数器从初值 $T_0$ 开始递减，在计数高于 $W$ 的禁区提前喂狗、或跌破 `0x40` 到 `0x3F` 未喂狗，都会立即复位。

设 `APB1` 定时器时钟为 $f_{\text{PCLK1}}$，时基分频指数 $\text{WDGTB} \in \{0, 1, 2, 3\}$，单个递减节拍周期为 $t_{\text{wwdg}} = \frac{4096 \cdot 2^{\text{WDGTB}}}{f_{\text{PCLK1}}}$，则合法喂狗时间窗口 $[T_{\text{win,open}},\; T_{\text{timeout}}]$ 为：

$$
T_{\text{win,open}} = \frac{4096 \cdot 2^{\text{WDGTB}} \cdot (T_0 - W)}{f_{\text{PCLK1}}}, \qquad T_{\text{timeout}} = \frac{4096 \cdot 2^{\text{WDGTB}} \cdot (T_0 - \text{0x3F})}{f_{\text{PCLK1}}}
$$

**手算算例**：取 $f_{\text{PCLK1}} = 36\text{ MHz}$，$\text{WDGTB} = 3$（即 $2^3 = 8$），初值 $T_0 = \text{0x7F}$（$127$），窗口值 $W = \text{0x5F}$（$95$）：
- 单步节拍：$t_{\text{wwdg}} = \frac{4096 \times 8}{36 \times 10^6} \approx 0.91022\text{ ms}$；
- 最早允许喂狗时刻（减过 $127 - 95 = 32$ 步后打开窗口）：$T_{\text{win,open}} = 32 \times 0.91022\text{ ms} = 29.13\text{ ms}$；
- 最晚必须喂狗时刻（从 `0x7F` 跌至 `0x3F` 共 $127 - 63 = 64$ 步）：$T_{\text{timeout}} = 64 \times 0.91022\text{ ms} = 58.25\text{ ms}$；
- 早期唤醒中断（EWI，计至 `0x40` 触发）发生在 $63 \times 0.91022\text{ ms} = 57.34\text{ ms}$，留给 `WWDG_IRQHandler` 整整 **$0.91\text{ ms}$（约 3.2 万条指令周期）**把 PWM 推进器切断至高阻安全态并将故障码刷入备份寄存器！

---

## 2. RTOS 多任务监督架构（杜绝“中断盲喂”反模式）

在硬件定时器中断（`TIM_IRQHandler` 或 `SysTick_Handler`）里调用 `HAL_IWDG_Refresh()` 是嵌入式代码的头号反模式：只要 NVIC 中断控制器还在响应时钟节拍，哪怕所有业务线程全因互斥锁死锁而僵死，中断服务程序依然会准时把狗喂饱，令看门狗完全失效。

在 FreeRTOS / ThreadX / Zephyr 多任务系统中，正确做法是采用**事件位掩码（Bitmask Check-in）集中监督模式**：
1. 监督守护任务（Supervisor Task）通常设为**较低优先级**（这样一旦有某个高优先级任务陷入 `while(1)` 占满 100% CPU，低优先级守护任务因饿死拿不到 CPU，看门狗便能如实超时复位！）；或设为高优先级但严格汇总所有受控关键任务的心跳位；
2. 每个关键业务线程必须在完成一轮真实状态推进（而非空循环）后置位专属签到比特，守护任务仅当掩码**全员集齐**时才清除掩码并执行全系统唯一一次硬件喂狗：

```c
#include "FreeRTOS.h"
#include "event_groups.h"
#include "stm32l4xx_hal.h"

#define TASK_BIT_SENSOR   (1UL << 0)
#define TASK_BIT_CONTROL  (1UL << 1)
#define TASK_BIT_NET_TX   (1UL << 2)
#define ALL_WATCHED_BITS  (TASK_BIT_SENSOR | TASK_BIT_CONTROL | TASK_BIT_NET_TX)

static EventGroupHandle_t s_wdg_eg;
extern IWDG_HandleTypeDef hiwdg; /* 假设按 f_LSI_max 计算最短硬件超时为 1600 ms */

/* 各业务任务在完成一次完整业务闭环后调用 */
void wdg_task_checkin(EventBits_t task_bit) {
    xEventGroupSetBits(s_wdg_eg, task_bit);
}

/* 全系统唯一允许触碰 IWDG->KR 寄存器的监督线程 */
void watchdog_supervisor_task(void *arg) {
    (void)arg;
    for (;;) {
        /* 阻塞等待所有受控任务在 800 ms 内全员报到，到齐后原子清零标志位 */
        EventBits_t bits = xEventGroupWaitBits(
            s_wdg_eg,
            ALL_WATCHED_BITS,
            pdTRUE,             /* xClearOnExit: 集齐后清零开启下一轮考核 */
            pdTRUE,             /* xWaitForAllBits: 必须全员到齐 */
            pdMS_TO_TICKS(800)  /* 考核周期 < T_IWDG_min(1600ms) 的 50% */
        );

        if ((bits & ALL_WATCHED_BITS) == ALL_WATCHED_BITS) {
            HAL_IWDG_Refresh(&hiwdg);
        } else {
            /* 精准定位是哪几个任务超时卡死（未置位的比特即为死锁/饥饿线程） */
            EventBits_t hung_mask = (~bits) & ALL_WATCHED_BITS;
            rtc_backup_record_hung_tasks(hung_mask);
            /* 故意停止喂狗，等待硬件 IWDG 硬复位整个芯片与外设状态 */
            vTaskDelay(pdMS_TO_TICKS(5000));
        }
    }
}
```

> **长耗时阻塞操作的处理**：若网络升级任务擦写大片 Flash 或等待蜂窝模组驻网单步可能耗时 $8\text{ s}$，绝不能为了迁就它把全局看门狗超时拉大到 $15\text{ s}$，更不能在等待循环里无脑调 `checkin()`；应当把长操作拆分为状态机非阻塞步进，并绑定明确的最大步数上限（如最多允许连续 15 次“驻网中”状态签到，超限说明模组死锁，主动放弃签到触发硬件复位重初始化）。

---

## 3. 外部硬件监控芯片（Supervisor IC）与低功耗冲突解耦

### 3.1 什么时候片内 IWDG 救不了系统？

片内看门狗与 CPU 共享同一块硅衬底与电源引脚，在三种物理故障下存在共因失效（Common-Cause Failure）：
1. **电源缓降/毛刺闩锁（Latch-up / Brownout Hang）**：电池内阻在低温无线发射瞬间拉塌 $V_{\text{DD}}$ 到临界亚稳态电压，片上 BOR（欠压复位）阈值滞回不足或内部振荡器停摆，芯片卡在半死态不复位；
2. **外设死锁需硬断电**：挂在板上的外部蜂窝模组或 I²C 传感器内部状态机锁死，单靠 MCU 内部软硬复位（不切断外部芯片电源或外部 `nRST` 总线）无法让外设释放 `SDA/SCL`；
3. **IEC 61508 SIL 2/3 或车规功能安全要求**：标准强制要求监控单元具备与主控 MCU 物理隔离的独立时钟与独立电压基准。

因此工业与高可靠终端普遍外挂一颗微安级**电压监控 + 窗口/超时看门狗二合一芯片**（如 TI **TPS3823** / **TPS3851**、ADI **ADM6316**）：
- 静态电流低至 $0.8\text{–}15\text{ }\mu\text{A}$；
- `WDI` 引脚必须检测 **GPIO 边沿翻转（脉冲交替高低）**——即使 MCU 死机后该 GPIO 被锁死在高电平或低电平，外部看门狗都不会被欺骗，超时（如 $1.6\text{ s}$）后输出低有效 `RESET` 同时拉低 MCU `NRST` 与外设复位脚（甚至通过负载开关对故障传感器彻底断电重启）。

### 3.2 低功耗深度休眠（Stop / DeepSleep）与看门狗的矛盾

在电池供电传感器节点中，MCU 每次睡 $10\text{ 分钟}$ 才醒来采一次数据，而看门狗每 $2\text{ 秒}$ 就要喂一次——两者如何共存？工程上有三种确切解法：

| 解法 | 硬件机制 | 漏电与风险代价 |
|------|----------|----------------|
| **1. Option Byte 冻结片上 IWDG** | 烧录 STM32 选项字节 `FZ_IWDG_STOP = 0`，进入 `Stop` 模式瞬间硬件自动冻结 IWDG 计数，唤醒后自动恢复计时 | 零唤醒功耗损耗；代价是若唤醒源（如外部 RTC 中断配置遗漏）本身失灵，设备会永远睡死无法靠 IWDG 兜底 |
| **2. RTC 周期性短唤醒喂狗** | 保持 IWDG 在 `Stop` 下运行（设最大超时如 $26\text{ s}$），用超低功耗 RTC Wakeup Timer 每 $15\text{ s}$ 唤醒 MCU $50\text{ }\mu\text{s}$ 喂一次狗再立刻继续睡 | 能兜底一切休眠卡死；平均电流仅增加约 $\frac{50\text{ }\mu\text{s}}{15\text{ s}} \times 4\text{ mA} \approx 0.013\text{ }\mu\text{A}$，是无冻结功能芯片的标准方案 |
| **3. 带 `SET/EN` 门控引脚的外部看门狗** | 选用 TPS3850 等支持逻辑组合禁用或长周期扩展（睡眠态切至 $60\text{ s}+$ 超长窗口）的监控 IC | 需防止跑飞程序误写禁用引脚，通常要求特定解锁时序 |

---

## 4. 复位归因、崩溃现场留存与防无限重启风暴

看门狗把设备复位救活只是第一步；如果复位后不查死因、不记录崩溃前最后执行的指令地址（`PC`/`LR`），现场偶发 Bug 永远无法根除；更危险的是若服务端下发了一条触发空指针异常的畸形配置存入了 Flash，看门狗每次拉起系统都会再次读该配置崩溃，形成每秒一次的**无限重启风暴（Boot Loop）**迅速耗干电池或擦穿 Flash。

完整的闭环自愈固件必须在启动最早阶段读取复位标志寄存器（如 STM32 `RCC->CSR`）并维护跨软复位不清零的 **`.noinit` SRAM 段或备份域寄存器（`RTC->BKPxR`）**：

```c
#include <stdint.h>
#include "stm32l4xx.h"

#define CRASH_MAGIC       0x57444731UL /* "WDG1" */
#define SAFE_MODE_LIMIT   3U           /* 连续 3 次异常复位即切入最小安全模式 */

/* 放在链接脚本 .noinit 段：仅上电 POR 随机，IWDG/WWDG/Pin 软硬复位均原样保留 */
typedef struct {
    uint32_t magic;
    uint32_t boot_fail_streak; /* 连续未稳定运行即复位的次数 */
    uint32_t last_rcc_csr;     /* 上一次复位源标志位快照 */
    uint32_t fault_pc;         /* HardFault 压栈现场的异常指令地址 */
    uint32_t fault_lr;         /* 调用返回地址 */
    uint32_t hung_task_mask;   /* 守护任务记录的未签到线程掩码 */
} __attribute__((section(".noinit"))) crash_context_t;

static crash_context_t g_crash_ctx;

/* 在 HardFault 汇编入口提取发生异常时的栈指针 sp 后调用此 C 函数 */
void hardfault_capture_and_await_wdt(const uint32_t *stacked_frame) {
    g_crash_ctx.magic    = CRASH_MAGIC;
    g_crash_ctx.fault_pc = stacked_frame[6]; /* Cortex-M 硬件自动压栈第 7 字为 PC */
    g_crash_ctx.fault_lr = stacked_frame[5]; /* 第 6 字为 LR */
    __DSB();
    for (;;) { __NOP(); } /* 绝不喂狗，等待 IWDG 复位全片外设 */
}

/* main() 启动初期调用：区分冷启动与看门狗救援重启 */
bool boot_check_and_enter_safe_mode_if_needed(void) {
    uint32_t csr = RCC->CSR;
    RCC->CSR |= RCC_CSR_RMVF; /* 读取后必须显式写 RMVF 清零历史复位标志，否则下次会误判! */

    if ((csr & RCC_CSR_PORRSTF) || g_crash_ctx.magic != CRASH_MAGIC) {
        /* 首次上电复位：初始化 .noinit 账本 */
        g_crash_ctx.magic            = CRASH_MAGIC;
        g_crash_ctx.boot_fail_streak = 0;
        g_crash_ctx.fault_pc         = 0;
        g_crash_ctx.hung_task_mask   = 0;
    }

    if (csr & (RCC_CSR_IWDGRSTF | RCC_CSR_WWDGRSTF)) {
        g_crash_ctx.last_rcc_csr = csr;
        g_crash_ctx.boot_fail_streak++;
    }

    /* 若连续 3 次启动后未满 5 分钟又触发看门狗复位，拒绝加载业务配置，退守最小 OTA 安全固件态 */
    return (g_crash_ctx.boot_fail_streak >= SAFE_MODE_LIMIT);
}
```

当设备正常联网并连续稳定运行超过阈值（如 5 分钟）后，再将 `g_crash_ctx.boot_fail_streak` 清零，并把捕获到的 `fault_pc`、`fault_lr` 与 `hung_task_mask` 连同固件版本号作为一条不足 32 字节的遥测诊断帧上报云端——服务端只需运行一行 `arm-none-eabi-addr2line -e firmware.elf -f <fault_pc>`，即可直接定位到引发远程死机的那一行 C 源码。

---

## 5. 常见失效边界核查表

- **忘记写 `RCC_CSR_RMVF` 清除复位标志**：STM32 等芯片的看门狗复位标志位具有累积保持特性，如果不主动写清除位，哪怕之后是正常按键复位或软重启，`IWDGRSTF` 依然一直为 `1`，导致固件每次开机都误报看门狗事故并误入安全模式。
- **调试断点触发看门狗狂刷**：单步调试停在断点时 CPU 停止执行，若未在初始化中配置调试冻结位（如 `__HAL_DBGMCU_FREEZE_IWDG()` / `DBGMCU->APB1FZR1`），暂停超过 1 秒芯片就会自动硬复位断开 JTAG/SWD 会话。
- **Bootloader 开启了 IWDG 但 App 没接管（或重配分频太晚）**：硬件 IWDG 一旦在 Bootloader 中启动（或被硬件选项字节强制上电自启），跳转到 Application 后**无法关闭**；若 App 启动初期做大块 BSS 清零或外设校准前没有按兼容窗口喂狗，会在进 `main()` 前反复复位。

---

## 参考文献

1. STMicroelectronics. (2023). *AN4938: Smart Application Examples Based on STM32L4 Series Independent and Window Watchdogs*. Application Note.
2. STMicroelectronics. (2023). *DS8626: STM32F405xx / STM32F407xx Datasheet* (Section 5.3.10: Internal Low-Speed Oscillator LSI Electrical Characteristics) & *RM0090 Reference Manual* (Chapters 21–22: IWDG & WWDG).
3. Texas Instruments. (2015). *SLVS204E: TPS3820/3823/3824/3825/3828 Processor Supervisory Circuits Datasheet*.
4. IEC 61508-2:2010. *Functional Safety of Electrical/Electronic/Programmable Electronic Safety-Related Systems — Part 2: Requirements for E/E/PE Safety-Related Systems* (Annex A: Control of Failures — Program Sequence Monitoring / Watchdog Timers).
5. Yiu, J. (2013). *The Definitive Guide to ARM Cortex-M3 and Cortex-M4 Processors* (3rd ed., Chapter 12: Fault Exceptions and Fault Analysis). Newnes.
