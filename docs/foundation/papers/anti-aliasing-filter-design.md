---
schema_version: '1.0'
id: anti-aliasing-filter-design
title: 抗混叠滤波器设计与截止频率选择
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - signal-conditioning-amplifier-filter
  - adc-sar-vs-sigma-delta
tags:
  - 抗混叠
  - 奈奎斯特
  - ADC
  - Sallen-Key
  - 过采样
  - 巴特沃斯
  - 滤波器
---

# 抗混叠滤波器设计与截止频率选择

在预测性维护现场，一台电机轴承振动传感器以 $f_s = 10\text{ kSPS}$ 采样监测 $0\text{–}1\text{ kHz}$ 的机械故障特征频率。如果模拟前端没装合格的抗混叠低通滤波器，旁边变频器 $9.85\text{ kHz}$ 的 IGBT 载波开关噪声窜入电缆后，经 ADC 离散采样就会精准折叠伪装成一条 $|9850 - 10000| = \mathbf{150\text{ Hz}}$ 的虚假谱线——恰好踩在轴承外圈剥落特征频率上，引发整条产线误报警停机。

**混叠（Aliasing）一旦在采样开关断开瞬间发生，高频伪信号与真实基带信号在离散数字序列中数学上 100% 同构，后续上再高阶的数字 FIR/FFT 算法也绝无可能将两者剥离**。因此必须在模拟采样保持开关**之前**设置模拟抗混叠滤波器（Anti-Aliasing Filter, AAF）。但把抗混叠截止频率和阻带算对，关键要分清“**真正会折叠进有用信号通带的第一混叠区起点 $f_{\text{stop}} = f_s - f_{\text{pass}}$**”，以及“**直接挂在 SAR ADC 引脚上的最后一节 RC 电荷桶如何兼顾开关电荷反冲与建立时间**”。

---

## 1. 采样频谱周期搬移与“第一危险混叠区”的精确定义

对连续时间模拟信号 $x(t)$ 以周期 $T_s = 1 / f_s$ 理想冲激采样，等价于其连续傅里叶频谱 $X(f)$ 在频域以采样率 $f_s$ 为间隔做无穷次周期平移叠加：

$$
X_s(f) = f_s \sum_{k = -\infty}^{+\infty} X(f - k f_s)
$$

任何大于奈奎斯特频率 $f_{\text{Nyq}} = f_s / 2$ 的单频正弦分量 $f_{\text{in}}$，在采样后都会像折扇一样折叠映射到基带 $[0, f_s/2]$ 内的表观混叠频率 $f_{\text{alias}}$：

$$
f_{\text{alias}} = \left| f_{\text{in}} - k \cdot f_s \right|, \qquad k = \left\lfloor \frac{f_{\text{in}}}{f_s} + \frac{1}{2} \right\rfloor
$$

### 澄清常见教材误区：阻带抑制目标到底定在 $f_s / 2$ 还是 $f_s - f_{\text{pass}}$？

很多入门笔记把抗混叠滤波器的阻带达标频点硬性定在 $f_s / 2$，结果在适度过采样系统里算出了根本搭不出来的 8 阶模拟滤波器。**必须结合后端是否配数字低通抽取滤波器来精确划定危险区**（如下图所示，设传感器真正关心的最高有用信号频率为 $f_{\text{pass}}$，采样率 $f_s > 2 f_{\text{pass}}$）：

```
幅度 ▲      有用信号带       数字滤波可清除的缓冲带      第一危险混叠区 (直接折回 0~f_pass!)
  0dB├──────────╮               (折叠后落在             ╭───────────────────╮
     │  X(f)    │╲               f_pass ~ fs/2)        ╱│   X(f - fs) 镜像  │
     │          │ ╲ 模拟 AAF 滚降曲线                 ╱ │                   │
-A_st├──────────┼──╲─────────────────────────────────╳──┼───────────────────┼───
     └──────────┴───┴───────────────┬───────────────┴───┴─────────┬─────────┴──► 频率 f
     0        f_pass              fs/2         f_stop = fs-f_pass fs      fs+f_pass
     |◄─ 保真区 ─►|◄────── 模拟滤波器可用过渡带 ─────►|◄─ 必须衰减 >= A_stop ─►|
```

1. **无数字后滤波（希望整个 $[0, f_s/2]$ 全部干净可用）**：此时 $f_{\text{pass}}$ 逼近 $f_s/2$，阻带起点只能定在 $f_{\text{stop}} = f_s / 2$，过渡带极窄，模拟电路代价高昂；
2. **现代工程标准做法（适度过采样 + 模拟低阶 AAF + 数字陡峭 FIR 低通截在 $f_{\text{pass}}$）**：
    - 落在 $(f_s/2,\; f_s - f_{\text{pass}})$ 区间内的干扰，采样折叠后的表观频率落在 $(f_{\text{pass}},\; f_s/2)$ 之间——**并未污染 $[0, f_{\text{pass}}]$ 有用信号带**，在 MCU 里跑一节零温漂的数字低通滤波器即可将其彻底抹除！
    - **真正会直接折叠污染 $[0, f_{\text{pass}}]$ 有用通带的第一个镜像频段，严格起始于 $f_{\text{stop}} = f_s - f_{\text{pass}}$！**
    例如有用信号 $f_{\text{pass}} = 1\text{ kHz}$，采样率取 8 倍即 $f_s = 8\text{ kSPS}$：如果死盯 $f_s / 2 = 4\text{ kHz}$，过渡带比值只有 $4 : 1$；而认清真实混叠入带起点是 $f_{\text{stop}} = 8 - 1 = \mathbf{7\text{ kHz}}$ 后，可用过渡带比值立刻放宽到 **$7 : 1$**，模拟滤波器阶数直接减半！

---

## 2. 滤波器阶数 $n$ 与截止频率 $f_c$ 的精确闭式计算

设计模拟抗混叠滤波器需同时满足**通带最大允许衰减 $A_{\text{pass}}$（dB，正值）**与**危险阻带最小衰减 $A_{\text{stop}}$（dB，正值）**两条边界：
- **通带保真边界**：若要求在 $f_{\text{pass}}$ 处幅度衰减不超过 $A_{\text{pass}}$（例如 $1\%$ 幅度误差对应 $A_{\text{pass}} = -20\log_{10}(0.99) = \mathbf{0.087\text{ dB}}$；若允许 $-3\text{ dB}$ 并在数字域校准补偿则 $A_{\text{pass}} = 3.01\text{ dB}$），对于 $n$ 阶 Butterworth 滤波器，其 $-3\text{ dB}$ 截止频率 $f_c$ 与 $f_{\text{pass}}$ 必须满足：

    $$
    1 + \left(\frac{f_{\text{pass}}}{f_c}\right)^{2n} \le 10^{A_{\text{pass}}/10} \implies f_c \ge \frac{f_{\text{pass}}}{\left(10^{A_{\text{pass}}/10} - 1\right)^{\frac{1}{2n}}}
    $$

- **阻带混叠抑制边界**：若要求满幅带外干扰在 $f_{\text{stop}} = f_s - f_{\text{pass}}$ 处折叠进通带后压低到 $N$ 位 ADC 的本底噪底以下（通常取 $A_{\text{stop}} \approx 6.02\,\mathrm{ENOB} + 1.76\text{ dB}$，对 12 位取 $74\text{ dB}$，16 位取 $86\text{–}96\text{ dB}$；若已知现场高频噪声幅值本身比满量程低 $20\text{ dB}$，则所需滤波器衰减可相应核减 $20\text{ dB}$），联立两式消去 $f_c$ 即得 **Butterworth 最低阶数精确公式**：

    $$
    n \ge \frac{\log_{10}\!\left(\frac{10^{A_{\text{stop}}/10} - 1}{10^{A_{\text{pass}}/10} - 1}\right)}{2 \log_{10}\!\left(f_{\text{stop}} / f_{\text{pass}}\right)}
    $$

### 不跳步手算算例：14 位有效精度振动采集通道参数定型

**设计指标**：有用振动频带 $f_{\text{pass}} = 1.0\text{ kHz}$；要求通带最高频点 $1.0\text{ kHz}$ 处幅度跌落不超过 $0.5\text{ dB}$（即幅值误差 $\le 5.6\%$，$A_{\text{pass}} = 0.5\text{ dB}$）；后端为 16 位 SAR ADC（实测 $\mathrm{ENOB} = 14.0\text{ bits}$，动态范围 $86\text{ dB}$），要求在混叠入带起点 $f_{\text{stop}}$ 处至少提供 $A_{\text{stop}} = 80\text{ dB}$ 模拟抑制。

1. **对比两种采样率下的阶数成本**：
    - 若抠门设低采样率 $f_s = 4\text{ kSPS}$（$f_{\text{stop}} = 4 - 1 = 3\text{ kHz}$，频率比 $3.0$）：
        分子 $\log_{10}\!\left(\frac{10^8 - 1}{10^{0.05} - 1}\right) = \log_{10}\!\left(\frac{10^8}{0.1220}\right) = 8.914$，分母 $2\log_{10}(3.0) = 0.9542 \implies n \ge \lceil 9.34 \rceil = \mathbf{10\text{ 阶}}$（需 5 个精密运放，极度臃肿且温漂失控！）。
    - **提升采样率至 $f_s = 16\text{ kSPS}$**（在任何现代 MCU/SAR ADC 上轻而易举！此时 $f_{\text{stop}} = 16 - 1 = \mathbf{15\text{ kHz}}$，频率比 $15.0$）：

        $$
        n \ge \frac{8.914}{2 \log_{10}(15.0)} = \frac{8.914}{2.3522} = 3.79 \implies \text{取 } \mathbf{n = 4\text{ 阶}}!
        $$

        仅仅把采样率从 $4\text{ kSPS}$ 提到 $16\text{ kSPS}$，模拟电路就从 10 阶砍到了**仅需 1 颗双运放芯片（2 节二阶 Sallen-Key）的 4 阶 Butterworth**，同时还白赚了 $10\log_{10}(16 / 2) = +9.0\text{ dB}$（$+1.5\text{ bits}$）过采样信噪比增益！
2. **锁定 $-3\text{ dB}$ 截止频率 $f_c$ 并验算**：
    代入 $n = 4, A_{\text{pass}} = 0.5\text{ dB}$：

    $$
    f_c \ge \frac{1000\text{ Hz}}{(10^{0.05} - 1)^{1/8}} = \frac{1000}{0.1220^{0.125}} = \frac{1000}{0.7687} = \mathbf{1301\text{ Hz}}
    $$

    考虑到 $\pm 1\%$ 电阻与 $\pm 5\%$ C0G 电容在最坏偏低方向会使实测 $f_c$ 下偏约 $6\%$，工程定型取 **$f_c = 1.40\text{ kHz}$**：
    - 验算 $1.0\text{ kHz}$ 通带边缘衰减：$-10\log_{10}(1 + (1.0/1.4)^8) = \mathbf{-0.28\text{ dB} < 0.5\text{ dB}}$（完全保真）；
    - 验算 $15\text{ kHz}$ 混叠起点衰减：$-10\log_{10}(1 + (15.0/1.4)^8) = \mathbf{-82.4\text{ dB} > 80\text{ dB}}$（一次达标！）。

---

## 3. SAR ADC 入口那节无源 RC 绝对不能乱取：电荷桶（Charge Bucket）设计铁律

很多工程师算完 4 阶 Sallen-Key 有源滤波器后，顺手在运放输出和 SAR ADC 输入引脚 `AIN` 之间又串了一节“$R_{\text{filt}} = 10\text{ k}\Omega,\; C_{\text{filt}} = 100\text{ nF}$（$f_c = 159\text{ Hz}$）”的大无源 RC 想多滤点噪——**结果一上板，16 位 SAR ADC 的线性度与通道串扰彻底崩盘！**

### 3.1 采样开关电荷反冲（Kickback）与采集窗口建立不等式

```
有源滤波器输出         最后一节 ADC 驱动 RC ("电荷桶 Charge Bucket")      SAR ADC 内部采样保持级
    │\                  R_filt (通常 20 Ω ~ 200 Ω!)                     S_acq (仅闭合 t_acq!)
────┤ >───────────┬────────/\/\/\────────┬───────────────────────────o────/ ────┬────► CDAC
    │/            │                      │                          AIN         │
   宽带驱动运放    │                 C_filt (>= 20 * C_SH,                      C_SH (约 20~50 pF,
                  │                 如 1 nF ~ 4.7 nF C0G!)                     上一次残留旧电荷!)
                  └──────────────────────)  (注意运放隔离容性负载稳定!)          │
                                        GND                                    GND
```

在 SAR ADC 采样开关闭合的瞬间，内部采样电容 $C_{\text{SH}}$（上一次转换结束时可能停在 $0\text{ V}$ 或 $V_{\text{REF}}$）直接并联到 `AIN` 引脚上，瞬间吸走一包电荷（产生高达几百毫伏的高频反冲尖峰 Kickback）：
1. **$C_{\text{filt}}$ 下限约束（压制反冲电压跳变）**：必须靠紧贴 `AIN` 脚的外部储能桶电容 $C_{\text{filt}}$ 原地分担电荷，把初始反冲压降限制在满量程的 $5\%$ 以内（通常取 **$C_{\text{filt}} \ge 20 \cdot C_{\text{SH}}$**，对 $C_{\text{SH}} = 45\text{ pF}$ 取 $C_{\text{filt}} = 1.0\text{ nF–}3.3\text{ nF}$ C0G 电容）。
2. **$R_{\text{filt}} C_{\text{filt}}$ 上限硬约束（必须在短暂采集时间 $t_{\text{acq}}$ 内补满电荷至 $< 0.5\text{ LSB}$！）**：
    开关仅闭合极短的采集时间 $t_{\text{acq}}$（例如 $100\text{ kSPS}$ 下 $t_{\text{acq}} \approx 1.5\text{ }\mu\text{s}$；$1\text{ MSPS}$ 下仅 $300\text{ ns}$！）。一阶 RC 阶跃充电误差要在 $t_{\text{acq}}$ 内衰减到小于 $N$ 位 ADC 的半个 LSB（相对残差 $\le \frac{1}{2^{N+1}}$，考虑 $C_{\text{filt}}$ 已分担了 $\frac{C_{\text{SH}}}{C_{\text{filt}}}$ 的初值跳变，保守按全摆幅或经电荷桶衰减后校核）：
    - 按最严苛全摆幅阶跃（如前级刚切换了 MUX 通道！）校核，要求 $e^{-t_{\text{acq}} / \tau} \le 2^{-(N+1)}$：

        $$
        \tau = R_{\text{filt}} C_{\text{filt}} \le \frac{t_{\text{acq}}}{(N + 1)\ln 2}
        $$

    **定量算例**：对 $N = 16$ 位 SAR ADC，$(16 + 1)\ln 2 = \mathbf{11.78\text{ 个时间常数}}$！若 $t_{\text{acq}} = 1.8\text{ }\mu\text{s}$，则最大允许时间常数 $\tau_{\max} = \frac{1.8\text{ }\mu\text{s}}{11.78} = \mathbf{152.8\text{ ns}}$（对应单极点截止频率 $f_{c,\text{RC}} \ge \mathbf{1.04\text{ MHz}}$）！选 $C_{\text{filt}} = 2.2\text{ nF}$ C0G 电容时，串联隔离电阻**最大只能取 $R_{\text{filt}} \le \frac{152.8\text{ ns}}{2.2\text{ nF}} \approx \mathbf{68\text{ }\Omega}$**！
    如果前面错焊了 $10\text{ k}\Omega + 100\text{ nF}$（$\tau = 1000\text{ }\mu\text{s}$），在 $1.8\text{ }\mu\text{s}$ 采集窗内电容只充了 $0.18\%$，采样电容上的平均电压会被持续抽空拉偏，引发高达数百 LSB 的非线性失真！**记住铁律：真正的低频抗混叠截止（如 $1.4\text{ kHz}$）必须放在运放前面的有源滤波级完成；运放与 SAR ADC 引脚之间的这节小 RC 只是兆赫兹级的电荷缓冲与高频噪声吸收器，绝不能拿来充当千赫兹主抗混叠极点！**

---

## 4. $\Sigma\Delta$ ADC 的抗混叠简化优势与失效边界

1. **为什么 $\Sigma\Delta$ ADC 外面只需一节千欧级无源一阶 RC？**
    以输出数据率 $f_{\text{data}} = 1\text{ kSPS}$、内部调制时钟 $f_{\text{mod}} = 256\text{ kHz}$（$\mathrm{OSR} = 256$）的 $\Sigma\Delta$ ADC 为例：从 $500\text{ Hz}$ 一直到 $255.5\text{ kHz}$ 之间的所有干扰全部被片上高阶 $\mathrm{sinc}^3$/FIR 数字抽取滤波器在降采样前压死了 $> 90\text{ dB}$！**唯一能绕过数字滤波器发生物理混叠的，只有调制时钟整数倍附近的极窄边带 $k f_{\text{mod}} \pm f_{\text{pass}}$（即 $255\text{–}257\text{ kHz}$ 处）**。此时在差分输入脚放一节简单的无源差分+共模一阶 RC（如两颗 $1\text{ k}\Omega$ + 跨接差分电容 $C_{\text{diff}} = 10\text{ nF}$，$f_{c,\text{diff}} = \frac{1}{2\pi (2\text{ k}\Omega)(10\text{ nF})} \approx 8.0\text{ kHz}$），在 $256\text{ kHz}$ 第一调制混叠区即可轻松提供 $-30\text{ dB}$ 以上的衰减，连一颗外部运放都不用加。
    - **共模转差模陷阱**：在全差分抗混叠 RC 网络中，对地共模滤波电容 $C_{\text{cm1}}, C_{\text{cm2}}$ 的容差失配会把高频共模干扰转化为差模干扰。因此**跨接在 `AIN+` 与 `AIN-` 之间的差分电容 $C_{\text{diff}}$ 容值必须至少是对地共模电容 $C_{\text{cm}}$ 的 $10\text{ 倍}$ 以上**（例如 $C_{\text{diff}} = 10\text{ nF}$ C0G，$C_{\text{cm}} = 470\text{ pF}$ C0G），把差模截止频率压在共模截止频率的 $1/20$ 以下掩护容差失配。

---

## 参考文献

1. Shannon, C. E. (1949). *Communication in the Presence of Noise*. Proceedings of the IRE, 37(1), 10–21.
2. Kester, W. (2009). *MT-002: What the Nyquist Criterion Means to Your Sampled Data System Design* & *MT-090: Sample-and-Hold Amplifiers / Driving SAR ADCs*. Analog Devices Tutorials.
3. Downs, R., & Oljaca, M. / Texas Instruments. (2015). *SLAA577 / SBAA229: Designing SAR ADC Drive Circuits (RC Charge-Bucket Filter Sizing and Settling Analysis)*. Application Reports.
4. Oppenheim, A. V., & Schafer, R. W. (2009). *Discrete-Time Signal Processing* (3rd ed., Chapter 4: Sampling of Continuous-Time Signals). Prentice Hall.
