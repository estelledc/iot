---
schema_version: '1.0'
id: lpwan-comparison
title: LPWAN 技术全面对比：LoRaWAN vs NB-IoT vs LTE-M vs Sigfox
layer: 2
content_type: comparison
difficulty: beginner
reading_time: 20
prerequisites:
  - low-power-wide-area-network-survey
tags:
  - LPWAN
  - LoRaWAN
  - NB-IoT
  - LTE-M
  - Sigfox
  - 技术选型
  - TCO
---
# LPWAN 技术全面对比：LoRaWAN vs NB-IoT vs LTE-M vs Sigfox

在真实的物联网硬件立项评审中，把所有低功耗广域网（LPWAN）笼统归为“远距离省电无线”是最危险的偷懒——很多团队只看了一眼 **NB-IoT** 的深覆盖优势就把它焊上了时速 $90\text{ km/h}$ 的冷链物流车，结果车辆每跨过一个基站扇区就断连重选，一天耗干原本规划一周的电量；另一拨团队为了省 SIM 卡月租给需要季度全量固件升级的智能电表选了免许可 **LoRaWAN** 或 **Sigfox**，上线后才发现单靠异步窄带空口根本发不完 $150\text{ KB}$ 的新计量固件。

当前全球商业落地的四大标杆制式——免许可阵营的 **LoRaWAN** 与 **Sigfox**，以及 3GPP 授权蜂窝阵营的 **NB-IoT（Cat-NB1/NB2）** 与 **LTE-M（eMTC / Cat-M1）**，在物理层带宽（从 $100\text{ Hz}$ 横跨至 $1.4\text{ MHz}$，相差 **$14{,}000$ 倍**！）、移动切换状态机、省电定时器（PSM/eDRX vs Class A）与五年总拥有成本（TCO）上形成了四块边界极其锋利的工程拼图。

---

## 1. 四大制式物理层与协议栈硬参数全景矩阵

先看清四者在底层频谱、波形、吞吐、移动性与网络主权上的严格定量对照（依据 LoRa Alliance *TS001-1.0.4*、Sigfox *Radio Spec* 与 3GPP *TS 36.211 / TS 36.300 Rel-13/14*）：

| 核心对比维度 | LoRaWAN | Sigfox (0G) | NB-IoT (Cat-NB1 / NB2) | LTE-M (Cat-M1 / eMTC) |
|---|---|---|---|---|
| **频谱归属** | 免许可 Sub-GHz ISM | 免许可 Sub-GHz ISM | **授权蜂窝频段**（重耕 GSM / LTE PRB） | **授权蜂窝 LTE 频段**（带内 6 个 PRB） |
| **信号占用带宽** | $125\text{ kHz}$（主力）/ $250 / 500\text{ kHz}$ | **$100\text{ Hz}$**（欧）/ $600\text{ Hz}$（美） | **$180\text{ kHz}$** | **$1.4\text{ MHz}$**（Rel-14 扩展至 $5\text{ MHz}$） |
| **上下行调制技术** | CSS 啁啾扩频（可选 FSK） | 上行 DBPSK / 下行 GFSK | 下行 QPSK OFDMA；上行 BPSK/QPSK SC-FDMA（单音/多音） | 下行/上行 QPSK、**16-QAM**（OFDMA / SC-FDMA） |
| **峰值物理层速率** | $0.29 \sim 5.47\text{ kbps}$（CSS）；$50\text{ kbps}$（FSK） | $100\text{ bps}$ / $600\text{ bps}$ | NB1：UL $62.5\text{ kbps}$ / DL $26\text{ kbps}$；NB2：UL $159\text{ kbps}$ / DL $127\text{ kbps}$ | Cat-M1（半双工）：**UL/DL $\sim 375\text{ kbps}$**；全双工达 **$1\text{ Mbps}$** |
| **双工与发射峰值功率** | 半双工；$+14 \sim +22\text{ dBm}$（依地区法规） | 半双工；$+14 \sim +22\text{ dBm}$ | 半双工 FDD；$+23\text{ dBm}$（可选 $+20 / +14\text{ dBm}$） | 半双工或全双工 FDD / TDD；$+23 / +20\text{ dBm}$ |
| **最大耦合损耗（MCL）** | $154 \sim 157\text{ dB}$ | $158 \sim 162\text{ dB}$ | **$164.0\text{ dB}$**（深井/地下室穿透最强） | **$155.7\text{ dB}$**（比传统 LTE 增强 $\sim 15\text{ dB}$） |
| **单包净荷与每日限额** | $11 \sim 242\text{ B}$；受法规占空比（如 $1\%$）约束 | **UL $\le 12\text{ B}$（140 条/天）；DL $\le 8\text{ B}$（4 条/天）** | $1600\text{ B}$ MTU；无空口条数法规锁死 | 标准 $1500\text{ B}$ IP MTU；原生 TCP/TLS/MQTT |
| **高速移动与基站切换** | 无基站绑定（广播宏分集），但 $>40\text{ km/h}$ 需关 ADR 且限低 SF | 无切换，单包连发 $6\text{ s}$ 易受高速多普勒恶化 | **无连接态切换！**（跨小区须断链走空闲态小区重选 Cell Reselection） | **支持完整连接态跨基站无缝切换（Handover，支持 $>120\text{ km/h}$ 高铁/高速）** |
| **VoLTE 实时语音** | 不支持 | 不支持 | 不支持（带宽与时延不足） | **原生支持 VoLTE 实时语音通话** |
| **建网模式与资费** | **可自建私有网（0 年费）** 或租公网 | 独家 0G 运营商订阅年费 | 电信运营商 SIM/eSIM 套餐年费 | 电信运营商 SIM/eSIM 套餐年费 |

---

## 2. 三大核心工程分水岭机制拆解与不跳步手算对决

参数表上的数字只有放进具体动态状态机里才能看出谁会崩盘。我们用三道真实工程大考把四者的底层边界彻底拉开：

### 2.1 分水岭一：为什么同样是 3GPP 蜂窝物联网，车载追踪必须选 LTE-M（或 Cat.1 bis）而不能用 NB-IoT？

很多工程师纳闷：“NB-IoT 和 LTE-M 都是运营商基站，为什么快递车装上 NB-IoT 追踪器在高速公路上既狂掉包又狂掉电？”看清两者在跨越两个蜂窝小区边界时的协议动作差异：

```text
[LTE-M 连接态无缝切换 (Connected-Mode Handover)]:
车辆以 90 km/h (25 m/s) 驶过小区边缘 ──► 终端上报邻区 RSRP 测量报告 ──► 源基站经 X2 接口向目标基站预留上下文
──► 下发 RRCConnectionReconfiguration 切换令 (< 50 ms 无感切过去，TCP/MQTT 会话不断，零重新附着信令！)

[NB-IoT 仅支持空闲态重选 (Idle-Mode Cell Reselection Only, Rel-13/14)]:
车辆在连接态发包途中驶出源小区 ──► 信号跌破门限直接无线链路失败 (RLF) ──► 被迫退回 Idle 态重新全频段扫频搜窄带锚点
──► 解读新小区 MIB-NB / SIB1-NB / SIB2-NB ──► 若跨跟踪区还须发起全套 TAU (Tracking Area Update) 信令握手！
```

**手算一笔高速移动能耗账**：
设冷链货车以 $90\text{ km/h}$（$25\text{ m/s}$）行驶在城区/城际高速上，每 $60\text{ s}$ 上报一次温湿度与 GPS 坐标，沿途蜂窝基站平均站间距为 $1.5\text{ km}$（即货车**每 $60\text{ s}$ 必跨越一个新小区**，每 $10\text{ 分钟}$ 跨越一个新跟踪区 TA）：
- **NB-IoT 终端**：每次醒来发包时原先驻留的小区早已甩在身后，模组被迫先开接收机（$45\text{ mA}$）花 $1.2\sim 3.5\text{ s}$ 重新同步新小区的 `NPSS/NSSS` 并完整读取窄带系统广播块 `SIB-NB`，再发起 `NPRACH` 建链与偶尔的 `TAU` 更新——单次上报耗电从静止态的 $120\text{ mC}$ 暴涨至 **$450 \sim 900\text{ mC}$**！
- **LTE-M 终端**：凭借 $1.4\text{ MHz}$ 宽带在几十毫秒内完成测量与切换/快速同步，$16\text{-QAM}$ 高速率在 **$15\text{ ms}$** 内就把报文射出完毕迅速回睡，移动态单次上报电荷仅需 **$60 \sim 110\text{ mC}$**——**高速移动下带宽更宽的 LTE-M 反而比窄带 NB-IoT 省电 4～8 倍**！（注：在中国内地市场，由于三大运营商未大规模开启 LTE-M 而选择了重耕 **4G LTE Cat.1 bis** 单天线制式，国内移动车载追踪与共享充电宝/单车实际由 **Cat.1 bis** 扮演了海外 LTE-M 的生态角色，选型时必须注意这一关键国情差异！）

### 2.2 分水岭二：$120\text{ KB}$ 计量固件空中升级（OTA）四制式耗时与可行性算术

设现场水电表因计费阶梯法规调整，需下发一份 **$120\text{ KB}$（$122{,}880\text{ Bytes}$）** 的加密固件镜像：
1. **Sigfox**：协议硬锁死每台设备每天最多接收 **4 条下行**，每条净荷最多 **$8\text{ B}$**（每天最多下发 **$32\text{ Bytes/day}$**！）。要传完 $122{,}880\text{ B}$，需要连续传输 $\frac{122880}{32} = \mathbf{3840\text{ 天} \approx 10.52\text{ 年}}$——**工程上 100% 彻底不可行**！
2. **LoRaWAN（TS004 Class C 组播，`EU868 RX2` $10\%$ 占空比，`SF8 / DR4` 单片 $128\text{ B} + 25\%$ FEC 冗余 $= 1200$ 帧）**：单帧空口时长约 $0.42\text{ s}$，网关纯射频发射 $504\text{ s}$，除以 $10\%$ 法规占空比，墙钟耗时 **$5040\text{ s} = 1.4\text{ 小时}$**（优势是覆盖内 1000 台表可共享这 1.4 小时同时升完，但若无二进制差分压缩直接发 $500\text{ KB}$ 大包则墙钟时间长达 $6\sim 15$ 小时，极度考验终端电池压降）。
3. **NB-IoT（单播 CoAP Block-wise 块传输，下行有效应用吞吐约 $12\text{ kbps} = 1500\text{ B/s}$）**：单台终端连续接收约 **$\frac{122880}{1500} \approx 82\text{ s}$** 即可搞定（耗电约 $50\text{ mA} \times 85\text{ s} \approx 1.18\text{ mAh}$，极其从容；千台并发时错峰分批夜间轮询即可）。
4. **LTE-M（单播 HTTPS/MQTT 下载，下行有效吞吐 $250\text{ kbps} = 31.25\text{ KB/s}$）**：单台终端仅需 **$3.9\text{ s}$** 瞬间下载校验完毕！

### 2.3 分水岭三：3GPP 蜂窝 `PSM / eDRX` vs LoRaWAN `Class A` 休眠电流波形解剖

为什么一颗同容量的电池，在 NB-IoT / LTE-M 上配置不对 3 个月就没电，配置对了却能用 10 年？关键在于理解 3GPP 专门为蜂窝物联网引入的两个核心定时器——**`T3324`（Active Timer，进深睡前的寻呼监听窗口）** 与 **`T3412`（Periodic TAU Timer，PSM 深睡周期）**：

```text
蜂窝 IoT (NB-IoT / LTE-M) 一次上报全周期电流阶梯剖面：
电流 I
220 mA ┤      ███ NPUSCH/PUSCH 发射 (0.1~1.5 s)
 45 mA ┤   ███   ████ RRC 连接态尾部 (若不启用 RAI，傻等 5~10s!)
  3 mA ┤               ░░░░░░░ Idle eDRX 寻呼窗 (T3324，若配成 60s 又白耗电!)
  3 uA ┤───            ────────────────────────────────────────────────────── PSM 深睡 (T3412: 最长 310 小时!)
       └────────────────────────────────────────────────────────────────────► 时间 t
```

- 在 **PSM 深睡期（`T3412`）**，模组关断全部射频电路，仅留 RTC 维持 **$2.5 \sim 3.5\,\mu\text{A}$** 极低底流（已逼近 LoRa `SX1262` 的 $1.2\,\mu\text{A}$），且核心网记住该设备的注册上下文——下次醒来直接发包，无需重新走耗电的入网鉴权附着！
- **蜂窝耗电的两大隐形刺客**：一是没有开启 **RAI（Release Assistance Indicator）** 导致连接态以 $45\text{ mA}$ 空挂 $10\text{ s}$；二是运营商卡默认给 `T3324` 分配了长达 $2\text{ 分钟}$ 的活跃寻呼等待期！对比之下，**LoRaWAN Class A 没有任何连接态尾巴，也没有基站同步开销**——发完 $60\text{ ms}$ 的 `SF7` 包，开两次 $15\text{ ms}$ 前导检测窗立刻掉回 $1.2\,\mu\text{A}$。因此：**当上报间隔缩短到每 5～15 分钟一次时，LoRaWAN 的日均能耗只有 NB-IoT 的 $1/8 \sim 1/15$；当上报间隔拉长到每 24 小时一次（且蜂窝正确开启 PSM + RAI）时，两者总能耗差距缩小至同一数量级，均由电池自身年均 $1\%\sim 2\%$ 的化学自放电主导十年寿命上限**。

---

## 3. 四类典型产业场景五年 TCO 与技术裁决表

假设部署规模为 **$N = 5000$ 台** 终端，统一核算五年期（模组硬件 + 网关基建与回程维保 + 运营商五年连接资费）总拥有成本（单位：美元）：

| 典型行业场景 | 核心物理与业务刚需 | 首选推荐制式 | 五年 TCO 估算 ($N=5000$) | 淘汰其余三项的硬理由 |
|---|---|---|---|---|
| **1. 封闭大型化工厂 / 农业灌区温湿度与阀位监测**（面积 $6\,\text{km}^2$，每 10 分钟 1 包，数据禁止出内网） | 高频上报省电、100% 私有化无外网依赖、零持续月租 | **私有 LoRaWAN**（架 3 台工业网关互备 + 本地 ChirpStack） | 模组 $1.75\text{ 万}$ + 3 网关建维 $0.6\text{ 万}$ = **约 $2.35\text{ 万美元}$**（单点五年仅 $4.7\text{ 美元}$！） | NB-IoT/LTE-M 公网数据出园区且高频上报耗电大、五年卡费超 $7.5\text{ 万美元}$；Sigfox 每天限 140 包且无法私有化 |
| **2. 全市分散老旧小区地下井盖水表 / 户内燃气表**（散布 $400\,\text{km}^2$，每天 1 包 + 远程关阀 + 偶发固件补丁） | 穿透铸铁井盖与地下室（$164\text{ dB}$ MCL）、免建网关运维、高可靠计费 SLA | **NB-IoT**（PSM + 每日上行捎带下行命令窗） | 模组 $2.25\text{ 万}$ + 零网关 + 五年运营商集采卡费 $4.0\sim 7.5\text{ 万}$ = **约 $6.25\sim 9.75\text{ 万美元}$** | 自建 LoRaWAN 覆盖 $400\,\text{km}^2$ 地下室需建维 $>150$ 座楼顶站（光基建运维破 $25\text{ 万美元}$）；Sigfox 无法 OTA；LTE-M 模组贵且地下穿透弱 $8.3\text{ dB}$ |
| **3. 跨省医药冷链车队温控追踪器 / 电梯应急语音报警器**（$100\text{ km/h}$ 移动，每分钟上报，电梯需双向通话） | 高速跨基站无缝切换、秒级下行控制、VoLTE 语音 | **LTE-M**（中国内地对应选 **4G Cat.1 bis**） | 模组 $4.5\text{ 万}$ + 五年流量语音套餐 $10.0\text{ 万}$ = **约 $14.5\text{ 万美元}$** | NB-IoT 无连接态切换且无语音；LoRaWAN/Sigfox 无全国公路连续深覆盖且高速多普勒丢包 |
| **4. 欧洲跨国无源木托盘 / 集装箱防丢抽样标签**（每天仅报 2 次 $8\text{ B}$ 位置状态，极致超低 BOM 一次性封死） | 跨多国免漫游谈判即开即用、硬件电路最简 | **Sigfox**（限法/西/日等 0G 强覆盖区）或 **LoRa Edge 多模** | 模组 $1.25\text{ 万}$ + 五年极简包年费 $4.0\text{ 万}$ = **约 $5.25\text{ 万美元}$** | 若无需下行与 OTA 且处于 0G 成熟覆盖网内，极简射频 BOM 最低；但须签网络续存免责备份条款 |

---

## 4. 真实失效边界与全球多 SKU 硬件设计忠告

1. **全球出货产品的“频谱与制式分裂”硬件灾难**：
   如果你设计的智能追踪器计划同时销往中国、美国和欧洲，**没有任何一种单一射频配置能通吃全球**：
   - 选蜂窝：美国主力是 **LTE-M**（Band 2/4/12/13），欧洲是 **NB-IoT + LTE-M 双轨**（Band 3/8/20），中国内地是 **NB-IoT（Band 5/8）+ LTE Cat.1 bis**（几乎无商用 LTE-M）——全球版蜂窝终端必须采购支持多频段双模的 **BG95 / NRF9160（支持 LTE-M + NB-IoT 双栈自动回退）** 模组，并在国内 SKU 切为 Cat.1 bis / NB-IoT；
   - 选 LoRaWAN：中国 `CN470`（$470\sim 510\text{ MHz}$）与欧美 `EU868 / US915`（$863\sim 928\text{ MHz}$）频率相差近一倍，**射频巴伦匹配网络与天线物理长度完全不兼容**，必须分设高低频两套 PCB 匹配 BOM 或采用宽频芯片 `LR1121` 双天线接口。
2. **锂亚电池在蜂窝 $+23\text{ dBm}$ 脉冲电流下的低温欠压重启**：
   从 LoRa（$+14\text{ dBm}$ 峰值电流 $45\text{ mA}$）改板换用 NB-IoT / LTE-M（$+23\text{ dBm}$ 峰值电流高达 **$220 \sim 350\text{ mA}$**）时，最常踩的硬件大坑是沿用了原先只接一颗普通 $\text{Li-SOCl}_2$ 锂亚电池的电源电路！锂亚电池在 $-20\,^\circ\text{C}$ 低温或存放一年产生氯化锂钝化膜后，等效串联内阻 $R_{\text{ESR}}$ 飙升至 $8 \sim 15\,\Omega$；当蜂窝 PA 瞬间抽走 $250\text{ mA}$ 脉冲电流时，内阻压降 $\Delta V = 0.25\text{ A} \times 12\,\Omega = \mathbf{3.0\text{ V}}$，直接把 $3.6\text{ V}$ 电池端电压拉垮到 $0.6\text{ V}$，导致模组无限死循环欠压复位！**一切使用锂亚电池驱动 NB-IoT / LTE-M 的硬件，必须在电池旁强制并联一颗低漏电混合脉冲电容（HPC / 钽电容阵列，如 `HLC1020`）用来扛住毫安级射频突发脉冲**。

## 参考文献

[1] K. Mekki, E. Bajic, F. Chaxel, and F. Meyer, "A Comparative Study of LPWAN Technologies for Large-Scale IoT Deployment," *ICT Express*, vol. 5, no. 1, pp. 1–7, Mar. 2019.
[2] M. Lauridsen, H. Nguyen, B. Vejlgaard, I. Z. Kovacs, P. Mogensen, and M. Sorensen, "Coverage Comparison of GPRS, NB-IoT, LoRa, and Sigfox in a 7800 km² Area," in *Proc. IEEE 85th Vehicular Technology Conference (VTC Spring)*, June 2017, pp. 1–5.
[3] A. Hoglund et al., "Overview of 3GPP Release 14 Enhanced NB-IoT," *IEEE Network*, vol. 31, no. 6, pp. 16–22, Nov./Dec. 2017.
[4] R. Ratasuk, N. Mangalvedhe, D. Bhatoolaul, and A. Ghosh, "LTE-M Evolution Towards 5G Massive MTC," in *Proc. IEEE Globecom Workshops (GC Wkshps)*, Singapore, Dec. 2017, pp. 1–6.
[5] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Oct. 2020.
[6] L. Casals, B. Mir, R. Vidal, and C. Gomez, "Modeling the Energy Performance of LoRaWAN," *Sensors*, vol. 17, no. 10, Art. no. 2364, Oct. 2017.
[7] M. Sultania, C. Delgado, and J. Famaey, "Implementation and Evaluation of NB-IoT Power Saving Mode and Extended DRX," *IEEE Internet of Things Journal*, vol. 7, no. 1, pp. 585–599, Jan. 2020.
