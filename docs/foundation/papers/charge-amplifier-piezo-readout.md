---
schema_version: '1.0'
id: charge-amplifier-piezo-readout
title: 电荷放大器在压电传感器读出电路中的设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - piezoelectric-vibration-sensor
  - signal-conditioning-amplifier-filter
tags:
  - 电荷放大器
  - 压电
  - 模拟前端
  - 振动传感
  - 反馈电容
  - 低噪声运放
---
# 电荷放大器在压电传感器读出电路中的设计

## 1. 工程痛点：为什么把压电振动传感器直接接上普通同相电压放大器，一换 5 米同轴电缆灵敏度就暴跌 70%，低频更是迅速漂到饱和轨？

工业轴承故障诊断压电加速度计（PE 型）、动态气缸压力传感器与超声声发射（AE）探头的核心敏感元件是石英或 PZT 压电陶瓷晶体——它在受到动态加速度 $a(t)$ 挤压时，直接产生与受力成严格正比的**表面电荷 $q(t) = S_q \cdot a(t)$**（典型电荷灵敏度 $S_q \approx 10\text{–}100\text{ pC}/g$），自身可等效为一个电荷源并联晶体固有电容 $C_p$（约 $500\text{–}1500\text{ pF}$）。

若直接用高阻电压放大器去读压电片两端电压 $V_s = \frac{q}{C_p + C_{\text{cable}} + C_{\text{in}}}$，立刻会撞上两堵物理墙：
1. **电缆寄生电容吃掉灵敏度（Cable-Length Sensitivity Loss）**：一根 5 米长低噪声同轴电缆的分布电容高达 $C_{\text{cable}} \approx 500\text{–}1000\text{ pF}$，直接与 $C_p$ 并联分流电荷！换一根长一倍的线缆，整个系统的加速度标定系数瞬间掉了一半，现场根本无法互换维修！
2. **输入偏置电流积分饱和**：若把运放改成纯反馈电容 $C_f$ 的理想积分电荷放大器却漏并直流泄放电阻 $R_f$，运放哪怕只有 $10\text{ pA}$ 的微弱输入偏置电流 $I_B$ 也会在 $C_f$ 上持续积分（$\frac{dV}{dt} = I_B / C_f$），短短几秒钟就把输出推到电源轨彻底死锁！

**电荷放大器（Charge Amplifier）** 通过反相虚地拓扑强制把电缆两端电压钳位在 $0\text{ V}$，让 $C_{\text{cable}}$ 上**零电压变化、零电荷滞留**，使全部传感器电荷 $100\%$ 灌入精密反馈电容 $C_f$，从而实现**增益与电缆长度完全无关**！

---

## 2. 电荷放大器反相虚地电路拓扑与交流传递函数

```text
                       ┌─────── [R_f: 100MΩ ~ 1GΩ 直流泄放电阻] ───────┐
                       │                                               │
                       ├─────── [C_f: 100pF ~ 1nF C0G 反馈电容] ───────┤
                       │                                               │
[压电电荷源 q(t)] ──┬──┴──[R_in 100Ω]──► (-) ╲                         │
   [C_p]    [C_cable]   (防容性负载自激)      │ Op-Amp (CMOS/JFET) ────┴──► V_out(t) = -q(t) / C_f
     │          │            V_mid ────► (+) ╱  (超低 I_B < 1 pA!)
    GND        GND        (虚地 0V 或单电源 V_REF/2)
```

在理想运放高开环增益 $A_{\text{OL}} \gg 1$ 条件下，反相输入端处于虚地电位（$v_- \approx v_+ = V_{\text{mid}}$），因此压电电容 $C_p$ 与长电缆电容 $C_{\text{cable}}$ 两端交流电压恒为零（分流电流为零），节点基尔霍夫电流方程直接给出传递函数：

$$H_q(s) = \frac{V_{\text{out}}(s)}{Q(s)} = -\frac{s R_f}{1 + s R_f C_f} = -\frac{1}{C_f} \cdot \frac{s / \omega_L}{1 + s / \omega_L}, \qquad f_L = \frac{1}{2\pi R_f C_f}$$

可见电荷放大器在物理上天然是一个 **通带增益为 $-1 / C_f$（单位 $\text{mV/pC}$）、下限 $-3\text{ dB}$ 截止频率为 $f_L = \frac{1}{2\pi R_f C_f}$ 的一阶高通滤波器**（说明压电传感器天生只能测动态交变振动，绝不能用来测恒定直流静重！）。

---

## 3. 核心参数设计、噪声增益峰化与直流偏移不跳步手算算例

**设计需求**：读出一颗工业压电加速度计（灵敏度 $S_q = 50\text{ pC}/g$，固有电容 $C_p = 1.0\text{ nF}$），配 $10\text{ m}$ 同轴电缆（$C_{\text{cable}} = 1.0\text{ nF}$，总输入电容 $C_{\text{tot}} = C_p + C_{\text{cable}} = 2.0\text{ nF}$）。要求测量量程 $\pm 20\,g$（对应满幅输出摆幅 $\pm 1.00\text{ V}$，即总灵敏度 $50\text{ mV}/g$，电荷转换增益 $1.00\text{ mV/pC}$），且低频振动下限截止频率 **$f_L \le 1.6\text{ Hz}$**（保障 $10\text{ Hz}$ 转速基频幅值误差 $< 1.5\%$）。

1. **反馈电容 $C_f$ 精确选型**：

    $$C_f = \frac{S_q}{S_v} = \frac{50\text{ pC}/g}{50\text{ mV}/g} = \mathbf{1{,}000\text{ pF}\ (1.0\text{ nF})}$$

    **介质材料铁律**：必须选用温度系数 $< \pm 30\text{ ppm}/^\circ\text{C}$、零压电微音效应的 **C0G/NP0 陶瓷电容或聚苯乙烯薄膜电容**（严禁用 X7R/X5R！高介电陶瓷本身具有强压电效应，板子一震动反馈电容自己产生假电荷信号！）。
2. **直流泄放电阻 $R_f$ 精确求解与偏置电压漂移校验**：

    $$R_f = \frac{1}{2\pi f_L C_f} = \frac{1}{2\pi \times 1.6\text{ Hz} \times 1.0 \times 10^{-9}\text{ F}} \approx \mathbf{99.5\text{ M}\Omega} \implies \text{选用标准 } \mathbf{100\text{ M}\Omega}$$

    - 若错误选用普通 BJT 运放（如 `LM358`，$I_B \approx 45\text{ nA}$）：输出直流偏移 $V_{\text{off}} = I_B R_f = 45\text{ nA} \times 100\text{ M}\Omega = \mathbf{4.50\text{ V}}$，直接撞死电源轨！
    - 选用超低偏置电流 CMOS/JFET 运放（如 TI `OPA376` / `LMP7721` 或 ADI `ADA4530-1`，常温 $I_B \le 1\text{ pA}$，高温 $+85\,^\circ\text{C}$ 下 $I_B \le 20\text{ pA}$）：高温输出直流失调仅为 $20\text{ pA} \times 100\text{ M}\Omega = \mathbf{2.0\text{ mV}}$（仅占 $1\text{ V}$ 满幅的 $0.2\%$，完胜！）。
3. **校核高源电容导致的“噪声增益（Noise Gain）”放大与运放带宽稳定边界**：
    尽管信号增益与电缆电容 $C_{\text{cable}}$ 无关，但**运放输入电压噪声 $e_n$ 所承受的交流高频噪声增益 $G_N$ 却严格随 $C_{\text{tot}}$ 增大**！

    $$G_N = 1 + \frac{C_p + C_{\text{cable}}}{C_f} = 1 + \frac{1.0\text{ nF} + 1.0\text{ nF}}{1.0\text{ nF}} = \mathbf{3.0\ V/V}$$

    - 这意味着长电缆虽不衰减灵敏度，却会让输出本底噪声放大 $3$ 倍，同时将闭环可用带宽压减至 $\text{GBW} / G_N$（若要求测到 $20\text{ kHz}$ 轴承高频冲击，运放单位增益带宽至少需 $\text{GBW} \ge 10 \times 3 \times 20\text{ kHz} = 600\text{ kHz}$，选 $5\text{ MHz}$ 运放留足相位裕度）；
    - 在输入端串联一颗小阻尼电阻 $R_{\text{in}} = 100\ \Omega$（或在反馈电容串联小电阻）可引入高频极点 $f_H = \frac{1}{2\pi R_{\text{in}} C_{\text{tot}}} = 796\text{ kHz}$，消除大容性输入引发的高频振铃自激。

---

## 4. 高阻节点 PCB 防护与单电源单端转差分接口指南

在 $100\text{ M}\Omega \sim 1\text{ G}\Omega$ 反馈阻抗节点上，沾染一点手印或助焊剂残留（表面电阻 $50\text{ M}\Omega$）就会直接并联在 $R_f$ 上使低频截止点漂高 $3$ 倍！PCB 必须执行三条铁律：
1. **等电位保护环（Driven Guard Ring）**：在 PCB 顶层和底层环绕运放反相输入脚（`-IN`）焊盘与 $R_f/C_f$ 节点敷设一圈闭合裸铜/阻焊铜环，并**连接到与 `-IN` 等电位的同相端低阻偏置节点 `V_mid`**（切勿随便接地！在单电源 $1.65\text{ V}$ 虚地系统中，保护环必须接 $1.65\text{ V}$ 缓冲输出，令漏电驱动压差 $\Delta V = 0$！）；
2. **挖空 `-IN` 节点正下方所有内层地平面**：减少焊盘对地杂散电容，抑制高频噪声增益峰化；
3. **选用高噪声屏蔽低摩擦电噪声电缆（Low-Noise Triboelectric Coax）**：普通同轴线晃动时聚乙烯绝缘层与屏蔽网摩擦会产生数十皮库假电荷（摩擦电效应），精密工业场景正逐步转向内部已集成微型 JFET 源极跟随器的 **IEPE / ICP 两线恒流供电型（$2\text{–}4\text{ mA}$）压电传感器**，直接把高阻电荷转成低阻电压再走长电缆！

---

## 5. 真实失效边界与工程禁忌

1. **忽略冲击过载后的慢速指数恢复死区（Overload Recovery Tail）**：
    机械设备突然遭遇一次 $200\,g$ 瞬态硬撞击（超量程 $10\times$），运放瞬间饱和削顶且 $C_f$ 被充入异常静电荷。因为时间常数 $\tau = R_f C_f = 100\text{ ms}$，撞击结束后放大器需要耗时 **$5\tau \approx 0.5\text{ 秒}$** 才能指数衰减回基线——期间全部正常振动波形均被丢失！高频冲击测试需加入背靠背低漏电钳位二极管或受控 MOSFET 快速复位开关。
2. **不要用廉价 $1\text{ G}\Omega$ 碳膜电阻**：其寄生并联电容与电压系数极差；应选厚膜高压精密玻璃釉高阻电阻，或采用 **T 型反馈电阻网络** 用几颗常规 $1\text{–}10\text{ M}\Omega$ 精密金属膜电阻等效合成 $100\text{ M}\Omega$（注意 T 型网络会成倍放大运放失调电压，须配零漂运放）。

---

## 参考文献

[1] Texas Instruments, *Signal Conditioning Piezoelectric Sensors (Charge Amplifier Design, Noise Gain & Stability)*, Application Report SLOA033A, 2000.  
[2] Analog Devices, *ADA4530-1: Femtoampere Input Bias Current Electrometer Amplifier Datasheet & Guard Ring PCB Layout Guide*, Rev. B, 2021.  
[3] PCB Piezotronics, *General Piezoelectric Theory, Charge Mode vs. IEPE (ICP) Sensor Conditioning Handbook*, Technical Note TN-11, 2019.  
[4] S. Franco, *Design with Operational Amplifiers and Analog Integrated Circuits*, 4th ed., McGraw-Hill, 2014 (Chapter 4 & Chapter 7: Electrometer & Noise Analysis).
