---
schema_version: '1.0'
id: llm-quantization-gptq-awq
title: 大模型推理量化：GPTQ 与 AWQ
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 26
prerequisites:
  - model-compression-edge
  - neural-network-quantization-int8
tags:
  - GPTQ
  - AWQ
  - LLM量化
  - PTQ
  - INT4
  - GGUF
  - QLoRA
  - 边缘推理
---
# 大模型推理量化：GPTQ 与 AWQ

## 1. 为什么 4-bit 权重量化是端侧与边缘跑通大模型的硬门槛？

在边缘设备上部署大语言模型（LLM），第一道死线不是浮点算力（TOPS），而是**物理内存容量**与**内存带宽**。

以单请求（Batch Size = 1）推理 7B 与 13B 参数模型为例：首先，模型权重必须完整常驻内存（否则一旦发生闪存/磁盘 Swap，吞吐会暴跌两个数量级至 $<0.2\text{ tokens/s}$）；其次，自回归解码每吐出 1 个 token，都要把全部权重从 DRAM 读进芯片计算核一次。不同位宽下的纯权重体积与带宽上限对比如下：

| 权重精度 | 每参数字节（含分组元数据前 → 后） | 7B 模型权重体积 | 13B 模型权重体积 | Jetson Orin Nano（8GB 内存，$68\text{ GB/s}$ 带宽）可行性与理论解码上限 |
| --- | --- | ---: | ---: | --- |
| **FP16** | $2.00\text{ B}$ | $14.0\text{ GB}$ | $26.0\text{ GB}$ | **不可行**（直接超出 8 GB 物理内存 OOM） |
| **INT8** | $1.00\text{ B}$ | $7.0\text{ GB}$ | $13.0\text{ GB}$ | **极度受限**（OS + CUDA 上下文 + KV Cache 后 7B 也会 OOM） |
| **INT4（g128）** | $0.50\text{ B} \to \mathbf{0.531\text{ B}}$ | **$3.72\text{ GB}$** | $6.91\text{ GB}$ | **7B 主流甜点区**（留出 $>4\text{ GB}$ 给系统与 KV Cache；单步读权重约 $54.7\text{ ms}$，上限 $\approx 18.3\text{ tok/s}$） |
| **INT3（g128）** | $0.375\text{ B} \to \mathbf{0.406\text{ B}}$ | **$2.84\text{ GB}$** | **$5.28\text{ GB}$** | **13B 极限单机可塞入**，但朴素四舍五入（RTN）精度会严重崩塌 |

> **分组量化元数据账本怎么算？** 工程上默认采用 `group_size = 128`（每 128 个连续输入通道共享 1 个 FP16 缩放因子 $\Delta$ 和 1 个 INT4/FP16 零点）。以每组附加 $2\text{ B}$ 缩放 + $2\text{ B}$ 零点计，平均每个参数分摊 $4\text{ B} / 128 = 0.03125\text{ B}$（即 $0.25\text{ bit}$），因此 INT4-g128 真实等效位宽为 **$4.25\text{ bit}$（$0.53125\text{ B}$/参数）**。

由于对数十亿参数模型做全量量化感知训练（QAT）动辄消耗数百 GPU 小时，边缘部署几乎全部依赖**仅用百余条无标签校准样本、在几分钟到十几分钟内完成的训练后量化（Post-Training Quantization, PTQ）**。当位宽压到 4-bit 及 3-bit 时，直接就近取整（Round-to-Nearest, RTN）会让困惑度（Perplexity）暴涨甚至乱码——**GPTQ**[1] 与 **AWQ**[2] 正是解决极低比特 PTQ 精度保持的两条核心技术路线。

---

## 2. GPTQ：基于二阶海森逆信息的逐列重构误差补偿

Elias Frantar 等人在 ICLR 2023 提出的 **GPTQ**[1] 源自经典最优脑量化（Optimal Brain Quantization, OBQ）。它不孤立地对每个权重取整，而是逐层求解使**量化前后层输出激活均方误差最小**的优化问题：

$$\min_{\widehat{W}} \| W X - \widehat{W} X \|_F^2$$

其中 $W \in \mathbb{R}^{d_{\text{out}} \times d_{\text{in}}}$ 为当前线性层的原始 FP16 权重，$X \in \mathbb{R}^{d_{\text{in}} \times N_{\text{cal}}}$ 为少量校准样本（通常 128 段 2048 长度序列）流经该层时的输入激活。目标函数关于任意一行权重的二阶海森矩阵（Hessian）恰好由输入协方差决定，且所有输出行共享同一个海森矩阵：

$$H = 2 X X^\top + \lambda I \in \mathbb{R}^{d_{\text{in}} \times d_{\text{in}}}$$

（其中阻尼项 $\lambda$ 取对角均值的 $1\%$，防止激活低秩导致求逆数值发散）。

### GPTQ 误差补偿公式与分块提速机制

当按固定列顺序把第 $q$ 个输入通道权重 $w_q$ 量化为 $\mathrm{quant}(w_q)$ 时，必然产生量化残差 $w_q - \mathrm{quant}(w_q)$。为了不让这个误差直接破坏输出 $WX$，GPTQ 利用尚未被量化的剩余自由列集合 $F$ 的逆海森矩阵 $H_F^{-1}$，最优地微调剩余所有未量化权重来抵消当前列的误差[1]：

$$\boldsymbol{\delta}_F = -\frac{w_q - \mathrm{quant}(w_q)}{\left[H_F^{-1}\right]_{qq}} \cdot \left(H_F^{-1}\right)_{:, q}$$

原本 OBQ 对每行都要按误差大小动态挑列，复杂度高达 $\mathcal{O}(d_{\text{out}} \cdot d_{\text{in}}^3)$，根本算不动大模型。GPTQ 做了三项关键工程改造将其提速数个数量级（7B 模型单卡约 10 分钟内完成）：

1. **统一列顺序**：证明对大模型而言，所有输出行按同一列顺序（固定顺序或按海森对角线降序 `act-order / desc_act`）量化，精度与贪心挑列几乎一致，$H^{-1}$ 只需对全层算一次；
2. **Cholesky 分解预求逆**：用 Cholesky 分解一次性提取所有步所需的逆海森切片，消除大尺寸矩阵反复求逆带来的浮点累积崩溃；
3. **惰性批更新（Lazy Batch-Updates）**：逐列量化在 GPU 上访存比极差；GPTQ 每 $B=128$ 列组合成一个块，块内只做局部更新，算完一整块后再用一次高吞吐矩阵乘把误差统一补偿到右侧剩余矩阵。

---

## 3. AWQ：激活感知逐通道等价缩放（免重构、防过拟合）

Ji Lin 等人在 MLSys 2024 提出的 **AWQ（Activation-aware Weight Quantization）**[2] 指出了 GPTQ 的两个隐患：① 用二阶重构强行拟合 128 条校准文本，在跨领域/多模态分布偏移时容易**过拟合校准集**；② `act-order` 重排通道会导致推理时随机内存访问，拖慢边缘端矩阵核。

### 3.1 核心实验发现：决定量化死活的只有 0.1%–1% 激活显著通道

LLM 激活张量中普遍存在少数幅度极大的离群特征通道（Outlier Channels）。AWQ 在 OPT-6.7B（INT3-g128，WikiText-2 困惑度越低越好）上做了一组一针见血的对照（Table 1）[2]：

- FP16 原模型 PPL 为 **$10.86$**，直接 RTN 量化暴涨至 **$23.54$**；
- 若按**权重自身绝对值大小**挑选 $1\%$ 权重保留为 FP16，PPL 仍高达 **$22.37$**（与随机挑 $1\%$ 的 $24.23$ 几乎一样无效）；
- 若按**输入激活通道的平均绝对幅度 $s_X$** 挑选最大的 $1\%$ 输入通道保留为 FP16，PPL 瞬间从 $23.54$ 暴跌回 **$11.39$**！

然而在硬件里把 $1\%$ 通道留成 FP16、$99\%$ 存成 INT4（混合精度交错）会严重破坏 SIMD/Tensor Core 内存对齐。AWQ 提出：**无需保留 FP16，只需在量化前把显著通道权重乘以缩放因子 $s > 1$、同时把对应输入激活除以 $s$，就能把全部权重统一量化成规整的 INT4/INT3！**

### 3.2 为什么放大权重能降低误差？公式推导与手算算例

设一组权重 $\mathbf{w}$ 采用 $N$-bit 对称量化，量化步长为 $\Delta = \frac{\max(|\mathbf{w}|)}{2^{N-1}}$，量化算子为 $Q(w) = \Delta \cdot \mathrm{Round}(w / \Delta)$。

- **未缩放前**，单个元素乘积 $w x$ 的量化误差为：

    $$\mathrm{Err}(Q(w)x) = \Delta \cdot \mathrm{RoundErr}\!\left(\frac{w}{\Delta}\right) \cdot x$$

- **引入等价缩放 $w x = (w \cdot s)(x / s)$ 后**，设组最大绝对值变为 $\Delta'$，新误差为：

    $$\mathrm{Err}\!\left(Q(w s)\frac{x}{s}\right) = \Delta' \cdot \mathrm{RoundErr}\!\left(\frac{w s}{\Delta'}\right) \cdot \frac{x}{s}$$

- 由于取整舍入误差 $\mathrm{RoundErr}(\cdot)$ 在 $[0, 0.5]$ 上近似均匀分布（均值 $\approx 0.25$，与缩放无关），且一组 128 个通道里仅放大约 1 个显著通道通常不会改变组最大值（即 $\Delta' \approx \Delta$），新旧误差之比为[2]：

    $$\frac{\text{缩放后误差}}{\text{原始误差}} \approx \frac{\Delta'}{\Delta} \cdot \frac{1}{s} \approx \frac{1}{s} \quad (s > 1)$$

**最小手算算例（看懂为什么 $s$ 也不能无限放大）**：
设某组步长 $\Delta = 0.4$，取整误差取期望 $0.25$，某显著通道输入激活 $x = 2.0$：

1. **不缩放（$s=1$）**：输出误差 $= 0.4 \times 0.25 \times 2.0 = \mathbf{0.20}$；
2. **适度放大（$s=2$，组最大值未变 $\Delta' = 0.4$）**：输出误差 $= 0.4 \times 0.25 \times (2.0 / 2) = \mathbf{0.10}$，显著通道误差直接减半，且同组其余 127 个非显著通道误差完全不受损；
3. **过度放大（如 $s=4$，显著权重被放大得超过了原组最大值，把步长顶到了 $\Delta' = 1.0$）**：不仅该显著通道误差反弹至 $1.0 \times 0.25 \times (2.0 / 4) = \mathbf{0.125}$，更致命的是**同组其余 127 个未缩放通道的量化步长全从 $0.4$ 恶化到了 $1.0$（误差放大 $2.5\times$）**！论文 Table 2 实测 OPT-6.7B 上 $s=2$ 时 PPL 为 $11.92$（仅 $8.2\%$ 的组 $\Delta$ 改变），而 $s=4$ 时 $21.2\%$ 的组 $\Delta$ 被顶大，PPL 反而恶化至 $12.36$[2]。

### 3.3 单超参网格搜索与算子融合

为自动平衡显著与非显著通道，AWQ 统计校准集逐输入通道平均激活幅度 $\mathbf{s}_X \in \mathbb{R}^{d_{\text{in}}}$，将缩放向量参数化为单一指数 $\alpha \in [0, 1]$：

$$\mathbf{s} = \mathbf{s}_X^{\alpha}, \qquad \alpha^* = \arg\min_{\alpha \in [0, 1]} \left\| Q\big(W \cdot \mathrm{diag}(\mathbf{s})\big)\big(\mathrm{diag}(\mathbf{s})^{-1} X\big) - W X \right\|_F^2$$

无需反向传播，仅在 $[0, 1]$ 区间做 **20 个网格点**的前向搜索（加权重截断 Weight Clipping）即可定出每层最优 $\mathbf{s}$；推理时逆缩放 $\mathrm{diag}(\mathbf{s})^{-1}$ 直接离线融合进前一层 RMSNorm/LayerNorm 或激活算子的权重里，**推理阶段零额外乘法开销**。

---

## 4. 横向对比与边缘端全套显存账本

### 4.1 GPTQ vs AWQ vs SmoothQuant vs GGUF 核心对照

| 方案 | 量化形态 | 核心机制 | 实测代表指标（原论文核对） | 边缘部署生态与硬件匹配 |
| --- | --- | --- | --- | --- |
| **GPTQ**[1] | W4A16 / W3A16（仅权重） | 逆海森矩阵逐列误差补偿 | Llama-2-7B INT3-g128 WikiText-2 PPL = **$6.43$**（重排 `GPTQ-R` 为 $6.42$）[2] | 校准分布不一致时 PPL 多退化 $+2.3\text{–}4.9$；适合目标域文本明确且有专用 CUDA 核场景 |
| **AWQ**[2] | W4A16 / W3A16（仅权重） | 激活幅度 $s_X^\alpha$ 等价通道缩放 | Llama-2-7B INT3-g128 PPL = **$6.24$**；OpenFlamingo-9B INT4 CIDEr 仅降 $1.17$（GPTQ 降 $6.72$） | 泛化稳健（分布偏移仅 $+0.5\text{–}0.6$）；配套 **TinyChat** 在 **Jetson Orin** 上较 FP16 实测提速最高 **$3.5\times$** |
| **SmoothQuant**[3] | **W8A8**（权重+激活同量化） | 用 $s_j = \max(\lvert X_j\rvert)^\alpha / \max(\lvert W_j\rvert)^{1-\alpha}$ 将激活尖峰迁移给权重 | 调用硬件原生 INT8 GEMM 指令，加速大 Batch 或长 Prompt Prefill | 适合边缘 NPU（如昇腾、RK3588、Hexagon）只支持整数乘加（W8A8）而无 W4A16 反量化核的场景 |
| **GGUF (`q4_k_m`)**[4] | 4–6 bit 超级块混合量化 | K-quants 分层超级块，敏感投影层（`attn_v`/`ffn_down`）自动保留 5/6-bit | 体积较纯 INT4 略增约 $10\%$，PPL 极接近 FP16 | `llama.cpp` 原生格式，ARM Cortex-A NEON、Apple Metal 与嵌入式 Linux CPU/GPU 通用首选 |

### 4.2 8 GB 边缘设备运行 Llama-2/3-7B 的精确内存预算表

许多开发者看到“7B INT4 权重只有 3.7 GB”就以为能在 8 GB 开发板上跑 8K 长上下文，结果现场频繁崩溃。必须在上线前把四项内存全部加总（以 Llama-2-7B：$L=32$ 层，$H_{\text{kv}}=32$ 头，$d_h=128$，上下文长度 $N=2048$，Batch=1 为例）：

1. **量化权重 + 分组缩放零点**：$7 \times 10^9 \times 0.53125\text{ B} \approx \mathbf{3.72\text{ GB}}$；
2. **FP16 KV Cache 占用**（注意：仅权重量化不会缩小 KV Cache！）：

    $$M_{\text{KV}} = 2 \times L \times H_{\text{kv}} \times d_h \times N \times 2\text{ B} = 2 \times 32 \times 32 \times 128 \times 2048 \times 2\text{ B} = \mathbf{1.07\text{ GB}}$$

    （注：若换用采用 GQA 的 Llama-3-8B，$H_{\text{kv}}=8$，同长度 KV Cache 降为 $0.27\text{ GB}$；若上下文拉到 $N=8192$，Llama-2-7B 的 KV Cache 会膨胀到 $4.29\text{ GB}$ 直接爆仓！）
3. **运行时计算缓冲区（Scratchpad / 激活工作区）与 CUDA/驱动上下文**：约 **$0.8\text{–}1.2\text{ GB}$**；
4. **Linux OS 与采集/通信守护进程常驻内存**：约 **$1.0\text{–}1.5\text{ GB}$**。

**合计**：$3.72 + 1.07 + 1.0 + 1.2 = \mathbf{6.99\text{ GB}}$——在 8 GB 统一内存边缘板上刚好贴近水位线！若要进一步扩长上下文或给视觉编码器腾空间，必须同时开启 **INT8 / 2-bit 非对称 KV Cache 量化（如 KIVI[5]）**。

---

## 5. 工程失效边界与选型红线

1. **W4A16 在线反量化核缺失导致“省了内存反而变慢”**：通用硬件没有直接的 `INT4 × FP16` 硬件乘法器，必须把打包在 32-bit 整数里的 8 个 INT4 权重加载进寄存器后，用位运算在线解包反量化为 FP16 再乘激活（不写回 DRAM，如 TinyChat 在 ARM NEON 上用 3 条 SIMD 向量指令解开 32 个交错 4-bit 权重[2]）。如果直接套用未做反量化融合（Dequant-GEMV Fusion）的朴素框架，反量化写回内存会使推理比 FP16 还慢。
2. **专用嵌入式 NPU 的硬件指令集错配**：多数面向摄像头的低功耗边缘 NPU（如瑞芯微 RKNPU、地平线 BPU、高通 Hexagon）硬件脉动阵列只原生加速 **W8A8** 或 **W4A8** 定点卷积/矩阵乘，不支持 FP16 激活。在这类芯片上应选 SmoothQuant / OmniQuant（W8A8 或 W4A8），而非 GPU 导向的 W4A16 GPTQ。
3. **极低比特（$\le 3\text{-bit}$）下的指令遵循与数值推理退化**：即使 WikiText-2 PPL 只上升 $0.5$，3-bit 及以下模型在精确 JSON 格式化输出、多步算术与工业故障码精确匹配上的错误率仍显著高于 4-bit。边缘生产环境应以 **INT4-g128（或 GGUF `q4_k_m`）为底线**，词嵌入层（Embedding）与输出分类头（`lm_head`）保持 FP16/INT8 不压入 4-bit。

## 参考文献

[1] E. Frantar, S. Ashkboos, T. Hoefler, and D. Alistarh, "GPTQ: Accurate Post-Training Quantization for Generative Pre-trained Transformers," in *International Conference on Learning Representations (ICLR)*, 2023. arXiv:2210.17323.

[2] J. Lin, J. Tang, H. Tang, S. Yang, W.-M. Chen, W.-C. Wang, G. Xiao, X. Dang, C. Gan, and S. Han, "AWQ: Activation-aware Weight Quantization for LLM Compression and Acceleration," in *Proceedings of Machine Learning and Systems (MLSys)*, vol. 6, pp. 87–100, 2024. arXiv:2306.00978.

[3] G. Xiao, J. Lin, M. Seznec, H. Wu, J. Demouth, and S. Han, "SmoothQuant: Accurate and Efficient Post-Training Quantization for Large Language Models," in *Proceedings of the 40th International Conference on Machine Learning (ICML)*, PMLR vol. 202, pp. 38087–38099, 2023.

[4] T. Dettmers, A. Pagnoni, A. Holtzman, and L. Zettlemoyer, "QLoRA: Efficient Finetuning of Quantized Language Models," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 36, pp. 10088–10115, 2023.

[5] Z. Liu, J. Yuan, H. Jin, S. Zhong, Z. Xu, V. Braverman, B. Chen, and X. Hu, "KIVI: A Tuning-Free Asymmetric 2bit Quantization for KV Cache," in *Proceedings of the 41st International Conference on Machine Learning (ICML)*, 2024. arXiv:2402.02750.
