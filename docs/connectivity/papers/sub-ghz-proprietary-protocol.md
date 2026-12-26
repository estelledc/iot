---
schema_version: '1.0'
id: sub-ghz-proprietary-protocol
title: Sub-GHz私有协议设计与频段规划
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - sub-ghz-band-comparison
tags:
  - 私有协议
  - Sub-GHz
  - 频段规划
  - FSK
  - 低功耗
  - 帧设计
  - ISM
---
# Sub-GHz私有协议设计与频段规划

## 1. 工程痛点：为什么许多垂直工业传感器放弃 LoRaWAN / Zigbee，选择自研 Sub-GHz 私有协议？

虽然 LoRaWAN、Wi-SUN 和 Zigbee 生态成熟，但在电子价签（ESL）、工业无线急停按钮、农田阀门集群与低成本胎压监测（TPMS）中，标准协议栈的通用性反而成了沉重包袱：

1. **协议头与状态机开销过大**：LoRaWAN 一帧最小 MAC 头占 $13\ \text{Bytes}$，入网 OTAA 需双向握手；Wi-SUN 跑满 6LoWPAN + RPL + EAP-TLS 认证需要 $\ge 128\ \text{KB}$ Flash 与数秒入网同步。而一颗温湿度/门磁私有节点往往只需要发 **$4\ \text{Bytes}$ 有效载荷**、芯片是仅 $16\ \text{KB}$ Flash 的超低价 MCU + 通用 2-GFSK 射频芯片（如 TI CC1101/CC1310、Silicon Labs Si4463/EFR32FG、AX5043）。
2. **自定义超低延迟或非标省电唤醒需求**：标准协议的固定接收窗（如 LoRaWAN Class A 必须死等 $1\ \text{s}$ 才开 RX1）或固定心跳周期无法适配毫秒级无线按钮急停或“超短前导码侦听（WOR）”定制需求。

然而，手写私有 Sub-GHz 协议最容易踩坑的地方在于**物理层带宽规划与接收机晶振频偏失配**——写不好不是丢包率飙升，就是收发机在冬夏高低温下集体失联。

---

## 2. 私有 Sub-GHz 协议帧结构、物理层调制与信道规划硬规范

### 2.1 一帧工业级 2-GFSK 私有数据包的标准字节解剖

```text
+------------------+-------------------+--------+--------+---------------+---------+--------+
| Preamble (前导码) | Sync Word (同步字) | Length | Addr/  | Payload (加密  | Mic/Tag | CRC-16 |
|   4 ~ 8 Bytes    |    4 Bytes (32b)  |  (1 B) | Seq(3B)|  + PN9 白化)  |  (4 B)  | (2 B)  |
+------------------+-------------------+--------+--------+---------------+---------+--------+
|   0xAA / 0x55    | 高自相关尖峰码字   | <-------- 经 AES-128-CCM 认证加密与白化 ---------> |
```

每个字段背后都有不可省略的物理电路理由：
1. **Preamble（前导码，如交替 `10101010`）**：不是为了“打招呼”，而是给接收机模拟/数字前端留出物理锁定时间——**AGC（自动增益控制）收敛 + AFC（自动频率校正）拉回晶振频偏 + CDR（位时钟数据恢复）对齐比特中心**。前导码太短（如仅 1 字节）会导致数据包前几个字节误码率暴涨。
2. **Sync Word（同步字，32-bit 推荐）**：标定载荷起始字节边界。必须挑选**非周期、低旁瓣自相关码字**（严禁选 `0xAAAA5555` 或全 `0`！），否则在纯背景噪声下触发虚假同步（False Sync Trigger），白白耗电收完整帧垃圾。在 $32\ \text{bit}$ 随机噪声输入下，单比特误触发概率为 $2^{-32} \approx 2.3 \times 10^{-10}$，在 $50\ \text{kbps}$ 下平均连续监听 **$23.8\ \text{小时}$** 才会出现一次误触发；而若偷懒只用 $16\ \text{bit}$ 同步字，平均每 **$1.3\ \text{秒}$** 就会在噪声里误触发一次！
3. **PN9 数据白化（Data Whitening）**：如果传感器连续发送大量 `0x00`（如全零空闲字节），2-FSK 会长时间停在单一负频偏上，导致接收机直流偏移跟踪环路漂移、CDR 时钟失锁。发送前将载荷与 9 阶伪随机多项式 $x^9 + x^5 + 1$ 异或，彻底消除长连 `0` / 长连 `1`。
4. **安全防重放底线**：绝对禁止裸奔明文发控制指令！最低成本工业安全标准是 **AES-128-CCM-4（4 字节消息认证码 MIC） + 32-bit 单调递增帧计数器（Frame Counter）**，仅增 $6\text{–}8\ \text{Bytes}$ 开销即可彻底堵死 SDR 录制重放攻击。

### 2.2 卡森公式（Carson's Rule）与晶振频偏对接收机带宽（RX BW）的硬约束

设计 2-GFSK/2-FSK 链路时，设比特率为 $R_b$、单边频偏为 $\Delta f$（调制指数 $h = \frac{2\Delta f}{R_b}$，常规低功耗 FSK 取 $h = 0.5 \sim 1.0$）：

1. **信号占用带宽（卡森近似公式）**：

    $$B_{\text{sig}} \approx 2\Delta f + R_b$$

2. **收发两端晶振叠加最大频偏 $\Delta f_{\text{xtal}}$**：若发端与收端均使用精度为 $\pm \epsilon_{\text{ppm}}$ 的晶振（含出厂容差、$-40 \sim +85\ ^\circ\text{C}$ 温漂及 10 年老化），在载波频率 $f_c$ 下最坏反方向频偏为：

    $$\Delta f_{\text{xtal, max}} = 2 \cdot f_c \cdot \epsilon_{\text{ppm}} \times 10^{-6}$$

3. **接收机中频信道滤波器最小带宽 $B_{\text{RX, min}}$**：

    $$B_{\text{RX, min}} \ge B_{\text{sig}} + 2\Delta f_{\text{xtal, max}}$$

---

## 3. 不跳步手算算例：廉价 $\pm 40\ \text{ppm}$ 晶振如何白白毁掉 $915\ \text{MHz}$ 窄带接收灵敏度？

* **设计需求**：在 $f_c = 915\ \text{MHz}$ 设计一款低速远距私有传感链路，速率 $R_b = 4.8\ \text{kbps}$，采用窄带 2-GFSK（频偏 $\Delta f = 2.4\ \text{kHz}$，调制指数 $h = 1.0$），芯片噪声系数 $\text{NF} = 6.0\ \text{dB}$，解调所需 $\text{SNR}_{\min} = 10.0\ \text{dB}$。

1. **计算信号自身占用带宽**：

    $$B_{\text{sig}} = 2 \times 2.4 + 4.8 = \mathbf{9.6\ \text{kHz}}$$

2. **对比方案 A（选用廉价普通晶振 $\pm 40\ \text{ppm}$）vs 方案 B（选用高精度温补晶振 TCXO $\pm 2\ \text{ppm}$）**：
    - **方案 A（$\pm 40\ \text{ppm}$）**：
    - 双端最坏频偏：$\Delta f_{\text{xtal, A}} = 2 \times 915\ \text{MHz} \times 40 \times 10^{-6} = \mathbf{73.2\ \text{kHz}}$！
    - 为保证收发双方在 $-40\ ^\circ\text{C}$ 极端低温下信号不漂出滤波器，接收机中频带宽被迫硬撑宽到：

        $$B_{\text{RX, A}} = 9.6 + 2 \times 73.2 = \mathbf{156.0\ \text{kHz}} \quad (\text{是信号本身带宽的 } 16.25\ \text{倍！})$$

    - 此时接收机热噪声底与灵敏度为：

        $$P_{\text{sens, A}} = -174 + 10\log_{10}(156{,}000) + 6.0 + 10.0 = -174 + 51.93 + 16.0 = \mathbf{-106.07\ \text{dBm}}$$

    - **方案 B（$\pm 2\ \text{ppm}$ TCXO，单颗仅贵约 $0.4\ \text{美元}$）**：
    - 双端最坏频偏骤降至：$\Delta f_{\text{xtal, B}} = 2 \times 915 \times 2 \times 10^{-6} = \mathbf{3.66\ \text{kHz}}$；
    - 接收机带宽可精准收窄至：

        $$B_{\text{RX, B}} = 9.6 + 2 \times 3.66 = \mathbf{16.92\ \text{kHz}} \quad (\text{芯片取标准档位 } 19.5\ \text{kHz})$$

    - 此时接收机灵敏度跃升至：

        $$P_{\text{sens, B}} = -174 + 10\log_{10}(19{,}500) + 6.0 + 10.0 = -174 + 42.90 + 16.0 = \mathbf{-115.10\ \text{dBm}}$$

    - **工程账本结论**：仅仅换掉一颗便宜晶振，**不加一毫瓦发射功率，白白赚回 $+9.03\ \text{dB}$ 链路预算**——在室外自由空间相当于把通信距离直接拉远 **$2.83$ 倍**，同时把相邻信道间隔从 $200\ \text{kHz}$ 压到 $25\ \text{kHz}$，可用独立信道数翻了 **$8$ 倍**！

---

## 4. 私有协议低功耗 MAC 模式选型：WOR（前导码唤醒）vs 同步信标

| 低功耗监听机制 | 实现原理 | 接收端平均电流 | 发送端代价 | 适用场景 |
| --- | --- | --- | --- | --- |
| **WOR (Wake-on-Radio / 长前导码)** | 接收端每 $T_w = 1\ \text{s}$ 醒来 $1\ \text{ms}$ 测 RSSI/前导码；发端发出 $1.05\ \text{s}$ 超长前导码唤醒 | 极低（$15\ \mu\text{A} \sim 30\ \mu\text{A}$） | 发端单次发射长达 $1\ \text{s}$（适合常供电基站发下行） | 电子价签唤醒、阀门远程突发急停 |
| **同步分时信标 (Beacon TDMA)** | 网关每 $10\ \text{s}$ 广播一次短脉冲信标，节点仅在对应微秒窗口醒来收发 | 极低（$< 10\ \mu\text{A}$） | 收发均超短（几毫秒），但需 $32.768\ \text{kHz}$ 外部时钟维持同步 | 电池节点周期上报与低功耗双向控制 |
| **纯事件主动上报 (ALOHA + 短 RX 窗)** | 平时彻底关射频（$< 1\ \mu\text{A}$），事件触发发包后开 $20\ \text{ms}$ 等网关 ACK | **最低（$1\ \mu\text{A} \sim 3\ \mu\text{A}$）** | 下行无法主动随时叫醒终端 | 门磁、烟感、水表日度抄报 |

---

## 5. 真实失效边界与研发红线

1. **私有协议最致命的隐性成本——无法通过各国射频强制认证**：
    许多团队为了图省事，在北美 $915\ \text{MHz}$ 写了个固定单频点 $50\ \text{kbps}$ FSK 私有协议、发射 $14\ \text{dBm}$，等到量产送检 FCC 时当场惨遭退回！因为 FCC Part 15.249 规定单频窄带发射场强上限仅约 **$-1\ \text{dBm}$ EIRP**；想要在北美合法发 $14\text{–}30\ \text{dBm}$，协议栈**必须**实现 FCC Part 15.247 要求的 $\ge 50$ 信道伪随机跳频（且单信道 $20\ \text{s}$ 内驻留 $\le 0.4\ \text{s}$）或 $6\ \text{dB}$ 带宽 $\ge 500\ \text{kHz}$ 的宽带扩频！立项第一天就必须把目标销售国的无线电法规写进协议帧头设计书。
2. **缺少空中差分升级（OTA）与版本字段导致“现场死锁”**：
    私有帧头必须预留至少 $4\ \text{bits}$ 的 `Protocol_Version` 与 `Msg_Type` 字段。切忌为了省 $1$ 个字节把帧结构焊死，否则一旦第一批 1 万台设备部署后需要加字段或修安全漏洞，网关将彻底无法区分新旧固件报文。

---

## 参考文献

1. Texas Instruments, *Long-Range Sub-1 GHz Proprietary RF Protocol Design Guide (SWRA522)*, Dallas, TX, 2019.
2. Silicon Labs, *AN627: Low-Power Wireless Design & Crystal Tolerance / RX Bandwidth Calculation for EZRadioPRO*, Austin, TX, 2021.
3. ETSI EN 300 220-2, *Short Range Devices (SRD) 25 MHz to 1000 MHz — Part 2*, V3.2.1, 2018.
4. Federal Communications Commission (FCC), *Title 47 CFR Part 15.247 & 15.249*, 2023.
