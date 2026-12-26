---
schema_version: '1.0'
id: rtd-pt100-signal-conditioning
title: RTD/PT100温度传感器信号调理电路设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - adc-sar-vs-sigma-delta
  - sensor-calibration-polynomial-fit
tags:
  - PT100
  - RTD
  - 信号调理
  - 恒流源
  - MAX31865
  - 工业测温
  - ADC
---
# RTD/PT100温度传感器信号调理电路设计

工业过程控制、冷链医药与电池热管理需要在 $-50^\circ\text{C}\sim +500^\circ\text{C}$ 区间维持 $\pm 0.1^\circ\text{C}\sim \pm 0.3^\circ\text{C}$ 的长期测温准确度。NTC 热敏电阻在宽温区呈指数非线性且高温老化严重；热电偶受限于冷端补偿误差，难以压到 $\pm 0.5^\circ\text{C}$ 以内；数字温感芯片（如 TMP117、DS18B20）上限止步于 $+125^\circ\text{C}\sim +150^\circ\text{C}$。铂电阻温度传感器（PT100）凭借高纯铂丝或铂薄膜稳定的晶格电阻率填补了这一空白，但它在 $0^\circ\text{C}$ 时标称电阻仅 $100\text{ }\Omega$，温度每变化 $1^\circ\text{C}$ 阻值仅改变约 $0.385\text{ }\Omega$。若直接用两根导线接入分压电路，几米铜缆的线阻、激励源的温漂以及铂元件自身的焦耳发热，都会轻易吞掉 $1^\circ\text{C}\sim 3^\circ\text{C}$ 的精度。

本文从 IEC 60751 物理方程出发，推导引线误差与三线/四线比例测量（Ratiometric Measurement）抵消机制，给出基于 24-bit $\Sigma\Delta$ ADC 与集成芯片 MAX31865 的完整硬件参数算例、固件逆解代码与现场失效边界。

---

## 1. PT100 物理模型与 IEC 60751 容差规范

### 1.1 Callendar-Van Dusen（CVD）方程

根据国际标准 IEC 60751:2022，温度系数 $\alpha = 0.00385055\text{ }^\circ\text{C}^{-1}$ 的工业铂电阻（$0^\circ\text{C}$ 时 $R_0 = 100.00\text{ }\Omega$，$100^\circ\text{C}$ 时 $R_{100} = 138.5055\text{ }\Omega$）遵循分段多项式关系：

当 $0^\circ\text{C} \le T \le 850^\circ\text{C}$ 时：

$$
R(T) = R_0 \left(1 + A T + B T^2\right)
$$

当 $-200^\circ\text{C} \le T < 0^\circ\text{C}$ 时：

$$
R(T) = R_0 \left[1 + A T + B T^2 + C (T - 100) T^3\right]
$$

各项物理常数定义如下：
- $R_0 = 100.00\text{ }\Omega$：冰点（$0^\circ\text{C}$）标称阻值；PT1000 则取 $R_0 = 1000.0\text{ }\Omega$。
- $A = 3.9083 \times 10^{-3}\text{ }^\circ\text{C}^{-1}$：一阶线性温度系数。
- $B = -5.775 \times 10^{-7}\text{ }^\circ\text{C}^{-2}$：高温区二阶弯曲项（使 $850^\circ\text{C}$ 灵敏度从 $0.391\text{ }\Omega/^\circ\text{C}$ 缓降至 $0.293\text{ }\Omega/^\circ\text{C}$）。
- $C = -4.183 \times 10^{-12}\text{ }^\circ\text{C}^{-4}$：仅在 $0^\circ\text{C}$ 以下生效的四阶低温修正项。

若忽略 $B$ 项直接按线性斜率 $0.385\text{ }\Omega/^\circ\text{C}$ 换算，在 $50^\circ\text{C}$ 中点会产生约 $+0.38^\circ\text{C}$ 的弓形非线性误差，在 $300^\circ\text{C}$ 时线性近似误差高达 $-7.9^\circ\text{C}$。因此软件端必须执行二次方程求根或分段查表。

### 1.2 IEC 60751 精度等级与允许误差

传感器本体出厂即带有制造公差，系统总误差不可能优于未校准探头自身的允差包络：

| IEC 60751 等级 | 允差公式（$\lvert T \rvert$ 单位为 $^\circ\text{C}$） | $0^\circ\text{C}$ 允差 | $100^\circ\text{C}$ 允差 | $300^\circ\text{C}$ 允差 | 封装适用温区（绕线 / 薄膜） |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Class AA | $\pm(0.10 + 0.0017\lvert T \rvert)$ | $\pm 0.10^\circ\text{C}$ | $\pm 0.27^\circ\text{C}$ | $\pm 0.61^\circ\text{C}$ | $-50\sim +250^\circ\text{C}$ / $0\sim +150^\circ\text{C}$ |
| Class A | $\pm(0.15 + 0.002\lvert T \rvert)$ | $\pm 0.15^\circ\text{C}$ | $\pm 0.35^\circ\text{C}$ | $\pm 0.75^\circ\text{C}$ | $-100\sim +450^\circ\text{C}$ / $-30\sim +300^\circ\text{C}$ |
| Class B | $\pm(0.30 + 0.005\lvert T \rvert)$ | $\pm 0.30^\circ\text{C}$ | $\pm 0.80^\circ\text{C}$ | $\pm 1.80^\circ\text{C}$ | $-196\sim +600^\circ\text{C}$ / $-50\sim +500^\circ\text{C}$ |
| Class C | $\pm(0.60 + 0.01\lvert T \rvert)$ | $\pm 0.60^\circ\text{C}$ | $\pm 1.60^\circ\text{C}$ | $\pm 3.60^\circ\text{C}$ | $-196\sim +600^\circ\text{C}$ / $-50\sim +600^\circ\text{C}$ |

---

## 2. 引线电阻误差与比例测量电路推导

### 2.1 为什么二线制每 $1\text{ }\Omega$ 引线电阻带来 $2.59^\circ\text{C}$ 误差

对 CVD 方程求导，PT100 在 $0^\circ\text{C}\sim 100^\circ\text{C}$ 区间的平均灵敏度为：

$$
S_{\text{avg}} = \frac{R_{100} - R_0}{100^\circ\text{C}} = \frac{138.5055 - 100.00}{100} = 0.385055\text{ }\Omega/^\circ\text{C}
$$

（在 $0^\circ\text{C}$ 处瞬时斜率 $\left.\frac{dR}{dT}\right|_{0^\circ\text{C}} = R_0 A = 0.39083\text{ }\Omega/^\circ\text{C}$。）

在二线制接法中，两根电缆电阻 $R_{L1}$、$R_{L2}$ 与 $R_{\text{RTD}}$ 直接串联，$R_{\text{meas}} = R_{\text{RTD}} + R_{L1} + R_{L2}$。当往返总引线电阻 $R_{L1} + R_{L2} = 1.0\text{ }\Omega$（例如 $24\text{ AWG}$ 铜线单根长 $6\text{ m}$，单位电阻 $0.084\text{ }\Omega/\text{m}$，往返 $12\text{ m}$ 恰为 $1.01\text{ }\Omega$）时，引入的固定温度正偏差为：

$$
\Delta T_{\text{lead}} = \frac{R_{L1} + R_{L2}}{S_{\text{avg}}} = \frac{1.0\text{ }\Omega}{0.385055\text{ }\Omega/^\circ\text{C}} = +2.597^\circ\text{C}
$$

更致命的是，铜导线的电阻温度系数高达 $+3930\text{ ppm}/^\circ\text{C}$。即便出厂时通过软件扣除了 $20^\circ\text{C}$ 下的 $1.0\text{ }\Omega$ 线阻，当现场桥架环境温度从 $20^\circ\text{C}$ 升至 $60^\circ\text{C}$ 时，线阻增加 $\Delta R_L = 1.0 \times 0.00393 \times 40 = 0.157\text{ }\Omega$，仍会产生 $+0.41^\circ\text{C}$ 的无法预测漂移。

### 2.2 三线制双匹配恒流源比例测量（TI SBAA275 拓扑）

工业现场最常见的是三线制 PT100。现代 24-bit $\Sigma\Delta$ ADC（如 TI ADS1220、ADS124S08、ADI AD7124-4）内置两路匹配电流源 $\text{IDAC1}$ 与 $\text{IDAC2}$，可同时实现**引线压降抵消**与**基准比例抵消**：

```text
  AVDD (3.3 V)
   |
   +-------------------+
   |                   |
  (IDAC1)             (IDAC2)       内部双匹配恒流源 (例如各 500 uA)
   |                   |
   +-----> AINP        |
   |                   +-----> AINN
  [R_L1]              [R_L2]        电缆引线 1 与 引线 2
   |                   |
   +--[ R_RTD (PT100) ]+
                       |
                      [R_L3]        电缆引线 3 (承载 IDAC1 + IDAC2)
                       |
   REFP <--------------+
                       |
                    [R_REF]         精密低温漂采样电阻 (1.65 kOhm, 0.05%, 5 ppm/C)
                       |
   REFN <--------------+
                       |
                      AGND (或偏置电平)
```

**逐步电压推导**：
1. $\text{IDAC1}$ 流经引线 $R_{L1}$ 和 $R_{\text{RTD}}$；$\text{IDAC2}$ 流经引线 $R_{L2}$，在 $R_{\text{RTD}}$ 下端汇合后共同流经 $R_{L3}$ 与参考电阻 $R_{\text{REF}}$。
2. ADC 差分输入端采到的电压 $V_{\text{IN}}$ 为：

    $$
    V_{\text{IN}} = V_{\text{AINP}} - V_{\text{AINN}} = I_{\text{IDAC1}}\left(R_{L1} + R_{\text{RTD}}\right) - I_{\text{IDAC2}} R_{L2}
    $$

    当两路电流相等（$I_{\text{IDAC1}} = I_{\text{IDAC2}} = I$）且同束电缆满足 $R_{L1} = R_{L2}$ 时：

    $$
    V_{\text{IN}} = I \cdot R_{\text{RTD}} + I(R_{L1} - R_{L2}) = I \cdot R_{\text{RTD}}
    $$

    同时第 3 根引线 $R_{L3}$ 的压降位于 `REFP` 节点上方，仅抬高共模电位，不进入 $V_{\text{IN}}$ 也不进入 $V_{\text{REF}}$。
3. 参考电阻 $R_{\text{REF}}$ 两端产生的 ADC 基准电压 $V_{\text{REF}}$ 为：

    $$
    V_{\text{REF}} = \left(I_{\text{IDAC1}} + I_{\text{IDAC2}}\right) R_{\text{REF}} = 2 I \cdot R_{\text{REF}}
    $$

4. 增益为 $G$、满量程码为 $\pm 2^{23}$ 的双极性 24-bit ADC 输出数字码 $D_{\text{out}}$ 为：

    $$
    D_{\text{out}} = 2^{23} \cdot G \cdot \frac{V_{\text{IN}}}{V_{\text{REF}}} = 2^{23} \cdot G \cdot \frac{I \cdot R_{\text{RTD}}}{2 I \cdot R_{\text{REF}}} = 2^{22} \cdot G \cdot \frac{R_{\text{RTD}}}{R_{\text{REF}}}
    $$

**比例测量核心收益**：激励电流 $I$ 在分子分母中彻底约掉！即便片内恒流源随温度漂移 $\pm 5\%$（片内 IDAC 温漂常达 $50\sim 100\text{ ppm}/^\circ\text{C}$），测量精度也**只取决于外部金属箔/薄膜参考电阻 $R_{\text{REF}}$ 的精度与温漂，以及两路 IDAC 的匹配度**。若两路 IDAC 存在 $\Delta I / I = 0.3\%$ 失配，可在固件中通过内部 MUX 将 $\text{IDAC1}$ 与 $\text{IDAC2}$ 互换采样两次取均值（Chopped IDAC），把电流源失配误差一并归零。

### 2.3 四线制开尔文（Kelvin）比例测量

当电缆经过端子排转接、腐蚀氧化导致 $R_{L1} \neq R_{L2}$ 时，三线制对称假设失效。四线制仅需**单路恒流源** $\text{IDAC1}$：电流从 `Force+` 经 $R_{L1} \to R_{\text{RTD}} \to R_{L4} \to R_{\text{REF}} \to \text{AGND}$，而 `AINP`、`AINN` 通过独立的 `Sense+`（$R_{L2}$）、`Sense-`（$R_{L3}$）直接跨接在 PT100 根部引脚。由于 PGA 输入阻抗 $> 100\text{ M}\Omega$（输入偏置电流 $< 1\text{ nA}$），$10\text{ }\Omega$ 检测引线上的压降不足 $10\text{ nV}$，与 $R_{L1}\neq R_{L4}$ 完全解耦：

$$
D_{\text{out, 4W}} = 2^{23} \cdot G \cdot \frac{I_{\text{IDAC1}} R_{\text{RTD}}}{I_{\text{IDAC1}} R_{\text{REF}}} = 2^{23} \cdot G \cdot \frac{R_{\text{RTD}}}{R_{\text{REF}}}
$$

---

## 3. 完整信号链参数手算算例（ADS1220 四线制 $-50^\circ\text{C}\sim +250^\circ\text{C}$）

### 3.1 设计指标与输入边界

- **测温量程**：$-50^\circ\text{C}\sim +250^\circ\text{C}$（由 CVD 方程得 $R_{\text{RTD}} \in [80.31\text{ }\Omega,\; 194.10\text{ }\Omega]$）。
- **分辨力与精度目标**：无闪烁（峰峰值）温度分辨力 $< 0.01^\circ\text{C}$，电子链路总误差 $< \pm 0.05^\circ\text{C}$（对应电阻误差 $< \pm 0.019\text{ }\Omega$）。
- **供电与探头热耗散系数**：单电源 $\text{AVDD} = 3.3\text{ V}$；薄膜 PT100 在静止空气中的自热系数 $E_{\text{SH}} = 0.2^\circ\text{C/mW}$（热耗散常数 $P_D = 5\text{ mW}/^\circ\text{C}$）。

### 3.2 逐步计算：自热电流、$R_{\text{REF}}$、PGA 共模窗口与噪声

**第 1 步：由自热误差上限反推激励电流 $I_{\text{IDAC}}$**
要求全温区最大自热温升 $\Delta T_{\text{SH}} < 0.02^\circ\text{C}$。在最高温 $250^\circ\text{C}$（$R_{\max} = 194.10\text{ }\Omega$）处焦耳功耗最大：

$$
P_{\max} = \frac{\Delta T_{\text{SH}}}{E_{\text{SH}}} = \frac{0.02^\circ\text{C}}{0.2^\circ\text{C/mW}} = 0.10\text{ mW} \implies I_{\max} = \sqrt{\frac{0.10 \times 10^{-3}\text{ W}}{194.10\text{ }\Omega}} = 0.718\text{ mA}
$$

因此 $1\text{ mA}$ 连续激励在静止空气中会超标（$250^\circ\text{C}$ 下自热达 $0.039^\circ\text{C}$）。选取 ADS1220 档位 **$I_{\text{IDAC}} = 500\text{ }\mu\text{A}$**，此时最大功耗 $P = (0.5\text{ mA})^2 \times 194.10\text{ }\Omega = 0.0485\text{ mW}$，自热误差仅 $+0.0097^\circ\text{C}$。

**第 2 步：选定 $R_{\text{REF}}$ 与 PGA 增益 $G$，校验共模电压窗口**
- 选低端参考电阻 **$R_{\text{REF}} = 3.24\text{ k}\Omega$**（$0.02\%$ 初始精度，$5\text{ ppm}/^\circ\text{C}$ 精密薄膜电阻）：

    $$
    V_{\text{REF}} = 500\text{ }\mu\text{A} \times 3.24\text{ k}\Omega = 1.620\text{ V}
    $$

- 在 $250^\circ\text{C}$（外加单根引线最大 $10\text{ }\Omega$）时：
    - $R_{\text{RTD}}$ 最大差分电压 $V_{\text{IN, max}} = 500\text{ }\mu\text{A} \times 194.10\text{ }\Omega = 97.05\text{ mV}$。
    - 选择 PGA 增益 **$G = 8$**，ADC 满量程差分输入为 $\pm V_{\text{REF}} / G = \pm 1.620\text{ V} / 8 = \pm 202.5\text{ mV}$，留有充足过量程断线检测余量。
- **校验 PGA 输入共模窗口与 IDAC 顺从电压（Compliance Voltage）**：
    - `AINN` 电位：$V_{\text{AINN}} = I_{\text{IDAC}}(R_{L4} + R_{\text{REF}}) = 0.5\text{ mA} \times (10 + 3240)\text{ }\Omega = 1.625\text{ V}$。
    - `AINP` 最大电位：$V_{\text{AINP}} = 1.625\text{ V} + 0.097\text{ V} = 1.722\text{ V}$。
    - 输入共模电压 $V_{\text{CM}} = 1.674\text{ V}$，恰好位于 $\text{AVDD}/2 = 1.65\text{ V}$ 附近，严格满足 ADS1220 内部仪表放大器轨内要求（$\text{AVSS} + 0.2\text{ V} + \frac{G \cdot V_{\text{IN,max}}}{2} = 0.588\text{ V} \le V_{\text{CM}} \le \text{AVDD} - 0.2\text{ V} - 0.388\text{ V} = 2.712\text{ V}$）。
    - `IDAC` 输出节点最高电压 $V_{\text{IDAC}} = 1.722\text{ V} + 0.5\text{ mA}\times 10\text{ }\Omega = 1.727\text{ V} \le \text{AVDD} - 0.9\text{ V} = 2.40\text{ V}$（满足 ADS1220 手册 SBAS501E 顺从电压裕量）。

**第 3 步：核算峰峰值噪声与真实温度分辨力**
查阅 ADS1220 数据手册（Table 1，$20\text{ SPS}$ Normal Mode，同时抑制 $50\text{ Hz}/60\text{ Hz}$，$G=8$），折合到输入端的峰峰值噪声 $V_{n,\text{PP}} = 1.69\text{ }\mu\text{V}_{\text{PP}}$（均方根 $0.30\text{ }\mu\text{V}_{\text{RMS}}$）。
在 $0^\circ\text{C}$ 处每 $1^\circ\text{C}$ 对应的输入电压变化为：

$$
\frac{\Delta V_{\text{IN}}}{\Delta T} = 500\text{ }\mu\text{A} \times 0.385\text{ }\Omega/^\circ\text{C} = 192.5\text{ }\mu\text{V}/^\circ\text{C}
$$

对应的无闪烁峰峰值温度分辨力为：

$$
\Delta T_{\text{PP}} = \frac{1.69\text{ }\mu\text{V}_{\text{PP}}}{192.5\text{ }\mu\text{V}/^\circ\text{C}} = 0.0088^\circ\text{C} < 0.01^\circ\text{C}
$$

而 $R_{\text{REF}}$ 在 $-20^\circ\text{C}\sim +70^\circ\text{C}$ 环境温变（$\Delta T_{\text{amb}} = \pm 45^\circ\text{C}$）下的温漂贡献为 $5\text{ ppm}/^\circ\text{C} \times 45^\circ\text{C} = 225\text{ ppm}$；在 $R_{\text{RTD}} = 194.1\text{ }\Omega$ 时引入 $\Delta R = 0.0437\text{ }\Omega$，折合 $\pm 0.11^\circ\text{C}$（校准零点后在常温 $\pm 20^\circ\text{C}$ 内仅 $\pm 0.05^\circ\text{C}$）。

---

## 4. 集成前端 MAX31865 与 CVD 精确逆解固件

### 4.1 MAX31865 架构特点与自热陷阱

ADI/Maxim 的 MAX31865 内置 15-bit $\Sigma\Delta$ ADC（分辨率 $R_{\text{REF}} / 2^{15}$，配 $R_{\text{REF}} = 400\text{ }\Omega$ 时每 LSB 为 $0.0122\text{ }\Omega \approx 0.032^\circ\text{C}$）、三线/四线切换开关以及硬件开路/短路故障比较器。

需要注意一个常见数据手册误读：**MAX31865 内部并非微安级恒流源，而是输出 $V_{\text{BIAS}} = 2.0\text{ V}$ 的稳压源串联在 $R_{\text{REF}}$ 与 PT100 支路上**。当 $R_{\text{REF}} = 430\text{ }\Omega$、$R_{\text{RTD}} = 100\text{ }\Omega$ 时，回路电流高达：

$$
I_{\text{BIAS}} = \frac{2.0\text{ V}}{430\text{ }\Omega + 100\text{ }\Omega} = 3.77\text{ mA}
$$

此时 PT100 瞬时发热功率 $P = (3.77\text{ mA})^2 \times 100\text{ }\Omega = 1.42\text{ mW}$！若将配置寄存器设为连续自动转换（`VBIAS` 常开），在静止气体中小封装薄膜 PT100 会产生 **$+0.28^\circ\text{C}\sim +0.70^\circ\text{C}$ 的持续自热偏高**。因此在高精度或电池供电节点中，必须采用 **单次脉冲转换状态机**：置位 `VBIAS=1` $\to$ 等待前端 RC 充电稳定（$10\text{ ms}$，$10.5\tau$） $\to$ 触发 `1-Shot` 转换（$50\text{ Hz}$ 模式下耗时 $62.5\text{ ms}$） $\to$ 读取 15-bit 码值 $\to$ 立即拉低 `VBIAS=0`。按 $1\text{ Hz}$ 采样时占空比仅 $7.25\%$，平均自热功耗降至 $0.10\text{ mW}$。

### 4.2 C 语言实现：脉冲采样与全温区 CVD 方程精确逆解

```c
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

/* IEC 60751:2022 标准铂电阻系数 (alpha = 0.00385055 /C) */
#define PT100_R0       100.0f
#define CVD_A          3.9083e-3f
#define CVD_B          (-5.775e-7f)
#define CVD_C          (-4.183e-12f)

/* MAX31865 寄存器与配置位 */
#define MAX31865_REG_CFG      0x00u
#define MAX31865_REG_RTD_MSB  0x01u
#define MAX31865_REG_FAULT    0x07u

#define CFG_VBIAS_ON          0x80u
#define CFG_1SHOT             0x20u
#define CFG_3WIRE             0x10u
#define CFG_FAULT_CLEAR       0x02u
#define CFG_FILTER_50HZ       0x01u

/**
 * @brief 将 PT100 电阻值 (Ohm) 逆解为摄氏温度 (-200 C ~ +850 C)
 *        T >= 0 C: 二次求根公式精确解析解 (零算法近似误差)
 *        T <  0 C: 四阶 CVD 牛顿-拉夫逊迭代 (4 次收敛至 < 1e-5 C)
 */
float pt100_ohm_to_celsius(float r_ohm) {
    if (r_ohm >= PT100_R0) {
        /* 解 B*T^2 + A*T + (1 - R/R0) = 0 */
        float disc = (CVD_A * CVD_A) - 4.0f * CVD_B * (1.0f - (r_ohm / PT100_R0));
        if (disc < 0.0f) {
            return NAN;
        }
        return (-CVD_A + sqrtf(disc)) / (2.0f * CVD_B);
    }

    /* T < 0 C: 牛顿迭代 f(T) = R0*[1 + A*T + B*T^2 + C*(T-100)*T^3] - r_ohm = 0 */
    float t = (r_ohm / PT100_R0 - 1.0f) / CVD_A; /* 线性初值 */
    for (int i = 0; i < 6; i++) {
        float t2 = t * t;
        float t3 = t2 * t;
        float r_est = PT100_R0 * (1.0f + CVD_A * t + CVD_B * t2 + CVD_C * (t - 100.0f) * t3);
        float dr_dt = PT100_R0 * (CVD_A + 2.0f * CVD_B * t + CVD_C * (4.0f * t3 - 300.0f * t2));
        float dt = (r_ohm - r_est) / dr_dt;
        t += dt;
        if (fabsf(dt) < 1e-5f) {
            break;
        }
    }
    return t;
}

/**
 * @brief 解析 MAX31865 16-bit 原始寄存器为温度并检查硬件故障位
 */
bool max31865_decode_sample(uint16_t raw_reg, float r_ref_ohm, float *out_temp_c) {
    /* D0 为硬件故障标志位 (开路/短路/REFIN 越界) */
    if ((raw_reg & 0x0001u) != 0u) {
        return false;
    }
    uint16_t adc_15bit = raw_reg >> 1;
    float r_rtd = ((float)adc_15bit * r_ref_ohm) / 32768.0f;
    if (r_rtd < 18.52f || r_rtd > 390.48f) { /* 超出 [-200 C, +850 C] 物理区间 */
        return false;
    }
    *out_temp_c = pt100_ohm_to_celsius(r_rtd);
    return !isnan(*out_temp_c);
}
```

---

## 5. 前端抗混叠/RFI 滤波与失效边界

### 5.1 差分与共模 RC 滤波匹配陷阱

工业变频器周围的高频射频干扰（RFI）进入 PGA 输入级后，会被运放输入对管的非线性结整流成**直流失调（RFI Rectification）**，表现为电机一启动温度读数就凭空跳变数摄氏度。必须在 `AINP`/`AINN` 引脚前布置共模-差模对称 RC 滤波器：

```text
  Sense+ ---[ R_F1 = 1 kOhm ]---+-------+---> AINP
                                |       |
                             [C_CM1]    |
                              (1 nF) [C_DIFF] (10 nF, C0G/NP0)
                                |       |
  Sense- ---[ R_F2 = 1 kOhm ]---+-------+---> AINN
                                |
                             [C_CM2]
                              (1 nF)
                                |
                               AGND
```

- **为什么 $C_{\text{DIFF}} \ge 10 C_{\text{CM}}$**：两颗对地共模电容 $C_{\text{CM1}}$、$C_{\text{CM2}}$ 存在 $\pm 5\%\sim \pm 10\%$ 容差失配，会把 $50\text{ Hz}$ 共模干扰转化为差模电压！令跨接在两输入间的差模电容 $C_{\text{DIFF}} = 10 C_{\text{CM}}$（且选用低介质吸收的 C0G 材质），差模截止频率 $f_{\text{diff}} = \frac{1}{2\pi (2 R_F)(C_{\text{DIFF}} + C_{\text{CM}}/2)} \approx 7.6\text{ kHz}$，可将 $C_{\text{CM}}$ 容差引起的共模转差模误差压低 $20\text{ dB}$ 以上。
- **为什么 $R_F$ 不能选太大**：若三线制中 `AINP` 走线本身复用承载 $\text{IDAC1}$，滤波电阻必须放在 IDAC 注入节点与 ADC 采样引脚之间（不可串入 IDAC 电流主路径，否则 $R_F$ 压降直接叠加到 $R_{\text{RTD}}$）。

### 5.2 真实工程失效边界汇总

1. **异种金属焊点的塞贝克（Seebeck）寄生热电偶效应**：PT100 镀镍/铂引线与铜端子、锡铅/无铅焊料接触处构成微小型热电偶（铜-氧化铜或铜-科伐合金塞贝克系数可达 $10\sim 40\text{ }\mu\text{V}/^\circ\text{C}$）。若 PCB 上 `AINP` 与 `AINN` 接线端子一侧靠近 LDO/DC-DC 发热源存在 $2^\circ\text{C}$ 温差，$20\text{ }\mu\text{V}$ 热电势在 $500\text{ }\mu\text{A}$ 激励下等效为 $0.04\text{ }\Omega$（约 $0.10^\circ\text{C}$）直流死误差。高精度系统必须保持输入端子等温对称，或开启 ADC 交流激励模式（AC Excitation）正反向翻转激励电流消去寄生热电势。
2. **三线制端子氧化打破 $R_{L1} = R_{L2}$ 对称性**：螺钉接线端子在潮湿或硫化环境下单侧接触电阻升高 $0.2\text{ }\Omega$ 时，三线制双电流源不仅无法抵消，反而会原样引入 $0.52^\circ\text{C}$ 偏差。凡要求全寿命周期优于 $\pm 0.2^\circ\text{C}$ 的测点，一律强制采用四线制。
3. **高温绝缘电阻退化漏电**：超过 $500^\circ\text{C}$ 时，矿物绝缘护套（MgO）受潮或污染会导致铂丝对金属外壳绝缘电阻跌至 $1\text{ M}\Omega$ 以下，与 $100\text{ }\Omega$ 并联并在接地护套与偏置电源间形成分流回路，读数系统性偏低。
4. **TVS 保护管漏电流污染激励电流**：工业端口若并联普通低压齐纳管或大结电容 TVS（$85^\circ\text{C}$ 下反向漏电可达 $1\sim 5\text{ }\mu\text{A}$），会从 $500\text{ }\mu\text{A}$ 恒流源分走 $0.2\%\sim 1\%$ 电流，造成 $1^\circ\text{C}\sim 2.6^\circ\text{C}$ 的测量塌陷；保护器件必须选漏电流 $< 10\text{ nA}$ 的低漏电 TVS 或在隔离栅外侧泄放。

---

## 参考文献

1. International Electrotechnical Commission (IEC). *IEC 60751:2022 Industrial platinum resistance thermometers and platinum temperature sensors*, Edition 3.0, 2022.
2. Wu, J. *A Basic Guide to RTD Measurements*, Texas Instruments Application Report SBAA275A, 2018.
3. Texas Instruments. *ADS1220 4-Channel, 2-kSPS, Low-Power, 24-Bit ADC with Integrated PGA and Reference Datasheet* (SBAS501E), 2023.
4. Analog Devices / Maxim Integrated. *MAX31865 RTD-to-Digital Converter Datasheet* (19-6572, Rev. 4), 2021.
5. Lacanette, K. *RTD Interfacing and Linearization Using an ADuC8xx MicroConverter*, Analog Devices Application Note AN-709, 2004.
