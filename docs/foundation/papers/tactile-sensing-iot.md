---
schema_version: '1.0'
id: tactile-sensing-iot
title: 触觉传感技术与 IoT 应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - capacitive-touch-sensor-design
  - strain-gauge-wheatstone-bridge
  - flexible-electronics-iot
tags:
  - 触觉传感
  - 电子皮肤
  - 压阻
  - 电容触觉
  - 机器人
  - 柔性传感
  - IoT
---
# 触觉传感技术与 IoT 应用

视觉相机与激光雷达能在机器人手指接触物体之前规划运动轨迹，但一旦指尖真正碰到一颗草莓、一只装满水的薄壁纸杯或一根光滑的金属螺栓，视觉观测面就会被手指自身严重遮挡，更无法直接感知法向夹持力大小、切向重力矩以及物体即将脱手滑落的微米级预滑移（Incipient Slip）。同样，在智慧医疗防褥疮智能床垫、步态康复鞋垫以及工业压装合模贴合度在线检测中，系统需要把曲面上的连续接触应力场转化为高时空分辨率的数字矩阵。

将单点力传感器扩展为大面积柔性**触觉传感阵列（电子皮肤，E-Skin）**接入边缘节点，必须同时攻克四项底层工程约束：非线性弹性体迟滞蠕变、被动交叉矩阵中的寄生漏流“鬼影”串扰（Crosstalk / Ghosting）、从法向压力中解耦切向滑移高频特征，以及千赫兹阵列扫描数据在毫秒级闭环预算内的实时压缩。

---

## 1. 四类主流触觉换能机理与物理方程

触觉传感器按物理换能路径主要分为压阻式、电容式、压电式与视触觉（光学弹性体）四大路线，它们在静态保持能力、动态带宽与矢量解耦能力上严格互补：

### 1.1 压阻式（Piezoresistive）：渗流隧穿与微结构接触面积调制

柔性压阻阵列通常由涂覆碳纳米管（CNT）/石墨烯的导电弹性体，或压敏导电高分子薄膜（如 Velostat / 商用 FSR）与叉指电极贴合而成。虽然体材料的本征导电渗流变化存在较大迟滞，但现代高灵敏度电子皮肤普遍在弹性体表面模压**微米级金字塔或微穹顶阵列（Micro-Pyramids）**——根据赫兹接触力学（Hertzian Contact Mechanics），在微小法向压强 $P$ 下，微金字塔尖端与底部电极的真实导电接触面积 $A_c$ 急剧扩张，使接触电阻 $R_c$ 呈现宽量程幂律下降：

$$
R(P) = R_{\text{bulk}} + \frac{\rho_c}{A_c(P)} \approx R_{\text{bulk}} + K_p P^{-\gamma} \quad (\text{典型指数 } \gamma \approx 0.5 \sim 1.1)
$$

- **优势**：读出电路极简（仅需运放跨阻或分压），易于丝网印刷做成床垫级平方米大阵列。
- **物理硬伤**：高分子黏弹性（Viscoelasticity）导致加卸载回程**迟滞误差达 $5\%\sim 15\%$**，恒力静压 $10$ 分钟后蠕变漂移可达 $8\%+$，且碳系复合材料具有 $-0.1\%\sim -0.5\%/^\circ\text{C}$ 的显著电阻温度系数。

### 1.2 电容式（Capacitive）：微孔弹性体压缩与三轴差分剪力解耦

平行板电容单元的电容量 $C = \frac{\varepsilon_0 \varepsilon_r A}{d}$。实心聚二甲基硅氧烷（PDMS，杨氏模量 $E \approx 1\sim 3\text{ MPa}$，泊松比 $\nu \approx 0.499$ 几乎不可压缩！）在无侧向膨胀空间时很难被压薄；工程上通过引入微气隙柱或微泡沫孔隙，不仅将等效压缩模量 $E_{\text{eff}}$ 降低一个数量级，还在受压排挤微气孔（$\varepsilon_{\text{air}} = 1.0 \to \varepsilon_{\text{PDMS}} \approx 2.7$）的同时获得间距缩减与介电常数上升的双重增益：

$$
\frac{\Delta C}{C_0} = \frac{\varepsilon_r(P)}{\varepsilon_{r0} \left(1 - P / E_{\text{eff}}\right)} - 1
$$

此外，如果在下基板布置“田”字形四个象限子电极（$C_1, C_2, C_3, C_4$），上方覆盖一个共用浮动圆电极：
- **法向压力 $F_z$** 使极板整体下压，四路电容同步增大：$F_z \propto (C_1 + C_2 + C_3 + C_4) - 4 C_0$；
- **切向剪切力 $F_x, F_y$** 使上电极相对下象限水平错位，交叠面积一增一减，直接实现三维力矢量解耦：$F_x \propto (C_1 + C_4) - (C_2 + C_3)$，$F_y \propto (C_1 + C_2) - (C_3 + C_4)$。

### 1.3 压电式（Piezoelectric）与视触觉（Visuotactile Optical）

- **压电薄膜（如极化 PVDF 聚偏氟乙烯）**：受动态应力变化时产生极化表面电荷 $Q = d_{33} F_z$（PVDF $d_{33} \approx -20\sim -33\text{ pC/N}$）。由于任何电荷放大器或电压跟随器都存在有限输入阻抗 $R_{\text{in}}$，传感器与前端构成固有高通滤波器，下限截止频率 $f_{\text{HP}} = \frac{1}{2\pi R_{\text{in}} (C_p + C_{\text{in}})}$（通常 $0.5\sim 5\text{ Hz}$）——**压电传感器物理上无法测量恒定静态夹持力（电荷会在几秒内漏光归零），但响应带宽高达数千赫兹，是捕捉物体滑脱瞬间 $50\sim 400\text{ Hz}$ 粘滑微振动（Stick-Slip Micro-vibration）的最佳动态换能器**。
- **视触觉传感器（如 MIT GelSight / Meta DIGIT）**：在透明弹性硅胶顶面喷涂反光漫反射膜并印制黑色微点阵列，内部用红绿蓝三色侧向 LED 打光，底部用一颗微型全局快门/高帧率摄像头拍摄硅胶内表面形变。利用光度立体视觉（Photometric Stereo）恢复微米级三维接触几何纹理，利用黑点质心光流位移精确测量三维分布剪切力与扭矩，空间分辨率高达 $20\sim 50\,\mu\text{m}$（远超传统电学阵列的 $1\sim 3\text{ mm}$），代价是封装厚度需 $15\sim 25\text{ mm}$ 且需运行边缘视觉算力。

| 换能路线 | 静态力保持 | 动态响应带宽 | 空间单元间距 | 迟滞与蠕变 | 典型 IoT 与机器人落地场景 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **柔性压阻阵列** | 支持 | DC ～ $200\text{ Hz}$ | $2\sim 15\text{ mm}$ | 大（$5\%\sim 15\%$） | 智慧病床防褥疮压力分布垫、智能步态鞋垫、工业辊压夹具测绘 |
| **微结构电容阵列** | 支持 | DC ～ $500\text{ Hz}$ | $1\sim 5\text{ mm}$ | 小（$< 2\%\sim 4\%$） | 灵巧手多指三轴力控、低功耗穿戴交互贴片 |
| **PVDF 压电薄膜** | **不支持**（纯交流） | $1\text{ Hz}$ ～ $>10\text{ kHz}$ | 单片或数毫米阵列 | 极小 | 抓取预滑移瞬态脉冲反射控制、表面粗糙度划擦识别、心冲击图（BCG）睡眠监测 |
| **视触觉（GelSight/DIGIT）** | 支持 | $30\sim 120\text{ Hz}$（受帧率限制） | 等效 $0.03\sim 0.1\text{ mm}$ | 低（纯硅胶弹性） | 精密插拔装配（USB/线束盲插）、织物瑕疵与微螺钉姿态识别 |

---

## 2. 被动矩阵“鬼影”串扰机理与虚地等电位隔离扫描电路

为了把 $M \times N$（例如 $32 \times 32 = 1024$ 个感测点）的引线数量从 $1024$ 根压缩到 $M + N = 64$ 根，大面积压阻电子皮肤普遍采用顶层行导电带与底层列导电带正交叠合的**无源交叉矩阵（Passive Crossbar Matrix）**（中间夹一整张连续压敏薄膜，单元内无法低成本植入硅二极管）。

### 2.1 寄生旁路漏流（Sneak-Path Crosstalk）是如何伪造“鬼影”的？

假设我们正在扫描读取未受压的右下角节点 $(R_2, C_2)$（真实高阻 $R_{22} = 500\text{ k}\Omega$），但此时一根L形物体同时压住了 $(R_1, C_1)$、$(R_1, C_2)$ 与 $(R_2, C_1)$ 三个相邻点（阻值均降至 $2.0\text{ k}\Omega$）。

如果采用错误的简单分压扫描——将选通行 $R_2$ 接 $V_{\text{drive}}$、未选通行 $R_1$ 悬空（High-Z），在选通列 $C_2$ 接下拉采样电阻、未选通列 $C_1$ 悬空：

```
              列 C_1 (若悬空!)          列 C_2 (当前读取列)
行 R_1 (若悬空!) ──┬──[ R_11 = 2kΩ ]──┬────┬──[ R_12 = 2kΩ ]──┐
                   │   ▲              │    │                  ▼
                   │   └─── 寄生漏流串扰回路 I_sneak ─────────┤
                   │                  │                       │
行 R_2 (加驱动 V) ─┴──[ R_21 = 2kΩ ]──┘    └──[ R_22 = 500kΩ ]┴──► 采样端!
                                              (实际根本没被按压!)
```

电流会从驱动行 $R_2$ 顺着 $R_{21} \to \text{悬空列 } C_1 \to R_{11} \to \text{悬空行 } R_1 \to R_{12}$ 绕一圈直接灌入当前读取列 $C_2$！这条串联旁路的总电阻仅为 $R_{\text{sneak}} = 2 + 2 + 2 = \mathbf{6.0\text{ k}\Omega}$，与真实的 $500\text{ k}\Omega$ 并联后，ADC 竟然在完全悬空未受压的 $(R_2, C_2)$ 处读出了等效 **$5.93\text{ k}\Omega$ 的强烈按压假象（Ghost Taxel）**！

### 2.2 硬件根治方案：零电位（虚地跨阻放大器 TIA）行列钳位法

要彻底斩断所有绕道漏电流，核心物理思想是**让所有未被选通的行与所有列全部严格处于同一个等电位 $V_{\text{ref}}$ 上**！

```
                             C_fb (稳定相位)
                            ┌─||─┐
                            ├──[ R_f ]──┐
选通行 R_i ──◄ V_drive      │           │
                            │   ┌───┐   │
所有未选通行 R_{k≠i} ──◄ V_ref   ├───┤ - │   ├──► V_out = V_ref - (V_drive - V_ref)·(R_f / R_{i,j})
                            │   │Op ├───┘
当前读取列 C_j ───[MUX]─────┘ ┌─┤ + │
                              │ └───┘
所有未选通列 C_{m≠j} ─[MUX]───┴──◄ V_ref (全部硬钳位在基准电压 V_ref!)
```

追踪此时的电位分布（设 $V_{\text{drive}} = 2.5\text{ V}$，$V_{\text{ref}} = 1.25\text{ V}$）：
1. 正在读取的列 $C_j$ 接入运放反相输入端，由负反馈强迫钳位在**虚地电位 $V_{C_j} = V_{\text{ref}} = 1.25\text{ V}$**；
2. 其余所有未选通的行 $R_{k \neq i}$ 与所有未选通的列 $C_{m \neq j}$ 全部通过低内阻模拟多路开关（MUX）直接硬连接到缓冲基准源 $V_{\text{ref}} = 1.25\text{ V}$！
3. 此时，驱动行 $R_i$ 流经同排其他受压点 $R_{i, m \neq j}$ 的大电流被未选通列的低阻缓冲器直接吸走排空；而在所有未选通行（$1.25\text{ V}$）与当前读取列 $C_j$（虚地 $1.25\text{ V}$）之间的每一个旁路电阻 $R_{k \neq i, j}$ **两端电位差严格为 $\Delta V = 1.25\text{ V} - 1.25\text{ V} = 0\text{ V}$**！没有电位差就没有旁路电流，运放反馈电阻 $R_f$ 上流过的电流只来自唯一的目标交叉点 $R_{i,j}$：

$$
V_{\text{out}}(i, j) = V_{\text{ref}} - \frac{V_{\text{drive}} - V_{\text{ref}}}{R_{i,j}} R_f
$$

---

## 3. 最小手算算例：多路开关导通内阻 $R_{\text{on}}$ 引起的残余串扰误差与带宽核算

### 3.1 算例一：为什么虚地扫描阵列的模拟开关 $R_{\text{on}}$ 必须低于 $5\,\Omega$？

零电位隔离法在理想零内阻开关下串扰为 $0$，但如果工程师贪便宜选用了导通电阻高达 $R_{\text{sw}} = 120\,\Omega$ 的高压 CMOS 多路开关（如古老的 `CD4051B`），会发生什么？

设在一块 $16 \times 16$ 阵列中，目标点 $(R_2, C_2)$ 未受压（$R_{22} = 500\text{ k}\Omega$），而第 2 行的其余 $15$ 个列节点 $(R_2, C_{1, 3\dots 16})$ 以及第 1 行的全部 $16$ 个节点都承受重压（阻值均为 $R_{\text{press}} = 2.0\text{ k}\Omega$）。驱动压差 $\Delta V_{\text{drv}} = V_{\text{drive}} - V_{\text{ref}} = 1.00\text{ V}$：

1. **未选通行 $R_1$ 上的真实电位抬升 $\delta V_{R1}$**：
    未选通行 $R_1$ 通过一颗导通内阻为 $R_{\text{sw}}$ 的开关接到 $V_{\text{ref}}$。此时第 1 列未选通开关与第 1 行未选通开关上汇集了重压灌流；特别地，当未选通列 $C_m$（共 $15$ 列）各自从选通行 $R_2$ 吸收 $\approx \frac{1.00\text{ V}}{2000 + R_{\text{sw}}}$ 的电流时，每根未选通列线上的电压被开关内阻顶高了：

    $$\delta V_{C_m} = 1.00\text{ V} \times \frac{R_{\text{sw}}}{R_{\text{press}} + R_{\text{sw}}}$$

    这 $15$ 根被顶高的列又通过各自 $2.0\text{ k}\Omega$ 的受压电阻向未选通行 $R_1$ 灌流，使 $R_1$ 行线偏离理想 $V_{\text{ref}}$ 产生残余压差 $\delta V_{R1}$，进而通过 $R_{12} = 2.0\text{ k}\Omega$ 向虚地读取列 $C_2$ 注入寄生漏电流 $I_{\text{err}} = \delta V_{R1} / R_{12}$：
    - **当使用 `CD4051B`（$R_{\text{sw}} = 120\,\Omega$）时**：
        $\delta V_{C_m} = 1.00 \times \frac{120}{2120} = 56.6\text{ mV}$；经 $15$ 路并联（等效 $\frac{2000}{15} = 133.3\,\Omega$）与行钳位开关 $120\,\Omega$ 分压，$\delta V_{R1} \approx 56.6\text{ mV} \times \frac{120}{133.3 + 120} = \mathbf{26.8\text{ mV}}$！
        灌入虚地的串扰电流 $I_{\text{err}} = \frac{26.8\text{ mV}}{2.0\text{ k}\Omega} = \mathbf{13.4\,\mu\text{A}}$，而目标空载点的真实电流仅 $I_{\text{true}} = \frac{1.00\text{ V}}{500\text{ k}\Omega} = 2.0\,\mu\text{A}$ —— **串扰误差高达真实基线的 $670\%$，未受压点依然出现明显鬼影**！
    - **改用超低内阻开关（如 ADI `ADG706` 或 TI `TMUX1108`，$R_{\text{sw}} = 2.5\,\Omega$）时**：
        $\delta V_{C_m} = 1.00 \times \frac{2.5}{2002.5} = 1.25\text{ mV}$，$\delta V_{R1} \approx 1.25\text{ mV} \times \frac{2.5}{133.3 + 2.5} = \mathbf{0.023\text{ mV}}$！
        串扰漏电流暴跌至 $I_{\text{err}} = \frac{23\,\mu\text{V}}{2.0\text{ k}\Omega} = \mathbf{0.0115\,\mu\text{A}}$（等效并联误差电阻 $> 86\text{ M}\Omega$），**串扰相比 `CD4051B` 降低了 $1160$ 倍**，实现全阵列满压无鬼影。

### 3.2 算例二：灵巧手抓取防滑移闭环采样率与边缘传输带宽核算

人体指尖帕西尼小体（FA-II 机械感受器）靠感知 $60\sim 300\text{ Hz}$ 高频机械微振动在 $70\text{ ms}$ 内触发无意识握力补偿反射。若机器人五指各贴一块 $8 \times 8$ 触觉贴片（共 $5 \times 64 = 320$ 个单元）：
1. 为不混叠捕捉最高 $250\text{ Hz}$ 的预滑移高频颤振，每个单元采样率须满足 $f_s \ge 2.5 \times 250 = \mathbf{625\text{ Hz}}$（工程取 **$1.0\text{ kHz}$ 帧率**）；
2. 单颗 MCU 总 ADC 吞吐率：$320\text{ ch} \times 1000\text{ Hz} = \mathbf{320\text{ kSPS}}$（每点开关切换加运放建立时间预算仅 $\frac{1}{320,000} = \mathbf{3.125\,\mu\text{s}}$，必须使用片上 $2\text{ MSPS}$ SAR ADC 配合定时器触发 DMA 扫描，绝不能用最高仅 $860\text{ SPS}$ 的 I2C `ADS1115`！）；
3. 若通过手腕总线原样裸传 16-bit 原始帧，净负载速率达 $320 \times 16\text{ bit} \times 1000\text{ Hz} = \mathbf{5.12\text{ Mbps}}$（超过经典 CAN 1 Mbps 上限，需 CAN-FD 5 Mbps 或百兆以太网/EtherCAT）；而在指端 Cortex-M4F 本地运行高频带通能量滑移检测算子，正常稳态仅以 $50\text{ Hz}$ 上报合力质心与总法向力（$12\text{ Bytes/指}$），仅在检测到预滑移脉冲时硬件中断触发夹爪增力，总线负载立降 **$98\%$** 且闭环延迟压至 **$< 3\text{ ms}$**。

---

## 4. 参考算法实现：结合高频微振包络与空间质心漂移的预滑移检测

单纯看总平均压力下降往往已经滑脱太晚；工程上最稳健的预滑移（Incipient Slip）判据是在指端同步监测**高频带通瞬态能量突增（Stick-Slip 高频振动）**与**压力中心（Center of Pressure, CoP）切向速度**，并输出受控增力指令：

```c
#include <stdint.h>
#include <stdbool.h>
#include <math.h>

#define ROWS 8
#define COLS 8

typedef struct {
    float hp_prev_in[ROWS * COLS];
    float hp_prev_out[ROWS * COLS];
    float prev_cop_x;
    float prev_cop_y;
    bool  in_contact;
} tactile_slip_ctx_t;

typedef struct {
    float normal_force_kpa_sum;
    float cop_x;
    float cop_y;
    float hf_vib_energy;
    bool  slip_detected;
} tactile_frame_report_t;

/* 针对 1 kHz 帧率的一阶高通滤波器 (截止频率 f_c ≈ 60 Hz, alpha = 1 / (1 + 2*pi*60*0.001) ≈ 0.726)
 * 提取接触面微观粘滑断裂激发的 60~400 Hz 瞬态高频能量
 */
void tactile_process_frame_1khz(tactile_slip_ctx_t *ctx,
                                const float frame_kpa[ROWS][COLS],
                                float contact_min_kpa,
                                float hf_slip_thresh,
                                float cop_vel_thresh_mm_s,
                                float pitch_mm,
                                tactile_frame_report_t *out) {
    const float alpha_hp = 0.726f;
    float sum_p = 0.0f, wx = 0.0f, wy = 0.0f, hf_energy = 0.0f;

    for (int r = 0; r < ROWS; r++) {
        for (int c = 0; c < COLS; c++) {
            int idx = r * COLS + c;
            float p = frame_kpa[r][c];

            /* 一阶离散高通滤波 y[n] = alpha * (y[n-1] + x[n] - x[n-1]) */
            float hp = alpha_hp * (ctx->hp_prev_out[idx] + p - ctx->hp_prev_in[idx]);
            ctx->hp_prev_in[idx]  = p;
            ctx->hp_prev_out[idx] = hp;

            if (p > 0.5f) {
                sum_p += p;
                wx    += p * ((float)c * pitch_mm);
                wy    += p * ((float)r * pitch_mm);
                hf_energy += hp * hp;
            }
        }
    }

    out->normal_force_kpa_sum = sum_p;
    out->hf_vib_energy        = hf_energy;
    out->slip_detected        = false;

    if (sum_p < contact_min_kpa) {
        ctx->in_contact = false;
        out->cop_x = 0.0f;
        out->cop_y = 0.0f;
        return;
    }

    out->cop_x = wx / sum_p;
    out->cop_y = wy / sum_p;

    if (ctx->in_contact) {
        /* 采样周期 dt = 0.001 s -> 质心漂移线速度 (mm/s) */
        float dx = out->cop_x - ctx->prev_cop_x;
        float dy = out->cop_y - ctx->prev_cop_y;
        float cop_speed = sqrtf(dx * dx + dy * dy) * 1000.0f;

        /* 归一化高频能量与压力中心滑移速度联合判据, 避免刚接触瞬间冲击误触发 */
        float norm_hf = hf_energy / (sum_p + 1.0f);
        if (norm_hf > hf_slip_thresh || cop_speed > cop_vel_thresh_mm_s) {
            out->slip_detected = true;
        }
    }

    ctx->prev_cop_x = out->cop_x;
    ctx->prev_cop_y = out->cop_y;
    ctx->in_contact = true;
}
```

---

## 5. 机械疲劳与现场失效边界

1. **软硬交界处的剪切分层与金属走线疲劳断裂**：指尖与关节处的柔性电子皮肤在承受数万次切向摩擦与 $20\%$ 弯曲应变后，最先坏的往往不是敏感层本体，而是**柔性薄膜（PI/PDMS，模量 $\sim \text{MPa}$）与刚性 PCB 焊盘/FPC 补强板（模量 $\sim \text{GPa}$）交界处的应力集中点**。直铜线在 $>2\%$ 拉伸应变下即发生塑性断裂，大变形区域必须采用马蹄形**蛇形弹簧走线（Serpentine Interconnects）**，并在刚柔过渡区用模量渐变的硅橡胶做阶梯灌封过渡。
2. **保护表皮的“机械低通滤波模糊效应”**：为了耐油污磨损，触觉阵列外表面必须包裹一层 $1\sim 3\text{ mm}$ 厚的耐磨硅橡胶保护表皮。根据弹性半空间 Boussinesq 应力扩散定律，表层点载荷向下传递深度 $h$ 后，应力分布半高宽会展宽至约 $1.5\,h\sim 2\,h$——这意味着包裹 $2\text{ mm}$ 厚平胶皮后，底下就算铺了 $0.5\text{ mm}$ 间距的超高密度电极，空间高频纹理特征也已被橡胶层物理平滑滤除，无法分辨小于 $2\text{ mm}$ 的盲文凸点。高分辨场景需在表皮内侧设计独立传递柱（Nibs）或直接改用 GelSight 视触觉方案。
3. **人体汗液与工频 $50\text{ Hz}$ 电场耦合饱和**：电容式触觉手套或医疗床垫紧贴人体皮肤时，人体等效为一个耦合了数十伏 $50/60\text{ Hz}$ 市电共模干扰的大导体，单端自电容测量会被彻底淹没。电容电子皮肤的上下外表面必须包裹接地或接主动屏蔽（Active Driven Shield）的柔性导电布/银纳米线屏蔽层，将外部电磁场完全截断在敏感介电腔之外。

---

## 参考文献

1. Dahiya, R. S., Metta, G., Valle, M., & Sandini, G., "Tactile Sensing—From Humans to Humanoids," *IEEE Transactions on Robotics*, vol. 26, no. 1, pp. 1–20, 2010.
2. Yuan, W., Dong, S., & Adelson, E. H., "GelSight: High-Resolution Robot Tactile Sensors for Estimating Geometry and Force," *Sensors*, vol. 17, no. 12, p. 2762, 2017.
3. Lambeta, M., Chou, P.-W., Tian, S., et al., "DIGIT: A Novel Design for a Low-Cost Compact High-Resolution Tactile Sensor with Application to In-Hand Manipulation," *IEEE Robotics and Automation Letters*, vol. 5, no. 3, pp. 3838–3845, 2020.
4. Wu, J., Wang, L., & Li, J., "Design and Crosstalk Error Analysis of the Circuit for the 2-D Resistive Sensor Array," *IEEE Sensors Journal*, vol. 15, no. 2, pp. 1020–1026, 2015 (Zero-Potential Virtual-Ground Isolation Topology & Switch Resistance Error Model).
5. Boutry, C. M., Negre, M., Jorda, M., et al., "A Hierarchically Patterned, Bioinspired E-Skin Able to Detect the Direction of Applied Pressure for Robotics," *Science Robotics*, vol. 3, no. 24, eaau6914, 2018.
6. IEEE Std 1918.1-2024, *IEEE Standard for Tactile Internet: Application Scenarios, Definitions and Terminology, Architecture, Functions, and Technical Assumptions*, IEEE, 2024.
