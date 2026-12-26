---
schema_version: '1.0'
id: duty-cycle-mac-protocol-iot
title: 占空比MAC协议在IoT低功耗通信中的设计
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - contention-based-mac-csma-aloha
  - iot-connectivity-energy-efficiency
tags:
- 占空比
- MAC
- ContikiMAC
- B-MAC
- S-MAC
- LPL
- 低功耗
---

# 占空比MAC协议在IoT低功耗通信中的设计

## 1. 电池无线节点的头号杀手：不是发包，而是“空闲监听”

在 IEEE 802.15.4 或 Sub-GHz 无线传感器节点上，射频接收机处于监听状态（Idle Listening）时消耗的电流几乎与发射数据时一样大（典型值均为 $10\text{–}20\text{ mA}$），而 MCU 深度休眠电流仅 $1\text{–}5\ \mu\text{A}$——两者相差近 **4 个数量级**。

假设一个环境温湿度节点使用 $2000\text{ mAh}$ 电池，哪怕全天 1 个包都不发，只要射频一直开着监听信道等待可能到来的控制指令（100% 占空比），电池也会在：

$$
T_{\text{always-on}} = \frac{2000\text{ mAh}}{15\text{ mA}} \approx 133\text{ 小时} \approx 5.5\text{ 天}
$$

内彻底耗尽。要让同一节电池支撑数年，MAC 层必须采用**占空比（Duty Cycling / RDC, Radio Duty Cycling）**机制：让射频 $99\%$ 以上的时间彻底断电休眠，只在极短的时间窗口内睁眼检查信道。由此引出核心工程难题：**发送方和接收方都在睡觉，怎么保证发包时对方刚好醒着？**

---

## 2. 三大技术路线：同步周期 vs 异步低功耗监听（LPL）

无线传感器网络占空比 MAC 的演进分为同步与异步两大流派：

| 协议代表 | 机制类别 | 核心唤醒方式 | 优点 | 核心痛点 |
| :--- | :--- | :--- | :--- | :--- |
| **S-MAC** (Ye et al., 2002) | 同步占空比 | 邻居交换 `SYNC` 帧对齐公共活跃/休眠周期 | 无需长前导码，多播广播方便 | 全网时间同步开销大；跨虚拟簇边界节点需维护两套作息表，功耗翻倍 |
| **B-MAC** (Polastre et al., 2004) | 异步 LPL（长前导码） | 接收方每隔 $T_i$ 醒来测一次 CCA；发送方发送比 $T_i$ 更长的物理前导码唤醒对方 | **彻底无需时钟同步**，实现极简 | 每次发包都要占用信道长达整个 $T_i$，高负载下碰撞严重且发送功耗高 |
| **ContikiMAC** (Dunkels, 2011) | 异步短包频闪 + 2-CCA | 发送方连续重发完整短数据包（Strobe）直至收到链路层 ACK；接收方靠极快 **双次 CCA** 检测 | 无需同步、兼容标准 802.15.4 硬件帧格式、静态监听占空比压至 **$< 1\%$** | 对极短小包必须补零填充，且强同频 Wi-Fi 干扰易触发虚假唤醒 |

---

## 3. ContikiMAC 核心时序与双次 CCA 几何约束

ContikiMAC 是目前 6LoWPAN/IEEE 802.15.4 嵌入式协议栈中最具代表性的异步占空比 MAC。它的精妙之处在于**精确卡死了发送端重发间隔与接收端两次信道空闲评估（CCA）的时间不等式**，确保接收端绝不会恰好落进两个数据包之间的缝隙里而漏收：

```text
发送端（循环重发同一完整数据帧，直至收到接收端回复的 802.15.4 硬件 ACK）:
  |<-- t_c -->|<-t_i->|<-- t_c -->|<-t_i->|<-- t_c -->|
  [  Data Pkt ]       [  Data Pkt ]       [  Data Pkt ]   (收到 ACK 立即停发!)
                                                ▲
接收端（每隔周期 T_wake 醒来一次，执行两次极短 CCA，间距 t_c）:
  Sleep ──[CCA1]──[CCA2]── Sleep ... ──[CCA1 检测到能量!]──[保持 RX 收完完整包]──[发 ACK]
          |<-t_r->|
```

为了在数学上 100% 保证“只要发送端在频闪重发，接收端的一次唤醒双 CCA 必至少命中一次数据包”，ContikiMAC（Dunkels, 2011）强制满足三条严格时序约束（以 2.4 GHz 250 kbps IEEE 802.15.4 为例）：

1. **包间隔约束 $t_i$**：连续两次重发同一数据包之间的静默间隔 $t_i$，必须**大于**接收端返回硬件 ACK 所需的最长时间（典型 $t_i \approx 0.40\text{ ms}$），以便发送端在间隔内监听 ACK 并立即停发，同时又要尽量短；
2. **双次 CCA 间距约束 $t_r$**：接收端两次 CCA 检测之间的间隔 $t_r$ 必须**大于**包间隔 $t_i$（典型 $t_r \approx 0.50\text{ ms} > 0.40\text{ ms}$）。这样即使 CCA1 不巧刚好落在两个数据包的空隙 $t_i$ 中，CCA2 也必然落在下一个数据包上；
3. **最短包长约束 $t_s$**：任何发送的数据包空中时长 $t_s$ 必须**大于** $t_r + t_i$（更严格地说 $t_s > t_r + 2 t_{\text{cca}}$，ContikiMAC 要求最短空中时长 $\ge 0.884\text{ ms}$，约对应至少 28 字节物理帧，不足则自动填充零字节），防止两次 CCA 恰好夹在极短数据包的左右两侧。

此外，ContikiMAC 还引入了**相位锁定（Phase-Lock）**优化：发送端记录某邻居上次回复 ACK 的时间戳，下次再给该邻居发包时，提前推算对方下一次醒来的时刻，等到对方快醒前几毫秒再开始频闪，把发送端平均重发时长从 $T_{\text{wake}}/2$ 压缩到仅 1–2 个包。

---

## 4. 定量算例：ContikiMAC 8 Hz 监听占空比与平均电流计算

某 2.4 GHz IEEE 802.15.4 无线传感节点（如 CC2538 / nRF52840）运行 ContikiMAC，参数如下：
- 信道检查频率 $f_{\text{wake}} = 8\text{ Hz}$，即唤醒周期 $T_{\text{wake}} = 125\text{ ms}$；
- 每次醒来执行双次 CCA（含晶振起振、射频稳定与两次 $128\ \mu\text{s}$ CCA 采样），射频开启总时长 $T_{\text{on}} = 0.80\text{ ms}$；
- 射频接收电流 $I_{\text{rx}} = 15\text{ mA}$，深度休眠电流 $I_{\text{sleep}} = 3\ \mu\text{A}$；
- 业务流量：每 60 秒主动发送 1 个短包（开启相位锁定后平均每次发包射频开启 $5\text{ ms}$，发射电流 $I_{\text{tx}} = 18\text{ mA}$）。

### 第一步：计算静态监听占空比 $D_{\text{idle}}$

$$
D_{\text{idle}} = \frac{T_{\text{on}}}{T_{\text{wake}}} = \frac{0.80\text{ ms}}{125\text{ ms}} = 0.64\%
$$

### 第二步：计算总平均电流 $I_{\text{avg}}$
1. **周期监听贡献**：

    $$
    I_{\text{listen}} = I_{\text{rx}} \cdot D_{\text{idle}} = 15\text{ mA} \times 0.0064 = 96.0\ \mu\text{A}
    $$

2. **业务发射贡献**（每 $60{,}000\text{ ms}$ 发射 $5\text{ ms}$）：

    $$
    I_{\text{tx\_avg}} = 18\text{ mA} \times \frac{5\text{ ms}}{60{,}000\text{ ms}} = 1.5\ \mu\text{A}
    $$

3. **休眠底电流贡献**：

    $$
    I_{\text{sleep\_avg}} \approx 3.0\ \mu\text{A} \times (1 - 0.0064) \approx 2.98\ \mu\text{A}
    $$

4. **合计平均电流**：

    $$
    I_{\text{avg}} = 96.0 + 1.5 + 2.98 \approx 100.5\ \mu\text{A}
    $$

### 第三步：电池寿命对比（$2000\text{ mAh}$ 电池，按 $80\%$ 有效容量 $1600\text{ mAh}$ 计）

$$
T_{\text{life}} = \frac{1600\text{ mAh}}{0.1005\text{ mA}} \approx 15{,}920\text{ 小时} \approx 1.82\text{ 年}
$$

相比常开监听的 5.5 天，续航提升了 **120 倍**；如果把检查频率降至 $2\text{ Hz}$（$T_{\text{wake}} = 500\text{ ms}$，单跳最大等待时延放宽至 0.5 秒），监听均流降至 $24\ \mu\text{A}$，理论续航可超过 6 年。

---

## 5. 失效边界与工程代价

1. **Wi-Fi 同频干扰引发的“虚假唤醒（False Wake-up）”**：基于能量检测（ED-CCA）的异步 MAC 只要检测到信道底噪超过阈值（如 $-77\text{ dBm}$），就会以为有邻居在发包而强行保持接收机开启等待收包，直到超时。在办公楼 2.4 GHz 强 Wi-Fi 环境下，虚假唤醒可能使 ContikiMAC 的实际占空比从 $0.6\%$ 飙升至 $15\%\text{–}30\%$，电池电量雪崩。工程对策是改用带前导码相关性检测的 CCA 或切换至基于跳频时隙的 **IEEE 802.15.4e TSCH**。
2. **广播风暴的能源灾难**：单播发包收到接收端 ACK 后立刻停止频闪（平均仅需 $T_{\text{wake}}/2$）；而**广播包（如 RPL DIO 路由通告）没有 ACK**，发送端必须强制持续频闪满整个 $T_{\text{wake}}$ 周期，且所有邻居醒来后都要被迫听完。因此占空比网络必须用 Trickle 算法严格抑制路由广播频率。
3. **多跳端到端时延累加**：在非同步占空比网络中，每经过 1 跳平均引入 $T_{\text{wake}}/2$ 的等待时延；一条 6 跳路径在 $T_{\text{wake}} = 500\text{ ms}$ 下平均端到端时延高达 $1.5\text{ s}$，无法用于实时闭环控制。

---

## 6. 参考资料

- W. Ye, J. Heidemann, and D. Estrin, "An Energy-Efficient MAC Protocol for Wireless Sensor Networks," *Proc. IEEE INFOCOM*, pp. 1567–1576, 2002 (S-MAC 原始论文).
- J. Polastre, J. Hill, and D. Culler, "Versatile Low Power Media Access for Wireless Sensor Networks," *Proc. 2nd ACM SenSys*, pp. 95–107, 2004 (B-MAC 与 LPL 原始论文).
- A. Dunkels, *The ContikiMAC Radio Duty Cycling Protocol*, SICS Technical Report T2011:13, Swedish Institute of Computer Science, Dec. 2011.
- IEEE Std 802.15.4-2020, *IEEE Standard for Low-Rate Wireless Networks* (含 TSCH 确定性跳频占空比 MAC 规范).
