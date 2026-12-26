---
schema_version: '1.0'
id: sigfox-0g-network-architecture
title: Sigfox 0G网络架构与超窄带技术
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - lora-vs-sigfox-vs-nbiot
tags:
  - Sigfox
  - UNB
  - LPWAN
  - 0G
  - 超窄带
  - UnaBiz
  - 随机接入
---
# Sigfox 0G网络架构与超窄带技术

## 1. 工程痛点：如何用 2 美元免授权芯片实现 15 公里广域覆盖与 10 年电池寿命？

在海量低频次静态传感场景（如全球物流托盘每日打卡、消防栓水压报警、电表日度读数）中，终端每天只需上报几个字节，却要求：BOM 成本压到极限、无需部署私有网关、单颗锂电池续航 $5 \sim 10$ 年且能在郊区打穿 $10\ \text{km}$ 以上。

传统宽带无线协议（如 $20\ \text{MHz}$ Wi-Fi 或 $1\ \text{MHz}$ BLE）的接收机热噪声底高达 $-101\ \text{dBm} \sim -114\ \text{dBm}$，单靠免授权 ISM 频段 $14\ \text{dBm}$（$25\ \text{mW}$）的微小发射功率，覆盖半径只有几十米。**Sigfox 0G 网络（现由 UnaBiz 运营并逐步开放规范）**走了一条与 LoRa 扩频截然相反的物理极简路线——**超窄带（Ultra-Narrow Band, UNB）**：把发射信号能量死死压缩在仅 **$100\ \text{Hz}$**（欧洲 RC1，北美 RC2 为 $600\ \text{Hz}$）的针尖带宽里，把所有复杂性（高灵敏度 SDR 宽带扫描、重传去重、加密与路由）全部甩给基站与云端，终端只管“发完就睡”。

---

## 2. UNB 物理层、RFTDMA 随机接入与空间宏观分集机制

### 2.1 $100\ \text{Hz}$ 超窄带帧结构与“时间-频率-空间”三重盲发分集

Sigfox 终端**不与基站做任何入网握手、不做载波侦听（LBT，RC1 区）、也不分配固定频点**。它采用 **RFTDMA（Random Frequency and Time Division Multiple Access）** 盲发机制：

```text
终端唤醒 (例如上报 12 Bytes 温湿度 + 坐标)
  ├──► 第 1 帧 (t = 0.0 s): 在 192 kHz 宏带宽内完全随机挑一个 100 Hz 频点 f_1，以 100 bps DBPSK 发出 (耗时 ~2.08 s)
  ├──► 第 2 帧 (t = 2.6 s): 跳至另一随机频点 f_2 重复发出相同载荷 (抗单频窄带干扰与突发冲突)
  └──► 第 3 帧 (t = 5.2 s): 跳至第 3 个随机频点 f_3 再次发出 ──► 立刻关闭射频进入深度睡眠！

基站侧 (宏观空间分集 Cooperative Reception):
  周围 3~5 座覆盖重叠的 Sigfox 基站同时用宽带 SDR 对整个 192 kHz 频段做高分辨率 FFT 并行盲检！
  只要任意 1 座基站成功收齐 3 帧中的任意 1 帧 ──► 回传 Sigfox Cloud 去重 ──► Webhook 推送给客户服务器！
```

Sigfox 上行帧（RC1 区域 $868.130\ \text{MHz}$ 中心，$192\ \text{kHz}$ 宏带宽内等效容纳 $1920$ 个 $100\ \text{Hz}$ 正交微通道）极度精简，最大有效载荷锁死为 **$12\ \text{Bytes}$**（总帧长最高 $26\ \text{Bytes} = 208\ \text{bits}$）：

```text
| Preamble (19 b) | Frame Sync (13 b) | Device ID (32 b) | Payload (0~96 b, 最长12B) | Auth/MAC (16~40 b) | CRC (16 b) |
```

* **调制方式**：上行采用恒包络差分二相相移键控 **DBPSK**（无需复杂载波相干恢复），速率在欧洲 RC1 为 **$100\ \text{bps}$**，在北美 RC2（受 FCC Part 15.247 跳频驻留时间 $\le 0.4\ \text{s}$ 强制限制！）提速至 **$600\ \text{bps}$**；下行（仅当终端主动在上行帧置位请求时，在 $20\ \text{s}$ 后短暂开启 $25\ \text{s}$ 接收窗）采用 **$600\ \text{bps}$ GFSK**，最大下行载荷仅 **$8\ \text{Bytes}$**。

---

## 3. 不跳步手算算例：$100\ \text{Hz}$ 超窄带为何能压出 $163\ \text{dB}$ 最大耦合损耗与 ETSI 1% 占空比配额核算

### 3.1 链路预算与接收机灵敏度逐项拆解（欧洲 RC1，$868\ \text{MHz}$）

* **给定射频参数**：发射功率 $P_{\text{tx}} = 14\ \text{dBm}$（ETSI EN 300 220 上限，$25\ \text{mW}$），终端天线增益 $G_{\text{tx}} = 0\ \text{dBi}$；基站高塔全向天线增益 $G_{\text{rx}} = 5\ \text{dBi}$，馈线损耗 $L_{\text{cable}} = 1\ \text{dB}$；基站 SDR 等效噪声带宽 $B = 100\ \text{Hz}$，低噪放噪声系数 $\text{NF} = 3.0\ \text{dB}$，DBPSK 在误码率 $10^{-3}$ 下所需解调信噪比 $\text{SNR}_{\min} = 8.0\ \text{dB}$。

1. **计算 $100\ \text{Hz}$ 超窄带热噪声底与基站接收灵敏度**：
    - 热噪声底：

        $$N_{\text{floor}} = -174 + 10\log_{10}(100) + 3.0 = -174 + 20.0 + 3.0 = \mathbf{-151.0\ \text{dBm}}$$

        *(对比 $125\ \text{kHz}$ 带宽的常规 FSK 接收机：热噪声底高达 $-120\ \text{dBm}$，Sigfox 单靠压窄带宽就白捡了 **$31.0\ \text{dB}$** 的热噪声压制红利！)*
    - 基站接收灵敏度：

        $$P_{\text{sens}} = -151.0 + 8.0 = \mathbf{-143.0\ \text{dBm}}$$

2. **计算最大允许路径损耗（MAPL / MCL）**：

    $$\text{MAPL} = P_{\text{tx}} + G_{\text{tx}} + G_{\text{rx}} - L_{\text{cable}} - P_{\text{sens}} = 14 + 0 + 5 - 1 - (-143.0) = \mathbf{161.0\ \text{dB}}$$

    *(若计入 3 帧重复分集或更优基站 $\text{NF}=2\ \text{dB}$，系统级最大耦合损耗可达 **$162\text{–}164\ \text{dB}$**，与 LoRa SF12 及 NB-IoT 20 dB 覆盖增强处于同一数量级！)*

### 3.2 为什么 Sigfox 欧洲区严格限制每天最多发 140 条上行消息？

这不是商业拍脑袋，而是由 **ETSI EN 300 220 法规的 $1\%$ 占空比红线**精确算出来的：
* 在 $868.0\text{–}868.6\ \text{MHz}$ 免授权频段，单台终端每小时累计发射时长绝对不能超过 $3600\ \text{s} \times 1\% = \mathbf{36.0\ \text{s/小时}}$（全天上限 $24 \times 36 = 864\ \text{s}$）。
* 发一条满载 $12\ \text{Bytes}$ 载荷（共 $208\ \text{bits}$）的 $100\ \text{bps}$ 上行帧，单帧空口耗时 $T_{\text{frame}} = 2.08\ \text{s}$；为保证无握手的超高到达率，协议默认连发 **$3$ 次**，单条完整消息耗费空口时间 $T_{\text{msg}} = 3 \times 2.08 = \mathbf{6.24\ \text{s}}$！
* 于是，每小时合法发射条数上限为 $\lfloor 36.0 / 6.24 \rfloor = \mathbf{5.76 \to 5\text{–}6\ \text{条/小时}}$，全天 $24$ 小时精确上限就是：

    $$N_{\text{day, max}} = \left\lfloor \frac{864\ \text{s}}{6.24\ \text{s}} \right\rfloor = \mathbf{138 \approx 140\ \text{条/天}}$$

---

## 4. Sigfox vs LoRaWAN vs NB-IoT 核心机制对比

| 对比维度 | Sigfox 0G (UNB) | LoRaWAN (CSS 扩频) | NB-IoT (3GPP 授权蜂窝) |
| --- | --- | --- | --- |
| **物理层抗噪手段** | $100\ \text{Hz}$ 极窄带宽压低噪底 | $125\ \text{kHz}$ 线性调频扩频解扩增益 | 窄带 $3.75/15\ \text{kHz}$ + 最高 $128\times$ 重复合并 |
| **单包最大载荷** | **上行 $12\ \text{B}$ / 下行 $8\ \text{B}$** | $11 \sim 242\ \text{B}$（随 SF 动态变化） | 可达 $1600\ \text{B}$（支持 IP/UDP/CoAP） |
| **双向与 OTA 升级** | 极弱（每天限 $4$ 条下行，**无法做固件 OTA**） | 支持 Class A/B/C，可低速组播 FUOTA | 完整双向低时延，原生支持大包 OTA 升级 |
| **网络部署形态** | 运营商统一建网（类公网，但企业难以自建私网） | 极易低成本自建私有园区/工厂网 | 运营商公网（按 SIM 卡缴年费） |
| **终端发包功耗** | 极低（免同步免握手，单次 $14\ \text{dBm}$ 发射 $6.2\ \text{s}$） | 极低（SF7 仅几十毫秒，SF12 约 $1.5\ \text{s}$） | 较高（需先同步搜网 + RRC 握手，$23\ \text{dBm}$ 发射） |

---

## 5. 真实失效边界与工程踩坑点

1. **高速移动引发的多普勒频移直接打飞 $100\ \text{Hz}$ 窄带信号**：
    在 $868\ \text{MHz}$ 下，若终端装在时速 $v = 120\ \text{km/h}$（$33.3\ \text{m/s}$）的高速卡车上，单程多普勒频移高达 $\Delta f_d = \frac{v}{\lambda} = \frac{33.3}{0.3456} \approx \mathbf{96.4\ \text{Hz}}$——几乎等于整个 $100\ \text{Hz}$ 信号带宽！且车辆加速转弯产生的多普勒变化率会破坏 $2.08\ \text{s}$ 长帧内的 DBPSK 相位连续性，导致丢包率骤升。因此 Sigfox 只适合静止或低速资产，不适合高速车联网。
2. **严苛的晶振频偏与相位噪声要求**：
    虽然 Sigfox 基站可以靠宽带 FFT 捕获不同终端之间的静态频偏，但**单帧发射持续 $2.08\ \text{s}$ 期间**，终端本地晶振的瞬时频率漂移（温度突变或电池掉压引起）必须控制在几十赫兹以内，否则单帧内部发生相位滑移导致解调失败。
3. **无固件远程升级（FOTA）能力与单一运营商覆盖风险**：
    每天仅 $4$ 条 $\times\ 8\ \text{B} = 32\ \text{Bytes}$ 的下行额度，意味着发出去的设备**终身无法通过空口修复固件 Bug**，出厂固件必须具备极高的零缺陷验证标准；同时，由于 Sigfox 曾经历母公司破产重组（2022 年由 UnaBiz 收购接管），在规划 10 年生命周期产品时，硬件选型普遍转向支持 **Sigfox + LoRaWAN 多模融合芯片（如 STM32WL / Semtech LR1110）** 以规避单一网络运营风险。

---

## 参考文献

1. Sigfox Technical Specifications, *Sigfox Connected Objects: Radio Specifications*, Rev. 1.5, Sigfox / UnaBiz, 2021.
2. Usman Raza, Parag Kulkarni, and Mahesh Sooriyabandara, "Low Power Wide Area Networks: An Overview," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 2, pp. 855–873, 2017.
3. ETSI EN 300 220-2, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz — Part 2: Harmonised Standard for Access to Radio Spectrum for Non Specific Radio Equipment*, V3.2.1, 2018.
4. Juan Carlos Zuniga and Benoit Ponsard, "Sigfox System Description," *IETF LPWAN Working Group Internet-Draft*, 2016.
