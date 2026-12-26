# 第三层：网络协议 (Network Protocols)

## 本层解决的核心工程矛盾

无线或有线物理链路（第二层）只负责在相邻节点间搬运比特，而真实物联网系统面临四组在传统互联网中很少同时出现的硬约束：

1. **短帧 MTU 与协议头膨胀的矛盾**：IEEE 802.15.4 物理层单帧最大仅 127 B（扣除 MAC 头与 AES-CCM* 安全头后净荷约 80–102 B），LoRaWAN 在高扩频因子下净荷甚至低至 11–51 B；而标准 IPv6（40 B）+ TCP（20 B）+ HTTP 文本头部动辄数百字节，不经头部压缩和无连接改造根本无法承载。
2. **高丢包、拓扑动态变化与纽扣电池供电的矛盾**：低功耗有损网络（LLN）链路误包率随多径衰落与同频干扰剧烈波动，节点常年处于休眠占空比状态，传统 OSPF/BGP 周期洪泛链路状态会在数天内耗尽电池。
3. **尽力而为转发与微秒级确定性控制闭环的矛盾**：标准以太网交换机与 IP 路由在突发流量下存在毫秒至百毫秒级排队抖动，无法满足工业运动控制、车载底盘与电网继电保护对有界最坏端到端延迟（如 $\le 1\text{ ms}$、抖动 $< 1\ \mu\text{s}$）的刚性要求。
4. **海量异构设备语义互通与弱网安全传输的矛盾**：现场同时存着 Modbus 寄存器轮询、受限 REST 状态上报、多对多高频遥测扇出及跨 NAT 移动连接，既要统一语义，又要在几十 KB RAM 内完成抗重放加密握手。

本层共收录 **29 篇**技术解析与前沿论文精读，按协议栈层次与工程问题划分为五个子技术栈。

---

## 全层协议栈与 29 篇卡片分类导览

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ 1. 应用层消息、设备管理与语义互操作                                          │
│    MQTT 5.0 · CoAP/LwM2M · AMQP 1.0 · DDS/RTPS · WebSocket · 边缘网关转换 · TIP │
├──────────────────────────────────────────────────────────────────────────────┤
│ 2. 传输层低时延演进与安全隧道                                                │
│    QUIC · DoQ Datagram · DTLS 1.3 vs TLS 1.3 · WireGuard · MPTCP · 低延迟/拥塞 │
├──────────────────────────────────────────────────────────────────────────────┤
│ 3. 受限 IP 组网与无线传感网路由                                              │
│    IPv6 / 6LoWPAN (RFC 6282) / RPL (RFC 6550) · DRL 路由优化 · RPL 无线入侵检测 │
├──────────────────────────────────────────────────────────────────────────────┤
│ 4. 工业确定性网络与精密时间同步                                              │
│    IEEE 802.1 TSN / IETF DetNet · IEEE 1588 PTP / 802.1AS · OPC UA over TSN   │
├──────────────────────────────────────────────────────────────────────────────┤
│ 5. 可编程数据平面与新型网络架构                                              │
│    SDN-IoT · P4 MQTT 安全流水线 · 5G 网络切片 · NDN-IoT · APN6 · IBN · 网络编码 │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 一、应用层消息、设备管理与语义互操作（8 篇）

解决设备采集数据后用什么二进制帧编码、采用请求/响应还是发布/订阅解耦，以及如何把工业存量现场总线接入现代协议栈。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [IoT 应用层协议全面对比](papers/iot-app-protocols.md) | 🟡 进阶 | 同一遥测载荷在 MQTT、CoAP、LwM2M、AMQP、HTTP 下的总字节开销、握手 RTT 与内存账本横评 |
| [MQTT 5.0 深度解析](papers/mqtt5-deep-dive.md) | 🟡 进阶 | 2 B 固定头与变长整数编码、QoS 0/1/2 状态机开销、共享订阅 `$share`、主题别名与 `Receive Maximum` 背压 |
| [CoAP 与 LwM2M：受限设备的轻量协议栈](papers/coap-lwm2m-constrained.md) | 🟡 进阶 | CoAP 4 B 二进制头、CON 指数退避重传、Observe/Block 扩展，以及 LwM2M 对象树 `/OID/IID/RID` 与 OSCORE 端到端安全 |
| [AMQP 与工业消息传递](papers/amqp-industrial-messaging.md) | 🟡 进阶 | OASIS AMQP 1.0 对等帧结构、`link-credit` 信用流控防消费者溢出，及其与 AMQP 0-9-1 Broker 路由模型的差异 |
| [DDS 数据分发服务深度解析](papers/dds-data-distribution.md) | 🟡 进阶 | 无中心 Broker 的全局数据空间、RTPS 有线协议报文、SPDP/SEDP 自动发现 $\mathcal{O}(N^2)$ 开销与 22 项实时 QoS 策略 |
| [WebSocket 在实时 IoT 中的角色](papers/websocket-realtime-iot.md) | 🟡 进阶 | RFC 6455 2–14 B 帧头与客户端掩码机制、穿透企业代理的全双工通道、NAT 保活开销与网关长连接内存账本 |
| [边缘网关协议转换架构](papers/edge-gateway-protocol-conversion.md) | 🟡 进阶 | 南向 Modbus RTU/TCP、CANopen 轮询周期计算，北向 OPC UA / MQTT Sparkplug B 语义映射与断网环形缓冲背压 |
| [TIP：声明式 IoT 互操作与模式适配协议](papers/tip-decentralized-iot-interoperability.md) | 🔴 前沿 | 去中心化意图路由（mDNS + Kademlia DHT）与基于 TOML 动态编译 WebAssembly 沙箱的在线 Schema 转换（arXiv:2605.25332） |

### 二、传输层低时延演进与安全隧道（8 篇）

解决弱网丢包、无线切换（Wi-Fi ↔ 蜂窝）下的 TCP 队头阻塞、握手高时延、加密开销与拥塞崩溃问题。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [QUIC 协议在 IoT 中的适用性分析](papers/quic-iot-applicability.md) | 🟡 进阶 | RFC 9000 长/短包头、1-RTT/0-RTT 握手合并、Connection ID 连接迁移、多流消除队头阻塞及 MCU 算力/RAM 边界 |
| [DNS over QUIC Datagram 扩展与 IoT 资源节省](papers/dns-over-quic-datagram-iot.md) | 🟠 深入 | 用 RFC 9221 QUIC Datagram 替代 RFC 9250 独立双向流承载高频短 DNS 查询，削减受限终端流状态内存与信令能耗（IEEE IoT-J 2025） |
| [DTLS 与 TLS 1.3 在 IoT 协议安全中的对比](papers/dtls-tls13-comparison.md) | 🟡 进阶 | RFC 8446 vs RFC 9147 记录头字节开销、Epoch/Sequence 显式序号与防重放滑动窗口、`HelloRetryRequest` Cookie 抗放大攻击 |
| [WireGuard VPN 在 IoT 中的应用](papers/wireguard-vpn-iot.md) | 🟡 进阶 | `Noise_IKpsk2` 单往返握手（148 B / 92 B）、ChaCha20-Poly1305 在无 AES 指令核上的吞吐优势、Cryptokey Routing 与 MTU 分片 |
| [多路径传输 MPTCP 在 IoT 中的应用](papers/mptcp-multipath-transport.md) | 🟡 进阶 | RFC 8684 `MP_CAPABLE`/`MP_JOIN`/`DSS` 双层序列号映射、Wi-Fi+蜂窝异构链路下的接收窗口队头阻塞与调度器设计 |
| [IoT 低延迟传输优化技术](papers/low-latency-transport.md) | 🟡 进阶 | 端到端时延拆解、TCP Fast Open、BBR 带宽时延积（BDP）控制，以及丢包率 $p$ 下前向纠错（FEC）与 ARQ 重传的尾延迟权衡 |
| [IoT 流量工程与拥塞控制](papers/traffic-engineering-congestion.md) | 🟡 进阶 | 汇聚树“漏斗效应”拥塞崩溃、CoAP CoCoA 动态 RTO 估计、FQ-CoDel 队列驻留时间控制与 ECN 显式拥塞通知 |
| [IoT 服务质量 QoS 自适应机制](papers/qos-adaptive-iot.md) | 🟡 进阶 | DiffServ DSCP 优先级队列、令牌桶 $(r, b)$ 流量整形突发上界计算与链路感知的采样率/编码率动态降级 |

### 三、受限 IP 组网与无线传感网路由（3 篇）

解决如何把 40 字节 IPv6 报头塞进百字节无线短帧，以及如何在有损多跳网格中构造低能耗、抗攻击的路由拓扑。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [IPv6/6LoWPAN/RPL：物联网 IP 化协议栈](papers/ipv6-6lowpan-rpl.md) | 🟡 进阶 | RFC 6282 IPHC/NHC 将 48 B IPv6+UDP 头压缩至 6–7 B 的逐位映射、分片脆弱性、RPL DODAG 构建与 MRHOF/ETX 路径代价计算 |
| [AI 驱动的无线传感网路由优化](papers/wsn-routing-drl.md) | 🟠 深入 | 一阶无线电收发能耗模型 $E_{\text{TX}}(k,d)$、网络寿命与空洞问题，以及基于强化学习的能量-链路质量联合选路与训练开销边界 |
| [RPL 入侵检测中的路由指标与无线特征融合](papers/rpl-radio-feature-intrusion-detection.md) | 🟠 深入 | 将 RPL 路由层统计量与底层 TX/RX 射频活动及 RSSI 特征融合输入 LSTM，提升 Worst Parent 与 DIS 洪泛攻击检测率（arXiv:2606.07282） |

### 四、工业确定性网络与精密时间同步（3 篇）

解决工业控制闭环、机器人同步与车载骨干网对微秒级有界时延和亚微秒级全网时钟对齐的刚性需求。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [TSN/DetNet 确定性网络](papers/tsn-detnet-industrial.md) | 🟠 深入 | IEEE 802.1Qbv 时间感知整形（TAS）门控表（GCL）、保护带与 802.1Qbu 帧抢占开销手算，以及 L2 TSN 到 L3 IETF DetNet 的扩展边界 |
| [精密时间同步协议：从 NTP 到 IEEE 1588 PTP](papers/time-sync-ptp.md) | 🟠 深入 | PTP / 802.1AS 四时间戳主从时钟偏移 $\theta$ 与路径延迟 $d$ 推导及纳秒级手算、MAC/PHY 硬件时间戳消抖与非对称链路误差边界 |
| [OPC UA over TSN：工业互联网融合](papers/opc-ua-tsn-industrial.md) | 🟡 进阶 | OPC UA PubSub UADP 无连接二进制帧结构、信息模型到 TSN VLAN PCP 及 802.1Qbv 门控时隙的端到端周期对齐设计 |

### 五、可编程数据平面与新型网络架构（7 篇）

突破传统固定功能交换机与纯 IP 宿主寻址局限，探索数据面线速解析、按需切片、内容寻址与网络编码。

| 技术卡片 | 难度 | 解决的具体技术问题与核心机制 |
|----------|------|------------------------------|
| [软件定义网络在物联网中的应用](papers/sdn-iot-networking.md) | 🟠 深入 | 控制面与转发面解耦、OpenFlow/SDN-WISE 流表架构、交换机 TCAM 条目容量瓶颈与控制器首包流表下发 RTT 账本 |
| [P4 协议感知流水线用于 MQTT 边缘安全](papers/protocol-aware-p4-mqtt-security.md) | 🟠 深入 | 在 P4 可编程数据面直接解析 MQTT 报头、校验会话状态机并执行字节级 Topic 前缀授权与限速（arXiv:2601.07536） |
| [5G 网络切片与物联网](papers/network-slicing-iot.md) | 🟠 深入 | 3GPP S-NSSAI（SST+SD）标识体系、RAN 物理资源块（PRB）调度隔离、核心网 UPF 分流与 eMBB/URLLC/mMTC 多业务 SLA 保障 |
| [命名数据网络 NDN-IoT](papers/named-data-networking-iot.md) | 🟠 深入 | TLV 编码的 Interest/Data 报文、CS（内容存储）/ PIT（待定请求表）/ FIB 三表转发状态机、网内缓存收益与 PIT 洪泛内存边界 |
| [APN6 应用感知网络](papers/apn6-application-aware.md) | 🟡 进阶 | 利用 IPv6 逐跳/目的选项扩展头（HBH/DOH）携带应用 SLA 标识并联动 SRv6 选路，及其在公网安全域边界的剥离约束 |
| [意图驱动网络 IBN 在 IoT 中的应用](papers/intent-based-networking-iot.md) | 🟡 进阶 | 从声明式业务 SLA 到 YANG 数据模型与 NETCONF/RESTCONF 配置的编译流水线、策略冲突检测与遥测闭环验证 |
| [网络编码在 IoT 中的应用](papers/network-coding-iot.md) | 🟡 进阶 | 有限域 $\mathbb{F}_{2^8}$ 上的随机线性网络编码（RLNC）矩阵满秩解码手算、广播重传次数削减与编码系数头/高斯消元算力开销 |

---

## 按工程问题选读路线

- **受限低功耗无线传感器接入（MCU + 电池供电）**：
  [IoT 应用层协议全面对比](papers/iot-app-protocols.md) → [IPv6/6LoWPAN/RPL](papers/ipv6-6lowpan-rpl.md) → [CoAP 与 LwM2M](papers/coap-lwm2m-constrained.md) → [DTLS 与 TLS 1.3 对比](papers/dtls-tls13-comparison.md)
- **海量设备上云、移动车联网与弱网消息通道**：
  [MQTT 5.0 深度解析](papers/mqtt5-deep-dive.md) → [QUIC 适用性分析](papers/quic-iot-applicability.md) → [多路径传输 MPTCP](papers/mptcp-multipath-transport.md) → [WireGuard VPN](papers/wireguard-vpn-iot.md)
- **工业控制实时总线与工厂互联**：
  [精密时间同步 PTP](papers/time-sync-ptp.md) → [TSN/DetNet 确定性网络](papers/tsn-detnet-industrial.md) → [OPC UA over TSN](papers/opc-ua-tsn-industrial.md) → [DDS 数据分发服务](papers/dds-data-distribution.md) → [边缘网关协议转换](papers/edge-gateway-protocol-conversion.md)

---

## 与上下游各层的接口关系

- **向下承接 [第二层：无线接入](../connectivity/index.md)**：物理与 MAC 层的最大帧长（MTU）、空口速率、误包率及休眠占空比（如 eDRX/PSM、TSCH 时隙）直接决定了本层必须采用 6LoWPAN/SCHC 压缩、UDP/QUIC 还是 TSN 门控调度。
- **向上支撑 [第四层：计算平台](../computing/index.md)**：边缘网关消息总线、KubeEdge 云边元数据同步、MEC 本地分流与计算任务卸载均依赖本层提供的确定性传输和发布/订阅通道。
- **横向耦合 [第六层：安全与隐私](../security/index.md) 与 [第七层：综合应用](../applications/index.md)**：TLS 1.3/DTLS 1.3/OSCORE/WireGuard 及数据面 P4/RPL 异常检测与第六层零信任及入侵检测协同工作，共同满足第七层车联网 V2X、智能电网和工业控制系统的端到端时延与可靠性预算。
