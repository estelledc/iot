---
schema_version: '1.0'
id: distributed-swarm-learning-edge-iot
title: 面向边缘 IoT 的分布式群体学习
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 22
prerequisites:
  - federated-learning-iot
  - async-federated-learning
  - reinforcement-learning-edge
tags:
  - Swarm Learning
  - 边缘学习
  - 联邦学习
  - 群体智能
  - 无线边缘
  - IoT
target_paper:
  title: "Distributed Swarm Learning for Edge Internet of Things"
  authors:
    - Yue Wang
    - Zhi Tian
    - FXin Fan
    - Zhipeng Cai
    - Cameron Nowzari
    - Kai Zeng
  year: 2024
  doi: 10.48550/arXiv.2403.20188
  url: https://arxiv.org/abs/2403.20188
---
# 面向边缘 IoT 的分布式群体学习

## 1. 中心参数服务器（PS）在无线边缘 IoT 中的三重死穴

标准联邦学习（FedAvg）[5] 虽然让原始数据留在了终端，但它的网络拓扑仍然是**强中心化的星型架构**：每一轮所有被选设备都必须把模型发给同一台中心参数服务器（Parameter Server），再由它广播回全网。在野外无人机巡检编队、地下矿井无基站自组网（Ad-hoc Mesh）、跨主体多机构边缘协作等场景下，中心服务器直接成为系统的单点死穴[1, 2]：

1. **上行汇聚拥塞（Incast Bottleneck）**：设网络规模为 $N$ 台节点、模型字节数为 $M$，中心节点单轮出入流量高达 $\mathcal{O}(N \cdot M)$，随设备规模线性饱和，而远端边缘设备之间明明有高带宽近场直连（Wi-Fi Direct / Sub-GHz D2D）却闲置不用。
2. **广域回传断连即停摆（Single Point of Failure）**：灾区应急传感网或海上浮标群一旦与云端回传链路（Backhaul）中断，哪怕现场节点间局域连通完好，星型 FL 也会完全冻结。
3. **跨主体信任僵局**：多家竞争车企、医院或工厂联合建模时，没有任何一方愿意让竞争对手或单一第三方掌握全局模型调度与聚合控制权[2]。

Wang 等人在 `arXiv:2403.20188`（2024，系其团队边缘群体学习框架系列综述与架构研究，与前序文稿 `arXiv:2210.16705` 同脉络）[1] 中系统阐述了**面向边缘物联网的分布式群体学习（Distributed Swarm Learning, DSL）**：将去中心化分布式优化、受自然界鸟群/鱼群启发的**生物群体智能（Swarm Intelligence 局部自组织交互）**以及**无线边缘物理层信号处理**融为一体；若再对照 Warnat-Herresthal 等人在 *Nature* 2021 提出的**许可链群体学习（Swarm Learning, SL）**[2]，共同构成了“去中心参数服务器”的两条核心工程实现路线。

---

## 2. 去中心化边缘群体学习的两大核心机制

### 2.1 路线一：纯 P2P / Gossip 邻域拓扑共识混合（无任何主节点）

在完全没有中心与选主机制的无线多跳自组网中，将 $N$ 台边缘节点建模为无向（或时变有向）连通图 $\mathcal{G} = (\mathcal{V}, \mathcal{E})$，$|\mathcal{V}| = N$。节点 $i$ 只能通过短距无线电与一跳通信半径内的直接邻居集合 $\mathcal{N}(i) = \{j \mid (i, j) \in \mathcal{E}\}$ 交换消息[1, 3]。

**输入 → 本地更新 → 邻域权重混合输出（D-PSGD / Consensus-based DSL）**：

1. **输入状态**：第 $t$ 轮开始时，每台节点 $i$ 各自持有一份本地模型副本 $w_i^{(t)} \in \mathbb{R}^d$（不同节点的模型在未收敛前并不完全相等！），以及由局部拓扑决定的**双随机混合矩阵（Doubly Stochastic Mixing Matrix）** $P = [P_{ij}] \in [0, 1]^{N \times N}$，满足行和与列和均为 $1$（$P \mathbf{1} = \mathbf{1},\, \mathbf{1}^\top P = \mathbf{1}^\top$），且仅当 $j \in \mathcal{N}(i) \cup \{i\}$ 时 $P_{ij} > 0$。无需全局拓扑知识，两邻居只需交换各自的连接度数 $\deg(i) = |\mathcal{N}(i)|$，即可按 **Metropolis-Hastings 准则**在本地算出对称双随机权重：

$$
P_{ij} = \begin{cases} \dfrac{1}{1 + \max\big(\deg(i),\, \deg(j)\big)}, & j \in \mathcal{N}(i) \\[8pt] 1 - \displaystyle\sum_{m \in \mathcal{N}(i)} P_{im}, & j = i \\[8pt] 0, & \text{其他（非邻居不通信）} \end{cases}
$$

2. **本地随机梯度步（或群体粒子更新）**：节点 $i$ 在私有传感数据上执行一步（或 $Q$ 步）梯度下降，得到中间模型：

$$
w_i^{(t, \text{local})} = w_i^{(t)} - \eta \, g_i\big(w_i^{(t)}\big)
$$

（在不可微的阵列波束赋形、无人机编队位置控制等非梯度边缘任务中，Wang et al.[1] 引入生物群体智能的**共识优化 CBO / 粒子群速度更新**替代梯度项，按局部适应度引导参数向邻域最优位置漂移。）
3. **一跳广播与邻域加权共识**：节点 $i$ 向一跳无线信道广播 $w_i^{(t, \text{local})}$（无线广播介质下发 1 次即可被所有一跳邻居同时监听接收！），并按混合权重合并邻居参数输出 $w_i^{(t+1)}$：

$$
w_i^{(t+1)} = \sum_{j \in \mathcal{N}(i) \cup \{i\}} P_{ij} \, w_j^{(t, \text{local})}
$$

#### 谱隙（Spectral Gap）$1 - \lvert\lambda_2(P)\rvert$ 如何决定收敛快慢？

没有中心服务器汇总，节点 $1$ 学到的故障特征要花多少轮才能传到远端的节点 $N$？答案完全由混合矩阵 $P$ 的**谱隙**决定[3, 4]！

将对称双随机矩阵 $P$ 的特征值按绝对值降序排列：$1 = \lambda_1(P) > \lvert\lambda_2(P)\rvert \ge \dots \ge |\lambda_N(P)|$，定义**谱隙（Spectral Gap）**为：

$$
\rho \triangleq 1 - \lvert\lambda_2(P)\rvert \in (0, 1]
$$

将全体 $N$ 台节点的参数拼成矩阵 $W^{(t)} = [w_1^{(t)}, \dots, w_N^{(t)}]^\top \in \mathbb{R}^{N \times d}$，群体平均模型为 $\bar{w}^{(t)} = \frac{1}{N}\sum_{i=1}^N w_i^{(t)}$。每做一次无梯度纯共识混合 $W \leftarrow P W$，各节点偏离群体均值的**共识分歧误差（Consensus Disagreement）**严格按 $(1 - \rho)$ 指数衰减：

$$
\big\| W^{(t)} - \mathbf{1}(\bar{w}^{(t)})^\top \big\|_F \le (1 - \rho)^t \big\| W^{(0)} - \mathbf{1}(\bar{w}^{(0)})^\top \big\|_F
$$

在非凸 $L$-光滑且节点间异构梯度方差为 $\sigma_{\text{het}}^2$ 的条件下，去中心化 SGD（Lian et al., NeurIPS 2017; Koloskova et al., ICML 2020）[3, 4] 的收敛界包含一项正比于 $\frac{\sigma_{\text{het}}^2}{\rho^2 T}$ 的拓扑拖累项：
- **谱隙 $\rho$ 越小（图越稀疏细长）**，信息在网络中扩散混合的特征时间 $\tau_{\text{mix}} = \Theta(1 / \rho)$ 越长，Non-IID 局部漂移在尚未与远端节点中和前就被反复放大，所需通信轮数按 **$\Theta(1/\rho^2)$** 激增！

### 2.2 路线二：许可区块链轻共识 + 动态轮换选主（Warnat-Herresthal *Nature* 2021）

当跨厂区或跨医院边缘服务器通过互联网 IP 互联（任意两点均可直连，但互不信任且拒绝固定中心）时，Warnat-Herresthal 等人提出的 **Swarm Learning (SL)**[2] 采用**控制面与数据面彻底分离**的工程架构：

- **控制面（轻量许可区块链智能合约）**：**严禁把几十 MB 的神经网络权重写进区块链账本**！以太坊/Hyperledger 许可链智能合约只负责三件事：(a) 成员身份证书准入注册；(b) 每轮通过智能合约确定性算法在当前已达标的在线边缘节点中**动态选举一台临时聚合主节点（Temporary Epoch Leader）**；(c) 写入新全局模型权重的 $32\text{ Bytes}$ SHA-256 哈希指纹与轮次审计日志。
- **数据面（P2P 加密参数合并）**：非主节点通过点对点加密通道将本地参数发给当轮临时 Leader 执行加权平均（或中位数鲁棒合并），随后各节点下载合并结果并对照链上哈希校验完整性；下一轮智能合约自动将 Leader 轮换给其他节点。该方案在白血病、结核病、COVID-19 与胸部 X 光四大跨站点临床队列（*Nature* 2021）[2] 上消除了单点中心服务器，同时取得与集中式训练相当的诊断分类性能。

### 2.3 路线三：无线物理层空中计算（Over-the-Air Computation, AirComp）融合

针对无线频谱稀缺问题，Wang 等人[1] 强调在无线边缘 DSL 中利用电磁波叠加物理特性：若一跳邻域内的 $|\mathcal{N}(i)|$ 个邻居采用传统正交频分/时分（OFDMA/TDMA）轮流发梯度，信道资源与延迟随邻居数线性增长；而 **AirComp** 让邻居在同一时频块同时发射经信道预均衡（发射缩放 $p_j = b / h_{ij}$ 抵消复信道衰落 $h_{ij}$）的模拟调制梯度信号，接收天线在射频前端直接收到电磁波物理叠加值 $\sum_{j \in \mathcal{N}(i)} h_{ij} p_j \Delta w_j + z_i = b \sum_{j} \Delta w_j + z_i$，将单跳邻域聚合的空中接口耗时压至 $\mathcal{O}(1)$。

---

## 3. 最小可跟手算算例：32 节点无线边缘拓扑的谱隙、通信字节与轻共识开销账本

**场景设定**：$N = 32$ 台工业巡检/路侧边缘设备协同训练一个参数量 $d = 10^6$（FP32 体积 **$4.0\text{ MB}$**）的异常检测模型。定量对比四种组网方式的**单点峰值带宽瓶颈**、**谱隙与共识扩散轮数**以及**协调开销**：

| 组网架构 | 单节点邻居度数 $k$ | 任意单节点单轮峰值收/发流量 | 混合矩阵谱隙 $\rho = 1 - \lvert\lambda_2(P)\rvert$ | 共识误差衰减 $100\times$ 所需混合步数 $\lceil \frac{\ln 100}{\rho} \rceil$ | 核心工程瓶颈 |
| --- | --- | --- | --- | --- | --- |
| **1. 星型 FedAvg** | 中心度 $32$，终端度 $1$ | **中心节点收 $128\text{ MB}$ + 发 $128\text{ MB}$**；终端各收发 $4\text{ MB}$ | 等效 $\rho = 1.00$（单轮全局一致） | **$1$ 步** | 中心 $256\text{ MB}$/轮汇聚拥塞；中心断连全网瘫痪 |
| **2. 一维环状 Gossip（Ring）** | $k = 2$（仅连左右相邻节点，$P_{ii}=P_{i,i\pm 1}=\frac{1}{3}$） | 单节点无线广播发 **$4\text{ MB}$**，收左右 2 份共 **$8\text{ MB}$**（无任何热点！） | $\lambda_2 = \frac{1}{3} + \frac{2}{3}\cos\frac{2\pi}{32} \approx 0.9872 \implies \rho = \mathbf{0.0128}$ | **$\lceil 4.605 / 0.0128 \rceil = \mathbf{360\text{ 步}}$** | 沿管道/隧道链式拓扑信息扩散极慢，Non-IID 下要多训数倍轮次 |
| **3. 4-正则小世界 Mesh Gossip** | $k = 4$（左右邻居 + 2 条跨区远跳无线链路） | 单节点无线广播发 **$4\text{ MB}$**，收 4 份共 **$16\text{ MB}$** | 随机弦打断长路径，$\rho \approx \mathbf{0.280}$ | **$\lceil 4.605 / 0.280 \rceil = \mathbf{17\text{ 步}}$** | 仅多听 2 个邻居，混合轮数缩短 **$21.2\times$**，彻底消除中心单点 |
| **4. 许可链 Swarm Learning**（IBFT 共识） | 逻辑全连接（每轮动态选 1 台 Leader） | 当轮临时 Leader 收 **$124\text{ MB}$**；控制面链共识全网仅 **$\approx 512\text{ KB}$** | 等效 $\rho = 1.00$（每轮精确全局归并） | **$1$ 步** | 适合 $N \le 50$ 高带宽站点；$N = 1,000$ 时 $O(N^2)$ 共识与临时主节点汇聚双双过载 |

**手算核验细节**：
- 为什么环状拓扑在 $N=32$ 时谱隙只有 $0.0128$？循环三对角矩阵 $P$（主对角与次对角均为 $1/3$）的第二大特征值精确闭式解为 $\lambda_2(P) = \frac{1}{3} + \frac{2}{3}\cos(2\pi / N)$。由泰勒展开 $\cos(2\pi/N) \approx 1 - \frac{2\pi^2}{N^2}$，得 $\rho \approx \frac{4\pi^2}{3 N^2} = \Theta(1 / N^2)$！一旦沿高速公路或矿道串联的边缘节点扩到 $N = 100$，谱隙暴跌至 $\rho \approx 0.0013$，**纯局部邻域 Gossip 混合需要超过 3,500 轮才能把首尾特征对齐**——此时必须在物理拓扑上引入跨区网关骨干弦（Hierarchical / Small-World Overlay）把谱隙拉回 $\Theta(1)$！
- 为什么许可链轻共识在 $N = 32$ 时链开销极低？链上交易只含模型 SHA-256 哈希（$32\text{ B}$）、节点 ECDSA 签名（$64\text{ B}$）与轮次元数据，单笔区块头与状态约 $0.5\text{ KB}$；采用无挖矿的联盟链拜占庭容错共识（如 IBFT，消息复杂度 $O(N^2)$），单轮全网链协调总流量仅 $32^2 \times 0.5\text{ KB} = \mathbf{512\text{ KB}}$，仅占单台节点模型体积（$4\text{ MB}$）的 $12.5\%$。

---

## 4. 真实失效边界：异步丢包非对称性与局部拜占庭容错死线

1. **单向无线丢包破坏双随机性（均值偏置发散）**：对称双随机混合 $P \mathbf{1} = \mathbf{1}, \mathbf{1}^\top P = \mathbf{1}^\top$ 要求节点 $i \to j$ 和 $j \to i$ 的数据包双向可靠送达。在真实非对称无线干扰下，单向丢包使实际生效的混合矩阵只剩行随机或列随机，群体平均值 $\frac{1}{N}\sum_i w_i^{(t)}$ 不再守恒，模型会向发射功率大、出度高的节点严重偏置！**工程硬对策**：在有向丢包无线网中必须改用 **Stochastic Gradient Push（Push-Sum 协议）**[6]——每台节点额外维护一个初始为 $1$ 的标量质量权重 $s_i^{(t)}$，跟随模型参数按同一列随机出度比例发送，并在本地用去偏比值 $z_i^{(t)} = w_i^{(t)} / s_i^{(t)}$ 计算梯度。
2. **稀疏拓扑上的拜占庭投毒死线（$k \ge 2f + 1$ 刚性门槛）**：在无中心 P2P Gossip 网络中，节点 $i$ 只能看到自己 $k = |\mathcal{N}(i)|$ 个一跳邻居发来的参数。若邻域内潜伏了 $f$ 个被物理攻破的拜占庭恶意节点，即便节点 $i$ 采用逐维截尾均值（Coordinate-wise Trimmed Mean / BRIDGE）[7] 在每个维度剔除最大 $f$ 个与最小 $f$ 个邻居值，图拓扑也必须满足**局部邻居度数 $k \ge 2f + 1$（且全图满足 $(2f+1)$-鲁棒连通度）**！这意味着在度 $k = 2$ 的链状/环状传感网中，**只要混入 $f = 1$ 个恶意节点（$2 < 2\times 1 + 1 = 3$），任何纯局部无中心聚合算法在数学上都不可能区分良性邻居与投毒邻居**。
3. **AirComp 的亚微秒同步枷锁**：`arXiv:2403.20188`[1] 展望的空中模拟叠加计算（AirComp）要求所有并发发射终端在射频载波上实现严格的时间同步与载波频偏（CFO）相位对齐；在采用廉价石英晶振（频偏数十 ppm）或高速移动存在多普勒频移的低成本 IoT 终端上，相位失配会直接把模拟梯度相加变成相消干涉噪声，目前仍局限于具备精密信标同步的专用基站/无人机试验床。

## 参考文献

[1] Y. Wang, Z. Tian, X. Fan, Z. Cai, C. Nowzari, and K. Zeng, "Distributed Swarm Learning for Edge Internet of Things," *arXiv preprint arXiv:2403.20188* (see also IEEE Communications Magazine / *arXiv:2210.16705*), 2024.

[2] S. Warnat-Herresthal et al., "Swarm Learning for decentralized and confidential clinical machine learning," *Nature*, vol. 594, no. 7862, pp. 265–270, 2021.

[3] X. Lian, C. Zhang, H. Zhang, C.-J. Hsieh, W. Zhang, and J. Liu, "Can Decentralized Algorithms Outperform Centralized Algorithms? A Case Study for Decentralized Parallel Stochastic Gradient Descent," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, pp. 5330–5340, 2017.

[4] A. Koloskova, N. Loizou, S. Boreiri, M. Jaggi, and S. Stich, "A Unified Theory of Decentralized SGD with Changing Topology and Local Updates," in *Proc. 37th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 119, pp. 5381–5393, 2020.

[5] H. B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. Agüera y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. 20th Int. Conf. Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 54, pp. 1273–1282, 2017.

[6] M. Assran, N. Loizou, N. Ballas, and M. Rabbat, "Stochastic Gradient Push for Distributed Deep Learning," in *Proc. 36th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 97, pp. 344–353, 2019.

[7] C. Fang, Z. Yang, and W. U. Bajwa, "BRIDGE: Byzantine-Resilient Decentralized Gradient Descent," *IEEE Transactions on Signal and Information Processing over Networks*, vol. 8, pp. 610–626, 2022.
