---
schema_version: '1.0'
id: mems-fabrication-process-survey
title: MEMS传感器制造工艺：体硅与表面微加工
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - mems-packaging-reliability
tags:
  - MEMS
  - 体硅微加工
  - 表面微加工
  - DRIE
  - SOI
  - 牺牲层
  - 晶圆键合
---
# MEMS传感器制造工艺：体硅与表面微加工

在微机电系统（MEMS）硬件选型与失效分析中，制造工艺路线直接锁定了器件的噪声底限、封装面积成本与机械失效模式：精密惯性导航与倾角传感器为什么必须采用厚度达 $20\text{–}100\,\mu\text{m}$ 的绝缘体上硅（SOI）结合深反应离子刻蚀（DRIE），而不能用 $2\,\mu\text{m}$ 薄多晶硅表面微加工？因为弹簧-质量块的热机械布朗噪声正比于 $1/\sqrt{m}$，薄膜质量块太轻会导致噪声密度高出一个数量级；反过来，射频开关与微镜阵列（如 TI DLP）为何普遍采用表面微加工，而不走体硅湿法腐蚀？因为硅单晶 $\{111\}$ 晶面 $54.74^\circ$ 斜坡在刻穿晶圆时会浪费数倍裸片面积，且强碱腐蚀液会损毁前道 CMOS 铝互连。掌握体硅微加工（Bulk Micromachining）与表面微加工（Surface Micromachining）的几何约束、Bosch 循环刻蚀机理与牺牲层毛细粘附（Stiction）力学判据，是从根源读懂器件性能边界与封装可靠性（见 [MEMS传感器封装与可靠性](mems-packaging-reliability.md)）的基础[1][2]。

---

## 1. 体硅微加工：各向异性湿法腐蚀与 DRIE Bosch 工艺

体硅微加工直接对厚度 $300\text{–}725\,\mu\text{m}$ 的单晶硅衬底或 SOI 器件层做减法刻蚀。单晶硅无晶界滑移、无内生残余应力梯度、机械品质因数极高（真空谐振 $Q > 50000$），是高精度压力膜片与惯性质量块的首选结构材料。

### 1.1 湿法各向异性刻蚀的 $54.74^\circ$ 晶面约束与芯片面积代价手算

在 $\text{KOH}$（氢氧化钾）或 $\text{TMAH}$（四甲基氢氧化铵）碱性水溶液中，硅晶体沿不同晶向的化学反应活化能差异悬殊：原子面密度最高、悬挂键最少的 $\{111\}$ 晶面腐蚀速率极慢，与 $\{100\}$ 晶面的刻蚀选择比在 $\text{KOH}$ 中高达 $200:1\text{–}600:1$，在 CMOS 兼容的 $25\%\,\text{TMAH}$ 中达 $30:1\text{–}60:1$（$\text{KOH}$ 含 $\text{K}^+$ 碱金属离子会污染 CMOS 栅氧且迅速溶解裸露铝焊盘，后道集成须改用 $\text{TMAH}$ 或加钝化保护层）[1]。

在标准 $(100)$ 晶向硅片上开方形氮化硅（$\text{Si}_3\text{N}_4$）掩膜窗向下腐蚀时，四个侧面会停留在慢速 $\{111\}$ 晶面上，与水平 $(100)$ 面形成严格固定的晶体学夹角：

$$\theta_{\{100\}-\{111\}} = \arccos\!\left(\frac{1}{\sqrt{3}}\right) = 54.74^\circ, \qquad \tan(54.74^\circ) = \sqrt{2} \approx 1.4142$$

```text
[体硅 (100) 湿法各向异性背面腐蚀压阻压力膜片]          [SOI + DRIE Bosch 垂直高深宽比梳齿]
        ┌─────── W_mem = 500 μm ───────┐               器件单晶硅 (30 μm) │█│ │█│ │█│  ← 89.8° 垂直侧壁
────────┴──────────────────────────────┴────────       ─────────────────┼─┴─┼─┴─┼─┴─┼─
 ╲ 54.74°                              54.74° ╱        埋氧层 BOX (2 μm) ████ 悬空释放区 ████ (天然刻蚀停止+绝缘)
  ╲         硅衬底厚度 H = 400 μm             ╱         ─────────────────┬───────────┬─
   ╲                                        ╱          支撑手柄硅衬底     │           │
────┴──────────────────────────────────────┴────
    └────────── W_back = 1065.7 μm ────────┘
```

**晶圆面积开销手算算例**：
设采用厚度 $H = 400\,\mu\text{m}$ 的 $6$ 英寸 $(100)$ 硅晶圆，从背面用 $\text{KOH}$ 腐蚀留出正面厚度 $20\,\mu\text{m}$（腐蚀深度 $h_e = 380\,\mu\text{m}$）、有效边长 $W_{\text{mem}} = 500\,\mu\text{m} \times 500\,\mu\text{m}$ 的正方形压阻压力膜片：
- 单侧斜坡水平外扩宽度：

    $$\Delta W = \frac{h_e}{\tan(54.74^\circ)} = \frac{380\,\mu\text{m}}{\sqrt{2}} = 268.7\,\mu\text{m}$$

- 背面掩膜开口边长必须放大至：

    $$W_{\text{back}} = W_{\text{mem}} + 2\Delta W = 500 + 2 \times 268.7 = 1037.4\,\mu\text{m}$$

- 加上划片道后单颗裸片面积从有效膜片的 $0.25\,\text{mm}^2$ 膨胀至 $>1.2\,\text{mm}^2$（**近 $80\%$ 的硅片面积被 $54.74^\circ$ 斜壁白白吞噬**）。这正是现代微型气压计（如 $2.0 \times 2.0\,\text{mm}^2$ 的 BMP390）全面转向正面微腔工艺（如博世 APSM 多孔硅外延空腔技术）或背面垂直 DRIE 的经济根源。

### 1.2 深反应离子刻蚀（DRIE Bosch 工艺）与 SOI 协同机制

为突破晶体取向束缚获得接近 $90^\circ$ 的垂直深沟槽，Robert Bosch 公司发明的**时分复用深反应离子刻蚀（DRIE Bosch 工艺）**在电感耦合等离子体（ICP）腔室内以 $3\text{–}8\,\text{s}$ 为周期高速交替切换两种气体[3]：
1. **钝化步（Passivation，$\text{C}_4\text{F}_8$ 等离子体）**：在沟槽底部与垂直侧壁共形沉积厚约 $10\,\text{nm}$ 的聚四氟乙烯状氟碳聚合物保护膜（$(\text{CF}_2)_n$）；
2. **刻蚀步（Etch，$\text{SF}_6$ 等离子体 + 衬底射频偏压）**：带能量的定向离子垂直轰击沟槽底部，溅射剥离底面氟碳钝化膜（侧壁不受垂直离子轰击而保留钝化膜），随后高浓度氟自由基发生自发化学刻蚀 $\text{Si} + 4\text{F}^* \to \text{SiF}_4\uparrow$，向下推进 $0.3\text{–}1.0\,\mu\text{m}$。

循环数百次即可在单晶硅中刻出深宽比（Aspect Ratio）达 $30:1\text{–}50:1$、侧壁垂直度 $89.5^\circ\text{–}90^\circ$ 的精密电容梳齿。结合 **SOI 晶圆**（顶层 $10\text{–}100\,\mu\text{m}$ 单晶硅器件层 + 中间 $0.5\text{–}2\,\mu\text{m}$ $\text{SiO}_2$ 埋氧层 BOX + 底层支撑硅），DRIE 对硅与氧化硅的刻蚀选择比超过 $150:1$，刻穿器件层触达 BOX 层即自动齐平停止，最后用气相氢氟酸（Vapor $\text{HF}$）局部掏空可动梳齿下方的 BOX 层，一步获得厚度公差优于 $\pm 0.3\,\mu\text{m}$ 且相互电气绝缘的单晶硅惯性结构。

**DRIE 固有物理缺陷**：
- **侧壁扇形波纹（Scalloping）**：交替循环在垂直侧壁留下周期 $0.3\text{–}1\,\mu\text{m}$、峰谷深度 $50\text{–}200\,\text{nm}$ 的波纹，既增加光学微镜散射损耗，又成为高冲击载荷下的微裂纹应力集中点；
- **深宽比依赖刻蚀速率（ARDE / RIE Lag）**：窄沟槽（$2\,\mu\text{m}$ 宽）内自由基扩散受阻，刻蚀速率显著慢于宽开口（$50\,\mu\text{m}$ 宽）；同时电子各向同性散射停留在绝缘掩膜上边缘、正离子垂直打入槽底使 BOX 绝缘层积累正电荷，发生**底切缺口效应（Notching / Footing）**——离子在槽底被正电荷横向排斥偏折，横向啃噬侧壁根部导致梁宽失准（需采用低频脉冲衬底偏压泄放电荷）。

---

## 2. 表面微加工：牺牲层释放与毛细粘附（Stiction）失效手算

表面微加工不在硅衬底里向下深挖，而是在钝化硅片或已完成金属互连的 CMOS 晶圆表面交替沉积**牺牲层**（如磷硅玻璃 PSG、$\text{SiO}_2$ 或非晶硅，厚 $1\text{–}3\,\mu\text{m}$）与**结构薄膜层**（如低压化学气相沉积 LPCVD 多晶硅、$\text{Si}_3\text{N}_4$ 或溅射 $\text{Al}/\text{Au}$，厚 $0.5\text{–}4\,\mu\text{m}$），光刻图形化锚点后，最后溶去牺牲层释放出可动微结构[1][4]。

### 2.1 湿法释放干燥时的毛细拉塌与临界剥离长度手算

**粘附（Stiction）**是表面微加工头号良率杀手。当使用液态 $\text{HF}$ 腐蚀完牺牲层并用水冲洗后，悬空梁与衬底之间的微米级窄缝（间隙 $g_0$）内充满去离子水。蒸发干燥时，凹弯月面产生指向衬底的杨-拉普拉斯毛细吸力 $P_{\text{cap}} = \frac{2\gamma \cos\theta_c}{g_0}$；一旦悬臂梁自由端被拉至接触衬底，水完全挥发后表面的氢键与范德华力（单位面积界面粘附功 $\gamma_s$，亲水天然氧化硅表面高湿下可达 $0.05\text{–}0.2\,\text{J/m}^2$）就会将结构永久粘死！

根据 Mastrangelo 与 Hsu 建立的微悬臂梁弹性能与界面粘附能平衡判据（剥离数 $N_P > 1$ 方可自发弹开），宽度为 $w$、厚度为 $t$、离地间隙为 $g_0$、杨氏模量为 $E$ 的单端固支悬臂梁**不发生永久粘附的最大临界长度 $L_c$** 为[4]：

$$L_c = \left(\frac{3 E t^3 g_0^2}{8 \gamma_s}\right)^{1/4}$$

**不跳步粘附失效手算算例**：
设表面微加工多晶硅悬臂梁杨氏模量 $E = 160\,\text{GPa} = 1.6 \times 10^{11}\,\text{Pa}$，膜厚 $t = 2.0\,\mu\text{m}$，牺牲层定义的初始间隙 $g_0 = 2.0\,\mu\text{m}$：
1. **干燥过程中的毛细拉压**：水表面张力 $\gamma = 0.072\,\text{N/m}$，亲水氧化硅表面接触角 $\theta_c \approx 0^\circ$，气隙内毛细负压高达：

    $$P_{\text{cap}} = \frac{2 \times 0.072 \times 1.0}{2.0 \times 10^{-6}} = 7.2 \times 10^4\,\text{Pa} = 72\,\text{kPa}$$

    （相当于 $0.71$ 个标准大气压直接压在 $2\,\mu\text{m}$ 薄梁上！）
2. **未做疏水处理的临界长度 $L_c$**（取亲水氧化面 $\gamma_s = 0.10\,\text{J/m}^2$）：

    $$L_c = \left[\frac{3 \times 1.6 \times 10^{11} \times (2.0 \times 10^{-6})^3 \times (2.0 \times 10^{-6})^2}{8 \times 0.10}\right]^{1/4} = \left(1.92 \times 10^{-17}\right)^{1/4} \approx 6.62 \times 10^{-5}\,\text{m} = 66.2\,\mu\text{m}$$

    任何长度超过 **$66\,\mu\text{m}$** 的多晶硅折叠弹簧或质量块在普通水洗风干后都会 **100% 塌陷报废**！
3. **工程根治组合拳**：
    - **消除气液弯月面（释放期防粘）**：改用无液相的**无水气相 $\text{HF}$（Vapor-Phase $\text{HF}$）**刻蚀氧化硅牺牲层（或 $\text{XeF}_2$ 气相刻蚀非晶硅牺牲层），或湿法置换液态 $\text{CO}_2$ 后升温升压绕过气液相界执行**超临界二氧化碳干燥（CPD，$31.1^\circ\text{C}, 7.39\,\text{MPa}$）**；
    - **压低界面粘附能 $\gamma_s$ 与接触面积（服役期防过载撞击粘死）**：在梁底设计半球形抗粘连微凸点（Dimples，将面接触降为点接触），并在腔内气相自组装沉积全氟癸基三氯硅烷（FDTS）单分子疏水膜，将 $\gamma_s$ 压低三个数量级至 $0.1\,\text{mJ/m}^2$——重代入上式后 $L_c$ 扩展 $\sqrt[4]{1000} = 5.62$ 倍至 **$372\,\mu\text{m}$**。

### 2.2 薄膜残余应力与翘曲控制

LPCVD 或溅射薄膜沿厚度方向的应力梯度 $\frac{d\sigma}{dz} = \frac{\Delta\sigma}{t}$ 会产生等效弯矩，使释放后的悬臂梁自由端向上或向下翘曲挠度 $\delta_z = \frac{L^2 \Delta\sigma}{2 E t}$：若 $L = 300\,\mu\text{m}, t = 2\,\mu\text{m}$，仅 $\Delta\sigma = 15\,\text{MPa}$ 的上下表面应力差就会造成 $\delta_z = \frac{(3\times 10^{-4})^2 \times 1.5\times 10^7}{2 \times 1.6\times 10^{11} \times 2\times 10^{-6}} \approx 2.1\,\mu\text{m}$ 挠曲，直接令上下交错梳齿彻底错位脱靶！多晶硅工艺必须经 $1000^\circ\text{C}$ 高温氮气退火（这也决定了高温多晶硅不能直接做在已完成铝互连的 CMOS 顶层），而 CMOS 后道表面微加工（如 $\text{SiGe}$ 或电镀金属结构）必须在 $<400^\circ\text{C}$ 热预算下精确配平双层拉/压对称叠层。

---

## 3. 晶圆级键合、LIGA 与工艺路线选型对照

### 3.1 晶圆级真空/气密键合与 CMOS-MEMS 集成

惯性陀螺仪（需 $0.1\text{–}1\,\text{mbar}$ 高真空以降低空气阻尼维持高 $Q$ 驱动）与绝对气压计（需密封真空参考腔）依赖**晶圆级键合（Wafer-Level Packaging, WLP）**在划片前完成气密加盖[5]：

| 键合工艺 | 工艺温度 | 中间层与机理 | 气密性 / 真空保持 | 典型传感器实例 |
|----------|----------|--------------|-------------------|----------------|
| 硅-玻璃阳极键合 (Anodic) | $350^\circ\text{C}\text{–}450^\circ\text{C}$ | 硼硅玻璃 (Pyrex 7740) + $800\,\text{V}$ 高压驱动 $\text{Na}^+$ 迁移形成 $\text{Si-O-Si}$ 共价键 | 极优，CTE 与硅高度匹配，长期蠕变极小 | 工业压阻压力芯体、Murata 3D-MEMS 倾角计 |
| $\text{Al-Ge}$ 共晶键合 (Eutectic) | $425^\circ\text{C}\text{–}450^\circ\text{C}$ | 利用标准 CMOS 顶层铝（$\text{Al}$）与 MEMS 盖片锗（$\text{Ge}$）共晶液相反应，兼作电气垂直互连 | 优（配合腔内 $\text{Ti/Zr}$ 吸气剂 Getter 维持高真空） | TDK InvenSense Nasiri 平台单片六轴 IMU |
| 玻璃焊料键合 (Glass Frit) | $420^\circ\text{C}\text{–}450^\circ\text{C}$ | 丝网印刷低熔点铅/无铅玻璃浆料，可跨越表面微米级引线台阶 | 良，密封环较宽（$150\text{–}300\,\mu\text{m}$）占裸片面积 | 早期汽车陀螺仪、压力芯片帽盖 |
| 硅-硅直接熔融键合 (Fusion) | 室温等离子活化 + $400^\circ\text{C}\text{–}1000^\circ\text{C}$ 退火 | 无中间层（要求表面粗糙度 $R_a < 0.5\,\text{nm}$），完全消除异质材料 CTE 热应力 | 最高（纯单晶硅一体化封闭腔） | SOI 晶圆制造、Bosch 高稳压阻/电容气压计 |

此外，针对需要毫米级厚度、百倍深宽比（$100:1$）且必须采用高导磁镍铁或纯金属零件的微齿轮、微流控注塑金属母模，工业上采用 **LIGA 工艺**（同步辐射 X 射线深光刻 PMMA + 电铸镍/金 + 微注塑脱模）或低成本 **UV-LIGA**（厚层 SU-8 光刻胶 + 电铸），但因无法与硅读出电路同片集成，仅用于特种精密微机械部件[1]。

### 3.2 主流 MEMS 传感器结构与制造路线全景映射

| 工艺路线 | 结构层厚度 | 深宽比 | CMOS 单片集成难度 | 核心良率瓶颈 | 代表商用器件 |
|----------|------------|--------|-------------------|--------------|--------------|
| 体硅各向异性湿法 ($\text{KOH}/\text{TMAH}$) | $5\text{–}500\,\mu\text{m}$ | $\sim 1:1$ ($54.74^\circ$ 斜壁) | 高（占面积大、碱腐蚀） | 膜厚时间停止精度（常需高掺硼或电化学刻蚀停止） | 工业绝对/差压硅压阻芯体、微热板悬空隔热腔 |
| 体硅 SOI + DRIE Bosch | $10\text{–}150\,\mu\text{m}$ | $30:1\text{–}50:1$ | 中（常采用 MEMS 晶圆与 CMOS ASIC 晶圆键合堆叠） | ARDE 深度不均、BOX 底切缺口（Notching）、颗粒缺陷 | TDK ICM-42688-P、ADI ADXL355、高 SNR 麦克风背板穿孔 |
| 多晶硅/薄膜表面微加工 | $0.5\text{–}5\,\mu\text{m}$ | $< 5:1$ | 易（BiCMOS 同片或后道低温表面工艺） | **毛细/冲击粘附（Stiction）**、薄膜残余应力梯度翘曲 | ADI 早期单芯片 ADXL 系列、TI DLP 数字微镜阵列 |
| 压电薄膜微加工 ($\text{AlN} / \text{ScAlN} / \text{PZT}$) | $0.5\text{–}2\,\mu\text{m}$ 压电层 | — | 中（$\text{AlN}$ 低温磁控溅射兼容 CMOS） | $c$ 轴择优取向结晶度摇摆曲线半高宽（影响压电系数 $d_{33}/e_{31}$） | 5G BAW/FBAR 射频滤波器、压电 MEMS 麦克风、PMUT 超声换能器 |

---

## 4. 真实失效边界与工程避坑

1. **过载机械冲击引发的服役期二次粘附（In-Use Stiction）与微碎屑卡滞**：即便出厂采用气相 $\text{HF}$ 成功释放，表面微加工或窄隙 SOI 梳齿在终端跌落地面（手机跌落水泥地瞬态冲击加速度高达 $1500\text{–}3000\,g$，脉宽 $0.5\,\text{ms}$）时，质量块会猛烈撞击机械限位挡块（Mechanical Stopper）。若抗粘连 FDTS 疏水分子层在高温回流焊或长期摩擦下退化，或者 Bosch 刻蚀扇形侧壁撞击崩落亚微米硅碎屑卡入 $1.5\,\mu\text{m}$ 电容窄缝，传感器输出将永久锁死在满量程一侧（死机自检必须通过片内静电自检引脚 `ST` 施加静电力验证质量块能否正常偏转！）[2][4]。
2. **陀螺仪真空腔漏气与吸气剂（Getter）饱和失效**：科里奥利振动陀螺仪依赖晶圆键合腔体内的毫巴级真空保持高机械 $Q$ 值。若玻璃焊料或共晶键合环存在亚微米微裂纹，或腔体壁持续放气（Outgassing）超出薄膜吸气剂吸附容量，腔压升高会使空气挤压膜阻尼急剧增大，驱动模态振幅不足直至起振环路停振，表现为陀螺仪噪声骤增或输出全零。
3. **代工工艺角（Process Corner）线宽偏移对刚度的三次方放大**：折叠悬臂梁的面内弯曲刚度为 $k = \frac{2 E h w^3}{L^3}$。注意梁宽 $w$ 处于**三次方**位置！假设设计标称梁宽 $w = 3.0\,\mu\text{m}$，若 DRIE 过刻蚀仅使两侧各缩进 $0.15\,\mu\text{m}$（实际梁宽变为 $2.7\,\mu\text{m}$，线宽偏差 $-10\%$），弹簧刚度 $k$ 会暴跌至 $(0.9)^3 = 0.729$（**刚度偏差高达 $-27.1\%$**），机械谐振频率漂移 $-14.6\%$。因此所有商业 MEMS 传感器绝不能依赖光刻几何公差直接保证灵敏度，必须在晶圆测试（CP）与终测（FT）阶段逐颗施加物理激励（转台/气压舱/声源），将校准增益与非线性系数烧录进配套 ASIC 的 OTP/NVM 存储器中[2]。

---

## 参考文献

[1] M. J. Madou, *Fundamentals of Microfabrication and Nanotechnology*, 3rd ed., Boca Raton, FL: CRC Press, 2011.
[2] S. D. Senturia, *Microsystem Design*, Boston, MA: Kluwer Academic / Springer, 2001.
[3] F. Laermer and A. Schilp, "Method of Anisotropically Etching Silicon," U.S. Patent 5,501,893, Robert Bosch GmbH, Mar. 26, 1996.
[4] C. H. Mastrangelo and C. H. Hsu, "Mechanical Stability and Adhesion of Microstructures Under Capillary Forces — Part I: Basic Theory & Part II: Experiments," *Journal of Microelectromechanical Systems*, vol. 2, no. 1, pp. 33–55, Mar. 1993.
[5] S. Nasiri, "A Critical Review of MEMS Gyroscopes Technology and Commercialization Status," InvenSense Technical White Paper, 2009.
[6] V. Kaajakari, *Practical MEMS: Design of Microsystems, Accelerometers, Gyroscopes, RF MEMS, Optical MEMS, and Microfluidic Systems*, Las Vegas, NV: Small Gear Publishing, 2009.
