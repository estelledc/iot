---
schema_version: '1.0'
id: battery-management-bms
title: IoT 设备电池管理系统 BMS
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - battery-life-estimation-model
tags:
  - BMS
  - SoC
  - SoH
  - 锂离子
  - 库仑计数
  - 电池保护
  - 电量计
---
# IoT 设备电池管理系统 BMS

## 1. 工程痛点：为什么 4 串锂电池组用半年容量就缩水一半、甚至低温充电直接析锂起火？

在太阳能野外监测站、无人配送车、工业手持终端与储能网关中，锂离子/磷酸铁锂电池组不仅要解决“供电”，更承担着极高的热失控安全红线。省掉或简配 **电池管理系统（Battery Management System, BMS）** 会立刻引发三重灾难：
1. **“木桶短板效应”引发过充与过放连锁报废**：多节串联电池组（如 4S1P $14.8\text{ V}$）出厂内阻和自放电率存在 $1\%\text{–}3\%$ 离散性。经过几十次充放电循环后，最弱的那一节电芯已经冲到了 $4.35\text{ V}$ 过充产气红线，而整组总压才 $16.4\text{ V}$；放电时它又最先跌穿 $2.4\text{ V}$ 铜箔溶解区，若无单体级电压监测与均衡，整组电池不到半年就会报废甚至鼓包起火。
2. **零下低温强行充电诱发锂枝晶内短路**：常规石墨负极锂电池在 **$T < 0\,^\circ\text{C}$** 时，锂离子嵌入石墨层速度骤降，继续按常温恒流充电会导致金属锂直接在负极表面析出针状锂枝晶（Lithium Plating），刺穿微米级隔膜引发不可逆内部短路热失控！
3. **充电电源路径冲突（Power-Path 缺失）**：把大负载无线模块直接并接在电池两端而未经过充电 IC 的动态电源路径管理（DPPM），充电器永远判断不出“何时充满截止电流”，持续对满电电芯浮充数天将其充坏！

---

## 2. 工业级多串 BMS 硬件分层架构（AFE + 背靠背保护管 + 均衡 + MCU）

```text
  Pack+ ──┬──────────────────────────┬─────────────────────────────┬──► System Load / Charger
          │                          │                             │
     [Cell 4] ◄──[R_bal 33Ω + FET]   │                             │
          ├─── VC3                   │                             │
     [Cell 3] ◄──[R_bal 33Ω + FET]   │  [电池前端 AFE: TI BQ76920] │  [主机 MCU: SoC/SoH/JEITA]
          ├─── VC2                   ├──► 14-bit 单体电压 & 16-bit ├──(I2C + ALERT#)──► 决策与云上报
     [Cell 2] ◄──[R_bal 33Ω + FET]   │    库仑计 + 硬件短路保护    │
          ├─── VC1                   │                             │
     [Cell 1] ◄──[R_bal 33Ω + FET]   │                             │
          │                          ▼                             ▼
  Pack- ──┴───[R_shunt 5mΩ]───► [CHG FET]◄──►[DSG FET] (背靠背双 NMOS，双向独立阻断体二极管!) ──► GND_SYS
```

### 2.1 三级安全保护防线与被动/主动均衡机制

| 保护与管理模块 | 硬件实现方式与响应速度 | 核心触发阈值（以常规 NMC 锂离子为例） |
|----------------|------------------------|---------------------------------------|
| **一级硬件保护（AFE 自主硬件比较器）** | 脱离 MCU 独立运行，**短路保护（SCD）$< 70\ \mu\text{s}$** 关断背靠背 `CHG/DSG` MOSFET | 过压 $\text{OVP} = 4.25\text{ V}$；欠压 $\text{UVP} = 2.80\text{ V}$；放电过流 $\text{OCD} = 3\text{ C}$；短路 $\text{SCD} = 6\text{ C}$ |
| **JEITA 宽温区充放电策略** | 外贴 $10\text{ k}\Omega$ NTC 紧贴电芯中部（每串至少 1 颗） | **$< 0\,^\circ\text{C}$ 严禁充电**；$0\text{–}10\,^\circ\text{C}$ 降流至 $0.2\text{ C}$；$10\text{–}45\,^\circ\text{C}$ 满速 $0.5\text{–}1\text{ C}$；$45\text{–}60\,^\circ\text{C}$ 降压至 $4.10\text{ V}$；**$> 60\,^\circ\text{C}$ 全面切断** |
| **被动电阻耗散均衡（Passive Balancing）** | 高压电芯并联 $33\text{–}100\ \Omega$ 功率电阻泄放多余电量（$30\text{–}120\text{ mA}$），成本低 | 适合 $\le 5\text{ Ah}$ 中小容量 IoT 电池组（$95\%$ 消费/工业手持与传感包首选） |
| **主动能量转移均衡（Active Balancing）** | 利用飞跨电容/反激电感将高电芯能量搬移至低电芯（效率 $80\%\text{–}90\%$，电流 $1\text{–}5\text{ A}$） | 仅在大容量（$>20\text{ Ah}$）多串储能站、电动车电池包中具备 BOM 性价比 |

---

## 3. 核心工程参数不跳步手算算例（被动均衡耗时、电阻功率与 $\text{SoH}$ 健康度）

### 3.1 算例一：4S1P $3{,}000\text{ mAh}$ 电池组被动均衡时间与电阻热耗核算

**工况**：4 串 $3{,}000\text{ mAh}$ 锂电包经过 80 次循环后，Cell 1 容量略偏小且初始不平衡，充电末期 Cell 1 达到 $4.18\text{ V}$（$\text{SoC} = 96\%$），其余三节为 $4.05\text{ V}$（$\text{SoC} = 88\%$），需要泄放的荷电差值 $\Delta Q = (96\% - 88\%) \times 3{,}000\text{ mAh} = \mathbf{240\text{ mAh}}$。选用片外均衡电阻 $R_{\text{bal}} = 33\ \Omega$（AFE 内置均衡管导通内阻 $R_{\text{on}} = 7\ \Omega$，总回路阻值 $R_{\text{tot}} = 40\ \Omega$）：

1. **瞬时均衡电流与最大单电阻耗散功率**：

    $$I_{\text{bal}} = \frac{V_{\text{cell}}}{R_{\text{tot}}} = \frac{4.18\text{ V}}{40\ \Omega} = \mathbf{104.5\text{ mA}}$$

    $$P_{R_{\text{bal}}} = I_{\text{bal}}^2 \cdot R_{\text{bal}} = (0.1045\text{ A})^2 \times 33\ \Omega = \mathbf{0.360\text{ W}}$$

    **封装选型红线**：绝不能用普通 `0603`（仅 $0.1\text{ W}$）电阻！必须按 $2\times$ 功率降额选用 **`1206` ($0.5\text{ W}$) 或两颗 `1206` 并联**，且 PCB 严禁把均衡电阻紧贴 NTC 测温探头放置（否则均衡发热误触发高温断充！）。
2. **抹平 $240\text{ mAh}$ 压差所需均衡总时间**（考虑均衡开启占空比 $D_{\text{bal}} = 75\%$，留 $25\%$ 静默窗口给 AFE 精确采样真实开路电压防 IR 干扰）：

    $$t_{\text{bal}} = \frac{\Delta Q}{I_{\text{bal}} \cdot D_{\text{bal}}} = \frac{240\text{ mAh}}{104.5\text{ mA} \times 0.75} = \frac{240}{78.38} \approx \mathbf{3.06\text{ 小时}}$$

    由此可见：**被动均衡必须从充电中后期（如单体 $> 3.90\text{ V}$ 且最大最小压差 $\Delta V > 20\text{ mV}$）即提前介入**，不能等到充满停机前最后 10 分钟才开启！

### 3.2 算例二：基于容量衰减与内阻增长的双指标健康度（$\text{SoH}$）判定

电池老化体现在**可用容量缩水**与**欧姆内阻飙升**两个维度：

$$\text{SoH}_Q = \frac{Q_{\text{aged}}}{Q_{\text{rated}}} \times 100\%, \qquad \text{SoH}_R = \frac{R_{\text{EOL}} - R_{\text{aged}}}{R_{\text{EOL}} - R_{\text{BOL}}} \times 100\%$$

例如某电芯出厂额定 $Q_{\text{rated}} = 3000\text{ mAh}$、初始内阻 $R_{\text{BOL}} = 45\text{ m}\Omega$，工业寿终判据为 $R_{\text{EOL}} = 90\text{ m}\Omega$（内阻翻倍）或容量跌至 $80\%$。现场测得满放容量 $Q_{\text{aged}} = 2520\text{ mAh}$（$\text{SoH}_Q = 84\%$），脉冲内阻已升至 $R_{\text{aged}} = 81\text{ m}\Omega$（$\text{SoH}_R = \frac{90 - 81}{90 - 45} = 20\%$）——取两者最小值预警更换，防止高倍率负载突然拉塌关机。

---

## 4. 生产级 C 实现：JEITA 五温区安全充电状态机与迟滞均衡控制器

```c
#include <stdint.h>
#include <stdbool.h>

typedef struct {
    uint16_t max_charge_mv; /* 允许充电截止电压 (mV) */
    uint16_t max_charge_ma; /* 允许最大恒流充电电流 (mA) */
    bool     charge_enable;
} jeita_policy_t;

/* JEITA 锂电池五温区安全充电限流查表（输入电芯温度，单位 0.1 degC） */
jeita_policy_t bms_eval_jeita_policy(int16_t temp_deci_c, uint16_t c_rate_ma) {
    if (temp_deci_c < 0 || temp_deci_c >= 600) {
        /* 低温 < 0C (严防析锂短路!) 或高温 >= 60C (防热失控): 强制硬件关断充电管! */
        return (jeita_policy_t){ .max_charge_mv = 0U, .max_charge_ma = 0U, .charge_enable = false };
    } else if (temp_deci_c < 100) {
        /* 0..10 degC 冷区: 限流 0.2C 温和充电 */
        return (jeita_policy_t){ .max_charge_mv = 4150U, .max_charge_ma = (uint16_t)(c_rate_ma / 5U), .charge_enable = true };
    } else if (temp_deci_c <= 450) {
        /* 10..45 degC 标准舒适区: 允许满额 0.5C..1C 充电 */
        return (jeita_policy_t){ .max_charge_mv = 4200U, .max_charge_ma = c_rate_ma, .charge_enable = true };
    } else {
        /* 45..60 degC 温热区: 降压至 4.10V 且限流 0.5C，延缓电解液高温氧化产气 */
        return (jeita_policy_t){ .max_charge_mv = 4100U, .max_charge_ma = (uint16_t)(c_rate_ma / 2U), .charge_enable = true };
    }
}

/* 多串被动均衡掩码计算（带防相邻同时导通热耦合保护：如 BQ76920 严禁同时开启相邻两节内部均衡管！） */
uint8_t bms_compute_balance_mask(const uint16_t cell_mv[4], bool is_charging) {
    if (!is_charging) { return 0U; }
    uint16_t v_min = cell_mv[0];
    for (int i = 1; i < 4; i++) {
        if (cell_mv[i] < v_min) v_min = cell_mv[i];
    }
    uint8_t mask = 0U;
    for (int i = 0; i < 4; i++) {
        if (cell_mv[i] >= 3900U && (cell_mv[i] - v_min) >= 25U) {
            /* 防止相邻通道同时导通导致 AFE 芯片过热：若前一位已置位则跳过本轮，下周期交替开启 */
            if (i == 0 || ((mask & (1U << (i - 1))) == 0U)) {
                mask |= (uint8_t)(1U << i);
            }
        }
    }
    return mask;
}
```

---

## 5. 真实失效边界与硬件安全红线

1. **AFE 采样线断线与上电接线顺序烧毁芯片**：
    在多串电池包插接均衡排线时，如果排线插头斜插导致 `VC4`（$16.8\text{ V}$）先接通而 `VSS/GND` 尚未接通，大电流会经内部钳位二极管倒灌烧穿 AFE 采样口！硬件上必须在每根 `VCx` 采样线串联 $100\ \Omega\text{–}1\text{ k}\Omega$ 限流滤波电阻并在连接器采用防呆直插锁扣；固件必须周期执行 **Open-Wire 断线检测**（轮流开启微小下拉电流源看采样电压是否骤降）。
2. **二级不可恢复化学保险丝（Secondary Protector + Three-Terminal Fuse）**：
    对于能量 $>20\text{ Wh}$ 的锂电池包，哪怕主保护 MOSFET 因雷击或制造缺陷发生漏源极击穿短路，系统也必须具备独立于主 MCU 与主 AFE 的**二级硬保护芯片（如 TI `BQ2947`）**——一旦单体电压冲破 $4.35\text{ V}$，直接触发三端加热熔断保险丝永久物理断电，守住不起火的最后底线。

---

## 参考文献

[1] Texas Instruments, *BQ76920 / BQ76930 / BQ76940 3- to 15-Series Cell Battery Monitor Family Datasheet & Cell Balancing Guide (SLUA749)*, 2020.  
[2] JEITA & Battery Association of Japan (BAJ), *A Guide to the Safe Use of Secondary Lithium Ion Batteries in Notebook-Type Personal Computers (JEITA Charging Temperature Guidelines)*, 2007.  
[3] IEC (International Electrotechnical Commission), *IEC 62133-2:2017 — Secondary Cells and Batteries Containing Alkaline or Other Non-Acid Electrolytes — Safety Requirements for Portable Sealed Secondary Lithium Cells*, 2017.  
[4] G. L. Plett, *Battery Management Systems, Volume I: Battery Modeling*, Artech House, 2015.
