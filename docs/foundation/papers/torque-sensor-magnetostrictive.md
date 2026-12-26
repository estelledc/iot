---
schema_version: '1.0'
id: torque-sensor-magnetostrictive
title: 磁致伸缩扭矩传感器原理与工业IoT应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - magnetoresistive-sensor-tmr-gmr
  - strain-gauge-wheatstone-bridge
tags:
  - 扭矩传感
  - 磁致伸缩
  - 工业IoT
  - 非接触
  - 旋转轴
  - 状态监测
  - 传感器
---
# 磁致伸缩扭矩传感器原理与工业IoT应用

在风力发电机主传动轴、工业离心泵机组、化工反应釜搅拌轴以及电驱动桥（e-Axle）中，旋转轴实时扭矩 $T$ 与角速度 $\omega$ 的乘积 $P_{\text{mech}} = T \omega$ 是核算传动效率、判断物料黏度终点以及捕捉早期齿轮点蚀与轴承卡滞的直接物理量。传统的电阻应变片扭矩计必须在旋转轴表面打磨贴片、布线并依赖机械滑环或旋转无线遥测供电：滑环碳刷在数千转高转速下磨损起噪，油污高温工况下应变胶层极易剥落失效。

**磁致伸缩（逆磁致伸缩 / Villari 效应）扭矩传感器**直接利用铁磁性金属传动轴本体（或压装在轴上的铁磁磁化环）在受扭时内部磁导率各向异性变化的物理特性，通过静止悬浮在轴外围 $0.5\sim 2.0\text{ mm}$ 气隙处的激励/检测线圈组实现**完全非接触、无磨损、零轴上供电元件**的长期在线扭矩测量。

---

## 1. 旋转轴扭转主应力分解与逆磁致伸缩物理方程

### 1.1 纯扭转圆轴表面的 $\pm 45^\circ$ 主应力场

考虑一根外径为 $d$（半径 $R = d / 2$）的实心圆轴承受纯扭矩 $T$（单位：$\text{N}\cdot\text{m}$）。轴横截面极惯性矩 $J = \frac{\pi d^4}{32}$，切应力沿半径线性增大，并在轴最外表面达到最大值 $\tau_{\max}$：

$$
\tau_{\max} = \frac{T \cdot R}{J} = \frac{16 \, T}{\pi d^3}
$$

对于空心轴（外径 $d_o$、内径 $d_i$），则有 $\tau_{\max} = \frac{16 \, T \, d_o}{\pi (d_o^4 - d_i^4)}$。根据材料力学莫尔应力圆（Mohr's Circle），轴外表面微元上的纯剪切应力 $\tau_{\max}$ 完全等价于沿与轴线成 **$+45^\circ$ 和 $-45^\circ$** 两个正交方向作用的一对大小相等、符号相反的主应力：

$$
\sigma_1 = +\tau_{\max} \quad (\text{沿 }+45^\circ\text{ 方向纯拉伸}), \qquad \sigma_2 = -\tau_{\max} \quad (\text{沿 }-45^\circ\text{ 方向纯压缩})
$$

### 1.2 逆磁致伸缩效应（Villari Effect）如何将应力转为磁导率差？

铁磁材料（如碳钢、合金结构钢 42CrMo、铁镍非晶合金带）内部存在大量自发磁化的磁畴。在机械应力 $\sigma$ 作用下，磁弹性能（Magnetoelastic Energy）促使磁畴转向，从而改变沿应力方向的相对磁导率 $\mu_r$：

$$
\frac{\Delta \mu_r}{\mu_r} \approx \frac{3 \, \lambda_s \, \mu_0 \, \mu_r}{B_s^2} \, \sigma
$$

其中 $\lambda_s$ 为材料的饱和磁致伸缩系数（常见结构钢在低场下 $\lambda_s > 0$，受拉时导磁率升高、受压时导磁率降低），$B_s$ 为饱和磁通密度。因此，当轴承受正向扭矩 $T > 0$ 时：
- 沿 $+45^\circ$ 拉伸方向的磁导率升高为 $\mu_{+45} = \mu_0 \mu_r (1 + k_\mu T)$；
- 沿 $-45^\circ$ 压缩方向的磁导率降低为 $\mu_{-45} = \mu_0 \mu_r (1 - k_\mu T)$。

### 1.3 非接触式传感拓扑：有源激励电桥（Torductor）vs 永磁编码轴（NCTE）

```text
              ┌─────────────── 静态外壳 (与轴保持 0.5~2.0 mm 空气隙) ───────────────┐
              │   [激励磁极 E1: f_exc = 10~50 kHz]                                  │
              │               │ 交变磁通穿过气隙进入轴表层 (趋肤深度 δ ≈ 0.1~0.5mm)  │
   旋转轴 ════╪═══►  ╱ (+45° 拉应力, 磁阻减小) ──► [检测线圈 S_A] ───┐               │
 (铁磁材料)   │     ●                                                 ├──► 差分锁相解调
              │      ╲ (-45° 压应力, 磁阻增大) ──► [检测线圈 S_B] ───┘      V_diff ∝ T
              └─────────────────────────────────────────────────────────────────────┘
```

工程上衍生出两条主流商业实现路线：
1. **交变激励磁路电桥型（经典 ASEA Ring Torductor 拓扑）**：在静止定子上以 $10\sim 50\text{ kHz}$ 交流电流激励旋转轴表层，由对准 $\pm 45^\circ$ 方向对称分布的两组检测线圈构成磁路惠斯通电桥。零扭矩时两方向磁阻完全对称，差分感应电动势为零；受扭后磁通向低磁阻的 $+45^\circ$ 偏转，产生与扭矩严格线性且带方向正负号的调幅电压。
2. **预磁化编码环 + 无源磁场传感器型（如德国 NCTE 技术）**：先在生产线上将轴的特定区段（或过盈压装的马氏体合金环）做反向周向永久磁化；无扭矩时磁力线完全闭合在轴体内部，外部泄漏磁场为零；受扭时 Villari 效应使闭合磁力线发生螺旋倾斜，在轴外空间泄漏出与扭矩成正比的轴向磁场分量 $B_z \propto T$，由静止的高灵敏度巨磁阻（GMR）或磁通门（Fluxgate）探头直接读出（激励功耗极低，更适合紧凑型工业 IoT 节点）。

---

## 2. 锁相正交解调架构与全维度扭矩传感路线对比

在强电磁干扰的变频电机现场，检测线圈拾取的毫伏级高频调幅信号中混杂着 $50\text{ Hz}$ 工频漏磁与变频器 $8\sim 16\text{ kHz}$ PWM 开关辐射。模拟前端必须采用**与激励源严格同频锁相的正交同步解调（Lock-In Synchronous Demodulation）**，将信号搬移至直流基带并通过窄带低通滤波器剔除一切非同频噪声：

$$
I = \frac{2}{N} \sum_{n=0}^{N-1} v_{\text{diff}}[n] \cos(\omega_0 n T_s), \qquad Q = \frac{2}{N} \sum_{n=0}^{N-1} v_{\text{diff}}[n] \sin(\omega_0 n T_s)
$$

通过投影到校准后的相敏方向 $V_{\text{torque}} = I \cos\phi_0 + Q \sin\phi_0$，不仅获得了极高的信噪比（等效带宽 $< 50\text{ Hz}$），还能直接保留扭矩的正反转符号（正转驱动 vs 反向再生制动）。

| 扭矩测量方案 | 物理接触与磨损 | 满量程综合精度 | 最高转速限制 | 抗油污/粉尘与维护周期 | 典型成本与适用场景 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **磁致伸缩非接触式** | **完全非接触、无磨损** | $\pm 0.5\%\sim \pm 1.0\%\text{ FS}$ | 无机械上限（$> 30,000\text{ rpm}$） | 极强（IP67 全密封，免维护寿命 $>10$ 年） | 中高；工业泵/风机状态监测、电动自行车中置电机、农机/风电在线传感 |
| **应变片 + 机械滑环** | 碳刷物理接触磨损 | $\pm 0.1\%\sim \pm 0.2\%\text{ FS}$ | 受限于滑环线速度（通常 $< 3,000\text{ rpm}$） | 差（滑环需定期清理更换） | 中；实验室低速短期标定台架 |
| **应变片 + 感应遥测** | 轴上贴片 + 非接触供电传输 | **$\pm 0.05\%\sim \pm 0.1\%\text{ FS}$** | 高（可达 $20,000\text{ rpm}$） | 较好（但轴体改动成本高） | 极高；发动机测功机、计量级标准扭矩法兰（如 HBM T40B） |
| **光学扭转角相位差法** | 非接触（双码盘光电读头） | $\pm 0.2\%\sim \pm 0.5\%\text{ FS}$ | 高 | 差（油雾遮挡光栅即失效） | 高；洁净室精密伺服测试台 |

---

## 3. 最小手算算例：离心泵轴表面应力、磁路灵敏度与气隙跳动伪信号核算

### 3.1 算例一：$5.5\text{ kW}$ 离心泵轴额定扭矩与表面主应力核算

设某工厂循环水离心泵电机额定输出功率 $P = 5.5\text{ kW}$，满载转速 $n = 1450\text{ rpm}$，传动轴为直径 $d = 28.0\text{ mm}$ 的 42CrMo 调质合金钢实心轴（剪切模量 $G = 80\text{ GPa}$）：

1. **计算额定输出扭矩 $T_{\text{rated}}$**：

    $$\omega = \frac{2\pi \times 1450}{60} = 151.84\text{ rad/s} \implies T_{\text{rated}} = \frac{P}{\omega} = \frac{5500\text{ W}}{151.84\text{ rad/s}} = \mathbf{36.22\text{ N}\cdot\text{m}}$$

    （工程速算公式：$T = 9549 \times \frac{P_{\text{kW}}}{n_{\text{rpm}}} = 9549 \times \frac{5.5}{1450} = 36.22\text{ N}\cdot\text{m}$。）
2. **计算轴外表面 $\pm 45^\circ$ 主应力幅值 $\tau_{\max}$**：

    $$\tau_{\max} = \frac{16 \times 36.22\text{ N}\cdot\text{m}}{\pi \times (0.028\text{ m})^3} = \frac{579.52}{6.896\times 10^{-5}} = 8.404\times 10^6\text{ Pa} = \mathbf{8.40\text{ MPa}}$$

    工程上磁致伸缩扭矩传感器的最佳线性工作应力区间为 $10\sim 120\text{ MPa}$；此处 $8.40\text{ MPa}$ 偏低（信噪比偏弱），若对测量精度要求较高，可将轴局部监测段车细至 $d' = 22.0\text{ mm}$，此时 $\tau_{\max}' = 8.40 \times (28/22)^3 = \mathbf{17.32\text{ MPa}}$，灵敏度直接翻倍（同时远低于 42CrMo $450\text{ MPa}$ 的剪切屈服极限，安全系数 $>25$）。

### 3.2 算例二：交变激励趋肤深度 $\delta$ 与径向跳动引起的一阶旋转假纹波

1. **为什么激励频率不能无限制提高？**
    电磁场侵入导电铁磁轴的趋肤深度（Skin Depth）为 $\delta = \frac{1}{\sqrt{\pi f \mu_0 \mu_r \sigma}}$。取合金钢电导率 $\sigma = 4.5\times 10^6\text{ S/m}$、相对磁导率 $\mu_r = 200$、激励频率 $f = 20\text{ kHz}$：

    $$\delta = \frac{1}{\sqrt{\pi \times 20,000 \times (4\pi\times 10^{-7}) \times 200 \times (4.5\times 10^6)}} = \frac{1}{\sqrt{7.106\times 10^7}} = \mathbf{0.119\text{ mm}}$$

    这说明 $20\text{ kHz}$ 磁场只感知轴最外表面 **$0.12\text{ mm}$** 的薄壳层！如果轴表面经过渗碳淬火或磨削加工留下不均匀的残余表层应力，或表面出现局部锈斑，都会直接调制成随轴旋转周期性起伏的**转频纹波（Rotational Signal Uniformity, RSU，常达满量程的 $1\%\sim 3\%$）**。
2. **气隙偏心对磁阻的影响**：标称气隙 $g_0 = 1.0\text{ mm}$ 时，若轴承磨损或同轴度偏差导致轴径向跳动 $\Delta g = \pm 0.10\text{ mm}$（$\pm 10\%$ 气隙变化），单侧单探头拾取的磁通幅值会随之剧烈波动 $\pm 10\%$！因此工业探头必须采用**沿轴周向 $360^\circ$ 环绕的对称多极环形定子线圈**，让一侧气隙减小带来的磁通增量与对侧气隙增大带来的磁通减量在空间积分上相互抵消。

---

## 4. 参考固件实现：相敏正交锁相解调与转频纹波整周期均值滤波

在嵌入式 MCU（如 STM32G4 / H7）上采集磁致伸缩传感器的 $\pm 45^\circ$ 差分线圈输出时，必须完成两层数字信号处理：① 用硬件定时器同步 ADC 在激励载波的整周期内执行 I/Q 锁相解调；② 对齐转速传感器的整圈周期滑动平均，彻底抹除铁磁轴材质不均匀引起的旋转周期纹波（RSU）：

```c
#include <stdint.h>
#include <math.h>

#define CARRIER_CYCLES   8
#define SAMPLES_PER_CYC  16
#define DEMOD_WIN_LEN    (CARRIER_CYCLES * SAMPLES_PER_CYC) /* 128 点严格覆盖 8 个整载波周期 */

typedef struct {
    float cos_lut[SAMPLES_PER_CYC];
    float sin_lut[SAMPLES_PER_CYC];
    float cos_phi0;        /* 校准确定的最佳相敏解调角 cos(phi0) */
    float sin_phi0;        /* sin(phi0) */
    float zero_offset_v;   /* 空载零点偏置 (V) */
    float scale_nm_per_v;  /* 标定灵敏度 (N*m / V) */
} mag_torque_demod_t;

void mag_torque_init(mag_torque_demod_t *ctx, float phase_rad, float zero_v, float scale_nm_v) {
    const float two_pi = 6.2831853f;
    for (int k = 0; k < SAMPLES_PER_CYC; k++) {
        float theta = two_pi * (float)k / (float)SAMPLES_PER_CYC;
        ctx->cos_lut[k] = cosf(theta);
        ctx->sin_lut[k] = sinf(theta);
    }
    ctx->cos_phi0       = cosf(phase_rad);
    ctx->sin_phi0       = sinf(phase_rad);
    ctx->zero_offset_v  = zero_v;
    ctx->scale_nm_per_v = scale_nm_v;
}

/* 输入: 差分检测线圈 ADC 电压缓冲 (已去除 ADC 直流偏置, 长度 128)
 * 输出: 实时有符号瞬时扭矩 (N*m)
 */
float mag_torque_demodulate_nm(const mag_torque_demod_t *ctx, const float diff_volts[DEMOD_WIN_LEN]) {
    float acc_i = 0.0f;
    float acc_q = 0.0f;

    for (int n = 0; n < DEMOD_WIN_LEN; n++) {
        int lut_idx = n & (SAMPLES_PER_CYC - 1);
        float v = diff_volts[n];
        acc_i += v * ctx->cos_lut[lut_idx];
        acc_q += v * ctx->sin_lut[lut_idx];
    }

    /* 归一化同相与正交幅值分量 */
    float norm = 2.0f / (float)DEMOD_WIN_LEN;
    float i_val = acc_i * norm;
    float q_val = acc_q * norm;

    /* 相敏投影: 自动保留正反转扭矩极性, 抑制 90° 正交涡流温漂分量 */
    float v_signed = i_val * ctx->cos_phi0 + q_val * ctx->sin_phi0;
    return (v_signed - ctx->zero_offset_v) * ctx->scale_nm_per_v;
}
```

---

## 5. 物理失效边界与现场安装红线

1. **严禁直接用于奥氏体不锈钢（304 / 316）、铝合金或钛合金轴**：304/316 不锈钢在常温下属于顺磁性奥氏体组织（$\mu_r \approx 1.005$），完全不存在铁磁磁畴与 Villari 效应，套上去读数恒为零！若化工食品产线因耐腐蚀必须使用 316 不锈钢轴，只能在联轴器中间串接一段**马氏体不锈钢（如 17-4PH / 420）或表面热喷涂铁磁合金涂层的专用传感短轴**。
2. **磁滞（Hysteresis）与过载退磁记忆效应**：铁磁材料存在固有的磁滞回线，正反向加卸载满量程扭矩时通常带有 $0.3\%\sim 1.5\%$ 的回程迟滞误差。更危险的是，如果设备附近使用强磁力吊盘、电焊机大电流接地回路经过传动轴，或者发生超过轴屈服极限的卡死过载冲击，都会改写轴体内部残余磁化分布，导致预磁化型传感器（如 NCTE）发生不可逆的零点永久漂移甚至彻底退磁，必须通过退磁线圈消磁或返厂重磁化。
3. **轴向弯曲载荷与强杂散磁场串扰**：若联轴器对中不良导致传动轴承受剧烈交变弯矩，轴上下两侧也会产生附加拉压应力；虽然全圆周对称线圈在理想状态下能抵消纯弯矩，但若存在气隙偏心则会漏入弯矩串扰。同时传感器外部必须包裹坡莫合金（Permalloy）或低碳钢磁屏蔽罩，与变频电机端部绕组保持至少 $100\text{ mm}$ 以上间距。

---

## 参考文献

1. Dahle, O., "The Ring Torductor—A Torque-Gauge, without Slip-Rings, for Industrial Measurement and Control," *ASEA Journal*, vol. 33, no. 3, pp. 23–32, 1960.
2. Garshelis, I. J., "Circularly Magnetized Non-Contact Torque Transducers," *IEEE Transactions on Magnetics*, vol. 28, no. 5, pp. 2202–2204, 1992.
3. Fleming, W. J., "Magnetostrictive Torque Sensors—Comparison of Branch, Cross, and Solenoidal Designs," *SAE Technical Paper* 900264, 1990.
4. NCTE AG, *Non-Contact Elastic Magnetoelastic Torque Measurement Technology & Mechanical Integration Guidelines*, Technical Manual, 2022.
5. Jiles, D. C., *Introduction to Magnetism and Magnetic Materials*, 3rd Edition, CRC Press, 2015 (Chapter 14: Magnetostriction and Magnetoelasticity).
