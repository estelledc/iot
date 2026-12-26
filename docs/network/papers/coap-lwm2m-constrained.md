---
schema_version: '1.0'
id: coap-lwm2m-constrained
title: CoAP 与 LwM2M：受限设备的轻量协议栈
layer: 3
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - iot-app-protocols
  - ipv6-6lowpan-rpl
tags:
  - CoAP
  - LwM2M
  - 受限设备
  - DTLS
  - OSCORE
  - IPSO
  - Observe
  - NB-IoT
---
# CoAP 与 LwM2M：受限设备的轻量协议栈

## 1. 真实约束：几十 KB 内存与纽扣电池为何跑不起 HTTP/TCP？

IETF **RFC 7228** 将受限物联网终端按可用数据内存（RAM）与代码闪存（Flash）划分为三个刚性等级：

| RFC 7228 设备等级 | 典型 RAM 容量 | 典型 Flash 容量 | 协议栈承载边界 |
|-------------------|---------------|-----------------|----------------|
| **Class 0** | $\ll 10\text{ KiB}$ | $\ll 100\text{ KiB}$ | 无法独立运行安全 IP 协议栈，仅能发裸链路帧经网关代理接入 |
| **Class 1** | $\sim 10\text{ KiB}$ | $\sim 100\text{ KiB}$ | 跑不起完整 TCP 滑动窗口 + TLS + 文本 HTTP 解析器；**正是 6LoWPAN + UDP + CoAP + OSCORE 的设计靶点** |
| **Class 2** | $\sim 50\text{ KiB}$ | $\sim 250\text{ KiB}$ | 可勉强运行裁剪版 TCP/TLS，但在 NB-IoT PSM 休眠唤醒下每次 TCP 3 次握手 + TLS 握手的射频耗电依然不可接受 |

举例来说，一块靠 $2400\text{ mAh}$ 锂亚电池工作 10 年的 NB-IoT 智能水表，每天唤醒 1 次上报读数：若走 HTTP over TCP/TLS，每次从 PSM 深睡醒来都要经历 **TCP 3 次握手 + TLS 握手 + HTTP 数百字节 ASCII 头部传输 + TCP 四次挥手**，射频高功率发射窗口拉长数倍，电池寿命直接从 10 年缩水到 2~3 年。

为此，IETF CoRE 工作组制定了 **CoAP（Constrained Application Protocol，RFC 7252）**，用 **4 字节紧凑二进制报头 + UDP 无连接承载 + 按需应用层重传**复刻了 REST（`GET/POST/PUT/DELETE`）架构；而 OMA SpecWorks 在 CoAP 之上构建了 **LwM2M（Lightweight M2M）**，补齐了引导配网、注册保活、标准化对象模型（`/Object/Instance/Resource`）与固件升级（FOTA）的完整设备管理闭环。

---

## 2. CoAP 二进制报文结构与 Delta 选项编码手算

### 2.1 4 字节固定报头与 TLV 增量选项布局

CoAP 将通信拆分为底层的**消息层（处理 UDP 去重与可靠重传：`CON/NON/ACK/RST`）**与上层的**请求/响应层（携带 Method/Response Code、Token 与 URI/格式选项）**，全部压进同一帧二进制结构中：

```text
 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|Ver| T |  TKL  |      Code     |          Message ID           |  <-- 固定 4 字节报头
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   Token (if any, TKL = 0 .. 8 bytes) ...                      |  <-- 关联异步请求与响应
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   Options (按 Option Number 升序排列，采用 Delta 差值编码) ... |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|1 1 1 1 1 1 1 1|    Payload (if any) ...                       |  <-- 0xFF 载荷分隔符
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
```

各核心字段的位级物理含义：
- **`Ver`（2 bits）**：协议版本号，固定为 `01`（CoAP v1）。
- **`T`（Message Type，2 bits）**：`0 = CON`（Confirmable，需对端回 `ACK` 确认）、`1 = NON`（Non-confirmable，无需确认）、`2 = ACK`（确认帧，可捎带 Piggybacked 响应）、`3 = RST`（复位拒绝）。
- **`TKL`（Token Length，4 bits）**：紧随报头后的 `Token` 字节长度（合法值 `0..8`）。注意区分两个 ID：**16-bit `Message ID` 仅用于单跳 UDP 传输去重与匹配 `CON↔ACK`**；而 **`Token` 用于跨异步延迟或 Observe 持续推送时把响应关联回原始请求**。
- **`Code`（8 bits，拆为高 3 位 `class` + 低 5 位 `detail`，记作 `c.dd`）**：
    - `0.00` 空消息；`0.01 GET`、`0.02 POST`、`0.03 PUT`、`0.04 DELETE`；
    - `2.05 Content`（对应 HTTP 200 OK）、`2.01 Created`、`2.04 Changed`、`4.04 Not Found`、`5.03 Service Unavailable`。
- **Option Delta 增量压缩**：为避免为每个选项重复编码完整编号，CoAP 要求所有 Option 按编号升序排列，每个选项首字节高 4 位只存**当前选项编号减去前一个选项编号的差值 `Delta`**，低 4 位存选项值长度 `Len`（若 `Delta` 或 `Len` $\ge 13$，才追加 1~2 字节扩展字段）。

### 2.2 手算一帧 LwM2M 温度读取请求的完整字节流

假设 LwM2M 服务器发出一帧需确认的请求 `CON GET /3303/0/5700`（读取 IPSO 温度传感器实例 0 的当前测量值），`Message ID = 0x7A10`，使用 2 字节 `Token = 0xB4 0x09`，要求返回 SenML CBOR 格式（`Accept` Option 编号 `17`，媒体类型值 `112 = 0x70`）：

1. **4 字节固定报头**：
    - Byte 0：`Ver=01`, `T=00 (CON)`, `TKL=0010 (2B)` $\rightarrow \texttt{0100\_0010b} = \mathbf{\texttt{0x42}}$
    - Byte 1：`Code = 0.01 (GET)` $\rightarrow (0 \ll 5) \mid 1 = \mathbf{\texttt{0x01}}$
    - Byte 2..3：`Message ID` $\rightarrow \mathbf{\texttt{0x7A 0x10}}$
2. **2 字节 Token**：$\mathbf{\texttt{0xB4 0x09}}$
3. **增量编码 Options**（`Uri-Path` 选项编号均为 `11`，`Accept` 选项编号为 `17`）：
    - Option 1（`Uri-Path = "3303"`，4 B）：前序编号为 $0 \Rightarrow \text{Delta} = 11 - 0 = 11 (\texttt{0xB})$，$\text{Len} = 4 \rightarrow$ 头字节 $\texttt{0xB4}$ + `"3303"`（$\texttt{0x33 0x33 0x30 0x33}$），共 **5 B**；
    - Option 2（`Uri-Path = "0"`，1 B）：$\text{Delta} = 11 - 11 = 0$，$\text{Len} = 1 \rightarrow$ 头字节 $\texttt{0x01}$ + `"0"`（$\texttt{0x30}$），共 **2 B**；
    - Option 3（`Uri-Path = "5700"`，4 B）：$\text{Delta} = 11 - 11 = 0$，$\text{Len} = 4 \rightarrow$ 头字节 $\texttt{0x04}$ + `"5700"`（$\texttt{0x35 0x37 0x30 0x30}$），共 **5 B**；
    - Option 4（`Accept = 112`）：$\text{Delta} = 17 - 11 = 6$，$\text{Len} = 1 \rightarrow$ 头字节 $\texttt{0x61}$ + $\texttt{0x70}$，共 **2 B**。

**总报文长度** $= 4 + 2 + (5 + 2 + 5 + 2) = \mathbf{20\text{ B}}$（无载荷，故无 `0xFF`）！同样语义的 HTTP/1.1 请求至少在 $160\text{ B}$ 以上，CoAP 二进制紧凑度高出 **8 倍**。

---

## 3. 可靠重传状态机与 Observe / Block 关键扩展

### 3.1 CON 指数退避重传与 EXCHANGE_LIFETIME 推导（RFC 7252 §4.8）

UDP 本身不重传丢包，CoAP 对 `CON` 消息定义了带随机抖动的二进制指数退避算法（默认协议常量：`ACK_TIMEOUT = 2.0 s`，`ACK_RANDOM_FACTOR = 1.5`，`MAX_RETRANSMIT = 4`）：

1. 首次发送 `CON` 时，为防止断电恢复后全网传感器在同一毫秒同步碰撞，初始超时时间 $t_0$ 在区间 $[\text{ACK\_TIMEOUT},\; \text{ACK\_TIMEOUT} \times \text{ACK\_RANDOM\_FACTOR}] = [2.0,\; 3.0]\text{ s}$ 内均匀随机抽取；
2. 每超时一次未收到同 `Message ID` 的 `ACK/RST`，重传计数器 $r \leftarrow r + 1$，等待阈值严格翻倍 $t_r = 2^r \cdot t_0$（最多重传 4 次，共发出 $1 + 4 = 5$ 帧）：
    - 取上界 $t_0 = 3.0\text{ s}$ 时，4 次重传前的累计等待序列为：$3 + 6 + 12 + 24 = 45\text{ s}$，发完第 4 次重传后再等待一个最大超时周期至 $93\text{ s}$（`MAX_TRANSMIT_WAIT`）；
    - 再加上网络最大单程传输延迟 $2 \times \text{MAX\_LATENCY} (2 \times 100\text{ s}) + \text{PROCESSING\_DELAY} (2\text{ s})$，推导出服务端必须缓存 `Message ID` 用于幂等去重的精确周期 **`EXCHANGE_LIFETIME = 247.0 s`**。

### 3.2 Observe（RFC 7641）与分块传输 Block（RFC 7959）

- **Observe 异步状态订阅（RFC 7641）**：客户端在 `GET` 中附带 `Observe: 0` 选项注册观察。每当温度越过死区，设备主动以相同的 **Token**（但使用全新的 `Message ID`）推送通知，并在 `Observe` 选项中填入单调递增的 **24-bit 序列号 $V$**。由于 UDP 可能乱序，客户端用模 $2^{24}$ 串口比较法丢弃迟到的旧状态包，只保留最新物理状态。
- **Block-Wise 分块传输（RFC 7959）**：6LoWPAN 或 NB-IoT 链路无法一次吞下几百 KB 的固件包（FOTA）。CoAP 用 `Block2`（下行分块下载）和 `Block1`（上行分块上传）选项把大对象切为固定块，选项低 3 位 `SZX`（取值 $0 \dots 6$）编码块大小：

    $$\text{BlockSize} = 2^{\text{SZX} + 4}\text{ Bytes} \quad (\text{SZX}=0 \Rightarrow 16\text{ B};\ \text{SZX}=2 \Rightarrow 64\text{ B};\ \text{SZX}=6 \Rightarrow 1024\text{ B})$$

    配合 1-bit `M`（More）标志与块序号 `NUM`，在 IEEE 802.15.4 网段选 `SZX = 2 (64 B)` 即可彻底避开脆弱的 6LoWPAN L3 分片，丢哪一块只重传那 $64\text{ B}$。

---

## 4. LwM2M 设备管理架构与 DTLS vs OSCORE 安全权衡

### 4.1 LwM2M 四大接口与三层对象树

LwM2M 1.2 将物联网设备的完整生命周期标准化为四组接口与严格定址的资源树 `/{ObjectID}/{InstanceID}/{ResourceID}`：

```text
+-----------------------+         1. Bootstrap (/bs)          +--------------------------+
| LwM2M Bootstrap Server|<------------------------------------|                          |
| (下发正式Server凭证)  |                                     |     LwM2M Client         |
+-----------------------+                                     |  (NB-IoT / Thread 终端)  |
                                                              |  ├─ /0  Security Object  |
+-----------------------+  2. Registration (POST /rd?lt=86400)|  ├─ /1  Server Object    |
|                       |<------------------------------------|  ├─ /3  Device (Reboot)  |
|     LwM2M Server      |  3. Device Mgmt & FOTA (R/W/Exec /5)|  ├─ /5  Firmware Update  |
| (Eclipse Leshan 等)   |------------------------------------>|  └─ /3303/0/5700 Temp    |
|                       |  4. Info Reporting (Observe/SenML)  |                          |
+-----------------------+<------------------------------------+--------------------------+
```

- **Queue Mode（队列休眠适配）**：针对 NB-IoT PSM 常年关射频的终端，客户端注册时声明绑定模式（或启用 Queue Mode）——平时深睡不接下行包；仅当终端周期性唤醒发出 `Registration Update` 或上报通知后的短暂接收窗口（RX Window）内，LwM2M Server 才集中把积压的配置变更与 FOTA URI（写入 `/5/0/1` Package URI）一口气下发完毕。

### 4.2 安全机制：DTLS Connection ID vs OSCORE（RFC 8613）

| 安全协议 | 保护层级 | 穿过边缘 CoAP 代理时的安全性 | NAT 端口漂移恢复开销 |
|----------|----------|------------------------------|----------------------|
| **DTLS 1.2（无 CID）** | 传输层（加密整帧 UDP 载荷） | 必须在边缘代理处解密成明文才能读取/缓存 URI | 休眠醒来 NAT 外网端口一变，必须重跑数飞（Flights）高耗电握手 |
| **DTLS 1.2/1.3 + CID（RFC 9146/9147）** | 传输层 + 明文 Connection ID | 代理处仍需终止隧道 | NAT 映射超时变端口后，凭 CID **零重新握手**继续通信（NB-IoT 必选优化） |
| **OSCORE（RFC 8613）** | **应用对象层（COSE 加密）** | **端到端加密穿透不可信代理**：仅把外层路由所需的少量 CoAP 头留明文，敏感 `Uri-Path`、Method 与 Payload 封装进加密的 `OSCORE` 选项内 | 安全上下文绑定应用层 Sender/Recipient ID，**天然免疫底层 IP/端口变化甚至跨 UDP↔TCP 协议代理** |

---

## 5. 失效边界与工程选型红线

1. **UDP NAT 映射老化导致主动下行控制失联**：家庭路由器与蜂窝运营商 CGNAT 对 UDP 五元组的映射保持时间往往只有 **30 ~ 120 秒**。如果设备不开启高频心跳（费电），服务端在非上报时刻主动下发 `PUT` 开锁指令会被 NAT 直接静默丢弃。因此**需要随时秒级远程唤醒下行的常供电设备（如智能门锁网关、充电桩）应选 MQTT 长连接或 CoAP over TCP/TLS（RFC 8323）**，而非纯 UDP CoAP。
2. **Observe 不是高吞吐多对多消息总线**：CoAP Observe 是传感器直面观察者的**点对点状态同步**（且以最终一致性覆盖旧值为原则，中间快速闪变值允许被新状态合并跳过）。若让 500 个后端微服务直接向同一台 10 KB RAM 传感器注册 Observe，传感器观察者列表会当场溢出，必须通过单个边缘 LwM2M Server/代理收敛后再转入后端 Kafka/MQTT 扇出。
3. **跨网分块 FOTA 在高丢包下的串行吞吐限制**：基础 RFC 7959 Block2 是“停等协议（Stop-and-Wait）”，即收完确认第 $k$ 块才请求第 $k+1$ 块。若 NB-IoT 单次 RTT 为 $1.5\text{ s}$、块大小 $512\text{ B}$，传一份 $256\text{ KiB}$ 固件共 512 块，仅停等往返就要耗时 $512 \times 1.5\text{ s} = 768\text{ s}$（近 13 分钟），工程上需评估 RFC 9177（Q-Block 快速并发块传输）或差分固件补丁（Delta FOTA）。

---

## 参考文献

[1] Z. Shelby, K. Hartke, and C. Bormann, "The Constrained Application Protocol (CoAP)," IETF RFC 7252, Jun. 2014.  
[2] C. Bormann, M. Ersue, and A. Keranen, "Terminology for Constrained-Node Networks," IETF RFC 7228, May 2014.  
[3] K. Hartke, "Observing Resources in the Constrained Application Protocol (CoAP)," IETF RFC 7641, Sep. 2015.  
[4] C. Bormann and Z. Shelby, "Block-Wise Transfers in the Constrained Application Protocol (CoAP)," IETF RFC 7959, Aug. 2016.  
[5] G. Selander, J. Mattsson, F. Palombini, and L. Seitz, "Object Security for Constrained RESTful Environments (OSCORE)," IETF RFC 8613, Jul. 2019.  
[6] E. Rescorla et al., "Connection Identifier for DTLS 1.2," IETF RFC 9146, Mar. 2022; "The Datagram Transport Layer Security (DTLS) Protocol Version 1.3," IETF RFC 9147, Apr. 2022.  
[7] OMA SpecWorks, "Lightweight Machine to Machine Technical Specification: Core & Transport Bindings," Version 1.2.1, Dec. 2022.
