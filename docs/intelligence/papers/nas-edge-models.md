---
schema_version: '1.0'
id: nas-edge-models
title: NAS 自动化边缘模型设计：让机器设计机器
layer: 5
content_type: technical_analysis
difficulty: advanced
reading_time: 26
prerequisites:
  - model-compression-edge
  - one-shot-nas-edge
  - knowledge-distillation-edge
tags:
- NAS
- 硬件感知
- Once-for-All
- MCUNet
- MobileNet
- EfficientNet
- DARTS
---
# NAS 自动化边缘模型设计：让机器设计机器

物联网边缘硬件高度碎片化：从拥有脉动阵列 NPU 的旗舰手机、带共享 LPDDR 的 Jetson 边缘盒，到仅有 $256\text{ KB}$ SRAM 的 Cortex-M 微控制器，**不存在一个能在所有硬件上同时处于精度-延迟帕累托最优的通用网络结构**。神经架构搜索（Neural Architecture Search, NAS）把原本靠研究员手工试凑的层数、通道宽度、卷积核尺寸、扩展比与注意力开关编码为离散搜索空间，把目标硬件的真实延迟、峰值 SRAM 和 Flash 上限直接写入优化目标，自动生成贴合具体芯片特性的边缘模型。

---

## 1 真实痛点：为什么“更低 FLOPs”在边缘板上经常“跑得更慢”？

早期轻量模型设计习惯把乘累加次数（MACs / FLOPs）当作推理速度的唯一标尺。然而硬件真实耗时由 $\mathrm{Time} \approx \max\big(\frac{\text{OPs}}{\text{Peak Compute}},\; \frac{\text{Bytes}}{\text{Memory Bandwidth}}\big) + T_{\text{launch}}$ 决定。以分辨率 $112 \times 112$、输入输出均为 $64$ 通道的两种 $3 \times 3$ 算子（INT8 激活与权重，单字节）做一次算术强度（Arithmetic Intensity, $\text{MACs/Byte}$）手算对比：

1. **标准稠密 $3 \times 3$ 卷积**：
    - 计算量：$\mathrm{MAC}_{\text{std}} = 112 \times 112 \times 64 \times 64 \times 9 = 462{,}422{,}016 \approx 462.4\text{ M}$；
    - 最小片外访存（读输入 + 读权重 + 写输出）：$(112^2 \times 64) + (64 \times 64 \times 9) + (112^2 \times 64) = 802{,}816 + 36{,}864 + 802{,}816 = 1{,}642{,}496\text{ B} \approx 1.64\text{ MB}$；
    - **算术强度**：$462.4\text{ M} / 1.64\text{ MB} \approx \mathbf{281.5\text{ MACs/Byte}}$（典型计算受限 Compute-bound，可喂饱 GPU Tensor Core 与脉动阵列 NPU）。

2. **$3 \times 3$ 深度卷积（Depthwise Conv）**：
    - 计算量：$\mathrm{MAC}_{\text{dw}} = 112 \times 112 \times 64 \times 9 = 7{,}225{,}344 \approx 7.23\text{ M}$（纸面计算量骤降 $64\times$！）；
    - 最小片外访存：输入输出特征图一个字节都没少，仍需 $802{,}816 + 576 + 802{,}816 = 1{,}606{,}208\text{ B} \approx 1.61\text{ MB}$；
    - **算术强度**：$7.23\text{ M} / 1.61\text{ MB} \approx \mathbf{4.50\text{ MACs/Byte}}$（暴跌 $62.5$ 倍，彻底沦为访存受限 Memory-bound，计算阵列绝大部分时钟周期都在空转等数据）。

这直接解释了 EfficientNetV2（Tan & Le, ICML 2021 [11]）与 EdgeTPU 搜索的核心发现：**在浅层高分辨率 Stage，把 MBConv（$1\times 1$ 扩展 + $3\times 3$ DW）换成 FLOPs 更高的 Fused-MBConv（单层常规 $3\times 3$ 卷积），不仅砍掉了中间高维扩展特征图的双倍读写，还能吃满加速器并行度，在 EdgeTPU 与边缘 GPU 上实测反而快 $1.5\text{--}3\times$**。因此，脱离目标硬件实测延迟做纯 FLOPs 优化必然踩空。

---

## 2 从手工原语到边缘搜索空间

现代边缘 NAS 并非在毫无结构的随机连线图里盲搜，而是站在手工高效视觉网络提炼出的算子原语之上做细粒度组合：

| 模型里程碑 | 出处 | 参数量 | MACs | ImageNet Top-1 | 贡献给 NAS 搜索空间的底层原语 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **ResNet-50** | CVPR 2016 | $25.6\text{ M}$ | $4.1\text{ G}$ | $76.1\%$ | 瓶颈残差连接（Bottleneck Residual）消除深网退化 |
| **MobileNetV1** | Howard et al., 2017 [1] | $4.2\text{ M}$ | $569\text{ M}$ | $70.6\%$ | 深度可分离卷积（$3\times 3$ DW + $1\times 1$ PW），计算量降为约 $\frac{1}{N} + \frac{1}{K^2} \approx \frac{1}{8}\text{--}\frac{1}{9}$ |
| **MobileNetV2** | CVPR 2018 [2] | $3.4\text{ M}$ | $300\text{ M}$ | $72.0\%$ | **倒残差块（MBConv，窄 $\to$ 宽 $\to$ 窄）+ 线性瓶颈**（压缩回低维后不接非线性 ReLU6，防止低维流形坍缩） |
| **MobileNetV3-Large** | ICCV 2019 [3] | $5.4\text{ M}$ | $219\text{ M}$ | $75.2\%$ | 平台感知 NAS + NetAdapt 逐层削通道 + **SE 通道注意力** + 定点友好的 $\text{h-swish}(x) = x \frac{\mathrm{ReLU6}(x+3)}{6}$ |
| **EfficientNet-B0** | ICML 2019 [4] | $5.3\text{ M}$ | $390\text{ M}$ | $77.1\%$ | 多目标 NAS 基网 + **复合缩放律**（深度 $d=\alpha^\phi$、宽度 $w=\beta^\phi$、分辨率 $r=\gamma^\phi$，约束 $\alpha \cdot \beta^2 \cdot \gamma^2 \approx 2$） |
| **EfficientNetV2-S** | ICML 2021 [11] | $21.5\text{ M}$ | $8.4\text{ G}$ | $83.9\%$ | 浅层引入 **Fused-MBConv** 与深层 MBConv 混合搜索空间 |

在一个典型的移动端分层（Factorized Hierarchical）搜索空间中，网络被划分为 $5\text{--}7$ 个顺序 Stage，每个 Stage 独立决策块类型（MBConv / Fused-MBConv）、层数 $d \in \{1,2,3,4\}$、卷积核大小 $k \in \{3,5,7\}$、扩展比 $e \in \{1,3,4,6\}$、输出通道数以及是否挂载 SE 模块，总候选架构规模通常在 $10^{13}\text{--}10^{20}$ 之间。

---

## 3 硬件感知 NAS：延迟约束目标函数与 LUT 累加模型

### 3.1 带硬件延迟约束的多目标奖励函数（MnasNet / FBNet）

把精度 $\mathrm{Acc}(\alpha)$ 与目标板实测延迟 $\mathrm{LAT}(\alpha)$（目标上限为 $T_{\text{target}}$）融合成单标量优化目标时，MnasNet（Tan et al., CVPR 2019 [5]）提出了乘性幂律奖励函数，取代生硬的阶跃截断：

$$\max_{\alpha} \; J(\alpha) = \mathrm{Acc}(\alpha) \cdot \left[\frac{\mathrm{LAT}(\alpha)}{T_{\text{target}}}\right]^{w}$$

**指数权重 $w < 0$ 的物理标定**：假设在帕累托前沿附近经验观察到“模型延迟每翻一倍（$2\times$），Top-1 准确率大约能提升 $5\%$（相对增益 $\approx 1.05$）”，为使翻倍延迟前后的综合得分持平，应满足 $1.05 \times 2^w = 1 \implies w = -\frac{\ln 1.05}{\ln 2} \approx -0.07$。
- 若采用全局常数 $w = -0.07$（MnasNet 软帕累托策略），算法可在 $T_{\text{target}}$ 附近平滑权衡快慢；
- 若业务对实时性有硬 SLA（例如自动驾驶/工业视觉硬上限 $T_{\text{target}} = 75\text{ ms}$），则采用分段指数（TuNAS / MobileNetV3 [3]）：

    $$w = \begin{cases} -0.07 & \text{if } \mathrm{LAT}(\alpha) \le T_{\text{target}} \\ -0.50 \text{ (或 } -1.0\text{)} & \text{if } \mathrm{LAT}(\alpha) > T_{\text{target}} \end{cases}$$

#### 最小手算算例：软硬指数 $w$ 如何筛选候选架构

设目标手机（Google Pixel 1 CPU 单核）延迟预算 $T_{\text{target}} = 75\text{ ms}$，采用上述分段权重（未超时 $w=-0.07$，超时严惩 $w=-0.50$），评估三个候选子网：
1. **轻量候选 $\alpha_1$**（$\mathrm{Acc} = 74.0\%,\; \mathrm{LAT} = 60\text{ ms} \le 75\text{ ms}$）：

    $$J(\alpha_1) = 0.740 \times \left(\frac{60}{75}\right)^{-0.07} = 0.740 \times (0.80)^{-0.07} = 0.740 \times 1.0157 = \mathbf{0.7516}$$

2. **微超候选 $\alpha_2$**（$\mathrm{Acc} = 75.2\%,\; \mathrm{LAT} = 78\text{ ms} > 75\text{ ms}$）：
    - 在软约束（全程 $w=-0.07$）下：$J_{\text{soft}}(\alpha_2) = 0.752 \times (78/75)^{-0.07} = 0.752 \times 0.9973 = \mathbf{0.7500}$（与 $\alpha_1$ 几乎并列，MnasNet-A1 实测即落在 $78\text{ ms}$ 取得 $75.2\%$ Top-1，比同延迟 MobileNetV2 快 $1.8\times$ [5]）；
    - 在硬惩罚（超时 $w=-0.50$）下：$J_{\text{hard}}(\alpha_2) = 0.752 \times (78/75)^{-0.50} = 0.752 \times 0.9806 = 0.7374 < J(\alpha_1)$，自动退让给合规的 $\alpha_1$。
3. **重型超时候选 $\alpha_3$**（$\mathrm{Acc} = 77.0\%,\; \mathrm{LAT} = 135\text{ ms} > 75\text{ ms}$）：

    $$J_{\text{hard}}(\alpha_3) = 0.770 \times \left(\frac{135}{75}\right)^{-0.50} = 0.770 \times (1.80)^{-0.50} = 0.770 \times 0.7454 = \mathbf{0.5739}$$

    即便精度高出 $3$ 个百分点，综合得分也直接垫底出局。

### 3.2 延迟查找表（LUT）逐层线性累加模型 vs 真机在环测量

MnasNet 将采样的约 $8{,}000$ 个模型逐一编译部署到手机集群上跑真机延迟（Hardware-in-the-loop），搜索耗时高达约 $40{,}000$ GPU-hours。为了在单机上把延迟评估从“秒级上板”压到“微秒级查表”，FBNet（Wu et al., CVPR 2019 [13]）与 Once-for-All [6] 利用**串行分层架构在单流推理（Batch=1）下各层耗时近似可加**的物理特性，建立算子级延迟查找表（Lookup Table, LUT）：

$$\widehat{\mathrm{LAT}}(\alpha) = \tau_{\text{stem}} + \sum_{l=1}^{L} \mathrm{LUT}\!\left(H_l, W_l, C_{\text{in},l}, C_{\text{out},l},\; o_l\right) + \tau_{\text{head}}$$

假设网络共 $L = 22$ 个可搜层，每层有 $|\mathcal{O}| = 9$ 种候选块配置：完整搜索空间有 $9^{22} \approx 9.8 \times 10^{20}$ 种网络，但构建整张 LUT **只需在目标开发板上实际测量 $22 \times 9 = 198$ 个单层算子耗时**（采集含预热 50 次后的中位数耗时，总计不到 3 分钟）！在可微硬件感知 NAS（FBNet）中，第 $l$ 层按 Gumbel-Softmax 概率 $g_{l,o} = \frac{\exp((\alpha_{l,o} + \epsilon_o)/\tau)}{\sum_{o'} \exp((\alpha_{l,o'} + \epsilon_{o'})/\tau)}$ 采样时，整网期望延迟：

$$\mathbb{E}[\mathrm{LAT}(\alpha)] = \sum_{l=1}^{L} \sum_{o \in \mathcal{O}} g_{l,o}(\alpha) \cdot \mathrm{LUT}(l, o)$$

对架构参数 $\alpha_{l,o}$ 处处光滑可导，可直接与分类交叉熵联立做随机梯度下降。

---

## 4 四代搜索范式演进与端侧极端落地

从算力成本与跨硬件复用能力来看，边缘 NAS 经历了四次关键迭代（其中可微松弛与权重共享单次训练的底层数学细节分别在专篇 [differentiable-nas-darts](differentiable-nas-darts.md) 与 [one-shot-nas-edge](one-shot-nas-edge.md) 中完整推导）：

| 搜索代际 | 代表框架 | 搜索成本量级 | 延迟/内存获取方式 | 换一块新边缘芯片时的重搜代价 |
| :--- | :--- | :--- | :--- | :--- |
| **黑盒独立训练（RL/进化）** | NASNet [10], MnasNet [5] | $1{,}800\text{--}3{,}000$ GPU-days | 真机集群逐网实测 | 极高（必须重新训数千个候选子网） |
| **连续可微超网** | DARTS [9], FBNet [13], ProxylessNAS | $1\text{--}9$ GPU-days | 算子级 LUT 期望延迟 | 中等（每换一个硬件延迟预算需重跑一遍超网搜索 + 从头训导出子网） |
| **一次训练多端特化** | Once-for-All (OFA) [6] | 超网仅训 $1$ 次（约 $50$ GPU-days），单端进化搜索 $<1$ CPU-hour | 离线 LUT + MLP 精度预测器 | **极低**（新硬件仅需几分钟测完 200 条 LUT，抽出的子网共享权重免重训直接部署） |
| **软硬协同 / 在板极小内存搜索** | MCUNet [7][8], NanoNAS | 数 GPU-days（MCUNet）或 **单板 CPU $<4$ 小时**（NanoNAS） | 解析式峰值 SRAM / Flash 硬门禁 + 编译器协同 | 面向 $20\text{--}512\text{ KB}$ SRAM MCU，见 [hardware-aware-nas-embedded-devices](hardware-aware-nas-embedded-devices.md) |

### 软硬协同极限案例：MCUNet（TinyNAS + TinyEngine）

在仅有 $320\text{ KB}$ SRAM、$1\text{ MB}$ Flash 的 STM32F746 上，如果继续使用现成的 TFLite Micro 解释器，哪怕模型架构搜得再好，解释器本身的运行时结构体与未裁剪算子表也会白白吃掉数十 KB 内存。MCUNet（Lin et al., NeurIPS 2020 [7]）把搜索空间外扩至“**神经网络拓扑 + 推理代码生成器**”联合优化：
- **TinyNAS** 第一步先在随机采样的子空间上统计满足目标 SRAM 与 Flash 硬上限的网络 FLOPs 累积分布函数（CDF），选出高密度可行域作为搜索空间；第二步在此空间训练 One-Shot 超网并进化搜索；
- **TinyEngine** 抛弃通用运行时解释器，只针对搜出的那一个网络拓扑**静态生成纯 C 算子代码**（编译期写死循环边界、按 $3\times 3$ 卷积核原地寄存器复用减少内存读写），使运行时内存开销比 TFLite Micro 降低 $2.7\times\text{--}4.8\times$，在 STM32F746 上首次将 MCU 级 ImageNet Top-1 准确率推上 **$70.7\%$**（同内存预算下比 MobileNetV2 + TFLite Micro 高出 $+13.2\text{ pp}$），在 STM32F412（$256\text{ KB}$ SRAM）上 Visual Wake Words 准确率达 **$88.1\%$**。

---

## 5 失效边界与工程代价

1. **LUT 线性可加性在跨层融合编译器下失效**：公式 $\widehat{\mathrm{LAT}} = \sum_l \mathrm{LUT}(l, o_l)$ 隐含假设各层独立读写片外内存、无跨层融合。但在 TensorRT、Core ML 或 TVM 中，编译器会自动将相邻的小算子做水平/垂直层间融合（Layer Fusion），并做全局内存布局转换（NCHW $\leftrightarrow$ NC/32HW32）。单层孤立微基准测出的 LUT 累加值与整网融合后的真实端到端延迟可能出现 $15\%\text{--}35\%$ 的排序倒挂；面向重度图优化的 NPU，应改用**块级（Block/Subgraph-level）LUT** 或在整网采样数据上训练图神经网络（GNN）延迟预测器（如 nn-Meter）。
2. **NPU 通道对齐的“阶梯延迟平台”**：边缘 NPU 的 MAC 阵列通常按 $16 \times 16$ 或 $32 \times 32$ 通道并行块调度。通道数从 $64$ 减到 $33$ 时，MACs 看似减了近一半，硬件仍需分配 $2$ 个 $32$-通道周期，实测延迟与 $64$ 通道**完全相同**！如果搜索空间允许非对齐的任意通道数（如按 $8$ 递增而非按 $16/32$ 递增），或者用平滑 FLOPs 代替实测 LUT，搜出的结构会卡在硬件利用率谷底。
3. **浮点搜索与 INT8 部署的瓶颈错位**：在 FP32/FP16 下搜出的大批 SE 通道注意力（含全局平均池化 + Sigmoid 逐通道广播乘法）与 h-swish 激活，在部分仅加速标准 $3\times 3 / 1\times 1$ INT8 卷积的嵌入式 NPU 上会触发回退 ARM CPU 核执行，插入两次 DMA 内存搬运后反比纯 ReLU 慢一倍。**边缘搜索空间的候选算子集必须在立项第一天与目标板 NPU 支持算子白名单取交集**。

---

## 参考文献

[1] A. G. Howard, M. Zhu, B. Chen, D. Kalenichenko, W. Wang, T. Weyand, M. Andreetto, and H. Adam, "MobileNets: Efficient Convolutional Neural Networks for Mobile Vision Applications," 2017. arXiv:1704.04861.

[2] M. Sandler, A. Howard, M. Zhu, A. Zhmoginov, and L.-C. Chen, "MobileNetV2: Inverted Residuals and Linear Bottlenecks," in *Proc. IEEE/CVF CVPR*, 2018, pp. 4510–4520. DOI: 10.1109/CVPR.2018.00474.

[3] A. Howard, M. Sandler, G. Chu, L.-C. Chen, B. Chen, M. Tan, W. Wang, Y. Zhu, R. Pang, V. Vasudevan, Q. V. Le, and H. Adam, "Searching for MobileNetV3," in *Proc. IEEE/CVF ICCV*, 2019, pp. 1314–1324. DOI: 10.1109/ICCV.2019.00140.

[4] M. Tan and Q. V. Le, "EfficientNet: Rethinking Model Scaling for Convolutional Neural Networks," in *Proc. ICML*, 2019, pp. 6105–6114. arXiv:1905.11946.

[5] M. Tan, B. Chen, R. Pang, V. Vasudevan, M. Sandler, A. Howard, and Q. V. Le, "MnasNet: Platform-Aware Neural Architecture Search for Mobile," in *Proc. IEEE/CVF CVPR*, 2019, pp. 2820–2828. DOI: 10.1109/CVPR.2019.00293.

[6] H. Cai, C. Gan, T. Wang, Z. Zhang, and S. Han, "Once-for-All: Train One Network and Specialize it for Efficient Deployment," in *Proc. ICLR*, 2020. arXiv:1908.09791.

[7] J. Lin, W.-M. Chen, Y. Lin, J. Cohn, C. Gan, and S. Han, "MCUNet: Tiny Deep Learning on IoT Devices," in *Proc. NeurIPS*, vol. 33, 2020, pp. 11711–11722. arXiv:2007.10319.

[8] J. Lin, W.-M. Chen, H. Cai, C. Gan, and S. Han, "MCUNetV2: Memory-Efficient Patch-based Inference for Tiny Deep Learning," in *Proc. NeurIPS*, vol. 34, 2021, pp. 2346–2358. arXiv:2110.15352.

[9] H. Liu, K. Simonyan, and Y. Yang, "DARTS: Differentiable Architecture Search," in *Proc. ICLR*, 2019. arXiv:1806.09055.

[10] B. Zoph, V. Vasudevan, J. Shlens, and Q. V. Le, "Learning Transferable Architectures for Scalable Image Recognition," in *Proc. IEEE/CVF CVPR*, 2018, pp. 8697–8710. DOI: 10.1109/CVPR.2018.00907.

[11] M. Tan and Q. V. Le, "EfficientNetV2: Smaller Models and Faster Training," in *Proc. ICML*, 2021, pp. 10096–10106. arXiv:2104.00298.

[12] M. Lin, P. Wang, Z. Sun, H. Chen, X. Sun, Q. Qian, H. Li, and R. Jin, "Zen-NAS: A Zero-Shot NAS for High-Performance Image Recognition," in *Proc. IEEE/CVF ICCV*, 2021, pp. 347–356. DOI: 10.1109/ICCV48922.2021.00041.

[13] B. Wu, X. Dai, P. Zhang, Y. Wang, F. Sun, Y. Wu, Y. Tian, P. Vajda, Y. Jia, and K. Keutzer, "FBNet: Hardware-Aware Efficient ConvNet Design via Differentiable Neural Architecture Search," in *Proc. IEEE/CVF CVPR*, 2019, pp. 10734–10742. DOI: 10.1109/CVPR.2019.01099.
