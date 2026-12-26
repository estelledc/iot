---
schema_version: '1.0'
id: wsn-routing-drl
title: AI 驱动的无线传感网路由优化
layer: 3
content_type: survey
difficulty: advanced
reading_time: 26
prerequisites:
  - ipv6-6lowpan-rpl
tags:
  - WSN
  - 深度强化学习
  - DQN
  - PPO
  - 图神经网络
  - 路由优化
  - 网络寿命
---
# AI 驱动的无线传感网路由优化

## 1. 工程痛点：汇聚热区“能量空洞”与静态路由度量失灵

在森林防火、输油管线与地下管廊监测等电池供电的**无线传感器网络（Wireless Sensor Network, WSN，典型物理层为 IEEE 802.15.4，单帧最大 127 B，节点搭载 64 MHz Cortex-M4 与数百 mAh 锂亚电池）**中，成百上千个节点按周期或事件向唯一汇聚网关（Sink）多跳回传数据。这种“多对一（Many-to-One）”流量形态会制造两个经典路由协议难以兼顾的物理瓶颈：

1. **一跳内圈能量空洞（Energy Hole / Hotspot）**：距离 Sink 一跳之内的内圈节点不仅要发送自身采集包，还必须替外圈所有子树节点接收并转发全部上行流量。一旦内圈关键父节点率先耗尽电量（首个节点死亡，First Node Death, FND），即便外圈 90% 的节点还剩 80% 以上的电池容量，整张传感网也会与 Sink 彻底断连。
2. **单一静态度量（如 RPL ETX）加速主干早衰**：工业标准 **IETF RPL（RFC 6550）** 配合最小滞后目标函数 **MRHOF（RFC 6719）** 默认按**最小期望传输次数（Expected Transmission Count, ETX）**挑选父节点。这种贪心策略会把整片扇区的流量长期死锁在信道质量最好的一条黄金主干上，拒绝向次优但电量充沛的邻近路径分流；而早期的分簇轮换协议（如 LEACH 随机选簇头）又常假设任意簇头都能一跳大功率直达基站，跨越远距离时触发 $d^4$ 多径功放损耗，反而急剧烧干电池。

**深度强化学习（DRL）** 与 **图神经网络（GNN）** 路由的核心诉求，是在**链路重传损耗（ETX）**、**单跳距离功放损耗**、**队列拥塞**与**下游节点剩余寿命保护**四个相互冲突的变量之间学习动态权衡策略。

---

## 2. 一阶无线电传输能耗模型与重传代价

任何 WSN 路由论文与算法的寿命结论都严格绑定底层射频能耗方程。文献最广泛采用的是 Heinzelman **一阶无线电模型（First-Order Radio Energy Model）**：节点发送 $l$ 比特数据跨越欧氏距离 $d$（单位：m）消耗的发射能量 $E_{\text{Tx}}(l, d)$ 与接收 $l$ 比特消耗的接收能量 $E_{\text{Rx}}(l)$ 分别为：

$$E_{\text{Tx}}(l, d) = \begin{cases} l \cdot E_{\text{elec}} + l \cdot \varepsilon_{\text{fs}} \cdot d^2, & d < d_0 \\ l \cdot E_{\text{elec}} + l \cdot \varepsilon_{\text{mp}} \cdot d^4, & d \ge d_0 \end{cases}$$

$$E_{\text{Rx}}(l) = l \cdot E_{\text{elec}}$$

各项物理含义与经典基准参数如下：
- $E_{\text{elec}} = 50\,\text{nJ/bit}$：收发基带数字处理、调制解调与本振混频器每比特固定电路损耗；
- $\varepsilon_{\text{fs}} = 10\,\text{pJ/(bit}\cdot\text{m}^2)$：视距自由空间传播（$d^2$ 衰减）下的射频功放能耗系数；
- $\varepsilon_{\text{mp}} = 0.0013\,\text{pJ/(bit}\cdot\text{m}^4)$：远距地面多径反射干涉（$d^4$ 衰减）下的射频功放能耗系数；
- $d_0$：自由空间与多径衰减的临界分界距离，令两式在 $d = d_0$ 处连续相等解得：

    $$d_0 = \sqrt{\frac{\varepsilon_{\text{fs}}}{\varepsilon_{\text{mp}}}} = \sqrt{\frac{10}{0.0013}} \approx 87.7\,\text{m}$$

在真实有损无线信道上，节点 $i$ 向下一跳 $j$ 发包还受链路投递率约束。设前向帧成功率为 $p_{ij}$，反向链路层 ACK（设长 $l_{\text{ack}}$ 比特）成功率为 $p_{ji}$，则单跳期望传输次数为 $\text{ETX}_{ij} = \dfrac{1}{p_{ij} p_{ji}}$。成功将一帧 $l$ 比特数据包从 $i$ 推到 $j$，**发送节点 $i$ 付出的期望能耗**为：

$$\bar{E}_{i \to j}(l) = \text{ETX}_{ij} \cdot \left[ E_{\text{Tx}}(l, d_{ij}) + p_{ij} \cdot E_{\text{Rx}}(l_{\text{ack}}) \right]$$

（而下一跳节点 $j$ 还需额外承担接收该包及继续向后转发的能耗，因此“把包交给谁”直接决定了下游谁在掉电。）

---

## 3. 路由 MDP 形式化与能量-ETX 折中手算算例

### 3.1 局部可观测 MDP 四元组定义

在受限 WSN 中，不可能每发一包都收集全网拓扑。工程上将每个节点 $i$ 的选路建模为基于邻居信标（如 RPL DIO 报文捎带）的局部马尔可夫决策过程：

```text
[ 邻居 Beacon / RPL DIO 捎带信息 ] ---> 构造局部状态向量 s_i(t):
  - 自身归一化剩余电量 e_i = E_i_res / E_max
  - 各候选无环邻居 j in N_i^+ 的四元组: (e_j, ETX_ij, h_j / H_max, q_j / Q_max)
           |
           v
[ 轻量策略/价值网络 pi_theta(a|s) 或 Q_theta(s, a) + 无环动作掩码 (仅保留 Rank(j) < Rank(i)) ]
           |
           v
  输出动作 a_i(t) = 选定下一跳节点 j* (可选联合离散发射功率档位 P_tx)
           |
           v
[ MAC 层单播发包并统计实际重传次数与下一周期邻居电量反馈，在仿真训练期结算奖励 r_i(t) ]
```

- **状态 $s_i(t)$**：包含自身归一化剩余电量 $e_i \in (0,1]$，以及无环候选下一跳集合 $\mathcal{N}_i^+$（满足 RPL Rank 单调递减 $\text{Rank}(j) < \text{Rank}(i)$，从机制上禁止路由环路）中每个邻居 $j$ 的剩余电量比 $e_j$、实测 $\text{ETX}_{ij}$、归一化跳数 $h_j / H_{\max}$ 与接收队列占用率 $q_j / Q_{\max}$。
- **动作 $a_i(t) \in \mathcal{N}_i^+$**：选择下一跳节点 $j$（离散动作常用 Dueling DQN；若联合优化连续发射功率或休眠占空比则采用 PPO）。
- **奖励函数 $r_i(t)$**：必须同时覆盖向 Sink 推进、当前跳传输能耗、**保护濒死下游节点**与规避拥塞队列四项物理目标：

    $$r_i(t) = R_{\text{prog}} \frac{h_i - h_j}{H_{\max}} - \alpha \frac{\bar{E}_{i \to j}(l)}{E_{\text{ref}}} - \beta \frac{1}{e_j(t)} - \eta \frac{q_j(t)}{Q_{\max}}$$

    其中第三项 $-\beta / e_j(t)$ 是延长 FND（首节点死亡时间）的核心屏障项：当某主干邻居电量充沛（$e_j \approx 1$）时该项惩罚极小，算法优先选低 ETX 省电路由；一旦该邻居电量跌向 $20\%$ 以下（$e_j \to 0$），$1/e_j$ 急剧增大，迫使上游节点自动把流量切向高电量旁路。

### 3.2 完整数值手算算例：单跳直传 vs RPL MRHOF vs DRL 能量均衡

**拓扑与参数设定**：传感节点 $S$ 距汇聚网关 Sink 直线距离 $d_{S,\text{Sink}} = 120\,\text{m}$（$h_S = 2, H_{\max} = 2$），待发一帧 IEEE 802.15.4 满载数据包 $l = 1000\,\text{bit}$（125 B），链路层 ACK 长 $l_{\text{ack}} = 88\,\text{bit}$（11 B）。$S$ 的通信半径内有两个一跳可达 Sink（$h_A = h_B = 1$）的候选父节点 $A$ 和 $B$：
- **候选父节点 $A$（近距优质信道，但已濒临耗尽）**：$d_{SA} = 60\,\text{m} < d_0$，前向/反向成功率高，实测 $\text{ETX}_{SA} = 1.05$（为简化手算令 $p_{SA} \approx 1$），队列占用 $q_A/Q_{\max} = 0.10$，剩余电量仅剩 **$e_A = 0.20$（20%）**；
- **候选父节点 $B$（稍远且有轻微遮挡，但电池充沛）**：$d_{SB} = 75\,\text{m} < d_0$，实测 $\text{ETX}_{SB} = 1.25$（令 $p_{SB} \approx 0.9$），队列占用 $q_B/Q_{\max} = 0.10$，剩余电量 **$e_B = 0.85$（85%）**。

**第一步：核算三种走法的物理能耗**
1. **若模仿 LEACH 簇头直接一跳远传 Sink（$d = 120\,\text{m} \ge 87.7\,\text{m}$，落入 $d^4$ 多径衰减区）**：

    $$E_{\text{Tx}}(1000, 120) = 1000 \times 50\,\text{nJ} + 1000 \times 0.0013\,\text{pJ} \times 120^4 = 50\,\mu\text{J} + 269.57\,\mu\text{J} = 319.57\,\mu\text{J}$$

    单次发射即烧掉 $319.57\,\mu\text{J}$。
2. **走父节点 $A$（$d_{SA} = 60\,\text{m} < 87.7\,\text{m}$，自由空间 $d^2$ 区）**：
    - 单次数据帧发射：$E_{\text{Tx}}(1000, 60) = 1000 \times 50\,\text{nJ} + 1000 \times 10\,\text{pJ} \times 60^2 = 50 + 36 = 86.00\,\mu\text{J}$；
    - ACK 接收：$E_{\text{Rx}}(88) = 88 \times 50\,\text{nJ} = 4.40\,\mu\text{J}$；
    - 计入 $\text{ETX}_{SA} = 1.05$ 后的期望发射端能耗：$\bar{E}_{S \to A} = 1.05 \times (86.00 + 1.0 \times 4.40) = 94.92\,\mu\text{J}$。
3. **走父节点 $B$（$d_{SB} = 75\,\text{m} < 87.7\,\text{m}$，自由空间 $d^2$ 区）**：
    - 单次数据帧发射：$E_{\text{Tx}}(1000, 75) = 50 + 1000 \times 10\,\text{pJ} \times 75^2 = 50 + 56.25 = 106.25\,\mu\text{J}$；
    - 计入 $\text{ETX}_{SB} = 1.25, p_{SB} = 0.9$ 后的期望发射端能耗：$\bar{E}_{S \to B} = 1.25 \times (106.25 + 0.9 \times 4.40) = 137.76\,\mu\text{J}$。

**第二步：对比 RPL MRHOF 与 DRL 奖励决策**
取奖励超参 $R_{\text{prog}} = 1.0$，$E_{\text{ref}} = 100\,\mu\text{J}$，$\alpha = 0.40$，$\beta = 0.25$，$\eta = 0.20$（两候选节点均向 Sink 推进 1 跳，$R_{\text{prog}}\frac{2-1}{2} = +0.500$）：
- **网络初期（$e_A = e_B = 1.00$ 满电时）**：
    - $r(S, A) = 0.500 - 0.40 \times 0.9492 - 0.25 \times 1.0 - 0.20 \times 0.10 = -0.150$
    - $r(S, B) = 0.500 - 0.40 \times 1.3776 - 0.25 \times 1.0 - 0.20 \times 0.10 = -0.321$
    此时 $r(S, A) > r(S, B)$，DRL 与 RPL MRHOF 一致优先选低能耗、低 ETX 的节点 $A$。
- **运行中后期（$A$ 降至 $e_A = 0.20$，$B$ 仍有 $e_B = 0.85$）**：
    - **传统 RPL MRHOF**：完全无视剩余电量，因 $\text{ETX}_{SA} = 1.05 < 1.25$ 继续把流量全压在 $A$ 上，直至 $A$ 耗尽关机；
    - **DRL 策略评估**：

        $$r(S, A) = 0.500 - 0.40 \times 0.9492 - 0.25 \times \frac{1}{0.20} - 0.020 = 0.500 - 0.380 - 1.250 - 0.020 = -1.150$$

        $$r(S, B) = 0.500 - 0.40 \times 1.3776 - 0.25 \times \frac{1}{0.85} - 0.020 = 0.500 - 0.551 - 0.294 - 0.020 = -0.365$$

    由于 $-0.365 > -1.150$（且远优于直传 Sink），策略自动切换至父节点 $B$：上游节点 $S$ 每包多付 $137.76 - 94.92 = 42.84\,\mu\text{J}$ 的边际发射代价，却保住了内圈瓶颈节点 $A$ 免于早死断网。

---

## 4. 算法演进：经典分簇、CTDE 多智能体与 GNN 拓扑泛化

| 技术路线 | 代表工作 | 状态与拓扑表征 | 部署形态与跨拓扑泛化能力 |
|---|---|---|---|
| 经典分簇与梯度 | LEACH (2000), HEED (2004), RPL (RFC 6550) | 局部剩余能量或单一 ETX 标量 | 零推理开销、完全分布式；难以多目标自适应调权 |
| 表格型 Q-Routing | Boyan & Littman (NIPS 1993) 及 WSN 变体 | 离散（目的节点，下一跳）查表 | 仅占数百字节 RAM，但在连续电量/队列空间易维数灾难 |
| 单/多智能体 DRL (CTDE) | DQN / PPO / QMIX / MAPPO | 固定长度邻居特征拼接向量 | **集中训练、分布执行**：仿真器内共享全局状态训练，实机仅用局部观测前向推理；缺点是输入维度绑定最大邻居数 $K_{\max}$，换拓扑规模需重训 |
| 图神经网络路由 | RouteNet (Rusek et al., IEEE JSAC 2020) + DRL | 链路-路径二分图消息传递（MPNN / GAT） | 聚合任意度数邻居嵌入，对节点增删与新拓扑具备天然置换不变性与尺寸泛化能力，但端侧 MCU 难以直接跑多层 GNN，适合网关/控制器侧集中计算后周期下发路由权重 |

---

## 5. 失效边界与端侧 MCU 能耗/内存真账本

学术论文中常见的“在 NS-3 / MATLAB 里跑在线 DQN，寿命比 LEACH 提升 30%～50%”，落到真实物联网硬件时有四条硬边界：

1. **端侧 MCU 推理能耗 vs 在线训练/状态广播开销账本**：
    在典型 IEEE 802.15.4 SoC（如 Nordic nRF52840，64 MHz Cortex-M4F，256 KB RAM，工作电流约 $5\,\text{mA} @ 3\,\text{V} = 15\,\text{mW}$）上做定量核算：
    - **纯离线训练后的极简 INT8 MLP 前向推理**（例如最多 5 个候选邻居，输入 $1 + 5\times 4 = 21$ 维 → 隐藏层 $32$ → 隐藏层 $16$ → 输出 $5$，总参数量仅 $21\times 32 + 32\times 16 + 16\times 5 = 1\,264$ 字节，约 $1\,264$ 次乘累加）：利用 Cortex-M4 SIMD 指令不到 $2\,000$ 个时钟周期（约 $31\,\mu\text{s}$）即可算完，单次推理耗能仅 $15\,\text{mW} \times 31\,\mu\text{s} \approx 0.47\,\mu\text{J}$——**不到发一包数据射频能耗（$\sim 100\,\mu\text{J}$）的 $0.5\%$，完全可行**。
    - **若在端侧搞在线训练或高频状态洪泛则必亏**：存一个 2000 条样本的 Experience Replay Buffer 就要吃掉 $> 160\,\text{KB}$ RAM（直接撑爆低端 MCU），且**只要为了收集状态每周期多发一帧 $50\,\text{B}$（$400\,\text{bit}$）控制广播包，单次额外射频开销就达 $30\sim 50\,\mu\text{J}$**，瞬间吞噬智能选路省下的全部电量！因此状态必须只靠现成 RPL DIO 或链路层 ACK 捎带（Piggybacking），且选路更新按分钟级父节点评估周期触发，绝不逐包洪泛。
2. **在线探索（$\epsilon$-greedy）在真实产线不可接受**：随机探索次优下一跳在物理世界里意味着真实丢包、绕远路与额外掉电。可行工程路径只能在 `ns3-gym` 或历史信道日志做离线强化学习（Offline RL），蒸馏成轻量 INT8 网络或分段线性打分公式嵌入固件。
3. **Sim-to-Real 信道鸿沟**：一阶无线电模型假设完美圆盘式的 $d^2/d^4$ 各向同性衰减，而真实车间金属遮挡、湿度变化与 2.4 GHz Wi-Fi 同频干扰会导致“近处节点 ETX=4.0、远处视距节点 ETX=1.1”。策略输入绝不能填理想几何距离 $d_{ij}$，必须填 MAC 层实测滑动窗口 $\text{ETX}_{ij}$ 与 RSSI/LQI。
4. **虚假状态投毒攻击（Sinkhole / Blackhole）**：恶意邻居只需在 DIO 信标里谎报 `剩余电量 100%、到 Sink 跳数 = 1、ETX = 1.0`，就能诱导 DRL 策略把全网流量吸进黑洞丢弃。部署时必须配合 IEEE 802.15.4 链路层 AES-CCM* 认证及转发行为监听异常剔除。

---

## 参考文献

1. W. R. Heinzelman, A. Chandrakasan, and H. Balakrishnan, "Energy-Efficient Communication Protocol for Wireless Microsensor Networks," in *Proc. 33rd Hawaii International Conference on System Sciences (HICSS)*, Jan. 2000 (and *IEEE Trans. Wireless Commun.*, vol. 1, no. 4, pp. 660–670, Oct. 2002).
2. O. Younis and S. Fahmy, "HEED: A Hybrid, Energy-Efficient, Distributed Clustering Approach for Ad Hoc Sensor Networks," *IEEE Transactions on Mobile Computing*, vol. 3, no. 4, pp. 366–379, Oct.–Dec. 2004.
3. J. A. Boyan and M. L. Littman, "Packet Routing in Dynamically Changing Networks: A Reinforcement Learning Approach," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 6, 1993, pp. 671–678.
4. T. Winter et al., "RPL: IPv6 Routing Protocol for Low-Power and Lossy Networks," IETF RFC 6550, Mar. 2012; O. Gnawali and P. Levis, "The Minimum Rank with Hysteresis Objective Function (MRHOF)," IETF RFC 6719, Sep. 2012.
5. Z. Mammeri, "Reinforcement Learning Based Routing in Wireless Sensor Networks: Review and Taxonomy," *IEEE Access*, vol. 7, pp. 55916–55950, 2019.
6. K. Rusek et al., "RouteNet: Leveraging Graph Neural Networks for Network Modeling and Optimization in SDN," *IEEE Journal on Selected Areas in Communications*, vol. 38, no. 10, pp. 2260–2270, Oct. 2020.
7. P. Gawłowicz and A. Zubow, "ns-3 meets OpenAI Gym: The Playground for Machine Learning in Networking Research," in *Proc. 22nd International ACM Conference on Modeling, Analysis and Simulation of Wireless and Mobile Systems (MSWiM)*, 2019, pp. 113–120.
