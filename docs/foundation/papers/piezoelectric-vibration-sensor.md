---
schema_version: '1.0'
id: piezoelectric-vibration-sensor
title: 压电振动传感器与预测性维护
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - charge-amplifier-piezo-readout
  - adc-dma-continuous-sampling
  - tinyml-anomaly-detection-vibration
tags:
  - 压电
  - 振动传感器
  - IEPE
  - FFT
  - 预测性维护
  - ISO 10816
---
# 压电振动传感器与预测性维护

在工业泵机、风电齿轮箱与主轴电机的预测性维护（Predictive Maintenance, PdM）中，滚动轴承内/外圈出现微米级早期剥落裂纹时，整机 $10\text{–}1000\ \mathrm{Hz}$ 频段的速度均方根值（RMS）几乎毫无变化，但每次滚珠碾过裂纹激发的微弱脉冲却会在 **$3\text{–}15\ \mathrm{kHz}$ 高频结构共振带**产生清晰的周期包络冲击 [5, 6]。普通消费级 MEMS 加速度计受限于数百微克级噪声密度与数千赫兹带宽，往往在轴承彻底抱死前都难以捕捉早期微冲击；而**压电式加速度计（Piezoelectric Accelerometer）**凭借数十千赫兹的宽频响应与 $>110\ \mathrm{dB}$ 动态范围成为旋转机械监测的工业基准。但压电器件是一颗纯电容性高阻电荷源，若搞不清其**电荷放大器低频截止边界（物理上无法测静态直流力）**与**高频机械谐振峰过载（Ski-Slope 积分饱和伪影）**，采集回来的频谱极易失真 [1, 4]。

---

## 1. 正压电效应、电荷放大低频截止与机械谐振边界

### 1.1 压电质量-弹簧力学模型与材料选型

压电加速度计内部由预紧螺栓将质量块 $m$ 压在非中心对称压电晶体（石英 $\mathrm{SiO_2}$ 或锆钛酸铅压电陶瓷 $\mathrm{PZT}$）上。当壳体随被测设备以加速度 $a(t)$ 振动时，远低于机械谐振频率下质量块施加的惯性力 $F(t) = m \cdot a(t)$ 在晶体极板上极化出成正比的表面束缚电荷 [1, 4]：

$$
Q(t) = d_{ij} \, F(t) = d_{ij} \, m \, a(t) = S_q \, a(t)
$$

其中 $d_{ij}$ 为压电应变常数（剪切模式用 $d_{15}$，压缩模式用 $d_{33}$，单位：$\mathrm{pC/N}$），$S_q = d_{ij} m$ 为传感器电荷灵敏度（工业常用量级 $10\text{–}100\ \mathrm{pC/}g$，$1\ g = 9.80665\ \mathrm{m/s^2}$）。

| 压电材料与架构 | 压电系数 $d_{33}$ ($\mathrm{pC/N}$) | 居里退极化温度 $T_C$ | 长期稳定度与特征 | 工业场景定位 |
| :--- | :--- | :--- | :--- | :--- |
| **天然/人造石英 ($\mathrm{SiO_2}$)** | $\sim 2.3$ | $573\ ^\circ\mathrm{C}$（相变点） | 零热释电效应，年漂移极小，耐高温 | 标准振动校准台参考头、汽轮机高温测点 |
| **PZT-5A 压电陶瓷** | $\sim 370\text{–}400$ | $\sim 365\ ^\circ\mathrm{C}$ | 灵敏度高，温度系数适中（安全上限 $\le 180\ ^\circ\mathrm{C}$） | **工业 IEPE 传感器绝对主力**（如 PCB 352/603 系列）[1] |
| **PZT-5H 高敏陶瓷** | $\sim 590$ | $\sim 195\ ^\circ\mathrm{C}$ | 极高灵敏度，但高温易发生不可逆退极化 | 室温超微震监测、声发射与低频结构健康 |

### 1.2 电荷放大器低频截止频率（为何绝对无法测纯静态直流力）

压电晶体等效为电荷源 $Q(t)$ 并联传感器电容 $C_p$（数百 $\mathrm{pF}$）与极高体绝缘电阻 $R_p$（$>10^{12}\ \Omega$）。若直接用电压跟随器读出，开路电压 $V = \frac{Q}{C_p + C_{\mathrm{cable}} + C_{\mathrm{in}}}$ 会随同轴电缆长度（每米约 $100\ \mathrm{pF}$）以及线缆弯曲摩擦电荷剧烈跳变。

**电荷放大器**（无论分立外置还是集成在 **IEPE / ICP** 传感器壳体内的微型 MOSFET/运放级 [1]）利用反相虚地将电荷全部转移至精密反馈电容 $C_f$ 上，同时**必须在 $C_f$ 两端并联泄放反馈电阻 $R_f$** 为运放输入偏置电流提供直流回路，否则积分电容会在几秒内漂移撞死电源轨：

```text
压电晶体等效源                低噪声同轴电缆         电荷放大器 (或 IEPE 壳内前端)
┌──────────────┐                                         C_f
│     Q(t)     │                                  ┌──────||──────┐
│  ┌───()───┐  │                C_cable           │     R_f      │
│  ├───||───┤  ├══════════════════╦═══════════════┼───/\/\/\/\───┤
│  │  C_p   │  │                  ║               │   ┌──────┐   │
│  └─/\/\/──┘  │                 ═╩═              └───┤ -    │   │
│     R_p      │                 GND                  │Op-Amp├───┴──► V_out(s)
└──────┬───────┘                                   ┌──┤ +    │
      GND                                         GND └──────┘
```

其复频域传递函数 $H_q(s) = \frac{V_{\mathrm{out}}(s)}{Q(s)}$ 是一个标准**一阶高通响应** [4]：

$$
V_{\mathrm{out}}(s) = -\frac{Q(s)}{C_f} \cdot \frac{s R_f C_f}{1 + s R_f C_f}, \qquad f_L = \frac{1}{2\pi R_f C_f}
$$

- **中高频平坦带（$f \gg f_L$）**：$V_{\mathrm{out}}(t) \approx -\frac{Q(t)}{C_f} = -\frac{S_q}{C_f} a(t)$，增益**仅由精密反馈电容 $C_f$ 决定，与数百皮法的电缆电容 $C_{\mathrm{cable}}$ 一阶无关**；
- **纯静态/直流死区（$f \to 0, s \to 0$）**：当你把一块 $10\ \mathrm{kg}$ 砝码静置在压电力传感器上，或把压电加速度计翻转测试静态重力加速度 $+1\ g$ 时，初始瞬间极化出的固定电荷 $Q_0$ 会以时间常数 $\tau = R_f C_f$ 经 $R_f$ 指数泄放归零：$V_{\mathrm{out}}(t) = -\frac{Q_0}{C_f} e^{-t/(R_f C_f)} \to 0$。**压电传感器在物理上绝对不能测纯静态直流力或倾角姿态**（测静态倾角/电梯恒加速阶段必须改用电容式或压阻式 MEMS 加速度计）。

### 1.3 不跳步算例：低频截止选型与高频机械谐振峰饱和（Ski-Slope 失效）

**算例（上）：低速风机监测的 $R_f, C_f$ 参数校核**
某风电低速主轴转速仅 $30\ \mathrm{RPM}$（转频 $f_{\mathrm{rot}} = 0.5\ \mathrm{Hz}$），选用电荷灵敏度 $S_q = 50\ \mathrm{pC/}g$ 的压电芯体，要求电压灵敏度为 $100\ \mathrm{mV/}g$，且在 $0.5\ \mathrm{Hz}$ 处幅值衰减不超过 $-5\%$（即 $\lvert H_q(j f_{\mathrm{rot}}) \rvert = \frac{f_{\mathrm{rot}}}{\sqrt{f_{\mathrm{rot}}^2 + f_L^2}} \ge 0.95$）：
1. **确定反馈电容 $C_f$**：由 $\frac{S_q}{C_f} = 0.100\ \mathrm{V/}g \implies C_f = \frac{50\ \mathrm{pC/}g}{0.100\ \mathrm{V/}g} = \mathbf{500\ \mathrm{pF}}$。
2. **反推最高允许截止频率 $f_L$ 与最小反馈电阻 $R_f$**：

    $$\frac{0.5}{\sqrt{0.5^2 + f_L^2}} \ge 0.95 \implies f_L \le 0.5 \times \sqrt{\frac{1}{0.95^2} - 1} = \mathbf{0.164\ \mathrm{Hz}}$$

    $$R_f \ge \frac{1}{2\pi f_L C_f} = \frac{1}{2\pi \times 0.164\ \mathrm{Hz} \times 500 \times 10^{-12}\ \mathrm{F}} = \mathbf{1.94 \times 10^9\ \Omega}\ (\approx 2.0\ \mathrm{G\Omega})$$

    若误用通用标准型 IEPE 传感器（常见 $f_L = 1.0\text{–}2.0\ \mathrm{Hz}$），在 $0.5\ \mathrm{Hz}$ 处信号将被腰斩至 $\frac{0.5}{\sqrt{0.25 + 4.0}} = \mathbf{24.3\%}$，直接漏检大叶轮动不平衡！

**算例（下）：高频机械谐振峰顶爆 IEPE 动态范围**
压电晶体与质量块构成欠阻尼单自由度弹簧振子，固有谐振频率 $f_n = \frac{1}{2\pi}\sqrt{k/m}$（通用工业 IEPE 如 PCB 603C01 典型 $f_n = 25\ \mathrm{kHz}$，机械阻尼比极低 $\zeta \approx 0.016$，对应谐振品质因数 $Q_m = \frac{1}{2\zeta} \approx \mathbf{31.3}$，即 **$+30\ \mathrm{dB}$ 尖峰放大**）[1, 4]：

$$
\lvert H_{\mathrm{mech}}(f) \rvert = \frac{1}{\sqrt{\bigl(1 - (f/f_n)^2\bigr)^2 + \bigl(2\zeta f/f_n\bigr)^2}}
$$

- 要使幅值线性度误差 $\le +5\%$，忽略微弱阻尼项由 $\frac{1}{1 - (f/f_n)^2} \le 1.05 \implies \frac{f}{f_n} \le \sqrt{1 - \frac{1}{1.05}} = \mathbf{0.218}$。因此固有谐振 $25\ \mathrm{kHz}$ 的传感器，其**平坦 $\pm 5\%$ 测量上限仅到 $0.218 \times 25\ \mathrm{kHz} = \mathbf{5.45\ \mathrm{kHz}}$**（$\pm 3\ \mathrm{dB}$ 上限约为 $0.54 f_n \approx 13.5\ \mathrm{kHz}$）。
- **过载灾难推演**：一颗灵敏度 $100\ \mathrm{mV/}g$ 的 IEPE 传感器由 $24\ \mathrm{V} / 4\ \mathrm{mA}$ 恒流源供电，偏置电压 $12\ \mathrm{V}$，线性输出满量程摆幅为 $\pm 5\ \mathrm{V}$（即 $\pm 50\ g$）。若变频器 PWM 载波磁致伸缩或气蚀干摩擦在 $24.8\ \mathrm{kHz}$ 附近激发出仅 **$3.0\ g$** 的高频振动，机械谐振峰将其放大 $31.3\times$ 变成 **$93.9\ g$ 等效电荷冲击**，直接将壳内放大器打入不对称削顶饱和！削顶产生巨大的低频基线阶跃恢复尾迹，经数字积分换算速度后在频谱 $1\text{–}10\ \mathrm{Hz}$ 处形成状如滑雪坡的巨大假低频峰（工业界称 **Ski-Slope 饱和伪影**）。对策：在高频强冲击测点必须改用 $10\ \mathrm{mV/}g$（$\pm 500\ g$ 量程）或内置机械低通滤波器（Mechanical Filter）的加速度计 [1, 4]。

---

## 2. IEPE 恒流调理、希尔伯特包络解调与 ISO 20816 评价

### 2.1 IEPE 二线制接口与轴承故障特征频率

IEPE（Integrated Electronics Piezo-Electric）采用两芯屏蔽线同时传输 **$2\text{–}20\ \mathrm{mA}$ 恒流激励**（合规电压 $18\text{–}30\ \mathrm{V}$）与叠加在 **$10\text{–}12\ \mathrm{V}$ 直流偏置点**上的低阻（$<100\ \Omega$）交流电压信号 [1, 7]。采集端（如 ADI CN-0532 / AD7768-1 24-bit $\Sigma\text{-}\Delta$ ADC 前端）先在隔直电容**之前**用辅助低速 ADC 监测偏置静态电压实现硬件级电缆故障自诊断：
- $V_{\mathrm{bias}} \in [9.5\ \mathrm{V}, 14.0\ \mathrm{V}]$：传感器与线缆正常在线；
- $V_{\mathrm{bias}} > 22\ \mathrm{V}$（顶到恒流源合规电压上限）：**现场电缆断线或接头脱落**；
- $V_{\mathrm{bias}} < 1.0\ \mathrm{V}$：**现场电缆短路**。

对于节圆直径 $D$、滚珠直径 $d$、滚珠个数 $N_b$、接触角 $\alpha$、轴转频 $f_r = \mathrm{RPM}/60$ 的滚动轴承，四大几何故障特征频率为 [5, 6]：

$$
\begin{aligned}
\mathrm{BPFO}\ (\text{外圈剥落}) &= \frac{N_b}{2} f_r \left(1 - \frac{d}{D}\cos\alpha\right), \qquad
\mathrm{BPFI}\ (\text{内圈剥落}) = \frac{N_b}{2} f_r \left(1 + \frac{d}{D}\cos\alpha\right) \\
\mathrm{FTF}\ (\text{保持架故障}) &= \frac{1}{2} f_r \left(1 - \frac{d}{D}\cos\alpha\right), \qquad
\mathrm{BSF}\ (\text{滚珠缺陷}) = \frac{D}{2d} f_r \left[1 - \left(\frac{d}{D}\cos\alpha\right)^2\right]
\end{aligned}
$$

### 2.2 边缘节点包络解调 + ISO 20816-3 速度烈度双通道代码

早期轴承点蚀冲击脉宽极窄（$<0.2\ \mathrm{ms}$），直接对原始加速度做低频 FFT 会发现 $\mathrm{BPFO}$ 谐波完全淹没在转频及流体噪声下。工程标准流程是**先带通截取高频结构共振带（如 $2.5\text{–}8\ \mathrm{kHz}$），经希尔伯特变换（Hilbert Transform）提取解析信号包络并去直流后，再对包络做 FFT（包络谱 Envelope Spectrum）** [6]；与此同时，在 $10\text{–}1000\ \mathrm{Hz}$ 频域积分求取速度 $\mathrm{RMS}$ 对照 **ISO 20816-3:2022**（替代旧版 ISO 10816-3，针对额定功率 $>15\ \mathrm{kW}$ 工业旋转机械）[2, 3]：

```python
import numpy as np
from scipy.fft import rfft, rfftfreq
from scipy.signal import butter, filtfilt, hilbert, windows

def analyze_iepe_frame(acc_g: np.ndarray, fs: float, v_bias_v: float,
                       res_band: tuple[float, float] = (2500.0, 8000.0)) -> dict:
    """
    输入:
      acc_g: 隔直并按灵敏度换算后的加速度序列 (单位: g), 典型 fs = 25600 Hz, N = 25600
      v_bias_v: 隔直电容前测得的 IEPE 直流偏置电压 (V)
    输出:
      电缆诊断状态、ISO 20816-3 (10~1000 Hz) 速度烈度 (mm/s RMS) 与轴承共振包络谱
    """
    # 1. 硬件线缆健康前置门禁
    if v_bias_v > 20.0:
        return {"cable_status": "OPEN_FAULT", "valid": False}
    if v_bias_v < 2.0:
        return {"cable_status": "SHORT_FAULT", "valid": False}

    n = len(acc_g)
    acc_ms2 = (acc_g - np.mean(acc_g)) * 9.80665
    win = windows.hann(n)
    # 能量校正因子 (Energy Correction Factor for Hann window = sqrt(8/3) -> RMS 保真)
    ecf = np.sqrt(n / np.sum(win ** 2))
    freqs = rfftfreq(n, d=1.0 / fs)
    acc_spec_rms = (np.abs(rfft(acc_ms2 * win)) * ecf) / (n / np.sqrt(2.0))

    # 2. 频域积分求取 10~1000 Hz 速度烈度 v_rms (mm/s): V(f) = A(f) / (2 * pi * f)
    iso_mask = (freqs >= 10.0) & (freqs <= 1000.0)
    vel_spec_mms = (acc_spec_rms[iso_mask] * 1000.0) / (2.0 * np.pi * freqs[iso_mask])
    v_rms_mms = float(np.sqrt(np.sum(vel_spec_mms ** 2)))

    # 对照 ISO 20816-3 Group 2 刚性基础中型电机 (A/B=1.4, B/C=2.8, C/D=4.5 mm/s; 大型或柔性基础按表放宽)
    if v_rms_mms <= 2.3:
        iso_zone = "Zone_A_Good"
    elif v_rms_mms <= 4.5:
        iso_zone = "Zone_B_Acceptable"
    elif v_rms_mms <= 7.1:
        iso_zone = "Zone_C_Alert"
    else:
        iso_zone = "Zone_D_Danger"

    # 3. 高频共振带通 + Hilbert 包络谱 (抓早期轴承内/外圈剥落冲击)
    b, a = butter(4, [res_band[0] / (fs / 2.0), res_band[1] / (fs / 2.0)], btype="band")
    band_sig = filtfilt(b, a, acc_ms2)
    env = np.abs(hilbert(band_sig))
    env = env - np.mean(env)
    # 幅值校正因子 (ACF for Hann = 2.0)
    env_amp = 2.0 * np.abs(rfft(env * win)) / np.sum(win)

    return {
        "cable_status": "OK",
        "valid": True,
        "v_rms_mm_s": round(v_rms_mms, 3),
        "iso_zone": iso_zone,
        "env_freqs_hz": freqs,
        "env_amp_ms2": env_amp,
    }
```

---

## 3. 真实失效边界与现场安装防坑

1. **磁吸座/胶粘安装把 $25\ \mathrm{kHz}$ 可用带宽砍到 $2\ \mathrm{kHz}$**
    - **失效机理**：传感器数据手册上的 $10\ \mathrm{kHz}$ 平坦带宽是在刚性钻孔攻丝双头螺柱（Stud Mount + 薄层耦合硅脂）下测得的。现场图省事将平面磁吸座直接吸在带油漆的弧形电机护罩上，接触刚度骤降，新增接触弹簧与传感器质量在 **$2.0\text{–}3.5\ \mathrm{kHz}$ 产生剧烈安装共振**，高于 $3\ \mathrm{kHz}$ 的轴承包络能量被完全衰减隔离 [4, 5]。
    - **工程对策**：永久在线 PdM 测点必须打磨轴承座铸铁平面、攻 M6/1/4-28 螺纹刚性锁紧（规定安装扭矩约 $2\text{–}3\ \mathrm{N\cdot m}$）；若严禁打孔，使用金属安装垫块 + 氰基丙烯酸酯/结构环氧薄层刚性粘接（可用上限约 $6\text{–}8\ \mathrm{kHz}$）。
2. **电机外壳与采集柜两地电位差形成 $50\ \mathrm{Hz}$ 地环路干扰**
    - **失效机理**：IEPE 不锈钢外壳通常与信号负端（屏蔽层）相连；当传感器拧在变频电机机壳上，而远端 PLC 采集卡又在控制柜接地时，变频器数伏特的零序漏电流顺着屏蔽层流过，把 $50\ \mathrm{Hz}$ 及其奇次谐波直接叠进毫伏级信号。
    - **工程对策**：选用外壳与内芯电气隔离（Case-Isolated，如阳极氧化绝缘底座）的工业 IEPE 型号，确保**整条屏蔽层仅在采集端单点接地** [1]。
3. **压缩型陶瓷在冷风吹袭下的热释电（Pyroelectric）低频漂移**
    - **失效机理**：PZT 压电陶瓷同时也是强热释电晶体；若采用压缩结构且安装在空调风口周期直吹的管道外壁，$1\ ^\circ\mathrm{C/s}$ 的瞬态热冲击会产生等效于数 $g$ 的超低频假电荷浪涌。
    - **工程对策**：低频测点一律优先选**环形剪切模式（Annular Shear Mode）**压电结构（其极化轴与热膨胀主应力正交，对温度瞬变和底座弯曲应变的抑制比高出 $20\text{–}30\ \mathrm{dB}$）[4]。

---

## 4. 参考文献

[1] PCB Piezotronics, Inc. *Introduction to Piezoelectric Accelerometers / IEPE (ICP) Sensor Fundamentals*, Technical Note TN-01; & *Model 603C01 Industrial ICP Accelerometer Datasheet*, 2022.
[2] International Organization for Standardization. *ISO 20816-3:2022 Mechanical Vibration — Measurement and Evaluation of Machine Vibration — Part 3: Industrial Machinery with a Power Rating above 15 kW and Operating Speeds between 120 r/min and 30 000 r/min*, 2022.
[3] International Organization for Standardization. *ISO 10816-3:2009 Mechanical Vibration — Evaluation of Machine Vibration by Measurements on Non-Rotating Parts*, 2009.
[4] Brüel & Kjær (HBK). *Piezoelectric Accelerometers and Vibration Preamplifiers: Theory and Application Handbook*, Sørum / Serridge & Licht, 1987.
[5] Randall, R. B. *Vibration-Based Condition Monitoring: Industrial, Aerospace and Automotive Applications*. John Wiley & Sons, 2011.
[6] Randall, R. B., & Antoni, J. "Rolling Element Bearing Diagnostics — A Tutorial." *Mechanical Systems and Signal Processing (MSSP)*, 25(2), 485–520, 2011.
[7] Analog Devices, Inc. *CN-0532 / CN-0540: Wide Bandwidth IEPE Condition-Based Monitoring Data Acquisition Reference Design*, Circuit Note, 2021.
