---
schema_version: '1.0'
id: rf-energy-harvesting-rectenna
title: 射频能量采集整流天线设计与效率分析
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - energy-harvesting-iot
  - boost-converter-energy-harvesting
tags:
  - 整流天线
  - RF能量采集
  - 整流
  - 阻抗匹配
  - 环境能量
  - 肖特基
  - 微功率
---
# 射频能量采集整流天线设计与效率分析

在密封混凝土桥梁内部应变监测、物流冷链无源射频温湿度标签以及工业旋转机械非接触传感节点中，既无法敷设供电线缆、缺乏光照与持续温差，也无法在数年后凿开结构更换电池。**射频能量采集（RF Energy Harvesting, RFEH）**通过**整流天线（Rectenna = Rectifying Antenna）**捕获空间环境中的无线电波（如专门部署的 $915\text{ MHz}$ 射频馈能器、蜂窝基站或近场 Wi-Fi 路由器），将其整流升压为直流电存入超级电容，间歇性地唤醒微功耗传感与反向散射通信电路。

但射频能量采集是所有环境能量采集技术中**功率密度最低、非线性阻抗失配最棘手**的路线：5 米外一台普通 Wi-Fi 路由器送达天线的射频功率往往不足 $1\,\mu\text{W}$（$-30\text{ dBm}$），甚至连普通硅二极管的导通压降都顶不开。只有用 Friis 传输方程算清物理功率上限、用零偏置肖特基二极管压低开启门槛，并解决输入阻抗随功率剧烈漂移的难题，才能区分“可落地的专用远场射频馈能”与“违背能量守恒的伪无源噱头”。

---

## 1. 空间可用射频功率物理上限与整流天线架构

### 1.1 Friis 远场功率衰减律：为什么“靠环境 Wi-Fi 给设备持续供电”几乎不可能？

假设发射机等效全向辐射功率为 $\text{EIRP} = P_t G_t$，在自由空间距离 $d$ 处，增益为 $G_r$、工作波长为 $\lambda = c / f$ 的接收天线能够截获的最大可用射频功率 $P_{\text{RF}}$ 由 Friis 方程严格限定：

$$
P_{\text{RF}} = P_t G_t G_r \left( \frac{\lambda}{4\pi d} \right)^2
$$

从公式可见两个残酷的物理边界：
1. **距离平方反比与频率平方反比**：同样在 $3\text{ m}$ 处，$915\text{ MHz}$（$\lambda = 32.8\text{ cm}$）接收到的射频功率比 $2.45\text{ GHz}$（$\lambda = 12.2\text{ cm}$）高出 $(2.45/0.915)^2 = \mathbf{7.17\text{ 倍（}+8.55\text{ dB）}}$！这就是商用远场射频取能（如 Powercast `TX91501B` + `P2110B` 以及超高频 UHF RFID）几乎全部锚定在 **$868 / 915\text{ MHz}$ Sub-GHz ISM 频段**（FCC 允许最高 $+36\text{ dBm} = 4\text{ W EIRP}$ 专用发射），而极少在 $2.4/5\text{ GHz}$ 做远场取能的根本原因。
2. **环境散射波 vs 专用定向馈能（Dedicated WPT）**：城市环境中背景广播电视/蜂窝信号的空间功率密度仅在 $0.01\sim 1\,\mu\text{W/cm}^2$（可用接收功率 $-35\sim -20\text{ dBm}$），仅够维持极低占空比微瓦节点；只有部署专用 $1\sim 4\text{ W EIRP}$ 定向馈能基站（在 $2\sim 10\text{ m}$ 处提供 $-10\sim +5\text{ dBm}$ 功率），才能稳定支撑定时传感与无线回传。

### 1.2 整流天线四级硬件链路

```text
空间电磁波 ──► [接收天线] ──► [非线性共轭阻抗匹配网络] ──► [肖特基倍压/电荷泵整流器] ──► [冷启动 PMU + 储能电容]
              (50 Ω / 圆极化)  (在目标 Pin 点匹配 Z_rect*)   (高频 AC -> 直流脉动 DC)     (蓄能至 2.4V 后放行唤醒 MCU)
```

整机核心指标为**射频-直流功率转换效率（Power Conversion Efficiency, PCE）**：

$$
\eta_{\text{PCE}} = \frac{P_{\text{DC}}}{P_{\text{RF,avail}}} = \left( 1 - \lvert \Gamma \rvert^2 \right) \cdot \eta_{\text{rect}}(P_{\text{in}}, R_L) = \frac{V_{\text{DC}}^2 / R_L}{P_{\text{RF,avail}}}
$$

其中反射系数 $\Gamma = \frac{Z_{\text{rect}} - Z_{\text{ant}}^*}{Z_{\text{rect}} + Z_{\text{ant}}}$。一旦阻抗失配导致回波损耗 $S_{11} = -3\text{ dB}$，一半珍贵的射频功率在进二极管之前就直接反射回自由空间了。

---

## 2. 肖特基二极管微功率整流拓扑与非线性阻抗挑战

### 2.1 为什么必须选用零偏置肖特基二极管（Zero-Bias Schottky）？

在 $-15\text{ dBm}$（$31.6\,\mu\text{W}$）输入下，$50\,\Omega$ 系统中的射频开路峰值电压仅 $V_{\text{pk}} = \sqrt{2 P_{\text{RF}} R_0} = \sqrt{2 \times 31.6\times 10^{-6} \times 50} \approx \mathbf{56.2\text{ mV}}$！普通硅 PN 结二极管（$V_f \approx 0.65\text{ V}$）根本纹丝不动，且少数载流子反向恢复时间长达纳秒级，在 GHz 频段直接短路失效。

射频整流必须选用**低势垒零偏置肖特基二极管**（多数载流子导电，无反向恢复电荷，导通阈值仅 $0.10\sim 0.18\text{ V}$，极低串联电阻 $R_s$ 与零偏结电容 $C_{j0}$）：

| 商用零偏肖特基二极管 | 饱和漏电流 $I_s$ | 零偏结电容 $C_{j0}$ | 串联电阻 $R_s$ | 反向击穿电压 $V_{\text{br}}$ | 适用功率区与频段 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Skyworks `SMS7630-079LF`** | $5.0\,\mu\text{A}$ | **$0.14\text{ pF}$** | $20\,\Omega$ | $2.0\text{ V}$ | **超弱信号（$-30\sim -10\text{ dBm}$）首选**，支持至 $5.8\text{ GHz}$；但 $V_{\text{br}}$ 仅 $2\text{ V}$，强场（$> +3\text{ dBm}$）会击穿效率暴跌 |
| **Broadcom `HSMS-285C`** | $3.0\,\mu\text{A}$ | $0.18\text{ pF}$ | $25\,\Omega$ | $3.8\text{ V}$ | 经典 $915\text{ MHz}$ 弱信号（$-20\sim 0\text{ dBm}$）倍压整流主力 |
| **Broadcom `HSMS-286C`** | $0.05\,\mu\text{A}$ | $0.18\text{ pF}$ | **$6\,\Omega$** | **$7.0\text{ V}$** | 中高功率专用馈能（$0\sim +15\text{ dBm}$）最高峰值效率（可达 $65\%\sim 75\%$） |

### 2.2 整流拓扑与非线性输入阻抗漂移

- **单级串联/并联半波整流**：损耗二极管最少，在中高功率（$0\sim +10\text{ dBm}$）时峰值 PCE 最高，但输出电压偏低，难以跨过后端 DC-DC 的冷启动门槛（通常 $0.3\sim 0.6\text{ V}$）。
- **两级 Villard / Greinacher 倍压整流器（Voltage Doubler）**：两颗二极管交替在正负半周充电叠加，输出开路电压提升至 $V_{\text{oc}} \approx 2(V_{\text{pk}} - V_{\text{th}})$，是 $915\text{ MHz}$ 商用整流天线综合效率与冷启动电压的最佳甜点。
- **多级 Dickson 电荷泵（$N \ge 4$ 级）**：级数越多虽然空载电压越高，但每一级串联的二极管结电容 $C_{j0}$ 与正向损耗叠加会严重拖垮高频效率与带载能力；工程上单频射频整流级数通常不超过 **$2\sim 4$ 级**，后续升压交给超低功耗 DC-DC 升压芯片（如 TI `BQ25570`、E-peas `AEM40940`，冷启动电压低至 $330\sim 380\text{ mV}$）完成。

**阻抗匹配核心难点**：肖特基二极管的动态结电阻 $r_j \approx \frac{n V_T}{I_s + I_{\text{DC}}}$ 随输入射频功率剧烈变化——同一套倍压电路在 $-25\text{ dBm}$ 时输入阻抗可能是 $600 - j 450\,\Omega$，到了 $0\text{ dBm}$ 变成 $45 - j 60\,\Omega$！同时，前级高 $Q$ 值的 LC 匹配网络本身还能起到**无源电压放大（Passive Voltage Boosting，放大倍数 $\approx \sqrt{R_{\text{rect}} / 50}$）**作用，把 $56\text{ mV}$ 弱信号抬升至 $150\sim 200\text{ mV}$ 跨过二极管导通膝点。

---

## 3. 最小手算算例：专用 $915\text{ MHz}$ 馈能链路功率、电容蓄能时间与占空比预算

设某冷链仓储货架部署一台符合 FCC Part 15.247 法规上限的 **$915\text{ MHz}$ 专用射频馈能器**（$\text{EIRP} = +36\text{ dBm} = 4.0\text{ W}$），货架上 $d = 4.0\text{ m}$ 处的无源温湿度传感器节点配备一颗增益 $G_r = +2.0\text{ dBi}$ 的贴片天线、Powercast `P2110B` 级整流与能量管理前端，以及一颗超低功耗 BLE 传感节点（单次唤醒采集+广播 3 信道共耗能 $E_{\text{tx}} = 45\,\mu\text{J}$，储能电容 $C_{\text{store}} = 100\,\mu\text{F}$，PMU 设定的放行上限电压 $V_{\text{high}} = 3.0\text{ V}$、欠压切断电压 $V_{\text{low}} = 2.0\text{ V}$，系统睡眠漏电电流 $I_{\text{leak}} = 1.0\,\mu\text{A}$）。

### 第一步：核算 $4.0\text{ m}$ 处天线端口可用射频功率 $P_{\text{RF}}$

$915\text{ MHz}$ 波长 $\lambda = \frac{3.00\times 10^8}{915\times 10^6} = 0.3279\text{ m}$。计算自由空间路径损耗（FSPL）：

$$
\text{FSPL} = 20 \log_{10}\left( \frac{4\pi \times 4.0}{0.3279} \right) = 20 \log_{10}(153.30) = \mathbf{43.71\text{ dB}}
$$

计入 $2.0\text{ dB}$ 室内极化/人体微遮挡损耗，到达整流器入口的射频功率为：

$$
P_{\text{RF}}(\text{dBm}) = +36.0 + 2.0 - 43.71 - 2.0 = \mathbf{-7.71\text{ dBm}}
$$

换算为线性功率：

$$
P_{\text{RF}} = 10^{-7.71 / 10}\text{ mW} = 0.1694\text{ mW} = \mathbf{169.4\,\mu\text{W}}
$$

### 第二步：核算整流直流输出功率与储能电容可释放能量

查 `P2110B` / 优化倍压整流器在 $915\text{ MHz}$、$-7.7\text{ dBm}$ 下的典型整体射频-直流转换效率 $\eta_{\text{PCE}} \approx 42\%$：

$$
P_{\text{DC}} = 169.4\,\mu\text{W} \times 0.42 = \mathbf{71.1\,\mu\text{W}}
$$

扣除睡眠与储能电容静态漏电功耗（平均电压 $2.5\text{ V} \times 1.0\,\mu\text{A} = 2.5\,\mu\text{W}$），净蓄能充电功率 $P_{\text{net}} = 71.1 - 2.5 = \mathbf{68.6\,\mu\text{W}}$。

在电容从 $V_{\text{low}} = 2.0\text{ V}$ 充到 $V_{\text{high}} = 3.0\text{ V}$ 的一个滞回周期内，释放给 MCU 的可用能量为：

$$
E_{\text{avail}} = \frac{1}{2} C_{\text{store}} \left( V_{\text{high}}^2 - V_{\text{low}}^2 \right) = \frac{1}{2} (100\times 10^{-6}\text{ F}) \times (3.0^2 - 2.0^2)\text{ V}^2 = \mathbf{250.0\,\mu\text{J}}
$$

远大于单次采集与广播所需 $45\,\mu\text{J}$（留有 $5.5\times$ 安全启动余量！），每次充满电的最短报告间隔为：

$$
T_{\text{charge}} = \frac{E_{\text{avail}}}{P_{\text{net}}} = \frac{250.0\,\mu\text{J}}{68.6\,\mu\text{W}} = \mathbf{3.64\text{ s}}
$$

### 第三步：对比如果换成 4 米外普通环境 Wi-Fi（$+20\text{ dBm}$ @ $2.45\text{ GHz}$）会怎样？

- $\text{FSPL}(2.45\text{ GHz}, 4\text{ m}) = 52.27\text{ dB}$，若路由器平均发包占空比仅 $10\%$（$-10\text{ dB}$ 平均功率），则 $P_{\text{RF,avg}} = 20 + 2 - 52.27 - 10 = \mathbf{-40.3\text{ dBm}} \approx \mathbf{0.094\,\mu\text{W}}$——不仅连整流器 $-15\sim -20\text{ dBm}$ 的冷启动门槛都达不到，连储能电容自身的 $1\,\mu\text{A}$ 漏电都填不满！这一算例清晰划定了射频能量采集的真实工程边界。

---

## 4. 硬件失效边界与工程避坑清单

1. **冷启动死锁陷阱（Cold-Start Deadlock）**：系统刚部署时储能电容完全没电（$0\text{ V}$）。如果在电容上直接并联了一颗没有迟滞开关隔离的 MCU，当电容电压缓慢爬升到 $0.9\sim 1.4\text{ V}$ 时，MCU 内部上电复位（POR）与漏电电路开始抽走 $50\sim 200\,\mu\text{A}$ 的过渡电流——瞬间超过整流器仅能提供的 $20\,\mu\text{A}$ 充电电流，系统电压被永久钉死在 $1.1\text{ V}$ 永远起不来！**铁律**：储能电容与负载 MCU 之间**必须串联一颗自带超低静态电流（$< 300\text{ nA}$）的滞回电压监控负荷开关**（如 TI `TPS3839` + PMOS 或 `AEM40940` 内置 `LOAD_EN`），电压不到 $3.0\text{ V}$ 绝不接通 MCU，跌破 $2.0\text{ V}$ 立刻硬切断负载让电容安心回血。
2. **极化失配与多径深衰落零点（Null Spots）**：在金属货架林立的室内仓库，固定单频 $915\text{ MHz}$ 连续波经墙壁反射会产生驻波干涉，每隔半波长（$16.4\text{ cm}$）就可能出现一个能量骤降 $-20\text{ dB}$ 的死区零点；且如果节点被随意贴斜 $90^\circ$，线极化天线之间极化失配损失 $>20\text{ dB}$。工程上发射端应采用**圆极化定向天线 + 跳频（FHSS）**打散驻波零点，接收端优先采用双极化或圆极化贴片。
3. **高漏电电解/劣质超级电容毁掉全部蓄能**：射频取能净电流常只有 $10\sim 50\,\mu\text{A}$；一颗普通廉价铝电解电容或劣质双电层法拉电容的自身静态漏电流就高达 $20\sim 100\,\mu\text{A}$，会导致电容永远充不满！储能元件必须选用**低漏电薄膜/X7R 陶瓷电容阵列（漏电 $< 100\text{ nA}$）或专用超低漏电固态锂离子微电容**（漏电 $< 1\,\mu\text{A}$）。

---

## 参考文献

1. Valenta, C. R., & Durgin, G. D., "Harvesting Wireless Power: Survey of Energy-Harvester Conversion Efficiency in Far-Field, Wireless Power Transfer Systems," *IEEE Microwave Magazine*, vol. 15, no. 4, pp. 108–120, 2014.
2. Hemour, S., Zhao, Y., Lorenz, C. H. P., et al., "Towards Low-Power High-Efficiency RF and Microwave Energy Harvesting," *IEEE Transactions on Microwave Theory and Techniques*, vol. 62, no. 4, pp. 965–976, 2014.
3. Skyworks Solutions, *SMS7630 Series: Surface Mount Mixer and Detector Schottky Diodes Datasheet* (SPICE Parasitic Model Parameters), 2018.
4. Powercast Corporation, *P2110B: 915 MHz RF Powerharvester Receiver Datasheet*, Rev. D, 2021.
5. e-peas Semiconductors, *AEM40940: RF Energy Harvesting PMIC Datasheet* (Cold-Start Sensitivity & Hysteretic Load Switch Architecture), 2022.
