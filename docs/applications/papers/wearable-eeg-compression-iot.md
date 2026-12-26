---
schema_version: '1.0'
id: wearable-eeg-compression-iot
title: 可穿戴设备 EEG 深度学习模型复杂度压缩
layer: 7
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - wearable-sensors
  - iomt-health-monitoring
  - model-compression-edge
tags:
  - Wearable IoT
  - EEG
  - Model Compression
  - Healthcare
  - Edge AI
target_paper:
  title: "Reducing the Complexity of Deep Learning Models for EEG Analysis on Wearable Devices"
  authors:
    - Farough Shayeste Roodi
    - Parham Zilouchian Moghaddam
    - Mahdi Mohammadi-nasab
    - Mehdi Modarressi
    - Mostafa Ersali Salehi Nasab
    - Masoud Daneshtalab
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2606.12742v4
---
# 可穿戴设备 EEG 深度学习模型复杂度压缩

院外癫痫发作实时预警需要受试者日常连续佩戴脑电（Electroencephalogram, EEG）设备，但临床标准 10-20 系统头帽多达 20 个以上双极导联通道，湿电极佩戴繁琐且多通道模拟前端（AFE）功耗极高；与此同时，在大型临床脑电库上表现优异的混合深度神经网络（如 ResNet-LSTM）仅单精度浮点（FP32）权重就占用 **$15.75\text{ MB}$** 存储，远超常规低功耗穿戴处理器片上缓存预算。更棘手的是，如果照搬视觉模型的常规做法直接对全网统一做 8-bit 整数量化（INT8），微伏级（$10\text{–}100\,\mu\text{V}$）脑电棘慢波特征会被量化噪声彻底抹平，分类性能直接崩溃。

Roodi 等人在 `arXiv:2606.12742v4` 中针对可穿戴癫痫发作检测展开了系统性的**软硬件协同复杂度压缩研究**：在最大公开临床癫痫脑电数据集 **TUSZ（Temple University Hospital Seizure Corpus）** 上对比多种时空架构后，揭示了混合网络中**前端卷积层（CNN）与后端循环层（LSTM）对位宽量化的极端非对称敏感性**，定位出 CNN 精度的 **13-bit 临界悬崖**，并结合导联电极裁剪（从 20 通道压降至 8 通道 / 10 电极），给出了精度损失控制在 $1\%$ 以内、模型体积缩减约 $3\times$、推理提速约 $5\times$ 的可穿戴部署方案 [1]。

---

## 1 输入信号规格与骨干架构选型

### 1.1 TUSZ 脑电输入张量定义（L1 → L5）

论文采用 **TUSZ** 数据集 [2] 进行训练与跨患者评估，原始信号预处理与分窗流水线严格对应可穿戴前端采集流：
- **导联拓扑与采样率**：基线采用临床标准 TCP（Temporal Central Parasagittal）双极蒙太奇导联，共 $C = 20$ 个差分通道，统一重采样至 $f_s = 200\text{ Hz}$（覆盖脑电 $\delta/\theta/\alpha/\beta/\gamma$ 节律及 $0.5\text{–}70\text{ Hz}$ 癫痫棘波有效频带）。
- **时间窗切分**：按 $W = 4\text{ s}$ 滑动窗口截取样本，单窗时间步数 $T = f_s \times W = 200 \times 4 = 800$。
- **模型输入张量**：$\mathbf{X} \in \mathbb{R}^{1 \times 20 \times 800}$（通道维 $20$，时间维 $800$）。

### 1.2 时空混合骨干架构对比

作者在统一 TUSZ 基准上横向评测了 ChronoNet、ResNet18、2D-CNN-LSTM、ResNet-GRU、ResNet-BiLSTM 与 **ResNet-LSTM** 六种主流深度架构。最终选定 **ResNet-LSTM** 作为可穿戴压缩基线（FP32 基线 **AUROC = $90.39\%$**，权重体积 **$15.75\text{ MB}$**），原因在于其结构职责清晰解耦：

```text
输入 EEG 窗 X ∈ R^(1 × C × 800)   [基线 C=20 通道; 裁剪后 C=8 通道 (10 物理电极)]
       │
       ▼
┌──────────────────────────────────────────────────────────┐
│ 前端空间-频谱特征提取器：ResNet (残差卷积块)             │
│  提取跨导联空间相关性与局部高频棘波/尖慢复合波形态特征   │
│  【量化高敏感区：临界位宽 13-bit；通用芯片取 16-bit】    │
└──────────────────────────────┬───────────────────────────┘
                               ▼ 帧级嵌入序列
┌──────────────────────────────────────────────────────────┐
│ 后端时序动态聚合器：LSTM (长短期记忆循环层)              │
│  建模数秒跨度内的发作起始节律演化与上下文状态转移        │
│  【量化低敏感区：直接压至 8-bit 几乎零精度损失】         │
└──────────────────────────────┬───────────────────────────┘
                               ▼
                    全连接分类头 ──► 癫痫发作概率 (AUROC)
```

---

## 2 两大压缩机制与不跳步算例分析

### 2.1 机制一：CNN 与 LSTM 的非对称位宽量化（Mixed-Precision PTQ）

论文基于训练后动态量化（PTDQ）与静态量化（PTSQ），将浮点权重/激活 $w \in [w_{\min}, w_{\max}]$ 映射为 $b$ 比特定点整数 $q$：

$$
\Delta = \frac{w_{\max} - w_{\min}}{2^b - 1}, \qquad q = \operatorname{clip}\!\left(\left\lfloor \frac{w}{\Delta} \right\rceil + z,\; -2^{b-1},\; 2^{b-1}-1\right)
$$

均匀量化引入的等效加性量化噪声方差为 $\sigma_q^2 = \frac{\Delta^2}{12} \propto 2^{-2b}$——每减少 $1\text{ bit}$，量化步长 $\Delta$ 翻倍、噪声功率放大 $4\times$（信噪比下降 $6.02\text{ dB}$）。

论文逐模块拆解量化位宽时发现了极其鲜明的**非对称坍塌现象** [1]：

| 量化配置方案 | 前端 ResNet (CNN) 位宽 | 后端 LSTM 位宽 | TUSZ 实测 AUROC | 权重体积 | 结果物理机制诊断 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **FP32 全精度基线** | 32-bit | 32-bit | **$90.39\%$** | $15.75\text{ MB}$ | 未压缩参考上界 |
| **仅量化后端 LSTM** | 32-bit | **8-bit** | **$90.38\%$** | — | 仅掉 $0.01\%$；LSTM 的 $\tanh/\sigma$ 饱和门控天然抑制了权重微扰放大 |
| **仅量化前端 CNN** | **8-bit** | 32-bit | **$60.80\%$** | — | **暴跌 $29.59$ 个百分点**（接近随机猜测 $50\%$）！ |
| **细粒度位宽扫描拐点** | **13-bit** | 8-bit | $\approx 90.3\%$ | 定制硬件最优 | 扫描 $10\text{–}16\text{ bit}$ 发现：$\ge 13\text{ bit}$ 退化可忽略，$<13\text{ bit}$ 误差陡增 |
| **通用处理器混合精度** | **16-bit** | **8-bit** | $\approx 90.3\%$（损失可忽略） | **$6.40\text{ MB}$** | 适配标准字节对齐指令集，**存储体积直降 $59.4\%$** |

**为什么前端 8-bit CNN 会崩到 $60.80\%$？**
头皮原始 EEG 中常常混有幅值高达数百微伏的眨眼电（EOG）、咬肌肌电（EMG）与基线漂移，而真正决定癫痫判别的局灶棘波幅值可能仅有 $20\text{–}50\,\mu\text{V}$。前端首层与浅层残差卷积核必须在高动态范围背景中做精细带通与空间差分滤波；当位宽压到 $8\text{ bit}$（仅 $256$ 个量化台阶）时，大动态范围迫使步长 $\Delta$ 变粗，微弱棘波特征在进入后端时序网络前就已被死区截断。当位宽恢复到 $13\text{ bit}$（$8192$ 个量化台阶）时，量化步长缩小 $2^{5} = 32\times$，量化噪声方差骤降 $1024\times$（$+30.1\text{ dB}$），足以完整保留棘慢波形态。

**软硬件落地分野**：ARM Cortex-M / RISC-V 等通用微控制器寄存器与 SIMD 总线只原生支持 $8\text{ bit}$、$16\text{ bit}$、$32\text{ bit}$ 字节对齐运算，跑 $13\text{ bit}$ 反而需要软件移位解包而变慢，因此**软件部署最优解是 `16-bit CNN + 8-bit LSTM`（$6.40\text{ MB}$）**；若设计专用可穿戴 FPGA 或超低功耗 ASIC 加速器，则可直接按 **13-bit 乘法器与片上总线**综合硬件，在门级进一步省下约 $18.8\%$ 的位宽面积与翻转功耗。

### 2.2 机制二：导联通道裁剪（Electrode Reduction）与端到端带宽手算

压缩权重只解决了片上计算问题，可穿戴头带最大的物理痛点是**电极数量**——没人愿意戴着满头 20 多根导线的头帽出门，且每增加一路脑电通道就要多配一路低噪声仪表放大器（INA）和 $\Sigma\Delta$ ADC（例如单颗 8 通道医疗脑电前端 ADS1299 典型功耗约 $40\text{ mW}$，20 通道往往需要 3 颗级联，模拟前端静态功耗突破 $100\text{ mW}$）。

作者依据国际 10-20 系统的解剖覆盖互补性，将输入双极通道从 **$20$ 通道裁剪至 $8$ 通道（仅需 $10$ 个物理电极）**，即只保留原始输入数据的 **$40\%$** [1]。我们来手算这一步在采集、内存与推理三条链路上的定量收益：

1. **单窗输入张量与采集流量账本**：
   - 裁剪前（$C=20$，FP32 输入）：

$$
M_{\text{in, base}} = 1 \times 20 \times 800 \times 4\text{ B} = 64{,}000\text{ B} = 62.5\text{ KB/窗}
$$

   - 裁剪 + 16-bit 定点输入后（$C=8$，INT16/FP16 输入）：

$$
M_{\text{in, opt}} = 1 \times 8 \times 800 \times 2\text{ B} = 12{,}800\text{ B} = 12.5\text{ KB/窗}
$$

   输入缓冲区与片外 DMA 搬运字节数直接缩减为原来的 **$1/5$（降低 $80\%$）**；同时模拟前端可由 3 颗 8 通道 AFE 缩减为 **单颗 8 通道 AFE**，L1 采集功耗同步砍半以上。
2. **检测精度代价核对**：
   在通道数削减 $60\%$ 后，TUSZ 最优配置下的 **AUROC 仅从基线 $90.39\%$ 微降至 $89.23\%\text{–}89.68\%$**（绝对降幅约 $0.7\text{–}1.1$ 个百分点）。
3. **联合优化综合收益**：
   将非对称混合精度量化与输入导联裁剪联合启用后，原论文实测最终部署模型实现**约 $3\times$ 模型体积压缩**与**约 $5\times$ 推理执行加速**，而整体准确率损失严格控制在 **$<1\%$** 以内 [1]。

---

## 3 放进 IoT 八层全栈的跨层意义

- **L1 感知与硬件层（[`wearable-sensors`](../../foundation/papers/wearable-sensors.md)）**：证明了算法层特征冗余度分析可以反哺硬件传感器减配——从 20 通道湿电极临床帽收敛为 10 电极便携发带/耳周架，直接决定了单芯片 8 通道 AFE 选型与电池体积下界。
- **L5 边缘智能与模型压缩层（[`model-compression-edge`](../../intelligence/papers/model-compression-edge.md)）**：打破了“端侧部署一律无脑全网 INT8 PTQ”的经验教条，给出了生理微弱信号混合网络“**浅层高动态滤波保位宽（16-bit / 13-bit ASIC）、深层门控时序压位宽（8-bit）**”的通用分层量化准则。
- **L7 医疗健康应用层（[`iomt-health-monitoring`](iomt-health-monitoring.md)）**：把连续癫痫监测从院内视频脑电病房（EMU）推向院外长程可穿戴监护。

---

## 4 真实失效边界与工程局限

1. **$6.4\text{ MB}$ 仍超出超轻量纯 MCU 片上 Flash 上限**：
   尽管模型从 $15.75\text{ MB}$ 压到了 $6.4\text{ MB}$，但典型蓝牙穿戴 MCU（如 Nordic nRF52840 仅有 $1\text{ MB}$ Flash / $256\text{ KB}$ SRAM，STM32U5 约 $2\text{–}4\text{ MB}$ Flash）仍装不下 $6.4\text{ MB}$ 权重。实际硬件必须选用带外部 Octal-SPI PSRAM/Flash 的穿戴级应用处理器（如腕带/头带级 Cortex-A SoC 或带大容量存储的边缘 AI 协处理器），或者在此基础上进一步叠加通道结构化剪枝与知识蒸馏才能塞进纯 MCU 片上存储。
2. **局灶性癫痫的空间漏检风险**：
   全脑泛化性发作（Generalized Seizures）在保留的 8 条双极导联上均有强同步放电，因此裁剪电极对总体 AUROC 影响极小（$<1\%$）；但对于病灶高度局限于被删减电极区域（例如罕见枕叶或后颞叶微小局灶发作且未发生继发扩散）的患者，物理上没贴电极的区域信噪比极低，任何后端算法都无法无中生有，临床上需结合患者个体病灶位置定制这 10 个电极的排布。
3. **训练后量化（PTQ）未做量化感知微调（QAT）与真实干电极噪声验证**：
   TUSZ 数据集采集自医院临床湿电极系统；真实穿戴干电极存在更高的接触阻抗波动与行走伪影，且若引入量化感知训练（Quantization-Aware Training, QAT），前端 CNN 的位宽悬崖有望从 13-bit 进一步下探至 8-bit。

---

## 参考文献

[1] F. S. Roodi, P. Z. Moghaddam, M. Mohammadi-nasab, M. Modarressi, M. E. S. Nasab, and M. Daneshtalab, "Reducing the Complexity of Deep Learning Models for EEG Analysis on Wearable Devices," *arXiv preprint arXiv:2606.12742v4*, 2026.
[2] V. Shah et al., "The Temple University Hospital Seizure Detection Corpus," *Frontiers in Neuroinformatics*, vol. 12, Art. no. 83, Nov. 2018.
[3] Texas Instruments, *ADS1299-x Low-Noise, 4-, 6-, 8-Channel, 24-Bit, Analog-to-Digital Converter for EEG and Biopotential Measurements*, Datasheet SBAS499C, 2017.
