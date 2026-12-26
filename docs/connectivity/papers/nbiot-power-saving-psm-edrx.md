---
schema_version: '1.0'
id: nbiot-power-saving-psm-edrx
title: NB-IoT省电模式PSM与eDRX配置优化
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - lte-cat-m1-vs-nbiot
  - nb-iot-deployment
tags:
  - NB-IoT
  - PSM
  - eDRX
  - 低功耗
  - TAU
  - 电池寿命
  - 寻呼
---
# NB-IoT省电模式PSM与eDRX配置优化

给一只安装在地下管井里的智能水表配上一节标称容量 $2400\text{ mAh}$ 的 ER14505 锂亚硫酰氯（$\text{Li-SOCl}_2$）原电池，要求十年不换电池——算下来整机十年的总平均工作电流必须死死压在 **$\frac{2400\text{ mAh} \times 0.85}{10 \times 8760\text{ h}} = 23.3\,\mu\text{A}$** 以内！然而在传统 4G LTE 机制下，哪怕终端一整天不发一个字节的业务数据，只要它保持在网注册（`RRC_IDLE`），就必须每隔 $1.28\text{ s}$ 或 $2.56\text{ s}$（常规非连续接收 DRX 周期）启动一次射频晶振与锁相环，监听基站是否有发给自己的下行寻呼（Paging）。每天高达 $33,750 \sim 67,500$ 次的射频唤醒会使空闲态平均电流维持在 $1.2\sim 1.8\text{ mA}$，**不到 60 天就会把 $2400\text{ mAh}$ 电池彻底抽干**。

为了消灭“空闲监听寻呼”这头最大的电老虎，3GPP 在 Release 12/13（TS 23.682、TS 24.301、TS 36.304）中重构了空闲态定时器体系，引入 **省电模式（Power Saving Mode, PSM）** 与 **扩展非连续接收（extended DRX, eDRX）** 两大机制。前者直接关断射频接收机进入微安级“假死休眠”，后者把抬头听寻呼的周期从秒级拉长到分钟乃至数小时级。

---

## 1. RRC / NAS 省电状态机与核心定时器协议编码

很多开发者的低功耗调试之所以失败，是因为把模组休眠误当成“拉低 MCU 引脚断电”。如果直接粗暴切断模组电源，下次上电时模组必须重新扫频、读广播并走完完整的 **NAS 附着鉴权（Attach）与 PDN 会话建立**（耗时 $4\sim 12\text{ s}$），耗电比正常发包高出一个数量级。**PSM 的精髓是“带注册上下文深睡”**：核心网 MME 替休眠中的终端一直保留 IP 地址与安全密钥上下文，终端射频彻底断电、仅留一颗 $32.768\text{ kHz}$ 实时时钟（RTC）计时；醒来后无需重新 Attach，直接用原有安全上下文在几百毫秒内发包即走。

```text
[主动上行触发 / T3412 到期]
        │
        ▼
┌──────────────────────┐  空口无数据持续 T_inactivity (基站侧配置, 常为 5~20 s)
│    RRC_CONNECTED     │────────────────────────────────────────────────────────┐
│ (全速收发: 45~220mA) │                                                        │
└──────────────────────┘                                                        ▼
        ▲                                                        (基站下发 RRCConnectionRelease)
        │ (收到下行寻呼或新上行)                                                  │
        │                                                                       ▼
        │                                                      ┌─────────────────────────────────┐
        ├──────────────────────────────────────────────────────│     RRC_IDLE : T3324 活跃窗      │
        │                                                      │  在此期间按 DRX 或 eDRX 监听寻呼  │
        │                                                      │  ┌─── PTW 寻呼时间窗 ───┐        │
        │                                                      │  │ 密集醒来听 NPDCCH    │◄─T_eDRX│
        │                                                      │  └──────────────────────┘  循环  │
        │                                                      └─────────────────────────────────┘
        │                                                                       │
        │                                                          T3324 (Active Timer) 超时!
        │                                                                       ▼
        │                                                      ┌─────────────────────────────────┐
        └────────────── 外部传感器中断或 T3412 到期唤醒 ───────│         PSM 深度休眠态          │
                                                               │ 关断全部射频与基带，网络不可寻呼 │
                                                               │ 仅保上下文记忆，底电流 2.5~4 uA │
                                                               └─────────────────────────────────┘
```

这台状态机由两组必须经 **终端在 `Attach Request` / `TAU Request` 中申请、核心网 MME 在 `Attach Accept` / `TAU Accept` 中最终裁决授权** 的定时器精确驱动（编码格式遵循 3GPP TS 24.008 Section 10.5.7.4a / 10.5.5.32）：

| 协议参数 | 3GPP 信元名称 | 物理职责 | NB-IoT 协议合法取值范围 | 现网运营商常见钳制边界 |
|---|---|---|---|---|
| **`T3324`** | Active Time (GPRS Timer 2) | `RRC Release` 进入空闲态后，进入 PSM 前**继续保持可被寻呼**的停留窗口 | $0\text{ s}$（立即入睡）$\sim 11,160\text{ s}$（$3.1\text{ h}$）；步进单位 $2\text{ s} / 1\text{ min} / 6\text{ min}$ | 常授权 $2\text{ s} \sim 60\text{ s}$（若设太大则白白滞留空闲态耗电） |
| **`T3412` ext** | Extended Periodic TAU (GPRS Timer 3) | **PSM 最大休眠周期**：若期间无业务上行，到期必须醒来发一次跟踪区更新（TAU）保活 | $2\text{ s} \sim \mathbf{35,712,000\text{ s}}$（$31 \times 320\text{ h} \approx \mathbf{413.3\text{ 天}}$） | 国内三大运营商常放行 **$24\text{ h} \sim 310\text{ h}$**；部分海外网钳制在 $24\text{ h}$ |
| **`T_eDRX`** | eDRX Cycle Length (4-bit 编码) | 空闲态两次寻呼时间窗（PTW）之间的超长静默间隔 | NB-IoT 支持 **$20.48\text{ s} \sim 10,485.76\text{ s}$（$2.91\text{ h}$）**（共 13 档，最小两档仅限 LTE-M） | 燃气/门锁常配 $40.96\text{ s}$、$81.92\text{ s}$ 或 $163.84\text{ s}$ |
| **`PTW`** | Paging Time Window (4-bit 编码) | 每个 `T_eDRX` 周期醒来后，按内部短 DRX 连续监听寻呼的窗口宽度 | NB-IoT 支持 **$2.56\text{ s} \sim 40.96\text{ s}$**（步进 $2.56\text{ s}$，共 16 档） | 常配 $2.56\text{ s}$ 或 $5.12\text{ s}$（含 $1\sim 4$ 次寻呼时机 PO） |

特别提醒一条嵌入式固件铁律：**用 `AT+CPSMS` 请求了 $240\text{ h}$ 的 `T3412`，绝不等于它真的生效了**！如果漫游地 MME 不支持扩展 `T3412` 并在 `Attach Accept` 中下发了默认的 $54\text{ min}$，而 MCU 没有用 `AT+CEREG?` 读回**网络实际授予值（Granted Value）**，终端每 $54\text{ min}$ 就会偷偷醒来发一次 TAU，电池将在半年内意外暴毙。

---

## 2. 电池寿命完整库仑账本：CE0、CE2 与 eDRX 三大工况逐秒手算

下面建立一套可直接复用于硬件评审的**全周期电荷积分模型**。
设定目标硬件平台：采用主流 NB-IoT SoC（如 Nordic nRF9160 或移远 BC260Y 级平台），单节 **ER14505 $\text{Li-SOCl}_2$ 电池**（标称容量 $C_{\text{nom}} = 2400\text{ mAh}$，$3.6\text{ V}$；计入年自放电率 $1.5\%/\text{yr}$ 折合等效自放电损耗 $C_{\text{self}} = 36.0\text{ mAh/yr}$，并扣除脉冲压降与低温钝化不可用残余电量，取 $85\%$ 可用有效容量 **$C_{\text{eff}} = 2040\text{ mAh} = 7,344,000\text{ mC}$**）。

实测模组各工作阶段电流基准：
- $+23\text{ dBm}$ 满功率发射态：$I_{\text{TX}} = 220\text{ mA}$；
- `NPDCCH/NPDSCH` 射频接收监听态：$I_{\text{RX}} = 46\text{ mA}$；
- 连接态协议等待间隙（射频合成器浅待机）：$I_{\text{wait}} = 12\text{ mA}$；
- `RRC_IDLE` 常规 DRX 活跃期平均电流：$I_{\text{idle}} = 1.6\text{ mA}$；
- `eDRX` 周期静默期电流（需维持低频跟踪时钟同步防飘移）：$I_{\text{eDRX-sleep}} = 18\,\mu\text{A} = 0.018\text{ mA}$；
- `PSM` 深度休眠底电流（含外围传感器待机）：$I_{\text{PSM}} = 3.5\,\mu\text{A} = 0.0035\text{ mA}$。

设定业务模型：**每天上报 1 次 $100\text{ Bytes}$ CoAP/DoNAS 抄表数据**（一天总时长 $T_{\text{day}} = 86,400\text{ s}$），逐笔核算三种真实部署工况的日耗电荷 $Q_{\text{day}} = \sum I_i t_i$：

### 2.1 工况 A：地面良好覆盖（CE Level 0，$N_{\text{rep}}=1$）+ 纯 PSM（`T3324 = 4 s`，`T3412 = 24 h`）

1. **晶振起振、同步与随机接入 + 上行发包**：`NPRACH` ($6\text{ ms}$) $+$ `NPUSCH` ($8\text{ ms}$) $+$ 控制确认发射共占满功率发射时间 $t_{\text{TX}} = 0.035\text{ s} \implies Q_1 = 220\text{ mA} \times 0.035\text{ s} = \mathbf{7.70\text{ mC}}$；
2. **下行控制监听、云端 ACK 接收与基站释放等待**：接收机开启累计 $t_{\text{RX}} = 0.22\text{ s}$（$46 \times 0.22 = 10.12\text{ mC}$），基站侧 `RRC Inactivity` 释放等待 $t_{\text{wait}} = 5.0\text{ s}$（期间按连接态 cDRX 浅待机折合 $12\text{ mA} \times 0.8\text{ s} = 9.60\text{ mC}$）$\implies Q_2 = \mathbf{19.72\text{ mC}}$；
3. **`T3324 = 4.0 s` 活跃窗停留**：$Q_3 = 1.6\text{ mA} \times 4.0\text{ s} = \mathbf{6.40\text{ mC}}$；
4. **剩余全天 `PSM` 深睡**（$t_{\text{PSM}} = 86,400 - 9.26 \approx 86,390.7\text{ s}$）：$Q_4 = 0.0035\text{ mA} \times 86,390.7\text{ s} = \mathbf{302.37\text{ mC}}$。

- **日总消耗业务电荷**：$Q_{\text{day,A}} = 7.70 + 19.72 + 6.40 + 302.37 = \mathbf{336.19\text{ mC/day}}$（全天等效平均负载电流仅 **$\overline{I}_{\text{A}} = 3.89\,\mu\text{A}$**，其中 $90\%$ 是深睡底电流！）；
- **年总容量消耗（含自放电）**：$C_{\text{yr,A}} = \frac{336.19 \times 365}{3600} + 36.0 = 34.09 + 36.0 = \mathbf{70.09\text{ mAh/yr}}$；
- **理论电量服役年限**：$L_{\text{A}} = \frac{2040\text{ mAh}}{70.09\text{ mAh/yr}} = \mathbf{29.1\text{ 年}}$（工程验收受电解液干涸与橡胶密封圈寿命限制，**稳稳兑现 $10\sim 12\text{ 年}$ 免维护服役**）。

### 2.2 工况 B：深层铸铁井底（CE Level 2，$3.75\text{ kHz}$ 单音 $N_{\text{rep}}=64$）+ 同样纯 PSM

当同一只水表被扔进 $-139\text{ dBm}$ 地下管井落入 CE2 时，PSM 睡眠底电流一分未变，但**每天那唯一一次唤醒发包的时间被重复传输拉长了数百倍**：
1. **连续高重复满功率发射**：$N_{\text{rep}}=64$ 的 `NPRACH`（$0.41\text{ s}$）$+$ $6\text{ RUs} \times 32\text{ ms} \times 64$ 的 `NPUSCH`（$12.29\text{ s}$），累计满功率发射 $t_{\text{TX}} = \mathbf{12.70\text{ s}} \implies Q_1 = 220\text{ mA} \times 12.70\text{ s} = \mathbf{2,794.0\text{ mC}}$（单次发包顶上工况 A 整整 **8.3 天** 的总耗电！）；
2. **高重复 `NPDCCH/NPDSCH` 连续监听与间隙**：接收机开启累计 $t_{\text{RX}} = 4.2\text{ s}$（$46 \times 4.2 = 193.2\text{ mC}$），等待间隙 $35.0\text{ mC} \implies Q_2 = \mathbf{228.2\text{ mC}}$；
3. **`T3324` 与全天 `PSM` 深睡**：$Q_3 + Q_4 = 6.40 + 302.31 = \mathbf{308.71\text{ mC}}$。

- **日总消耗业务电荷**：$Q_{\text{day,B}} = \mathbf{3,330.9\text{ mC/day}}$（等效平均电流暴涨十倍至 **$\overline{I}_{\text{B}} = 38.55\,\mu\text{A}$**）；
- **年总容量消耗（含自放电）**：$C_{\text{yr,B}} = \frac{3330.9 \times 365}{3600} + 36.0 = 337.7 + 36.0 = \mathbf{373.7\text{ mAh/yr}}$；
- **实际电池寿命**：$L_{\text{B}} = \frac{2040}{373.7} = \mathbf{5.46\text{ 年}}$！**如果业务方此时把上报频率从“每天 1 次”改成“每 6 小时 1 次（每天 4 次）”**，年耗电飙升至 $4 \times 306.5 + 31.3 + 36.0 = \mathbf{1293\text{ mAh/yr}}$，**十年水表直接缩水成 $\mathbf{1.58\text{ 年}}$ 报废**！

### 2.3 工况 C：开启短周期 eDRX 远程控阀（CE0，`T_eDRX = 81.92 s`，`PTW = 2.56 s`，关闭 PSM）

为了满足“后台下发关阀指令后 $1.5\text{ 分钟}$ 内必须响应”，终端禁用 PSM，全天驻留在 `T_eDRX = 81.92 s` 空闲态：
- 全天唤醒监听 PTW 的次数：$N_{\text{PTW}} = \frac{86,400}{81.92} = \mathbf{1,054.7\text{ 次/天}}$；
- 每次 `PTW = 2.56 s` 窗口内含 2 次寻呼监听时机（每次射频开启同步 + 盲检 `NPDCCH` 耗时约 $45\text{ ms}$，$Q_{\text{PTW}} = 46\text{ mA} \times 0.045\text{ s} = \mathbf{2.07\text{ mC}}$），全天寻呼监听总耗电 $Q_{\text{page}} = 1054.7 \times 2.07 = \mathbf{2,183.2\text{ mC/day}}$；
- `eDRX` 周期静默底电流消耗：$Q_{\text{sleep}} = 0.018\text{ mA} \times 86,352\text{ s} = \mathbf{1,554.3\text{ mC/day}}$；
- 加上每日 1 次 CE0 上报（$27.4\text{ mC}$），**日总耗电 $Q_{\text{day,C}} = \mathbf{3,764.9\text{ mC/day}}$**（年耗 $381.7 + 36.0 = \mathbf{417.7\text{ mAh/yr}}$），**电池寿命封顶仅为 $\mathbf{4.88\text{ 年}}$**。

| 工况汇总对比 | 单日总耗电荷 $Q_{\text{day}}$ | 等效平均电流 $\overline{I}$ | 年总容量折算 (含自放电) | $2400\text{ mAh}$ 电池真实寿命 | 最大下行指令响应时延 |
|---|---|---|---|---|---|
| **A: CE0 + 纯 PSM (1包/天)** | $336.2\text{ mC}$ | **$3.89\,\mu\text{A}$** | $70.1\text{ mAh/yr}$ | **$>10\sim 12\text{ 年}$** (物理密封寿命上限) | $24\text{ 小时}$（随下次上行捎带） |
| **B1: CE2 井底 + 纯 PSM (1包/天)** | $3,330.9\text{ mC}$ | $38.55\,\mu\text{A}$ | $373.7\text{ mAh/yr}$ | **$5.46\text{ 年}$** | $24\text{ 小时}$ |
| **B2: CE2 井底 + 纯 PSM (4包/天)** | $12,438\text{ mC}$ | $144.0\,\mu\text{A}$ | $1,293\text{ mAh/yr}$ | **$1.58\text{ 年}$（严重违约！）** | $6\text{ 小时}$ |
| **C: CE0 + 纯 eDRX ($81.92\text{ s}$)** | $3,764.9\text{ mC}$ | $43.58\,\mu\text{A}$ | $417.7\text{ mAh/yr}$ | **$4.88\text{ 年}$** | **$\le 81.92\text{ 秒}$** |

---

## 3. 工程破局绝招：RAI 快速释放与“PSM + eDRX”混合编排

观察工况 A 的细项可以发现：仅发了 $35\text{ ms}$ 数据，模组却在连接态傻等了 **$5\sim 20\text{ s}$ 基站不活动定时器（RRC Inactivity Timer）** 超时才收到 `RRCConnectionRelease`！为了砍掉这段冤枉电，3GPP Rel-13/14 提供了 **释放辅助指示（Release Assistance Indication, RAI）**：
- 若终端只需单向上报一包数据、不需要云端回包，发包时置位 `RAI = 1 (No further UL or DL data)`，基站收到上行包后**立即在几毫秒内下发 `RRCConnectionRelease`**；
- 若终端发完上行包只等云端回 1 条 CoAP ACK，置位 `RAI = 2 (Only single DL packet expected)`，基站一旦转发完那条下行 ACK 就立刻释放连接！实测开启 RAI + `T3324 = 0 s` 可将单次 CE0 通信能耗从 $33.8\text{ mC}$ 压降至 **$11.5\text{ mC}$ 以下**。

针对燃气表这类“平时十年不动、一旦欠费或抢修又希望能半小时内关阀”的场景，最优工程解法是 **“白天 eDRX + 夜间 PSM” 或 “超长周期 eDRX ($2,621.44\text{ s} \approx 43.7\text{ min}$) + `T3324` 组合”**：将 `T_eDRX` 设为 $43.7\text{ min}$（每天仅醒来听 $33$ 次寻呼，寻呼日耗电骤降至 $68\text{ mC}$），既保留了 $45\text{ 分钟}$ 级的应急下行控制可达性，又把电池寿命拉回到 **8 年以上**。

---

## 4. 真实失效边界与现网隐蔽陷阱

1. **应用层误用 DNS + TCP + TLS 1.2 彻底炸穿单包电量预算**：
   上述库仑账本成立的前提是使用 **UDP / CoAP（结合 DTLS Connection ID 会话恢复）或 DoNAS 非 IP 直传**。若有团队偷懒直接在 NB-IoT 上跑标准 `DNS 查询 (1 RTT) + TCP 三次握手 (1.5 RTT) + TLS 1.2 证书握手 (2 RTT) + MQTT CONNECT/PUBLISH/DISCONNECT (3 RTT)`，单次上报要来回交互 **$14\sim 18$ 个数据包、总字节暴涨至 $5.5\text{ KB}$**！在 CE1/CE2 下单次交互耗时飙升至 $45\sim 120\text{ s}$，单节电池不到 **11 个月** 就会彻底报废。
2. **省成本砍掉外部 $32.768\text{ kHz}$ 晶振导致 eDRX 寻呼窗口脱靶（Miss PTW）**：
   有些低价模组方案为了省 $0.08\text{ USD}$，使用芯片内部 RC 振荡器（温漂高达 $\pm 500\text{ ppm}$）维持 `eDRX` 睡眠计时。休眠 $T_{\text{eDRX}} = 2621.44\text{ s}$ 后，终端本地时钟漂移高达 $2621.44 \times 5\times 10^{-4} = \mathbf{\pm 1.31\text{ 秒}}$！而基站下发寻呼的时机（Paging Occasion）精确到毫秒级，终端要么必须提前 $1.5\text{ s}$ 开接收机苦等白烧电，要么直接错过寻呼窗口导致远程指令 100% 丢失。启用长周期 eDRX 必须配备 **$\le \pm 20\text{ ppm}$ 的外部 $32.768\text{ kHz}$ 石英晶体**。
3. **核心网下行缓存溢出丢包（MME / SGW Downlink Buffer Overflow）**：
   当终端处于长达 $24\text{ 小时}$ 的 PSM 深睡时，云端发往终端的下行指令暂存在运营商核心网 S-GW 或 SCEF 队列中。绝大多数现网运营商对单终端 PSM 休眠期缓存包数上限仅设为 **$1\sim 5$ 个数据包（或超时自动丢弃）**！若后台系统在终端休眠期连续重发 10 条查询命令，前序或后续关键配置包会被核心网静默丢弃，应用层必须设计“收到终端唤醒上行心跳后，云端再实时下发待办指令队列”的拉取（Pull）握手机制。

## 参考文献

[1] 3GPP, "Architecture enhancements to facilitate communications with packet data networks and applications," Technical Specification TS 23.682, V17.3.0, 2022.
[2] 3GPP, "Non-Access-Stratum (NAS) protocol for Evolved Packet System (EPS); Stage 3," Technical Specification TS 24.301, V17.10.0, 2023.
[3] 3GPP, "Mobile radio interface Layer 3 specification; Core network protocols; Stage 3," Technical Specification TS 24.008, V17.9.0, 2023.
[4] A. Sultania, P. Zand, C. Blondia, and J. Famaey, "Energy Modeling and Evaluation of NB-IoT with PSM and eDRX," in *Proc. IEEE Globecom Workshops (GC Wkshps)*, Abu Dhabi, UAE, Dec. 2018, pp. 1–7.
[5] M. Lauridsen, R. Krigslund, M. Rohr, and G. Madueno, "An Empirical NB-IoT Power Consumption Model for Battery Lifetime Estimation," in *Proc. IEEE 87th Vehicular Technology Conference (VTC Spring)*, Porto, Portugal, June 2018, pp. 1–5.
[6] B. Martinez, F. Adelantado, A. Bartoli, and X. Vilajosana, "Exploring the Performance Boundaries of NB-IoT," *IEEE Internet of Things Journal*, vol. 6, no. 3, pp. 5702–5712, June 2019.
