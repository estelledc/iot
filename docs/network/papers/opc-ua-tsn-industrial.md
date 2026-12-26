---
schema_version: '1.0'
id: opc-ua-tsn-industrial
title: OPC UA over TSN：工业互联网融合
layer: 3
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - tsn-detnet-industrial
  - time-sync-ptp
tags:
- OPC UA
- TSN
- PubSub
- gPTP
- IEC 60802
- IT/OT
- 确定性网络
---
# OPC UA over TSN：工业互联网融合

## 1. 工程痛点：语义完整与微秒级确定性长期两难

在传统工业自动化两层分立架构中，车间工程师被迫在“懂业务语义但慢”和“快但只有裸字节”之间二选一：

- **传统 OPC UA Client/Server（基于 TCP/IP）有语义、无硬实时**：它能把一台五轴数控机床清晰建模为带类型、工程单位（如 `rpm`、`mm/s`）、读写权限与方法调用的对象树（配合 EUROMAP 77、PackML、OPC UA Robotics 等行业伴随规范，MES 与数字孪生无需手写寄存器点表即可自发现）；但每次周期读取都要经历会话层节点查表、变长编解码、TCP 滑动窗口与内核协议栈多次拷贝，且在 1 对 $N$ 轴同步广播时退化为 $N$ 条单播 TCP 连接轮询，端到端周期抖动在数毫秒至数十毫秒，根本跑不动 $500\,\mu\text{s} \sim 2\,\text{ms}$ 的运动控制与高速 I/O 闭环。
- **传统现场总线（EtherCAT、PROFINET IRT）有硬实时、无跨层语义**：周期可压到 $100\,\mu\text{s}$ 级，但过程数据映象（PDO）只是一段事先写死的裸字节偏移（如 `Offset 12..15 = Int32`）。一旦上云或跨厂商对接控制器，边缘网关必须人工维护成千上万条脆弱的寄存器映射表，且总线独占物理网口，无法与机器视觉、HMI 同网混跑。

**OPC UA PubSub（OPC 10000-14）over IEEE 802.1 TSN** 的技术本质是**控制面与实时数据面分离**：启动与配置阶段用标准 OPC UA 信息模型协商字段语义与布局版本；运行期周期控制流改用无连接二进制 **UADP（UA Datagram Protocol）** 直接打进二层 VLAN 以太网帧（EtherType `0xB62C`），交由 TSN 802.1Qbv 时间感知门控按微秒级时间槽转发。

---

## 2. OPC UA PubSub UADP 报文头字节与比特布局

依据 **OPC 10000-14（Part 14: PubSub）** 规范，硬实时场景弃用高开销的 JSON 编码与 TCP 栈，采用 UADP 二进制编码，并可选择 `OPC UA Ethernet` 直接二层映射（省去 20 B IPv4 / 40 B IPv6 与 8 B UDP 头）或 `UADP/UDP` 多播映射。

以下给出直接二层封装下，携带固定布局实时过程数据的 **Ethernet + 802.1Q + UADP NetworkMessage** 完整字节与标志位结构：

```text
+===================================================================================+
| 1. IEEE 802.3 + 802.1Q 二层以太网帧头 (18 Bytes, 不含 8B 前导码/SFD 与 4B FCS)     |
+-----------------------------------------------------------------------------------+
| Dst MAC (6B, 多播流地址如 01-00-5E-xx-xx-xx) | Src MAC (6B)                        |
| 802.1Q VLAN Tag (4B): TPID=0x8100 (2B) | PCP(3b) + DEI(1b) + VID(12b) (2B)        |
| EtherType (2B): 0xB62C (OPC UA PubSub UADP L2 直通标识)                            |
+===================================================================================+
| 2. UADP NetworkMessage Header (精简硬实时配置通常 13 ~ 22 Bytes)                   |
+-----------------------------------------------------------------------------------+
| Byte 0: Version/Flags                                                             |
|   Bits [3:0] UADPVersion = 0001b (Version 1)                                      |
|   Bit  [4]   PublisherId enabled     (1 = 携带发布者 ID)                           |
|   Bit  [5]   GroupHeader enabled     (1 = 携带 WriterGroup 头与布局版本校验)       |
|   Bit  [6]   PayloadHeader enabled   (固定布局 RawData 周期帧可置 0 省去计数头)     |
|   Bit  [7]   ExtendedFlags1 enabled  (1 = 紧跟 Byte 1 扩展标志)                    |
+-----------------------------------------------------------------------------------+
| Byte 1: ExtendedFlags1 (当 Byte 0 Bit 7 = 1 时存在)                                |
|   Bits [2:0] PublisherId Type (000=Byte, 001=UInt16, 010=UInt32, 011=UInt64, 100=Str)|
|   Bit  [3]   DataSetClassId enabled  | Bit [4] SecurityHeader enabled             |
|   Bit  [5]   Timestamp enabled (8B)  | Bit [6] PicoSeconds | Bit [7] ExtFlags2    |
+-----------------------------------------------------------------------------------+
| PublisherId (1/2/4/8 B, 如 UInt16 = 2B: 标识发送端 PLC 节点)                       |
+-----------------------------------------------------------------------------------+
| GroupHeader (当 Byte 0 Bit 5 = 1 时存在):                                          |
|   - GroupFlags (1B): Bit0=WriterGroupId, Bit1=GroupVersion,                       |
|                      Bit2=NetworkMessageNumber, Bit3=SequenceNumber               |
|   - WriterGroupId (UInt16, 2B): 映射至特定发布周期与 TSN 流                        |
|   - GroupVersion  (UInt32, 4B): DataSet 字段内存布局配置时间戳哈希                 |
|   - NetworkMessageNumber (UInt16, 2B, 可选) | SequenceNumber (UInt16, 2B, 防丢/重放)|
+-----------------------------------------------------------------------------------+
| SecurityHeader (可选, 5B: SecurityFlags 1B + SecurityTokenId 4B + Nonce)          |
+===================================================================================+
| 3. DataSetMessage Payload (Fixed Layout / RawData 固定偏移连续过程变量)            |
+-----------------------------------------------------------------------------------+
| DataSetFlags1 (1B, Valid + RawData 编码标志)                                       |
| Field_0 (例如 Axis1_TargetPos: Float64, 8B)                                       |
| Field_1 (例如 Axis2_TargetPos: Float64, 8B)  ... 零字段名字符串、零 TLV 解析!      |
+===================================================================================+
| 4. Security Footer (可选, 如 AES-GMAC / HMAC 签名 16B) + Ethernet FCS (4B)         |
+===================================================================================+
```

### 为什么 `GroupVersion` + 固定偏移布局（Fixed Layout）是微秒级处理的关键？

若像 JSON 或通用序列化那样在每帧里带字段名字符串或变长类型标签，接收端 MCU/PLC 每收一帧都要跑动态解析循环甚至堆内存分配，CPU 抖动高达数十至数百微秒。

UADP 硬实时配置（`UADP Cyclic Fixed`）通过控制面信息模型预先约定每个变量在载荷中的**精确字节偏移量**，并生成 32-bit `GroupVersion` 摘要写入每帧 `GroupHeader`。接收端网卡通过 DMA 收帧后，硬件或轮询线程只需做一次 32 位整数比较（`pkt->group_version == expected_version`）：
- 若相等，直接按编译期/启动期算好的静态偏移指针（如 `*(double*)(payload + 1)`）零拷贝读取过程变量，解析耗时在亚微秒级；
- 若不等（说明发布端升级了信息模型增删了字段），立即安全丢弃并触发控制面重新拉取元数据，杜绝错位解析引发机械误动作。

---

## 3. UADP 流映射至 TSN VLAN PCP 与 GCL 时隙的周期同步算例

### 3.1 帧长开销与空口传输耗时核算

**场景设定**：一台主控运动 PLC（`PublisherId = 0x0010`）以发布周期 $T_{\text{pub}} = 1\,\text{ms}$（$1000\,\mu\text{s}$）向同车间的 4 台伺服驱动器多播控制组 `WriterGroupId = 0x0101`。每周期载荷包含：4 轴目标位置（`4 × Float64 = 32 B`）、4 轴扭矩前馈（`4 × Float32 = 16 B`）及 32 位控制状态字（`UInt32 = 4 B`），净应用过程数据共 **$52\,\text{B}$**。流映射至 `VLAN ID = 100`、最高实时优先级 `PCP = 7`（对应交换机出端口队列 TC7），物理链路速率 $R = 1\,\text{Gbps}$。

逐层核算物理层线长（开启源时间戳 `8 B` 供收端监测单向延迟，暂不计加密尾部；并同时给出开启 AES-128-GCM 安全头的对照值）：

1. **以太网二层开销**：前导码+SFD（8 B）+ 目的/源 MAC（12 B）+ 802.1Q VLAN Tag（4 B）+ EtherType `0xB62C`（2 B）+ FCS（4 B）+ 帧间间隙 IFG（12 B）= **$42\,\text{B}$**；
2. **UADP 头部开销**：`Version/Flags`（1 B，`0xB1`）+ `ExtendedFlags1`（1 B，`0x21`，`UInt16` PublisherId + 8 B DateTime 时间戳）+ `PublisherId`（2 B）+ `Timestamp`（8 B）+ `GroupFlags`（1 B，`0x0B`）+ `WriterGroupId`（2 B）+ `GroupVersion`（4 B）+ `SequenceNumber`（2 B）+ `DataSetFlags1`（1 B）= **$22\,\text{B}$**；
3. **总物理线长与串行传输时间**：
    - 未加密签名帧：$L_{\text{raw}} = 42 + 22 + 52 = 116\,\text{B} = 928\,\text{bit}$，千兆线速传输时间：

        $$d_{\text{tx}} = \frac{928\,\text{bit}}{10^9\,\text{bit/s}} = 0.928\,\mu\text{s}$$

    - 若开启 UADP 对称签名与加密（增加 `SecurityHeader` 5 B + 4 B MessageNonce + 16 B Signature = $25\,\text{B}$）：总物理线长 $L_{\text{sec}} = 141\,\text{B} = 1128\,\text{bit}$，传输时间 $d_{\text{tx, sec}} = 1.128\,\mu\text{s}$。

对比若用 `MQTT + JSON over TCP/IPv4` 传同样 9 个字段：仅 JSON 文本就超过 $240\,\text{B}$，叠加以太网/IP/TCP/MQTT 头与 TCP ACK 反向确认帧，总空口字节数超过 $380\,\text{B}$（放大 3 倍以上），且在单包丢失时触发毫秒级 TCP 重传队头阻塞。

### 3.2 应用控制周期、网卡硬件 `SO_TXTIME` 与两跳交换机 GCL 相位对齐

仅有交换机 802.1Qbv 门控并不足以消除抖动——**如果发送端 PLC 软件线程本身因为 OS 调度抖动了 $\pm 80\,\mu\text{s}$，发出的帧就会在交换机门控窗口之外乱飘**。因此工业落地必须将 PLC 应用计算窗、网卡硬件定时发射（IEEE 802.1Qav/ETF，Linux `tc-etf` + `SO_TXTIME`）与沿途交换机 GCL 在同一条 802.1AS gPTP 时间轴上锁相：

```text
全局 gPTP 周期时间轴: T_pub = T_cycle = 1000 us (每 1 ms 对齐整毫秒边界)

0 us               150 us     180.0 us   183.5 us   187.0 us  191.0 us                1000 us
|--- PLC 控制解算 ---|-- 抖动裕量 --|          |          |         |                        |
| (采样反馈+PID/插补) | (ETF 队列等) |          |          |         |                        |
                                  v          v          v         v
                          [NIC 硬件准时发帧] |          |         |
                                   \ 0.928us |          |         |
                                    +------->| Switch 1 TC7 开门 [183.0, 187.0) us           |
                                              \ (转发 2.2us + 线缆 0.1us)                    |
                                               +------->| Switch 2 TC7 开门 [186.5, 190.5) us|
                                                         \                                   |
                                                          +-----> [4 台伺服驱动器在 187.6 us 收齐并锁存执行]
                                                                  |<--- 其余 >980 us 供 OPC UA C/S 与视觉流 --->|
```

**端到端时间账本核对**（设两段网线各 $20\,\text{m}$ 传播耗时 $0.100\,\mu\text{s}$，交换机内部转发耗时 $2.200\,\mu\text{s}$，全网 gPTP 同步最大误差 $\pm 150\,\text{ns}$）：
1. **PLC 控制与发射锁定**：控制线程（运行在 `PREEMPT_RT` 隔离核）在 $t \in [0, 150]\,\mu\text{s}$ 内算完 $52\,\text{B}$ 载荷，打上目标硬件发射时间戳 $t_{\text{launch}} = k \cdot 1000\,\mu\text{s} + 180.000\,\mu\text{s}$ 送入支持硬件 LaunchTime 的网卡（如 Intel i210/i225）。无论软件在 $110\,\mu\text{s}$ 还是 $148\,\mu\text{s}$ 算完，网卡都在精确的 $180.000\,\mu\text{s}$ 将首比特推上双绞线，把软件计算抖动彻底清零；
2. **Switch 1 门控匹配**：首帧尾比特在 $180.000 + 0.928 + 0.100 = 181.028\,\mu\text{s}$ 进完 Switch 1，经 $2.200\,\mu\text{s}$ 芯片流水线，在 $183.228\,\mu\text{s}$（考虑 $\pm 0.150\,\mu\text{s}$ 时钟差，到达区间 $[183.078, 183.378]\,\mu\text{s}$）到达 Switch 1 出端口队列。因此 Switch 1 将 TC7 门控开启区间设为 $[183.000, 187.000)\,\mu\text{s}$（宽 $4\,\mu\text{s}$，足以容纳本帧并留有安全裕量），帧零排队直接穿出；
3. **Switch 2 与伺服接收**：帧在 $183.228 + 0.928 + 0.100 + 2.200 = 186.456\,\mu\text{s}$ 到达 Switch 2 出端口，Switch 2 将 TC7 开门区间设为 $[186.200, 190.200)\,\mu\text{s}$，最终 4 台多播订阅伺服驱动器在 **$187.484\,\mu\text{s} \pm 0.300\,\mu\text{s}$** 同时收到控制指令，从采样基准起算总控制闭环延迟不足 $190\,\mu\text{s}$，收端抖动 $< 1\,\mu\text{s}$。

---

## 4. IEC/IEEE 60802 集中编排流水线（CUC + CNC）

手工为几十台 PLC 和交换机计算上述微秒级相位极易配错。**IEC/IEEE 60802（工业自动化 TSN 配置文件）** 与 **IEEE 802.1Qcc** 规定了全集中式自动编排闭环：

```text
           (1) 读取 OPC UA PubSub 连接模型                (2) 提交 Talker/Listener 流 SLA 需求
               (周期 1ms, 帧长 116B, 最大延迟 200us)          (REST / OPC UA 接口)
[ 工业控制器/伺服信息模型 ] ------------------------> [ CUC 集中用户配置器 ] ---------------------+
          ^                                                   |                                   |
          | (5) 下发 WriterGroup VlanId=100,                  | (4) 返回分配的 VLAN/PCP/          v
          |     PCP=7 及网卡 LaunchTime 偏移 180us            |     流多播 MAC 与发射相位   [ CNC 集中网络配置器 ]
          +---------------------------------------------------+                                   |
                                                                                                  | (3) LLDP 拓扑发现 +
                                                                                                  |     求解全网 GCL +
                                                                                                  |     NETCONF/YANG 下发
                                                                                                  v
                                                                                    [ 全路径 TSN 交换机阵列 ]
```

---

## 5. 失效边界与工程代价

1. **端侧缺少硬件 LaunchTime 或实时内核导致的“整周期滑移”**：如果发送端跑在标准非实时 Linux 上且网卡不支持硬件 `SO_TXTIME`，一次垃圾回收或内核关中断延迟 $50\,\mu\text{s}$，就会让 UADP 帧在 $187\,\mu\text{s}$ 之后才到达 Switch 1，正好撞上已关闭的 TC7 门控，被迫在队列里干等 $996\,\mu\text{s}$ 直到下一轮开门。**只买 TSN 交换机而不改造端侧实时操作系统与网卡硬件队列，端到端抖动依然是毫秒级**。
2. **安全密钥轮换（SKS）与加解密微秒预算冲突**：OPC UA PubSub 通过安全密钥服务器（Security Key Server, SKS）定期轮换对称组密钥（`SecurityTokenId`）。在无 AES 硬件加速的低端 MCU 从站上，每毫秒做一次 AES-GCM 认证解密可能消耗数十微秒 CPU 时间；且主从跨周期切换新旧 `TokenId` 若未预加载下一代密钥（Future Key），会在轮换边界引发瞬时验签失败丢帧。
3. **固定布局刚性与异构网关边界失真**：`Fixed Layout` 放弃了运行时自描述灵活性，任何变量类型或顺序微调都必须重新编译/下发新的 `GroupVersion`；此外，当 OPC UA over TSN 骨干通过协议转换网关挂接存量 Modbus RTU 或非同步 CANopen 子网时，确定性时延保证在网关缓冲区处即告终止，不能将 TSN 主干的微秒级指标外推为跨遗留子网的端到端指标。

---

## 参考文献

1. OPC Foundation, *OPC Unified Architecture Part 14: PubSub*, OPC 10000-14, Release 1.05, 2022.
2. IEC/IEEE 60802, *Time-Sensitive Networking Profile for Industrial Automation* (Joint IEC SC65C / IEEE 802.1 Project).
3. IEEE Std 802.1Q-2022, *Bridges and Bridged Networks* (Clause 8.6.8.4 Scheduled Traffic; Clause 46 Stream Reservation Protocol / CUC-CNC Configuration).
4. IEEE Std 802.1AS-2020, *Timing and Synchronization for Time-Sensitive Applications*.
5. D. Bruckner et al., "An Introduction to OPC UA TSN for Industrial Communication Systems," *Proceedings of the IEEE*, vol. 107, no. 6, pp. 1121–1131, Jun. 2019.
6. J. Pfrommer, A. Ebner, S. Ravikumar, and B. Karunakaran, "Open Source OPC UA PubSub Over TSN for Realtime Industrial Communication," in *Proc. IEEE 23rd International Conference on Emerging Technologies and Factory Automation (ETFA)*, 2018, pp. 1087–1090 (open62541 implementation).
