---
schema_version: '1.0'
id: sigma-delta-modulator-sensor-readout
title: Sigma-Delta调制器在高精度传感器读出中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 20
prerequisites:
- adc-sar-vs-sigma-delta
- adc-resolution-snr-enob
tags:
- 传感器
- ADC与DAC
- 无线物理层
---
# Sigma-Delta调制器在高精度传感器读出中的应用

热电偶每 $0.1^\circ\text{C}$ 仅输出 $4.1\text{ }\mu\text{V}$ 电压，电子秤在 $3.3\text{ V}$ 激励下每克负载变化只有 $220\text{ nV}$。若用传统的 12-bit 或 16-bit 逐次逼近型（SAR）ADC 直接采样，一方面制造精度高于 $0.0015\%$（16-bit）的片上二进制电容阵列受光刻匹配极限限制，无法继续向 24-bit 扩展；另一方面 SAR 要求在采样前布置高阶陡峭模拟抗混叠滤波器。

$\Sigma\Delta$（Sigma-Delta，亦称 Delta-Sigma）ADC 彻底换了一条物理路径：它用**天然线性度无失真的 1-bit（或低位数）比较器**以远高于信号带宽的调制频率（几百 $\text{kHz}$ 至几 $\text{MHz}$）高速采样，通过积分反馈环路把量化噪声挤压到高频段，再用片上数字抽取滤波器（如 $\text{Sinc}^3$）把高频噪声切掉并一并陷波滤除 $50\text{ Hz}/60\text{ Hz}$ 工频干扰。本文严格推导 $L$ 阶 $\Sigma\Delta$ 噪声传递函数（NTF）与理想信噪比方程，厘清传感器直流测量中“有效分辨率”与“无噪声（峰峰值）分辨率”的 $2.72\text{ bit}$ 差距，并以 TI ADS1220 / ADI AD7124-4 核算多通道切换建立时间与开关电容驱动边界。

---

## 1. 过采样与 $L$ 阶噪声整形的 $z$ 域严格推导

### 1.1 纯过采样（Oversampling）为什么不够用

设量化步长为 $\Delta = \text{FSR} / 2^B$ 的 $B$-bit 均匀量化器，其量化白噪声总功率固定为 $e_{\text{rms}}^2 = \Delta^2 / 12$，均匀分布在奈奎斯特区间 $[0, f_s / 2]$ 内。当有用信号带宽仅为 $f_B$，而采样时钟提升至 $f_s = 2 f_B \cdot \text{OSR}$（$\text{OSR} = \frac{f_s}{2 f_B}$ 定义为**过采样率**）时，落入信号通带 $[0, f_B]$ 内的量化噪声功率缩小为原来的 $1 / \text{OSR}$：

$$
\text{SNR}_{L=0}\text{ (dB)} = 6.02 B + 1.76 + 10\log_{10}(\text{OSR})
$$

这意味着**单纯过采样每把采样率翻 4 倍（$\text{OSR} \times 4$），信噪比仅提升 $6.02\text{ dB}$（$+1\text{ bit}$）**。想把 1-bit 比较器推到 20-bit 分辨率，需要 $\text{OSR} = 4^{19} \approx 2.75 \times 10^{11}$，对于 $10\text{ Hz}$ 传感器带宽需要 $5.5\text{ THz}$ 时钟——物理上完全不可行。

### 1.2 一阶与高阶 $\Sigma\Delta$ 调制器的噪声传递函数（NTF）

一阶离散时间 $\Sigma\Delta$ 调制器在量化器前插入离散积分器 $\frac{z^{-1}}{1 - z^{-1}}$（或无延迟前向积分 $\frac{1}{1 - z^{-1}}$ 配合一拍反馈延迟 $z^{-1}$），并将 1-bit DAC 还原的模拟电平从输入端相减：

```text
                        +---------------+       E(z) [量化噪声加性模型]
                        |    z^-1       |        |
  X(z) ---> ( + ) ----->|  ---------    |-----> ( + ) -----> Y(z) [1-bit 高速码流, f_mod]
              ^  -      |  1 - z^-1     |                    |
              |         +---------------+                    |
              |                                              |
              +------------------[ 1-bit DAC ]---------------+
```

写出环路代数方程（量化器线性化为叠加白噪声 $E(z)$）：

$$
Y(z) = \frac{z^{-1}}{1 - z^{-1}} \left[ X(z) - Y(z) \right] + E(z)
$$

两边同乘 $(1 - z^{-1})$ 化简得：

$$
Y(z) = \underbrace{z^{-1}}_{\text{STF}(z)} X(z) + \underbrace{\left(1 - z^{-1}\right)}_{\text{NTF}(z)} E(z)
$$

- **信号传递函数 $\text{STF}(z) = z^{-1}$**：输入信号 $X(z)$ 原封不动通过（仅延迟一拍），幅度恒为 $1$；
- **噪声传递函数 $\text{NTF}(z) = 1 - z^{-1}$**：代入 $z = e^{j 2\pi f / f_s}$，其幅频响应为：

    $$
    \lvert \text{NTF}(f) \rvert = \left\lvert 1 - e^{-j 2\pi f / f_s} \right\rvert = 2 \left\lvert \sin\left(\frac{\pi f}{f_s}\right) \right\rvert
    $$

在低频传感器信号带 $f \ll f_s$（即 $f \le f_B = \frac{f_s}{2 \cdot \text{OSR}}$）内，$\sin(\pi f / f_s) \approx \pi f / f_s$，量化噪声被压制到接近零，而在接近 $f_s / 2$ 处被放大 $2$ 倍推向高频！将级联 $L$ 阶积分环路 $\text{NTF}_L(z) = (1 - z^{-1})^L$ 的噪声功率谱在 $[0, f_B]$ 上积分（$\text{OSR} \gg 1$）：

$$
P_{e,\text{in-band}} = \int_{0}^{f_B} \frac{e_{\text{rms}}^2}{f_s / 2} \left[2\sin\left(\frac{\pi f}{f_s}\right)\right]^{2L} df \approx \frac{e_{\text{rms}}^2 \cdot \pi^{2L}}{(2L + 1) \cdot \text{OSR}^{2L + 1}}
$$

由此得到 **$L$ 阶 $B$-bit $\Sigma\Delta$ 调制器理想最大信噪比公式**（Schreier & Temes）：

$$
\text{SNR}_{\max}\text{ (dB)} = 6.02 B + 1.76 - 10\log_{10}\left(\frac{\pi^{2L}}{2L + 1}\right) + 10(2L + 1)\log_{10}(\text{OSR})
$$

| 调制器阶数 $L$ | $\text{NTF}(z)$ | OSR 每翻倍（$+1\text{ oct}$）带来的收益 | 1-bit（$B=1$）、$\text{OSR}=64$ 时理想量化 SNR / ENOB | 1-bit、$\text{OSR}=256$ 时理想量化 SNR / ENOB | 环路稳定性特征 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| $L = 0$（纯过采样） | $1$ | $+3.0\text{ dB}$（$+0.5\text{ bit}$） | $25.8\text{ dB}$ / $4.0\text{ bit}$ | $31.9\text{ dB}$ / $5.0\text{ bit}$ | 无反馈，绝对稳定 |
| $L = 1$（一阶整形） | $1 - z^{-1}$ | $+9.0\text{ dB}$（$+1.5\text{ bit}$） | $56.9\text{ dB}$ / $9.2\text{ bit}$ | $74.9\text{ dB}$ / $12.2\text{ bit}$ | 无条件稳定，直流易出空闲音 |
| $L = 2$（二阶整形） | $(1 - z^{-1})^2$ | $+15.1\text{ dB}$（$+2.5\text{ bit}$） | $85.2\text{ dB}$ / $13.9\text{ bit}$ | $115.3\text{ dB}$ / $18.9\text{ bit}$ | 输入限幅内稳定，工业主流核 |
| $L = 3$（三阶/MASH） | $(1 - z^{-1})^3$ | $+21.1\text{ dB}$（$+3.5\text{ bit}$） | $112.1\text{ dB}$ / $18.3\text{ bit}$ | $154.3\text{ dB}$ / $25.3\text{ bit}$ | 单环需限幅防过载，或用 2-1 MASH 级联 |

**物理边界揭示**：当 $L \ge 3$、$\text{OSR} \ge 256$ 时，纯数学量化噪声已低至 $-150\text{ dBFS}$ 以下；此时 **24-bit 工业 $\Sigma\Delta$ ADC 的真实有效位数不再由量化噪声决定，而是 100% 由片内开关电容采样热噪声（$k_B T / C$）、PGA 运放 $1/f$ 闪烁噪声以及外部电压基准源噪声决定**！

---

## 2. $\text{Sinc}^K$ 数字抽取滤波器的工频陷波与群时延代价

### 2.1 $\text{Sinc}^3$ 传递函数与 $50\text{ Hz}/60\text{ Hz}$ 零点对齐

调制器输出的 $1\text{-bit}$ 高速比特流（调制时钟 $f_{\text{mod}}$ 常为 $256\text{ kHz}\sim 1\text{ MHz}$）送入无乘法器的级联积分梳状滤波器（CIC，即 $\text{Sinc}^K$，阶数通常取 $K = L + 1$，二阶调制器配 $\text{Sinc}^3$），以抽取比 $N = f_{\text{mod}} / f_{\text{data}}$ 降采样输出 24-bit 字流 $f_{\text{data}}$。$\text{Sinc}^3$ 的 $z$ 域与幅频响应为：

$$
H_{\text{Sinc}^3}(z) = \left(\frac{1}{N} \cdot \frac{1 - z^{-N}}{1 - z^{-1}}\right)^3 \implies \lvert H(f) \rvert = \left\lvert \frac{\sin\left(\pi f / f_{\text{data}}\right)}{N \sin\left(\pi f / (N f_{\text{data}})\right)} \right\rvert^3
$$

**天然工频陷波机制**：分子 $\sin(\pi f / f_{\text{data}})$ 在**所有输出数据率 $f_{\text{data}}$ 的正整数倍频率 $f = m \cdot f_{\text{data}}$（$m = 1, 2, 3, \dots$）处严格为零**！
- 若配置 $f_{\text{data}} = 10\text{ SPS}$，其传输零点精准落在 $10, 20, 30, 40, \mathbf{50}, \mathbf{60}, 70\dots\text{ Hz}$——单靠数字滤波器即可在全球所有电网地区同时提供 **$> 90\text{ dB}$ 的 $50\text{ Hz}$ 与 $60\text{ Hz}$ 工频共模/差模纹波抑制**（即使片内 RC 振荡器存在 $\pm 2\%$ 频偏，$\text{Sinc}^3$ 三重零点在 $50\pm 1\text{ Hz}$ 宽谷内仍保有 $> 80\text{ dB}$ 衰减）。
- 若需更高采样率（如 $20\text{ SPS}$），标准 $\text{Sinc}^3$ 零点在 $20, 40, \mathbf{60}, 80\text{ Hz}$（漏了 $50\text{ Hz}$）；此时 ADS1220 / AD7124 提供专用混合 FIR / 修正 $\text{Sinc}$ 档位，在 $20\text{ SPS}$ 下同时在 $50\text{ Hz}$ 与 $60\text{ Hz}$ 挖出双陷波槽。

### 2.2 多通道轮询的建立时间（Settling Time）陷阱

$\text{Sinc}^3$ 滤波器的冲击响应横跨 **3 个完整输出周期**（$\text{Sinc}^4$ 则为 4 个周期）。当片前多路复用器（MUX）在 $t=0$ 时刻从通道 CH0（例如热电偶 $2\text{ mV}$）切换到通道 CH1（例如冷端 NTC 分压 $1.2\text{ V}$）时，抽取滤波器记忆单元里还残留着前两个周期 CH0 的历史积分值！

```text
  MUX 通道切换时刻 (CH0 -> CH1)
        |
        v
  |--- 周期 1 ---|--- 周期 2 ---|--- 周期 3 ---|--- 周期 4 ---|
  [ 混有 2/3 CH0 ] [ 混有 1/3 CH0 ] [ 100% 完全建立! ]
        X 废数据        X 废数据       V 首个有效采样 (耗时 3 / f_data)
```

- 在 $f_{\text{data}} = 10\text{ SPS}$ 下用 $\text{Sinc}^3$ 轮询 **4 个传感器通道**，每个通道必须耗费 $3 \times 100\text{ ms} = 300\text{ ms}$（外加模拟前端 RC 建立时间），**4 通道完整扫一圈的总速率不是 $10 / 4 = 2.5\text{ Hz}$，而是骤降至 $\frac{1}{4 \times 0.3\text{ s}} = 0.83\text{ Hz}$**！
- 现代芯片（如 AD7124-4、ADS124S08）支持**单周期建立模式（Single-Cycle Settling）**：芯片在检测到 MUX 寄存器写操作或 `START` 脉冲后，硬件自动清空并屏蔽前 $K-1$ 个未建立输出，直到第 $K$ 个完全建立的数据就绪才拉低 $\overline{\text{DRDY}}$ 引脚，防止新手固件误读通道串扰数据；但物理等待总时长 $K / f_{\text{data}}$ 绝不会凭空消失（也可改用低延迟 `Low-Latency Sinc` / 快速建立 FIR 模式权衡）。

---

## 3. 传感器直流精度预算：有效分辨率 vs 无闪烁分辨率算例

### 3.1 为什么“24-bit ADC”实际无跳字位数只有 16~20 bit

音频与通信 ADC 用正弦波测得的动态 $\text{ENOB} = (\text{SINAD} - 1.76)/6.02$ 不适用于直流慢变传感器（正弦波满幅均方根因子与直流满量程不同，且未计入导致仪表尾数跳动的波峰因数）。精密测量领域（TI SBAA230 / ADI MT-004）严格区分两个直流指标：

1. **有效分辨率（Effective Resolution，基于 RMS 噪声）**：

    $$
    N_{\text{eff}} = \log_2\left(\frac{\text{FSR}}{V_{n,\text{RMS}}}\right)
    $$

2. **无噪声分辨率 / 峰峰值分辨率（Noise-Free Resolution，99.9% 时间码值不闪烁）**：
    高斯白噪声在 $99.9\%$ 概率区间内的峰峰值跨度为 $V_{n,\text{PP}} = 6.6 \cdot V_{n,\text{RMS}}$，因此无跳字位数恒比有效分辨率低 $\log_2(6.6) = \mathbf{2.72\text{ bits}}$：

    $$
    N_{\text{noise-free}} = \log_2\left(\frac{\text{FSR}}{V_{n,\text{PP}}}\right) \approx N_{\text{eff}} - 2.72\text{ bits}
    $$

### 3.2 不跳步算例：K 型热电偶 + ADS1220 直流分辨力与量程利用率核算

- **场景参数**：K 型热电偶测 $-50^\circ\text{C}\sim +500^\circ\text{C}$，灵敏度 $S_{\text{TC}} \approx 41\text{ }\mu\text{V}/^\circ\text{C}$，热电势范围 $[-1.89\text{ mV},\; +20.64\text{ mV}]$。
- **ADC 配置**：选用 TI ADS1220（24-bit），启用内部基准 $V_{\text{REF}} = 2.048\text{ V}$，$f_{\text{data}} = 20\text{ SPS}$。为覆盖 $+20.64\text{ mV}$ 峰值并留裕量，PGA 最大只能开到 **$G = 64$**：
    - 差分满量程输入跨度：

        $$
        \text{FSR} = \frac{2 V_{\text{REF}}}{G} = \frac{2 \times 2.048\text{ V}}{64} = 64.0\text{ mV}\quad (\text{即 }\pm 32.0\text{ mV})
        $$

    - 查 ADS1220 数据手册（SBAS501E Table 1，$20\text{ SPS}$，$G=64$）：实测输入折合噪声 $V_{n,\text{RMS}} = 0.10\text{ }\mu\text{V}_{\text{RMS}}$，实测峰峰值噪声 $V_{n,\text{PP}} = 0.56\text{ }\mu\text{V}_{\text{PP}}$。
- **逐步核算**：
    1. 芯片在整个 $\pm 32\text{ mV}$ 满量程上的无噪声分辨率为：

        $$
        N_{\text{noise-free, chip}} = \log_2\left(\frac{64\,000\text{ }\mu\text{V}}{0.56\text{ }\mu\text{V}}\right) = \log_2(114\,285) = 16.80\text{ bits}
        $$

        （可见标称 24-bit 输出码字中，最低的 $24 - 16.8 = 7.2\text{ bits}$ 纯粹是随机翻转的热噪声，绝不能当作有效测量位！）
    2. **扣除量程利用率损失后的真实传感器可用分辨力**：热电偶实际摆幅仅占 $20.64 - (-1.89) = 22.53\text{ mV}$（只用了 $64\text{ mV}$ 双极性量程的 $35.2\%$，白白损失 $\log_2(1/0.352) = 1.51\text{ bits}$ 动态范围）：

        $$
        N_{\text{sensor, usable}} = \log_2\left(\frac{22\,530\text{ }\mu\text{V}}{0.56\text{ }\mu\text{V}}\right) = 15.30\text{ bits}\quad (40\,232\text{ 个无跳字温度台阶})
        $$

    3. 折合无闪烁温度分辨力：

        $$
        \Delta T_{\text{PP}} = \frac{0.56\text{ }\mu\text{V}_{\text{PP}}}{41\text{ }\mu\text{V}/^\circ\text{C}} = 0.0137^\circ\text{C}
        $$

        完全满足工业热电偶 $0.1^\circ\text{C}$ 显示不跳字要求（真正的绝对准确度瓶颈在冷端补偿传感器与热电偶丝本身 $\pm 1.5^\circ\text{C}$ 的丝材误差）。

---

## 4. 开关电容输入阻抗与工程失效边界

1. **未缓冲（Unbuffered / PGA Bypass）开关电容平均输入电流吃掉高阻传感器精度**：
    当为了省功耗或测近地单端电压而旁路内部高阻 PGA 时，$\Sigma\Delta$ 调制器的采样电容 $C_S$（约 $2\sim 10\text{ pF}$）以调制频率 $f_{\text{mod}}$ 反复向信号源充放电，等效平均直流输入阻抗仅为：

    $$
    R_{\text{in, eq}} \approx \frac{1}{f_{\text{mod}} \cdot C_S}
    $$

    例如 $f_{\text{mod}} = 256\text{ kHz}$、$C_S = 5\text{ pF}$ 时，$R_{\text{in, eq}} \approx 780\text{ k}\Omega$！若直接测量内阻高达 $200\text{ M}\Omega$ 的玻璃 pH 电极（$59.16\text{ mV/pH}$）或 $100\text{ k}\Omega$ 分压热敏电阻，传感器信号会被严重分压衰减！**铁律**：源阻抗 $> 1\text{ k}\Omega$ 时必须开启片内 CMOS 高阻缓冲器/PGA，对 pH 电极则必须外加输入偏流 $< 1\text{ pA}$ 的静电计运放（如 LMP7721）做前置跟随。
2. **抗混叠盲区在调制时钟整数倍 $k \cdot f_{\text{mod}}$ 处折叠**：
    $\Sigma\Delta$ 数字滤波器可以完美滤除 $f_{\text{data}}/2 \sim f_{\text{mod}} - f_B$ 之间的所有噪声，但**对紧贴调制时钟 $f_{\text{mod}}$ 及其谐波（$f_{\text{mod}} \pm f_B, 2f_{\text{mod}} \pm f_B$）附近的干扰完全没有数字抑制能力**，它们会直接混叠折叠回直流基带！如果板上恰好有一颗开关频率为 $500\text{ kHz}$ 的 Buck 电源，而 ADC 调制时钟 $f_{\text{mod}} = 512\text{ kHz}$，就必须在 ADC 输入引脚紧贴放置一阶模拟 RC 低通（例如 $R = 1\text{ k}\Omega, C = 10\text{ nF} \implies f_c = 15.9\text{ kHz}$），在 $512\text{ kHz}$ 处提供 $20\log_{10}(512 / 15.9) = 30.2\text{ dB}$ 以上的模拟抗混叠衰减。
3. **空闲音（Idle Tones）与斩波（Chopping）失调**：一阶和部分二阶调制器在输入恒定直流电压（特别是恰好等于 $0\text{ V}$ 或 $V_{\text{REF}}/2^k$ 有理数分点）时，量化误差不再是白噪声，而是产生周期性极限环（Limit Cycle），在通带内拱出周期漂移尖峰。工业芯片通过在积分器内注入伪随机抖动（Dither）并开启输入端**系统斩波（Global Chopping，正反交换 `AINP`/`AINN` 两次采样取差）**，同时把空闲音、$1/f$ 闪烁噪声和运放微伏级失调温漂一并消除（代价是输出速率减半）。
4. **快速闭环控制环路相位崩溃**：电机电流环（$10\sim 20\text{ kHz}$ PWM 周期）或压电冲击振动采集需要微秒级确定性低延迟（Zero-Cycle Latency）。若误把带 $\text{Sinc}^3$ 群时延的传感器型 $\Sigma\Delta$ ADC 塞进快速 PID 反馈环，$3$ 拍建立延迟引入的滞后相移会直接导致控制系统发散振荡——快速闭环场景应选 SAR ADC（或专用无流水线延迟的隔离 $\Sigma\Delta$ 调制器配 FPGA 快速抽取如 AMC1306）。

---

## 5. STM32 片上硬件 SAR 过采样器（OVSE）零 CPU 开销配置

在 STM32L4 / G0 / G4 / H7 系列上，ADC 外设原生自带硬件累加与移位单元，无需 CPU 进 256 次中断，配置 `CFGR2` 即可让 DMA 直接搬出 16-bit 伪高分辨率结果：

```c
#include "stm32g4xx_hal.h"

/* 将 12-bit SAR ADC 通过硬件 OSR = 64 (4^3, k=3) 扩展为 15-bit (0..32760)，每输出 1 点耗时 64*T_conv */
HAL_StatusTypeDef adc1_init_hw_oversampling_15bit(ADC_HandleTypeDef *hadc) {
    hadc->Init.Resolution            = ADC_RESOLUTION_12B;
    hadc->Init.DataAlign             = ADC_DATAALIGN_RIGHT;
    hadc->Init.OversamplingMode      = ENABLE;
    /* OSR = 64x (+3 bits ENOB, +18.06 dB SNR) */
    hadc->Init.Oversampling.Ratio                 = ADC_OVERSAMPLING_RATIO_64;
    /* 关键：OSR = 4^3 -> 只能右移 k = 3 位！若误设 SHIFT_6 就把新增的 3 位精度全砍掉了！ */
    hadc->Init.Oversampling.RightBitShift         = ADC_RIGHTBITSHIFT_3;
    hadc->Init.Oversampling.TriggeredMode         = ADC_TRIGGEREDMODE_SINGLE_TRIGGER;
    hadc->Init.Oversampling.OversamplingStopReset = ADC_REGOVERSAMPLING_CONTINUED_MODE;
    return HAL_ADC_Init(hadc);
}
```

## 参考文献

1. Schreier, R., & Temes, G. C. *Understanding Delta-Sigma Data Converters*, 2nd ed., IEEE Press / John Wiley & Sons, 2017.
2. Kester, W. *ADC Architectures III: Sigma-Delta ADC Basics* (MT-022) & *ADC Architectures IV: Sigma-Delta ADC Advanced Concepts and Applications* (MT-023), Analog Devices Tutorial Series, 2009.
3. Wu, J., & Ulrich, B. *How Delta-Sigma ADCs Work, Part 1 & Part 2*, Texas Instruments Analog Applications Journal (SLYT423 / SLYT438), 2011.
4. Texas Instruments. *ADS1220 24-Bit, 2-kSPS Low-Power Sigma-Delta ADC Datasheet* (SBAS501E), 2023; *Effective Resolution vs. Noise-Free Resolution* (SBAA230), 2018.
5. Analog Devices. *AD7124-4 4-Channel, Low Noise, Low Power, 24-Bit, Sigma-Delta ADC with PGA and Reference Datasheet*, Rev. E, 2022.
