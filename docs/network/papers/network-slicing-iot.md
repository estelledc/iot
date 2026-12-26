---
schema_version: '1.0'
id: network-slicing-iot
title: 5G 网络切片与物联网：按需定制的虚拟网络
layer: 3
content_type: technical_analysis
difficulty: advanced
reading_time: 28
prerequisites:
  - sdn-iot-networking
  - mec-5g-integration
tags:
- 网络切片
- 5G
- eMBB
- URLLC
- mMTC
- S-NSSAI
- O-RAN
- NSaaS
---
# 5G 网络切片与物联网：按需定制的虚拟网络

## 1. 工程痛点：同一座工厂内三类冲突流量共网时的相互踩踏

在一座接入 5G 专网或公网专用的汽车总装厂内，无线空口与核心网同时承载着三类统计特性截然相反的物联网业务：

1. **移动 AGV 协同与远程安全急停（URLLC 类）**：单包仅 $64\,\text{B}$，每 $2\,\text{ms}$ 周期发送，总带宽不过数 Mbps，但要求单向端到端时延严格 $< 5\,\text{ms}$、交付可靠性 $\ge 99.999\%$（$10^{-5}$ 丢包/超期上限）；
2. **40 路高清 AOI 机器视觉上行质检（eMBB 类）**：单路码率 $20\sim 30\,\text{Mbps}$，总上行需求近 $1\,\text{Gbps}$，每隔 1 秒产生的关键 I 帧会在数毫秒内倾泻数兆字节突发；
3. **20,000 只厂区能耗表计与环境温振标签（mMTC / MIoT 类）**：平时每小时仅发 $50\,\text{B}$，但在拉闸复电或整点上报瞬间，上万台终端同时向核心网发起附着与会话建立信令。

若像传统 4G LTE 那样将三者混入同一无线物理资源块（PRB）动态竞争池、同一回传队列与同一远端核心网网关（PGW/UPF）：AOI 相机的一次大 I 帧突发会瞬间填满基站 RLC/MAC 发送缓冲，让排在后面的 AGV 控制小包产生 $15\sim 40\,\text{ms}$ 的队头阻塞尾延迟；而表计复电引发的信令洪峰会塞爆共享控制面队列，导致移动中的 AGV 切换超时掉线。

**3GPP 5G 网络切片（Network Slicing，TS 23.501）** 并非只打一个 QoS 优先级标签，而是以 **S-NSSAI** 为全链路切片身份证，在 **无线接入网（NG-RAN）— 承载传输网（TN）— 核心网控制面与用户面（5GC）** 三段同时建立资源配额与故障隔离域。

---

## 2. S-NSSAI 标识编码与端到端三域切片架构

### 2.1 S-NSSAI 32-bit 字段结构（3GPP TS 23.501 Clause 5.15.2）

在 5G NAS 信令与 NG-AP 接口中，每个网络切片实例由一个 **S-NSSAI（Single Network Slice Selection Assistance Information）** 唯一标识，总长 8 bit（仅含 SST）或 32 bit（SST + SD）：

```text
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   SST (8b)    |          SD: Slice Differentiator (24b, 可选) |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+

3GPP 标准 SST (Slice/Service Type) 赋值表:
  SST = 1 : eMBB  (增强移动宽带，如 4K 工业视觉、AR 远程巡检)
  SST = 2 : URLLC (超可靠低时延通信，如 AGV 运动控制、配网差动保护)
  SST = 3 : MIoT  (大规模机器类通信 mMTC，如高密度智能表计)
  SST = 4 : V2X   (车联网协同通信)
  SST = 5 : HMTC  (高性能机器类通信，Rel-17 新增工业垂直类别)
  128~255 : 运营商本地自定义类型

SD (24-bit 切片区分符): 在同一 SST 下区分不同企业租户或不同产线实例
  例如: SST=0x02, SD=0x0100A1 -> 专供 A 车企一号焊装车间的独立 URLLC 切片
```

一个 5G 终端（UE）最多可同时激活包含 **8 个 S-NSSAI** 的允许列表（Allowed NSSAI），并根据核心网策略控制功能（PCF）下发的 **URSP（UE Route Selection Policy）** 规则，把同一台设备上的“安全控制进程端口流量”与“后台日志上传流量”分别绑定到两个不同 S-NSSAI 的独立 PDU 会话上。

### 2.2 RAN — TN — 5GC 端到端切片数据流与隔离矩阵

端到端切片只要在任意一域退化为无保护混跑，整条链路的确定性就会在该短板处破产：

```text
[ 5G 工业终端 / 网关 UE ]
   |-- PDU Session 1 (SST=2, SD=0x0100A1, 5QI=84 工业低时延控制)
   |-- PDU Session 2 (SST=1, SD=0x0100B2, 5QI=6  高清质检视频流)
   v
+-------------------------------------------------------------------------+
| 1. NG-RAN 无线接入网切片 (gNB: CU + DU)                                 |
|  - 切片感知 MAC 调度: 为 SST=2 预留专属 PRB 频谱配额 + Mini-slot 免调度 |
|  - 为 SST=1 分配大带宽共享 PRB 池; 为 SST=3 启用 RACH 接入分类退避限流  |
+-------------------------------------------------------------------------+
   | N3 接口 (GTP-U 隧道, 按切片映射至不同传输管道)
   v
+-------------------------------------------------------------------------+
| 2. TN 承载传输网切片 (前传 / 中传 / 回传)                               |
|  - 硬切片: FlexE (灵活以太网 5Gbps 时隙物理隔离) / OTN 光波长           |
|  - 软切片: SRv6 TE Policy + 独立低时延硬件队列 / TSN 802.1Qbv 门控      |
+-------------------------------------------------------------------------+
   |                                      |
   | 本地分流 (0.5 km 园区光纤)            | 城域回传 (100+ km 运营商骨干)
   v                                      v
+----------------------------------+   +----------------------------------+
| 3a. 园区 MEC 独占 UPF (SST=2)    |   | 3b. 省会中心大网共享 UPF (SST=1/3)|
|  -> N6 直连车间本地 PLC 主控服务器|   |  -> N6 连云端质检训练/抄表平台   |
+----------------------------------+   +----------------------------------+
   ^  N4 控制接口                         ^  N4 控制接口
   +----------- [ 5GC 控制面: 共享 AMF/NSSF + 按切片隔离的 SMF/PCF ] ------+
```

---

## 3. 定量时延模型与手算算例：为什么必须“RAN PRB 隔离 + 本地 UPF”双管齐下

### 3.1 端到端单向用户面时延分解方程

工业数据包从 5G 终端应用发出到送达服务端网卡的单向端到端时延 $D_{\text{E2E}}$ 由四段串联组成：

$$D_{\text{E2E}} = D_{\text{air}} + D_{\text{RAN-queue}} + D_{\text{TN}} + D_{\text{UPF}}$$

各项物理含义与单位（全部统一为 $\text{ms}$）：
- $D_{\text{air}}$：空口物理层帧对齐、编码传输与基站解调耗时（$30\,\text{kHz}$ 子载波间隔下单时隙 $0.5\,\text{ms}$，采用免调度 Configured Grant + 2/4 符号 Mini-slot 高鲁棒 MCS 编码时单向约 $0.4\sim 0.6\,\text{ms}$）；
- $D_{\text{RAN-queue}}$：数据包在基站/终端无线层等待空闲物理资源块（PRB）的排队与服务耗时；若将给定切片分配的独立无线服务率记为 $\mu_s$（包/秒）、切片内包到达率记为 $\lambda_s$（包/秒），在泊松到达指数服务近似（$M/M/1$ 保守排队模型）下，满足 $1 - \varepsilon$ 可靠性分位数（如五个九 $\varepsilon = 10^{-5}$）的排队加服务时延上界为：

    $$D_{\text{RAN-queue}}^{(1-\varepsilon)} = \frac{-\ln \varepsilon}{\mu_s - \lambda_s}$$

- $D_{\text{TN}} = \dfrac{\ell}{v_{\text{fiber}}} + D_{\text{sw}}$：承载网单向耗时，其中 $\ell$ 为光纤路由长度（km），石英光纤群速度 $v_{\text{fiber}} \approx 2\times 10^5\,\text{km/s}$（即**单向每公里固定耗时 $5\,\mu\text{s} = 0.005\,\text{ms}$，往返 RTT 每百公里增加 $1.0\,\text{ms}$**），$D_{\text{sw}}$ 为沿途路由器排队转发耗时；
- $D_{\text{UPF}}$：核心网 UPF 执行 GTP-U 封装解封装、QER 速率管制与转发耗时。

### 3.2 完整数值手算算例：大网混跑 vs 园区专属 URLLC 切片

**现场参数设定**：
- 无线频谱：$3.5\,\text{GHz}$ 频段 $100\,\text{MHz}$ 信道（$30\,\text{kHz}$ SCS，共 273 个 PRB），折算小区上行可用净总容量 $C_{\text{UL}} = 100\,\text{Mbps}$；
- 业务负载：20 台 AGV 控制流总到达率 $\lambda_{\text{ctrl}} = 4\,000\,\text{pkt/s}$，平均单包大小 $L = 500\,\text{bit}$（约 $62.5\,\text{B}$），仅需净速率 $2.0\,\text{Mbps}$；同时同扇区 40 路 AOI 相机突发上行流量高达 $94.0\,\text{Mbps}$（折算等价小包负载使全池总利用率逼近 $\rho_{\text{total}} = 0.96$）；
- 目标 SLA：AGV 单向 $99.999\%$ 分位（$\varepsilon = 10^{-5}$，$-\ln(10^{-5}) = 11.513$）端到端时延 **$\le 5.00\,\text{ms}$**。

**方案 A：无网络切片（全扇区共享 $100\,\text{Mbps}$ 无线池 + 省会中心共享 UPF，光纤单向 $\ell = 120\,\text{km}$）**
1. 无线总池折算服务率 $\mu_{\text{total}} = \dfrac{100\times 10^6}{500} = 200\,000\,\text{pkt/s}$，混跑下总利用率 $\rho_{\text{total}} = 0.96$，剩余服务余量 $\mu - \lambda = 200\,000 \times (1 - 0.96) = 8\,000\,\text{pkt/s}$（且相机大帧实际为高度突发批到达，真实阻塞比泊松分布更恶劣）；即使按保守 $M/M/1$ 估算五个九排队尾延迟：

    $$D_{\text{RAN-queue}}^{(99.999\%)} = \frac{11.513}{8\,000} = 1.44\,\text{ms}\quad (\text{遇单个 } 1\,\text{MB 突发 I 帧独占队列时实测阻塞达 } \frac{8\,\text{Mbit}}{100\,\text{Mbps}} = 80.0\,\text{ms}!)$$

2. 空口常规动态调度（SR 请求 → UL Grant → 发送）$D_{\text{air}} = 1.80\,\text{ms}$；
3. $120\,\text{km}$ 城域光纤单向传播 $120 \times 0.005 = 0.60\,\text{ms}$，沿途 6 跳城域汇聚路由器竞争排队 $D_{\text{sw}} = 3.80\,\text{ms}$ $\Rightarrow$ $D_{\text{TN}} = 4.40\,\text{ms}$；
4. 省会共享虚拟化 UPF 处理 $D_{\text{UPF}} = 0.80\,\text{ms}$（而且 PLC 服务器在车间本地，流量从省会 UPF 绕一圈再回园区还要再走一遍 $120\,\text{km}$ 回程光纤，额外再加 $4.40\,\text{ms}$“迂回路由税”！）。
5. **总单向 P99.999 时延**：仅去程至 UPF 已达 $1.80 + 1.44 + 4.40 + 0.80 = 8.44\,\text{ms}$（计入本地服务器回程达 **$12.84\,\text{ms}$**，遇视频大帧突发飙至 **$> 85\,\text{ms}$**），彻底违反 $5\,\text{ms}$ 控制红线。

**方案 B：端到端 URLLC 切片（`SST=2` 独占 10% 上行 PRB 硬配额 $C_{\text{slice}} = 10\,\text{Mbps}$ + 园区机房 $0.5\,\text{km}$ 本地独立 UPF）**
1. **RAN 切片硬隔离**：$10\,\text{Mbps}$ 专属 PRB 池只服务 AGV 控制包，独立服务率 $\mu_{\text{slice}} = \dfrac{10\times 10^6}{500} = 20\,000\,\text{pkt/s}$，切片内部负载率恒定为 $\rho_{\text{slice}} = \dfrac{4\,000}{20\,000} = 0.20$——**哪怕隔壁 eMBB 视频切片把剩余 $90\,\text{Mbps}$ 塞到 100% 满溢丢包，也无法侵占这 10% 的 PRB**：

    $$D_{\text{RAN-queue}}^{(99.999\%)} = \frac{11.513}{20\,000 - 4\,000} = \frac{11.513}{16\,000} = 0.72\,\text{ms}$$

2. 空口启用 Configured Grant 免调度 + Mini-slot：$D_{\text{air}} = 0.50\,\text{ms}$；
3. 园区 $0.5\,\text{km}$ 光纤传播 $0.0025\,\text{ms}$ + FlexE 硬管道交换 $0.05\,\text{ms}$ $\Rightarrow$ $D_{\text{TN}} \approx 0.05\,\text{ms}$；
4. 园区 MEC 硬件加速独立 UPF 直连本地 PLC 网：$D_{\text{UPF}} = 0.15\,\text{ms}$。
5. **总单向 P99.999 时延**：

    $$D_{\text{E2E}}^{(99.999\%)} = 0.50 + 0.72 + 0.05 + 0.15 = \mathbf{1.42\,\text{ms}} \le 5.00\,\text{ms}$$

**资源代价账本**：为了将五个九尾延迟钉在 $1.42\,\text{ms}$，URLLC 切片划走了 $10\,\text{Mbps}$ PRB 硬配额，但平均仅消耗 $2\,\text{Mbps}$。若采用纯静态硬预留，闲置的 $8\,\text{Mbps}$（占全小区上行频谱的 $8\%$）无法被视频流复用；在 **O-RAN 架构**下，可通过近实时无线智能控制器（Near-RT RIC，$10\,\text{ms}\sim 1\,\text{s}$ 控制环）运行切片感知 xApp：允许 eMBB 临时借用空闲 PRB，但一旦 URLLC 时隙有包到达，在下一个 $0.5\,\text{ms}$ 时隙或通过下行抢占指示（Pre-emption Indication）立即无条件收回配额。

---

## 4. 海量 mMTC 信令隔离与跨切片受控互通

- **防复电信令雪崩**：20,000 只表计归入 `SST=3 (MIoT)` 切片后，基站可在系统广播消息（SIB1）中针对该切片单独下发**统一接入控制（Unified Access Control, UAC）禁止概率与退避时间**，并在核心网将该切片路由至独立的轻量级 SMF/AMF 容器组。即使 `SST=3` 控制面因重注册排队数秒，也绝不阻塞 `SST=2` 切片中 AGV 的切换信令。
- **跨切片通信安全边界**：默认情况下，不同切片的本地 UPF 分属独立的虚拟路由转发实例（VRF），二三层严格隔离。若边缘数字孪生平台需要同时汇聚 `SST=2` 的 AGV 位置与 `SST=1` 的相机画面，严禁在无线侧把两个切片打通，而应在园区 N6 数据网出口经状态防火墙单向订阅导出，防止视频侧设备被攻陷后顺着路由跳入控制切片。

---

## 5. 失效边界与工程代价

1. **物联网模组终端侧 URSP 多切片能力缺失**：3GPP 规范允许单台 UE 同时挂 8 个切片并按 App 自动分流，但现实中**大量工业 5G RedCap 与早期 R15/R16 物联网通信模组固件根本未完整实现操作系统到基带的 URSP 多数据通道接口**，整块模组往往只能拨号建立 1 条默认 `S-NSSAI` 的网卡（如 `usb0` / `wwan0`）。采购模组与网关时若不实测多 PDU 会话并发，设计好的“单网关双切片分流”只能退化为买两块 5G 模组插两张卡。
2. **空口无线信道物理恶化不是切片能兜底的**：网络切片隔离的是**其他用户的排队竞争**，改变不了电磁波阴影衰落与车间大型行车金属遮挡。当终端驶入信噪比（SINR）跌破 $-5\,\text{dB}$ 的信号盲区时，哪怕给它独占 100% 的 PRB，物理层连续解调失败依然会突破 $5\,\text{ms}$ 时延预算。高可靠工业切片必须与车间多 TRP 室分站联合宏微协同覆盖（或双发冗余 Dual Connectivity）配套验收。
3. **跨运营商与公网漫游切片断点**：跨省车联网或冷链物流终端漫游到外省或异网基站时，若拜访网络未签约部署相同 SLA 等级的漫游映射切片，会话会被 NSSF 回退到普通公网默认 `eMBB` 切片，确定性保障静默降级。
4. **SLA 测量锚点陷阱**：部分商用宣传中的“5G 切片 $< 1\,\text{ms}$”仅指空口单次无重传物理层传输时间（gNB 天线口到 UE 天线口），不含终端模组 USB/PCIe 网卡驱动拷贝（常达 $1\sim 3\,\text{ms}$）、回传网及核心网 UPF 耗时。工程合同必须以**“终端业务网口到园区 MEC 服务器网口”在高背景负载下的 P99.9 / P99.999 实测端到端延迟**作为唯一验收口径。

---

## 参考文献

1. 3GPP TS 23.501, *System Architecture for the 5G System (5GS)*, Clause 5.15 (Framework for Network Slicing), Release 17/18, 2024.
2. 3GPP TS 28.531, *Management and orchestration; Provisioning* (Network Slice Instance / Subnet Lifecycle Management), Release 18, 2024.
3. GSMA PRD NG.116, *Generic Network Slice Template (GST)*, Version 9.0 / 10.0, GSM Association.
4. O-RAN Alliance, *O-RAN Architecture Description* and *O-RAN Slice SLA Assurance Use Case*, WG1, 2023.
5. X. Foukas, G. Patounas, A. Elmokashfi, and M. K. Marina, "Network Slicing in 5G: Survey and Challenges," *IEEE Communications Magazine*, vol. 55, no. 5, pp. 94–100, May 2017.
6. I. Afolabi, T. Taleb, K. Samdanis, A. Ksentini, and H. Flinck, "Network Slicing and Softwarization: A Survey on Principles, Enabling Technologies, and Solutions," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 3, pp. 2429–2453, 3rd Quart. 2018.
7. P. Popovski, K. F. Trillingsgaard, O. Simeone, and G. Durisi, "5G Wireless Network Slicing for eMBB, URLLC, and mMTC: A Communication-Theoretic View," *IEEE Access*, vol. 6, pp. 55765–55779, 2018.
