---
schema_version: '1.0'
id: signal-conditioning-amplifier-filter
title: 传感器信号调理放大与滤波电路设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - instrumentation-amplifier-ina
  - anti-aliasing-filter-design
  - op-amp-selection-iot-sensor
tags:
  - 信号调理
  - 仪表放大器
  - 抗混叠
  - 滤波
  - 传感器前端
  - 增益
  - ADC
---
# 传感器信号调理放大与滤波电路设计

绝大多数物理传感器的原始输出都无法直接喂给 MCU 片上或独立 ADC：压阻压力电桥满量程差分输出仅 $10\sim 30\text{ mV}$ 且骑在 $1.65\text{ V}$ 共模直流电平上；MEMS 压电振动加速度计输出阻抗高达数兆欧且带正负双极性摆幅；工业现场几十米电缆上叠加着数伏的 $50\text{ Hz}$ 共模工频与电机 PWM 高频尖峰。若直接接入 $0\sim 3.3\text{ V}$ 单电源 12-bit SAR ADC（$1\text{ LSB} = 0.806\text{ mV}$），$10\text{ mV}$ 满量程信号总共只占 12 个码字，负半周被钳位削顶，高于奈奎斯特频率 $f_s/2$ 的开关噪声还会折叠进基带成为任何数字滤波器都无法剥离的假信号。

模拟信号调理链的核心职责，是在有限功耗与器件误差预算下完成**高共模抑制差分放大、单电源电平移位、抗混叠低通滤波以及 SAR 采样电容瞬态电荷驱动**。本文剖析三运放仪表放大器（INA）的共模-输出金刚石边界与 `REF` 引脚阻抗陷阱，推导二阶有源抗混叠滤波器与 ADC 反冲 RC 缓冲桶参数，并走完一套端到端信号链误差与信噪比手算预算。

---

## 1. 三运放仪表放大器（INA）机制与两大单电源设计陷阱

### 1.1 三运放拓扑如何同时获得高输入阻抗与高共模抑制比（CMRR）

单个运放构成的四电阻差分减法器输入阻抗低（几十 $\text{k}\Omega$，会拉偏传感器桥路），且增益电阻 $0.1\%$ 的失配就会把 CMRR 限制在 $54\sim 60\text{ dB}$。经典三运放仪表放大器将功能拆为两级：

```text
  V_IN+ ----->(+) \
                   A1 >---+---[ R_1 ]---+---(+) \
          +---(-) /       |             |        A3 >---> V_OUT
          |               |          [ R_2 ]  +-(-) /
        [R_G]          [R_F]            |     |
          |               |            GND    +---[ R_2 ]---+
          |            [R_F]                                |
          |               |                                 |
          +---(-) \       |                                 |
                   A2 >---+---[ R_1 ]---+-------------------+
  V_IN- ----->(+) /                     |
                                     [ R_1 ]  (注: 减法级四电阻 R_1=R_2 片内激光修调至 <0.01%)
                                        |
                                      V_REF   (低阻缓冲基准输入!)
```

1. **第一级（双同相缓冲差动放大 $A_1, A_2$）**：输入信号直接进同相端，输入阻抗达 $\text{G}\Omega$ 级。对于共模电压 $V_{\text{CM}}$，$R_G$ 两端电位相等无电流流过，**共模增益严格等于 $1$**；对于差模电压 $V_{\text{diff}} = V_{\text{IN+}} - V_{\text{IN-}}$，增益为 $1 + \frac{2 R_F}{R_G}$。因此第一级不靠电阻匹配，仅靠纯增益比就把信共比（CMRR）直接提升了 $20\log_{10}\left(1 + \frac{2R_F}{R_G}\right)$！
2. **第二级（片内激光修调单位增益减法器 $A_3$）**：消去第一级透传的共模电压并叠加参考电平 $V_{\text{REF}}$，总传递函数为：

    $$
    V_{\text{OUT}} = G \cdot \left(V_{\text{IN+}} - V_{\text{IN-}}\right) + V_{\text{REF}}
    $$

**警惕不同型号芯片内部 $2 R_F$ 常数的差异**（混用公式会导致增益翻倍直接饱和）：
- **TI INA333 / INA826**：$2 R_F = 100\text{ k}\Omega \implies G = 1 + \frac{100\text{ k}\Omega}{R_G}$；
- **ADI AD620 / AD8221**：$2 R_F = 49.4\text{ k}\Omega \implies G = 1 + \frac{49.4\text{ k}\Omega}{R_G}$；
- **TI INA128 / INA129**：$2 R_F = 50\text{ k}\Omega \implies G = 1 + \frac{50\text{ k}\Omega}{R_G}$。

### 1.2 陷阱一：`REF` 引脚直接接分压电阻导致 CMRR 雪崩

单电源处理正负双极性信号（如交流振动或热电偶负温）时，常需将 $V_{\text{REF}}$ 偏置在 $V_{\text{DD}}/2 = 1.65\text{ V}$。新手常直接用两颗 $10\text{ k}\Omega$ 电阻从 $3.3\text{ V}$ 分压接入 INA 的 `REF` 引脚——**这会直接摧毁整个仪表放大器的共模抑制比**！

**定量推导**：`REF` 引脚直接连在片内减法器 $A_3$ 同相分压支路的下端电阻 $R_1$（在 INA333 中 $R_1 = R_2 = 100\text{ k}\Omega$；在 AD620 中为 $10\text{ k}\Omega$）。两颗 $10\text{ k}\Omega$ 分压电阻的戴维南等效内阻 $R_{\text{src}} = 5\text{ k}\Omega$ 串联进了单侧桥臂，造成片内精密激光修调电阻出现 $\frac{\Delta R}{R_1} = \frac{5\text{ k}\Omega}{100\text{ k}\Omega} = 5\%$ 的严重失配！此时第二级减法器的 CMRR 崩塌为：

$$
\text{CMRR}_{A_3} \approx 20\log_{10}\left(\frac{2 R_1}{R_{\text{src}}}\right) = 20\log_{10}\left(\frac{200\text{ k}\Omega}{5\text{ k}\Omega}\right) = 32.0\text{ dB}
$$

原本手册标称 $100\text{ dB}$ 的芯片瞬间退化成 $32\text{ dB}$！若要维持 $100\text{ dB}$ 以上的减法级 CMRR，要求 $\frac{R_{\text{src}}}{2 R_1} < 10^{-5}$，即 **`REF` 驱动源阻抗必须 $< 2\text{ }\Omega$**——在全频段内**必须加一颗单位增益运放电压跟随器缓冲后**再驱动 `REF` 引脚。

### 1.3 陷阱二：输入共模 vs 输出摆幅“金刚石图（Diamond Plot）”内部节点饱和

在单电源（$\text{V-} = 0\text{ V},\; \text{V+} = 3.3\text{ V}$）供电下，即便输入信号在 $0\sim 3.3\text{ V}$ 内、期望输出 $V_{\text{OUT}}$ 也在 $0.2\sim 3.1\text{ V}$ 内，电路依然可能输出死区削顶！
原因在于内部第一级运放 $A_1, A_2$ 的输出电位分别为：

$$
V_{A1} = V_{\text{CM}} + G_1 \cdot \frac{V_{\text{diff}}}{2}, \qquad V_{A2} = V_{\text{CM}} - G_1 \cdot \frac{V_{\text{diff}}}{2}
$$

**反例验算**：把一端接地的热电偶直接接入单电源 INA333（此时 $V_{\text{CM}} = 0\text{ V}$），设第一级增益 $G_1 = 100$，热电偶输入正温差 $V_{\text{diff}} = +20\text{ mV}$，即便把 `REF` 抬到 $1.65\text{ V}$ 期望输出 $1.65 + 2.0 = 3.65\text{ V}$（或设 $G_1=50$ 期望输出 $2.65\text{ V}$），内部节点 $V_{A2} = 0\text{ V} - 50 \times 10\text{ mV} = -0.50\text{ V}$——**试图摆到负电压的 $A_2$ 直接撞死在 $0\text{ V}$ 地轨上**，最终输出严重失真！
**硬规则**：单电源接地或悬空传感器（热电偶、浮动电极）必须在输入端通过高阻偏置电阻将输入共模电压 $V_{\text{CM}}$ 锚定到 $V_{\text{DD}}/2$，并严格代入厂商提供的 $V_{\text{CM}}\text{–}V_{\text{OUT}}$ 金刚石边界工具（如 TI Analog Engineer's Calculator / ADI Diamond Plot Tool）校验。

---

## 2. 抗混叠有源滤波与 SAR ADC 采样电荷反冲（Kickback）设计

### 2.1 抗混叠滤波器阶数与截止频率 $f_c$ 计算

设信号最高有用频率为 $f_{\text{sig}}$，ADC 采样率为 $f_s$。第一奈奎斯特混叠折叠区始于 $f_{\text{alias}} = f_s - f_{\text{sig}}$（任何高于 $f_s - f_{\text{sig}}$ 的带外噪声都会折叠进 $[0, f_{\text{sig}}]$ 通带）。若要求混叠频段至少被压低 $A_{\text{stop}}\text{ (dB)}$（对 $N$-bit 系统若需带外满幅干扰压到 $1\text{ LSB}$ 以下，常取 $40\sim 72\text{ dB}$），$M$ 阶巴特沃斯低通滤波器需满足：

$$
A(f_{\text{alias}}) = 10\log_{10}\left[1 + \left(\frac{f_s - f_{\text{sig}}}{f_c}\right)^{2M}\right] \ge A_{\text{stop}}
$$

**对比拓扑选择**：
- **二阶 Sallen-Key（同相单位增益）**：不反相、输入阻抗高，适合传感器中低频；但在极高频（运放开环输出阻抗随频率上升变成感性）存在**高频馈通（Feedthrough）**，超过几兆赫兹衰减反而回升。
- **二阶多路反馈（MFB，反相拓扑）**：反相虚地结构彻底没有高频电容跨接馈通，高频阻带衰减扎实，适合高速 ADC 前置驱动；若需要线性相位无阶跃过冲（保护脉冲波形包络），则取**贝塞尔（Bessel，$Q = 0.577$）**极点配置替代巴特沃斯（$Q = 0.707$）。

### 2.2 SAR ADC 开关电容反冲 RC 电荷桶（Charge Bucket）计算

SAR ADC 在进入采集期（Acquisition Phase，$t_{\text{acq}}$）瞬间，内部采样开关突然闭合，将放空的采样保持电容 $C_{\text{SH}}$（典型 $10\sim 45\text{ pF}$）并接到运放输出端，吸取一团高频尖峰电荷。若运放输出直接硬连 ADC 输入脚，运放有限带宽来不及在几百纳秒内吐出电荷，甚至会被容性负载诱发振铃，导致 16-bit 采样建立失败。

必须在运放与 SAR ADC 引脚之间插入一对隔离电阻 $R_{\text{iso}}$ 与电荷储能桶电容 $C_{\text{filt}}$：

```text
  有源滤波器运放输出 --->---[ R_iso ]---+---> SAR ADC AIN (内部开关 S_acq + C_SH)
                                        |
                                    [ C_filt ]  (C0G 电容, C_filt >= 20 * C_SH)
                                        |
                                       AGND
```

**参数双约束方程**：
1. **瞬间压降靠电荷桶限制在半个到几个 LSB 以内（余量由运放在 $t_{\text{acq}}$ 内补齐）**：取 $C_{\text{filt}} \ge 20 \, C_{\text{SH}}$，开关闭合瞬间电容电荷重分配引起的初始电压跌落仅为 $\Delta V_0 \le \frac{C_{\text{SH}}}{C_{\text{filt}}} V_{\text{FS}} = 5\%\, V_{\text{FS}}$。
2. **$R_{\text{iso}} C_{\text{filt}}$ 时间常数必须在采集窗口 $t_{\text{acq}}$ 内建立至 $< \frac{1}{2}\text{ LSB}$**：
    由于初始压降已由 $C_{\text{filt}}$ 缩小了 $\frac{C_{\text{SH}}}{C_{\text{filt}}}$ 倍，在 $t_{\text{acq}}$ 结束时残余建立误差需满足：

    $$
    \frac{C_{\text{SH}}}{C_{\text{filt}}} \cdot e^{-t_{\text{acq}} / (R_{\text{iso}} C_{\text{filt}})} \le \frac{1}{2^{N+1}} \implies R_{\text{iso}} C_{\text{filt}} \le \frac{t_{\text{acq}}}{\ln\left(2^{N+1} \cdot \frac{C_{\text{SH}}}{C_{\text{filt}}}\right)}
    $$

---

## 3. 端到端信号链手算算例：工业压电/MEMS 振动监测前端（16-bit SAR）

### 3.1 系统输入与目标

- **传感器输出**：工业轴承双极性模拟振动传感器，灵敏度 $10\text{ mV}/g$，测量量程 $\pm 15\text{ }g \implies$ 差分峰值 $\pm 150\text{ mV}$（满幅跨度 $300\text{ mV}_{\text{PP}}$），信号有用带宽 $10\text{ Hz}\sim 2.0\text{ kHz}$。
- **ADC 参数**：16-bit 单电源 SAR ADC（如 ADS8866，$V_{\text{REF}} = 3.300\text{ V}$，$1\text{ LSB} = \frac{3.3\text{ V}}{65\,536} = 50.35\text{ }\mu\text{V}$），采样率 $f_s = 20\text{ kSPS}$，其中转换时间 $t_{\text{conv}} = 8.8\text{ }\mu\text{s}$，可用采集建立时间 **$t_{\text{acq}} = 50\text{ }\mu\text{s} - 8.8\text{ }\mu\text{s} = 41.2\text{ }\mu\text{s}$**，内部采样电容 $C_{\text{SH}} = 30\text{ pF}$。

### 3.2 四步参数设计与噪声预算手算

**第 1 步：增益分配与单电源电平偏置**
为留出 $10\%$ 过载与运放轨到轨余量，设 ADC 目标摆幅为 $0.165\text{ V}\sim 3.135\text{ V}$（总跨度 $2.97\text{ V}_{\text{PP}}$，中点偏置 $V_{\text{REF, mid}} = 1.650\text{ V}$）：

$$
G = \frac{2.97\text{ V}}{0.300\text{ V}} = 9.90 \implies \text{取标准增益 } G = 10.0\text{ V/V}
$$

选用低功耗零漂 INA333（$\text{GBW}$ 在 $G=10$ 时带宽 $35\text{ kHz} \gg 2\text{ kHz}$），外部增益电阻：

$$
R_G = \frac{100\text{ k}\Omega}{G - 1} = \frac{100\text{ k}\Omega}{9} = 11.11\text{ k}\Omega \quad (\text{选 } 11.0\text{ k}\Omega,\; 0.1\%,\; 15\text{ ppm}/^\circ\text{C} \implies G = 10.09)
$$

用半颗 OPA2333 缓冲分压点 $1.650\text{ V}$ 驱动 INA333 的 `REF` 引脚（闭环输出阻抗 $< 0.5\text{ }\Omega$，保证减法级 CMRR $> 100\text{ dB}$）。此时 $\pm 150\text{ mV}$ 输入映射至 $1.650 \pm 1.514\text{ V} = [0.136\text{ V},\; 3.164\text{ V}]$，完全在轨内。

**第 2 步：二阶巴特沃斯 Sallen-Key 抗混叠滤波器设计**
取截止频率 $f_c = 2.5\text{ kHz}$（保证 $2.0\text{ kHz}$ 处幅度滚降温和，在混叠边界 $f_s - f_{\text{sig}} = 18.0\text{ kHz}$ 处提供 $40\log_{10}(18.0 / 2.5) = 34.3\text{ dB}$ 衰减，配合后级 RC 桶额外一阶极点合计 $> 43\text{ dB}$）。
令单位增益 Sallen-Key 中 $R_1 = R_2 = R$，巴特沃斯 $Q = \frac{1}{\sqrt{2}}$ 要求 $C_1 = 2 C_2$，且 $f_c = \frac{1}{2\pi R \sqrt{C_1 C_2}} = \frac{1}{2\pi \sqrt{2} R C_2}$：
选标准 C0G 电容 **$C_2 = 2.2\text{ nF}$**，**$C_1 = 4.7\text{ nF}$**（接近 $2.14:1$），反算电阻：

$$
R = \frac{1}{2\pi \times 2500\text{ Hz} \times \sqrt{4.7\text{ nF} \times 2.2\text{ nF}}} = 19.80\text{ k}\Omega \quad (\text{选标准 E96 精密电阻 } 20.0\text{ k}\Omega,\; 1\%)
$$

实际截止频率 $f_c = 2.475\text{ kHz}$，$Q = \frac{1}{2}\sqrt{\frac{4.7}{2.2}} = 0.731$。驱动运放用另一半较宽带的 OPA320（$\text{GBW} = 20\text{ MHz} > 100 f_c$，且低输出阻抗适合驱动 SAR）。

**第 3 步：SAR 反冲 RC 电荷桶参数校验**
- 选 $C_{\text{filt}} = 1.0\text{ nF}$（C0G，等于 $33.3 \times C_{\text{SH}}$）。
- 代入 16-bit 建立不等式（$N=16, t_{\text{acq}} = 41.2\text{ }\mu\text{s}$）：

    $$
    \ln\left(2^{17} \times \frac{30\text{ pF}}{1000\text{ pF}}\right) = \ln(3932.2) = 8.277 \implies R_{\text{iso}} \le \frac{41.2\text{ }\mu\text{s}}{8.277 \times 1.0\text{ nF}} = 4.98\text{ k}\Omega
    $$

- 选取 **$R_{\text{iso}} = 330\text{ }\Omega$**（时间常数 $\tau = 0.33\text{ }\mu\text{s}$，在 $41.2\text{ }\mu\text{s}$ 内经历 $124\tau$ 彻底建立至零残差，同时形成 $f_{\text{RC}} = 482\text{ kHz}$ 高频噪声吸收池并稳定 OPA320 容性负载相位裕度）。

**第 4 步：全链路输出总噪声（RTO）与系统真实信噪比核算**
二阶巴特沃斯滤波器的等效噪声带宽 $\text{ENB} = 1.11 \times f_c = 1.11 \times 2.475\text{ kHz} = 2.747\text{ kHz}$（$\sqrt{\text{ENB}} = 52.4\text{ }\sqrt{\text{Hz}}$）：
- **前级 INA333 贡献**（$G=10$ 时输入电压噪声密度 $e_{n,\text{in}} = 50\text{ nV}/\sqrt{\text{Hz}}$，输出级噪声 $e_{n,\text{out}} = 250\text{ nV}/\sqrt{\text{Hz}}$）：

    $$
    V_{n,\text{INA}} = \sqrt{(10 \times 50)^2 + 250^2}\text{ nV}/\sqrt{\text{Hz}} \times 52.4\text{ }\sqrt{\text{Hz}} = 559\text{ nV}/\sqrt{\text{Hz}} \times 52.4 = 29.3\text{ }\mu\text{V}_{\text{RMS}}
    $$

- **滤波级电阻（两颗 $20\text{ k}\Omega$ 热噪声 $25.7\text{ nV}/\sqrt{\text{Hz}}$）与 OPA320（$7\text{ nV}/\sqrt{\text{Hz}}$）贡献**：

    $$
    V_{n,\text{filt}} = \sqrt{25.7^2 + 7^2} \times 52.4 = 1.40\text{ }\mu\text{V}_{\text{RMS}}
    $$

- **ADS8866 自身量化与转换噪声**（手册典型 $\text{SNR} = 93\text{ dB}$，满度 $3.3\text{ V}_{\text{PP}}$ 对应均方根满度 $1.167\text{ V}_{\text{RMS}}$）：

    $$
    V_{n,\text{ADC}} = 1.167\text{ V} \times 10^{-93/20} = 26.1\text{ }\mu\text{V}_{\text{RMS}}
    $$

- **全链路合成均方根噪声与系统有效 ENOB**：

    $$
    V_{n,\text{sys}} = \sqrt{29.3^2 + 1.4^2 + 26.1^2} = 39.3\text{ }\mu\text{V}_{\text{RMS}} < 1\text{ LSB } (50.35\text{ }\mu\text{V})
    $$

    对于 $3.027\text{ V}_{\text{PP}}$（即 $1.070\text{ V}_{\text{RMS}}$）满幅正弦信号，全系统信噪比 $\text{SNR}_{\text{sys}} = 20\log_{10}(1.070\text{ V} / 39.3\text{ }\mu\text{V}) = 88.7\text{ dB}$，系统真实 $\text{ENOB} = (88.7 - 1.76)/6.02 = \mathbf{14.4\text{ bits}}$！若需要压榨到 $15.3\text{ bits}$，只需把第一级 $50\text{ nV}/\sqrt{\text{Hz}}$ 的微功耗 INA333（$I_Q = 50\text{ }\mu\text{A}$）换为 $7\text{ nV}/\sqrt{\text{Hz}}$ 的 INA828（代价是 $I_Q$ 升至 $650\text{ }\mu\text{A}$）。

---

## 4. 工程失效边界

1. **CMRR 随频率 $-20\text{ dB/dec}$ 滚降**：数据手册首页醒目标注的“$\text{CMRR} = 100\text{ dB}$”几乎都是直流或 $60\text{ Hz}$ 下的指标！到了 $10\text{ kHz}\sim 100\text{ kHz}$ 的变频器载波频段，绝大多数低功耗 INA 的 CMRR 已跌落至 $40\sim 50\text{ dB}$。因此必须在 INA 输入引脚**之前**放置差模电容 $C_{\text{DIFF}} \ge 10 C_{\text{CM}}$ 的无源 RFI 低通滤波器，先把高频共模拒之门外。
2. **忘记提供输入偏置电流（$I_B$）直流通路**：交流耦合电容隔离或悬空热电偶直接接 INA 的 `IN+`/`IN-` 而不加对地/对 $V_{\text{CM}}$ 的兆欧级偏置泄放电阻，运放输入端纳安级偏置电流 $I_B$ 会持续给耦合电容充电，几秒到几分钟后输入共模电压漂出电源轨，输出彻底锁死饱和。
3. **保护钳位二极管高温漏电污染高阻源**：输入端若用普通肖特基二极管（如 BAT54）上下钳位到 $3.3\text{ V}$ 与 $\text{GND}$，在 $85^\circ\text{C}$ 高温机柜内 BAT54 反向漏电流飙升至 $10\sim 50\text{ }\mu\text{A}$，流经 $20\text{ k}\Omega$ 源内阻直接产生 $0.2\sim 1.0\text{ V}$ 的灾难性直流偏移！高阻模拟输入保护必须采用超低漏电二极管（如 BAV199，$85^\circ\text{C}$ 下漏电 $< 3\text{ nA}$）或低电容专用模拟端口 TVS。
4. **远距离地电位差超过电源轨必须上电气隔离**：当现场两端接地点存在 $> 2\text{ V}$ 工频或数十伏浪涌地电位差时，单靠非隔离 INA 必烧毁或超共模范围。此时应切分隔离域：模拟侧用隔离式 $\Sigma\Delta$ 调制器/隔离运放（如 TI AMC1311 / ADI ADuM3190），或先在前端就近用本地 ADC 数字化后再经数字电容/磁隔离器（如 ISO7741 / ADuM1401）加隔离 DC-DC 传回主控。

---

## 参考文献

1. Kitchin, C., & Counts, L. *A Designer's Guide to Instrumentation Amplifiers*, 3rd ed., Analog Devices, 2006.
2. Kay, A. *Operational Amplifier Noise: Techniques and Tips for Analyzing and Reducing Noise*, Newnes / Elsevier, 2012.
3. Texas Instruments. *INA333 Micro-Power (50 uA), Zero-Drift, Rail-to-Rail Out Instrumentation Amplifier Datasheet* (SBOS445C), 2015; *ADS8866 16-Bit, 100-kSPS, Serial Interface SAR ADC Datasheet* (SBAS584B), 2019.
4. Kugelstadt, T. *Active Filter Design Techniques*, in *Op Amps for Everyone* (SLOD006B), Chapter 16, Texas Instruments, 2002.
5. Downs, R., & Oljaca, M. *Designing SAR ADC Drive Circuitry, Part I–III*, Texas Instruments Analog Zone / Precision Hub Technical Articles, 2016.
