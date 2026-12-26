---
schema_version: '1.0'
id: ble-beacon-ibeacon-eddystone
title: BLE信标iBeacon与Eddystone协议对比
layer: 2
content_type: comparison
difficulty: beginner
reading_time: 18
prerequisites:
  - ble-5-features-coded-phy
  - ble-channel-hopping-interference
tags:
  - iBeacon
  - Eddystone
  - BLE信标
  - RSSI
  - 室内定位
  - 广播
  - 近场感知
---
# BLE信标iBeacon与Eddystone协议对比

## 1. 31 字节广播帧硬约束下的近场感知设计问题

在商场室内定位、博物馆展位触发、冷链托盘巡检与医院移动资产盘点中，如果让每个节点与途经的数百部手机逐一建立 BLE GATT 连接，单次连接握手与服务发现就要耗费数百毫秒和数毫焦耳能量，且外设连接槽位会瞬间耗尽。

BLE 信标（Beacon）彻底放弃连接状态，仅在 **37（$2402\text{ MHz}$）、38（$2426\text{ MHz}$）、39（$2480\text{ MHz}$）三个主广播信道**周期发送不可连接无向广播帧 `ADV_NONCONN_IND`（或可扫描帧 `ADV_SCAN_IND`）[1]。在传统广播（Legacy Advertising，兼容所有 BLE 4.0+ 手机）中，链路层给应用广播载荷 `AdvData` 留出的最大空间被严格卡死在 **31 字节**。Apple iBeacon 与 Google Eddystone 的全部分歧，本质上都是如何在 **31 字节上限**内分配全局身份标识、发射功率校准值、设备遥测状态与防伪旋转字段[2][3]。

---

## 2. 链路层广播包与 iBeacon / Eddystone 逐字节位图拆解

### 2.1 BLE 1M PHY 传统广播物理帧封装

一次完整的 Legacy 广播物理帧最长为 $47\text{ B}$（在 1M PHY 上空中持续时间仅 $376\ \mu\text{s}$）[1]：

```text
+----------+--------------------+------------+-------------+----------------------+---------+
| Preamble | Access Address     | PDU Header | AdvA (MAC)  | AdvData (AD Structs) |   CRC   |
|   1 B    | 4 B (0x8E89BED6)   |    2 B     |     6 B     |      0 ~ 31 B        |   3 B   |
+----------+--------------------+------------+-------------+----------------------+---------+
                                |<------- Link Layer Advertising PDU (6~37 B) --->|
```

`AdvData` 内部由若干条 `Length (1 B) + AD Type (1 B) + AD Data (Length - 1 B)` 组成的 AD Structure 串联而成[4]。

### 2.2 Apple iBeacon 30 字节 `AdvData` 位图

iBeacon 占用 `0xFF`（厂商自定义数据，Manufacturer Specific Data）AD Type，整包固定 $30\text{ B}$（剩 $1\text{ B}$ 未用）[2]：

```text
偏移:  0    1    2  |  3    4    5    6    7    8  |  9 .. 24 (16 B)  | 25..26 | 27..28 |   29
     +----+----+----+----+----+----+----+----+----+------------------+--------+--------+--------+
字节:|0x02|0x01|0x06|0x1A|0xFF|0x4C|0x00|0x02|0x15|  Proximity UUID  | Major  | Minor  |TxPower |
     +----+----+----+----+----+----+----+----+----+------------------+--------+--------+--------+
      |<-- Flags -->|Len |Type|Apple ID |iBcn|21B |    Big-Endian    |  BE    |  BE    | int8   |
                      (26) Mfg (0x004C,LE)Type Len                    (uint16) (uint16) (@ 1 m)
```

各字段输入输出定义：

- **字节 `0..2`（Flags）**：`0x06 = 0b00000110`，置位 `LE General Discoverable Mode` 与 `BR/EDR Not Supported`。
- **字节 `5..6`（Company ID）**：蓝牙 SIG 分配给 Apple 的厂商码 `0x004C`（注意此处按 BLE 规范为**小端序** `0x4C 0x00`），而其后的 UUID、`Major`、`Minor` 全部采用**大端序（Big-Endian）**！固件拼接字节序写反会导致 iOS `CoreLocation` 完全无法匹配区域。
- **字节 `9..24`（`Proximity UUID`, 16 B）**：通常标识同一企业或应用（如某连锁超市 App）。
- **字节 `25..26`（`Major`, 2 B）与 `27..28`（`Minor`, 2 B）**：分层编码门店号（$0\sim 65535$）与货架/展位号（$0\sim 65535$）。
- **字节 `29`（`Measured Power`, 1 B 有符号补码 `int8`）**：实测距离信标 **$1\text{ m}$ 自由空间处**的平均接收信号强度（例如 `0xC5` 对应十进制 $-59\text{ dBm}$），作为接收端反推距离的参考零点 $P_r(1\text{ m})$。

### 2.3 Google Eddystone 31 字节多帧复用位图

Eddystone 不走厂商自定义字段，而是注册了蓝牙 SIG 官方 16-bit 服务 UUID `0xFEAA`，用 `0x16`（Service Data - 16-bit UUID）承载 4 种不同帧类型，同一个信标可在时间上交替广播身份帧与遥测帧[3]：

```text
公共前缀 (11 B):
+--------------+------------------------+---------------------------------------+
| Flags (3 B)  | Complete UUID16 (4 B)  | Service Data Header (4 B)             |
| 02 01 06     | 03 03 AA FE            | [Len] 16 AA FE [FrameType(高4位)|0x0] |
+--------------+------------------------+---------------------------------------+
                                          │
   ┌──────────────────────────────────────┼──────────────────────────────────────┐
   ▼                                      ▼                                      ▼
[0x00: Eddystone-UID] (总 31 B)    [0x20: Eddystone-TLM] (总 25 B)    [0x30: Eddystone-EID] (总 20 B)
• TxPower @ 0 m (1 B, int8!)       • Version 0x00 (1 B; 0x01 为 eTLM) • TxPower @ 0 m (1 B, int8)
• Namespace ID (10 B, 组织域截断)  • VBATT 电池电压 (2 B, 1 mV/LSB)   • Ephemeral ID (8 B 临时旋转 ID)
• Instance ID  (6 B, 单节点标识)   • TEMP 温度 (2 B, 8.8 定点 °C)       由 16B Identity Key 与量化时间戳
• RFU (2 B, 0x00 0x00)             • ADV_CNT 累计发包数 (4 B, uint32)   经 AES-128 派生，每 2^K 秒轮换
                                   • SEC_CNT 上电时长 (4 B, 0.1 s/LSB)  (K ∈ [0, 15])，防静态克隆重放
```

> **校准基准点差异陷阱**：iBeacon 的 `TxPower` 定义为 **$1\text{ m}$ 处接收功率**（典型值 $-59\text{ dBm}$），而 Eddystone 的 `TxPower` 定义为 **$0\text{ m}$ 等效辐射点功率**（按规范取 $1\text{ m}$ 实测值加上 $41\text{ dB}$ 自由空间损耗补偿，即 $-59 + 41 = -18\text{ dBm}$）[3]。混用两套校准常数会使测距公式直接偏差 $10^{41/(10n)} \approx 43\sim 110$ 倍！

---

## 3. 对数距离路径损耗模型与 RSSI 测距误差放大算例

### 3.1 路径损耗方程与距离反演误差敏感度

室内无线信道中，距离信标 $d$（单位：$\text{m}$）处的接收功率 $P_r(d)$（单位：$\text{dBm}$）通常用对数距离路径损耗模型刻画[5]：

$$
P_r(d) = P_r(d_0) - 10 n \log_{10}\left(\frac{d}{d_0}\right) + X_\sigma, \qquad d_0 = 1\text{ m}
$$

其中：
- $P_r(1\text{m})$ 是信标在 $1\text{ m}$ 参考距离处的校准 RSSI（单位：$\text{dBm}$）；
- $n$ 是环境路径损耗指数（自由空间 $n = 2.0$，开阔走廊约 $1.8\sim 2.2$，办公隔断环境约 $2.4\sim 3.2$，密集货架可达 $3.5\sim 4.0$）；
- $X_\sigma \sim \mathcal{N}(0, \sigma^2)$ 是由墙壁多径干涉、极化失配与人体遮挡引起的对数正态阴影衰落（单位：$\text{dB}$，室内静止状态标准差 $\sigma$ 常达 $3\sim 6\text{ dB}$）。

接收机观测到单次或滤波后的 $\text{RSSI}$，忽略未知瞬时偏差 $X_\sigma$ 后反解距离估计值 $\hat{d}$：

$$
\hat{d} = d_0 \cdot 10^{\frac{P_r(1\text{m}) - \text{RSSI}}{10 n}}
$$

对 $\text{RSSI}$ 求偏导，得到测距误差对信号强度扰动的**乘法放大率**：

$$
\frac{\partial \hat{d}}{\partial (\text{RSSI})} = -\frac{\ln 10}{10 n} \cdot \hat{d} \approx -\frac{0.2303}{n} \hat{d}, \qquad \frac{\hat{d}}{d} = 10^{-\frac{X_\sigma}{10 n}}
$$

上式揭示了 RSSI 测距的核心物理局限：**固定的 $\text{dB}$ 级射频波动，映射为成比例的相对距离误差；真实距离 $d$ 越远，绝对米数误差越呈线性发散**。

### 3.2 手算算例：同一 $-6\text{ dB}$ 多径衰落在 $1\text{ m}$ 与 $8\text{ m}$ 处的误差放大对比

设某商场展厅信标校准值 $P_r(1\text{m}) = -59.0\text{ dBm}$，环境损耗指数 $n = 2.5$。由于地面与金属立柱反射产生破坏性多径干涉（或 37/38/39 三个广播信道间隔 $78\text{ MHz}$ 导致驻波波谷偏移[5]），手机实测 RSSI 出现 $X_\sigma = -6.0\text{ dB}$ 的瞬时跌落：

1. **近场 $d = 1.0\text{ m}$ 处**：
   - 无衰落理想值：$P_r(1.0\text{ m}) = -59.0\text{ dBm}$；
   - 叠加 $-6.0\text{ dB}$ 衰落后实测 $\text{RSSI} = -65.0\text{ dBm}$，代入反演公式：

$$
\hat{d}_{1\text{m}} = 10^{\frac{-59.0 - (-65.0)}{10 \times 2.5}} = 10^{\frac{6.0}{25}} = 10^{0.24} \approx 1.74\text{ m}
$$

   - **绝对测距误差**：$\Delta d = +0.74\text{ m}$。

2. **中远场 $d = 8.0\text{ m}$ 处**：
   - 无衰落理想值：

$$
P_r(8.0\text{ m}) = -59.0 - 10 \times 2.5 \times \log_{10}(8.0) = -59.0 - 25 \times 0.9031 = -81.58\text{ dBm}
$$

   - 叠加完全相同的 $-6.0\text{ dB}$ 多径跌落（$\text{RSSI} = -87.58\text{ dBm}$）：

$$
\hat{d}_{8\text{m,fade}} = 10^{\frac{-59.0 - (-87.58)}{25}} = 10^{\frac{28.58}{25}} = 10^{1.1432} \approx 13.91\text{ m} \quad (\text{误差 } +5.91\text{ m})
$$

   - 反之，若遇到 $+6.0\text{ dB}$ 同相叠加波峰（$\text{RSSI} = -75.58\text{ dBm}$）：

$$
\hat{d}_{8\text{m,peak}} = 10^{\frac{-59.0 - (-75.58)}{25}} = 10^{\frac{16.58}{25}} = 10^{0.6632} \approx 4.60\text{ m} \quad (\text{误差 } -3.40\text{ m})
$$

可见在 $8\text{ m}$ 处，仅 $\pm 6\text{ dB}$ 的正常室内多径抖动就会让单灯距离估计在 **$4.60\text{ m} \sim 13.91\text{ m}$**（跨度 $9.31\text{ m}$）之间剧烈摆动！这正是 Apple `CoreLocation` 拒绝向开发者承诺精确米数，而只将距离划分为 `Immediate`（贴近）、`Near`（约 $1\sim 3\text{ m}$）、`Far`（更远）三个粗粒度置信带，以及高精度室内定位必须转向多信标 RSSI 指纹库（k-NN / 粒子滤波）[5]或 BLE 5.1 AoA/AoD 相位测向与 UWB 飞行时间（ToF）的根本原因。

### 3.3 广播间隔与 CR2032 纽扣电池寿命核算

以常见 nRF52832 信标（$0\text{ dBm}$ 发射功率、DC-DC 开启）为例：单次唤醒在 37/38/39 三信道连发 3 个 $376\ \mu\text{s}$ 广播包，计入晶振启动、协议栈预处理与信道切换，单次广播事件总消耗电荷约 $Q_{\text{adv}} = 16.5\ \mu\text{C}$，休眠底电流 $I_{\text{sleep}} = 1.5\ \mu\text{A}$。设广播间隔为 $T_{\text{adv}}$（忽略 $0\sim 10\text{ ms}$ 均值 $5\text{ ms}$ 的 `advDelay` 微量偏移），平均工作电流为：

$$
I_{\text{avg}} = I_{\text{sleep}} + \frac{Q_{\text{adv}}}{T_{\text{adv}}}
$$

- 当 $T_{\text{adv}} = 100\text{ ms}$（低延迟过闸触发）：$I_{\text{avg}} = 1.5 + \frac{16.5}{0.1} = 166.5\ \mu\text{A}$。取 CR2032 有效可用容量 $220\text{ mAh} \times 0.80 = 176\text{ mAh}$，续航仅 $\frac{176000}{166.5} \approx 1057\text{ h} \approx \mathbf{44\text{ 天}}$。
- 当 $T_{\text{adv}} = 1000\text{ ms}$（展位驻留检测）：$I_{\text{avg}} = 1.5 + \frac{16.5}{1.0} = 18.0\ \mu\text{A}$；若每 $10\text{ s}$ 额外穿插 1 帧 Eddystone-TLM 遥测包（附加 $\frac{16.5}{10} = 1.65\ \mu\text{A}$），总电流 $19.65\ \mu\text{A}$，续航提升至 $\frac{176000}{19.65} \approx 8957\text{ h} \approx \mathbf{1.02\text{ 年}}$。

---

## 4. iBeacon 与 Eddystone 工程选型与系统级差异

| 维度 | Apple iBeacon | Google Eddystone |
|------|---------------|------------------|
| **AD 承载与最大字节** | `0xFF` 厂商自定义数据（`0x004C`），固定 $30\text{ B}$ | `0x16` 服务数据（UUID `0xFEAA`），最高 $31\text{ B}$ |
| **身份空间结构** | `128-bit UUID + 16-bit Major + 16-bit Minor` | UID：`80-bit Namespace + 48-bit Instance`；或 EID `64-bit` 旋转码 |
| **运维遥测能力** | 标准帧无电量与温度字段（需另发私有扫描响应 `SCAN_RSP`） | 原生定义 **Eddystone-TLM / eTLM**，网关免连接采集电压与温度 |
| **防克隆安全机制** | 无，静态明文广播，任意 BLE 嗅探器抓包后即可 $1:1$ 伪造 | **Eddystone-EID**：AES-128 时间同步动态 ID，无密钥者无法预测下一窗口 ID |
| **iOS 后台唤醒硬件特权** | **极强**：iOS 蓝牙控制器硬件过滤 `0x004C 0x02 0x15`，App 被系统杀掉后进入区域仍能后台冷启动唤醒约 $10\text{ s}$ | **受限**：`CoreBluetooth` 后台扫描 `0xFEAA` 不支持杀进程后区域硬件冷唤醒，且屏幕锁定时扫描占空比被大幅节流 |
| **免 App URL 生态现状** | 从未支持原生 URL 弹窗 | **已退场**：Google 已于 2018 年关停 Android Nearby Notifications 并于 2021 年下线 Beacon Platform，Eddystone-URL 不再触发系统级免 App 弹窗 |

**工程落地策略**：面向消费者手机触发（尤其需覆盖 iOS 锁屏唤醒）的场景，必须广播 **iBeacon** 帧；面向工业网关巡检（冷链车厢、院内资产标签＋远程低电量告警）或打卡防作弊场景，优先采用 **Eddystone-UID/EID + TLM 分时交错广播**（例如每发 9 帧 iBeacon / EID 穿插 1 帧 TLM）。

---

## 5. 失效边界与工程代价

1. **37/38/39 三信道频率分集引发的静止 RSSI 锯齿跳变**：BLE 扫描器按时间轮流停留在 37（$2402\text{ MHz}$）、38（$2426\text{ MHz}$）、39（$2480\text{ MHz}$）三个信道上监听，而主机操作系统（iOS / Android 标准 API）只向应用层上报合并后的 RSSI，**不暴露当前包来自哪个物理广播信道**。由于 $2402\text{ MHz}$ 与 $2480\text{ MHz}$ 波长相差 $3.9\text{ mm}$，室内反射波在同一空间点可能对 37 信道同相增强、对 39 信道反相抵消，导致手机静止不动时相邻两包 RSSI 跳变 $8\sim 12\text{ dB}$[5]。定位滤波窗口必须跨过至少 1 个完整扫描信道轮转周期（常取 $1.5\sim 3\text{ s}$ 中值或分段卡尔曼滤波），不能用单包峰值做触发。
2. **人体水体遮挡导致的 $15\sim 25\text{ dB}$ 方向性盲区**：人体约 $70\%$ 为水，对 $2.4\text{ GHz}$ 电磁波产生强烈介电吸收。当用户把手机揣在后裤兜背对腰部高度的信标时，信号衰减可达 $20\text{ dB}$（等效测距被凭空拉远 $6\sim 10$ 倍）。因此室内定位信标严禁贴在 $1.2\text{ m}$ 人群腰胸高度，应吸顶部署在 $2.5\sim 3.5\text{ m}$ 处构建俯视视距（LoS）路径。
3. **低温下 CR2032 内阻飙升触发的欠压复位（BOR）**：二氧化锰锂纽扣电池（CR2032）在 $25^\circ\text{C}$ 时等效串联内阻（ESR）约 $10\sim 20\ \Omega$，但在冷链冷库 $-20^\circ\text{C}$ 下 ESR 会飙升至 $150\sim 300\ \Omega$。若信标开启 $+4\text{ dBm}$ 发射，瞬态峰值电流 $8\text{ mA}$ 会在电池内阻上产生 $8\text{ mA} \times 200\ \Omega = 1.6\text{ V}$ 压降，使标称 $3.0\text{ V}$ 电源瞬间跌穿 MCU $1.7\text{ V}$ 欠压门限而死机重启——即便电池剩余电量还有 $70\%$。低温场景必须并联 $22\sim 47\ \mu\text{F}$ 低漏电陶瓷电容缓冲脉冲电流，或改用亚硫酰氯锂（ER14250）柱状电池。
4. **静态信标不可用于门禁开锁或考勤终审凭证**：任何静态广播帧（iBeacon 或 Eddystone-UID）均可被几美元的单片机开发板远距离抓包并在另一地点重放。涉及权限放行或防代打卡的业务，若不启用 Eddystone-EID 服务端时间窗验签，就必须在扫描到信标后发起短时 BLE GATT 安全连接执行挑战-响应（Challenge-Response）双向认证。

---

## 6. 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Vol. 6, Part B, Sec. 2.3 (Advertising Physical Channel PDU) & Sec. 4.4.2, Jan. 2023.
[2] Apple Inc., *Proximity Beacon Specification*, Release R1, Developer Documentation, 2015.
[3] Google Inc., *Eddystone Protocol Specification* (UID, URL, TLM, EID Frame Specifications), Apache License 2.0, GitHub Repository `google/eddystone`, 2016.
[4] Bluetooth SIG, *Core Specification Supplement (CSS)*, Version 11, Part A (Data Types Specification: Flags, Service Data, Manufacturer Specific Data), 2023.
[5] R. Faragher and R. Harle, "Location Fingerprinting With Bluetooth Low Energy Beacons," *IEEE Journal on Selected Areas in Communications*, vol. 33, no. 11, pp. 2418–2428, Nov. 2015.
