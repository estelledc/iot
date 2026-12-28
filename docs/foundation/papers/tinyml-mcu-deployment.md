---
schema_version: '1.0'
id: tinyml-mcu-deployment
title: TinyML在微控制器上的部署实践
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
- model-compression-edge
- low-power-design-patterns
tags:
- MCU
- TinyML
- 模型压缩与量化
---

# TinyML在微控制器上的部署实践

一颗工业轴承监测节点上的三轴压电/MEMS 加速度计以 $25.6\text{ kHz}$ 采样振动信号（每秒产生 $153.6\text{ KB}$ 原始数据）。如果把原始波形通过 Sub-GHz 或 BLE 无线电全量发往网关：无线收发器每发送 $1\text{ bit}$ 消耗约 $50\text{–}500\text{ nJ}$ 能量，每秒仅通信能耗就高达 $60\text{–}600\text{ mJ}$；而在本地 Cortex-M4F / Cortex-M33 微控制器上执行一次 32 位整数乘累加（MAC）仅消耗约 $0.05\text{–}0.2\text{ nJ}$，跑完一个 $1\text{ MMAC}$ 的振动异常检测网络只需约 $0.1\text{–}0.3\text{ mJ}$——**本地特征推理的能耗比无线回传原始数据低 2 到 3 个数量级**，同时将故障告警延迟从百毫秒级网络往返压缩到 $< 10\text{ ms}$。

但微控制器不是缩水版 Linux 开发板：主流 MCU 只有 **$64\text{–}512\text{ KB}$ 片上 SRAM** 与 **$256\text{ KB–}2\text{ MB}$ 片上 NOR Flash**，没有虚拟内存（MMU），不允许运行时动态 `malloc` 产生内存碎片，且低端核甚至没有硬件浮点单元（FPU）。要把 PyTorch / Keras 训练出的 FP32 模型真正跑进 MCU，必须打通 **INT8 仿射量化算术**、**静态峰值张量内存规划（Tensor Arena）** 与 **SIMD 指令级算子加速** 三道硬关卡。

---

## 1. 资源硬边界与芯片计算层级对比

之所以服务器甚至树莓派（MPU）上的推理引擎（如标准 PyTorch Runtime 或完整 ONNX Runtime）完全无法放进 MCU，根本瓶颈不在 Flash 存不下权重，而在 **SRAM 放不下中间激活张量（Activation）与运行时自身代码**：

| 计算层级 | 典型硬件代表 | 可用内存 (RAM) | 持久存储 | 典型运行功耗 | 运行时特征 |
|----------|--------------|----------------|----------|--------------|------------|
| 云端推理卡 | NVIDIA L4 / A100 | $24\text{–}80\text{ GB}$ HBM/GDDR | TB 级 SSD | $70\text{–}400\text{ W}$ | FP16/BF16/FP8 动态批处理 |
| 边缘 MPU / SoC | 树莓派 5 / RK3588 / Jetson Orin Nano | $1\text{–}16\text{ GB}$ LPDDR4 | GB 级 eMMC | $2\text{–}15\text{ W}$ | Linux + MMU，动态堆分配，进程级算子库 |
| **通用 TinyML MCU** | STM32L4/U5, nRF5340, ESP32-S3 | **$64\text{–}640\text{ KB}$ SRAM** | **$256\text{ KB–}2\text{ MB}$ Flash** | **$1\text{–}30\text{ mW}$** | **Flash 原地读权重（XIP），SRAM 静态预分配，INT8 定点运算** |
| **专用超低功耗 AI MCU** | ADI MAX78000, Cortex-M55 + Ethos-U55 | $128\text{ KB–}2\text{ MB}$ SRAM | $512\text{ KB–}4\text{ MB}$ Flash | $0.2\text{–}5\text{ mW}$ | 硬件并行卷积引擎或 Helium 矢量扩展，单次视觉/音频推理 $< 2\text{ ms}$ |

> **SRAM vs Flash 的不对称铁律**：在 MCU 上，模型**权重（Weights）**是只读常量，编译进 `.rodata` 段后直接驻留在空间相对宽裕的片上 Flash 中按需读取，无需拷贝到 RAM；而每一层推理产生的**特征图激活值（Activations）**必须高速读写，只能放进极其紧缺的 **SRAM**。正如 MIT MCUNet（Lin et al., NeurIPS 2020）所揭示的：MobileNetV2 前几层高分辨率特征图单层就需要 $> 300\text{ KB}$ RAM，**峰值激活内存（Peak Activation SRAM）才是卡死 MCU 部署的第一瓶颈**。

---

## 2. INT8 仿射量化数学原理与纯整数重缩放推演

### 2.1 实数到有符号 8 位整数的仿射映射

为了把 32 位浮点数 $r \in [r_{\text{min}}, r_{\text{max}}]$ 压缩为 1 字节有符号整数 $q \in [-128, 127]$（权重与参数体积立减 **75%**），TFLite Micro 采用带缩放因子 $S \in \mathbb{R}^+$（Scale）与零点偏移 $Z \in [-128, 127] \cap \mathbb{Z}$（Zero-Point）的仿射量化方案（Jacob et al., CVPR 2018）：

$$
q = \mathrm{clip}\!\left(\left\lfloor \frac{r}{S} \right\rceil + Z,\; -128,\; 127\right), \qquad r \approx S \cdot (q - Z)
$$

其中 $S = \frac{r_{\text{max}} - r_{\text{min}}}{255}$，零点 $Z$ 强制让实数 $r = 0.0$ 精确映射到一个无误差的整数值（这对 ReLU 截断零值与卷积边缘补零 Padding 至关重要，否则补零会引入系统性直流偏置！）。通常**激活张量**采用非对称量化（$Z_x \neq 0$，充分利用 ReLU 后非负区间），而**卷积核权重**采用按输出通道（Per-Channel）对称量化（$Z_w = 0$，即 $w \approx S_{w,c} \cdot q_w$）。

### 2.2 纯整数矩阵乘法与定点数移位重缩放（无 FPU 算例）

设某卷积层输入向量量化值为 $q_{x,i}$（参数 $S_x, Z_x$），对称量化权重为 $q_{w,i}$（参数 $S_w, Z_w = 0$），32 位整数偏置为 $q_b = \lfloor b / (S_x S_w) \rceil$，输出张量量化参数为 $(S_y, Z_y)$。代入实数内积 $y = \sum_i x_i w_i + b$：

$$
S_y (q_y - Z_y) \approx \sum_{i=1}^{K} S_x (q_{x,i} - Z_x) \cdot (S_w q_{w,i}) + S_x S_w q_b \implies q_y = Z_y + \left\lfloor \underbrace{\frac{S_x S_w}{S_y}}_{M} \left( \sum_{i=1}^{K} (q_{x,i} - Z_x) q_{w,i} + q_b \right) \right\rceil
$$

注意有效乘子 $M = \frac{S_x S_w}{S_y}$ 是一个通常满足 $0 < M < 1$ 的实数。为了在**完全不动用浮点指令**的前提下完成缩放，编译器在离线转换 `.tflite` 时把 $M$ 分解为一个 31 位定点尾数 $M_0 \in [2^{30}, 2^{31}-1]$ 与右移位数 $n$：

$$
M = 2^{-n} \cdot \left(\frac{M_0}{2^{31}}\right)
$$

运行时 MCU 只需将 `int32_t` 累加器与 $M_0$ 做一次 64 位整数高半字乘法并算术右移 $n$ 位即可！

**不跳步手算算例**：
设长度为 3 的局部感受野实数输入 $\mathbf{x} = [0.0, 0.6, 1.2]$，取 $S_x = 0.01, Z_x = -128$，则量化输入为 $\mathbf{q}_x = [-128, -68, -8]$；
实数权重 $\mathbf{w} = [0.5, -0.25, 1.0]$，取对称量化 $S_w = 0.01, Z_w = 0$，则 $\mathbf{q}_w = [50, -25, 100]$；偏置 $b = 0$（$q_b = 0$）；输出层参数 $S_y = 0.02, Z_y = -128$。
1. **精确浮点真值**：$y_{\text{true}} = 0.0 \times 0.5 + 0.6 \times (-0.25) + 1.2 \times 1.0 = -0.15 + 1.20 = 1.05$。
2. **MCU `int32_t` 纯整数乘累加**（注意先加上 $-Z_x = +128$ 偏移）：

    $$
    \mathrm{acc} = (-128 - (-128))\times 50 + (-68 - (-128))\times (-25) + (-8 - (-128))\times 100 = 0 + 60\times(-25) + 120\times 100 = 10{,}500
    $$

3. **定点重缩放输出**：缩放比 $M = \frac{0.01 \times 0.01}{0.02} = 0.005$（离线分解为 $n = 7$，$M_0 = \lfloor 0.005 \times 2^7 \times 2^{31} \rceil = 1{,}374{,}389{,}535$）。作用在累加器上得 $\lfloor 10{,}500 \times 0.005 \rceil = \lfloor 52.5 \rceil = 53$，加上输出零点 $Z_y = -128$ 得 $q_y = -75$。
4. **反量化核对误差**：$\hat{y} = S_y (q_y - Z_y) = 0.02 \times (-75 - (-128)) = 0.02 \times 53 = 1.06$，与真值 $1.05$ 仅相差 $0.01$（半个输出 LSB 量化步长）！

---

## 3. 运行时内存规划与 CMSIS-NN 指令级加速

### 3.1 TFLite Micro 静态 Tensor Arena 峰值存活分析

TFLite Micro（David et al., MLSys 2021）摒弃了动态堆分配与 POSIX 文件系统，所有运行时中间张量全部从一块静态声明的连续字节数组 `uint8_t tensor_arena[ARENA_SIZE]` 中统一划拨。在调用 `interpreter.AllocateTensors()` 时，离线/启动期内存规划器（Greedy Memory Planner）扫描计算图中每个张量的**生命周期区间 $[t_{\text{first\_write}}, t_{\text{last\_read}}]$**，对生命周期不重叠的张量复用同一段物理 SRAM 地址：

```
SRAM 偏移地址 ▲
   32 KB ────┼───────────────────────────────────────────────────────
             │ [ Scratch Buffer (im2col / SIMD 展开暂存区: 4.5 KB) ]
   27.5 KB ──┼──────────────────────────────────┐
             │ [ Layer 1 输出张量 Y1: 15.0 KB ]  │ 算子执行完即释放给 Y3!
   12.5 KB ──┼────────────────────┐             ├────────────────────
             │ [ 输入 X0: 12.5 KB]│ [ Y2: 8 KB ]│ [ Y3 复用低地址 ]
    0 KB ────┴────────────────────┴─────────────┴────────────────────► 拓扑执行序 l
                  Layer 1 执行        Layer 2 执行     Layer 3 执行
```

对于链式无分支网络（第 $l$ 层输入为 $X_l$、输出为 $Y_l$、算子临时展开区为 $B_{\text{scratch},l}$），计算图所需的理论最小激活峰值 SRAM 为：

$$
M_{\text{arena,min}} = \max_{l \in \{1,\dots,L\}} \Big( \mathrm{bytes}(X_l) + \mathrm{bytes}(Y_l) + B_{\text{scratch},l} \Big) + M_{\text{meta}}
$$

（若存在 ResNet 残差跳跃连接 $Y_{l+2} = F(Y_l) + Y_l$，则 $Y_l$ 必须一直驻留到第 $l+2$ 层加法结束，峰值变为三块张量之和！）

### 3.2 CMSIS-NN 为何能在 Cortex-M4 上提速 3–4.6 倍

如果用朴素 C 循环写 INT8 卷积，CPU 每次做 1 个字节的 `LDRB` 加载、加 `-Z_x` 和乘法，大量周期浪费在循环跳转与非对齐访存上。Arm **CMSIS-NN**（Lai et al., arXiv:1801.06601）针对 Cortex-M4 / M7 / M33 的 **Armv7E-M DSP SIMD 扩展**做了两级底层优化：
1. **32 位打包双路并行乘累加（`__SMLAD`）**：一次 `LDR` 读出 4 个连续 `int8_t` 元素，利用 `__SXTB16` 单指令解包符号扩展为两个 `int16_t` 通道，随后调用单周期硬件指令 **`SMLAD`（Signed Multiply Accumulate Dual）**，在 **1 个时钟周期内同时完成 2 次 $16 \times 16$ 乘法并累加到同一个 32 位寄存器**；
2. **部分 `im2col` 展开**：每次只将 $2$ 个空间像素块的通道展开进小暂存区（避免完整 `im2col` 撑爆 SRAM），配合 $2 \times 2$ 卷积核矩阵分块寄存器复用，在 Cortex-M7/M4 上实测将卷积吞吐量提升 **$4.6\times$**、能效提升 **$4.9\times$**。而在新一代 Cortex-M55 / M85（Armv8.1-M **Helium MVE** 128 位矢量扩展）上，`VMLADAVA.S8` 单周期可直接吞吐 **8–16 次 INT8 MAC**。

### 3.3 MCU 端无堆部署参考骨架（C++ / TFLite Micro）

```cpp
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "model_int8_data.h" /* xxd -i 生成的 Flash 常量字节数组 */

/* 1. 强制 16 字节对齐：避免 SIMD 宽指令与 FlatBuffer 结构体出现非对齐访问 HardFault */
constexpr size_t kTensorArenaSize = 36 * 1024;
alignas(16) static uint8_t tensor_arena[kTensorArenaSize];

static tflite::MicroInterpreter *interpreter = nullptr;
static TfLiteTensor *input_tensor  = nullptr;
static TfLiteTensor *output_tensor = nullptr;

bool tinyml_engine_init(void) {
    const tflite::Model *model = tflite::GetModel(g_model_int8_flatbuf);
    if (model->version() != TFLITE_SCHEMA_VERSION) return false;

    /* 2. 严禁使用 AllOpsResolver（会把近百个未用算子全链进 Flash，暴涨 200+ KB）！
     *    必须仅注册当前模型实际用到的算子符号 */
    static tflite::MicroMutableOpResolver<5> resolver;
    resolver.AddConv2D();
    resolver.AddDepthwiseConv2D();
    resolver.AddAveragePool2D();
    resolver.AddFullyConnected();
    resolver.AddSoftmax();

    static tflite::MicroInterpreter static_interp(
        model, resolver, tensor_arena, kTensorArenaSize);
    interpreter = &static_interp;

    if (interpreter->AllocateTensors() != kTfLiteOk) return false;

    input_tensor  = interpreter->input(0);
    output_tensor = interpreter->output(0);
    return true;
}

int tinyml_infer_frame(const float *raw_features, size_t len) {
    /* 3. 读取模型固化在 FlatBuffer 里的真实 Scale 与 Zero-Point 量化输入 */
    const float   scale = input_tensor->params.scale;
    const int32_t zp    = input_tensor->params.zero_point;
    for (size_t i = 0; i < len; i++) {
        int32_t q = static_cast<int32_t>(__builtin_roundf(raw_features[i] / scale)) + zp;
        if (q < -128) q = -128;
        if (q > 127)  q = 127;
        input_tensor->data.int8[i] = static_cast<int8_t>(q);
    }

    if (interpreter->Invoke() != kTfLiteOk) return -1;

    /* 4. 直接在 INT8 空间求 argmax（单调仿射变换不改变最大值位置，省去浮点反量化） */
    int best_idx = 0;
    int8_t max_q = output_tensor->data.int8[0];
    for (int i = 1; i < output_tensor->dims->data[1]; i++) {
        if (output_tensor->data.int8[i] > max_q) {
            max_q = output_tensor->data.int8[i];
            best_idx = i;
        }
    }
    return best_idx;
}
```

---

## 4. 标准化评测基准：MLPerf Tiny 四大典型负载

为消除各芯片与编译工具链自说自话的跑分水分，MLCommons 发布了 **MLPerf Tiny Benchmark**（Banbury et al., NeurIPS Datasets & Benchmarks 2021, Table 1），确立了物联网边缘推理的四个正交标准负载，可作为实际项目评估模型规模与延迟的可核对标尺：

| 基准任务 | 传感器模态与输入尺寸 | 参考模型架构 | INT8 权重规模 | 质量达标线 | 在 STM32L4R5 ($120\text{ MHz}$ Cortex-M4) 典型量级 |
|----------|----------------------|--------------|---------------|------------|----------------------------------------------------|
| **关键词唤醒 (KWS)** | 音频 Log-Mel $[49, 40, 1]$ | DS-CNN-S | $\sim 25\text{ KB}$ | Top-1 $\ge 90\%$ (GSC) | 推理延迟 $\sim 15\text{–}25\text{ ms}$，能耗 $\sim 0.4\text{ mJ}$ |
| **视觉唤醒 (VWW)** | 摄像头图像 $[96, 96, 3]$ | MobileNetV1 ($0.25\times$) | $\sim 220\text{ KB}$ | Top-1 $\ge 80\%$ (有人/无人) | 推理延迟 $\sim 90\text{–}140\text{ ms}$，峰值 Arena $\sim 70\text{ KB}$ |
| **微型图像分类 (IC)** | 图像 $[32, 32, 3]$ | ResNet-8 定制版 | $\sim 80\text{ KB}$ | Top-1 $\ge 85\%$ (CIFAR-10) | 推理延迟 $\sim 45\text{–}70\text{ ms}$ |
| **工业异常检测 (AD)** | 机器声学频谱帧拼接 $[640]$ | 10 层全连接自编码器 (FC-AE) | $\sim 270\text{ KB}$ | AUC $\ge 0.85$ (ToyADMOS) | 推理延迟 $\sim 4\text{–}8\text{ ms}$（矩阵向量乘密度低，访存带宽受限） |

此外，在架构与运行时联合优化方向：MIT **MCUNet**（Lin et al., NeurIPS 2020）通过 TinyNAS 搜索低峰值激活拓扑并结合编译期生成代码的 **TinyEngine**（消除了 TFLite Micro 解释器约 $20\text{–}30\%$ 的算子元数据解析开销），在仅 $320\text{ KB}$ SRAM / $1\text{ MB}$ Flash 的 STM32F746 上首次跑通了 ImageNet $> 70\%$ Top-1 准确率；后续工作（Lin et al., NeurIPS 2022）进一步通过量化感知缩放与稀疏层/稀疏通道反向更新（Sparse Update），在 **$256\text{ KB}$ SRAM** 内实现了设备端微调训练（On-Device Training）。

---

## 5. 真实工程踩坑与失效边界

1. **Python 训练端与 MCU 端 DSP 预处理数值漂移（Feature Skew）**：训练时用 Python `scipy.signal` 或 `librosa` 的 `float64` 双精度汉宁窗与自然对数提取特征，到了 MCU 上改写成 `Q15` 定点 FFT 与快速近似查表 `log2`，底噪区能量截断差异可达 $3\text{–}6\text{ dB}$，导致离线验证集 $95\%$ 的模型上板后掉到 $70\%$。**根治方法**：在训练数据管线中直接通过 `ctypes` / PyBind11 调用与 MCU 完全一致的那份定点 C 预处理源码提取训练特征（Bit-exact Preprocessing）。
2. **PTQ 代表性校准集（Representative Dataset）遗漏极值导致激活削顶**：全整数量化（Full Integer PTQ）依赖 100–500 条校准样本统计各层激活的 $[r_{\text{min}}, r_{\text{max}}]$。若校准集只放了正常工况平稳振动，没有包含高幅值冲击样本，实测大振幅信号进入首层就会在 `int8 = 127` 处饱和削顶（Clipping），把故障特征抹平。对动态范围跨越数个数量级的物理传感器，必须在输入端先做对数压缩或硬件自动增益，或启用量化感知训练（QAT）。
3. **误用 `AllOpsResolver` 与未对齐数组**：直接照搬演示代码里的 `AllOpsResolver` 会让链接器无法剔除未用算子，空涨 $150\text{–}300\text{ KB}$ Flash；而用 `xxd -i model.tflite` 导出 C 数组后若漏写 `alignas(16)`（或 `__attribute__((aligned(16)))`），FlatBuffer 内部 64/32 位偏移指针落在奇数地址上，在 Cortex-M0/M0+ 上会立刻触发 `HardFault` 死机。
4. **“只算推理毫秒功耗、漏算传感器常驻偏置”的续航幻觉**：即便 NPU 把推理一次的能耗压到了 $50\text{ }\mu\text{J}$，如果前端模拟加速度计抗混叠运放与高频 ADC 采样始终消耗 $3\text{ mA}$ 静态电流，电池依然撑不过一周。真正的端侧 AI 低功耗设计永远是**传感器硬件中断/FIFO 批采集唤醒 + 占空比特征提取 + 稀疏触发推理**的系统级协同。

---

## 6. 参考实现：CMSIS-NN SIMD 加速与零堆分配 TFLite Micro 推理

### 6.1 TensorFlow 模型转全整型 INT8 `.tflite`（强制校准）

```python
import numpy as np
import tensorflow as tf

def convert_to_int8_tflm(keras_model, calib_samples: np.ndarray, out_path: str):
    """将训练好的 Keras 模型量化为输入输出全 INT8 的 TFLite FlatBuffer"""
    def representative_dataset():
        # 必须喂入 100~500 条覆盖真实工况分布的校准样本, 严禁用全零/纯随机噪声!
        for i in range(min(300, len(calib_samples))):
            yield [calib_samples[i:i+1].astype(np.float32)]

    converter = tf.lite.TFLiteConverter.from_keras_model(keras_model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative_dataset
    # 强制全部算子回退至纯 INT8, 禁止残留隐藏的浮点算子拖垮无 FPU 的 MCU!
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type  = tf.int8
    converter.inference_output_type = tf.int8

    tflite_bytes = converter.convert()
    with open(out_path, "wb") as f:
        f.write(tflite_bytes)
    print(f"Saved INT8 model: {len(tflite_bytes)/1024:.1f} KB")
```

### 6.2 MCU 端零动态内存 TFLite Micro 推理框架

```cpp
#include <cstdint>
#include <cmath>
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"
#include "model_data.h" /* 包含 const unsigned char g_model_data[] */

/* 按 16 字节对齐静态预分配 Tensor Arena, 严禁使用 new/malloc */
alignas(16) static uint8_t g_tensor_arena[56 * 1024];

static tflite::MicroInterpreter* g_interpreter = nullptr;
static TfLiteTensor* g_input  = nullptr;
static TfLiteTensor* g_output = nullptr;

bool tflm_engine_init(size_t *out_used_arena_bytes) {
    const tflite::Model* model = tflite::GetModel(g_model_data);
    if (model->version() != TFLITE_SCHEMA_VERSION) return false;

    /* 精准只注册实际用到的 5 个算子, 节省 >150 KB Flash */
    static tflite::MicroMutableOpResolver<5> resolver;
    resolver.AddConv2D();
    resolver.AddDepthwiseConv2D();
    resolver.AddAveragePool2D();
    resolver.AddFullyConnected();
    resolver.AddSoftmax();

    static tflite::MicroInterpreter static_interp(
        model, resolver, g_tensor_arena, sizeof(g_tensor_arena));
    g_interpreter = &static_interp;

    if (g_interpreter->AllocateTensors() != kTfLiteOk) {
        return false; /* Arena 过小或包含未注册算子 */
    }

    g_input  = g_interpreter->input(0);
    g_output = g_interpreter->output(0);
    if (out_used_arena_bytes) {
        /* 开发期打印真实消耗的最小字节数, 用于把 g_tensor_arena 裁紧到恰好够用! */
        *out_used_arena_bytes = g_interpreter->arena_used_bytes();
    }
    return true;
}

int tflm_run_inference(const float *raw_features, size_t len, float *out_prob) {
    /* 1. 按模型自带量化参数将浮点特征量化为 INT8 填入输入张量 */
    float in_scale = g_input->params.scale;
    int32_t in_zp  = g_input->params.zero_point;
    for (size_t i = 0; i < len; i++) {
        int32_t q = static_cast<int32_t>(lroundf(raw_features[i] / in_scale)) + in_zp;
        if (q > 127)  q = 127;
        if (q < -128) q = -128;
        g_input->data.int8[i] = static_cast<int8_t>(q);
    }

    /* 2. 执行同步推理 (底层自动路由至 CMSIS-NN 汇编 SIMD 加速核) */
    if (g_interpreter->Invoke() != kTfLiteOk) return -1;

    /* 3. 反量化输出概率并返回 ArgMax 类别 */
    float out_scale = g_output->params.scale;
    int32_t out_zp  = g_output->params.zero_point;
    int num_classes = g_output->dims->data[g_output->dims->size - 1];
    int best_cls = 0;
    float best_p = -1e9f;

    for (int c = 0; c < num_classes; c++) {
        float p = (static_cast<int32_t>(g_output->data.int8[c]) - out_zp) * out_scale;
        if (out_prob) out_prob[c] = p;
        if (p > best_p) { best_p = p; best_cls = c; }
    }
    return best_cls;
}
```

### 6.3 Cortex-M4/M7 上的 `SMLAD` 指令级加速机制

在没有专用 NPU 的 ARMv7E-M 处理器（如 STM32F4/F7/H7）上，为什么 INT8 比 FP32 快约 3.5×–4.6×？核心不在“8 位加法更快”，而在 **32 位寄存器一拍吞吐多路操作数**：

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

**周期与带宽账本对比**（以内层 $K$ 维点积每 4 次 MAC 为单位，在 STM32F746 @ 216 MHz 上实测口径）：

| 实现路径 | 每 4 次 MAC 内存读取字节 | 核心算术指令数 | 展开循环实测开销 | 相对吞吐倍率 |
| :--- | :--- | :--- | :--- | :--- |
| **FP32 标量 FPU** | $4 \times 4 + 4 \times 4 = 32\ \mathrm{Bytes}$ | 8 条 `VLDR` + 4 条 `VFMA.F32` | ~14–16 周期（受总线与加载槽限制） | $1.0\times$ |
| **ANSI-C 纯标量 INT8** | $4 + 4 = 8\ \mathrm{Bytes}$ | 8 条 `LDRSB` + 4 条 `MLA` | ~12 周期（单字节加载拆解抵消收益） | $1.2\times$ |
| **CMSIS-NN `im2col` + `SMLAD`** | $8\ \mathrm{Bytes}$（2×2 核矩阵复用，摊薄读取） | 2 条 `LDR` + 解包 + **2 条 `SMLAD`** | **~3.2–3.8 周期 / 4 MAC** | **3.8×–4.6×** |

若升级到支持 Helium MVE（M-Profile Vector Extension）的 Cortex-M55/M85，128 位向量指令 `VMLADAVA.S8` 单周期可直接完成 **16 次 INT8 乘累加**，吞吐再翻 4 倍。

## 参考文献

1. Jacob, B., Kligys, S., Chen, B., Zhu, M., Tang, M., Howard, A., Adam, H., & Kalenichenko, D. (2018). *Quantization and Training of Neural Networks for Efficient Integer-Arithmetic-Only Inference*. Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR), pp. 2704–2713.
2. Lai, L., Suda, N., & Chandra, V. (2018). *CMSIS-NN: Efficient Neural Network Kernels for Arm Cortex-M CPUs*. arXiv:1801.06601.
3. Lin, J., Chen, W.-M., Lin, Y., Cohn, J., Gan, C., & Han, S. (2020). *MCUNet: Tiny Deep Learning on IoT Devices*. Advances in Neural Information Processing Systems (NeurIPS 2020), Vol. 33, pp. 11711–11722.
4. David, R., Duke, J., Jain, A., Reddi, V. J., Jeffries, N., Li, J., Kreeger, N., Nappier, I., Natraj, M., Wang, T., Petewarden, & Rhodes, R. (2021). *TensorFlow Lite Micro: Embedded Machine Learning for TinyML Systems*. Proceedings of Machine Learning and Systems (MLSys 2021), Vol. 3, pp. 800–811.
5. Banbury, C., Reddi, V. J., Torelli, P., Holleman, J., Jeffries, N., Kiraly, C., et al. (2021). *MLPerf Tiny Benchmark*. NeurIPS Datasets and Benchmarks Track (arXiv:2106.07597).
6. Lin, J., Zhu, L., Chen, W.-M., Wang, W.-C., Gan, C., & Han, S. (2022). *On-Device Training Under 256KB Memory*. Advances in Neural Information Processing Systems (NeurIPS 2022, arXiv:2206.15472).
