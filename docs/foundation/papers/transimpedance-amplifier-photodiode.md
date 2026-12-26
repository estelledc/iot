---
schema_version: '1.0'
id: transimpedance-amplifier-photodiode
title: 跨阻放大器与光电二极管读出设计
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - op-amp-selection-iot-sensor
  - photodiode-phototransistor-comparison
  - signal-conditioning-amplifier-filter
tags:
  - 跨阻放大器
  - 光电二极管
  - TIA
  - 稳定性补偿
  - 光电传感
  - 噪声
  - 模拟前端
---
# 跨阻放大器与光电二极管读出设计

在光电烟雾报警器、穿戴式血氧心率（PPG）探头、水质浊度荧光监测与短距激光测距（ToF/LiDAR）前端中，硅光电二极管（Photodiode, PD）接收到的微弱散射光往往只有纳瓦（$\text{nW}$）至微瓦（$\mu\text{W}$）级，输出光电流跨越 $10\text{ pA}\sim 100\text{ }\mu\text{A}$。若简单地在光电二极管上串联一颗 $1\text{ M}\Omega$ 取样电阻把电流转成电压，二极管自身的结电容 $C_d$（$20\sim 200\text{ pF}$）与 $1\text{ M}\Omega$ 电阻会直接构成截止频率仅 $800\text{ Hz}\sim 8\text{ kHz}$ 的低通极点，且随着光强升高，电阻压降会使 PN 结正向导通，输出在 $0.5\text{ V}$ 附近严重压缩饱和。

跨阻放大器（Transimpedance Amplifier, TIA）利用运算放大器反相输入端的“虚地”钳位，在保持光电二极管两端偏压恒定的同时实现高增益 $I\text{-}V$ 转换。然而，**TIA 是模拟电路中最容易发生高频自激振荡的拓扑**：输入端总电容 $C_{\text{in}}$ 与大反馈电阻 $R_f$ 在反馈环路中产生滞后极点，不加精确计算的反馈补偿电容 $C_f$，电路上电即输出百千赫至数兆赫的正弦振荡。本文完整推导 TIA 环路相位裕度补偿方程、噪声增益突起（Noise Gain Peaking）积分预算与环境光消去架构。

---

## 1. 光电二极管等效模型与偏置模式权衡

### 1.1 物理等效电路

入射光功率为 $P_{\text{opt}}$（单位 $\text{W}$）时，光电二极管产生的光电流 $I_{\text{ph}} = \mathcal{R}(\lambda) \cdot P_{\text{opt}}$，其中硅材料在 $660\text{ nm}$ 红光与 $940\text{ nm}$ 近红外处的响应度 $\mathcal{R}(\lambda)$ 分别约为 $0.45\text{ A/W}$ 与 $0.65\text{ A/W}$。其电路模型由四部分并联/串联组成：

```text
           +-----------------[ R_sh ]-----------------+
           |          (分流内阻: 100 MOhm ~ 10 GOhm)  |
           |                                          |
  阳极 ----+----( -> I_ph )----+----( -> I_dark )-----+---[ R_s ]--- 阴极
                               |                              (< 50 Ohm)
                            [ C_d ]
                      (耗尽层结电容: 3 pF ~ 500 pF)
```

### 1.2 光伏模式（零偏置）vs 光导模式（反向偏置）

将光电二极管接入 TIA 反相输入端时，偏置电压的选择直接决定了**暗电流（Dark Current）低频漂移**与**结电容 $C_d$ 带宽/噪声**之间的根本取舍：

| 指标维度 | 光伏模式（Photovoltaic，$V_{\text{bias}} = 0\text{ V}$） | 光导模式（Photoconductive，$V_{\text{rev}} = 2\sim 30\text{ V}$） |
| :--- | :--- | :--- |
| 耗尽层宽度与结电容 $C_d$ | 窄，$C_d$ 最大（大面积 PD 达 $50\sim 500\text{ pF}$） | 宽，$C_d \propto (V_{\text{bi}} + V_{\text{rev}})^{-1/2}$ 显著降低 $3\sim 5$ 倍 |
| 暗电流 $I_{\text{dark}}$ 与温漂 | 趋近于 $0$（仅受运放失调电压 $V_{\text{OS}} / R_{\text{sh}}$ 驱动，$< 1\text{ pA}$） | 达 $50\text{ pA}\sim 10\text{ nA}$，且**温度每升高 $8\sim 10^\circ\text{C}$ 翻一倍** |
| 响应带宽与恢复尾迹 | 慢（扩散载流子拖尾，适合 $\text{DC}\sim 100\text{ kHz}$） | 极快（强电场漂移收集，可达 $10\text{ MHz}\sim \text{GHz}$） |
| 散粒噪声 $\sqrt{2 q I_{\text{dark}} B}$ | 极低 | 随暗电流增大 |
| 典型 IoT 场景 | 精密照度计、荧光微弱直流光强测量、分析化学 | 脉冲血氧 PPG（快开关 LED）、光电烟感脉冲、激光接收 |

---

## 2. 为什么不加 $C_f$ 必振荡：环路稳定性与补偿公式推导

### 2.1 噪声增益（Noise Gain）40 dB/dec 闭合斜率陷阱

考虑带反馈补偿电容 $C_f$ 的单电源 TIA 电路（同相端加偏置 $V_{\text{BIAS}}$ 以防止零光强时单电源运放输出撞地轨饱和）：

```text
                               C_f
                        +------||------+
                        |              |
                        +----[ R_f ]---+
                        |              |
  V_REV (或 V_BIAS)     |     |\       |
        |               +-----| - \    |
      [ PD ]            |     |    >---+---> V_OUT = V_BIAS + I_ph * R_f
    (阴极接 V_REV,      |  +--| + /         (当 PD 阴极接正反偏向虚地灌电流时,
     或阳极接 V_BIAS)   |  |  |/             注意电流方向决定 V_OUT 上升或下降)
                      [C_in]  |
                        |   V_BIAS (例如 0.2 V 低噪声缓冲偏置)
                       GND
```

定义反相输入节点对交流地的**总输入电容**：

$$
C_{\text{in}} = C_d + C_{\text{cm}} + C_{\text{diff}} + C_{\text{stray}}
$$

式中 $C_d$ 为二极管在该偏压下的结电容，$C_{\text{cm}}$ 与 $C_{\text{diff}}$ 为运放输入共模与差模电容（CMOS/JFET 运放常达 $3\sim 12\text{ pF}$），$C_{\text{stray}}$ 为 PCB 焊盘杂散电容（约 $0.5\sim 2\text{ pF}$）。

根据波特图稳定性判据，反馈系数 $\beta(s)$ 的倒数即**噪声增益 $1/\beta(s)$**：

$$
\frac{1}{\beta(s)} = 1 + \frac{Z_f(s)}{Z_{\text{in}}(s)} = 1 + \frac{R_f / (1 + s R_f C_f)}{1 / (s C_{\text{in}})} = \frac{1 + s R_f (C_{\text{in}} + C_f)}{1 + s R_f C_f}
$$

- **未补偿时（$C_f = 0$）**：$1/\beta(s) = 1 + s R_f C_{\text{in}}$ 在零点 $f_z = \frac{1}{2\pi R_f C_{\text{in}}}$ 之后以 **$+20\text{ dB/dec}$ 持续爬升**；而运放开环增益 $A_{\text{OL}}(s)$ 在主极点后以 **$-20\text{ dB/dec}$ 下降**。两者在环路增益交越频率 $f_i$ 处以 **$40\text{ dB/dec}$ 的相对闭合斜率相交**，环路附加相移逼近 $-180^\circ$，相位裕度（Phase Margin, PM）趋近 $0^\circ$，输出剧烈振荡！
- **并联 $C_f$ 后**：在 $f_p = \frac{1}{2\pi R_f C_f}$ 处引入噪声增益极点，使高频噪声增益拉平为常数平台 $1 + \frac{C_{\text{in}}}{C_f}$，与 $A_{\text{OL}}(s)$ 以安全的 $20\text{ dB/dec}$ 斜率相交。

### 2.2 相位裕度补偿电容 $C_f$ 与闭环 $-3\text{ dB}$ 带宽公式

令噪声增益极点 $f_p$ 恰好落在未平坦化前的交越频率 $f_i = \sqrt{f_z \cdot \text{GBW}}$ 上（对应**约 $45^\circ$ 相位裕度**，阶跃过冲约 $23\%$；参见 TI SBOA055A / Graeme 推导）：

$$
C_{f,\,45^\circ} = \sqrt{\frac{C_{\text{in}}}{2\pi R_f \cdot \text{GBW}}}
$$

若要求最大平坦巴特沃斯二阶响应（品质因数 $Q = 1/\sqrt{2} = 0.707$，**相位裕度 $\approx 65.5^\circ$**，阶跃过冲仅 $4.3\%$），只需将 $C_f$ 增大 $\sqrt{2}$ 倍：

$$
C_{f,\,65^\circ} = \sqrt{\frac{C_{\text{in}}}{\pi R_f \cdot \text{GBW}}} = \sqrt{2} \cdot C_{f,\,45^\circ}
$$

此时 TIA 闭环信号传递函数的 $-3\text{ dB}$ 带宽为：
- 当取 $45^\circ$ 临界补偿 $C_{f,\,45^\circ}$ 时：$f_{-3\text{dB}} \approx \sqrt{2}\, f_p = \sqrt{\frac{\text{GBW}}{\pi R_f C_{\text{in}}}}$（保守工程设计常直接按 $f_p = \frac{1}{2\pi R_f C_f} = \sqrt{\frac{\text{GBW}}{2\pi R_f C_{\text{in}}}}$ 留足裕量）；
- 当取 $65^\circ$ 巴特沃斯补偿 $C_{f,\,65^\circ}$ 时：

    $$
    f_{-3\text{dB}} = \sqrt{\frac{\text{GBW}}{2\pi R_f C_{\text{in}}}} = \frac{1}{\sqrt{2}\cdot 2\pi R_f C_{f,\,65^\circ}} \times \sqrt{2} = \frac{1}{2\pi R_f C_{f,\,45^\circ}} \times \frac{1}{\sqrt{2}} \approx \frac{1.414}{2\pi R_f C_{f,\,65^\circ}}
    $$

可见一个重要工程定律：**TIA 的可用带宽与 $\sqrt{\text{GBW} / (R_f C_{\text{in}})}$ 成正比**。想在不降增益 $R_f$ 的前提下把带宽提 2 倍，运放 $\text{GBW}$ 必须提 4 倍，或者给光电二极管加反偏压把 $C_d$ 压小！

---

## 3. 不跳步手算算例：光电烟感脉冲 TIA 稳定性与全频段噪声预算

### 3.1 器件与场景输入条件

- **应用场景**：智能光电烟雾探测器，红外 LED 发射 $100\text{ }\mu\text{s}$ 窄光脉冲（信号上升时间要求 $< 15\text{ }\mu\text{s}$，即 $f_{-3\text{dB}} \ge \frac{0.35}{15\text{ }\mu\text{s}} = 23.3\text{ kHz}$）。
- **光电二极管**：Osram SFH 206 K（大感光面积 $7.0\text{ mm}^2$），施加 $2.5\text{ V}$ 反偏时结电容 $C_d = 25\text{ pF}$，响应度 $\mathcal{R} = 0.62\text{ A/W}$（$@850\text{ nm}$），常温暗电流 $I_{\text{dark}} = 2\text{ nA}$。微弱烟雾散射光电流峰值 $I_{\text{ph}} = 50\text{ nA}$，最大浓烟满度 $2.5\text{ }\mu\text{A}$。
- **跨阻电阻**：取 **$R_f = 1.0\text{ M}\Omega$**（满度摆幅 $2.5\text{ V}$，$50\text{ nA}$ 弱烟脉冲输出 $50\text{ mV}$）。
- **运放选型**：TI **OPA380**（CMOS 输入精密 TIA 运放，$\text{GBW} = 90\text{ MHz}$，宽带电压噪声密度 $e_n = 6.7\text{ nV}/\sqrt{\text{Hz}}$，输入电流噪声 $i_n = 10\text{ fA}/\sqrt{\text{Hz}}$，输入偏置电流 $I_B = 10\text{ pA}$ 典型值，输入总电容 $C_{\text{cm}} + C_{\text{diff}} = 3\text{ pF} + 1.1\text{ pF} = 4.1\text{ pF}$）。计入 PCB 焊盘寄生 $C_{\text{stray}} = 0.9\text{ pF}$，得总输入电容 **$C_{\text{in}} = 25 + 4.1 + 0.9 = 30.0\text{ pF}$**。

### 3.2 逐步计算：补偿电容 $C_f$、实际带宽与总均方根输出噪声

**第 1 步：计算理论补偿电容 $C_f$ 并选标准标称值**
按 $45^\circ$ 与 $65^\circ$ 巴特沃斯准则分别计算：

$$
C_{f,\,45^\circ} = \sqrt{\frac{30 \times 10^{-12}\text{ F}}{2\pi \times 1.0 \times 10^6\text{ }\Omega \times 90 \times 10^6\text{ Hz}}} = \sqrt{5.305 \times 10^{-26}} = 0.230\text{ pF}
$$

$$
C_{f,\,65^\circ} = \sqrt{2} \times 0.230\text{ pF} = 0.326\text{ pF}
$$

注意！$0.33\text{ pF}$ 已经与一颗 0603 贴片电阻本身的端电极寄生电容（约 $0.15\sim 0.2\text{ pF}$）处于同一数量级，温度与批次离散度极大。为了兼顾绝不振荡的裕度与限制高频噪声带宽（我们只需要 $> 23.3\text{ kHz}$ 带宽，无需放到 $700\text{ kHz}$ 吞入大量高频噪声！），主动过补偿选取标准 C0G 电容 **$C_f = 3.3\text{ pF}$**（含电阻寄生合计约 $3.5\text{ pF}$）：

$$
f_p = \frac{1}{2\pi R_f C_f} = \frac{1}{2\pi \times 10^6\text{ }\Omega \times 3.5 \times 10^{-12}\text{ F}} = 45.5\text{ kHz} > 23.3\text{ kHz}
$$

此时阶跃上升时间 $t_r \approx \frac{0.35}{45.5\text{ kHz}} = 7.7\text{ }\mu\text{s}$，在 $100\text{ }\mu\text{s}$ LED 脉冲中段早已完全建立平坦（超过 $10\tau$），且相位裕度高达 $85^\circ$，彻底杜绝过冲振铃。

**第 2 步：逐项核算三大输出噪声源（后级接 $f_{\text{LPF}} = 50\text{ kHz}$ 一阶 RC 抗混叠滤波，等效噪声带宽 $\text{ENB} = \frac{\pi}{2} f_{\text{LPF}} = 78.5\text{ kHz}$）**

1. **反馈电阻 $R_f$ 约翰逊热噪声**（在 $f_p = 45.5\text{ kHz}$ 被自身的 $C_f$ 一阶滚降，$\text{ENB}_{R_f} = \frac{\pi}{2} \times 45.5\text{ kHz} = 71.5\text{ kHz}$；$T=300\text{ K}$ 时 $4 k_B T = 1.656 \times 10^{-20}\text{ J}$）：

    $$
    V_{n, R_f} = \sqrt{4 k_B T R_f \cdot \text{ENB}_{R_f}} = \sqrt{1.656 \times 10^{-20} \times 10^6 \times 7.15 \times 10^4} = 34.4\text{ }\mu\text{V}_{\text{RMS}}
    $$

    （注：电阻越大，输出电压热噪声随 $\sqrt{R_f}$ 增长，但信号增益随 $R_f$ 线性增长，故**信噪比反而随 $\sqrt{R_f}$ 提升**！这就是高跨阻第一级放大的核心物理优势。）

2. **运放电压噪声经“噪声增益突起”放大项**：
    零点 $f_z = \frac{1}{2\pi R_f (C_{\text{in}} + C_f)} = \frac{1}{2\pi \times 10^6 \times 33.5\text{ pF}} = 4.75\text{ kHz}$ 之后，噪声增益从 $1$ 爬升至高频平台：

    $$
    NG_{\text{high}} = 1 + \frac{C_{\text{in}}}{C_f} = 1 + \frac{30.0\text{ pF}}{3.5\text{ pF}} = 9.57
    $$

    在 $\text{ENB} = 78.5\text{ kHz}$ 内按高频平台保守上界估计（精确分段积分更小一点）：

    $$
    V_{n, e_n} \approx e_n \cdot NG_{\text{high}} \cdot \sqrt{\text{ENB}} = 6.7\text{ nV}/\sqrt{\text{Hz}} \times 9.57 \times \sqrt{78\,500\text{ Hz}} = 18.0\text{ }\mu\text{V}_{\text{RMS}}
    $$

    **关键洞察**：倘若选了双极性运放或未限制带宽任由 $NG_{\text{high}} = 1 + 30/0.33 = 92$ 在数 $\text{MHz}$ 带宽内积分，$e_n$ 突起噪声会飙升至 $1\text{ mV}_{\text{RMS}}$ 以上，反超电阻热噪声成为头号杀手！

3. **运放输入电流噪声与二极管散粒噪声**：
    50 nA 信号光加 2 nA 暗电流的散粒噪声密度 $i_{\text{shot}} = \sqrt{2 q (I_{\text{ph}} + I_{\text{dark}})} = \sqrt{2 \times 1.602\times 10^{-19} \times 52\times 10^{-9}} = 129\text{ fA}/\sqrt{\text{Hz}}$（远大于 CMOS 运放 $10\text{ fA}/\sqrt{\text{Hz}}$）：

    $$
    V_{n, i} = \sqrt{i_n^2 + i_{\text{shot}}^2} \cdot R_f \cdot \sqrt{\text{ENB}_{R_f}} = 129.4\text{ fA}/\sqrt{\text{Hz}} \times 10^6\text{ }\Omega \times \sqrt{71\,500} = 34.6\text{ }\mu\text{V}_{\text{RMS}}
    $$

4. **总输出噪声与信噪比**：

    $$
    V_{n,\text{total}} = \sqrt{34.4^2 + 18.0^2 + 34.6^2} = 52.0\text{ }\mu\text{V}_{\text{RMS}}
    $$

    对于 $50\text{ nA} \times 1\text{ M}\Omega = 50\text{ mV}$ 的微弱烟雾脉冲，单脉冲信噪比高达 $\text{SNR} = 20\log_{10}(50\text{ mV} / 52.0\text{ }\mu\text{V}) = 59.6\text{ dB}$，折合最小可检测光电流（$\text{SNR}=1$）仅 $52\text{ pA}_{\text{RMS}}$。

### 3.3 主流 TIA 运放实测手册参数选型对照

| 芯片型号 | 输入级工艺 | 增益带宽积 GBW | 电压噪声 $e_n$ | 输入偏置电流 $I_B$（$25^\circ\text{C}$ 典型） | 静态电流 $I_Q$ | 适用跨阻与带宽域 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| TI TLV333 / OPA333 | CMOS 斩波零漂 | $350\text{ kHz}$ | $55\text{ nV}/\sqrt{\text{Hz}}$ | $70\text{ pA}$ | $17\text{ }\mu\text{A}$ | 电池常开环境光监测（$< 1\text{ kHz}$） |
| ADI ADA4530-1 | 静电计 CMOS（带 Guard 缓冲） | $2\text{ MHz}$ | $14\text{ nV}/\sqrt{\text{Hz}}$ | $< 1\text{ fA}$（$85^\circ\text{C}$ 下 $<20\text{ fA}$） | $0.9\text{ mA}$ | $\text{fA}\sim \text{pA}$ 级高阻 $1\sim 10\text{ G}\Omega$ 荧光分析 |
| TI LMP7721 | 超低偏流 CMOS | $17\text{ MHz}$ | $6.5\text{ nV}/\sqrt{\text{Hz}}$ | $3\text{ fA}$ | $1.3\text{ mA}$ | 电化学光学与 $100\text{ M}\Omega$ 弱光检测 |
| TI OPA380 | 高速 CMOS | $90\text{ MHz}$ | $6.7\text{ nV}/\sqrt{\text{Hz}}$ | $10\text{ pA}$ | $7.5\text{ mA}$ | 脉冲血氧 PPG、烟雾散射、中速光传感 |
| TI OPA657 | 宽带 JFET（非单位增益稳定） | $1.6\text{ GHz}$ | $4.8\text{ nV}/\sqrt{\text{Hz}}$ | $2\text{ pA}$ | $14\text{ mA}$ | 激光测距 LiDAR 纳秒脉冲接收 |

*注：切勿误选双极性高速运放（如 OPA847，$I_B \approx -27\text{ }\mu\text{A}$、$i_n = 2.7\text{ pA}/\sqrt{\text{Hz}}$）搭配 $\text{M}\Omega$ 级跨阻，其 $27\text{ }\mu\text{A}$ 基极偏流会在 $1\text{ M}\Omega$ 上产生 $27\text{ V}$ 失调直接把输出顶死在电源轨！*

---

## 4. 环境光饱和抑制与高阻 PCB 卫护环（Guard Ring）失效边界

1. **强环境太阳光/工频灯光打满量程（DC Ambient Saturation）**：户外或窗边直射阳光在光电二极管上产生的直流背景光电流高达 $50\sim 500\text{ }\mu\text{A}$，流经 $1\text{ M}\Omega$ 跨阻会瞬间把 TIA 顶死在 $3.3\text{ V}$ 轨，导致叠加其上的 $50\text{ nA}$ 调制信号完全消失。工程上采取三级防御：
    - **窄带光学滤光片**（如 $850\text{ nm}/940\text{ nm}$ 带通镀膜挡掉可见光）；
    - **双采样相关双减（CDS / 同步解调）**：在 LED 点亮前 $20\text{ }\mu\text{s}$ 采一次背景暗电平 $V_{\text{amb}}$，点亮稳定后采 $V_{\text{on}}$，取 $\Delta V = V_{\text{on}} - V_{\text{amb}}$ 消除 $100/120\text{ Hz}$ 照明闪烁与暗电流温漂；
    - **直流环境光消去环路（Ambient Light Cancellation, 如 TI AFE4404 / ADI ADPD4100）**：用低速积分器或电流型 IDAC 从反相求和节点直接抽走直流背景电流，仅让高频脉冲光流过 $R_f$。
2. **PCB 助焊剂漏电与卫护环（Guard Ring）掏空规则**：对于 $R_f \ge 10\text{ M}\Omega$ 的皮安级 TIA，受潮的免洗助焊剂残留在 FR-4 板面绝缘电阻可跌至 $10^9\text{ }\Omega$，$3.3\text{ V}$ 电源走线距反相输入焊盘 $1\text{ mm}$ 就能漏入 $3.3\text{ nA}$ 伪暗电流！
    - 必须用一圈**上下层贯通的裸铜卫护环（Guard Ring）完全包围运放反相输入引脚、PD 阳极与 $R_f/C_f$ 输入端焊盘**，并将卫护环接到**与反相端等电位的低阻源**（即同相端 $V_{\text{BIAS}}$ 缓冲输出，绝不能在 $V_{\text{BIAS}} \neq 0\text{ V}$ 时把 Guard Ring 误接到 GND，否则 Guard Ring 本身成了漏电源！）；
    - 同时**挖空反相输入焊盘正下方的内层地铜皮（Ground Plane Cutout）**，防止焊盘对地层形成额外 $1\sim 3\text{ pF}$ 寄生电容 $C_{\text{stray}}$ 恶化噪声增益突起。
3. **压电陶瓷电容（X7R/Y5V）麦克风效应**：$C_f$ 若误用高介电常数 X7R 贴片电容，机械振动通过钛酸钡铁电介质的逆压电效应会直接向高阻反相端注入皮安级电荷脉冲；$C_f$ 必须强制指定 **C0G / NP0 材质**。

---

## 参考文献

1. Graeme, J. G. *Photodiode Amplifiers: Op Amp Solutions*, McGraw-Hill, New York, 1996.
2. Caldwell, J. *1 MHz, Single-Supply, Photodiode Amplifier Reference Design*, Texas Instruments Design Guide TIPD176 / SBOA122, 2014.
3. Kugelstadt, T. *compensating Transimpedance Amplifiers Intuitively*, Texas Instruments Application Report SBOA055A, 2005; Ramus, X. *Transimpedance Considerations for High-Speed Amplifiers*, TI Application Report SLOA060, 2009.
4. Texas Instruments. *OPA380 Precision, High-Speed Transimpedance Amplifier Datasheet* (SBOS291G), 2015; Analog Devices. *ADA4530-1 Femtoampere Input Bias Current Electrometer Amplifier Datasheet*, Rev. B, 2020.
5. Hobbs, P. C. D. *Building Electro-Optical Systems: Making It All Work*, 2nd ed., John Wiley & Sons, 2009.
