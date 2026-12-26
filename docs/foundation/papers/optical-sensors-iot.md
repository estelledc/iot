---
schema_version: '1.0'
id: optical-sensors-iot
title: 光电传感器在 IoT 中的应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - photodiode-phototransistor-comparison
  - ambient-light-sensor-als
  - lidar-sensor-tof-principles
tags:
  - 光电传感器
  - ToF
  - LiDAR
  - PPG
  - ALS
  - 光纤传感
  - 光谱
---
# 光电传感器在 IoT 中的应用

在物联网感知层，光电传感器承担着从环境照度（ALS）、毫米级非接触测距（ToF）、可穿戴脉搏血氧（PPG）到桥梁光纤应变与农田多光谱反演的核心物理转换。然而光学感知在现场落地时面临三大硬约束：**超宽背景光动态范围**（从 $0.01\ \mathrm{lx}$ 夜间微光到 $1.0 \times 10^5\ \mathrm{lx}$ 户外直射阳光，跨越 7 个数量级，其中 $940\ \mathrm{nm}$ 近红外太阳辐射极易淹没微弱主动探测脉冲）、**光学窗口串扰与污损**（盖板玻璃内反射在近距直接致盲 ToF，汗液与运动伪影淹没仅占总反射光 $0.5\%$ 的动脉搏动分量）以及**纽扣/锂电池毫瓦级功耗预算**（主动发光 LED 或 VCSEL 激光器动辄数十毫安瞬态电流）[1, 2, 5]。要把光电模组用准，必须从光子-电子转换噪声底限出发，贯通探测器物理、调制解调链路与光机结构设计。

---

## 1. 光电转换物理、响应度与噪声等效功率（NEP）手算

### 1.1 量子效率与光谱响应度

当波长为 $\lambda$、光功率为 $P_{\mathrm{opt}}$（单位：$\mathrm{W}$）的单色光入射半导体耗尽区且光子能量 $hc/\lambda \ge E_g$ 时，激发的光生电流 $I_{\mathrm{ph}}$ 为 [1]：

$$
I_{\mathrm{ph}} = R(\lambda) \cdot P_{\mathrm{opt}}, \qquad R(\lambda) = \frac{\eta(\lambda) \, q \, \lambda}{h \, c} \approx \eta(\lambda) \cdot \frac{\lambda_{\mathrm{nm}}}{1240}\ \left[\mathrm{A/W}\right]
$$

其中 $\eta(\lambda) \in [0, 1]$ 为外量子效率（每个入射光子成功转化为被收集电子-空穴对的概率），$q = 1.602 \times 10^{-19}\ \mathrm{C}$，$h = 6.626 \times 10^{-34}\ \mathrm{J\cdot s}$，$c = 2.998 \times 10^8\ \mathrm{m/s}$。由式可见：在量子效率相近时，波长越长，单位瓦特光功率包含的光子数越多，响应度 $R(\lambda)$ 越高——硅 PIN 光电二极管在 $900\ \mathrm{nm}$ 近红外处 $\eta \approx 0.80$，对应峰值 $R \approx 0.58\ \mathrm{A/W}$；而在 $450\ \mathrm{nm}$ 蓝光处受表层复合限制，$R$ 降至约 $0.22\ \mathrm{A/W}$ [1]。

| 探测器类型 | 内部增益机制 $M$ | 响应带宽量级 | 暗电流与偏压特征 | IoT 主力场景 |
| :--- | :--- | :--- | :--- | :--- |
| **PIN 光电二极管 (PD)** | $M = 1$（无内增益） | $\mathrm{DC}\text{–}\mathrm{GHz}$ | $\mathrm{pA}\text{–}\mathrm{nA}$ 级，$0\text{–}5\ \mathrm{V}$ 低偏压 | ALS 照度计、PPG 血氧、多光谱、精密光度 |
| **光电晶体管 (PT)** | BJT $\beta \approx 50\text{–}500$ | $\mathrm{DC}\text{–}\text{数十 }\mathrm{kHz}$ | $\mathrm{nA}\text{–}\mu\mathrm{A}$ 级（随温度指数倍增） | 光耦隔离、槽型对射限位开关、低速有无检测 |
| **雪崩光电二极管 (APD)** | 碰撞电离线性倍增 $10\text{–}200$ | $\mathrm{MHz}\text{–}\mathrm{GHz}$ | 需 $80\text{–}200\ \mathrm{V}$ 高反偏及温补 | 中远距激光测距仪、光纤分布式传感（OTDR） |
| **单光子雪崩管 (SPAD)** | 盖革模式（Geiger）数字脉冲 $>10^6$ | 死时间 $\sim\mathrm{ns}$ 级 | 约 $20\text{–}30\ \mathrm{V}$ 反偏，有暗计数率 DCR | 微型集成 dToF 模组（如 ST VL53L1X / VL53L5CX）[2] |

### 1.2 不跳步算例：PIN + TIA 探测极限（NEP 与比探测率 $D^*$）

衡量微弱光探测下限的核心指标是**噪声等效功率密度（Noise Equivalent Power, $\mathrm{NEP}$）**——即在 $1\ \mathrm{Hz}$ 等效噪声带宽内产生信噪比 $\mathrm{SNR} = 1$ 所需的最小入射光功率（单位：$\mathrm{W/\sqrt{Hz}}$），以及消除了感光面积差异的**比探测率 $D^* = \sqrt{A_d} / \mathrm{NEP}$**（单位：$\mathrm{cm\cdot\sqrt{Hz}/W}$，即 $\mathrm{Jones}$）[1]。

**手算校验**：设某近红外接收前端选用有效感光面积 $A_d = 1.0\ \mathrm{mm}^2 = 0.01\ \mathrm{cm}^2$ 的硅 PIN 二极管，在 $\lambda = 850\ \mathrm{nm}$ 处 $R = 0.55\ \mathrm{A/W}$，反向偏压下暗电流 $I_d = 1.0\ \mathrm{nA}$，后接跨阻放大器反馈电阻 $R_f = 1.0\ \mathrm{M\Omega}$，室温 $T = 300\ \mathrm{K}$，信号带宽 $B = 10\ \mathrm{kHz}$（忽略强背景光电流，考察暗态探测极限）：
1. **暗电流散粒噪声谱密度**：

    $$i_{n,\mathrm{shot}} = \sqrt{2 q I_d} = \sqrt{2 \times 1.602 \times 10^{-19} \times 1.0 \times 10^{-9}} = \mathbf{1.79 \times 10^{-14}\ \mathrm{A/\sqrt{Hz}}}\ (17.9\ \mathrm{fA/\sqrt{Hz}})$$

2. **反馈电阻 $R_f$ 热噪声（Johnson-Nyquist）电流谱密度**：

    $$i_{n,\mathrm{th}} = \sqrt{\frac{4 k_B T}{R_f}} = \sqrt{\frac{4 \times 1.381 \times 10^{-23} \times 300}{1.0 \times 10^6}} = \mathbf{1.287 \times 10^{-13}\ \mathrm{A/\sqrt{Hz}}}\ (128.7\ \mathrm{fA/\sqrt{Hz}})$$

3. **总等效输入电流噪声谱密度**（设 CMOS 运放输入电流噪声 $1\ \mathrm{fA/\sqrt{Hz}}$ 可忽略）：

    $$i_{n,\mathrm{total}} = \sqrt{i_{n,\mathrm{shot}}^2 + i_{n,\mathrm{th}}^2} = \sqrt{(17.9)^2 + (128.7)^2}\ \mathrm{fA/\sqrt{Hz}} = \mathbf{129.9\ \mathrm{fA/\sqrt{Hz}}}$$

    （可见此时热噪声占主导！只有当 $R_f > 52\ \mathrm{M\Omega}$ 时，$1\ \mathrm{nA}$ 暗电流的散粒噪声才会超过电阻热噪声。）
4. **计算 $\mathrm{NEP}$、$D^*$ 与 $10\ \mathrm{kHz}$ 带宽最小可测光功率 $P_{\min}$**：

    $$\mathrm{NEP} = \frac{i_{n,\mathrm{total}}}{R} = \frac{1.299 \times 10^{-13}\ \mathrm{A/\sqrt{Hz}}}{0.55\ \mathrm{A/W}} = \mathbf{2.36 \times 10^{-13}\ \mathrm{W/\sqrt{Hz}}}$$

    $$D^* = \frac{\sqrt{0.01\ \mathrm{cm}^2}}{2.36 \times 10^{-13}\ \mathrm{W/\sqrt{Hz}}} = \mathbf{4.23 \times 10^{11}\ \mathrm{cm\cdot\sqrt{Hz}/W}}$$

    $$P_{\min}(B=10\ \mathrm{kHz}) = \mathrm{NEP} \cdot \sqrt{10^4\ \mathrm{Hz}} = \mathbf{23.6\ \mathrm{pW}}$$

    若要求测量信噪比达到 $\mathrm{SNR} \ge 20\ \mathrm{dB}$（电流幅值比 $10:1$），接收端至少需要收集到 $236\ \mathrm{pW}$ 的有效信号光功率。

---

## 2. 四大核心 IoT 光学传感模态与算法实现

### 2.1 飞行时间测距（dToF vs iToF）与相位无模糊距离

- **直接飞行时间（dToF）**：由 $940\ \mathrm{nm}$ VCSEL 发射皮秒至纳秒窄脉冲，片上 **SPAD 阵列 + 时间数字转换器（TDC）** 在数千次重复激光脉冲内累积光子到达时刻直方图（Histogram），由峰值时间 $\Delta t$ 解算距离 $d = \frac{c \cdot \Delta t}{2}$。例如 ST VL53L5CX 将接收 SPAD 划分为 $8 \times 8 = 64$ 个独立视场区，以 $15\ \mathrm{Hz}$ 输出微型深度图用于会议室人数清点或料仓满溢体积测算，且完全不采集人脸纹理 [2]。
- **间接飞行时间（iToF）**：发射频率为 $f_{\mathrm{mod}}$ 的连续正弦或方波强度调制光，利用双抽头锁存像素测量回波与发射参考之间的相位差 $\Delta\phi \in [0, 2\pi)$：

$$
d = \frac{c \cdot \Delta\phi}{4\pi f_{\mathrm{mod}}}, \qquad d_{\mathrm{unambiguous}} = \frac{c}{2 f_{\mathrm{mod}}}
$$

**工程权衡手算**：若取调制频率 $f_{\mathrm{mod}} = 50\ \mathrm{MHz}$，当相位达到 $2\pi$ 卷绕时的最大无模糊距离 $d_{\mathrm{unambiguous}} = \frac{3.0 \times 10^8}{2 \times 50 \times 10^6} = 3.0\ \mathrm{m}$；此时 $1^\circ$ 的相位噪声对应的测距抖动为 $\frac{3.0\ \mathrm{m}}{360} = 8.3\ \mathrm{mm}$。若提高调制频率至 $100\ \mathrm{MHz}$，相位分辨率翻倍至 $4.15\ \mathrm{mm}$，但 $1.5\ \mathrm{m}$ 以外的墙面回波就会发生相位混叠（Phase Wrapping），误判为近处幽灵目标——因此商用多频 iToF 均采用双调制频率（如 $60\ \mathrm{MHz} + 80\ \mathrm{MHz}$）借助中国剩余定理解卷绕。

### 2.2 环境光传感（ALS）的双通道明视觉校正

人眼明视觉响应函数 $V(\lambda)$ 峰值在 $555\ \mathrm{nm}$，在 $700\ \mathrm{nm}$ 以上几乎为零；而硅光电二极管对 $750\text{–}1000\ \mathrm{nm}$ 极其敏感。若白炽灯或阳光（富含红外）与冷白光 LED（几乎无红外）产生相同的 $300\ \mathrm{lx}$ 人眼照度，裸硅管的电流可相差 **5×–8×**。

数字 ALS 芯片（如 Vishay VEML7700、ams TSL2591）[3] 在同一晶粒上集成**可见光滤光通道 $C_{\mathrm{ALS}}$** 与**宽谱/近红外通道 $C_{\mathrm{IR}}$**，并在横跨 $0.005\ \mathrm{lx}\text{–}1.2 \times 10^5\ \mathrm{lx}$ 时优先调节积分时间 $T_{\mathrm{int}}$（$25\ \mathrm{ms}\text{–}800\ \mathrm{ms}$）与电容增益档（$\times 1/8 \text{–} \times 2$），防止 ADC 饱和：

```c
// VEML7700 自动量程与高照度四阶多项式非线性补偿（依据 Vishay Designing the VEML7700 Into an Application）
float veml7700_compute_compensated_lux(uint16_t raw_als, float gain, uint16_t it_ms) {
    // 基准分辨率: Gain = 2, IT = 800 ms 时每 count 对应 0.0036 lx (现行最新应用笔记为 0.0042 lx 视封装窗口)
    float base_res = 0.0036f * (800.0f / (float)it_ms) * (2.0f / gain);
    float lux = (float)raw_als * base_res;

    // 当照度 > 1000 lx 且采用小增益档 (1/4 或 1/8) 时，片内前端出现压缩非线性，需做四阶反演修正
    if (lux > 1000.0f) {
        float l2 = lux * lux;
        float l3 = l2 * lux;
        float l4 = l2 * l2;
        lux = 6.0135e-13f * l4 - 9.3924e-9f * l3 + 8.1488e-5f * l2 + 1.0023f * lux;
    }
    return lux;
}
```

### 2.3 可穿戴反射式 PPG 与双波长血氧（$\mathrm{SpO}_2$）解调

腕式/指夹式 PPG（如 Analog Devices MAX30102）[5] 向皮下微血管床发射脉冲光。静脉血、骨骼与表皮构成庞大的静态直流基线 $I_{\mathrm{DC}}$，而每次心室收缩引起的动脉血管容积微张仅产生极微弱的交流调制 $I_{\mathrm{AC}}$——**灌注指数 $\mathrm{PI} = \frac{I_{\mathrm{AC}}}{I_{\mathrm{DC}}}$ 在手腕低温血管收缩时可低至 $0.05\%\text{–}0.2\%$**。

测量血氧饱和度 $\mathrm{SpO}_2$ 依赖氧合血红蛋白（$\mathrm{HbO}_2$）与还原血红蛋白（$\mathrm{Hb}$）在红光（$660\ \mathrm{nm}$）和红外（$940\ \mathrm{nm}$）吸收系数的交叉差异。基于修正朗伯-比尔定律，消去光程与肤色静态衰减项后计算**归一化比值之比（Ratio-of-Ratios）$R$** [6]：

$$
R = \frac{I_{\mathrm{AC},660} / I_{\mathrm{DC},660}}{I_{\mathrm{AC},940} / I_{\mathrm{DC},940}}, \qquad \mathrm{SpO}_2 \approx a - b \cdot R + c \cdot R^2
$$

（临床经验二次标定初值常取 $\mathrm{SpO}_2 \approx 110 - 25 R$，量产必须经人体低氧呼吸舱与血气分析仪对标定标。）为彻底滤除室内 $100\ \mathrm{Hz}$ 灯光干扰，MAX30102 每个采样周期依次执行“**点亮红光采样 $\rightarrow$ 熄灭所有 LED 采环境光底噪并硬件相减 $\rightarrow$ 点亮红外采样 $\rightarrow$ 再次采环境底噪相减**”的相关双采样（CDS）时序，使占空比压至 $1\%\text{–}5\%$，平均工作功耗控制在 $0.7\text{–}2.0\ \mathrm{mW}$ [5]。

### 2.4 光纤布拉格光栅（FBG）与多光谱植被指数（NDVI）

- **结构健康与高压防爆光纤传感**：FBG 纤芯反射中心波长 $\lambda_B = 2 n_{\mathrm{eff}} \Lambda$。轴向应变 $\varepsilon$ 与温度变化 $\Delta T$ 同时引起波长漂移 $\frac{\Delta \lambda_B}{\lambda_B} = (1 - p_e)\varepsilon + (\alpha_\Lambda + \zeta)\Delta T$（$1550\ \mathrm{nm}$ 窗口典型灵敏度为 $1.2\ \mathrm{pm/\mu\varepsilon}$ 与 $10\ \mathrm{pm/^\circ C}$）[7]。工程现场**必须在同一测点并排布置一根不受机械拉力的松套管参考温补光栅**，否则 $10\ ^\circ\mathrm{C}$ 昼夜温差会被误判为 $+83\ \mu\varepsilon$ 的结构伪拉应变。
- **农业多光谱（如 ams AS7341 11 通道传感器 [4]）**：利用叶绿素对红光（$R_{680}$）强吸收与叶片海绵组织对近红外（$R_{850/910}$）高反射计算归一化植被指数 $\mathrm{NDVI} = \frac{R_{\mathrm{NIR}} - R_{\mathrm{Red}}}{R_{\mathrm{NIR}} + R_{\mathrm{Red}}}$。现场部署**必须成对安装朝天漫射余弦校正上行光传感器与朝冠层下行反射传感器**，实时计算反射率比值，否则一片云飘过改变太阳光谱就会使单向下行读数剧烈跳变。

---

## 3. 真实失效边界与光机防坑

1. **盖板玻璃空气隙串扰（Cover-Glass Crosstalk）直接锁死 ToF 近距读数**
    - **失效机理**：工程师为防水美观，在 VL53L1X/L5CX 上方留了 $2\ \mathrm{mm}$ 空气隙再盖一块普通透明亚克力板。发射 VCSEL 光束有约 $4\%\text{–}8\%$ 在盖板上下表面发生菲涅尔反射直接射入紧邻的 SPAD 阵列，光子数远超 $1.5\ \mathrm{m}$ 外深色目标的漫反射回波，导致传感器无论前方有无物体永远死锁报告 `15 mm` 假距离 [2]。
    - **工程对策**：盖板气隙必须控制在 $<0.5\ \mathrm{mm}$ 并加装发泡遮光双孔隔光垫圈（Optical Gasket），将发射腔与接收腔物理隔离，同时在产线对空旷环境执行一次片上 Crosstalk 直方图扣除标定。
2. **户外烈日 $940\ \mathrm{nm}$ 背景光子淹没 SPAD（Pile-up 饱和）**
    - **失效机理**：室内测试可达 $4\ \mathrm{m}$ 的微型 dToF 模组拿到正午户外（$10^5\ \mathrm{lx}$），太阳光谱在 $940\ \mathrm{nm}$ 水汽吸收带虽有凹陷，残余背景光子仍会使 SPAD 在激光脉冲发出前就频繁误触发进入死时间（Pile-up 效应），有效测距骤缩至 $0.4\text{–}0.8\ \mathrm{m}$ 且报 `Sigma Fail`（状态码非 0）[2]。
    - **工程对策**：接收窗口必须镀 $\pm 15\ \mathrm{nm}$ 窄带带通干涉滤光膜；户外远距避障改用高脉冲峰值功率的 $905\ \mathrm{nm}$ InGaAs/Si APD 激光雷达或毫米波雷达互补。
3. **深色墨镜风外观盖板毁掉 ALS 红外补偿系数**
    - **失效机理**：工业设计常用“视觉纯黑、红外高透”的深色油墨盖板隐藏传感器开孔。结果可见光被衰减至 $5\%$，而 $850\ \mathrm{nm}$ 近红外透光率高达 $85\%$，芯片出厂默认的 $C_{\mathrm{ALS}} / C_{\mathrm{IR}}$ 扣除矩阵发生下溢（算出 0 lx 甚至负值）。
    - **工程对策**：一旦使用有色盖板，必须在标准 D65 LED 与卤素灯积分球双光源下重新拟合双通道玻璃透过率矩阵 [3]。
4. **运动伪影（Motion Artifact）与步频谐波锁错心率**
    - **失效机理**：跑步时步频约 $150\text{–}180\ \mathrm{SPM}$（$2.5\text{–}3.0\ \mathrm{Hz}$），手腕表壳惯性微晃与静脉血晃动在光电管上产生的调制幅度可达真实动脉脉搏的 $10\times$，正好落在 $30\text{–}220\ \mathrm{BPM}$ 带通滤波器通带内，简单寻峰会直接把步频当成心率输出。
    - **工程对策**：同步采集三轴 MEMS 加速度计信号作为噪声参考通道，运行自适应归一化最小均方（NLMS）抵消滤波后再做频谱跟踪。

---

## 4. 参考文献

[1] Hamamatsu Photonics K.K. *Opto-Semiconductor Handbook / Photodiode Technical Information*, Chapter 2 (Si Photodiodes & Noise Characteristics), 2023.
[2] STMicroelectronics. *VL53L5CX Time-of-Flight 8x8 Multizone Ranging Sensor with Wide Field of View Datasheet*, DS13754 Rev 4, 2023; *Cover Window Guidelines*, AN5717.
[3] Vishay Semiconductors. *VEML7700 High Accuracy Ambient Light Sensor Datasheet* & Application Note *Designing the VEML7700 Into an Application* (Doc. 84323), 2023.
[4] ams-OSRAM AG. *AS7341 11-Channel Multi-Spectral Digital Sensor Datasheet*, v3-00, 2020.
[5] Analog Devices (Maxim Integrated). *MAX30102 High-Sensitivity Pulse Oximeter and Heart-Rate Sensor for Wearable Health Datasheet*, Rev 1, 2018.
[6] Allen, J. "Photoplethysmography and Its Application in Clinical Physiological Measurement." *Physiological Measurement*, 28(3), R1–R39, 2007.
[7] Measures, R. M. *Structural Monitoring with Fiber Optic Technology*. Academic Press, 2001.
