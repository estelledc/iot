---
schema_version: '1.0'
id: oversampling-noise-shaping-adc
title: 过采样与噪声整形提升ADC有效位数
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - adc-sar-vs-sigma-delta
  - adc-resolution-snr-enob
  - anti-aliasing-filter-design
tags:
  - 过采样
  - Sigma-Delta
  - 噪声整形
  - ENOB
  - CIC滤波器
  - ADC
---
# 过采样与噪声整形提升ADC有效位数

绝大多数通用物联网 MCU（如 STM32G0/F4/L4、nRF52、ESP32）片上只集成了 12-bit 逐次逼近型（SAR）ADC，实测有效位数（ENOB）往往只有 $10.5\text{–}11.2\text{ bits}$。当项目需要分辨慢变温度或电池电压的亚毫伏微小变化（需要 14~15 bits 分辨率）却没有 BOM 预算外挂独立高精度 ADC 时，软件或片上硬件**过采样（Oversampling）**能直接用采样速率换出额外分辨率；而当测量微伏级应变桥或智能电表电流需要 20~24 bits 动态范围时，靠纯过采样需要提高 $4^{12} = 1677\text{ 万倍}$ 采样率（物理上根本走不通），这就必须引入 **$\Sigma\Delta$（Sigma-Delta）调制器的噪声整形（Noise Shaping）**——用闭环积分反馈把低频带内的量化噪声强行“推”到高频段去，再由数字抽取滤波器一刀切除[1][2][3]。

---

## 1. 纯过采样：为什么每提高 $4^k$ 倍采样率恰好赚回 $k$ 位 ENOB

### 1.1 从均匀量化白噪声功率谱密度（PSD）不跳步推导

设一个理想 $N$ 位 ADC 的满量程峰峰值为 $V_{\text{FS}}$，最小量化台阶宽度 $\Delta = \frac{V_{\text{FS}}}{2^N}$。当输入信号跨越多个量化台阶（或叠加有适度随机抖动噪声）时，量化误差 $e[n] \in [-\Delta/2, +\Delta/2]$ 近似为均值为零、样本间互不相关的均匀分布白噪声，其总均方功率（方差）与采样率 $f_s$ **完全无关**，恒等于[1]：

$$\sigma_e^2 = \frac{1}{\Delta}\int_{-\Delta/2}^{+\Delta/2} e^2\,de = \frac{\Delta^2}{12}$$

在采样率 $f_s$ 下，这股固定的噪声总能量均匀平铺在奈奎斯特单边频带 $[0, f_s/2]$ 上，因此单边量化噪声功率谱密度为 $S_e(f) = \frac{\sigma_e^2}{f_s / 2} = \frac{\Delta^2}{6 f_s}$。
如果被测传感器真实有用信号最高频率只有 $f_b$（例如 $f_b = 50\text{ Hz}$），定义**过采样率（Oversampling Ratio, OSR）**为实际采样率 $f_s$ 与奈奎斯特最低采样率 $2 f_b$ 之比：

$$\text{OSR} = \frac{f_s}{2 f_b}$$

当我们先以高速 $f_s = 2 f_b \cdot \text{OSR}$ 采样，然后在数字域用一个理想截止频率为 $f_b$ 的数字低通滤波器把 $[f_b, f_s/2]$ 频段的带外噪声全部滤除并降采样抽取（Decimation），残留在有用频带 $[0, f_b]$ 内的量化噪声功率就只剩下总功率的 $\frac{1}{\text{OSR}}$：

$$P_{e,\text{in}} = \int_0^{f_b} S_e(f)\,df = \sigma_e^2 \cdot \frac{2 f_b}{f_s} = \frac{\Delta^2}{12 \cdot \text{OSR}}$$

将其与满幅正弦信号功率 $P_{\text{sig}} = \left(\frac{V_{\text{FS}}/2}{\sqrt{2}}\right)^2 = \frac{(2^N \Delta)^2}{8}$ 相除取分贝，直接导出纯过采样理想信噪比公式[1][2]：

$$\text{SNR}_{\max} = 10\log_{10}\left(\frac{P_{\text{sig}}}{P_{e,\text{in}}}\right) = 6.02 N + 1.76 + 10\log_{10}(\text{OSR})\text{ (dB)}$$

根据有效位数定义 $\text{ENOB} = \frac{\text{SNR} - 1.76}{6.02}$，新增有效位数 $\Delta\text{ENOB}$ 为：

$$\Delta\text{ENOB} = \frac{10\log_{10}(\text{OSR})}{6.0206} = \frac{1}{2}\log_2(\text{OSR}) = \log_4(\text{OSR})$$

**结论清晰无比**：$\text{OSR} = 4^1 = 4 \implies \Delta\text{SNR} = +6.02\text{ dB} \implies \mathbf{+1\text{ bit}}$；$\text{OSR} = 4^3 = 64 \implies +18.06\text{ dB} \implies \mathbf{+3\text{ bits}}$；$\text{OSR} = 4^4 = 256 \implies +24.08\text{ dB} \implies \mathbf{+4\text{ bits}}$（把 12-bit 采样扩展为 16-bit 分辨率）！

### 1.2 累加移位为什么是“右移 $k$ 位”而不是“除以 $4^k$（右移 $2k$ 位）”？

很多程序员写 256 次（$4^4, k=4$）过采样时，顺手写成 `sum / 256`（即 `sum >> 8`），结果算出来的数还是 $0\text{–}4095$ 的 12 位整数，平白把刚攒出来的小数有效位全截断扔掉了！
看清方差与幅度的标度律：
- 设每次 12-bit 采样包含真实直流真值 $\mu$ 与不相关零均值高斯噪声 $\sigma$；
- 将 $M = 4^k$ 个样本直接相加得 $S = \sum_{i=1}^{4^k} x_i$：信号幅度线性累加变为 **$4^k \mu$**，而不相关随机噪声的标准差按平方和开根号只增长了 **$\sqrt{4^k} = 2^k \sigma$**！
- 此时我们将累加和 **$S$ 仅右移 $k$ 位（除以 $2^k$）**：

    $$Y = \frac{S}{2^k} = \frac{4^k \mu}{2^k} \pm \frac{2^k \sigma}{2^k} = \mathbf{2^k \mu \pm \sigma}$$

    输出满量程恰好从 $2^{12}-1$ 放大 $2^k$ 倍扩展成了 **$12 + k$ 位码字**（如 $k=4$ 时满幅 $4095 \times 16 = 65\,520$），而噪声标准差维持在原来的 $1\text{ LSB}_{12+k}$ 量级——信噪比实打实提升了 $2^k$ 倍（$+k$ 位分辨率）！

---

## 2. $\Sigma\Delta$ 噪声整形：一阶与二阶高通斜率严格推导

纯过采样每翻一倍采样率（1 个倍频程）只赚 $0.5\text{ bit}$（$+3\text{ dB}$），想把 1-bit 比较器推到 16-bit 分辨率需要 $\text{OSR} = 4^{15} \approx 10^9$，完全不现实。**$\Sigma\Delta$ 调制器**在量化器外围套上一层离散时间积分负反馈环[2][3]：

```text
         +───+      +───────────+      +────────+
x[n] ───>| + |─────>| 积分器 H  |─────>|1-bit量化|───+───> y[n] (高速 1-bit 脉冲密度流)
         +─▲─+      |z^-1/(1-z^-1)     | (+e[n])|   |
          -│        +───────────+      +────────+   │
           └────────────[ 1-bit DAC 反馈 ]───────────┘
```

### 2.1 一阶与 $L$ 阶调制器噪声传递函数（NTF）积分手算

将量化器线性化为叠加量化误差 $E(z)$，由一阶环路方程 $Y(z) = \frac{z^{-1}}{1 - z^{-1}}\left[X(z) - Y(z)\right] + E(z)$ 移项化简，立刻分离出**信号传递函数（STF）**与**噪声传递函数（NTF）**[2]：

$$Y(z) = \underbrace{z^{-1}}_{\text{STF}(z)\text{：单位增益纯延迟}} X(z) + \underbrace{(1 - z^{-1})}_{\text{NTF}(z)\text{：一阶差分高通滤波器！}} E(z)$$

代入角频率 $z = e^{j 2\pi f / f_s}$，计算一阶 NTF 的幅频平方响应：

$$\lvert \text{NTF}_1(f) \rvert^2 = \left\lvert 1 - e^{-j 2\pi f / f_s} \right\rvert^2 = \left\lvert 2j \sin\left(\frac{\pi f}{f_s}\right) e^{-j\pi f/f_s} \right\rvert^2 = 4 \sin^2\left(\frac{\pi f}{f_s}\right)$$

在直流 $f = 0$ 处，$\lvert\text{NTF}_1(0)\rvert^2 = 0$（直流附近的量化噪声被彻底压扁！）；而在奈奎斯特高频端 $f = f_s/2$ 处，$\lvert\text{NTF}_1(f_s/2)\rvert^2 = 4$（噪声能量被全部轰赶到了高频区！）。

当 $\text{OSR} = \frac{f_s}{2 f_b} \gg 1$ 时，在低频信号通带 $f \in [0, f_b]$ 内有小角度近似 $\sin\left(\frac{\pi f}{f_s}\right) \approx \frac{\pi f}{f_s}$，对整形后的单边噪声功率谱密度在 $[0, f_b]$ 上做定积分：
- **一阶 $\Sigma\Delta$（$L = 1$，$+20\text{ dB/dec}$ 噪声高通斜率）**：

    $$P_{e,1} = \int_0^{f_b} \frac{2\sigma_e^2}{f_s} \cdot 4\left(\frac{\pi f}{f_s}\right)^2 df = \frac{8 \pi^2 \sigma_e^2}{f_s^3} \cdot \frac{f_b^3}{3} = \sigma_e^2 \cdot \frac{\pi^2}{3 \cdot \text{OSR}^3}$$

    带内噪声随 $\text{OSR}^3$ 立方暴跌！取分贝得：

    $$\text{SNR}_1 = 6.02 N + 1.76 - 5.17 + 30\log_{10}(\text{OSR})\text{ (dB)} \implies \mathbf{+9\text{ dB/倍频程（每 } 2\times \text{OSR 净增 } +1.5\text{ bits！）}}$$

- **二阶及一般 $L$ 阶 $\Sigma\Delta$（$\text{NTF}_L(z) = (1 - z^{-1})^L$，$+20L\text{ dB/dec}$ 斜率）**：
    同理对 $\left(\frac{2\pi f}{f_s}\right)^{2L}$ 在 $[0, f_b]$ 积分得通用解析通式[2][3]：

    $$P_{e,L} = \sigma_e^2 \cdot \frac{\pi^{2L}}{(2L + 1) \cdot \text{OSR}^{2L + 1}}$$

    代入 **二阶调制器（$L = 2$）**：$P_{e,2} = \sigma_e^2 \frac{\pi^4}{5 \cdot \text{OSR}^5}$（其中 $10\log_{10}(\pi^4/5) = 12.90\text{ dB}$）：

    $$\text{SNR}_2 = 6.02 N + 1.76 - 12.90 + 50\log_{10}(\text{OSR})\text{ (dB)} \implies \mathbf{+15\text{ dB/倍频程（每 } 2\times \text{OSR 净增 } +2.5\text{ bits！）}}$$

#### 同一 $\text{OSR} = 64$、仅用 1-bit 比较器（$N = 1$）的三路线硬数字对决
假设只用一颗最简陋的 1-bit 比较器（基础 $6.02\times 1 + 1.76 = 7.78\text{ dB}$），同样取过采样率 $\text{OSR} = 64$（$\log_{10}64 = 1.8062$）：

| 架构路线 | 带内噪声衰减阶次 | $\text{OSR}=64$ 下的理论 $\text{SNR}$ | 等效有效位数 $\text{ENOB}$ | 工程现实意义 |
|----------|------------------|---------------------------------------|----------------------------|--------------|
| **纯过采样（$L=0$）** | $\propto \text{OSR}^{-1}$ | $7.78 + 18.06 = 25.8\text{ dB}$ | **$4.0\text{ bits}$** | 1-bit 绝无可能靠纯过采样实用 |
| **一阶 $\Sigma\Delta$（$L=1$）** | $\propto \text{OSR}^{-3}$ | $7.78 - 5.17 + 54.19 = 56.8\text{ dB}$ | **$9.1\text{ bits}$** | 易在直流输入产生周期极限环闲音（Idle Tones） |
| **二阶 $\Sigma\Delta$（$L=2$）** | $\propto \text{OSR}^{-5}$ | $7.78 - 12.90 + 90.31 = \mathbf{85.2\text{ dB}}$ | **$13.9\text{ bits}$** | 仅靠 1-bit 比较器在 $\text{OSR}=256$ 时直冲 **$18.9\text{ bits}$**（$115.3\text{ dB}$）！ |

*(注：单环阶数 $L \ge 3$ 时，$\text{NTF}$ 高频增益达 $2^L \ge 8$，大信号输入极易导致积分器过载失稳振荡，须遵守 Lee 稳定性准则限制最大NTF增益 $< 1.5$ 并限幅输入在 $-3\sim -6\text{ dBFS}$，或采用每级无条件稳定的 **MASH 多级级联噪声整形**结构[2]。)*

---

## 3. 数字抽取 $\text{Sinc}^K$（CIC）滤波器匹配规则与 STM32 硬件实战

### 3.1 为什么二阶 $\Sigma\Delta$ 调制器必须配三阶 $\text{Sinc}^3$ 抽取滤波器

调制器并没有消灭量化噪声，只是把它堆成了高频处陡峭上升的“噪声高山”（$L$ 阶调制器在高频端以 $+20L\text{ dB/dec}$ 爬升）。后续降采样抽取（抽取比 $R = \text{OSR}$）如果滚降不够陡，高频噪声高山就会在降采样时**混叠折叠回基带**，前功尽弃！
无乘法器的 **级联积分梳状滤波器（CIC，即 $\text{Sinc}^K$ 滤波器，Hogenauer 结构）**[5]：

$$H(z) = \left(\frac{1 - z^{-R}}{1 - z^{-1}}\right)^K \implies \lvert H(f) \rvert = \left\lvert \frac{\sin(\pi R f / f_s)}{\sin(\pi f / f_s)} \right\rvert^K$$

其高频包络以 $-20K\text{ dB/dec}$ 滚降。为了彻底压住 $+20L\text{ dB/dec}$ 爬升的整形噪声并维持净滚降，工业界硬性匹配铁律是：**滤波器阶数 $K \ge L + 1$**（即主流二阶 $\Sigma\Delta$ 隔离调制器如 TI AMC1306 / ADI AD7403 接入 STM32 `DFSDM` 时，**必须配置为 $\text{Sinc}^3$ 抽取模式**！且注意 32 位定点数防溢出位宽要求：$W_{\text{acc}} = N_{\text{in}} + K \lceil \log_2 R \rceil$，1-bit 输入在 $\text{Sinc}^3, R=256$ 下峰值码字恰好达 $256^3 = 2^{24}$，必须使用 `int32_t` 积分累加器）[4][5]！

### 3.2 STM32 片上硬件 SAR 过采样器（OVSE）零 CPU 开销配置

在 STM32L4 / G0 / G4 / H7 系列上，ADC 外设原生自带硬件累加与移位单元，无需 CPU 进 256 次中断，配置 `CFGR2` 即可让 DMA 直接搬出 16-bit 伪高分辨率结果[4]：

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

---

## 4. 失效边界：过采样绝不是“点石成金”的免费午餐

1. **铁律一：过采样只能压低随机噪声（提升分辨率），绝对无法改善积分非线性（INL）！**
    这是工程选型最致命的误区！一颗 12-bit MCU 片内 SAR ADC 的电容阵列失配决定了其固有积分非线性误差 **$\text{INL} \approx \pm 1.5\text{–}3.0\text{ LSB}_{12}$**（在 $3.3\text{ V}$ 下相当于 **$\pm 1.2\text{–}2.4\text{ mV}$ 的绝对刻度弯曲误差**）。即使你用 $\text{OSR} = 256$ 把它的输出平滑到了 16-bit（最小可分辨步进 $50\text{ }\mu\text{V}$，极适合做微小变化趋势检测或 PID 微分阻尼），它在绝对电压刻度上的总谐波失真（THD）与绝对准确度**依然停留在 11~12 bit 水平**！需要真 16-bit 绝对线性度必须买真 16/24-bit 独立 ADC[1][4]。
2. **铁律二：干干净净的直流信号没有抖动（Dither）时，过采样完全失效！**
    设 $1\text{ LSB} = 1.0\text{ mV}$，如果输入电压极其安静地停在 $100.3\text{ mV}$ 且板级热噪声只有 $0.05\text{ mV}_{\text{rms}}$，那么采 1 次是码字 `100`，连采 256 次加起来除以 16 依然是死死的 `100.000`——量化误差 $0.3\text{ mV}$ 一丝一毫都没有减小！**纯过采样对直流慢变信号生效的必要前提，是输入端必须叠加有均方根幅度 $\sigma_{\text{dither}} \ge 0.5\text{–}1.0\text{ LSB}$ 的高斯热噪声（或由 DAC/PWM 主动注入三角波抖动信号 Dither）**，迫使采样码字按概率在 `100` 与 `101` 之间跳变，平均后才能还原出小数位 `.3`[1][4]！
3. **铁律三：高频采样被时钟孔径抖动（Aperture Jitter）与 $1/f$ 闪烁噪声封顶**：
    - 对慢变直流：当过采样积分时间拉长跨入运放和基准源的 $0.1\text{–}10\text{ Hz}$ **$1/f$ 闪烁噪声区**时，噪声样本之间不再独立（呈强正相关），继续堆 $\text{OSR}$ 信噪比不再上升（此时必须配合前端斩波调制）；
    - 对高频交流信号 $f_{\text{in}}$：采样时钟抖动 $t_{j,\text{rms}}$ 引入的信噪比天花板为 $\text{SNR}_{\text{jitter}} = -20\log_{10}(2\pi f_{\text{in}} t_{j,\text{rms}})$——与 $\text{OSR}$ 毫无关系，时钟太脏再怎么过采样也救不回来[1]。

---

## 参考文献

1. W. Kester (Ed.), *The Data Conversion Handbook*, Analog Devices / Newnes, 2005, ch. 2 & ch. 3 (*Oversampling and Sigma-Delta Converters*), and Tutorial MT-022.
2. R. Schreier and G. C. Temes, *Understanding Delta-Sigma Data Converters*, 2nd ed., Wiley-IEEE Press, 2017.
3. J. C. Candy and G. C. Temes, *Oversampling Delta-Sigma Data Converters: Theory, Design, and Simulation*, IEEE Press, 1992.
4. STMicroelectronics, *Oversampling techniques using the STM32 ADC*, Application Note AN4629 / AN5137, 2021.
5. E. B. Hogenauer, "An economical class of digital filters for decimation and interpolation," *IEEE Transactions on Acoustics, Speech, and Signal Processing*, vol. 29, no. 2, pp. 155–162, Apr. 1981.
