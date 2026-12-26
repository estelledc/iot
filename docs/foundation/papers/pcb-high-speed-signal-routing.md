---
schema_version: '1.0'
id: pcb-high-speed-signal-routing
title: PCB高速信号布线与阻抗控制
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - pcb-stackup-layer-design
  - pcb-ground-plane-partitioning
  - emc-fundamentals-iot-device
tags:
  - 高速布线
  - 差分对
  - 阻抗控制
  - 端接
  - 等长
  - 信号完整性
---
# PCB高速信号布线与阻抗控制

在调试一块外挂了 SPI Flash 或外部 ADC 的物联网开发板时，硬件新手常会遇到一个反直觉故障：“我的 SPI 时钟频率明明只设了 $2\text{ MHz}$，周期长达 $500\text{ ns}$，为什么示波器测接收端 `SCK` 引脚却出现了高达 $4.6\text{ V}$ 的剧烈过冲振铃，甚至回沟跌穿阈值导致一个时钟沿被误触发两次（Double-Clocking）？”

根源在于：**决定一根 PCB 走线是不是“高速传输线”的物理量从来不是时钟重复频率 $f_{\text{clk}}$，而是驱动器输出电平翻转的上升/下降时间 $t_r$！** 现代先进工艺（$40\text{ nm}/22\text{ nm}$）无线 SoC 的 GPIO 即使输出 $1\text{ Hz}$ 方波，其默认强驱动档的边沿上升时间也往往只有 $t_r = 0.8\text{--}1.5\text{ ns}$。只要信号在走线上的往返传播延时赶上了上升时间的零头，集总导线模型就彻底破产，反射、阻抗失配、差分偏斜与过孔残桩（Via Stub）就会直接接管波形。

---

## 1. 传输线临界长度判据、反射方程与源端串联端接

### 1.1 电磁波传播速度与临界走线长度 $L_{\text{crit}}$

电磁波在 PCB 走线上传播的不是铜电子的漂移速度，而是介质中的导行电磁场相速度 $v_p$。设真空光速 $c = 3.0\times 10^8\text{ m/s} = 300\text{ mm/ns}$，介质有效相对介电常数为 $\varepsilon_{\text{eff}}$，则传播速度 $v_p$ 与单位长度传输延时 $t_{pd}$ 为：

$$v_p = \frac{c}{\sqrt{\varepsilon_{\text{eff}}}}, \qquad t_{pd} = \frac{1}{v_p} = \frac{\sqrt{\varepsilon_{\text{eff}}}}{c}$$

在标准 FR-4（$\varepsilon_r \approx 4.4$）电路板上：
- **内层带状线（Stripline）**：电场 100% 浸没在 FR-4 中，$\varepsilon_{\text{eff}} = \varepsilon_r = 4.4$，故 $v_p \approx 143\text{ mm/ns}$，单位延时 **$t_{pd,\text{strip}} \approx 7.00\text{ ps/mm}$（约 $178\text{ ps/inch}$）**；
- **表层微带线（Microstrip）**：部分电力线穿过上方空气，有效介电常数 $\varepsilon_{\text{eff}} \approx \frac{\varepsilon_r + 1}{2} + \frac{\varepsilon_r - 1}{2\sqrt{1 + 12 H/W}} \approx 3.2\text{--}3.4$，故 $v_p \approx 165\text{ mm/ns}$，单位延时 **$t_{pd,\text{micro}} \approx 6.06\text{ ps/mm}$（约 $154\text{ ps/inch}$）**。

当走线单程延时 $T_D = L \cdot t_{pd}$ 使得双程往返时间 $2 T_D$ 大于或等于上升时间 $t_r$ 时，源端电平已彻底翻转完毕，末端全额反射回来的电压波无法再被上升沿吞没，产生最大幅度的振铃；工程上（Johnson 与 Bogatin 准则）将**双程延时达到 $\frac{1}{3} t_r$（即单程延时 $T_D = \frac{1}{6} t_r$）**定为必须实施阻抗控制或端接阻尼的**临界传输线长度 $L_{\text{crit}}$**：

$$L_{\text{crit}} = \frac{t_r}{6 \cdot t_{pd}} = \frac{v_p \cdot t_r}{6}$$

### 1.2 反射系数与源端串联端接（Source Series Termination）机制

当特征阻抗为 $Z_0$ 的传输线末端接负载阻抗 $Z_L$ 时，入射电压波 $V_{\text{inc}}$ 在负载处产生的反射系数 $\Gamma_L$ 与总节点电压 $V_L$ 为：

$$\Gamma_L = \frac{Z_L - Z_0}{Z_L + Z_0}, \qquad V_L = (1 + \Gamma_L)\, V_{\text{inc}}$$

CMOS 数字接收引脚（如 Flash 或 MCU 输入端）等效为数 $\text{pF}$ 的小电容，在跳变瞬间近似高阻开路（$Z_L \to \infty$），因此 **$\Gamma_L \approx +1$（同相全反射，末端电压瞬间翻倍！）**。如果不加端接，驱动器内阻 $R_{\text{out}}$ 往往只有 $12\text{--}20\,\Omega < Z_0$（$50\,\Omega$），源端反射系数 $\Gamma_S = \frac{R_{\text{out}} - Z_0}{R_{\text{out}} + Z_0} < 0$，电压波就会在源端与末端之间来回正负反弹形成强烈振铃。

在点对点单向数字总线（如 SPI `SCK`/`MOSI`、QSPI、I2S、RGMII）中，零直流功耗且最廉价的根治手段是**紧贴发送端引脚串联一颗匹配电阻 $R_s$**，令源端总内阻等于传输线阻抗：

$$R_{\text{out}} + R_s = Z_0 \implies \Gamma_S = \frac{(R_{\text{out}} + R_s) - Z_0}{(R_{\text{out}} + R_s) + Z_0} = 0$$

```text
[MCU 驱动器]                           Z0 = 50 Ω 微带线 (延时 TD)                [Flash 输入端]
 V_DD = 3.3V, R_out = 17 Ω                                                       Z_L ≈ ∞ (C_in=4pF)
  ┌──────┐     R_s = 33 Ω     A点 (入射波 1.65V)                      B点 (末端 Γ_L=+1)
  │      ├───/\/\/\───●══════════════════════════════════════════════════════●──────► 干净爬升至 3.3V!
  └──────┘            │◄────── 反射波 +1.65V 返回 A 点后被 Γ_S=0 完全吸收 ─────┤
```

看清中间这步信号变换：
1. $t = 0$ 翻转瞬间，$R_{\text{out}} + R_s = 50\,\Omega$ 与传输线瞬态输入阻抗 $Z_0 = 50\,\Omega$ 构成 $1:1$ 分压，打入传输线 A 点的初始入射波只有**半幅台阶** $V_{\text{inc}} = \frac{Z_0}{R_{\text{out}} + R_s + Z_0} V_{DD} = 0.5\, V_{DD} = 1.65\text{ V}$；
2. $t = T_D$ 到达末端开路负载 B 点时，由于 $\Gamma_L = +1$，反射波 $V_{\text{ref}} = +1.65\text{ V}$ 与入射波原地叠加，**末端接收引脚一次性干净跳变至 $1.65 + 1.65 = 3.30\text{ V}$**，无任何半幅平台！
3. $t = 2 T_D$ 反射波退回源端 A 点时，把 A 点也抬升至 $3.30\text{ V}$；同时因为 $\Gamma_S = 0$，反射波被源端完全吃掉，再无二次回弹，稳态直流电流为零。

### 1.3 不跳步手算算例：高速 Octal-SPI 与 USB 2.0 临界长度及端接计算

设四层 IoT 边缘视觉主板上，MCU（$V_{DD} = 3.3\text{ V}$，GPIO 输出内阻 $R_{\text{out}} = 17\,\Omega$，上升时间 $t_r = 1.1\text{ ns}$）通过表层微带线（$Z_0 = 50\,\Omega$，$t_{pd} = 6.06\text{ ps/mm}$）连接 $65\text{ mm}$ 外的传感器子板 SPI 接口：
1. **临界长度校核**：

    $$L_{\text{crit}} = \frac{1100\text{ ps}}{6 \times 6.06\text{ ps/mm}} = \mathbf{30.25\text{ mm}}$$

    实际走线 $L = 65\text{ mm} > 2.1 \times L_{\text{crit}}$（单程延时 $T_D = 65 \times 6.06 = 394\text{ ps}$，双程 $788\text{ ps}$），已深度进入传输线区！
2. **未加串阻时的首轮过冲手算**：
    - 无串阻（$R_s = 0$）时，初始打入走线电压 $V_{\text{inc}} = 3.3 \times \frac{50}{17 + 50} = 2.463\text{ V}$；
    - 到达开路末端（$\Gamma_L \approx +1$）瞬间，理论无钳位峰值飙至 $2 V_{\text{inc}} = \mathbf{4.93\text{ V}}$（超过 $3.3\text{ V}$ 器件绝对最大耐压 $3.6\text{ V}\text{--}4.0\text{ V}$，强迫接收端 ESD 保护二极管正向导通削顶），随后反射波退回源端遇到 $\Gamma_S = \frac{17 - 50}{17 + 50} = -0.493$ 产生 $-1.21\text{ V}$ 负向回沟，引发剧烈上下振铃。
3. **加装源端串阻定案**：
    紧贴 MCU 输出脚串联 $R_s = 50 - 17 = \mathbf{33\,\Omega}$（0402 贴片电阻，距离引脚 $< 3\text{ mm}$），振铃立即清零。若接口换为 **USB 2.0 High-Speed**（$480\text{ Mbps}$，$t_r = 500\text{ ps}$），其临界长度进一步缩短至 $L_{\text{crit}} = \frac{500}{6 \times 6.06} = \mathbf{13.75\text{ mm}}$——任何超过 $1.4\text{ cm}$ 的 USB 走线都必须严格实施 $90\,\Omega \pm 10\%$ 差分阻抗控制（USB PHY 片内已集成 $45\,\Omega \times 2$ 源端匹配电阻，片外无需再串电阻）。

---

## 2. 差分对等长预算、共模转换与过孔残桩谐振

### 2.1 对内偏斜（Intra-pair Skew）为什么比对间等长严苛十倍？

在 MIPI CSI-2 / DSI、USB、以太网与 LVDS 差分对中，工程师常把大量精力花在不同数据对之间的“蛇形绕等长（Inter-pair Matching）”，却忽视了同一对 $D+$ 与 $D-$ 之间的**对内相位对齐（Intra-pair Skew）**。

设一对幅度为 $\pm V_0$ 的理想互补差分信号 $V_+(t)$ 与 $V_-(t)$，若 $D-$ 比 $D+$ 多走了 $\Delta L$ 产生延时差 $\Delta t = \Delta L \cdot t_{pd}$，则在信号跳变边沿窗口 $\Delta t$ 内，$V_+(t) + V_-(t)$ 不再抵消为零，而是直接生成峰值正比于 $\Delta t / t_r$ 的**共模电压脉冲 $V_{\text{CM}}(t) = \frac{V_+(t) + V_-(t)}{2}$**！这个共模毛刺一旦窜上外部 USB 线缆，几毫伏就能让整机辐射发射在 $240\text{ MHz}/480\text{ MHz}$ 倍频点直接挂掉（定量辐射计算见 [辐射发射降低：走线/接地/屏蔽综合策略](radiated-emission-reduction.md)）。

```text
错误补偿（在末端才集中绕蛇形，全线一路都在辐射共模噪声）：
  (Pad+) ──╲                    ╭─╮ ╭─╮
            ╲───────────────────╯ ╰─╯ ╰──►
  (Pad-) ────╲───────────────────────────►
             ▲ 此处产生拐角长度差

正确补偿（在产生不对称的源头——BGA 扇出或拐弯处立即就地小波浪补偿）：
  (Pad+) ──╲ ╭─╮
            ╲╯ ╰─────────────────────────►
  (Pad-) ────╲───────────────────────────►
```

IoT 主流高速接口阻抗与等长硬预算对照表：

| 接口协议 | 最高速率 / 时钟 | 目标阻抗 | 对内等长（Intra-pair）上限 | 组内对间等长（Inter-pair）上限 |
|---|---|---|---|---|
| **SPI / QSPI / OSPI** | $50\text{--}133\text{ MHz}$ SDR/DDR | 单端 $50\,\Omega$ | —（单端总线） | `CLK` 与 `IO[0..7]` 差 $\le 2.5\text{--}5.0\text{ mm}$（约 $15\text{--}30\text{ ps}$） |
| **USB 2.0 High-Speed** | $480\text{ Mbps}$（$\text{UI} = 2.08\text{ ns}$） | 差分 $90\,\Omega \pm 10\%$ | **$\le 1.25\text{ mm}$**（$\le 7.5\text{ ps}$） | 单对差分，总走线尽量 $< 150\text{ mm}$，禁留测试分叉桩 |
| **MIPI CSI-2 D-PHY** | $1.5\text{--}2.5\text{ Gbps/lane}$（$\text{UI} \ge 400\text{ ps}$） | 差分 $100\,\Omega \pm 10\%$ | **$\le 0.25\text{ mm}$**（$\le 1.5\text{ ps}$） | Clock Lane 与 Data Lanes 差 $\le 2.0\text{ mm}$（$\le 12\text{ ps}$） |
| **USB 3.2 Gen1 / PCIe Gen2** | $5.0\text{ Gbps}$（$\text{UI} = 200\text{ ps}$） | 差分 $90\,\Omega / 85\,\Omega$ | **$\le 0.12\text{ mm}$**（$\le 0.75\text{ ps}$） | TX 对与 RX 对之间**无需等长**！各对独立恢复时钟（CDR） |

### 2.2 过孔残桩（Via Stub）四分之一波长陷波与换层回流孔

当一根高速走线在厚板中从顶层（L1）经通孔换到浅内层（如六层板或八层板的 L3）时，从 L3 延伸到底层（L6/L8）那段没有电流主路流过的多余金属孔壁就构成了一截开路传输线分支——**过孔残桩（Via Stub）**。当残桩长度 $L_{\text{stub}}$ 达到介质波长 $\lambda_g$ 的四分之一时，开路末端变换到 L3 分支节点处恰好等效为**对地短路**，在频响上挖出一个极深的信号陷波点 $f_{\text{null}}$：

$$f_{\text{null}} = \frac{c}{4\, L_{\text{stub}}\sqrt{\varepsilon_r}}$$

例如在 $1.6\text{ mm}$ 板中若留下 $L_{\text{stub}} = 1.3\text{ mm}$（$\varepsilon_r = 4.4$），谐振点 $f_{\text{null}} \approx 27.5\text{ GHz}$（对 $5\text{ Gbps}$ 基频 $2.5\text{ GHz}$ 影响尚小，仅表现为约 $0.3\text{ pF}$ 容性阻抗凹坑）；但在通信背板（板厚 $3.2\text{ mm}$，$L_{\text{stub}} = 2.6\text{ mm}$）或外挂测试排针分叉线（$L_{\text{stub}} = 12\text{ mm}$）上，$12\text{ mm}$ 分叉残桩的陷波频率直接暴跌至 **$f_{\text{null}} = \frac{3\times 10^8}{4 \times 0.012 \times \sqrt{4.4}} = \mathbf{2.98\text{ GHz}}$**，足以把 $5\text{ Gbps}$ 眼图彻底吸扁！

因此高速布线换层有两条铁律：
1. **优选顶层换底层（L1 ↔ L4/L6）**彻底消灭通孔残桩，或在高多层板上使用背钻（Back-drilling）/ 盲孔；严禁在 USB/MIPI/时钟线上拉出大于 $1.5\text{ mm}$ 的测试焊盘分支（测点必须穿在主线上，即 In-line Test Pad）。
2. **伴随回流过孔**：每次信号过孔换层，若上下参考均为地平面（如 L2-GND 与 L5-GND），必须在信号过孔圆心距 **$1.0\text{--}1.5\text{ mm}$** 内对称打 1–2 颗接地过孔，为高频镜像返回电流提供紧贴换层的垂直通道。

---

## 3. 真实失效边界与工程代价

1. **多负载菊花链（Multi-drop）上误用源端串联端接的“半幅平台死区”**：
    前文源端串联匹配（$R_s + R_{\text{out}} = Z_0$）之所以能让接收端看到满幅方波，前提是**接收器位于传输线最末端（$\Gamma_L = +1$ 原地叠加）**。如果一根 SPI `SCK` 或 DDR 地址线串联 $33\,\Omega$ 后沿途以菊花链依次挂了芯片 A（位于走线中点 $x = L/2$）和芯片 B（位于末端 $x = L$），那么中点芯片 A 在 $t = T_D/2$ 到 $t = \frac{3}{2} T_D$ 整整一段 $T_D$ 时间窗口内，引脚电压会卡死在 **$0.5\, V_{DD} = 1.65\text{ V}$ 的不确定阈值平台区**！此时电源上稍有几十毫伏纹波就会让中点芯片时钟脚疯狂误触发。**工程边界**：多负载时钟必须改用星型独立扇出（每支路独立串阻），或采用末端戴维南/AC 并联端接（$R_T = Z_0$ 串 $100\text{ pF}$ 到地，代价是增加动态翻转功耗）。
2. **蛇形绕线过密导致的自耦合“抄近道（Broadside/Edge Self-Coupling）”**：
    为了在狭小空间内补齐 $10\text{ mm}$ 长度差，如果把蛇形绕线（Trombone/Serpentine）的相邻平行折返段间距压得太近（$< 3W$），阶跃边沿电场会直接跨过折返缝隙电容跳过去，导致信号实际到达时间比按几何周长算的延时**提前 $10\%\text{--}25\%$**，不仅破坏时序对齐，还在接收端叠加阶梯状串扰失真（详见 [高速信号完整性与串扰分析](signal-integrity-crosstalk.md)）。**定量几何下限**：蛇形绕线平行相邻段中心间距必须 **$\ge 4W$（边缘间距 $\ge 3W$）**，单个波峰折返长度不宜过长。
3. **几何长度相等 $\neq$ 飞行时间相等**：
    表层微带线（$6.06\text{ ps/mm}$）与内层带状线（$7.00\text{ ps/mm}$）的传播延时相差 **$15.5\%$**！若 DDR 数据组里 `DQ0` 走表层 $40\text{ mm}$（延时 $242.4\text{ ps}$），`DQ1` 走内层也按几何长度绕成 $40\text{ mm}$（延时 $280.0\text{ ps}$），两者实际到达时间凭空差出 $37.6\text{ ps}$。等长约束必须在 EDA（Altium / Allegro / KiCad）中切为 **Propagation Delay（飞行时间/皮秒模式）** 并计入过孔 $Z$ 轴孔壁长度与封装内部 Bond-wire / Package Pin Delay。

---

## 参考文献

[1] H. Johnson and M. Graham, *High-Speed Digital Design: A Handbook of Black Magic*, Upper Saddle River, NJ, USA: Prentice Hall, 1993.
[2] E. Bogatin, *Signal and Power Integrity — Simplified*, 3rd ed., Boston, MA, USA: Prentice Hall, 2018, Ch. 8 & Ch. 9.
[3] IPC-2141A, *Design Guide for High-Speed Controlled Impedance Circuit Boards*, IPC, Mar. 2004.
[4] USB Implementers Forum (USB-IF), *Universal Serial Bus Specification, Revision 2.0*, Apr. 2000; and *High Speed USB Platform Design Guidelines*, Rev. 1.0.
[5] MIPI Alliance, *MIPI Alliance Specification for D-PHY*, Version 2.1, Mar. 2017.
[6] Texas Instruments, *High-Speed Interface Layout Guidelines*, Application Report SPRAAR7J, Rev. J, Oct. 2022.
[7] M. I. Montrose, *Printed Circuit Board Design Techniques for EMC Compliance: A Handbook for Designers*, 2nd ed., Piscataway, NJ, USA: IEEE Press / Wiley, 2000.
