---
schema_version: '1.0'
id: gnn-kan-iot-intrusion-detection
title: GNN 与 KAN 用于 IoT 网络入侵检测特征提取
layer: 6
content_type: paper_reading
difficulty: frontier
reading_time: 18
prerequisites:
  - intrusion-detection-edge
  - graph-neural-network-iot
  - network-traffic-anomaly-ml
tags:
  - GNN
  - KAN
  - Intrusion Detection
  - IoT网络安全
  - 特征提取
target_paper:
  title: "Enhanced Feature Extraction for IoT Network Intrusion Detection Using GNNs and KAN"
  authors:
    - Long Zhao
    - Shixun Ji
    - Bin Cheng
    - Bin He
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2607.02981v1
---
# GNN 与 KAN 用于 IoT 网络入侵检测特征提取

传统基于扁平表格的机器学习入侵检测系统（如随机森林、MLP、1D-CNN）把每条 NetFlow 记录孤立起来逐行打分，看不见物联网（IoT）攻击最显著的**拓扑结构信号**——例如一台被攻破的摄像头突然呈星型发散扫描子网内 30 台设备（高出度突发），或数十台僵尸节点向同一网关汇聚洪泛（高入度扇入）。

早期的图神经网络入侵检测方法（如 E-GraphSAGE [2]）虽然把网络流建成了通信图，但在实际多分类评测中暴露了两大硬伤：一是简单拼接聚合容易让占绝大多数的正常背景流量“过平滑”淹没稀疏的低频侦察/后门流（原论文实测 E-GraphSAGE 在多分类任务上的平均召回率仅约 $56.37\%$、平均 $F_1$ 仅约 $62.40\%$）；二是后端采用固定激活函数的多层感知机（MLP），难以精细刻画多维异构流统计量之间的高阶非线性耦合。Zhao 等人（2026, `arXiv:2607.02981`）[1] 提出的 **SKGFusionKAN** 框架，将**多尺度选择性核注意力增强的边感知 GraphSAGE**、**门控多尺度融合**与 **Kolmogorov-Arnold Networks（KAN）样条分类头**串联，在四个标准 NetFlow IoT 基准集上把多分类平均 $F_1$ 推高至 **$85.15\%$**（二分类最高达 $99.01\%\text{--}99.96\%$）。

---

## 1. 输入 → 通信图构造 → 边表征提取 → KAN 判决全流程

### 1.1 如何把扁平 IoT NetFlow 流表变成属性通信图？

给定时间窗口内的标准化 NetFlow 记录集合（采用 Sarhan 等人统一的 NetFlow 特征集 [5]，如 `NF-BoT-IoT` 与 `NF-ToN-IoT`），单条流记录包含源/目的端点标识与 $d_e$ 维统计特征（基础 v1 版含 `L4_SRC_PORT`、`L4_DST_PORT`、`PROTOCOL`、`L7_PROTO`、`IN_BYTES`、`OUT_BYTES`、`IN_PKTS`、`OUT_PKTS`、`TCP_FLAGS`、`FLOW_DURATION_MILLISECONDS` 等核心数值特征，预处理归一化后记为 $e_{uv}^{(0)} \in \mathbb{R}^{d_e}$）。

SKGFusionKAN 将这批流构造为有向多重属性图 $\mathcal{G} = (\mathcal{V}, \mathcal{E})$：
- **节点 $v \in \mathcal{V}$**：网络通信端点（IP 主机或 `(IP, Port)` 套接字端点）。为防止模型死记硬背训练集特定靶机 IP 字符串导致换网即失效，节点初始特征向量 $h_v^{(0)} \in \mathbb{R}^{d_v}$ 不直接编码原始 IP 数值，而是采用全 1 常数向量 $\mathbf{1}$（或与承载边维度对齐的局部结构统计初始化），强迫模型纯粹从**局部连接拓扑 + 边上的流量动力学**中提取异常信号；
- **有向边 $e_{uv} \in \mathcal{E}$**：从源节点 $u$ 指向目的节点 $v$ 的一条实际网络流，携带边特征向量 $e_{uv}^{(0)} \in \mathbb{R}^{d_e}$；
- **输出任务（边级分类 Edge Classification）**：对每条边 $e_{uv}$ 输出二分类（正常 vs 攻击）或多分类（正常 + DDoS / DoS / Reconnaissance / Backdoor / Theft 等 $C$ 类）概率分布 $\hat{y}_{uv} \in \Delta^{C-1}$。

```text
NetFlow 流表 (Src, Dst, x_flow ∈ R^{d_e})
   │
   ▼  [1. 通信图构建 G = (V, E)]
节点 h_v^{(0)} ∈ R^{d_v}, 有向边特征 e_{uv}^{(0)} ∈ R^{d_e}
   │
   ▼  [2. 多尺度选择性核注意力 (SKAtten) + 面向边的 GraphSAGE 消息传递]
多感受野分支提取节点-边交互 ──► 软注意力加权聚合邻域消息 h_{N(v)}^{(l)} ──► 更新 h_v^{(l)}
   │
   ▼  [3. 门控多尺度特征融合 (Gated Multi-Scale Fusion)]
门控向量 g_{uv} 自适应融合源宿节点表征 [h_u^{(L)} || h_v^{(L)}] 与多尺度边特征 e_{uv} ──► z_{uv} ∈ R^{d_z}
   │
   ▼  [4. KAN 可学习样条非线性分类头]
φ(x) = w_b·SiLU(x) + w_s·∑ c_i B_{i,k}(x) 逐边样条映射 ──► 攻击类别概率 p̂_{uv} ∈ R^C
```

---

## 2. 三大核心模块的数学机制与最小算例

### 2.1 多尺度选择性核注意力（SKAtten）与门控边融合

IoT 流量中同时并存两类时间/空间尺度的攻击：一类是毫秒级爆发的千条同源 UDP 洪泛（局部高密度邻域），另一类是每隔数分钟仅发一两个探测包的慢速端口侦察（极稀疏邻域）。单一感受野的平均聚合（Mean Aggregator）会把稀疏侦察边的异常特征稀释在几百条正常心跳流里。

1. **多尺度选择性核注意力（SKAtten）**：借鉴选择性核思想，对节点与关联边特征并行施加 $M$ 个不同尺度变换分支 $\{\mathcal{F}_1, \dots, \mathcal{F}_M\}$，汇总全局通道描述 $s = \operatorname{Pool}\!\left(\sum_{m=1}^M \tilde{u}_m\right)$ 后压缩激励生成各尺度软注意力权重 $\alpha_m = \frac{\exp(W_m z_s)}{\sum_{j=1}^M \exp(W_j z_s)}$，动态放大对当前流量形态最敏感的感受野分支，再送入面向边的 GraphSAGE 邻域聚合：

    $$h_{\mathcal{N}(v)}^{(l)} = \operatorname{AGG}_{u \in \mathcal{N}(v)}\!\left( \sum_{m=1}^{M} \alpha_m \, \mathcal{F}_m\!\left(h_u^{(l-1)}, e_{uv}^{(l-1)}\right) \right), \qquad h_v^{(l)} = \sigma\!\left( W^{(l)} \left[ h_v^{(l-1)} \,\|\, h_{\mathcal{N}(v)}^{(l)} \right] \right)$$

2. **门控多尺度融合（Gated Fusion）**：聚合得到第 $L$ 层源/宿节点拓扑上下文 $\tilde{e}_{uv} = [h_u^{(L)} \,\|\, h_v^{(L)}]$ 后，不直接替代原始边特征，而是通过可学习门控单元 $g_{uv} \in (0, 1)^{d_z}$ 控制“拓扑上下文”与“单流自身精细统计量 $\hat{e}_{uv}$”的融合比例：

    $$g_{uv} = \sigma\!\left( W_g \left[ \tilde{e}_{uv} \,\|\, \hat{e}_{uv} \right] + b_g \right), \qquad z_{uv} = g_{uv} \odot \tilde{e}_{uv} + (1 - g_{uv}) \odot \hat{e}_{uv}$$

    当某主机遭受大规模背景流量包围时，门控 $g_{uv}$ 可主动压低平滑后的节点均值权重，保住单条异常探测边 $\hat{e}_{uv}$ 的尖锐特征。

### 2.2 Kolmogorov-Arnold Networks（KAN）替代固定激活 MLP

拿到融合边表征 $z \in \mathbb{R}^{d_{\text{in}}}$ 后，传统 GNN 接多层感知机 $\operatorname{MLP}(z) = W_2 \, \operatorname{ReLU}(W_1 z + b_1)$。SKGFusionKAN 改用基于 Kolmogorov-Arnold 表示定理的 **KAN 层**[4]：把固定在神经元上的激活函数移到**连接边**上，每条连接都是一个可学习的单变量分段样条函数 $\phi_{q,p}(z_p)$：

$$z_q^{(\text{out})} = \sum_{p=1}^{d_{\text{in}}} \phi_{q,p}(z_p), \qquad \phi(x) = w_b \, b(x) + w_s \sum_{i=0}^{G+k-1} c_i B_{i,k}(x)$$

公式中各项的物理与计算含义：
- $b(x) = \operatorname{SiLU}(x) = \frac{x}{1 + e^{-x}}$：平滑残差基函数，保证全局梯度顺畅传播；
- $B_{i,k}(x)$：定义在 $G$ 个网格区间（Grid Size $G$）上的 $k$ 阶（通常取 $k=3$ 三次分段多项式）**B-样条基函数**，具有严格局部紧支撑性——输入 $x$ 落入某个区间时，仅有 $k+1=4$ 个相邻基函数非零！这意味着模型调整针对“微秒级极短流”的局部弯曲分类边界时，不会像全局线性权重那样破坏“长连接大流量”区域的已学边界；
- $w_b, w_s, \{c_i\}_{i=0}^{G+k-1}$：每条边上的可训练标量参数（共 $G + k + 2$ 个）。

### 2.3 最小手算算例：KAN vs MLP 的参数量与算力账本

设门控融合输出的边特征维度 $d_{\text{in}} = 64$，多分类类别数 $C = 10$，样条网格数 $G = 5$，阶数 $k = 3$（每条样条连接含 $G + k + 2 = 10$ 个可训练参数）：

1. **参数量对比**：
    - 若使用传统 3 层宽 MLP（$64 \to 256 \to 128 \to 10$）来拟合多类攻击的碎裂折线决策面：

        $$N_{\text{MLP}} = (64 \times 256 + 256) + (256 \times 128 + 128) + (128 \times 10 + 10) = 16{,}640 + 32{,}896 + 1{,}290 = 50{,}826 \text{ 参数}$$

    - 若改用两层紧凑 KAN（$64 \to 16 \to 10$）：因单条三次样条边本身就能直接表达多峰非单调区间筛选（例如“入站包长恰好落在 $[40, 64]\text{ B}$ 且流持续时间 $< 2\text{ ms}$ 时激发高响应，两侧迅速归零”），隐藏层宽度可压缩至 $16$：

        $$N_{\text{KAN}} = (64 \times 16 + 16 \times 10) \times (5 + 3 + 2) = (1{,}024 + 160) \times 10 = 11{,}840 \text{ 参数}$$

        参数量仅为宽 MLP 的 **$23.3\%$**！
2. **算力代价同样要算清**：虽然参数省了 $4$ 倍以上，但每条 KAN 边需要对输入 $z_p$ 做网格区间定位并递推计算 $k+1 = 4$ 个三次 B-样条基函数与 $\operatorname{SiLU}$，单条边约消耗 $25\text{--}35$ 次浮点运算；因此在未做算子融合的通用 CPU 上，$11{,}840$ 参数的 KAN 实际推理耗时往往与 $4\text{--}5$ 万参数的稠密矩阵乘（GEMM）相当甚至略慢——**KAN 的真正收益是局部非线性分辨率与少数类边界拟合精度，而非裸算力提速**。

---

## 3. 原论文实验表现与消融证据

Zhao 等人在四个标准 NetFlow NIDS 数据集（`NF-BoT-IoT`、`NF-ToN-IoT`、`NF-UNSW-NB15`、`NF-CSE-CIC-IDS2018` 及其扩展版本）[5] 上对比了 E-GraphSAGE [2]、Anomal-E [3]、GAT 等图学习基线，覆盖二分类（Table II）与多分类（Table IV & V）[1]：

### 3.1 二分类与多分类核心指标（原文 Table II, IV, V）

| 评估任务与数据集 | 对比基线 / SKGFusionKAN | Precision (%) | Recall (%) | $F_1$-Score (%) | 关键实验结论 |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **二分类：`NF-BoT-IoT`** | **SKGFusionKAN** | $98.09$ | $98.15$ | **$98.12$** | 该集攻击占比极高已近饱和（Anomal-E 达 $98.29\%$） |
| **二分类：`NF-ToN-IoT`** | **SKGFusionKAN** | $99.02$ | $99.01$ | **$99.01$** | 在异构多协议遥测流上保持 $>99\%$ 均衡检出 |
| **二分类：扩展集 `v2` 验证** | **SKGFusionKAN** | $98.22$ / $99.96$ | $98.21$ / $99.96$ | **$98.22$ / $99.96$** | 分别对应 `NF-ToN-IoT-v2` 与 `NF-BoT-IoT-v2` 43 维全特征集 |
| **四数据集多分类宏平均** | E-GraphSAGE [2] 基线 | — | $56.37$ | $62.40$ | 固定聚合 + MLP 严重漏检低频少数类攻击 |
| **四数据集多分类宏平均** | **SKGFusionKAN** [1] | **$88.23$** | **$83.89$** | **$85.15$** | **平均多分类 $F_1$ 大幅跃升 $+22.75$ 个百分点** |
| **多分类长尾子类：`NF-BoT-IoT` 侦察（Reconnaissance）** | **SKGFusionKAN** | — | — | **$94.49$** | 验证门控融合 + KAN 对稀疏探测边的精细保留能力 |

### 3.2 模块消融规律

原文消融实验逐一剥离三个核心组件证实：
1. 去掉 **SKAtten 多尺度注意力**退回单一邻域聚合，模型在快慢混合攻击并存的数据集（如 `NF-ToN-IoT`）上召回率明显下滑；
2. 去掉 **门控多尺度融合**仅用节点拼接表征，高并发背景流会覆盖稀疏单流异常，低频攻击子类 $F_1$ 显著受损；
3. 将后端 **KAN 换回同等规模的传统 MLP**，复杂多分类边界（尤其是特征高度重叠的 DoS vs DDoS、侦察 vs 正常管理扫描）区分度下降。

---

## 4. 失效边界与边缘部署工程代价

把 GNN + KAN 从离线静态图评测搬到真实边缘网关线速检测，必须跨越三道硬门槛：

1. **流式构图窗口延迟与“超级节点（Super-Node）”内存爆炸**：离线实验直接把测试集几万条流一次性建成静态大图跑全图/子图推理；而线上流是逐条到达的。若攒够 $\Delta T = 5\text{ s}$ 时间窗再建图，告警天然滞后 $5\text{ s}$；若维护滑动增量图，IoT 网关或 MQTT Broker 一个 IP 节点在 DDoS 爆发期间的度数 $d(v)$ 可瞬间飙升至 $10^4\text{--}10^5$，$2$ 跳邻居展开会触发 **Neighbor Explosion** 把网关内存撑爆。上线必须配置固定上限的最近时间优先邻居采样（如每跳最多保留最近 $K=15\text{--}25$ 条关联边）。
2. **边缘芯片缺乏原生 B-样条硬件加速与固化优化**：ARM Cortex-M/A 或边缘 NPU（如 RK3588 / Jetson TensorRT）专为 INT8 卷积与矩阵乘（GEMM）优化，直接跑 Python/PyTorch 动态 B-样条递推会出现严重访存停顿。工程落地窍门：**样条预编译查表（Spline-to-LUT / Piecewise Cubic Baking）**——训练收敛后，每条 KAN 边只是一个单变量一维函数 $\phi_{q,p}: [x_{\min}, x_{\max}] \to \mathbb{R}$！将其离线均匀采样固化为 $256$ 点 INT16/FP16 一维查找表（线性插值仅需一次查表 + 一次乘加），推理延迟即可压低一个数量级。
3. **NAT 与 DHCP 拓扑混淆边界**：如果在网关外侧（经过一层 NAT 后）抓包构图，内网上百台不同传感器全被折叠到同一个源公网 IP 节点上，主机间真实的星型/网状拓扑关系彻底丢失，GNN 消息传递会退化为全连接噪声混合——图 IDS 探针必须部署在二层/三层内网汇聚交换机镜像口（NAT 之前）。

---

## 参考文献

[1] L. Zhao, S. Ji, B. Cheng, and B. He, "Enhanced Feature Extraction for IoT Network Intrusion Detection Using GNNs and KAN," arXiv:2607.02981v1, 2026.
[2] W. W. Lo, S. Layeghy, M. Sarhan, M. Gallagher, and M. Portmann, "E-GraphSAGE: A Graph Neural Network based Intrusion Detection System for IoT," in *Proc. IEEE/IFIP Network Operations and Management Symposium (NOMS)*, pp. 1–9, 2022.
[3] E. Caville, W. W. Lo, S. Layeghy, and M. Portmann, "Anomal-E: A Self-Supervised Network Intrusion Detection System based on Graph Neural Networks," *Knowledge-Based Systems*, vol. 258, p. 110030, 2022.
[4] Z. Liu et al., "KAN: Kolmogorov-Arnold Networks," in *Proc. International Conference on Learning Representations (ICLR)*, 2025 (arXiv:2404.19756, 2024).
[5] M. Sarhan, S. Layeghy, N. Moustafa, and M. Portmann, "NetFlow Datasets for Machine Learning-Based Network Intrusion Detection Systems," in *Big Data Technologies and Applications*, Springer, pp. 117–135, 2021; see also M. Sarhan et al., "Towards a Standard Feature Set for Network Intrusion Detection System Datasets," *Mobile Networks and Applications*, vol. 27, pp. 357–370, 2022.
[6] X. Li, W. Wang, X. Hu, and J. Yang, "Selective Kernel Networks," in *Proc. IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pp. 510–519, 2019.
