---
schema_version: '1.0'
id: neural-network-quantization-int8
title: 神经网络INT8量化在边缘设备上的实现
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - tflite-micro-model-optimization
  - model-compression-pruning-distillation
tags:
  - INT8量化
  - PTQ
  - QAT
  - TFLite
  - CMSIS-NN
  - 边缘推理
  - 嵌入式AI
---
# 神经网络INT8量化在边缘设备上的实现

在 STM32H7（2 MB Flash / 1 MB SRAM）或 Cortex-M4F（256 KB SRAM）等端侧微控制器上部署视觉或音频神经网络时，FP32 全精度模型会同时撞上三道硬件墙：**存储墙**（MobileNetV2 FP32 权重约 13.8 MB，直接超出片上 Flash）、**带宽墙**（每次乘累加需搬运 8 字节操作数，总线等待周期远超算术周期）以及**能耗墙**（45 nm 工艺下 32 位浮点乘加功耗约 4.6 pJ，而 8 位整数乘加仅约 0.23 pJ）。**INT8 量化**将连续的 FP32 张量映射为 8 位有符号整数（$[-128, 127]$），在保证推理全链路不回退浮点运算的前提下，把权重体积压缩至 $1/4$，并解锁 Cortex-M DSP `SMLAD` 指令与专用 NPU 脉动阵列的 4× 吞吐能力 [1, 2]。

---

## 1. 仿射量化映射与量化噪声方差

### 1.1 非对称与对称映射方程

实数张量 $r \in [r_{\min}, r_{\max}]$ 到 8 位有符号整数 $q \in [q_{\min}, q_{\max}]$（其中 $q_{\min} = -128, q_{\max} = 127$）的**仿射（非对称）量化**与反量化定义为 [1]：

$$
q = \operatorname{clip}\!\left(\left\lfloor \frac{r}{S} \right\rceil + Z,\ -128,\ 127\right), \qquad \hat{r} = S \cdot (q - Z)
$$

其中各项物理与工程含义如下：
- **步长（Scale）** $S = \frac{r_{\max} - r_{\min}}{q_{\max} - q_{\min}} = \frac{r_{\max} - r_{\min}}{255}$（正实数，存储在 Flash 中）：整数每跳变 1 个 LSB 所对应的原始实数跨度；
- **零点（Zero-Point）** $Z = \operatorname{clip}\!\left(\left\lfloor -128 - \frac{r_{\min}}{S} \right\rceil,\ -128,\ 127\right)$（**精确整数**）：确保实数 $r = 0$ 能够无误差地映射为整数 $Z$，否则卷积边界的零填充（Zero-Padding）和 ReLU 截断零值会在逐层传播中引入系统性直流偏置；
- $\lfloor \cdot \rceil$ 为四舍五入到最近整数（Round-to-Nearest-Even）。

当约束 $r_{\max} = -r_{\min} = \alpha$ 且强制 $Z = 0$（通常把有符号范围限制在 $[-127, 127]$ 以严格对称）时，退化为**对称量化**：$S = \frac{\alpha}{127}$，$q = \operatorname{clip}(\lfloor r / S \rceil, -127, 127)$。

| 量化模式 | 零点 $Z$ | 额外计算开销 | 典型适用对象 | 核心原因 |
| :--- | :--- | :--- | :--- | :--- |
| **对称 Per-Channel** | $Z_{w,c} = 0$ | 无零点交叉项 | 卷积/全连接层**权重** $W$ | 权重均值近似为 0，且不同输出通道动态范围差异可达 10× 以上 [3] |
| **非对称 Per-Tensor** | $Z_x \in [-128, 127]$ | 仅与权重和产生静态偏置 | **激活张量** $X$（如 ReLU6/SiLU 输出） | ReLU 后全为非负值，若强行对称则负数半轴 $[-127, -1]$ 完全浪费，有效位宽退化为 7-bit |

### 1.2 量化步长噪声方差与信噪比（SQNR）

在线性未饱和区间 $(r_{\min}, r_{\max})$ 内，舍入误差 $e = \hat{r} - r \in \left[-\frac{S}{2}, +\frac{S}{2}\right]$ 服从均匀分布 $p(e) = \frac{1}{S}$。其均值为 0，**量化噪声方差** $\sigma_q^2$ 为：

$$
\sigma_q^2 = \int_{-S/2}^{S/2} e^2 \cdot \frac{1}{S}\,de = \left[ \frac{e^3}{3S} \right]_{-S/2}^{S/2} = \frac{S^2}{12}
$$

若某层激活张量实数标准差为 $\sigma_r$，动态范围由裁剪因子 $\gamma = \frac{r_{\max} - r_{\min}}{\sigma_r}$ 决定，则 $S = \frac{\gamma \sigma_r}{2^b - 1}$（$b=8$ 时分母为 255），信号量化噪声比（SQNR）为：

$$
\mathrm{SQNR}_{\mathrm{dB}} = 10 \log_{10}\!\left(\frac{\sigma_r^2}{S^2 / 12}\right) = 10 \log_{10}(12) + 20 \log_{10}(2^b - 1) - 20 \log_{10}(\gamma) \approx 58.92 - 20 \log_{10}(\gamma)\ \mathrm{dB}
$$

由此可见：**一旦张量中出现单个极端离群值**，若直接取 Min-Max 导致 $\gamma$ 从正常高斯分布的 $6$ 暴涨至 $60$，$S$ 被迫放大 10 倍，量化噪声方差 $\sigma_q^2 = S^2/12$ 将恶化 **100 倍（SQNR 暴跌 20 dB）**，小幅值特征全部坍缩为同一个整数台阶 [3]。

---

## 2. 纯整数乘累加与定点移位重整化（不跳步算例）

### 2.1 纯整数卷积方程推导

边缘 MCU 推理时，激活 $x_i$ 采用非对称 Per-Tensor 量化 $(S_x, Z_x)$，第 $c$ 个输出通道的卷积核权重 $w_{c,i}$ 采用对称 Per-Channel 量化 $(S_{w,c}, Z_w = 0)$，偏置 $b_c$ 以步长 $S_{b,c} = S_x S_{w,c}$ 预先量化为 INT32 整数 $q_{b,c} = \lfloor b_c / (S_x S_{w,c}) \rceil$。输出激活 $y_c$ 的目标量化参数为 $(S_y, Z_y)$。代入反量化关系 $y_c = \sum_{i=1}^K x_i w_{c,i} + b_c$：

$$
S_y (q_{y,c} - Z_y) \approx \sum_{i=1}^K S_x (q_{x,i} - Z_x) \cdot S_{w,c} q_{w,c,i} + S_x S_{w,c} q_{b,c}
$$

将两侧同除以 $S_y$，即得到全程无需任何 FP32 指令的**纯整数重整化（Requantization）流水线** [1]：

$$
q_{y,c} = \operatorname{clip}\!\left( Z_y + \left\lfloor M_c \cdot \underbrace{\left( \sum_{i=1}^K (q_{x,i} - Z_x)\, q_{w,c,i} + q_{b,c} \right)}_{\text{INT32 累加器 } A_c} \right\rceil,\ -128,\ 127 \right)
$$

其中有效缩放因子 $M_c = \frac{S_x S_{w,c}}{S_y}$ 在实践中恒满足 $0 < M_c < 1$，离线编译时被拆解为 **Q31 定点尾数 $M_{0,c} \in [2^{30}, 2^{31}-1]$ 与右移位数 $n_c$**：

$$
M_c = \frac{M_{0,c}}{2^{31}} \cdot 2^{-n_c}
$$

运行时仅需执行一次 32×32→64 位整数高半字乘法（对应 ARM 指令 `SMMUL` / TFLite ` SaturatingRoundingDoublingHighMul`）加一次带舍入算术右移 $n_c$ 位即可完成输出重整化。

### 2.2 最小可跟手算算例

考虑一个 4 维点积通道 $c=0$，输入激活实数范围 $[0.0, 6.0]$（ReLU6 输出），通道 0 权重实数对称范围 $[-1.27, +1.27]$，输出激活实数范围 $[0.0, 12.75]$：

1. **离线确定量化参数**：
    - 输入激活：$S_x = \frac{6.0 - 0.0}{255} = 0.023529$，$Z_x = \lfloor -128 - 0 / S_x \rceil = -128$。
    - 通道 0 权重（对称）：$S_{w,0} = \frac{1.27}{127} = 0.010000$，$Z_{w,0} = 0$。
    - 偏置步长：$S_{b,0} = S_x S_{w,0} = 0.00023529$。
    - 输出激活：$S_y = \frac{12.75 - 0.0}{255} = 0.050000$，$Z_y = -128$。
    - 有效缩放系数：$M_0 = \frac{0.023529 \times 0.01}{0.05} = 0.00470588$。取 $2^8 \times M_0 = 1.2047$（超 1），取 $2^7 \times M_0 = 0.602353 \in [0.5, 1)$，故右移指数 $n_0 = 7$，Q31 定点乘数 $M_{0,0} = \lfloor 0.602353 \times 2^{31} \rceil = 1\,293\,542\,902$。

2. **输入与权重量化**：
    - 设真实输入向量 $\mathbf{x} = [1.0,\ 2.5,\ 0.0,\ 4.2]$，对应量化值：
        $q_x = [\lfloor 1.0/0.023529 \rceil - 128,\ \lfloor 2.5/0.023529 \rceil - 128,\ -128,\ \lfloor 4.2/0.023529 \rceil - 128] = [-86,\ -22,\ -128,\ 51]$。
    - 设真实权重向量 $\mathbf{w}_0 = [0.50,\ -0.40,\ 0.85,\ 1.10]$，对应对称量化值：
        $q_{w,0} = [50,\ -40,\ 85,\ 110]$。
    - 设真实偏置 $b_0 = 0.25$，量化偏置 $q_{b,0} = \lfloor 0.25 / 0.00023529 \rceil = 1063$。
    - 真实 FP32 输出基准：$y_{\mathrm{fp32}} = 1.0(0.5) + 2.5(-0.4) + 0(0.85) + 4.2(1.1) + 0.25 = 0.5 - 1.0 + 0 + 4.62 + 0.25 = 4.3700$。

3. **运行时 INT32 乘累加与定点移位**：
    - 先扣除输入零点 $q_{x,i} - Z_x = q_{x,i} - (-128)$，得无偏非负项 $[42,\ 106,\ 0,\ 179]$。
    - INT32 累加器求和：

        $$A_0 = (42 \times 50) + (106 \times (-40)) + (0 \times 85) + (179 \times 110) + 1063 = 2100 - 4240 + 0 + 19690 + 1063 = 18\,613$$

    - Q31 定点缩放与右移 $n_0 = 7$ 位：

        $$\left\lfloor \frac{18\,613 \times 1\,293\,542\,902}{2^{31}} \right\rceil = 11\,212, \qquad \left\lfloor \frac{11\,212}{2^7} \right\rceil = \lfloor 87.59 \rceil = 88$$

    - 加上输出零点并裁剪：$q_{y,0} = \operatorname{clip}(-128 + 88, -128, 127) = -40$。

4. **误差核验**：
    - 反量化值 $\hat{y}_0 = 0.05 \times (-40 - (-128)) = 0.05 \times 88 = 4.4000$。
    - 与 FP32 基准 $4.3700$ 偏差仅为 $+0.0300$，严格落在单个输出量化步长 $\pm S_y/2 = \pm 0.025$ 叠加输入舍入的理论误差带内。

---

## 3. CMSIS-NN SIMD `SMLAD` 4× 吞吐账本与工具链实践

### 3.1 Cortex-M4/M7 上的 `SMLAD` 指令级加速机制

在没有专用 NPU 的 ARMv7E-M 处理器（如 STM32F4/F7/H7）上，为什么 INT8 比 FP32 快约 3.5×–4.6×？核心不在“8 位加法更快”，而在 **32 位寄存器一拍吞吐多路操作数** [2]：

```text
1. 内存读取（1 次 LDR 读 4 个 INT8，带宽省 4×）：
   r_act = [ x3 | x2 | x1 | x0 ]   (int8x4 Packed in 32-bit)
   r_wt  = [ w3 | w2 | w1 | w0 ]   (int8x4 Packed in 32-bit)

2. 符号扩展解包 + 预折叠输入零点 (-Z_x)：
   __SXTB16 + __SADD16 ──► a_even = [ x2 - Z_x (int16) | x0 - Z_x (int16) ]
                           a_odd  = [ x3 - Z_x (int16) | x1 - Z_x (int16) ]
                           b_even = [    w2    (int16) |    w0    (int16) ]
                           b_odd  = [    w3    (int16) |    w1    (int16) ]

3. 单周期双路乘累加 SMLAD（Signed Multiply Accumulate Dual）：
   acc = __SMLAD(a_even, b_even, acc)  // 1 周期完成: acc += (x0-Zx)*w0 + (x2-Zx)*w2
   acc = __SMLAD(a_odd,  b_odd,  acc)  // 1 周期完成: acc += (x1-Zx)*w1 + (x3-Zx)*w3
```

**周期与带宽账本对比**（以内层 $K$ 维点积每 4 次 MAC 为单位，在 STM32F746 @ 216 MHz 上实测口径 [2]）：

| 实现路径 | 每 4 次 MAC 内存读取字节 | 核心算术指令数 | 展开循环实测开销 | 相对吞吐倍率 |
| :--- | :--- | :--- | :--- | :--- |
| **FP32 标量 FPU** | $4 \times 4 + 4 \times 4 = 32\ \mathrm{Bytes}$ | 8 条 `VLDR` + 4 条 `VFMA.F32` | ~14–16 周期（受总线与加载槽限制） | $1.0\times$ |
| **ANSI-C 纯标量 INT8** | $4 + 4 = 8\ \mathrm{Bytes}$ | 8 条 `LDRSB` + 4 条 `MLA` | ~12 周期（单字节加载拆解抵消收益） | $1.2\times$ |
| **CMSIS-NN `im2col` + `SMLAD`** | $8\ \mathrm{Bytes}$（2×2 核矩阵复用，摊薄读取） | 2 条 `LDR` + 解包 + **2 条 `SMLAD`** | **~3.2–3.8 周期 / 4 MAC** | **3.8×–4.6×** |

若升级到支持 Helium MVE（M-Profile Vector Extension）的 Cortex-M55/M85，128 位向量指令 `VMLADAVA.S8` 单周期可直接完成 **16 次 INT8 乘累加**，吞吐再翻 4 倍。

### 3.2 BatchNorm 折叠、PTQ 校准与 QAT 伪量化代码

在执行训练后量化（PTQ）或量化感知训练（QAT）前，**必须先将 BatchNorm（BN）层精确吸收进前级卷积层**，否则运行期均值方差波动会导致静态 $S$ 彻底失配。设卷积输出 $z = w * x + b$，BN 参数为 $(\gamma, \beta, \mu, \sigma^2, \epsilon)$，折叠后的等效权重与偏置为 [3, 4]：

$$
w_{\mathrm{fold}} = \frac{\gamma}{\sqrt{\sigma^2 + \epsilon}}\, w, \qquad b_{\mathrm{fold}} = \frac{\gamma (b - \mu)}{\sqrt{\sigma^2 + \epsilon}} + \beta
$$

以下为导出面向 TFLite Micro / CMSIS-NN 的严格全整数（Full-Integer INT8）模型代码，所有输入、中间张量与输出均为 `int8`（绝不混用 `uint8` 旧版接口，因为 CMSIS-NN `arm_convolve_s8` 仅接收有符号 `int8_t`）：

```python
import numpy as np
import tensorflow as tf

def export_cmsis_nn_int8(saved_model_dir: str, calib_samples: np.ndarray, out_path: str) -> None:
    """
    导出严格兼容 TFLite Micro + CMSIS-NN (arm_convolve_s8) 的全 INT8 模型
    calib_samples: shape=(N, H, W, C), dtype=float32, 须为真实传感器采集并经相同预处理的样本
    """
    def representative_dataset():
        # 取 200~500 个覆盖暗光、强光、噪声边界的现场样本估计激活分位数
        for i in range(len(calib_samples)):
            yield [calib_samples[i : i + 1].astype(np.float32)]

    converter = tf.lite.TFLiteConverter.from_saved_model(saved_model_dir)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative_dataset
    # 强制所有算子为 INT8 内置核；遇到不支持算子立即报错，禁止静默回退 FP32
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8

    tflite_bytes = converter.convert()
    with open(out_path, "wb") as f:
        f.write(tflite_bytes)
```

当 PTQ 在目标检测或窄通道网络（如 MobileNetV2 深度可分离卷积）上掉点超过 1.5% 时，需启用 **QAT**。前向传播插入伪量化节点 $\hat{r} = S \cdot (\operatorname{clip}(\lfloor r/S \rceil + Z, -128, 127) - Z)$ 注入舍入与截断误差；反向传播因取整函数梯度处处为 0，采用**直通估计器（Straight-Through Estimator, STE）**近似：在裁剪区间 $[r_{\min}, r_{\max}]$ 内令 $\frac{\partial \hat{r}}{\partial r} = 1$，区间外令梯度为 $0$，迫使网络权重在微调中主动避开敏感舍入边界 [1, 3]。

---

## 4. 真实失效边界与工程防坑

1. **无界激活函数与离群通道撑爆动态范围**
    - **失效机理**：ReLU6 天然把激活锁死在 $[0, 6]$（$S_x = 0.0235$），对 PTQ 极其友好；而 YOLOv5/v8 或 Transformer 中常用的 **SiLU（Swish）/ GELU** 无上界，部分通道偶发 $+80$ 的尖峰激活，迫使整层 Per-Tensor $S_x$ 扩大十余倍，小目标置信度直接归零。
    - **工程对策**：PTQ 校准改用 KL 散度（熵最小化，如 TensorRT `IInt8EntropyCalibrator2` [5]）或 99.99% 百分位截断；端侧架构设计优先用 ReLU6 或 Hard-Swish。
2. **Depthwise 卷积采用 Per-Tensor 量化导致整通道坍缩**
    - **失效机理**：MobileNet 3×3 Depthwise 卷积每个通道仅有 9 个权重且跨层缺乏通道间平均效应；若某通道权重范围仅 $[-0.05, 0.05]$ 而另一通道为 $[-2.5, 2.5]$，Per-Tensor 共享 $S_w \approx 0.02$ 会把小权重通道全部量化为 `{ -2, -1, 0, 1, 2 }` 甚至全 0 [3, 4]。
    - **工程对策**：确认推理后端必须开启 **Per-Channel 权重量化**（TFLite INT8 规范与 CMSIS-NN `cmsis_nn_per_channel_quant_params` 均原生支持）。
3. **中间 16 位累加溢出与通道不对齐静默回退**
    - **失效机理**：① 在 x86 AVX2 `VPMADDUBSW`（`uint8 * int8 -> int16` 相邻两项求和）上，当 $255 \times 127 + 255 \times 127 = 64\,770 > 32\,767$ 时会发生 **INT16 有符号饱和截断**（故 x86 端常被迫把权重限制在 7-bit $[-64, 63]$）；而在 Cortex-M `SMLAD` 中因累加目标是 32 位寄存器则无此溢出，除非点积长度超过 $2^{31} / (255 \times 127) \approx 66\,300$。② CMSIS-NN 的 `SMLAD` 快速核要求输入/输出通道数为 **4 的整数倍**；若剪枝后剩余 13 或 27 个通道，算子会退回逐字节标量循环，延迟陡增 3×。
    - **工程对策**：结构化剪枝必须以 4（Cortex-M4/M7）或 16（Cortex-M55 / Edge NPU）为通道对齐粒度。
4. **只验 `.tflite` 体积、漏验峰值 Tensor Arena 与 `im2col` 缓冲**
    - **失效机理**：权重压缩至 1/4 仅节省 Flash；运行时 TFLite Micro 不仅要在 SRAM Tensor Arena 中同时驻留双缓冲激活张量，CMSIS-NN 卷积还需一块大小为 $2 \times C_{\mathrm{in}} \times K_h \times K_w \times 2\ \mathrm{Bytes}$（INT16 解包块）的临时 Scratch Buffer，常在第一层高分辨率卷积直接撑爆 SRAM [2, 6]。
    - **工程对策**：在目标 MCU 上以真实 Arena 峰值字节数与 DWT `CYCCNT` 周期计数器做硬门禁验收。

---

## 5. 参考文献

[1] Jacob, B., Kligys, S., Chen, B., et al. "Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference." *Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pp. 2704–2713, 2018.
[2] Lai, L., Suda, N., & Chandra, V. "CMSIS-NN: Efficient Neural Network Kernels for Arm Cortex-M CPUs." *arXiv:1801.06601*, Arm Research, 2018.
[3] Nagel, M., Fournarakis, M., Amjad, R. A., Bondarenko, Y., van Baalen, M., & Blankevoort, T. "A White Paper on Neural Network Quantization." *arXiv:2106.08295*, Qualcomm AI Research, 2021.
[4] Krishnamoorthi, R. "Quantizing Deep Convolutional Networks for Efficient Inference: A Whitepaper." *arXiv:1806.08342*, 2018.
[5] Migacz, S. "8-bit Inference with TensorRT." *NVIDIA GPU Technology Conference (GTC)*, Session S7310, 2017.
[6] Banbury, C., Reddi, V. J., Torelli, P., et al. "MLPerf Tiny Benchmark." *Proceedings of the Neural Information Processing Systems Track on Datasets and Benchmarks (NeurIPS)*, 2021.
