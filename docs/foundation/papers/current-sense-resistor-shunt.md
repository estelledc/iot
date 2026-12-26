---
schema_version: '1.0'
id: current-sense-resistor-shunt
title: 电流采样电阻与分流器精密电流测量
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - signal-conditioning-amplifier-filter
  - adc-reference-voltage-design
tags:
  - 电流采样
  - 分流器
  - 开尔文连接
  - 高侧采样
  - INA
  - 功耗监测
  - PCB布局
---

# 电流采样电阻与分流器精密电流测量

在电池剩余电量库仑计（BMS）、电机矢量控制（FOC）相电流闭环、工业电源过流保护以及物联网节点功耗剖析中，在几十毫安至数十安培非隔离直流/低频电流测量领域，**精密分流电阻（Current-Sense Shunt Resistor）+ 专用电流检测放大器（CSA）**凭借无磁滞误差、宽频带线性度（DC 至数百 $\text{kHz}$）与极低成本，仍是远超霍尔电流传感器的首选方案。

但只要采样电阻阻值降到 **$5\text{–}50\text{ m}\Omega$** 量级，普通电路设计直觉就会立刻失效：仅 **$2\text{ mm}$ 长的 $1\text{ oz}$ PCB 铜走线**本身电阻就有约 $1\text{ m}\Omega$，而且铜的电阻温度系数（$\mathrm{TCR}_{\text{Cu}} = +3930\text{ ppm}/^\circ\text{C}$）比锰铜合金分流器高出 200 倍！如果不懂**四端子开尔文（Kelvin）传感布局**、**高侧共模抑制与 PWM 边沿抗扰**以及**自发热温升误差预算**，哪怕花高价买了 $0.1\%$ 精密电阻和 16 位 ADC，实测误差照样高达 $15\%\text{–}30\%$。

---

## 1. 低侧采样（Low-Side）vs 高侧采样（High-Side）的物理取舍

| 工程对比维度 | **低侧采样（$R_{\text{shunt}}$ 串在负载与 GND 之间）** | **高侧采样（$R_{\text{shunt}}$ 串在电源 $V_{\text{BUS}}$ 与负载之间）** |
|--------------|--------------------------------------------------------|--------------------------------------------------------------------------|
| **放大器共模输入电压 $V_{\text{CM}}$** | 紧贴 $0\text{ V}$ 地电位，可用廉价单电源通用运放直接放大 | 等于系统供电母线电压（$3.3\text{ V}$ 至 $48\text{–}80\text{ V}$），**必须选用支持高共模输入（甚至超供电轨）的专用电流检测放大器（CSA）** |
| **地电位抬升（Ground Bounce）风险** | **致命缺点**：负载地比系统真地高出 $I_{\text{load}} R_{\text{shunt}}$（例如 $5\text{ A} \times 50\text{ m}\Omega = 250\text{ mV}$），会直接污染挂载在负载侧的 UART/SPI/ADC 模拟参考地，并产生地环路串扰 | **零地抬升**：负载稳固锚定在完整主地平面上，绝不破坏多子系统共地参考 |
| **对地短路故障检测能力** | **完全失明**：若负载电源线意外碰触金属机壳对地短路，短路电流直接绕过底部的 $R_{\text{shunt}}$ 回流，系统以为电流为 $0\text{ A}$ 直到烧毁电源！ | **全面覆盖**：凡从电源正极流出的任何正常或对地短路电流均必经 $R_{\text{shunt}}$，可第一时间触发过流关断 |
| **典型适用场景** | 独立悬浮的单路电机相电流低边采样、极低成本单板局部支路 | **电池 BMS、多路工业供电监测、汽车电子、高可靠过流保护的绝对主流** |

---

## 2. 为什么必须用开尔文（Kelvin）四端子连接？（PCB 铜皮寄生误差定量证明）

普通两端子贴片电阻在 $10\text{ k}\Omega$ 阻值下，几毫欧的焊锡与铜皮电阻微不足道；但在 $R_{\text{shunt}} = 5.0\text{ m}\Omega$ 的大电流分流器上，主电流路径上的任何一小段铜皮或焊锡压降都会直接成为致命系统误差！

**定量算例**：一片 $1\text{ oz}$（铜厚 $35\text{ }\mu\text{m}$，方块电阻 $R_\square \approx 0.49\text{ m}\Omega/\square$）PCB 上，如果两根去往放大器的电压检测线（`Sense+ / Sense-`）没有直接从电阻焊盘内侧单独引出，而是顺手搭在了两端各延伸出 $2\text{ mm}$ 长、$1\text{ mm}$ 宽的电流铜走线上：
1. 每端多包含的铜皮电阻为 $R_{\text{trace}} = (2/1) \times 0.49\text{ m}\Omega = 0.98\text{ m}\Omega$，两端合计 **$+1.96\text{ m}\Omega$**（再加上两处锡膏焊接接触电阻约 $0.3\text{ m}\Omega$）；
2. 实测等效阻值从 $5.00\text{ m}\Omega$ 暴涨至 $7.26\text{ m}\Omega$——**单靠版图随手一画就凭空制造了 $+45.2\%$ 的巨大增益误差！**
3. 更糟的是温漂灾难：锰铜合金采样电阻本体的温度系数仅 $\pm 20\text{ ppm}/^\circ\text{C}$，而混进来的 $1.96\text{ m}\Omega$ 铜走线温度系数高达 **$+3930\text{ ppm}/^\circ\text{C}$**！电路板升温 $50^\circ\text{C}$ 时，仅铜皮就带来 $1.96 \times 0.00393 \times 50 = +0.385\text{ m}\Omega$ 的热漂（相对 $5\text{ m}\Omega$ 高达 **$+7.7\%$**）！

### 正确的四端子开尔文（4-Terminal Kelvin）PCB 焊盘引出法

```text
                   大电流主路径 (宽铜皮铺铜, 承载数安培 I_load)
   V_BUS ═══════╗┌───────────────────────────┐╔═══════► LOAD
                ║│   精密合金采样电阻本体    │║
   (禁止把 Sense║│   R_shunt (锰铜 / 镍铬)   │║
    接在粗铜上!)║└─┬───────────────────────┬─┘║
                ╚══│                       │══╝
                   │ Sense+ (细线, I≈0)    │ Sense- (细线, I≈0)
                   └────────► IN+   IN- ◄──┘
                            [ 电流检测放大器 CSA ]
```

- **核心物理原理**：放大器输入端近乎开路（电流仅微安级），从**电阻金属本体最内侧焊盘边缘（或直接采购原生 4 脚封装的开尔文电阻，如 Vishay WSLP/WSBM、Bourns CSS4J）**独立引出一对紧耦合对称细差分线 `Sense+ / Sense-`，把焊锡与大电流铜皮压降 100% 剔除在测量闭环之外！

---

## 3. 分流阻值、自发热降额与放大器失调的联合误差预算手算

采样电阻选型是一场严格的**小电流信噪比（受放大器失调 $V_{\text{OS}}$ 限制）**与**大电流热耗散（$P = I_{\max}^2 R_{\text{shunt}}$ 与压降上限）**的双向夹击求解。

**工程算例**：设计一台 $12\text{ V}$ 电池供电工业终端的高侧电流监测通道，量程 $I \in [0.10\text{ A},\; 5.00\text{ A}]$，允许最大插入压降 $\Delta V_{\max} \le 100\text{ mV}$，全量程（尤其是 $0.10\text{ A}$ 轻载时）总测量相对误差需控制在 **$< 1.5\%$**。选用 TI **INA240A2**（固定增益 $G = 50\text{ V/V}$，共模范围 $-4\text{ V}\text{ 至 }+80\text{ V}$，最大输入失调 $V_{\text{OS,max}} = 25\text{ }\mu\text{V}$，最大增益误差 $e_G = 0.20\%$，带增强 PWM 边沿抑制）接 $3.3\text{ V}$ 12 位 ADC。

1. **确定分流电阻 $R_{\text{shunt}}$ 阻值与封装降额**：
    - 受压降与 ADC 不削顶双重约束：满载 $5\text{ A}$ 下输出须 $< 3.0\text{ V} \implies V_{\text{shunt,max}} < 3.0 / 50 = 60\text{ mV} \implies R_{\text{shunt}} \le 60\text{ mV} / 5\text{ A} = 12\text{ m}\Omega$；
    - 选用标准 **$R_{\text{shunt}} = 10.0\text{ m}\Omega$**（$\pm 0.5\%$，$\mathrm{TCR} = \pm 50\text{ ppm}/^\circ\text{C}$，2512 锰铜合金封装，额定功率 $P_{\text{rated}} = 1.0\text{ W}$，板级热阻 $R_{\theta JA} \approx 60^\circ\text{C/W}$）；
    - **满载功耗与自发热温升验算**：
        $P_{\max} = 5.0^2 \times 0.010 = \mathbf{0.25\text{ W}}$（仅为 $1.0\text{ W}$ 额定的 $25\%$，留足 $4\times$ 降额余量！），自发热温升 $\Delta T_{\text{self}} = 0.25\text{ W} \times 60^\circ\text{C/W} = \mathbf{15.0^\circ\text{C}}$，自发热引起的阻值漂移仅为 $50\text{ ppm}/^\circ\text{C} \times 15^\circ\text{C} = \mathbf{0.075\%}$！
2. **核验最苛刻轻载点（$I_{\min} = 0.10\text{ A}$）的 RSS 总误差**：
    - 此时分流压降仅 $V_{\text{shunt,min}} = 0.10\text{ A} \times 10\text{ m}\Omega = 1.000\text{ mV}$（放大后送入 ADC 为 $50.0\text{ mV}$）；
    - 如果误选了廉价普通检流放大器（如 $V_{\text{OS,max}} = 500\text{ }\mu\text{V}$），仅失调一项就产生 $\frac{500\text{ }\mu\text{V}}{1000\text{ }\mu\text{V}} = \mathbf{50\%}$ 灾难误差！
    - 使用零漂移架构 INA240（$V_{\text{OS,max}} = 25\text{ }\mu\text{V}$）：
    - 失调相对误差：$e_{\text{OS}} = \frac{25\text{ }\mu\text{V}}{1000\text{ }\mu\text{V}} = 2.5\%$（若出厂空载校零扣除初始 $V_{\text{OS}}$，仅剩温漂 $0.25\text{ }\mu\text{V}/^\circ\text{C} \times 40^\circ\text{C} = 10\text{ }\mu\text{V} \implies \mathbf{1.0\%}$）；
    - 叠加电阻初始容差 $0.5\%$、自热温漂 $0.075\%$、放大器增益误差 $0.20\%$：

        $$
        e_{\text{RSS,0.1A}} = \sqrt{1.0^2 + 0.5^2 + 0.075^2 + 0.20^2}\% = \mathbf{1.14\%} < 1.5\% \quad (\text{满载 } 5\text{ A 处误差更低至 } \mathbf{0.55\%}!)
        $$

---

## 4. 宽动态范围（$\mu\text{A}$ 休眠到 $500\text{ mA}$ 射频突发）与特殊失效边界

1. **物联网节点跨越 $10^5 : 1$ 电流动态范围的测量困境**：一颗 NB-IoT 或 Wi-Fi 节点深度休眠时电流仅 **$5\text{ }\mu\text{A}$**，射频发射瞬间蹿升至 **$500\text{ mA}$**（跨越 $100{,}000 : 1$）。若用单一 $0.1\text{ }\Omega$ 电阻，$5\text{ }\mu\text{A}$ 压降仅 $0.5\text{ }\mu\text{V}$ 彻底淹没在底噪里；若换 $10\text{ }\Omega$ 电阻，$500\text{ mA}$ 瞬间产生 $5.0\text{ V}$ 压降直接把 $3.3\text{ V}$ 系统拉断电重启！
    - **工程解法**：① 测试仪表（如 Otii Arc / Nordic PPK2）采用**高速自动多量程分流开关（低阻主支路 MOSFET 与高阻微安支路毫秒/微秒级无断电并联切换）**；② 板上内建电量计若需覆盖宽范围，可选用集成 20 位 $\Sigma\Delta$ ADC 的超低失调数字功率监控器（如 TI **INA228 / INA229**，输入失调仅 $\pm 1\text{ }\mu\text{V}$、20 位有效分辨率）或在高阻支路上并联低压降肖特基钳位二极管（大电流自动旁路防系统欠压，仅在休眠小电流期进入线性精密测量区）。
2. **在 INA 输入端乱加大串联 RC 滤波电阻破坏增益精度与 CMRR**：多数内置增益电阻网络的专用电流检测放大器（如 INA180 / INA240）内部输入电阻仅为 $10\text{–}50\text{ k}\Omega$！如果在 `IN+ / IN-` 引脚前为了滤除高频噪声盲目串联了两颗 $1\text{ k}\Omega$ 滤波电阻，它们会直接与芯片内部输入电阻分压，引入高达 **$5\%\text{–}10\%$ 的额外增益衰减与共模抑制比恶化**！查阅数据手册规范：CSA 前端滤波串联电阻严禁超过 **$10\text{ }\Omega$**（通常取 $1\text{–}10\text{ }\Omega$ + 跨接 $10\text{–}100\text{ nF}$ 差分电容）。
3. **无刷电机在线相电流（In-Line Phase Current）的高速 PWM 共模阶跃**：电机逆变桥相线电位在 $0\text{ V}$ 与 $48\text{ V}$ 之间以 $10\text{ V/ns}$ 的极速边沿每 $50\text{ }\mu\text{s}$ 剧烈翻转。普通高侧检流芯片（如 INA219）的高频 CMRR 在 $100\text{ kHz}$ 以上暴跌，输出端会被打出一大片持续数微秒的尖峰毛刺导致 FOC 失控——此类场景**必须选用带增强型 PWM 抑制架构的专用芯片**（如 TI **INA240 / INA241** 或 ADI **AD8418A**）。

---

## 参考文献

1. Texas Instruments. (2021). *SBOA298 / SLYY154: Current Sensing in Power Delivery Systems & Getting Started with Current Sense Amplifiers*.
2. Texas Instruments. (2022). *INA240 –4-V to 80-V, Bidirectional, Ultra-Precise Current Sense Amplifier with Enhanced PWM Rejection Datasheet* (SBOS662) & *INA228 85-V, 20-Bit Ultra-Precise Power Monitor Datasheet*.
3. Vishay Dale. (2020). *Application Note: Current Sensing with Surface-Mount Power Metal Strip Resistors (4-Terminal Kelvin Layout Guidelines)*.
4. Analog Devices. (2018). *AN-1054 / MT-068: High-Side Current Sensing Techniques and Difference Amplifiers*.
