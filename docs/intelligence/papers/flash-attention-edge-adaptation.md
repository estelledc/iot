---
schema_version: '1.0'
id: flash-attention-edge-adaptation
title: FlashAttention 与边缘设备上的注意力内存瓶颈
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 26
prerequisites:
  - transformer-edge-deployment
  - llm-quantization-gptq-awq
tags:
  - FlashAttention
  - Transformer
  - 注意力机制
  - IO-Aware
  - 长上下文
  - 边缘推理
target_paper:
  title: "FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness"
  authors:
    - Tri Dao
    - Daniel Y. Fu
    - Stefano Ermon
    - Atri Rudra
    - Christopher Ré
  year: 2022
  doi: 10.48550/arXiv.2205.14135
  url: https://arxiv.org/abs/2205.14135
---
# FlashAttention 与边缘设备上的注意力内存瓶颈

## 1. 真实痛点：为什么减少 FLOPs 的近似注意力在硬件上并不快？

在边缘 GPU 或嵌入式 SoC 上部署长序列 Transformer（如多通道长窗口振动时序分析、高分辨率视觉 ViT 或长上下文端侧 LLM）时，序列长度 $N$ 一旦从 $256$ 拉长到 $2048\text{–}4096$，推理延迟会急剧恶化甚至直接触发内存溢出（OOM）。

许多早期工作（如 Linformer、Performer）试图把自注意力的浮点运算量（FLOPs）从 $\mathcal{O}(N^2 d)$ 近似降到 $\mathcal{O}(N d)$，但在实际墙钟时间（Wall-clock Time）测试中往往提速甚微。Tri Dao 等人在 NeurIPS 2022 提出的 **FlashAttention** 指出了真正的物理瓶颈：**自注意力在中长序列下是典型的访存受限（Memory-Bandwidth-Bound）算子，耗时大头不在矩阵乘法计算，而在主存（GPU HBM 或边缘 SoC 的 LPDDR）与片上高速缓存（SRAM）之间反复读写 $N \times N$ 中间矩阵**[1]。

对比两类存储介质的带宽鸿沟即可看清问题：

| 硬件平台 | 外部主存（HBM / LPDDR）容量与带宽 | 片上高速内存（SRAM / Shared Memory）容量与带宽 | 带宽差距 |
| --- | --- | --- | --- |
| **NVIDIA A100**（论文基准） | $40\text{–}80\text{ GB}$ HBM2e，带宽 $1.5\text{–}2.0\text{ TB/s}$ | $192\text{ KB/SM} \times 108 = 20\text{ MB}$，总带宽 $\approx 19\text{ TB/s}$ | $\approx 10\times$ |
| **Jetson Orin Nano**（典型边缘端） | $8\text{ GB}$ LPDDR5（统一内存），带宽仅 $68\text{ GB/s}$ | $8\text{ SM} \times 128\text{ KB}$ L1/Shared + $2\text{ MB}$ L2，带宽数 $\text{TB/s}$ | $>15\times$ |

在边缘统一内存架构上，外部 LPDDR5 还要同时供 CPU、ISP 图像管线和 GPU 争用，带宽只有数据中心卡的 $1/25$。如果不消除 $N \times N$ 中间矩阵的主存往返，任何算力优化都会卡死在内存总线上。

---

## 2. 标准注意力的内存账本与 IO 复杂度

设单头注意力输入为 $Q, K, V \in \mathbb{R}^{N \times d}$（$N$ 为序列长度，$d$ 为头维度，通常 $d \in \{64, 128\}$ 且 $N \gg d$），缩放系数 $\tau = 1/\sqrt{d}$。标准实现分三步调用独立算子，每一步都把中间结果写回主存再读出[1]：

1. 从主存读取 $Q, K$，计算打分矩阵 $S = \tau Q K^\top \in \mathbb{R}^{N \times N}$，**将 $S$ 写回主存**；
2. 从主存读取 $S$，逐行做掩码与归一化 $P = \mathrm{softmax}(S) \in \mathbb{R}^{N \times N}$，**将 $P$ 写回主存**；
3. 从主存读取 $P, V$，计算输出 $O = P V \in \mathbb{R}^{N \times d}$，将 $O$ 写回主存。

### 内存与访存开销手算算例

取边缘视觉/多模态常见配置：批量 $B=1$，注意力头数 $H=16$，头维度 $d=64$，序列长度 $N=4096$，FP16 精度（每元素 $2\text{ B}$）：

- **输入 $Q, K, V$ 自身体积**：$3 \times 16 \times 4096 \times 64 \times 2\text{ B} = 24\text{ MB}$；
- **单层同时实例化 $S$ 与 $P$ 的峰值中间内存**：

    $$M_{S,P} = 2 \times H \times N^2 \times 2\text{ B} = 2 \times 16 \times 4096^2 \times 2\text{ B} = 1024\text{ MB} = 1.0\text{ GB}$$

- **主存读写总量**：仅中间矩阵 $S$（一写一读）和 $P$（一写一读）在单层就要产生 $2\text{ GB}$ 的 LPDDR 流量！在 $68\text{ GB/s}$ 的 Jetson Orin Nano 上，哪怕算术时间是零，光搬运这一层注意力中间态就要耗掉 $2\text{ GB} / 68\text{ GB/s} \approx 29.4\text{ ms}$；32 层累加直接突破 $0.9\text{ s}$。

写成渐近复杂度，标准注意力单头的主存访问次数为 $\Theta(Nd + N^2)$[1]。

---

## 3. FlashAttention 核心机制：分块（Tiling）与在线精确 Softmax

FlashAttention **不做任何近似**，最终输出与标准 $\mathrm{softmax}(\tau Q K^\top)V$ 在代数上严格相等。它的核心是在片上 SRAM 内把“打分 → Softmax → 乘 $V$”融合成单次内核扫描，绝不把 $N \times N$ 的 $S$ 或 $P$ 写回主存。

### 3.1 分块尺寸约束

设单个计算单元可用的片上 SRAM 容量为 $M$（字节换算为浮点数个数，须满足 $d \le M \le Nd$）。为在 SRAM 内同时放下一块 $K_j \in \mathbb{R}^{B_c \times d}$、一块 $V_j \in \mathbb{R}^{B_c \times d}$、一块 $Q_i \in \mathbb{R}^{B_r \times d}$ 和输出累加块 $O_i \in \mathbb{R}^{B_r \times d}$，列块大小 $B_c$ 与行块大小 $B_r$ 取为[1]：

$$B_c = \left\lceil \frac{M}{4d} \right\rceil, \qquad B_r = \min\!\left(\left\lceil \frac{M}{4d} \right\rceil,\; d\right)$$

例如单 SM 分配 $M = 16384$ 个 FP16 元素（$32\text{ KB}$）、头维度 $d = 64$ 时，$B_c = \lceil 16384 / 256 \rceil = 64$，$B_r = \min(64, 64) = 64$，所有分块及块内 $64 \times 64$ 局部打分矩阵 $\tilde{S}_{ij}$（仅 $8\text{ KB}$）均可完全常驻片上 SRAM。

### 3.2 在线 Softmax（Online Softmax）精确递推推导

分块最大的障碍是 Softmax 的分母耦合了整行所有 $N$ 个列块。FlashAttention 对每行维护两个标量统计量——当前局部最大值 $m(x)$ 与指数累加和 $\ell(x)$[1, 2]：

$$m(x) = \max_k x_k, \qquad \ell(x) = \sum_k e^{x_k - m(x)}$$

当已有前序块聚合状态 $(m_i, \ell_i, O_i)$，又在 SRAM 中算完当前第 $j$ 块的局部打分 $\tilde{S}_{ij} = \tau Q_i K_j^\top$、局部行最大值 $\tilde{m}_{ij} = \mathrm{rowmax}(\tilde{S}_{ij})$、局部未归一化权重 $\tilde{P}_{ij} = \exp(\tilde{S}_{ij} - \tilde{m}_{ij})$ 及局部行和 $\tilde{\ell}_{ij} = \mathrm{rowsum}(\tilde{P}_{ij})$ 时，两段状态按如下规则精确合并（Algorithm 1）[1]：

$$m_i^{\text{new}} = \max(m_i,\; \tilde{m}_{ij})$$

$$\ell_i^{\text{new}} = e^{m_i - m_i^{\text{new}}} \ell_i + e^{\tilde{m}_{ij} - m_i^{\text{new}}} \tilde{\ell}_{ij}$$

$$O_i \leftarrow \mathrm{diag}(\ell_i^{\text{new}})^{-1} \left( \mathrm{diag}(\ell_i)\, e^{m_i - m_i^{\text{new}}} O_i + e^{\tilde{m}_{ij} - m_i^{\text{new}}} \tilde{P}_{ij} V_j \right)$$

### 3.3 最小数值验算（验证分块与全局计算完全等价）

设 $d=1, \tau=1$，某查询对两块键算出的分数分别为 $s_1 = 0$、$s_2 = 2$，对应值分别为 $v_1 = 10$、$v_2 = 20$：

1. **标准全局计算**：最大值为 $2$，分母为 $e^{0-2} + e^{2-2} = e^{-2} + 1 \approx 1.135335$，输出为

    $$O_{\text{exact}} = \frac{e^{-2} \cdot 10 + 1 \cdot 20}{e^{-2} + 1} \approx \frac{1.35335 + 20}{1.135335} \approx 18.80797$$

2. **FlashAttention 两步在线更新**：
    - 处理第 1 块（$s_1=0, v_1=10$）：$m^{(1)} = 0$，$\ell^{(1)} = e^{0-0} = 1$，$O^{(1)} = \frac{1}{1}(1 \cdot 10) = 10$。
    - 处理第 2 块（$s_2=2, v_2=20$）：$\tilde{m} = 2, \tilde{P} = 1, \tilde{\ell} = 1$。更新全局最大值 $m^{(2)} = \max(0, 2) = 2$；旧统计量乘修正因子 $e^{0 - 2} = e^{-2}$：

        $$\ell^{(2)} = e^{-2} \cdot 1 + e^{2-2} \cdot 1 = e^{-2} + 1$$

        $$O^{(2)} = \frac{1}{e^{-2} + 1}\left(1 \cdot e^{-2} \cdot 10 + 1 \cdot 1 \cdot 20\right) = \frac{10 e^{-2} + 20}{e^{-2} + 1} \approx 18.80797$$

两者逐位相等；若漏掉旧块缩放因子 $e^{m_i - m_i^{\text{new}}}$，旧块仍按旧基准 $m^{(1)}=0$ 计权重，分母和输出就会算错。

### 3.4 IO 复杂度定理与反向重计算

**定理 2（Dao et al., 2022）**[1]：外循环将 $K, V$ 分成 $T_c = \lceil N / B_c \rceil = \Theta(Nd / M)$ 块依次加载入 SRAM，每次内循环遍历一遍 $Q$ 与 $O$（访存 $\Theta(Nd)$），因此总主存访问次数从 $\Theta(Nd + N^2)$ 降至：

$$\mathrm{IO}_{\text{Flash}} = \Theta\!\left(\frac{N^2 d^2}{M}\right)$$

当 $d = 64$、有效片上缓存 $M \approx 100\text{ KB}$ 时，$d^2 / M \ll 1$，主存读写量最多可削减约 **$9\times$**；额外显存空间从 $\mathcal{O}(N^2)$ 降至仅保存行统计量 $(m, \ell)$ 的 **$\mathcal{O}(N)$**。在需要端侧微调（反向传播）时，FlashAttention 不保存 $N \times N$ 的 $P$，而是利用前向留下的 $O, m, \ell$ 在片上即时重算局部块——虽然浮点运算量略增，但因省去了几十 GB 的慢速主存读写，端到端反向时间反而大幅缩短。

---

## 4. 原论文关键实验证据核对

论文在 NVIDIA A100 上的实测结果直接印证了“多做算术、少搬内存反而更快”的反直觉机制[1]：

| 实验项目（出处位置） | 模型与实验配置 | 标准注意力基线 | FlashAttention 结果 | 核心结论 |
| --- | --- | --- | --- | --- |
| **算力-访存-耗时剖析**（§3.2, Fig. 2 左） | GPT-2 medium，$N=1024, d=64, H=16, B=64$，前向+反向 | $66.6\text{ GFLOPs}$，HBM 读写 **$40.3\text{ GB}$**，耗时 **$41.7\text{ ms}$** | $75.2\text{ GFLOPs}$（重算略增），HBM 读写 **$4.4\text{ GB}$**，耗时 **$7.3\text{ ms}$** | HBM 访问降为 $1/9.2$，即使 FLOPs 增加 $13\%$，墙钟仍提速 **$5.7\times$** |
| **BERT 训练记录**（§4.1, Table 1） | BERT-large，$N=512$，8×A100-80GB 至 MLM 72.0% | NVIDIA MLPerf 1.1 基线：$20.0 \pm 1.5\text{ min}$ | **$17.4 \pm 1.4\text{ min}$** | 端到端训练提速约 **$15\%$** |
| **GPT-2 预训练**（§4.1, Table 2） | GPT-2 small / medium，$N=1024$，OpenWebText 400K 步 | HuggingFace：$9.5\text{ 天}$ / $21.0\text{ 天}$；Megatron-LM：$4.7\text{ 天}$ / $11.5\text{ 天}$ | **$2.7\text{ 天}$**（PPL 18.2）/ **$6.9\text{ 天}$**（PPL 14.3） | 困惑度一致，相对 HF 提速 **$3.5\times$ / $3.0\times$**，相对 Megatron 提速 **$1.7\times$** |
| **长距离竞技场 LRA**（§4.3, Table 3） | 5 项任务（$N=1024\text{–}4096$）几何平均 | 标准 Transformer：平均准确率 $59.3\%$，$1.0\times$ | 平均准确率 **$59.8\%$**，墙钟加速 **$2.4\times$**（块稀疏版达 $2.8\times$） | 比所有近似注意力精度更高，且比多数近似法更快 |

后续 **FlashAttention-2**（Dao, ICLR 2024）[3] 进一步将外循环改为遍历 $Q$、内循环遍历 $K, V$，消除了线程块间对 $O_i$ 的原子归约同步并压减非矩阵乘（non-matmul）指令，将单卡算力利用率从 $25\text{–}40\%$ 推升至 $50\text{–}73\%$。

---

## 5. 边缘部署落地路径与真实失效边界

将 FlashAttention 思想迁移到物联网边缘硬件时，必须严格区分**长序列 Prefill / 视觉编码**与**单步自回归 Decoding**两类负载，认清四条工程边界：

1. **单请求自回归 Decoding（$N_q = 1$）不靠原始 FlashAttention 提速**：
    - 在端侧 LLM 逐 token 生成阶段，当前步查询长度 $N_q = 1$，历史缓存长度为 $N_{\text{kv}}$，打分向量尺寸仅为 $1 \times N_{\text{kv}}$，根本不存在 $N^2$ 显存爆炸；且按查询行切分线程块会导致 GPU 大量 SM 空闲。此时真正卡脖子的是**每步搬运整套模型权重 + 顺序读取长 KV Cache**，需改用沿 $N_{\text{kv}}$ 维并行切分归约的 **Flash-Decoding**、配合 **INT4 权重量化（AWQ/GPTQ）** 与 **KV Cache 低比特量化（KIVI）**。
2. **算术复杂度仍是 $\mathcal{O}(N^2 d)$**：
    - FlashAttention 省的是主存 IO 和峰值显存，没有减少乘加次数。当序列拉长到 $N \ge 8192$ 且在算力受限的边缘板上（如树莓派 5 CPU 或入门级嵌入式 GPU）运行时，二次方算术耗时本身就会压倒 IO 收益，此时必须结合滑动窗口局部注意力（Sliding Window）或块稀疏掩码（Block-Sparse）。
3. **底层内核与硬件架构强绑定**：
    - 官方 CUDA FlashAttention-2 仅支持 NVIDIA Ampere（SM80，如 Jetson Orin 系列）及更新架构的 Tensor Core FP16/BF16。在旧款 Jetson Xavier/Nano（Volta/Maxwell）、ARM Cortex-A CPU、Apple ANE 或国产边缘 NPU（瑞芯微 RK3588、昇腾 310B）上，不能直接跑原始 CUDA 核，应调用各运行时内置的等价分块融合算子（如 `llama.cpp` 的 `flash_attn` CPU/CUDA 实现、TensorRT-LLM 的 Context FMHA、或 PyTorch `scaled_dot_product_attention`）。
4. **低精度累加与量化耦合风险**：
    - 在线 Softmax 依赖指数缩放 $e^{m_i - m_i^{\text{new}}}$；若边缘 NPU 强行将片上指数与累加器压到 INT8/FP16 而非 FP32 累加，长序列下易出现下溢或数值漂移，上线前必须用固定测试向量与 FP32 全矩阵基准对比最大绝对误差。

## 参考文献

[1] T. Dao, D. Y. Fu, S. Ermon, A. Rudra, and C. Ré, "FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, pp. 16344–16359, 2022. arXiv:2205.14135.

[2] M. Milakov and N. Gimelshein, "Online normalizer calculation for softmax," *arXiv preprint arXiv:1805.02867*, 2018.

[3] T. Dao, "FlashAttention-2: Faster Attention with Better Parallelism and Work Partitioning," in *International Conference on Learning Representations (ICLR)*, 2024. arXiv:2307.08691.

[4] M. N. Rabe and C. Staats, "Self-attention Does Not Need $O(n^2)$ Memory," *arXiv preprint arXiv:2112.05682*, 2021.

[5] W. Kwon et al., "Efficient Memory Management for Large Language Model Serving with PagedAttention," in *Proceedings of the 29th Symposium on Operating Systems Principles (SOSP)*, pp. 611–626, 2023.
