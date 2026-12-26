---
schema_version: '1.0'
id: dma-controller-mcu-optimization
title: DMA控制器在MCU数据搬运中的优化策略
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - adc-dma-continuous-sampling
  - mcu-memory-map-flash-ram
tags:
  - DMA
  - 零拷贝
  - Circular
  - Cache一致性
  - ADC
  - UART
  - STM32
---
# DMA控制器在MCU数据搬运中的优化策略

## 1. 工程痛点：为什么外设速率一提上去，CPU 就被搬数中断拖垮甚至读出“幽灵脏数据”？

在多传感器边缘采集板（例如同时接入 $2\text{ MSPS}$ 振动 ADC、$10\text{ MHz}$ SPI 工业以太网芯片以及 $921600\text{ bps}$ 蜂窝模组 UART 的 MCU 节点）中，若用传统每字节/每样本触发一次 CPU 中断的方式搬运数据，系统会迅速撞上两堵墙：
1. **中断风暴吞噬算力**：哪怕单个 ISR 仅执行 10 条指令，加上 Cortex-M 进出中断压栈/弹栈与总线取指开销，每次中断也要消耗 $35\text{–}60$ 个时钟周期。多路高速外设叠加后，CPU 超过 $60\%$ 的时间都耗在机械的 `LDR/STR` 搬运上，根本无暇执行 FFT 或控制算法，且低优先级串口极易因硬件接收移位寄存器溢出（Overrun Error, `ORE`）丢字节。
2. **带 Cache 高性能核的静默数据腐败**：当工程师将同一套 **直接存储器访问（Direct Memory Access, DMA）** 代码从 STM32F4（Cortex-M4，无 D-Cache）原封不动迁移到 STM32H7（Cortex-M7，带 $16\text{ KB}$ L1 D-Cache）时，程序编译零报错、DMA 传输完成中断正常触发，但 CPU 读出的接收缓冲区却偶发夹杂上一次的旧报文，或者发往 SPI 的数据包头部莫名丢失最新修改——这种由 **CPU D-Cache 与主存 SRAM 视图不一致** 引发的偶发 Bug 是嵌入式现场最难排查的隐患之一。

DMA 的工程本质不仅是用独立硬件总线主控器（Bus Master）卸载 CPU 搬运，更涉及 **AHB 多层总线矩阵仲裁、FIFO 突发打包、环形变长帧指针同步，以及 Cache 行对齐一致性维护**。

---

## 2. 多层总线矩阵架构、FIFO 打包与传输模式机制

现代 32 位 MCU（如 STM32F4/H7、NXP RT1060）内部并非单一共享总线，而是 **多层 AHB/AXI 交叉开关矩阵（Bus Matrix）**。CPU 与 DMA1/DMA2 作为并行的主控端（Masters），只要访问的是不同的从端（例如 CPU 从 Flash/ITCM 取指并读写 DTCM/SRAM1，而 DMA2 在 APB2 外设与 SRAM2 之间搬数），两者在硬件上**真正零冲突并行运行**。

```text
          Masters                                      Slaves
  +---------------------+      +--------------------------------------------------+
  | Cortex-M Core (CPU) |      | Flash / ITCM     | DTCM / SRAM1 | SRAM2 (DMA 区) |
  |  I-Bus / D-Bus / S  |      +--------+---------+------+-------+-------+--------+
  +----------+----------+               ^                ^               ^
             |                          |                |               |
             +=========================[ AHB / AXI Multi-Layer Bus Matrix ]=======+
             |                                           ^               ^        |
  +----------+----------+     +-----------------+        |               |        v
  |  DMA Controller     |     | 4-Word (16B)    |--------+---------------+   +---------+
  |  Stream 0..7 / Mux  |<--->| Per-Stream FIFO |                            | APB1/2  |
  +---------------------+     +-----------------+                            |SPI/UART |
                                                                             +---------+
```

### 2.1 三类工作状态机与 FIFO 突发（Burst）带宽增益

| 传输模式 | 硬件计数器 `NDTR` 行为 | 硬件缓冲区指针切换 | 核心适用负载 |
|----------|------------------------|--------------------|--------------|
| **Normal（单次模式）** | 递减至 `0` 后自动关闭 `EN` 位并停机 | 单指针 `M0AR` | 定长报文发送（SPI 刷屏帧、UART 异步日志发送） |
| **Circular（循环模式）** | 递减至 `0` 后硬件自动重装初值并回绕首地址 | 单缓冲区，配合 `HT`（半满）与 `TC`（全满）双中断做乒乓 | 连续等间隔 ADC/I2S 流、UART 变长帧底层环形蓄水池 |
| **Double-Buffer（硬件双缓冲）** | 递减至 `0` 时硬件翻转 `CT` 位切换目标基址 | 独立双指针 `M0AR` $\leftrightarrow$ `M1AR`，CPU 可在运行中动态改写空闲指针 | 视频行场搬运、严禁半字边界错位的零延迟音频/电机帧处理 |

**16 字节硬件 FIFO 与 Burst 的作用**：当 UART/SPI 按字节（8-bit）收到数据时，若关闭 FIFO（Direct Mode），DMA 每收到 1 字节就要申请一次 32 位 AHB 总线所有权，浪费 $75\%$ 的数据线位宽；开启 **FIFO（阈值设为 Full = 16 Bytes）+ 内存侧 `INCR4`（4 拍 $\times$ 32-bit = 16 Bytes 原子突发）** 后，DMA 先在内部 FIFO 攒够 16 字节，再一次性发起一次 `INCR4` 突发写内存，将 AHB 总线仲裁请求次数直接削减为原来的 **$1/16$**！

---

## 3. CPU 中断搬运 vs DMA 卸载的定量周期与带宽账本

**算例场景设定**：MCU 为运行在 $f_{\text{CPU}} = 168\text{ MHz}$ 的 STM32F407（$1\text{ s}$ 拥有 $1.68 \times 10^8$ 个时钟周期），系统同时运行两路高负载外设：
1. **高速采集链路**：ADC 以 $f_s = 1\text{ MSPS}$ 输出 16-bit 样本（数据率 $2\text{ MB/s}$）；
2. **高速无线模组链路**：UART 波特率 $921600\text{ bps}$（8N1 格式每字节占 $10\text{ bits}$，峰值字节率 $R_{\text{UART}} = 92{,}160\text{ B/s}$）。

我们来手算 **方案 A（纯中断逐样本/逐字节搬运）** 与 **方案 B（DMA Circular + 块级中断）** 的 CPU 算力开销与总线占用率：

### 3.1 方案 A：CPU 逐次中断搬运开销

每次中断开销由硬件进出栈（入栈 $12\text{ cyc}$ + 出栈 $12\text{ cyc}$）与 ISR 软件读写状态/数据寄存器并存入数组（实测编译后约 $24\text{ cyc}$）组成，单次中断耗费 $C_{\text{ISR}} = 48\text{ cycles}$：
- ADC 中断消耗每秒周期数：$N_{\text{ADC}} = 10^6\text{ irq/s} \times 48\text{ cyc} = 4.80 \times 10^7\text{ cyc/s}$；
- UART 中断消耗每秒周期数：$N_{\text{UART}} = 92{,}160\text{ irq/s} \times 48\text{ cyc} = 4.424 \times 10^6\text{ cyc/s}$；
- 合计 CPU 算力占用率 $U_{\text{CPU, IRQ}}$：

$$U_{\text{CPU, IRQ}} = \frac{4.80 \times 10^7 + 4.424 \times 10^6}{1.68 \times 10^8} = \frac{5.2424 \times 10^7}{1.68 \times 10^8} \approx 31.20\%$$

仅搬运数据就烧掉了近三分之一的 CPU 核，且每 $1\ \mu\text{s}$ 被打断一次使指令流水线与分支预测频繁冲刷！

### 3.2 方案 B：DMA Circular + FIFO `INCR4` 卸载账本

改用 DMA 后，ADC 配置 $512$ 样本双半区缓冲（每 $256$ 个样本触发一次 `HT`/`TC` 中断，即每秒仅 $3{,}906.25$ 次中断）；UART 采用 DMA 循环接收 + `IDLE` 空闲帧中断（设平均每帧 $128\text{ B}$，每秒仅 $720$ 次中断），单次块通知 ISR 耗时 $60\text{ cycles}$：
1. **CPU 中断管理占用率 $U_{\text{CPU, DMA}}$**：

$$U_{\text{CPU, DMA}} = \frac{(3906.25 + 720) \times 60}{1.68 \times 10^8} = \frac{2.776 \times 10^5}{1.68 \times 10^8} \approx 0.165\%$$

CPU 搬运开销从 **$31.20\%$ 暴降至 $0.165\%$（下降 $189$ 倍）**！
2. **AHB 总线周期窃取（Cycle Stealing）校验**：
   总数据吞吐量为 $2{,}000{,}000 + 92{,}160 \approx 2.092\text{ MB/s}$。启用 FIFO 打包为 32-bit（$4\text{ Bytes}$）写 SRAM（单拍 $2\text{ AHB cycles}$ 含外设读+内存写），每秒仅消耗约 $1.05 \times 10^6$ 个 AHB 总线周期，占 $168\text{ MHz}$ 总线带宽的 **$0.62\%$**；若将 DMA 目标缓冲区划入独立的 `SRAM2` Bank，对 CPU 访问 `SRAM1`/栈的阻塞更是严格等于 **$0\%$**。

---

## 4. 生产级 C 代码：UART 环形 DMA + IDLE 变长帧零丢包接收与 M7 Cache 对齐

### 4.1 修正环形回绕指针计算的 UART DMA + IDLE 实现

初学者在写 Circular DMA + IDLE 接收时，常犯把接收长度错写成 `BUF_SIZE - NDTR` 的致命 Bug（仅第一帧正确，第二帧起偏移错乱，回绕边界直接丢数据）。正确做法是维护静态 `last_pos` 并妥善处理环形首尾切片：

```c
#include "stm32h7xx_hal.h"
#include <stdint.h>
#include <string.h>

/* 铁律：在带 D-Cache 的 Cortex-M7 上，DMA 缓冲区首地址与总长度都必须是 32 字节 Cache Line 的整数倍！ */
#define UART_DMA_BUF_LEN  256U
__attribute__((aligned(32))) static uint8_t s_uart_dma_rx[UART_DMA_BUF_LEN];
static uint32_t s_last_pos = 0U;

extern UART_HandleTypeDef huart1;
extern DMA_HandleTypeDef  hdma_usart1_rx;
extern void protocol_feed_bytes(const uint8_t *data, uint32_t len);

void uart_dma_rx_start(void) {
    s_last_pos = 0U;
    /* 启动前先无效化对应 Cache 行，防止脏行在后台被驱逐写回覆盖 DMA 新收的数据！ */
    SCB_InvalidateDCache_by_Addr((uint32_t *)s_uart_dma_rx, (int32_t)UART_DMA_BUF_LEN);
    HAL_UART_Receive_DMA(&huart1, s_uart_dma_rx, UART_DMA_BUF_LEN);
    __HAL_UART_ENABLE_IT(&huart1, UART_IT_IDLE);
}

/* 在 USART1_IRQHandler(IDLE 触发) 以及 DMA HT/TC 回调中统一调用此轮询排空函数 */
void uart_dma_rx_check_and_drain(void) {
    /* 1. 先对整个 32B 对齐缓冲区做 D-Cache Invalidate，确保 CPU 读主存最新字节 */
    SCB_InvalidateDCache_by_Addr((uint32_t *)s_uart_dma_rx, (int32_t)UART_DMA_BUF_LEN);

    /* 2. 计算当前 DMA 硬件写指针位置 pos in [0, UART_DMA_BUF_LEN - 1] */
    uint32_t cur_pos = UART_DMA_BUF_LEN - __HAL_DMA_GET_COUNTER(&hdma_usart1_rx);
    if (cur_pos == UART_DMA_BUF_LEN) {
        cur_pos = 0U;
    }

    if (cur_pos != s_last_pos) {
        if (cur_pos > s_last_pos) {
            /* 线性连续区段：[s_last_pos .. cur_pos - 1] */
            protocol_feed_bytes(&s_uart_dma_rx[s_last_pos], cur_pos - s_last_pos);
        } else {
            /* 发生环形回绕：先消费尾部 [s_last_pos .. END-1]，再消费头部 [0 .. cur_pos-1] */
            protocol_feed_bytes(&s_uart_dma_rx[s_last_pos], UART_DMA_BUF_LEN - s_last_pos);
            if (cur_pos > 0U) {
                protocol_feed_bytes(&s_uart_dma_rx[0], cur_pos);
            }
        }
        s_last_pos = cur_pos;
    }
}
```

### 4.2 Cortex-M7 D-Cache 一致性三方案选型矩阵

```text
TX 发送 (Memory -> Peripheral): CPU 写缓冲 ──► SCB_CleanDCache_by_Addr()      ──► 启动 DMA 发送
RX 接收 (Peripheral -> Memory): 启动前 Invalidate ──► DMA 写主存 ──► SCB_InvalidateDCache_by_Addr() ──► CPU 读
```

| 架构方案 | 吞吐性能 | 实现风险与隐藏限制 | 工程推荐指数 |
|----------|----------|--------------------|--------------|
| **MPU 划分 Non-Cacheable 专有 SRAM 段** | 高（零维护调用开销，适合小包高频收发） | 需配套修改 `.ld` 链接脚本将 `.dma_buffer` 段放入独立区域（如 `SRAM3/D2`） | **首选（最稳健，根除人工漏调 API 风险）** |
| **手动 `Clean` / `Invalidate` 维护** | 最高（算法处理大数据块时享受 L1 Cache 加速） | **严苛对齐要求**：地址和大小必须按 `32 Bytes` 对齐，否则误杀相邻全局变量！ | 适合需要做大量就地 FFT/滤波的大缓冲 |
| **放到 DTCM（`0x20000000`）** | 极高（0 等待且不经 D-Cache） | **致命硬件限制**：STM32H7 的通用 `DMA1/DMA2` **根本无法访问 DTCM 总线**（仅 `MDMA` 可访问）！ | 慎用（须查芯片总线拓扑图） |

---

## 5. 真实失效边界与硅片级排障清单

1. **“共享 32 字节 Cache Line”引发的邻居变量回滚血案**：
   Cortex-M7 的 L1 D-Cache 行宽为 $32\text{ Bytes}$。假如 `uint8_t dma_rx[20]` 未做 `__attribute__((aligned(32)))` 且长度未补齐到 32 的倍数，链接器很可能把状态变量 `volatile uint32_t g_motor_state` 紧挨着放在同一条 32 字节 Cache Line 的后 12 个字节里。当 DMA 正在后台接收时，CPU 修改了 `g_motor_state = 1`（此时处于 Write-Back D-Cache 的 Dirty 行中，尚未刷回 SRAM）；紧接着 DMA 接收完成，CPU 调用 `SCB_InvalidateDCache_by_Addr`——**整条 32 字节脏行被直接作废丢弃**，`g_motor_state` 瞬间神秘变回旧值 `0`！甚至更糟的是，若该脏行在 DMA 接收中途被 Cache 替换算法自动驱逐（Evict）刷回 SRAM，又会反过来把 DMA 刚写进主存的前 20 个字节覆盖成垃圾！**铁律**：手动维护 Cache 的 DMA 缓冲区，起始地址与 `sizeof` 必须双双满足 $32\text{ Bytes}$ 整数倍对齐。
2. **STM32H7 内存域隔离（Domain Bus Access Fault / DMA Transfer Error `TEIF`）**：
   CubeMX 生成代码默认把全局变量放在 `0x20000000`（DTCM RAM），而在 STM32H743 架构中，`DMA1`/`DMA2` 位于 D2 域，物理总线上没有通往 D1 域 DTCM 的连线！一旦把 DTCM 数组地址传给 `HAL_UART_Transmit_DMA`，DMA 立即置位传输错误标志 `TEIF`，串口静默无输出。必须通过 `__attribute__((section(".RAM_D2")))` 将缓冲区显式放置于 `0x30000000`（SRAM1/2/3）或 AXI SRAM（`0x24000000`）。
3. **长突发 `INCR16` 饿死硬实时通道**：
   DMA 控制器执行一次 `INCR16`（16 拍突发）期间总线仲裁不可被剥夺。若低实时性的外部 SDRAM 刷屏流配置了 32-bit `INCR16` 且遇到跨页延迟，可锁死总线矩阵数十个周期，导致同总线上 $2\text{ MSPS}$ SPI ADC 的 1 字节硬件 RX 缓冲来不及搬走而触发 `OVR` 溢出。高并发场景下，非实时大吞吐流应限制在 `INCR4` 并调低 DMA Stream 软件优先级。

---

## 参考文献

[1] STMicroelectronics, *AN4031: Using the STM32F2, STM32F4 and STM32F7 Series DMA Controller*, Rev. 4, 2021.  
[2] STMicroelectronics, *AN4839: Level 1 Cache on STM32F7 Series and STM32H7 Series*, Rev. 2, 2018 (DMA and Cache Coherency Guidelines).  
[3] STMicroelectronics, *RM0433: STM32H742, STM32H743/753 and STM32H750 Reference Manual*, Rev. 8, 2023 (Section 2.1: System Architecture & Bus Matrix; Section 15: DMA/DMAMUX).  
[4] ARM Limited, *ARM Cortex-M7 Processor Technical Reference Manual*, Document ID DDI 0489F, 2020 (Chapter 5: Level 1 Memory System & Cache Maintenance).  
[5] J. Yiu, *The Definitive Guide to ARM Cortex-M3 and Cortex-M4 Processors*, 3rd ed., Newnes/Elsevier, 2013 (Bus Matrix and DMA Integration).
