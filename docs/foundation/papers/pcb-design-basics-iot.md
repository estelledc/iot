---
schema_version: '1.0'
id: pcb-design-basics-iot
title: IoT设备PCB设计基础：布局布线规则
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 18
prerequisites:
  - decoupling-capacitor-placement
  - pcb-ground-plane-partitioning
  - emc-fundamentals-iot-device
tags:
  - PCB布局
  - 布线规则
  - 地平面
  - 去耦
  - 天线净空
  - DRC
  - IoT硬件
---
# IoT设备PCB设计基础：布局布线规则

一块集成了无线 SoC（如 nRF52840 或 STM32WB55）、同步降压（Buck）转换器、24 位高精度传感器前端与 $2.4\text{ GHz}$ 板载天线的物联网节点，常常面临尴尬的首板症状：原理图网络连接 100% 跑通了 ERC 检查，板子焊好也能点亮固件，但一开无线发射，模拟 ADC 底噪就跳变几百个 LSB；一进暗室测辐射，开关电源二次谐波超标 $12\text{ dB}$；装进塑料外壳后，蓝牙通信距离从空旷 $80\text{ m}$ 缩水到不到 $8\text{ m}$。

问题几乎全部出在印制电路板（Printed Circuit Board, PCB）的物理几何上：PCB 上的铜箔不是理想零阻抗连线，而是由分布电阻、回路电感与层间电容耦合而成的三维电磁网络。要把原理图变成稳定量产的硬件，必须在落笔拉第一根线之前，把**功能分区、供电压降与载流、高频镜像回流平面、射频净空区及 DRC 制造约束**逐项算清楚。

---

## 1. 设计输入到制造输出的工程流与分区拓扑

一套规范的 IoT 硬件版图流程从机械结构与电磁分区锁定开始，而不是打开 EDA 软件直接自动放置元件：

```text
机械板框 DXF + 结构限高 + 连接器/天线坐标锁定
       │
       ▼
叠层与阻抗预算 (确定层数、铜厚、介质厚度 H、50 Ω 射频线宽)
       │
       ▼
四域物理分区布局 (电源热环区 / 数字核心区 / 模拟精密区 / 射频净空区)
       │
       ▼
关键网络优先布线 (RF 50 Ω 馈线 → 晶振与差分时钟 → 开关电源大电流环 → 普通 GPIO)
       │
       ▼
连续参考地覆铜与缝合过孔 (Stitching Vias) + DRC / DFM 规则门禁 ──► Gerber X2 / ODB++ 与钻孔表
```

### 1.1 混合信号 IoT 单板的四域单向流布局

在一块 $30\text{ mm} \times 50\text{ mm}$ 的典型电池供电传感节点上，噪声源（DC-DC 开关节点、数字快速翻转 IO）与敏感源（微伏级传感器放大器、$-96\text{ dBm}$ 灵敏度的射频低噪放 LNA）共处一室。物理分区的核心原则是**按电流幅值与边沿速率单向排列，严禁各域电流回流路径在参考地平面上交叉穿插**：

```text
+-------------------------------------------------------------------+
| [电池/USB入口] ──► [TVS/EMI滤波]                                  |
|       │                                                           |
|       ▼                                                           |
|  ┌─────────────────┐        ┌──────────────────┐                  |
|  │ 1. 电源转换区    │        │ 3. 模拟传感前端   │ ◄── 传感器探头   |
|  │ Buck SW 热环最小 │──LDO──►│ 运放/基准源/ADC  │     远离热源与RF |
|  └────────┬────────┘        └────────┬─────────┘                  |
|           │ VDD_DIG                  │ SPI / I2C (串接 33 Ω 阻尼)  |
|           ▼                          ▼                            |
|  ┌─────────────────────────────────────────────┐                  |
|  │ 2. 数字与无线 SoC 核心区 (MCU + 紧贴去耦电容) │                  |
|  │ 32 MHz / 32.768 kHz 晶振紧靠引脚、外围包地    │                  |
|  └──────────────────────┬──────────────────────┘                  |
|                         │ 50 Ω 共面波导馈线 + π 型匹配             |
|                         ▼                                         |
|  ┌─────────────────────────────────────────────┐                  |
|  │ 4. 射频板边净空区 (Keep-out: 全层禁铜/禁器件) │  <-- 板角/板边   |
|  └─────────────────────────────────────────────┘                  |
+-------------------------------------------------------------------+
```

各分区的硬性几何约束：
1. **连接器与防护先行**：ESD 防护二极管（TVS）必须紧贴外部连接器焊盘（走线长度 $\le 3\text{ mm}$），确保 $8\text{ kV}$ 静电脉冲先经 TVS 泄入机壳/主地平面，绝不能绕过或先经过 MCU 引脚再到 TVS。
2. **开关电源热环压缩**：Buck 转换器的输入陶瓷电容 $C_{\text{in}}$、内部高侧开关管与续流回路承载着极高 $\frac{dI}{dt}$ 的断续脉冲电流，其围成的物理环路面积必须压到 $< 10\text{ mm}^2$，电感下方禁止走任何敏感模拟或时钟线。
3. **晶振局部隔离**：高速主晶振（如 $32\text{ MHz}$）与实时时钟晶振（$32.768\text{ kHz}$）走线长度控制在 $5\text{--}8\text{ mm}$ 以内，负载电容紧靠晶振焊盘，晶振正下方表层与相邻层保持完整参考地，不穿插任何数字信号线。

---

## 2. 电源走线直流压降、温升载流与高频回流物理公式

许多初学者用同样的 $0.2\text{ mm}$（约 $8\text{ mil}$）默认线宽连通全板所有网络，结果蜂窝模组（如 LTE Cat.1 或 GSM 突发发射）抽吸 $2.0\text{ A}$ 峰值电流时直接触发欠压掉电复位，或者高速 SPI 时钟跨过一条地平面裂隙导致辐射发射崩溃。这两类故障完全可以用两组闭合公式提前算出。

### 2.1 铜箔直流电阻与 IPC-2152 载流温升手算

PCB 标准铜厚通常以盎司每平方英尺（$\text{oz/ft}^2$）标称，$1\text{ oz}$ 铜箔对应的物理厚度为 $t = 35\,\mu\text{m} = 3.5\times 10^{-5}\text{ m}$（$0.5\text{ oz}$ 为 $17.5\,\mu\text{m}$，$2\text{ oz}$ 为 $70\,\mu\text{m}$）。在室温 $25\,^\circ\text{C}$ 下，电解铜电阻率 $\rho_{25} = 1.72\times 10^{-8}\,\Omega\cdot\text{m}$，温度系数 $\alpha_{\text{Cu}} \approx 0.00393\,\text{K}^{-1}$。一段长度为 $L$、线宽为 $W$、厚度为 $t$ 的矩形走线直流电阻及温度 $T$ 下的修正值为：

$$R_{\text{DC}}(T) = \rho_{25}\left[1 + \alpha_{\text{Cu}}(T - 25\,^\circ\text{C})\right] \frac{L}{W \cdot t}$$

同时，根据 **IPC-2152**（及工程简化版 IPC-2221B Section 6.2）经验拟合法则，走线允许持续通过的最大直流/均方根电流 $I$（单位 $\text{A}$）与允许温升 $\Delta T$（单位 $^\circ\text{C}$）和横截面积 $A_{\text{mil}^2}$（单位 $\text{mil}^2$，注：$1\text{ oz}$ 铜厚约为 $1.378\text{ mil}$，$1\text{ mm} = 39.37\text{ mil}$）满足幂律关系：

$$I = k \cdot (\Delta T)^{0.44} \cdot \left(A_{\text{mil}^2}\right)^{0.725}$$

式中外层走线（空气自然对流）系数 $k = 0.048$，内层走线散热较差取 $k = 0.024$。

**手算算例（蜂窝 IoT 模组供电线宽核算）**：
设一块工业采集终端由 $3.8\text{ V}$ 锂亚/超级电容组给 LTE Cat.1 模组供电，供电走线单程长度 $L = 45\text{ mm}$，外层铜厚 $1\text{ oz}$（$t = 35\,\mu\text{m} \approx 1.378\text{ mil}$），发射突发峰值电流 $I_{\text{peak}} = 2.0\text{ A}$，模组最低工作电压门槛要求供电回路总压降（含地回流）不超过 $\Delta V_{\max} = 80\text{ mV}$，且持续 $2.0\text{ A}$ 测试下走线温升不超过 $\Delta T = 10\,^\circ\text{C}$。
1. **若误用默认细线 $W_1 = 0.25\text{ mm}$（约 $10\text{ mil}$）**：
    - 在环境与发热叠加至 $T = 65\,^\circ\text{C}$ 时，$\rho_{65} = 1.72\times 10^{-8} \times [1 + 0.00393 \times (65 - 25)] \approx 1.99\times 10^{-8}\,\Omega\cdot\text{m}$；
    - 单程正极走线电阻 $R_{\text{pos}} = \frac{1.99\times 10^{-8} \times 0.045}{0.25\times 10^{-3} \times 3.5\times 10^{-5}} = \mathbf{0.102\,\Omega}$（即 $102\text{ m}\Omega$）；
    - 若地线也同样细，双程压降 $\Delta V = 2 \times 2.0\text{ A} \times 0.102\,\Omega = \mathbf{408\text{ mV}} \gg 80\text{ mV}$！模组在发射瞬间电压直接跌至 $3.39\text{ V}$，引发功放削顶或掉线重启。
2. **按温升与压降双指标反推合规线宽 $W_2$**：
    - **按温升 $\Delta T = 10\,^\circ\text{C}$ 算横截面积**：由 $2.0 = 0.048 \times 10^{0.44} \times A^{0.725} = 0.048 \times 2.754 \times A^{0.725} = 0.1322\, A^{0.725}$，解得 $A = (2.0 / 0.1322)^{1/0.725} = (15.13)^{1.379} \approx \mathbf{42.4\text{ mil}^2}$；对应 $1\text{ oz}$ 外层最小线宽 $W_{\text{thermal}} = \frac{42.4\text{ mil}^2}{1.378\text{ mil}} \approx 30.8\text{ mil} \approx \mathbf{0.78\text{ mm}}$。
    - **按压降 $\Delta V_{\max} = 80\text{ mV}$（完整地平面回流电阻可忽略，$\le 3\text{ m}\Omega$，正极允许电阻 $R_{\max} = 37\text{ m}\Omega$）算线宽**：

        $$W_{\text{drop}} \ge \frac{\rho_{65} \cdot L}{R_{\max} \cdot t} = \frac{1.99\times 10^{-8} \times 0.045}{0.037 \times 3.5\times 10^{-5}} \approx 6.91\times 10^{-4}\text{ m} = \mathbf{0.69\text{ mm}}$$

    - **工程定案**：取两者更严值并留余量，供电主干线宽必须设为 **$\ge 1.2\text{--}1.5\text{ mm}$（或直接铺局部电源多边形铜皮）**，此时正极单程压降被压低至 $33\text{ mV}$ 以内。

### 2.2 高频返回电流镜像分布与跨分割环路电感惩罚

直流电流走“电阻最小路径”（抄直线捷径回到电源负极），而频率高于数百 $\text{kHz}$ 的交变或快速边沿数字电流走**“回路电感最小路径”**——即紧贴在信号走线正下方的参考地平面表层反向流动。设微带线距离下方完整参考地平面的介质厚度为 $H$，走线中心横向坐标为 $x = 0$，则地平面上的返回电流线密度 $J(x)$（单位 $\text{A/m}$）服从洛伦兹分布：

$$J(x) = \frac{I_0}{\pi H \left[1 + \left(\dfrac{x}{H}\right)^2\right]}$$

对横向范围 $[-kH, +kH]$ 积分，落在走线正下方左右 $\pm kH$ 宽度带内的返回电流占总电流 $I_0$ 的比例为：

$$\eta(k) = \frac{1}{I_0}\int_{-kH}^{+kH} J(x)\,dx = \frac{2}{\pi}\arctan(k)$$

代入具体倍数即可看清介质厚度 $H$ 的决定性作用：
- 在 $\pm 1H$ 范围内：集中了 $\frac{2}{\pi}\arctan(1) = \mathbf{50.0\%}$ 的返回电流；
- 在 $\pm 3H$ 范围内：集中了 $\frac{2}{\pi}\arctan(3) \approx \mathbf{79.5\%}$ 的返回电流；
- 在 $\pm 5H$ 范围内：集中了 $\frac{2}{\pi}\arctan(5) \approx \mathbf{87.4\%}$ 的返回电流。

对比 **双面板（$H = 1.53\text{ mm}$）** 与 **四层板（L1–L2 半固化片 $H = 0.20\text{ mm}$）**：
- 四层板上，$80\%$ 的高频返回电流被死死锁在信号线下方左右仅 **$\pm 0.60\text{ mm}$** 的极窄铜带里，信号与镜像回流形成的单位长度环路电感仅约 $0.3\text{ nH/mm}$，相邻相距 $1.0\text{ mm}$ 的走线回流几乎互不重叠；
- 双面板上，$80\%$ 的返回电流横向摊开到 **$\pm 4.6\text{ mm}$**，不仅相邻信号共享回流引发剧烈串扰，更糟糕的是双面板底面往往还被迫穿插其他横向信号线，把地铜皮割出一道道缺口（Slot）。一旦一根上升时间 $t_r = 1.5\text{ ns}$、峰值瞬态电流 $\Delta I = 40\text{ mA}$ 的 SPI 时钟线跨过一条长 $15\text{ mm}$ 的地平面断槽，返回电流被迫绕槽边缘走一圈，局部附加环路电感瞬间激增 $\Delta L \approx 12\text{ nH}$，不仅在槽两端感应出 $V_{\text{slot}} = \Delta L \frac{\Delta I}{t_r} = 12\times 10^{-9} \times \frac{0.04}{1.5\times 10^{-9}} = \mathbf{0.32\text{ V}}$ 的共模激励电压，还会把整块地平面驱动成一具高效的缝隙偶极子辐射天线！

---

## 3. 混合信号接地、板载射频净空与 2/4 层选型决策

### 3.1 为什么“把模拟地 AGND 和数字地 DGND 彻底割开”往往是灾难？

早期低频教材常建议将 AGND 与 DGND 用物理沟槽割开、仅在单点用 $0\,\Omega$ 电阻或磁珠相连。在现代高集成度 IoT SoC（同一颗芯片既有数字内核又有内置 SAR ADC 与射频收发器）板上，盲目割地是最常见的 EMC 翻车根源：只要有任何一根 SPI/I2C/PWM 走线不小心跨过了 AGND–DGND 分割沟，这根线的返回电流就被迫绕远路穿过单点桥接处，把高频开关噪声直接灌进模拟参考点。

工程上更稳妥的做法是**“统一完整地平面 + 严格物理分区”**（参见 [去耦电容选型与PCB放置策略](decoupling-capacitor-placement.md) 与 [IoT设备EMC电磁兼容性基础与标准](emc-fundamentals-iot-device.md)）：
- 全板共享一整张不割裂的连续地平面；
- 模拟器件全部摆在板的一侧，数字与开关电源摆在另一侧；由于高频返回电流天然紧贴信号线正下方 $\pm 3H$ 流动，只要数字走线不踏入模拟分区的上空，数字回流就不会污染模拟区域的地电位！

### 3.2 天线净空区（Keep-out）与 2 层 / 4 层选型硬指标

对于带板载 PCB 天线或陶瓷贴片天线的 $2.4\text{ GHz}$ / Sub-GHz 节点，天线本质上是靠激励“天线辐射体 + 主板参考地平面”共同向自由空间辐射电磁波的开放谐振器：
- **全层净空铁律**：天线辐射区正下方从顶层（Top）到底层（Bottom）的**所有铜层必须 100% 挖空**，严禁铺地、严禁走线、严禁打过孔或放置电池/金属螺丝/屏蔽罩；天线外侧应紧贴板边或板角，远离金属外壳至少 $5\text{--}10\text{ mm}$（详细谐振与匹配计算见 [IoT设备PCB板载天线设计](pcb-antenna-design-iot.md)）。
- **馈线受控阻抗**：从射频芯片 `ANT` 引脚到匹配网络及天线馈点的微带线或接地共面波导（GCPW）必须按 $50\,\Omega$ 特征阻抗控宽，并在两侧打满间隔 $\le 1.5\text{ mm}$（小于 $2.4\text{ GHz}$ 介质波长的 $\lambda_g / 20 \approx 3.3\text{ mm}$）的接地缝合过孔（Via Fence）。

| 选型评估维度 | 双面板（2-Layer, $1.6\text{ mm}$） | 四层板（4-Layer, Sig-GND-PWR-Sig） |
|---|---|---|
| **$50\,\Omega$ 微带线线宽** | 高达 $\sim 2.85\text{ mm}$（远宽于芯片焊盘，只能改用紧密间距 GCPW 勉强逼近） | 仅 **$0.30\text{--}0.38\text{ mm}$**（与 QFN/BGA 射频引脚直接平顺衔接） |
| **底层完整参考地** | 极难维持（底面走线不可避免切碎地铜皮） | L2 层可 100% 保留为无割裂完整主地平面 |
| **辐射发射裕量** | 环路面积大，过 CISPR 32 Class B 极易反复改板 | 回流紧贴 L2，辐射场强通常比同电路双面板低 **$10\text{--}15\text{ dB}$** |
| **适用产品边界** | 低速传感主板 + 已自带屏蔽罩与板载认证天线的成品邮票孔无线模组 | 裸芯片级 RF SoC（nRF52/ESP32/STM32WB）、USB 2.0 HS、高速 SPI 或紧凑穿戴板 |

---

## 4. 真实失效边界与工程代价

1. **双面板“省小钱花大钱”的认证返工边界**：
    在打样及中试批量（千片级）下，常规 $50\text{ mm} \times 50\text{ mm}$ 四层 FR-4 裸板与双面板的单板制造成本差价仅约 $0.08\text{--}0.20\text{ USD}$。一旦为了省这笔差价在裸芯片射频板上硬上双面板，只要在 FCC / CE / SRRC 辐射杂散或 CISPR 32 暗室测试中挂掉一次，单次暗室重测与改版工期延误就高达数千美元，直接吞噬数万片量产才省下的板材费。**定量决策线**：凡板上存在裸芯片射频走线、时钟上升沿 $t_r < 2\text{ ns}$ 的外设总线（如 $> 25\text{ MHz}$ QSPI、SDIO、RMII 以太网）或 $> 12\text{ bit}$ 精密模拟采集，一律从四层板起步（详见 [PCB叠层设计与阻抗控制](pcb-stackup-layer-design.md)）。
2. **盘中孔（Via-in-Pad）偷锡导致 QFN/BGA 虚焊**：
    为了缩短去耦电容或芯片散热焊盘（EPAD）过孔路径，若在普通无塞孔工艺下直接把通孔打在 SMD 焊盘上，回流焊熔融锡膏会顺着孔壁毛细作用流向板底（Solder Wicking），造成焊盘空洞或开路虚焊。**定量约束**：除非明确下单采用树脂塞孔电镀盖帽工艺（VIPPO，成本上浮约 $15\%\text{--}25\%$），否则普通通孔边缘距 SMD 焊盘边缘必须留出 **$\ge 0.15\text{--}0.20\text{ mm}$** 的阻焊桥（Solder Mask Dam）阻断锡膏流失（详见 [PCB可制造性设计DFM检查清单](pcb-dfm-design-for-manufacturing.md)）。
3. **高压智能家居节点的爬电距离与电气间隙击穿**：
    带市电 $220\text{ V}_{\text{AC}}$ 继电器或非隔离计量芯片（如智能插座、电表模块）的 IoT 板，绝不能套用低压数字板的 $0.15\text{ mm}$ 间距规则。按 **IPC-2221B Table 6-1** 与 **IEC 62368-1** 安规要求，一次侧火零线（峰值 $> 311\text{ V}$）与二次侧低压 MCU 地之间，在污染等级 2 条件下的加强绝缘爬电距离（Creepage）必须 **$\ge 5.0\text{--}6.4\text{ mm}$**，空间不足时必须在高低压之间铣出宽度 **$\ge 1.5\text{--}2.0\text{ mm}$** 的物理隔离镂空槽（Milled Air Slot）。
4. **孤岛死铜（Floating Copper Islands）变成寄生谐振天线**：
    大面积自动铺铜（Polygon Pour）在密集过孔和走线夹缝中极易生成一端悬空或完全孤立的细长尖角铜皮。当铜皮长度接近高频谐波的四分之一介质波长时，会通过容性耦合二次辐射骚扰。工程收尾必须勾选 EDA 的 `Remove Dead Copper` 并在所有保留地铜末端打上接地缝合过孔。

---

## 参考文献

[1] IPC-2221B, *Generic Standard on Printed Board Design*, Association Connecting Electronics Industries (IPC), Nov. 2012.
[2] IPC-2152, *Standard for Determining Current Carrying Capacity in Printed Board Design*, IPC, Aug. 2009.
[3] IPC-7351B, *Generic Requirements for Surface Mount Design and Land Pattern Standard*, IPC, June 2010.
[4] H. W. Ott, *Electromagnetic Compatibility Engineering*, Hoboken, NJ, USA: John Wiley & Sons, 2009, Ch. 16 (PCB Layout and Stackup).
[5] E. Bogatin, *Signal and Power Integrity — Simplified*, 3rd ed., Boston, MA, USA: Prentice Hall, 2018.
[6] STMicroelectronics, *Development of RF Hardware Using STM32WB Microcontrollers*, Application Note AN5165, Rev. 6, 2022.
[7] Nordic Semiconductor, *General PCB Design Guidelines for nRF52 Series*, White Paper nWP-036, v1.1, 2020.
[8] IEC 62368-1:2023, *Audio/video, information and communication technology equipment — Part 1: Safety requirements*, 4th ed., IEC, 2023.
