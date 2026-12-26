---
schema_version: '1.0'
id: dac-audio-output-iot
title: DAC在IoT音频输出与执行器控制中的应用
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 14
prerequisites:
  - dma-controller-mcu-optimization
  - signal-conditioning-amplifier-filter
tags:
  - DAC
  - I2S
  - PWM
  - 音频输出
  - 执行器控制
  - DMA
  - 数模转换
---
# DAC在IoT音频输出与执行器控制中的应用

## 1. 工程痛点：为什么片内 DAC 接上负载电压就塌陷一半，播语音更是满耳“咔嗒”爆音？

在智能门禁语音提示器、便携式电化学传感器恒电位仪偏置输出或工业比例调节阀（$0\text{–}10\text{ V}$ 模拟开度给定）设计中，工程师将数字控制量还原为连续模拟电压时，最容易踩中三个硬件陷阱：
1. **高输出阻抗分压塌陷**：为了压缩静态功耗或扩大到轨摆幅，工程师关闭了 MCU 片内 **数模转换器（Digital-to-Analog Converter, DAC）** 的内部运放缓冲器（`DAC_OutputBuffer = DISABLE`）。此时片内 R-2R 电阻梯形网络直接裸露到引脚，等效输出内阻高达 **$12\text{–}15\text{ k}\Omega$**！一旦外部接入输入阻抗为 $10\text{ k}\Omega$ 的执行器控制端，输出电压瞬间按分压比跌落 $60\%$。
2. **码字翻转毛刺与启停直流阶跃爆音（Pop/Click）**：用 12 位片内 R-2R DAC 直接推功放播报语音，不仅在最高位切换（如 `0x7FF` $\to$ `0x800`，全部 12 个模拟开关同时动作但导通延迟差几纳秒）时产生剧烈的**主进位毛刺脉冲（Major-Carry Glitch Impulse）**，而且播报开始时码字从 `0` 瞬间跳到中点偏置 `2048`（$1.65\text{ V}$ 阶跃），直接冲击扬声器纸盆发出刺耳的“啪”声。
3. **PWM+RC 等效 DAC 的纹波-响应死锁**：为省掉约 `0.40 USD` 的外置 DAC 芯片，用定时器 PWM 加一阶 RC 低通滤波生成比例阀给定电压，结果要么截止频率设太高导致残留几十毫伏锯齿纹波引起阀门电磁铁高频嗡鸣发热，要么把电容加大到 $10\ \mu\text{F}$ 导致阶跃响应拖尾数百毫秒、闭环位置控制震荡。

在 **MCU 内置 R-2R DAC、专用 $\Sigma\text{-}\Delta$ I2S 音频 DAC/功放、以及高阶滤波 PWM DAC** 之间做工程选型，核心在于算清分辨率步进、微分非线性单调性、输出阻抗与滤波传递函数这四笔硬账。

---

## 2. 三类数模转换硬件架构与信号链路对比

理想 $N$ 位单极性电压型 DAC 将无符号整数码字 $D \in [0, 2^N - 1]$ 映射为离散阶梯模拟电压（注意分母为 $2^N$，最大码字 $2^N-1$ 对应 $V_{\text{REF+}} - 1\text{ LSB}$）：

$$V_{\text{out}}(D) = V_{\text{REF+}} \cdot \frac{D}{2^N}, \qquad 1\text{ LSB} = \frac{V_{\text{REF+}}}{2^N}$$

当 $V_{\text{REF+}} = 3.300\text{ V}$ 时，8 位 DAC（如经典 ESP32 内置 DAC）步进为 $12.89\text{ mV}$，12 位 DAC（如 STM32F4/G4 内置 DAC）步进收细至 **$0.8057\text{ mV}$**，16 位工业外置 DAC（如 TI DAC8562）则达 **$50.35\ \mu\text{V}$**。

```text
[路径 A: 工业模拟给定 (0-10V / 精密偏置)]
  TIM6 TRGO ──► DMA ──► MCU 12-bit R-2R DAC (0..3.3V) ──► 轨到轨同相放大缓冲 (G = 3.03) ──► 0..10V 比例阀/变频器

[路径 B: 智能终端语音播报 (免模拟走线抗干扰)]
  Flash PCM/ADPCM ──► I2S DMA (BCLK/LRCLK/SDIN 数字三线) ──► MAX98357A (片内 Σ-Δ DAC + 3.2W D类全桥) ──► 4Ω/8Ω 喇叭

[路径 C: 极低成本慢变设定 (PWM 等效 DAC)]
  TIMx 高频 PWM (f_pwm) ──► R1 ──┬── R2 ──┬──► 运放电压跟随器 ──► 平滑直流 V_dc = D_duty * V_DD
                                C1       C2   (二阶低通压制基波纹波)
```

| 架构路线 | 代表硬件与接口 | 动态信噪比 / 有效精度 | 建立时间 $t_{\text{settle}}$ | 核心优势与物理短板 |
|----------|----------------|-----------------------|------------------------------|--------------------|
| **片内 R-2R / 电阻串 DAC** | STM32 12-bit DAC（寄存器/DMA） | $\text{INL} \approx \pm 2\text{–}4\text{ LSB}$，音频 $\text{SNR} \approx 68\text{ dB}$ | $2\text{–}4\ \mu\text{s}$（开内部缓冲） | 微秒级快响应，适合任意波形发生器与闭环控制；开缓冲后距离轨顶/轨底有 $0.2\text{ V}$ 盲区 |
| **I2S $\Sigma\text{-}\Delta$ 音频 DAC** | TI PCM5102A（线出）/ ADI MAX98357A（D 类直驱） | $16\text{–}32\text{ bit}$，$\text{SNR} = 92\text{–}112\text{ dB}$ | 群延迟约 $15\text{–}30 / f_s$（不适于微秒控制） | 过采样噪声整形 + 内置去毛刺与软斜坡静音（Soft-Mute），彻底消灭爆音；不可输出精准直流基准 |
| **PWM + 二阶低通滤波** | 任意带硬件定时器的低端 MCU | 取决于计数器位宽与 $V_{\text{DD}}$ 干净度（约 $8\text{–}10\text{ bit}$） | $5\text{–}50\text{ ms}$（受 RC 时间常数限制） | 零额外芯片 BOM；输出直接继承数字电源 $V_{\text{DD}}$ 上的全部开关纹波 |

---

## 3. 核心设计公式与两套不跳步工程手算算例

### 3.1 算例一：PWM 等效 10-bit DAC 的二阶 RC 滤波器纹波与响应时间手算

**设计目标**：在一颗无内置 DAC 的 Cortex-M0（主频 $f_{\text{TIM}} = 48\text{ MHz}$，数字供电经独立 LDO 稳压为 $V_{\text{DD}} = 3.300\text{ V}$）上，用 PWM 生成等效 **10 位分辨率**（$1\text{ LSB} = 3.300 / 1024 \approx 3.22\text{ mV}$）的直流控制电压，要求：**峰峰值残留载波纹波 $V_{\text{pp, ripple}} \le 1\text{ LSB} = 3.2\text{ mV}$**，同时 $10\% \to 90\%$ 阶跃建立时间尽量短。

1. **确定 PWM 载波频率 $f_{\text{pwm}}$**：
    10 位占空比分辨率要求定时器自动重装载周期 $N_{\text{ARR}} + 1 = 2^{10} = 1024$，预分频 `PSC = 0`：

    $$f_{\text{pwm}} = \frac{f_{\text{TIM}}}{2^{10}} = \frac{48\text{ MHz}}{1024} = 46.875\text{ kHz}$$

2. **基波幅值与所需滤波器衰减倍数 $A_{\text{req}}$**：
    占空比 $50\%$（最恶劣纹波工况）的 $0 \sim V_{\text{DD}}$ 方波，其傅里叶级数基波（频率 $f_{\text{pwm}}$）峰峰值幅度为：

    $$V_{\text{pp, fund}} = \frac{4}{\pi} V_{\text{DD}} \approx 1.2732 \times 3.300\text{ V} = 4.202\text{ V}$$

    要把 $4.202\text{ V}$ 压制到 $\le 3.22\text{ mV}$，滤波器在 $f_{\text{pwm}} = 46.875\text{ kHz}$ 处的幅频增益必须满足：

    $$\lvert H(j 2\pi f_{\text{pwm}}) \rvert \le \frac{3.22\text{ mV}}{4202\text{ mV}} = 7.663 \times 10^{-4} \quad (-62.31\text{ dB})$$

3. **对比一阶 RC 与二阶无源 RC 级联的响应速度差距**：
    - **若只用一阶 RC**（$-20\text{ dB/dec}$，高频增益近似 $f_c / f_{\text{pwm}}$）：需截止频率 $f_{c1} \le 46875 \times 7.663 \times 10^{-4} \approx 35.9\text{ Hz}$！其 $0 \to 99.9\%$（10-bit 稳定，约 $7\tau$）阶跃建立时间长达 $t_{\text{settle, 1st}} \approx \frac{7}{2\pi \times 35.9} \approx 31.0\text{ ms}$。
    - **改用二阶 RC 级联**（选 $R_1 = 10\text{ k}\Omega, C_1 = 10\text{ nF}$ 后接隔离/轻载 $R_2 = 33\text{ k}\Omega, C_2 = 3.3\text{ nF}$，两级时间常数 $\tau_1 = 100\ \mu\text{s}, \tau_2 \approx 108.9\ \mu\text{s}$，单级极点 $f_0 \approx 1.52\text{ kHz}$）：
        在 $f_{\text{pwm}} = 46.875\text{ kHz}$ 处（远高于极点约 $30.8$ 倍），二阶传递函数幅值衰减为：

        $$\lvert H_2(j 2\pi f_{\text{pwm}}) \rvert \approx \frac{1}{(2\pi f_{\text{pwm}} \tau_1)(2\pi f_{\text{pwm}} \tau_2)} = \frac{1}{(29.45)(32.07)} = \frac{1}{944.5} \approx 1.059 \times 10^{-3}$$

        只需将电容微调为标准值 **$R_1 = 10\text{ k}\Omega, C_1 = 12\text{ nF}$ 与 $R_2 = 33\text{ k}\Omega, C_2 = 3.9\text{ nF}$**（$\tau_1 = 120\ \mu\text{s}, \tau_2 = 128.7\ \mu\text{s}$），衰减即达 $\frac{1}{35.34 \times 37.90} = 7.46 \times 10^{-4}$，残留基波纹波 **$V_{\text{pp}} = 4202 \times 7.46 \times 10^{-4} = 3.13\text{ mV} < 1\text{ LSB}$**，而 $10\text{ bit}$ 完全建立时间仅需约 $8(\tau_1 + \tau_2) \approx \mathbf{2.0\text{ ms}}$——**比一阶 RC 快了 $15$ 倍以上**！

### 3.2 算例二：I2S 语音播报总线时钟、DMA 内存与 Flash 存储容量账本

**场景**：智能门锁采用单声道 $f_s = 16\text{ kHz}$、位深 $W = 16\text{ bit}$ PCM 格式通过 `MAX98357A` 播报总时长 $T = 12\text{ s}$ 的语音提示词库：
- **I2S 位时钟（BCLK）频率**：标准立体声帧包含左右两个时隙（即便只用左声道，I2S 帧仍含 2 个 Channel Slot）：

    $$f_{\text{BCLK}} = f_s \times 2 \times W = 16{,}000 \times 2 \times 16 = 512.0\text{ kHz}$$

- **裸 PCM vs IMA-ADPCM（4-bit/sample）Flash 占用对比**：
    - 裸 16-bit PCM：$16{,}000\text{ samples/s} \times 2\text{ B} \times 12\text{ s} = 384{,}000\text{ Bytes} = 375\text{ KB}$（对 $512\text{ KB}$ Flash MCU 负担极重）；
    - 离线编码为 **4-bit IMA-ADPCM**（压缩比 $4:1$）：仅占 **$96{,}000\text{ Bytes} = 93.75\text{ KB}$**，运行期在双半区各 $256\text{ samples}$（总计仅 $1\text{ KB}$ SRAM）的乒乓缓冲中断里用纯整数加移位实时解码（Cortex-M4 解码耗时占 CPU $<0.3\%$）。

---

## 4. 生产级 C 实现：软斜坡消爆音（Soft-Ramp）+ Timer/DMA 硬件波形生成

若必须使用 MCU 内置 12-bit DAC 输出提示音或启动模拟执行器，**严禁直接把输出寄存器从 `0` 一步拉到 `2048`**，必须在启停两端加入 S 型或线性斜坡过渡消除高频爆音分量：

```c
#include "stm32f4xx_hal.h"
#include <stdint.h>

extern DAC_HandleTypeDef hdac;
extern TIM_HandleTypeDef htim6;

/* 平滑斜坡步进：避免上电/播报启停瞬间 0 <-> 2048 直流阶跃冲击喇叭或比例阀 */
void dac_soft_ramp_to(uint16_t start_code, uint16_t target_code, uint32_t step_delay_us) {
    int32_t cur = (int32_t)start_code;
    int32_t dst = (int32_t)target_code;
    int32_t dir = (dst >= cur) ? 4 : -4; /* 每次微步进 4 LSB (~3.2 mV) */

    while ((dir > 0 && cur < dst) || (dir < 0 && cur > dst)) {
        HAL_DAC_SetValue(&hdac, DAC_CHANNEL_1, DAC_ALIGN_12B_R, (uint32_t)cur);
        cur += dir;
        /* 微秒级短延时（可用 DWT->CYCCNT 周期计数器实现精确无阻塞等待） */
        uint32_t start_cyc = DWT->CYCCNT;
        uint32_t wait_cyc  = step_delay_us * (SystemCoreClock / 1000000UL);
        while ((DWT->CYCCNT - start_cyc) < wait_cyc) { __NOP(); }
    }
    HAL_DAC_SetValue(&hdac, DAC_CHANNEL_1, DAC_ALIGN_12B_R, (uint32_t)dst);
}

/* 启动 TIM6 TRGO 触发 + DMA 循环输出任意定长波形表（0% CPU 占用） */
HAL_StatusTypeDef dac_start_lut_wave(const uint16_t *wave_lut, uint32_t lut_len, uint32_t update_hz) {
    /* TIM6 挂载 APB1 定时器时钟 (设 84 MHz)，计算 ARR 实现精确样点刷新率 */
    uint32_t tim_clk = 84000000UL;
    uint32_t arr     = (tim_clk / update_hz) - 1UL;
    __HAL_TIM_SET_PRESCALER(&htim6, 0U);
    __HAL_TIM_SET_AUTORELOAD(&htim6, arr);

    HAL_StatusTypeDef st = HAL_DAC_Start_DMA(&hdac, DAC_CHANNEL_1,
                                             (uint32_t *)wave_lut, lut_len, DAC_ALIGN_12B_R);
    if (st == HAL_OK) {
        HAL_TIM_Base_Start(&htim6);
    }
    return st;
}
```

---

## 5. 真实失效边界与硬件防坑准则

1. **片内缓冲器开启后的“上下轨 $200\text{ mV}$ 盲区”**：
    查阅 STM32 数据手册（如 `DS8626` DAC 电气特性表）：当 `DAC_OutputBuffer = ENABLE` 时，虽然输出阻抗从 $15\text{ k}\Omega$ 降到了低阻，但内部缓冲运放**并非真轨到轨输出**——其线性有效输出电压范围收缩为 **$0.2\text{ V} \sim (V_{\text{DDA}} - 0.2\text{ V})$**！也就是说写入码字 `0` 时引脚实际输出约 $180\text{–}200\text{ mV}$，永远下不到真 $0\text{ V}$（可能导致下游 0–10V 变频器无法完全停机）！**工程正解**：若需真 $0\text{ V}$ 至满幅且带载，应**关闭片内缓冲**，紧贴引脚外挂一颗低失调真轨到轨精密运放（如 `OPA333` 或 `TLV9061`，单颗约 `0.25 USD`，负轨饱和压降仅数毫伏）做高输入阻抗跟随或同相放大。
2. **闭环位置控制中的微分非线性非单调振荡（$\text{DNL} < -1\text{ LSB}$）**：
    对于开环播音，轻微的非线性人耳难以察觉；但在压电陶瓷纳米定位台或高精度阀门 PID 控制环路中，如果一颗廉价分立 R-2R 网络的 $\text{DNL} < -1\text{ LSB}$，意味着当 PID 控制器把数字码从 $k$ **增加** 到 $k+1$ 时，物理输出电压反而**倒退下降**了！这会在局部形成**正反馈极限环自激振荡**。闭环执行器选型必须确认数据手册明确承诺 **“Guaranteed Monotonic by Design（全温区保证单调性，$\lvert\text{DNL}\rvert < 1\text{ LSB}$）”**（电阻串 String DAC 架构天然保证单调，优于未修调 R-2R）。
3. **容性电缆负载诱发运放跟随器自激振铃**：
    用运放跟随器缓冲 DAC 输出后直接驱动 10 米屏蔽控制电缆（寄生电容高达 $1\text{–}2\text{ nF}$），容性负载会在运放开环输出电阻处引入附加滞后极点，吃光相位裕度导致输出叠加几十千赫兹的高频自激振荡。驱动长线必须在运放输出端串联一颗 **$47\text{–}100\ \Omega$ 隔离电阻 $R_{\text{iso}}$**（或采用环内双反馈 $R_{\text{iso}}$ 补偿拓扑）。

---

## 参考文献

[1] STMicroelectronics, *AN3126: Audio and Waveform Generation Using the DAC in STM32 Products*, Rev. 3, 2020.  
[2] STMicroelectronics, *AN4566: Extending the DAC Performance of STM32 Microcontrollers*, Rev. 3, 2020.  
[3] Texas Instruments, *High-Resolution PWM DAC Principles and Applications*, Application Report SLAA497, 2011.  
[4] Texas Instruments, *PCM510xA 2.1 VRMS DirectPath, 112/106/100 dB Audio Stereo DAC with 32-bit, 384-kHz PCM Interface*, Datasheet SLAS764C, 2015.  
[5] Analog Devices / Maxim Integrated, *MAX98357A/MAX98357B Tiny, Low-Cost, PCM Class D Amplifier with Class AB Performance*, Datasheet Rev. 12, 2019.
