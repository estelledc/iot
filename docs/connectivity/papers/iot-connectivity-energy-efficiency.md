---
schema_version: '1.0'
id: iot-connectivity-energy-efficiency
title: IoT连接技术能效对比与优化方向
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 20
prerequisites:
  - lpwan-comparison
  - ble-power-consumption-profiling
tags:
  - 能效
  - 功耗
  - BLE
  - LoRaWAN
  - NB-IoT
  - ADR
  - 电池寿命
---
# IoT连接技术能效对比与优化方向

无线物联网选型中最具迷惑性的误区，是把“物理层峰值比特率高”等同于“发包省电”——例如认为 Wi-Fi 空口速率达 $54\text{ Mbps}$，发送 $50\text{ B}$ 传感数据只需几微秒，理应比 $250\text{ kbps}$ 或数 kbps 的窄带协议更省电池。

工程实测结论恰恰相反：电池供电传感器绝大多数时候单次仅传输 $10\sim 100\text{ B}$ 短报文。在一个完整上报周期内，真正把净荷比特推送上天线所花的能量往往不到总耗电的 $1\%\sim 30\%$；其余电量全被**晶振起振与协议同步握手（扫描关联、DHCP、蜂窝下行重同步）、协议强制开启的下行确认/监听接收窗（如 LoRaWAN RX1/RX2 或蜂窝 RRC 尾态驻留）以及长达数千秒休眠期的微安级底电流积分**吃掉 [1, 2]。唯有建立统一的全周期焦耳能量账本，才能准确预估纽扣或锂亚电池的真实寿命。

---

## 1. 全周期电流剖面与每比特焦耳能耗统一模型

任何周期唤醒上报（周期时长 $T_{\text{cycle}}$）的无线物联网节点，其单周期功率—时间积分曲线都可拆解为如下四个物理阶段（芯片级实测采集方法参见 [BLE 功耗剖析与测量](ble-power-consumption-profiling.md)）：

```text
 功率 P(t)
  ▲              ┌──────────┐
  │              │2.上行发射│ P_TX × T_TX (射频 PA 主导: 15 mW ~ 800 mW)
  │              │          │
  │      ┌───────┤          ├──────────────┐
  │      │1.唤醒 │          │3.下行窗/尾态 │ P_overhead × T_sync (PLL锁定+握手+RX监听+RRC释放等待)
  │      │与同步 │          │  监听与释放  │
  │──────┴───────┴──────────┴──────────────┴───────────────────────────────► 时间 t
  │ 4. 深度休眠漏电积分 P_sleep × T_sleep (RTC + RAM 保持: 3 μW ~ 20 μW)
  └◄────────────────────── 完整业务上报周期 T_cycle ──────────────────────►
```

### 1.1 每有效载荷比特能耗方程 $E_{\text{bit}}$

设单次应用层有效净荷为 $N_{\text{payload}}$ 比特（不含物理层前导码、MAC/IP 帧头与 CRC 校验位），节点供电电压为 $V_{\text{DD}}$。将阶段 1（MCU/晶振唤醒与同步握手）和阶段 3（协议强制接收窗口与连接释放尾态）合并记为协议控制与同步开销项 $E_{\text{overhead}} = P_{\text{overhead}} T_{\text{sync}}$，单周期内平摊到**每个有效应用比特上的总焦耳能耗 $E_{\text{bit}}$** 为：

$$E_{\text{bit}} = \frac{P_{\text{TX}} T_{\text{TX}} + P_{\text{overhead}} T_{\text{sync}} + P_{\text{sleep}} T_{\text{sleep}}}{N_{\text{payload}}} \quad (\text{J/bit})$$

式中各物理量定义与单位如下：
- $P_{\text{TX}} = V_{\text{DD}} I_{\text{TX}}$（$\text{W}$）、$T_{\text{TX}}$（$\text{s}$）：射频功放处于上行有效调制发射态的整机直流功率与空中驻留时长（Time-on-Air）；
- $P_{\text{overhead}}$（$\text{W}$）、$T_{\text{sync}}$（$\text{s}$）：为促成此次传输而付出的全部非净荷活跃功耗与时长，包含高频晶振稳定、信道扫描/关联/安全握手、蜂窝控制信道盲检、下行 RX 监听窗及连接释放等待；
- $P_{\text{sleep}} = V_{\text{DD}} I_{\text{sleep}}$（$\text{W}$）、$T_{\text{sleep}} = T_{\text{cycle}} - T_{\text{TX}} - T_{\text{sync}}$（$\text{s}$）：深度休眠态（如 NB-IoT PSM、MCU Stop/Standby 态）静态功率与休眠时长。

若无线信道存在分组误包率 $\text{PER} \in [0, 1)$ 且启用确认重传，主动阶段（发射 + 协议开销）平均需重复 $\frac{1}{1 - \text{PER}}$ 次。给定标称容量为 $C_{\text{mAh}}$（$\text{mAh}$）、考虑高低温折损与自放电后的有效可用能量系数为 $\eta_{\text{batt}}$（典型 $0.70\sim 0.85$）的电池，节点理论续航年限 $L_{\text{years}}$ 为：

$$E_{\text{cycle}} = \frac{P_{\text{TX}} T_{\text{TX}} + P_{\text{overhead}} T_{\text{sync}}}{1 - \text{PER}} + P_{\text{sleep}} T_{\text{sleep}}, \qquad L_{\text{years}} = \frac{3.6 \cdot C_{\text{mAh}} \cdot V_{\text{DD}} \cdot \eta_{\text{batt}}}{E_{\text{cycle}}} \cdot \frac{T_{\text{cycle}}}{31{,}536{,}000}$$

（注：$1\text{ mAh} \times 1\text{ V} = 3.6\text{ J}$，一年合 $31{,}536{,}000\text{ s}$）。

---

## 2. 手算算例：五种主流连接技术每小时上报 $50\text{ B}$ 载荷的真实毫焦账本

为消除模糊定性描述，现设定完全统一的业务基准，基于主流商用芯片数据手册典型电流（供电电压统一取 $V_{\text{DD}} = 3.3\text{ V}$，BLE 取纽扣电池 $3.0\text{ V}$）逐项手算：
- **统一业务任务**：每 **$T_{\text{cycle}} = 1\text{ 小时} = 3600\text{ s}$** 唤醒一次，可靠投递 **$50\text{ B}$（$N_{\text{payload}} = 400\text{ bits}$）** 传感器净荷（初传无丢包基准 $\text{PER} = 0$；广域网参数背景参见 [LPWAN 技术对比](lpwan-comparison.md)）。

### 2.1 五种方案分项物理核算

1. **BLE 5.0 非连接扩展广播（Nordic nRF52840 @ $0\text{ dBm}, 1\text{ Mbps PHY}, 3.0\text{ V}$）**
   - **发射项 $P_{\text{TX}} T_{\text{TX}}$**：单包物理帧（前导 + 地址 + 广播头 + $50\text{ B}$ + CRC 共 $66\text{ B} = 0.528\text{ ms}$）在 3 个广播信道连发 1 轮，$T_{\text{TX}} = 3 \times 0.528 = \mathbf{1.58\text{ ms}}$；整机发射电流 $5.3\text{ mA}$（$P_{\text{TX}} = 15.9\text{ mW}$）$\implies E_{\text{TX}} = \mathbf{0.025\text{ mJ}}$。
   - **同步/切换开销 $P_{\text{overhead}} T_{\text{sync}}$**：MCU 从 System ON 唤醒、$32\text{ MHz}$ 晶振起振及 3 信道频点切换总耗时 $T_{\text{sync}} = 1.80\text{ ms}$，平均功率 $9.0\text{ mW} \implies E_{\text{overhead}} = \mathbf{0.016\text{ mJ}}$。
   - **休眠项 $P_{\text{sleep}} T_{\text{sleep}}$**：RTC + RAM 保持电流 $1.5\,\mu\text{A}$（$P_{\text{sleep}} = 4.5\,\mu\text{W}$），$3599.997\text{ s}$ 积分得 $E_{\text{sleep}} = \mathbf{16.200\text{ mJ}}$。
   - *诊断*：单次主动射频动作总共只花 **$0.041\text{ mJ}$（$41\,\mu\text{J}$）**，而 1 小时静态休眠漏电花掉 $16.20\text{ mJ}$（占总能耗 **$99.75\%$**）！此时再优化空口速率毫无意义，选一颗亚微安休眠的 MCU 才是寿命唯一抓手。

2. **LoRaWAN Class A — SF7（Semtech SX1262 DC-DC 模式 @ $868\text{ MHz}, 125\text{ kHz}, \text{CR}=4/5, +14\text{ dBm}, 3.3\text{ V}$）**
   - **发射项**：$50\text{ B}$ 净荷加 $13\text{ B}$ LoRaWAN 帧头共 $63\text{ B}$。按 LoRa 符号公式，SF7 单符号 $T_{\text{sym}} = \frac{2^7}{125\text{ kHz}} = 1.024\text{ ms}$，$8$ 符号前导码加载荷共 $115.25$ 个符号，精确空口时长 **$T_{\text{TX}} = 118.0\text{ ms}$**；$+14\text{ dBm}$ 整机电流 $45\text{ mA}$（$P_{\text{TX}} = 148.5\text{ mW}$）$\implies E_{\text{TX}} = 0.1485 \times 0.118 = \mathbf{17.52\text{ mJ}}$。
   - **开销项（RX1/RX2 强制开窗）**：Class A 规范要求上行结束后延迟 $1\text{ s}$ 和 $2\text{ s}$ 依次打开 RX1、RX2 侦听下行前导码；无下行时两次前导检测加晶振唤醒共占活跃接收 $T_{\text{sync}} = 32\text{ ms}$，接收功率 $19.8\text{ mW}$（$6\text{ mA}$）$\implies E_{\text{overhead}} = \mathbf{0.63\text{ mJ}}$。
   - **休眠项**：MCU + SX1262 暖启动睡眠合计 $1.5\,\mu\text{A}$（$4.95\,\mu\text{W} \times 3599.85\text{ s}$）$\implies E_{\text{sleep}} = \mathbf{17.82\text{ mJ}}$。周期总计 **$35.97\text{ mJ}$**（主动发射与休眠各占约一半）。

3. **LoRaWAN Class A — SF12（同硬件，扩频因子升至最高档 SF12，开启低速率优化 $\text{DE}=1$）**
   - **发射项**：SF12 单符号膨胀 $32$ 倍至 $T_{\text{sym}} = \frac{4096}{125\text{ kHz}} = 32.768\text{ ms}$，$63\text{ B}$ 帧共 $85.25$ 个符号，精确空口时长暴涨至 **$T_{\text{TX}} = 2793.5\text{ ms} \approx 2.794\text{ s}$**！发射能耗飙升至 $E_{\text{TX}} = 0.1485\text{ W} \times 2.7935\text{ s} = \mathbf{414.83\text{ mJ}}$（比 SF7 暴增 **$23.7$ 倍**！）。
   - **开销项**：因符号变长，RX1/RX2 两次前导检测开窗时间同步拉长至 $T_{\text{sync}} = 290\text{ ms} \times 19.8\text{ mW} \implies E_{\text{overhead}} = \mathbf{5.74\text{ mJ}}$。
   - **休眠项**：$17.80\text{ mJ}$。周期总计 **$438.37\text{ mJ}$**（**$94.6\%$ 电量被漫长的 $2.8\text{ s}$ 射频发射烧光**）。

4. **NB-IoT（PSM 唤醒 + Rel-14/16 RAI 快速释放，浅层覆盖 CE0 @ $+23\text{ dBm}, 3.3\text{ V}$）**
   - **发射项**：NPRACH 前导码 + NPUSCH 单音/多音上传 $50\text{ B}$ CoAP/UDP 包，累计上行功放开启 $T_{\text{TX}} = 45\text{ ms}$；$+23\text{ dBm}$ 峰值电流 $220\text{ mA}$（$P_{\text{TX}} = 726\text{ mW}$）$\implies E_{\text{TX}} = \mathbf{32.67\text{ mJ}}$。
   - **开销项（同步 + 调度 + RAI 秒切休眠）**：从 PSM 醒来捕获窄带主辅同步信号（NPSS/NSSS）、监听 NPDCCH 授权并携带**释放辅助指示（RAI）** 立即退回 PSM，活跃控制期 $T_{\text{sync}} = 460\text{ ms}$，平均功率 $140\text{ mW} \implies E_{\text{overhead}} = \mathbf{64.40\text{ mJ}}$。（*警告*：若固件未置位 `RAI`，终端必须在连接态白等基站 $10\sim 20\text{ s}$ 不活动定时器超时，单次开销将恶化至 **$1{,}200+\text{ mJ}$**！）。
   - **休眠项**：PSM 态电流 $3.0\,\mu\text{A}$（$9.9\,\mu\text{W} \times 3599.5\text{ s}$）$\implies E_{\text{sleep}} = \mathbf{35.64\text{ mJ}}$。周期总计 **$132.71\text{ mJ}$**。

5. **Wi-Fi 4 / 802.11n（深睡断链冷唤醒 $\to$ WPA2 重关联 + 静态 IP 直发 UDP $50\text{ B}$ @ $+18\text{ dBm}, 3.3\text{ V}$）**
   - **发射项**：$50\text{ B}$ UDP 帧在 OFDM 高速率下的纯空口发射时间确实极短，$T_{\text{TX}} \approx \mathbf{0.08\text{ ms}}$（峰值 $240\text{ mA}, 792\text{ mW}$），**净荷发射仅耗能 $E_{\text{TX}} = 0.063\text{ mJ}$**！
   - **开销项（致命的建链税）**：从深度休眠醒来引导射频校准、扫描信标、802.11 Open Auth/Assoc 及 WPA2 四次 EAPOL 密钥握手，即便写死静态 IP 跳过 DHCP 也需耗时 $T_{\text{sync}} = 380\text{ ms}$（CPU + RX 平均 $310\text{ mW}$）$\implies E_{\text{overhead}} = \mathbf{117.80\text{ mJ}}$（若跑动态 DHCP 达 $1.6\text{ s}$，开销直冲 **$500\text{ mJ}$**！）。
   - **休眠项**：深睡 $5.0\,\mu\text{A}$（$16.5\,\mu\text{W} \times 3599.6\text{ s}$）$\implies E_{\text{sleep}} = \mathbf{59.39\text{ mJ}}$。周期总计 **$177.25\text{ mJ}$**——**主动能耗中 $99.95\%$ 全是关联握手开销**！

### 2.2 $50\text{ B} / \text{小时}$ 跨协议毫焦账本汇总对照表

| 无线体制（$T_{\text{cycle}}=3600\text{ s}$, $50\text{ B}$） | 净荷发射 $E_{\text{TX}}$ | 同步与尾态开销 $E_{\text{overhead}}$ | 1h 休眠漏电 $E_{\text{sleep}}$ | 单周期总能耗 $E_{\text{cycle}}$ | 每有效比特能耗 $E_{\text{bit}}$ | 主导能耗瓶颈 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **BLE 5.0 广播 ($0\text{ dBm}$)** | **$0.025\text{ mJ}$** | $0.016\text{ mJ}$ | **$16.20\text{ mJ}$** | **$16.24\text{ mJ}$** | **$40.6\,\mu\text{J/bit}$** | 休眠静态底电流 ($99.7\%$) |
| **LoRaWAN SF7 ($+14\text{ dBm}$)** | $17.52\text{ mJ}$ | $0.63\text{ mJ}$ | $17.82\text{ mJ}$ | **$35.97\text{ mJ}$** | **$89.9\,\mu\text{J/bit}$** | 空口发射 + 休眠均衡 |
| **NB-IoT PSM+RAI ($+23\text{ dBm}$)** | $32.67\text{ mJ}$ | **$64.40\text{ mJ}$** | $35.64\text{ mJ}$ | **$132.71\text{ mJ}$** | **$331.8\,\mu\text{J/bit}$** | 蜂窝下行同步与控制握手 |
| **Wi-Fi 4 冷唤醒静态 IP** | **$0.063\text{ mJ}$** | **$117.80\text{ mJ}$** | $59.39\text{ mJ}$ | **$177.25\text{ mJ}$** | **$443.1\,\mu\text{J/bit}$** | **WPA2 重关联握手 ($99.9\%$ 主动电)** |
| **LoRaWAN SF12 ($+14\text{ dBm}$)** | **$414.83\text{ mJ}$** | $5.74\text{ mJ}$ | $17.80\text{ mJ}$ | **$438.37\text{ mJ}$** | **$1{,}095.9\,\mu\text{J/bit}$** | **$2.79\text{ s}$ 极长空口发射 ($94.6\%$)** |

---

## 3. 四大系统级省电工程杠杆

1. **先砍空口时长与尾态，后降发射功率（PA 效率非线性定律）**：集成 CMOS 功放的直流转换效率在最大额定功率点最高。以 SX1262 为例，发射功率从 $+14\text{ dBm}$（$25\text{ mW}$）下调 $7\text{ dB}$ 至 $+7\text{ dBm}$（$5\text{ mW}$，射频辐射缩水 $80\%$），供电电流仅从 $45\text{ mA}$ 缓降至 $29\text{ mA}$（直流耗电仅省 $35\%$）[4]；而把扩频因子从 SF12 降一级到 SF11，空口时长和发射耗电直接**立砍 $50\%$**。因此 ADR 调优永远优先降扩频因子/提调制码率，其次必须开启 NB-IoT `RAI` 或 Wi-Fi 6 **目标唤醒时间（TWT，免除每次唤醒重新跑 WPA2/DHCP 关联）**。
2. **多包批次聚合摊薄高握手税协议**：在 NB-IoT 与 Wi-Fi 中，单次唤醒的固定同步税 $E_{\text{overhead}}$ 高达 $64\sim 118\text{ mJ}$，而多传 $50\text{ B}$ 净荷的边际发射能耗仅增加 $0.06\sim 5\text{ mJ}$。只要业务非紧急告警，在本地 Flash/FRAM 攒够 $12$ 小时（$12 \times 50 = 600\text{ B}$）一次性打包发走，即可将 NB-IoT 与 Wi-Fi 的每比特开销税直接摊薄 **$12$ 倍**。

---

## 4. 失效边界与电池物理陷阱

1. **锂亚硫酰氯电池（$\text{Li-SOCl}_2$）钝化膜内阻引发“满电重启死锁”**：水表与地磁普遍采用十年寿命的 ER18505 锂亚电池，其化学特性靠负极表面生成氯化锂（$\text{LiCl}$）钝化膜锁住极低自放电（$<1\%/\text{年}$），但也导致长期休眠后等效串联内阻（ESR）在 $-20^\circ\text{C}$ 低温下飙升至 **$15\sim 30\,\Omega$**！当 NB-IoT 或 Wi-Fi 模组唤醒瞬间拉取 $220\text{ mA}$ 发射脉冲电流时，内阻压降高达 $0.22\text{ A} \times 20\,\Omega = \mathbf{4.4\text{ V}}$，直接把 $3.6\text{ V}$ 电池端电压拉垮至 $1.8\text{ V}$ 触发 MCU 欠压复位（BOR），重启后再次重连又再次拉垮，几小时内耗干整颗新电池。高脉冲射频模组搭配锂亚电池时，**必须在电源轨并联低漏电混合脉冲电容（HLC / 超级电容）** 扛住百毫安瞬态电流 [2]。
2. **深覆盖重传击穿实验室静态寿命预测**：前表 NB-IoT $132.7\text{ mJ}$ 基于浅覆盖 CE0；一旦水表装进铸铁井盖下方掉入 CE2（$64$ 次重复），单次发射时长从 $45\text{ ms}$ 膨胀至 $2.2\text{ s}$，单包能耗突破 **$1{,}800\text{ mJ}$**，标称“10 年续航”在现场不到 11 个月即宣告断电。产品立项做电池选型必须按目标部署现场 **P90 最差覆盖等级与实测重传率** 留足 $30\%\sim 50\%$ 容量余量。

---

## 参考文献

1. G. Callebaut, G. Leenders, J. Van Mulders, G. Ottoy, L. De Strycker, and L. Van der Perre, "The Art of Designing Remote IoT Devices — Technologies and Strategies for a Long Battery Life," *Sensors*, vol. 21, no. 3, Art. no. 913, Jan. 2021.
2. M. Lauridsen, R. Krigslund, M. Rohr, and G. Madueno, "An Empirical NB-IoT Power Consumption Model for Battery Lifetime Estimation," in *Proc. IEEE 87th Vehicular Technology Conference (VTC Spring)*, Porto, Portugal, June 2018, pp. 1–5.
3. Nordic Semiconductor, *nRF52840 Product Specification v1.8* & *Online Power Profiler for BLE / LTE-M / NB-IoT (nRF9160)*, 2023.
4. Semtech Corporation, *SX1261/2 Long Range, Low Power, sub-GHz RF Transceiver Datasheet*, Rev. 2.1, 2021 (and *LoRa Modem Calculator Tool* time-on-air equations).
5. 3GPP TR 45.820, *Cellular system support for ultra-low complexity and low throughput Internet of Things (CIoT)*, Release 13 (Annex E Power consumption evaluation methodology).
6. IEEE Std 802.11ax-2021, *IEEE Standard for Information Technology — Wireless LAN MAC and PHY Specifications — Amendment 1: Enhancements for High-Efficiency WLAN*, May 2021 (Target Wake Time TWT power save).
