---
schema_version: '1.0'
id: knowledge-distillation-edge
title: 知识蒸馏在边缘部署的应用
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 24
prerequisites:
  - model-compression-edge
  - neural-network-quantization-int8
tags:
- 知识蒸馏
- 软标签
- 自蒸馏
- 数据无关蒸馏
- LLM蒸馏
- 边缘AI
- FitNets
- MiniLLM
---
# 知识蒸馏在边缘部署的应用

受限于几百 KB 的片上 SRAM 或几瓦特的边缘板功耗，部署到端侧的模型往往只有几十万到几百万参数（如 MobileNetV2-$0.5\times$、微型 1D-CNN 或 1B 级小语言模型）。直接用硬标签（one-hot 真值）从头训练这类极小容量网络，极易陷入局部欠拟合或过拟合高频噪声，同架构精度显著落后于大模型。**知识蒸馏（Knowledge Distillation, KD）**在离线训练阶段引入高容量教师网络（Teacher），用教师输出的连续概率分布与中间层表征引导轻量学生网络（Student）收敛，**在推理期完全卸除教师与对齐分支，实现端侧零额外算力与零额外内存开销的精度拉升**。

---

## 1 温度软标签与梯度缩放 $\propto 1/T^2$ 完整推导

### 1.1 为什么硬标签浪费了监督信号？

在 $K$ 分类任务中，标准独热硬标签 $y \in \{0, 1\}^K$ 对所有负类一视同仁地赋 $0$。然而一张“金毛犬”图像在训练充分的 ResNet-50 教师输出端，未归一化对数几率（Logits）$z^t \in \mathbb{R}^K$ 可能满足 $z^t_{\text{犬}} = 8.2,\; z^t_{\text{狼}} = 3.1,\; z^t_{\text{卡车}} = -6.4$。经过常规 $T=1$ 的 Softmax 后，$\exp(-14.6)$ 级别的非目标类概率被指数函数压扁到 $10^{-3}\text{--}10^{-7}$，梯度中几乎无法体现“犬与狼共享毛发肢体特征、但与卡车截然不同”的类间相似性几何结构（Hinton et al., 2015 [1]）。

为此，Hinton KD 引入温度系数 $T > 1$ 对师生两侧的 Logits $z^t, z^s \in \mathbb{R}^K$ 同步平滑：

$$p_i^t(T) = \frac{\exp(z_i^t / T)}{\sum_{j=1}^K \exp(z_j^t / T)}, \qquad p_i^s(T) = \frac{\exp(z_i^s / T)}{\sum_{j=1}^K \exp(z_j^s / T)}$$

### 1.2 为什么 KL 散度项前必须乘以 $T^2$？

定义高温软标签之间的 Kullback-Leibler（KL）散度损失（教师参数冻结，熵项 $\sum_i p_i^t(T)\log p_i^t(T)$ 对学生求导为常数）：

$$\mathcal{L}_{\mathrm{KD}}(z^s, z^t; T) = \mathrm{KL}\!\left(p^t(T) \,\|\, p^s(T)\right) = \sum_{i=1}^K p_i^t(T) \log \frac{p_i^t(T)}{p_i^s(T)}$$

对学生第 $k$ 个 Logit $z_k^s$ 求偏导。利用 $\frac{\partial \log p_i^s(T)}{\partial z_k^s} = \frac{1}{T}\big(\delta_{ik} - p_k^s(T)\big)$ 及 $\sum_{i=1}^K p_i^t(T) = 1$：

$$\frac{\partial \mathcal{L}_{\mathrm{KD}}}{\partial z_k^s} = -\sum_{i=1}^K p_i^t(T) \cdot \frac{1}{T}\big(\delta_{ik} - p_k^s(T)\big) = \frac{1}{T}\big(p_k^s(T) - p_k^t(T)\big)$$

考察高温极限 $T \gg |z_i|$，对指数项做一阶泰勒展开 $\exp(z_i / T) \approx 1 + z_i / T$：

$$\frac{\partial \mathcal{L}_{\mathrm{KD}}}{\partial z_k^s} \approx \frac{1}{T}\left(\frac{1 + z_k^s / T}{K + \frac{1}{T}\sum_{j=1}^K z_j^s} - \frac{1 + z_k^t / T}{K + \frac{1}{T}\sum_{j=1}^K z_j^t}\right)$$

假设每条样本的 Logits 已去均值（即 $\sum_{j=1}^K z_j^s = \sum_{j=1}^K z_j^t = 0$），分母化简为 $K$，立刻得到：

$$\frac{\partial \mathcal{L}_{\mathrm{KD}}}{\partial z_k^s} \approx \frac{1}{K T^2}\big(z_k^s - z_k^t\big)$$

这个推导揭示了两个核心机制：
1. **高温 KD 在渐近意义上等价于零均值 Logits 的 $L_2$ 回归**，同时由于低温区保留了指数抑制，不会像纯 Logits MSE 那样强迫学生去拟合教师在极负值噪声维度（如 $-12.0$ vs $-8.0$）上的无意义差异。
2. **软标签梯度幅值按 $\propto 1/T^2$ 衰减**！与此同时，常规 $T=1$ 的硬标签交叉熵损失 $\mathcal{L}_{\mathrm{CE}}(y, p^s(1)) = -\sum_i y_i \log p_i^s(1)$ 对 $z_k^s$ 的梯度为 $p_k^s(1) - y_k \sim \mathcal{O}(1)$，与 $T$ 无关。如果不补偿系数，当设 $T = 4$ 时，软标签梯度会被硬生生缩小 $16$ 倍，当设 $T = 10$ 时缩小 $100$ 倍，反向传播几乎完全退化为纯硬标签训练！

因此，工程代码中的标准蒸馏总损失**必须显式乘回 $T^2$**：

$$\mathcal{L}_{\mathrm{total}} = (1 - \alpha)\,\mathcal{L}_{\mathrm{CE}}\!\left(y,\; p^s(1)\right) + \alpha T^2\,\mathrm{KL}\!\left(p^t(T) \,\|\, p^s(T)\right)$$

### 1.3 最小手算算例：$T=1$ 与 $T=4$ 的概率平滑及梯度核对

取三分类问题（类别 $1$ 为真值 $y = [1, 0, 0]$），令零均值教师 Logits $z^t = [4.0, 1.0, -5.0]$，当前学生 Logits $z^s = [2.0, 2.0, -4.0]$：

- **当 $T = 1$ 时**：
    - $p^t(1) = \frac{[e^4, e^1, e^{-5}]}{54.598 + 2.718 + 0.0067} = [0.9525,\; 0.0474,\; 0.0001]$（第 3 类概率仅万分之一，几乎消失）；
    - $p^s(1) = \frac{[e^2, e^2, e^{-4}]}{7.389 + 7.389 + 0.0183} = [0.4994,\; 0.4994,\; 0.0012]$；
    - 硬标签梯度 $\nabla_{z^s}\mathcal{L}_{\mathrm{CE}} = p^s(1) - y = [-0.5006,\; +0.4994,\; +0.0012]$。
- **当 $T = 4$ 时**：
    - $z^t / 4 = [1.0,\; 0.25,\; -1.25] \implies p^t(4) = \frac{[2.7183,\; 1.2840,\; 0.2865]}{4.2888} = [0.6338,\; 0.2994,\; 0.0668]$（类间层次 $0.63 : 0.30 : 0.07$ 清晰浮现）；
    - $z^s / 4 = [0.5,\; 0.5,\; -1.0] \implies p^s(4) = \frac{[1.6487,\; 1.6487,\; 0.3679]}{3.6653} = [0.4498,\; 0.4498,\; 0.1004]$；
    - **未乘 $T^2$ 的原始 KL 梯度**：$\frac{1}{4}\big(p^s(4) - p^t(4)\big) = [-0.0460,\; +0.0376,\; +0.0084]$，幅值仅为硬标签梯度（$0.50$）的不到 $1/10$；
    - **乘回 $T^2 = 16$ 后的有效梯度**：$16 \times [-0.0460,\; +0.0376,\; +0.0084] = [-0.7360,\; +0.6016,\; +0.1344]$，恢复到与硬标签同量级的 $\mathcal{O}(1)$ 尺度，且第 3 类获得了 $+0.1344$ 的明确抑制信号（比硬标签的 $+0.0012$ 强百倍）。

---

## 2 中间特征投影对齐与蒸馏谱系

对目标检测、语义分割和低信噪比传感器流而言，仅在最终分类头对齐 Logits 无法约束浅层空间特征。中间表示蒸馏必须在**师生张量形状不一致**的前提下构建可微投影映射。

### 2.1 张量变换链：FitNets 投影对齐 vs 注意力图对齐

设输入 mini-batch 为 $B$ 张 $224 \times 224$ 图像，教师为 ResNet-50，学生为部署在边缘 NPU 上的 MobileNetV2-$1.0\times$，选取下采样 $16\times$（特征图空间尺寸 $14 \times 14$）的中间 Stage 对齐：
- 教师 Stage 3 输出特征图：$F_t \in \mathbb{R}^{B \times 1024 \times 14 \times 14}$；
- 学生对应块输出特征图：$F_s \in \mathbb{R}^{B \times 96 \times 14 \times 14}$。

由于通道维 $96 \neq 1024$，直接相减在维度上非法。两类主流对齐算子处理如下：

1. **FitNets 卷积回归投影（Romero et al., ICLR 2015 [2]）**：
    在学生特征 $F_s$ 上外接一个可学习的 $1 \times 1$ 卷积投影器（Regressor，参数权重 $W_r \in \mathbb{R}^{1024 \times 96 \times 1 \times 1}$，仅 $98{,}304$ 个训练期参数；若师生空间分辨率也不同，如 $28 \times 28$ 对 $14 \times 14$，则改用 stride=2 的 $3 \times 3$ 卷积）：

    $$\hat{F}_s = \mathrm{Conv}_{1\times 1}(F_s) \in \mathbb{R}^{B \times 1024 \times 14 \times 14}, \qquad \mathcal{L}_{\mathrm{FitNet}} = \frac{1}{B \cdot 1024 \cdot 14 \cdot 14} \left\| \frac{F_t}{\|F_t\|_2} - \frac{\hat{F}_s}{\|\hat{F}_s\|_2} \right\|_F^2$$

    训练收敛后**直接删掉投影层 $W_r$**，导出给边缘推理引擎的仍然是纯净的 $96$ 通道 MobileNetV2。

2. **空间注意力迁移（Attention Transfer, AT, Zagoruyko & Komodakis, ICLR 2017 [3]）**：
    完全不引入任何可学习投影权重，直接沿通道维 $C$ 求激活绝对值的 $p$ 次幂之和（常取 $p=2$），把任意通道数的特征图压成单通道空间显著图：

    $$A(F_t) = \sum_{c=1}^{1024} |F_{t,:,c,:,:}|^2 \in \mathbb{R}^{B \times 14 \times 14}, \qquad A(F_s) = \sum_{c=1}^{96} |F_{s,:,c,:,:}|^2 \in \mathbb{R}^{B \times 14 \times 14}$$

    对展平后的空间向量 $\mathbf{a}_t, \mathbf{a}_s \in \mathbb{R}^{B \times 196}$ 做 $L_2$ 归一化并最小化 $\left\| \frac{\mathbf{a}_t}{\|\mathbf{a}_t\|_2} - \frac{\mathbf{a}_s}{\|\mathbf{a}_s\|_2} \right\|_2^2$，强迫袖珍学生把有限的卷积核容量聚焦在教师关注的目标前景像素上。

### 2.2 面向边缘场景的核心蒸馏方法对比

| 蒸馏范式 | 代表工作 | 传递监督信号 | 师生异构兼容性 | 边缘工程适用场景与一手证据 |
| :--- | :--- | :--- | :--- | :--- |
| **解耦输出蒸馏** | DKD (CVPR 2022) [13] | 将 KD 拆为目标类二元项（TCKD）与非目标类分布项（NCKD），解除高置信度教师对暗知识的抑制 | 完全架构无关（CNN $\leftrightarrow$ ViT） | ImageNet 上 ResNet-50 $\to$ MobileNetV1 从基线 $68.87\%$ 提至 $72.05\%$（超越重度特征蒸馏 CRD [5]） |
| **关系/对比蒸馏** | RKD [4] / CRD [5] | 跨样本成对距离与三元组角度 / InfoNCE 对比互信息下界 | 仅需末端嵌入层线性映射 | 适合端侧声纹识别、人脸/行人 Re-ID 等度量嵌入模型压缩 |
| **自蒸馏** | BYOT (ICCV 2019) [6] | 同一小模型最深层分类头 + 特征同时蒸馏浅层辅助早退分支 | 单模型自闭环，无需大教师 | 推理期裁掉辅助头则零开销提分（CIFAR-100 ResNet-18 $+3.5\text{ pp}$）；保留辅助头即可做**动态早退（Early-Exit）**边缘级联推理 |
| **无数据反演蒸馏** | DeepInversion (CVPR 2020) [8] | 冻结教师，用各层 BN 存放的运行时统计量 $(\hat{\mu}_l, \hat{\sigma}_l^2)$ 正则化随机噪声反演出合成训练图 | 要求教师包含 BN 层 | 适用于医院/工厂禁止导出原始隐私数据、仅交付预训练大权重文件给边缘厂商压缩的场景（ImageNet 无真图蒸馏 ResNet-50 达 $68.0\%$） |

---

## 3 端侧小语言模型（SLM）蒸馏：为什么生成任务必须改用反向 KL？

当边缘网关需要本地离线运行 $0.5\text{B}\text{--}3\text{B}$ 参数的小语言模型（用于工业设备自然语言排障或本地语音家电控制）时，直接套用视觉分类的前向 KL 散度 $\mathrm{KL}(p_t \| p_s)$ 会遭遇严重的生成退化。

### 3.1 前向 KL 的“均值覆盖”灾难 vs 反向 KL 的“主峰锁定”

大语言模型每一步输出词表规模 $V$ 高达 $32{,}000\text{--}128{,}256$，且真实条件分布 $p_t(y_t \mid y_{<t})$ 在开放式生成中呈高度多峰与长尾分布：
- **前向 $\mathrm{KL}(p_t \| p_s) = \sum_{v=1}^V p_t(v) \log \frac{p_t(v)}{p_s(v)}$（Mode-covering）**：只要教师在某个生僻词 $v$ 上给了非零小概率 $p_t(v) > 0$，一旦学生赋 $p_s(v) \to 0$，损失就趋向 $+\infty$。容量仅教师 $1/10$ 的学生被迫把概率质量摊薄去覆盖整条长尾，导致原本不该出现的过渡区（教师低概率区）被高估，端侧自回归多步采样时频繁吐出重复或语法崩坏的废话。
- **MiniLLM 反向 $\mathrm{KL}(p_s \| p_t) = \sum_{v=1}^V p_s(v) \log \frac{p_s(v)}{p_t(v)}$（Mode-seeking，Gu et al., ICLR 2024 [9]）**：当教师认为某词不合理（$p_t(v) \to 0$）时，反向 KL 严厉惩罚学生给该词赋概率，强迫小模型**放弃自己学不全的次要模态，死死咬住教师最高置信度的主回答模态**。由于自回归序列上的反向 KL 依赖学生自身采样轨迹，MiniLLM 采用策略梯度（Policy Gradient）配合单步正则与教师混合采样稳定优化，在 GPT-2 / OpenLLaMA / LLaMA 家族（如 $13\text{B} \to 1.1\text{B}/3\text{B}$）指令跟随评测上全面优于标准序列级 KD。

此外，在仅有云端闭源大模型 API 的场景下，**Distilling Step-by-Step**（Hsieh et al., ACL Findings 2023 [10]）让大模型同时输出“最终标签 $\hat{y}$”与“自然语言推理链（Rationale）$\hat{r}$”，以多任务损失 $\mathcal{L} = \mathcal{L}_{\text{label}}(f_s(x), \hat{y}) + \lambda \mathcal{L}_{\text{rationale}}(f_s(x), \hat{r})$ 训练小模型（推理期只走标签分支，不生成冗长推理链以省端侧解码时间），在 ANLI / e-SNLI / SVAMP 上用 $770\text{M}$ 参数 T5 超越了 $540\text{B}$ PaLM 的少样本表现；而编码器侧 **DistilBERT**（Sanh et al., 2019 [12]）隔层抽取 6 层初始化，结合掩码语言模型损失、软标签 KD 与隐状态余弦相似度损失，以 $66\text{M}$ 参数（比 BERT-base 缩小 $40\%$）在 CPU/移动端提速 $60\%$ 并保留 $97\%$ GLUE 分数。

---

## 4 蒸馏 + 量化协同流水线（QAT-KD）

在真实边缘交付中，蒸馏几乎从不单独收尾，而是与 INT8 / INT4 量化级联。**顺序错位会直接损耗精度**：若先用 FP32 蒸馏出紧凑学生网络，再直接做朴素 INT8/INT4 PTQ，由于蒸馏后的小模型权重通道利用率极高、信息熵更饱满，反而比未蒸馏的冗余网络对舍入噪声 $\sigma_q^2 = s^2/12$ 更敏感。

最高精度的工业配方是**量化感知蒸馏（Quantization-Aware Distillation, QAD / QAT+KD）**：
1. 第一阶段（FP32 架构特化）：由 FP32 大教师通过 DKD + 中间特征投影训出收敛的 FP32 学生权重 $w_s$；
2. 第二阶段（带伪量化的软标签微调）：在学生网络所有卷积/线性层与激活处插入 INT8（或 W4A8）伪量化节点 $\hat{w}_s, \hat{a}_s$，**保持高精度 FP32 教师在线**，最小化 $\mathrm{KL}\big(p^t_{\text{FP32}}(T) \,\|\, p^s_{\text{INT8}}(T)\big)$。此时 FP32 教师平滑的类间软分布充当了 STE 离散跳跃梯度的阻尼器，实测在 MobileNetV2 INT8 / INT4 与端侧 YOLO 检测器上比“单独 QAT 不带教师”普遍高出 $0.8\text{--}2.5\text{ pp}$。

---

## 5 失效边界与工程代价

1. **师生容量鸿沟（Capacity Gap）反噬现象**：教师并非越大越好！Mirzadeh et al.（AAAI 2020 [14]）证明，当教师参数量是学生的数十至上百倍（如用 ResNet-152 直接教 4 层微型 MCU CNN）时，极强教师在训练集上极度自信（输出接近尖锐独热分布，即便加高温 $T$ 其非目标类排序也建立在学生根本无法提取的高阶语义特征之上），导致学生精度甚至**低于**用中等教师（如 ResNet-18）教出的结果。跨越两个数量级的端侧蒸馏必须引入中间尺寸的**助教网络（Teacher Assistant, TAKD [14]）**阶梯传递：$\text{ResNet-101} \to \text{ResNet-18} \to \text{MCU TinyCNN}$。
2. **训练期显存与计算成本翻倍**：在线白盒蒸馏要求训练卡同时加载巨型教师并每步跑一次前向传播（特征蒸馏还需驻留教师多层中间高分辨率特征图）。当教师是 $70\text{B}$ 级大模型或高分辨率 3D 视频骨干时，在线前向吞吐会卡死整个训练流水线；工程上常采用**离线预缓存 Top-$K$ 稀疏 Logits**（例如每个位置只存概率前 $64$ 个 Token 的索引与 FP16 Logit，把 TB 级词表张量压缩两个数量级），但代价是无法在训练中途动态切换随机图像数据增强（如 RandAugment / Mixup）。
3. **黑盒合成数据的分布坍塌与幻觉传染**：依赖云端大模型生成伪样本蒸馏端侧模型时，若提示模板单一，学生会在分布内测试集上虚高，却在真实传感器噪声与方言口语下崩溃；同时教师固有的事实幻觉会被小模型原封不动地内化进权重，必须在验证集上用纯真实现场采样的黄金集把关。

---

## 参考文献

[1] G. Hinton, O. Vinyals, and J. Dean, "Distilling the Knowledge in a Neural Network," in *NIPS Deep Learning and Representation Learning Workshop*, 2015. arXiv:1503.02531.

[2] A. Romero, N. Ballas, S. E. Kahou, A. Chassang, C. Gatta, and Y. Bengio, "FitNets: Hints for Thin Deep Nets," in *Proc. ICLR*, 2015. arXiv:1412.6550.

[3] S. Zagoruyko and N. Komodakis, "Paying More Attention to Attention: Improving the Performance of Convolutional Neural Networks via Attention Transfer," in *Proc. ICLR*, 2017. arXiv:1612.03928.

[4] W. Park, D. Kim, Y. Lu, and M. Cho, "Relational Knowledge Distillation," in *Proc. IEEE/CVF CVPR*, 2019, pp. 3967–3976. DOI: 10.1109/CVPR.2019.00409.

[5] Y. Tian, D. Krishnan, and P. Isola, "Contrastive Representation Distillation," in *Proc. ICLR*, 2020. arXiv:1910.10699.

[6] L. Zhang, J. Song, A. Gao, J. Chen, C. Bao, and K. Ma, "Be Your Own Teacher: Improve the Performance of Convolutional Neural Networks via Self Distillation," in *Proc. IEEE/CVF ICCV*, 2019, pp. 3713–3722. DOI: 10.1109/ICCV.2019.00381.

[7] H. Chen, Y. Wang, C. Xu, Z. Yang, C. Liu, B. Shi, C. Xu, C. Xu, and Q. Tian, "Data-Free Learning of Student Networks," in *Proc. IEEE/CVF ICCV*, 2019, pp. 3514–3522. DOI: 10.1109/ICCV.2019.00361.

[8] H. Yin, P. Molchanov, J. M. Alvarez, Z. Li, A. Mallya, D. Hoiem, N. K. Jha, and J. Kautz, "Dreaming to Distill: Data-Free Knowledge Transfer via DeepInversion," in *Proc. IEEE/CVF CVPR*, 2020, pp. 8715–8724. DOI: 10.1109/CVPR42600.2020.00874.

[9] Y. Gu, L. Dong, F. Wei, and M. Huang, "MiniLLM: Knowledge Distillation of Large Language Models," in *Proc. ICLR*, 2024. arXiv:2306.08543.

[10] C.-Y. Hsieh, C.-L. Li, C.-K. Yeh, H. Nakhost, Y. Fujii, A. Ratner, R. Krishna, C.-Y. Lee, and T. Pfister, "Distilling Step-by-Step! Outperforming Larger Language Models with Less Training Data and Smaller Model Sizes," in *Findings of ACL*, 2023, pp. 8003–8017. DOI: 10.18653/v1/2023.findings-acl.507.

[11] Y. Zhang, T. Xiang, T. M. Hospedales, and H. Lu, "Deep Mutual Learning," in *Proc. IEEE/CVF CVPR*, 2018, pp. 4320–4328. DOI: 10.1109/CVPR.2018.00454.

[12] V. Sanh, L. Debut, J. Chaumond, and T. Wolf, "DistilBERT, a distilled version of BERT: smaller, faster, cheaper and lighter," in *NeurIPS EMC2 Workshop*, 2019. arXiv:1910.01108.

[13] B. Zhao, Q. Cui, R. Song, Y. Qiu, and J. Liang, "Decoupled Knowledge Distillation," in *Proc. IEEE/CVF CVPR*, 2022, pp. 11953–11962. DOI: 10.1109/CVPR52688.2022.01165.

[14] S. I. Mirzadeh, M. Farajtabar, A. Li, N. Levine, A. Matsukawa, and H. Ghasemzadeh, "Improved Knowledge Distillation via Teacher Assistant," in *Proc. AAAI*, vol. 34, no. 04, 2020, pp. 5191–5198. DOI: 10.1609/aaai.v34i04.5963.
