---
schema_version: '1.0'
id: fiber-optic-sensor-iot
title: 光纤传感器在工业IoT温度/应变测量中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 20
prerequisites:
  - optical-sensors-iot
  - corrosion-sensor-structural-health
tags:
  - 光纤传感
  - FBG
  - DTS
  - 布里渊
  - 结构健康监测
  - 工业IoT
  - OTDR
---
# 光纤传感器在工业IoT温度/应变测量中的应用

在 $500\text{ kV}$ 特高压油浸变压器绕组内部热点测温、LNG 液化天然气 $-162^\circ\text{C}$ 储罐泄漏监测、煤矿瓦斯爆炸危险 0 区巷道顶板应力监控以及长达 $50\text{ km}$ 的海底光电复合缆/输油管线巡检中，任何带铜导线的传统电子传感器（RTD 铂电阻、金属应变片、MEMS）都会撞上死胡同：铜引线伸进特高压绕组会瞬间引发绝缘击穿放电；强变频电磁场在百米信号线上感应出数十伏干扰彻底淹没微伏级电桥信号；而在 $50\text{ km}$ 管线上每隔 $1\text{ m}$ 装一只电子传感器意味着要供电和维护 $50,000$ 个有源节点。

**光纤传感器（Fiber-Optic Sensor, FOS）** 直接以直径 $125\,\mu\text{m}$ 的高纯度熔融石英（$\text{SiO}_2$）单模/多模光纤同时充当**无源敏感元件与超低损耗（$1550\text{ nm}$ 波段仅 $<0.20\text{ dB/km}$[5]）光传输通道**：传感现场**零金属、零电源、本质防爆且对极端电磁干扰 $100\%$ 免疫**，只需在几十公里外的安全控制室部署一台光电边缘解调仪（Interrogator），即可通过工业以太网向 IoT 平台实时推送整条资产链路的毫开尔文温升与微应变分布[1][2][3]。

---

## 1. 点式准分布：光纤布拉格光栅（FBG）的热-力耦合物理方程

### 1.1 布拉格波长选择反射与双参数交叉敏感公式

**光纤布拉格光栅（Fiber Bragg Grating, FBG）** 通过紫外准分子激光相位掩模法或飞秒激光直写，在单模光纤纤芯（长度典型 $5\sim 10\text{ mm}$）内刻出空间周期为 $\Lambda$（约 $530\text{ nm}$）的折射率周期性微调制[1][2]。当宽带光（如 C 波段 $1528\sim 1568\text{ nm}$ ASE 光源或扫频激光）射入纤芯时，满足布拉格相位匹配条件的特定窄带中心波长 $\lambda_B$ 被相长干涉原路反射回来，其余波长畅通无阻继续向后传输：

$$\lambda_B = 2\,n_{\text{eff}}\,\Lambda$$

式中 $n_{\text{eff}} \approx 1.468$ 为单模石英纤芯有效折射率。当光栅所在位置同时承受轴向机械应变 $\varepsilon = \Delta L / L$（单位常取微应变 $\mu\varepsilon = 10^{-6}$）和温度变化 $\Delta T$ 时，光栅周期 $\Lambda$ 因机械拉伸/热膨胀而改变，纤芯有效折射率 $n_{\text{eff}}$ 因弹光效应（Photo-elastic effect）与热光效应（Thermo-optic effect）而同步改变。对上式全微分并除以 $\lambda_B$，得到 FBG 核心传感方程（Kersey et al. 1997[2]；IEC 61757-1-1[4]）：

$$\frac{\Delta \lambda_B}{\lambda_B} = (1 - p_e)\,\varepsilon + (\alpha_\Lambda + \zeta)\,\Delta T$$

将标准掺锗石英单模光纤（Corning SMF-28[5]）在 **$\lambda_B = 1550\text{ nm}$** 窗口的一手物理常数代入，看清每一项究竟贡献了多少皮米（$\text{pm} = 10^{-12}\text{ m}$）：
1. **轴向应变灵敏度 $K_\varepsilon$**：石英有效弹光系数 $p_e = \frac{n_{\text{eff}}^2}{2}\bigl[p_{12} - \nu(p_{11} + p_{12})\bigr] \approx \mathbf{0.22}$（拉伸光纤时密度略降导致折射率略微减小，抵消了 $22\%$ 的几何拉长），故应变因子 $(1 - p_e) \approx \mathbf{0.78}$：

    $$K_\varepsilon = \lambda_B (1 - p_e) = 1550\text{ nm} \times 0.78 \times 10^{-6} \approx \mathbf{1.21\text{ pm}/\mu\varepsilon}$$

2. **裸光纤温度灵敏度 $K_T$**：石英热膨胀系数极小（$\alpha_\Lambda \approx 0.55 \times 10^{-6}\text{ K}^{-1}$，仅占 $6\%$），主导项是石英显著的正热光系数 $\zeta = \frac{1}{n_{\text{eff}}}\frac{\partial n_{\text{eff}}}{\partial T} \approx 6.8 \sim 8.3 \times 10^{-6}\text{ K}^{-1}$（占 $94\%$！）：

    $$K_{T,\text{bare}} = \lambda_B (\alpha_\Lambda + \zeta) \approx 1550\text{ nm} \times (0.55 + 6.8)\times 10^{-6}\text{ K}^{-1} \approx \mathbf{11.4\text{ pm/K}}\quad(\text{视掺杂与金属/聚合物增敏封装在 }10.2\sim 28\text{ pm/K})$$

```text
   [单纤波分复用 (WDM) 准分布式 FBG 传感串]
   扫频激光解调仪 ──► 环形器 ──► FBG_1 (λ1=1532nm) ──► FBG_2 (λ2=1540nm) ──► ... ──► FBG_N (λN=1564nm)
         ▲              │       (桥梁主跨应变+温补)    (支座沉降应变)               (索塔锚固区应变)
         └── 光电探测器 ◄┘  (一次扫频同时解回所有无重叠波长峰 λ1', λ2', ..., λN' !)
```

---

## 2. 全分布式光纤传感（DFOS）：同一根普通通信光缆内的三种散射物理

点式 FBG 需要在特定位置预先刻写光栅；而对于 $30\text{ km}$ 输油管道或高压海缆，泄漏和外力挖掘可能发生在任意一米。**分布式光纤传感（Distributed Fiber Optic Sensing, DFOS）** 直接往一根**未经任何改装的普通标准单模/多模通信光缆**里打入窄激光脉冲（光时域反射计 OTDR 原理：距离 $z = \frac{c\,t}{2 n_g}$，$n_g \approx 1.468$ 为群折射率，脉冲宽度 $\tau_p$ 决定空间分辨率 $\Delta z = \frac{c\,\tau_p}{2 n_g}$），依靠石英分子与声学/光学声子的三种本征散射光谱提取沿线成千上万个连续测点[3]：

```text
     背向散射光谱分布 (以入射激光频率 ν_0 / 1550 nm 为中心):
     强度 ▲
          │                  ║ 瑞利弹性散射 (Rayleigh, ν = ν_0, 最强: 查断纤损耗 + φ-OTDR/DAS 声振听音)
          │            ┌─────╫─────┐
          │            │     ║     │ 布里渊非弹性散射 (Brillouin, ν_0 ± 10.8 GHz: 同时线性响应【温度 + 应变】)
          │   ┌────────┼─────╫─────┼────────┐
          └───┴────────┴─────╫─────┴────────┴───► 频率 ν
        斯托克斯拉曼      斯托克斯  反斯托克斯   反斯托克斯拉曼 (Raman, ν_0 + 13.2 THz: 【只响应温度, 对机械应变完全免疫!】)
        (ν_0 - 13.2 THz)
```

| 技术体制 | 散射物理与核心方程 | 测量物理量（是否交叉敏感？） | 典型单端传感距离 / 空间分辨率 | 核心工业 IoT 场景 |
|---|---|---|---|---|
| **拉曼 DTS**（分布式测温） | 光学声子热布居玻尔兹曼比：$\frac{I_{\text{AS}}}{I_{\text{S}}} = \left(\frac{\lambda_{\text{S}}}{\lambda_{\text{AS}}}\right)^4 \exp\!\left(-\frac{h\Delta\nu_R}{k_B T}\right)$（$\Delta\nu_R \approx 13.2\text{ THz}$） | **纯温度**（**对光纤拉伸应变 $100\%$ 物理免疫！**） | $10\sim 30\text{ km}$ / $0.5\sim 1.0\text{ m}$（精度 $\pm 0.5^\circ\text{C}$） | 电缆沟/公路隧道火灾预警、油井剖面、LNG 罐冷点检漏 |
| **布里渊 BOTDR / BOTDA** | 声学声子多普勒频移：$\nu_B = \frac{2 n_{\text{eff}} V_a}{\lambda_0} \approx 10.8\text{ GHz}$（$\sim 0.05\text{ MHz}/\mu\varepsilon$，$+1.0\text{ MHz/K}$） | **绝对应变 + 温度**（两者线性叠加，需双纤或拉曼联解） | $30\sim 100\text{ km}$ / $0.5\sim 2.0\text{ m}$（精度 $\pm 20\,\mu\varepsilon$） | 跨江输油管沉降滑坡、海底光缆锚害拉伸、大坝整体形变 |
| **相干瑞利 DAS（$\phi$-OTDR）** | 窄线宽激光脉冲内散射中心干涉相位差 $\Delta\phi = \frac{4\pi n_{\text{eff}}}{\lambda} \xi \Delta L$ | **动态声波/微振动波形**（$\text{Hz}\sim \text{kHz}$ 频响，等效数万只虚拟麦克风串） | $40\sim 80\text{ km}$ / $1\sim 5\text{ m}$ | 管线第三方挖掘机械识别、高铁周界入侵、油气管道偷油打孔定位 |

---

## 3. 最小可跟算例：C 波段 FBG 信道碰撞容量预算、温-力矩阵解耦与 OTDR 脉宽手算

### 3.1 算例一：单根光纤 C 波段到底最多能串几只大应变 FBG？（防光谱追尾算例）

某海上风电 $90\text{ m}$ 复合材料叶片根部结构健康监测（SHM）系统，使用一台标准 **C 波段（$1528.0\sim 1568.0\text{ nm}$，总可用光谱带宽 $BW = 40.0\text{ nm}$）** 扫频激光解调仪（波长分辨率 $1.0\text{ pm}$）。
叶片在台风极限载荷下承受最大双向动静态应变 $\varepsilon_{\max} = \pm 3,000\,\mu\varepsilon$，海面冬夏环境温差相对 $20^\circ\text{C}$ 基准变化 $\Delta T_{\max} = \pm 50\text{ K}$（$-30^\circ\text{C}\sim +70^\circ\text{C}$）。取封装后 FBG 实测系数 $K_\varepsilon = 1.20\text{ pm}/\mu\varepsilon$，$K_T = 11.5\text{ pm/K}$，反射谱 3 dB 带宽为 $0.25\text{ nm}$：

1. **计算单只 FBG 的极限波长摆幅 $\Delta\lambda_{\text{swing}}$**：
    - 满量程应变摆幅：$\pm 3000\,\mu\varepsilon \times 1.20\text{ pm}/\mu\varepsilon = \pm 3600\text{ pm} = \mathbf{\pm 3.600\text{ nm}}$；
    - 极限温度摆幅：$\pm 50\text{ K} \times 11.5\text{ pm/K} = \pm 575\text{ pm} = \mathbf{\pm 0.575\text{ nm}}$；
    - 单只光栅总单边漂移加光栅自身谱宽与邻道保护带（$0.45\text{ nm}$）：

        $$W_{\text{slot}} = 2 \times (3.600 + 0.575) + 0.25 + 0.45 = 8.35 + 0.70 = \mathbf{9.05\text{ nm / 测点}}$$

2. **单通道最大无碰撞串联数量 $N_{\max}$**：

    $$N_{\max} = \left\lfloor \frac{40.0\text{ nm}}{9.05\text{ nm}} \right\rfloor = \mathbf{4\text{ 只大应变 FBG！}}$$

    **工程警示**：很多厂商宣传册写“单纤可串 30 只 FBG”，那仅在无应变的窄温区纯测温（每只仅需 $1.2\text{ nm}$ 窗口）下才成立！如果把两只中心波长仅隔 $4\text{ nm}$（如 $1540\text{ nm}$ 与 $1544\text{ nm}$）的光栅贴在风电叶片受拉区与受压区，台风一来两只反射峰就会在光谱上**迎面相撞重叠（Spectral Shadowing / Cross-over）**，解调仪寻峰算法当场认错编号导致载荷控制灾难！高密度测点必须采用 $8/16$ 通道光开关时分复用或结合低反射率弱光栅时分+波分混合复用（TDM+WDM）。

### 3.2 算例二：双光栅原位解耦机械微应变与昼夜温升手算

为剥离上述叶片根部测点的温度伪应变（注意：$1\text{ K}$ 温升引起的 $+11.5\text{ pm}$ 漂移等效于 **$+9.58\,\mu\varepsilon$ 的假拉伸应变**，昼夜 $30\text{ K}$ 温差不补偿就会冒出近 $300\,\mu\varepsilon$ 假载荷！），在主贴片应变光栅 $\text{FBG}_1$（刚性粘接于玻璃钢表面，$K_{\varepsilon 1} = 1.20\text{ pm}/\mu\varepsilon,\ K_{T1} = 21.8\text{ pm/K}$，注意此处因粘接在热膨胀系数 $\alpha_{\text{FRP}} = 9.5\times 10^{-6}\text{ K}^{-1}$ 的基底上，基底热膨胀拉动光栅使有效温度系数从裸纤的 $11.4$ 增至 $11.4 + 1.20\times 8.7 \approx 21.8\text{ pm/K}$！）紧旁，并排布置一只穿在松套石英毛细管内、一端自由悬空的**免应力温度参考光栅 $\text{FBG}_2$**（$K_{\varepsilon 2} = 0,\ K_{T2} = 11.4\text{ pm/K}$）：

$$\begin{bmatrix} \Delta\lambda_1 \\ \Delta\lambda_2 \end{bmatrix} = \begin{bmatrix} 1.20 & 21.8 \\ 0.00 & 11.4 \end{bmatrix} \begin{bmatrix} \varepsilon_{\text{mech}} \\ \Delta T \end{bmatrix}$$

正午阳光暴晒且风载增大时，解调仪实测 $\Delta\lambda_1 = +1186.0\text{ pm}$，$\Delta\lambda_2 = +285.0\text{ pm}$：
1. 由参考光栅 $\text{FBG}_2$ 直接锁定真实温升：

    $$\Delta T = \frac{\Delta\lambda_2}{11.4\text{ pm/K}} = \frac{285.0}{11.4} = \mathbf{+25.00\text{ K}}$$

2. 从 $\text{FBG}_1$ 总漂移中精确扣掉热光与基底热膨胀自由应变贡献，得到纯风载机械应变：

    $$\varepsilon_{\text{mech}} = \frac{\Delta\lambda_1 - 21.8\,\Delta T}{1.20} = \frac{1186.0 - 21.8 \times 25.00}{1.20} = \frac{1186.0 - 545.0}{1.20} = \mathbf{+534.2\,\mu\varepsilon}$$

### 3.3 算例三：分布式 OTDR 激光脉宽与空间分辨率/信噪比铁律

在拉曼 DTS 电缆测温中，光脉冲在群折射率 $n_g = 1.468$ 的石英光纤中群速度为 $v_g = \frac{3.00\times 10^8}{1.468} = 2.0436 \times 10^8\text{ m/s}$。若打入脉宽 $\tau_p = 10.0\text{ ns}$ 的激光脉冲，同一时刻到达光电雪崩二极管（APD）的背向散射光来自光纤上一段长度为 $\Delta z$ 的重叠区：

$$\Delta z = \frac{v_g \cdot \tau_p}{2} = \frac{2.0436 \times 10^8\text{ m/s} \times 10.0 \times 10^{-9}\text{ s}}{2} = \mathbf{1.02\text{ m}}$$

若电缆接头热点长度只有 $0.15\text{ m}$（例如高压电缆中间接头接触电阻发热了 $+40\text{ K}$），在 $1.02\text{ m}$ 空间积分平均下，DTS 屏幕上看到的表观温升会被空间卷积削平至约 $\frac{0.15}{1.02}\times 40 \approx \mathbf{+5.9\text{ K}}$！因此在高压电缆中间接头盒处，工程规范强制要求**额外盘绕 $3\sim 5\text{ m}$ 传感光缆环**，确保局部热点覆盖长度大于 DTS 空间分辨率 $\Delta z$！

---

## 4. 失效边界与工程代价

1. **胶粘层剪切蠕变（Strain Transfer Creep）失真**：裸石英光纤杨氏模量高达 $72\text{ GPa}$，而普通环氧树脂或厚聚酰亚胺涂覆层杨氏模量仅 $1\sim 3\text{ GPa}$。如果涂覆层过厚或胶层在湿热循环下发生黏弹性剪切滑移（Shear Lag），钢梁上的真实应变只能传递 $60\%\sim 85\%$ 到纤芯，且在恒定静载下读数逐月缓慢回落。长期精密土木/航空应变 FBG 必须剥除软丙烯酸涂覆层（或采用微米级高模量聚酰亚胺紧包纤 / 金属化钎焊封装），保证粘接有效标距长度 $\ge 20\text{ mm}$[4]。
2. **微弯损耗与小曲率半径脆断**：标准 G.652.D 通信单模光纤在弯曲半径 $< 15\text{ mm}$ 时宏弯漏光损耗剧增（导致拉曼 DTS 斯托克斯/反斯托克斯波长差引起的差分弯曲损耗被误算成数度假温跳！），机械长期安全静态弯曲半径须 $\ge 30\text{ mm}$（狭窄机柜绕线必须改用抗弯单模光纤 G.657.B3）。
3. **高温富氢环境“氢损暗化（Hydrogen Darkening）”与光栅热擦除**：在油气井下（$>150^\circ\text{C}$ 伴生氢气）中，$\text{H}_2$ 分子扩散渗入石英玻璃网格生成 $\text{Si-OH}$ 羟基吸收峰，在数月内将 $1550\text{ nm}$ 光纤损耗拉爆几十 $\text{dB/km}$ 致盲，必须选用密封碳涂覆（Hermetic Carbon-Coated）纯硅芯特种抗氢光纤；同时常规紫外刻写的 I 型 FBG 在 $>250\sim 300^\circ\text{C}$ 下折射率调制会热退火逐渐消退（擦除），$>400\sim 800^\circ\text{C}$ 燃气轮机/排气管测温必须换用**飞秒激光刻写 II 型光栅或再生光栅（Regenerated FBG）**[3]。
4. **解调仪单机 CAPEX 成本平衡点**：光纤本身每米仅几角至几元人民币，但一台工业级多通道扫频 FBG 解调仪或拉曼/布里渊分布式主机成本通常在数千至数万美元量级。只有当“单台解调仪挂载 $>30\sim 100$ 个测点（或覆盖数公里连续管线）”或“现场处于特高压/0 区防爆刚需”时，单测点均摊总拥有成本（TCO）才会显著低于传统防爆电子变送器。

## 参考文献

[1] K. O. Hill and G. Meltz, "Fiber Bragg Grating Technology Fundamentals and Overview," *Journal of Lightwave Technology*, vol. 15, no. 8, pp. 1263–1276, 1997.
[2] A. D. Kersey et al., "Fiber Grating Sensors," *Journal of Lightwave Technology*, vol. 15, no. 8, pp. 1442–1463, 1997.
[3] X. Bao and L. Chen, "Recent Progress in Distributed Fiber Optic Sensors," *Sensors*, vol. 12, no. 7, pp. 8601–8639, 2012.
[4] IEC 61757-1-1:2020, *Fibre optic sensors — Part 1-1: Strain measurement — Strain sensors based on fibre Bragg gratings*, International Electrotechnical Commission, 2020.
[5] Corning Incorporated, *Corning SMF-28 Ultra Optical Fiber Product Information Sheet*, Document PI1424, 2021.
