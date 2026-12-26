---
schema_version: '1.0'
id: forward-error-correction-iot
title: 前向纠错 FEC 在 IoT 低功耗通信中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - fading-multipath-iot-channel
  - lorawan-adr-algorithm-analysis
  - link-budget-calculation-lpwan
tags:
  - FEC
  - 信道编码
  - LoRaWAN
  - LDPC
  - Polar
  - ARQ
  - 编码率
---
# 前向纠错 FEC 在 IoT 低功耗通信中的应用

在地下管井水表、森林火险探头或低轨卫星物联网终端中，一次简单的数据重传（ARQ）代价极高：不仅意味着要把整包数据重新开功放再发一遍，更致命的是——为了知道“刚才那一包到底丢没丢”，终端发完上行帧后**必须强制打开射频接收机监听下行 ACK 确认窗口**（如 LoRaWAN 的 `RX1`/`RX2` 或蜂窝 PDCCH）。如果信道处在边缘衰落区，原始未编码误比特率（Raw BER）达到 $2\%$，一帧 $32\text{ B}$（$256\text{ bit}$）的数据包整包无错到达率只有 $(1 - 0.02)^{256} = \mathbf{0.57\%}$，靠 ARQ 重传一百次也发不上去。

**前向纠错（Forward Error Correction, FEC）** 在发射端按代数或图结构预先注入 $n - k$ 个校验冗余比特（编码率 $R_c = k/n$），使接收机无需反向重传请求即可就地纠正受损比特。但在以焦耳（Joule）计较寿命、单包长度往往只有 $16 \sim 64\text{ B}$ 的物联网短包场景下，FEC 面临**有限码长惩罚（偏离香农极限）**与**冗余空口耗电 vs 重传监听耗电**的精确能量博弈。

---

## 1. 物联网短包的理论天花板：有限码长 Polyanskiy 界

经典香农信道容量公式 $C = \frac{1}{2}\log_2(1 + \text{SNR})$（单位：$\text{bits/real dimension}$）隐含了一个在物联网中根本不成立的前提：**码块长度 $n \to \infty$**，此时噪声的平均功率可以靠大数定律完全熨平。

然而工业控制（URLLC）与传感上报的编码块长通常只有 $n = 100 \sim 512\text{ bits}$。在这么短的时间窗内，高斯白噪声的瞬时能量涨落无法被平均掉！2010 年 Polyanskiy、Poor 与 Verdú（PPV）给出了有限码长 $n$、目标块误码率（BLER）为 $\epsilon$ 时的最大可达码率正态近似公式：

$$R^*(n, \epsilon) \approx C - \sqrt{\frac{V}{n}}\, Q^{-1}(\epsilon) + \frac{\log_2 n}{2n}$$

式中 $Q^{-1}(\cdot)$ 为标准高斯右尾函数反函数，**信道色散（Channel Dispersion）** $V$ 在实加性高斯白噪声（BI-AWGN）附近满足 $V = \frac{\text{SNR}(\text{SNR}+2)}{2(\text{SNR}+1)^2} (\log_2 e)^2$。

代入一组真实的 **IoT 传感告警短包参数**手算：设信噪比 $\text{SNR} = 0\text{ dB}$（线性值 $1$），码长 $n = 200\text{ bits}$，要求块误码率 $\epsilon = 10^{-3}$（故 $Q^{-1}(10^{-3}) \approx 3.090$）：
- 渐近香农容量（$n \to \infty$）：$C = \frac{1}{2}\log_2(1 + 1) = \mathbf{0.500\text{ bits/channel use}}$；
- 信道色散：$V = \frac{1 \times 3}{2 \times 4} \times (1.4427)^2 = 0.375 \times 2.0814 \approx 0.7805$；
- 有限码长惩罚项：$\sqrt{\frac{V}{n}}\, Q^{-1}(\epsilon) = \sqrt{\frac{0.7805}{200}} \times 3.090 \approx 0.06247 \times 3.090 \approx \mathbf{0.193}$；
- $n=200$ 真实最高可传码率：$R^*(200, 10^{-3}) \approx 0.500 - 0.193 + 0.019 = \mathbf{0.326\text{ bits/channel use}}$（缩水了 **$34.8\%$**，等效要多交约 **$2.1\text{ dB}$ 的短码长信噪比税**！）。

这条公式直接解释了为什么拿为几千字节大包设计的长码 Turbo/LDPC 直接截断跑 $20\text{ B}$ IoT 短包时性能会大幅跳水，也解释了 5G NR 控制信道/URLLC 转向 **CRC 辅助 Polar 码（CA-Polar）** 与 **咬尾卷积码（TBCC）** 的底层动因。

---

## 2. 主流 IoT 协议中的 FEC + 交织编码流水线拆解

无线衰落信道最喜欢产生“连错一串”的突发错误（Burst Errors），而短分组码/卷积码只擅长纠零星离散错位，因此实用 IoT PHY 一律采用**“白化 + FEC 编码 + 对角/块交织（Interleaving）”**三件套。

### 2.1 LoRa 物理层：Hamming 码 + 对角交织如何把“毁一整符号”拆成“每字错 1 bit”

Semtech LoRa 芯片的编码率参数 `CR` 取值为 $1 \sim 4$，对应实际码率 $R_c = \frac{4}{4 + \text{CR}} \in \left\{\frac{4}{5}, \frac{4}{6}, \frac{4}{7}, \frac{4}{8}\right\}$：
- **`CR = 1`（$R_c = 4/5$）**：仅附加 $1\text{ bit}$ 奇偶校验，**只能检 $1\text{ bit}$ 错，零纠错能力**（纠错能力 $t = \lfloor (d_{\min}-1)/2 \rfloor = \lfloor (2-1)/2 \rfloor = 0$）！很多工程师以为开了默认 `CR=4/5` 就有前向纠错，实则它只能辅助剔除错帧；
- **`CR = 3`（$R_c = 4/7$，经典 $(7,4)$ 汉明码，$d_{\min}=3$）与 `CR = 4`（$R_c = 4/8$，扩展 $(8,4)$ 汉明码，$d_{\min}=4$）**：每个 $4\text{ bit}$ 半字节（Nibble）可**确定纠正 $t = 1\text{ bit}$ 错误**（$(8,4)$ 还能额外检出 $2\text{ bit}$ 双错）。

既然单个码字只能纠 $1\text{ bit}$ 错，一旦工业变频器打来一个微秒脉冲毁掉整整一个 LoRa 啁啾符号（含 $SF = 7 \sim 12$ 个连续比特），汉明码岂不当场失效？奥秘就在紧随其后的 **$SF \times (4+\text{CR})$ 对角交织矩阵（Diagonal Interleaver）**：

```text
以 SF = 7, CR = 4/8 为例: 取 7 个已编码的 8-bit 汉明码字 (共 56 bits) 排成 7×8 矩阵
输入 (每行是 1 个 8-bit 汉明码字 C_0..C_6):       对角重排输出 (生成 8 个 7-bit LoRa 啁啾符号 S_0..S_7):
  C0: [b00 b01 b02 b03 p04 p05 p06 p07]             每个啁啾符号 S_j 从 7 个不同码字各取 1 bit!
  C1: [b10 b11 b12 b13 p14 p15 p16 p17]       ──►   若空中突发干扰彻底撞碎第 3 个啁啾符号 S_3 (7 bits 全错)，
  ...                                               解交织还原回左矩阵后，C0..C6 每个汉明码字**恰好只错 1 bit**!
  C6: [b60 b61 b62 b63 p64 p65 p66 p67]             ──► 7 个 (8,4) 汉明译码器全部完美纠回，实现 0 丢包!
```

### 2.2 软判决（Soft-Decision LLR）相对硬判决的 $+2\text{ dB}$ 白赚增益

在 BLE Coded PHY（$S=2$ 速率 $500\text{ kbps}$ 或 $S=8$ 速率 $125\text{ kbps}$，采用 $K=4, R_c=1/2$ 卷积码 + 模式映射扩展）以及 NB-IoT（控制信道 NPDCCH 采用 $K=7, R_c=1/3$ 咬尾卷积码 TBCC；上行数据 NPUSCH 采用 $R_c=1/3$ Turbo 码）中，接收端绝不先用 `0/1` 阈值一刀切（硬判决），而是直接将每个比特的对数似然比（Log-Likelihood Ratio）：

$$L(b_i) = \ln\frac{P(b_i = 0 \mid y_i)}{P(b_i = 1 \mid y_i)} = \frac{2 \sqrt{E_c}}{\sigma_n^2}\, y_i$$

送入 Viterbi 网格或 BCJR 迭代译码器。保留“这个 0 很笃定（$+6.2$）”与“那个 1 刚好卡在零点附近很可疑（$-0.1$）”的置信度权重后，**软判决译码比硬判决译码在相同 BER 下稳稳节省 $2.0 \sim 2.5\text{ dB}$ 的发射功率**（在深度覆盖下相当于少重复将近一倍次数）！

| 主流编码方案 | 应用标准锚点 | 最小汉明距 / 机制 | 软译码增益 | MCU / 基带译码算力与内存开销 |
|---|---|---|---|---|
| **扩展 Hamming(8,4)** | LoRa PHY (`CR=4/8`) | $d_{\min}=4$，纠 1 检 2 + 对角交织 | $\sim 1.5\text{--}2\text{ dB}$ | 查表级，零负担（集成于 SX126x 状态机） |
| **卷积码 + 模式映射** | BLE 5.0 Coded PHY ($S=2,8$) | $K=4, R=1/2$ + 4× 扩频，灵敏度深达 $-103\text{ dBm}$ | $+5\sim 12\text{ dB}$（综合增益） | 8 状态 Viterbi，片上硬核几十 $\mu\text{W}$ |
| **咬尾卷积码 (TBCC)** | NB-IoT NPDCCH / MIB | $K=7$（64 状态），$R=1/3$，消除尾比特损耗 | $\sim 5.5\text{ dB}$ (@BER $10^{-4}$) | 64 状态环绕 Viterbi（WAVA），极契合几十比特短包 |
| **1/3 Turbo + Chase 重复** | NB-IoT NPUSCH / LTE-M | 双分量 RSC + 交织 + 最高 $128/2048$ 次 HARQ 合并 | 逼近极限，叠加 $10\log_{10}N$ | 迭代译码（8 次 Log-MAP），由蜂窝基带 DSP 承担 |
| **CA-Polar / QC-LDPC** | 5G NR RedCap 控制 / 数据面 | Polar 串行抵消列表（SCL $L=8$）+ CRC 校验筛选 | 短码（Polar）与长码（LDPC）最优 | 复杂度高，专用于 RedCap / eMBB 专用硬核加速 |

---

## 3. 不跳步手算算例：开重冗余 FEC 还是靠 ARQ 重传更省电池？

很多工程师凭直觉认为：“`CR=4/8` 比 `CR=4/5` 空口时间变长了，肯定更费电！”我们用一套真实的 **LoRaWAN Class A 边缘恶劣信道库仑账本**手算证伪这个直觉。

**现场条件**：某地下阀门节点使用 LoRa SF9（$BW = 125\text{ kHz}$，符号周期 $T_s = \frac{512}{125000} = 4.096\text{ ms}$）上报 $PL = 16\text{ B}$ 确认帧（Confirmed Uplink，显式头 $IH=0, CRC=1, DE=0$，前导码 $8$ 符号 $\implies T_{\text{pre}} = 12.25 \times 4.096 = 50.18\text{ ms}$）。$3.3\text{ V}$ 供电下：发射电流 $I_{\text{tx}} = 100\text{ mA}$，接收监听电流 $I_{\text{rx}} = 12\text{ mA}$。
注意 Class A 的隐藏电老虎：**每发一次 Confirmed Uplink，终端必须在 $1\text{ s}$ 后开 `RX1` 监听下行 ACK**（若成功收到 $12\text{ B}$ ACK 帧需开射频约 $T_{\text{ack}} = 85\text{ ms}$；若上行包在空中坏了导致网关没回 ACK，终端会白等 `RX1` 超时后再开 `RX2` 超时，共空听约 $T_{\text{timeout}} = 60\text{ ms}$，随后被迫重发整包！）。

先按 Semtech 标准公式 $n_{\text{pay}} = 8 + \left\lceil \frac{8(16) - 4(9) + 28 + 16}{4 \times 9} \right\rceil (\text{CR}+4) = 8 + \lceil \frac{136}{36} \rceil (\text{CR}+4) = 8 + 4(\text{CR}+4)$ 算出两档编码率的精确单帧空口时长：
- **策略 A（轻冗余 `CR = 1` 即 $4/5$ + 靠 ARQ 重传）**：
    $n_{\text{pay,A}} = 8 + 4 \times 5 = 28$ 符号，$T_{\text{tx,A}} = 50.18 + 28 \times 4.096 = \mathbf{164.87\text{ ms}}$；
- **策略 B（强纠错 `CR = 4` 即 $4/8$ 汉明纠错 + 对角抗脉冲交织）**：
    $n_{\text{pay,B}} = 8 + 4 \times 8 = 40$ 符号，$T_{\text{tx,B}} = 50.18 + 40 \times 4.096 = \mathbf{214.02\text{ ms}}$（单次发射时间仅多出 $+29.8\%$，因为前导码和固定符号头是不随 CR 膨胀的！）。

现在把它们放进有工业脉冲干扰的边缘链路（假设该信噪比下无纠错的 `CR=4/5` 单次收包成功率仅 $P_{\text{A}} = 55\%$，而可纠单符号突发错的 `CR=4/8` 单次收包成功率升至 $P_{\text{B}} = 92\%$，下行 ACK 均可靠）：
1. **策略 A（`CR=4/5`）送达 1 包的期望尝试次数** $\mathbb{E}[M_{\text{A}}] = \frac{1}{0.55} \approx \mathbf{1.818\text{ 次}}$（即平均含 $0.818$ 次失败超时 + $1$ 次成功收 ACK）：

    $$Q_{\text{A}} = 1.818 \times (100\text{ mA} \times 0.16487\text{ s}) + 0.818 \times (12\text{ mA} \times 0.060\text{ s}) + 1 \times (12\text{ mA} \times 0.085\text{ s})$$

    $$Q_{\text{A}} = 29.97 + 0.59 + 1.02 = \mathbf{31.58\text{ mAs}}$$

2. **策略 B（`CR=4/8`）送达 1 包的期望尝试次数** $\mathbb{E}[M_{\text{B}}] = \frac{1}{0.92} \approx \mathbf{1.087\text{ 次}}$：

    $$Q_{\text{B}} = 1.087 \times (100\text{ mA} \times 0.21402\text{ s}) + 0.087 \times (12\text{ mA} \times 0.060\text{ s}) + 1 \times (12\text{ mA} \times 0.085\text{ s})$$

    $$Q_{\text{B}} = 23.26 + 0.06 + 1.02 = \mathbf{24.34\text{ mAs}}$$

手算真相大白：在恶劣边缘信道上，开启 `CR=4/8` 不仅少占用了网关弥足珍贵的半双工下行 ACK 配额，还让终端每成功送达一包**净省 $22.9\%$ 的电池电量**！反之，若节点就在网关脚下（`CR=4/5` 成功率已达 $99\%$），强开 `CR=4/8` 则会白白多费 $\frac{21.4 - 16.5}{16.5} \approx 29.7\%$ 的发射电量——这就是 **FEC 必须与信道质量动态绑定**的铁律。

---

## 4. 真实失效边界与跨层设计陷阱

1. **FEC 的“瀑布悬崖效应（Cliff Effect）”与坏信道倒挂**：
    任何代数/分组 FEC 都存在一个临界原始误比特率拐点 $p_{\text{th}}$（例如 $(7,4)$ 汉明码面对单码字出现 $\ge 2\text{ bit}$ 错误时，不仅纠不回来，还会把原本错 2 位的码字“误纠”成错 3 位的另一个合法码字，使译码后 BER 比不编码还糟！）。当信道深度衰落到 $\text{SNR}$ 低于门限 $3\text{ dB}$ 以上时，单靠压低码率到 $4/8$ 已毫无作用，必须切换到更高扩频因子（升 SF）或相干能量合并（NB-IoT 重复）。
2. **“物理层 FEC + MAC 重传 + 应用层重试”三重乘性风暴**：
    在 NB-IoT 地下室抄表中，物理层 CE Level 2 已经把同一个传输块重复发了 $N_{\text{rep}} = 64$ 次（耗时数秒），MAC 层 HARQ 又配了 $4$ 次重传，如果后端工程师不懂底层机制，在应用层 CoAP/MQTT 客户端里把超时时间死写成 `2000 ms` 并立即重发 $3$ 次——第一包还没在物理层发完 $64$ 次重复，应用层第 2、第 3 包已经压进模组发送队列，瞬间把模组缓冲区撑爆、把小区窄带 PRB 彻底堵死。**工程铁律**：应用层重传超时（RTO）必须大于物理层最大重复/FEC 传输时延的 $2.5$ 倍以上。
3. **自研应用层纠删码（Fountain / Reed-Solomon）的内存与尾延迟代价**：
    在 LoRaWAN FUOTA（组播固件升级，无逐包 ACK 反馈）中，标准采用应用层分片奇偶矩阵纠删码（TS004 Fragmented Data Block Transport）：发 $M$ 个固件分片外加 $K$ 个冗余校验分片，任意丢包不超过 $K$ 片即可在 MCU 端求解线性方程组还原完整固件。但在仅有 $32\text{ KB}$ SRAM 的 Cortex-M0+ 上，若分片矩阵阶数设得过大（如 $M > 256$），高斯消元法的位矩阵内存占用与 Flash 随机擦写耗时会导致看门狗超时复位。

## 参考文献

[1] Y. Polyanskiy, H. V. Poor, and S. Verdú, "Channel coding rate in the finite blocklength regime," *IEEE Transactions on Information Theory*, vol. 56, no. 5, pp. 2307–2359, May 2010.
[2] G. Durisi, T. Koch, and P. Popovski, "Toward massive, ultrareliable, and low-latency wireless communication with short packets," *Proceedings of the IEEE*, vol. 104, no. 9, pp. 1711–1726, Sept. 2016.
[3] P. Robyns, P. Quax, W. Lamotte, and W. Thenaers, "A multi-channel software decoder for the LoRa modulation scheme," in *Proc. IoTBDS*, Funchal, Madeira, Portugal, Mar. 2018, pp. 41–51.
[4] E. Arıkan, "Channel polarization: A method for constructing capacity-achieving codes for symmetric binary-input memoryless channels," *IEEE Transactions on Information Theory*, vol. 55, no. 7, pp. 3051–3073, July 2009.
[5] M. Shirvanimoghaddam, M. S. Mohammadi, R. Abbas, A. Minja, C. Yue, B. Matuz, G. Han, Z. Lin, W. Liu, Y. Li, S. Johnson, and B. Vucetic, "Short block-length codes for ultra-reliable low latency communications," *IEEE Communications Magazine*, vol. 57, no. 2, pp. 130–137, Feb. 2019.
[6] 3GPP, *Evolved Universal Terrestrial Radio Access (E-UTRA); Multiplexing and channel coding*, Technical Specification TS 36.212, V17.1.0, 2022.
[7] LoRa Alliance, *LoRaWAN Fragmented Data Block Transport Specification TS004-2.0.0*, 2022.
