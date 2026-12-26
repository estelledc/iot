---
schema_version: '1.0'
id: op-amp-selection-iot-sensor
title: 运算放大器在IoT传感器前端的选型要点
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 18
prerequisites:
  - adc-reference-voltage-design
  - bridge-circuit-sensor-excitation
  - chopper-stabilized-amplifier
tags:
  - 运算放大器
  - 模拟前端
  - 低功耗
  - 轨到轨
  - 仪表放大器
  - 跨阻放大器
  - 传感器调理
---
# 运算放大器在IoT传感器前端的选型要点

把传感器直接连进 MCU 片内 12-bit SAR ADC，十有八九会在下面三种物理约束上碰壁：第一，K 型热电偶灵敏度仅约 $41\text{ }\mu\text{V}/^\circ\text{C}$，而 $3.3\text{ V}$ 12-bit ADC 的 1 个最小量化步进（$1\text{ LSB} = \frac{3.3\text{ V}}{4096} = 805.7\text{ }\mu\text{V}$）就相当于 $19.6\text{ }^\circ\text{C}$，不放大根本看不见温度变化；第二，玻璃 pH 电极或电化学气体探头内阻高达 $10\text{ M}\Omega\text{–}1\text{ G}\Omega$，MCU SAR ADC 采样开关导通瞬间对采样保持电容充电的脉冲电流会直接把信号源电压拉塌；第三，压电加速度计或交流互感器输出围绕 $0\text{ V}$ 正负摆动，直接灌进单电源 ADC 会削掉整个负半周并触发负压钳位二极管漏电。

运算放大器（Op-Amp）在传感器模拟前端（AFE）里干的就是**“高阻隔离缓冲 + 电平移位 + 低噪增益匹配 + 驱动 ADC 采样电容”**四件事。但在纽扣电池供电、单电源 $1.8\text{–}3.3\text{ V}$、温差跨度几十度的物联网节点上，**低功耗（低 $I_Q$）、低噪声（低 $e_n$）、宽带宽（高 $\text{GBW}$）和低直流漂移（低 $V_{OS}$）在半导体物理上彼此互斥**。选型不是找“全能神片”，而是算清**信号链总误差预算账本**。

---

## 1. 决定传感器前端成败的五大核心参数与物理权衡

不要只看手册首页的营销大字，把下面五个参数全部折算到**运放输入端（RTI，Referred-to-Input）**或**ADC 输入端（RTO，Referred-to-Output）**与目标 1 LSB 做对比[1][2][3]：

| 参数符号 | 物理本质 | 折算到输出端（闭环同相增益 $G = 1 + R_f/R_g$）的误差项 | 半导体工艺硬冲突 |
|----------|----------|--------------------------------------------------------|------------------|
| $V_{OS}$ 及 $\frac{dV_{OS}}{dT}$ | 输入差分对管阈值/尺寸失配引起的等效直流偏置与温漂 | $\Delta V_{\text{out,OS}} = G \cdot \left(V_{OS} + \frac{dV_{OS}}{dT}\Delta T\right)$ | 通用 CMOS 运放 $V_{OS}$ 达 $1\text{–}5\text{ mV}$；要压到 $<25\text{ }\mu\text{V}$ 必须上**零漂斩波（Chopper/Auto-Zero）**结构 |
| $I_B$ 及 $I_{OS}$ | 输入级栅极漏电流或双极基极偏置电流 | $\Delta V_{\text{out,IB}} = G \cdot I_B \cdot R_{S,\text{eq}}$ | 双极型（BJT）运放低频电压噪声低，但 $I_B$ 达 $\text{nA–}\mu\text{A}$，接 $10\text{ M}\Omega$ 源直接爆出数伏误差；高阻源必选 **CMOS/JFET 输入（$\text{fA–pA}$ 级）** |
| $\text{GBW}$ 与压摆率 $\text{SR}$ | 开环增益跌至 $0\text{ dB}$ 的频率；大信号最大斜率 $\frac{dV}{dt}$ | 闭环 $-3\text{ dB}$ 带宽 $f_{-3\text{dB}} \approx \frac{\text{GBW}}{G}$；满幅无失真频率 $f_{\max} = \frac{\text{SR}}{2\pi V_{\text{pk}}}$ | **$\text{GBW}$ 正比于输入差分对跨导 $g_m$，而 $g_m$ 直接依赖静态偏置电流 $I_Q$**——纳安级运放 $\text{GBW}$ 通常只有 $8\text{–}20\text{ kHz}$！ |
| $e_n$ 与 $1/f$ 拐点 | 宽带热噪声密度（$\text{nV}/\sqrt{\text{Hz}}$）与低频闪烁噪声 | $V_{n,\text{rms,out}} = G \sqrt{e_{n,\text{total}}^2 \cdot \text{ENBW}}$（一阶滤波 $\text{ENBW} = \frac{\pi}{2}f_{-3\text{dB}}$） | **电压热噪声反比于 $\sqrt{g_m} \propto 1/\sqrt{I_Q}$**！$I_Q < 1\text{ }\mu\text{A}$ 的纳安运放宽带噪声高达 $100\text{–}200\text{ nV}/\sqrt{\text{Hz}}$；$5\text{ nV}/\sqrt{\text{Hz}}$ 低噪运放至少耗电数百 $\mu\text{A}$ 至数 $\text{mA}$ |
| $I_Q$ | 无负载时芯片自身消耗的静态电源电流 | 持续待机平均电流 $\bar{I} = I_Q \cdot D$（$D$ 为供电占空比） | 常开监测必须选亚微安级；高频采样应选高速低噪运放配合 `SHDN` 关断脚脉冲供电 |

### 三档标杆 IoT 运放真实数据手册参数横向对照

以工业界极其常用的三颗单电源 CMOS 运放（查各自官方数据手册 $25\text{ }^\circ\text{C}, V_{DD}=3.3\text{ V}$ 规格）为例，一眼看穿“功耗—带宽—噪声—失调”三角铁律[1][2][4]：

| 型号（厂商） | 定位档位 | 静态电流 $I_Q$/通道 | 最大失调 $V_{OS,\max}$ ($25^\circ\text{C}$) | 温漂 $\frac{dV_{OS}}{dT}$ | 增益带宽积 $\text{GBW}$ | 宽带噪声密度 $e_n$ ($1\text{ kHz}$) | $0.1\text{–}10\text{ Hz}$ 低频噪声 |
|--------------|----------|---------------------|---------------------------------------------|---------------------------|-------------------------|-------------------------------------|------------------------------------|
| **TSU111**（ST） | 纳安常开精密 | **$900\text{ nA}$**（typ） | $150\text{ }\mu\text{V}$ | $0.8\text{ }\mu\text{V}/^\circ\text{C}$ | **$11.5\text{ kHz}$** | $100\text{ nV}/\sqrt{\text{Hz}}$ | $3.6\text{ }\mu\text{V}_{\text{pp}}$ |
| **OPA333**（TI） | 微功耗零漂斩波 | **$17\text{ }\mu\text{A}$**（typ） | **$10\text{ }\mu\text{V}$** | **$0.05\text{ }\mu\text{V}/^\circ\text{C}$** | $350\text{ kHz}$ | $55\text{ nV}/\sqrt{\text{Hz}}$ | **$1.1\text{ }\mu\text{V}_{\text{pp}}$**（无 $1/f$ 抬升） |
| **OPA320**（TI） | 宽带低噪精密驱动 | **$1.45\text{ mA}$**（typ） | $150\text{ }\mu\text{V}$ | $1.5\text{ }\mu\text{V}/^\circ\text{C}$ | **$20\text{ MHz}$** | **$7\text{ nV}/\sqrt{\text{Hz}}$** | $2.8\text{ }\mu\text{V}_{\text{pp}}$（@ $10\text{ kHz}$ $7\text{ nV}$） |

---

## 2. 不跳步信号链误差与信噪比手算算例

**场景**：单电源 $V_{DD} = 3.3\text{ V}$ 节点，调理满量程 $V_{\text{in,FS}} = 20\text{ mV}$、内阻 $R_S = 10\text{ k}\Omega$、最高有用频率 $f_{\text{sig}} = 100\text{ Hz}$ 的慢变传感器信号，采用同相放大电路设增益 $G = 1 + \frac{R_f}{R_g} = 1 + \frac{99\text{ k}\Omega}{1\text{ k}\Omega} = 100$（将 $20\text{ mV}$ 放大至 $2.0\text{ V}$），送入 $V_{\text{REF}} = 3.3\text{ V}$ 的 **16-bit ADC**（输出端 $1\text{ LSB} = \frac{3.3\text{ V}}{65536} = 50.35\text{ }\mu\text{V}$）。

我们来逐项对比**乱选廉价通用运放 LMV358**（$V_{OS,\max} = 7\text{ mV}, I_B = 250\text{ nA}, \text{GBW} = 1\text{ MHz}$）与**选零漂运放 OPA333**（$V_{OS,\max} = 10\text{ }\mu\text{V}, I_B = 70\text{ pA}, \text{GBW} = 350\text{ kHz}, e_n = 55\text{ nV}/\sqrt{\text{Hz}}$）并在输出端加一阶 RC 抗混叠滤波（截止频率 $f_c = 200\text{ Hz}$）的真实结果：

1. **直流偏移误差对比（RTO 输出端）**：
    - 若用 **LMV358**：仅初始失调放大 100 倍就达到 $100 \times 7\text{ mV} = \mathbf{700\text{ mV}}$（外加 $I_B R_S G = 250\text{ nA} \times 10\text{ k}\Omega \times 100 = 250\text{ mV}$），空载输出直接漂到近 $1\text{ V}$，吞掉整整 **$18\,800\text{ 个 LSB}$**！若偏置方向为负，单电源输出更是直接死锁在贴地饱和区，输入到 $+7\text{ mV}$ 之前 ADC 读数纹丝不动！
    - 换用 **OPA333**（考虑 $\Delta T = 50\text{ }^\circ\text{C}$ 温差）：

        $$V_{\text{err,DC,out}} = 100 \times \left(10\text{ }\mu\text{V} + 0.05\text{ }\mu\text{V}/^\circ\text{C} \times 50\text{ }^\circ\text{C} + 70\text{ pA} \times 10\text{ k}\Omega\right) = 100 \times (10 + 2.5 + 0.7)\text{ }\mu\text{V} = \mathbf{1.32\text{ mV}}$$

        未经单点校准前全温区最大直流误差仅占 $2.0\text{ V}$ 满量程的 **$0.066\%$**（约 $26\text{ LSB}$），上电做一次零点扣除后全温区温漂仅 **$250\text{ }\mu\text{V}$（$< 5\text{ LSB}$）**！

2. **宽带闭环裕度核验**：
    OPA333 在 $G = 100$ 下闭环带宽为 $f_{\text{cl}} = \frac{350\text{ kHz}}{100} = 3.5\text{ kHz}$。在信号最高频率 $f_{\text{sig}} = 100\text{ Hz}$ 处，一阶闭环滚降引入的幅度衰减误差为：

    $$1 - \frac{1}{\sqrt{1 + (100 / 3500)^2}} \approx \frac{1}{2}\left(\frac{1}{35}\right)^2 \approx 0.041\% \quad (\text{幅度失真极小，完全满足要求})$$

    *(反例：若在此 $G=100$ 电路中误选纳安运放 TSU111，$f_{\text{cl}} = \frac{11.5\text{ kHz}}{100} = 115\text{ Hz}$，在 $100\text{ Hz}$ 信号处幅度直接衰减 $-24\%$！)*

3. **输出总积分均方根噪声手算（含电阻热噪声）**：
    - 源电阻与反馈分压等效热噪声电阻 $R_{\text{eq}} = R_S + (R_f \parallel R_g) \approx 10\text{ k}\Omega + 0.99\text{ k}\Omega \approx 11\text{ k}\Omega$。在室温 $T = 300\text{ K}$（玻尔兹曼常数 $k_B = 1.38 \times 10^{-23}\text{ J/K}$）下，电阻约翰逊热噪声密度为：

        $$e_{n,R} = \sqrt{4 k_B T R_{\text{eq}}} = \sqrt{4 \times 1.38 \times 10^{-23} \times 300 \times 11\,000} \approx 13.5\text{ nV}/\sqrt{\text{Hz}}$$

    - 与 OPA333 自身输入电压噪声密度 $e_{n,\text{op}} = 55\text{ nV}/\sqrt{\text{Hz}}$ 正交合成：

        $$e_{n,\text{RTI}} = \sqrt{55^2 + 13.5^2} \approx 56.6\text{ nV}/\sqrt{\text{Hz}}$$

    - 经输出端 $f_c = 200\text{ Hz}$ 一阶 RC 抗混叠滤波器限制（等效砖墙噪声带宽 $\text{ENBW} = \frac{\pi}{2} f_c = 1.571 \times 200\text{ Hz} = 314.2\text{ Hz}$）：

        $$V_{n,\text{rms,out}} = G \cdot e_{n,\text{RTI}} \cdot \sqrt{\text{ENBW}} = 100 \times 56.6\text{ nV}/\sqrt{\text{Hz}} \times \sqrt{314.2\text{ Hz}} \approx 100.3\text{ }\mu\text{V}_{\text{rms}}$$

        折合 16-bit ADC 约 $2.0\text{ LSB}_{\text{rms}}$（峰峰值无闪烁噪声约 $6.6 \times 100.3\text{ }\mu\text{V} \approx 662\text{ }\mu\text{V}_{\text{pp}}$），与 $2.0\text{ V}$ 满量程相比信噪比 $\text{SNR} = 20\log_{10}\left(\frac{2.0 / \sqrt{2}}{100.3 \times 10^{-6}}\right) \approx 83.0\text{ dB}$。

---

## 3. 单电源轨到轨（RRIO）与 SAR ADC 驱动的三大硬件暗坑

### 3.1 “轨到轨输出（Rail-to-Rail Output）”永远碰不到真正的 $0\text{ V}$

数据手册标称“Rail-to-Rail Output”绝不意味着单电源供电（$V_{SS} = 0\text{ V}$）时输出能真正降到 $0.000\text{ V}$！CMOS 运放输出级漏源导通电阻 $R_{DS(\text{on})}$ 在带载时必然留有距轨饱和死区（例如 OPA333 带 $10\text{ k}\Omega$ 负载时输出最低只能下探到 **$30\text{–}50\text{ mV}$**，最高只能到 $V_{DD} - 50\text{ mV}$）[1]。
**工程铁律**：单电源零点传感器（如 $0\text{ A}$ 电流或 $0\text{ Pa}$ 表压对应 $0\text{ V}$ 输入）放大电路**严禁将输出零点设在 $0\text{ V}$**，必须注入 $100\text{–}200\text{ mV}$ 固定零点抬升偏置电压（或使用如 TI LM7705 超低噪 $-0.232\text{ V}$ 微型电荷泵给运放负电源脚供电），确保传感器真实 $0$ 点完全落在运放高线性区内！

### 3.2 轨到轨输入（RRI）的“共模交越失真台阶”

普通轨到轨输入运放为了覆盖从 $0\text{ V}$ 到 $V_{DD}$ 的全共模输入范围，内部并联了一对 **PMOS 输入差分管（负责低共模区 $0 \sim V_{DD}-1.3\text{ V}$）** 和一对 **NMOS 输入差分管（负责高共模区 $V_{DD}-1.1\text{ V} \sim V_{DD}$）**。当同相放大器的输入电压扫过 **$V_{DD} - 1.2\text{ V}$（$3.3\text{ V}$ 系统约 $2.1\text{ V}$）的交越切换区**时，主控权从 PMOS 对移交给 NMOS 对，两对管子原本截然不同的失调电压 $V_{OS}$ 会发生几百微伏到几毫伏的突变跳变，直接在正弦波或线性斜坡上刻出一道非线性折痕！
**规避方案**：① 改用反相拓扑固定共模电位不变；② 把同相输入最大幅度限制在 $< V_{DD} - 1.4\text{ V}$，靠闭环增益把输出放大到满幅；③ 选用内部集成片上电荷泵、全程只用单一差分对实现零交越失真的运放（如 **TI OPA320 / OPA388** 或 **ADI ADA4505**）[4]。

### 3.3 运放直连电容与 SAR ADC 采样开关自激振荡

绝不能把运放输出端不串电阻直接怼一颗 $10\text{ nF}\text{–}100\text{ nF}$ 滤波电容！大容性负载 $C_L$ 与运放闭环输出阻抗 $R_o$ 会在环路增益穿越 $0\text{ dB}$ 前引入第二个附加极点 $f_{p2} = \frac{1}{2\pi R_o C_L}$，瞬间吃光相位裕度导致运放产生几百 kHz 自激振荡。驱动 MCU 片内 SAR ADC（内部采样保持电容 $C_{\text{SH}} \approx 5\text{–}20\text{ pF}$，每次采样闭合瞬间抽取高频电荷尖峰）的标准接口必须插入 **隔离电阻 $R_{\text{iso}}$ + 电荷桶电容 $C_{\text{bucket}}$**[5]：

```text
传感器调理运放输出 ──[ R_iso: 47 ~ 220 Ohm ]──+──> MCU SAR ADC 输入引脚 (AINx)
                                             |
                                    [ C_bucket: 1 nF ~ 10 nF C0G ]  (取 >= 20 * C_SH，瞬态电荷全由它就近供给!)
                                             |
                                            GND
```
其中 $C_{\text{bucket}} \ge 20 C_{\text{SH}}$ 保证采样开关合闸瞬间的电荷分享跌落 $< \frac{1}{20}$，再由 $R_{\text{iso}} C_{\text{bucket}}$ 在 ADC 采集窗口时间 $t_{\text{ACQ}}$ 内补齐至 $\frac{1}{2}\text{ LSB}$ 精度（要求采集时间 $t_{\text{ACQ}} \ge \ln(2^{N+1}) \cdot R_{\text{iso}} C_{\text{SH}}$，但外部RC时间常数还须小于采样间隔的 $1/10$ 以免相邻转换记忆残留）[5]。

---

## 4. 失效边界与选型速查矩阵

| 传感前端类型 | 首选拓扑与核心约束 | 推荐器件代表 | 严禁踩入的失效边界 |
|--------------|--------------------|--------------|--------------------|
| **电化学气体 / 光电二极管 / pH 计** | 跨阻放大器（TIA）或同相高阻缓冲；要求 $I_B \le 10\text{ pA}$ | TI LMP7721（$3\text{ fA}$）、OPA320、ST TSU111 | 严禁选双极型运放；高阻输入焊盘必须加**等电位保护环（Guard Ring）**并彻底洗板除助焊剂，否则潮湿 FR-4 板面纳安级漏电远大于芯片 $I_B$[3] |
| **热电偶 / 应变桥 / 精密分流器** | 零漂斩波运放或三运放 INA；要求 $V_{OS} \le 25\text{ }\mu\text{V}$ 且无 $1/f$ 噪声 | TI OPA333 / OPA388、INA333、ADI ADA4528 | 斩波运放在内部开关频率（如 $50\text{–}150\text{ kHz}$）处存在微弱斩波电荷注入毛刺，后级必须挂一阶 RC 低通滤除高频斩波伪影 |
| **压电振动 / 超声 / 驻极体麦** | 交流耦合虚地（$V_{DD}/2$）同相/电荷放大；要求 $\text{GBW} \ge 10 G f_{\max}$ 且低 $e_n$ | TI OPA320（$20\text{ MHz}, 7\text{ nV}/\sqrt{\text{Hz}}$） | 纽扣电池常开供电撑不住毫安级 $I_Q$，必须利用使能引脚（如 `OPA320S` 关断态 $< 1\text{ }\mu\text{A}$）与采样定时器联动做占空比脉冲供电 |

---

## 参考文献

1. Texas Instruments, *OPA333, OPA2333 $1.8\text{ V}$, MicroPower, CMOS Operational Amplifiers, Zero-Drift Series*, Datasheet SBOS351G, Rev. G, Dec. 2015.
2. STMicroelectronics, *TSU111 Nanopower ($900\text{ nA}$), High Accuracy ($150\text{ }\mu\text{V}$) $5\text{ V}$ CMOS Operational Amplifier*, Datasheet DS9508, Rev. 6, Jun. 2019.
3. Analog Devices, *Photodiode Monitoring with Op Amps*, Tutorial MT-059, 2009; and *Op Amp Input Bias Current*, Tutorial MT-038, 2008.
4. Texas Instruments, *OPA320, OPA2320 Precision, $20\text{ MHz}$, $0.9\text{ pA}$, Low-Noise, RRIO CMOS Operational Amplifier with Shutdown*, Datasheet SBOS513F, Rev. F, Dec. 2016.
5. Texas Instruments, * buffering SAR ADCs: Choosing R and C Values for the RC Charge-Bucket Filter*, Analog Engineer's Circuit SBOA268A, 2019.
