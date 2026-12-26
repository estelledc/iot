---
schema_version: '1.0'
id: adc-calibration-offset-gain-error
title: ADC校准：失调误差与增益误差补偿
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - adc-resolution-snr-enob
  - adc-reference-voltage-design
tags:
  - ADC校准
  - 失调误差
  - 增益误差
  - 两点校准
  - 温漂补偿
  - 端到端校准
  - STM32
---
# ADC校准：失调误差与增益误差补偿

## 1. 工程痛点：为什么 12 位 ADC 实测电压误差竟高达 45 mV（超过 55 个 LSB）？

在电池管理系统（BMS 单节电芯电压测量要求 $\pm 2\text{ mV}$）或工业 PT100 测温节点中，初学者常直接套用教科书理想换算公式 $V_{\text{in}} = \frac{D_{\text{raw}}}{4095} \times 3.300\text{ V}$，结果上板实测与六位半台式万用表一对比，偏差动辄高达 $30\text{–}60\text{ mV}$！拆解整条采集信号链，吞噬精度的三大元凶分别是：
1. **供电充当基准的致命增益偏差**：低引脚数封装（如 LQFP48/UFQFPN32）的 MCU 将参考电压引脚 `VREF+` 在封装内部直接绑死在模拟电源 `VDDA` 上。一颗普通 LDO（如 AMS1117-3.3）的出厂初始容差高达 $\pm 1.5\%$（即真实 $V_{\text{DDA}}$ 可能为 $3.350\text{ V}$），这一个因素就会在满量程处直接引入 **$50\text{ mV}$（约 $62\text{ LSB}$）的增益误差**！
2. **前端运放与比较器失调叠加**：前端信号调理运放的输入失调电压 $V_{\text{OS}}$（如 LM358 最大 $\pm 3\text{ mV}$，经 $5\times$ 同相放大后变成 $\pm 15\text{ mV}$）与 SAR ADC 内部比较器开关电荷注入产生的零点偏移（$\pm 3\text{–}8\text{ LSB}$）线性叠加，不仅抬偏全量程读数，负失调更会在 $0\text{ V}$ 附近造成一段无论电压怎么变输出恒为 `0` 的**底部死区（Zero-Scale Deadband）**。
3. **野外宽温漂移（$-40\,^\circ\text{C} \sim +85\,^\circ\text{C}$）**：常温 $25\,^\circ\text{C}$ 产线标定完美的设备，到了冬季户外低温下，基准温漂（$50\text{ ppm}/^\circ\text{C}$）与分压电阻温漂（$100\text{ ppm}/^\circ\text{C}$）再次拉出近 $1\%$ 的漂移。

ADC 校准的目标，就是分清**可被线性仿射变换完全消除的系统误差（失调与增益）**、**需要内部基准比例抵消的电源漂移**，以及**无法靠两点校准消除的积分非线性（INL）硬物理边界**。

---

## 2. 静态传递函数误差分解与校准层次架构

依照 **IEEE Std 1241-2010** 标准定义，一颗 $N$ 位单极性 ADC 的理想码字跳变斜率（1 LSB 标称宽度 $Q = V_{\text{FS}} / 2^N$）在实际硅片上会受到四类静态畸变影响：

```text
输出码字 D
  4095 |                                        . '  <-- 理想斜率 (Gain = 1.0, Offset = 0)
       |                                  . '    _.-' <-- 实际曲线 (含增益斜率偏差 + INL 弓形弯曲)
       |                            . '    _.-'
       |                      . '    _.-'
       |                . '   _.-'
    D0 +----------_.-'   <-- 正失调 (+Offset): 0V 时已输出 D0，顶部提前在 Vin < Vref 处饱和削顶！
       |     . '         <-- 负失调 (-Offset): Vin 必须跨过 |Vos| 才跳出码字 0，形成零点死区！
     0 +----+-----------------------------------------> 输入电压 Vin
       0  |Vos|                                V_FS
```

| 误差分量 | 数学表达与物理根源 | 能否由两点线性校准消除 | 对应硬件/算法消除手段 |
|----------|--------------------|------------------------|-----------------------|
| **失调误差（Offset, $E_{\text{off}}$）** | 传递直线整体垂直平移；源于运放/比较器 $V_{\text{OS}}$ 与采样开关电荷注入 | **100% 消除**（在未触及 $0$ 或 $2^N-1$ 饱和削顶区内） | 片内 `ADCAL` 自校准 + 产线两点零偏项 $B$（必要时抬高虚地偏置防底部死区） |
| **增益误差（Gain, $E_{\text{gain}}$）** | 实际端线斜率相对理想斜率的百分比偏差；主要由 $V_{\text{REF+}}$ 初值误差与前端分压比容差主导 | **100% 消除**（校准时刻静态值） | 内部 `VREFINT_CAL` 实时反推 $V_{\text{DDA}}$ + 产线两点斜率项 $G$ |
| **微分非线性（DNL）** | 第 $k$ 个码宽与理想 $1\text{ LSB}$ 之差：$\text{DNL}[k] = \frac{V_{k+1}-V_k}{Q} - 1$；电容阵列工艺失配所致 | **无法消除**（若 $\text{DNL} \le -1\text{ LSB}$ 则发生不可逆丢码） | 只能靠过采样抖动平滑（Dithering）或更换更高规格外置 ADC |
| **积分非线性（INL）** | 消除失调和增益后，实际跳变点偏离端点连线的最大残差 | **两点校准无效** | 仅当单调平滑弯曲时可用分段线性插值或 $\le 3$ 阶多项式补偿 |

---

## 3. 核心校准数学模型与不跳步误差预算手算

### 3.1 `VREFINT` 出厂标定值实时补偿 `VDDA` 波动 + 定点两点校准公式

1. **利用芯片出厂固化基准消除 LDO / 电池压降增益误差（免外部精密基准）**：
    STM32 等现代 MCU 内部集成了一颗带隙基准 `VREFINT`（标称约 $1.21\text{ V}$），且在芯片出厂测试（$T_0 = 30\,^\circ\text{C}$、精密电源 $V_{\text{DDA, cal}} = 3.300\text{ V}$ 或 $3.000\text{ V}$）时，把当时 ADC 测量 `VREFINT` 的原始码字固化在只读系统存储区（记为 $D_{\text{vref, cal}}$）。运行现场只需同步采样一次内部 `VREFINT` 通道得到 $D_{\text{vref, raw}}$，即可实时精确解算当前真实模拟供电电压 $V_{\text{DDA}}$ 及待测通道真实电压 $V_x$：

    $$V_{\text{DDA}} = V_{\text{DDA, cal}} \cdot \frac{D_{\text{vref, cal}}}{D_{\text{vref, raw}}}, \qquad V_x = V_{\text{DDA, cal}} \cdot \frac{D_{\text{vref, cal}} \cdot D_{x, \text{raw}}}{D_{\text{vref, raw}} \cdot (2^N - 1)}$$

2. **端到端两点仿射校准（Two-Point Calibration）与无 FPU 定点 Q16 加速**：
    为避免在零点和满度轨附近踩进运放饱和非线性区，工程上推荐在量程的 **$10\%$（低标定点 $V_L$）与 $90\%$（高标定点 $V_H$）** 施加高精度标准源（至少比被校系统高 $4\text{–}10$ 倍精度），采集各 $256$ 点均值 $\bar{D}_L$ 与 $\bar{D}_H$。设目标输出单位为 $0.1\text{ mV}$ 整数（即 $1.0000\text{ V} \leftrightarrow 10000$），理想目标值为 $Y_L, Y_H$：

    $$G = \frac{Y_H - Y_L}{\bar{D}_H - \bar{D}_L}, \qquad B = Y_L - G \cdot \bar{D}_L, \qquad \hat{Y}(D) = G \cdot D + B$$

    在无硬件 FPU 的 Cortex-M0/M0+ 上，将 $G$ 和 $B$ 乘以 $2^{16} = 65536$ 转为 32/64 位定点整数 $G_{\text{Q16}} = \text{round}(G \cdot 65536)$、$B_{\text{Q16}} = \text{round}(B \cdot 65536)$，运行期单次转换仅需 **1 次整数乘加 + 1 次算术右移**（耗时 $<10\text{ cycles}$）：

    $$\hat{Y}_{\text{int}}(D) = \left( G_{\text{Q16}} \cdot D + B_{\text{Q16}} + 32768 \right) \gg 16$$

### 3.2 完整手算算例：校准前后误差与 $-20\,^\circ\text{C} \sim +85\,^\circ\text{C}$ 残余 RSS 误差账本

**已知条件**：12 位 ADC（$0\text{–}4095$），板载 3.3V LDO 实际输出偏高为 $V_{\text{DDA}} = 3.346\text{ V}$，前端缓冲运放带正失调 $+6.5\text{ mV}$。在 $25\,^\circ\text{C}$ 产线上施加两档标准电压（目标单位：$0.1\text{ mV}$）：
- 低标定点 $V_L = 0.3000\text{ V}$（$Y_L = 3000$），实测 256 点均值 $\bar{D}_L = 375$；
- 高标定点 $V_H = 3.0000\text{ V}$（$Y_H = 30000$），实测 256 点均值 $\bar{D}_H = 3680$。

**第一步：对比未校准直算误差（测试真值 $V_{\text{test}} = 2.5000\text{ V}$，实测原始码 $D_{\text{test}} = 3068$）**
- 未校准教科书公式：$V_{\text{uncal}} = \frac{3068}{4095} \times 3.3000\text{ V} = 2.4724\text{ V}$，**绝对误差高达 $-27.6\text{ mV}$（$-1.10\%$）**！
- 套用两点校准模型：

    $$G = \frac{30000 - 3000}{3680 - 375} = \frac{27000}{3305} \approx 8.169440, \qquad B = 3000 - 8.169440 \times 375 \approx -63.54$$

    换算为 Q16 定点参数：$G_{\text{Q16}} = \text{round}(8.169440 \times 65536) = 535{,}392$，$B_{\text{Q16}} = \text{round}(-63.54 \times 65536) = -4{,}164{,}157$。
- 对 $D_{\text{test}} = 3068$ 执行纯整数运算：

    $$\hat{Y}_{\text{int}}(3068) = \bigl(535392 \times 3068 - 4164157 + 32768\bigr) \gg 16 = \bigl(1{,}638{,}451{,}307\bigr) \gg 16 = 25000 \ (= 2.5000\text{ V})$$

    常温线性误差直接归零！

**第二步：核算升温 $\Delta T = 60\,^\circ\text{C}$（至 $+85\,^\circ\text{C}$）后的全链路残余 RSS（平方和方根）误差**
即使 $25\,^\circ\text{C}$ 线性误差清零，工作到 $+85\,^\circ\text{C}$ 时仍剩三项独立物理残差（按满量程 $3.300\text{ V}$ 折算）：
1. 外置基准源（选用 $25\text{ ppm}/^\circ\text{C}$ 的 REF3033）温漂引起的增益漂移：
    $e_{\text{ref}} = 25 \times 10^{-6} \times 60\,^\circ\text{C} \times 2500\text{ mV} = 3.75\text{ mV}$；
2. 零漂运放失调温漂（$0.5\ \mu\text{V}/^\circ\text{C} \times 60 = 0.03\text{ mV}$）+ ADC 自身失调温漂（约 $0.5\text{ LSB} = 0.40\text{ mV}$）：$e_{\text{off}} \approx 0.43\text{ mV}$；
3. ADC 固有积分非线性（手册标称 $\text{INL} = \pm 1.5\text{ LSB}$）：$e_{\text{INL}} = 1.5 \times 0.806\text{ mV} = 1.21\text{ mV}$。

独立随机误差源按均方根（Root-Sum-Square, RSS）合成：

$$E_{\text{RSS}} = \sqrt{e_{\text{ref}}^2 + e_{\text{off}}^2 + e_{\text{INL}}^2} = \sqrt{3.75^2 + 0.43^2 + 1.21^2} = \sqrt{14.0625 + 0.1849 + 1.4641} \approx 3.96\text{ mV}\ (0.12\%\text{ FS})$$

由此清晰可见：**校准后全温区精度的第一瓶颈变成了基准电压源的温度系数 $e_{\text{ref}}$**！若BMS要求全温区误差 $<1.5\text{ mV}$，无需更换 16 位 ADC，而是必须把 $25\text{ ppm}/^\circ\text{C}$ 的基准升级为 $3\text{ ppm}/^\circ\text{C}$ 的精密带隙基准（如 REF5030），或增加双温度点温箱标定插值。

---

## 4. 生产级 C 实现：片内硬件自校准 + 带 CRC32 双备份的定点校准模块

```c
#include <stdint.h>
#include <stdbool.h>

#define ADC_CAL_MAGIC   0x4143414CU  /* "ACAL" */

/* 落盘至独立 Flash/EEPROM 扇区的校准参数块（按 4 字节对齐，附 CRC32 防写穿损坏） */
typedef struct {
    uint32_t magic;
    int32_t  gain_q16;      /* Q16 定点斜率 */
    int32_t  offset_q16;    /* Q16 定点截距 */
    int16_t  cal_temp_deci; /* 标定时的板温 (0.1 degC) */
    uint16_t reserved;
    uint32_t crc32;
} adc_cal_record_t;

extern uint32_t hw_crc32_calc(const void *data, uint32_t len_bytes);

/* 产线标定计算：输入两档 256 次平均原始码与目标物理量整数（如 0.1 mV） */
bool adc_cal_compute_q16(adc_cal_record_t *out,
                         int32_t raw_low, int32_t raw_high,
                         int32_t target_low, int32_t target_high,
                         int16_t temp_deci) {
    int32_t span_raw = raw_high - raw_low;
    if (span_raw <= 100) {
        return false; /* 防产线夹具接触不良或高低点接反导致除零/异常斜率 */
    }
    int64_t num_gain = ((int64_t)(target_high - target_low) << 16) + (span_raw / 2);
    int32_t g_q16    = (int32_t)(num_gain / span_raw);
    int64_t b_q16    = ((int64_t)target_low << 16) - (int64_t)g_q16 * raw_low;

    out->magic         = ADC_CAL_MAGIC;
    out->gain_q16      = g_q16;
    out->offset_q16    = (int32_t)b_q16;
    out->cal_temp_deci = temp_deci;
    out->reserved      = 0U;
    out->crc32         = hw_crc32_calc(out, sizeof(*out) - sizeof(uint32_t));
    return true;
}

/* 运行期 O(1) 定点补偿：64 位中间乘加防溢出，适合 Cortex-M0/M3/M4 高速 ISR */
static inline int32_t adc_cal_apply_q16(const adc_cal_record_t *cal, uint16_t raw_code) {
    int64_t acc = (int64_t)cal->gain_q16 * (int64_t)raw_code + (int64_t)cal->offset_q16 + 32768LL;
    return (int32_t)(acc >> 16);
}
```

---

## 5. 真实失效边界与硬件工程陷阱

1. **STM32F4 无硬件 `ADCAL` vs STM32G4/L4/H7 必须上电执行 `HAL_ADCEx_Calibration_Start`**：
    不同芯片系列的片内自校准架构差异极大！STM32F4 的 SAR ADC **没有内置电容阵列自校准状态机**，只能靠外部标定；而 STM32L4/G4/H7 的 ADC 内置了硬件电容失调校准寄存器 `ADC_CALFACT`，**如果上电忘记调用 `HAL_ADCEx_Calibration_Start()`，初始失调误差可高达 $\pm 15\text{–}30\text{ LSB}$**！且调用硬件自校准前必须满足：① `ADEN = 0`（ADC 处于未使能状态，但在 L4/H7 上深睡模式 `DEEPPWD` 已退出且内部稳压器 `ADVREGEN` 已稳定等待 $>20\ \mu\text{s}$）；② `VDDA` 已经彻底平稳，若在电源刚爬坡未稳时抢跑 `ADCAL`，算出的错误校准码会毁掉后续整个运行周期的读数。
2. **$0\text{ V}$ 单电源轨死区不可逆丢失信息**：
    绝不能拿 `$0.000\text{ V}$` 作为单电源（$0\text{–}3.3\text{ V}$）运放+ADC 系统的低标定点！单电源轨到轨（Rail-to-Rail）运放在输入 $0\text{ V}$ 时受限于输出级饱和压降，最低只能输出 $5\text{–}20\text{ mV}$；或者若存在 $-10\text{ mV}$ 负失调，在 $0 \sim 10\text{ mV}$ 区间内 ADC 输出恒死锁在 `0`。信息一旦在硬件比较器处被截断为 `0`，任何后端数学公式都无法恢复！低标定点必须取在 $\ge 5\%\text{ FS}$（如 $0.15\text{–}0.30\text{ V}$），若业务必须精确测到真零点（如双向零电流检测），硬件上必须引入 $50\text{–}100\text{ mV}$ 偏置电压或负电荷泵电源（如 LM7705 提供 $-0.23\text{ V}$ 负轨）。
3. **高阶多项式龙格振荡（Runge's Phenomenon）**：
    试图用 5 阶以上多项式去强行拟合含有随机噪声的 7 个标定点，会在标定点之间及量程两端产生剧烈的非单调振荡，导致闭环 PID 控制器正负反馈反转失控。非线性传感器或大 INL 修正一律优先采用 **分段线性查表插值（Piecewise Linear LUT）** 或阶数 $\le 3$ 的最小二乘多项式。

---

## 参考文献

[1] IEEE Instrumentation and Measurement Society, *IEEE Standard for Terminology and Test Methods for Analog-to-Digital Converters*, IEEE Std 1241-2010, 2011.  
[2] Texas Instruments, *Understanding Data Converters*, Application Report SLAA013, 1995 (Offset, Gain, DNL, and INL Definitions).  
[3] STMicroelectronics, *AN2834: How to Optimize the ADC Accuracy in the STM32 MCUs*, Rev. 9, 2023 (Internal VREFINT Calibration & Hardware Calibration Rules).  
[4] Analog Devices (W. Kester), *MT-010: ADC Architectures & Static Transfer Function Errors*, Tutorial Note, 2009.  
[5] STMicroelectronics, *RM0440: STM32G4 Series Advanced Arm-Based 32-Bit MCUs Reference Manual*, Rev. 8, 2023 (Section 21.4.8: ADC Calibration `ADCAL` & `CALFACT`).
