---
schema_version: '1.0'
id: neuromorphic-sensing
title: 神经形态感知与计算
layer: 1
content_type: survey
difficulty: advanced
reading_time: 16
prerequisites:
  - event-camera-dvs-iot
  - neural-network-quantization-int8
tags:
  - 神经形态
  - SNN
  - DVS
  - Loihi
  - Akida
  - 事件传感
  - 低功耗AI
---
# 神经形态感知与计算

在安防哨兵、工业高速旋转机械监测与电池供电常开（Always-On）节点中，传统“帧相机 + 同步卷积神经网络”架构存在致命的能效错配：一颗 $640 \times 480$ 的 CMOS 图像传感器以 30 fps 采样静止走廊时，每秒钟仍要通过 MIPI/DVP 总线搬运 $9.2\ \mathrm{MB}$ 完全重复的背景像素，后端处理器每帧执行数亿次定周期乘累加（MAC），99% 以上的电能消耗在“确认画面没有变化”上。**神经形态感知与计算**从传感像素和计算基元两层彻底切掉全局同步采样时钟：前端采用**动态视觉传感器（Dynamic Vision Sensor, DVS）**或硅耳蜗，仅在局部物理量相对变化越过阈值时异步吐出微秒级事件；后端采用**脉冲神经网络（Spiking Neural Network, SNN）**与近存事件路由核，实现“无事件即零动态翻转”的微瓦至毫瓦级端侧感知 [1, 2, 3]。

---

## 1. DVS 事件相机对数感光机理与触发方程

### 1.1 像素级对数跨阻与开关电容差分电路

与传统 APS（Active Pixel Sensor）在固定曝光时间内对光电流 $I_{\mathrm{ph}}$ 线性积分不同，DVS 的每个像素内置**对数光电受体 + 开关电容差分放大器 + 双阈值比较器** [1, 2]：

```text
入射光强 I(x,y,t)
   │
   ▼
[光电二极管 PD] ──► I_ph ∝ I ──► [亚阈值 MOS 对数跨阻级] ──► V_p = V_0 + (n·k·T/q)·ln(I_ph)
                                                               │
                     ┌────── 复位开关 (发放事件后锁存新基准 V_ref) ◄──────┐
                     ▼                                                   │
              [电容耦合差分放大器 -A_c·(V_p - V_ref)]                    │
                     │                                                   │
                     ├──► 高于 ON 阈值  (+V_th) ──► 输出极性 p = +1 ─────┤──► AER 异步仲裁总线
                     └──► 低于 OFF 阈值 (-V_th) ──► 输出极性 p = -1 ─────┘    吐出四元组 (x, y, t, p)
```

设 $t_{\mathrm{last}}$ 为像素 $(x, y)$ 上一次发放事件的时刻，此后当对数光强变化量 $\Delta \ln I(x, y, t)$ 达到对比度阈值 $C > 0$ 时，比较器立即触发事件 $e_k = (x_k, y_k, t_k, p_k)$ 并瞬间复位电容参考电位 [2]：

$$
\Delta \ln I(x, y, t) = \ln I(x, y, t) - \ln I(x, y, t_{\mathrm{last}}) = \ln\!\left(\frac{I(x, y, t)}{I(x, y, t_{\mathrm{last}})}\right) = p \cdot C, \qquad p \in \{-1, +1\}
$$

各项物理意义与硬件指标直接挂钩：
- **对比度阈值 $C$**（典型可调范围 $0.10\text{–}0.35$）：$C = 0.15$ 意味着像素局部亮度相对增加 $\exp(0.15) - 1 \approx +16.2\%$ 时触发一个 `ON` 事件（$p=+1$），相对下降 $1 - \exp(-0.15) \approx -13.9\%$ 时触发一个 `OFF` 事件（$p=-1$）。注意：触发条件**仅取决于相对对比度比率，与环境绝对照度 $I$ 无关**；
- **超宽场景内动态范围（$>120\ \mathrm{dB}$）**：亚阈值 MOS 管在光电流横跨 $1\ \mathrm{fA}$ 至 $10\ \mathrm{nA}$（6 个数量级，即 $20 \log_{10}(10^6) = 120\ \mathrm{dB}$）时均保持对数响应（如 Sony/Prophesee IMX636 实测达 $124\ \mathrm{dB}$ [8]，传统全局快门 CMOS 仅约 $60\ \mathrm{dB}$），隧道出口强光与阴影暗处可同场无过曝检测；
- **微秒级时间分辨率**：每个像素独立响应，无需等待整帧读出，事件时间戳 $t_k$ 分辨率达 $1\ \mu\mathrm{s}$，高速旋转叶片或弹道目标完全无运动模糊。

---

## 2. LIF 脉冲神经元动力学与系统功耗手算账本

### 2.1 泄漏积分发放（LIF）连续与离散方程

SNN 中最主流的硬件可实现基元是**泄漏积分发放（Leaky Integrate-and-Fire, LIF）神经元** [4, 5]。其生物 RC 膜电路连续时间微分方程为：

$$
\tau_m \frac{dV(t)}{dt} = -\bigl(V(t) - V_{\mathrm{rest}}\bigr) + R_m I_{\mathrm{syn}}(t)
$$

其中 $V(t)$ 为膜电位，$\tau_m = R_m C_m$ 为膜时间常数（典型 $5\text{–}20\ \mathrm{ms}$），$V_{\mathrm{rest}}$ 为静息电位（工程实现常归零 $V_{\mathrm{rest}} = 0$）。在数字神经形态核（时间步 $\Delta t$）中，令衰减因子 $\beta = \exp(-\Delta t / \tau_m) \in (0, 1)$，第 $t$ 步输入脉冲向量为 $s_i[t] \in \{0, 1\}$，突触权重为 $w_i$，阈值为 $V_{\mathrm{th}}$，采用“软复位（减阈值保留余量，减少信息丢失）”的离散迭代方程为 [5]：

$$
\begin{aligned}
U[t] &= \beta \, V[t-1] + \sum_{i} w_i \, s_i[t] \\
S_{\mathrm{out}}[t] &= \Theta\!\bigl(U[t] - V_{\mathrm{th}}\bigr) = \begin{cases} 1, & U[t] \ge V_{\mathrm{th}} \\ 0, & U[t] < V_{\mathrm{th}} \end{cases} \\
V[t] &= U[t] - S_{\mathrm{out}}[t] \cdot V_{\mathrm{th}}
\end{aligned}
$$

由于输入 $s_i[t] \in \{0, 1\}$ 是二值脉冲，$\sum_i w_i s_i[t]$ **彻底消除了乘法器**——硬件仅在收到 $s_i[t] = 1$ 的地址事件（AER）时，从本地突触 SRAM 取出 $w_i$ 执行一次**纯加法累加（Accumulate, AC）**。

### 2.2 不跳步算例：LIF 积分发放推演与 AC vs MAC 功耗账本

**（1）单神经元 4 步积分发放手算**：
设时间步 $\Delta t = 1\ \mathrm{ms}$，膜时间常数 $\tau_m = 4.48\ \mathrm{ms} \implies \beta = \exp(-1/4.48) = 0.80$，发放阈值 $V_{\mathrm{th}} = 1.00$，初始膜电位 $V[0] = 0$。该神经元连接 2 个输入突触，权重 $w_1 = +0.60, w_2 = +0.50$。输入脉冲序列在 $t=1..4$ 分别为 $s_1 = [1, 0, 1, 1]$，$s_2 = [0, 1, 1, 0]$：
- **$t = 1$**：突触电流 $I[1] = 0.60 \times 1 + 0.50 \times 0 = 0.60$；积分电位 $U[1] = 0.80 \times 0 + 0.60 = 0.60 < 1.00$ $\implies$ $S_{\mathrm{out}}[1] = 0$，$V[1] = 0.60$。
- **$t = 2$**：突触电流 $I[2] = 0.60 \times 0 + 0.50 \times 1 = 0.50$；泄漏后积分 $U[2] = 0.80 \times 0.60 + 0.50 = 0.48 + 0.50 = 0.98 < 1.00$（距阈值仅差 $0.02$，未发放）$\implies$ $S_{\mathrm{out}}[2] = 0$，$V[2] = 0.98$。
- **$t = 3$**：双突触同步到达脉冲，$I[3] = 0.60 + 0.50 = 1.10$；积分电位 $U[3] = 0.80 \times 0.98 + 1.10 = 0.784 + 1.10 = 1.884 \ge 1.00$ $\implies$ **触发脉冲 $S_{\mathrm{out}}[3] = 1$**，软复位后剩余电位 $V[3] = 1.884 - 1.00 = 0.884$。
- **$t = 4$**：$I[4] = 0.60$；$U[4] = 0.80 \times 0.884 + 0.60 = 0.7072 + 0.60 = 1.3072 \ge 1.00$ $\implies$ **连续第二次发放 $S_{\mathrm{out}}[4] = 1$**，$V[4] = 0.3072$。

**（2）端侧常开视觉监控功耗对比算例**：
考虑一个室内走廊入侵/跌倒检测前端，分辨率 $128 \times 128$，对比“30 fps INT8 CNN”与“DVS + 3 层卷积 SNN”的计算动态功耗（以 45 nm CMOS 标准工艺算术能耗为基准：8-bit INT8 MAC + 本地 SRAM 读约 $1.2\ \mathrm{pJ/op}$，神经形态异步本地 SRAM 突触累加 AC 约 $0.35\ \mathrm{pJ/op}$）：
- **传统 INT8 CNN 路径**：每帧网络计算量为 $4.0 \times 10^7\ \mathrm{MACs}$，无论有无人经过，30 fps 恒定执行 $1.2 \times 10^9\ \mathrm{MAC/s}$。仅算子与 SRAM 访问动态功耗即为 $1.2 \times 10^9 \times 1.2\ \mathrm{pJ} = 1.44\ \mathrm{mW}$，加上 CMOS 图像传感器持续扫帧读出（约 $35\ \mathrm{mW}$）与 MIPI/DMA 搬运，前端常开总功耗稳定在 **$40\text{–}60\ \mathrm{mW}$**。
- **DVS + 异步 SNN 路径**：
  - 走廊**无人静止期（占全天 95% 时间）**：DVS 仅输出约 $500\ \mathrm{events/s}$ 的背景暗电流散粒噪声，经片上时空相关性滤波（Background Activity Filter）后进入 SNN 的有效发放率 $< 0.05\%$，核心动态计算功耗降至 **$1\ \mu\mathrm{W}$ 以下**，主要由 DVS 模拟偏置静态功耗（如 SynSense Speck 集成 DVS+SNN 单芯片静默态实测总功耗约 **$0.4\text{–}1.5\ \mathrm{mW}$**）主导；
  - **行人穿过期（占全天 5% 时间）**：运动边缘激活约 $3\%$ 神经元突触事件，等效每秒触发 $4.0 \times 10^7 \times 100\ \mathrm{Hz} \times 0.03 = 1.2 \times 10^8\ \mathrm{AC/s}$，计算动态功耗为 $1.2 \times 10^8 \times 0.35\ \mathrm{pJ} = 42\ \mu\mathrm{W}$，全芯片峰值功耗约 **$5\text{–}12\ \mathrm{mW}$**。
  - **全天平均能耗对比**：神经形态常开哨兵全天平均功耗约 $1.8\ \mathrm{mW}$，较帧相机方案降低约 **25×–30×**，且端到端响应延迟从帧间隔 $33.3\ \mathrm{ms}$ 缩短至 **$1\text{–}3\ \mathrm{ms}$**。

---

## 3. 主流神经形态处理器与 SNN 训练路径

### 3.1 芯片架构选型矩阵（区分异步脉冲核与近存非脉冲核）

工程选型时必须看清芯片底层究竟是**异步脉冲事件核**还是**受脑启发近存同步推理核**（例如 IBM NorthPole 虽源于 TrueNorth 团队，但已完全去掉脉冲时序，属于全片上 SRAM 近存 INT8/INT4/INT2 张量加速器 [6]）：

| 芯片型号 | 架构范式 | 核心规模与工艺 | 传感器直连与接口 | 典型实测功耗区间 | 工程定位与软件栈 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Intel Loihi / Loihi 2** [3] | 异步网格路由 + 可编程脉冲核 | 128 核 / 最高 100 万神经元（Intel 4） | AER 并口 / SPI / 以太网封装板 | $20\text{–}200\ \mathrm{mW}$（核心层） | 科研标杆，支持片上三因子 STDP 学习；Lava 框架 |
| **SynSense Speck (DVS+SNN)** | 单芯片集成 $128\times 128$ DVS + 异步卷积 SNN | 9 个异步 SNN 核 / 32 万突触 | 传感器与计算核片内直连（免外部总线） | 静默 $<1\ \mathrm{mW}$，工作 $1\text{–}7\ \mathrm{mW}$ | 电池供电超低功耗视觉手势/在位唤醒；Sinabs (PyTorch) |
| **SynSense Xylo Audio** | 面向听觉频带的低维同步/异步 SNN | 16 输入通道 + 1000 隐藏 LIF 神经元 | PDM/模拟麦克风 + SPI | 常开监听约 $100\text{–}300\ \mu\mathrm{W}$ | 关键词检测、工业轴承异响常开监测；Rockpool |
| **BrainChip Akida (AKD1000)** | 事件域稀疏卷积核（支持 1/2/4-bit） | 80 NPU 节点 / 28 nm（亦售 RTL IP） | PCIe / USB / MCU 总线协处理 | 数 $\mathrm{mW}$ 至 $300\ \mathrm{mW}$ | 接近传统边缘 CNN 工程师习惯；MetaTF 转换部署 |
| **IBM NorthPole** [6] | **无脉冲**近存空间计算（消除片外 DRAM） | 256 核 / 224 MB 片上 SRAM / 12 nm | 主机 PCIe 张量输入 | 典型板卡级 $12\text{–}60\ \mathrm{W}$ | 边缘服务器极高帧率/瓦 ResNet/ViT 推理，**非微瓦 IoT 节点** |

### 3.2 代理梯度（Surrogate Gradient）直接训练实现

把预训练 ANN 转换为频率编码 SNN 虽然无需重训，但为了用脉冲计数逼近连续激活值，往往需要跑 $T = 64\text{–}256$ 个时间步，导致推理延迟和总脉冲能耗反超原版 INT8 ANN。当前端侧低延迟 SNN（$T = 4\text{–}16$ 步）主流采用**代理梯度时间反向传播（BPTT）** [5]：前向严格使用阶跃函数 $\Theta(x)$ 发放二值脉冲；反向传播将不可导的狄拉克脉冲导数替换为平滑的快速 Sigmoid 导数 $\frac{\partial S}{\partial U} \approx \frac{1}{(1 + \alpha \lvert U - V_{\mathrm{th}} \rvert)^2}$：

```python
import torch
import torch.nn as nn

class FastSigmoidSpike(torch.autograd.Function):
    @staticmethod
    def forward(ctx, mem_minus_vth: torch.Tensor, slope: float = 10.0) -> torch.Tensor:
        ctx.save_for_backward(mem_minus_vth)
        ctx.slope = slope
        return (mem_minus_vth >= 0.0).float()

    @staticmethod
    def backward(ctx, grad_output: torch.Tensor):
        (x,) = ctx.saved_tensors
        # 代理梯度: 1 / (1 + slope * |U - V_th|)^2，仅在阈值附近窗口传递有效梯度
        surrogate_grad = 1.0 / (1.0 + ctx.slope * x.abs()).pow(2)
        return grad_output * surrogate_grad, None

class LIFLayer(nn.Module):
    def __init__(self, in_features: int, out_features: int, beta: float = 0.8, v_th: float = 1.0):
        super().__init__()
        self.fc = nn.Linear(in_features, out_features, bias=False)
        self.beta = beta
        self.v_th = v_th

    def forward(self, spike_seq: torch.Tensor) -> torch.Tensor:
        # spike_seq shape: (T, Batch, in_features) -> 输出脉冲序列: (T, Batch, out_features)
        T, batch_size, _ = spike_seq.shape
        mem = torch.zeros(batch_size, self.fc.out_features, device=spike_seq.device)
        out_spikes = []
        for t in range(T):
            mem = self.beta * mem + self.fc(spike_seq[t])
            spk = FastSigmoidSpike.apply(mem - self.v_th)
            mem = mem - spk * self.v_th  # 软复位
            out_spikes.append(spk)
        return torch.stack(out_spikes, dim=0)
```

---

## 4. 真实失效边界与工程代价

1. **纯静态纹理“致盲”**
   - **失效机理**：当事件相机与被测目标完全相对静止且光照恒定时，$d(\ln I)/dt = 0$，DVS 输出为纯零事件，无法像帧相机一样读取静止仪表指针读数、二维码或静态裂纹。
   - **工程对策**：静态识别任务切勿强上纯 DVS；若需兼顾微瓦级运动唤醒与高精细静态取证，采用“DVS/PIR 异步触发唤醒 + 按需点亮 RGB CMOS 抓拍单帧”的异构双模架构（或 DAVIS 同像素双路传感器 [2]）。
2. **工频照明频闪引发“事件风暴（Event Storm）”撑爆总线与功耗**
   - **失效机理**：室内廉价 LED 灯或荧光灯存在 100 Hz / 120 Hz 深度调光频闪，全视野数十万像素每 $10\ \mathrm{ms}$ 同步跨过对比度阈值 $C$，瞬间产生 $>5 \times 10^7\ \mathrm{events/s}$ 的洪峰流量，不仅填满 AER 仲裁队列造成微秒时间戳严重排队失真，还会把后端 SNN 的稀疏优势彻底打穿，功耗飙升数十倍。
   - **工程对策**：在传感器片上开启硬件抗频闪带阻滤波器（如 Prophesee IMX636 内置 Anti-Flicker 模块滤除 $50\text{–}500\ \mathrm{Hz}$ 周期事件 [8]），并在暗光环境下适当调高 `ON/OFF` 偏置阈值 $C$。
3. **高温暗电流热像素（Hot Pixels）与系统级 I/O 功耗倒挂**
   - **失效机理**：① 工业现场环境温度升至 $65\ ^\circ\mathrm{C}$ 以上时，光电二极管反向结漏电流每升高约 $8\text{–}10\ ^\circ\mathrm{C}$ 翻倍，缺陷像素因电容漏电反复自发触发伪事件；② 许多论文仅报告“神经形态计算核 $50\ \mu\mathrm{W}$”，却隐瞒了用 USB 3.0 或 FPGA 桥接外部 DVS 模组时板级 SerDes 与电平转换吃掉的 $300\ \mathrm{mW}$ [7]。
   - **工程对策**：定期标定并屏蔽高频自激的 Hot Pixel 掩码表；评估端侧方案必须采用 NeuroBench [7] 系统级口径，测量包含传感器偏置、片间接口与电源转换效率在内的整板每推理焦耳数（$\mathrm{mJ/inference}$）。
4. **模组成本门槛**
   - **失效边界**：工业级高清事件相机模组（如百万像素级 EVK）单套采购价仍在数百至数千美元区间，远高于 2 美元的消费级 MIPI CMOS 模组；仅在高速无模糊测量、$120\ \mathrm{dB}$ 逆光安全监测或单芯片集成亚毫瓦视觉哨兵场景具备正向 ROI。

---

## 5. 参考文献

[1] Lichtsteiner, P., Posch, C., & Delbruck, T. "A 128×128 120 dB 15 μs Latency Asynchronous Temporal Contrast Vision Sensor." *IEEE Journal of Solid-State Circuits (JSSC)*, 43(2), 566–576, 2008.
[2] Gallego, G., Delbrück, T., Orchard, G., et al. "Event-Based Vision: A Survey." *IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI)*, 44(1), 154–180, 2022.
[3] Davies, M., Srinivasa, N., Lin, T.-H., et al. "Loihi: A Neuromorphic Manycore Processor with On-Chip Learning." *IEEE Micro*, 38(1), 82–99, 2018.
[4] Maass, W. "Networks of Spiking Neurons: The Third Generation of Neural Network Models." *Neural Networks*, 10(9), 1659–1671, 1997.
[5] Neftci, E. O., Mostafa, H., & Zenke, F. "Surrogate Gradient Learning in Spiking Neural Networks: Bringing the Power of Gradient-Based Optimization to Spiking Neural Networks." *IEEE Signal Processing Magazine*, 36(6), 51–63, 2019.
[6] Modha, D. S., Akopyan, F., Andreopoulos, A., et al. "Neural Inference at the Frontier of Energy, Space, and Time (NorthPole)." *Science*, 382(6668), 329–335, 2023.
[7] Yik, J., Van den Berghe, K., den Blanken, D., et al. "The NeuroBench Framework for Benchmarking Neuromorphic Computing Algorithms and Systems." *Nature Communications*, 16, 1545, 2025.
[8] Sony Semiconductor Solutions & Prophesee. *IMX636 / Metavision Gen4.1 HD Event-Based Vision Sensor Datasheet*, 2022.
