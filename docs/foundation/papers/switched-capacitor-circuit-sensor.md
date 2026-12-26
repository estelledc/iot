---
schema_version: '1.0'
id: switched-capacitor-circuit-sensor
title: 开关电容电路在传感器接口中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - sigma-delta-modulator-sensor-readout
  - capacitive-touch-sensor-design
tags:
  - 开关电容
  - CDC
  - 相关双采样
  - MEMS读出
  - 模拟IC
  - 传感器接口
  - 噪声
---
# 开关电容电路在传感器接口中的应用

在 MEMS 电容式气压计、加速度计、高分子湿度计以及精密电桥读出 ASIC（专用集成电路）内部，传感器输出的原始物理变化量往往只有飞法（$1\text{ fF} = 10^{-15}\text{ F}$）甚至阿法（$1\text{ aF} = 10^{-18}\text{ F}$）量级的微电容偏移，或者叠加强烈 $1/f$ 闪烁噪声与毫伏级失调的微弱直流电压。

如果试图用标准 CMOS 工艺在硅片上制造传统的连续时间 RC 运放滤波器来处理这类极低频信号，会立刻撞上两堵物理高墙：① 截止频率 $10\text{ Hz}$、电容 $10\text{ pF}$ 所需的物理多晶硅电阻高达 $R = \frac{1}{2\pi f_c C} \approx 1.6\text{ G}\Omega$，不仅芯片面积大到无法制造，而且片上电阻绝对值工艺偏差高达 $\pm 20\%$、温度漂移达 $1000\sim 2000\text{ ppm/}^\circ\text{C}$；② 连续时间 CMOS 运放的输入失调电压（$1\sim 10\text{ mV}$）会直接淹没微伏级传感器信号。**开关电容（Switched-Capacitor, SC）电路**用两相不交叠时钟驱动的电荷包转移替代连续电阻电流，将电路增益与时间常数锚定在光刻精度极高的**片上电容面积比（失配 $<0.05\%$，温漂 $<25\text{ ppm/}^\circ\text{C}$）**与晶振频率上，并顺带通过**相关双采样（CDS）**一举消除了运放失调与 $1/f$ 噪声。

---

## 1. 离散电荷转移与寄生不敏感开关电容积分器

### 1.1 两相不交叠时钟与等效电阻原理

考虑一个电容 $C_S$ 通过两个由**两相不交叠时钟（Two-Phase Non-Overlapping Clocks，$\phi_1$ 与 $\phi_2$）**控制的 MOS 开关交替连接在节点 $V_1$ 与节点 $V_2$ 之间。所谓“不交叠”，是指 $\phi_1$ 关断与 $\phi_2$ 导通之间必须留出数纳秒的死区时间 $t_{\text{dead}}$（先断后通 Break-Before-Make），防止 $V_1$ 与 $V_2$ 发生瞬间直通电荷泄漏。

```
          φ1         φ2               时钟波形:
          │          │                φ1: ──┐    ┌────┐    ┌──
V1 o──[ S1 ]──┬──[ S2 ]──o V2               └────┘    └────┘
              │                       φ2: ────┐  ┌──────┐  ┌── (严格保证 φ1·φ2 = 0)
            ══╧══ C_S                         └──┘      └──┘
            ══╤══                        |<─ 死区 t_dead ─>|
              │
             GND
```

在一个完整的时钟周期 $T_{\text{clk}} = 1 / f_{\text{clk}}$ 内：
1. **采样相（$\phi_1 = 1, \phi_2 = 0$）**：$S_1$ 闭合，$C_S$ 被充电至 $V_1$，极板储存电荷 $Q_1 = C_S V_1$；
2. **转移相（$\phi_1 = 0, \phi_2 = 1$）**：$S_1$ 断开、$S_2$ 闭合，$C_S$ 极板电压变为 $V_2$，剩余电荷 $Q_2 = C_S V_2$，净流入节点 $V_2$ 的电荷包为 $\Delta Q = Q_1 - Q_2 = C_S (V_1 - V_2)$。

在远低于时钟频率 $f_{\text{clk}}$ 的基带信号带宽内，每秒钟从 $V_1$ 搬运到 $V_2$ 的平均电荷流（即等效平均电流 $\bar{I}$）为：

$$
\bar{I} = \frac{\Delta Q}{T_{\text{clk}}} = f_{\text{clk}} C_S (V_1 - V_2) \implies R_{\text{eq}} = \frac{V_1 - V_2}{\bar{I}} = \frac{1}{f_{\text{clk}} C_S}
$$

仅用一颗面积约 $20\,\mu\text{m} \times 20\,\mu\text{m}$ 的 $C_S = 0.5\text{ pF}$ 金属-绝缘体-金属（MIM）电容，配合 $f_{\text{clk}} = 100\text{ kHz}$ 的时钟，就能在硅片上合成出 **$R_{\text{eq}} = 20\text{ M}\Omega$** 的精密高阻！

### 1.2 寄生电容不敏感（Stray-Insensitive）SC 积分器

早期图中的并联接地型开关电容有一个致命缺陷：$C_S$ 顶板对硅衬底不可避免存在占本征电容 $1\%\sim 10\%$ 的非线性结寄生电容 $C_p$，它会跟随 $C_S$ 一起充放电，彻底毁掉电容比精度。现代传感器读出芯片一律采用 **Martin-Sedra 四开关寄生不敏感积分器**：

```
             φ1                  φ1
        ┌──[ S1 ]──┐        ┌──[ S3 ]──┐
V_in o──┤          ├───||───┼──────────┼───┬────||────┐
        │    ┌─────┘   C_1  │          │   │    C_2   │
        │  [ S2 ]         [ S4 ]       │   │   ┌───┐  │
        │    │ φ2           │ φ2       └───┴───┤ - │  │
       GND  GND            GND                 │Op ├──┴──o V_out
                                         GND ──┤ + │
                                               └───┘
```

仔细追踪 $C_1$ 两端对地寄生电容 $C_{p,\text{left}}$ 与 $C_{p,\text{right}}$ 的命运：
- **左端寄生 $C_{p,\text{left}}$**：在 $\phi_1$ 被低阻电压源 $V_{\text{in}}$ 充电，在 $\phi_2$ 被 $S_2$ 直接泄放到 `GND`，其电荷完全不流入运放节点；
- **右端寄生 $C_{p,\text{right}}$**：在 $\phi_1$ 被 $S_3$ 接地（$0\text{ V}$），在 $\phi_2$ 通过 $S_4$ 连接到理想运放的反相**虚地端（Virtual Ground，电位同样恒为 $0\text{ V}$）**！两端始终无压差，$C_{p,\text{right}}$ 转移的净电荷严格为零。

由此得到完全不受衬底寄生干扰的精确离散时间 $z$ 域传递函数：

$$
V_{\text{out}}[n] = V_{\text{out}}[n-1] + \frac{C_1}{C_2} V_{\text{in}}[n-1] \implies H(z) = \frac{C_1}{C_2} \frac{z^{-1}}{1 - z^{-1}}
$$

积分增益严格等于光刻几何面积比 $C_1 / C_2$，而且只要按比例调节主时钟 $f_{\text{clk}}$，就能通过软件寄存器无级缩放滤波器带宽。

---

## 2. 电荷平衡电容-数字转换器（CDC）与相关双采样（CDS）

### 2.1 直接读取微电容变化：$\Sigma\Delta$ 电荷平衡 CDC

对于 MEMS 差分电容传感器（如电容气压计或加速度计，受外力时 $C_{S1} = C_0 + \Delta C$，$C_{S2} = C_0 - \Delta C$），无需先转成模拟连续电压再进外部 ADC，而是直接把传感器电容本身放进 **$\Sigma\Delta$ 调制器的第一级开关电容电荷平衡环路**（典型商用芯片如 ADI AD7745 / AD7746，满量程 $\pm 4\text{ pF}$，有效分辨率高达 $4\text{ aF}$）：

1. 在每个调制周期 $T_s$ 内，前端用正负激励方波 $\pm V_{\text{exc}}$ 驱动差分传感电容对，向运放虚地注入信号电荷包 $\Delta Q_{\text{sens}} = (C_{S1} - C_{S2}) V_{\text{exc}} = 2 \Delta C \cdot V_{\text{exc}}$；
2. 环路尾部的 1-bit 比较器输出数字比特流 $d[n] \in \{+1, -1\}$，控制片上精密参考电容 $C_{\text{ref}}$ 向同一积分节点回抽反向平衡电荷包 $\Delta Q_{\text{fb}} = d[n] \cdot C_{\text{ref}} V_{\text{exc}}$；
3. 由于积分器强迫长时间平均净注入电荷为零（电荷守恒 $\overline{\Delta Q_{\text{sens}}} = \overline{\Delta Q_{\text{fb}}}$），经后端 $\text{sinc}^3$ 数字抽取滤波器求出的比特流平均值 $\mu_d \in [-1, +1]$ 直接给出无温漂电容比：

$$
\mu_d = \frac{1}{M} \sum_{n=1}^{M} d[n] = \frac{C_{S1} - C_{S2}}{C_{\text{ref}}} = \frac{2 \Delta C}{C_{\text{ref}}}
$$

注意激励电压 $V_{\text{exc}}$ 在分子分母中被**完全约掉**！这意味着即使电池供电电压存在微弱低频纹波，也不会转化为电容读数的比例误差（极高的比率测量抗扰度）。

### 2.2 相关双采样（CDS）消除运放失调与 $1/f$ 闪烁噪声

CMOS 晶体管栅氧界面缺陷引起的 $1/f$ 闪烁噪声在拐点频率（Corner Frequency，常达 $10\sim 100\text{ kHz}$）以下功率谱密度随频率成反比飙升，加上毫伏级的运放输入失调电压 $V_{\text{os}}$，会严重恶化直流传感精度。

**相关双采样（Correlated Double Sampling, CDS）**利用失调与低频 $1/f$ 噪声在半个微秒级时钟周期内“几乎来不及变化（高度时间自相关）”的特性，分两步相减：
- **自归零相（$\phi_1$，Auto-Zero）**：断开传感器信号，将运放输入短接至共模基准，把此刻运放的瞬时失调加低频噪声 $e_{\text{err}}(t_1) = V_{\text{os}} + v_{1/f}(t_1) + v_{\text{th}}(t_1)$ 采样冻结在一颗串联调零电容 $C_{\text{AZ}}$ 上；
- **放大相（$\phi_2$）**：接入传感器微弱信号 $V_{\text{sig}}$，同时串联减去 $C_{\text{AZ}}$ 上的冻结误差，净等效输入误差变为两次相邻时刻的差分：

$$
e_{\text{CDS}} = e_{\text{err}}(t_1 + \frac{T_s}{2}) - e_{\text{err}}(t_1) \implies S_{\text{err,CDS}}(f) = S_{\text{err}}(f) \cdot 4 \sin^2\left( \frac{\pi f}{2 f_s} \right)
$$

当频率 $f \to 0$ 时，噪声传递因子 $4\sin^2(\pi f / 2 f_s) \approx (\pi f / f_s)^2 \to 0$：直流失调 $V_{\text{os}}$ 被彻底归零，斜率为 $1/f$ 的低频闪烁噪声被压制为随频率下降的残余量！但公式也揭示了 CDS 的**真实物理代价**：对于不相关的宽带白噪声（热噪声），两次独立采样的方差直接相加，带内等效白噪声基底功率会翻倍（恶化 $+3\text{ dB}$），并折叠混叠高频宽带噪声。

---

## 3. 两大硬件极限：$k_B T / C$ 采样热噪声与沟道电荷注入

### 3.1 $k_B T / C$ 热噪声底限

导通态的 MOS 开关具有沟道热噪声电阻 $R_{\text{on}}$（噪声功率谱密度 $4 k_B T R_{\text{on}}$）。虽然减小 $R_{\text{on}}$ 能降低单位带宽噪声密度，但同时会同比例展宽 $R_{\text{on}} C_S$ 低通滤波器的噪声等效带宽 $\text{ENBW} = \frac{1}{4 R_{\text{on}} C_S}$！两者在积分至无穷大频率时 $R_{\text{on}}$ 恰好完全抵消，开关断开瞬间冻结在电容 $C_S$ 上的总均方根热噪声电压仅取决于玻尔兹曼常数 $k_B = 1.3806\times 10^{-23}\text{ J/K}$、绝对温度 $T$ 与电容值 $C_S$：

$$
v_{n,\text{rms}} = \sqrt{\frac{k_B T}{C_S}}, \qquad q_{n,\text{rms}} = C_S v_{n,\text{rms}} = \sqrt{k_B T C_S}
$$

而且在完整的一次“$\phi_1$ 充电 + $\phi_2$ 转移”两相开关电容周期内，两相开关各引入一次独立的 $k_B T / C_S$ 随机热起伏，总折算输入采样噪声能量为 **$\frac{2 k_B T}{C_S}$**。

### 3.2 沟道电荷注入与“底板提前关断采样（Bottom-Plate Sampling）”

当一颗栅宽 $W$、栅长 $L$ 的 NMOS 采样开关处于导通态时，其反型层沟道内驻留着可动电子电荷：

$$
Q_{\text{ch}} = -W L C_{\text{ox}} \left( V_{\text{DD}} - V_{\text{in}} - V_{\text{th}} \right)
$$

当栅极时钟从 $V_{\text{DD}}$ 跳变为 $0\text{ V}$ 关断开关的瞬间，沟道消失，这团电荷向源漏两侧挤出；若有一半挤入采样电容 $C_S$，就会叠加一个错误台阶电压 $\Delta V_{\text{inj}} = \frac{Q_{\text{ch}}}{2 C_S}$。更致命的是，上式中 $Q_{\text{ch}}$ **包含输入信号 $V_{\text{in}}$（以及随 $V_{\text{in}}$ 非线性变化的体效应阈值 $V_{\text{th}}(V_{\text{in}})$）**，因此这种注入不是简单的固定偏移，而是无法通过后级校准完全扣除的**偶次/奇次谐波非线性失真**！

```
【底板提前关断采样时序技巧 (Bottom-Plate Sampling)】

          φ1 (稍晚关断)               φ1d (提前 Δt≈1ns 率先关断!)
V_in o────[ S_in ]─────┬──────||──────┬────[ S_gnd ]────o GND (固定 0V 电位)
                     顶板     C_S    底板
```

**硬件根治方案**：在靠近固定 `GND`（或运放虚地）的电容底板侧使用提前约 $0.5\sim 1\text{ ns}$ 下降的早关时钟 $\phi_{1d}$ 控制开关 $S_{\text{gnd}}$：
1. 当 $\phi_{1d}$ 率先关断 $S_{\text{gnd}}$ 时，由于 $S_{\text{gnd}}$ 两端直流电位严格固定为 **`GND`（$0\text{ V}$，与输入信号 $V_{\text{in}}$ 完全无关！）**，它注入底板的电荷是一个绝对恒定的直流常数，在全差分电路中左右两路完全抵消；
2. 紧接着 $1\text{ ns}$ 后，当输入侧开关 $S_{\text{in}}$ 关断时，由于电容 $C_S$ 的底板早已悬空开路（高阻态），根据基尔霍夫电流定律，没有任何回路能让 $S_{\text{in}}$ 的信号相关沟道电荷充入 $C_S$ 改变极板压差！从而将非线性电荷注入失真压低两个数量级以上。

---

## 4. 最小手算算例：阿法级 MEMS 气压计读出链路的噪声、过采样与面积预算

设我们要为一颗差分电容式 MEMS 气压传感器设计 $\Sigma\Delta$ 开关电容 CDC 前端，目标指标如下：
- 静态基值电容 $C_0 = 4.0\text{ pF}$，满量程气压变化对应最大电容偏移 $\Delta C_{\max} = \pm 1.0\text{ pF}$，片上参考电容 $C_{\text{ref}} = 2.0\text{ pF}$；
- 激励方波幅值 $V_{\text{exc}} = 2.5\text{ V}$，工作环境温度 $T = 300\text{ K}$（$k_B T = 4.142\times 10^{-21}\text{ J}$）；
- 目标气压高度分辨率要求在输出数据率 $f_{\text{out}} = 25\text{ Hz}$（等效信号噪声带宽 $B_{\text{sig}} = 12.5\text{ Hz}$）下，等效电容均方根噪声 **$\sigma_C \le 50\text{ aF}_{\text{rms}}$**（$5.0 \times 10^{-17}\text{ F}$，对应动态范围 $\frac{1.0\text{ pF}}{50\text{ aF}} = 20,000 \approx 14.3\text{ bits}$ 无噪声精度）。

### 第一步：核算单次开关周期的电荷域热噪声

在一个时钟周期内，两颗传感器电容（各 $4.0\text{ pF}$）与一颗参考电容（$2.0\text{ pF}$）均经历两相充放开关，总采样电容等效热噪声电荷方差为各支路两相开关独立噪声电荷方差之和：

$$
\sigma_{Q,\text{cycle}}^2 \approx 2 k_B T \left( C_{S1} + C_{S2} + C_{\text{ref}} \right) = 2 \times (4.142\times 10^{-21}\text{ J}) \times (4.0 + 4.0 + 2.0)\times 10^{-12}\text{ F}
$$

$$
\sigma_{Q,\text{cycle}}^2 = 8.284\times 10^{-21} \times 10.0\times 10^{-12} = 8.284\times 10^{-32}\text{ C}^2 \implies \sigma_{Q,\text{cycle}} = 2.878\times 10^{-16}\text{ C}_{\text{rms}}
$$

折算为单次采样的等效输入电容噪声（除以差分电荷增益 $2 V_{\text{exc}} = 5.0\text{ V}$）：

$$
\sigma_{C,\text{single}} = \frac{\sigma_{Q,\text{cycle}}}{2 V_{\text{exc}}} = \frac{2.878\times 10^{-16}\text{ C}}{5.0\text{ V}} = 5.756\times 10^{-17}\text{ F} = \mathbf{57.6\text{ aF}_{\text{rms}}}
$$

注意：即便没有任何运放噪声，单次采样的纯开关 $k_B T / C$ 热噪声（$57.6\text{ aF}$）就已经超过了 $50\text{ aF}$ 总预算！

### 第二步：通过过采样（Oversampling）压低带内热噪声并计入运放裕量

设调制器采样时钟设为 $f_s = 64\text{ kHz}$，在目标输出带宽 $B_{\text{sig}} = 12.5\text{ Hz}$ 下，**过采样率（OSR）**为：

$$
\text{OSR} = \frac{f_s / 2}{B_{\text{sig}}} = \frac{32,000\text{ Hz}}{12.5\text{ Hz}} = \mathbf{2560}
$$

开关热噪声均匀分布在 $[0, f_s/2]$ 奈奎斯特频带内，经数字低通抽取滤波后，落入 $12.5\text{ Hz}$ 信号带内的等效电容热噪声被压缩 $\sqrt{\text{OSR}} = \sqrt{2560} = 50.6$ 倍（若开启 CDS 使白噪声功率翻倍，则再乘 $\sqrt{2}$）：

$$
\sigma_{C,\text{in-band}} = \frac{\sqrt{2} \cdot \sigma_{C,\text{single}}}{\sqrt{\text{OSR}}} = \frac{1.414 \times 57.6\text{ aF}}{50.60} = \mathbf{1.61\text{ aF}_{\text{rms}}} \ll 50\text{ aF}_{\text{rms}}
$$

这为二阶 $\Sigma\Delta$ 量化噪声与微功耗跨导运放（OTA，偏置电流仅 $8\,\mu\text{A}$）的热噪声留出了充裕的余量，解释了为什么商用 AD7746 能在低于 $700\,\mu\text{A}$ 的供电电流下轻松实现 $4\text{ aF}_{\text{rms}}$ 的超精细电容分辨力。

### 第三步：核算未做底板采样时的电荷注入误差量级

若开关采用 $W/L = 2\,\mu\text{m} / 0.5\,\mu\text{m}$ 的最小尺寸 CMOS 管（$C_{\text{ox}} = 8.6\text{ fF/}\mu\text{m}^2$，栅极驱动过驱动电压 $V_{\text{GS}} - V_{\text{th}} = 1.8\text{ V}$），单管沟道总电荷为：

$$
\lvert Q_{\text{ch}} \rvert = 2 \times 0.5 \times 8.6\text{ fF} \times 1.8\text{ V} = 15.48\text{ fC}
$$

即便左右差分电路匹配到 $1\%$（残余失配电荷 $0.155\text{ fC}$），注入积分节点也会等效产生 $\Delta C_{\text{err}} = \frac{0.155\text{ fC}}{5.0\text{ V}} = \mathbf{31\text{ aF}}$ 的非线性偏差——若不采用底板提前关断采样与全差分对称布局，仅这一项寄生电荷失配就会吃掉大半精度预算。

---

## 5. 板级应用失效边界（使用外置 CDC 芯片时的硬约束）

系统硬件工程师在 PCB 上使用 AD7746、TI FDC1004 或 Microchip触摸/液位开关电容 CDC 芯片连接片外分立电容探头时，必须严守以下物理边界：

1. **走线对地寄生电容与湿度漂移吞噬动态范围**：一段仅 $5\text{ cm}$ 长的普通 FR-4 微带走线对底层完整 GND 平面的静态分布电容就高达 **$4\sim 7\text{ pF}$**——比传感器自身的满量程变化 $\Delta C$ 还要大几倍，而且 FR-4 环氧板吸潮后该寄生电容随环境湿度剧烈漂移！**板级铁律**：连接传感器与 CDC `CIN` 引脚的走线正下方**必须掏空参考地层**，并在走线外围包裹一圈由芯片 **`SHLD`（Active Driven Shield，主动同相驱动屏蔽端）** 驱动的同电位保护环（Guard Ring）或同轴屏蔽线内屏蔽层——由于 `SHLD` 波形与 `CIN` 激励波形幅度相位 $1:1$ 同步跟随，信号线与屏蔽层之间始终零压差，可将电缆与 PCB 寄生电容的影响消除 $90\%$ 以上。
2. **输入串联保护电阻切勿过大（建立时间不完全失真）**：为了防 ESD，工程师常在 `CIN` 脚串联一颗 $100\text{ k}\Omega$ 大电阻。然而开关电容前端要求在半个激励时钟窗口（如 AD7746 激励频率 $32\text{ kHz}$，半周期 $15.6\,\mu\text{s}$）内将传感器与保护电容充电到 **$\ge 16\sim 20\,\tau$**（达到百万分之一的稳态精度）！若总电容为 $20\text{ pF}$、串联 $100\text{ k}\Omega$，则 $\tau = R C = 2.0\,\mu\text{s}$，半周期仅 $7.8\,\tau$（残余充电误差高达 $e^{-7.8} = 0.041\%$，且由于外围电阻温漂极大，直接把高温漂重新引回了开关电容系统！）。外串 ESD 限流电阻必须满足 $R_{\text{ext}} \le \frac{T_{\text{clk}}}{40 \, C_{\text{total}}}$（通常控制在 $200\,\Omega\sim 2.2\text{ k}\Omega$ 以内）。
3. **混叠折叠陷阱（Aliasing without Continuous-Time Pre-Filter）**：开关电容本质上是离散采样系统。如果电压型传感器输入端叠加了开关电源在 $f_{\text{clk}}$、$2 f_{\text{clk}}$ 整数倍频点附近的纹波毛刺，SC 前端会将其直接混叠折叠回 $0\text{ Hz}$ 直流基带！电压型 SC ADC 前端仍必须在芯片引脚外放置一颗简单的一阶无源连续时间 RC 抗混叠滤波器（在 $f_{\text{clk}}$ 处提供至少 $-20\sim -40\text{ dB}$ 衰减）。

---

## 参考文献

1. Enz, C. C., & Temes, G. C., "Circuit Techniques for Reducing the Effects of Op-Amp Imperfections: Autozeroing, Correlated Double Sampling, and Chopper Stabilization," *Proceedings of the IEEE*, vol. 84, no. 11, pp. 1584–1614, 1996.
2. Martin, K., & Sedra, A. S., "Strays-Insensitive Switched-Capacitor Filters Based on Bilinear z-Transform," *Electronics Letters*, vol. 15, no. 13, pp. 365–366, 1979.
3. Schreier, R., & Temes, G. C., *Understanding Delta-Sigma Data Converters*, 2nd Edition, Wiley-IEEE Press, 2017 (Chapter 11: Switched-Capacitor Delta-Sigma Modulators & $kT/C$ Noise).
4. Razavi, B., *Design of Analog CMOS Integrated Circuits*, 2nd Edition, McGraw-Hill, 2017 (Chapter 13: Switched-Capacitor Circuits & Bottom-Plate Sampling).
5. Analog Devices, *AD7745/AD7746: 24-Bit Capacitance-to-Digital Converter with Temperature Sensor Datasheet*, Rev. 0, 2005.
6. Texas Instruments, *FDC1004: 4-Channel Capacitance-to-Digital Converter for Capacitive Sensing Solutions Datasheet* ( Active Shield Driver Design Section), SNOSCY5B, 2015.
