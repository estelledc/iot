---
schema_version: '1.0'
id: pcb-ground-plane-partitioning
title: PCB地平面分割与混合信号接地策略
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - pcb-design-basics-iot
  - emc-fundamentals-iot-device
  - adc-reference-voltage-design
tags:
  - 地平面
  - 混合信号
  - 回流路径
  - ADC接地
  - EMC
  - 分区布局
---
# PCB地平面分割与混合信号接地策略

许多硬件初学者拿到一颗既有 `AGND`（模拟地）引脚又有 `DGND`（数字地）引脚的 ADC 芯片时，第一反应就是在 PCB 地平面中间大刀阔斧切开一道 $2\text{ mm}$ 宽的隔离槽，把整块板子的地切成左右两半，只在电源入口处用一颗磁珠或 $0\text{ }\Omega$ 电阻连起来，以为这样就能把数字 MCU 的开关噪声挡在模拟区门外。

结果样板一进暗室测辐射发射（CISPR 32 / FCC Part 15），$100\text{–}300\text{ MHz}$ 频段直接爆表超限 $20\text{ dB}$，而且 ADC 采回来的底噪比不割地时还大十倍！原因只有一个基本电磁学事实：**PCB 地平面根本不是一个静止的“零电位水池”，而是每一根信号线构成闭合电流环路的返回导体（Return Path）**。把地平面一刀切开，如果哪怕只有一根 SPI 时钟线或控制线跨过了这道沟槽，它的高频返回电流就会被迫绕行几厘米寻找连接桥，瞬间把一块低噪声电路板变成一副高效率环形发射天线[1][2][3]。

---

## 1. 返回电流的真实物理分布：为什么高频回流自己就会“贴着走线走”

电流永远沿着**总回路阻抗 $Z = R + j\omega L$ 最小**的路径返回源端[1][2]：

```text
【截面视图：顶层微带信号走线 (高出地平面 h = 0.2 mm) 的返回电流分布】
            [ 信号走线 (线宽 w, 正向电流 +I) ]
  ↕ h = 0.2 mm (FR-4 介质)
================================================================= L2 完整地平面
  ·  ·  :  :  | | ||||||| -I 镜像回流峰值 ||||||| | |  :  :  ·  ·
              |<------- +-3h (= +-0.6mm) 集中 79.5% 回流! ------>|
         |<------------ +-5h (= +-1.0mm) 集中 87.4% 回流! ----------->|
  [<------------------- 直流/工频低频回流：沿两点直线最短电阻铺开 ---------------->]
```

- **直流与极低频段（$f < 10\text{ kHz}$，$\omega L \ll R$）**：阻抗由铜皮直流电阻主导（$1\text{ oz}$ 铜厚 $35\text{ }\mu\text{m}$ 的方阻约为 $0.5\text{ m}\Omega/\square$），返回电流沿着驱动源地脚到接收端地脚的**几何最短直线**呈橄榄形扩散铺开。
- **射频与数字高速边沿频段（$f > 1\text{ MHz}$，$\omega L \gg R$）**：注意决定信号高频特性的不是时钟重复频率（如 $1\text{ MHz}$ SPI），而是**数字上升沿时间 $t_r$**（Cortex-M MCU GPIO 上升时间普遍为 $t_r \approx 1.5\text{–}3\text{ ns}$，对应的有效最高谐波转折频率为 $f_{\text{knee}} \approx \frac{0.5}{t_r} \approx 160\text{–}330\text{ MHz}$！）[2][3]。在此频段下，阻抗完全由**回路电感 $L$** 主导。为了使信号线与地回流围成的磁通环路面积最小（从而回路自感最小），地平面上的高频返回电流分布密度 $J(x)$（距走线正下方横向偏移 $x$ 处）服从经典镜像电流分布解析式[2]：

$$J(x) = \frac{I}{\pi h} \cdot \frac{1}{1 + (x / h)^2}$$

对上式从 $-k \cdot h$ 到 $+k \cdot h$ 定积分求电流占比 $\eta(k) = \frac{1}{I}\int_{-kh}^{+kh} J(x)\,dx = \frac{2}{\pi}\arctan(k)$：
- 在走线正下方 **$\pm 3h$** 宽度内：集中了 $\frac{2}{\pi}\arctan(3) \approx \mathbf{79.5\%}$ 的返回电流！
- 在走线正下方 **$\pm 5h$** 宽度内：集中了 $\frac{2}{\pi}\arctan(5) \approx \mathbf{87.4\%}$ 的返回电流；**$\pm 10h$** 内达 **$93.7\%$**！

**算一笔震撼的空间账**：在标准 4 层板（L1 信号 — L2 完整地 — L3 电源 — L4 信号）中，L1 与 L2 之间的半固化片厚度通常仅为 **$h = 0.2\text{ mm}$（约 $8\text{ mil}$）**！这意味着一根高速数字信号线近 **$94\%$ 的高频回流电流都死死锁在它正下方左右仅 $\pm 2.0\text{ mm}$ 的极窄铜带里**，根本不会自己乱跑到 $10\text{ mm}$ 以外的模拟放大器脚底下去！
这就是电磁兼容泰斗 Henry Ott 与信号完整性权威 Eric Bogatin 反复强调的核心定理：**只要在一整张完整无割裂的地平面上做好“空间分区布局（Partitioning without Splitting）”——数字线绝不踏入模拟区半步，模拟线绝不踏入数字区半步——两者的高频地回流天然互不侵犯**[1][2]！

---

## 2. 不跳步灾难手算：跨地平面分割槽一根 SPI 线引发的地弹与辐射爆表

现在算一下，如果你硬把地平面切成 `DGND` 和 `AGND` 两半，只在板边角落留了一个单点连接桥，然后让连接 MCU 与 ADC 的 $10\text{ MHz}$ `SPI_SCLK` 走线（走线长 $l = 20\text{ mm}$，上升时间 $t_r = 2\text{ ns}$，瞬态充电电流峰值 $\Delta I = 15\text{ mA}$）横跨过了这道分割缝隙，会发生什么物理后果：

```text
  [数字区 MCU] ═══════ SPI_SCLK 走线 (l=20mm) ════════> [模拟区 ADC]
               +---------------+   || 分割开槽 ||   +---------------+
               |   DGND 平面   |   || (无铜!)  ||   |   AGND 平面   |
               |               | <-++----------++-- |               |
               |               |    \          /    |               |
               |               |     \ 绕行!  /     |               |
               +---------------+======[单点桥]======+---------------+
                               |<-- 绕行宽 d=15mm ->| (环路面积暴涨 75 倍!)
```

1. **环路面积 $A$ 与回路电感 $L$ 暴涨 75 倍**：
    - **完整统一地平面下**：回流紧贴走线正下方 $h = 0.2\text{ mm}$ 流回，垂直电流环路面积仅为：

        $$A_{\text{solid}} = l \cdot h = 20\text{ mm} \times 0.2\text{ mm} = \mathbf{4.0\text{ mm}^2} \quad (\text{对应局部回路电感 } L_{\text{solid}} \approx 4\text{ nH})$$

    - **跨分割槽被迫绕行 $d = 15\text{ mm}$ 找单点桥时**：水平绕行环路面积瞬间膨胀为：

        $$A_{\text{split}} = l \cdot d = 20\text{ mm} \times 15\text{ mm} = \mathbf{300\text{ mm}^2} \quad (\text{面积暴涨 } \mathbf{75\times}\text{，绕行回路电感激增至 } L_{\text{split}} \approx 35\text{ nH}！)$$

2. **两块地平面之间打出的共模地弹电压 $V_{\text{slot}}$**：
    每次 `SCLK` 翻转沿经过，绕行电感都在 `AGND` 与 `DGND` 两块铜皮之间打出感应电压尖峰：

    $$V_{\text{slot}} = L_{\text{split}} \frac{\Delta I}{t_r} = 35 \times 10^{-9}\text{ H} \times \frac{15 \times 10^{-3}\text{ A}}{2 \times 10^{-9}\text{ s}} = \mathbf{262.5\text{ mV}}$$

    整块“所谓干净的 `AGND` 岛”相对于 `DGND` 以 **$262.5\text{ mV}$** 的幅度上下狂跳，一方面直接把连接在模拟区上的外接传感器屏蔽线驱动成一根巨大的单极偶极子共模辐射天线，另一方面直接突破 ADC 数字接口逻辑噪声容限！

3. **$3\text{ m}$ 暗室差模辐射场强 $E$ 超标核验**：
    根据小电流环差模远场辐射上限公式（含半空间地面反射系数 $2$，距离 $r = 3\text{ m}$）[1]：

    $$E_{\max} = 2.63 \times 10^{-14} \frac{f^2 \cdot A \cdot I(f)}{r}\text{ (V/m)}$$

    考察 $10\text{ MHz}$ 方波时钟的第 15 次奇次谐波 **$f = 150\text{ MHz}$**（设该次谐波电流分量 $I_{15} \approx 1.2\text{ mA}$）：
    - **完整地平面（$A = 4 \times 10^{-6}\text{ m}^2$）**：

        $$E_{\text{solid}} = 2.63 \times 10^{-14} \times \frac{(1.5 \times 10^8)^2 \times 4 \times 10^{-6} \times 1.2 \times 10^{-3}}{3} \approx 0.95\text{ }\mu\text{V/m} = \mathbf{-0.4\text{ dB}\mu\text{V/m}}$$

    - **跨分割槽（$A = 300 \times 10^{-6}\text{ m}^2$）**：场强随面积线性放大 $75$ 倍（$+37.5\text{ dB}$），达到 $71\text{ }\mu\text{V/m} = 37.0\text{ dB}\mu\text{V/m}$；再叠加上述 $262\text{ mV}$ 缝隙电压激励外拖线缆产生的**共模电流辐射（通常比差模再高 $15\text{–}25\text{ dB}$）**，总辐射场强直接飙至 **$55\text{–}60\text{ dB}\mu\text{V/m}$**，瞬间击穿 CISPR 32 / FCC Class B 在 $30\text{–}230\text{ MHz}$ 频段 **$40.0\text{–}43.5\text{ dB}\mu\text{V/m}$** 的强制认证红线！

---

## 3. ADC 芯片上的 `AGND` 和 `DGND` 引脚到底该怎么接（ADI MT-031 真相）

既然不该乱割地平面，那为什么芯片原厂还要在 ADC 封装上分开引出 `AGND` 和 `DGND` 两个引脚？
根据 Analog Devices 经典教程 **MT-031** 的芯片内部解剖说明[4]：**这两个引脚分离的是芯片内部硅片到封装引线框架（Leadframe）的金线键合电感（约 $1\text{–}2\text{ nH}$）**！因为芯片内部无法塞进大容量退耦电容，ADC 片内数字输出缓冲器翻转产生的瞬态地弹电流必须经由 `DGND` 金线排到片外；如果芯片在内部就把数字地和模拟地焊在同一根金线上，这 $2\text{ nH}$ 金线上的地弹压降就会直接串进片内模拟比较器基准端！

因此，对于**单颗混合信号 ADC 构成的绝大多数物联网节点板**，原厂唯一推荐的标准接法是[1][4]：

```text
  [ 传感器与运放前端 ]                  [ 混合信号 ADC ]                  [ MCU / 无线 SoC / DCDC ]
      (纯模拟分区)                  (跨骑在模拟/数字分界线上!)                  (纯数字与射频分区)
   模拟走线只留左侧 ---> AIN     +----------------------+     SPI/I2C ---> 数字走线只留右侧
   VREF 紧贴左侧   ---> REF     |  AGND          DGND  |     VDD_DIG <--- 数字电源轨
                                +---+--------------+---+
                                    |  芯片肚子下   |
                                    v  最短距离直连 v
====================================+==============+====================================
                    Layer 2: 100% 完整统一低阻抗主地平面 (绝不开槽分割!)
```

1. **在芯片外部 PCB 上，将同一颗 ADC 的 `AGND` 和 `DGND` 引脚通过最短粗过孔同时直接打进正下方同一张完整的低阻抗模拟/系统统一地平面**（外部铜皮阻抗 $< 1\text{ m}\Omega$，不会把噪声反灌回 `AGND` 金线；反倒是如果你把 `DGND` 引脚拉一条长走线接到远处的另一块“数字地岛”，这段外加走线的几十纳亨电感会把外部数字噪声直接倒灌进芯片衬底把 ADC 搞废！）[4]；
2. **用“电源轨隔离”替代“地平面开槽”**：地平面保持完整一体，而将 **电源层（L3）分割为独立的 `AVDD`（经专用低噪 LDO 稳压）与 `DVDD`**；
3. **警惕“磁珠两侧双贴片电容”引发的 LC 谐振放大陷阱**：如果用铁氧体磁珠（Ferrite Bead，在低频段未达铁损峰值前呈纯感性 $L_{\text{FB}} \approx 1\text{–}3\text{ }\mu\text{H}$）隔离 `DVDD` 与 `AVDD`，并在磁珠后接一颗低 ESR 的 $10\text{ }\mu\text{F}$ MLCC 陶瓷电容（$\text{ESR} \approx 5\text{ m}\Omega$），两者的串联品质因数 $Q = \frac{1}{R_{\text{DC}} + \text{ESR}}\sqrt{\frac{L_{\text{FB}}}{C}}$ 往往大于 $2\text{–}5$，会在 $f_0 = \frac{1}{2\pi\sqrt{L_{\text{FB}}C}} \approx 30\text{–}100\text{ kHz}$ 处形成**欠阻尼谐振峰，非但没滤波，反而把电源纹波放大了 $6\text{–}14\text{ dB}$**！使用磁珠隔离模拟电源时，必须在负载侧串联 $0.5\text{–}1\text{ }\Omega$ 阻尼电阻（或并联高 ESR 钽电容/RC 阻尼支路）压平 $Q < 1$！

---

## 4. 唯一需要真分割地平面的三大例外边界

“统一完整地平面 + 严格空间分区”覆盖了 90% 的单板混合信号 IoT 节点，但在以下**三种硬边界**下，必须采取严格受控的地分割或彻底隔离：

1. **安规电气隔离边界（Galvanic Safety Barrier）**：如 $220\text{ V}$ 市电计量原边地 `GND_HV` 与低压 MCU 地 `GND_LV` 之间、医疗导联浮地与主机地之间，不仅必须彻底切开所有层铜皮留出 $\ge 4\text{–}8\text{ mm}$ 爬电净空带，而且任何跨界信号只能经由增强型光耦/数字隔离器/隔离放大器传输，**严禁有任何铜桥短接**[1]。
2. **数安培大电流直流压降污染微伏级直流传感器（低频共地 $I\cdot R$ 压降）**：当同一块双面板上既有电机 H 桥、步进驱动器或 GSM $2\text{ A}$ 脉冲发射模块（大电流直流返回电源负极时，在 $20\text{ m}\Omega$ 路径铜阻上就会拉出 $2\text{ A} \times 20\text{ m}\Omega = 40\text{ mV}$ 的低频梯度电位差！），又有 $1\text{ }\mu\text{V}$ 分辨率的直流应变电桥时，低频回流不会只贴着走线下方走，而是会漫过整片地铜皮。此时应将**大功率电机/功放返回地 `PGND` 单独划出一块直通电池/电源输入负极焊盘的专属铜岛（开尔文功率星形单点汇接于输入滤波大电容负端）**，让数安培脏电流走专用高速公路直接回电源，绝不流经信号地 `SGND` 腹地——且所有从 MCU 去往电机驱动芯片的 PWM 控制线**必须严格从两地汇接桥正上方穿过（或者直接加数字隔离器）**，严禁跨过无铜开槽区！
3. **板载射频天线净空区（Antenna Keep-out Zone）**：PCB 板载倒 F 天线（IFA）或陶瓷贴片天线探出板边的辐射体正下方，所有层（L1~L4）必须按天线手册彻底挖空所有地铜皮；但**馈电点后方的主板参考地平面（天线镜像面 Counterpoise）必须保持完整大面积连续**——一旦把天线后方的参考地切碎，单极天线辐射效率会直接暴跌 $10\text{–}15\text{ dB}$。

---

## 参考文献

1. H. W. Ott, *Electromagnetic Compatibility Engineering*, John Wiley & Sons, 2009, ch. 12 (*Grounding*) and ch. 16 (*Mixed-Signal PCB Layout*).
2. E. Bogatin, *Signal and Power Integrity — Simplified*, 3rd ed., Prentice Hall, 2018, ch. 7 and ch. 10 (*Return Paths and Ground Planes*).
3. H. Johnson and M. Graham, *High-Speed Digital Design: A Handbook of Black Magic*, Prentice Hall, 1993, ch. 5 (*Return Current and Its Relation to Crosstalk*).
4. W. Kester, *Grounding Data Converters and Solving the Mystery of "AGND" and "DGND"*, Analog Devices Tutorial MT-031, 2009.
