---
schema_version: '1.0'
id: edge-computing-survey
title: 边缘计算与物联网综述
layer: 4
content_type: survey
difficulty: intermediate
reading_time: 32
prerequisites: []
tags:
  - 边缘计算
  - 物联网
  - 任务卸载
  - 边缘智能
  - 联邦学习
  - MEC
  - 云边端协同
  - 绿色边缘
---
# 边缘计算与物联网综述

## 1. 为什么纯集中式云计算撑不住现代物联网？

当物联网从“每小时上报几个字节温湿度”演进到工业视觉质检、车路协同感知、配电网差动保护与院内高频生命体征监护时，将全部原始传感流回传远端公有云数据中心处理的集中式架构会同时撞上三道物理硬墙：

1. **广域网光速与多跳排队延迟下界**：即使光纤直线传播速度也有约 $5\ \mu\text{s/km}$ 的物理底限，叠加接入网调度、城域汇聚、骨干路由与云网关负载均衡后，端到云往返时延（RTT）普遍处于 **$30 \sim 150\text{ ms}$**（蜂窝弱网或跨省路由下尾延迟常突破 $300\text{ ms}$）。而工业伺服运动控制、微电网孤岛保护与车路协同防碰撞要求确定性闭环在 **$1 \sim 20\text{ ms}$** 内完成。
2. **海量上行汇聚带宽与流量成本失控**：云数据中心原本为“下行读多、上行写少”（Web/视频点播）设计，而物联网是典型的**上行洪流**。一个中型制造车间若部署 64 路 $1080\text{p}@30\text{fps}$ 工业相机（H.264 码率约 $4\text{ Mbps/路}$，无损原始帧则高达 $1.49\text{ Gbps/路}$），仅压缩视频流全量上云就需持续占用 $256\text{ Mbps}$ 专线带宽，每月产生超过 $80\text{ TB}$ 上行流量，而其中 $99\%$ 以上的正常无缺陷帧对云端毫无存储价值。
3. **断网生存能力（Survivability）与数据主权边界**：矿井、远洋船舶、变电站及医院内网随时可能遭遇外网光缆中断，控制系统绝不能因断云而停摆；同时医疗影像、车间核心工艺参数与家庭音视频受数据合规约束，原始数据严禁离开本地物理安全域。

**边缘计算（Edge Computing）** 的本质，就是把计算、存储、模型推理与控制闭环下沉到数据源一跳至数跳之内的现场网关、基站侧服务器或园区微数据中心，用**近端有限且异构的算力**换取**有界低时延、数量级上行带宽削减、断网自治与原始数据不出域**。

---

## 2. 概念谱系与云-雾-边-端分层定量模型

### 2.1 Cloudlet、雾计算（Fog）与多接入边缘计算（MEC）的技术源流辨析

工业界与文献中常混用三个相近术语，它们的核心目标一致（算力前移），但切入视角、控制边界与标准体系不同：

| 范式名称 | 原始出处与标准化组织 | 物理部署位置 | 架构与控制面侧重点 |
|----------|----------------------|--------------|--------------------|
| **Cloudlet** | Satyanarayanan 等（CMU, 2009）[3] | Wi-Fi 接入点旁的“盒式微型数据中心” | 早期面向移动设备（AR/语音识别）通过虚拟机（VM）动态合成实现单跳计算卸载的学术奠基原型 |
| **雾计算（Fog Computing）** | Cisco（Bonomi 等, 2012）[4]；IEEE 1934-2018（OpenFog） | 从现场网关、园区路由器到区域汇聚节点的**多级连续层次** | 强调云与端之间的**N 层层次化协同**与东西向节点互通，不绑定特定电信接入制式 |
| **MEC（多接入边缘计算）** | ETSI ISG MEC（2014，GS MEC 003）[8] & 3GPP TS 23.501 / 23.548 | 运营商 4G/5G 基站（gNB）侧或园区本地核心网 UPF 出口 | 与蜂窝移动网络控制面/用户面深度耦合，通过 **5G UPF 本地分流（UL CL / Branching Point）** 在不出城域核心网处直接终结流量并暴露无线网络信息 API（RNIS） |

### 2.2 云-边-端端到端时延与带宽缩减账本

```text
[终端层 Device]            [现场边缘层 Edge Gateway]       [近端/运营商边缘 MEC/Fog]        [中心云 Cloud]
MCU / RTOS / 传感器        工控机 / 单板机 / PREEMPT_RT    基站侧服务器 / 园区 GPU 集群      超大规模数据中心
RAM: 10 KB ~ 16 MB         RAM: 512 MB ~ 16 GB             RAM: 16 GB ~ 256 GB               RAM: TB~PB 级
时延: < 1 ms 硬实时        时延: 1 ~ 10 ms 局域闭环        时延: 5 ~ 25 ms 区域协同          时延: 40 ~ 200 ms
职责: 采样/滤波/PID联锁    职责: 协议转换/流过滤/轻量推理  职责: 多路视觉融合/MEC卸载/FL聚合 职责: 大模型训练/长周期数仓
```

对任意数据量为 $D_{\text{in}}$（bits）、计算复杂度为 $C$（CPU cycles 或 FLOPs）、处理后输出特征/事件体积为 $D_{\text{out}}$ 的物联网任务，若放置在第 $k \in \{\text{dev}, \text{edge}, \text{cloud}\}$ 层执行，其端到端响应延迟为：

$$T_k = T_{\text{tx}}^{\text{up}}(D_{\text{in}}, R_k^{\text{up}}) + T_{\text{prop}, k} + T_{\text{queue}, k} + \frac{C}{F_k} + T_{\text{tx}}^{\text{down}}(D_{\text{out}}, R_k^{\text{down}})$$

定义边缘预处理的数据压缩率（或事件稀疏触发率）为 $\rho = D_{\text{out}} / D_{\text{in}}$。

**最小工程算例（智慧路口 16 路视频车路协同感知）**：
- 输入：16 路 $1080\text{p}@25\text{fps}$ 摄像机接入路侧边缘盒（局域千兆以太网 $R_{\text{edge}} = 1\text{ Gbps}$，传播+交换延迟 $0.5\text{ ms}$），单帧 JPEG/ROI 压缩输入 $D_{\text{in}} = 1.6\text{ Mbit}$（$200\text{ KB}$），目标检测模型单帧计算量 $C = 12\text{ GFLOPs}$，检测出的结构化目标框与轨迹输出仅 $D_{\text{out}} = 4\text{ Kbit}$（$500\text{ B}$，即压缩比 $\rho = 1 / 400 = 0.25\%$）。
- **方案 A（全量回传中心云 GPU）**：路口 5G 共享上行可用带宽 $R_{\text{cloud}}^{\text{up}} = 80\text{ Mbps}$，骨干网 RTT $T_{\text{prop}} = 35\text{ ms}$，云端 A100 单帧推理耗时仅 $1.5\text{ ms}$。
    - 但 16 路并发总上行需求 $= 16 \times 25 \times 1.6\text{ Mbit/s} = \mathbf{640\text{ Mbps}} \gg 80\text{ Mbps}$！上行链路直接拥塞崩溃；即便降帧到每秒仅传 3 帧（总速率 $76.8\text{ Mbps}$，利用率 $96\%$），单帧上行传输耗时 $1.6\text{ Mbit} / 80\text{ Mbps} = 20\text{ ms}$，加上排队延迟与 $35\text{ ms}$ RTT，端到端延迟高达 **$90 \sim 200\text{ ms}$**，高速车辆已驶出 $2.5 \sim 5.5\text{ m}$。
- **方案 B（路侧边缘计算节点 Jetson Orin，INT8 有效算力 $F_{\text{edge}} = 1.2\text{ TFLOPS}$ 分配给单路流）**：
    - 局域网入站传输 $1.6\text{ Mbit} / 1000\text{ Mbps} = 1.6\text{ ms}$ + 边缘推理 $12\text{ GFLOPs} / 1200\text{ GFLOPS} = 10.0\text{ ms}$ + RSU 广播 $1.5\text{ ms}$ = **端到端确定性延迟 $13.1\text{ ms}$**；
    - 上云仅回传结构化轨迹流：$16 \times 25 \times 4\text{ Kbit/s} = \mathbf{1.6\text{ Mbps}}$（**广域网上行带宽立省 $99.75\%$**）。

---

## 3. 四大核心技术支柱与核心方程

### 3.1 计算任务卸载（Computation Offloading）

计算卸载在“终端算力弱、电池紧”与“无线信道时变、边缘服务器排队”之间求解最优切分。按任务结构分为三类：
1. **二元卸载（0-1 Offloading）**：不可拆分的原子任务，决策变量 $x_i \in \{0, 1\}$ 决定整体留在终端本地还是发往边缘节点；
2. **部分卸载（Partial Offloading）**：数据并行型任务按比例 $\eta \in [0, 1]$ 切分本地执行 $(1-\eta)D_i$、卸载 $\eta D_i$，端到端耗时取两路并行最大值 $\max(T_{\text{loc}}, T_{\text{off}})$；
3. **有向无环图依赖卸载（DAG Offloading）**：由多个存在前驱输出依赖的子模块 $G = (\mathcal{V}, \mathcal{E})$ 组成（如 SLAM 前端特征提取 → 局部光束法平差 → 全局回环优化），若相邻子任务 $u \to v$ 被放置在不同物理节点，必须计入中间张量边通信代价 $e_{u,v} / R_{n(u), n(v)}$，优化目标为最小化关键路径完成时间（Makespan）。

在能量受限终端上，经典卸载目标联合最小化时延与终端能耗：

$$\min_{x, f, P_{\text{tx}}} \; \alpha \, T_{\text{total}} + (1 - \alpha)\, E_{\text{device}}, \quad \text{s.t. } T_{\text{total}} \le \tau_{\text{max}},\; E_{\text{device}} = (1-x)\kappa f^2 C + x P_{\text{tx}}\frac{D_{\text{in}}}{R}$$

由于多用户信道干扰耦合与离散放置变量使问题呈 NP-hard 且信道统计非平稳，求解方法已从离线凸松弛/李雅普诺夫漂移惩罚（Lyapunov Optimization）演进为在线深度强化学习（DQN/PPO/MARL）。

### 3.2 边缘运行时、容器编排与多租户资源管理

边缘节点不能照搬云数据中心动辄吃掉数 GB 内存的重量级基础设施栈，软件底座围绕“压减常驻开销 + 断网自治 + 安全隔离”重构：
- **异构轻量沙箱谱系**：从传统共享内核容器（`containerd + runc/crun` + `cgroups v2`）、硬件虚拟化微虚机（**Firecracker / Kata Containers**，强内核隔离，启动 $\sim 100\text{ ms}$，开销十余 MB）、单地址空间 **Unikernel**，一直下探到 **WebAssembly（WasmEdge / Wasmtime）**（百微秒至数毫秒冷启动，百 KB 级线性内存沙箱，天然适配边缘 Serverless FaaS）。
- **云边协同 Kubernetes 改造**：标准 Kubernetes 控制面与 Kubelet 假设数据中心内网低延迟全连通，边缘一旦断网超过 `node-monitor-grace-period`（默认 40s）就会触发 Pod 驱逐，且节点重启后无法从云端 API Server 拉取元数据恢复业务。**KubeEdge**（通过 `EdgeCore` 内置 `MetaManager` 本地 SQLite 持久化）与 **OpenYurt**（通过 `YurtHub` 透明拦截缓存 API 请求）实现了断网数天仍可本地重启自愈的**边缘离线自治**。
- **操作系统与内核数据面**：工业硬控制回路依赖主线 Linux **`PREEMPT_RT`** 将中断线程化、自旋锁替换为优先级继承互斥锁，把最坏调度抖动压入数十微秒；网关高频包过滤则借助 **`eBPF / XDP`** 在内核分配 `sk_buff` 之前零拷贝线速处置。

### 3.3 边缘智能（Edge Intelligence）：模型压缩与边云分割推理

文献将边缘与 AI 的交叉划分为 **AI for Edge**（用强化学习/图网络优化卸载、缓存与调度）与 **AI on Edge**（在受限边缘硬件上高效执行深度神经网络）[5][6]。在 AI on Edge 中，除 INT8/INT4 权重量化、结构化剪枝与知识蒸馏外，最具架构特色的是**边云/边端协同分割推理（Split Inference / Collaborative Intelligence）**：

以 Neurosurgeon [7] 等工作揭示的规律为例：深度网络不同层输出的特征张量体积差异极大。对于早期卷积网络（如 VGG/ResNet 前段），中间激活特征图往往比原始输入压缩图像还要大数倍（在浅层切分反而放大无线传输延迟！）；只有在激活张量体积显著坍缩的瓶颈层（Bottleneck Layer）切分，才能同时省终端算力与无线带宽。对现代端侧大语言模型（1B–8B SLM），则进一步演化为**端侧小草稿模型 + 近端边缘大模型投机采样（Speculative Decoding）**或跨多个局域边缘设备做张量/流水线并行协同解码。

### 3.4 边缘辅助分层联邦学习（Hierarchical Federated Learning）

当各院区、车队或工厂不愿上传原始隐私样本 $\{\mathcal{D}_i\}$ 时，联邦学习（FedAvg [9]）通过只上传模型参数更新实现协同训练：

$$\mathbf{w}^{(r+1)} = \sum_{i=1}^{K} \frac{|\mathcal{D}_i|}{\sum_j |\mathcal{D}_j|} \mathbf{w}_i^{(r, E)}$$

在物联网中直接搞“百万终端直连云端聚合”会死于广域网慢节点拖尾（Straggler Effect）与巨额上行流量。**客户端—边缘基站—云端（Client–Edge–Cloud）三层联邦架构**让终端先在局域高带宽下与边缘节点完成多次快速局部聚合，再由边缘节点与云端做稀疏全局聚合，实测可大幅削减广域网通信轮数。但其核心挑战在于：**不同现场传感器的严重非独立同分布（Non-IID）导致局部梯度方向发散、异构算力掉队，以及恶意终端发送梯度投毒（Poisoning）或攻击者从明文梯度反演重建原始输入图像（Gradient Inversion）**——必须搭配安全聚合（Secure Aggregation）、差分隐私噪声或个性化局部头（Personalized FL）使用。

---

## 4. 典型垂直行业系统的定量约束对照

| 行业场景 | 代表边缘负载 | 端到端延迟红线 | 上行连接与环境约束 | 核心边缘平台技术栈组合 |
|----------|--------------|----------------|--------------------|------------------------|
| **工业制造（IIoT）** | 伺服同步控制、高速表面视觉质检、轴承振动预测性维护 | 闭环控制 $\le 1\text{ ms}$；视觉剔除 $5 \sim 20\text{ ms}$ | 车间强电磁干扰、严禁外网依赖、存量 Modbus/PROFINET 多 | `TSN + OPC UA` + `PREEMPT_RT` 工控机 + `EdgeX Foundry` + `TensorRT` |
| **自动驾驶与车路协同（V2X）** | 盲区超视距多传感器目标融合、协同变道规划 | 安全预警 $\le 10 \sim 20\text{ ms}$ | 高速移动跨基站切换、单车每天 TB 级传感原始数据 | 车载异构 SoC + 5G `UPF UL-CL` + 路侧 `MEC` + `QUIC/DDS` |
| **智能电网与新能源** | 配网差动/孤岛保护、分布式光伏逆变器功率协调 | 保护跳闸 $3 \sim 10\text{ ms}$；调度秒级 | 站点偏远分散、户外无空调机柜宽温（$-40^\circ\text{C}\sim 70^\circ\text{C}$） | `IEEE 1588 PTP` 授时 + 硬件看门狗 RTOS/Linux + `KubeEdge` 离线自治 |
| **智慧医疗（IoMT）** | ICU 多模态生命体征异常报警、内窥镜/超声实时辅助检测 | 实时辅助 $15 \sim 50\text{ ms}$ | 院内隐私法规严禁患者明文影像出院区 | 院区私有边缘 GPU 节点 + 本地 `RAG/SLM` + 分层联邦学习 |

---

## 5. 真实工程失效边界与落地瓶颈

1. **物理暴露引发的硬件信任坍塌**：云数据中心有武装门禁与专职安保，而路灯杆上的边缘盒和楼道网关任何人都能用螺丝刀撬开插上调试串口、拔走未加密 SD 卡克隆容器镜像与模型权重。**没有安全启动（Secure Boot）、TPM/TEE 硬件根密钥密封与全盘加密（LUKS）的边缘节点，软件层权限配得再细也是裸奔**。
2. **弱网分区下的分布式状态脑裂（Split-Brain）**：边缘天然追求“断网自治”，但当断网期间本地边缘修改了设备控制参数，同时云端运维人员也下发了新阈值，网络恢复瞬间就会爆发双写冲突。边缘状态设计必须放弃跨广域网强一致分布式事务（如跨边云 2PC/Raft），改用**单向所有权划分**或 **CRDT（无冲突复制数据类型）+ 带物理时间戳的幂等覆盖策略**。
3. **异构 NPU 工具链碎片化税**：云端推理几乎由 CUDA 一统天下，而边缘侧充斥着昇腾 CANN、瑞芯微 RKNN、寒武纪、海思、高通 QNN、Coral EdgeTPU 等数十种私有编译器——同一个算子（如动态 shape Transformer Attention）换一块边缘盒子就可能回退到慢速 ARM CPU 软算，使纸面 TOPS 算力暴跌一个数量级。
4. **运维人力与碳能耗反噬**：管理 10,000 台分散在全国门店/路口的 4 核边缘小盒子，其故障换件、固件漂移与高 PUE 机柜散热损耗远比在液冷云中心管 200 台 64 核服务器昂贵。**只有当延迟物理下界、上行带宽账单、断网生存或隐私法规四者中至少有一项证明中心云不可行时，才值得引入重型边缘计算节点**。

---

## 参考文献

[1] W. Shi, J. Cao, Q. Zhang, Y. Li, and L. Xu, "Edge Computing: Vision and Challenges," *IEEE Internet of Things Journal*, vol. 3, no. 5, pp. 637–646, Oct. 2016.  
[2] Y. Mao, C. You, J. Zhang, K. Huang, and K. B. Letaief, "A Survey on Mobile Edge Computing: The Communication Perspective," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 4, pp. 2322–2358, 2017.  
[3] M. Satyanarayanan, P. Bahl, R. Caceres, and N. Davies, "The Case for VM-Based Cloudlets in Mobile Computing," *IEEE Pervasive Computing*, vol. 8, no. 4, pp. 14–23, Oct. 2009.  
[4] F. Bonomi, R. Milito, J. Zhu, and S. Addepalli, "Fog Computing and Its Role in the Internet of Things," in *Proc. ACM MCC Workshop*, 2012, pp. 13–16.  
[5] Z. Zhou, X. Chen, E. Li, L. Zeng, K. Luo, and J. Zhang, "Edge Intelligence: Paving the Last Mile of Artificial Intelligence With Edge Computing," *Proceedings of the IEEE*, vol. 107, no. 8, pp. 1738–1762, Aug. 2019.  
[6] J. Chen and X. Ran, "Deep Learning With Edge Computing: A Review," *Proceedings of the IEEE*, vol. 107, no. 8, pp. 1655–1674, Aug. 2019.  
[7] Y. Kang et al., "Neurosurgeon: Collaborative Intelligence Between the Cloud and Mobile Edge," in *Proc. ACM ASPLOS*, 2017, pp. 615–629.  
[8] ETSI, "Multi-access Edge Computing (MEC); Framework and Reference Architecture," ETSI GS MEC 003 V3.1.1, Mar. 2022.  
[9] B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. A. y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. AISTATS*, 2017, pp. 1273–1282.  
[10] L. Liu, J. Zhang, S. H. Song, and K. B. Letaief, "Client-Edge-Cloud Hierarchical Federated Learning," in *Proc. IEEE ICC*, 2020, pp. 1–6.
