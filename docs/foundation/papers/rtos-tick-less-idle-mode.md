---
schema_version: '1.0'
id: rtos-tick-less-idle-mode
title: RTOS Tickless空闲模式实现与功耗收益
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - rtos-power-management-framework
  - rtc-real-time-clock-design
tags:
  - Tickless
  - SysTick
  - 低功耗
  - FreeRTOS
  - Zephyr
  - 定时器
  - IoT
---
# RTOS Tickless空闲模式实现与功耗收益

## 1. 工程痛点：默认 SysTick 锁死深度休眠，自研 Tickless 却让时钟一天慢 38 分钟

标准抢占式 RTOS 依赖一个周期性硬件定时器（常为 $1000\text{ Hz}$，即每 $1\text{ ms}$ 触发一次）推动内核单调时间 `xTickCount`、检查阻塞超时链表并执行同优先级时间片轮转。在市电供电的网关上，每秒 1000 次中断微不足道；但在电池供电节点上，周期性 SysTick 会直接卡住低功耗咽喉，而在移植无滴答空闲模式（Tickless Idle）时，稍有不慎又会引入隐蔽的时钟漂移与死锁事故：

1. **内置 Cortex-M SysTick 既睡不深又睡不长**：
   很多开发者只在 `FreeRTOSConfig.h` 中加一行 `#define configUSE_TICKLESS_IDLE 1`，使用 FreeRTOS `port.c` 自带的默认 SysTick 实现，结果实测功耗只从 $8\text{ mA}$ 降到 $1.4\text{ mA}$，离目标 $3\ \mu\text{A}$ 差了近 500 倍。根本原因是 ARM Cortex-M 内核自带的 **SysTick 定时器由处理器主时钟（HCLK 或 HCLK/8）驱动**——一旦进入微安级 Stop 深度休眠模式，HCLK 被硬件切断，SysTick 当场停摆，永远叫不醒 CPU！此外，SysTick 是一个仅有 **24 位**的递减计数器（最大计数值 $2^{24}-1 = 16,777,215$），在 $80\text{ MHz}$ 主频下最长只能抑制 $\frac{16777215}{80 \times 10^6} \approx 209.7\text{ ms}$ 的滴答，每秒仍要无谓唤醒近 5 次。
2. **接管 32.768 kHz 低功耗定时器后，整除截断与停表盲区导致软件时钟每天漂移数十分钟**：
   为进入 Stop 模式，工程师改写 `configUSE_TICKLESS_IDLE = 2`，用外部 $32.768\text{ kHz}$ 晶振驱动的 16 位低功耗定时器（LPTIM / RTC）接管休眠计时。由于 $32768\text{ Hz} / 1000\text{ Hz} = 32.768$ 不是整数，工程师每次休眠前停掉 LPTIM、清零计数器重新装载，唤醒后再按整数 `elapsed_ticks = lptim_cnt / 33` 调 `vTaskStepTick()` 补偿时间。上线后发现系统单调时间一天竟慢了 **38 分钟**，导致基于 `xTaskGetTickCount()` 的 CoAP 重传窗口、TLS 会话票据过期判断和传感器整点对齐采样全面失灵！其罪魁祸首有两个：(a) 整数除 `33` 每次固定损失 $(33 - 32.768)/33 = 0.703\%$（一天慢 $10.1$ 分钟）外加每次提前被外部中断唤醒时丢弃余数脉冲；(b) LPTIM 跨异步低速时钟域同步启停寄存器每次需要 $2–3$ 个 $32.768\text{ kHz}$ 周期（$61–91.5\ \mu\text{s}$）的**停表盲区（Stopped-Timer Slippage）**，高频唤醒下误差雪球式累积。
3. **睡眠临界区误用 `BASEPRI` 或提前开中断，触发 Lost-Wakeup 永久睡死**：
   在“判断无就绪任务”与“执行 `WFI` 指令”之间的几微秒窗口内，如果开着全局中断，恰好一个按键或射频包外部中断触发并在 ISR 里唤醒了高优任务，ISR 退出回到 Idle 任务刚刚准备执行的那条 `WFI` 指令，CPU 随即沉睡，而那个本该立刻运行的射频任务直到几秒后下一次定时器到期才被迟滞执行（若无定时任务则永久死机）。

---

## 2. Tickless Idle 原子状态机与自由运行零累积漂移源码实现

### 2.1 内核进入与退出 Tickless 的原子时序协议（为何必须用 `PRIMASK`）

在 ARM Cortex-M 架构中，`PRIMASK` 寄存器（由 `cpsid i` / `__disable_irq()` 控制）有一条专门为低功耗设计的黄金硬件特性：**当 `PRIMASK = 1` 时，CPU 不会跳转进入任何可屏蔽中断的 ISR，但只要 NVIC 中有任何一个已使能的中断变为挂起态（Pending），`WFI` 指令会立即视为唤醒条件成立而顺畅向下放行（若原本在执行 `WFI` 前就已经挂起，`WFI` 等同于空操作 `NOP` 立即穿过）**！

反观 FreeRTOS 平时临界区使用的 `BASEPRI` 寄存器：被 `BASEPRI` 屏蔽的低优先级中断**连 `WFI` 都无法唤醒**！因此 Tickless 睡眠入口必须严格遵循以下 `PRIMASK` 原子序列：

```text
prvIdleTask 检测到预计空闲拍数 xExpectedIdleTime >= Threshold (如 >= 5 Ticks)
  │
  ├── 1. __disable_irq() (置位 PRIMASK = 1: 冻结 ISR 跳转，但保留全部中断对 WFI 的硬件唤醒权!)
  ├── 2. 调用 eTaskConfirmSleepModeStatus():
  │       ├── eAbortSleep: 刚才关中断前最后一纳秒已有 ISR 唤醒了新任务 -> __enable_irq() 立即放弃睡眠!
  │       ├── eStandardSleep: 存在定时到期点，最多只能睡 xExpectedIdleTime 拍
  │       └── eNoTasksWaitingTimeout: 所有任务无限期等待外部事件，可连睡定时器最大跨度
  ├── 3. 停周期 SysTick；在【永不停表自由运行】的 32.768 kHz LPTIM 上设目标比较值 CMP = base + delta
  ├── 4. 执行 DSB -> WFI -> ISB (进入 Stop2 微安深睡；无论是 LPTIM 匹配还是异步 GPIO 中断挂起均立即穿过 WFI)
  ├── 5. (仍在 PRIMASK = 1 下!) 读取自由运行 LPTIM 当前 CNT，用余数累加器无损折算已流逝 Tick 数 ΔT
  ├── 6. 钳位 ΔT <= xExpectedIdleTime，调用 vTaskStepTick(ΔT) 一步拨快内核时钟，重开 SysTick
  └── 7. __enable_irq() (清零 PRIMASK = 0: CPU 在这一条指令后立即跳入刚才叫醒 WFI 的外设 ISR!)
```

### 2.2 零停表盲区 + 零截断累积误差的 32.768 kHz 自由运行 C 源码

消除痛点二中“停表同步损耗”和“$32.768$ 非整数除截断误差”的终极工程解法是：
1. **LPTIM 上电初始化为 $0 \dots 65535$ 连续自由回绕模式（Continuous Free-Running Mode），运行期永远不写 `CR.ENABLE=0` 停表，也永远不清零 `CNT`**！设置唤醒闹钟只需写比较寄存器 `CMP = (anchor_cnt + wakeup_counts) & 0xFFFFU`；
2. 维护一个静态的 **Bresenham 亚滴答余数累加器** `s_subtick_rem`：因为 $1000\text{ Ticks} = 32768\text{ LSE pulses}$（约简最大公约数 $8$ 后等价于 **$125\text{ Ticks} = 4096\text{ LSE pulses}$**！用 $125$ 和移位 `>> 12` 甚至连除法器都省了且绝不溢出 32 位整数！），每次将未能凑满 1 个 Tick 的余数脉冲精确留给下一次计算，使百万次唤醒后的软件截断累积误差严格等于 **$0$**！

以下是基于 Cortex-M4 + 16 位 32.768 kHz 自由运行 LPTIM 的生产级 `vPortSuppressTicksAndSleep` 完整可编译实现：

```c
#include "FreeRTOS.h"
#include "task.h"
#include <stdint.h>

/* 硬件抽象接口：16 位 32.768 kHz 连续自由运行 LPTIM (0..0xFFFF 循环回绕，Stop2 下常开) */
#define LSE_FREQ_HZ          32768UL
/* 精确有理数约简: 1000 / 32768 = 125 / 4096 (即乘 125 右移 12 位，零浮点零整除损失!) */
#define TICK_NUMERATOR       125UL
#define TICK_DENOM_SHIFT     12U
#define TICK_DENOM_MASK      ((1UL << TICK_DENOM_SHIFT) - 1UL) /* 4095 */

/* 单次最大安全休眠 LSE 计数值：留出 2048 脉冲 (62.5 ms) 防回绕判歧余量 -> 单次最多睡 63487 脉冲 (~1937 ms) */
#define MAX_SUPPRESS_COUNTS  63487UL
#define MAX_SUPPRESS_TICKS   ((MAX_SUPPRESS_COUNTS * TICK_NUMERATOR) >> TICK_DENOM_SHIFT) /* 1937 Ticks */

extern uint16_t hal_lptim_read_cnt_sync(void); /* 连续两次读一致确保跨异步时钟域采样稳定 */
extern void     hal_lptim_set_cmp_irq(uint16_t cmp_val);
extern void     hal_lptim_disable_cmp_irq(void);
extern void     hal_pm_enter_stop2_wfi(void);  /* 配 SLEEPDEEP=1, 挂起外设, DSB+WFI+ISB, 恢复高速时钟 */
extern void     hal_systick_stop(void);
extern void     hal_systick_restart(void);

/* 跨休眠周期保持的时间锚点与亚滴答余数累加器 [0 .. 4095] */
static uint16_t s_anchor_lptim_cnt = 0U;
static uint32_t s_rem_acc          = 0U;
static uint8_t  s_anchor_inited    = 0U;

void vPortSuppressTicksAndSleep(TickType_t xExpectedIdleTime) {
    /* 1. 钳位单次休眠上限至 16 位 LPTIM 无回绕歧义跨度 (1937 ms) */
    if (xExpectedIdleTime > (TickType_t)MAX_SUPPRESS_TICKS) {
        xExpectedIdleTime = (TickType_t)MAX_SUPPRESS_TICKS;
    }

    /* 2. 使用 PRIMASK 冻结 ISR 入口，防止检查后至 WFI 前发生 Lost-Wakeup */
    __asm volatile ("cpsid i" ::: "memory");
    __asm volatile ("dsb"     ::: "memory");
    __asm volatile ("isb"     ::: "memory");

    if (eTaskConfirmSleepModeStatus() == eAbortSleep) {
        __asm volatile ("cpsie i" ::: "memory");
        return;
    }

    /* 3. 停止周期性 SysTick，同步自由运行 LPTIM 起点 */
    hal_systick_stop();
    uint16_t sleep_start_cnt = hal_lptim_read_cnt_sync();
    if (s_anchor_inited == 0U) {
        s_anchor_lptim_cnt = sleep_start_cnt;
        s_anchor_inited    = 1U;
    } else {
        /* 活跃期已由 SysTick 计过时间，推进 LPTIM 锚点对齐至本次睡前时刻 */
        s_anchor_lptim_cnt = sleep_start_cnt;
    }

    /* 4. 反算睡满 xExpectedIdleTime 所需的 LSE 脉冲数（扣除已攒下的余数 s_rem_acc 防止过睡）:
     *    需凑足 total_num = xExpectedIdleTime * 4096 - s_rem_acc，脉冲数 = ceil(total_num / 125) */
    uint32_t needed_num    = ((uint32_t)xExpectedIdleTime << TICK_DENOM_SHIFT) - s_rem_acc;
    uint32_t wakeup_counts = (needed_num + (TICK_NUMERATOR - 1UL)) / TICK_NUMERATOR;
    if (wakeup_counts < 2UL) { wakeup_counts = 2UL; } /* 至少前进 2 个 LSE 边沿确保比较匹配触发 */

    uint16_t target_cmp = (uint16_t)((sleep_start_cnt + (uint16_t)wakeup_counts) & 0xFFFFU);
    hal_lptim_set_cmp_irq(target_cmp);

    /* 5. 进入微安级 Stop2 深度睡眠（自由运行 LPTIM 从未停表！） */
    hal_pm_enter_stop2_wfi();

    /* 6. 唤醒后（仍在 PRIMASK = 1 下）立即读取当前 LPTIM 值计算真实流逝脉冲数 */
    uint16_t wake_cnt = hal_lptim_read_cnt_sync();
    hal_lptim_disable_cmp_irq();

    uint16_t delta_counts = (uint16_t)((wake_cnt - s_anchor_lptim_cnt) & 0xFFFFU);
    s_anchor_lptim_cnt    = wake_cnt;

    /* 7. 无损余数累加折算流逝 Tick 数: acc = rem + delta_counts * 125 */
    uint32_t acc           = s_rem_acc + ((uint32_t)delta_counts * TICK_NUMERATOR);
    uint32_t elapsed_ticks = acc >> TICK_DENOM_SHIFT;
    s_rem_acc              = acc & TICK_DENOM_MASK;

    /* FreeRTOS vTaskStepTick 铁律：传入补偿值严禁超过 xExpectedIdleTime!
     * 若因退出恢复延迟极偶然多跨了 1 拍，将超出的拍数退回 s_rem_acc 留待下一拍或立即补齐 */
    if (elapsed_ticks > (uint32_t)xExpectedIdleTime) {
        uint32_t excess = elapsed_ticks - (uint32_t)xExpectedIdleTime;
        elapsed_ticks   = (uint32_t)xExpectedIdleTime;
        s_rem_acc      += (excess << TICK_DENOM_SHIFT);
    }

    if (elapsed_ticks > 0UL) {
        vTaskStepTick((TickType_t)elapsed_ticks);
    }

    /* 8. 重启活跃期 SysTick 并打开 PRIMASK，立即服务唤醒源 ISR */
    hal_systick_restart();
    __asm volatile ("cpsie i" ::: "memory");
}
```

（注：Zephyr RTOS 更进一步，在 `CONFIG_TICKLESS_KERNEL=y` 下**连活跃运行期都彻底废除了周期性 1 ms SysTick**！全生命周期统一由一个连续自由运行的 32768 Hz 系统时钟驱动如 Nordic `nrf_rtc_timer.c` 或 STM32 `stm32_lptim_timer.c` 按下一事件绝对超时点动态设置比较寄存器，`CONFIG_SYS_CLOCK_TICKS_PER_SEC` 直接设为 `32768`，从数学根源上让 1 Tick 精确等于 1 个 LSE 硬件脉冲，连 $125/4096$ 换算都一并省去。）

---

## 3. 时间漂移误差证明与 BLE 节点功耗收益倍率不跳步手算

### 3.1 朴素整除截断 vs 余数累加器一昼夜时钟漂移定量对比

设外部 $32.768\text{ kHz}$ 晶体振荡器物理频偏为 $\pm 20\text{ ppm}$（即每天物理极限误差 $\pm 86400 \times 20 \times 10^{-6} = \pm 1.728\text{ s}$），RTOS Tick 频率 $f_{\text{tick}} = 1000\text{ Hz}$。某工业传感器每秒被外部无线信标或加速度计中断异步唤醒 $25$ 次（平均每次休眠约 $38\text{ ms}$，合 $1245.184$ 个 LSE 脉冲）。

**1. 错误方案（每次唤醒做整数截断 `ticks = (delta_cnt * 1000) / 32768`，丢弃余数）**：
每次整数除法余数均匀分布在 $[0, 32767]$，单次唤醒期望丢弃脉冲热量对应的平均时间损失为半个 Tick（$\overline{\Delta t}_{\text{loss}} = 0.5\text{ ms}$）：
- 每秒唤醒 $25$ 次，每秒丢失软件时间：$25 \times 0.5\text{ ms} = 12.5\text{ ms}$（等效软件频偏高达 **$-12,500\text{ ppm}$**！）；
- 一昼夜（$86,400\text{ s}$）累积滞后时间：

$$
\Delta T_{\text{naive, 24h}} = 86400 \times 0.0125\text{ s} = 1080\text{ s} = 18.0\text{ 分钟!}
$$

如果叠加每次停表重启 LPTIM 损失的 $2.5$ 个 LSE 同步周期（$76.3\ \mu\text{s}$），每天再多慢 $86400 \times 25 \times 76.3\ \mu\text{s} = 164.8\text{ s}$（$2.75$ 分钟），彻底毁掉定时业务。

**2. 本文自由运行 + 余数累加方案（$125 / 4096$ 无损保留 `s_rem_acc`）**：
历经任意 $M$ 次休眠后，总计入内核的 Tick 数 $N_{\text{ticks}}(M)$ 与自由运行硬件计数器总跨度 $C_{\text{total}} = \sum_{m=1}^{M} \Delta c_m$ 满足恒等式：

$$
4096 \cdot N_{\text{ticks}}(M) + s_{\text{rem\_acc}}(M) = 125 \cdot C_{\text{total}}, \qquad 0 \le s_{\text{rem\_acc}}(M) \le 4095
$$

两边同除以 $4096 \times 1000\text{ Hz}$：

$$
\left\lvert t_{\text{RTOS}}(M) - \frac{C_{\text{total}}}{32768\text{ Hz}} \right\rvert = \frac{s_{\text{rem\_acc}}(M)}{4096000}\text{ s} < 1.0\text{ ms} \quad (\forall M \to \infty)
$$

无论经历一千万次还是十亿次碎片化唤醒，**软件算法引入的累积频偏严格为 $0\text{ ppm}$，瞬时量化残差永远有界于 $1\text{ ms}$ 以内**，24 小时总时间误差完全收敛回硬件晶振自身的 $\pm 1.73\text{ s}$！

### 3.2 BLE 传感器节点开启 Tickless 前后的续航倍率手算

考察一枚由 $240\text{ mAh}$ CR2032 电池（取 $80\%$ 可用容量 $C_{\text{bat}} = 192\text{ mAh}$）供电的蓝牙连接态传感器，连接间隔 $T_{\text{conn}} = 1.0\text{ s}$（每秒唤醒 1 次与网关交互空包维持连接，每 $10\text{ s}$ 顺带上传一次温湿度，折算每秒平均业务射频活跃时间 $t_{\text{rf}} = 2.0\text{ ms}$，期间平均电流 $I_{\text{rf}} = 5.4\text{ mA}$）：

**1. 未开 Tickless（常驻 $1\text{ kHz}$ SysTick，被迫停在浅 Sleep 底流 $I_{\text{sleep}} = 1.35\text{ mA}$，且每秒 $998$ 次空 Tick 中断每次耗时 $12\ \mu\text{s}$ @ $4.5\text{ mA}$）**：

$$
\begin{aligned}
I_{\text{avg, tick}} &= \frac{2.0\text{ ms} \times 5400\ \mu\text{A} + 998\text{ ms} \times 1350\ \mu\text{A}}{1000\text{ ms}} + 998 \times 12 \times 10^{-6} \times (4500 - 1350)\ \mu\text{A} \\
&= 10.80 + 1347.30 + 37.72 = 1395.82\ \mu\text{A} \approx 1.40\text{ mA}
\end{aligned}
$$

电池续航时间：

$$
L_{\text{tick}} = \frac{192\text{ mAh}}{1.396\text{ mA} \times 24\text{ h/day}} \approx 5.73\text{ 天}
$$

**2. 开启 LPTIM Tickless Idle + Stop 2（底流 $I_{\text{stop2}} = 2.4\ \mu\text{A}$，每秒仅唤醒 1 次，进出过渡额外电荷 $Q_{\text{tran}} = 0.785\ \mu\text{C}$）**：

$$
I_{\text{avg, tickless}} = \frac{2.0\text{ ms} \times 5400\ \mu\text{A} + 998\text{ ms} \times 2.4\ \mu\text{A}}{1000\text{ ms}} + \frac{0.785\ \mu\text{C}}{1.0\text{ s}} = 10.80 + 2.40 + 0.785 = 13.985\ \mu\text{A}
$$

电池续航时间：

$$
L_{\text{tickless}} = \frac{192000\ \mu\text{Ah}}{13.985\ \mu\text{A} \times 24 \times 365} \approx 1.567\text{ 年} \quad (572\text{ 天})
$$

开启外置低频时钟 Tickless Idle 后，整机平均功耗下降 **$99.8$ 倍**，同一颗纽扣电池续航从不到一周直接跃升至 **$1.57$ 年**！

---

## 4. 真实失效边界与工程代价

1. **`vTaskStepTick()` 越界断言崩溃（`configASSERT( ( xConstTickCount + xTicksToJump ) <= xNextTaskUnblockTime )`）**：
   FreeRTOS 内核规定：`vTaskStepTick(xTicksToJump)` **只负责把 `xTickCount` 向前拨快，并不会在函数内部自动把到期的任务移出延迟链表**（真正的任务唤醒移表是在紧随其后的下一次常规节拍递增 `xTaskIncrementTick()` 中完成的）！因此传入 `vTaskStepTick` 的数值如果哪怕比 `xExpectedIdleTime` 大 `1`（例如因为唤醒后恢复 PLL 耗时过长多走了一个 LPTIM 周期），就会立刻撞上 `tasks.c` 里的 `configASSERT` 死机。上面代码第 7 步的**上界钳位并将溢出拍退回余数累加器**是避免现场偶发死机的关键防线。
2. **禁止用内部低速 RC 振荡器（LSI，$\approx 32\text{ kHz}$）直接跑高精度无线协议栈 Tickless**：
   部分硬件为了省掉一颗 $0.06$ 美元的 $32.768\text{ kHz}$ 音叉晶振（LSE）和两颗负载电容，改用 MCU 内部 LSI RC 振荡器驱动 LPTIM。LSI 的出厂与全温区频偏高达 **$\pm 2\% \sim \pm 5\%$（即 $20,000–50,000\text{ ppm}$）**！而在 BLE 低功耗从机或 IEEE 802.15.4 TSCH 睡眠中，若睡眠时钟偏出 $5\%$，$1\text{ s}$ 连接间隔就会偏出 $\pm 50\text{ ms}$，迫使射频接收机提前 $50\text{ ms}$ 打开窗口空听（Window Widening），把省下的晶振钱全数烧在毫安级的射频接收窗口展宽上，甚至直接超限断连（若确无 LSE，必须周期性用高速外部晶振 HSE 测量校准 LSI 实际频率动态修正换算分子）。
3. **跨异步时钟域读 `LPTIM->CNT` 的亚稳态毛刺**：
   当 CPU 刚唤醒运行在 $80\text{ MHz}$，而 `LPTIM->CNT` 由异步 $32.768\text{ kHz}$ 时钟翻转时，在计数器进位翻转瞬间直接单次读取 `LPTIM->CNT` 可能读出高低位翻转不同步的亚稳态乱值（例如从 `0x00FF` 翻向 `0x0100` 瞬间读出 `0x0000` 或 `0x01FF`），导致 `delta_counts` 突变几百拍！参照 ST RM0351 手册硬性要求，异步时钟模式下读取 `LPTIM->CNT` **必须连续读取两次直至两次读值完全相等**（`do { c1 = LPTIM1->CNT; c2 = LPTIM1->CNT; } while (c1 != c2);`）后方可使用。

---

## 参考文献

[1] Amazon Web Services / Real Time Engineers Ltd., *FreeRTOS Low Power Support & `vPortSuppressTicksAndSleep` Reference Documentation*, FreeRTOS-Kernel v11.1.0, 2024.
[2] Linux Foundation, *Zephyr Project Documentation: Kernel Timing & Tickless Kernel Configuration*, LTS Release v3.7.0, 2024.
[3] STMicroelectronics, *STM32L47xxx / STM32L48xxx / STM32L49xxx / STM32L4Axxx Advanced Arm-Based 32-Bit MCUs Reference Manual* (Chapter 31: Low-Power Timer LPTIM), Document ID RM0351, Rev 9, 2022.
[4] Arm Limited, *ARMv7-M Architecture Reference Manual* (Wait For Interrupt `WFI` Wakeup Behavior with `PRIMASK` vs `BASEPRI`), Document ID DDI 0403E.e, 2021.
[5] Bluetooth Special Interest Group (SIG), *Bluetooth Core Specification Version 5.4* (Vol 6, Part B, Section 4.5.7: Clock Accuracy & Window Widening), 2023.
