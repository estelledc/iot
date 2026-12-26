---
schema_version: '1.0'
id: mobile-vit-edge-transformer
title: MobileViT 在边缘端的视觉 Transformer 实践
layer: 5
content_type: paper_reading
difficulty: intermediate
reading_time: 22
prerequisites:
  - transformer-edge-deployment
  - model-compression-edge
tags:
  - MobileViT
  - Vision Transformer
  - 移动端视觉
  - 轻量模型
  - 边缘推理
  - CNN
target_paper:
  title: "MobileViT: Light-weight, General-purpose, and Mobile-friendly Vision Transformer"
  authors:
    - Sachin Mehta
    - Mohammad Rastegari
  year: 2022
  doi: 10.48550/arXiv.2110.02178
  url: https://arxiv.org/abs/2110.02178
---
# MobileViT 在边缘端的视觉 Transformer 实践

| 字段 | 内容 |
| :--- | :--- |
| **目标论文** | MobileViT: Light-weight, General-purpose, and Mobile-friendly Vision Transformer |
| **作者** | Sachin Mehta, Mohammad Rastegari (Apple) |
| **发表会议** | ICLR 2022 |
| **原文与代码** | [arXiv:2110.02178](https://arxiv.org/abs/2110.02178) · `https://github.com/apple/ml-cvnets` |

---

## 1 具体场景与真问题：为什么纯 ViT 一压到 5M 参数就打不过轻量 CNN？

在云端千万级样本或百兆参数规模下，标准视觉 Transformer（ViT）凭借全局自注意力超越了卷积神经网络（CNN）。但当我们把参数预算砍到移动端可承载的 **$5\text{ M}$ 左右**时，纯 ViT 架构暴露出两处硬伤：
1. **缺乏空间归纳偏置导致小模型极难训练**：ViT 开局直接把图像切成 $16 \times 16$ 像素块展平投影，丢弃了二维邻域的平移等变性（Translation Equivariance）。参数量 $5.7\text{ M}$ 的 DeiT-Tiny 在 ImageNet-1K 上即使叠加强烈的数据增强（Mixup、CutMix、RandAugment），Top-1 准确率也仅有 **$72.2\%$**，不仅显著低于参数更少的 MobileNetV3-Large（$5.4\text{ M}$ 参数，**$75.2\%$** [3]），而且一旦撤掉重度数据增强，精度会直接雪崩逾 $15$ 个百分点。
2. **下游密集检测/分割迁移笨重**：纯 ViT 的扁平 Token 序列不具备天然的金字塔多尺度空间特征图，挂接移动端轻量检测头（如 SSDLite）和分割头（DeepLabv3）时定位精度粗糙。

反观纯轻量 CNN（MobileNetV2/V3），局部卷积核每次只看 $3 \times 3$ 邻域，建模跨图像的全局几何关系只能靠不断堆深层数与下采样。MobileViT（Mehta & Rastegari, ICLR 2022 [1]）的核心思路就是**把 Transformer 重新拆装成一种“兼具二维局部归纳偏置与全图感受野的广义卷积块”**，在约 $5.6\text{ M}$ 参数预算下把 ImageNet-1K Top-1 推至 **$78.4\%$**。

---

## 2 核心机制：MobileViT Block 不跳步张量变换链

标准卷积在底层实现中等价于三步：`Unfold（im2col 展开局部滑窗）` $\to$ `局部矩阵乘滤波` $\to$ `Fold（折回空间特征图）`。MobileViT Block 保留首尾的局部空间编码与折叠融合，唯独把中间的“局部矩阵乘”替换成“**跨 Patch 同相对像素位置的全局 Transformer**”（原文 Section 3.1，Figure 1b）。

设输入特征张量为 $X \in \mathbb{R}^{B \times C \times H \times W}$（其中 $B$ 为批大小，$C$ 为输入通道数，$H \times W$ 为当前 Stage 的空间分辨率），完整五步张量变换链如下：

1. **局部空间编码（Local Representation）**：
    先过一层步长为 $1$ 的标准 $3 \times 3$ 卷积提取每个像素周围 $3 \times 3$ 邻域的局部纹理，再接一层 $1 \times 1$ 逐点卷积将通道维从 $C$ 投射到 Transformer 隐藏维 $d$（通常设 $d > C$）：

    $$X_L = \mathrm{Conv}_{1\times 1}\!\left(\mathrm{Conv}_{3\times 3}(X)\right) \in \mathbb{R}^{B \times d \times H \times W}$$

2. **非重叠网格展开（Unfold）**：
    选定局部小块尺寸 $h \times w$（论文默认取 $h = w = 2$，块内像素总数 $P = h \cdot w = 4$；要求 $H$ 能被 $h$ 整除、$W$ 能被 $w$ 整除），将 $H \times W$ 特征图切分为 $N = \frac{H \cdot W}{P}$ 个互不重叠的小块，重排张量轴为：

    $$X_U = \mathrm{Unfold}(X_L) \in \mathbb{R}^{B \times P \times N \times d}$$

    **物理维度对齐**：$P = 4$ 索引的是每个 $2 \times 2$ 小块内部的**相对空间方位** $p \in \{1\text{ (左上)}, 2\text{ (右上)}, 3\text{ (左下)}, 4\text{ (右下)}\}$；$N$ 索引的是全图从左到右、从上到下的**第 $n$ 个 Patch**。

3. **跨 Patch 同方位像素的全局自注意力（Global Processing）**：
    这是 MobileViT 最精妙的一步——它**不在块内 4 个像素之间做注意力，而是固定每一个相对方位 $p \in \{1, \dots, P\}$，沿着全图 $N$ 个 Patch 独立运行 $L$ 层标准多头自注意力 Transformer**（$P$ 组序列在实现中直接并入 Batch 维以 $[B \cdot P,\; N,\; d]$ 并行矩阵乘）：

    $$X_G(:, p, :, :) = \mathrm{Transformer}_L\!\left(X_U(:, p, :, :)\right) \in \mathbb{R}^{B \times N \times d}, \qquad \forall p \in \{1, \dots, P\}$$

    **为什么不需要绝对位置编码（Positional Encoding）也不会丢空间位置，且感受野还能覆盖全图 $H \times W$ 每一个像素？**
    - **不丢位置**：$p$ 轴死死锁住了块内相对坐标，而后面的 `Fold` 操作严格按原网格顺序拼回 $N$ 个块，因此**无需额外加正弦或可学习位置编码**就能天然支持任意输入分辨率的检测/分割多尺度训练！
    - **全像素感受野无盲区**：虽然自注意力阶段“左上角像素（$p=1$）”只和其他 Patch 的“左上角像素”直接交换信息，但别忘了第 1 步已经跑过一层 $3 \times 3$ 卷积——每个左上角像素在进 Transformer 之前，早已把同块及相邻块内右上、左下、右下全部邻近像素的信息聚合进自身向量里了！因此有效感受野精准覆盖整幅 $H \times W$ 图像（原文 Figure 2）。

4. **空间折叠还原（Fold）**：
    将全局交互后的 $X_G \in \mathbb{R}^{B \times P \times N \times d}$ 按 `Unfold` 的逆映射折回二维空间网格：

    $$X_F = \mathrm{Fold}(X_G) \in \mathbb{R}^{B \times d \times H \times W}$$

5. **通道压缩与局部-全局残差融合（Fusion）**：
    先用 $1 \times 1$ 卷积把 $X_F$ 从 $d$ 维压回原始通道数 $C$，再与模块最开始的原始输入 $X$ 沿通道维拼接成 $2C$ 通道张量，最后过一层 $3 \times 3$ 卷积把局部细节与全局上下文深度融合：

    $$Y = \mathrm{Conv}_{3\times 3}\!\left(\mathrm{Concat}\!\left(X,\; \mathrm{Conv}_{1\times 1}(X_F)\right)\right) \in \mathbb{R}^{B \times C \times H \times W}$$

整网宏架构（原文 Figure 1b）在浅层高分辨率阶段（$H/2, H/4$）沿用高效的 MobileNetV2 倒残差块（MV2 Block）做下采样与基础边缘提取，仅在深层三个语义 Stage（空间尺寸 $32 \times 32$、$16 \times 16$、$8 \times 8$，基于 $256 \times 256$ 输入）嵌入上述 MobileViT Block（堆叠层数分别为 $L = 2, 4, 3$）。

---

## 3 最小手算算例：自注意力复杂度从 $\mathcal{O}((HW)^2 d)$ 降至 $\mathcal{O}(P \cdot N^2 d)$

为什么在 $32 \times 32$ 特征图上不能直接对所有像素跑全局自注意力，而必须走 `Unfold` 分组？我们取 `MobileViT-S` 第 1 个混合 Stage 的真实超参手算单层自注意力核心矩阵乘（$Q K^\top$ 与 $\mathrm{Attn} \cdot V$）的计算量与注意力矩阵体积：
- 给定输入特征尺寸：$H = 32,\; W = 32$（总空间像素数 $M = H \cdot W = 1{,}024$），Transformer 通道维 $d = 144$，批大小 $B = 1$，取 Patch 尺寸 $h = w = 2 \implies P = 4$，Patch 数量 $N = \frac{1{,}024}{4} = 256$。

1. **朴素逐像素全局自注意力（序列长 $M = HW = 1{,}024$）**：
    - 注意力分数矩阵 $A = \mathrm{Softmax}(Q K^\top / \sqrt{d_k})$ 元素个数（单头基数）：

        $$M^2 = (1{,}024)^2 = \mathbf{1{,}048{,}576\text{ 个元素}}$$

    - $Q K^\top$ 与 $A V$ 两步序列相关性矩阵乘加次数（总复杂度 $\mathcal{O}((HW)^2 d)$）：

        $$\mathrm{MAC}_{\text{pixel}} = 2 \times (HW)^2 \times d = 2 \times 1{,}048{,}576 \times 144 = \mathbf{301{,}989{,}888 \approx 302.0\text{ M MACs}}$$

2. **MobileViT 分位置跨 Patch 自注意力（$P = 4$ 组，每组序列长 $N = 256$）**：
    - 注意力分数矩阵总元素数：

        $$P \times N^2 = P \times \left(\frac{HW}{P}\right)^2 = \frac{(HW)^2}{P} = 4 \times (256)^2 = \mathbf{262{,}144\text{ 个元素}}$$

    - $Q K^\top$ 与 $A V$ 两步总乘加次数（总复杂度 $\mathcal{O}(P \cdot N^2 d) = \mathcal{O}\big(\frac{(HW)^2 d}{P}\big)$）：

        $$\mathrm{MAC}_{\text{MobileViT}} = 2 \times P \times N^2 \times d = 2 \times 4 \times 65{,}536 \times 144 = \mathbf{75{,}497{,}472 \approx 75.5\text{ M MACs}}$$

**手算结论**：二次方注意力项的计算量与注意力分数矩阵峰值内存**精确缩减为原来的 $1/P = 1/4$**（单层立省 $226.5\text{ M MACs}$）；在高分辨率密集分割任务（如输入 $512 \times 512$，$H=W=64$）中若改取 $h = w = 4$（$P = 16$），二次方开销直接锐减 **$16$ 倍**，而全图有效感受野依然保持 $100\%$ 覆盖。

---

## 4 原论文核心实验证据（Mehta & Rastegari, ICLR 2022 Tables 1–6）

### 4.1 ImageNet-1K 图像分类（$256 \times 256$ 输入，无外部预训练数据）

| 模型变体 / 对比基线 | 架构类型 | 参数量 | 计算量（MACs） | ImageNet-1K Top-1 | 关键对比结论（原文 Table 1 & Figure 1a） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **MobileViT-XXS** [1] | CNN + ViT 混合 | **$1.3\text{ M}$** | $\sim 0.4\text{ G}$ | **$69.0\%$** | 超微型预算下优于 MobileNetV3-Small 档位 |
| **MobileViT-XS** [1] | CNN + ViT 混合 | **$2.3\text{ M}$** | $\sim 1.1\text{ G}$ | **$74.8\%$** | 仅 $2.3\text{ M}$ 参数逼近 $5.4\text{ M}$ 的 MobileNetV3-Large |
| **MobileNetV2-$1.0\times$** [2] | 纯轻量 CNN | $3.5\text{ M}$ | $0.3\text{ G}$ | $72.0\%$（$73.3\%$ 同配方） | 算力极低，但缺乏全局上下文建模 |
| **MobileNetV3-Large** [3] | NAS 轻量 CNN | $5.4\text{ M}$ | $0.22\text{ G}$ | $75.2\%$ | 移动端纯 CNN 工业基准 |
| **DeiT-Tiny** | 纯 ViT | $5.7\text{ M}$ | $1.3\text{ G}$ | $72.2\%$ | 极度依赖强数据增强，无卷积偏置掉点严重 |
| **MobileViT-S** [1] | CNN + ViT 混合 | **$5.6\text{ M}$** | $\sim 2.0\text{ G}$ | **$78.4\%$** | 同参数级**高出 MobileNetV3 $+3.2\text{ pp}$、高出 DeiT-Tiny $+6.2\text{ pp}$** |

### 4.2 下游移动端目标检测与语义分割通用骨干验证

- **MS-COCO 目标检测（统一挂接轻量 SSDLite 检测头，原文 Table 4）**：`MobileViT-S + SSDLite` 以 $5.7\text{ M}$ 总参数达到 **$27.7\text{ mAP}$**，大幅领先相近参数量的 `MobileNetV3 + SSDLite`（$4.9\text{ M},\; 22.0\text{ mAP}$，提升 **$+5.7\text{ mAP}$**）、`MobileNetV2 + SSDLite`（$4.3\text{ M},\; 22.1\text{ mAP}$）以及参数量高达 $32.9\text{ M}$ 的 `VGG + SSD`（$25.1\text{ mAP}$）。
- **PASCAL VOC 2012 语义分割（统一挂接 DeepLabv3 头，原文 Table 5）**：`MobileViT-S + DeepLabv3` 达到 **$79.1\%\text{ mIoU}$**（`MobileViT-XXS` 仅 $1.9\text{ M}$ 参数即达 $73.6\%\text{ mIoU}$），显著超过 `MobileNetV2 + DeepLabv3` 的 $75.7\%\text{ mIoU}$。

---

## 5 失效边界与工程代价：为什么移动端实测延迟远不如参数量那么“轻”？

读 MobileViT 绝不能只盯着“$5.6\text{ M}$ 参数赢了 $5.4\text{ M}$ 的 MobileNetV3 $+3.2\%$”就贸然往低算力网关上搬。仔细核对原论文第 4.4 节（Table 8，基于 **iPhone 12 + Apple Neural Engine Core ML** 实测），会看到一个极其实诚的工程反差：**参数量相近的 MobileNetV2 在 iPhone 12 上推理一帧仅需约 $0.9\text{ ms}$，而 MobileViT-S 的实测延迟却在 $7\text{--}10\text{ ms}$ 量级（慢了近一个数量级）**！这背后的三大硬件瓶颈正是所有边缘混合 ViT 部署的生命线：

1. **`Unfold` / `Fold` 引发的非连续内存重排（Memory-Bound 刺客）**：
    注意看前面的表格：`MobileViT-S` 参数量虽只有 $5.6\text{ M}$，但总计算量（$\sim 2.0\text{ G MACs}$）本身就是 `MobileNetV3-Large`（$0.22\text{ G MACs}$）的 **$9$ 倍**！更致命的是，`Unfold` 把连续存放的二维行优先特征图按 $2 \times 2$ 网格交错拆成 $P=4$ 组切片、算完注意力再用 `Fold` 交错织回，在底层计算图中会编译成一连串 `Reshape` + `Transpose`（或跨步 `Gather/Scatter`）内存搬运指令。这些算子 **FLOPs 为 0，却无法与前后算子做寄存器级融合，强行打断了移动端 GPU/NPU 的片上 SRAM 流水线**，产生大量低带宽利用率的跨步 DRAM 读写。
2. **专用卷积硬件倾斜与 Softmax/LayerNorm 算子回退**：
    手机 SoC 与嵌入式 NPU（如瑞芯微 RK3588、地平线 BPU、寒武纪 MLU 早期边缘核）花了几代晶体管预算把 $3 \times 3$ / $1 \times 1$ INT8 卷积做到了极致硬件流水，却往往没有独立的超越函数与归约硬件来跑多头自注意力里的动态 `Softmax` 与逐 Token `LayerNorm`。一旦这两个算子不被 NPU 原生支持，推理图就会在每一个 MobileViT Block 里发生 **NPU $\to$ ARM CPU $\to$ NPU 的跨设备内存拷页与同步等待**，仅上下文切换就能吃掉数毫秒。
3. **INT8 训练后量化（PTQ）掉点风险高于纯 CNN**：
    卷积 + BN + ReLU6 的激活值域天然有界且平滑；而 MobileViT 深层 Transformer 块的线性投影与残差累加无上界截断，容易产生跨通道幅值相差十余倍的激活离群值（见 [model-compression-edge](model-compression-edge.md) 第 2.2 节），直接套用普通视觉 CNN 的 Per-tensor INT8 PTQ 常出现 $2\text{--}5\text{ pp}$ 的显著掉点，工程上通常需要将 Attention / LayerNorm 保留在 FP16 混合精度或执行 QAT 微调。

> **技术演进印证**：正是为了砍掉 MobileViT 第一代在端侧延迟上的这两大痛点，原作者次年推出的 **MobileViTv2**（Mehta & Rastegari, 2022 [4]）用元素级乘加的**可分离自注意力（Separable Self-Attention）**将 $\mathcal{O}(N^2)$ 复杂度彻底压至线性 $\mathcal{O}(N)$；而 **EfficientFormer**（Li et al., NeurIPS 2022 [5]）与 **FastViT** 则干脆在浅中层全面禁用 4D $\leftrightarrow$ 3D 高频 Reshape，仅在最末端低分辨率特征图（如 $7 \times 7$）执行单次无重排全局注意力，将移动端延迟重新拉回 $1\text{--}2\text{ ms}$ 区间。

---

## 参考文献

[1] S. Mehta and M. Rastegari, "MobileViT: Light-weight, General-purpose, and Mobile-friendly Vision Transformer," in *Proc. ICLR*, 2022. arXiv:2110.02178.

[2] M. Sandler, A. Howard, M. Zhu, A. Zhmoginov, and L.-C. Chen, "MobileNetV2: Inverted Residuals and Linear Bottlenecks," in *Proc. IEEE/CVF CVPR*, 2018, pp. 4510–4520. DOI: 10.1109/CVPR.2018.00474.

[3] A. Howard, M. Sandler, G. Chu, L.-C. Chen, B. Chen, M. Tan, W. Wang, Y. Zhu, R. Pang, V. Vasudevan, Q. V. Le, and H. Adam, "Searching for MobileNetV3," in *Proc. IEEE/CVF ICCV*, 2019, pp. 1314–1324. DOI: 10.1109/ICCV.2019.00140.

[4] S. Mehta and M. Rastegari, "Separable Self-attention for Mobile Vision Transformers (MobileViTv2)," *Transactions on Machine Learning Research (TMLR)*, 2023. arXiv:2206.02680.

[5] Y. Li, G. Yuan, Y. Wen, J. Hu, G. Evangelidis, S. Tulyakov, Y. Wang, and J. Ren, "EfficientFormer: Vision Transformers at MobileNet Speed," in *Proc. NeurIPS*, vol. 35, 2022, pp. 12934–12949. arXiv:2206.01191.
