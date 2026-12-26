---
schema_version: '1.0'
id: fog-computing-architecture
title: 雾计算：云与端之间的多层计算架构
layer: 4
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - edge-computing-survey
  - mec-5g-integration
tags:
- 雾计算
- OpenFog
- IEEE 1934
- 多层架构
- 云边端协同
- 边缘计算
- Cloud-to-Thing
---
# 雾计算：云与端之间的多层计算架构

在部署了 200 路 1080p@25fps 工业相机与上千个高频振动测点的制造园区中，单纯的“端—云两极架构”会在两个方向上同时碰壁：如果把全量原始流直传公有云，仅 200 路 H.264 视频（单路 4 Mbps）就持续吃掉 800 Mbps 城域上行专线，且公网广域网往返时延（WAN RTT，通常 30–80 ms 伴随路由抖动）无法闭合 20 ms 内的产线停机联锁；反过来，如果把所有推理和状态聚合硬塞进产线旁的“最后一跳”嵌入式网关（如 4 核 ARM 工控盒），突发并发任务会迅速打爆本地队列，排队等待时间甚至反超上云。

Bonomi 等人在 ACM MCC 2012 [1] 提出、后经 OpenFog 联盟完善并纳入 **IEEE 1934-2018** 标准 [2][3] 的**雾计算（Fog Computing）**，解决的正是这一中间层空白：它在终端（Thing）与中心云（Cloud）之间建立**多级层次化计算连续体（Cloud-to-Thing Continuum）**，既通过南北向逐级过滤削减上行带宽，又支持同层节点之间的东西向（East-West）协同分流与断网自治。

---

## 1 四级层次拓扑与数据逐级降维流

工业与城域物联网的典型雾架构包含从现场物理设备到远端数据中心的四级拓扑。每一层不仅承担南北向（North-South）的数据提炼与指令下发，还在区域雾层与边缘网关层保留东西向直连通道，使跨车间联锁或相邻路口目标交接不必绕行云端。

```mermaid
flowchart TD
    subgraph L3["L3 云中心层 (Cloud Data Center)"]
        C1["全局样本湖 / 跨厂区态势分析 / 基座模型重训练"]
    end

    subgraph L2["L2 区域雾节点层 (Site / Regional Fog, x86 + Edge GPU)"]
        F2A["车间 A 微数据中心<br/>多路目标追踪 / 跨产线规则协同"]
        F2B["车间 B 微数据中心<br/>区域时序库 / 溢出任务承接"]
        F2A <-->|"东西向协同 (East-West)<br/>LAN 1-10 Gbps, RTT < 1 ms"| F2B
    end

    subgraph L1["L1 边缘网关层 (Device / Edge Gateway, ARM SoC / 工控机)"]
        G1["网关 1: Modbus/OPC UA 采集<br/>FFT 频谱提炼 + 视频帧差过滤"]
        G2["网关 2: 协议归一化<br/>本地毫秒级安全联锁缓冲"]
        G1 <-->|"局域现场总线 / TSN"| G2
    end

    subgraph L0["L0 终端设备层 (Things: Sensors, Actuators, Cameras)"]
        S1["三轴加速度计 (10 kHz 原始波形)"]
        S2["工业相机 (1080p@25fps 码流)"]
        S3["PLC 与伺服急停执行器"]
    end

    S1 -->|"模拟量 / SPI / IEPE"| G1
    S2 -->|"RTSP 4 Mbps/路"| G1
    S3 <-->|"Modbus-RTU / EtherCAT (< 2 ms)"| G2

    G1 -->|"ROI 切片 + 频域特征帧"| F2A
    G2 -->|"标准化事件流 (MQTT/NATS)"| F2B

    F2A -->|"秒级结构化摘要 + 难例切片"| C1
    F2B -->|"归档 Parquet + 审计日志"| C1
    C1 -.->|"更新 ONNX/TensorRT 权重与全局策略"| F2A
```

### 输入 → 中间处理 → 输出字节账本

以**单条产线（10 个轴承高频振动测点 + 8 路 1080p 质检相机）**为例，数据穿过四级架构时的格式变换与带宽收敛过程如下：

| 层级 | 输入信号与维度 | 核心变换算子 | 输出载荷格式与吞吐率 | 控制环响应时间尺度 |
|------|---------------|------------|---------------------|------------------|
| **L0 终端层** | 10 路三轴 16-bit 振动采样（$10\ \text{kHz}$）+ 8 路 $1920\times 1080$ 图像 | ADC 模数转换、ISP 硬件 H.264 编码 | 振动 $10 \times 3 \times 2\ \text{B} \times 10^4 = 600\ \text{KB/s}$（$4.8\ \text{Mbps}$）；视频 $8 \times 4 = 32\ \text{Mbps}$；合计 **$36.8\ \text{Mbps}$** | 微秒～亚毫秒（硬件保护） |
| **L1 边缘网关** | 原始寄存器字节流与 RTSP 视频包 | $1024$ 点加窗 FFT 提取前 16 阶特征幅值与有效值（RMS，每秒输出 10 次）；相机背景差分仅截取运动工件 ROI（$640\times 640$ JPEG，平均 $5\ \text{fps}$/路，单张 $35\ \text{KB}$） | 振动特征 $10 \times 10 \times 128\ \text{B} = 12.8\ \text{KB/s}$；ROI 图像流 $8 \times 5 \times 35\ \text{KB} = 1.4\ \text{MB/s}$（$11.2\ \text{Mbps}$）；合计 **$11.3\ \text{Mbps}$**（压缩 $3.26\times$） | $2\text{--}10\ \text{ms}$（单机急停） |
| **L2 区域雾节点** | 多网关汇聚的 ROI 图像块与频域特征向量 | 边缘 GPU 批量缺陷检测 + 跨工序尺寸关联判定；正常件仅计入统计直方图，缺陷件即时下发剔除指令并截取证据图 | 结构化质检事件 Protobuf（正常统计 $2\ \text{KB/s}$ + 每分钟约 2 张缺陷复核图 $70\ \text{KB/min} \approx 1.2\ \text{KB/s}$）；上云净流量 **$\approx 26\ \text{kbps}$**（相对原始流削减 **$1400\times$**） | $10\text{--}30\ \text{ms}$（跨工位协同） |
| **L3 云中心** | 多厂区汇聚的结构化时序 Parquet 与难例图像集 | 跨月寿命退化回归、长尾缺陷微调训练、生成式重标定 | 下发量化后模型权重（数十 MB/周）与排产阈值配置（KB 级） | 秒～小时级（全局优化） |

---

## 2 分层分流数学模型与 $M/M/1$ 临界负载推导

“雾节点物理距离比云近”**并不自动等价于**“雾节点端到端延迟一定比云低”。雾节点的单机算力远小于云端弹性资源池，当突发请求到达率 $\lambda$ 逼近雾节点服务率 $\mu_{\text{fog}}$ 时，本地排队等待时间会呈双曲线发散，最终反超广域网 RTT [4][5]。

### 2.1 时延模型建立

设待处理的同质计算任务（如单张高分辨率 ROI 缺陷推理请求）遵循率参数为 $\lambda$（单位：$\text{req/s}$）的泊松到达过程，单请求上行数据包大小为 $D$（单位：$\text{bits}$），返回控制指令极小（数百字节，下行传输时间并入传播往返项）：

1. **路径 A：在区域雾节点本地执行**
    - 终端经局域网（带宽 $R_{\text{LAN}}$，链路往返物理传播与交换机转发固定开销 $\tau_{\text{LAN}}$）上传任务的通信时延为：

        $$
        T_{\text{tx,fog}} = \frac{D}{R_{\text{LAN}}} + \tau_{\text{LAN}}
        $$

    - 将区域雾节点推理服务建模为单服务台 $M/M/1$ 队列，其算力对应的稳态服务率为 $\mu_{\text{fog}}$（单位：$\text{req/s}$，单任务纯执行时间 $T_{\text{exec,fog}} = 1/\mu_{\text{fog}}$）。在稳态条件 $\lambda < \mu_{\text{fog}}$（系统利用率 $\rho = \lambda / \mu_{\text{fog}} < 1$）下，任务在雾节点的平均驻留时间（排队等待 + 实际推理）为 $\frac{1}{\mu_{\text{fog}} - \lambda}$。因此雾路径总期望时延为：

        $$
        T_{\text{fog}}(\lambda) = \frac{D}{R_{\text{LAN}}} + \tau_{\text{LAN}} + \frac{1}{\mu_{\text{fog}} - \lambda}
        $$

2. **路径 B：穿透至远端中心云执行**
    - 任务经园区广域网上行链路（单流可用带宽 $R_{\text{WAN}}$）传输，经历骨干网往返传播与路由延迟 $\text{RTT}_{\text{WAN}}$；由于云端推理集群具备多实例弹性池化能力，园区单点突发流量不会引起云侧排队拥塞，云端服务耗时可近似为常数纯执行时间 $T_{\text{exec,cloud}}$：

        $$
        T_{\text{cloud}} = \frac{D}{R_{\text{WAN}}} + \text{RTT}_{\text{WAN}} + T_{\text{exec,cloud}}
        $$

3. **雾节点排队反超云端 RTT 的临界负载点 $\lambda^*$**
    - 令 $T_{\text{fog}}(\lambda^*) = T_{\text{cloud}}$，记云端相对雾节点的净通信加执行底座差为 $\Delta T_{\text{net}} = T_{\text{cloud}} - T_{\text{tx,fog}}$（需满足 $\Delta T_{\text{net}} > \frac{1}{\mu_{\text{fog}}}$，否则雾节点即使零负载也比云慢）。求解临界到达率 $\lambda^*$：

        $$
        \frac{1}{\mu_{\text{fog}} - \lambda^*} = T_{\text{cloud}} - T_{\text{tx,fog}} \implies \lambda^* = \mu_{\text{fog}} - \frac{1}{T_{\text{cloud}} - T_{\text{tx,fog}}}
        $$

    - 对应的**临界利用率阈值**为：

        $$
        \rho^* = \frac{\lambda^*}{\mu_{\text{fog}}} = 1 - \frac{1}{\mu_{\text{fog}}\left(T_{\text{cloud}} - T_{\text{tx,fog}}\right)}
        $$

### 2.2 最小数值算例：手算排队反转临界点

给定某车间视觉检测系统的实测链路与算力参数：

- 单任务 ROI 图像包大小：$D = 200\ \text{KB} = 1.6 \times 10^6\ \text{bits}$；
- 车间千兆局域网：$R_{\text{LAN}} = 1\ \text{Gbps} = 10^9\ \text{bps}$，$\tau_{\text{LAN}} = 1.4\ \text{ms}$；
- 区域雾节点（单张边缘 GPU 卡）：服务率 $\mu_{\text{fog}} = 100\ \text{req/s}$（无排队时单帧推理 $10.0\ \text{ms}$）；
- 广域网上云路径：单流可用上行速率 $R_{\text{WAN}} = 100\ \text{Mbps} = 10^8\ \text{bps}$，骨干网 $\text{RTT}_{\text{WAN}} = 32.0\ \text{ms}$，云端数据中心 GPU 单帧推理 $T_{\text{exec,cloud}} = 5.0\ \text{ms}$。

**逐步核算：**

1. **计算两端固定通信底座**：
    - 雾节点上传与局域往返耗时：$T_{\text{tx,fog}} = \frac{1.6 \times 10^6}{10^9} + 1.4\ \text{ms} = 1.6\ \text{ms} + 1.4\ \text{ms} = 3.0\ \text{ms}$。
    - 云端总期望时延：$T_{\text{cloud}} = \frac{1.6 \times 10^6}{10^8} + 32.0\ \text{ms} + 5.0\ \text{ms} = 16.0 + 32.0 + 5.0 = 53.0\ \text{ms}$。
    - 云雾通信底座时延差：$\Delta T_{\text{net}} = 53.0 - 3.0 = 50.0\ \text{ms} = 0.050\ \text{s}$。

2. **求解临界反转到达率 $\lambda^*$**：

    $$
    \lambda^* = 100 - \frac{1}{0.050} = 100 - 20 = 80\ \text{req/s} \quad (\text{临界利用率 } \rho^* = 80\%)
    $$

3. **不同负载水位下的时延对照**：

| 到达率 $\lambda$ ($\text{req/s}$) | 雾利用率 $\rho$ | 雾排队+执行 $\frac{1}{\mu_{\text{fog}}-\lambda}$ | 雾端到端 $T_{\text{fog}}$ | 云端到端 $T_{\text{cloud}}$ | 最优路径判定 |
|----------------------------------|----------------|------------------------------------------------|--------------------------|----------------------------|------------|
| $10$（空闲期） | $10\%$ | $11.1\ \text{ms}$ | **$14.1\ \text{ms}$** | $53.0\ \text{ms}$ | 雾节点快 $3.76\times$ |
| $50$（常规生产） | $50\%$ | $20.0\ \text{ms}$ | **$23.0\ \text{ms}$** | $53.0\ \text{ms}$ | 雾节点净省 $30.0\ \text{ms}$ |
| **$80$（临界失效点）** | **$80\%$** | **$50.0\ \text{ms}$** | **$53.0\ \text{ms}$** | **$53.0\ \text{ms}$** | **排队完全吃光就近红利** |
| $95$（产线换班洪峰） | $95\%$ | $200.0\ \text{ms}$ | **$203.0\ \text{ms}$** | $53.0\ \text{ms}$ | **雾节点比上云慢 $3.83\times$** |

**工程分流推论**：如果网关把流量写死发给本车间雾节点，在 $\lambda = 95\ \text{req/s}$ 时端到端延迟将飙升至 $203\ \text{ms}$。正确的多层雾分流器必须实时监控队列长度或滑动窗口到达率：将不超过安全水位 $\lambda_{\text{safe}} = 75\ \text{req/s}$ 的基准流留在本地雾节点（保证 $T_{\text{fog}} \le 3 + \frac{1000}{25} = 43.0\ \text{ms}$），而把溢出的 $\Delta\lambda = 20\ \text{req/s}$ 优先通过**东西向千兆网**卸载给相邻空闲车间雾节点 B，若全厂雾层均满载则纵向溢出至中心云（前提是广域网上行总带宽未饱和：$20\ \text{req/s} \times 1.6\ \text{Mb} = 32\ \text{Mbps} < 100\ \text{Mbps}$）。

---

## 3 IEEE 1934-2018（OpenFog）核心设计要求与现代技术栈映射

IEEE 1934-2018 标准定义了雾计算参考架构的八大支柱（Security、Scalability、Openness、Autonomy、Programmability、Reliability/Availability/Serviceability、Agility、Hierarchy）与跨层功能平面 [2][3]。抛开概念分类，真正决定现场系统能否存活的是以下三项硬机制及其在当前开源边缘栈中的具体落地形态：

1. **断网自治（Autonomy）**：当回传中心云的光纤被施工挖断或广域网中断数小时，下层网关与区域雾节点不能因为失去云端控制面而重启容器或拒绝鉴权。
    - **落地映射**：在编排层对应 OpenYurt 的 `YurtHub` 本地缓存（或 KubeEdge `EdgeCore` 本地 SQLite 元数据持久化），配合车间本地部署的 NATS Leaf Node / 本地镜像仓库，确保断连期间 Pod 故障自愈与车间内东西向控制闭环不断裂。
2. **水平协同与层次化编排（Hierarchy & East-West Pooling）**：传统“云管边”架构中边缘节点彼此隔离，只能各自向云汇报；雾架构要求同一厂区或同一路段的节点组成本地资源池（NodePool / Service Topology）。
    - **落地映射**：通过 Kubernetes `NodePool` + `Topology Aware Hints`（或 OpenYurt `YurtAppSet` 单元化部署），让网关采集服务仅访问同机房/同园区的推理 Pod，并在单节点故障时在同层池内就地漂移。
3. **南向多协议抽象与硬件信任根（Protocol Abstraction & Hardware Root of Trust）**：雾节点物理暴露在弱安防的车间机柜或路侧灯杆内，南向直连无加密能力的传统工业总线。
    - **落地映射**：南向用 EdgeX Foundry / EMQ Neuron 将 Modbus、BACnet、OPC UA 统一封装为带时间戳的标准事件；节点自身启用 TPM 2.0 度量启动（Measured Boot）与 LUKS 磁盘加密，防止攻击者拔走工控机 SSD 直接拷走专有工艺模型与南北向私钥 [5][7]。

> **关于“雾计算”与“边缘计算”的术语演进**：2019 年 OpenFog 联盟并入工业互联网联盟（IIC）后，工业界与云厂商产品线大多统一采用“边缘计算（Edge Computing）”命名，不再单独强调“雾”这一品牌词；但现代工业边缘系统（“终端 MCU → 现场协议网关 → 厂区边缘服务器集群 → 中心云”四级架构）在拓扑与分流机制上完整继承了 IEEE 1934 的多层连续体模型 [5][6]。

---

## 4 失效边界与工程代价

1. **广域网上行共享带宽耦合失效**：第 2 节溢出模型假设上云可用带宽 $R_{\text{WAN}} = 100\ \text{Mbps}$ 不受排队影响。一旦溢出到云端的并发流满足 $\Delta\lambda \cdot D \ge R_{\text{WAN}}$（上例中当溢出速率 $\ge 62.5\ \text{req/s}$ 时，$62.5 \times 1.6\ \text{Mb} = 100\ \text{Mbps}$ 直接打满专线），广域网上行网卡自身也退化为第二个饱和队列，此时纵向溢出失效，必须退回 L1 网关执行**源头降帧率或有损压缩降级**。
2. **移动终端跨雾区状态迁移开销**：在车路协同（V2X）或跨区巡检机器人场景中，终端在相邻区域雾节点间高速移动。若雾节点上维护了数十 MB 的长窗口跟踪状态或 SLAM 局部地图，频繁切换时的跨节点状态序列化拷贝加路由切换时间（数百毫秒）会直接抵消就近推理省下的几十毫秒 RTT [6][8]。对高移动性负载应坚持“计算尽量无状态化，热状态精简外置或依托 5G MEC 切换事件提前预热”。
3. **多跳排障与链路可观测性税**：单请求穿过“端 → L1 网关 → L2 雾节点 → L3 云”四层异构运行时，任何一层时钟漂移或队列积压都会制造幽灵超时。工程上必须强制下层网关接入 NTP/PTP 授时，并在跨层消息头注入统一的 W3C TraceContext（`traceparent`）与逐跳进出队硬件时间戳，否则现场排障成本远超集中式云架构。

---

## 参考文献

[1] F. Bonomi, R. Milito, J. Zhu, and S. Addepalli, "Fog Computing and Its Role in the Internet of Things," in *Proc. 1st Edition of the MCC Workshop on Mobile Cloud Computing (MCC)*, ACM, 2012, pp. 13–16.

[2] IEEE Standards Association, *IEEE Standard for Adoption of OpenFog Reference Architecture for Fog Computing*, IEEE Std 1934-2018, Aug. 2018.

[3] OpenFog Consortium Architecture Working Group, *OpenFog Reference Architecture for Fog Computing*, OpenFog Consortium Technical Report OPFRA001.020817, Feb. 2017.

[4] M. Chiang and T. Zhang, "Fog and IoT: An Overview of Research Opportunities," *IEEE Internet of Things Journal*, vol. 3, no. 6, pp. 854–864, Dec. 2016.

[5] C. Mouradian, D. Naboulsi, S. Yangui, R. H. Glitho, M. J. Morrow, and P. A. Polakos, "A Comprehensive Survey on Fog Computing: State-of-the-Art and Research Challenges," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 1, pp. 416–464, Firstquarter 2018.

[6] A. Yousefpour et al., "All One Needs to Know about Fog Computing and Related Edge Computing Paradigms: A Complete Survey," *Journal of Systems Architecture*, vol. 98, pp. 289–330, Sep. 2019.

[7] P. Hu, S. Dhelim, H. Ning, and T. Qiu, "Survey on Fog Computing: Architecture, Key Technologies, Applications and Open Issues," *Journal of Network and Computer Applications*, vol. 98, pp. 27–42, Nov. 2017.

[8] ETSI, *Multi-access Edge Computing (MEC); Framework and Reference Architecture*, ETSI GS MEC 003 V3.2.1, Mar. 2024.
