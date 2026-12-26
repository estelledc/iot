---
schema_version: '1.0'
id: flooding-vs-routing-mesh-iot
title: Mesh 网络泛洪与路由转发策略对比
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 20
prerequisites:
  - mesh-networking-topology
  - ble-mesh-networking-architecture
  - zigbee-mesh-routing-aodv
tags:
  - Mesh
  - 泛洪
  - RPL
  - AODV
  - BLE Mesh
  - Thread
  - 路由
---
# Mesh 网络泛洪与路由转发策略对比


## 1. 工程痛点：为什么一套转发机制撑不起所有 Mesh 场景

在办公楼部署 200 盏智能筒灯和 200 个温湿度传感器时，两种业务对无线多跳网络的要求完全相反：

- **按下墙面场景开关（1 对 200 广播）**：要求 200 盏灯在 $100\text{ ms}$ 内几乎同时亮起，否则人眼会看到明显的波浪形延迟；若按单播路由表逐一发送 200 次并等待逐跳确认，空口需要数秒才能排空。
- **传感器周期抄表（200 对 1 单播汇聚）**：每个节点每分钟发 1 包数据到边界网关。如果每包数据都被全网中继广播转发，空口会被几十倍的冗余副本占满，碰撞率飙升，电池寿命直接缩水。

因此低功耗无线 Mesh 演化出三条截然不同的转发路线：**受控泛洪（Managed Flooding，代表为 BLE Mesh）**、**基于表的路由转发（Table-Driven / On-Demand Routing，代表为 Thread 与 Zigbee）**，以及利用射频物理层相干叠加的**同步泛洪（Synchronous Flooding，代表为 Glossy）**[1][2][3][4]。

## 2. 三类转发机制的协议帧与状态机拆解

```text
(a) 受控泛洪 (BLE Mesh)             (b) 查表路由 (Thread / Zigbee)        (c) 同步泛洪 (Glossy)
         ┌──► R1 ──┐                         R1 (不转发)                      ┌──► N1 ──┐
 [SRC] ──┼──► R2 ──┼──► [DST]        [SRC] ──────► R2 ──────► [DST]   [Init] ─┼──► N2 ──┼─► Δt ≤ 0.5 μs
         └──► R3 ──┘                  查 NextHop=R2，单路径逐跳 ACK           └──► N3 ──┘   同频同相空口叠加
 靠 [SRC,SEQ] 缓存去重 + 随机退避     靠 16-bit 路由表 + 链路 ETX 度量        零路由表、零 CSMA，硬件定时器对齐
```

### 2.1 受控泛洪：BLE Mesh 网络层 PDU 与去重逻辑

BLE Mesh 承载在 BLE 37/38/39 三个广播信道（1 Mbps GFSK）的非连接广播帧（`ADV_NONCONN_IND`）上，最大网络层 PDU 仅 **29 字节**[1]：

```text
Byte:  0          1         2..4     5..6   7..8   9..(N-4)        (N-3)..N
     +----------+---------+--------+------+------+---------------+-----------+
     | IVI|NID  | CTL|TTL |  SEQ   | SRC  | DST  | TransportPDU  |  NetMIC   |
     | (1+7 b)  | (1+7 b) | (24 b) |(16 b)|(16 b)|  (1..16 B)    | (32/64 b) |
     +----------+---------+--------+------+------+---------------+-----------+
```

每个开启 `Relay` 特性的常电节点按以下确定性流水线处理收到的广播包：

1. **NID 过滤与网络层解密**：用 7-bit `NID` 匹配子网密钥，验证 32/64-bit AES-CCM `NetMIC`；校验失败直接丢弃。
2. **消息缓存去重（Message Cache）**：提取 `(SRC, SEQ)`（16-bit 源地址 + 24-bit 递增序列号 = 5 字节键）查询本地 LRU 缓存（常见容量 32～128 条）。若命中，说明该包已处理过，立即丢弃，切断环路。
3. **TTL 递减与随机退避重发**：若 `TTL >= 2`，将 `TTL` 减 1 重新计算 `NetMIC`，在随机延迟窗口 $T_{\text{rand}} \in [0, T_{\text{window}}]$（典型配置 $10\text{--}20\text{ ms}$）后，在 37/38/39 三个广播信道连发 `Relay Retransmit Count` 次（通常 1～3 次）[1][5]。

### 2.2 路由表转发：Zigbee AODV 与 Thread 距离矢量 + RPL 脉络

- **Zigbee PRO（按需反应式 AODV 变体）**[6][7]：源节点无路由时广播 `Route Request (RREQ)`，沿途节点累加基于 LQI 的路径开销（Path Cost）并记录反向路径；目的节点回传单播 `Route Reply (RREP)` 建立正向路由表项（每项含 `DstAddr 2B`、`NextHop 2B`、`Status 1B`，约 5～8 字节 RAM）。多对一汇聚场景启用 `Many-to-One Routing`，仅由协调器周期广播单条聚合 `RREQ`，全网节点逆向建表，避免 $N$ 节点各自洪泛 `RREQ`。
- **Thread（MLE 距离矢量 + 层次化地址 RLOC16）**[2]：将全网活跃 Router 数量硬限制在 **32 个以内**。16-bit 路由定位地址 `RLOC16` 高 5 位直接编码 `Router ID`（`[RouterID:5 | 0:1 | ChildID:10]`），32 个 Router 之间通过周期性 `MLE Advertisement`（Trickle 抑制[8]）交换基于链路质量的代价表，每个 Router 只需固定 **32 字节级** 的下一跳数组即可完成全网最短路选路；终端子节点（End Device / SED）不参与路由，直接发给父 Router。低功耗有损网络通用 IPv6 路由标准 RPL（RFC 6550）则通过构建面向根节点的有向无环图（DODAG），用 `Rank` 单调递减防环[3]。

### 2.3 同步泛洪：Glossy 建设性干涉（Constructive Interference）

传统泛洪之所以慢且易丢包，是因为多个邻居同时转发会产生碰撞，不得不加十几毫秒的随机退避。Ferrari 等人在 IPSN 2011 提出的 **Glossy**[4] 反其道而行：完全取消 CSMA-CA 和随机退避，让同一跳的所有节点在收到完整帧后的**完全相同时刻**发射**完全相同的比特流**。

在 IEEE 802.15.4 2.4 GHz O-QPSK 物理层（码片速率 $2\text{ Mcps}$，码片周期 $T_c = 0.5\,\mu\text{s}$，符号周期 $16\,\mu\text{s}$）中，只要多个发射源到达接收天线的信号传播与触发时间差满足：

$$
\Delta t \le 0.5\,\mu\text{s}
$$

多路完全相同的基带波形在接收机解扩相关器内发生**相干或准相干建设性干涉**（当某一路功率高出其余路之和 $3\text{--}6\text{ dB}$ 时则直接触发 FM/O-QPSK 捕获效应 Capture Effect），解调成功率超过 $99.9\%$[4]。

## 3. 定量推导与手算算例：碰撞概率、空口包数与 4 跳延迟

设定统一基准场景：室内 $N = 100$ 个节点，网络直径 $H = 4$ 跳，开启中继能力的骨干节点共 $N_R = 24$ 个，局部一跳邻域平均有 $k = 6$ 个中继同时听到源节点发出的 16 字节应用层控制指令。

### 3.1 BLE Mesh 单跳中继时隙碰撞概率手算

37 字节 BLE 广播帧（1B 前导 + 4B 接入地址 + 2B Header + 6B AdvA + 21B Mesh AD + 3B CRC）在 1 Mbps 物理层上的单信道空中时长为：

$$
T_{\text{air}} = \frac{37 \times 8\text{ bits}}{1\text{ Mbps}} = 296\,\mu\text{s}
$$

加上 3 个广播信道之间的频综切换与帧间隔，一次三信道广播突发约占 $T_{\text{burst}} \approx 1.25\text{ ms}$。若中继随机退避窗口设为 $20\text{ ms}$，等效划分为 $M = \lfloor 20 / 1.25 \rfloor = 16$ 个不重叠时隙。当一跳范围内 $k = 6$ 个 Relay 同时收到首包并独立均匀选取 1 个时隙转发时，**完全无碰撞**的概率为生日问题：

$$
P_{\text{no-coll}} = \prod_{i=0}^{k-1} \frac{M - i}{M} = \frac{16 \times 15 \times 14 \times 13 \times 12 \times 11}{16^6} = \frac{5{,}765{,}760}{16{,}777{,}216} \approx 34.37\%
$$

即**至少两个 Relay 时隙重叠的概率高达 $P_{\text{coll}} = 1 - 0.3437 = 65.63\%$**。BLE Mesh 之所以在 $65.6\%$ 碰撞率下仍能跑通，靠的是两点：① 近处强信号中继在接收端形成捕获效应；② 全网 $N_R = 24$ 个 Relay 每个都在 3 个广播信道连发 2 轮，单条指令在全网激发出 $24 \times 2 \times 3 = \mathbf{144\text{ 次射频突发}}$，用极高的空口冗余换取到达率。

### 3.2 四跳端到端单播延迟与空口开销同场对比

现在计算源节点跨 $H = 4$ 跳向网关发送 16 字节载荷的端到端延迟 $D_{4\text{-hop}}$：

1. **BLE Mesh 受控泛洪**：
   - 每跳经历一次随机退避均值 $\bar{T}_{\text{rand}} = 10\text{ ms}$ + 广播突发与扫描接收 $1.5\text{ ms} = 11.5\text{ ms}$；
   - 4 跳期望到达延迟：

        $$
        D_{\text{BLE-Mesh}} \approx 4 \times 11.5\text{ ms} = 46.0\text{ ms}
        $$

   - 全网激发的射频发送次数：**144 次**（3 广播信道 × 2 轮 × 24 中继）。

2. **Thread / Zigbee 稳态查表路由**（IEEE 802.15.4 @ $250\text{ kbps}$，路由表已收敛）：
   - 封装后 MAC 帧长 $L = 45\text{ B}$（含 6B PHY 头 + 11B MAC/6LoWPAN 头 + 16B 载荷 + 8B MIC + 2B FCS + 2B 余量），空中串行化时长 $T_{\text{tx}} = \frac{45 \times 8}{250\text{ kbps}} = 1.44\text{ ms}$；
   - 单跳 CSMA-CA 平均退避（`macMinBE = 3`，均值 $3.5$ 个退避时隙 $\times 320\,\mu\text{s}$）$= 1.12\text{ ms}$；
   - 收发切换 $192\,\mu\text{s}$ + 11B 硬件 `Imm-ACK`（$352\,\mu\text{s}$）+ MCU 查表入队 $0.40\text{ ms} \approx 0.94\text{ ms}$；
   - 单跳总耗时 $1.44 + 1.12 + 0.94 = 3.50\text{ ms}$，4 跳总延迟：

        $$
        D_{\text{Routing}} = 4 \times 3.50\text{ ms} = 14.0\text{ ms}
        $$

   - 全网激发的数据帧发送次数：**仅 4 次**（外加 4 个短 ACK），空口占用不到 BLE Mesh 的 $1/20$。但若 AODV 路由表未命中，首次需叠加一次全网 `RREQ/RREP` 发现，首包延迟跳升至 $45\text{--}80\text{ ms}$。

3. **Glossy 同步泛洪**（IEEE 802.15.4 @ $250\text{ kbps}$，每节点重发 $N_{\text{tx}} = 2$ 次）：
   - 无 CSMA 退避，单时隙时长等于帧长加确定性软硬件收发切换：$T_{\text{slot}} = 1.44\text{ ms} + 0.192\text{ ms} = 1.632\text{ ms}$；
   - 第 $H$ 跳完成全部 $N_{\text{tx}}$ 次接收与转发的总时长公式（Ferrari et al.[4]）：

        $$
        D_{\text{Glossy}} = (H + 2N_{\text{tx}} - 1) \cdot T_{\text{slot}} = (4 + 4 - 1) \times 1.632\text{ ms} = 11.42\text{ ms}
        $$

   - 仅用 **$11.42\text{ ms}$** 就完成**全网 100 个节点的广播覆盖**，并顺带实现亚微秒级全网时钟同步。

| 对比维度 | BLE Mesh 受控泛洪 | Thread / Zigbee 路由 | Glossy 同步泛洪 |
|---------|------------------|---------------------|----------------|
| 4 跳单包典型延迟 | $\sim 46\text{ ms}$（突发拥塞可超 $150\text{ ms}$） | 稳态 $\sim 14\text{ ms}$（冷启动 $45\text{--}80\text{ ms}$） | $\sim 11.4\text{ ms}$（确定性时隙） |
| 1 对全网群控效率 | 高（一次泛洪全网同时收） | 低（应用层单播轮询 $O(N)$，组播仍回退受控洪泛） | 极高（物理层同步扩散） |
| $N$ 对 1 周期采集上限 | 低（$>10\text{ 包/秒}$ 极易引发广播风暴[5][9]） | 高（仅路径节点发包，支持数百节点） | 需上层叠加 LWB 时分调度[10] |
| 路由状态 RAM 开销 | 仅去重缓存（`< 1 KB`） | 邻居表 + 路由表（数 KB 至数十 KB） | 0 字节路由表 |
| 对移动/拓扑突变的敏感度 | 天然免疫（无路径可断） | 断链需触发局部/全局修复 | 天然免疫 |

## 4. 失效边界与工程代价

1. **受控泛洪的广播风暴拐点**：BLE Mesh 一旦把所有常电灯具都默认设为 `Relay`，当局部邻居密度 $k > 10$ 且应用层以 $>5\text{ Hz}$ 发送带确认（Segmented / Acked）单播报文时，分段重传与泛洪副本正反馈叠加，37/38/39 广播信道占空比迅速冲破 $60\%$，丢包率呈雪崩式上升[5][9]。**工程红线**：骨干 Relay 密度控制在每跳 $2\text{--}3$ 个可见中继，其余常电节点关闭 `Relay` 位；高频传感器上报严禁走泛洪。
2. **查表路由的内存墙与过期黑洞**：Zigbee 协调器或中间路由器的 `Routing Table` 与 `Source Route Table` 受限于片上 SRAM（常见 32～80 条表项），超过表容量后频繁触发 `Route Discovery` 反而退化成广播风暴；节点移动或金属门开闭导致链路突变时，在路由老化超时前会出现数秒至数十秒的**静默丢包黑洞**。
3. **同步泛洪（Glossy）的苛刻硬件死穴**：$\Delta t \le 0.5\,\mu\text{s}$ 意味着射频中断响应与 SPI/寄存器触发抖动不能超过 **8 个 $16\text{ MHz}$ 时钟周期**。一旦运行在开了蓝牙协议栈软中断、RTOS 临界区关中断或带 Cache 未命中的多任务 SoC 上，时间偏差超过 $0.5\,\mu\text{s}$ 就会从**建设性干涉翻转成破坏性码间串扰（ISI）**；此外，当两台廉价晶振频偏（如 $\pm 40\text{ ppm}$ 在 $2.4\text{ GHz}$ 下差频达 $192\text{ kHz}$）在包长 $1.4\text{ ms}$ 内旋转上百个载波周期时，等幅信号叠加会出现周期性拍频零点（Beat Nulls），实网高度依赖功率差带来的捕获效应以及裸机射频定时器独占控制[4][11]。

## 5. 选型决策准则

- **全屋/楼宇群控照明（组播占 $>70\%$，节点 $<150$，要求群控同步感）**：选 BLE Mesh 受控泛洪，显式裁剪 Relay 节点比例至 $15\%\text{--}25\%$，或采用 BLE Mesh v1.1 的 Directed Forwarding（定向转发扩展）把单播压回单路径[1]。
- **数百节点多对一传感采集与 IPv6 原生互联（Matter 智能家居、楼宇表计）**：选 Thread 或 Zigbee Many-to-One 路由。
- **高可靠工业闭环控制与毫秒级确定性全网同步**：在专有裸机 802.15.4 固件上采用 Glossy / Low-Power Wireless Bus (LWB) 时分同步泛洪架构[4][10]。

## 参考文献

[1] Bluetooth SIG, *Mesh Profile Specification*, v1.0.1 (2019) & *Mesh Protocol Specification*, v1.1 (2023)（Network PDU 格式、Managed Flooding 与 Directed Forwarding）.

[2] Thread Group, *Thread Specification*, v1.3.0, 2022（RLOC16 编址、MLE 距离矢量路由与 32 Router 上限）.

[3] T. Winter et al., "RPL: IPv6 Routing Protocol for Low-Power and Lossy Networks," IETF RFC 6550, Mar. 2012.

[4] F. Ferrari, M. Zimmerling, L. Thiele, and O. Saukh, "Efficient Network Flooding and Time Synchronization with Glossy," in *Proc. ACM/IEEE IPSN*, Apr. 2011, pp. 73–84.

[5] M. Baert, J. Rossey, A. Shahid, and J. Hoebeke, "The Bluetooth Mesh Standard: An Overview and Experimental Evaluation," *Sensors*, vol. 18, no. 8, Art. no. 2409, 2018.

[6] C. Perkins, E. Belding-Royer, and S. Das, "Ad hoc On-Demand Distance Vector (AODV) Routing," IETF RFC 3561, Jul. 2003.

[7] Connectivity Standards Alliance (CSA), *Zigbee Specification*, Revision 22 / 23（NWK 层 AODV 路由与 Many-to-One Routing）.

[8] P. Levis, T. Clausen, J. Hui, O. Gnawali, and J. Ko, "The Trickle Algorithm," IETF RFC 6206, Mar. 2011.

[9] S.-Y. Ni, Y.-C. Tseng, Y.-S. Chen, and J.-P. Sheu, "The Broadcast Storm Problem in a Mobile Ad Hoc Network," *Wireless Networks*, vol. 8, no. 2/3, pp. 153–167, 2002.

[10] F. Ferrari, M. Zimmerling, L. Mottola, and L. Thiele, "Low-Power Wireless Bus," in *Proc. ACM SenSys*, Nov. 2012, pp. 1–14.

[11] C. Liao, Y. Katsumata, M. Suzuki, and H. Morikawa, "Revisiting Constructive Interference in IEEE 802.15.4 Networks," *IEEE Access*, vol. 4, pp. 8500–8511, 2016.
