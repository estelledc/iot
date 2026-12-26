---
schema_version: '1.0'
id: flexible-electronics-iot
title: 柔性电子与 IoT 融合：从可弯曲基底到可穿戴传感贴片
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - flexible-pcb-rigid-flex-iot
  - tactile-sensing-iot
tags:
  - 柔性电子
  - 印刷电子
  - 可穿戴
  - OTFT
  - 可拉伸互连
  - IoT传感
  - 基底材料
---
# 柔性电子与 IoT 融合：从可弯曲基底到可穿戴传感贴片

把一块刚性 FR-4 电路板绑在手腕或胸口采集心电（ECG）、肌电（EMG）或连续体温时，刚性电子器件与人体皮肤之间横亘着**五个数量级的力学模量鸿沟**：单晶硅的杨氏模量高达 $E_{\text{Si}} \approx 130\sim 170\text{ GPa}$（断裂应变仅 $\sim 1\%$），电解铜箔 $E_{\text{Cu}} \approx 110\text{ GPa}$（弹性屈服应变仅 $\sim 0.3\%$），而人体表皮层的杨氏模量只有 **$E_{\text{skin}} \approx 0.1\sim 1.0\text{ MPa}$**，关节活动时局部表皮可逆拉伸应变高达 **$15\%\sim 30\%$**[1][2]。刚性模块不仅硌痛皮肤，人体一抬手就会在电极与皮肤界面扯出微米级脱离气隙，产生比微伏级真实心电信号大十倍的运动伪影（Motion Artifact）。

**柔性电子与柔性混合电子（Flexible Hybrid Electronics, FHE）** 并不是幻想“用印刷塑料晶体管彻底取代台积电纳米级 CMOS 射频芯片”（有机薄膜晶体管载流子迁移率比单晶硅低上千倍，根本跑不动 $2.4\text{ GHz}$ 蓝牙协议栈！），而是利用**超薄中性力学层调控、岛-桥马蹄形蛇形可拉伸互连（Island-Bridge Serpentine）与低温印刷传感阵列**，把微米级减薄硅裸片与贴肤基底无缝融合成“电子皮肤（Epidermal Electronics）”贴片[1][2][3]。

---

## 1. 弯曲不裂与拉伸不断的两条固体力学基本定律

### 1.1 第一定律：厚度三次方抗弯刚度与中性力学面（Neutral Mechanical Plane）

为什么厚硅片一掰就碎，而削薄到 $15\,\mu\text{m}$ 的单晶硅带却能像保鲜膜一样绕在铅笔上？
将总厚度为 $h$、杨氏模量为 $E$ 的均质薄板弯折至曲率半径 $R$ 时，板中心轴线既不伸长也不缩短（应变为 $0$），外凸面承受最大拉应变 $\varepsilon_{\max}$，单位宽度抗弯刚度 $D$ 分别为[1]：

$$\varepsilon_{\max} = \frac{h}{2 R}, \qquad D = \frac{E\,h^3}{12(1 - \nu^2)}$$

1. **减薄的威力**：将硅裸片（Bare Die）背面机械研磨加等离子体减薄从标准 $500\,\mu\text{m}$ 降至 $15\,\mu\text{m}$（缩小 $33.3$ 倍），不仅表面弯曲应变下降 $33.3$ 倍（在 $R = 2.0\text{ mm}$ 急弯下最大拉应变仅 $\frac{15\,\mu\text{m}}{4000\,\mu\text{m}} = \mathbf{0.375\%} < 1\%$ 脆断极限！），而且抗弯刚度 $D \propto h^3$ 暴降 **$33.3^3 \approx \mathbf{37,000\text{ 倍}}$**！
2. **中性力学面零应变封装（核心工程秘诀！）**[1][5]：如果把脆弱的铜走线或氧化铟锡（ITO）导电膜直接裸露印刷在底部柔性聚酰亚胺（PI）膜的上表面，弯折时导电层正好处在最外侧最大拉应变区 $\varepsilon = h/(2R)$，几百次弯折就会疲劳开裂！
    正确做法是在导电层上方再覆盖一层力学刚度对称的**顶层封装膜（Top Encapsulation）**。对于由 $n$ 层不同厚度 $h_i$、不同平面应变模量 $\bar{E}_i = \frac{E_i}{1-\nu_i^2}$ 组成的复合叠层（记第 $i$ 层中心距底面高度为 $z_i$），零应变**中性力学面高度 $z_{\text{NMP}}$** 位于模量加权质心处：

    $$z_{\text{NMP}} = \frac{\sum_{i=1}^{n} \bar{E}_i\,h_i\,z_i}{\sum_{i=1}^{n} \bar{E}_i\,h_i}$$

    **只要通过匹配顶层与底层薄膜的 $\bar{E}_i h_i$ 乘积，让金属/半导体功能层恰好落在 $z = z_{\text{NMP}}$ 上，即使整张贴片对折到 $R < 1\text{ mm}$，功能层内部的净轴向拉应变在理论上也趋近于 $0$**！

### 1.2 第二定律：不可拉伸材料实现 $30\%$ 宏观拉伸的“岛-桥蛇形结构”

“可弯曲（Bendable）”不等于“可拉伸（Stretchable）”——一张普通 A4 纸或标准 FPC 软板可以卷成筒，但你双手往两边一扯它一毫米都拉不长；而贴在膝盖或胸腔起伏皮肤上的传感贴片必须承受 $15\%\sim 30\%$ 的双轴面内拉伸！

工程界标准架构是**刚性岛–蛇形桥（Island-Bridge with Horseshoe Serpentine Interconnects）**[1][2]：

```text
   [刚性微岛 Island 1]                  马蹄形蛇形铜+PI微桥 (面内张开 + 面外屈曲扭转)                 [刚性微岛 Island 2]
   ┌────────────────┐          ╭───╮       ╭───╮       ╭───╮                               ┌────────────────┐
   │ WLCSP BLE SoC  │──────────╯   ╰───────╯   ╰───────╯   ╰───────────────────────────────│  ECG/PPG AFE   │
   │ 局部硬质应力隔离 │   (宏观拉伸 ΔL/L = 25% 时，蛇形弧顶通过几何展开将局部铜箔真应变压缩至 < 0.2%!)  │  与传感微电极   │
   └────────────────┘                                                                      └────────────────┘
   ▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒ 超软有机硅弹性体基底 (Ecoflex / PDMS, E ≈ 60 kPa ~ 1 MPa) ▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒▒
```

高模量的芯片小岛（边长 $2\sim 4\text{ mm}$）下方做局部模量渐变硬化隔离层（Strain Isolation Layer），几乎不发生形变；岛与岛之间由包裹在微米宽 PI 带里的马蹄形蛇形铜导线连接。当弹性体基底被宏观拉长 $\varepsilon_{\text{applied}} = 25\%$ 时，蛇形铜桥像弹簧一样在面内张开并伴随面外微屈曲旋转，将铜导体内部的最大真实材料应变 $\varepsilon_{\text{Cu, local}}$ 削减百倍以上，维持在 $< 0.2\%$ 的弹性无疲劳极限内！

---

## 2. 基底、导电油墨与有源器件路线诚实对比

不要被实验室材料论文的单项指标误导，量产可穿戴 IoT 贴片必须在**耐焊接回流温度、高频电导率、迁移率与透气性**之间做精准拼图[3]：

| 柔性基底 / 有源路线 | 关键物理参数（厚度 / 耐温 $T_{\max}$ / 模量或迁移率） | 工程优势 | 真实工艺死穴 |
|---|---|---|---|
| **聚酰亚胺（PI / Kapton）** | $12.5\sim 50\,\mu\text{m}$ / **$T_{\max} > 350^\circ\text{C}$** / $E \approx 2.5\text{ GPa}$ | 唯一可承受标准无铅 SAC305 回流焊（峰值 $245\sim 260^\circ\text{C}$）的主力聚合物膜；耐化学腐蚀极强 | 不可拉伸、不透明琥珀色、不透气 |
| **聚对苯二甲酸乙二醇酯（PET）** | $25\sim 125\,\mu\text{m}$ / **$T_{\max} \approx 110\sim 130^\circ\text{C}$** / $E \approx 3\text{ GPa}$ | 透明、成本仅为 PI 的 $1/5$，适合大面积丝网印刷银浆一次性试纸/RFID 天线 | 进标准无铅回流炉瞬间熔缩报废！只能用低温锡铋焊膏（Sn42Bi58，$138^\circ\text{C}$）或导电胶（ACF/ACP）贴装 |
| **热塑性聚氨酯（TPU）/ 有机硅（PDMS）** | $30\sim 200\,\mu\text{m}$ / $100\sim 180^\circ\text{C}$ / **$E \approx 0.1\sim 20\text{ MPa}$** | 真可拉伸（断裂伸长率 $>300\%$），亲肤贴合，微孔发泡版本具备排汗透气性 | 表面能极低难附着金属，热膨胀系数极大，常规焊盘极易脱层 |
| **有机/氧化物薄膜晶体管（OTFT / IGZO）** | 迁移率：OTFT $0.5\sim 10\text{ cm}^2/(\text{V}\cdot\text{s})$，IGZO $10\sim 30$（对比单晶硅 **$1400$**） | 可在低温塑料膜上大面积卷对卷制造有源传感寻址背板（如千点压力矩阵行选开关） | 截止频率仅 $\text{kHz}\sim\text{MHz}$ 级且阈值电压随湿氧漂移，**绝对无法承担 GHz 射频或复杂 MCU 计算** |
| **柔性混合电子（FHE：WLCSP 硅裸片 + 柔性电路）**[3] | 采用晶圆级芯片尺寸封装（WLCSP，如 $2.5\times 2.5\times 0.35\text{ mm}$ BLE/NFC SoC） | 兼具纳米 CMOS 的微安功耗/$2.4\text{ GHz}$ 射频性能与大面积印刷电极的柔顺贴肤性 | **当前医疗/工业可穿戴贴片唯一成熟量产路线**；核心难点在刚软交界焊点应力缓冲 |

---

## 3. 最小可跟算例：中性层封装应变削减手算与无源 NFC 医疗贴片能量账本

### 3.1 算例一：加不加 $45\,\mu\text{m}$ 对称顶封层，为什么决定了铜走线弯 100 次就断还是 10 万次不断？

考虑一条用于指关节康复监测的柔性传感引线带：底层为厚度 $h_1 = 50\,\mu\text{m}$ 的 PI 基材（平面应变模量 $\bar{E}_{\text{PI}} \approx 2.8\text{ GPa}$），其上贴合厚度 $h_2 = 12\,\mu\text{m}$ 的压延铜走线（Rolled-Annealed Cu，务必选压延铜而非脆性电解铜 ED Cu！$\bar{E}_{\text{Cu}} \approx 124\text{ GPa}$）。将其绕过弯曲半径 **$R = 4.0\text{ mm} = 4000\,\mu\text{m}$** 的指关节弯曲：

1. **错误裸露/超薄漆设计（无对称顶层封装，$n=2$）**：
    以底面为 $z = 0$，PI 中心 $z_1 = 25\,\mu\text{m}$，铜层中心 $z_2 = 50 + 6 = 56\,\mu\text{m}$（铜顶面在 $62\,\mu\text{m}$）。计算中性力学面位置：

    $$z_{\text{NMP, bare}} = \frac{2.8\times 50\times 25 + 124\times 12\times 56}{2.8\times 50 + 124\times 12} = \frac{3,500 + 83,328}{140 + 1,488} = \frac{86,828}{1,628} = \mathbf{53.33\,\mu\text{m}}$$

    因为铜的模量是 PI 的 $44$ 倍，中性面被硬生生拉进了铜层偏下位置，但铜层外表面（$z_{\text{top}} = 62.0\,\mu\text{m}$）距离中性面仍有 $\Delta z = 62.0 - 53.33 = 8.67\,\mu\text{m}$；若底层换用稍厚的 $125\,\mu\text{m}$ PET（$\bar{E}_{\text{PET}} = 3.3\text{ GPa}, z_1 = 62.5\,\mu\text{m}, z_2 = 131\,\mu\text{m}$），则 $z_{\text{NMP}} = \frac{3.3\times 125\times 62.5 + 124\times 12\times 131}{412.5 + 1488} = \mathbf{116.1\,\mu\text{m}}$，铜外表面（$137\,\mu\text{m}$）距中性面达 $20.9\,\mu\text{m}$，弯折到 $R = 4.0\text{ mm}$（更常见的内折扣位 $R = 2.0\text{ mm}$）时铜外缘拉应变为：

    $$\varepsilon_{\text{Cu, unencap}}(R=2\text{ mm}) = \frac{20.9\,\mu\text{m}}{2000\,\mu\text{m}} = \mathbf{1.05\%\quad(\text{超过铜 }0.3\%\text{ 弹性屈服极限 }3.5\text{ 倍，低周塑性疲劳数百次即微裂断路！})}$$

2. **正确中性层对称覆盖膜设计（在 $125\,\mu\text{m}$ PET + $12\,\mu\text{m}$ Cu 上方层压等厚 $h_3 = 125\,\mu\text{m}$ PET 顶封膜）**：
    此时上下完全对称，中性面被精准钉死在铜层正中心 $z_{\text{NMP, sym}} = 125 + 6 = \mathbf{131.0\,\mu\text{m}}$！即使在苛刻的 $R = 2.0\text{ mm}$ 急弯下，铜线仅承受自身半厚（$6\,\mu\text{m}$）引起的微小弯曲应变：

    $$\varepsilon_{\text{Cu, sym}}(R=2\text{ mm}) = \frac{h_{\text{Cu}} / 2}{R} = \frac{6.0\,\mu\text{m}}{2000\,\mu\text{m}} = \mathbf{0.30\%}\quad(\text{在 }R=4.0\text{ mm 指关节处仅 }\mathbf{0.15\%}\text{，完全落在纯弹性区，弯折寿命跃升至 }>10^5\text{ 次！})$$

    *注：按 IPC-2223E 柔性板规范[5]，动态反复弯折区的导体必须仅保留**单层压延铜（严禁在弯折区做双面板镀通孔 Via！）**，且上下覆盖膜对称压合。*

### 3.2 算例二：无电池新生儿 ICU 贴肤测温/汗液传感贴片的 $13.56\text{ MHz}$ NFC 供能账本

对于贴在早产儿胸口的一次性医疗监护贴片（避免纽扣电池误吞风险与充电引线拉扯[2]），采用直径 $D = 28\text{ mm}$ 的 $6$ 匝柔性蚀刻铜平面线圈 + **TI RF430FRL152H**（内置 ISO/IEC 15693 $13.56\text{ MHz}$ NFC 整流稳压器、16-bit MSP430 低功耗核、$2\text{ KB}$ FRAM 与 $14\text{-bit}$ $\Sigma\text{-}\Delta$ 生物电/热敏电阻 ADC[4]）：
- 护士手持 NFC 读写器（或床垫下方读写天线）在距离 $3\sim 5\text{ cm}$ 处辐射 $13.56\text{ MHz}$ 磁场的磁感应强度约 $H_{\text{rms}} \approx 1.5\text{ A/m}$；
- 柔性天线谐振回路（$Q \approx 28$）经片上全波整流后在 `VDDB` 储能电容（$4.7\,\mu\text{F}$ 0402 薄型 MLCC）上建立稳定 $1.5\text{ V}$ 供电轨，可向外提供的净直流可用功率约 **$P_{\text{avail}} \approx 1.8\text{ mW}$（最大输出电流 $\sim 1.2\text{ mA}$）**；
- 核对片上全链路负载电流[4]：RF430FRL152H CPU + FRAM 激活运行仅 **$140\,\mu\text{A}$** + 片上 $14\text{-bit}$ $\Sigma\text{-}\Delta$ ADC 与微电流恒流源激励 NTC 热敏电阻/电化学汗液氯离子电极约 **$260\,\mu\text{A}$**，总负载电流仅 **$I_{\text{load}} = 400\,\mu\text{A} @ 1.5\text{ V} = 0.60\text{ mW} < 1.8\text{ mW}$**（留有 $3$ 倍功率裕量），在 $40\text{ ms}$ 内即可完成一次 $\pm 0.05^\circ\text{C}$ 精密体温采样与无线负载调制回传，整张贴片总重量不足 **$0.4\text{ g}$**！

---

## 4. 失效边界与工程代价

1. **刚软交界处的应力集中撕裂（90% 的现场断路都死在芯片焊盘根部！）**：当整张柔性贴片被拉伸或弯折时，硬质硅芯片/0402 阻容焊盘（模量 $>100\text{ GPa}$）纹丝不动，所有应变全部挤压在**芯片焊球边缘向外 $100\,\mu\text{m}$ 的那一圈铜走线根部**（局部应变集中系数高达 $5\sim 10$ 倍！），导致 BGA 焊球剥离或根部铜线齐根剪断。工程落地的硬要求：① WLCSP 芯片四周必须点涂**底部填充胶（Underfill）并在外围铺设模量居中的聚氨酯/环氧圆角过渡裙边（Modulus-Graded Fillet）**；② 柔性走线进出刚性焊盘处必须做**泪滴状渐变加宽（Teardrop Routing）**，严禁直角出线[5]。
2. **人体汗液盐雾渗透与印刷银浆电化学枝晶短路（Ag Electromigration）**：低温丝网印刷纳米银浆虽然方阻低（$< 50\text{ m}\Omega/\square$），但银原子在微量水汽（人体汗液含高浓度 $\text{Na}^+, \text{Cl}^-$ 电解质）和哪怕 $1.8\text{ V}$ 直流偏压下，极其容易在相邻正负走线间生长出**树枝状金属银枝晶（Dendrites）**，几十小时内就会把间距 $0.2\text{ mm}$ 的平行传感线直接短路！贴肤电路的电源/偏压走线须优先选用蚀刻铜镀金（ENIG）并在银电极外涂覆致密派瑞林（Parylene-C，微米级气相沉积超疏水生物相容阻隔膜）。
3. **不透气塑料膜引发的皮肤水合浸渍性皮炎与电极阻抗漂移**：无孔 PI 或厚 PDMS 膜的水蒸气透过率（WVTR）往往 $< 15\text{ g/(m}^2\cdot\text{day)}$，远低于人体正常皮肤无感蒸发散湿需求（$\sim 200\sim 500\text{ g/(m}^2\cdot\text{day)}$）。连续贴附超过 $24\sim 48$ 小时后，角质层下积聚汗液不仅诱发红肿瘙痒皮炎，还会使干电极/水凝胶界面双电层阻抗剧烈波动。长时程（7 天级）临床心电贴片必须采用**激光微孔阵列镂空设计（Open-Mesh Perforation）或静电纺丝纳米纤维透气基底**，让汗液蒸汽从蛇形导线网格空隙自由排散。

## 参考文献

[1] J. A. Rogers, T. Someya, and Y. Huang, "Materials and Mechanics for Stretchable Electronics," *Science*, vol. 327, no. 5973, pp. 1603–1607, 2010.
[2] D.-H. Kim et al., "Epidermal Electronics," *Science*, vol. 333, no. 6044, pp. 838–843, 2011.
[3] Y. Khan, A. Thielens, S. Muin, J. Ting, C. Baumbauer, and A. C. Arias, "A New Frontier of Printed Electronics: Flexible Hybrid Electronics," *Advanced Materials*, vol. 32, no. 15, art. 1905279, 2020.
[4] Texas Instruments, *RF430FRL15xH: NFC ISO 15693 Sensor Transponder Datasheet*, Document SLAS834C, 2018.
[5] IPC-2223E, *Sectional Design Standard for Flexible/Rigid-Flexible Printed Boards*, Bannockburn, IL: IPC — Association Connecting Electronics Industries, 2020.
