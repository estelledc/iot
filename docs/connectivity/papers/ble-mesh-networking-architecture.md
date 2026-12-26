---
schema_version: '1.0'
id: ble-mesh-networking-architecture
title: BLE Mesh组网架构与消息转发机制
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - ble-gatt-profile-custom-service
  - ble-security-pairing-bonding
tags:
  - BLE Mesh
  - 受控洪泛
  - Relay
  - Friend
  - Provisioning
  - 发布订阅
  - NetKey
---
# BLE Mesh组网架构与消息转发机制

## 1. 无路由表多跳组网的现实动机与 29 字节广播帧紧箍咒

在商业楼宇数千盏智能灯控、无源无线墙壁开关或地下车库联动感应中，单跳星型 BLE 覆盖半径（室内穿墙仅 $10\sim 25\text{ m}$）远远不够；而如果照搬 Zigbee（AODV 路由发现）或 Thread（RIPng 距离矢量路由），当走廊一排筒灯同时触发“一键全开/场景调光”组播，或者某个中继灯具被物理断电时，路由表收敛与逐跳单播确认会产生百毫秒至秒级的可见波浪亮灯延迟。

Bluetooth Mesh（Mesh Profile v1.0 / v1.1）采取了截然相反的底层路线：**放弃点对点连接态与动态路由表（v1.0 基础态），直接跑在 37/38/39 广播信道的无连接 `ADV_NONCONN_IND` 承载（PB-ADV / Advertising Bearer）之上，采用受控洪泛（Managed Flooding）与发布-订阅（Publish/Subscribe）组播模型**[1]。但这也给整个协议栈套上了极严苛的字节预算：传统广播 `AdvData` 最多 $31\text{ B}$，扣除 $1\text{ B}$ `Length` 与 $1\text{ B}$ `AD Type = 0x2A (Mesh Message)` 后，**留给整个 Mesh 网络层 PDU 的最大空间只有 29 字节**！

---

## 2. 29 字节 Mesh PDU 逐层位图拆解与受控洪泛转发规则

### 2.1 从 29 字节 Network PDU 到 11 字节非分段应用净荷

为了在 29 字节内塞进源/目的地址、防重放序列号、跳数控制与两层独立加密校验码（MIC），BLE Mesh 协议栈对每一比特做了极致压缩（Bluetooth Mesh Profile v1.1, §3.4–§3.7）[1]：

```text
|<------------------------------- Advertising Bearer AdvData (最大 31 B) ------------------------------>|
+------+---------+--------------------------------------------------------------------------------------+
| Len  | AD Type |                         Mesh Network PDU (最大 29 B)                                 |
| 1 B  |  0x2A   |                                                                                      |
+------+---------+--------+---------+-----------+---------+---------+------------------------+----------+
                 |IVI|NID |CTL| TTL |    SEQ    |   SRC   |   DST   | Lower Transport PDU    |  NetMIC  |
                 |1b | 7b |1b | 7b  |   24-bit  | 16-bit  | 16-bit  |  最大 16 B (当 CTL=0)  |  32-bit  |
                 |  1 B   |   1 B   |    3 B    |   2 B   |   2 B   | (当 CTL=1 时最大 12 B) | (或 64b) |
                 +--------+---------+-----------+---------+---------+------------------------+----------+
                 |明文过滤|<------ PrivacyKey 隐私混淆 (6 B) ------>|<--- EncryptionKey AES-CCM 加密 -->|
                                                                    |                        |
                         ┌──────────────────────────────────────────┘                        │
                         ▼  (以非分段应用消息 SEG=0, CTL=0 为例, 共 16 B)                    │
                 +---------------+----------------------------------------------+------------+
                 |SEG|AKF|  AID  |           Access Payload (最大 11 B!)        |  TransMIC  |
                 |0  |1b |  6b   |  Opcode (1~3 B) + Model Parameters (8~10 B)  |   32-bit   |
                 |     1 B       |        例: Generic OnOff Set = 4 B           |    4 B     |
                 +---------------+----------------------------------------------+------------+
                                 |<------- AppKey (或 DevKey) 端到端 AES-CCM 加密 ---------->|
```

**不跳步字节扣减账本**：
- $29\text{ B}$ Network PDU 扣除网络头 $9\text{ B}$（`IVI/NID` $1\text{ B}$ + `CTL/TTL` $1\text{ B}$ + `SEQ` $3\text{ B}$ + `SRC` $2\text{ B}$ + `DST` $2\text{ B}$）：
  - 若为**网络控制消息**（`CTL = 1`，如 Friend Poll / Heartbeat），网络层强制使用 $64\text{-bit}$（$8\text{ B}$）`NetMIC`，剩余 `Lower Transport PDU` 最大 $29 - 9 - 8 = \mathbf{12\text{ B}}$；
  - 若为**应用访问消息**（`CTL = 0`），网络层使用 $32\text{-bit}$（$4\text{ B}$）`NetMIC`，剩余 `Lower Transport PDU` 最大 $29 - 9 - 4 = \mathbf{16\text{ B}}$。
- 在非分段传输（`SEG = 0`）下，扣除 `Lower Transport` 头 $1\text{ B}$（含 `SEG=0`、密钥类型标志 `AKF` 及 6-bit 应用密钥标识 `AID`）与上层传输 `TransMIC` $4\text{ B}$，**留给 Access 层应用消息（Opcode + 参数）的单包极限长度仅为 $16 - 1 - 4 = \mathbf{11\text{ B}}$**！
- 一旦应用消息超过 $11\text{ B}$（例如下发一段复杂调光曲线或厂商长配置），传输层立即触发 **SAR（分段与重组，`SEG = 1`）**：每片携带 $4\text{ B}$ 分段头，单片仅装 $12\text{ B}$ 上层密文，一条 $40\text{ B}$ 应用消息会瞬间分裂成 $4$ 个独立洪泛广播包并在单播目标下引入块确认（Block Ack），空口碰撞概率呈平方级上升！因此标准 Mesh 模型（如 `Generic OnOff Set`：Opcode `0x8202` $2\text{ B}$ + `OnOff` $1\text{ B}$ + `TID` $1\text{ B}$ + 可选渐变时间 $2\text{ B} = 4\sim 6\text{ B}$）全部精心控制在 **11 字节以内**[2]。

### 2.2 受控洪泛（Managed Flooding）四道闸门

由于基于 `ADV_NONCONN_IND` 广播承载的普通节点平时必须保持接近 $100\%$ 射频接收扫描才能不漏包，任何收到广播包的节点按以下确定性流水线决定丢弃、上送还是中继转发[1]：

1. **7-bit `NID` 快速预过滤**：先比对首字节低 7 位 `NID` 是否命中本机已持有的某个 `NetKey` 派生标识；不匹配直接丢弃，免去做昂贵的 AES-CCM 解密。
2. **反混淆与 `NetMIC` 认证 + 网络消息缓存（Network Message Cache）查重**：用 `PrivacyKey` 解出 `(CTL, TTL, SEQ, SRC)`，先查本地 LRU 消息缓存中是否已见过相同的 `(SRC, SEQ, IVI)` 三元组——若已见过，说明是邻近中继回弹的副本，**立即丢弃以斩断环路**；若未见过且 `NetMIC` 校验通过，写入消息缓存。
3. **本机订阅匹配**：检查 `DST` 是否匹配本机任一元素单播地址（`0x0001`–`0x7FFF`）或已订阅组地址（`0xC000`–`0xFFFF`）/ 虚拟地址（`0x8000`–`0xBFFF` 的 128-bit Label UUID 哈希）；命中则上送传输层。
4. **`TTL` 递减与随机退避中继**：若本节点启用了 **Relay（中继）** 角色、目的地址非本机唯一单播地址，且收包时 **`TTL >= 2`**：将 `TTL` 减 1（$\text{TTL}' = \text{TTL} - 1$），重新计算网络层加密与隐私混淆（保持上层 `AppKey` 密文原封不动），等待一段 $10\sim 20\text{ ms}$ 抖动随机延迟后，按 `Network Transmit` 寄存器配置的次数（如连发 3 次、间隔 $20\text{ ms}$）重新广播出去。注意：`TTL = 0` 表示禁止中继（仅一跳直连邻居可见）；`TTL = 1` 表示已被最后一跳中继发出，接收者只收不转。

---

## 3. 双层密钥隔离（`NetKey` / `AppKey` / `DevKey`）与 `SEQ + IV Index` 防重放

### 3.1 为什么照明灯具可以安全替智能门锁做中继？

如果全网共用一把对称密钥，攻破走廊里任何一盏物理暴露的灯泡就能伪造开锁指令。BLE Mesh 通过**网络层与应用层双密钥硬隔离**消除了这一隐患[1]：

| 密钥层级 | 共享范围 | 派生标识与算法（AES-CMAC `k2`/`k3`/`k4`） | 权限边界 |
|----------|----------|-------------------------------------------|----------|
| **`NetKey`**（128-bit） | 同一子网全体节点（灯、插座、门锁） | `k2(NetKey, 0x00)` $\to$ `NID` (7b) + `EncryptionKey` (128b) + `PrivacyKey` (128b) | 仅能解密 `DST`、校验 `NetMIC` 并执行中继转发；**看不见上层 Access 明文** |
| **`AppKey`**（128-bit） | 仅同一业务域节点（如安防域 AppKey vs 照明域 AppKey） | `k4(AppKey)` $\to$ `AID` (6b)；直接用于 Upper Transport AES-CCM | 照明 Relay 没有安防 `AppKey`，虽能帮门锁转发数据包，但无法解密或伪造 `TransMIC` |
| **`DevKey`**（128-bit） | **仅单台设备与配网器（Provisioner）一对一独享** | 入网 ECDH 共享秘密经 `k1` 派生（`AKF = 0`） | 专用于 Foundation 配置模型（增删 `AppKey`、开关 Relay、踢出节点），防邻节点越权篡改配置 |

此外，每次中继修改 `TTL` 后，用 `PrivacyKey` 对 `(CTL, TTL, SEQ, SRC)` 重新做的 AES-ECB 隐私混淆（Obfuscation）依赖密文段字节，使得被动嗅探者连“这帧数据源自哪台固定 `SRC`、走了几跳”也无法在无 `NetKey` 下直接关联追踪。

### 3.2 `SEQ` + `IV Index` 双重单调防重放状态机

由于所有控制帧均在空口明晃晃地洪泛广播，攻击者极易录制一帧合法加密的“开门/关灯”包在几分钟后重播。Mesh 的 AES-CCM Nonce（13 字节）强制绑定了**发送元素的 24-bit 严格递增序列号 `SEQ`** 与**全网 32-bit `IV Index`**：

- 每个接收节点在非易失存储中维护一张**重放保护列表（RPL, Replay Protection List）**，记录每个通信过的源单播地址 `SRC` 最新通过校验的 `(IV_last, SEQ_last)`。
- 收到来自 `SRC` 的新包 `(IV_pkt, SEQ_pkt)` 时，只有满足字典序严格递增：

$$
(\text{IV}_{\text{pkt}} > \text{IV}_{\text{last}}) \quad \text{或} \quad \left(\text{IV}_{\text{pkt}} == \text{IV}_{\text{last}} \ \land\ \text{SEQ}_{\text{pkt}} > \text{SEQ}_{\text{last}}\right)
$$

才予以放行并更新 RPL；否则一律作为重放攻击静默丢弃！
- **24-bit `SEQ` 耗尽与 IV Update 周期**：$2^{24} = 16,777,216$。若某高频传感器每秒发送 $2$ 条消息，仅 $\frac{16,777,216}{2 \times 86400} \approx \mathbf{97.1\text{ 天}}$ 就会耗尽 `SEQ`！因此在 `SEQ` 逼近阈值（如 `0xC00000`）时，节点通过安全网络信标（Secure Network Beacon）发起持续至少 $96\text{ 小时}$ 的 **IV Update 过程**：全网协同将 `IV Index` 加 1，随后将本地 `SEQ` 清零重新计数[1]。

---

## 4. 手算算例：Friend / Low-Power Node (LPN) 轮询窗口电流积分与纽扣电池续航核算

### 4.1 为什么普通 Mesh 节点用纽扣电池撑不过两天？

非同步广播承载下，普通节点或 Relay 节点在空闲态必须持续打开 BLE 接收机扫描 37/38/39 信道。按主流 SoC（如 nRF52840，DC-DC 3.0 V）连续扫描电流 $I_{\text{RX}} \approx 5.6\text{ mA}$ 计算，一枚 $220\text{ mAh}$ 的 CR2032 电池在 $\frac{220\text{ mAh}}{5.6\text{ mA}} \approx \mathbf{39.3\text{ 小时}}$ 内就会彻底耗尽。

为接入无线温湿度计、门磁与无布线情景面板，BLE Mesh 设计了 **Friendship（友谊托管）机制**：市电常供节点开启 **Friend** 角色，替配对的电池**低功耗节点（LPN）**暂存发往它的单播与订阅组播包；LPN 平时彻底关闭射频进入深度睡眠，每隔 `PollTimeout` 内的自定义周期 $T_{\text{poll}}$ 醒来发一帧 `Friend Poll`，在精确约定的微秒级延迟后开窗取走缓存[1]。

### 4.2 LPN 单次轮询（Empty Queue 常态）电流-时间分段积分

```text
电流 I(t)
  ^
6.5mA |     +----+ (2) TX Friend Poll (3信道)
5.8mA |     |    |                 +-------+ (4) RX ReceiveWindow (收 Friend Update MD=0)
      |     |    |                 |       |
2.5mA |  +--+    |                 |       +--+ (5) 解密与入睡处理
      |  |(1)唤醒|   (3) ReceiveDelay      |  |
1.8uA +--+-------+-----------------+-------+--+-------------------------> 时间 t
         |1.5ms  |2.4ms|   20.0ms  | 6.0ms |0.8ms
```

设某无线墙贴温控器 LPN 与走廊市电筒灯 Friend 建立友谊关系，协商参数：`ReceiveDelay` $= 20.0\text{ ms}$，`ReceiveWindow` 上限 $= 20.0\text{ ms}$，轮询周期 $T_{\text{poll}} = 5.0\text{ s}$，深度睡眠电流 $I_{\text{sleep}} = 1.8\ \mu\text{A}$。在 $99\%$ 无下行指令的稳态轮询中，单个周期的 5 段电荷积分 $Q_{\text{poll}} = \int I(t)\,\mathrm{d}t = \sum_{k=1}^{5} I_k \Delta t_k$ 逐项手算如下：

1. **MCU 唤醒与高频晶振稳定**：$\Delta t_1 = 1.5\text{ ms}$，$I_1 = 2.5\text{ mA} \implies Q_1 = 1.5 \times 2.5 = 3.75\ \mu\text{C}$。
2. **37/38/39 三信道发射 `Friend Poll` 控制帧**（$0\text{ dBm}$）：$\Delta t_2 = 2.4\text{ ms}$，$I_2 = 6.5\text{ mA} \implies Q_2 = 2.4 \times 6.5 = 15.60\ \mu\text{C}$。
3. **`ReceiveDelay` 等待期**（等待 Friend 查队列并用 `Friendship` 会话密钥加密响应，LPN 关闭射频仅留低功耗定时器）：$\Delta t_3 = 20.0\text{ ms}$，$I_3 = 15.0\ \mu\text{A} = 0.015\text{ mA} \implies Q_3 = 20.0 \times 0.015 = 0.30\ \mu\text{C}$。
4. **`ReceiveWindow` 开窗接收 `Friend Update`（`MD = 0` 队列空）**：Friend 通常在窗口开启后的前几毫秒内即完成回包，收完即提前关窗，实测平均射频开启时长 $\Delta t_4 = 6.0\text{ ms}$，$I_4 = 5.8\text{ mA} \implies Q_4 = 6.0 \times 5.8 = 34.80\ \mu\text{C}$。
5. **AES-CCM 验签（64-bit `NetMIC`）与恢复深睡**：$\Delta t_5 = 0.8\text{ ms}$，$I_5 = 3.0\text{ mA} \implies Q_5 = 0.8 \times 3.0 = 2.40\ \mu\text{C}$。

汇总单次轮询净消耗电荷：

$$
Q_{\text{poll}} = 3.75 + 15.60 + 0.30 + 34.80 + 2.40 = \mathbf{56.85\ \mu\text{C}}
$$

在 $T_{\text{poll}} = 5.0\text{ s}$ 轮询周期下的等效平均总电流为：

$$
I_{\text{avg}} = I_{\text{sleep}} + \frac{Q_{\text{poll}}}{T_{\text{poll}}} = 1.8\ \mu\text{A} + \frac{56.85\ \mu\text{C}}{5.0\text{ s}} = 1.8 + 11.37 = \mathbf{13.17\ \mu\text{A}}
$$

取 CR2032 扣除年自放电与低温截止后的可用容量 $176\text{ mAh}$（$176,000\ \mu\text{Ah}$），理论续航时间为：

$$
T_{\text{life}} = \frac{176,000\ \mu\text{Ah}}{13.17\ \mu\text{A}} \approx 13,364\text{ h} \approx \mathbf{1.53\text{ 年}}
$$

对比无 Friendship 时的 $39.3\text{ 小时}$，续航提升了 **$340$ 倍**；而付出的确定性工程代价是：**云端或手机下发给该 LPN 的控制命令，最坏下行延迟直接等于 $T_{\text{poll}} = 5.0\text{ s}$**（上行由按键主动触发时不受此限，仍为毫秒级直发）。若某次无线干扰导致 `Friend Update` 丢包，LPN 会撑满整个 $20.0\text{ ms}$ `ReceiveWindow`（$Q_4$ 增至 $116\ \mu\text{C}$）并连发重试，因此在嘈杂环境下盲目缩短 $T_{\text{poll}}$ 至 $< 500\text{ ms}$ 会让平均电流迅速突破 $150\ \mu\text{A}$。

---

## 5. 失效边界与工程代价

1. **高密度 Relay 广播风暴导致 37/38/39 空口坍缩**：受控洪泛虽然免路由表，但空口总发包数近似正比于 $R_{\text{msg}} \times (1 + N_{\text{relay}} \times k_{\text{rep}})$。若某办公层安装了 $120$ 盏市电筒灯，工程师图省事**把全部 $120$ 盏灯的 Relay 功能默认全开**，且每盏灯设置重发 $3$ 次（间隔 $20\text{ ms}$）：此时只要有 $1$ 个传感器每秒发 $2$ 条超过 $11\text{ B}$ 的 3 分段消息，每秒就会在仅有的 3 个广播信道上引爆 $2 \times 3 \times (1 + 120 \times 3) \approx \mathbf{2166}$ 次广播突发，碰撞丢包率飙升至 $40\%+$，同时反过来干扰同空间的手机连接与信标发现[3]！工程部署必须遵循**稀疏骨干 Relay 原则**（同一可视房间仅选 $1\sim 2$ 盏居中市电灯开 Relay，其余设为普通节点，`TTL` 按实际物理跨度设为 `3~5` 而非默认 `127`），或在超大规模网络升级至 **Mesh Profile v1.1 的定向转发（Directed Forwarding）与扩展广播承载**[1]。
2. **RPL（重放保护列表）容量耗尽与 Flash 擦写寿命磨损**：受限 MCU（如 64 KB RAM / 512 KB Flash）分配给 RPL 的槽位通常只有 $32\sim 128$ 个源地址（`CONFIG_BT_MESH_CRPL`）。在百节点大网中，若某个网关或灯具订阅了全楼所有传感器的组播上报，一旦不同 `SRC` 数量超出 `CRPL` 上限，所有新源发来的合法包都会因无法分配防重放记录而被协议栈直接静默拒绝！更隐蔽的是，如果每收到一帧新 `SEQ` 就立刻同步写一次片上 Flash 保存 RPL，每秒 $5$ 包在几天内就会把 Flash 扇区的 $10,000$ 次擦写寿命彻底写穿——生产固件必须设置合理的 `CONFIG_BT_MESH_RPL_STORE_TIMEOUT`（如延迟批量落盘或在掉电检测中断落盘）。
3. **拆走旧节点却不跑 Key Refresh（废品桶攻击，Trashcan Attack）**：被拆下丢弃或返修的故障灯具 Flash 里存着全网共享的 `NetKey` 与 `AppKey`。若管理员只在 App 界面把该节点从列表里“删掉”，而不触发全网 **Key Refresh Procedure**（用每台存活节点独享的 `DevKey` 逐一分发新 `NetKey'` / `AppKey'` 并将被删节点排除在外），捡到旧灯具的攻击者读出 Flash 即可接管整栋楼的 Mesh 网络。
4. **手机 GATT Proxy 单点吞吐瓶颈**：iOS 与 Android 系统 API 不向普通 App 开放高占空比原始 `0x2A` Mesh 广播帧收发，手机接入 Mesh 网络必须先与某台开启了 **GATT Proxy** 角色的节点建立一条点对点 GATT 连接（服务 `0x1828`）。当配网器通过手机给全网批量 OTA（Mesh DFU v1.1）或批量刷配置时，该单条 GATT 连接的连接间隔与 Proxy 节点的广播转换队列就是全网速率瓶颈。

---

## 6. 参考文献

[1] Bluetooth SIG, *Mesh Profile Specification*, Version 1.0.1 (2019) & *Mesh Protocol Specification*, Version 1.1 (Directed Forwarding, Remote Provisioning, Private Beacons), 2023.
[2] Bluetooth SIG, *Mesh Model Specification*, Version 1.1 (Generic OnOff, Sensor, Lightness Models), 2023.
[3] S. M. Darroudi and C. Gomez, "Bluetooth Low Energy Mesh Networks: A Survey," *Sensors*, vol. 17, no. 7, Art. no. 1467, Jun. 2017.
[4] M. Baert et al., "The Bluetooth Mesh Standard: An Overview and Experimental Evaluation," *Sensors*, vol. 18, no. 8, Art. no. 2409, Jul. 2018.
[5] Zephyr Project, *Bluetooth Mesh Subsystem — Replay Protection List (RPL), Friendship & Relay Configuration*, Linux Foundation, 2024.
