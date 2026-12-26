# Layer 5：边缘智能（Edge Intelligence）

边缘智能层解决的核心工程矛盾是：**当原始传感器波形、视频流与隐私数据受限于上行无线带宽、毫秒级控制闭环时延与数据不出域合规约束而无法全量上云时，如何在只有百 KB 片上 SRAM 的微控制器（MCU）到数 GB 内存的边缘网关集群上，完成高精度的模型推理与持续自适应学习？**

---

## 一、三道硬物理墙：先算清资源账，再选算法路线

在把任何深度学习或基座模型往端侧与边缘迁移前，必须先对齐三笔不可违背的物理预算：

1. **端侧片上内存墙（SRAM / DRAM 容量与带宽）**：
   - **微控制器级（Cortex-M4/M7/M55，如 STM32H7）**：通常仅有 $256\text{ KB–}1\text{ MB}$ 片上 SRAM 与 $1\text{–}2\text{ MB}$ Flash。这里不仅装不下浮点权重，**前几层高分辨率卷积的峰值激活张量（Activation Peak）**往往比权重更容易撑爆 SRAM；若尝试在板上做反向传播训练，还必须保存全网中间激活，内存开销再放大一个数量级。
   - **边缘单板/网关级（如 4 GB 树莓派 5、8 GB Jetson Orin Nano）**：跑 7B 大语言模型在 FP16 下仅权重即需 $14\text{ GB}$（直接 OOM），必须压至 INT4（约 $3.72\text{ GB}$）并严控上下文 KV Cache；同时 $68\text{ GB/s}$ 的统一内存带宽将单并发自回归生成速率锁死在访存墙上。
2. **空口带宽与通信能耗墙**：
   - $10{,}000$ 路 $1080\text{p}$ 30fps 监控视频全量回传需约 $40\text{ Gbps}$ 持续上行带宽；$25.6\text{ kHz}$ 16-bit 工业振动传感器单通道每天产生 $4.42\text{ GB}$ 原始波形，而 LoRaWAN / NB-IoT 窄带链路仅支持每秒数百比特至数十千比特。**必须在数据源头将高维原始流浓缩为字节级异常告警或紧凑语义特征。**
3. **非平稳物理分布与隐私墙**：
   - 不同工厂设备的机械装配公差、温漂与背景工况各异（严重 Non-IID 与概念漂移），出厂静态模型上线后会逐渐退化；而原始医疗体征、产线工艺参数与家庭音视频无法明文汇总到中心服务器重训，迫使训练范式转向联邦学习、群体学习与毫瓦级端侧增量更新。

```
┌────────────────────────────────────────────────────────────────────────────┐
│ 云端数据中心 (Cloud)                                                       │
│ 全局预训练基座 · 教师模型离线蒸馏 · 跨区域异步模型库同步                   │
├────────────────────────────────────────────────────────────────────────────┤
│ 边缘服务器 / 局域网集群 (Edge Server / LAN Cluster, 4–64 GB, 10–100 W)     │
│ INT4/W8A8 大模型推理 · 多机流水线+投机解码(Jupiter) · 本地 RAG · 联邦聚合  │
├────────────────────────────────────────────────────────────────────────────┤
│ 智能网关 / 嵌入式 SoC (Edge Device, 512 MB–8 GB, 2–15 W)                   │
│ MobileViT/轻量 Transformer · 视频级联过滤 · DNN 端边分割前段 · LoRA 微调    │
├────────────────────────────────────────────────────────────────────────────┤
│ 微控制器 / 传感终端 (MCU Sensor Node, 64 KB–1 MB SRAM, μW–mW)              │
│ INT8 TinyML 声学/振动/功耗侧信道异常检测 · 冻结主干 Bias/在线统计更新      │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、本层全部 42 篇专题与论文分类导览

本层 42 篇内容按技术栈上下游划分为四大核心板块（也可直接查阅自动生成的[全部目录 `catalog.md`](catalog.md)）：

### 板块一：端侧模型压缩、量化、架构搜索与算子优化（13 篇）
解决**“单台受限硬件怎么把模型装进去、算得快且不掉精度”**的问题，涵盖量化、剪枝、蒸馏、硬件感知 NAS、IO 感知注意力与轻量生成模型：

| 专题 / 论文 | 核心机制与算账重点 | 难度 |
| --- | --- | --- |
| [边缘 AI 模型压缩技术全景](papers/model-compression-edge.md) | 对称/非对称量化误差方差、结构化通道剪枝、低秩分解与硬件编译器协同总览 | 🟡 进阶 |
| [大模型推理量化：GPTQ 与 AWQ](papers/llm-quantization-gptq-awq.md) | 逆海森逐列误差补偿 vs $0.1\%\text{–}1\%$ 激活显著通道等价缩放 $s_X^\alpha$，8 GB 边缘板权重+KV 完整内存账本 | 🟡 进阶 |
| [知识蒸馏在边缘部署的应用](papers/knowledge-distillation-edge.md) | 温度软标签 KL 梯度缩放、中间层特征/注意力图投影对齐与免数据自蒸馏边界 | 🟡 进阶 |
| [工业 IoT 端侧 LLM 推理的级联多粒度剪枝](papers/cascaded-pruning-on-device-llm-iiot.md) | 层 $\to$ 注意力头 $\to$ FFN 通道粗到细级联 + 阶段间低秩恢复，MHA vs GQA+SwiGLU 结构独立性假设（SIA）判据 | 🔴 前沿 |
| [NAS 自动化边缘模型设计：让机器设计机器](papers/nas-edge-models.md) | 硬件延迟查找表（LUT）约束目标函数、MnasNet / ProxylessNAS / MCUNet 搜索空间与峰值 SRAM 控制 | 🟡 进阶 |
| [神经架构搜索 One-Shot NAS 在边缘的应用](papers/one-shot-nas-edge.md) | 权重共享超网络（SuperNet）与 Once-for-All 渐进收缩（弹性核/深度/宽度）免重训适配多档硬件 | 🟠 深入 |
| [DARTS 可微分架构搜索与边缘模型设计](papers/differentiable-nas-darts.md) | 候选算子 Softmax 连续松弛、双层优化梯度近似、搜索期显存倍增与跳跃连接坍缩（Skip-Collapse）机理 | 🔴 前沿 |
| [512MB 内存以下嵌入式设备上的硬件感知 NAS](papers/hardware-aware-nas-embedded-devices.md) | 极小内存嵌入式板卡直接运行架构搜索的内存峰值分解、在板实测反馈与低开销评估策略 | 🔴 前沿 |
| [Transformer 模型边缘部署技术](papers/transformer-edge-deployment.md) | $\mathcal{O}(N^2 d)$ 算存拐点、MobileBERT/TinyBERT 瓶颈蒸馏、SmoothQuant W8A8 激活尖峰迁移与 NPU 静态图调优 | 🟡 进阶 |
| [FlashAttention 与边缘设备上的注意力内存瓶颈](papers/flash-attention-edge-adaptation.md) | SRAM 分块 Tiling、在线精确 Softmax 递推公式、$\Theta(N^2 d^2 / M)$ 主存 IO 复杂度及 Prefill vs Decoding 适用边界 | 🟠 深入 |
| [MobileViT 在边缘端的视觉 Transformer 实践](papers/mobile-vit-edge-transformer.md) | 局部卷积 + Unfold/Fold 跨块全局注意力张量变换、注意力复杂度降阶手算与移动端访存重排延迟分析 | 🟡 进阶 |
| [端侧 Diffusion Model 部署](papers/on-device-diffusion-model.md) | 少步数一致性/渐进蒸馏、UNet/DiT 激活时间步动态范围漂移量化与手机/边缘 NPU 显存算力预算 | 🟠 深入 |
| [边缘生成对抗网络](papers/edge-gan-generation.md) | 生成器通道剪枝与蒸馏（GAN Compression）、传感器稀缺故障样本合成及边缘训练模式坍缩边界 | 🟡 进阶 |

---

### 板块二：端边分割计算、多机协作推理与边缘 RAG（7 篇）
解决**“单设备装不下或算太慢时，如何跨端-边链路和局域网多机切分计算流与本地知识库”**的系统调度问题：

| 专题 / 论文 | 核心机制与算账重点 | 难度 |
| --- | --- | --- |
| [分割计算：DNN 端-边最优切分](papers/split-computing.md) | Neurosurgeon 链式切点、DADS 有向无环图最小割、瓶颈编码器注入、SPINN 早退协同及中间特征反演隐私风险 | 🟠 深入 |
| [协作推理系统全景：多设备协同运行深度学习模型](papers/collaborative-inference-survey.md) | 张量并行 vs 流水线并行在百兆/千兆网的通信字节与跳数算例，EdgeShard / Jupiter / Petals / HexGen / PowerInfer-2 横向选型 | 🟠 深入 |
| [论文阅读报告：Jupiter 边缘设备协作 LLM 推理](papers/jupiter.md) | INFOCOM 2025：因果序列内流水线消除单请求 Prefill 气泡、异构层/序列双 DP 规划、跨机投机解码与大纲并行边界 | 🔴 前沿 |
| [Medusa 与边缘端 LLM 投机解码加速](papers/speculative-decoding-edge.md) | ICML 2024：免独立草稿模型的多残差解码头、64 节点静态稀疏树状注意力单步验证、两阶段训练与典型接受熵门限 | 🟠 深入 |
| [边缘大模型协作部署与 IoT 应用](papers/edge-large-ai-models-iot-applications.md) | 多源物理传感流统一 Token 化投影、异构节点低秩协同微调与推理微服务虚拟化共享显存账本 | 🔴 前沿 |
| [边缘 RAG：检索增强生成在边缘的实现](papers/edge-rag-retrieval.md) | 单文件 `SQLite-vec` + `FTS5` 嵌入式知识库、RRF 倒数秩混合检索防故障码漏召回、4 GB 网关内存与延迟分解 | 🟡 进阶 |
| [边缘视频分析系统：从原始视频流到实时智能决策](papers/edge-ai-video-analytics.md) | 帧差过滤、轻量级联早退检测器、ROI 区域裁剪上云与多路摄像头 GPU 带宽/吞吐动态配额调度 | 🟡 进阶 |

---

### 板块三：联邦学习、群体学习与端侧在线/持续/自监督学习（9 篇）
解决**“现场数据不出域、无人工标注且分布随时间漂移时，模型如何在受限终端与边缘网络上进化”**的问题：

| 专题 / 论文 | 核心机制与算账重点 | 难度 |
| --- | --- | --- |
| [联邦学习与物联网：隐私保护下的分布式智能](papers/federated-learning-iot.md) | Non-IID 统计异构与设备系统异构、FedProx 近端约束、SCAFFOLD 控制变量、梯度压缩与无线信道轮次带宽预算 | 🟠 深入 |
| [FedAvg 算法深度剖析与 IoT 训练边界](papers/federated-averaging-deep-dive.md) | McMahan AISTATS 2017 原文推导：本地多步更新客户端漂移（Client Drift）机理、通信轮数削减 $10\text{–}100\times$ 条件与窄带物联网死线 | 🟡 进阶 |
| [异步联邦学习：让千差万别的设备协同训练](papers/async-federated-learning.md) | 消除同步屏障等待（Stragglers）、陈旧梯度时间衰减聚合权重 $\alpha(\tau)$、半异步缓冲聚合与震荡收敛边界 | 🟠 深入 |
| [隐私计算：TEE 加联邦学习联合方案](papers/privacy-computing-tee-fl.md) | 梯度反演与投毒威胁下，ARM TrustZone / SGX 安全飞地内存页限制与安全聚合（SecAgg）分层保护开销 | 🟠 深入 |
| [面向边缘 IoT 的分布式群体学习](papers/distributed-swarm-learning-edge-iot.md) | 去中心化 P2P/Gossip 拓扑混合矩阵谱隙收敛分析、消除中心参数服务器单点瓶颈与边缘协调通信复杂度 | 🔴 前沿 |
| [设备端在线训练：让边缘模型持续进化](papers/on-device-training.md) | 前向推理 vs 反向传播激活驻留内存差距算例，TinyTL 仅训 Bias / Lite-Residual 与稀疏层更新压入 $<256\text{ KB}$ SRAM | 🟠 深入 |
| [边缘持续学习：学新知识不忘旧知识](papers/continual-learning-edge.md) | 灾难性遗忘机理、EWC 费雪信息矩阵二次正则惩罚、PackNet 参数掩码隔离与极小回放缓冲区设计 | 🟠 深入 |
| [IoT 数据流的端侧边缘学习：持续学习与资源约束](papers/on-device-edge-learning-iot-streams.md) | 无限非平稳传感流“一过即丢”场景下的概念漂移检测（ADWIN/DDM）、储层采样与微瓦/毫瓦级在线更新预算 | 🔴 前沿 |
| [自监督预训练在端侧的应用](papers/self-supervised-pretraining-device.md) | 利用海量无标签现场波形做掩码重建（MAE）与对比预训练，少样本线性探测微调收益与跨域负迁移边界 | 🟡 进阶 |

---

### 板块四：时序/侧信道/声学传感智能、边缘强化学习与基座智能体（13 篇）
紧扣物联网一线物理信号（多变量时序、电流侧信道、工业异响、多模态融合、传感网拓扑与闭环控制）：

| 专题 / 论文 | 核心机制与算账重点 | 难度 |
| --- | --- | --- |
| [边缘异常检测：Autoencoder 与 Isolation Forest](papers/edge-anomaly-detection.md) | 自编码器重构误差阈值、孤立森林路径长度异常分公式 $2^{-E(h(x))/c(n)}$ 及 MCU/网关内存与延迟对比 | 🟢 入门 |
| [快速准确的时序异常检测及其 IoT 应用边界](papers/fast-time-series-anomaly-detection.md) | 高频多变量流式子序列距离/线性复杂度检测、警惕 Point-Adjustment 评测虚高陷阱与工况切换误报控制 | 🔴 前沿 |
| [基于功耗侧信道数据的自治 TinyML 异常检测](papers/power-side-channel-tinyml-anomaly-detection.md) | 外置分流电阻非侵入采集 MCU 电流轨迹、Welford 在线均值方差与 Z-score + TinyML 自治异常检测（零被测 CPU 占用） | 🔴 前沿 |
| [IoT 传感网络中的 TinyML 声学异常检测](papers/tinyml-acoustic-anomaly-detection.md) | 16 kHz PDM/I2S 音频 → 定点 STFT / Log-Mel 频谱 RAM 账本 → INT8 DS-CNN/自编码器推理与模拟声学唤醒占空比 | 🟠 深入 |
| [时序预测 Transformer 模型](papers/time-series-transformer.md) | PatchTST 时序分块降复杂度、iTransformer 变量维倒置注意力，以及强周期小样本下简单线性模型（DLinear）反超边界 | 🟡 进阶 |
| [对比学习在传感器数据中的应用](papers/contrastive-learning-sensor.md) | InfoNCE 损失与物理一致性时频增强（警惕破坏传感器频率/相位物理语义的错误图像增强移植） | 🟡 进阶 |
| [多模态边缘感知](papers/multimodal-edge-perception.md) | 异构采样率（如 200 Hz IMU + 30 Hz 视觉 + 10 Hz 雷达）时间戳对齐、早期/特征级/晚期融合带宽与单模态掉线优雅降级 | 🟡 进阶 |
| [图神经网络在 IoT 中的应用](papers/graph-neural-network-iot.md) | 传感网空间拓扑建图、时空图卷积（ST-GCN）邻接消息传递复杂度及传感器故障空间传播定位 | 🟠 深入 |
| [强化学习在边缘自适应中的应用](papers/reinforcement-learning-edge.md) | 上下文赌博机与轻量 Actor-Critic 在码率自适应、休眠调度和温控中的状态动作设计及在线探索安全护栏 | 🟡 进阶 |
| [AIoT 强化学习 Sim-to-Real 差距的低成本真实基准平台](papers/sim-to-real-rl-aiot-benchmark.md) | 无线延迟抖动破坏马尔可夫性、传感器量化零偏与执行器死区引起的真机退化度量与硬件在环（HIL）评测 | 🔴 前沿 |
| [零能耗 IoT 中 UAV 辅助反向散射定位与 ISAC 综述](papers/ai-uav-backscatter-localization.md) | 无源标签四次方双程级联路损、无人机抵近充能与通感一体（ISAC）测距/AoA 克拉美-罗下界及冷启动灵敏度死区 | 🔴 前沿 |
| [IoT 基础模型综述：分类法与选型准则](papers/foundation-models-iot-survey.md) | 时序/IMU/无线 CSI/声学通用基座模型的模态编码分类法，按端侧效率、上下文与安全隐私准则做工程选型 | 🔴 前沿 |
| [Agentic IoT：从 AIoT 到 Internet of Agents](papers/agentic-iot-internet-of-agents.md) | 端边大小模型协同感知-规划-工具调用协议流、Token 延迟能耗账本，以及严防大模型幻觉直驱物理执行器的硬联锁边界 | 🔴 前沿 |

---

## 三、推荐切入路线

1. **想把模型塞进 MCU 或嵌入式单板**：`边缘 AI 模型压缩技术全景` → `NAS 自动化边缘模型设计` → `Transformer 模型边缘部署技术` → `大模型推理量化：GPTQ 与 AWQ` → `IoT 传感网络中的 TinyML 声学异常检测`。
2. **想搭局域网边缘大模型或端边协同推理系统**：`分割计算：DNN 端-边最优切分` → `协作推理系统全景` → `FlashAttention 与边缘设备上的注意力内存瓶颈` → `Medusa 与边缘端 LLM 投机解码加速` → `Jupiter` → `边缘 RAG`。
3. **想解决现场无标签、数据不出域与概念漂移**：`边缘异常检测` → `对比学习在传感器数据中的应用` → `FedAvg 算法深度剖析` → `联邦学习与物联网` → `设备端在线训练` → `边缘持续学习`。

---

## 四、跨层上下游依赖关系

```
Layer 1 (感知与硬件：MCU SRAM / NPU 硬件指令集 / 传感器采样率)
Layer 2 & 3 (无线接入与网络协议：空口有效吞吐 / RTT 抖动 / MQTT·gRPC 帧开销)
Layer 4 (计算平台：RTOS / PREEMPT_RT / KubeEdge / Wasm 容器资源隔离)
    │
    ▼ 决定本地内存上限、算子类型与跨节点通信代价
Layer 5：边缘智能（本层：压缩量化 · 端边分割与多机推理 · 联邦与端侧持续学习）
    │
    ├──► 横向耦合 Layer 6（安全与隐私）：防中间激活/梯度反演、对抗样本攻击、TEE 机密推理与差分隐私
    └──► 向上支撑 Layer 7（综合应用）& Layer 8（前沿方向）：IIoT 预测维护、V2X 协同感知、IoMT 医疗监测与 6G 语义/无源智能
```
