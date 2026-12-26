---
schema_version: '1.0'
id: conducted-emi-filter-design
title: 传导EMI滤波器设计：共模/差模抑制
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites: UNKNOWN
tags:
  - 传导EMI
  - 共模
  - 差模
  - CISPR
  - 共模扼流圈
  - X电容
  - Y电容
---

# 传导EMI滤波器设计：共模/差模抑制

一台带 $400\text{ kHz}$ 同步降压电源（Buck）与以太网/RS-485 通信接口的工业物联网网关，实验室功能测试一切正常，送进 EMC 暗室跑 **CISPR 32 Class B（$150\text{ kHz–}30\text{ MHz}$）传导发射摸底测试**时，频谱仪屏幕在 $400\text{ kHz} / 800\text{ kHz} / 1.2\text{ MHz}$ 处和 $12\text{–}25\text{ MHz}$ 处双双飙出红线 $+18\text{ dB}\mu\text{V}$。盲目在电源入口焊一大堆电容不仅常常纹丝不动，甚至还会把原本稳定的 DC-DC 环路诱发成自激振荡。

传导干扰（Conducted EMI）的根源是两类物理传播路径完全不同的高频电流：**在电源正负线（L–N 或 $+24\text{ V}$–GND）间往返的差模（DM）噪声**，以及**在两条电源线上同向流动、经寄生电容与大地/机壳返回的共模（CM）噪声**。传导 EMI 滤波器设计的核心，是先分离判定超标频段属于 DM 还是 CM，再在**安规 Y 电容漏电流红线**与**开关电源输入阻抗稳定判据（Middlebrook 准则）**的双重硬约束下完成差/共模独立衰减网络定型。

---

## 1. LISN 测试基准、CISPR 32 限值与 DM / CM 物理成因

认证测试时，被测设备（EUT）不能直接插墙上电网，必须通过**线路阻抗稳定网络（LISN, Line Impedance Stabilization Network，标准等效 $50\text{ }\Omega \parallel 50\text{ }\mu\text{H}$）**取电，保证 $150\text{ kHz–}30\text{ MHz}$ 内电网侧呈现稳定的 $50\text{ }\Omega$ 高频阻抗，并由接收机在 $50\text{ }\Omega$ 端口读取噪声电压 $V_{\text{dB}\mu\text{V}} = 20\log_{10}(V_{\text{rms}} / 1\text{ }\mu\text{V})$。消费与住宅级物联网设备须满足 **CISPR 32 Class B** 准峰值（QP）/平均值（AV）限值：
- $0.15\text{–}0.5\text{ MHz}$：QP 从 $66$ 线性降至 $56\text{ dB}\mu\text{V}$（AV 严 $10\text{ dB}$：$56 \to 46\text{ dB}\mu\text{V}$）；
- $0.5\text{–}5\text{ MHz}$：QP $56\text{ dB}\mu\text{V}$ / AV **$46\text{ dB}\mu\text{V}$**（最苛刻频段！）；
- $5\text{–}30\text{ MHz}$：QP $60\text{ dB}\mu\text{V}$ / AV $50\text{ dB}\mu\text{V}$。

### 差模（DM）与共模（CM）噪声的等效电路与快速分离诊断

```text
[差模 DM 噪声路径: 低频 150kHz~2MHz 常主导]        [共模 CM 噪声路径: 中高频 5MHz~30MHz 常主导]
  L/+V ──( I_DM ──► )──► [ SMPS 脉动输入电流 ]       L/+V ──( I_CM ──► )──► [ 开关管 SW 节点 dv/dt ]
  N/0V ◄─( ◄── I_DM )─── [ (Buck/Flyback)    ]       N/0V ──( I_CM ──► )──►   │
  * 应对元件: 差模电感 L_DM + 跨线 X 电容 C_X         PE/机壳 ◄──( ◄── 2*I_CM )─┴─ C_par (散热片/变压器寄生电容)
                                                     * 应对元件: 共模扼流圈 L_CM + 线对地 Y 电容 C_Y
```

在实验室用高频电流探头分别卡住单线与双线即可 10 秒定位病灶：
- 同时把 **L 和 N 两根线一起穿进电流探头**：差模电流一去一回磁场完美抵消，测出的是纯 **$2 I_{\text{CM}}$**；
- 若单卡一根线测得的频谱远高于双线同卡，则该频点由**差模 $I_{\text{DM}}$ 主导**；反之两者几乎重叠，则由**共模 $I_{\text{CM}}$ 主导**！

---

## 2. 共模扼流圈（CMC）、安规 X/Y 电容与漏电流安全硬红线

完整的单级 $\Pi$/L 型复合传导 EMI 滤波器将差模与共模抑制复用在极紧凑的拓扑中：

```text
电网 / 24V 入口                                               去往内部 DC-DC 开关电源
 L / +V ──┬───────[ CMC 共模扼流圈 (双线同向绕制) ]───┬───[ L_DM ]──┬──► V_IN+
          │       │  对 CM 磁通叠加: 高感抗 L_CM      │ (可用CMC    │
        [ C_X1 ]  │  对 DM 磁通抵消: 仅剩漏感 L_leak  │  漏感替代) [ C_X2 ]
          │       │                                  C_Y1           │
 N / 0V ──┴───────[ ============================= ]───┼───┬─────────┴──► V_IN-
                                                      │  C_Y2
                                                      └───┴───► 机壳保护地 PE (经独立短粗过孔)
```

### 2.1 安规 Y 电容的工频触电漏电流上限公式

跨接在火线/零线与机壳保护地（PE）之间的 **Y1/Y2 安规电容** 是压制 $5\text{–}30\text{ MHz}$ 共模噪声最有效的低阻旁路；但它直接把 $230\text{ V}_{\text{rms}} / 50\text{ Hz}$ 市电交流电耦合到用户可能触摸的金属机壳上！IEC 62368-1 对漏电流设定了绝对安规红线（无接地双绝缘 **Class II 设备 $\le 0.25\text{ mA}$**，手持接地 Class I $\le 0.75\text{ mA}$，固定接地 Class I $\le 3.5\text{ mA}$）。单线接地的工频漏电流为：

$$
I_{\text{leak}} = 2\pi f_{\text{line}} \, V_{\text{line,rms}} \, C_Y
$$

**安全容值上限手算**：在最严苛电网过压 $V_{\text{line,rms}} = 264\text{ V}_{\text{rms}}$（$240\text{ V} + 10\%$）、$f_{\text{line}} = 60\text{ Hz}$ 下，对于不带地线的 Class II 消费级电源适配器（上限 $0.25\text{ mA}$，留 $20\%$ 安全裕量取 $0.20\text{ mA}$）：

$$
C_{Y,\max} = \frac{0.20 \times 10^{-3}\text{ A}}{2\pi \times 60\text{ Hz} \times 264\text{ V}} \approx \mathbf{2.01\text{ nF}} \quad (\text{故 Class II 设备 Y 电容普遍封顶在 } 1.0\text{ nF–}2.2\text{ nF!})
$$

且必须使用通过 UL/ENEC/CQC 认证的 **Y1/Y2 认证电容**（故障模式保证开路绝不短路触电）；跨接在 L–N 间的 **X2 安规电容**容量超过 $0.1\text{ }\mu\text{F}$ 时，必须在两端并联泄放电阻 $R_{\text{bleed}}$（保证拔掉插头 $1\text{ s}$ 内残余电压跌至 $< 60\text{ V}$ 安全电压，即 $\tau = R_{\text{bleed}} C_X \le 0.7\text{ s}$）。

---

## 3. 不跳步手算算例：$24\text{ V}$ Buck 网关差/共模滤波定型与 Middlebrook 稳定校验

**工程场景**：一台 $24\text{ V}_{\text{DC}}$、满载输入电流 $I_{\text{in}} = 1.5\text{ A}$（$P_{\text{in}} = 36\text{ W}$）的物联网边缘网关，内部 Buck 开关频率 $f_{\text{sw}} = 400\text{ kHz}$。裸板摸底测得 $400\text{ kHz}$ 基波差模传导超标 $+18\text{ dB}$，$15\text{ MHz}$ 共模传导超标 $+22\text{ dB}$。目标留出 $10\text{ dB}$ 量产余量，即要求 **$400\text{ kHz}$ 处差模衰减 $\ge 28\text{ dB}$**、**$15\text{ MHz}$ 处共模衰减 $\ge 32\text{ dB}$**。

### 第 1 步：差模二级 LC 滤波器参数计算
1. 二阶 LC 滤波器在远高于谐振频率 $f_{c,\text{DM}}$ 处的衰减为 $A_{\text{DM}}(f) \approx 40\log_{10}(f / f_{c,\text{DM}})$。要求在 $400\text{ kHz}$ 处提供 $\ge 28\text{ dB}$ 衰减（保守按 $32\text{ dB}$ 设计）：

    $$
    f_{c,\text{DM}} \le \frac{400\text{ kHz}}{10^{32 / 40}} = \frac{400\text{ kHz}}{6.31} \approx \mathbf{63.4\text{ kHz}}
    $$

2. 选用额定电流 $\ge 2.5\text{ A}$ 的共模扼流圈（例如 $L_{\text{CM}} = 2.2\text{ mH}$），若再串联一颗独立铁粉芯差模电感 $L_{\text{DM}} = 10\text{ }\mu\text{H}$，配低 ESR 差模电容 $C_X = 2.2\text{ }\mu\text{F}$（$50\text{ V}$ X7R 陶瓷，注意直流 $24\text{ V}$ 偏压降容后有效容值按 $C_{X,\text{eff}} \approx 1.2\text{ }\mu\text{F}$ 计！）：

    $$
    f_{c,\text{DM}} = \frac{1}{2\pi \sqrt{L_{\text{DM}} C_{X,\text{eff}}}} = \frac{1}{2\pi \sqrt{10 \times 10^{-6} \times 1.2 \times 10^{-6}}} = \mathbf{45.9\text{ kHz}}
    $$

    验算 $400\text{ kHz}$ 处衰减：$40\log_{10}(400 / 45.9) = \mathbf{37.6\text{ dB}} > 28\text{ dB}$（完全达标！）。

### 第 2 步：共模滤波验算（$L_{\text{CM}} = 2.2\text{ mH}$ + 两颗对机壳 $C_Y = 2.2\text{ nF}$）
在共模等效电路中，两颗 $C_Y$ 并联（$C_{Y,\text{tot}} = 4.4\text{ nF}$），共模谐振拐点为：

$$
f_{c,\text{CM}} = \frac{1}{2\pi \sqrt{L_{\text{CM}} \cdot (2 C_Y)}} = \frac{1}{2\pi \sqrt{2.2 \times 10^{-3} \times 4.4 \times 10^{-9}}} = \mathbf{51.2\text{ kHz}}
$$

（注：在 $15\text{ MHz}$ 高频处，受共模扼流圈绕组间寄生分布电容 $C_w \approx 5\text{ pF}$ 限制，理想感抗会进入自谐振下降区，但只要选用的铁氧体磁芯在该频段呈高损耗阻性阻抗 $|Z_{\text{CM}}(15\text{ MHz})| \ge 1.5\text{ k}\Omega$，配合 $4.4\text{ nF}$ 电容约 $2.4\text{ }\Omega$ 的低容抗，分压衰减仍可达 $20\log_{10}(1500 / 2.4) \approx \mathbf{55\text{ dB}}$！）。

### 第 3 步：必须校验的 **Middlebrook 输入阻抗稳定判据（防 LC 谐振引爆 DC-DC 振荡！）**
由于恒功率闭环 DC-DC 开关电源在小信号低频段呈现**负输入阻抗**（输入电压跌落时为了维持恒定输出功率反而抽取更大输入电流）：

$$
|Z_{\text{in,Buck}}| = \frac{V_{\text{in,min}}^2}{P_{\text{in}} / \eta} = \frac{21.6^2}{36 / 0.90} = \frac{466.56}{40} = \mathbf{11.66\text{ }\Omega}
$$

而我们刚设计的无阻尼差模滤波器在谐振点 $45.9\text{ kHz}$ 处的特征阻抗为 $Z_0 = \sqrt{L_{\text{DM}} / C_{X,\text{eff}}} = \sqrt{10 / 1.2} = 2.89\text{ }\Omega$。若陶瓷电容 ESR 仅 $20\text{ m}\Omega$，品质因数 $Q = Z_0 / \mathrm{ESR}$ 高达 $144$，谐振峰处滤波器输出阻抗飙升至 $|Z_{\text{out,peak}}| = Q \cdot Z_0 \approx \mathbf{416\text{ }\Omega} \gg 11.66\text{ }\Omega$！这会彻底违反 Middlebrook 稳定条件 **$|Z_{\text{out,filter}}(f)| \ll |Z_{\text{in,Buck}}|$**，导致电源通电瞬间剧烈啸叫振荡！
- **标准阻尼解法**：在 $C_X$ 两端并联一节 **$R_d\text{–}C_d$ 阻尼支路**（取 $C_d \ge 4 \, C_{X,\text{eff}} = 4.7\text{ }\mu\text{F}$ 电解或陶瓷电容，串联阻尼电阻 $R_d \approx Z_0 = \mathbf{2.7\text{–}3.3\text{ }\Omega}$），把谐振峰阻抗死死压平在 $< 3.5\text{ }\Omega \ll 11.66\text{ }\Omega$，彻底根除振荡隐患。

---

## 4. PCB 版图决定成败：三大让完美理论失效的物理串扰

在 $10\text{–}30\text{ MHz}$ 频段，**超过 70% 的整改失败不是元件算错了，而是高频噪声直接通过空间近场磁耦合与地弹绕过了 EMI 滤波器**：
1. **输入/输出走线并行挨在一起（空间越狱）**：滤波器的“脏侧（连接外部线束）”与“净侧（去往 DC-DC）”必须严格一字排开紧贴电源插座布局，中间留出 $\ge 3\text{ mm}$ 禁布隔离带；绝不可把 $L_{\text{DM}}$ 和高 $dv/dt$ 的 Buck 电感背靠背紧挨放置，否则两颗电感直接变成空气芯变压器，把噪声隔空耦合回电源线！
2. **共模电感下方铺设完整地铜皮**：如果在 CMC 正下方保留大面积连续铜皮，脏侧与净侧绕组会通过铜皮寄生电容直接形成旁路短接，令 $15\text{ MHz}$ 以上的共模抑制暴跌 $20\text{ dB}$。**共模扼流圈本体正下方所有板层必须掏空挖铜（Keep-Out）**。
3. **Y 电容接地引线细长引入寄生电感**：一根仅 $10\text{ mm}$ 长的细接地走线就有约 $10\text{ nH}$ 寄生电感，在 $30\text{ MHz}$ 下感抗高达 $1.9\text{ }\Omega$，并与 $2.2\text{ nF}$ Y 电容在 $34\text{ MHz}$ 发生串联自谐振失效！Y 电容接地焊盘必须直接打双过孔就近落入低阻抗机壳接地点（金属螺钉孔）。

---

## 参考文献

1. CISPR 32:2015 / EN 55032. *Electromagnetic Compatibility of Multimedia Equipment — Emission Requirements*. International Electrotechnical Commission.
2. Ott, H. W. (2009). *Electromagnetic Compatibility Engineering* (Chapter 13: Switch-Mode Power Supplies & Chapter 15: Power-Line Filters). Wiley.
3. Middlebrook, R. D. (1976). *Input Filter Considerations in Design and Application of Switching Regulators*. IEEE Industry Applications Society Annual Meeting (IAS), pp. 366–382.
4. Würth Elektronik. (2018). *ANP028: EMI Filter Design Guide for Power Supplies* & *Trilogy of Magnetics*.
5. Hegarty, T. / Texas Instruments. (2018). *SNVA810: An Engineer's Guide to Designing Conducted EMI Filters for DC/DC Converters*. Application Report.
