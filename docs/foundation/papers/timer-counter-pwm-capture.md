---
schema_version: '1.0'
id: timer-counter-pwm-capture
title: 定时器计数器PWM与输入捕获应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - pwm-motor-control-embedded
  - interrupt-priority-nvic-design
tags:
  - 定时器
  - PWM
  - 输入捕获
  - 编码器
  - 输出比较
  - MCU外设
  - 嵌入式
---

# 定时器计数器PWM与输入捕获应用

如果在嵌入式固件中用软件延时或 SysTick 中断翻转 GPIO 来驱动 $20\text{ kHz}$ 电机逆变桥（周期 $50\text{ }\mu\text{s}$），哪怕系统中发生一次耗时 $2.5\text{ }\mu\text{s}$ 的串口或 DMA 高优先级中断抢占，等效占空比就会瞬间产生 $5\%$ 的随机抖动，引发电机转矩脉动甚至上下桥臂直通炸管；同理，在软件中断里读取计数器测量超声波回波或流量计脉冲宽度时，NVIC 入栈与中断排队延迟也会直接叠加成几十厘米的测距误差。

MCU 硬件定时器（Timer/Counter）解决的正是**与 CPU 执行流完全解耦的纳秒级确定性时序控制**：比较匹配（Output Compare / PWM）与边沿锁存（Input Capture）全部由独立数字逻辑在单一定时器时钟周期内完成，CPU 只需异步读写影子寄存器或通过 DMA 批量吞吐数据。

---

## 1. 硬件定时器数据通路与时钟树陷阱

以主流 ARM Cortex-M（如 STM32 TIM1/TIM2–TIM5）通用与高级定时器为例，核心硬件由四级流水单元组成：

```
              +-------------+    +------------------+    +-------------------+
f_TIM_CLK --->| 16-bit PSC  |--->| 16/32-bit CNT    |--->| 4x 捕获/比较 CCRx |---> PWM / 死区互补输出
(APB x1 / x2) | 分频: PSC+1 |    | 上界: ARR (含影子)|    | 边沿硬件锁存/匹配  |     (CHx / CHxN + BKIN)
              +-------------+    +--------+---------+    +---------+---------+
                                          |                        |
                                          v                        v
                                 更新事件 UEV (IRQ/DMA/ADC TRGO)  CCx 事件 (IRQ/DMA)
```

### 1.1 APB 总线倍频规则（最常见的“频率差一倍”根源）

定时器并非直接挂在 CPU 主频 `HCLK` 上，而是挂在低速/高速外设总线 `APB1` 或 `APB2` 上。在 STM32 等架构的时钟树（RCC）中有一条硬件铁律设定的倍频逻辑：

$$
f_{\text{TIM}} = \begin{cases} f_{\text{PCLK}}, & \text{当 APB 预分频系数 } = 1 \\ 2 \cdot f_{\text{PCLK}}, & \text{当 APB 预分频系数 } \in \{2, 4, 8, 16\} \end{cases}
$$

**核对算例**：在 STM32F407（`HCLK = 168 MHz`）中，`APB1` 最大允许频率为 $42\text{ MHz}$，因此系统初始化设置 `APB1 Prescaler = 4`（$f_{\text{PCLK1}} = 42\text{ MHz}$）。由于分频系数不为 1，挂在 `APB1` 上的 TIM2–TIM5 实际输入时钟 $f_{\text{TIM}} = 2 \times 42\text{ MHz} = 84\text{ MHz}$；同理 `APB2 Prescaler = 2`（$f_{\text{PCLK2}} = 84\text{ MHz}$），挂在 `APB2` 上的高级定时器 TIM1/TIM8 实际输入时钟为 $168\text{ MHz}$。不核对 RCC 倍频状态直接代入 `PCLK` 计算，会导致实测 PWM 频率翻倍。

### 1.2 影子寄存器（Shadow Register）与动态改频安全

`PSC`、`ARR` 与 `CCRx` 均采用“预装载寄存器（Preload）+ 影子寄存器（Active Shadow）”双缓冲结构：
- 若未开启自动重载预装载（`ARPE = 0`），运行中途把 `ARR` 从 `2000` 改小为 `800`，而此刻 `CNT` 恰好计到 `1200`（已越过新 `ARR`），向上计数器将无法匹配 `800`，一直数到 16 位上限 `65535`（或 32 位 `0xFFFFFFFF`）才回零，造成长达数毫秒甚至数十秒的失控长脉冲！
- 开启预装载（`ARPE = 1`, `OCxPE = 1`）后，CPU 写入的新周期与新占空比会暂存在预装载寄存器中，严格等到当前周期结束、触发更新事件（UEV）的同一时钟沿才原子同步到影子寄存器，彻底杜绝毛刺与越界。

---

## 2. PWM 信号生成、分辨率权衡与死区计算

### 2.1 边沿对齐与中心对齐模式的频率、占空比及分辨率

在**边沿对齐（Edge-Aligned，向上或向下计数）**模式下，`CNT` 从 `0` 递增到 `ARR` 共经历 $(\text{ARR} + 1)$ 个计数节拍后归零（注意 `+1` 的硬件计数值关系）：

$$
f_{\text{PWM,edge}} = \frac{f_{\text{TIM}}}{(\text{PSC} + 1)(\text{ARR} + 1)}, \qquad D = \frac{\text{CCR}}{\text{ARR} + 1}
$$

在电机矢量控制（FOC）或全桥逆变器常用的**中心对齐（Center-Aligned，先从 `0` 递增到 `ARR` 再递减回 `0`）**模式下，每个完整 PWM 周期包含 $2 \cdot \text{ARR}$ 个节拍，高电平脉冲左右对称分布在周期中心，可显著降低三相电流谐波并在波峰/波谷中点无干扰触发 ADC 采样（`TRGO`）：

$$
f_{\text{PWM,center}} = \frac{f_{\text{TIM}}}{2 \cdot (\text{PSC} + 1) \cdot \text{ARR}}, \qquad D = \frac{\text{CCR}}{\text{ARR}}
$$

两种模式下，PWM 的等效量化位宽（占空比分辨率）均取决于单个周期内的总台阶数 $N_{\text{steps}}$（边沿模式为 $\text{ARR}+1$，中心模式为 $\text{ARR}$）：

$$
N_{\text{res}} = \log_2(N_{\text{steps}})\text{ bits}
$$

在固定定时器主频 $f_{\text{TIM}}$ 下，**载波频率 $f_{\text{PWM}}$ 与占空比分辨率 $N_{\text{res}}$ 严格成反比**：想把 PWM 频率提高 4 倍，`ARR` 就必须缩小 4 倍，占空比分辨率直接损失 $2\text{ bits}$。

### 2.2 逆变桥 PWM 与死区时间（Dead-Time）手算算例

**场景需求**：用 $f_{\text{TIM}} = 168\text{ MHz}$ 的高级定时器 TIM1 驱动三相无刷电机 H 桥，要求采用**中心对齐模式**，开关频率 $f_{\text{PWM}} = 20\text{ kHz}$，功率 MOSFET 关断延迟 $t_{d(\text{off})} = 85\text{ ns}$、下降时间 $t_f = 65\text{ ns}$，栅极驱动芯片（如 IR2110 / DRV8323）通道传播偏斜 $\Delta t_{\text{skew,max}} = 50\text{ ns}$。

1. **计算 `PSC` 与 `ARR`**：为获得最高占空比分辨率，取最高时钟即 $\text{PSC} = 0$：

    $$
    \text{ARR} = \frac{f_{\text{TIM}}}{2 \cdot (\text{PSC} + 1) \cdot f_{\text{PWM}}} = \frac{168 \times 10^6}{2 \times 1 \times 20 \times 10^3} = 4200
    $$

    此时有效占空比分辨率为 $\log_2(4200) \approx 12.04\text{ bits}$（最小占空比步进 $0.0238\%$），满占空比时 `CCR = 4200`。
2. **计算互补通道死区时间 $t_{\text{DT}}$**：上桥臂关断指令发出后，必须等其沟道彻底夹断，才能导通下桥臂，否则母线电容通过上下管直通（Shoot-Through）产生数十安培尖峰电流损毁功率管。考虑温度裕量系数 $1.5$：

    $$
    t_{\text{DT}} \ge 1.5 \times \left(t_{d(\text{off})} + t_f + \Delta t_{\text{skew,max}}\right) = 1.5 \times (85 + 65 + 50)\text{ ns} = 300\text{ ns}
    $$

3. **折算死区发生器寄存器 `BDTR.DTG[7:0]`**：当定时器死区分频 `CKD = 00` 时，死区基准步进 $t_{\text{dts}} = 1 / 168\text{ MHz} \approx 5.952\text{ ns}$。所需计数值为 $\lceil 300 / 5.952 \rceil = 51$（`0x33` $\le 127$，落在 `DTG[7:5] = 0xx` 线性区间），实得死区 $51 \times 5.952\text{ ns} = 303.6\text{ ns}$。同时必须将硬件比较器过流信号接入 `BKIN` 刹车引脚，一旦母线过流无需 CPU 介入即可在数十纳秒内硬件封锁全部 6 路 PWM 输出。

---

## 3. 输入捕获、溢出跨周期测频与正交编码器解码

### 3.1 考虑计数器回绕的输入捕获脉宽/周期计算

输入捕获（Input Capture）在引脚检测到指定边沿（经数字滤波器 `ICxF` 滤除窄毛刺后）的同一时钟沿，把当前 `CNT` 值硬件拷贝进 `CCRx`。当被测信号周期跨越 16 位 `ARR = 65535` 溢出边界时，若直接做无符号减法且溢出超过 1 次就会算错，标准做法是结合更新中断累计溢出次数 $K_{\text{ovf}}$：

$$
N_{\text{ticks}} = K_{\text{ovf}} \cdot (\text{ARR} + 1) + \text{CCR}_{\text{end}} - \text{CCR}_{\text{start}}, \qquad T_{\text{sig}} = \frac{N_{\text{ticks}} \cdot (\text{PSC} + 1)}{f_{\text{TIM}}}
$$

> **特殊优化技巧**：若采用 **32 位定时器**（如 STM32 TIM2 / TIM5），令 `PSC = 0, ARR = 0xFFFFFFFF`，在 $f_{\text{TIM}} = 84\text{ MHz}$ 下单次回绕周期长达 $2^{32} / (84 \times 10^6) \approx 51.13\text{ s}$。只要被测脉冲间隔小于 51 秒，利用 C 语言无符号 32 位减法的模 $2^{32}$ 环绕特性 `(uint32_t)(ccr_now - ccr_prev)`，**即使跨越一次 `0xFFFFFFFF -> 0` 边界也无需统计溢出中断，差值依然精确无误**。

### 3.2 测周法 vs 直接测频法的精度交叉点

测量外部方波频率 $f_x$ 时存在两种互补策略，其相对量化误差（$\pm 1$ 个计数误差）截然不同：

- **测周法（输入捕获测单个周期）**：用高频基准时钟 $f_{\text{TIM}}$ 数被测信号 1 个周期内的节拍数 $N = f_{\text{TIM}} / f_x$，相对误差为：

    $$
    \left|\frac{\Delta f}{f_x}\right|_{\text{period}} \approx \frac{1}{N} = \frac{f_x}{f_{\text{TIM}}}
    $$

    频率越低误差越小；一旦 $f_x$ 接近兆赫兹，误差急剧恶化。
- **直接测频法（外部时钟模式 `ETR` + 固定闸门时间 $T_{\text{gate}}$）**：把被测信号作为定时器时钟源，在固定时间窗 $T_{\text{gate}}$ 内累计脉冲数 $M = f_x \cdot T_{\text{gate}}$，相对误差为：

    $$
    \left|\frac{\Delta f}{f_x}\right|_{\text{count}} \approx \frac{1}{M} = \frac{1}{f_x \cdot T_{\text{gate}}}
    $$

令两式相等，即可求得两种方法的**最优切换交叉频率 $f_{\text{cross}}$**：

$$
\frac{f_{\text{cross}}}{f_{\text{TIM}}} = \frac{1}{f_{\text{cross}} \cdot T_{\text{gate}}} \implies f_{\text{cross}} = \sqrt{\frac{f_{\text{TIM}}}{T_{\text{gate}}}}
$$

**算例**：若 $f_{\text{TIM}} = 84\text{ MHz}$，刷新闸门 $T_{\text{gate}} = 0.1\text{ s}$（$100\text{ ms}$），则交叉点 $f_{\text{cross}} = \sqrt{84 \times 10^6 / 0.1} \approx 28.98\text{ kHz}$。低于 $29\text{ kHz}$ 的转速/流量脉冲一律用输入捕获测周法，高于 $29\text{ kHz}$ 的射频分频或振荡器输出改用 `ETR` 外部计数测频法，全频段最大量化误差均可压在 $\le 3.5 \times 10^{-4}$（$0.035\%$）以内。

### 3.3 正交编码器 4 倍频硬件解码与抗抖动代码实现

增量式光电或磁编码器输出相位差 $90^\circ$ 的 A/B 两路方波。将定时器设为**编码器接口模式 `TI1 and TI2`（`SMS = 011`）**后，硬件状态机同时在 A 相与 B 相的上升沿和下降沿采样另一相电平，实现 **4 倍频计数**与**机械抖动自动抵消**（若转轴停在边沿处来回微振，A 相连续产生上升-下降沿而 B 相不变，`CNT` 会自动 `+1` 后立刻 `-1`，绝不累积虚假位移！）：

```c
#include "stm32f4xx_hal.h"

/* 初始化 16 位 TIM3 为 4 倍频正交编码器接口，带数字毛刺滤波 */
void encoder_tim3_init(TIM_HandleTypeDef *htim3) {
    TIM_Encoder_InitTypeDef enc = {0};
    htim3->Instance               = TIM3;
    htim3->Init.Prescaler         = 0;
    htim3->Init.CounterMode       = TIM_COUNTERMODE_UP;
    htim3->Init.Period            = 0xFFFF; /* 满 16 位模 65536 环绕 */
    htim3->Init.ClockDivision     = TIM_CLOCKDIVISION_DIV1;
    htim3->Init.AutoReloadPreload = TIM_AUTORELOAD_PRELOAD_DISABLE;

    enc.EncoderMode  = TIM_ENCODERMODE_TI12;        /* A/B 双边沿 4 倍频 */
    enc.IC1Polarity  = TIM_ICPOLARITY_RISING;
    enc.IC1Selection = TIM_ICSELECTION_DIRECTTI;
    enc.IC1Prescaler = TIM_ICPSC_DIV1;
    enc.IC1Filter    = 6; /* N=8 个采样周期数字滤波，滤除电机换向 EMI 窄脉冲 */
    enc.IC2Polarity  = TIM_ICPOLARITY_RISING;
    enc.IC2Selection = TIM_ICSELECTION_DIRECTTI;
    enc.IC2Prescaler = TIM_ICPSC_DIV1;
    enc.IC2Filter    = 6;

    HAL_TIM_Encoder_Init(htim3, &enc);
    HAL_TIM_Encoder_Start(htim3, TIM_CHANNEL_ALL);
}

/* 在固定周期 T_s (例如 1 ms = 0.001 s) 控制中断中安全读取位置与转速 */
float encoder_update_rpm(TIM_HandleTypeDef *htim3, int64_t *abs_counts,
                         uint32_t lines_ppr, float dt_sec) {
    static uint16_t prev_cnt = 0;
    uint16_t now_cnt = (uint16_t)__HAL_TIM_GET_COUNTER(htim3);

    /* 关键：利用有符号 int16_t 强转自动处理 16 位正反向跨零回绕
     * 前提：单周期 dt_sec 内最大脉冲变化量 |delta| 必须严格 < 32768 */
    int16_t delta = (int16_t)(now_cnt - prev_cnt);
    prev_cnt = now_cnt;

    *abs_counts += delta;
    float counts_per_rev = (float)(4U * lines_ppr);
    return ((float)delta * 60.0f) / (counts_per_rev * dt_sec);
}
```

**回绕安全边界核验**：上例中 `int16_t` 强转要求单次采样间隔 $\Delta t$ 内脉冲增量 $|\Delta N| < 32768$。对于 $1000\text{ PPR}$ 编码器（4 倍频后每转 $4000\text{ counts}$）、$\Delta t = 1\text{ ms}$ 控制周期，允许无混叠最高转速高达 $\frac{32767 \times 60}{4000 \times 0.001} \approx 491{,}505\text{ RPM}$，远超常规伺服电机极限；但若把采样周期拉长到 $100\text{ ms}$ 且电机高速运转在 $6000\text{ RPM}$（单周期 $\Delta N = 40{,}000 > 32767$），`int16_t` 就会发生方向反转混叠（把正转误判为反转）！

---

## 4. 常见失效边界与工程踩坑清单

1. **同一根定时器不能输出多种不同频率的硬件 PWM**：同一个 `TIMx` 的 4 个通道 `CH1..CH4` 共用唯一一个计数器 `CNT` 与周期寄存器 `ARR`。它们在标准 PWM 模式下只能拥有**相同频率、不同占空比**（各自独立的 `CCR1..CCR4`）。若硬件原理图误把 $50\text{ Hz}$ 舵机信号与 $20\text{ kHz}$ 风扇调速画在同一个定时器的两个通道上，软件只能将其中一个退化为输出比较翻转（Output Compare Toggle + ISR/DMA 动态递增 `CCRx`）补救。
2. **输入数字滤波器 `ICxF` 设得过大导致高频丢脉冲**：设置 `IC1Filter = 0xF`（在 $f_{\text{DTS}}/32$ 下连续 8 次采样一致才放行）能彻底滤除接触式按键与干簧管抖动，但其等效截止脉宽为 $\frac{32 \times 8}{84\text{ MHz}} \approx 3.05\text{ }\mu\text{s}$。若拿去接最高脉冲频率达 $250\text{ kHz}$（半周期仅 $2\text{ }\mu\text{s}$）的高线数主轴编码器，有效方波会被当成噪声全部吞掉，表现为低速正常、高速突然丢步归零。
3. **死区对低占空比线性度的非线性畸变（Dead-Time Distortion）**：在电机逆变器中，$300\text{ ns}$ 死区占 $20\text{ kHz}$（$50\text{ }\mu\text{s}$）周期的 $0.6\%$；若把开关频率盲目拉高到 $200\text{ kHz}$（周期 $5\text{ }\mu\text{s}$，如 GaN 驱动未换高速驱动器），同样的 $300\text{ ns}$ 死区会吃掉 $6\%$ 的有效电压矢量，导致相电流过零点出现严重死区削顶畸变，必须在控制环中加入基于相电流极性的死区电压前馈补偿。
4. **高频捕获中断风暴拖垮主循环**：不要在几十千赫兹以上的连续脉冲上开启每次边沿的 `CCxIE` CPU 中断！高频脉冲串采集应配置 `TIM_DMA_CC1` 让硬件把每次捕获的 `CCR1` 直接通过 DMA 循环搬入内存数组，CPU 仅在半满/全满中断中批量做均值与滤波处理。

---

## 参考文献

1. STMicroelectronics. (2023). *RM0090: STM32F405/415, STM32F407/417, STM32F427/437 and STM32F429/439 Advanced Arm-based 32-bit MCUs Reference Manual* (Chapters 17–18: Advanced-control & General-purpose Timers).
2. STMicroelectronics. (2023). *AN4776: General-Purpose Timer Cookbook for STM32 Microcontrollers*. Application Note.
3. STMicroelectronics. (2023). *AN4013: Introduction to Timers for STM32 MCUs*. Application Note.
4. Texas Instruments. (2020). *SPRUGE9E: TMS320x2802x, 2803x Piccolo Enhanced Pulse Width Modulator (ePWM) Module Reference Guide*.
