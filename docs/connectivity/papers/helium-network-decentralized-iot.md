---
schema_version: '1.0'
id: helium-network-decentralized-iot
title: Helium去中心化IoT网络经济模型分析
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - lorawan-gateway-design-deployment
  - lpwan-comparison
tags:
- Helium
- LoRaWAN
- HNT
- Proof of Coverage
- 去中心化
- Data Credits
- Solana
---
# Helium去中心化IoT网络经济模型分析

在城市级低功耗广域网（LPWAN）建设中，传统电信运营商或专网集成商面临严重的早期资本开支（CAPEX）倒挂：在尚未签约足够规模的水表、冷链或资产追踪终端之前，企业就必须先行支付铁塔/楼顶站址租金、室外工业网关（基于 Semtech SX1302/1303）、防雷施工与 4G/光纤回程费用；单站点五年综合建维成本常达 1500～4000 美元，导致低密度区域长期缺乏公共 LoRaWAN 覆盖。

Helium（现纳入去中心化物理基础设施网络 DePIN 范畴）试图用**加密代币补贴前置供给**来绕开这一冷启动死结：个人购买兼容 LoRaWAN 的网关（Hotspot）架设在住宅窗台或屋顶，网络协议通过**覆盖证明（Proof of Coverage, PoC）**射频信标互测为网关发放浮动价格代币（HNT / 迁移 Solana 后的 IOT 子代币），而真实物联网设备发送上行/下行报文时，按固定法币锚定费率销毁 **Data Credits（DC）**。这套双代币与空口路由机制在 2021～2022 年曾刺激全球注册 Hotspot 突破 90 万台，但也暴露了**无线信道物理层无法防伪（射频共址作弊）**与**供给补贴远超真实流量收入**两大结构性工程缺陷。

---

## 1. 空口路由架构：OUI、DevAddr 分发与 Packet Router 数据流

Helium 在物理层与 MAC 层完全复用 LoRa Alliance 标准 **LoRaWAN L2 1.0.x** 空口帧，终端侧无需定制私有射频芯片（标准 SX1262 / STM32WL 模组刷入对应 `JoinEUI/AppEUI`、`DevEUI` 与 `AppKey` 即可入网）。它与传统私有 ChirpStack 或 The Things Network（TTN）的核心差异在于**多网关盲转后的去中心化寻址与微支付结算层**。

### 1.1 基于 OUI 与 XOR 过滤器的分布式数据包路由

在标准私有 LoRaWAN 网络中，所有网关通过 Semtech UDP Packet Forwarder 或 LoRa Basics Station 直连固定的单一网络服务器（Network Server, NS）。而在众包网络中，窗台上的 Hotspot 属于陌生矿工，它收到一帧加密的 LoRaWAN 上行 `PHYPayload` 后，必须在不解密载荷的前提下知道该把报文转交给哪家企业运营的 Router（实质是托管式 LoRaWAN NS）：

1. **OUI（Organizationally Unique Identifier）与 NetID 子网**：每个接入 Helium 的网络运营商（如 Helium Console 托管商、ChirpStack 企业实例或漫游合作伙伴）在链上注册一个 **OUI**，并购买一段专属的 `DevAddr` 地址块（基于 Helium 在 LoRa Alliance 持有的 `NetID = 0x00003C` 等地址空间划分）；对于尚未获得 `DevAddr` 的 OTAA `JoinRequest` 帧（23 字节明文含 8 字节 `JoinEUI` 与 8 字节 `DevEUI`），链上路由表按 `(JoinEUI, DevEUI)` 的 **XOR 过滤器（XOR Filter）** 索引归属 OUI。
2. **gRPC Packet Verifier / Router 转发与微支付结算**：早期架构通过链下状态通道（State Channels）聚合计费，2023 年 4 月通过 **HIP-70** 迁移至 Solana 区块链并引入链下 **Oracles（预言机验证集群）** 后，Hotspot 上的轻量级转发守护进程（`helium-packet-router-client`）将捕获的空口报文连同 `RSSI`、`SNR`、接收频点打包发往 Packet Router。Router 校验该 OUI 的预充值 **DC 托管余额（DC Escrow）** 后将帧投递给目标 LoRaWAN NS；目标 NS 完成 MIC（消息完整性码）验证后确认消费，触发 DC 扣减并计入转发 Hotspot 的奖励积分。

```text
[LoRaWAN 终端] ──(1) 标准 LoRa CSS 上行帧──► [众包 Hotspot A / B / C]
   │  PHYPayload:                              │ (无 AppSKey/NwkSKey，仅读帧头)
   │  MHDR(1B)|DevAddr(4B)|FCnt|...|MIC(4B)    ▼
   │                                  提取 DevAddr 或 JoinEUI/DevEUI
   │                                  匹配链上 OUI 路由表与 XOR Filter
   │                                           │
   │                                           ▼ (2) gRPC/TLS 批量上送
   │                                  [Helium Packet Verifier & Oracle]
   │                                           │ 核扣该 OUI 的 DC 余额
   │                                           ▼ (3) 投递覆盖范围内多网关副本
   │                                  [企业自管 LoRaWAN NS (ChirpStack)]
   │                                           │ AES-CMAC 验 MIC + 多站去重
   └◄──(4) 择优挑选最高 SNR Hotspot 发 RX1/RX2──┘
```

### 1.2 双代币燃铸均衡（Burn-and-Mint Equilibrium, BME）定价方程

为防止加密货币价格剧烈波动导致物联网企业无法做年度连接预算，Helium 将激励资产与计费单位彻底解耦：
- **Data Credits（DC，不可转让计费积分）**：单价硬锚定为 **$1\text{ DC} = 0.00001\text{ 美元}$**（即 1 美元固定兑换 $100{,}000\text{ DC}$）。企业只能通过链上预言机汇率按实时市价 $P_{\text{HNT}}$（单位：美元/HNT）销毁对应数量的 HNT 来铸造 DC，销毁关系为：

$$N_{\text{DC}} = \frac{N_{\text{HNT, burned}} \cdot P_{\text{HNT}}}{10^{-5}\text{ 美元}}$$

- **按 24 字节阶梯计费规则**：LoRaWAN 空口有效载荷按 **每 24 字节消耗 $1\text{ DC}$** 向上取整计费。设单帧 LoRaWAN 物理层总字节数为 $L_{\text{PHY}}$（含 13 字节 MAC 头尾开销与 $L_{\text{app}}$ 字节应用载荷），若同一帧上行被周围 $K_{\text{dup}}$ 台众包 Hotspot 同时听到，企业 NS 可在 Router 策略中配置**最大购买副本数 $M_{\text{buy}} \ge 1$**（例如仅买最先到达的 1 份，或为空间分集与 TDOA 购买前 3 份），则单次上行消耗的 DC 数量 $C_{\text{UL}}$ 为：

$$C_{\text{UL}} = \min\!\left(K_{\text{dup}},\, M_{\text{buy}}\right) \cdot \left\lceil \frac{L_{\text{PHY}}}{24} \right\rceil$$

---

## 2. 覆盖证明（PoC）的射频物理校验与反作弊失灵机理

如果仅按真实物联网流量分成，早期没有终端客户的地方就不会有人架设网关。为此 Helium 设计了 **Proof of Coverage（PoC）**：让 Hotspot 周期性发射随机加密的射频信标（Beacon），周围一定距离内的其他 Hotspot 接收该信标并上报见证回执（Witness Receipt），系统据此评估网关是否真实架设在所声称的地理网格（采用 Uber **H3 六边形空间索引**，常用 Resolution 8，单格面积约 $0.737\,\text{km}^2$），并通过 **HIP-17 发射奖励缩放系数（Transmit Scale $\in (0, 1]$）** 惩罚同一六边形内过度扎堆的网关。

### 2.1 PoC 信道边界校验数学模型（FSPL 距离-功率不等式）

在迁移至 Oracle 离链验证（HIP-70）后，Hotspot 本地定时生成随机熵并发射一帧 LoRa 信标，周围见证节点上报接收信号强度 $\text{RSSI}_{\text{meas}}$（单位：dBm）与信噪比 $\text{SNR}_{\text{meas}}$。验证预言机根据发射方与见证方在链上申报的 GPS 坐标计算球面大圆距离 $d_{\text{claim}}$（单位：km），并核验测量到的 $\text{RSSI}_{\text{meas}}$ 是否违反**自由空间路径损耗（FSPL）物理上界**。

即使在完全无遮挡的理想真空视距信道下，接收功率也不可能显著高于自由空间理论上限（计入合理的菲涅尔区反射叠加裕度 $\Delta_{\text{margin}} \approx 3\sim 6\text{ dB}$）：

$$\text{RSSI}_{\max}(d_{\text{claim}}) = P_{\text{EIRP}} + G_{\text{rx}} - \Big(32.45 + 20\log_{10}(f_{\text{MHz}}) + 20\log_{10}(d_{\text{claim}})\Big) + \Delta_{\text{margin}}$$

同时，验证器还会检查：
1. **最小隔离距离门限**：$d_{\text{claim}} \ge d_{\min}$（通常约 $300\text{ m}$），防止同一房间摆两台机器互刷；
2. **RSSI-SNR 包络一致性**：在给定扩频因子（如 EU868 常用 `SF11/12` 或 US915 PoC 频点）与接收机底噪 $N_0 \approx -117\text{ dBm}$（$125\text{ kHz}$ 带宽，$6\text{ dB}$ 噪声系数）下，过高的 RSSI 却伴随极低的负 SNR 往往意味着强宽带噪声注入或软件篡改。

### 2.2 为什么纯无线物理层无法根除“共址衰减器农场”作弊？

上述不等式存在一个致命的**单向不可证伪漏洞**：验证器没有部署在现场的授时可信探针，所有坐标都是矿工自行在 App 中断言（Location Assertion）的！作弊团伙（Gaming Ring）只需在地下室机架上集中摆放 $N = 20$ 台改装 Hotspot，不接天线，而是用**同轴射频同轴线缆 + 可编程步进衰减器矩阵（Step Attenuator, $80\sim 120\text{ dB}$）**把它们物理串接起来，并在链上把这 20 台设备的虚拟坐标谎报在某座城市相距 $2\sim 5\text{ km}$ 的理想 H3 六边形网格中心：

- 对距离谎报为 $d_{\text{claim}} = 3\text{ km}$、工作在 $f = 915\text{ MHz}$、$P_{\text{EIRP}} = +26\text{ dBm}$、$G_{\text{rx}} = 3\text{ dBi}$ 的一对作弊节点，其自由空间路径损耗为：

$$\text{FSPL}(3\text{ km}, 915\text{ MHz}) = 32.45 + 20\log_{10}(915) + 20\log_{10}(3) = 32.45 + 59.23 + 9.54 = 101.22\text{ dB}$$

- 作弊者只需将射频同轴矩阵对应的端口衰减值调至 $L_{\text{att}} = 108\text{ dB}$（模拟城市轻度非视距损耗），见证端芯片实测到的接收功率就会精准落在 $+26 - 108 = -82\text{ dBm} < \text{RSSI}_{\max}(-72.2\text{ dBm} + \Delta_{\text{margin}})$ 的“合法区间”内！
- 尽管 Sub-GHz 窄带信道（$125\text{ kHz}$）同样无法提供超宽带（UWB）那样的纳秒级飞行时间界定（Distance Bounding：即使作弊者通过互联网转发 IQ 样本或数据包，LoRa 符号周期高达 $1\sim 32\text{ ms}$，微秒级网络延迟根本无法从传播时延中剥离），导致 Helium 社区被迫维护庞大的黑名单（Denylist）依赖图聚类算法事后封禁异常拓扑团伙。而对于真正需要覆盖的物联网客户而言，**链上地图显示某区域呈绿色高分六边形，完全有可能只是几百公里外机房里的一组同轴衰减器，实地真实信号为零**。

---

## 3. 不跳步手算算例：企业 TCO 对照与全网供需收支赤字账本

我们用一组完全确定的工程参数，同时算清**企业需求侧用网账单**与**网络供给侧代币补贴缺口**两笔硬账。

### 3.1 需求侧算例：1000 只城市垃圾桶超声波满溢传感器五年连接成本

设某市政环卫项目在已确认具备真实 Helium 多站覆盖的城区部署 $N_{\text{dev}} = 1000$ 只超声波液位传感器：
- **业务帧参数**：每小时上报 1 次（每天 $24$ 帧/台），应用载荷 $L_{\text{app}} = 10\text{ B}$，加上 LoRaWAN MAC 帧头与 MIC 共 $13\text{ B}$，物理层帧长 $L_{\text{PHY}} = 23\text{ B} \le 24\text{ B}$（单份仅计 $1\text{ DC}$）；每天下发 1 次时间校准确认帧（$15\text{ B}$，计 $1\text{ DC}$），另分摊每周 1 次 OTAA 重入网握手（忽略不计）。
- **多网关冗余设置**：为防止单个居民拔掉窗台 Hotspot 电源导致丢包，Router 配置 `Multi-Buy` $M_{\text{buy}} = 2$（每帧上行最多购买 2 个不同 Hotspot 收到的副本）。

逐项手算五年（$365 \times 5 = 1825$ 天）总连接费用：
1. **单台终端日均消耗 DC**：
   - 上行：$24\text{ 帧/天} \times 2\text{ 份/帧} \times \lceil 23/24 \rceil\text{ DC} = 48\text{ DC/天}$；
   - 下行：$1\text{ 帧/天} \times 1\text{ DC} = 1\text{ DC/天}$；
   - 单台日总计：$49\text{ DC/天}$，单台年消耗 $49 \times 365 = 17{,}885\text{ DC/年}$，折合法币仅 **$0.17885\text{ 美元/台/年}$**！
2. **1000 台终端五年总通信费（Helium 公网）**：

$$\text{Cost}_{\text{Helium, 5yr}} = 1000 \times 5 \times 0.17885\text{ 美元} = \mathbf{894.25\text{ 美元}}$$

3. **与自建私有 LoRaWAN 及运营商 NB-IoT 对比**：
   - **自建私有 LoRaWAN**：覆盖城区 $30\,\text{km}^2$ 至少需架设 $6$ 台室外工业级 SX1302 网关（硬件单价 $600\text{ 美元}$ + 安装防雷 $400\text{ 美元}$ = $6000\text{ 美元}$ CAPEX），外加每台每年 4G 回程卡费与屋顶电费场地费 $300\text{ 美元}$（五年 OPEX $6 \times 5 \times 300 = 9000\text{ 美元}$），外加云服务器托管 ChirpStack 五年 $1200\text{ 美元}$，五年总成本约 **$16{,}200\text{ 美元}$**；
   - **运营商 NB-IoT**：若单张物联网卡年资费为 $2.5\text{ 美元/台/年}$，1000 台五年连接费为 $1000 \times 5 \times 2.5 = \mathbf{12{,}500\text{ 美元}}$。

### 3.2 供给侧反转：为什么 $0.18\text{ 美元/年}$ 的极低资费反而证伪了矿工回本模型？

现在翻到天平另一端看矿工与宏观网络账本：
假设全网有 $N_{\text{gw}} = 350{,}000$ 台在线 LoRaWAN Hotspot，每台硬件购置成本为 $400\text{ 美元}$（全网矿工沉淀硬件总资本高达 **$1.4\text{ 亿美元}$**），每台功耗 $5\text{ W}$ 的年均电费约 $6\text{ 美元}$（全网年电费刚性支出 **$210\text{ 万美元}$**）。
- 如果全网接入了高达 **$200\text{ 万台}$** 上述同规格的高频传感器（这已是全球公开非蜂窝公网极为庞大的活跃连接规模），全网一整年销毁的 DC 真实业务总收入是多少？

$$\text{Revenue}_{\text{DC, annual}} = 2{,}000{,}000 \times 0.17885\text{ 美元} = \mathbf{357{,}700\text{ 美元/年}}$$

- 平摊到 $350{,}000$ 台活跃 Hotspot 上，**每台网关一年分到的真实物联网数据费仅有 $1.02\text{ 美元}$**——甚至连网关自身 $5\text{ W}$ 电源适配器的电费（$6\text{ 美元/年}$）都付不起，需要近 **400 年** 才能靠真实数据流量收回 $400\text{ 美元}$ 硬件成本！
- 这组硬算术彻底撕开了早期 DePIN 物联网模型的经济真相：当 DC 定价被压到 $0.00001\text{ 美元}$ 时，LoRaWAN 极小的字节吞吐量决定了需求侧烧毁的代币规模相对代币增发池微乎其微（公开链上统计中，IoT 网络每月真实数据销毁额长期仅占同期增发激励价值的不足 $1\%\sim 3\%$，这也是 Helium 后期不得不转向手机流量需求大几个数量级的 CBRS / Wi-Fi 移动卸载网络 Helium Mobile 的根本原因）。一旦二级市场币价下跌、PoC 补贴缩水，大批无利可图的住宅矿工便直接拔电关机。

---

## 4. 真实失效边界与企业落地红线

1. **室内窗台部署带来的严重物理层衰减（与室外塔站差 $15\sim 25\text{ dB}$）**：
   绝大多数个人矿工为省去室外馈线防雷施工，直接将 Hotspot 放在一二楼卧室窗台内侧。双层镀膜中空玻璃（Low-E 玻璃）对 $868/915\text{ MHz}$ 电磁波的穿透衰减高达 **$12\sim 20\text{ dB}$**，加上建筑单侧遮挡导致水平方向图损失 $180^\circ$ 视场以及过低的天线挂高（第一菲涅尔区被地面绿化与邻楼严重阻挡），一台窗台 Hotspot 的实际有效覆盖半径往往不足楼顶高架专业网关的 $1/4$，极难穿透地下室水表井。
2. **零 SLA 契约与“熊市拔电潮”不可控退网**：
   工业传感项目生命周期通常为 $5\sim 10$ 年，而个人矿工没有任何法律义务维持网关 24 小时供电与宽带在线。搬家、路由器更换密码或代币收益跌破心理预期都会导致区域覆盖在一夜之间出现空洞。
3. **高延迟回程导致 LoRaWAN `RX1` 下行窗口超时失败**：
   LoRaWAN 规范要求终端上行结束后的精确 $1000\text{ ms}$（`RECEIVE_DELAY1`，部分网络配置为 $5\text{ s}$）打开 `RX1` 接收窗，容差仅数毫秒。众包 Hotspot 多挂载在家用 Wi-Fi 与消费级宽带 NAT 后，且需跨越链下 Packet Router → 企业异地 NS → 返回 Hotspot 调度队列的多跳公网链路；一旦往返抖动超过数百毫秒，网关集中器（SX1302）内部硬件时间戳计数器已经滑过目标发射时刻，导致 OTAA `JoinAccept`、ADR 调速指令与确认帧 ACK 大面积下发失败（`TOO_LATE` 错误）。
4. **混合补盲工程准则**：
   在严肃生产环境中，**严禁将纯众包网关作为工业告警、燃气切断阀或计费表计的唯一通信底座**。若要利用 Helium 的漫游覆盖（例如跨城市物流冷链车沿途位置抽样），应在核心仓库、园区与关键盲点自行部署受控的工业级双回程网关，通过 LoRaWAN 漫游接口（Passive Roaming / Packet Broker）将众包网络仅作为“有则白捡分集增益、无则不影响保底业务”的弹性补充层。

## 参考文献

[1] A. Haleem, A. Allen, A. Thompson, M. Nijdam, and R. Garg, "Helium: A Decentralized Wireless Network," Helium Systems Inc., White Paper, Nov. 2018.
[2] Helium Foundation, "HIP-17: Hex Density Based Transmit Reward Scaling," Helium Improvement Proposals, Oct. 2020.
[3] Helium Foundation, "HIP-70: Scaling the Helium Network (Migration to Solana and Oracle-based PoC & Packet Routing)," Helium Improvement Proposals, Sept. 2022.
[4] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Oct. 2020.
[5] LoRa Alliance, *LoRaWAN Backend Interfaces 1.1.0 Specification (TS002-1.1.0)*, Mar. 2020.
[6] S. Jagtap et al., "Measurement and Security Analysis of the Helium Decentralized IoT Network," in *Proc. ACM Internet Measurement Conference (IMC)*, 2023.
[7] M. C. Ballandies, M. M. Dapp, and E. Pournaras, "Decrypting Crypto-Economics: Taxonomy and Case Evaluation of DePIN Token Incentives," *IEEE Access*, vol. 11, 2023.
