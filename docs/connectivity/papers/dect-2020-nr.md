---
schema_version: '1.0'
id: dect-2020-nr
title: DECT-2020 NR：从无绳电话到工业物联网的蜕变
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - frequency-band-regulation-iot
  - zigbee-vs-thread-vs-ble-mesh
tags:
- DECT-2020 NR
- ETSI
- Mesh
- OFDM
- IMT-2020
- 工业物联网
- nRF9161
---

# DECT-2020 NR：从无绳电话到工业物联网的蜕变

## 1. 从老式无绳电话到 5G 成员：为什么要推翻重做 DECT 物理层？

传统 DECT（Digital Enhanced Cordless Telecommunications，1992 年发布）曾统治全球家庭和企业无绳电话市场超过三十年。它使用 GFSK 调制、固定 $1.728\text{ MHz}$ 信道与简单的 TDMA/TDD 时隙，专为 32 kbps 语音设计，根本无法胜任现代工业物联网对抗多径衰落、高吞吐与大规模组网的要求。

2020 年，ETSI 发布了彻底重构的新一代标准 **DECT-2020 NR（ETSI TS 103 636）**——除了保留“工作在 1.9 GHz 专用免许可频段”和“去中心化动态选频”的基因外，其**物理层与 MAC 层已完全重写**，与老式 DECT 语音设备不再后向兼容，而是直接对标 5G 工业空口标准。

---

## 2. 物理层（PHY）核心设计：CP-OFDM、灵活缩放因子与 MCS 表

与传统 IoT 短距协议（如 BLE 的 GFSK 或 Zigbee 的 O-QPSK）不同，DECT-2020 NR 在物理层全面引入了与 3GPP 5G NR 同源的现代宽带数字通信技术：

1. **循环前缀正交频分复用（CP-OFDM）**：把 $1.728\text{ MHz}$ 信道切分为多个正交子载波，借助循环前缀（Cyclic Prefix）消除工厂金属多径反射引起的符号间干扰（ISI）。
2. **可伸缩参数集（Numerology）**：通过子载波缩放因子 $\mu \in \{1, 2, 4, 8\}$ 与傅里叶变换缩放因子 $\beta \in \{1, 2, 4, 8, 12, 16\}$ 灵活组合信道带宽：
    - 基准配置（$\mu=1, \beta=1$）：子载波间隔 $\Delta f = 27\text{ kHz}$，FFT 点数 $N_{\text{FFT}} = 64$（其中 56 个有效子载波，中心 DC 置零），占用带宽 $1.728\text{ MHz}$，正好完美贴合传统 DECT 信道栅格；
    - 宽带扩展配置：可将带宽成倍扩展至 $3.456\text{ MHz}$、$6.912\text{ MHz}$ 乃至更高，满足工业视频回传或低时延无线音频需求。
3. **信道编码与自适应调制（MCS 0–11）**：控制头采用 1/2 码率 Turbo 码，数据载荷采用 Turbo 码（支持最大 12 档 MCS，从 BPSK 1/2 一直到 1024-QAM 5/6），并支持 **HARQ（混合自动重传请求，增量冗余合并）** 与最大 8 流 MIMO。

```text
DECT-2020 NR 无线帧与物理包结构（ETSI TS 103 636-3，基准配置 mu=1, beta=1）
|<------------------------- 1 Radio Frame = 10 ms ------------------------->|
+--------+--------+--------+--------+     +---------+---------+---------+
| Slot 0 | Slot 1 | Slot 2 | Slot 3 | ... | Slot 21 | Slot 22 | Slot 23 |
+--------+--------+--------+--------+     +---------+---------+---------+
  1 Slot = 0.4167 ms = 10 OFDM 符号 (每符号 41.67 us，含 4.63 us 循环前缀)

单个物理层传输包（Packet，可占 1 个或多个连续子时隙）：
+--------+--------+----------------------+----------------------------------+
|  STF   |  DF    |  PCC (物理控制信道)  |       PDC (物理数据信道)         |
| 同步头 | 导频   | 含发射机ID/MCS/长度  |    承载 MAC PDU + CRC-24 校验    |
+--------+--------+----------------------+----------------------------------+
```

---

## 3. 定量算例：基准 $1.728\text{ MHz}$ 信道下的符号时长与峰值速率

我们来手算基准配置（$\mu = 1, \beta = 1$，$1.728\text{ MHz}$ 带宽）下的物理层核心参数，验证其与协议规范的一致性：

### 3.1 OFDM 符号与循环前缀时长
- 子载波间隔 $\Delta f = 27\text{ kHz}$，有效符号时长（不含 CP）：

    $$
    T_u = \frac{1}{\Delta f} = \frac{1}{27{,}000\text{ Hz}} \approx 37.037\ \mu\text{s}
    $$

- 基准配置采用 $1/8$ 长度的循环前缀：

    $$
    T_{\text{CP}} = \frac{T_u}{8} \approx 4.630\ \mu\text{s}
    $$

- 单个 OFDM 符号总时长：

    $$
    T_{\text{sym}} = T_u + T_{\text{CP}} = 41.667\ \mu\text{s}
    $$

- 每个时隙包含 10 个 OFDM 符号，故时隙时长 $T_{\text{slot}} = 10 \times 41.667\ \mu\text{s} = 416.67\ \mu\text{s}$，24 个时隙正好拼成 $24 \times 416.67\ \mu\text{s} = 10.000\text{ ms}$ 无线帧。

### 3.2 鲁棒档位（MCS 0）vs 高速档位（MCS 4）净数据率估算
假设一个单时隙传输块（10 个符号中扣除 STF 同步、导频与 PCC 控制头后，PDC 有效数据子载波数约 $N_{\text{RE}} \approx 360$ 个资源单元，按多时隙连续传输摊薄开销后每时隙可用约 $480$ 个数据 RE）：
- **MCS 0（BPSK，1 bit/符号，码率 $R = 1/2$）**：每时隙有效信息比特约 $480 \times 1 \times 0.5 = 240\text{ bit}$，对应单流物理层速率约 $\frac{240}{0.4167\text{ ms}} \approx 576\text{ kbps}$（扣除帧间隔与保护时间后，ETSI TS 103 636-3 单流 MCS 0 典型传输块速率约 $300\text{–}450\text{ kbps}$）。
- **MCS 4（16-QAM，4 bit/符号，码率 $R = 3/4$）**：每时隙有效信息比特约 $480 \times 4 \times 0.75 = 1440\text{ bit}$，单流峰值传输块速率可达 **$\approx 3.0\text{–}3.4\text{ Mbps}$**。

可见，即便只在 $1.728\text{ MHz}$ 的最窄单信道上，DECT-2020 NR 也能提供数 Mbps 吞吐，比 250 kbps 的 IEEE 802.15.4（Zigbee/Thread）高出一个数量级，且可通过 MCS 0 + HARQ 在恶劣工厂多径环境中保底通信。

---

## 4. 协议栈分层与硬件落地（nRF9161 / nRF9151）

ETSI TS 103 636 将标准划分为精简的 4 层结构，并刻意保持上层开放（允许直接承载 IPv6/6LoWPAN 或专用工业协议）：

```text
+-------------------------------------------------------------------+
|  Application / IPv6 (6LoWPAN) / Wirepas Mesh / 自定义工业协议      |
+-------------------------------------------------------------------+
|  Convergence Layer (CVG, TS 103 636-5) : 分段重组、流控、ARQ      |
|  Data Link Control (DLC, TS 103 636-5) : 端到端路由与分段          |
+-------------------------------------------------------------------+
|  Medium Access Control (MAC, TS 103 636-4):                       |
|    簇信标、随机接入(RACH)、调度资源分配、LBT、AES-128 CTR 加密      |
+-------------------------------------------------------------------+
|  Physical Layer (PHY, TS 103 636-3):                              |
|    CP-OFDM、Turbo编码、HARQ、MCS 0-11、1.9 GHz 射频前端            |
+-------------------------------------------------------------------+
```

**硬件商业化现状**：
- **Nordic Semiconductor nRF9161 / nRF9151**：同一颗系统级封装芯片（SiP）集成了 ARM Cortex-M33 应用核与软件可配置多模基带，通过切换调制解调器固件即可在 **LTE-M / NB-IoT** 与 **DECT NR+** 之间切换。这让终端厂商能够复用同一套硬件 PCB，既能接公网蜂窝，也能在工厂/矿山/园区里切换到免流量的 NR+ 本地自组网。

---

## 5. 失效边界与工程代价

1. **OFDM 功放效率低于恒包络调制（PAPR 代价）**：BLE/LoRa 采用恒包络调制（GFSK/CSS），功放可以工作在饱和区，效率高达 40%–50%；而 CP-OFDM 具有较高的**峰均功率比（PAPR，通常 $8\text{–}10\text{ dB}$）**，发射机功放必须线性回退以防频谱再生，导致同等发射功率（如 $+19\text{ dBm}$）下发射电流明显高于 Sub-GHz FSK 芯片。因此超低功耗电池节点必须严格压缩发射占空比。
2. **基带计算复杂度更高**：CP-OFDM FFT 与 Turbo/HARQ 解码要求芯片具备专用基带加速器与更高主频，单芯片 BOM 成本高于普通 $1$ 美元级的 BLE 或 802.15.4 SoC，不适合极其价格敏感的消费类开关/温湿度贴片。
3. **1.9 GHz 穿墙损耗略高于 Sub-GHz**：按自由空间路径损耗公式，1.9 GHz 比 868 MHz 多出约 $6.8\text{ dB}$ 的传播损耗；在超广域农田或地下井盖单跳覆盖场景，穿透深度不如 470/868 MHz LoRa，需要靠多跳 Mesh 弥补覆盖。

---

## 6. 参考资料

- ETSI TS 103 636-3 V1.5.1, *DECT-2020 New Radio (NR); Part 3: Physical layer*, 2024.
- ETSI TS 103 636-4 V1.5.1, *DECT-2020 New Radio (NR); Part 4: MAC layer*, 2024.
- ETSI TS 103 636-5 V1.5.1, *DECT-2020 New Radio (NR); Part 5: DLC and Convergence layer*, 2024.
- Nordic Semiconductor, *nRF9161 / nRF9151 Product Specification & DECT NR+ PHY Technical Brief*, 2024.
