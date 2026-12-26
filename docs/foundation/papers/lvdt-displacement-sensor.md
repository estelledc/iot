---
schema_version: '1.0'
id: lvdt-displacement-sensor
title: LVDT差动变压器位移传感器原理与应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - bridge-circuit-sensor-excitation
tags:
  - LVDT
  - 位移传感器
  - 差动变压器
  - 解调
  - 工业测量
  - 励磁
---
# LVDT差动变压器位移传感器原理与应用

在液压伺服油缸阀芯定位（$350\,\text{bar}$ 油压浸泡）、汽轮机热膨胀监测（$200^\circ\text{C}$ 持续高温）及核反应堆控制棒行程检测场景中，接触式导电塑料电位计在高频微幅颤振（Dither）下数周内就会磨穿碳膜，光电光栅编码器无法耐受油污遮挡与电离辐射退化，电容式位移计则会被液压油介电常数随温度/含水率的变化直接干扰。线性可变差动变压器（Linear Variable Differential Transformer, LVDT）传感头仅由绕制在陶瓷/PEEK 骨架上的无源铜/镍线圈与非接触滑动坡莫合金铁芯组成，内部不含任何半导体结，在极端温压与辐射环境中可同时提供无摩擦无限理论分辨率与优于 $\pm 0.1\%\text{–}0.25\%\,\text{FS}$ 的绝对位置重复性[1][3]。

---

## 1. 差动互感电磁模型与相位特性

### 1.1 轴向三线圈磁路结构

LVDT 沿非导磁不锈钢外壳（304/316L）轴线同轴布置一个中心初级励磁线圈 $P$ 与两个对称分布、匝数相等（$N_{s1} = N_{s2}$）的次级拾取线圈 $S_1, S_2$；高磁导率镍铁坡莫合金（Permalloy）铁芯悬空穿过骨架内孔，与内壁保持 $0.2\text{–}0.5\,\text{mm}$ 径向环形气隙，无任何机械接触摩擦（激励拓扑可对照 [电桥电路与传感器激励](bridge-circuit-sensor-excitation.md) 中的交流载波激励思想）：

```text
          次级 S1 (Ns 匝)      初级 P (Np 匝, 交流励磁)     次级 S2 (Ns 匝)
        ┌─────────────────┐   ┌───────────────────────┐   ┌─────────────────┐
   VA ──┤ ░░░░░░░░░░░░░░░ │   │ ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓ │   │ ░░░░░░░░░░░░░░░ ├── VB
        └────────┬────────┘   └───────────────────────┘   └────────┬────────┘
                 └──────────(同名端反向串联连接)─────────────────────┘
                    ┌───────────────────────────────────┐
                    │ █████████ 可动坡莫合金铁芯 ████████ │  <── 轴向位移 x ──>
                    └───────────────────────────────────┘
```

### 1.2 差动调幅方程与过零反相机理

向初级线圈施加角频率 $\omega_e = 2\pi f_e$（典型 $f_e = 1\text{–}10\,\text{kHz}$）、有效值为 $V_{\text{exc,rms}}$ 的正弦交流电压，设初级稳态励磁电流为 $i_p(t) = \sqrt{2} I_p \sin(\omega_e t)$。在中心零位附近的线性行程区 $x \in [-x_{\max}, +x_{\max}]$ 内，初级与两个次级之间的互感系数随铁芯位移 $x$ 呈线性互补变化：

$$M_1(x) = M_0 + k_m x, \qquad M_2(x) = M_0 - k_m x$$

两个次级线圈的感应电动势分别为 $e_1(t) = -M_1(x)\frac{di_p}{dt}$ 与 $e_2(t) = -M_2(x)\frac{di_p}{dt}$。当 $S_1$ 与 $S_2$ **反向串联**（四线制差动输出 $v_{\text{diff}} = e_1 - e_2$）时，共模互感项 $M_0$ 精确相消：

$$v_{\text{diff}}(t) = e_1(t) - e_2(t) = -2\sqrt{2} \omega_e k_m I_p \cdot x \cdot \cos(\omega_e t + \phi_0)$$

用传感器标称比例灵敏度 $S$（单位：$\text{mV/V/mm}$，即每伏有效值励磁电压、每毫米位移产生的次级差动有效值毫伏数）改写，次级输出是一个**抑制载波的双边带调幅（DSB-SC）信号**：

$$V_{\text{diff,rms}}(x) = S \cdot V_{\text{exc,rms}} \cdot \lvert x \rvert, \qquad \phi_{\text{out}} = \begin{cases} \phi_0, & x > 0 \\ \phi_0 + \pi, & x < 0 \end{cases}$$

这一物理特征直接决定了后级调理电路架构：**严禁使用简单二极管包络检波或普通全波精密整流**。原因有二：一是单靠幅值 $\lvert x \rvert$ 无法区分铁芯偏向 $+x$ 还是 $-x$（在 $x=0$ 处曲线折叠成 V 字形）；二是机械零位附近信号处于毫伏级，普通整流器存在死区且会将零位残余正交噪声全部整流成虚假正偏置。

---

## 2. 相敏检波（PSD）同步解调与比值消漂移手算

### 2.1 相敏检波数学推导与长线相移误差手算

**同步相敏检波（Phase-Sensitive Detection, PSD）**利用与初级励磁同频、相位对齐的参考单位方波 $r(t) = \text{sgn}[\cos(\omega_e t + \phi_{\text{ref}})]$（傅里叶基波分量为 $\frac{4}{\pi}\cos(\omega_e t + \phi_{\text{ref}})$）对差动输出 $v_{\text{diff}}(t)$ 做同步开关乘法，再经低通滤波器（LPF）滤除 $2f_e$ 及高次谐波。设次级信号相对于参考方波的残余相位差为 $\Delta\phi = \phi_0 - \phi_{\text{ref}}$，LPF 输出的双极性直流电压为：

$$V_{\text{DC}}(x) = \frac{1}{T_e}\int_0^{T_e} \sqrt{2}\, V_{\text{diff,rms}}(x) \cdot \text{sgn}(x) \cos(\omega_e t + \phi_0) \cdot r(t)\,dt = \frac{2\sqrt{2}}{\pi} S \cdot V_{\text{exc,rms}} \cdot x \cdot \cos(\Delta\phi)$$

式中系数 $\frac{2\sqrt{2}}{\pi} \approx 0.90032$。

**端到端手算算例（含长电缆相移误差定量评估）**：
设工业液压缸配套 LVDT 量程为 $\pm 10.0\,\text{mm}$，灵敏度 $S = 40.0\,\text{mV/V/mm}$，初级励磁有效值 $V_{\text{exc,rms}} = 3.00\,\text{V}_{\text{rms}}$（$f_e = 5.0\,\text{kHz}$），当前铁芯偏向 S2 侧 $x = -2.50\,\text{mm}$：

1. **次级差动交流有效值与峰值**：

    $$V_{\text{diff,rms}} = 40.0\,\frac{\text{mV}}{\text{V}\cdot\text{mm}} \times 3.00\,\text{V}_{\text{rms}} \times \lvert -2.50\,\text{mm} \rvert = 300.0\,\text{mV}_{\text{rms}}$$

    对应正弦峰值 $V_{\text{pk}} = 300.0 \times \sqrt{2} = 424.26\,\text{mV}$，且相位相对正行程翻转 $180^\circ$。
2. **相位完全对齐时的理想 PSD 直流输出（$\Delta\phi = 0^\circ$）**：

    $$V_{\text{DC,ideal}} = 0.90032 \times (-300.0\,\text{mV}) \times \cos(0^\circ) = -270.10\,\text{mV}$$

3. **50 米屏蔽电缆与温变引发的相移误差**：若现场传感头通过 $50\,\text{m}$ 电缆（分布电容 $120\,\text{pF/m}$，总容抗并联在次级电感上）接入控制柜，且铁芯涡流与铜阻随温度变化导致未补偿相位滞后 $\Delta\phi = 15.0^\circ$，同时传感器存在正交残余零位电压（Quadrature Null Voltage，相位与有用信号正交 $90^\circ$）$V_{q,\text{rms}} = 8.0\,\text{mV}_{\text{rms}}$：
    - **有用信号增益衰减**：$\cos(15.0^\circ) = 0.96593$，输出变为 $-260.90\,\text{mV}$，直接产生 **$-3.41\%$ 的满量程增益误差**（远超传感器自身 $\pm 0.2\%$ 线性度！）；
    - **正交零位泄漏为直流偏置**：理想 $\Delta\phi = 0^\circ$ 时正交分量乘积积分为 $\cos(90^\circ) = 0$，被 PSD 完全抑制；当 $\Delta\phi = 15.0^\circ$ 时，正交零位电压泄漏出直流失调 $V_{\text{DC,null}} = 0.90032 \times 8.0\,\text{mV} \times \sin(15.0^\circ) = +1.86\,\text{mV}$（等效零点漂移 $+17.2\,\mu\text{m}$）。

### 2.2 五线/六线制比值解调（Ratiometric $(A-B)/(A+B)$）

为彻底消除励磁幅值波动、初级铜阻温漂与初级到次级的共模相移，五线/六线制 LVDT 将两个次级线圈 $e_1, e_2$ 独立引出至调理芯片（如 ADI AD598 或 TI PGA970）[2][3]：

$$\frac{V_1 - V_2}{V_1 + V_2} = \frac{(M_0 + k_m x) - (M_0 - k_m x)}{(M_0 + k_m x) + (M_0 - k_m x)} = \frac{k_m}{M_0} x$$

前提条件是所选 LVDT 满足“全行程内次级和电压 $V_1 + V_2$ 近似恒定”。比值运算将励磁电压 $V_{\text{exc}}$、频率波动和温度引起的共模耦合变化在分子与分母中同步约除，省去了精密相位补偿网络。

| 调理芯片 / 方案 | 架构原理 | 供电范围 | 励磁频率范围 | 适用接线与输出接口 |
|-----------------|----------|----------|--------------|--------------------|
| ADI AD598 | 模拟比值 $(A-B)/(A+B)$ 同步整流 | $13\text{–}36\,\text{V}$ 或 $\pm 15\,\text{V}$ | $20\,\text{Hz}\text{–}20\,\text{kHz}$ | 5/6 线制，模拟电压输出（要求 $V_1+V_2$ 恒定） |
| ADI AD698 | 双通道同步 PSD 相敏检波 + 除法器 | $13\text{–}36\,\text{V}$ 或 $\pm 15\,\text{V}$ | $20\,\text{Hz}\text{–}20\,\text{kHz}$ | 兼容 **4 线差动半桥/LVDT**（以 $V_{\text{exc}}$ 为分母基准） |
| TI PGA970 | 片上波形发生 DAC + 3 路 24-bit $\Sigma\Delta$ ADC + Cortex-M0 数字解调 | $3.3\,\text{V} / 5\,\text{V}$ 逻辑 + 高压驱动 | $50\,\text{Hz}\text{–}25\,\text{kHz}$ | 4/5/6 线通用，支持数字相位自动追踪、SPI/OWI/4–20 mA 输出 |

---

## 3. 数字正交 I/Q 同步解调固件实现（自动消除电缆相移）

在基于 MCU（如 STM32G4 / TI C2000）的现代数字调理节点中，若仅用过零比较器单路硬乘符号函数，依然受困于上节算出的 $\cos(\Delta\phi)$ 电缆相移衰减。工程最佳实践是让 DAC 与双通道 ADC 共享同一硬件定时器时钟，同时解算**同相分量 $I$** 与**正交分量 $Q$**：在安装标定阶段测出系统固有相移角 $\hat{\phi}_0 = \text{atan2}(Q_{\text{cal}}, I_{\text{cal}})$，运行期将复数矢量旋转 $-\hat{\phi}_0$ 投影到实轴，即可既保留正负位移极性，又完全消除电缆相移引起的增益跌落：

```c
/**
 * LVDT 数字 I/Q 同步相敏解调 (消除长电缆固定相移与励磁幅度漂移)
 * 硬件: 定时器触发 DAC 输出 5 kHz 正弦励磁，双同步 ADC 以 fs = 50 kHz (每周期 N=10 点)
 *       同步采集 CH1 = 次级差动电压 v_diff, CH2 = 初级励磁分压监测 v_exc
 */
#include <math.h>
#include <stdint.h>

#define PTS_PER_CYCLE   10U
#define INTEG_CYCLES    5U                              /* 5 个周期 = 1 ms 解调帧 (1 kHz 更新率) */
#define TOTAL_SAMPLES   (PTS_PER_CYCLE * INTEG_CYCLES)  /* 50 点整周期相干积分窗 */
#define TWO_PI          6.283185307179586f

typedef struct {
    float sensitivity_v_per_v_mm;  /* S: 例如 40 mV/V/mm 填 0.040f */
    float exc_divider_gain;        /* 初级监测分压比 G_exc */
    float phase_offset_rad;        /* 标定得到的次级相对初级的相移角 phi_0 (rad) */
    float zero_mech_mm;            /* 机械安装零偏 (mm) */
} lvdt_iq_cfg_t;

typedef struct {
    float displacement_mm;         /* 带正负方向的精确位移 (mm) */
    float quadrature_null_mv;      /* 残余正交分量 (mV_rms)，用于监测铁芯温升或线圈匝间短路 */
    float exc_rms_v;               /* 实时监测的初级励磁有效值 (V_rms) */
} lvdt_iq_result_t;

lvdt_iq_result_t lvdt_demodulate_iq(const float *v_diff_buf,
                                    const float *v_exc_buf,
                                    const lvdt_iq_cfg_t *cfg) {
    double diff_i = 0.0, diff_q = 0.0;
    double exc_i  = 0.0, exc_q  = 0.0;

    /* 1. 整周期离散傅里叶基波相干投影 (天然滤除直流偏置与全部高次谐波) */
    for (uint32_t n = 0; n < TOTAL_SAMPLES; n++) {
        float theta = TWO_PI * (float)(n % PTS_PER_CYCLE) / (float)PTS_PER_CYCLE;
        float c = cosf(theta);
        float s = sinf(theta);
        diff_i += (double)v_diff_buf[n] * (double)c;
        diff_q += (double)v_diff_buf[n] * (double)s;
        exc_i  += (double)v_exc_buf[n]  * (double)c;
        exc_q  += (double)v_exc_buf[n]  * (double)s;
    }

    /* 归一化得到基波有效值矢量 (正弦信号均方根系数 = sqrt(2)/N) */
    const float scale_rms = 1.41421356f / (float)TOTAL_SAMPLES;
    float d_i = (float)diff_i * scale_rms;
    float d_q = (float)diff_q * scale_rms;
    float e_i = (float)exc_i  * scale_rms / cfg->exc_divider_gain;
    float e_q = (float)exc_q  * scale_rms / cfg->exc_divider_gain;

    /* 2. 计算励磁瞬时有效值与瞬时参考相位角 */
    float exc_rms = sqrtf(e_i * e_i + e_q * e_q);
    float phi_exc = atan2f(e_q, e_i);
    float phi_ref = phi_exc + cfg->phase_offset_rad;

    /* 3. 将次级基波矢量投影到对齐轴 (同相有功位移) 与正交轴 (无功零位残余) */
    float cos_ref = cosf(phi_ref);
    float sin_ref = sinf(phi_ref);
    float v_in_phase   =  d_i * cos_ref + d_q * sin_ref;  /* 带符号 V_diff,rms */
    float v_quadrature = -d_i * sin_ref + d_q * cos_ref;  /* 90° 正交残余噪声 */

    lvdt_iq_result_t out;
    out.exc_rms_v = exc_rms;
    out.quadrature_null_mv = v_quadrature * 1000.0f;
    out.displacement_mm = (v_in_phase / (cfg->sensitivity_v_per_v_mm * exc_rms)) - cfg->zero_mech_mm;
    return out;
}
```

---

## 4. 真实失效边界与工程避坑

1. **动态带宽受励磁载波频率的硬上限约束**：作为调幅载波系统，根据奈奎斯特与包络解调边带分离准则，解调低通滤波器的截止频率至多只能取励磁频率的 $1/10$（$f_{-3\text{dB}} \le 0.1 f_e$），否则 $2f_e$ 纹波会混入位移读数导致伺服阀门抖振。当 $f_e = 2.5\,\text{kHz}$ 时，系统最高动态测量带宽仅为 $250\,\text{Hz}$；若机械冲击或往复振动频率超过 $500\,\text{Hz}$，即便提高采样率也无法还原波形，必须换用支持 $10\text{–}20\,\text{kHz}$ 高频励磁的低电感 LVDT 或改用磁栅/激光干涉传感器[4]。
2. **零位残余电压（Null Voltage）中的三次谐波饱和**：在 $x = 0$ 处，LVDT 次级输出并非绝对为零，而是残留满量程 $0.1\%\text{–}0.5\%$ 的零位电压，由两部分组成：一是两侧线圈分布电容与铁芯涡流不对称引起的基波 $90^\circ$ 正交分量，二是坡莫合金铁芯 $B\text{-}H$ 磁化非线性产生的 **$3f_e$ 三次谐波分量**。若想在零位附近放大 $100$ 倍做纳米级微位移测量，前级模拟运放如果不在载波频率做带通滤波，极易被未抵消的三次谐波提前顶到电源轨饱和，导致后级相敏检波彻底失真[1][5]。
3. **铁芯导杆侧向力与金属安装夹具涡流失真**：非回弹式（Unguided）LVDT 依靠被测件带动导杆悬空穿行，若安装同轴度偏差超过气隙余量导致铁芯擦碰骨架内壁，不仅丧失“无摩擦”特性，还会引发阶跃跳数。此外，在传感器外壳端部或非屏蔽区使用大块铝/碳钢抱箍紧固时，交变漏磁会在金属夹具内感生不对称涡流，直接扭曲一侧次级互感 $M_1(x)$，造成零点大幅偏移与行程两端非线性度超标（紧固夹具须采用非导磁绝缘工程塑料或远离线圈有效区）[4]。

---

## 参考文献

[1] Analog Devices, "AD698: Universal LVDT Signal Conditioner," Datasheet, Rev. C, 2017.
[2] Analog Devices, "AD598: LVDT Signal Conditioner," Datasheet, Rev. D, 2015.
[3] Texas Instruments, "PGA970: LVDT/RVDT Sensor Signal Conditioner With Embedded Cortex-M0," Datasheet SLDS212A, 2016.
[4] D. S. Nyce, *Linear Position Sensors: Theory and Application*, Hoboken, NJ: Wiley-IEEE Press, 2004.
[5] J. Fraden, *Handbook of Modern Sensors: Physics, Designs, and Applications*, 5th ed., Cham: Springer, 2016, ch. 6.
[6] TE Connectivity / Schaevitz Sensors, *LVDT Tutorial and Technical Reference Handbook*, Technical Note, 2019.
