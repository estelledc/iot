---
schema_version: '1.0'
id: deterministic-networking-detnet
title: 确定性网络DetNet在工业IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - ethernet-industrial-iot-tsn
tags:
- DetNet
- TSN
- PREOF
- MPLS
- 确定性网络
- IETF
- 工业IoT
---

# 确定性网络DetNet在工业IoT中的应用

## 1. TSN 出了车间就失效：为什么工业广域互联需要 L3 确定性网络？

IEEE 802.1 TSN（时间敏感网络）把以太网变成了具备微秒级确定性时延的工业总线，但它有一个天生的边界：**TSN 工作在二层（L2）局域网广播域内**。当以下真实工业场景出现时，纯二层 TSN 无法跨越路由器：

- 跨厂区电网继电保护（相距 30–100 km 的变电站之间要求端到端时延抖动严格受控、零拥塞丢包）；
- 远程手术或矿山远程无人挖掘机控制（流量必须穿过企业园区三层核心网、城域 MPLS/SRv6 骨干网）；
- 多车间 TSN 孤岛之间的跨子网互联。

传统 IP 路由器基于“尽力而为（Best-Effort）”统计复用：只要某条骨干链路瞬间涌入大量视频或备份流量，控制报文就会在路由器队列里排队抖动甚至尾部丢包。**IETF DetNet（Deterministic Networking，RFC 8655）** 正是将 TSN 的确定性保证从 L2 扩展到 **L3 路由网络（IP / MPLS / SRv6）** 的标准架构。

---

## 2. DetNet 架构分层：服务子层（PREOF）与转发子层

RFC 8655 与 RFC 8938 将 DetNet 数据平面严格拆分为两个子层，分别解决**可靠性（零丢包）**和**有界时延（零拥塞排队）**：

```text
+-----------------------------------------------------------------------+
|  应用层流量 (工业 PLC 控制帧 / 电网采样值 / 跨越广域网的 TSN 帧)         |
+-----------------------------------------------------------------------+
|  DetNet Service Sub-layer (服务子层):                                  |
|    - 包复制 (Replication)、去重消除 (Elimination)、保序 (Ordering)     |
|    - 封装 4 字节 DetNet Control Word (d-CW，含 28-bit 序列号)          |
+-----------------------------------------------------------------------+
|  DetNet Forwarding Sub-layer (转发子层):                               |
|    - 显式路由路径 (Explicit Route，基于 MPLS-TE / SRv6 锁定转发路径)   |
|    - 资源预留与队列整形 (Resource Allocation，如循环排队转发 CQF / ATS) |
+-----------------------------------------------------------------------+
|  底层链路 (IEEE 802.1 TSN 以太网 / 5G URLLC / 光传送网 OTN)            |
+-----------------------------------------------------------------------+
```

### 2.1 核心可靠性机制：PREOF（包复制、消除与保序）

广域网光纤割接或路由器单板故障时，等待 OSPF/BGP 重新收敛需要数百毫秒甚至数秒，工业控制系统早已宕机。DetNet 服务子层用空间换时间，实现了**零切换时间（Hitless）的无缝保护（PREOF，Packet Replication, Elimination, and Ordering Functions）**：

1. **序列号打标**：入口边缘节点（Relay Node）给每个控制包打上 28 bit（或 16 bit）单调递增序列号（封装在 MPLS DetNet Control Word `d-CW` 中，RFC 8964）。
2. **复制（Replication）**：将同一个包复制为两份或多份，沿物理链路完全不相交（Disjoint）的多条显式 MPLS/SRv6 路径同时发送。
3. **消除（Elimination）**：汇合节点维护一个滑动历史窗口，**哪条路径的包先到就立刻转发哪一份**，随后到达的同序列号副本直接丢弃。
4. **保序（Ordering）**：必要时缓冲微秒级乱序包，按序列号严格还原发送顺序交付给下游 TSN 域。

```text
                 [路径 A: 正常转发，耗时 1.2 ms]
               /                                 \
[源 PLC] -> [入口复制节点]                         [出口消除节点] -> [目标执行器]
               \                                 /
                 [路径 B: 备用不相交路径，耗时 1.5 ms]
  * 即使路径 A 突然光纤中断，路径 B 的副本无缝顶上，切换丢包数 = 0！
```

### 2.2 TSN 与 DetNet 的跨层协同映射（RFC 9023）

当两座工厂的 L2 TSN 局域网需要通过 L3 DetNet 广域网相连时，边界网关（Edge Node）执行以下映射：
- **流识别**：将 TSN 的 `(目的 MAC, VLAN ID, PCP 优先级)` 映射为 DetNet 的 `(MPLS S-Label + F-Label)` 或 `(IPv6 6-Tuple / SRv6 SID)`；
- **整形协同**：DetNet 转发子层通过底层 TSN 的 802.1Qbv（时间感知整形）或异步流量整形（802.1Qcr ATS）为每条确定性流预留独占队列与带宽，确保非确定性背景流量（如普通 HTTP/FTP）绝不抢占控制流队列。

---

## 3. 定量算例：广域网光纤物理时延底线与端到端时延上界

在设计跨城域工业 DetNet 方案时，必须先算清物理传播时延与逐跳队列上界，避免给业务方承诺违背物理定律的“1 ms 跨省控制”。

### 场景参数
某智能电网差动保护系统需连接相距 $L = 60\text{ km}$ 的两个变电站，路径经过 $H = 5$ 台支持循环排队转发（CQF，单周期 $T_{\text{cyc}} = 200\ \mu\text{s}$）的 DetNet 路由器；链路速率 $R = 10\text{ Gbps}$，单帧长度 $S = 256\text{ B} = 2048\text{ bit}$，光纤折射率 $n \approx 1.5$（光在光纤中传播速度 $v \approx 2.0 \times 10^8\text{ m/s}$，即每公里固定延迟 $5\ \mu\text{s/km}$）。

### 逐项拆解端到端最坏时延 $D_{\max}$

1. **光纤物理传播时延（不可压缩的物理硬底线）**：

    $$
    D_{\text{prop}} = \frac{L}{v} = 60\text{ km} \times 5\ \mu\text{s/km} = 300\ \mu\text{s}
    $$

2. **串行发送时延（5 跳 + 源端，共 6 段链路）**：

    $$
    D_{\text{tx}} = 6 \times \frac{2048\text{ bit}}{10^{10}\text{ bit/s}} \approx 1.23\ \mu\text{s}
    $$

3. **路由器确定性排队时延上界（CQF 模型下每跳最多等待 $2 T_{\text{cyc}}$，入口到出口共 $H$ 跳最大排队上界 $(H + 1) \cdot T_{\text{cyc}}$，抖动上界 $2 T_{\text{cyc}}$）**：

    $$
    D_{\text{queue,max}} = (5 + 1) \times 200\ \mu\text{s} = 1200\ \mu\text{s}
    $$

4. **端到端严格时延上界**：

    $$
    D_{\max} = D_{\text{prop}} + D_{\text{tx}} + D_{\text{queue,max}} \approx 300 + 1.23 + 1200 = 1501.23\ \mu\text{s} \approx 1.50\text{ ms}
    $$

**关键洞察**：
- 即使背景链路跑满 $9\text{ Gbps}$ 突发视频流量，只要 DetNet 控制流预留队列不被超额订阅，该保护报文的端到端时延**永远被锁死在 $1.50\text{ ms}$ 以内**，抖动被锁死在 $\pm 200\ \mu\text{s}$；
- 若变电站距离扩大到 $1000\text{ km}$，仅单向光纤物理传播时延就高达 $5\text{ ms}$，任何网络协议都无法将其压到 $1\text{ ms}$ 以下。

---

## 4. 失效边界与工程代价

1. **PREOF 带宽翻倍与状态爆炸**：每开启一条双路复制（1+1 PREOF）的确定性流，骨干网占用的预留带宽直接翻倍；且中间消除节点必须为每一条微流（Micro-flow）维护序列号滑动窗口状态，当流数量达到数十万级时，路由器 TCAM/SRAM 硬件表项面临扩展瓶颈（这也是 IETF 当前推进无状态/聚合态 Enhanced DetNet 的原因）。
2. **严禁单点故障被“伪冗余”掩盖**：如果两条显式路径在逻辑上是不同的 MPLS 隧道，底层却共用同一根光缆管道或同一台光分插复用器（ROADM），挖断光缆时双路同时中断，PREOF 完全失效。工程部署必须核查物理共享风险链路组（SRLG）。
3. **时间同步跨广域网成本高**：如果转发子层采用依赖全网精确时间门控的机制（如 TAS/CQF），要求跨越几十公里的多台核心路由器维持微秒级 PTP（IEEE 1588v2）或北斗/GPS 同步，部署与运维复杂度显著高于异步整形（ATS）方案。

---

## 5. 参考资料

- N. Finn, P. Thubert, B. Varga, and J. Farkas, *Deterministic Networking Architecture*, IETF RFC 8655, Oct. 2019.
- B. Varga, J. Farkas, L. Berger, A. Malis, and S. Bryant, *Deterministic Networking (DetNet) Data Plane Framework*, IETF RFC 8938, Nov. 2020.
- B. Varga et al., *Deterministic Networking (DetNet) Data Plane: MPLS*, IETF RFC 8964, Jan. 2021.
- B. Varga et al., *Deterministic Networking (DetNet) Data Plane: IP over IEEE 802.1 Time-Sensitive Networking (TSN)*, IETF RFC 9023, June 2021.
