---
schema_version: '1.0'
id: dns-over-quic-datagram-iot
title: DNS over QUIC Datagram 扩展与 IoT 资源节省
layer: 3
content_type: paper_reading
difficulty: advanced
reading_time: 16
prerequisites:
  - quic-iot-applicability
  - dtls-tls13-comparison
  - low-latency-transport
tags:
  - DNS
  - QUIC
  - Datagram
  - IoT资源约束
  - 传输协议
target_paper:
  title: "A Datagram Extension to DNS over QUIC: Proven Resource Conservation in the Internet of Things"
  authors:
    - Darius Saif
    - Ashraf Matrawy
  year: 2025
  doi: 10.1109/JIOT.2025.3584661
  url: https://arxiv.org/abs/2504.09200v2
---
# DNS over QUIC Datagram 扩展与 IoT 资源节省

> **目标论文**：D. Saif and A. Matrawy (Carleton University), *"A Datagram Extension to DNS over QUIC: Proven Resource Conservation in the Internet of Things,"* IEEE Internet of Things Journal (arXiv:2504.09200), 2025. DOI: `10.1109/JIOT.2025.3584661`.

## 1. 真实痛点：为什么标准 DoQ（RFC 9250）会拖累受限 IoT 终端？

传统明文 UDP/53 DNS 查询完全暴露物联网终端访问的云端域名（进而泄露设备型号、厂商和用户作息规律），且易遭受局域网 DNS 投毒。为此，IETF 先后标准化了基于 TCP+TLS 的 DoT（RFC 7858）、基于 HTTP/2 或 HTTP/3 的 DoH（RFC 8484）以及基于 QUIC 的 **DNS over QUIC（DoQ，RFC 9250）**。与 DoT 和 DoH 相比，DoQ 消除了 TCP 握手叠加 TLS 握手的往返延迟、避免了多查询共享单 TCP 连接时的传输层队头阻塞，也砍掉了 HTTP 头部冗余。

然而，当把标准 DoQ 部署到每小时发起数十次域名解析（连接 MQTT Broker、NTP 授时服务器、OTA 固件源与多微服务 API）的电池供电或低内存 IoT 节点时，**RFC 9250 第 4.2 节的一项强制设计成了资源瓶颈**：标准 DoQ 规定，在同一条长驻 QUIC 连接内，**每一次独立的 DNS 查询与响应必须分配并独占一条全新的客户端发起双向 QUIC 流（Client-Initiated Bidirectional Stream）**，查询发完置 `FIN` 半关闭，响应收完彻底销毁该流。

对于单包通常只有 30–90 字节的一问一答式 DNS 事务，每查一次域名就走一遍完整 QUIC 流生命周期，会引入三笔本不必要的开销：

1. **流状态机内存开销**：客户端与递归解析器每建一条 QUIC `STREAM`，就必须在堆上分配流控制块（发送/接收重排序缓冲区、流级偏移量 `Offset`、流级流量控制窗口 `MAX_STREAM_DATA` 及六态生命周期状态机）。
2. **流控信令放大**：随着同一连接上累积查询次数达到初始 `initial_max_streams_bidi` 上限，对端必须周期性发送 `MAX_STREAMS` 控制帧放行新流 ID，并在流关闭与确认过程中产生额外控制帧交互。
3. **CPU 周期与电池能耗**：频繁创建/回收流对象、维护流级有序字节流抽象对短事务毫无增益，却持续消耗嵌入式 CPU 周期与射频唤醒时间。

Saif 与 Matrawy 在本文中提出并实证了一个兼容现有 QUIC 协议栈的轻量级扩展：**利用 QUIC 不可靠数据报扩展（RFC 9221 `DATAGRAM` Frame）直接承载 DoQ 查询与响应**，将“每事务建一条可靠流”降维为“加密 QUIC 连接内的无流事务数据报”。

---

## 2. 协议机制与输入/输出帧结构拆解

### 2.1 连接协商与传输参数握手

该扩展不修改 QUIC v1（RFC 9000）底层加密机制，仅在 TLS 1.3 握手交换 QUIC Transport Parameters（传输参数）时启用 RFC 9221 定义的 `max_datagram_frame_size`（参数 ID `0x20`）：

- **输入条件**：客户端在 `ClientHello` 内嵌的 QUIC 传输参数中通告 ALPN `doq`（或扩展协商标识）以及非零的 `max_datagram_frame_size`（例如 `1200` 字节，确保装入最小 1280 B IPv6/QUIC PMTU 内而不触发 IP 分片）。
- **协商判定**：若递归解析器同样在 `EncryptedExtensions` 中返回 `max_datagram_frame_size > 0`，双方即激活 Datagram 承载路径；若解析器不支持（返回缺失或为 `0`），客户端无缝回退至 RFC 9250 标准双向 `STREAM` 模式，零断连兼容。

### 2.2 标准 Stream DoQ vs Datagram DoQ 报文帧字节布局

在标准 DoQ（RFC 9250）中，由于一条流上可分片传输，DNS 报文前必须额外加 2 字节显式长度前缀（2-octet length field），且外层包裹带 `Stream ID`、`Offset`、`Length` 的 `STREAM` 帧（类型 `0x08..0x0f`）。同时 RFC 9250 规定流内 DNS Header 的 `Message ID` 必须填 `0`（靠 `Stream ID` 区分并发请求）。

而在本文的 **Datagram DoQ** 模式中：
1. 一个 `DATAGRAM` 帧（帧类型 `0x30` 无长度字段填满包尾，或 `0x31` 含变长整数长度字段）天然具备报文边界，因此无需流偏移量与流生命周期管理；
2. 由于所有并发 DNS 查询共享同一 QUIC 连接的 Datagram 通道，**重新启用 DNS 12 字节固定头中的 16-bit `Transaction ID`（或客户端本地映射表）来匹配并发请求与响应**，既保持单包加密防窃听（外层仍是 QUIC 1-RTT Short Header + AEAD 密文），又彻底省去流分配。

```text
[标准 DoQ: QUIC 1-RTT 包内嵌 STREAM 帧 (RFC 9250)]
+------------------+-----------------------------------------------+-------------------+
| QUIC Short Hdr   | STREAM Frame Hdr                              | Payload           |
| 1B Flag + DCID + | Type(1B: 0x0b..0x0f) + StreamID(1-4B VarInt)  | DNS Len (2B) +    |
| Packet Num(1-4B) | + [Offset(VarInt)] + Length(1-2B VarInt)      | DNS Msg (ID=0x00) |
+------------------+-----------------------------------------------+-------------------+
                                                                   + AEAD Auth Tag(16B)

[本文扩展: QUIC 1-RTT 包内嵌 DATAGRAM 帧 (基于 RFC 9221)]
+------------------+-----------------------------------+-------------------------------+
| QUIC Short Hdr   | DATAGRAM Frame Hdr                | Payload                       |
| 1B Flag + DCID + | Type(1B: 0x30 或 0x31)            | DNS Msg (16-bit TxID 匹配并发) |
| Packet Num(1-4B) | + [Length(1-2B VarInt, 若 0x31)]  | (无 2B 流长度前缀，无 StreamID)|
+------------------+-----------------------------------+-------------------------------+
                                                       + AEAD Auth Tag (16B)
```

### 2.3 交互状态机与丢包恢复分工

```text
IoT Client (DoQ-Datagram)                           DoQ Recursive Resolver
   |                                                          |
   |--- 1. QUIC Initial (TLS ClientHello, ALPN="doq",     --->|
   |       max_datagram_frame_size = 1200)                    |
   |<-- 2. QUIC Initial + Handshake (ServerHello, EE:     ----|
   |       max_datagram_frame_size = 1200, Cert, Fin)         |
   |--- 3. QUIC Handshake Finished + 1-RTT DATAGRAM(0x30) --->| [1-RTT 握手完成同包发查询]
   |       [DNS Query: TxID=0x4a2f, QNAME=mqtt.iot.local]     | (零 Stream 对象创建)
   |                                                          |
   |<-- 4. QUIC 1-RTT DATAGRAM(0x30)                      ----|
   |       [DNS Resp:  TxID=0x4a2f, A=203.0.113.10, TC=0]     |
   |--- 5. QUIC ACK Frame (可捎带或按 max_ack_delay 延迟确认) ->| (仅用于拥塞窗口/RTT估计，不重传旧报文)
   |                                                          |
   |   [异常分支 A: 应用层查询超时未收到 TxID=0x4a2f]           |
   |--- 6a. 应用层定时器触发新 DATAGRAM 重试 (新 Packet Num) ->| (避免传输层重传过期旧数据)
   |   [异常分支 B: 响应超过 max_datagram_frame_size 置 TC=1]  |
   |--- 6b. 仅对该大包临时开启 1 条标准 DoQ STREAM 获取完整响应->|
```

注意关键协议细节：根据 RFC 9221，QUIC 传输层依然会对包含 `DATAGRAM` 帧的 QUIC 数据包发送 `ACK` 帧以更新 RTT 估计和拥塞窗口（如 CUBIC/BBR），但**一旦判定某 QUIC 数据包丢失，QUIC 传输层不会自动重传其中的 `DATAGRAM` 帧**，而是把超时重传决策交还给上层 DNS 客户端逻辑（与传统 UDP DNS 超时重试状态机完全一致，从而省去传输层重传重排序缓冲）。当响应体积超过 `max_datagram_frame_size`（例如携带大型 DNSSEC 签名链导致 `TC=1` 截断标志置位）时，客户端才在同一 QUIC 连接内按需打开一条标准双向 `STREAM` 拉取完整响应。

---

## 3. 定量开销手算算例：长连接 200 次 DNS 查询的资源账本

考虑一台智能楼宇边缘传感器节点，在 1 小时会话内复用同一条 QUIC 连接（支持 0-RTT/会话恢复或保持连接空闲迁移）发起 $N = 200$ 次典型 `A/AAAA` 域名解析，每次请求 DNS 净荷 $L_q = 36\text{ B}$、响应净荷 $L_r = 52\text{ B}$。

### 3.1 帧头与流控信令字节对比

1. **单次事务帧头差值**：
    - 标准 Stream DoQ：当客户端双向流序号 `Stream ID` 增长超过 $63$（即第 17 次客户端双向流，`Stream ID` $= 4 \times 16 = 64$，因低 2 位标识发起方与单双向 `0b00`）时，QUIC 变长整数编码 `Stream ID` 从 $1\text{ B}$ 升至 $2\text{ B}$（范围 $64 \dots 16383$）。加上 `STREAM` 帧类型 $1\text{ B}$、长度字段 $1\text{ B}$ 及 RFC 9250 强制的 $2\text{ B}$ DNS 长度前缀，单向封装头为 $1 + 2 + 1 + 2 = 6\text{ B}$，一问一答共 $12\text{ B}$。
    - Datagram DoQ：若单包仅承载一条 DNS 报文并置于包尾，使用 `0x30` 型 `DATAGRAM` 帧仅需 **$1\text{ B}$ 帧类型字段**，无需 `Stream ID` 和 $2\text{ B}$ DNS 长度前缀，一问一答封装头共 $2\text{ B}$。仅帧头即每次事务省去 $10\text{ B}$，200 次查询直接减少约 $2000\text{ B}$ 加密净荷。
2. **流配额控制信令消除**：
    - 标准 Stream DoQ：受限栈通常将 `initial_max_streams_bidi` 设为较小值（如 $8$ 或 $16$）以限制并发内存峰值。完成 $200$ 条独立流期间，服务端至少需下发 $\lceil (200 - 16)/8 \rceil = 23$ 个 `MAX_STREAMS` 控制帧（每帧及对应确认与状态更新额外消耗空口包或捎带空间），而 Datagram DoQ 的 `MAX_STREAMS` 信令开销严格为 **$0$**。

### 3.2 客户端堆内存（RAM）驻留对比

在典型嵌入式 QUIC 实现（如基于 `lsquic` / `aioquic` / `picoquic` 结构的客户端状态对象）中：
- 连接级共享上下文（TLS 密钥对、拥塞窗口、Connection ID 表）设为固定基线 $M_{\text{conn}}$；
- 每条活动双向 `STREAM` 对象需维护流结构体 + 发送/接收环形或分片链表指针 + 流级流控计数器，即使最小化裁剪，每个并发流结构体 $M_{\text{stream}}$ 也占用约 $256\text{ B} \sim 1\text{ KB}$（通用栈中含默认流缓冲常达 $2 \sim 4\text{ KB}$）。
- 若网关代理或突发唤醒期间并发 $K = 16$ 条未决 DNS 查询：

    $$M_{\text{peak, stream}} = M_{\text{conn}} + K \cdot M_{\text{stream}} + K \cdot B_{\text{reasm}}$$

    取 $M_{\text{stream}} + B_{\text{reasm}} = 1.5\text{ KB}$，仅流状态区就额外吃掉 $16 \times 1.5\text{ KB} = 24\text{ KB}$ 动态堆内存，并伴随 200 次 `malloc/free` 堆碎片风险；
    而 Datagram DoQ 直接从解密后的收包线性缓冲区回调 DNS 解析器，无按流重组缓冲区，额外流状态内存为 $\mathcal{O}(1)$（仅一张 $16 \times 4\text{ B} = 64\text{ B}$ 的在途 `TxID` 超时登记表）。

---

## 4. 原论文实验设定与核心实证结论

Saif 与 Matrawy 在受控实验平台上实现了支持 RFC 9221 Datagram 扩展的 DoQ 客户端与解析器原型，并与标准 RFC 9250 Stream-based DoQ 在真实 DNS 查询流量轨迹及不同网络条件下进行了系统级对比测量（覆盖内存占用、CPU 开销、控制信令、功耗与查询完成延迟五个维度）：

1. **内存与 CPU 资源显著节约**：在持续高事务频率的 IoT DNS 查询负载下，Datagram DoQ 消除了每次查询实例化与销毁 QUIC 流的软件路径，实测客户端内存占用、CPU 处理时间与设备能耗均较标准 Stream DoQ 取得可统计验证的下降（这也是论文标题 *"Proven Resource Conservation"* 的实证依据）。
2. **信令与字节效率提升**：抓包统计确认 Datagram 模式彻底消除了流级生命周期管理与流控窗口更新信令，总交互字节数更紧凑。
3. **端到端延迟不退化**：在正常链路与轻中度丢包条件下，Datagram DoQ 的事务完成延迟与标准 DoQ 持平甚至略优（少了流分配与流层重排序锁开销），同时完整保留了 QUIC 的 TLS 1.3 加密隐私与 0-RTT/连接复用优势。

---

## 5. 适用边界与工程局限

1. **大型 DNS 响应（如 DNSSEC / 后量子签名证书链）的分片边界**：`DATAGRAM` 帧严禁跨 QUIC 包分片，单帧上限受路径 MTU（通常 $\sim 1200\text{ B}$ 净荷）硬性卡死。一旦查询触发包含多个 RRSIG/DNSKEY 的大型 DNSSEC 响应（常达 $1500 \sim 4000\text{ B}$），Datagram 模式会收到 `TC=1` 截断包并额外多花 1 个 RTT 回退到 Stream 模式重查。因此在重度依赖大型 DNSSEC 记录的场景下，直接走 Stream DoQ 反而少一次往返。
2. **高丢包弱网下的重传粒度差异**：标准 Stream DoQ 直接复用 QUIC 传输层基于精确 RTT（PTO）与 SACK 等效 ACK 范围的快速丢包检测重传；而 Datagram DoQ 丢包后依赖应用层 DNS 超时定时器（若超时阈值设得过粗如固定 1–2 秒，弱网尾延迟会比 QUIC 流层 PTO 重传劣化，工程实现必须把 QUIC 测得的平滑 `smoothed_rtt` 导出给 DNS 重试定时器）。
3. **超低端 Class 0/1 MCU 仍受限于 QUIC 基础栈体积**：Datagram 扩展省去的是“每条查询的流管理增量开销”，但并未省去 QUIC 本身的 TLS 1.3 密码库与连接状态机（Flash 通常仍需 $60 \sim 150\text{ KB}$）。仅有 $<32\text{ KB}$ RAM 的 802.15.4 传感节点仍更适合使用 CoAP over OSCORE + DoC（DNS over CoAP，RFC 9664），而由边缘网关统一向上游发起 Datagram DoQ 聚合解析。

---

## 参考文献

[1] D. Saif and A. Matrawy, "A Datagram Extension to DNS over QUIC: Proven Resource Conservation in the Internet of Things," *IEEE Internet of Things Journal*, 2025, doi: 10.1109/JIOT.2025.3584661 (arXiv:2504.09200).  
[2] C. Huitema, S. Dickinson, and A. Mankin, "DNS over Dedicated QUIC Connections," IETF RFC 9250, May 2022.  
[3] T. Pauly, E. Kinnear, and D. Schinazi, "An Unreliable Datagram Extension to QUIC," IETF RFC 9221, Mar. 2022.  
[4] J. Iyengar and M. Thomson, "QUIC: A UDP-Based Multiplexed and Secure Transport," IETF RFC 9000, May 2021.  
[5] M. Lenders, C. Amsüss, C. Gündoğan, T. C. Schmidt, and M. Wählisch, "DNS over CoAP (DoC)," IETF RFC 9664, Nov. 2024.
