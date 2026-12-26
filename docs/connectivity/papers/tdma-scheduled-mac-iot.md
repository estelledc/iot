---
schema_version: '1.0'
id: tdma-scheduled-mac-iot
title: TDMA调度式MAC在工业IoT中的确定性通信
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - wireless-hart-industrial-sensor
tags:
  - TDMA
  - TSCH
  - WirelessHART
  - 6TiSCH
  - MAC
  - 确定性
  - 工业物联网
---
# TDMA调度式MAC在工业IoT中的确定性通信

## 1. 工程痛点：CSMA/CA 竞争式 MAC 在工业高负载与多径干扰下的确定性崩盘

在炼油厂过程仪表监测、配电柜温度巡检与离散制造产线中，工业现场对无线传感网提出两个硬指标：**$> 99.9\%$ 的端到端数据包送达率（PDR）**与**有界可预测的传输延迟**，同时节点靠一节电池需连续运行 $5 \sim 10$ 年。

传统的随机竞争 MAC（如标准 IEEE 802.15.4 非信标 CSMA/CA 或 Wi-Fi DCF）在工业现场暴露出三重结构性缺陷：

1. **高负载下的退避碰撞雪崩**：当车间突发故障触发 80 个传感器同时告警上报时，所有节点挤在同一信道里随机退避抢麦，隐藏终端碰撞率飙升，延迟从几十毫秒膨胀至数秒甚至丢包超时。
2. **固定单信道被多径陷波与工业干扰锁死**：Zigbee 默认长期驻留在单一 $2.4\ \text{GHz}$ 信道上，一旦车间叉车停在链路中间引发局部多径深衰落，或厂区新增 Wi-Fi AP 重叠该频点，整条分支链路将持续丢包。
3. **空闲监听（Idle Listening）烧干电池**：竞争式节点不知道邻居何时发包，必须保持常开监听或频繁醒来扫描，射频接收功耗（$15\text{–}25\ \text{mA}$）成为电池最大黑洞。

**时分多址 + 信道跳频（TSCH: Time-Slotted Channel Hopping）**（标准化为 **IEEE 802.15.4e-2012 / 802.15.4-2020**，并成为 **WirelessHART [IEC 62591]、ISA100.11a [IEC 62734] 与 IETF 6TiSCH [RFC 9030]** 的统一核心底层）用全局同步的二维“时间-频率”调度矩阵彻底终结了竞争冲突与单频衰落。

---

## 2. TSCH 二维时隙帧矩阵、伪随机跳频与保护带时序解剖

### 2.1 二维时隙帧（Slotframe）与无冲突跳频公式

TSCH 将时间切分为等长微时隙（Timeslot，工业标准典型值 $T_{\text{slot}} = \mathbf{10\ \text{ms}}$），全网维护一个单调递增的 5 字节全局绝对时隙号 **ASN（Absolute Slot Number）**；若干时隙循环组成一个时隙帧（如长度 $L_{\text{sf}} = 101$ 个时隙，循环周期 $1.01\ \text{s}$）。每个通信链路被调度器唯一分配一个二维单元 `(slotOffset, channelOffset)`：

```text
channelOffset
  3 | [共享广播 EB] |               |   C --> D     |               | ...
  2 |               |   A --> B     |               |   E --> GW    | ...
  1 |               |               |   B --> GW    |               | ...
  0 |               |   D --> E     |               |   A --> B     | ...
    +---------------+---------------+---------------+---------------+----► slotOffset (每格 10 ms)
         t = 0           t = 1           t = 2           t = 3
  (注意: 同一格内只有分配到的两个节点醒来收发，全网其余节点 100% 深度休眠；不同行因正交频点可并发无冲突！)
```

为了对抗静态多径深衰落与同频 Wi-Fi 干扰，同一个 `(slotOffset, channelOffset)` 单元在**每次循环时都会自动跳到不同的物理射频信道**。实际发射物理信道频率 $f$ 由全局 ASN 与逻辑偏移量取模查表确定：

$$f = F_{\text{hop}}\Bigl[\bigl(\text{ASN} + \text{channelOffset}\bigr) \bmod N_{\text{ch}}\Bigr]$$

其中 $F_{\text{hop}}$ 是长度为 $N_{\text{ch}}$（IEEE 802.15.4 $2.4\ \text{GHz}$ 全频段为 $16$ 个信道，屏蔽 Wi-Fi 重叠信道后常用黑名单子集）的伪随机跳频序列。**关键设计细节**：时隙帧长度 $L_{\text{sf}}$ 必须与可用信道数 $N_{\text{ch}}$ **互质**（如 $L_{\text{sf}} = 101$ 为素数，$\gcd(101, 16) = 1$），从而保证同一条链路每次重传都均匀遍历所有 $16$ 个物理信道，绝不会永远卡死在某个坏频点上！

### 2.2 10 ms 标准 TSCH 微时隙内部精确微秒解剖

```text
|<--------------------------------------- T_slot = 10,000 us --------------------------------------->|
| TxOffset (2120 us) |   最大 127B 数据帧 (4256 us @250kbps)   | RxAckDelay (1000 us) | ACK (352 us) | 余量 |
|                    |                                         |                      |              |      |
|<- RxOffset ->|<- Guard Time (2200 us) ->|                    |<-- RxAckGuard -->|                  |      |
|   (1020 us)  | 提前 1100 us 开 RX 等帧! |                    |                  |                  |      |
```

接收端无法做到与发送端纳秒级绝对零误差同步，因此**接收端必须比发送端标称发射时刻 `TsTxOffset`（$2120\ \mu\text{s}$）提前半个保护带（$\pm T_{\text{guard}}/2$，典型 $\pm 1100\ \mu\text{s}$）打开射频接收机**，直到收到帧头 SFD 才利用该帧到达时刻重新校准本地时钟（基于数据帧的隐式同步 Frame-based Synchronization，或基于 ACK 携带时间偏差字段的 ACK-based Synchronization）。

---

## 3. 不跳步手算算例：晶振漂移 $\pm 30\ \text{ppm}$ 下的保护带 sizing、同步周期与极端低功耗占空比账本

* **硬件与网络约束**：工业传感器采用低成本 $32.768\ \text{kHz}$ 音叉晶振作为休眠时钟，在 $-40\ ^\circ\text{C} \sim +85\ ^\circ\text{C}$ 宽温下最坏相对频偏 $\epsilon = \pm 30\ \text{ppm}$；收发双端晶振反向漂移最坏相对速率为 $2\epsilon = \mathbf{60\ \text{ppm}}$（即每秒钟时钟拉开 $60\ \mu\text{s}$！）。
* 设定 TSCH 时隙保护带半宽 $T_{\text{guard}}/2 = 1100\ \mu\text{s}$（总保护窗 $2200\ \mu\text{s}$），时隙帧长 $L_{\text{sf}} = 101$（周期 $1.01\ \text{s}$），该节点每时隙帧仅分配 $1$ 个发射槽与 $1$ 个接收槽，且每分钟仅产生 $1$ 个传感器数据包；其余 $99$ 个空时隙与无数据的空闲槽全部休眠。
* 射频芯片参数：$I_{\text{rx}} = 18\ \text{mA}$，$I_{\text{tx}} = 22\ \text{mA}$，$I_{\text{sleep}} = 2.0\ \mu\text{A}$。

1. **计算不失步的最大允许免同步间隔（Keep-Alive 周期 $T_{\text{KA, max}}$）**：
    为保证任何时候收发时钟累计偏差不超过安全余量 $T_{\text{drift, max}} = 900\ \mu\text{s}$（在 $1100\ \mu\text{s}$ 保护带半宽内留出 $200\ \mu\text{s}$ 中断抖动余量）：

    $$T_{\text{KA, max}} = \frac{T_{\text{drift, max}}}{2\epsilon} = \frac{900\ \mu\text{s}}{60\ \mu\text{s/s}} = \mathbf{15.0\ \text{秒}}$$

    - **物理警告**：如果该传感器每 $60\ \text{s}$ 才发一次业务包，却没在协议栈配置每 $15\ \text{s}$ 发一次极短 Keep-Alive 同步包，到了第 $19\ \text{s}$ 时两节点时钟差已达 $1140\ \mu\text{s} > 1100\ \mu\text{s}$，**节点会彻底飘出父节点接收窗并脱网断联**！若改用 $\pm 10\ \text{ppm}$ 高稳晶振，Keep-Alive 周期立刻放宽 $3$ 倍至 **$45.0\ \text{s}$**，同步能耗砍掉三分之二！

2. **核算空闲接收槽（Idle Listening）与有效射频占空比**：
    - 在每 $1.01\ \text{s}$ 一次的接收槽中，绝大多数时候父节点并没有发包，但子节点仍必须醒来监听完整个保护窗 $T_{\text{guard}} = 2.2\ \text{ms}$（无 SFD 立刻关射频回睡！），故每周期空闲监听平均电流为：

        $$I_{\text{rx, idle}} = 18\ \text{mA} \times \frac{2.2\ \text{ms}}{1010\ \text{ms}} = \mathbf{39.2\ \mu\text{A}}$$

    - 每 $15\ \text{s}$ 一次 Keep-Alive（发射短帧 $1.2\ \text{ms}$ + 收 ACK $0.5\ \text{ms}$）折算平均电流：

        $$I_{\text{KA}} = \frac{22 \times 1.2 + 18 \times 0.5}{15{,}000} = \frac{35.4}{15{,}000} = \mathbf{2.36\ \mu\text{A}}$$

    - 加上休眠底电流 $2.0\ \mu\text{A}$ 与每分钟 1 次业务发包（约 $1.8\ \mu\text{A}$），全节点射频总平均电流仅：

        $$I_{\text{avg}} = 39.2 + 2.36 + 2.0 + 1.8 = \mathbf{45.36\ \mu\text{A}} \quad (\text{有效射频占空比仅 } 0.25\%！)$$

    - 一节 $2400\ \text{mAh}$ 工业锂亚电池（$85\%$ 可用容量 $2040\ \text{mAh}$）的理论续航时间高达 $\frac{2040\ \text{mAh}}{0.04536\ \text{mA} \times 8760\ \text{h/年}} \approx \mathbf{5.13\ \text{年}}$！且从账本中一眼可见：**$86\%$ 的电量全花在了每 $1.01\ \text{s}$ 醒来 $2.2\ \text{ms}$ 的空保护带监听上**——若将晶振换成 $\pm 10\ \text{ppm}$ 并把保护带收紧到 $1.0\ \text{ms}$、或把时隙帧加长至 $L_{\text{sf}} = 211$，续航可轻松突破 $10$ 年！

---

## 4. 三大工业 TSCH 标准架构横评

| 协议标准 | 调度模式 | 网络层与 IP 支持 | 安全与认证体系 | 典型工业场景 |
| --- | --- | --- | --- | --- |
| **WirelessHART (IEC 62591)** | 强集中式（Network Manager 统一算全网路由与时隙表） | 专用网络层（非原生 IPv6），兼容有线 HART 命令 | AES-128-CCM（独立网络密钥 + 会话密钥） | 炼油、化工、制药过程监控仪表 |
| **ISA100.11a (IEC 62734)** | 集中为主，支持多速率灵活时隙长（$10\text{–}12\ \text{ms}$） | 支持 6LoWPAN / IPv6 头部压缩 | 对称 + 可选非对称公钥入网认证 | 大型石化装置无线传感与网关集成 |
| **IETF 6TiSCH (RFC 9030)** | 分布式按需调度（MSF 最小调度函数 + 6P 邻居协商协议） | **原生标准 IPv6 + 6LoWPAN + RPL** | CoJP (RFC 9031) + OSCORE 轻量端到端安全 | 开放式工业物联网、智能楼宇与学术/开源（Contiki-NG / OpenWSN） |

---

## 5. 真实失效边界与工程踩坑点

1. **新节点冷启动入网时间极长（Joining Latency 陷阱）**：
    刚上电的节点既不知道当前全网 ASN，也不知道同步信标（Enhanced Beacon, EB）此刻跳到了 $16$ 个信道里的哪一个！它只能停在某个随机信道上常开接收机死等，直到全网循环跳频的 EB 恰好撞上它所在的信道。若全网设每 $10\ \text{s}$ 发一次 EB 且遍历 $16$ 信道，最坏入网同步耗时可达 **$160\ \text{秒}$ 以上**，冷启动期间 $18\ \text{mA}$ 常开监听极度耗电！工程上常规定同步信标仅在固定的 $3$ 个专用扫描信道上循环广播，把入网时间压回 $15\ \text{s}$ 以内。
2. **突发流量下的“刚性时隙瓶颈”**：
    TDMA 的确定性是以牺牲突发弹性为代价的。若一条链路每 $1.01\ \text{s}$ 只分了 $1$ 个专用发射槽，当需要给节点做 $200\ \text{KB}$ 固件 OTA 升级（约 $2000$ 帧）时，单靠静态调度需要耗时半个多小时且极易撑爆发端发送队列。现代 6TiSCH 必须启用 **MSF（RFC 9033）动态增删单元格协议**：监测到队列利用率超过阈值时，自动向父节点通过 6P 信令临时加开 $5 \sim 10$ 个突发时隙，升级完毕立即释放回收。
3. **集中式调度器的单点重构迟滞**：
    在 WirelessHART 等强集中式网络中，当现场移动吊车突然阻断某条中继链路时，节点需先上报链路质量报告给远端 Network Manager，再由 Manager 重算全网调度表逐跳下发新时隙——拓扑剧烈移动场景（如高速 AGV）下调度表永远追不上信道变化，因此 TSCH 最适合**拓扑相对静止的工业传感网**，不适合高动态车联网。

---

## 参考文献

1. IEEE Std 802.15.4-2020, *IEEE Standard for Low-Rate Wireless Networks (TSCH Mode)*, IEEE, July 2020.
2. Pascal Thubert (Ed.), *An Architecture for IPv6 over the Time-Slotted Channel Hopping Mode of IEEE 802.15.4 (6TiSCH)*, IETF RFC 9030, May 2021.
3. Tengfei Chang, Mališa Vučinić, Xavier Vilajosana, Simon Duquennoy, and Diego Dujovne, *6TiSCH Minimal Scheduling Function (MSF)*, IETF RFC 9033, May 2021.
4. IEC 62591:2016, *Industrial Networks — Wireless Communication Network and Communication Profiles — WirelessHART*, International Electrotechnical Commission, 2016.
5. Thomas Watteyne, Ankur Mehta, and Kris Pister, "Reliability Through Frequency Diversity: Why Channel Hopping Makes Sense," in *Proc. ACM PE-WASUN*, Oct. 2009, pp. 116–123.
