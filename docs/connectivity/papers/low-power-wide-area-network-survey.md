---
schema_version: '1.0'
id: low-power-wide-area-network-survey
title: 低功耗广域网LPWAN技术综合综述
layer: 2
content_type: survey
difficulty: beginner
reading_time: 22
prerequisites: UNKNOWN
tags:
  - LPWAN
  - LoRaWAN
  - NB-IoT
  - LTE-M
  - Sigfox
  - 免许可频谱
  - mMTC
---
# 低功耗广域网LPWAN技术综合综述

在 2013 年以前，广域物联网连接长期卡在一个尴尬的“工程真空带”里：一边是以 Wi-Fi、BLE（低功耗蓝牙）和 Zigbee（IEEE 802.15.4）为代表的局域短距无线技术，虽然模组便宜、功耗可控，但单跳室外覆盖只有几十到一百米，想覆盖一片 $20\,\text{km}^2$ 的灌区或整座城市的十万只地下井盖，就得布置成千上万个极其脆弱的多跳中继路由器；另一边是以 2G（GSM/GPRS）和 4G LTE（Cat-4）为代表的传统宽带蜂窝网，虽然覆盖无处不在，但它们从物理层帧结构到核心网心跳保活都是为智能手机高速上网设计的——峰值发射电流高达 $1.5\sim 2.0\text{ A}$，周期性寻呼与位置更新几天就能抽干电池，模组与专利授权成本更是动辄数十美元，而且全球运营商正加速清退 2G/3G 频谱。

然而，以智能水气热表、环境传感、智慧停车地磁和货运资产追踪为代表的**大规模机器类通信（massive Machine-Type Communications, mMTC）**，有着与人类手机完全相反的流量基因：**单包有效数据极小（每次 $8\sim 64\text{ Bytes}$）、上报极度稀疏（每小时甚至每天仅 1～24 次）、对百毫秒级延迟不敏感，但硬性要求单跳穿透地下室覆盖数公里（最大耦合损耗 $\text{MCL} \ge 155\text{ dB}$）、单颗锂电池免维护服役 5～10 年、通信模组 BOM 压进 2～6 美元**。**低功耗广域网（Low-Power Wide-Area Network, LPWAN）** 正是通过在信息论香农公式上做极致的**“砍速率换距离、砍同步换深睡”**交易，精准填补这一象限的无线通信家族。

---

## 1. 信息论第一性原理：LPWAN 如何凭空多拿 $35\text{ dB}$ 链路预算？

为什么传统 2.4 GHz Wi-Fi（$20\text{ MHz}$ 带宽）的接收灵敏度只有 $-82\sim -90\text{ dBm}$，而各类 LPWAN 能把灵敏度一举推向 **$-137 \sim -148\text{ dBm}$**（在接收功率低出整整十万倍的微弱电磁场下照常解码）？答案直接写在**香农-哈特利信道容量公式（Shannon-Hartley Theorem）**与**热噪声底公式**里：

$$C = BW \cdot \log_2\!\left(1 + \frac{P_{\text{rx}}}{N_0 \cdot BW}\right), \qquad N_{\text{thermal}} = k_B T_0 \cdot BW$$

式中 $P_{\text{rx}}$ 为接收信号功率（$\text{W}$），$N_0 = k_B T_0 \approx 4.00\times 10^{-21}\text{ W/Hz}$（即室温 $290\text{ K}$ 下著名的 **$-174\text{ dBm/Hz}$** 单边功率谱密度），$BW$ 为信道带宽（$\text{Hz}$）。若系统只需要传输极低的信息比特率 $R_b \le C$（例如把速率从 Wi-Fi 的 $50\text{ Mbps}$ 砍掉五个数量级降至 **$250\text{ bps}$**），每传输 1 个比特所能积累的信号能量 $E_b = \frac{P_{\text{rx}}}{R_b}$ 就会在相同功率下暴涨 **$200{,}000\text{ 倍}$（$+53\text{ dB}$）**！

围绕“如何在硬件低成本晶振和强干扰现实下兑现这份 $+53\text{ dB}$ 能量红利”，全球 LPWAN 演化出了四条截然不同的物理层技术流派：

```text
                        [香农低速率换高灵敏度 (MCL >= 155 dB) 四大物理层实现流派]
                                                   │
       ┌──────────────────────┬────────────────────┴───────────────────┬──────────────────────┐
       ▼                      ▼                                        ▼                      ▼
1) 超窄带压噪底 (UNB)   2) 啁啾扩频积分 (CSS)                  3) 电报分割时频跳变      4) 授权蜂窝窄带+重传
 • 带宽压至 100~600 Hz   • 125 kHz 宽带线性扫频                 • 1/3 FEC 拆 24 个微子包 • 180kHz/1.4MHz 同步调度
 • 噪底直降至 -154 dBm   • 2^SF 相干 FFT 处理增益               • 时频伪随机跳变抗 50%   • +23 dBm 大功率 + HARQ
 • 终端极简，下行极弱    • 抗晶振频偏与多径，可建私网             突发工业电弧擦除         最多 128/2048 次重传合并
 [代表: Sigfox, NB-Fi]   [代表: LoRa / LoRaWAN]                 [代表: MIOTY TS103357]   [代表: NB-IoT, LTE-M]
```

---

## 2. 全球主流 LPWAN 协议谱系深度解剖与全景参数矩阵

按**频谱牌照属性**，整个 LPWAN 阵营严格划分为**免许可 Sub-GHz ISM 阵营**与**3GPP 运营商授权蜂窝阵营**两大板块：

### 2.1 免许可 Sub-GHz 阵营（LoRaWAN、Sigfox、MIOTY、Wi-SUN）

工作在各国免费开放的短距离微功率频段（欧洲 $863\sim 870\text{ MHz}$，北美 $902\sim 928\text{ MHz}$，中国 $470\sim 510\text{ MHz}$ 等）：
1. **LoRa / LoRaWAN**：物理层采用 Semtech 专有的 **CSS 啁啾扩频**，MAC 层由开放的 LoRa Alliance 标准化（*TS001-1.0.4*）。通过 `SF7`～`SF12` 六档扩频因子在 $5.47\text{ kbps}$（$-124.5\text{ dBm}$）与 $293\text{ bps}$（$-137\text{ dBm}$）间动态滑动（ADR），采用星型无连接纯 ALOHA 接入并划分 Class A/B/C 三级下行窗口。最大核心壁垒是**企业可自主买网关搭开源 ChirpStack 专网，数据主权 100% 私有且零年租**。
2. **Sigfox（0G UNB）** 与 **NB-Fi**：采用 $100\text{ Hz}$（欧区）/$600\text{ Hz}$（美区）**超窄带 DBPSK** 调制，无信道握手，终端在 $192\text{ kHz}$ 运营带宽内随机挑 3 个微频点盲发 3 遍，基站用宽带 SDR 统一捕获上云解调。终端射频协议栈极度精简，但被每天最多 140 条 $12\text{ B}$ 上行、4 条 $8\text{ B}$ 下行的硬天花板锁死在纯单向状态上报场景。
3. **MIOTY（ETSI TS 103 357 电报分割 TSMA）**：源自德国 Fraunhofer IIS，将一帧报文经 $1/3$ 卷积编码后撕成 **24 个时长仅 $\sim 15\text{ ms}$ 的窄带微子包**，在数秒窗口内跨时间和频率伪随机跳变发送；只要任意收到约一半子包就能完整恢复原报文，专克重工业厂房强脉冲干扰与高密度免许可同频碰撞。
4. **Wi-SUN FAN（IEEE 802.15.4g/e）**：与其他单跳星型 LPWAN 不同，Wi-SUN 采用 Sub-GHz 跳频 FSK/OFDM（速率 $50\sim 300\text{ kbps}$）结合 **IPv6 RPL 自愈多跳 Mesh 路由**，在北美、日本和印度智能电网（AMI 电表有市电支撑可当常开 Mesh 路由节点）占据主导地位，但路由节点待机电流大，不适合全网纯电池节点。

### 2.2 3GPP 授权蜂窝阵营（NB-IoT 与 LTE-M / eMTC）

3GPP 在 Release 13（2016）彻底重构了 LTE 物理层，砍掉双天线 MIMO、高阶 64-QAM 与宽带射频，推出两款互补的窄带蜂窝制式，并引入 **PSM（省电深睡态，电流 $< 3\,\mu\text{A}$，最长可睡 310 小时免寻呼）** 与 **eDRX（扩展非连续寻呼接收）**：
1. **NB-IoT（Cat-NB1 / Rel-14 Cat-NB2）**：仅占用 **$180\text{ kHz}$** 净带宽（正好塞进一个 LTE PRB 资源块内 In-band、LTE 边缘保护带 Guard-band、或重耕清退出来的单载波 $200\text{ kHz}$ GSM 频点 Standalone！）。上行支持 $15\text{ kHz}$ 多音或 **$3.75\text{ kHz}$ 极窄单音**，依靠 $+23\text{ dBm}$ 终端功率与基站最多 **128 次上行 / 2048 次下行重传合并（CE Level 0/1/2）** 将最大耦合损耗推上 **$164\text{ dB}$** 巅峰，是中国及欧洲地下智能水气表与烟感的绝对主力。缺点是不支持连接态基站切换（高速移动会掉线重选）且无语音能力。
2. **LTE-M（Cat-M1 / eMTC）**：占用 **$1.4\text{ MHz}$**（6 个 LTE PRB）带宽，半双工/全双工 FDD/TDD，速率高达 $375\text{ kbps}\sim 1\text{ Mbps}$（Rel-14 更高），最大耦合损耗 $155.7\text{ dB}$。**完整保留了连接态跨基站无缝切换（Handover）与 VoLTE 语音通话**——电梯应急报警对讲按钮、跨省冷链物流车追踪器与可穿戴医疗手环非它莫属。

### 2.3 五大代表制式硬核工程参数总表

| 工程评估维度 | LoRaWAN (TS001) | Sigfox (0G UNB) | MIOTY (TS 103 357) | NB-IoT (3GPPNB1/2) | LTE-M (3GPP Cat-M1) |
|---|---|---|---|---|---|
| **频谱与干扰管制** | 免许可 ISM（占空比/驻留限制） | 免许可 ISM（占空比限制） | 免许可 ISM（占空比限制） | **运营商授权独占频谱** | **运营商授权独占频谱** |
| **信道带宽** | $125 / 250 / 500\text{ kHz}$ | $100\text{ Hz}$ / $600\text{ Hz}$ | 子包 $\sim 2.4\text{ kHz}$（跨带跳频） | **$180\text{ kHz}$** | **$1.4\text{ MHz}$** |
| **物理层速率范围** | $0.29 \sim 50\text{ kbps}$ | $100 / 600\text{ bps}$ | 有效约 $400\sim 512\text{ bps}$ | $20 \sim 127\text{ kbps}$ | **$375\text{ kbps} \sim 1\text{ Mbps}$** |
| **最大耦合损耗 MCL** | $154 \sim 157\text{ dB}$ | $158 \sim 162\text{ dB}$ | $\sim 156 \sim 160\text{ dB}$ | **$164\text{ dB}$**（深覆盖冠军） | $155.7\text{ dB}$ |
| **单帧最大净荷** | $11 \sim 242\text{ B}$ | 上行 $12\text{ B}$ / 下行 $8\text{ B}$ | 单电报典型 $10 \sim 96\text{ B}$（可扩展） | $1600\text{ B}$（原生 IP/Non-IP） | 标准 IP MTU（$1500\text{ B}$） |
| **高速车载移动切换** | 弱（需关 ADR，纯广播） | 弱（$6\text{ s}$ 长帧惧多普勒） | 强（短子包抗 $120\text{ km/h}$ 多普勒） | 弱（仅空闲态小区重选） | **极强（连接态基站无缝切换）** |
| **语音与大包 OTA** | 无语音；组播差分 FUOTA | 无语音；**不支持 OTA** | 无语音；下行受限 | 无语音；支持单播差分 OTA | **支持 VoLTE 语音 + 高速 OTA** |
| **私有专网自主权** | **极强（生态最成熟）** | 无（运营商专营） | 强（工业私有基站） | 弱（需运营商核心网/专网牌照） | 弱（依赖蜂窝运营商） |

---

## 3. 前沿演进与不跳步手算：卫星直连 LPWAN（IoT-NTN / LR-FHSS）如何打穿 600 公里太空？

进入 2023～2026 年，地面 LPWAN 正在经历两场深刻演进：一端是在 5G NR 中端市场由 **3GPP Rel-17/18 RedCap（Reduced Capability，$20\text{ MHz}$ 带宽）与 eRedCap（$10\text{ Mbps}$ 限速）** 承接工业摄像头与电力差动保护，与继续演进服务百亿超低功耗表计的 **NB-IoT / LTE-M（已正式纳入 IMT-2020 5G mMTC 标准拼图）** 形成高低搭配；另一端则是彻底消灭海洋、沙漠、森林地面无基站盲区的**低轨卫星直连物联网（Direct-to-Satellite IoT）**——包括 **3GPP Rel-17 IoT-NTN（卫星版 NB-IoT/eMTC）** 与 Semtech 新增的 **LR-FHSS（Long Range Frequency Hopping Spread Spectrum，帧内高速跳频物理层，已写入 LoRaWAN `RP002` 为 `DR8~DR11`）**！

很多人觉得不可思议：**地面传 2 公里都吃力的毫瓦级电池传感器，不换大锅盖抛物面天线，凭什么直接射穿 $600\text{ km}$ 高空的低轨卫星（LEO）？** 我们亲手用链路预算公式算一遍真相就水落石出了！

### 3.1 不跳步手算：地面 $20\text{ dBm}$ 物联网标签直连 $600\text{ km}$ 低轨卫星链路预算

设一颗轨道高度 $H = 600\text{ km}$ 的低轨物联网立方星（如 Lacuna Space 或 3GPP S-band/UHF NTN 实验星）以仰角 $\theta = 30^\circ$ 掠过沙漠油井传感器上空，此时星地斜距（Slant Range）约为 $d = \mathbf{1050\text{ km}}$，工作于欧洲卫星物联网 UHF/S 邻近频段或 Sub-GHz $f = 868\text{ MHz}$：

1. **为什么太空 $1050\text{ km}$ 的路径损耗竟然和地面城区 $1.8\text{ km}$ 差不多？！**
   - 地面城区（Okumura-Hata 模型）电磁波贴着楼群和泥土掠射，损耗按距离的 **$3.5\sim 4.0$ 次方**（$35\sim 40\log_{10} d$）外加 $22\text{ dB}$ 墙体阻挡暴涨；
   - 而**传感器朝向天空发射是 $100\%$ 纯净视距自由空间（仅穿过薄薄一层对 Sub-GHz 几乎零吸收的对流层与电离层，大气与极化损耗 $L_{\text{atm+pol}} \approx 2.5\text{ dB}$）**，严格服从平方反比（$20\log_{10} d$）！代入自由空间公式算 $d = 1050\text{ km}$，$f = 868\text{ MHz}$：

$$\text{FSPL}_{\text{LEO}}(1050\text{ km}) = 32.45 + 20\log_{10}(868) + 20\log_{10}(1050) = 32.45 + 58.77 + 60.42 = \mathbf{151.64\text{ dB}}$$

   看到这个数字没有？**$1050\text{ km}$ 太空视距的自由空间损耗只有 $151.64\text{ dB}$**——比我们在《链路预算》一文里算的“距离 $920\text{ m}$ 地下一层水表间（$118\text{ dB} + 22\text{ dB}\text{穿墙} + 10.3\text{ dB}\text{阴影} = 150.3\text{ dB}$）”仅仅高出 **$1.3\text{ dB}$**！
2. **闭合星地收支账单**：
   - 地面传感器采用 `SX1262 / LR1120` 发射功率 $P_{\text{tx}} = +20\text{ dBm}$，朝天贴片圆极化天线增益 $G_{\text{tx}} = +2.0\text{ dBi}$（$\text{EIRP} = +22.0\text{ dBm}$）；
   - 低轨卫星星载相控阵/螺旋定向接收波束增益 $G_{\text{rx,sat}} = +12.0\text{ dBi}$，太空背景冷空噪声温度低使星载低噪放等效灵敏度（在 `LR-FHSS DR8: CR=1/3`, 有效码率 $162\text{ bps}$, 占用带宽 $488\text{ Hz}$ 跳频栅格下）达到 $S_{\text{rx,sat}} = \mathbf{-139.0\text{ dBm}}$；
   - 扣除大气闪烁、圆极化失配与星下点边缘波束滚降损耗 $L_{\text{extra}} = 5.5\text{ dB}$，星载接收机端口实收功率与链路净余量为：

$$P_{\text{rx,sat}} = 22.0 - 151.64 - 5.5 + 12.0 = \mathbf{-123.14\text{ dBm}}$$

$$M_{\text{margin, LEO}} = -123.14 - (-139.0) = \mathbf{+15.86\text{ dB}} > 0\text{ dB}\quad (\text{链路稳健闭合！})$$

3. **真正的星地拦路虎不是距离，而是“单星覆盖百万终端同频碰撞”与“每秒 $7.5\text{ km}$ 高速多普勒”**：
   - 一颗 $600\text{ km}$ 卫星的波束脚印直径横跨 **$1500\text{ km}$**（半个西欧的所有传感器同时暴露在同一颗星载网关视野下！），传统 8 通道 LoRa CSS 瞬间就会撞得粉碎。这正是 Semtech 发明 **LR-FHSS** 的原因：把帧头复制 3 份，把载荷切成每隔 $50\sim 100\text{ ms}$ 在 $137\text{ kHz} / 336\text{ kHz}$ 宽带内伪随机跳变的 $488\text{ Hz}$ 极窄带 GMSK 跳频脉冲，使单颗卫星单波束理论并发容量跃升一个数量级以上；
   - 同时低轨卫星以 $v_{\text{sat}} \approx 7.56\text{ km/s}$ 高速飞掠，在 $2\text{ GHz}$ S 频段（3GPP IoT-NTN）产生高达 **$\pm 45\text{ kHz}$ 的巨幅多普勒频移**与剧烈多普勒变化率，3GPP Rel-17 IoT-NTN 规定终端必须借助本地 GNSS 位置加上广播下发的**卫星星历（Ephemeris）**在发射前主动做**多普勒预补偿与长达数十毫秒的定时提前量（Timing Advance）预置**，否则基站根本无法在 $3.75\text{ kHz}$ 子载波栅格内对齐解调！

---

## 4. 真实失效边界与跨周期技术选型铁律

1. **免许可频谱“公地悲剧（Tragedy of the Commons）”底线**：
   无论 LoRa 啁啾扩频还是 MIOTY 电报分割多么抗干扰，免许可 ISM 频段在法律上遵循“不对任何使用者提供免干扰保护”原则。一旦同城竞争对手或邻近物流园在同一 $470 / 868 / 915\text{ MHz}$ 频段无序架设高功率定频数传电台，无线底噪抬升 $10\text{ dB}$ 即可让原本覆盖半径腰斩。**凡涉及市政燃气紧急切断、电网配网自动化、消防联动等具有法律责任的计费与生命安全底线业务，必须优先评估授权频谱（NB-IoT / LTE-M / 电力 230MHz 专网），或为免许可私网保留双网关高频宏分集余量**。
2. **电信代际退网风险（从 2G/3G 退网血泪看 10 年表计生命周期）**：
   水气表的设计入户服役周期长达 $8 \sim 12\text{ 年}$。过去十年全球数千万只 2G GPRS 水表在电池还有一半电时，因运营商清退 GSM 频谱被迫提前人工上门拆表更换。选型蜂窝 LPWAN 时必须核查目标国家运营商的代际路线（例如北美 AT&T/Verizon 主力押注 LTE-M，中国三大运营商将 NB-IoT + Cat.1 bis 作为彻底承接 2G 退网的十年基石，而在跨国海运集装箱上应采用 **`LTE-M / NB-IoT + Sub-GHz LoRa` 多模单芯片或 eSIM 多运营商切换方案**）。
3. **选型漏斗四步速判法**：
   - **第一问（动不动 & 要不要语音/大流量？）**：时速 $> 40\text{ km/h}$ 连续连接态追踪、电梯语音或单包百 KB 频繁下发 $\implies$ 直接锁死 **LTE-M（或国内 4G Cat.1 bis）**；
   - **第二问（散不散 & 穿不穿深井？）**：全市零散分布无法自己去每栋楼架网关，且位于地下室井盖下 $\implies$ 直接锁死 **NB-IoT**；
   - **第三问（有没有基站 & 要不要私有零月租？）**：封闭工厂/矿山/农林牧场/校园集中部署 $> 300$ 点，要求数据不出内网且免十年卡费 $\implies$ 自建 **LoRaWAN 私网**（强电弧重工业车间可同步实测对比 **MIOTY**）；
   - **第四问（是不是远洋荒漠无人区？）**：地面彻底无铁塔且每天仅报 1～4 条几十字节状态 $\implies$ 评估 **3GPP Rel-17 IoT-NTN 或 LoRa LR-FHSS 卫星直连（过顶存储转发延迟分钟至小时级）**。

## 参考文献

[1] U. Raza, P. Kulkarni, and M. Sooriyabandara, "Low Power Wide Area Networks: An Overview," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 2, pp. 855–873, 2nd Quart. 2017.
[2] M. Centenaro, L. Vangelista, A. Zanella, and M. Zorzi, "Long-Range Communications in Unlicensed Bands: The Rising Stars in the IoT and Smart City Scenarios," *IEEE Wireless Communications*, vol. 23, no. 5, pp. 60–67, Oct. 2016.
[3] 3GPP, "Cellular System Support for Ultra-Low Complexity and Low Throughput Internet of Things (CIoT)," Technical Report TR 45.820, V13.1.0, Nov. 2015.
[4] 3GPP, "Solutions for NR to Support Non-Terrestrial Networks (NTN) / NB-IoT and eMTC Support for NTN," Technical Report TR 36.763, V17.0.0, Release 17, 2021.
[5] G. Boquet et al., "LR-FHSS: Overview and Performance Analysis," *IEEE Communications Magazine*, vol. 59, no. 3, pp. 30–36, Mar. 2021.
[6] ETSI, *Short Range Devices; Low Throughput Networks (LTN); Protocols for Radio Interface A (Telegram Splitting / MIOTY)*, ETSI TS 103 357 V1.1.1, June 2018.
[7] R. Ratasuk, B. Vejlgaard, N. Mangalvedhe, and A. Ghosh, "NB-IoT System for M2M Communication," in *Proc. IEEE Wireless Communications and Networking Conference (WCNC)*, Doha, Qatar, Apr. 2016, pp. 1–5.
