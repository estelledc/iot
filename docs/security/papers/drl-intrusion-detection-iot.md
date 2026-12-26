---
schema_version: '1.0'
id: drl-intrusion-detection-iot
title: IoT 入侵检测中的深度强化学习综述
layer: 6
content_type: paper_reading
difficulty: advanced
reading_time: 21
prerequisites:
  - intrusion-detection-edge
  - reinforcement-learning-edge
  - network-traffic-anomaly-ml
tags:
  - 入侵检测
  - 深度强化学习
  - IoT安全
  - DQN
  - WSN
  - 安全指标
target_paper:
  title: "Deep Reinforcement Learning for Intrusion Detection in IoT: A Survey"
  authors:
    - Afrah Gueriani
    - Hamza Kheddar
    - Ahmed Cherif Mazari
  year: 2024
  doi: 10.1109/IC2EM59347.2023.10419560
  url: https://arxiv.org/abs/2405.20038
---
# IoT 入侵检测中的深度强化学习综述

传统监督学习入侵检测系统（IDS）把每条到达的网络流当作彼此独立的静态样本做单步判别；而在真实物联网（IoT）与无线传感网（WSN）中，攻击往往跨越多步状态演化（端口探测 $\to$ 凭据爆破 $\to$ 固件拉取 $\to$ 横向扩散），且边缘网关执行的每一次防御动作（开启深度包检测 DPI、限流、丢包或切换簇头）都会消耗受限节点的电池电量并改变后续流量态势。

Gueriani 等人（IC2EM 2023 / `arXiv:2405.20038`）[1]系统梳理了深度强化学习（Deep Reinforcement Learning, DRL）在 IoT 入侵检测中的方法谱系，将现有研究划分为 WSN、DQN 核心架构、医疗物联网（IoMT/Healthcare）、混合深度学习—强化学习架构及其他策略方法五大分支，并统一了面向不平衡安全流量的核心评估指标。本卡在还原原综述分类框架的基础上，补齐马尔可夫决策过程（MDP）在 IDS 中的数学形式化、代价敏感奖励函数算例以及在线探索误封正常业务的工程红线。

---

## 1. 入侵检测的 MDP 形式化：什么时候是真序贯决策，什么时候只是分类器换壳？

把强化学习引入 IDS 时，第一步必须分清**离线伪环境（Contextual Bandit）**与**真实闭环响应环境（Interactive MDP）**。两者的底层数学对象都是五元组 $\mathcal{M} = (\mathcal{S}, \mathcal{A}, P, R, \gamma)$，但状态转移性质截然不同：

```text
                       ┌───────────────────────────────────────────┐
                       │        IoT 网络 / 离线流量回放环境        │
                       └─────────┬───────────────────────┬─────────┘
             状态 s_t ∈ R^d      │                       │ 奖励 r_t (由 TP/TN/FP/FN
   (流统计特征 + 节点剩余电量/队列)▼                       ▼  与防御动作能耗共同决定)
                       ┌───────────────────────────────────────────┐
                       │   DRL 智能体 (DQN / DDQN / DDPG / PPO)    │
                       │   价值网络 Q_θ(s,a) 或策略网络 π_θ(a|s)   │
                       └─────────────────────┬─────────────────────┘
                                             │ 动作 a_t ∈ A
                                             ▼
                     [纯检测模式] 判别标签 {正常, DoS, Probe, R2L, ...}
                     [主动防御模式] {放行, 抽样 DPI, 限速, 阻断 IP, 休眠簇头}
```

### 1.1 状态、动作与转移机制

- **状态空间 $\mathcal{S}$**：时刻 $t$ 的观测向量 $s_t \in \mathbb{R}^d$。在纯流量检测中包含流持续时间、上下行字节数、包到达间隔（IAT）均值与方差、TCP SYN/ACK 计数等（例如 NSL-KDD 的 $41$ 维特征或 UNSW-NB15 的 $42$ 维特征）；在 WSN 主动防御中还拼接传感器节点剩余电量 $E_t \in [0, E_{\max}]$、信道冲突率与邻接表信任度。
- **动作空间 $\mathcal{A}$**：
    - **离散动作（DQN / DDQN / A2C）**：$\mathcal{A} = \{0, 1, \dots, K\}$ 对应“正常 + $K$ 类攻击”的分类判决，或对应离散处置策略（放行 / 镜像深检 / 临时封禁）；
    - **连续动作（DDPG / TD3 / PPO）**：$a_t \in \mathbb{R}^m$，例如动态调节异常告警阈值 $\tau_t \in [0, 1]$、令牌桶限速速率 $B_t$（kbps）或 WSN 簇头抽样监听占空比 $\rho_t \in [0.05, 1.0]$。
- **状态转移概率 $P(s_{t+1} \mid s_t, a_t)$**：
    - **离线数据集训练（无因果转移，$P(s_{t+1} \mid s_t, a_t) = P(s_{t+1})$）**：如 Lopez-Martin 等人 [2] 指出的经典范式，训练时 $s_{t+1}$ 直接从静态数据集（NSL-KDD / AWID）随机抽取下一条记录，当前动作 $a_t$ 根本不会影响下一时刻状态 $s_{t+1}$。此时折扣因子 $\gamma$ 应趋近于 $0$（退化为上下文赌博机 Contextual Bandit），DRL 本质上充当“用自定义不可微奖励替代交叉熵损失”的代价敏感分类器；
    - **在线网络闭环防御（有因果转移）**：网关阻断某个源 IP 或降低监听频率后，后续队列负载、节点能耗与攻击者的试探路径均随之改变，$\gamma \in [0.9, 0.99]$ 负责权衡“当下省电放行”与“未来节点被攻破导致全网瘫痪”的长期累积回报 $G_t = \sum_{k=0}^{\infty} \gamma^k r_{t+k}$。

### 1.2 主流 DRL 算法在 IoT IDS 中的求解方程

| 算法族 | 动作空间 | 核心更新目标 / 梯度公式 | 在 IoT IDS 中的典型角色 | 端侧资源与收敛特性 |
| :--- | :---: | :--- | :--- | :--- |
| **DQN / DDQN** | 离散 | $y_t = r_t + \gamma Q_{\theta^-}\!\left(s_{t+1}, \arg\max_{a'} Q_\theta(s_{t+1}, a')\right)$ | 多类攻击判别、离散防火墙规则切换 [2][3] | 结构最轻（几层 MLP/1D-CNN），DDQN 消除 $Q$ 值过高估计 |
| **DDPG** | 连续 | $\nabla_{\theta^\mu} J \approx \mathbb{E}\!\left[\nabla_a Q(s,a \mid \theta^Q)\rvert_{a=\mu(s)} \nabla_{\theta^\mu}\mu(s \mid \theta^\mu)\right]$ | 动态异常阈值调节、连续限流带宽分配 | Actor-Critic 双网开销翻倍，对超参数与回放缓冲噪声极敏感 |
| **PPO / A2C** | 离散 / 连续 | $L^{\text{CLIP}}(\theta) = \mathbb{E}\!\left[\min\!\left(\rho_t(\theta)\hat{A}_t, \operatorname{clip}(\rho_t, 1-\epsilon, 1+\epsilon)\hat{A}_t\right)\right]$ | 非平稳流量漂移下的策略平滑在线更新 | 单调策略改进稳定，避免策略突变引发大规模断网，但样本效率偏低 |
| **MARL（多智能体）** | 离散 / 连续 | 集中训练分散执行（CTDE），联合价值分解 $Q_{\text{tot}}(\boldsymbol{\tau}, \mathbf{a})$ | 多边缘网关 / WSN 多簇头协同阻断分布式 DDoS [3] | 本地仅跑单智能体轻量 Actor，消除单点中心瓶颈，但通信同步复杂 |

---

## 2. 原综述五大分类体系与代表研究基准对照

Gueriani 等人（2024）[1] 将文献中的 IoT DRL-IDS 归纳为五大类（原文 Section III & Table II）。由于原综述采用定性架构分类表而未在统一实验床上重跑所有模型，下表在对齐原文五大分类维度的同时，回溯了该领域被高频引用的原始代表论文及其公开实验指标，以便工程选型横向核对：

| 综述分类维度 [1] | 应用场景与核心矛盾 | 代表架构与原始文献 | 评测数据集 | 原始文献代表指标 | 核心收益与致命短板 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. WSN 无线传感网** | 节点电池不可更换，持续全包监听会迅速耗尽簇头电量 | 分层簇头 RL/DRL 抽样监听与路由信任评估（如 Benaddi et al., 2022 [6]） | NSL-KDD / WSN-DS | 准确率 $\approx 98\%\text{--}99\%$，显著延长网络存活轮次 | **收益**：联合优化检测率与节点能耗；**短板**：多数基于 Cooja/NS-3 仿真，缺乏真实射频噪声验证 |
| **2. DQN 及其变体** | 高维不平衡表格流量上的自动化快速分类 | 无环境状态耦合的 DDQN / Duel-DQN（Lopez-Martin et al., *IEEE Access* 2020 [2]） | NSL-KDD、AWID（802.11 无线攻击集） | NSL-KDD 二分类 $F_1 \approx 0.90$（KDDTest+），AWID 准确率 $96.3\%$，$F_1 \approx 0.94$ | **收益**：推理仅需一次前向传播（微秒级），无需环境仿真器；**短板**：少数类（U2R/R2L）召回率仍受样本量限制 |
| **3. 医疗物联网（IoMT / Healthcare）** | 生命体征监护流对延迟与**误报阻断（FPR）**零容忍 | 边缘网关深度 Q 学习与上下文感知过滤（如边缘医疗网 DRL-IDS [1]） | ToN_IoT、CICIDS2017、医疗遥测子集 | 准确率 $>98\%$，重点压降 $\text{FPR} < 1\%$ | **收益**：避免误封心电/输液泵遥测链路；**短板**：合成医疗流量难以覆盖医疗私有协议漏洞 |
| **4. Hybrid 混合架构** | 原始字节/时序流存在空间与长程时间耦合，纯 MLP 提特征弱 | CNN/LSTM/AE 特征提取器 + DQN/A2C 决策头（Alavizadeh et al., 2022 [4]；Kheddar et al. [5]） | UNSW-NB15、CICIDS2017、Bot-IoT | UNSW-NB15 准确率 $\approx 94\%\text{--}98\%$，Bot-IoT 准确率 $>99\%$ | **收益**：自动提取时序多阶段攻击表征；**短板**：LSTM+DQN 内存与端侧延迟显著高于轻量树模型 |
| **5. 其他策略与分布式方法** | 跨子网协同对抗多源僵尸网络与未知漂移 | 分布式多智能体 DQN + 注意力机制（Sethi et al., *IEEE IoTJ* 2020 [3]）及 DDPG/PPO | NSL-KDD、UNSW-NB15 | NSL-KDD 准确率 $97.4\%$，$\text{FPR} \approx 1.6\%$ | **收益**：多节点分摊算力并抵抗单点失效；**短板**：多智能体非平稳收敛慢，跨节点同步耗带宽 |

---

## 3. 代价敏感奖励函数与不平衡流量手算算例

原综述强调评估 IoT IDS 绝不能只看总体准确率（Accuracy），必须同时追踪精确率（Precision）、召回率（Recall）、**漏报率 $\text{FNR} = \frac{\text{FN}}{\text{TP}+\text{FN}} = 1 - \text{Recall}$** 与**误报率 $\text{FPR} = \frac{\text{FP}}{\text{FP}+\text{TN}}$**[1]。在强化学习中，这组权衡直接由单步奖励函数 $r(s_t, a_t, y_t)$ 决定。

### 3.1 为什么对称奖励在 IoT 流量上必然训出“全放行”废模型？

在真实 IoT 子网中，正常心跳与遥测流量占绝大多数。设正常样本先验概率 $p_0 = P(y_t = 0) = 0.99$，攻击样本先验概率 $p_1 = P(y_t = 1) = 0.01$。定义二分类检测动作 $a_t \in \{0\text{ (放行)}, 1\text{ (告警/阻断)}\}$ 的非对称奖励矩阵：

$$r(a_t, y_t) = \begin{cases} +c_{\text{TN}}, & y_t = 0,\; a_t = 0 \quad (\text{正常流正确放行}) \\ +c_{\text{TP}}, & y_t = 1,\; a_t = 1 \quad (\text{攻击流成功拦截}) \\ -c_{\text{FP}}, & y_t = 0,\; a_t = 1 \quad (\text{误报：打断正常业务/白耗电量}) \\ -c_{\text{FN}}, & y_t = 1,\; a_t = 0 \quad (\text{漏报：恶意载荷穿透网关}) \end{cases}$$

对于任意一个误报率为 $\alpha = \text{FPR}$、漏报率为 $\beta = \text{FNR}$（即召回率 $1-\beta$）的策略 $\pi$，其单步期望奖励为：

$$\mathbb{E}[r(\pi)] = p_0 \left[ (1 - \alpha) c_{\text{TN}} - \alpha c_{\text{FP}} \right] + p_1 \left[ (1 - \beta) c_{\text{TP}} - \beta c_{\text{FN}} \right]$$

现在用具体数字算一遍**对称奖励灾难**：
- 若天真地设 $c_{\text{TN}} = c_{\text{TP}} = c_{\text{FP}} = c_{\text{FN}} = 1$：
    1. 考虑一个**彻底躺平的退化策略 $\pi_{\text{lazy}}$**（遇到任何包都无脑放行 $a_t \equiv 0$，此时 $\alpha = 0, \beta = 1$，准确率高达 $99\%$，但 $\text{FNR} = 100\%$）：

        $$\mathbb{E}[r(\pi_{\text{lazy}})] = 0.99 \times (1 \times 1 - 0) + 0.01 \times (0 - 1 \times 1) = +0.9800$$

    2. 再考虑一个**性能相当优秀的真实检测器 $\pi_{\text{good}}$**（召回率 $95\%$ 即 $\beta = 0.05$，误报率仅 $2\%$ 即 $\alpha = 0.02$）：

        $$\mathbb{E}[r(\pi_{\text{good}})] = 0.99 \times (0.98 \times 1 - 0.02 \times 1) + 0.01 \times (0.95 \times 1 - 0.05 \times 1) = 0.9504 + 0.0090 = +0.9594$$

- **结果触目惊心**：$\mathbb{E}[r(\pi_{\text{good}})] = 0.9594 < 0.9800 = \mathbb{E}[r(\pi_{\text{lazy}})]$！只要用对称奖励训练 DQN/PPO，优化器会毫不犹豫地把策略推向“永远不报警”的局部极值点。

### 3.2 漏报惩罚系数的严格设计下界

要让具备检测能力的策略（误报率 $\alpha$，召回率 $1-\beta$）在期望回报上严格优于“无脑全放行”（$\alpha=0, \beta=1$），必须满足 $\mathbb{E}[r(\pi)] > \mathbb{E}[r(\pi_{\text{lazy}})]$，整理得：

$$p_1 (1 - \beta)(c_{\text{TP}} + c_{\text{FN}}) > p_0 \alpha (c_{\text{TN}} + c_{\text{FP}}) \implies \frac{c_{\text{TP}} + c_{\text{FN}}}{c_{\text{TN}} + c_{\text{FP}}} > \frac{p_0}{p_1} \cdot \frac{\alpha}{1 - \beta}$$

代入 $p_0 = 0.99, p_1 = 0.01, \alpha = 0.02, 1-\beta = 0.95$ 且固定 $c_{\text{TN}} = c_{\text{TP}} = c_{\text{FP}} = 1$：

$$1 + c_{\text{FN}} > 99 \times \frac{0.02}{0.95} \times (1 + 1) \approx 4.168 \implies c_{\text{FN}} > 3.17$$

同时，为防止智能体走向另一个极端“无脑全封禁”（$a_t \equiv 1$，即 $\alpha=1, \beta=0$），还须满足 $\mathbb{E}[r(\pi)] > \mathbb{E}[r(\pi_{\text{block\_all}})]$，即 $\frac{c_{\text{TP}} + c_{\text{FN}}}{c_{\text{TN}} + c_{\text{FP}}} < \frac{p_0}{p_1} \cdot \frac{1 - \alpha}{\beta} = 99 \times \frac{0.98}{0.05} = 1940.4$。工程实践中，通常按类别逆频率并叠加业务风险权重设定 $c_{\text{FN}} / c_{\text{FP}} \in [20, 100]$，才能把策略稳定锚定在高召回、低误报的工作点上。

---

## 4. 失效边界与工程落地红线

1. **在线 $\epsilon$-greedy 随机探索不可直接接入生产执行器**：标准 DQN 依赖以概率 $\epsilon$ 随机选择动作来探索未知状态。哪怕把探索率压到极低的 $\epsilon = 0.01$，在一台每秒处理 $10{,}000$ 条流的智慧园区或医疗网关上，智能体每秒也会随机乱拍 $100$ 次动作——在二元阻断空间里意味着**每秒钟随机切断约 $50$ 条完全合法的传感器或医疗监护连接**！因此生产环境严禁直接跑在线随机探索，必须采用：
    - **离线强化学习（Offline RL，如 Conservative Q-Learning）**在历史抓包与数字孪生靶场完成预训练；
    - 上线后置于**影子模式（Shadow Mode）**，仅记录策略建议动作并由安全规则兜底，确认策略分布稳定后再放开限速等可逆软动作（Soft Mitigation）。
2. **经验回放池（Replay Buffer）在边缘节点上的内存账本**：标准 DQN 回放池常存 $N = 10^5\text{--}10^6$ 条转移元组 $(s_t, a_t, r_t, s_{t+1}, d_t)$。以 $d = 64$ 维 FP32 状态向量计，单条元组约 $2 \times 64 \times 4 + 12 = 524\text{ B}$，$10^5$ 条即占约 $52.4\text{ MB}$ RAM——这在树莓派/工业网关（1–4 GB RAM）上尚可承受，但在 Cortex-M 级微控制器（数十至数百 KB SRAM）上完全放不下。MCU 端只能部署固化权重的 INT8 策略前向推理（几 KB 至几十 KB），把训练与回放留在边缘服务器。
3. **奖励黑客（Reward Hacking）与对抗诱导**：若奖励函数中对“CPU 占用/DPI 能耗”惩罚过重，攻击者只需发送中等速率的伪造探测洪泛拉高网关负载，DRL 智能体为了“省电保队列”就会主动关停深度检测进入放行状态。安全关键的硬约束（如核心控制指令白名单校验）必须由确定性状态机执行，绝不能交给奖励函数去软性妥协。

---

## 参考文献

[1] A. Gueriani, H. Kheddar, and A. C. Mazari, "Deep Reinforcement Learning for Intrusion Detection in IoT: A Survey," in *Proc. 2nd International Conference on Electronics, Energy and Measurement (IC2EM)*, IEEE, 2023, doi: 10.1109/IC2EM59347.2023.10419560 (arXiv:2405.20038, 2024).
[2] M. Lopez-Martin, B. Carro, and A. Sanchez-Esguevillas, "Application of Deep Reinforcement Learning to Intrusion Detection for Supervised Problems," *Expert Systems with Applications*, vol. 141, p. 112963, 2020.
[3] K. Sethi, E. Sai Rupesh, R. Kumar, P. Bera, and Y. Venu Madhav, "A Context-Aware Robust Intrusion Detection System: A Reinforcement Learning-Based Approach," *International Journal of Information Security*, vol. 19, pp. 657–678, 2020; see also K. Sethi et al., "Attention-Based Multi-Agent Intrusion Detection Systems Using Reinforcement Learning," *Journal of Information Security and Applications*, vol. 61, p. 102923, 2021.
[4] H. Alavizadeh, H. Alavizadeh, and J. Jang-Jaccard, "Deep Q-Learning Based Reinforcement Learning Approach for Network Intrusion Detection," *Computers*, vol. 11, no. 3, p. 41, 2022.
[5] H. Kheddar, Y. Himeur, and A. I. Awad, "Deep Transfer Learning for Intrusion Detection in Industrial Control Networks: A Comprehensive Review," *Journal of Network and Computer Applications*, vol. 220, p. 103760, 2023.
[6] H. Benaddi, K. Ibrahimi, A. Benslimane, M. Jouhari, and J. Qadir, "Robust Enhancement of Intrusion Detection Systems Using Deep Reinforcement Learning and Stochastic Game," *IEEE Transactions on Vehicular Technology*, vol. 71, no. 10, pp. 11089–11102, 2022.
