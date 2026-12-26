---
schema_version: '1.0'
id: active-filter-butterworth-chebyshev
title: 有源滤波器Butterworth与Chebyshev拓扑对比
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 16
prerequisites:
  - anti-aliasing-filter-design
  - signal-conditioning-amplifier-filter
tags:
  - 有源滤波
  - Butterworth
  - Chebyshev
  - Sallen-Key
  - MFB
  - 抗混叠
  - 信号调理
---

# 有源滤波器Butterworth与Chebyshev拓扑对比

在传感器模拟前端（AFE）中，如果只把多节无源一阶 RC 网络直接串接起来，后级阻抗会加载前级电容，把整体极点全部挤压在负实轴上（等效品质因数 $Q < 0.5$），导致通带边缘提前严重滚降、过渡带松垮无力；而若为了不用运放改用无源 LC 电感，在几百赫兹至几十千赫兹的传感器频段内电感体积高达数厘米且极易拾取工频磁场噪声。

**有源 RC 滤波器**利用运算放大器的高输入阻抗、低输出阻抗及有源正/负反馈网络，在无需电感的前提下合成复共轭极点（$Q > 0.5$），实现陡峭的频率选择。工程选型时面临两层正交决策：第一层是**传递函数逼近策略**（**Butterworth 最大平坦幅度**、**Chebyshev Type I 等纹波陡过渡带**，还是 **Bessel 恒群延迟无过冲**）；第二层是**单运放二阶电路拓扑**（**Sallen-Key** 还是 **多重反馈 MFB**）。

---

## 1. 三类全极点逼近函数的数学本质与频域/时域权衡

将角频率对通带特征截止角频率 $\omega_c = 2\pi f_c$ 归一化为 $\Omega = \omega / \omega_c$，任何 $n$ 阶全极点（无有限传输零点）归一化低通原型在阻带远端（$\Omega \gg 1$）的渐近滚降斜率均为 $-20n\text{ dB/decade}$（$-6.02n\text{ dB/octave}$），但它们在**通带平坦度、近阻带过渡陡度与脉冲瞬态振铃**上的极点摆位完全不同。

### 1.1 Butterworth（巴特沃斯）：通带最大平坦幅度响应

$n$ 阶 Butterworth 滤波器的幅频平方函数定义为：

$$
|H_{\text{BW}}(j\Omega)|^2 = \frac{1}{1 + \Omega^{2n}}
$$

- **极点几何与平坦性**：在 $\Omega = 0$ 处，$|H_{\text{BW}}(j\Omega)|$ 对 $\Omega$ 的前 $(2n - 1)$ 阶导数恒等于零，通带内单调无任何纹波；所有阶数在 $\Omega = 1$ 处严格交于 $-3.01\text{ dB}$（$|H| = 1/\sqrt{2}$）。其左半 $s$ 平面极点均匀分布在半径为 $1$ 的左半单位圆上：

    $$
    p_k = \exp\!\left(j\pi \frac{2k + n - 1}{2n}\right), \qquad k = 1, 2, \dots, n
    $$

- **工程定位**：当被测信号幅值本身就是计量目标（例如振动加速度 RMS 值或电能谐波幅值测量，不能容忍不同频率在通带内有几个百分点的增益起伏）时，Butterworth 是首选基线。

### 1.2 Chebyshev Type I（切比雪夫 I 型）：拿通带可控等纹波换陡峭过渡带

$n$ 阶 Chebyshev Type I 低通牺牲通带单调性，允许通带 $|\Omega| \le 1$ 内存在峰峰值严格受控为 $\delta_p\text{ (dB)}$ 的等幅波纹，从而将极点压向虚轴附近的左半椭圆上，换取同阶全极点滤波器中**最陡峭的过渡带衰减**：

$$
|H_{\text{CH}}(j\Omega)|^2 = \frac{1}{1 + \varepsilon^2 T_n^2(\Omega)}, \qquad \varepsilon = \sqrt{10^{\delta_p / 10} - 1}
$$

其中 $T_n(\Omega)$ 为 $n$ 阶切比雪夫多项式：当 $|\Omega| \le 1$ 时 $T_n(\Omega) = \cos(n \arccos \Omega) \in [-1, 1]$；当 $|\Omega| > 1$ 时 $T_n(\Omega) = \cosh(n \operatorname{arccosh}\Omega)$ 呈指数级暴涨（首项系数高达 $2^{n-1} \Omega^n$）。因此在阻带中 Chebyshev Type I 比同阶 Butterworth 额外多赚出的渐近衰减量为：

$$
\Delta A_{\text{extra}} \approx 20\log_{10}\!\left(2^{n-1} \varepsilon\right)\text{ dB}
$$

> **两个极易踩坑的 Chebyshev 数据手册定义细节**：
> 1. **$\Omega = 1$ 不是 $-3\text{ dB}$ 截止点！** 标准 Chebyshev 公式中 $\omega_c$（$\Omega = 1$）定义的是**通带纹波边界频率**（即幅值跌至 $-\delta_p\text{ dB}$ 的最后一个纹波谷点，例如 $0.5\text{ dB}$ Chebyshev 在 $\Omega = 1$ 处衰减仅为 $-0.5\text{ dB}$，其真正的 $-3\text{ dB}$ 频率位于更外侧的 $\Omega_{3\text{dB}} = \cosh\!\left(\frac{1}{n}\operatorname{arccosh}\frac{1}{\varepsilon}\right) > 1$）。
> 2. **偶数阶在直流（$\Omega = 0$）存在固有增益凹陷**：奇数阶满足 $T_n(0) = 0 \implies |H(0)| = 1$（$0\text{ dB}$）；而**偶数阶**（如 2 阶、4 阶）满足 $T_n^2(0) = 1 \implies |H(0)| = \frac{1}{\sqrt{1 + \varepsilon^2}}$（即在直流 $\omega = 0$ 处输出就已经低了 $-\delta_p\text{ dB}$，对 $0.5\text{ dB}$ 纹波相当于直流幅值只有 $0.9441$，产生 $-5.59\%$ 直流增益偏移！直流精密传感器若误用偶数阶 Chebyshev 未做标定会直接引入固定比例误差）。

### 1.3 Bessel（贝塞尔）参照系与三者 4 阶定量横向对比

当输入是**心电 R 波尖峰、光电脉搏波（PPG）或冲击锤时域脉冲**时，关心的不是频域幅度陡度，而是不同频率分量穿过滤波器时的**群延迟 $\tau_g(\omega) = -\frac{d\phi(\omega)}{d\omega}$ 是否恒定**。若群延迟随频率剧烈跳变（高 $Q$ 极点的通病），方波或尖峰边缘就会分裂出严重的过冲与阻尼振铃（Ringing）。**Bessel-Thomson 滤波器**专一优化 $\omega = 0$ 处的群延迟最大平坦度，代价是过渡带滚降最慢。

以 **4 阶归一化低通（级联两节二阶节 Biquad，标称截止 $f_c = 1\text{ kHz}$）**对比四组硬核指标（注：表中截止均统一折算或标明定义）：

| 逼近类型 | 通带波动 (幅度误差) | $2 f_c$ ($2\text{ kHz}$) 处衰减 | 二阶节级联品质因数 $(Q_1,\; Q_2)$ | 单位阶跃响应过冲 | 核心适用场景 |
|----------|---------------------|---------------------------------|-----------------------------------|------------------|--------------|
| **Bessel (4 阶)** (`-3 dB` @ $1\text{ kHz}$) | $0\text{ dB}$ (单调) | $\approx -14.0\text{ dB}$ | $Q_1 = 0.522,\; Q_2 = 0.806$ | **$0.84\%$**（几无振铃） | ECG/PPG 生理波形、超声脉冲包络、高速多路复用快速建立 |
| **Butterworth (4 阶)** (`-3 dB` @ $1\text{ kHz}$) | $0\text{ dB}$ (最大平坦) | $-24.1\text{ dB}$ | $Q_1 = 0.541,\; Q_2 = 1.307$ | $10.8\%$ | 绝大多数工业电压/电流/振动有效值抗混叠标准默认选型 |
| **Chebyshev I ($0.5\text{ dB}$ 纹波, 4 阶)** (`-0.5 dB` @ $1\text{ kHz}$) | $0.5\text{ dB}$ ($\sim 5.6\%$) | **$-33.9\text{ dB}$** | $Q_1 = 0.785,\; Q_2 = 3.559$ | $21.2\%$（明显振铃） | 采样率受限的窄过渡带频域频谱分析（后接数字补偿或仅看 FFT 峰值） |
| **Chebyshev I ($1.0\text{ dB}$ 纹波, 4 阶)** (`-1.0 dB` @ $1\text{ kHz}$) | $1.0\text{ dB}$ ($\sim 10.9\%$) | **$-37.4\text{ dB}$** | $Q_1 = 0.929,\; Q_2 = 4.593$ | $24.8\%$（长时衰减振荡） | 强带外单频干扰（如开关载波）硬隔离，严禁用于时域阈值触发电路 |

---

## 2. 二阶有源电路拓扑对比：Sallen-Key vs 多重反馈（MFB）

高阶有源滤波器绝不直接搭单运放高阶网（元件容差灵敏度随阶数指数爆炸），而是因式分解为若干个**二阶标准节（Biquad）**（奇数阶再加一节一阶 RC）逐级级联（且工程上通常把**低 $Q$ 节放前级、高 $Q$ 节放后级**或按动态范围防止前级尖峰饱和）：

$$
H_{\text{biquad}}(s) = \frac{H_0 \omega_0^2}{s^2 + \frac{\omega_0}{Q} s + \omega_0^2}
$$

实现这一二阶传递函数最主流的两种单运放拓扑是 **Sallen-Key** 与 **多重反馈（Multiple-Feedback, MFB）**：

```
[1. 单位增益 Sallen-Key 同相二阶低通]            [2. 多重反馈 (MFB) 反相二阶低通]
             ┌───────── C1 ─────────┐                       ┌────── R2 (反馈直流增益) ─────┐
             │                      │                       │                              │
Vin ──[ R1 ]─┴─[ R2 ]─┬────(+)      │         Vin ──[ R1 ]──┴──┬──[ R3 ]──┬────(-)         │
                      │     │\      │                          │          │     │\         │
                     C2     │ >─────┴──► Vout                 C1         C2     │ >────────┴──► Vout
                      │  ┌─(-)                                 │          └─────┤          │
                     GND └─────────────┘                      GND          (+)──│──► GND
```

### 2.1 精确传递函数与一个常被忽视的“高频阻带穿通（Feedthrough）”缺陷

1. **Sallen-Key 低通**（以最稳健的单位增益 $K = 1$ 为例，省去两颗增益反馈电阻的失配误差）：

    $$
    H_{\text{SK}}(s) = \frac{1}{R_1 R_2 C_1 C_2 s^2 + C_2 (R_1 + R_2) s + 1} \implies \omega_0 = \frac{1}{\sqrt{R_1 R_2 C_1 C_2}}, \quad Q = \frac{\sqrt{R_1 R_2 C_1 C_2}}{C_2 (R_1 + R_2)}
    $$

    - **致命高频阻带失效**：观察上方左图，反馈电容 $C_1$ 直接跨接在内部节点与运放输出端 `Vout` 之间。在低频段运放闭环输出阻抗 $Z_{\text{out}} \approx 0\text{ }\Omega$，能牢牢钳住 `Vout`；但当外部射频或开关电源噪声频率升高到超过运放增益带宽积（$f > f_{\text{GBW}}$）时，运放失去开环增益，其开环输出阻抗攀升至几十至几百欧姆（且呈感性），高频干扰便会顺着 $R_1 \to C_1$ **绕过运放直接前馈泄漏到输出端**！实测 Sallen-Key 在 $> 1\text{ MHz}$ 处衰减不仅不再按 $-40\text{ dB/dec}$ 下降，反而会反弹回升到 $-30\text{ dB}$ 左右。因此 **Sallen-Key 输出端或输入端必须串联一节无源一阶 RC 压制兆赫兹以上穿通**。
2. **MFB 多重反馈反相低通**：

    $$
    H_{\text{MFB}}(s) = \frac{-R_2 / R_1}{R_2 R_3 C_1 C_2 s^2 + C_2 \left(R_3 + R_2 + \frac{R_2 R_3}{R_1}\right) s + 1}
    $$

    其中直流反相增益 $H_0 = -R_2 / R_1$，$\omega_0 = \frac{1}{\sqrt{R_2 R_3 C_1 C_2}}$。
    - **天然无高频穿通**：观察右图，输入节点之后的接地电容 $C_1$ 直接把超过运放带宽的超高频噪声旁路入地，而运放同相端死死接地，高频阻带一直维持单调深衰减。此外，当二阶节 $Q > 2$（如 4 阶/6 阶 Chebyshev 高 $Q$ 节）时，Sallen-Key 若设同相增益 $K > 1$，其 $Q$ 值对电阻容差的相对灵敏度 $S_K^Q \propto Q$ 极易引发自激振荡（$K \ge 3$ 在等阻容下直接右半平面发散），而 MFB 的元件灵敏度显著更低。

| 选型维度 | **Sallen-Key（重点推荐 $K=1$ 单位增益型）** | **多重反馈 MFB（反相型）** |
|----------|---------------------------------------------|----------------------------|
| **输入阻抗与极性** | **极高**（适合直接接传感器或分压源），同相不翻转 | 等于 $R_1$（对前级有负载效应），反相 $-180^\circ$ |
| **精密 $K=1$ 增益精度** | **极准**（无增益电阻误差，仅受运放微伏级 $V_{OS}$ 影响） | 直流增益 $-R_2/R_1$ 受两颗电阻容差与温漂限制 |
| **适用 $Q$ 值区间** | 最适合 **$Q \le 2$**（如 Butterworth / Bessel 各级） | 适合 **$Q \in [1, 15]$**（高阶 Chebyshev 高 $Q$ 节首选） |
| **高频（$> f_{\text{GBW}}$）阻带表现** | 存在 **$C_1$ 高频前馈穿通反弹**，需配无源 RC 后置 | $C_1$ 对地旁路，高频阻带抑制干净 |

---

## 3. 不跳步手算算例：4 阶 $1\text{ kHz}$ 抗混叠滤波器双方案设计对比

**工程任务**：某旋转机械加速度传感器有效频带 $0\text{–}1\text{ kHz}$，后接采样率 $f_s = 8\text{ kSPS}$ 的 12 位 SAR ADC（奈奎斯特折叠边界 $f_s / 2 = 4\text{ kHz}$，第一混叠入带边界 $f_s - f_c = 7\text{ kHz}$），要求用一颗双运放芯片（2 个二阶节）构建 4 阶有源低通滤波器。

### 3.1 阻带抑制核算：Butterworth vs $0.5\text{ dB}$ Chebyshev

1. **4 阶 Butterworth**（$\Omega_c = 1$ 为 $-3\text{ dB}$ 点）：
    - 在 $f = 4\text{ kHz}$（$\Omega = 4$）：$A = -10\log_{10}(1 + 4^8) = -10\log_{10}(65537) = \mathbf{-48.16\text{ dB}}$；
    - 在 $f = 7\text{ kHz}$（$\Omega = 7$）：$A = -10\log_{10}(1 + 7^8) = -10\log_{10}(5{,}764{,}802) = \mathbf{-67.61\text{ dB}}$。
2. **4 阶 Chebyshev Type I（$\delta_p = 0.5\text{ dB}, \varepsilon = 0.3493$，$\Omega_c = 1$ 为 $-0.5\text{ dB}$ 纹波边）**：
    4 阶多项式 $T_4(\Omega) = 8\Omega^4 - 8\Omega^2 + 1$：
    - 在 $f = 4\text{ kHz}$（$\Omega = 4$）：$T_4(4) = 8(256) - 8(16) + 1 = 1921$，

        $$
        A(4\text{ kHz}) = -10\log_{10}\!\left(1 + 0.3493^2 \times 1921^2\right) = -10\log_{10}(450{,}300) = \mathbf{-56.54\text{ dB}}
        $$

    - 在 $f = 7\text{ kHz}$（$\Omega = 7$）：$T_4(7) = 8(2401) - 8(49) + 1 = 18{,}817$，

        $$
        A(7\text{ kHz}) = -10\log_{10}\!\left(1 + 0.3493^2 \times 18{,}817^2\right) = \mathbf{-76.36\text{ dB}}
        $$

    可见在完全相同的 2 运放 BOM 成本下，$0.5\text{ dB}$ Chebyshev 在整个混叠带多提供了 **$8.4\text{–}8.8\text{ dB}$** 衰减（直接把 $7\text{ kHz}$ 以上的混叠残余压进 12 位 ADC 的 $74\text{ dB}$ 噪底之下），代价是通带内有 $\pm 2.8\%$ 幅度起伏。

### 3.2 4 阶单位增益 Sallen-Key Butterworth 阻容元件计算

对于 $K = 1$ 的单位增益 Sallen-Key 二阶节，令两颗电阻相等 $R_1 = R_2 = R$，代入第 2.1 节公式立刻得到简洁闭式解：

$$
Q = \frac{1}{2}\sqrt{\frac{C_1}{C_2}} \implies C_1 = 4 Q^2 C_2, \qquad R = \frac{1}{2\pi f_0 \sqrt{C_1 C_2}} = \frac{1}{4\pi Q f_0 C_2}
$$

查标准 4 阶 Butterworth 极点分解表：两节固有频率相同 $f_{0,1} = f_{0,2} = f_c = 1000\text{ Hz}$，品质因数分别为 $Q_1 = 0.5412$、$Q_2 = 1.3066$（注意电容必须选 **C0G/NP0 材质 $\pm 5\%$ 或 $\pm 1\%$**，严禁用随偏压容值暴跌 $50\%$ 的 X7R/Y5V！）：
- **第 1 节（低 $Q_1 = 0.5412$）**：选定标准电容 $C_{2,a} = 10\text{ nF}$：
    - $C_{1,a} = 4 \times 0.5412^2 \times 10\text{ nF} = 11.72\text{ nF}$（取 E24 标准 $10\text{ nF} \parallel 1.8\text{ nF} = 11.8\text{ nF}$）；
    - $R_a = \frac{1}{2\pi \times 1000 \times \sqrt{11.8\text{ nF} \times 10\text{ nF}}} \approx 14.66\text{ k}\Omega$（取 $1\%$ E96 标准值 **$14.7\text{ k}\Omega$**，实算 $f_0 = 997.4\text{ Hz}, Q = 0.543$）。
- **第 2 节（高 $Q_2 = 1.3066$）**：选定标准电容 $C_{2,b} = 4.7\text{ nF}$：
    - $C_{1,b} = 4 \times 1.3066^2 \times 4.7\text{ nF} = 32.10\text{ nF}$（取标准 **$33\text{ nF}$**，反算精确匹配的 $Q = 0.5\sqrt{33/4.7} = 1.325$，误差仅 $1.4\%$）；
    - $R_b = \frac{1}{2\pi \times 1000 \times \sqrt{33\text{ nF} \times 4.7\text{ nF}}} \approx 12.78\text{ k}\Omega$（取 $1\%$ E96 标准值 **$12.7\text{ k}\Omega$**，实算 $f_0 = 1006\text{ Hz}$）。

---

## 4. 运放带宽限制与真实失效边界

1. **运放有限增益带宽积（GBW）引发的 $Q$ 值恶化（$Q$-Enhancement）**：运放的闭环相移会在极点频率 $f_0$ 附近削弱阻尼，把实际品质因数推高为 $Q_{\text{actual}} \approx \frac{Q_{\text{ideal}}}{1 - 2 Q_{\text{ideal}} f_0 / f_{\text{GBW}}}$。工程硬门禁要求每节运放满足：

    $$
    f_{\text{GBW}} \ge 100 \cdot K \cdot Q_{\text{max}} \cdot f_0
    $$

    例如若用 4 阶 $1\text{ dB}$ Chebyshev 做 $f_0 = 25\text{ kHz}$ 超声滤波（$Q_2 = 4.59$），所需运放 $\mathrm{GBW} \ge 100 \times 1 \times 4.59 \times 25\text{ kHz} \approx 11.5\text{ MHz}$！此时若误用廉价的 LM358（$\mathrm{GBW} \approx 0.7\text{–}1\text{ MHz}$），极点不仅严重左偏坍缩，通带边缘还会隆起高达 $+6\text{ dB}$ 的伪谐振尖峰。
2. **使用 X7R 贴片电容导致大信号谐波失真（THD 崩塌）**：多类 II 类铁电陶瓷电容（X7R / X5R）的介电常数随外加瞬时电压剧烈变化（电压系数效应）。拿 X7R 充当滤波电容 $C_1, C_2$ 时，$R C(v)$ 时间常数随正弦波波峰波谷周期性调制，会把系统的二次/三次谐波失真从 $-100\text{ dB}$ 恶化到 **$-55\text{ dB}$**，彻底毁掉 16 位 ADC 的动态范围。**所有信号路径滤波电容必须锁定 C0G / NP0 陶瓷或聚丙烯薄膜电容（PPS/PP）**。
3. **多路模拟开关（MUX）放在有源滤波器之前引发通道串扰**：4 阶 Chebyshev 滤波器的 $0.1\%$ 阶跃建立时间长达 $t_{\text{settle}} \approx \frac{3\text{–}5}{f_c}$。若把 8 选 1 模拟开关放在 $100\text{ Hz}$ 低通滤波器**前面**并以每秒 1000 次的速度轮询切换通道，储能电容 $C_1, C_2$ 根本来不及建立，采到的全是前一个通道残留电荷的混合过渡态！多路切换系统的抗混叠滤波器必须每通道独立置于 MUX 之前，MUX 之后仅放微秒级建立的宽带 ADC 驱动 RC 网络。

---

## 参考文献

1. Van Valkenburg, M. E. (1982). *Analog Filter Design*. Holt, Rinehart and Winston / Oxford University Press.
2. Karki, J. / Texas Instruments. (2000, Rev. 2023). *SLOA049D: Analysis of the Sallen-Key Architecture* & *SLOA088: Active Filter Design Techniques*. Application Reports.
3. Zumbahlen, H. (2008). *Linear Circuit Design Handbook* (Chapter 8: Analog Filters; MT-220 / MT-222 Tutorials). Analog Devices / Newnes.
4. Williams, A. B., & Taylor, F. J. (2006). *Electronic Filter Design Handbook* (4th ed.). McGraw-Hill.
