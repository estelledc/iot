---
schema_version: '1.0'
id: split-computing
title: 分割计算：DNN 端-边最优切分
layer: 5
content_type: technical_analysis
difficulty: advanced
reading_time: 24
prerequisites:
  - collaborative-inference-survey
  - model-compression-edge
tags:
  - 分割计算
  - Neurosurgeon
  - SPINN
  - 早退
  - 端边协同
  - DNN切分
  - 特征隐私
  - 延迟优化
---
# 分割计算：DNN 端-边最优切分

## 1. 真实工程矛盾：“全放终端算不动”与“原图上云传不动”之间的切点博弈

在无线摄像头巡检、车载感知与工业质检终端上运行深度神经网络（DNN）时，传统的两种极端模式往往同时失灵：

- **全本地推理（Device-Only）**：终端嵌入式处理器（如低功耗 ARM Cortex-A 或入门移动 GPU）算力仅数百 GFLOPS、功耗上限 $2\text{–}5\text{ W}$，跑完整 ResNet-50 / ViT 单帧延迟高达数百毫秒，且持续满载会迅速耗尽电池或触发热降频；
- **全卸载推理（Edge/Cloud-Only）**：边缘服务器算力充裕（单帧推理 $<5\text{ ms}$），但把原始传感器数据（如 $224 \times 224 \times 3$ 未压缩 RGB 帧 $150.5\text{ KB}$ 或 $1080\text{p}$ 高清帧 $6.2\text{ MB}$）经波动的 4G/Wi-Fi 上行链路（常见突发带宽 $2\text{–}20\text{ Mbps}$）传上去，光无线传输就要耗掉数十至数百毫秒，射频发射功耗甚至超过本地计算功耗。

**分割计算（Split Computing / Collaborative DNN Partitioning）**[1, 5] 将一个 $L$ 层神经网络在第 $k$ 层处切开：前 $1 \dots k$ 层在终端执行，将第 $k$ 层输出的紧凑中间特征张量 $z_k$（必要时做有损/无损量化压缩）发往边缘服务器，由边缘服务器跑完剩余 $k+1 \dots L$ 层。**切分能否真正省时省电，完全取决于网络是否存在激活体积远小于原始输入的“信息瓶颈层（Data Bottleneck）”，以及动态无线带宽下的切点搜索算法。**

---

## 2. 切分点建模、DAG 最小割与算例推演

### 2.1 链式拓扑单点切分：Neurosurgeon 模型（ASPLOS 2017）

Yiping Kang 等人在 **Neurosurgeon**[1] 中首次对链式拓扑 DNN 建立了端到端延迟与终端能耗联合预测模型。设终端执行第 $l$ 层的耗时为 $t_{\text{dev}}(l)$、能耗为 $e_{\text{dev}}(l)$，边缘服务器执行第 $l$ 层耗时为 $t_{\text{edge}}(l)$，第 $k$ 层输出激活张量的字节数为 $D_k$，当前无线链路有效上行速率为 $R$、终端射频发射功率为 $P_{\text{tx}}$，则在层 $k \in \{0, 1, \dots, L\}$ 切分（$k=0$ 表示原图直接上云，$k=L$ 表示全本地运行）的总延迟与终端总能耗分别为[1]：

$$T(k; R) = \sum_{l=1}^{k} t_{\text{dev}}(l) + \frac{D_k}{R} + T_{\text{RTT}} + \sum_{l=k+1}^{L} t_{\text{edge}}(l)$$

$$E_{\text{dev}}(k; R) = \sum_{l=1}^{k} e_{\text{dev}}(l) + P_{\text{tx}} \cdot \frac{D_k}{R}$$

由于链式网络层数 $L$ 通常仅几十到百余层，运行时只需实时探测当前带宽 $R$，在线性时间 $\mathcal{O}(L)$ 内遍历求 $\arg\min_k T(k; R)$ 即可定位最优切点。

### 2.2 为什么传统 CNN 容易切出瓶颈，而残差网与 Transformer 很难直接切？

手算一组特征体积即可看清现代架构对朴素切分的挑战（设输入为 $224 \times 224 \times 3$ UINT8 原始图像，即 $D_0 = 150.5\text{ KB}$；若做 JPEG 质量 85 压缩后仅约 **$25\text{ KB}$**！）：

1. **早期无跳跃 CNN（如 AlexNet）**：浅层 `Conv1` 输出 $55 \times 55 \times 96$（FP16 达 $580.8\text{ KB}$，反而比原图膨胀 $3.8\times$！），直到 `Pool5` 层特征才收缩至 $6 \times 6 \times 256$（FP16 为 $18.4\text{ KB}$，INT8 量化后仅 **$9.2\text{ KB}$**），在此处切分才能跑赢传原图。
2. **带残差跳跃连接的有向无环图（DAG，如 ResNet / DenseNet）**：若切点落在残差块内部，跨切面不仅要传主干特征 $f(x)$，还必须同时把旁路跳跃支路 $x$ 一起传过去，传输字节瞬间翻倍！
   - **DADS（INFOCOM 2019）**[2] 将一般 DAG 拓扑 DNN 建模为带权有向图 $G=(V, E)$：添加源点 $S$（代表终端）和汇点 $T$（代表边缘服务器），将节点在边缘执行的时间连向 $S$、在终端执行的时间连向 $T$，层间张量传输时间 $D_{u,v}/R$ 作为有向边容量，从而将最优 DAG 切分严格归约为多项式时间可解的 **$S\text{-}T$ 最小割（Min-Cut / Max-Flow）问题**，自动避开跨残差支路切割（总是切在残差汇合点 `Add` 之后）。
3. **Transformer / ViT / LLM 的“无天然瓶颈”困境**[5]：在 ViT-B/16（$197$ 个 Patch Token，$d=768$）或 LLM（$S$ 个 Token，$d=4096$）中，从第 1 层到最后一层隐状态尺寸**全程恒定不变**（例如 ViT 每层激活固定为 $197 \times 768 \times 2\text{ B} \approx 302.6\text{ KB}$，比 $25\text{ KB}$ JPEG 原图大 $12\times$！）。因此对现代视觉/多模态网络，直接裸切原始层几乎永远亏本，**必须引入人为训练的微瓶颈层（Bottleneck Injection）**。

### 2.3 端到端切分延迟与能耗手算算例

设某工业相机终端（算力较弱，跑完整分类网络需 $120\text{ ms}$、功耗 $3.0\text{ W}$；射频发射功率 $P_{\text{tx}} = 1.5\text{ W}$）连接车间边缘服务器（跑完整网络仅需 $6\text{ ms}$，局域网 $T_{\text{RTT}} = 4\text{ ms}$），对比两种上行无线带宽（弱网 $R_1 = 4\text{ Mbps} = 500\text{ KB/s}$ vs 良好 Wi-Fi $R_2 = 40\text{ Mbps} = 5000\text{ KB/s}$）下的三种方案（设在瓶颈层 $k^*$ 切分时，终端前段耗时 $22\text{ ms}$、边缘后段耗时 $5\text{ ms}$，经 INT8 + 熵编码后瓶颈特征仅 $D_{k^*} = 6\text{ KB}$，而 JPEG 压缩原图为 $D_0 = 30\text{ KB}$）：

| 方案 | 弱网 $R_1 = 4\text{ Mbps}$ 下总延迟 | 弱网下终端单帧能耗 | 良网 $R_2 = 40\text{ Mbps}$ 下总延迟 | 最优决策变化 |
| --- | ---: | ---: | ---: | --- |
| **全本地（$k=L$）** | $120.0\text{ ms}$ | $3.0\text{ W} \times 0.12\text{ s} = 360\text{ mJ}$ | $120.0\text{ ms}$ | 仅断网兜底使用 |
| **原图卸载（$k=0$）** | $0 + \frac{30}{500}\text{s} + 4 + 6 = 70.0\text{ ms}$ | $1.5\text{ W} \times 0.06\text{ s} = 90\text{ mJ}$ | $0 + \frac{30}{5000}\text{s} + 4 + 6 = \mathbf{16.0\text{ ms}}$ | **高带宽下原图直传最快**！ |
| **瓶颈切分（$k=k^*$）** | $22 + \frac{6}{500}\text{s} + 4 + 5 = \mathbf{43.0\text{ ms}}$ | $3.0\times 0.022 + 1.5\times 0.012 = \mathbf{84\text{ mJ}}$ | $22 + \frac{6}{5000}\text{s} + 4 + 5 = 32.2\text{ ms}$ | **弱网下切分提速 $38.6\%$ 且省电** |

**算例揭示的关键规律**：当无线带宽充裕（$40\text{ Mbps}$）且输入本身有成熟硬件编码器（如 H.264/JPEG 硬件 ISP）时，终端花 $22\text{ ms}$ 跑浅层卷积反而比直接传 $30\text{ KB}$ JPEG 图更慢（$32.2\text{ ms}$ vs $16.0\text{ ms}$）！只有当**上行带宽受限**或**引入瓶颈压缩与浅层早退**时，分割计算才有正向工程收益。

---

## 3. 瓶颈注入（Bottleneck Injection）与水平-垂直联合早退（SPINN）

为了克服现代网络浅层特征比原图还大的致命伤，主流工程方案结合了两项架构改造：

1. **有监督/知识蒸馏瓶颈编码器（Matsubara et al., 2023）[5]**：替换原网络前几层为极窄通道的编码-解码瓶颈对（例如将 $56 \times 56 \times 256$ 投影压缩为 $14 \times 14 \times 12$ 并做 INT8 量化，体积从 $1.6\text{ MB}$ 压至 **$2.35\text{ KB}$**），冻结边缘侧深层主干，仅用教师特征蒸馏（Head Network Distillation）训练终端侧轻量化头部，既免去全网重训，又造出比 JPEG 小一个数量级的可微语义瓶颈。
2. **分割计算 + 早退（Early Exit）协同：SPINN（MobiCom 2020）[3]**：
   - 在产线缺陷检测或安防监控中，**$80\%\text{–}95\%$ 的日常样本都是极易判别的正常背景/合格品**，只有少数疑难边界样本才需要跑完深层网络[3, 4]。
   - SPINN 在终端侧与边缘侧沿深度方向挂载多个轻量分类退出头（Exit Branches）。当终端在第 $m$ 层早退头算出的最大预测置信度 $\max_c \hat{p}_m(c \mid x) \ge \eta$（或归一化香农熵 $H(\hat{p}_m) \le \eta_H$）时，**直接在终端本地输出结果并终止推理，网络传输量为 $0$**；只有低置信度难例才把切分点特征发往边缘继续执行深层推理；甚至在边缘网络临时闪断时，终端可退化用最后一个本地早退头给出保底降级预测，避免系统完全失明[3]。

---

## 4. 中间特征隐私反演风险与真实失效边界

1. **“不传原图等于保护隐私”是严重误区（特征反演攻击）**：Dosovitskiy 与 Brox[6] 证明，拿到 CNN 前几层甚至中层特征张量 $z_k$ 的不可信边缘节点，只需训练一个对称反卷积反演网络 $\min_\psi \| x - D_\psi(z_k) \|_2^2$，就能清晰还原出人脸五官、车牌或室内布局。防御不能靠主观隐蔽，必须显式引入**可学习校准噪声（如 Shredder[7]，在保持下游任务交叉熵不变的前提下最大化注入噪声互信息熵）**或通过对抗训练剥离身份敏感子空间特征。
2. **忽略硬件图像/视频硬编解码器的不公平对比**：大量学术论文拿“未压缩裸 RGB 浮点张量”当云端卸载基线，从而夸大分割计算的带宽优势。真实物联网摄像头自带零 CPU 占用的硬件 H.264/H.265/JPEG 编码器，工程立项做分割计算前，**必须以“硬件 JPEG/H.265 压缩流直传边缘”作为真实对比基线**。
3. **单请求下边缘 GPU 状态切换与碎片开销**：如果成百上千台终端因各自无线信道信噪比不同，分别选择在第 $3$ 层、第 $7$ 层、第 $12$ 层动态切分，边缘服务器端就很难把这些形态各异的中间张量拼成规整的 Batch 做高吞吐推理，导致服务端吞吐下降——工程上通常只预设 **2–3 个离散标准切分点（加上全本地/全边缘两档）** 以保证边缘端动态批处理效率。

## 参考文献

[1] Y. Kang, J. Hauswald, C. Gao, A. Rovinski, T. Mudge, J. Mars, and L. Tang, "Neurosurgeon: Collaborative Intelligence Between the Cloud and Mobile Edge," in *Proceedings of the Twenty-Second International Conference on Architectural Support for Programming Languages and Operating Systems (ASPLOS)*, pp. 615–629, 2017.

[2] C. Hu, W. Bao, D. Wang, and F. Liu, "Dynamic Adaptive DNN Surgery for Inference Acceleration on the Edge," in *IEEE INFOCOM 2019 - IEEE Conference on Computer Communications*, pp. 1423–1431, 2019.

[3] S. Laskaridis, S. I. Venieris, M. Almeida, I. Leontiadis, and N. D. Lane, "SPINN: Synergistic Progressive Inference of Neural Networks over Device and Cloud," in *Proceedings of the 26th Annual International Conference on Mobile Computing and Networking (MobiCom)*, 2020.

[4] S. Teerapittayanon, B. McDanel, and H. T. Kung, "BranchyNet: Fast Inference via Early Exiting from Deep Neural Networks," in *23rd International Conference on Pattern Recognition (ICPR)*, pp. 2464–2469, 2016.

[5] Y. Matsubara, M. Levorato, and F. Restuccia, "Split Computing and Early Exiting for Deep Learning Applications: Survey and Research Challenges," *ACM Computing Surveys*, vol. 55, no. 5, pp. 1–30, 2023.

[6] A. Dosovitskiy and T. Brox, "Inverting Visual Representations with Convolutional Networks," in *Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition (CVPR)*, pp. 4829–4837, 2016.

[7] F. Mireshghallah, M. Taram, P. Ramrakhyani, A. Jalali, D. Tullsen, and H. Esmaeilzadeh, "Shredder: Learning Noise Distributions to Protect Inference Privacy," in *Proceedings of the Twenty-Fifth International Conference on Architectural Support for Programming Languages and Operating Systems (ASPLOS)*, pp. 3–18, 2020.
