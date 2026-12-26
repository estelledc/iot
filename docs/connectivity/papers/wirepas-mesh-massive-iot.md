---
schema_version: '1.0'
id: wirepas-mesh-massive-iot
title: Wirepas Mesh大规模IoT自组网技术
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - mesh-networking-topology
  - mesh-network-scalability-analysis
tags:
  - Wirepas
  - Mesh
  - TDMA
  - 大规模IoT
  - 去中心化
  - 跳频
  - 智慧照明
---
# Wirepas Mesh大规模IoT自组网技术

当物联网组网规模从几十个家庭灯泡跨入**单园区数千盏商业智能灯具、大型医院数万枚医疗资产定位标签、或北欧智能电网单区域数万至数十万块智能电表**时，两类传统无线网状网（Mesh）架构会先后触顶崩溃：第一类是以 Zigbee（AODV 按需泛洪）和 BLE Mesh（受控泛洪 Managed Flooding）为代表的争用型网络，节点一旦破千，全网路由请求广播或中继洪泛就会引爆空口广播风暴，且协调器/父节点的路由表随节点总数 $N$ 膨胀，直接撑爆仅有 $32\text{--}64\text{ KB}$ RAM 的微控制器[3][4]；第二类是以 WirelessHART 为代表的集中式时分多址（TDMA）工业网，虽然空口无碰撞，但所有时隙与图路由都依赖唯一中央网络管理器收集全局链路矩阵统一求解下发，单网关超过 $200\text{--}500$ 个节点后，控制面信令往返便难以收敛。

**Wirepas Mesh（现商用名 Wirepas Massive）** 走出了一条**完全去中心化的局部自治多信道 TDMA（Decentralized Local-TDMA）** 技术路线，并且其核心无线接入与自治网状架构已被欧洲电信标准协会采纳并演进为全球首个非蜂窝 ITU IMT-2020 5G 标准——**ETSI DECT-2020 New Radio（DECT NR+, ETSI TS 103 636）**[1][2]。在 Wirepas 网络中，不存在任何特权协调器或全局调度服务器：全网每颗芯片烧录一模一样的固件，仅凭监听一跳邻居的局部信标，就在本地自主完成“角色切换（路由 vs 叶节点）、无冲突时隙与跳频序列认领、多因子梯度选路”三件事，使单节点内存占用严格收敛为常数级 $\mathcal{O}(1)$（与全网总规模 $N$ 解耦）[2]。

## 一、去中心化分簇 TDMA 帧周期与自治路由梯度拆解

### 1. 零中央调度的局部簇时隙（Cluster-TDMA）与防撞跳频机制
没有中央管理器发号施令，成千上万个节点怎么做到时分多址（TDMA）互不撞车？Wirepas 将时间轴切分为周期性的**接入周期（Access Cycle，$T_{\text{ac}}$ 可在 $50\text{ ms} \sim 64\text{ s}$ 间动态伸缩）**，每个自主晋升为 **路由器（Router）** 的节点都在时间-频率二维网格上认领属于自己的一个局部 **簇时隙（Cluster Slot）**[1][2]：

```text
|<======================================= 一个接入周期 Access Cycle T_ac =======================================>|
|                                                                                                                |
|--- [父路由器 A 簇时隙 (信道 f_k)] ---|          |--- [本路由器 B 簇时隙 (信道 f_m)] ---|     |--- [休眠期] --->|
| Beacon_A | Guaranteed UL/DL | CAP   |  (深睡)  | Beacon_B | Guaranteed UL/DL | CAP   | ... | 射频全关 I≈2.5uA |
|          ▲                                     ▲          ▲                  ▲                                 |
|   B 以子节点身份在此确定性时隙                  B 切到与 1~2 跳邻居不冲突的 (时隙, 跳频相位),                   |
|   把汇聚的数据块一口气批量上交父节点 A          发自身信标并在保证子时隙内无碰撞收取下游子节点数据, 另有短争用窗 CAP 接纳新入网节点
```

- **两跳邻居被动侦听避让（2-Hop Collision Avoidance）**：任何节点准备开启路由功能前，先扫描周边所有邻居广播的 `Cluster Beacon`。每个信标都携带发送者自己占用的时隙编号、伪随机跳频序列种子（Frequency Hopping Seed）以及它所听到的邻簇占用摘要。新路由器直接在本地挑一个**一跳与两跳邻域内均无人占用的 `(时隙偏移, 信道序列)` 空位**坐下；若运行期因拓扑移动发生罕见同槽碰撞，连续丢收 ACK 的一侧在下一个周期自动局部微移时隙，局部摩擦在 $1\text{--}2$ 跳内自行消化，绝不向全网扩散任何控制报文[1][2]。
- **全角色自动演化（Auto-Role State Machine）**：节点不设写死的“Router 固件”与“End-Device 固件”。每个节点上电默认以不转发的 **子节点（Subnode / Non-Router）** 省电入网；只有当它监听到周围存在找不到上游或连接质量恶劣的孤立节点、且自身剩余电量充裕时，才会自动晋升为 **Router** 开启簇信标；一旦周边已有更强（如市电供电）的路由器接管覆盖，多余的路由器又会自动退化回纯子节点省电[2]。

### 2. 多因子累加路由代价函数与 $\mathcal{O}(1)$ 恒定内存边界
数据汇聚（Sink）网关只需在信标里声明自己的到达代价 $C_{\text{total}}(\text{Sink}) = 0$。全网沿距离矢量梯度逐跳向外传播，任意节点 $u$ 仅根据其本地邻居表 $\mathcal{N}(u)$（固定上限 $16\text{--}32$ 个邻居）计算经由候选下一跳 $v \in \mathcal{N}(u)$ 到达最近 Sink 的总路由代价[1][2]：

$$C_{\text{total}}(u) = \min_{v \in \mathcal{N}(u)} \Big[ C_{\text{total}}(v) + c_{\text{link}}(u, v) + c_{\text{queue}}(v) + c_{\text{power}}(v) \Big]$$

每一项都直击大规模现场痛点：
1. **$c_{\text{link}}(u, v)$（双向链路射频代价）**：综合接收信号强度（RSSI）与近期混合自动重传（HARQ / ARQ）实际重传率（类似 ETX），自动绕开多径盲区；
2. **$c_{\text{queue}}(v)$（拥塞背压项）**：当某个 Sink 或咽喉路由器队列积压上升时，$c_{\text{queue}}(v)$ 自动抬高，后续节点像水流遇阻一样平滑分流至相邻较空闲的第二个 Sink 网关（天然支持**多网关无感负载均衡与网关掉电秒级重收敛**）；
3. **$c_{\text{power}}(v)$（供电类型惩罚项）**：市电节点设 $c_{\text{power}} = 0$，电池节点设显著正偏置。只要附近有市电灯具或电表，流量 $100\%$ 优先走市电骨干，电池节点平时只作末梢，仅在市电支路全断时才兜底顶上做中继。

**为什么单网从 $100$ 节点扩到 $50{,}000$ 节点，MCU 内存纹丝不动？**
因为上行只记 `Preferred Next-Hop + Backup Next-Hop`（2 条邻居记录），下行单播采用网关侧维护拓扑树按需注入短源路由段（或广播搭载确定性波前序列），中间任意路由器片上 SRAM 永远只需存 **$24$ 个局部邻居槽位 $\times 64\text{ Bytes} \approx \mathbf{1.5\text{ KB}}$** 状态表！

## 二、全电池路由网格续航手算与万表汇聚网关容量账本

### 1. 算例一：颠覆“Mesh 中继器必须接市电”——全电池路由器（LE Mode）微安级账本
在 Zigbee、BLE Mesh 或 Wi-Fi Mesh 中，凡承担中继的节点必须 $100\%$ 时间开着接收机（电流 $6\text{--}90\text{ mA}$），干电池撑不过两周。而 Wirepas 提供两种现场可切换的运行档位：**低时延模式（Low-Latency Mode，主干路由器空闲期常听，单跳延迟 $<15\text{ ms}$，供市电智能照明用）** 与 **低功耗模式（Low-Energy Mode, LE，连中间路由器也按簇 TDMA 占空比同步休眠！）**[2]。

手算一颗基于 **Nordic nRF52840**（$2.4\text{ GHz}$ $1\text{ Mbps}$ GFSK，DC/DC 供电 $3.0\text{ V}$：射频接收电流 $I_{\text{rx}} = 4.6\text{ mA}$，发射 $+4\text{ dBm}$ 电流 $I_{\text{tx}} = 6.4\text{ mA}$，RAM 保持 + RTC 睡眠电流 $I_{\text{sleep}} = 2.5\ \mu\text{A}$[5]）的水表/冷链仓库**全功能电池路由器（Battery Router）**在接入周期 **$T_{\text{ac}} = 4.0\text{ s}$** 下的真实功耗：
- 在每 $4.0\text{ s}$ 的一个完整周期内，该路由器只需干三件事，其余 $3.98\text{ s}+$ 全部彻底关断射频深睡：
    1. **发本簇信标并开簇接入接收窗**：发送 $28\text{ B}$ Beacon（$0.25\text{ ms} \times 6.4\text{ mA} = 1.6\ \mu\text{A}\cdot\text{s}$）+ 打开 $3.5\text{ ms}$ 保证/争用监听窗（$3.5\text{ ms} \times 4.6\text{ mA} = 16.1\ \mu\text{A}\cdot\text{s}$）+ 晶振/PLL 启动过渡 $8.0\ \mu\text{A}\cdot\text{s} = \mathbf{25.7\ \mu\text{A}\cdot\text{s}}$；
    2. **定期对准上游父节点信标校准时钟（含 $\pm 20\text{ ppm}$ 双向频偏保护窗 $2 \times 40\text{ ppm} \times 4\text{ s} = 0.32\text{ ms}$）**：每周期跟踪监听 $1.8\text{ ms} \times 4.6\text{ mA} + 6.0\ \mu\text{A}\cdot\text{s} = \mathbf{14.3\ \mu\text{A}\cdot\text{s}}$；
    3. **帮下游 5 个子节点转发业务包**（设每个子节点每 $60\text{ s}$ 上报 1 包 $64\text{ B}$ 数据，连同本机共每 $60\text{ s}$ 接收 5 包并向上批量打包发送 6 包，折合到每 $4.0\text{ s}$ 周期平均收 $0.33$ 包、发 $0.40$ 包，每包空口连 ACK 约 $1.4\text{ ms}$）：$(0.33 \times 4.6 + 0.40 \times 6.4) \times 1.4\text{ ms} \approx \mathbf{5.7\ \mu\text{A}\cdot\text{s}}$。
- 每 $4.0\text{ s}$ 总动态电荷：$Q_{\text{cycle}} = 25.7 + 14.3 + 5.7 = \mathbf{45.7\ \mu\text{A}\cdot\text{s}}$；
- **全功能路由态稳态平均电流**：

    $$I_{\text{avg, LE-Router}} = I_{\text{sleep}} + \frac{Q_{\text{cycle}}}{T_{\text{ac}}} = 2.5\ \mu\text{A} + \frac{45.7\ \mu\text{A}\cdot\text{s}}{4.0\text{ s}} = 2.5 + 11.43 = \mathbf{13.93\ \mu\text{A}}$$

    （即便算上背景邻居周期扫描与温漂重同步翻倍余量，实测平均电流也仅为 **$22\text{--}30\ \mu\text{A}$**！）
- 用一节标称 $2600\text{ mAh}$ 的 AA 型 $3.6\text{ V}$ 锂亚电池（$80\%$ 可用容量 $2080\text{ mAh}$，按 $28\ \mu\text{A}$ 保守计）：续航高达 $\frac{2080\text{ mAh}}{0.028\text{ mA}} = 74{,}285\text{ h} \approx \mathbf{8.48\text{ 年}}$！这正是农业大棚、地下管廊与纯电池物流托盘能在零市电布线条件下构建多跳自愈 Mesh 的物理底气。

### 2. 算例二：一万块电表单网需要配几台 Sink 汇聚网关？（网关咽喉吞吐规划）
不要被“单网逻辑地址支持百万节点”的宣传冲昏头脑——全网所有流量最终都必须挤进有限的几个 **Sink 射频口** 上云，**Sink 第一跳空口吞吐**才是决定你买几台网关的硬公式！

**规划场景**：某配电台区有 **$N = 10{,}000$ 个节点**，每节点每 $T_{\text{rep}} = 15\text{ 分钟}$（$900\text{ s}$）上报一帧 $100\text{ B}$ 加密负荷记录，同时每天凌晨需能完成一次 $256\text{ KB}$ 固件镜像的全网无线升级（OTAP Scratchpad 洪泛分发）。
- 稳态上行总包到达率：$\lambda_{\text{total}} = \frac{10{,}000}{900\text{ s}} = \mathbf{11.11\text{ pkt/s}}$；
- 在 $2.4\text{ GHz}$ 低时延模式下（市电电表），单颗 nRF52840 Sink 射频口扣除信标、下行 ACK、时隙保护间隔及邻跳重传开销后，可持续稳定消化的净汇聚上限约为 $C_{\text{sink}} \approx 90\text{--}120\text{ pkt/s}$（安全水位按 $40\%$ 负载上限即 **$45\text{ pkt/s}$/Sink** 规划，以扛住断电恢复瞬间的全网补报洪峰！）；
- 假设断电恢复后 $10{,}000$ 块表在 $5\text{ 分钟}$（$300\text{ s}$）抖动窗内集中补报 2 帧积压数据，峰值到达率 $\lambda_{\text{burst}} = \frac{20{,}000}{300\text{ s}} = \mathbf{66.7\text{ pkt/s}}$；
- 所需最小独立 Sink 射频口数量（考虑 $N+1$ 网关故障冗余，确保坏掉 1 台网关也不丢包）：

    $$K_{\text{sink}} = \left\lceil \frac{\lambda_{\text{burst}}}{45\text{ pkt/s}} \right\rceil + 1 = 2 + 1 = \mathbf{3\text{ 台双射频网关（共 6 个 Sink 射频口，每口带约 1700 节点，平均跳数压至 } \le 5\text{ 跳）}}$$

## 三、Wirepas / DECT NR+ 与主流 IoT Mesh 协议全维对比

| 核心指标 | Wirepas Massive (2.4 GHz / Sub-GHz) | ETSI DECT NR+ (TS 103 636) | Zigbee PRO (CSA R23) | BLE Mesh (SIG v1.1) |
| :--- | :--- | :--- | :--- | :--- |
| **标准开放度** | 专有商用协议栈（授权费模式）[2] | **开放国际 5G 标准（ITU IMT-2020）**[1] | 开放联盟标准（802.15.4） | 开放联盟标准（BLE 广播/连接） |
| **主用频段与调制** | $2.4\text{ GHz}$ ($1/2\text{ Mbps}$ GFSK) 或 $868/915\text{ MHz}$ | **$1.9\text{ GHz}$ 全球免许可专段**（CP-OFDM + Turbo/LDPC） | $2.4\text{ GHz}$ O-QPSK ($250\text{ kbps}$) | $2.4\text{ GHz}$ GFSK ($1/2\text{ Mbps}$, 主用 37/38/39 广播道) |
| **物理层峰值速率** | $1 \sim 2\text{ Mbps}$ | **$1.7\text{ Mbps} \sim \text{数十 Mbps}$（支持 MCS0–11）**[1] | $250\text{ kbps}$ | $1 \sim 2\text{ Mbps}$（泛洪有效净吞吐低） |
| **MAC 介质访问** | **去中心化局部簇 TDMA + 跳频** | **去中心化局部 TDMA/FDMA + HARQ** | 单信道 CSMA/CA | 随机退避广告信道重广播（Managed Flooding） |
| **单网实用规模** | **数千至数万节点**（多 Sink 水平扩展） | **数万+ 节点/平方公里**（5G mMTC 级） | 建议单协调器 $\le 100\text{--}200$ 节点 | 建议单子网 $\le 100\text{--}300$ 节点（大群控需定向转发） |
| **路由器干电池续航** | **支持（LE 模式平均 $20\text{--}35\ \mu\text{A}$，数年）** | 支持（低占空比簇睡眠） | **不支持**（Router 必须常开 RX 接市电） | **不支持**（Relay 节点必须常开扫描接市电） |

## 四、失效边界与工程避坑清单

1. **低功耗模式（LE Mode）的多跳累加时延绝不适合“按墙壁开关秒亮灯”**：在 LE 模式下，由于每一跳父路由器每隔 $T_{\text{ac}}$（如 $2.0\text{ s}$）才开一次窗口收包，数据包跨越 $H$ 跳的平均端到端延迟高达 **$\bar{D}_{\text{e2e}} \approx H \times \frac{T_{\text{ac}}}{2}$**（例如 $8$ 跳 $\times 1.0\text{ s} = \mathbf{8.0\text{ s}}$）！用户摁下墙壁开关等 8 秒灯才亮是绝对不可接受的工程事故。**所有交互式智能照明、AGV 呼叫或门禁联动项目，骨干路由节点必须接市电并强制运行在 Low-Latency（LL）模式（单跳延迟 $10\text{--}20\text{ ms}$，8 跳总延迟 $<150\text{ ms}$）**，仅把温湿度探头作为挂载在 LL 路由器下的休眠叶节点。
2. **$2.4\text{ GHz}$ 专有协议栈的供应商锁定（Vendor Lock-in）与芯片绑定**：经典 $2.4\text{ GHz}$ Wirepas Massive 固件以闭源二进制库加按节点/网关软件授权（Royalty）商业模式交付，仅适配特定认证射频芯片（如 Nordic nRF52/nRF53、Silicon Labs EFR32 系列），无法像 Thread 或 Zigbee 那样直接拿开源栈（OpenThread）任意跨硅厂混编。对供应链双源独立性要求极严的国家级基础设施，应重点评估切向已公开标准化的 **$1.9\text{ GHz}$ ETSI DECT NR+**（如 Nordic nRF91 系列基带，避开了拥挤的 $2.4\text{ GHz}$ 且物理层规范完全公开[1]）。
3. **网关回传断网时的背压传导与时间窗口错位**：当某台边缘网关的 4G/以太网北向云连接中断时，如果网关本地边缘服务（`wm-gw`）没有及时将该 Sink 的广播路由代价 $C_{\text{total}}(\text{Sink})$ 置为无穷大（或挂起 Sink 状态），周边数千个传感器仍会源源不断把数据往这台“断头网关”嘴里灌，导致数据全部黑洞丢弃。多网关高可用部署必须在北向 MQTT 断连超过阈值且本地磁盘缓存逼近水位线时，联动拉高该 Sink 的空口广播代价，逼迫无线网格自动把流量平滑切向隔壁正常联网的兄弟网关。

## 参考文献

1. ETSI, *ETSI TS 103 636-1 V1.5.1 & TS 103 636-4 V1.5.1: DECT-2020 New Radio (NR); Part 1: System Overview & Part 4: MAC Layer; Release 1*, European Telecommunications Standards Institute, 2024.
2. Wirepas Oy, *Wirepas Massive (formerly Wirepas Mesh) Technical Concept Description and System Architecture*, Espoo, Finland, 2023.
3. Bluetooth SIG, *Mesh Profile Specification*, Version 1.1, 2023.
4. Connectivity Standards Alliance (CSA), *Zigbee Specification*, Revision 23 (R23), 2023.
5. Nordic Semiconductor, *nRF52840 Product Specification* (v1.8, Radio Current Consumption at 1 Mbps / 2 Mbps), 2023.
6. ITU-R, *Recommendation ITU-R M.2150-2: Detailed Specifications of the Terrestrial Radio Interfaces of International Mobile Telecommunications-2020 (IMT-2020)* (Section including DECT-2020 NR Radio Interface Technology), 2023.
