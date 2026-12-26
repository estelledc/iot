---
schema_version: '1.0'
id: multicore-mcu-amp-smp
title: 多核MCU的AMP与SMP运行模式分析
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 16
prerequisites:
  - freertos-task-scheduling-deep-dive
  - rpmsg-multicore-communication
tags:
  - 多核MCU
  - AMP
  - SMP
  - OpenAMP
  - FreeRTOS
  - 核间通信
  - 实时性
---
# 多核MCU的AMP与SMP运行模式分析

## 1. 工程痛点：单核被协议栈卡死，上了双核却栽在脏缓存与总线自旋上

当同一台物联网设备既要维持微秒级硬实时控制（如 20 kHz 电机 FOC、激光测距采样或 BLE 链路层微秒级收发窗口），又要跑高吞吐易阻塞的业务（如 Wi-Fi TLS 重连、LVGL 刷屏或本地神经网络推理）时，单核 MCU 往往陷入优先级死结：协议栈擦写 Flash 或关中断做临界区保护长达数百微秒，直接把控制环搞抖；反过来提高控制中断频率又会把协议栈饿死断连。

多核 MCU（如异构双核 STM32H745/H747、nRF5340，或同构双核 ESP32-S3、RP2040/RP2350）从硬件上提供了物理并行算力，但如果没搞清**非对称多处理（AMP）**与**对称多处理（SMP）**的底层内存一致性与锁机制，工程现场立刻会出现三类经典多核灾难：
1. **无硬件缓存一致性下的“幽灵旧值”**：绝大多数 Cortex-M / RISC-V 多核 MCU **没有**类似服务器或 Cortex-A 簇的硬件监听一致性互连（如 AMBA ACE/CHI 或 MESI 协议）！Core 0（Cortex-M7）把采样结果写进自己的 Write-Back L1 D-Cache 并触发核间中断，Core 1（Cortex-M4）去共享 SRAM 里读到的却是半小时前的全零旧数据。
2. **弱内存序漏加屏障导致“先看到指针更新、后写完负载字节”**：发送核更新了环形队列的写指针 `head`，由于总线写缓冲（Store Buffer）合并或编译器指令重排，接收核看到 `head` 变化立刻拷走数据，拷出来的却是半截未落盘的乱码。
3. **SMP 全局自旋锁把双核拖回单核甚至更慢**：在共享单个 FreeRTOS SMP 调度器的双核芯片上，高频中断频繁争抢内核调度自旋锁（Spinlock）和同一块 QSPI XIP Flash 取指总线，实测双核总吞吐还不如单核的 1.25 倍，且最坏中断抖动翻倍。

## 2. AMP 与 SMP 硬件架构、内存拓扑与核间同步机制

### 2.1 两种多核运行范式的底层边界

```text
[AMP 非对称多处理] (代表: STM32H747 M7+M4 / nRF5340 App+Net / RP2040 双裸机)
  Core 0 (独立固件镜像 #0 + 独立栈/向量表)       Core 1 (独立固件镜像 #1 + 独立栈/向量表)
  [ 硬实时裸机 / FreeRTOS #0 ]                   [ 网络栈 Zephyr / FreeRTOS #1 ]
        │ (独占 ITCM/DTCM + TIM1/ADC)                  │ (独占 SRAM1/2 + ETH/Wi-Fi/USB)
        └─────────► [ 显式 Non-Cacheable 共享 SRAM + 硬件邮箱/HSEM/FIFO ] ◄─────────┘

[SMP 对称多处理] (代表: ESP32-S3 双核 Xtensa LX7 / RP2040 FreeRTOS-SMP)
  Core 0 与 Core 1 (完全同构 ISA, 共享同一份代码镜像与全局统一地址空间)
        ▲                                              ▲
        └────── [ 单一 FreeRTOS-SMP 调度器实例 ] ──────┘
                (共享就绪队列 + 核间抢占 IPI 中断 + 硬件原子自旋锁 + 任务核亲和性掩码)
```

两者的核心架构属性与硬件前提对比如下[1][2][5]：

| 对比维度 | AMP（Asymmetric Multi-Processing） | SMP（Symmetric Multi-Processing） |
|----------|------------------------------------|-----------------------------------|
| 核心同构性要求 | **可异构也可同构**（如 M7+M4、RV64+RV32、M33+M33） | **必须完全同构**（相同 ISA、相同微架构扩展与对称访存视图） |
| 缓存一致性要求 | 无需全片硬件一致性；仅需将极小块共享 IPC 内存设为 Non-Cacheable 或显式刷 Cache | **强依赖硬件一致性或无独立 D-Cache**（若两核各有非一致私有 D-Cache，跑通用 SMP 极易崩溃！） |
| 故障与实时隔离度 | **极高**：Core 1 协议栈触发异常甚至局部软复位，Core 0 控制环毫发无损 | **低**：共享同一内核堆与全局状态，任一核踩坏内存即整机 Panic |
| 负载均衡灵活性 | 静态划分功能，编译期固定算力边界，单核忙另一核闲时无法自动借调任务 | 动态全局调度，可随时通过亲和性掩码（Core Affinity）把重任务钉死或放开迁移 |
| 构建与调试成本 | 两套链接脚本、两个 ELF 固件镜像、双调试会话耦合 | 单工程、单 ELF 镜像，标准线程与队列原语直接跨核工作 |

注意表格第二行的关键硬件真相：**为什么 ESP32 / ESP32-S3 和 RP2040 能顺畅跑 FreeRTOS SMP，而 STM32H747 绝不跑跨核 SMP？**
- STM32H747 是 M7 + M4 异构核，且 M7 拥有 16 KB 私有非一致 L1 D-Cache，天生只能跑 AMP；
- RP2040 的两颗 Cortex-M0+ 内核直接连在无私有 D-Cache 的多体条带化（Striped）单周期片上 SRAM 上（仅外部 XIP Flash 有只读共享缓存），两核看到的所有 SRAM 变量天然强一致[4]；
- ESP32-S3 的两颗 Xtensa LX7 访问片内 512 KB SRAM 时同样不经过私有非一致数据缓存（其外部 PSRAM 共享统一 Cache 控制层，且片内自旋锁变量强制分配在内部 `DRAM` 中），因此硬件满足 SMP 调度器共享内核数据结构的强一致前提[5]。

### 2.2 零竞态 AMP 单生产者-单消费者（SPSC）无锁共享内存环形队列实现

在 STM32H745/H747 这类带 M7 D-Cache 的异构 AMP 芯片上，使用 OpenAMP（VirtIO + RPMsg）或手写高速核间环形队列时，必须把共享内存放在两核均可访问的 **D3 域 SRAM4（`0x3800_0000`）或 D2 域 SRAM3**，并通过两核各自的 MPU 将该段内存配置为 **Non-Cacheable Normal Memory（`TEX=1, C=0, B=0`）**，同时在读写指针更新处严格插入 ARM 架构级**数据内存屏障 `__DMB()`**，再用硬件信号量（`HSEM`）或 `SEV` 事件门铃通知对端核[1][3]：

```c
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "cmsis_compiler.h"

/* 假定链接脚本已将 .ipc_shm 段定位至 0x38000000 (SRAM4),
 * 且双核启动时均已用 MPU 将 0x38000000 (16 KB) 设为 Non-Cacheable (TEX=1, C=0, B=0, S=1)! */
#define IPC_RING_CAPACITY  4096U   /* 必须为 2 的整次幂, 用位与掩码替代高开销取模 */
#define IPC_RING_MASK      (IPC_RING_CAPACITY - 1U)

typedef struct {
    volatile uint32_t write_idx;   /* 仅生产者 Core 0 修改, 单调递增不回绕取模 */
    uint8_t           _pad0[28];   /* 填充至 32B 边界, 避免伪共享 (False Sharing) */
    volatile uint32_t read_idx;    /* 仅消费者 Core 1 修改, 单调递增 */
    uint8_t           _pad1[28];
    uint8_t           buf[IPC_RING_CAPACITY];
} ipc_spsc_ring_t;

__attribute__((section(".ipc_shm"), aligned(32))) static ipc_spsc_ring_t g_m7_to_m4_ring;

/* Core 0 (Cortex-M7 生产者): 零锁写入并敲响硬件信号量门铃唤醒 Core 1 */
bool amp_core0_send_frame(const uint8_t *payload, uint32_t len) {
    uint32_t w = g_m7_to_m4_ring.write_idx;
    uint32_t r = g_m7_to_m4_ring.read_idx;
    __DMB();  /* Load-Acquire 屏障: 确保先读完 read_idx 再开始覆写空槽 */

    if ((IPC_RING_CAPACITY - (w - r)) < len) {
        return false;  /* 剩余空闲字节不足 */
    }
    /* 先在本地索引拷贝全部有效负载字节, 绝不中途修改全局 write_idx! */
    for (uint32_t i = 0U; i < len; i++) {
        g_m7_to_m4_ring.buf[(w + i) & IPC_RING_MASK] = payload[i];
    }

    /* 关键 Store-Release 内存屏障: 强制 M7 AXI Store Buffer 中所有 buf[] 字节全部落盘至 SRAM4 后,
     * 才允许对端核观测到更新后的 write_idx! */
    __DMB();
    g_m7_to_m4_ring.write_idx = w + len;
    __DSB();

    /* 触发硬件门铃 (如 STM32 HSEM 单步加锁立即释放触发 HSEM2_IRQn, 或发 SEV 唤醒对端 WFE) */
    __SEV();
    return true;
}

/* Core 1 (Cortex-M4 消费者): 读取帧 */
uint32_t amp_core1_recv_frame(uint8_t *out, uint32_t max_len) {
    uint32_t r = g_m7_to_m4_ring.read_idx;
    uint32_t w = g_m7_to_m4_ring.write_idx;
    uint32_t avail = w - r;
    if (avail == 0U) {
        return 0U;
    }
    /* Load-Acquire 屏障: 确保观测到新 write_idx 后才去读 buf[], 禁止推测预读旧槽位 */
    __DMB();

    uint32_t n = (avail < max_len) ? avail : max_len;
    for (uint32_t i = 0U; i < n; i++) {
        out[i] = g_m7_to_m4_ring.buf[(r + i) & IPC_RING_MASK];
    }
    __DMB();  /* 确保读完 buf[] 后才提交 read_idx 归还槽位 */
    g_m7_to_m4_ring.read_idx = r + n;
    return n;
}
```

## 3. 定量算例：含总线争用与核间通信惩罚的双核加速比与实时延迟账本

### 3.1 修正的多核加速比公式（计入 IPC 同步与共享 Flash/SRAM 仲裁开销）

理想教科书 Amdahl 定律假设并行部分零沟通成本，但在共享片上交叉开关（AHB/AXI Bus Matrix）与单一 XIP Flash 接口的双核 MCU 上，真实有效加速比 $S_{\text{eff}}(N)$ 必须扣除**核间通信开销占比 $\kappa_{\text{ipc}}$** 与**共享存储总线仲裁停顿占比 $\kappa_{\text{bus}}$**：

$$
S_{\text{eff}}(N) = \frac{1}{(1 - p) + \dfrac{p}{N} + \kappa_{\text{ipc}} + \kappa_{\text{bus}}}
$$

其中 $p \in [0, 1]$ 为可拆分到双核并行执行的任务工作量占比，$N = 2$ 为同构核心数。

**以双核同构 MCU（如双核 133 MHz RP2040 或双核 240 MHz ESP32-S3）处理工业网关声学特征 + 网络打包任务手算对比两种内存布局**：
设单核顺序执行一帧任务总耗时 $T_1 = 10.00\text{ ms}$（$p = 0.84$ 可并行拆分为“核 0 采样滤波 + 核 1 压缩加密”，$1 - p = 0.16$ 为必须串行的帧头组包与队列汇合）：
- **错误布局（代码全放外部单通道 QSPI Flash 且栈冲突在同一 SRAM Bank，细粒度每 16 字节发一次带锁队列）**：
    - 每帧触发 512 次跨核带锁队列投递，每次锁争用 + 上下文唤醒耗时 $1.2\ \mu\text{s}$，则 $\kappa_{\text{ipc}} = \frac{512 \times 1.2\ \mu\text{s}}{10\,000\ \mu\text{s}} = 0.0614$；
    - 两核同时在紧凑循环中发生 XIP Cache 缺失争抢同一根 QSPI 总线，引起平均 $14.5\%$ 的取指等待停顿 $\kappa_{\text{bus}} = 0.1450$。
    - 代入公式得真实加速比：

        $$
        S_{\text{eff, bad}} = \frac{1}{0.16 + \dfrac{0.84}{2} + 0.0614 + 0.1450} = \frac{1}{0.16 + 0.42 + 0.2064} = \frac{1}{0.7864} \approx \mathbf{1.27\times}
        $$

    多花一颗核的功耗，整体速度仅快了 $27\%$！
- **优化布局（高频热循环搬入各自独立无争用 RAM/TCM Bank，改为整帧 2 KB 批量无锁 SPSC 投递）**：
    - 每帧仅 4 次无锁批量投递（每次耗时 $0.35\ \mu\text{s}$），$\kappa_{\text{ipc}} = \frac{4 \times 0.35\ \mu\text{s}}{10\,000\ \mu\text{s}} = 0.00014$；
    - RP2040 采用 4-Bank 交错条带 SRAM（或将两核代码/栈分别绑定到独立 SRAM Bank4/Bank5），总线碰撞率降至 $\kappa_{\text{bus}} = 0.012$。
    - 再次手算加速比：

        $$
        S_{\text{eff, opt}} = \frac{1}{0.16 + 0.42 + 0.00014 + 0.012} = \frac{1}{0.59214} \approx \mathbf{1.69\times}
        $$

    仅靠改变内存 Bank 分区与批处理粒度，不改一行算法，双核吞吐便从 $1.27\times$ 跃升至逼近理论极限（$1 / 0.58 = 1.724\times$）的 **$1.69\times$**！

### 3.2 算例二：AMP OpenAMP RPMsg 核间往返延迟（RTT）手算

在 STM32H747（Core 0 M7 @ 480 MHz，Core 1 M4 @ 240 MHz，D3 共享 SRAM4 运行在 120 MHz AHB4 时钟）上，Core 0 通过标准 OpenAMP `rpmsg_send()` 发送一帧 $L = 64\text{ Bytes}$ 控制指令到 Core 1 ISR 并收到 16 Bytes 应答，其单向硬件+协议栈传输时间 $T_{\text{one\_way}}$ 拆解为：

$$
T_{\text{one\_way}} = \frac{C_{\text{virtq\_alloc}} + C_{\text{copy}}(L) + C_{\text{HSEM\_kick}}}{f_{\text{src}}} + \frac{C_{\text{NVIC\_entry}} + C_{\text{virtq\_pop}} + C_{\text{cb}}}{f_{\text{dst}}}
$$

代入实测周期参数[2][3]：
- 发送端（M7 @ 480 MHz）：从 VirtIO `vring` 取出空闲描述符 $C_{\text{virtq\_alloc}} = 95\text{ cyc}$；向 120 MHz Non-Cacheable SRAM4 写入 64 B 负载 + 16 B RPMsg 头（共 20 个 32 位字，每次跨桥写约 6 个 M7 周期）$C_{\text{copy}} = 120\text{ cyc}$；写 `HSEM` 寄存器触发核间中断 $C_{\text{HSEM\_kick}} = 25\text{ cyc}$（发送侧小计 $240\text{ cyc} \Rightarrow \frac{240}{480\text{ MHz}} = 0.50\ \mu\text{s}$）。
- 接收端（M4 @ 240 MHz）：NVIC 响应 `HSEM2_IRQn` 唤醒高优先级接收任务（$12\text{ cyc}$ 硬件入口 + $148\text{ cyc}$ FreeRTOS `portYIELD_FROM_ISR` 上下文切换 = $160\text{ cyc}$）；解析 VirtIO `used` 环与 RPMsg 端点哈希查找并读取 64 B 数据共 $320\text{ cyc}$（接收侧小计 $480\text{ cyc} \Rightarrow \frac{480}{240\text{ MHz}} = 2.00\ \mu\text{s}$）。

单向端到端延迟 $T_{\text{one\_way}} = 0.50 + 2.00 = \mathbf{2.50\ \mu\text{s}}$，完整请求-应答往返 RTT 约为 **$5.0\ \mu\text{s}$**（若直接在 `HSEM` ISR 内用上一节的裸 SPSC 环表处理而不走 RTOS 任务切换与 OpenAMP 层，单向延迟可压至 **$0.45\ \mu\text{s}$** 以内）。这为架构划分定下了明确标尺：**频率 $\le 10\text{ kHz}$ 的设定值下发与状态汇总可放心走标准 OpenAMP RPMsg；而 $50\text{–}200\text{ kHz}$ 的电流环内环必须完全闭环在单颗实时核的私有 TCM 内，严禁把每拍反馈跨核中转**。

## 4. 量产多核芯片选型对照与真实失效边界

| 代表芯片 | 核心拓扑 | 硬件 IPC 原语 | 推荐模式 | 典型工程分工 | 千片级参考单价 |
|----------|----------|---------------|----------|--------------|----------------|
| Raspberry Pi RP2040 / RP2350 | 同构双核 M0+ (133 MHz) / 双核 M33 或 Hazard3 RV32 (150 MHz) | 双向 32b×8 硬件邮箱 FIFO + 32 路硬件 Spinlock | 轻量裸机 AMP 或 FreeRTOS SMP | Core 0 跑协议与 USB；Core 1 配合 PIO 状态机做纳秒级确定性 I/O | 0.70–1.10 USD |
| Espressif ESP32-S3 | 同构双核 Xtensa LX7 (240 MHz) | 硬件原子比较交换 `S32C1I` + 跨核软件中断 | **SMP + 核心亲和性绑定** | Core 0 (`PRO_CPU`) 钉死 Wi-Fi/BLE 底层任务；Core 1 (`APP_CPU`) 跑语音/UI | 1.80–2.60 USD |
| Nordic nRF5340 | 异构双核 Cortex-M33 (128 MHz App + 64 MHz Net) | 硬件 IPC 外设（16 事件通道）+ 硬件 Mutex + 共享 SRAM | **严格硬件隔离 AMP** | Net 核封闭运行 BLE 5.3 / 802.15.4 控制器；App 核跑 TrustZone 与业务 | 3.20–4.80 USD |
| ST STM32H745 / H747 | 异构 Cortex-M7 (480 MHz) + Cortex-M4 (240 MHz) | 32 路硬件信号量 `HSEM`（带进程 ID 校验）+ `SEV` | **OpenAMP / 裸环 AMP** | M7 独占 ITCM/DTCM 跑多轴 FOC 或视觉；M4 跑以太网/CAN-FD 协议栈 | 6.50–11.00 USD |

多核固件落地的四条致命失效边界：
1. **双核启动握手竞态与“烧砖”陷阱**：在 STM32H745/H747 上，若选项字节 `BCM7=1` 且 `BCM4=1` 让双核上电同时起跑，两核若同时去配置共享的 `RCC` 时钟树 PLL 或同一组 GPIO 复用寄存器，必然引发总线状态错乱；若 M7 在初始化电源配置（如切换内部 LDO 与 SMPS 供电模式 `PWR->CR3`）写错导致死锁，双核会同时卡死在复位入口连 SWD 调试器都挂不上去！**标准安全启动时序**：由主核（Core 0）先独立完成 `PWR`、主 `PLL`、共享 Non-Cacheable SRAM 清零和 MPU 配置，再通过 `HSEM` 或启动寄存器释放从核（Core 1），从核启动后绝不二次触碰全局时钟树[3]。
2. **伪共享（False Sharing）拖垮带 Cache 的多核吞吐**：如果两个核各自高频自增的私有统计计数器 `core0_irq_cnt` 与 `core1_irq_cnt` 在结构体中紧挨着放在同一个 32 字节 Cache Line 内，即便开启了缓存维护或未来带一致性控制器的芯片，两核每次写入都会把整条 32 字节缓存行反复作废重装——跨核结构体中分属不同核写入的热点字段**必须按 Cache Line 宽度（32 Bytes）用填充数组显式物理隔离**。
3. **跨核 AB-BA 硬件信号量死锁与中断关死**：在 ESP32-S3（ESP-IDF `portMUX_TYPE` 自旋锁）或 RP2040 硬件 Spinlock 上，核内获取自旋锁前**必须先关本核中断**！否则 Core 0 刚拿到自旋锁就被本核高优先级 ISR 打断，而该 ISR（或正忙等该锁的 Core 1）又去尝试获取同一把自旋锁，两核将永久原地忙等直到硬件看门狗复位。
4. **双核同时休眠与低功耗域关断冲突**：单核 MCU 调一句 `__WFI()` 即可进 Stop 模式；双核 MCU 的共享总线域（如 STM32H7 的 D1/D2/D3 域）只有在**属于该电源域的所有核心全部进入 `CStop`** 时硬件才会真正关停域时钟与稳压器，且任一核被外部中断唤醒恢复 PLL 时必须防止另一核误判时钟状态。

## 参考文献

[1] Arm Ltd., *ARMv7-M Architecture Reference Manual* (Section A3.5: Memory Model, Memory Ordering, and `DMB`/`DSB`/`ISB` Barriers), ARM DDI 0403E.e, 2021.
[2] OpenAMP Project, *OpenAMP & Libmetal Framework Specification and RPMsg VirtIO Transport Design*, Version 2023.10, 2023.
[3] STMicroelectronics, *RM0399: STM32H745/755 and STM32H747/757 Dual-Core Advanced Arm-Based 32-Bit MCUs Reference Manual*, Rev 4, 2023; and *AN5617: STM32H745/755 and STM32H747/757 Inter-Processor Communications*, Rev 2, 2022.
[4] Raspberry Pi Ltd., *RP2040 Datasheet — A Microcontroller by Raspberry Pi* (Section 2.3.1: SIO Inter-Processor FIFOs and Hardware Spinlocks), 2024.
[5] Espressif Systems, *ESP-IDF Programming Guide v5.3 — ESP-IDF FreeRTOS (SMP) Architecture and Critical Sections (`portMUX_TYPE`)*, 2024.
[6] Nordic Semiconductor, *nRF5340 Product Specification* (Chapter 4.2: Dual-Core Application & Network Processor IPC and Mutex), v1.4, 2024.
