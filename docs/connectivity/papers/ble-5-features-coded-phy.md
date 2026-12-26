---
schema_version: '1.0'
id: ble-5-features-coded-phy
title: BLE 5.0新特性：Coded PHY与远距离通信
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - ble-connection-parameter-optimization
  - link-budget-calculation-lpwan
tags:
  - BLE
  - Coded PHY
  - LE 2M
  - 扩展广播
  - FEC
  - 远距离
  - Bluetooth 5
---
# BLE 5.0新特性：Coded PHY与远距离通信

## 1. 工程痛点：不加大发射功率，如何让蓝牙穿透两层楼板或覆盖百米园区？

在 BLE 4.0 / 4.2 时代，物理层只有唯一一种模式——**LE 1M PHY**（$1\text{ Msps}$ 符号率 GFSK 调制，无任何前向纠错编码，硬件收到 1 个错比特即导致整帧 24-bit CRC 校验失败丢包）。在农田土壤传感器、别墅跨层温控器或大型仓库胎压监测中，如果直接靠把发射功率从 $0\text{ dBm}$ 猛拉到 $+20\text{ dBm}$（$100\text{ mW}$）来扩距，不仅立刻撞死在 CR2032 纽扣电池的脉冲电流上限（$>20\text{ mA}$ 掉电）和欧洲 ETSI $+10\text{ dBm}$ 法规红线上，而且另一端手机/网关回传如果功率不对等依然构成单向死链。

**Bluetooth 5.0** 给出的物理层破局之道是新增两条截然相反的物理层跑道：
- **向更高能效与低空口占空比冲刺的 `LE 2M PHY`**：符号率翻倍至 $2\text{ Msps}$（频偏拉大至 $\pm 370\text{ kHz}$），发送相同字节的射频开窗时间直接砍半；
- **向极限弱信号灵敏度冲刺的 `LE Coded PHY`**：**完全不改变 $1\text{ Msps}$ 物理射频符号率与 $2\text{ MHz}$ 信道滤波器（免重做模拟射频前端！）**，通过在基带串联 **码率 $1/2$ 前向纠错卷积码（FEC）+ $1:4$ 序列扩频映射器（Pattern Mapper）**，用 **$S=2$（$500\text{ kbps}$）或 $S=8$（$125\text{ kbps}$）** 的速率折损换取最高 **$+12\text{ dB}$ 链路预算增益（自由空间视距距离理论翻 $4$ 倍）**。

---

## 2. LE Coded PHY 帧字节/比特编码流水线与包结构

在 LE Coded PHY 中，并不是整帧所有字段都按同一倍率编码——为了让接收机在极低信噪比下先可靠锁定帧头并识别当前载荷究竟是 $S=2$ 还是 $S=8$，蓝牙 5.0 设计了**分段变编码率物理帧结构**：

```text
|<------------------------ FEC Block 1 (强制固定按 S=8 编码, 125 kbps) ------------------------>|<- FEC Block 2 (S=2 或 S=8) ->|
+--------------------+------------------------+------------------+------------------+-----------+------------------+-----------+
|   Preamble (80us)  |   Access Address       |  Coding Indicator|   TERM1 (3 bits) |  PDU      |   CRC (24 bits)  |   TERM2   |
| 10x "00111100" 序列 |  32b -> 256us (@S=8)   | 2b -> 16us (@S=8)| 卷积归零 -> 24us |  N Bytes  |  硬件多项式校验  |  (3 bits) |
|  (未经 FEC, 原生1M)|                        | 00b=>S=8,01b=>S=2|                  | (2~257 B) |                  |  卷积归零 |
+--------------------+------------------------+------------------+------------------+-----------+------------------+-----------+
  总固定前导与同步头耗时 = 80 + 256 + 16 + 24 = 376 μs (对比 LE 1M 的 8+32=40 μs 膨胀了 9.4 倍!)
```

### 2.1 两级基带信号处理：卷积编码（FEC）$\rightarrow$ 扩频图案映射（Pattern Mapper）

每输入 $1\text{ bit}$ 原始信息比特（经白化器 Whitening 去长连 0/1 后），依次穿过两级数字基带模块才送入 $1\text{ Msps}$ GFSK 调制器：

```text
原始白化比特 b_k (1 bit)
   │
   ▼  [第一级: 约束长度 K=4、码率 R=1/2 非系统卷积编码器]
   │   生成多项式 G0 = 1 + D + D^2 + D^3 (八进制 17), G1 = 1 + D^2 + D^3 (八进制 15)
   ├──> 输出 2 个编码比特 (c_0, c_1)  [提供约 +3.5 ~ 4.5 dB 维特比软判决编码增益!]
   │
   ▼  [第二级: Pattern Mapper 序列扩频映射器 (由 CI 指示 S=2 或 S=8)]
   ├── 若 S = 2 (500 kbps): 直通映射 1 个编码比特 -> 1 个射频符号 (1 bit 原始数据占 2 个 1Msps 符号 = 2 μs)
   └── 若 S = 8 (125 kbps): 每个编码比特展开为 4 个射频符号:
            编码比特 '0' ──> 符号序列 "0011" (4 μs)
            编码比特 '1' ──> 符号序列 "1100" (4 μs)
       (即 1 bit 原始数据 = 2 编码比特 × 4 符号 = 8 个 1Msps 射频符号 = 8 μs, 额外再赚 10·log10(4) = +6.02 dB 处理增益!)
```

---

## 3. 定量手算算例：链路预算扩距倍数与“扩距反而更费电”的能耗账本

### 3.1 算例一：灵敏度提升 $+12\text{ dB}$ 到底在自由空间与室内穿墙分别扩距多少倍？

以业界标杆 BLE SoC **Nordic nRF52840 / nRF54L15** 数据手册实测接收灵敏度（$\text{BER} = 0.1\%$）为例：
- **LE 2M PHY**：$S_{\min, 2\text{M}} = -92\text{ dBm}$（带宽翻倍噪底抬高 $3\text{ dB}$）；
- **LE 1M PHY**：$S_{\min, 1\text{M}} = -95\text{ dBm}$；
- **LE Coded $S=2$（$500\text{ kbps}$）**：$S_{\min, S2} = -99\text{ dBm}$（纯卷积码增益 $\Delta G = +4\text{ dB}$）；
- **LE Coded $S=8$（$125\text{ kbps}$）**：$S_{\min, S8} = -103\text{ dBm}$（对比经典 BLE 4.x 标准基线 $-91\sim -95\text{ dBm}$ 提升 **$+8 \sim +12\text{ dB}$**；加上 BLE 5.0 将最大允许发射功率从 $+10\text{ dBm}$ 放宽至 $+20\text{ dBm}$，总链路预算最大可扩展 $+20\text{ dB}$ 以上）。

设发射功率固定不变，采用对数距离路径损耗模型 $\text{PL}(d) = \text{PL}(d_0) + 10 n \log_{10}(d / d_0)$，则链路预算增加 $\Delta L\ (\text{dB})$ 带来的覆盖距离倍率 $\frac{d_{\text{new}}}{d_{\text{old}}} = 10^{\frac{\Delta L}{10 n}}$ **强烈取决于环境路径损耗指数 $n$**：
1. **户外开阔地视距（自由空间 $n = 2.0$，取 $\Delta L = 12\text{ dB}$）**：

    $$\frac{d_{S8}}{d_{1\text{M}}} = 10^{\frac{12}{10 \times 2.0}} = 10^{0.60} \approx \mathbf{3.98\times} \quad (\text{即经典的“4 倍距离”由来！})$$

2. **办公楼/住宅室内隔墙多径环境（典型衰减指数 $n = 3.5$，实测芯片增益 $\Delta L = 8\text{ dB}$）**：

    $$\frac{d_{S8}}{d_{1\text{M}}} = 10^{\frac{8}{10 \times 3.5}} = 10^{0.2286} \approx \mathbf{1.69\times}$$

    **工程真相**：在混凝土楼宇内部，不要轻信宣传页上的“距离翻 4 倍”——隔墙场景下 Coded $S=8$ 的真实收益是把通信半径从 $20\text{ m}$ 稳步推到 **$34\text{ m}$（多穿透 1~2 堵砖墙）**，消除边缘房间的断连死角。

### 3.2 算例二：发送同一帧 30 字节传感载荷的空口时长与电池电荷惩罚

**Coded PHY 绝不能滥用为默认模式**！我们来精确手算发送一帧携带 $20\text{ B}$ GATT 数据（含 L2CAP 4B + ATT 3B + LL Header 2B + MIC 4B $\Rightarrow$ LL PDU 总长 $33\text{ B} = 264\text{ bits}$）在三种物理层上的精确空口发射时长 $T_{\text{air}}$ 与单包耗电（设 $+0\text{ dBm}$ 发射电流均为 $I_{\text{TX}} = 5.0\text{ mA}$）：

1. **LE 2M PHY（$0.5\ \mu\text{s/bit}$，2B 前导码 16b）**：

    $$T_{\text{air, 2M}} = (16 + 32 + 264 + 24) \times 0.5\ \mu\text{s} = 336 \times 0.5 = \mathbf{168\ \mu\text{s}}, \quad Q_{\text{2M}} = 5.0\text{ mA} \times 0.168\text{ ms} = \mathbf{0.84\ \mu\text{C}}$$

2. **LE 1M PHY（$1.0\ \mu\text{s/bit}$，1B 前导码 8b）**：

    $$T_{\text{air, 1M}} = (8 + 32 + 264 + 24) \times 1.0\ \mu\text{s} = \mathbf{328\ \mu\text{s}}, \quad Q_{\text{1M}} = 5.0\text{ mA} \times 0.328\text{ ms} = \mathbf{1.64\ \mu\text{C}}$$

3. **LE Coded PHY $S=8$（固定头 $376\ \mu\text{s}$ + Block 2 每比特 $8\ \mu\text{s}$）**：

    $$T_{\text{air, S8}} = 376\ \mu\text{s} + (264\text{ PDU} + 24\text{ CRC} + 3\text{ TERM2}) \times 8\ \mu\text{s} = 376 + 291 \times 8 = \mathbf{2{,}704\ \mu\text{s}} \approx \mathbf{2.70\text{ ms}}$$

    $$Q_{S8} = 5.0\text{ mA} \times 2.704\text{ ms} = \mathbf{13.52\ \mu\text{C}}$$

**算例警示**：切到 Coded $S=8$ 后，发同一包数据的射频耗电直接是 LE 2M PHY 的 **$16.1$ 倍**！如果在信号本就良好的近距离一直锁死在 Coded $S=8$，不仅白白烧光纽扣电池，还会因单包霸占信道长达 $2.7\text{ ms}$ 导致在 2.4 GHz Wi-Fi 密集区被宽带帧腰斩碰撞的概率飙升。生产固件必须通过 `HCI_LE_Set_PHY` 根据实测 RSSI 动态升降档（近距默认 `2M PHY` 省电，仅当 $\text{RSSI} < -85\text{ dBm}$ 时降级至 `Coded S=8` 保连接）。

---

## 4. 扩展广播（Extended Advertising）绑定与兼容性失效边界

1. **Coded PHY 无法使用传统 31 字节广播帧发现**：经典 BLE `ADV_IND` 在 37/38/39 主广播信道上强制硬编码只能跑 `LE 1M PHY`。要想在未建连广播阶段就获得 Coded $S=8$ 的百米发现距离，**必须启用 BLE 5.0 扩展广播（Extended Advertising）**：在 37/38/39 主信道用 Coded $S=8$ 发送极短指针帧 `ADV_EXT_IND`（内含 `AuxPtr` 指向 0~36 数据信道上的精确中心频率与微秒偏移），再跳到数据信道发 `AUX_ADV_IND`（单链支持最高 $254\text{ B}$，链式拼接高达 $1650\text{ B}$）并发起 `AUX_CONNECT_REQ` 建连。
2. **手机端硬件支持碎片化的残酷现实**：不是标着“Bluetooth 5.0/5.2”的智能手机就一定支持 `LE Coded PHY`！在蓝牙核心规范中，`LE 2M PHY` 和 `LE Coded PHY` 均为**可选特性（Optional Features）**——大量中低端手机及早期 iOS 机型出于 Wi-Fi/BT 共存天线抢占时间考量（Coded $S=8$ 一包占天线数毫秒严重抢 Wi-Fi 时隙），在控制器固件层直接阉割了 `LE Coded PHY` 支持（Android 需在代码中显式调用 `BluetoothAdapter.isLeCodedPhySupported()` 返回 `true` 才能启用）。因此 **Coded PHY 最可靠的落地场景是“自研边缘蓝牙网关 $\leftrightarrow$ 远距蓝牙传感器”的双端可控闭环**，做手机直连产品前必须查验目标机型兼容矩阵。

---

## 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification Version 5.0 / 5.4*, Vol. 6, Part B, Section 2.2 & Section 3 (LE Coded PHY Bit Stream Processing), 2016–2023.  
[2] Nordic Semiconductor, *nRF52840 / nRF54L15 Product Specification — Radio Receiver Sensitivity and Current Consumption*, v1.8, 2023–2024.  
[3] M. Woolley, *Bluetooth 5: Go Faster, Go Further — Technical Overview of 2M, Coded PHY, and Advertising Extensions*, Bluetooth SIG White Paper, 2018.  
[4] Android Open Source Project, `BluetoothAdapter.isLeCodedPhySupported()` API Reference & Compatibility Definition Document (CDD).
