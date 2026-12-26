---
schema_version: '1.0'
id: adaptive-digital-twin-fl-slicing-iot
title: 面向 5G IoT 的自适应数字孪生与联邦学习网络切片
layer: 7
content_type: paper_reading
difficulty: advanced
reading_time: 24
prerequisites:
  - digital-twin-iiot
  - network-slicing-iot
  - federated-learning-iot
tags:
  - 工业物联网
  - 数字孪生
  - 网络切片
  - 联邦学习
  - 多智能体强化学习
  - 5G
target_paper:
  title: "Adaptive Digital Twin and Communication-Efficient Federated Learning Network Slicing for 5G-enabled Internet of Things"
  authors:
    - Daniel Ayepah-Mensah
    - Guolin Sun
    - Yu Pang
    - Wei Jiang
  year: 2024
  doi: 10.48550/arXiv.2407.10987
  url: https://arxiv.org/abs/2407.10987
---
# 面向 5G IoT 的自适应数字孪生与联邦学习网络切片

> **目标论文**：D. Ayepah-Mensah, G. Sun, Y. Pang, and W. Jiang, *"Adaptive Digital Twin and Communication-Efficient Federated Learning Network Slicing for 5G-enabled Internet of Things,"* arXiv:2407.10987 [cs.NI], Jun. 2024, doi: `10.48550/arXiv.2407.10987`.

## 1 真实痛点：为什么 5G 工业多切片动态分频谱总在“滞后违约”与“隐私过载”之间两难？

在智能制造园区的同一座 5G 基站（gNodeB）覆盖范围内，无线接入网（RAN）必须同时服务截然不同的工业物联网（IIoT）业务租户：既有吞吐量敏感的高清机器视觉质检切片（速率约束型 Rate-constrained），也有毫秒级排队延迟敏感的 AGV/机械臂控制切片（时延约束型 Delay-constrained），还有周期性批量上报的状态监测切片。物理无线频谱池被划分为固定数量的资源块（Resource Blocks, RBs）动态租赁给各逻辑切片。

传统 RAN 切片编排方案在真实多租户工业现场同时撞上三道瓶颈（论文 Section I）：
1. **单序列时序预测忽略空间信道耦合**：既有预测型切片（如基于 ARIMA 或单通道 LSTM）只把切片总流量当成孤立一维曲线外推，忽略了切片内数百台移动/分布终端与基站之间的空间拓扑与无线信道相关性，遇到车间班次切换或产线联动突发流量时预测峰值严重滞后。
2. **集中式编排的租户隐私与信令风暴**：以 NetShare 为代表的集中式控制器要求每个切片在每个调度时隙把内部活跃设备数、队列到达率与信道增益全量上报给基础设施提供商（InP），既暴露各产线租户的敏感生产节拍，又在大规模连接下造成控制面通信过载。
3. **离散动作 DQN 在连续带宽分配中的收敛震荡**：在多切片分布式部署 Deep Q-Network（MADQN）时，离散化的动作空间难以精细调节频谱配比，且在缺乏未来流量准确预判的情况下，各切片智能体盲目试探会导致高负载下收敛缓慢、QoS 满意度跌破门限。

Ayepah-Mensah 等人提出的 **DT-MAFL（Digital Twin Multi-Agent Federated Learning）** 框架，核心思路是在每个切片本地用**自适应图学习 + 图注意力网络（GAT）**构建无线流量数字孪生体做时空需求超前预测，再以“当前实测需求 + 孪生预测需求”作为状态驱动基于 **DDPG（深度确定性策略梯度）的多智能体联邦强化学习**，在不向 InP 暴露任何原始用户流量与经验回放池的前提下动态调整各切片 RB 配额。

---

## 2 系统模型与核心算法流水线（输入 → 中间变换 → 输出不跳步）

结合原论文 Section II–IV 的完整公式体系，DT-MAFL 将物理 RAN 层、切片数字孪生预测层与联邦强化学习编排层串成如下闭环：

```mermaid
flowchart TB
    subgraph RAN["L1/L2 物理 RAN 共享频谱池 (单 gNodeB, R=500m, f=2GHz)"]
        Pool["10 MHz OFDM 频谱池 (κ = 50 RBs, 180 kHz/RB)<br/>共享给 |M| = 6 个工业 IoT 切片 (每切片 ~100 台设备)"]
        Radio["香农下行速率 r_u 与 M/M/1 排队时延 τ_u = 1/(r_b - λ_u)<br/>统一 Sigmoid 满意度 U_m 与 RB 利用率 Ω_m = w_m / φ_m"]
    end

    subgraph SliceDT["L4/L5 切片本地自适应 GAT 数字孪生 (Section III)"]
        Raw["历史多变量流量张量 d_m ∈ R^(Z×T×V)"]
        CNN["CNN 时空特征提取 → 特征矩阵 B^m"]
        Adj["无先验动态有向图构造 (Eq. 9)<br/>A = ReLU(tanh(β(M^1 (M^2)^T - M^2 (M^1)^T)))"]
        GAT["图注意力交互层 GAT (Eq. 10-11)<br/>α_zv 加权聚合邻居节点信道与流量特征 x'_z"]
        FC["两层全连接预测头 → 下一时隙切片需求预测 d_hat_m"]
    end

    subgraph MAFL["L3/L5/L6 多智能体联邦 DDPG 切片控制 (Section IV)"]
        State["切片本地 MDP 状态 s_m(t) = [d_m(t), d_hat_m(t-1)]"]
        DDPG["本地 DDPG Actor-Critic 连续动作 a_t^m = {w_m}<br/>最大化奖励 R_m^t = Λ·Ω_m^t + μ·U_m (本地迭代 τ 步)"]
        FedAvg["中心 InP 编排器周期聚合 (每 mod(t, τ) = 0 触发)<br/>FedAvg 聚合模型参数 θ ← Σ (|D_m|/|D|) θ_t^(m) (零原始数据出域)"]
    end

    Pool --> Radio
    Radio --> Raw
    Raw --> CNN --> Adj --> GAT --> FC
    FC -->|"预测需求 d_hat_m"| State
    Radio -->|"实测需求 d_m(t) 与奖励反馈"| State
    State --> DDPG
    DDPG -->|"动态调整切片 RB 占比 w_m"| Pool
    DDPG <-->|"仅每 τ 时隙交换模型权重 θ"| FedAvg
```

### 2.1 物理信道与统一 Sigmoid QoS 效用方程（Section II, Eq. 1–7）

设单基站下行 OFDM 系统总可用资源上限为 $\kappa$ 个 RB，共享给切片集合 $\mathcal{M} = \{1, \dots, M\}$，第 $m$ 个切片内连接终端集合为 $\mathcal{U}_m$：
1. **无线信道与可达速率（Eq. 1）**：终端 $u$ 在时隙 $t$ 分得带宽资源 $w_{u,t}^m$、基站发射功率 $p_{u,t}$ 时的香农传输速率为：

    $$
    r_u = w_{u,t}^m \log_2\left(1 + \frac{p_{u,t}\lvert h_{u,t} \rvert^2}{N_0}\right)
    $$

    其中自由空间/郊区路径损耗模型取 $\text{PL}(\text{dB}) = 20\log_{10}(d) + 20\log_{10}(f_{\text{MHz}}) - 27.55$（$d$ 为终端到基站距离，单位 $\text{m}$；$f_{\text{MHz}}$ 为载波频率，单位 $\text{MHz}$），信道系数叠加阴影衰落 $\Theta_u$ 与瑞利快衰落 $g_u$；数据包到达率为 $\lambda_u$ 时的平均系统延迟建模为 $\tau_u = \frac{1}{r_b - \lambda_u}$。
2. **速率与时延统一 Sigmoid 效用函数（Eq. 2–5）**：用陡峭度参数为 $\phi$ 的 Sigmoid 曲线将物理指标映射为 $[0, 1]$ 之间的归一化用户 QoS 满意度：
    - **速率约束切片**（要求 $r_u \ge r_m^{\min}$）：

        $$
        U_u(r_u) = \frac{1}{1 + e^{-\phi(r_u - r_m^{\min})}}
        $$

    - **时延约束切片**（要求 $\tau_u \le \tau_u^{\max}$）：

        $$
        U_u(\tau_u) = \frac{1}{1 + e^{-\phi(\tau_u^{\max} - \tau_u)}}
        $$

    切片总 QoS 效用为 $U_m = \sum_{u \in \mathcal{U}_m} U_u(\cdot)$；设切片已占用的总 RB 数为 $\mathbf{w}_m = \sum_{u \in \mathcal{U}_m} w_{u,t}^m$，切片真实业务需求所需 RB 数为 $\varphi_m$，定义切片资源利用率指标 $\Omega_m = \frac{\mathbf{w}_m}{\varphi_m}$（Eq. 5），优化目标是在 $0 < \mathbf{w}_m \le \kappa$ 约束下联合最大化 $\Omega_m + U_m$（Eq. 7）。

### 2.2 自适应图注意力数字孪生（GAT-DT）预测模块（Section III, Eq. 8–13）

由于无线切片流量序列本身没有现成的固定物理连线图，论文为每个切片独立构建了一个从数据中自适应学习拓扑关系的图数字孪生 $\mathcal{G} = (\mathcal{V}, \mathcal{E})$（共 $N$ 个设备/空间节点）：
- **输入**：切片多维时空历史流量张量 $d_m \in \mathbb{R}^{Z \times T \times V}$（$Z$ 为输入通道数，$T$ 为历史时间步，$V$ 为空间节点维度）。
- **步骤 1（动态非对称邻接矩阵学习，Eq. 9）**：先经 CNN 提取节点时空特征矩阵 $\mathbf{B}^m$，通过可学习嵌入滤波生成动态矩阵 $\mathbf{M}_m^1, \mathbf{M}_m^2$，受多变量图时序网络（MTGNN）启发构造反对称有向邻接矩阵：

    $$
    \mathbf{A} = \operatorname{ReLU}\Big(\tanh\big(\beta(\mathbf{M}_m^1 (\mathbf{M}_m^2)^\top - \mathbf{M}_m^2 (\mathbf{M}_m^1)^\top)\big)\Big)
    $$

    其中饱和率超参数 $\beta$ 控制激活陡峭度；反对称差项 $\mathbf{M}^1(\mathbf{M}^2)^\top - \mathbf{M}^2(\mathbf{M}^1)^\top$ 叠加 $\operatorname{ReLU}$ 截断后，保证了当节点 $z \to v$ 存在单向流量诱导关联时 $A_{zv} > 0$ 而反向边 $A_{vz} = 0$，无需手工预设车间设备连接图。
- **步骤 2（GAT 注意力信道与流量聚合，Eq. 10–11）**：在学到的邻接图邻域 $\mathcal{N}_v$ 上计算节点特征投影 $W^z \mathbf{x}_z \in \mathbb{R}^D$ 之间的注意力权重：

    $$
    \alpha_{zv} = \frac{\exp\left(\operatorname{LeakyReLU}\big(\mathbf{q}^\top [W^z \mathbf{x}_z \,\|\, W^z \mathbf{x}_v]\big)\right)}{\sum_{u \in \mathcal{N}_v} \exp\left(\operatorname{LeakyReLU}\big(\mathbf{q}^\top [W^z \mathbf{x}_u \,\|\, W^z \mathbf{x}_v]\big)\right)}, \qquad \mathbf{x}_z' = \sigma\left(\sum_{v \in \mathcal{N}_z} \alpha_{zv} W^s \mathbf{x}_v\right)
    $$

- **步骤 3（流量需求输出与损失，Eq. 12–13）**：经全连接层输出下一窗口各切片预测需求 $\hat{d}_m$，并按平均绝对误差损失 $\mathcal{L}_{\text{forecast}} = \frac{1}{T}\sum_{t=1}^T \lvert d_m^{(t)} - \hat{d}_m^{(t)} \rvert$ 训练（注：原论文 Section III-C 文字叙述误写为 cross-entropy loss，但其式 (13) 实际给出的数学定义是回归任务的 $L_1$ 平均绝对误差 MAE）。

### 2.3 多智能体联邦 DDPG（DT-MAFL）动态切片控制（Section IV, Algorithm 1）

拿到数字孪生体的超前预测后，每个切片 $m$ 作为独立强化学习智能体运行本地 DDPG：
- **状态（State）**：$s_m(t) = [d_m(t),\ \hat{d}_m(t-1)]$（同时观察当前真实需求与孪生预测趋势）；
- **连续动作（Action）**：$a_t^m = \{w_m\}$，代表当前时隙对该切片带宽分配比例的连续增减调整量；
- **奖励（Reward，Eq. 14）**：$\mathcal{R}_m^t(s,a) = \Lambda \cdot \Omega_m^t(s,a) + \mu \cdot U_m(s,a)$，其中权重 $\Lambda, \mu$ 平衡资源利用率与用户 QoS 满意度；
- **本地迭代与周期联邦聚合（Eq. 15–19）**：各切片在本地经验回放池（大小 $1000$，mini-batch $64$）上更新 Actor 网络 $\pi(\cdot|\theta^\pi)$、Critic 网络 $Q(\cdot|\theta^Q)$ 与软目标网络 $\theta' \leftarrow \nu\theta + (1-\nu)\theta'$；仅当时间步满足 $\bmod(t, \tau) = 0$ 时，各切片才将本地更新后的网络参数 $\theta_t^{(m)}$ 上传至云端/边缘编排器执行样本量加权 FedAvg：

    $$
    \theta \leftarrow \sum_{m \in \mathcal{M}} \frac{\lvert \mathcal{D}_m \rvert}{\lvert \mathcal{D} \rvert}\,\theta_t^{(m)}
    $$

    随后广播回各切片继续下一轮自治推理。

---

## 3 不跳步手算算例：50 RB 基站链路预算、QoS 满意度与联邦通信账本

严格采用原论文 **Section V-A 与 Table II** 给出的 5G 小区仿真参数（小区半径 $R = 500\,\text{m}$，载频 $f = 2\,\text{GHz} = 2000\,\text{MHz}$，系统带宽 $10\,\text{MHz}$ 划分为 $\kappa = 50$ 个 RB，单 RB 带宽 $B_{\text{RB}} = 180\,\text{kHz}$，基站总发射功率 $30\,\text{dBm} = 1000\,\text{mW}$，白噪声功率谱密度 $N_{\text{PSD}} = -174\,\text{dBm/Hz}$，切片数 $M = 6$，每切片 $100$ 台设备，策略网络含 $l = 6$ 个隐藏层、每层 $k = 64$ 个神经元），我们手算走通一次链路分配与信令开销对比：

### 3.1 单 RB 香农容量与突发负载下的 QoS Sigmoid 跳变

1. **路径损耗与单 RB 信噪比（SNR）计算**：
    取距离基站 $d = 250\,\text{m}$ 处的一台工业质检终端，代入论文路径损耗公式：

    $$
    \text{PL}(250\,\text{m}) = 20\log_{10}(250) + 20\log_{10}(2000) - 27.55 = 47.96 + 66.02 - 27.55 = \mathbf{86.43\,\text{dB}}
    $$

    若基站 $30\,\text{dBm}$ 功率均分到 $50$ 个 RB，单 RB 发射功率为 $p_{\text{RB}} = 30 - 10\log_{10}(50) = 30 - 16.99 = 13.01\,\text{dBm}$。计入一次典型阴影与多径衰落余量 $12.0\,\text{dB}$ 后，终端单 RB 接收信号功率为：

    $$
    P_{\text{rx,RB}} = 13.01 - 86.43 - 12.0 = -85.42\,\text{dBm}
    $$

    单 RB（$180\,\text{kHz}$）内的热噪声底功率 $N_0$ 为：

    $$
    N_0 = -174 + 10\log_{10}(180,000) = -174 + 52.55 = -121.45\,\text{dBm}
    $$

    因此单 RB 接收信噪比为 $\text{SNR}_{\text{RB}} = -85.42 - (-121.45) = 36.03\,\text{dB}$（线性比值 $10^{3.603} \approx 4009$），代入式 (1) 得**单 RB 理论香农速率**：

    $$
    r_{\text{RB}} = 0.18\,\text{MHz} \times \log_2(1 + 4009) = 0.18 \times 11.97 = \mathbf{2.155\,\text{Mbps/RB}}
    $$

2. **滞后分配 vs 数字孪生超前分配的效用差**：
    设切片 1 为车间视觉质检切片，当前活跃并发终端共要求最低总保障速率 $R_1^{\min} = 21.55\,\text{Mbps}$（即真实需求恰好需要 $\varphi_1 = \frac{21.55}{2.155} = 10\,\text{RBs}$；等价单活跃流最低速率门槛 $r_1^{\min} = 2.155\,\text{Mbps}$，设陡峭度 $\phi = 3.0\,\text{Mbps}^{-1}$）：
    - **无数字孪生预测的反应式切片**：上一时隙该切片处于空闲态仅持有 $\mathbf{w}_1 = 6\,\text{RBs}$（每流仅分得 $1.293\,\text{Mbps}$）。突发质检图像到达当拍，单用户满意度跌至：

        $$
        U_u^{\text{lag}} = \frac{1}{1 + e^{-3.0 \times (1.293 - 2.155)}} = \frac{1}{1 + e^{2.586}} = \frac{1}{1 + 13.28} = \mathbf{0.070}\quad(\text{严重违约})
        $$

    - **DT-MAFL 超前预测预留**：GAT-DT 根据上游工位传感器触发的时空图关联，提前一拍预测出 $\hat{\varphi}_1 = 10.5\,\text{RBs}$，DDPG 提前将该切片配额上调至 $\mathbf{w}_1 = 11\,\text{RBs}$（每流分得 $2.371\,\text{Mbps}$，切片 RB 利用率 $\Omega_1 = 10/11 \approx 0.909$），单用户满意度回升至：

        $$
        U_u^{\text{DT}} = \frac{1}{1 + e^{-3.0 \times (2.371 - 2.155)}} = \frac{1}{1 + e^{-0.648}} = \frac{1}{1 + 0.523} = \mathbf{0.657}
        $$

        在防止过量闲置频谱的同时避免了突发帧排队丢包。

### 3.2 控制面通信开销账本（集中式逐时隙上报 vs 周期联邦聚合）

- **网络权重体积**：按论文 $l = 6$ 个隐藏层、每层 $k = 64$ 神经元的 MLP 结构（复杂度 $\mathcal{O}(l k^2)$），相邻隐藏层间连接权重加偏置约为 $5 \times (64 \times 64 + 64) \approx 20,800$ 个浮点数；即便算上输入输出层与 Actor + Critic 双网络，单切片待聚合参数总量约为 $4.2 \times 10^4$ 个 `float32` $\approx \mathbf{168\,\text{KB}}$（若采用 FP16 梯度压缩则仅 $84\,\text{KB}$）。
- **与集中式时隙遥测对比**：若 RAN 切片动态重配置步长为 $100\,\text{ms}$（每秒 10 次），集中式编排器需要 6 个切片共 $600$ 台终端持续上报细粒度队列长度、流量矩阵与 CSI 测量报告，不仅每秒持续消耗控制面带宽，而且 100% 暴露租户全天生产负荷曲线；而 DT-MAFL 在完成收敛后本地推理**零跨切片通信**，在线微调期若设聚合周期 $\tau = 100$ 步（每 $10\,\text{s}$ 聚合一次），6 个切片平均每秒上行聚合流量仅 $\frac{6 \times 168\,\text{KB}}{10\,\text{s}} \approx \mathbf{100.8\,\text{KB/s}}$，且原始业务统计量完全不出切片本地控制域。

---

## 4 原论文基准对比与实验结论核实

原论文 Section V 在单基站 6 切片、每切片平均 100 用户的 TensorFlow 2.0 仿真环境中完成了三组核心对照实验（注：阅读原文时需留意一处作者笔误——正文 Section V-A 写明 Actor-Critic 折扣因子 $\gamma = 0.95$，而 Table II 汇总表中误印为 `Discount factor: 0.5`，复现实验时应以常规连续控制收敛区间 $\gamma = 0.95$ 为准）：

1. **切片流量预测精度对比（Section V-B, Fig. 2：GAT-DT vs LSTM vs ARIMA）**：
    - 在基站切片平均负载（单位 $\text{Mbps}$）波动跟踪与均方根误差（RMSE）评测中，**ARIMA** 呈现近线性发散且随样本增长严重失真，无法跟踪非平稳波峰；**单序列纯 LSTM** 虽能捕捉粗糙趋势但波峰幅值滞后；**GAT-DT** 通过动态图注意力编码切片内终端间的空间相关性，取得了三者中最低的预测 RMSE，紧贴真实负载包络。
2. **训练收敛速度与稳定性（Section V-C, Fig. 3：DT-MAFL vs FL vs MADQN）**：
    - **无数字孪生预测的纯联邦切片（FL）**虽然收敛速度尚可，但因状态向量缺少未来需求前瞻 $\hat{d}_m$，奖励曲线上下剧烈震荡；**纯分布式 MADQN** 受限于离散动作空间与跨智能体非平稳环境，收敛最慢且稳态累积奖励低于 DT-MAFL；**DT-MAFL** 取得了最高稳态累积奖励与最低 Critic 损失。
3. **高密度用户扩展下的资源利用率与 QoS 满意度（Section V-D, Fig. 4：叠加集中式 NetShare 基线）**：
    - 随着单切片并发 IoT 终端数量逐步增加，静态/无学习能力的 **NetShare** 最先跌破切片 QoS 满意度门限；**FL** 与 **MADQN** 的满意度在高负载区间也迅速滑落至门限以下；唯有 **DT-MAFL** 借助超前流量预测在高用户密度下同时维持了最高的 RB 资源利用率与达标的 QoS 满意度。

---

## 5 放进 IoT 全栈：工程落地边界与 L6 安全降级补充

将这篇论文放回真实 3GPP / O-RAN 工业专网架构中审视，直接照搬论文公式上线会遇到三个必须补齐的工程缺口：

1. **独立动作加总超售物理 RB 池的硬约束裁剪（L2/L3 编排保护）**：
    在原论文 Section IV-A 中，每个切片本地 DDPG 独立输出自身带宽增减百分比动作 $a_t^m = \{w_m\}$，而优化约束式 (7) 要求单基站分配的总 RB 数不能超过物理上限 $\kappa = 50$。当车间多个切片同时遭遇产线异常告警爆发、各自本地 Actor 同时输出正的扩容请求时，就会出现 $\sum_{m=1}^M \mathbf{w}_m > \kappa$ 的物理频谱超售冲突！
    - **工程修补（O-RAN Near-RT RIC xApp 硬裁决层）**：在基站侧 MAC 调度器与切片代理之间必须插入确定性**带优先级单纯形投影层（Priority-Weighted Simplex Projection）**与**保底配额（SLA Guaranteed PRBs）**：先无条件锁定 URLLC 控制切片的最低硬保底 RB（例如固定保底 $8\,\text{RBs}$ 不可被任何 AI 策略剥夺），再对剩余共享池按请求权重归一化裁剪；一旦联邦训练或孪生预测进程超时（O-RAN Near-RT RIC 控制环要求 $10\,\text{ms}\text{--}1\,\text{s}$），立即回退至基于 3GPP TS 28.552 RRM Policy Ratio 的静态预留配额状态机。
2. **异构切片高度 Non-IID 引发的 FedAvg 策略抹平（原论文 Section VI 自陈局限）**：
    URLLC 工业控制切片（小包、极低延迟阈值 $\tau^{\max}$）与 eMBB 视觉切片（大吞吐、高 $r^{\min}$）的状态分布和最优策略曲面截然不同（强烈非独立同分布 Non-IID）。原论文式 (19) 直接把所有异构切片的 Actor-Critic 全网权重做简单加权平均 FedAvg，容易导致全局策略“两边不讨好”。工业部署应仅在**同类业务切片簇内**做联邦聚合，或按论文未来工作建议改为**个性化联邦学习 / 策略蒸馏（Policy Distillation）**（共享底层时空状态编码器，各切片保留私有动作头）。
3. **联邦模型投毒与梯度反演风险（L6 安全边界）**：
    联邦学习虽避免了明文上传流量序列，但恶意或被入侵的租户切片可通过上传放大的虚假梯度（Byzantine Model Poisoning）诱导全局 Actor 策略压制其他切片配额。InP 聚合服务器必须部署梯度 $L_2$ 范数裁剪、坐标中位数/Krum 拜占庭鲁棒聚合，并对下发策略执行动作边界沙箱校验。

---

## 参考文献

[1] D. Ayepah-Mensah, G. Sun, Y. Pang, and W. Jiang, "Adaptive Digital Twin and Communication-Efficient Federated Learning Network Slicing for 5G-enabled Internet of Things," *arXiv preprint arXiv:2407.10987*, Jun. 2024.

[2] Z. Wu, S. Pan, G. Long, J. Jiang, X. Chang, and C. Zhang, "Connecting the Dots: Multivariate Time Series Forecasting with Graph Neural Networks," in *Proc. 26th ACM SIGKDD Int. Conf. Knowledge Discovery & Data Mining (KDD)*, Aug. 2020, pp. 753–763.

[3] P. Veličković, G. Cucurull, A. Casanova, A. Romero, P. Liò, and Y. Bengio, "Graph Attention Networks," in *Proc. Int. Conf. Learning Representations (ICLR)*, Vancouver, BC, Canada, Apr. 2018.

[4] Q. Liu, T. Han, N. Zhang, and Y. Wang, "DeepSlicing: Deep Reinforcement Learning Assisted Resource Allocation for Network Slicing," in *Proc. IEEE Global Communications Conference (GLOBECOM)*, Dec. 2020, pp. 1–6.

[5] R. Kokku, R. Mahindra, H. Zhang, and S. Rangarajan, "NVS: A Substrate for Virtualizing Wireless Resources in Cellular Networks," *IEEE/ACM Transactions on Networking*, vol. 20, no. 5, pp. 1333–1346, Oct. 2012.
