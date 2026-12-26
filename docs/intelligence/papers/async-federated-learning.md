---
schema_version: '1.0'
id: async-federated-learning
title: 异步联邦学习：让千差万别的设备协同训练
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - federated-learning-iot
tags:
- 异步联邦学习
- FedAsync
- FedBuff
- Staleness
- 异构设备
- 梯度压缩
- Flower
---
# 异步联邦学习：让千差万别的设备协同训练

## 1. 同步联邦学习在异构 IoT 现场的木桶死结

经典同步 FedAvg[3] 的每一轮训练是一个严格的全局屏障（Barrier）：服务器向选中的 $m$ 台设备广播全局模型 $w^t$，**必须等全部 $m$ 台（或预设比例）设备算完并传回参数后**，才推进到 $w^{t+1}$。单轮墙钟耗时由最慢的那台掉队设备（Straggler）决定：

$$
T_{\text{round}}^{\text{sync}} = \max_{k \in \mathcal{S}_t} \Big( T_{k,\text{comp}} + T_{k,\text{comm}} \Big)
$$

在真实工业与城市物联网集群中，同批参与训练的终端算力与链路往往横跨两个数量级：

- **快节点**：接入千兆工业以太网的 Jetson Orin Nano 边缘盒，本地跑 5 个 epoch 仅需 $0.8\text{ s}$，回传 $4\text{ MB}$ 参数耗时 $0.1\text{ s}$，合计 **$0.9\text{ s}$**；
- **慢节点**：走地下室弱信号 4G Cat-1 的 Cortex-A53 采集网关，CPU 满载与丢包重传合计耗时 **$45.0\text{ s}$**。

此时同步聚合面临两难死局：
1. **死等慢节点**：每轮墙钟时间被锁死在 $45.0\text{ s}$，快节点 **$98\%$ 的时间处于空闲干等状态**，系统有效训练吞吐崩溃；
2. **设硬超时截断（如 $3\text{ s}$ 超时丢弃）**[9]：所有弱网或低算力终端的更新永远被当成超时废包丢弃，最终训出的全局模型彻底丧失对地下室、偏远郊区等高风险长尾点位的表征能力，引入严重的**系统诱导型采样偏置（System-Induced Bias）**。

**异步联邦学习（Asynchronous FL）** 彻底拆掉全局同步屏障：服务器不再等齐所有设备，收到单个（纯异步）或一小批（有界缓冲半异步）客户端回传即可推进全局版本，核心工程挑战随之转化为**如何驯服慢节点带回的过期陈旧梯度（Staleness）**[1, 2]。

---

## 2. 陈旧度（Staleness）定义与核心异步算法机制

### 2.1 陈旧度 $\Delta\tau = t - \tau$ 的精确追踪

服务器为全局模型维护单调递增的整数版本号 $t \in \{0, 1, 2, \dots\}$。设客户端 $k$ 在服务器版本为 $\tau$ 时下载模型快照 $w^\tau \in \mathbb{R}^d$；当客户端 $k$ 完成本地 $Q$ 步 SGD 并把更新传回服务器时，期间已有其他快节点触发了多次全局更新，服务器当前版本号已推进至 $t$（$t \ge \tau$）。定义该次提交的**陈旧度（Staleness）**为版本跨度[1]：

$$
\Delta\tau = t - \tau \ge 0
$$

当 $\Delta\tau = 0$ 时即为零过期的新鲜更新；$\Delta\tau$ 越大，客户端计算梯度所依据的参考点 $w^\tau$ 离当前全局位置 $w^t$ 越远。

### 2.2 FedAsync：单节点即刻混合与陈旧度衰减函数

**FedAsync**（Xie et al., 2019）[1] 采用纯异步流式更新：每当任意一台客户端传回本地训练后的模型参数 $w_{k,\text{new}}$（基于旧版本 $w^\tau$），服务器立即按陈旧度衰减权重 $\alpha(\tau) \in (0, 1)$ 做凸组合更新并递增全局版本 $t \to t+1$：

$$
w^{t+1} = \big(1 - \alpha(\tau)\big) w^t + \alpha(\tau) \, w_{k,\text{new}}
$$

其中混合步长 $\alpha(\tau)$ 由基础混合率 $\alpha_0 \in (0, 1)$ 乘以单调递减的陈旧度惩罚函数 $s(t - \tau)$ 构成。原论文给出了多项式衰减与铰链衰减两类实用核函数，工程上最常用的是**多项式衰减权重**：

$$
\alpha(\tau) = \alpha_0 \cdot (t - \tau + 1)^{-a}, \qquad a > 0
$$

式中各项物理意义：
- $\alpha_0$：零陈旧度（$t = \tau$）时的最大信任混合权重（例如 $\alpha_0 = 0.5$）；
- $t - \tau$：该客户端本地训练期间全局模型已被改写的次数；
- $a$：衰减陡峭指数（通常取 $a = 0.5$ 或 $1.0$）。例如取 $a = 0.5$ 时，刚落伍 3 个版本的更新权重缩为 $\alpha_0 / 2$，落伍 8 个版本的更新权重缩为 $\alpha_0 / 3$，自动削弱远古梯度对当前收敛轨迹的冲击。同时客户端本地目标可叠加近端项 $\frac{\rho}{2}\|w - w^\tau\|_2^2$ 限制本地漂移。

**纯异步 FedAsync 的两个生产痛点**：
1. **全局版本号飙升太快**：只要每来 1 台设备就递增一次 $t$，在 1,000 台并发设备的集群里，一台耗时 $20\text{ s}$ 的正常设备回包时全局已跳了上百个版本（$t - \tau > 100$），衰减后权重趋近于零，慢节点依然变相“白干”；
2. **无法挂载安全聚合（SecAgg）**：单客户端更新直接作用于全局模型，$w^{t+1} - w^t$ 直接暴露单台设备的个体更新，梯度反演攻击一打一个准。

### 2.3 FedBuff：有界缓冲异步聚合（工业生产主力）

**FedBuff**（Nguyen et al., AISTATS 2022）[2]（及 Meta 大规模生产系统 **PAPAYA**[4]）在服务端引入一个容量为 $K_{\text{buf}}$（通常取 $K_{\text{buf}} = 10 \sim 50$）的内存/TEE 安全缓冲区：

1. **异步并发执行，不阻塞快慢节点**：服务器持续异步接收各客户端发回的模型差值 $\Delta_k = w^\tau - w_{k,\text{new}}$（携带起点版本号 $\tau$）；
2. **缓冲满 $K_{\text{buf}}$ 才推进一次全局版本**：每收到一个更新，若其陈旧度 $t - \tau \le \tau_{\max}$，乘上衰减因子 $s(t - \tau) = (t - \tau + 1)^{-a}$ 累加进缓冲槽；一旦攒满 $K_{\text{buf}}$ 个客户端贡献，才执行一次全局下降并令版本号 $+1$：

$$
w^{t+1} = w^t - \eta_g \frac{1}{K_{\text{buf}}} \sum_{j=1}^{K_{\text{buf}}} (t - \tau_j + 1)^{-a} \Delta_j
$$

**为什么加一个大小 $K_{\text{buf}}$ 的缓冲能一举两得？**
- **有效陈旧度直接缩小 $K_{\text{buf}}$ 倍**：同样在 $20\text{ s}$ 窗口内到达 100 个快节点更新，纯异步版本号跳变 $100$ 次（$\Delta\tau = 100$），而 $K_{\text{buf}} = 10$ 的 FedBuff 全局版本只跳变 **$10$ 次（$\Delta\tau = 10$）**，慢节点的有效贡献得以保留；
- **恢复批量隐私掩护**：服务器每次只在 $K_{\text{buf}}$ 个客户端的聚合态上更新全局权重，天然兼容 TEE 飞地内流式累加与差分隐私加噪[2, 4]。在 CIFAR-10 与 FEMNIST / CelebA 异构并发基准上（Nguyen et al., AISTATS 2022, Table 1 & Fig. 3），FedBuff 达到目标精度的训练效率比同步 FedAvgM 快 **$3.3\times \sim 3.8\times$**，比纯异步 FedAsync 快最高 **$2.5\times$**。

---

## 3. 最小可跟手算算例：时延吞吐增益 vs 陈旧梯度过冲震荡

### 3.1 账本一：异构集群墙钟耗时与陈旧度压缩对比

设边缘集群共有 10 台持续在线的网关：9 台快网关每完成一轮“下载+本地训练+上传”耗时 $2\text{ s}$，1 台弱网慢网关耗时 $20\text{ s}$。目标：累计收集 **100 次**客户端有效更新。

- **同步 FedAvg（每轮等齐 10 台）**：每轮被慢网关卡在 $20\text{ s}$ 才能收 10 个更新，集齐 100 次更新需 10 轮，墙钟总耗时 $= 10 \times 20\text{ s} = \mathbf{200.0\text{ s}}$（9 台快网关空转了 $180\text{ s}$）。
- **纯异步 FedAsync（$K_{\text{buf}} = 1$）**：9 台快网关每秒产出 $9 / 2 = 4.5$ 次更新，慢网关每秒产出 $1 / 20 = 0.05$ 次更新，总吞吐 $4.55\text{ updates/s}$，集齐 100 次更新仅需 $100 / 4.55 \approx \mathbf{22.0\text{ s}}$（墙钟提速 **$9.1\times$**）。**但看陈旧度**：慢网关在 $t=0$ 拉取模型，在 $20\text{ s}$ 回传时，9 台快网关已经把全局版本推到了 $t = 90$！慢网关陈旧度高达 $\Delta\tau = 90$，按 $(90+1)^{-0.5} \approx 0.105$ 衰减后几乎丧失话语权。
- **缓冲异步 FedBuff（取 $K_{\text{buf}} = 10$）**：同样不阻塞任何节点，集齐 100 次更新（触发 10 次缓冲聚合）墙钟耗时依然只需 **$\approx 22.0\text{ s}$**；而慢网关在第 $20\text{ s}$ 送达时，全局模型只聚合了 $90 / 10 = 9$ 次，**陈旧度从 $\Delta\tau = 90$ 骤降至 $\Delta\tau = 9$**，衰减系数 $(9+1)^{-0.5} = 0.316$，兼顾了 $9.1\times$ 墙钟提速与慢节点分布代表性！

### 3.2 账本二：为什么不加衰减的陈旧梯度会引发越界震荡（Overshoot）？

用一维二次目标 $F(w) = \frac{1}{2}(w - 10)^2$（全局最优解 $w^* = 10$，梯度 $\nabla F(w) = w - 10$）走一遍具体数值：

1. 初始时刻 $t = 0$，全局参数 $w^0 = 0$。慢节点 S 拉取 $w^0 = 0$，算得当时梯度方向增量 $\Delta_S = \nabla F(0) = -10$（强烈要求参数向右大幅增加），因弱网阻塞在路上。
2. 在 $t = 0 \to 8$ 期间，快节点已连续推进 8 次更新，使当前全局参数平稳抵达 $w^8 = \mathbf{9.80}$（距离最优点 $10$ 仅差 $0.20$，此刻真实梯度仅为 $\nabla F(9.80) = -0.20$）。
3. $t = 8$ 时刻，慢节点 S 基于 $w^0 = 0$ 算出的远古增量 $\Delta_S = -10$ 终于送达（陈旧度 $t - \tau = 8 - 0 = 8$），设全局步长 $\eta_g = 0.3$：
   - **若不做陈旧度衰减（$a = 0$）**：服务器盲目采纳全额旧梯度：

$$
w^9 = w^8 - \eta_g \Delta_S = 9.80 - 0.3 \times (-10) = \mathbf{12.80}
$$

本来只差 $0.20$ 就收敛的模型，被一记过期的猛推直接越过极小值 $w^*=10$ 冲到右侧 $12.80$（误差反向扩大 $14\times$），紧接着后续节点又往左猛拉，引发剧烈锯齿震荡！
   - **启用多项式陈旧度衰减 $s(t-\tau) = (t - \tau + 1)^{-1.0}$（$a = 1.0$）**：过期 8 轮的增量被压缩为 $s(8) = (8 + 1)^{-1} = \frac{1}{9}$：

$$
w^9 = 9.80 - 0.3 \times \frac{1}{9} \times (-10) = 9.80 + 0.33 = \mathbf{10.13}
$$

若再放入 $K_{\text{buf}} = 5$ 的 FedBuff 缓冲区与另外 4 个新鲜梯度（$\Delta \approx -0.20$）求平均，有效步进变为 $0.3 \times \frac{0.33/0.3 + 4\times 0.20}{5} \approx +0.11 \implies w^9 = \mathbf{9.91}$，稳稳落入最优点邻域！

---

## 4. 非凸收敛界与带版本控制的服务端实现

在损失函数 $L$-光滑、随机梯度方差有界且最大陈旧度有界 $\Delta\tau \le \tau_{\max}$ 的非凸假设下，缓冲异步 SGD 经过 $T$ 次全局更新后的平均梯度范数上界满足[2, 8]：

$$
\frac{1}{T} \sum_{t=0}^{T-1} \mathbb{E}\big[\|\nabla F(w^t)\|_2^2\big] \le \mathcal{O}\left( \frac{1}{\sqrt{T K_{\text{buf}} Q}} + \frac{Q + \tau_{\max}^2}{T} \right)
$$

**工程读式结论**：第一项 $\frac{1}{\sqrt{T K_{\text{buf}} Q}}$ 是标准小批量并行加速项；第二项 $\frac{\tau_{\max}^2}{T}$ 是陈旧度惩罚项。只要最大陈旧度满足 **$\tau_{\max} = \mathcal{O}(T^{1/4})$**（即配置硬丢弃阈值 $\tau_{\max}$，拒绝滞后几百轮的僵尸包），异步聚合就能保持与同步 SGD 同阶的渐近收敛率。

下面给出可直接嵌入边缘联邦服务端（如自定义 Flower[5] 事件循环）的 **FedBuff 带陈旧度衰减、硬上限截断与速率限制**的核心聚合器实现：

```python
from dataclasses import dataclass, field
import torch


@dataclass
class BufferedUpdate:
    delta: dict[str, torch.Tensor]  # w_tau - w_client_new，与模型同 shape
    staleness: int                  # t - tau
    num_samples: int                # 客户端本地样本数 n_k


class FedBuffAggregator:
    def __init__(
        self,
        global_params: dict[str, torch.Tensor],
        buffer_size: int = 10,
        server_lr: float = 1.0,
        staleness_exp: float = 0.5,
        max_staleness: int = 30,
        max_delta_norm: float = 5.0,
    ):
        self.global_params = {k: v.clone() for k, v in global_params.items()}
        self.version: int = 0
        self.buffer_size = buffer_size
        self.server_lr = server_lr
        self.staleness_exp = staleness_exp
        self.max_staleness = max_staleness
        self.max_delta_norm = max_delta_norm
        self._buffer: list[BufferedUpdate] = []
        self._seen_clients_in_window: set[str] = set()

    def submit_client_model(
        self,
        client_id: str,
        base_version: int,
        client_params: dict[str, torch.Tensor],
        num_samples: int,
    ) -> tuple[bool, int]:
        """接收单个客户端模型并尝试触发缓冲聚合；返回 (是否触发了全局版本更新, 当前全局版本号)。"""
        staleness = self.version - base_version
        # 1. 拦截超过最大陈旧度上限的僵尸包，以及单缓冲窗口内高频刷屏的同一快节点
        if staleness < 0 or staleness > self.max_staleness:
            return False, self.version
        if client_id in self._seen_clients_in_window:
            return False, self.version

        # 2. 计算参数差值 delta = w_current_or_base? 注意客户端上报的是相对下载快照的变化，
        # 若服务端不存历史快照，客户端应直接上报 delta_k = w_tau - w_k_new 以省服务端内存
        delta = {k: client_params[k] for k in self.global_params}  # 此处约定传入已算好的 delta_k
        total_norm = torch.sqrt(sum(torch.sum(v.float() ** 2) for v in delta.values()))
        clip_coef = min(1.0, self.max_delta_norm / (float(total_norm) + 1e-12))
        clipped_delta = {k: v * clip_coef for k, v in delta.items()}

        self._buffer.append(BufferedUpdate(clipped_delta, staleness, num_samples))
        self._seen_clients_in_window.add(client_id)

        if len(self._buffer) >= self.buffer_size:
            self._step_global_model()
            return True, self.version
        return False, self.version

    def _step_global_model(self) -> None:
        # 按多项式陈旧度衰减 s(tau) = (t - tau + 1)^(-a) 加权归一化平均
        weights = [(u.staleness + 1) ** (-self.staleness_exp) for u in self._buffer]
        # 注意：FedBuff 原文采用除以固定 K_buf 配合衰减权重，避免全过期批次被归一化放大！
        for name in self.global_params:
            agg_delta = sum(
                w * u.delta[name] for w, u in zip(weights, self._buffer)
            ) / float(self.buffer_size)
            self.global_params[name] -= self.server_lr * agg_delta

        self._buffer.clear()
        self._seen_clients_in_window.clear()
        self.version += 1
```

> **实现关键细节**：在 `_step_global_model` 中，分母必须固定除以 `buffer_size`（即 $K_{\text{buf}}$）而非 `sum(weights)`！如果错误地按 `sum(weights)` 归一化，一旦某个缓冲批次碰巧全是 $\Delta\tau = 20$ 的慢节点，归一化会把本已衰减的过期步长重新放大回 $1.0$，瞬间引爆上节手算的过冲震荡[2]。客户端侧直接上传差值 $\Delta_k = w^\tau - w_{k,\text{new}}$，服务端便无需在内存中保留历史旧版本快照 $\{w^0, w^1, \dots, w^{t-\tau_{\max}}\}$。

---

## 5. 异步联邦在 IoT 部署中的三大失效边界与工程代价

1. **快节点频率垄断（Participation Skew）**：在纯异步或无准入限流的缓冲异步中，有线连接的高算力边缘盒每分钟可提交 30 次，而电池网关每小时只提交 1 次，全局损失函数实质上退化为对快节点分布的过拟合。**硬对策**：如上方代码所示，在同一缓冲窗口内禁止同一 `client_id` 重复入队，并在服务端按设备历史累计参与次数做反比采样冷却或重要性降权[4, 10]。
2. **稀疏压缩残差（Error Feedback）与异步陈旧度的双重过期**：当结合 DGC Top-K 梯度压缩[6]（只传 $1\%$ 最大分量，剩余 $99\%$ 留本地误差缓冲 $e_k$ 下轮补发）时，慢节点隔了几十个全局版本才再次被调度，其本地攒下的残差 $e_k$ 对应的参数位置早已面目全非，强行补发反而劣化精度。**硬对策**：一旦检测到本次拉取版本与上次提交版本跨度超过阈值（$t_{\text{now}} - t_{\text{last}} > \tau_{\text{reset}}$），客户端必须主动清零本地残差缓冲 $e_k \leftarrow 0$。
3. **恶意快节点高频投毒攻击面**：同步 FL 每轮每台恶意设备最多占 $1/m$ 票；异步 FL 中攻击者可伪造零计算耗时，以毫秒级间隔疯狂向服务端灌入带后门的伪造梯度抢占缓冲槽。**硬对策**：必须同时强制执行**单客户端最小提交时间间隔限流（Rate Limiting）**、**$\ell_2$ 范数硬裁剪（`max_delta_norm`）**以及设备硬件身份证书绑定。

## 参考文献

[1] C. Xie, S. Koyejo, and I. Gupta, "Asynchronous Federated Optimization," *arXiv preprint arXiv:1903.03934* (OPT2020: 12th Annual Workshop on Optimization for Machine Learning at NeurIPS), 2019.

[2] J. Nguyen, K. Malik, H. Zhan, A. Yousefpour, M. Rabbat, M. Malek, and D. Huba, "Federated Learning with Buffered Asynchronous Aggregation," in *Proc. 25th Int. Conf. Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 151, pp. 3581–3607, 2022.

[3] H. B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. Agüera y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. 20th Int. Conf. Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 54, pp. 1273–1282, 2017.

[4] D. Huba et al., "PAPAYA: Practical, Private, and Scalable Federated Learning," in *Proc. Machine Learning and Systems (MLSys)*, vol. 4, pp. 814–832, 2022.

[5] D. J. Beutel et al., "Flower: A Friendly Federated Learning Research Framework," *arXiv preprint arXiv:2007.14390*, 2020.

[6] Y. Lin, S. Han, H. Mao, Y. Wang, and W. J. Dally, "Deep Gradient Compression: Reducing the Communication Bandwidth for Distributed Training," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2018.

[7] P. Kairouz et al., "Advances and Open Problems in Federated Learning," *Foundations and Trends in Machine Learning*, vol. 14, no. 1–2, pp. 1–210, 2021.

[8] J. Wang et al., "A Field Guide to Federated Optimization," *arXiv preprint arXiv:2107.06917*, 2021.

[9] K. Bonawitz et al., "Towards Federated Learning at Scale: System Design," in *Proc. Machine Learning and Systems (MLSys)*, vol. 1, pp. 374–388, 2019.

[10] J. So, K. Hsieh, B. Arzani, S. Noghabi, S. Avestimehr, and R. Chandra, "FedSpace: An Efficient Federated Learning Framework at Satellites and Ground Stations," *arXiv preprint arXiv:2202.01267*, 2022.
