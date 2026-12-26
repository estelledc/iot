---
schema_version: '1.0'
id: potting-compound-sensor-protection
title: 灌封材料在传感器防护中的选型与工艺
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - conformal-coating-iot-protection
tags:
  - 灌封
  - 环氧树脂
  - 硅胶
  - 聚氨酯
  - IP防护
  - 传感器封装
  - 热管理
---
# 灌封材料在传感器防护中的选型与工艺

部署在地下管网窨井（长期水下浸没 IP68）、农业土壤深层、重卡底盘冲击区或防爆化工罐区的物联网传感节点，仅靠 $25\text{–}75\ \mu\mathrm{m}$ 厚的表面敷形涂层（三防漆）只能抵御短期凝露，无法阻挡静水压沿接缝渗入或强烈机械共振震断大电容引脚。**整体灌封（Potting / Encapsulation）**用数毫米至数十毫米厚的双组分高分子交联固化物填满整个壳体腔室，提供最高等级的水密、耐压与防拆保护 [1, 2]。但传感器节点绝非普通电源砖——盲目灌入刚性环氧树脂后，**热膨胀系数（CTE）失配产生的十余兆帕热机械应力可在第一次 $-40\ ^\circ\mathrm{C}$ 低温循环时直接拉断芯片键合金线、压死 MEMS 压力硅膜片，同时介电加载会把 $2.4\ \mathrm{GHz}$ 板载天线谐振频点拉偏数百兆赫兹导致无线失联** [3, 4]。

---

## 1. 三大灌封体系物理参数与玻璃化转变温度（$T_g$）拐点

与厚度仅数十微米、易于溶剂返修的敷形涂层（IPC-CC-830C [5]）不同，灌封胶与元器件构成了刚柔耦合的三维块体结构。环氧树脂（Epoxy）、聚氨酯（Polyurethane, PU）与加成型有机硅（Silicone）在**杨氏模量 $E$**、**玻璃化转变温度 $T_g$** 和**线性热膨胀系数 $\alpha$（CTE）**上跨越三个数量级 [1, 2]：

| 核心物理与工艺指标 | 刚性环氧树脂（如 Stycast 2850FT / 通用双组分环氧）[2] | 柔性聚氨酯（如 Loctite Stycast U2500 系） | 加成型有机硅弹性体/凝胶（如 Dow SYLGARD 184 / 527）[1] |
| :--- | :--- | :--- | :--- |
| **室温杨氏模量 $E$** | **$2\,000\text{–}8\,000\ \mathrm{MPa}$**（高刚性固体） | $5\text{–}150\ \mathrm{MPa}$（韧性橡胶态） | **$0.05\text{–}2.5\ \mathrm{MPa}$**（超低应力软胶/凝胶） |
| **硬度标尺** | Shore D $80\text{–}92$ | Shore A $40\text{–}85$ | Shore A $20\text{–}50$（凝胶为 Shore 00） |
| **玻璃化转变温度 $T_g$** | $+60\ ^\circ\mathrm{C}\text{ 至 }+130\ ^\circ\mathrm{C}$ | $-50\ ^\circ\mathrm{C}\text{ 至 }-10\ ^\circ\mathrm{C}$ | **$\approx -115\ ^\circ\mathrm{C}$**（全工业温区无玻璃态脆化拐点） |
| **热膨胀系数 $\alpha_1 / \alpha_2$** | $T < T_g$: $25\text{–}55\ \mathrm{ppm/K}$；$T > T_g$: $110\text{–}160\ \mathrm{ppm/K}$ | $120\text{–}200\ \mathrm{ppm/K}$ | $220\text{–}310\ \mathrm{ppm/K}$ |
| **固化体积收缩率** | $1.5\%\text{–}3.5\%$（反应放热高） | $0.8\%\text{–}2.0\%$（异氰酸酯怕水汽起泡） | **$< 0.1\%\text{–}0.3\%$**（铂催化加成无副产物） |
| **工作温区与返修性** | $-40\text{–}+150\ ^\circ\mathrm{C}$；**不可逆（返修即毁板）** | $-40\text{–}+120\ ^\circ\mathrm{C}$；极难剥离 | **$-55\text{–}+200\ ^\circ\mathrm{C}$**；可机械划开局部挑除 |
| **相对介电常数 $\varepsilon_r$ (@1 MHz)** | $3.6\text{–}4.8$ | $3.2\text{–}4.2$ | **$2.65\text{–}2.85$**（损耗角正切最低） |

> **关键物理陷阱——跨过 $T_g$ 的应力跳变**：任何聚合物在温度越过 $T_g$ 从玻璃态进入高弹态时，CTE 会突增 $2.5\text{–}3.5\times$（$\alpha_2 \approx 3\alpha_1$）。若选了一款 $T_g = +5\ ^\circ\mathrm{C}$ 的廉价改性聚氨酯/半刚性环氧用于严寒户外（$-40\ ^\circ\mathrm{C}$），降温跌破 $+5\ ^\circ\mathrm{C}$ 后模量 $E$ 从十余兆帕骤增至数千兆帕冻成硬块，刚好在低温脆性区把 QFN 焊盘与陶瓷电容直接拉裂！**选型铁律：$T_g$ 必须彻底避开整个产品工作温度窗口——要么选 $T_g < -50\ ^\circ\mathrm{C}$ 的软胶全程保持低模量高弹态，要么选 $T_g > +130\ ^\circ\mathrm{C}$ 的高填充低 CTE 环氧全程处于低膨胀玻璃态** [2, 6]。

---

## 2. CTE 失配热应力、热阻温升与射频失谐手算算例

### 2.1 双材料约束热机械应力对比手算（为什么 CTE 更高的有机硅反而应力低 400 倍？）

在封装可靠性力学中，当包裹层厚度远大于芯片厚度时，温度相对无应力固化温度 $T_{\mathrm{cure}}$ 变化 $\Delta T = T - T_{\mathrm{cure}}$ 在芯片/焊点界面产生的双轴热失配正应力 $\sigma_{\mathrm{th}}$ 由**模量与热膨胀差的乘积**共同决定 [6]：

$$
\sigma_{\mathrm{th}} \approx \frac{E_{\mathrm{pot}}}{1 - \nu_{\mathrm{pot}}} \cdot \bigl(\alpha_{\mathrm{pot}} - \alpha_{\mathrm{sub}}\bigr) \cdot \Delta T
$$

其中单晶硅芯片 $\alpha_{\mathrm{Si}} = 2.6\ \mathrm{ppm/K}$，FR-4 印制板面内 $\alpha_{\mathrm{FR4}} \approx 15\ \mathrm{ppm/K}$，陶瓷 MLCC $\alpha_{\mathrm{MLCC}} \approx 9.5\ \mathrm{ppm/K}$，铜引线 $\alpha_{\mathrm{Cu}} = 17\ \mathrm{ppm/K}$。

**不跳步手算对比**：设灌封体在 $T_{\mathrm{cure}} = +25\ ^\circ\mathrm{C}$ 固化无初应力，随后放入寒区冷库跌至 $T = -40\ ^\circ\mathrm{C}$（$\lvert \Delta T \rvert = 65\ \mathrm{K}$），计算包裹在硅基 MEMS 传感裸片（$\alpha_{\mathrm{Si}} = 2.6\ \mathrm{ppm/K}$）表面的界面压迫应力：

1. **方案 A：未填充通用刚性环氧树脂**（$E_{\mathrm{epoxy}} = 3\,000\ \mathrm{MPa}$，$\nu = 0.35$，$\alpha_{\mathrm{epoxy}} = 55\ \mathrm{ppm/K}$）：

    $$\sigma_{\mathrm{epoxy}} \approx \frac{3\,000\ \mathrm{MPa}}{1 - 0.35} \times (55 - 2.6) \times 10^{-6}\ \mathrm{K}^{-1} \times 65\ \mathrm{K} = 4\,615.4 \times 3.406 \times 10^{-3} = \mathbf{15.72\ \mathrm{MPa}}$$

    **灾难性后果核验**：
    - 一颗标准大气压量程（$100\ \mathrm{kPa} = \mathbf{0.10\ \mathrm{MPa}}$）的 MEMS 压力传感器（如 Bosch BMP388/BME280 [3]），$15.72\ \mathrm{MPa}$ 的封装收缩挤压应力高达**满量程气压的 157 倍**，硅薄膜直接被压溃破裂或零点永久偏移报废！
    - 对开封或 COB 板上直径 $d = 25\ \mu\mathrm{m}$（截面积 $A_w = \pi (12.5\ \mu\mathrm{m})^2 = 4.91 \times 10^{-4}\ \mathrm{mm}^2$）的键合金线（抗拉断裂力仅约 $8\text{–}10\ \mathrm{gf} \approx 0.08\text{–}0.10\ \mathrm{N}$），胶体微裂纹或脱层剪切在 $15.7\ \mathrm{MPa}$ 级别应力集中下极易发生**金线颈缩拉断（Wire Sweep / Heel Fracture）**。

2. **方案 B：加成型有机硅弹性体（Dow SYLGARD 184 [1]）**（$E_{\mathrm{sil}} = 1.3\ \mathrm{MPa}$，$\nu = 0.48$，$\alpha_{\mathrm{sil}} = 270\ \mathrm{ppm/K}$）：

    $$\sigma_{\mathrm{sil}} \approx \frac{1.3\ \mathrm{MPa}}{1 - 0.48} \times (270 - 2.6) \times 10^{-6}\ \mathrm{K}^{-1} \times 65\ \mathrm{K} = 2.50 \times 1.738 \times 10^{-2} = \mathbf{0.043\ \mathrm{MPa}}\ (43\ \mathrm{kPa})$$

    若改用更软的**有机硅凝胶（Silicone Gel，如 SYLGARD 527，$E \approx 0.02\ \mathrm{MPa}$）**，界面应力更直降至 **$<0.7\ \mathrm{kPa}$**！这就是为何尽管有机硅 CTE 比环氧大 $5$ 倍，其传递到脆弱 MEMS 振膜、晶振与大尺寸 1210 MLCC 焊点上的应力却低了 **360 倍到上万倍**。

### 2.2 灌封胶导热账本与 $2.4\ \mathrm{GHz}$ 天线介电频偏手算

1. **导热改善还是恶化？**
    静态空气导热系数仅 $0.026\ \mathrm{W/(m\cdot K)}$，但薄空气腔存在自然对流；未填充纯树脂导热系数 $\kappa \approx 0.18\text{–}0.22\ \mathrm{W/(m\cdot K)}$，若浇筑了 $d = 12\ \mathrm{mm}$ 厚胶层把一颗功耗 $P = 1.5\ \mathrm{W}$、有效单面散热面积 $A = 2.0\ \mathrm{cm}^2 = 2.0 \times 10^{-4}\ \mathrm{m}^2$ 的 DC-DC/LDO 包在腔体中央，仅穿过胶层的传导热阻 $R_{\mathrm{th}} = \frac{d}{\kappa A} = \frac{0.012}{0.20 \times 2.0 \times 10^{-4}} = \mathbf{300\ \mathrm{K/W}}$（实际上三维球面扩散热阻约占一维柱体的 $1/4\text{–}1/3$，仍高达 $75\text{–}100\ \mathrm{K/W}$），足以把稳压器焖至热关断！
    **对策**：对总热耗 $>1\ \mathrm{W}$ 的腔体，必须选用**氧化铝（$\mathrm{Al_2O_3}$）填充导热灌封胶**（$\kappa = 1.2\text{–}2.0\ \mathrm{W/(m\cdot K)}$，同时顺带把环氧 CTE 从 $55\ \mathrm{ppm/K}$ 压低至 $22\ \mathrm{ppm/K}$），并将功率管紧贴铝壳内壁（胶厚控制在 $\le 1.5\ \mathrm{mm}$，此时一维热阻骤降至 $\frac{0.0015}{1.5 \times 2 \times 10^{-4}} = \mathbf{5.0\ \mathrm{K/W}}$）。

2. **板载射频天线被灌封后的严重失谐**：
    PCB 倒 F 天线（IFA）原本在空气-FR4 混合媒质（等效介电常数 $\varepsilon_{\mathrm{eff,air}} \approx 1.6$）中调谐于 $f_0 = 2.44\ \mathrm{GHz}$。一旦被相对介电常数 $\varepsilon_r = 3.8$ 的环氧灌封料完整覆盖（等效介电常数升至 $\varepsilon_{\mathrm{eff,pot}} \approx 3.7$），电磁波波长缩短，天线实际谐振频率漂移至：

    $$f_{\mathrm{pot}} \approx f_0 \sqrt{\frac{\varepsilon_{\mathrm{eff,air}}}{\varepsilon_{\mathrm{eff,pot}}}} = 2.44 \times \sqrt{\frac{1.6}{3.7}} \approx \mathbf{1.60\ \mathrm{GHz}}$$

    在原 $2.44\ \mathrm{GHz}$ 工作频点处回波损耗 $S_{11}$ 从 $-18\ \mathrm{dB}$ 恶化至 $-1.5\ \mathrm{dB}$，辐射效率暴跌 $90\%$ 以上！**工程铁律：要么用围坝（Dam-and-Fill）在天线净空区（Keep-out Area）严禁进胶，要么必须在最终厚度灌封状态下用矢量网络分析仪重新剪短天线物理臂长做二次调谐**。

---

## 3. 传感器敏感窗口分区隔离与真空脱泡工艺控制

绝不能把所有传感元件“一锅端”封死。不同传感机理必须设计专用窗口与呼吸通道：

```text
                [ ePTFE 膨体聚四氟乙烯透气防水膜 (IP67/IP68 透汽不透液水) ]
                                    │
         ┌──────────────────────────┴──────────────────────────┐
         │              洁净空气/被测气体微型传感小腔            │
         │         [MEMS 气压/温湿度 / 电化学气体传感器]         │
         ├─── 高触变性围坝胶 (Dam) ──┐   ┌── 围坝胶 (硅胶O型圈压紧)─┤
         │ 导热/低应力主灌封胶 (Fill) │   │ 主灌封胶完全包裹焊点  │
═════════╧══════════════════════════╧═══╧══════════════════════╧═════════ PCB
```

1. **绝压/表压、温湿度、声学与气体传感器**：严禁任何固态或橡胶灌封胶接触感压硅膜片或透气孔 [3]！（注：极少数深海耐高压液媒传递设计仅允许在不锈钢波纹管或专用无气泡低粘度氟硅油腔内导压，普通 RTV 硅胶覆在气压计小孔上同样会彻底堵死气路。）标准工艺是用硅橡胶密封套（ Elastomer Grommet）压紧传感器顶面，外侧贴覆 **ePTFE 微孔防水透气膜**（孔径 $\sim 0.2\ \mu\mathrm{m}$，阻挡液态水滴但允许水蒸气和气体分子扩散平衡内外压差），仅对周边 PCB 焊点做围坝灌封。
2. **双组分真空脱泡与阶梯固化防爆聚**：
    - **称重与脱泡**：A/B 组分电子秤配比误差控制在 $\le \pm 2\%$；混合后放入真空箱抽至 $-0.095\ \mathrm{MPa}$（残压 $< 50\ \mathrm{mbar}$），观察液面泡沫剧烈膨胀再完全塌陷破裂（持续 $5\text{–}10\ \mathrm{min}$）；沿壳体最低角倾斜细流缓注，严禁从高处垂直砸向元件底部形成气阱（Air Trap）。
    - **厚层环氧放热失控（Exotherm Runaway）**：环氧交联是强放热反应；单次浇注厚度超过 $25\ \mathrm{mm}$ 的大腔体时，中心热量散不出去会使反应速率指数自加速，芯部峰值温度可冲破 **$180\text{–}220\ ^\circ\mathrm{C}$**，直接把塑料连接器烫熔、把胶体烧焦碳化开裂。厚件必须分两次分层浇注，或采用“$25\ ^\circ\mathrm{C}$ 凝胶 $4\ \mathrm{h} \rightarrow 65\ ^\circ\mathrm{C}$ 后固化 $2\ \mathrm{h}$”的阶梯升温制度 [2]。

---

## 4. 真实失效边界与化学中毒防坑

1. **低分子环状硅氧烷（$D_3\text{–}D_6$）挥发毒化气体传感器与继电器触点**
    - **失效机理**：廉价缩合型单组分 RTV 硅胶（脱醇型/脱酸型，尤其脱醋酸型还会直接腐蚀铜走线！）及未精馏脱低沸物的普通有机硅，长期缓慢释放挥发性环状硅氧烷（Cyclic Siloxanes）。① 一旦被吸入催化燃烧式可燃气体探头（Pellistor）或金属氧化物（MOX）VOC 传感器，会在 $450\ ^\circ\mathrm{C}$ 铂丝催化剂表面裂解生成致密二氧化硅玻璃层，**数天内令甲烷报警器永久中毒零响应**；② 在非密封电磁继电器触点电弧高温下生成绝缘 $\mathrm{SiO_2}$ 粉末导致触点开路失效。
    - **工程对策**：凡含催化/MOX 气体传感器或非气密触点的整机，严禁使用普通有机硅灌封，应改用低释气聚氨酯/环氧，或采购经受控挥发物认证（Controlled Volatility, $\sum D_4\text{–}D_{10} < 50\ \mathrm{ppm}$）的电子级加成型硅胶 [1]。
2. **铂催化剂“中毒”导致加成型有机硅永远不固化（流鼻涕现象）**
    - **失效机理**：双组分加成型有机硅（如 SYLGARD 184）依赖百万分之几浓度的铂络合物催化。若 PCB 上残留**含硫橡胶垫圈、含锡/胺类免洗助焊剂残渣或前道缩合型锡催化硅胶**，接触界面的铂催化剂会立即失活，导致壳体上半部已固化、紧贴 PCB 焊盘的 $0.5\ \mathrm{mm}$ 底层永远保持黏稠液态，湿气顺着液膜长驱直入 [1]。
    - **工程对策**：量产导入前必须拿带真实助焊剂工艺的 PCBA 实板做局部涂覆兼容性验证，必要时先进行超声波洗板烘干并涂刷专用底涂剂（Primer，如 Dow OS-1200）。
3. **聚氨酯吸水发泡胀破外壳**
    - **失效机理**：聚氨酯 B 组分异氰酸酯（$-\mathrm{NCO}$）遇微量水汽即反应释放 $\mathrm{CO}_2$ 气体（$-\mathrm{NCO} + \mathrm{H_2O} \to -\mathrm{NH_2} + \mathrm{CO_2}\uparrow$）。梅雨季若 PCBA 未经 $80\ ^\circ\mathrm{C} \times 2\ \mathrm{h}$ 预烘除湿就直接灌注聚氨酯，固化后胶体内部会像面包一样布满蜂窝孔洞，绝缘耐压与 IP68 防水彻底归零 [2]。

---

## 5. 参考文献

[1] Dow Inc. *DOWSIL / SYLGARD 184 Silicone Elastomer Technical Data Sheet* (Form No. 11-3184-01), & *Silicone Encapsulants and Gels Selection Guide for Electronics*, 2022.
[2] Henkel Corporation. *LOCTITE Stycast Potting and Encapsulation Materials Design & Selection Guide* (Epoxy, Polyurethane, and Silicone Systems), 2022.
[3] Bosch Sensortec GmbH. *Handling, Soldering and Mounting Instructions for Pressure Sensors (BMP388 / BMP390 / BME280)*, Document BST-BME280-HS006, 2021.
[4] International Electrotechnical Commission. *IEC 60529: Degrees of Protection Provided by Enclosures (IP Code)*, Consolidated Edition 2.2, 2013.
[5] IPC — Association Connecting Electronics Industries. *IPC-CC-830C: Qualification and Performance of Electrical Insulating Compound for Printed Wiring Assemblies*, 2018.
[6] Suhir, E. "Calculated Thermally Induced Stresses in Adhesively Bonded and Soldered Assemblies." *International Symposium on Microelectronics (ISHM)* / *ASME Journal of Applied Mechanics*, 1986.
