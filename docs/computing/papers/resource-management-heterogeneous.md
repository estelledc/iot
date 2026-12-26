---
schema_version: '1.0'
id: resource-management-heterogeneous
title: 异构边缘环境下的资源管理
layer: 4
content_type: survey
difficulty: advanced
reading_time: 28
prerequisites:
  - edge-computing-survey
  - task-offloading-drl
  - container-orchestration-edge
tags:
- 异构计算
- 资源调度
- GPU
- FPGA
- NPU
- 缓存
- DVFS
- QoS
---
# 异构边缘环境下的资源管理

在一台典型的车间级异构边缘节点（如搭载 9 核/16 核 ARM/x86 CPU、18–32 GB 统一内存与嵌入式 GPU/NPU 的工控服务器）上，往往同时混部着资源画像截然相反的工作负载：激光雷达点云体素滤波与 SLAM 状态估计吃满多核 CPU，几乎不用 NPU；多路相机目标检测重度依赖 NPU/GPU 张量核与内存带宽，仅占极少 CPU；时序特征压缩与本地归档则以磁盘 I/O 与内存缓冲为主。

如果直接套用传统单维槽位（Slot）或仅按 CPU 核数做最大最小公平分配（Max-Min Fairness），立刻会出现严重的**互补资源饿死与硬件碎片化**：重 CPU 任务把核数占满导致高价购置的 NPU 长期闲置，或者 Kubernetes 原生 `Device Plugin` 按“整卡整数 `1`”排他分配，令单个轻量检测容器霸占整块边缘加速器。异构边缘资源管理必须打通三层机制：**底层异构算力的细粒度虚拟化抽象**、**中层多维主导资源公平分配（DRF）与实时截止期联合调度**、以及**顶层共享内存总线下的多租户 QoS 隔离**。

---

## 1 异构硬件画像与容器虚拟化抽象

边缘侧常见四类计算单元在并行粒度、上下文切换开销与内存隔离能力上差异巨大，决定了它们能否按毫秒级时间片共享：

| 计算单元 | 代表边缘芯片 | 架构特长 | 细粒度切分与共享机制 | 上下文切换/重配置代价与隔离短板 |
|---------|------------|---------|-------------------|-------------------------------|
| **通用 CPU**（大小核） | Cortex-A78AE / Xeon-D | 复杂控制流、分支密集逻辑、协议解析 | Linux `cgroup v2`（`cpu.max` 配额 / `cpuset` 绑核） | 微秒级抢占；共享末级缓存（LLC）存在跨核噪声干扰 |
| **嵌入式/边缘 GPU** | Jetson Orin iGPU / L4 | SIMT 大规模并行浮点与矩阵运算，算子生态最全 | 时间片轮转（Time-Slicing）、**CUDA MPS**（多进程共享计算引擎）[1] | **注意**：边缘端 Jetson iGPU **不支持**数据中心 A100/H100 的硬件 **MIG** 物理分区；MPS 下单进程触发非法访存（GPU Fault）会连带杀死同上下文所有租户进程 |
| **专用 NPU / TPU** | 昇腾 Ascend 310B / RK3588 NPU / Hailo-8 | 定点 INT8/INT16 脉动阵列，高能效比（$3\text{--}10\ \text{TOPS/W}$） | 厂商驱动多核绑定（如 RK3588 3 核 NPU 独立绑核）或运行时队列复用 | 单个编译后子图一旦下发硬件队列通常**不可在中途抢占**，长模型帧会阻塞高优短帧 |
| **现场可编程门阵列（FPGA）** | AMD Zynq UltraScale+ MPSoC | 确定性纳秒级流水线、自定义总线协议、硬实时信号滤波 | 静态分区（多 IP 核固化）或动态部分重配置（Partial Reconfiguration） | 烧录动态分区 Bitstream 耗时长达 **$5\text{--}50\ \text{ms}$**，绝不能像 CPU 一样做毫秒级时间片切换 |

### K8s / KubeEdge 异构资源暴露与调度数据流

```mermaid
flowchart LR
    HW["底层异构硬件<br/>CPU · LPDDR · iGPU/NPU · NVMe"] -->|"驱动探测 /dev/nvhost*<br/>/dev/accel*"| DP["Device Plugin / CDI 代理<br/>(gRPC ListAndWatch & Allocate)"]
    DP -->|"向 Kubelet 上报扩展容量<br/>如 example.com/npu-slice: 100"| KL["边缘 Kubelet / EdgeCore"]
    KL -->|"NodeStatus 心跳同步"| Sched["多维异构调度器<br/>(DRF 公平拼箱 + EDF 截止期过滤)"]
    Sched -->|"绑定 Pod 资源配额<br/>(CPU + RAM + NPU Slice)"| Pod["业务容器启动<br/>cgroup v2 限核 + 注入设备句柄与显存配额"]
```

原生 Kubernetes `Device Plugin` [2] 仅支持整数标量上报（如 `nvidia.com/gpu: 1`）。在边缘混部生产环境中，通常在插件层将单块 NPU/GPU 虚拟化注册为 `100` 个算力时间片单位（如 `edge.io/npu-pct: 100`）与显存单位（`edge.io/vram-mb: 4096`），配合调度器扩展（Scheduler Extender 或开源 HAMi 虚拟化层）拦截 API 调用以实施软硬件配额限制。

---

## 2 多维异构公平调度：主导资源公平（DRF）模型与手算算例

当多个边缘工作流同时竞争 **CPU、内存（RAM）与加速器（NPU/GPU）** 等多种不可通约的异构资源时，如何定义“公平”且不浪费硬件？Ghodsi 等人在 NSDI 2011 提出的 **主导资源公平算法（Dominant Resource Fairness, DRF）** [3] 是多维异构资源分配的理论基石。

### 2.1 DRF 数学形式化

设一台异构边缘节点拥有 $m$ 类可分配资源，总可用容量向量为：

$$
\mathbf{C} = (C_1, C_2, \dots, C_m)
$$

共有 $n$ 个活跃业务流（租户），业务 $i \in \{1, \dots, n\}$ 每运行 1 个并发工作实例（Task/Pod）所需的资源向量为 $\mathbf{d}_i = (d_{i,1}, d_{i,2}, \dots, d_{i,m})$：

1. **归一化单实例占比与主导资源（Dominant Resource）**：
    业务 $i$ 的单个实例在资源维度 $r$ 上占全机总容量的比例为 $u_{i,r} = \frac{d_{i,r}}{C_r}$。其中占比最高的那一类资源称为业务 $i$ 的**主导资源** $r^*_i$：

    $$
    r^*_i = \arg\max_{r \in \{1,\dots,m\}} \left(\frac{d_{i,r}}{C_r}\right), \qquad u^*_i = \max_{r \in \{1,\dots,m\}} \left(\frac{d_{i,r}}{C_r}\right)
    $$

2. **主导份额（Dominant Share）与优化目标**：
    若系统为业务 $i$ 分配 $x_i$ 个实例，其获得的**主导份额**为 $s_i(x_i) = x_i \cdot u^*_i$。DRF 通过字典序最大化所有业务中的最小主导份额（Lexicographical Max-Min），在硬件物理容量硬约束下求解分配向量 $\mathbf{x} = (x_1, \dots, x_n)$：

    $$
    \max_{\mathbf{x} \ge \mathbf{0}}\ \min_{i \in \{1,\dots,n\}} s_i(x_i) \qquad \text{s.t.}\quad \sum_{i=1}^{n} x_i d_{i,r} \le C_r,\quad \forall r \in \{1,\dots,m\}
    $$

Ghodsi 等人证明，DRF 同时满足四项关键博弈性质 [3]：
- **共享激励（Sharing Incentive）**：每个租户获得的资源不低于将整机物理静态均分 $1/n$（即 $s_i \ge 1/n$）所能运行的实例数；
- **防策略欺骗（Strategy-Proofness）**：任何租户故意虚报自己不需要的辅助资源需求（如重 CPU 任务谎报需要更多 NPU），都**无法**分到更多实例，只会降低自身分配量；
- **无嫉妒（Envy-Freeness）**与**帕累托最优（Pareto Efficiency）**：在不削减其他租户实例的前提下无法再多塞进任何一个新实例。

### 2.2 不跳步手算算例：CPU + RAM + NPU 三维边缘拼箱

设某工控边缘节点扣除系统预留后的净可用容量向量为：

$$
\mathbf{C} = \left(9\ \text{CPU Cores},\ 18\ \text{GB RAM},\ 100\%\ \text{NPU Time-Slice}\right)
$$

节点上需并发调度两类持续到达的流式计算任务：
- **业务 A（激光雷达点云配准 + 滤波）**：单实例需求 $\mathbf{d}_A = (3\ \text{CPU},\ 2\ \text{GB},\ 10\%\ \text{NPU})$；
- **业务 B（多路高清相机目标检测）**：单实例需求 $\mathbf{d}_B = (1\ \text{CPU},\ 4\ \text{GB},\ 25\%\ \text{NPU})$。

**第一步：识别各自的主导资源**
- 业务 A 单实例各维占比：$\text{CPU} = \frac{3}{9} = \frac{1}{3}\ (33.3\%)$，$\text{RAM} = \frac{2}{18} = \frac{1}{9}\ (11.1\%)$，$\text{NPU} = \frac{10}{100} = \frac{1}{10}\ (10.0\%)$。最大项为 CPU，故 **A 的主导资源是 CPU**，$u^*_A = \frac{1}{3}$，$s_A = \frac{1}{3}x_A$。
- 业务 B 单实例各维占比：$\text{CPU} = \frac{1}{9}\ (11.1\%)$，$\text{RAM} = \frac{4}{18} = \frac{2}{9}\ (22.2\%)$，$\text{NPU} = \frac{25}{100} = \frac{1}{4}\ (25.0\%)$。最大项为 NPU，故 **B 的主导资源是 NPU**，$u^*_B = \frac{1}{4}$，$s_B = \frac{1}{4}x_B$。

**第二步：求连续松弛理想平衡解**
令双方主导份额相等 $s_A = s_B$：

$$
\frac{1}{3} x_A = \frac{1}{4} x_B \implies x_A = \frac{3}{4} x_B
$$

代入三维硬件容量不等式检查哪一维最先饱和：
- CPU 约束：$3 x_A + 1 x_B = 3\left(\frac{3}{4}x_B\right) + x_B = \frac{13}{4}x_B \le 9 \implies x_B \le \frac{36}{13} \approx 2.77$；
- RAM 约束：$2 x_A + 4 x_B = \frac{6}{4}x_B + 4 x_B = \frac{11}{2}x_B \le 18 \implies x_B \le \frac{36}{11} \approx 3.27$；
- NPU 约束：$10 x_A + 25 x_B = 7.5 x_B + 25 x_B = 32.5 x_B \le 100 \implies x_B \le \frac{100}{32.5} = \frac{40}{13} \approx 3.08$。

CPU 最先触顶，理想连续解为 $x_A = \frac{27}{13} \approx 2.08,\ x_B = \frac{36}{13} \approx 2.77$，此时双方主导份额均达到 $s_A = s_B = \frac{9}{13} \approx \mathbf{69.2\%}$，远高于“一人分半台机器”的 $50\%$ 静态切分基线！

**第三步：离散容器渐进填充（Progressive Filling）逐轮调度跟踪**
在真实容器编排中实例数必须为整数，调度器每轮挑选**当前主导份额 $s_i$ 最小**且剩余资源放得下的业务启动 1 个 Pod：

| 调度轮次 | 调度前 $(s_A,\ s_B)$ | 选中业务 | 更新后实例数 $(x_A,\ x_B)$ | 累计已用资源 $(\text{CPU},\ \text{RAM},\ \text{NPU})$ | 剩余可用资源 |
|---------|---------------------|---------|--------------------------|-----------------------------------------------------|------------|
| 初始 | $(0.0\%,\ 0.0\%)$ | — | $(0,\ 0)$ | $(0,\ 0\ \text{GB},\ 0\%)$ | $(9,\ 18\ \text{GB},\ 100\%)$ |
| 第 1 轮 | $(0.0\%,\ 0.0\%)$ | 选 **A** | $(1,\ 0)$ | $(3,\ 2\ \text{GB},\ 10\%)$ | $(6,\ 16\ \text{GB},\ 90\%)$ |
| 第 2 轮 | $(33.3\%,\ 0.0\%)$ | $s_B < s_A$，选 **B** | $(1,\ 1)$ | $(4,\ 6\ \text{GB},\ 35\%)$ | $(5,\ 12\ \text{GB},\ 65\%)$ |
| 第 3 轮 | $(33.3\%,\ 25.0\%)$ | $s_B < s_A$，选 **B** | $(1,\ 2)$ | $(5,\ 10\ \text{GB},\ 60\%)$ | $(4,\ 8\ \text{GB},\ 40\%)$ |
| 第 4 轮 | $(33.3\%,\ 50.0\%)$ | $s_A < s_B$，选 **A** | $(2,\ 2)$ | $(8,\ 12\ \text{GB},\ 70\%)$ | $(1,\ 6\ \text{GB},\ 30\%)$ |
| 第 5 轮 | $(66.7\%,\ 50.0\%)$ | $s_B < s_A$，选 **B** | **$(2,\ 3)$** | **$(9,\ 16\ \text{GB},\ 95\%)$** | **$(0,\ 2\ \text{GB},\ 5\%)$** |

第 5 轮结束后 CPU 剩余 `0` 核，A 与 B 均无法再扩容，调度收敛于 **2 个点云 Pod + 3 个视觉检测 Pod**。对比可见：若采用粗糙的“按 CPU 静态对半分（各 4.5 核）”，业务 A 只能起 1 个实例（浪费 1.5 核），业务 B 起 4 个实例在 NPU 撞满 100% 后白占 CPU，总实例产出仅 `(1, 4)` 且点云业务严重饥饿；DRF 则达成了 **CPU $100\%$、NPU $95\%$、RAM $88.9\%$** 的高密互补装配。

---

## 3 截止期感知调度、边缘缓存与多租户 QoS 分级

公平性（DRF）只能解决吞吐期的资源配额，而工业控制与车联网任务还带有硬截止期（Deadline）。生产边缘资源管理器采用**“先按 QoS 关键级硬隔离，同级内部做 DRF / EDF 调度”**的双层架构：

### 3.1 四级混合关键度（Mixed-Criticality）QoS 控制矩阵

| QoS 等级 | 典型边缘负载 | 延迟目标 | CPU 与内核调度策略 | 加速器与内存保障 | 过载抢占权限 |
|---------|------------|---------|------------------|----------------|------------|
| **L0 Critical（安全关键）** | 急停联锁、运动控制回路 | $< 2\text{--}5\ \text{ms}$（零抖动） | `isolcpus` 独占物理大核 + `PREEMPT_RT` `SCHED_FIFO` 实时优先级 | `mlockall` 锁死物理页禁用 Swap；独立 MCU 或专用硬件通道 | 最高（永不参与节能降频或超卖） |
| **L1 Guaranteed（实时业务）** | 产线在线视觉质检、SLAM | $10\text{--}30\ \text{ms}$（P99） | K8s `Guaranteed` QoS（整数绑核）+ 截止期优先 **EDF** [4] | 预留 NPU 独立核心（如绑 RK3588 NPU Core 0）或 Jetson DLA 专用引擎 | 可抢占 L2/L3 队列与时间片 |
| **L2 Burstable（弹性分析）** | 区域聚合统计、特征落库 | $50\text{--}500\ \text{ms}$ | `cgroup` 保底权重 `cpu.weight` + **DRF** 多维动态配额 | 共享 GPU 时间片 / MPS，设显存硬上限防溢出 | 空闲时突发借用，高峰被限流 |
| **L3 Best-Effort（后台批任务）** | 样本压缩上传、夜间本地微调 | 分钟～小时级 | 仅吃空闲周期（`SCHED_IDLE`） | 仅在光伏高发或业务低谷期准入，随时可挂起 Checkpointing | 最低，内存吃紧时首选驱逐对象 |

### 3.2 调度算法与边缘协同缓存的工程取舍

- **启发式 vs 组合优化 vs 深度强化学习（DRL）调度**：在任务卸载与异构节点匹配问题（NP-Hard 混合整数规划 [5]）中，线上微秒～毫秒级调度主回路仍以确定性 **EDF + 带亲和约束的 Best-Fit / DRF** 为绝对主力；基于 PPO/DQN 的 DRL 调度器擅长捕捉时变无线信道与多跳负载耦合，但存在分布外（Out-of-Distribution）动作越界风险，生产中仅宜用作**慢时间尺度（秒～分钟级）的配额权重调优器**，外层必须包裹确定性准入控制（Admission Control）兜底。
- **边缘模型与数据缓存记账准则**：边缘节点本地 NVMe 空间有限，既要缓存高频调用的容器镜像层与 TensorRT `.plan` 权重（单个 100–800 MB，冷拉取耗时长达数十秒），又要缓存车端高精地图瓦片。评估缓存策略（如成本感知的 GDSF — Greedy-Dual-Size-Frequency，综合对象体积、获取延迟成本与访问频率）时，**必须同时考核字节命中率（Byte Hit Ratio，决定回源带宽节省）与冷启动惩罚削减率**，不能只看小对象凑出来的请求命中率。

---

## 4 失效边界与工程代价

1. **统一内存架构（UMA）下的内存总线“吵闹邻居（Noisy Neighbor）”盲区**：这是异构边缘 SoC 最隐蔽的 SLA 杀手。即便你用 `isolcpus` 把 CPU Core 0 物理独占分给 L1 实时任务、把 NPU 100% 独占分给视觉推理，再把剩余 CPU Core 4–7 分给 L3 后台日志 Gzip 压缩——由于**所有 CPU 核心与 GPU/NPU 共享同一条 128-bit LPDDR5 内存控制器总线**，后台 4 个核跑满大块 `memcpy` 会瞬间吃掉 30+ GB/s 内存带宽并污染末级缓存（LLC），直接令原本 $8\ \text{ms}$ 的 NPU 推理拉长至 **$14\text{--}18\ \text{ms}$**！工程缓解手段：对 L3 后台容器通过 `cgroup` 限制磁盘与内存吞吐线程数（压至 1–2 线程），并在支持的 ARMv8.4+/x86 服务器平台上启用 **ARM MPAM** 或 **Intel RDT（CAT/MBA）** 硬件级缓存分区与内存带宽限流。
2. **不可抢占加速器算子导致的优先级反转（Priority Inversion）**：当低优先级 L3 批处理任务刚向共享 GPU/NPU 提交了一个耗时 $45\ \text{ms}$ 的大分辨率特征提取 Kernel，高优先级 L1 质检请求在 $1\ \text{ms}$ 后到达，由于底层加速器硬件不支持执行中指令级抢占，L1 请求被迫在驱动队列里干等 $44\ \text{ms}$ 直至违约。应对方案：要么在硬件上做**物理引擎隔离**（如在 Jetson Orin 上将后台检测卸载到两颗独立的 **DLA 深度学习加速器**，把主 GPU 留给低延迟关键流 [6]），要么限制低优流的最大 Batch 尺寸以切碎单次 Kernel 占用时长。
3. **标量 TOPS 抽象失真**：不同异构芯片的“10 TOPS”不可等价代换（受算子支持度、片上 SRAM 容量与 INT8/FP16 精度约束影响，同一模型在 A 卡跑 $6\ \text{ms}$，在标称同算力的 B 卡因算子回退 CPU 可能跑 $35\ \text{ms}$）。跨机型集群调度不能按静态 TOPS 数字派单，必须以各机型上线前实测生成的 **`(Model_ID, Hardware_Profile) -> Latency_ms` 基准剖析表（Profiling Lookup Table）** 作为调度器的真实服务率输入。

---

## 参考文献

[1] NVIDIA Corporation, *CUDA Multi-Process Service (MPS) & Time-Slicing Architecture Documentation*, https://docs.nvidia.com/deploy/mps/.

[2] Kubernetes Authors, *Device Plugins and Container Device Interface (CDI) Specification*, Kubernetes Documentation, https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/.

[3] A. Ghodsi, M. Zaharia, B. Hindman, A. Konwinski, S. Shenker, and I. Stoica, "Dominant Resource Fairness: Fair Allocation of Multiple Resource Types," in *Proc. 8th USENIX Symposium on Networked Systems Design and Implementation (NSDI)*, 2011, pp. 323–336.

[4] C. L. Liu and J. W. Layland, "Scheduling Algorithms for Multiprogramming in a Hard-Real-Time Environment," *Journal of the ACM*, vol. 20, no. 1, pp. 46–61, Jan. 1973.

[5] Y. Mao, C. You, J. Zhang, K. Huang, and K. B. Letaief, "A Survey on Mobile Edge Computing: The Communication Perspective," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 4, pp. 2322–2358, Fourthquarter 2017.

[6] NVIDIA Corporation, *NVIDIA Deep Learning Accelerator (NVDLA) & Jetson Orin Architecture Technical Reference*, https://developer.nvidia.com/embedded/.

[7] W. Shi, J. Cao, Q. Zhang, Y. Li, and L. Xu, "Edge Computing: Vision and Challenges," *IEEE Internet of Things Journal*, vol. 3, no. 5, pp. 637–646, Oct. 2016.

[8] Z. Zhou, X. Chen, E. Li, L. Zeng, K. Luo, and J. Zhang, "Edge Intelligence: Paving the Last Mile of Artificial Intelligence With Edge Computing," *Proceedings of the IEEE*, vol. 107, no. 8, pp. 1738–1762, Aug. 2019.
