---
schema_version: '1.0'
id: spi-protocol-modes-timing
title: SPI协议四种模式与时序参数详解
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - i2c-vs-spi-selection-guide
  - nor-flash-spi-qspi-xip
tags:
  - SPI
  - CPOL
  - CPHA
  - 时序
  - DMA
  - QSPI
  - 嵌入式总线
---
# SPI协议四种模式与时序参数详解

## 1. 工程痛点：为什么 5 MHz 下跑得稳如泰山的 SPI 驱动，升到 25 MHz 或加一颗数字隔离器就全盘错位 1 比特？

**串行外设接口（Serial Peripheral Interface, SPI）** 凭借推挽强驱动、全双工同步移位和零寻址帧头开销，成为连接高速工业 ADC（如 `ADS8688`）、惯性测量单元（IMU `ICM-42688-P`）、SPI NOR Flash（`W25Q128`）以及以太网/LoRa 射频收发器的板级主力高速通道。然而在实际调试中，三类诡异故障屡见不鲜：
1. **读回设备 ID 整体左移或右移 1 bit（例如 `0xEF` 读成了 `0x77` 或 `0xDF`）**：主机与从机的 `CPOL/CPHA` 相位错配，从机正在边沿切换输出驱动器的亚稳态瞬间，主机恰好在同一边沿锁存采样；温度稍变或手摸探头增加 $10\text{ pF}$ 电容，数据就在“偶尔对”与“移一位”之间反复跳变。
2. **最后 1–2 个字节被提前拉高的软件片选 `CS` 截断丢失**：工程师调用写入发送缓冲寄存器的非阻塞函数（或只检查了 `TXE = 1` 发送寄存器空标志，而未等待移位寄存器真正发完的 **`BSY = 0` / `RXNE = 1`**），就急忙拉高 GPIO `CS` 引脚，把尚在硬件移位寄存器里发送的最后 8 个时钟直接腰斩！
3. **加入数字隔离器后高速通信彻底崩盘**：裸板直连跑 $30\text{ MHz}$ 毫无压力的 SPI ADC，为了过工业浪涌隔离测试在中间串了一颗四通道数字隔离芯片（如 `ISO7741`），结果在 $20\text{ MHz}$ 下主机读回的 `MISO` 数据全部错位——根源在于忽略了 **SPI 半周期双程传播延迟硬上限**！

把 SPI 用稳用透，核心是把 **双移位寄存器环形交换模型、`CPOL/CPHA` 采样/切换边沿不变量、以及 `MISO` 往返建立时间（Round-Trip Setup Margin）不等式** 彻底算清。

---

## 2. 环形双移位寄存器物理本质与四种 `CPOL/CPHA` 时序矩阵

从硬件数字逻辑视角看，SPI 主机与从机内部各有一个 8-bit（或 16-bit）串行移位寄存器，通过 `MOSI`（Master Out Slave In / `SDO`）和 `MISO`（Master In Slave Out / `SDI`）首尾咬合成一个 **16-bit 闭环环形移位器**：**SPI 不存在脱离发送的“纯读取”**——主机若想从传感器读回 1 字节，就必须在 `MOSI` 上同步推出 1 字节虚拟填充码（Dummy Byte，常为 `0x00` 或 `0xFF`）以产生 8 个 `SCK` 时钟脉冲。

### 2.1 `CPOL` 与 `CPHA` 的唯一精确判定法则（认准“第几个跳变沿采样”！）

不同芯片厂商对模式编号偶有私有叫法（例如 TI 早期文档曾用相反的 `CKPH` 位定义），因此查阅数据手册时**绝不要只信文字里的“Mode X”，必须打开 AC Timing 时序波形图核对两个硬特征**：
- **`CPOL`（Clock Polarity，空闲极性）**：片选 `CS` 拉低但时钟尚未起振时，`SCK` 停在低电平（`CPOL = 0`）还是高电平（`CPOL = 1`）？
- **`CPHA`（Clock Phase，采样相位）**：数据是在 `CS` 有效后的 **第 1 个时钟跳变沿（Leading Edge，`CPHA = 0`）** 被锁存采样，还是在 **第 2 个时钟跳变沿（Trailing Edge，`CPHA = 1`）** 被锁存采样？（发送方永远在采样沿的**反相边沿**更新下一比特数据，以确保采样沿到来时数据已稳定半个周期！）

```text
CS#   ‾‾‾\___________________________________________________________________/‾‾‾

Mode 0 (CPOL=0, CPHA=0): 空闲低 | 第1沿(↑上升沿)采样锁存 | 第2沿(↓下降沿)切换数据 [CS↓瞬间必须预置 MSB D7!]
SCK   _______/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\_______
MOSI  ----<  D7   ><  D6  ><  D5  ><  D4  ><  D3  ><  D2  ><  D1  ><  D0  >------
采样点       ▲       ▲       ▲       ▲       ▲       ▲       ▲       ▲

Mode 1 (CPOL=0, CPHA=1): 空闲低 | 第1沿(↑上升沿)切换数据 | 第2沿(↓下降沿)采样锁存
SCK   _______/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\_______
MOSI  --------<  D7  ><  D6  ><  D5  ><  D4  ><  D3  ><  D2  ><  D1  ><  D0  >---
采样点           ▼       ▼       ▼       ▼       ▼       ▼       ▼       ▼

Mode 2 (CPOL=1, CPHA=0): 空闲高 | 第1沿(↓下降沿)采样锁存 | 第2沿(↑上升沿)切换数据 [CS↓瞬间必须预置 MSB D7!]
SCK   ‾‾‾‾‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾‾‾‾‾
采样点       ▼       ▼       ▼       ▼       ▼       ▼       ▼       ▼

Mode 3 (CPOL=1, CPHA=1): 空闲高 | 第1沿(↓下降沿)切换数据 | 第2沿(↑上升沿)采样锁存 [与 Mode 0 同为上升沿采样!]
SCK   ‾‾‾‾‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾\___/‾‾‾‾‾‾‾
采样点           ▲       ▲       ▲       ▲       ▲       ▲       ▲       ▲
```

| 标准模式 | `CPOL` | `CPHA` | 空闲 `SCK` | 采样锁存边沿 | 发送切换边沿 | 典型工业与传感芯片代表 |
|----------|--------|--------|------------|--------------|--------------|------------------------|
| **Mode 0** | `0` | `0` | 低电平 (`0`) | **上升沿 ($\uparrow$)** | 下降沿 ($\downarrow$) | SPI NOR Flash (`W25Qxx`)、SD 卡 SPI 模式、Semtech `SX1276/SX1262` LoRa、多数传感器 |
| **Mode 1** | `0` | `1` | 低电平 (`0`) | **下降沿 ($\downarrow$)** | 上升沿 ($\uparrow$) | TI `ADS1299` 脑电/心电 24-bit $\Sigma\text{-}\Delta$ ADC、`DAC8562` 等精密转换器 |
| **Mode 2** | `1` | `0` | 高电平 (`1`) | **下降沿 ($\downarrow$)** | 上升沿 ($\uparrow$) | 少数早期 Motorola/Freescale 专用外设 |
| **Mode 3** | `1` | `1` | 高电平 (`1`) | **上升沿 ($\uparrow$)** | 下降沿 ($\downarrow$) | Bosch/TDK 六轴 IMU (`BMI270`/`ICM-42688`)、ADI `ADXL345`/`AD7124`（常兼容 Mode 0/3） |

> **为什么 `W25Qxx` Flash 和许多 IMU 同时支持 Mode 0 和 Mode 3？** 因为对于从机而言，Mode 0 和 Mode 3 **都是在 `SCK` 上升沿采样 `MOSI`、在 `SCK` 下降沿更新 `MISO`**，区别仅仅在于 `CS` 拉低前 `SCK` 停在低还是高！

---

## 3. 高速 SPI 时序瓶颈推导：`MISO` 双程往返延迟不等式与手算算例

### 3.1 为什么高速 SPI 永远先死在 `MISO`（主收从发），而不是 `MOSI`（主发从收）？

- 在 **`MOSI`（主机 $\to$ 从机）** 方向上，时钟 `SCK` 和数据 `MOSI` 同由主机发出、同向沿 PCB 传播（Source-Synchronous 源同步传输），走线延迟与隔离器延迟相互抵消，极易满足从机建立时间。
- 但在 **`MISO`（从机 $\to$ 主机）** 方向上，时钟必须先从主机传到从机，触发从机内部移位寄存器翻转输出，数据再逆向传回主机，并在**仅仅半个时钟周期（$0.5 T_{\text{SCK}}$，假设占空比 $50\%$）后的采样边沿到来前**满足主机的输入建立时间 $t_{\text{su(MI)}}$！

由此得到决定 SPI 物理最高时钟频率上限的 **半周期双程往返建立时间不等式**：

$$0.5 \cdot T_{\text{SCK}} - \Delta t_{\text{duty}} \ge t_{\text{pd, trace(SCK)}} + t_{\text{iso(fwd)}} + t_{v\text{(slave, SCK}\to\text{MISO)}} + t_{\text{pd, trace(MISO)}} + t_{\text{iso(rev)}} + t_{\text{su(master, MI)}}$$

其中：
- $t_{v\text{(slave)}}$：从机时钟边沿到 `MISO` 数据有效输出的最大延迟（Clock-to-Out Valid Time）；
- $t_{\text{su(master, MI)}}$：主机 `MISO` 引脚相对主机内部采样沿的最小建立时间；
- $t_{\text{iso(fwd)}}, t_{\text{iso(rev)}}$：正向（`SCK`）与反向（`MISO`）经过数字隔离器或电平转换芯片的最大传播延迟；
- $\Delta t_{\text{duty}}$：时钟占空比偏离 $50\%$ 吃掉的半周期时间（如 $45\%/55\%$ 占空比损失 $0.05 T_{\text{SCK}}$）。

### 3.2 不跳步手算算例：直连 vs 串联数字隔离器（`ISO7741`）的最高速率断崖

**硬件参数实查**：
- **MCU 主机（STM32F407 `SPI1`）**：查 `DS8626` 表 61 得主机输入建立时间 $t_{\text{su(MI)}} = 4.0\text{ ns}$，时钟占空比最坏偏差折算系数取 $0.45 T_{\text{SCK}}$（留 $5\%$ 占空比容差）；
- **SPI 从机（Winbond `W25Q64JV`，$3.3\text{ V}$，$30\text{ pF}$ 负载）**：查数据手册 AC 表得 `CLK` 下降沿到 `DO` 输出有效最大延迟 $t_{\text{CLQV}} = t_{v\text{(slave)}} = 7.0\text{ ns}$；
- **PCB FR-4 走线（单程 $10\text{ cm}$）**：微带线传播速度约 $15\text{ cm/ns}$（$66\text{ ps/cm}$），单程延迟 $t_{\text{trace}} = 0.66\text{ ns}$，往返 $2 t_{\text{trace}} \approx 1.32\text{ ns}$。

1. **工况 A：板内无隔离直连（$t_{\text{iso}} = 0$）**：

    $$0.45 \cdot T_{\text{SCK}} \ge 7.0 + 4.0 + 1.32 = 12.32\text{ ns} \implies T_{\text{SCK, min}} = \frac{12.32\text{ ns}}{0.45} \approx 27.38\text{ ns}$$

    理论最高安全时钟频率 $f_{\text{SCK, max}} = \frac{1}{27.38\text{ ns}} \approx \mathbf{36.5\text{ MHz}}$（故 STM32F4 APB2 $84\text{ MHz}$ 二分频跑 $42\text{ MHz}$ 在高温满载下其实已经擦边违约，四分频 $21\text{ MHz}$ 则留有 $11.5\text{ ns}$ 充裕建立时间余量！）。
2. **工况 B：中间串联一颗工业数字隔离器 TI `ISO7741`（查手册最大单向传播延迟 $t_{\text{pd, max}} = 16.0\text{ ns}$）**：
    正向 `SCK` 穿过隔离器耗去 $16.0\text{ ns}$，反向 `MISO` 穿回隔离器又耗去 $16.0\text{ ns}$，双程净增 $32.0\text{ ns}$！

    $$0.45 \cdot T_{\text{SCK, iso}} \ge 12.32 + 2 \times 16.0 = 44.32\text{ ns} \implies T_{\text{SCK, iso}} \ge 98.49\text{ ns}$$

    最高可靠 SPI 时钟频率瞬间暴跌至 **$f_{\text{SCK, iso, max}} = \mathbf{10.15\text{ MHz}}$**！
    > **工程破局方案**：若隔离后仍需跑 $25\text{–}40\text{ MHz}$，一是选用支持 **接收端延迟采样相位补偿（Delayed Rx Clock / Rx Sample Delay，如 STM32H7/NXP FlexSPI 内部可将主机采样点延后一整拍整周期 $T_{\text{SCK}}$）** 的高级 SPI 控制器，直接将时序预算从 $0.5 T_{\text{SCK}}$ 翻倍放宽到 $1.0 T_{\text{SCK}}$；二是采用带回环时钟通道（Loopback Return SCK）的五通道隔离器架构。

---

## 4. 生产级 C 实现：严格防片选截断 + 全双工 DMA 异步收发

```c
#include "stm32f4xx.h"
#include <stdint.h>
#include <stdbool.h>

/* 软件控制 CS 时的寄存器级全双工单字节/短包交换：
 * 核心防坑：绝对不能在 TXE=1 时就拉高 CS！必须等 RXNE=1 读空移位返回字节且 BSY=0 后再释放 CS！ */
bool spi1_transfer_poll_safe(GPIO_TypeDef *cs_port, uint16_t cs_pin,
                             const uint8_t *tx_buf, uint8_t *rx_buf, uint32_t len) {
    /* 1. 原子拉低片选 CS，并满足 t_CSS (CS Setup Time, 典型 >= 5-20 ns，168 MHz 下 4 个 NOP ~24 ns) */
    cs_port->BSRR = (uint32_t)cs_pin << 16U;
    __NOP(); __NOP(); __NOP(); __NOP();

    /* 清空可能残留的旧 RXNE / OVR 标志（依次读 DR 和 SR） */
    (void)SPI1->DR;
    (void)SPI1->SR;

    for (uint32_t i = 0; i < len; i++) {
        while ((SPI1->SR & SPI_SR_TXE) == 0U) {}
        *((__IO uint8_t *)&SPI1->DR) = (tx_buf != 0) ? tx_buf[i] : 0xFFU;

        /* 严格等待本字节 8 个时钟移位彻底完成并收到对端移回的字节 */
        while ((SPI1->SR & SPI_SR_RXNE) == 0U) {}
        uint8_t d = *((__IO uint8_t *)&SPI1->DR);
        if (rx_buf != 0) {
            rx_buf[i] = d;
        }
    }

    /* 2. 确保总线彻底空闲 (BSY == 0) 并满足 t_CSH 保持时间后，再原子拉高 CS！ */
    while ((SPI1->SR & SPI_SR_BSY) != 0U) {}
    __NOP(); __NOP(); __NOP(); __NOP();
    cs_port->BSRR = (uint32_t)cs_pin;
    return true;
}
```

> **STM32F7/H7/G4 额外注意**：在带 32-bit 内部打包 FIFO 的新版 SPI 外设上，执行 8-bit 单字节写入时**必须强转为 8-bit 指针 `*((__IO uint8_t *)&SPI1->DR) = byte`**！若直接写 `SPI1->DR = byte`（默认 16/32 位写访问），硬件 FIFO 会以为你一次性塞进了 2 个字节（高字节为 `0x00`），无端在总线上多打出 8 个冗余时钟！

---

## 5. 真实失效边界与硬件排障铁律

1. **多从机共享总线时“未贴外部上拉的 `CS` 上电冲突”**：
    同一条 SPI 总线挂载了 SPI Flash（`CS0`）与 LoRa 射频芯片（`CS1`）。MCU 上电复位及 Bootloader 运行期间，所有 GPIO 默认处于**高阻浮空状态**！若 `CS0` 和 `CS1` 引脚在 PCB 上没有贴 $10\text{–}47\text{ k}\Omega$ 外部硬件上拉电阻，环境干扰极易使两颗芯片同时误判自己被选中，双双把各自的 `MISO` 推挽驱动器接上总线发生**电平均衡冲突与垃圾指令误写**。**所有多从机共享 SPI 总线的每根 `CS#` 线必须配置独立外部上拉电阻**。
2. **伪 SPI 从机不释放 `MISO` 高阻态**：
    部分廉价国产模块或老式显示/传感器芯片在 `CS# = 1`（未选中）时，其 `MISO/SDO` 引脚竟然**不会进入高阻态（Hi-Z）**，而是死死推挽输出低电平，把同总线上其他所有芯片的 `MISO` 全部拉死！合并多芯片共挂一条 SPI 前，必须核查每颗从机手册确认 `$t_{\text{DIS}}$（CS High to Output Hi-Z）` 参数存在，否则必须独占一条 SPI 或加三态缓冲门 `74LVC1G125`（使能端接该芯片 `CS#`）。
3. **高速单端走线源端串联阻尼匹配**：
    当 `SCK` / `MOSI` 频率超过 $20\text{ MHz}$ 且 PCB 走线长度 $>5\text{ cm}$ 时，MCU 陡峭推挽边沿会在高阻从机输入端发生全反射，使 `SCK` 边沿出现台阶回勾（Double-Clocking 双重时钟伪边沿），导致从机在一次跳变里多移了 1 位！在主机 `SCK` 与 `MOSI` 输出脚紧贴源端各串一颗 **$22\text{–}33\ \Omega$ 源端匹配电阻**（并在从机 `MISO` 输出脚源端串一颗 $22\ \Omega$），即可干净吸收反射能量。

---

## 参考文献

[1] Motorola Inc. (Freescale / NXP), *SPI Block Guide V03.06 (S12SPIV3/D)*, Original Architectural Specification, 2003.  
[2] Analog Devices, *Introduction to SPI Interface*, Analog Dialogue vol. 52, no. 3, Sep. 2018.  
[3] Texas Instruments, *Isolated SPI Bus With Clock Loopback for High-Throughput Data Acquisition*, Design Guide TIDUAT1 / SLLA549, 2021 (Round-Trip Propagation Delay & Digital Isolator Limit).  
[4] Winbond Electronics Corp., *W25Q64JV 3V 64M-bit Serial Flash Memory with Dual/Quad SPI Datasheet*, Rev. K, 2021 (AC Timing Parameters $t_{\text{CLQV}}, t_{\text{SLCH}}$ & Mode 0/3 Diagrams).  
[5] JEDEC Solid State Technology Association, *JESD216F: Serial Flash Discoverable Parameters (SFDP)*, Standard Specification, 2021.
