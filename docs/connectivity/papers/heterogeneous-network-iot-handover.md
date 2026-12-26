---
schema_version: '1.0'
id: heterogeneous-network-iot-handover
title: 异构网络IoT设备切换与连接选择
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - hybrid-connectivity-multi-protocol
  - cellular-iot-evolution-2g-5g
tags:
  - 异构网络
  - HetNet
  - 垂直切换
  - MADM
  - TOPSIS
  - 网络选择
  - ABC
---
# 异构网络IoT设备切换与连接选择

一台部署在港口集装箱或跨国冷链卡车上的多模追踪终端，往往同时集成了 **Wi-Fi（园区/仓库高速免流量）、LTE-M/Cat.1 bis（广域蜂窝）与 LEO 卫星 NTN（远洋无人区）**。当车辆驶出码头大门、进入地下隧道再驶上高速公路时，如果采用简单的“哪个信号强（RSSI 高）就切哪个”单指标策略，终端会在厂区门口 Wi-Fi 与蜂窝边缘反复触发**乒乓切换（Ping-Pong Handover）**：每切一次就重新执行 TLS 握手、MQTT 建连与 IP 变更，短短十分钟内不仅丢掉几十帧关键冷链报警，更把射频功耗拉高 $3 \sim 5$ 倍。

在**异构网络（Heterogeneous Network, HetNet）** 中，跨不同物理层制式的**垂直切换（Vertical Handover, VHO）** 与同制式基站间的水平切换（Horizontal Handover）有本质区别：不同接入网的接收电平量纲、带宽、资费、能耗与时延完全不可直接比大小，必须依靠**多属性决策（MADM，如 TOPSIS）**、**带迟滞时间窗（TTT + Hysteresis）的状态机防抖**以及**传输层连接迁移（MPTCP / QUIC Connection ID）** 协同完成。

---

## 1. 水平切换 vs 垂直切换的核心状态机与防抖约束

```text
多模终端垂直切换三阶段流水线:
[1. 信息采集] ──► 周期采样各接口: RSSI/RSRP, 往返时延 RTT, 资费单价 C, 功耗 P_tx, 剩余电量 B
      │
      ▼
[2. MADM/TOPSIS 综合打分] ──► 计算候选网相对贴近度 S_i ∈ [0, 1]
      │
      ▼ [防乒乓双门禁: S_target - S_curr > ΔH (迟滞阈值) 且持续满足时长 ≥ TTT (Time-to-Trigger)]
[3. 切换执行 (Make-Before-Break)] ──► 先在目标网建立 IP/DTLS/QUIC 路径 ──► 平滑迁移业务流 ──► 关断旧射频!
```

### 1.1 为什么“先断后连”在异构 IoT 上代价惨重？
- **Break-Before-Make（先断后连）**：常见于单射频或省电模式，终端先拆掉 Wi-Fi 连接再上电搜网注册蜂窝，期间蜂窝附着 + DNS + TLS 1.3 握手耗时 **$3 \sim 12\text{ s}$**，实时车联网与工业遥控直接断流；
- **Make-Before-Break（先连后断）**：当检测到当前主链路 RSRP 跌破预警门限（如 Wi-Fi $<-78\text{ dBm}$）时，提前唤醒蜂窝模组完成附着并利用 **QUIC 0-RTT Connection Migration（基于 Connection ID 而非 4 元组 IP:Port 绑定会话）** 或 **MPTCP** 无缝切换底层路径，业务中断窗口可压至 **$< 150\text{ ms}$**！

### 1.2 防乒乓效应的迟滞门限与驻留时间约束
设当前服务网络 $c$ 的综合效用得分为 $S_c(t)$，候选网络 $j$ 的得分为 $S_j(t)$。仅当同时满足：

$$S_j(t) - S_c(t) \ge \Delta H \qquad \forall t \in [t_0,\; t_0 + T_{\text{TTT}}]$$

才触发垂直切换，其中 $\Delta H > 0$ 为迟滞余量（如 $0.12$ 分或射频 $4\sim 6\text{ dB}$），$T_{\text{TTT}}$ 为触发保持时间（高速车载取 $2\sim 5\text{ s}$，静态/低速资产取 $15\sim 30\text{ s}$）。

---

## 2. 多属性决策数学模型：TOPSIS 归一化与不跳步手算算例

**TOPSIS（逼近理想解排序法）** 通过衡量每个候选网络到“正理想解 $A^+$（所有指标最优）”与“负理想解 $A^-$（所有指标最差）”的加权欧氏距离，把异构量纲（$\text{Mbps}$、$\text{ms}$、$\text{mW}$、$\text{USD/MB}$）统一映射到 $[0, 1]$ 得分。

### 2.1 TOPSIS 四步数学公式
设有 $m$ 个候选网络、$n$ 个评价属性，构成原始决策矩阵 $\mathbf{X} = [x_{ij}]_{m\times n}$，属性权重满足 $\sum_{j=1}^n w_j = 1$：
1. **向量归一化消除量纲**：$r_{ij} = \frac{x_{ij}}{\sqrt{\sum_{k=1}^m x_{kj}^2}}$；
2. **加权规范矩阵**：$v_{ij} = w_j \cdot r_{ij}$；
3. **确定正理想解 $A^+ = \{v_1^+, \dots, v_n^+\}$ 与负理想解 $A^- = \{v_1^-, \dots, v_n^-\}$**：效益型指标（如可用带宽，越大越好）取 $\max_i v_{ij}$ 为 $v_j^+$；成本型指标（如时延、发射功耗、流量资费，越小越好）取 $\min_i v_{ij}$ 为 $v_j^+$；
4. **欧氏距离与相对贴近度得分**：

    $$D_i^+ = \sqrt{\sum_{j=1}^{n} (v_{ij} - v_j^+)^2}, \qquad D_i^- = \sqrt{\sum_{j=1}^{n} (v_{ij} - v_j^-)^2}, \qquad S_i = \frac{D_i^-}{D_i^+ + D_i^-} \in [0, 1]$$

### 2.2 手算算例：港口冷链车驶出仓库时的三网选优

冷链车此刻同时扫到 3 张可用网，业务需求权重侧重**低功耗与低资费**：效益型指标 $j=1$（可用带宽 $B$，$w_1=0.20$），成本型指标 $j=2$（单向时延 $L$，$w_2=0.20$）、$j=3$（平均通信功耗 $P$，$w_3=0.30$）、$j=4$（流量资费 $C$，$w_4=0.30$）。原始实测矩阵 $\mathbf{X}$ 如下：

| 候选网络 | 可用带宽 $B$ ($\text{Mbps}$, 效益, $w=0.2$) | 端到端时延 $L$ ($\text{ms}$, 成本, $w=0.2$) | 模组功耗 $P$ ($\text{mW}$, 成本, $w=0.3$) | 资费 $C$ ($\text{USD/GB}$, 成本, $w=0.3$) |
|---|---|---|---|---|
| **N1: 园区 Wi-Fi 6（边缘弱信号）** | $10$ | $30$ | $400$ | $0.1$（私有近零） |
| **N2: 公网 LTE-M** | $0.5$ | $80$ | $250$ | $4.0$ |
| **N3: LEO 卫星 NTN** | $0.05$ | $600$ | $900$ | $50.0$ |

逐步手算：
1. **各列欧氏范数 $\sqrt{\sum x_{kj}^2}$**：
    - 列 1（带宽）：$\sqrt{10^2 + 0.5^2 + 0.05^2} = \sqrt{100.2525} \approx \mathbf{10.013}$；
    - 列 2（时延）：$\sqrt{30^2 + 80^2 + 600^2} = \sqrt{367300} \approx \mathbf{606.05}$；
    - 列 3（功耗）：$\sqrt{400^2 + 250^2 + 900^2} = \sqrt{1032500} \approx \mathbf{1016.12}$；
    - 列 4（资费）：$\sqrt{0.1^2 + 4^2 + 50^2} = \sqrt{2516.01} \approx \mathbf{50.160}$。
2. **加权规范矩阵 $v_{ij} = w_j \cdot x_{ij} / \lVert \mathbf{x}_j \rVert_2$**：
    - **N1 (Wi-Fi)**：$(0.1997,\; 0.0099,\; 0.1181,\; 0.0006)$；
    - **N2 (LTE-M)**：$(0.0100,\; 0.0264,\; 0.0738,\; 0.0239)$；
    - **N3 (卫星)**：$(0.0010,\; 0.1980,\; 0.2657,\; 0.2990)$。
3. **正负理想解**：
    - $A^+ = (0.1997,\; 0.0099,\; 0.0738,\; 0.0006)$（列 1 取最大，列 2/3/4 取最小）；
    - $A^- = (0.0010,\; 0.1980,\; 0.2657,\; 0.2990)$。
4. **欧氏距离与最终得分 $S_i$**：
    - **N1 (Wi-Fi)**：$D_1^+ = \sqrt{0 + 0 + (0.1181-0.0738)^2 + 0} = \mathbf{0.0443}$；$D_1^- = \sqrt{0.1987^2 + 0.1881^2 + 0.1476^2 + 0.2984^2} = \mathbf{0.4309} \implies S_1 = \frac{0.4309}{0.0443+0.4309} = \mathbf{0.907}$；
    - **N2 (LTE-M)**：$D_2^+ = \sqrt{0.1897^2 + 0.0165^2 + 0 + 0.0233^2} = \mathbf{0.1918}$；$D_2^- = \sqrt{0.0090^2 + 0.1716^2 + 0.1919^2 + 0.2751^2} = \mathbf{0.3769} \implies S_2 = \frac{0.3769}{0.1918+0.3769} = \mathbf{0.663}$；
    - **N3 (卫星)**：$D_3^+ = 0.4330, D_3^- = 0 \implies S_3 = \mathbf{0.000}$。

**决策输出**：园区内优先锁定 $S_1 = 0.907$ 的免费 Wi-Fi；一旦驶离大门 Wi-Fi 带宽骤降至 $0$，LTE-M 以 $S_2 = 0.663$ 自动接管；直到驶入公海/戈壁蜂窝失联，卫星 NTN 兜底上线。

---

## 3. 真实失效边界与工程避坑红线

1. **多模扫描本身反噬电池续航（Background Scanning Tax）**：
    如果低功耗终端处于蜂窝网时每隔 $10\text{ s}$ 就主动上电打开 Wi-Fi / 卫星基带去“扫一圈看有没有更便宜的网”，扫描耗电很快就会超过省下来的资费！工程上必须采用**传感器上下文触发扫描（Context-Aware Trigger）**：例如仅当三轴加速度计检测到车辆静止 $>5\text{ min}$ 或地理围栏（Geofence）进入已知园区半径 $200\text{ m}$ 内时，才唤醒 Wi-Fi 扫一次 SSID。
2. **TOPSIS 排序逆转（Rank Reversal）异常**：
    当某个新候选网络突然出现或消失（如路过一台信号极差的公共 Wi-Fi 热点）时，向量归一化分母 $\sqrt{\sum x_{kj}^2}$ 改变，可能导致原本排第一的 LTE-M 与排第二的私有网相对名次发生非逻辑翻转。嵌入式实现中必须用**固定物理上下界（如带宽上限固定 $100\text{ Mbps}$、资费上限固定 $50\text{ USD/GB}$）替代动态列范数归一化**，并前置硬过滤门禁剔除丢包率 $>20\%$ 的不可用热点。
3. **跨网 NAT 映射变更击碎 TCP / MQTT 长连接**：
    从私有 Wi-Fi 切到运营商公网蜂窝时，设备出口公网 IPv4 地址必然改变，原有 TCP 连接（由四元组唯一标识）会直接报 `RST` 或半开假死，触发耗时的 TLS 完整重握手。多模频繁切换业务应优先采用 **CoAP over DTLS Connection ID（RFC 9146）** 或 **MQTT over QUIC**，把会话身份与底层瞬变 IP 地址彻底解耦。

## 参考文献

[1] M. Kassar, B. Kervella, and G. Pujolle, "An overview of vertical handover decision strategies in heterogeneous wireless networks," *Computer Communications*, vol. 31, no. 10, pp. 2607–2620, June 2008.
[2] E. Stevens-Navarro and V. W. S. Wong, "Comparison between vertical handoff decision algorithms for heterogeneous wireless networks," in *Proc. IEEE VTC Spring*, Melbourne, Australia, May 2006, pp. 947–951.
[3] IEEE Standard for Local and Metropolitan Area Networks—Part 21: Media Independent Services Framework, *IEEE Std 802.21-2017*, Mar. 2017.
[4] J. Iyengar and M. Thomson, *QUIC: A UDP-Based Multiplexed and Secure Transport*, IETF RFC 9000, May 2021.
[5] T. Fossati, E. Rescorla, and H. Tschofenig, *Connection Identifier for DTLS 1.2*, IETF RFC 9146, Mar. 2022.
[6] 3GPP, *System architecture for the 5G System (5GS)* (ATSSS Access Traffic Steering, Switching and Splitting §5.32), Technical Specification TS 23.501, V17.8.0, 2023.
