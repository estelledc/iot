---
schema_version: '1.0'
id: private-lte-cbrs-iot-deployment
title: 私有LTE CBRS频段IoT部署方案
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - private-5g-networks
  - cellular-iot-evolution-2g-5g
tags:
  - 私有LTE
  - CBRS
  - SAS
  - CBSD
  - 企业专网
  - GAA
  - PAL
---
# 私有LTE CBRS频段IoT部署方案

## 1. 工程痛点：仓储港口移动产线在 Wi-Fi 与公网蜂窝之间的两难

在拥有数百台高速移动 AGV（自动导引车）、无人集卡与无线 PLC 急停回路的巨型物流仓、露天港口和矿区中，传统无线接入存在两个难以调和的断层：

1. **企业级 Wi-Fi（IEEE 802.11ax/ac）在高速移动与大面积室外的确定性崩塌**：
    - 免授权 $2.4/5\ \text{GHz}$ 频段采用“先听后说”（CSMA/CA LBT），任何外来热点或蓝牙扫描都会引入不可控退避抖动；
    - 漫游切换由**终端（Client）自主发起**——终端往往死抓信号已跌至 $-80\ \text{dBm}$ 的旧 AP 不放（Sticky Client），触发信道扫描与握手时常产生 $50\ \text{ms} \sim 300\ \text{ms}$ 空口断流，导致每秒行驶 $2\ \text{m}$ 的 AGV 触发安全激光防撞急停；
    - 室外 Wi-Fi 等效全向辐射功率（EIRP）通常被法规锁死在 $23\ \text{dBm} \sim 36\ \text{dBm}$，覆盖 $1\ \text{km}^2$ 堆场需要上百颗光纤回传 AP。
2. **运营商公网 4G/5G 的频谱门槛与本地数据主权缺失**：
    传统授权蜂窝频谱动辄数十亿美元全国拍卖，企业无法自购；租用运营商公网切片不仅成本高昂，而且生产控制流量需绕行运营商异地核心网（UPF/EPC），一旦外网光缆被挖断，厂内局域控制随之瘫痪。

美国联邦通信委员会（FCC）依据 **47 CFR Part 96** 开放的 **CBRS（Citizens Broadband Radio Service，公民宽带无线电服务，$3550\ \text{MHz} \sim 3700\ \text{MHz}$，共 $150\ \text{MHz}$ 连续 TDD 频谱，对应 LTE Band 48 / 5G NR n48）**，通过云端动态频谱接入系统（SAS）实现了“免天价牌照费即可合法自建工业级蜂窝专网”的三层频谱共享范式（欧洲德国 BNetzA $3.7\text{–}3.8\ \text{GHz}$、日本 Local 5G $4.6\text{–}4.9\ \text{GHz}$ 为同类企业专网对标体系）。

---

## 2. CBRS 三层动态频谱共享架构与 SAS 状态机

### 2.1 三层频谱优先级（Incumbent / PAL / GAA）与发射功率边界

CBRS 在 $3550\text{–}3700\ \text{MHz}$ 内划分为 $15$ 个 $10\ \text{MHz}$ 信道，由云端 **SAS（Spectrum Access System）** 与沿海**环境感知传感器（ESC, Environmental Sensing Capability）** 实时协调三层用户：

```text
优先级 Tier 1: 在位主用户 (Incumbent Access) —— 美国海军舰载 S 波段相控阵雷达 (SPN-43)、固定卫星地球站 (FSS)
   ▲  [沿海 ESC 传感器检测到雷达脉冲] ──► 通知 SAS ──► 300 秒内强制清空/切频覆盖区内的 PAL 与 GAA 基站！
优先级 Tier 2: 优先接入牌照 (PAL, Priority Access License) —— 3550-3650 MHz 内按县级行政区拍卖，单区域最多 7 个 10 MHz 牌照
   ▲  [PAL 未启用的空闲县域与信道，遵循 "Use-It-or-Share-It" 规则自动下放给 GAA 免费使用]
优先级 Tier 3: 一般授权接入 (GAA, General Authorized Access) —— 免牌照费开放给任何企业专网，保底至少 80 MHz（无 PAL 时享满 150 MHz）
```

所有 CBRS 专网基站统称为 **CBSD（Citizens Broadband Radio Service Device）**，按部署形态与最大允许 EIRP 严格分为两类（FCC Part 96.41）：

| 设备分类 | 允许部署环境与高度约束 | 最大 EIRP（每 $10\ \text{MHz}$） | 最大功率谱密度（PSD） | 安装资质要求 | 终端（EUD）最大 EIRP |
| --- | --- | --- | --- | --- | --- |
| **CBSD Category A** | 室内，或天线距地面高度 $\text{HAAT} \le 6\ \text{m}$ 的低矮室外 | **$30\ \text{dBm} / 10\ \text{MHz}$**（$1\ \text{W}$） | $20\ \text{dBm/MHz}$ | 企业自行安装（内置 GPS 或人工登记坐标） | **$23\ \text{dBm} / 10\ \text{MHz}$**（$200\ \text{mW}$） |
| **CBSD Category B** | 室外宏站 / 抱杆，天线高度 $> 6\ \text{m}$ | **$47\ \text{dBm} / 10\ \text{MHz}$**（$50\ \text{W}$） | $37\ \text{dBm/MHz}$ | **强制要求 CPI（认证专业安装师）** 签名提交经纬度、高度、方位角与下倾角 | **$23\ \text{dBm} / 10\ \text{MHz}$**（工业高功率 CPE 最高可做固定客户端 CBSD） |

### 2.2 WInnForum SAS-CBSD JSON-RPC 协议状态机与 $300\ \text{s}$ 雷达退避硬指标

CBSD 上电后**严禁在未获得 SAS 授权（Grant）的情况下自行发射哪怕一毫瓦射频信号**。基于 HTTPS TLS 双向证书认证（WInnForum TS-0016）的协议交互流水线如下：

```text
CBSD (eNB/gNB)                                      Cloud SAS + ESC
  │─── 1. RegistrationRequest (FCC ID, 经纬度, 天线增益/方位角, CPI签名) ──►│
  │◄──    RegistrationResponse (cbsdId) ─────────────────────────────────│
  │─── 2. SpectrumInquiryRequest (查询本地可用 10/20 MHz 信道及最大 EIRP) ──►│
  │◄──    SpectrumInquiryResponse (可用频点列表) ──────────────────────────│
  │─── 3. GrantRequest (申请 3610-3630 MHz, 请求 EIRP=47 dBm/10MHz) ────►│ (SAS 运行 ITM 地形传播模型核算干扰包络)
  │◄──    GrantResponse (grantId, 状态=GRANTED, heartbeatInterval=60s) ──│
  │─── 4. HeartbeatRequest (周期心跳) ───────────────────────────────────►│
  │◄──    HeartbeatResponse (transmitExpireTime 授权发射截止时间戳!) ──────│ ===► 允许开启射频 PA！
  │      ... [若沿海 ESC 探测到海军雷达，下次心跳返回 SUSPENDED_GRANT] ...   │
  │      [CBSD 必须在收到指令后、且距雷达出现总时长 <= 300 秒内关停或切频!] │
```

本地企业专网通常由 **CBSD 小基站（Band 48 eNodeB / n48 gNB） + 本地化轻量核心网（On-Premises EPC / 5GC UPF，时延不出厂区，$< 10\ \text{ms}$） + SIM/eSIM 鉴权库（HSS/UDM）** 组成。基站间通过 **X2/Xn 接口** 执行基站主控的硬确定性切换（Make-Before-Break / 测量报告触发），切换空口中断稳定控制在 **$15\ \text{ms} \sim 35\ \text{ms}$**。

---

## 3. 不跳步手算算例：为什么 $47\ \text{dBm}$ 室外 CBRS 专网的实际覆盖半径由“上行 $23\ \text{dBm}$ 终端”决定？

许多工程方案误拿基站下行 $47\ \text{dBm}$（$50\ \text{W}$）高 EIRP 宣传“单站覆盖 $5\ \text{km}$ 移动 AGV”，却忽略了**严重上下行功率不对称（$24\ \text{dB}$ 落差！）**。下面在 $f = 3.6\ \text{GHz}$ 下逐项手算港口室外微站（UMi NLOS）的上下行链路预算。

* **给定工程参数**：
    - 频点 $f = 3.6\ \text{GHz}$；信道带宽 $B = 20\ \text{MHz}$（100 个 LTE PRB，TDD 上下行时隙配比 Configuration 2：下行占 $60\%$、上行占 $20\%$、特殊子帧占 $20\%$）；
    - **基站（Cat B CBSD）**：单 $10\ \text{MHz}$ 满额 $47\ \text{dBm}$，故 $20\ \text{MHz}$ 总 $\text{EIRP}_{\text{DL}} = 50\ \text{dBm}$（含扇区天线增益 $G_{\text{BS}} = 15\ \text{dBi}$，馈线损 $0\ \text{dB}$ 一体化 AAU，实际功放输出 $35\ \text{dBm}$）；基站接收噪声系数 $\text{NF}_{\text{BS}} = 3.0\ \text{dB}$，双极化接收分集/MRC 增益 $G_{\text{div}} = 3.0\ \text{dB}$；
    - **移动 AGV 终端（EUD）**：法规锁死总发射功率 $P_{\text{tx,UE}} = 23\ \text{dBm}$，外置全向车顶天线增益 $G_{\text{UE}} = 0\ \text{dBi}$（确保 $\text{EIRP}_{\text{UL}} = 23\ \text{dBm} \le 23\ \text{dBm}$ 上限）；终端接收噪声系数 $\text{NF}_{\text{UE}} = 7.0\ \text{dB}$；
    - **边缘业务指标**：AGV 车载高清巡检视频回传 + 状态遥测要求小区边缘上行保底 $2\ \text{Mbps}$。调度器在边缘仅给该 AGV 分配 **$4$ 个上行 PRB**（占用有效上行带宽 $B_{\text{UL,alloc}} = 4 \times 180\ \text{kHz} = 720\ \text{kHz}$）以集中功率谱密度！在 TDD 上行占空比 $20\%$ 下，要在 $720\ \text{kHz}$ 上实现 $2\ \text{Mbps}$ 均值（瞬时空口速率需 $10\ \text{Mbps}$？不，若边缘只要求可靠遥测 + 标清流 **均值 $500\ \text{kbps}$**，瞬时空口速率 $2.5\ \text{Mbps}$，频谱效率 $2.5\ \text{Mbps} / 0.72\ \text{MHz} = 3.47\ \text{bps/Hz}$，对应 16-QAM 码率 $0.6$，所需解调 $\text{SINR}_{\text{UL,min}} = 10.5\ \text{dB}$）；下行广播/控制按全带宽 $20\ \text{MHz}$ QPSK $1/3$ 码率核算（所需 $\text{SINR}_{\text{DL,min}} = -1.0\ \text{dB}$）；
    - 阴影衰落余量（$95\%$ 边缘覆盖）$M_{\text{shadow}} = 8.0\ \text{dB}$，集装箱人体/车体遮挡损耗 $L_{\text{body}} = 3.0\ \text{dB}$。

1. **核算下行（BS $\to$ AGV）最大允许路径损耗 $\text{MAPL}_{\text{DL}}$**：
    - 终端在 $20\ \text{MHz}$ 全带宽下的接收热噪声底：

        $$N_{\text{UE}} = -174 + 10\log_{10}(20 \times 10^6) + 7.0 = -174 + 73.01 + 7.0 = -93.99\ \text{dBm}$$

    - 终端最低接收灵敏度：$P_{\text{sens,UE}} = -93.99 + (-1.0) = -94.99\ \text{dBm}$。
    - 下行最大允许路径损耗：

        $$\text{MAPL}_{\text{DL}} = \text{EIRP}_{\text{DL}} + G_{\text{UE}} - L_{\text{body}} - M_{\text{shadow}} - P_{\text{sens,UE}} = 50 + 0 - 3.0 - 8.0 - (-94.99) = \mathbf{133.99\ \text{dB}}$$

2. **核算上行（AGV $\to$ BS，窄带聚焦 4 PRB）最大允许路径损耗 $\text{MAPL}_{\text{UL}}$**：
    - 基站在分配的 $4$ 个 PRB（$720\ \text{kHz}$）内的接收热噪声底（窄带调度省下了 $10\log_{10}(20\ \text{MHz}/0.72\ \text{MHz}) = 14.44\ \text{dB}$ 噪声带宽！）：

        $$N_{\text{BS, 4PRB}} = -174 + 10\log_{10}(720{,}000) + 3.0 = -174 + 58.57 + 3.0 = -112.43\ \text{dBm}$$

    - 计入 $\text{SINR}_{\text{UL,min}} = 10.5\ \text{dB}$ 与基站双天线分集增益 $G_{\text{div}} = 3.0\ \text{dB}$ 后，基站等效所需接收功率：

        $$P_{\text{req,BS}} = -112.43 + 10.5 - 3.0 = -104.93\ \text{dBm}$$

    - 上行最大允许路径损耗（注意上行可利用基站 $15\ \text{dBi}$ 高增益扇区天线接收！）：

        $$\text{MAPL}_{\text{UL}} = \text{EIRP}_{\text{UL}} + G_{\text{BS}} - L_{\text{body}} - M_{\text{shadow}} - P_{\text{req,BS}} = 23 + 15 - 3.0 - 8.0 - (-104.93) = \mathbf{131.93\ \text{dB}}$$

        *(倘若 AGV 要回传 $4\text{K}$ 高清激光点云流，被迫占满 $50$ 个 PRB = $9\ \text{MHz}$，热噪声瞬间抬高 $10\log_{10}(9/0.72) = 10.97\ \text{dB}$，$\text{MAPL}_{\text{UL}}$ 暴跌至 **$120.96\ \text{dB}$**，比下行整整短了 **$13.03\ \text{dB}$**！)*

3. **折算真实非视距（3GPP TR 38.901 UMi-Street Canyon NLOS）覆盖半径**：
    代入 3GPP $3.6\ \text{GHz}$ 室外微站非视距路损公式 $\text{PL}_{\text{NLOS}}(d) = 22.4 + 35.3\log_{10}(d_{\text{m}}) + 21.3\log_{10}(3.6) = 34.25 + 35.3\log_{10}(d_{\text{m}})$：
    - 下行覆盖半径（$\text{MAPL}_{\text{DL}} = 133.99\ \text{dB}$）：$d_{\text{DL}} = 10^{\frac{133.99 - 34.25}{35.3}} = 10^{2.8255} \approx \mathbf{669\ \text{m}}$；
    - 上行 $500\ \text{kbps}$ 边缘半径（$\text{MAPL}_{\text{UL}} = 131.93\ \text{dB}$）：$d_{\text{UL,500k}} = 10^{\frac{131.93 - 34.25}{35.3}} \approx \mathbf{585\ \text{m}}$；
    - 上行宽带视频（$50$ PRB，$\text{MAPL}_{\text{UL}} = 120.96\ \text{dB}$）：$d_{\text{UL,video}} = 10^{\frac{120.96 - 34.25}{35.3}} = 10^{2.456} \approx \mathbf{286\ \text{m}}$！
    - **工程铁律**：$3.5\ \text{GHz}$ 工业专网站距规划**绝不能按基站下行满格信号画圈**，上行视频/传感器并发带宽才是决定站间距（此处双站交叠站距应取 $\approx 1.5 \times 286 \approx 430\ \text{m}$）的硬上限。

---

## 4. 工业现场无线接入方案横向对比

| 评估指标 | 企业级 Wi-Fi 6/6E (802.11ax) | CBRS 私有 LTE / 5G (Band 48 / n48) | 运营商公网 5G 专网切片 |
| --- | --- | --- | --- |
| **频谱与干扰控制** | 免授权 ISM，多系统随机退避抢占 | 三层授权协调（SAS 保护 PAL，GAA 同区协调） | 运营商独占授权频谱，抗外部干扰最强 |
| **移动切换机制与中断** | 终端自主触发，常见断流 $50\text{–}300\ \text{ms}$ | 基站测量控制硬切换，稳定 **$15\text{–}35\ \text{ms}$** | 基站主控切换，但厂内覆盖死角依赖运营商补盲 |
| **室外单站覆盖半径** | $50\ \text{m} \sim 120\ \text{m}$（低 EIRP 限制） | **$300\ \text{m} \sim 1.5\ \text{km}$**（Cat B 最高 $47\ \text{dBm}/10\ \text{MHz}$） | $500\ \text{m} \sim 2\ \text{km}$ |
| **终端物联网生态** | 原生丰富（ESP32 / 扫码枪），高功耗 | Cat-1 bis / Cat-4 / 5G RedCap 工业网关与 AGV 模组（需支持 Band 48） | 标准全频段模组，按卡按月缴租费 |
| **数据不出园区与断外网生存** | 100% 本地生存 | 本地核心网可内网自治，**但公网断联超时会导致 SAS 心跳过期强制关停射频！** | 除非购买昂贵本地 UPF 下沉，否则强依赖外网 |

---

## 5. 真实失效边界与工程踩坑点

1. **外网断联引发 SAS 心跳超时（`transmitExpireTime` 熔断停网）**：
    这是 CBRS 最容易在工业现场酿成停产事故的隐蔽陷阱！根据 FCC Part 96 规定，CBSD 每次心跳拿到的发射租约 `transmitExpireTime` 通常只有 **$240\ \text{s}$（沿海动态保护区 DPA 附近）至数小时**。如果工厂互联网出口光纤被施工挖断，虽然本地私有核心网与 PLC 全在厂内，但 **CBSD 连不上云端 SAS 续期心跳，倒计时归零后基站必须依法自动关闭射频功放**，导致全厂 AGV 集体掉线！工程上在沿海 DPA 区必须配置双路由备份外网（如卫星/异网蜂窝备份回传仅跑几 kbps 的 SAS 心跳），或选用带冗余双频（如 CBRS + Wi-Fi 热备切换）的车载网关。
2. **邻厂 GAA 同频 TDD 上下行时隙失步自相残杀（TDD Cross-Link Interference）**：
    CBRS 全频段均为 **TDD（时分双工）**。如果隔壁仓库也部署了免牌照 GAA 基站，一家配 TDD 上下行时隙比 `DL:UL = 3:1` 且未开启 GPS/PTP 帧头严格时间同步，就会出现“邻站 Cat B $47\ \text{dBm}$ 大功率发下行瞬间，本站正在高灵敏度收上行”的**基站对基站（BS-to-BS）视距强阻塞**，直接把本站上行底噪抬高 $40\ \text{dB}$。所有相邻 CBRS 专网必须严格对齐 WInnForum 规定的通用 TDD 帧配置与 GPS 1PPS 相位。
3. **非海量微功耗传感网替代品**：
    LTE Band 48 并不普遍支持超窄带 NB-IoT 独立部署（CBRS 最小授权粒度与 TDD 帧结构主要面向宽带 LTE / 5G NR RedCap），终端模组成本（数十美元）与待机功耗远高于纽扣电池传感器。厂内温湿度/阀门微功耗节点仍应走 LoRa / Wirepas / BLE 汇聚到边缘网关，再由 CBRS 承载移动回传与实时控制。

---

## 参考文献

1. Federal Communications Commission (FCC), *Title 47 CFR Part 96 — Citizens Broadband Radio Service*, Electronic Code of Federal Regulations, 2015–2023.
2. Wireless Innovation Forum (WInnForum), *Signaling Protocols and Procedures for Citizens Broadband Radio Service (CBRS): SAS - CBSD Interface Technical Specification (WINNF-TS-0016)*, V1.2.5, 2020.
3. 3GPP TS 36.101 / TS 38.101-1, *User Equipment (UE) Radio Transmission and Reception (E-UTRA Band 48 / NR Band n48)*, Release 17, 2022.
4. 3GPP TR 38.901, *Study on Channel Model for Frequencies from 0.5 to 100 GHz*, V17.0.0, Mar. 2022.
5. M. M. Sohul, M. Yao, T. Yang, and J. H. Reed, "Spectrum Access System for the Citizen Broadband Radio Service," *IEEE Communications Magazine*, vol. 53, no. 7, pp. 18–25, July 2015.
