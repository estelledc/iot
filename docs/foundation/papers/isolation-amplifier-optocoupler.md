---
schema_version: '1.0'
id: isolation-amplifier-optocoupler
title: 隔离放大器与光耦隔离在高压测量中的对比
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 16
prerequisites:
  - instrumentation-amplifier-ina
  - current-sense-resistor-shunt
tags:
  - 隔离放大器
  - 光耦
  - 电气隔离
  - 高压测量
  - 数字隔离器
  - AMC1301
---
# 隔离放大器与光耦隔离在高压测量中的对比

在三相智能电表、变频电机相电流采样、储能电池簇（$800\text{ V}\text{–}1500\text{ V}$ DC）或光伏逆变器中，传感器直接挂在几百伏甚至上千伏的强电母线上，而运行控制算法与无线通信的 MCU 处在人手可触及的 $3.3\text{ V}$ 安全特低电压（SELV）侧。两侧绝不能共地直连——一旦共地，轻则逆变桥半桥下管开关瞬间几百伏的地电位跳变（高达 $50\text{ kV}/\mu\text{s}$ 的 $dV/dt$）直接击穿 MCU 引脚，重则市电火线电位直接连通外壳调试口危及人身安全[4][5]。

要把高压侧测到的**连续模拟电压/电流波形**跨过数千伏绝缘屏障精准传回低压侧，工业界演化出三条技术路线：**① 光耦路线（普通光耦直接线性区乱用 vs 双光敏管伺服线性光耦 IL300）**、**② 片上调制型增强隔离放大器（如 TI AMC1301 / ISO224）**、**③ 高压侧 $\Sigma\Delta$ 隔离调制器 / 隔离 ADC + 数字隔离器**。理解它们的物理极限与误差方程，才能避开“省两美元光耦导致批量温漂返工或安规打回”的灾难。

---

## 1. 三类模拟跨屏障传输机制与传递函数剖析

### 1.1 为什么普通光耦（PC817）严禁直接传模拟量，以及线性光耦 IL300 怎么救场

普通晶体管光耦（如 PC817）的电流传输比 $\text{CTR} = I_C / I_F$ 不仅随正向电流 $I_F$ 呈现强烈的幂律非线性（总谐波失真 $\text{THD} > 5\%$），更要命的是具有约 $-0.5\%/^\circ\text{C}$ 的大温漂，且红外 LED 发光量子效率随高温运行逐年衰减 $20\%\text{–}50\%$——直接拿它传模拟采样值，半年内刻度就会彻底失准。

**伺服线性光耦（Vishay IL300）** 在同一颗红外 LED 光路下对称封装了**两颗受光完全一致的 PIN 光电二极管**：一颗 $D_1$ 留在高压原边构成运放负反馈伺服环，另一颗 $D_2$ 跨过 $5300\text{ V}_{\text{rms}}$ 透明绝缘体送到低压副边[3]：

```text
【Vishay IL300 伺服负反馈抵消 LED 老化与非线性机制】
  高压输入 Vin (>0) ──[ R1 ]──+──>│-\  原边伺服运放 A1
                             |   │  >──[限流]──> [ 红外 LED (If) ]
                +────────────+   │+/               /          \
                |                GND1           光通量         光通量 (跨隔离带!)
             [ D1 反馈光电管 ] <──────────────────/            \──────────────────> [ D2 输出光电管 ]
              (I_p1 = K1 * If)                                                      (I_p2 = K2 * If)
                                                                                          │
                                                                    低压侧 Vout = I_p2 * R2 ──┴──[ R2 ]── GND2
```

由原边运放虚短与电流平衡，伺服环自动调节 $I_F$ 强迫反馈光电流等于输入电流：$I_{p1} = K_1 I_F = \frac{V_{\text{in}}}{R_1} \implies I_F = \frac{V_{\text{in}}}{K_1 R_1}$。于是副边输出电压为[3]：

$$V_{\text{out}} = I_{p2} R_2 = (K_2 I_F) R_2 = \left(\frac{K_2}{K_1}\right)\frac{R_2}{R_1} V_{\text{in}} = K_3 \frac{R_2}{R_1} V_{\text{in}}$$

**物理得失**：LED 自身的发光衰减与电流非线性因子 $K_1(I_F, t)$ 在分子分母中被**完美约分消掉**，非线性误差压至 $\pm 0.01\%$！但代价也很重：① 原副边需要外挂两颗精密运放且单象限仅能传单极性信号（测交流正负电流还需叠加精密直流偏置源，极易漂移）；② 耦合传输增益比 $K_3 = K_2/K_1$ 存在个体分档离散（$0.56\text{–}1.65$，每块板必须单板校准 $R_2/R_1$），且两颗光电管老化微失配与约 $\pm 50\text{ ppm}/^\circ\text{C}$ 温漂仍限制长期免校准精度[3]。

### 1.2 现代主力：$\text{SiO}_2$ 电容增强隔离放大器（TI AMC1301 与 ISO224）

现代单片隔离放大器彻底抛弃了发光元件，在高压侧芯片内部直接集成**高精度二阶 $\Sigma\Delta$ 调制器**，把输入模拟差分电压编码为几十 MHz 的高频数字比特流，经由**双串联二氧化硅（$\text{SiO}_2$）高压微电容屏障**（绝缘击穿场强高达 $\sim 500\text{ V}/\mu\text{m}$）做开关键控（OOK）差分耦合到低压侧芯片，再由片内四阶有源低通滤波器重构还原为干净的差分模拟输出[1][2]：

```text
高压热地侧 (VDD1, GND1)                     || 双串联 SiO2 隔离电容 ||       低压安全侧 (VDD2=3.3V, GND2)
INP ──> [斩波PGA + 二阶 Sigma-Delta 调制器] ══||═══ 高频差分 OOK 载波 ══||═══> [数字解调 + 四阶模拟重构滤波] ──> OUTP
INN ──>                                    ══||═══ (VISO = 5000 Vrms) ══||═══> (输出共模固定 1.44V 或 VDD2/2) ──> OUTN
```

切勿混淆两类专精不同前端的工业旗舰型号（严格核对 TI 官方数据手册规格）[1][2]：

| 核心规格参数 | **TI AMC1301**（分流器电流采样专精）[1] | **TI ISO224**（高压母线分压采样专精）[2] | **Vishay IL300 + 双精密运放**（传统光耦）[3] |
|--------------|-----------------------------------------|------------------------------------------|----------------------------------------------|
| **线性满幅输入范围** | **$\pm 250\text{ mV}$**（差分直接跨接毫欧分流器） | **$\pm 12\text{ V}$**（单端高阻 $R_{\text{IN}} = 1.25\text{ M}\Omega$） | 视外部偏置电路设计（需单极性抬升） |
| **固定标称增益 $G$** | **$8.2\text{ V/V}$**（出厂修调误差 $\le \pm 0.3\%$） | **$1/3\text{ V/V}$（$0.333\text{ V/V}$）**（误差 $\le \pm 0.3\%$） | $K_3 \frac{R_2}{R_1}$（$K_3$ 离散大，必做单板校准） |
| **低压侧输出形态** | 差分 $\pm 2.05\text{ V}$（共模固定 $1.44\text{ V}$） | 差分 $\pm 4.0\text{ V}$（共模固定 $V_{DD2}/2$） | 单端模拟电压 |
| **输入失调与温漂** | $\pm 200\text{ }\mu\text{V}$（max），**$3\text{ }\mu\text{V}/^\circ\text{C}$** | $\pm 5\text{ mV}$（max），$15\text{ }\mu\text{V}/^\circ\text{C}$ | 取决于原边偏置基准漂移（通常恶化一个量级） |
| **非线性度 / $-3\text{ dB}$ 带宽** | $\pm 0.03\%$ / **$210\text{ kHz}$**（群延迟仅 $2.3\text{ }\mu\text{s}$） | $\pm 0.01\%$ / **$275\text{ kHz}$** | $\pm 0.01\%$ / $\sim 200\text{ kHz}$ |
| **共模瞬态抗扰度 CMTI** | $\ge 15\text{ kV}/\mu\text{s}$（typ **$75\text{ kV}/\mu\text{s}$**；AMC1300B 达 $100+$） | **$80\text{ kV}/\mu\text{s}$**（typ） | $10\text{–}15\text{ kV}/\mu\text{s}$（易受逆变快边沿串扰） |
| **十年老化漂移机制** | 无光衰；$\text{SiO}_2$ TDDB 预期寿命 $> 30\text{ 年}$ | 无光衰；预期寿命 $> 30\text{ 年}$ | LED 衰减 + 双光电管响应率微失配漂移 |

*(若低压侧 MCU 支持硬件 $\Sigma\Delta$ 数字滤波器接口——如 STM32 的 `DFSDM` 外设或 TI C2000 的 `SDFM`，更可省掉片内模拟重构滤波，直接选用数字比特流输出的 **隔离 $\Sigma\Delta$ 调制器 AMC1306**，将信噪比直接推至 16-bit $88\text{ dB}$ 以上且彻底免除模拟走线二次拾噪！)*

---

## 2. 不跳步手算算例：$800\text{ V}$ 直流母线分压 + ISO224 输入阻抗负载误差与安规核验

**场景**：用串联高压电阻链分压测量 $0\text{–}800\text{ V}$ 光伏/储能直流母线电压，后接 **TI ISO224**（输入范围 $\pm 12\text{ V}$，内部单端对 `GND1` 输入阻抗为 **$R_{\text{IN}} = 1.25\text{ M}\Omega$**，固定增益 $G = \frac{1}{3}$）送入低压侧差分 ADC[2]。

1. **分压比与功耗热预算计算**：
    为满足高压爬电距离并将分压链静态功耗压在 $< 0.25\text{ W}$，上桥臂采用 **4 颗 1206 封装的 $1.0\text{ M}\Omega$（$0.1\%, 25\text{ ppm}/^\circ\text{C}$）高压厚膜电阻串联**（总阻值 $R_{\text{top}} = 4.0\text{ M}\Omega$，每颗仅分担 $200\text{ V}$ 耐压与 $\frac{200^2}{10^6} = 40\text{ mW}$ 发热）。
    若满量程 $V_{\text{bus}} = 800\text{ V}$ 时希望分压点达到 $V_{\text{div}} = 10.0\text{ V}$（留 $2\text{ V}$ 过压余量），初学者往往直接按空载分压公式挑选下桥臂电阻 $R_{\text{bot}}$：

    $$R_{\text{bot,ideal}} = R_{\text{top}} \frac{10\text{ V}}{800\text{ V} - 10\text{ V}} = 4.0\text{ M}\Omega \times \frac{10}{790} \approx 50.63\text{ k}\Omega$$

2. **不考虑 ISO224 输入阻抗 $R_{\text{IN}}$ 造成的 $-3.85\%$ 致命增益误差核算**：
    一旦把 $R_{\text{bot}} = 50.63\text{ k}\Omega$ 的分压点直连进 ISO224 的 `AIN` 脚，ISO224 内部的 $R_{\text{IN}} = 1.25\text{ M}\Omega$ 就会与 $R_{\text{bot}}$ **并联分流**！实际等效下桥臂电阻坍缩为：

    $$R_{\text{bot,eff}} = R_{\text{bot}} \parallel R_{\text{IN}} = \frac{50.63\text{ k}\Omega \times 1250\text{ k}\Omega}{50.63\text{ k}\Omega + 1250\text{ k}\Omega} \approx 48.66\text{ k}\Omega$$

    导致 $800\text{ V}$ 母线输入时，实际进芯片的电压跌至：

    $$V_{\text{AIN,actual}} = 800\text{ V} \times \frac{48.66}{4000 + 48.66} = 9.615\text{ V} \quad (\text{相对 } 10.0\text{ V}\text{ 产生高达 } \mathbf{-3.85\%}\text{ 的系统级负误差！})$$

    而且更隐蔽的是：芯片片内电阻 $R_{\text{IN}}$ 具有约 $\pm 15\%$ 批次公差与较大温漂，无法全靠固定系数补偿干净！
    **正确工程修正**：要么将下桥臂压低到 $\le 10\text{ k}\Omega$（需相应减小上桥臂、功耗升至 $0.8\text{ W}$），要么在分压点与隔离放大器输入脚之间加一颗由高压侧隔离 $5\text{ V}$ 供电的零漂运放（如 OPA333）做高阻跟随缓冲，把分压链负载效应彻底清零！

3. **低压侧输出摆幅核验**：
    缓冲校准后 $800\text{ V}$ 对应 $V_{\text{AIN}} = +10.0\text{ V}$，经 ISO224 固定增益 $\frac{1}{3}$ 跨屏障传输后（设低压侧 $V_{DD2} = 3.3\text{ V}$，输出共模 $V_{\text{CM,out}} = 1.65\text{ V}$）：

    $$V_{\text{OUTP}} - V_{\text{OUTN}} = \frac{1}{3} \times 10.0\text{ V} = +3.333\text{ V} \implies V_{\text{OUTP}} = 1.65 + 1.667 = 3.317\text{ V}\text{（逼近 } 3.3\text{ V}\text{ 轨顶！）}$$

    **立刻暴露出第二个边界陷阱**！当 $V_{DD2} = 3.3\text{ V}$ 时，ISO224 单端输出最高摆幅为 $V_{DD2} - 0.1\text{ V} = 3.2\text{ V}$，差分满摆幅只有 $(3.2 - 1.65)\times 2 = \pm 3.1\text{ V}$（即对应输入上限 $\pm 9.3\text{ V}$）！要在 $V_{DD2} = 3.3\text{ V}$ 下不削顶，要么把分压满幅从 $10\text{ V}$ 下调到 **$7.5\text{ V}$**（输出差分 $+2.5\text{ V}$，$V_{\text{OUTP}} = 2.90\text{ V}$ 安全留裕量），要么将 ISO224 的 `VDD2` 改接 $5.0\text{ V}$[2]。手算一遍立刻躲过打板削顶事故！

---

## 3. 安规硬红线：不要把“芯片 1 分钟耐压 $V_{\text{ISO}}$”当成“长期工作电压 $V_{\text{IOWM}}$”

1. **$V_{\text{ISO}}$ vs $V_{\text{IOWM}}$ 概念混淆致死**：数据手册首页醒目标注的 `$5000 Vrms Isolation` 是按 UL 1577 标准做的 **1 分钟出厂型式耐压抽检值（$V_{\text{ISO}}$）**，绝不是允许长期施加的工作电压！长期连续工作寿命必须查芯片 **DIN EN IEC 60747-17（原 VDE 0884-11）增强绝缘认证表中的最大持续工作电压 $V_{\text{IOWM}}$**（例如窄体 SOIC-8 封装受限于外部引脚爬电距离仅约 $4.0\text{ mm}$，$V_{\text{IOWM}}$ 通常被限制在 $400\text{ V}_{\text{rms}}$；在 $800\text{ V}\text{–}1000\text{ V}$ 母线上，**必须选用爬电距离 $\ge 8.0\text{ mm}$ 的宽体封装如 `DWV` / `DUB` SOIC-8**）[1][2][4]！
2. **高压侧浮动电源（`VDD1`）与 PCB 隔离净空带**：
    - AMC1301/ISO224 的高压原边必须有相对于高压母线参考点（如分流器负端 `SHUNT-`）的独立浮动 $5\text{ V}$ 供电（可用推挽变压器芯片 SN6501/SN6505B 搭微型隔离变压器生成，或直接选用片内自带隔离 DC-DC 变压器的 **TI AMC3301 / AMC3330** 单边供电型号！）；
    - **PCB 隔离带严禁走铜**：根据 IEC 60664-1（污染等级 2、FR-4 材料组 IIIa/IIIb $\text{CTI} < 400$），在 $800\text{ V}$ 直流工作电压下，芯片正下方所有 PCB 层（含内层地平面与电源平面！）必须掏空出 **$\ge 8.0\text{ mm}$ 宽的无铜净空隔离带**；若高压污秽环境空间紧凑，还须在芯片肚子下方铣出 $\ge 1.5\text{ mm}$ 宽的贯通空气开槽（Milled Slot）拉长表面爬电路径[4][5]。

---

## 参考文献

1. Texas Instruments, *AMC1301 Precision, $\pm 250\text{ mV}$ Input, Reinforced Isolated Amplifier*, Datasheet SBAS668F, Rev. F, Jun. 2020.
2. Texas Instruments, *ISO224 $\pm 12\text{ V}$ Input, Reinforced Isolated Amplifier*, Datasheet SBAS829B, Rev. B, May 2019.
3. Vishay Semiconductors, *IL300 Linear Optocoupler, High Gain Stability, Wide Bandwidth*, Datasheet Rev. 1.8, Jun. 2014, and Application Note 50 (*Designing Linear Amplifiers Using the IL300 Optocoupler*).
4. International Electrotechnical Commission, *IEC 60664-1: Insulation coordination for equipment within low-voltage supply systems — Part 1: Principles, requirements and tests*, Ed. 3.0, 2020.
5. International Electrotechnical Commission, *IEC 60747-17: Semiconductor devices — Part 17: Magnetic and capacitive coupler for basic and reinforced insulation*, Ed. 1.0, 2020.
