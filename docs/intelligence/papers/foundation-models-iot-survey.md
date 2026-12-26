---
schema_version: '1.0'
id: foundation-models-iot-survey
title: IoT 基础模型综述：分类法与选型准则
layer: 5
content_type: paper_reading
difficulty: frontier
reading_time: 24
prerequisites:
  - federated-learning-iot
  - multimodal-edge-perception
  - edge-rag-retrieval
tags:
  - Foundation Model
  - IoT
  - 边缘智能
  - 多模态感知
  - 安全与隐私
  - 评估指标
target_paper:
  title: "A Survey of Foundation Models for IoT: Taxonomy and Criteria-Based Analysis"
  authors:
    - Hui Wei
    - Dong Yoon Lee
    - Shubham Rohal
    - Zhizhang Hu
    - Ryan Rossi
    - Shiwei Fang
    - Shijia Pan
  year: 2025
  doi: 10.48550/arXiv.2506.12263
  url: https://arxiv.org/abs/2506.12263
---
# IoT 基础模型综述：分类法与选型准则

| 字段 | 内容 |
| :--- | :--- |
| **目标论文** | A Survey of Foundation Models for IoT: Taxonomy and Criteria-Based Analysis |
| **作者** | Hui Wei, Dong Yoon Lee, Shubham Rohal, Zhizhang Hu, Ryan Rossi, Shiwei Fang, Shijia Pan (UC Merced & Adobe Research 等) |
| **年份与标识** | 2025 · [arXiv:2506.12263](https://arxiv.org/abs/2506.12263) (`DOI: 10.48550/arXiv.2506.12263`) |

---

## 1 具体场景与真问题：打破“一传感器一模型一标注集”的手工作坊

过去十年的物联网感知算法长期困在孤岛作坊里：手腕加速度计测跌倒训一个 1D-CNN，轴承压电传感器测裂纹训一个孤立森林，房间 Wi-Fi 网卡信道状态信息（CSI）测呼吸又从头采几千条标注训一个 Bi-LSTM。一旦手表从左手换到裤兜、电机转速从 $1{,}500\text{ rpm}$ 调到 $2{,}400\text{ rpm}$、或者路由器挪了半米改变多径反射，原有监督模型立刻因分布偏移掉点，而工业与医疗现场恰恰最缺带真值标注的异常样本。

基础模型（Foundation Models, FMs）通过在海量无标签序列或多模态流上做自监督预训练，提供了零样本（Zero-Shot）与少样本（Few-Shot）跨场景迁移的可能性。然而，直接把自然语言或自然图像领域的基座大模型照搬进物理物联网世界，会立刻撞上三道鸿沟：
1. **物理信号形态高度异构**：连续浮点波形跨越从 $0.01\text{ Hz}$ 土壤湿度、$50\text{ Hz}$ 惯性测量单元（IMU）到 $20\text{ kHz}$ 声学与复数频域无线 CSI，没有现成统一的“词表（Vocabulary）”；
2. **端边算力与带宽极窄**：传感器节点只有几十 KB SRAM，边缘网关也仅有数 GB 内存，根本装不下百亿参数自回归大模型；
3. **物理致动闭环的零容错红线**：聊天机器人答错一句话顶多尴尬，智能电网继电器、医疗胰岛素泵或楼宇暖通（HVAC）执行器一旦被大模型幻觉误触发，直接酿成物理安全事故。

Wei et al.（arXiv:2506.12263 [1]）跳出了按垂直应用（智慧城市/医疗/工业）简单罗列论文的传统写法，建立了一套**“三类技术实现范式 $\times$ 四大硬核工程准则”的双轴分类体系**，为物联网系统架构师提供了跨领域可对齐的选型标尺。

---

## 2 双轴分类体系：三类实现范式 $\times$ 四大工程准则

### 2.1 方法实现轴（Methodological Paradigms）

综述将现有 IoT 基础模型落地路径归纳为计算开销与物理耦合深度截然不同的三大范式：

1. **提示驱动型（Prompt-Based FMs）**：
   **不修改任何基座权重**，直接将物理传感器读数下采样、提取统计量或转为数字字符串/时频图，嵌入现成大语言/视觉语言模型（LLM/VLM）的上下文窗口完成零样本推断。典型代表如 **Penetrative AI**（Xu et al., HotMobile 2024 [6]），把手机加速度计与心电（ECG）R 波峰序列编码成结构化文本提示交给 GPT-4 判断用户运动状态与心率。优点是零训练冷启动；死穴是数值分词极度膨胀且端侧无法离线承受。
2. **智能体编排型（Agent-Based FMs）**：
   基座模型退居边缘网关或云端的**控制平面（Control Plane）**，不直接吞吐高频原始波形，而是通过函数/工具调用（Tool Calling）编排本地轻量专职感知小模型（如端侧 $100\text{ KB}$ 异常检测器）、时序数据库（InfluxDB/SQLite）、检索增强知识库（见 [edge-rag-retrieval](edge-rag-retrieval.md)）与 MQTT/Matter 物理执行器。
3. **训练/微调驱动型（Training-Based FMs）**：
   直接面向物理传感器模态收集大规模多源语料（如百万条多域时间序列、穿戴无标签 IMU、多模态音视惯性流），从头自监督预训练**原生感知基座模型**（掩码块重构 Masked Patch Modeling、跨模态 InfoNCE 对比学习或数值分箱自回归），或通过 LoRA / Adapter / 知识蒸馏下沉到边缘设备微调。这是端侧与近传感器侧实现毫秒级离线智能的主力路线。

### 2.2 四大核心选型准则轴（Criteria-Based Analysis）

论文指出，任何 IoT 基座方案能否走出实验室，必须逐一过审以下四项正交工程指标：

| 核心准则 | IoT 物理系统中的真实约束 | 主流技术手段 | 原文梳理的量化验收指标 |
| :--- | :--- | :--- | :--- |
| **1. 效率（Efficiency）** | 端侧 SRAM/DRAM 上限、电池毫瓦级功率预算、广域网窄带上行带宽 | 知识蒸馏、W4/W8 量化、LoRA 低秩适配、端-边-云分割推理（Split Inference）与动态早退 | 峰值内存（MB）、端到端尾延迟（P99 ms）、单次推断能耗（mJ）、上行通信字节压缩比 |
| **2. 上下文感知（Context-Awareness）** | 跨用户体质差异、跨设备安装位置、昼夜环境漂移与多传感器时空异步融合 | 多模态共享嵌入空间对齐、时空图注意力、测试时自适应（Test-Time Adaptation）与上下文记忆检索 | 跨用户/跨位置留一法（LOSO）F1/mAP、缺失模态退化率、零样本/5-shot 预测误差（MSE/MAE） |
| **3. 物理安全（Safety）** | 传感器掉线/饱和噪声、分布外（OOD）极端工况、大模型幻觉指令导致的物理失控 | 形式化安全包络验证（Safety Envelope）、不确定性校准（Conformal Prediction）、人在回路/规则状态机硬兜底 | 幻觉指令拦截率、分布外检测 AUROC、安全约束违约率（Violation Rate）、最坏情况响应上界 |
| **4. 网络安全与隐私（Security & Privacy）** | 原始生理/家庭音视频不出域、无线信道对抗样本注入、边缘提示注入与模型窃取 | 联邦参数高效微调（FedPEFT，如只传几 MB 的 LoRA 矩阵）、本地差分隐私（DP）、可信执行环境（TEE） | 攻击成功率（ASR）、成员推断泄露优势、联邦每轮通信开销（MB/round）、给定 $\varepsilon$-DP 下的精度保留率 |

---

## 3 原生多模态与传感器基座：Token 化维度变换与参数-内存账本

要把连续物理世界喂进 Transformer 骨干，核心手术在于**前端模态编码器（Tokenizer / Patchifier）如何切分物理张量**。下表核对了综述覆盖的五类代表性 IoT 相关基座模型的输入输出形状、Token 化算术与真实端边内存账本：

| 代表基座模型 | 覆盖物理模态与出处 | 原始传感器输入形状 $\to$ Token 序列形状变换链 | 参数量与权重内存（FP16 / INT8） | 零样本/少样本实测收益与部署落点 |
| :--- | :--- | :--- | :--- | :--- |
| **Chronos** [2] | 通用单变量时序（温度/负载/流量）<br>Ansari et al., TMLR 2024 | 长度 $T=512$ 序列 $[B, 512]$ $\xrightarrow{\text{均值缩放 } \tilde{x}=x/s}$ 均匀分箱量化为 $4{,}096$ 离散词表 ID $\xrightarrow{\text{T5 Embedding}}$ **$[B, 512, d]$** | Tiny: **$8\text{ M}$**（$16\text{ MB}$ / $8\text{ MB}$）<br>Small: **$46\text{ M}$**（$92\text{ MB}$ / $46\text{ MB}$）<br>Large: $710\text{ M}$（$1.42\text{ GB}$） | 在 $27$ 个未见过的零样本预测集上显著超越传统 ARIMA/ETS，Tiny/Small 可常驻树莓派级网关 |
| **MOMENT** [3] | 通用时序四任务（预测/分类/异常/插补）<br>Goswami et al., ICML 2024 | 输入窗 $[B, 1, 512]$ $\xrightarrow{\text{RevIN 零均值单位方差}}$ 按非重叠步长 $P=8$ 切块为 $[B, 64, 8]$ $\xrightarrow{\text{Linear}}$ **$[B, 64, d]$**（$d=512\text{--}1024$） | Small: **$40\text{ M}$**（$80\text{ MB}$ / $40\text{ MB}$）<br>Base: $125\text{ M}$（$250\text{ MB}$）<br>Large: $385\text{ M}$（$770\text{ MB}$） | Time-series Pile 预训练，无监督零样本异常检测与线性探测分类全面领先从头训小网；**序列长缩 $8\times$ 极省显存** |
| **LIMU-BERT** [4] | 穿戴惯性传感（3 轴加速度 + 3 轴陀螺仪）<br>Xu et al., SenSys 2021 | $20\text{ Hz}$ 采样 $6\text{ s}$ 窗 **$[B, 120, 6]$** $\xrightarrow{\text{重力/幅值归一化}}$ 逐时间步投影 + 跨层权重共享（类 ALBERT）$\to$ **$[B, 120, 72]$** | **仅 $\sim 62\text{ K}$ 参数！**<br>（FP32 权重仅 **$\sim 248\text{ KB}$**，INT8 $<70\text{ KB}$） | 在 HHAR / UCI-HAR / MotionSense 上仅用 **$1\%\text{--}5\%$ 标注数据**即击败全量监督 CNN/GRU；**可直接在手机与高阶 MCU 毫秒级常开** |
| **AudioMAE / RF-CSI ViT** [7] | 工业声学 / Wi-Fi 无线信道状态信息<br>NeurIPS 2022 等 | 声学 $10\text{ s}$ 波形转梅尔谱 $[B, 1, 1024, 128]$（或双天线 $90$ 子载波 CSI 幅相谱 $[B, 2, 200, 90]$）$\xrightarrow{16\times 16\text{ Conv2d}}$ **$[B, 512, 768]$** | ViT-Base 级：**$86\text{ M}$**（$172\text{ MB}$ / $86\text{ MB}$） | $80\%$ 高比例时频块掩码自监督重构，少样本电机异响与无接触无线人体动作识别迁移效率高，适合边缘盒 GPU |
| **ImageBind** [5] | 六模态对齐（图像/音频/深度/热像/IMU/文本）<br>Girdhar et al., CVPR 2023 | 图像 $[B,3,224,224]$、音频梅尔谱 $[B,1,128,204]$、$5\text{ s}$ IMU $[B,6,2000]$（$1\text{D}$ 卷积切块）各自过模态编码器 $\to$ 统一投射为 **$[B, 1024]$** 单位超球面向量 | 全六模态总参数 **$\sim 1.2\text{ B}$**（FP16 约 **$2.4\text{ GB}$**；按需只挂载音频+IMU 双编码器子网可压至 $<350\text{ MB}$） | 以视觉为桥梁实现“文本 $\leftrightarrow$ 音频/热像/IMU”跨模态零样本检索与异常事件语义报警，适合 Jetson Orin 级多传感器汇聚网关 |

### 最小手算算例：为什么高频传感器流严禁用 Prompt-Based 7B LLM 硬吃，而必须用 Patch 原生基座？

假设工厂边缘网关（配备 $8\text{ GB}$ 共享内存的 Jetson Orin Nano）需要实时监测一路 $100\text{ Hz}$ 三轴振动传感器在过去 $5.12\text{ 秒}$ 内的波形（单轴 $512$ 个采样点，三轴共 $3 \times 512 = 1{,}536$ 个浮点数）：

1. **错误路线（Prompt-Based 7B 文本 LLM 直接读数字字符串）**：
   - **Token 膨胀灾难**：每个保留两位小数的传感器读数（如 `-12.84,`）在 LLaMA/Qwen 的 BPE 文本分词器中会被拆碎成 $4\text{--}6$ 个子词 Token！$1{,}536$ 个物理采样点瞬间膨胀为 **$N_{\text{text}} \approx 7{,}500\text{ 个文本 Token}$**（外加系统指令提示词达 $8{,}000$ Token）。
   - **内存与算力账本**：7B 模型仅 W4A16 静态权重已占 $\sim 3.8\text{ GB}$；32 层 Transformer 在 $8{,}000$ 上下文下的 FP16 KV Cache（设 GQA 8 个 KV 头，头维 $128$）额外吃掉 $2 \times 32 \times 8 \times 128 \times 8{,}000 \times 2\text{ B} \approx \mathbf{1.05\text{ GB}}$；更致命的是 $8{,}000$ Token 的 Prefill 预填充阶段需执行约 $2 \times 7\times 10^9 \times 8{,}000 \approx \mathbf{112\text{ TFLOPs}}$ 运算——在峰值 FP16 算力约 $20\text{--}40\text{ TFLOPS}$ 的边缘盒上，**仅看一眼 5 秒钟的传感器数据就要卡死 $3\text{--}6\text{ 秒}$**，完全丧失实时性！
2. **正确路线（MOMENT-Small 原生 Patch 时序基座 + Agent 按需告警）**：
   - **Patch 压缩算术**：三轴独立进 `MOMENT-Small`（Batch $B=3$，长度 $512$，Patch 步长 $P=8$），序列长度不是膨胀而是**缩小 $8$ 倍至 $N_{\text{patch}} = 512 / 8 = \mathbf{64\text{ 个 Token}}$**！
   - **内存与算力账本**：`MOMENT-Small`（$40\text{ M}$ 参数）INT8 权重仅占 **$40\text{ MB}$**（不到 7B LLM 的 $1\%$），前向总计算量仅约 $3 \times 2 \times 40\times 10^6 \times 64 \approx \mathbf{15.4\text{ GFLOPs}}$（比 7B LLM 文本提示**少 $7{,}200$ 倍**！），在边缘盒上耗时 **$<3\text{ ms}$** 即可吐出重构异常分；仅当异常分越界时，才把 `{sensor_id: 4, rms_g: 4.8, peak_freq_hz: 120, anomaly_score: 0.94}` 这 **不到 $40$ 个 Token 的结构化摘要**交给网关 Agent 生成工单。

---

## 4 失效边界与工程选型红线

在物联网工程中落地基础模型，必须避开以下三个在纯 NLP/CV 评测中从不出现、却会在物理现场直接导致系统失灵的深坑：

1. **实例归一化抹杀绝对物理量纲（RevIN Scale Obliviousness）**：
   为了跨数据集迁移，Chronos 的均值缩放与 MOMENT 的可逆实例归一化（RevIN，$\tilde{x}_t = \frac{x_t - \mu_w}{\sigma_w + \epsilon}$）都会把输入窗口平移缩放到零均值、单位方差。这在预测相对趋势时有效，但在**工业热失控与医疗生命体征监护中是致命盲区**：一段围绕 $36.5^\circ\text{C}$ 正常波动 $\pm 0.05^\circ\text{C}$ 的平稳体温序列，与一段已经飙升到 $85.0^\circ\text{C}$ 危险高温且波动 $\pm 0.05^\circ\text{C}$ 的电池包稳态过热序列，**经过窗口归一化后喂给基座模型的张量数值一模一样**！工程上绝不能单独依赖归一化后的基座重构残差做报警，必须在下游分类/异常头显式拼接**未归一化的原始物理量纲特征**（窗口均值 $\mu_w$、标准差 $\sigma_w$、绝对极值 $x_{\max}$ 与单位斜率）。
2. **采样率与物理频率混叠失配（Sampling Rate Aliasing）**：
   图像缩放一倍后“猫还是猫”，但物理传感器波形的横轴绑定严格的秒级时间步 $\Delta t = 1 / f_s$。在 $f_s = 20\text{ Hz}$ 人体步态数据上预训练好的固定 Patch 大小 $P = 8$（覆盖物理时长 $0.4\text{ s}$，恰好包住半步摆臂），如果直接零样本喂入 $f_s = 12\text{ kHz}$ 的高速主轴声发射信号，$P = 8$ 只覆盖 $0.67\text{ ms}$，连低频转子基频的 $1/20$ 个周期都看不到，注意力层退化为纯局部高频白噪声拟合。跨采样率复用基座前，必须按目标现象的特征物理时间常数做抗混叠滤波重采样（Resampling）或改用傅里叶频谱域对齐输入。
3. **闭环物理控制的确定性护栏缺失**：
   基础模型本质是概率黑盒，面对传感器突发电磁干扰尖峰（Spike）或恶意构造的物理层提示注入时，可能输出超出设备额定行程的控制量。凡涉及继电器开关、阀门开度、电机扭矩或医疗给药的 Layer 7 应用，**严禁将基座输出直接连入执行器总线**；必须在执行器前端部署独立于神经网络之外的**硬编码确定性安全包络（Deterministic Safety Envelope / PLC 联锁逻辑）**，对幅值上下界、变化率 $\frac{du}{dt}$ 及设备互锁状态执行微秒级硬校验。

---

## 参考文献

[1] H. Wei, D. Y. Lee, S. Rohal, Z. Hu, R. Rossi, S. Fang, and S. Pan, "A Survey of Foundation Models for IoT: Taxonomy and Criteria-Based Analysis," 2025. arXiv:2506.12263.

[2] A. F. Ansari, L. Stella, C. Turkmen, X. Zhang, P. Mercado, H. Shen, O. Shchur, S. S. Rangapuram, S. P. Arango, S. Kapoor, J. Zschiegner, D. C. Maddix, H. Wang, M. W. Mahoney, K. Torkkola, A. G. Wilson, M. Bohlke-Schneider, and Y. Wang, "Chronos: Learning the Language of Time Series," *Transactions on Machine Learning Research (TMLR)*, 2024. arXiv:2403.07815.

[3] M. Goswami, K. Szafer, A. Choudhry, Y. Cai, S. Li, and A. Dubrawski, "MOMENT: A Family of Open Time-series Foundation Models," in *Proc. ICML*, 2024, pp. 16115–16152. arXiv:2402.03885.

[4] H. Xu, P. Zhou, R. Tan, M. Li, and G. Shen, "LIMU-BERT: Unleashing the Potential of Unlabeled Data for IMU Sensing Applications," in *Proc. ACM SenSys*, 2021, pp. 220–233. DOI: 10.1145/3485730.3485937.

[5] R. Girdhar, A. El-Nouby, Z. Liu, M. Singh, K. V. Alwala, A. Joulin, and I. Misra, "ImageBind: One Embedding Space To Bind Them All," in *Proc. IEEE/CVF CVPR*, 2023, pp. 15180–15190. DOI: 10.1109/CVPR52729.2023.01457.

[6] H. Xu, L. Han, Q. Yang, M. Li, and M. Srivastava, "Penetrative AI: Making LLMs Comprehend the Physical World," in *Proc. ACM HotMobile*, 2024, pp. 1–7. DOI: 10.1145/3638550.3641130.

[7] P.-Y. Huang, H. Xu, J. Li, A. Baevski, M. Auli, W. Galuba, F. Metze, and C. Feichtenhofer, "Masked Autoencoders that Listen (AudioMAE)," in *Proc. NeurIPS*, vol. 35, 2022, pp. 28708–28720. arXiv:2207.06405.
