---
schema_version: '1.0'
id: adc-resolution-snr-enob
title: ADC分辨率/SNR/ENOB有效位数深度解析
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - adc-sar-vs-sigma-delta
  - oversampling-noise-shaping-adc
tags:
  - ADC
  - SNR
  - ENOB
  - SINAD
  - 量化噪声
  - 过采样
  - 噪声预算
---

# ADC分辨率/SNR/ENOB有效位数深度解析

翻开一颗称重或工业采集 ADC 的数据手册首页，标题往往醒目印着 **“24-Bit Sigma-Delta ADC”**；但翻到第 8 页的噪声性能表就会发现，在 $1\text{ kSPS}$、增益 $G=1$ 下它的有效分辨率只有 $20.5\text{ bits}$，无闪烁（无噪声跳码）分辨率更只有 **$17.8\text{ bits}$**；而如果换一颗成本几毛钱的消费级 24 位桥式芯片，在 $80\text{ SPS}$ 下无跳码有效位甚至跌到不足 **$14.5\text{ bits}$**——最后近 10 个二进制比特在每次读取时全是随机翻转的热噪声与闪烁噪声。

**标称分辨率 $N$ 仅仅代表数字总线吐出的二进制数据字宽（序列化格式），绝不代表物理可信精度**。要科学评估或自测一条模拟采集链路到底能分辨多微弱的物理信号，必须厘清两条并行技术体系：**面向交流动态波形的 IEEE Std 1241 频域指标链（$\mathrm{SNR} \to \mathrm{THD} \to \mathrm{SINAD} \to \mathrm{ENOB}$）**，以及**面向直流精密传感的时域直方图指标链（有效分辨率 vs 无噪声分辨率）**。

---

## 1. 理想 ADC 量化信噪比 $\mathrm{SNR} = 6.02N + 1.76\text{ dB}$ 的完整推导与成立边界

设理想 $N$ 位均匀量化 ADC 的满量程输入峰峰值跨度为 $\mathrm{FSR}$（例如单端 $[0, V_{\text{REF}}]$ 或差分 $[-V_{\text{REF}}/2, +V_{\text{REF}}/2]$），共有 $2^N$ 个量化台阶，则最小量化步长（$1\text{ LSB}$）为：

$$
\Delta = 1\text{ LSB} = \frac{\mathrm{FSR}}{2^N}
$$

### 1.1 量化噪声均方根与满量程正弦波功率推导

1. **量化噪声均方功率（Bennett 白噪声假设）**：当输入信号跨越大量量化台阶且与采样时钟非谐波锁定时，四舍五入量化误差 $e = V_{\text{quant}} - V_{\text{in}}$ 在区间 $[-\Delta/2, +\Delta/2]$ 内服从概率密度为 $p(e) = 1/\Delta$ 的均匀分布。其均方误差（噪声平均功率）与均方根电压为：

    $$
    \sigma_q^2 = \int_{-\Delta/2}^{+\Delta/2} e^2 \cdot \frac{1}{\Delta}\,de = \frac{1}{\Delta} \left[ \frac{e^3}{3} \right]_{-\Delta/2}^{+\Delta/2} = \frac{\Delta^2}{12} \implies v_{q,\text{rms}} = \frac{\Delta}{\sqrt{12}} \approx 0.2887\text{ LSB}
    $$

2. **满量程正弦信号均方功率**：输入一列刚好填满整个量程而不削顶的正弦波 $v_{\text{in}}(t) = \frac{\mathrm{FSR}}{2} \sin(2\pi f_{\text{in}} t)$，其峰值为 $A = \frac{\mathrm{FSR}}{2} = 2^{N-1}\Delta$，均方根（RMS）电压及平均功率为：

    $$
    v_{\text{sig,rms}} = \frac{A}{\sqrt{2}} = \frac{2^N \Delta}{2\sqrt{2}}, \qquad P_{\text{sig}} = v_{\text{sig,rms}}^2 = \frac{2^{2N} \Delta^2}{8}
    $$

3. **第一奈奎斯特带 $[0, f_s / 2]$ 内的理想信噪比**：量化白噪声功率 $\Delta^2 / 12$ 均匀铺满 $[0, f_s / 2]$ 频带，两者相除取分贝即得数据转换器最著名的一条理论上限公式：

    $$
    \mathrm{SNR}_{\text{ideal}} = 10\log_{10}\!\left(\frac{P_{\text{sig}}}{\sigma_q^2}\right) = 10\log_{10}\!\left(\frac{2^{2N}\Delta^2 / 8}{\Delta^2 / 12}\right) = 10\log_{10}\!\left(\frac{3}{2} \cdot 2^{2N}\right) = 20\log_{10}(2) \cdot N + 10\log_{10}(1.5)
    $$

    $$
    \mathrm{SNR}_{\text{ideal}} = 6.0206\,N + 1.7609\text{ dB}
    $$

    若有效信号仅占据更窄带宽 $B < f_s / 2$，并在数字域滤除 $[B, f_s/2]$ 带外噪声（过采样率定义为 $\mathrm{OSR} = \frac{f_s}{2B}$），带内量化噪声功率缩减为原来的 $1/\mathrm{OSR}$，公式扩展为**含处理增益（Process Gain）的通用形态**：

    $$
    \mathrm{SNR}_{\text{ideal,OSR}} = 6.02\,N + 1.76 + 10\log_{10}(\mathrm{OSR})\text{ dB}
    $$

    由此直接导出“**每 4 倍过采样（$+6.02\text{ dB}$）换取 $+1\text{ bit}$ 额外有效分辨率**”的定量规律（前提：输入端存在至少 $\gtrsim 0.5\text{ LSB}$ 的宽带热噪声充当天然抖动 Dither，否则完全静止的直流输入在死区不会翻转码字，过采样取平均毫无作用！）。

> **公式失效边界提醒**：常数项 **$+1.76\text{ dB}$ 严格来自正弦波波峰因数（Crest Factor $= \sqrt{2}$）与均匀分布方差（$\sqrt{12}$）之比**。如果输入不是正弦波（例如满幅三角波信号均方值为 $\mathrm{FSR}^2/12$，常数项退化为 $0\text{ dB}$；高波峰因数的 OFDM 无线基带信号若回退 $10\text{ dB}$ 防削峰，有效 $\mathrm{SNR}$ 立刻扣减 $10\text{ dB}$），或者输入是极小幅度的亚 LSB 正弦波（违反 Bennett 均匀不相关条件，量化误差蜕变为与基波锁相的方波奇次谐波），该公式均不直接适用。

---

## 2. 交流动态指标链：SNR、THD、SINAD 与 ENOB 的精确合成

真实硅片 ADC 除了量化台阶外，还叠加了三类物理退化：**宽带热噪声与基准源噪声**（压低 $\mathrm{SNR}$）、**积分非线性 INL 与输入级压摆非线性引起的各次谐波失真**（恶化 $\mathrm{THD}$），以及**采样时钟孔径抖动（Aperture Jitter）**。

### 2.1 SINAD 与 ENOB 的功率合成公式（IEEE Std 1241）

在单音正弦 FFT 测试中（剔除直流分量后）：
- **$\mathrm{SNR}$** 仅统计基波功率 $P_1$ 与除前 $K$ 次（通常前 5 或 9 次）谐波以外的所有本底噪声功率 $P_{\text{noise}}$ 之比；
- **总谐波失真 $\mathrm{THD}$** 统计各次谐波功率之和与基波之比（通常记为负分贝值，如 $\mathrm{THD} = -82\text{ dB}$，对应 $P_{\text{harm}} / P_1 = 10^{-8.2}$）；
- **信纳比 $\mathrm{SINAD}$（亦记作 $\mathrm{SNDR}$）**将噪声功率与谐波失真功率同时计入分母，反代入理想公式即定义出**交流有效位数 $\mathrm{ENOB}$**：

$$
\mathrm{SINAD}_{\text{dB}} = 10\log_{10}\!\left(\frac{P_1}{P_{\text{noise}} + P_{\text{harm}}}\right) = -10\log_{10}\!\left(10^{-\mathrm{SNR}_{\text{dB}}/10} + 10^{\mathrm{THD}_{\text{dB}}/10}\right)
$$

$$
\mathrm{ENOB} = \frac{\mathrm{SINAD}_{\text{dB}} - 1.76}{6.02}
$$

**不跳步手算算例**：
某标称 16 位 SAR ADC 在 $f_{\text{in}} = 10\text{ kHz}$ 满幅测试时，实测本底 $\mathrm{SNR} = 91.5\text{ dB}$，但由于前端用了高失真轨到轨运放且用了 X7R 电容，测得总谐波失真 $\mathrm{THD} = -78.0\text{ dB}$。求系统的真实 $\mathrm{SINAD}$ 与 $\mathrm{ENOB}$：
1. 将两项相对误差功率相加：

    $$
    \frac{P_{\text{noise}} + P_{\text{harm}}}{P_1} = 10^{-91.5/10} + 10^{-78.0/10} = 7.079 \times 10^{-10} + 1.585 \times 10^{-8} = 1.656 \times 10^{-8}
    $$

2. 取对数求 $\mathrm{SINAD}$：

    $$
    \mathrm{SINAD}_{\text{dB}} = -10\log_{10}(1.656 \times 10^{-8}) = 77.81\text{ dB}
    $$

3. 换算有效位数：

    $$
    \mathrm{ENOB} = \frac{77.81 - 1.76}{6.02} = \mathbf{12.63\text{ bits}}
    $$

    看清物理真相：哪怕 ADC 本身的低噪底足以支撑 $\frac{91.5-1.76}{6.02} = 14.9\text{ bits}$，前端驱动运放 $-78\text{ dB}$ 的谐波失真一票否决，把整条链路的真实有效位数直接拉垮到了 **12.6 位**！

### 2.2 高频采样的隐形天花板：采样时钟孔径抖动 $t_j$

当采样时钟边沿存在均方根时间抖动 $t_{j,\text{rms}}$ 时，在正弦波过零点最大斜率 $\left.\frac{dv}{dt}\right|_{\max} = 2\pi f_{\text{in}} A$ 处会直接把时间不确定度转化成电压采样误差，由时钟抖动单独决定的信噪比极限为：

$$
\mathrm{SNR}_{\text{jitter}} = -20\log_{10}\!\left(2\pi f_{\text{in}} t_{j,\text{rms}}\right)
$$

**算例核验**：若用 MCU 内部 PLL 分频出的普通时钟（$t_{j,\text{rms}} = 25\text{ ps}$）去驱动一颗采集 $f_{\text{in}} = 1\text{ MHz}$ 超声换能器回波的 16 位高速 ADC，单抖动项上限即为 $-20\log_{10}(2\pi \times 10^6 \times 25 \times 10^{-12}) = \mathbf{76.1\text{ dB}}$（仅剩 $12.3\text{ bits}$）；而在 $f_{\text{in}} = 100\text{ Hz}$ 的慢速传感器下，同等 $25\text{ ps}$ 抖动上限高达 $156\text{ dB}$，完全可忽略。

---

## 3. 直流传感指标链：有效分辨率 vs 无噪声（无跳码）分辨率

对于电子秤、RTD 铂电阻测温、电化学气体传感器等**准直流信号**，永远不会输入正弦波测 THD，因此数据手册（如 ADI AD7124-8、TI ADS124S08）完全不标交流 $\mathrm{SINAD}/\mathrm{ENOB}$，而是给出各个数据输出率与 PGA 增益下的**输入折算均方根噪声 $V_{n,\text{rms}}$**，由此定义两个专门针对直流测量的位数指标（**注意：直流定义不含正弦波 $+1.76\text{ dB}$ 修正项！**）：

1. **直流有效分辨率（Effective Resolution）**：满量程输入跨度 $\mathrm{FSR}$（在 PGA 增益为 $G$ 时，$\mathrm{FSR} = \frac{2 V_{\text{REF}}}{G}$ 或 $\frac{V_{\text{REF}}}{G}$）与均方根噪声之比的对数：

    $$
    N_{\text{eff,DC}} = \log_2\!\left(\frac{\mathrm{FSR}}{V_{n,\text{rms}}}\right)
    $$

2. **无噪声分辨率 / 无跳码分辨率（Noise-Free / Flicker-Free Resolution）**：工程上用户在液晶屏上看电子秤读数时，不能接受末位数字每秒乱跳，要求连续 1000 个采样点（高斯分布 $99.9\%$ 置信区间，峰峰值约为均方根的 **$6.6$ 倍**，即 $V_{n,\text{pp}} \approx 6.6\,V_{n,\text{rms}}$）稳稳停在同一个码字内：

    $$
    N_{\text{noise-free}} = \log_2\!\left(\frac{\mathrm{FSR}}{V_{n,\text{pp}}}\right) \approx N_{\text{eff,DC}} - \log_2(6.6) = N_{\text{eff,DC}} - \mathbf{2.72\text{ bits}}
    $$

### 24 位电子秤系统级噪声与小信号量程损失手算算例

**场景**：用一颗 24 位 $\Sigma\Delta$ ADC（如 ADS124S08，设基准 $V_{\text{REF}} = 2.5\text{ V}$，开启内部 PGA 增益 $G = 128$，此时差分满量程输入跨度 $\mathrm{FSR} = \frac{2 \times 2.5\text{ V}}{128} = 39.0625\text{ mV}$；查数据手册 Table 1，在 $20\text{ SPS}$、`Low-Latency` 滤波器、`G=128` 下，折算到输入端的噪声为 $V_{n,\text{rms}} = 38\text{ nV}_{\text{rms}}$，$V_{n,\text{pp}} = 220\text{ nV}_{\text{pp}}$）测量一只灵敏度 $2\text{ mV/V}$、激励 $2.5\text{ V}$、最大量程 $10\text{ kg}$ 的称重传感器。

1. **ADC 本底直流无噪声分辨率**：

    $$
    N_{\text{eff,DC}} = \log_2\!\left(\frac{39.0625 \times 10^{-3}\text{ V}}{38 \times 10^{-9}\text{ V}}\right) = \log_2(1{,}027{,}960) \approx 20.0\text{ bits}
    $$

    $$
    N_{\text{noise-free}} = \log_2\!\left(\frac{39.0625 \times 10^{-3}\text{ V}}{220 \times 10^{-9}\text{ V}}\right) = \log_2(177{,}557) \approx \mathbf{17.44\text{ bits}}
    $$

2. **最易漏算的“未填满量程动态范围损失”**：
    注意！$2.5\text{ V}$ 激励下，$2\text{ mV/V}$ 称重传感器在挂满 $10\text{ kg}$ 满载时的最大差分输出其实只有：

    $$
    V_{\text{sensor,max}} = 2.5\text{ V} \times 2\text{ mV/V} = 5.00\text{ mV}
    $$

    它只用掉了 ADC 差分满量程 $39.0625\text{ mV}$ 的 **$12.8\%$**（整整浪费了 $\log_2(39.0625 / 5.00) = \mathbf{2.97\text{ bits}}$ 的可用量程！）。因此真实落在 $0\text{–}10\text{ kg}$ 有效称重行程内的**不跳字分度数**只有：

    $$
    M_{\text{counts,stable}} = \frac{V_{\text{sensor,max}}}{V_{n,\text{pp}}} = \frac{5.00\text{ mV}}{220\text{ nV}_{\text{pp}}} \approx \mathbf{22{,}727\text{ 个稳定分度}} \quad (\text{折合 } \log_2(22727) = \mathbf{14.47\text{ bits}})
    $$

    最小不跳字稳定分辨重量为 $\frac{10{,}000\text{ g}}{22{,}727} \approx \mathbf{0.44\text{ g}}$！
    这组真实数据手册计算一针见血地揭穿了“买了 24 位 ADC 就能在 10 kg 秤上分出 $10\text{ kg} / 2^{24} = 0.6\text{ }\mu\text{g}$”的幻想——要达到 $0.05\text{ g}$（20 万稳定分度），必须要么将电桥激励提高到 $5\text{ V}$/$10\text{ V}$，要么把采样率降到 $2.5\text{ SPS}$ 并配合滑动均值进一步压缩噪声带宽！

---

## 4. 实验室自测验证方法与失效防坑

1. **频域测交流 $\mathrm{ENOB}$ 的相干采样（Coherent Sampling）铁律**：用信号发生器做 $N_{\text{FFT}} = 8192$ 点 FFT 测 $\mathrm{SINAD}$ 时，要么严格锁定信号源与采样时钟同源参考并令输入频率满足整周期互质条件 $f_{\text{in}} = f_s \cdot \frac{M_{\text{cycles}}}{N_{\text{FFT}}}$（$M_{\text{cycles}}$ 为奇数质数，如 $8192$ 点取 $M = 1019$），无需加窗；若无锁相仪器做非相干采样，**必须乘高旁瓣抑制的 Blackman-Harris 四项窗**（旁瓣 $<-92\text{ dB}$），否则矩形窗的频谱泄漏裙边会彻底淹没 $-90\text{ dB}$ 的噪底，算出的 $\mathrm{ENOB}$ 全是假的低分。同时测试信号源自身的谐波纯度必须优于被测 ADC $10\text{ dB}$ 以上（必要时在信号源输出串接无源高阶 LC 带通滤波器提纯单音）。
2. **时域测直流本底噪声（Input-Shorted Histogram Test）**：不要悬空 ADC 引脚测底噪（悬空引脚拾取空间 $50\text{ Hz}$ 电场满屏乱跳）！应当在 PCB 上将差分输入引脚 `AIN+` 与 `AIN-` 直接短接并偏置到允许共模中点（如 $V_{\text{DD}}/2$），连续采集 $M = 4096$ 个点计算样本标准差 $\sigma_{\text{codes}}$：若短路底噪已符合数据手册，而一接上传感器 $\sigma_{\text{codes}}$ 暴涨 10 倍，即可一步锁定噪声来自传感器激励电源或长线共模干扰，而非 ADC 本身。

---

## 参考文献

1. IEEE Std 1241-2010 (R2023). *IEEE Standard for Terminology and Test Methods for Analog-to-Digital Converters*. Institute of Electrical and Electronics Engineers.
2. Kester, W. (2009). *MT-001: Taking the Mystery out of the Infamous Formula, "SNR = 6.02N + 1.76dB," and Why You Should Care* & *MT-003: Understand SINAD, ENOB, SNR, THD, THD + N, and SFDR*. Analog Devices Tutorials.
3. Bennett, W. R. (1948). *Spectra of Quantized Signals*. Bell System Technical Journal, 27(3), 446–472.
4. Texas Instruments. (2019). *SBAA273A: Fundamentals of Precision ADC Noise Analysis — Design Tips and Tricks to Improve System Performance* & *ADS124S08 Low-Power, Low-Noise, Highly Integrated 24-Bit Delta-Sigma ADC Datasheet* (SBAS660).
