---
schema_version: '1.0'
id: tinyml-anomaly-detection-vibration
title: TinyML振动异常检测在预测性维护中的应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - tinyml-mcu-deployment
  - piezoelectric-vibration-sensor
  - tflite-micro-model-optimization
tags:
  - TinyML
  - 异常检测
  - 振动
  - 预测性维护
  - IMU
  - 边缘AI
  - 频谱特征
---
# TinyML振动异常检测在预测性维护中的应用

工厂车间中成百上千台离心泵、风机与传送带减速箱属于非核心辅助资产（Balance-of-Plant），单台价值无法承受数万元的有线压电振动采集箱加光纤回传系统；但如果改用电池供电的无线振动贴片将三轴高频加速度原始波形不间断传回云端——按单轴 $12.8\text{ kHz}$、16-bit 采样计算，三轴每秒产生 $76.8\text{ KB}$ 原始流，一天高达 **$6.33\text{ GB}$**，不仅窄带 LoRaWAN / NB-IoT 根本传不动，即便用 Wi-Fi 持续发射也会在两天内耗干电池。

将特征提取与无监督异常检测模型量化部署到传感器旁边的微控制器（如 Cortex-M4F / M33）上——即 **TinyML 边缘振动异常检测**——使节点平时只需本地静默采集推理，仅上传几十字节的健康摘要，一旦检出频谱重构残差越限再触发异常帧快照回传，实现了微瓦级功耗与毫秒级本地告警的兼顾。但工程落地要想不沦为“天天误报的玩具”，必须打通传感器机械带宽选型、轴承运动学特征频率、定点 FFT 内存账本以及变转速概念漂移边界。

---

## 1. 机械故障频谱机理与加速度计带宽选型红线

### 1.1 为什么消费级姿态 IMU（如 ADXL345 / MPU6050）测不到早期轴承剥落？

旋转机械的故障演化跨越截然不同的频段（参照 **ISO 20816-3** 与 **ISO 13373-2** 工业振动诊断标准）：

1. **低频转频及低次谐波区（$1\times f_r \sim 5\times f_r$，对于 $1500\text{ rpm}$ 电机即 $25\sim 125\text{ Hz}$）**：主要由转子质量不平衡（$1\times f_r$ 突出）、联轴器不对中（$2\times f_r$ 轴向/径向突出）或地脚螺栓松动激发。普通消费级加速度计足以覆盖这一区间。
2. **中频滚动轴承故障特征频率区（$100\text{ Hz} \sim 1.5\text{ kHz}$）**：当滚动轴承（滚珠个数 $N_b$、滚珠直径 $d$、节圆直径 $D$、接触角 $\alpha$、轴转频 $f_r$）发生局部点蚀裂纹时，滚珠周期性碾过缺陷点激发四大运动学特征频率：

$$
\text{BPFO（外圈故障）} = \frac{N_b}{2} f_r \left( 1 - \frac{d}{D}\cos\alpha \right), \qquad \text{BPFI（内圈故障）} = \frac{N_b}{2} f_r \left( 1 + \frac{d}{D}\cos\alpha \right)
$$

$$
\text{BSF（滚动体自转）} = \frac{D}{2 d} f_r \left[ 1 - \left(\frac{d}{D}\cos\alpha\right)^2 \right], \qquad \text{FTF（保持架转频）} = \frac{1}{2} f_r \left( 1 - \frac{d}{D}\cos\alpha \right)
$$

3. **高频结构冲击共振区（$2\text{ kHz} \sim 10\text{ kHz}$）**：**在轴承剥落最早期，每一次微裂纹撞击的能量非常微弱，直接看低频 $\text{BPFO}$ 基频往往完全淹没在设备背景机械轰鸣声中**；但由于撞击脉冲极窄（微秒级），它会像小锤敲钟一样激起轴承座在 **$2\sim 8\text{ kHz}$ 处的固有高频机械谐振**！

> **硬件选型第一铁律**：千万不要拿消费级计步/姿态 IMU（如 `ADXL345` 或 `LSM6DS3`，有效机械平坦带宽仅 $400\sim 1600\text{ Hz}$、噪声密度高达 $150\sim 250\,\mu g/\sqrt{\text{Hz}}$）去做早期轴承与齿轮箱预测性维护！在 $3\text{ kHz}$ 以上信号早已衰减殆尽。工业无线振动节点必须选用**宽带低噪声专用工业 MEMS 振动传感器**，并搭配刚性安装：

| 器件型号 | $-3\text{ dB}$ 平坦频率带宽 | 输出采样率（ODR） / 接口 | 噪声密度 | 适用场景定位 |
| :--- | :--- | :--- | :--- | :--- |
| **ADI ADXL345**（消费级） | $\approx 0.8\sim 1.6\text{ kHz}$ | 最高 $3.2\text{ kHz}$ SPI | $\approx 290\,\mu g/\sqrt{\text{Hz}}$ | 仅限叶轮严重失衡、底脚松动等低频重度故障报警 |
| **ST IIS3DWB**（工业数字三轴） | **DC ～ $6.3\text{ kHz}$（平坦 $\pm 3\text{ dB}$）** | 固定 **$26.67\text{ kHz}$** SPI + 3 KB FIFO | **$75\,\mu g/\sqrt{\text{Hz}}$**（X/Y） | 无线电池供电三轴电机/泵轴承早期异常检测主力器件 |
| **ADI ADXL1002**（工业单轴） | **DC ～ $11\text{ kHz}$**（谐振 $21\text{ kHz}$） | 模拟输出（配 MCU 内部或外置 SAR ADC） | **$25\,\mu g/\sqrt{\text{Hz}}$** | 齿轮箱啮合高频冲击、气蚀与高速主轴精密包络解调 |

---

## 2. 端侧全链路架构：从 DMA 采样、定点频带压缩到 INT8 自编码器

直接把 $N = 1024$ 或 $2048$ 个时域原始采样点喂给一维卷积神经网络（1D-CNN）在 MCU 上既浪费几十 KB 激活内存，又对相位极其敏感。工业 TinyML 最紧凑、物理可解释性最强的数据流是**“确定性 DSP 频谱分箱特征提取 + 超轻量 INT8 全连接自编码器（或马氏距离模型）”**：

```
[IIS3DWB 26.7kHz SPI FIFO] ──DMA──► 1024点滑窗 x[n] (去直流均值 + Hann 窗抑制频谱泄漏)
                                           │
                                    CMSIS-DSP 实数 FFT (`arm_rfft_fast_f32` -> 513 个频点幅值平方)
                                           │
                        ┌──────────────────┴──────────────────┐
                        ▼                                     ▼
            [时域冲击统计量 4 维]                    [对数间隔频带能量积分 28 维]
         RMS, 峰值因子 Crest, 峭度 Kurtosis,        覆盖 20 Hz ~ 6.3 kHz, 取 10·log10(E_b + ε)
         包络解调均方根 Env-RMS                     压缩动态范围并增强微弱高频共振可见度
                        └──────────────────┬──────────────────┘
                                           ▼
                         [32 维特征向量 f] ──► Z-score 标准化 + INT8 对称仿射量化 q_in[32]
                                           │
                         [TFLite Micro / CMSIS-NN 自编码器: 32 -> 16 -> 6 -> 16 -> 32]
                                           │
                         重构误差 MSE = (1/32)‖f - f_hat‖² ──► EWMA 滑动滤波 > 阈值 γ_th ? ──► 触发告警
```

### 2.1 为什么用无监督自编码器（Autoencoder）而非有监督多分类？

真实工厂里**“健康运行数据俯拾皆是，真实故障损坏数据千金难求”**——不可能为了采集轴承抱死样本故意把产线主电机跑废。自编码器仅使用设备刚投运（或大修后）$3\sim 7$ 天的正常多负载特征向量 $\mathbf{f} \in \mathbb{R}^D$ 训练编码器 $E_\theta: \mathbb{R}^D \to \mathbb{R}^k$（瓶颈层维度 $k \ll D$，如 $D=32, k=6$）与解码器 $D_\phi: \mathbb{R}^k \to \mathbb{R}^D$，迫使瓶颈层只记住正常旋转谐波与背景传递函数的流形子空间。

当早期剥落激发出训练期从未见过的高频频带能量组合时，瓶颈投影无法无损还原该分量，重构均方误差（Anomaly Score）显著抬升：

$$
s(\mathbf{f}) = \frac{1}{D} \sum_{i=1}^{D} \left( \tilde{f}_i - \hat{f}_i \right)^2
$$

其中 $\tilde{f}_i = \frac{f_i - \mu_i}{\sigma_i}$ 为按健康集均值 $\mu_i$、标准差 $\sigma_i$ 归一化后的无量纲特征（**这一步至关重要**：若不归一化，幅值最大的 $25\text{ Hz}$ 转频基波一维就会独占 $95\%$ 的 MSE，高频轴承微弱能量变化再大也无法推动总分越限！）。告警门限通常整定为健康验证集重构误差的高分位统计界（如 $\gamma_{\text{th}} = \mu_s + 4 \sigma_s$ 或广义极值分布 $99.9\%$ 分位点），并叠加连续 $M$ 个时间窗的指数加权移动平均（EWMA）去抖。

### 2.2 INT8 仿射量化数学映射

为利用 Cortex-M4F / M33 的单周期 SIMD 乘累加指令（`__SMLAD`，一次指令并行算两对 8-bit/16-bit 乘加）并将权重体积压缩 $75\%$，浮点张量 $r$ 与有符号 8 位整数 $q \in [-128, 127]$ 按比例因子 $S$ 与零点 $Z$ 映射：

$$
q = \text{clip}\left( \left\lfloor \frac{r}{S} \right\rceil + Z, \, -128, \, 127 \right), \qquad \hat{r} = S \cdot (q - Z)
$$

---

## 3. 最小手算算例：轴承频率匹配、MCU 内存/算力账本与电池带宽收益

### 3.1 算例一：SKF 6205 深沟球轴承采样参数与频谱分辨率校验

某离心水泵由 $4$ 极异步电机驱动，额定转速 $n = 1770\text{ rpm}$（转频 $f_r = \frac{1770}{60} = 29.50\text{ Hz}$），支撑轴承型号为 **SKF 6205**（滚珠数 $N_b = 9$，滚珠直径 $d = 7.94\text{ mm}$，节圆直径 $D = 39.04\text{ mm}$，接触角 $\alpha = 0^\circ$）：

1. **核算四大故障特征频率**：
    几何比 $\frac{d}{D}\cos\alpha = \frac{7.94}{39.04} \times 1 = 0.2034$：
    - 外圈故障频率 $\text{BPFO} = \frac{9}{2} \times 29.50 \times (1 - 0.2034) = \mathbf{105.75\text{ Hz}}$；
    - 内圈故障频率 $\text{BPFI} = \frac{9}{2} \times 29.50 \times (1 + 0.2034) = \mathbf{159.75\text{ Hz}}$；
    - 滚珠自转频率 $\text{BSF} = \frac{39.04}{2 \times 7.94} \times 29.50 \times (1 - 0.2034^2) = \mathbf{69.51\text{ Hz}}$。
2. **采样率与 FFT 窗长选择**：
    为同时覆盖高达 $5\text{ kHz}$ 的轴承座高频冲击谐振带并分辨低频边带，将采样率降采样抽取至 $f_s = 12,800\text{ Hz}$（奈奎斯特上限 $6.4\text{ kHz}$），取窗长 $N = 1024$ 点：
    - 单帧采集时长 $T_{\text{win}} = \frac{1024}{12800} = 80.0\text{ ms}$（包含 $2.36$ 圈完整轴旋转）；
    - 频率栅格分辨率 $\Delta f = \frac{12800}{1024} = \mathbf{12.50\text{ Hz}}$，足以清晰分离转频（$29.5\text{ Hz}$）、$\text{BSF}$（$69.5\text{ Hz}$）、$\text{BPFO}$（$105.8\text{ Hz}$）与 $\text{BPFI}$（$159.8\text{ Hz}$）及其高次谐波簇。

### 3.2 算例二：STM32L476（$80\text{ MHz}$ Cortex-M4F）全流水线 SRAM / Flash / 耗时精确预算

对上述 `32 -> 16 -> 6 -> 16 -> 32` 全连接 INT8 自编码器做逐字节硬件资源审计：

1. **模型参数量与 Flash 体积**：
    - 各层权重连接数：$(32\times 16) + (16\times 6) + (6\times 16) + (16\times 32) = 512 + 96 + 96 + 512 = \mathbf{1,216\text{ 个 INT8 权重}}$（仅占 $1,216\text{ Bytes}$！）；
    - 各层 INT32 偏置（Bias）：$(16 + 6 + 16 + 32) \times 4\text{ B} = 280\text{ Bytes}$；加上特征均值/方差常数表（$32 \times 2 \times 4 = 256\text{ B}$）与 CMSIS-DSP 1024 点旋转因子表，整个算法模型加信号处理代码占用 Flash **不足 $28\text{ KB}$**。
2. **峰值 SRAM 内存账本（支持缓冲区时分复用）**：
    - 原始 16-bit DMA 双缓冲（或单帧静态窗）：$1024 \times 2\text{ B} = 2,048\text{ B}$；
    - `arm_rfft_fast_f32` 输入与就地输出工作缓冲：$1024 \times 4\text{ B} \times 2 = 8,192\text{ B}$；
    - TFLite Micro `tensor_arena`（仅需同时驻留相邻两层最大激活张量 $32 + 16 = 48\text{ B}$ 加运行时元数据）：分配 **$2,048\text{ B}$** 绰绰有余。
    - **全链路总峰值 SRAM = $2.0 + 8.0 + 2.0 = \mathbf{12.0\text{ KB}}$**，哪怕在仅有 $32\text{ KB}$ RAM 的入门级 Cortex-M0+/M4 上也能轻松运行。
3. **单次唤醒推理周期耗时与微安级平均功耗**：
    - $1024$ 点实数浮点 FFT（Cortex-M4F 硬件 FPU）：约 $42,000$ 时钟周期 $\approx \mathbf{0.53\text{ ms}}$；
    - 特征分箱 + $1,216$ 次 INT8 乘累加推理：$< 15,000$ 周期 $\approx \mathbf{0.19\text{ ms}}$；
    - 若节点每 **10 分钟（$600\text{ s}$）** 唤醒一次：开启传感器稳定 $20\text{ ms}$ + 采样 $80\text{ ms}$（采样期 MCU 进 Sleep 等 DMA 满中断，传感器+DMA 电流 $2.5\text{ mA}$）+ MCU 全速运算 $1.5\text{ ms}$（$8\text{ mA}$），异常未触发时每小时仅发 1 帧 $20\text{ Byte}$ LoRaWAN 心跳（$50\text{ ms} @ 38\text{ mA}$，折合每 10 分钟 $0.32\text{ mAs}$），其余 $599.9\text{ s}$ 深度休眠（$2.2\,\mu\text{A}$）：

        $$I_{\text{avg}} = \frac{(0.100\text{ s}\times 2.5\text{ mA}) + (0.0015\text{ s}\times 8.0\text{ mA}) + 0.32\text{ mAs} + (599.9\text{ s}\times 0.0022\text{ mA})}{600\text{ s}} = \frac{1.902\text{ mAs}}{600\text{ s}} = \mathbf{3.17\,\mu\text{A}}$$

    一枚 $2400\text{ mAh}$ 的 $\text{Li-SOCl}_2$（亚硫酸氯锂）工业电池可连续值守 **$> 10$ 年**！

---

## 4. 参考固件实现：CMSIS-DSP 频谱特征提取 + INT8 自编码器端侧推理

```c
#include <stdint.h>
#include <stdbool.h>
#include <math.h>
#include "arm_math.h"

#define FFT_LEN       1024
#define FEAT_DIM      32
#define NUM_BANDS     28

typedef struct {
    float    feat_mean[FEAT_DIM];
    float    feat_std[FEAT_DIM];
    float    in_scale;
    int32_t  in_zero_point;
    float    out_scale;
    int32_t  out_zero_point;
    float    ewma_score;
    float    alert_threshold;
} vib_tinyml_ctx_t;

/* 外部链接的 TFLite Micro / CMSIS-NN INT8 自编码器前向推理入口 */
extern void tflm_ae_invoke_int8(const int8_t in_q[FEAT_DIM], int8_t out_q[FEAT_DIM]);

static arm_rfft_fast_instance_f32 s_rfft;
static float s_hann_win[FFT_LEN];
static float s_fft_in[FFT_LEN];
static float s_fft_out[FFT_LEN];

void vib_pipeline_init(void) {
    arm_rfft_fast_init_f32(&s_rfft, FFT_LEN);
    for (int n = 0; n < FFT_LEN; n++) {
        s_hann_win[n] = 0.5f * (1.0f - arm_cos_f32(2.0f * PI * (float)n / (float)(FFT_LEN - 1)));
    }
}

/* 输入: 1024点加速度采样值 (单位: g), 输出: 是否触发持续异常告警 */
bool vib_evaluate_window(vib_tinyml_ctx_t *ctx, const float raw_g[FFT_LEN], float *out_raw_mse) {
    /* 1. 去除重力直流偏置并统计时域 RMS、峰值与四阶峭度 (Kurtosis) */
    float mean = 0.0f;
    arm_mean_f32(raw_g, FFT_LEN, &mean);

    float m2 = 0.0f, m4 = 0.0f, peak = 0.0f;
    for (int n = 0; n < FFT_LEN; n++) {
        float x = raw_g[n] - mean;
        float x2 = x * x;
        m2 += x2;
        m4 += x2 * x2;
        if (fabsf(x) > peak) peak = fabsf(x);
        /* 加 Hann 窗并补偿相干功率增益 1.633 */
        s_fft_in[n] = x * s_hann_win[n] * 1.633f;
    }
    m2 /= (float)FFT_LEN;
    m4 /= (float)FFT_LEN;

    float rms      = sqrtf(m2 + 1e-12f);
    float crest    = peak / (rms + 1e-6f);
    float kurtosis = m4 / (m2 * m2 + 1e-12f);

    /* 2. 执行 1024 点实数 FFT 计算单边功率谱 */
    arm_rfft_fast_f32(&s_rfft, s_fft_in, s_fft_out, 0);

    float feat[FEAT_DIM];
    feat[0] = rms;
    feat[1] = crest;
    feat[2] = kurtosis;

    /* 高频段 (2.0 kHz ~ 6.0 kHz, 对应 bin 160 ~ 480) 冲击总均方根能量 */
    float hf_sum = 0.0f;
    for (int k = 160; k < 480; k++) {
        float re = s_fft_out[2 * k];
        float im = s_fft_out[2 * k + 1];
        hf_sum += (re * re + im * im);
    }
    feat[3] = sqrtf(hf_sum / (float)(FFT_LEN * FFT_LEN) + 1e-12f);

    /* 3. 将 bin 2 ~ 505 划分为 28 个对数能量频带 (10 * log10 压缩动态范围) */
    const int bins_per_band = 18; /* 28 * 18 = 504 bins */
    for (int b = 0; b < NUM_BANDS; b++) {
        float band_pwr = 0.0f;
        int k_start = 2 + b * bins_per_band;
        for (int k = k_start; k < k_start + bins_per_band; k++) {
            float re = s_fft_out[2 * k];
            float im = s_fft_out[2 * k + 1];
            band_pwr += (re * re + im * im);
        }
        feat[4 + b] = 10.0f * log10f(band_pwr / (float)(FFT_LEN * FFT_LEN) + 1e-10f);
    }

    /* 4. Z-score 标准化并仿射量化至 INT8 输入张量 */
    int8_t q_in[FEAT_DIM], q_out[FEAT_DIM];
    float norm_feat[FEAT_DIM];
    for (int i = 0; i < FEAT_DIM; i++) {
        norm_feat[i] = (feat[i] - ctx->feat_mean[i]) / (ctx->feat_std[i] + 1e-6f);
        int32_t q = (int32_t)lrintf(norm_feat[i] / ctx->in_scale) + ctx->in_zero_point;
        if (q > 127)  q = 127;
        if (q < -128) q = -128;
        q_in[i] = (int8_t)q;
    }

    /* 5. 执行 INT8 自编码器前向重构并反量化计算 MSE */
    tflm_ae_invoke_int8(q_in, q_out);

    float mse = 0.0f;
    for (int i = 0; i < FEAT_DIM; i++) {
        float recon = ctx->out_scale * (float)((int32_t)q_out[i] - ctx->out_zero_point);
        float diff  = norm_feat[i] - recon;
        mse += diff * diff;
    }
    mse /= (float)FEAT_DIM;
    if (out_raw_mse) *out_raw_mse = mse;

    /* 6. EWMA 指数平滑抑制偶发管路水锤与叉车路过冲击误报 */
    ctx->ewma_score = 0.2f * mse + 0.8f * ctx->ewma_score;
    return (ctx->ewma_score > ctx->alert_threshold);
}
```

---

## 5. 现场失效边界与机械安装陷阱

1. **双面胶粘贴直接滤掉全部高频故障信号（Mounting Contact Resonance）**：传感器外壳质量 $m$ 与安装界面接触刚度 $k_m$ 构成一个机械二阶低通滤波器（谐振频率 $f_m = \frac{1}{2\pi}\sqrt{k_m / m}$）。
    - **海绵泡棉双面胶粘贴**：$f_m$ 跌至 **$400\sim 800\text{ Hz}$**，$2\sim 6\text{ kHz}$ 的轴承早期高频冲击在胶层内被完全阻尼吸收，再好的算法也成了瞎子！
    - **强磁吸座吸附在粗糙铸铁油漆面上**：平坦带宽约 $1.5\sim 2.5\text{ kHz}$，且可能激起磁座摇摆伪谐振峰。
    - **工业可靠部署规范（ISO 5348）**：要有效采集 $6\text{ kHz}$ 以上信号，无线传感器铝合金底座必须通过 **M6 / M8 双头螺柱刚性旋紧**在打磨平整的轴承座金属面上（或使用薄层氰基丙烯酸酯刚性环氧胶粘接在金属垫块上）。
2. **变频调速（VFD）工况切换引发全面误报**：工业风机水泵普遍挂在变频器下按需调速（如白天 $50\text{ Hz}$、夜间 $32\text{ Hz}$）。如果在 $50\text{ Hz}$ 定速样本上训练固定频率分箱的自编码器，夜间降频后正常转频谐波从第 3 分箱挪到第 2 分箱，模型会立刻报出极高重构误差！**对策**：从振动频谱主峰自估计实时瞬时转频 $\hat{f}_r$，在频域做**阶次重采样归一化（Order Normalization，横轴由 $\text{Hz}$ 变换为倍频阶次 $\text{Order} = f / \hat{f}_r$）**，或按转速区间在 Flash 中存放 3～4 套多工况归一化参数表（$\mu_i^{(m)}, \sigma_i^{(m)}$）。
3. **峭度（Kurtosis）的“晚期回落陷阱”**：早期单个点蚀坑产生稀疏尖锐脉冲，时域峭度从健康高斯白噪声的 $3.0$ 飙升至 $8\sim 15$；但当剥落扩展到整圈滚道布满麻点（即将卡死抱轴的最危险晚期！）时，冲击连成一片重新趋近连续高斯随机过程，**峭度反而会回落到 $3.2$ 附近看似恢复正常**，而此时总振动速度有效值（RMS）剧增。因此特征向量必须**同时融合总能量（RMS）与冲击形态（峭度 + 高频谱分箱）**，绝不能单独用峭度做唯一阈值。

---

## 参考文献

1. Randall, R. B., & Antoni, J., "Rolling Element Bearing Diagnostics—A Tutorial," *Mechanical Systems and Signal Processing*, vol. 25, no. 2, pp. 485–520, 2011.
2. ISO 20816-3:2022, *Mechanical Vibration — Measurement and Evaluation of Machine Vibration — Part 3: Industrial Machinery with a Power Rating Above 15 kW and Operating Speeds Between 120 r/min and 30 000 r/min*, International Organization for Standardization.
3. ISO 5348:2021, *Mechanical Vibration and Shock — Mechanical Mounting of Accelerometers*.
4. STMicroelectronics, *IIS3DWB: Ultra-Wide Bandwidth, Low-Noise, 3-Axis Digital Vibration Sensor Datasheet*, DS12930 Rev 3, 2021.
5. Lai, L., Suda, N., & Chandra, V., "CMSIS-NN: Efficient Neural Network Kernels for Arm Cortex-M CPUs," *arXiv:1801.06601*, Arm Research, 2018.
6. Banbury, C., Reddi, V. J., Lam, M., et al., "MLPerf Tiny Benchmark" (ToyADMOS Anomaly Detection Autoencoder Baseline on Cortex-M4), *Proceedings of NeurIPS Track on Datasets and Benchmarks*, 2021.
