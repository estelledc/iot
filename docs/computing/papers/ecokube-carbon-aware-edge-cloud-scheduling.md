---
schema_version: '1.0'
id: ecokube-carbon-aware-edge-cloud-scheduling
title: EcoKube：异构边云环境中的碳感知调度模拟
layer: 4
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - container-orchestration-edge
  - green-edge-scheduling
  - service-mesh-edge
tags:
  - Edge-Cloud
  - Carbon-Aware Scheduling
  - Kubernetes
  - 绿色计算
  - 调度模拟
target_paper:
  title: "EcoKube: Simulating Carbon-Aware Scheduling Policies in Heterogeneous Edge-Cloud Environments"
  authors:
    - Gonçalo Ferreira
    - Shashikant Ilager
  year: 2026
  doi: 10.1145/3802513.3803486
  url: https://arxiv.org/abs/2607.09318v1
---
# EcoKube：异构边云环境中的碳感知调度模拟

> **目标论文**：G. Ferreira and S. Ilager, *"EcoKube: Simulating Carbon-Aware Scheduling Policies in Heterogeneous Edge-Cloud Environments,"* in *Proc. 4th Int. Workshop on Testing Distributed Internet of Things Systems (TDIS '26, co-located with EuroSys 2026)*, 2026, doi: `10.1145/3802513.3803486` (arXiv:2607.09318).

## 1. 真实痛点：为什么默认 Kubernetes 调度器算不清“边云碳账本”？

当企业把 AI 推理、视频分析与批处理流水线部署到跨地域的“边缘站点 + 区域中心云”联邦 Kubernetes 集群时，同一个 Pod 被调度到哪台节点、在哪个时刻启动，产生的真实碳排放可相差数倍。这是因为分布式边云基础设施同时存在三重异构变量：

1. **电网碳强度（Carbon Intensity, $\text{CI}$）的时空剧烈差异**：北欧水电/核电区域或午间光伏充沛站点的电网 $\text{CI}$ 可低至 $30 \sim 80\text{ gCO}_2/\text{kWh}$，而同一时刻依赖燃煤调峰的区域电网 $\text{CI}$ 高达 $500 \sim 750\text{ gCO}_2/\text{kWh}$。
2. **站点基础设施能效（PUE）落差**：大型液冷云数据中心的电源使用效率 $\text{PUE}$（站点总耗电 / IT 设备耗电）可做到 $1.10 \sim 1.20$，而散热简陋的户外机柜式边缘站点 $\text{PUE}$ 常在 $1.50 \sim 1.90$。
3. **底层芯片能效非线性异构**：边缘低功耗 ARM/NPU 节点与云端高主频 x86/GPU 服务器的空载静默功耗 $P_{\text{idle}}$、满载功耗 $P_{\max}$ 及执行同一任务的耗时截然不同——**“单机瞬时功耗低”绝不等于“任务总耗电低”，更不等于“总碳排低”**。

与此同时，工程界与学术界虽然提出了空间迁移（Spatial Shifting）、时间弹性推迟（Temporal Elasticity）以及 KEIDS、KCSS（基于 TOPSIS）等多种碳感知调度算法，但如果在真实跨地域 K8s 集群上盲目上线测试，不仅电网天气不可复现（昨天晴天今天阴天，没法公平对比两个调度器），还极易因跨广域网调度造成 SLA 违约。而传统云仿真器（如 CloudSim）又缺乏对 Kubernetes Pod 资源请求模型、站点级 PUE 与时变电网碳轨迹的统一确定性建模。**EcoKube** 正是为填补这一预部署评测空白而设计的确定性事件驱动模拟器。

---

## 2. EcoKube 架构、物理能耗-碳排模型与对比基线

### 2.1 事件驱动确定性模拟流水线

EcoKube 将多站点异构边云集群抽象为可重放的离散事件系统，允许研发人员在不改动底层设施模型的前提下，通过自定义策略钩子（Custom Policy Hooks）热插拔调度逻辑：

```text
输入配置层 (完全确定性可复现种子)
 ├─ 1. 联邦集群拓扑: 边缘站点 / 云区域 r ∈ R, 各站点 PUE_r 及网络延迟矩阵
 ├─ 2. 异构节点画像: 节点 n ∈ N_r 的 CPU/Mem/加速器容量、P_idle,n、P_max,n 与算力倍率 s_n
 ├─ 3. 时变电网轨迹: 各区域历史/合成碳强度时间序列 CI_r(t) [gCO2/kWh]
 └─ 4. 工作负载流:   Pod/Batch 任务流 (到达时刻 t_arr, 资源请求 req, 基准工作量 W, 截止期 D)
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ EcoKube 事件驱动核心引擎 (Event-Driven Deterministic Simulator)          │
│   事件队列: [TaskArrival] ──> 触发 Policy Hook ──> [PodScheduled]       │
│            ──> 动态更新节点利用率 u_n(t) 与分片积分碳排 ──> [PodFinish] │
├─────────────────────────────────────────────────────────────────────────┤
│ 可插拔调度策略对比层 (Pluggable Scheduling Policies)                     │
│  • Default K8s Scheduler (LeastRequested / BalancedAllocation, 无碳感知)│
│  • KEIDS (基于整数规划 ILP 最小化能耗、碳足迹与容器共置干扰)             │
│  • TOPSIS / KCSS (基于多属性理想解距离对节点资源与功耗综合排序)         │
│  • EcoKube Heterogeneity-Aware Reference Policy (联合硬件能效×PUE×CI)   │
└─────────────────────────────────────────────────────────────────────────┘
          │
          ▼
输出量化评估指标: 总碳排 (gCO2)、IT 与设施总能耗 (Wh)、平均/P99 任务周转时延、违约率与利用率
```

### 2.2 异构边云碳排核算的核心方程

在 EcoKube 中，把一个基准计算工作量为 $W$（例如标准参考核上的 CPU 秒）的容器任务放置到位于区域 $r$ 的异构节点 $n$ 上执行时，总碳足迹由四步耦合决定：

1. **异构执行时长缩放**：设节点 $n$ 相对于参考核的微架构处理速度倍率为 $s_n$，任务实际占用时长为：

    $$\Delta t_{n} = \frac{W}{s_n}$$

2. **节点增量与静默分摊功率**：设节点在时刻 $t$ 的资源利用率为 $u_n(t) \in [0, 1]$，节点瞬时 IT 功率为：

    $$P_n\big(u_n(t)\big) = P_{\text{idle}, n} + \big(P_{\max, n} - P_{\text{idle}, n}\big) \cdot f_{\text{pwr}}\big(u_n(t)\big)$$

    （线性或分段凸功耗曲线 $f_{\text{pwr}}$；注意当一台空载高功耗服务器被单个小 Pod 唤醒或阻止休眠时，$P_{\text{idle}, n}$ 会带来巨大的固定功耗税；反之若节点已处于活跃态，新 Pod 的**边际增量功率**为 $\Delta P_n$）。
3. **计入站点 PUE 后的设施级实际耗电**：制冷与配电损耗将 IT 耗电放大 $\text{PUE}_r$ 倍：

    $$E_{\text{facility}}(n, t_0, t_0+\Delta t_n) = \text{PUE}_r \cdot \int_{t_0}^{t_0 + \Delta t_n} \Delta P_n(t)\,\mathrm{d}t$$

4. **耦合时变电网碳强度 $\text{CI}_r(t)$ 的真实碳排放**：

    $$C_{\text{task}}(n, t_0) = \text{PUE}_r \cdot \int_{t_0}^{t_0 + \Delta t_n} \Delta P_n(t) \cdot \text{CI}_r(t)\,\mathrm{d}t$$

EcoKube 内置的**异构感知参考调度策略（Heterogeneity-Aware Reference Policy）**正是直接针对上述乘积项 $\text{PUE}_r \times \text{CI}_r(t) \times (\Delta P_n / s_n)$ 在满足资源容量与任务延迟/时间窗口约束下搜寻边际碳排最低的（节点，启动时刻）组合，而不是只看单维度电网 $\text{CI}_r(t)$ 或只看节点 CPU 剩余率。

---

## 3. 手算算例：为什么“只看低功耗边缘芯片”或“只看低 PUE 云”都会算错？

假设一个边缘 AI 批处理推理 Pod 到达，基准计算量为 $W = 3600\text{ core}\cdot\text{s}$，允许在 $30$ 分钟内完成，现有三个候选放置节点（均已开机运行基础守护进程，考虑放入该 Pod 带来的边际功率增量 $\Delta P_n$）：

| 候选节点 | 算力倍率 $s_n$ | 执行耗时 $\Delta t_n = W/s_n$ | 边际 IT 功率 $\Delta P_n$ | 站点 $\text{PUE}_r$ | 当期电网碳强度 $\text{CI}_r$ |
|----------|----------------|-------------------------------|---------------------------|---------------------|------------------------------|
| **节点 A（户外老旧 ARM 边缘盒）** | $0.5\times$ | $7200\text{ s}\ (2.0\text{ h})$ | $12\text{ W}$ | $1.70$ | $550\text{ gCO}_2/\text{kWh}$ |
| **节点 B（火电区现代 x86 云节点）** | $2.0\times$ | $1800\text{ s}\ (0.5\text{ h})$ | $65\text{ W}$ | $1.15$ | $600\text{ gCO}_2/\text{kWh}$ |
| **节点 C（绿电区区域边缘服务器）** | $1.2\times$ | $3000\text{ s}\ (0.833\text{ h})$ | $36\text{ W}$ | $1.35$ | $120\text{ gCO}_2/\text{kWh}$ |

逐一核算三者的真实设施耗电 $E_{\text{facility}}$ 与总碳排放 $C_{\text{task}}$：

1. **节点 A（瞬时功率最低仅 $12\text{ W}$，但跑得慢 + PUE 差 + 高碳电网）**：
    - 已经超时（$120\text{ min} > 30\text{ min}$ 截止期，首先违反 SLA）；
    - 即便不超时，IT 能耗 $= 12\text{ W} \times 2.0\text{ h} = 24.0\text{ Wh}$，乘 PUE 后设施耗电 $= 24.0 \times 1.70 = 40.8\text{ Wh} = 0.0408\text{ kWh}$；
    - 碳排放 $C(A) = 0.0408 \times 550 = \mathbf{22.44\text{ gCO}_2}$。
2. **节点 B（默认性能优先 / 低 PUE 云调度器最爱选的节点，15 分钟算完）**：
    - IT 能耗 $= 65\text{ W} \times 0.5\text{ h} = 32.5\text{ Wh}$，乘 PUE 后设施耗电 $= 32.5 \times 1.15 = 37.375\text{ Wh} = 0.037375\text{ kWh}$（注意：虽然功率 $65\text{ W}$ 远高于 A，但因速度快且 PUE 低，总设施耗电反而比节点 A 少！）；
    - 但因处于高碳火电区（$600\text{ gCO}_2/\text{kWh}$），碳排放 $C(B) = 0.037375 \times 600 = \mathbf{22.43\text{ gCO}_2}$。
3. **节点 C（EcoKube 异构碳感知策略选中，耗时 50 分钟？等等——检查截止期！）**：
    - 注意看截止期约束：若任务硬截止期是 $30\text{ min} = 1800\text{ s}$，节点 C 单核跑需 $3000\text{ s}$ 会违约；若该批处理任务支持 2 核并行（$s_C' = 2.4\times \Rightarrow \Delta t_C = 1500\text{ s} = 25\text{ min} \le 30\text{ min}$，双核边际功率 $\Delta P_C' = 68\text{ W}$）：
    - IT 能耗 $= 68\text{ W} \times (1500/3600)\text{ h} = 28.33\text{ Wh}$，乘 PUE 后设施耗电 $= 28.33 \times 1.35 = 38.25\text{ Wh} = 0.03825\text{ kWh}$；
    - 碳排放 $C(C) = 0.03825 \times 120 = \mathbf{4.59\text{ gCO}_2}$！

**算例结论**：节点 C 的设施总耗电（$38.25\text{ Wh}$）其实略高于云节点 B（$37.38\text{ Wh}$）——**单纯最小化能耗的调度器会误选节点 B，而耦合了 $(\text{硬件速度}, \text{PUE}, \text{CI})$ 的 EcoKube 碳感知策略选出节点 C，在严守 30 分钟截止期的同时把碳排放从 $22.43\text{ gCO}_2$ 砍到 $4.59\text{ gCO}_2$（下降 79.5%）**。

---

## 4. 原论文基准对比与实验结论

Ferreira 与 Ilager 在 EcoKube 中使用合成批处理与异构边云工作负载，将所提出的异构感知参考策略与三类代表性调度器做了可复现横评：
1. **Default Kubernetes Scheduler**：完全忽略能耗、PUE 与电网 $\text{CI}$，在跨区域异构集群上产生最高的碳排放基线；
2. **KEIDS（Kubernetes-Based Energy and Interference Driven Scheduler）**：基于整数线性规划（ILP）联合优化能耗、碳排与共置干扰，但在大规模频繁到达场景下 ILP 求解开销随节点与容器规模快速攀升；
3. **TOPSIS / KCSS（Kubernetes Container Scheduling Strategy）**：采用多准则理想解距离排序，能平衡资源利用率与功耗，但若未精细刻画异构芯片执行时长缩放与站点 PUE 乘积，在强异构混合集群中仍次优于显式建模边际任务碳积分的参考策略。

实验证明 EcoKube 能够在零硬件试错成本下，精确暴露不同碳感知策略在**减碳收益、任务排队延迟拉伸与求解耗时**三者间的真实权衡曲线。

---

## 5. 适用边界与工程局限

1. **有状态与数据密集型负载的跨区迁移带宽碳税**：把计算容器从高碳边缘站点调度到千里之外的低碳区域时，如果需要同步搬运数 GB 的视频流或模型检查点，**广域网路由器转发能耗与传输延迟往往会抵消目标站点的绿电收益**，且可能触犯 GDPR 等数据驻留边界。因此跨区空间碳调度主要适用于**输入体积小、计算强度高（高算术强度）的无状态任务**。
2. **模拟器功耗模型对硬件并发争用的简化**：离散事件模拟器通常依据 CPU/GPU 利用率查表估算功耗，难以 100% 还原真实多租户容器争抢内存带宽、末级缓存（LLC）缺失以及散热风扇非线性调速带来的瞬态功耗毛刺。在 EcoKube 筛选出最优策略后，上线前仍需接 Prometheus/Kepler（基于 eBPF 与 RAPL 硬件能耗计数器）做影子集群实测校准。
3. **ILP 与全局状态同步在弱网边缘的延迟约束**：真实边缘节点可能处于间歇连接状态，调度器设计必须容忍远端站点碳强度与资源指标的分钟级陈旧度。

---

## 参考文献

[1] G. Ferreira and S. Ilager, "EcoKube: Simulating Carbon-Aware Scheduling Policies in Heterogeneous Edge-Cloud Environments," in *Proc. TDIS '26 (EuroSys Workshop)*, 2026, doi: 10.1145/3802513.3803486 (arXiv:2607.09318).  
[2] K. Kaur, S. Garg, G. Kaddoum, S. H. Ahmed, and M. Atiquzzaman, "KEIDS: Kubernetes-Based Energy and Interference Driven Scheduler for Industrial IoT in Edge-Cloud Ecosystem," *IEEE Internet of Things Journal*, vol. 7, no. 5, pp. 4228–4237, May 2020.  
[3] W. A. Hanafy et al., "CarbonScaler: Leveraging Cloud Workload Elasticity for Optimizing Carbon-Efficiency," *Proc. ACM Meas. Anal. Comput. Syst. (SIGMETRICS)*, vol. 7, no. 3, Dec. 2023.
