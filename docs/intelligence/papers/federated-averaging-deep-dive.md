---
schema_version: '1.0'
id: federated-averaging-deep-dive
title: FedAvg 算法深度剖析与 IoT 训练边界
layer: 5
content_type: paper_reading
difficulty: intermediate
reading_time: 22
prerequisites:
  - federated-learning-iot
  - async-federated-learning
tags:
  - FedAvg
  - 联邦学习
  - Non-IID
  - 通信效率
  - 边缘训练
  - IoT
target_paper:
  title: "Communication-Efficient Learning of Deep Networks from Decentralized Data"
  authors:
    - H. Brendan McMahan
    - Eider Moore
    - Daniel Ramage
    - Seth Hampson
    - Blaise Aguera y Arcas
  year: 2017
  doi: 10.48550/arXiv.1602.05629
  url: https://arxiv.org/abs/1602.05629
---
# FedAvg 算法深度剖析与 IoT 训练边界

## 1. 核心问题：当通信比算力贵三个数量级时，分布式 SGD 为什么失灵？

在数据中心训练深度神经网络时，16~64 张 GPU 通过 NVLink 或 RoCE 万兆网卡互联，单次梯度同步仅需毫秒级，**算力是瓶颈而通信近乎免费**；同时全量数据在共享存储池中被均匀随机切分，天然满足独立同分布（IID）与节点负载均衡。

McMahan 等人在 AISTATS 2017 奠基论文[1]（§1）中指出，把训练搬到移动终端与物联网边缘节点时，底层物理约束完全反转，形成**联邦优化（Federated Optimization）**的四大特征：

1. **受限且高昂的通信（Limited Communication）**：终端通常处在 $\le 1\text{ MB/s}$ 甚至 kbps 级的无线窄带链路上，且仅在闲置、插电及非计费网络窗口才允许通信；
2. **高度非独立同分布（Non-IID）**：单台设备的数据由特定用户或特定物理点位产生，局部损失 $F_k(w)$ 不能无偏代表总体分布 $f(w)$；
3. **样本量极度失衡（Unbalanced）**：重度活跃节点与低频触发节点的本地样本量 $n_k$ 可相差数个数量级；
4. **大规模分布（Massively Distributed）**：参与协作的终端总数 $K$ 往往远大于单台设备持有的平均样本数 $n / K$。

如果直接照搬数据中心的同步随机梯度下降（论文中定义为基线 **FedSGD**，即每轮各设备只算一次全本地梯度就上传同步），在 CIFAR-10 上训练一个百万参数卷积网络达到 $80\%$ 测试准确率需要 **$3,750$ 轮全局通信**（单步小批量 SGD 更是需要 **$18,000$ 轮**，见原文 §3 Table 3）。**FedAvg（FederatedAveraging）** 的破局思路非常直接：**既然单台终端的本地数据集很小而现代终端处理器算力相对充裕，就让每台设备在本地连续多跑几轮小批量梯度下降，再把更新后的模型权重发回服务器做样本量加权平均——用廉价的本地算力换取昂贵的无线通信轮数**[1]。

---

## 2. FedAvg 算法机制：输入 → 本地多步更新 → 加权聚合输出

### 2.1 全局目标函数与 FedSGD 等价变换

设全体 $n$ 条训练样本分散在 $K$ 台客户端上，客户端 $k$ 持有样本索引集 $\mathcal{P}_k$（样本数 $n_k = |\mathcal{P}_k|$，$\sum_{k=1}^K n_k = n$）。全局有限和优化目标写为（原文 §1 Eq. 1）：

$$
\min_{w \in \mathbb{R}^d} f(w) = \sum_{k=1}^{K} \frac{n_k}{n} F_k(w), \quad \text{其中 } F_k(w) = \frac{1}{n_k} \sum_{i \in \mathcal{P}_k} \ell(x_i, y_i; w)
$$

在基线 **FedSGD**（全员参与 $C = 1$，本地全批量 $B = \infty$，本地轮数 $E = 1$）中，每个客户端计算当前全局模型 $w_t \in \mathbb{R}^d$ 在本地全集上的平均梯度 $g_k = \nabla F_k(w_t)$，服务器执行一步全局梯度下降：

$$
w_{t+1} = w_t - \eta \sum_{k=1}^{K} \frac{n_k}{n} g_k = \sum_{k=1}^{K} \frac{n_k}{n} (w_t - \eta g_k)
$$

注意上式右端的代数恒等变形：先在每台设备上各自走一步 $w_{t+1}^k = w_t - \eta g_k$，再由服务器按 $\frac{n_k}{n}$ 对参数求加权平均，在单步时与集中式全批量梯度下降**严格等价**。

### 2.2 FedAvg 完整执行流程（原文 Algorithm 1）

FedAvg 将上述“本地走 1 步再平均”推广为“本地走 $u_k$ 步小批量 SGD 再平均”，由三个核心超参数控制单轮计算与通信比：

- $C \in (0, 1]$：每轮随机抽样参与训练的客户端比例；
- $E \ge 1$：被抽中客户端在每轮通信之间遍历本地数据集的趟数（Local Epochs）；
- $B$：客户端本地 SGD 的小批量大小（Minibatch Size，$B = \infty$ 表示整份本地数据作为一个 Batch）。

单轮输入输出与中间张量流转不跳步如下：

1. **客户端随机抽样（Server）**：第 $t$ 轮开始时，服务器从 $K$ 台设备中随机无放回抽取 $m = \max(\lfloor C \cdot K \rfloor, 1)$ 台客户端组成活跃集 $S_t$，向每台 $k \in S_t$ 下发当前全局参数张量 $w_t \in \mathbb{R}^d$。
2. **本地多步小批量更新（ClientUpdate）**：客户端 $k$ 以收到的 $w_t$ 作为本地初始权重 $w_{k}^{(t, 0)} = w_t$，将本地样本集 $\mathcal{P}_k$ 切分为大小 $B$ 的小批量集合 $\mathcal{B}_k$（共 $\lceil n_k / B \rceil$ 个 Batch），循环 $E$ 个 epoch，累计执行本地参数更新步数：

$$
u_k = E \cdot \left\lceil \frac{n_k}{B} \right\rceil \quad \left(\text{全网客户端平均本地更新步数 } u = \frac{E \cdot n}{K \cdot B}\right)
$$

每一步对小批量 $b \in \mathcal{B}_k$ 按学习率 $\eta$ 更新：$w \leftarrow w - \eta \nabla \ell(w; b)$。跑完 $u_k$ 步后，客户端向服务器输出更新后的权重向量 $w_{t+1}^k \in \mathbb{R}^d$。
3. **样本量加权聚合（Server Aggregation）**：服务器按本轮参与集合 $S_t$ 内各设备的本地样本量占比归一化求加权平均（当 $S_t$ 为全集时分母即总样本数 $n$）：

$$
w_{t+1} = \sum_{k \in S_t} \frac{n_k}{\sum_{j \in S_t} n_j} w_{t+1}^k
$$

### 2.3 为什么非凸深度神经网络的参数可以直接求平均？

对于一般非凸损失曲面，把两个各自训练好的深度网络权重直接做算术平均 $\frac{1}{2}w + \frac{1}{2}w'$，通常会跌入高损失山脊，得到一个准确率接近随机猜测的废模型。

McMahan 等人在原文 **Figure 1** 中用一组对照实验揭示了 FedAvg 不崩的几何前提——**共享同一起点初始化（Common Initialization）**：在 MNIST 上取两份互不重叠的 600 样本子集（$B = 50, E = 20$，各跑 240 步 SGD）分别训练模型 $w$ 与 $w'$，再测试插值模型 $\theta w + (1 - \theta)w'$ 在全量训练集上的交叉熵损失：

- **独立随机种子初始化（Figure 1 左）**：两个模型落入完全不同的对称置换损失盆地，$\theta = 0.5$ 处损失从 $0.45$ 暴涨至 $> 1.15$，直接崩毁；
- **共享同一轮全局起点 $w_t$ 初始化（Figure 1 右）**：两台设备从同一个 $w_t$ 出发做有限步局部探索，仍停留在同一损失盆地（Loss Basin）内部，此时 $\theta = 0.5$ 平均点的全集损失降至 $\approx 0.41$，**显著低于任何单台设备自己的模型损失（$\approx 0.51$）**，兼具模型集成的泛化正则化收益。

---

## 3. 极端 Non-IID 下的客户端漂移（Client Drift）数学推导

为什么增大本地轮数 $E$ 在 IID 下能一路加速，在极端 Non-IID 下却会精度停滞甚至发散（原文 Figure 3）？把客户端 $k$ 在第 $t$ 轮的 $u_k$ 步本地更新展开：

$$
w_{t+1}^k = w_t - \eta \sum_{\tau=0}^{u_k - 1} g_k\big(w_k^{(t, \tau)}\big)
$$

假设各局部损失 $F_k$ 满足 $L$-光滑（$\|\nabla F_k(x) - \nabla F_k(y)\|_2 \le L \|x - y\|_2$），且在全局最优点 $w^*$（满足 $\nabla f(w^*) = \sum_{k=1}^K \frac{n_k}{n} \nabla F_k(w^*) = 0$）处，由于数据 Non-IID，单个客户端的局部梯度并不为零：

$$
\nabla F_k(w^*) \neq 0, \qquad \sigma_{\text{drift}}^2 \triangleq \sum_{k=1}^{K} \frac{n_k}{n} \|\nabla F_k(w^*)\|_2^2 > 0
$$

即使某轮全局模型已经抵达全局最优 $w_t = w^*$：

1. 第 1 步（$\tau = 0$）全批量期望下，$w_k^{(t, 1)} = w^* - \eta \nabla F_k(w^*)$。若此时立刻同步（即 $u_k = 1$ 的 FedSGD），加权平均 $\sum_k \frac{n_k}{n} w_k^{(t, 1)} = w^* - \eta \sum_k \frac{n_k}{n} \nabla F_k(w^*) = w^*$，偏差严格抵消为 $0$。
2. 但当继续走第 $\tau \ge 1$ 步时，梯度是在已经偏移的点 $w_k^{(t, \tau)}$ 处求值！做一阶泰勒近似 $\nabla F_k(w_k^{(t, \tau)}) \approx \nabla F_k(w^*) + H_k (w_k^{(t, \tau)} - w^*)$（$H_k = \nabla^2 F_k(w^*)$ 为各客户端异构海森曲率），走完 $u_k$ 步后客户端 $k$ 偏离全局最优点的漂移距离为：

$$
\big\| w_k^{(t, u_k)} - w^* \big\|_2 = \left\| \sum_{\tau=0}^{u_k - 1} \eta (I - \eta H_k)^\tau \nabla F_k(w^*) \right\|_2 = \Theta\big(\eta \, u_k \, \|\nabla F_k(w^*)\|_2\big)
$$

由于不同设备的曲率矩阵 $H_k$ 与步数 $u_k$ 不同，高阶交叉项 $\sum_{k=1}^K \frac{n_k}{n} H_k \nabla F_k(w^*) \neq 0$ **不再对消**！聚合后的不动点被硬生生推离 $w^*$，且稳态偏差随单轮本地步数 $u_k = E \lceil n_k / B \rceil$ 与学习率 $\eta$ 增大而放大[2]。这就是为什么原文 §3 明确指出：训练后期要想收敛到高精度，除了衰减学习率 $\eta$，还必须**动态衰减每轮本地计算量（减小 $E$ 或增大 $B$）**。

---

## 4. 原文一手实验证据核对（AISTATS 2017 Table 1–3）

McMahan 等人在四个数据集、五种网络架构上训练了逾 2,000 个模型验证通信轮数收益[1]：

- **病态 Non-IID 构造方式（§3）**：
  - **MNIST（$K = 100$ 客户端）**：IID 划分每客户端随机分 600 张图；**病态 Non-IID** 将 60,000 张训练图按数字标签 $0\sim 9$ 排序后切成 200 个各含 300 张图的 Shard，每个客户端只分 2 个 Shard——**绝大多数客户端本地只见过 2 种手写数字**！
  - **Shakespeare 莎士比亚全集（$K = 1,146$ 客户端）**：按每一部戏剧中的每一个说话角色切分为一个独立客户端，训练 2 层 256 维字符级 LSTM（$866,578$ 参数），是**天然 Non-IID 且样本量极端不均衡**的真实文本分布。

在固定客户端参与比例 $C = 0.1$（原文 Table 1 证明 $B = 10$ 时 $C$ 从 $0.0$ 增至 $0.1$ 显著提速，继续增至 $C > 0.1$ 边际收益递减）下，达到目标测试准确率所需的**全局通信轮数**核对如下（提取自原文 **Table 2 & Table 3**）：

| 任务与模型（参数量） | 目标测试精度 | 基线 FedSGD ($E=1, B=\infty$) | FedAvg 最优配置 | FedAvg 所需轮数（相对 FedSGD 加速比） | 关键边界现象（原文证据） |
| --- | --- | --- | --- | --- | --- |
| **MNIST CNN** ($1,663,370$) · IID | $99\%$ | $626$ 轮 | $E=20, B=10$ ($u=120$) | **$18$ 轮（$34.8\times$）** | 300 轮最终达 $99.44\%$，高于 FedSGD 的 $99.22\%$ |
| **MNIST CNN** ($1,663,370$) · 病态 Non-IID | $99\%$ | $483$ 轮 | $E=20, B=10$ ($u=120$) | **$173$ 轮（$2.8\times$）** | 仅见 2 类数字的极端偏斜把加速比从 $34.8\times$ 压至 $2.8\times$ |
| **MNIST 2NN** ($199,210$) · IID | $97\%$ | $1,468$ 轮 | $E=20, B=10$ ($u=120$) | **$32$ 轮（$45.9\times$）** | 小全连接网 IID 下单轮本地 120 步收益显著 |
| **MNIST 2NN** · 病态 Non-IID | $97\%$ | $1,391$ 轮 | $E=1, B=10$ ($u=6$) | **$379$ 轮（$3.7\times$）** | 继续加大到 $E=20, B=10$ 反而退化至 **$478$ 轮**（漂移反噬） |
| **Shakespeare LSTM** ($866,578$) · IID | $54\%$ | $2,488$ 轮 | $E=5, B=10$ ($u=37.1$) | **$192$ 轮（$13.0\times$）** | 序列模型共享起点平均依然有效 |
| **Shakespeare LSTM** · 天然 Non-IID | $54\%$ | $3,906$ 轮 | $E=5, B=10$ ($u=37.1$) | **$41$ 轮（$95.3\times$）** | 部分主角台词样本极大，本地多步更新大幅加速全局词法学习 |
| **CIFAR-10 CNN** ($\approx 10^6$) · IID | $80\%$ | $3,750$ 轮（单步 SGD $18,000$ 轮） | $E=5, B=50$ | **$280$ 轮（相对 FedSGD $13.4\times$，相对 SGD $64.3\times$）** | 原文 Table 3：2,000 轮可达 $85\%$ 测试准确率 |

**读表核心警示**：“通信轮数减少 $10\text{--}100\times$”高度依赖数据划分形态！在每个设备只含 2 个类别的病态 Non-IID 下，真实轮数缩减倍率仅有 **$2.8\times \sim 3.7\times$**，且盲目把 MNIST 2NN 的 $E$ 从 $1$ 拉到 $20$ 反而使通信轮数从 $379$ 恶化至 $478$ 轮。

---

## 5. 手算账本：100 台 IoT 终端训练 5M 参数模型的真实无线通信开销

论文只统计了“抽象通信轮数”，工程落地必须换算成具体无线物理层的字节、秒数与焦耳。

**现场算例设定**：部署 $K = 100$ 台边缘视觉/声学质检终端，每轮抽样比例 $C = 0.2$（每轮活跃设备数 $m = 20$ 台），协同训练一个参数量 $d = 5 \times 10^6$（5M 参数，如轻量 MobileNet / ConvNeXt-Tiny 变体）的 FP32 模型，预计需 $T = 100$ 轮 FedAvg 收敛。

### 5.1 单轮原始模型体积与总吞吐

- **单份稠密 FP32 权重体积**：

$$
M_{\text{FP32}} = 5 \times 10^6 \times 4\text{ Bytes} = 20,000,000\text{ Bytes} = 20\text{ MB} = 160\text{ Mbit}
$$

- **单台被选终端单轮上下行总流量**：下行拉取 $w_t$（$20\text{ MB}$）+ 上行回传 $w_{t+1}^k$（$20\text{ MB}$）$= \mathbf{40\text{ MB}}$。
- **聚合服务器单轮汇聚流量**：若下行采用单播，单轮总吞吐 $20 \times 40\text{ MB} = \mathbf{800\text{ MB}}$（100 轮累计 **$80\text{ GB}$**）；即便下行在同一局域网用多播合并，单轮上行汇聚仍固定消耗 $20 \times 20\text{ MB} = \mathbf{400\text{ MB}}$。

### 5.2 不同 IoT 无线链路传完一轮 20 MB 上行更新要多久？

以单台终端上行传输 $20\text{ MB} = 160\text{ Mbit}$ 计算：

| 无线接入技术 | 实际有效应用层上行吞吐 | 单设备单轮上行耗时（稠密 FP32 $20\text{ MB}$） | 射频发射能耗（按典型发射功率） | 工程可行性判决 |
| --- | --- | --- | --- | --- |
| **LoRaWAN**（SF7 / 125 kHz 最快速率） | $\approx 5.47\text{ kbps}$（未计占空比） | 连续发需 **$29,250\text{ s}$（$8.13$ 小时）**；叠加 EU868 $1\%$ 占空比法规需 **$33.9$ 天/轮** | 发射 $100\text{ mW} \implies 2,925\text{ J}$（直接报废电池） | **物理层绝对不可行** |
| **NB-IoT**（Cat-NB2 单载波） | $\approx 60\text{ kbps}$ | **$2,667\text{ s}$（$44.4$ 分钟/轮）** | 发射 $200\text{ mW} \implies 533\text{ J}$/轮 | **稠密全参不可行**（仅允许传 $<50\text{ KB}$ 微型头） |
| **4G LTE Cat-1**（野外工业网关主力） | $\approx 5\text{ Mbps}$ | **$32.0\text{ s}$/轮**（100 轮纯上行被抽 20 次耗时 $640\text{ s}$） | 发射 $600\text{ mW} \implies 19.2\text{ J}$/轮 | **市电可行**（若跑 FedSGD $1,500$ 轮则流量爆表） |
| **工业 Wi-Fi 6 / 5G RedCap** | $\approx 25\text{ Mbps}$ | **$6.4\text{ s}$/轮** | 发射 $500\text{ mW} \implies 3.2\text{ J}$/轮 | **完全可行** |

### 5.3 叠加梯度压缩 / 稀疏化 / PEFT 后的账本反转

针对 4G Cat-1 与 NB-IoT 的上行瓶颈，在上传前对参数增量 $\Delta w_k^t = w_{t+1}^k - w_t$ 施加压缩：

1. **INT8 均匀量化（$4\times$ 压缩）**：每参数 1 Byte + 每层 FP32 缩放因子，单轮上行从 $20\text{ MB}$ 降至 **$5.0\text{ MB}$**，4G Cat-1 上行缩至 $8.0\text{ s}$。
2. **带动量误差反馈的 Top-1% 稀疏化（DGC）[2]**：仅上传幅值最大的 $1\%$ 分量（$5 \times 10^4$ 个非零值），每个非零项存 FP16 数值（$2\text{ B}$）+ INT16 游程差分索引（$2\text{ B}$），单轮上行体积骤降至：

$$
5 \times 10^4 \times 4\text{ Bytes} = 200\text{ KB} \quad (\text{压缩比 } \mathbf{100\times})
$$

此时 4G Cat-1 单轮上行仅需 **$0.32\text{ s}$**（射频能耗降至 $0.19\text{ J}$），连 NB-IoT 也能在 **$26.7\text{ s}$** 内完成上传。
3. **冻结主干仅联邦训练 LoRA / 线性分类头（$0.2\%$ 参数 + INT8 量化）**：可训参数仅 $10^4$ 个，单轮上传仅 **$10\text{ KB}$**（压缩 **$2,000\times$**），NB-IoT 仅需 **$1.33\text{ s}$** 即可回传完毕（同时规避端侧全网反向传播内存墙，见 [设备端在线训练](on-device-training.md)）。

---

## 6. FedAvg 在真实 IoT 现场的四大失效边界

1. **强 Non-IID + 大 $E$ 的精度倒挂**：当现场传感器存在极端类别缺失时，切忌为了省通信无脑把 $E$ 调到 $20\sim 50$；必须配合学习率与 $E$ 衰减，或切换为带近端项的 FedProx / 参数解耦个性化方案（见 [联邦学习与物联网](federated-learning-iot.md)）。
2. **可用性相关性引发的幸存者偏置（Availability Bias）**：原文 §1 明确承认未解决“设备在线时间与本地数据分布强相关”的难题——例如太阳能农业节点只在晴天电量充足时参与训练，阴雨霜冻期的关键异常样本永远缺席全局聚合，训出的全局模型在恶劣天气必崩。
3. **同步轮次被慢设备拖死**：只要活跃集 $S_t$ 里混入一台弱信号重传设备，其余 19 台设备全部干等（破局方案见 [异步联邦学习](async-federated-learning.md)）。
4. **稀疏特征下的裸梯度泄密**：原文第 2 页脚注 1 直言，若模型输入为稀疏词袋或离散事件特征，非零梯度位置会**一字不差地直接暴露设备本地出现过哪些输入项**，必须叠加安全聚合或 TEE 保护（见 [隐私计算：TEE 加联邦学习联合方案](privacy-computing-tee-fl.md)）。

## 参考文献

[1] H. B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. Agüera y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. 20th Int. Conf. Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 54, pp. 1273–1282, 2017. (arXiv:1602.05629)

[2] Y. Lin, S. Han, H. Mao, Y. Wang, and W. J. Dally, "Deep Gradient Compression: Reducing the Communication Bandwidth for Distributed Training," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2018.

[3] T. Li, A. K. Sahu, M. Zaheer, M. Sanjabi, A. Talwalkar, and V. Smith, "Federated Optimization in Heterogeneous Networks," in *Proc. Machine Learning and Systems (MLSys)*, vol. 2, pp. 429–450, 2020.

[4] S. P. Karimireddy, S. Kale, M. Mohri, S. Reddi, S. Stich, and A. T. Suresh, "SCAFFOLD: Stochastic Controlled Averaging for Federated Learning," in *Proc. 37th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 119, pp. 5132–5143, 2020.
