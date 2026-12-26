---
schema_version: '1.0'
id: non-orthogonal-multiple-access-noma
title: 非正交多址NOMA在大规模IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - noma-iot-access
  - grant-free-access-massive-iot
tags:
  - NOMA
  - 上行
  - 码域
  - 过载
  - SIC
  - LPWAN
  - mMTC
---
# 非正交多址NOMA在大规模IoT中的应用

在 [NOMA 非正交多址接入技术：让更多设备"同时说话"](noma-iot-access.md) 中我们算清了一个关键工程教训：下行功率域 NOMA 会把串行干扰消除（SIC）的高昂算力压到廉价传感器头上，得不偿失。但在占物联网流量 $85\%$ 以上的**海量机器类上行链路（Massive IoT Uplink）**中，牌面彻底反转——成千上万台传感器只管用极简硬件往上发包，而**接收端是有市电、有 FPGA/GPU 算力的基站或网关**！

当小区内只有 $K$ 个正交时频资源单元，却有 $J > K$ 台传感器在同一毫秒突发告警时，正交多址只能丢弃或无尽排队；而大规模上行 NOMA 追求的是可控的**系统过载率（Overloading Factor $\eta_{\text{ov}} = \frac{J}{K} > 100\%$）**：要么利用远近传感器天然的到达功率落差做基站侧功率域 SIC，要么引入**稀疏码本（SCMA）/ 多用户共享复扩频（MUSA）** 在码域实现 $150\%\sim 300\%$ 过载检测，甚至在现网 LoRaWAN 网关上直接用软件无线电分离同频同 SF 碰撞啁啾帧。

---

## 1. 上行多址信道（MAC）五边形容量域与“等功率死锁”陷阱

### 1.1 上行功率域 SIC 为什么与下行完全相反？

设两台单天线传感器 UE1（近端强信号，到达基站接收功率 $P_{r,1} = P_1 \lvert h_1 \rvert^2$）与 UE2（远端弱信号，到达基站接收功率 $P_{r,2} = P_2 \lvert h_2 \rvert^2$，满足 $P_{r,1} > P_{r,2}$）在同一上行资源块同时向基站发送信号：

$$y_{\text{BS}} = h_1 \sqrt{P_1} s_1 + h_2 \sqrt{P_2} s_2 + w_{\text{BS}}$$

注意它与下行 NOMA 的根本区别：在传统 CDMA 上行中，“近端信号太强淹没远端信号”是必须靠严苛闭环功控消灭的**远近效应（Near-Far Problem）**；而在上行功率域 NOMA 中，基站**热烈欢迎自然的远近功率差**！
1. 基站**第 1 步先解码近端强用户 UE1**（把远端微弱的 $P_{r,2}$ 当背景噪声），其信干噪比为 $\text{SINR}_1 = \frac{P_{r,1}}{P_{r,2} + N_0}$；
2. 若 UE1 通过 CRC 校验，基站重构 $h_1 \sqrt{P_1} s_1$ 并从 $y_{\text{BS}}$ 中减掉，**第 2 步让远端弱用户 UE2 独享无互扰的干净底噪**，获得 $\text{SNR}_2 = \frac{P_{r,2}}{N_0}$！

两条可达速率约束连同和速率上限，构成了信息论著名的**上行高斯多址信道（MAC）五边形容量域**：

$$R_1 \le \log_2\!\left(1 + \frac{P_{r,1}}{N_0}\right), \quad R_2 \le \log_2\!\left(1 + \frac{P_{r,2}}{N_0}\right), \quad R_1 + R_2 \le \log_2\!\left(1 + \frac{P_{r,1} + P_{r,2}}{N_0}\right)$$

上述按“强 $\to$ 弱”顺序的 SIC 恰好踩在五边形右上角的斜边极值顶点 $(R_1, R_2) = \left(\log_2\!\left(1 + \frac{P_{r,1}}{P_{r,2}+N_0}\right),\, \log_2\!\left(1 + \frac{P_{r,2}}{N_0}\right)\right)$，两者相加恰好恒等于理论最高和容量 $\log_2\!\left(1 + \frac{P_{r,1}+P_{r,2}}{N_0}\right)$，同时终端连对方是谁都无需知道！

### 1.2 固定码率免调度上行的“等功率碰撞死胡同”

既然信息论和容量任何功率下都能达到，为什么现场免调度上行纯靠功率域 SIC 还是经常撞死？**因为真实传感器不是按连续可调香农码率发包的，而是用固定调制编码阶数（固定目标速率 $R_{\text{target}}$，对应最小解调信干噪比门限 $\gamma_{\text{th}} = 2^{R_{\text{target}}} - 1$）盲发的**！

设每个传感器的固定帧格式要求解调门限 $\gamma_{\text{th}} = +3\text{ dB}$（线性值 $\gamma_{\text{th}} = \mathbf{2.0}$，例如 QPSK $R_c \approx 0.79$）。现在两台处在相同距离环上的传感器同时突发，到达基站信噪比**都很强且相等**：$\frac{P_{r,1}}{N_0} = \frac{P_{r,2}}{N_0} = 20\text{ dB}$（线性值 $\mathbf{100}$）！
基站试图跑第 1 步 SIC 先解其中任意一台：

$$\text{SINR}_{\text{step 1}} = \frac{100}{100 + 1} = \mathbf{0.990\ (-0.04\text{ dB})} < \gamma_{\text{th}} = 2.0\ (+3.0\text{ dB})!$$

**两台信号明明都比底噪强 $100$ 倍，但因为功率太接近，第 1 步 SIC 的信干噪比永远卡在 $0\text{ dB}$ 以下，连第一层洋葱皮都剥不开，两包双双暴毙**！要想在固定门限 $\gamma_{\text{th}}$ 下成功剥开 $L$ 层同时到达的上行包，第 $l$ 强用户的到达功率必须呈**指数级几何阶梯暴涨**：

$$P_{r,l} \ge \gamma_{\text{th}} \left(\sum_{j=l+1}^{L} P_{r,j} + N_0\right) \implies P_{r,1} \ge \gamma_{\text{th}}(1 + \gamma_{\text{th}})^{L-1} N_0$$

哪怕对于 $\gamma_{\text{th}} = 2$（$+3\text{ dB}$），叠 $L = 4$ 层就需要最强用户到达信噪比高于 $2 \times 3^3 = 54$（$+17.3\text{ dB}$）且四台用户恰好精准卡在 $+3, +7.8, +12.6, +17.3\text{ dB}$ 四个台阶上——随机盲发哪有这么巧？这直接催生了不挑功率差的**码域 NOMA**！

---

## 2. 码域过载机制：SCMA 稀疏因子图与 MPA 译码复杂度手算

为了打破“等功率死锁”，**码域 NOMA（Code-Domain NOMA）** 为每个接入用户分配一套非正交但具备低互相关或稀疏结构的复数多维码本，代表方案为 **SCMA（稀疏码多址，Sparse Code Multiple Access）** 与 **MUSA（多用户共享接入）**。

### 2.1 SCMA $150\%$ 过载因子图矩阵拆解

经典 SCMA 基础块将 **$J = 6$ 台物联网终端**同时叠加在 **$K = 4$ 个正交 OFDM 子载波**上，实现 **$\eta_{\text{ov}} = \frac{J}{K} = \frac{6}{4} = 150\%$ 过载**。每台终端每次输入 $\log_2 M$ 个比特（如 $M = 4$ 阶码本，每次传 $2\text{ bit}$），不再像 QAM + CDMA 那样先映射星座再铺满全部 $4$ 个子载波，而是直接查表映射为一个长度为 $4$、但**仅有 $N_{\text{nz}} = 2$ 个非零复数元素**的稀疏码字矢量 $\mathbf{c}_j \in \mathbb{C}^{4\times 1}$。

6 台用户在 4 个子载波上的资源占用关系完全由一个 $4 \times 6$ 二元指示矩阵 $\mathbf{F}$（对应二分因子图 Factor Graph）唯一刻画：

$$\mathbf{F}_{4\times 6} = \begin{bmatrix} 1 & 1 & 1 & 0 & 0 & 0 \\ 1 & 0 & 0 & 1 & 1 & 0 \\ 0 & 1 & 0 & 1 & 0 & 1 \\ 0 & 0 & 1 & 0 & 1 & 1 \end{bmatrix} \begin{array}{l} \leftarrow \text{子载波 1 仅叠加用户 } \{1,2,3\}\ (d_f = 3) \\ \leftarrow \text{子载波 2 仅叠加用户 } \{1,4,5\}\ (d_f = 3) \\ \leftarrow \text{子载波 3 仅叠加用户 } \{2,4,6\}\ (d_f = 3) \\ \leftarrow \text{子载波 4 仅叠加用户 } \{3,5,6\}\ (d_f = 3) \end{array}$$

```text
资源节点 (K=4 子载波):   [RE1]         [RE2]         [RE3]         [RE4]
                         / | \         /   \ \       /   \ \       / | \
        (稀疏边 d_f=3, 彻底避开 6 用户全挤在同一子载波的指数爆炸!)
                       /   |   \     /      \  \   /      \  \   /   |   \
用户节点 (J=6 终端): (UE1) (UE2) (UE3)     (UE4)         (UE5)         (UE6)
```

### 2.2 消息传递算法（MPA）基站算力手算对账

为什么“稀疏”这两个字救了基站 DSP 的命？我们来手算最优联合多用户检测的搜索空间差距（设码本大小 $M = 4$，过载用户数 $J = 6$，资源数 $K = 4$）：
- **若采用稠密非正交扩频（每个子载波上 $6$ 个用户全混在一起，$d_f = J = 6$）**：
  做最大后验联合检测（ML/MAP）需要在每个资源上穷举所有 $6$ 个用户的码字组合，单次计算状态数为 $M^J = 4^6 = \mathbf{4096\text{ 种组合}}$；若扩展到 $J = 12, K = 8$（同为 $150\%$ 过载），状态数直接爆炸到 $4^{12} = \mathbf{1.67\times 10^7}$（千万级，实时基带直接卡死）！
- **采用 SCMA 稀疏结构（每个子载波严格只碰 $d_f = 3$ 个用户）+ 因子图消息传递算法（MPA，$N_{\text{iter}} = 4$ 次迭代）**：
  在每个资源节点（RE）更新校验消息时，只需局部遍历与之相连的 $d_f = 3$ 个用户的码字组合，单节点每次迭代仅计算 $M^{d_f} = 4^3 = \mathbf{64\text{ 个欧氏距离项}}$！$4$ 个子载波跑 $4$ 轮迭代的总状态评估次数仅为 $N_{\text{iter}} \cdot K \cdot M^{d_f} = 4 \times 4 \times 64 = \mathbf{1024\text{ 次}}$（在 Log-MPA 对数域近似与门限剪枝后还能再降 $60\%$）；即便系统扩展到 $J = 12, K = 8$（保持稀疏行重 $d_f = 3$），复杂度仅随 $K$ **线性增长**至 $4 \times 8 \times 64 = 2048$ 次，相比稠密检测的 $1.67\times 10^7$ 次**削减了 $8192$ 倍算力**，且即使 6 台终端以完全相等的功率到达基站也能借助多维星座旋转相位轻松分开！

---

## 3. 免授权 LPWAN 中的“实用类 NOMA”：LoRa 同 SF 碰撞网关侧并发解码

蜂窝网改物理层标准步履维艰，但在现网已经铺开的数亿台 **LoRaWAN** 终端上，学术界与工业界找到了最优雅的 NOMA 落地切口：**终端芯片一行不改，仅升级网关 SDR 基带算法，把同频同 SF 撞在一起的废帧救活**！

1. **传统 Semtech SX1302 网关的处理瓶颈（仅具备捕获效应）**：
   当两台同为 SF10 的水表在同一 $125\text{ kHz}$ 信道重叠到达时，标准网关去斜（Dechirp）做 FFT 会看到两根谱峰。如果强包比弱包高出 $\ge 6\text{ dB}$，网关靠捕获效应只锁定强包、直接丢弃弱包；如果两包功率差在 $\pm 3\text{ dB}$ 以内，两个符号边界交替干扰，**两包全毁**。
2. **异步微时间偏置与微频偏辅助多包分离（FTrack / Choir / CurvingLoRa 机理）**：
   两台异步 ALOHA 水表几乎不可能在同一微秒对齐起发——它们之间天然存在亚符号时间错位 $\Delta\tau \in (0, T_s)$ 以及各自晶振带来的几十至几百 Hz 本振频偏差 $\Delta f_{\text{CFO}}$！
   - **时频滑窗消去（网关侧 SIC）**：升级版软件无线电网关利用前导码（8 个无调制基准 Up-chirp）精确标定出数据包 A 与数据包 B 各自的到达起点 $t_A, t_B$、复幅度与晶振微频偏；先对齐 $t_A$ 窗口解出先到达（或更强）的包 A 符号序列，在数字基带合成包 A 的纯净连续相位啁啾波形并从原始 IQ 采样流中**精确相减剥离**，再去对齐 $t_B$ 窗口做 FFT，即可把原本必死的弱包 B（甚至 $3\sim 4$ 个并发碰撞包）完好无损地解调出来，将密集单网关纯 ALOHA 极限吞吐从 $18.4\%$ 直接推高 **$2.5 \sim 4$ 倍**！

---

## 4. 真实失效边界与大规模部署红线

1. **“联合信道估计 + 活跃检测”吃掉高过载收益**：
   在纸面仿真里假设基站提前完美知道 $J = 6$ 台并发终端的复信道 $h_1 \dots h_6$，过载 $200\%\sim 300\%$ 很轻松。但在真实的免调度突发上行中，传感器睡醒就发，基站既不知道谁醒了，也不知道它的信道相位！当 $6$ 台设备的导频也非正交叠在一起时，弱信号用户的信道估计误差急剧膨胀，导致 MPA 或 SIC 在重构波形相减时引入严重残差——实测在单天线基站、$20\text{ B}$ 短包下，兼顾信道估计开销的有效过载率上限通常被压制在 **$150\% \sim 200\%$** 以内（配合基站多天线空间分离才能推向 $300\%$ 以上）。
2. **MPA / 迭代多用户检测的尾延迟与基站功耗预算**：
   普通 OFDMA 基站解调一个 PRB 只需一次 FFT 加单抽头均衡（微秒级）；而码域 SCMA 跑多轮软信息“解调器 $\leftrightarrow$ Turbo/LDPC 译码器”涡轮迭代（Turbo-MPA）时，基带延迟翻数倍、BBU 芯片功耗显著上升。因此对 $1\text{ ms}$ 级工业 URLLC 硬实时闭环控制，应优先使用确定性正交预留资源（Configured Grant OMA），将过载 NOMA 限定在容忍几十毫秒处理时延的海量传感遥测（mMTC）切片中。
3. **跨层确认风暴反噬上行容量**：
   即便网关靠高级多包 SIC 算法在同一秒内成功同时解出了 $4$ 台 LoRa 水表撞在一起的 Confirmed Uplink 帧，别忘了网关只有 **$1$ 副半双工发射机**且受 EU868 法规下行占空比（$1\%$ 或 $10\%$）锁死——它根本没法在同一时刻给这 $4$ 台不同频/不同时间偏移的水表分别回发下行 ACK！没收到 ACK 的水表以为发丢了又会重发，把上行 NOMA 赢来的容量全数吐回。**工程铁律**：上行多包分离/过载接入必须搭配**无确认帧 + 应用层周期聚合位图确认（Bitmap ACK）**，严禁一包一确认。

## 参考文献

[1] H. Nikopour and H. Baligh, "Sparse code multiple access," in *Proc. IEEE PIMRC*, London, U.K., Sept. 2013, pp. 332–336.
[2] Z. Yuan, G. Yu, W. Li, Y. Yuan, X. Wang, and J. Xu, "Multi-user shared access for Internet of Things," in *Proc. IEEE VTC Spring*, Nanjing, China, May 2016, pp. 1–5.
[3] M. Shirvanimoghaddam, M. Dohler, and S. J. Johnson, "Massive non-orthogonal multiple access for cellular IoT: Potentials and limitations," *IEEE Communications Magazine*, vol. 55, no. 9, pp. 55–61, Sept. 2017.
[4] D. Tse and P. Viswanath, *Fundamentals of Wireless Communication*. Cambridge, U.K.: Cambridge Univ. Press, 2005, ch. 6.
[5] R. Eletreby, D. Zhang, S. Kumar, and O. Tickoo, "Empowering low-power wide area networks in urban settings," in *Proc. ACM SIGCOMM*, Los Angeles, CA, USA, Aug. 2017, pp. 309–321 (Choir).
[6] X. Xia, Y. Zheng, and T. Gu, "FTrack: Parallel decoding for LoRa transmissions," in *Proc. ACM SenSys*, New York, NY, USA, Nov. 2019, pp. 192–204.
[7] 3GPP, *Study on Non-Orthogonal Multiple Access (NOMA) for NR*, Technical Report TR 38.812, V16.0.0, Dec. 2018.
