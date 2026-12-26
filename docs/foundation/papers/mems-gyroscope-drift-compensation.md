---
schema_version: '1.0'
id: mems-gyroscope-drift-compensation
title: MEMS 陀螺仪零偏漂移补偿算法
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - mems-accelerometer-adxl345
tags:
  - 陀螺仪
  - 零偏
  - 漂移补偿
  - 卡尔曼滤波
  - Allan方差
  - MEMS
  - 传感器融合
---
# MEMS 陀螺仪零偏漂移补偿算法

在仓储 AMR 自主航向保持、无人机悬停飞控、云台增稳及云端离线轨迹重建中，MEMS 陀螺仪输出的角速度 $\Omega(t)$ 必须做时间积分才能得到姿态角 $\theta(t) = \theta_0 + \int_0^t \Omega(\tau)\,d\tau$（加速度计基础与寄存器接口可先参阅 [ADXL345 MEMS加速度计开发](mems-accelerometer-adxl345.md)）。积分运算对任何低频偏差都是无情放大器：一颗未补偿的消费级 MEMS 陀螺仪在室温上升 $5^\circ\text{C}$ 后，仅 $0.03^\circ/\text{s}$ 的残余零偏就会在 $3$ 分钟内把机器人航向推歪 $5.4^\circ$。工程上试图靠“多采几百个点取平均”不仅消除不了 $1/f$ 零偏不稳定性，过度拉长平均窗反而会把速率随机游走（RRW）与温漂攒进偏置基准里。必须从科里奥利（Coriolis）正交误差的物理根源出发，利用 Allan 方差精确剥离白噪声与闪烁噪声时间尺度，再部署“准静态门控零偏捕获 + 片上温度多项式补偿 + 一阶高斯-马尔可夫卡尔曼滤波”三级补偿流水线[1][2]。

---

## 1. 科里奥利振动陀螺机理与正交耦合零偏根源

主流硅基 MEMS 陀螺仪均为**科里奥利振动陀螺（Coriolis Vibratory Gyroscope, CVG）**。芯片内部通过静电梳齿锁相环驱动质量块 $m$ 沿驱动轴（$X$ 轴）以固有谐振频率 $f_d \approx 15\text{–}32\,\text{kHz}$（$\omega_d = 2\pi f_d$）做恒幅简谐振动：

$$x(t) = X_0 \sin(\omega_d t) \implies v_x(t) = \dot{x}(t) = \omega_d X_0 \cos(\omega_d t)$$

当芯片绕垂直轴（$Z$ 轴）以角速度 $\Omega_z$ 旋转时，运动质量块在正交的检测轴（$Y$ 轴）上受到与驱动**速度同相（$\propto \cos\omega_d t$）**的科里奥利惯性力：

$$F_{\text{Coriolis},y}(t) = -2 m \, \Omega_z \, v_x(t) = -2 m \omega_d X_0 \Omega_z \cos(\omega_d t)$$

```text
           检测轴 Y 固定电容极板 (检测皮米级科里奥利振幅)
         ═════════════════════════════════════════════════
                           ↕ F_c ∝ Ωz·cos(ωd·t)  [有用同相信号: 皮米级!]
              ┌─────────────────────────┐
  驱动梳齿 <──┤  真空腔单晶硅谐振质量块  ├──> 驱动轴 X: x(t) = X0·sin(ωd·t) (振幅数微米)
              └─────────────────────────┘
                           ↕ F_q ∝ k_xy·sin(ωd·t) [正交机械串扰: 比科里奥利力大数百倍!]
         ═════════════════════════════════════════════════
```

**为什么 MEMS 陀螺的零偏（Zero-Rate Output, ZRO）对温度与封装应力极度敏感？**
对比数量级即可看清真相：驱动振幅 $X_0$ 约为 $2\text{–}5\,\mu\text{m}$，而 $1^\circ/\text{s}$ 角速度在检测轴激发的科里奥利振幅仅为**亚皮米（$10^{-13}\,\text{m}$）量级**，两者相差 $10^7$ 倍！只要 DRIE 刻蚀侧壁存在哪怕 $0.01^\circ$ 的悬臂梁非正交不对称，驱动位移 $x(t)$ 就会直接通过交叉刚度 $k_{xy}$ 向检测轴泄漏一股**与位移同相（$\propto \sin\omega_d t$，即与科里奥利信号正交 $90^\circ$）的正交误差运动（Quadrature Error）**，其幅值往往比 $1^\circ/\text{s}$ 科里奥利信号大几百到几千倍[1]。虽然 ASIC 通过同步相敏检波按 $\cos(\omega_d t + \delta\phi)$ 解调试图滤除 $\sin(\omega_d t)$ 正交项，但当芯片温度变化（硅杨氏模量温度系数约为 $-60\,\text{ppm}/^\circ\text{C}$）或 PCB 受热弯曲时：
1. 驱动与检测模态的谐振频差发生漂移，改变了机械相移 $\delta\phi$；
2. 解调相移哪怕偏离理想正交点 $0.05^\circ$，$\sin(0.05^\circ) \approx 8.7 \times 10^{-4}$ 乘以庞大的正交串扰就会直接泄漏为随温度漂移的直流零偏！

---

## 2. 等效噪声带宽（ENBW）、Allan 方差与积分漂移不跳步手算

### 2.1 从噪声密度到带限 RMS 噪声与角度随机游走（ARW）

数据手册通常给出角速度白噪声单边幅度谱密度 $n_\omega$（单位：$^\circ/\text{s}/\sqrt{\text{Hz}}$ 或 $\text{mdps}/\sqrt{\text{Hz}}$，$1\,\text{mdps} = 0.001^\circ/\text{s}$）。

1. **带限瞬时角速度均方根噪声 $\omega_{\text{rms}}$**：
    当模拟或片内数字抗混叠低通滤波器的 $-3\,\text{dB}$ 截止频率为 $f_{-3\text{dB}}$ 时，一阶低通滤波器的等效噪声带宽为 $\text{ENBW} = \frac{\pi}{2} f_{-3\text{dB}}$（高阶陡峭滤波器近似 $\approx 1.05\text{–}1.15\, f_{-3\text{dB}}$），输出瞬时角速度 $1\sigma$ 抖动为：

    $$\omega_{\text{rms}} = n_\omega \sqrt{\text{ENBW}}$$

2. **Allan 方差（Allan Variance）分解模型**：
    在恒温隔振台上以采样率 $f_s$ 连续静置采集数小时原始角速度序列，将其划分为簇时长 $\tau = m / f_s$ 的相邻块并求各块均值 $\bar{\Omega}_k(\tau)$，IEEE Std 952 定义的 Allan 方差为相邻簇均值差平方期望的一半[1][2]：

    $$\sigma_A^2(\tau) = \frac{1}{2} \mathbb{E}\!\left[\left(\bar{\Omega}_{k+1}(\tau) - \bar{\Omega}_k(\tau)\right)^2\right] = \frac{3 Q_z^2}{\tau^2} + \frac{N^2}{\tau} + \left(\frac{B}{0.6643}\right)^2 + \frac{K^2 \tau}{3} + \frac{R^2 \tau^2}{2}$$

    在双对数图 $\log_{10}\sigma_A(\tau)$–$\log_{10}\tau$ 上，不同时间尺度的随机过程呈现特征斜率：

| Allan 曲线斜率 | 随机误差项与符号 | 物理机制 | 图上读参规则与对姿态积分的影响 |
|----------------|------------------|----------|--------------------------------|
| $-1$ | 量化噪声 ($Q_z$) | 数字寄存器截断舍入 | 现代 16/20-bit OSR 输出下极小 |
| $-1/2$ | **角度随机游走 (ARW, $N$)** | 热机械与前端宽带白噪声 | 取 $\tau = 1\,\text{s}$ 处纵坐标（单位转 $^\circ/\sqrt{\text{h}}$ 乘 $60$）；积分角度标准差按 **$\sigma_\theta(t) = N\sqrt{t}$** 扩散 |
| $0$（碗底谷值） | **零偏不稳定性 (BI, $B$)** | $1/f$ 闪烁噪声与电荷捕获起伏 | 曲线最低点 $\sigma_{A,\min} = 0.6643\, B$（即 $B \approx 1.505\,\sigma_{A,\min}$）；**决定单次静态平均校准的理论精度天花板**！ |
| $+1/2$ | **速率随机游走 (RRW, $K$)** | 低频慢随机游走（白噪声积分驱动零偏） | $\tau$ 超过谷底时间 $\tau_{\min}$ 后继续加长静态平均窗，零偏估计误差反而变大！ |
| $+1$ | 速率斜坡 ($R$) | 芯片上电自发热升温或环境单向温变 | 确定性趋势污染，做随机 Allan 分析前必须先待热平衡或剥离温漂 |

   注意单边白噪声密度 $n_\omega$（单位：$^\circ/\text{s}/\sqrt{\text{Hz}}$）与工程惯导参数 ARW $N$（单位：$^\circ/\sqrt{\text{h}}$）的严格换算关系：时长 $\tau$ 矩形均值窗的等效噪声带宽为 $\text{ENBW}_{\text{box}} = \frac{1}{2\tau}\,\text{Hz}$，故 $\sigma_A(\tau) = \frac{n_\omega}{\sqrt{2\tau}}$；令 $\tau = 1\,\text{s}$ 并折算至 $1\,\text{h} = 3600\,\text{s}$：

$$N\;[{}^\circ/\sqrt{\text{h}}] = 60 \cdot \sigma_A(1\,\text{s}) = \frac{60}{\sqrt{2}}\, n_\omega\;[{}^\circ/\text{s}/\sqrt{\text{Hz}}] \approx 42.426\, n_\omega$$

   （核验实例：ADI 战术级 IMU ADIS16470 数据手册标称噪声密度 $n_\omega = 0.008\,^\circ/\text{s}/\sqrt{\text{Hz}}$，代入上式得 $N = 42.426 \times 0.008 = 0.339\,^\circ/\sqrt{\text{h}}$，与手册标称的 $\text{ARW} = 0.34\,^\circ/\sqrt{\text{h}}$ 完全吻合[5]！）

### 2.2 十分钟航向误差三维账本不跳步手算（以 Bosch BMI270 与 TDK ICM-42688-P 对照）

设仓储巡检机器人需依靠 $Z$ 轴陀螺仪维持航向 $T = 10\,\text{min} = 600\,\text{s} = \frac{1}{6}\,\text{h}$，片内一阶抗混叠滤波 $f_{-3\text{dB}} = 40\,\text{Hz}$，运行期间因电机散热导致 IMU 芯片升温 $\Delta T = +5.0^\circ\text{C}$。下面逐项手算 **Bosch BMI270**（$n_\omega = 0.014\,^\circ/\text{s}/\sqrt{\text{Hz}}$，零偏不稳定性 $B \approx 2.5\,^\circ/\text{h}$，未做单机温箱补偿时的零偏温漂系数 $\text{TCO} \approx 0.006\,^\circ/\text{s}/^\circ\text{C}$）的误差贡献[3][4]：

1. **$40\,\text{Hz}$ 一阶滤波下的瞬时角速度 RMS 噪声**：

    $$\text{ENBW} = \frac{\pi}{2} \times 40\,\text{Hz} = 62.83\,\text{Hz} \implies \omega_{\text{rms}} = 0.014 \times \sqrt{62.83} = \mathbf{0.111\,^\circ/\text{s}}$$

    （若换用 ICM-42688-P，$n_\omega = 0.0028\,^\circ/\text{s}/\sqrt{\text{Hz}}$，同带宽下 $\omega_{\text{rms}}$ 降至 **$0.0222\,^\circ/\text{s}$**。）

2. **白噪声积分产生的角度随机游走扩散（$1\sigma$）**：

    $$N_{\text{BMI270}} = 42.426 \times 0.014 = 0.594\,^\circ/\sqrt{\text{h}} \implies \sigma_{\theta,\text{ARW}}(10\,\text{min}) = 0.594 \times \sqrt{\frac{1}{6}\,\text{h}} = \mathbf{0.242^\circ}$$

    （ICM-42688-P 的 $N = 42.426 \times 0.0028 = 0.119\,^\circ/\sqrt{\text{h}}$，$10\,\text{min}$ 白噪声随机游走仅 **$0.049^\circ$**。）

3. **$1/f$ 零偏不稳定性造成的不可消除底限漂移（量级估算）**：

    $$\Delta\theta_{\text{BI}}(10\,\text{min}) \approx B \cdot T = 2.5\,^\circ/\text{h} \times \frac{1}{6}\,\text{h} = \mathbf{0.417^\circ}$$

4. **未补偿 $+5.0^\circ\text{C}$ 温升引起的确定性温漂积分误差**：

    $$\delta b_T = 0.006\,\frac{^\circ/\text{s}}{^\circ\text{C}} \times 5.0^\circ\text{C} = 0.030\,^\circ/\text{s} \implies \Delta\theta_{\text{temp}}(600\,\text{s}) = 0.030 \times 600 = \mathbf{18.0^\circ}!!$$

**手算洞察**：在真实变温物联网现场，**未补偿的温度漂移（$18.0^\circ$）比芯片白噪声 ARW（$0.24^\circ$）和 $1/f$ 零偏不稳定性（$0.42^\circ$）整整大出 $40\text{–}70$ 倍**！跳过温度补偿与停驻期在线重捕获而空谈高阶滤波，完全是本末倒置。

---

## 3. 物联网可落地的三级零偏补偿架构与嵌入式 C 实现

```text
原始角速度 ω_raw, 片上温度 T, 三轴加速度 a
   │
   ├──> [第 1 级: 片上温度多项式 + 热梯度前馈扣除] ──> b_temp(T, dT/dt) = c0 + c1·ΔT + c2·ΔT² + c_g·(dT/dt)
   │
   ├──> [第 2 级: 多判据严苛静止检测器 (ZUPT Gate)] ──> 同时核验加速度方差、陀螺幅值与滑动窗能量防“缓弯误判”
   │
   └──> [第 3 级: 一阶高斯-马尔可夫在线零偏跟踪器]  ──> 静止确认窗内用卡尔曼/指数平滑更新残余慢漂 δb_gm(t)
```

### 3.1 为什么必须用一阶高斯-马尔可夫模型 + 严苛静止门控？

残余零偏慢漂 $\delta b(t)$ 在状态估计中建模为相关时间 $\tau_c$（由 Allan 曲线谷底右侧拟合，MEMS 典型取 $100\text{–}1000\,\text{s}$）、驱动方差 $\sigma_{\text{gm}}^2$ 的**一阶高斯-马尔可夫过程**：$\dot{\delta b} = -\frac{1}{\tau_c}\delta b + w_b$。
最危险的工程故障是**静止检测误判（False Static Lock）**：当机器人以 $0.3^\circ/\text{s}$ 极慢角速度匀速转弯，或云台缓慢跟拍时，加速度模长依然等于 $1.000\,g$！若仅凭 $\lvert \lVert\mathbf{a}\rVert - 1\,g \rvert < \epsilon$ 或高阈值角速度门限就判定为静止，零偏滤波器会在 $5$ 秒内把真实的 $0.3^\circ/\text{s}$ 转向角速度当成“零偏”学进去并扣掉，导致转弯结束后出现反向虚假旋转！

下面给出同时具备**片上二阶温补 + 热变率前馈 + 双传感器联合方差确认缓冲区（Confirm Ring Buffer，延迟确认只采真静止段）**的嵌入式 C 代码：

```c
/**
 * MEMS 陀螺仪三级零偏补偿模块 (二阶温补 + 温度梯度项 + 防缓转误判延迟确认卡尔曼零偏更新)
 * 物理单位: 角速度为 rad/s, 加速度为 g, 温度为 °C
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

#define CONFIRM_WIN       64U        /* 100 Hz 采样下连续 0.64s 通过静默检验才放行零偏学习 */
#define ACC_VAR_TH_G2     4.0e-6f    /* 三轴加速度合成方差阈值 (~2.0 mg RMS, 过滤电机微振与迈步) */
#define GYRO_MAX_TH_RAD   0.0060f    /* 温补后残余角速度门限 (~0.34 °/s, 防止缓速转弯被学进零偏) */
#define GYRO_VAR_TH_RAD2  1.5e-6f    /* 三轴角速度合成方差阈值 (~0.07 °/s RMS) */

typedef struct {
    /* Level 1: 出厂/温箱标定的单轴温度多项式 c0 + c1*(T-25) + c2*(T-25)^2 + cg*(dT/dt) */
    float c0[3], c1[3], c2[3], cg[3];

    /* Level 3: 在线高斯-马尔可夫残余零偏状态与单轴误差方差 P_b */
    float delta_bias[3];
    float p_var[3];
    float tau_corr_s;       /* 相关时间 tau_c (例如 300.0f s) */
    float q_rw_rad2_s3;     /* 速率随机游走驱动谱密度 K^2 */
    float r_meas_rad2;      /* 单点角速度测量白噪声方差 */

    /* 温度微分与环形滑动统计窗 */
    float prev_temp_c;
    bool  temp_inited;
    float gyro_hist[CONFIRM_WIN][3];
    float acc_hist[CONFIRM_WIN][3];
    uint32_t wr_idx;
    uint32_t filled;
} gyro_comp_t;

/* 单步输入原始数据，输出补偿后的纯净三轴角速度 out_omega_rad_s[3] */
bool gyro_compensate_step(gyro_comp_t *st,
                          const float raw_gyro[3],
                          const float raw_acc[3],
                          float die_temp_c,
                          float dt_s,
                          float out_omega[3]) {
    /* 1. 计算片上温度低通微分 dT/dt，执行第 1 级温度多项式与热滞后梯度扣除 */
    float dtemp_dt = 0.0f;
    if (!st->temp_inited) {
        st->prev_temp_c = die_temp_c;
        st->temp_inited = true;
    } else if (dt_s > 1.0e-5f) {
        dtemp_dt = (die_temp_c - st->prev_temp_c) / dt_s;
        st->prev_temp_c += 0.1f * (die_temp_c - st->prev_temp_c); /* 平滑抑制温度 LSB 跳变噪声 */
    }

    float dt_25 = die_temp_c - 25.0f;
    float w_tcomp[3];
    for (int i = 0; i < 3; i++) {
        float b_temp = st->c0[i] + st->c1[i] * dt_25 + st->c2[i] * dt_25 * dt_25 + st->cg[i] * dtemp_dt;
        w_tcomp[i] = raw_gyro[i] - b_temp;
    }

    /* 2. 压入环形确认窗口，并推进高斯-马尔可夫零偏时间预测步 */
    float phi = expf(-dt_s / st->tau_corr_s);
    for (int i = 0; i < 3; i++) {
        st->gyro_hist[st->wr_idx][i] = w_tcomp[i];
        st->acc_hist[st->wr_idx][i]  = raw_acc[i];
        st->delta_bias[i] *= phi;
        st->p_var[i] = (phi * phi) * st->p_var[i] + st->q_rw_rad2_s3 * dt_s;
    }
    st->wr_idx = (st->wr_idx + 1U) % CONFIRM_WIN;
    if (st->filled < CONFIRM_WIN) {
        st->filled++;
    }

    /* 3. 第 2 级严苛多判据静止检测 (须填满整个 0.64s 窗口) */
    bool is_truly_static = false;
    float g_mean[3] = {0.0f, 0.0f, 0.0f};
    if (st->filled == CONFIRM_WIN) {
        float a_mean[3] = {0.0f, 0.0f, 0.0f};
        float max_abs_w = 0.0f;
        for (uint32_t k = 0; k < CONFIRM_WIN; k++) {
            for (int i = 0; i < 3; i++) {
                g_mean[i] += st->gyro_hist[k][i];
                a_mean[i] += st->acc_hist[k][i];
                float aw = fabsf(st->gyro_hist[k][i] - st->delta_bias[i]);
                if (aw > max_abs_w) max_abs_w = aw;
            }
        }
        for (int i = 0; i < 3; i++) {
            g_mean[i] /= (float)CONFIRM_WIN;
            a_mean[i] /= (float)CONFIRM_WIN;
        }
        float g_var = 0.0f, a_var = 0.0f;
        for (uint32_t k = 0; k < CONFIRM_WIN; k++) {
            for (int i = 0; i < 3; i++) {
                float dg = st->gyro_hist[k][i] - g_mean[i];
                float da = st->acc_hist[k][i]  - a_mean[i];
                g_var += dg * dg;
                a_var += da * da;
            }
        }
        g_var /= (float)(CONFIRM_WIN - 1U);
        a_var /= (float)(CONFIRM_WIN - 1U);
        float a_norm = sqrtf(a_mean[0]*a_mean[0] + a_mean[1]*a_mean[1] + a_mean[2]*a_mean[2]);

        is_truly_static = (max_abs_w < GYRO_MAX_TH_RAD) &&
                          (g_var < GYRO_VAR_TH_RAD2) &&
                          (a_var < ACC_VAR_TH_G2) &&
                          (fabsf(a_norm - 1.0f) < 0.02f);
    }

    /* 4. 第 3 级标量卡尔曼零偏观测更新: 仅当整个确认窗均静止时，以窗口均值作为观测 z = w_tcomp */
    if (is_truly_static) {
        float r_win = st->r_meas_rad2 / (float)CONFIRM_WIN;
        for (int i = 0; i < 3; i++) {
            float innovation = g_mean[i] - st->delta_bias[i];
            float k_gain = st->p_var[i] / (st->p_var[i] + r_win);
            st->delta_bias[i] += k_gain * innovation;
            st->p_var[i] *= (1.0f - k_gain);
        }
        /* 更新后清空确认窗计数，避免相邻样本高度重叠导致协方差过快假收敛 */
        st->filled = 0U;
    }

    for (int i = 0; i < 3; i++) {
        out_omega[i] = w_tcomp[i] - st->delta_bias[i];
    }
    return is_truly_static;
}
```

---

## 4. 真实失效边界与工程避坑

1. **冷启动自发热升降温迟滞回环（Thermal Hysteresis Loop）**：仅按静态恒温箱阶梯测出的 $b(T) = c_0 + c_1 \Delta T + c_2 \Delta T^2$ 查表，在现场刚上电的头 $3\text{–}5$ 分钟或大功率射频模块发射瞬间仍会出现明显残差——因为 IMU 内部温度传感器制作在 CMOS ASIC 硅片上，与真空键合腔内悬空的 MEMS 硅音叉之间存在数秒至数十秒的热阻迟滞，升温曲线与降温曲线并不重合而张开成一个迟滞环！因此高精度型号必须像上节代码那样引入**温度时间变化率项 $c_g \frac{dT}{dt}$**，并在硬件布板时让 IMU 远离功率电感、PA 功放和散热过孔不对称热源[6]。
2. **开机非静止（Moving Initialization）灾难**：大量开源飞控与手环固件默认在 `setup()` 里无条件阻塞读取前 $500$ 个点求平均当作常值零偏——只要用户拿在手里按电源键开机，或机器人在电梯/船舶甲板上重启，前 $1$ 秒的手抖角速度（可达 $5^\circ/\text{s}\text{–}20^\circ/\text{s}$）就被硬写成常值零偏，随后设备一放平就开始以每秒十几度疯狂自旋！量产固件**必须把上电初值设为 Flash 中保存的上次静态收敛零偏（配合当前温度 LUT）**，仅在后台连续通过第 3.1 节严苛方差门检后才允许更新零偏状态。
3. **航向轴（Yaw）在水平融合中的可观性盲区**：当仅融合三轴加速度计与三轴陀螺仪做 6 轴 EKF 时，铅垂重力矢量 $\mathbf{g}$ 与绕铅垂轴的航向旋转（Yaw）平行——**重力观测对铅垂轴陀螺零偏 $b_z$ 的雅可比灵敏度严格为零（完全不可观）**！在载体持续运动期间，6 轴 EKF 只能在线收敛水平横滚/俯仰轴零偏 $b_x, b_y$，而 $b_z$ 只有在停驻触发 ZUPT（$\boldsymbol{\omega} = \mathbf{0}$）或引入双天线 GNSS 航向、轮式差速里程计（轮速差为零约束）、视觉特征点跟踪（VIO）时才具备可观性[7]。

---

## 参考文献

[1] IEEE Std 952-1997 (R2008) & IEEE Std 1431-2004, *IEEE Standard Specification Format Guide and Test Procedure for Single-Axis Interferometric Fiber Optic Gyros / Coriolis Vibratory Gyros*, IEEE Aerospace and Electronic Systems Society.
[2] N. El-Sheimy, H. Hou, and X. Niu, "Analysis and Modeling of Inertial Sensors Using Allan Variance," *IEEE Transactions on Instrumentation and Measurement*, vol. 57, no. 1, pp. 140–149, Jan. 2008.
[3] Bosch Sensortec, "BMI270: Small, Low Power Inertial Measurement Unit," Datasheet BST-BMI270-DS000, Rev. 1.5, 2023.
[4] TDK InvenSense, "ICM-42688-P: High Precision 6-Axis MEMS MotionTracking Device," Datasheet DS-000347, Rev. 1.7, 2023.
[5] Analog Devices, "ADIS16470: Wide Dynamic Range, Miniature MEMS IMU," Datasheet, Rev. C, 2021.
[6] R. Antonello and R. Oboe, "MEMS Gyroscopes for Consumers and Industrial Applications," in *Microsensors*, InTech, 2011, ch. 13.
[7] P. D. Groves, *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*, 2nd ed., Norwood, MA: Artech House, 2013.
