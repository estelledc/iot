---
schema_version: '1.0'
id: antenna-impedance-matching-network
title: 天线阻抗匹配网络设计与Smith圆图
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - chip-antenna-vs-pcb-antenna
  - pcb-antenna-design-iot
tags:
  - 阻抗匹配
  - Smith圆图
  - S11
  - PI网络
  - VNA
  - 射频
  - 天线
---

# 天线阻抗匹配网络设计与Smith圆图

把一颗 $2.4\text{ GHz}$ BLE / Wi-Fi 陶瓷芯片天线或 PCB 倒 F 天线（IFA）照着原厂评估板的尺寸一模一样抄进你的产品小板里，只要装进 ABS 塑料外壳、贴上锂电池并拿在人手里，介电加载与地平面缩短效应就会立刻把天线谐振点往下拉偏 $100\text{–}200\text{ MHz}$，使天线馈点输入阻抗从理想的 $50\text{ }\Omega$ 变成类似 $Z_A = 18 - j45\text{ }\Omega$ 的强失配复阻抗。

此时如果不做实机阻抗匹配：一方面发射功率在馈点被大量反射（实测辐射距离腰斩 $40\%\text{–}60\%$），更严重的是反射波倒灌回射频 SoC 的功率放大器（PA）漏极，不仅导致发射调制星座图（EVM）恶化丢包，高驻波比下的高次谐波还会让产品在 FCC / CE 无线电杂散认证测试中当场挂科。**天线阻抗匹配网络**就是卡在 $50\text{ }\Omega$ 射频传输线与真实环境下的天线馈点之间，完成**共轭无损阻抗变换 + 带外谐波滤除**的关键射频硬件接口。

---

## 1. 反射系数、驻波比与失配功率损耗定量体系

设射频系统特征阻抗为实数 $Z_0 = 50\text{ }\Omega$，天线在工作频点的实测复阻抗为 $Z_L = R_L + j X_L$（$X_L > 0$ 为感性，$X_L < 0$ 为容性）。电磁波到达阻抗跳变界面时的**电压反射系数 $\Gamma$**（单端口网络中即散射参数 **$S_{11}$**）定义为：

$$
\Gamma = S_{11} = \frac{Z_L - Z_0}{Z_L + Z_0} = |\Gamma| e^{j\theta_\Gamma}
$$

由 $|\Gamma| \in [0, 1]$ 直接导出射频调试中最常用的三组联动工程指标：
1. **回波损耗（Return Loss, RL）与 $S_{11}\text{ (dB)}$**：

    $$
    S_{11,\text{dB}} = 20\log_{10}|\Gamma|, \qquad \mathrm{RL} = -S_{11,\text{dB}} = -20\log_{10}|\Gamma|
    $$

2. **电压驻波比（VSWR）**：传输线上波腹与波谷电压幅值之比：

    $$
    \mathrm{VSWR} = \frac{1 + |\Gamma|}{1 - |\Gamma|}
    $$

3. **失配反射损耗（Mismatch Loss, ML）**：因反射未能进入天线的正向入射功率比例（注：进入天线后的能量还需乘天线自身辐射效率 $\eta_{\text{rad}}$ 才是真正辐射功率）：

    $$
    \frac{P_{\text{accepted}}}{P_{\text{incident}}} = 1 - |\Gamma|^2, \qquad \mathrm{ML}_{\text{dB}} = -10\log_{10}\!\left(1 - |\Gamma|^2\right)
    $$

| $S_{11}\text{ (dB)}$ | 反射系数幅值 $\lvert\Gamma\rvert$ | 驻波比 $\mathrm{VSWR}$ | 反射功率占比 $\lvert\Gamma\rvert^2$ | 失配损耗 $\mathrm{ML}$ | 工程量产验收评价 |
|----------------------|-------------------------|------------------------|---------------------------|------------------------|------------------|
| $-3.0\text{ dB}$ | $0.708$ | $5.85 : 1$ | $50.1\%$ | $3.02\text{ dB}$ | **严重失配**（一半发射功率倒灌回 PA，极易拉偏压控振荡器） |
| $-6.0\text{ dB}$ | $0.501$ | $3.01 : 1$ | $25.1\%$ | $1.26\text{ dB}$ | 超小型穿戴设备人手紧握极端态的最低容忍底线 |
| **$-10.0\text{ dB}$** | **$0.316$** | **$1.92 : 1$** | **$10.0\%$** | **$0.46\text{ dB}$** | **工业界标准天线带宽定义线**（全频段如 $2400\text{–}2483.5\text{ MHz}$ 均须 $\le -10\text{ dB}$） |
| **$-15.0\text{ dB}$** | **$0.178$** | **$1.43 : 1$** | **$3.16\%$** | **$0.14\text{ dB}$** | **中心频点量产调谐目标值**（$96.8\%$ 功率送入天线，留足批次容差余量） |
| $-20.0\text{ dB}$ | $0.100$ | $1.22 : 1$ | $1.00\%$ | $0.04\text{ dB}$ | 理想单点调谐（继续追求 $-30\text{ dB}$ 仅多赚 $0.04\text{ dB}$，毫无工程收益，应优先拓宽 $-10\text{ dB}$ 带宽） |

---

## 2. Smith 圆图的几何映射与串/并联元件运动铁律

**Smith 圆图**不是凭空画的经验图表，而是把右半复数归一化阻抗平面 $z = \frac{Z}{Z_0} = r + jx$（$r \ge 0$）通过双线性莫比乌斯变换 $\Gamma = \frac{z - 1}{z + 1}$ 精确保角映射到**单位复平面 $|\Gamma| \le 1$** 上的极坐标图；将它旋转 $180^\circ$ 叠加同一套网格，就同时得到了归一化导纳圆图 $y = \frac{1}{z} = g + jb$：

- **三大基准锚点**：圆图正中心 $(\Gamma = 0) \iff z = 1 + j0$（完美 $50\text{ }\Omega$）；水平实轴最左端 $(\Gamma = -1) \iff z = 0$（短路）；最右端 $(\Gamma = +1) \iff z = \infty$（开路）；上半圆（$x > 0$）为**感性区**，下半圆（$x < 0$）为**容性区**。
- **添加无损电抗元件的四条圆弧运动铁律**（向负载/源看入的阶梯递推）：
    1. **串联元件（阻抗相加 $z_{\text{new}} = z + j\Delta x$）** $\implies$ 严格沿着**等电阻圆（Constant-$r$ Circle）**移动：
    - **串联电感 $+j\omega L$**（$\Delta x > 0$）：沿等 $r$ 圆向**上半圆（顺时针）**推进；
    - **串联电容 $\frac{1}{j\omega C}$**（$\Delta x < 0$）：沿等 $r$ 圆向**下半圆（逆时针）**退回。
    2. **并联元件（导纳相加 $y_{\text{new}} = y + j\Delta b$）** $\implies$ 严格沿着**等电导圆（Constant-$g$ Circle）**移动：
    - **并联电容 $+j\omega C$**（$\Delta b > 0$）：沿等 $g$ 圆向**下半圆（顺时针）**推进；
    - **并联电感 $\frac{1}{j\omega L}$**（$\Delta b < 0$）：沿等 $g$ 圆向**上半圆（逆时针）**移动。
    3. **串入一段长度 $l$ 的 $50\text{ }\Omega$ 微带线**：不改变 $\lvert\Gamma\rvert$ 模长，而是绕圆心顺时针（向信号源方向）等半径旋转电长度的两倍相位角 $\Delta\theta = -2\beta l = -\frac{4\pi l}{\lambda_g}$！

---

## 3. 不跳步手算算例：$2.44\text{ GHz}$ BLE 天线 L 型匹配与 $\Pi$ 型网络为什么是必选布局

### 3.1 L 型匹配网络的解析法 + Smith 圆图轨迹双重核验

**实测场景**：一台装入塑料外壳的 BLE 传感器在频带中心 $f_0 = 2.44\text{ GHz}$（$\omega_0 = 2\pi \times 2.44 \times 10^9 = 1.5331 \times 10^{10}\text{ rad/s}$）处，经校准到天线馈点的矢量网络分析仪（VNA）测得天线输入阻抗为 **$Z_A = 25 - j50\text{ }\Omega$**。
- 先验算未匹配前的恶化程度：$\Gamma_0 = \frac{(25 - j50) - 50}{(25 - j50) + 50} = \frac{-25 - j50}{75 - j50}$，$|\Gamma_0| = \frac{\sqrt{625 + 2500}}{\sqrt{5625 + 2500}} = \sqrt{\frac{3125}{8125}} = \mathbf{0.6202}$，即 **$S_{11} = -4.15\text{ dB}$**（高达 $38.5\%$ 的功率被反射，失配损耗 $2.11\text{ dB}$！）。

**两步精确匹配计算**（将归一化负载 $z_A = \frac{25 - j50}{50} = 0.5 - j1.0$ 变换回圆心 $1 + j0$）：

```
50 Ω 射频源 ────┬────────[ 串联电感 L_s ]────────► 天线馈点 Z_A = 25 - j50 Ω
                │        (从 z_A 移至 z_mid)
           [ 并联电容 C_p ]
           (从 y_mid 移至 1+j0)
                │
               GND
```

1. **第 1 步（靠近天线侧串联电感 $L_s$，把实部导纳推上 $g = 1$ 等电导圆）**：
    因为 $r_A = 0.5 < 1$，沿等电阻圆 $r = 0.5$ 顺时针串联正电抗，直到与单位电导圆 $g = 1$ 相交。单位电导圆 $\mathrm{Re}\!\left(\frac{1}{0.5 + j x_{\text{mid}}}\right) = \frac{0.5}{0.5^2 + x_{\text{mid}}^2} = 1 \implies x_{\text{mid}}^2 = 0.25 \implies x_{\text{mid}} = \pm 0.5$。
    选择低通特性的上半圆交点 **$z_{\text{mid}} = 0.5 + j0.5$**（若选下半圆交点 $0.5 - j0.5$ 则为高通拓扑：串电容 + 并电感）：
    - 所需归一化串联感抗增量：$\Delta x = (+0.5) - (-1.0) = +1.5 \implies X_L = 1.5 \times 50\text{ }\Omega = \mathbf{75.0\text{ }\Omega}$；
    - 计算串联电感值：

        $$
        L_s = \frac{X_L}{\omega_0} = \frac{75.0}{1.5331 \times 10^{10}} = \mathbf{4.89\text{ nH}} \quad (\text{选高 Q 射频电感标准值 } 4.7\text{ nH 或 } 5.1\text{ nH})
        $$

2. **第 2 步（靠近射频源侧对地并联电容 $C_p$，消去虚部电纳归零）**：
    将中间节点阻抗 $z_{\text{mid}} = 0.5 + j0.5$ 求倒数转为归一化导纳：

    $$
    y_{\text{mid}} = \frac{1}{0.5 + j0.5} = \frac{0.5 - j0.5}{0.25 + 0.25} = \mathbf{1.0 - j1.0}
    $$

    实部电导已精确等于 $1.0$！只需对地并联归一化容性电纳 $\Delta b = +1.0$（即物理电纳 $B_C = \frac{1.0}{50\text{ }\Omega} = 0.02\text{ S}$），即可令总导纳 $y_{\text{in}} = (1.0 - j1.0) + j1.0 = 1.0 + j0$（输入阻抗严格等于 $50.0\text{ }\Omega$）：
    - 计算并联电容值：

        $$
        C_p = \frac{B_C}{\omega_0} = \frac{0.02}{1.5331 \times 10^{10}} = \mathbf{1.30\text{ pF}} \quad (\text{选 } \pm 0.05\text{ pF 紧公差 C0G 射频电容 } 1.3\text{ pF})
        $$

### 3.2 为什么量产 PCB 原理图上永远必须预留 **3 焊盘 $\Pi$ 型（或 T 型）网络**？

既然两颗元件的 L 型网络就能把任意阻抗匹配到 $50\text{ }\Omega$，为什么 Nordic nRF52、TI CC2652、乐鑫 ESP32 的硬件设计指南全部强制要求在天线馈线前画一个 **3 元件 $\Pi$ 型焊盘阵列（并–串–并：`Z1` 对地、`Z2` 串联、`Z3` 对地）**？原因有三条硬工程刚需：
1. **无需改板即可通吃整个 Smith 圆图禁区**：两元件 L 网络如果焊盘画死了“源侧并联 + 天线侧串联”，它只能匹配落入 $g \le 1$ 区域的天线；一旦开模注塑后的实测天线阻抗不幸飘进了 $r > 1$ 的禁区，2 焊盘板子根本焊不出拓扑解，只能报废重投 PCB！而预留 3 个 $\Pi$ 型焊盘：当需要“源并 + 串”时把 `Z3` 空贴（DNP）；当需要“串 + 天线并”时把 `Z1` 空贴；当两边都需要变换时三颗全焊——**一套 PCB 铜皮覆盖 100% 任意失配方向**。
2. **独立控制网络品质因数 $Q$ 与二次/三次谐波抑制**：2 元件 L 网络的节点 $Q = \sqrt{R_{\text{high}}/R_{\text{low}} - 1}$ 被阻抗比死死锁住；而 3 元件低通 C–L–C $\Pi$ 网络不仅多出一个自由度调节 $Q$ 值，更直接充当一节三阶低通滤波器，对 $2.44\text{ GHz}$ PA 漏极产生的 **$4.88\text{ GHz}$ 二次谐波与 $7.32\text{ GHz}$ 三次谐波**提供额外的 $-20\text{ 至 }-35\text{ dB}$ 衰减，这往往是能否通过 FCC Part 15.247 辐射杂散认证（$<-41.2\text{ dBm/MHz}$）的决定性防线。
3. **隔直电容保护**：对于直流对地短路型天线（如倒 F 天线 IFA / PIFA 的短路馈电枝节），必须在串联位或 SoC 出口串联隔直电容防止拉偏射频引脚直流偏置。

---

## 4. VNA 实机测量去嵌入与寄生失效边界（射频调板最易翻车的三个坑）

1. **忘记对同轴猪尾探针（Coax Pigtail）做端口延伸（Port Extension）导致角度全错**：
    调试小型物联网板时无法焊接庞大的 SMA 座，必须切断匹配串联电阻，把一段长约 $l = 18\text{ mm}$ 的半刚性微同轴线（PTFE 介质 $\varepsilon_r \approx 2.1$，波速 $v_p \approx 2.07 \times 10^8\text{ m/s}$，$2.44\text{ GHz}$ 下导波波长 $\lambda_g = v_p / f_0 \approx \mathbf{84.8\text{ mm}}$）外皮焊在馈点地平面、芯线焊在天线焊盘上接 VNA。
    **定量警告**：校准件（SOL）做在同轴电缆末端接口时，这段 $18\text{ mm}$ 猪尾线会把反射系数相位往返多转一个巨大角度：

    $$
    \Delta\theta = -\frac{4\pi l}{\lambda_g} = -\frac{4\pi \times 18\text{ mm}}{84.8\text{ mm}} \approx -2.667\text{ rad} = \mathbf{-152.8^\circ}!
    $$

    如果不做校准面平移，VNA 上看到的点几乎转到了 Smith 圆图正对面（把容性读成感性）！**正确操作**：先在天线焊盘处用焊锡把芯线与地直接**短路**，在 VNA 上开启 `Port Extension`（电延迟补偿，约 $18\text{ mm} / v_p \approx 87\text{ ps}$），调节延迟时间直到整个 $2.4\text{ GHz}$ 频段轨迹收缩坍缩到 Smith 圆图最左端短路点 $(-1, 0)$，随后吸掉短路锡再测，此时读出的才是馈点处的真实天线阻抗！
2. **用错通用电感/电容导致自谐振（SRF）反转与插入损耗暴增**：
    在 $2.44\text{ GHz}$ 下，$1.0\text{ pF}$ 电容容抗为 $-j65.2\text{ }\Omega$，而 **0402 焊盘本身的寄生对地电容就有 $0.15\text{–}0.25\text{ pF}$，单个接地过孔寄生电感约 $0.3\text{–}0.5\text{ nH}$（感抗 $+j6\text{ }\Omega$）**！
    - 射频匹配电容**严禁用 X7R/X5R**（Q 值极低且容差 $\pm 10\%$），必须选 **0402 或 0201 射频高 Q C0G/NP0 电容**（小容值 $\le 2.2\text{ pF}$ 选 $\pm 0.05\text{ pF}$ `W` 档或 $\pm 0.1\text{ pF}$ `B` 档公差）；
    - 射频匹配电感**严禁用铁氧体磁珠或普通电源叠层电感**（其在 $2.4\text{ GHz}$ 下 $Q < 5$ 会直接把一半射频功率烧成热，且自谐振频率 $\mathrm{SRF} < 2\text{ GHz}$ 已蜕变成电容！），必须选陶瓷芯绕线或薄膜高频电感（如 Murata **LQW15AN / LQP03TN** 或 Coilcraft **0402HP**，确保在 $2.4\text{ GHz}$ 处 $Q \ge 35$ 且 $\mathrm{SRF} \ge 6\text{ GHz}$），并直接把厂商提供的 **Touchstone `.s2p` 实测寄生模型**导入 SimSmith / QucsStudio 拟合，绝不按理想公式盲算完就终版投产。
3. **裸板在空气架空调到 $-25\text{ dB}$，装壳贴电池后彻底失配**：人体手掌（高损耗水介质 $\varepsilon_r \approx 40\text{–}50$）、塑料上盖（$\varepsilon_r \approx 2.6\text{–}3.2$）与金属锂电池外壳是天线近场不可分割的一部分。**所有 VNA 阻抗测量与微调，必须在装齐完整量产外壳、固定好电池与屏幕排线（穿戴设备须戴在仿真手模或真人手腕上），把微同轴线从外壳微小钻孔穿出后进行**——裸板空气中调出的完美参数没有任何量产意义。

---

## 参考文献

1. Pozar, D. M. (2011). *Microwave Engineering* (4th ed., Chapter 2: Transmission Line Theory & Smith Chart; Chapter 5: Impedance Matching and Tuning). Wiley.
2. Smith, P. H. (1939). *Transmission Line Calculator*. Electronics, 12(1), 29–31.
3. Nordic Semiconductor. (2023). *nWP-017: Antenna Tuning White Paper* (Coax Pigtail VNA Calibration, Port Extension, and Pi-Network Tuning on 2.4 GHz BLE Devices).
4. Texas Instruments. (2021). *SWRA161B / SWRA726: AN058 Antenna Selection and RF Matching Guide for Sub-1 GHz and 2.4 GHz Wireless MCUs*. Application Report.
5. Murata Manufacturing. (2024). *LQW15AN Series High-Q Chip Coils S-Parameter Library & SimSurfing Design Tool*.
