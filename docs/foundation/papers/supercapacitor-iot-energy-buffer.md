---
schema_version: '1.0'
id: supercapacitor-iot-energy-buffer
title: 超级电容在IoT能量缓冲中的应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - energy-harvesting-iot
  - battery-management-bms
  - solar-energy-harvesting-mppt
tags:
  - 超级电容
  - 能量缓冲
  - 脉冲负载
  - 混合储能
  - IoT电源
  - ESR
  - 峰值电流
---
# 超级电容在IoT能量缓冲中的应用

物联网节点在供电端常遭遇一对极端的**功率密度错配**：输入端要么是内阻高达 $30\text{--}100\,\Omega$ 的低温锂亚硫酰氯（$\text{Li-SOCl}_2$）/纽扣电池，要么是平均输出仅 $50\,\mu\text{W}$ 的室内光伏与温差能量收集器；而输出端却是瞬间抽走 **$120\text{ mA}\text{--}2.0\text{ A}$** 突发脉冲的 LoRa、NB-IoT 或 LTE Cat.1 射频功放。双电层超级电容（Electric Double-Layer Capacitor, EDLC）依靠多孔活性炭电极表面的纯物理离子吸附储能，无相变氧化还原反应，循环寿命超过 $50$ 万次且支持安培级瞬态大电流吞吐，是弥合“微功率慢充”与“瓦级突发快放”的天然功率缓冲池 [1]。

然而工程实践中两类翻车屡见不鲜：一是误把给实时时钟（RTC）备份用的**高内阻纽扣型超级电容（$\text{ESR} = 50\,\Omega$）**拿去扛射频脉冲，结果电压在发射头 $10\,\mu\text{s}$ 就瞬时塌陷死机；二是对两颗串联超级电容不做均压或盲目并联小阻值均压电阻，要么因容值公差导致单颗过压鼓包，要么被均压电阻抽干微弱的收集能量。本文严格建立**含 ESR 瞬态阶跃与电荷泄放斜坡的双约束定容方程**、推导双胞串联失配过压公式，并完成一套低温 NB-IoT 混合储能节点的寿命末期（EOL）手算选型。

---

## 1. 可用能量窗口与脉冲双约束压降模型

### 1.1 电压窗口对可用能量的非线性截断

不同于放电平台近乎平坦的电化学电池，超级电容的端电压 $V_{\text{cap}}$ 与剩余电荷 $Q = C V_{\text{cap}}$ 严格呈正比线性下跌。若缓冲电容最高充电电压为 $V_{\max}$，而后级负载（或升降压 DC-DC 转换器）的欠压关断下限为 $V_{\min}$，计入后级转换器平均效率 $\eta_{\text{conv}}$ 后，真正能被负载提取的净可用能量 $E_{\text{usable}}$ 为：

$$E_{\text{usable}} = \frac{1}{2} C \left(V_{\max}^2 - V_{\min}^2\right) \cdot \eta_{\text{conv}} = E_{\text{stored,max}} \cdot \underbrace{\left[1 - \left(\frac{V_{\min}}{V_{\max}}\right)^2\right]}_{\text{能量提取率 } \gamma_E} \cdot \eta_{\text{conv}}$$

注意电压下限 $V_{\min}$ 对电容利用率的剧烈挤压：
- 若将 $V_{\max} = 3.60\text{ V}$ 的电容直接并联在电池与 MCU 之间（无升降压转换，$V_{\min} = 3.00\text{ V}$ 即停止工作），能量提取率仅为 $\gamma_E = 1 - (3.00/3.60)^2 = \mathbf{30.6\%}$，近七成储能被锁死在电容底部无法动用；
- 若在超级电容后级接入支持 $V_{\min} = 0.80\text{ V}$ 超低启动输入的升压/升降压转换器（如 TI `TPS61099`），能量提取率立即跃升至 $\gamma_E = 1 - (0.80/3.60)^2 = \mathbf{95.1\%}$，所需超级电容体积可缩小 **$3$ 倍**！

### 1.2 脉冲放电双约束方程：欧姆 ESR 阶跃 + 电容泄放斜坡

真实的超级电容等效为理想电容 $C$、等效串联内阻 $R_{\text{ESR}}$ 与等效并联自放电漏电支路 $I_{\text{leak}}$：

```text
                       [超级电容脉冲放电端电压波形 V_term(t)]
V_init  --------.
                |  <-- 1. 瞬态欧姆阶跃跌落: Delta_V_ESR = I_peak * R_ESR (t = 0+ 瞬间发生, 与容值 C 多大毫无关系!)
V_0+            ' .
                    ' .
                        ' .  <-- 2. 电荷泄放线性斜坡: Delta_V_cap = (I_peak * Delta_t) / C
                            ' .
V_min_actual                   '--------.------------------> 必须始终 >= V_UVLO (后级最低工作电压)!
                                        | (脉冲结束 t = Delta_t, 欧姆压降立即回弹)
                               0      Delta_t            时间 t
```

当射频功放发起峰值电流为 $I_{\text{peak}}$、持续脉宽为 $\Delta t$ 的突发发射（忽略脉冲期间微弱的前级涓流补电 $I_{\text{chg}} \ll I_{\text{peak}}$）时，在脉冲即将结束的最恶劣时刻 $t = \Delta t^-$，超级电容引脚输出的最低端电压 $V_{\text{term}}(\Delta t^-)$ 为：

$$V_{\text{term}}(\Delta t^-) = V_{\text{init}} - \underbrace{I_{\text{peak}} \cdot R_{\text{ESR}}}_{\Delta V_{\text{ESR}}\text{（欧姆阶跃）}} - \underbrace{\frac{I_{\text{peak}} \cdot \Delta t}{C}}_{\Delta V_C\text{（积分压降）}} \ge V_{\text{UVLO}}$$

由此立即导出选型缺一不可的**硬性双不等式**：

$$R_{\text{ESR,EOL}} < \frac{V_{\text{init}} - V_{\text{UVLO}}}{I_{\text{peak}}}, \qquad C_{\text{EOL}} \ge \frac{I_{\text{peak}} \cdot \Delta t}{V_{\text{init}} - V_{\text{UVLO}} - I_{\text{peak}} R_{\text{ESR,EOL}}}$$

> **选型头号天坑——备份纽扣超容 vs 功率型超容**：
> 市面上常见的 `5.5 V / 0.22 F` 扁平硬币型（Coin-type）超级电容专为微安级 RTC 时钟掉电保持设计，其电解液隔膜极薄但集流体接触内阻高达 **$R_{\text{ESR}} = 30\text{--}75\,\Omega$**！哪怕它的容量有 $220\text{ mF}$，一旦遇上 $I_{\text{peak}} = 120\text{ mA}$ 的 LoRa 脉冲，第一项欧姆压降在微秒内就高达 $\Delta V_{\text{ESR}} = 0.12\text{ A} \times 50\,\Omega = \mathbf{6.0\text{ V}}$，端电压瞬间归零！射频脉冲缓冲**必须选用卷绕圆柱型（Radial Wound）或扁平叠片功率型（Prismatic Power EDLC / 锂离子混合电容 LIC，$R_{\text{ESR}} = 40\text{--}300\text{ m}\Omega$）** [2][3]。

---

## 2. 串联均压失配推导与混合储能拓扑

### 2.1 为什么两颗 $2.7\text{ V}$ 超级电容绝不能裸串联充到 $5.0\text{ V}$？

受有机电解液（乙腈或碳酸丙烯酯体系）电化学分解窗口限制，单节对称 EDLC 的额定耐压上限通常仅为 **$2.70\text{ V}$（新型高纯度体系可达 $3.00\text{ V}$）**。当系统需要直接缓冲 $3.6\text{ V}$ 锂亚电池或 $5.0\text{ V}$ 母线时，必须将两颗单节电容 $C_1, C_2$ 串联。

超级电容的出厂容量公差普遍高达 **$\pm 20\%$**（且使用中温度梯度会拉大漏电流差异）。设同一批次中 $C_1 = 0.80 C_{\text{nom}}$（偏小 $-20\%$），$C_2 = 1.20 C_{\text{nom}}$（偏大 $+20\%$），在初始放空且**无外部均压电路**时串联充至总电压 $V_{\text{tot}} = 5.00\text{ V}$。由于串联支路流过完全相等的充电电荷 $Q$，容值偏小的 $C_1$ 分得的实际电压 $V_1$ 为：

$$V_1 = V_{\text{tot}} \cdot \frac{C_2}{C_1 + C_2} = 5.00\text{ V} \times \frac{1.20}{0.80 + 1.20} = \mathbf{3.00\text{ V}} > 2.70\text{ V}$$

首次充满瞬间，$C_1$ 就被迫持续承受 **$300\text{ mV}$ 过压**！按照超级电容阿伦尼乌斯电压寿命加速定律（**工作电压每超出或升高 $100\text{ mV}$，电解液分解产气速率翻倍、寿命减半** [1][2]），$+300\text{ mV}$ 过压会使 $C_1$ 的寿命暴跌 **$8$ 倍**，迅速产气鼓包漏液并进一步增大内阻，形成恶性雪崩。

三种工程均压与替代方案定量权衡：
1. **无源电阻分压均压**：两电容各并联一颗均压电阻 $R_{\text{bal}}$。经验要求均压电流至少为电容漏电流差值 $\Delta I_{\text{leak}}$ 的 $10$ 倍（如 $\Delta I_{\text{leak}} = 2\,\mu\text{A} \implies I_{\text{bal}} = 20\,\mu\text{A}$），但这会持续白白漏掉 $20\,\mu\text{A}$ 宝贵电量，**微瓦级能量收集节点严禁使用电阻均压**；
2. **零功耗有源 MOSFET 均压阵列**（如 Advanced Linear Devices `ALD810025` [5]）：由精密匹配开启阈值的超低阈值 MOSFET 对构成，当某节单体电压低于 $2.45\text{ V}$ 时均压管漏电 **$< 10\text{ nA}$**，一旦逼近 $2.50\text{--}2.60\text{ V}$ 指数导通泄放多余电荷，兼顾零静态损耗与绝对过压钳位；
3. **单节 $3.8\text{ V}$ 锂离子超级电容（Lithium-Ion Capacitor, LIC）**：正极采用活性炭、负极采用预嵌锂碳材料，**单节原生工作电压窗口即为 $2.2\text{--}3.8\text{ V}$**，无需串联与均压电路即可直接匹配 $3.6\text{ V}$ $\text{Li-SOCl}_2$ 锂亚电池，且自放电电流低至 $< 1\,\mu\text{A}$！

---

## 3. 最小可跟手算算例：低温 $-20^\circ\text{C}$ NB-IoT 节点寿命末期（EOL）缓冲选型

### 3.1 真实工况参数与寿命末期（EOL）退化指标

某北方室外智能水表采用单节 ER14505 $\text{Li-SOCl}_2$ 锂亚电池（开路电压 $3.60\text{ V}$）供电，每天通过 NB-IoT 模组上报一次读数。最坏严寒通信工况（$-20^\circ\text{C}$ 地下表井弱覆盖重传）如下：
- **锂亚电池限流保护**：为防止 $-20^\circ\text{C}$ 高内阻锂亚电池电压塌陷并消除上电浪涌，电池通过限流电阻/恒流源向超级电容限流涓流充电，最大补电电流锁定为 **$I_{\text{lim}} = 5.0\text{ mA}$**，发包前超级电容已静置充满至 $V_{\text{init}} = 3.55\text{ V}$；
- **NB-IoT 最坏突发事务剖面**：先经历 $T_1 = 2.0\text{ s}$ 的网络搜网与 RRC 建链（平均电流 $I_1 = 65\text{ mA}$），紧接着发起 $T_2 = 0.40\text{ s}$ 的 $+23\text{ dBm}$ 满功率上行重传突发（峰值电流 **$I_{\text{peak}} = 260\text{ mA}$**）；模组允许的最低工作电压红线为 **$V_{\text{UVLO}} = 2.75\text{ V}$**（可用总压降预算 $\Delta V_{\text{budget}} = 3.55 - 2.75 = \mathbf{0.80\text{ V}}$）；
- **10 年寿命末期（End-of-Life, EOL）与 $-20^\circ\text{C}$ 低温联合降额标准** [2]：按超级电容行业寿命终点判据，10 年老化后电容量衰减至初始值的 **$70\%$**（$C_{\text{EOL}} = 0.70 C_{\text{BOL}}$），且老化叠加 $-20^\circ\text{C}$ 低温电解液黏度上升使等效串联内阻增大至初始室温值的 **$2.5$ 倍**（$R_{\text{ESR,EOL}} = 2.5 R_{\text{ESR,BOL}}$）。

### 3.2 不跳步定容与内阻校核

1. **核算两段连续过程中超级电容需要净垫付的总电荷 $\Delta Q_{\text{net}}$**：
    在总共 $2.40\text{ s}$ 事务期内，前级锂亚电池持续以 $I_{\text{lim}} = 5.0\text{ mA}$ 补血，其余缺口全部由超级电容放出来：

    $$\Delta Q_{\text{net}} = (I_1 - I_{\text{lim}}) T_1 + (I_{\text{peak}} - I_{\text{lim}}) T_2 = (65 - 5)\text{ mA} \times 2.0\text{ s} + (260 - 5)\text{ mA} \times 0.40\text{ s}$$

    $$\Delta Q_{\text{net}} = 120.0\text{ mC} + 102.0\text{ mC} = \mathbf{222.0\text{ mC}} = \mathbf{0.222\text{ C}}$$

2. **分配欧姆压降与电容泄放压降预算，反推初始室温规格（BOL）**：
    在事务最末尾（第 $2.40\text{ s}$ 仍处于 $I_{\text{cap,end}} = 260 - 5 = 255\text{ mA}$ 满功率发射的瞬间），欧姆压降与总积分电荷泄放压降同时达到极大值！
    我们将 $0.80\text{ V}$ 总压降预算分配为：允许 EOL 最大欧姆压降 $\Delta V_{\text{ESR,max}} = 0.20\text{ V}$，留给电荷泄放斜坡 $\Delta V_{C,\text{max}} = 0.60\text{ V}$：
    - **内阻上限约束**：

        $$R_{\text{ESR,EOL}} \le \frac{0.20\text{ V}}{0.255\text{ A}} = \mathbf{0.784\,\Omega} \implies R_{\text{ESR,BOL}(25^\circ\text{C})} \le \frac{0.784\,\Omega}{2.5} = \mathbf{313\text{ m}\Omega}$$

    - **电容量下限约束**：

        $$C_{\text{EOL}} \ge \frac{\Delta Q_{\text{net}}}{\Delta V_{C,\text{max}}} = \frac{0.222\text{ C}}{0.60\text{ V}} = \mathbf{0.370\text{ F}}\; (370\text{ mF}) \implies C_{\text{BOL}} \ge \frac{370\text{ mF}}{0.70} = \mathbf{529\text{ mF}}$$

3. **锁定真实商用器件核验**：
    选用一颗 **$3.8\text{ V} / 1.0\text{ F}$ 径向锂离子混合超级电容（如 Eaton `PHVL` / Taiyo Yuden `LIC` 系列，或 Abracon `SCMR` 双串低阻模组，室温 $R_{\text{ESR,BOL}} = 150\text{ m}\Omega < 313\text{ m}\Omega$，$C_{\text{BOL}} = 1.0\text{ F} > 0.529\text{ F}$，室温平衡漏电流 $< 1.5\,\mu\text{A}$）**：
    - 10 年末 $-20^\circ\text{C}$ 实算最低瞬时端电压：

        $$V_{\text{min,10yr}} = 3.55\text{ V} - 0.255\text{ A} \times (2.5 \times 0.15\,\Omega) - \frac{0.222\text{ C}}{0.70 \times 1.0\text{ F}} = 3.55 - 0.096 - 0.317 = \mathbf{3.137\text{ V}} > 2.75\text{ V}$$

    全生命周期留有 **$387\text{ mV}$** 硬安全裕度！而从空电预充至 $3.55\text{ V}$ 所需的冷启动等待时间为 $T_{\text{charge}} = \frac{1.0\text{ F} \times 3.55\text{ V}}{5.0\text{ mA}} = \mathbf{710\text{ s}}\; (11.8\text{ min})$，完美适配每日上报一次的水表节拍。

### 3.3 能量门控（Energy-Gated）原子事务固件状态机

在能量收集或限流缓冲系统中，固件**严禁盲目定时启动射频发射或 Flash 擦写**，必须先通过高阻分压/内部 `VDDA` 通道测量超级电容当前电压 $V_{\text{cap}}$，确认储存的可用能量足以原子跑完整个事务（含异常重传）后才准许点火：

```c
#include <stdint.h>
#include <stdbool.h>

/* 阈值定义 (单位: mV), 留出滞回区间防止临界抖动 */
#define V_CAP_TX_COMMIT_MV     3450U  /* 攒够单次完整 NB-IoT 建链+发射能量的准入门槛 */
#define V_CAP_FLASH_COMMIT_MV  3050U  /* 仅够完成本地非易失日志写入的保底门槛 */
#define V_CAP_ABORT_UVLO_MV    2800U  /* 发射途中紧急安全中止软阈值 (高于硬件复位线 2.75V) */

typedef enum {
    ACTION_DEFER_HARVEST = 0,  /* 能量不足, 继续休眠蓄能 */
    ACTION_LOCAL_LOG_ONLY,     /* 能量仅够本地采样存 FRAM/Flash, 推迟无线上报 */
    ACTION_FULL_RADIO_TX       /* 能量充沛, 允许发起原子无线事务 */
} energy_gate_action_t;

energy_gate_action_t supercap_check_atomic_budget(uint16_t v_cap_mv, bool urgent_alarm) {
    if (v_cap_mv >= V_CAP_TX_COMMIT_MV) {
        return ACTION_FULL_RADIO_TX;
    }
    /* 若遇紧急漏水/破拆告警且电压高于软底线 + 350 mV 单包发射裕量, 允许降功率强发一帧 */
    if (urgent_alarm && v_cap_mv >= (V_CAP_ABORT_UVLO_MV + 350U)) {
        return ACTION_FULL_RADIO_TX;
    }
    if (v_cap_mv >= V_CAP_FLASH_COMMIT_MV) {
        return ACTION_LOCAL_LOG_ONLY;
    }
    return ACTION_DEFER_HARVEST;
}
```

---

## 4. 真实失效边界与工程代价

1. **新上电头 72 小时的介质吸收（Dielectric Absorption）表观高漏电陷阱**：
    测试员将一颗崭新的 $1.0\text{ F}$ 超级电容充到 $3.3\text{ V}$ 后立即用微安表测充电保持电流，往往会惊恐地测出 **$25\text{--}80\,\mu\text{A}$**，误判电容残次或电池撑不过一年！实际上，活性炭微孔深处的离子重排（扩散双电层时间常数长达数小时至数十小时）在上电初期仍在继续“吞入电荷”，并非真正的法拉第自放电损耗。超级电容的真实稳态漏电流（典型 **$1\text{--}3\,\mu\text{A}/\text{F}$** @ $25^\circ\text{C}$）必须按照 IEC 62391-1 规范**恒压保压满 72 小时**后测量才是真实值；但这也意味着**能量收集节点首次冷启动充满电耗时远比按理想 $C V / I$ 算出的时间更长**。
2. **高温贴近功率器件摆放引发电解液干涸寿命崩塌**：
    EDLC 的寿命对温度同样遵循严格的 $10^\circ\text{C}$ 减半律：在 $25^\circ\text{C}$、额定电压降额 $0.2\text{ V}$ 下可工作 $>10\text{ 年}$，但若将其紧挨着户外暴晒黑色塑料外壳或发热的蜂窝 PA（局部长期处于 **$65\text{--}75^\circ\text{C}$**），有机溶剂挥发与官能团分解速率激增 $16\text{--}32$ 倍，不到 **1.5 年**内阻就会翻倍导致脉冲复位。超级电容在 PCB 上必须远离热源并对额定电压留足 $\ge 10\%$ 降额（如 $2.7\text{ V}$ 电容限制充至 $\le 2.45\text{ V}$）。
3. **空电容冷启动短路效应拖死前级电源（Zero-Volt Inrush Deadlock）**：
    彻底放空的 $1.0\text{ F}$ 超级电容在上电瞬间等效为一颗 $0.15\,\Omega$ 的纯短路电阻！若不加主动限流电路而直接挂在 LDO 或升压芯片输出端，前级芯片会瞬间撞入**折返短路保护（Foldback Current Limit）或打嗝死锁态**，永远充不起来。电池或主轨与超级电容之间**必须串联恒流限流开关（如 TI `TPS2553` 精密限流开关）或带预充模式的专用超级电容充电管理 IC（如 ADI `LTC3128` / TI `BQ25570` [4]）**。

---

## 5. 参考文献

1. B. E. Conway, *Electrochemical Supercapacitors: Scientific Fundamentals and Technological Applications*. New York, NY, USA: Springer, 1999.
2. Eaton Electronics Division, *Supercapacitor Application Guidelines: Sizing, Balancing, Lifetime and ESR Derating*, Application Note, 2021.
3. KYOCERA AVX, *SCMR Series Low-ESR Dual-Cell Supercapacitor Modules Datasheet*, 2022.
4. Texas Instruments, *BQ25570 Nano Power Boost Charger and Buck Converter for Energy Harvester Powered Applications Datasheet (SLUSBH2C)*, 2019.
5. Advanced Linear Devices, *ALD8100xx / ALD9100xx Supercapacitor Auto Balancing (SAB) MOSFET Array Datasheet*, Rev. 2.5, 2020.
6. International Electrotechnical Commission (IEC), *IEC 62391-1: Fixed Electric Double-Layer Capacitors for Use in Electric and Electronic Equipment — Part 1: Generic Specification*, Edition 2.0, 2015.
