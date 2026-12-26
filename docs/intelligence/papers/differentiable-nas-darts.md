---
schema_version: '1.0'
id: differentiable-nas-darts
title: DARTS 可微分架构搜索与边缘模型设计
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 24
prerequisites:
  - nas-edge-models
  - one-shot-nas-edge
tags:
  - DARTS
  - NAS
  - 可微分搜索
  - 边缘模型
  - AutoML
  - 模型设计
target_paper:
  title: "DARTS: Differentiable Architecture Search"
  authors:
    - Hanxiao Liu
    - Karen Simonyan
    - Yiming Yang
  year: 2019
  doi: 10.48550/arXiv.1806.09055
  url: https://arxiv.org/abs/1806.09055
---
# DARTS 可微分架构搜索与边缘模型设计

| 字段 | 内容 |
| :--- | :--- |
| **目标论文** | DARTS: Differentiable Architecture Search |
| **作者** | Hanxiao Liu, Karen Simonyan, Yiming Yang (CMU & DeepMind) |
| **发表会议** | ICLR 2019 |
| **原文与代码** | [arXiv:1806.09055](https://arxiv.org/abs/1806.09055) · `https://github.com/quark0/darts` |

---

## 1 具体场景与真问题：离散选算子为什么把早期 NAS 拖入算力泥潭？

在 DARTS 出现之前，强化学习驱动的 NASNet（Zoph et al., CVPR 2018 [2]）需要训练约 $20{,}000$ 个独立候选子网，耗费 **$2{,}000$ GPU-days**；进化算法驱动的 AmoebaNet（Real et al., AAAI 2019 [3]）更消耗高达 **$3{,}150$ GPU-days**。算力失控的数学根源在于：**“在第 $(i, j)$ 条边上究竟选 $3\times 3$ 卷积还是选最大池化”是一个离散分类决策**，其独热选择算子对架构选择的导数处处为 $0$ 或无定义，导致反向传播完全无法跨越结构决策边界，只能把架构评估当成昂贵的黑盒零阶采样。

DARTS（Liu et al., ICLR 2019 [1]）解决了这个基础问题：通过**混合操作连续松弛（Continuous Relaxation）**将离散拓扑空间映射为连续可微向量空间 $\alpha$，并用**双层优化（Bi-level Optimization）**交替更新网络权重 $w$ 与架构参数 $\alpha$，在单张 GTX 1080 Ti 上仅用 **$1.5\text{--}4$ GPU-days** 即可搜出达到 $574\text{ M}$ MACs 移动端预算的高性能卷积架构，直接奠定了后续 FBNet、ProxylessNAS 等所有边缘可微硬件感知 NAS 的算法底座。

---

## 2 核心机制：Cell 图拓扑、连续松弛与双层梯度推导

### 2.1 有向无环图（DAG）Cell 的输入输出定义

DARTS 搜索的不是整网每一层，而是可重复堆叠的局部计算单元 **Cell**（分为保持空间尺寸的 Normal Cell 与 stride=2 尺寸减半、通道翻倍的 Reduction Cell）。一个卷积 Cell 是包含 $N = 7$ 个有序节点的有向无环图：
- **2 个输入节点**：$x^{(0)} = c_{k-2}$ 与 $x^{(1)} = c_{k-1}$（分别来自前两个 Cell 的输出特征图，经 $1\times 1$ 预处理卷积对齐为统一形状 $[B, C, H, W]$）；
- **4 个中间特征节点**：$x^{(2)}, x^{(3)}, x^{(4)}, x^{(5)}$，每个中间节点汇总其所有前驱节点的有向边变换结果：

    $$x^{(j)} = \sum_{i < j} o^{(i,j)}\!\left(x^{(i)}\right), \qquad j \in \{2, 3, 4, 5\}$$

    整个 Cell 内部共有 $\sum_{j=2}^{5} j = 2 + 3 + 4 + 5 = \mathbf{14\text{ 条有向边}}$ $(i, j)$；
- **1 个输出节点**：$x^{(6)} = \mathrm{Concat}\!\left(x^{(2)}, x^{(3)}, x^{(4)}, x^{(5)}\right) \in \mathbb{R}^{B \times 4C \times H \times W}$（沿通道维拼接 4 个中间节点）。

在卷积搜索空间中，每条有向边 $(i, j)$ 共享 $|\mathcal{O}| = 8$ 种候选操作集合 $\mathcal{O}$：
1. `sep_conv_3x3`（两遍串联的 ReLU-Conv3x3DW-Conv1x1PW-BN）
2. `sep_conv_5x5`
3. `dil_conv_3x3`（空洞率 dilation=2 的深度可分离卷积）
4. `dil_conv_5x5`
5. `max_pool_3x3`（无参池化）
6. `avg_pool_3x3`（无参池化）
7. `skip_connect`（恒等映射 $o(x)=x$，Reduction Cell stride=2 时为因子化降采样）
8. `none` / `zero`（输出全零张量 $o(x)=\mathbf{0}$，代表切断节点 $i$ 与 $j$ 之间的边）

### 2.2 混合操作连续松弛（Continuous Relaxation）

DARTS 不在搜索期做硬选择，而是为每条边 $(i, j)$ 赋予一个连续可学习的架构参数向量 $\alpha^{(i,j)} \in \mathbb{R}^{|\mathcal{O}|}$（单个 Cell 共 $14 \times 8 = 112$ 个标量，Normal + Reduction 两套 Cell 共 $224$ 个架构标量），用 Softmax 归一化权重将该边上全部 $8$ 个候选算子的输出张量逐元素加权求和：

$$\bar{o}^{(i,j)}(x) = \sum_{o \in \mathcal{O}} \frac{\exp\!\left(\alpha_o^{(i,j)}\right)}{\sum_{o' \in \mathcal{O}} \exp\!\left(\alpha_{o'}^{(i,j)}\right)}\, o(x)$$

松弛之后，验证集损失 $\mathcal{L}_{\mathrm{val}}(w, \alpha)$ 对任意架构分量 $\alpha_o^{(i,j)}$ 均连续可导。搜索收敛后执行**两步硬离散化导出（Discretization）**：
1. 剔除表示断连的 `zero` 操作，每条边 $(i, j)$ 仅保留混合权重最大的非零操作 $o^{*(i,j)} = \arg\max_{o \in \mathcal{O} \setminus \{\text{zero}\}} \alpha_o^{(i,j)}$，并以 $\max_{o \neq \text{zero}} \frac{\exp(\alpha_o^{(i,j)})}{\sum_{o'} \exp(\alpha_{o'}^{(i,j)})}$ 作为该边的强度分；
2. 对每个中间节点 $j \in \{2, 3, 4, 5\}$，在其所有前驱入边 $\{i < j\}$ 中**仅保留强度分最高的 $2$ 条入边**（其余切断）。最终导出的稀疏离散 Cell 共保留 $4 \times 2 = 8$ 条单算子边，堆叠至目标层数（如 CIFAR-10 堆 $20$ 个 Cell，ImageNet 堆 $14$ 个 Cell）后清空权重从头训练。

### 2.3 双层优化（Bi-level Optimization）与一阶/二阶梯度近似

为什么不能把 $w$ 和 $\alpha$ 拼在一起，直接在同一份训练集上最小化 $\min_{w, \alpha} \mathcal{L}_{\mathrm{train}}(w, \alpha)$？因为参数量大的 $5\times 5$ 卷积总是比无参操作更容易记住训练集噪声，单数据集联合优化会让 $\alpha$ 迅速过拟合，搜出泛化极差的臃肿结构。DARTS 将数据集对半切分为训练集与验证集，建立内层训权重 $w$、外层调架构 $\alpha$ 的双层优化问题（原文 Section 2.2–2.3）：

$$\min_{\alpha} \; \mathcal{L}_{\mathrm{val}}\!\left(w^*(\alpha),\; \alpha\right) \qquad \text{s.t.} \qquad w^*(\alpha) = \arg\min_{w} \; \mathcal{L}_{\mathrm{train}}(w, \alpha)$$

对每个 $\alpha$ 精确迭代出收敛解 $w^*(\alpha)$ 不可承受。DARTS 用当前权重 $w$ 沿训练集负梯度迈出**单步虚拟学习率 $\xi$** 后的 $w'(\alpha) = w - \xi \nabla_w \mathcal{L}_{\mathrm{train}}(w, \alpha)$ 近似 $w^*(\alpha)$。根据复合函数链式求导法则：

$$\nabla_{\alpha} \mathcal{L}_{\mathrm{val}}\!\left(w'(\alpha),\; \alpha\right) = \nabla_{\alpha} \mathcal{L}_{\mathrm{val}}(w', \alpha) - \xi\,\nabla_{\alpha, w}^2 \mathcal{L}_{\mathrm{train}}(w, \alpha)\,\nabla_{w'} \mathcal{L}_{\mathrm{val}}(w', \alpha)$$

这里衍生出两种工程开销与精度截然不同的近似：

- **一阶近似（First-Order Approximation，令 $\xi = 0$）**：
    假定当前权重 $w$ 已经是当前架构 $\alpha$ 的最优响应（忽略 $\alpha$ 微调引起 $w^*$ 移动的耦合项），外层梯度简化为 $\nabla_{\alpha} \mathcal{L}_{\mathrm{val}}(w, \alpha)$。每步只需在训练集更一次 $w$、在验证集更一次 $\alpha$，速度最快（CIFAR-10 搜索 $1.5$ GPU-days），但因漏掉了二阶耦合信息，离散化后的测试误差略高（$3.00\%$ vs 二阶 $2.76\%$）。
- **二阶有限差分近似（Second-Order Finite Difference，$\xi > 0$）**：
    二阶混合海森矩阵与向量的乘积 $\nabla_{\alpha, w}^2 \mathcal{L}_{\mathrm{train}}(w, \alpha) \cdot v$（记向量 $v = \nabla_{w'} \mathcal{L}_{\mathrm{val}}(w', \alpha)$）若显式展开矩阵将耗尽内存。取极小扰动步长 $\epsilon = \frac{0.01}{\|v\|_2}$，构造正负扰动权重 $w^{\pm} = w \pm \epsilon v$，利用泰勒中心差分：

    $$\nabla_{\alpha, w}^2 \mathcal{L}_{\mathrm{train}}(w, \alpha)\,v \approx \frac{\nabla_{\alpha} \mathcal{L}_{\mathrm{train}}(w^+, \alpha) - \nabla_{\alpha} \mathcal{L}_{\mathrm{train}}(w^-, \alpha)}{2\epsilon}$$

    这样无需构造任何二阶矩阵，仅用两次关于 $\alpha$ 的一阶反向传播就精确逼近了海森-向量积，复杂度严格保持 $\mathcal{O}(|w| + |\alpha|)$（CIFAR-10 搜索耗时 $4$ GPU-days）。

---

## 3 最小算例：8 算子同时驻留导致的显存膨胀账本

原始 DARTS 最致命的硬件瓶颈是**搜索期显存按 $|\mathcal{O}|$ 倍膨胀**，这也是它为什么无法直接在高分辨率图像或边缘网关上运行搜索的原因。

仔细考察 $\bar{o}^{(i,j)}(x^{(i)}) = \sum_{o \in \mathcal{O}} p_o^{(i,j)} o(x^{(i)})$ 的反向传播求导项：

$$\frac{\partial \mathcal{L}_{\mathrm{val}}}{\partial \alpha_o^{(i,j)}} = \sum_{o' \in \mathcal{O}} \left\langle \frac{\partial \mathcal{L}_{\mathrm{val}}}{\partial \bar{o}^{(i,j)}},\; o'\!\left(x^{(i)}\right) \right\rangle p_o^{(i,j)}\big(\delta_{o, o'} - p_{o'}^{(i,j)}\big)$$

为了算出梯度内积 $\langle \frac{\partial \mathcal{L}}{\partial \bar{o}}, o'(x^{(i)}) \rangle$，自动求导图**必须在显存中同时保留每条边上全部 $|\mathcal{O}| = 8$ 个候选算子前向吐出的完整特征张量**（以及 `sep_conv` 内部串联的 2 层卷积与 BN 中间激活）！

我们手算一下原始 DARTS 搜索超网（堆叠 $8$ 个 Cell，Batch Size $B = 64$，输入 $32 \times 32$，初始通道 $C = 16$，FP32 单元素占 $4\text{ B}$）在第 1 个 Normal Cell 上的前向激活显存开销：
1. **单条边、单个输出张量体积**：

    $$M_{\text{tensor}} = B \times C \times H \times W \times 4\text{ B} = 64 \times 16 \times 32 \times 32 \times 4\text{ B} = 4{,}194{,}304\text{ B} = 4.0\text{ MB}$$

2. **单条边 $8$ 个候选算子的全部驻留激活**：
    - `max_pool`、`avg_pool`、`skip_connect`、`zero` 各产生 $1$ 个输出张量（共 $4 \times 4.0 = 16.0\text{ MB}$）；
    - `dil_conv_3x3` 与 `dil_conv_5x5` 各含 ReLU $\to$ DW $\to$ PW $\to$ BN 四步中间缓存（各约 $4$ 份张量，共 $2 \times 4 \times 4.0 = 32.0\text{ MB}$）；
    - `sep_conv_3x3` 与 `sep_conv_5x5` 在 DARTS 实现中是**两遍串联**的 ReLU-DW-PW-BN（各约 $8$ 份张量，共 $2 \times 8 \times 4.0 = 64.0\text{ MB}$）。
    - **仅 1 条边的全部前向激活驻留量** $\approx 16.0 + 32.0 + 64.0 = \mathbf{112.0\text{ MB}}$！
3. **单个 Cell（14 条边）与全网**：
    $14 \times 112.0\text{ MB} = \mathbf{1{,}568\text{ MB} \approx 1.53\text{ GB}}$！$8$ 个 Cell 叠加（后几个 Stage 分辨率减半的同时通道数翻倍，$C \cdot H \cdot W$ 仅减半一次，激活与反向梯度缓冲合计）立刻逼近 **$9\text{--}10.5\text{ GB}$**，刚好卡死在单张 $11\text{ GB}$ GTX 1080 Ti 的爆显存边缘。一旦换成 ImageNet 标准分辨率 $224 \times 224$（空间像素面积放大 $(224/32)^2 = 49$ 倍！），哪怕 Batch Size 砍半到 $32$，激活显存也会飙升到 $>200\text{ GB}$ 当场 OOM。因此原始 DARTS 只能在 $32\times 32$ 的 CIFAR-10 上搜代理 Cell，再硬搬到 ImageNet 上重训。

---

## 4 原论文核心实验证据（Liu et al., ICLR 2019 Tables 1–3）

| 评估基准与指标 | NASNet-A (RL) [2] | AmoebaNet-B (进化) [3] | ENAS (RL 权重共享) | DARTS (一阶, $\xi=0$) [1] | DARTS (二阶, $\xi>0$) [1] | PC-DARTS (通道采样改进) [4] |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **CIFAR-10 测试误差**（+Cutout） | $2.65\%$ | $2.55 \pm 0.05\%$ | $2.89\%$ | $3.00 \pm 0.14\%$ | **$2.76 \pm 0.09\%$** | **$2.57 \pm 0.09\%$** |
| **CIFAR-10 模型参数量** | $3.3\text{ M}$ | $2.8\text{ M}$ | $4.6\text{ M}$ | $3.3\text{ M}$ | **$3.3\text{ M}$** | $3.6\text{ M}$ |
| **搜索算力成本（GPU-days）** | $2{,}000$ | $3{,}150$ | $0.5$ | **$1.5$** | **$4.0$** | **$0.1$** |
| **ImageNet 移动端 Top-1 / Top-5 误差** | $26.0\%\;/\;8.4\%$ | $26.0\%\;/\;8.5\%$ | — | — | **$26.7\%\;/\;8.7\%$**（即 **$73.3\%$ Top-1**） | **$24.2\%\;/\;7.3\%$**（直接搜 ImageNet 达 **$75.8\%$ Top-1**） |
| **ImageNet 参数量 / MACs** | $5.3\text{ M}\;/\;564\text{ M}$ | $5.3\text{ M}\;/\;555\text{ M}$ | — | — | **$4.7\text{ M}\;/\;574\text{ M}$** | $5.3\text{ M}\;/\;597\text{ M}$ |

此外在 Penn Treebank（PTB）循环神经网络语言建模基准上（论文 Table 2），DARTS（二阶）仅用 $1$ GPU-day 即搜出测试困惑度（Perplexity）**$55.7$**（参数量 $23\text{ M}$）的 RNN Cell，显著优于 ENAS（$58.6$）与手工 LSTM。

---

## 5 失效边界、跳跃连接坍缩机理与面向边缘的改进

### 5.1 跳跃连接坍缩（Skip-Connection Collapse）数学机理

任何复现过原始 DARTS 并试图把搜索轮数从默认 $50$ epoch 延长到 $100\text{--}200$ epoch 的研究者，都会撞上著名的**架构坍缩现象**（Zela et al., ICLR 2020 RobustDARTS [5]; Chu et al., ECCV 2020 FairDARTS [6]）：随着搜索推进，Normal Cell 里几乎所有边的最大权重都被无参的 `skip_connect` 垄断（8 条保留边中出现 6–8 条跳连），导出的离散网络退化为几乎不含卷积层的浅层恒等短路，验证误差暴增数倍！

其崩溃闭环源于**非公平的梯度捷径竞争**：
1. 在超网训练中前期，卷积分支权重 $w$ 尚未充分收敛，输出特征含噪且多层链式求导存在衰减；而 `skip_connect`（$o(x) = x$）扮演了 ResNet 残差短路的物理角色，能让损失梯度毫无衰减地直传浅层，迅速压低当前步的 $\mathcal{L}_{\mathrm{val}}$；
2. 外层梯度 $\nabla_\alpha \mathcal{L}_{\mathrm{val}}$ 发现增大 $\alpha_{\text{skip}}$ 最快降损，于是持续推高 $\alpha_{\text{skip}}$；
3. 由于**所有候选操作绑定在同一个归一化总和为 1 的 Softmax 里**（排他竞争），$p_{\text{skip}} \to 1$ 必然把卷积算子的权重 $p_{\text{conv}}$ 挤压至趋近 $0$，导致卷积核权重 $w$ 分配到的有效反向梯度 $p_{\text{conv}} \frac{\partial \mathcal{L}}{\partial \bar{o}}$ 越来越微弱，更追不上跳连；
4. 在导出离散网络瞬间，原本还剩 $15\%\text{--}25\%$ 混合权重帮忙提特征的卷积分支被 $\arg\max$ 一刀砍掉，连续超网与离散子网出现灾难性落差（Discretization Gap），对应验证损失曲面关于 $\alpha$ 的海森主特征值 $\lambda_{\max}(\nabla_\alpha^2 \mathcal{L}_{\mathrm{val}})$ 急剧飙升 [5]。

### 5.2 PC-DARTS 局部通道采样改进（Xu et al., ICLR 2020 [4]）

PC-DARTS 用一个极简结构改动同时击穿了“**显存 $8\times$ 膨胀**”和“**跳跃连接坍缩**”两大顽疾：引入二值通道掩码 $S_{i,j}$，每次前向仅随机抽取输入特征图 $x^{(i)}$ 中 **$1/K$ 比例的通道**（论文取 $K = 4$，即仅 $25\%$ 通道）送入 $|\mathcal{O}| = 8$ 个混合算子，其余 $(1 - 1/K) = 75\%$ 的通道完全不进算子，直接恒等旁路并在输出端拼回：

$$f_{i,j}\!\left(x^{(i)}; S_{i,j}\right) = \mathrm{Concat}\!\left(\sum_{o \in \mathcal{O}} \frac{\exp(\alpha_o^{(i,j)})}{\sum_{o' \in \mathcal{O}} \exp(\alpha_{o'}^{(i,j)})}\, o\!\left(S_{i,j} * x^{(i)}\right),\;\; (1 - S_{i,j}) * x^{(i)}\right)$$

同时在入边汇合处乘上归一化的边重要性标量 $\beta^{(i,j)}$ 以平滑跨 step 随机抽通道带来的波动。这一设计的双重红利一目了然：
- **显存与耗时立降 $75\%$**：进入 8 个混合算子的张量通道维缩小为 $C/4$，激活显存降至 $1/4$，允许把搜索 Batch Size 放大 $4$ 倍（梯度方差更小），在 CIFAR-10 上把搜索时间从 $4$ GPU-days 压缩 $40$ 倍至 **$0.1$ GPU-days**，并首次能在单机上直接对 ImageNet 数据集跑完整可微搜索；
- **天然瓦解 `skip_connect` 的残差特权**：既然每条边已经有 $75\%$ 的通道默认走恒等旁路短路，梯度传播本来就无比顺畅，`skip_connect` 在剩余 $25\%$ 通道里不再享有垄断性的梯度捷径优势，实测即使延长搜索也不会发生跳连坍缩。

### 5.3 为什么原始 DARTS Cell 不适合直接部署到边缘设备？

即便修正了坍缩，原始 DARTS 搜出的多节点 DAG Cell 直接编译到手机 NPU 或嵌入式 MCU 上仍会出现严重水土不服：
1. **高碎片度多分支拓扑拖垮边缘访存与峰值 SRAM**：ShuffleNetV2（Ma et al., ECCV 2018）硬件准则早已证明，多分支并行拼接（每个 Cell 内 14 条可能交叉引用的边 + 最终 4 节点 Concat）不仅打断 NPU 流水线导致高频 Kernel Launch，而且**在算出最后一个节点 $x^{(5)}$ 之前，前序节点 $x^{(0)}\dots x^{(4)}$ 的特征图全部不能释放内存**，在 $256\text{ KB}$ SRAM MCU 上峰值激活内存远劣于单链式 MobileNetV2/V3 拓扑。
2. **完全缺乏硬件延迟感知**：原始 $\mathcal{L}_{\mathrm{val}}$ 只看分类交叉熵，偏爱空洞卷积（`dil_conv`）与多路 Depthwise 分离卷积——空洞卷积由于跨步稀疏访存在绝大多数移动端 DSP/NPU 上缓存命中率极低。

**通往真正边缘部署的演进路径**：正是吸收了 DARTS 的可微松弛思想，同时**砍掉碎片化 DAG Cell、换回硬件友好的单链式 MBConv 宏骨架**，并引入 Gumbel-Softmax / 二值门控单路径采样 + 可微 LUT 延迟惩罚项 $\mathbb{E}[\mathrm{LAT}(\alpha)]$，才诞生了真正在手机和嵌入式芯片上大规模量产的 **ProxylessNAS**（Cai et al., ICLR 2019 [7]）与 **FBNet**（Wu et al., CVPR 2019 [8]）。

---

## 参考文献

[1] H. Liu, K. Simonyan, and Y. Yang, "DARTS: Differentiable Architecture Search," in *Proc. ICLR*, 2019. arXiv:1806.09055.

[2] B. Zoph, V. Vasudevan, J. Shlens, and Q. V. Le, "Learning Transferable Architectures for Scalable Image Recognition," in *Proc. IEEE/CVF CVPR*, 2018, pp. 8697–8710. DOI: 10.1109/CVPR.2018.00907.

[3] E. Real, A. Aggarwal, Y. Huang, and Q. V. Le, "Regularized Evolution for Image Classifier Architecture Search," in *Proc. AAAI*, vol. 33, no. 01, 2019, pp. 4780–4789. DOI: 10.1609/aaai.v33i01.33014780.

[4] Y. Xu, L. Xie, X. Zhang, X. Chen, G.-J. Qi, Q. Tian, and H. Xiong, "PC-DARTS: Partial Channel Connections for Memory-Efficient Architecture Search," in *Proc. ICLR*, 2020. arXiv:1907.05737.

[5] A. Zela, T. Elsken, T. Saikia, Y. Marrakchi, T. Brox, and F. Hutter, "Understanding and Robustifying Differentiable Architecture Search," in *Proc. ICLR*, 2020. arXiv:1909.09656.

[6] X. Chu, T. Zhou, B. Zhang, and J. Li, "Fair DARTS: Eliminating Unfair Advantages in Differentiable Architecture Search," in *Proc. ECCV*, 2020, pp. 465–480. arXiv:1911.12126.

[7] H. Cai, L. Zhu, and S. Han, "ProxylessNAS: Direct Neural Architecture Search on Target Task and Hardware," in *Proc. ICLR*, 2019. arXiv:1812.00332.

[8] B. Wu, X. Dai, P. Zhang, Y. Wang, F. Sun, Y. Wu, Y. Tian, P. Vajda, Y. Jia, and K. Keutzer, "FBNet: Hardware-Aware Efficient ConvNet Design via Differentiable Neural Architecture Search," in *Proc. IEEE/CVF CVPR*, 2019, pp. 10734–10742. DOI: 10.1109/CVPR.2019.01099.
