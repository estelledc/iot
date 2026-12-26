---
schema_version: '1.0'
id: carbon-aware-mec-task-offloading-marl
title: 碳感知 MEC 任务卸载与多智能体强化学习
layer: 4
content_type: paper_reading
difficulty: frontier
reading_time: 20
prerequisites:
  - task-offloading-drl
  - mec-5g-integration
  - green-edge-scheduling
tags:
  - MEC
  - Task Offloading
  - Multi-Agent RL
  - MIMO
  - Carbon-Aware
target_paper:
  title: "Carbon-aware decentralized dynamic task offloading in MIMO-MEC networks via multi-agent reinforcement learning"
  authors:
    - Mubshra Zulfiqar
    - Muhammad Ayzed Mirza
    - Basit Qureshi
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2602.18797v1
---
# 碳感知 MEC 任务卸载与多智能体强化学习

> **目标论文**：M. Zulfiqar, M. A. Mirza, and B. Qureshi, *"Carbon-aware decentralized dynamic task offloading in MIMO-MEC networks via multi-agent reinforcement learning,"* arXiv:2602.18797, Feb. 2026.

## 1. 真实痛点：多天线干扰与间歇绿电耦合下的 MEC 卸载死结

在大规模野外科研传感网（eScience）与密集工业物联网中，基站侧多接入边缘计算（MEC）节点越来越多地配备了光伏/风能等可再生能源采集模块（Energy Harvesting, EH），同时通过多输入多输出（MIMO）无线链路并发接收海量终端的任务卸载。要在这种场景下实现低碳且低延迟的在线调度，传统方法撞上了三重耦合难题：

1. **时空错配（Spatiotemporal Mismatch）**：物联网终端的任务到达是随机突发的，而太阳能/风能绿电供给与主电网碳强度（Carbon Intensity, $\text{CI}(t)$，单位 $\text{gCO}_2\text{/kWh}$）随昼夜和天气剧烈波动——高任务洪峰期往往恰逢绿电枯竭或火电高碳时段。
2. **多用户 MIMO 上行共道干扰**：当多个终端为了抢在绿电窗口或截止期前同时提高发射功率卸载任务时，多用户上行信号在基站多天线接收端产生相互干扰（Inter-User Interference），反而拉低信干噪比（SINR）并造成能量空耗。
3. **集中式求解与离轨 RL 的扩展性崩溃**：若由中心控制器每一时隙收集全网所有终端的精确信道状态信息（CSI）、队列积压与电量来解非凸混合整数规划，信令开销随节点数激增且来不及在毫秒级时隙内收敛；而传统单智能体或基于经验回放的 DDPG 在多节点同时改变功率策略时会因环境非平稳和动作震荡导致缓冲区丢包溢出。

Zulfiqar 等人在本文中提出了 **`CADDTO-PPO`**（Carbon-Aware Decentralized Dynamic Task Offloading via Multi-Agent PPO）：将多用户 MIMO-MEC 系统形式化为去中心化部分可观测马尔可夫决策过程（DEC-POMDP），让每个终端仅凭本地观测自主做细粒度功率控制与本地/卸载切分。

---

## 2. 系统物理模型与 DEC-POMDP / CADDTO-PPO 机制

### 2.1 MIMO-MEC 上行传输、队列与碳排物理链路

设系统有 $K$ 个单天线物联网终端向配备 $M$ 根接收天线的混合供电（绿电电池 + 主电网兜底）MEC 基站卸载计算任务，时间离散化为等长时隙 $t \in \{1, 2, \dots\}$（时隙长度 $\tau$）：

```text
终端 i (时隙 t 随机到达任务 A_i(t) bits, 本地队列 Q_i(t), 电池电量 B_i(t))
   │
   ├─ [本地计算分支] 分配本地 CPU 频率 f_i(t) ──> 消化 L_i^loc(t) = τ·f_i(t)/c_i bits
   │                                              本地动态能耗 E_i^loc(t) = κ·f_i(t)^3·τ
   │
   └─ [MIMO 卸载分支] 分配发射功率 p_i(t) ──> 经信道向量 h_i(t) ∈ C^(M×1) 并发上传
                                              受其他 K-1 个用户共道干扰 Σ_{j≠i} p_j |w_i^H h_j|^2
                                              ▼
                       ┌─────────────────────────────────────────────┐
                       │ MEC 基站 (M 天线线性接收 + 边缘服务器集群)  │
                       │ • 能源供给: 优先消耗可再生绿电 G(t)         │
                       │ • 缺口兜底: 不足部分抽取电网电 E_grid(t)    │
                       │ • 实时碳排: Carbon(t) = CI(t) · E_grid(t)   │
                       └─────────────────────────────────────────────┘
```

1. **多用户 MIMO 上行速率**：基站采用线性检测向量 $\mathbf{w}_i(t) \in \mathbb{C}^{M \times 1}$（如 MRC/MMSE）解码终端 $i$ 的信号，终端 $i$ 在带宽 $W$ 下的上行信干噪比与可卸载比特数 $L_i^{\text{off}}(t)$ 为：

    $$\text{SINR}_i(t) = \frac{p_i(t)\,\big|\mathbf{w}_i^H(t)\mathbf{h}_i(t)\big|^2}{\sum_{j \neq i} p_j(t)\,\big|\mathbf{w}_i^H(t)\mathbf{h}_j(t)\big|^2 + \sigma_n^2 \|\mathbf{w}_i(t)\|^2}, \qquad L_i^{\text{off}}(t) = \tau W \log_2\big(1 + \text{SINR}_i(t)\big)$$

    这一项直接体现了多智能体博弈：任意终端盲目拉满发射功率 $p_i(t)$ 都会增大所有其他终端分母中的干扰项！
2. **任务缓冲区排队动态与溢出**：

    $$Q_i(t+1) = \min\Big\{\max\big(Q_i(t) - L_i^{\text{loc}}(t) - L_i^{\text{off}}(t),\, 0\big) + A_i(t),\; Q_{\max}\Big\}$$

    超出最大缓冲容量 $Q_{\max}$ 的比特记为丢包溢出惩罚 $\text{Overflow}_i(t)$（队列平均积压由 Little 定律直接对应端到端缓冲等待延迟）。
3. **电网碳足迹核算**：设时隙 $t$ 系统的总电网购电量为 $E_{\text{grid}}(t) = \max\big(E_{\text{total}}(t) - E_{\text{green}}(t),\, 0\big)$（只有超出当前可用可再生绿电 $E_{\text{green}}(t)$ 的净能耗缺口才消耗火电混合电网），给定实时电网碳强度因子 $\text{CI}(t)$，当期碳排放量为：

    $$C_{\text{emit}}(t) = \text{CI}(t) \cdot E_{\text{grid}}(t)$$

### 2.2 CADDTO-PPO：参数共享去中心化执行与“碳优先”奖励

为了彻底消除运行时的全局 CSI 汇总开销，论文将问题建模为 **DEC-POMDP**，并采用 **DEPS（Decentralized Execution with Parameter Sharing，参数共享去中心化执行）** 架构训练多智能体近端策略优化（Multi-Agent PPO）：

- **局部观测 $o_i(t)$**：终端 $i$ 仅读取本地任务队列长度 $Q_i(t)$、当期到达任务量 $A_i(t)$、自身有效信道增益特征、本地绿电电池水位 $B_i(t)$ 以及基站广播的单标量绿色能源状态/电网碳强度提示 $\text{CI}(t)$（广播 1 个标量几乎零信令成本）。
- **连续控制动作 $a_i(t)$**：联合输出本地 CPU 频率档位/比例与上行发射功率 $p_i(t) \in [0, P_{\max}]$。
- **碳优先奖励函数（Carbon-First Reward Structure）**：

    $$r_i(t) = -\Big(\beta_c \cdot C_{\text{emit}, i}(t) + \beta_q \cdot Q_i(t) + \beta_w \cdot E_{\text{waste}, i}(t) + \beta_o \cdot \mathbb{I}[\text{Overflow}_i(t) > 0]\Big)$$

    该奖励设计的核心巧思在于：**在绿电充裕（$E_{\text{green}}(t)$ 高或 $\text{CI}(t)$ 低）的时隙，传输与边缘计算的边际碳代价 $C_{\text{emit}}(t) \to 0$，策略会自动趁绿电窗口积极排空积压队列并避免绿电电池满溢浪费 $E_{\text{waste}}$；而在电网高碳时段，只要队列尚未逼近溢出红线 $Q_{\max}$，策略会主动压低高功耗争抢传输，把吞吐量与高碳电网解耦**。
- **$\mathcal{O}(1)$ 在线推理复杂度**：所有同构 IoT 终端共享同一套轻量级 Actor 网络权重 $\pi_\theta(a_i \mid o_i)$（集中训练期间利用 PPO 截断比率 $\text{clip}(\rho_t(\theta), 1-\epsilon, 1+\epsilon)\hat{A}_t$ 保证多智能体策略平稳单调改进）；部署到终端后，每个节点每时隙仅需做一次固定小维度的 MLP 前向乘加，单节点推理复杂度相对于网络规模 $K$ 严格为 **常数级 $\mathcal{O}(1)$**。

---

## 3. 最小手算算例：跨时隙碳感知延迟卸载 vs 盲目即时卸载

设某边缘传感节点在两个连续时隙 $t=1, 2$（每时隙 $\tau = 1\text{ s}$）内处理非紧急批次遥测特征：
- $t=1$（傍晚火电高峰，云层遮挡无光伏）：可用绿电 $E_{\text{green}}(1) = 0\text{ J}$，电网碳强度 $\text{CI}(1) = 600\text{ gCO}_2/\text{kWh} = 1.667 \times 10^{-4}\text{ gCO}_2/\text{J}$；当前到达任务 $A(1) = 4\text{ Mbit}$，缓冲区上限 $Q_{\max} = 10\text{ Mbit}$（完全无溢出风险）。
- $t=2$（风电出力充沛窗口）：可用绿电配额 $E_{\text{green}}(2) = 1.5\text{ J}$，电网碳强度降至 $\text{CI}(2) = 180\text{ gCO}_2/\text{kWh} = 0.500 \times 10^{-4}\text{ gCO}_2/\text{J}$；新到达任务 $A(2) = 2\text{ Mbit}$。
- 设每卸载并边缘执行 $1\text{ Mbit}$ 数据的系统综合耗电（传输+MEC 计算折算）为 $0.30\text{ J/Mbit}$。

对比两种策略在这两秒内的碳排放与丢包情况：
1. **盲目贪心即时卸载（忽略绿电与碳强度）**：
    - $t=1$ 立即卸载全部 $4\text{ Mbit}$：耗电 $4 \times 0.30 = 1.20\text{ J}$，因 $E_{\text{green}}(1)=0$，全额抽电网电，产生碳排 $1.20 \times 1.667 \times 10^{-4} = 2.00 \times 10^{-4}\text{ gCO}_2$；
    - $t=2$ 卸载新到达 $2\text{ Mbit}$：耗电 $0.60\text{ J} \le E_{\text{green}}(2) = 1.5\text{ J}$，全由绿电覆盖，电网碳排为 $0$（但剩余 $0.90\text{ J}$ 若超出储能上限则白白弃风浪费！）；
    - 合计电网碳排：**$2.00 \times 10^{-4}\text{ gCO}_2$**。
2. **CADDTO-PPO 碳感知调度策略**：
    - $t=1$ 观测到高 $\text{CI}(1)$ 且 $Q(1)=4 \ll Q_{\max}=10\text{ Mbit}$，仅以低功率卸载 $1\text{ Mbit}$（耗电 $0.30\text{ J}$，碳排 $0.50 \times 10^{-4}\text{ gCO}_2$），暂存 $3\text{ Mbit}$ 于本地队列；
    - $t=2$ 队列共 $3 + 2 = 5\text{ Mbit} < Q_{\max}$，趁 $1.5\text{ J}$ 绿电窗口一次性卸载全部 $5\text{ Mbit}$（耗电 $5 \times 0.30 = 1.50\text{ J}$，恰好 100% 吃满当期绿电配额，电网购电为 $0\text{ J}$，零弃电浪费、零丢包溢出！）；
    - 合计电网碳排：**$0.50 \times 10^{-4}\text{ gCO}_2$**（在零丢包前提下直接削减 **75%** 碳足迹，且避免了 $t=1$ 多用户同抢信道造成的 MIMO 干扰恶化）。

---

## 4. 原论文实验对比与核心实证结论

作者将 `CADDTO-PPO` 与两类经典强基线进行了系统仿真对比——连续动作强化学习基线 **DDPG（Deep Deterministic Policy Gradient）** 与数学队列稳定控制基线 **Lyapunov 优化（Drift-Plus-Penalty）**：

1. **显著降低单位吞吐碳强度**：在时变可再生能源供给与波动电网碳强度下，`CADDTO-PPO` 通过碳优先奖励学会跨时隙削峰填谷，整体碳排放强度显著低于 DDPG 与短视单时隙 Lyapunov 基线。
2. **重载下维持近零缓冲区丢包率（Near-Zero Packet Overflow）**：DDPG 在多智能体并发探索中易因 Q 值过估计与策略震荡出现突发队列溢出；Lyapunov 在强非平稳绿电骤降时存在参数 $V$ 迟滞折中困难；而基于 PPO 置信域裁剪与参数共享的 `CADDTO-PPO` 在高负载流量冲击下仍保持了接近零的数据包溢出率。
3. **终端侧轻量化可行性**：架构复杂度剖析确认推理阶段无需智能体间横向交换动作消息，具备严格的 $\mathcal{O}(1)$ 常数级前向计算开销。

---

## 5. 适用边界与工程局限

1. **强硬实时业务（$< 5\text{ ms}$ 刚性截止期）不可为省碳攒队列**：碳感知时间转移（Temporal Shifting）的物理前提是任务具备一定的**延迟弹性（Delay Tolerance / Slack Time）**。对于车载紧急制动、工业伺服闭环等零容忍抖动流量，绝不能为了等绿电窗口而暂存缓冲区，工程上必须实施双队列隔离（硬实时高优队列直通，弹性分析队列走 `CADDTO-PPO`）。
2. **参数共享（DEPS）对高度异构终端的适配限制**：所有智能体共享同一套策略网络权重默认假设各终端的状态/动作空间同构（或可通过特征归一化对齐）。若网络中同时混有毫瓦级无源传感标签与十瓦级移动巡检机器人，单一共享网络会出现策略梯度互相拉扯，需改为按设备等级分组共享（Grouped Parameter Sharing）。
3. **真实电网边际碳强度信号的获取粒度**：主电网发布的区域碳强度数据通常为 5~15 分钟级更新，而无线 MIMO 信道相干时间为毫秒级——实际部署宜采用双时间尺度架构（慢时间尺度由碳强度调节队列水位目标，快时间尺度做毫秒级功率抗干扰）。

---

## 参考文献

[1] M. Zulfiqar, M. A. Mirza, and B. Qureshi, "Carbon-aware decentralized dynamic task offloading in MIMO-MEC networks via multi-agent reinforcement learning," arXiv:2602.18797, Feb. 2026.  
[2] C. Yu et al., "The Surprising Effectiveness of PPO in Cooperative Multi-Agent Games," in *Proc. NeurIPS*, 2022.  
[3] Y. Mao, C. You, J. Zhang, K. Huang, and K. B. Letaief, "A Survey on Mobile Edge Computing: The Communication Perspective," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 4, pp. 2322–2358, 2017.
