---
schema_version: '1.0'
id: spread-spectrum-dsss-fhss
title: 扩频技术DSSS与FHSS在IoT抗干扰中的原理
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites: UNKNOWN
tags:
  - DSSS
  - FHSS
  - 扩频原理
  - 处理增益
  - PN码
  - 抗干扰
  - ISM
---
# 扩频技术DSSS与FHSS在IoT抗干扰中的原理

## 1. 工程痛点：免授权 ISM 频段上的窄带干扰与多径深陷波

全球物联网设备最集中的 $2.4\ \text{GHz}$ 与 $915\ \text{MHz}$ ISM 频段没有任何频谱独占保护：同一房间里同时挤着 $20/40\ \text{MHz}$ 宽带 Wi-Fi 路由器、微波炉泄漏（$2.45\ \text{GHz}$ 附近强脉冲）、蓝牙耳机、Zigbee 灯控以及工厂变频器谐波。此外，室内多径传播会在某些特定频率点形成深达 $25\text{–}35\ \text{dB}$ 的窄带陷波。

如果采用传统窄带单频调制（如固定频点 FSK），一旦窄带强干扰恰好压在工作频点上，或者某个多径陷波正好落在载波中心，整条链路就会长时间彻底瘫痪。**扩频通信（Spread Spectrum）**用“主动把信号铺宽到远大于信息速率的带宽上”换取抗干扰与抗多径能力，在 IoT 物理层中分化为两大支柱：**直接序列扩频（DSSS，如 IEEE 802.15.4 / Zigbee / Thread / 802.11b / Z-Wave LR）**与**跳频扩频（FHSS，如 Bluetooth / BLE AFH / Wi-SUN / WirelessHART / LR-FHSS）**。

---

## 2. DSSS 与 FHSS 核心物理机制与数学模型

### 2.1 直接序列扩频（DSSS）：用高速伪随机码“打碎干扰、聚合信号”

DSSS 在发送端将速率为 $R_b$ 的信息比特（或符号）与速率高得多的伪随机码片序列（PN Code，码片速率 $R_c \gg R_b$）逐码片相乘，使信号频谱展宽至 $B_{\text{ss}} \approx R_c$；接收端用**严格时间同步的同一套本地 PN 码**再次相乘并积分（相关解扩）：

```text
发送端: 窄带数据 d(t) (速率 R_b) ──► [乘以高速 PN 码 c(t) (速率 R_c)] ──► 宽带低功率谱信号发射

信道中: 叠加一个强窄带干扰 j(t) (功率 J >> 有用信号功率 S)

接收端: (d(t)*c(t) + j(t)) ──► [再乘同步本地 c(t), 注意 c(t)^2 = 1!] ──► d(t) + j(t)*c(t)
                                                                            │        │
                                      窄带低通积分滤波器 (带宽 R_b) ◄────────┘        └──► 窄带干扰被本地 PN 码“反向展宽”成宽带白噪声！
                                      结果: 有用信号 100% 聚回通带，窄带干扰 90%+ 能量被滤波器挡在通带之外！
```

定义**扩频处理增益（Processing Gain, $G_p$）**与**抗干扰容限（Jamming Margin, $M_J$）**：

$$G_p = \frac{B_{\text{ss}}}{R_b} = \frac{R_c}{R_b}, \qquad G_{p,\text{dB}} = 10\log_{10}\!\left(\frac{R_c}{R_b}\right)$$

$$M_J\ [\text{dB}] = G_{p,\text{dB}} - \left(\frac{E_b}{N_0}\right)_{\text{req, dB}} - L_{\text{sys, dB}}$$

其中 $M_J$ 表示在维持目标误码率前提下，接收机输入端所能承受的最大**干扰信号比 $(J/S)_{\max}$**！当 $M_J > 0\ \text{dB}$ 时，哪怕干扰信号功率比有用信号强，解扩后仍能正常通信。

*(注：IEEE 802.15.4 2.4 GHz PHY 采用 16 进制正交扩频：每 $4\ \text{bits}$ 信息映射为 $16$ 个准正交 $32\text{-chip}$ 序列之一，经 O-QPSK 半正弦脉冲调制，信息速率 $R_b = 250\ \text{kbps}$，码片速率 $R_c = 2.0\ \text{Mchips/s}$，处理增益 $G_p = 10\log_{10}(2000/250) = 9.03\ \text{dB}$。)*

### 2.2 跳频扩频（FHSS）：躲避干扰与多径陷波的时频跃迁

FHSS 不在同一瞬间展宽信号，而是保持瞬时窄带，每隔驻留时间（Dwell Time, $T_{\text{hop}}$）按伪随机跳频序列在 $N_{\text{ch}}$ 个互不重叠的信道间快速跳变：

* **抗窄带干扰碰撞概率**：若总可用信道数为 $N_{\text{ch}}$，其中 $K$ 个信道正被强干扰（如一个 $20\ \text{MHz}$ Wi-Fi 信道覆盖了 BLE 的 $10$ 个 $2\ \text{MHz}$ 信道）占据，则盲跳频（如传统 FHSS）的单跳撞击率为 $P_{\text{hit}} = \frac{K}{N_{\text{ch}}}$。
* **自适应跳频（AFH，如 Bluetooth 1.2+ / BLE Channel Map）**：主设备周期测量各信道 PER/RSSI，把受干扰的 $K$ 个坏信道拉入黑名单，动态缩窄跳频表只在剩余 $N_{\text{ch}} - K$ 个干净信道间跳变（只要剩余干净信道满足法规最小跳数要求，如 FCC Part 15.247 规定 $2.4\ \text{GHz}$ 至少保留 $15$ 个信道），直接将碰撞率压至接近 $0$！

---

## 3. 不跳步手算算例：IEEE 802.15.4 DSSS 抗窄带干扰容限 vs BLE 跳频撞击率

### 算例 A：IEEE 802.15.4 (Zigbee/Thread) 在 $2.4\ \text{GHz}$ 下的抗窄带干扰上限

* **给定参数**：$R_b = 250\ \text{kbps}$，$R_c = 2.0\ \text{Mchips/s}$；16 进制准正交 O-QPSK 在 $\text{BER} = 10^{-5}$ 下的理论所需每比特信噪比 $(E_b/N_0)_{\text{req}} \approx 6.5\ \text{dB}$；射频实现与同步滤波损耗 $L_{\text{sys}} = 2.0\ \text{dB}$。

1. **计算扩频处理增益**：

    $$G_{p,\text{dB}} = 10\log_{10}\!\left(\frac{2.0 \times 10^6}{250 \times 10^3}\right) = 10\log_{10}(8) = \mathbf{9.03\ \text{dB}}$$

2. **计算抗窄带干扰容限 $M_J$**：

    $$M_J = 9.03 - 6.5 - 2.0 = \mathbf{+0.53\ \text{dB}}$$

    - **物理结论**：若有一个功率仅比 Zigbee 信号高 $+3\ \text{dB}$ 的同频干扰压在信道里，仅靠 $8\times$ 扩频的 802.15.4 就会误码爆表！相比之下，**Z-Wave Long Range** 采用 $100\ \text{kbps}$ 编码速率配合 $800\ \text{kchips/s}$ 及低码率扩展（或在极低速 $10\ \text{kbps}$ 扩频至 $1\ \text{Mchips/s}$ 的军用/远距 DSSS 中 $G_p = 20\ \text{dB}$），其 $M_J = 20 - 6.5 - 2.0 = \mathbf{+11.5\ \text{dB}}$，能够顶着比自己强 **$14$ 倍**的窄带干扰正常解调！

### 算例 B：室内 $2.4\ \text{GHz}$ 满载 Wi-Fi 环境下 BLE 普通跳频 vs AFH 自适应跳频丢包率

* **场景设定**：办公室 $2.4\ \text{GHz}$ 频段同时跑着 Wi-Fi 信道 1（$2401\text{–}2423\ \text{MHz}$）与信道 6（$2426\text{–}2448\ \text{MHz}$），两路 Wi-Fi 占空比均高达 $50\%$，总共覆盖了 BLE $37$ 个数据信道（间隔 $2\ \text{MHz}$）中的 **$K = 20$ 个信道**。

1. **关闭 AFH（37 信道盲跳）**：
    每跳落入 Wi-Fi 覆盖区的概率为 $20/37 = 54.05\%$，叠加上 $50\%$ Wi-Fi 突发占空比，单包期望碰撞丢包率高达：

    $$P_{\text{loss, blind}} = \frac{20}{37} \times 0.50 = \mathbf{27.0\%}$$

    若一条传感器数据需连续重传确认，有效吞吐与功耗都会大幅恶化。
2. **开启 BLE AFH 黑名单机制**：
    主设备通过 `LL_CHANNEL_MAP_IND` 将被信道 1 和 6 覆盖的 $20$ 个高丢包信道屏蔽，仅在剩余 **$17$ 个干净信道**（满足 FCC $\ge 15$ 信道下限！）中跳频，单包 Wi-Fi 碰撞率瞬间从 $27.0\%$ 跌至 **$< 1\%$**（仅剩极微量邻道泄漏）。

---

## 4. DSSS vs FHSS vs CSS (LoRa) 工程横评

| 对比维度 | DSSS (直接序列扩频) | FHSS / AFH (跳频扩频) | CSS (线性调频扩频, LoRa) |
| --- | --- | --- | --- |
| **抗宽带高斯热噪声** | 弱（热噪声被解扩后功率谱密度不变，仅靠降低比特率换灵敏度） | 弱（瞬时窄带抗热噪由信道带宽决定） | **极强**（高 SF 下可在 $\text{SNR} = -20\ \text{dB}$ 下解调） |
| **抗强窄带定频干扰** | 强（干扰功率被压低 $G_p$ 倍，但存在远近效应饱和风险） | **极强**（AFH 直接绕开干扰频点彻底零碰撞） | 强（Chirp 扫频仅在瞬时掠过窄带干扰点） |
| **抗多径频率选择性衰落** | 中（需 Rake 接收机合并多径，否则窄带陷波削弱相关峰） | **极强**（跨相干带宽跳频天然提供频率分集） | 强（全带宽扫描平滑局部频域陷波） |
| **捕获同步难度与硬件成本** | 中（需高精度码片定时相关器） | 低（普通 FSK 收发机 + 快速 PLL 切换即可实现） | 极简（仅靠 FFT 检测下 Chirp 峰值位置，容忍大频偏） |
| **典型 IoT 代表协议** | IEEE 802.15.4 (Zigbee/Thread)、Z-Wave LR、GPS | BLE、Bluetooth Classic、WirelessHART、Wi-SUN、LR-FHSS | LoRaWAN |

---

## 5. 真实失效边界与工程踩坑点

1. **DSSS 无法凭空提升对抗“宽带加性高斯白噪声（AWGN）”的香农极限**：
    一个常见物理误区是认为“只要我把码片率拉高 100 倍，就能把接收机抗热噪声灵敏度提高 $20\ \text{dB}$”。实际上，扩频把有用信号展宽 $100$ 倍的同时，接收前端放进来的**宽带热噪声总功率也同步增加了 $100$ 倍**，解扩后两者相消——抗热噪声能力仅取决于每比特能量 $E_b / N_0 = \frac{S / R_b}{N_0}$，真正提高灵敏度的是**降低信息速率 $R_b$**，而扩频处理增益 $G_p$ 真正克制的是**窄带干扰与同频多址干扰**！
2. **DSSS 的“远近效应（Near-Far Problem）”与射频前端阻塞**：
    即便处理增益 $G_p = 20\ \text{dB}$，如果一个发 $20\ \text{dBm}$ 的强干扰源贴在接收机 $1\ \text{m}$ 处，在信号进入数字相关器解扩之前，模拟低噪放（LNA）就已经被推入 $1\ \text{dB}$ 压缩点饱和削波，产生海量互调失真，处理增益直接归零。
3. **FHSS 的跳频同步建立耗时（Rendezvous Latency）与法规最小跳数红线**：
    如果一台电池节点深睡 1 小时醒来，由于晶振漂移与基站跳频相位失步，节点必须在某几个信道守候扫描才能重新捕获跳频图样，造成高额唤醒监听能耗；此外在北美 $915\ \text{MHz}$ FCC Part 15.247 下，若要发射超过 $0\ \text{dBm}$ 的功率，FHSS 强制要求至少 $25$ 或 $50$ 个跳频信道且每信道 $20\ \text{s}$ 内驻留时间 $\le 0.4\ \text{s}$，违规将直接无法通过 FCC 认证。

---

## 参考文献

1. John G. Proakis and Masoud Salehi, *Digital Communications*, 5th ed., McGraw-Hill, 2008, Ch. 13 (Spread Spectrum Signals for Digital Communications).
2. IEEE Std 802.15.4-2020, *IEEE Standard for Low-Rate Wireless Networks*, IEEE, July 2020.
3. Bluetooth SIG, *Bluetooth Core Specification v5.4 — Adaptive Frequency Hopping (AFH)*, 2023.
4. Federal Communications Commission (FCC), *Title 47 CFR Part 15.247 — Operation within the bands 902–928 MHz, 2400–2483.5 MHz, and 5725–5850 MHz*, 2023.
