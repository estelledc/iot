---
schema_version: '1.0'
id: one-shot-nas-edge
title: 神经架构搜索 One-Shot NAS 在边缘的应用
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - nas-edge-models
  - model-compression-edge
  - knowledge-distillation-edge
tags:
- One-Shot NAS
- Supernet
- OFA
- MCUNet
- 硬件感知
- DARTS
- 进化搜索
---
# 神经架构搜索 One-Shot NAS 在边缘的应用

一个物联网产品线往往同时覆盖十几种异构终端：高端门禁跑骁龙 NPU（预算 $15\text{ ms}$），工业网关跑树莓派 ARM CPU（预算 $40\text{ ms}$），电池传感器跑 STM32 MCU（预算 $256\text{ KB}$ SRAM），甚至同款设备在电量告急时还要动态切入省电小模型模式。如果每增加一种硬件型号或延迟档位，都要重新跑一遍架构搜索并从零训练一遍 ImageNet 骨干，训练算力与维护成本会随设备种类 $M$ 呈 $\mathcal{O}(M)$ 线性爆炸。**权重共享的 One-Shot NAS** 与进一步升级的 **Once-for-All（OFA）** 将训练与搜索彻底解耦：**只花一次算力训好一个囊括海量结构的超网络（Supernet），之后面向任意边缘板只需查表抽取出子网即可部署**。

---

## 1 组合空间账本：$10^{19}$ 个子网是怎么算出来的？

以 Once-for-All（Cai et al., ICLR 2020 [1]）基于 MobileNetV3 倒残差块构建的四维弹性超网络为例，不跳步核算其包含的合法子网总数：

- **宏骨架**：全网包含 $S = 5$ 个顺序特征提取 Stage（分辨率依次从 $H/2$ 下采样至 $H/32$）；
- **弹性深度（Elastic Depth）**：每个 Stage 动态选择执行前 $d_s \in \{2, 3, 4\}$ 个倒残差块（最多 $4$ 层）；
- **弹性核大小（Elastic Kernel Size）**：每个被选中的块在 Depthwise 卷积处可选核尺寸 $k \in \{3, 5, 7\}$（共 $3$ 种）；
- **弹性宽度（Elastic Width）**：每个被选中的块在 $1 \times 1$ 升维卷积处可选通道扩展比 $e \in \{3, 4, 6\}$（共 $3$ 种）。

逐层组合计数如下：
1. **单个残差块的配置数**：核大小与扩展比正交组合，共 $3 \times 3 = 9$ 种配置。
2. **单个 Stage 的合法结构数**：当该 Stage 深度取 $d_s = 2$ 时有 $9^2 = 81$ 种；取 $d_s = 3$ 时有 $9^3 = 729$ 种；取 $d_s = 4$ 时有 $9^4 = 6{,}561$ 种（被跳过的尾部块不计重复状态）。因此单个 Stage 共有：

    $$N_{\text{stage}} = 9^2 + 9^3 + 9^4 = 81 + 729 + 6{,}561 = 7{,}371 \text{ 种}$$

3. **5 个独立 Stage 累乘的子网规模**：

    $$N_{\text{arch}} = (7{,}371)^5 = (7.371 \times 10^3)^5 \approx \mathbf{2.18 \times 10^{19}} \text{ 个不同架构}$$

    若再乘上训练期同时支持的 $25$ 种弹性输入图像分辨率 $R \in \{128, 132, \dots, 224\}$，总可部署配置突破 $5.4 \times 10^{20}$ 种！

---

## 2 从 SPOS 到 OFA：消除权重共享干扰的底层机制

### 2.1 单路径采样（SPOS）为什么不能“免重训直接上板”？

Single Path One-Shot（SPOS, Guo et al., ECCV 2020 [3]）确立了现代超网训练的极简范式：超网每一层并联摆放多个独立候选块（例如独立的 $3\times 3$ 块、独立的 $5\times 5$ 块），每个训练 mini-batch **均匀随机采样唯一一条单路径**前向与反向更新权重。这把显存占用压回了单个普通网络的水平，解决了 DARTS 多路径同时驻留的显存爆炸（见 [differentiable-nas-darts](differentiable-nas-darts.md)）。

但 SPOS 只能把超网当作“粗筛打分器”，**搜出的子网必须从头重训 200–300 个 epoch 才能部署**。如果在 OFA 这种嵌套共享同一块最大卷积核张量的超网里直接从头均匀随机采样 $10^{19}$ 个子网，小核/窄通道子网的梯度更新会剧烈破坏大核/宽通道尚未成型的权重分布（**跨尺度权重干扰 Weight Interference**），导致所有子网的免重训精度整体暴跌 $4\text{ pp}$ 以上 [1]。

### 2.2 OFA 渐进式收缩（Progressive Shrinking, PS）张量切片算术

为让 $2 \times 10^{19}$ 个大小悬殊的子网共享同一套物理浮点数权重且**任一子网抽出即达单独从头训练的精度**，OFA 先用全部算力把最大网络（$d=4, k=7, e=6$）完整训到收敛（并固定其副本作为全程软标签蒸馏教师），再按“**核大小 $\to$ 深度 $\to$ 宽度**”顺序分阶段把小子网渐进纳入联合采样池：

1. **弹性核大小（带线性变换的中心核切片）**：
    设某层最大 $7 \times 7$ Depthwise 卷积权重为 $W_{7\times 7} \in \mathbb{R}^{C \times 1 \times 7 \times 7}$。若直接生硬截取中心 $5 \times 5$ 子块 $W_{7\times 7}[:, :, 1:6, 1:6]$ 当作 $5 \times 5$ 卷积核使用，由于同一中心像素在 $7\times 7$ 感受野与 $5\times 5$ 感受野中所扮演的滤波器频响角色不同，会出现尺度冲突。OFA 引入跨通道共享的可学习**核变换矩阵** $T_{7\to 5} \in \mathbb{R}^{25 \times 25}$ 与 $T_{5\to 3} \in \mathbb{R}^{9 \times 9}$：

    $$\mathrm{vec}\!\left(W_{5\times 5}^{(c)}\right) = T_{7\to 5} \cdot \mathrm{vec}\!\left(W_{7\times 7}^{(c)}[1\!:\!6,\; 1\!:\!6]\right), \qquad \mathrm{vec}\!\left(W_{3\times 3}^{(c)}\right) = T_{5\to 3} \cdot \mathrm{vec}\!\left(W_{5\times 5}^{(c)}[1\!:\!4,\; 1\!:\!4]\right)$$

    **额外参数账本**：矩阵 $T_{7\to 5}$ 与 $T_{5\to 3}$ 在整层所有通道间共享，仅增加 $25^2 + 9^2 = 625 + 81 = 706$ 个浮点数（不足 $3\text{ KB}$），且在导出目标子网后直接把矩阵乘结果烘焙成静态 $3\times 3$ 或 $5\times 5$ 卷积核，**端侧推理零额外计算**！

2. **弹性深度（前缀保留跳跃）**：
    一个 Stage 包含 $[B_1, B_2, B_3, B_4]$ 四个串行块。当采样深度 $d = 2$ 时，并非随机任挑 2 块，而是**严格保留前缀 $[B_1, B_2]$ 并旁路跳过后缀 $[B_3, B_4]$**，确保浅层块看到的输入特征分布始终稳定。

3. **弹性宽度（按通道 $L_1$ 重要性重排后再做前缀切片）**：
    以输入通道 $C_{\text{in}} = 24$ 的倒残差块为例，最大扩展比 $e = 6$ 对应的中间通道数为 $6 \times 24 = 144$（$1\times 1$ 升维权重 $W_{\text{exp}} \in \mathbb{R}^{144 \times 24 \times 1 \times 1}$，Depthwise 权重 $W_{\text{dw}} \in \mathbb{R}^{144 \times 1 \times 7 \times 7}$，$1\times 1$ 降维权重 $W_{\text{proj}} \in \mathbb{R}^{24 \times 144 \times 1 \times 1}$）。
    在开启弹性宽度阶段前，先计算这 $144$ 个中间通道各自的权重 $L_1$ 范数 $I_c = \|W_{\text{exp}}[c, :]\|_1$，按 $I_c$ **从大到小对三个权重张量的 $144$ 维轴做一次性同步置换（Channel Sorting）**。此后采样 $e = 4$ 时直接截取前 $4 \times 24 = 96$ 个最重要通道；采样 $e = 3$ 时截取前 $3 \times 24 = 72$ 个最重要通道——核心语义通道被所有宽度子网共同维护，次要通道仅在大宽度子网激活补充细节。

> **相似思路拓展**：BigNAS（Yu et al., ECCV 2020 [7]）进一步用**三明治法则（Sandwich Rule）**在单阶段完成超网训练：每个 mini-batch 同步前向反向计算 1 个最大子网（用真值硬标签训练）+ 1 个最小子网 + 2 个随机中间子网（后三者统一用最大子网当步实时输出的软标签做原地蒸馏 In-place Distillation）。

---

## 3 多目标进化搜索与硬件 LUT 解耦部署流水线

当超网训练完毕后，为一块全新边缘开发板定制最优模型的标准工程回路完全不需要碰 ImageNet 训练集，仅由以下四步组成：

1. **构建板级算子 LUT（目标设备上耗时约 2–5 分钟）**：
    网络共 $5$ 个 Stage 最多 $20$ 个块，每块 $9$ 种 $(k, e)$ 组合外加 $5$ 档常用输入分辨率。在目标硬件推理引擎（如骁龙 TFLite GPU delegate、Jetson TensorRT 或瑞芯微 RKNN）上循环测完这数百个独立块的单次前向中位耗时，填入查找表：

    $$\widehat{\mathrm{LAT}}(\alpha, R) = \tau_{\text{stem}}(R) + \sum_{s=1}^{5} \sum_{b=1}^{d_s} \mathrm{LUT}(s, b, k_{s,b}, e_{s,b}, R) + \tau_{\text{head}}(R)$$

    对于 STM32 级 MCU（MCUNet TinyNAS [2]），同步按精确张量形状算出峰值 SRAM $M_{\text{SRAM}}(\alpha, R)$ 与权重 Flash $M_{\text{Flash}}(\alpha)$。
2. **训练毫秒级精度预测器（一次性离线资产）**：
    从 OFA 超网中随机抽取 $16{,}000$ 个子网，在独立划分的 $10{,}000$ 张验证集子图上测出共享权重准确率，把架构的独热编码向量（约 $128\text{--}200$ 维）输入一个 3 层多层感知机（MLP Accuracy Predictor）拟合回归。训练该 MLP 在单张 GPU 上仅需数分钟，此后面向任何新硬件均可直接复用。
3. **带硬预算门禁的进化搜索（普通笔记本 CPU 耗时数分钟）**：
    设定目标硬件硬约束（例如 $\widehat{\mathrm{LAT}}(\alpha, R) \le 20\text{ ms}$）。初始化种群大小 $P = 100$，每代通过交叉（随机交换两个父代架构的若干 Stage 编码）与变异（以概率 $p_m = 0.1$ 随机修改深度 $d_s$、核大小 $k$ 或分辨率 $R$）生成子代；凡 $\widehat{\mathrm{LAT}} > T_{\text{target}}$ 的非法个体直接丢弃重采，合法个体用 MLP 预测器微秒级打分，迭代 $500$ 代即可收敛至帕累托前沿。
4. **子网权重切片 + BatchNorm 统计量重校准（必做步骤！）**：
    按最优编码 $\alpha^*$ 从超网切片导出独立稠密子网，重算 BN 统计量后直接喂入 INT8 量化编译器。

### 一手论文跨平台实测锚点（OFA [1] 与 MCUNet [2]）

| 目标边缘硬件 | 资源/延迟硬约束 | 抽出子网 ImageNet Top-1 | 同约束基线模型对比（原论文实测） |
| :--- | :--- | :--- | :--- |
| **Samsung S7 Edge**（手机 CPU） | $\mathrm{LAT} \le 20\text{ ms}$ | **$76.9\%$** | 比同延迟 MobileNetV3 高 $+1.7\text{ pp}$ |
| **Samsung Note 10**（手机加速） | $\mathrm{LAT} \le 15\text{ ms}$ | **$76.3\%$** | 比同延迟 MobileNetV3 高 $+1.1\text{ pp}$（或同精度提速 $1.5\times$） |
| **NVIDIA Jetson TX2**（边缘 GPU） | $\mathrm{LAT} \le 8\text{ ms}$（Batch） | **$78.1\%$** | 比 MobileNetV3 高 $+2.9\text{ pp}$ |
| **Xilinx ZU9EG**（嵌入式 FPGA） | DSP 并行度特化子网 | **$77.2\%$** | 比 MobileNetV2 吞吐提升 $2.1\times$ 且精度更高 |
| **STM32F746**（MCU, MCUNet-5FPS） | $\le 320\text{ KB}$ SRAM, $1\text{ MB}$ Flash | **$60.3\%$**（$200\text{ ms}$/帧） | MobileNetV2-$0.35\times$ 需 $398\text{ KB}$ SRAM、耗时 $320\text{ ms}$ 且仅 $49.7\%$ |

---

## 4 失效边界与工程代价

1. **跳过 BatchNorm 重校准（BN Calibration）引发的精度暴跌**：这是工程师首次复现 One-Shot / OFA 免重训导出时最常踩的致命坑！超网训练期间，各层 BN 记录的指数移动平均均值 $\hat{\mu}$ 和方差 $\hat{\sigma}^2$ 是混合了多种分辨率、多种通道宽度子网的杂糅统计量。一旦单独切出某个特定子网 $\alpha^*$ 直接冻结推理，每层激活偏移会逐层累积放大，Top-1 准确率常掉点 $5\text{--}25\text{ pp}$！**导出任意子网后，必须在冻结全部卷积权重的前提下，切入训练模式（不反向传播，仅更新 BN running mean/var）在训练集随机抽取的 $2{,}000\text{--}4{,}000$ 张图像上前向跑一遍重校准**（耗时不到 30 秒），才能恢复论文报告的免重训精度。
2. **权重共享排序相关性（Kendall's $\tau$）在极小空间或异构任务上的退化**：NAS-Bench-201（Dong & Yang, ICLR 2020 [12]）系统评测表明，当未采取渐进收缩/软蒸馏的普通 One-Shot 超网训练不充分或候选算子性质差异过大（如同时混入无参池化、普通卷积和自注意力）时，超网验证精度排序与子网独立从头训练排序之间的 Kendall 秩相关系数 $\tau$ 可能跌至 $0.5$ 以下。对于只部署在**唯一固定型号边缘芯片**上的产品，不必盲目承担 OFA 数十 GPU-days 的前期超网训练重资产——要么直接复用开源预训练 OFA 超网权重做本地 LUT 搜索，要么对筛选出的 Top-3 帕累托候选补做几小时目标数据集微调验收。
3. **跨任务域迁移时的特征退化**：在 ImageNet 自然图像上训好的弹性超网，若直接免重训切片去跑工业红外热像、医疗超声或毫米波雷达频谱图，由于底层边缘纹理频谱分布截然不同，共享权重直接失效，必须在目标域数据上对抽出的子网做完整微调或结合 LoRA / 蒸馏重适配。

---

## 参考文献

[1] H. Cai, C. Gan, T. Wang, Z. Zhang, and S. Han, "Once-for-All: Train One Network and Specialize it for Efficient Deployment," in *Proc. ICLR*, 2020. arXiv:1908.09791.

[2] J. Lin, W.-M. Chen, Y. Lin, J. Cohn, C. Gan, and S. Han, "MCUNet: Tiny Deep Learning on IoT Devices," in *Proc. NeurIPS*, vol. 33, 2020, pp. 11711–11722. arXiv:2007.10319.

[3] Z. Guo, X. Zhang, H. Mu, W. Heng, Z. Liu, Y. Wei, and J. Sun, "Single Path One-Shot Neural Architecture Search with Uniform Sampling," in *Proc. ECCV*, 2020, pp. 544–560. arXiv:1904.00420.

[4] H. Liu, K. Simonyan, and Y. Yang, "DARTS: Differentiable Architecture Search," in *Proc. ICLR*, 2019. arXiv:1806.09055.

[5] B. Wu, X. Dai, P. Zhang, Y. Wang, F. Sun, Y. Wu, Y. Tian, P. Vajda, Y. Jia, and K. Keutzer, "FBNet: Hardware-Aware Efficient ConvNet Design via Differentiable Neural Architecture Search," in *Proc. IEEE/CVF CVPR*, 2019, pp. 10734–10742. DOI: 10.1109/CVPR.2019.01099.

[6] M. Lin, P. Wang, Z. Sun, H. Chen, X. Sun, Q. Qian, H. Li, and R. Jin, "Zen-NAS: A Zero-Shot NAS for High-Performance Image Recognition," in *Proc. IEEE/CVF ICCV*, 2021, pp. 347–356. DOI: 10.1109/ICCV48922.2021.00041.

[7] J. Yu, P. Jin, H. Liu, G. Bender, P.-J. Kindermans, M. Tan, T. Huang, X. Song, R. Pang, and Q. Le, "BigNAS: Scaling Up Neural Architecture Search with Big Single-Stage Models," in *Proc. ECCV*, 2020, pp. 702–717. arXiv:2003.11142.

[8] M. Tan and Q. V. Le, "EfficientNet: Rethinking Model Scaling for Convolutional Neural Networks," in *Proc. ICML*, 2019, pp. 6105–6114. arXiv:1905.11946.

[9] A. Howard, M. Sandler, G. Chu, L.-C. Chen, B. Chen, M. Tan, W. Wang, Y. Zhu, R. Pang, V. Vasudevan, Q. V. Le, and H. Adam, "Searching for MobileNetV3," in *Proc. IEEE/CVF ICCV*, 2019, pp. 1314–1324. DOI: 10.1109/ICCV.2019.00140.

[10] J. Lin, L. Zhu, W.-M. Chen, W.-C. Wang, C. Gan, and S. Han, "On-Device Training Under 256KB Memory," in *Proc. NeurIPS*, vol. 35, 2022, pp. 22941–22954. arXiv:2206.15472.

[11] M. Tan, B. Chen, R. Pang, V. Vasudevan, M. Sandler, A. Howard, and Q. V. Le, "MnasNet: Platform-Aware Neural Architecture Search for Mobile," in *Proc. IEEE/CVF CVPR*, 2019, pp. 2820–2828. DOI: 10.1109/CVPR.2019.00293.

[12] X. Dong and Y. Yang, "NAS-Bench-201: Extending the Scope of Reproducible Neural Architecture Search," in *Proc. ICLR*, 2020. arXiv:2001.00326.
