---
schema_version: '1.0'
id: federated-learning-iot
title: 联邦学习与物联网：隐私保护下的分布式智能
layer: 5
content_type: survey
difficulty: advanced
reading_time: 28
prerequisites:
  - async-federated-learning
  - privacy-computing-tee-fl
tags:
  - 联邦学习
  - FedAvg
  - Non-IID
  - 个性化FL
  - FedGPA
  - 隐私保护
  - 边缘训练
  - IoT
---
# 联邦学习与物联网：隐私保护下的分布式智能

## 1. 为什么物联网训练不能把数据全传上云

在集中式机器学习里，所有传感器数据先汇总到云端对象存储，再由 GPU 集群随机洗牌（Shuffle）后训练。这套流程在工业物联网（IIoT）、智慧医疗与智能楼宇现场会直接撞上三堵硬墙：

1. **上行带宽与流量账本算不过来**：以一座部署 1,000 台三相电机振动监测节点的工厂为例，每个节点搭载三轴 MEMS 加速度计，采样率 $f_s = 10\text{ kHz}$、16-bit 量化，单节点每秒产生 $3 \times 10000 \times 2\text{ B} = 60\text{ KB}$ 原始波形，每天 $5.18\text{ GB}$；1,000 台节点全量回传每天需消耗 **$5.18\text{ TB}$** 上行流量，直接压垮工厂 4G/专线回传网关。相反，若在边缘网关训练一个参数量 $d = 5 \times 10^5$（FP32 体积恰好 $2.0\text{ MB}$）的一维卷积故障分类器，每轮只需传输 $2.0\text{ MB}$ 参数更新，数据量相差三个数量级以上。
2. **合规与商业机密边界**：产线良率曲线、医院多中心影像、家庭摄像头与智能电表负荷曲线涉及 GDPR、《个人信息保护法》及企业核心工艺参数，原始样本在法律与商业上严禁出域。
3. **现场分布持续异构**：各地传感器所处温湿度、机械安装刚度与背景噪声各不相同，云端单一静态数据集无法覆盖长尾工况。

**联邦学习（Federated Learning, FL）** 的核心机制是**原始数据留在设备本地，设备用本地数据计算模型更新，中心服务器（或对等网络）仅聚合参数增量**[1]。但把训练推向高度异构的 IoT 终端后，系统立刻面临四大硬约束：**统计异构（Non-IID）引起的客户端漂移**、**弱网低带宽与掉线（Stragglers）**、**MCU 到边缘 GPU 跨越数个量级的算力内存悬殊**，以及**明文梯度反演与恶意节点投毒**[6, 12]。

---

## 2. 全局优化目标与 IoT Non-IID 分布分类

设系统共有 $K$ 台物联网终端（或边缘网关），第 $k$ 台设备持有本地私有数据集 $\mathcal{P}_k$，样本数为 $n_k = |\mathcal{P}_k|$，全体设备总样本数为 $n = \sum_{k=1}^{K} n_k$。联邦学习求解的全局经验风险最小化目标为[1]：

$$
\min_{w \in \mathbb{R}^d} F(w) = \sum_{k=1}^{K} \frac{n_k}{n} F_k(w), \quad \text{其中 } F_k(w) = \frac{1}{n_k} \sum_{i \in \mathcal{P}_k} \ell(x_i, y_i; w)
$$

式中各符号的物理与计算图意义：

- $w \in \mathbb{R}^d$：待协同训练的 $d$ 维全局模型权重向量；
- $\ell(x_i, y_i; w)$：单条传感器样本 $(x_i, y_i)$ 在权重 $w$ 下的损失（如交叉熵）；
- $F_k(w)$：第 $k$ 台设备上的本地平均经验损失；
- $\frac{n_k}{n}$：按设备本地样本量占比分配的聚合权重，确保总目标等价于全量样本池上的无偏经验风险。

当所有样本被均匀随机分发给各设备时，任意设备的期望梯度等于全局梯度 $\mathbb{E}_{\mathcal{P}_k}[\nabla F_k(w)] = \nabla F(w)$，即独立同分布（IID）。而在真实 IoT 部署中，各设备的联合分布 $P_k(X, Y) = P_k(Y \mid X) P_k(X) = P_k(X \mid Y) P_k(Y)$ 几乎必然违背 IID 假设[12]：

| Non-IID 类型 | 概率分布违背项 | 真实 IoT 现场表现 | 对参数聚合的直接破坏 |
| --- | --- | --- | --- |
| **标签分布偏斜** | $P_k(Y) \neq P_j(Y)$，$P(X \mid Y)$ 相同 | 95% 产线电机常年只有“正常”样本，仅少数老化机台含“外圈裂纹”样本 | 本地分类头对缺失类别权重持续负向抑制，平均后少数类召回率崩塌 |
| **特征分布偏斜（协变量偏移）** | $P_k(X) \neq P_j(X)$，$P(Y \mid X)$ 相同 | 同款加速度计在刚性螺栓安装与磁吸安装下的高频共振峰幅值不同 | 批归一化（BN）层的均值与方差统计量混叠失真 |
| **概念偏移（条件概率偏移）** | $P_k(Y \mid X) \neq P_j(Y \mid X)$ | 同一室内温度 $24^\circ\text{C}$ 在北方冬季算偏热、在南方夏季算偏冷 | 全局不存在能同时让所有设备损失最小的单一参数 $w^*$ |
| **样本数量偏斜** | $n_k \gg n_j$ | 常驻市电摄像头每天产数万帧，能量采集传感器每天仅上报几十条 | 若按等权平均偏向小样本噪声节点；按 $n_k/n$ 加权则长尾小节点特征被淹没 |

---

## 3. 抗 Non-IID 核心算法演进：从 FedAvg 到 FedProx、SCAFFOLD 与 FedBN

### 3.1 FedAvg 的客户端漂移根源

在 **FedAvg**[1]（详细推导与通信账本见 [FedAvg 算法深度剖析](federated-averaging-deep-dive.md)）中，每轮服务器随机抽取比例为 $C$ 的活跃客户端集合 $\mathcal{S}_t$，下发当前全局权重 $w^t \in \mathbb{R}^d$。客户端 $k \in \mathcal{S}_t$ 在本地跑 $E$ 个 epoch（小批量大小 $B$，共 $u_k = E \lceil n_k / B \rceil$ 步本地 SGD）得到 $w_k^{(t, u_k)}$，服务器按样本数加权聚合：

$$
w^{t+1} = \sum_{k \in \mathcal{S}_t} \frac{n_k}{\sum_{j \in \mathcal{S}_t} n_j} w_k^{(t, u_k)}
$$

当 $E$ 较大且数据强 Non-IID 时，客户端 $k$ 经过多步本地梯度下降后会逼近其**私有局部最优点** $w_k^* = \arg\min_w F_k(w)$，而非全局最优点 $w^* = \arg\min_w F(w)$。各客户端更新方向相互拉扯，产生**客户端漂移（Client Drift）**，导致全局收敛停滞甚至震荡发散。

### 3.2 FedProx：本地目标加近端弹簧约束

**FedProx**（Li et al., MLSys 2020）[2] 不增加任何额外通信字段，直接在客户端 $k$ 第 $t$ 轮的本地优化目标上叠加一项相对于本轮起点 $w^t$ 的 $\ell_2$ 近端惩罚项（Proximal Term）：

$$
\min_{w \in \mathbb{R}^d} h_k(w; w^t) = F_k(w) + \frac{\mu}{2} \lVert w - w^t\rVert_2^2
$$

对应的本地每步随机梯度更新变为：

$$
w \leftarrow w - \eta \Big( g_k(w) + \mu (w - w^t) \Big)
$$

- **物理机制**：$\mu > 0$ 相当于在本地权重 $w$ 与全局起点 $w^t$ 之间挂了一根刚度为 $\mu$ 的弹簧——$w$ 跑离 $w^t$ 越远，回拉力 $\mu(w - w^t)$ 越强，硬性限制单轮漂移半径；同时允许算力弱的 IoT 设备在同一轮只做少量本地步数（求解 $\gamma_k^t$-非精确解）并照常回传，无需把慢设备当成超时废包丢弃。
- **固有代价**：近端项只“拽住步幅”，并不能修正梯度方向本身的统计偏差。$\mu$ 设太小管不住漂移，$\mu$ 设太大则本地更新被锁死在 $w^t$ 附近，收敛速度退化回昂贵的单步同步 SGD（$\mu = 0$ 时严格退化为 FedAvg）。

### 3.3 SCAFFOLD：控制变量消除梯度方向偏差

**SCAFFOLD**（Karimireddy et al., ICML 2020）[3] 从方差缩减（Variance Reduction）入手直接纠偏本地更新方向。服务器维护全局梯度估计**控制变量** $c \in \mathbb{R}^d$，每台客户端 $k$ 维护本地梯度估计控制变量 $c_k \in \mathbb{R}^d$（近似代表 $\nabla F_k(w)$ 的历史均值）。

在第 $t$ 轮客户端 $k$ 的第 $m$ 步本地更新中，用 $(c^t - c_k^t)$ 对本地小批量梯度 $g_k(w_k^{(t, m)})$ 做实时纠偏：

$$
w_k^{(t, m+1)} = w_k^{(t, m)} - \eta_l \Big( g_k\big(w_k^{(t, m)}\big) - c_k^t + c^t \Big)
$$

- **物理机制**：$-c_k^t$ 减掉该设备特有的本地梯度偏置，$+c^t$ 补回全网平均梯度方向。哪怕模型在本地连走几十步，每一步的期望梯度方向依然对齐全局 $\nabla F(w)$！本地跑完 $u_k$ 步后，无需额外前向/反向计算，直接复用首尾参数差更新本地控制变量（Option II）：

$$
c_k^{t+1} = c_k^t - c^t + \frac{1}{u_k \eta_l} \big( w^t - w_k^{(t, u_k)} \big)
$$

随后客户端将参数增量 $\Delta w_k^t = w_k^{(t, u_k)} - w^t$ 与控制变量增量 $\Delta c_k^t = c_k^{t+1} - c_k^t$ 一并上传，服务器更新全局模型与全局控制变量 $c^{t+1} = c^t + \frac{1}{K} \sum_{k \in \mathcal{S}_t} \Delta c_k^t$。

- **IoT 部署硬边界**：
  1. **通信带宽严格翻倍（$2\times$）**：下发 $(w^t, c^t)$ 与上行 $(\Delta w_k^t, \Delta c_k^t)$ 都是两个 $d$ 维稠密张量；
  2. **低参与率下的控制变量陈旧失真**：在大规模跨设备 IoT（如 $K = 5000$，每轮只抽 $50$ 台）中，单台终端每隔约 $100$ 轮才被抽中一次，其本地缓存的 $c_k$ 早已严重过期，代入纠偏公式反而注入剧烈历史噪声。因此 SCAFFOLD 最适合**网关级高参与率跨站点联邦（Cross-Silo / 固定边缘集群）**，不适合海量休眠传感器抽样。

### 3.4 最小可跟手算算例：为什么在全局最优点上 FedAvg 仍会跑偏，而 SCAFFOLD 纹丝不动？

构造一个无需任何黑盒近似的一维两节点异构算例：设两台边缘设备 $K = 2$，样本量相等 $n_1 = n_2$，各自具有不同曲率与极小点的二次损失：

$$
F_1(w) = \frac{1}{2} w^2 \implies \nabla F_1(w) = w, \qquad F_2(w) = \frac{3}{2} (w - 4)^2 \implies \nabla F_2(w) = 3(w - 4)
$$

全局目标 $F(w) = \frac{1}{2} F_1(w) + \frac{1}{2} F_2(w)$ 的全局梯度为 $\nabla F(w) = \frac{1}{2} w + \frac{3}{2}(w - 4) = 2w - 6$。令 $\nabla F(w^*) = 0$，得**唯一真实全局最优解 $w^* = 3.00$**。

现在检验：假设第 $t$ 轮全局模型**已经精确到达全局最优解 $w^t = 3.00$**，取本地学习率 $\eta = 0.2$，每台设备在本地连续走 $u = 2$ 步梯度更新：

1. **FedAvg 的轨迹**：
   - 设备 1：第 1 步 $w_1^{(1)} = 3 - 0.2 \times 3 = 2.40$；第 2 步 $w_1^{(2)} = 2.40 - 0.2 \times 2.40 = 1.92$。
   - 设备 2：第 1 步 $w_2^{(1)} = 3 - 0.2 \times 3(3 - 4) = 3.60$；第 2 步 $w_2^{(2)} = 3.60 - 0.2 \times 3(3.60 - 4) = 3.84$。
   - 服务器平均：$w^{t+1} = \frac{1.92 + 3.84}{2} = \mathbf{2.88} \neq 3.00$！明明已处在全局最优点，多步本地更新后反而因为设备 2 曲率更陡、第 2 步减速更快而被拉偏！若令本地步数 $u \to \infty$，设备 1 停在 $0$、设备 2 停在 $4$，FedAvg 稳态不动点彻底掉到 $\frac{0+4}{2} = \mathbf{2.00}$（永久偏差 $1.00$）。
2. **FedProx（取 $\mu = 2.0$）的稳态界**：
   - 加入近端项 $\frac{2}{2}(w - w^t)^2$ 后，即使本地走无穷步（$u \to \infty$），设备 1 的子问题最优点被锁在 $\arg\min \big[\frac{1}{2}w^2 + (w - w^t)^2\big] = \frac{2}{3} w^t$，设备 2 的子问题最优点被锁在 $\arg\min \big[\frac{3}{2}(w-4)^2 + (w - w^t)^2\big] = \frac{12 + 2w^t}{5}$。
   - 令平均后不动点 $w_\infty = \frac{1}{2}\big(\frac{2}{3}w_\infty + \frac{12 + 2w_\infty}{5}\big)$，解得 $w_\infty = \frac{36}{14} \approx \mathbf{2.57}$——无需多传 1 个字节就把极端大步数下的稳态偏差从 $1.00$ 压缩到 $0.43$，但只要 $\mu < \infty$，残余偏差依然存在。
3. **SCAFFOLD 的轨迹**：
   - 在 $w^t = 3.00$ 处，稳态控制变量为 $c_1 = \nabla F_1(3) = 3$，$c_2 = \nabla F_2(3) = -3$，全局 $c = \frac{3 + (-3)}{2} = 0$。
   - 设备 1：第 1 步纠偏梯度 $= \nabla F_1(3) - c_1 + c = 3 - 3 + 0 = 0 \implies w_1^{(1)} = 3.00$；第 2 步纠偏梯度仍为 $0 \implies w_1^{(2)} = 3.00$。
   - 设备 2：第 1 步纠偏梯度 $= \nabla F_2(3) - c_2 + c = -3 - (-3) + 0 = 0 \implies w_2^{(1)} = 3.00$；第 2 步仍为 $3.00$。
   - 服务器平均：$w^{t+1} = \mathbf{3.00} = w^*$！无论本地跑多少步，真实全局最优点始终是 SCAFFOLD 的精确不动点。

### 3.5 FedBN 与主流抗异构算法选型对照

针对传感器**特征分布偏斜**，**FedBN**（Li et al., ICLR 2021）[4] 在聚合时直接跳过所有 Batch Normalization 层的运行均值/方差与仿射参数 $(\gamma, \beta)$，让每台终端用自己的 BN 统计量对齐本地传感器量纲与噪声基线，通信量反比 FedAvg 略减。

| 算法 | 核心改动 | 单轮上下行通信量 | 客户端额外状态内存 | 最适用的 IoT 异构形态 | 失效边界 |
| --- | --- | --- | --- | --- | --- |
| **FedAvg**[1] | 本地 $E$ 轮 SGD + 样本加权平均 | $1\times$（$2d$ 浮点数） | $0$ | 轻度 Non-IID、带宽受限蜂窝/Wi-Fi 节点 | 强标签偏斜 + 大 $E$ 下客户端漂移严重 |
| **FedProx**[2] | 本地损失加 $\frac{\mu}{2}\lVert w - w^t\rVert_2^2$ | $1\times$ | $1\times$（需暂存副本 $w^t$） | 算力参差不齐（允许慢设备少跑几步）+ 中度 Non-IID | $\mu$ 过大拖慢收敛，不能消除稳态方向偏差 |
| **SCAFFOLD**[3] | 服务端/客户端双控制变量 $(c, c_k)$ 纠偏 | **$2\times$** | $1\times$（需持久化本地 $c_k$） | 固定边缘网关集群（高参与率、强标签偏斜） | 抽样率极低的海量休眠终端上 $c_k$ 过期震荡 |
| **FedBN**[4] | 仅聚合卷积/线性权重，BN 层彻底本地化 | $< 1\times$ | $0$ | 跨型号/跨工况传感器特征幅值与基线偏移 | 对概念偏移 $P_k(Y \mid X)$ 与纯无 BN 架构无效 |

---

## 4. 个性化联邦学习（PFL）与前沿架构协同

当现场存在**概念偏移**（例如不同气候带大棚的灌溉控制策略、不同型号机床的振动报警阈值相反）时，强求全网共用同一套参数 $w$ 会造成**负迁移（Negative Transfer）**——聚合后在单台设备上的精度反而低于它自己闭门单训。个性化联邦学习（Personalized FL）将“跨设备借力通用特征”与“保留本地专属决策边界”拆开：

1. **网络层解耦（FedPer / FedRep）**：全网仅联邦聚合浅层通用特征提取器 $f_{\theta_{\text{shared}}}$，将末端分类头 $g_{\phi_k}$ 永久留在设备本地微调，通信量下降且天然避免标签偏斜直接冲撞分类头。
2. **双模型正则化（Ditto, Li et al., ICML 2021）**[13]：在推进全局模型 $w$ 的同时，每台设备维护私有模型 $v_k$，最小化 $F_k(v_k) + \frac{\lambda}{2}\|v_k - w\|_2^2$。通过 $\lambda$ 连续调节信任全局还是信任本地，同时对全局模型投毒具备天然隔离力，但设备端需存两份权重。
3. **原型对齐与全局-个性化协同（FedGPA, Chen et al., IEEE INFOCOM 2025）**[5]：针对边缘异常检测中的统计与系统双重异构，将模型显式解耦为泛化特征提取器与个性化分类器，利用基于类别原型（Class Prototype）的局部-全局对比对齐传递跨边缘节点的共性异常语义（只传极低维类别特征均值向量而非高维分类器），在抑制不相关站点负迁移的同时降低单轮同步成本。
4. **异构设备宽度裁剪与联邦 PEFT**：
   - **HeteroFL**（Diao et al., ICLR 2021）[7]：允许算力强的边缘 GPU 训练全宽度通道网络 $W \in \mathbb{R}^{C_{\text{out}} \times C_{\text{in}}}$，而内存受限的网关只截取左上角嵌套子矩阵 $W_{[:\alpha C_{\text{out}}, :\alpha C_{\text{in}}]}$（如 $\alpha = 0.25$，参数与激活计算缩小 $16\times$），服务器按参数重叠计数器逐元素归并。
   - **FedPETuning**（Zhang et al., ACL Findings 2023）[9]：针对端边预训练基座模型，冻结预训练主干，每轮仅训练与上传 LoRA 低秩矩阵或 Adapter（参数占比 $0.1\% \sim 1\%$），把数十 MB 的单轮通信压至百 KB 量级（端侧内存瓶颈与微调机制详见 [设备端在线训练](on-device-training.md)）。

---

## 5. 通信、掉队与隐私安全的三维系统工程边界

把联邦算法真正搬上物联网硬件，必须同时算清以下三条系统红线：

1. **低速链路通信压缩**：
   - **Deep Gradient Compression (DGC)**（Lin et al., ICLR 2018）[8] 指出分布式梯度具有高度稀疏性：每轮仅抽取幅值最大的 Top-0.1% 梯度分量上传，其余未上传残差留在本地累加进动量修正误差反馈缓冲（Error Feedback，$e_k^{t+1} = e_k^t + g_k^t - \text{TopK}(e_k^t + g_k^t)$），配合游程编码可在 ResNet-50 / LSTM 上实现 **$270\times \sim 600\times$** 梯度压缩且不掉精度。注意：**不带本地残差累加的裸 Top-K 截断会在 Non-IID 下直接偏置发散**。
2. **异构掉队者（Stragglers）与间歇连接**：
   - 同步聚合的一轮墙钟时间取决于最慢那台设备 $\max_{k \in \mathcal{S}_t} (T_{k,\text{comp}} + T_{k,\text{comm}})$。在休眠唤醒与弱蜂窝网络并存的 IoT 集群中，须采用带陈旧度衰减的有界缓冲异步聚合（如 FedBuff / FedAsync，推导与算例见 [异步联邦学习](async-federated-learning.md)）。
3. **梯度反演泄露与投毒防御**：
   - “原始数据不出设备”绝不等于密码学安全：**Deep Leakage from Gradients (DLG)**（Zhu et al., NeurIPS 2019）[6] 证明，半诚实服务器只需拿到单设备小批量明文梯度 $\nabla_w \ell(f_w(x), y)$，通过优化虚拟输入匹配该梯度，即可高精度还原输入图像或敏感时序信号。
   - 同时，被物理劫持的野外 IoT 节点可发送放大数十倍的恶意梯度实施后门投毒。生产部署必须组合**更新范数裁剪 + 安全聚合（SecAgg）/ 可信执行环境（TEE）+ 差分隐私噪声**（详见 [隐私计算：TEE 加联邦学习联合方案](privacy-computing-tee-fl.md)），并审计跨多轮医疗/工业协作的成员推断风险[11]。

---

## 6. 工程落地决策边界总结

- **什么时候该用 IoT 联邦学习**：单节点原始数据回传带宽成本远大于模型体积、跨客户/跨厂区原始数据受法规禁止出域、且单设备自身采集的异常样本不足以独立训出泛化模型（如跨院区医疗诊断[11]、跨厂旋转机械故障预警、端侧输入法/语音唤醒词演进[1, 10]）。
- **什么时候绝对不该硬上联邦学习**：
  1. 终端为纽扣电池供电且走 LoRaWAN / Sub-GHz 极窄带链路的纯传感器（连几百 KB 参数都要传几十分钟并耗尽电量，应把原始特征压缩后发往市电边缘网关，在**网关层**而非传感器 MCU 层组网做联邦）；
  2. 现场完全没有任何可靠标签生成机制（既无用户交互隐式自标注，也无人工抽检回流）——监督式 FedAvg 在无标签流上寸步难行，应先转向 [自监督预训练在端侧的应用](self-supervised-pretraining-device.md)。

## 参考文献

[1] H. B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. Agüera y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. 20th Int. Conf. Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 54, pp. 1273–1282, 2017.

[2] T. Li, A. K. Sahu, M. Zaheer, M. Sanjabi, A. Talwalkar, and V. Smith, "Federated Optimization in Heterogeneous Networks," in *Proc. Machine Learning and Systems (MLSys)*, vol. 2, pp. 429–450, 2020.

[3] S. P. Karimireddy, S. Kale, M. Mohri, S. Reddi, S. Stich, and A. T. Suresh, "SCAFFOLD: Stochastic Controlled Averaging for Federated Learning," in *Proc. 37th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 119, pp. 5132–5143, 2020.

[4] X. Li, M. Jiang, X. Zhang, M. Kamp, and Q. Dou, "FedBN: Federated Learning on Non-IID Features via Local Batch Normalization," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2021.

[5] Z. Chen, L. Xue, L. Zhong, and G. Min, "FedGPA: Federated Learning with Global-Personalized Collaboration for Edge Anomaly Detection," in *Proc. IEEE Conf. Computer Communications (INFOCOM)*, 2025.

[6] L. Zhu, Z. Liu, and S. Han, "Deep Leakage from Gradients," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 32, pp. 14774–14784, 2019.

[7] E. Diao, J. Ding, and V. Tarokh, "HeteroFL: Computation and Communication Efficient Federated Learning for Heterogeneous Clients," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2021.

[8] Y. Lin, S. Han, H. Mao, Y. Wang, and W. J. Dally, "Deep Gradient Compression: Reducing the Communication Bandwidth for Distributed Training," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2018.

[9] Z. Zhang, Y. Yang, Y. Dai, Q. Wang, Y. Yu, L. Qu, and Z. Xu, "FedPETuning: When Federated Learning Meets the Parameter-Efficient Tuning Methods of Pre-trained Language Models," in *Findings of the Association for Computational Linguistics (ACL Findings)*, pp. 9963–9977, 2023.

[10] D. J. Beutel et al., "Flower: A Friendly Federated Learning Research Framework," *arXiv preprint arXiv:2007.14390*, 2020.

[11] M. J. Sheller et al., "Federated learning in medicine: facilitating multi-institutional collaborations without sharing patient data," *Scientific Reports*, vol. 10, no. 12598, 2020.

[12] P. Kairouz et al., "Advances and Open Problems in Federated Learning," *Foundations and Trends in Machine Learning*, vol. 14, no. 1–2, pp. 1–210, 2021.

[13] T. Li, S. Hu, A. Beirami, and V. Smith, "Ditto: Fair and Robust Federated Learning Through Personalization," in *Proc. 38th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 139, pp. 6357–6368, 2021.
