---
schema_version: '1.0'
id: modulation-schemes-iot-comparison
title: IoT调制方式对比：FSK/LoRa/OFDM/CSS
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 20
prerequisites: UNKNOWN
tags:
  - 调制
  - FSK
  - LoRa
  - CSS
  - OFDM
  - OOK
  - 链路预算
  - LPWAN
---
# IoT调制方式对比：FSK/LoRa/OFDM/CSS

给物联网终端选无线芯片，最底层的物理分叉口就是**数字调制波形（Modulation Scheme）**：为什么一颗单节纽扣电池供电的门磁用 GFSK（BLE）能撑两年，换成 64-QAM OFDM（Wi-Fi）刚连上发几帧就因电压跌落复位？为什么同样在 $868\text{ MHz}$ 发射 $+14\text{ dBm}$，普通 FSK 在城市里传 $800\text{ m}$ 就断联，换成 LoRa CSS（啁啾扩频）却能在低于热噪声底 $20\text{ dB}$ 的深井里解出比特？

任何射频通带信号都可以写成 $s(t) = A(t)\cos\!\big(2\pi [f_c + \Delta f(t)]t + \phi(t)\big)$。把信息编码在幅度 $A(t)$、瞬时频偏 $\Delta f(t)$ 还是相位/正交子载波复振幅上，直接锁死了四个不可兼得的硬件物理量：**所需每比特信噪比 $E_b/N_0$、频谱效率 $\eta = R_b / BW$、包络峰均比（PAPR，决定功放耗电效率）与本振晶振频偏容限**。

---

## 1. 四大主力 IoT 调制波形的基带数学机理

### 1.1 OOK 与 FSK/GFSK：极简检波与恒包络典范

- **OOK（通断键控，On-Off Keying）**：发 `1` 时输出载波 $A\cos(2\pi f_c t)$，发 `0` 时彻底关断载波。接收端无需锁相环（PLL）相干恢复载波相位，只需二极管包络检波 + 比较器即可解调，这使得无源/半无源唤醒接收机（Wake-up Receiver, WuRx）的待机监听功耗能压进 **$1\sim 10\,\mu\text{W}$**！代价是幅度直接暴露在脉冲干扰与自动增益控制（AGC）门限漂移之下，抗噪能力最弱。
- **FSK / GFSK（高斯频移键控）**：用中心频率两侧离散频偏 $f_c \pm \Delta f$ 表征比特（调制指数 $h = \frac{2\Delta f}{R_b}$，BLE 取 $h \approx 0.5$，在进调制器前先过 $BT = 0.5$ 的高斯脉冲成形滤波器平滑相位跳变抑制带外旁瓣）。由于信号包络振幅恒定（$\lvert s(t) \rvert = A = \text{const}$，**$\text{PAPR} = 0\text{ dB}$**），射频功放可以直接工作在非线性深度饱和的开关态（Class-E / Class-F），漏极效率轻松做到 **$65\% \sim 75\%$**，是 BLE、Z-Wave、无线 M-Bus 与 IEEE 802.15.4g（SUN FSK）的首选。

### 1.2 PSK / DSSS 与超窄带 DBPSK

- **DBPSK（差分二相相移键控，Sigfox 上行采用）**：用相邻符号间的 $0$ 或 $\pi$ 相位翻转携带 $1\text{ bit}$，占用带宽压缩至 **$100\text{ Hz}$（速率 $100\text{ bps}$）**，靠极窄接收滤波把热噪声底压到 $-154\text{ dBm}$，且 $\pi$ 相位跳变前后无需高线性多电平幅度分辨。
- **O-QPSK + DSSS（IEEE 802.15.4 $2.4\text{ GHz}$ 采用）**：每 $4\text{ bit}$ 数据映射为 $1$ 个 $32\text{-chip}$ 伪随机正交码片序列（码片速率 $2\text{ Mchip/s}$，净速率 $250\text{ kbps}$，处理增益 $10\log_{10}(32/4) = 9\text{ dB}$），正交两路错开半个码片周期并以半正弦脉冲成形，等效为恒包络最小频移键控（MSK），兼顾抗窄带干扰与低功耗功放。

### 1.3 LoRa CSS（啁啾扩频，Chirp Spread Spectrum）：解扩变单音 FFT

LoRa 将每个符号周期 $T_s = \frac{2^{SF}}{BW}$ 切分为 $M = 2^{SF}$ 个码片（Chip，其中扩频因子 $SF \in \{7,8,\dots,12\}$），单个符号携带 $SF$ 个原始比特，对应十进制符号值 $k \in \{0, 1, \dots, 2^{SF}-1\}$。发射波形是一段频率在 $[-BW/2, +BW/2)$ 内以固定斜率 $\mu = \frac{BW^2}{2^{SF}}$ 线性扫频并在边界折返（Wrap-around）的**循环移位线性调频波（Up-chirp）**，其等效复基带表达式（离散采样 $n = 0,\dots,2^{SF}-1$，$t = n/BW$）为：

$$s_k[n] = \frac{1}{\sqrt{2^{SF}}} \exp\!\left(j 2\pi \left[ \frac{(k + n) \bmod 2^{SF}}{2^{SF}} - \frac{1}{2} \right] \frac{n}{1}\right)$$

接收机的解调极其巧妙——将收到的信号 $r[n] = s_k[n] + w[n]$ 直接乘以本地生成的**共轭基准下啁啾（Base Down-chirp $s_0^*[n]$）** 做“去斜（Dechirping）”，二次扫频相位项当场抵消，只剩下一个频率正比于符号值 $k$ 的纯净复正弦单音，随后做一次 $2^{SF}$ 点 **FFT** 取模平方最大值即可解出符号 $\hat{k}$：

```text
接收含噪上啁啾 r[n] ──► × 本地共轭下啁啾 s_0*[n] (Dechirp 去斜混频)
                             │
                             ▼ (整段符号时长 T_s 内的能量全部坍缩到第 k 根频率谱线上!)
                      2^SF 点快速傅里叶变换 (FFT) ──► argmax |Y[m]|^2 ──► 输出 SF 个比特 k
```

因为白噪声被均摊在 $2^{SF}$ 个 FFT 频率仓（Bin）里，而整个符号周期 $T_s$ 的信号能量全部相干汇聚进**唯一第 $k$ 个 FFT 仓**，获得了 $G_p = 10\log_{10}(2^{SF})\text{ dB}$（SF12 下达 **$36.1\text{ dB}$**）的扩频处理增益，且同样保持**恒包络（$\text{PAPR} = 0\text{ dB}$）**！

### 1.4 OFDM（正交频分复用）：高频谱效率与高 PAPR 双刃剑

Wi-Fi（802.11n/ac/ax/ah）与 LTE/5G 下行将宽带信道拆成 $N$ 个正交窄子载波（间隔 $\Delta f = 1/T_u$），并行挂载高阶 QAM 星座点（如 64-QAM 单子载波传 $6\text{ bit}$，256-QAM 传 $8\text{ bit}$）：

$$x(t) = \frac{1}{\sqrt{N}} \sum_{m=0}^{N-1} X_m e^{j 2\pi m \Delta f t}, \qquad 0 \le t < T_u$$

插入循环前缀（CP）后，多径卷积信道在频域直接变成逐子载波单抽头复数乘法 $Y_m = H_m X_m + W_m$，无需高阶时域均衡即可跑出数十至数百 Mbps 吞吐。但根据中心极限定理，$N$ 个独立相位的正弦波在时域叠加趋近复高斯分布，瞬时峰值功率可高达平均功率的 $N$ 倍（实际 64~256 子载波系统的 99.9% 互补累积分布 **$\text{PAPR} \approx 9\sim 11\text{ dB}$**）！

---

## 2. 核心公式对账：$E_b/N_0$、接收灵敏度与功放电池惩罚手算

### 2.1 误码率与灵敏度统一核算公式

任何调制体制的接收机灵敏度 $S_{\text{rx}}$（单位 $\text{dBm}$）都严格遵从同一条物理等式：

$$S_{\text{rx}} = \underbrace{-174 + 10\log_{10}(BW_{\text{Hz}})}_{\text{室温热噪声功率 (dBm)}} + NF + \text{SNR}_{\min}$$

而物理层信噪比 $\text{SNR}$（单位带宽内的信号噪声功率比 $P_s / (N_0 BW)$）与信息论标准指标**每信息比特能量噪密比 $E_b/N_0$** 的换算桥梁正是频谱效率 $\eta = \frac{R_b}{BW}$：

$$\text{SNR}_{\text{dB}} = \left(\frac{E_b}{N_0}\right)_{\text{dB}} + 10\log_{10}\!\left(\frac{R_b}{BW}\right)$$

看懂这条等式就能彻底破除“LoRa 在负信噪比解调违反香农极限”的迷思：
- **非相干 2-FSK**（$P_b = \frac{1}{2}e^{-\frac{1}{2}E_b/N_0}$）：要达到 $P_b = 10^{-4}$，需 $E_b/N_0 \approx 12.3\text{ dB}$；在 $R_b = 50\text{ kbps}, BW = 100\text{ kHz}$（$\eta = 0.5$）下，$\text{SNR}_{\min} = 12.3 + 10\log_{10}(0.5) = \mathbf{+9.3\text{ dB}}$；
- **相干 BPSK / QPSK**（$P_b = Q(\sqrt{2 E_b/N_0})$）：无编码达 $P_b = 10^{-4}$ 需 $E_b/N_0 \approx 8.4\text{ dB}$（加 $R_c=1/2$ LDPC/卷积编码后可压至 $E_b/N_0 \approx 3.0\text{ dB}$）；
- **LoRa CSS（SF12，$BW = 125\text{ kHz}$，未计 FEC 原始符号速率 $R_b = SF \cdot \frac{BW}{2^{SF}} = 12 \times \frac{125000}{4096} \approx 366.2\text{ bps}$）**：
    频谱效率极低：$\eta = \frac{366.2}{125000} = 2.93 \times 10^{-3}$，对应 $10\log_{10}(\eta) = \mathbf{-25.33\text{ dB}}$！因此当芯片手册标明 SF12 解调门限为 $\text{SNR}_{\min} = -20.0\text{ dB}$ 时，其真实每比特能量比其实是：

    $$\left(\frac{E_b}{N_0}\right)_{\text{SF12}} = -20.0 - (-25.33) = \mathbf{+5.33\text{ dB}}$$

    它完全处在香农正交波形极限（$-1.59\text{ dB}$）之上，是用 $-25.3\text{ dB}$ 的带宽扩张把 $+5.3\text{ dB}$ 的比特能量摊薄到了 $-20\text{ dB}$ 的热噪声底之下！

### 2.2 四种调制方式同台灵敏度与射频直流功耗手算

假设我们需要以 **$P_{\text{TX}} = +20\text{ dBm}$（$100\text{ mW}$ 射频输出功率）** 发送一帧数据，接收机统一取 $NF = 6.0\text{ dB}$，对比四套真实商用配置：

| 调制体制与典型标准 | 信号带宽 $BW$ | 净物理速率 $R_b$ | 频谱效率 $\eta$ ($\text{bps/Hz}$) | 解调门限 $\text{SNR}_{\min}$ | 接收灵敏度 $S_{\text{rx}}$ 手算结果 | 包络 PAPR | 功放效率 $\eta_{\text{PA}}$ 与 $+20\text{ dBm}$ 时的 PA 直流功耗 |
|---|---|---|---|---|---|---|---|
| **OOK**（433 MHz 简易传感） | $200\text{ kHz}$ | $10\text{ kbps}$ | $0.05$ | $+14.0\text{ dB}$ | $-174+53.0+6+14 = \mathbf{-101.0\text{ dBm}}$ | $3.0\text{ dB}$（均值折半） | 开关态 $\sim 70\%$，平均射频 $50\text{ mW} \implies P_{\text{DC}} \approx \mathbf{71\text{ mW}}$ |
| **GFSK**（BLE 1M / Sub-GHz FSK） | $100\text{ kHz}$ | $50\text{ kbps}$ | $0.50$ | $+9.0\text{ dB}$ | $-174+50.0+6+9 = \mathbf{-109.0\text{ dBm}}$ | **$0\text{ dB}$**（恒包络） | Class-E $\sim 68\% \implies P_{\text{DC}} = \frac{100}{0.68} \approx \mathbf{147\text{ mW}}$（$3.3\text{ V}$ 下 $44.5\text{ mA}$） |
| **LoRa CSS**（SF12, CR 4/5） | $125\text{ kHz}$ | $293\text{ bps}$ | $0.00234$ | **$-20.0\text{ dB}$** | $-174+51.0+6-20 = \mathbf{-137.0\text{ dBm}}$ | **$0\text{ dB}$**（恒包络） | Class-E $\sim 68\% \implies P_{\text{DC}} \approx \mathbf{147\text{ mW}}$（但空口时间长！） |
| **64-QAM OFDM**（Wi-Fi $20\text{ MHz}$ MCS7） | $20\text{ MHz}$ | $65\text{ Mbps}$ | $3.25$ | $+25.0\text{ dB}$ | $-174+73.0+6+25 = \mathbf{-70.0\text{ dBm}}$ | **$9.5\text{ dB}$** | 需 $7\text{ dB}$ 回退防削顶，Class-AB $\eta_{\text{PA}} \approx 18\% \implies P_{\text{DC}} = \frac{100}{0.18} \approx \mathbf{556\text{ mW}}$（$168\text{ mA}$！） |

看最后两列的工程冲击力：
1. **覆盖差距高达 $67\text{ dB}$**：LoRa SF12 灵敏度（$-137\text{ dBm}$）比 $20\text{ MHz}$ 64-QAM Wi-Fi（$-70\text{ dBm}$）深了整整 **$67\text{ dB}$**（功率相差 $5\times 10^6$ 倍！）；
2. **PAPR 功放惩罚**：为了不把 64-QAM 星座点挤爆（要求 EVM $< -28\text{ dB}$），OFDM 线性功放必须从饱和点退回 $7\sim 8\text{ dB}$ 工作，效率从恒包络 FSK/CSS 的 $68\%$ 暴跌至 $18\%$，同样输出 $+20\text{ dBm}$ 射频波，电池抽出的瞬时电流飙升至 **$168\text{ mA}$**（加上 OFDM 高速 ADC/FFT 基带还要再吃 $60\sim 90\text{ mA}$），一颗内阻 $15\,\Omega$ 的 CR2032 纽扣电池当场产生 $0.25\text{ A} \times 15\,\Omega = 3.75\text{ V}$ 压降，瞬间欠压关机！
3. **每比特发射能耗（Energy per Bit）反转陷阱**：虽然 LoRa CSS 瞬时直流功率只有 $147\text{ mW}$，但发 $20\text{ B}$（含头约 $1.3\text{ s}$ 空口时间）要烧掉 $0.147\text{ W} \times 1.3\text{ s} = \mathbf{191\text{ mJ}}$（约 $1.2\text{ mJ/bit}$）；而 $50\text{ kbps}$ GFSK 发 $20\text{ B}$ 只需 $4\text{ ms}$，耗能仅 $0.147\text{ W} \times 0.004\text{ s} = \mathbf{0.59\text{ mJ}}$（低 $320$ 倍！）。所以**距离够得到时，绝不要盲目追求高扩频低速率波形**！

---

## 3. 真实失效边界与硬件选型硬约束

1. **晶振频偏（Crystal CFO）封死超窄带低成本极限**：
    按热噪声公式似乎把带宽缩到 $10\text{ Hz}$ 灵敏度还能再涨 $10\text{ dB}$，为什么做不到？因为廉价石英晶振在 $-40^\circ\text{C}\sim +85^\circ\text{C}$ 温宽下的频率漂移为 $\pm 10\sim \pm 20\text{ ppm}$。在 $f_c = 868\text{ MHz}$ 载频下，$\pm 10\text{ ppm}$ 频偏就是 **$\pm 8.68\text{ kHz}$**！
    - 对 $BW = 125\text{ kHz}$ 的 LoRa CSS，芯片容忍频偏高达 $\pm 25\% BW = \pm 31.25\text{ kHz}$，两毛钱的普通 XTAL 晶振直接可用；
    - 对 $BW = 100\text{ Hz}$ 的 Sigfox UNB 或 NB-IoT $3.75\text{ kHz}$ 单音，终端偏出 $8.68\text{ kHz}$ 早就飞出信道几十倍了，因此必须改用昂贵的 **TCXO（温补晶振，$\pm 0.5\sim \pm 2\text{ ppm}$）** 并在基站侧跑大范围频域盲搜索 FFT。
2. **多普勒与快衰落打碎高 SF 长符号**：
    LoRa SF12（$125\text{ kHz}$）单个符号时长高达 $T_s = \frac{4096}{125000} = \mathbf{32.77\text{ ms}}$！若终端装在时速 $80\text{ km/h}$（$v = 22.2\text{ m/s}$）的货运列车或高速物流车上，$915\text{ MHz}$ 下多普勒频移 $f_d = \frac{v}{c}f_c \approx 67.8\text{ Hz}$，信道相干时间 $T_c \approx \frac{0.423}{f_d} \approx \mathbf{6.2\text{ ms}} \ll T_s$！还没等一个啁啾符号扫完，信道相位已经随机翻转了好几次，且 $31\text{ Hz}$ 的 FFT 仓距与多普勒频偏同量级，直接诱发跨仓能量弥散（ICI），导致 SF11/SF12 在车载高速移动场景下误包率断崖式崩塌（移动场景必须锁定 SF7~SF9 或开启 LoRa 2.4 GHz 宽带 / LTE-M）。
3. **3GPP 单载波折中：为什么 NB-IoT / 5G 上行不用纯 OFDM 而加变换预编码？**
    为了救回终端电池和覆盖，3GPP 在 LTE-M / NB-IoT 上行采用 **SC-FDMA（DFT-s-OFDM）** 乃至 **$\frac{\pi}{2}$-BPSK 单音传输**：在进 IFFT 前先做一次 DFT 扩展或单子载波映射，将上行波形 PAPR 从 $10\text{ dB}$ 强行压回 **$1.5\sim 3.5\text{ dB}$**，把复杂的宽带多流 OFDM 留给市电供电的下行基站——这是非对称物联网链路最经典的跨层波形分工。

## 参考文献

[1] J. G. Proakis and M. Salehi, *Digital Communications*, 5th ed. New York, NY, USA: McGraw-Hill, 2008.
[2] Semtech Corporation, *LoRa Modulation Basics*, Application Note AN1200.22, Rev. 2, May 2015.
[3] L. Vangelista, "Frequency shift chirp modulation: The LoRa modulation," *IEEE Signal Processing Letters*, vol. 24, no. 12, pp. 1818–1821, Dec. 2017.
[4] M. Chiani and A. Elzanaty, "On the LoRa modulation for IoT: Waveform properties and spectral analysis," *IEEE Internet of Things Journal*, vol. 6, no. 5, pp. 8463–8470, Oct. 2019.
[5] U. Raza, P. Kulkarni, and M. Sooriyabandara, "Low power wide area networks: An overview," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 2, pp. 855–873, 2nd Quart. 2017.
[6] T. Jiang and Y. Wu, "An overview: Peak-to-average power ratio reduction techniques for OFDM signals," *IEEE Transactions on Broadcasting*, vol. 54, no. 2, pp. 257–268, June 2008.
[7] 3GPP, *Evolved Universal Terrestrial Radio Access (E-UTRA); Physical channels and modulation*, Technical Specification TS 36.211, V17.2.0, 2022.
