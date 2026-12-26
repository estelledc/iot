---
schema_version: '1.0'
id: wireless-mbus-smart-metering
title: Wireless M-Bus无线抄表在智能水表中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - mbus-metering-protocol-iot
tags:
  - Wireless M-Bus
  - EN 13757
  - 智能水表
  - Sub-GHz
  - OMS
  - 抄表
  - AES-128
---
# Wireless M-Bus无线抄表在智能水表中的应用

与挂在楼道干燥配电箱、自带 $220\text{ V}$ 市电的智能电表完全不同，市政智能水表（以及户外燃气表、热力表）面对的是公用事业领域最苛刻的三重物理死局：第一，**深井铸铁盖强屏蔽**——水表大量安装在路面以下 $0.5\text{--}1.2\text{ m}$ 的砖混或球墨铸铁表井内，雨季甚至整表泡在积水中，井盖单层穿透衰减高达 $25\text{--}38\text{ dB}$；第二，**12～15 年零换电硬寿命**——为达到 IP68 永久防水防潮，水表采用环氧树脂全灌封工艺，内置一次性锂电池必须在整个法定检定周期（$10\text{--}16\text{ 年}$）内零维护运行；第三，**免年费资产所有权**——部分水务集团管理数百万块水表，难以承担持续十余年的蜂窝流量卡年费与运营商退网（如 2G/3G 清退）换表风险。

欧洲标准化委员会制定的 **Wireless M-Bus（EN 13757-4:2019 物理/链路层 + EN 13757-7:2018 传输/安全层）**[1][2] 配合**开放计量系统规范（Open Metering System, OMS v4.x）**[3]，直接把有线 M-Bus（EN 13757-3）成熟的 `DIF/VIF` 计量数据字典搬上 **Sub-GHz 免许可频段（$868\text{ MHz}$ 与 $169\text{ MHz}$）**。它采用“毫秒级盲发单向电报为主 + 紧跟微窗口按需双向接收为辅”的极简非关联机制，无需入网握手即可同时兼容抄表车路过即收（Walk-by / Drive-by）与路灯杆固定集中器（AMI Fixed Network）双模演进。

## 一、EN 13757-4 模式族与 OMS 加密电报字节结构拆解

### 1. `Mode C1` / `T1` / `N1` 帧封装与 `DIF/VIF` 自描述编码
Wireless M-Bus 抛弃了复杂的关联状态机与 IP 协议头，把单帧电报（Telegram）压缩到 $30\text{--}80\text{ Bytes}$，使得单次发射在 $100\text{ kbps}$ 下仅需 **$3\text{--}6\text{ ms}$** 即可收工关射频[1][3]。以现代水表最主流的 **EN 13757-4 Mode C（Format B 紧凑 CRC 帧）+ OMS Security Profile A/B（Mode 5 或 Mode 7）** 为例，其空中字节布局如下：

```text
|<-- PHY 头 -->|<------------------- DLL 链路层头 (10 B) ------------------->|<-------- EN 13757-7 传输与安全头 -------->|<------- AES-128 密文区 ------->|<- 尾 ->|
+--------------+-----+-----+-------+------------------------+---------+------+------+--------+--------+------------------+-------------------------------+--------+
| Preamble+Sync|  L  |  C  |   M   | A-Field (6B 唯一身份)  |   CI    | Acc# | Stat | Config | DynInit| Auth Tag (Mode7) | 0x2F 0x2F + DIF/VIF 计量记录  |  CRC   |
| (40b: 0101..)| 1 B | 1 B |  2 B  | 4B BCD表号+1B版本+1B类 |   1 B   | 1 B  | 1 B  |  2 B   | (可选) | (CMAC 8B, 可选)  | (16 B 整数倍块, CBC/CTR 加密) |  2 B   |
+--------------+-----+-----+-------+------------------------+---------+------+------+--------+--------+------------------+-------------------------------+--------+
  * C-Field = 0x44 (SND-NR: 无应答主动上报);  A-Field 末字节 Device Type = 0x07 代表冷水表 (Water Meter)
  * Config Word 指明加密模式: Mode 5 = AES-128-CBC (由 M+A+Acc# 拼出 16B IV); Mode 7 = AES-128-CBC + AES-CMAC 消息认证 + 按表派生会话密钥
  * 解密后首两字节固定为验证魔数 0x2F 0x2F (集中器借此秒判密钥是否正确!), 紧随 DIF=0x04 (32-bit Int), VIF=0x13 (Volume in 10^-3 m^3 = 升)
```

- **单向（`1` 后缀，如 `T1` / `C1` / `N1`）vs 双向（`2` 后缀，如 `T2` / `C2` / `N2`）**：单向表发完即立刻断电深睡，硬件甚至可以省掉接收链路；双向表（OMS Primary Communication）在每发完一帧（或每隔 $K$ 帧置位双向标志）后的精确微秒偏移处（如 Mode C2 慢速响应窗在发包结束后 $1.0\text{ s}$ 或 $5\text{ ms}$ 快速窗）打开 **$2\text{--}5\text{ ms}$ 的极窄前导检测窗**。若集中器没有待下发的关阀、改周期或换密钥指令，水表探测不到前导码立即闭窗深睡；一旦探测到同步头才拉长接收窗收完下行帧[1][3]。

### 2. 四大核心空口模式（S / T / C / N）的物理层取舍
- **Mode S（Stationary，$868.30\text{ MHz}$）**：早期模式，速率 $32.768\text{ kbps}$，采用曼彻斯特（Manchester）编码（每 1 比特拆成 2 个码片，频谱效率减半），空口时间较长，现逐步被 Mode C 取代。
- **Mode T（Frequent Transmit，$868.95\text{ MHz}$）**：专为高速行驶的抄表车（Drive-by，车速 $50\text{ km/h}$ 掠过表井窗口仅数秒）设计，每十余秒发一次短帧；上行速率提至 $100\text{ kbps}$，采用 `3-out-of-6` 编码（折合有效净码率 $66.7\text{ kbps}$），允许接收机容忍高达 $\pm 12\%$ 的廉价晶振波特率容差[1][5]。
- **Mode C（Compact，$868.95\text{ MHz}$）**：现代主力模式！同样在 $868.95\text{ MHz}$ 跑 $100\text{ kbps}$ 符号率，但**改用不归零（NRZ）编码，不打折拿满 $100\text{ kbps}$ 净数据率**，并引入特殊前导序列使同一台集中器能同时自动识别同频的 Mode T 与 Mode C 水表，单包空中时间比 Mode T 再省 $33\%$[1][5]。
- **Mode N（Narrowband VHF，$169.400\text{--}169.475\text{ MHz}$）**：专为固定抄表网（Fixed AMI）远距深穿透打造！信道间隔仅 $12.5\text{ kHz}$ / $25\text{ kHz}$，采用 $2.4\text{ kbps}$ / $4.8\text{ kbps}$ GFSK，享受欧洲 CEPT ERC/REC 70-03 特批的 **$+27\text{ dBm}$（$500\text{ mW}$ ERP）** 高发射功率与 VHF 超低绕射损耗[1][4]。

## 二、深井穿透链路预算与 15 年电池/占空比法规不跳步手算

### 1. 算例一：地下铸铁表井 `868 MHz Mode C1` vs `169 MHz Mode N1a` 覆盖半径对比
设水表深埋于路面铸铁井盖下方，天线因受金属水表表壳与潮湿井壁去谐，有效增益 $G_{\text{tx}} = -6.0\text{ dBi}$；路灯杆/楼顶集中器外置全向玻璃钢天线增益 $G_{\text{rx}} = +3.0\text{ dBi}$，预留快衰落与人体车辆遮挡裕度 $M_{\text{fade}} = 12.0\text{ dB}$。对比两种模式的最大可靠通信链路预算（采用城市微蜂窝非视距路径损耗经验指数 $n = 3.2$，即 $L_{\text{path}}(d) = \text{FSPL}(10\text{ m}) + 32 \log_{10}(d / 10\text{ m})$）：

1. **`868.95 MHz Mode C1`（$100\text{ kbps}$ NRZ 2-GFSK）**：
    - 法规发射功率上限 $P_{\text{tx}} = +14.0\text{ dBm}$（$25\text{ mW}$ ERP，ETSI EN 300 220[4]）；
    - 集中器在 $100\text{ kbps}$ 下的接收灵敏度（$\text{PER} \le 1\%$）$S_{\text{rx}} = -106.0\text{ dBm}$；
    - $868\text{ MHz}$ 波长 $\lambda = 0.345\text{ m}$，穿过铸铁井盖缝隙的实测井盖屏蔽损耗 $L_{\text{pit, 868}} = 32.0\text{ dB}$，$10\text{ m}$ 参考自由空间损耗 $\text{FSPL}(10\text{ m}) = 51.2\text{ dB}$；
    - 允许的最大地面传播路径损耗 $L_{\text{max, 868}}$：

        $$L_{\text{max, 868}} = P_{\text{tx}} + G_{\text{tx}} + G_{\text{rx}} - L_{\text{pit, 868}} - M_{\text{fade}} - S_{\text{rx}} = 14 - 6 + 3 - 32 - 12 - (-106) = \mathbf{73.0\text{ dB}}$$

    - 解地面覆盖半径：$51.2 + 32 \log_{10}(d / 10) = 73.0 \implies \log_{10}(d / 10) = \frac{21.8}{32} = 0.681 \implies d_{\text{C1}} \approx \mathbf{48\text{ m}}$（若路面开阔 $n=2.6$ 则约 $70\text{--}120\text{ m}$，非常适合抄表车沿街驶过采集，但若建固定网则每栋楼单元门口都需装中继采集器）。

2. **`169.406 MHz Mode N1a`（$4.8\text{ kbps}$ 4-GFSK / $2.4\text{ kbps}$ GFSK）**：
    - 法规允许最大功率提至 $P_{\text{tx}} = +27.0\text{ dBm}$（$500\text{ mW}$，比 868 MHz 高 $+13\text{ dB}$[4]）；
    - 窄带接收灵敏度深达 $S_{\text{rx}} = -119.0\text{ dBm}$（比 $100\text{ kbps}$ 深 $+13\text{ dB}$）；
    - $169\text{ MHz}$ 波长 $\lambda = 1.77\text{ m}$，井下潮湿土壤吸收与绕射损耗显著减轻（$L_{\text{pit, 169}} \approx 23.0\text{ dB}$，省 $+9\text{ dB}$），且 $10\text{ m}$ 基准空间损耗直降 $20\log_{10}(868.95/169.4) = \mathbf{14.2\text{ dB}}$（$\text{FSPL}(10\text{ m}) = 37.0\text{ dB}$），但小型内置螺旋天线效率略低（$G_{\text{tx}} = -11.0\text{ dBi}$）；
    - 允许的最大地面传播路径损耗：

        $$L_{\text{max, 169}} = 27 - 11 + 3 - 23 - 12 - (-119) = \mathbf{103.0\text{ dB}}$$

    - 解城市非视距覆盖半径：$37.0 + 32 \log_{10}(d / 10) = 103.0 \implies \log_{10}(d / 10) = \frac{66.0}{32} = 2.0625 \implies d_{\text{N1}} \approx \mathbf{1{,}155\text{ m}\ (1.15\text{ km})}$！单台屋顶集中器即可直接打穿半径 1 公里内的地下表井，网关密度下降两个数量级。

### 2. 算例二：ETSI $<0.1\%$ 占空比合规校验与 15 年电池毫安时总账本
设某出口欧洲的超声波冷水表采用 **双向 Mode C2（$868.95\text{ MHz}$, $100\text{ kbps}$ NRZ）**，为了兼容抄表员随时路过抄收，设定每 **$T_{\text{tx\_int}} = 16\text{ s}$（带 $\pm 1.5\text{ s}$ 伪随机抖动防锁步碰撞）** 发送一帧总长 $54\text{ Bytes}$ 的 AES-128 加密报文，且每隔 $4$ 帧（即每 $64\text{ s}$）在发包后开启一次 $3.0\text{ ms}$ 的双向命令监听窗口：

1. **校验欧盟 ETSI EN 300 220-2 频段占空比红线**（$868.7\text{--}869.2\text{ MHz}$ 子带法定每小时最大发射占空比 $\text{DC}_{\max} = \mathbf{0.1\%} = 3.6\text{ s/h}$[4]）：
    - 单帧物理总比特数：$48\text{ bits}$（前导码+同步字）$+ 54 \times 8\text{ bits} = 480\text{ bits}$；
    - 单帧空口驻留时间：$T_{\text{air}} = \frac{480\text{ bits}}{100{,}000\text{ bps}} = \mathbf{4.80\text{ ms}}$；
    - 实际发射占空比：

        $$\text{DC} = \frac{4.80\text{ ms}}{16{,}000\text{ ms}} = 0.00030 = \mathbf{0.030\%} < 0.1\% \quad (\text{完全合规，且留有 } 3.3\text{ 倍重传/告警余量})$$

    *反例警示*：倘若有人把 $16\text{ s}$ 高频广播配置照搬到 $2.4\text{ kbps}$ 的 `169 MHz Mode N1` 上，单包长达 $\frac{480}{2400} = 200\text{ ms}$，占空比将飙至 $\frac{200}{16000} = \mathbf{1.25\%}$，直接超标违规 $12.5$ 倍并把电池半年抽干！因此 `Mode N` 固定网必须将上报间隔拉长至 $15\text{--}60\text{ 分钟}$。

2. **核算 15 年（$15 \times 365.25 \times 24 = 131{,}490\text{ 小时}$）全生命周期电量总账**（基于 Sub-GHz SoC 如 TI CC1312R，$+14\text{ dBm}$ 发射电流 $I_{\text{tx}} = 26.5\text{ mA}$，接收电流 $I_{\text{rx}} = 5.8\text{ mA}$，AES 硬件加密+射频启动过渡每次 $0.025\text{ mA}\cdot\text{s}$；MCU 深睡 + $4\text{ Hz}$ 超声波换能器飞行时间测流底座平均电流 $I_{\text{base}} = 4.2\ \mu\text{A}$）：
    - 单次发射电荷：$Q_{\text{tx}} = 0.025 + 26.5\text{ mA} \times 0.0048\text{ s} = \mathbf{0.1522\text{ mA}\cdot\text{s}}$；
    - 单次双向监听窗电荷（每 $64\text{ s}$ 一次）：$Q_{\text{rx}} = 0.015 + 5.8\text{ mA} \times 0.0030\text{ s} = \mathbf{0.0324\text{ mA}\cdot\text{s}}$；
    - 折合总平均工作电流 $I_{\text{total}}$：

        $$I_{\text{total}} = 4.2\ \mu\text{A} + \frac{152.2\ \mu\text{A}\cdot\text{s}}{16\text{ s}} + \frac{32.4\ \mu\text{A}\cdot\text{s}}{64\text{ s}} = 4.2 + 9.51 + 0.51 = \mathbf{14.22\ \mu\text{A}}$$

    - **15 年累计消耗总电量**：

        $$C_{15\text{yr}} = 14.22 \times 10^{-6}\text{ A} \times 131{,}490\text{ h} = \mathbf{1.870\text{ Ah}\ (1870\text{ mAh})}$$

    - 选用单节 **ER18505（A 型 $3.6\text{ V}$ $4000\text{ mAh}$ 锂亚电池 + 并联脉冲电容，15 年自放电后净可用 $\ge 3100\text{ mAh}$）** 即可留出超过 **$40\%$ 的安全裕度**跑满 15 年免维护周期！

## 三、智能水表三大主流无线接入方案工程对比

| 评估维度 | Wireless M-Bus (Mode C / T) | Wireless M-Bus (Mode N 169 MHz) | LoRaWAN (Class A Sub-GHz) | NB-IoT (3GPP Rel-14/17) |
| :--- | :--- | :--- | :--- | :--- |
| **标准与区域准入** | EN 13757-4 / OMS（欧洲/中东强制主流） | EN 13757-4（欧洲 $169.4\text{ MHz}$ 计量专段） | LoRa Alliance（全球免许可 ISM 频段） | 3GPP 授权蜂窝频段（全球运营商） |
| **物理调制与速率** | 2-GFSK NRZ / 3-of-6，$100\text{ kbps}$ | 2/4-GFSK，$2.4 / 4.8\text{ kbps}$ | Chirp 扩频 CSS，$0.3 \sim 5.5\text{ kbps}$ | 单音/多音 SC-FDMA，$15 \sim 60\text{ kbps}$ |
| **单包空中时间 ($50\text{ B}$)** | **$4.2 \sim 6.5\text{ ms}$**（极短，支持秒级高频发） | $160 \sim 210\text{ ms}$ | $100 \sim 1400\text{ ms}$（SF7～SF12） | $80\text{ ms} \sim 2.5\text{ s}$（含 RRC 建链与重传） |
| **最大耦合损耗 (MCL)** | $\sim 120\text{ dB}$（适合路过抄收或楼栋集中器） | **$\sim 146\text{ dB}$**（$500\text{ mW}$ 高功率深穿透） | $\sim 154\text{ dB}$（高扩频增益） | **$164\text{ dB}$**（授权频段 $+23\text{ dBm}$ 最强穿透） |
| **抄表采集模式** | **Walk-by / Drive-by + 固定网无缝双兼** | 城市屋顶固定网集中抄收 | 自建或园区固定网关 | 免建网关，直连运营商基站（无 Walk-by） |
| **网络资产与年费** | 水务自持终端/集中器，**0 流量年费** | 水务自持集中器，**0 流量年费** | 自建网关 0 流量费（需自维基站） | 按表缴多年资费包，受运营商网络代际演进约束 |

## 四、失效边界与工程避坑清单

1. **纯盲发 ALOHA 碰撞极限（单集中器万表同频饱和）**：`SND-NR` 单向电报为了极致省电，发送前不做载波侦听（No LBT/CCA），本质是纯非时隙 ALOHA（最大理论信道吞吐率仅 $\frac{1}{2e} \approx 18.4\%$）。若一台架在高塔上的高增益 $868.95\text{ MHz}$ 集中器同时覆盖周围 $6{,}000$ 块每 $16\text{ s}$ 发一次 $4.8\text{ ms}$ 电报的水表，归一化信道到达负载 $G = \frac{6000 \times 0.0048}{16} = 1.80$，碰撞概率高达 $1 - e^{-2G} = \mathbf{97.3\%}$！但在这种情况下，因为每块表每小时会重发 $225$ 次，只要任意 1 次没撞上，集中器就能拿到最新累计读数（小时级抄通率依然 $>99.9\%$）；**真正致命的是固件忘记开启 EN 13757-4 强制要求的随机发射间隔抖动**——若同批次两块表晶振高度一致且固定死 $16.000\text{ s}$ 周期，一旦某天相位对齐撞上，接下来几天几千帧将连续锁步重叠碰撞（Persistent Lock-step Collision）直至某块表掉线！标准强制每次发射间隔必须按伪随机序列叠加 $\pm \Delta T$ 偏移[1]。
2. **明文广播或固定密钥泄露住户居家作息隐私**：早期老水表不启用 EN 13757-7 加密或全城共用同一把厂商默认密钥 `001122...`。任何人在小区外挂一根 RTL-SDR 软件无线电棒，就能实时监听整栋楼每户人家几点冲马桶、哪套别墅连续两周零用水（空巢盗窃踩点）！现代招标必须强制启用 **OMS Security Mode 5 或 Mode 7，实行“一表一密（Unique Individual Master Key per Meter）”出厂安全注入**，并在电报头屏蔽任何可反向识别门牌的明文自定义标签[2][3]。
3. **跨国直接套用 $868\text{ MHz}$ / $169\text{ MHz}$ 违反中国等地区无线电法规**：$868\text{ MHz}$ 与 $169.4\text{ MHz}$ 是欧洲 CEPT 免许可计量频段，**在中国境内均非合法民用微功率短距离免许可频段**（中国 $868\text{ MHz}$ 与蜂窝频段紧邻受严格限制，中国智能水表无线微功率合规频段为工信部无〔2019〕256号文规定的 $470\text{--}510\text{ MHz}$ 计量频段，或直接使用运营商 NB-IoT）。国内项目与出海项目必须从射频巴伦匹配、声表滤波器到协议频点彻底分版选型。

## 参考文献

1. CEN, *EN 13757-4:2019: Communication Systems for Meters – Part 4: Wireless M-Bus Communication*, European Committee for Standardization, Jul. 2019.
2. CEN, *EN 13757-7:2018: Communication Systems for Meters – Part 7: Transport and Security Services*, European Committee for Standardization, 2018.
3. OMS-Group e.V., *Open Metering System Specification (OMS-S), Volume 2: Primary Communication*, Issue 4.5.1, Dec. 2023.
4. ETSI, *ETSI EN 300 220-2 V3.2.1: Short Range Devices (SRD) Operating in the Frequency Range 25 MHz to 1000 MHz; Part 2: Harmonised Standard for Access to Radio Spectrum*, Jun. 2018.
5. Texas Instruments, *Wireless M-Bus Protocol Software and RF Performance on CC13x2 / CC112x SimpleLink MCUs*, Application Report SWRA522E, 2021.
