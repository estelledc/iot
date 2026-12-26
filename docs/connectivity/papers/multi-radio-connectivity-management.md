---
schema_version: '1.0'
id: multi-radio-connectivity-management
title: 多射频连接管理与无缝切换策略
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - hybrid-connectivity-multi-protocol
  - iot-connectivity-selection-framework
tags:
  - 多射频
  - 垂直切换
  - 连接管理
  - 能耗感知
  - MPTCP
  - BLE
  - LTE-M
---
# 多射频连接管理与无缝切换策略


## 1. 工程痛点：冷链追踪器停在仓库大门口，两小时把电池切空了

一台跨城冷链集装箱监测终端同时装了 **Wi-Fi**（仓库月台内免费批量回传温度曲线）、**LTE-M 蜂窝**（干线公路广域在线）和 **LoRaWAN**（地下冷库或偏远无公网盲区兜底告警）。

如果在连接管理器里只写一条朴素规则：`if (WiFi_RSSI < -80 dBm) switch_to_LTEM(); else switch_to_WiFi();`，当叉车刚好把货箱停在仓库大门口（平均 RSSI 恰在 $-80\text{ dBm}$ 附近）时，灾难就会发生：人员走动与金属车门反射引发 $\pm 4\text{ dB}$ 的对数正态阴影衰落，使 RSSI 每隔几秒就在 $-77\text{ dBm}$ 和 $-83\text{ dBm}$ 之间跳变。终端每切一次 LTE-M，蜂窝基带就要经历驻网寻呼、`RRC Connected` 建链和完整 TLS 握手（单次白耗约 $2.4\text{ J}$ 能量），切回 Wi-Fi 后 TCP 连接又因源 IP 改变直接复位重传——这叫**异制式垂直切换（Vertical Handover）中的乒乓效应（Ping-Pong Effect）与会话断裂**[1][2]。

要让多射频终端既不乱切耗电、又能在真断网时**零丢包迁移会话状态**，必须从信号滤波、非对称迟滞状态机、传输层连接标识解耦三个层面协同设计。

## 2. 多射频连接管理状态机与分层架构

```text
 ┌──────────────────────── 应用业务队列 (告警 P0 / 遥测 P1 / 批量日志 P2) ────────────────────────┐
 │                       持久化单调序号环形缓冲 (SeqNo + ACK Watermark)                           │
 └──────────────────────────────────────────────┬─────────────────────────────────────────────────┘
                                                ▼
 ┌─────────────────── 会话连续性层: DTLS 1.2/1.3 CID (RFC 9146) / QUIC CID ───────────────────────┐
 │          8-Byte Connection ID 解耦四元组 (SrcIP, SrcPort)，跨 Wi-Fi ↔ LTE-M 0-RTT 续传         │
 └──────────────────────────────────────────────┬─────────────────────────────────────────────────┘
                                                ▼
 ┌─────────────── 垂直切换决策器: EWMA 滤波 + 非对称迟滞 H + 触发持续窗 T_TTT + SoC 权重 ─────────┐
 │   [Wi-Fi 在线] ══(R_bar < -83 dBm 持续 6s)══► [先建后断 LTE-M] ══(无公网 > 30s)══► [LoRa 兜底] │
 │                ◄═(R_bar > -77 dBm 持续 10s)══                  ◄═(RSRP > -108)═══              │
 └────────────────────────────────────────────────────────────────────────────────────────────────┘
```

## 3. 乒乓效应概率模型与迟滞参数手算

### 3.1 无迟滞单点门限下的乒乓翻转率与电量出血账

设终端位于仓库月台覆盖边缘，Wi-Fi 接收功率真值均值 $\mu = -80.0\text{ dBm}$，叠加零均值高斯阴影衰落 $X_k \sim \mathcal{N}(0, \sigma^2)$，室内外过渡区典型标准差 $\sigma = 4.0\text{ dB}$，每 $\Delta t = 2\text{ s}$ 采样一次。

- **无滤波、无迟滞（单门限 $\gamma = -80\text{ dBm}$）**：相邻两次独立采样一次高于 $-80\text{ dBm}$、下一次低于 $-80\text{ dBm}$ 的往返跳变概率为：

    $$
    P_{\text{bounce,raw}} = 2 \cdot P(R_k > \gamma) \cdot P(R_{k+1} < \gamma) = 2 \times 0.5 \times 0.5 = \mathbf{50\%}
    $$

    平均每 $4\text{ s}$ 就发生一次异制式切换！
- **单次误切蜂窝的能量代价**：LTE-M 模组从休眠/PSM 拉起射频、完成随机接入 RACH、`RRC Connection Setup` 及一次 TLS 1.3 握手（哪怕没发多少业务数据，光等 `RRC Inactivity Timer` 释放就要维持活跃约 $3.5\text{ s}$，期间平均电流 $180\text{ mA}$ @ $3.8\text{ V}$）：

    $$
    E_{\text{false\_ho}} = 3.8\text{ V} \times 0.180\text{ A} \times 3.5\text{ s} = \mathbf{2.394\text{ J}}
    $$

    如果每分钟误切 7 次，一小时就白白烧掉 **$1{,}005\text{ J}$（约 $73.5\text{ mAh}$）**，相当于正常待机一整周的电量！

### 3.2 三级防抖组合拳：EWMA 滤波 + 迟滞环 $H$ + 时间触发窗 $T_{\text{TTT}}$

参照 3GPP RRC 异频/异系统切换测量模型（TS 36.331 Event A3/B2）[3]，我们在嵌入式连接管理器中串联三级抑制器：

1. **一阶指数加权滑动平均（EWMA）压窄噪声方差**：

    $$
    \bar{R}_k = \alpha R_k + (1 - \alpha)\bar{R}_{k-1}, \qquad \alpha \in (0, 1)
    $$

    对独立同分布高斯噪声，稳态滤波输出的标准差压缩为：

    $$
    \sigma_{\text{eff}} = \sigma \sqrt{\frac{\alpha}{2 - \alpha}}
    $$

    取 $\alpha = 0.25$，$\sigma = 4.0\text{ dB}$ 时：

    $$
    \sigma_{\text{eff}} = 4.0 \times \sqrt{\frac{0.25}{1.75}} = \frac{4.0}{\sqrt{7}} \approx \mathbf{1.512\text{ dB}}
    $$

2. **非对称双门限迟滞（Hysteresis $H = 6.0\text{ dB}$）**：
   拆分为退出门限 $\gamma_{\text{exit}} = -83.0\text{ dBm}$（低于此值才离开 Wi-Fi 切往 LTE-M）与回切门限 $\gamma_{\text{enter}} = -77.0\text{ dBm}$（高于此值才切回 Wi-Fi），迟滞宽度 $H = \gamma_{\text{enter}} - \gamma_{\text{exit}} = 6.0\text{ dB}$。
   当终端刚在均值 $\mu = -83.0\text{ dBm}$ 处触发切往 LTE-M 后，若货箱原地不动，滤波值要单步向上反扑越过 $-77.0\text{ dBm}$，需要正向偏离 $6.0\text{ dB} = \frac{6.0}{1.512} = \mathbf{3.97\,\sigma_{\text{eff}}}$，对应高斯右尾概率：

    $$
    P(\bar{R} > -77\text{ dBm} \mid \mu = -83\text{ dBm}) = Q(3.97) \approx \mathbf{3.6 \times 10^{-5}}
    $$

3. **触发持续定时器（Time-to-Trigger, $T_{\text{TTT}}$）与最短驻留锁定期（Dwell Timer）**：
   要求连续 $M = 3$ 个采样点（$T_{\text{TTT}} = 3 \times 2\text{ s} = 6\text{ s}$）均满足门限条件才真正执行切换，且切换完成后启动最短驻留定时器 $T_{\text{dwell}} = 30\text{ s}$ 屏蔽反向扫描。此时静止在边缘处的误反扑率被压到 $10^{-9}$ 量级以下。
   - **空间滞后代价校验**：叉车以 $v = 1.5\text{ m/s}$ 驶出仓库大门，路径损耗斜率约 $-1.5\text{ dB/m}$。$T_{\text{TTT}} = 6\text{ s}$ 对应的物理行驶距离为 $1.5 \times 6 = \mathbf{9.0\text{ m}}$，额外路损约 $13.5\text{ dB}$——Wi-Fi 从 $-83\text{ dBm}$ 跌至 $-96.5\text{ dBm}$ 边缘前刚好完成 LTE-M **先建后断（Make-Before-Break）**预热，既不乒乓，也不掉线。

### 3.3 电量与业务感知的多属性选路代价函数

除了信号门限，策略引擎对可用链路集 $i \in \{\text{Wi-Fi}, \text{LTE-M}, \text{LoRa}\}$ 计算归一化代价：

$$
J_i(b, \text{SoC}) = w_E(\text{SoC}) \cdot \hat{E}_i + w_C(b) \cdot \hat{C}_i + w_D(b) \cdot \hat{D}_i
$$

其中 $\hat{E}_i$ 为每千字节能耗、$\hat{C}_i$ 为流量资费、$\hat{D}_i$ 为端到端时延；权重随电池荷电状态 $\text{SoC}$ 与报文等级 $b$ 动态跳变：

- **P2 批量历史日志（$50\text{ KB}$）**：$w_C, w_E$ 极高、$w_D \approx 0$——当无 Wi-Fi 时**宁可本地缓存在 Flash 里拒绝发包**，绝不走 LoRa（发不完）或低电量下强开蜂窝；
- **P0 疫苗超温紧急告警（$32\text{ B}$）**：$w_D = 1, w_C = 0$——无视资费，哪条链路当前握手最快立即发哪条，甚至在极端弱网下同时经 LTE-M 与 LoRaWAN 双发冗余投递。

## 4. 连接状态无损迁移：从传输层 CID 到非 IP 应用层水线

切链路只解决了一半问题：当数据流从企业 Wi-Fi 切到运营商 LTE-M 时，终端的源 IPv4/IPv6 地址和运营商 CGNAT 出口端口全部改变，传统基于四元组 `(SrcIP, SrcPort, DstIP, DstPort)` 的 **TCP + TLS 会话当场断死**！为什么嵌入式终端很少用多路径 TCP（MPTCP，RFC 8684）[4]？一是因为蜂窝模组内置 TCP/IP 栈大多不支持 MPTCP 内核扩展，二是第三条兜底链路 **LoRaWAN 根本不跑 IP 协议**（单包最大载荷仅 $51\text{--}222\text{ B}$）。

工业界落地的两层无损会话迁移方案如下：

### 4.1 IP 链路间（Wi-Fi $\leftrightarrow$ LTE-M）：DTLS Connection ID（RFC 9146）或 QUIC 迁移

物联网遥测首选基于 UDP 的 **CoAP over DTLS 1.2/1.3（启用 RFC 9146 Connection ID 扩展）**[5] 或 **MQTT over QUIC（RFC 9000）**[6]：

```text
+----------------+--------------+-----------------------------------+-------------+
| UDP Header     | Content Type | DTLS 1.2/1.3 Connection ID (CID)  | Encrypted   |
| (新 LTE-M IP!) | 0x19 (tls12) | 8 Bytes (如 0x7A3F91C088B2104E)   | CoAP/Data + |
| 8 Bytes        | + Epoch/Seq  | 服务端以此唯一索引主密钥与会话态! | AEAD Tag    |
+----------------+--------------+-----------------------------------+-------------+
```

- 握手阶段客户端与云端协商一个 **8 字节 `Connection ID (CID)`**；
- 当终端从 Wi-Fi 切到 LTE-M 获得全新公网 IP 后，**无需重新跑 2-RTT 的完整 DTLS 证书握手（直接省掉约 $1.8\text{ KB}$ 握手流量和 $1.5\text{ s}$ 延迟）**，直接用新 LTE-M IP 发出带原 `CID` 的加密业务包；
- 云端网关根据 `CID` 查出既有 AEAD 会话密钥验签成功后，自动将对端回包路由更新至新的 `(LTE-M_IP, Port)`，实现真正的 **0-RTT 无损漫游**！

### 4.2 降级至非 IP 链路（LTE-M $\leftrightarrow$ LoRaWAN）：单调序号环形缓冲与确认水线

当集装箱进入无蜂窝信号的地下冷库，降级到非 IP 的 LoRaWAN 时，应用层靠**持久化环形队列（Persistent Ring Buffer）+ 累积确认水线（`ack_watermark`）**保底零丢数：

1. 每条采集记录生成全局单调递增的 32-bit `seq_no` 写入 FRAM / LittleFS 环形区；
2. 连接管理器只移动 `tx_cursor`，**绝不在调用底层驱动 `send()` 返回时删数据**——因为切换瞬间挂在旧模组 UART 发送缓冲区里的包极可能并未真正上云；
3. 只有收到云端应用层显式回传的 `ACK(watermark = K)`（无论该 ACK 是从 Wi-Fi、LTE-M 还是 LoRaWAN `RX1` 窗口回来的），才释放 `seq_no <= K` 的槽位；链路切换至 LoRaWAN 后，策略引擎自动停止消费普通遥测槽位，仅抽取标记为 `ALARM` 的槽位以紧凑二进制格式发出，待回到 LTE-M/Wi-Fi 后再从 `K + 1` 处批量续传完整曲线。

## 5. 失效边界与工程代价

1. **俘获门户（Captive Portal）引发的"假 Wi-Fi 连通"死锁**：追踪器路过商场或酒店扫到同名开放/半开放 Wi-Fi，RSSI 高达 $-55\text{ dBm}$，关联成功并拿到了 DHCP 内网 IP，但所有外网包都被路由器劫持到网页登录页！如果切换状态机只检查 `Wi-Fi Associated + RSSI > -77 dBm` 就关掉蜂窝，设备将彻底失联。**硬约束**：先建后断（Make-Before-Break）阶段必须在目标 Wi-Fi 接口上通过 `SO_BINDTODEVICE` 发出一帧带加密挑战的云端端到端心跳并收到合法响应后，才允许判定目标链路 `VALID` 并切流。
2. **后台盲扫拖垮低功耗预算**：为了在干线上随时发现有没有可用 Wi-Fi 而每 10 秒做一次全信道（2.4G + 5G 共 30+ 信道）主动扫描，单次全扫耗电约 $0.25\text{ J}$，一天白耗 $2{,}160\text{ J}$——比一直用 LTE-M 发小包还费电！工程上必须结合**加速度计静止检测 + 地理围栏（或蜂窝基站 Cell-ID 白名单）**：只有当货车停稳且当前基站 `Cell-ID` 属于已知仓库列表时，才唤醒 Wi-Fi 模组扫描。
3. **双射频瞬态并发的电池内阻压降复位（Brown-out Reset）**：在"先建后断"重叠窗口内，若 Wi-Fi 突发发射（峰值 $320\text{ mA}$）与蜂窝 RACH 满功率发射（峰值 $500\text{ mA}$）在同一毫秒撞车，$820\text{ mA}$ 脉冲电流流过低温（$-20\,^\circ\text{C}$）下内阻升至 $1.5\,\Omega$ 的锂电池，瞬间产生 $1.23\text{ V}$ 压降直接拉崩 MCU 供电轨！硬件必须并联超级电容/钽电容储能，且连接管理器软件必须对两颗模组的建链发射窗口实施互斥错峰锁。

## 参考文献

[1] E. Stevens-Navarro and V. W. S. Wong, "Comparison between Vertical Handoff Decision Algorithms for Heterogeneous Wireless Networks," in *Proc. IEEE 63rd Vehicular Technology Conference (VTC-Spring)*, vol. 2, May 2006, pp. 947–951.

[2] A. Ahmed, L. M. Boulahia, and D. Gaiti, "Enabling Vertical Handover Decisions in Heterogeneous Wireless Networks: A State-of-the-Art and A Classification," *IEEE Communications Surveys & Tutorials*, vol. 16, no. 2, pp. 776–811, 2014.

[3] 3GPP, *Evolved Universal Terrestrial Radio Access (E-UTRA); Radio Resource Control (RRC) Protocol Specification*, 3GPP TS 36.331, Release 15（Section 5.5 Measurement Configuration: Hysteresis & `TimeToTrigger`）.

[4] A. Ford, C. Raiciu, M. Handley, O. Bonaventure, and C. Paasch, "TCP Extensions for Multipath Operation with Multiple Addresses," IETF RFC 8684, Mar. 2020.

[5] E. Rescorla, H. Tschofenig, T. Fossati, and A. Kraus, "Connection Identifier for DTLS 1.2," IETF RFC 9146, Mar. 2022.

[6] J. Iyengar and M. Thomson, "QUIC: A UDP-Based Multiplexed and Secure Transport," IETF RFC 9000, May 2021（Section 9: Connection Migration）.
