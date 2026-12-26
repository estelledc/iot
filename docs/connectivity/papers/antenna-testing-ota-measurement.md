---
schema_version: '1.0'
id: antenna-testing-ota-measurement
title: 天线OTA测试与辐射性能评估
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - antenna-propagation-indoor-outdoor
  - link-budget-calculation-lpwan
tags:
  - OTA
  - TRP
  - TIS
  - 天线测试
  - 暗室
  - 辐射效率
  - IoT射频
---
# 天线OTA测试与辐射性能评估

## 1. 工程痛点：为什么传导测试指标满分，整机装壳一上现场通信距离却腰斩？

射频研发中最经典的“翻车”是：**用同轴电缆把射频测试仪直接焊到 PCB 射频口做传导测试（Conducted Test），测出最大发射功率 $+14.0\text{ dBm}$、接收灵敏度 $-102.0\text{ dBm}$ 全部满分；可一旦焊上板载天线、扣上塑料外壳、装上锂电池与显示屏，现场拉距距离瞬间从 $1.5\text{ km}$ 缩水到 $250\text{ m}$！**

传导测试完全看不见整机状态下的三类致命退化：
1. **整机天线辐射效率暴跌**：PCB 地平面太小（尤其是 Sub-GHz 频段地长远小于 $\lambda/4$）、电池金属箔紧贴天线或塑料壳介电常数偏移，导致射频能量大部分在天线匹配网络和介质里变成了热量而非辐射到空中（辐射效率跌至 $10\%\sim 20\%$，即直接白白损失 $7\sim 10\text{ dB}$！）。
2. **整机内部数字噪声自干扰（Desense / 接收机脱敏）**：传导测试时屏蔽罩盖着、有时甚至关了屏幕和电机；整机运行时，DC/DC 开关电源谐波、MIPI 摄像头时钟、USB 3.0 差分线或 MCU 高速 SPI 总线辐射出的宽带电磁噪声直接耦合进板载天线接收口，把接收灵敏度硬生生劣化 $8 \sim 15\text{ dB}$！
3. **三维空间辐射方向图凹陷**：虽然某一方向增益还行，但整机换个握持姿势或倒装后，辐射盲区对准基站直接断联。

**OTA（Over-The-Air，空口辐射）测试**（遵循 CTIA / 3GPP TS 34.114 规范）将处于真实完整工作态的 IoT 整机放进微波暗室，在三维球面（俯仰角 $\theta$ 与方位角 $\phi$）上直接量化两个决定真实覆盖半径的终极指标——**总辐射功率（TRP）**与**总全向灵敏度（TIS）**。

---

## 2. TRP / TIS 球面积分定义与微波暗室测试架构

### 2.1 多探头微波暗室（SG24 / Satimo）球面采样架构

```text
           [暗室吸波尖劈墙面 (抑制墙面反射 > 40 dB)]
    ┌────────────────────────────────────────────────────────┐
    │                  ╭─── 探头环形拱架 (15°步进双极化) ───╮  │
    │                 ╱      测量水平 H 与垂直 V 两正交极化  ╲ │
    │   综测仪 ◄═════╪════►   [转台上的待测 IoT 整机 DUT]     │ │
    │ (CMW500/UXM)   │        方位角 φ 旋转 0°..360°          │ │
    │                │        俯仰角 θ 覆盖 0°..180°          │ │
    └────────────────┴───────────────────────────────────────┴─┘
```

- **远场条件硬门限（Fraunhofer Distance）**：为保证测量探头接收到的是平面波前而非近场电抗分量，暗室测试距离 $R$ 必须满足 $R \ge \frac{2 D^2}{\lambda}$（$D$ 为待测物最大物理尺寸）。对于紧凑型暗室（CATR），则用精密抛物面金属反射镜将球面波提前准直成平面波。

### 2.2 总辐射功率（TRP）与总全向灵敏度（TIS）的精确球面积分公式

在球坐标系 $(\theta \in [0, \pi],\; \phi \in [0, 2\pi])$ 上，设每一方向测得水平与垂直两个正交极化的等效全向辐射功率为 $\text{EIRP}_\theta(\theta, \phi)$ 与 $\text{EIRP}_\phi(\theta, \phi)$（单位：线性功率 $\text{mW}$），有效全向灵敏度为 $\text{EIS}_\theta(\theta, \phi)$ 与 $\text{EIS}_\phi(\theta, \phi)$（单位：$\text{mW}$）：

1. **总辐射功率 TRP（Total Radiated Power）**：对球面所有方向的辐射功率按立体角元 $\sin\theta\,\mathrm{d}\theta\,\mathrm{d}\phi$ 取功率平均（反映整机发射端真正吐进空气的总能量）：

    $$\text{TRP} = \frac{1}{4\pi} \oint \Big(\text{EIRP}_\theta(\theta, \phi) + \text{EIRP}_\phi(\theta, \phi)\Big)\sin\theta\,\mathrm{d}\theta\,\mathrm{d}\phi$$

    离散热身离散采样（通常 $\Delta\theta = \Delta\phi = 15^\circ$，共 $N \times M$ 个格点）：

    $$\text{TRP} \approx \frac{\pi}{2 N M} \sum_{i=1}^{N-1}\sum_{j=0}^{M-1}\Big(\text{EIRP}_\theta(\theta_i, \phi_j) + \text{EIRP}_\phi(\theta_i, \phi_j)\Big)\sin\theta_i$$

    **核心诊断推论**：$\text{TRP (dBm)} - P_{\text{conducted}}\text{ (dBm)} = 10\log_{10}(\eta_{\text{total}})$ 直接给出**整机总辐射效率 $\eta_{\text{total}}$**（含阻抗失配损耗与天线热损耗）！

2. **总全向灵敏度 TIS（Total Isotropic Sensitivity）**：注意 **TIS 是对各方向灵敏度的倒数（线性功率的倒数）做球面加权平均后再取倒数（调和平均！）**：

    $$\text{TIS} = \left[\frac{1}{4\pi} \oint \left(\frac{1}{\text{EIS}_\theta(\theta, \phi)} + \frac{1}{\text{EIS}_\phi(\theta, \phi)}\right)\sin\theta\,\mathrm{d}\theta\,\mathrm{d}\phi\right]^{-1}$$

    **为什么 TIS 用调和平均而不是直接算术平均？** 因为灵敏度数值越小越好（$-95\text{ dBm} = 3.16\times 10^{-10}\text{ mW}$ 远优于 $-75\text{ dBm} = 3.16\times 10^{-8}\text{ mW}$）；在调和平均下，哪怕某几个零点方向 $\text{EIS}$ 极差（$1/\text{EIS} \to 0$），也不会让整机 TIS 瞬间发散到无穷大，而是客观反映全向平均可接收能力。

---

## 3. 最小手算算例：从暗室 TRP/TIS 揪出“6 dB 隐形数字自干扰（Desense）”

一台 NB-IoT 气体报警器（Band 8, $900\text{ MHz}$），先拆开测射频口传导指标：
- 传导发射功率 $P_{\text{cond}} = +23.0\text{ dBm}$，传导接收灵敏度 $S_{\text{cond}} = -108.0\text{ dBm}$。

装入完整塑料壳并通电正常工作后，送进微波暗室做 OTA 测试，测得：
- $\text{TRP} = +17.5\text{ dBm}$；
- $\text{TIS} = -96.0\text{ dBm}$。

**两步法精准拆分“天线效率锅”与“数字自干扰锅”**：
1. **由发射端 TRP 算出天线真实总辐射效率 $\eta_{\text{total}}$**（因为发射功率高达 $+23\text{ dBm}$，不受微弱数字底噪影响）：

    $$\eta_{\text{total, dB}} = \text{TRP} - P_{\text{cond}} = 17.5 - 23.0 = \mathbf{-5.5\text{ dB}} \implies \eta_{\text{total}} = 10^{-5.5/10} \approx \mathbf{28.2\%}$$

    （注：受限于报警器小型外壳尺寸小于 $\lambda/4 \approx 8.3\text{ cm}$，在 $900\text{ MHz}$ 做到 $28\%$ 辐射效率属小型无源天线正常工程水平。）
2. **由互易定理反推“无自干扰时的理想 TIS”并锁定 Desense 量**：
    根据电磁场收发互易定理，同一副无源天线在相近收发频段上的接收效率同样是 $-5.5\text{ dB}$。因此如果整机内部没有数字噪声串扰，理论理想 TIS 应为：

    $$\text{TIS}_{\text{ideal}} = S_{\text{cond}} - \eta_{\text{total, dB}} = -108.0 - (-5.5) = \mathbf{-102.5\text{ dBm}}$$

    而暗室实测 $\text{TIS} = \mathbf{-96.0\text{ dBm}}$，两者相差整整：

    $$\text{Desense} = \text{TIS}_{\text{meas}} - \text{TIS}_{\text{ideal}} = -96.0 - (-102.5) = \mathbf{+6.5\text{ dB}}$$

**根因定位**：整机总共损失了 $12.0\text{ dB}$ 灵敏度（等效通信距离直接腰斩一半以上！），其中 $5.5\text{ dB}$ 是小机身天线物理效率损失，而另外高达 **$6.5\text{ dB}$ 是整机内部某颗开关电源/晶振/屏幕排线耦合进天线的宽带数字噪声（Desense）**！工程师只需在暗室里逐一软件关闭屏幕、切 LDO 关 DC/DC 复测单点 EIS，几分钟就能抓出元凶并加磁珠/屏蔽罩挽回 $6\text{ dB}$ 覆盖余量。

---

## 4. 工程成本与测试失效边界

1. **TIS 测试耗时远超 TRP（30 分钟 vs 2 分钟）**：测 TRP 只需频谱仪扫频功率；测 TIS 必须在每个球面网格点 $(\theta_i, \phi_j)$ 上动态搜索满足误包率（PER $\le 5\%$ 或 BLE $\text{BER} \le 0.1\%$）的临界功率，动辄耗时数十分钟。日常研发迭代只需固定在最大辐射方向做单点 EIS 排查 Desense，待定型或入网认证（如运营商入库强制要求 NB-IoT TRP $\ge +15\sim 17\text{ dBm}$、TIS $\le -97\sim -100\text{ dBm}$）时再跑全 3D 球面。
2. **严禁拿测试夹具同轴线直连供电测 OTA**：任何拉进暗室的 USB 调试线或电源线都会在 $900\text{ MHz} / 2.4\text{ GHz}$ 充当一根巨大的寄生接收天线，彻底扭曲小型 IoT 设备的辐射方向图与地平面电流分布！**OTA 测试必须拔掉一切金属线缆，仅用内置电池供电（或光纤控制接口）进行**。
3. **混响室（Reverberation Chamber）替代方案**：在非方向图诊断的纯量产抽检中，可用金属搅拌桨混响室直接测得空间平均 TRP/TIS，设备造价与占地仅为微波暗室的几分之一，但无法输出三维方向图来定位具体盲区角度。

---

## 参考文献

[1] CTIA Certification, *Test Plan for Wireless Device Over-the-Air Performance*, Version 4.0 / 6.0, 2022–2024.  
[2] 3GPP TR 37.977 & TS 34.114, *User Equipment (UE) / Mobile Station (MS) Over The Air (OTA) Antenna Performance; Conformance Testing*, Release 17.  
[3] Y. Qi et al., "5G Over-the-Air Measurement Challenges: Overview," *IEEE Transactions on Electromagnetic Compatibility*, vol. 59, no. 6, pp. 1661–1670, Dec. 2017.
