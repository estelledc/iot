---
schema_version: '1.0'
id: lora-chip-architecture
title: LoRa 芯片架构深度解析
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lora-module-sx1276-register
tags:
  - LoRa
  - CSS
  - SX1262
  - SX1276
  - LPWAN
  - 链路预算
  - Semtech
---
# LoRa 芯片架构深度解析

传统 FSK（频移键控）无线收发器在 Sub-GHz 频段（如 $433/868/915\text{ MHz}$）要想把覆盖距离从 $500\text{ m}$ 拉长到 $10\text{ km}$，要么把发射功放（PA）功率强行推高到瓦级（瞬间抽干电池且违反各国 ISM 频段 $+14\sim +22\text{ dBm}$ 法规上限），要么把接收带宽压窄到几百赫兹（需要极其昂贵的高稳 TCXO 晶振防止频偏丢锁）。

**LoRa（Long Range）物理层芯片**（Semtech SX127x / SX126x / LR11xx 家族[1][2]）采用专有的**啁啾扩频调制（Chirp Spread Spectrum, CSS）**：用线性扫频信号把每个符号的能量在时间与频谱上拉宽，使接收机能在**信号功率比热噪声地板还低 $20\text{ dB}$（负信噪比 $\text{SNR} = -20\text{ dB}$！）**的极端环境下依然准确解调，配合片内低噪接收机与高效开关电源架构，单颗 $3.6\text{ V}$ 电池即可在合法低发射功率下打通 **$150\sim 170\text{ dB}$ 超大链路预算**[1][2][3]。

---

## 1. CSS 线性调频扩频机理与符号解调数学本质

### 1.1 一个 LoRa 符号如何承载 $\text{SF}$ 比特并实现负信噪比解调？

给定信道带宽 $BW \in \{125, 250, 500\}\text{ kHz}$ 与扩频因子 $\text{SF} \in \{7, 8, 9, 10, 11, 12\}$，一个 LoRa 符号持续时间 $T_s$ 内包含 $M = 2^{\text{SF}}$ 个码片（Chip，码片速率 $R_c = BW$），因此单个符号时长严格为[3]：

$$T_s = \frac{2^{\text{SF}}}{BW}$$

- **基准上啁啾（Base Up-Chirp）**：频率在 $T_s$ 内从 $-BW/2$ 线性均匀扫到 $+BW/2$；
- **信息编码（循环频移）**：把 $\text{SF}$ 比特整数符号 $s \in \{0, 1, \dots, 2^{\text{SF}} - 1\}$ 映射为起始频率偏移 $f_0 = -\frac{BW}{2} + s\frac{BW}{2^{\text{SF}}}$，扫到 $+BW/2$ 后瞬间卷绕回 $-BW/2$ 继续扫完剩余时间；
- **接收端解调（De-chirp + $2^{\text{SF}}$ 点 FFT）**：接收机将收到的含噪信号乘以本地共轭下啁啾（Down-Chirp），神奇的代数抵消发生了——原本随时间线性扫频的信号瞬间坍缩成一根**频率恒定为 $f_s = s \cdot \frac{BW}{2^{\text{SF}}}$ 的单音正弦波**！对其做 $2^{\text{SF}}$ 点复数 FFT，所有 $2^{\text{SF}}$ 个采样点的信号能量相干汇聚到第 $s$ 根频谱峰上（能量放大 $2^{\text{SF}}$ 倍），而宽带高斯白噪声依然均匀铺在全部 $2^{\text{SF}}$ 根频谱线上，直接白赚 **$10\log_{10}(2^{\text{SF}}) \approx 3.01 \cdot \text{SF}\text{ dB}$ 处理增益**（且频偏只引起整体频谱索引平移，由前导码同步锁定，对廉价 $\pm 20\text{ ppm}$ 晶振极其宽容！）。

```text
   射频天线 ──► [片外天线开关 + 匹配] ──► [低噪放 LNA (NF≈5~6dB)] ──► [正交混频器 I/Q + 分数-N PLL]
                                                                               │
   MCU SPI ◄──► [状态机/指令引擎 + 256B FIFO] ◄── [De-chirp + FFT 解调 + 格雷解码 + 汉明 FEC] ◄── [Σ-Δ ADC]
```

### 1.2 两代经典芯片架构跃迁：SX1276 vs SX1262 vs LR1110

从第一代 `SX1276` 升级到第二代 `SX1262`[1][2] 并非小修小补，而是射频与电源微架构的代际跨越：

| 核心架构指标 | **SX1276 / SX1278（第一代）**[1] | **SX1262（第二代主力）**[2] | **LR1110 / LR1121（第三代多模）** |
|---|---|---|---|
| **接收连续电流 $I_{\text{RX}}$** | $10.8\sim 12.0\text{ mA}$（全内部 LDO 供电） | **$4.6\text{ mA}$**（内置高效 **DC-DC Buck**，接收能耗直降 $58\%$！） | $4.6\sim 5.7\text{ mA}$ |
| **发射功放最大输出与效率** | $+14\text{ dBm}$ (`RFO`) / $+20\text{ dBm}$ (`PA_BOOST`, $120\text{ mA}$) | **$+22\text{ dBm}$**（集成高效率 PA，$+22\text{ dBm}$ 仅 $118\text{ mA}$，$+14\text{ dBm}$ 仅 **$45\text{ mA}$**） | $+22\text{ dBm}$ Sub-GHz + $2.4\text{ GHz}$ / S 频段卫星 |
| **物理接口控制模型** | 传统**直接寄存器地址读写**（`RegOpMode` 等 100+ 寄存器） | **基于指令码（Command-based）的片内协处理器 API**（`SetTx`, `SetRx`, `BUSY` 引脚握手） | 同 SX126x 指令架构，外加片上 **GNSS + Wi-Fi 扫描器**与硬件 AES 加密引擎 |
| **扩频因子与频段覆盖** | SF6～SF12；单芯片分高低频引脚 | **SF5～SF12**（新增 SF5 提速）；全频段 $150\sim 960\text{ MHz}$ 连续覆盖 | Sub-GHz + $2.4\text{ GHz}$ + S 频段（支持卫星直连） |
| **占板面积与 BOM** | $6\times 6\text{ mm}$ QFN-28 | **$4\times 4\text{ mm}$ QFN-24**，外围匹配元件大幅精简 | $5\times 5\text{ mm}$ QFN-32 |

---

## 2. 最小可跟算例：接收灵敏度推导、SF 阶梯空口时间与链路预算手算

依据 Semtech 官方应用笔记 **AN1200.22**[3] 与 **SX1262 数据手册**[2]，LoRa 接收灵敏度 $S_{\text{RX}}$（$\text{dBm}$）的物理公式为：

$$S_{\text{RX}} = -174\text{ dBm/Hz} + 10\log_{10}(BW_{\text{Hz}}) + \text{NF}_{\text{chip}} + \text{SNR}_{\text{demod}}(\text{SF})$$

式中 $-174\text{ dBm/Hz}$ 为室温 $290\text{ K}$ 热噪声功率谱密度 $k_B T$，SX1262 典型接收噪声系数 $\text{NF}_{\text{chip}} \approx 5.0\sim 6.0\text{ dB}$，各扩频因子对应的解调门限 $\text{SNR}_{\text{demod}}$ 为：SF7 $= -7.5\text{ dB}$、SF8 $= -10.0\text{ dB}$、SF9 $= -12.5\text{ dB}$、SF10 $= -15.0\text{ dB}$、SF11 $= -17.5\text{ dB}$、SF12 $= -20.0\text{ dB}$[2][3]。

### 2.1 第一步：核算 $BW = 125\text{ kHz}$ 下 SF7 vs SF12 的灵敏度与链路预算

带宽噪声项：$10\log_{10}(125,000) = \mathbf{50.97\text{ dB}}$；取 $\text{NF} = 6.0\text{ dB}$：
1. **SF7 ($BW = 125\text{ kHz}$)**：

    $$S_{\text{RX}}(\text{SF7}) = -174 + 50.97 + 6.0 + (-7.5) = \mathbf{-124.5\text{ dBm}}$$

2. **SF12 ($BW = 125\text{ kHz}$)**：

    $$S_{\text{RX}}(\text{SF12}) = -174 + 50.97 + 6.0 + (-20.0) = \mathbf{-137.0\text{ dBm}}$$

    配合 SX1262 最大 $+22\text{ dBm}$ 发射功率（中国 CN470 / 美国 US915 法规允许范围），**最大耦合损耗（MCL / 链路预算）高达 $22 - (-137) = \mathbf{159.0\text{ dB}}$**！（在自由空间中每增加 $6\text{ dB}$ 距离翻倍，相比 SF7 赚到的 $12.5\text{ dB}$ 灵敏度可把视距覆盖距离直接拉长 $4.2$ 倍！）。

### 2.2 第二步：赚这 $12.5\text{ dB}$ 灵敏度的真实代价——空口时间（ToA）与能耗暴涨 $24$ 倍！

传输同样一包 $20\text{ Bytes}$ 载荷（前导码 $8$ 符号、显式包头、编码率 $\text{CR} = 4/5$）：
- **SF7 ($BW = 125\text{ kHz}$)**：单符号时长 $T_s = \frac{128}{125,000} = \mathbf{1.024\text{ ms}}$，整包空口时间 $\text{ToA}_{\text{SF7}} \approx \mathbf{56.6\text{ ms}}$；在 $+14\text{ dBm}$（$45\text{ mA} @ 3.3\text{ V} = 148.5\text{ mW}$）下发射单包耗能仅为 **$8.40\text{ mJ}$**。
- **SF12 ($BW = 125\text{ kHz}$)**：单符号时长 $T_s = \frac{4096}{125,000} = \mathbf{32.768\text{ ms}}$（必须开启低数据率优化 LDRO 防止符号期内晶振频偏漂出频格！），整包空口时间暴涨至 **$\text{ToA}_{\text{SF12}} \approx \mathbf{1,318.9\text{ ms}}$（$1.32\text{ 秒}$！）**，单包发射耗能飙升至 **$195.9\text{ mJ}$**（耗电暴增 **$23.3$ 倍**！），且在欧洲 ETSI $1\%$ 占空比法规下每发一包必须强制静默 $131\text{ s}$！
因此，工程上必须启用 **ADR（自适应速率调整）**：能用 SF7 通话的近场节点绝不要死锁在 SF12 浪费电量并堵死公共信道。

---

## 3. 失效边界与工程代价

1. **SF11/SF12 长符号期的晶振温漂失锁（必须换 TCXO 或开 LDRO）**：在 SF12 / $BW=125\text{ kHz}$ 下单符号长达 $32.77\text{ ms}$，FFT 频格宽度仅 $\Delta f = 30.5\text{ Hz}$。发射机上电瞬间 PA 发热会引起普通无源石英晶振在 $1\text{ s}$ 内产生数 ppm 瞬态频漂（在 $868\text{ MHz}$ 处 $1\text{ ppm} = 868\text{ Hz}$，远超 $30.5\text{ Hz}$！）。窄带宽（$BW \le 62.5\text{ kHz}$）或高 SF 户外宽温节点必须使用**温补晶振（TCXO，$\pm 1.5\sim 2.5\text{ ppm}$）**并开启芯片的 `LowDataRateOptimize (LDRO)` 模式（舍弃每符号最低 2 bit 换取 $4\times$ 频漂容忍度）[2][3]。
2. **SX1262 内部 DC-DC 电感漏焊导致上电不工作**：SX1262 切换至高效 `DC-DC` 模式省电 $50\%$ 的前提是 `DCC_SW` 与 `VREG` 引脚之间焊接了一颗符合手册 ESR 与饱和电流要求的 $15\,\mu\text{H}$ 绕线功率电感；若 BOM 漏焊该电感却在软件里发了 `SetRegulatorMode(DCDC)` 指令，内部核心电源轨直接掉零死机。
3. **同频捕获效应与极低吞吐天花板**：LoRa 虽然不同 SF 之间近似正交，但**相同 SF 的强弱两包碰撞时仅强包能靠 $+6\text{ dB}$ 捕获效应存活，弱包直接丢弃**；且全信道有效载荷速率仅 $0.3\sim 21.9\text{ kbps}$，严禁将其用于实时视频流、高频振动原始波形直传或大体积裸固件无差分 OTA。

## 参考文献

[1] Semtech Corporation, *SX1276/77/78/79: 137 MHz to 1020 MHz Low Power Long Range Transceiver Datasheet*, Rev. 7, 2020.
[2] Semtech Corporation, *SX1261/SX1262: Long Range, Low Power, Sub-GHz RF Transceiver Datasheet*, Rev. 2.1, 2021.
[3] Semtech Corporation, *Application Note AN1200.22: LoRa Modulation Basics*, Rev. 2, 2015.
[4] LoRa Alliance, *RP002-1.0.4 LoRaWAN Regional Parameters*, 2022.
