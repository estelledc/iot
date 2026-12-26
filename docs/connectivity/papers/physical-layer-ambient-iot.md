---
schema_version: '1.0'
id: physical-layer-ambient-iot
title: Ambient IoT 物理层设计：信道、信号与链路预算
layer: 2
content_type: paper_reading
difficulty: frontier
reading_time: 20
prerequisites:
  - ambient-iot-standardization-6g
  - backscatter-communication-ambient-iot
tags:
  - Ambient IoT
  - 物理层
  - 反向散射
  - 链路预算
  - 3GPP
  - 无线接入
target_paper:
  title: "Physical Layer Design for Ambient IoT"
  authors:
    - Rohit Singh
    - Anil Kumar Yerrapragada
    - Radha Krishna Ganti
  year: 2025
  doi: 10.48550/arXiv.2501.09416
  url: https://arxiv.org/abs/2501.09416
---
# Ambient IoT 物理层设计：信道、信号与链路预算

## 1. 核心矛盾：微瓦级包络检波终端如何塞进 5G NR 正交频分复用网格？

当 3GPP Release 19 把无电池/微取能标签（Ambient IoT, A-IoT）纳入蜂窝标准时，物理层（PHY）面临一个极其尖锐的双向兼容难题：

* **标签侧硬件极限**：Device 1 与 Device 2a 标签峰值功耗被死死卡在 $1\ \mu\text{W} \sim 100\ \mu\text{W}$ 量级，内部既没有高频锁相环（PLL）和正交混频器（I/Q Mixer），更不可能运行几百点 FFT 与高迭代 LDPC 译码器；下行接收几乎只能依赖无源二极管**包络检波器（Envelope Detector）**加比较器，读取射频信号幅度的“有/无”（即开关键控 OOK）。
* **基站侧频谱共存硬约束**：蜂窝基站（gNB）工作在严格的 5G NR 时频资源网格（如子载波间隔 $\Delta f = 15\ \text{kHz}$ 的物理资源块 PRB）上。如果基站在时域直接发射未整形的矩形单载波 OOK 方波，其 $\text{sinc}(f)$ 频谱旁瓣会严重溅射到相邻 5G 用户的 PRB 中，破坏子载波正交性并违反邻道泄漏比（ACLR）法规。

Rohit Singh、Anil Kumar Yerrapragada 与 Radha Krishna Ganti（印度理工学院马德拉斯分校，IIT Madras）在论文 *Physical Layer Design for Ambient IoT*（arXiv:2501.09416，2025）中深入拆解了 3GPP Rel-19 A-IoT 物理层的极简双信道体系（**PRDCH** 与 **PDRCH**）、利用 **DFT-s-OFDM 在 NR 网格内合成时域多码片 OOK 波形（OOK-1 / OOK-4）** 的信号生成机制、线路编码（Manchester vs PIE）权衡，并通过链路级仿真（LLS）量化了传输块大小、门限判决方式与每符号码片数 $M$ 对块误码率（BLER）的影响。

---

## 2. 极简物理信道架构与时频波形生成机制

### 2.1 砍掉冗余控制信道：PRDCH 与 PDRCH 双通道模型

传统 5G NR 区分广播（PBCH）、控制（PDCCH/PUCCH）与数据（PDSCH/PUSCH）等多套物理信道，伴随盲检与复杂控制信令开销。A-IoT 物理层将其大幅折叠为两条单向核心物理信道：

```text
+-----------------------+       下行激励 CW + PRDCH (DFT-s-OFDM OOK)      +------------------------+
|  5G gNB / A-IoT       | ==============================================> |  A-IoT Device (Tag)    |
|  Reader               |   [前导码同步 + 帧控制头 + 20/96 bit TB + CRC]  |  - 包络检波器 + 比较器 |
|  - NR PRB 资源网格映射 |                                                 |  - Manchester/PIE 解码 |
|  - CW 载波提供/自干扰抑制| <============================================== |  - 阻抗调制反向散射    |
+-----------------------+       上行 PDRCH (反向散射 OOK/BPSK 或有源 FSK) +------------------------+
                            [随机接入竞争响应 / ID 上报 / ACK / 传感器载荷]
```

1. **PRDCH（Physical Reader-to-Device Channel，读写器到设备物理信道）**：唯一下行物理信道，统一承载高层配置/寻呼载荷与 L1 物理层控制信令，支持与现有 5G NR FDD/TDD 带内（In-band，占用若干独立 PRB）或保护带（Guard-band）正交复用。
2. **PDRCH（Physical Device-to-Reader Channel，设备到读写器物理信道）**：唯一上行物理信道，承载基于竞争的随机接入响应（如类时隙 ALOHA 盘点应答）、设备标识、高层传感数据及 L1 ACK/NACK 反馈。无源/半无源设备（Device 1 / 2a）采用外部连续波激励下的反向散射调制，有源极低功耗设备（Device 2b）采用窄带 OOK 或 FSK 主动发射。

### 2.2 下行 PRDCH 核心技巧：基于 NR OFDM 发射机合成 OOK-1 与 OOK-4

如何在不改动 5G 基站标准 CP-OFDM IFFT 发射链路的前提下，让只看时域包络的标签收到干净的 OOK 脉冲？3GPP 标准化了两种波形映射策略（论文重点剖析对象）：

* **OOK-1（单 OFDM 符号承载 $M = 1$ 个 OOK 码片）**：
    在一个 OFDM 符号周期内只传 $1$ 个码片（Chip）。若当前码片 $c_k = 1$，基站在分配给 A-IoT 的 $N_{\text{sc}}$ 个子载波上填入恒定幅相序列（经峰均比 PAPR 优化相移）并做 IFFT 发送；若当前码片 $c_k = 0$，这 $N_{\text{sc}}$ 个子载波直接填 $0$（静默）。
    - *优点*：信号完全严格限制在分配的子载波内，消光比极高，无码片间串扰。
    - *瓶颈*：码片速率被死锁在 OFDM 符号速率上！在 $\Delta f = 15\ \text{kHz}$ 子载波间隔下，含循环前缀（CP）的单符号时长约 $71.43\ \mu\text{s}$，码片率上限仅 $14\ \text{kchips/s}$，经码率 $1/2$ 的 Manchester 编码后原始比特率仅 $7\ \text{kbps}$。

* **OOK-4（单 OFDM 符号内复用 $M > 1$ 个时域 OOK 码片，基于 DFT-s-OFDM / LS 映射）**：
    为了在不扩大子载波间隔的前提下把下行速率翻倍，OOK-4 在**同一个 OFDM 符号的有用时长 $T_u = 1/\Delta f$ 内塞入 $M$ 个（如 $M = 2, 4, 8$）高/低包络子脉冲**。其数学生成流水线如下：

```text
M 个二值码片 c=[c_0..c_{M-1}] ──► 上采样构造长度 N_dft 的时域矩形包络向量 x[n]
  ──► N_dft 点 DFT (或最小二乘 LS 拟合) ──► 频域映射至分配的 N_sc 个 NR 子载波
  ──► N_fft 点大 IFFT ──► 插入循环前缀 (CP，注意首码片需预旋转对齐相位连续性) ──► 射频发出
```

设单个 OFDM 符号内的目标时域包络采样向量为 $\mathbf{x} \in \mathbb{C}^{N_{\text{dft}} \times 1}$（由 $M$ 个码片脉冲与低PAPR相位序列相乘构成），首先经 $N_{\text{dft}} = N_{\text{sc}}$ 点离散傅里叶变换映射到频域子载波系数 $X[k]$：

$$X[k] = \frac{1}{\sqrt{N_{\text{sc}}}} \sum_{n=0}^{N_{\text{sc}}-1} x[n]\, e^{-j \frac{2\pi k n}{N_{\text{sc}}}}, \qquad k = 0, 1, \dots, N_{\text{sc}}-1$$

随后将 $X[k]$ 放入 $N_{\text{fft}}$ 点系统带宽内的指定连续子载波索引集合 $\mathcal{K}_{\text{A-IoT}}$，其余子载波留给正常 5G NR 用户，再经 $N_{\text{fft}}$ 点 IFFT 输出时域基带波形 $s[m]$。本质上，这相当于对理想时域方波做了理想砖墙带通滤波（带宽 $B = N_{\text{sc}}\Delta f$）：既保证了零带外频谱泄漏，又在时域近似重构出 $M$ 个起伏的幅度脉冲供标签包络检波！

### 2.3 线路编码（Manchester vs PIE）与非相干包络门限判决

由于标签使用高漂移 RC 时钟且无直流耦合稳压基准，信息比特在映射为 OOK 码片前必须经过线路编码（Line Coding）：

1. **Manchester（曼彻斯特编码）**：比特 `1` 编码为双码片 `10`，比特 `0` 编码为 `01`。**定长码**（每比特严格对应 2 个码片，编码率 $R_{\text{line}} = 1/2$），每个比特周期内必有一次电平跳变、零均值直流平衡，即便单个码片受噪声翻转，也不会破坏后续比特的码片边界对齐。
2. **PIE（Pulse Interval Encoding，脉冲间隔编码）**：借鉴 EPC Gen2 RFID，用短周期（如 `10`）表示 `0`，长周期（如 `1110`）表示 `1`。**变长码**虽能略微调节平均高电平供能占空比，但一旦接收端把某个边界码片误判，会导致后续所有比特发生**同步滑移（Synchronization Slip / Error Propagation）**，整包 CRC 直接校验失败。

在接收端，标签包络检波器对第 $m$ 个码片窗口 $\mathcal{I}_m$（含 $L_c$ 个采样点）累计能量并与门限 $\gamma_{\text{th}}$ 比较：

$$y_m = \frac{1}{L_c} \sum_{n \in \mathcal{I}_m} \lvert r[n] \rvert^2 \underset{\hat{c}_m = 0}{\overset{\hat{c}_m = 1}{\gtrless}} \gamma_{\text{th}}$$

论文对比了**固定门限**与**基于前导码估计的自适应门限**：在多径衰落信道下，接收信号幅度剧烈起伏，固定门限必然在高 SNR 区仍残留误码平层（Error Floor）；利用帧头已知前导码实时估计当前包的高电平均值 $\hat{\mu}_1$ 与噪声底均值 $\hat{\mu}_0$，取自适应门限 $\gamma_{\text{th}} \approx \frac{\sqrt{\hat{\mu}_1} + \sqrt{\hat{\mu}_0}}{2}$ 的平方或加权均值，才能随信道衰落动态跟踪判决面。

---

## 3. 不跳步手算算例：PRDCH 时频资源速率账本与双程链路预算

### 算例 A：OOK-1 与 OOK-4 在 1 个 5G PRB 内的空口时长与带宽效率手算

* **给定系统配置**：5G NR 子载波间隔 $\Delta f = 15\ \text{kHz}$；分配给 A-IoT 下行 PRDCH 的带宽为 **3 个 PRB**（$N_{\text{sc}} = 3 \times 12 = 36$ 个子载波，占用带宽 $B = 36 \times 15\ \text{kHz} = 540\ \text{kHz}$）；常规 CP 下 $1\ \text{ms}$ 时隙含 $14$ 个 OFDM 符号（有用符号时长 $T_u = 1/15\ \text{kHz} = 66.67\ \mu\text{s}$，平均含 CP 总符号时长 $T_{\text{sym}} = 1000 / 14 \approx 71.43\ \mu\text{s}$）。
* **传输负载**：论文评测的大传输块 $\text{TBS} = 96\ \text{bits}$，附加 $16\ \text{bits}$ CRC、卷积/重复编码码率取 $R_{\text{FEC}} = 1/2$（共 $224$ 编码比特），再经 Manchester 线路编码（$R_{\text{line}} = 1/2$，共 $448$ 个 OOK 码片），另加 $32$ 码片前导同步头，整帧总计 $N_{\text{chips}} = 480$ 个码片。

1. **采用 OOK-1（$M = 1\ \text{chip/symbol}$）**：
    - 码片速率：$R_{\text{chip,1}} = \frac{1}{71.43\ \mu\text{s}} = 14.0\ \text{kchips/s}$（净信息速率约 $96\ \text{bits} / (480 / 14\ \text{ms}) \approx 2.80\ \text{kbps}$）。
    - 发送 $480$ 码片所需 OFDM 符号数：$480$ 个符号，空口占用时长 $T_{\text{air,1}} = \frac{480}{14}\ \text{ms} \approx 34.29\ \text{ms}$。
2. **切换为 OOK-4（取 $M = 4\ \text{chips/symbol}$）**：
    - 码片速率提升 $4$ 倍：$R_{\text{chip,4}} = 4 \times 14.0 = 56.0\ \text{kchips/s}$，单码片宽度压缩为 $T_c = T_u / 4 = 16.67\ \mu\text{s}$。
    - 所需 OFDM 符号数降至 $480 / 4 = 120$ 个符号，空口时长缩短为 $T_{\text{air,4}} = \frac{120}{14}\ \text{ms} \approx 8.57\ \text{ms}$。
    - **检验脉冲成形失真裕度**：单码片主瓣零点带宽需求约为 $1/T_c = 60\ \text{kHz}$。在 $B = 540\ \text{kHz}$（3 个 PRB）内可容纳约 $9$ 倍码片基频谐波，吉布斯振铃较轻；但若只分配 **1 个 PRB（$B = 180\ \text{kHz}$）** 却强开 $M = 8$（$T_c = 8.33\ \mu\text{s}$，$1/T_c = 120\ \text{kHz}$），频带连二次谐波都被全部削掉，时域脉冲严重展宽圆化，`0` 码片残留底电平时常窜高至峰值功率的 $15\% \sim 25\%$，直接导致包络检波 SNR 恶化数个 $\text{dB}$！

### 算例 B：下行取能受限 vs 上行 PDRCH 解调灵敏度的不对称半径核算

* **给定射频参数**：频段 $f = 900\ \text{MHz}$（$\lambda = 0.333\ \text{m}$）；读写器等效全向辐射功率 $\text{EIRP} = 33\ \text{dBm}$（$2\ \text{W}$）；标签天线增益 $G_{\text{tag}} = 0\ \text{dBi}$；Device 1 无源整流冷启动灵敏度门限 $P_{\text{wake}} = -18\ \text{dBm}$，包络检波接收灵敏度 $P_{\text{sens, tag}} = -32\ \text{dBm}$；上行 PDRCH 码片率 $7.5\ \text{kchips/s}$（等效信号带宽 $B_{\text{ul}} = 15\ \text{kHz}$），OOK 反向散射损耗 $-7\ \text{dB}$，读写器接收天线增益 $G_{\text{rx}} = 6\ \text{dBi}$，噪声系数 $\text{NF} = 5\ \text{dB}$，解调门限 $\text{SNR}_{\min} = 8\ \text{dB}$（假设采用双站分离或理想自干扰抵消）。

1. **下行无源冷启动最大距离 $d_{\text{power}}$**：
    最大允许下行路径损耗 $\text{PL}_{\max, \text{pwr}} = 33 + 0 - (-18) = 51.0\ \text{dB}$。由 $\text{FSPL}(d) = 31.53 + 20\log_{10}(d)$（$900\ \text{MHz}$ 下 $1\ \text{m}$ 损耗为 $31.53\ \text{dB}$）解得：

    $$d_{\text{power}} = 10^{\frac{51.0 - 31.53}{20}} = 10^{0.9735} \approx 9.41\ \text{m}$$

2. **下行包络检波最大通信距离 $d_{\text{dl, comm}}$（如 Device 2a 已有储能供电）**：
    允许路径损耗 $\text{PL}_{\max, \text{dl}} = 33 - (-32) = 65.0\ \text{dB}$，解得 $d_{\text{dl, comm}} = 10^{\frac{65.0 - 31.53}{20}} \approx 47.15\ \text{m}$。
3. **上行 PDRCH 反向散射最大通信距离 $d_{\text{ul}}$（单站等距 $d_1 = d_2 = d$）**：
    - 读写器接收灵敏度：$P_{\text{sens, rdr}} = -174 + 10\log_{10}(15{,}000) + 5 + 8 = -174 + 41.76 + 13 = -119.24\ \text{dBm}$。
    - 双程总预算：$33 - \text{FSPL}(d) - 7 + 6 - \text{FSPL}(d) \ge -119.24 \implies 2\,\text{FSPL}(d) \le 151.24\ \text{dB} \implies \text{FSPL}(d) \le 75.62\ \text{dB}$。
    - 解得热噪声受限下的上行最大距离 $d_{\text{ul}} = 10^{\frac{75.62 - 31.53}{20}} \approx 160.1\ \text{m}$（若计入室内多径遮挡余量 $15\ \text{dB}$，实际约 $28.5\ \text{m}$）。
    - **工程结论**：对无储能 Device 1，系统死死卡在 **$9.41\ \text{m}$ 的下行射频整流开启门槛**上，上行再灵敏也救不了醒不过来的标签；而一旦引入微储能（Device 2a）跨过 $-18\ \text{dBm}$ 冷启动死区，有效覆盖半径可立刻跃升 $3 \sim 5$ 倍！

---

## 4. 论文链路级仿真（LLS）核心发现汇总

论文在 $20\ \text{bits}$（短控制/ID 应答帧）与 $96\ \text{bits}$（完整传感/盘点帧）两种传输块大小（TBS）下进行了系统链路级仿真，核心定量规律如下：

| 评测维度 | 论文对比配置 | 链路级仿真（BLER vs SNR）关键规律与物理成因 |
| --- | --- | --- |
| **判决门限机制** | 固定门限 vs 前导码自适应门限 | 固定门限在衰落信道下高 SNR 区出现明显 BLER 平层；**自适应门限**随每包瞬时信道幅度动态重标定判决面，彻底消除门层并在 $\text{BLER} = 10^{-1}$ 处带来显著 SNR 增益 |
| **每符号码片数 $M$** | OOK-1（$M=1$）vs OOK-4（$M=2, 4, 8$） | 在固定分配带宽内，随着 $M$ 增大，吞吐率线性翻倍，但 DFT 频域子载波截断引发的吉布斯振铃与码片间能量串扰加剧，达到 $\text{BLER} = 10^{-1}$ 所需的 **SNR 门限随 $M$ 增加而单调抬升** |
| **传输块大小（TBS）** | $\text{TBS} = 20\ \text{bits}$ vs $\text{TBS} = 96\ \text{bits}$ | 相同码片误码率与时钟漂移下，$20\ \text{bits}$ 短帧的达到 $10\%$ BLER 所需 SNR 更低，且帧长缩短 $4/5$ 后，标签自由运行 RC 振荡器在帧尾累积的采样相位偏移大幅减轻 |
| **上行 PDRCH 编码与速率** | 低码片率（如 $7.5\ \text{kchips/s}$）+ Manchester + 信道编码 | 低码片率拉长了读写器相干/非相干积分窗口，配合前向纠错码可对抗深衰落与反向散射双程损耗，但延长了单标签占空时间、降低了单位时间多标签盘点密度 |

---

## 5. 失效边界与物理层工程代价

1. **大频偏 RC 时钟在长帧下的码片边界滑移**：
    若标签本地 RC 时钟相对基站存在 $\epsilon = 10{,}000\ \text{ppm}$（即 $1\%$）的频偏，在连续接收 $50$ 个码片后，采样点就会累积漂移 $50 \times 0.01 = 0.5$ 个码片周期，恰好从脉冲中心滑落到跳变沿！因此无晶振标签**绝对不能靠帧头一次同步硬撑几百码片**，接收电路必须利用 Manchester 编码每比特必有的跳变沿做连续数字锁相/边沿重对齐（Edge Re-synchronization），或在 PRDCH 中周期插入重同步脉冲。
2. **OOK-4 的峰均比（PAPR）与频谱效率损失**：
    为了照顾标签几微瓦的包络检波器，基站被迫把原本可跑 64-QAM / 256-QAM（频谱效率 $4 \sim 7\ \text{bps/Hz}$）的 5G PRB 降级用来发时域单自由度 OOK（$540\ \text{kHz}$ 带宽仅传几 $\text{kbps}$ 至几十 $\text{kbps}$，频谱效率低至 $0.01 \sim 0.1\ \text{bps/Hz}$）。这意味着运营商只适合在低负载时段、窄保护带或物联网专用微时隙中切出少量 PRB 给 PRDCH。
3. **跨小区与并发读写器连续波干扰（Reader-to-Reader / CW Interference）**：
    PDRCH 反向散射本身不选频，它会把落在标签宽带天线上的**任何强邻站载波或同频干扰**一并调制反射出去，同时邻近基站的强下行 OOK 脉冲会直接打穿包络检波器的非选频宽带二极管（包络检波器在无高 $Q$ 声表滤波器 SAW 时几乎没有邻道选择性！），因此在密集部署场景下必须依赖基站间的严格时频静音协调。

---

## 参考文献

1. Rohit Singh, Anil Kumar Yerrapragada, and Radha Krishna Ganti, "Physical Layer Design for Ambient IoT," *arXiv preprint arXiv:2501.09416* (also in *IEEE Communications Standards Magazine*), Jan. 2025.
2. 3GPP TR 38.848, "Study on Ambient IoT (Internet of Things) in RAN," V18.0.0, 3rd Generation Partnership Project, Sept. 2023.
3. 3GPP RP-234058, "New SID: Study on solutions for Ambient IoT (Internet of Things) in NR," 3GPP TSG RAN Meeting #102, Dec. 2023.
4. Kan Zheng, Rongtao Xu, Jie Mei, Haojun Yang, Lei Lei, and Xianbin Wang, "Ambient IoT towards 6G: Standardization, Potentials, and Challenges," *arXiv preprint arXiv:2412.12519*, Dec. 2024.
