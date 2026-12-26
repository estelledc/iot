---
schema_version: '1.0'
id: fading-multipath-iot-channel
title: 衰落与多径效应对 IoT 无线信道的影响
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - link-budget-calculation-lpwan
  - diversity-techniques-iot-reliability
  - lorawan-adr-algorithm-analysis
tags:
  - 衰落
  - 多径
  - 瑞利
  - 莱斯
  - 相干带宽
  - 多普勒
  - 链路预算
---

# 衰落与多径效应对 IoT 无线信道的影响

## 1. 为什么算好的链路预算在现场还是莫名其妙丢包？

许多 IoT 硬件工程师在纸面上算完自由空间链路预算，明明还有 $+15\text{ dB}$ 的余量，但把传感器装进金属厂房或仓库货架后，把天线往左挪了仅仅 **6 厘米**，接收信号强度（RSSI）就突然暴跌 $25\text{ dB}$，数据包全丢。

造成这种“玄学现象”的根源不是芯片坏了，而是无线电磁波的**多径传播（Multipath Propagation）与小尺度衰落（Small-Scale Fading）**：发射信号撞到墙壁、货架、地面和移动的叉车后，分裂成几十条路径长度不同的反射波到达接收天线；当两条反射波的路程差正好等于**半个波长（$\lambda/2$，对 2.4 GHz 恰好是 $6.25\text{ cm}$）**时，相位相差 $180^\circ$，两股信号在天线口发生相消干涉，直接互相抵消形成“深衰落谷点”。

---

## 2. 无线衰落全景分类：大尺度 vs 小尺度，时间色散 vs 频率色散

无线信道衰减在空间和时间尺度上拆分为两层叠加：

1. **大尺度衰落（Large-Scale Fading，米级至公里级变化）**：
    - **路径损耗（Path Loss）**：随距离 $d$ 的幂次衰减（$PL(d) \propto 10 n \log_{10}(d)$）；
    - **阴影衰落（Shadowing）**：大型建筑物、山体或混凝土墙遮挡引起的随机衰减，在 dB 域服从零均值正态分布（对数正态阴影，标准差 $\sigma \approx 4\text{–}10\text{ dB}$）。
2. **小尺度衰落（Small-Scale Fading，半波长级剧烈起伏）**：由多径干涉与相对运动引起，从**振幅分布**与**色散维度**各分两类：

| 维度 | 类型 | 物理条件 | 工程判据与直接后果 |
| :--- | :--- | :--- | :--- |
| **包络统计分布** | **瑞利衰落（Rayleigh）** | 纯非视距（NLOS），无主导直射径，全是散射波 | 最恶劣情形，瞬时功率容易跌落 $20\text{–}30\text{ dB}$ 形成深衰落 |
| **包络统计分布** | **莱斯衰落（Rician）** | 存在强直射径（LOS）+ 若干散射波，用莱斯因子 $K = P_{\text{LOS}} / P_{\text{scatter}}$ 描述 | $K$ 越大信号越稳（$K=0$ 退化为瑞利，$K\to\infty$ 为无衰落 AWGN） |
| **频率选择性**（多径时延扩展 $\tau_{\text{rms}}$） | **平坦衰落** vs **频率选择性衰落** | 比较信号带宽 $B_s$ 与信道**相干带宽 $B_c$** | $B_s \ll B_c$：全频带同步起伏（平坦）；<br>$B_s > B_c$：不同频点衰减不同，引发符号间干扰（ISI） |
| **时间选择性**（多普勒频移 $f_d$） | **慢衰落** vs **快衰落** | 比较符号/包时长 $T_s$ 与信道**相干时间 $T_c$** | $T_s \ll T_c$：单个包期间信道近似不变（慢）；<br>$T_s > T_c$：包还没发完信道就变了（快衰落） |

---

## 3. 核心数学公式：相干带宽、相干时间与瑞利中断概率

### 3.1 相干带宽 $B_c$（由均方根时延扩展 $\tau_{\text{rms}}$ 决定）
多径中最早到达波与最晚到达波的时间差用均方根时延扩展 $\tau_{\text{rms}}$ 刻画。工程上采用频率相关系数 $\ge 0.5$ 的经典近似（Rappaport, 2002）：

$$
B_c \approx \frac{1}{5 \tau_{\text{rms}}}
$$

### 3.2 最大多普勒频移 $f_d$ 与相干时间 $T_c$（由相对速度 $v$ 决定）
当终端以速度 $v$ 移动、载波波长 $\lambda = c / f_c$ 时：

$$
f_d = \frac{v}{\lambda} = \frac{v \cdot f_c}{c}, \qquad T_c \approx \frac{0.423}{f_d}
$$

### 3.3 瑞利衰落下的深衰落余量（Fade Margin）与中断概率
在纯瑞利信道中，瞬时接收信噪比 $\gamma$ 服从指数分布。若要求瞬时信噪比跌破解调门限 $\gamma_{\text{th}}$ 的中断概率不超过 $P_{\text{out}}$，则平均接收信噪比 $\bar{\gamma}$ 必须高出解调门限的倍数（即所需衰落余量 $M_{\text{fade}}$）为：

$$
P_{\text{out}} = P(\gamma < \gamma_{\text{th}}) = 1 - \exp\!\left(-\frac{\gamma_{\text{th}}}{\bar{\gamma}}\right) \approx \frac{\gamma_{\text{th}}}{\bar{\gamma}} \quad (P_{\text{out}} \ll 1)
$$

换算成 dB 形式：

$$
M_{\text{fade}}\text{ (dB)} = 10 \log_{10}\!\left(\frac{\bar{\gamma}}{\gamma_{\text{th}}}\right) \approx -10 \log_{10}(P_{\text{out}})
$$

---

## 4. 定量算例：判断两类真实 IoT 场景的衰落类型与余量需求

### 算例 A：工厂 2.4 GHz Wi-Fi / BLE 与 868 MHz LoRa 的频率选择性判定
假设某大型金属物流仓库的实测均方根多径时延扩展为 $\tau_{\text{rms}} = 100\text{ ns} = 10^{-7}\text{ s}$。

1. **计算信道相干带宽**：

    $$
    B_c \approx \frac{1}{5 \times 10^{-7}\text{ s}} = 2.0\text{ MHz}
    $$

2. **对比不同 IoT 协议的信号带宽 $B_s$**：
    - **LoRa ($B_s = 125\text{ kHz}$)**：$125\text{ kHz} \ll 2.0\text{ MHz} \implies$ **平坦衰落**。无需复杂均衡器，但一旦当前频点刚好落入深衰落谷底，整个 125 kHz 信号会一起被淹没，因此必须靠跨信道跳频或重传对抗。
    - **Wi-Fi 6 ($B_s = 20\text{ MHz}$)**：$20\text{ MHz} \gg 2.0\text{ MHz} \implies$ **强频率选择性衰落**。这正是 Wi-Fi 必须采用 **OFDM** 把 20 MHz 切成几十个窄子载波（每个子载波带宽 $78.125\text{ kHz} \ll 2.0\text{ MHz}$）再配合前向纠错码的原因。

### 算例 B：高速列车上的 LoRa SF12 为什么会遭遇“包内快衰落”？
一列高铁以 $v = 300\text{ km/h} \approx 83.33\text{ m/s}$ 行驶，车厢内贴有工作在 $f_c = 868\text{ MHz}$ 的 LoRa SF12 追踪器（单包空中时长 $T_{\text{pkt}} \approx 1.48\text{ s}$）：
1. **计算最大多普勒频移**：

    $$
    f_d = \frac{83.33 \times 868 \times 10^6}{3 \times 10^8} \approx 241.1\text{ Hz}
    $$

2. **计算信道相干时间**：

    $$
    T_c \approx \frac{0.423}{241.1\text{ Hz}} \approx 1.75\text{ ms}
    $$

3. **判定结果**：SF12 单个 Chirp 符号时长 $T_{\text{sym}} = \frac{2^{12}}{125\text{ kHz}} = 32.77\text{ ms} \gg T_c = 1.75\text{ ms}$！在一个符号还没发完的瞬间，信道相位已经翻转了十几次，直接落入**快衰落区**，导致 LoRa 解调彻底失效。因此高速移动场景严禁使用高扩频因子（SF10–SF12），必须切到低 SF（如 SF7，$T_{\text{sym}} = 1.024\text{ ms}$）或改用支持高速多普勒导频追踪的蜂窝 LTE/5G。

### 算例 C：瑞利信道下的余量代价
若要求单次传输在纯瑞利 NLOS 环境下达到 $99\%$ 可靠性（即 $P_{\text{out}} = 0.01$），所需额外衰落余量为：

$$
M_{\text{fade}} = -10 \log_{10}(0.01) = 20\text{ dB}
$$

如果要追求 $99.9\%$（$P_{\text{out}} = 0.001$），单天线系统需要付出高达 **$30\text{ dB}$**（1000 倍发射功率！）的余量代价——这就是为什么高可靠工业无线绝不靠硬拉发射功率，而是靠**分集（空间双天线、频率跳频、时间重传）**把深衰落概率从 $p$ 压低到 $p^L$。

---

## 5. 失效边界与工程应对手段

| 衰落顽疾 | 物理成因 | 工程对策 | 代价 |
| :--- | :--- | :--- | :--- |
| **静态深衰落（节点一动不动却永远收不到）** | 固定节点正好落在某单频点的驻波零点 | **跳频（BLE AFH / TSCH / LoRa 多信道）** 或 **空间双天线分集（间距 $\ge \lambda/2$）** | 增加射频开关或带宽占用 |
| **频率选择性 ISI（宽带码间串扰）** | 多径时延超过符号时长 | **OFDM + 循环前缀（Wi-Fi / 5G / DECT NR+）** 或信道均衡 | 发射机 PAPR 升高、功耗增大 |
| **高速快衰落（包内信道剧变）** | 高速移动多普勒频移过大 | 缩短帧长/符号时长、提高导频密度、关闭高 SF | 牺牲覆盖距离或增加导频开销 |

---

## 6. 参考资料

- T. S. Rappaport, *Wireless Communications: Principles and Practice* (2nd ed.), Prentice Hall, 2002 (第 4–5 章大尺度与小尺度多径衰落经典推导).
- A. Goldsmith, *Wireless Communications*, Cambridge University Press, 2005 (第 3 章统计多径信道模型与相干带宽/时间).
- ITU-R Recommendation P.1238-11, *Propagation data and prediction methods for the planning of indoor radiocommunication systems and radio local area networks in the frequency range 300 MHz to 450 GHz*, 2021.
- J. Petäjäjärvi, K. Mikhaylov, M. Pettissalo, J. Janhunen, and J. Iinatti, "Performance of a Low-Power Wide-Area Network Based on LoRa Technology: Doppler Robustness, Scalability, and Coverage," *International Journal of Distributed Sensor Networks*, vol. 13, no. 3, 2017.
