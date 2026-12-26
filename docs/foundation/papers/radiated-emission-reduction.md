---
schema_version: '1.0'
id: radiated-emission-reduction
title: 辐射发射降低：走线/接地/屏蔽综合策略
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - emc-fundamentals-iot-device
  - conducted-emi-filter-design
tags:
  - 辐射发射
  - EMC
  - 屏蔽
  - 接地
  - PCB布局
  - 回流路径
  - CISPR
---
# 辐射发射降低：走线/接地/屏蔽综合策略

一款功能全部调通的物联网网关或工业传感器主板，送入 3 米/10 米半电波暗室做 **CISPR 32（EN 55032）/ FCC Part 15 Subpart B Class B** 辐射发射（Radiated Emission, $30\text{ MHz}\sim 1\text{ GHz}$）认证测试时，最常见的挫败莫过于在 $120\text{ MHz}$、$240\text{ MHz}$ 或 $480\text{ MHz}$ 处冒出高出限值线 $10\sim 20\text{ dB}$ 的尖锐针状超标峰——而贴上几块导电泡棉、焊上金属屏蔽罩后往往纹丝不动。

原因很简单：绝大多数 PCB 辐射超标并不是从芯片塑料壳直接射出来的，而是高速数字回流跨越地平面缝隙形成的**差模小环天线**，或者芯片地弹噪声被耦合到外部 USB/电源/传感器长电缆上形成的**共模偶极子天线**。将辐射发射压回法规限值线以下，必须建立基于麦克斯韦远场场强方程的定量诊断模型，按“控源头边沿 $\to$ 锁死高频回流路径 $\to$ 掐断电缆共模出口 $\to$ 正确闭合屏蔽腔”的四层纵深协同优化。

---

## 1. 差模环路辐射 vs 共模电缆辐射的物理方程

在电磁兼容（EMC）工程中，任何超过 $30\text{ MHz}$ 的空间辐射都可归结为两种基本天线模型（依据 Henry Ott 与 Clayton Paul 经典解析解，自由空间距离 $r$ 处，假设电小尺寸 $L, \sqrt{A} \ll \lambda / 2\pi$）：

### 1.1 差模（Differential-Mode, DM）小环天线辐射

信号线去程电流 $I_{\text{DM}}$ 与回流路径返回电流 $-I_{\text{DM}}$ 共同包围一个有效环路面积 $A$（单位：$\text{m}^2$），在远场距离 $r$ 处产生的最大电场强度 $E_{\text{DM}}$（单位：$\text{V/m}$）为：

$$
E_{\text{DM}} = 1.316 \times 10^{-14} \, \frac{I_{\text{DM}} \, f^2 \, A}{r}
$$

- 注意**频率平方项 $f^2$**：$250\text{ MHz}$ 五次谐波的辐射效率是 $50\text{ MHz}$ 基波的 **$25$ 倍（$+28\text{ dB}$）**！
- **核心治本手段**：极力缩小信号与紧邻参考地平面之间的环路面积 $A$（减小层间介质厚度 $h$、走线紧贴完整地层、严禁跨分割槽）。

### 1.2 共模（Common-Mode, CM）单极/偶极电缆辐射

当两根或多根外接导线（如 USB 线、$24\text{ V}$ 直流电源线、RS-485 线缆）上流过同向同相的共模噪声电流 $I_{\text{CM}}$（由 PCB 内部地平面阻抗压降 $V_{\text{noise}} = I_{\text{return}} \cdot Z_{\text{gnd}}$ 驱动）时，整根长度为 $L$ 的外接电缆变成一根高效辐射天线，其远场电场强度 $E_{\text{CM}}$ 为：

$$
E_{\text{CM}} = 1.257 \times 10^{-6} \, \frac{I_{\text{CM}} \, f \, L}{r}
$$

| 辐射机制 | 远场场强缩放律 | 导致 $3\text{ m}$ 处达 CISPR 32 Class B 限值（$40\text{ dB}\mu\text{V/m} = 100\,\mu\text{V/m}$ @ $100\text{ MHz}$）所需电流 | 决定性抑制杠杆 |
| :--- | :--- | :--- | :--- |
| **差模环路辐射（DM）** | $\propto I_{\text{DM}} \, f^2 \, A / r$ | 若环路面积 $A = 10\text{ cm}^2$（$10^{-3}\text{ m}^2$），需高达 **$2.28\text{ mA}$** 的 $100\text{ MHz}$ 差模谐波电流 | 4 层板紧耦合完整地层（$A$ 缩至 $< 0.2\text{ cm}^2$）、源端串联阻尼减缓 $t_r$ |
| **共模电缆辐射（CM）** | $\propto I_{\text{CM}} \, f \, L / r$ | 对于 $L = 1.0\text{ m}$ 电缆，**仅需 $2.4\,\mu\text{A}$** 的 $100\text{ MHz}$ 共模电流即直接触碰超标红线！ | **端口共模扼流圈（CMC）+ 贴近接口的旁路滤波电容 + 屏蔽层 $360^\circ$ 搭接** |

> **工程第一铁律**：在 $30\sim 300\text{ MHz}$ 频段，同等电流下共模电缆辐射效率比板内差模环路高出近 **1000 倍**！这就是为什么把整块板装进金属盒里却忘了在露出来的 USB/电源口加共模滤波时，暗室测试照样暴毙。

---

## 2. 走线、边沿带宽与回流路径控制（源头治理）

### 2.1 决定高频辐射上限的不是时钟频率 $f_0$，而是边沿上升时间 $t_r$！

数字梯形脉冲序列的频谱包络有两个转折频点：$f_1 = \frac{1}{\pi \tau}$（与脉宽相关，此后以 $-20\text{ dB/dec}$ 滚降）和**由上升/下降时间 $t_r$ 决定的高频拐点 $f_{\text{knee}}$**（此后以 $-40\text{ dB/dec}$ 陡峭滚降）：

$$
f_{\text{knee}} = \frac{1}{\pi \, t_r} \approx \frac{0.318}{t_r} \quad (\text{工程常用 } 10\%\sim 90\%\text{ 近似 } f_{\text{BW}} \approx \frac{0.35}{t_r})
$$

很多工程师以为“我的 SPI 只有 $4\text{ MHz}$，不算高速信号”——然而现代先进工艺 STM32 / ESP32 的 GPIO 输出驱动器在默认 `VERY_HIGH` 摆率档位下，上升时间 $t_r$ 短达 **$1.2\text{ ns}$**！其频谱能量一直平坦延伸到 $f_{\text{BW}} \approx \frac{0.35}{1.2\text{ ns}} = \mathbf{292\text{ MHz}}$，把整块板子的 SPI 排线变成了一个 $300\text{ MHz}$ 宽带发射机！

- **零成本源头降噪手段**：
    1. 在软件初始化中将非高速 GPIO 的输出驱动能力降为 `GPIO_SPEED_FREQ_LOW`（延长 $t_r$ 至 $8\sim 15\text{ ns}$）；
    2. 在时钟源、SPI `SCK`、RMII/SDIO 驱动引脚紧贴芯片处串联 **$22\sim 47\,\Omega$ 源端阻尼电阻**，与走线及接收端输入电容 $C_{\text{in}}$ 构成低通滤波同时吸收振铃反射；
    3. 对主核/以太网非精密时钟开启 **展频时钟（SSCG，$\pm 0.5\%\sim \pm 1.5\%$ 三角/Hershey-Kiss 调制）**，将窄带谐波能量平摊到邻近带宽内，可直接削平暗室准峰值（QP）尖峰 **$6\sim 10\text{ dB}$**（注意 UART/CAN/RF 基准晶振不可展频）。

### 2.2 高频回流路径与“跨地分割槽”灾难

在直流下，电流沿电阻最小路径（直线）返回；而在频率超过 $100\text{ kHz}$ 后，电磁场最小电感原理强迫返回电流**死死贴在信号走线正下方的参考地平面上流动**（$90\%$ 的回流能量集中在走线正下方宽度 $\pm 3 h$ 的窄带内，$h$ 为信号层到地层的介质厚度）。

```text
【致命错误: 信号线跨越 AGND / DGND 地平面分割缝隙】        【正确做法: 统一完整地平面 + 物理分区布局】
   信号线 (Top) ─────────────────────────►                 信号线 (Top) ─────────────────────────►
   ──────────┐    缝隙槽    ┌─────────────                 ═════════════════════════════════════════
   DGND (L2) │  ◄─ 回流被迫 │ AGND (L2)                    完整统一 GND 平面 (L2, 零开槽!)
             └──绕行数十毫米┘ (形成巨型环路天线 + 缝隙天线!)  ◄─ 高频回流紧贴走线正下方直返, 面积趋近于零!
```

**4 层板黄金 EMC 叠层**：`L1(Signal) — 薄芯/半固化片 0.1~0.2 mm — L2(完整无分割 GND) — 厚芯板 — L3(PWR/GND) — 0.1~0.2 mm — L4(Signal)`。若 L1 信号必须打过孔换层到 L4，**必须在换层过孔 $1.0\text{ mm}$ 紧邻处放置接地回流缝合过孔（Stitching Via）**，并在 L2/L3 间补充高频去耦电容为回流切换参考层提供低感通道。

---

## 3. 屏蔽罩效能与孔缝泄漏长度上限（$\lambda / 20$ 准则）

当板上有大功率开关电源、$2.4\text{ GHz}$ 射频功放或高速千兆处理器，必须加装镀锡钢/洋白铜（Nickel Silver）板级屏蔽罩（EMI Shielding Can）时，决定屏蔽效能（SE）的瓶颈**从来不是金属板本身的厚度**（$0.2\text{ mm}$ 铜/洋白铜在 $100\text{ MHz}$ 处的吸收加反射屏蔽效能超过 $100\text{ dB}$），而是**屏蔽罩底部焊脚间距、散热通风孔与缝隙的最大线性长度 $l_{\max}$**！

长度为 $l_{\max}$ 的狭缝在高频下会变成一根高效的**缝隙天线（Slot Antenna）**，其屏蔽效能近似为：

$$
\text{SE}_{\text{slot}}\text{ (dB)} \approx 20 \log_{10}\left( \frac{\lambda}{2 \, l_{\max}} \right) \quad (\text{适用于 } l_{\max} \le \frac{\lambda}{2})
$$

- 当缝隙长度 $l_{\max} = \lambda / 2$ 时，$\text{SE} = 0\text{ dB}$，电磁波无衰减全透射；
- 为保证在最高关心频点（如 $f_{\max} = 1\text{ GHz}, \lambda = 30\text{ cm}$）至少具备 **$20\text{ dB}$** 的孔缝屏蔽衰减，要求 $l_{\max} \le \frac{\lambda}{20} = \mathbf{15\text{ mm}}$；若目标是 $2.4\text{ GHz}$ 射频谐波（如二次谐波 $4.8\text{ GHz}, \lambda = 62.5\text{ mm}$），屏蔽罩四周接地焊盘与接地过孔间距必须严控在 **$\le 3.0\text{ mm}$**！同时**多开一群小圆孔（面积相同）的屏蔽效果远好于开一条长条散热缝**。

---

## 4. 最小手算算例：跨分割槽差模超标与 $1\text{ m}$ USB 电缆共模超标定量核算

设某物联网边缘控制器需通过 **CISPR 32 Class B（3 米法半电波暗室）** 辐射发射认证，在 $f = 150\text{ MHz}$ 处的法定准峰值限值为 **$40.0\text{ dB}\mu\text{V/m}$**（换算线性场强 $E_{\text{lim}} = 10^{40/20}\times 10^{-6} = \mathbf{100.0\,\mu\text{V/m}}$）。

### 算例一：一根 $25\text{ MHz}$ 以太网 RMII 时钟线跨越 $20\text{ mm}$ 地槽引起的六次谐波超标

该时钟线的 6 次谐波落在 $f = 150\text{ MHz}$，谐波电流幅值 $I_{\text{DM}} = 4.0\text{ mA}$：
1. **错误布局（跨越 $20\text{ mm}$ 宽电源分割缝，回流被迫绕行形成面积 $A_{\text{bad}} = 20\text{ mm} \times 15\text{ mm} = 3.0\times 10^{-4}\text{ m}^2$ 的环路）**：
    在 $r = 3.0\text{ m}$ 处产生的差模辐射场强为：

    $$E_{\text{DM,bad}} = 1.316\times 10^{-14} \times \frac{(4.0\times 10^{-3}) \times (1.5\times 10^8)^2 \times (3.0\times 10^{-4})}{3.0} = \mathbf{118.4\,\mu\text{V/m}} \quad (\mathbf{41.5\text{ dB}\mu\text{V/m}})$$

    仅这一根线就**直接超标 $+1.5\text{ dB}$**（计入暗室地面反射镜面叠加最多再抬升 $+6\text{ dB}$ 至 $47.5\text{ dB}\mu\text{V/m}$）！
2. **修复后（走线贴合 $h = 0.15\text{ mm}$ 介质厚度下的完整 L2 地层，长度 $40\text{ mm}$，环路面积 $A_{\text{good}} = 40\text{ mm}\times 0.15\text{ mm} = 6.0\times 10^{-6}\text{ m}^2$）**：
    环路面积缩小了 **$50$ 倍（$-34\text{ dB}$）**，辐射场强暴跌至 $E_{\text{DM,good}} = \mathbf{2.37\,\mu\text{V/m}}$（$7.5\text{ dB}\mu\text{V/m}$），留出超过 **$32\text{ dB}$** 的认证裕量！

### 算例二：$1.0\text{ m}$ 非屏蔽 USB 线缆上的微安级共模电流超标核算

假设同一块板子板内差模已完全达标，但 USB 差分线对内不等长或地弹噪声向 $L = 1.0\text{ m}$ 长的外部 USB 线缆耦合了区区 **$I_{\text{CM}} = 8.0\,\mu\text{A}$** 的 $150\text{ MHz}$ 共模电流：

$$
E_{\text{CM}} = 1.257\times 10^{-6} \times \frac{(8.0\times 10^{-6}) \times (1.5\times 10^8) \times 1.0}{3.0} = \mathbf{502.8\,\mu\text{V/m}} \quad (\mathbf{54.0\text{ dB}\mu\text{V/m}}!)
$$

**区区 $8\,\mu\text{A}$ 的共模泄漏电流就让整机在 $150\text{ MHz}$ 狂飙超标 $+14.0\text{ dB}$！**
- **整改措施**：在紧靠 USB 插座（距离 $< 5\text{ mm}$）处串联一颗 $100\text{ MHz}$ 共模阻抗为 $90\sim 120\,\Omega$ 的高频共模扼流圈（如 Murata `DLP11SN900HL2`），并将 USB 金属外壳通过 $360^\circ$ 弹簧片或低感多过孔低阻抗搭接至干净的机壳接口地（Chassis Ground），可将 $I_{\text{CM}}$ 压低 $15\sim 20\text{ dB}$，辐射立刻回落至 $34\sim 39\text{ dB}\mu\text{V/m}$ 顺利过检。

---

## 5. 暗室整改失效边界与反直觉避坑指南

1. **“盲目分割 AGND 和 DGND”是 80% 中小团队自造辐射超标的元凶**：许多早期教材鼓吹在 PCB 上把模拟地和数字地切开再单点连接。在 $10\text{ MHz}$ 以上的高频系统中，只要哪怕一根 SPI 采集线或晶振耦合线不小心跨过了切开的缝隙，地弹压差立刻驱动整个数字板和模拟板像两片偶极子金属翼一样疯狂辐射！现代混合信号 PCB 设计规范（Henry Ott / Analog Devices）明确主张：**采用一整块绝对完整不分割的统一主地平面，通过严格的空间分区布局（模拟区器件与数字区器件分居两侧、互不交错）实现高频回流自然隔离**。
2. **“猪尾巴（Pigtail）”屏蔽线接地在 $100\text{ MHz}$ 以上彻底失效**：将屏蔽电缆的铜编织网拧成一根 $3\text{ cm}$ 长的细辫子再焊到 PCB 地焊盘上，这根 $3\text{ cm}$ 细导线的寄生电感约 $L \approx 25\text{ nH}$；在 $150\text{ MHz}$ 处其感抗高达 $X_L = 2\pi f L = \mathbf{23.6\,\Omega}$，高频共模噪声根本泄不进地平面，反而顺着屏蔽层外皮继续辐射！屏蔽电缆必须采用金属夹箍实现 **$360^\circ$ 全周无缝压接**。
3. **贴片磁珠（Ferrite Bead）在大直流偏置下的饱和失效**：在 $1.5\text{ A}$ 电源线上串联一颗标称“$600\,\Omega$ @ $100\text{ MHz}$、额定电流 $2\text{ A}$”的 `0603` 铁氧体磁珠时，查阅厂商 DC Bias 曲线会发现：当直流电流达到 $1.5\text{ A}$ 时，铁氧体磁芯早已严重磁饱和，其在 $100\text{ MHz}$ 处的真实阻性阻抗可能已从 $600\,\Omega$ 跌至不到 **$45\,\Omega$**！选型必须核对实际工作直流电流下的有效阻抗曲线，并确保磁珠高频段呈现阻性（$R > X_L$）而非纯感性（避免与去耦电容在某频点串联谐振反而放大噪声）。

---

## 参考文献

1. Ott, H. W., *Electromagnetic Compatibility Engineering*, John Wiley & Sons, 2009 (Chapters 6, 11, 16: Shielding, Digital Circuit Radiation, and Unified Ground Plane Partitioning).
2. Paul, C. R., *Introduction to Electromagnetic Compatibility*, 2nd Edition, John Wiley & Sons, 2006 (Differential-Mode vs. Common-Mode Far-Field Closed-Form Models).
3. CISPR 32:2015 / EN 55032:2015, *Electromagnetic Compatibility of Multimedia Equipment — Emission Requirements* (Class A & Class B 3m / 10m Radiated Limits).
4. FCC 47 CFR Part 15 Subpart B, *Unintentional Radiators* (§15.109 Radiated Emission Limits).
5. Bogatin, E., *Signal and Power Integrity — Simplified*, 3rd Edition, Prentice Hall, 2018 (Return Current Distribution & Bandwidth vs. Rise Time).
