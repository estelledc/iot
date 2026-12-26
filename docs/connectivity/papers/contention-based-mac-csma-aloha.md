---
schema_version: '1.0'
id: contention-based-mac-csma-aloha
title: 竞争式MAC协议CSMA/ALOHA在IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites: UNKNOWN
tags:
  - CSMA
  - ALOHA
  - MAC协议
  - LoRaWAN
  - IEEE-802.15.4
  - 碰撞
  - 隐藏终端
---
# 竞争式MAC协议CSMA/ALOHA在IoT中的应用

当成百上千台电池供电的无线传感器共享同一段免授权频谱（如 $868/915\text{ MHz}$ 或 $2.4\text{ GHz}$）向网关上报突发事件时，谁先用信道、谁后用信道？如果引入基站集中排班（TDMA 调度式 MAC），全网节点必须周期性开机监听同步信标来校准时钟漂移，对于每天只发两包数据的水表或烟感而言，花在“对表等排班”上的电量比真正发数据的电量还高出几十倍。

**竞争式介质访问控制（Contention-based MAC）** 放弃了全局预排班，允许节点在有数据时按分布式规则自行接入，核心分支为 **ALOHA 族（盲发 + 撞车重传）** 与 **CSMA/CA 族（先听后发 + 随机退避）**。要判断哪一种机制在你的网络规模下会引发拥塞雪崩，必须算清两者的泊松碰撞脆弱窗口、信道吞吐极值公式、载波侦听在底噪以下的物理失灵边界，以及隐藏终端下的帧长盈亏平衡点。

---

## 1. 纯 ALOHA 与时隙 ALOHA：脆弱时间窗与吞吐率极值推导

### 1.1 泊松到达下的碰撞概率与吞吐方程

设单包固定空口发射持续时长为 $T_p$（秒），全网所有节点（含新生成帧与碰撞重传帧）合成的信道尝试到达过程服从速率为 $\lambda$（包/秒）的齐次泊松过程。定义**归一化信道尝试负载（Offered Load）** $G = \lambda T_p$（即单包时长 $T_p$ 内全网平均尝试发送的包数），**归一化有效吞吐率（Throughput）** $S$ 为单包时长内成功无碰撞送达的平均包数：

$$S = G \cdot P_{\text{succ}}$$

泊松过程中，任意长度为 $\Delta t$ 的脆弱时间窗（Vulnerable Period）内出现 $k$ 次其他发送事件的概率为 $P(k) = \frac{(\lambda \Delta t)^k e^{-\lambda \Delta t}}{k!}$。只要脆弱窗内**零个其他包落入**（$k=0$），当前包即免于碰撞：

```text
1) 纯 ALOHA 脆弱窗口 (任意时刻发包，前后各 1 个包长重叠即撞毁 -> Δt = 2 T_p):
        ├─── 前车尾撞 ───┤               ├─── 追尾后车 ───┤
        [   干扰包 A    ]               [   干扰包 B    ]
                   [==== 目标帧 T_p ====]
        |<----------- 脆弱窗口 2*T_p ----------->|
        t0 - T_p       t0             t0 + T_p   t0 + 2T_p

2) 时隙 ALOHA 脆弱窗口 (强制对齐时隙边界才准发包 -> Δt = T_p):
        |   时隙 n-1    |==== 目标帧 T_p ====|   时隙 n+1    |
                        |<-- 脆弱窗口 T_p -->|
```

1. **纯 ALOHA（Pure ALOHA，无时钟同步）**：
    假设目标帧在 $t_0$ 时刻起发、$t_0 + T_p$ 结束。任何在 $(t_0 - T_p,\, t_0 + T_p)$ 开区间内起发的其他帧都会与目标帧发生部分或完全重叠，故脆弱时间窗为 $\Delta t = 2 T_p$。无碰撞成功概率 $P_{\text{succ}} = P(k=0 \mid \Delta t = 2T_p) = e^{-2\lambda T_p} = e^{-2G}$，因此吞吐方程为：

    $$S_{\text{Pure}} = G e^{-2G}$$

    对 $G$ 求导并令其为零：$\frac{dS}{dG} = (1 - 2G)e^{-2G} = 0 \implies G^* = 0.5$，代入得理论最大信道利用率：

    $$S_{\max,\text{Pure}} = 0.5 \cdot e^{-1} = \frac{1}{2e} \approx \mathbf{0.1839\ (18.4\%)}$$

2. **时隙 ALOHA（Slotted ALOHA，全网对齐长度为 $T_p$ 的离散时隙）**：
    所有节点只能在时隙起点点火发射，彻底消灭了“擦边半包相撞”，脆弱时间窗直接减半为 $\Delta t = T_p$。成功概率升至 $P_{\text{succ}} = e^{-G}$，吞吐方程为：

    $$S_{\text{Slotted}} = G e^{-G}$$

    求导 $\frac{dS}{dG} = (1 - G)e^{-G} = 0 \implies G^* = 1.0$，最大信道利用率翻倍：

    $$S_{\max,\text{Slotted}} = 1.0 \cdot e^{-1} = \frac{1}{e} \approx \mathbf{0.3679\ (36.8\%)}$$

### 1.2 为什么 LoRaWAN 上行宁用纯 ALOHA 也不用 CSMA？

既然纯 ALOHA 峰值利用率只有 $18.4\%$，为什么 LoRaWAN Class A 依然用它？这里有两条硬核物理原因：
- **噪底以下扩频信号使能量检测（ED-CCA）彻底失明**：LoRa SF12 信号在接收端信噪比低至 $\text{SNR} = -20\text{ dB}$（低于环境热噪声底 $100$ 倍！）仍能靠解扩 FFT 正常译码。发送前开射频测信道总能量（ED-CCA），根本分不清空气里是只有热噪声还是已经有 $3$ 台远端 SF12 节点正在发包；而虽然 Semtech 芯片提供针对特定 SF 前导码/符号的信道活动检测（CAD），但不同节点分布在不同距离与 $6$ 种准正交 SF（SF7~SF12）上，“我在这头听见同频忙”并不等于“几公里外的网关处会发生破坏性碰撞”。
- **免同步超低睡眠功耗**：纯 ALOHA 允许水表 $99.999\%$ 的时间彻底切断射频和主时钟，醒来即发，省去了维持全网微秒/毫秒时隙同步的周期性下行监听能耗。

---

## 2. CSMA/CA 状态机与吞吐建模：把脆弱窗压缩到“传播+检测时延”

在短距无线网（IEEE 802.15.4 Zigbee/Thread、IEEE 802.11 Wi-Fi）中，调制信号均高于噪底 $+4\sim +25\text{ dB}$，且节点间距在百米内，发送前先听信道（**空闲信道评估 CCA**）变得高度可靠。

### 2.1 为何脆弱窗口缩小能大幅抬升吞吐极限？

在理想非坚持 CSMA 中，设信号在空间传播与接收机完成能量积分判定的总盲区时长为 $\tau$（例如短距 $30\text{ m}$ 传播 $0.1\,\mu\text{s}$ + 802.11 物理层 CCA 检测 $4\,\mu\text{s} \implies \tau \approx 4.1\,\mu\text{s}$，远小于毫秒级帧长 $T_p$）。只有当节点 B 在节点 A 刚发包后的 $\tau$ 盲区内也恰好侦听信道，B 才会误判空闲而撞车。定义归一化传播检测时延 $a = \frac{\tau}{T_p} \ll 1$，Kleinrock-Tobagi 经典非坚持 CSMA 吞吐方程为：

$$S_{\text{CSMA}} = \frac{G e^{-a G}}{G(1 + 2a) + e^{-a G}}$$

当 $a = 0.01$（如包长 $T_p = 1\text{ ms}$，检测盲区 $\tau = 10\,\mu\text{s}$）时，在 $G = 5$ 处信道峰值利用率直接飙升至 **$S \approx 0.815\ (81.5\%)$**，远超纯 ALOHA 的 $18.4\%$！但因为有线以太网（CSMA/CD）的“边发边听碰撞即停”在无线单天线半双工射频上无法实现（自身 $+10\text{ dBm}$ 发射信号比 $-80\text{ dBm}$ 远端碰撞信号强 $90\text{ dB}$，彻底淹没接收链路），无线网必须改用 **CSMA/CA（碰撞避免）**：一旦听到信道忙或刚结束上一帧，强制各自抽取随机退避槽数倒计时，错开同时抢发的碰撞。

### 2.2 IEEE 802.15.4 非时隙 CSMA/CA 精确参数与状态流转

以低功耗传感器网最常用的 **IEEE 802.15.4（$2.4\text{ GHz}$ O-QPSK，$250\text{ kbps}$，符号速率 $62.5\text{ ksym/s}$，单符号 $16\,\mu\text{s}$）** 为例，一个基本退避周期 `aUnitBackoffPeriod` 固定为 $20\text{ symbols} = \mathbf{320\,\mu\text{s}}$，单次 CCA 侦听时长固定为 $8\text{ symbols} = \mathbf{128\,\mu\text{s}}$（支持 Mode 1 纯能量门限 ED、Mode 2 802.15.4 扩频调制特征识别、Mode 3 两者与/或逻辑）：

```text
初始化: NB = 0 (退避次数), BE = macMinBE (默认 3)
   │
   ▼
随机抽整数 k ∈ [0, 2^BE - 1]，静默等待 k × 320 μs
   │
   ▼
开启射频 RX 执行 128 μs CCA 侦听 ──(信道空闲!)──► 立即切 TX (Turnaround ≤ 192 μs) 发射数据帧
   │ (信道忙!)
   ▼
NB = NB + 1,  BE = min(BE + 1, macMaxBE=5)
   │
   ├── 若 NB ≤ macMaxCSMABackoffs (默认 4) ──► 回到上方重新随机退避
   └── 若 NB > 4 ──────────────────────────► 向上层报 CHANNEL_ACCESS_FAILURE 丢弃/稍后重试
```

当 `BE` 从 `3` 递增到 `5` 时，随机窗口从 $[0, 7]$（最长 $2.24\text{ ms}$）指数扩张到 $[0, 31]$（最长 $9.92\text{ ms}$）；而在 Wi-Fi DCF（Bianchi 二维马尔可夫链模型）中，退避计数器更会在听到其他帧传输时**冻结挂起（Freeze）**，待信道空闲满 `DIFS` 后再继续倒数，保障先排队的节点不被饿死。

---

## 3. 不跳步手算算例：LoRaWAN 1000 节点容量 vs RTS/CTS 短包盈亏点

### 算例 A：单网关 1000 台 LoRa 传感器的纯 ALOHA 碰撞率核算

某园区部署 $N = 1000$ 台水浸/温湿度传感器，单网关开启 EU868 标准的 $C = 8$ 个 $125\text{ kHz}$ 上行信道。假设所有节点处于地下车库较深位置，统一使用 **SF10**，单帧空口时长 $T_p = 0.371\text{ s}$（对应 $20\text{ B}$ 载荷），每台传感器每 $T_{\text{rep}} = 600\text{ s}$（$10\text{ min}$）随机异步上报 $1$ 包（每节点速率 $\lambda_i = 1/600\text{ pkt/s}$）：
1. **单信道归一化尝试负载 $G_{\text{ch}}$**：
    $1000$ 台节点随机均摊在 $8$ 个频点上，每个频点承载 $N_{\text{ch}} = 125$ 台节点：

    $$G_{\text{ch}} = N_{\text{ch}} \cdot \lambda_i \cdot T_p = 125 \times \frac{1}{600\text{ s}} \times 0.371\text{ s} \approx \mathbf{0.0773}$$

2. **纯 ALOHA 同频碰撞丢包率**：

    $$P_{\text{coll}} = 1 - e^{-2 G_{\text{ch}}} = 1 - e^{-2 \times 0.0773} = 1 - e^{-0.1546} \approx \mathbf{14.3\%}$$

    可以看到，虽然总尝试负载 $G_{\text{ch}} = 0.0773$ 看似只有信道的 $7.7\%$，但因为纯 ALOHA 的双倍脆弱窗（$2G$），**无确认单次发包已有 $14.3\%$ 撞毁丢失**！
3. **如果传感器检测到水浸告警，同时缩短至每 $60\text{ s}$ 上报 1 包，且开启未加抖动的失败重传（最多 3 次）**：
    初始负载涨 $10$ 倍至 $G_0 = 0.773$（已跨过纯 ALOHA 极值拐点 $G^*=0.5$！），首次碰撞率飙升至 $1 - e^{-1.546} = 78.7\%$；大量碰撞触发重传使真实合成负载 $G \to 2.3$，此时有效吞吐跌至 $S = 2.3 e^{-4.6} = \mathbf{0.023\ (2.3\%)}$，99% 的发射电量全部烧在同频互撞里——这就是竞争式 MAC 最致命的**重传正反馈相变崩溃**。

### 算例 B：隐藏终端下 RTS/CTS 握手的载荷盈亏平衡长度

在 Wi-Fi（或自研 Sub-GHz CSMA 网）中，节点 A 与节点 C 分列 AP 东西两侧各 $80\text{ m}$ 隔墙处，A 与 C 彼此听不见（**隐藏终端**），CSMA 退化回脆弱窗为 $2T_p$ 的纯 ALOHA。启用 `RTS`（$20\text{ B}$）/ `CTS`（$14\text{ B}$）四次握手可把碰撞死锁限制在极短的 `RTS` 帧上，但在每次发数据前平白增加了 `RTS + SIFS + CTS + SIFS` 的固定开销。

设基础控制速率为 $1\text{ Mbps}$（含 PHY 前导码后，发一帧 `RTS` 耗 $T_{\text{RTS}} = 352\,\mu\text{s}$，`CTS` 耗 $T_{\text{CTS}} = 304\,\mu\text{s}$，两次 `SIFS` 共 $20\,\mu\text{s}$，总握手固定开销 $T_{\text{oh}} = \mathbf{676\,\mu\text{s}}$）。设隐藏终端并发碰撞概率为 $p_c = 20\%$：
- **不开 RTS/CTS**：一旦数据帧（总空口时长 $T_{\text{DATA}}$）撞车，整帧 $T_{\text{DATA}}$ 白费，每次碰撞期望损失时间为 $\frac{p_c}{1-p_c} T_{\text{DATA}} = 0.25\, T_{\text{DATA}}$；
- **开启 RTS/CTS**：只可能在发 `RTS` 时撞车，额外总时间代价约为 $T_{\text{oh}} + 0.25\, T_{\text{RTS}} = 676 + 88 = \mathbf{764\,\mu\text{s}}$。
令两者相等：$0.25\, T_{\text{DATA}} = 764\,\mu\text{s} \implies T_{\text{DATA}} = \mathbf{3056\,\mu\text{s}}$！
在 $24\text{ Mbps}$ 数据速率下，$3056\,\mu\text{s}$（扣除 PHY 头与 ACK 后）对应约 **$8500\text{ B}$**（即便在 $2\text{ Mbps}$ 低速率下也对应 **$710\text{ B}$**）。结论一针见血：**对于典型载荷仅 $32 \sim 128\text{ B}$ 的 IoT 传感小包，开启 RTS/CTS 花在预约握手上的时间和电量比直接撞车重传整包还要贵得多**！这正是 IEEE 802.15.4 彻底砍掉 RTS/CTS、而企业 Wi-Fi 默认将 `RTS Threshold` 设为 $2347\text{ B}$（关闭短包 RTS）的数学根源。

---

## 4. 真实失效边界与工程避坑策略

1. **停电恢复 / 整点定时引发的“同步海啸（Thundering Herd）”**：
    无数固件新手在代码里写 `if (rtc_minute == 0) send_report();` 或上电后 `delay(1000); join_network();`。当整栋大楼市电闪断恢复、或全城表计在零点整同时醒来时，原本日均 $G = 0.001$ 的超稀疏网络在那一秒钟内瞬时负载 $G \to 500$，不管是 ALOHA 还是只有 $32$ 个退避槽的 802.15.4 CSMA/CA 都会 100% 撞死。**工程铁律**：任何周期上报与重传回退必须在固件层叠加基于硬件唯一 UID / TRNG 种子的宽均匀随机抖动（Jitter，如 $\pm 15\text{ min}$ 或指数退避随机盐）。
2. **捕获效应（Capture Effect）导致的边缘远节点永久饥饿**：
    真实接收机并非“两包重叠必双亡”：在 LoRa CSS 中只要强信号比同 SF 弱信号高出 $\ge 6\text{ dB}$（FSK/O-QPSK 约 $6\sim 10\text{ dB}$），网关就能锁住强信号并成功解调，这使全网总吞吐率高于经典 $1/(2e)$。但硬币的背面是**残酷的远近不公平**：距离网关 $50\text{ m}$ 的节点信号 $-65\text{ dBm}$ 每次撞车都赢，距离 $3\text{ km}$ 的边缘节点 $-118\text{ dBm}$ 每次都当垫背，必须启用上行功率控制与 ADR 把近端节点发射功率压低、把 SF 降到 SF7（缩短 $T_p$ 二十倍）腾出空口。
3. **跨协议异构干扰下的“暴露终端与非对称失聪”**：
    2.4 GHz 车间里，大功率 Wi-Fi AP（$+20\text{ dBm}$，$20\text{ MHz}$）持续刷视频流量时，旁边 $0\text{ dBm}$ 的 Zigbee 传感器（802.15.4 CCA Mode 1 能量门限约 $-75\text{ dBm}$）会连续 $5$ 次退避都测到信道高能，直接报 `CHANNEL_ACCESS_FAILURE` 丢包；而 Wi-Fi 网卡由于带宽宽 $10$ 倍且解调门限更高，对微弱的 Zigbee 帧往往视而不见、直接碾压发射。高干扰现场必须将 802.15.4 锁定在 Wi-Fi 1/6/11 信道之间的保护缝隙（即 Zigbee Channel 15、20、25、26）或升级至带跳频时隙调度的 **IEEE 802.15.4e TSCH**。

## 参考文献

[1] N. Abramson, "THE ALOHA SYSTEM: Another alternative for computer communications," in *Proc. Fall Joint Computer Conf. (AFIPS)*, vol. 37, Houston, TX, USA, Nov. 1970, pp. 281–285.
[2] L. G. Roberts, "ALOHA packet system with and without slots and capture," *ACM SIGCOMM Computer Communication Review*, vol. 5, no. 2, pp. 28–42, Apr. 1975.
[3] L. Kleinrock and F. A. Tobagi, "Packet switching in radio channels: Part I—Carrier sense multiple-access modes and their throughput-delay characteristics," *IEEE Transactions on Communications*, vol. 23, no. 12, pp. 1400–1416, Dec. 1975.
[4] G. Bianchi, "Performance analysis of the IEEE 802.11 distributed coordination function," *IEEE Journal on Selected Areas in Communications*, vol. 18, no. 3, pp. 535–547, Mar. 2000.
[5] IEEE Standard for Low-Rate Wireless Networks, *IEEE Std 802.15.4-2020*, July 2020.
[6] M. C. Bor, U. Roedig, T. Voigt, and J. M. Alonso, "Do LoRa low-power wide-area networks scale?" in *Proc. ACM MSWiM*, Malta, Nov. 2016, pp. 59–67.
[7] F. Adelantado, X. Vilajosana, P. Tuset-Peiro, B. Martinez, J. Melia-Segui, and T. Watteyne, "Understanding the limits of LoRaWAN," *IEEE Communications Magazine*, vol. 55, no. 9, pp. 34–40, Sept. 2017.
