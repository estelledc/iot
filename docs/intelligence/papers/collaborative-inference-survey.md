---
schema_version: '1.0'
id: collaborative-inference-survey
title: 协作推理系统全景：多设备协同运行深度学习模型
layer: 5
content_type: survey
difficulty: advanced
reading_time: 28
prerequisites:
  - jupiter
  - split-computing
tags:
  - 协作推理
  - 流水线并行
  - Jupiter
  - EdgeShard
  - Petals
  - PowerInfer
  - Prefill-Decode
  - 边缘LLM
---
# 协作推理系统全景：多设备协同运行深度学习模型

## 1. 核心矛盾：当单设备内存与算力撞墙，多设备怎么拆才不被网络拖死？

在物联网边缘侧运行中大型深度模型（如 7B–70B 参数的大语言模型或多模态基座模型），单台边缘设备面临两道硬物理限制：**DRAM 容量装不下全部权重与 KV Cache**（例如 8 GB Jetson 装不下 13B/30B 模型），以及**单芯片内存带宽撑不起实时生成吞吐**。同时，由于工业数据保密、医疗合规或弱网离线自治要求，数据又不能直接发往公有云。

**协作推理（Collaborative Inference）**将同一个模型切分或调度到局域网（LAN）或广域网（WAN）内的多台异构设备上协同完成一次推理。与传统单端-单边“一刀两段”的[分割计算（Split Computing）](split-computing.md)不同，协作推理通常面对的是**没有任何一台单机能独立装下完整模型**的对等或异构设备群。其核心系统问题只有一个：**如何在带宽比数据中心 NVLink（$600\text{–}900\text{ GB/s}$）低 3 到 4 个数量级的边缘网络（百兆 Wi-Fi $12.5\text{ MB/s}$ 或千兆以太网 $125\text{ MB/s}$）上，最小化跨设备通信等待与流水线空转气泡？**

---

## 2. 三种并行切分策略的通信量与内存数学对比

设模型共有 $L$ 层 Transformer，隐层维度为 $d$，序列长度为 $S$（Prefill 阶段 $S \gg 1$，Decoding 阶段单步 $S = 1$），由 $K$ 台设备协同执行，激活精度为 $b$ 字节（FP16 取 $b=2$）：

| 并行策略 | 权重分片内存（每机） | 单次前向跨设备通信模式与字节量 | 通信同步频次 | 边缘网络（$100\text{ Mbps–}1\text{ Gbps}$）适用性 |
| --- | --- | --- | --- | --- |
| **数据并行（DP）** | $100\%$ 全模型副本 | $0$（不同设备处理不同请求） | $0$ | **不解决单机装不下的问题** |
| **张量并行（TP）[7]** | $\approx \dfrac{1}{K}$ 权重 + 全层切片 KV | 每层自注意力与 FFN 各 1 次 Ring All-Reduce：<br/>$V_{\text{TP}} = 4 L \dfrac{K-1}{K} S d b$ | **$2L$ 次/步**（如 32 层每吐 1 词同步 64 次） | **极差**：微包 RTT 累加与高频同步使局域网通信占比 $>80\%$ |
| **流水线并行（PP）[8]** | $\approx \dfrac{1}{K}$ 连续层权重与对应层 KV | 仅在 $K-1$ 对相邻设备间单向点对点传边界激活：<br/>$V_{\text{PP}} = (K - 1) S d b$ | **$K-1$ 次/趟** | **边缘首选主干**，但单请求下存在 $\dfrac{K-1}{K}$ 串行气泡 |

### 定量通信差距手算

取 Llama-2-7B（$L=32, d=4096, b=2\text{ B}$）部署在 $K=4$ 台边缘盒子上，连接为千兆以太网（实测有效 TCP 吞吐 $100\text{ MB/s}$，单跳 RTT 为 $0.5\text{ ms}$）：

1. **Prefill 阶段（输入长度 $S = 512$）**：
   - **TP 通信量**：$4 \times 32 \times \frac{3}{4} \times 512 \times 4096 \times 2\text{ B} \approx 402.7\text{ MB}$，光传数据就要 **$4.03\text{ s}$**；
   - **PP 通信量**：$3 \times 512 \times 4096 \times 2\text{ B} \approx 12.58\text{ MB}$，总传输耗时仅 **$0.126\text{ s}$**（相差 **$32\times$**）。
2. **Decoding 阶段（单步 $S = 1$）**：
   - 每次数据包虽小（$4096 \times 2\text{ B} = 8\text{ KB}$），但 **TP 每生成 1 个词要经历 $2L \times 2(K-1) = 64 \times 6 = 384$ 跳顺序环同步 RTT**，仅网络延迟地板就达 $384 \times 0.25\text{ ms} \approx 96\text{ ms/token}$；而 **PP 每步仅经历 $K-1 = 3$ 跳点对点传输**，网络固定延迟仅约 $1.5\text{ ms}$。

这就是为什么几乎所有面向边缘和广域网的大模型协作系统都选择 **PP 作为跨机骨架**，把优化重心放在**消灭流水线气泡（Bubble）与异构负载均衡**上。

---

## 3. 代表性协作与边缘大模型推理系统深度对比

当前主流系统按硬件拓扑与优化维度可分为四条技术路线：

| 系统 | 发表出处 | 目标硬件与网络假设 | 核心切分与调度机制 | Decoding 阶段优化 | 容错与弹性 |
| --- | --- | --- | --- | --- | --- |
| **EdgeShard**[2] | IEEE IoT-J 2025 | 异构边缘设备 + 局域网（LAN） | 动态规划求解每机层数与云-边联合分配，最小化单请求端到端延迟或最大化吞吐 | 朴素串行逐 token 流水线，无专门解码加速 | 静态离线规划 |
| **Jupiter**[1] | INFOCOM 2025 | 多台 8 GB Jetson + 百兆/千兆 LAN | **序列内流水线并行**（切分子序列填满 Prefill 气泡）+ 异构层/序列双 DP 规划 | **末级 Medusa 投机草稿头 + 大纲式并发流水线**（较 TP 快达 $26.1\times$，较 EdgeShard 快 $2.7\times$） | 静态规划，无热容错 |
| **Petals**[3] | ACL 2023 | 全球志愿者消费级 GPU + 高延迟互联网（WAN） | BitTorrent 式去中心块托管；客户端按实时探测的服务器吞吐与网络 RTT 动态路由最优链 | 会话级远端 KV Cache 驻留 + 长步束搜索/采样重传恢复 | **极强**：节点掉线时客户端用本地历史隐状态无缝重路由到备选节点 |
| **HexGen**[5] | ICML 2024 | 去中心化异构 GPU 集群 + 非对称带宽网 | **非对称张量并行 + 流水线并行混合**：高带宽同机/同架子网内用 TP，跨慢速链路用 PP，遗传算法搜索最优划分 | 支持多并发连续批处理（Continuous Batching） | 中（支持异构重配） |
| **PowerInfer-2**[4] | arXiv 2024 | **单台**旗舰手机（骁龙 8 Gen 3，LPDDR + UFS 4.0 闪存） | 利用 ReLU/稀疏 FFN 激活局部性：**热神经元常驻内存（NPU/CPU 协同），冷神经元留闪存按需异步预取** | 神经元簇级流水线 I/O 掩盖，在 12 GB 手机上以 $11.7\text{ tok/s}$ 跑通 47B 稀疏 MoE/ReLU 模型 | 单机无网络掉线风险，但强依赖模型激活稀疏性与 UFS 4.0 读速 |

### 3.1 EdgeShard 的异构动态规划基线模型

EdgeShard[2] 奠定了异构边缘层切分的数学原型：给定已测量的设备 $j$ 执行第 $i$ 层的计算时延 $t_{\text{comp}}(i, j)$、内存需求 $m_i$ 以及设备 $j' \to j$ 传输第 $i$ 层输出激活的通信时延 $t_{\text{comm}}(i, j', j) = D_i / R_{j', j}$，定义 $F(i, j)$ 为前 $i$ 层已完成且第 $i$ 层部署在设备 $j$ 上的累计最短延迟，递推方程为：

$$F(i, j) = \min_{j' \in \mathcal{D}} \Big\{ F(i-1, j') + \mathbb{I}(j' \neq j)\, t_{\text{comm}}(i-1, j', j) + t_{\text{comp}}(i, j) \Big\}$$

同时跟踪每个设备已分配层的累计内存 $\sum_{l \in \mathcal{A}_j} m_l \le M_j^{\max}$。它的局限在于把整个 Prompt 当作不可拆分的原子块跑流水线，导致单请求时其余 $K-1$ 台设备长期空等——这正是 [Jupiter](jupiter.md) 引入因果序列内切分（Intra-Sequence PP）进一步压榨出 $2.7\times$ 增益的突破口。

### 3.2 云端阶段解耦对边缘集群的启发：Prefill-Decode 分离（DistServe / Splitwise）

在同一个园区存在“强算力工控机 + 多台高带宽统一内存盒子”混合异构硬件时，云端服务系统 **DistServe**（OSDI 2024）[6] 与 **Splitwise**（ISCA 2024）[9] 揭示了另一条关键规律：

- **Prefill 阶段是算力受限（Compute-Bound）**，决定首字延迟（TTFT），适合集中调度到浮点 TOPS 最高的边缘 GPU 上一次算完；
- **Decoding 阶段是内存带宽受限（Memory-Bandwidth-Bound）**，决定单字间隔（TPOT），适合把生成出的 Prefill KV Cache 迁移到内存容量与带宽充裕的节点组上持续流式生成，避免新到达的长 Prompt Prefill 抢占算力导致正在生成的对话突然卡顿数百毫秒。

---

## 4. 工程选型矩阵与真实失效边界

### 4.1 边缘多设备推理选型决策表

| 现场硬件与网络条件 | 目标模型与并发特征 | 推荐架构路线 |
| --- | --- | --- |
| **单台 8 GB 边缘盒子** | $\le 7\text{B–}8\text{B}$ 稠密模型，单用户/低并发 | **不做跨机协作**（跨机必付网络税）：直接用 [AWQ / GGUF INT4](llm-quantization-gptq-awq.md) + [Medusa/EAGLE 投机解码](speculative-decoding-edge.md) |
| **单台 12–16 GB 手机/平板（UFS 4.0）** | $13\text{B–}47\text{B}$ 具备激活稀疏性的模型（ReLU/MoE） | **PowerInfer-2** 单机内存-闪存冷热神经元异构调度[4] |
| **2–4 台 4–8 GB 边缘盒子 + 百兆/千兆 LAN** | $13\text{B–}34\text{B}$ 单机必 OOM，低并发实时交互 | **Jupiter 式架构**：INT4 权重分片 + 序列内流水线 Prefill + 末级投机解码[1] |
| **跨厂区/广域网松散节点（高丢包/随时掉线）** | 大参数模型离线批分析，容忍秒级步延迟 | **Petals 式架构**：块冗余托管 + 客户端隐状态备份与故障重路由[3] |

### 4.2 五条工程失效边界

1. **设备数并非越多越快（Amdahl 定律与跳数拐点）**：在解码阶段，每增加一个流水线 Stage 就多一跳局域网协议栈序列化与套接字唤醒延迟（Wi-Fi 下单跳抖动可达 $2\text{–}15\text{ ms}$）。实测在百兆 Wi-Fi 上把 7B 模型拆到 $>4$ 台设备时，网络跳数开销会反超单步分摊省下的内存读取时间——**遵循“能 2 台装下绝不拆 4 台”的最小分片原则**。
2. **Wi-Fi 半双工信道自干扰**：若 4 台边缘设备共用同一个 Wi-Fi AP 组流水线，Stage $1 \to 2$ 与 Stage $2 \to 3$ 的并发激活传输均为经过 AP 转发的两跳无线帧，在 CSMA/CA 信道竞争下吞吐腰斩且尾延迟剧烈抖动；生产边缘协作集群应优先用有线千兆交换机互联。
3. **跨机中间激活明文暴露风险**：流水线在局域网上传输的边界隐状态 $H^{(l)}$（尤其是前 2–3 层浅层激活）可通过反演网络高精度还原原始文本或图像内容[10]。跨不可信局域网传输时必须开启 TLS/WireGuard 链路加密，并将嵌入层与前几层尽量保留在数据源可信终端本地。
4. **投机回滚与分布式 KV 指针失步**：跨机流水线结合投机解码时，一旦某步验证只接受了 64 个候选节点中的 3 个词，所有 $K$ 台设备必须原子同步回滚各自本地 KV Cache 的有效长度与树掩码偏移，任何一机丢包失步都会导致后续生成静默乱码。
5. **权重版本与量化超参漂移**：多机各自加载模型切片时，哪怕其中一台设备的 `group_size`、词表特殊 Token 或 GGUF 版本存在微小不一致，系统不会报崩溃错误，只会输出高困惑度废话——启动握手阶段必须强制比对全部分片的 SHA-256 清单。

## 参考文献

[1] S. Ye et al., "Jupiter: Fast and Resource-Efficient Collaborative Inference of Generative LLMs on Edge Devices," in *IEEE INFOCOM 2025 - IEEE Conference on Computer Communications*, 2025. DOI: 10.1109/INFOCOM55648.2025.11044734.

[2] M. Zhang, X. Shen, J. Cao, Z. Cui, and S. Jiang, "EdgeShard: Efficient LLM Inference via Collaborative Edge Computing," *IEEE Internet of Things Journal*, vol. 12, no. 10, pp. 13105–13118, 2025. arXiv:2405.14371.

[3] A. Borzunov et al., "Petals: Collaborative Inference and Fine-tuning of Large Models," in *Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (ACL System Demonstrations)*, pp. 558–568, 2023.

[4] Z. Xue et al., "PowerInfer-2: Fast Large Language Model Inference on a Smartphone," *arXiv preprint arXiv:2406.06282*, 2024.

[5] Y. Jiang et al., "HexGen: Generative Inference of Large Language Model over Heterogeneous Environment," in *Proceedings of the 41st International Conference on Machine Learning (ICML)*, PMLR vol. 235, pp. 21845–21863, 2024.

[6] Y. Zhong et al., "DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving," in *18th USENIX Symposium on Operating Systems Design and Implementation (OSDI)*, pp. 193–210, 2024.

[7] D. Narayanan et al., "Efficient Large-Scale Language Model Training on GPU Clusters Using Megatron-LM," in *Proceedings of the International Conference for High Performance Computing, Networking, Storage and Analysis (SC)*, 2021.

[8] Y. Huang et al., "GPipe: Efficient Training of Giant Neural Networks using Pipeline Parallelism," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 32, 2019.

[9] P. Patel et al., "Splitwise: Efficient Generative LLM Inference Using Phase Splitting," in *ACM/IEEE 51st Annual International Symposium on Computer Architecture (ISCA)*, pp. 118–132, 2024.

[10] Y. Kang et al., "Neurosurgeon: Collaborative Intelligence Between the Cloud and Mobile Edge," in *Proceedings of the Twenty-Second International Conference on Architectural Support for Programming Languages and Operating Systems (ASPLOS)*, pp. 615–629, 2017.
