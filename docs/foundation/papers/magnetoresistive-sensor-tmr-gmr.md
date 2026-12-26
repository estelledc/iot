---
schema_version: '1.0'
id: magnetoresistive-sensor-tmr-gmr
title: TMR与GMR磁阻传感器技术对比
layer: 1
content_type: comparison
difficulty: advanced
reading_time: 16
prerequisites: UNKNOWN
tags:
  - TMR
  - GMR
  - AMR
  - 磁阻
  - 自旋电子学
  - 电流传感
  - 角度传感
---
# TMR与GMR磁阻传感器技术对比

在电池供电型智能水气表、电子罗盘、无线门磁与伺服电机绝对值编码器中，传统半导体霍尔元件暴露出两个难以调和的瓶颈：一是本征磁场灵敏度低（约 $0.05\text{–}0.2\,\text{mV/V/mT}$），无法直接分辨微特斯拉（$\mu\text{T}$）级地磁场或毫安级母线弱磁场；二是霍尔板电阻仅数百欧至数千欧，连续工作需毫安级偏置电流，难以满足纽扣电池十年续航的微安级功耗预算。巨磁阻（Giant Magnetoresistance, GMR）与隧道磁阻（Tunnel Magnetoresistance, TMR）传感器利用铁磁薄膜中的自旋极化电子输运效应，在无聚磁环条件下将灵敏度推高 $1\text{–}2$ 个数量级，其中基于结晶 $\text{MgO}$ 势垒的磁性隧道结（MTJ）更将电桥阻抗提升至百千欧级，实现了微瓦级连续磁感知[1][4]。

---

## 1. 自旋相关输运机理：从 AMR、GMR 到 TMR

### 1.1 三代磁阻效应的物理本质

磁阻率定义为器件在磁化高阻态与低阻态之间的相对电阻变化率 $\Delta R / R_{\min}$。传感器领域的三代磁阻器件在量子输运机制、传递函数周期与阻抗量级上存在根本差异：

| 技术世代 | 物理机制 | 膜层核心结构 | 室温磁阻率 ($\Delta R / R_{\min}$) | 角度响应周期 | 单桥臂典型阻值 |
|----------|----------|--------------|------------------------------------|--------------|----------------|
| AMR（各向异性磁阻） | 坡莫合金 ($\text{Ni}_{81}\text{Fe}_{19}$) 自旋-轨道耦合 $s\text{-}d$ 散射 | 单层铁磁薄膜 | $2\%\text{–}4\%$ | $180^\circ$ ($\propto \cos^2\theta$) | $1\text{–}5\,\text{k}\Omega$ |
| GMR（巨磁阻自旋阀） | 铁磁/非磁金属界面与体内的自旋相关导电散射 | $\text{IrMn} / \text{CoFe} / \text{Cu}(2\text{–}3\,\text{nm}) / \text{NiFe}$ | $8\%\text{–}20\%$（多层膜可达 $50\%$） | $360^\circ$ ($\propto \cos\theta$) | $0.5\text{–}5\,\text{k}\Omega$ |
| TMR（隧道磁阻 MTJ） | 量子力学自旋守恒隧穿与 $\Delta_1$ 波函数对称性过滤 | $\text{IrMn} / \text{CoFeB} / \text{MgO}(1\,\text{nm}) / \text{CoFeB}$ | $100\%\text{–}600\%$ | $360^\circ$ ($\propto \cos\theta$) | $20\,\text{k}\Omega\text{–}1\,\text{M}\Omega$ |

需要注意角度周期的关键物理区别：AMR 没有参考钉扎层，电阻仅取决于电流向量与自由磁化向量的夹角平方（$\rho(\theta) = \rho_\perp + \Delta\rho \cos^2\theta = \bar{\rho} + \frac{\Delta\rho}{2}\cos 2\theta$），旋转一周输出两个正弦周期，因此**只能无模糊测量 $0^\circ\text{–}180^\circ$**。而 GMR 自旋阀与 TMR 磁性隧道结均引入了由反铁磁层（如 $\text{IrMn}$ 或 $\text{PtMn}$）通过交换偏置锁死磁化方向的**钉扎参考层（Pinned Layer）**，电导直接取决于自由层与钉扎层磁化矢量的夹角余弦 $\cos\theta$，从而原生支持 **$0^\circ\text{–}360^\circ$ 全圆周绝对角度解算**[6][7]。

### 1.2 磁性隧道结（MTJ）与隧穿磁阻率公式

```text
[GMR 自旋阀 (CIP 面内电流构型)]                 [TMR 磁性隧道结 (CPP 垂直隧穿构型)]
┌────────────────────────────────┐              ┌────────────────────────────────┐ ← 顶电极
│ 自由铁磁层 NiFe / CoFe (旋转)   │ ── 电流 ──> │ 自由铁磁层 CoFeB (随外场旋转)   │   │
├────────────────────────────────┤              ├────────────────────────────────┤   │ 隧穿电流 I
│ 非磁金属间隔层 Cu (2.0–3.0 nm)  │ ── 散射 ──> │ 单晶绝缘势垒 MgO (0.8–1.2 nm)   │   ▼
├────────────────────────────────┤              ├────────────────────────────────┤
│ 钉扎铁磁层 CoFe (方向固定)      │              │ 合成反铁磁钉扎层 CoFeB/Ru/CoFe  │
├────────────────────────────────┤              ├────────────────────────────────┤
│ 反铁磁钉扎层 IrMn / PtMn       │              │ 反铁磁锚定层 IrMn / PtMn       │
└────────────────────────────────┘              └────────────────────────────────┘ ← 底电极
```

在 TMR 磁性隧道结中，两层铁磁电极被厚度仅 $0.8\text{–}1.2\,\text{nm}$（约 $4\text{–}6$ 个原子层）的绝缘势垒隔开，电子依靠量子隧穿穿过势垒。假定隧穿过程自旋守恒，根据 Julliere 双流模型，两侧铁磁层费米面处的自旋极化率分别为 $P_1, P_2$（$P = \frac{D_\uparrow - D_\downarrow}{D_\uparrow + D_\downarrow}$，$D_{\uparrow,\downarrow}$ 为多数与少数自旋态密度），平行磁化态电阻 $R_P$ 与反平行磁化态电阻 $R_{\text{AP}}$ 定义的隧穿磁阻率为：

$$\text{TMR} = \frac{R_{\text{AP}} - R_P}{R_P} = \frac{2 P_1 P_2}{1 - P_1 P_2}$$

当自由层磁化方向相对于钉扎层夹角为 $\theta$ 时，隧道结电导 $G(\theta) = 1/R(\theta)$ 严格满足余弦线性叠加：

$$G(\theta) = \frac{G_P + G_{\text{AP}}}{2} + \frac{G_P - G_{\text{AP}}}{2}\cos\theta$$

早期采用非晶 $\text{Al}_2\text{O}_3$ 势垒（$P \approx 0.45$）时，Julliere 公式给出的室温 $\text{TMR}$ 上限仅约 $50\%\text{–}70\%$[2]。2001 年 Butler 等人从第一性原理预言、2004 年 Yuasa 与 Parkin 团队实验证实：在退火结晶的 $\text{bcc-CoFeB}(001)/\text{MgO}(001)/\text{bcc-CoFeB}(001)$ 外延异质结中，$\text{MgO}$ 晶格充当了**波函数对称性滤波器**——慢衰减的 $\Delta_1$ 对称布洛赫态在 $\text{CoFeB}$ 费米面处呈 $100\%$ 半金属式完全自旋极化（等效 $P_{\text{eff}} > 0.85$），使室温 $\text{TMR}$ 跃升至 $200\%\text{–}600\%$[3][4][5]。

---

## 2. 电桥输出、功耗与噪声手算对比

线性弱场传感器（如电流传感或地磁检测）通过形状各向异性或硬磁偏置将自由层零场初始磁化方向偏置在与钉扎层正交（$\theta_0 = 90^\circ$）的位置，使小信号传递函数变为奇对称线性曲线（$\cos(90^\circ - \Delta\theta) = \sin\Delta\theta \approx B / B_{\text{sat}}$）。四个敏感方向相反（通过推挽磁通聚集器或反向钉扎实现）的磁阻单元构成全差分惠斯通电桥。

### 2.1 同等激励下的灵敏度与功耗账本手算

设电池供电节点电源电压 $V_{CC} = 3.0\,\text{V}$，被测弱磁场 $B = 0.50\,\text{mT}$（线性满量程 $\pm 5.0\,\text{mT}$），对比商用 GMR 自旋阀全桥与 $\text{MgO}$-TMR 全桥：

1. **GMR 自旋阀电桥**（桥路等效输入电阻 $R_{\text{GMR}} = 2.5\,\text{k}\Omega$，灵敏度 $S_{\text{GMR}} = 1.5\,\text{mV/V/mT}$，本底磁场等效噪声密度 $e_{n,\text{GMR}} = 20\,\text{nT}/\sqrt{\text{Hz}}$ @ $1\,\text{kHz}$）：
    - **静态电桥电流与功耗**：

        $$I_{\text{GMR}} = \frac{V_{CC}}{R_{\text{GMR}}} = \frac{3.0\,\text{V}}{2500\,\Omega} = 1.20\,\text{mA}, \qquad P_{\text{GMR}} = V_{CC} I_{\text{GMR}} = 3.60\,\text{mW}$$

    - **差分输出电压**：

        $$\Delta V_{\text{GMR}} = V_{CC} \cdot S_{\text{GMR}} \cdot B = 3.0 \times 1.5 \times 0.50 = 2.25\,\text{mV}$$

2. **TMR 磁性隧道结电桥**（每臂由多个 MTJ 串联构成等效桥阻 $R_{\text{TMR}} = 100\,\text{k}\Omega$，灵敏度 $S_{\text{TMR}} = 25.0\,\text{mV/V/mT}$，本底噪声密度 $e_{n,\text{TMR}} = 1.5\,\text{nT}/\sqrt{\text{Hz}}$ @ $1\,\text{kHz}$）：
    - **静态电桥电流与功耗**：

        $$I_{\text{TMR}} = \frac{3.0\,\text{V}}{100 \times 10^3\,\Omega} = 30.0\,\mu\text{A}, \qquad P_{\text{TMR}} = 3.0 \times 30.0 \times 10^{-6} = 90.0\,\mu\text{W}$$

    - **差分输出电压**：

        $$\Delta V_{\text{TMR}} = 3.0 \times 25.0 \times 0.50 = 37.5\,\text{mV}$$

**对比结论**：在相同 $0.50\,\text{mT}$ 磁场激励下，TMR 电桥的静态功耗仅为 GMR 的 **$1/40$**（$90\,\mu\text{W}$ 对 $3.60\,\text{mW}$），而原始差分输出电压高达 GMR 的 **$16.7$ 倍**（$37.5\,\text{mV}$ 对 $2.25\,\text{mV}$），可直接送入低功耗 16-bit $\Sigma\Delta$ ADC 而省去高增益前级仪表放大器。

### 2.2 GMR 与 TMR 综合工程选型矩阵

| 工程指标 | GMR 传感器（如 Infineon TLE5012B / NVE AA002） | TMR 传感器（如 TDK TAS2141 / Crocus CT220） | 物理原因与选型取舍 |
|----------|------------------------------------------------|--------------------------------------------|--------------------|
| 线性灵敏度 | $0.5\text{–}3.0\,\text{mV/V/mT}$ | $10\text{–}60\,\text{mV/V/mT}$ | $\text{MgO}$ 对称性隧穿使 $\Delta R/R$ 高一个数量级 |
| 等效磁场噪声 ($1\,\text{kHz}$) | $10\text{–}50\,\text{nT}/\sqrt{\text{Hz}}$ | $0.2\text{–}3.0\,\text{nT}/\sqrt{\text{Hz}}$ | 地磁（$25\text{–}65\,\mu\text{T}$）与弱电流检测优先选 TMR |
| 低频 $1/f$ 噪声转折频率 | $100\,\text{Hz}\text{–}1\,\text{kHz}$ | $1\,\text{kHz}\text{–}10\,\text{kHz}$ | MTJ 势垒缺陷捕获电荷引起较高 $1/f$ 闪烁噪声，DC 弱场需磁通调制 |
| 桥路静态电流 (@ $3.3\,\text{V}$) | $1\text{–}5\,\text{mA}$ | $10\text{–}60\,\mu\text{A}$ | 电池常开节点（水气表计数、门窗状态）TMR 具备决定性优势 |
| 灵敏度温度系数 (TCS) | $-0.15\%/^\circ\text{C} \sim -0.25\%/^\circ\text{C}$ | $-0.04\%/^\circ\text{C} \sim -0.10\%/^\circ\text{C}$ | 隧穿电导受声子散射影响小于金属薄膜导电散射 |
| 绝缘击穿与 ESD 鲁棒性 | **全金属导电膜，无介质击穿风险** | 单结耐压仅 $0.8\text{–}1.5\,\text{V}$，需多结串联分压 | 强静电或工业浪涌现场需关注 TMR 引脚 ESD 防护等级 |
| 角度误差（室温校准后） | $0.6^\circ\text{–}1.2^\circ$ | $0.15^\circ\text{–}0.5^\circ$ | TMR 高信号幅值显著降低后级运放失调引入的角度谐波误差 |

---

## 3. 正交双桥 $360^\circ$ 角度传感信号链与失配校准代码

### 3.1 正交双桥架构

在电机转子轴端安装径向充磁圆柱磁铁（气隙场强 $20\text{–}80\,\text{mT}$，使自由层处于饱和旋转状态，对气隙距离抖动不敏感），TMR 角度芯片（如 TDK TAS2141、Infineon TLE5501）内部集成两组钉扎方向互相正交（钉扎轴分别沿 $0^\circ$ 与 $90^\circ$）的全桥：

$$V_{\cos}(\theta) = A_c \cos\theta + O_c, \qquad V_{\sin}(\theta) = A_s \sin(\theta + \varphi) + O_s$$

若不校准两组电桥之间的零点失调 $(O_c, O_s)$、幅值不等 $(A_c \neq A_s)$ 以及正交相位误差 $\varphi$，直接做 `atan2(V_sin, V_cos)` 会在 $360^\circ$ 圆周内产生最高 $1^\circ\text{–}2.5^\circ$ 的一阶（$1\theta$）和二阶（$2\theta$）谐波角度误差[7][8]。

### 3.2 带椭圆失配补偿与矢量模长故障诊断的嵌入式 C 实现

```c
/**
 * 双全桥正交 TMR 360° 绝对角度传感器解算与功能安全诊断 (适配 TDK TAS2141 / TLE5501)
 * 输入: 12/16-bit 同步采样差分 ADC 电压 (mV)
 * 包含: 零点失调修正、增益归一化、正交度误差补偿 (Heydemann 一阶修正) 与磁铁脱落/强场饱和诊断
 */
#include <math.h>
#include <stdint.h>

#define RAD_TO_DEG  (180.0f / 3.14159265358979323846f)

typedef enum {
    TMR_DIAG_OK = 0,
    TMR_DIAG_MAG_LOSS = 1,       /* 矢量模长过小: 磁铁脱落或电桥断路 */
    TMR_DIAG_OVERFIELD_ERR = 2   /* 矢量模长异常偏大: 外部强电磁干扰或钉扎层受损 */
} tmr_diag_status_t;

typedef struct {
    float offset_sin_mv;   /* O_s: 转子匀速旋转一周 (Vsin_max + Vsin_min)/2 */
    float offset_cos_mv;   /* O_c: 转子匀速旋转一周 (Vcos_max + Vcos_min)/2 */
    float amp_sin_mv;      /* A_s: (Vsin_max - Vsin_min)/2 */
    float amp_cos_mv;      /* A_c: (Vcos_max - Vcos_min)/2 */
    float ortho_err_rad;   /* phi: SIN 与 COS 桥路正交偏差角 (rad, 理想为 0) */
} tmr_calib_t;

typedef struct {
    float mech_angle_deg;        /* 校准后的机械角度 [0.0, 360.0) */
    float norm_radius;           /* 归一化李萨如圆半径 (理想恒为 1.000) */
    tmr_diag_status_t status;    /* 硬件安全诊断码 (ISO 26262 矢量圆监控原理) */
} tmr_output_t;

tmr_output_t tmr_decode_angle(float raw_sin_mv, float raw_cos_mv, const tmr_calib_t *cal) {
    tmr_output_t res;

    /* 1. 扣除零点失调并按各自幅值归一化至 [-1, 1] 单位圆 */
    float u_cos = (raw_cos_mv - cal->offset_cos_mv) / cal->amp_cos_mv;
    float u_sin_raw = (raw_sin_mv - cal->offset_sin_mv) / cal->amp_sin_mv;

    /* 2. 正交相位偏差补偿: u_sin_raw = sin(theta + phi) = sin(theta)cos(phi) + cos(theta)sin(phi)
     *    反解理想正交分量: sin(theta) = (u_sin_raw - u_cos * sin(phi)) / cos(phi) */
    float sin_phi = sinf(cal->ortho_err_rad);
    float cos_phi = cosf(cal->ortho_err_rad);
    float u_sin = (u_sin_raw - u_cos * sin_phi) / cos_phi;

    /* 3. 计算归一化矢量模长，执行旋转矢量圆窗口诊断 (典型阈值: 1.0 ± 0.25) */
    res.norm_radius = sqrtf(u_sin * u_sin + u_cos * u_cos);
    if (res.norm_radius < 0.75f) {
        res.status = TMR_DIAG_MAG_LOSS;
    } else if (res.norm_radius > 1.25f) {
        res.status = TMR_DIAG_OVERFIELD_ERR;
    } else {
        res.status = TMR_DIAG_OK;
    }

    /* 4. 四象限反正切解算 [0, 360) 度绝对角度 */
    float deg = atan2f(u_sin, u_cos) * RAD_TO_DEG;
    if (deg < 0.0f) {
        deg += 360.0f;
    }
    res.mech_angle_deg = deg;
    return res;
}
```

---

## 4. 真实失效边界与工程避坑

1. **$\text{MgO}$ 绝缘势垒击穿与时间相关介电击穿（TDDB）**：单个 $1.0\,\text{nm}$ 厚 $\text{MgO}$ 隧道结的瞬态击穿电压仅 $V_{\text{BD}} \approx 0.8\text{–}1.5\,\text{V}$（电场强度已高达 $10^9\,\text{V/m}$），且高偏压下由于非弹性电子散射激发磁振子，$\text{TMR}$ 比值会随偏压升高而显著跌落（特征半衰减偏压 $V_{1/2} \approx 0.4\text{–}0.6\,\text{V}$）。商用 $3.3\,\text{V}/5\,\text{V}$ TMR 芯片必须在每个桥臂内部串联 $N = 16\text{–}64$ 个 MTJ 单元，使单结工作压降限制在 $50\text{–}150\,\text{mV}$ 以内。外部硬件设计严禁将超压浪涌直接灌入无保护的裸电桥引脚，模拟输出线上须预留低容值 TVS 二极管[7][9]。
2. **强外场导致的钉扎层磁化翻转（Pinning Reversal）**：虽然合成反铁磁结构（SAF，$\text{CoFeB}/\text{Ru}(0.8\,\text{nm})/\text{CoFe}/\text{IrMn}$）大幅提高了参考层刚度，但若传感器在高温（$>125^\circ\text{C}$，接近反铁磁交换偏置阻塞温度 $T_B$）下同时遭遇超强杂散磁场冲击（例如大功率电机短路退磁脉冲或近距离接触钕铁硼强磁铁，场强 $>150\text{–}300\,\text{mT}$），钉扎参考层磁矩可能发生不可逆偏转，导致传感器零点与极性永久错乱。
3. **磁畴巴克豪森跳跃（Barkhausen Noise）与低频 $1/f$ 极限**：在 $\text{DC}\text{–}10\,\text{Hz}$ 极低频准静态测量（如地磁车位检测、心磁生物传感）中，自由层边缘磁畴壁钉扎与脱钉引起的磁学 $1/f$ 噪声远大于热噪声和散粒噪声（TMR 在 $1\,\text{Hz}$ 处的噪声密度往往比 $1\,\text{kHz}$ 处劣化 $10\text{–}30$ 倍）。与霍尔传感器不同，简单电极旋转斩波无法消除自由层自身的磁畴 $1/f$ 噪声，高精度弱磁检测需配合片上微机电振动磁通聚集器（MEMS Flux Chopper）将直流磁场调制到数千赫兹载波后再解调。

---

## 参考文献

[1] M. N. Baibich et al., "Giant Magnetoresistance of (001)Fe/(001)Cr Magnetic Superlattices," *Physical Review Letters*, vol. 61, no. 21, pp. 2472–2475, 1988.
[2] J. S. Moodera, L. R. Kinder, T. M. Wong, and R. Meservey, "Large Magnetoresistance at Room Temperature in Ferromagnetic Thin Film Tunnel Junctions," *Physical Review Letters*, vol. 74, no. 16, pp. 3273–3276, 1995.
[3] W. H. Butler, X.-G. Zhang, T. C. Schulthess, and J. M. MacLaren, "Spin-Dependent Tunneling Conductance of $\text{Fe}\lvert\text{MgO}\lvert\text{Fe}$ Sandwiches," *Physical Review B*, vol. 63, no. 5, p. 054416, 2001.
[4] S. Yuasa, T. Nagahama, A. Fukushima, Y. Suzuki, and K. Ando, "Giant Room-Temperature Magnetoresistance in Single-Crystal Fe/MgO/Fe Magnetic Tunnel Junctions," *Nature Materials*, vol. 3, no. 12, pp. 868–871, 2004.
[5] S. S. P. Parkin et al., "Giant Tunnelling Magnetoresistance at Room Temperature with MgO (100) Tunnel Barriers," *Nature Materials*, vol. 3, no. 12, pp. 862–867, 2004.
[6] Infineon Technologies, "TLE5012B: GMR-Based Angular Sensor," Datasheet, Rev. 2.1, 2018.
[7] Infineon Technologies, "TLE5501: XENSIV TMR-Based Angle Sensors for Automotive Applications," Datasheet, Rev. 1.1, 2020.
[8] TDK Corporation, "TAS2141: TMR Angle Sensor with Redundant Full-Bridge Outputs," Datasheet, 2022.
[9] Crocus Technology, "CT220: XtremeSense TMR Contactless Linear Current Sensor," Datasheet, Rev. 1.5, 2022.
[10] NVE Corporation, "AA002-02: Analog GMR Magnetic Field Sensor," GMR Sensor Catalog & Datasheet, 2023.
