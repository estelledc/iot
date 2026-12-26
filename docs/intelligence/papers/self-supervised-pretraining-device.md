---
schema_version: '1.0'
id: self-supervised-pretraining-device
title: 自监督预训练在端侧的应用
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - contrastive-learning-sensor
  - on-device-training
tags:
- 自监督
- SimCLR
- MoCo
- MAE
- TS2Vec
- 少样本
- 端侧预训练
- 传感器
---
# 自监督预训练在端侧的应用

## 1. 现场冷启动真问题：每天几万条无标签波形，却只有 5 条真实故障标注

物联网边缘现场存在一个极度扭曲的数据剪刀差：一台安装在风电齿轮箱或数控主轴上的三轴振动监测网关，每天可以零成本采集数万段无标签原始时序波形，全量上传云端既浪费蜂窝流量又无必要；但真正具备维修工程师拆检确认标签的“轴承滚珠裂纹”或“电弧故障”样本，在新产线投产头三个月往往**总共不到 $5 \sim 20$ 条**[8, 10]。

如果直接拿这 20 条有标签样本，在端侧从随机初始化开始有监督训练一个含 $10^5$ 参数的一维卷积网络（1D-CNN）或微型 Transformer，网络会在十几个 step 内把这 20 条波形里的环境工频底噪死记硬背成分类判据，一上真实工况误报率瞬间失控。

**自监督预训练（Self-Supervised Learning, SSL）** 直接就地消化边缘网关上堆积如山的**无标签原始传感器流**：先通过无需人工标注的代理任务（Pretext Task，如区分同一段波形的两个物理扰动视图，或根据可见片段重建被遮挡的波形块）把特征提取编码器 $f_\theta$ 的表示空间训扎实；一旦现场攒到几个宝贵的故障标注样本，**彻底冻结编码器 $f_\theta$，仅在端侧解算一个几百参数的线性分类头（线性探测 Linear Probing）**，即可在几毫秒内完成高鲁棒少样本冷启动[4, 6, 10]。

---

## 2. 端侧传感器自监督两大主力机制：1D 对比学习 vs 1D 掩码自编码

设单个多通道传感器采样窗口张量为 $x \in \mathbb{R}^{C \times L}$，其中 $C$ 为物理通道数（如三轴加速度+三轴角速度 $C = 6$），$L$ 为时间窗采样点数（如 $100\text{ Hz}$ 采样 $2.56\text{ s}$ 得 $L = 256$）。

### 2.1 一维时序对比预训练（SimCLR / MoCo / TS-TCC / TS2Vec）

#### 输入 → 物理保真双视图 → 编码投影 → InfoNCE 损失输出

以经典 **SimCLR**[1] 的 1D 传感器变体及专门针对时序设计的 **TS-TCC**（Eldele et al., IJCAI 2021）[6] 为例，单步前向与损失计算不跳步如下：

1. **双分支物理数据增强**：对小批量内的每条无标签窗口 $x_i \in \mathbb{R}^{C \times L}$（$i = 1 \dots N$），分别施加弱增强算子 $\mathcal{T}_{\text{weak}}$（如叠加微幅传感器热噪声 Jitter + 微小增益抖动 Scale）与强增强算子 $\mathcal{T}_{\text{strong}}$（如局部子片段乱序重排 Permutation + Jitter），生成源自同一物理事件的正样本对 $(\tilde{x}_{2i-1}, \tilde{x}_{2i})$，全批共 $2N$ 个增强视图。
2. **主干编码与超球面投影**：1D-CNN 编码器（如 3~4 层一维卷积 + 全局平均池化）将每个视图映射为特征向量 $h_m = f_\theta(\tilde{x}_m) \in \mathbb{R}^{d_h}$（如 $d_h = 128$）；再经两层非线性 MLP 投影头 $g_\phi$ 压缩并做 $\ell_2$ 归一化得到单位超球面上的对比向量 $z_m = \frac{g_\phi(h_m)}{\|g_\phi(h_m)\|_2} \in \mathbb{R}^{d_z}$（如 $d_z = 64$）。**注意：预训练结束后直接扔掉投影头 $g_\phi$，下游只用语义更完整的 $h_m = f_\theta(x)$**[1]。
3. **NT-Xent（归一化温度缩放交叉熵 / InfoNCE）损失**：对正样本对 $(u, v) = (2i-1, 2i)$，把同一批次内其余全部 $2(N - 1)$ 个来自不同时刻/不同工况的视图统统当作负样本，拉近正对余弦相似度、推远负对：

$$
\ell_{u, v} = -\log \frac{\exp\big(z_u^\top z_v / \tau\big)}{\sum_{k=1}^{2N} \mathbb{I}_{[k \neq u]} \exp\big(z_u^\top z_k / \tau\big)}
$$

式中温度系数 $\tau > 0$（通常取 $\tau = 0.07 \sim 0.2$）决定对“高相似难负样本”的排斥锐度。TS-TCC[6] 进一步在此之上增加了**跨视图时序上下文预测（Temporal Contrasting）**：用弱增强分支的因果 Transformer 上下文向量去预测强增强分支未来的潜表示，强迫编码器捕捉长程动态相位规律而非静态幅值均值。

#### 端侧小内存改造：为什么网关上优先选 MoCo 或 TS2Vec 而非裸 SimCLR？

- **SimCLR 的大 Batch 显存包袱**：SimCLR 负样本全靠当前 Batch 内部凑（$N=256$ 提供 $510$ 个负样本），Batch 一旦缩到端侧网关能承受的 $N = 16$，负样本只剩 $30$ 个，对比判别力明显下滑；而开 $N=256$（双视图 $512$ 条并行反传）会让中间激活内存膨胀 $16\times$。
- **MoCo（动量对比）的特征队列解耦**[2]：引入不参与反向传播的动量编码器 $\theta_k \leftarrow \beta \theta_k + (1 - \beta)\theta_q$（$\beta = 0.999$）和容量为 $K_{\text{queue}} = 2048$ 的先进先出历史特征队列。**队列里只存已经算好的 $64$ 维 FP16 向量（$2048 \times 64 \times 2\text{ B} = \mathbf{256\text{ KB}}$，零计算图激活开销！）**，使边缘网关用 $N = 16 \sim 32$ 的极小训练 Batch 也能每步享受到 $2,048$ 个高质量负样本！
- **TS2Vec（层次化时间戳对比）**[4]：采用扩张因果卷积（Dilated Causal CNN）并对潜特征做随机时间戳掩码，在单个小 Batch 内同时沿**实例维**与**时间步维（$L=256$ 个时间步天然互为细粒度对比锚点）**构建多尺度对比损失，既免去了手工挑选波形增强算子的试错风险，又将编码器体积控制在数百 KB 量级。

### 2.2 一维时序掩码自编码器（1D-MAE）

**掩码自编码器（MAE）**（He et al., CVPR 2022 及其时序传感变体）[3] 完全抛弃负样本构造，因此**对小 Batch（哪怕 $B = 8 \sim 16$）完全不敏感且绝无表示坍塌风险**：

1. **分块与高比例块掩码（Patchifying & Block Masking）**：将输入窗口 $x \in \mathbb{R}^{C \times L}$（如 $C = 3, L = 256$）切分为 $P = 32$ 个无重叠连续时间块（每个 Patch 含 $p = 8$ 个采样点，展平为 $3 \times 8 = 24$ 维后经线性层投射到 $d_e = 128$ 维 Token）；随机遮盖其中比例为 $r_{\text{mask}} \in [0.5, 0.75]$（如遮盖 $60\%$ 共 $19$ 个块，仅留 $13$ 个可见块 $\Omega_{\text{vis}}$）。
2. **非对称省算力编码-解码**：**Transformer 编码器只接收并计算那 $40\%$（$13$ 个）未被遮挡的可见块**！自注意力矩阵长度从 $32 \times 32$ 缩至 $13 \times 13$（注意力激活与算力直接砍掉 $60\% \sim 83\%$）；随后才拼上共享的可学习 `[MASK]` 向量送入仅 1~2 层的极薄解码器还原被遮波形片段，仅在被遮块集合 $\Omega_{\text{mask}}$ 上计算重构均方误差：

$$
\mathcal{L}_{\text{1D-MAE}} = \frac{1}{|\Omega_{\text{mask}}|} \sum_{j \in \Omega_{\text{mask}}} \big\| \hat{x}_j - x_j \big\|_2^2
$$

---

## 3. 一手冷启动样本效率证据与端边协同内存/耗时手算账本

### 3.1 无标签预训练在 1% 极少标注冷启动下的一手实验收益

以 **TS-TCC**（Eldele et al., IJCAI 2021, Table 1 & Fig. 4）[6] 在两个真实物联网/穿戴式传感器基准——**UCI HAR**（智能手机三轴加速度计+三轴陀螺仪，$50\text{ Hz}$ 采样，$L=128$，6 类人体动作）与 **Epilepsy**（单通道脑电传感器，$178$ 点窗口，癫痫发作检测）——上的严格对照实验为准：

| 训练协议与可用有标签样本比例 | UCI HAR（6 通道 IMU）测试准确率 | Epilepsy（1 通道生理电）测试准确率 | 工程机制解读 |
| --- | --- | --- | --- |
| **1% 标注样本 · 随机初始化有监督从头训** | $\approx 47.6\%$ | $\approx 74.8\%$ | 几十条标注样本喂给深度卷积网，严重过拟合背景噪声 |
| **1% 标注样本 · 本地无标签 TS-TCC 预训练 + 微调** | **$69.5\%$（+$21.9$ 个百分点）** | **$89.2\%$（+$14.4$ 个百分点）** | 无标签波形提前排好了特征流形，极少标注即可划出分类面 |
| **冻结预训练编码器 · 纯线性探测（Linear Evaluation）** | **$90.37\%$**（Macro-F1 $90.38\%$） | **$97.23\%$**（Macro-F1 $95.54\%$） | **主干参数 1 个不改**，仅训顶层单层线性分类头即逼近全量有监督上限 |

### 3.2 手算账本：“网关夜间空闲自监督预训练 + MCU/端侧毫秒级线性探测”全链路开销

千万不要在只有 $256\text{ KB}$ SRAM 的传感器 MCU 上硬跑对比学习大 Batch 预训练！工业上性价比最高的架构是**“市电边缘网关夜间本地无标签预训练 $\to$ 下发冻结编码器 $\to$ 端侧用少量现场标签毫秒级闭式解线性头”**：

**具体参数与内存手算**：
- **数据采集（零上云流量）**：一台 Cortex-A72 工业边缘网关（$2\text{ GB}$ RAM）白天汇聚下挂加速度计的 **$10,000$ 段**无标签振动窗口（$C = 3, L = 256$，FP16 存储）。本地环形闪存/内存占用仅：

$$
10,000 \times 3 \times 256 \times 2\text{ Bytes} = \mathbf{15,360,000\text{ Bytes}} \approx \mathbf{14.65\text{ MB}}
$$

- **网关本地 MoCo 1D-CNN 预训练开销**：编码器为 4 层 1D-CNN（通道 $3 \to 32 \to 64 \to 128 \to 128$，卷积核宽 $8, 5, 3, 3$，总参数量 $d \approx 92,000$，FP32 权重仅 **$368\text{ KB}$**）。取小批量 $N = 32$、MoCo 负样本队列 $K_{\text{queue}} = 2048$（占 $256\text{ KB}$）：
  - 单步前向+反向峰值激活内存（首层最宽激活 $32 \times 32 \times 256 \times 4\text{ B} = 1.05\text{ MB}$，4 层合计激活 + 优化器状态）**总峰值 RAM $< 8.0\text{ MB}$**！在网关空闲四核 ARM CPU（或入门级 Jetson Nano）上跑 40 个 epoch（共 $12,500$ 步）仅需约 **$3 \sim 8$ 分钟**即可完成现场工况专属预训练，随后量化为 **$92\text{ KB}$ INT8 编码器**烧录至终端 MCU。
- **端侧 $5\text{-shot}$ 现场冷启动（仅 4 类 $\times 5 = 20$ 条标注故障样本）**：
  - 现场工程师标出 20 条样本后，终端用冻结的 $92\text{ KB}$ INT8 编码器对这 20 条样本仅做 **20 次纯前向推理**（无需保存任何中间层反向激活！），抽出特征矩阵 $H \in \mathbb{R}^{20 \times 128}$（FP32 仅占 $20 \times 128 \times 4\text{ B} = \mathbf{10.0\text{ KB}}$！）与独热标签矩阵 $Y \in \mathbb{R}^{20 \times 4}$。
  - 求解顶层线性探测分类器 $W_{\text{cls}} \in \mathbb{R}^{128 \times 4}$（总共仅 **$512$ 个参数**！）的 $\ell_2$ 岭回归（Ridge Classifier）甚至无需多轮迭代，直接用对偶/协方差矩阵或 50 步凸梯度下降求解 $\min_W \|H W - Y\|_F^2 + \lambda \|W\|_F^2$：计算量不到 **$2 \times 10^5$ 次乘加**，**即使在 $80\text{ MHz}$ Cortex-M4 MCU 上也能在 $< 15\text{ ms}$、额外 $< 20\text{ KB}$ SRAM 内一次成型且严格凸全局最优，零过拟合风险**！当标注连每类 3 条都不到（$1\sim 3\text{ shots}$）时，甚至连线性层都不必训，直接存各类特征均值向量 $\mu_c = \frac{1}{|S_c|}\sum_{i \in S_c} h_i$ 做最近余弦原型分类（Prototypical Head，4 个类中心仅占 **$2\text{ KB}$**）。

---

## 4. 传感器自监督的两大真实失效边界：物理语义破坏与跨域负迁移

把计算机视觉里那套猫狗图片自监督代码原封不动抄到传感器波形上，十有八九会训出废模型：

### 4.1 违背物理定律的数据增强直接摧毁故障判据

对比学习的全部数学前提是：**增强变换 $\mathcal{T}(x)$ 必须改变干扰表象，同时严格保持下游任务的物理语义标签不变**！

| 常见照搬增强算子 | 在自然图像上的效果 | 在工业/生理传感器波形上的致命物理破坏 | 适用与禁用准则 |
| --- | --- | --- | --- |
| **大幅时间扭曲 / 变速拉伸（Time Warping）** | 物体宽窄微变仍是同一物体 | 旋转机械轴承外圈故障特征频率 $f_{\text{BPFO}}$ 严格锁定在转频阶次上；**任意拉伸时间轴直接篡改了频谱峰值频率，等于把正常谐波扭成故障频率**！ | 恒转速振动/电力 $50\text{ Hz}$ 谐波诊断**严禁使用**；仅步态快慢可变的人体动作（HAR）可用 |
| **强幅值随机缩放（Random Scaling $\times [0.2, 5.0]$）** | 亮度明暗变化不改物体类别 | 智能电表过载报警、冲压机过载力矩依赖**绝对物理幅值**；强缩放强迫编码器对幅值完全麻木（学成幅值不变性），导致重载与空载无法区分！ | 依赖绝对能量的电流/压力传感器**禁用强缩放**（或把对数能量均值单独拼接到分类头） |
| **1D-MAE 单点随机掩码（Point-wise Masking）** | — | $10\text{ kHz}$ 过采样波形相邻采样点高度线性相关；若随机抠掉单个孤立采样点，解码器只需算 $\frac{1}{2}(x_{t-1}+x_{t+1})$ 线性插值就能把重构误差降到 $0$，**编码器学不到任何包络与周期语义**！ | 1D-MAE **必须采用跨至少半个主周期的连续块掩码（Block/Span Masking）** |

### 4.2 跨域负迁移（Cross-Domain Negative Transfer）死线

很多团队希望“在实验室 A 台架上做一次自监督预训练，冻结编码器直接发给全国不同工厂 B、C 产线做线性探测”。在以下三种物理失配下，**冻结源域自监督编码器的线性探测精度会反不如目标域从头训练（发生负迁移）**[7, 10]：

1. **采样率与奈奎斯特频带错位**：源域加速度计按 $12\text{ kHz}$ 采样预训练，目标设备按 $2\text{ kHz}$ 采样直接喂入同一 1D-CNN（卷积核覆盖的物理时间跨度相差 $6\times$，冲击脉冲宽度彻底错位）。不同采样率设备必须先做抗混叠重采样对齐物理时间尺度，或采用 **TF-C（时频一致性预训练，Zhang et al., NeurIPS 2022）**[7] 在归一化频谱包络与时域双空间联合对齐。
2. **机械传递函数与安装刚度巨变**：源域传感器用M6螺柱刚性连接在轴承座上（高频 $5\text{ kHz}$ 冲击清晰），目标现场用胶粘在薄铁皮护罩外（高于 $800\text{ Hz}$ 频段被结构低通滤波全部吃掉）。由于源域自监督对比损失倾向于抓最显著的高频能量簇，冻结后的编码器在目标现场输出全退化为常数死区。
3. **跨物理机理强行迁移**：拿人体穿戴 $50\text{ Hz}$ 低频动作（HAR）预训练出的编码器，不经目标域适应直接冻结用于声发射裂纹或局部放电检测。**工程铁律**：一旦源域与目标域的功率谱密度（PSD）主频带重合度低于阈值，必须在目标边缘网关上利用当地采集的几千条无标签数据先跑几分钟**域内继续自监督预训练（Domain-Adaptive Continual SSL）**，再冻结执行少样本线性探测。

## 参考文献

[1] T. Chen, S. Kornblith, M. Norouzi, and G. Hinton, "A Simple Framework for Contrastive Learning of Visual Representations," in *Proc. 37th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 119, pp. 1597–1607, 2020.

[2] K. He, H. Fan, Y. Wu, S. Xie, and R. Girshick, "Momentum Contrast for Unsupervised Visual Representation Learning," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, pp. 9729–9738, 2020.

[3] K. He, X. Chen, S. Xie, Y. Li, P. Dollár, and R. Girshick, "Masked Autoencoders Are Scalable Vision Learners," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, pp. 16000–16009, 2022.

[4] Z. Yue et al., "TS2Vec: Towards Universal Representation of Time Series," in *Proc. AAAI Conf. Artificial Intelligence*, vol. 36, no. 8, pp. 8980–8987, 2022.

[5] S. Tonekaboni, D. Eytan, and A. Goldenberg, "Unsupervised Representation Learning for Time Series with Temporal Neighborhood Coding," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2021.

[6] E. Eldele et al., "Time-Series Representation Learning via Temporal and Contextual Contrasting," in *Proc. 30th Int. Joint Conf. Artificial Intelligence (IJCAI)*, pp. 2352–2359, 2021.

[7] X. Zhang, Z. Zhao, T. Tsiligkaridis, and M. Zitnik, "Self-Supervised Contrastive Pre-Training for Time Series via Time-Frequency Consistency," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, pp. 3988–4003, 2022.

[8] H. Haresamudram, I. Essa, and T. Plötz, "Assessing the State of Self-Supervised Human Activity Recognition using Wearables," *Proc. ACM Interactive, Mobile, Wearable and Ubiquitous Technologies (IMWUT / UbiComp)*, vol. 6, no. 3, Art. 116, pp. 1–47, 2022.

[9] J.-Y. Franceschi, A. Dieuleveut, and M. Jaggi, "Unsupervised Scalable Representation Learning for Multivariate Time Series," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 32, pp. 4650–4661, 2019.

[10] K. Zhang et al., "Self-Supervised Learning for Time Series Analysis: Taxonomy, Progress, and Prospects," *IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI)*, vol. 46, no. 10, pp. 6775–6794, 2024.
