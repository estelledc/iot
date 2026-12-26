---
schema_version: '1.0'
id: particulate-matter-pm25-sensor
title: PM2.5颗粒物传感器原理与精度校正
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - optical-sensors-iot
  - digital-twin-sensor-calibration
  - humidity-sensor-capacitive-resistive
tags:
  - PM2.5
  - 激光散射
  - 空气质量
  - 传感器校准
  - PMS5003
  - SPS30
---
# PM2.5颗粒物传感器原理与精度校正

生态环境监管国控站所用的 $\beta$ 射线吸收法（BAM）或微量振荡天平法（TEOM）是真正“称量滤膜上干态颗粒物质量”的计量仪器，单台造价十余万元且体积庞大；而物联网网格化监测与新风净化器中广泛部署的百元级激光颗粒物传感器（如攀藤 PMS5003、Sensirion SPS30）本质上是**光学粒子计数器（Optical Particle Counter, OPC）或散射光度计**——它们从不直接称重，而是通过 $650\ \mathrm{nm}$ 激光散射光脉冲反演颗粒体积，再乘上一个写死在固件里的假定等效密度换算为 $\mu\mathrm{g/m^3}$。这一物理机制决定了它在现场有两大系统性失真：**大雾高湿天（$\mathrm{RH} > 80\%$）气溶胶吸湿膨胀导致读数虚高 2–3 倍触发误报警**，而在**柴油车尾气黑碳高吸收场景下又可能漏报 50% 以上** [1, 2, 6]。

---

## 1. 米氏（Mie）散射物理与数浓度-质量反演链条

### 1.1 无量纲尺寸参数与散射区间边界

空气动力学当量直径 $d_p \le 10\ \mu\mathrm{m}$（PM10）、$\le 2.5\ \mu\mathrm{m}$（PM2.5）与 $\le 1.0\ \mu\mathrm{m}$（PM1.0）的悬浮颗粒穿过波长为 $\lambda$（主流红光半导体激光器 $\lambda = 650\ \mathrm{nm}$）的准直激光束时，散射光强角分布由**无量纲尺寸参数 $x$** 与**复折射率 $m = n - i k$**（实部 $n$ 决定相位速度与散射，虚部 $k$ 决定光吸收损耗）共同支配 [8]：

$$
x = \frac{\pi \, d_p}{\lambda}
$$

对于 $\lambda = 650\ \mathrm{nm}$ 激光，不同粒径颗粒跨越了三个截然不同的电磁散射物理区 [1, 8]：

| 散射物理区间 | 尺寸参数范围 | 对应 $\lambda=650\ \mathrm{nm}$ 粒径 | 散射截面 $C_{\mathrm{scat}}$ 标度律 | 对低成本 PM2.5 传感器的工程后果 |
| :--- | :--- | :--- | :--- | :--- |
| **瑞利散射（Rayleigh）** | $x \ll 1$ | $d_p < 0.15\ \mu\mathrm{m}$ | $C_{\mathrm{scat}} \propto \dfrac{d_p^6}{\lambda^4}$ | **物理探测盲区**：粒径减半散射光强暴跌 $64$ 倍，$<0.3\ \mu\mathrm{m}$ 超细燃烧核脉冲完全淹没在 TIA 热噪声下 [1] |
| **米氏散射（Mie）** | $x \sim 1\text{–}20$ | $0.2\ \mu\mathrm{m} \le d_p \le 4.0\ \mu\mathrm{m}$ | 随 $x$ 与 $m$ 出现非单调震荡峰（Mie 共振） | **PM2.5 核心工作区**（$d_p = 2.5\ \mu\mathrm{m}$ 时 $x \approx 12.1$）：脉冲幅度与粒径非严格一一映射，极易受折射率偏移干扰 |
| **几何光学区** | $x \gg 1$ | $d_p > 5.0\ \mu\mathrm{m}$ | $C_{\mathrm{scat}} \propto d_p^2$（正比于几何截面积） | 粗扬尘与花粉脉冲幅度大，但在低流速进气口易因惯性撞击沉积损失，导致 PM10 采样代表性差 [2, 6] |

### 1.2 光学腔体结构与从脉冲到 $\mu\mathrm{g/m^3}$ 的隐含假设

```text
环境空气 ──► [迷宫进气道] ──► [准直透镜 + 650 nm 激光二极管] ══════► [锥形吸光黑阱 Light Trap]
                                        │ 敏感照射体积 (~0.1 mm³)
                                        ▼ 60°~90° 侧向散射光脉冲
                                [光电二极管 PD] ──► [跨阻放大器 TIA + 带通滤波] ──► [MCU ADC 脉冲分箱]
                                        │
                              [微型轴流风扇 / 热对流气道] ──► 排气口 (维持恒定体积流量 Q)
```

固件将单位时间内测得的各脉冲高度通道颗粒计数转换为体积数浓度 $N_i$（单位：$\mathrm{particles/m^3}$，覆盖 $0.3\text{–}0.5\ \mu\mathrm{m}$、$0.5\text{–}1.0\ \mu\mathrm{m}$、$1.0\text{–}2.5\ \mu\mathrm{m}$ 等分箱），再假设**所有颗粒均为密度恒定为 $\rho_{\mathrm{eff}}$ 的均匀球体**积分求取质量浓度 $C_{\mathrm{mass}}$：

$$
C_{\mathrm{mass}} = \sum_{i} K_i \cdot N_i \cdot \frac{\pi}{6} \, \rho_{\mathrm{eff}} \, \bar{d}_{p,i}^3
$$

其中 $\bar{d}_{p,i}$ 为第 $i$ 档等效几何中值直径，$K_i$ 为出厂使用单分散聚苯乙烯乳胶球（PSL，$m = 1.59 - 0i$）或标准试验粉尘标定的通道传递系数。一旦现场气溶胶由**强吸收性柴油黑碳**（$m \approx 1.95 - 0.79i$，真实形状为分形链状团聚体）主导，同样 $1.0\ \mu\mathrm{m}$ 颗粒的 $90^\circ$ 侧向散射脉冲幅度只有硫酸铵盐（$m \approx 1.53 - 0i$）的 $1/4\text{–}1/3$，芯片会将其误分入更小粒径档甚至漏检，造成质量浓度严重低估 [1]。

---

## 2. 高湿吸湿膨胀（$\kappa$-Köhler 理论）与干态校正手算算例

### 2.1 $\kappa$-Köhler 粒径增长方程

国控参比仪器在称重或 $\beta$ 射线测量前，均配有**动态加热采样管（DHS）或 Nafion 干燥管**将样气相对湿度压低至 $\mathrm{RH} \le 35\%\text{–}50\%$，测的是**干态颗粒物质量**。而百元级 IoT 传感器无加热除湿气路（仅几十毫瓦功率无法加热大流量空气），城市大气中占比极高的硫酸盐、硝酸盐具有强吸湿潮解特性。

根据大气物理学 Petters & Kreidenweis 提出的单参数 **$\kappa$-Köhler 吸湿增长模型** [9]，对于粒径 $d_{\mathrm{dry}} > 100\ \mathrm{nm}$ 的颗粒（可忽略开尔文曲率表面张力修正项，水活度 $a_w \approx \frac{\mathrm{RH}}{100}$），湿态粒径 $d_{\mathrm{wet}}$ 与干态粒径 $d_{\mathrm{dry}}$ 的**吸湿增长因子 $g(\mathrm{RH})$** 为：

$$
g(\mathrm{RH}) = \frac{d_{\mathrm{wet}}(\mathrm{RH})}{d_{\mathrm{dry}}} = \left( 1 + \kappa \cdot \frac{a_w}{1 - a_w} \right)^{1/3}, \qquad a_w = \frac{\mathrm{RH}}{100}
$$

其中无量纲吸湿参数 $\kappa$ 表征气溶胶化学成分亲水性：疏水沙尘/黑碳 $\kappa \approx 0.01\text{–}0.05$，典型城市混合无机盐+有机气溶胶 $\kappa \approx 0.30\text{–}0.45$，纯海盐/硫酸铵可达 $\kappa \approx 0.53\text{–}1.1$ [6, 9]。

由于传感器按颗粒表观体积（$\propto d_{\mathrm{wet}}^3$）累加换算质量，包裹水膜后的表观体积膨胀倍数为 $g(\mathrm{RH})^3 = 1 + \kappa \frac{a_w}{1 - a_w}$。同时考虑到水壳折射率（$n_w = 1.33$）低于干核（$n_p \approx 1.53$）以及颗粒干密度 $\rho_p$（约 $1.6\ \mathrm{g/cm^3}$）与液态水密度 $\rho_w = 1.0\ \mathrm{g/cm^3}$ 的比值，Crilley 等人在 *Atmospheric Measurement Techniques* 中验证的物理干态质量校正公式为 [6]：

$$
C_{\mathrm{dry}} = \frac{C_{\mathrm{raw}}}{1 + \dfrac{\kappa}{\rho_p / \rho_w} \cdot \dfrac{a_w}{1 - a_w}} = \frac{C_{\mathrm{raw}}}{1 + \kappa_{\mathrm{eff}} \cdot \dfrac{\mathrm{RH}}{100 - \mathrm{RH}}}
$$

其中等效质量吸湿系数 $\kappa_{\mathrm{eff}} = \frac{\kappa}{\rho_p / \rho_w}$（城市混合气溶胶现场共址回归常落在 $\kappa_{\mathrm{eff}} \approx 0.25\text{–}0.40$）。

### 2.2 不跳步算例：秋冬季晨雾虚高误报与 Köhler 还原

设某园区户外空气站同时部署了 PMS5003 与 SHT40 温湿度计（$\kappa = 0.40$，$\rho_p / \rho_w = 1.60 \implies \kappa_{\mathrm{eff}} = 0.25$）。凌晨起雾时空气中**真实干态 PM2.5 仅为 $35.0\ \mu\mathrm{g/m^3}$（国家一级优标准）**，环境相对湿度升至 $\mathrm{RH} = 88\%$（$a_w = 0.88$）：

1. **计算颗粒湿粒径增长与体积膨胀**：

    $$g(88\%) = \left( 1 + 0.40 \times \frac{0.88}{1 - 0.88} \right)^{1/3} = (1 + 0.40 \times 7.333)^{1/3} = (3.933)^{1/3} = \mathbf{1.579}$$

    一颗原本干粒径为 $1.80\ \mu\mathrm{m}$ 的颗粒吸水长大至 $2.84\ \mu\mathrm{m}$（不仅表观体积暴增 $3.93$ 倍，甚至原本属于 PM1.0/PM2.5 的颗粒跨过了分级线）。
2. **未经校正的传感器原始跳变读数**：
    按有效质量膨胀因子 $1 + \kappa_{\mathrm{eff}} \frac{a_w}{1 - a_w} = 1 + 0.25 \times \frac{88}{12} = 1 + 1.833 = \mathbf{2.833}$ 计算，传感器吐出的原始 `PM2.5_ATM` 读数高达：

    $$C_{\mathrm{raw}} \approx 35.0 \times 2.833 = \mathbf{99.2\ \mu\mathrm{g/m^3}}$$

    若楼宇新风控制器直接拿 $99.2\ \mu\mathrm{g/m^3}$ 对比阈值（$>75\ \mu\mathrm{g/m^3}$ 判为轻度/中度污染），清晨就会错误关闭节能新风阀并满功率开启风机。
3. **执行 $\kappa$-Köhler 在线修正与高湿截断保护**：
    将实测 `C_raw = 99.2` 与同腔体 `RH = 88%` 代入干态修正方程（注意工程代码中必须对 $\mathrm{RH}$ 设上限钳位，例如 $\mathrm{RH}_{\mathrm{clamp}} = \min(\mathrm{RH}, 93\%)$，防止 $\mathrm{RH} \to 100\%$ 时分母 $100 - \mathrm{RH} \to 0$ 发散）：

    $$C_{\mathrm{dry}} = \frac{99.2}{1 + 0.25 \times \dfrac{88}{100 - 88}} = \frac{99.2}{2.833} = \mathbf{35.0\ \mu\mathrm{g/m^3}}$$

    同时当 $\mathrm{RH} > 95\%$ 出现游离纯雾滴时，单独依靠光学修正已不可逆，固件应置位 `DATA_QUALITY_FOG_WARN` 质量标志位 [6, 7]。

---

## 3. 主流模组对比与带湿度修正的帧解析固件

### 3.1 商用模组工程差异对比

| 型号 | 激光与气道设计 | 接口与数据输出 | 典型工作/休眠电流 | 污染防护与寿命标称 | 评测表现与选型定位 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Plantower PMS5003** [4] | $650\ \mathrm{nm}$ 红光 + 微型风扇 | 3.3 V UART (9600 8N1)，含 6 档原始粒子计数 | 工作 $\sim 65\ \mathrm{mA}$ (@5V)，休眠 $<200\ \mu\mathrm{A}$ | 无防尘鞘气，连续运行约 3 年 | AQ-SPEC 评测同批一致性高（$R^2 > 0.95$），但高湿正偏显著 [2] |
| **Plantower PMSA003I** | 超薄折返迷宫气道 + 风扇 | I²C (`0x12`)，32 字节寄存器表 | 工作 $\sim 55\ \mathrm{mA}$，休眠 $<200\ \mu\mathrm{A}$ | 体积仅 $38\times 35\times 12\ \mathrm{mm}$ | 紧凑型室内净化器与墙面温控面板主流选型 |
| **Sensirion SPS30** [3] | $660\ \mathrm{nm}$ 激光 + 防污染气流路径 + 周期风扇加速吹扫 | UART / I²C，输出 PM1/2.5/4/10 与 5 档数浓度 | 工作 $\sim 55\ \mathrm{mA}$，空闲 $<330\ \mu\mathrm{A}$ | 抗光窗积尘设计，连续运行标称 $>10$ 年 | 长期零点/斜率稳定性显著优于无鞘气方案，适合楼宇 HVAC 长周期免维护 [3] |
| **Alphasense OPC-N3** | 大流量风扇 + 椭圆反射镜收集广角散射光 | SPI，24 个精细粒径通道（$0.35\text{–}40\ \mu\mathrm{m}$） | 测量态 $\sim 175\ \mathrm{mA}$ | 科研/准工业级，单价数百美元 | 需要真实粒径谱反演污染源（扬尘 vs 燃烧）的科研微站 [6] |

### 3.2 PMS5003 32 字节帧严格校验与 $\kappa$-Köhler 补偿实现

PMS5003 输出的 32 字节大端序报文中包含两组易被混淆的质量浓度：偏移 `4..9` 字节称为 `CF=1`（厂内标准粒子折算值），偏移 `10..15` 字节称为“大气环境下”折算值（攀藤固件在 $>100\ \mu\mathrm{g/m^3}$ 区间施加了非线性折线压缩）。**做科学共址校准与 $\kappa$-Köhler 物理修正时，应统一提取未经过度折线扭曲的 `CF=1` 通道（或直接使用 `16..27` 字节的 6 档原始粒子数重新回归）** [2, 5]：

```python
import struct

def parse_pms5003_and_correct_rh(frame: bytes, rh_percent: float, kappa_eff: float = 0.28,
                                 slope: float = 1.0, intercept: float = 0.0) -> dict:
    """
    解析 PMS5003 32 字节原始帧并执行 kappa-Kohler 吸湿修正 + 本地共址线性校准
    frame: 长度严格为 32 字节的 UART 帧 (0x42 0x4D 开头)
    rh_percent: 紧邻进气口测得的相对湿度 (0~100%), 注意切勿把温湿度计贴在发热 MCU 旁!
    """
    if len(frame) != 32 or frame[0] != 0x42 or frame[1] != 0x4D:
        raise ValueError("Invalid PMS5003 frame header or length")

    frame_len = struct.unpack(">H", frame[2:4])[0]
    expected_csum = struct.unpack(">H", frame[30:32])[0]
    if frame_len != 28 or (sum(frame[:30]) & 0xFFFF) != expected_csum:
        raise ValueError("PMS5003 checksum mismatch")

    # 解包 12 个无符号 16 位大端整数: [0..2]=CF1 PM1/2.5/10, [3..5]=ATM PM1/2.5/10, [6..11]=0.1L 粒子数
    fields = struct.unpack(">12H", frame[4:28])
    pm25_cf1 = float(fields[1])

    # 钳位 RH 至 [0, 93%] 防止凝露奇点除零，并标记 >95% 大雾不可信标志
    fog_warning = rh_percent >= 95.0
    rh_clamped = min(max(rh_percent, 0.0), 93.0)
    aw = rh_clamped / 100.0

    # 1. kappa-Kohler 吸湿膨胀还原干态浓度
    hygro_factor = 1.0 + kappa_eff * (aw / (1.0 - aw)) if rh_clamped > 40.0 else 1.0
    pm25_dry = pm25_cf1 / hygro_factor

    # 2. 本地国控参比站共址回归修正 (遵循 HJ 1090-2020 线性斜率/截距校正)
    pm25_calibrated = max(0.0, slope * pm25_dry + intercept)

    return {
        "pm25_raw_cf1": pm25_cf1,
        "pm25_calibrated": round(pm25_calibrated, 1),
        "count_gt_0p3um_per_0p1L": fields[6],
        "fog_warning": fog_warning,
    }
```

---

## 4. 真实失效边界与工程防坑

1. **温湿度传感器装在主板发热区导致湿度修正彻底失效**
    - **失效机理**：ESP32 + Wi-Fi + LDO 使密闭小壳体内部温度比外界环境高出 $6\ ^\circ\mathrm{C}$。外界环境 $15\ ^\circ\mathrm{C}$、$\mathrm{RH} = 90\%$ 的潮湿空气一旦在板载 SHT40 处被烘热到 $21\ ^\circ\mathrm{C}$，饱和水汽压上升会使板载读数骤降至 $\mathrm{RH} \approx 62\%$，而快速抽过 PMS5003 光腔的气溶胶根本来不及在 $10\ \mathrm{ms}$ 驻留时间内完全蒸发脱水——结果算法以为只有 $62\%$ 湿度不予大力修正，大雾虚高依旧 [5]。
    - **工程对策**：温湿度探头必须与 PM 传感器进气道同腔体热隔离放置，迎风直接测量未受主板加热的进气温湿度。
2. **高浓度重合误差（Coincidence / Pulse Pile-up）造成沙尘暴饱和低估**
    - **失效机理**：单粒子计数假设同一时刻敏感照射体积（约 $0.1\ \mathrm{mm}^3$）内至多只有 1 颗粒子。当沙尘暴或火灾烟雾使浓度冲上 $>500\text{–}1000\ \mu\mathrm{g/m^3}$ 时，多颗小粒子同时穿过光束合并为一个宽大脉冲，计数器漏计颗粒个数同时误判粒径，响应曲线出现严重非线性弯曲甚至封顶死锁 [1, 4]。
3. **风扇唤醒未预热即采样 + 长期光窗积尘**
    - **失效机理**：电池供电节点为省电每 10 分钟唤醒风扇一次；若上电后 $1\ \mathrm{s}$ 就读第一帧，风扇转速尚未稳定且腔内残留上一次静置沉降空气，读数方差极大。连续运行 1 年后，微尘静电吸附在激光准直镜与吸光黑阱表面，本底杂散光抬升导致零点漂移或激光衰减。
    - **工程对策**：唤醒风扇后**必须丢弃前 $30\ \mathrm{s}$ 气路冲洗预热数据** [4]，采集 $10\ \mathrm{s}$ 均值后再拉低 `SET` 引脚休眠；长寿命户外站优先选带每周自动高速吹扫清洁指令的 SPS30，并按《HJ 1090-2020》每季度做平行样斜率比对 [3, 7]。

---

## 5. 参考文献

[1] Hagan, D. H., & Kroll, J. H. "Assessing the Accuracy of Low-Cost Optical Particle Sensors Using a Physics-Based Model." *Atmospheric Measurement Techniques (AMT)*, 13(11), 6343–6355, 2020.
[2] South Coast Air Quality Management District (SCAQMD). *AQ-SPEC Field and Laboratory Evaluation Report: Plantower PMS5003*, Air Quality Sensor Performance Evaluation Center, 2017.
[3] Sensirion AG. *SPS30 Particulate Matter Sensor for Air Quality Monitoring and Control Datasheet*, Version 1.0, 2020.
[4] Plantower Technology (攀藤科技). *PMS5003 Digital Universal Particle Concentration Sensor Manual*, V2.3.
[5] Zheng, T., Bergin, M. H., Johnson, K. K., et al. "Field Evaluation of Low-Cost Particulate Matter Sensors in High- and Low-Concentration Environments." *Atmospheric Measurement Techniques*, 11(8), 4823–4846, 2018.
[6] Crilley, L. R., Shaw, M., Pound, R., et al. "Evaluation of a Low-Cost Optical Particle Counter (Alphasense OPC-N2) for Ambient Air Monitoring." *Atmospheric Measurement Techniques*, 11(2), 709–720, 2018.
[7] 中华人民共和国生态环境部. *HJ 1090—2020 环境空气颗粒物网格化监测技术要求和检测方法*, 2020.
[8] Bohren, C. F., & Huffman, D. R. *Absorption and Scattering of Light by Small Particles*. John Wiley & Sons, 1983.
[9] Petters, M. D., & Kreidenweis, S. M. "A Single Parameter Representation of Hygroscopic Growth and Cloud Condensation Nucleus Activity." *Atmospheric Chemistry and Physics (ACP)*, 7(8), 1961–1971, 2007.
