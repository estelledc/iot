---
schema_version: '1.0'
id: ntc-thermistor-linearization
title: NTC热敏电阻线性化方法与查表算法
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 15
prerequisites:
  - adc-resolution-snr-enob
  - bridge-circuit-sensor-excitation
tags:
  - NTC
  - 热敏电阻
  - Steinhart-Hart
  - 查表
  - 线性化
  - 测温
  - ADC
---
# NTC热敏电阻线性化方法与查表算法

在锂电池包电芯壁温监控（BMS）、冷链温湿度记录仪和家电温控器里，**NTC（Negative Temperature Coefficient，负温度系数）热敏电阻**凭几美分的批量单价和高达 $-4\%/^\circ\text{C}$ 的极高灵敏度（比铂电阻 PT100 高出 10 倍）成为最普及的测温元件。但它的麻烦同样极端：阻值随绝对温度呈剧烈的**指数衰减**——一颗标称 $25\text{ }^\circ\text{C}$ 下 $10\text{ k}\Omega$ 的 NTC，冻到 $-40\text{ }^\circ\text{C}$ 时阻值飙升至约 $336\text{ k}\Omega$，烧到 $+125\text{ }^\circ\text{C}$ 时又暴跌至仅约 $339\text{ }\Omega$，首尾跨度整整 **1000 倍**[2][4]！

如果随便串一颗 $10\text{ k}\Omega$ 电阻接进 12-bit ADC 再套单 $\beta$ 值公式，低温端与高温端的测温误差与量化步长会双双失控。把 NTC 真正做到全温区 $\pm 0.1\text{–}0.3\text{ }^\circ\text{C}$ 精度，必须连贯打通三步：**同源比例分压与最佳匹配电阻 $R_{\text{ref}}$ 解析手算**、**Steinhart-Hart 三参数方程 vs $\beta$ 方程误差边界**，以及**无 FPU 单片机上的定点查表线性插值与开路/短路自诊断**。

---

## 1. 物理模型：$\beta$ 参数方程的宽温失准与 Steinhart-Hart 方程

### 1.1 两参数 $\beta$（Beta）模型及其物理近似代价

过渡金属氧化物半导体陶瓷的电导率由热激发载流子跃迁决定。在较窄温区内，阻值 $R(T)$（$\Omega$）与绝对温度 $T$（开尔文，$\text{K} = ^\circ\text{C} + 273.15$）满足阿伦尼乌斯指数关系[2][5]：

$$R(T) = R_0 \cdot \exp\left[\beta \cdot \left(\frac{1}{T} - \frac{1}{T_0}\right)\right] \implies \frac{1}{T} = \frac{1}{T_0} + \frac{1}{\beta}\ln\left(\frac{R}{R_0}\right)$$

其中 $T_0 = 298.15\text{ K}$（$25\text{ }^\circ\text{C}$），$R_0$ 为 $25\text{ }^\circ\text{C}$ 标称阻值（如 $10\,000\text{ }\Omega$），$\beta$ 为材料激活能常数（常见 $3380\text{ K}$、$3435\text{ K}$ 或 $3950\text{ K}$）。
**为什么宽温区不能死用单一 $\beta$ 值**：陶瓷晶界势垒决定了 $\beta$ 本身具有正温度系数（同一颗村田 Murata `NCP18XH103F03RB` 手册同时标明 $\beta_{25/50} = 3380\text{ K}$、$\beta_{25/85} = 3434\text{ K}$、$\beta_{25/100} = 3455\text{ K}$[2]）！若死套 $\beta_{25/50} = 3380\text{ K}$ 去算 $-40\text{ }^\circ\text{C}$ 或 $+105\text{ }^\circ\text{C}$，仅模型拟合本身就会引入 **$1.2\text{ }^\circ\text{C}\text{–}2.8\text{ }^\circ\text{C}$ 的系统性弯曲偏差**。

### 1.2 工业黄金标准：Steinhart-Hart 三参数方程

1968 年 Steinhart 与 Hart 给出了在 $\ln R$ 幂级数展开中保留一次项与三次项（二次项实测证明冗余且易引发龙格振荡）的精确经验方程[1]：

$$\frac{1}{T} = A + B \ln(R) + C \left[\ln(R)\right]^3$$

只要从 NTC 原厂高精度 $R\text{–}T$ 分度表中选取覆盖目标温区首、中、尾的三个温度点 $(T_1, R_1), (T_2, R_2), (T_3, R_3)$（如 $-20\text{ }^\circ\text{C}$、$+25\text{ }^\circ\text{C}$、$+85\text{ }^\circ\text{C}$），令 $L_i = \ln(R_i)$、$Y_i = 1/T_i$，即可用闭合解析式直接解出三系数 $A, B, C$：

$$\gamma_2 = \frac{Y_2 - Y_1}{L_2 - L_1}, \quad \gamma_3 = \frac{Y_3 - Y_1}{L_3 - L_1} \implies C = \left(\frac{\gamma_3 - \gamma_2}{L_3 - L_2}\right)(L_1 + L_2 + L_3)^{-1}, \quad B = \gamma_2 - C(L_1^2 + L_1 L_2 + L_2^2), \quad A = Y_1 - (B + L_1^2 C)L_1$$

在整整 $-40\text{ }^\circ\text{C} \sim +125\text{ }^\circ\text{C}$ 跨度内，Steinhart-Hart 方程对真实陶瓷 $R\text{–}T$ 曲线的残余拟合误差小于 **$\pm 0.015\text{ }^\circ\text{C}$**（比单 $\beta$ 模型高两个数量级），此时系统的总测温误差完全由 **NTC 自身出厂公差（常见 $R_{25}\pm 1\%, \beta\pm 1\%$）与分压电阻精度** 决定[1][3]。

---

## 2. 硬件同源比例分压与最佳匹配电阻 $R_{\text{ref}}$ 不跳步手算

### 2.1 同源比例连接铁律（绝对禁止分压上拉与 ADC `VREF` 不同源！）

```text
  VREF_ADC (3.3V 或专用基准) ──+───────────────> MCU ADC VREF+ 参考引脚
                               |
                         [ R_ref (0.1%, 25ppm) ]
                               |
                               +──[100nF C0G]──> MCU ADC_INx (吸收 SAR 采样开关电荷尖峰!)
                               |
                         [ R_NTC(T) ]
                               |
                              AGND ────────────> MCU ADC VREF- / VSSA
```

设 $M$-bit ADC（如 12-bit，$2^{12} = 4096$）的满量程码值为 $D_{\text{FS}} = 2^M$，由于分压上拉与 ADC 参考共用同一个 $V_{\text{REF}}$：

$$D(T) = D_{\text{FS}} \cdot \frac{V_{\text{ADC}}}{V_{\text{REF}}} = D_{\text{FS}} \cdot \frac{R(T)}{R_{\text{ref}} + R(T)} \implies R(T) = R_{\text{ref}} \cdot \frac{D}{D_{\text{FS}} - D}$$

**$V_{\text{REF}}$ 从公式中彻底消失**！反之，如果误将 $R_{\text{ref}}$ 上拉到带有 $\pm 3\%$ 纹波跌落的电池轨 `VBAT`，而 ADC 选用 MCU 内部 $1.2\text{ V}$ 或 $2.5\text{ V}$ 固定基准，电源每跌 $1\%$ 就会在 $25\text{ }^\circ\text{C}$ 附近凭空制造约 **$0.45\text{ }^\circ\text{C}$ 的假温变**！

### 2.2 最佳匹配电阻 $R_{\text{ref}}$ 解析推导与手算算例

许多工程师不管测低温冷库还是测电机绕组高温，一律无脑配 $R_{\text{ref}} = 10\text{ k}\Omega$。我们来严谨推导归一化分压比 $f(T) = \frac{R(T)}{R_{\text{ref}} + R(T)}$ 对温度的灵敏度与线性拐点[3]：

利用 $\frac{dR}{dT} = -\frac{\beta}{T^2} R(T)$ 对 $f(T)$ 求一阶导数（即每摄氏度引起的 ADC 满量程占比变化率）：

$$\frac{df}{dT} = -\frac{\beta}{T^2} \cdot \frac{R_{\text{ref}} \cdot R(T)}{\left[R_{\text{ref}} + R(T)\right]^2}$$

- **准则 A（中心点分辨率最大化）**：在关注的目标中心温度 $T_c$ 处，由均值不等式知当 **$R_{\text{ref}} = R(T_c)$** 时，$\frac{R_{\text{ref}} R}{(R_{\text{ref}} + R)^2}$ 取得全局最大值 $\frac{1}{4}$，此时 ADC 在 $T_c$ 处的温度量化分辨率最优！
- **准则 B（S 形曲线拐点硬件最佳线性化）**：令二阶导数 $\frac{d^2 f}{dT^2}\big|_{T = T_c} = 0$，使分压电压 $V_{\text{ADC}}(T)$ 在 $T_c$ 附近二阶曲率严格归零，解得硬件线性度最优匹配阻值公式[3]：

    $$R_{\text{ref,lin}} = R(T_c) \cdot \frac{\beta - 2 T_c}{\beta + 2 T_c}$$

#### 不跳步手算算例（电池包 BMS 测温区间 $0\text{ }^\circ\text{C} \sim +80\text{ }^\circ\text{C}$）

选用一颗 $R_{25} = 10\text{ k}\Omega$、$\beta = 3950\text{ K}$ 的 NTC，工作区间 **$[0\text{ }^\circ\text{C}, 80\text{ }^\circ\text{C}]$**（中心工作温度 $T_c = 40\text{ }^\circ\text{C} = 313.15\text{ K}$），接 **12-bit ADC（$D_{\text{FS}} = 4096$）**：

1. **计算中心温度与两端边界的 NTC 阻值**：
    - $R(0^\circ\text{C}, 273.15\text{ K}) = 10\,000 \cdot \exp\left[3950\left(\frac{1}{273.15} - \frac{1}{298.15}\right)\right] \approx \mathbf{33\,567\text{ }\Omega}$
    - $R(40^\circ\text{C}, 313.15\text{ K}) = 10\,000 \cdot \exp\left[3950\left(\frac{1}{313.15} - \frac{1}{298.15}\right)\right] \approx \mathbf{5\,302\text{ }\Omega}$
    - $R(80^\circ\text{C}, 353.15\text{ K}) = 10\,000 \cdot \exp\left[3950\left(\frac{1}{353.15} - \frac{1}{298.15}\right)\right] \approx \mathbf{1\,268\text{ }\Omega}$

2. **对比“无脑用 $10\text{ k}\Omega$”与“匹配选 $R_{\text{ref}}$”的高温端分辨率退化**：
    - 按拐点最优公式算出：$R_{\text{ref,lin}} = 5302 \times \frac{3950 - 626.3}{3950 + 626.3} \approx \mathbf{3851\text{ }\Omega}$；按几何均值 $\sqrt{R(0^\circ\text{C})\cdot R(80^\circ\text{C})} = \sqrt{33567 \times 1268} \approx \mathbf{6524\text{ }\Omega}$；按中心最大灵敏度选 E24 标准值 **$R_{\text{ref}} = 4.7\text{ k}\Omega$（或 $5.1\text{ k}\Omega$）**：
    - 考察最危险的 **$80\text{ }^\circ\text{C}$ 电池热失控报警端** 1 个 ADC LSB 对应的温度步长 $\Delta T_{\text{LSB}} = \left(D_{\text{FS}} \left|\frac{df}{dT}\right|\right)^{-1}$：
    - 若无脑焊 **$R_{\text{ref}} = 10\text{ k}\Omega$**：在 $80\text{ }^\circ\text{C}$ 处 $\left|\frac{df}{dT}\right| = \frac{3950}{353.15^2} \cdot \frac{10000 \times 1268}{(11268)^2} \approx 0.00316\text{ K}^{-1} \implies 1\text{ LSB} = \frac{1}{4096 \times 0.00316} \approx \mathbf{0.077\text{ }^\circ\text{C/LSB}}$（到了 $110\text{ }^\circ\text{C}, R=510\text{ }\Omega$ 时更是恶化到 **$0.20\text{ }^\circ\text{C/LSB}$**，ADC 跳 3 个噪声字温度就乱跳 $0.6\text{ }^\circ\text{C}$！）；
    - 改焊匹配电阻 **$R_{\text{ref}} = 4.7\text{ k}\Omega$**：$80\text{ }^\circ\text{C}$ 处分辨率改善至 **$0.046\text{ }^\circ\text{C/LSB}$**，$40\text{ }^\circ\text{C}$ 中心处高达 **$0.024\text{ }^\circ\text{C/LSB}$**，同时保证 $[0^\circ\text{C}, 80^\circ\text{C}]$ 全区间占用 ADC 码值范围从 `869` 到 `3593`（吃满 $66.5\%$ 满量程黄金线性段）！

3. **自热温升（Self-Heating）复核**：
    在 $V_{\text{REF}} = 3.3\text{ V}, R_{\text{ref}} = 4.7\text{ k}\Omega$ 下，NTC 消耗最大功率发生在 $R(T) = R_{\text{ref}} = 4.7\text{ k}\Omega$（约 $43\text{ }^\circ\text{C}$）处：

    $$P_{\max} = \frac{(V_{\text{REF}} / 2)^2}{R_{\text{ref}}} = \frac{1.65^2}{4700} \approx \mathbf{0.579\text{ mW}}$$

    查 0603 贴片或环氧水滴头 NTC 在静止空气中的耗散系数 $\delta_{\text{th}} \approx 2.0\text{–}5.0\text{ mW}/^\circ\text{C}$[2]，若**常年连续通电**，自热将导致探头比真实环境偏高 **$\Delta T_{\text{self}} = \frac{0.579}{2.0} \approx +0.29\text{ }^\circ\text{C}$**！
    **低功耗零自热解法**：不要把 $R_{\text{ref}}$ 死接在常开电源轨上！用一颗低导通电阻（$R_{DS(\text{on})} < 0.2\text{ }\Omega$）的 PMOS 负载开关或高驱动 GPIO（同时再用一路 ADC 通道采该 GPIO 实际高电平构成软比例测量！）仅在每次采样前导通 $100\text{ }\mu\text{s}$，采完立刻关断——占空比 $< 0.01\%$，**自热温升彻底降为 $0.00003\text{ }^\circ\text{C}$，待机漏电降为 $0\text{ A}$**！

---

## 3. 无浮点 MCU 定点查表 + 分段线性插值 + 断线/短路诊断 C 实现

在没有硬件浮点单元（FPU）的 Cortex-M0+ / 8-bit MCU 上，完全无需在运行时跑耗时的 `logf()`：离线用 Python 按原厂高精度 Steinhart-Hart 分度表直接生成**等间距 ADC 码字 $\to 0.01\text{ }^\circ\text{C}$ 定点温度数组（LUT）**，运行时只需一次整数右移取下标 + 一次整数乘加线性插值，耗时不到 **$1\text{ }\mu\text{s}$**，占用仅 **130 字节 Flash**（65 个 `int16_t` 节点，步长 $64\text{ LSB}$）[3][4]：

```c
#include <stdint.h>

/* 温度定点数单位：0.01 °C (例如 2500 代表 +25.00 °C，-1050 代表 -10.50 °C) */
#define NTC_ERR_SHORT_CIRCUIT   ((int16_t) 32767)  /* 探头对地短路故障 */
#define NTC_ERR_OPEN_CIRCUIT    ((int16_t)-32768)  /* 探头断线/接插件脱落故障 */

#define ADC_FULL_SCALE          4096U
#define ADC_FAULT_LOW_MIN       32U     /* < 32 LSB (>150°C): 判定对地短路 */
#define ADC_FAULT_HIGH_MAX      4048U   /* > 4048 LSB (<-50°C): 判定探头开路断线 */
#define LUT_SHIFT               6U      /* 步长 2^6 = 64 LSB，免除法移位寻址! */
#define LUT_STEP                (1U << LUT_SHIFT)

/* 65 点查找表 (ADC = 0, 64, 128, ..., 4096)，离线由 Python + Steinhart-Hart 精确生成 */
extern const int16_t g_ntc_lut_centi_deg[65];

int16_t ntc_adc12_to_centi_deg(uint16_t adc_code) {
    /* 1. 硬件开路 / 短路边界拦截（严禁把断线读回的 4095 当成 -55°C 喂给温控 PID!） */
    if (adc_code < ADC_FAULT_LOW_MIN) {
        return NTC_ERR_SHORT_CIRCUIT;
    }
    if (adc_code > ADC_FAULT_HIGH_MAX) {
        return NTC_ERR_OPEN_CIRCUIT;
    }

    /* 2. O(1) 移位定位左右网格端点与区间余数 */
    uint16_t idx = adc_code >> LUT_SHIFT;           /* 0 .. 63 */
    uint16_t rem = adc_code & (LUT_STEP - 1U);      /* 0 .. 63 */

    int32_t t0 = g_ntc_lut_centi_deg[idx];
    int32_t t1 = g_ntc_lut_centi_deg[idx + 1U];

    /* 3. 带四舍五入偏置 (+32) 的纯整数线性插值（注意上拉拓扑下 t1 < t0，有符号差值自动为负） */
    int32_t delta = t1 - t0;
    int32_t temp  = t0 + ((delta * (int32_t)rem + ((delta >= 0) ? 32 : -32)) / (int32_t)LUT_STEP);
    return (int16_t)temp;
}
```
*(插值误差核算：65 点等距 ADC 网格在 $[0^\circ\text{C}, 80^\circ\text{C}]$ 核心区间的分段折线弦截误差 $< \mathbf{0.03\text{ }^\circ\text{C}}$；在极低温高曲率边缘区若需同样压至 $< 0.05\text{ }^\circ\text{C}$，只需将步长缩至 $32\text{ LSB}$，即 129 点 / 258 字节 Flash。)*

---

## 4. 失效边界与选型红线

1. **元件互换性公差决定免校准上限**：软件把 Steinhart-Hart 算到 $0.001\text{ }^\circ\text{C}$，也消除不了 NTC 元件本身的制造偏差！根据公差传递公式，阻值公差 $\frac{\Delta R_0}{R_0}$ 与 $\beta$ 值公差 $\frac{\Delta\beta}{\beta}$ 合成的免校准最大测温误差为[2][5]：

    $$\lvert \Delta T_{\text{tol}}(T) \rvert \approx \frac{T^2}{\beta}\left(\left\lvert\frac{\Delta R_0}{R_0}\right\rvert + \left\lvert\frac{\Delta\beta}{\beta}\right\rvert \cdot \left\lvert\ln\frac{R(T)}{R_0}\right\rvert\right)$$

    代入精密级 **`1% R25 + 1% B`（$\beta = 3950\text{ K}$）** 热敏电阻：在 $25\text{ }^\circ\text{C}$ 处误差为 $\pm \frac{298.15^2}{3950} \times 0.01 \approx \mathbf{\pm 0.225\text{ }^\circ\text{C}}$；但到了 $+85\text{ }^\circ\text{C}$ 处（$\lvert\ln(R_{85}/R_{25})\rvert \approx 2.23$），免校准公差扩大至 $\frac{358.15^2}{3950}(0.01 + 0.0223) \approx \mathbf{\pm 1.05\text{ }^\circ\text{C}}$（再叠加上拉电阻 $0.1\%$ 公差约 $\pm 0.03\text{ }^\circ\text{C}$）！**结论：若要求免单板校准在宽温区达到优于 $\pm 0.1\text{–}0.2\text{ }^\circ\text{C}$ 的绝对准确度，普通 NTC 物理上做不到，必须直接换用出厂校准硅带隙数字温度计（如 TI TMP117，$\pm 0.1\text{ }^\circ\text{C}$）或 A 级铂电阻 PT100/PT1000**。
2. **高温老化与引线进水短路**：环氧树脂包封水滴头 NTC 在 $>105\text{ }^\circ\text{C}$ 或高湿冷热凝露环境中长期工作，水汽会顺着引线毛细缝渗入导致阻值向下不可逆漂移（表现为假高温误报警）；潮湿冷链与汽车舱外测点必须选用**玻璃密封（Glass-Encapsulated）轴向/径向 NTC**[2]。
3. **低温区高源阻抗与 SAR ADC 采样保持串扰**：在 $-40\text{ }^\circ\text{C}$ 下 $10\text{ k}\Omega$ NTC 阻值升至 $336\text{ k}\Omega$（与 $10\text{ k}\Omega$ 并联戴维南源内阻约 $9.7\text{ k}\Omega$；若用 $100\text{ k}\Omega$ 低功耗 NTC 则源内阻高达 **$77\text{ k}\Omega$**！）。多通道轮流切换采样时，若不外挂 $100\text{ nF}$ 电荷保持电容并拉长 MCU ADC 采样周期（`SMP` 设为 $\ge 10\text{ }\mu\text{s}$），前一个通道残留电荷会把低温读数直接拉偏数摄氏度[4]。

---

## 参考文献

1. J. S. Steinhart and S. R. Hart, "Calibration curves for thermistors," *Deep Sea Research and Oceanographic Abstracts*, vol. 15, no. 4, pp. 497–503, Aug. 1968.
2. Murata Manufacturing Co., Ltd., *NTC Thermistors for Temperature Sensing — Detailed Catalog & Technical Guide*, Cat. No. R44E, 2023.
3. Texas Instruments, *Thermistor Design for Temperature Measurement* / *Linearizing Thermistor Circuits*, Application Report SBOA323A / SLOA052, 2021.
4. STMicroelectronics, *How to get the best ADC accuracy in STM32 microcontrollers*, Application Note AN2834, Rev. 8, 2023.
5. International Electrotechnical Commission, *IEC 60539-1:2022 — Directly heated negative temperature coefficient thermistors — Part 1: Generic specification*, Ed. 4.0, 2022.
