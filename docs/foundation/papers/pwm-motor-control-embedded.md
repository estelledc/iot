---
schema_version: '1.0'
id: pwm-motor-control-embedded
title: PWM电机控制在嵌入式IoT执行器中的应用
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 15
prerequisites:
- timer-counter-pwm-capture
- mosfet-switching-circuit-iot
tags:
- MCU
- 低功耗
- 执行器与显示
---
# PWM电机控制在嵌入式IoT执行器中的应用

## 1. 工程痛点：为什么能转起来的直流电机驱动板一换向就炸上下管，低速带载更是嗡嗡啸叫甚至拉崩 MCU？

在智能水阀执行器、扫地机器人边刷/驱动轮、农业温控风机以及便携式蠕动泵中，**脉宽调制（Pulse Width Modulation, PWM）** 配合 H 桥功率级是控制有刷直流电机（BDC）与无刷电机（BLDC）的核心手段。然而从面包板走向工程量产时，以下四类硬件与控制故障极为高频：
1. **H 桥同臂上下管共通直通（Shoot-Through）瞬时炸管**：微控制器切换互补 PWM 极性的瞬间，由于功率 MOSFET 的**关断延迟与米勒平台拖尾时间（$t_{d\text{(off)}} + t_f \approx 40\text{–}150\text{ ns}$）总是显著长于开启延迟（$t_{d\text{(on)}} \approx 10\text{–}25\text{ ns}$）**，若未插入硬件死区时间（Dead-Time），上管尚未关死时下管已经导通，$12\text{–}24\text{ V}$ 母线经两颗数十毫欧的 MOSFET 直接对地短路，微秒内涌过数十安培尖峰电流烧穿芯片。
2. **自举电容（Bootstrap Capacitor）欠压导致高侧 NMOS 半导通烧毁**：采用全 N 沟道 H 桥栅极驱动器（如 `DRV8701` / `IR2104`）时，固件把占空比直接推到了 $100\%$ 常高；没有了低侧周期性导通给自举电容补电，高侧栅极驱动电压随漏电流跌落，高侧 MOSFET 退回高损耗线性放大区，几秒钟内过热冒烟。
3. **可闻声频啸叫与大纹波发热**：沿用默认 $1\text{ kHz}$ 定时器跑小电感空心杯电机，不仅线圈硅钢片/绕组在 $1\text{ kHz}$ 磁致伸缩下发出刺耳蜂鸣，巨大的峰峰值电流纹波 $\Delta I_{\text{pp}}$ 更让电枢铜损 $I_{\text{rms}}^2 R_a$ 凭空暴增。
4. **电机堵转/反电动势回馈泵升母线电压复位 MCU**：满速运转的电机突然执行反向急刹，动能转化为电能回灌至输入电源电容（VM Bus Pumping），若电机轨与 MCU LDO 共轨且输入无大容量电解电容吸收，母线电压飙升或启动堵转跌落都会直接击穿或复位主控。

---

## 2. 永磁直流电机机电方程、H 桥四象限续流与硬件死区机制

### 2.1 电枢电压平衡方程与开环带载掉速根源

永磁直流电机等效为**电枢绕组电阻 $R_a$、绕组电感 $L_a$ 与正比于转子机械角速度 $\omega$ 的反电动势 $E_b = K_e \omega$** 三者串联。在开关频率 $f_{\text{pwm}} \gg \frac{R_a}{2\pi L_a}$ 的稳态连续导通（CCM）条件下，施加占空比 $D \in [0, 1]$ 的母线电压 $V_{\text{bus}}$ 时，稳态平均电压、电磁转矩 $\tau_e$ 与稳态转速满足：

$$D \cdot V_{\text{bus}} = E_b + I_a R_a = K_e \omega + \frac{\tau_L}{K_t} R_a \implies \omega = \frac{D \cdot V_{\text{bus}}}{K_e} - \frac{R_a}{K_e K_t} \tau_L$$

式中 $K_e$ 为反电动势常数（$\text{V}/(\text{rad/s})$），$K_t$ 为转矩常数（$\text{N}\cdot\text{m/A}$，国际单位制下数值上 $K_e = K_t$）。该式一目了然地揭示了：① **启动/堵转瞬间（$\omega = 0 \implies E_b = 0$）**，堵转电流高达 $I_{\text{stall}} = V_{\text{bus}} / R_a$（通常为额定电流的 $5\text{–}12$ 倍！）；② **开环固定占空比 $D$ 时**，负载转矩 $\tau_L$ 一增大，转速 $\omega$ 必然按斜率 $-\frac{R_a}{K_e K_t}$ 线性跌落，唯有引入转速/电流闭环 PI 调节 $D$ 才能维持恒速。

### 2.2 全 NMOS H 桥四状态续流路径、自举供电与中心对齐同步电流采样

```text
          V_bus (12V/24V) ──┬────────────────────────┬─── [C_bulk 470μF] + [C_cer 10μF]
                            │                        │
   VCC_drv ──► [D_boot]──┬─►│ High-Side Q1 (NMOS)    │ High-Side Q3 (NMOS)
                         │  ├───(A)──[ L_a, R_a, Eb ]──(B)───┤
              [C_boot] ──┴──┤                                │   (Q1/Q2 互补信号之间必须插入硬件死区 t_DT!)
                            │ Low-Side Q2 (NMOS)     │ Low-Side Q4 (NMOS)
                            └───────────┬────────────┴───────┘
                                        ├─── [R_shunt 20mΩ] ───► 差分电流放大器 (INA240) ──► ADC 注入通道
                                       GND
```

- **快衰减（Fast Decay，对角同时关断，电流逆向顶回 $V_{\text{bus}}$）vs 慢衰减（Slow Decay / 同步制动续流，关断期保持下桥两管 `Q2+Q4` 导通在底环内慢速续流）**：**工程首选慢衰减（Low-Side Slow Decay）**，因为其续流压降仅为 $I_a (R_a + 2 R_{\text{DS(on)}})$（而非快衰减的 $V_{\text{bus}} + I_a R_a$），在同等 PWM 频率下**电流纹波降低一半以上**，低速转矩更平滑！
- **中心对齐 PWM（Center-Aligned Mode）与零开关毛刺电流采样**：将 STM32 高级定时器 `TIM1` 设为向上/向下三角波计数，在计数器到达波谷 `CNT = 0` 或波峰 `CNT = ARR`（此时低侧开关管已稳定导通半个周期、远离上下管换向尖峰振铃！）输出 `TRGO` 硬件触发 ADC 采样分流电阻 $R_{\text{shunt}}$，无需重度滤波即可直接读出精确的绕组平均电流 $I_a$。

---

## 3. 核心工程参数不跳步手算算例（纹波频率、死区寄存器与 MOSFET 温升）

**硬件指标设定**：驱动一颗 $V_{\text{bus}} = 24\text{ V}$ 工业蠕动泵直流电机，电枢内阻 $R_a = 2.0\ \Omega$，电枢电感 $L_a = 1.5\text{ mH}$，额定工作电流 $I_{\text{rated}} = 2.0\text{ A}$（注意满压直接堵转电流高达 $I_{\text{stall}} = 24 / 2.0 = \mathbf{12.0\text{ A}}$！）。H 桥选用 4 颗 $40\text{ V}$ NMOS（单管 $R_{\text{DS(on)}} = 18\text{ m}\Omega$，栅极总电荷 $Q_g = 15\text{ nC}$，开启延迟 $t_{d\text{(on)}} = 12\text{ ns}$，关断延迟 $t_{d\text{(off)}} = 38\text{ ns}$，下降时间 $t_f = 24\text{ ns}$）。

### 3.1 第一步：核算超声 PWM 载波频率 $f_{\text{pwm}}$ 与最大纹波电流 $\Delta I_{\text{pp}}$

为彻底避开人耳 $20\text{ Hz} \sim 20\text{ kHz}$ 听觉区，选定 **$f_{\text{pwm}} = 25\text{ kHz}$**（周期 $T_{\text{pwm}} = 40\ \mu\text{s}$）。在单极性慢衰减调制下，电感在导通期 $D T_{\text{pwm}}$ 承受净压差 $(V_{\text{bus}} - E_b - I_a R_a) \approx (1 - D) V_{\text{bus}}$，故电流纹波峰峰值在 **$D = 0.5$** 处取全局最大值：

$$\Delta I_{\text{pp}}(D) = \frac{V_{\text{bus}} \cdot D (1 - D)}{f_{\text{pwm}} \cdot L_a} \implies \Delta I_{\text{pp, max}}(0.5) = \frac{24\text{ V} \times 0.25}{25{,}000\text{ Hz} \times 1.5 \times 10^{-3}\text{ H}} = \frac{6.0}{37.5} = \mathbf{0.160\text{ A}}$$

纹波率仅为额定电流的 $0.16 / 2.0 = \mathbf{8.0\%}$（远优于 $<15\%$ 的平顺转矩标准；若错误选用 $1\text{ kHz}$ 载波，$\Delta I_{\text{pp}}$ 将高达 **$4.0\text{ A}$**，导致电机在断续导通区剧烈抖动发热！）。

### 3.2 第二步：硬件死区时间 $t_{\text{DT}}$ 与 STM32 `BDTR.DTG` 编码精确求解

为确保高温老化下同臂上管彻底关断后下管才开始导通，结合栅极驱动器通道传播偏斜 $\Delta t_{\text{skew}} = 15\text{ ns}$ 并留 $1.5\times$ 安全系数：

$$t_{\text{DT, min}} = 1.5 \times \bigl[(t_{d\text{(off)}} + t_f) - t_{d\text{(on)}} + \Delta t_{\text{skew}}\bigr] = 1.5 \times \bigl[(38 + 24) - 12 + 15\bigr]\text{ ns} = 1.5 \times 65\text{ ns} \approx \mathbf{97.5\text{ ns}}$$

工程选定 **$t_{\text{DT}} = 120\text{ ns}$**（仅占 $40\ \mu\text{s}$ 周期的 $0.3\%$，死区电压畸变极小）。在 STM32 `TIM1` 时钟 $f_{\text{DTS}} = 168\text{ MHz}$（步进 $t_{\text{dts}} = 5.952\text{ ns}$）下，当 `BDTR.DTG[7] = 0`（线性区 `0..127`）时，$t_{\text{DT}} = \text{DTG} \times t_{\text{dts}}$，故写入寄存器值：

$$\text{DTG} = \left\lceil \frac{120\text{ ns}}{5.952\text{ ns}} \right\rceil = \mathbf{21\ (\text{0x15})} \implies t_{\text{DT, actual}} = 21 \times 5.952\text{ ns} = \mathbf{125.0\text{ ns}}$$

### 3.3 第三步：H 桥功耗与散热温升校验

在额定 $I_a = 2.0\text{ A}$ 下，同时处于导通路径的两颗 MOSFET 导通损耗 $P_{\text{cond}} = 2 \times I_a^2 R_{\text{DS(on)}} = 2 \times 4.0 \times 0.018\ \Omega = 0.144\text{ W}$；PWM 斩波管单管交叠开关损耗（设开关交叠时间 $t_{\text{sw}} = 30\text{ ns}$）$P_{\text{sw}} = \frac{1}{2} V_{\text{bus}} I_a t_{\text{sw}} f_{\text{pwm}} = 0.5 \times 24 \times 2.0 \times 30\text{ ns} \times 25\text{ kHz} = 0.018\text{ W}$。全桥总热耗仅 **$0.162\text{ W}$**（转换效率 $>99.6\%$），对比老旧达林顿管 `L298N`（压降 $2.6\text{ V} \times 2\text{ A} = \mathbf{5.2\text{ W}}$ 巨热！）完全无需外加金属散热片。

---

## 4. 生产级 C 实现：带抗积分饱和（Anti-Windup）与硬件急停刹车（`BKIN`）的速度/电流控制

```c
#include "stm32f4xx.h"
#include <stdint.h>

/* 定点或单精度带反算抗积分饱和（Back-Calculation / Clamping Anti-Windup）的离散速度 PI 控制器：
 * 执行周期 Ts = 1 ms (1 kHz)，输出占空比限幅在 [0.0f, 0.96f] —— 必须留 4% 低侧导通窗口给高侧自举电容补电！ */
typedef struct {
    float kp;
    float ki_ts;        /* Ki * Ts 预乘常数 */
    float integrator;
    float out_min;      /* 0.0f */
    float out_max;      /* 0.96f (防自举电容欠压上限!) */
} motor_pi_t;

float motor_pi_step(motor_pi_t *pi, float ref_rpm, float meas_rpm) {
    float err   = ref_rpm - meas_rpm;
    float p_out = pi->kp * err;
    float cand_i = pi->integrator + pi->ki_ts * err;
    float u_unsat = p_out + cand_i;

    /* 条件钳位抗积分饱和：若输出已顶满 96% 且误差仍为正（如电机被卡死堵转），立即冻结积分累加！
     * 否则一旦卡阻解除，积攒的巨大积分项会让电机猛冲超调撞坏限位机构！ */
    if (u_unsat > pi->out_max) {
        if (err < 0.0f) { pi->integrator = cand_i; }
        return pi->out_max;
    } else if (u_unsat < pi->out_min) {
        if (err > 0.0f) { pi->integrator = cand_i; }
        return pi->out_min;
    }
    pi->integrator = cand_i;
    return u_unsat;
}

/* 配置 TIM1 高级定时器：25 kHz 中心对齐互补 PWM + 125 ns 硬件死区 + 比较器过流硬件刹车 BKIN
 * 一旦外部过流比较器拉低 BKIN 引脚，无需 CPU 介入（就算 CPU 已跑飞在 HardFault 里！），
 * 硬件纯组合逻辑在 < 50 ns 内自动切断 MOE 主输出把功率管锁进安全关断态！ */
void tim1_hbridge_safe_init(void) {
    /* 168 MHz 中心对齐模式（上下计数各一次为一个 PWM 周期）：ARR = 168MHz / (2 * 25kHz) = 3360 */
    TIM1->PSC   = 0U;
    TIM1->ARR   = 3360U;
    TIM1->CR1   = TIM_CR1_CMS_0 | TIM_CR1_CMS_1 | TIM_CR1_ARPE; /* Center-aligned mode 3 */

    /* BDTR：DTG = 21 (125 ns 死区) | BKE = 1 (开启硬件紧急刹车脚) | OSSR = 1 | MOE = 1 */
    TIM1->BDTR  = (21UL << TIM_BDTR_DTG_Pos) | TIM_BDTR_BKE | TIM_BDTR_OSSR | TIM_BDTR_MOE;
}
```

---

## 5. 真实失效边界与硬件安全红线

1. **自举驱动器 $100\%$ 占空比禁区**：
   凡使用自举电容（`C_boot`，典型 $100\text{ nF}$ X7R 陶瓷电容）给高侧 NMOS 浮地驱动器供电的 H 桥，**软件必须将最大占空比硬限幅在 $95\% \sim 98\%$**（每周期至少留出 $1\text{–}2\ \mu\text{s}$ 让下管导通把 `VS` 拉回地电位给 `C_boot` 补满电荷）；若应用确实需要长时间 $100\%$ 常通（如直流接触器或单向离合器），必须选用内置**电荷泵（Charge Pump，如 TI `DRV8873`/`DRV8701`）**的驱动芯片或高侧改用 PMOS。
2. **再生制动母线泵升（Bus Voltage Pumping）击穿前级稳压器**：
   带着大惯量负载全速旋转的 $24\text{ V}$ 电机，若直接把占空比从 $90\%$ 猛降到 $10\%$ 或反向切换，电机的机械动能通过反电动势向电源母线电容倒灌充电——若前端是由串联防反接二极管隔离的开关电源（电流无法倒流回适配器），母线电压会在几毫秒内从 $24\text{ V}$ 飙升到 **$45\text{–}60\text{ V}$**，瞬间把同轨的 $36\text{ V}$ 耐压 DC-DC 芯片与驱动 IC 全部烧穿！**工程防护**：① 软件减速必须走受控斜坡（S-Curve / Trapezoidal Ramp）；② 母线必须并联足够吸收动能 $\frac{1}{2} J \omega^2 = \frac{1}{2} C_{\text{bulk}}(V_{\max}^2 - V_{\text{bus}}^2)$ 的低 ESR 电解电容以及大功率 **TVS 钳位管（如 `SMCJ28A`）或主动泄放制动电阻**。
3. **软件仿真断点停机炸桥陷阱**：
   在连接 J-Link 单步调试电机代码时，若忘记置位 `DBGMCU->APB2FZ |= DBGMCU_APB2_FZ_DBG_TIM1_STOP`（调试暂停时冻结定时器输出并进入安全态），或者把普通定时器停在了高侧长通状态，电机绕组将在 $0\text{ RPM}$ 下承受直流满压瞬间烧毁绕组漆包线！

---

## 参考文献

[1] A. Hughes and B. Drury, *Electric Motors and Drives: Fundamentals, Types and Applications*, 5th ed., Newnes/Elsevier, 2019 (Chapters 3–4: DC Motors & H-Bridge Chopper Drives).  
[2] STMicroelectronics, *AN4013: Introduction to Timers for STM32 MCUs (Center-Aligned PWM, Dead-Time Insertion & Break Input Protection)*, Rev. 10, 2023.  
[3] Texas Instruments, *Understanding Smart Gate Drive and Bootstrap Circuit Sizing for Brushed/Brushless DC Motor Drivers*, Application Report SLVA714D, 2021.  
[4] Texas Instruments, *Pumping Up the VM Voltage: Motor Braking and Supply Rail Transient Protection*, Application Report SLVA959A, 2019.  
[5] Texas Instruments, *DRV8873-Q1 Automotive H-Bridge Motor Driver With Integrated Current Sensing and Charge Pump Datasheet*, Document SLVSEB8C, 2020.
