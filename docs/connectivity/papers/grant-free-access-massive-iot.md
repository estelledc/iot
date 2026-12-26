---
schema_version: '1.0'
id: grant-free-access-massive-iot
title: 免授权接入在大规模IoT连接中的方案
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - 5g-mmtc-massive-iot-connection
  - iot-massive-access-random-access
tags:
  - 免授权接入
  - Grant-free
  - NOMA
  - 压缩感知
  - Configured Grant
  - mMTC
  - 活跃检测
---
# 免授权接入在大规模IoT连接中的方案

蜂窝移动通信（4G LTE / 5G NR）原本是为智能手机下载几个 GB 视频设计的，它默认采用严密的**“先打报告申请、等基站批条子排班、再按指定格子发数据”授权接入（Grant-based Access）**：一台处于休眠态（RRC_INACTIVE / RRC_IDLE）的传感器醒来只想上报 **`20 Bytes`** 的管道压力读数，却必须先跑完四步随机接入（4-step RACH：`Msg1` 前导码 $\to$ `Msg2` 随机接入响应 RAR $\to$ `Msg3` 连接恢复与缓存状态报告 BSR $\to$ `Msg4` 竞争解决）再等下行 DCI 上行调度许可（UL Grant），最后才能把那 `20 Bytes` 发出去。

这种“为运一颗螺丝钉先批五道公文”的机制在大规模物联网（mMTC，每平方公里百万连接）下引发双重崩溃：**控制面信令字节开销高达有效载荷的 $5 \sim 10$ 倍**，且终端在多轮往返等待下行控制信道（PDCCH）期间持续开着接收机烧掉大量电池电量。**免授权接入（Grant-Free Access，又称免调度接入）** 彻底砍掉“请求—授权”往返：设备醒来直接在预配置资源池上一把发出**“身份导频 + 信道估计 + 加密业务载荷”**，把“谁醒了、信道什么样、发了什么比特”三个问题打包交给基站一次性盲解。

---

## 1. 授权四步握手 vs 免授权一步直发：时延、信令与电量硬账本

```text
【传统授权接入 (4-step RACH + UL Grant)】                【免授权一步直发 (Grant-Free / 2-step MsgA)】
  终端 UE                         基站 gNB                 终端 UE                         基站 gNB
    │─── 1. Msg1 (PRACH 前导码) ────►│                       │                               │
    │◄── 2. Msg2 (RAR: TA + 临时Grant)│ (持续开RX盲检PDCCH!)  │─── 1. [专属导频 + 数据载荷] ──►│ (一步发完即睡或仅等1次ACK)
    │─── 3. Msg3 (RRCResume + BSR) ─►│                       │                               │──► 稀疏活跃用户检测(AUD)
    │◄── 4. Msg4 + DCI UL Grant ─────│                       │                               │    + 联合信道估计 + 解码
    │─── 5. PUSCH (终于发20B数据!) ─►│                       │◄── 2. (可选) MsgB / 聚合 ACK ──│
```

我们来对一包 **`20 Bytes`（$160\text{ bits}$）** 的物联网告警短包做一次不掺水的定量对账：
- **信令开销占比（Signaling Overhead Ratio）**：
    在传统 4 步接入 + 动态调度流程中，空口先后交互了 PRACH 序列、`Msg2`（MAC RAR + PDCCH DCI，约 $15\text{ B}$）、`Msg3`（RRC Resume Request + MAC BSR + 头，约 $24\text{ B}$）、`Msg4`（竞争解决 ID + RRC Resume + DCI Grant，约 $35\text{ B}$）以及最后的 HARQ 反馈——**纯控制面与握手帧头累计超过 $90 \sim 120\text{ B}$**，有效业务载荷比 $\eta_{\text{payload}} = \frac{20}{20 + 110} \approx \mathbf{15.4\%}$（超过 $84\%$ 的空口资源在跑公文！）；
    而在免授权一步发送中，仅需一段长度为 $L_p$ 个符号的标识导频加紧凑 MAC 帧头（等效开销约 $12\sim 18\text{ B}$），有效载荷比跃升至 **$52\% \sim 62\%$**。
- **空口接入时延与终端接收机耗电**：
    传统四步握手受限于每次基站处理时间与子帧/时隙对齐，仅空口握手往返就需 **$14 \sim 25\text{ ms}$**（若首次 PRACH 撞车退避则飙至 $>50\text{ ms}$），期间终端射频接收机（蜂窝模组 RX 电流约 $45\sim 65\text{ mA}$）必须反复开启盲搜 PDCCH；免授权一步直发将上行单向传输时延直接压缩至 **$1 \sim 2\text{ ms}$**（仅受预配置资源周期等待约束），射频开启总时间缩短 **$60\% \sim 75\%$**。

---

## 2. 5G NR 已落地的两套标准化免授权机制：CG 与 2-Step RACH

在现网商用 5G NR（含 Rel-17 RedCap）模组中，3GPP 在 **TS 38.321（MAC）** 与 **TS 38.214（PHY）** 中正式冻结并规模商用的是以下两把确定性与半竞争武器：

| 标准机制 | 3GPP 规范锚点 | 核心资源分配与激活流程 | 适用流量特征与致命盲区 |
|---|---|---|---|
| **Configured Grant Type 1（配置授权类型 1）** | Rel-15 TS 38.321 §5.8.2 | 基站通过 **RRC 重配消息**一次性静态下发周期 `periodicity`、时域偏移、PRB 位置、MCS 与重复次数 `repK`（$1/2/4/8$）；终端有数据在周期槽直发，无数据静默跳过（SkipUplinkTx） | **零 L1 DCI 激活延迟**，最契合**固定周期高可靠工业遥测/PLC 心跳**；但若成千台极低占空比表计各占一套独占 CG 资源，99.9% 周期空置会造成灾难性频谱浪费（除非多用户共享同一 CG 池竞争） |
| **Configured Grant Type 2（配置授权类型 2）** | Rel-15/16 TS 38.214 §6.1.2.3 | RRC 仅配周期骨架，由物理层 **CS-RNTI 加扰的 DCI** 动态激活/释放资源（Rel-16 支持单终端同时激活多套 CG 配置对齐不同 TSN 业务流周期） | 兼顾半静态免调度低延迟与基站资源动态回收，适合产线 AGV 作业态周期状态流 |
| **2-Step RACH（两步随机接入）** | Rel-16 TS 38.321 §5.1.1a | 将 4 步压缩为 2 步：终端一步发出 **`MsgA`（PRACH 前导码 + 关联 PUSCH 时频窗内的业务数据载荷）**；基站一步回发 **`MsgB`（竞争解决 + TA + ACK）** | 专为 **RRC_INACTIVE / IDLE 态突发零星小包（Small Data Transmission, Rel-17 SDT）** 设计！更自带硬核兜底：若基站只检出了 `MsgA` 的前导码却因碰撞没解出 PUSCH 数据，可在 `MsgB` 下发 `fallbackRAR`，无缝平滑退回传统 4 步 `Msg3` 重传，绝不死锁！ |

---

## 3. 百万级连接前沿核心：压缩感知稀疏活跃用户检测（CS-AUD）与导频下界手算

当单个宏小区注册了 **$N = 10,000$ 台**智能水表/烟感，而在任意一个 $2\text{ ms}$ 免授权上行时隙内，真正同时醒来发包的活跃设备只有 **$K = 20$ 台**（活跃率 $\epsilon_a = K/N = 0.2\%$，具有极强的**块稀疏性 Sparsity**）时，一个看似无解的数学悖论出现了：

### 3.1 为什么正交导频在 $N=10^4$ 时彻底破产？

基站要想区分到底是这 $10,000$ 台设备里的哪 $20$ 台在说话，每台设备必须拥有自己独一无二的身份导频序列 $\mathbf{a}_n \in \mathbb{C}^{L_p \times 1}$（$n = 1,\dots,N$，其中 $L_p$ 为导频占用的时频符号数）。
- 如果坚持要求**所有 $N$ 台设备的导频两两严格正交**（$\mathbf{a}_i^H \mathbf{a}_j = 0$），线性代数决定了 $L_p$ 维复向量空间里最多只能找出 $L_p$ 个正交向量，因此**导频长度必须满足 $L_p \ge N = 10,000$ 个资源粒子**！而一个 $1\text{ ms} \times 180\text{ kHz}$ 的窄带资源块总共才 $168$ 个资源粒子——连放导频的零头都不够，正交导频彻底破产！

### 3.2 压缩感知非正交导频矩阵与最小导频长度 $L_p$ 手算

既然任意时刻只有 $K \ll N$ 台设备处于活跃态（记活跃指示开关 $\alpha_n \in \{0, 1\}$，$\sum_{n=1}^N \alpha_n = K$），我们可以给 $N = 10,000$ 台设备预先分配从独立高斯或伪随机序列生成的**非正交短导频列向量**，拼成宽胖感知矩阵 $\mathbf{A} = [\mathbf{a}_1, \mathbf{a}_2, \dots, \mathbf{a}_N] \in \mathbb{C}^{L_p \times N}$（其中 **$L_p \ll N$**！）。

设基站配备 $M$ 根接收天线，第 $n$ 台设备到基站的空间信道矢量为 $\mathbf{h}_n \in \mathbb{C}^{1 \times M}$。在导频阶段，基站收到的 $L_p \times M$ 观测矩阵为：

$$\mathbf{Y}_p = \sum_{n=1}^{N} \alpha_n \mathbf{a}_n \mathbf{h}_n + \mathbf{Z}_p = \mathbf{A} \mathbf{X} + \mathbf{Z}_p$$

观察未知待求矩阵 $\mathbf{X} \in \mathbb{C}^{N \times M}$（第 $n$ 行为 $\mathbf{x}_n = \alpha_n \mathbf{h}_n$）：它的 $10,000$ 行里，**有 $9,980$ 行全为零向量，仅有 $K = 20$ 行非零（联合行稀疏结构 Row-Sparse / MMV 模型）**！一旦基站从欠定线性方程 $\mathbf{Y}_p = \mathbf{A}\mathbf{X} + \mathbf{Z}_p$ 中恢复出非零行索引集合 $\hat{\mathcal{K}} = \{n : \lVert \hat{\mathbf{x}}_n \rVert_2 > \eta_{\text{th}}\}$，就**一箭双雕**地同时拿到了：
1. **活跃设备身份识别**（哪几台表在告警：索引 $n \in \hat{\mathcal{K}}$）；
2. **每台活跃设备在 $M$ 根天线上的复信道估值**（非零行向量本身 $\hat{\mathbf{h}}_n = \hat{\mathbf{x}}_n$，紧接着直接用于后续业务载荷的 MMSE 多用户空间分离）！

根据压缩感知限制等距性质（RIP）与多测量矢量（MMV）近似消息传递（**AMP，Approximate Message Passing**）状态演化定理，高概率无偏恢复 $K$ 个稀疏活跃用户所需的最小导频资源数满足：

$$L_p \ge c_0 \cdot K \ln\!\left(\frac{N}{K}\right)$$

（在单天线 $M=1$ 实测工程设计中经验系数常取 $c_0 \approx 2.0\sim 2.5$；当基站拥有 Massive MIMO $M \ge 32$ 根天线时，借助多天线协方差几何硬化，甚至存在 $L_p < K$ 的协方差恢复区域！）

**不跳步手算对比**（注册规模 $N = 10,000$，瞬时并发活跃 $K = 20$，取安全工程系数 $c_0 = 2.2$）：
- **传统正交导频开销**：$L_{p,\text{orth}} = N = \mathbf{10,000\text{ RE}}$（不可行）；
- **压缩感知非正交导频开销**：

    $$L_{p,\text{CS}} = \left\lceil 2.2 \times 20 \times \ln\!\left(\frac{10000}{20}\right) \right\rceil = \lceil 44 \times \ln(500) \rceil = \lceil 44 \times 6.2146 \rceil = \mathbf{274\text{ RE}}$$

    从 $10,000$ 个资源粒子暴降至 **$274$ 个资源粒子**（仅约 $2$ 个 PRB 的单个时隙局部开销，**压缩了 $36.5$ 倍**！）。在基站侧采用 AMP 迭代算法（每轮仅涉及矩阵乘法 $\mathbf{A}\hat{\mathbf{X}}$ 与 $\mathbf{A}^H \mathbf{R}$，复杂度仅 $\mathcal{O}(L_p N M)$），毫秒内即可扫清 $10,000$ 个候选身份！

---

## 4. 真实失效边界与现网落地四大雷区

1. **事件驱动告警粉碎“稀疏性假设（$K \ll N$ 崩塌）”**：
    压缩感知免授权与 2-step RACH 的一切数学根基都是“注册一万台、同一毫秒只有二十台说话（$K/N \ll 1\%$）”。但地震波抵达、变电站跳闸、大楼火警烟雾扩散时，同一厂区的 $2000$ 台传感器被**同一个物理事件在同一秒钟触发唤醒**（$K$ 瞬间从 $20$ 飙升到 $2000$，超过导频观测维数 $L_p = 274$ 七倍以上）！此时感知矩阵彻底欠定相变崩溃（Phase Transition Failure），AMP 算法输出满屏随机乱码，全网漏检率飙至 $100\%$。**工程保命兜底**：任何免授权系统必须内置过载检测器（监测残差能量 $\lVert \mathbf{R} \rVert_F^2$ 异常突增），一旦判定稀疏度击穿阈值，立即广播接入等级禁止（ACB / UAC Barring）并将高优先级告警强制切回受控授权调度信道！
2. **漏检（Missed Detection）与虚警（False Alarm）的门限跷跷板**：
    在判别行范数 $\lVert \hat{\mathbf{x}}_n \rVert_2 \gtrless \eta_{\text{th}}$ 时：若门限 $\eta_{\text{th}}$ 设得过高，地下室微弱信号的传感器直接被判为“未发包”静默丢弃（漏检）；若门限设得过低，几十台根本没开机的休眠设备被热噪声误判为“活跃”（虚警），不仅白白吃光基站后续 LDPC 译码器算力，更会在联合 MMSE 矩阵求逆中引入虚假干扰列，把真正在发包的用户信干噪比拖垮。
3. **无 Timing Advance（TA）预校准引发的跨符号干扰（ISI）**：
    传统 4 步 RACH 在 `Msg2` 中就测量并下发了定时提前量（TA），确保远近不同距离的终端发 `Msg3` 数据时精确对齐基站的 OFDM 循环前缀（CP）窗；而在一步免授权直发中，久睡刚醒的移动终端没有最新 TA，距基站 $5\text{ km}$ 的传感器信号比脚下传感器晚到 $\frac{2\times 5000}{3\times 10^8} = \mathbf{33.3\,\mu\text{s}}$——早已捅穿了 5G NR $15\text{ kHz}$ 常规 CP（仅 $4.69\,\mu\text{s}$）甚至 $30\text{ kHz}$ CP（$2.34\,\mu\text{s}$），破坏子载波正交性！因此 3GPP 2-Step RACH 的 `MsgA` PUSCH 严格限制适用于**小区半径较小、或静止传感器沿用上次缓存的有效 TA 定时器（`timeAlignmentTimer` 未超时）** 的场景。
4. **免协调 LPWAN（LoRaWAN/Sigfox）与蜂窝免授权的可靠性边界不可混为一谈**：
    虽然 LoRaWAN Class A 也是“醒来就发”的广义免授权，但它既没有专属压缩感知导频矩阵也没有闭环功率控制与 `MsgB` 无缝回退机制；当业务要求 $>99.99\%$ 确定性送达且时延 $<10\text{ ms}$ 时，必须选用蜂窝 **Configured Grant + 周期预留 PRB**，绝不可使用竞争式免授权盲发。

## 参考文献

[1] L. Liu, E. G. Larsson, W. Yu, P. Popovski, C. Stefanovic, and E. de Carvalho, "Sparse signal processing for grant-free massive connectivity: A future paradigm for random access protocols in the Internet of Things," *IEEE Signal Processing Magazine*, vol. 35, no. 5, pp. 88–99, Sept. 2018.
[2] Z. Chen, F. Sohrabi, and W. Yu, "Sparse activity detection for massive connectivity," *IEEE Transactions on Signal Processing*, vol. 66, no. 7, pp. 1890–1904, Apr. 2018.
[3] M. B. Shahab, R. Abbas, M. Shirvanimoghaddam, and S. J. Johnson, "Grant-free non-orthogonal multiple access for IoT: A survey," *IEEE Communications Surveys & Tutorials*, vol. 22, no. 3, pp. 1805–1838, 3rd Quart. 2020.
[4] K. Senel and E. G. Larsson, "Grant-free massive MTC-enabled massive MIMO: A compressive sensing approach," *IEEE Transactions on Communications*, vol. 66, no. 12, pp. 6164–6175, Dec. 2018.
[5] J. Kim, G. Lee, S. Kim, T. Taleb, S. Choi, and S. Bahk, "Two-step random access for 5G system: Latest trends and challenges," *IEEE Network*, vol. 35, no. 1, pp. 273–279, Jan./Feb. 2021.
[6] 3GPP, *NR; Medium Access Control (MAC) protocol specification*, Technical Specification TS 38.321, V17.4.0, 2023.
[7] 3GPP, *NR; Physical layer procedures for data*, Technical Specification TS 38.214, V17.5.0, 2023.
