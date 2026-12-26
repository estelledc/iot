---
schema_version: '1.0'
id: cellular-iot-evolution-2g-5g
title: 蜂窝IoT演进：从2G到5G的技术路线
layer: 2
content_type: technical_analysis
difficulty: beginner
reading_time: 20
prerequisites: UNKNOWN
tags:
  - 蜂窝IoT
  - NB-IoT
  - LTE-M
  - RedCap
  - 5G-mMTC
  - 2G退网
  - 设备类别
---
# 蜂窝IoT演进：从2G到5G的技术路线

把一颗由单节锂亚硫酰氯（$\text{Li-SOCl}_2$）电池供电的水表或车载追踪器接入全国移动通信网，最直观的做法是直接塞进一张手机通信模组。然而在过去二十五年里，移动通信主航道始终围绕人类智能手机的“百兆至吉比特级高清视频吞吐”狂飙突进：载波带宽从 $200\text{ kHz}$（2G GSM）扩张到 $5\text{ MHz}$（3G WCDMA）、$20\text{ MHz}$（4G LTE），直至 $100\text{ MHz}\sim 400\text{ MHz}$（5G NR）；接收天线也从单根增至 4 根（$4\times 4\text{ MIMO}$）。

对每天只发几十字节遥测报文的物联网终端而言，直接照搬手机基带会产生两道致命物理死结：第一是**射频前端峰值电流与待机漏电击穿电池寿命**；第二是**全带宽基带与双工滤波器推高物料清单（BOM）成本**。蜂窝物联网（Cellular IoT）从 2G GPRS 到 4G NB-IoT/LTE-M/Cat.1 bis、再到 5G RedCap/eRedCap 的全部演进逻辑，本质上是一场**在蜂窝授权频谱上精准做减法与协议栈瘦身**的系统工程。

---

## 1. 四代蜂窝物联网技术断代与协议栈演进脉络

早期机器对机器（Machine-to-Machine, M2M）通信并非专门设计，而是“借道”话音网的空闲时隙（GPRS/EDGE）。随着全球运营商启动 2G/3G 退网（清退黄金低频段 $850/900\text{ MHz}$ 重耕 4G/5G），3GPP 从 Release 12/13 开始正式切出独立于手机高速通道（eMBB）之外的物联网演进树，并在 IMT-2020（5G）框架下形成了低、中、高三档无缝拼接的能力梯队：

```text
[2G/3G 遗产层 (正全面退网)]
  ├── 2G GSM/GPRS/EDGE (200 kHz TDMA, 峰值 85.6~236.8 kbps, PA 突发 +33 dBm / 1.8 A 峰值电流!)
  └── 3G UMTS/HSPA     (5 MHz CDMA, 呼吸效应与空闲态高频寻呼，物联网性价比极低，最早关停)
          │
          ▼ 频谱重耕 (Refarming) 与存量迁移
[4G E-UTRAN 专用物联层 (Rel-8 ~ Rel-14+)]
  ├── 超窄带极简档：NB-IoT (Cat-NB1/NB2, 180 kHz, 半双工, 1Rx, MCL 164 dB, 纳入 5G mMTC)
  ├── 窄带移动语音档：LTE-M  (Cat-M1/M2, 1.4 MHz, 支持连接态切换与 VoLTE, 纳入 5G mMTC)
  └── 中速成熟复用档：LTE Cat.1 bis (Rel-13 单天线许可 + 复用现网 20 MHz LTE 调度，下行 10 Mbps)
          │
          ▼ 核心网向 5GC 演进 (SA 独立组网)
[5G NG-RAN 原生物联层 (Rel-15 ~ Rel-18+)]
  ├── 轻量化中速档：5G RedCap  (Rel-17: FR1 20 MHz, 1R/2R, 64QAM, 可选 HD-FDD, 峰值 ~80-165 Mbps)
  ├── 进一步降本档：5G eRedCap (Rel-18: 保持 20 MHz 射频接入，基带数据限速 10 Mbps)
  └── 旗舰高可靠档：5G eMBB / URLLC (100 MHz, 4R, 256QAM, Mini-slot + PDCP 双发, <1 ms 空口)
```

需要明确一个工程界极易混淆的标准事实：**5G 时代并没有重新发明一套窄带空口来推翻 NB-IoT 和 LTE-M**。3GPP 在 TR 38.913 与向 ITU-R 提交的 IMT-2020 候选技术方案中，直接论证并确认演进版 NB-IoT 与 LTE-M 满足每平方公里 $10^6$ 个连接的海量机器类通信（mMTC）指标，允许二者在 R16/R17 阶段直接接入 5G 核心网（5GC），与原生的 5G NR RedCap 长期并存。

---

## 2. 终端类别（UE Category）硬核射频与基带参数矩阵

3GPP 通过终端类别（UE Category，定义于 TS 36.306 与 TS 38.306）严格锁定芯片基带需要处理的信道带宽、空间流层数、最高调制阶数与双工方式。每一项指标的下调，都直接对应晶圆面积（Die Size）、片上 SRAM 缓冲与射频前端器件的实质削减：

| 终端类别 | 3GPP 起始版本 | 终端射频带宽 | 接收天线数 | 双工体制 | 下行峰值速率 | 上行峰值速率 | 最大耦合损耗 (MCL) | 核心工程定位 |
|---|---|---|---|---|---|---|---|---|
| **GPRS (Class 12)** | GSM R97 | $200\text{ kHz}$ | $1\text{R}$ | TDMA 半双工 | $85.6\text{ kbps}$ | $85.6\text{ kbps}$ | $144\text{ dB}$ | 早期 POS 机、车载定位器（退网清退对象） |
| **LTE Cat-4** | Rel-8 | $20\text{ MHz}$ | $2\text{R}$ | 全双工 FDD / TDD | $150.8\text{ Mbps}$ | $51.0\text{ Mbps}$ | $142.7\text{ dB}$ | 工业路由器、车机热点、高清执法仪 |
| **LTE Cat-1** | Rel-8 | $20\text{ MHz}$ | $2\text{R}$ | 全双工 FDD / TDD | $10.3\text{ Mbps}$ | $5.2\text{ Mbps}$ | $142.7\text{ dB}$ | 早期中速 M2M（因强制双天线成本偏高） |
| **LTE Cat.1 bis** | Rel-13 | $20\text{ MHz}$ | **$1\text{R}$** | 全双工 FDD / TDD | $10.3\text{ Mbps}$ | $5.2\text{ Mbps}$ | $\sim 139.5\text{ dB}$ | 共享充电宝、语音播报喇叭、两轮车定位 |
| **LTE Cat-M1** | Rel-13 | **$1.4\text{ MHz}$** ($6\text{ PRB}$) | $1\text{R}$ | 半双工/全双工 FDD、TDD | $1.0\text{ Mbps}$ (FD) | $1.0\text{ Mbps}$ (FD) | $155.7\text{ dB}$ | 跨区物流追踪、可穿戴设备、电梯应急语音 |
| **Cat-NB1 / NB2** | Rel-13 / 14 | **$180\text{ kHz}$** ($1\text{ PRB}$) | $1\text{R}$ | 半双工 HD-FDD / TDD | $26\text{ / }127\text{ kbps}$ | $62\text{ / }158\text{ kbps}$ | **$164.0\text{ dB}$** | 地下管井水燃气表、智能烟感、固定环境传感 |
| **5G RedCap** | Rel-17 | **$20\text{ MHz}$** (FR1) | $1\text{R}$ 或 $2\text{R}$ | 全双工 / 可选 HD-FDD | $82\text{ / }164\text{ Mbps}$ | $45\text{ \sim }90\text{ Mbps}$ | $\sim 140\text{ dB}$ | 无线工业相机、电力差动/巡检、5G 切片网关 |
| **5G eRedCap** | Rel-18 | $20\text{ MHz}$ (数据 $5\text{ MHz}$) | $1\text{R}$ 或 $2\text{R}$ | 全双工 / 可选 HD-FDD | **$10.0\text{ Mbps}$** | **$10.0\text{ Mbps}$** | $\sim 140\text{ dB}$ | 承接 4G Cat-1 / Cat.1 bis 向 5G SA 平滑演进 |

这里重点剖析为什么 **LTE Cat.1 bis** 能在 2G 退网潮中异军突起：传统 Rel-8 Cat-1 强制要求终端配备 **2 根接收天线（2Rx）**，既占空间又多花一套低噪放（LNA）与声表滤波器（SAW）。3GPP 在 Release 13 的 TS 36.101 中新增了单接收天线（1Rx）射频指标豁免——称为 **Cat.1 bis**。它**不需要运营商升级任何基站软件**，全国已有的数百万座 4G LTE 基站天然支持，模组单价迅速压低至 $3\sim 4\text{ USD}$ 区间，直接接管了无需地下极深覆盖但要求移动性与语音播报的 2G 存量市场。

---

## 3. 核心物理算例：2G 突发电流掉电灾难与频谱重耕容量账本

### 3.1 为什么 2G GSM 模组会直接拉垮物联网原电池？（峰值电流与电容压降手算）

许多工程师误以为 2G 速率慢所以省电，实则恰恰相反。根据 3GPP TS 45.005，GSM900 终端属于 Power Class 4，最大射频发射功率高达 **$P_{\text{TX}} = +33\text{ dBm} = 2.0\text{ W}$**！虽然 GSM 采用 8 时隙 TDMA（单帧时长 $T_{\text{frame}} = 4.615\text{ ms}$，单突发时隙时长 $T_{\text{burst}} = \frac{15}{26}\text{ ms} \approx 576.9\,\mu\text{s}$，占空比仅 $1/8$），但功率放大器（PA）开启瞬间的电流冲击极其恐怖。

设锂亚硫酰氯原电池标称电压 $V_{\text{bat}} = 3.6\text{ V}$，常温老化的内阻 $R_{\text{bat}} = 1.2\,\Omega$（$-20^\circ\text{C}$ 低温钝化后甚至升至 $8\sim 15\,\Omega$），GSM 功放在 $+33\text{ dBm}$ 饱和区的总转换效率 $\eta_{\text{PA}} = 38\%$，收发机基带偏置电流 $I_{\text{BB}} = 0.34\text{ A}$，则突发期瞬时总电流为：

$$I_{\text{peak,2G}} = \frac{P_{\text{TX}}}{\eta_{\text{PA}} \cdot V_{\text{bat}}} + I_{\text{BB}} = \frac{2.0\text{ W}}{0.38 \times 3.6\text{ V}} + 0.34\text{ A} \approx 1.46\text{ A} + 0.34\text{ A} = \mathbf{1.80\text{ A}}$$

若直接由原电池供电，电池内阻产生的瞬时跌落电压高达 $\Delta V = I_{\text{peak,2G}} \cdot R_{\text{bat}} = 1.80 \times 1.2 = \mathbf{2.16\text{ V}}$，供电轨瞬间从 $3.6\text{ V}$ 塌陷至 $1.44\text{ V}$，直接触发模组 $3.1\text{ V}$ 欠压锁定（UVLO）无限重启！为了在 $576.9\,\mu\text{s}$ 突发期内把电压跌落死死摁在 $\Delta V_{\max} \le 0.30\text{ V}$ 以内，并联储能电容（设等效串联电阻 $\text{ESR} = 0.05\,\Omega$）所需的最小电容量 $C_{\min}$ 为：

$$C_{\min} = \frac{I_{\text{peak,2G}} \cdot T_{\text{burst}}}{\Delta V_{\max} - I_{\text{peak,2G}} \cdot \text{ESR}} = \frac{1.80\text{ A} \times 576.9 \times 10^{-6}\text{ s}}{0.30\text{ V} - 1.80\text{ A} \times 0.05\,\Omega} = \frac{1.038 \times 10^{-3}\text{ C}}{0.21\text{ V}} = \mathbf{4945\,\mu\text{F}}$$

在电路板上塞进近 $5000\,\mu\text{F}$ 的大容量低 ESR 钽电容或超级电容（HLC），不仅吞掉巨大体积和 $0.8\sim 1.5\text{ USD}$ 额外成本，电容自身的微安级漏电流还会反噬十年待机预算。

反观 3GPP Rel-13 **NB-IoT / LTE-M**，标准将终端最高发射功率削减 $10\text{ dB}$ 至 **Power Class 3（$+23\text{ dBm} = 0.20\text{ W}$）**，并在 Rel-14 引入 **Power Class 6（$+14\text{ dBm} = 25.1\text{ mW}$）**：
- $+23\text{ dBm}$ 下峰值总电流降至 $I_{\text{peak,NB}} \approx \mathbf{220\text{ mA}}$（仅为 2G 的 **$12.2\%$**），常温原电池压降仅 $0.26\text{ V}$，普通百微法级陶瓷电容即可平稳过渡；
- $+14\text{ dBm}$ 下峰值电流更压低至 **$\sim 65\text{ mA}$**，使纽扣电池或纸电池直驱蜂窝射频首次在物理上成立。

### 3.2 运营商为什么要坚决清退 2G？（5 MHz 频谱重耕与百万连接密度手算）

从运营商账本看，保留一张老旧的 $900\text{ MHz}$ GSM 网络是巨大的频谱黑洞。假设某运营商在 $900\text{ MHz}$ 拥有 $5\text{ MHz}$ 对称频谱（共 $25$ 个 $200\text{ kHz}$ GSM ARFCN 载频）：
1. **2G GSM 频谱效率瓶颈**：为抑制同频干扰，GSM 广播控制信道（BCCH）通常采用 $4\times 3 = 12$ 扇区频率复用簇，平均每个扇区只能分到 $25 / 12 \approx 2$ 个载频（共 $16$ 个时隙，扣除 BCCH/SDCCH 信令后仅剩 **$13\sim 14$ 个业务时隙**）。一旦辖区内数千只智能电表整点并发拨号，随机接入信道（RACH）立即碰撞瘫痪。
2. **重耕为 4G LTE + Standalone NB-IoT 后的容量跃迁**：运营商关停 GSM 后，切出 $4.6\text{ MHz}$ 开设 LTE Band 8 服务广域 4G，仅留出边角 **$200\text{ kHz}$**（单载频）独立部署（Standalone）NB-IoT（频率复用因子为 $1$！）。
   校验其是否满足 ITU-R M.2410 对 5G mMTC **“城区每平方公里 $10^6$ 个连接”** 的硬门槛：按 ITU-R M.2410 密集城区三扇区六边形蜂窝模型，站间距（ISD）取 $D = 500\text{ m} = 0.5\text{ km}$，单个三扇区宏站的覆盖面积为：

$$A_{\text{site}} = \frac{\sqrt{3}}{2} D^2 = 0.8660 \times (0.5\text{ km})^2 = \mathbf{0.2165\text{ km}^2} \quad \Longrightarrow \quad \text{扇区密度} = \frac{3}{0.2165} = \mathbf{13.86\text{ 扇区/km}^2}$$

要在 $1\text{ km}^2$ 内承载 $1,000,000$ 台设备，平均每个扇区需承载 $10^6 / 13.86 \approx \mathbf{72,150\text{ 台终端}}$。根据 3GPP TR 45.820 Section 7.3 在 MAR（周期自主上报模型：每设备每天至每 2 小时上报 $20\sim 200\text{ Bytes}$）下的系统级仿真，单个 $180\text{ kHz}$ NB-IoT 载波已能支撑 **$52,547$ 台**深度覆盖终端；若通过 Rel-14 开启 1 个锚点载波 + 1 个非锚点载波（仅占 $400\text{ kHz}$ 频谱），单扇区容量即突破 **$10.5\text{ 万台}$**，仅用不到 $5\text{ MHz}$ 频谱的十分之一便跑通了百万连接密度。

---

## 4. 信令面瘦身：从完整建立承载到 DoNAS 控制面直传

传统 4G 智能手机为了发一条微信，若处于空闲态（RRC_IDLE），必须走完 `RACH 随机接入 -> RRC Connection Setup -> S1-AP Initial UE Message -> 安全鉴权加密 -> E-RAB / DRB 数据无线承载建立` 整套流程，上下行空口交互超过 $12\sim 18$ 条信令，信令字节数往往是几十字节传感器载荷的 **10 倍以上**！

为此，3GPP Rel-13（TS 23.401 / TS 23.682）专门为蜂窝物联网引入了两条“抄近道”数据传输路径：
1. **控制面 CIoT EPS 优化（Control Plane Optimization, 俗称 DoNAS — Data over NAS）**：终端根本不建立用户面无线承载（DRB）与 S1-U GTP 隧道，直接把加密后的几十字节温湿度/水表读数塞进 **RRC 上行直传消息夹带的 NAS PDU** 里，由基站经 S1-MME 接口交给 MME，再由 MME 通过 **SCEF（Service Capability Exposure Function，5GC 中演进为 NEF）** 以非 IP 数据投递（NIDD）直接推给企业云平台！发完立刻释放连接进入 PSM 深睡。
2. **用户面 CIoT EPS 优化（User Plane Optimization, RRC Suspend / Resume）**：首次建链后，终端与基站在进入空闲态时**不销毁安全上下文与承载配置**，而是将其冻结（Suspend）并分配一个 `Resume ID`；下次唤醒时仅发一条 `RRC Connection Resume Request` 即可在 2 步内恢复用户面收发，兼顾了数千字节中等载荷的传输效率。

---

## 5. 真实失效边界与退网迁移四大工程陷阱

1. **全球 2G/3G 退网进度割裂导致跨境硬件变砖**：
   不同国家清退顺序完全相反——北美（AT&T/Verizon/T-Mobile）、日本、澳大利亚已彻底关停 2G 与 3G，主力保留 **LTE-M** 与 Cat-1；欧洲多国（如德国、英国）采取“**先关 3G、暂时保留 2G 至 2028~2030 年兜底 eCall 车载紧急呼叫**”；中国市场则全面清退 2G/3G，建成全球最大规模的 **NB-IoT + LTE Cat.1 bis + 5G SA RedCap** 网络。出海终端若焊死单模 NB-IoT 或老 2G 模组，运抵北美港口当天即彻底失联。
2. **误用 Cat.1 bis 替代 NB-IoT 引发地下室失联**：
   Cat.1 bis 模组价格虽逼近 NB-IoT，但物理层砍掉了一根分集接收天线（损失约 $3\text{ dB}$ 接收增益），且不支持 NB-IoT 的高阶重复传输与 $3.75\text{ kHz}$ 窄带功率谱密度汇聚，实际最大耦合损耗仅约 **$139.5\text{ dB}$**——比 NB-IoT（$164\text{ dB}$）足足差了 **$24.5\text{ dB}$**（相当于少穿两层钢筋混凝土楼板外加一口铸铁井盖）！埋地水表与深层地下车库地磁绝不可贪图速率盲目改用 Cat.1 bis。
3. **核心网从 4G EPC 向 5GC 演进的空口兼容性断层**：
   虽然标准允许 NB-IoT / LTE-M 接入 5GC，但全球绝大多数现网 NB-IoT 基站仍挂在 4G **EPC（MME + S-GW/P-GW/SCEF）** 核心网上；而 **5G RedCap / eRedCap 强制依赖 5G SA（独立组网）核心网**，在仅部署 5G NSA（非独立组网，靠 4G 锚点控制）的海外运营商网络中完全无法注册。
4. **高频段 5G RedCap 的穿墙覆盖短板**：
   许多工业园区在 $3.5\text{ GHz}$（n78）频段试点 RedCap 替换 $900\text{ MHz}$（Band 8）4G Cat-1 终端。仅中心频率从 $900\text{ MHz}$ 升至 $3500\text{ MHz}$，自由空间损耗就凭空增加 $20\log_{10}(3500/900) = \mathbf{11.8\text{ dB}}$，叠加单天线（1R）裁剪带来的 $3\sim 6\text{ dB}$ 分集损失，若不补建室内小站或回落 $700/900\text{ MHz}$ 低频 NR（n28/n8），车间角落极易出现上行断流。

## 参考文献

[1] 3GPP, "Cellular System Support for Ultra-Low Complexity and Low Throughput Internet of Things (CIoT)," Technical Report TR 45.820, V13.1.0, Nov. 2015.
[2] Y.-P. E. Wang et al., "A Primer on 3GPP Narrowband Internet of Things," *IEEE Communications Magazine*, vol. 55, no. 3, pp. 117–123, Mar. 2017.
[3] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); User Equipment (UE) radio access capabilities," Technical Specification TS 36.306, V17.2.0, 2022.
[4] 3GPP, "NR; User Equipment (UE) radio access capabilities," Technical Specification TS 38.306, V18.2.0, 2024.
[5] S. N. K. Veedu et al., "Toward Smaller and Lower-Cost 5G Devices with RedCap," *IEEE Communications Magazine*, vol. 60, no. 9, pp. 29–35, Sept. 2022.
[6] ITU-R, "Minimum requirements related to technical performance for IMT-2020 radio interface(s)," Report ITU-R M.2410-0, Nov. 2017.
[7] R. Ratasuk, B. Vejlgaard, N. Mangalvedhe, and A. Ghosh, "NB-IoT System for M2M Communication," in *Proc. IEEE Wireless Communications and Networking Conference (WCNC)*, Doha, Qatar, Apr. 2016, pp. 1–5.
