---
schema_version: '1.0'
id: z-wave-protocol-smart-home
title: Z-Wave协议在智能家居中的定位与特点
layer: 2
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites: UNKNOWN
tags:
  - Z-Wave
  - Sub-GHz
  - 智能家居
  - Mesh
  - S2
  - 互操作认证
  - Silicon Labs
---
# Z-Wave协议在智能家居中的定位与特点

在大平层住宅或三层联排别墅部署全屋门锁、窗帘电机与暗盒零火开关时，$2.4\text{ GHz}$ 无线协议（Zigbee、BLE、Wi-Fi）常遇到两件让工程商头疼的事：一是物理层高频电磁波穿过两堵钢筋混凝土墙和金属防盗门后衰减剧烈，还要和屋里满负荷跑 4K 投屏的 $2.4\text{ GHz}$ Wi-Fi 抢同一段频谱；二是早期智能家居协议允许各厂商在应用层大搞私有扩展簇（Manufacturer-Specific Clusters），经常出现“两件设备都印着同一种无线标志，买回家却配不上同一个网关或无法读取电量状态”的互操作泥潭。

2001 年由丹麦 Zensys 创立、2012 年核心物理与媒体访问层写入国际电联标准 **ITU-T G.9959**[1]、现由 Silicon Labs 与 Z-Wave Alliance 主导开放的 **Z-Wave**，从诞生第一天起就做了一个极度克制的减法：**彻底放弃高带宽音视频流与全球单一频点，退守安静的 Sub-GHz 频段（$868\text{--}922\text{ MHz}$）、最高 $100\text{ kbps}$ 控制窄带，并用强制应用层命令类（Command Class）实验室认证换取跨品牌“开箱必互通”**[1][2]。随着 **Security 2（S2）** 椭圆曲线安全框架与 **Z-Wave Long Range（ZWLR）** 千米级星型模式的落地[2][3]，它在欧美安防门锁、运营商家庭网关与酒店楼宇改造市场稳居核心底座。

## 一、ITU-T G.9959 源路由帧结构与 FLiRS 电池门锁秒醒机制拆解

### 1. 源路由（Source Routing）MPDU 字节布局
经典 Z-Wave Mesh 网络由一个分配 **4 字节全网唯一 `Home ID`** 的主控制器（Primary Controller，即家庭网关 Hub）、若干市电供电的可路由中继从站（Routing Slaves，如智能插座/开关，最多支持 **4 跳转发**）和电池休眠终端组成，单网使用 **1 字节 `Node ID`（合法范围 `1 ~ 232`，上限 $232$ 个设备）**[1]。

与 Zigbee 让沿途每个插座自己在 RAM 里查路由表不同，Z-Wave 采用彻底的**控制器集中源路由（Source Routing）**：主控制器在入网与网络自愈时采集全屋 **232×232 邻居可达位图矩阵**，算出最优的 1～4 跳中继序列，直接把完整途经节点列表塞进数据包头；沿途中继插座根本不需要存全网路由表，只看包头里“当前跳指针”是不是指着自己，是就加 1 原样往下传[1]：

```text
|<-------------- ITU-T G.9959 MAC 头 (9~10 B) -------------->|<--- 源路由头 (仅多跳帧携带, 3~6 B) --->|<-- S2 加密应用层 -->|<- 尾 ->|
+---------+--------+------------+-----+--------+-------------+--------+-----------+-------------------+--------------------+--------+
| Home ID | Src ID | Frame Ctrl | Len | Seq No |   Dst ID    | R_Stat | Hops|Idx  | Repeater ID[1..k] | CC + Cmd + S2 MAC  |  FCS   |
|   4 B   |  1 B   |    2 B     | 1 B |  1 B   |    1 B      |  1 B   | 4b  | 4b  | 1 ~ 4 B (最多4跳) | (含 8B AES-CCM 标签)| 1~2 B |
+---------+--------+------------+-----+--------+-------------+--------+-----------+-------------------+--------------------+--------+
  * Frame Ctrl 含 Routed 标志位、ACK 请求位与速率指示 (R1=9.6 kbps, R2=40 kbps, R3=100 kbps 2-GFSK)
  * Hops|Idx 字节: 高 4 位为总中继跳数 k (1<=k<=4), 低 4 位为当前跳索引; 每过一跳硬件单跳确认, 失败则回送 Route NACK 切备选路径
```

如果控制器存的 $3$ 条预设源路由因为屋主拔掉了一个客厅智能插座而全部走不通，发送端会自动触发 **探索帧（Explorer Frame）** 有界泛洪：帧在沿途自动记录真实走过的最多 4 个中继器 ID，送达目标后将这条新发现的活路回写进控制器缓存，实现秒级断路自愈。

### 2. 电池门锁如何兼顾“1 秒远程开锁”与“两年不换电池”？（FLiRS 唤醒波束）
纯粹靠按键触发才醒来的门磁传感器（Sleeping Slave）平时完全关断接收机，网关主动找它是喊不醒的；可智能门锁或温控阀必须随时响应手机远程开锁指令！如果让门锁一直开着接收机（$4\text{--}10\text{ mA}$），4 节五号电池半个月就彻底没电。

Z-Wave 专门设计了 **频繁监听路由从站（Frequently Listening Routing Slave, FLiRS）** 异步前导波束唤醒机制[1][2]：

```text
离门锁最近的市电中继插座 (Parent Repeater)                 电池供电智能门锁 (FLiRS Node, 1000 ms 档)
         │                                                           │  (平时深睡 I_sleep ≈ 1.8 uA)
         │<=== [网关发来源路由开锁帧, 标记目标为 1000ms FLiRS]       │  每隔 1000 ms 打开射频仅 1.8 ms 嗅探载波
         │                                                           ├──[醒 1.8ms: 空闲, 立刻睡]
         │--- 连续发射长达 ~1100 ms 的 Wake-up Beam 调制前导波束 --->│
         │    ██████████████████████████████████████████████████     ├──[醒 1.8ms: 撞上 Beam 波束! 锁定同步字保持清醒]
         │--- 波束结束瞬间紧跟发送 S2 加密开锁命令帧 (DOOR_LOCK_SET)->│
         │<-- 回复单跳 MAC ACK + S2 Nonce/确认帧 --------------------│  (驱动锁舌电机开锁, 随后重新回落 1000ms 浅嗅探态)
```

父中继器替电池门锁扛下了连续发射 $1.1\text{ s}$（或 $250\text{ ms}$ 快档）长前导波束的电量开销，让门锁在不依赖全网高能耗精密时钟同步的前提下，用千分之二以下的接收占空比拿到了 $0.25\text{--}1.0\text{ s}$ 的稳定远程响应。

## 二、Sub-GHz 穿墙链路预算优势与 FLiRS 门锁电量手算账本

### 1. 算例一：`868 / 908 MHz` Z-Wave 800 系列对比 `2.4 GHz` 室内穿双墙净余量计算
为什么别墅跨两层楼板时 Z-Wave 单跳就能通，而 $2.4\text{ GHz}$ 经常断联？用实打实的电磁传播公式与最新 **Silicon Labs Z-Wave 800 系列（`EFR32ZG23`）**[4] 芯片手册指标算一笔对照账（设收发距离 $d = 20\text{ m}$，中间隔 **2 堵室内实心砖混墙**）：
- **第一项：自由空间基础路径损耗差（Friis 公式 $\Delta \text{FSPL} = 20 \log_{10}(f_2 / f_1)$）**
    对比 $2440\text{ MHz}$ 与北美 Z-Wave 频点 $908.42\text{ MHz}$（欧洲 $868.42\text{ MHz}$ 再优 $+0.4\text{ dB}$）：

    $$\Delta \text{FSPL} = 20 \log_{10}\left(\frac{2440}{908.42}\right) = 20 \times 0.429 = \mathbf{+8.58\text{ dB}}$$

- **第二项：双砖混墙体介质穿透吸收差**
    依据 ITU-R P.2040 / P.1238 建筑材料实测衰减系数，单堵 $18\text{ cm}$ 砖混墙在 $900\text{ MHz}$ 下穿透损耗约 $7.5\text{ dB}$，在 $2.44\text{ GHz}$ 下升至 $12.5\text{ dB}$；连穿 **2 堵墙**时，Sub-GHz 少损失 **$2 \times (12.5 - 7.5) = \mathbf{+10.0\text{ dB}}$**；
- **第三项：收发器灵敏度与天线效率对冲**
    小型锁体内置 Sub-GHz 螺旋/倒 F 天线因电尺寸较小，辐射效率比 $2.4\text{ GHz}$ 天线吃亏约 $-3.0\text{ dB}$；但 `EFR32ZG23` 在 $100\text{ kbps}$ GFSK 下的接收灵敏度达 $-104.1\text{ dBm}$（若切至 **Z-Wave Long Range $100\text{ kbps}$ DSSS OQPSK** 更深达 **$-110.0\text{ dBm}$**，且北美 ZWLR 法定最高发射功率放宽至 $+20\text{ dBm}$ 乃至 $+30\text{ dBm}$[3][4]！）。即便按相同 $+14\text{ dBm}$ 发射功率与经典 $100\text{ kbps}$ 计：

    $$\text{室内穿双墙净链路预算优势 } \Delta M = +8.58 + 10.0 - 3.0 = \mathbf{+15.6\text{ dB}}$$

    在室内路径损耗指数 $n = 3.2$ 的环境中，$+15.6\text{ dB}$ 的净裕度意味着单跳可靠穿墙覆盖半径直接扩大 **$10^{15.6 / 32} = \mathbf{3.07\text{ 倍}}$**，而且彻底避开了家里微波炉与 $2.4\text{ GHz}$ Wi-Fi 路由器的同频噪底抬升！

### 2. 算例二：`1000 ms` FLiRS 智能防盗门锁 4 节五号电池续航手算
以搭载 `EFR32ZG23`（供电 $3.0\text{ V}$ DC/DC：射频监听电流 $I_{\text{rx}} = 4.2\text{ mA}$，$+14\text{ dBm}$ 发射电流 $I_{\text{tx}} = 25.0\text{ mA}$，EM2 深度休眠电流 $I_{\text{sleep}} = 1.6\ \mu\text{A}$[4]）的家用电动执手门锁为例，由 4 节五号（AA）碱性电池供电（有效可用容量 $C_{\text{eff}} = 2400\text{ mAh}$），每天家人进出执行 $12$ 次 S2 加密开/关锁动作（其中 $4$ 次为远程 FLiRS 唤醒开锁，每次减速电机驱动锁舌通电 $0.5\text{ s}$、平均电流 $220\text{ mA}$）：
1. **全年 24 小时不间断 `1000 ms` FLiRS 空口嗅探耗电**：
    - 每 $1.0\text{ s}$ 醒来嗅探一次载波连同晶振稳定共耗时 $1.8\text{ ms}$，单次电荷 $Q_{\text{sniff}} = 4.2\text{ mA} \times 0.0018\text{ s} = 7.56\ \mu\text{A}\cdot\text{s}$；
    - 折合持续嗅探平均电流：$I_{\text{FLiRS}} = \frac{7.56\ \mu\text{A}\cdot\text{s}}{1.0\text{ s}} = \mathbf{7.56\ \mu\text{A}}$；
2. **每天 $12$ 次 S2 安全双向通信耗电**（S2 非同步时先走 2 帧 Nonce Get/Report + 1 帧 AES-128-CCM 命令 + 状态上报，连同 ECC 会话恢复与重传折合每次无线交互发射 $12\text{ ms}$、接收 $35\text{ ms}$）：
    - 单次无线交互电荷：$25.0 \times 0.012 + 4.2 \times 0.035 = 0.447\text{ mA}\cdot\text{s}$；每天 $12$ 次共 $5.36\text{ mA}\cdot\text{s/day}$，折合全天平均电流仅 $\frac{5.36}{86{,}400} = \mathbf{0.062\ \mu\text{A}}$（几乎可忽略！）；
3. **每天 $12$ 次锁舌电机机械动作耗电**：
    - 每天电机总消耗电荷：$Q_{\text{motor, day}} = 12 \times (220\text{ mA} \times 0.5\text{ s}) = 1320\text{ mA}\cdot\text{s/day} = \mathbf{0.367\text{ mAh/天}}$（折合平均电流 **$15.28\ \mu\text{A}$**）；
4. **整机综合平均电流与换电周期**：

    $$I_{\text{lock, total}} = I_{\text{sleep}} (1.6) + I_{\text{FLiRS}} (7.56) + I_{\text{radio}} (0.06) + I_{\text{motor}} (15.28) = \mathbf{24.5\ \mu\text{A}\ (0.588\text{ mAh/天})}$$

    - 除去触摸键盘背光与电容感应（约另加 $12\ \mu\text{A}$，合计 $36.5\ \mu\text{A}$），4 节 AA 电池续航高达 $\frac{2400\text{ mAh}}{0.0365\text{ mA} \times 24\text{ h}} \approx \mathbf{2740\text{ 天}$（实测考虑碱性电池年自放电后稳达 **$1.8 \sim 2.5\text{ 年}$**）}！这笔账清楚证明：FLiRS 无线监听每年只吃掉 $1.6 + 7.56 \approx 9.2\ \mu\text{A} \implies \mathbf{80.6\text{ mAh}}$ 电量，不到一节五号电池容量的 $3.5\%$。

## 三、Z-Wave Classic / Z-Wave Long Range 与主流智能家居协议对比

| 技术维度 | Z-Wave Classic (Mesh) | Z-Wave Long Range (ZWLR) | Zigbee 3.0 (CSA) | Matter over Thread |
| :--- | :--- | :--- | :--- | :--- |
| **物理/链路标准** | ITU-T G.9959:2015[1] | Z-Wave Alliance ZWLR (2020+)[3] | IEEE 802.15.4 ($2.4\text{ GHz}$) | IEEE 802.15.4 ($2.4\text{ GHz}$) + IPv6 |
| **工作频段** | 区域 Sub-GHz（美 $908.4$/欧 $868.4\text{ MHz}$） | 北美 $912/920\text{ MHz}$、欧洲 $864/866\text{ MHz}$ | 全球 $2.4\text{ GHz}$（主力） | 全球 $2.4\text{ GHz}$ |
| **网络拓扑与容量** | 源路由 Mesh（$\le 4$ 跳，**上限 232 节点**） | **纯星型直连（0 跳，上限 4000 节点，12 位 ID）**[3] | 分布式 Mesh（理论 65000，单网常 $\le 200$） | 原生 IPv6 距离矢量 Mesh（多边界路由） |
| **空口速率与调制** | $9.6 / 40 / 100\text{ kbps}$ (FSK / 2-GFSK) | $100\text{ kbps}$ DSSS O-QPSK（扩频高增益） | $250\text{ kbps}$ DSSS O-QPSK | $250\text{ kbps}$ DSSS O-QPSK |
| **安全基线架构** | **强制 S2（Curve25519 ECDH + AES-128-CCM）**[2] | 强制 S2 + 动态闭环发射功率控制（TPC） | AES-128-CCM*（安装码 Install Code 可选） | 强制基于 P-256 PASE/CASE + X.509 设备证书 |
| **硅片与认证生态** | 强制全栈认证，芯片由 Silicon Labs 主导 | Z-Wave 700/800 系列原生同芯双模共存 | 多芯片厂开源/商用并存，应用层兼容需选 3.0 | 苹果/谷歌/亚马逊力推，无单网关依赖（经 Matter Bridge 可接入 Z-Wave） |

## 四、失效边界与工程避坑清单

1. **跨国海淘/外贸严禁混用地区频段（违法且物理不通）**：Sub-GHz 免许可频谱在全球是高度碎片化的——欧盟规定为 **$868.42 / 869.85\text{ MHz}$**，美国/加拿大为 **$908.42 / 916.00\text{ MHz}$**，澳新为 **$919.80 / 921.42\text{ MHz}$**，日本为 **$922\text{--}926\text{ MHz}$**，中国微功率规范对 $868.40\text{ MHz}$ 亦有极其严格的限值。把美版 $908\text{ MHz}$ Z-Wave 门锁带回欧洲或中国开机，不仅连不上欧版网关，还会直接踩入当地移动通信蜂窝上行授权频段造成非法无线电干扰！尽管 700/800 系列芯片可通过软件寄存器切频，但前端声表滤波器（SAW）和射频认证（FCC/CE/SRRC）仍按目标大区划分硬件 SKU。
2. **同时给 10 把 FLiRS 门锁下发单播群控引发“11 秒空口波束瘫痪”**：由前文机制可知，父中继器每唤醒一把 `1000 ms` 档的 FLiRS 门锁，就必须在空口连续发射长达 $1.1\text{ s}$ 的唤醒波束，在此期间同频段周围所有普通开关消息全被压制！如果酒店走廊或智能家居场景自动化写成循环向 $10$ 把门锁依次发单播反锁指令，整张 Z-Wave 网会被连续封死 **$11\text{ 秒}$** 以上，导致用户按灯光开关毫无反应。对多个 FLiRS 节点执行批量动作时，必须使用 **S2 组播（S2 Multicast Beam + MPAN 组加密帧）**，用一次 $1.1\text{ s}$ 广播波束同时叫醒整组门锁。
3. **混入老旧 `S0` 安全设备导致握手帧数暴增 3 倍拖垮网格**：2013 年披露初代 `S0` 密钥交换漏洞（零密钥临时加密可被劫持[5]）后，Z-Wave Plus v2 强制切入 **S2（Curve25519 + 二维码 DSK 5 位 PIN 防中间人）**[2]。如果系统为了兼容旧款传感器降级运行 `S0`，每次发一条仅 3 字节的开关命令都必须在线交互 3 帧（`Nonce Get -> Nonce Report -> Encrypted Msg`），空口负载直接暴增 $300\%$！工程上应把存量老传感器单独隔离或升级为无安全开销的状态上报，严禁让高频刷新的功率插座运行在 `S0` 加密模式下。
4. **移除或断电闲置智能插座后留下的“僵尸幽灵节点（Ghost Nodes）”**：很多用户年底拔掉圣诞树上的 Z-Wave 智能插座塞进抽屉，却没在网关里执行排网（Exclusion）。主控制器的源路由表里依然把这只已断电插座当成去往二楼卧室的合法中继跳点，导致每次发往二楼的命令都要先在第一条死路上超时重试多次再发探索帧，体感延迟从 $40\text{ ms}$ 恶化到 $3\text{ 秒}$。移除任何市电路由设备前，务必走正规排网流程或触发一次全网拓扑健康更新（Network Heal）。

## 参考文献

1. ITU-T, *Recommendation ITU-T G.9959: Short Range Narrow-Band Digital Radiocommunication Transceivers – PHY, MAC, SAR and Network Layers*, International Telecommunication Union, Jan. 2015.
2. Z-Wave Alliance, *Z-Wave Command Class Control Specification & Security 2 (S2) Transport Layer Specification* (SDS13783 / Z-Wave Plus v2), 2020.
3. Z-Wave Alliance, *Z-Wave Long Range (ZWLR) PHY/MAC Technical Specification*, 2021.
4. Silicon Labs, *EFR32ZG23 Z-Wave 800 Modem SoC Family Data Sheet*, Rev. 1.2, 2023.
5. B. Fouladi and S. Ghanoun, "Security Evaluation of the Z-Wave Wireless Protocol," in *Proc. Black Hat USA*, Las Vegas, NV, USA, 2013.
6. C. Gomez and J. Paradells, "Wireless Home Automation Networks: A Survey of Architectures and Technologies," *IEEE Communications Magazine*, vol. 48, no. 6, pp. 92–101, Jun. 2010.
