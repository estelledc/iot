---
schema_version: '1.0'
id: noma-iot-access
title: NOMA 非正交多址接入技术：让更多设备"同时说话"
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - 5g-mmtc-massive-iot-connection
  - grant-free-access-massive-iot
tags:
  - NOMA
  - SIC
  - 功率域
  - 免调度
  - SCMA
  - mMTC
  - MUST
---
# NOMA 非正交多址接入技术：让更多设备"同时说话"

从 1G 的频分（FDMA）、2G 的时分（TDMA）、3G 的正交码分到 4G/5G 的正交频分（OFDMA），传统无线蜂窝网一直恪守一条铁律：**同一块最小正交时频资源粒子（RE/PRB）在同一空间波束内，同一时刻只准分配给唯一 1 台设备**，靠波形正交性保证用户间零互干扰。

然而在物联网场景下，正交多址（OMA）撞上了两堵墙：第一，当一台距基站仅 $100\text{ m}$ 的高信噪比近端设备与一台距基站 $2\text{ km}$ 的低信噪比边缘水表按时分/频分平分带宽时，近端设备极高的信噪比只换来对数函数 $\log_2(1+\text{SNR})$ 极其缓慢的增长，而损失一半带宽因子 $\frac{1}{2}$ 却是线性腰斩；第二，一万台传感器争抢几十个正交资源块时，正交硬上限直接锁死了并发接入连接数。**非正交多址（Non-Orthogonal Multiple Access, NOMA）** 主动打破正交隔离，允许两台或多台设备在同一时间、同一频率上叠加传输，通过在**功率域**或**稀疏码域**拉开特征，并在接收端执行**串行干扰消除（Successive Interference Cancellation, SIC）** 剥洋葱式逐层解码。（注：上行海量过载与码域 SCMA/网关多包分离详见姊妹篇 [非正交多址NOMA在大规模IoT中的应用](non-orthogonal-multiple-access-noma.md)，本文聚焦功率域叠加编码、SIC 数学模型、残余误差崩溃阈值与 3GPP 标准化真实取舍。）

---

## 1. 功率域 NOMA 核心模型：叠加编码（SC）与串行干扰消除（SIC）

以单天线基站下行同时服务两台物联网终端为例：用户 1 为处于地下表井的**边缘弱信道设备**，用户 2 为处于视距屋顶的**近端强信道设备**，复信道增益满足 $\lvert h_1 \rvert^2 \ll \lvert h_2 \rvert^2$，接收机端加性高斯白噪声功率均为 $N_0 B$（归一化带宽 $B = 1\text{ Hz}$，记双方归一化基准信噪比为 $\Gamma_1 = \frac{P \lvert h_1 \rvert^2}{N_0} \ll \Gamma_2 = \frac{P \lvert h_2 \rvert^2}{N_0}$，其中 $P$ 为基站总发射功率）。

### 1.1 反直觉的功率分配与“先解强信号再相减”流水线

在功率域 NOMA 中，基站将两路零均值单位功率调制符号 $s_1, s_2$（$\mathbb{E}[\lvert s_i \rvert^2]=1$）按功率分配比例 $\alpha_1, \alpha_2$（满足 $\alpha_1 + \alpha_2 = 1$）直接线性叠加在同一时频块上发出：**为了兼顾边缘覆盖公平性并为 SIC 创造功率阶梯，必须把绝大部分功率分给信道差的边缘用户 1（即 $\alpha_1 > \alpha_2$）**：

$$x = \sqrt{\alpha_1 P}\, s_1 + \sqrt{\alpha_2 P}\, s_2$$

两台终端各自收到的基带信号 $y_i = h_i x + w_i$ 进入截然不同的解调路径：

```text
1) 边缘弱用户 UE1 (收到 y_1 = h_1*(√(α1·P)s_1 + √(α2·P)s_2) + w_1):
   ──► α1 >> α2，s_1 本身占大头！直接把小功率的 s_2 当背景高斯噪声硬解 s_1 (零额外硬件复杂度)

2) 近端强用户 UE2 (收到 y_2 = h_2*(√(α1·P)s_1 + √(α2·P)s_2) + w_2):
   ──► 第 1 步 [解他人]: 先把己方小信号 s_2 当噪声，解调出大功率的 s_1 (因为 Γ2 >> Γ1，UE2 解 s_1 比 UE1 自己解还轻松!)
   ──► 第 2 步 [重重构]: 将译码并通过 CRC 的比特重新编码调制为 ŝ_1，乘上本地估计的信道 ĥ_2·√(α1·P)
   ──► 第 3 步 [SIC相减]: ỹ_2 = y_2 - ĥ_2·√(α1·P)ŝ_1 ≈ h_2·√(α2·P)s_2 + w_2 ──► 在无互扰干净底噪上解出己方 s_2!
```

### 1.2 可达速率域公式 vs 正交多址（OMA）

在理想完美 SIC（$\hat{s}_1 = s_1$ 且 $\hat{h}_2 = h_2$）条件下，两用户的有效接收信干噪比（SINR）与香农可达频谱效率（单位 $\text{bps/Hz}$）分别为：
1. **边缘弱用户 UE1**（受 UE2 功率 $\alpha_2 P \lvert h_1 \rvert^2$ 干扰）：

    $$\text{SINR}_1^{\text{NOMA}} = \frac{\alpha_1 P \lvert h_1 \rvert^2}{\alpha_2 P \lvert h_1 \rvert^2 + N_0} = \frac{\alpha_1 \Gamma_1}{\alpha_2 \Gamma_1 + 1}, \qquad R_1^{\text{NOMA}} = \log_2\!\left(1 + \frac{\alpha_1 \Gamma_1}{\alpha_2 \Gamma_1 + 1}\right)$$

    > **SIC 可解性充要条件**：近端 UE2 想要成功剥离 $s_1$，它在第 1 步看到的 $s_1$ 信干噪比 $\text{SINR}_{2\to 1} = \frac{\alpha_1 \Gamma_2}{\alpha_2 \Gamma_2 + 1}$ 必须不低于目标码率门限。由于函数 $f(\Gamma) = \frac{\alpha_1 \Gamma}{\alpha_2 \Gamma + 1}$ 关于 $\Gamma$ 严格单调递增，只要 $\Gamma_2 > \Gamma_1$，就有 $\text{SINR}_{2\to 1} > \text{SINR}_1^{\text{NOMA}}$ 恒成立——**只要边缘 UE1 自己能解出 $s_1$，近端 UE2 就一定能百分百解出并剥掉 $s_1$**！
2. **近端强用户 UE2**（剥净 $s_1$ 后仅剩白噪声底）：

    $$\text{SNR}_2^{\text{NOMA}} = \alpha_2 \Gamma_2, \qquad R_2^{\text{NOMA}} = \log_2(1 + \alpha_2 \Gamma_2)$$

对比传统 **正交多址 OMA（如 OFDMA/TDMA 按时间或带宽比例 $\tau_1 + \tau_2 = 1$ 切分，且总能量守恒分功率 $P_1 + P_2 = P$，最常见等带宽等功率切分 $\tau_1 = \tau_2 = 0.5$）**：

$$R_1^{\text{OMA}} = \frac{1}{2}\log_2(1 + \Gamma_1), \qquad R_2^{\text{OMA}} = \frac{1}{2}\log_2(1 + \Gamma_2)$$

信息论早已证明（Cover-Thomas 退化高斯广播信道定理）：叠加编码 + SIC 的速率对 $(R_1^{\text{NOMA}}, R_2^{\text{NOMA}})$ 严格踩在**广播信道容量域的最外层 Pareto 上界**上，除两个极端独占顶点外处处严格包络 OMA！

---

## 2. 不跳步手算算例：NOMA 容量红利与“非理想 SIC 残余崩盘点”

让我们代入一组真实的蜂窝园区参数，既算出 NOMA 赢在哪里，更算出**信道估计只要偏一点点，SIC 残余干扰是如何反噬增益的**！

**参数设定**：边缘水表 UE1 基准信噪比 $\Gamma_1 = 0\text{ dB}$（线性值 $\mathbf{1}$）；近端监控网关 UE2 基准信噪比 $\Gamma_2 = 20\text{ dB}$（线性值 $\mathbf{100}$，两者相差 $20\text{ dB}$ 路径损耗）。
- **基准方案（正交 OFDMA，各分一半子载波 $\tau_1 = \tau_2 = 0.5$）**：
    - 边缘 UE1：$R_1^{\text{OMA}} = 0.5 \log_2(1 + 1) = \mathbf{0.500\text{ bps/Hz}}$；
    - 近端 UE2：$R_2^{\text{OMA}} = 0.5 \log_2(1 + 100) = 0.5 \times 6.658 = \mathbf{3.329\text{ bps/Hz}}$；
    - **OMA 系统总频谱效率**：$R_{\text{sum}}^{\text{OMA}} = 0.500 + 3.329 = \mathbf{3.829\text{ bps/Hz}}$。

- **对比方案（功率域 NOMA，分给边缘水表 $\alpha_1 = 0.80$ 功率，分给近端网关 $\alpha_2 = 0.20$ 功率，全带宽共享）**：
    1. **边缘 UE1 速率**：

        $$\text{SINR}_1^{\text{NOMA}} = \frac{0.80 \times 1}{0.20 \times 1 + 1} = \frac{0.80}{1.20} = 0.6667 \implies R_1^{\text{NOMA}} = \log_2(1.6667) \approx \mathbf{0.737\text{ bps/Hz}}\quad (\text{比 OMA 暴涨 } \mathbf{+47.4\%}!)$$

    2. **理想完美 SIC 下近端 UE2 速率**：
        剥离 $s_1$ 后，$\text{SNR}_2^{\text{NOMA}} = 0.20 \times 100 = 20$：

        $$R_2^{\text{NOMA,ideal}} = \log_2(1 + 20) \approx \mathbf{4.392\text{ bps/Hz}}\quad (\text{比 OMA 净增 } \mathbf{+31.9\%}!)$$

        **理想 NOMA 总频谱效率**：$R_{\text{sum}}^{\text{NOMA}} = 0.737 + 4.392 = \mathbf{5.129\text{ bps/Hz}}$（边缘与近端**双赢**，总吞吐提升 **$+34.0\%$**！）。
    3. **残酷现实检验：引入非理想 SIC 残余误差因子 $\beta$**！
        在真实接收机中，由于信道估计误差 $\Delta h_2 = h_2 - \hat{h}_2$、ADC 量化噪声与射频相位噪声，相减后总会有比例为 $\beta \in [0, 1]$ 的强信号功率残留消不干净，此时 UE2 的真实信干噪比退化为：

        $$\text{SINR}_{2,\text{imp}} = \frac{\alpha_2 \Gamma_2}{\beta \cdot \alpha_1 \Gamma_2 + 1}$$

    - 若信道估计与相位跟踪稍有粗糙，残余比例达到 **$\beta = 5\%$（$-13\text{ dB}$ 对消残差）**：

        $$\text{SINR}_{2,\text{imp}} = \frac{20}{0.05 \times 80 + 1} = \frac{20}{4 + 1} = \mathbf{4.0} \implies R_{2,\text{imp}} = \log_2(1 + 4.0) = \mathbf{2.322\text{ bps/Hz}}!$$

        看到没有？仅仅 $5\%$ 的大功率 $s_1$ 残渣没擦干净，UE2 的速率就从 $4.392\text{ bps/Hz}$ 暴跌到 $2.322\text{ bps/Hz}$（比普通 OMA 的 $3.329\text{ bps/Hz}$ 还亏掉 $30\%$！），总吞吐掉到 $3.059\text{ bps/Hz}$，NOMA 彻底翻车！
    - 要让 UE2 在 NOMA 下不输给 OMA（即要求 $R_{2,\text{imp}} \ge 3.329 \implies \text{SINR}_{2,\text{imp}} \ge \sqrt{101}-1 \approx 9.05$），残余系数必须压到：

        $$\frac{20}{80\beta + 1} \ge 9.05 \implies \beta \le \mathbf{1.51\%\ (\text{要求对消深度优于 } -18.2\text{ dB})}$$

---

## 3. 为什么 3GPP 最终没有在 5G NR Rel-16 强制标配功率域 NOMA？

很多过时的综述把 NOMA 写成“5G 必选核心标准技术”，这与真实 3GPP 标准化历史严重不符。把这段工业演进看透，才能建立真正的标准工程审美：

1. **LTE Rel-13 MUST（下行多用户叠加传输）浅尝辄止**：
    3GPP 曾在 LTE Rel-13 标准化过名为 **MUST** 的下行两用户叠加特性（把远近两用户的 QPSK 星座点按不等功率复合成一个非均匀 16-QAM 星座），但由于要求近端手机接收机改动盲检测与干扰消除硬件、且在已有 MU-MIMO 的宏站上边际平均小区吞吐增益不足 $5\%\sim 10\%$，全球几乎没有运营商和终端芯片在商用网开启 MUST。
2. **5G NR Rel-16 NOMA 研究项（TR 38.812）的最终搁置结论**：
    在 Rel-15/16 期间，十几家大厂向 3GPP 提交了功率域 NOMA、SCMA、MUSA、PDMA、IGMA 等十余种上行免调度 NOMA 候选波形。经过在 **TR 38.812** 中长达一年多的统一链路级与系统级盲测仿真，3GPP RAN 全会得出了一个极其冷静的结论：**当基站已经配备 4~64 根接收天线（采用标准线性 MMSE-IRC 或基站私有非线性 SIC 算法）且配合 Rel-16 2-step RACH / Configured Grant 时，强制修改终端物理层引入专用 NOMA 扩频/码本带来的连接密度增益非常有限，却导致十几种专有方案互不兼容、严重增加低成本 IoT 终端基带复杂度**。因此 3GPP 决定不在 Rel-16 冻结专门的 NR NOMA 规范，而是将其留给 6G 超海量连接（或基站侧透明增强接收机）继续演进。

---

## 4. 真实失效边界与工程适用红线

1. **下行 NOMA 把复杂度背反地强加给了廉价 IoT 终端**：
    在下行功率域 NOMA 中，谁负责跑高算力、高功耗的“先解他人完整数据包 + 重编码调制 + 复数抵消”SIC 流水线？恰恰是**接收端 IoT 设备自己**！不仅平白多耗一倍译码电能，还带来了致命的**物理层隐私泄露风险**——为了让近端传感器消掉边缘电表的数据，你竟然强迫近端传感器在物理层把邻居电表的帧完整译码出来（虽有上层加密，但彻底破坏了链路层隔离）！因此**在低功耗物联网中，下行功率域 NOMA 几乎没有工程立足之地，只有“终端照常发、基站做 SIC”的上行 NOMA 才符合成本逻辑**。
2. **两用户信道增益接近（$\Gamma_1 \approx \Gamma_2$）时的退化死区**：
    再看算例公式：如果配对的两台传感器恰好处在距离基站差不多的同心圆环上（$\Gamma_1 = \Gamma_2 = 10\text{ dB}$），无论怎么调功率比例 $\alpha_1, \alpha_2$，下行功率域 NOMA 相对简单 TDMA/OFDMA 的总容量增益**恒等于 $0\%$**，反而白担了 SIC 错误传播风险！NOMA 极度挑剔用户配对，要求两用户路径损耗天然拉开 **$\ge 8 \sim 12\text{ dB}$** 的不对称落差。
3. **SIC 错误传播（Error Propagation）的多米诺骨牌雪崩**：
    若基站或接收机贪心在同一资源块上叠了 $K = 4$ 层功率信号，只要第 1 层最强用户在突发脉冲干扰下译码出错（哪怕只错几个比特，重编码出的波形 $\hat{s}_1$ 与真实 $s_1$ 反相），从 `y` 中减去 $\hat{s}_1$ 不仅没消掉干扰，反而把干扰功率**翻了最高 4 倍（幅度 $\times 2$）**，导致后面第 2、3、4 层弱用户像多米诺骨牌一样 100% 连带阵亡！工程上单资源块功率域叠加层数严禁超过 **$2\sim 3$ 层**，且必须强制以 **第 1 层通过 CRC 校验**作为执行 SIC 抵消的硬门控。

## 参考文献

[1] T. M. Cover and J. A. Thomas, *Elements of Information Theory*, 2nd ed. Hoboken, NJ, USA: Wiley, 2006, ch. 15.
[2] Y. Saito, Y. Kishiyama, A. Benjebbour, T. Nakamura, A. Li, and K. Higuchi, "Non-orthogonal multiple access (NOMA) for cellular future radio access," in *Proc. IEEE VTC Spring*, Dresden, Germany, June 2013, pp. 1–5.
[3] Z. Ding, Y. Liu, J. Choi, Q. Sun, M. Elkashlan, C.-L. I, and H. V. Poor, "Application of non-orthogonal multiple access in LTE and 5G networks," *IEEE Communications Magazine*, vol. 55, no. 2, pp. 185–191, Feb. 2017.
[4] L. Dai, B. Wang, Z. Ding, Z. Wang, S. Chen, and L. Hanzo, "A survey of non-orthogonal multiple access for 5G," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 3, pp. 2294–2323, 3rd Quart. 2018.
[5] 3GPP, *Study on Downlink Multiuser Superposition Transmission (MUST) for LTE*, Technical Report TR 36.859, V13.0.0, Dec. 2015.
[6] 3GPP, *Study on Non-Orthogonal Multiple Access (NOMA) for NR*, Technical Report TR 38.812, V16.0.0, Dec. 2018.
