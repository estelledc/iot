---
schema_version: '1.0'
id: sensor-calibration-polynomial-fit
title: 传感器校准：多项式拟合与查找表方法
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - adc-calibration-offset-gain-error
  - rtd-pt100-signal-conditioning
tags:
  - 校准
  - 多项式拟合
  - 查找表
  - NTC
  - 非线性
  - MCU
  - 传感器
---
# 传感器校准：多项式拟合与查找表方法

## 1. 工程痛点：为什么多测了 8 个标定点拟合高阶多项式，传感器在量程两端的读数反而剧烈发散失控？

绝大多数低成本物理传感器（如 NTC 负温度系数热敏电阻、金属氧化物气体传感器、热电偶、非接触红外热电堆以及大形变硅压阻桥）的原始电信号输出与待测物理量之间都呈现出强烈的**物理非线性**，甚至同时受环境温度二次耦合（Cross-Sensitivity）。在嵌入式 MCU 上把原始 ADC 码字转化为高精度物理量时，工程师最容易掉进三个数学与数值实现陷阱：
1. **高阶多项式龙格振荡（Runge's Phenomenon）与外推爆炸**：为了把 8 个等距标定点的残差压到 0，盲目上马 7 阶拉格朗日插值或高阶最小二乘多项式——结果在标定点处看似零误差，在靠近量程端点的两个标定点之间却鼓起高达 $\pm 15\%$ 的剧烈非单调反弓振荡；一旦现场输入略微超出标定区间 $2\%$，7 次幂项立刻发散到荒谬数值！
2. **范德蒙德矩阵（Vandermonde Matrix）病态与 32 位单精度 `float` 精度崩塌**：直接拿未归一化的 12-bit/16-bit 原始 ADC 码字 $x \in [0, 4095]$ 计算三次项 $a_3 x^3$：$4095^3 \approx 6.87 \times 10^{10}$，而 $a_3$ 往往小至 $10^{-10}$，在 Cortex-M4 仅 **24-bit 有效尾数（约 7 位十进制有效数字）的 IEEE 754 `float`** 中做大数加小数相消，末位精度损失殆尽！
3. **NTC Steinhart-Hart 方程代数误写或每周期狂调软浮点 `logf()`**：在无 FPU 的超低功耗 Cortex-M0 节点上每毫秒调用双精度 `log()` 解算 NTC 温度，单次转换吃掉数千个时钟周期，拖慢整个采样循环。

工程级的传感器非线性校准，核心在于掌握 **物理机理方程（如三点精确 Steinhart-Hart 解析解）、归一化低阶正交/Horner 多项式、以及有严格二阶导数误差上界保证的分段线性查找表（Piecewise-Linear LUT）** 之间的定量取舍。

---

## 2. 三条非线性标定技术路线的数学边界与资源对比

```text
原始 ADC 读数 D_raw
   │
   ├─► [路线 A: 物理机理参数标定] (如 NTC Steinhart-Hart 1/T = A + B lnR + C(lnR)^3，仅需 3 个温箱点，全温外推最稳!)
   │
   ├─► [路线 B: 归一化低阶多项式 (n <= 3)] u = (D - D_mid)/D_scale in [-1, 1] ──► Horner 嵌套乘加 y = c0 + u(c1 + u(c2 + u*c3))
   │
   └─► [路线 C: 分段线性查找表 (LUT)] 等间距索引 O(1) 或不等距二分查找 O(log M) ──► 局部线性插值 (天然保单调、绝无龙格振荡!)
```

| 评估维度 | 物理机理方程（如 Steinhart-Hart / Callendar-Van Dusen） | 归一化低阶最小二乘多项式（$n = 2 \sim 3$） | 分段线性插值查找表（LUT，$M$ 个节点） |
|----------|---------------------------------------------------------|---------------------------------------------|---------------------------------------|
| **产线单机标定点数** | **极少**（NTC 仅需 3 点，PT100 仅需 2–3 点） | 至少 $2(n+1)$ 个点（如 3 阶建议 $\ge 8$ 点防噪声过拟合） | 若曲线形状批次一致：离线建公用表 + 单机 1–2 点偏置微调 |
| **单调性与区间外安全性** | 物理上严格单调 | 阶数 $\ge 4$ 极易局部非单调，**严禁区间外推** | **100% 保持节点单调性**，端点饱和钳位绝对安全 |
| **MCU Flash / RAM 开销** | 3–4 个 `float`（$12\text{–}16\text{ B}$） | $n+1$ 个系数（$16\text{ B}$）+ 温度交叉项（二维 6 系数 $24\text{ B}$） | $M = 33 \sim 129$ 个 `int16_t` 常量存 Flash（$66\text{–}258\text{ B}$，零 RAM） |
| **Cortex-M0 执行周期** | 较慢（含软件 `logf` 与除法，约 $600\text{–}1500\text{ cyc}$） | **极快**（Q16 定点 3 阶 Horner 仅需 **$\sim 25\text{ cyc}$**） | **最快**（$2^k$ 等步长移位寻址 + 1 次乘加右移仅 **$\sim 12\text{ cyc}$**！） |

---

## 3. 核心数学推导与两套不跳步手算算例

### 3.1 算例一：NTC 热敏电阻三点 Steinhart-Hart 精确代数解与分压灵敏度最优匹配

NTC 热敏电阻在 $-40\,^\circ\text{C} \sim +150\,^\circ\text{C}$ 宽温区内的行业黄金标准是消去了二次项的三参数 **Steinhart-Hart 方程**（残差 $< \pm 0.02\,^\circ\text{C}$，远优于在宽温区误差高达 $0.5\text{–}1.5\,^\circ\text{C}$ 的单 $B$ 值指数近似）：

$$\frac{1}{T} = A + B \ln R + C (\ln R)^3$$

其中 $T$ 为开尔文绝对温度（$T = t_{^\circ\text{C}} + 273.15\text{ K}$），$R$ 为实测欧姆阻值。

**严格无错的三点标定闭式代数解**（切勿误套用于 $1, x, x^2$ 二次多项式的普通范德蒙德行列式！）：
在低、中、高三个标准恒温槽测得 $(T_1, R_1), (T_2, R_2), (T_3, R_3)$，令 $L_i = \ln R_i$，$Y_i = 1 / T_i$（$i=1,2,3$）。构造一阶差商 $\gamma_2 = \frac{Y_2 - Y_1}{L_2 - L_1}$ 与 $\gamma_3 = \frac{Y_3 - Y_1}{L_3 - L_1}$。利用立方差恒等式 $\frac{L_k^3 - L_1^3}{L_k - L_1} = L_k^2 + L_1 L_k + L_1^2$，两差商相减直接消去 $B$，得到 100% 精确的解析公式：

$$C = \left(\frac{\gamma_3 - \gamma_2}{L_3 - L_2}\right) (L_1 + L_2 + L_3)^{-1}, \qquad B = \gamma_2 - C\left(L_1^2 + L_1 L_2 + L_2^2\right), \qquad A = Y_1 - L_1\left(B + C L_1^2\right)$$

**代入 $10\text{ k}\Omega$ NTC（标称 $B_{25/85} \approx 3950\text{ K}$）三点实测值手算**：
- 点 1（冰水点 $0.00\,^\circ\text{C}$，$T_1 = 273.15\text{ K}$）：$R_1 = 32{,}650\ \Omega \implies L_1 = 10.39360,\ Y_1 = 3.660992 \times 10^{-3}\text{ K}^{-1}$；
- 点 2（常温点 $25.00\,^\circ\text{C}$，$T_2 = 298.15\text{ K}$）：$R_2 = 10{,}000\ \Omega \implies L_2 = 9.21034,\ Y_2 = 3.354016 \times 10^{-3}\text{ K}^{-1}$；
- 点 3（高温点 $50.00\,^\circ\text{C}$，$T_3 = 323.15\text{ K}$）：$R_3 = 3{,}603\ \Omega \implies L_3 = 8.18952,\ Y_3 = 3.094538 \times 10^{-3}\text{ K}^{-1}$。

逐项手算：
1. $\gamma_2 = \frac{(3.354016 - 3.660992) \times 10^{-3}}{9.21034 - 10.39360} = \frac{-3.06976 \times 10^{-4}}{-1.18326} = 2.59432 \times 10^{-4}$；
2. $\gamma_3 = \frac{(3.094538 - 3.660992) \times 10^{-3}}{8.18952 - 10.39360} = \frac{-5.66454 \times 10^{-4}}{-2.20408} = 2.57002 \times 10^{-4}$；
3. $L_1 + L_2 + L_3 = 27.79346$，$L_3 - L_2 = -1.02082$：

    $$C = \frac{(2.57002 - 2.59432) \times 10^{-4}}{-1.02082 \times 27.79346} = \frac{-2.430 \times 10^{-6}}{-28.3721} \approx \mathbf{8.565 \times 10^{-8}\text{ K}^{-1}}$$

4. $L_1^2 + L_1 L_2 + L_2^2 = 108.027 + 95.729 + 84.830 = 288.586$：

    $$B = 2.59432 \times 10^{-4} - 8.565 \times 10^{-8} \times 288.586 \approx \mathbf{2.3471 \times 10^{-4}\text{ K}^{-1}}$$

5. $A = 3.660992 \times 10^{-3} - 10.39360 \times \bigl(2.3471 \times 10^{-4} + 8.565 \times 10^{-8} \times 108.027\bigr) \approx \mathbf{1.1253 \times 10^{-3}\text{ K}^{-1}}$。
- **反代入 $37.00\,^\circ\text{C}$ 人体体温点校验（真值阻值 $R = 6{,}017\ \Omega \implies \ln R = 8.70234$）**：
    $\frac{1}{T} = 1.1253\times 10^{-3} + 2.3471\times 10^{-4}(8.70234) + 8.565\times 10^{-8}(659.03) = 3.22430 \times 10^{-3}\text{ K}^{-1} \implies T = 310.145\text{ K} = \mathbf{36.995\,^\circ\text{C}}$，误差仅 **$0.005\,^\circ\text{C}$**！

### 3.2 算例二：分段线性查找表（LUT）需要多少个节点才能保证插值误差 $< 0.05\,^\circ\text{C}$？

不需要猜“建 16 个点还是 256 个点”！由数值分析余项定理，对光滑函数 $f(x)$ 在步长为 $h = \Delta x$ 的相邻两节点间做线性弦插值，其最大插值截断误差上界严格为：

$$\lvert E_{\text{LUT, max}} \rvert \le \frac{h^2}{8} \max_{x \in [a, b]} \lvert f''(x) \rvert$$

对串联 $R_{\text{ref}} = 10\text{ k}\Omega$ 接入 12-bit 比例式 ADC（注意：**供电与基准同源 $V_{\text{REF+}} = V_{\text{div}}$ 时，$D = 4095 \frac{R_{\text{NTC}}}{R_{\text{ref}} + R_{\text{NTC}}}$ 完全消去了电源电压波动！**）的 NTC 测温曲线 $T(D)$：在 $-20\,^\circ\text{C} \sim +85\,^\circ\text{C}$ 工作区间（对应码字 $D \in [400,\ 3650]$）内，离线求导可得曲线二阶导数峰值发生在拐弯最急的低温端，$\max \lvert T''(D) \rvert \approx 8.5 \times 10^{-5}\ ^\circ\text{C}/\text{LSB}^2$。若要求查表插值本身引入的数学误差 $\le 0.05\,^\circ\text{C}$：

$$\frac{h^2}{8} \times 8.5 \times 10^{-5} \le 0.05 \implies h \le \sqrt{\frac{0.40}{8.5 \times 10^{-5}}} \approx \mathbf{68.6\text{ LSB}}$$

若为实现 **$O(1)$ 免二分搜索直接移位寻址**，令网格步长为 2 的幂次 **$h = 64\text{ LSB}$（即 `idx = D >> 6`，覆盖 $0..4095$ 全域仅需 $64 + 1 = \mathbf{65\text{ 个节点}}$）**：
- 最大插值误差仅为 $\frac{64^2}{8} \times 8.5 \times 10^{-5} \approx \mathbf{0.0435\,^\circ\text{C}}$；
- 整个查找表仅占 $65 \times 2\text{ Bytes} = \mathbf{130\text{ Bytes}}$ Flash，Cortex-M0 执行一次仅需 **1 次右移取下标 + 1 次整数乘法 + 1 次右移 6 位（免除法！）**！

---

## 4. 生产级 C 实现：$O(1)$ 零除法幂次步长 LUT 与中心归一化 Horner 多项式

```c
#include <stdint.h>

/* 1. 极致速度 O(1) 免二分查找、免除法分段线性插值（适合 12-bit ADC 0..4095，步长 h = 64 = 2^6）：
 * lut_deci_c[0..64] 存放离线由精确 Steinhart-Hart 算好的 65 个节点温度（单位 0.01 degC，如 25.00C = 2500） */
int16_t lut65_fast_interp_q6(const int16_t lut_deci_c[65], uint16_t adc_12b) {
    if (adc_12b >= 4095U) {
        return lut_deci_c[64];
    }
    uint32_t idx  = (uint32_t)adc_12b >> 6U;       /* 0 .. 63，单周期取段号 */
    int32_t  frac = (int32_t)(adc_12b & 0x3FU);    /* 0 .. 63，段内余数 */
    int32_t  y0   = (int32_t)lut_deci_c[idx];
    int32_t  y1   = (int32_t)lut_deci_c[idx + 1U];

    /* 线性插值 y0 + (y1 - y0) * frac / 64，加 32 实现四舍五入，全程零浮点、零硬件除法！ */
    return (int16_t)(y0 + (((y1 - y0) * frac + 32) >> 6));
}

/* 2. 二维温度-压力交叉补偿二元多项式（硅压阻传感器标配，输入先中心归一化至 [-1.0f, +1.0f] 防浮点精度坍缩！）：
 * P_cal = (c00 + c01*t + c02*t^2) + u_p * (c10 + c11*t + c12*t^2) + u_p^2 * (c20 + c21*t) */
typedef struct {
    float p_mid, p_inv_span; /* u_p = (raw_p - p_mid) * p_inv_span  in [-1, 1] */
    float t_mid, t_inv_span; /* u_t = (raw_t - t_mid) * t_inv_span  in [-1, 1] */
    float c0[3];             /* 零点温漂多项式: c00, c01, c02 */
    float c1[3];             /* 灵敏度温漂多项式: c10, c11, c12 */
    float c2[2];             /* 二阶压力非线性及温漂: c20, c21 */
} pressure_2d_cal_t;

float pressure_eval_2d_normalized(const pressure_2d_cal_t *m, float raw_p, float raw_t) {
    float ut = (raw_t - m->t_mid) * m->t_inv_span;
    float up = (raw_p - m->p_mid) * m->p_inv_span;
    /* 边界安全钳位，绝对禁止多项式飞出标定框 [-1.1, +1.1] 外推爆炸！ */
    if (ut >  1.1f) ut =  1.1f;
    if (ut < -1.1f) ut = -1.1f;
    if (up >  1.1f) up =  1.1f;
    if (up < -1.1f) up = -1.1f;

    /* 二维嵌套 Horner 法：仅需 8 次单精度 FMA 乘加指令 */
    float k0 = m->c0[0] + ut * (m->c0[1] + ut * m->c0[2]);
    float k1 = m->c1[0] + ut * (m->c1[1] + ut * m->c1[2]);
    float k2 = m->c2[0] + ut * m->c2[1];
    return k0 + up * (k1 + up * k2);
}
```

---

## 5. 真实失效边界与产线标定防坑准则

1. **NTC 自热效应（Self-Heating Dissipation Constant $\delta_{\text{th}}$）毁掉毫度级标定**：
    很多工程师为了提高分压信噪比，给 $10\text{ k}\Omega$ NTC 用 $3.3\text{ V}$ 常通供电并配 $2.2\text{ k}\Omega$ 小上拉电阻。在 $25\,^\circ\text{C}$ 时流过 NTC 的电流产生的焦耳功耗为 $P = I^2 R_{\text{NTC}} = \left(\frac{3.3}{12200}\right)^2 \times 10000 \approx \mathbf{0.73\text{ mW}}$。一颗微型 0402/0603 贴片 NTC 在静止空气中的耗散系数仅为 $\delta_{\text{th}} \approx 1.5\text{ mW}/^\circ\text{C}$——**单单这 $0.73\text{ mW}$ 测量电流自己就把热敏电阻烧高了 $+0.49\,^\circ\text{C}$**，你后面 Steinhart-Hart 算到小数点后三位全成了自欺欺人！**工程正解**：用 MCU 的一个 GPIO 推挽输出给 NTC 分压桥顶部供电（同时将该电源节点接 ADC `VREF+` 或只读比例），每次仅在 ADC 闭合采样的 **$50\ \mu\text{s}$ 窗口内拉高供电**，采样完立即拉低断电，平均自热功率直降 $1000$ 倍以上归零，同时省掉 $330\ \mu\text{A}$ 休眠待机电流！
2. **迟滞（Hysteresis）是任何单值函数标定都无法消除的硬天花板**：
    高分子电容式湿度传感器、应变片粘贴胶层或弹性膜片压力传感器在“升压行程 $0 \to 100\text{ kPa}$”与“降压行程 $100 \to 0\text{ kPa}$”中走的是两条不重合的闭合磁滞/粘弹性环（典型机械迟滞 $0.05\%\text{–}0.5\%\text{ FS}$）。由于多项式 $y = P(x)$ 和一维 LUT 都是无记忆单值映射，**产线标定如果在单向快速升温未达热平衡时草率采点，会把热滞后硬编进校准系数里**。温箱多点标定必须在每一温度台阶恒温浸泡至 $\lvert dR/dt \rvert$ 低于噪声底后再取双行程均值。

---

## 参考文献

[1] J. S. Steinhart and S. R. Hart, "Calibration curves for thermistors," *Deep-Sea Research and Oceanographic Abstracts*, vol. 15, no. 4, pp. 497–503, Aug. 1968.  
[2] Stanford Research Systems (SRS), *Thermistor Calibration and the Steinhart-Hart Equation*, Application Note AN-1, Rev. 2, 2015 (Exact Three-Point Algebraic Solution).  
[3] Analog Devices (W. Kester), *Sensor Signal Conditioning: Linearization and Calibration Techniques (MT-004 / Bridge & Thermistor Conditioning)*, Analog Devices Technical Reference, 2009.  
[4] Texas Instruments, *PGA309 / Sensor Signal Conditioner Two-Dimensional Temperature & Nonlinearity Polynomial Calibration Guide*, User's Guide SBOU024B, 2011.  
[5] BIPM, IEC, IFCC, ILAC, ISO, IUPAC, IUPAP, and OIML, *Evaluation of Measurement Data — Guide to the Expression of Uncertainty in Measurement (GUM, JCGM 100:2008)*, 2008.
