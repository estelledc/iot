---
schema_version: '1.0'
id: adc-dma-continuous-sampling
title: ADC+DMA连续采样实时数据采集系统设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - dma-controller-mcu-optimization
  - adc-sar-vs-sigma-delta
tags:
  - ADC
  - DMA
  - 连续采样
  - 双缓冲
  - 定时器触发
  - 过采样
  - STM32
---
# ADC+DMA连续采样实时数据采集系统设计

## 1. 工程痛点：为什么能读出电压的 ADC 代码一做 FFT 频谱分析就满屏假谐波与丢帧？

在轴承故障振动监测（$25.6\text{ kSPS}$ 三轴加速度采集）或配电网电能质量谐波计量（$12.8\text{ kSPS}$ 六通道电压电流同步采样）中，许多原型代码最初采用软件定时循环调用 `HAL_ADC_Start()`，或直接开启 ADC 自自由运行模式（Free-Running `ContinuousConvMode = ENABLE`）。一旦进入真实频谱测试，立刻暴露出三大硬伤：
1. **孔径与触发抖动（Aperture/Trigger Jitter）毁掉信噪比**：软件触发受中断抢占与分支路径影响，相邻采样点时间间隔波动达数微秒；而 ADC 内部连续模式依赖经过分频的模拟时钟，无法与精确的毫秒/赫兹工程采样率对齐，导致 FFT 出现严重的频谱泄漏与虚假旁瓣。
2. **多通道扫描串扰（Channel Crosstalk）**：前一个通道接低阻运放输出（$3.0\text{ V}$），下一个通道接高内阻 NTC 分压网络（$100\text{ k}\Omega$，$0.5\text{ V}$）。由于片内采样保持电容 $C_{\text{ADC}}$ 充电时间不足，高阻通道读数被前一通道残余电荷“拉偏”数十个 LSB！
3. **缓冲区覆写撕裂（Buffer Tearing）**：CPU 正在对缓冲区做 1024 点浮点 FFT（耗时 $1.8\text{ ms}$）时，后台环形 DMA 已经绕回并改写了该缓冲区的前几十个点，造成相位跳变伪影。

一套合格的实时数据采集链路，必须由 **硬件定时器 `TRGO` 零抖动触发 + 外部阻抗匹配的采样保持周期计算 + DMA Circular 乒乓双半区解耦 + 过采样抽取预算** 四环严密咬合而成。

---

## 2. 硬件级零抖动采集数据流与乒乓双缓冲时序

标准工业采集拓扑彻底将 CPU 移出采样触发路径：由挂载在高精度晶振（HSE）时钟树下的硬件定时器产生更新事件（`TIM_TRGO_UPDATE`），通过芯片内部硬连线直达 ADC 触发端；ADC 按预设序列完成多通道扫描转换，每完成一个通道即产生一次 DMA 请求，由 DMA 控制器自动搬入 SRAM 乒乓环形区。

```text
[HSE 晶振时钟] ──► [TIMx 硬件计数器 ARR 重载] ──(硬连线 TRGO 脉冲, 零软件抖动)──► [SAR ADC 扫描序列器]
                                                                                         │
   ┌─────────────────────────── 每通道 EOC 触发 16-bit P2M DMA 搬运 ◄─────────────────────┘
   ▼
SRAM 连续环形缓冲区 adc_buf[2 * N_half]（物理上 1 块数组，逻辑上由 HT / TC 中断切为 Ping-Pong 两半）：
+---------------------------------------+---------------------------------------+
|  Ping 半区: adc_buf[0 .. N_half-1]    |  Pong 半区: adc_buf[N_half .. 2N-1]   |
|  [CH0,CH1,CH2,CH3, CH0,CH1,CH2,CH3..] |  [CH0,CH1,CH2,CH3, CH0,CH1,CH2,CH3..] |
+---------------------------------------+---------------------------------------+
                                        ▲                                       ▲
                              DMA 写满前半触发 HT 中断                DMA 写满全区触发 TC 中断并回绕 0
                              ──► 唤醒 DSP 任务处理 Ping              ──► 唤醒 DSP 任务处理 Pong
                              （同时 DMA 安全写入 Pong）              （同时 DMA 安全写入 Ping）
```

**不覆写实时性不变量（No-Overrun Condition）**：设总扫描通道数为 $M$，每通道采样率为 $f_s$，单半区容纳每个通道 $K$ 个时间步（即单半区总样本数 $N_{\text{half}} = M \cdot K$）。则留给 CPU 完成解交织、数字滤波、FFT 与入队的最坏允许执行窗口（Deadline）$T_{\text{deadline}}$ 为：

$$T_{\text{deadline}} = \frac{K}{f_s} = \frac{N_{\text{half}}}{M \cdot f_s}$$

CPU 侧包含最高优先级中断抢占在内的最坏响应时间 $R_{\text{DSP, wc}}$ 必须严格满足 $R_{\text{DSP, wc}} < T_{\text{deadline}}$，否则未消费完的半区将被回绕的 DMA 新样本静默覆盖。

---

## 3. 核心物理公式与全链路不跳步手算算例

### 3.1 外部源阻抗与 SAR ADC 最小采样时间推导

逐次逼近型（SAR）ADC 前端可等效为外部信号源内阻 $R_{\text{AIN}}$（加外部 RC 滤波电阻）、芯片多路复用开关电阻 $R_{\text{ADC}}$ 与内部采样保持电容 $C_{\text{ADC}}$ 组成的串联一阶 RC 充电网络。要在采样开关闭合窗口 $t_s$ 内，使 $C_{\text{ADC}}$ 从最坏满量程跳变（$\Delta V = V_{\text{REF+}}$）充放电稳定到 **$0.5\text{ LSB}$ 误差带**（即残余误差比例 $\le \frac{0.5}{2^N} = \frac{1}{2^{N+1}}$）以内，必须满足：

$$e^{-t_s / \tau} \le \frac{1}{2^{N+1}} \implies t_s \ge (R_{\text{AIN}} + R_{\text{ADC}}) \cdot (C_{\text{ADC}} + C_{\text{parasitic}}) \cdot (N + 1)\ln 2$$

对于 $N = 12\text{ bit}$ ADC，$(12 + 1)\ln 2 = 13 \times 0.69315 \approx 9.011$ 个 RC 时间常数；对于 $N = 16\text{ bit}$ ADC，则需要 $17\ln 2 \approx 11.784$ 个时间常数！

### 3.2 四通道振动+温度采集系统完整参数手算

**工程需求**：使用 STM32F407（APB2 时钟 $84\text{ MHz}$，ADC 时钟二分频 $f_{\text{ADC}} = 42\text{ MHz}$ 超限不可用，故须选 **四分频 $f_{\text{ADC}} = 21\text{ MHz}$**，对应 $T_{\text{ADC}} = 47.62\text{ ns}$；查手册 `DS8626` 得 $R_{\text{ADC, max}} = 6\text{ k}\Omega$，$C_{\text{ADC}} = 4\text{ pF}$，引脚寄生电容 $C_p = 5\text{ pF}$）。需同步扫描 $M = 4$ 个通道，每通道采样率 $f_s = 20\text{ kSPS}$（采样触发周期 $T_{\text{trig}} = 1 / 20\text{ kHz} = 50\ \mu\text{s}$）：
- CH0–CH2：三轴压电振动运放输出（串联抗混叠 RC 滤波电阻 $R_{\text{AIN1}} = 1\text{ k}\Omega$）；
- CH3：壳体 NTC 温度分压（未加缓冲跟随器时等效戴维南源阻抗 $R_{\text{AIN2}} = 50\text{ k}\Omega$）。

**第一步：逐通道核算最小采样周期数 $N_{\text{smp}}$**
- CH0–CH2（$R_{\text{AIN1}} = 1\text{ k}\Omega$）：

    $$t_{s1, \min} = (1000 + 6000)\ \Omega \times (4 + 5)\text{ pF} \times 9.011 = 7000 \times 9 \times 10^{-12} \times 9.011 \approx 567.7\text{ ns}$$

    折算 ADC 时钟周期：$567.7\text{ ns} / 47.62\text{ ns} = 11.92\text{ cycles}$，向上取 STM32F4 硬件档位 **`15 cycles`**（实得 $714.3\text{ ns} > 567.7\text{ ns}$，达标）。
- CH3（$R_{\text{AIN2}} = 50\text{ k}\Omega$）：

    $$t_{s2, \min} = (50000 + 6000)\ \Omega \times 9\text{ pF} \times 9.011 \approx 4.542\ \mu\text{s} \implies \frac{4542\text{ ns}}{47.62\text{ ns}} = 95.38\text{ cycles}$$

    向上取硬件档位 **`112 cycles`**（实得 $5.333\ \mu\text{s}$，无需外加运放即可将通道串扰压在 $0.5\text{ LSB}$ 以内；或者在 NTC 引脚并联一颗 $100\text{ nF}$ 储能飞跨电容作为电荷水库！）。

**第二步：校验单轮 4 通道扫描总耗时是否装得进 $50\ \mu\text{s}$ 触发周期**
12 位 SAR 逐次逼近固定转换开销为 $12\text{ cycles}$，故单次 `TRGO` 触发后 4 通道串行扫描总耗时 $T_{\text{scan}}$：

$$T_{\text{scan}} = \bigl[3 \times (15 + 12) + 1 \times (112 + 12)\bigr] \times 47.62\text{ ns} = (81 + 124) \times 47.62\text{ ns} = 205 \times 47.62\text{ ns} \approx 9.762\ \mu\text{s}$$

因 $9.762\ \mu\text{s} < 50\ \mu\text{s}$ 触发周期，甚至留有充足余量开启 **$4\times$ 硬件过采样**（$4 \times 9.762 = 39.05\ \mu\text{s} < 50\ \mu\text{s}$）！开启 $\text{OSR} = 4$ 累加右移 1 位后，白噪声条件下的信噪比提升 $\Delta\text{SNR} = 10\log_{10}(4) = 6.02\text{ dB}$，等效多挣 **$\Delta\text{ENOB} = 0.5\log_2(4) = +1.0\text{ bit}$** 有效分辨率。

**第三步：定时器分频与乒乓 SRAM 内存账本**
- `TIM3` 挂载于 APB1 定时器倍频时钟 $f_{\text{TIM}} = 84\text{ MHz}$。设 `PSC = 20`（$21$ 分频得 $4\text{ MHz}$），`ARR = 199`（$200$ 计数周期），则精确触发频率 $f_{\text{TRGO}} = \frac{84\text{ MHz}}{(20+1)(199+1)} = 20.000\text{ kHz}$。
- 若 DSP 任务做一次 $K = 512$ 点 FFT + 特征提取最坏耗时 $4.2\text{ ms}$，则单半区时间窗 $T_{\text{deadline}} = 512 / 20\text{ kHz} = 25.6\text{ ms} \gg 4.2\text{ ms}$（安全裕量 $6.1\times$）。
- 总环形缓冲区占用 SRAM：$2 \times M \times K \times 2\text{ Bytes} = 2 \times 4 \times 512 \times 2 = 8{,}192\text{ Bytes}$（仅 $8\text{ KB}$）。

---

## 4. 生产级 C 实现：TIM TRGO + 多通道扫描 + 乒乓过载检测

在实际固件中，不仅要在半满/全满中断中通知处理任务，**还必须加入“双半区未消费覆盖检测计数器”**，以便在系统发生意外调度阻塞时立刻捕获丢帧故障，而非带着拼接撕裂的波形做错误诊断：

```c
#include "stm32f4xx_hal.h"
#include <stdint.h>

#define NUM_CH          4U
#define FFT_PTS         512U
#define HALF_SAMPLES    (NUM_CH * FFT_PTS)       /* 2048 个 uint16_t */
#define TOTAL_SAMPLES   (2U * HALF_SAMPLES)      /* 4096 个 uint16_t (8 KB) */

static uint16_t s_adc_dma_buf[TOTAL_SAMPLES];
static volatile uint32_t s_ready_mask   = 0U;    /* bit0: Ping 就绪, bit1: Pong 就绪 */
static volatile uint32_t s_overrun_cnt  = 0U;    /* 软过载丢帧告警计数器 */

static int16_t s_vib_x[FFT_PTS], s_vib_y[FFT_PTS], s_vib_z[FFT_PTS];
static uint16_t s_ntc_raw[FFT_PTS];

/* DMA 半传输完成 ISR 回调：前半区 [0 .. HALF_SAMPLES-1] 写入完毕 */
void HAL_ADC_ConvHalfCpltCallback(ADC_HandleTypeDef *hadc) {
    (void)hadc;
    if (s_ready_mask & 0x01U) {
        s_overrun_cnt++; /* 上一轮 Ping 尚未消费完就被追尾覆盖！ */
    }
    s_ready_mask |= 0x01U;
}

/* DMA 全传输完成 ISR 回调：后半区 [HALF_SAMPLES .. TOTAL_SAMPLES-1] 写入完毕 */
void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *hadc) {
    (void)hadc;
    if (s_ready_mask & 0x02U) {
        s_overrun_cnt++; /* 上一轮 Pong 尚未消费完就被追尾覆盖！ */
    }
    s_ready_mask |= 0x02U;
}

/* 解交织与直流偏置去除（主任务 / RTOS 工作线程中调用） */
static void deinterleave_and_process(const uint16_t *half_ptr) {
    for (uint32_t i = 0; i < FFT_PTS; i++) {
        uint32_t base = i * NUM_CH;
        s_vib_x[i]   = (int16_t)half_ptr[base + 0U] - 2048;
        s_vib_y[i]   = (int16_t)half_ptr[base + 1U] - 2048;
        s_vib_z[i]   = (int16_t)half_ptr[base + 2U] - 2048;
        s_ntc_raw[i] = half_ptr[base + 3U];
    }
    /* 此处安全执行 512 点定点/浮点实数 FFT 与包络谱峰值提取 */
}

void daq_worker_poll(void) {
    if (s_ready_mask & 0x01U) {
        deinterleave_and_process(&s_adc_dma_buf[0]);
        __disable_irq();
        s_ready_mask &= ~0x01U;
        __enable_irq();
    }
    if (s_ready_mask & 0x02U) {
        deinterleave_and_process(&s_adc_dma_buf[HALF_SAMPLES]);
        __disable_irq();
        s_ready_mask &= ~0x02U;
        __enable_irq();
    }
}
```

---

## 5. 真实失效边界与工程防坑清单

1. **忘记置位 `DMAContinuousRequests = ENABLE` 导致“只采一圈就死机”**：
    在 STM32F4/F7 上，仅仅把 DMA Stream 设为 `DMA_CIRCULAR` 是不够的！如果 ADC 控制寄存器 `ADC_CR2.DDS`（对应 HAL 的 `hadc.Init.DMAContinuousRequests`）处于默认的 `DISABLE` 状态，ADC 硬件在发满第一轮 `TOTAL_SAMPLES` 个 DMA 请求后就会停止继续向 DMA 控制器发请求，现象是缓冲区永远停在开机前几十毫秒的波形不再刷新。
2. **定时器采样抖动 vs 相位倾斜（Inter-Channel Phase Skew）**：
    单颗 SAR ADC 扫描 4 个通道是**分时复用串行转换**，CH0 与 CH1 之间存在固定的 $\Delta t = (15+12)\times 47.62\text{ ns} \approx 1.286\ \mu\text{s}$ 时间差。对于 $50\text{ Hz}$ 工频交流电，这已带来 $\Delta\phi = 360^\circ \times 50 \times 1.286\times 10^{-6} \approx 0.023^\circ$ 相位差；到了 $2\text{ kHz}$（40 次谐波）时相位差扩大到 **$0.93^\circ$**，会导致有功/无功功率 $P = V I \cos\phi$ 计量失准！做三相功率因数计量时，必须启用芯片的 **Dual/Triple ADC 同步规则模式（Simultaneous Mode，`ADC1`+`ADC2`+`ADC3` 在同一 `TRGO` 边沿同时闭合采样保持开关）**。
3. **过采样的物理失效前提**：
    过采样每 $4\times$ 提升 $1\text{ bit}$ 分辨率的数学推导，严格依赖两个前提：① 输入端存在幅值至少跨过 $0.5\text{–}1\text{ LSB}$ 的**不相关高斯白噪声（Dithering）**——若输入信号死寂无噪声，采样 256 次累加出来的依然是同一个阶梯量化码，分辨率零提升；② **过采样无法改善 ADC 的积分非线性（INL）与谐波失真（THD）**，一颗 INL 为 $\pm 4\text{ LSB}$ 的 12 位片内 ADC，就算做 $256\times$ 过采样凑出 16 位数字，其绝对直流线性精度依然停留在 $10\text{–}11\text{ bit}$ 水平。

---

## 参考文献

[1] STMicroelectronics, *AN2834: How to Optimize the ADC Accuracy in the STM32 MCUs*, Rev. 9, 2023 (External Source Impedance & Sampling Time Derivation).  
[2] STMicroelectronics, *AN3116: STM32's ADC Modes and Their Applications*, Rev. 2, 2020 (Timer-Triggered Scan & Simultaneous Dual/Triple Modes).  
[3] STMicroelectronics, *AN4073: How to Improve ADC Accuracy When Using STM32F2xx and STM32F4xx Microcontrollers*, Rev. 5, 2017.  
[4] Silicon Laboratories, *AN118: Improving ADC Resolution by Oversampling and Averaging*, Rev. 1.3, 2013.  
[5] W. Kester, *The Data Conversion Handbook*, Analog Devices / Newnes, 2005 (Chapter 2 & Chapter 5: Sampling and Aperture Jitter).
