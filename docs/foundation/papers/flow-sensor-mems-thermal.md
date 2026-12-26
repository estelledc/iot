---
schema_version: '1.0'
id: flow-sensor-mems-thermal
title: MEMS 热式流量传感器微结构与响应特性
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - mems-sensors-survey
  - electromagnetic-flowmeter-sensor
tags:
  - MEMS
  - 热式流量
  - 量热式
  - 热电堆
  - 微流控
  - 风速传感
  - CMOS-MEMS
---
# MEMS 热式流量传感器微结构与响应特性

在医用无创呼吸机吸气流速反馈、半导体光刻洁净室质量流量控制器（MFC）、燃气智能表计以及楼宇 HVAC 过滤器压差监测中，被测气体在极低流速段（流速 $< 0.1\text{ m/s}$、微压差 $< 1\text{ Pa}$）产生的动压 $\Delta P = \frac{1}{2}\rho v^2$ 往往只有毫帕级——传统皮托管或机械压阻膜片在此区间早已被零点温漂和机械迟滞彻底淹没。

**MEMS 热式流量传感器（MEMS Thermal Flow Sensor）** 完全抛弃可动机械叶轮或形变弹簧膜，直接在厚度仅 **$0.5\sim 1.5\,\mu\text{m}$ 的悬空氮化硅/氧化硅（$\text{Si}_3\text{N}_4/\text{SiO}_2$）绝热微桥膜**上集成微瓦～毫瓦级微型加热电阻与对称多晶硅热电堆[1][2]。流体哪怕以微米每秒的速度掠过微膜，也会打破微桥上下游原本严格对称的温度场；通过测量上下游微开尔文（$\text{mK}$）级温差或恒温维持功率，即可在跨 $3\sim 4$ 个数量级的动态范围内实现毫秒级响应的质量流量检测。

---

## 1. 为什么必须掏空硅衬底？微悬膜热传导物理账本

单晶硅（Si）是极佳的热导体，室温热导率高达 **$k_{\text{Si}} \approx 148\text{ W/(m}\cdot\text{K)}$**，而空气的热导率仅为 **$k_{\text{air}} \approx 0.026\text{ W/(m}\cdot\text{K)}$**（相差 $5,690$ 倍！）。如果直接把微型加热器和测温电阻做在实心硅片表面，加热器发出的热量 $99.9\%$ 以上会瞬间顺着硅衬底横向漏走，微弱气流带走的那一点对流热量根本无法在上下游拉开可测温差。

因此，所有高性能 CMOS-MEMS 热式流量芯片（如 Sensirion CMOSens 系列 SDP810 / SFM3000[4][5]）都必须通过背腔各向异性湿法腐蚀（KOH / TMAH）或深反应离子刻蚀（DRIE）**把加热区下方的单晶硅彻底掏空**，只留下一层厚度 $t_m \approx 1.0\,\mu\text{m}$ 的低应力 $\text{Si}_3\text{N}_4/\text{SiO}_2$ 复合介质悬膜（等效热导率仅 $k_m \approx 2.2\sim 3.5\text{ W/(m}\cdot\text{K)}$）：

```text
          流体流动方向 v ─────────►   (边界层对流把对称温度钟形曲线吹向下游)
                     _.-"""-._            _.-"""-._
       无流对称 T(x): /         \   有流:   /          `--._
   ─────────────────┼───────────┼─────────┼─────────────────
   [上游热电堆 T_up]  [中央微加热器 R_h]  [下游热电堆 T_down]  ◄── 1.0 μm 悬空 Si3N4/SiO2 薄膜
   ═══════╗                                         ╔═══════
   单晶硅 ║         背腔蚀刻空气绝热空腔            ║ 单晶硅衬底 (T_amb 恒温热沉)
   ═══════╝                                         ╚═══════
```

这一微结构同时带来两大物理红利：
1. **毫瓦级功耗产生数十度局部温升**：悬膜热导降到 $10^{-4}\text{ W/K}$ 量级，仅需 $2\sim 5\text{ mW}$ 电功率即可让中央微加热器相对硅衬底升温 $\Delta T_h = 20\sim 60\text{ K}$；
2. **亚毫秒～毫秒级热响应常数**：悬膜受热区质量不足 $10^{-10}\text{ kg}$，热容 $C_{\text{th}}$ 极小，热时间常数 $\tau_{\text{th}} = R_{\text{th}} C_{\text{th}}$ 缩短至 **$0.5\sim 3\text{ ms}$**（传统绕线热式质量流量计不锈钢毛细管响应需 $500\sim 2000\text{ ms}$），足以实时追踪呼吸机患者的每一次吸气触发波形。

---

## 2. 三种工作模式的控制方程与响应曲线反转机理

按热信号激励与拾取方式，MEMS 热式流量传感器分为三大路线[1][2]：

| 工作模式 | 物理观测量 | 核心控制方程 | 方向辨识能力 | 优势与最主要局限 |
|---|---|---|---|---|
| **热膜风速式（Anemometric，恒温 CTA / 恒功率 CPA）** | 维持加热器恒定过温 $\Delta T_h$ 所需的电功率 $P_h$ | 金氏定律（King's Law）[3]：$P_h = \Delta T_h \bigl(A + B (\rho v)^n\bigr)$，$n \approx 0.5$ | 无（正反向流均冷却加热器，取绝对值） | 高流速区不反转、量程极宽；零点有静态基线散热 $A\Delta T_h$，微流速零漂大 |
| **量热式（Calorimetric，上下游差分测温）** | 距加热器对称距离 $\pm L$ 处的温差 $\Delta T = T_{\text{down}} - T_{\text{up}}$ | 低流速线性：$\Delta T \propto \Delta T_h \cdot \text{Pe}$；高流速饱和后**下降反转** | **原生支持正反向流**（$\Delta T$ 正负号即方向） | $v=0$ 时几何对称保证 $\Delta T \equiv 0$，配合无源热电堆实现零偏置超微流量检测；高流速会饱和回落 |
| **热飞行时间式（Thermal ToF）** | 注入窄热脉冲到达下游距离 $L$ 探头的渡越时间 $t_{\text{peak}}$ | $v \approx \frac{L}{t_{\text{peak}}}$（修正热扩散展宽后） | 支持 | 理论上弱化流体比热/热导依赖；低流速下热脉冲被热扩散抹平导致信噪比崩溃 |

### 2.1 量热式传感器的佩克莱数（Péclet Number）与“倒 U 型翻转”方程

在高度为 $d$ 的层流微流道中，流体密度为 $\rho$、定压比热容为 $c_p$、热导率为 $k_f$、平均流速为 $v$。定义衡量**对流输运热量与分子热传导之比**的无量纲佩克莱数（Péclet Number）：

$$\text{Pe} = \frac{\rho c_p v L}{k_f} = \frac{v L}{\alpha_f}$$

式中 $L$ 为加热器中心到上下游测温结的距离，$\alpha_f = \frac{k_f}{\rho c_p}$ 为流体热扩散率。由一维对流-导热能量微分方程 $k_{\text{eff}}\frac{d^2 T}{dx^2} - \rho c_p v \frac{dT}{dx} - G_{\text{loss}}(T - T_0) = 0$ 求解上下游对称点 $x = \pm L$ 的温差解析形式（Nguyen 1997[1]）：

$$\Delta T(v) = T(+L) - T(-L) = \Delta T_h(v) \left[\exp\bigl((\xi - \sqrt{\xi^2 + \gamma^2})L\bigr) - \exp\bigl((-\xi - \sqrt{\xi^2 + \gamma^2})L\bigr)\right]$$

式中 $\xi = \frac{\rho c_p v}{2 k_{\text{eff}}}$，$\gamma^2 = \frac{G_{\text{loss}}}{k_{\text{eff}}}$：
1. **微流速线性区（$\text{Pe} \ll 1$）**：泰勒展开一阶项给出 $\Delta T \approx C_{\text{geom}} \Delta T_h \cdot \frac{\rho c_p L}{k_{\text{eff}}} v = K_s (\rho v) c_p$。注意：**输出信号直接正比于质量通量 $\dot{m}'' = \rho v$ 与气体定压比热容 $c_p$ 的乘积**，无需外加绝对压力计做理想气体密度修正即可直接测出标准状态体积流量（sccm / slm）！
2. **高流速饱和与翻转失真区（$\text{Pe} \gg 1$，量热式致命陷阱！）**：在恒功率或限功率加热下，当流速过大时，强迫对流把加热器本身迅速吹凉（$\Delta T_h(v) \propto v^{-0.5}$ 急剧跌落），导致下游绝对温度反而随流速继续增大而**单调下降**！也就是说，**同一个温差读数 $\Delta T$ 会在低流速段和超高流速段对应两个完全不同的流量值（双值模糊）**。工业芯片（如 SFM3000）必须在高流速区无缝切换到“加热器总散热功率（金氏定律模式）”联合解算以消除双值死区。

### 2.2 多晶硅热电堆零偏置读出

若用两个铂电阻/多晶硅热敏电阻搭惠斯通电桥测 $T_{\text{down}} - T_{\text{up}}$，电阻光刻 $0.1\%$ 的失配就会带来等效数开尔文的零点假流量。CMOSens 架构直接采用 **$N$ 对串联的多晶硅/铝（p-PolySi / Al）塞贝克热电堆（Thermopile）**：热端置于悬膜上下游对称测点，冷端锚定在同一块高导热硅衬底上，两路热电堆反向串联直接输出净温差电动势：

$$V_{\text{sig}} = N \cdot \alpha_{\text{Seebeck}} \cdot (T_{\text{down}} - T_{\text{up}})$$

由于热电堆是无源发电元件（无需注入激励电流），在零流量 $\Delta T = 0$ 时不产生自热，也没有电阻运放电桥的 $1/f$ 电流噪声，零点长期稳定性达到亚微伏级。

---

## 3. 最小可跟算例：CMOSens 微流量热电堆输出、旁路压差衰减与换气误差手算

考虑一颗用于呼吸机/暖通微压差旁路测量的 CMOS-MEMS 热式流量芯片（参考 Sensirion SDP810-500Pa[4] 内部热式微流道参数）：
- 上下游各布置 $N = 24$ 对多晶硅-金属热电偶，单对塞贝克系数 $\alpha_S = 175\,\mu\text{V/K}$；
- 微加热器维持恒定膜温升 $\Delta T_h = 35.0\text{ K}$（加热功耗 $3.6\text{ mW}$），特征间距 $L = 180\,\mu\text{m}$；
- 芯片内部集成高气阻层流旁路微通道（气动阻力 $R_{\text{chip}} = 1.20 \times 10^8\text{ Pa}\cdot\text{s/m}^3$）：外部差压 $\Delta P_{\text{ext}}$ 驱动极微量气体穿过芯片内部形成质量流量并由量热微桥读出。

### 3.1 第一步：微压差下的热电堆电压与 16-bit $\Sigma\text{-}\Delta$ ADC 分辨率

1. **热电堆灵敏度系数**：

    $$S_{\text{tp}} = N \cdot \alpha_S = 24 \times 175\,\mu\text{V/K} = \mathbf{4.20\text{ mV/K}}$$

2. **在 $\Delta P = 1.00\text{ Pa}$ 超微压差（传统压阻传感器完全无法分辨的微风）下**：
    穿过芯片的体积流量为 $Q = \frac{\Delta P}{R_{\text{chip}}} = \frac{1.00}{1.20\times 10^8} = 8.33 \times 10^{-9}\text{ m}^3/\text{s} = \mathbf{0.50\text{ mL/min}}$。设微流道截面积 $A_c = 0.20\text{ mm} \times 0.50\text{ mm} = 1.0 \times 10^{-7}\text{ m}^2$，平均流速 $v = \frac{Q}{A_c} = \mathbf{0.0833\text{ m/s}}$。
    查 $20^\circ\text{C}$ 干燥空气物性：$\rho = 1.204\text{ kg/m}^3$，$c_p = 1005\text{ J/(kg}\cdot\text{K)}$，$k_{\text{air}} = 0.0257\text{ W/(m}\cdot\text{K)}$，热扩散率 $\alpha_f = \frac{0.0257}{1.204 \times 1005} = 2.124 \times 10^{-5}\text{ m}^2/\text{s}$。计算佩克莱数：

    $$\text{Pe} = \frac{v L}{\alpha_f} = \frac{0.0833 \times 1.80\times 10^{-4}}{2.124 \times 10^{-5}} = \mathbf{0.706}$$

    处于高灵敏度准线性区，实测上下游温差约 $\Delta T \approx 0.18\text{ K}$，热电堆直接输出开路差分电压：

    $$V_{\text{sig}}(1\text{ Pa}) = 4.20\text{ mV/K} \times 0.18\text{ K} = \mathbf{756\,\mu\text{V}}$$

    经片上斩波可编程增益放大器（PGA，$G = 64$）放大至 $48.38\text{ mV}$ 送入 $16\text{-bit}$ $\Sigma\text{-}\Delta$ ADC（满量程 $\pm 1.2\text{ V}$，$1\text{ LSB} = 36.6\,\mu\text{V}$），仅 $1\text{ Pa}$ 压差就拥有 **$1,321\text{ LSB}$** 的充裕数字余量，轻松实现 **$0.01\text{ Pa}$** 级起始分辨率[4]！

### 3.2 第二步：外部引压软管气阻分压误差手算（贯穿式流量计必踩的坑！）

因为热式微差压传感器实际上是**靠微量气体真正流过芯片内部（Through-flow）**来测压差的（这一点与零流量的死腔硅压阻膜片截然不同！），外部连接软管的沿程泊肃叶（Hagen-Poiseuille）流阻 $R_{\text{hose}} = \frac{128 \mu L_{\text{hose}}}{\pi D_{\text{hose}}^4}$ 会与芯片内阻 $R_{\text{chip}}$ 形成**气动分压器**！

假设工程师为了方便布线，用了总长 $L_{\text{hose}} = 2.0\text{ m}$、内径仅 $D_{\text{hose}} = 2.0\text{ mm}$ 的细硅胶管连接取压口（空气动力黏度 $\mu = 1.82 \times 10^{-5}\text{ Pa}\cdot\text{s}$）：

$$R_{\text{hose}} = \frac{128 \times 1.82\times 10^{-5} \times 2.0}{\pi \times (2.0\times 10^{-3})^4} = \frac{4.659 \times 10^{-3}}{5.027 \times 10^{-11}} = \mathbf{9.27 \times 10^7\text{ Pa}\cdot\text{s/m}^3}$$

芯片实际分到的压差仅为真实压差的：

$$\frac{\Delta P_{\text{measured}}}{\Delta P_{\text{true}}} = \frac{R_{\text{chip}}}{R_{\text{chip}} + R_{\text{hose}}} = \frac{1.20 \times 10^8}{1.20 \times 10^8 + 0.927 \times 10^8} = \mathbf{56.4\%\quad(\text{直接凭空偏低 }-43.6\%\text{！})}$$

若将引压管内径换为 $D_{\text{hose}} = 4.0\text{ mm}$（$D^4$ 放大 $16$ 倍），管阻骤降至 $5.79 \times 10^6\text{ Pa}\cdot\text{s/m}^3$，压差衰减缩减至 $-4.6\%$，再代入固件软管长度补偿公式 $\Delta P_{\text{true}} = \Delta P_{\text{measured}}\left(1 + \frac{R_{\text{hose}}}{R_{\text{chip}}}\right)$ 即可完全修正[4]。

### 3.3 第三步：气体组分切换引起的读数剧变算例

在医用呼吸机或半导体气路中，用氮气/空气标定的量热式流量计，若不切换校准曲线就直接通入纯二氧化碳（$\text{CO}_2$，$20^\circ\text{C}$ 下 $\rho_{\text{CO}_2} = 1.839\text{ kg/m}^3$，$c_{p,\text{CO}_2} = 846\text{ J/(kg}\cdot\text{K)}$，$k_{\text{CO}_2} = 0.0163\text{ W/(m}\cdot\text{K)}$）：
单位体积热容乘积除以有效导热改变使表观灵敏度因子 $\frac{(\rho c_p / k)_{\text{CO}_2}}{(\rho c_p / k)_{\text{air}}} \approx \frac{1.839\times 846 / 0.0163}{1.204\times 1005 / 0.0257} = \frac{95,447}{47,082} \approx \mathbf{2.03}$！在完全相同的真实体积流速下，传感器在纯 $\text{CO}_2$ 中在低流速段的原始热信号高达空气的 **$1.5\sim 2.0$ 倍**（高流速段又因拐点提前而严重非线性弯曲）。呼吸机混氧（$21\%\sim 100\%\ \text{O}_2$）或氦氧混合气治疗时，**固件必须实时读取氧浓度百分比 $\text{FiO}_2$ 对流量查表曲线做二维双线性插值**。

---

## 4. 失效边界与工程代价

1. **气体物性（$\rho c_p, k_f$）强耦合导致的未知混合气失准**：热式流量计本质上测的是“流体搬运热量的速率”而非纯几何流速。在沼气（$\text{CH}_4/\text{CO}_2$ 比例随季节剧烈波动）或成分未知的工业尾气管道中，若无配套热导/红外组分传感器实时补偿比热与导热系数，热式流量计读数会出现 $15\%\sim 50\%$ 的系统性漂移。
2. **冷凝水珠与亚微米油雾污染烧穿/热短路 $1\,\mu\text{m}$ 悬膜**：一旦气流中夹带液态冷凝水滴撞上 $1\,\mu\text{m}$ 厚的氮化硅悬膜，水的热导率（$0.60\text{ W/(m}\cdot\text{K)}$）是空气的 $23$ 倍且汽化潜热巨大，不仅瞬间让恒温环路功率饱和报满量程假峰值，水滴蒸发留下的水垢/尘埃更会在上下游形成永久不对称热桥，造成不可逆零点漂移，甚至因毛细表面张力直接拉裂微米薄膜。入口前端必须配备疏水烧结滤芯或上游露点除湿。
3. **管道湍流旋涡与弯头安装直管段敏感**：主管道内的 $90^\circ$ 弯头或半开阀门会在下游产生非对称二次涡流，导致进入微流道的速度剖面畸变并激发高频脉动噪声。主管道式热式流量计（如 SFM3000）必须在入口紧贴安装蜂窝状层流整流网（Flow Conditioner），并保证上游至少 $10 D$、下游 $5 D$ 直管段[5]。
4. **加热功耗对纽扣电池节点的约束**：尽管 MEMS 悬膜已将加热功耗从传统金属热线的数百毫瓦降至 $3\sim 6\text{ mW}$，但若 $24$ 小时常开仍需 $1\sim 2\text{ mA}$ 连续电流。电池供电智能水气表须采用脉冲占空比采样（如每秒上电稳定 $5\text{ ms}$ 采样后断电休眠，平均电流压至 $10\,\mu\text{A}$ 量级）。

## 参考文献

[1] N.-T. Nguyen, "Micromachined flow sensors—a review," *Flow Measurement and Instrumentation*, vol. 8, no. 1, pp. 7–16, 1997.
[2] J. T. W. Kuo, L. Yu, and E. Meng, "Micromachined Thermal Flow Sensors—A Review," *Micromachines*, vol. 3, no. 3, pp. 550–573, 2012.
[3] L. V. King, "On the convection of heat from small cylinders in a stream of fluid: Determination of the convection constants of small platinum wires with applications to hot-wire anemometry," *Philosophical Transactions of the Royal Society A*, vol. 214, no. 509–522, pp. 373–432, 1914.
[4] Sensirion AG, *SDP800 Series: Digital and Analog Differential Pressure Sensor Datasheet* and *Application Note: Differential Pressure Sensors — Hose Length Compensation*, 2021.
[5] Sensirion AG, *SFM3000: Low Pressure Drop Digital Flow Meter for Medical and Industrial Applications Datasheet*, 2020.
