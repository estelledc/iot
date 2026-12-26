# 第四层：计算平台 (Computing Platforms)

## 本层解决的核心工程矛盾

传感器采集的数据经过无线空口（第二层）与网络协议（第三层）汇聚后，必须在合适的位置完成解析、状态聚合、规则判断与模型执行。全部回传云端会撞上**广域网数十至数百毫秒 RTT 抖动、海量原始视频/高频振动上行带宽成本爆炸、以及断网失控风险**；全部塞进现场终端又受限于 **MCU/嵌入式 SoC 的毫瓦至瓦级功耗预算与几十 KB 至几 GB 内存上限**。

计算平台层解决的就是**在终端、边缘网关、运营商 MEC / 区域雾节点与中心云之间，如何对算力、功耗、确定性实时响应与多租户安全隔离做定量切分与编排**。

| 计算层级 | 典型硬件与内存规模 | 确定性延迟量级 | 核心运行时与平台机制 |
|----------|--------------------|----------------|----------------------|
| **现场实时控制侧** | 多核 ARM Cortex-A/R + 工控机（512 MB – 8 GB RAM） | $10\ \mu\text{s} - 1\text{ ms}$（最坏有界） | Linux `PREEMPT_RT`、Unikernel、eBPF/XDP 内核态数据面 |
| **受限边缘网关侧** | 单板机 / 工业网关（256 MB – 4 GB RAM，eMMC 存储） | $1 - 20\text{ ms}$ | WebAssembly 沙箱、K3s/EdgeCore、EdgeX Foundry、SQLite/NATS |
| **近端边缘服务器 / MEC** | 路侧/基站服务器 + 嵌入式 GPU/NPU（8 – 64 GB RAM） | $5 - 30\text{ ms}$ | KubeEdge/OpenYurt、5G UPF 本地分流、动态批处理推理服务、MinIO |
| **区域雾节点与中心云** | 多机架异构集群（百 GB 级内存，受电网碳强度与 PUE 约束） | $30 - 200\text{ ms}$ | 跨集群 GitOps、流批存储分析、全局 DRL/MARL 卸载与碳感知调度 |

本层共收录 **29 篇**技术解析、架构横评与前沿论文精读，按系统栈自底向上划分为五个子技术栈。

---

## 全层系统栈与 29 篇卡片分类导览

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ 5. 任务卸载、异构资源管理与绿色碳感知调度                                    │
│    DRL 任务卸载 · 碳感知 MIMO-MEC MARL · 异构资源 DRF · 边缘目标检测负载均衡 │
│    绿色 DVFS 调度 · EcoKube 碳感知调度模拟                                   │
├──────────────────────────────────────────────────────────────────────────────┤
│ 4. 边缘数据存储、消息流处理与 AI 服务化                                      │
│    NATS vs Mosquitto · SQLite vs DuckDB · MinIO vs Ceph · Flink-on-Edge      │
│    边缘 AI 推理服务化                                                        │
├──────────────────────────────────────────────────────────────────────────────┤
│ 3. 边缘容器编排、微服务网格与可观测运维                                      │
│    边缘容器编排 · KubeEdge vs OpenYurt vs K3s · EdgeX Foundry · Serverless   │
│    边缘微服务 · 服务网格 Istio-lite · GitOps 边缘部署 · OpenTelemetry        │
├──────────────────────────────────────────────────────────────────────────────┤
│ 2. 内核态加速、实时操作系统与轻量隔离沙箱                                    │
│    实时 Linux PREEMPT_RT · eBPF/XDP 数据面 · WebAssembly 沙箱 · Unikernel    │
│    多租户边缘隔离                                                            │
├──────────────────────────────────────────────────────────────────────────────┤
│ 1. 云边端总体架构与新型计算范式                                              │
│    边缘计算综述 · 雾计算架构 · MEC 与 5G 融合 · 数字孪生计算 · Fog-LLM 协同  │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 一、云边端总体架构与新型计算范式（5 篇）

建立云-雾-边-端分层拓扑的定量延迟、排队与能耗账本，界定运营商 MEC、数字孪生状态同步及大语言模型下沉的系统架构边界。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [边缘计算与物联网综述](papers/edge-computing-survey.md) | 🟡 进阶 | 云边端三层延迟/带宽/能耗基线公式、计算卸载与资源管理谱系、边缘智能/联邦学习协同模式与工程落地瓶颈全景 |
| [雾计算：云与端之间的多层计算架构](papers/fog-computing-architecture.md) | 🟠 深入 | IEEE 1934 / OpenFog 多级层次拓扑、传输时延与 $M/M/1$ 排队延迟分流模型，以及雾节点过载反超云端 RTT 的临界条件 |
| [MEC 与 5G 深度融合：从标准到部署](papers/mec-5g-integration.md) | 🟠 深入 | ETSI GS MEC 003 架构、3GPP 5G 核心网 UPF 本地分流（UL CL / IPv6 Branching Point）N3/N6/N9 用户面路径与 AF 流量引导 |
| [数字孪生计算框架](papers/digital-twin-computing.md) | 🟡 进阶 | 物理实体与边缘孪生体的双向状态同步频率、网络时延 $\tau$ 引起的状态外推误差界 $\Delta x$ 与在线策略仿真闭环 |
| [Fog Computing 与大语言模型的互利架构愿景](papers/fog-computing-llm-vision.md) | 🔴 前沿 | SLM/LLM 经量化与 LoRA 下沉至雾节点的显存/带宽账本，以及利用 LLM 代码生成辅助雾应用动态编排与护栏边界（IEEE Computer 2026） |

### 二、内核态加速、实时操作系统与轻量隔离沙箱（5 篇）

向下贴近硬件与 Linux 内核，解决标准操作系统不可抢占调度抖动、内核网络协议栈拷贝开销大，以及传统容器/虚拟机在百兆内存边缘节点上过重或隔离不足的问题。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [实时 Linux PREEMPT_RT 在边缘计算中的应用](papers/realtime-linux-preempt-rt.md) | 🟡 进阶 | 硬中断线程化、`spinlock_t` 转优先级继承 `rt_mutex` 消除无界优先级反转、`isolcpus` 核隔离与 `cyclictest` 微秒级最坏延迟调优 |
| [eBPF/XDP 数据平面编程在 IoT 网关中的应用](papers/ebpf-xdp-dataplane.md) | 🟡 进阶 | 在 `sk_buff` 分配前通过网卡驱动 XDP 钩子线速过滤/聚合传感包、内核验证器安全边界与 BPF RingBuf 零拷贝交互开销 |
| [WebAssembly 边缘沙箱技术](papers/wasm-edge-sandbox.md) | 🟡 进阶 | 64 KiB 页线性内存边界检查与 Guard Page 隔离、WASI 能力安全模型、微秒至毫秒级冷启动与百 KB 级单实例内存账本 |
| [Unikernel 极简虚拟化在边缘的应用](papers/unikernel-minimal-vm.md) | 🟡 进阶 | Unikraft/MirageOS 单地址空间 LibOS 消除用户态/内核态切换、MB 级镜像毫秒启动，以及牺牲多进程与完整 POSIX 的适用边界 |
| [多租户边缘隔离技术](papers/multi-tenant-edge-isolation.md) | 🟡 进阶 | Linux namespaces + cgroups v2 配额、Kata/Firecracker MicroVM 独立内核页表与 Wasm SFI 在开销、攻击面及末级缓存（LLC）争用上的取舍 |

### 三、边缘容器编排、微服务网格与可观测运维（8 篇）

解决海量分散在 NAT 防火墙之后、频繁遭遇弱网断连的边缘节点如何托管容器负载、接入现场设备并维持无人值守自动化部署与故障可观测性。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [边缘容器编排技术：从 Docker 到轻量级运行时](papers/container-orchestration-edge.md) | 🟠 深入 | CRI 接口、containerd-shim 与 runc/crun/youki/Wasm shim 链路拆解，以及在 512 MB – 2 GB 边缘节点上的守护进程常驻内存账本 |
| [KubeEdge vs OpenYurt vs K3s：边缘 Kubernetes 方案对比](papers/kubeedge-openyurt-comparison.md) | 🟠 深入 | 原生 Kubelet 断网驱逐根因，KubeEdge MetaManager SQLite 离线自治、OpenYurt YurtHub 透明本地缓存与 K3s 独立轻集群的架构对比 |
| [EdgeX Foundry 深度解析：IoT 边缘中间件平台](papers/edgex-foundry-deep-dive.md) | 🟠 深入 | Device Service 南向抽象、Redis PubSub/NATS/MQTT 消息总线直通、eKuiper 流规则联动与容器裁剪内存优化 |
| [Serverless 边缘计算：事件驱动的物联网计算新范式](papers/serverless-edge.md) | 🟠 深入 | 边缘 FaaS 冷启动时延四阶段拆解、Keep-Alive 预热池驻留内存与冷启动命中率权衡，以及间歇连接下的有状态事件触发 |
| [边缘微服务架构：设计模式与实践](papers/microservice-edge.md) | 🟠 深入 | Protobuf/gRPC 与 JSON/REST 序列化开销对比、微服务拆分粒度导致的 Sidecar 内存乘数放大 $N \times M_{\text{proxy}}$ 与本地进程合并边界 |
| [服务网格 Istio-lite 在边缘的应用](papers/service-mesh-edge.md) | 🟠 深入 | Envoy 每 Pod Sidecar 内存与尾延迟税算例，对比 Istio Ambient（节点共享 `ztunnel` L4 代理）与 Linkerd2-proxy 在受限边缘的开销 |
| [GitOps 边缘部署实践](papers/gitops-edge-deployment.md) | 🟡 进阶 | 基于边缘主动 Pull 的 ArgoCD/Flux/Fleet 调谐循环（免公网入站端口）、配置漂移检测与断网升级失败自动回滚状态机 |
| [可观测性：OpenTelemetry 在边缘的实践](papers/opentelemetry-edge-observability.md) | 🟡 进阶 | OTLP Metrics/Traces/Logs 统一采集、边缘侧尾部采样（Tail Sampling）与批处理压缩的上行带宽预算计算及断网 WAL 缓存 |

### 四、边缘数据存储、消息流处理与 AI 服务化（5 篇）

解决高频传感数据在边缘闪存（eMMC/SD 卡）与有限内存上的高吞吐暂存、乱序时间窗口聚合以及多模型并发推理服务封装。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [边缘消息队列：NATS 与 Mosquitto 深度对比](papers/edge-message-queue-nats.md) | 🟡 进阶 | NATS 纯内存微秒级扇出与 JetStream Raft 持久化 `fsync` 成本，对比 Mosquitto 单线程事件循环在本地服务总线与南向接入的分工 |
| [边缘数据库：SQLite 与 DuckDB 实战](papers/edge-database-sqlite-duckdb.md) | 🟡 进阶 | SQLite B-Tree + WAL 行存高频点写与写放大账本，对比 DuckDB 列存向量化引擎在边缘批量时序聚合中的吞吐优势及闪存寿命保护 |
| [边缘存储：MinIO 与 Ceph-lite 方案](papers/edge-storage-minio-ceph.md) | 🟡 进阶 | Reed-Solomon $(k, m)$ 纠删码空间效率与校验算力开销手算，对比 3 副本 Ceph 在 3–5 节点微型边缘集群上的内存门槛与重构风暴 |
| [流处理 Flink-on-Edge 实践](papers/flink-on-edge-streaming.md) | 🟡 进阶 | Event-Time Watermark 乱序容忍窗口计算、JVM + RocksDB 状态检查点开销边界，以及何时应换用 C/Go/Rust 轻量流引擎（eKuiper/Arroyo） |
| [边缘 AI 推理服务化](papers/edge-ai-inference-serving.md) | 🟡 进阶 | 边缘 SoC Roofline 算术强度与显存带宽瓶颈、Triton/ONNX Runtime 动态批处理窗口吞吐-P99 时延折中及多模型热切换显存管理 |

### 五、任务卸载、异构资源管理与绿色碳感知调度（6 篇）

将“任务在哪算、分配多少功率/频率、何时利用光伏绿电或低电网碳强度窗口执行”转化为严格的数学优化与在线调度算法。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [深度强化学习驱动的计算卸载决策](papers/task-offloading-drl.md) | 🟠 深入 | 本地执行能耗 $E_{\text{local}} = \kappa f^2 C$ 与无线传输能耗 $E_{\text{tx}} = P_{\text{tx}} D/R$ 权衡模型、MDP/MARL 算法选型、DAG 依赖关键路径与实网漂移边界 |
| [碳感知 MEC 任务卸载与多智能体强化学习](papers/carbon-aware-mec-task-offloading-marl.md) | 🔴 前沿 | 多天线 MIMO-MEC 上行干扰与间歇绿电下的 DEC-POMDP 建模，CADDTO-PPO 参数共享去中心化功率与卸载控制（arXiv:2602.18797） |
| [异构边缘环境下的资源管理](papers/resource-management-heterogeneous.md) | 🟠 深入 | CPU/GPU/NPU/FPGA 异构算力画像、主导资源公平分配（DRF）多维配额手算算例与硬截止期抢占调度 |
| [异构边缘目标检测系统的多目标负载均衡](papers/edge-object-detection-load-balancing.md) | 🟠 深入 | 面向 Jetson/树莓派混部集群的“精度阈值过滤 + 时延-能耗加权评分”两阶段动态设备-模型对选择机制（arXiv:2603.15400） |
| [绿色边缘调度策略](papers/green-edge-scheduling.md) | 🟡 进阶 | CMOS 动态功耗 $P \propto \kappa f^3$ 与 DVFS 降频能效曲线推导、节点休眠合并冷唤醒代价及光伏电池 SoC 约束调度 |
| [EcoKube：异构边云环境中的碳感知调度模拟](papers/ecokube-carbon-aware-edge-cloud-scheduling.md) | 🟠 深入 | 耦合时变电网碳强度（CI）、站点 PUE 与异构硬件能耗曲线的确定性 Kubernetes 调度仿真及与 KEIDS/TOPSIS 对比（EuroSys TDIS 2026） |

---

## 按工程目标选读路线

- **全局架构与分层选型起步**：
  [边缘计算与物联网综述](papers/edge-computing-survey.md) → [雾计算架构](papers/fog-computing-architecture.md) → [MEC 与 5G 深度融合](papers/mec-5g-integration.md)
- **搭建工业实时控制器与高吞吐边缘网关底座**：
  [实时 Linux PREEMPT_RT](papers/realtime-linux-preempt-rt.md) → [eBPF/XDP 数据平面](papers/ebpf-xdp-dataplane.md) → [WebAssembly 边缘沙箱](papers/wasm-edge-sandbox.md) → [边缘数据库 SQLite 与 DuckDB](papers/edge-database-sqlite-duckdb.md)
- **构建跨广域网云边协同集群与设备中间件**：
  [边缘容器编排](papers/container-orchestration-edge.md) → [KubeEdge vs OpenYurt vs K3s](papers/kubeedge-openyurt-comparison.md) → [EdgeX Foundry 深度解析](papers/edgex-foundry-deep-dive.md) → [GitOps 边缘部署](papers/gitops-edge-deployment.md) → [OpenTelemetry 可观测性](papers/opentelemetry-edge-observability.md)
- **研究边缘计算卸载、异构调度与可持续碳优化算法**：
  [DRL 计算卸载决策](papers/task-offloading-drl.md) → [异构边缘资源管理](papers/resource-management-heterogeneous.md) → [绿色边缘调度](papers/green-edge-scheduling.md) → [碳感知 MEC MARL 卸载](papers/carbon-aware-mec-task-offloading-marl.md) → [EcoKube 碳感知调度模拟](papers/ecokube-carbon-aware-edge-cloud-scheduling.md)

---

## 与上下游各层的接口关系

- **向下承接 [第三层：网络协议](../network/index.md)**：云边控制面心跳（WebSocket/QUIC）、南向设备采集（MQTT/CoAP/OPC UA）以及计算卸载任务包的上行传输速率 $R$ 与抖动直接构成本层调度与离线自治的输入边界。
- **向上支撑 [第五层：边缘智能](../intelligence/index.md)**：第五层的模型量化、算子编译、视觉/大模型分割推理与联邦学习聚合，必须落在第四层提供的异构 GPU/NPU 资源隔离、推理服务批处理与容器/Wasm 运行时之上执行。
- **横向协同 [第六层：安全与隐私](../security/index.md) 与 [第七层：综合应用](../applications/index.md)**：多租户沙箱隔离（MicroVM/Wasm/cgroups）、eBPF 数据面过滤与第六层机密计算（TEE）、零信任认证深度耦合，共同为第七层自动驾驶车路协同、工业预测性维护与智慧能源系统提供有界延迟和高可用算力底座。
