---
schema_version: '1.0'
id: hardware-aware-nas-embedded-devices
title: 512MB 内存以下嵌入式设备上的硬件感知 NAS
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - nas-edge-models
  - model-compression-edge
  - on-device-training
tags:
  - NAS
  - Embedded AI
  - TinyML
  - MCU
  - 硬件感知
target_paper:
  title: "Running hardware-aware neural architecture search on embedded devices under 512MB of RAM"
  authors:
    - Andrea Mattia Garavagno
    - Edoardo Ragusa
    - Paolo Gastaldo
    - Antonio Frisoli
  year: 2026
  doi: 10.1109/ICCE59016.2024.10444268
  url: https://arxiv.org/abs/2606.14824v1
---
# 512MB 内存以下嵌入式设备上的硬件感知 NAS

| 字段 | 内容 |
| :--- | :--- |
| **目标论文** | Running hardware-aware neural architecture search on embedded devices under 512MB of RAM |
| **作者** | Andrea Mattia Garavagno, Edoardo Ragusa, Paolo Gastaldo, Antonio Frisoli (Scuola Superiore Sant'Anna & Univ. of Genoa) |
| **发表与标识** | IEEE ICCE 2024 (`DOI: 10.1109/ICCE59016.2024.10444268`) / [arXiv:2606.14824v1](https://arxiv.org/abs/2606.14824v1) |
| **配套开源库** | NanoNAS (`https://github.com/AndreaMattiaGaravagno/NanoNAS`) |

---

## 1 具体场景与真问题：“为边缘搜模型” vs “直接在边缘板上搜模型”

在主流边缘智能范式中，MCUNet（Lin et al., NeurIPS 2020 [3]）与 Once-for-All（Cai et al., ICLR 2020 [4]）解决的是“**在云端 GPU 集群上为边缘设备搜索模型（NAS *for* Edge）**”。然而在三类真实的物联网现场，云端搜索回路根本走不通：
1. **数据隐私不出域的本地网关特化**：医疗居家监护、穿戴式康复外骨骼肌电（sEMG）采集或工厂专有产线视觉唤醒，传感器节点（如仅有 $20\text{--}64\text{ KB}$ SRAM 的 STM32L0/L4 微控制器）把采集到的本地工况数据通过 BLE/UART 汇聚给现场**边缘网关（IoT Gateway）**，法规严禁原始图像或生理波形上传公有云，网关必须在本地针对该用户/产线的分布定制出能烧录进下游传感器 MCU 的微型 CNN（Garavagno et al., GatewayNAS [5]）。
2. **极低成本单板机（SBC）内存天花板**：现场网关通常不是昂贵的服务器，而是像 **Raspberry Pi Zero 2 W**（仅 **$512\text{ MB}$ LPDDR2**）、**Raspberry Pi 3 Model A+**（$512\text{ MB}$）或处于低内存容器配额下的 **NVIDIA Jetson Nano** 这类几十美元的嵌入式 Linux 开发板，且往往只有多核 ARM Cortex-A53 CPU，无可用大容量独立显存。

这就抛出了一个极其尖锐的系统工程问题：**为什么在工作站上看似轻量的可微超网或 One-Shot NAS 代码，一放到 $<512\text{ MB}$ RAM 的嵌入式单板机上启动就会立刻触发 Linux OOM Killer 进程强杀？**

---

## 2 内存死穴：为什么传统超网 NAS 在 $<512\text{ MB}$ 单板机上必崩？

在一块物理总内存为 $512\text{ MB}$（$524{,}288\text{ KB}$）的 Raspberry Pi Zero 2 W 上运行基于 Python 深度学习框架的架构搜索时，物理 RAM 被四部分刚性瓜分：

| 内存驻留项 | 传统超网 NAS（DARTS / OFA 类）峰值占用 | 低内存嵌入式 NAS（NanoNAS 类）受控占用 | 崩溃/受控机理说明 |
| :--- | :--- | :--- | :--- |
| **1. Linux 内核与系统守护进程** | $\sim 110\text{--}140\text{ MB}$ | $\sim 110\text{--}140\text{ MB}$ | 内核页表、网络栈、文件系统元数据刚性开销，用户态真实可用上限仅剩 **$\sim 370\text{--}400\text{ MB}$** |
| **2. Python 解释器 + DL 动态库（RSS）** | $\sim 220\text{--}320\text{ MB}$ | $\sim 160\text{--}210\text{ MB}$ | 导入完整 TensorFlow / PyTorch C++ 算子库后的常驻内存基线；未开始建图已吃掉过半可用预算 |
| **3. 计算图激活 + 权重 + Adam 状态** | **$250\text{--}800\text{ MB}+$（直接 OOM！）** | **$<40\text{--}80\text{ MB}$** | 超网需同时驻留多分支候选算子权重（参数 + 梯度 + Adam 一二阶动量 $m,v$ 共 $4\times$ 体积）及整网多路径前向激活张量 |
| **4. 数据集缓冲与跨轮次分配器碎片** | $100\text{--}300\text{ MB}+$（随迭代单调泄漏） | **$<30\text{ MB}$（磁盘流式 mini-batch + 显式图销毁）** | 连续循环构建数百个候选子图时，若不清理解释器全局 Graph 和底层内存池碎片，RSS 会逐轮爬升直至崩溃 |
| **合计宿主机峰值 RAM** | **$>680\text{--}1{,}500\text{ MB}$（必死）** | **$\sim 340\text{--}460\text{ MB} < 512\text{ MB}$** | 无需开启极度拖慢寿命的 SD 卡 Swap 即可在物理 RAM 内跑完完整搜索 |

**关键洞察**：超网（Supernet）范式的本质是“**用空间（同时把所有候选路径塞进一张巨型计算图驻留内存）换时间（权重共享）**”。当搜索宿主本身的可用用户态内存只剩不到 $380\text{ MB}$、而搜索的目标又是参数量仅 $10\text{K}\text{--}50\text{K}$ 的超微型 MCU 网络时，强行套用超网完全是本末倒置——**单次只在内存里实例化一个几十 KB 的候选微型 CNN，评完立刻彻底释放内存**，内存开销立刻下降两个数量级！

---

## 3 核心机制：面向极小 MCU 的内存受限硬件感知搜索回路

Garavagno et al.（ICCE 2024 / arXiv:2606.14824 [1] 及配套 NanoNAS 框架 [2]）设计了一套专为“**宿主机 $<512\text{ MB}$ RAM、目标机 $<50\text{ KiB}$ SRAM 超低功耗 MCU**”量身定制的轻量级硬件感知 NAS 流水线。其核心由三层紧耦合机制构成：

### 3.1 去膨胀化的超低功耗 MCU 专属搜索空间

面向 STM32L0/L1/L4 或 Arduino Nano 33 BLE 等仅有几十 KiB SRAM 的传感器节点，MobileNetV2 式的 $6\times$ 倒残差扩展块（见 [model-compression-edge](model-compression-edge.md) 第 1 节算例）在浅层会产生数百 KB 激活，属于天然非法区。作者将搜索空间严格收紧为无分支膨胀的**串行微型卷积/深度可分离卷积拓扑**：
- 输入端支持按传感任务定制低分辨率窗口（如视觉唤醒采用 $50 \times 50$，穿戴传感器采用紧凑 1D/2D 窗）；
- 主干由可变深度的卷积 Stage 串联：每层在标准卷积（Standard Conv）与深度可分离卷积（Depthwise Separable Conv）、核尺寸（如 $3\times 3 / 5\times 5$）、步长/池化下采样开关及受限通道档位之间组合，尾部接全局池化（Global Average Pooling，彻底砍掉参数爆炸的全连接 Flatten 层）与轻量分类头。

### 3.2 零计算图实例化的前置解析式硬件门禁（Analytical Hardware Gate）

在宿主机（树莓派 Zero 2 W）上，**绝不为违背目标 MCU 物理边界的候选架构分配哪怕 1 字节的深度学习张量内存**。每次搜索器采样出一个架构编码 $\alpha$ 后，先通过纯标量算术公式在微秒级精确核算目标 INT8 部署态下的三项刚性硬件账本：

1. **目标 MCU 峰值运行时激活内存 $M_{\mathrm{RAM}}(\alpha)$（受限于 SRAM 阈值 $R_{\max}$）**：
    无分支串行拓扑在嵌入式推理引擎（如 STM32 X-CUBE-AI 或 TFLite Micro 乒乓缓冲）中执行第 $l$ 层时，只需同时驻留该层输入张量 $\mathcal{T}_{\mathrm{in}}^{(l)}$ 与输出张量 $\mathcal{T}_{\mathrm{out}}^{(l)}$（外加深度可分离卷积内部中间特征或算子暂存缓冲区 $B_{\text{ws}}^{(l)}$）：

    $$M_{\mathrm{RAM}}(\alpha) = \max_{l \in \{1, \dots, L\}} \left( b_a \cdot \left|\mathcal{T}_{\mathrm{in}}^{(l)}\right| + b_a \cdot \left|\mathcal{T}_{\mathrm{out}}^{(l)}\right| + B_{\mathrm{ws}}^{(l)} \right) \le R_{\max}$$

    其中 INT8 量化下每元素字节数 $b_a = 1\text{ B}$。
2. **目标 MCU 静态模型存储 $M_{\mathrm{Flash}}(\alpha)$（受限于 Flash 阈值 $F_{\max}$）**：

    $$M_{\mathrm{Flash}}(\alpha) = \sum_{l=1}^{L} \left( b_w \cdot |W^{(l)}| + b_{\text{bias}} \cdot |\mathbf{b}^{(l)}| \right) \le F_{\max}$$

    其中 INT8 权重 $b_w = 1\text{ B}$，INT32 累加偏置 $b_{\text{bias}} = 4\text{ B}$。
3. **计算复杂度与能耗/延迟紧耦合代理 $\mathrm{MACs}(\alpha)$**：
    在无乱序缓存与无复杂动态调频的单核 Cortex-M0+/M3/M4 微控制器上，有规律的 INT8 卷积执行周期数与乘累加总数 $\mathrm{MACs}(\alpha)$ 呈极高线性相关（Pearson $r > 0.95$），直接限定单帧推理延迟与微焦耳级能耗上限。

凡是 $M_{\mathrm{RAM}}(\alpha) > R_{\max}$ 或 $M_{\mathrm{Flash}}(\alpha) > F_{\max}$ 的候选点当场淘汰重采——**不建图、不加载优化器、零内存碎片的纯数学过滤**排除了空间里绝大多数无效点。

### 3.3 内存零累积的轻量代理评估与宿主机内存闭环

对于通过硬件门禁的合法微型候选架构 $\alpha$：
1. **单模型短周期代理评估 + 早停（Early-Stopping Proxy）**：每次仅在内存中构建当前这**唯一一个**参数量仅 $10\text{K}\text{--}30\text{K}$ 的微型 CNN，采用磁盘流式小批次（Streaming Mini-batch）数据管道喂入降采样训练子集，配合少量代理训练 epoch 与早停准则快速获取验证集适应度得分，与硬件占用共同构成多目标适应度指引搜索方向（衍生进化/无导数局部搜索）。
2. **宿主机显式内存回收**：每个候选网络打分记录完毕后，立即清除框架后台会话（`clear_session()` + 垃圾回收 `gc.collect()` 或子进程退出归还物理页），确保第 $1$ 轮与第 $200$ 轮迭代的宿主机 RSS 水位线严格持平，彻底杜绝嵌入式板长时运行 OOM。

---

## 4 最小手算算例：20 KiB SRAM 极限 MCU 的逐层内存分解

为什么论文能搜出跑在 **STM32L0 级别（仅 $20\text{ KiB} = 20{,}480\text{ B}$ 可用激活预算）** 上的 Visual Wake Words（VWW）视觉模型？我们手算一组 $50 \times 50$ RGB 输入（INT8，$1\text{ B}$/元素）在前两层的乒乓内存峰值，对比“非法结构”与“NanoNAS 搜出的紧凑结构”：

- **输入帧张量 $\mathcal{T}_0$**：形状 $[1, 3, 50, 50]$，占用字节数 $3 \times 50 \times 50 \times 1\text{ B} = \mathbf{7{,}500\text{ B}}$（$7.32\text{ KiB}$）。
- **错误示范（常规步长 $s=1$、通道 $C_1 = 16$ 的首层卷积）**：
    输出 $\mathcal{T}_1$ 形状为 $[1, 16, 50, 50]$，单张输出激活就要 $16 \times 50 \times 50 = 40{,}000\text{ B} = 39.06\text{ KiB}$；加上输入共存共需 $47{,}500\text{ B} = \mathbf{46.39\text{ KiB}} > 20\text{ KiB}$，第 1 层尚未算完就内存溢出！
- **NanoNAS 合规拓扑（首层强制 stride $s=2$ 下采样、受限通道 $C_1 = 8$）**：
    1. **Layer 1（$3\times 3$ Conv, stride=2, padding=1, $3 \to 8$ 通道）**：
    - 输出 $\mathcal{T}_1$ 形状降至 $[1, 8, 25, 25]$，字节数 $8 \times 25 \times 25 = \mathbf{5{,}000\text{ B}}$（$4.88\text{ KiB}$）；
    - 权重 Flash：$8 \times 3 \times 3 \times 3 \times 1\text{ B} + 8 \times 4\text{ B} = 216 + 32 = 248\text{ B}$；
    - **Layer 1 双缓冲峰值 SRAM**：$|\mathcal{T}_0| + |\mathcal{T}_1| = 7{,}500 + 5{,}000 = \mathbf{12{,}500\text{ B}}$（$12.21\text{ KiB}$），算上 CMSIS-NN 两列 `im2col` 暂存缓冲（$2 \times 3 \times 3 \times 3 \times 2\text{ B} = 108\text{ B}$）共 $12.31\text{ KiB} \le 20\text{ KiB}$！
    2. **Layer 2（$3\times 3$ Depthwise Separable Conv, stride=1, $8 \to 16$ 通道，释放 $\mathcal{T}_0$ 所在缓冲槽复用）**：
    - DW 中间输出 $\mathcal{T}_{2a}$ 形状 $[1, 8, 25, 25]$（$5{,}000\text{ B}$），与输入 $\mathcal{T}_1$ 共存峰值 $5{,}000 + 5{,}000 = 10{,}000\text{ B}$；
    - PW $1\times 1$ 输出 $\mathcal{T}_{2b}$ 形状 $[1, 16, 25, 25]$（$10{,}000\text{ B}$），与 $\mathcal{T}_{2a}$ 共存峰值 $5{,}000 + 10{,}000 = \mathbf{15{,}000\text{ B}}$（$14.65\text{ KiB} \le 20\text{ KiB}$）；
    - Layer 2 后接 $2\times 2$ MaxPool 下采样至 $[1, 16, 12, 12]$（仅 $2{,}304\text{ B}$），后续深层即便通道扩至 $32$ 或 $64$（$[1, 64, 6, 6] = 2{,}304\text{ B}$），激活内存也只会一路递减，全网峰值死死锁在前两层的 **$14.65\text{ KiB}$** 以内！

---

## 5 实验对比：跨 MCU 档位精度-内存-搜索耗时与能耗账本

综合 Garavagno et al.（ICCE 2024 [1]、IEEE Sensors Letters [2] 及 GatewayNAS [5]）在标准 TinyML 视觉基准 **Visual Wake Words（VWW，有人/无人二分类，$50 \times 50$ 输入）** 上面向三档 STM32 超低功耗微控制器的搜索结果：

| 目标 MCU 硬件档位 | 典型芯片预算参考 | 搜出模型峰值激活 RAM | 权重 Flash 占用 | 乘累加数（MACs） | VWW 测试集准确率 | 无 GPU 纯 CPU 搜索耗时 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **STM32L0 极小档** | Cortex-M0+（$20\text{ KiB}$ SRAM 级） | **$\sim 20.0\text{ KiB}$** | **$\sim 10.7\text{ KiB}$** | $0.41\text{ M}$ | **$71.7\%$** | $\sim 1\text{ h } 39\text{ m}$ |
| **STM32L1 轻量档** | Cortex-M3（$32\text{--}48\text{ KiB}$ SRAM 级） | **$\sim 24.0\text{ KiB}$** | **$\sim 21.1\text{ KiB}$** | $0.66\text{ M}$ | **$74.1\%$** | $\sim 2\text{ h } 39\text{ m}$ |
| **STM32L4 传感档** | Cortex-M4（$64\text{--}128\text{ KiB}$ SRAM 级） | **$\sim 28.5\text{ KiB}$** | **$\sim 23.7\text{ KiB}$** | $1.27\text{ M}$ | **$77.0\%$** | $\sim 3\text{ h } 17\text{ m}$ |

*(注：上表时间基准测自无独立 GPU 的标准消费级笔记本 CPU，移植至 Raspberry Pi Zero 2 W / Pi 4 / Jetson Nano 受限内存模式时全程内存占用严格控制在 $<512\text{ MB}$ 以内，按 ARM Cortex-A53 单板机满载功耗 $\approx 2.5\text{ W}$ 折算，即便在单板机上连续搜索 $6\text{--}8$ 小时，总搜索电能消耗也仅为 $2.5\text{ W} \times 8\text{ h} = \mathbf{20\text{ Wh} = 72\text{ kJ}}$，尚不足一块 $400\text{ W}$ 云端 GPU 卡运行 $3$ 分钟的耗电量！)*

对比 MCUNet [3]：MCUNet 面向的是高一阶的 STM32F4/F7/H7（$256\text{--}512\text{ KB}$ SRAM，$1\text{--}2\text{ MB}$ Flash），能够以更高的分辨率跑出 $88\%+$ VWW 精度，但其 TinyNAS 超网训练本身需要云端多卡 GPU 数十小时且峰值内存远超数 GB；而 Garavagno et al. 切入的是 **MCUNet 难以直接驻留的 $<512\text{ MB}$ 本地边缘网关搜索宿主**与 **$<30\text{ KiB}$ SRAM 的极微传感节点目标**，两者在硬件谱系上形成明确互补。

---

## 6 失效边界与工程代价

1. **解析式内存公式与真实编译器运行时的余量偏差**：公式 $M_{\mathrm{RAM}} = \max_l (|\mathcal{T}_{\mathrm{in}}^{(l)}| + |\mathcal{T}_{\mathrm{out}}^{(l)}|)$ 只统计了纯特征张量。真实烧录到 STM32 时，TFLite Micro 的 `MicroInterpreter` 元数据头、算子双向对齐填充、以及 CMSIS-NN 为加速 $1\times 1 / 3\times 3$ 卷积额外开辟的 `int16_t` `im2col` 暂存缓冲区会多占 $2\text{--}8\text{ KiB}$ SRAM。工程设置搜索上限 $R_{\max}$ 时，**必须比芯片物理 SRAM 至少预留 $20\%\text{--}30\%$ 的栈与驱动安全余量**（例如 $32\text{ KiB}$ 物理 SRAM 的芯片，搜索门禁应设为 $R_{\max} \le 22\text{ KiB}$），否则搜出的模型在链接或启动阶段仍会 `Arena allocation failed`。
2. **短周期代理与降分辨率在复杂任务上的天花板**：$50 \times 50$ 低分辨率输入和微型串行无残差空间足以支撑二元存在检测（VWW）、关键词唤醒（Keyword Spotting）或低通道肌电手势分类；但遇到多类细粒度目标检测或强遮挡场景时，砍掉跳跃连接（因为残差分支需要长期跨层保留张量，多吃一份缓冲 RAM！）会导致深网梯度退化，短 epoch 代理评估的排序噪声也会急剧上升。
3. **边缘网关长时满载的热降频与存储寿命约束**：在无主动风扇散热的 Raspberry Pi Zero 2 W 上连续满载 4 核 ARM CPU 数小时做架构搜索，芯片核心温度越过 $80^\circ\text{C}$ 阈值后会触发动态降频（从 $1\text{ GHz}$ 降至 $600\text{ MHz}$），拉长搜索挂钟时间；同时流式读取本地数据集与频繁写 Checkpoint 必须挂载在 RAMDisk 或耐用工业 eMMC 上，严禁高频覆写廉价消费级 MicroSD 卡扇区以免引发网关存储介质损坏。

---

## 参考文献

[1] A. M. Garavagno, E. Ragusa, P. Gastaldo, and A. Frisoli, "Running hardware-aware neural architecture search on embedded devices under 512MB of RAM," in *Proc. IEEE 42nd Int. Conf. Consumer Electronics (ICCE)*, 2024, pp. 1–6. DOI: 10.1109/ICCE59016.2024.10444268. (Preprint: arXiv:2606.14824v1).

[2] A. M. Garavagno, E. Ragusa, A. Frisoli, and P. Gastaldo, "An Affordable Hardware-Aware Neural Architecture Search for Deploying Convolutional Neural Networks on Ultra-Low-Power Computing Platforms," *IEEE Sensors Letters*, vol. 8, no. 7, pp. 1–4, 2024. DOI: 10.1109/LSENS.2024.3411955.

[3] J. Lin, W.-M. Chen, Y. Lin, J. Cohn, C. Gan, and S. Han, "MCUNet: Tiny Deep Learning on IoT Devices," in *Proc. NeurIPS*, vol. 33, 2020, pp. 11711–11722. arXiv:2007.10319.

[4] H. Cai, C. Gan, T. Wang, Z. Zhang, and S. Han, "Once-for-All: Train One Network and Specialize it for Efficient Deployment," in *Proc. ICLR*, 2020. arXiv:1908.09791.

[5] A. M. Garavagno, E. Ragusa, A. Frisoli, and P. Gastaldo, "Searching Neural Architectures for Sensor Nodes on IoT Gateways," *Internet of Things*, 2024. arXiv:2407.16362.
