---
schema_version: '1.0'
id: low-noise-pcb-layout-analog
title: 低噪声模拟信号PCB布局设计规则
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - pcb-ground-plane-partitioning
  - decoupling-capacitor-placement
tags:
  - 低噪声
  - 模拟PCB
  - 地平面
  - 屏蔽
  - ADC
  - 串扰
  - 布局
---
# 低噪声模拟信号PCB布局设计规则

在原理图仿真工具（SPICE）里，一条连接高阻传感器与 24-bit ADC 的铜皮走线只是一根零电阻、零电感、零漏电的理想黑线；可一旦制板贴片上电，这根 $3\text{ cm}$ 长的 FR-4 顶层走线立刻展现出四种破坏微弱信号的真实物理属性：它与相邻 $10\text{ MHz}$ SPI 时钟线之间存在 $0.5\text{ pF}$ 寄生互容；它与地回流围成的环路同板载 Buck 电感构成互感变压器；沾染了微量助焊剂水汽的阻焊层表面向邻近 $3.3\text{ V}$ 焊盘泄漏出纳安级暗电流；甚至运放两个输入焊盘因离 LDO 热源远近不同，铜—锡合金交界面都会产生数微伏的热电偶塞贝克电动势[1][2][3]。

对于 $V_{\text{REF}} = 2.5\text{ V}$ 的 16-bit ADC（$1\text{ LSB} = 38.1\text{ }\mu\text{V}$）或 24-bit $\Sigma\Delta$ ADC（有效分辨率低至 $< 1\text{ }\mu\text{V}_{\text{rms}}$），原理图选了再贵的零漂运放，只要 PCB 布局踩中上述任意一条寄生通道，有效位数（ENOB）就会凭空跌掉 3~6 位。

---

## 1. 四大板级寄生耦合方程与不跳步定量手算

任何模拟布局规则都不是玄学经验，而是直接压制下面四个物理耦合方程中的某一项变量[1][2]：

### 1.1 容性串扰（电场 $dV/dt$ 耦合）手算

当一根数字攻击走线（Aggressor，如边沿上升时间 $t_r = 2\text{ ns}$、摆幅 $\Delta V_{\text{agg}} = 3.3\text{ V}$ 的 `SPI_SCLK` 或 PWM 线）与一根源等效阻抗为 $R_S$ 的高阻模拟受害走线（Victim）平行紧邻走线 $2\text{ cm}$ 时，线间寄生互容约为 $C_m \approx 0.4\text{ pF}$。数字跳变沿通过 $C_m$ 向模拟节点注入的尖峰位移电流为：

$$I_{\text{xtalk,C}} = C_m \frac{\Delta V_{\text{agg}}}{t_r} = 0.4 \times 10^{-12}\text{ F} \times \frac{3.3\text{ V}}{2 \times 10^{-9}\text{ s}} = \mathbf{0.66\text{ mA}}$$

若该模拟节点对地总电容为 $C_g \approx 10\text{ pF}$（且短时间内高阻源 $R_S = 100\text{ k}\Omega$ 来不及泄放电荷），分压耦合在模拟线上打出的瞬态毛刺幅度高达：

$$V_{\text{spike,C}} = \Delta V_{\text{agg}} \cdot \frac{C_m}{C_m + C_g} = 3.3\text{ V} \times \frac{0.4}{0.4 + 10.0} \approx \mathbf{126.9\text{ mV}}$$

$127\text{ mV}$ 的毛刺相当于 16-bit ADC 的 **$3300\text{ 个 LSB}$**！更凶险的是，这串高速尖脉冲一旦冲进前级运放输入级，会被非线性结电容整流成永久直流偏移。
**布局硬杠杆**：减小 $C_m$！① 绝对禁止数字线与高阻模拟线同层长距离平行（必须交叉时呈 $90^\circ$ 垂直正交跨层，交叉面积仅 $\sim 0.04\text{ mm}^2$，$C_m < 2\text{ fF}$，衰减 $> 46\text{ dB}$）；② 高阻节点（如运放反相求和节点 `IN-`、跨阻 TIA 输入端、晶振脚）**走线长度压缩到 $< 3\text{–}5\text{ mm}$**，甚至把输入引脚下方的内层地铜皮局部挖空一小块以降小寄生输入电容防 TIA 自激，同时严格满足远大于 **3W/5W 间距规则**（中心距 $\ge 5$ 倍线宽时边缘场耦合衰减近 $90\%$）[1][3]。

### 1.2 感性串扰（磁场 $dI/dt$ 环路耦合）手算

当板载同步 Buck 转换器热环路或射频 PA 脉冲供电环路产生 $\frac{dI}{dt} = \frac{1.5\text{ A}}{5\text{ ns}} = 3 \times 10^8\text{ A/s}$ 的交变强磁场，若模拟差分输入对两根线散开绕行围出了哪怕 $A = 1\text{ cm}^2$ 的小环路（近距离互感 $M \approx 0.5\text{ nH}$），法拉第电磁感应定律直接在模拟环路内感应出串联误差电动势：

$$V_{\text{spike,L}} = M \frac{dI}{dt} = 0.5 \times 10^{-9}\text{ H} \times 3 \times 10^8\text{ A/s} = \mathbf{150\text{ mV}}$$

**布局硬杠杆**：压缩环路面积 $A \to 0$ 并拉大距离（磁场随距离按 $1/r^2\sim 1/r^3$ 衰减）！① 模拟差分对（如电桥 `S+/S-`、分流器开尔文采样对 `IN+/IN-`）必须**紧耦合等长并排走线**，且正下方紧贴连续无割裂的 L2 地平面（微带回流垂直间距仅 $0.15\text{–}0.2\text{ mm}$）；② 开关电源必须选用**一体成型屏蔽电感（Shielded Molded Inductor）**而非磁力线外泄的工字开口电感，且与高增益模拟前端保持 $\ge 15\text{–}20\text{ mm}$ 物理距离[1][2]。

---

## 2. 表面漏电流与有源驱动保护环（Guard Ring）精确计算

在光电二极管跨阻放大器（TIA）、pH 电极（内阻 $100\text{ M}\Omega\text{–}1\text{ G}\Omega$）或皮安级电化学传感器前端，原理图精挑细选了 $I_B = 1\text{ pA}$ 的超低偏置运放（如 TI LMP7721 或 OPA320），样板在干燥空调房测得准准的，一到梅雨季现场读数立刻漂飞几百毫伏。

**物理元凶与手算**：普通焊接后残留微量离子助焊剂的 FR-4 阻焊漆（Solder Mask）在 $85\%$ 相对湿度下，相邻 $1\text{ mm}$ 焊盘之间的表面绝缘电阻会从干燥时的 $10^{12}\text{ }\Omega$ 暴跌至 **$R_{\text{leak}} \approx 10^9\text{ }\Omega$（$1\text{ G}\Omega$）**！
若高阻输入走线（工作在 $V_{\text{in}} = 0.5\text{ V}$，源内阻 $R_S = 100\text{ M}\Omega$）紧邻一颗 $3.3\text{ V}$ 电源过孔或数字走线：

$$I_{\text{leak}} = \frac{3.3\text{ V} - 0.5\text{ V}}{10^9\text{ }\Omega} = 2.8\text{ nA} \implies \text{在 } 100\text{ M}\Omega \text{ 源内阻上产生 } \Delta V = 280\text{ mV}\text{ 灾难误差！}$$

这股 $2.8\text{ nA}$ 板面漏电流比芯片自身的 $1\text{ pA}$ 偏置电流大了 **$2800$ 倍**！

### 保护环（Guard Ring）的正确接法（绝不是接地！）

```text
  [3.3V 干扰铜皮]
       |  (2.8V 压差形成的 nA 级漏电全部被外圈裸铜 Guard Ring 截获并吸进低阻运放输出端!)
  +====v=====================================+
  ||   裸铜开窗保护环 (禁止盖绿油 Solder Mask!) ||  <-- 必须接与高阻节点【同电位】的低阻驱动源!
  ||   +---------------------------------+   ||      * 反相/TIA 输入(虚地): Guard 接干净 AGND
  ||   |   高阻传感器焊盘与输入引脚走线   |   ||      * 同相跟随器输入: Guard 接跟随器低阻输出端
  ||   +---------------------------------+   ||      * 同相放大(G>1): Guard 接反馈分压节点 Rg/Rf!
  +==========================================+
```

**为什么有效**：保护环包围在所有穿过该节点的层面（双面板则顶底层同步包环并用过孔缝合），且**阻焊层必须开窗露出裸铜（阻焊绿油本身吸潮导电！）**。当保护环被驱动至与内部高阻节点完全相等的电位（压差仅剩运放失调电压 $V_{OS} \approx 50\text{ }\mu\text{V}$）时，残余漏电流骤降至：

$$I_{\text{leak,guarded}} = \frac{50 \times 10^{-6}\text{ V}}{10^9\text{ }\Omega} = \mathbf{50\text{ fA}} \quad (\text{漏电直降 } \mathbf{56\,000\text{ 倍}}！)$$

*致命反例：如果在工作电位为 $+1.5\text{ V}$ 的同相高阻 pH 输入脚外围画了一圈接 `GND`（$0\text{ V}$）的“地线护环”，这圈距离仅 $0.3\text{ mm}$ 的地环反而制造了更近的 $1.5\text{ V}$ 漏电压差，把高阻信号直接拉死！**同相输入的保护环必须接等电位的低阻缓冲节点，绝不能无脑接 GND**！*[2][4]

---

## 3. 微伏级直流测量的隐形杀手：寄生热电偶（塞贝克效应）与对称布局

在 20~24 位分辨率的热电偶、RTD 或精密电桥前端（$1\text{ }\mu\text{V}$ 级分辨率），**PCB 上任何两种不同金属的接触面本身就是一对寄生热电偶**！
- **铜走线 — 锡铅/无铅焊料 — 镀锡铁镍合金器件引脚（如 Kovar 科伐合金引脚）**：塞贝克系数高达 **$1\text{–}5\text{ }\mu\text{V}/^\circ\text{C}$（铜-焊锡）乃至 $35\text{ }\mu\text{V}/^\circ\text{C}$（铜-科伐合金）**；氧化铜（$\text{Cu}-\text{CuO}$）更是高达数百 $\mu\text{V}/^\circ\text{C}$[2]！

```text
[错误：差分对横着朝向发热 LDO 摆放 -> 左焊盘比右焊盘高 0.5°C -> 凭空注入 2~15 uV 假直流温漂!]
  [发热 LDO / Wi-Fi SoC]  ~~~热流梯度~~~>   [R_in+] (36.5°C)    [R_in-] (36.0°C)

[正确：差分对沿等温线（垂直于热流方向）镜像对称摆放 -> 左右焊盘温差 < 0.02°C，热电势精确对消!]
  [发热 LDO / Wi-Fi SoC]  ~~~热流梯度~~~>   [R_in+] (36.2°C)
                                            [R_in-] (36.2°C)   <-- 距热源等距，位于同一等温线上!
```

只要 INA 正负输入端的两颗限流电阻沿热梯度方向一前一后放置，板载 LDO 或无线发射引起仅仅 $0.5\text{ }^\circ\text{C}$ 的两点温差，就会在差分输入端凭空注入 **$1.5\text{–}15\text{ }\mu\text{V}$ 的低频漂移电压**——这连零漂斩波运放也救不回来，因为它发生在芯片外部输入引脚之前，对运放来说与真实传感器直流信号毫无区别！**差分路径上的电阻、电容与过孔数量不仅要电气对称，更必须相对于板载热源严格处于同一条等温线上**[2][3]。

---

## 4. 四层板叠层、基准源去耦与模拟供电隔离执行清单

1. **首选四层板叠层结构**（详细地平面回流物理见 [pcb-ground-plane-partitioning.md](pcb-ground-plane-partitioning.md)）：
    - **L1（Top）**：模拟前端器件、传感器接口与数字 MCU 严格按空间左右分区摆放（**物理分区、绝不交叉穿行**）；
    - **L2（GND）**：**100% 完整无割裂的主参考地平面**，紧邻 L1（介质厚度 $0.15\text{–}0.2\text{ mm}$），为顶层所有走线提供最小电感回流与天然法拉第底面屏蔽；
    - **L3（Power）**：分割的模拟电源岛（`AVDD`）与数字电源岛（`DVDD`）；
    - **L4（Bottom）**：非敏感低速控制走线与大面积缝合铺地（每隔 $3\text{–}5\text{ mm}$ 打地过孔锚定到 L2，**严禁留下未打地过孔的孤立悬空死铜——悬空铜皮是极佳的寄生耦合谐振天线！**）[1][3]。
2. **模拟供电（`AVDD`）与基准源（`VREF`）布线铁律**：
    - 严禁直接拿给数字 MCU / 射频供电的同一条开关 Buck 输出轨喂给精密模拟前端！必须从 Buck 后经 **高 PSRR、超低噪声线性稳压器（LDO，如 TI TPS7A20 / ADI LT3042）** 单独稳压出 `AVDD`（注意普通 LDO 的电源抑制比 PSRR 在 $>100\text{ kHz}$ 开关纹波频段会跌落至 $20\text{ dB}$ 以下，故 LDO 输入前端应先串一颗直流电阻 $0.2\text{–}0.5\text{ }\Omega$ + 铁氧体磁珠滤掉 Buck 数十 MHz 开关边沿毛刺）；
    - **ADC `VREF` 基准源噪声按 $1:1$（满量程时）直接乘进采样码字**！`VREF` 走线必须短粗（$\ge 0.4\text{ mm}$），两侧包地护线，基准芯片输出电容与紧贴 ADC `REF` 引脚（距离 $< 2\text{ mm}$）的退耦电容必须严格按基准手册规定的 **等效串联电阻（ESR）稳定区间** 选型；同时在模拟信号通路上**只准用 C0G/NP0 I 类陶瓷电容或聚丙烯薄膜电容**，**严禁在模拟滤波与高阻耦合路径上使用 X7R/X5R II 类铁电陶瓷电容**（X7R 具有强烈的压电微音效应——手指敲一下电路板或风扇机械振动都会被 X7R 电容直接转化成毫伏级电脉冲灌进放大器！）[2][3]。

---

## 5. 失效边界与工程代价

- **双面板的妥协边界**：受极低成本限制只能做 2 层板时，由于板厚达 $1.6\text{ mm}$（是 4 层板 L1-L2 间距的 8 倍，环路电感大 8 倍），**底层（L2）必须当作准完整地平面死守**——所有跨线跳线尽量留在顶层或用 $0\text{ }\Omega$ 跨接电阻跳过，绝不允许在底层地平面上拉出一道 $3\text{ cm}$ 长的横向走线把地平面腰斩成两半。双面板在精心分区下通常能守住 12~14 bit ENOB；若项目指标要求 **$\ge 16\text{–}20\text{ bit}$ 真实有效精度且同板集成 Wi-Fi/BLE/DCDC**，省掉 4 层板的几美分差价必然在后期 EMC 与底噪整改中十倍奉还。

---

## 参考文献

1. H. W. Ott, *Electromagnetic Compatibility Engineering*, John Wiley & Sons, 2009, ch. 6, 12, and 13.
2. Analog Devices, *Practical Design Techniques for Sensor Signal Conditioning*, Section 12 (*Grounding, Shielding, and Guarding*), and Tutorial MT-031 (*Grounding Data Converters and Solving the Mystery of "AGND" and "DGND"*), 2009.
3. Texas Instruments, *PCB Layout Guidelines for Reduced EMI and Precision Mixed-Signal Systems*, Application Report SZZA009 / SBOA551, 2022.
4. Texas Instruments, *LMP7721 3-Femtoampere Input Bias Current CMOS Amplifier* Datasheet (Section 8.3.2: *Guarding and Board Leakage Reduction*), SNOSAW6F, 2016.
