---
schema_version: '1.0'
id: capacitive-level-sensor-liquid
title: 电容式液位传感器原理与防腐设计
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 15
prerequisites:
  - switched-capacitor-circuit-sensor
  - signal-conditioning-amplifier-filter
tags:
  - 电容传感
  - 液位
  - 介电常数
  - 防腐
  - FDC1004
  - 非接触测量
  - PTFE
---
# 电容式液位传感器原理与防腐设计

在医疗体外诊断仪的微升试剂瓶、咖啡机/净水器水箱以及半导体湿法刻蚀槽的氢氟酸/浓硫酸储罐里，传统机械浮球极易因结晶盐垢卡死或污染超纯药液，超声波探头在泡沫液面、小口径细管或强挥发酸雾中回波严重散射衰减，而投入式静压液位计在几十毫米浅液位下压差不足 $0.5\text{ kPa}$，根本敌不过大气压与温漂。

**电容式液位传感器（Capacitive Liquid Level Sensor）** 无任何可动机械部件：既可以贴在非金属容器外壁实现**完全隔空非接触测量**，也可以用全包覆聚四氟乙烯（PTFE / PFA）探棒插入强腐蚀酸碱罐体内部[1][2][4]。利用液体相对介电常数（纯水 $\varepsilon_r \approx 78\sim 80$，油品/有机溶剂 $\varepsilon_r \approx 2.0\sim 35$）远大于空气（$\varepsilon_{\text{air}} \approx 1.0006$）的静电物理差异，通过 $24\text{-bit}$ 电容数字转换器（CDC，如 TI FDC1004[1] 或 ADI AD7746[3]）分辨飞法（$\text{fF} = 10^{-15}\text{ F}$）级电容增量即可连续反演液位。真正的工程难点在于：**如何抵消温度与批次变化引起的液体 $\varepsilon_r$ 漂移、如何用有源驱动屏蔽（Driven Shield）剥离引线寄生电容，以及如何防止粘稠导电挂液产生假高液位**。

---

## 1. 浸入式同轴探棒与外壁非接触电极的静电方程

电容液位计绝不能一概套用高中物理的简单平行板公式 $C = \varepsilon A / d$——**被测液体究竟是绝缘介质（如柴油、硅油）还是导电电解质（如自来水、酸碱液、血液）**，其等效电容串联/并联拓扑截然不同[4]！

### 1.1 情况 A：浸入式 PTFE 绝缘包覆同轴探棒（工业耐腐罐体主力）

设中心金属芯棒半径为 $r_1$，外覆致密无针孔 PTFE 绝缘套管（外半径 $r_2$，相对介电常数 $\varepsilon_{\text{PTFE}} = 2.1$），外部同轴金属护管（或导电金属罐壁）内半径为 $R$，总有效量程高度为 $H$，当前浸没液位高度为 $h \in [0, H]$：

1. **测量非导电绝缘油品（电导率 $\sigma < 0.1\,\mu\text{S/cm}$，如变压器油 $\varepsilon_{\text{oil}} = 2.2$）**：
    油层与薄 PTFE 套管构成两层圆柱介质串联（当 $R \gg r_2$ 且薄套管 $r_2 \approx r_1$ 时由油层主导），总电容随液位 $h$ 严格线性增长：

    $$C_{\text{non-cond}}(h) \approx C_{\text{dry}} + \frac{2\pi \varepsilon_0 (\varepsilon_{\text{oil}} - 1)}{\ln(R / r_2)} \cdot h$$

    式中 $\varepsilon_0 = 8.854 \times 10^{-12}\text{ F/m}$。每米液位变化带来的电容斜率约为几十 $\text{pF/m}$。
2. **测量导电水基/酸碱溶液（电导率 $\sigma > 50\,\mu\text{S/cm}$，激励频率几十 $\text{kHz}$ 下液体内部近似等电位导体！）**：
    此时导电液体通过罐体接地（或辅助接地极），**液体本身直接充当紧贴在 PTFE 套管外壁 $r = r_2$ 处的外极板**！空气段（$H - h$）电极间距是宽达数十毫米的 $R - r_1$，而被浸没段（$h$）的极板间距瞬间塌缩为仅有 $0.5\sim 1.5\text{ mm}$ 厚的 PTFE 管壁 $r_2 - r_1$：

    $$C_{\text{cond}}(h) = \underbrace{\frac{2\pi \varepsilon_0}{\ln(R / r_2)}(H - h)}_{\text{上部干燥空气段（极小）}} + \underbrace{\frac{2\pi \varepsilon_0 \varepsilon_{\text{PTFE}}}{\ln(r_2 / r_1)} \cdot h}_{\text{浸没段 PTFE 壁电容（主导！）}}$$

    **关键物理推论**：在导电酸碱液中，浸没段电容斜率 $\frac{dC}{dh} \approx \frac{2\pi \varepsilon_0 \varepsilon_{\text{PTFE}}}{\ln(r_2/r_1)}$ **仅取决于 PTFE 套管的几何尺寸与介电常数，而与酸碱溶液的浓度变化或液体本身的 $\varepsilon_r$ 一阶无关**（前提是液体电导率足以使液体电阻 $R_{\text{liq}} \ll \frac{1}{\omega C_{\text{wet}}}$）！

### 1.2 情况 B：非金属容器外壁贴片共面电极 + 三电极比率自校准（FDC1004 架构）

对于塑料/玻璃试剂桶，在容器外壁贴附柔性 FPC 铜箔电极，边缘场（Fringing Field）穿透器壁（厚 $t_w$）进入液体。由于边缘场直接受液体相对介电常数 $\varepsilon_{\text{liq}}(T)$ 调制——例如纯水的 $\varepsilon_r$ 从 $20^\circ\text{C}$ 时的 $80.1$ 升温到 $60^\circ\text{C}$ 时会跌至 $66.8$（下降 $16.6\%$！），单电极绝对电容法会把“水温升高”误报成“水位下降了 $16\%$”。

TI 在 **FDC1004 参考设计 TIDU736A**[1][2] 中采用**三通道比率测量法（Ratiometric Reference Architecture）**彻底根除介电常数与器壁公差依赖：

```text
   塑料水箱外壁 FPC:
   ┌───────────────┐  ┌───────────────┐
   │               │  │   C_RA (顶部) │ ◄── 干参考极板 (高度 h_unit=10mm, 始终处于最高液位之上对准空气)
   │               │  └───────────────┘
   │    C_level    │  ═══════════════   ◄── 当前液面 h
   │  (主液位极板) │
   │   总高 H      │  ┌───────────────┐
   │               │  │   C_RL (底部) │ ◄── 湿参考极板 (高度 h_unit=10mm, 始终浸没在最低报警液位之下)
   └───────────────┘  └───────────────┘
   [背面整层铺设与激励严格同相驱动的 Driven Shield 屏蔽层, 彻底切断人手靠近干扰!]
```

只要液位高于底部湿参考极板 $C_{\text{RL}}$（代表当前温度与当前液体配方的“每单位高度 $h_{\text{unit}}$ 满浸没电容”），且低于顶部干参考极板 $C_{\text{RA}}$（代表“每单位高度空桶基线电容”），两者的实时差值 $(C_{\text{RL}} - C_{\text{RA}}) / h_{\text{unit}}$ 就是**现场原位实时测得的单位高度电容灵敏度斜率**！主极板扣除空桶偏置后做除法：

$$h = h_{\text{unit}} \cdot \frac{C_{\text{level}}(h) - C_{\text{level}}(0)}{C_{\text{RL}} - C_{\text{RA}}}$$

分子与分母中的液体介电常数因子 $f\bigl(\varepsilon_{\text{liq}}(T), t_w\bigr)$ 被**同比例约分消去**——无论桶里装的是纯净水、生理盐水、异丙醇还是水温变化 $40^\circ\text{C}$，无需重新标定即可保持毫米级液位精度[2]！

---

## 2. 有源驱动屏蔽（Driven Shield）与 CAPDAC 基线抵消原理

飞法级电容测量的头号天敌是寄生电容：一段 $30\text{ cm}$ 的传感器走线或同轴电缆对地寄生电容就有 $30\sim 50\text{ pF}$，是有效液位电容变化量（$2\sim 8\text{ pF}$）的十倍，且电缆轻微弯曲或人手从水箱背面经过就会引起 $0.5\sim 2\text{ pF}$ 跳变。

- **为什么绝对不能把屏蔽层接地（GND）？** 如果在传感器电极背面铺地铜（GND），电极与地铜之间直接形成几十皮法的固定平板大电容，不仅吃光 CDC 动态范围，人手改变边缘场回地路径仍会耦合进测量端。
- **有源驱动屏蔽（Active Driven Shield）**：FDC1004（激励开关频率 $25\text{ kHz}$）自带两个由内部单位增益缓冲器驱动的 `SHLD1/SHLD2` 引脚，输出与当前正在采样的 `CINx` 引脚**幅度完全相等、相位严格同步（$V_{\text{SHLD}}(t) \equiv V_{\text{CIN}}(t)$）**的阶跃波形[1]。因为电极与背面屏蔽层之间每时每刻**电位差恒为零（$\Delta V \equiv 0$）**，根据 $Q = C_{\text{cable}} \Delta V = 0$，引线和背板之间没有电荷流动——寄生电缆电容在电学上彻底隐形，同时屏蔽层把背面人手电场全部挡在外部吸收！

---

## 3. 最小可跟算例：FDC1004 量程 CAPDAC 配置、比率温漂消除与 PTFE 探棒手算

### 3.1 算例一：浸入式 PTFE 同轴防腐探棒电容斜率手算

某电镀槽浓盐酸（导电液体）液位探棒：不锈钢内芯直径 $2 r_1 = 4.0\text{ mm}$，无针孔挤出 PTFE 防腐层外径 $2 r_2 = 6.0\text{ mm}$（壁厚 $1.0\text{ mm}$，$\varepsilon_{\text{PTFE}} = 2.1$），浸没量程 $H = 0.80\text{ m}$：

$$\frac{\Delta C}{\Delta h} \approx \frac{2\pi \varepsilon_0 \varepsilon_{\text{PTFE}}}{\ln(r_2 / r_1)} = \frac{2\pi \times 8.854\times 10^{-12} \times 2.1}{\ln(3.0 / 2.0)} = \frac{1.168 \times 10^{-10}}{0.40547} = \mathbf{288.1\text{ pF/m}\quad(2.88\text{ pF/cm})}$$

$0.80\text{ m}$ 满量程电容变化高达 **$230.5\text{ pF}$**，信噪比极其充裕（注：超过单芯片 CDC 直测上限 $\pm 15\text{ pF}$ 时，只需在探棒上串联一颗 $15\text{ pF}$ 高稳定 NP0/C0G 陶瓷电容做电容分压，或采用频率/导纳测量前端即可线性缩放到任意 CDC 量程内）。

### 3.2 算例二：外壁非接触水箱 FDC1004 CAPDAC 偏置与比率温漂消除

某医疗透析液储液盒高 $200\text{ mm}$，外壁贴三通道 FPC 电极接入 **TI FDC1004**（满量程线性输入窗为 $\pm 15\text{ pF}$，$24\text{-bit}$ 输出分辨率 $0.5\text{ fF}$；内置 5-bit 硬件电容数模抵消器 **CAPDAC**，步进 $3.125\text{ pF}$，最大可硬件扣除 $31 \times 3.125 = 96.875\text{ pF}$ 静态基线电容[1]）。

在 $25^\circ\text{C}$ 下实测：
- 主极板空盒基线电容 $C_{\text{level}}(0) = 22.400\text{ pF}$（若不开启 CAPDAC，空盒就已经超出 $+15\text{ pF}$ 上限直接饱和溢出！）；
- 开启硬件偏置 `CAPDAC = 7` 档：硬件自动在前端减去 $7 \times 3.125 = \mathbf{21.875\text{ pF}}$，空盒残余读数变为 $+0.525\text{ pF}$，腾出上方高达 $14.475\text{ pF}$ 的无损测量窗口！
- 湿/干参考极板高度均为 $h_{\text{unit}} = 20.0\text{ mm}$；在真实液位 $h_{\text{true}} = 120.0\text{ mm}$ 时：
    - **$25^\circ\text{C}$ 工况**：实测 $C_{\text{RA}} = 3.100\text{ pF}$，$C_{\text{RL}} = 4.300\text{ pF}$（单位 $20\text{ mm}$ 灵敏度差值 $\Delta C_{\text{ref}} = 1.200\text{ pF}$，即 $0.060\text{ pF/mm}$）；主极板总电容 $C_{\text{level}} = 22.400 + 120 \times 0.060 = 29.600\text{ pF}$（ADC 净读数 $+7.725\text{ pF}$，未饱和）。
    - **药液升温至 $55^\circ\text{C}$ 工况（真实液位仍为 $120.0\text{ mm}$ 不变）**：水介电常数下降使有效边缘场耦合系数缩水 $12.5\%$（斜率掉到 $0.0525\text{ pF/mm}$），主极板总电容跌至 $C'_{\text{level}} = 22.400 + 120 \times 0.0525 = 28.700\text{ pF}$：
    - **若不用比率参考（直接按 $25^\circ\text{C}$ 斜率算）**：$\hat{h}_{\text{single}} = \frac{28.700 - 22.400}{0.060} = \mathbf{105.0\text{ mm}}$（凭空报少 **$15.0\text{ mm}$**，相对误差 $-12.5\%$！）；
    - **启用三电极比率公式**：湿参考极板同步缩水至 $C'_{\text{RL}} = 3.100 + 20 \times 0.0525 = 4.150\text{ pF}$，实时参考差 $\Delta C'_{\text{ref}} = 4.150 - 3.100 = 1.050\text{ pF}$：

        $$\hat{h}_{\text{ratio}} = 20.0\text{ mm} \times \frac{28.700 - 22.400}{4.150 - 3.100} = 20.0 \times \frac{6.300}{1.050} = \mathbf{120.0\text{ mm}\quad(\text{温度漂移一阶彻底归零！})}$$

---

## 4. 防腐工艺红线与真实失效边界

1. **粘稠导电挂壁液膜（Coat-out / Hang-up 假满仓报警）**：这是电容液位计最隐蔽的物理死穴！当测量酱油、血液、泥浆或黏稠电解质时，液位退去后会在 PTFE 探棒表面或塑料桶内壁留下一层只有 $50\,\mu\text{m}$ 厚、向下一直连通底部接地液体的**导电湿膜**。在 $25\text{ kHz}$ 低频激励下，这层薄导电水膜沿纵向电阻仅几十千欧，依然能给上方湿膜电容充电，使传感器误以为**液位根本没降（读数卡死在最高历史液位）**！
    - **工程破解路径**：一是选用高疏水低表面能的镜面抛光纯 PFA 氟塑料套管加速液珠滑落；二是对于重挂壁导电浆料，必须弃用低频纯电荷转移 CDC，改用 **$1\sim 10\text{ MHz}$ 射频导纳（RF Admittance）三端五层同轴挂料补偿电路**（同时解调实部电导 $G$ 与虚部电纳 $\omega C$，利用纯电阻挂壁膜在高频 RC 传输线上产生 $45^\circ$ 等幅实虚部相移的特性从总电流中精确减掉挂壁电流！）。
2. **PTFE 套管微针孔（Pinhole）与氢氟酸/氯离子渗透击穿**：普通车削再生四氟棒存在肉眼不可见的微米级烧结晶界孔隙，盐酸或氢氟酸小分子在高温下沿孔隙渗透接触内部金属芯棒，不仅使绝缘电容瞬间短路报满量程，还会沿芯线虹吸进顶部接线盒烧毁电路板。强腐蚀浸入式探棒必须采用**原生纯料模压/挤出 PFA 或改性 PTFE（包覆厚度 $\ge 1.0\text{ mm}$），出厂前 100% 通过 $5\sim 10\text{ kV}$ 高压电火花针孔全检**；顶部法兰密封圈须选用全氟醚橡胶（FFKM / Kalrez）而非在强碱/酮类中溶胀脆裂的普通氟橡胶（FKM）。
3. **非接触贴片在金属/碳纤维桶壁与外壁冷凝水珠下的失效**：外壁非接触方案要求桶壁必须是绝缘非金属且壁厚不宜超过电极间距（一般壁厚 $\le 5\sim 8\text{ mm}$）；若水箱盛装冰水导致**外壁结露挂满水珠**，水珠直接跨接在 FPC 电极表面会瞬间吞没内部液位信号，必须在 FPC 电极外表面额外层压一层厚度 $\ge 2\text{ mm}$ 的闭孔低介电常数泡棉（$\varepsilon_r \approx 1.2$）将外部冷凝水推离强边缘场核心区。

## 参考文献

[1] Texas Instruments, *FDC1004: 4-Channel Capacitance-to-Digital Converter for Capacitive Sensing Solutions Datasheet*, Document SNOSCY5B, 2015.
[2] Texas Instruments, *TIDU736A: Capacitive-Based Liquid Level Sensing Sensor Reference Design (TIDA-00317)*, 2015.
[3] Analog Devices, *AD7745 / AD7746: 24-Bit Capacitance-to-Digital Converter with Temperature Sensor Datasheet*, Rev. 0, 2005.
[4] L. K. Baxter, *Capacitive Sensors: Design and Applications*, Piscataway, NJ: IEEE Press / Wiley, 1997.
