---
schema_version: '1.0'
id: esd-protection-circuit-design
title: ESD静电防护电路设计与TVS选型
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 18
prerequisites:
  - emc-fundamentals-iot-device
  - decoupling-capacitor-placement
tags:
  - ESD
  - TVS
  - IEC61000-4-2
  - HBM
  - CDM
  - 静电防护
  - PCB布局
---

# ESD静电防护电路设计与TVS选型

北方干燥冬季里，运维人员手握着 USB 线或金属外壳碰了一下物联网设备接口，指尖放出的 $8\text{ kV}$ 静电脉冲在不到 **$1\text{ 纳秒}$** 内冲入电路板，瞬间峰值电流高达 **$30\text{ A}$**。如果工程师误以为“芯片数据手册写着内置 $2\text{ kV}$ HBM ESD 保护，所以外围省掉 TVS 管也能扛”，整颗 MCU 或 PHY 芯片的栅氧层会在第一次静电枪接触测试中当场击穿短路。

**系统级 ESD 防护电路设计**的核心，是用一颗恰当选型且紧贴接口摆位的**瞬态电压抑制二极管（TVS）**，在亚纳秒级时间内为数十安培的静电洪流开辟一条极低阻抗的入地泄放通道，同时把残留在被保护芯片引脚上的钳位电压死死压在芯片耐压红线之下。

---

## 1. 为什么芯片内置 $2\text{ kV}$ HBM 防护完全扛不住系统级 IEC 61000-4-2？

芯片手册首页写的 `ESD HBM 2 kV`（人体模型，JEDEC JS-001）仅仅保护芯片在无尘车间贴片焊接流转阶段，其等效放电网络是 $100\text{ pF}$ 电容经 **$1500\text{ }\Omega$** 串联电阻放电——$2\text{ kV}$ 下的峰值电流只有微不足道的 $I_{\text{peak}} = 2000 / 1500 = \mathbf{1.33\text{ A}}$，上升沿慢达 $2\text{–}10\text{ ns}$！

而整机认证强制考核的 **IEC 61000-4-2 系统级静电测试** 采用 $150\text{ pF}$ 电容经仅 **$330\text{ }\Omega$** 放电，且波形前端叠加极快的高频寄生放电尖峰（上升时间 **$t_r = 0.7\text{–}1.0\text{ ns}$**）：

| IEC 61000-4-2 等级 | 接触放电电压 | 空气放电电压 | **首个尖峰峰值电流 $I_{\text{peak}}$** | $30\text{ ns}$ 处电流 | 典型对应场景 |
|--------------------|--------------|--------------|---------------------------------------|---------------------|--------------|
| Level 1 / 2 | $\pm 2\text{ kV}$ / $\pm 4\text{ kV}$ | $\pm 2\text{ kV}$ / $\pm 4\text{ kV}$ | $7.5\text{ A}$ / $15.0\text{ A}$ | $4\text{ A}$ / $8\text{ A}$ | 受控机房消费级最低基线 |
| **Level 3** | **$\pm 6\text{ kV}$** | **$\pm 8\text{ kV}$** | **$22.5\text{ A}$** | $12\text{ A}$ | 普通商用室内设备 |
| **Level 4** | **$\pm 8\text{ kV}$** | **$\pm 15\text{ kV}$** | **$30.0\text{ A}$** | **$16\text{ A}$** | **工业现场、户外及高可靠消费终端必过红线** |

$8\text{ kV}$ 接触放电的峰值电流（$30\text{ A}$）是芯片 $2\text{ kV}$ HBM 承受能力（$1.33\text{ A}$）的 **$22.5\text{ 倍}$**，脉冲能量高出两个数量级——任何暴露在机壳外部的接口（USB、RS-485、以太网、按键、SIM 卡座、外部天线馈点）都**必须独立配置板级外部 TVS 保护**。

---

## 2. TVS 选型五大核心参数与残压/分流手算算例

选型 TVS 二极管绝不能只看“最大工作电压 $V_{\text{RWM}}$ 匹配就行”，决定能否真保住后端昂贵 SoC 的是以下五个参数（基于传输线脉冲 **TLP** 实测曲线）：
1. **反向截止工作电压 $V_{\text{RWM}}$**：必须严格**高于**信号线正常最高工作电压（例如 $3.3\text{ V}$ 逻辑信号选 $V_{\text{RWM}} = 3.3\text{ V}$ 或 $3.6\text{ V}$；$5\text{ V}$ USB `VBUS` 选 $5.0\text{–}5.5\text{ V}$；RS-485 总线须覆盖 $-7\text{ V}\text{ 至 }+12\text{ V}$ 非对称共模范围，专选如 SM712！）；
2. **雪崩击穿电压 $V_{\text{BR}}$** 与 **动态内阻 $R_{\text{dyn}}$**：导通后 TVS 两端的真实瞬时钳位电压由 TLP 线性模型决定：

    $$
    V_{\text{clamp}}(I_{\text{ESD}}) = V_{\text{hold/BR}} + I_{\text{ESD}} \cdot R_{\text{dyn}}
    $$

    （现代深回扫 Snap-Back TVS 如 TI TPD1E05U06 / Nexperia PESD5V0X1UL，触发后先电压回弹至较低的维持电压 $V_{\text{hold}}$，在 $16\text{ A}$ 冲击下钳位残压低至 **$7\text{–}10\text{ V}$**，远优于普通老式 $V_C > 20\text{ V}$ 的廉价硅雪崩管！）；
3. **结电容 $C_j$（高速信号线生死红线）**：若把一颗 $C_j = 50\text{ pF}$ 的电源级 TVS 焊在 USB 2.0 High-Speed（$480\text{ Mbps}$）或 $2.4\text{ GHz}$ 天线射频线上，高频信号直接对地短路眼图闭合！选型电容上限如下：
    - 电源轨 / 低速按键 / 继电器：$C_j$ 不限（几十至几百 $\text{pF}$ 反而有助滤噪）；
    - UART / I²C / CAN / RS-485：$C_j \le 15\text{–}30\text{ pF}$；
    - USB 2.0 HS ($480\text{ Mbps}$) / 百兆千兆以太网：**$C_j \le 1.0\text{–}3.0\text{ pF}$**；
    - USB 3.0 ($5\text{ Gbps}$) / HDMI / $2.4\text{–}5\text{ GHz}$ 射频天线：**$C_j \le 0.2\text{–}0.5\text{ pF}$**！

### 不跳步手算算例：为什么必须在 TVS 与 MCU 引脚之间串一颗 $R_{\text{iso}}$ 限流电阻？

设一条 $3.3\text{ V}$ 外部按键/低速传感器信号线遭遇 IEC 61000-4-2 Level 4 **$8\text{ kV}$ 接触放电（$16\text{ A}$ @ $30\text{ ns}$）**。外部选用了 $V_{\text{BR}} = 6.0\text{ V},\; R_{\text{dyn}} = 0.40\text{ }\Omega$ 的常规 TVS，而被保护 MCU IO 内部钳位二极管在 $V_{\text{DD}} + 0.7 = 4.0\text{ V}$ 处就会抢先导通，且内部小二极管最大只能扛住 $I_{\text{IC,max}} = 2.0\text{ A}$（内阻 $R_{\text{IC}} \approx 1.0\text{ }\Omega$）：
- **若不串隔离电阻（TVS 直接与 MCU 引脚零欧姆相连）**：
    当外部 TVS 钳在 $V_{\text{clamp}} \approx 6.0 + 16 \times 0.4 = 12.4\text{ V}$ 之前，MCU 内部 $4.0\text{ V}$ 钳位管就已经先导通了！大量电流直接灌进脆弱的 MCU 内部小二极管（$\frac{10\text{ V} - 4\text{ V}}{1\text{ }\Omega} = \mathbf{6\text{ A} > 2\text{ A}}$），**外部 TVS 还没出全力，MCU 先烧了！**
- **在 TVS 后级与 MCU 之间串联一颗 $R_{\text{iso}} = 33\text{ }\Omega$ 电阻**（注意：TVS 必须在最靠接口外侧，$R_{\text{iso}}$ 在 TVS 与 MCU 之间！）：
    当 TVS 钳位在 $V_{\text{clamp}} = 12.4\text{ V}$ 时，被分流压入 MCU 内部钳位管的电流被 $R_{\text{iso}}$ 死死限制在：

    $$
    I_{\text{IC}} = \frac{V_{\text{clamp}} - V_{\text{IC,on}}}{R_{\text{iso}} + R_{\text{IC}}} = \frac{12.4\text{ V} - 4.0\text{ V}}{33\text{ }\Omega + 1\text{ }\Omega} = \mathbf{0.247\text{ A}} \ll 2.0\text{ A}!
    $$

    超过 **$98.4\%$** 的静电大电流全部乖乖走外部 TVS 泄放下地，MCU 丝毫无损！（对于无法串联大电阻的 $90\text{ }\Omega$ 差分高速 USB 线，则必须靠选用**超低钳位电压深回扫 TVS**来确保 $V_{\text{clamp}} < V_{\text{IC,breakdown}}$）。

---

## 3. PCB 布局决定 50% 成败：几毫米引线电感如何制造 $90\text{ V}$ 致命过冲？

面对 IEC 61000-4-2 极端陡峭的 $t_r = 0.8\text{ ns}$、$I_{\text{peak}} = 30\text{ A}$ 电流前沿，电流变化率高达 $\frac{di}{dt} = \frac{30\text{ A}}{0.8\text{ ns}} = \mathbf{3.75 \times 10^{10}\text{ A/s}}$！

如果 PCB 画板时把 TVS 摆在了距离连接器 $10\text{ mm}$ 远的支路上，或者用一根 $3\text{ mm}$ 长的细分支线（寄生电感仅 $L_{\text{stub}} \approx 3\text{ nH}$）引出接 TVS 接地脚，根据法拉第电感压降公式：

$$
V_{\text{overshoot}} = L_{\text{stub}} \cdot \frac{di}{dt} = 3 \times 10^{-9}\text{ H} \times 3.75 \times 10^{10}\text{ A/s} = \mathbf{112.5\text{ V}}!
$$

即使这颗 TVS 管本体钳位电压只有 $7\text{ V}$，叠加 $112.5\text{ V}$ 支路寄生电感过冲后，冲向 MCU 引脚的瞬间尖峰电压仍高达 **$119.5\text{ V}$**！

### 唯一正确的“直通无分支（Flow-Through）”版图铁律

```text
[正确: 信号线直接穿过 TVS 焊盘，零分支电感]         [错误: T 型长支路 Stub 引入几十伏电感过冲!]
外部接口 ═══════[ TVS 焊盘 ]═══[ R_iso ]═══► MCU     外部接口 ═══════════════╦═══════════► MCU
                     │                                                       │ (3mm Stub = 3nH!)
                [多过孔直下 GND]                                          [ TVS ]──► GND
```

1. **接口入口第一站原则**：TVS 必须紧挨着外部连接器焊盘摆放（间距 $< 2\text{–}3\text{ mm}$），走线“**先过 TVS 焊盘、再过 $R_{\text{iso}}$、最后进 IC**”；
2. **极低电感入地**：TVS 接地焊盘旁直接打 **2 个以上过孔**垂直坠入完整主地平面（或机壳保护地），绝不拖长细地线；
3. **防止净/脏线并行耦合**：连接器到 TVS 之间的“脏线（未钳位高压段）”严禁与 TVS 之后或板内其他敏感信号线平行紧邻走线，防止 $8\text{ kV}$ 陡峭边沿通过 $0.5\text{ pF}$ 线间电容直接隔空跨越 TVS 耦合到芯片端。

---

## 参考文献

1. IEC 61000-4-2:2008. *Electromagnetic Compatibility (EMC) — Part 4-2: Testing and Measurement Techniques — Electrostatic Discharge Immunity Test*.
2. Texas Instruments. (2022). *SLVA680A: ESD Packaging and Layout Guide* & *SSZT118: System-Level ESD Protection Guide (TLP Clamping & Isolation Resistor Analysis)*.
3. Nexperia / Semtech. (2021). *ESD Application Handbook: Understanding Dynamic Resistance ($R_{\text{dyn}}$), Snap-Back TVS, and High-Speed Interface Protection*.
4. ANSI/ESDA/JEDEC JS-001-2023. *Electrostatic Discharge Sensitivity Testing — Human Body Model (HBM) — Component Level*.
