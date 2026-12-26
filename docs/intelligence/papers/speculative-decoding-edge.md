---
schema_version: '1.0'
id: speculative-decoding-edge
title: Medusa 与边缘端 LLM 投机解码加速
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 26
prerequisites:
  - jupiter
  - collaborative-inference-survey
  - llm-quantization-gptq-awq
tags:
  - Medusa
  - 投机解码
  - LLM推理
  - 多解码头
  - 边缘LLM
  - Decoding
target_paper:
  title: "Medusa: Simple LLM Inference Acceleration Framework with Multiple Decoding Heads"
  authors:
    - Tianle Cai
    - Yuhong Li
    - Zhengyang Geng
    - Hongwu Peng
    - Jason D. Lee
    - Deming Chen
    - Tri Dao
  year: 2024
  doi: 10.48550/arXiv.2401.10774
  url: https://arxiv.org/abs/2401.10774
---
# Medusa 与边缘端 LLM 投机解码加速

## 1. 真实痛点：边缘单并发自回归解码的内存带宽墙与双模型困局

在边缘网关或单板设备（如 NVIDIA Jetson Orin、工控主机、智能座舱 SoC）上本地运行大语言模型时，请求并发度通常为 **Batch Size = 1**。此时自回归解码（Decoding）阶段每生成一个 token，计算单元都必须把整套模型参数从外部 DRAM/LPDDR 完整搬入片上缓存一次。

算一笔边缘硬件带宽账：即使把 7B 模型压缩到 INT4（权重体积约 $3.5\text{ GB}$），在内存带宽为 $68\text{ GB/s}$ 的 Jetson Orin Nano 上，每走一步前向传播光读取权重至少耗时 $3.5\text{ GB} / 68\text{ GB/s} \approx 51.5\text{ ms}$，理论生成速率上限被锁死在 $\le 19.4\text{ tokens/s}$，而此时 GPU 的矩阵算力利用率往往不到 $5\%$（算术强度仅 $\sim 1\text{–}2\text{ OP/Byte}$）。

经典投机解码（Speculative Decoding）[2, 3] 引入一个独立小模型（Draft Model）先连续猜 $\gamma$ 个候选 token，再交给原大模型一次并行前向验证——因为验证 $1$ 个 token 和同时验证 $32$ 个候选 token 读取的模型权重完全一样多，可以把空闲算力拿来换解码步数。但在资源受限的边缘系统中，独立草稿模型面临三大障碍[1]：

1. **内存与词表绑定难**：必须在紧张的 8 GB 边缘内存里同时常驻两个模型与两份 KV Cache，且很多垂直领域微调模型根本找不到同词表（Tokenizer）的匹配微模型；
2. **分布式流水线调度复杂**：在多台边缘设备流水线协作（如 [Jupiter](jupiter.md)）场景下，同时切分和同步大小两个模型的流水线气泡极高；
3. **单链草稿浪费验证并行度**：单条候选序列一旦第 1 个草稿词猜错，后面全盘作废。

Tianle Cai 等人在 ICML 2024 提出的 **Medusa**[1] 彻底砍掉了独立草稿模型：**直接在原骨干 LLM 的最后一层隐状态上挂载 $K$ 个单层轻量解码头，并行预测未来多个位置的候选词，并用树状注意力（Tree Attention）在一次前向传播中批量核验多条分支**。

---

## 2. 核心机制与数学公式推演

每一次 Medusa 解码迭代由**生成候选 → 树状并行前向处理 → 验收最长合格前缀**三步闭环组成，且当步验证算出的末层隐状态直接用于下一步生成新候选，无额外空转步[1]。

### 2.1 多解码头结构与零偏移初始化（§2.1.1）

设骨干 LLM 在位置 $t$ 输出的最后一层隐状态为 $h_t \in \mathbb{R}^d$（如 Llama-2-7B 中 $d=4096$，词表大小 $V=32000$）。原语言模型头（LM Head）预测第 $t+1$ 个位置的分布 $p_t^{(0)}$；新增的第 $k$ 个 Medusa Head（$k = 1, \dots, K$，论文实证 $K \le 5$ 即可饱和）负责直接基于同一个 $h_t$ 预测第 **$t + k + 1$** 个位置的词分布[1]：

$$p_t^{(k)} = \mathrm{softmax}\!\left(W_2^{(k)} \left(\mathrm{SiLU}\!\left(W_1^{(k)} h_t\right) + h_t\right)\right)$$

其中 $W_1^{(k)} \in \mathbb{R}^{d \times d}$，$W_2^{(k)} \in \mathbb{R}^{V \times d}$。初始化采用精确对齐策略：

- 令 $W_1^{(k)} = \mathbf{0}$，并将 $W_2^{(k)}$ 复制为原模型 LM Head 权重 $W_{\text{LM}}$；
- 由于 $\mathrm{SiLU}(0) = 0$，训练起点处残差块输出严格等于 $h_t$，即 $p_t^{(k)} = \mathrm{softmax}(W_{\text{LM}} h_t) = p_t^{(0)}$，使所有预测头从原模型已对齐的语义空间平稳起步。

**额外内存开销手算**：以 7B 模型（$d=4096, V=32000$）挂载 $K=3$ 个实用推理头为例，每个头的参数量为 $d^2 + dV = 4096^2 + 4096 \times 32000 \approx 147.8\text{M}$；若同样采用 INT4 量化（$0.5\text{ B}$/参数），3 个头合计仅增加 $3 \times 147.8\text{M} \times 0.5\text{ B} \approx 221.8\text{ MB}$——远小于额外部署一颗 1B 草稿模型及独立多层 KV Cache 的内存与维护成本。

### 2.2 树状注意力（Tree Attention）与稀疏候选树构造（§2.1.2, §2.3.3）

单个 Medusa Head 在 $k \ge 2$ 时 Top-1 准确率会快速衰减，但 Top-$s_k$ 召回率依然很高。Medusa 对第 $k$ 头取概率最高的 $s_k$ 个候选词做笛卡尔积构造候选树：

- 第 $0$ 层根节点为原 LM Head 预测出的 $t+1$ 位置词；
- 若取 $K=2, s_1=2, s_2=3$（论文图 2 示例），第 1 层有 $2$ 个节点，第 2 层有 $2 \times 3 = 6$ 个叶子分支，整棵树除根外累计新增节点数为：

    $$N_{\text{cand}} = \sum_{k=1}^{K} \prod_{i=1}^{k} s_i = 2 + 2 \times 3 = 8$$

- **免扩 Batch 验证**：这 $N_{\text{cand}} + 1$ 个节点被展平拼成一条长度为 $9$ 的连续序列送入骨干网络单次前向（Batch Size 仍保持为 $1$），只需构造定制的**树状因果掩码（Tree Causal Mask）**——每个候选节点仅允许关注历史上下文及树上自己的祖先节点，同时按树深修正旋转位置编码（RoPE）的位置下标（第 $k$ 层节点统一使用位置索引 $t + k + 1$）。

若直接用稠密笛卡尔积（如 4 个头各取 Top-4 会膨胀到 $4+16+64+256=340$ 个节点），验证阶段由访存受限转为算力受限，单步耗时（Overhead）飙升。论文在校准集上统计第 $k$ 头第 $i$ 名的边际命中率 $a_k^{(i)} = \mathrm{Acc}_{\text{top-}i}^{(k)} - \mathrm{Acc}_{\text{top-}(i-1)}^{(k)}$，在独立性假设下将路径期望命中率估计为 $\prod_{k} a_k^{(i_k)}$，贪心挑选得分最高的 **64 个节点构成静态稀疏树**——实验表明 64 节点稀疏树的每步接受词数反而高于 256 节点稠密树，同时大幅压低了单步算力开销[1]。

### 2.3 两档训练配方：Medusa-1 与 Medusa-2（§2.2）

1. **Medusa-1（冻结量化骨干，仅训解码头）**：骨干权重完全冻结（可直接用 4-bit 量化骨干在单卡上训练），第 $k$ 头以真实序列第 $t+k+1$ 个词 $y_{t+k+1}$ 为交叉熵目标，按距离衰减加权（$\lambda_k = 0.8^k$）：

    $$\mathcal{L}_{\text{MEDUSA-1}} = \sum_{k=1}^{K} -\lambda_k \log p_t^{(k)}(y_{t+k+1})$$

    Vicuna-7B 在 6 万条 ShareGPT 对话上单张 A100 训练仅需约 5 小时，且因骨干权重未动，配合拒绝采样可保证**严格无损生成**。
2. **Medusa-2（两阶段骨干+解码头联合微调）**：隐状态 $h_t$ 原本只为预测下一个词优化，并未编码更远位置信息。Medusa-2 将原模型损失与解码头损失联合训练：

    $$\mathcal{L}_{\text{MEDUSA-2}} = \mathcal{L}_{\text{LM}} + \lambda_0 \mathcal{L}_{\text{MEDUSA-1}}$$

    **关键防退化技巧**：若直接随机初始化头并同骨干一起微调，大梯度会冲坏骨干表征（Vicuna-7B 在 MT-Bench 的质量分从 $6.17$ 跌至 $5.925$）。必须采用：① 第一阶段先按 Medusa-1 预热收敛解码头；② 第二阶段用 QLoRA 联合微调，解码头学习率设为骨干的 $4\times$ 并渐进升温 $\lambda_0$；③ 若无原训练集，用模型自生成回复做自蒸馏，骨干项改用对关掉 Adapter 原模型的 $\mathrm{KL}(p_{\text{orig},t}^{(0)} \,\|\, p_t^{(0)})$ 散度防止分布漂移[1]。

### 2.4 验收准则：拒绝采样 vs 典型接受（Typical Acceptance, §2.3.1）

端到端实际加速比取决于**每步平均接受词数（Acceleration Rate, $\alpha$）**与**树验证单步耗时倍率（Overhead, $c$）**之比：

$$\mathrm{Speedup} = \frac{\alpha}{c}$$

- **拒绝采样（Rejection Sampling）**：严格对齐原模型采样分布，但在非零温度（如 $T=0.7$）下，即便草稿分布与原模型接近，独立随机抽样也会频繁拒绝合理候选。
- **典型接受（Typical Acceptance）**：利用原模型验证一次算出的真实条件概率 $p_{\text{orig}}$ 与当前前缀条件熵 $H(p_{\text{orig}}(\cdot \mid x_{1:n+k-1}))$ 设定自适应双门限，只要候选词满足下式即接受，并在所有树分支中取**最长连续通过前缀**（每步首个词用贪心无条件保底接受 $1$ 个词）[1]：

    $$p_{\text{orig}}(x_{n+k} \mid x_{1:n+k-1}) > \min\!\left(\epsilon,\; \delta \exp\!\left(-H\big(p_{\text{orig}}(\cdot \mid x_{1:n+k-1})\big)\right)\right)$$

    直观物理含义：当上下文确定性强（如代码关键字、JSON 括号，熵 $H \to 0$）时，$\delta e^{-H}$ 较高，受硬阈值 $\epsilon$ 兜底，只放行高置信候选；当上下文开放（如续写开头，熵 $H$ 大）时，指数项自动降低门槛，容许合理的同义表达通过，避免无谓拒绝。

---

## 3. 原论文实验数据与边缘协同算例

### 3.1 MT-Bench 实测加速与质量对照（Batch Size = 1）[1]

| 模型与方法（出处：Table 1, Table 2, Fig. 3） | 墙钟加速比（Speedup） | MT-Bench 得分（GPT-4 评测） | 关键说明 |
| --- | ---: | ---: | --- |
| **Vicuna-7B**（HuggingFace 基线） | $1.00\times$ | $6.17$ | 标准逐 token 自回归 |
| **Vicuna-7B + 经典投机解码**（独立小模型） | $1.47\times$ | — | 双模型切换与单链草稿受限 |
| **Vicuna-7B + Medusa-1**（冻结骨干） | **$2.18\times$** | **$6.23$** | 骨干零改动，2 epoch ShareGPT 训头 |
| **Vicuna-7B + Medusa-2**（直接联合微调，反例） | — | $5.925$（退化） | 未做头预热冲坏骨干权重 |
| **Vicuna-7B + Medusa-2**（两阶段规范训练） | **$2.83\times$** | **$6.18$**（$+0.01$） | 信息抽取类达 **$3.62\times$**，代码生成达 **$3.29\times$** |
| **Vicuna-13B + Medusa-1 / Medusa-2** | **$2.33\times$ / $2.83\times$** | — / $6.43$（$-0.14$） | 13B 带宽瓶颈更重，冻结版收益更显著 |
| **Zephyr-7B / Vicuna-33B + Medusa-2**（自蒸馏） | **$2.66\times$ / $2.35\times$** | $7.25$（$-0.07$）/ $7.18$（$+0.05$） | 无原始微调集，纯自蒸馏训练 |

### 3.2 边缘设备延迟收益手算算例

回到第 1 节的 **Jetson Orin Nano（8 GB，带宽 $68\text{ GB/s}$）运行 INT4 7B 模型**：

- 标准单步解码：读 $3.5\text{ GB}$ 权重耗时 $\approx 51.5\text{ ms}$，算术与激活开销 $\approx 4.5\text{ ms}$，单步 $56\text{ ms}$（$17.9\text{ tokens/s}$）。
- 挂载 3 个 INT4 Medusa 头（$+0.22\text{ GB}$）并验证 64 节点稀疏树：单步权重读取增至 $3.72\text{ GB}$（$\approx 54.7\text{ ms}$），64 节点树注意力额外算术约 $9.3\text{ ms}$，单步总耗时 $64\text{ ms}$（即 $\mathrm{Overhead}\; c = 64 / 56 \approx 1.14\times$）。
- 在工业结构化告警 JSON 生成或设备问答场景下，64 节点稀疏树平均每步接受 $\alpha = 3.1$ 个 token，则有效生成吞吐提升至：

    $$\text{吞吐} = \frac{3.1\text{ tokens}}{0.064\text{ s}} \approx 48.4\text{ tokens/s} \quad\left(\mathrm{Speedup} = \frac{3.1}{1.14} \approx 2.72\times\right)$$

- 在多设备边缘流水线系统（如 [Jupiter](jupiter.md)）中，末尾 Stage 挂载 Medusa 头还能把跨设备网络往返次数直接压缩 $\alpha$ 倍，是消解边缘局域网 RTT 的核心手段。

---

## 4. 失效边界与后续演进取舍

1. **大并发批处理（Large Batch）下收益消失甚至倒挂**：Medusa 利用的是“单请求访存空转期”的富余算力。论文附录 G.3 模拟表明，当服务端并发 Batch Size 超过 $32$（序列长 $1024$）时，矩阵乘本身已把算力吃满，再塞入 64 个树节点会直接拉长单步计算时间，加速比跌破 $1.0\times$。因此它最契合**单用户/低并发的端侧与现场边缘节点**。
2. **高熵创造性任务与词表大模型的内存压力**：各解码头彼此独立预测（第 2 头不知道第 1 头具体采样了哪个词），在强随机采样或高困惑度领域接受率 $\alpha$ 会跌向 $1.3\text{–}1.5$（后续 **EAGLE / EAGLE-2**[4] 改为单层特征级轻量自回归草稿器，将接受率再提一档）；此外对词表超大模型（如 Llama-3 / Qwen2.5 的 $V \approx 128\text{K–}152\text{K}$），$W_2^{(k)} \in \mathbb{R}^{V \times d}$ 单头参数会暴涨至 $500\text{M+}$，必须做高频子词截断（Reduced Vocabulary）或改用共享输出投影的 EAGLE 架构。
3. **Typical Acceptance 的概率分布偏移**：在安全审计或需要严格概率校准打分的工业决策场景中，Typical Acceptance 不保证与原模型温度采样同分布，必须切回贪心（$T=0$）或严格拒绝采样。
4. **推理引擎算子支持门槛**：树状因果掩码与非连续 RoPE 位置索引加上拒绝回滚 KV Cache 指针，需要底层引擎原生支持（目前 `llama.cpp`、TensorRT-LLM、MLC-LLM 均已集成树状投机验证内核，但许多专用封闭 NPU 编译器仅支持固定连续位置编码，移植前须先验算子兼容性）。

## 参考文献

[1] T. Cai, Y. Li, Z. Geng, H. Peng, J. D. Lee, D. Chen, and T. Dao, "Medusa: Simple LLM Inference Acceleration Framework with Multiple Decoding Heads," in *Proceedings of the 41st International Conference on Machine Learning (ICML)*, PMLR vol. 235, pp. 5209–5235, 2024. arXiv:2401.10774.

[2] Y. Leviathan, M. Kalman, and Y. Matias, "Fast Inference from Transformers via Speculative Decoding," in *Proceedings of the 40th International Conference on Machine Learning (ICML)*, PMLR vol. 202, pp. 19274–19286, 2023.

[3] C. Chen, S. Borgeaud, G. Irving, J.-B. Lespiau, L. Sifre, and J. Jumper, "Accelerating Large Language Model Decoding with Speculative Sampling," *arXiv preprint arXiv:2302.01318*, 2023.

[4] Y. Li, F. Wei, C. Zhang, and H. Zhang, "EAGLE: Speculative Sampling Requires Rethinking Feature Uncertainty," in *Proceedings of the 41st International Conference on Machine Learning (ICML)*, 2024. arXiv:2401.15077.

[5] M. Stern, N. Shazeer, and J. Uszkoreit, "Blockwise Parallel Decoding for Deep Autoregressive Models," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 31, 2018.
