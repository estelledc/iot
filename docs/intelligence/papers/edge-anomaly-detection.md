---
schema_version: '1.0'
id: edge-anomaly-detection
title: 边缘异常检测：Autoencoder 与 Isolation Forest
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - model-compression-edge
tags:
  - 异常检测
  - Autoencoder
  - Isolation Forest
  - TinyML
  - 预测性维护
  - 边缘推理
  - 半监督
---
# 边缘异常检测：Autoencoder 与 Isolation Forest

在工业电机轴承监测、配电柜热故障预警和管网压力监控中，边缘传感器每时每刻都在产生连续波形。以采样率 $1\text{ kHz}$ 的三轴数字加速度计为例，单个测点每天产生 $3 \times 1000 \times 86400 = 2.592 \times 10^8$ 个采样值（16-bit 原始数据约 $518\text{ MB/天}$）。这套系统在工程落地上卡在两个硬约束上：

1. **故障样本极度稀缺且形态开放**：设备 $99.9\%$ 以上的运行时间处于正常态，内圈点蚀、外圈剥落、转子不对中或基座松动等真实故障不仅样本极少，还会随负载变化冒出从未标注过的新故障模式。依赖正负样本均衡训练的二分类监督模型面对未知异常会直接漏报。
2. **上行带宽与电池能耗不允许全量回传**：低功耗广域网（LoRaWAN / NB-IoT）吞吐仅有数百 bps 到数十 kbps，连续回传高频波形既发不动，也会在几天内耗尽电池。

边缘异常检测的核心解法是**只在本地学习正常数据分布**（半监督单类学习或无监督离群检测）：正常窗口只在本地更新统计摘要或静默丢弃，唯有偏离正常流形的异常窗口才唤醒射频模块上报特征与原始片段[3][8]。本文深入拆解边缘侧最常用的两类主力算法——**基于重构误差的自编码器（Autoencoder, AE）**与**基于随机空间切分的孤立森林（Isolation Forest, IF）**，算清它们在微控制器（MCU）上的内存与计算账本，并给出动态阈值与失效边界。

---

## 1. 传感器异常的三类物理形态与建模选型

传感器数据中的异常按时间跨度与通道关系分为三类，直接决定前端特征窗口怎么切：

| 异常类型 | 信号层面的具体表现 | 典型物理诱因 | 单点阈值能否检出 |
| :--- | :--- | :--- | :--- |
| **点异常（Point Anomaly）** | 单个或极少数采样点幅值越界（如温度从 $42^\circ\text{C}$ 单点跳到 $135^\circ\text{C}$） | 电磁脉冲干扰（EMI）、ADC 总线位翻转、瞬态冲击 | 能（$3\sigma$ 或上下限硬阈值即可） |
| **上下文异常（Contextual Anomaly）** | 幅值本身在历史合法区间内，但在当前工况或跨通道关系下违背物理规律 | 电机空载电流 $0.5\text{ A}$ 正常，但此时绕组温升却达满载时的 $85^\circ\text{C}$ | 不能（需多变量联合建模或工况条件输入） |
| **集体异常（Collective Anomaly）** | 每个采样点幅值都不越界，但连续一段子序列的周期、相位或频谱包络改变 | 轴承早期微点蚀引发周期性微弱冲击调制、心电节律失常 | 不能（需滑动时间窗提取时频特征或序列重构） |

对应地，边缘端两条主流技术路线分工明确：

- **Isolation Forest（孤立森林）**：吃进去的是**手工提取的低维时频统计特征向量**（如每窗提取的均方根 RMS、峭度、峰值因子、频带能量比），树结构导出为静态只读数组后**运行时 SRAM 占用不到 $1\text{ KB}$**，推理耗时在微秒至亚毫秒级，适合无浮点协处理器或极小内存 MCU[1]。
- **Autoencoder / VAE（自编码器）**：直接吃进去**多通道滑动窗口波形或二维时频谱张量**，通过瓶颈层压缩自动捕获跨通道相位耦合与波形形态，检测集体异常与跨通道失配能力更强，经 INT8 量化后可在数十 KB SRAM 的 Cortex-M4F / ESP32-S3 上毫秒级运行[2][8]。

---

## 2. Autoencoder 与 VAE 重构误差机制

### 2.1 输入 → 瓶颈压缩 → 重构输出信号流

设多通道传感器经滑动窗口切分后的输入张量为 $x \in \mathbb{R}^{C \times L}$，其中 $C$ 为传感器通道数（如三轴振动 + 电机电流，$C=4$），$L$ 为时间窗长度（如 $1\text{ kHz}$ 下取 $L=256$ 点，对应 $256\text{ ms}$）。训练阶段**仅使用正常工况窗口** $\mathcal{D}_{\text{norm}}$：

1. **编码器（Encoder）** $f_\theta: \mathbb{R}^{C \times L} \to \mathbb{R}^d$ 将高维输入压缩至低维瓶颈潜变量（Latent Vector）：

    $$z = f_\theta(x) \in \mathbb{R}^d, \quad d \ll C \times L$$

    由于瓶颈维度 $d$（例如 $d=16$，相对输入 $4 \times 256 = 1024$ 压缩了 $64$ 倍）严格受限，网络无法靠死记硬背记住每个点的随机热噪声，只能把容量分配给正常信号的主频谐波与跨通道固定耦合关系。
2. **解码器（Decoder）** $g_\phi: \mathbb{R}^d \to \mathbb{R}^{C \times L}$ 从潜变量还原输入波形：

    $$\hat{x} = g_\phi(z) = g_\phi(f_\theta(x)) \in \mathbb{R}^{C \times L}$$

3. **重构误差异常分数（Anomaly Score）**：计算输入与重构波形的均方误差（MSE）：

    $$s_{\text{AE}}(x) = \frac{1}{C L} \|x - g_\phi(f_\theta(x))\|_2^2 = \frac{1}{C L} \sum_{c=1}^{C} \sum_{t=1}^{L} \left(x_{c,t} - \hat{x}_{c,t}\right)^2$$

训练时最小化正常训练集上的 $\mathbb{E}_{x \sim \mathcal{D}_{\text{norm}}}[s_{\text{AE}}(x)]$。部署推理时，当未知故障信号（如高频冲击谐波或跨通道相位反转）进入编码器，$f_\theta$ 与 $g_\phi$ 未在正常流形中学过该基底，还原出的 $\hat{x}$ 仍偏向正常平滑波形，导致残差 $\|x - \hat{x}\|_2^2$ 急剧放大。

### 2.2 变分自编码器（VAE）的概率扩展

普通确定性 AE 只给点估计残差，不刻画正常特征空间的密度边界。**变分自编码器（VAE）**[2] 让编码器输出潜变量高斯后验分布的均值 $\mu_\theta(x) \in \mathbb{R}^d$ 与对数方差 $\log \sigma_\theta^2(x) \in \mathbb{R}^d$，通过重参数化 $z = \mu_\theta(x) + \sigma_\theta(x) \odot \epsilon$（$\epsilon \sim \mathcal{N}(0, I)$）采样重构。其单样本负证据下界（Negative ELBO）天然组合成两项异常判据：

$$s_{\text{VAE}}(x) = \underbrace{\frac{1}{C L} \|x - g_\phi(\mu_\theta(x))\|_2^2}_{\text{输出空间重构残差}} + \beta \cdot \underbrace{\frac{1}{2} \sum_{j=1}^{d} \left(\mu_{\theta,j}^2(x) + \sigma_{\theta,j}^2(x) - 1 - \log \sigma_{\theta,j}^2(x)\right)}_{\mathrm{KL}(q_\theta(z|x)\,\|\,\mathcal{N}(0, I))\text{ 潜空间先验偏离度}}$$

边缘推理时为消除随机采样抖动并省去随机数开销，直接取后验均值 $z = \mu_\theta(x)$ 做确定性前向传播即可同时拿到重构残差与潜空间 KL 偏离度（$\beta$ 常取 $0.05\sim 0.2$）。

---

## 3. Isolation Forest 空间切分与路径长度公式

### 3.1 随机切分树（iTree）构建与推理

孤立森林（Liu et al., ICDM 2008）[1] 不算距离也不算密度，直接利用异常点“**数量少且特征值偏离正常簇**”的几何性质：

- **输入**：从时间窗提取的统计特征向量 $u \in \mathbb{R}^F$（例如三轴振动提取 RMS、峰值、峭度、主频等 $F=12$ 个标量）。
- **单棵孤立树（iTree）构建**：从无标签（或纯正常）历史集中无放回随机抽取 $\psi$ 个子样本（原论文实证 $\psi = 256$ 即达性能饱和，无需全量数据[1]）。在每个内部节点：
  1. 从 $F$ 个特征中均匀随机挑一个特征维度 $q \in \{1, \dots, F\}$；
  2. 在当前节点样本集的第 $q$ 维最小值与最大值之间，均匀随机选一个切分阈值 $p \sim \mathcal{U}(\min u_q, \max u_q)$；
  3. $u_q < p$ 走左子树，$u_q \ge p$ 走右子树，递归直至节点只剩 $1$ 个样本（或所有样本值相同），或树深达到高度上限 $h_{\max} = \lceil \log_2 \psi \rceil$（$\psi=256$ 时 $h_{\max}=8$）。
- **路径长度与归一化异常分数**：集成 $T$ 棵独立随机树（标准配置 $T=100$）。设测试样本 $u$ 在第 $k$ 棵树中从根走到终止叶节点经过的边数为 $e_k$，若终止叶节点内仍含 $n_{\text{leaf}} > 1$ 个训练样本，则加上未展开子树的期望深度补偿 $c(n_{\text{leaf}})$，单树有效路径长为 $h_k(u) = e_k + c(n_{\text{leaf}})$。全森林归一化异常分数定义为[1]：

$$s(u, \psi) = 2^{-\frac{E[h(u)]}{c(\psi)}}, \quad E[h(u)] = \frac{1}{T}\sum_{k=1}^{T} h_k(u)$$

其中归一化分母 $c(\psi)$ 是含 $\psi$ 个节点的二叉搜索树（BST）未命中查找的平均路径长度（当 $\psi > 2$ 时）：

$$c(\psi) = 2 H(\psi - 1) - \frac{2(\psi - 1)}{\psi}, \quad H(i) \approx \ln(i) + 0.5772156649$$

（当 $\psi = 2$ 时 $c(2)=1$；当 $\psi < 2$ 时 $c(\psi)=0$；常数 $0.5772156649$ 为欧拉-马歇罗尼常数）。

公式每一项的物理判读非常直观：

- 若 $u$ 是显著异常点，在树根附近 $1\sim 2$ 刀就会被切进单样本叶节点，$E[h(u)] \to 0 \implies s(u, \psi) \to 2^0 = 1.0$；
- 若 $u$ 位于密集正常簇中心，平均切分深度接近随机 BST 期望深度 $E[h(u)] \approx c(\psi) \implies s(u, \psi) \approx 2^{-1} = 0.5$；
- 若整批数据得分普遍 $\le 0.55$，说明数据集中不存在显著离群样本。训练时间复杂度仅为 $O(T \psi \log \psi)$，单次推理仅需在 $T$ 棵深度不超过 $\lceil \log_2 \psi \rceil$ 的树中做标量比较，复杂度为恒定的 **$O(T \log \psi)$**。

---

## 4. 最小可跟算例与 MCU 硬件内存账本

### 4.1 手算算例：从路径长度到异常判定

在采样率 $1\text{ kHz}$ 的电机轴承监测节点上，设孤立森林超参数为标准值 $\psi = 256, T = 100$：

1. **先算归一化基准深度 $c(256)$**：

    $$H(255) \approx \ln(255) + 0.577216 = 5.541264 + 0.577216 = 6.118480$$

    $$c(256) = 2 \times 6.118480 - \frac{2 \times 255}{256} = 12.236960 - 1.992188 = 10.2448$$

2. **正常工况窗口 $u_{\text{norm}}$**（RMS $= 1.12\text{ m/s}^2$，峭度 $= 3.04$）：在 $100$ 棵树中普遍落到第 $8$ 层叶节点（叶内残余样本均值使补偿后 $E[h(u_{\text{norm}})] = 9.85$）：

    $$s(u_{\text{norm}}, 256) = 2^{-9.85 / 10.2448} = 2^{-0.9615} = 0.5135 < 0.65 \implies \text{判定正常}$$

3. **轴承外圈早期点蚀冲击窗口 $u_{\text{fault}}$**（RMS 仅微升至 $1.35\text{ m/s}^2$，但周期性微冲击使峭度跳至 $8.90$）：凡是抽中峭度维度的树在第 $1\sim 2$ 层即将其切出，实测 $100$ 棵树平均有效路径长 $E[h(u_{\text{fault}})] = 2.05$：

    $$s(u_{\text{fault}}, 256) = 2^{-2.05 / 10.2448} = 2^{-0.2001} = 0.8705 > 0.65 \implies \text{触发异常告警}$$

### 4.2 嵌入式内存与延迟硬账本（破除“IF 占 MB 级 RAM”误区）

许多工程师在 PC 上用 `scikit-learn` 测出 `IsolationForest` 对象占数 MB 内存，误以为 MCU 跑不动。实际上 Python 对象包含大量指针与元数据；在嵌入式端将训练好的树导出为**扁平定长 C 结构体数组**并放入只读 Flash（XIP 原地执行）后，SRAM 开销极小：

- **Isolation Forest（$T=100, \psi=256, h_{\max}=8$）**：
  - 单棵深度截断为 $8$ 的二叉树最多含 $2^{8+1}-1 = 511$ 个节点（实测平均约 $180\sim 260$ 个有效节点）。
  - 每个节点定义紧凑结构体：`int8_t feat_idx`（1B，叶节点标 `-1`）、`uint16_t left`（2B）、`uint16_t right`（2B）、`float split_or_depth`（4B，内部节点存切分阈值，叶节点预存 $e + c(n_{\text{leaf}})$），共 $9\sim 12\text{ Bytes/节点}$。
  - **Flash 只读占用**：按平均 $220$ 节点/树 $\times 12\text{ B} \times 100$ 棵树 $= \mathbf{264\text{ KB Flash}}$（若剪枝到 $T=50, \psi=128$ 则仅需 **$75\text{ KB Flash}$**）。
  - **SRAM 运行时占用**：仅需保存当前 1 帧特征向量（$12 \times 4\text{ B} = 48\text{ B}$）与栈上循环变量，**运行时模型 SRAM 占用 $< 256\text{ Bytes}$**！单次推理最多做 $100 \times 8 = 800$ 次浮点比较，在 $64\text{ MHz}$ Cortex-M4F 上耗时 **$< 40\,\mu\text{s}$**。
- **INT8 1D-CNN Autoencoder（输入 $3 \times 256$，对称三层卷积 $3 \to 16 \to 32 \to 8$，核宽 $5$）**：
  - **Flash 只读权重**：编码器+解码器总参数约 $9,600$ 个，INT8 量化后权重 + 偏置约 **$10.5\text{ KB Flash}$**。
  - **SRAM 激活缓冲区（Tensor Arena）**：TFLite Micro 复用相邻两层最大张量（输入层 $3\times 256 = 768\text{ B}$，第一层激活 $16\times 256 = 4096\text{ B}$，第二层激活 $32\times 128 = 4096\text{ B}$），双缓冲峰值仅 **$8.2\text{ KB}$，总 `tensor_arena` 分配 $14\sim 16\text{ KB}$ SRAM 即可运行**，单次推理约 $1.1\text{ M MACs}$，在 Cortex-M4F（CMSIS-NN）上耗时约 **$6\sim 9\text{ ms}$**[8]。

---

## 5. 参考实现：1D-CNN 自编码器与嵌入式扁平树推理

```python
import numpy as np
import torch
import torch.nn as nn


class SensorConv1dAE(nn.Module):
    """面向多通道传感器窗口 [B, C, L] 的轻量 1D-CNN 自编码器"""

    def __init__(self, in_channels: int = 3, seq_len: int = 256, latent_dim: int = 12):
        super().__init__()
        assert seq_len % 4 == 0, "seq_len 需被 4 整除以对齐下采样与转置卷积长度"
        mid_len = seq_len // 4
        self.encoder = nn.Sequential(
            nn.Conv1d(in_channels, 16, kernel_size=5, stride=2, padding=2),  # -> [B, 16, L/2]
            nn.ReLU(),
            nn.Conv1d(16, 32, kernel_size=5, stride=2, padding=2),           # -> [B, 32, L/4]
            nn.ReLU(),
            nn.Flatten(),
            nn.Linear(32 * mid_len, latent_dim),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, 32 * mid_len),
            nn.ReLU(),
            nn.Unflatten(1, (32, mid_len)),
            nn.ConvTranspose1d(32, 16, kernel_size=4, stride=2, padding=1),  # -> [B, 16, L/2]
            nn.ReLU(),
            nn.ConvTranspose1d(16, in_channels, kernel_size=4, stride=2, padding=1),  # -> [B, C, L]
        )

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        z = self.encoder(x)
        return self.decoder(z), z

    @torch.no_grad()
    def anomaly_score(self, x: torch.Tensor) -> torch.Tensor:
        """返回每个窗口的归一化 L2 重构均方误差: shape [B]"""
        x_hat, _ = self.forward(x)
        return ((x - x_hat) ** 2).mean(dim=(1, 2))


def calibrate_quantile_threshold(scores_val: np.ndarray, q: float = 0.995) -> float:
    """用正常验证集高分位数标定阈值（避免非高斯长尾残差下均值+3σ大量误报）"""
    return float(np.quantile(scores_val, q))


def bst_avg_path_length(n: int) -> float:
    """Liu et al. ICDM 2008 公式 (2): 样本数为 n 的 BST 平均未命中路径长 c(n)"""
    if n <= 1:
        return 0.0
    if n == 2:
        return 1.0
    harmonic = np.log(n - 1.0) + 0.5772156649
    return float(2.0 * harmonic - 2.0 * (n - 1.0) / n)


def flat_iforest_score(features: np.ndarray, flat_trees: list[np.ndarray], psi: int = 256) -> float:
    """
    模拟 MCU 侧零动态内存分配的扁平数组 Isolation Forest 推理
    每棵树为形状 [num_nodes, 4] 的只读数组: [feat_idx, left_idx, right_idx, split_or_leaf_depth]
    当 feat_idx < 0 时表示叶节点，第 4 列已预存 e + c(n_leaf)
    """
    total_depth = 0.0
    for tree in flat_trees:
        idx = 0
        while True:
            feat_idx = int(tree[idx, 0])
            if feat_idx < 0:
                total_depth += float(tree[idx, 3])
                break
            if features[feat_idx] < tree[idx, 3]:
                idx = int(tree[idx, 1])
            else:
                idx = int(tree[idx, 2])
    mean_depth = total_depth / len(flat_trees)
    return float(2.0 ** (-mean_depth / bst_avg_path_length(psi)))
```

---

## 6. 主流边缘异常检测方法横向对照

在工业多传感器基准（如含 51 个传感器与执行器的 SWaT 水处理安全测试床[7]、NASA 航天器遥测集 SMAP/MSL[5]）与微控制器内存实测[8]上，各范式的工程取舍边界如下：

| 方法 | 输入表示 | 单次推理复杂度 | MCU 端 Flash / SRAM 量级 | 核心优势 | 主要短板 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Isolation Forest**[1] | 时频统计特征 $\mathbb{R}^F$ | $O(T \log \psi)$ | $75\sim 300\text{ KB}$ / $<1\text{ KB}$ | 免反向传播、亚毫秒推理、无 GPU 可快速重训 | 轴平行切分对多通道线性/相位耦合异常不敏感 |
| **1D-CNN AE（INT8）**[8] | 多通道原始窗 $\mathbb{R}^{C\times L}$ | $O(C L K d)$ | $10\sim 80\text{ KB}$ / $12\sim 48\text{ KB}$ | 自动学局部波形与跨通道耦合，Flash 极省 | 瓶颈维过大易发生恒等映射泛化，需离线 GPU/网关训练 |
| **LSTM-AE / USAD**[4][9] | 多变量时间序列 $\mathbb{R}^{L\times C}$ | $O(L d^2)$ | $100\sim 500\text{ KB}$ / $64\sim 256\text{ KB}$ | 擅长捕获长跨度慢变时序依赖 | 顺序步进延迟高，MCU 量化与算子支持不如 Conv1D |
| **OC-SVM（RBF 核）**[6] | 标准化特征 $\mathbb{R}^F$ | $O(N_{\text{sv}} F)$ | 随支持向量数线性膨胀 | 小样本紧致边界清晰 | 支持向量多时内存与耗时随训练集规模增大，对核参数 $\nu, \gamma$ 极敏感 |

---

## 7. 失效边界与工程代价

1. **AE 的“恒等映射捷径（Identity Shortcut）”导致漏报**：如果为了追求训练集低 MSE 而把瓶颈维 $d$ 设得过大，或者在编码器与解码器之间加了 U-Net 式的跳跃连接（Skip Connection），网络会退化为直接复制局部高频分量——连从未见过的尖峰故障也能完美重构，异常分数反而拉不开差距。工程上必须保持压缩比 $\frac{C \times L}{d} \ge 16$，并严禁无约束残差直连。
2. **孤立森林的轴平行切分盲区（Axis-Parallel Blind Spot）**：标准 IF 每次只选**单一特征轴**垂直切一刀。当两路传感器满足强物理线性关系（例如正常态满足“加热功率 $P$ 与温升 $\Delta T$ 成正比”），某个异常点 $(P_{\text{low}}, \Delta T_{\text{high}})$ 在 $P$ 轴投影正常、在 $\Delta T$ 轴投影也处于历史满载合法范围内，标准 IF 需要很深的树才能将其剥离，异常分显著偏低。遇到跨传感器守恒律异常时，需在特征层显式构造物理残差项（如 $\Delta T / (P + \epsilon)$）或改用多通道 AE。
3. **多工况切换与固定 $3\sigma$ 阈值崩塌**：重构误差 $s_{\text{AE}}(x)$ 天然右偏非负（近似卡方或重尾分布），盲目套用高斯假设下的 $\mu + 3\sigma$ 会导致高误报；更严重的是变频电机从 $1500\text{ rpm}$ 切到 $3000\text{ rpm}$ 时振动基线整体抬升，单一固定阈值必疯狂误报。工程落地应读取 PLC/控制器工况状态字做**分工况分桶高分位数阈值**，或引入 Hundman et al. (KDD 2018)[5] 的非参数动态阈值（NDT / EWMA 平滑残差）并配连续 $K$ 帧触发防抖（Debounce）。

## 参考文献

[1] F. T. Liu, K. M. Ting, and Z.-H. Zhou, "Isolation Forest," in *Proc. IEEE ICDM*, 2008, pp. 413–422.
[2] J. An and S. Cho, "Variational Autoencoder based Anomaly Detection using Reconstruction Probability," *SNU Data Mining Center Tech. Rep.*, 2015.
[3] G. Pang, C. Shen, L. Cao, and A. van den Hengel, "Deep Learning for Anomaly Detection: A Review," *ACM Computing Surveys*, vol. 54, no. 2, pp. 1–38, 2021.
[4] J. Audibert, P. Michiardi, F. Guyard, S. Marti, and M. A. Zuluaga, "USAD: UnSupervised Anomaly Detection on Multivariate Time Series," in *Proc. ACM SIGKDD*, 2020, pp. 3395–3404.
[5] K. Hundman, V. Constantinou, C. Laporte, I. Colwell, and T. Soderstrom, "Detecting Spacecraft Anomalies Using LSTMs and Nonparametric Dynamic Thresholding," in *Proc. ACM SIGKDD*, 2018, pp. 387–395.
[6] Y. Zhao, Z. Nasrullah, and Z. Li, "PyOD: A Python Toolbox for Scalable Outlier Detection," *Journal of Machine Learning Research*, vol. 20, no. 96, pp. 1–7, 2019.
[7] J. Goh, S. Adepu, K. N. Junejo, and A. Mathur, "A Dataset to Support Research in the Design of Secure Water Treatment Systems (SWaT)," in *Proc. CRITIS*, 2017, pp. 88–99.
[8] C. Banbury et al., "MLPerf Tiny Benchmark," in *Proc. NeurIPS Datasets and Benchmarks Track*, 2021.
[9] P. Malhotra, A. Ramakrishnan, G. Anand, L. Vig, P. Agarwal, and G. Shroff, "LSTM-based Encoder-Decoder for Multi-sensor Anomaly Detection," in *ICML Anomaly Detection Workshop*, 2016.
