---
schema_version: '1.0'
id: model-compression-edge
title: 边缘 AI 模型压缩技术全景
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 26
prerequisites:
  - neural-network-quantization-int8
  - tflite-micro-model-optimization
tags:
- 模型压缩
- 量化
- 剪枝
- GPTQ
- AWQ
- 知识蒸馏
- 边缘AI
- TensorRT
---
# 边缘 AI 模型压缩技术全景

把云端训练好的神经网络直接搬上边缘网关或微控制器（Microcontroller Unit, MCU），通常会同时撞上两堵硬墙：**静态存储放不下权重，动态内存撑不住前向激活**。模型压缩不是单一技巧，而是围绕目标芯片的内存层级、乘累加（Multiply-Accumulate, MAC）吞吐和访存带宽，用**低比特量化（Quantization）**、**结构化剪枝（Pruning）**、**知识蒸馏（Knowledge Distillation）**与**神经架构搜索（NAS）**协同削减计算与存储开销。本文聚焦量化与剪枝的底层算术机制、峰值内存账本及推理编译落地；蒸馏与架构搜索的展开分析分别见 [knowledge-distillation-edge](knowledge-distillation-edge.md) 与 [nas-edge-models](nas-edge-models.md)。

---

## 1 真实瓶颈：为什么浅层激活比权重更容易撑爆端侧内存？

在云端 GPU（如 NVIDIA A100 80 GB HBM2e，带宽 $2\text{ TB/s}$）上，参数量 $25.6\text{ M}$、FP32 权重体积 $102.4\text{ MB}$ 的 ResNet-50 只是轻量基线；但到了边缘 SoC 与无操作系统的裸机 MCU 上，存储层级被严格切分为只读 Flash（存静态权重）与读写 SRAM（存运行时中间激活张量）：

| 硬件平台 | 典型芯片 | 读写内存（SRAM / DRAM） | 权重存储（Flash / eMMC） | 峰值功耗 | 核心受限资源 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 云端训练卡 | NVIDIA A100 | $80\text{ GB}$ HBM2e | TB 级 NVMe | $300\text{--}400\text{ W}$ | 多卡通信与矩阵利用率 |
| 边缘 AI 模组 | Jetson Orin Nano | $8\text{ GB}$ LPDDR5（CPU/GPU 共享） | $64\text{ GB}+$ NVMe/SD | $7\text{--}15\text{ W}$ | LPDDR5 带宽（$68\text{ GB/s}$）与散热 |
| 高阶物联网 MCU | STM32F746 | **$320\text{ KB}$ 片上 SRAM** | **$1\text{ MB}$ 片上 Flash** | $\sim 100\text{ mW}$ | **峰值激活 SRAM** 与 Flash 容量 |
| 超低功耗传感节点 | STM32L476 | **$128\text{ KB}$ 片上 SRAM** | **$1\text{ MB}$ 片上 Flash** | $10\text{--}30\text{ mW}$ | 几十 KB 级激活缓冲与电池能量 |

初学者常误以为“只要把权重压进 1 MB Flash 就能在 MCU 上跑起来”。MCUNet（Lin et al., NeurIPS 2020 [6]）揭示了更致命的现场问题：**在紧凑型卷积网络（如 MobileNetV2）的前几层，高空间分辨率的激活张量（Activation Tensor）远比权重更吃 SRAM**。

### 最小算例：256 KB SRAM 上的 MobileNetV2 浅层激活爆仓账本

以一块拥有 $256\text{ KB}$ SRAM（精确容量 $262{,}144\text{ B}$）、$1\text{ MB}$ Flash 的 Cortex-M4/M7 MCU 为例，考察输入分辨率为 $160 \times 160$ 的 INT8 量化 MobileNetV2（宽度系数 $1.0\times$）第 1 个扩展比为 $t=6$ 的倒残差块（Inverted Residual Block）：

1. **输入与中间张量尺寸**：该块输入张量 $\mathcal{T}_{\text{in}}$ 形状为 $[1, 16, 80, 80]$（每个 INT8 元素占 $1\text{ B}$）。
    - 第一步 $1 \times 1$ 扩展卷积将通道从 $16$ 放大 $6$ 倍至 $96$，输出激活张量 $\mathcal{T}_{\text{mid}}$ 形状为 $[1, 96, 80, 80]$。
    - 第二步 $3 \times 3$ 深度卷积（Depthwise Conv, stride=2）输出 $\mathcal{T}_{\text{dw}}$ 形状为 $[1, 96, 40, 40]$。
    - 第三步 $1 \times 1$ 投影卷积压缩至 $[1, 24, 40, 40]$。
2. **权重（Flash）与激活（SRAM）体积悬殊对比**：
    - 该块三层 INT8 权重总大小仅为：

        $$M_{\text{weight}} = (16 \times 96 \times 1 \times 1) + (96 \times 1 \times 3 \times 3) + (96 \times 24 \times 1 \times 1) = 1{,}536 + 864 + 2{,}304 = 4{,}704\text{ B} \approx 4.59\text{ KB}$$

    - 然而，在逐层顺序执行（Layer-by-Layer Execution）的常规推理引擎（如 TFLite Micro）中，执行 $1 \times 1$ 扩展卷积时必须**同时在 SRAM 中驻留输入 $\mathcal{T}_{\text{in}}$ 与输出 $\mathcal{T}_{\text{mid}}$**：

        $$M_{\text{act, expand}} = (16 \times 80 \times 80) + (96 \times 80 \times 80) = 102{,}400 + 614{,}400 = 716{,}800\text{ B} = \mathbf{700.0\text{ KB}}$$

    - 紧接着执行 $3 \times 3$ Depthwise Conv 时，输入 $\mathcal{T}_{\text{mid}}$ 与输出 $\mathcal{T}_{\text{dw}}$ 同时驻留：

        $$M_{\text{act, dw}} = 614{,}400 + (96 \times 40 \times 40) = 614{,}400 + 153{,}600 = 768{,}000\text{ B} = \mathbf{750.0\text{ KB}}$$

**账本结论**：这一层的权重还不到 $4.6\text{ KB}$，峰值激活却高达 **$750\text{ KB}$**（权重的 $163$ 倍），直接超出 $256\text{ KB}$ SRAM 预算近 $3$ 倍！因此端侧压缩必须兵分两路：对深层参数密集层用**量化 + 剪枝**压权重与 MACs；对浅层分辨率密集层则必须降低扩展比（MCUNet TinyNAS [6]）或改用分块（Patch-based）流水执行释放整幅中间特征图（MCUNetV2 将峰值激活压低 $4\text{--}8\times$ [7]）。

---

## 2 低比特量化：整数映射、舍入噪声与离群值治理

### 2.1 仿射量化与对称量化公式

整数推理的核心是将连续浮点数 $x \in [x_{\min}, x_{\max}]$ 线性映射到 $b$-bit 定点整数集合 $[q_{\min}, q_{\max}]$（有符号 INT8 为 $[-128, 127]$，无符号 UINT8 为 $[0, 255]$）。按 Jacob et al.（CVPR 2018 [2]）的工业标准定义：

- **仿射（非对称）量化（Affine / Asymmetric Quantization）**：引入实数缩放因子（Scale）$s \in \mathbb{R}_+$ 与整数零点（Zero-point）$z \in \mathbb{Z}$：

    $$s = \frac{x_{\max} - x_{\min}}{q_{\max} - q_{\min}}, \qquad z = \mathrm{clip}\!\left(\left\lfloor q_{\min} - \frac{x_{\min}}{s} \right\rceil,\; q_{\min},\; q_{\max}\right)$$

    正向量化与反量化重构分别为：

    $$q = \mathrm{clip}\!\left(\left\lfloor \frac{x}{s} \right\rceil + z,\; q_{\min},\; q_{\max}\right), \qquad \hat{x} = s \cdot (q - z)$$

    将 $z$ 强制取整是为了让实数 $x = 0$ 精确对应整数 $q = z$，从而保证卷积边界补零（Zero-padding）和 ReLU 截断零值不引入任何基线偏移误差。

- **对称量化（Symmetric Quantization）**：强制令零点 $z = 0$，裁剪阈值取 $\alpha = \max(|x_{\min}|, |x_{\max}|)$，映射到有符号区间 $[-2^{b-1}+1, 2^{b-1}-1]$（INT8 取 $[-127, 127]$，$s = \alpha / 127$）。
    **为什么权重量化普遍强制对称？** 考察两个仿射量化变量的内积 $\sum_{k=1}^K \hat{w}_k \hat{x}_k = s_w s_x \sum_{k=1}^K (q_{w,k} - z_w)(q_{x,k} - z_x)$，展开后会出现四项：

    $$\sum_{k=1}^K q_{w,k} q_{x,k} - z_x \sum_{k=1}^K q_{w,k} - z_w \sum_{k=1}^K q_{x,k} + K z_w z_x$$

    其中第二项只依赖静态权重，编译期可离线预计算；但**第三项 $-z_w \sum_k q_{x,k}$ 依赖动态输入激活的实时求和**，每次推理都要多算一遍归约加法。令权重满足对称量化（$z_w = 0$），该动态交叉项直接归零，只剩纯 INT8 乘累加指令（如 ARM `SMLAD` / `__SMLAD` 或 GPU `DP4A`）。

### 2.2 量化噪声方差 $s^2/12$ 与离群值崩塌机理

当实数 $x$ 落在非饱和区间 $[x_{\min}, x_{\max}]$ 内且分布变化平缓于步长 $s$ 时，四舍五入误差 $e = \hat{x} - x$ 服从区间 $[-s/2, s/2]$ 上的均匀分布 $\mathcal{U}(-s/2, s/2)$。其均方量化误差（量化噪声方差）为：

$$\sigma_q^2 = \mathbb{E}[e^2] = \int_{-s/2}^{s/2} e^2 \cdot \frac{1}{s}\,de = \left[\frac{e^3}{3s}\right]_{-s/2}^{s/2} = \frac{s^2}{12}$$

代入 $s = \frac{2\alpha}{2^b - 1} \approx \frac{\alpha}{2^{b-1}}$，这个公式直接解释了低比特量化的两条硬规律：

1. **位宽每降 1 bit，噪声功率暴增 4 倍**：从 INT8（$b=8$）压到 INT4（$b=4$），步长 $s$ 扩大约 $16$ 倍，量化噪声方差 $\sigma_q^2$ 激增 $16^2 = 256$ 倍（信噪比下降约 $24.1\text{ dB}$）。这正是朴素训练后量化（PTQ）在 INT8 通常损失 $<0.5\text{ pp}$，一降到 INT4 就出现“精度悬崖”的直接原因。
2. **单个离群值（Outlier）就能毁掉整个张量的分辨率**：假设某层正常激活值分布在 $[-2.0, 2.0]$，INT8 对称步长原本为 $s_1 = 2.0 / 127 = 0.01575$，$\sigma_{q,1}^2 \approx 2.07 \times 10^{-5}$；一旦某一个通道冒出幅值为 $40.0$ 的激活离群值（这在参数量 $>6.7\text{ B}$ 的大语言模型 Transformer 层中普遍存在 [5]），整张量（Per-tensor）缩放因子被迫拉大 $20$ 倍至 $s_2 = 40.0 / 127 = 0.3150$，导致占 $99.9\%$ 的正常激活值全部挤在 $\{-6, \dots, +6\}$ 共 $13$ 个整数格子里（等效退化为 $<4\text{-bit}$！），量化噪声方差飙升 $400$ 倍至 $\sigma_{q,2}^2 \approx 8.27 \times 10^{-3}$。

### 2.3 主流量化路线对比（CNN 与端侧 LLM）

围绕“如何压低有效量化方差 $\sigma_q^2$ 并补偿任务损失”，工程界演化出四类核心路线：

| 方法 | 位宽目标 | 核心机制与补偿方程 | 校准/训练代价 | 一手实测基准锚点 |
| :--- | :--- | :--- | :--- | :--- |
| **Per-Channel PTQ / DFQ** [10] | W8A8 | 按卷积输出通道独立计算 $s_{w,c}$，消除 Depthwise 层跨通道方差差异 | 无需重训，百张校准图分钟级完成 | Nagel et al. (ICCV 2019)：MobileNetV2 无数据 W8A8 恢复至 $71.2\%$ Top-1（FP32 $71.8\%$） |
| **QAT（量化感知训练）** [2] | W8A8 / W4A8 | 前向插入伪量化算子 $\hat{x}$，反向用直通估计器（STE）$\frac{\partial \hat{x}}{\partial x} = \mathbb{I}_{[x_{\min}, x_{\max}]}$ 传梯度 | 需完整训练集微调数个至数十个 epoch | Jacob et al. (CVPR 2018)：MobileNetV1 INT8 ImageNet 延迟在骁龙 DSP/CPU 上加速 $2\text{--}3\times$，掉点 $<1\text{ pp}$ |
| **SmoothQuant** [5] | W8A8（LLM） | 插入等价对角变换 $Y = (X \mathrm{diag}(s)^{-1})(\mathrm{diag}(s) W)$，$s_j = \max(\lvert X_j\rvert)^\alpha / \max(\lvert W_j\rvert)^{1-\alpha}$，把激活离群值均摊给权重 | 几百条校准文本，离线融合进前层 LayerNorm | Xiao et al. (ICML 2023)：OPT-175B / LLaMA W8A8 保持 FP16 精度，硬件 INT8 GEMM 最高提速 $1.56\times$ |
| **GPTQ** [3] | W4A16 / W3A16 | 利用二阶海森矩阵逆 $H_F^{-1} = (2 X_F X_F^\top + \lambda I)^{-1}$，量化第 $q$ 列权重后按 $\delta_F = -\frac{w_q - \mathrm{quant}(w_q)}{[H_F^{-1}]_{qq}} (H_F^{-1})_{:,q}$ 更新未量化列 | 单卡数十分钟至数小时（$128$ 条 C4 样本） | Frantar et al. (ICLR 2023)：OPT/BLOOM 175B 压至 3–4 bit 困惑度增幅 $<0.3$，端侧解码内存带宽省 $3.5\times$ |
| **AWQ** [4] | W4A16 | 不依赖反向传播，统计激活幅值找出 $1\%$ 显著输入通道，乘以放大因子 $s > 1$ 压低其相对量化误差 | 分钟级校准，无过拟合校准集风险 | Lin et al. (MLSys 2024)：Jetson Orin Nano 8GB 上单流解码 LLaMA2-7B 达数十 tokens/s（TinyChat INT4 核） |

> **为什么端侧单用户跑 LLM 首选 W4A16，而跑视觉 CNN 首选 W8A8？**
> 视觉 CNN 卷积层算术强度高（Compute-bound），只有激活和权重同时做成 INT8（W8A8），才能调用硬件 INT8 乘累加单元提速；而端侧 LLM 自回归解码阶段 Batch=1，每生成一个 Token 都要从 LPDDR 内存完整搬一遍数 GB 权重矩阵，算术强度仅 $\approx 1\text{ OP/Byte}$（极端 Memory-bound），瓶颈在内存带宽而非浮点算力。W4A16 把权重搬运字节数砍到 FP16 的 $1/4$，寄存器内即时反量化为 FP16 乘激活，延迟直接随访存量近似等比下降。

---

## 3 结构化剪枝：从参数稀疏到真实硬件加速

### 3.1 为什么非结构化稀疏在通用边缘芯片上“省体积不省时间”？

Deep Compression（Han et al., ICLR 2016 [1]）通过“幅值剪枝 $\to$ 聚类权重量化 $\to$ 霍夫曼编码”三级流水线，把 AlexNet 参数量压缩 $35\times$（剪枝贡献 $9\times$）、VGG-16 压缩 $49\times$（剪枝贡献 $13\times$）且 ImageNet 零掉点。但这种**单权重非结构化剪枝（Unstructured Pruning）**剪出的是随机零元素矩阵：
- 若存为稠密矩阵，零元素照常参与乘加，时间一秒不省；
- 若存为 CSR（Compressed Sparse Row）稀疏索引格式，每存一个非零低比特权重还要附带列索引开销，且随机间接寻址彻底打断了 ARM NEON SIMD 向量化与缓存预取。在稀疏率低于 $85\%$ 时，通用嵌入式 CPU 跑稀疏核甚至比跑原版稠密 GEMM **更慢**。

真正能在通用边缘芯片与 NPU 上兑现挂钟加速的，只有两类硬件对齐稀疏：
1. **NVIDIA Ampere+ 2:4 半结构化稀疏**（Mishra et al., 2021 [9]）：沿输入通道维每连续 $4$ 个权重强制保留幅值最大的 $2$ 个非零值，仅用 $2\text{-bit}$ 元数据索引即可在硬件多路复用器中跳过零值，在 Jetson Orin（Ampere Tensor Core）上稳定兑现约 $1.5\text{--}1.8\times$ 矩阵乘加速。
2. **通道/滤波器级结构化剪枝（Channel / Filter Pruning）**（Li et al., ICLR 2017 [8]; Liu et al., ICCV 2017 Network Slimming [11]）：直接整条删掉卷积滤波器或 Transformer 注意力头（Michel et al., NeurIPS 2019 [12]），导出的仍然是标准稠密小张量，**任何推理引擎无需任何专用稀疏算子即可直接提速**。

### 3.2 最小算例：通道剪枝如何产生“平方级”跨层 MAC 削减

结构化通道剪枝常按 BatchNorm 层的通道缩放系数 $|\gamma_c|$ 或滤波器 $L_1$ 范数 $\|\mathbf{W}_{c,:,:,:}\|_1$ 排序。关键机制在于：**剪掉第 $l$ 层的输出通道，会联动砍掉第 $l+1$ 层对应的输入通道**。

考察输入特征图尺寸为 $H \times W = 56 \times 56$ 的连续两层 $3 \times 3$ 标准卷积（padding=1, stride=1，忽略偏置加法）：
- **第 1 层 $L_1$**：输入 $[1, 64, 56, 56]$，卷积核 $W_1 \in \mathbb{R}^{128 \times 64 \times 3 \times 3}$，输出 $[1, 128, 56, 56]$。

    $$\mathrm{MAC}_{L_1} = 56 \times 56 \times 64 \times 128 \times 3 \times 3 = 231{,}211{,}008 \approx 231.21\text{ M}$$

- **第 2 层 $L_2$**：输入 $[1, 128, 56, 56]$，卷积核 $W_2 \in \mathbb{R}^{128 \times 128 \times 3 \times 3}$，输出 $[1, 128, 56, 56]$。

    $$\mathrm{MAC}_{L_2} = 56 \times 56 \times 128 \times 128 \times 3 \times 3 = 462{,}422{,}016 \approx 462.42\text{ M}$$

    剪枝前两层总计算量为 $231.21 + 462.42 = \mathbf{693.63\text{ M MACs}}$，中间激活特征图占 $128 \times 56 \times 56 = 401{,}408$ 个元素。

现在用 $L_1$-norm 准则对两层的输出通道各剪去 **$50\%$**：
1. **$L_1$ 输出通道从 $128 \to 64$**：$W_1$ 变为 $[64, 64, 3, 3]$，$\mathrm{MAC}'_{L_1} = 115.61\text{ M}$（降至 $50\%$），层间激活张量直接减半为 $200{,}704$ 个元素。
2. **$L_2$ 输入通道被迫同步从 $128 \to 64$，且自身输出通道也从 $128 \to 64$**：$W_2$ 从 $[128, 128, 3, 3]$ 双向收缩为 $[64, 64, 3, 3]$！

    $$\mathrm{MAC}'_{L_2} = 56 \times 56 \times 64 \times 64 \times 3 \times 3 = 115{,}605{,}504 \approx \mathbf{115.61\text{ M}}$$

    注意 $L_2$ 单层计算量并不是减半，而是降至原来的 $0.5 \times 0.5 = \mathbf{25\%}$！两层合计降至 $231.21\text{ M MACs}$（整体削减 $66.7\%$）。

> **工程约束提示**：在目标平台上裁剪通道数时，保留通道数必须对齐硬件 SIMD 向量宽度（如 ARM Cortex-M CMSIS-NN 的 INT8 `s8` 内核每次处理 4 个通道，Jetson TensorRT INT8 Tensor Core 要求通道对齐 16 或 32 的整数倍）。把 $64$ 通道剪成 $51$ 通道，硬件仍会补齐到 $64$ 通道做块矩阵乘，实测耗时几乎不会下降。

---

## 4 推理引擎层融合与端侧部署管线

压缩后的模型只有经过目标端推理编译器（TensorRT、TFLite / TFLite Micro、ONNX Runtime、NCNN/MNN、TinyEngine、llama.cpp）完成图级优化，才能转化为低延迟机器码。核心编译步骤包含两项硬变换：

1. **Conv + BatchNorm + ReLU 算子折叠（Operator Folding）**：
    训练期卷积输出 $y = w * x + b$ 后接 BN 层 $\mathrm{BN}(y) = \gamma \frac{y - \mu}{\sqrt{\sigma^2 + \epsilon}} + \beta$。推理期 $\mu, \sigma^2, \gamma, \beta$ 全部固定，引擎将 BN 线性吸收进卷积权重 $\tilde{w}$ 与偏置 $\tilde{b}$：

    $$\tilde{w}_c = w_c \cdot \frac{\gamma_c}{\sqrt{\sigma_c^2 + \epsilon}}, \qquad \tilde{b}_c = (b_c - \mu_c) \cdot \frac{\gamma_c}{\sqrt{\sigma_c^2 + \epsilon}} + \beta_c$$

    紧接着在寄存器内原地执行 $\max(0, \cdot)$（或 INT8 饱和截断 `clip`）再写回 SRAM。这一步不仅省掉了 BN 层的浮点除法，更重要的是**消灭了一次完整的特征图读出与写回访存**。
2. **静态内存规划（Tensor Lifetime Planning）**：
    在无 `malloc` 堆分配的 MCU 引擎（TFLite Micro `TensorArena` 或 MCUNet `TinyEngine` [6]）中，编译器在离线阶段分析整张有向无环图所有中间激活张量的存活区间 $[t_{\text{birth}}, t_{\text{death}}]$，把生命周期互不重叠的张量映射到同一段连续静态字节数组的不同偏移地址上，实现极致内存复用。

---

## 5 失效边界与工程代价

1. **Depthwise 卷积的 Per-Tensor INT8 崩溃边界**：MobileNetV2/V3 的 $3 \times 3$ Depthwise 层每个输出通道仅有 $9$ 个权重参数，缺乏大样本平均效应，不同通道间的权重动态范围常相差 $10\text{--}50$ 倍（部分退化通道几乎全零，另一部分幅值极大）。一旦推理后端（如部分老旧嵌入式 NPU）只支持 Per-tensor 权重量化而不支持 Per-channel 量化，小幅值通道会被一次性全部量化为 $0$，ImageNet Top-1 准确率可从 $72\%$ 直接崩塌至 $<5\%$。遇此硬件限制必须先做跨层权重均衡（Cross-Layer Equalization, DFQ [10]）再导出。
2. **残差连接（Add）与拼接（Concat）的尺度重对齐开销**：在 ResNet 或 MobileViT 的残差相加 $y = \hat{x}_1 + \hat{x}_2$ 处，两条分支的缩放因子 $s_1 \neq s_2$，整数 $q_1$ 与 $q_2$ 不能直接相加，必须执行定点重缩放（Rescaling）把 $q_1$ 乘以定点移位近似比值 $s_1 / s_{\text{out}}$ 后再累加；多分支碎片化结构中这类重量化（Requantization）算子可占到总耗时的 $15\%\text{--}30\%$。
3. **剪枝+量化级联的误差放大与域偏移脆弱性**：过度剪枝后的紧凑网络冗余度极低，原本分散在多通道上的特征被迫由少数幸存通道承载，导致这些幸存通道的激活幅值变大、对量化舍入噪声 $\sigma_q^2$ 更加敏感；此外在源域数据上按激活重要性剪掉的“静默通道”，在物联网现场遭遇光照/传感器温漂域偏移时可能恰恰是抗噪特征通道。工业交付必须按“结构化剪枝（对齐硬件通道倍数）$\to$ 目标域微调 / 蒸馏 $\to$ QAT 联合校准 $\to$ 目标板端到端延迟与长尾集回归”闭环验收。

---

## 参考文献

[1] S. Han, H. Mao, and W. J. Dally, "Deep Compression: Compressing Deep Neural Networks with Pruning, Trained Quantization and Huffman Coding," in *Proc. ICLR*, 2016. arXiv:1510.00149.

[2] B. Jacob, S. Kligys, B. Chen, M. Zhu, M. Tang, A. Howard, H. Adam, and D. Kalenichenko, "Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference," in *Proc. IEEE/CVF CVPR*, 2018, pp. 2704–2713. DOI: 10.1109/CVPR.2018.00286.

[3] E. Frantar, S. Ashkboos, T. Hoefler, and D. Alistarh, "GPTQ: Accurate Post-Training Quantization for Generative Pre-trained Transformers," in *Proc. ICLR*, 2023. arXiv:2210.17323.

[4] J. Lin, J. Tang, H. Tang, S. Yang, W.-M. Chen, W.-C. Wang, G. Xiao, X. Dang, C. Gan, and S. Han, "AWQ: Activation-aware Weight Quantization for On-Device LLM Compression and Acceleration," in *Proc. MLSys*, 2024. arXiv:2306.00978.

[5] G. Xiao, J. Lin, M. Seznec, H. Wu, J. Demouth, and S. Han, "SmoothQuant: Accurate and Efficient Post-Training Quantization for Large Language Models," in *Proc. ICML*, 2023, pp. 38087–38099. arXiv:2211.10438.

[6] J. Lin, W.-M. Chen, Y. Lin, J. Cohn, C. Gan, and S. Han, "MCUNet: Tiny Deep Learning on IoT Devices," in *Proc. NeurIPS*, vol. 33, 2020, pp. 11711–11722. arXiv:2007.10319.

[7] J. Lin, W.-M. Chen, H. Cai, C. Gan, and S. Han, "MCUNetV2: Memory-Efficient Patch-based Inference for Tiny Deep Learning," in *Proc. NeurIPS*, vol. 34, 2021, pp. 2346–2358. arXiv:2110.15352.

[8] H. Li, A. Kadav, I. Durdanovic, H. Samet, and H. P. Graf, "Pruning Filters for Efficient ConvNets," in *Proc. ICLR*, 2017. arXiv:1608.08710.

[9] A. Mishra, J. A. Latorre, J. Pool, D. Stosic, D. Stosic, G. Venkatesh, C. Yu, and P. Micikevicius, "Accelerating Sparse Deep Neural Networks," NVIDIA Technical Report, 2021. arXiv:2104.08378.

[10] M. Nagel, M. van Baalen, T. Blankevoort, and M. Welling, "Data-Free Quantization Through Weight Equalization and Bias Correction," in *Proc. IEEE/CVF ICCV*, 2019, pp. 1325–1334. DOI: 10.1109/ICCV.2019.00141.

[11] Z. Liu, J. Li, Z. Shen, G. Huang, S. Yan, and C. Zhang, "Learning Efficient Convolutional Networks through Network Slimming," in *Proc. IEEE ICCV*, 2017, pp. 2736–2744. DOI: 10.1109/ICCV.2017.298.

[12] P. Michel, O. Levy, and G. Neubig, "Are Sixteen Heads Really Better than One?" in *Proc. NeurIPS*, vol. 32, 2019, pp. 14014–14024. arXiv:1905.10650.
