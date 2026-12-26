---
schema_version: '1.0'
id: iot-app-protocols
title: IoT 应用层协议全面对比：MQTT vs CoAP vs LwM2M vs AMQP vs HTTP
layer: 3
content_type: comparison
difficulty: intermediate
reading_time: 28
prerequisites:
  - mqtt5-deep-dive
  - coap-lwm2m-constrained
tags:
  - MQTT
  - CoAP
  - LwM2M
  - AMQP
  - HTTP
  - 应用层协议
  - 协议选型
  - QoS
---
# IoT 应用层协议全面对比：MQTT vs CoAP vs LwM2M vs AMQP vs HTTP

## 1. 工程痛点：为什么不能全网统一跑 HTTPS + JSON？

设想一块安装在地下管网的 NB-IoT 智能水表：依靠一节 $2400\text{ mAh}$（$3.6\text{ V}$）锂亚硫酰氯电池工作，设计寿命 $8$ 年，主控为 $64\text{ KiB}$ SRAM / $256\text{ KiB}$ Flash 的 Cortex-M33 MCU，每次从 PSM（Power Saving Mode）深度睡眠唤醒只上报 $32\text{ B}$ 累计流量、管压、水温与电池电压。

如果直接套用 Web 后端习惯的 **HTTP/1.1 over TLS 1.3（短连接）**：
1. **建连往返与射频耗电失控**：唤醒后必须先跑 TCP 三次握手（$1\text{ RTT}$）+ TLS 1.3 证书握手（$1\text{ RTT}$，上下行交换约 $2.2\text{–}3.5\text{ KiB}$）+ HTTP 请求/响应（$1\text{ RTT}$）+ TCP 四次挥手。在 NB-IoT 弱覆盖区（$\text{RTT} \approx 1.2\text{ s}$），单次上报把模组锁在 RRC Connected 高功耗态（峰值发送电流 $120\text{–}220\text{ mA}$）长达 $4\text{–}6\text{ s}$，不到一年就会抽干电池。
2. **报头倒挂**：每次请求的 ASCII 文本头（`Host`、`Authorization`、`Content-Type`、`User-Agent`）动辄 $220\text{–}500\text{ B}$，有效载荷占比不足 $10\%$。
3. **缺少异步下行与多方分发能力**：传感器到云端、边缘网关到 MES 消息总线、运维平台到百万终端固件管理，各自需要长连接异步推送、无连接低功耗唤醒、标准设备对象模型或严格消费者信用流控。

这正是 **MQTT 5.0**、**CoAP**、**LwM2M**、**AMQP 1.0** 与 **HTTP/1.1 & HTTP/3** 在物联网协议栈中分化的物理根源。

```mermaid
flowchart LR
  subgraph S1["受限终端侧 (RFC 7228 Class 1/2)"]
    N1["电池/LPWAN 传感器"]
    N2["常供电 Wi-Fi/以太网 PLC"]
  end
  subgraph S2["边缘汇聚与云接入层"]
    GW["边缘网关 / 协议代理"]
    BRK["MQTT Broker / LwM2M Server"]
  end
  subgraph S3["企业与数据平台侧"]
    BUS["AMQP 1.0 企业总线"]
    APP["Web 控制台 / OTA CDN"]
  end
  N1 -->|"CoAP / LwM2M over UDP+DTLS 1.3"| GW
  N1 -->|"LwM2M over NB-IoT"| BRK
  N2 -->|"MQTT 5.0 over TCP+TLS 1.3"| BRK
  GW -->|"MQTT Sparkplug B / AMQP 1.0"| BUS
  APP -->|"HTTP/3 (QUIC) / WSS"| BRK
```

---

## 2. 五大协议帧头字节结构与核心机制

### 2.1 帧头最小字节布局对照

五种协议的线上开销差异直接取决于固定帧头、路由寻址字段与底层传输绑定：

```text
[1] MQTT 5.0 PUBLISH (OASIS, 最小 2B 固定头 + 可变头)
+------------------+----------------------+--------------------+---------------+--------------+
| Type|DUP|QoS|RET | Remaining Len (1~4B) | Topic Len(2B)+UTF8 | Packet ID(2B) | Props + Body |
|      1 Byte      |   VarInt (7b/Byte)   | (Topic Alias 可省) |  (仅 QoS 1/2) |   Variable   |
+------------------+----------------------+--------------------+---------------+--------------+

[2] CoAP Message (RFC 7252, 固定 4B 头 + Token + Delta Options)
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|Ver| T |  TKL  |      Code     |          Message ID           |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   Token (0..8 Bytes, 由 TKL 指定) ...                         |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   Options (Delta-TLV 编码) ... | 1 1 1 1 1 1 1 1 (0xFF) | Body |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+

[3] AMQP 1.0 Frame (OASIS, 固定 8B 帧头 + Described List Performative)
+-------------------------------+----------+----------+-----------------+---------------------+
|          SIZE (4 Bytes)       | DOFF(1B) | TYPE(1B) | CHANNEL (2B)    | Performative + Body |
+-------------------------------+----------+----------+-----------------+---------------------+
```

### 2.2 核心交互模型与语义差异

| 维度 | MQTT 5.0 [1] | CoAP [2] | LwM2M 1.2 [3] | AMQP 1.0 [4] | HTTP/1.1 [7] vs HTTP/3 [8] |
|------|--------------|----------|---------------|--------------|----------------------------|
| **架构范式** | Broker 中心化 Pub/Sub | REST 请求/响应 + `Observe` 订阅 | 架构于 CoAP/MQTT 之上的**对象管理模型** | 对称点对点链路（Connection/Session/Link） | 客户端-服务端请求/响应 |
| **默认传输与安全** | TCP + TLS 1.3 | UDP + DTLS 1.3 / OSCORE [11] | UDP/TCP + DTLS 1.3 / OSCORE | TCP + TLS 1.3 + SASL | TCP+TLS 1.3 (H1) / QUIC (H3) |
| **寻址与语义模型** | UTF-8 主题树（无内置载荷 Schema，可配 Topic Alias 2B 整数） | URI Option（如 `Uri-Path`），HTTP 状态码同构映射 | 严格三级 ID：`/{Object}/{Instance}/{Resource}`（如 `/3303/0/5700` 温度） | `Source` / `Target` 节点地址 + 强类型消息头/属性段 | URL + Method + MIME Headers（H3 用 QPACK 静态/动态表压缩） |
| **可靠性与流控** | QoS 0 / 1 / 2；5.0 引入 `Receive Maximum` 应用窗口 | `NON`（免确认）/ `CON`（指数退避重传 + `ACK`） | 继承 CoAP CON/NON，扩展 `pmin`/`pmax`/`gt`/`lt`/`st` 阈值上报 | 显式 `Disposition` 结算 + **`link-credit` 精确条数流控** | 传输层可靠字节流 + HTTP 状态码确认 |
| **离线与生命周期** | Persistent Session + Last Will（遗嘱报文） | 无原生 Broker 会话；靠代理缓存 | 标准 **Bootstrap / Register / Queue Mode（休眠唤醒收下行）** | 持久化队列由对端 Broker 节点提供 | 无会话保持，完全依赖轮询或长连接流 |

> **关键区分**：MQTT、CoAP、AMQP 和 HTTP 都是**数据搬运管道**（不管载荷里装的是 JSON 字符串还是乱码）；唯有 **LwM2M** 同时定义了管道绑定、**IPSO 标准对象字典**、设备引导发证（Bootstrap）与固件升级（Object `5` Firmware Update）状态机。

---

## 3. 同一基准任务定量拆算：上报 32 字节传感器遥测

为彻底消除不同论文测试口径不一致导致的误导，我们锁定**同一物理基准任务**逐字节手算协议栈全链路账本。

### 3.1 基准条件设定

- **业务载荷**：固定 $32\text{ B}$ 二进制遥测结构（含 64-bit 毫秒时间戳、三轴振动 RMS、温度、电压；在 LwM2M 下对应 $32\text{ B}$ SenML CBOR 编码块 [5]）。
- **可靠性要求**：需要服务端应用层明确确认收到（即“至少一次”投递语义：MQTT QoS 1、CoAP `CON`、AMQP `unsettled` + `Accepted`、HTTP `204 No Content`）。
- **网络与安全层统一基线**：外层统一按 **IPv4（$20\text{ B}$ 无选项头）** 统计空口 IP 包总字节数（不含 L2 以太网 $18\text{ B}$ 或蜂窝 PDCP 头）；TCP 基线取 $20\text{ B}$ 固定头，UDP 取 $8\text{ B}$ 头；安全层统一开启 **AES-128-GCM**（$16\text{ B}$ 认证标签）。

### 3.2 五协议逐层字节不跳步推演

#### （1）MQTT 5.0（QoS 1，TCP + TLS 1.3）

- **上行 `PUBLISH`**：
  - 固定头：$1\text{ B}$ 标志（`0x32`）+ $1\text{ B}$ 剩余长度 = $2\text{ B}$。
  - 可变头（常规主题 `"dev/01/t"`）：$2\text{ B}$ 长度 + $8\text{ B}$ 字符串 + $2\text{ B}$ Packet ID + $1\text{ B}$ 属性长度（`0x00`）= $13\text{ B}$。（若已在首包建立 **Topic Alias**，后续包主题名缩为空串 $2\text{ B}$，属性区填 `0x03 0x23 0x00 0x01` 共 $4\text{ B}$，加上 $2\text{ B}$ Packet ID 仅 **$8\text{ B}$**）。
  - MQTT 报文总长：$2 + 13 + 32 = 47\text{ B}$（启用 Topic Alias 为 **$42\text{ B}$**）。
  - TLS 1.3 Record（RFC 8446）：$5\text{ B}$ 记录头 + $47\text{ B}$ 明文 + $1\text{ B}$ 内层类型（`0x17`）+ $16\text{ B}$ GCM Tag = $69\text{ B}$（Topic Alias 下为 $64\text{ B}$）。
  - TCP/IPv4 封装：$20\text{ B (IPv4)} + 20\text{ B (TCP)} + 69\text{ B} = \mathbf{109\text{ B}}$（Topic Alias 下 **$\mathbf{104\text{ B}}$**）。
- **下行 `PUBACK`**：
  - MQTT 5.0 在成功（Reason Code `0x00`）且无属性时允许省略原因码与属性长度，整个 `PUBACK` 仅 $4\text{ B}$（`0x40 0x02` + $2\text{ B}$ Packet ID）→ TLS 1.3 封装后 $26\text{ B}$ → TCP/IPv4（捎带对上行数据的 TCP ACK）= **$\mathbf{66\text{ B}}$**。
  - 客户端对 `PUBACK` 回传纯 TCP ACK（若无紧邻下一条上行数据捎带）= **$\mathbf{40\text{ B}}$**。
  - **稳态单次总空口**：$109 + 66 = \mathbf{175\text{ B}}$（计入末尾独立 TCP ACK 为 **$\mathbf{215\text{ B}}$**；启用 Topic Alias 为 **$170\text{ B} / 210\text{ B}$**），应用确认延迟 **$1\text{ RTT}$**。
  - **冷启动建连开销**：TCP 三次握手（$1\text{ RTT}$，$120\text{ B}$）+ TLS 1.3 ECDHE-ECDSA 握手（$1\text{ RTT}$，约 $1,500\text{ B}$；PSK 恢复约 $380\text{ B}$）+ MQTT `CONNECT`/`CONNACK`（$1\text{ RTT}$，约 $160\text{ B}$）= **$3\text{ RTT}$**。

#### （2）CoAP（`CON POST /t`，UDP + DTLS 1.3 Unified Header）

- **上行 `CON POST`**：
  - CoAP 报文：$4\text{ B}$ 固定头 + $2\text{ B}$ Token + $2\text{ B}$ `Uri-Path: "t"` Option + $2\text{ B}$ `Content-Format: 42` Option + $1\text{ B}$ 载荷定界符 `0xFF` + $32\text{ B}$ 载荷 = $43\text{ B}$。
  - DTLS 1.3 记录层（RFC 9147 Unified Header，带 $4\text{ B}$ Connection ID 抗 NAT 漂移、$2\text{ B}$ 加密序列号、省略 Length）：$7\text{ B}$ 头 + $43\text{ B}$ 明文 + $1\text{ B}$ 内层类型 + $16\text{ B}$ GCM Tag = $67\text{ B}$。
  - UDP/IPv4 封装：$20\text{ B (IPv4)} + 8\text{ B (UDP)} + 67\text{ B} = \mathbf{95\text{ B}}$。
- **下行捎带确认 `ACK (2.04 Changed)`**：
  - CoAP 空载荷捎带响应：$4\text{ B}$ 固定头 + $2\text{ B}$ Token = $6\text{ B}$ → DTLS 1.3（下行无需 CID，$1\text{ B}$ 首字节 + $2\text{ B}$ 序列号 + $6\text{ B}$ + $1\text{ B}$ + $16\text{ B}$ Tag = $26\text{ B}$）→ UDP/IPv4 = **$\mathbf{54\text{ B}}$**（UDP 无末尾第三次纯 ACK！）。
  - **稳态单次总空口**：$95 + 54 = \mathbf{149\text{ B}}$，应用确认延迟 **$1\text{ RTT}$**。（注：若改用 RFC 8613 **OSCORE** 对象级安全 + `AES-CCM-8`，省去 DTLS 记录层后往返总空口可进一步压至 **$\mathbf{128\text{ B}}$**）。
  - **冷启动建连开销**：无 TCP 握手、无 `CONNECT` 报文！DTLS 1.3 PSK 握手仅 **$1\text{ RTT}$**（若服务端触发无状态 `HelloRetryRequest` Cookie 防放大校验则为 **$2\text{ RTT}$**）。

#### （3）LwM2M 1.2（`Send /dp` + SenML CBOR，CoAP + DTLS 1.3）

- **上行 `CON POST /dp`**：`Uri-Path: "dp"` 占 $3\text{ B}$ Option，`Content-Format: 112`（`application/senml+cbor`）占 $2\text{ B}$ Option，CoAP 报文共 $4 + 2 + 3 + 2 + 1 + 32 = 44\text{ B}$ → 经 DTLS 1.3 + UDP/IPv4 封装为 **$\mathbf{96\text{ B}}$**；下行 Piggybacked `ACK (2.04)` 为 **$\mathbf{54\text{ B}}$**。
- **稳态单次总空口**：**$\mathbf{150\text{ B}}$**（若采用 `Observe` `NON` 免确认主动通知，单次仅上行 **$\mathbf{96\text{ B}}$**，$0\text{ RTT}$ 等待）。额外生命周期成本是首次入网需发送 LwM2M `Register` 上报对象实例表（约 $140\text{–}220\text{ B}$，$1\text{ RTT}$）及到期发送轻量 `Update` 保活。

#### （4）AMQP 1.0（`Transfer` + `Disposition`，TCP + TLS 1.3）

- **上行 `Transfer` 帧**：$8\text{ B}$ AMQP 固定帧头 + $15\text{ B}$ `Transfer` Performative（Described List `0x14`，含 `handle`、`delivery-id`、`delivery-tag`、`settled=false`）+ $5\text{ B}$ `Data` Section 描述头（`0x00 0x53 0x75` + `vbin8` 长度）+ $32\text{ B}$ 载荷 = $60\text{ B}$ → TLS 1.3 $82\text{ B}$ → TCP/IPv4 = **$\mathbf{122\text{ B}}$**。
- **下行 `Disposition` 帧**：$8\text{ B}$ 帧头 + $14\text{ B}$ Performative（`role=receiver, first=id, settled=true, state=Accepted`）= $22\text{ B}$ → TLS 1.3 $44\text{ B}$ → TCP/IPv4 = **$\mathbf{84\text{ B}}$**（外加独立 TCP ACK $40\text{ B}$）。
- **稳态单次总空口**：$122 + 84 = \mathbf{206\text{ B}}$（含独立 TCP ACK 为 **$\mathbf{246\text{ B}}$**），延迟 **$1\text{ RTT}$**。
- **冷启动建连开销**：TCP（$1\text{ RTT}$）+ TLS 1.3（$1\text{ RTT}$）+ AMQP 协议头与 `Open` / `Begin` / `Attach` + 等待接收端 `Flow` 发放 `link-credit`（流水线合并后仍需 **$2\text{–}4\text{ RTT}$**）。

#### （5）HTTP/1.1 vs HTTP/3（`POST /v1/t`）

- **HTTP/1.1 over TLS 1.3**：最小紧凑请求头（请求行 + `Host` + `Content-Type` + `Content-Length` + $64\text{ B}$ Bearer Token）约 $218\text{ B}$ + $32\text{ B}$ 载荷 = $250\text{ B}$ → TLS 1.3 $272\text{ B}$ → TCP/IPv4 上行 **$\mathbf{312\text{ B}}$**；下行 `204 No Content` 响应头约 $96\text{ B}$ → TLS $118\text{ B}$ → TCP/IPv4 **$\mathbf{158\text{ B}}$**（+ $40\text{ B}$ TCP ACK）。**稳态复用总空口 = $470\text{ B}$（含 ACK 为 $\mathbf{510\text{ B}}$）**；若每次唤醒短连接重连，单次总流量飙升至 **$2,700\text{–}4,100\text{ B}$**！
- **HTTP/3 over QUIC（RFC 9114 [8] + RFC 9000 [9]）**：QPACK 静态表索引压缩 `:method: POST`、`:scheme: https`、`content-type` 后，HEADERS 帧（约 $28\text{ B}$）+ DATA 帧（$2\text{ B}$ 头 + $32\text{ B}$）= $62\text{ B}$ → QUIC `STREAM` 帧头（$3\text{ B}$）+ 1-RTT Short Header（$1\text{ B}$ 标志 + $8\text{ B}$ DCID + $2\text{ B}$ PN = $11\text{ B}$）+ $16\text{ B}$ AEAD Tag = $92\text{ B}$ → UDP/IPv4 上行 **$\mathbf{120\text{ B}}$**；下行 QPACK `204` HEADERS + QUIC `ACK` 帧 → UDP/IPv4 **$\mathbf{73\text{ B}}$**。**稳态总空口 = $\mathbf{193\text{ B}}$**；且会话恢复支持 **QUIC $0\text{-RTT}$** 首包携带幂等遥测（注意首次握手客户端 `Initial` 包受 RFC 9000 §14.1 反放大约束必须填充至 $\ge 1,200\text{ B}$）。

### 3.3 全维度定量账本汇总（含 MCU RAM / Flash 占用）

结合 RFC 7228 [6] 受限设备分级（Class 1: $\sim 10\text{ KiB}$ RAM / $100\text{ KiB}$ Flash；Class 2: $\sim 50\text{ KiB}$ RAM / $250\text{ KiB}$ Flash）与主流嵌入式协议栈（Zephyr / lwIP / Mbed TLS / coreMQTT / Anjay / Qpid Proton / picoquic）编译实测口径：

| 协议方案（含传输与安全栈） | 32B 遥测稳态往返空口 (IPv4) | 冷启动建连至首包确认 RTT | 恢复会话首包确认 RTT | 嵌入式协议栈+安全库 Flash | 单连接常驻+峰值 RAM |
|----------------------------|-----------------------------|--------------------------|----------------------|---------------------------|---------------------|
| **CoAP CON + DTLS 1.3 (PSK)** | **$149\text{ B}$**（OSCORE 可至 $128\text{ B}$） | $1\text{–}2\text{ RTT}$（视 Cookie） | $1\text{ RTT}$ | $38\text{–}65\text{ KiB}$ | **$8\text{–}16\text{ KiB}$** (Class 1/2) |
| **LwM2M 1.2 + CoAP + DTLS** | **$150\text{ B}$**（NON Notify $96\text{ B}$） | $2\text{–}3\text{ RTT}$（含 Register） | $1\text{ RTT}$ | $65\text{–}115\text{ KiB}$ | **$16\text{–}32\text{ KiB}$** (Class 2) |
| **MQTT 5.0 QoS 1 + TLS 1.3** | **$175\text{–}215\text{ B}$**（Alias $170\text{ B}$） | $3\text{ RTT}$ | $2\text{–}3\text{ RTT}$（TCP 占 $1$） | $90\text{–}150\text{ KiB}$ | **$28\text{–}56\text{ KiB}$** (注 1) |
| **HTTP/3 + QUIC** | **$193\text{ B}$** | $1\text{–}2\text{ RTT}$（首包 $\ge 1200\text{ B}$） | **$1\text{ RTT}$（$0\text{-RTT}$ 发数据）** | $180\text{–}320\text{ KiB}$ | **$50\text{–}120\text{ KiB}$** (高阶 MCU/网关) |
| **AMQP 1.0 + TLS 1.3** | **$206\text{–}246\text{ B}$** | $3\text{–}4\text{ RTT}$ | $3\text{ RTT}$ | $145\text{–}260\text{ KiB}$ | **$48\text{–}96\text{ KiB}$** (Linux 网关级) |
| **HTTP/1.1 + TLS 1.3** | **$470\text{–}510\text{ B}$** | $2\text{ RTT}$（数据第 $3\text{ RTT}$ 完） | $2\text{ RTT}$ | $85\text{–}140\text{ KiB}$ | **$26\text{–}52\text{ KiB}$** |

> **注 1（TLS 缓冲区爆内存陷阱）**：RFC 8446 规定 TLS 记录层最大明文分片为 $16\text{ KiB}$。若在 MCU 上未启用 TLS Record Size Limit 扩展（RFC 8449）裁剪收发缓冲区，仅 Mbed TLS 默认分配的 `16 KiB IN + 16 KiB OUT` 两个 I/O 缓冲就会瞬间吃掉 **$32\text{ KiB}$ RAM**，直接令 $64\text{ KiB}$ SRAM 的 MCU 堆栈溢出！嵌入式端必须协商 $1\text{–}4\text{ KiB}$ 最大记录长度。

---

## 4. 明确选型边界与失效条件

工程选型不找“平均分最高”，而是看**哪条物理红线先被击穿**：

1. **深度休眠电池节点 / LPWAN（NB-IoT、LTE-M）与 6LoWPAN（IEEE 802.15.4 $127\text{ B}$ 帧）$\rightarrow$ 选 CoAP 或 LwM2M**
   - **硬边界**：IEEE 802.15.4 物理帧仅 $127\text{ B}$，扣除 MAC 头与 6LoWPAN 压缩头后单帧有效载荷约 $88\text{–}96\text{ B}$。TCP 握手与 TLS 大包会触发灾难性的 6LoWPAN 多片分片；而 CoAP + OSCORE 单包刚好塞进 $1\text{–}2$ 个物理帧，无需维护 TCP 连接态，唤醒发完收到 ACK 立即断电。
   - 若涉及跨厂商运营商级十万台表计的生命周期（自动发证、远程改采样周期、差分 OTA、休眠队列 Queue Mode），直接上 **LwM2M 1.2**，不要在裸 CoAP/MQTT 上重复造私有的设备管理状态机。

2. **常供电或分钟级长连接设备、双向低延迟控制与边缘遥测汇聚 $\rightarrow$ 选 MQTT 5.0（工业侧配 Sparkplug B）**
   - **硬边界**：企业/家用 NAT 路由器对 UDP 映射老化极快（常 $30\text{–}60\text{ s}$），UDP 设备若想随时接收云端异步指令，保活负担反而高于 TCP。MQTT 建立一条 TLS 长连接后摊薄握手成本，配合 MQTT 5.0 的 `Topic Alias`（省主题字节）、`Receive Maximum`（防慢节点被打爆）和 `Shared Subscriptions`（云端消费者水平扩展）是遥测主干首选。
   - **失效点**：切勿高估 **MQTT QoS 2**——四步握手（`PUBLISH → PUBREC → PUBREL → PUBCOMP`）需要 $2\text{ RTT}$ 且双端持久化未决 Packet ID，弱网重连极易引发队列阻塞；工业实践普遍采用 **MQTT QoS 1 + 载荷携带业务唯一幂等序号**。

3. **边缘网关向企业云/IT 消息总线多设备复用与严格背压传输 $\rightarrow$ 选 AMQP 1.0**
   - **硬边界**：一台工业网关代理南向 $300$ 台 Modbus/OPC UA 设备时，AMQP 1.0 能在**单条 TLS/TCP 连接**内为每台子设备建立独立 `Link`，各设备拥有独立身份令牌与独立 `link-credit` 信用配额——下游某个业务库卡死只会耗尽对应 `Link` 的信用停发，绝不拖垮整条网关连接，这是 MQTT 单连接混传难以做到的隔离度。
   - **失效点**：严禁往 $< 128\text{ KiB}$ RAM 的裸机/RTOS 传感器硬塞 AMQP 1.0 客户端。

4. **大块固件包（OTA）、边缘相机抓拍上传、Web 浏览器直连与移动切网 $\rightarrow$ 选 HTTP/2、HTTP/3（或 MQTT over WSS）**
   - **硬边界**：用 MQTT 传 $20\text{ MB}$ 固件包会把单连接变成大象流阻塞同连接心跳，还会撑爆 Broker 内存；用 CoAP Block-wise（RFC 7959，每块 $256\text{–}1024\text{ B}$ 停等确认）在广域网上吞吐极低。大对象下载/上传直接走 CDN 友好的 **HTTP/2 或 HTTP/3 Range 断点续传**，仅用 MQTT/LwM2M 下发固件 URL、SHA-256 摘要与升级触发指令（控制面与大文件数据面分离）。

---

## 参考文献

[1] OASIS, "MQTT Version 5.0," OASIS Standard, Mar. 2019. [Online]. Available: https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html

[2] Z. Shelby, K. Hartke, and C. Bormann, "The Constrained Application Protocol (CoAP)," IETF RFC 7252, Jun. 2014.

[3] OMA SpecWorks, "Lightweight Machine to Machine Technical Specification: Core, Version 1.2," Open Mobile Alliance, Nov. 2020.

[4] OASIS, "OASIS Advanced Message Queuing Protocol (AMQP) Version 1.0," OASIS Standard (ISO/IEC 19464:2014), Oct. 2012.

[5] C. Jennings, Z. Shelby, J. Arkko, A. Keranen, and C. Bormann, "Sensor Measurement Lists (SenML)," IETF RFC 8428, Aug. 2018.

[6] C. Bormann, M. Ersue, and A. Keranen, "Terminology for Constrained-Node Networks," IETF RFC 7228, May 2014.

[7] R. Fielding, M. Nottingham, and J. Reschke, "HTTP/1.1," IETF RFC 9112, Jun. 2022.

[8] M. Bishop, Ed., "HTTP/3," IETF RFC 9114, Jun. 2022.

[9] J. Iyengar and M. Thomson, Eds., "QUIC: A UDP-Based Multiplexed and Secure Transport," IETF RFC 9000, May 2021.

[10] E. Rescorla, H. Tschofenig, and N. Modadugu, "The Datagram Transport Layer Security (DTLS) Protocol Version 1.3," IETF RFC 9147, Apr. 2022.

[11] G. Selander, J. Mattsson, F. Palombini, and L. Seitz, "Object Security for Constrained RESTful Environments (OSCORE)," IETF RFC 8613, Jul. 2019.

[12] T. Yokotani and Y. Sasaki, "Comparison with HTTP and MQTT on required network resources for IoT," in *Proc. IEEE Int. Conf. Control, Electron., Renew. Energy Commun. (ICCEREC)*, Bandung, Indonesia, 2016, pp. 1–6.

[13] D. Thangavel, X. Ma, A. Valera, H.-X. Tan, and C. K.-Y. Tan, "Performance evaluation of MQTT and CoAP via a common middleware," in *Proc. IEEE 9th Int. Conf. Intell. Sensors, Sensor Netw. Inf. Process. (ISSNIP)*, Singapore, 2014, pp. 1–6.

[14] N. Naik, "Choice of effective messaging protocols for IoT systems: MQTT, CoAP, AMQP and HTTP," in *Proc. IEEE Int. Syst. Eng. Symp. (ISSE)*, Vienna, Austria, 2017, pp. 1–7.
