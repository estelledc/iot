---
schema_version: '1.0'
id: tinyml-keyword-spotting-mcu
title: TinyML关键词唤醒在MCU上的实现
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - tinyml-mcu-deployment
  - mems-microphone-design
  - tflite-micro-model-optimization
tags:
  - 关键词唤醒
  - TinyML
  - KWS
  - MEMS麦克风
  - 低功耗音频
  - MCU
  - 边缘AI
---

# TinyML关键词唤醒在MCU上的实现

如果让一颗电池供电的智能传感器把 $16\text{ kHz}$、$16\text{-bit}$ 的原始音频流（$256\text{ kbps}$）24 小时不间断通过 Wi-Fi 或 BLE 传往云端做语音识别，仅射频持续发射就会消耗 $20\text{–}80\text{ mW}$ 功率，一节 $500\text{ mAh}$ 锂电池撑不过两天，还会把家庭或厂区的环境录音全程暴露在网络链路上。

**关键词唤醒（Keyword Spotting, KWS）**把“听出特定唤醒词或有限控制指令（如 2–35 个词条）”的前哨任务直接压进仅有几十至上百 KB SRAM 的微控制器（MCU）本地执行：常态下整套音频采集与神经网络推理仅消耗约 $0.3\text{–}3\text{ mW}$，只有在连续多帧高置信度命中目标词时，才通过中断唤醒高功耗主处理器或射频模组处理后续交互。

---

## 1. 从声波到张量：端到端音频 DSP 流水线与维度精算

在 MCU 上直接将 1 秒长的原始时域波形（$16{,}000$ 个采样点）喂给一维卷积网络，不仅感受野难以兼顾音素共振峰包络，第一层特征图的内存占用也会直接撑爆片上 SRAM。工业界与学术界（如 Zhang 等人的 *Hello Edge* 与 TFLite Micro `micro_speech`）统一采用**短时傅里叶变换（STFT）+ 对数梅尔频谱（Log-Mel Spectrogram）**将一维波形压缩为紧凑的二维时频张量：

```
MEMS 数字麦克风 (PDM 1.024MHz 或 I2S)
   │  硬件 DFSDM/I2S + DMA 双缓冲
   ▼
16 kHz / 16-bit PCM 时域音频流 (1 秒滑窗 = 16,000 点)
   │  分帧: 窗长 L = 30 ms (480 点), 帧移 S = 20 ms (320 点), Hann 窗
   ▼
49 帧短时片段 [49, 480] ──► 补零至 512 点实数 FFT (arm_rfft_fast_q15 / f32)
   │  取前 N_FFT/2 + 1 = 257 个正频率幅值平方 |X[t, k]|^2
   ▼
功率谱 [49, 257] ──► 乘以预计算稀疏三角 Mel 滤波器组矩阵 [257, 40]
   │  取自然对数 log(E + eps) 并仿射量化至 int8 [-128, 127]
   ▼
二维输入特征张量 [1, 49, 40, 1] (仅 1,960 Bytes!) ──► INT8 DS-CNN 推理
```

### 1.1 关键张量维度的精确推导（避开常见 FFT 截断错误）

初学者在复现 KWS 前端时最容易算错两个硬件约束数字——**时间帧数 $T_{\text{frames}}$** 与 **FFT 点数 $N_{\text{FFT}}$**：

1. **时间帧数计算**：设滑动音频窗口总时长 $T_{\text{win}} = 1000\text{ ms}$（$16{,}000$ 点），单帧窗长 $L = 30\text{ ms}$（覆盖单个稳定音素短时平稳段，对应 $0.030 \times 16{,}000 = 480$ 个采样点），相邻两帧步进（Stride / Hop）$S = 20\text{ ms}$（$320$ 点，帧间重叠 $10\text{ ms}$）：

    $$
    T_{\text{frames}} = \left\lfloor \frac{T_{\text{win}} - L}{S} \right\rfloor + 1 = \left\lfloor \frac{1000 - 30}{20} \right\rfloor + 1 = 48 + 1 = 49\text{ 帧}
    $$

    （若帧移改为 $S = 10\text{ ms}$、窗长 $25\text{ ms}$ 或补齐首尾，则输出为 $98\text{–}99$ 帧；训练脚本与 MCU C 固件的 `L`、`S` 哪怕差 $1\text{ ms}$，输入张量形状就会直接错位！）
2. **FFT 点数选择**：由于 $30\text{ ms}$ 单帧含 **480 个采样点**，大于 $2^8 = 256$，**绝不能用 256 点 FFT**（否则每帧后 $14\text{ ms}$ 音频被硬截断丢失），必须右侧补 32 个零后执行 **$N_{\text{FFT}} = 512$ 点实数快速傅里叶变换（RFFT）**，频率分辨率为 $\Delta f = 16{,}000 / 512 = 31.25\text{ Hz}$，共产生 $512 / 2 + 1 = 257$ 个非负频率谱线。
3. **梅尔（Mel）频率映射与稀疏查表加速**：人耳对低频音高变化敏感、对高频迟钝，赫兹频率 $f$ 到梅尔刻度 $m(f)$ 的非线性映射定义为：

    $$
    m(f) = 2595 \log_{10}\!\left(1 + \frac{f}{700}\right)
    $$

    在 $[f_{\text{min}}, f_{\text{max}}] = [20\text{ Hz}, 7600\text{ Hz}]$ 对应的梅尔区间内等距划分 $M = 40$ 个重叠三角形带通滤波器 $H_m[k]$。由于每个三角形滤波器仅在少数相邻 FFT 谱线 $k \in [k_{m,\text{start}}, k_{m,\text{end}}]$ 上非零，MCU 固件中绝不存储 $257 \times 40 = 10{,}280$ 个元素的稠密矩阵，而是将非零权重及起始索引 `(start_bin, count)` 预编译进 Flash 常量数组，使单帧 Mel 投影仅需约 $300$ 次乘累加（MAC），在 $80\text{ MHz}$ Cortex-M4 上单帧前端提取总耗时 $< 0.45\text{ ms}$。
4. **增量特征缓存（Feature Ring Buffer）**：当系统以每 $20\text{ ms}$ 产生一列新 `int8[40]` 特征、每 $100\text{ ms}$（即每新增 5 帧）触发一次推理时，**不需要重算过去 $1\text{ s}$ 的全部 49 帧 FFT**！只需在环形特征缓冲区中保留旧的 44 帧，仅对新采集的 5 个 $20\text{ ms}$ 步进计算 5 次 RFFT + Log-Mel，把前端 DSP 算力开销直接砍掉 $44 / 49 \approx 89.8\%$。

---

## 2. 轻量级声学网络：为什么 DS-CNN 统治了 MCU 端 KWS

### 2.1 标准卷积 vs 深度可分离卷积（DS-CNN）算力账本

对尺寸为 $H \times W$、输入通道 $C_{\text{in}}$ 的时频特征图，用 $C_{\text{out}}$ 个 $K_h \times K_w$ 卷积核提取局部共振峰轨迹（步幅为 1）：
- **标准二维卷积（Conv2D）**单层乘累加次数（MACs）与权重参数量为：

    $$
    \mathrm{MAC}_{\text{std}} = H \cdot W \cdot C_{\text{in}} \cdot C_{\text{out}} \cdot K_h \cdot K_w, \qquad P_{\text{std}} = C_{\text{in}} \cdot C_{\text{out}} \cdot K_h \cdot K_w
    $$

- **深度可分离卷积（Depthwise Separable Conv）**将其拆解为两步：先对每个输入通道独立做 $K_h \times K_w$ 空间滤波（Depthwise Conv），再用 $1 \times 1$ 逐点卷积（Pointwise Conv）跨通道线性组合：

    $$
    \mathrm{MAC}_{\text{ds}} = H \cdot W \cdot C_{\text{in}} \cdot \left(K_h \cdot K_w + C_{\text{out}}\right), \qquad \frac{\mathrm{MAC}_{\text{ds}}}{\mathrm{MAC}_{\text{std}}} = \frac{1}{C_{\text{out}}} + \frac{1}{K_h K_w}
    $$

**手算算例**：取 Zhang 等人 *Hello Edge* 中经典的 **DS-CNN-S** 中间层配置：特征图空间尺度经首层步幅 $(2,2)$ 下采样后为 $H \times W = 25 \times 20$，通道数 $C_{\text{in}} = C_{\text{out}} = 64$，卷积核 $K_h \times K_w = 3 \times 3$：
- 标准 Conv2D：参数量 $P_{\text{std}} = 64 \times 64 \times 9 = 36{,}864$（INT8 占 $36\text{ KB}$），算力 $\mathrm{MAC}_{\text{std}} = 25 \times 20 \times 36{,}864 = 18.43\text{ MMAC}$；
- DS-Conv2D：参数量 $P_{\text{ds}} = 64 \times 9 + 64 \times 64 = 576 + 4096 = 4{,}672$（INT8 仅占 **$4.56\text{ KB}$**），算力 $\mathrm{MAC}_{\text{ds}} = 25 \times 20 \times 4{,}672 = 2.336\text{ MMAC}$。
- **压缩比**：单层参数量与算力同时下降为原来的 $\frac{1}{64} + \frac{1}{9} = 0.1267$（即**缩减 $7.89$ 倍**）！

### 2.2 Google Speech Commands 12 类基准实测对比

在标准的 Google Speech Commands 数据集（10 个指令词 `yes, no, up, down, left, right, on, off, stop, go` + `silence` 静音类 + `unknown` 未知干扰词类，共 12 类）上，Zhang 等人（arXiv:1711.07128, Table 2 & Table 4）在 ARM Cortex-M7 / Cortex-M4 约束下的代表性架构权衡如下：

| 模型架构 | 参数量 / INT8 权重约值 | 单次推理乘累加 (MACs) | GSC 12 类测试准确率 | 架构特征与部署评价 |
|----------|------------------------|-----------------------|---------------------|--------------------|
| **DNN (3 层全连接)** | $\sim 80\text{ K}$ ($\sim 80\text{ KB}$) | $\sim 0.08\text{ M}$ | $84.6\%$ | 算力极低但丢失时频平移不变性，时间稍一偏移即漏检 |
| **CNN-Trad-fpool3** | $\sim 276\text{ K}$ ($\sim 276\text{ KB}$) | $\sim 25.3\text{ M}$ | $90.7\%$ | 传统二维卷积，MAC 过大，低主频 M4 单次推理超 $100\text{ ms}$ |
| **CRNN / Basic-GRU** | $\sim 60\text{–}90\text{ K}$ | $\sim 3.0\text{–}5.8\text{ M}$ | $93.5\%\text{–}94.0\%$ | 支持帧级流式递推，但门控激活查表开销比整数卷积慢 |
| **DS-CNN-S (Small)** | **$23.7\text{ K}$ ($\sim 24\text{ KB}$)** | **$2.70\text{ M}$** | **$94.4\%$** | **MLPerf Tiny KWS 标准基准模型**，Cortex-M4 @ $80\text{ MHz}$ + CMSIS-NN 推理约 $12\text{–}18\text{ ms}$ |
| **DS-CNN-M (Medium)** | $138\text{ K}$ ($\sim 138\text{ KB}$) | $9.90\text{ M}$ | $94.9\%$ | 适合 $256\text{ KB}+$ SRAM 平台追求更低误唤醒率 |
| **TC-ResNet8** (Choi et al., 2019) | $\sim 66\text{ K}$ ($\sim 66\text{ KB}$) | $\sim 1.07\text{ M}$ | $96.1\%$ | 沿时间轴做一维因果/残差卷积（把 40 维 Mel 当通道），MAC 更省、响应更快 |

---

## 3. 流式后处理：误唤醒（FAR）与漏唤醒（FRR）抑制算法

在真实客厅或车间里，模型以每 $\Delta t_{\text{hop}} = 100\text{ ms}$ 输出一次 12 维 Softmax 概率向量 $\mathbf{p}^{(t)} \in [0, 1]^{12}$。如果只要某一帧 $p_k^{(t)} > 0.7$ 就立刻触发唤醒，电视机对白里的相似音节会让设备每小时误触发几十次，且用户每说一次唤醒词会在连续 5–7 个滑动窗口内重复触发多次。

量产固件（如 TFLite Micro `RecognizeCommands` 模块）采用**滑动窗口后验均值平滑 + 锁定抑制期（Suppression Window）**状态机：

1. **时间滑动平均**：维护最近 $W$ 次推理输出（例如 $W = 5$，跨度 $500\text{ ms}$）的历史队列，计算第 $k$ 个关键词的平均后验得分：

    $$
    \bar{p}_k(t) = \frac{1}{W} \sum_{i=0}^{W-1} p_k^{(t - i)}
    $$

2. **阈值触发与不应期锁定**：仅当非静音/非未知的目标词满足 $\bar{p}_{k^\ast}(t) \ge \tau_{\text{th}}$（典型值 $\tau_{\text{th}} \in [0.75, 0.88]$），且距离上一次成功唤醒已超过不应期 $T_{\text{suppress}}$（典型值 $1200\text{–}1500\text{ ms}$）时，才发出唯一一次唤醒事件并清空历史窗口。

```c
#include <stdint.h>
#include <stdbool.h>

#define NUM_CLASSES      12
#define IDX_SILENCE      0
#define IDX_UNKNOWN      1
#define SMOOTH_WIN       5      /* 5 次推理滑窗平滑 (5 x 100ms = 500ms) */
#define SUPPRESS_MS      1500U  /* 触发后 1.5 秒不应期，防止单次发音重复唤醒 */
#define THRESHOLD_Q7     102    /* INT8 输出 [-128,127] 映射概率: -128 + 0.90*255 ≈ 102 */

typedef struct {
    int8_t   history[SMOOTH_WIN][NUM_CLASSES];
    uint8_t  head;
    uint8_t  count;
    uint32_t last_trigger_ms;
} kws_smoother_t;

/* 输入 TFLite Micro INT8 Softmax 输出层 scores[-128..127]，返回命中类别索引或 -1 */
int kws_postprocess(kws_smoother_t *st, const int8_t scores[NUM_CLASSES], uint32_t now_ms) {
    for (int c = 0; c < NUM_CLASSES; c++) {
        st->history[st->head][c] = scores[c];
    }
    st->head = (st->head + 1U) % SMOOTH_WIN;
    if (st->count < SMOOTH_WIN) {
        st->count++;
        return -1; /* 历史窗口尚未填满 */
    }

    int best_cls = -1;
    int32_t best_avg = -128;
    for (int c = 0; c < NUM_CLASSES; c++) {
        int32_t sum = 0;
        for (uint8_t i = 0; i < SMOOTH_WIN; i++) {
            sum += st->history[i][c];
        }
        int32_t avg = sum / (int32_t)st->count;
        if (avg > best_avg) {
            best_avg = avg;
            best_cls = c;
        }
    }

    /* 过滤静音与 unknown 类，检查平滑置信度阈值与不应期 */
    if (best_cls > IDX_UNKNOWN && best_avg >= THRESHOLD_Q7) {
        if ((now_ms - st->last_trigger_ms) >= SUPPRESS_MS) {
            st->last_trigger_ms = now_ms;
            st->count = 0; /* 清空滑窗防止尾音二次触发 */
            return best_cls;
        }
    }
    return -1;
}
```

---

## 4. SRAM 内存预算与电池续航功耗核算

以一颗 **STM32L476RG**（Cortex-M4F @ $80\text{ MHz}$，$128\text{ KB}$ SRAM，$1\text{ MB}$ Flash，$3.3\text{ V}$ 供电）搭配低功耗数字/模拟 MEMS 麦克风部署 INT8 DS-CNN-S 为例，逐项拆解真实物理开销：

### 4.1 片上 SRAM 峰值分配账本（总计约 $46\text{ KB} \ll 128\text{ KB}$）

| 内存区域 | 精确尺寸计算 | 字节数 | 说明 |
|----------|--------------|--------|------|
| DMA 音频乒乓缓冲 | $2 \times 320\text{ samples} \times 2\text{ B}$ | $1{,}280\text{ B}$ | 每 $20\text{ ms}$ 触发一次半满/全满中断 |
| FFT 工作缓冲与窗函数 | $512 \times 2\text{ B} \times 2$ | $2{,}048\text{ B}$ | Q15 定点 RFFT 输入与临时频谱复数数组 |
| Log-Mel 环形特征图 | $49 \times 40 \times 1\text{ B}$ | $1{,}960\text{ B}$ | 保存最近 $1\text{ s}$ 的 INT8 时频特征 |
| **TFLite Micro Tensor Arena** | 首层 $[25, 20, 64]$ 双张量峰值 + 算子暂存区 | $\sim 32{,}768\text{ B}$ | 权重留在 Flash 原地读取，SRAM 仅存并发活跃激活层 |
| 系统栈、后处理与驱动状态 | 主栈 `4 KB` + 状态结构 | $\sim 8{,}192\text{ B}$ | 零 `malloc` 堆分配，长期运行绝无碎片 |

### 4.2 硬件 VAD + 占空比休眠的电流手算算例

假设采用三种驻留架构运行在 $500\text{ mAh}$ 电池上（MCU 运行态电流 $I_{\text{run}} = 8.8\text{ mA}$ @ $80\text{ MHz}$，Stop/Sleep 等待 DMA 态电流 $I_{\text{sleep}} = 0.25\text{ mA}$）：

1. **方案 A（无休眠空转 + 普通数字麦克风 $I_{\text{mic}} = 0.65\text{ mA}$）**：CPU 始终不睡，$I_{\text{avg}} = 8.8 + 0.65 = 9.45\text{ mA}$，续航仅为 $500 / 9.45 \approx 52.9\text{ 小时}$（约 $2.2$ 天）。
2. **方案 B（$100\text{ ms}$ 占空比推理，无硬件 VAD）**：每 $100\text{ ms}$ 周期内，增量计算 5 帧 FFT 耗时 $2.2\text{ ms}$ + DS-CNN-S 推理耗时 $14.8\text{ ms}$，合计 CPU 活跃时间 $t_{\text{act}} = 17\text{ ms}$（占空比 $D_{\text{cpu}} = 17\%$），其余 $83\text{ ms}$ CPU 休眠由 DMA 收音：

    $$
    I_{\text{avg,B}} = I_{\text{mic}} + D_{\text{cpu}} I_{\text{run}} + (1 - D_{\text{cpu}}) I_{\text{sleep}} = 0.65 + 0.17 \times 8.8 + 0.83 \times 0.25 \approx 2.35\text{ mA}
    $$

    功耗立降 **75%**，续航延长至 $212\text{ 小时}$（约 $8.8$ 天）。
3. **方案 C（带声学活动检测 Wake-on-Sound 的超低功耗 MEMS 麦克风，如 TDK InvenSense ICS-41350 / Vesper VM3011）**：环境处于安静状态（占全天 $85\%$ 时间，$p_{\text{voice}} = 0.15$）时，麦克风自体监听电流仅 $I_{\text{mic,wos}} = 0.02\text{ mA}$（$20\text{ }\mu\text{A}$），MCU 处于深度 Stop2 模式（$I_{\text{stop2}} = 0.005\text{ mA}$）；仅当声压级突破阈值触发硬件中断唤醒 MCU 后，才进入方案 B 的 $2.35\text{ mA}$ 推理态：

    $$
    I_{\text{avg,C}} = (1 - p_{\text{voice}})(0.020 + 0.005) + p_{\text{voice}} \times 2.35 = 0.85 \times 0.025 + 0.15 \times 2.35 \approx 0.374\text{ mA}
    $$

    整机平均电流压入 **$374\text{ }\mu\text{A}$**（在 $3.3\text{ V}$ 下约 $1.23\text{ mW}$），同一块 $500\text{ mAh}$ 电池续航跃升至 $1337\text{ 小时}$（**约 55.7 天**）。注意其工程代价：硬件声压唤醒需要 $15\text{–}40\text{ ms}$ 起振与时钟恢复时间，若唤醒词首个辅音极轻（如清塞音/擦音），会削掉词头前两帧导致识别率下降，需在麦克风内部或环形 FIFO 硬件缓存前导帧，或者选用带前置静音缓冲的唤醒词设计。

---

## 5. 真实部署失效边界

1. **`unknown` 负样本分布失配导致现场误唤醒暴增**：仅用 Google Speech Commands 原生其余 25 个英文单词训练 `unknown` 类的模型，放到有水流声、键盘敲击声或中文连续广播的房间里，Softmax 会因闭合世界假设对未见过的宽带冲击噪声给出 $> 0.99$ 的伪高置信度。量产训练必须将目标环境实录底噪、日常负样本语音（比例 $\ge 5:1$）混入 `unknown` 类，并在前端加入信噪比 $0\text{–}15\text{ dB}$ 随机混叠增强。
2. **麦克风腔体声学频响失配**：训练数据集大多采自手机高品质驻极体/MEMS 麦克风，而物联网外壳若在麦克风声孔处贴了过厚防水透气膜（如 IP67 ePTFE 膜）或气密硅胶套尺寸设计不当，会在 $2.5\text{–}4\text{ kHz}$ 引入强烈亥姆霍兹谐振峰或高频衰减，使实测准确率从 $94\%$ 跌至 $70\%$ 以下。定型外壳后必须通过实机声孔采集微调（Fine-tune）校准集。
3. **远场混响极限（$> 2.5\text{ m}$）**：单麦克风无波束成形与回声消除（AEC）的 MCU KWS 在近讲（$< 1\text{ m}$，信噪比 $> 10\text{ dB}$）下表现稳健；一旦距离拉远至 $3\text{–}5\text{ m}$ 且设备自身扬声器正在播放音乐，房间混响（$RT_{60} > 0.5\text{ s}$）会把相邻音素能量涂抹进后续 20 帧 Mel 频谱，此时单靠 30 KB 级 DS-CNN 无法解混，必须升级双麦自适应滤波 + 回声消除 DSP 前端。

---

## 参考文献

1. Zhang, Y., Suda, N., Lai, L., & Chandra, V. (2017). *Hello Edge: Keyword Spotting on Microcontrollers*. arXiv:1711.07128.
2. Warden, P. (2018). *Speech Commands: A Dataset for Limited-Vocabulary Speech Recognition*. arXiv:1804.03209.
3. Choi, S., Seo, S., Shin, B., Byun, H., Kersner, M., Kim, B., Kim, D., & Ha, S. (2019). *Temporal Convolution for Real-Time Keyword Spotting on Mobile Devices* (TC-ResNet). Proceedings of Interspeech 2019, pp. 3372–3376.
4. Banbury, C., Reddi, V. J., Torelli, P., Holleman, J., Jeffries, N., Kiraly, C., Montino, P., Kanter, D., Ahmed, S., Pau, D., et al. (2021). *MLPerf Tiny Benchmark*. Proceedings of NeurIPS Track on Datasets and Benchmarks (arXiv:2106.07597).
5. Lai, L., Suda, N., & Chandra, V. (2018). *CMSIS-NN: Efficient Neural Network Kernels for Arm Cortex-M CPUs*. arXiv:1801.06601.
