---
schema_version: '1.0'
id: adc-sar-vs-sigma-delta
title: SAR ADC与Sigma-Delta ADC架构对比与选型
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 16
prerequisites:
  - adc-resolution-snr-enob
  - oversampling-noise-shaping-adc
tags:
  - SAR
  - Sigma-Delta
  - ADC选型
  - 过采样
  - 多路复用
  - ENOB
  - 低功耗
---

# SAR ADC与Sigma-Delta ADC架构对比与选型

在物联网硬件选型中，除软件无线电基带与激光雷达高速回波（需百兆至吉赫兹采样率的 Pipeline / Flash ADC）外，99% 的传感器采集、工业 PLC 模拟量输入、电池管理系统（BMS）与电机电流环都落在这两种架构的二选一上：**逐次逼近型（SAR, Successive Approximation Register）ADC** 与 **$\Sigma\Delta$（Sigma-Delta / Delta-Sigma）ADC**。

把它们简单概括为“SAR 快而粗、$\Sigma\Delta$ 慢而精”很容易在工程上踩大坑——现实中既有每秒采样 $2\text{ MSPS}$ 的宽带 24 位 $\Sigma\Delta$ ADC（如 AD7768），也有低至几百赫兹轮询却**绝对不能用单颗多路复用 $\Sigma\Delta$** 的电机控制回路。两者的本质分水岭不在标称位数，而在三个底层物理特性：**是否存在跨周期历史记忆（零周期延迟 vs 数字抽取群延迟）**、**模拟抗混叠滤波与驱动器的设计包袱**，以及**间歇唤醒休眠时的功耗伸缩规律**。

---

## 1. 底层转换机制对比：电荷二分搜索 vs 过采样噪声整形

### 1.1 SAR ADC：开关电容阵列（CDAC）的无记忆单拍快照

现代 SAR ADC 内部的核心是一个由二进制权重电容阵列（$C, C, 2C, 4C, \dots, 2^{N-1}C$，高位数采用分段桥接电容减小总面积）兼具**采样保持器（S/H）与内建 DAC** 的电荷重分配网络：

```
                     采样阶段 (t_acq): S_in 闭合，CDAC 下极板接 Vin，上极板钳位至 V_cm
Vin ──[S_in]──┬──────┬──────┬──────────┬───[S_cm]─── V_cm
              │      │      │          │
             8C     4C     2C         1C            比较器           N-bit SAR
              │      │      │          ├──────────►(+)  │\          逐次逼近寄存器
             [S3]   [S2]   [S1]       [S0]         V_cm─┤ >────────► (N 个时钟节拍内
              │      │      │          │                │/            二分判决完毕)
             转换阶段 (t_conv): S_in 断开电荷冻结，逐位将下极板试投向 VREF 或 GND
```

1. **采集跟踪期（$t_{\text{acq}}$）**：输入开关闭合，外部运放向采样电容 $C_{\text{SH}}$ 充放电直至误差 $< 0.5\text{ LSB}$；在 `CONVST` 触发沿瞬间开关断开，**这一精确时刻 $t_0$ 的瞬时电压快照被永久冻结在电荷守恒节点上**。
2. **二分逼近转换期（$t_{\text{conv}} = N \cdot T_{\text{clk}}$）**：从最高位（MSB）开始依次试切至 $V_{\text{REF}}$，比较器判断节点电压高/低于阈值来决定保留 `1` 或退回 `0`，仅需 $N$ 个内部时钟（例如 16 位仅数百纳秒至 $1\text{ }\mu\text{s}$）即吐出完整码字。
3. **关键推论——零周期延迟（Zero-Cycle Latency）与无历史记忆**：第 $k$ 次转换的结果**100% 仅取决于 $t_k$ 时刻那一次快照电荷**，与第 $k-1$ 次采过什么电压毫无瓜葛！但电容制造的光刻匹配极限（约 $0.01\%$）将未校准 CDAC 的原生物理线性度卡在 $14\text{–}16\text{ bits}$（18–20 位精密 SAR 如 AD4003 依赖出厂激光修调或片上数字电容失配校准）。

### 1.2 $\Sigma\Delta$ ADC：反馈积分噪声整形 + $\mathrm{sinc}^K$ 数字抽取滤波

$\Sigma\Delta$ ADC 走了一条截然相反的路——放弃用昂贵的精密匹配电容做多比特硬比较，转而以极高调制时钟 $f_{\text{mod}} = \mathrm{OSR} \cdot 2 f_B$（通常数百 $\text{kHz}$ 至数 $\text{MHz}$）运行一个粗糙的 1-bit（或低比特）比较器（天然无微分非线性失配！），并把它包裹在 $M$ 阶模拟积分负反馈环内：

```
        ( + )      ┌──────────┐     ┌───────────┐              ┌──────────────────────┐
Vin ────►( Σ )────►│ 积分器xM │────►│1-bit量化器├─────┬───────►│ 数字抽取低通滤波器   ├──► 24-bit 输出
        ( - )      │ 1/(1-z^-1)     │ (+量化噪E)│     │ 1-bit  │ (sinc^3 / sinc^5/FIR)│    (f_data = f_mod/OSR)
          ▲        └──────────┘     └───────────┘   高速码流   └──────────────────────┘
          └────────────[ 1-bit 反馈 DAC ]─────────────┘
```

在离散 $z$ 域对量化误差 $E(z)$ 建立线性化闭环方程，输出 $Y(z)$ 对有用信号呈现低通/单位延迟传递函数（$\mathrm{STF}$），而对量化噪声呈现 **$M$ 阶高通差分传递函数（$\mathrm{NTF} = (1 - z^{-1})^M$）**：

$$
Y(z) = z^{-M} X(z) + \left(1 - z^{-1}\right)^M E(z), \qquad |\mathrm{NTF}(e^{j 2\pi f / f_{\text{mod}}})| = \left[2 \sin\!\left(\frac{\pi f}{f_{\text{mod}}}\right)\right]^M
$$

在直流与低频信号带 $f \ll f_{\text{mod}}$ 内，$\sin(\pi f / f_{\text{mod}}) \approx \pi f / f_{\text{mod}} \to 0$，绝大部分量化噪声能量被“铲”向了接近 $f_{\text{mod}}/2$ 的高频区！随后由片上**数字抽取滤波器（通常为三阶或五阶梳状积分级联滤波器 $\mathrm{sinc}^3 / \mathrm{sinc}^5$ 或宽带 FIR）**把高频整形噪声彻底削掉并降采样为输出数据率 $f_{\text{data}}$。对于 $M$ 阶 $\Sigma\Delta$ 调制器，过采样率 $\mathrm{OSR}$ 每翻一倍（$\times 2$），理论带内量化 $\mathrm{SNR}$ 暴涨 **$(6M + 3)\text{ dB}$**（等效增加 $M + 0.5\text{ bits}$：二阶调制器 $\mathrm{OSR}$ 翻倍即增 $2.5\text{ bits}$，在 $\mathrm{OSR} = 256$ 时轻松跨入 20–24 位分辨率区间）。

---

## 2. 四大核心工程差异与多路复用扫描延迟手算

在真实板卡设计中，决定生死的不是两者的原理框图，而是以下四项刚性指标差异：

| 核心工程维度 | **SAR ADC**（如 ADS8866, AD7606, STM32 内置 ADC） | **$\Sigma\Delta$ ADC**（如 ADS124S08, AD7124-8, **ADS1115**, ADS131M04） |
|--------------|---------------------------------------------------|--------------------------------------------------------------------------|
| **1. 单次转换群延迟与闭环控制适用性** | **微秒至亚微秒级零周期延迟**（采样结束 $0.5\text{–}2\text{ }\mu\text{s}$ 即拿结果），是 $20\text{ kHz}$ 电机电流环、数字电源 PID 闭环的唯一选择（除非用高速低延迟专用 $\Sigma\Delta$ 解调器） | **毫秒级多周期移动平均延迟**（$\mathrm{sinc}^3$ 需填满 3 个输出周期才完全建立，宽带线性相位 FIR 更有 20–40 个周期的群延迟），放进高速反馈控制环会因滞后相移引发系统振荡 |
| **2. 多通道切换（MUX Scan）效率** | **极高**：通道无历史记忆，8 路切换总吞吐就等于 $f_s / 8$ | **严重折损**：切通道瞬间数字抽取滤波器里存着上一通道的旧历史，必须丢弃建立期数据，8 路扫描有效单通道速率跌至 $f_{\text{data}} / (8 \times 3)$ 以下！ |
| **3. 前端模拟抗混叠与运放驱动包袱** | **重**：第一混叠区紧贴 $f_s / 2$，需 2–4 阶有源抗混叠滤波器；且采样开关吸放电荷反冲（Kickback）强烈，通常需宽带运放驱动 RC 电荷桶 | **极轻**：第一混叠折叠区远在调制时钟 $f_{\text{mod}} - f_B$（数百 $\text{kHz}$ 至 $\text{MHz}$ 处），芯片外只需放一节极廉价的无源一阶 RC 即可压死混叠；且多数精密 $\Sigma\Delta$ 内置高输入阻抗可编程增益放大器（PGA，$G = 1\text{–}128$），电桥/热电偶可**免外部运放直连** |
| **4. 工频 $50/60\text{ Hz}$ 陷波能力** | 无原生陷波，必须以高速连续采样后由 MCU 跑数字滤波器 | **原生内置**：将 $\mathrm{sinc}^3$ 输出速率设为 $20\text{ SPS}$ 或 $10\text{ SPS}$ 时，梳状滤波器的传输零点恰好同时踩死在 **$50\text{ Hz}$ 与 $60\text{ Hz}$** 整数倍上，单芯片提供 $> 80\text{–}100\text{ dB}$ 工频共模/串模抑制！ |

> **常见器件归类纠偏**：许多入门资料看到 I²C 四通道 16 位芯片 **TI ADS1115**（最高 $860\text{ SPS}$）带多路选择器就误以为它是 SAR ADC——查阅 ADS1115 数据手册首页即知，它是一颗**内置 PGA 与基准的 $\Sigma\Delta$ ADC**（在单次触发 Single-Shot 模式下由片上状态机自动等待一次完整调制抽取建立后休眠）。真正的独立 16 位精密 SAR 代表芯片是 **TI ADS8860 / ADS8866**、**ADI AD7680 / AD7685** 及多通道同步采样的 **AD7606**。

### 多通道轮询建立时间（Settling Time）不跳步对比算例

**工程场景**：一台 8 通道工业温度/压力数据采集模块，要求对全部 8 个通道做循环巡检，每个通道每 **$20\text{ ms}$（即每通道刷新率 $50\text{ Hz}$）**必须拿到一个完全无串扰的有效更新值。

- **若采用 16 位 SAR ADC（如 $100\text{ kSPS}$ 级芯片 + 8 选 1 MUX）**：
    切完 MUX 后等待前端 RC 建立 $t_{\text{mux}} = 10\text{ }\mu\text{s}$，转换耗时 $10\text{ }\mu\text{s}$，扫完一轮 8 个通道总共只需 $8 \times 20\text{ }\mu\text{s} = \mathbf{0.16\text{ ms}}$！余下 $19.84\text{ ms}$ 甚至可以对每通道连采 64 次做软件均值降噪，或者直接把芯片关断省电。
- **若采用单核带内置 MUX 的 24 位 $\Sigma\Delta$ ADC（工作在传统连续 $\mathrm{sinc}^3$ 模式）**：
    $\mathrm{sinc}^3$ 滤波器的冲激响应跨越 **3 个完整数据输出周期**（$3 / f_{\text{data}}$）。为了在 $20\text{ ms}$ 内轮流让 8 个通道各自彻底排空旧通道历史并完成建立，单通道允许驻留上限为 $T_{\text{ch}} = 20\text{ ms} / 8 = 2.5\text{ ms}$。扣除切通道后的调制器模拟稳定死区 $t_{\text{dead}} \approx 0.25\text{ ms}$，3 个抽取周期必须在 $2.25\text{ ms}$ 内跑完：

    $$
    \frac{3}{f_{\text{data}}} \le 2.25\text{ ms} \implies f_{\text{data}} \ge \frac{3}{0.00225\text{ s}} = \mathbf{1333\text{ SPS}}!
    $$

    明明用户每通道只需要 $50\text{ Hz}$ 的慢数据，你却被迫把 $\Sigma\Delta$ 芯片的数据输出率开高到 **$2000\text{ SPS}$** 档位！这一开高不仅完全丧失了 $50/60\text{ Hz}$ 工频陷波零点，还让过采样率 $\mathrm{OSR}$ 缩水了 40 倍，无噪声分辨率当场从 $20\text{ bits}$ 掉到 $16.5\text{ bits}$。
    - *现代芯片改良手段*：新型多路 $\Sigma\Delta$（如 TI ADS124S08 的 `Low-Latency Filter` 或 ADI AD7124 的 `Single-Cycle Settling` 模式）在检测到写 MUX 寄存器瞬间自动硬件复位累加器并在首个调整周期吐出全建立值，可将开高倍数从 $\times 3$ 降到约 $\times 1.2\text{–}1.5$；而在三相电力谐波计量等要求多路严格同相位的场景，则直接选用内部集成 **4–8 个独立并行 $\Sigma\Delta$ 调制器内核**的同步采样芯片（如 TI **ADS131M04 / ADS131M08**），彻底免去 MUX 切换。

---

## 3. 电池供电节点的能耗账本：单次采样焦耳数对比

在纽扣电池（如 CR2032，$220\text{ mAh}$）供电、每 10 秒才唤醒采 1 个点的超低占空比无线传感器中，不能只看芯片工作电流 $I_{\text{active}}$（mA），必须核算**拿到 1 个有效数据所需的总电荷量 $Q_{\text{conv}} = I_{\text{active}} \cdot t_{\text{on}}$**：

1. **SAR 间歇突发采样（零静态待机）**：SAR 的电容阵列无静态偏置，转换功耗与采样率严格成正比。以 16 位低功耗 SAR（如 ADS8866，$3\text{ V}$ 下 $100\text{ kSPS}$ 满速工作电流约 $0.4\text{ mA}$，转换完毕自动掉电至 $< 0.1\text{ }\mu\text{A}$）为例：单次唤醒采样 + 转换总开启时间仅 $t_{\text{on}} = 10\text{ }\mu\text{s}$，单点消耗电荷：

    $$
    Q_{\text{SAR}} = 0.4\text{ mA} \times 10 \times 10^{-6}\text{ s} = \mathbf{4.0\text{ nC}}
    $$

    按每 10 秒采 1 次折算，ADC 平均分摊电流仅为 $\frac{4.0\text{ nC}}{10\text{ s}} = \mathbf{0.4\text{ nA}}$（几乎为零！实际系统功耗取决于前端基准源上电建立的几百微秒）。
2. **$\Sigma\Delta$ 唤醒建立采样**：精密 $\Sigma\Delta$（如 AD7124-8 低功耗模式工作电流 $I_{\text{active}} = 0.35\text{ mA}$）虽然允许把微伏级电桥信号直连内部 PGA（省掉了外部仪表放大器几毫安的耗电！），但若为了抑制现场 $50\text{ Hz}$ 干扰设为 $20\text{ SPS}$ 单周期建立模式，每次从关断态唤醒必须持续供电等待至少 $t_{\text{on}} \approx 52\text{ ms}$ 才能吐出第 1 个有效点，单点消耗电荷：

    $$
    Q_{\Sigma\Delta} = 0.35\text{ mA} \times 52 \times 10^{-3}\text{ s} = \mathbf{18.2\text{ }\mu\text{C}} \quad (\text{是 SAR 本体的 } 4550\text{ 倍!})
    $$

    每 10 秒采 1 次平均分摊电流为 $1.82\text{ }\mu\text{A}$——对 CR2032 依然完全可接受，且因为省去了外部高功耗 INA + 抗混叠运放，**测微伏级小信号时“内置 PGA 的 $\Sigma\Delta$”整链总能耗反而常常低于“外部 INA + 驱动运放 + SAR”组合**；而**测分压已达伏特级的电池电压或 NTC 热敏电阻时，MCU 内置或外置低功耗 SAR 则在能耗上碾压 $\Sigma\Delta$**。

---

## 4. 工程选型速查与失效边界

- **必选 SAR ADC 的硬场景**：
    1. 闭环实时控制（电机 FOC 相电流采样、数字开关电源电压/电流环、超声回波飞行时间 ToF），要求采样到输出延迟 $< 5\text{ }\mu\text{s}$，且采样时刻必须与 PWM 定时器中心点 `TRGO` 硬件纳秒级对齐；
    2. 单芯片高通道数（$8\text{–}16$ 路）高速轮询扫描，每通道带宽 $> 1\text{ kHz}$；
    3. 极低占空比突发采样伏特级大信号（电池单体巡检、电容放电瞬态捕捉）。
- **必选 $\Sigma\Delta$ ADC 的硬场景**：
    1. 满量程仅几毫伏至几十毫伏的精密直流/慢变传感器（应变称重电桥、PT100/PT1000 铂电阻、热电偶、电化学皮安/纳安气体与生物电极），需要 **18–22 位无跳码直流高动态范围 + 片上低温漂 PGA + 原生 $50/60\text{ Hz}$ 工频陷波**；
    2. 高动态范围音频、高分辨率声纳与电网电能质量同步采样（选用多核同步宽带 $\Sigma\Delta$ 如 ADS131M0x / AD7768，借助平坦通带 FIR 省去复杂的高阶模拟匹配抗混叠滤波器）。

---

## 参考文献

1. Schreier, R., & Temes, G. C. (2017). *Understanding Delta-Sigma Data Converters* (2nd ed.). Wiley-IEEE Press.
2. Kester, W. (2009). *MT-021: ADC Architectures II: Successive Approximation ADCs* & *MT-022 / MT-023: ADC Architectures III & IV: Sigma-Delta ADC Basics and Advanced Concepts*. Analog Devices Tutorials.
3. Texas Instruments. (2021). *SBAA385: SAR vs. Delta-Sigma ADCs — Choosing the Right Architecture for Your Application* & *SBAA230: Delta-Sigma ADC Basics*. Application Reports.
4. Analog Devices. (2020). *AD7124-8 Low Noise, Low Power, 24-Bit Sigma-Delta ADC with PGA and Reference Datasheet* & *AD7606 8-Channel DAS with 16-Bit, Bipolar Input, Simultaneous Sampling SAR ADC Datasheet*.
