---
schema_version: '1.0'
id: wearable-sensors
title: 可穿戴传感器系统
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - sensor-hub-concept-architecture
  - optical-sensors-iot
  - low-power-design-patterns
tags:
  - 可穿戴
  - PPG
  - IMU
  - 生物传感
  - 低功耗
  - 健康监测
  - 传感器融合
---
# 可穿戴传感器系统

把医院监护室里固定在指尖和胸口的血氧仪、心电图机压缩进一枚仅重 $3\sim 40\text{ g}$、电池容量只有 $20\sim 300\text{ mAh}$ 的智能手表或智能戒指中，绝不是把芯片做小那么简单。在静止病床上表现优异的光学与生物电传感器，一旦戴到真实用户的手腕上，会立刻遭遇三大物理极限挑战：① 动脉搏动调制的光信号（AC 分量）仅占总反射光强（DC 分量）的 **$0.1\%\sim 2\%$**，跑步时手腕摆动引起的光学耦合间隙变化会产生比真实心跳强 **$10\sim 50$ 倍**的运动伪影（Motion Artifact）；② 干金属表背电极与干燥皮肤的接触阻抗高达 **$100\text{ k}\Omega\sim 1\text{ M}\Omega$**，极易拾取强烈的 $50/60\text{ Hz}$ 市电共模工频干扰；③ LED 脉冲驱动、模拟前端与蓝牙通信必须在严苛的微瓦/毫瓦级功耗天花板内协同调度。

---

## 1. 反射式光电容积脉搏波（PPG）与血氧（$\text{SpO}_2$）光学机理

### 1.1 朗伯-比尔定律与绿光/红光/红外三波长分工

手腕背面受限于尺骨与桡骨遮挡无法做透射式测光，因此智能手表与戒指普遍采用**反射式 PPG（Reflectance PPG）**：LED 射入皮肤的光子经表皮、真皮毛细血管网与皮下组织多次散射后部分返回光电二极管（PD）。依据修正朗伯-比尔定律（Modified Beer-Lambert Law），心脏每次收缩向动脉泵血导致局部血液容积微增 $\Delta V$，引起接收光强产生微弱的脉动交流分量 $\text{AC}$，叠加在骨骼、静态组织与静脉血构成的巨大直流基底 $\text{DC}$ 上：

```text
[LED 脉冲驱动 (525nm 绿 / 660nm 红 / 940nm 红外)] ──► 穿透皮肤与真皮毛细血管床 ──► [光电二极管 PD]
                                                                                         │
   ┌─────────────────────────────── 高动态范围 AFE (如 TI AFE4900 / ADI MAX86176) ───────┘
   ▼
[环境光直流扣除 (ALC/DAC Offset)] ──► [跨阻放大 TIA] ──► [22~24 bit ADC] ──► [IMU 同步自适应运动去噪]
```

不同波长的光学穿透深度与血红蛋白消光系数决定了各自的分工：
- **绿光（$\lambda \approx 525\sim 535\text{ nm}$）**：氧合血红蛋白（$\text{HbO}_2$）与脱氧血红蛋白（$\text{Hb}$）对绿光的吸收系数均极高，且绿光仅穿透至浅层真皮毛细血管（深度约 $0.5\sim 1.0\text{ mm}$），对深层肌肉与肌腱晃动引起的运动伪影最不敏感，因此是**日常连续心率（HR）与心率变异性（HRV）监测的绝对主力**；
- **红光（$660\text{ nm}$）+ 近红外（$940\text{ nm}$）**：在 $660\text{ nm}$ 处脱氧血红蛋白（$\text{Hb}$）吸光能力远强于氧合血红蛋白（$\text{HbO}_2$），而在 $940\text{ nm}$ 处恰好相反（$\text{HbO}_2$ 吸光更强）。通过计算两路归一化脉动吸光度比值 **$R$**（又称 Ratio-of-Ratios，天然消除了 LED 发光绝对亮度与皮肤总反射率的差异）：

$$
R = \frac{\text{AC}_{\text{red}} / \text{DC}_{\text{red}}}{\text{AC}_{\text{IR}} / \text{DC}_{\text{IR}}}
$$

再代入经临床动脉血气分析仪多人群回归标定的经验曲线（典型线性/二次近似，具体系数随 LED 中心波长与光路间距微调），即可解算动脉血氧饱和度 $\text{SpO}_2$：

$$
\text{SpO}_2(\%) \approx 110 - 25 \, R
$$

### 1.2 运动伪影消除：加速度计参考自适应滤波（LMS / NLMS ANC）

跑步时步频常落在 $150\sim 180\text{ 步/分}$（$2.5\sim 3.0\text{ Hz}$），与高强度运动心率（$150\sim 180\text{ bpm}$）**频带完全重叠**！普通的固定带通滤波器（$0.5\sim 4.0\text{ Hz}$）根本无法把心跳和脚步晃动分开。
现代穿戴系统将 PPG 采样与三轴加速度计（IMU）在硬件时钟上严格同频同步（如 $25\text{ Hz}$ 或 $50\text{ Hz}$），把三轴加速度 $a_x[n], a_y[n], a_z[n]$ 作为噪声参考信号输入**归一化最小均方（NLMS）自适应滤波器**，实时估计光学耦合通路传递函数 $\mathbf{w}[n]$ 并从受污染 PPG 信号 $d[n]$ 中精准减去运动分量：

$$
e[n] = d[n] - \mathbf{w}^T[n] \mathbf{x}_{\text{acc}}[n], \qquad \mathbf{w}[n+1] = \mathbf{w}[n] + \frac{\mu}{\lVert \mathbf{x}_{\text{acc}}[n] \rVert^2 + \varepsilon} \, e[n] \, \mathbf{x}_{\text{acc}}[n]
$$

---

## 2. 干电极单导联心电（ECG）前端与共模工频抑制

智能手表通过表背底部金属环（接触左手腕）与表冠电极（右手食指轻触）构成标准 **Lead I 单导联心电回路**，采集幅值仅 **$0.5\sim 2.0\text{ mV}$**、有效带宽 **$0.5\sim 40\text{ Hz}$**（诊断级 $0.05\sim 150\text{ Hz}$）的心脏去极化电位（QRS 波群）。

与医院贴片式湿凝胶电极（接触阻抗 $< 5\text{ k}\Omega$）不同，手表干金属电极在干燥秋冬季的皮肤接触阻抗高达 **$Z_{\text{skin}} = 100\text{ k}\Omega \sim 1.0\text{ M}\Omega$**，且左右两手接触阻抗严重不对称（$\Delta Z_{\text{skin}}$ 可达数百 $\text{k}\Omega$）。根据仪表放大器共模转差模公式：

$$
V_{\text{diff,err}} \approx V_{\text{cm}} \cdot \frac{\Delta Z_{\text{skin}}}{Z_{\text{in,cm}}}
$$

为了防止人体感应的数伏 $50/60\text{ Hz}$ 市电共模干扰 $V_{\text{cm}}$ 转化成几十毫伏的工频正弦波彻底淹没 $1\text{ mV}$ 的心电 QRS 波，穿戴 ECG 模拟前端（如 ADI `MAX30003`、TI `ADS1292R`）必须同时具备三项硬指标：
1. **极高共模输入阻抗 $Z_{\text{in,cm}} \ge 500\text{ M}\Omega \sim 1\text{ G}\Omega$** 与高共模抑制比（$\text{CMRR} > 100\text{ dB}$）；
2. **右腿驱动反馈电路（Right-Leg Drive, RLD）**：将两电极共模干扰反相放大后经第三电极（表背独立参考金属片）微弱反馈回皮肤，主动把人体相对表壳地的 $50\text{ Hz}$ 共模电压压低 $20\sim 35\text{ dB}$；
3. **硬件脱落检测（Lead-Off Detection）**与符合 **IEC 60601-1** 的患者漏电流限流电阻（单故障态直流/工频辅助电流严格 $< 10\sim 50\,\mu\text{A}$）。

---

## 3. 最小手算算例：$\text{SpO}_2$ 比值解算、LED 脉冲占空比节能与干电极共模噪声核算

### 3.1 算例一：由红光/红外实测光电流解算血氧饱和度 $\text{SpO}_2$

某智能戒指在夜间静息睡眠态采得红光（$660\text{ nm}$）与红外（$940\text{ nm}$）光电二极管转换电流数据如下：
- 红光通道：直流基底 $\text{DC}_{\text{red}} = 24.0\,\mu\text{A}$，动脉脉动峰峰值 $\text{AC}_{\text{red}} = 0.120\,\mu\text{A}$（灌注指数 $\text{PI}_{\text{red}} = 0.50\%$）；
- 红外通道：直流基底 $\text{DC}_{\text{IR}} = 30.0\,\mu\text{A}$，动脉脉动峰峰值 $\text{AC}_{\text{IR}} = 0.250\,\mu\text{A}$（灌注指数 $\text{PI}_{\text{IR}} = 0.833\%$）。

1. **计算归一化吸收比值 $R$**：

    $$R = \frac{0.120 / 24.0}{0.250 / 30.0} = \frac{0.00500}{0.008333} = \mathbf{0.600}$$

2. **代入标定曲线计算 $\text{SpO}_2$**：

    $$\text{SpO}_2 \approx 110 - 25 \times 0.600 = 110 - 15.0 = \mathbf{95.0\%}$$

    注意当用户处于低温寒冷环境导致手指血管收缩时，$\text{PI}$ 灌注指数跌破 $0.1\%$（$\text{AC}$ 跌至纳安级），此时光电散粒噪声使 $R$ 值方差暴增，固件必须监测 $\text{PI} < 0.15\%$ 主动拒报“信号过弱”而非输出虚假低血氧恐慌告警！

### 3.2 算例二：为什么穿戴 PPG 必须用微秒级窄脉冲驱动 LED（占空比降功耗核算）？

智能手表绿光 LED 需要高达 $I_{\text{LED}} = 30\text{ mA}$ 的瞬间峰值电流才能穿透深色皮肤获得足够信噪比。若持续直流点亮，仅 LED 一项就会在 $8\text{ 小时}$ 内耗干一块 $250\text{ mAh}$ 手表电池！
实际 AFE（如 `MAX86150` / `AFE4900`）以 $f_s = 25\text{ Hz}$（周期 $40\text{ ms}$）采样心率，每次仅在 ADC 采样积分窗口内点亮 LED **$t_{\text{pulse}} = 100\,\mu\text{s}$**（并在紧邻熄灭窗口采样一次环境光扣除背景干扰）：
- LED 真实驱动占空比：$D = \frac{100\,\mu\text{s}}{40,000\,\mu\text{s}} = \mathbf{0.25\%}$；
- LED 平均供电电流骤降至：

    $$I_{\text{LED,avg}} = 30\text{ mA} \times 0.0025 = \mathbf{75.0\,\mu\text{A}}!$$

    加上 AFE 模拟前端平均电流约 $120\,\mu\text{A}$，整套 24 小时连续光学心率传感子系统总电流不足 **$200\,\mu\text{A}$**，占 $250\text{ mAh}$ 电池续航不到 $2\%$ 的每日耗电。

---

## 4. 参考固件实现：同步加速度计参考的 NLMS 运动伪影自适应消除器

```c
#include <stdint.h>
#include <string.h>

#define ANC_TAPS   16      /* 16 阶 FIR 自适应滤波器 (在 25 Hz 采样率下覆盖 0.64 s 耦合惯性记忆) */
#define ANC_MU     0.08f   /* 归一化步长因子 (0 < mu < 2, 越小越稳但收敛越慢) */
#define ANC_EPS    1e-4f   /* 防止静止期加速度为零时除零溢出 */

typedef struct {
    float w[ANC_TAPS];      /* 滤波器自适应权系数 */
    float x_buf[ANC_TAPS];  /* 参考加速度幅值滑动延迟线 */
} ppg_nlms_anc_t;

void ppg_anc_init(ppg_nlms_anc_t *ctx) {
    memset(ctx, 0, sizeof(*ctx));
}

/* 每帧 (如 25 Hz) 输入去直流后的 PPG 交流值 ppg_ac 与同步三轴加速度合成幅值 acc_mag_ac
 * 返回: 剥离步频运动伪影后的纯净动脉脉搏信号 e[n]
 */
float ppg_anc_filter_step(ppg_nlms_anc_t *ctx, float ppg_ac, float acc_mag_ac) {
    /* 1. 滑动更新参考信号缓冲并计算参考能量 ||x||^2 */
    for (int k = ANC_TAPS - 1; k > 0; k--) {
        ctx->x_buf[k] = ctx->x_buf[k - 1];
    }
    ctx->x_buf[0] = acc_mag_ac;

    float y_motion_est = 0.0f;
    float norm_sq      = ANC_EPS;
    for (int k = 0; k < ANC_TAPS; k++) {
        y_motion_est += ctx->w[k] * ctx->x_buf[k];
        norm_sq      += ctx->x_buf[k] * ctx->x_buf[k];
    }

    /* 2. 误差信号 e[n] 即剔除了与加速度线性相关运动伪影后的真实心跳 PPG */
    float clean_ppg = ppg_ac - y_motion_est;

    /* 3. NLMS 权值在线更新 */
    float step = (ANC_MU * clean_ppg) / norm_sq;
    for (int k = 0; k < ANC_TAPS; k++) {
        ctx->w[k] += step * ctx->x_buf[k];
    }
    return clean_ppg;
}
```

---

## 5. 生物光学与临床穿戴的真实失效边界

1. **高黑色素深肤色、纹身墨水与表带漏光（Optical Equity & Skin Coupling）**：表皮黑色素对 $525\text{ nm}$ 绿光具有极强的吸收特性（Fitzpatrick VI 型深肤色对绿光衰减比浅肤色高出 $3\sim 5$ 倍），而深色纹身墨水中的金属/碳颜料几乎完全阻断绿光和红光穿透，导致心率与血氧完全失锁。工程上 AFE 必须实现**闭环自动增益与 LED 电流控制（AGC）**根据皮肤直流反射动态调节驱动电流，并把发射与接收孔之间用遮光硅胶墙物理隔绝以防表带佩戴松动时外部强阳光或 LED 表面直漏光（Optical Shunting）饱和光电二极管。
2. **无创手腕光学血压（PTT）与无创光学血糖的真实边界**：通过单次 ECG R 波与指尖/手腕 PPG 脉搏波到达时间差（Pulse Transit Time, PTT）估算血压，因血管平滑肌弹性随情绪、温度与年龄剧烈变化，**离开袖带示波法定期校准后漂移迅速突破 $\pm 10\sim 15\text{ mmHg}$**，目前仅适合趋势提示而非独立医疗诊断；至于完全无创光学/射频血糖检测，由于血液葡萄糖近红外吸收峰极弱且被水分吸收严重掩盖，截至目前尚无任何消费级手表通过 FDA/NMPA 医疗级无创血糖认证，临床级连续血糖监测（CGM）依然依赖微针组织间液电化学酶电极（如 Abbott FreeStyle Libre / Dexcom G7）。
3. **热耗散与皮肤低温烫伤安全红线（IEC 62368-1 / ISO 13732-1）**：紧贴皮肤连续佩戴超过 8 小时的可穿戴外壳表面温度**绝不允许超过 $41\sim 43\,^\circ\text{C}$**（长期接触 $44\,^\circ\text{C}$ 即可引发深层皮肤低温烫伤！），这从物理上死死锁死了智能戒指和手表内部的持续计算与射频发射总功耗上限（通常全机持续平均热功耗 $< 100\sim 300\text{ mW}$）。

---

## 参考文献

1. Allen, J., "Photoplethysmography and Its Application in Clinical Physiological Measurement," *Physiological Measurement*, vol. 28, no. 3, pp. R1–R39, 2007.
2. Webster, J. G., *Design of Pulse Oximeters*, CRC Press / IOP Publishing, 1997 (Beer-Lambert Ratio-of-Ratios Calibration & Motion Artifact Physics).
3. Analog Devices, *MAX86150: Integrated Photoplethysmogram and Electrocardiogram Bio-Sensor Module Datasheet* & *MAX30003 Ultra-Low-Power Clinical-Grade ECG AFE*, 2021.
4. Texas Instruments, *AFE4900: Ultra-Small Integrated AFE for Wearable Optical, Bio-Sensing, and ECG Monitoring Datasheet*, SBAS847, 2020.
5. ISO 80601-2-61:2017, *Medical Electrical Equipment — Particular Requirements for Basic Safety and Essential Performance of Pulse Oximeter Equipment* (ARMS Accuracy & Low Perfusion Bounds).
