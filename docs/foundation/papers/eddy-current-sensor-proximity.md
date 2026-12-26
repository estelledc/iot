---
schema_version: '1.0'
id: eddy-current-sensor-proximity
title: 涡流传感器接近检测与金属识别
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - signal-conditioning-amplifier-filter
  - ultrasonic-distance-measurement
tags:
  - 涡流传感
  - 电感式接近开关
  - LDC
  - 金属识别
  - 趋肤效应
  - 工业IoT
  - 非接触检测
---
# 涡流传感器接近检测与金属识别

在数控机床充满乳化切削液与铁屑飞溅的主轴刀位检测、高速旋转汽轮机轴系微米级轴向窜动监测以及智能回收箱的铝罐/铁罐分拣口里，光电传感器一沾油污即瞎，电容传感器会被切削液水膜严重误触发，霍尔磁传感器只能检测永磁体或背磁导磁体。

**电感式涡流传感器（Eddy-Current Sensor）** 靠交变高频磁场穿透空气、塑料、润滑油、水膜乃至泥浆（所有非导电非导磁介质对磁场完全透明！），只对进入近场的**导电金属目标**产生电磁耦合响应[3][4]。配合现代高分辨率电感数字转换器（LDC，如 TI LDC1612 / LDC1101[1][2]），单块多层 PCB 蚀刻平面螺旋线圈不仅能以亚微米级分辨率测量金属位移，还能同时解耦等效电感变化 $\Delta L$ 与等效涡流损耗电阻 $\Delta R_p$，在无需物理接触的前提下直接分辨目标究竟是铜、铝、304 奥氏体不锈钢还是 45 号碳钢。

---

## 1. 空芯耦合变压器模型、趋肤深度与“铁磁 vs 非铁磁”竞争机理

### 1.1 趋肤深度（Skin Depth）方程

当传感平面螺旋线圈（自感 $L_0$、串联铜损电阻 $R_s$）通以角频率 $\omega = 2\pi f$（典型 $100\text{ kHz}\sim 10\text{ MHz}$）的交变电流时，激发的交变磁场穿过间距 $d$ 打入电导率为 $\sigma$、相对磁导率为 $\mu_r$ 的金属靶材表面。根据法拉第电磁感应定律 $\nabla \times \mathbf{E} = -\frac{\partial \mathbf{B}}{\partial t}$，金属表层感生出闭合环形涡流 $\mathbf{J} = \sigma \mathbf{E}$。交变涡流集中分布在金属表面以下的**趋肤深度 $\delta$** 薄层内（在该深度处涡流密度衰减至表面的 $1/e \approx 36.8\%$）：

$$\delta = \frac{1}{\sqrt{\pi f \mu_0 \mu_r \sigma}}$$

式中真空磁导率 $\mu_0 = 4\pi \times 10^{-7}\text{ H/m}$。**工程硬门槛**：要使涡流响应不因靶材壁厚波动而失准，被测金属靶材的物理厚度 $t_{\text{target}}$ 必须满足 **$t_{\text{target}} \ge 3\delta$**（屏蔽 $>95\%$ 穿透场）。

### 1.2 为什么铝片和铁片靠近线圈时，电感 $L$ 和谐振阻抗 $R_p$ 的变化天差地别？

把传感器线圈（初级：$L_0, R_s$）与金属表层闭合涡流环（次级单匝短路环：等效自感 $L_t$、涡流欧姆电阻 $R_t \propto \frac{1}{\sigma \delta} = \sqrt{\frac{\pi f \mu_0 \mu_r}{\sigma}}$，随间距 $d$ 迅速衰减的互感 $M(d)$）等效为**松耦合空芯变压器**。由基尔霍夫方程反射到初级端口的等效串联阻抗 $Z_{\text{eq}} = R_{\text{eff}} + j\omega L_{\text{eff}}$ 为[2][4]：

$$R_{\text{eff}}(d) = R_s + \frac{\omega^2 M(d)^2}{R_t^2 + \omega^2 L_t^2} R_t, \qquad L_{\text{eff}}(d) = \mu_{\text{eff}}(d) L_0 - \frac{\omega^2 M(d)^2}{R_t^2 + \omega^2 L_t^2} L_t$$

将线圈与高精度 NP0/C0G 电容 $C$ 并联构成 LC 谐振槽路（LDC 芯片标准拓扑[1][2]），其谐振频率 $f_{\text{res}}$ 与并联谐振等效损耗阻抗 $R_p$ 分别为：

$$f_{\text{res}} = \frac{1}{2\pi\sqrt{L_{\text{eff}} C}}, \qquad R_p = \frac{L_{\text{eff}}}{R_{\text{eff}} C} = Q \sqrt{\frac{L_{\text{eff}}}{C}}$$

这里藏着区分所有金属材质的核心物理竞争（高频导磁性聚磁 $\mu_{\text{eff}}$ vs 涡流反磁场去磁）：

| 金属类别与代表材质 | 电导率 $\sigma$ ($\text{MS/m}$) | 相对磁导率 $\mu_r$ | 靠近线圈时的电感 $L_{\text{eff}}$ 响应 | 靠近线圈时的并联阻抗 $R_p$（能量损耗）响应 |
|---|---|---|---|---|
| **高电导非铁磁金属**（紫铜 Cu、铝合金 Al 6061、黄铜） | $25 \sim 59.6$（极高） | $\approx 1.0$ | **强烈下降**（强涡流产生反向抗磁通抵消原磁场，使 $f_{\text{res}}$ 显著升高！） | 适度下降（电导率极高使次级涡流发热内阻 $R_t$ 很小，能量反射损耗相对温和） |
| **高阻弱磁合金**（304/316 奥氏体不锈钢、钛合金） | $0.6 \sim 1.4$（较低） | $1.003 \sim 1.05$ | 下降幅度较小（需更高激励频率弥补大趋肤深度） | **显著下降**（电阻率高使涡流焦耳热损耗比铜高数倍） |
| **铁磁性金属**（Q235 低碳钢、45 钢、430 铁素体不锈钢） | $4 \sim 10$ | **$100 \sim 600$** | 低频下因高 $\mu_r$ 聚磁甚至先升后降；数 $\text{MHz}$ 高频下涡流屏蔽占优而缓降 | **剧烈暴跌！**（大 $\mu_r$ 极大压缩趋肤深度 $\delta$，使表层等效薄层电阻 $R_t \propto \sqrt{\mu_r/\sigma}$ 暴涨，剧烈吸干 LC 槽路能量！） |

### 1.3 传统工业接近开关的衰减系数（Reduction Factor）根源

按国际标准 **IEC 60947-5-2**[3]，传统圆柱形电感接近开关的额定动作距离 $S_n$ 是用边长 $\max(D, 3S_n)$、厚 $1\text{ mm}$ 的 **Fe360 低碳钢方片**标定的，且内部仅靠检测 **LC 振荡器幅度跌落（即只看 $R_p$ 跌破阈值停振！）**来触发开关。正因铁磁碳钢对 $R_p$ 的吸能损耗比铜/铝猛烈得多，同一个传统接近开关面对铝或铜时必须贴得非常近才能停振——造成严重的**材质衰减系数**（碳钢 $K_{\text{Fe}} = 1.00$，304 不锈钢 $K_{\text{SS}} \approx 0.70$，黄铜 $K_{\text{Brass}} \approx 0.45$，铝 $K_{\text{Al}} \approx 0.38$，紫铜 $K_{\text{Cu}} \approx 0.32$）！只有改用同时测量谐振频率偏移 $\Delta f_{\text{res}}$（即 $\Delta L$）或双线圈平衡激励的全金属（Factor-1）架构，才能对铁和铝实现一致的触发距离。

---

## 2. 最小可跟算例：PCB 平面螺旋线圈 + TI LDC1612 四种金属趋肤深度与 28-bit 测距手算

设计一块用于高速分拣产线与非接触限位的 4 层 PCB 涡流传感节点，外径 $D_{\text{out}} = 14.0\text{ mm}$ 的双层串联圆形平面螺旋线圈：实测空载电感 $L_0 = 18.50\,\mu\text{H}$、线圈直流与高频交流串联等效电阻 $R_s = 2.40\,\Omega$，并联一颗 $C = 330\text{ pF}$（$1\%$ C0G/NP0 级零温漂陶瓷电容），接入 **TI LDC1612**（$28\text{-bit}$ 频率比数字转换器，外部高稳温补晶振参考频率 $f_{\text{REF}} = 40.000\text{ MHz}$）[1]。

```text
   4层 PCB 蚀刻对称螺旋线圈 (L_0 = 18.5 μH)
         ┌───────┬───────┐
         │      ═╪═ C    │  (330 pF NP0/C0G 零温漂谐振电容)
         L_eff   │       ├──► IN0A ┐
         R_eff   │       │         ├─► [TI LDC1612 / LDC1101] ◄── 40 MHz TCXO 参考时钟
         └───────┴───────┼──► IN0B ┘      │ (I2C 输出 28-bit 频率字 DATAx 与 R_p)
   ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ─ ┘                ▼
     间距 d (0.5 ~ 7 mm)            MCU 解算距离 d 与 ΔR_eff/ΔL 材质相角
   ═══════════════════════  导电金属靶材 (厚度 t >= 3δ)
```

### 2.1 第一步：空载谐振频率、$Q$ 值与 LDC1612 激励电流校验

1. **空载谐振频率 $f_0$**：

    $$f_0 = \frac{1}{2\pi\sqrt{L_0 C}} = \frac{1}{2\pi\sqrt{18.50\times 10^{-6} \times 330\times 10^{-12}}} = \frac{1}{2\pi \times 7.8134\times 10^{-8}} = \mathbf{2.0369\text{ MHz}}$$

2. **空载品质因数 $Q_0$ 与并联谐振阻抗 $R_{p,0}$**：

    $$Q_0 = \frac{2\pi f_0 L_0}{R_s} = \frac{2\pi \times 2.0369\times 10^6 \times 18.50\times 10^{-6}}{2.40} = \frac{236.77\,\Omega}{2.40\,\Omega} = \mathbf{98.65}$$

    $$R_{p,0} = \frac{L_0}{R_s C} = \frac{18.50\times 10^{-6}}{2.40 \times 330\times 10^{-12}} = \mathbf{23.36\text{ k}\Omega}$$

    核对 LDC1612 手册[1]硬约束：LDC1612 要求槽路并联阻抗落在 $1\text{ k}\Omega \le R_p \le 100\text{ k}\Omega$ 且谐振频率 $f_0 < 0.25 f_{\text{REF}} = 10\text{ MHz}$——此处的 $23.36\text{ k}\Omega$ 与 $2.04\text{ MHz}$ 恰好落在最佳低噪工作甜点区（芯片维持 $1.0\text{ V}_{\text{peak}}$ 正弦振荡仅需驱动电流 $I_{\text{drive}} \approx \frac{\pi V_{\text{peak}}}{4 R_{p,0}} \approx 34\,\mu\text{A}$）！

### 2.2 第二步：$2.037\text{ MHz}$ 下四种工业金属的趋肤深度与铝箔穿透陷阱手算

代入 $\delta = \bigl(\pi f_0 \mu_0 \mu_r \sigma\bigr)^{-1/2}$（其中 $\pi f_0 \mu_0 = \pi \times 2.0369\times 10^6 \times 4\pi\times 10^{-7} = 8.0414\text{ H}\cdot\text{Hz/m}$）：

1. **紫铜（Cu，$\sigma = 58.0\text{ MS/m}, \mu_r = 1.0$）**：$\delta_{\text{Cu}} = \frac{1}{\sqrt{8.0414 \times 5.80\times 10^7}} = \mathbf{46.3\,\mu\text{m}}$（最小不穿透靶厚 $3\delta = 0.14\text{ mm}$）；
2. **6061 铝合金（Al，$\sigma = 25.0\text{ MS/m}, \mu_r = 1.0$）**：$\delta_{\text{Al}} = \frac{1}{\sqrt{8.0414 \times 2.50\times 10^7}} = \mathbf{70.5\,\mu\text{m}}$（最小靶厚 $3\delta = 0.21\text{ mm}$）；
3. **304 奥氏体不锈钢（SS304，$\sigma = 1.39\text{ MS/m}, \mu_r \approx 1.02$）**：$\delta_{\text{SS304}} = \frac{1}{\sqrt{8.0414 \times 1.02 \times 1.39\times 10^6}} = \mathbf{296.2\,\mu\text{m}}$（最小靶厚 $3\delta = 0.89\text{ mm}$）；
4. **45 号碳钢（Fe，$\sigma = 5.5\text{ MS/m}$，高频小信号相对磁导率 $\mu_r \approx 120$）**：$\delta_{\text{Fe}} = \frac{1}{\sqrt{8.0414 \times 120 \times 5.5\times 10^6}} = \mathbf{13.7\,\mu\text{m}}$！
5. **食品包装铝箔失效警报**：家用药板/酸奶封口铝箔厚度通常只有 **$t_{\text{foil}} = 12\sim 18\,\mu\text{m} \ll \delta_{\text{Al}} (70.5\,\mu\text{m})$**！如果在 $2\text{ MHz}$ 下测 $15\,\mu\text{m}$ 薄铝箔，大部分交变磁通会直接刺穿铝箔漏到空气背后，涡流削弱且受箔厚公差剧烈调制；检测超薄金属镀层/铝箔**必须把谐振频率拉高到 $10\sim 30\text{ MHz}$** 以压缩 $\delta$！

### 2.3 第三步：微米级位移分辨率与 $(L, R_p)$ 材质向量分类

LDC1612 输出 28-bit 频率数字码 $\text{DATA} = \left\lfloor 2^{28} \cdot \frac{f_{\text{res}}}{f_{\text{REF}}} \right\rfloor$。空载读数为：

$$\text{DATA}_0 = \left\lfloor 268,435,456 \times \frac{2.0369}{40.000} \right\rfloor = \mathbf{13,669,410}$$

当一块铝合金挡板在 $d = 2.00\text{ mm}$ 工作点附近移动 $\Delta d = 1.0\,\mu\text{m}$ 时，实测耦合电感斜率约为 $\frac{\Delta L}{L_0 \Delta d} \approx 1.2 \times 10^{-4}\ /\mu\text{m}$（即电感相对变化 $120\text{ ppm/}\mu\text{m}$，谐振频率相对变化 $\frac{\Delta f}{f_0} \approx -\frac{1}{2}\frac{\Delta L}{L_0} = 60\text{ ppm/}\mu\text{m}$）：

$$\Delta\text{DATA}(1\,\mu\text{m}) = 13,669,410 \times 60 \times 10^{-6} \approx \mathbf{820\text{ LSB / }\mu\text{m}}$$

即使扣除本底热噪声与转换带宽均方根抖动（约 $25\text{ LSB}_{\text{rms}}$），一块几美分成本的 PCB 蚀刻线圈也能轻松达到 **$0.05\sim 0.1\,\mu\text{m}$（亚微米级）**重复定位分辨率！若改用同时输出 16-bit $L$ 与 16-bit $R_p$ 的 **TI LDC1101**[2]，只需计算归一化损耗斜率比 $\gamma = \frac{\Delta(1/R_p)}{\lvert\Delta L / L_0\rvert}$——由于在同一任意未知间距 $d$ 下，$\Delta(1/R_p)$ 与 $\Delta L$ 均同比例正比于几何耦合系数平方 $M(d)^2$，相除后**间距因子 $M(d)^2$ 自动约消**，直接得到与距离近似无关的材质本征指纹（铜 $\gamma \approx 0.12$，铝 $\gamma \approx 0.21$，304 不锈钢 $\gamma \approx 0.85$，碳钢 $\gamma > 4.5$），一步完成非接触金属分拣！

---

## 3. 失效边界与工程代价

1. **探测距离硬天花板（$d_{\max} \le 0.5\sim 0.8 D_{\text{coil}}$ 铁律）**：线圈近场偶极磁感应强度随轴向距离的三次方 $B(d) \propto (R_{\text{coil}}^2 + d^2)^{-3/2}$ 急剧衰减，而反射回初级的互感平方项 $M(d)^2$ 更是以**距离的六次方（$d^{-6}$）**崩塌！一颗直径 $14\text{ mm}$ 的线圈在 $d > 10\text{ mm}$ 处信号已彻底沉入热噪声地板。绝不能指望一颗 $10\text{ mm}$ 小探头去测 $30\text{ mm}$ 外的金属——要测远距离必须按比例放大线圈外径（牺牲横向空间分辨率）。
2. **谐振电容与 PCB 铜箔热膨胀引起的微米级温漂**：普通 X7R 陶瓷电容在 $-20^\circ\text{C}\sim +85^\circ\text{C}$ 范围内电容量漂移高达 $\pm 10\%$（对应假位移几毫米，直接报废！），**谐振槽路电容必须 100% 强制指定 C0G / NP0（I 类介质，温漂 $\le \pm 30\text{ ppm/K}$）**！即便用了 NP0 电容，FR-4 基板铜走线热膨胀与铜电阻率正温漂（$+3930\text{ ppm/K}$ 改变 $R_s$ 与寄生涡流分布）仍会引入约 $15\sim 40\text{ ppm/K}$ 的残余电感温漂。微米级精密轴位移探头必须在 PCB 背面或非感应侧蚀刻一只**完全对称的盲参考线圈（Reference Coil）**接入 LDC1612 第二通道做差分比率扣除！
3. **齐平安装（Flush Mounting）周围金属安装支架吸空 $Q$ 值**：如果把无铁氧体背磁屏蔽的裸 PCB 线圈直接塞进铝合金机械外壳圆孔里，外壳圆孔壁本身就成了一个永久紧贴线圈的短路涡流环，当场吃掉 $70\%$ 的空载 $Q$ 值与动态范围！齐平嵌入金属机壳的探头必须在线圈背面贴附高磁导率低损耗**锰锌/镍锌铁氧体磁屏蔽片（Ferrite Backing Sheet）**，并将线圈外边缘与周围金属安装孔壁留出至少 $0.3 D_{\text{coil}}$ 的环形绝缘退让带。

## 参考文献

[1] Texas Instruments, *LDC1612, LDC1614 Multi-Channel 28-Bit Inductance to Digital Converter for Inductive Sensing Datasheet*, Document SNOSCY9A, 2016.
[2] Texas Instruments, *LDC1101 High-Resolution Inductance-to-Digital Converter with Rp+L Measurement Datasheet (SNOSD01B)* and *Application Note SNOA930A: LDC Sensor Design*, 2015.
[3] IEC 60947-5-2:2019, *Low-voltage switchgear and controlgear — Part 5-2: Control circuit devices and switching elements — Proximity switches*, International Electrotechnical Commission, 2019.
[4] J. García-Martín, J. Gómez-Gil, and E. Vázquez-Sánchez, "Non-Destructive Techniques Based on Eddy Current Testing," *Sensors*, vol. 11, no. 3, pp. 2525–2565, 2011.
