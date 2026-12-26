---
schema_version: '1.0'
id: instrumentation-amplifier-ina
title: 仪表放大器INA在微弱信号测量中的应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - bridge-circuit-sensor-excitation
  - chopper-stabilized-amplifier
tags:
  - 仪表放大器
  - INA
  - CMRR
  - 电桥测量
  - 微弱信号
  - 差分放大
---
# 仪表放大器INA在微弱信号测量中的应用

一个 $3.3\text{ V}$ 激励的 $350\text{ }\Omega$ 应变称重电桥（灵敏度 $2\text{ mV/V}$），在满量程负载下输出的真实差分电压只有 $6.6\text{ mV}$，空载到 $1\%$ 载荷变化仅 $66\text{ }\mu\text{V}$；而这 $66\text{ }\mu\text{V}$ 的差模信号同时骑在 **$1.65\text{ V}$ 的直流半桥共模电压**以及现场线缆拾取的数伏 $50\text{ Hz}$ 工频共模噪声之上。

如果用一颗普通单运放加四颗外置电阻搭成减法器去放大它，电路会同时撞上两堵墙：第一，反相与同相支路输入阻抗只有千欧级且严重不对称，直接把高内阻传感器分压拉偏；第二，四颗外置 $0.1\%$ 精度电阻的微小失配，会让 $1.65\text{ V}$ 共模电压泄漏出数毫伏的假差模输出，彻底淹没微伏级有用信号。**仪表放大器（Instrumentation Amplifier, INA）**正是通过片内高度对称的**三运放拓扑 + 激光修调薄膜电阻网络**，把输入阻抗推至 $\text{G}\Omega$ 级，并在单一外置增益电阻 $R_G$ 调增益的同时实现 $100\text{–}120\text{ dB}$ 的共模抑制比（CMRR）[1][2][3]。

---

## 1. 为什么分立单运放减法器撑不起高 CMRR

先算清四电阻单运放差分电路（减法器）的失配死穴。设理想设计取 $\frac{R_2}{R_1} = \frac{R_4}{R_3} = A_d$（差模增益），当四颗外置电阻存在容差 $\pm \epsilon$（例如精密 $0.1\%$ 贴片电阻对应 $\epsilon = 10^{-3}$）时，在最坏四电阻反向偏离情况下，共模信号 $V_{\text{CM}}$ 泄漏到输出端的共模增益为 $A_{\text{cm}} \approx \frac{4\epsilon A_d}{1 + A_d}$，由此得到分立减法器的共模抑制比上限[3]：

$$\text{CMRR}_{\text{sub}} = 20\log_{10}\left(\frac{A_d}{\lvert A_{\text{cm}} \rvert}\right) \approx 20\log_{10}\left(\frac{1 + A_d}{4\epsilon}\right)$$

代入单位增益 $A_d = 1$ 与 **$\pm 0.1\%$ 精密电阻（$\epsilon = 0.001$）**：

$$\text{CMRR}_{\text{sub}} \approx 20\log_{10}\left(\frac{2}{0.004}\right) = 20\log_{10}(500) \approx 54.0\text{ dB}$$

$54\text{ dB}$（仅 $500:1$）意味着电桥 $1.65\text{ V}$ 的共模偏置每波动 $100\text{ mV}$，或线上耦合 $1\text{ V}_{\text{pp}}$ 工频共模干扰，就会在输入端凭空制造出 **$2\text{ mV}_{\text{pp}}$ 的伪差模纹波**——比 $66\text{ }\mu\text{V}$ 的称重信号大 30 倍！若想单靠外置电阻在 $A_d=1$ 下达到 $100\text{ dB}$ CMRR，电阻匹配度必须优于 $0.0005\%$（$5\text{ ppm}$），分立贴片电阻在温漂与焊接应力下根本无法企及。

---

## 2. 经典三运放 INA 拓扑推导：为什么 $R_G$ 失配丝毫不损 CMRR

绝大多数通用集成 INA（如 TI INA128、INA333，ADI AD620、AD8422）采用如下两级三运放架构[1][2][4]：

```text
Vin+ ──>│+\  A1
        │  >──+──[ R1 ]──+──[ R2 ]──+──>│-\  A3
     +──│-/   |          |          |   │  >──+──> Vout = G*(Vin+ - Vin-) + Vref
     |        |          |          | +-│+/   |
     +--------+          |          | |       |
     |                   |          | | [ R3 ]|
   [ Rg ] (唯一外置电阻) |          | |   |   |
     |                   |          | |   +---+
     +--------+          |          | |
     |        |          |          +-|─[ R2 ]─+
     +──│-\   |          |            |        |
        │  >──+──[ R1 ]──+            +─[ R3 ]─┴──< Vref (必须由低阻源驱动!)
Vin- ──>│+/  A2
        |<---- 第一级：同相缓冲差分放大 ---->|<-- 第二级：片内激光修调减法器 -->|
```

### 2.1 差模增益与共模透传的严格节点电压推导

利用虚短特性，$A_1$ 反相端电位等于 $V_{\text{in}+}$，$A_2$ 反相端电位等于 $V_{\text{in}-}$：

1. **输入纯差模电压 $V_d = V_{\text{in}+} - V_{\text{in}-}$ 时**：
    跨在唯一外置电阻 $R_G$ 两端的压差精确等于 $V_{\text{in}+} - V_{\text{in}-}$，流过 $R_G$ 的电流为 $I_G = \frac{V_{\text{in}+} - V_{\text{in}-}}{R_G}$。由于运放反相输入端无电流流入，这股电流 $I_G$ 完整流过上下两颗片内反馈电阻 $R_1$，第一级两运放输出端之间的差分电压被放大为：

    $$V_{A1} - V_{A2} = (V_{\text{in}+} - V_{\text{in}-}) + 2 I_G R_1 = \left(1 + \frac{2R_1}{R_G}\right)(V_{\text{in}+} - V_{\text{in}-})$$

2. **输入纯共模电压 $V_{\text{in}+} = V_{\text{in}-} = V_{\text{CM}}$ 时**：
    $R_G$ 两端电位完全相等（$V_{R_G} = 0$），**流过 $R_G$ 与上下两颗 $R_1$ 的电流严格为零（$I_G = 0$）**！此时无论外置 $R_G$ 精度是 $1\%$ 还是 $5\%$，甚至上下两颗 $R_1$ 存在阻值失配，因为压根没有电流流过 $R_1$，所以都有：

    $$V_{A1} = V_{\text{CM}}, \quad V_{A2} = V_{\text{CM}} \implies A_{\text{cm},1} = 1$$

**这就是三运放拓扑最精妙的物理本质**：第一级把差模信号放大了 $G_1 = 1 + \frac{2R_1}{R_G}$ 倍，同时把共模信号原封不动按 $1:1$ 透传给第二级——**第一级不要求 $R_1$ 严格匹配就能白赚 $20\log_{10}(G_1)\text{ dB}$ 的信噪共模比提升**！随后第二级 $A_3$ 采用同一硅片上激光修调的四电阻网络（$R_2 = R_3$，相对匹配优于 $0.002\%$，提供基础 $80\text{–}90\text{ dB}$ CMRR），总输出方程为：

$$V_{\text{out}} = G \cdot (V_{\text{in}+} - V_{\text{in}-}) + V_{\text{REF}}, \qquad G = 1 + \frac{2R_1}{R_G}$$

*(注意不同芯片片内 $2R_1$ 常数不同：TI INA128 为 $50\text{ k}\Omega$，INA129 与 ADI AD620 为 $49.4\text{ k}\Omega$，零漂微功耗 TI INA333 为 $100\text{ k}\Omega$，切勿混套公式！)*[1][2][4]

---

## 3. 不跳步手算算例：单电源 $3.3\text{ V}$ 称重电桥 + INA333 误差与内部饱和核算

### 3.1 参数设定与增益/误差预算

使用单电源 $V_{DD} = 3.3\text{ V}$ 同时激励 $350\text{ }\Omega$ 称重电桥并为 **TI INA333**（零漂斩波型，$2R_1 = 100\text{ k}\Omega$，最大失调 $V_{OS,\max} = 25\text{ }\mu\text{V}$，温漂 $0.1\text{ }\mu\text{V}/^\circ\text{C}$，静态电流 $I_Q = 50\text{ }\mu\text{A}$，$G \ge 10$ 时 $\text{CMRR} \ge 100\text{ dB}$）供电[4]：
- 电桥灵敏度 $2\text{ mV/V} \implies$ 满量程差分输入 $V_{d,\text{FS}} = 3.3\text{ V} \times 2\text{ mV/V} = 6.6\text{ mV}$，电桥输出共模电压 $V_{\text{CM}} = \frac{3.3}{2} = 1.65\text{ V}$。
- 为支持正负双向受载并避开输出轨死区（INA333 距轨余量 $50\text{ mV}$），将参考脚偏置在 $V_{\text{REF}} = 1.65\text{ V}$，目标满量程正向摆幅 $+1.32\text{ V}$（即输出从 $1.65\text{ V}$ 升至 $2.97\text{ V}$），所需增益 $G = \frac{1.32\text{ V}}{6.6\text{ mV}} = 200$：

    $$R_G = \frac{100\text{ k}\Omega}{G - 1} = \frac{100\,000}{199} \approx 502.5\text{ }\Omega \implies \text{选 E96 标准 } 0.1\%/10\text{ ppm } R_G = 499\text{ }\Omega\text{（实际 } G = 201.4\text{）}$$

- **折算到输入端（RTI）的未校准直流总误差核算**（设工业温变 $\Delta T = 40\text{ }^\circ\text{C}$）：
    1. 初始失调与温漂：$25\text{ }\mu\text{V} + 0.1\text{ }\mu\text{V}/^\circ\text{C} \times 40\text{ }^\circ\text{C} = 29.0\text{ }\mu\text{V}$；
    2. 共模抑制残余误差（$100\text{ dB} = 10^{-5}$）：相对于中点偏离 $0\text{ V}$ 时极小，即便电源波动引入 $\Delta V_{\text{CM}} = 0.2\text{ V}$，折合输入仅 $0.2 \times 10^{-5} = 2.0\text{ }\mu\text{V}$；
    3. $0.05\text{–}10\text{ Hz}$ 低频峰峰值噪声：查 INA333 手册为 $1\text{ }\mu\text{V}_{\text{pp}}$（斩波消除了 $1/f$ 闪烁噪声拐点）。
    未做任何软件去皮前，硬件底噪仅 $1\text{ }\mu\text{V}_{\text{pp}}$，可轻松分辨满量程 $6.6\text{ mV}$ 的 **$1/6600$**！

---

## 4. 工程三大致命陷阱（90% 初版原理图翻车点）

### 陷阱 1：浮空信号源忘接偏置电流直流通路（输出瞬间撞死电源轨）

无论是双极型输入（INA128 输入偏置电流 $I_B \approx 2\text{ nA}$）还是 CMOS/FET 输入（INA333 $I_B \approx 70\text{ pA}$），第一级运放 $A_1, A_2$ 的输入管栅极/基极**都必须有一条回到系统模拟地 `GND` 的直流通路**！
如果把一颗**悬空未接地壳的热电偶**、**变压器次级线圈**或**串联了隔直电容的心电（ECG）电极**直接怼在 `IN+` 和 `IN-` 上而不接下拉电阻：

```text
[错误：悬空热电偶无对地回路 -> Ib 给寄生电容充电直至共模越界饱和!]
  热电偶 (+) ───────> IN+ (Ib=2nA 无处可去，Vcm 几秒内漂到电源轨!)
  热电偶 (-) ───────> IN-

[正确：双端对称跨接 10k~1M 偏置回流电阻到偏置电位 (如 GND 或 Vdd/2)]
  热电偶 (+) ──+────> IN+
              [Rb]
  GND/Vbias ───+               (对称双电阻维持源阻抗平衡，如果是低内阻热电偶单端接 IN- 亦可)
              [Rb]
  热电偶 (-) ──+────> IN-
```
哪怕只有 $70\text{ pA}$ 偏置电流，对 $10\text{ pF}$ 引脚输入电容充电速率也高达 $\frac{dV}{dt} = \frac{I_B}{C} = 7\text{ V/s}$，上电不到半秒内部运放共模越界，输出永久卡死在饱和轨[3]！

### 陷阱 2：单电源把 `VREF` 接地 + 低共模输入触发“钻石图（Diamond Plot）”内部削波

许多工程师以为“我的传感器差模电压是正的（$V_{\text{in}+} > V_{\text{in}-}$），单电源 $3.3\text{ V}$ 下把 `REF` 脚直接接 `GND` 就能输出 $G \cdot V_d$”。**大错特错**！
回看三运放内部节点：当输入共模很低（例如低边分流电阻采样，$V_{\text{in}+} = 10\text{ mV}, V_{\text{in}-} = 0\text{ V}$，共模 $V_{\text{CM}} = 5\text{ mV}$）且设 $G_1 = 100$ 时，内部下运放 $A_2$ 试图输出的电压是：

$$V_{A2} = V_{\text{CM}} - \frac{G_1 \cdot V_d}{2} = 5\text{ mV} - \frac{100 \times 10\text{ mV}}{2} = -495\text{ mV} \quad (\text{单电源无负轨，} A_2 \text{ 内部早就撞地饱和了！})$$

尽管外部公式算出的 $V_{\text{out}} = +1.0\text{ V}$ 看似在 $0\text{–}3.3\text{ V}$ 之内，但内部 $A_2$ 早已在 $0\text{ V}$ 削顶，外部测到的增益完全失真！单电源使用三运放 INA 前，**必须把工作点（$V_{\text{CM}}, V_{\text{out}}$）代入芯片手册的“输入共模 vs 输出电压钻石边界图（Diamond Plot）”核验**；低边 $0\text{ V}$ 共模分流采样应改用专用电流检测放大器（如 TI INA226 / INA240），绝不能硬套三运放 INA[3][4]。

### 陷阱 3：`REF` 引脚用两颗电阻直接分压驱动（瞬间废掉 $100\text{ dB}$ CMRR）

回看内部框图：`REF` 引脚直接连在第二级减法器电阻 $R_3$（如 INA333 片内 $R_3 = 150\text{ k}\Omega$）的一端！如果贪便宜用两颗 $10\text{ k}\Omega$ 电阻从 $3.3\text{ V}$ 分压出 $1.65\text{ V}$ 直接怼进 `REF` 脚，这 $5\text{ k}\Omega$ 的戴维南等效源内阻就直接串进了减法器的下桥臂 $R_3$ 里，把原本芯片激光修调到 $0.002\%$ 的电阻匹配度当场破坏成 $\frac{5\text{ k}\Omega}{150\text{ k}\Omega} = 3.3\%$ 失配——**$100\text{ dB}$ 的 CMRR 瞬间暴跌至 $30\text{ dB}$**！
**铁律**：`REF` 引脚必须直接接低阻模拟地，或者**经一颗低阻运算放大器电压跟随器缓冲后**再驱动（串联电阻须 $< 1\text{ }\Omega$）[1][4]。

---

## 5. 输入 RFI 抗射频整流滤波器与失效边界

1. **高频 CMRR 滚降与射频包络检波（RFI Rectification）**：所有 INA 的 $100\text{ dB}$ CMRR 都只是直流至工频指标；频率每升高 10 倍，CMRR 以 $-20\text{ dB/dec}$ 下滑，到了数 MHz 几乎归零。一旦板载 Wi-Fi/BLE/4G 天线发射的射频载波耦合进传感器长引线，INA 输入级非线性结电容会把高频射频信号**包络检波整流成毫伏级假直流跳变**！所有外接长线的 INA 输入端都必须布设如下 **RC 共模 + 差模抗 RFI 低通滤波器**（且强制选 $C_{\text{DIFF}} \ge 10 C_{\text{CM}}$，防止两颗 $C_{\text{CM}}$ 的 $5\%$ 容差把高频共模噪声转成差模噪声！）[3]：

    $$f_{\text{diff}} = \frac{1}{2\pi (2R_F)\left(C_{\text{DIFF}} + \frac{1}{2}C_{\text{CM}}\right)}, \qquad f_{\text{cm}} = \frac{1}{2\pi R_F C_{\text{CM}}}$$

    *(典型取值：$R_F = 4.7\text{ k}\Omega$，$C_{\text{CM}} = 1\text{ nF}$ C0G 电容，$C_{\text{DIFF}} = 22\text{ nF}$ C0G 电容，差模截止 $760\text{ Hz}$，共模截止 $33.9\text{ kHz}$。)*
2. **高压共模越界禁区**：普通三运放 INA 的输入共模绝对不能超出其自身供电轨（$V_{SS}$ 至 $V_{DD}$）。测量 $24\text{ V}/48\text{ V}$ 母线高边分流器请换宽共模电流检测放大器（如 INA226/INA240）；测量 $>60\text{ V}$ 动力电池或 $220\text{ V}$ 市电必须换用电气隔离放大器（如 AMC1301/ISO224）。

---

## 参考文献

1. Texas Instruments, *INA128, INA129 Precision, Low Power Instrumentation Amplifiers*, Datasheet SBOS051D, Rev. D, Oct. 2022.
2. Analog Devices, *AD620 Low Cost, Low Power Instrumentation Amplifier*, Datasheet Rev. H, 2011.
3. C. Kitchin and L. Counts, *A Designer's Guide to Instrumentation Amplifiers*, 3rd ed., Analog Devices, 2006.
4. Texas Instruments, *INA333 Micro-Power ($50\text{ }\mu\text{A}$), Zero-Drift, Rail-to-Rail Out Instrumentation Amplifier*, Datasheet SBOS445C, Rev. C, Dec. 2015.
