---
schema_version: '1.0'
id: jupiter
title: '论文阅读报告：Jupiter: Fast and Resource-Efficient Collaborative Inference of Generative
  LLMs on Edge Devices'
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 28
prerequisites:
  - collaborative-inference-survey
  - llm-quantization-gptq-awq
  - split-computing
tags:
  - Jupiter
  - 协作推理
  - 流水线并行
  - 投机解码
  - 边缘LLM
  - INFOCOM
  - Prefill
  - Decoding
target_paper:
  title: 'Jupiter: Fast and Resource-Efficient Collaborative Inference of Generative LLMs on Edge Devices'
  authors:
    - Shengyuan Ye
    - Bei Ouyang
    - Liekang Zeng
    - Tianyi Qian
    - Xiaowen Chu
    - Jian Tang
    - Xu Chen
  year: 2025
  doi: 10.1109/INFOCOM55648.2025.11044734
  url: https://arxiv.org/abs/2504.08242
---
# 论文阅读报告：Jupiter: Fast and Resource-Efficient Collaborative Inference of Generative LLMs on Edge Devices

| 字段 | 内容 |
| --- | --- |
| **论文标题** | Jupiter: Fast and Resource-Efficient Collaborative Inference of Generative LLMs on Edge Devices |
| **作者与机构** | Shengyuan Ye, Bei Ouyang, Liekang Zeng, Tianyi Qian, Xiaowen Chu, Jian Tang, Xu Chen（中山大学、香港中文大学、港科大（广州）、美的集团） |
| **发表会议** | IEEE INFOCOM 2025（DOI: `10.1109/INFOCOM55648.2025.11044734`, arXiv:`2504.08242`） |
| **开源代码** | <https://github.com/ysyisyourbrother/Jupiter> |

---

## 1. 真实问题：为什么单台边缘设备跑不动 13B，多台用张量并行反而更慢？

在智能家居中枢、车间网关或移动机器人集群中，为了防止隐私语音、工业配方和摄像头画面外泄，往往需要在局域网内部署 7B–13B 参数规模的大语言模型。然而单台典型边缘设备（如 NVIDIA Jetson Xavier NX / Orin Nano，仅配备 $8\text{ GB}$ 统一内存）根本塞不下 INT4 量化的 Llama-2-13B（仅权重即约 $6.9\text{ GB}$，加上系统、CUDA 上下文与 KV Cache 直接 OOM）。

把多台边缘盒子用百兆/千兆局域网（Wi-Fi 或以太网，$100\text{ Mbps–}1\text{ Gbps}$）拼起来做协作推理时，数据中心常用的并行策略在边缘无线网下会全面水土不服[1]：

### 张量并行（TP）vs 流水线并行（PP）的边缘通信账本手算

设 $K=4$ 台边缘设备协同推理一个 $L=40$ 层、隐层维度 $d=5120$（Llama-2-13B，FP16 激活）的模型，输入 Prompt 长度 $S=512$，局域网有效带宽 $R = 100\text{ Mbps} = 12.5\text{ MB/s}$：

1. **张量并行（Megatron-LM 式 TP）[5]**：每一层的自注意力和 FFN 各自需要做 1 次跨全员的 `All-Reduce`（单层 2 次，全网 40 层共 **80 次**全局同步）。每次单节点在 Ring All-Reduce 中收发数据量约为 $2 \frac{K-1}{K} \cdot S \cdot d \cdot 2\text{ B} = 1.5 \times 512 \times 5120 \times 2\text{ B} \approx 7.86\text{ MB}$。
    - **仅 40 层 Prefill 的通信总量**：$80 \times 7.86\text{ MB} \approx 629\text{ MB}$；在 $100\text{ Mbps}$ 链路上**纯通信耗时高达 $629 / 12.5 \approx 50.3\text{ s}$**（超过总时延的 $90\%$）！且解码阶段每吐 1 个 token 都要触发 80 次微包同步，全被局域网毫秒级 RTT 卡死。
2. **流水线并行（PP）[6]**：40 层按深度切成 4 段（每台设备 10 层），整个前向只需在相邻两台设备之间做 **$K - 1 = 3$ 次点对点（P2P）激活传输**，每次传输 $S \cdot d \cdot 2\text{ B} = 5.24\text{ MB}$，总传输量仅 $15.7\text{ MB}$（比 TP 少 **$40\times$**！）。
3. **但朴素 PP 在边缘单请求下会退化为纯串行**：边缘现场通常每次只有 1 条用户指令（Batch Size = 1），不存在云端成百上千并发请求组成的 Micro-batches。Stage 2 必须干等 Stage 1 算完整个 $S=512$ 序列才能开工，任何时刻只有 1 台设备在算、其余 $K-1$ 台空转，**流水线气泡率（Bubble Ratio）高达 $\frac{K-1}{K} = 75\%$**；到了逐 token 自回归 Decoding 阶段，气泡与串行等待更加严重[1, 3]。

Jupiter 的核心贡献正是**在坚守“低通信量 PP”主干的前提下，针对计算密集的 Prefill 阶段和访存串行的 Decoding 阶段分别设计了填满流水线的并行机制**[1]。

---

## 2. 系统设计与核心算法推演

Jupiter 由离线**性能剖析器（Profiler）**、**动态规划并行规划器（Parallelism Planner）**和**双阶段运行时引擎（Runtime Engine）**三部分构成。

```
输入长序列 (s_1, s_2, ..., s_M)
  │
  ▼ [Prefill 阶段：序列内流水线并行 Intra-Sequence PP]
Stage 1 (层 1..l_1)  : [算 s_1] ──► [算 s_2] ──► [算 s_3]
                          │激活         │激活         │激活
                          ▼            ▼            ▼
Stage 2 (层 l_1+1..l_2):          [算 s_1] ──► [算 s_2] ──► [算 s_3]  (各 Stage 本地缓存前缀 KV)
                                      │
  ▼ [Decoding 阶段：跨设备投机解码 + 大纲式并发流水线]
末级 Stage 挂载 Medusa Draft Heads 一次起草候选树 + 独立子要点并发注入流水线填满空隙
```

### 2.1 Prefill 加速：利用因果掩码的序列内流水线并行（Intra-Sequence PP）

为什么单条请求也能填满多机流水线？Jupiter 利用了因果解码器（Causal Decoder）自注意力的**下三角单向依赖性质**：第 $i$ 个 token 的表示只依赖位置 $\le i$ 的历史 token，绝不依赖后面的未来 token[1]。

因此，可将长度为 $S$ 的单条输入序列切分为 $M$ 个连续子序列段 $(s_1, s_2, \dots, s_M)$（满足 $\sum_{m=1}^M |s_m| = S$）：

1. 当 Stage 1 算完第 1 段 $s_1$ 的前 $l_1$ 层后，立即将 $s_1$ 的边界隐状态 $H_1^{(l_1)} \in \mathbb{R}^{|s_1| \times d}$ 发往 Stage 2，并在 Stage 1 本地保留 $s_1$ 的 KV Cache；
2. Stage 2 接收并处理 $s_1$ 的同时，Stage 1 无需等待，立刻开始计算第 2 段 $s_2$（注意力中的 $Q$ 来自 $s_2$，$K, V$ 拼接本地已缓存的 $s_1$ 与当前的 $s_2$）；
3. **代数精确等价**：每个子段在任意层看到的完整前缀 KV 与整序列一次性计算完全相同，**零精度损失**，同时把原本 $(K-1)/K$ 的单序列流水线气泡压缩至接近 $\frac{K-1}{M + K - 1}$。

### 2.2 异构设备层划分与序列切分的动态规划（DP Planner）

真实边缘集群往往是异构的（如 Jetson Xavier NX + TX2 + Nano 混布，算力与可用内存各异）。Planner 在离线阶段求解两个耦合的动态规划子问题[1]：

1. **异构层划分（Layer Partitioning）**：将 $L$ 层分配给 $|D|$ 台有序设备，设设备 $k$ 承载层区间 $(l_{k-1}, l_k]$ 时的参数与最大 KV 内存为 $\mathrm{Mem}_k(l_{k-1}, l_k)$、单段计算耗时为 $t_k(l_{k-1}, l_k)$，在硬内存约束 $\mathrm{Mem}_k \le M_k^{\text{avail}}$ 下最小化瓶颈 Stage 时延（状态转移复杂度 $\mathcal{O}(L^2 |D|)$）：

    $$T_{\text{bottleneck}}(L, |D|) = \min_{1 \le l_{|D|-1} < L} \max\!\Big( T_{\text{bottleneck}}(l_{|D|-1}, |D|-1),\; t_{|D|}(l_{|D|-1}, L) \Big)$$

2. **序列分段粒度优化（Sequence Slicing）**：子序列切得太细（$|s_m|$ 过小）会使 GPU 矩阵核退化为低效访存并放大微包 TCP 发送开销；切得太粗则流水线启动气泡大。Planner 约束最小子段阈值 $|s_m| \ge b$，以复杂度 $\mathcal{O}(S_{\max}^2 |D|)$ 求解使“首段穿透延迟 + 瓶颈段持续吞吐时间”总和最小的分段向量（在边缘板上离线求解耗时仅数分钟）。

### 2.3 Decoding 双重加速：跨设备投机解码 + 大纲式并行生成

到了自回归 Decoding 阶段，每次只有 1 个新 token，无法再切分输入序列。Jupiter 组合了两套正交机制把流水线重新喂饱[1]：

1. **跨设备流水线投机解码（Pipeline Speculative Decoding）**：参考 [Medusa](speculative-decoding-edge.md)[2]，在最后一台设备（末级 Stage）的骨干输出后挂载多个轻量解码头，本地一次性起草候选 token 树并回传给 Stage 1 注入流水线做单趟批量树注意力验证，使一次完整跨设备流水线往返平均产出 $\alpha > 2$ 个 token，并统一维护验证拒绝后的跨机 KV Cache 截断指针。
2. **大纲式流水线并行解码（Outline-Based Parallel Decoding，可插拔）**：受 Skeleton-of-Thought[4] 启发，对结构化问答或报告任务先让模型快速生成包含 $P$ 个独立要点的简短大纲（如 `1. 传感器检查；2. 链路排查；3. 固件回滚`），随后把这 $P$ 个要点的展开生成转化为 **$P$ 条共享同一份初始 Prompt KV Cache 的并发微请求**，交错注入 $K$ 级设备流水线（Stage 1 算要点 2 的第 $t$ 步时，Stage 2 正算要点 1 的第 $t$ 步），彻底填平流水线在单请求 Decoding 时的串行等待气泡。

---

## 3. 原论文实验设置与关键结果核对

- **真实硬件测试床**[1]：
    - 同构集群：4 × NVIDIA Jetson Xavier NX（每台 $8\text{ GB}$ 内存）；
    - 异构集群：Jetson Xavier NX + Jetson TX2 + Jetson Nano 混合组网；
    - 网络条件：流量整形控制局域网带宽于 $100\text{ Mbps}$、$500\text{ Mbps}$、$1\text{ Gbps}$；
    - 评测模型与基准：Llama-2-7B / 13B（INT4 量化），数据集采用 LIMA（延迟）、Vicuna-80 与 WizardLM（生成质量），对比 Megatron-LM（TP）[5]、序列并行（SP）、Galaxy、DeTransformer 与 EdgeShard（纯 PP）[3]。

| 评估维度 | 原论文实测对比结果（Ye et al., INFOCOM 2025）[1] | 机制归因 |
| --- | --- | --- |
| **端到端总延迟 vs 张量并行（TP）** | 最高降低 **$26.1\times$** | 彻底消除了每层 2 次跨设备 All-Reduce 在百兆局域网上的通信阻塞 |
| **端到端总延迟 vs 序列并行（SP）** | 最高加速 **$3.3\times$**；且 SP 在 13B 模型上直接触发 **OOM** | SP 要求每台设备保存完整模型权重副本，丧失了内存分片能力 |
| **端到端总延迟 vs 纯流水线（EdgeShard）** | 最高加速 **$2.7\times$** | 序列内切分消除了 Prefill 气泡，投机+大纲填补了 Decoding 串行空闲 |
| **分阶段拆解收益** | Prefill 加速 **$1.4\times\text{–}7.4\times$**；Decoding 加速 **$2.9\times\text{–}33.2\times$** | 投机解码与大纲并发两项消融近似可乘性叠加（联合贡献最高约 $3.9\times$ 解码提速） |
| **2 → 4 台设备扩展效率** | Prefill 近线性扩展（并行效率约 **$80\%$**）；Decoding 亚线性（约 **$70\%$**） | Decoding 存在候选树构造与跨机指针同步的固定开销 |

---

## 4. 真实失效边界与工程落地约束

1. **大纲式并行解码破坏强因果链式推理（Chain-of-Thought）**：大纲并行假设各子段落彼此条件独立（给定大纲标题后可并发续写）。在多步数学推导、严密代码编写或故障状态机逐步推演任务中，第 3 步的结论严格依赖第 2 步算出的中间值，强开大纲并行会导致前后逻辑矛盾、准确率明显下滑——**生产部署必须默认关闭大纲并行，仅对巡检清单列举、多维摘要等并列结构查询按需开启**，平时仅靠“序列内 Prefill + 投机解码”保证严格无损。
2. **离线静态规划对抗无线抖动与节点掉线脆弱**：DP 规划器假定局域网带宽与各设备可用算力在运行期恒定。一旦车间 Wi-Fi 受信道干扰带宽从 $500\text{ Mbps}$ 跌至 $30\text{ Mbps}$，或某台边缘盒子因过热降频/其他容器抢占算力，原本均衡的流水线立刻被最慢 Stage 拖死；单台节点掉线更会导致整条分片链中断（无权重副本冗余）。
3. **长上下文（$>4\text{K–}8\text{K}$）下的共享前缀 KV 膨胀**：序列内切分与大纲并发解码都要求各 Stage 持续驻留长前缀与多分支的 KV Cache；在 8 GB 统一内存设备上，多分支并发很容易顶破剩余内存，必须结合分页缓存（PagedAttention）与 KV 量化使用。

## 参考文献

[1] S. Ye, B. Ouyang, L. Zeng, T. Qian, X. Chu, J. Tang, and X. Chen, "Jupiter: Fast and Resource-Efficient Collaborative Inference of Generative LLMs on Edge Devices," in *IEEE INFOCOM 2025 - IEEE Conference on Computer Communications*, 2025. DOI: 10.1109/INFOCOM55648.2025.11044734. arXiv:2504.08242.

[2] T. Cai, Y. Li, Z. Geng, H. Peng, J. D. Lee, D. Chen, and T. Dao, "Medusa: Simple LLM Inference Acceleration Framework with Multiple Decoding Heads," in *Proceedings of the 41st International Conference on Machine Learning (ICML)*, PMLR vol. 235, pp. 5209–5235, 2024.

[3] M. Zhang, X. Shen, J. Cao, Z. Cui, and S. Jiang, "EdgeShard: Efficient LLM Inference via Collaborative Edge Computing," *IEEE Internet of Things Journal*, vol. 12, no. 10, pp. 13105–13118, 2025. arXiv:2405.14371.

[4] X. Ning et al., "Skeleton-of-Thought: Large Language Models Can Do Parallel Decoding," in *International Conference on Learning Representations (ICLR)*, 2024.

[5] M. Shoeybi, M. Patwary, R. Puri, P. LeGresley, J. Casper, and B. Catanzaro, "Megatron-LM: Training Multi-Billion Parameter Language Models Using Model Parallelism," *arXiv preprint arXiv:1909.08053*, 2019.

[6] Y. Huang et al., "GPipe: Efficient Training of Giant Neural Networks using Pipeline Parallelism," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 32, 2019.
