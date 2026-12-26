---
schema_version: '1.0'
id: cross-domain-iiot-intrusion-detection
title: 轻量级 IIoT 入侵检测模型的跨域泛化失败
layer: 6
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - intrusion-detection-edge
  - ics-protocol-security
  - federated-learning-iot
tags:
  - IIoT
  - Intrusion Detection
  - Cross-Domain Generalization
  - Lightweight ML
  - 安全评估
target_paper:
  title: "Cross-Domain Generalization Failure in Lightweight Intrusion Detection Models for IIoT Networks"
  authors:
    - MD Azizul Hakim
    - Md Shihab Uddin
    - Talha Ibne Anis
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2607.00553v1
---
# 轻量级 IIoT 入侵检测模型的跨域泛化失败

工业物联网（Industrial IoT, IIoT）边缘网关与可编程逻辑控制器（PLC）旁路探针的内存通常只有数百 KB 至数十 MB，迫使安全研究大量采用浅层决策树、微型多层感知机（MLP）等轻量级模型做入侵检测（IDS）。在公开发表的论文中，这类轻量级模型在同一数据集的随机切分测试集上普遍报告 $F_1 > 0.97$ 的近乎完美成绩。

Hakim 等人（2026, `arXiv:2607.00553`）[1]通过严格的跨网络零样本迁移实验戳破了这一假象：**在源域内取得 $F_1 \approx 0.97$ 的四类主流轻量级 IDS 模型，不经重训练直接部署到另外两个真实/仿真工业网络时，自然流量分布下的攻击类 $F_1$ 暴跌至 $0.09\text{--}0.28$**。论文系统拆解了泛化崩溃背后的端口特征捷径（Shortcut Learning）、流导出工具字段缺失与测试集类别均衡采样失真三大根因。

---

## 1. 现实痛点：为什么单数据集高分不等于可部署？

在工业现场，安全厂商通常在自有实验床或公开基准集（如 **Edge-IIoTset** [2]）上训练好轻量级模型，固化进边缘网关固件后发往不同水厂、变电站或离散制造产线。源网络与目标网络之间必然存在三类结构性差异：

1. **网络拓扑与服务端口重排**：实验床可能把 MQTT Broker 或自定义工控管理服务开在特定注册端口段，而目标产线使用完全不同的子网划分、端口映射与轮询周期；
2. **流采集管道（Flow Exporter）异构**：源域可能用 Zeek 或 CICFlowMeter 提取完整包头特征，目标现场交换机旁路可能运行 Argus 或硬件 NetFlow 探针，部分传输层标志位格式不同甚至缺失；
3. **攻击先验比例悬殊**：公开数据集为方便训练常人为放大攻击流量占比（接近 $50\%$），而真实运营产线中恶意流量占比往往低于 $10\%$ 甚至 $0.1\%$。

如果模型学到的是“实验床特定端口号 = 攻击”，而不是攻击行为本身的协议异常，一旦跨厂部署就会立即失明或误报洪泛。

---

## 2. 跨数据集特征对齐与轻量级模型架构

为在不重新训练的前提下把同一模型直接放到三个结构迥异的 IIoT 数据集上测试，作者将源域 **Edge-IIoTset** [2] 与两个目标域 **Gotham** [4]、**WUSTL-IIoT-2021** [3] 投影到一套统一的 **16 维二值/独热公共特征空间（16-Dimensional Harmonized Schema）**。

### 2.1 输入 → 16 维公共特征映射 → 输出

每条双向网络流记录被编码为定长二值向量 $x \in \{0, 1\}^{16}$：

```text
原始流记录 (SrcPort, DstPort, Proto, TCP_Flags)
   │
   ├─► [x_0 .. x_3]  协议独热编码 (4 维):
   │     TCP | UDP | ICMP | OTHER (承载 GRE/ESP/未解析协议号)
   │
   ├─► [x_4 .. x_7]  源端口区间分桶 (4 维):
   │     none | Well-known (<1024) | Registered (1024-49151) | Dynamic (>=49152)
   │
   ├─► [x_8 .. x_11] 目的端口区间分桶 (4 维):
   │     none | Well-known (<1024) | Registered (1024-49151) | Dynamic (>=49152)
   │
   └─► [x_12 .. x_15] TCP 控制标志位指示 (4 维):
         关键 TCP Flag 位指示（注：WUSTL-IIoT-2021 因 Argus 导出未暴露该字段，4 维全置 0）
   │
   ▼
轻量级分类器 f_θ(x) ──► 攻击类后验概率 p̂ = P(y = 1 | x) ∈ [0, 1] ──► 阈值判决 ŷ ∈ {0, 1}
```

值得特别注意两个工程细节：
- **端口粗化分桶的初衷**：如果直接把原始 16 位整数端口号（$0\text{--}65535$）喂给模型，模型极易死记硬背训练集中某台靶机的固定端口。作者特意按 IANA 标准将源/目的端口粗化为 4 个语义桶，检验“粗粒度端口抽象能否消除捷径过拟合”。
- **采集器静默填零的现实冲击**：`WUSTL-IIoT-2021` 使用 Argus 流导出器，其公开特征表未保留细粒度 TCP 标志位，导致后 4 维在推理时恒为 `(0, 0, 0, 0)`。这恰恰复现了工业现场不同探针固件字段不一致的真实困境。

### 2.2 四类受测轻量级架构

所有模型均严格限制参数规模与算力开销以适配边缘网关，在 **Edge-IIoTset** 训练集上完成单源训练：
- **`DecisionTree`**：深度受限的CART决策树，推理仅需十余次标量比较，内存占用 $< 10\text{ KB}$；
- **`SmallMLP`**：浅层全连接网络，面向扁平表格向量；
- **`Small1DCNN`**：在 16 维特征序列上做局部一维卷积与池化；
- **`SmallLSTM`**：轻量循环单元，测试序列归纳偏置在跨网络迁移时是否有额外增益。

---

## 3. 跨域评测矩阵与泛化崩溃数据

作者在原文 Section 5.1 与 Table 3 中对比了四类模型在**源域内（Edge-IIoTset 测试集）**与**零样本跨域（Gotham 与 WUSTL-IIoT-2021）**下的攻击类 $F_1$ 分数，并同时汇报了人工 1:1 **均衡分布（Balanced）**与目标网络原始**自然分布（Natural Distribution）**两套口径[1]。

| 模型架构 | Edge-IIoTset（源域内 $F_1$） | Gotham 均衡分布（均值 $\pm$ 标准差） | Gotham 自然分布（攻击占 $10.6\%$） | WUSTL-IIoT-2021 均衡分布 | WUSTL-IIoT-2021 自然分布（攻击占 $7.3\%$） |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`DecisionTree`** | $0.971\text{--}0.972$ | $0.179 \pm 0.011$ | $0.180$ | $0.530$ | $0.134$ |
| **`SmallMLP`** | $0.971\text{--}0.972$ | $0.252 \pm 0.020$ | $0.250$ | $0.39\text{--}0.53$ 区间 | $0.100$ |
| **`Small1DCNN`** | $0.971\text{--}0.972$ | $0.277 \pm 0.106$ | $0.190$ | $0.39\text{--}0.53$ 区间 | $0.100$ |
| **`SmallLSTM`** | $0.971\text{--}0.972$ | $0.254 \pm 0.021$ | $0.275$ | $0.39\text{--}0.53$ 区间 | $0.093$ |

从这组对照数据可以直接读出三条硬结论：
1. **域内指标完全丧失区分度**：四个结构迥异的模型在 Edge-IIoTset 测试集上精度超过 $0.99$、召回率超过 $0.95$，$F_1$ 挤在 $0.971\text{--}0.972$ 的极窄区间内，给人“随便选哪个轻量模型都能上线”的错觉；
2. **零样本跨域全线崩盘**：一旦切到未见过的工业拓扑，自然分布下 Gotham 最高 $F_1$ 仅剩 $0.275$（`SmallLSTM`），WUSTL-IIoT-2021 更是跌到 $0.093\text{--}0.134$，完全丧失工程可用性；
3. **评测协议反转了难度排序**：如果只看 1:1 均衡采样测试集，WUSTL-IIoT-2021（$F_1$ 达 $0.39\text{--}0.53$）看起来比 Gotham（$0.18\text{--}0.28$）容易迁移得多；但放回真实自然分布，WUSTL-IIoT-2021（$0.09\text{--}0.13$）反而比 Gotham（$0.18\text{--}0.28$）崩得更彻底！

---

## 4. 最小手算算例：为什么“均衡测试集”会严重扭曲甚至反转跨域结论？

为什么同一个训练好的模型（灵敏度/召回率 $R = \text{TPR}$ 与误报率 $\alpha = \text{FPR}$ 完全不变），仅仅把测试集的正常/攻击比例从 1:1 换成目标域自然比例，$F_1$ 就会从 $0.53$ 暴跌到 $0.13$ 并反转两个目标域的排名？

设目标域中攻击流量的真实先验占比为 $\pi_t = P(y = 1)$，正常流量占比为 $1 - \pi_t$。分类器在该目标域正常流上的误报率为 $\alpha = P(\hat{y}=1 \mid y=0)$，在攻击流上的召回率为 $R = P(\hat{y}=1 \mid y=1)$。由贝叶斯公式，攻击类的精确率 $\text{Precision}(\pi_t)$ 与 $F_1(\pi_t)$ 为：

$$\text{Precision}(\pi_t) = \frac{\pi_t R}{\pi_t R + (1 - \pi_t)\alpha}, \qquad F_1(\pi_t) = \frac{2 \, \text{Precision}(\pi_t) \cdot R}{\text{Precision}(\pi_t) + R} = \frac{2 \pi_t R}{\pi_t (1 + R) + (1 - \pi_t)\alpha}$$

我们代入一组贴近 `DecisionTree` 在两个目标域行为的具体数值手算一遍：

- **情形 A（迁往 WUSTL-IIoT-2021：高召回但因 TCP Flag 缺失导致高误报）**：设模型在该域的召回率 $R_W = 0.48$，但由于 4 维 TCP 标志位全被置零，大量正常背景连接落入与源域无标志攻击相同的叶节点，导致误报率高达 $\alpha_W = 0.37$。
    - 在 **1:1 均衡测试集（$\pi_{\text{bal}} = 0.50$）** 上：

        $$F_1^{\text{WUSTL}}(0.50) = \frac{2 \times 0.50 \times 0.48}{0.50 \times (1 + 0.48) + 0.50 \times 0.37} = \frac{0.48}{0.74 + 0.185} = \frac{0.48}{0.925} \approx 0.519$$

    - 放回 **WUSTL 自然分布（$\pi_W = 0.073$）**：

        $$\text{Precision}_W(0.073) = \frac{0.073 \times 0.48}{0.073 \times 0.48 + 0.927 \times 0.37} = \frac{0.03504}{0.03504 + 0.34299} \approx 0.0927$$

        $$F_1^{\text{WUSTL}}(0.073) = \frac{2 \times 0.03504}{0.073 \times 1.48 + 0.34299} = \frac{0.07008}{0.45103} \approx 0.155$$

    超过 $90.7\%$ 的告警全是误报，$F_1$ 直接缩水超过三分之二！

- **情形 B（迁往 Gotham：低召回但误报率极低）**：设模型因端口分桶不匹配漏掉了大部分攻击，召回率仅 $R_G = 0.11$，但对正常流量误报也很低 $\alpha_G = 0.015$。
    - 在 **1:1 均衡测试集（$\pi_{\text{bal}} = 0.50$）** 上：

        $$F_1^{\text{Gotham}}(0.50) = \frac{2 \times 0.50 \times 0.11}{0.50 \times 1.11 + 0.50 \times 0.015} = \frac{0.11}{0.5625} \approx 0.196$$

    - 放回 **Gotham 自然分布（$\pi_G = 0.106$）**：

        $$F_1^{\text{Gotham}}(0.106) = \frac{2 \times 0.106 \times 0.11}{0.106 \times 1.11 + 0.894 \times 0.015} = \frac{0.02332}{0.11766 + 0.01341} \approx 0.178$$

对比两组数字：在均衡集上 $0.519 > 0.196$（WUSTL 貌似远好于 Gotham）；一旦回到真实低先验工业流量，高误报率 $\alpha_W$ 被 $(1-\pi_t) = 0.927$ 的正常流量基数急剧放大，结果反转为 $0.155 < 0.178$。这正是论文强调**跨域 IDS 必须在目标网络自然类别分布下报告精确率与 $F_1$** 的数学原因。

---

## 5. 失败根因与消融诊断

### 5.1 粗粒度端口分桶只是“搬移”了捷径，并未消除捷径

通过 SHAP 特征归因与条件分布对比，作者发现源域表现最好的模型把绝大部分决策权重押在了特定的**粗粒度端口桶（Port-Bucket）**上。在源域 Edge-IIoTset 中，某主导端口分类在攻击流中的出现频率比目标域高出**数十倍乃至数百倍**[1]。把精确端口号（如 `1883`、`502`）合并成 `Well-known` / `Registered` / `Dynamic` 四个桶，只是让决策树和 MLP 把捷径从“记住端口号”转移到了“记住端口区间桶组合”，只要目标工厂的服务端口分配策略变化，这条捷径立刻失效。

### 5.2 对抗鲁棒性与跨域泛化能力互不相关

许多安全论文假设“对输入微扰动更鲁棒（Adversarial Robustness）的模型泛化也更好”。作者在特征空间施加对抗扰动测试后证明：**模型抵抗局部对抗扰动的稳健性，与其跨工业网络迁移的 $F_1$ 之间没有正相关关系**[1]。对抗训练平滑的是源域样本邻域内的局部边界，而跨网络迁移面对的是大尺度的协变量分布漂移（Covariate Shift）与概念漂移。

### 5.3 目标域少样本微调（Few-Shot Adaptation）的架构分化

当允许模型接触极小比例的目标域带标签流量做适配更新时，不同轻量级架构的恢复速度差异悬殊：深度神经网络（如 `SmallMLP`、`SmallLSTM`）可通过几步梯度微调快速旋转输出层权重，而轴平行分裂的静态 `DecisionTree` 除非重建子树，否则难以平滑修正旧拓扑规则。

---

## 6. 失效边界与工程落地准则

1. **禁止以单数据集随机切分作为边缘 IDS 准入依据**：验收测试必须采用 Leave-One-Network-Out（留一网络法）跨拓扑评估，且测试集必须保持真实产线的不平衡先验比例（如攻击流占比 $\le 1\%\text{--}10\%$），同时汇报在固定低误报上限（如 $\text{FPR} \le 10^{-3}$）下的召回率。
2. **流采集器字段契约强校验**：如 WUSTL-IIoT-2021 的 TCP Flag 置零所示，边缘推理引擎上线前必须校验探针导出字段的完整性（Schema Contract Check）；若目标交换机硬件不支持某字段，必须回退到不含该字段的子模型，严禁静默填 `0` 送入原模型（填 `0` 会被模型误读为“捕获到无任何 TCP 标志位的畸形扫描包”如 NULL Scan，直接引爆误报！）。
3. **分离拓扑强绑定特征与行为不变量**：在跨厂分发的通用基座模型中剔除 IP、MAC 及端口桶等环境绑定属性，改用协议状态机转换合规性、请求—响应包长比、固定周期抖动（IAT 变异系数）等物理工艺不变量，并在部署首周利用现场影子流量完成本地阈值校准。

---

## 参考文献

[1] M. A. Hakim, M. S. Uddin, and T. I. Anis, "Cross-Domain Generalization Failure in Lightweight Intrusion Detection Models for IIoT Networks," arXiv:2607.00553v1, 2026.
[2] M. A. Ferrag, O. Friha, D. Hamouda, L. Maglaras, and H. Janicke, "Edge-IIoTset: A New Comprehensive Realistic Cyber Security Dataset of IoT and IIoT Applications for Centralized and Federated Learning," *IEEE Access*, vol. 10, pp. 40281–40306, 2022.
[3] M. Zolanvari, M. A. Teixeira, L. Gupta, K. M. Khan, and R. Jain, "WUSTL-IIoT-2021 Dataset for IIoT Cybersecurity Research," Washington University in St. Louis, 2021; see also M. Zolanvari et al., "Machine Learning-Based Network Vulnerability Analysis of Industrial Internet of Things," *IEEE Internet of Things Journal*, vol. 6, no. 4, pp. 6822–6834, 2019.
[4] X. Saez-de-Camara, J. L. Flores, C. Arellano, A. Urbieta, and U. Zurutuza, "Gotham Testbed: A Reproducible IoT Testbed for Security Experiments and Dataset Generation," *IEEE Transactions on Dependable and Secure Computing*, vol. 21, no. 1, pp. 186–203, 2024.
[5] R. Geirhos et al., "Shortcut Learning in Deep Neural Networks," *Nature Machine Intelligence*, vol. 2, pp. 665–673, 2020.
