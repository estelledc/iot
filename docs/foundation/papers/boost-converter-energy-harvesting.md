---
schema_version: '1.0'
id: boost-converter-energy-harvesting
title: Boost升压转换器在能量采集中的应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - buck-converter-design-iot
tags:
  - Boost
  - 能量采集
  - 冷启动
  - MPPT
  - 超电容
  - BQ25570
  - 微功率
---
# Boost升压转换器在能量采集中的应用

## 1. 工程痛点：为什么 0.5 V 室内光伏片或温差发电片（TEG）接上普通升压芯片根本起不来机，好不容易升起来了反而把微弱电能全烧在了芯片静态电流里？

在无电池（Battery-Free）智能楼宇温湿度贴片、工业管道温差发电（TEG）无线测温节点以及室内弱光光伏电子价签中，环境能量采集换能器（Harvester）输出的原始电能呈现出两大极端物理特性：
1. **超低开路电压与极高内阻**：单结室内弱光光伏片输出仅 $0.4\text{–}0.6\text{ V}$，温差仅 $\Delta T = 5\,^\circ\text{C}$ 的热电堆（TEG）输出更是低至 **$50\text{–}150\text{ mV}$**，且可用输入功率往往只有 **$10\ \mu\text{W} \sim 500\ \mu\text{W}$**；
2. **普通 Boost 转换器死于“冷启动门限墙（Cold-Start Wall）”与静态电流黑洞**：常规通用同步升压芯片（如 `MT3608`、`TPS61023`）需要至少 $0.9\text{–}1.8\text{ V}$ 才能开启内部硅 MOSFET 栅极驱动，且自身静态电流 $I_q \approx 20\text{–}100\ \mu\text{A}$（折合耗电 $60\text{–}300\ \mu\text{W}$）——芯片自己还没开始升压，就把全部环境微功率吞噬一空！

专为能量采集打造的**超微功耗 Boost 能量管理 IC**（如 TI `BQ25504`/`BQ25570`、ADI `LTC3108`、e-peas `AEM10941`），正是凭借 **超低冷启动电荷泵/谐振变压器 + 分数开路电压最大功率点跟踪（FOCV-MPPT） + 纳安级脉冲频率调制（PFM） + 迟滞储能门控释放** 四大硬件绝技，把几十微瓦的环境微弱能量蓄积成驱动 BLE/LoRa 无线发射的毫瓦级能量脉冲。

---

## 2. 能量采集微功率 Boost 全链路架构与冷启动双阶段状态机

```text
  [室内光伏 / TEG / RF 整流] (V_in = 0.05~0.6V, P_in = 20~300 μW, 内阻 R_s)
         │
         ▼
  +-------------------------------------------------------------------------------+
  |  微功率能量采集 Boost 控制器 (以 TI BQ25570 / e-peas AEM10941 为例)           |
  |                                                                               |
  |  [阶段 1: 冷启动电荷泵 (Cold Start)] ──► 仅需 V_in >= 330~600 mV (或 LTC3108  |
  |     靠外部 1:100 变压器低至 20 mV!)，以 ~15% 效率缓慢把 V_STOR 充至 1.8 V     |
  |                  │ (一旦 V_STOR >= 1.8V，彻底关闭冷启动泵，切入主高效引擎!)   |
  |                  ▼                                                            |
  |  [阶段 2: 纳安级同步 Boost 主引擎 (Iq = 488 nA, η = 85~92%)]                  |
  |     ├─ FOCV-MPPT 采样保持: 每 16 秒断开输入 256 ms 测 V_OC，钳位 V_in = k·V_OC|
  |     └─ PFM 不连续脉冲升压: 积蓄电荷至 V_STOR 超级电容 / 固态微电池 (3.0~4.2V) |
  +-----------------------------------+-------------------------------------------+
                                      │ 仅当 V_STOR >= V_BAT_OK_HIGH (如 3.3V) 才拉高 BAT_OK!
                                      ▼
                     [高侧负载开关 / 内置微功耗 Buck] ──► MCU + BLE/LoRa (突发采样发射，
                                                          直到 V_STOR 跌至 V_BAT_OK_LOW = 2.4V 彻底断电!)
```

- **为什么绝对不能把 MCU 直接并联在超级电容上（无迟滞释放门控的“死锁陷阱”）？**
    如果超级电容从 $0\text{ V}$ 开始缓慢充电且直接连着 MCU，当电压刚爬到 $1.4\text{ V}$ 左右时，MCU 内部上电复位电路（POR）和漏电电流瞬间激增至 $200\ \mu\text{A}$——正好超过光伏片的 $100\ \mu\text{A}$ 充电能力！于是电容电压**永远卡死在 $1.4\text{ V}$ 既起不来机也充不上去**！必须借助 Boost IC 内置的迟滞电压监控器（`VBAT_OK`），在充电期彻底物理切断后端负载，攒够高电压 $V_{\text{high}}$ 后一次性开闸释放能量包。

---

## 3. 核心物理模型与两套不跳步微功率手算算例

### 3.1 算例一：最大功率点跟踪（FOCV-MPPT）阻抗匹配与冷启动储能电容精确选型

不同环境换能器的最大功率点电压 $V_{\text{MPP}}$ 与开路电压 $V_{\text{OC}}$ 之间存在稳定的比例常数 $k_{\text{MPP}}$：
- **温差发电片（TEG）与线性内阻压电/射频整流源**：由最大功率传输定理（负载等效阻抗匹配源内阻 $R_{\text{in}} = R_s$），最大功率严格发生在 **$V_{\text{MPP}} = 0.50 \, V_{\text{OC}}$**（$k_{\text{MPP}} = 50\%$）；
- **硅基/非晶硅光伏片（PV）**：受 PN 结指数伏安特性支配，最大功率点位于 **$V_{\text{MPP}} \approx 0.75 \sim 0.80 \, V_{\text{OC}}$**（室内弱光取 $k_{\text{MPP}} = 80\%$）。

若室内光伏片在 $200\text{ lux}$ 办公照明下开路电压 $V_{\text{OC}} = 1.00\text{ V}$、短路电流 $I_{\text{SC}} = 150\ \mu\text{A}$，最大可用功率 $P_{\text{MPP}} \approx 0.80\text{ V} \times 125\ \mu\text{A} = \mathbf{100\ \mu\text{W}}$。经效率 $\eta_{\text{boost}} = 85\%$ 的 `BQ25570` 升压并扣除自身静态电流损耗（$0.5\ \mu\text{A} \times 3.3\text{ V} = 1.65\ \mu\text{W}$）与超级电容漏电（$1.0\ \mu\text{A} \times 3.3\text{ V} = 3.3\ \mu\text{W}$），净存入超级电容的有效充电功率为：

$$P_{\text{net}} = \eta_{\text{boost}} P_{\text{MPP}} - P_{\text{loss}} = 0.85 \times 100 - (1.65 + 3.3) \approx \mathbf{80.05\ \mu\text{W}}$$

### 3.2 算例二：储能超级电容容量 $C_{\text{stor}}$ 与无电池 BLE 节点最快上报周期手算

设上述无电池 BLE 温湿度节点每次唤醒完成“上电初始化 + SHT40 测温 + 3 信道 BLE 广播”所需的单次总能量为 **$E_{\text{burst}} = 1.20\text{ mJ}$**（例如 $10\text{ mA} \times 3.0\text{ V} \times 40\text{ ms}$），设定 Boost 释放窗口迟滞门限为 $V_{\text{high}} = 3.30\text{ V}$ 开闸、$V_{\text{low}} = 2.30\text{ V}$ 关闸（电容释放出的可用能量 $\Delta E = \frac{1}{2} C_{\text{stor}}(V_{\text{high}}^2 - V_{\text{low}}^2)$）：

1. **最小必需储能电容值 $C_{\text{stor, min}}$**（留 $1.5\times$ 老化与 ESR 压降安全系数，即至少储存 $1.80\text{ mJ}$）：

    $$C_{\text{stor, min}} = \frac{2 \times 1.80 \times 10^{-3}\text{ J}}{3.30^2 - 2.30^2} = \frac{3.60 \times 10^{-3}}{10.89 - 5.29} = \frac{3.60 \times 10^{-3}}{5.60} \approx \mathbf{643\ \mu\text{F}}$$

    工程选用 **$C_{\text{stor}} = 1{,}000\ \mu\text{F}$（$1\text{ mF}$）超低漏电聚合物/钽电容或 $10\text{ mF}$ 微型超容**（切记：容量并非越大越好！如果盲目塞进一颗 $1\text{ F}$ 大超容，光是从 $0\text{ V}$ 冷启动充到 $3.3\text{ V}$ 就要耗时超过 **15 小时**，且大超容漏电流高达 $5\text{–}15\ \mu\text{A}$ 直接反杀微弱采集功率！）。
2. **稳态连续工作最短上报周期 $T_{\text{report}}$**：

    $$T_{\text{report}} = \frac{E_{\text{burst}}}{P_{\text{net}}} = \frac{1.20 \times 10^{-3}\text{ J}}{80.05 \times 10^{-6}\text{ W}} \approx \mathbf{15.0\text{ 秒}}$$

    即在普通办公室灯光下，无需任何电池即可实现每 **15 秒** 自动发出一帧 BLE 温湿度广播！

---

## 4. 关键器件选型矩阵与微功率电感参数要点

| 能量采集 Boost 芯片 | 最低冷启动电压 $V_{\text{CS}}$ | 主引擎静态电流 $I_q$ | 内置特性 | 最佳适配换能器 |
|---------------------|----------------------------------|----------------------|----------|----------------|
| **TI `BQ25570`** | $600\text{ mV}$（热启动后低至 $100\text{ mV}$） | **$488\text{ nA}$** | 同步 Boost + FOCV-MPPT + 集成微功耗降压 Buck + `VBAT_OK` | 室内/室外微型光伏片、高电压热电堆 |
| **e-peas `AEM10941`** | **$380\text{ mV}$**（仅需 $3\ \mu\text{W}$ 即可冷启！） | **$400\text{ nA}$** | 双路 LDO 输出 + 自动双储能切换（超容+一次电池备份） | 极暗室内光伏（$<50\text{ lux}$）、无电池电子价签 |
| **ADI `LTC3108`** | **$20\text{ mV}$**（业界最低！配 1:100 耦合升压变压器） | $6\ \mu\text{A}$（低效区） | 专为超低压毫伏级源设计，无 MPPT | 微小温差（$\Delta T = 2\text{–}5\,^\circ\text{C}$）工业管道 TEG |

- **微功率电感选型铁律**：在 $10\text{–}100\ \mu\text{W}$ PFM 脉冲模式下，Boost 每次只打一发几十毫安的窄电感电流脉冲（典型电感值 **$L = 22\ \mu\text{H}$**，屏蔽绕线电感，直流电阻 $\text{DCR} < 0.3\ \Omega$，饱和电流 $I_{\text{sat}} \ge 400\text{ mA}$），严禁选用高磁芯损耗的廉价叠层磁珠电感。

---

## 5. 真实失效边界与硬件防坑红线

1. **忽略超容等效串联电阻（ESR）导致的发射瞬间电压塌陷**：
    部分廉价纽扣式 $0.22\text{ F}$ 碳双电层超级电容内阻 $\text{ESR}$ 高达 **$50\text{–}100\ \Omega$**！当 BLE 节点突发抽取 $15\text{ mA}$ 射频发射电流时，仅内阻压降就吃掉 $15\text{ mA} \times 80\ \Omega = \mathbf{1.20\text{ V}}$，瞬间触发 `VBAT_OK` 关闸断电！必须在高内阻超容两端并联一颗 **$100\text{–}220\ \mu\text{F}$ 低 ESR 陶瓷/聚合物电容** 充当高频脉冲缓冲级，或直接选用低 ESR 锂离子电容器（LIC，ESR $< 0.2\ \Omega$）。
2. **输入过压击穿低耐压 Boost 芯片**：
    室内光伏片拿到阳光直射窗台时，开路电压会翻倍且短路电流暴增 $100$ 倍；大多数微功率 Boost 输入端绝对最大耐压仅 $5.0\text{–}5.5\text{ V}$。输入端必须确认光伏片最高低温开路电压（$-20\,^\circ\text{C}$ 时硅电池 $V_{\text{OC}}$ 还会升高 $+15\%$）低于芯片 $V_{\text{in, max}}$，并配低漏电稳压钳位管保护。

---

## 参考文献

[1] Texas Instruments, *BQ25570 Nano Power Boost Charger and Buck Converter for Energy Harvester Powered Applications Datasheet*, Document SLUSBM2G, 2019.  
[2] Analog Devices (Linear Technology), *LTC3108 Ultralow Voltage Step-Up Converter and Power Manager Datasheet*, Rev. F, 2019.  
[3] e-peas Semiconductors, *AEM10941 Highly Efficient, Regulated Dual-Output, Ambient Energy Manager for Solar/Thermal Harvesters Datasheet*, Rev. 1.7, 2022.  
[4] R. W. Erickson and D. Maksimovic, *Fundamentals of Power Electronics*, 3rd ed., Springer, 2020 (Discontinuous Conduction Mode Boost Analysis).
