---
schema_version: '1.0'
id: edge-object-detection-load-balancing
title: 异构边缘目标检测系统的多目标负载均衡
layer: 4
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - edge-ai-inference-serving
  - resource-management-heterogeneous
  - multi-tenant-edge-isolation
tags:
  - Edge AI
  - Object Detection
  - Load Balancing
  - 异构硬件
  - SBC
target_paper:
  title: "Multi-Objective Load Balancing for Heterogeneous Edge-Based Object Detection Systems"
  authors:
    - Daghash K. Alqahtani
    - Maria A. Rodriguez
    - Muhammad Aamir Cheema
    - Adel N. Toosi
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2603.15400v1
---
# 异构边缘目标检测系统的多目标负载均衡

> **目标论文**：D. K. Alqahtani, M. A. Rodriguez, M. A. Cheema, and A. N. Toosi, *"Multi-Objective Load Balancing for Heterogeneous Edge-Based Object Detection Systems,"* arXiv:2603.15400, Mar. 2026.

## 1. 真实痛点：为什么边缘视觉集群不能靠轮询或固定大模型调度？

在智慧交通路口、园区安防与产线质检现场，边缘推理集群往往不是清一色的同构服务器，而是由不同代际的单板机（SBC）与嵌入式加速器混搭而成——例如树莓派（Raspberry Pi 4/5，纯 ARM CPU）、低功耗棒状 NPU 以及不同算力档位的 NVIDIA Jetson（Nano / Xavier NX / Orin）并存，且每台设备上可部署从轻量级 `YOLOv8n/s` 到高精度 `YOLOv8m/l` 等多种尺寸与量化精度的目标检测模型。

面对持续涌入的视频帧请求，传统的负载均衡策略在真实运行中存在两类典型失效：

1. **只追精度的静态重模型策略（Accuracy-Centric Baseline）**：不管画面里是深夜空旷马路（0~1 辆车，大目标易检）还是早高峰密集混合车流（几十个遮挡行人/非机动车，小目标难检），一律把所有帧塞给搭载最大模型（如 `YOLOv8l`）的高配 GPU 节点。结果高配节点迅速排队过载、端到端尾延迟飙升至数秒，且整机长期满功耗运行；与此同时旁边的树莓派和轻量节点却处于闲置围观状态。
2. **传统无模型感知的轮询/最短队列（Round-Robin / Least-Connections）**：把硬件与模型当成黑盒均分请求。一旦把复杂拥堵帧分给了跑 `YOLOv8n` 的弱设备，漏检率陡增；把简单帧分给慢速 CPU 跑大模型，又白白拉长推理延迟并浪费焦耳能量。

Alqahtani 等人在本文中提出了一套部署在边缘网关层的**场景复杂度感知 + 两阶段多目标负载均衡框架**，在每个调度周期动态为输入请求匹配最优的 **（异构边缘设备 $d$，目标检测模型变体 $m$）** 组合。

---

## 2. 系统架构与两阶段多目标决策机制

### 2.1 网关层总体数据流

负载均衡器驻留在汇聚各路摄像头请求的边缘网关上，维护两类核心状态：**离线+在线校准的 `(设备 d, 模型 m)` 性能画像表**（记录不同场景复杂度下的期望精度、基准推理耗时、单帧能耗与当前排队积压），以及一个极轻量的**基于历史检测输出的目标数量场景复杂度估计器（Output-Based Object Count Estimator）**。

```text
摄像头视频帧流 (请求强度 λ(t) 与画面目标密度随时间波动)
   │
   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ 边缘网关负载均衡器 (Gateway Multi-Objective Load Balancer)              │
│                                                                         │
│  [0. 场景复杂度估计器 (Output-Based Object Count Estimator)]            │
│      利用同源流近期检测输出的目标计数 N_obj 预测当前场景复杂度等级 c_t   │
│      (零额外视觉预处理开销！避免在网关再跑一遍 CNN 特征提取)            │
│                              │                                          │
│                              ▼                                          │
│  [Stage 1: 精度感知硬阈值过滤 (Accuracy-Aware Filtering)]               │
│      在全部候选对 (d, m) ∈ D × M 中，剔除期望精度 A(d, m, c_t) < τ_acc  │
│      的不合格组合，构造可行候选集 F_t                                   │
│                              │                                          │
│                              ▼                                          │
│  [Stage 2: 时延-能耗加权评分选优 (Weighted-Sum Latency-Energy Scoring)] │
│      对 (d, m) ∈ F_t 实时估算含排队等待的端到端延迟 L_hat 与单帧能耗 E  │
│      ──> 归一化加权打分 S(d, m) = w_L · L_norm + w_E · E_norm           │
│      ──> 派发给得分最优（代价最小）的 (d*, m*) 执行                     │
└──────────────────────────────┬──────────────────────────────────────────┘
         ┌─────────────────────┼─────────────────────┐
         ▼                     ▼                     ▼
 [Raspberry Pi + YOLOn] [Jetson Nano + YOLOs] [Jetson Orin + YOLOm/l]
         └─────────────────────┴─────────────────────┘
                               │ (回传检测框结果，顺带闭环更新目标计数估计器)
                               ▼
                         下游业务应用
```

### 2.2 巧思一：零预处理开销的输出反馈场景复杂度估计

如果在网关上为了判断“这张图难不难”先跑一个神经网络分类器，网关自己就会变成新的算力瓶颈。由于监控与交通摄像头的物理画面具有强时间连续性（上一秒路口有 25 辆车，下一秒目标数通常仍在高密度区间），系统直接读取该视频流最近已完成的检测框数量 $\hat{N}_{\text{obj}}(t-1)$（或指数滑动平均）划分场景复杂度分桶 $c_t \in \{\text{Low}, \text{Medium}, \text{High}\}$：
- 低复杂度（空旷/少量大目标）：轻量模型（如 `YOLOn/s`）的实测 mAP 与大模型差距极小，可放心放行至低功耗 SBC；
- 高复杂度（密集小目标与遮挡）：轻量模型召回率骤降，触发精度门槛自动收紧至中高阶模型。

### 2.3 巧思二：两阶段多目标决策公式

设边缘集群共有设备集合 $\mathcal{D}$ 与已加载模型集合 $\mathcal{M}$，对于复杂度为 $c_t$ 的当前请求：

1. **第一阶段（Accuracy-Aware Filtering，精度保底过滤）**：
    设应用允许的最低精度阈值为 $\tau_{\text{acc}}$（或相对于最高精度基线 $A_{\max}(c_t)$ 允许的最大精度折损比例 $\Delta_{\text{acc}}$，即 $\tau_{\text{acc}} = (1 - \Delta_{\text{acc}}) A_{\max}(c_t)$），筛选出满足精度下界的可行对集合 $\mathcal{F}_t$：

    $$\mathcal{F}_t = \Big\{(d, m) \in \mathcal{D} \times \mathcal{M} \;\Big|\; \hat{A}(d, m, c_t) \ge \tau_{\text{acc}}\Big\}$$

    （若极端情况下 $\mathcal{F}_t = \emptyset$，则退化选取当前最高精度可用对 $\arg\max \hat{A}$）。

2. **第二阶段（Weighted-Sum Scoring，排队时延与能耗联合寻优）**：
    对每个可行候选 $(d, m) \in \mathcal{F}_t$，结合网络传输时间 $T_{\text{net}}(d)$、设备 $d$ 当前工作队列中未完成任务的预计排空等待时间 $T_{\text{queue}}(d)$ 以及该设备运行模型 $m$ 的单帧推理时间 $T_{\text{inf}}(d, m)$，计算预期端到端延迟 $\hat{L}(d, m)$ 与单帧推理能耗 $\hat{E}(d, m)$：

    $$\hat{L}(d, m) = T_{\text{net}}(d) + T_{\text{queue}}(d) + T_{\text{inf}}(d, m), \qquad \hat{E}(d, m) = P_{\text{active}}(d, m) \cdot T_{\text{inf}}(d, m)$$

    在可行集 $\mathcal{F}_t$ 内对延迟与能耗做 Min-Max 归一化（消除毫秒与焦耳的量纲差异）：

    $$\tilde{L}(d, m) = \frac{\hat{L}(d, m) - L_{\min}}{L_{\max} - L_{\min} + \epsilon}, \qquad \tilde{E}(d, m) = \frac{\hat{E}(d, m) - E_{\min}}{E_{\max} - E_{\min} + \epsilon}$$

    最终最小化加权代价得分选出执行目标 $(d^*, m^*)$（其中 $w_L + w_E = 1$）：

    $$(d^*, m^*) = \arg\min_{(d, m) \in \mathcal{F}_t} \Big(w_L \cdot \tilde{L}(d, m) + w_E \cdot \tilde{E}(d, m)\Big)$$

---

## 3. 最小手算算例：高峰突发帧到达时的两阶段分流推演

设某边缘视觉站点混部 3 个 `(设备, 模型)` 实例，当前权重取均衡配置 $(w_L, w_E) = (0.5, 0.5)$，传输开销 $T_{\text{net}} = 2\text{ ms}$。各实例画像与当前瞬时排队积压如下：

| 实例编号与配置 | 低复杂度精度 $\hat{A}_{\text{low}}$ | 高复杂度精度 $\hat{A}_{\text{high}}$ | 单帧推理 $T_{\text{inf}}$ | 运行功率 $P$ | 单帧能耗 $\hat{E} = P \cdot T_{\text{inf}}$ | 当前队列等待 $T_{\text{queue}}$ |
|----------------|-------------------------------------|--------------------------------------|---------------------------|--------------|---------------------------------------------|---------------------------------|
| **$I_1$：RPi 5 + `YOLOv8n`** | $0.76$ | $0.51$ | $45\text{ ms}$ | $6.0\text{ W}$ | $0.270\text{ J}$ | $0\text{ ms}$（空闲） |
| **$I_2$：Jetson Nano + `YOLOv8s`** | $0.81$ | $0.68$ | $28\text{ ms}$ | $9.0\text{ W}$ | $0.252\text{ J}$ | $30\text{ ms}$（1 帧在途） |
| **$I_3$：Jetson Orin + `YOLOv8l`** | $0.84$ | $0.74$ | $20\text{ ms}$ | $25.0\text{ W}$ | $0.500\text{ J}$ | $140\text{ ms}$（7 帧积压！） |

允许相对于当前场景最高精度最多让步 $10\%$（即 $\tau_{\text{acc}} = 0.90 \times A_{\max}(c_t)$）：

- **情形 A：来了一帧低密度平峰画面（$c_t = \text{Low}$，$A_{\max} = 0.84 \Rightarrow \tau_{\text{acc}} = 0.756$）**
    1. **Stage 1 过滤**：$I_1 (0.76)$、$I_2 (0.81)$、$I_3 (0.84)$ **全部达标**，$\mathcal{F}_t = \{I_1, I_2, I_3\}$！
    2. **计算预期总时延 $\hat{L}$**：
    - $\hat{L}(I_1) = 2 + 0 + 45 = 47\text{ ms}$；$\hat{E}(I_1) = 0.270\text{ J}$
    - $\hat{L}(I_2) = 2 + 30 + 28 = 60\text{ ms}$；$\hat{E}(I_2) = 0.252\text{ J}$
    - $\hat{L}(I_3) = 2 + 140 + 20 = 162\text{ ms}$；$\hat{E}(I_3) = 0.500\text{ J}$
    3. **Stage 2 归一化打分**（$L \in [47, 162]$，$E \in [0.252, 0.500]$）：
    - $S(I_1) = 0.5 \times \frac{47-47}{115} + 0.5 \times \frac{0.270-0.252}{0.248} = 0 + 0.036 = \mathbf{0.036}$
    - $S(I_2) = 0.5 \times \frac{60-47}{115} + 0.5 \times 0 = \mathbf{0.057}$
    - $S(I_3) = 0.5 \times 1.0 + 0.5 \times 1.0 = \mathbf{1.000}$
    4. **决策结果**：派发给空闲树莓派 **$I_1$**！相比死盯最高精度把帧继续塞给已积压的 Orin $I_3$，端到端延迟从 $162\text{ ms}$ 降到 $47\text{ ms}$（**缩减 71%**），单帧能耗从 $0.50\text{ J}$ 降到 $0.27\text{ J}$（**节省 46%**），而精度仅从 $0.84$ 微降至 $0.76$（折损 $9.5\% \le 10\%$）。

- **情形 B：突然闯入密集混合车流（$c_t = \text{High}$，$A_{\max} = 0.74 \Rightarrow \tau_{\text{acc}} = 0.666$）**
    1. **Stage 1 过滤**：树莓派小模型 $I_1$ 精度仅 $0.51 < 0.666$，**当场被拦截剔除**！$\mathcal{F}_t = \{I_2, I_3\}$，彻底守住复杂场景不漏检的安全底线；
    2. **Stage 2 在 $\{I_2, I_3\}$ 中选优**：$I_2$ 延迟 $60\text{ ms}$、能耗 $0.252\text{ J}$ 均全面优于排队中的 $I_3$（$162\text{ ms}$，$0.500\text{ J}$），立即分流至 $I_2$，同时帮过载的 $I_3$ 排空积压队列。

---

## 4. 原论文实验设置与核心评测数据

作者在由多种异构单板机与嵌入式 GPU（涵盖树莓派与 NVIDIA Jetson 系列设备）及多尺寸目标检测模型构成的真实边缘测试床上，在波动请求到达率与动态场景复杂度视频流下进行了对比评测。相比传统的精度优先（Accuracy-Centric）基线策略：

1. **总能耗最高降低达 50%（Energy halved）**：在简单与中等复杂度时段将负载卸载至高能效轻量模型与低功耗设备，大幅削减了大 GPU 长时间高功率运转的焦耳消耗。
2. **端到端延迟最高降低达 80%（Up to 80% latency reduction）**：消除了单一高算力大模型节点前的严重排队拥塞（Queueing Delay），显著压低平均与尾部响应时间。
3. **精度折损严格有界（$\le 10\%$）**：得益于第一阶段精度阈值硬过滤机制，上述最高 50% 节能与 80% 降延迟仅以**不超过 10% 的可控检测精度折损**为代价换取。

---

## 5. 适用边界与工程局限

1. **场景突变首帧滞后（Cold-Jump Lag）**：基于前一帧检测输出目标数估计当前场景复杂度，依赖视频流的帧间时间相关性。如果抽帧间隔过长（如每 5 秒才抽 1 帧）或发生瞬间镜头切换/突发闯入，首帧复杂度会被低估并误分给小模型漏检。对安全关键场景，需定期穿插高精度校准帧或结合帧差运动面积做快速突变唤醒。
2. **同机多模型切换的显存上限（VRAM Footprint）**：在只有 2~4 GB 共享内存的 Jetson Nano 上同时常驻 `YOLOn/s/m` 三个引擎极易触发 OOM，而按需从 SD 卡动态加载权重又会引入数百毫秒至秒级的模型冷切换卡顿。工程上应采用“每台低端节点只固定常驻 1 个最匹配的模型，靠网关跨节点路由实现模型级切换”的部署拓扑。
3. **“目标数量多 $\neq$ 检测难度高”的极端反例**：夜雾、强逆光或运动模糊场景下，画面里可能只有 1 个行人（目标计数极低），但小模型根本检不出——仅凭 `object count` 会把“低照度难样本”误判为“空旷简单场景”。生产系统应将图像平均亮度/对比度低开销统计量一并纳入复杂度特征。

---

## 参考文献

[1] D. K. Alqahtani, M. A. Rodriguez, M. A. Cheema, and A. N. Toosi, "Multi-Objective Load Balancing for Heterogeneous Edge-Based Object Detection Systems," arXiv:2603.15400, Mar. 2026.  
[2] J. Redmon et al. / Ultralytics, "YOLO Series Real-Time Object Detection Models on Embedded Edge Devices," Technical Documentation & Benchmarks, 2023–2025.  
[3] J. Chen and X. Ran, "Deep Learning With Edge Computing: A Review," *Proceedings of the IEEE*, vol. 107, no. 8, pp. 1655–1674, Aug. 2019.
