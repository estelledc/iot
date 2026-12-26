---
schema_version: '1.0'
id: pcb-stackup-layer-design
title: PCB叠层设计与阻抗控制
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - pcb-design-basics-iot
  - pcb-high-speed-signal-routing
  - pcb-dfm-design-for-manufacturing
tags:
  - 叠层
  - 阻抗控制
  - 微带线
  - 带状线
  - PDN
  - 多层板
---
# PCB叠层设计与阻抗控制

在双面 $1.6\text{ mm}$ 标准 FR-4 电路板上，如果你试图画一根 $50\,\Omega$ 的单端射频微带线去连接蓝牙芯片和天线，代入传输线方程一算就会傻眼：所需的铜线宽度高达 **$2.85\text{ mm}$**——比整颗 QFN 射频芯片的引脚间距大出五倍多，根本焊不上去；而如果为了迁就引脚强行把线宽缩到 $0.35\text{ mm}$，这根走线的特征阻抗就会飙升到 **$117\,\Omega$**，超过一半的射频发射功率会在接口处直接反射回功放！

**PCB 叠层（Stackup）设计**正是决定电路板电磁骨架的第一步：它规定了导电铜层（Copper Foil）、半固化片（Prepreg, PP）与芯板（Core）的排列顺序、介质厚度 $H$ 及相对介电常数 $\varepsilon_r$（Dk）。叠层不仅直接决定了 $50\,\Omega$ 射频线与 $90\,\Omega / 100\,\Omega$ 高速差分对的物理线宽，还锁定了高频回流环路电感与电源分配网络（PDN）的层间平面电容。

---

## 1. 多层板物理结构与主流 4 层 / 6 层叠层方案

多层印制板由已经双面覆铜固化的刚性**芯板（Core）**与高温高压压合时半熔融粘接的**半固化片（Prepreg，常用玻纤布型号如 7628、2116、3313、1080）**交替对称叠压而成。必须严格保持**绕中心层镜像对称**（铜厚对称、PP/Core 介质厚度对称），否则经过 $260\,^\circ\text{C}$ 无铅回流焊冷却后，热膨胀系数（CTE）差异会导致整板严重翘曲（IPC-A-600 要求贴片板弓曲和扭曲度 $\le 0.75\%$）。

### 1.1 四层板标准叠层：为什么必须让外层紧邻薄半固化片？

主流高良率 $1.6\text{ mm}$ 四层 IoT 板采用“外层铜箔 + 薄半固化片 + 厚中心芯板 + 薄半固化片 + 外层铜箔”结构。按常用 **7628 半固化片**（压合实测厚度约 $H = 0.21\text{ mm}$，$\varepsilon_r \approx 4.6$）构建的物理剖面如下：

```text
L1 Top    (Signal + RF, 1 oz = 0.035 mm, 阻焊层绿油约 0.020 mm)
=================================================================
          Prepreg 7628 × 1  (H1 = 0.210 mm, Dk ≈ 4.6)
-----------------------------------------------------------------
L2 Inner1 (Solid GND Plane, 0.5 oz = 0.0175 mm, 100% 完整主参考地)
░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
          FR-4 Core         (H_core = 1.065 mm, Dk ≈ 4.6)
░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░
L3 Inner2 (PWR Plane / 局部第二参考地, 0.5 oz = 0.0175 mm)
-----------------------------------------------------------------
          Prepreg 7628 × 1  (H2 = 0.210 mm, Dk ≈ 4.6)
=================================================================
L4 Bottom (Signal / 低速配置线, 1 oz = 0.035 mm)
                                         总板厚 ≈ 1.59 mm (标称 1.6 mm)
```

在 IoT 无线与高速板中，四层板有两种实战层序变体，电磁表现差异显著：

| 四层方案 | 层序定义（L1 → L4） | 核心优势 | 致命盲区与补救规则 |
|---|---|---|---|
| **方案 A（经典通用）** | `Sig1 - GND - PWR - Sig2` | 专门留出 L3 整层铺多路电源岛，供电压降低，表层器件密度高 | L2 与 L3 相距 $1.065\text{ mm}$ 厚芯板，层间电容极小；若信号从 L1 打过孔换到 L4，参考面从 GND 切换为 PWR，**过孔旁必须就近放置 $100\text{ nF}$ 跨层缝合电容**供高频回流跨接！ |
| **方案 B（射频/EMC 强化）** | `Sig1+PWR - GND - GND - Sig2+PWR` | L2 与 L3 均为完整地平面，信号从 L1 换层到 L4 只需旁边打一颗**接地回流过孔**即可无缝连续回流，外层屏蔽与抗串扰最佳 | 电源需在 L1/L4 以粗走线或局部铜皮分配，适合电源轨较少（如单路 $3.3\text{ V} + 1.8\text{ V}$）的紧凑射频模块 |

### 1.2 六层板黄金叠层（边缘网关 / 带 DDR 与多射频 SoC）

当主控升级为带 DDR3L/LPDDR4、千兆以太网（RGMII）、MIPI 摄像头及双频 Wi-Fi 的边缘计算网关时，四层板两个信号层已无法走通 BGA 扇出。六层板应优先选用 **`S1 - G1 - S2 - P - G2 - S3`** 非等距叠层，而避开把两个信号层紧挨在一起的劣质叠层：
- **L1（`S1`）— 薄 PP（$0.10\text{ mm}$）— L2（`G1`）— 薄芯板（$0.20\text{ mm}$）— L3（`S2`）**：`S1` 走射频与表层差分，`S2` 成了夹在 `G1` 和 `P` 之间的**内层带状线（Stripline）**，专门收纳时钟与 DDR 数据线，电磁场被上下平面严密锁在板内；
- **L3（`S2`）与 L4（`P`）之间拉宽间距（如 $0.70\text{ mm}$），而把 L4（`P`）与 L5（`G2`）压近至 $0.10\text{--}0.13\text{ mm}$**：这样既让 `P` 与 `G2` 构成一张超低电感的极高频平板去耦电容，又保证 `S2` 绝大部分电磁场只耦合到紧邻的 `G1` 地平面上；
- **L6（`S3`）** 紧贴 L5（`G2`），与 L1 对称承载底层高速与外设走线。

---

## 2. 微带线/带状线特征阻抗方程与不跳步手算算例

当信号边沿时间进入纳秒/亚纳秒级（或射频载波在数百 $\text{MHz}\text{--}\text{GHz}$），走线对瞬态电磁波呈现瞬时阻抗 $Z_0 = \sqrt{L_0 / C_0}$（无损近似，其中 $L_0, C_0$ 分别为单位长度分布电感与分布电容）。

### 2.1 IPC-2141A 工程闭式近似公式与适用域

1. **表层微带线（Surface Microstrip）**：铜线宽 $W$、铜厚 $T$，位于厚度为 $H$、介电常数为 $\varepsilon_r$ 的介质上方，上方暴露在空气（或薄阻焊绿油）中。在 $0.1 < W/H < 2.0$ 且 $1 < \varepsilon_r < 15$ 范围内，**IPC-2141A Section 4.2.1** 经典对数近似式为：

    $$Z_{0,\text{microstrip}} \approx \frac{87}{\sqrt{\varepsilon_r + 1.41}}\ln\!\left(\frac{5.98\, H}{0.8\, W + T}\right) \quad [\Omega]$$

    > **阻焊层（Solder Mask）下拉修正**：外层微带线覆盖一层厚度约 $15\text{--}25\,\mu\text{m}$、$\varepsilon_{r,\text{mask}} \approx 3.3\text{--}3.8$ 的液态感光阻焊绿油后，原本暴露在空气（$\varepsilon_r = 1$）中的电力线被更高介电材料替代，单位电容 $C_0$ 增大，会使实测 $Z_0$ 比裸铜空气微带线**下降约 $1.5\,\Omega\text{--}3.0\,\Omega$**（细线受影响比宽线更大）。

2. **对称带状线（Symmetric Stripline）**：内层铜线宽 $W$、铜厚 $T$，上下对称夹在两个参考平面之间，单侧介质厚度为 $H$（两参考平面总间距 $b = 2H + T$）。在 $W/(b - T) < 0.35$ 范围内，**IPC-2141A Section 4.3.1** 闭式方程为：

    $$Z_{0,\text{stripline}} \approx \frac{60}{\sqrt{\varepsilon_r}}\ln\!\left(\frac{1.9\,(2H + T)}{0.8\, W + T}\right) \quad [\Omega]$$

3. **边缘耦合微带差分对（Edge-Coupled Differential Microstrip）**：两条线宽均为 $W$、边缘间距为 $S$ 的紧耦合走线，由于奇模激励下两线之间存在互容与互感耦合，奇模阻抗 $Z_{\text{odd}} < Z_0$，差分特征阻抗为：

    $$Z_{\text{diff}} = 2\, Z_{\text{odd}} \approx 2\, Z_{0,\text{microstrip}}\left[1 - 0.48\,\exp\!\left(-0.96\,\frac{S}{H}\right)\right] \quad [\Omega]$$

    （适用范围 $0.1 < W/H < 2.0$，$0.25 < S/H < 2.5$；二维边界元场求解器如 Polar Si9000 会在此基础上进一步计入梯形蚀刻侧壁角）。

### 2.2 手算算例：2 层 vs 4 层（7628 与 3313）的 $50\,\Omega$ 射频线与 $90\,\Omega$ USB 差分对

我们把外层铜厚固定为 $1\text{ oz}$（$T = 0.035\text{ mm}$），逐项手算三种真实板材叠层下的几何尺寸：

1. **反面教材：双面板（$H = 1.53\text{ mm}, \varepsilon_r = 4.4$）求 $50\,\Omega$ 单端线宽 $W$**：
    - 代入微带线公式：$50 = \frac{87}{\sqrt{4.4 + 1.41}}\ln\!\left(\frac{5.98 \times 1.53}{0.8 W + 0.035}\right) = \frac{87}{2.4104}\ln\!\left(\frac{9.1494}{0.8 W + 0.035}\right) = 36.094\,\ln(\cdots)$；
    - 指数反解：$\frac{9.1494}{0.8 W + 0.035} = e^{50 / 36.094} = e^{1.3853} \approx 3.996$；
    - 解得 $0.8 W + 0.035 = \frac{9.1494}{3.996} = 2.290\text{ mm} \implies W = \mathbf{2.82\text{ mm}}$（计入宽线边缘场修正后实为 $2.85\text{--}2.95\text{ mm}$）。这证明了在 $1.6\text{ mm}$ 双面板上直接画纯微带 $50\,\Omega$ 射频线在几何上不可行！
2. **四层板 7628 叠层（$H = 0.210\text{ mm}, \varepsilon_r = 4.6, T = 0.035\text{ mm}$）核算 $W = 0.35\text{ mm}$ 的单端阻抗**：
    - 分母有效根号项：$\sqrt{4.6 + 1.41} = \sqrt{6.01} \approx 2.4515$，系数 $\frac{87}{2.4515} \approx 35.488$；
    - 对数宗量：$\frac{5.98 \times 0.210}{0.8 \times 0.35 + 0.035} = \frac{1.2558}{0.280 + 0.035} = \frac{1.2558}{0.315} \approx 3.9867$；
    - 裸铜微带阻抗：$Z_0 = 35.488 \times \ln(3.9867) = 35.488 \times 1.3830 = \mathbf{49.08\,\Omega}$（若将线宽微调至 $W = 0.33\text{ mm}$ 并计入阻焊绿油下拉 $-1.8\,\Omega$，则裸铜 $50.8\,\Omega \to$ 盖油后恰好落在 **$49.0\text{--}50.0\,\Omega$** 靶心，与主流快板厂阻抗表严丝合缝！）。
3. **在同一 7628 四层板上凑 USB 2.0 High-Speed $90\,\Omega$ 差分对**：
    - 取单线宽 $W = 0.23\text{ mm}$、线间距 $S = 0.18\text{ mm}$（约 $9\text{ mil}$ 线宽 / $7\text{ mil}$ 间距，普通板厂毫无良率压力）：
    - 单端基准 $Z_{0} = 35.488 \times \ln\!\left(\frac{1.2558}{0.8\times 0.23 + 0.035}\right) = 35.488 \times \ln(5.734) = 35.488 \times 1.7464 \approx 61.98\,\Omega$；
    - 耦合系数：$1 - 0.48\exp\!\left(-0.96 \times \frac{0.18}{0.210}\right) = 1 - 0.48\exp(-0.8229) = 1 - 0.48 \times 0.4392 = 0.7892$；
    - 差分阻抗：$Z_{\text{diff}} \approx 2 \times 61.98 \times 0.7892 \approx \mathbf{97.8\,\Omega}$；计入表层阻焊绿油填充线间缝隙（使奇模电容显著上升、下拉约 $6\text{--}8\,\Omega$）后，实板 TDR 实测阻抗正好收敛在 **$90\,\Omega \pm 5\%$**！
    - 若改用更薄的 **3313 半固化片**（$H = 0.10\text{ mm}, \varepsilon_r = 4.1$），$50\,\Omega$ 单端线宽可进一步压缩至 **$0.16\text{ mm}$（约 $6.3\text{ mil}$）**，非常适合 $0.4\text{ mm}$ pitch WLCSP/BGA 高密度扇出。

### 2.3 层间平板去耦电容与环路电感对比

电源平面与地平面平行正对面积 $A$、间距 $d$ 构成的本征平行板电容为 $C_{\text{plane}} = \varepsilon_0 \varepsilon_r \frac{A}{d}$（其中 $\varepsilon_0 = 8.854\times 10^{-12}\text{ F/m}$）：
- 在常规四层板（L2-GND 与 L3-PWR 隔着 $d = 1.065\text{ mm}$ 厚芯板，$\varepsilon_r = 4.6$）上，单位面积电容仅为 $\frac{8.854\times 10^{-12} \times 4.6}{1.065\times 10^{-3}} \approx \mathbf{3.82\text{ pF/cm}^2}$——一块 $5\text{ cm}\times 5\text{ cm}$ 的电路板总共只有 $95\text{ pF}$，对几百 $\text{MHz}$ 去耦杯水车薪；
- 而在六层板紧耦合电源-地平面对（$d = 0.10\text{ mm}$）上，单位面积电容跃升 $10.6$ 倍至 **$40.7\text{ pF/cm}^2$**，且由于平面几何极扁，安装寄生电感近乎为零（面电感 $< 30\text{ pH/square}$），正是压制 $> 300\text{ MHz}$ 极高频噪声的主力（分立电容无法触及该频段，详见 [去耦电容选型与PCB放置策略](decoupling-capacitor-placement.md)）。

---

## 3. 真实失效边界与工程代价

1. **压合公差与蚀刻侧蚀导致的 $\pm 10\%$ 阻抗漂移边界**：
    量产中半固化片流胶厚度波动约 $\pm 8\%\text{--}10\%$，湿法化学蚀刻使铜线截面呈上窄下宽的梯形（侧蚀因子 Etch Factor），外加 FR-4 不同玻纤含胶量引起的 $\varepsilon_r$ 频散（从 $1\text{ MHz}$ 标称 $4.6$ 到 $2.4\text{ GHz}$ 实测约 $4.25$）。若设计师只按自己的理论线宽硬发 Gerber 而不标注目标阻抗，成品板 $Z_0$ 极易偏离 $15\%\text{--}20\%$。**正确工程动作**：必须在制板说明（Fab Notes）中列出“层号 + 目标阻抗（如 $50\,\Omega \pm 10\%$ 单端、$90\,\Omega \pm 10\%$ 差分）+ 参考层 + 设计线宽/间距”，授权板厂 CAM 工程师根据当批次 PP 实测压合厚度在 $\pm 1\text{ mil}$ 内微调补偿线宽，并随货交付 **TDR 阻抗测试条（Impedance Coupon）** 报告。
2. **玻纤编织效应（Fiber Weave Skew）撕裂高速差分对**：
    7628 等稀疏粗玻纤布由玻璃纤维束（$\varepsilon_r \approx 6.0$）与环氧树脂空隙（$\varepsilon_r \approx 3.2$）经纬交织而成。当一对 $> 2.5\text{ Gbps}$ 差分线（如 MIPI / PCIe / USB 3.x）恰好严格平行于板边（$0^\circ$ 或 $90^\circ$）走线长达 $50\text{ mm}$ 时，可能出现 $D+$ 全程趴在玻纤束上（慢）、$D-$ 全程趴在树脂沟上（快），产生高达 **$15\text{--}35\text{ ps}$** 的对内偏斜（Intra-pair Skew），把差分信号直接转化为强烈共模辐射！**工程代价与对策**：千兆以上通道优先改用编织细密的开纤布（如 1080/1067 Spread Glass），或采用 $10^\circ$ 微斜角（Zig-zag）布线跨越经纬周期。
3. **FR-4 介质损耗角正切（$\tan\delta$）在毫米波段的硬天花板**：
    普通标准 Tg150 FR-4 的损耗角正切 $\tan\delta \approx 0.018\text{--}0.022$。传输线介质衰减 $\alpha_d \propto f \cdot \sqrt{\varepsilon_r} \cdot \tan\delta$：在 $2.4\text{ GHz}$ 下，一段 $25\text{ mm}$ 长的 FR-4 微带馈线插入损耗仅约 $0.25\text{ dB}$，完全可用；但到了 $24\text{ GHz}$ 或 $60/77\text{ GHz}$ 毫米波雷达 IoT 传感器板上，同样 $25\text{ mm}$ FR-4 走线损耗会暴增至 **$3.5\text{--}7.5\text{ dB}$**，直接废掉雷达探测距离！此时 L1–L2 射频层必须改用碳氢高频板材（如 Rogers RO4350B，$\varepsilon_r = 3.66, \tan\delta = 0.0037$）与下方 FR-4 数字层做**混压（Hybrid Stackup）**，裸板成本上升至纯 FR-4 的 $3\text{--}6$ 倍。

---

## 参考文献

[1] IPC-2141A, *Design Guide for High-Speed Controlled Impedance Circuit Boards*, IPC, Mar. 2004.
[2] IPC-4101E, *Specification for Base Materials for Rigid and Multilayer Printed Boards*, IPC, Oct. 2017.
[3] IPC-A-600K, *Acceptability of Printed Boards*, IPC, July 2020 (Bow and Twist criteria, Section 2.11).
[4] H. A. Wheeler, "Transmission-Line Properties of a Strip on a Dielectric Sheet on a Plane," *IEEE Transactions on Microwave Theory and Techniques*, vol. 25, no. 8, pp. 631–647, Aug. 1977.
[5] E. Bogatin, *Signal and Power Integrity — Simplified*, 3rd ed., Boston, MA, USA: Prentice Hall, 2018, Ch. 7 & Ch. 11.
[6] H. W. Ott, *Electromagnetic Compatibility Engineering*, Hoboken, NJ, USA: John Wiley & Sons, 2009, Ch. 16.
[7] C. R. Paul, *Introduction to Electromagnetic Compatibility*, 2nd ed., Hoboken, NJ, USA: John Wiley & Sons, 2006.
[8] Rogers Corporation, *RO4000 Series High Frequency Circuit Materials (RO4350B / RO4003C) Data Sheet*, Rev. 2022.
