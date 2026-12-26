---
schema_version: '1.0'
id: photodiode-phototransistor-comparison
title: 光电二极管与光电晶体管对比选型
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 16
prerequisites:
  - optical-sensors-iot
  - op-amp-selection-iot-sensor
  - ambient-light-sensor-als
tags:
  - 光电二极管
  - 光电晶体管
  - 跨阻放大器
  - 光谱响应
  - 光传感
  - 线性度
---
# 光电二极管与光电晶体管对比选型

在设计光电编码器、红外漫反射接近开关、烟雾报警腔或脉搏血氧前端时，硬件工程师面对的第一个分水岭就是选一颗两引脚的 **PIN 光电二极管（Photodiode, PD）** 还是直接用带内部电流放大的 **NPN 光电晶体管（Phototransistor, PT）**。表面上看，光电晶体管只接一颗 $10\ \mathrm{k\Omega}$ 上拉/下拉电阻就能吐出几伏特摆幅，省掉了一整级精密运放；但在物理机制上，晶体管用双极结电流增益 $\beta$ 换取高输出的同时，也把 **2:1 的批次增益离散度、指数级温漂以及将带宽压垮三个数量级的密勒电容（Miller Capacitance）** 一并带进了信号链 [1, 2, 4]。分清两者的半导体边界与跨阻放大器（TIA）极点补偿设计，是避免“样机能触发、量产高温全误动、高速码盘全丢步”的前提。

---

## 1. 半导体物理差异与密勒电容带宽坍缩机理

### 1.1 PIN 光电二极管 vs NPN 光电晶体管

两类器件均工作在半导体内光电效应下：对硅材料（禁带宽度 $E_g \approx 1.12\ \mathrm{eV}$），入射波长满足 $\lambda \le \frac{hc}{E_g} \approx 1100\ \mathrm{nm}$ 的光子在耗尽区激发出电子-空穴对 [1]。分歧出现在载流子收集之后：

- **PIN 光电二极管**（代表型号：OSRAM SFH 2400 [5]）：在重掺杂 $\mathrm{P}^+$ 与 $\mathrm{N}^+$ 之间夹入宽本征层（I 层）。无内增益，光电流 $I_{\mathrm{ph}} = R(\lambda) P_{\mathrm{opt}}$ 在横跨 $10^{-12}\ \mathrm{A}$ 至 $10^{-3}\ \mathrm{A}$ 的 **6–8 个数量级内与入射光功率严格线性**。
    - **光伏模式（零偏压 $V_R = 0\ \mathrm{V}$）**：运放虚短将两端钳在 $0\ \mathrm{V}$，**暗电流 $I_d \approx 0$**，低频闪烁噪声与散粒噪声最低，适合精密照度/光度计量；代价是耗尽区窄、结电容偏大（SFH 2400 在 $0\ \mathrm{V}$ 时 $C_j = 11\ \mathrm{pF}$）[5]。
    - **光电导模式（反向偏压 $V_R = 5\text{–}20\ \mathrm{V}$）**：外加反偏电场拉宽耗尽层，结电容骤降（SFH 2400 在 $V_R = 5\ \mathrm{V}$ 时 $C_j = 4\ \mathrm{pF}$），载流子漂移渡越时间缩短至纳秒级，适合 $\mathrm{MHz}\text{–}\mathrm{GHz}$ 高速脉冲与光通信；代价是引入 $\mathrm{pA}\text{–}\mathrm{nA}$ 级反向暗电流 $I_d$。
- **NPN 光电晶体管**（代表型号：Everlight PT334-6C [6]）：本质是一颗基极悬空、将大面积集电结（B-C 结）暴露在透镜下的双极型晶体管。B-C 结产生的光生电流 $I_{\mathrm{ph}}$ 与反向饱和漏电流 $I_{CBO}$ 全部注入基区充当基极电流，输出集电极电流为：

$$
I_C = (\beta + 1)\bigl(I_{\mathrm{ph}} + I_{CBO}\bigr) \approx \beta \, I_{\mathrm{ph}} + I_{CEO}
$$

其中 $\beta$（即 $h_{FE}$，典型 $100\text{–}500$）不仅随集电极电流 $I_C$ 呈钟形非线性变化（微光下复合占优 $\beta$ 骤降，强光下跨入饱和区 $V_{CE(\mathrm{sat})} \approx 0.2\ \mathrm{V}$ 增益归零），而且具有约 $+0.5\%\text{–}0.8\%/^\circ\mathrm{C}$ 的正温度系数，同时暗电流 $I_{CEO} = (\beta+1)I_{CBO}$ 每升温 $8\text{–}10\ ^\circ\mathrm{C}$ 翻一倍 [4, 6]。

### 1.2 为什么光电晶体管接大负载电阻后带宽骤降至数 kHz？

许多工程师疑惑：光电晶体管自身的集电结物理电容 $C_{cb}$ 同样只有 $5\text{–}15\ \mathrm{pF}$，为什么接上 $R_L = 10\ \mathrm{k\Omega}$ 负载电阻后上升/下降时间长达 $15\text{–}50\ \mu\mathrm{s}$（带宽不足 $10\ \mathrm{kHz}$），比同样结电容的光电二极管 + TIA 慢上百倍？

罪魁祸首是 **BJT 基极开路下的密勒倍增效应（Miller Effect）** [2, 4]：当光子在基区产生 $\Delta I_{\mathrm{ph}}$ 使集电极输出产生电压摆幅 $\Delta V_C = -\beta \Delta I_{\mathrm{ph}} R_L$ 时，基极电位仅变化 $\Delta V_B = \Delta I_{\mathrm{ph}} r_\pi$（其中小信号输入电阻 $r_\pi = \frac{\beta V_T}{I_C}$）。跨接在基极与集电极之间的 $C_{cb}$ 承受了 $(1 + \lvert A_v \rvert) = 1 + g_m R_L$ 倍的电压变化率，折算到输出回路的等效时间常数 $\tau_{\mathrm{PT}}$ 为：

$$
\tau_{\mathrm{PT}} \approx \bigl(r_\pi + (\beta + 1) R_L\bigr) C_{cb} \approx \beta \, R_L \, C_{cb}, \qquad f_{-3\mathrm{dB,PT}} \approx \frac{1}{2\pi \, \beta \, R_L \, C_{cb}}
$$

**直接代入实测参数验算**：设 $C_{cb} = 8\ \mathrm{pF}$，$\beta = 250$，外接负载电阻 $R_L = 10\ \mathrm{k\Omega}$：
- 等效密勒电容 $\beta C_{cb} = 250 \times 8\ \mathrm{pF} = \mathbf{2000\ \mathrm{pF}}\ (2\ \mathrm{nF})$！
- $-3\ \mathrm{dB}$ 截止频率 $f_{-3\mathrm{dB,PT}} = \frac{1}{2\pi \times 10^4\ \Omega \times 2 \times 10^{-9}\ \mathrm{F}} = \mathbf{7.96\ \mathrm{kHz}}$，对应的 $10\%\text{–}90\%$ 上升时间 $t_r = \frac{0.35}{7.96\ \mathrm{kHz}} \approx \mathbf{44\ \mu\mathrm{s}}$（与 Everlight PT334-6C 手册在 $R_L = 1\ \mathrm{k\Omega}$ 时标称 $t_r/t_f = 15\ \mu\mathrm{s}$、换 $10\ \mathrm{k\Omega}$ 恶化至数十微秒完全吻合 [6]）。若是双管级联的**达林顿光电管**（$\beta \sim 10^4$），带宽更会崩溃到 $<300\ \mathrm{Hz}$。

而**光电二极管 + 运放 TIA** 将二极管阴/阳极直接钳位在运放反相虚地点，**二极管两端信号电压摆幅几乎为零**（$\Delta V_d = -V_{\mathrm{out}} / A_{\mathrm{OL}} \approx 0$），彻底消灭了负载电阻在结电容上的 RC 充放电与密勒放大！

| 核心指标 | PIN 光电二极管 + TIA（如 SFH 2400 + OPA380） | NPN 光电晶体管 + 电阻（如 PT334-6C + $10\ \mathrm{k\Omega}$） |
| :--- | :--- | :--- |
| **有效跨阻增益** | 由 $0.1\%$ 精密反馈电阻 $R_f$ 严格锁定 | $\beta \cdot R_L$，同型号不同批次可相差 **2×–3×** [6] |
| **线性动态范围** | $> 10^6$（6 个数量级以上） | 约 $10^1\text{–}10^2$，弱光失敏、强光迅速触碰 $V_{CE(\mathrm{sat})}$ |
| **实测可用带宽** | $100\ \mathrm{kHz} \text{–} 100\ \mathrm{MHz}$（由 $R_f, C_j$ 与运放 GBW 决定） | $2\ \mathrm{kHz} \text{–} 30\ \mathrm{kHz}$（受密勒电容 $\beta R_L C_{cb}$ 锁死） |
| **高温 $70\ ^\circ\mathrm{C}$ 稳定性** | 响应度温漂仅 $\sim 0.1\%/^\circ\mathrm{C}$，零点极稳 | $\beta$ 漂移 $+30\%$，暗电流 $I_{CEO}$ 放大数十倍抬高底电平 |
| **外围 BOM 成本与面积** | 1 颗低偏流 CMOS/JFET 运放 + 精密阻容 | 仅 1 颗电阻，可直接推 MCU GPIO |

---

## 2. 跨阻放大器（TIA）热噪声与稳定性极点补偿手算

### 2.1 为什么不并反馈电容 $C_f$ 的 TIA 上电必自激振荡？

```text
                    C_f (相位裕度补偿电容, 典型 0.5~10 pF NP0)
              ┌──────||──────┐
              │     R_f      │
              ├───/\/\/\/\───┤
   +V_bias    │              │
     │        │   ┌──────┐   │
    ─┴─  PD   │   │ -    │   │
    / \ (C_j) └───┤      ├───┴───► V_out = V_cm + I_ph * R_f
    ───           │Op-Amp│
     │         ┌──┤ +    │         总输入电容: C_tot = C_j + C_cm + C_diff + C_pcb
     ▼         │  └──────┘
   (反偏或接 V_cm) ──┴── V_cm (单电源供电时常设 0.1~0.2 V 偏置防零点轨饱和)
```

在无补偿电容（$C_f = 0$）时，反相输入端对地总寄生电容 $C_{\mathrm{tot}} = C_j + C_{\mathrm{in}} + C_{\mathrm{pcb}}$ 与高阻值反馈电阻 $R_f$ 构成反馈分压网络，使噪声增益 $1/\beta_{\mathrm{fb}}(s) = 1 + s R_f C_{\mathrm{tot}}$ 在零点频率 $f_z = \frac{1}{2\pi R_f C_{\mathrm{tot}}}$ 处开始以 **$+20\ \mathrm{dB/dec}$ 上翘**；而运放开环增益 $A_{\mathrm{OL}}(s)$ 以 **$-20\ \mathrm{dB/dec}$ 滚降**。两条曲线以 **$40\ \mathrm{dB/dec}$ 的相对斜率**相交，环路附加相移逼近 $-180^\circ$（相位裕度 $\mathrm{PM} \to 0^\circ$），输出端立即出现剧烈振铃甚至满幅正弦自激 [3]！

在 $R_f$ 两端并联补偿电容 $C_f$ 后，噪声增益在 $f_p = \frac{1}{2\pi R_f C_f}$ 处引入高频极点重新拉平为 $1 + C_{\mathrm{tot}}/C_f$。要获得约 **$65^\circ$ 相位裕度（二阶巴特沃斯最大平坦无过冲响应，$Q = 1/\sqrt{2}$）**，由 TI SBOA122 [3] 严格导出的临界补偿电容 $C_f$ 与闭环 $-3\ \mathrm{dB}$ 信号带宽 $f_{-3\mathrm{dB}}$ 为：

$$
C_f = \sqrt{\frac{C_{\mathrm{tot}}}{\pi \, R_f \, \mathrm{GBW}}} \quad (\text{若取 } 45^\circ \text{ 裕度下限则为 } \sqrt{\frac{C_{\mathrm{tot}}}{2\pi \, R_f \, \mathrm{GBW}}}), \qquad f_{-3\mathrm{dB}} \approx \sqrt{\frac{\mathrm{GBW}}{2\pi \, R_f \, C_{\mathrm{tot}}}}
$$

### 2.2 不跳步算例：$1\ \mathrm{M\Omega}$ 精密光电前端完整参数设计

**设计任务**：用硅 PIN 光电二极管 OSRAM SFH 2400（感光面积 $A_d = 1.0\ \mathrm{mm}^2$，$0\ \mathrm{V}$ 偏压结电容 $C_j = 11\ \mathrm{pF}$，$550\ \mathrm{nm}$ 响应度 $R = 0.35\ \mathrm{A/W}$）[5] 搭配单电源 $3.3\ \mathrm{V}$ 轨到轨 CMOS 运放（增益带宽积 $\mathrm{GBW} = 10\ \mathrm{MHz}$，输入共模+差模电容 $C_{\mathrm{in}} = 4\ \mathrm{pF}$，输入偏置电流 $I_B = 1\ \mathrm{pA}$，宽带电压噪声 $e_n = 10\ \mathrm{nV/\sqrt{Hz}}$，电流噪声 $i_n = 0.6\ \mathrm{fA/\sqrt{Hz}}$），板级焊盘寄生电容 $C_{\mathrm{pcb}} = 1\ \mathrm{pF}$。要求最大满量程光电流 $I_{\mathrm{ph},\max} = 3.0\ \mu\mathrm{A}$ 输出 $3.0\ \mathrm{V}$ 摆幅（留 $0.15\ \mathrm{V}$ 底偏置防零轨死区）：

1. **确定反馈电阻 $R_f$**：

    $$R_f = \frac{\Delta V_{\mathrm{out},\max}}{I_{\mathrm{ph},\max}} = \frac{3.0\ \mathrm{V}}{3.0 \times 10^{-6}\ \mathrm{A}} = \mathbf{1.0\ \mathrm{M\Omega}}$$

2. **计算输入总电容与最优补偿电容 $C_f$**：
    - 总输入电容 $C_{\mathrm{tot}} = 11 + 4 + 1 = \mathbf{16\ \mathrm{pF}}$。
    - 按 $65^\circ$ 相位裕度无过冲准则计算 $C_f$：

        $$C_f = \sqrt{\frac{16 \times 10^{-12}}{\pi \times 1.0 \times 10^6 \times 10 \times 10^6}} = \sqrt{5.093 \times 10^{-25}} = \mathbf{0.714\ \mathrm{pF}}$$

        （45° 裕度极限下限为 $0.505\ \mathrm{pF}$）。考虑到贴片电阻本体自带约 $0.15\ \mathrm{pF}$ 端间寄生电容，工程 BOM 选用标准 **$0.68\ \mathrm{pF}$ 或 $1.0\ \mathrm{pF}$ C0G/NP0 电容**（选 $C_f = 1.0\ \mathrm{pF}$ 时，实际总反馈电容约 $1.15\ \mathrm{pF}$，信号 $-3\ \mathrm{dB}$ 带宽为 $f_{-3\mathrm{dB}} = \frac{1}{2\pi \times 10^6 \times 1.15 \times 10^{-12}} = \mathbf{138.4\ \mathrm{kHz}}$——相比同尺寸光电晶体管 $+10\ \mathrm{k\Omega}$ 的 $8\ \mathrm{kHz}$，跨阻增益高出 $100$ 倍的同时带宽还快了 $17$ 倍！）。
3. **计算闭环带宽内的总输出噪声电压与动态范围**（室温 $T = 300\ \mathrm{K}$，一阶 RC 等效噪声带宽 $B_n = \frac{\pi}{2} f_{-3\mathrm{dB}} = 1.57 \times 138.4\ \mathrm{kHz} = 217.3\ \mathrm{kHz}$）：
    - **反馈电阻热噪声电压**：

        $$v_{n,R_f} = \sqrt{4 k_B T R_f B_n} = \sqrt{1.657 \times 10^{-20} \times 10^6 \times 2.173 \times 10^5} = \mathbf{60.0\ \mu\mathrm{V}_{\mathrm{rms}}}$$

        （注意 TIA 的核心反直觉定律：信号电压 $\propto R_f$，而电阻热噪声电压 $\propto \sqrt{R_f}$，故**在带宽够用的前提下尽量加大单级 $R_f$ 反而使本级信噪比按 $\sqrt{R_f}$ 提升**，远优于“小 $R_f$ + 后级电压放大 10 倍”！）
    - **运放电压噪声高频增益隆起（$e_n$ Noise Peaking）贡献**：在高频段噪声增益升至 $1 + \frac{C_{\mathrm{tot}}}{C_f} = 1 + \frac{16}{1.15} \approx 14.9$，折算到输出端的运放电压噪声近似为 $v_{n,\mathrm{op}} \approx e_n \cdot \left(1 + \frac{C_{\mathrm{tot}}}{C_f}\right) \sqrt{B_n} = 10\ \mathrm{nV/\sqrt{Hz}} \times 14.9 \times \sqrt{2.173 \times 10^5} = \mathbf{69.5\ \mu\mathrm{V}_{\mathrm{rms}}}$。
    - **合成总输出均方根噪声**：$v_{n,\mathrm{out}} = \sqrt{60.0^2 + 69.5^2} = \mathbf{91.8\ \mu\mathrm{V}_{\mathrm{rms}}}$（若在 TIA 后接一级 $1\ \mathrm{kHz}$ RC 抗混叠低通滤波送入慢速照度 ADC，总输出噪声更可压低至 $<6\ \mu\mathrm{V}_{\mathrm{rms}}$，单级动态范围突破 $94\ \mathrm{dB}$）。

---

## 3. 嵌入式定量测光 vs 开关判别参考实现

使用光电二极管测量辐照度或照度时，**绝不可漏算器件的有效感光面积 $A_d$**（光电流除以响应度得到的是打在芯片上的**光功率 $\mathrm{W}$**，还必须再除以感光面积 $A_d\ [\mathrm{m^2}]$ 才是**辐照度 $E_e\ [\mathrm{W/m^2}]$**；且 $683\ \mathrm{lm/W}$ 仅对 $\lambda = 555\ \mathrm{nm}$ 单色绿光严格成立，白光 LED 光视效能通常约为 $250\text{–}320\ \mathrm{lm/W}_{\mathrm{optical}}$）：

```c
#include <stdint.h>

// 硬件参数: OSRAM SFH 2400 (A_d = 1.0 mm^2 = 1.0e-6 m^2) + TIA (R_f = 1.0 MOhm, V_offset = 0.10 V)
#define TIA_RF_OHM         1.0e6f
#define TIA_V_OFFSET_V     0.10f     // 同相端 100 mV 偏置，避开单电源运放负轨非线性死区
#define PD_AREA_M2         1.0e-6f   // 感光面积 1.0 mm^2
#define PD_RESP_555NM_AW   0.36f     // 555 nm 处响应度 (需加装红外截止滤光片)
#define LUMINOUS_EFF_WHITE 280.0f    // 典型 5000K 白光 LED 辐射光视效能 (lm / W_optical)

typedef struct {
    float photocurrent_uA;
    float irradiance_W_m2;
    float estimated_lux;
} pd_reading_t;

pd_reading_t pd_tia_convert_adc(uint16_t adc_code, float v_ref, uint8_t adc_bits) {
    float v_out = ((float)adc_code / (float)((1U << adc_bits) - 1U)) * v_ref;
    float v_net = (v_out > TIA_V_OFFSET_V) ? (v_out - TIA_V_OFFSET_V) : 0.0f;

    float i_ph_A = v_net / TIA_RF_OHM;
    float p_opt_W = i_ph_A / PD_RESP_555NM_AW;          // 入射到 1 mm^2 晶粒上的可见光功率 (W)
    float e_irrad = p_opt_W / PD_AREA_M2;               // 辐照度 E_e (W/m^2)
    float lux     = e_irrad * LUMINOUS_EFF_WHITE;       // 照度估算 (1 lx = 1 lm/m^2)

    pd_reading_t res = { i_ph_A * 1e6f, e_irrad, lux };
    return res;
}
```

而在光电断续器（槽型光耦限位开关，如机械原点归零）中选用光电晶体管时，应配合施密特触发器输入引脚（如 74HC14 或 STM32 带迟滞 GPIO）抑制慢速上升沿穿过阈值时的边沿抖动。

---

## 4. 真实失效边界与硬件防坑

1. **高阻 TIA 助焊剂漏电淹没皮安级暗光信号（未布 Guard Ring）**
    - **失效机理**：当弱光检测用到 $R_f = 10\ \mathrm{M\Omega}\text{–}100\ \mathrm{M\Omega}$ 时，FR-4 板材表面未洗净的松香助焊剂在潮湿天气下绝缘电阻可跌至 $10^9\ \Omega$；附近一条 $3.3\ \mathrm{V}$ 电源走线就会向运放反相求和节点漏入 $3.3\ \mathrm{nA}$ 电流，在 $100\ \mathrm{M\Omega}$ 上直接造成 $+0.33\ \mathrm{V}$ 温湿度漂移假信号。
    - **工程对策**：必须选输入偏置电流 $I_B < 10\ \mathrm{pA}$ 的 CMOS/JFET 运放（绝不可误用双极型运放如 LM358，其 $45\ \mathrm{nA}$ 偏置电流一上电就把 $100\ \mathrm{M\Omega}$ 顶死在电源轨！），并在 PCB 反相输入引脚周围敷设一圈**与同相端电位相等的无阻焊裸铜保护环（Guard Ring）**拦截表面漏电流 [3]。
2. **单电源运放同相端直接接地导致零光强“死区”与饱和恢复缓慢**
    - **失效机理**：即便是标称“Rail-to-Rail Output”的单电源运放，空载输出最低也只能下探至 $10\text{–}30\ \mathrm{mV}$；若同相端直接接 `GND`，暗态下读数卡死在残余电压无法分辨零点，且一旦被环境强光打入饱和，退出饱和需数十微秒。
    - **工程对策**：单电源 TIA 同相端应通过电阻分压+去耦电容提供 $100\text{–}200\ \mathrm{mV}$ 干净正偏置 $V_{\mathrm{cm}}$（或使用电荷泵如 LM7705 提供 $-0.23\ \mathrm{V}$ 负电源轨使输出真正过零）[3]。
3. **直流环境太阳光提前顶爆 TIA 动态范围**
    - **失效机理**：红外对射或脉搏检测中，主动调制光仅产生 $100\ \mathrm{nA}$ 交流信号，但户外直射阳光灌入 $50\ \mu\mathrm{A}$ 直流电流，在 $1\ \mathrm{M\Omega}$ 跨阻下试图输出 $50\ \mathrm{V}$，第一级 TIA 直接锁死在 $3.3\ \mathrm{V}$，后级无论接多高阶的数字带通滤波器也救不回任何交流脉冲。
    - **工程对策**：强背景光下减小第一级 $R_f$，或在 TIA 反馈回路并联有源低频直流伺服环（DC Servo Integrator）自动抽走直流背景光电流，只对 $1\text{–}50\ \mathrm{kHz}$ 调制载波呈现高跨阻。
4. **硅管近红外响应在可见光测光中的“隐形偏高”**
    - **失效机理**：裸硅 PD/PT 峰值在 $850\text{–}940\ \mathrm{nm}$，在钨丝灯、篝火或阳光下会把不可见热辐射全算成可见光亮度。凡涉及人眼视觉联动的调光应用，必须选自带红外截止镀膜的可见光器件（如 Vishay BPW21R 或集成数字 ALS 芯片）[7]。

---

## 5. 参考文献

[1] Sze, S. M., & Ng, K. K. *Physics of Semiconductor Devices*, 3rd ed., John Wiley & Sons, Chapter 13 (Photodetectors and Solar Cells), 2006.
[2] Hamamatsu Photonics K.K. *Photodiode Technical Guide* (Characteristics, Equivalent Circuit, and Amplifier Design), 2023.
[3] Caldwell, J. *Transimpedance Considerations for High-Speed Amplifiers*, Texas Instruments Application Report SBOA122, 2015; & TI *OPA380 Precision, High-Speed Transimpedance Amplifier Datasheet* (SBOS291G).
[4] Vishay Semiconductors. *Photodiode and Phototransistor Application Note / Ambient Light Sensors — Circuit and Window Design*, Document Number 80085.
[5] ams-OSRAM AG. *SFH 2400 Silicon PIN Photodiode Datasheet*, Version 1.5, 2022.
[6] Everlight Electronics Co., Ltd. *PT334-6C 5mm Phototransistor Technical Data Sheet*, Rev. 5, 2021.
[7] Vishay Semiconductors. *BPW21R Silicon PN Photodiode (for Visible Light, V(λ) Corrected) Datasheet*, Rev. 1.8.
