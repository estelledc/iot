---
schema_version: '1.0'
id: lte-cat-m1-vs-nbiot
title: LTE Cat-M1与NB-IoT技术选型决策
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 20
prerequisites:
  - cellular-iot-evolution-2g-5g
  - lpwan-comparison
tags:
  - LTE-M
  - Cat-M1
  - NB-IoT
  - 蜂窝物联网
  - PSM
  - 移动性
  - 双模
---
# LTE Cat-M1与NB-IoT技术选型决策

在蜂窝低功耗广域网（LPWAN）工程立项时，最容易踩的坑是把同在 3GPP Release 13 冻结的 **LTE Cat-M1（又称 LTE-M / eMTC）** 与 **NB-IoT（Cat-NB1/NB2）** 当成“同一类省电窄带卡”。现实中曾有冷链物流团队为了每只模组省下 $2\text{ USD}$ 物料费，给跨省冷藏车装上 NB-IoT 追踪器，结果货车一上高速就每隔两三分钟断连重搜一次，一天之内把三年份的电池电量耗光；反过来，也有智慧水务项目拿北美现成的 Cat-M1 终端下放到深层铸铁水表井，发现现场信号比 NB-IoT 差了近 $8\text{ dB}$，逾两成井底节点彻底无法附着。

这两套标准从物理层子载波宽度、控制信道跳频机制到连接态移动性状态机走的是两条截然不同的技术路线：**Cat-M1 是“在现有 LTE 资源格里做窄带跳频减法”，保留了移动切换、毫秒级交互与 VoLTE 语音能力；NB-IoT 则是“砍掉一切宽带包袱重新设计的 $180\text{ kHz}$ 超窄带管道”，用极致压缩噪声带宽去换 $164\text{ dB}$ 地下极限穿透**。

---

## 1. 物理层资源格与协议能力逐项硬核对决

在 $10\text{ MHz}$ 或 $20\text{ MHz}$ 的宿主 LTE 载波内，Cat-M1 与 NB-IoT 切分时频资源的方式决定了它们一切上层表现的差异：
- **LTE Cat-M1 的“6-PRB 窄带窗跳频”**：宿主 LTE 载波按每 **6 个连续物理资源块（PRB，有效带宽 $6 \times 180\text{ kHz} = 1.08\text{ MHz}$，射频通道标称 $1.4\text{ MHz}$）** 划分为若干个窄带（Narrowband）。Cat-M1 终端的射频本振和 ADC 每次只需盯着其中 $1.4\text{ MHz}$ 窗口收发，但在不同子帧之间可以在整个 $20\text{ MHz}$ LTE 带宽内快速**跨窄带跳频**，从而获得约 $2\sim 3\text{ dB}$ 频率分集增益，并直接使用专属的 `MPDCCH` 进行毫秒级动态调度。
- **NB-IoT 的“单 PRB 锚点钉死”**：整套系统严格锁死在 **$1\text{ PRB} = 180\text{ kHz}$** 内。下行采用 $15\text{ kHz} \times 12$ 子载波 OFDMA；上行除支持 $15\text{ kHz}$ 单音/多音（1/3/6/12-tone）SC-FDMA 外，还独创了 **$3.75\text{ kHz}$ 超窄子载波单音（Single-Tone）** 模式，把终端 $200\text{ mW}$（$+23\text{ dBm}$）的全部发射功率浓缩进 $3.75\text{ kHz}$ 极窄频谱缝隙里，换取极低的热噪声底。

```text
20 MHz 宿主 LTE 载波 (共 100 个 PRB, 总有效带宽 18.0 MHz)
┌─────────────────────────────────────────────────────────────────────────┐
│ PRB 0..5 │ PRB 6..11 │ ... │ PRB 44 (180 kHz) │ ... │ PRB 90..95 │ 96.. │
│[Cat-M1  ]│           │     │  [NB-IoT 锚点]   │     │ [Cat-M1  ] │      │
│ 窄带 #0  │── 跨子帧跳频 ───────────────────────────►│  窄带 #15  │      │
│(1.08 MHz)│                 │ 固定占 1 个 PRB  │     │ (1.08 MHz) │      │
└─────────────────────────────────────────────────────────────────────────┘
```

将两者的底层硬指标拉成对照表（区分 Rel-13 基础版与 Rel-14 增强版）：

| 核心技术维度 | LTE Cat-M1 (Rel-13 / Rel-14 FeMTC) | NB-IoT (Rel-13 Cat-NB1 / Rel-14 Cat-NB2) | 物理根因与工程后果 |
|---|---|---|---|
| **射频与有效信号带宽** | 射频 $1.4\text{ MHz}$ / 有效 $1.08\text{ MHz}$ ($6\text{ PRB}$) | 射频 $200\text{ kHz}$ / 有效 $180\text{ kHz}$ ($1\text{ PRB}$) | 带宽相差 $6$ 倍（$7.78\text{ dB}$ 噪声底差），直接拉开速率与灵敏度 |
| **上行子载波模式** | $15\text{ kHz}$ SC-FDMA（最多 $72$ 子载波） | $15\text{ kHz}$ ($1/3/6/12$ 音) 或 **$3.75\text{ kHz}$ 单音** | $3.75\text{ kHz}$ 单音热噪声底低至 $-138.26\text{ dBm}$，是上行穿井底的王牌 |
| **双工体制** | 半双工 HD-FDD、**全双工 FD-FDD**、TDD | 半双工 HD-FDD（Rel-15 起增补 TDD） | Cat-M1 全双工可边收边发，支撑双向实时语音与高速流水线 |
| **HARQ 进程与峰值吞吐** | 8 进程；FD-FDD 上下行约 **$1.0\text{ Mbps}$**（HD 约 $300\sim 375\text{ kbps}$） | NB1 单进程（DL $26\text{ kbps}$ / UL $62\text{ kbps}$）；NB2 双进程（DL $127\text{ kbps}$ / UL $158\text{ kbps}$） | 单进程停等（Stop-and-Wait）使 NB1 超过 $65\%$ 的空口时间在等确认 |
| **最大耦合损耗 (MCL)** | **$155.7\text{ dB}$**（CE Mode A/B） | **$164.0\text{ dB}$**（CE Level 0/1/2） | NB-IoT 多出 **$8.3\text{ dB}$** 极限穿透余量 |
| **连接态移动性 (Handover)** | **原生支持连接态 X2/S1 切换** | **不支持连接态切换**（仅空闲态重选 / R14 重建） | 高速移动中 NB-IoT 跨小区必断链重附着，功耗与丢包激增 |
| **实时语音 (VoLTE)** | **支持**（RoHC 头压缩 + TTI Bundling） | **不支持**（带宽与时延均无法承载语音帧） | 电梯五方通话、老人防跌倒求救手环只能选 Cat-M1 或 Cat.1 bis |
| **部署灵活性** | 必须嵌入现网 LTE 载波带内 | 支持 **In-band、Guard-band、Standalone** 三种模式 | NB-IoT 可用 $200\text{ kHz}$ 重耕 GSM 零碎频点独立建网 |

---

## 2. 两大关键场景不跳步手算：OTA 固件升级能耗与车载切换黑窗

光看“峰值 $1\text{ Mbps}$ 对比几十 $\text{kbps}$”很容易低估二者在真实工程中的鸿沟。下面针对物联网最高频的两个痛点——**远程固件升级（FOTA）** 与 **跨基站连续移动**，逐笔手算空口耗时与电池库仑消耗。

### 2.1 算例一：下发 $512\text{ KB}$ 固件包（FOTA）的空口耗时与电池电量账本

假设终端主控 + 协议栈需要接收一包压缩后的 $512\text{ KB}$（$524,288\text{ Bytes} = 4,194,304\text{ bits}$）安全补丁，采用物联网标准的 **CoAP Block2 分块传输**（每块净荷 $1024\text{ Bytes}$，共 $512$ 块；每块叠加 CoAP/DTLS/UDP/IPv6/PDCP/RLC 协议头约 $48\text{ Bytes}$，物理层总下行有效比特量 $B_{\text{total}} = 512 \times 1072 \times 8 = \mathbf{4,390,912\text{ bits}}$），工作电压均为 $V_{\text{bat}} = 3.6\text{ V}$：

1. **LTE Cat-M1（常用低成本半双工 HD-FDD，正常覆盖 CE Mode A）**：
   - 在 TS 36.213 中，Cat-M1 单子帧（$1\text{ ms}$）最大下行传输块 $N_{\text{TBS}} = 1000\text{ bits}$。
   - 受半双工收发切换限制，典型 $10\text{ ms}$ 调度周期包含：$1\text{ ms}$ `MPDCCH` 控制调度 $+ 4\text{ ms}$ 连续 `PDSCH` 数据下发（共传 $4000\text{ bits}$）$+ 1\text{ ms}$ 收发转换保护 $+ 1\text{ ms}$ 上行 HARQ-ACK $+ 1\text{ ms}$ 转换保护 $+ 2\text{ ms}$ CoAP 块确认与基站调度间隙，实测稳定应用层吞吐率 $R_{\text{M1}} \approx \mathbf{300\text{ kbps}}$。
   - **总传输耗时**：$T_{\text{M1}} = \dfrac{4.391 \times 10^6\text{ bits}}{300 \times 10^3\text{ bps}} = \mathbf{14.64\text{ s}}$。
   - **消耗电荷与能量**：HD-FDD 收发加权平均电流 $\overline{I}_{\text{M1}} = 95\text{ mA}$，单次 FOTA 消耗电荷 $Q_{\text{M1}} = 0.095\text{ A} \times 14.64\text{ s} = \mathbf{1.39\text{ C}}$（折合 **$0.386\text{ mAh}$**，能量 **$5.01\text{ J}$**）。

2. **NB-IoT Cat-NB1（单进程 HARQ 停等，正常覆盖 CE0 vs 中度遮挡 CE1）**：
   - Cat-NB1 下行最大传输块 $N_{\text{TBS}} = 680\text{ bits}$（占 $3$ 个子帧）。由于只有 **1 个 HARQ 进程**，每发完 $680\text{ bits}$ 必须严格走完：`NPDCCH` ($1\text{ ms}$) $+$ 调度间隔 ($4\text{ ms}$) $+$ `NPDSCH` ($3\text{ ms}$) $+$ 终端译码等待 ($12\text{ ms}$) $+$ `NPUSCH Format 2` 上行 ACK ($2\text{ ms}$) $+$ 再调度间隙 ($2\text{ ms}$) $= \mathbf{24\text{ ms}}$！扣除 NPSS/NSSS/SIB 固定打孔与 CoAP Block2 往返确认后，**CE0 有效吞吐率仅 $R_{\text{NB1,CE0}} \approx 18.5\text{ kbps}$**。
   - **CE0 总耗时与电荷**：$T_{\text{NB1,CE0}} = \dfrac{4.391 \times 10^6}{18.5 \times 10^3} = \mathbf{237.3\text{ s}}$（近 **$4\text{ 分钟}$**）；收发加权电流 $\overline{I}_{\text{NB}} = 62\text{ mA}$，消耗电荷 $Q_{\text{NB1,CE0}} = 0.062 \times 237.3 = \mathbf{14.71\text{ C}}$（**$4.09\text{ mAh}$**，是 Cat-M1 的 **$10.6\text{ 倍}$**！）。
   - **一旦落入地下室 CE1（重复次数 $N_{\text{rep}} = 4$）**：有效吞吐暴跌至 $5.8\text{ kbps}$，单次 FOTA 持续霸占信道 **$T_{\text{NB1,CE1}} = 757\text{ s}$（$12.6\text{ 分钟}$）**，单台设备耗电飙升至 **$46.9\text{ C}$（$13.0\text{ mAh}$）**，同时把整个 $180\text{ kHz}$ 扇区堵死十余分钟！

结论一目了然：**虽然 NB-IoT 瞬时工作电流比 Cat-M1 低 $35\%$，但只要单次交互数据量超过数十 KB，“低速率 × 长空口驻留时间”反而会让 NB-IoT 的每比特能耗（Joules/bit）比 Cat-M1 贵出 10 倍以上**。

### 2.2 算例二：时速 $80\text{ km/h}$ 货车跨小区切换黑窗对比

设冷链车以 $v = 80\text{ km/h} = 22.2\text{ m/s}$ 沿城郊公路行驶，沿途宏/微基站覆盖交叠半径约 $D_{\text{cell}} = 800\text{ m}$，即车辆每 $\frac{800}{22.2} = \mathbf{36.0\text{ s}}$ 跨越一次小区边界：

```text
[LTE Cat-M1 连接态无缝切换 (X2 Handover)]
测量邻区 RSRP (Event A3) ──► 上报 MeasurementReport ──► 源站发 RRCReconfig(mobilityControlInfo)
                                                               │ (空口中断仅 40~80 ms, IP 会话与 TCP 零断开)
                                                               ▼
                                                    目标站 RACH 同步 ──► 继续连续收发

[NB-IoT 连接态跨区崩塌重建流程]
驶出源小区且无连接态切换 ──► SINR 跌破门限连续失步 (N310) ──► 苦等定时器 T310 超时 (1~2 s)
       │
       ▼ 宣告无线链路失败 (RLF)!
扫频同步 NPSS/NSSS ──► 读 MIB-NB / SIB1-NB / SIB2-NB (1.2~3.5 s) ──► NPRACH 随机接入与 RRC 重建
       │
       ▼ 总失联黑窗长达 3.5 ~ 8.0 秒! (每隔 36 秒重演一次，全天射频无法休眠)
```

在 $36\text{ s}$ 跨站周期下，NB-IoT 每分钟要经历近两次完整的“无线链路失败（RLF）$\to$ 系统广播重读 $\to$ 随机接入功率攀升”，不仅导致 TCP/DTLS 超时重传风暴，更使模组长期卡死在高功耗搜网态，日均耗电较静止态激增 **$15\sim 40\text{ 倍}$**。

---

## 3. 全球运营商频谱生态割裂与多模硬件选型

技术指标之外，**目标部署国的运营商现网开网情况**拥有一票否决权：

| 地理区域 | 现网主力蜂窝 LPWAN 制式 | 主力频段 (3GPP Band) | 商业与生态动因 |
|---|---|---|---|
| **中国大陆** | **NB-IoT + LTE Cat.1 bis**（**无商用 Cat-M1**） | Band 8 ($900\text{ MHz}$)、Band 5 ($850\text{ MHz}$)、Band 3 ($1800\text{ MHz}$) | 三大运营商全网建成超百万座 NB-IoT 基站；中速移动/语音需求由本土产业链极成熟的 Cat.1 bis 承接 |
| **北美（美/加）** | **LTE Cat-M1 为主**，NB-IoT 为辅 | Band 12/13 ($700\text{ MHz}$)、Band 2/4/66 | AT&T 与 Verizon 早期即全网开通 Cat-M1 承接 2G/3G 退网的车载、安防报警与可穿戴语音设备 |
| **欧洲** | **NB-IoT 与 Cat-M1 双网并存** | Band 20 ($800\text{ MHz}$)、Band 8 ($900\text{ MHz}$) | 德国电信、Vodafone、Orange 多国同步开通双制式，跨国漫游协议（BCE）正逐步打通 |
| **日本 / 澳洲** | **LTE Cat-M1 与 NB-IoT 并行**（部分运营商关停过低效 NB 网） | Band 1/8/18/19/26/28 ($700\sim 900\text{ MHz}$) | NTT Docomo 曾因业务集中在移动追踪而关停 NB-IoT 聚焦 Cat-M1；Telstra 双网深耕农牧广域覆盖 |

针对跨国出货的全球统一 SKU（如海运集装箱冷链记录仪、出口共享滑板车），工程上普遍采用 **Cat-M1 / NB-IoT（可选配 2G EGPRS 回退）多模单芯片 SiP**（如 Nordic nRF9160/nRF9151、Qualcomm MDM9205/QCX216）：出厂固件通过优选制式列表（`AT+QCFG="iotopmode"` 或 `%XSYSTEMMODE`）设定在北美优先锁 Cat-M1、在欧洲与亚太按覆盖自动回退 NB-IoT。

---

## 4. 工程选型硬核判据与真实失效边界

### 4.1 四步定量选型判据
1. **看安装点的实测耦合损耗（CL）**：若设备装在地下两层管井、全封闭金属配电箱内，路测耦合损耗达到 $156\sim 164\text{ dB}$，**只能选 NB-IoT**（或外引高增益吸盘天线）；
2. **看连接期间的物理位移速度**：只要设备在发包期间处于行驶状态（物流车、两轮车、宠物项圈、穿戴手表），**严禁单上 NB-IoT**——北美/日欧选 **Cat-M1**，中国大陆选 **LTE Cat.1 bis**；
3. **看下行载荷与双向时延**：固件差分包常年 $>100\text{ KB}$、要求秒级响应平台开锁/断电指令或需要 VoLTE 紧急通话，选 **Cat-M1**（国内选 Cat.1 bis）；
4. **看供电与报频上限**：每天 $\le 4$ 次小于 $200\text{ Bytes}$ 的静态上报、无外接电源且要求十年免换电池，选 **NB-IoT + PSM + DoNAS 控制面传输**。

### 4.2 真实失效边界与避坑要点
1. **Cat-M1 VoLTE 在深覆盖（CE Mode B）下的语音崩塌**：
   虽然标准写明 Cat-M1 支持 VoLTE，但 $12.2\text{ kbps}$ AMR 语音帧每 $20\text{ ms}$ 就要产出一包。一旦电梯轿厢或地下室信号恶化触发 CE Mode B（重复数十次），单包空口传输时间直接超过 $40\sim 100\text{ ms}$，语音缓冲队列瞬间溢出断续，实际可用 VoLTE 耦合损耗上限仅为 **$\sim 146\text{ dB}$**（远低于数据报文的 $155.7\text{ dB}$）。
2. **多模模组的全频段天线效率塌陷**：
   全球多模模组要求一根小型内置 FPC/PCB 天线同时覆盖 $698\text{ MHz}$（Band 12/28）至 $2170\text{ MHz}$（Band 1/66）。若终端结构小于 $80\text{ mm}$ 且未设计孔径调谐（Aperture Tuning）电路，$700\text{ MHz}$ 低频段天线辐射效率往往跌至 $-9\sim -12\text{ dB}$（不足 $10\%$），直接把标准省出来的覆盖增益全部赔光。
3. **双模盲扫频导致的首次入网耗电爆炸**：
   若不给多模模组预置目标国家的频段掩码（Band Mask），终端在无信号船舱醒来时会把全球十几个 LTE 频段的 Cat-M1 窄带与 NB-IoT $100\text{ kHz}$ 栅格逐一全扫一遍，单次盲搜耗时可超过 **$3\sim 6\text{ 分钟}$**，消耗逾 $12\text{ C}$ 电荷（顶得上正常 PSM 状态下 **40 天** 的总功耗），固件必须强制实现“锁频段列表 + 指数退避搜网休眠”。

## 参考文献

[1] A. Rico-Alvarino et al., "An Overview of 3GPP Enhancements on Machine to Machine Communications," *IEEE Communications Magazine*, vol. 54, no. 6, pp. 14–21, June 2016.
[2] R. Ratasuk, N. Mangalvedhe, D. Bhatoolaul, and A. Ghosh, "LTE-M Evolution Towards 5G Massive MTC," in *Proc. IEEE Globecom Workshops (GC Wkshps)*, Singapore, Dec. 2017, pp. 1–6.
[3] M. Lauridsen, I. Z. Kovács, P. Mogensen, M. Sørensen, and S. Holst, "Coverage and Capacity Analysis of LTE-M and NB-IoT in a Rural Area," in *Proc. IEEE 84th Vehicular Technology Conference (VTC-Fall)*, Montreal, QC, Canada, Sept. 2016, pp. 1–5.
[4] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA) and Evolved Universal Terrestrial Radio Access Network (E-UTRAN); Overall description; Stage 2," Technical Specification TS 36.300, V17.5.0, 2023.
[5] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); Physical layer procedures," Technical Specification TS 36.213, V17.5.0, 2023.
[6] A. Hoglund et al., "Overview of 3GPP Release 14 Enhanced NB-IoT," *IEEE Network*, vol. 31, no. 6, pp. 16–22, Nov./Dec. 2017.
