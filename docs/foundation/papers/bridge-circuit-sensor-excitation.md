---
schema_version: '1.0'
id: bridge-circuit-sensor-excitation
title: 电桥电路传感器激励与零点调整
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites: []
tags:
- 传感器
- 模拟前端
---

# 电桥电路传感器激励与零点调整

金属箔式应变片在承受 $1000\text{ }\mu\varepsilon$（微应变，相当于钢梁承受约 $200\text{ MPa}$ 应力）时，其阻值 $R_0 = 350\text{ }\Omega$ 的相对变化量 $\Delta R / R_0$ 仅仅只有 **$0.2\%$（$+0.70\text{ }\Omega$）**。如果直接用恒流源测单颗电阻两端总电压，有用的 $0.2\%$ 信号会完全淹没在 $99.8\%$ 的巨大直流基座上——放大器稍微放大 10 倍就已经撞上电源轨饱和了，而且激励源任何 $0.05\%$ 的纹波都会直接变成 $25\%$ 的测量相对误差。

**惠斯通电桥（Wheatstone Bridge）**通过两路分压支路做差分减法，把庞大的直流共模基座对消为零，只把正比于 $\Delta R / R_0$ 的毫伏级微小差分信号单独提取出来送入高增益仪表放大器（INA）或 24 位 $\Sigma\Delta$ ADC。但要让电桥在长达数十米电缆、宽温波动与电池低功耗约束下达到 $0.02\%\text{–}0.05\%\text{ FS}$ 工业计量精度，核心全看四件事：**桥臂拓扑的非线性度与温度自补偿条件**、**六线制开尔文（Kelvin）比例式远程传感激励**、**交变斩波/占空比脉冲激励**，以及**不牺牲共模抑制比的零点（Tare）调整架构**。

---

## 1. 惠斯通电桥精确传递方程、非线性度与共模温度对消

设四臂电阻按如下极性连接，顶端加直流或脉冲激励电压 $V_{\text{EXC}}$，底端接地：

```
                 V_EXC (+激励)
                   │
           ┌───────┴───────┐
           │               │
         [ R1 ]          [ R4 ]
           │               │
           ├───► V_OUT+    ├───► V_OUT-      差分信号 V_diff = (V_OUT+) - (V_OUT-)
           │               │                 共模电压 V_cm   = [(V_OUT+) + (V_OUT-)] / 2 ≈ V_EXC / 2
         [ R3 ]          [ R2 ]
           │               │
           └───────┬───────┘
                   │
                  GND (-激励)
```

由分压定律直接写出**不加任何小信号近似的精确差分输出方程**：

$$
V_{\text{diff}} = V_{\text{OUT}+} - V_{\text{OUT}-} = V_{\text{EXC}} \left( \frac{R_3}{R_1 + R_3} - \frac{R_2}{R_4 + R_2} \right) = V_{\text{EXC}} \cdot \frac{R_3 R_4 - R_1 R_2}{(R_1 + R_3)(R_2 + R_4)}
$$

当对角桥臂阻值乘积相等（$R_1 R_2 = R_3 R_4$）时，电桥严格平衡（$V_{\text{diff}} = 0$），且无论 $V_{\text{EXC}}$ 如何波动，平衡零点都不会移动。设基准桥臂阻值均为 $R_0$，单个敏感元件相对阻值变化率为 $\delta = \frac{\Delta R}{R_0} = \mathrm{GF} \cdot \varepsilon$（金属康铜应变片灵敏系数 $\mathrm{GF} \approx 2.0$，硅压阻压力芯体 $\mathrm{GF} \approx 80\text{–}150$），对比三种标准桥配置的精确数学特性：

| 电桥配置 | 桥臂应变排布 | **精确差分输出 $V_{\text{diff}} / V_{\text{EXC}}$** | **固有非线性误差** | 灵敏度倍数 | 均匀温场自补偿能力 |
|----------|--------------|-----------------------------------------------------|--------------------|------------|--------------------|
| **1/4 桥（单臂工作）** | $R_3 = R_0(1+\delta)$，其余三臂固定 $R_0$ | $\dfrac{\delta}{4(1 + \delta/2)} \approx \dfrac{\delta}{4}\!\left(1 - \dfrac{\delta}{2}\right)$ | **$\approx \delta / 2$**（硅压阻 $\delta=0.10$ 时非线性高达 **$5\%$**！） | $1\times$ | **无**（单臂 $\mathrm{TCR}$ 直接等效为虚假应变） |
| **1/2 桥（推挽双臂）** | 梁上拉 $R_3 = R_0(1+\delta)$，梁下压 $R_1 = R_0(1-\delta)$ | **$\dfrac{\delta}{2}$**（分母 $(1-\delta)+(1+\delta)=2$ 严格常数！） | **$0\%$（理论上严格线性）** | $2\times$ | **完全抵消共模 $\mathrm{TCR}$**（需两片处于同一等温面） |
| **全桥（四臂推挽）** | $R_3, R_4 = R_0(1+\delta)$；$R_1, R_2 = R_0(1-\delta)$ | **$\delta$** | **$0\%$（严格线性）** | **$4\times$** | **完全抵消共模 $\mathrm{TCR}$**（称重与硅压阻传感器标配） |

**手算验证为什么推挽全桥能自动免疫温漂**：设环境温升使四片同批次应变片同时产生巨大的热阻漂移 $\alpha \Delta T$，同时梁弯曲产生差动应变 $\pm \delta$，即拉臂变为 $R_0(1 + \alpha\Delta T + \delta)$，压臂变为 $R_0(1 + \alpha\Delta T - \delta)$。代入精确公式：

$$
V_{\text{diff}} = V_{\text{EXC}} \cdot \frac{\delta}{1 + \alpha\Delta T}
$$

一阶零点温漂（分子中的 $\alpha\Delta T$）被 **100% 精确减掉归零**！残余的仅有分母中极微小的灵敏度温度系数项（以及应变片基底弹性模量随温度软化的 $\mathrm{TCGF} \approx -0.015\%/^\circ\text{C}$，工业称重传感器通过在激励干路上串联镍/铜正温度系数补偿电阻自动降低高温下的有效桥压予以抵消）。

---

## 2. 激励架构与长电缆引线补偿：比例测量、6 线开尔文传感与脉冲斩波

### 2.1 4 线制长电缆的增益温漂灾难与 6 线制比例式开尔文（Kelvin）根治方案

工业地磅或储罐称重传感器（典型 $R_{\text{bridge}} = 350\text{ }\Omega$，灵敏度 $S = 2.0\text{ mV/V}$）常常通过 $L = 25\text{ m}$ 的屏蔽电缆连接到仪表。使用 $24\text{ AWG}$ 铜芯线（约 $0.084\text{ }\Omega/\text{m}$，铜的电阻温度系数高达 **$\mathrm{TCR}_{\text{Cu}} = +3930\text{ ppm}/^\circ\text{C}$**）时，往返激励引线总电阻为 $R_{\text{lead}} = 2 \times 25 \times 0.084 = \mathbf{4.20\text{ }\Omega}$：
- **若只用 4 线制（`+EXC, -EXC, +SIG, -SIG`）**：尽管仪表端稳出了 $V_{\text{EXC}} = 5.000\text{ V}$，经过 $4.20\text{ }\Omega$ 电缆分压后，真正加到远端电桥顶底两端的有效激励只剩：

    $$
    V_{\text{bridge}} = 5.000\text{ V} \times \frac{350}{350 + 4.20} = 4.9407\text{ V} \quad (\text{满量程读数直接缩水 } \mathbf{-1.19\%}!)
    $$

    更致命的是：即使出厂时挂标准砝码把这 $-1.19\%$ 标定掉了，夏天室外电缆暴晒升温 $\Delta T = +30^\circ\text{C}$，$R_{\text{lead}}$ 增大 $4.20 \times 0.00393 \times 30 = +0.495\text{ }\Omega$，桥压再次下跌 **$1400\text{ ppm}$（$0.14\%$）**，直接让三级贸易结算秤（允许误差 $< 0.03\%$）彻底超差报废！
- **6 线制比例式开尔文连接（6-Wire Ratiometric Kelvin Sensing）**：从远端电桥物理焊点额外拉回两根专用的高阻电压检测线 **`+SENSE` 与 `-SENSE`**，直接接入本地 24 位 $\Sigma\Delta$ ADC（如 ADS1232 / AD7190 / ADS124S08）的高输入阻抗差分基准引脚 **`REFP` 与 `REFN`**：

```
本地仪表 +5V ──[ R_wire_exc+ (2.1Ω) ]───┬───► 远端电桥顶节点 ───[ R_wire_sense+ (I≈0!) ]──► ADC REFP (+)
                                       [350Ω 全桥]              ══► 差分信号 +SIG / -SIG ══► ADC AINP/AINN
本地仪表 GND ──[ R_wire_exc- (2.1Ω) ]───┴───► 远端电桥底节点 ───[ R_wire_sense- (I≈0!) ]──► ADC REFN (-)
```

    由于 `REFP / REFN` 输入阻抗极高（或开启基准缓冲器后抽流 $< 1\text{ nA}$），两根 `SENSE` 线上压降严格为 $0\text{ V}$，因此 $V_{\text{REF,ADC}} \equiv V_{\text{bridge}}$！ADC 数字输出码变为：

    $$
    D_{\text{out}} = \frac{V_{\text{diff}}}{V_{\text{REF,ADC}}} \cdot G \cdot 2^{N-1} = \frac{V_{\text{bridge}} \cdot \delta}{V_{\text{bridge}}} \cdot G \cdot 2^{N-1} = \delta \cdot G \cdot 2^{N-1}
    $$

    **一箭双雕**：不仅本地 $5\text{ V}$ 激励电源自身的噪声与温漂被彻底约分归零，连 25 米铜电缆随季节暴晒产生的几欧姆压降变化也被 **100% 实时同步抵消**！

### 2.2 脉冲占空比激励与交流极性反转激励（AC Bridge Excitation）

1. **电池低功耗脉冲激励**：$350\text{ }\Omega$ 电桥在 $3.3\text{ V}$ 常通激励下静态电流高达 $9.43\text{ mA}$！对于每秒采 2 次的无线压力变送器，用低导通内阻 PMOS 高边开关仅在 ADC 采样窗口开启激励（例如每次通电 $5\text{ ms}$，每秒 2 次，占空比 $1\%$），即可把电桥平均电流从 $9.43\text{ mA}$ 暴砍至 **$94.3\text{ }\mu\text{A}$**（必须保持比例式连接，使开关管 $R_{\text{DS(on)}}$ 压降在 `REFP` 中同步扣除）。
2. **交流方波换向激励（AC Chopping Excitation，消除热电偶电势与 $1/f$ 失调）**：在百万分之一分度的高精密地磅中，信号线端子处的塞贝克寄生热电偶电势 $V_{\text{emf}}$（几微伏）与放大器输入失调 $V_{\text{OS}}$ 会直接叠加在微伏级称重信号上。用一组全桥 H 桥模拟开关交替施加正向激励 $+V_{\text{EXC}}$（测得 $V_1 = +V_{\text{bridge}} + V_{\text{OS}} + V_{\text{emf}}$）与反向激励 $-V_{\text{EXC}}$（测得 $V_2 = -V_{\text{bridge}} + V_{\text{OS}} + V_{\text{emf}}$），在 MCU 内将前后两拍读数相减取半：

    $$
    \hat{V}_{\text{bridge}} = \frac{V_1 - V_2}{2} = V_{\text{bridge}}
    $$

    所有不随激励极性翻转的电缆热电势 $V_{\text{emf}}$、放大器失调 $V_{\text{OS}}$ 及其温漂瞬间被一阶彻底抹平！

---

## 3. 零点偏移（Offset / Tare）预算与仪表放大器 `REF` 引脚的致命陷阱

### 3.1 硬件调零 vs 24 位数字去皮（Software Tare）的量程裕量核算

真实称重或压力电桥在空载时永远不会严格输出 $0.000\text{ mV}$：应变片初始阻值失配（$\pm 0.5\text{ mV/V}$）加上秤盘自身死重（Dead Load，常占满量程 $20\%\text{–}40\%$）会产生显著的初始直流零点偏移 $V_{\text{offset}}$。
- **严禁在精密桥臂上并联机械可调电位器调零**：机械电位器的滑臂接触电阻与 $100\text{–}250\text{ ppm}/^\circ\text{C}$ 碳膜温漂远劣于应变片本身，震动和受潮后零点会无休止漂移。
- **现代 24 位高动态范围系统的“适度增益 + 纯软件去皮”准则**：
    设 $V_{\text{EXC}} = V_{\text{REF}} = 5.0\text{ V}$，$2\text{ mV/V}$ 传感器有效满载增量为 $+10.0\text{ mV}$，秤盘死重 + 初始零偏最高达 $+6.0\text{ mV}$（合计最大峰值输入 $16.0\text{ mV}$）。
    接入 24 位 $\Sigma\Delta$ ADC 内部 PGA（选 $G = 128$ 档）：此时 PGA 允许的最大不饱和差分输入摆幅为 $\pm \frac{V_{\text{REF}}}{2 G} = \pm \frac{5.0\text{ V}}{256} = \mathbf{\pm 19.53\text{ mV}}$！因为 $16.0\text{ mV} < 19.53\text{ mV}$ 留有充足线性余量，**完全不需要任何硬件调零 DAC 或偏置注入电阻**，直接把空载时的 24 位均值码存为 `tare_code` 在固件中减去即可，零额外噪声、零温漂引入！
    *何时才需要硬件 DAC 零点抵消？* 仅在使用 12–16 位低位数 ADC + 外部固定高增益仪表放大器（如 $G = 250$），导致初始偏移已经把运放输出推到饱和轨削顶时，才通过低噪声缓冲 DAC 驱动仪表放大器的 `REF` 基准端做粗调平移。

### 3.2 仪表放大器 `REF` 引脚直连分压电阻毁掉 $60\text{ dB}$ 共模抑制比的教训

在使用单电源（$0\text{–}3.3\text{ V}$）供电的三运放仪表放大器（如 TI INA333 / INA128、ADI AD620 / AD8226）放大双向电桥信号时，必须把 `REF` 引脚抬高到中间电平 $1.65\text{ V}$。**无数原理图直接在 $3.3\text{ V}$ 与地之间用两颗 $10\text{ k}\Omega$ 电阻分压后直连 INA 的 `REF` 脚——这会立刻把一颗 $110\text{ dB}$ CMRR 的精密仪表放大器废成不足 $46\text{ dB}$ 的垃圾电路！**

```
[错误接法: 戴维南等效 5 kΩ 串入内部减法器!]         [正确接法: 运放单位增益缓冲器低阻 (<0.1 Ω) 驱动]
 3.3V ──[10kΩ]──┬───────────────► INA REF 引脚       3.3V ──[10kΩ]──┬──(+)  │\
                │  (内部连在 50kΩ 激光修调电阻一端,                 │       │ >──┬──► INA REF 引脚
              [10kΩ]  串入 5kΩ 造成 10% 严重桥臂失配!)            [10kΩ] 0.1uF (-)│/   │
                │                                                   ├───────┴────┘
               GND                                                 GND
```

**定量推导原因**：三运放 INA 内部第二级是一个由四颗激光修调到 $0.001\%$ 匹配的精密电阻（典型 $R_{\text{int}} = 50\text{ k}\Omega$）构成的差动减法器，其中 `REF` 引脚正是下臂电阻的接地参考端。如果在 `REF` 脚外串入了分压器的戴维南内阻 $R_{\text{th}} = 10\text{ k}\Omega \parallel 10\text{ k}\Omega = 5\text{ k}\Omega$，下臂总阻瞬间从 $50\text{ k}\Omega$ 变成了 $55\text{ k}\Omega$（相对失配高达 $\frac{\Delta R}{R} = 10\%$），减法器共模抑制比当场坍塌为：

$$
\mathrm{CMRR}_{\text{degraded}} \approx 20\log_{10}\!\left(\frac{R_{\text{int}}}{R_{\text{th}}}\right) = 20\log_{10}\!\left(\frac{50\text{ k}\Omega}{5\text{ k}\Omega}\right) = \mathbf{20\text{ dB}}\text{（计入前级增益 } G=20 \text{ 后也仅 } 46\text{ dB}!\text{）}
$$

电桥上高达 $V_{\text{EXC}}/2 = 1.65\text{ V}$ 的共模电压及其纹波会大量漏进差模输出！**硬性设计铁律**：任何仪表放大器的 `REF` 引脚必须由**低输出阻抗（$< 1\text{ }\Omega$）的运放电压跟随器或低阻基准源直驱**（若想保持 $100\text{ dB}$ 系统 CMRR 且前级增益 $G=10$、`REF` 内阻 $50\text{ k}\Omega$，外部 `REF` 源阻抗必须严格 $< 5\text{ }\Omega$）。

---

## 4. 固件实现：HX711 时序临界保护与脉冲休眠控制

HX711 采用非标准双线同步串口（`DOUT` + `PD_SCK`），**最隐蔽的现场 Bug 来自 RTOS/无线中断抢占**：HX711 规定当 `PD_SCK` 高电平持续超过 **$60\text{ }\mu\text{s}$** 时，芯片立即复位并进入掉电模式（Power-Down）！若 MCU 在移位循环中拉高 `PD_SCK` 后恰好被 BLE/Wi-Fi 协议栈中断抢占 $100\text{ }\mu\text{s}$，当次读数不仅被截断为 `0x7FFFFF` 或乱码，还会打乱后续通道/增益脉冲计数。因此在拉高至拉低 `PD_SCK` 的 $1\text{ }\mu\text{s}$ 窗口内必须包裹关中断临界区：

```c
#include <stdbool.h>
#include <stdint.h>

/* 平台抽象接口: GPIO 读写、微秒延时与中断临界区 */
extern int  gpio_read_dout(void);
extern void gpio_write_sck(int level);
extern void delay_us(uint32_t us);
extern uint32_t enter_critical_section(void);
extern void exit_critical_section(uint32_t primask);

typedef enum {
    HX711_CHA_GAIN_128 = 1, /* 共 25 个脉冲 */
    HX711_CHB_GAIN_32  = 2, /* 共 26 个脉冲 */
    HX711_CHA_GAIN_64  = 3  /* 共 27 个脉冲 */
} hx711_mode_t;

/**
 * @brief 读取一次 24-bit 有符号补码称重采样 (防中断拉长 SCK 误进掉电)
 */
bool hx711_read_raw(hx711_mode_t next_mode, int32_t *out_code) {
    /* DOUT 为高表示 ADC 仍在转换中 */
    if (gpio_read_dout() != 0) {
        return false;
    }

    uint32_t raw = 0;
    for (int i = 0; i < 24; i++) {
        uint32_t mask = enter_critical_section();
        gpio_write_sck(1);
        delay_us(1); /* 手册要求 T3: 0.2 us ~ 50 us (典型 1 us, 严禁 > 60 us!) */
        uint32_t bit = (gpio_read_dout() != 0) ? 1u : 0u;
        gpio_write_sck(0);
        exit_critical_section(mask);

        raw = (raw << 1) | bit;
        delay_us(1); /* 手册要求 T4 >= 0.2 us */
    }

    /* 发送第 25~27 个脉冲锁存下次转换的通道与增益 */
    for (int p = 0; p < (int)next_mode; p++) {
        uint32_t mask = enter_critical_section();
        gpio_write_sck(1);
        delay_us(1);
        gpio_write_sck(0);
        exit_critical_section(mask);
        delay_us(1);
    }

    /* 24-bit 二进制补码符号扩展至 int32_t */
    if ((raw & 0x00800000u) != 0u) {
        raw |= 0xFF000000u;
    }
    *out_code = (int32_t)raw;
    return true;
}

/**
 * @brief 电池供电节点采样完毕后主动关断电桥激励与 ADC (< 1.5 uA)
 *        注意: 唤醒拉低 PD_SCK 后必须丢弃前 4 个建立周期 (10 SPS 下约 400 ms)!
 */
void hx711_enter_power_down(void) {
    gpio_write_sck(0);
    delay_us(1);
    gpio_write_sck(1);
    delay_us(80); /* 保持高电平 > 60 us 进入掉电并关断片外 PNP 桥压稳压管 */
}
```

## 参考文献

1. Kester, W. (Ed.). (1999). *Practical Design Techniques for Sensor Signal Conditioning* (Chapter 2: Bridge Circuits). Analog Devices.
2. Kugelstadt, T. / Texas Instruments. (2005 / 2020). *SLYT173: Getting the Most out of Your Instrumentation Amplifier Design* & *SBOA220A: Wheatstone Bridge and Ratiometric Measurement Fundamentals*.
3. Vishay Precision Group (Micro-Measurements). (2019). *Tech Note TN-507: Errors Due to Wheatstone Bridge Nonlinearity* & *TN-509: Temperature-Induced Apparent Strain and Gage Factor Variation*.
4. Texas Instruments. (2018). *SBAA247: A Basic Guide to Bridge Measurements* (6-Wire Kelvin Sensing, AC Excitation, and 24-Bit Delta-Sigma ADC Integration).
