---
schema_version: '1.0'
id: adc-reference-voltage-design
title: ADC基准电压源设计与温漂控制
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - voltage-reference-precision-design
  - adc-resolution-snr-enob
tags:
  - 基准电压
  - 带隙基准
  - 温漂
  - 串联基准
  - 并联基准
  - ADC精度
  - PSRR
---

# ADC基准电压源设计与温漂控制

任何模数转换器（ADC）本质上都是一个**无量纲的比值除法器**：它测量的从来不是输入电压 $V_{\text{IN}}$ 的绝对伏特数，而是 $V_{\text{IN}}$ 占基准电压 $V_{\text{REF}}$ 的比例：

$$
D_{\text{out}} = \left\lfloor \frac{V_{\text{IN}}}{V_{\text{REF}}} \cdot 2^N \right\rceil
$$

如果硬件工程师把一颗高价采购的 16 位精密 ADC（$1\text{ LSB} = 38.1\text{ }\mu\text{V}$ @ $2.5\text{ V}$）的 `VREF` 引脚直接连在板载 $3.3\text{ V}$ 供电 LDO（典型初始容差 $\pm 1.5\%$，温漂 $100\text{ ppm}/^\circ\text{C}$，低频噪声 $40\text{ }\mu\text{V}_{\text{rms}}$）上：仅电源初始偏差就吃掉 $983\text{ LSB}$，机柜温度升高 $50^\circ\text{C}$ 又漂移 $328\text{ LSB}$（$0.5\%$），整套系统的绝对直流精度直接退化到不足 **8 位**。在非比例式绝对测量中，**基准源的温漂、$0.1\text{–}10\text{ Hz}$ 闪烁噪声与瞬态抽流恢复能力直接决定了整个数据采集链的精度天花板**。

---

## 1. 精密基准的物理产生机制：带隙、XFET 与掩埋齐纳

自然界不存在天然零温度系数的半导体结，工程上的精密电压基准全部依靠**将正温度系数（PTAT）与负温度系数（CTAT）物理量按精确权重对消**来合成：

| 基准内核物理架构 | 典型基准电压 | 温度系数 ($\mathrm{TC}$, max) | $0.1\text{–}10\text{ Hz}$ 峰峰值噪声 | 静态电流 $I_Q$ | 长期漂移 ($\text{ppm}/\sqrt{\text{kHr}}$) | 代表芯片与适用层级 |
|------------------|--------------|-------------------------------|--------------------------------------|----------------|-------------------------------------------|--------------------|
| **CMOS / Brokaw 带隙 (Bandgap)** | $1.20\text{–}5.0\text{ V}$ | $3\text{–}50\text{ ppm}/^\circ\text{C}$ | $3\text{–}30\text{ }\mu\text{V}_{\text{pp}}$ | $0.5\text{ }\mu\text{A–}1\text{ mA}$ | $20\text{–}80$ | TI REF30xx / REF5025, Microchip MCP1501（12–18 位通用与低功耗 IoT） |
| **XFET（结型场效应管夹断差）** | $2.048\text{–}5.0\text{ V}$ | **$1.5\text{–}3\text{ ppm}/^\circ\text{C}$** | **$1.0\text{–}2.5\text{ }\mu\text{V}_{\text{pp}}$** | $0.7\text{–}1\text{ mA}$ | **$6\text{–}15$** | ADI ADR4525 / ADR4550（高阶二阶曲率平坦，20–24 位工业计量主力） |
| **掩埋齐纳 (Buried Zener)** | $5.0\text{–}10.0\text{ V}$ | **$0.05\text{–}1\text{ ppm}/^\circ\text{C}$** | **$0.6\text{–}1.5\text{ }\mu\text{V}_{\text{pp}}$** | $5\text{–}15\text{ mA}$（需 $\ge 9\text{ V}$ 高压供电） | **$< 2$** | ADI LTZ1000 / ADR1000 / LT6657（6.5–8.5 位万用表校准源，不适合低压电池节点） |

### Brokaw 带隙基准的一阶抵消与“弓形曲率（Curvature）”极限

在经典 Brokaw 双极型带隙单元中，单颗硅晶体管的基极-发射极电压 $V_{\text{BE}}(T)$ 具有约 $-2.0\text{ mV}/^\circ\text{C}$ 的**负温度系数（CTAT）**；而让两颗发射极面积之比为 $M$（如 $M = 8$）的匹配晶体管流过相同集电极电流时，两者的结压差 $\Delta V_{\text{BE}} = \frac{kT}{q}\ln(M)$ 严格与绝对温度 $T$ 成正比（**PTAT**，玻尔兹曼热电压斜率 $\frac{k}{q} \approx +86.17\text{ }\mu\text{V}/\text{K}$）。通过片上激光修调电阻比系数 $K_r$ 将两者线性叠加：

$$
V_{\text{BG}}(T) = V_{\text{BE}}(T) + K_r \cdot \frac{kT}{q}\ln(M)
$$

令 $\left.\frac{\partial V_{\text{BG}}}{\partial T}\right|_{T=T_0} = 0$（需取 $K_r \ln M \approx \frac{2.0\text{ mV/K}}{0.08617\text{ mV/K}} \approx 23.2$），在室温 $T_0 = 300\text{ K}$ 处恰好合成约 **$1.205\text{ V}$**（接近硅外推 $0\text{ K}$ 带隙能量）的一阶零温漂基准。
**物理瓶颈**：硅的 $V_{\text{BE}}(T)$ 并非完美直线，还含有一项非线性的 $-\eta \frac{kT}{q} \ln(T/T_0)$ 二阶对数弯曲项！只做线性 PTAT 补偿的普通带隙基准在 $-40^\circ\text{C}\text{ 至 }+125^\circ\text{C}$ 上会呈现倒抛物线状波动（残余 $15\text{–}30\text{ ppm}/^\circ\text{C}$）；只有带非线性二阶曲率校正的精密带隙（如 TI REF5025 / REF70）或天然二阶项更小的 ADI XFET（ADR4525），才能把全温区方框法（Box Method）温漂压进 **$2\text{–}3\text{ ppm}/^\circ\text{C}$**。

---

## 2. 串联基准（Series）vs 并联基准（Shunt）选型准则

- **串联型三端基准（主流首选，如 REF5025 / ADR4525 / REF35）**：拓扑与低压差稳压器（LDO）类似，拥有独立的 `VIN`、`VOUT` 与 `GND`。静态电流 $I_Q$ 与负载抽流解耦（超低功耗 CMOS 基准如 TI REF35 静态电流仅 **$650\text{ nA}$**！），电源抑制比（PSRR）高达 $75\text{–}100\text{ dB}$，低压差（Dropout 低至 $50\text{–}200\text{ mV}$，允许从 $3.3\text{ V}$ 供电轨直接稳出 $3.0\text{ V}$ 或 $2.5\text{ V}$ 基准）。
- **并联型二端基准（如 LM4040 / TL431）**：工作原理等同于精密齐纳稳压管，必须通过一颗外部限流电阻 $R_S$ 接至电源：$R_S \le \frac{V_{\text{supply,min}} - V_{\text{REF}}}{I_{\text{load,max}} + I_{\text{shunt,min}}}$。这导致在最高电源电压且负载空载时，全部多余电流都必须由并联基准硬吞掉，白白浪费毫安级静态功耗。并联基准仅在**高压跨压供电（如 $24\text{ V}$ 4–20mA 变送器无高压 LDO 时）**、**构建负基准电压**或**极低成本 10–12 位粗略监测**时使用。

---

## 3. SAR ADC `VREF` 引脚动态抽流陷阱与驱动缓冲器设计

这是精密 ADC 硬件设计中翻车率最高的一环：**把 `VREF` 当成纯静态直流节点，在基准芯片和 SAR ADC `VREF` 引脚之间直接串一颗 $22\text{–}100\text{ }\Omega$ 滤波电阻，且不加缓冲运放！**

### 3.1 SAR 转换期间的瞬态电荷吞吐与串联电阻增益误差核算

在 $N$ 位电荷重分配 SAR ADC（如 16 位 $1\text{ MSPS}$ 的 ADS8860 或 AD7686）内部，`VREF` 引脚直接连着开关电容阵列（CDAC，总等效电容典型 $C_{\text{CDAC}} \approx 30\text{–}60\text{ pF}$）。在单次转换的 $N = 16$ 个逐次逼近时钟节拍（间隔仅 $30\text{–}50\text{ ns}$）内，每位权重电容被高速切向 `VREF` 抽取尖峰电流脉冲：
- 如果基准电压在相邻两次位判决之间哪怕跌落超过 $\frac{1}{2}\text{ LSB}$（在 $V_{\text{REF}} = 2.5\text{ V}$、16 位下仅 **$19.1\text{ }\mu\text{V}$**！），且未能赶在当前比较器锁存前（$< 40\text{ ns}$）恢复，就会直接造成特定码字处的**微分非线性（DNL）恶化与丢码（Missing Codes）**！
- **禁止无缓冲串电阻的定量证明**：16 位 SAR ADC 在 $1\text{ MSPS}$ 满速转换时，从 `VREF` 汲取的平均动态电流与信号码值相关，典型达 $I_{\text{ref,avg}} \approx 300\text{ }\mu\text{A}$。若按某些错误教程在基准源与 `VREF` 引脚间直接串了一颗 $R_s = 22\text{ }\Omega$ 的 RC 滤波电阻，产生的直流与码值相关压降为：

    $$
    \Delta V_{\text{drop}} = I_{\text{ref,avg}} \cdot R_s = 300\text{ }\mu\text{A} \times 22\text{ }\Omega = 6.60\text{ mV} = \frac{6600\text{ }\mu\text{V}}{38.15\text{ }\mu\text{V/LSB}} \approx \mathbf{173\text{ LSB}}!
    $$

    这不仅毁掉了 $0.26\%$ 的满量程增益，更因为 $I_{\text{ref}}$ 随输入电压呈非线性驼峰分布，直接把 ADC 的积分非线性（INL）从 $\pm 1\text{ LSB}$ 劣化到几十个 LSB！

### 3.2 正确的高速储能电容 + 宽带基准缓冲器（Reference Buffer）拓扑

```
                                                      ┌─── 反馈环在 R_iso 之前或采用双反馈补偿防自激
+------------+    R_lp = 10 kΩ    +---------------+   │    R_iso (0.2~1 Ω 或芯片指定容性稳定网络)
| 精密基准源 |───/\/\/\───┬──────►| (+)  宽带低噪 |───┴───/\/\/\───┬────────────► SAR ADC VREF 引脚
| (ADR4525 / |            │       |      缓冲运放 |                │ (紧贴引脚 <2mm!)
|  REF5025)  |       C_lp = 10uF  | (-)  OPA320 / |          C_reservoir = 10uF ~ 22uF
+------------+       (滤宽带噪声) +──┬── ADA4805  |          (0805 X7R/X5R, 低ESR <10mΩ + 100nF)
                                     │            |                │
                                     └────────────┘               AGND
```

1. **紧贴 `VREF` 焊盘的电荷库电容（Reservoir Capacitor）尺寸公式**：在几十纳秒的单次转换期内，任何运放都来不及响应——必须完全靠紧贴 `VREF` 引脚的储能大电容 $C_{\text{res}}$ 原地提供电荷包 $\Delta Q \approx C_{\text{CDAC}} V_{\text{REF}}$，要求单次转换压降 $\Delta V = \frac{\Delta Q}{C_{\text{res}}} < \frac{1}{4}\text{ LSB} = \frac{V_{\text{REF}}}{2^{N+2}}$：

    $$
    C_{\text{res}} > 2^{N + 2} \cdot C_{\text{CDAC}}
    $$

    对 $N = 16, C_{\text{CDAC}} = 50\text{ pF}$，算得 $C_{\text{res}} > 2^{18} \times 50\text{ pF} \approx 13.1\text{ }\mu\text{F}$！这就是为什么几乎所有 16–18 位 SAR 数据手册都硬性规定在 `VREF` 脚就近放置一颗 **$10\text{–}22\text{ }\mu\text{F}$ 低 ESR 陶瓷电容**（此处允许且必须用大容量 X7R/X5R，因其在恒定直流偏压下仅充当电荷水库，注意考虑直流偏压降容后有效容值仍 $\ge 10\text{ }\mu\text{F}$）。
2. **低噪声宽带缓冲器闭环驱动**：基准源之后先经无电流压降的高阻低通 $R_{\text{lp}} C_{\text{lp}}$（如 $10\text{ k}\Omega + 10\text{ }\mu\text{F}$，$f_c = 1.6\text{ Hz}$，把基准源的宽带白噪声彻底滤净）送入极低偏置电流运放（如 TI **OPA320** 或 ADI **ADA4807**）同相端；由缓冲运放负责在两次采样间隙向 $22\text{ }\mu\text{F}$ 大电容补充电荷（注意普通运放直驱 $22\text{ }\mu\text{F}$ 容性负载会相移振荡，必须采用原生支持大容性负载的基准缓冲架构、或利用电容自身 $10\text{–}50\text{ m}\Omega$ 等效串联电阻 / 双反馈环路稳定相位裕度）。

---

## 4. 全温区基准误差预算不跳步手算算例

**场景验算**：设计一台工作在工业温区 $-20^\circ\text{C}\text{ 至 }+80^\circ\text{C}$（相对于室温 $25^\circ\text{C}$ 最大温跨 $\Delta T_{\text{max}} = 55^\circ\text{C}$，全温跨 $100^\circ\text{C}$）的 **16 位绝对电压采集卡**（满量程 $V_{\text{REF}} = 2.500\text{ V}$，$1\text{ LSB} = \frac{2.5}{65536} = 38.147\text{ }\mu\text{V} = 15.26\text{ ppm}$）。假设出厂在 $25^\circ\text{C}$ 做过一次单点增益校准（消除了初始容差），对比选用廉价并联基准 **LM4040-2.5（B 级，$\mathrm{TC}_{\text{max}} = 100\text{ ppm}/^\circ\text{C}$，$e_{n,\text{pp}} = 35\text{ }\mu\text{V}_{\text{pp}}$）** 与精密串联基准 **ADR4525B（$\mathrm{TC}_{\text{max}} = 2\text{ ppm}/^\circ\text{C}$，$e_{n,\text{pp}} = 1.25\text{ }\mu\text{V}_{\text{pp}}$，热滞回 $H_{\text{therm}} = 50\text{ ppm}$，首年长期漂移 $D_{\text{LT}} = 25\text{ ppm}$）**：

1. **LM4040-2.5 方案误差**：
    - 仅从 $25^\circ\text{C}$ 升至 $80^\circ\text{C}$（$\Delta T = 55^\circ\text{C}$）的最大温漂：

        $$
        e_{\text{TC,LM}} = 100\text{ ppm}/^\circ\text{C} \times 55^\circ\text{C} = 5500\text{ ppm} = 13.75\text{ mV} \approx \mathbf{360.4\text{ LSB}}
        $$

    16 位 ADC 在高低温下只剩 $\log_2(65536 / 360.4) \approx \mathbf{7.5\text{ 位}}$ 无温漂绝对精度！
2. **ADR4525B 方案全项误差账本**：
    - **温漂项**：$e_{\text{TC}} = 2\text{ ppm}/^\circ\text{C} \times 55^\circ\text{C} = 110\text{ ppm}$（$275\text{ }\mu\text{V} = 7.21\text{ LSB}$）；
    - **热滞回项（Thermal Hysteresis）**：经历一次高低温循环回到 $25^\circ\text{C}$ 时封装应力导致的残余偏移 $e_{\text{hyst}} \approx 50\text{ ppm}$（$3.28\text{ LSB}$）；
    - **$1000\text{ 小时}$ 长期老化漂移**：$e_{\text{LT}} \approx 25\text{ ppm}$（$1.64\text{ LSB}$）；
    - **$0.1\text{–}10\text{ Hz}$ 峰峰值闪烁噪声**：$1.25\text{ }\mu\text{V}_{\text{pp}} = 0.5\text{ ppm} = 0.033\text{ LSB}$（远小于 $0.1\text{ LSB}$，完全不引起直流码字跳动）。
    - **合成全周期未重校总不确定度**（按均方根 RSS 合成）：

        $$
        e_{\text{ref,RSS}} = \sqrt{110^2 + 50^2 + 25^2 + 0.5^2}\text{ ppm} \approx \mathbf{123.4\text{ ppm}} \quad (0.0123\%\text{ FS} \approx \mathbf{8.1\text{ LSB}})
        $$

    系统在整整 $100^\circ\text{C}$ 工业跨度与一年免维护期内无需任何温箱多点标定，直接稳守优于 $0.015\%$ 的仪表级绝对精度。

---

## 5. PCB 机械应力与热布局的隐蔽失效边界

即便买对了 $2\text{ ppm}/^\circ\text{C}$ 的顶级基准芯片，以下三个版图与焊接失误也会当场把它劣化十倍：

1. **环氧塑封封装的压阻效应（Mechanical Board Stress）**：FR-4 PCB 在回流焊冷却、拧紧外壳固定螺丝或环境湿度膨胀时的微小弯曲应力，会透过塑料封装（SOIC / SOT-23，尤其是极小的 SOT-23！）挤压硅片压阻网络，一次性产生 **$100\text{–}500\text{ ppm}$ 的不可逆偏移与巨大热滞回**！
    - **版图对策**：精密基准严禁摆在 PCB 四角、螺丝孔旁或分板 V-Cut 边缘（应置于板卡应力中性区，长轴平行于弯曲最小方向）；对 20–24 位系统，应在基准芯片周围铣出 **U 型三面应力隔离槽（Stress-Relief Slot，槽宽 $1\text{–}1.5\text{ mm}$）**，仅留一侧窄桥走线，或升级无塑封应力的气密陶瓷封装（如美信/ADI 的陶瓷 LCC 封装）。
2. **异种金属焊点的塞贝克热电偶电势（Seebeck Thermoelectric EMF）**：铜走线与镀锡/镍铁合金引脚接触点构成寄生热电偶（热电势约 $3\text{–}40\text{ }\mu\text{V}/^\circ\text{C}$）。如果基准芯片一侧挨着发烫的 DC-DC 电感或 LDO，芯片两端引脚存在 $2^\circ\text{C}$ 温差，就会凭空串入几十微伏的虚假直流偏移。基准源周围必须远离功率发热源并保持对称覆铜等温。
3. **凡能改为“比例测量（Ratiometric）”的电阻/电桥传感器，绝不画蛇添足做独立基准**：测量 NTC 热敏电阻分压、RTD 铂电阻（与精密采样参考电阻 $R_{\text{ref}}$ 串联共恒流源）或应变全桥时，应直接把传感器激励源拉去充当 ADC 的 `VREF`。此时分子 $V_{\text{IN}} = V_{\text{EXC}} \cdot f(R)$ 与分母 $V_{\text{REF}} = V_{\text{EXC}}$ 中的激励电压代数约分彻底抵消——哪怕激励电压温漂高达 $200\text{ ppm}/^\circ\text{C}$，比例测量读数的基准温漂误差也是 **严格为零**！

---

## 参考文献

1. Brokaw, A. P. (1974). *A Simple Three-Terminal IC Bandgap Reference*. IEEE Journal of Solid-State Circuits, 9(6), 388–393.
2. Kester, W. (Ed.). (2005). *The Data Conversion Handbook* (Chapter 7: Voltage References & MT-087 Tutorial: Voltage References). Analog Devices / Newnes.
3. Williams, J. (1999). *AN-82: Understanding and Applying Voltage References*. Linear Technology / Analog Devices Application Note.
4. Texas Instruments. (2020). *SLYY154A: Voltage Reference Selection Basics* & *REF50xx Low-Noise, Very Low Drift, Precision Voltage Reference Datasheet* (SBOS410).
5. Analog Devices. (2022). *ADR4520/ADR4525/ADR4530/ADR4533/ADR4540/ADR4550 Ultralow Noise, High Accuracy Voltage References Datasheet* (Rev. D, PCB Layout & Mechanical Stress Considerations).
