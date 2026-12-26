---
schema_version: '1.0'
id: i2c-vs-spi-selection-guide
title: I2C与SPI总线选型决策指南
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 15
prerequisites:
  - i2c-protocol-deep-dive
tags:
  - I2C
  - SPI
  - 总线选型
  - 引脚预算
  - 传感器接口
  - IoT外设
---
# I2C与SPI总线选型决策指南

设计一块无线传感节点 PCB 时，选错外设总线通常在两个阶段暴雷：要么原理图画到一半发现 QFN-32 封装的 MCU 引脚被片选线分光，连调试串口和唤醒中断脚都排不下；要么样板焊好后发现用 $400\text{ kHz}$ I2C 刷一块 $240 \times 240$ 彩屏需要近 $3\text{ 秒}/帧$，或者以 $10\text{ kSPS}$ 采集三轴振动传感器时连一半采样点都搬不出来。

I2C（Inter-Integrated Circuit）与 SPI（Serial Peripheral Interface）的根本分歧只有一句话：**I2C 用开漏两线 + 带内地址字节换取极简引脚开销；SPI 用推挽四线 + 独立硬件片选线（CS）换取十倍以上的吞吐率与全双工零协议开销**[1][2][4]。选型不是背口诀，而是把**引脚账、有效吞吐账、每次采样能耗账与板级电容账**逐笔算清。

---

## 1. 硬件拓扑与电气机制对照

### 1.1 开漏共享寻址 vs 推挽独立片选

```text
【I2C：2 根线挂 N 颗芯片，靠帧首 7-bit 地址找人】
  VDD ---> [Rp] ---+--- SCL ----+----------+----------+
  VDD ---> [Rp] ---+--- SDA ----+----+     |          |
                                |    |     |          |
                             [Slave1]   [Slave2]   [Slave3]
                             (0x48)     (0x68)     (0x76)

【SPI：3 根公共推挽线 + N 根独立 CS 片选线，靠拉低专属 CS 找人】
  MCU SCLK (推挽输出) ----------+----------+----------+
  MCU MOSI (推挽输出) ----------+----+     |          |
  MCU MISO (从机三态输出) ------+----+-----+----+     |
  MCU CS1  -------------------> [Slave1]        |     |
  MCU CS2  ----------------------------------> [Slave2]|
  MCU CS3  -----------------------------------------> [Slave3]
```

两种物理结构直接导出了以下硬性工程差异：

| 工程维度 | I2C（NXP UM10204 标准） | SPI（Motorola 事实标准） |
|----------|-------------------------|--------------------------|
| **MCU 引脚占用（挂 $N$ 个从机）** | **恒为 $2$ 脚**（`SCL` + `SDA`） | **$3 + N$ 脚**（`SCLK` + `MOSI` + `MISO` + $N \times \text{CS}$；只写屏可省 `MISO`） |
| **输出级驱动电路** | 开漏下拉 + 外部电阻 $R_p$ 上拉 | CMOS 推挽主动拉高/拉低（未选中从机的 `MISO` 必须呈高阻态 Hi-Z） |
| **时钟速率区间** | 标准 $100\text{ kHz}$、快速 $400\text{ kHz}$、Fm+ $1\text{ MHz}$（HS $3.4\text{ MHz}$ 极少用） | 传感器 $4\text{–}20\text{ MHz}$；NOR Flash / 显示屏 $40\text{–}80\text{ MHz}$ |
| **双工与帧开销** | 半双工；每字节固定 $9\text{ bits}$（含 ACK）+ 地址帧头 | 全双工移位寄存器环；每字节纯 $8\text{ bits}$，无协议层寻址头 |
| **确定性确认机制** | 硬件字节级 `ACK/NACK`（从机掉线当场可检出） | 无硬件应答（拔掉芯片时 `MISO` 悬空读回全 `0x00` 或 `0xFF`，需靠读 `WHO_AM_I` 或 CRC 校验） |
| **时钟极性与相位陷阱** | 唯一标准时序（SCL 低变、高采） | 存在 **CPOL/CPHA 四种模式（Mode 0~3）**，主从配错一拍即全帧移位错乱[2] |

### 1.2 SPI 四种时钟模式与 MISO 三态总线冲突陷阱

SPI 没有联盟强制标准，选型联调时必须核对从机手册的 `CPOL`（空闲时钟电平）与 `CPHA`（第几个边沿采样）：
- **Mode 0（`CPOL=0, CPHA=0`）**：空闲 `SCLK=0`，上升沿采样、下降沿更新（NOR Flash W25Qxx、多数传感器默认支持）。
- **Mode 3（`CPOL=1, CPHA=1`）**：空闲 `SCLK=1`，下降沿更新、上升沿采样（ADI ADXL345、Bosch BME280 等传感器兼容 Mode 0 与 Mode 3）[5]。

此外，多从机共用一条 `MISO` 时，**每颗 SPI 从机在 `CS` 为高电平时必须将 `MISO` 置于高阻三态（Tri-state）**。部分廉价外设（如早期某些 SD 卡模块上的单向电平转换缓冲器或非标芯片）在 `CS=1` 时仍推挽驱动 `MISO`，一旦与其他从机并接，两颗推挽输出级会直接对顶短路。

---

## 2. 不跳步定量对比：有效吞吐率与单次采样能耗账本

### 2.1 短帧与长帧的真实有效吞吐率手算

不能直接拿标称时钟（$400\text{ kHz}$ vs $10\text{ MHz}$）拍脑袋，必须把寄存器寻址开销算进去。

设主机需从传感器指定 8 位寄存器地址连续读取 $K$ 字节测量数据（例如读取 6 轴 IMU 的 3 轴加速度 + 3 轴角速度共 $K = 12$ 字节，或读取 Flash 页 $K = 256$ 字节）：

1. **$400\text{ kHz}$ I2C 复合读事务总耗时**
    帧序列为：`[S] + [Addr+W (9拍)] + [Reg (9拍)] + [Sr] + [Addr+R (9拍)] + K × [Data (9拍)] + [P]`。
    总时钟拍数 $N_{\text{clk}} = 27 + 9K$，每拍周期 $T_{\text{SCL}} = 2.5\text{ }\mu\text{s}$，外加起止与总线空闲时间 $t_{\text{overhead}} \approx 4\text{ }\mu\text{s}$：

    $$T_{\text{I2C}}(K) = (27 + 9K) \times 2.5\text{ }\mu\text{s} + 4\text{ }\mu\text{s} = 71.5 + 22.5K\text{ }(\mu\text{s})$$

2. **$10\text{ MHz}$ SPI 连续读事务总耗时**
    帧序列为：`CS 拉低建立 (0.2 us) + [Reg|0x80 (8拍)] + K × [Data (8拍)] + CS 拉高恢复 (0.2 us)`。
    总时钟拍数 $N_{\text{clk}} = 8 + 8K$，每拍周期 $T_{\text{SCLK}} = 0.1\text{ }\mu\text{s}$：

    $$T_{\text{SPI}}(K) = (8 + 8K) \times 0.1\text{ }\mu\text{s} + 0.4\text{ }\mu\text{s} = 1.2 + 0.8K\text{ }(\mu\text{s})$$

代入三种典型载荷长度 $K = 1, 12, 256$ 字节核算有效数据率 $\text{Goodput} = \frac{8K}{T}$：

| 业务场景（有效载荷 $K$） | $400\text{ kHz}$ I2C 事务耗时 / 有效吞吐 | $10\text{ MHz}$ SPI 事务耗时 / 有效吞吐 | 耗时差距倍数 | 工程结论 |
|--------------------------|------------------------------------------|-----------------------------------------|--------------|----------|
| **单字节状态轮询（$K=1\text{ B}$）** | $94.0\text{ }\mu\text{s}$ / **$85.1\text{ kbps}$**（效率 $21\%$） | $2.0\text{ }\mu\text{s}$ / **$4.00\text{ Mbps}$**（效率 $40\%$） | **$47\times$** | I2C 短帧被 3 字节寻址头吃掉近 $3/4$ 带宽 |
| **6 轴 IMU 单帧（$K=12\text{ B}$）** | $341.5\text{ }\mu\text{s}$ / **$281.1\text{ kbps}$**（效率 $70\%$） | $10.8\text{ }\mu\text{s}$ / **$8.89\text{ Mbps}$**（效率 $89\%$） | **$31.6\times$** | 若 IMU 采样率 $100\text{ Hz}$，I2C 总线占用仅 $3.4\%$；若 $4\text{ kHz}$ 振动采样，I2C 需 $1.37\text{ s}/秒$ **直接溢出崩溃**！ |
| **Flash 页读取（$K=256\text{ B}$）** | $5831.5\text{ }\mu\text{s}$ / **$351.2\text{ kbps}$**（效率 $88\%$） | $206.0\text{ }\mu\text{s}$ / **$9.94\text{ Mbps}$**（效率 $99\%$） | **$28.3\times$** | 刷一块 $240\times 240\times 2\text{ B}=115.2\text{ KB}$ 彩屏：I2C 需 **$2.62\text{ s}$**，SPI（$40\text{ MHz}$）仅需 **$23\text{ ms}$** |

### 2.2 电池供电节点的真实功耗误区纠正与电荷账本

一个流传极广的错误说法是：“I2C 空闲时上拉电阻一直在耗电 $V_{DD}/R_p$”。**这是错的**——I2C 总线空闲（IDLE）时，所有开漏 NMOS 均处于关断高阻态，SDA 和 SCL 电压等于 $V_{DD}$，$R_p$ 两端压差为 $0\text{ V}$，**空闲静态上拉电流为 $0\text{ A}$**（仅存在纳安级引脚漏电流）[3]。

I2C 真正的功耗劣势来自**通信期间的占空比灌电流**与**拉长 MCU 唤醒窗口的能量积分**：
设 $V_{DD} = 3.3\text{ V}$，双线各接 $R_p = 2.2\text{ k}\Omega$，每根线被拉低时流过 $I_{R_p} = 3.3 / 2200 = 1.5\text{ mA}$。在一次 12 字节 IMU 读取中（假设 SDA 平均 $50\%$ 位为 `0`、SCL $50\%$ 占空比为 `0`），双线上拉电阻平均消耗电流 $I_{\text{bus}} \approx 1.5\text{ mA}$，加上 MCU 唤醒等待期间核心电流 $I_{\text{MCU}} = 4.0\text{ mA}$：
- **I2C 单次采集耗电电荷**：$Q_{\text{I2C}} = (4.0 + 1.5)\text{ mA} \times 341.5\text{ }\mu\text{s} \approx 1.88\text{ }\mu\text{C}$。
- **SPI 单次采集耗电电荷**：推挽对 $30\text{ pF}$ 走线电容在 $10\text{ MHz}$ 下充放电动态电流 $I_{\text{dyn}} \approx C V f = 30\text{ pF} \times 3.3\text{ V} \times 10\text{ MHz} \approx 1.0\text{ mA}$，但总耗时仅 $10.8\text{ }\mu\text{s}$，MCU 读完立刻回 Deep Sleep：$Q_{\text{SPI}} = (4.0 + 1.0)\text{ mA} \times 10.8\text{ }\mu\text{s} \approx 0.054\text{ }\mu\text{C}$。

**结论**：高频周期唤醒采样的纽扣电池节点（如每秒采 100 次计步 FIFO），**SPI 单次事务总耗电只有 I2C 的约 $1/35$**，因为极短的传输时间让 MCU 和传感器迅速睡回微安态！

---

## 3. 混合总线架构与双接口器件选型实践

成熟的传感器节点几乎全采用 **“慢速环境传感走 I2C + 高吞吐存储/射频/显示走 SPI”** 的混合架构。以一颗 32 引脚超低功耗蓝牙/Sub-GHz SoC 为例：

```text
[MCU / Wireless SoC]
  |-- I2C0 (2 GPIO: SCL, SDA, Rp=2.2k)
  |     |-- SHT40   (0x44) 温湿度, 1 Hz 采样, 每次读 6 B
  |     |-- BMP390  (0x77) 气压计, 10 Hz 采样, 每次读 6 B
  |     +-- BQ27441 (0x55) 电池电量计, 0.1 Hz 轮询
  |
  +-- SPI0 (3 公共 GPIO + 3 CS = 6 GPIO, 16 MHz)
        |-- CS0: SX1262   LoRa 射频收发器（无 I2C 接口，突发读写 FIFO）
        |-- CS1: W25Q64   8 MB NOR Flash（OTA 固件镜像与断网日志缓存）
        +-- CS2: ADXL355  低噪声三轴加速度计（4 kHz ODR 振动频谱采集）
```

### 双接口传感器的硬件锁定细节

许多传感器（如 Bosch BME280、ST LSM6DSO、ADI ADXL345）在同一封装上复用 I2C 与 SPI 引脚（`SCK/SCL`、`SDI/SDA`、`SDO/ADDR`、`CS`）[5][6]：
- **切勿让 `CS` 引脚悬空**：以 BME280 为例，上电时 `CSB` 接 $V_{DDIO}$ 为 I2C 模式；但**只要运行期间 `CSB` 受到一次低电平毛刺，芯片内部状态机就会永久锁入 SPI 模式，直到下次掉电重启前不再响应任何 I2C 寻址**！因此选用 I2C 模式时，必须将双接口传感器的 `CS` 引脚直接硬连到 $V_{DDIO}$，绝不可悬空。

---

## 4. 失效边界与选型红线

1. **何时严禁选 I2C**：
    - 总聚合有效吞吐需求 $> 150\text{ kbps}$（留足总线重试与多器件余量）；
    - 走线跨越运动铰链、板间长排线（总寄生电容 $C_b > 300\text{ pF}$）或强电机干扰环境（开漏高阻态阻抗高达千欧级，极易耦合 $dV/dt$ 共模噪声，而 SPI 推挽低阻输出约 $20\text{–}50\text{ }\Omega$ 抗扰度高一个量级）；
    - 纽扣电池供电且采样唤醒频率 $\ge 50\text{ Hz}$。
2. **何时严禁全盘硬上 SPI**：
    - 挂载 $\ge 5$ 颗低速状态/环境传感器（$< 50\text{ Hz}$），且 MCU 封装无富余 GPIO 分配独立 `CS`（若强加 74HC138 译码器扩片选，不仅增加 BOM 和布线交叉，还引入译码毛刺风险）；
    - 需要跨不同子板动态插拔检测是否存在从机（I2C 发一个地址字节看 `ACK/NACK` 即可在线枚举，SPI 无统一在线检测原语）。
3. **跨板 > 50 cm 的共同禁区**：I2C 与 SPI 本质都是**单端板内（Intra-board）IC 互连总线**。一旦线缆出机壳或超过 $0.5\text{–}1\text{ m}$，SPI 推挽快边沿（$t_r \approx 2\text{ ns}$）会在未端接排线上产生剧烈过冲反射导致 `SCLK` 双触发误计数，而 I2C 会死于电容超标。板外长线应无条件切换至 **RS-485（Modbus）** 或 **CAN 总线**。

---

## 参考文献

1. NXP Semiconductors, *I2C-bus specification and user manual*, Document UM10204, Rev. 7.0, Oct. 2021.
2. Freescale / NXP Semiconductors, *SPI Block Guide V04.01*, Document S12SPIV4/D, Jul. 2004.
3. Texas Instruments, *I2C Bus Pullup Resistor Calculation*, Application Report SLVA689, Feb. 2015.
4. F. Leens, "An introduction to I2C and SPI protocols," *IEEE Instrumentation & Measurement Magazine*, vol. 12, no. 1, pp. 8–13, Feb. 2009.
5. Bosch Sensortec, *BME280 Combined humidity and pressure sensor*, Datasheet BST-BME280-DS002-15, Rev. 1.23, Jan. 2022.
6. Analog Devices, *ADXL345 3-Axis, $\pm 2\text{ g}/\pm 4\text{ g}/\pm 8\text{ g}/\pm 16\text{ g}$ Digital Accelerometer*, Datasheet Rev. G, 2022.
