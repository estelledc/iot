---
schema_version: '1.0'
id: lorawan-class-a-b-c-comparison
title: LoRaWAN Class A/B/C工作模式对比分析
layer: 2
content_type: comparison
difficulty: beginner
reading_time: 15
prerequisites: UNKNOWN
tags:
  - LoRaWAN
  - Class A
  - Class B
  - Class C
  - 功耗
  - 下行延迟
  - Ping Slot
---
# LoRaWAN Class A/B/C工作模式对比分析

在远程燃气切断阀、智慧路灯单灯控制器与地下消防栓水压监测仪的架构评审会上，最常爆发的一场争执是：“万一发生燃气泄漏，云平台下发关阀指令必须在 5 秒内送达终端，同时这只燃气表只靠两节 AA 锂电池供电，必须免维护工作 8 年！”——在无线物理层上，这两个诉求直接顶牛：只要射频接收机（如 Semtech SX1262）保持通电监听空口电磁波，就会持续消耗 **$4.6\sim 5.5\text{ mA}$** 的直流电流，短短 18 天就能把一节 $2400\text{ mAh}$ 锂电池彻底抽干；而要想让电池撑过 8 年，接收机在 $99.9\%$ 以上的时间里必须彻底断电休眠（休眠电流 $< 1.5\,\mu\text{A}$），此时网关就算喊破嗓子，睡着的终端也一个比特都听不见。

LoRaWAN 协议（*TS001-1.0.4*）没有试图用单一模式勉强妥协，而是围绕**“终端究竟在什么时刻打开接收机听下行”**，设计了严格递进的三种设备工作模式：**Class A（全终端强制基线，纯上行触发开窗）**、**Class B（网关 GPS 信标授时同步周期开窗）** 与 **Class C（除发射外常开接收窗）**。把三种模式的毫秒级窗口时序、晶振温漂展宽代价与电池库仑账本逐项算清，选型就不再靠拍脑袋。

---

## 1. 三种模式的空口接收时序与协议状态机解剖

所有符合 LoRaWAN 规范的终端出厂**必须实现 Class A**；Class B 与 Class C 均是在保留 Class A 上行后双接收窗机制的基础上，额外叠加定时或常开接收槽位的可选扩展。

```text
1) Class A（Aloha 型：仅在每次终端主动发完上行后，精确延迟 1s / 2s 打开两个极短检测窗）：
   [深睡 1.2 uA] ──► [TX 上行] ──(RECEIVE_DELAY1 = 1s)──► [RX1] ─(至 2s)─► [RX2] ──► [深睡 1.2 uA ...]
                                                          (若 RX1 已收帧，则跳过 RX2 直接睡)

2) Class B（Beacon 型：每 128s 听一次网关 GPS 授时信标，在信标周期内按伪随机偏移开 Ping Slot）：
   [Beacon 128s 边界] ──► [Ping Slot 0] ──(T_ping)──► [Ping Slot 1] ──(T_ping)──► ... ──► [下一帧 Beacon]
   (同时完整保留每次主动 TX 上行后的 RX1 / RX2 窗口)

3) Class C（Continuous 型：除正在 TX 发射及等待 RX1 的极短间隙外，其余所有时间常开 RX2 持续监听）：
   [══════════ 常开 RX2 持续监听 ══════════] ──► [TX 上行] ──► [RX1(1s)] ──► [RX1] ──► [══ 恢复常开 RX2 ══]
```

### 1.1 Class A：`RX1` 与 `RX2` 双窗口正交解耦设计

当终端发送完一帧上行的最后一个符号（射频 `TxDone` 中断触发时刻记为 $t_0$），MCU 立即关断射频进入低功耗停机态，启动高精度低功耗定时器（LPTIM）：
- **`RX1` 窗口（主信道跟随窗）**：在 $t_0 + \text{RECEIVE\_DELAY1} \pm 20\,\mu\text{s}$（规范默认 $1.0\text{ s}$，部分高延迟公网通过 MAC 命令设为 $5.0\text{ s}$；OTAA 入网期间为 `JOIN_ACCEPT_DELAY1 = 5.0 s`）开启。在 `EU868` 与 `CN470` 中，`RX1` 默认复用刚才那帧上行所使用的**同一中心频点**，数据速率由上行速率减去偏移量 `RX1DROffset` 决定。
- **`RX2` 窗口（高鲁棒兜底备份窗）**：若终端在 `RX1` 窗口内未检测到有效前导码，则在 $t_0 + \text{RECEIVE\_DELAY2}$（恒等于 $\text{RECEIVE\_DELAY1} + 1.0\text{ s}$）打开 `RX2`。`RX2` 固定使用全网统一的专用备份频点与保守低速率（例如 `EU868` 默认锁定在 **$869.525\text{ MHz}$** 子带，该子带法规允许网关以高达 **$10\%$ 占空比、$+27\text{ dBm}$ 大功率**发射下行，远优于 `RX1` 所在 $1\%$ 占空比、$+14\text{ dBm}$ 子带！）。
- **省电精髓（前导码提前关窗）**：终端打开 `RX1` 或 `RX2` 时，**绝不是傻开一整帧的时间**，而是只开启足以锁定至少 $N_{\text{sym,min}} \approx 5\sim 6$ 个 LoRa 前导码啁啾符号的极短时间（`SF7` 仅约 $6.2\text{ ms}$，`SF12` 约 $164\text{ ms}$）！一旦硬件检测器判定空口无前导码，立即引发 `RxTimeout` 中断关机回睡；仅当抓到有效前导码时才维持供电收完整帧下行。

### 1.2 Class B：`128 s` GPS 信标帧与 AES-128 随机化 `PingOffset` 算术

为了在不常开接收机的前提下给下行延迟加上确定性硬上界，Class B 要求覆盖区内**所有网关必须接入高精度 GPS 1PPS 脉冲时钟（同步抖动 $\le 1\,\mu\text{s}$）**，每隔精确的 **$T_{\text{beacon}} = 128\text{ s}$**（以 GPS 纪元 1980-01-06 00:00:00 UTC 起的整 128 秒模零时刻对齐）在同一瞬间广播一帧无物理头（Implicit Header, `IH=1, CRC=0`）的定长 **Beacon 信标帧**。

每个 $128\text{ s}$ 信标周期在时间轴上被严格切分为三段：
1. **`BEACON_RESERVED = 2.120 s`**：保留给网关广播信标帧及收发保护；
2. **`BEACON_WINDOW = 122.880 s`**：精确划分为 **$4096$ 个长度为 $T_{\text{slot}} = 30\text{ ms}$ 的基本时隙（Ping Slots，编号 $0 \sim 4095$）**；
3. **`BEACON_GUARD = 3.000 s`**：周期末尾静默保护带，防止长下行帧跨入下一轮信标接收。

如果一个网关下的 1000 台水表都在第 0 号时隙醒来听下行，网关根本发不过来。因此规范设计了基于 AES-128 加密的**伪随机时隙散列公式**：设终端协商的周期指数为 $k \in \{0, 1, \dots, 7\}$，则单个 $128\text{ s}$ 窗口内终端唤醒次数为 $N_p = 2^{7-k}$ 次，相邻两次唤醒的固定间隔（即**最大下行延迟上界**）为：

$$\text{PingPeriod} = 2^k \times 32\text{ slots} \implies T_{\text{ping}} = 2^k \times 32 \times 0.03\text{ s} = 0.96 \times 2^k\text{ (s)}$$

（例如 $k=0$ 时每 $0.96\text{ s}$ 醒一次，共醒 128 次；$k=5$ 时每 $30.72\text{ s}$ 醒一次，共醒 4 次；$k=7$ 时每 $122.88\text{ s}$ 仅醒 1 次。）在每一轮信标开始时，终端与网络服务器各自独立用全零密钥 $\mathbf{K}_0 = \texttt{0x00}^{16}$ 对当前 4 字节 GPS `BeaconTime` 与终端 4 字节 `DevAddr` 做一次单块 AES-128 运算，确定本轮起始偏移槽位 $\text{PingOffset}$：

$$\mathbf{R} = \text{AES128\_Encrypt}\Big(\mathbf{K}_0,\; \text{BeaconTime}_{(4\text{B})} \,\|\, \text{DevAddr}_{(4\text{B})} \,\|\, \texttt{0x00}^{8}\Big)$$

$$\text{PingOffset} = \left(R[0] + 256 \cdot R[1]\right) \bmod \text{PingPeriod}_{[\text{slots}]}$$

随后本轮第 $j \in \{0, \dots, 2^{7-k}-1\}$ 个唤醒时隙索引即为 $\text{Slot}_j = \text{PingOffset} + j \cdot \text{PingPeriod}_{[\text{slots}]}$。由于每 128 秒 `BeaconTime` 递增 1，所有设备的唤醒槽位每轮全部自动重新洗牌，彻底杜绝两台设备永久撞在同一时隙的饥饿死锁！

---

## 2. 晶振温漂开窗展宽公式与三模式 8 年锂电池寿命手算对决

很多固件新手估算 Class B 功耗时只算理想 $6$ 个符号的前导检测时间，结果实测耗电比表格高出 3 倍——罪魁祸首正是终端 MCU 睡眠所用的 **$32.768\text{ kHz}$ 石英晶振温漂（Crystal Drift）**！

### 2.1 晶振漂移导致的接收窗被迫提前打开与延后关闭

设终端睡眠 RTC 晶振在户外高低温下的最大频率偏差为 $\pm \delta_{\text{ppm}}$（工业级音叉晶振含老化与温度抛物线漂移通常为 $\delta = 30\sim 50\text{ ppm}$，即每秒漂移 $\pm 30\sim 50\,\mu\text{s}$）。如果距离上一次同步时钟（Class A 为上行结束时刻，Class B 为上次成功收到 Beacon 时刻）已经过去了时长 $\Delta T_{\text{elapsed}}$，终端本地时钟相对网关真实时间的累计不确定度已扩大至 $\pm \tau_{\text{drift}} = \pm \delta \cdot 10^{-6} \cdot \Delta T_{\text{elapsed}}$。

为了确保网关准点发出的前导码绝不被漏掉，终端固件**必须提前 $\tau_{\text{drift}}$ 打开接收机，并在标称检测时长 $T_{\text{det}} = N_{\text{sym,min}} T_s$ 结束后再多等 $\tau_{\text{drift}}$ 才能关窗**，即实际单次空开窗通电时长 $T_{\text{rx,actual}}$ 为：

$$T_{\text{rx,actual}} = N_{\text{sym,min}} \cdot T_s + 2 \cdot \left(\delta \times 10^{-6} \cdot \Delta T_{\text{elapsed}}\right) + T_{\text{wakeup}}$$

看两组触目惊心的数字（取 $\delta = 40\text{ ppm}$，$N_{\text{sym,min}} = 6$，`SF9 / 125 kHz` 下 $T_s = 4.096\text{ ms}$，理想检测仅需 $24.58\text{ ms}$）：
- **Class A（$\Delta T_{\text{elapsed}} = 1.0\text{ s}$）**：$2\tau_{\text{drift}} = 2 \times 40\,\mu\text{s} = \mathbf{0.08\text{ ms}}$，几乎零展宽；
- **Class B 正常锁星（周期末 $\Delta T_{\text{elapsed}} = 128\text{ s}$）**：$2\tau_{\text{drift}} = 2 \times 40\times 10^{-6} \times 128 = \mathbf{10.24\text{ ms}}$（开窗被迫加宽 $42\%$）；
- **Class B 连续漏收信标（Beaconless 维持期，规范要求最长硬撑 $120\text{ 分钟} = 7200\text{ s}$ 才退回 Class A）**：若因货车临时遮挡连续 30 分钟（$1800\text{ s}$）没收到信标，$2\tau_{\text{drift}} = 2 \times 40\times 10^{-6} \times 1800 = \mathbf{144.0\text{ ms}}$——**每次开 Ping Slot 的空听耗电暴增至正常值的 7 倍**！

### 2.2 不跳步手算算例：同一颗 $2400\text{ mAh}$ 锂亚电池在 Class A / B / C 下能撑多久？

设定完全一致的硬件基准：采用 ER14505 AA 型 $3.6\text{ V}$ $\text{Li-SOCl}_2$ 电池（标称容量 $2400\text{ mAh}$，扣除年均自放电与钝化损失后按 **$80\%$ 净可用容量 $= 1920\text{ mAh} = 6{,}912{,}000\text{ mC}$** 核算）；射频芯片为 Semtech SX1262 + 超低功耗 STM32L0 MCU：
- 深睡底流（RTC 常开）：$I_{\text{sleep}} = 1.5\,\mu\text{A}$（折合每天固定睡眠损耗 $0.0015\text{ mA} \times 86400\text{ s} = \mathbf{129.6\text{ mC/day}}$）；
- $+14\text{ dBm}$ 发射电流：$I_{\text{tx}} = 45\text{ mA}$；接收机监听电流（DC-DC 模式）：$I_{\text{rx}} = 5.2\text{ mA}$；
- 业务上行：每小时上报 1 帧 20 字节报文，工作于 `SF9 / 125 kHz`（$T_s = 4.096\text{ ms}$，整帧上行 $\text{ToA} = 185.3\text{ ms}$；`RX1` 同为 `SF9` 单次空检含唤醒与漂移约 $28\text{ ms}$，`RX2` 若为 `SF9` 同为 $28\text{ ms}$）：
  - 每次上行 + 双空收窗耗电：$45 \times 0.1853 + 5.2 \times (0.028 + 0.028) = 8.34 + 0.29 = 8.63\text{ mC/次}$，每天 24 次合计 **$207.1\text{ mC/day}$**。

现在逐模式加上各自的额外接收账单，直接算出真实服役年限：

1. **Class A（仅上行触发，最大下行延迟 $= 3600\text{ s}$）**：
   - 日均总耗电：$Q_{\text{day, A}} = 129.6\text{ (睡眠)} + 207.1\text{ (24次上行)} = \mathbf{336.7\text{ mC/day}}$（折合平均电流仅 $3.90\,\mu\text{A}$）；
   - **电池理论寿命**：$\frac{6{,}912{,}000}{336.7 \times 365} \approx \mathbf{56.2\text{ 年}}$（实际受锂亚电池电解液物理化学日历寿命上限约束，可十拿九稳跑满 **$10\sim 12\text{ 年}$** 免维护周期！）。

2. **Class B（设定最大下行关阀延迟上界 $\le 8\text{ s}$，即选 $k=3 \implies T_{\text{ping}} = 7.68\text{ s}$，每 $128\text{ s}$ 醒 $16$ 次）**：
   - 每天共有 $\frac{86400}{128} = 675$ 个信标周期：
     - **收 675 次 Beacon 帧**（`EU868` 信标为 `SF9`，固定 17 字节隐式头帧长约 $155\text{ ms}$，加上温漂保护窗每次接收耗时 $170\text{ ms}$）：$675 \times 0.170\text{ s} \times 5.2\text{ mA} = \mathbf{596.7\text{ mC/day}}$；
     - **开 $675 \times 16 = 10{,}800$ 次 Ping Slot 空检窗**（`SF9` 每次含晶振温漂平均开窗 $32\text{ ms}$）：$10{,}800 \times 0.032\text{ s} \times 5.2\text{ mA} = \mathbf{1797.1\text{ mC/day}}$；
   - 日均总耗电：$Q_{\text{day, B}(8\text{s})} = 336.7 + 596.7 + 1797.1 = \mathbf{2730.5\text{ mC/day}}$（平均电流升至 $31.6\,\mu\text{A}$，是 Class A 的 **$8.1\times$**！）；
   - **电池寿命**：$\frac{6{,}912{,}000}{2730.5 \times 365} = \mathbf{6.93\text{ 年}}$！（若把延迟放宽到 $T_{\text{ping}} = 30.72\text{ s}$ 即 $k=5$，Ping Slot 耗电降为四分之一 $449.3\text{ mC/day}$，日总耗电 $1382.7\text{ mC/day}$，寿命立即回升至 **$13.7\text{ 年}$**；反之若强行压到 $0.96\text{ s}$ 延迟即 $k=0$，Ping 耗电飙至 $14{,}377\text{ mC/day}$，电池 **1.24 年** 即告耗尽！）

3. **Class C（常开 `RX2` 监听，下行延迟 $< 0.5\text{ s}$）**：
   - 全天 $86{,}400\text{ s}$ 射频接收机常开：$Q_{\text{day, C}} \approx 5.2\text{ mA} \times 86400\text{ s} + 207.1 = \mathbf{449{,}487\text{ mC/day}}$（是 Class A 的 **$1335\times$**！）；
   - **电池寿命**：$\frac{6{,}912{,}000}{449{,}487} = \mathbf{15.38\text{ 天}}$！两周半直接断电报废。

| 模式与配置档位 | 最坏下行到达延迟 | 日均电荷消耗 ($\text{mC/day}$) | 等效平均电流 | $2400\text{ mAh}$ AA 锂电池寿命 | 供电与网关基础设施门槛 |
|---|---|---|---|---|---|
| **Class A（1 包/h）** | $3600\text{ s}$（1 小时） | $336.7$ | $3.9\,\mu\text{A}$ | $> 10\text{ 年}$（受日历寿命限） | 纯电池，任意室内外普通网关 |
| **Class B（$k=5$）** | $30.72\text{ s}$ | $1382.7$ | $16.0\,\mu\text{A}$ | $\approx 10\text{ 年}$（理论 $13.7$ 年） | 纯电池，**网关必须有 GPS 1PPS 锁星** |
| **Class B（$k=3$）** | $7.68\text{ s}$ | $2730.5$ | $31.6\,\mu\text{A}$ | **$6.9\text{ 年}$** | 双节 AA 锂电，网关强制 GPS 授时 |
| **Class B（$k=0$）** | $0.96\text{ s}$ | $15{,}310.4$ | $177.2\,\mu\text{A}$ | **$1.24\text{ 年}$** | 大容量 D 型锂电或太阳能 |
| **Class C（常开）** | **实时（$< 0.3\text{ s}$）** | $449{,}487$ | $5202\,\mu\text{A}$ | **$15.4\text{ 天}$** | **必须接 AC 市电 / 路灯电源 / 车载电瓶** |

---

## 3. 真实失效边界与动态模式切换工程范式

1. **Class B 落地的最大拦路虎不在终端，而在室内网关收不到 GPS 卫星**：
   地下停车场、隧道或钢筋混凝土厂房内部署的补盲网关没有天空视野，内置 GPS 模块无法输出稳定的 `1PPS` 硬件秒脉冲，也就无法合法发射 `128 s` Class B 信标（若未同步的网关乱发信标，会导致重叠区内终端时钟互相打架集体失步）。在无 GPS 室内场景若必须实现 $30\text{ s}$ 级阀门控制，工程上往往直接评估**“提高 Class A 空心跳包频率 vs 上 PTP 精密光纤授时网关”**的成本账：如果处于无占空比苛刻限制的 `CN470` 或 `US915` 私网且设备数不多，甚至用大容量 D 型电池跑 $60\text{ s}$ 极简空头 Class A 轮询反而省去了全部 GPS 网关改造风险。
2. **网关下行占空比与半双工拥塞（Class C 终端多了照样秒级下不去）**：
   千万不要以为“路灯接了市电全部设成 Class C，就可以一秒钟单播关掉全市 5000 盏路灯”！单台网关在 `EU868 RX2`（$869.525\text{ MHz}$，$10\%$ 占空比，`SF9` 单帧下行约 $165\text{ ms}$）上，每分钟累计最多只能发射 $6.0\text{ s}$ 空口下行，即**每分钟最多单播控制 36 盏灯**，单播发完 5000 盏灯需要 **2.3 小时**！对于批量路灯调光、负荷需求响应或固件升级，必须使用 **Class C 组播（Multicast Group，共享同一 `McAddr` 与 `McAppSKey`/`McNwkSKey`）**，一帧广播让覆盖区内几千台 Class C 终端同时执行。
3. **“平时 Class A 省电 + 预约时间窗临时切 Class C”黄金组合（TS005 范式）**：
   针对数年才需要一次固件空中升级（FUOTA）或定时集中抄控的电池表计，LoRa Alliance 标准工作流是通过单播 Class A 下行预先通知终端：“在今晚凌晨 02:00:00 准时自动切换进 Class C 模式保持 15 分钟接收组播分片，02:15:00 自动切回 Class A 深睡”。这 $15\text{ 分钟}$（$900\text{ s}$）的临时 Class C 仅消耗 $5.2\text{ mA} \times 900\text{ s} = 4680\text{ mC}$（仅相当于 **$1.3\text{ mAh}$**，不到 AA 电池总容量的千分之一！），完美兼顾了十年电池寿命与大吞吐组播下行能力。

## 参考文献

[1] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Part 1 (Class A), Part 2 (Class B Option), Part 3 (Class C Option), Oct. 2020.
[2] Semtech Corporation, *LoRaWAN Class B Timing and Power Consumption*, Application Note AN1200.31, 2018.
[3] F. Delobel, N. El Rachkidy, and A. Guitton, "Analysis of the Delay of Class B Downlink Transmissions in LoRaWAN," in *Proc. IEEE 86th Vehicular Technology Conference (VTC-Fall)*, Sept. 2017, pp. 1–5.
[4] L. Casals, B. Mir, R. Vidal, and C. Gomez, "Modeling the Energy Performance of LoRaWAN," *Sensors*, vol. 17, no. 10, Art. no. 2364, Oct. 2017.
[5] LoRa Alliance, *LoRaWAN Remote Multicast Setup Specification v1.0.0 (TS005-1.0.0)*, Sept. 2018.
[6] Semtech Corporation, *SX1261/2 Long Range, Low Power, sub-GHz RF Transceiver Datasheet*, Rev. 2.1, Dec. 2021.
