---
schema_version: '1.0'
id: comparator-circuit-threshold-detection
title: 比较器电路在阈值检测与报警中的应用
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 14
prerequisites: UNKNOWN
tags:
  - 比较器
  - 阈值检测
  - 迟滞
  - 开漏输出
  - 电池监测
  - 中断唤醒
---
# 比较器电路在阈值检测与报警中的应用

## 1. 工程痛点：为什么把运放当比较器去触发电机过流刹车或电池欠压唤醒，输出却疯狂高频抖动甚至把 MCU 拖死在中断风暴里？

在工业电源欠压/过压监控、H 桥微秒级过流硬急停（连至 MCU `TIM1_BKIN`）、以及超低功耗节点睡眠期模拟阈值唤醒（仅耗电 $0.3\ \mu\text{A}$，远低于周期唤醒 ADC 的毫安开销！）中，**模拟电压比较器（Voltage Comparator）** 是连接连续物理世界与数字逻辑门限的哨兵。

硬件初学者搭建阈值报警电路时，最容易踩中三个经典陷阱：
1. **无迟滞（Zero Hysteresis）诱发阈值附近高频抖动（Chattering）**：当缓慢下降的电池电压跨过 $3.00\text{ V}$ 门限时，叠加在信号上的哪怕 $5\text{ mV}$ 开关纹波就会让比较器输出在几毫秒内剧烈翻转数百次，不仅让外部继电器哒哒打火烧毁触点，还会把 MCU `EXTI` 中断队列彻底打爆！
2. **拿普通运算放大器（Op-Amp）硬顶比较器**：运放内部带有米勒频率补偿电容，进入开环饱和态后恢复极慢（过驱恢复时间长达数十微秒，根本来不及保护炸管的 MOSFET！），且许多精密运放内部反相/同相端之间并联着背靠背保护二极管——大差模电压输入时直接产生毫安级倒灌短路电流拉崩前级传感器！
3. **开漏输出比较器（如 `LM393` / `TLV3691`）漏贴外部上拉电阻**：上电后死活测不出高电平，误以为芯片损坏。

---

## 2. 正反馈施密特迟滞拓扑、窗口比较器与专用比较器选型

给比较器引入**正反馈电阻网络（施密特触发器架构）**，将单一跳变门限分裂为**上升触发门限 $V_{\text{TH}}$** 与**下降触发门限 $V_{\text{TL}}$**，中间形成一道宽度为 $V_{\text{HYST}} = V_{\text{TH}} - V_{\text{TL}}$ 的抗噪护城河：

```text
[非反相迟滞比较器 (推挽输出, 如 TLV7011)]              [窗口比较器 (双开漏线与: 检测电压是否在 V_L..V_H 安全窗内!)]
           ┌───────── [R2] ─────────┐                     V_H ─► (+) ╲
           │                        │                                 │ COMP1 (OD) ─┬──[R_pu 10k]──► V_DD
  V_in ──[R1]──► (+) ╲              │                     V_in ─► (-) ╱             ├──► /FAULT (低有效报警!)
                      │ COMP ───────┴──► V_out (0 / V_DD) V_in ─► (+) ╲             │
  V_ref ───────► (-) ╱                                                │ COMP2 (OD) ─┘
                                                          V_L ─► (-) ╱
```

| 器件类型 / 代表型号 | 静态电流 $I_q$ | 传播延迟 $t_{\text{pd}}$ | 输出级结构 | 最佳 IoT 工程应用场景 |
|---------------------|----------------|--------------------------|------------|-----------------------|
| **通用双路工业基准 `LM393B`** | $400\ \mu\text{A}$ | $1.3\ \mu\text{s}$ | **开漏（Open-Drain）**，耐压 $36\text{ V}$ | 工业 $12/24\text{ V}$ 报警、**多路开漏直接线与（Wired-OR）做窗口比较器** |
| **纳安级微功耗 `TI TLV7031 / TLV3691`** | **$0.33\ \mu\text{A}$（$330\text{ nA}$!）** | $3\text{–}15\ \mu\text{s}$ | 推挽（`7031`）/ 开漏（`7041`） | 电池常驻睡眠期阈值唤醒（漏电监测、红外/声音超限唤起 MCU） |
| **纳秒级高速保护 `TI TLV3501 / ADI ADCMP600`** | $3.2\text{ mA}$ | **$4.5\text{ ns}$** | 轨到轨推挽 | 电机 H 桥与开关电源硬件过流逐周期急停保护（`BKIN`） |
| **片内集成比较器（STM32G4/L4 `COMP`）** | $0.4\text{–}30\ \mu\text{A}$ 可调 | $15\text{ ns} \sim 5\ \mu\text{s}$ | 内联 `EXTI` + `TIM_BKIN` | 零外部 BOM！内部直接路由 `DAC/VREFINT` 做可编程门限与内置 $10\text{–}60\text{ mV}$ 迟滞 |

---

## 3. 正反馈迟滞门限精确推导与不跳步设计手算算例

### 3.1 非反相推挽输出迟滞比较器精确设计方程

针对上方左侧非反相迟滞电路（推挽输出高电平 $V_{\text{OH}} = V_{\text{DD}}$，低电平 $V_{\text{OL}} = 0\text{ V}$，反相端接固定基准 $V_{\text{ref}}$），利用叠加定理写出同相端电压 $V_+$：

$$V_+ = V_{\text{in}} \frac{R_2}{R_1 + R_2} + V_{\text{out}} \frac{R_1}{R_1 + R_2}$$

当 $V_+ = V_{\text{ref}}$ 时输出翻转，分别代入 $V_{\text{out}} = 0$（求上升翻转点 $V_{\text{TH}}$）与 $V_{\text{out}} = V_{\text{DD}}$（求下降翻转点 $V_{\text{TL}}$）：

$$V_{\text{TH}} = V_{\text{ref}}\left(1 + \frac{R_1}{R_2}\right), \qquad V_{\text{TL}} = V_{\text{ref}}\left(1 + \frac{R_1}{R_2}\right) - V_{\text{DD}}\frac{R_1}{R_2}$$

两式相减立刻得到简洁的迟滞窗口宽度与电阻比公式：

$$V_{\text{HYST}} = V_{\text{TH}} - V_{\text{TL}} = V_{\text{DD}} \cdot \frac{R_1}{R_2} \implies \frac{R_1}{R_2} = \frac{V_{\text{HYST}}}{V_{\text{DD}}}$$

### 3.2 完整手算算例：单节锂电池低电量滞回告警唤醒电路（防重载跳变反复拉响）

**设计目标**：采用 $V_{\text{DD}} = 3.30\text{ V}$ 推挽超低功耗比较器 `TLV7031` 监测锂电池分压（分压后标称工作范围 $1.50\text{–}2.10\text{ V}$），要求：
- 电池充电恢复上升越过 **$V_{\text{TH}} = 1.75\text{ V}$**（对应真实电池 $3.50\text{ V}$）时输出变高解除欠压；
- 电池放电下降跌穿 **$V_{\text{TL}} = 1.60\text{ V}$**（对应真实电池 $3.20\text{ V}$，避开 $150\text{ mV}$ 无线发射脉冲毛刺！）时输出变低报警；
- 要求迟滞宽度 $V_{\text{HYST}} = 1.75 - 1.60 = \mathbf{0.150\text{ V}}$，且反馈网络静态电流 $< 1\ \mu\text{A}$。

逐步求解精确元件值：
1. 求反馈电阻比：

    $$\frac{R_1}{R_2} = \frac{V_{\text{HYST}}}{V_{\text{DD}}} = \frac{0.150\text{ V}}{3.30\text{ V}} = \mathbf{0.04545}$$

2. 取 $R_2 = 2.20\text{ M}\Omega$（保证反馈支路电流 $\le 3.3\text{ V} / 2.3\text{ M}\Omega \approx 1.4\ \mu\text{A}$），则：

    $$R_1 = 0.04545 \times 2.20\text{ M}\Omega = \mathbf{100.0\text{ k}\Omega}\ (\text{恰好命中标准 E24 阻值!})$$

3. 反推反相端基准电压 $V_{\text{ref}}$：

    $$V_{\text{ref}} = \frac{V_{\text{TH}}}{1 + R_1 / R_2} = \frac{1.75\text{ V}}{1.04545} \approx \mathbf{1.674\text{ V}}$$

4. **回代复核**：
    - 上升门限 $V_{\text{TH}} = 1.674 \times (1 + 100/2200) = \mathbf{1.750\text{ V}}$；
    - 下降门限 $V_{\text{TL}} = 1.750 - 3.30 \times (100/2200) = 1.750 - 0.150 = \mathbf{1.600\text{ V}}$；
    - 迟滞带宽精准锁定 $150\text{ mV}$，彻底消灭无线突发电流脉冲引发的假报警！

---

## 4. 生产级 C 实现：利用 STM32 片内比较器 + 内部 `VREFINT` 实现 $0.8\ \mu\text{A}$ 零外设睡眠唤醒

```c
#include "stm32l4xx.h"

/* 利用 STM32L4 片内超低功耗比较器 COMP1 (仅耗电 ~0.4 μA) + 内部 1.21V VREFINT 基准：
 * 在 MCU 深度睡眠 (Stop2) 期间，CPU 与 ADC 完全断电，一旦外部模拟传感器越过门限，
 * COMP1 经 EXTI Line 21 在微秒内硬件拉醒内核！(内置 30 mV 硬件迟滞防抖动!) */
void comp1_sleep_wakeup_init(void) {
    /* 1. 开启 SYSCFG 时钟，将 PA1 配置为纯模拟输入 (MODER=0b11, PUPDR=0b00) */
    RCC->APB2ENR |= RCC_APB2ENR_SYSCFGEN;
    GPIOA->MODER |= (3UL << (1U * 2U));

    /* 2. 配置 COMP1:
     * PWRMODE = 0b11 (Ultra-low-power mode, ~400 nA)
     * INMSEL  = 0b011 (反相端接片内 1.21V VREFINT) | INPSEL = PA1
     * HYST    = 0b10 (Medium 硬件迟滞 ~20-30 mV，防噪声抖动!) */
    COMP1->CSR = (3UL << COMP_CSR_PWRMODE_Pos) |
                 (3UL << COMP_CSR_INMSEL_Pos)  |
                 (2UL << COMP_CSR_HYST_Pos)    |
                 COMP_CSR_EN;

    /* 3. 使能 EXTI21 上升沿触发并挂入 NVIC 唤醒 Stop2 睡眠 */
    EXTI->RTSR1 |= EXTI_RTSR1_RT21;
    EXTI->IMR1  |= EXTI_IMR1_IM21;
    NVIC_EnableIRQ(COMP_IRQn);
}
```

---

## 5. 真实失效边界与硬件防坑准则

1. **共模输入电压范围与相位反转（Phase Reversal）陷阱**：
    经典廉价 `LM393` 并非轨到轨输入——其合法共模输入上限仅为 **$V_{\text{CC}} - 1.5\text{ V}$（高温下为 $V_{\text{CC}} - 2.0\text{ V}$）**！在 $3.3\text{ V}$ 单电源下，如果把输入信号拉到 $2.5\text{ V}$，已经越出合法共模区！更危险的是部分老款比较器输入超轨时会发生输出逻辑**瞬间反相（把正常判成故障或把过流判成正常！）**。低压 $3.3\text{ V}$ 系统务必选型标明 **Rail-to-Rail Input & No Phase Reversal** 的现代 CMOS 比较器。
2. **开漏比较器迟滞公式必须计入外部上拉电阻 $R_{\text{pu}}$**：
    如果使用开漏输出比较器（如 `LM393`）做正反馈迟滞，输出高电平时反馈电阻 $R_2$ 实际是与外部上拉电阻 $R_{\text{pu}}$ 串联到 $V_{\text{DD}}$ 的！设计时必须满足 **$R_2 \ge 10 \, R_{\text{pu}}$**，否则上拉电阻分压会让实际 $V_{\text{TH}}$ 严重偏离理想公式。

---

## 参考文献

[1] Texas Instruments, *Amplifying With a Comparator or Comparing With an Op Amp (SBOA204A & SBOA219B: Non-Inverting Comparator With Hysteresis)*, Application Briefs, 2018.  
[2] Texas Instruments, *TLV7031 / TLV7041 Small-Size, Nanopower, Low-Voltage Comparators Datasheet*, Document SLVSE13G, 2021.  
[3] Analog Devices, *MT-083: Comparators & MT-084: Using Op Amps as Comparators (Why Not To)*, Tutorial Notes, 2009.  
[4] STMicroelectronics, *AN4621: STM32L4/G4 Ultra-Low-Power Comparator (COMP) Wakeup & Blanked Protection*, Rev. 3, 2020.
