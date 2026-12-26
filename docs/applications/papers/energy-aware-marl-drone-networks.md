---
schema_version: '1.0'
id: energy-aware-marl-drone-networks
title: 面向任务型无人机网络的能量感知多智能体强化学习
layer: 7
content_type: paper_reading
difficulty: frontier
reading_time: 20
prerequisites:
  - drone-iot-inspection
  - reinforcement-learning-edge
  - green-edge-scheduling
tags:
  - Drone Networks
  - MARL
  - Energy-Aware
  - Mission-Oriented
  - IoT应用
target_paper:
  title: "Scaling up Energy-Aware Multi-Agent Reinforcement Learning for Mission-Oriented Drone Networks with Individual Reward"
  authors:
    - Changling Li
    - Ying Li
  year: 2026
  doi: 10.1109/JIOT.2024.3511253
  url: https://arxiv.org/abs/2605.24992v1
---
# 面向任务型无人机网络的能量感知多智能体强化学习

在灾后应急搜救、大范围基础设施巡检和广域物联网数据采集场景中，单架多旋翼无人机受限于 $30\text{–}45\text{ min}$ 的锂电池续航，难以独立覆盖全部任务点，工程上必须调度多架无人机组成协同任务网络（Mission-Oriented Drone Networks）。当任务点动态分布且每架无人机剩余电量紧绷时，如果沿用传统合作型多智能体强化学习（MARL）中最常见的**全局共享奖励（Shared Reward）**——即每一时间步所有无人机领取完全相同的团队总分——系统一旦从 2 架机的小场地扩展到更多无人机和更大网格，就会立即撞上**多智能体信用分配崩溃（Credit Assignment Failure）**：某架无人机在原地无效兜圈甚至耗空电池，只因队友恰好完成了任务点，它的错误动作同样拿到了高额正奖励（“搭便车”效应，Lazy Agent Problem），导致 Q 网络梯度噪声随规模急剧放大、训练无法收敛。

Changling Li 与 Ying Li 发表在 *IEEE Internet of Things Journal*（2025 年第 12 卷第 8 期，DOI: `10.1109/JIOT.2024.3511253`）的这篇论文 [1]，针对电池硬约束下的多无人机轨迹规划与协同任务执行，构建了基于深度 Q 网络（DQN）的**能量感知个体奖励（Individual Reward）**机制，系统检验了当离散作业网格从 $5\times 5$ 逐步扩展到 $6\times 6$、$7\times 7$、$8\times 8$ 且任务规模同步放大时，个体奖励相对共享奖励在任务成功率、收敛步数和能量利用效率上的扩展边界。

---

## 1 系统模型：输入、状态转移与电池耗散机制

论文将多无人机协同巡检/监测抽象为带能量预算硬约束的离散时间多智能体马尔可夫决策过程（MMDP）：

### 1.1 空间拓扑与任务设定

- **离散轨迹网格**：作业空域被离散化为 $G \times G$ 的二维网格轨迹点集合 $\mathcal{V}$（论文评估了 $5\times 5 = 25$ 点基线环境，以及用于测试扩展性的 $6\times 6 = 36$ 点、$7\times 7 = 49$ 点和 $8\times 8 = 64$ 点规模），其中包含固定基站（Base Station / 起降补给锚点）以及随机分布在有效轨迹节点上的 $K$ 个待执行任务点（例如在约 $40\%$ 任务密度设定下，$6\times 6$ 网格配置 $K = 15$ 个任务，$7\times 7$ 网格配置 $K = 20$ 个任务，$8\times 8$ 网格配置 $K = 26$ 个任务）[1]。
- **多时间步任务长度**：每个任务点 $j \in \{1, \dots, K\}$ 具有特定任务工作量（Task Length，对应无人机需要在该监测点驻留采集或协同作业的时间步数），全部 $K$ 个任务的工作量清零才算一次完整的团队任务成功（Mission Success）。

### 1.2 输入 → DQN 决策 → 输出（不跳步信号流）

对机群中的第 $m \in \{1, \dots, M\}$ 架无人机，在离散时间步 $t$ 的闭环控制流如下：

1. **状态输入 $s_{m,t}$**：包含三组核心物理与任务观测向量——
    - 无人机当前在网格上的二维离散位置坐标 $\mathbf{p}_{m,t} = (x_{m,t}, y_{m,t}) \in \mathcal{V}$；
    - 网格内各任务点的当前剩余工作量状态向量 $\mathbf{u}_t = [u_{1,t}, \dots, u_{K,t}]$（反映哪些任务待执行、哪些已完成）；
    - 自身机载电池剩余电量标量 $b_{m,t} \in [0, B_{\max}]$。
2. **动作输出 $a_{m,t} \in \mathcal{A}$**：DQN 在线评估各离散动作的状态-动作价值 $Q_m(s_{m,t}, a)$，通过 $\varepsilon$-greedy 探索或贪心策略输出航向控制指令（向东、西、南、北相邻网格节点机动转移，或在当前任务/基站节点驻留作业）。
3. **电池能量状态转移**：每一步机动转移或任务执行都会按对应功耗率扣减机载电池容量：

    $$b_{m, t+1} = \max\big(0,\; b_{m,t} - \Delta e(a_{m,t}, s_{m,t})\big)$$

    一旦 $b_{m,t}$ 耗尽且未能及时获得补给或结束任务，该架无人机丧失机动与任务执行能力，成为系统死重。

---

## 2 核心机制：为什么个体奖励能解开规模扩展死结？

### 2.1 共享奖励（Shared Reward）的梯度信噪比坍塌

在传统共享奖励模式下，所有无人机在时间步 $t$ 收到同一个全局标量奖励 $r_t^{\text{shared}}$：

$$r_{1,t} = r_{2,t} = \dots = r_{M,t} = R_{\text{global}}(\mathbf{s}_t, \mathbf{a}_t, \mathbf{s}_{t+1})$$

从强化学习策略梯度/贝尔曼更新视角看，智能体 $m$ 的动作 $a_{m,t}$ 只直接决定了全局回报中的局部增量 $\Delta R_m$，其余 $\sum_{j \neq m} \Delta R_j$ 对智能体 $m$ 而言完全是**与自身当前动作无关的随机方差项**。假设每架无人机单步奖励方差为 $\sigma^2$，在 $M$ 架无人机独立探索时，共享奖励总方差膨胀为 $M\sigma^2$，而智能体 $m$ 自身动作贡献的真实信号幅度保持 $O(1)$，**奖励信噪比按 $1/\sqrt{M}$ 衰减**。当网格从 $5\times 5$ 扩至 $8\times 8$ 时，状态空间从 $25$ 个节点增至 $64$ 个节点，随机探索撞上任务点的稀疏度进一步加剧，导致共享奖励 DQN 在大网格上严重震荡甚至停滞在次优局部策略。

### 2.2 论文的能量感知个体奖励（Individual Reward）分解

Li 与 Li 设计的个体奖励函数 $r_{m,t}^{\text{ind}}$ 将全局任务目标拆解到单机动作的直接因果链上，同时保留全局完工协同激励 [1]：

$$r_{m,t}^{\text{ind}} = r_{m,t}^{\text{task}}(s_{m,t}, a_{m,t}) + r_{m,t}^{\text{energy}}(b_{m,t}, \Delta e_{m,t}) + \mathbb{I}_{\text{all\_done}}(s_{t+1}) \cdot R_{\text{terminal}}$$

每一项的物理与控制含义明确：
- **个体任务进度奖励 $r_{m,t}^{\text{task}}$**：仅当无人机 $m$ 自身到达有效未完成任务节点并实质推进任务剩余工作量（或缩短与目标任务距离）时才给予正反馈；队友在远处完成任务不会给原地空耗的无人机“发奖金”。
- **剩余电量感知项 $r_{m,t}^{\text{energy}}$**：将单步能耗惩罚与无人机当前剩余电池水平 $b_{m,t}$ 动态挂钩——电量越逼近警戒底线，无效绕飞或过度透支电量的负惩罚越重，逼迫策略学会“顺路连续清扫邻近任务点、避免低电量冒进远端节点”。
- **全局任务清空终局奖励 $\mathbb{I}_{\text{all\_done}} \cdot R_{\text{terminal}}$**：当且仅当网格内全部 $K$ 个任务清零时共同触发终局大奖，防止单机只挑最近的简单任务刷分而丢下远端硬骨头不管。

### 2.3 最小可跟算例：3 机协同中的信用分配差异手算

设定一个简化时间步快照：$M = 3$ 架无人机（满电 $B_{\max} = 20$ 单位，每移动一格或执行一步任务耗电 $1$ 单位），单步实质消减 $1$ 单位任务工作量记基础贡献 $+10$ 分，无效空飞每步基础电耗扣 $-1$ 分，当剩余电量 $b_{m,t} \le 5$ 时触发低电风险附加惩罚 $-\frac{5 - b_{m,t} + 1}{1} = -(6 - b_{m,t})$ 分：

- **时刻 $t$ 现场动作**：
    - **UAV-1**（剩余电量 $b_{1,t} = 14$）：精准驻留任务点 $T_A$ 执行采集，消减 $1$ 单位工作量；
    - **UAV-2**（剩余电量 $b_{2,t} = 12$）：精准抵达任务点 $T_B$ 执行采集，消减 $1$ 单位工作量；
    - **UAV-3**（剩余电量 $b_{3,t} = 4$，已处低电危险区）：背离基站与任务点向空白边界格无效乱飞一步。

- **两种奖励模式输出到各自 DQN 经验回放池的立即奖励对比**：
    1. **共享奖励模式**（简单汇总团队净收益，或均分团队收益）：
        团队总任务收益 $= +10 + 10 = +20$，三机总能耗与低电惩罚 $= -1 - 1 - 1 - (6 - 4) = -5$，团队净奖励 $R_{\text{team}} = +15$（若按 3 机均分则为 $+5.0$）：
    - UAV-1 收到 $+15$（或 $+5.0$）$\to$ 正确强化；
    - UAV-2 收到 $+15$（或 $+5.0$）$\to$ 正确强化；
    - **UAV-3 收到 $+15$（或 $+5.0$）$\to$ 灾难性误导**！UAV-3 在电量仅剩 $4$ 单位的生死线上向荒郊乱飞一步，拿到的竟是显著正奖励，DQN 贝尔曼目标 $y_3 = r_3 + \gamma \max_{a'} Q(s'_3, a')$ 被正向推高，下一轮更倾向于复现该自杀动作。
    2. **个体奖励模式**：
    - UAV-1：$r_{1,t}^{\text{ind}} = +10 - 1 = \mathbf{+9.0}$（高正反馈，锁定任务执行）；
    - UAV-2：$r_{2,t}^{\text{ind}} = +10 - 1 = \mathbf{+9.0}$（高正反馈，锁定任务执行）；
    - **UAV-3**：$r_{3,t}^{\text{ind}} = 0 - 1 - (6 - 4) = \mathbf{-3.0}$（直接给负梯度，立刻压低低电量背离基站动作的 $Q$ 值）。

这组 $+5.0$ 与 $-3.0$ 的符号反转，正是个体奖励在智能体扩容时依然能快速收敛的根本原因。

---

## 3 论文实验证据与量化结论

根据论文在多种网格尺度与任务分布下的对比仿真结果 [1]：

| 评估维度 | 实验配置与测试变量 | 论文核实表现结论 |
| :--- | :--- | :--- |
| **任务位置与任务长度鲁棒性** | 随机改变任务空间分布与任务驻留长度 | 个体奖励 DQN 模型在各类任务长度与空间分布下始终维持 **$\ge 80\%$** 的任务完成成功率 |
| **任务密度效应** | 逐步提高网格内任务点占比（最高至约 $40\%$ 任务密度） | 任务密度越高，无人机单次移动顺路命中任务的概率越高、平均步数下降；当任务密度接近 **$40\%$** 时，个体奖励与共享奖励在小尺度网格上的成功率均逼近 **$100\%$** |
| **空间与机群规模扩展（核心分野）** | 网格从 $5\times 5$ 扩展至 $6\times 6$（$K=15$）、$7\times 7$（$K=20$）、$8\times 8$（$K=26$）并增加无人机数量 | 共享奖励模型随网格与智能体规模扩大出现收敛退化与成功率下滑；个体奖励模型保持高成功率，并以**更少的总执行步数（Fewer Steps）**完成同等任务量，直接转化为更低的机群总电池能耗 |

---

## 4 映射到真实无人机 IoT 全栈：工程差距与落地状态机

要把这篇论文的网格 MARL 调度器真正装进实际电力/灾情无人机集群（对接 L1 飞控、L2 自组网与 L6 空域安全），必须补齐论文理想化假设之外的四道物理与协议鸿沟：

### 4.1 通信载荷与集中训练分散执行（CTDE/DTDE）链路预算

论文状态向量需要读取全局任务完成状态 $\mathbf{u}_t$。在真实野外无基站环境中，多架无人机通过 IEEE 802.11s Mesh、C-V2X PC5 或 Sub-1GHz 数传电台（如 $900\text{ MHz}$ LoRa/FSK 自组网）同步任务账本：
- **状态同步帧大小**：单机每 $1.0\text{ s}$ 广播一帧紧凑状态包——`drone_id`（$1\text{ B}$）、RTK 相对坐标 $(x,y,z)$（`int16` $\times 3 = 6\text{ B}$）、电池剩余百分比与电流（$2\text{ B}$）、已完成任务位图 Bitmask（64 个任务仅需 `uint64` = **$8\text{ B}$**）、帧序号与 CRC-16（$4\text{ B}$），单帧净荷仅 **$21\text{ B}$**。
- **链路开销**：10 架无人机每秒并发广播一次，应用层总聚合码率仅为 $10 \times 21 \times 8 = \mathbf{1.68\text{ kbps}}$，哪怕在数公里视距窄带电台上占空比也不足 $2\%$。
- **机载推理算力开销**：单机输入特征维度仅数十维，3 层全连接 DQN（如 $128 \times 128$ 隐藏层，参数量 $< 3\times 10^4$，FP32 权重体积 $< 120\text{ KB}$）一次前向推理仅需约 $3 \times 10^4$ 次乘加运算（MACs），即使在飞控伴随 MCU（如 STM32H7, $480\text{ MHz}$）上耗时也不足 **$0.2\text{ ms}$**，算力电耗可忽略不计。

### 4.2 论文模型未覆盖的四大真实物理失效边界

1. **离散步恒定耗电 vs 真实风场非对称气动功耗**：网格模型假设向东飞一格与向西飞一格耗电相同；真实高空若存在 $8\text{ m/s}$ 西风，向西逆风机动一格的时间与能耗可达顺风东飞的 **$2.2\text{–}2.8$ 倍**。工程落地必须把状态中的标量坐标升级为含实时风速矢量估计 $\hat{\mathbf{w}}_t$（由飞控姿态倾角与空速差反推）的能量预测器。
2. **网格节点重叠碰撞风险**：纯靠奖励惩罚避免碰撞在强化学习在线执行时没有硬安全保证（哪怕 $0.1\%$ 的概率两机同时选同一网格节点也会空中撞桨坠机）。必须在 DQN 输出层后串联一层确定性**安全动作掩码（Action Shielding）**或人工势场/控制障碍函数（CBF）：凡是会导致两机三维间距小于最小安全半径（如 $15\text{ m}$）的动作，直接将其 $Q$ 值置为 $-\infty$ 禁止选中。
3. **通信断联导致任务状态位图失步（重复巡检）**：山体遮挡使两架无人机 Mesh 断联 $60\text{ s}$ 时，本地缓存的任务位图 $\hat{\mathbf{u}}_{m,t}$ 滞后，可能出现两机先后飞去同一个任务点重复拍照。这是可接受的**效率降级而非安全事故**，重连后按位图逻辑或（Bitwise OR，因任务完成状态单调递增）即可无冲突合并（CRDT 语义）。
4. **电池电压非线性跌落与硬返航接管**：DQN 的软能量惩罚不能替代飞控底层硬保护。工程部署必须由飞控状态机兜底：当剩余可用能量触及考虑逆风分量的最小返航能量包络 $E_{\text{RTH}}(\mathbf{p}_{m,t}, \hat{\mathbf{w}}_t) + E_{\text{reserve}}$ 时，立即剥夺 MARL 策略控制权，切入确定性返航或就近机巢备降状态。

---

## 参考文献

[1] C. Li and Y. Li, "Scaling Up Energy-Aware Multiagent Reinforcement Learning for Mission-Oriented Drone Networks With Individual Reward," *IEEE Internet of Things Journal*, vol. 12, no. 8, pp. 10640–10654, Apr. 2025, doi: 10.1109/JIOT.2024.3511253.
[2] P. Sunehag et al., "Value-Decomposition Networks For Cooperative Multi-Agent Learning Based On Team Reward," in *Proc. 17th International Conference on Autonomous Agents and MultiAgent Systems (AAMAS)*, Stockholm, Sweden, Jul. 2018, pp. 2085–2087.
[3] T. Rashid, M. Samvelyan, C. S. de Witt, G. Farquhar, J. Foerster, and S. Whiteson, "QMIX: Monotonic Value Function Factorisation for Deep Multi-Agent Reinforcement Learning," in *Proc. 35th International Conference on Machine Learning (ICML)*, Stockholm, Sweden, Jul. 2018, pp. 4295–4304.
[4] Y. Zeng, J. Xu, and R. Zhang, "Energy Minimization for Wireless Communication With Rotary-Wing UAV," *IEEE Transactions on Wireless Communications*, vol. 18, no. 4, pp. 2329–2345, Apr. 2019.
