---
schema_version: '1.0'
id: cascaded-pruning-on-device-llm-iiot
title: 工业 IoT 端侧 LLM 推理的级联多粒度剪枝
layer: 5
content_type: paper_reading
difficulty: frontier
reading_time: 22
prerequisites:
  - model-compression-edge
  - transformer-edge-deployment
  - edge-large-ai-models-iot-applications
tags:
  - Industrial IoT
  - LLM Compression
  - Pruning
  - On-Device Inference
  - Edge AI
target_paper:
  title: "Cascaded Multi-Granularity Pruning for On-Device LLM Inference in Industrial IoT"
  authors:
    - Jinghan Wang
    - Yanjun Chen
    - Wei Zhang
    - Xiaotong Huang
    - Tianchen Liu
    - Gaoliang Peng
  year: 2026
  doi: 10.48550/arXiv.2606.26861
  url: https://arxiv.org/abs/2606.26861v1
---
# 工业 IoT 端侧 LLM 推理的级联多粒度剪枝

## 1. 真实痛点：工业端侧高压缩比下“一刀切”结构化剪枝为何雪崩？

在工业物联网（IIoT）现场——如产线旋转机械轴承故障诊断、PLC 异常日志解析与毫秒级遥测流语义监控——数据通常处于物理隔离内网（Air-gapped），无法上云调用大模型；而产线边缘工控机或嵌入式模块显存/内存紧缺、毫秒级响应窗口严苛，光靠 INT4 权重量化（仅压缩约 $4\times$ 体积，未减少层数和矩阵维度）仍不足以同时满足延迟与峰值内存上限。

结构化剪枝（Structured Pruning，如 LLM-Pruner[2]、ShortGPT[3]、SliceGPT[4]）能够直接裁撤整层、整个注意力头或前馈网络（FFN）通道，无需专用稀疏硬件即可在通用边缘 CPU/GPU 上兑现真实加速。然而当工业边缘要求高压缩比（例如删减 $>40\%$ 参数甚至追求 $5\text{–}10\times$ 压缩）时，传统单阶段（One-shot）结构化剪枝会遭遇两类崩溃[1]：

1. **一阶重要性准则在大幅删减后失真**：单次评估算出所有层/头的重要性分数并一次性剪除，忽略了粗粒度结构（整层）被移除后，剩余细粒度组件（注意力头、FFN 通道）激活分布发生的剧烈偏移；
2. **跨架构可剪枝性不可预测**：同样的剪枝算法在标准多头注意力（MHA + GELU）模型上表现尚可，搬到现代分组查询注意力与门控激活（GQA + SwiGLU）架构上却在中等剪枝率下直接失去诊断准确率。

Jinghan Wang 等人（2026）[1] 针对工业端侧 LLM 推理提出了**由粗到细的级联多粒度剪枝（Cascaded Multi-Granularity Pruning）**框架，并从信息论角度给出了判断架构可剪枝性的**结构独立性假设（Structural Independence Assumption, SIA）**。

---

## 2. 核心机制：粗到细三级级联 + 阶段间低秩恢复 + SIA 判据

### 2.1 三级结构化粒度与参数/计算量分解

设一个 $L$ 层 Transformer 语言模型，隐层维度为 $d$，包含 $H$ 个查询头、$H_{\text{kv}}$ 个键值头（头维 $d_h = d/H$），FFN 中间维度为 $d_{\text{ff}}$。单层的参数量与单 token 解码乘加开销正比于：

$$P_{\text{layer}} = \underbrace{2 d (H d_h + H_{\text{kv}} d_h)}_{\text{MHA/GQA: } W_Q, W_O, W_K, W_V} + \underbrace{\gamma \cdot d \cdot d_{\text{ff}}}_{\text{FFN（标准双线性 }\gamma=2\text{，SwiGLU }\gamma=3\text{）}}$$

三种结构化剪枝粒度的物理效应截然不同：

| 剪枝粒度 | 裁剪操作（输入 → 输出变换） | 硬件收益特征 | 单独高比例裁剪的失效点 |
| --- | --- | --- | --- |
| **Stage 1：层剪枝（Layer）** | 将冗余残差层 $x_{l+1} = x_l + f_l(x_l)$ 整层旁路，$L \to L'$ | 串行深度直接缩短，延迟与 KV Cache 同比线性下降 | 深层语义组合断裂，超过 $25\text{–}30\%$ 易崩溃 |
| **Stage 2：注意力头剪枝（Head）** | 移除冗余头的列块 $W_Q^{(h)}, W_O^{(h)}$，$H \to H'$ | 同时削减 QKV 投影算力与运行时 KV Cache 体积 | 在 GQA 中多查询头共享同一组 KV，单剪破坏耦合 |
| **Stage 3：FFN 通道剪枝（Channel）** | 移除中间维神经元 $W_{\text{up}}[:, c], W_{\text{down}}[c, :]$，$d_{\text{ff}} \to d_{\text{ff}}'$ | FFN 占 LLM 参数 $60\%+$，可细粒度平滑削减参数体积 | 不减少层数与 KV Cache，单靠它难以大幅压低首字延迟 |

### 2.2 粗到细级联与阶段间轻量低秩恢复（Cascaded Low-Rank Recovery）

论文不一次性在全模型上混合打分，而是严格遵循 **层（Layer）$\longrightarrow$ 注意力头（Head）$\longrightarrow$ FFN 通道（Channel）** 的级联顺序[1]：

```
原始模型 M_0
  ├─[1] 层冗余评估(余弦相似度/块输出扰动) → 剪除高冗余层 (L → L')
  ├─[恢复 1] 工业校准集上轻量低秩恢复 (LoRA ΔW = B·A, r ≪ d) → 重对齐激活分布
  ├─[2] 基于新激活重新估计 Taylor/梯度重要性 → 剪除冗余注意力头 (H → H')
  ├─[恢复 2] 阶段间轻量低秩恢复 → 修复子空间投影偏移
  ├─[3] 重新估计 FFN 中间通道显著性 → 剪除低贡献通道 (d_ff → d'_ff)
  └─[恢复 3] 最终轻量低秩微调并合并 ΔW 回主权重 → 零额外推理开销模型 M_final
```

**为什么中间必须插入低秩恢复再重算重要性？**
设第 $l$ 层被整层移除后，第 $l+1$ 层接收到的输入从 $x_l + f_l(x_l)$ 突变为 $x_l$，输入偏移 $\delta x = -f_l(x_l)$ 会沿后续网络逐层放大。若直接沿用未剪层前统计的注意力头 Taylor 一阶重要性 $I(h) = \left|\frac{\partial \mathcal{L}}{\partial W^{(h)}} \odot W^{(h)}\right|$，打分依据的梯度是在已失效的工作点上求出的。阶段间挂接低秩项 $W \leftarrow W + BA$（秩 $r \in \{8, 16\}$）在少量工业校准样本上快速迭代，能先把残差流拉回正常流形，并直接把 $BA$ 合并回稠密矩阵 $W' = W + BA$，推理时**零分支、零额外延迟**。

### 2.3 结构独立性假设（Structural Independence Assumption, SIA）

为什么有些模型怎么剪都不掉点，有些模型一剪就崩？作者用信息论互信息刻画子结构之间的冗余耦合，提出可检验的 **SIA 判据**[1]：只有当各候选子组件（不同注意力头或不同 FFN 通道）对层输出的条件贡献近似加性解耦（交叉冗余/协同项占比低）时，逐组件独立重要性排序才是可靠的。

- **MHA + GELU 架构满足 SIA**：每个查询头拥有独立的 $K^{(h)}, V^{(h)}$，且单路 $\mathrm{GELU}(W_1 x)$ 各通道独立激活、线性相加，组件间耦合弱，级联剪枝在极端情况下可推至 **$13.8\times$** 压缩比仍保住工业分类与诊断能力[1]；
- **GQA + SwiGLU 架构违背 SIA**：
  1. 在 GQA 中，$G = H / H_{\text{kv}}$ 个查询头共用同一份键值投影 $K^{(g)}, V^{(g)}$，任意单头剪裁或整组 KV 剪裁都会产生跨头联合扰动；
  2. 在 SwiGLU 中，第 $c$ 通道输出为双路门控乘积 $\big(\mathrm{Swish}(W_{\text{gate}, c} x) \odot (W_{\text{up}, c} x)\big) w_{\text{down}, c}$，门控支路与特征支路存在强非线性乘性耦合，一阶独立泰勒展开高估或漏判协同通道，强行套用高比例独立剪枝会触发精度断崖下跌。

---

## 3. 多粒度压缩的内存与延迟手算算例

以一台工业边缘网关部署 $1.5\text{B}$ 参数级诊断模型（设 $L=24, d=2048, H=16, d_h=128, d_{\text{ff}}=5504$，FP16 原始参数约 $3.0\text{ GB}$，上下文窗口 $N=2048$）为例，算清三级级联裁剪（层保留 $18/24$、每层头保留 $12/16$、FFN 保留 $3072/5504$）的端到端资源账：

1. **单层参数变化**：
   - 原单层参数：$4 \times 2048^2 + 2 \times 2048 \times 5504 \approx 16.78\text{M} + 22.54\text{M} = 39.32\text{M}$（24 层主干共 $943.7\text{M}$）；
   - 级联剪枝后单层参数：注意力投影缩为 $12/16$（$12.58\text{M}$），FFN 缩为 $2 \times 2048 \times 3072 = 12.58\text{M}$，单层合计 $25.16\text{M}$；
   - 18 层主干总参数：$18 \times 25.16\text{M} = 452.9\text{M}$（主干参数与乘加计算量直接削减 **$52.0\%$**）。
2. **运行时 KV Cache 同步削减（纯权重量化做不到的收益）**：
   - 原始 FP16 KV Cache：$2 \times L \times H \times d_h \times N \times 2\text{ B} = 2 \times 24 \times 16 \times 128 \times 2048 \times 2\text{ B} \approx 384\text{ MB}$；
   - 剪层（$24 \to 18$）且剪头（$16 \to 12$）后：$384\text{ MB} \times \frac{18}{24} \times \frac{12}{16} = 216\text{ MB}$（峰值激活与 KV 占用减少 **$43.75\%$**）；若再叠加 INT4 权重量化，整机运行时内存可稳稳压入 $<1\text{ GB}$ 的工业网关容器配额内。

---

## 4. 原论文实验设置、实测指标与工程边界

### 4.1 工业负载实验证据（Wang et al., 2026）[1]

论文在涵盖 **88M 至 6.25B** 参数规模的多架构模型上，针对旋转机械**轴承故障诊断（Bearing Fault Diagnosis）**与工业遥测任务进行了实机评测（含 NVIDIA DGX Spark 等边缘 AI 计算平台）：

- **延迟与内存削减**：在保持工业故障诊断任务准确率不退化的前提下，级联多粒度剪枝实现端到端推理延迟最高降低 **$67.2\%$**（约 $3.05\times$ 加速），峰值内存占用降低 **$62.5\%$**；
- **对比单阶段基线**：在高压缩区间，单次剪枝（无阶段间低秩恢复与重评估）出现严重精度坍塌，而三级级联 + 低秩恢复在满足 SIA 的 MHA+GELU 模型上最高可支撑 **$13.8\times$** 压缩比。

### 4.2 工业落地的真实失效边界

1. **GQA + SwiGLU 现代基座不可盲剪高倍率**：当前主流开源小模型（如 Llama-3.2-1B/3B、Qwen2.5-1.5B/3B）普遍采用 GQA + SwiGLU，恰属论文指出的 **SIA 违背架构**。在这类基座上做结构化剪枝时，注意力头必须按 GQA 键值组（Group-aligned）成组评估或限制剪头比例（建议总参数剪枝率控制在 $\le 25\text{–}30\%$），主压缩倍率应优先交给 **AWQ/GPTQ INT4 量化** 承担（即“温和级联剪枝 + INT4 量化”组合，而非强推 $10\times$ 纯剪枝）。
2. **矩阵维度对齐（Tile Alignment）陷阱**：若把 $d_{\text{ff}}$ 或头数剪成非 $32/64/128$ 整数倍的畸形尺寸（如 $d_{\text{ff}} = 2917$），GPU Tensor Core 与 ARM NEON 向量核会因内存非对齐和 Tile 填充浪费而丧失加速比——剪枝步长必须取 $64$ 或 $128$ 的整数倍。
3. **长尾罕见故障模式的遗忘风险**：低秩恢复极度依赖工业校准集的工况覆盖度。如果校准集里全是正常振动和常见外圈磨损，缺乏罕见保持架断裂或复合故障样本，被剪掉的“低激活通道”恰好可能是编码罕见故障特征的专有通路，上线前必须在完整故障类别集上核对各类别的最小召回率（Worst-class Recall）而非平均准确率。

## 参考文献

[1] J. Wang, Y. Chen, W. Zhang, X. Huang, T. Liu, and G. Peng, "Cascaded Multi-Granularity Pruning for On-Device LLM Inference in Industrial IoT," *arXiv preprint arXiv:2606.26861*, 2026.

[2] X. Ma, G. Fang, and X. Wang, "LLM-Pruner: On the Structural Pruning of Large Language Models," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 36, pp. 21702–21720, 2023.

[3] X. Men et al., "ShortGPT: Layers in Large Language Models are More Redundant Than You Expect," *arXiv preprint arXiv:2403.03853*, 2024.

[4] S. Ashkboos, M. L. Croci, M. G. do Nascimento, T. Hoefler, and J. Hensman, "SliceGPT: Compress Large Language Models by Deleting Rows and Columns," in *International Conference on Learning Representations (ICLR)*, 2024.

[5] E. J. Hu et al., "LoRA: Low-Rank Adaptation of Large Language Models," in *International Conference on Learning Representations (ICLR)*, 2022.
