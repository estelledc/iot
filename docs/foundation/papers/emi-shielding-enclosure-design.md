---
schema_version: '1.0'
id: emi-shielding-enclosure-design
title: EMI屏蔽与机壳设计减少辐射发射
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - emc-fundamentals-iot-device
  - conducted-emi-filter-design
tags:
  - EMI屏蔽
  - 法拉第笼
  - 屏蔽效能
  - 导电衬垫
  - 机壳设计
  - 板级屏蔽
  - 波导截止
---

# EMI屏蔽与机壳设计减少辐射发射

很多硬件团队把主板塞进一只厚达 $2\text{ mm}$ 的全铝合金铸造机壳里，满心以为得到了“铜墙铁壁的法拉第笼”，结果送进暗室测试 $500\text{ MHz–}2.4\text{ GHz}$ 辐射发射时，屏蔽效能（SE）非但没有理论上的 $100\text{ dB}$，竟然只剩下区区 **$6\text{ dB}$**！

电磁屏蔽领域有一条颠扑不破的铁律：**决定金属机壳或板级屏蔽罩真实屏蔽效能的，从来不是金属板本身有多厚，而是机壳上最长的那一条未导电封堵的接缝（Slot）、散热开孔（Aperture）以及穿透屏蔽壳未做滤波的外部线缆**。

---

## 1. 屏蔽效能（SE）三项机制与趋肤深度物理计算

电磁波垂直入射到厚度为 $t$、电导率为 $\sigma$、磁导率为 $\mu$ 的均匀金属屏蔽壁时，总屏蔽效能 $\mathrm{SE}$（单位：$\text{dB}$，定义为无屏蔽场强与有屏蔽场强之比 $20\log_{10}(E_0 / E_1)$）由 Schelkunoff 传输线理论分解为三项之和：

$$
\mathrm{SE} = R + A + B \quad [\text{dB}]
$$

- **$R$（界面反射损耗，Reflection Loss）**：源于空间波阻抗 $Z_w$（远场平面波 $Z_0 = 377\text{ }\Omega$）与良导体极低本征阻抗 $Z_s = \sqrt{\frac{j\omega\mu}{\sigma}}$ 的剧烈失配，对**电场与高频平面波极强**，但对**低频近场磁场（$Z_w \ll 377\text{ }\Omega$）极弱**！
- **$A$（内部吸收损耗，Absorption Loss）**：电磁波在金属内部呈指数衰减，完全取决于厚度 $t$ 与**趋肤深度（Skin Depth）$\delta$** 之比（每穿透 $1$ 个趋肤深度衰减 $8.686\text{ dB}$）：

    $$
    \delta = \frac{1}{\sqrt{\pi f \mu_0 \mu_r \sigma}}, \qquad A = 8.686 \cdot \frac{t}{\delta} \quad [\text{dB}]
    $$

- **$B$（多次内反射修正项）**：当 $A > 15\text{ dB}$ 时可忽略（$B \approx 0$）。

### 手算对比：为什么铝/铜罩挡不住 $100\text{ kHz}$ 开关电源低频磁场？

计算铜（$\sigma = 5.8 \times 10^7\text{ S/m},\; \mu_r = 1$）与普通冷轧钢（$\sigma \approx 0.58 \times 10^7\text{ S/m},\; \mu_r \approx 300$）在 $f = 100\text{ kHz}$ 处的趋肤深度 $\delta$ 与 $0.5\text{ mm}$ 钢/铜壳的吸收损耗 $A$：
- **纯铜 @ $100\text{ kHz}$**：$\delta_{\text{Cu}} = \frac{1}{\sqrt{\pi \times 10^5 \times 4\pi \times 10^{-7} \times 5.8 \times 10^7}} \approx \mathbf{0.209\text{ mm}}$，$0.5\text{ mm}$ 铜壳吸收损耗仅 $A = 8.686 \times (0.5 / 0.209) = \mathbf{20.8\text{ dB}}$（且低频近场磁场反射损耗 $R$ 极小！）；
- **冷轧钢 @ $100\text{ kHz}$**：因高相对磁导率 $\mu_r = 300$，$\delta_{\text{Steel}} \approx \mathbf{0.038\text{ mm}}$，$0.5\text{ mm}$ 钢壳吸收损耗高达 $A = 8.686 \times (0.5 / 0.038) = \mathbf{114\text{ dB}}$，同时提供低磁阻旁路分流磁力线！
- 而在 $100\text{ MHz}$ 以上高频区，铜/铝的 $\delta_{\text{Cu}} \approx 6.6\text{ }\mu\text{m}$，$0.2\text{ mm}$ 极薄白铜/镀锡钢屏蔽罩的吸收损耗就已突破 $260\text{ dB}$——**实测屏蔽效能 100% 由孔缝泄漏封顶！**

---

## 2. 孔缝泄漏公式与蜂窝截止波导定量设计

### 2.1 机壳缝隙的槽天线效应（Slot Antenna Leakage）

机壳盖板之间的一条狭长缝隙（或显示屏矩形开窗），无论缝宽有多窄，只要其**最大线性长度 $l_{\max}$** 接近半波长 $\lambda/2$，就会变成一根高效谐振缝隙天线，把壳内电磁能量几乎无损地全量辐射出去！对于 $l_{\max} \le \lambda / 2$ 的单条缝隙，屏蔽效能上限由最大长度决定：

$$
\mathrm{SE}_{\text{slot}} \approx 20\log_{10}\!\left(\frac{\lambda}{2 \, l_{\max}}\right) = 20\log_{10}\!\left(\frac{c}{2 \, f \, l_{\max}}\right) \quad [\text{dB}]
$$

**不跳步手算算例**：一台铝制边缘计算盒子的上下盖板仅在四角打了 4 颗螺丝，长边两颗螺丝之间隔着 $l_{\max} = 15\text{ cm}$（$0.15\text{ m}$）的未压紧氧化缝隙。考察 $f = 500\text{ MHz}$（$\lambda = 0.60\text{ m}$）时的屏蔽效能：

$$
\mathrm{SE}_{\text{slot}} = 20\log_{10}\!\left(\frac{0.60}{2 \times 0.15}\right) = 20\log_{10}(2.0) = \mathbf{6.02\text{ dB}}!
$$

整个昂贵铝壳在 $500\text{ MHz}$ 几乎形同虚设！若要保证在 $1\text{ GHz}$（$\lambda = 30\text{ cm}$）以下达到 $\ge 20\text{ dB}$ 孔缝屏蔽（即 $l_{\max} \le \lambda / 20$），相邻螺钉或导电簧片（EMI Gasket）触点的最大间距必须严控在：

$$
l_{\max} \le \frac{30\text{ cm}}{20} = \mathbf{1.5\text{ cm}}
$$

### 2.2 散热孔设计铁律：多孔阵列 vs 截止波导（Waveguide Below Cutoff）

1. **宁钻 $N$ 个小圆孔，绝不开一条等面积长条散热槽**：$N$ 个相同小圆孔（直径 $d$，孔距 $> 2d$）组合后的屏蔽效能仅比单孔下降 $10\log_{10}(N)$（例如 100 个 $\varnothing 4\text{ mm}$ 圆孔在 $1\text{ GHz}$ 下：单孔 $20\log_{10}(300 / 8) = 31.5\text{ dB}$，100 孔总 $\mathrm{SE} = 31.5 - 20 = 11.5\text{ dB}$；而同通风面积的 $80\text{ mm} \times 16\text{ mm}$ 长槽在 $1\text{ GHz}$ 下仅剩 $5.5\text{ dB}$！）。
2. **高风量强屏蔽的蜂窝截止波导通风窗**：把散热圆孔/六边形孔做成具有一定厚度深度 $t$ 的金属蜂窝管。当频率远低于管径截止频率 $f_c \approx \frac{1.76 \times 10^8}{d\text{ (m)}}$ 时，电磁波无法在管内传播而呈指数衰减：

    $$
    \mathrm{SE}_{\text{waveguide}} \approx 32 \cdot \frac{t}{d} \quad [\text{dB}]
    $$

    例如用孔径 $d = 3.2\text{ mm}$、深度 $t = 9.6\text{ mm}$（深径比 $t/d = 3$）的铝蜂窝板，在保持极低风阻的同时轻松提供 **$96\text{ dB}$** 的超高屏蔽效能！

---

## 3. 板级屏蔽罩（BLS）与塑料机壳导电喷涂失效边界

1. **板级金属屏蔽罩（Board-Level Shielding, BLS）的接地过孔栅栏**：无线模组（Wi-Fi/4G）与高速 SoC 周边常焊两件式洋白铜（Nickel Silver）屏蔽罩（框体 + 可拆卸顶盖便于返修）。屏蔽框焊盘必须沿着完整周边每隔 $\le \lambda_{\min}/20$（对 $2.4\text{ GHz}$ 即 **$\le 3\text{–}5\text{ mm}$**）打一圈直通主地平面的接地过孔；若只在屏蔽罩四个角点焊接地，罩体在高频下就会变成一只谐振贴片天线，辐射比不加罩反而高出 $+10\text{ dB}$！
2. **阳极氧化铝表面绝缘陷阱**：普通美观的黑色/银色阳极氧化铝（Anodized Aluminum）表面是一层厚 $10\text{–}25\text{ }\mu\text{m}$ 的高绝缘三氧化二铝陶瓷！如果结构件图纸忘了在导电衬垫（导电泡棉/铍铜簧片）压合面与螺丝柱端面注明**局部导电氧化（Chromate / Alodine）或激光去氧化露铝**，两块铝壳之间直流电阻高达兆欧级，导电衬垫完全白贴！
3. **单根未滤波穿透线缆彻底毁掉整机屏蔽**：任何从屏蔽机壳内部直接穿出到外部的电源线、RS-485 线或 LED 指示灯引线，都会把内部强电磁场像光纤一样直接导流到壳外发射。所有进出屏蔽边界的导线必须在**入口处 $5\text{ mm}$ 内**就近对机壳地安装穿心电容（Feedthrough Capacitor）、共模扼流圈或将屏蔽电缆金属编织网与金属接头外壳做 **$360^\circ$ 全周环形搭接**（绝不能拧成一根 $3\text{ cm}$ 长的“猪尾巴 Pigtail”接地——$3\text{ cm}$ 细线 $30\text{ nH}$ 电感在 $100\text{ MHz}$ 呈现 $19\text{ }\Omega$ 阻抗，让屏蔽网高频失效！）。

---

## 参考文献

1. Ott, H. W. (2009). *Electromagnetic Compatibility Engineering* (Chapter 6: Shielding). Wiley.
2. Paul, C. R., Scully, R. C., & Steffka, M. A. (2022). *Introduction to Electromagnetic Compatibility* (3rd ed., Chapter 10: Shielding). Wiley.
3. IEEE Std 299-2006 (R2012). *IEEE Standard Method for Measuring the Effectiveness of Electromagnetic Shielding Enclosures*.
4. Laird Performance Materials / Wurth Elektronik. (2021). *Board Level Shielding (BLS) & EMI Gasket Design Guidelines*.
