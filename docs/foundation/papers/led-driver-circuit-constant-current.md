---
schema_version: '1.0'
id: led-driver-circuit-constant-current
title: LED恒流驱动电路设计与调光方案
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 15
prerequisites:
  - ldo-vs-dcdc-power-supply
tags:
  - LED驱动
  - 恒流源
  - PWM调光
  - 开关驱动
  - 指示灯
  - IoT人机界面
---
# LED恒流驱动电路设计与调光方案

## 1. 工程痛点：为什么多颗并联 LED 亮几小时就烧掉最亮的那颗，摄像头下拍智能灯更是满屏黑条频闪？

发光二极管（LED）广泛分布于 IoT 终端的状态指示灯、PPG 心率血氧光学传感器的红光/红外发射源、机器视觉补光灯以及 DALI/Matter 智能商业照明中。将其简单当成白炽灯泡去驱动，会直接引发三类经典硬件故障：
1. **恒压直驱与多管硬并联引发的热失控雪崩（Thermal Runaway）**：LED 本质是正向导通的 PN 结，其正向压降 $V_F$ 具有约 **$-1.8 \sim -3.0\text{ mV}/^\circ\text{C}$ 的负温度系数**。若将 4 颗白光 LED 不加均流措施直接并联在恒压源上，出厂 $V_F$ 略低 $0.1\text{ V}$ 的那颗灯珠会抢走双倍电流 $\to$ 结温率先飙升 $\to$ $V_F$ 进一步下降抢走更多电流 $\to$ 率先热烧毁开路，接着把总电流全部甩给剩下 3 颗引发多米诺骨牌式全军覆没！
2. **低频 PWM 调光引发视觉疲劳与机器视觉快门横纹（Rolling-Shutter Banding）**：用 $200\text{–}500\text{ Hz}$ 定时器做调光，虽然静态直视似乎不闪，但在人眼快速扫视时会产生离散残影（幻影阵列效应），更会在手机/监控 CMOS 卷帘快门传感器上拍出粗大的明暗滚动黑条（违背 **IEEE Std 1789-2015** 无频闪安全规范），而在 PPG 脉搏波采集前端则会直接混叠进光电跨阻放大器毁掉信噪比！
3. **人眼对数感光错配（“前 $10\%$ 亮得刺眼，后 $50\%$ 调了像没调”）**：固件直接把 $0\text{–}100\%$ 滑块百分比线性映射成 $0\text{–}100\%$ PWM 占空比，违背人眼韦伯-费希纳（Weber-Fechner / CIE 1976 $L^\ast$）非线性视觉响应规律，导致低亮度区间完全没有细腻过渡。

---

## 2. 肖克利指数伏安特性与三代恒流驱动拓扑演进

根据肖克利二极管方程，在正向导通区（$V_F \gg n V_T$，常温热电压 $V_T = \frac{k_B T}{q} \approx 25.85\text{ mV}$，氮化镓白光 LED 理想因子 $n \approx 1.8 \sim 2.5$），正向电流 $I_F$ 对电压与结温的变化极其陡峭：

$$I_F \approx I_S \exp\left(\frac{V_F}{n V_T}\right) \implies \frac{\Delta I_F}{I_F} \approx \frac{\Delta V_F}{n V_T}$$

以 $n = 2.0$（$n V_T \approx 51.7\text{ mV}$）为例，**哪怕结温上升 $35\,^\circ\text{C}$ 使 $V_F$ 仅仅降低 $70\text{ mV}$，恒压源下的电流就会暴增 $\exp(70 / 51.7) \approx \mathbf{3.87\text{ 倍}}$**！因此，除毫安级微型指示灯可用大压差串联电阻近似退化外，一切传感光源与功率照明**必须令控制环的反馈量为电流采样电阻压降 $V_{\text{FB}} = I_{\text{LED}} \cdot R_{\text{sense}}$**。

```text
[拓扑 A: 低压差线性恒流阱 (多路 RGB / 零 EMI PPG 光源)]    [拓扑 B: 滞环/峰值电流模同步 Buck 恒流 (大功率高效照明)]
   V_in (3.8V) ──► [LED V_F=3.1V]                             V_in (12V/24V) ──► [SW NMOS] ──┬── [L] ──► [串联 LED 串]
                       │                                                                     │               │
      V_ref (0.1V) ─►(+)OpAmp ──► Gate [NMOS]                                             [D/Sync]           ├───────┐
                     (-)◄─────────┴───┬───► (V_sense = 0.1V)                                 │          [R_sense]    │
                                  [R_sense] (效率 η = V_F/V_in)                             GND              ┴── GND │
                                     GND                                               [恒流控制器比较 V_FB = 0.2V]◄─┘
```

| 驱动架构 | 供电关系 | 转换效率 $\eta$ | 电磁干扰（EMI）与纹波 | 工程选型边界与代表芯片 |
|----------|----------|-----------------|-----------------------|------------------------|
| **串联限流电阻** | $V_{\text{in}} > V_F + 0.8\text{ V}$ | $45\% \sim 75\%$ | 零开关 EMI | 仅限 $\le 10\text{ mA}$ 单颗板载状态灯；电池供电时亮度随电量明显衰落 |
| **低压差线性恒流源（Linear Sink）** | $V_{\text{in}} \ge V_F + V_{\text{headroom}}$（仅需 $0.15\text{–}0.3\text{ V}$） | $\eta \approx \frac{V_F}{V_{\text{in}}}$（压差匹配时可达 $82\%$） | **零开关噪声**（光学传感 PPG/NDIR 必选！） | 4–24 通道 RGB 呼吸灯阵列（如 TI `LP5024`、onsemi `CAT4104`），压差大时须核算芯片封装热阻 |
| **开关型 Buck / Boost 恒流驱动** | Buck: $V_{\text{in}} > \sum V_F$；Boost: 单锂电推 $3\text{–}8$ 串灯珠 | **$88\% \sim 96\%$** | 存在 $400\text{ kHz} \sim 2\text{ MHz}$ 开关电感纹波 | $\ge 1\text{ W}$ 补光灯与建筑照明（Buck 如 `TPS92515`/`AL8860`；Boost 背光如 `TPS61165`） |

> **开关恒流反馈基准为什么普遍设计成 $V_{\text{FB}} = 0.1\text{ V} \sim 0.2\text{ V}$ 而非普通 DC-DC 的 $0.8\text{ V} \sim 1.25\text{ V}$？**
> 如果拿老式稳压器 `LM317`（基准高达 $1.25\text{ V}$）去做 $I_F = 1.0\text{ A}$ 恒流源，单单采样电阻 $R_{\text{set}} = 1.25\ \Omega$ 上就会白白烧掉 **$1.25\text{ W}$** 无用热损耗！专用 LED 恒流芯片（如 `AL8860`/`TPS92515`）将采样基准压低到 **$0.10\text{ V}$**，同样 $1.0\text{ A}$ 下采样电阻损耗骤降至 **$0.10\text{ W}$（削减 $92\%$）**！

---

## 3. 核心硬件与光学算法不跳步手算算例

### 3.1 算例一：$24\text{ V}$ 滞环 Buck 驱动 5 串 $1\text{ A}$ 白光 LED 的电感、效率与铝基板结温账本

**设计需求**：工业机器视觉环形补光灯由 $V_{\text{in}} = 24\text{ V}$ 供电，串联 $5$ 颗大功率白光 LED（单颗 $V_F = 3.2\text{ V} @ I_{\text{LED}} = 1.0\text{ A}$，灯串总压降 $V_{\text{LED}} = 16.0\text{ V}$，总输入电功率约 $16\text{ W}$，电光转换效率 $\eta_{\text{opt}} = 35\%$，即 **$65\%$ 电能转化为结区热量**；单颗灯珠结到焊盘热阻 $R_{\theta\text{JS}} = 6.5\,^\circ\text{C/W}$）。选用滞环降压恒流 IC（内部阈值 $V_{\text{FB}} = 0.10\text{ V}$，目标开关频率 $f_{\text{sw}} = 500\text{ kHz}$，要求LED 纹波电流峰峰值 $\Delta I_L \le 0.20\text{ A}$）：

1. **采样电阻 $R_{\text{sense}}$ 与功率封装**：

    $$R_{\text{sense}} = \frac{V_{\text{FB}}}{I_{\text{LED}}} = \frac{0.10\text{ V}}{1.0\text{ A}} = \mathbf{0.10\ \Omega}\ (\text{选 } 1\%\ 0805/1206\text{ 合金电阻，实耗 } P_R = 1.0^2 \times 0.10 = 0.10\text{ W})$$

2. **储能电感 $L$ 精确求解**：
    稳态占空比 $D \approx \frac{V_{\text{LED}} + V_{\text{FB}}}{V_{\text{in}}} = \frac{16.1}{24.0} \approx 0.6708$。由 Buck 电感伏秒平衡方程：

    $$L \ge \frac{(V_{\text{in}} - V_{\text{LED}}) \cdot D}{f_{\text{sw}} \cdot \Delta I_L} = \frac{(24.0 - 16.0) \times 0.6708}{500{,}000\text{ Hz} \times 0.20\text{ A}} = \frac{5.366}{10^5} = \mathbf{53.7\ \mu\text{H}}$$

    工程选用标准值 **$L = 68\ \mu\text{H}$ 屏蔽功率电感**（饱和电流 $I_{\text{sat}} \ge 1.5 \times (1.0 + 0.08) \approx \mathbf{1.8\text{ A}}$），此时实际纹波电流收紧至 $\Delta I_L = 0.158\text{ A}$（$\pm 7.9\%$）。
3. **最高环温 $T_a = 55\,^\circ\text{C}$ 下的 LED 芯片结温 $T_J$ 核算**（要求 $T_J \le 105\,^\circ\text{C}$ 以保障 $L_{70} > 50{,}000\text{ 小时}$ 光衰寿命）：
    - 单颗灯珠实际热耗功率（**注意须扣除发出去的 $35\%$ 光辐射功率**！）：

        $$P_{\text{heat, 1LED}} = (1 - \eta_{\text{opt}}) \cdot V_F I_{\text{LED}} = 0.65 \times 3.2\text{ V} \times 1.0\text{ A} = \mathbf{2.08\text{ W}}$$

    - 5 颗灯珠共散发总热量 $P_{\text{heat, total}} = 5 \times 2.08 = 10.4\text{ W}$。采用铝基板（MCPCB 绝缘层热阻摊到单灯约 $R_{\theta\text{SB}} = 1.5\,^\circ\text{C/W}$）贴合金属灯壳，若要求 $T_J \le 105\,^\circ\text{C}$，先求最高允许铝基板背面壳温 $T_B$：

        $$T_{B, \max} = T_{J, \max} - P_{\text{heat, 1LED}} \cdot (R_{\theta\text{JS}} + R_{\theta\text{SB}}) = 105 - 2.08 \times (6.5 + 1.5) = 105 - 16.64 = \mathbf{88.36\,^\circ\text{C}}$$

    - 由此反推整块灯壳对 $55\,^\circ\text{C}$ 空气的最大允许散热热阻：

        $$R_{\theta\text{BA, max}} = \frac{T_{B, \max} - T_a}{P_{\text{heat, total}}} = \frac{88.36 - 55.0}{10.4\text{ W}} \approx \mathbf{3.21\,^\circ\text{C/W}}$$

        普通巴掌大无鳍片封闭塑料壳热阻往往 $>12\,^\circ\text{C/W}$（结温会冲破 $190\,^\circ\text{C}$ 当场烧毁荧光粉！），必须使用带外露散热齿的压铸铝合金外壳才能压进 $3.2\,^\circ\text{C/W}$ 物理红线。

### 3.2 算例二：符合 IEEE 1789 无频闪规范与 CIE 1976 视觉伽马（$\gamma = 2.2 \sim 3.0$）的高分辨率调光手算

1. **IEEE Std 1789-2015 免除频闪危害频率门限**：标准规定当调光载波频率 **$f_{\text{pwm}} \ge 3{,}125\text{ Hz}$**（工程智能照明常取 **$4\text{ kHz} \sim 20\text{ kHz}$**；若需避开电感陶瓷电容压电啸叫则取 **$\ge 22\text{ kHz}$** 或采用模拟+PWM 混合调光）时，在 $100\%$ 调制深度下完全落入无生物视觉危害安全区（No-Effect Region）。
2. **伽马校正解算低亮度死区要求至少 12-bit/16-bit 硬件 PWM**：
    人眼主观感知亮度 $L_{\text{perc}} \in [0, 1]$ 与物理光通量（即 PWM 占空比 $D$）近似服从幂律 $D = L_{\text{perc}}^{\gamma}$（常取 $\gamma = 2.8$）：
    - 当用户把手机 App 亮度条拖到 **$5\%$ 微光夜灯档**（$L_{\text{perc}} = 0.05$）时，所需的真实物理占空比其实低至：

        $$D(0.05) = 0.05^{2.8} \approx \mathbf{2.28 \times 10^{-4}\ (0.0228\%)}$$

    - 如果你只配置了一个 **8-bit PWM**（最小非零步进 $1 / 255 = 0.392\%$，比所需的 $0.0228\%$ 粗了 **17 倍**！），夜灯在 `1` 和 `0` 之间会像蹦极一样突兀跳灭！唯有配置 **16-bit 硬件定时器**（例如 $96\text{ MHz}$ 主频下设 `ARR = 23999` 跑 $4\text{ kHz}$，最小步进 $1/24000 = 0.00417\%$，此时 $5\%$ 感知亮度对应 `CCR = 5`，过渡丝般顺滑）。

---

## 4. 生产级 C 实现：16-bit CIE $L^\ast$ 视觉线性化调光与 NTC 过温自动线性降额保护

```c
#include <stdint.h>

/* 1. CIE 1931 / 1976 L* 感知亮度 (0..1000 千分比) -> 16-bit 物理 PWM 计数值 (0..ARR) 精确映射：
 * CIE 精确分段光度学公式：
 *   当 L* <= 8% (permil <= 80) : Y = L* / 903.3
 *   当 L* >  8%               : Y = ((L* + 16) / 116)^3
 * 相比粗糙的 x^2，该公式在 0.1%~5% 极暗呼吸灯渐灭区彻底消除了台阶跳变感！ */
uint16_t led_cie1931_permil_to_ccr(uint16_t level_permil, uint16_t pwm_arr) {
    if (level_permil == 0U) { return 0U; }
    if (level_permil >= 1000U) { return pwm_arr; }

    float l_star = (float)level_permil * 0.1f; /* 0.0 .. 100.0 */
    float y_ratio;
    if (l_star <= 8.0f) {
        y_ratio = l_star / 903.3f;
    } else {
        float t = (l_star + 16.0f) / 116.0f;
        y_ratio = t * t * t;
    }
    uint32_t ccr = (uint32_t)(y_ratio * (float)pwm_arr + 0.5f);
    /* 确保非零输入至少给出 1 个最小发光脉冲而不意外熄灭 */
    return (ccr == 0U) ? 1U : (uint16_t)ccr;
}

/* 2. 铝基板紧贴 NTC 热折返降额（Thermal Foldback）：
 * 当壳温 T_board 超过 75 degC 时按斜率平滑下调最大电流上限，而非到 90 degC 突然关灯闪烁！ */
uint16_t led_apply_thermal_foldback(uint16_t target_permil, int16_t board_temp_c) {
    const int16_t T_DERATE_START = 75;  /* 75 degC 开始线性限流降额 */
    const int16_t T_SHUTOFF_MAX  = 95;  /* 95 degC 降至最低安全维持亮度 10% */

    if (board_temp_c <= T_DERATE_START) {
        return target_permil;
    }
    if (board_temp_c >= T_SHUTOFF_MAX) {
        return (target_permil > 100U) ? 100U : target_permil;
    }
    /* 在 75..95 degC (20度跨度) 内将允许上限从 1000‰ 平滑压缩至 100‰ */
    uint32_t max_allowed = 1000UL - (uint32_t)(board_temp_c - T_DERATE_START) * 45UL;
    return (target_permil > (uint16_t)max_allowed) ? (uint16_t)max_allowed : target_permil;
}
```

---

## 5. 真实失效边界与硬件安全红线

1. **Boost 升压恒流拓扑的“灯串开路炸输出电容”致命事故**：
    在单节锂电池升压驱动 6 颗串联白光 LED 的 **Boost 恒流电路** 中，一旦接插件松动导致 **LED 灯串开路**，采样电阻 $R_{\text{sense}}$ 上的电流瞬间掉为 $0\text{ A}$（$V_{\text{FB}} = 0\text{ V} < 0.2\text{ V}$）！恒流控制器误以为电流不够，会疯狂把占空比推向极限，在几百微秒内把输出电容电压泵升到 $50\text{–}80\text{ V}$，当场击穿内置开关 MOSFET 并炸裂 $25\text{ V}$ 输出电容！**所有 Boost / Buck-Boost LED 恒流拓扑必须选型自带 `OVP`（开路过压保护引脚）的驱动 IC，或在输出端硬并一颗略高于最高灯串总压降（如 $6 \times 3.6 + 2 = 24\text{ V}$）的齐纳反馈钳位环**！
2. **恒流源输出端严禁在充电完后再热插拔接入 LED 灯珠**：
    如果先把恒流驱动器通电空载（此时因无负载电流，输出滤波电容 $C_{\text{out}} = 4.7\ \mu\text{F}$ 已被充到了最高开路限压 $28\text{ V}$！），然后再把额定压降只有 $9\text{ V}$ 的 3 串 LED 接插件插上去——**输出电容上储存的 $28\text{ V}$ 电荷会绕过一切电感限流环路，以零阻抗毫欧级回路向 LED 瞬间倾泻数十安培浪涌电流，一插即毁**！支持插拔或矩阵多路复用的恒流源必须把输出电容压减到最小或采用先断能、接通负载后再软启动使能（Soft-Start）的严格时序。
3. **色彩漂移敏感场景的模拟 vs PWM 取舍**：
    白光与绿光 InGaN 芯片在大范围模拟减流（如电流从 $350\text{ mA}$ 降到 $20\text{ mA}$）时，主波长与色温会发生明显的漂移偏色；在对显色指数与色温恒定要求严苛的医疗内窥镜或摄影补光中应采用高频 **PWM 恒定峰值电流斩波**；反之，在**严禁任何开关高频边沿干扰微伏级心电/光学跨阻放大器的可穿戴 PPG 传感器**中，则必须采用**纯模拟 DAC 控制的高精度线性恒流阱**。

---

## 参考文献

[1] IEEE Power Electronics Society, *IEEE Std 1789-2015: IEEE Recommended Practices for Modulating Current in High-Brightness LEDs for Mitigating Health Risks to Viewers*, 2015 (Flicker NOEL Frequency Thresholds).  
[2] CIE (International Commission on Illumination), *CIE 1976 ($L^\ast a^\ast b^\ast$) Colorimetric Space & Perceptual Lightness Psychophysics Standard (ISO/CIE 11664-4)*, 2019.  
[3] Texas Instruments, *TPS92515 / TPS92515-Q1 2-A Buck LED Driver With Integrated N-Channel FET and Analog/PWM Shunt Dimming Datasheet*, Document SLUSBZ5C, 2020.  
[4] onsemi, *AND9055/D: Thermal Management and Constant-Current Topology Selection for High-Brightness LED Drivers*, Application Note, 2020.  
[5] Texas Instruments, *TPS61165 High-Brightness White LED Driver in 2mm x 2mm QFN With Open-LED Overvoltage Protection Datasheet*, Document SLVS790F, 2019.
