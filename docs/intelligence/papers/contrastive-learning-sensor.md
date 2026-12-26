---
schema_version: '1.0'
id: contrastive-learning-sensor
title: 对比学习在传感器数据中的应用
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - self-supervised-pretraining-device
tags:
- 对比学习
- SimCLR
- BYOL
- 传感器
- HAR
- InfoNCE
- 数据增强
---
# 对比学习在传感器数据中的应用

在可穿戴人体活动识别（HAR，如手环跌倒检测、工人作业姿态合规监测）和工业旋转设备状态监控中，传感器系统普遍处于“**无标签波形堆积如山，有标签样本贵如黄金**”的失衡状态：让现场设备以 $50\sim 200\text{ Hz}$ 连续录几百小时三轴加速度计与陀螺仪（IMU）数据几乎零成本，但要雇人同步架设摄像机逐秒对齐打上“上楼/下楼/绊倒/轴承轻微松动”标签，不仅人工成本极高，在医疗居家与车间场景还会触碰隐私红线[4][5]。更棘手的是，纯监督小模型在实验室受试者身上能跑到 $90\%$ 以上准确率，一换到新用户的手腕松紧度或新工位的安装倾角，准确率立刻暴跌 $15\sim 30$ 个百分点[5]。

**对比自监督学习（Contrastive Self-Supervised Learning）**的工程解法分两步走：先在网关或服务器上利用海量**无标签**现场传感波形预训练一个特征编码器，逼迫网络学会“忽略传感器安装角度和本底热噪声，抓住核心运动/振动动力学特征”；再把编码器量化下发到终端，仅用现场采集的 **$1\%\sim 5\%$ 极少量标注样本**训练一层不到 $1\text{ KB}$ 的线性分类头即可快速投产[3][5]。

然而，直接把计算机视觉的 SimCLR[1] 代码照搬到传感器时间序列上几乎必崩——核心症结就出在**数据增强破坏了物理频率与重力矢量语义**。本文推演 InfoNCE 损失梯度机制、拆解物理一致性时频数据增强准则，并结合 UCI-HAR 公开实测数据给出小样本与边缘部署方案。

---

## 1. InfoNCE 损失机制与温度系数的梯度物理含义

### 1.1 输入 → 双视图增强 → 投影归一化 → InfoNCE 输出

设一个训练批次包含 $N$ 个无标签多通道传感器时间窗 $\{x_k\}_{k=1}^{N}$，每个样本 $x_k \in \mathbb{R}^{C \times L}$（例如 UCI-HAR 数据集：三轴总加速度 + 三轴净体加速度 + 三轴角速度 $C=9$ 或常用六轴 $C=6$，采样率 $f_s = 50\text{ Hz}$，窗长 $L = 128$ 点对应 $2.56\text{ s}$ 物理时长）。

1. **物理一致性双视角采样**：对每个原始窗口 $x_k$ 独立施加两次随机增强变换 $t, t' \sim \mathcal{T}$，得到一对同源正样本视图 $\tilde{x}_{2k-1} = t(x_k)$ 与 $\tilde{x}_{2k} = t'(x_k)$，全批次扩充为 $2N$ 个视图。
2. **骨干编码器 + 预训练专用投影头**：
   - 1D-CNN（或轻量 ResNet-1D）编码器 $f_\theta: \mathbb{R}^{C \times L} \to \mathbb{R}^{d_h}$ 提取时间窗全局特征向量 $h_i = f_\theta(\tilde{x}_i)$（如 $d_h = 128$，**下游部署时只保留此编码器**）；
   - 两层非线性多层感知机（MLP）投影头 $g_\phi: \mathbb{R}^{d_h} \to \mathbb{R}^{d_z}$ 将表示映射到对比子空间并做 $L_2$ 单位球面归一化（防止投影头把增强不变性过度抹平掉下游分类所需的细粒度相位信息[1]，**预训练结束后直接丢弃 $g_\phi$**）：

        $$z_i = \frac{g_\phi(h_i)}{\|g_\phi(h_i)\|_2} \in \mathbb{R}^{d_z}, \quad \|z_i\|_2 = 1$$

3. **InfoNCE（NT-Xent）对比损失公式**[1][6]：对于正样本对 $(i, j)$，它们在单位超球面上的余弦相似度即为内积 $s_{i,j} = z_i^\top z_j \in [-1, 1]$。将其余 $2(N-1)$ 个非自身视图全部作为负样本，单侧对比交叉熵损失为：

$$\mathcal{L}_{i,j} = -\log \frac{\exp\left(z_i^\top z_j / \tau\right)}{\sum_{k=1}^{2N} \mathbb{I}_{[k \neq i]} \exp\left(z_i^\top z_k / \tau\right)}$$

全批次总损失对所有 $2N$ 个有序正对取平均：$\mathcal{L} = \frac{1}{2N} \sum_{k=1}^{N} \left(\mathcal{L}_{2k-1, 2k} + \mathcal{L}_{2k, 2k-1}\right)$。

### 1.2 温度系数 $\tau$ 在干什么？

对锚点表示 $z_i$ 求梯度可得：

$$\frac{\partial \mathcal{L}_{i,j}}{\partial z_i} = \frac{1}{\tau} \left[ \left(p_{i,j} - 1\right) z_j + \sum_{k \neq i, j} p_{i,k}\, z_k \right], \quad p_{i,k} = \frac{\exp(z_i^\top z_k / \tau)}{\sum_{m \neq i} \exp(z_i^\top z_m / \tau)}$$

其中 $p_{i,k}$ 是负样本 $k$ 抢占的 Softmax 注意力概率：

- 当温度 $\tau$ 极小（如 $\tau = 0.02$）时，指数函数把排斥梯度几乎 $100\%$ 集中在相似度最高的**最难负样本（Hardest Negatives）**上。在传感器流中，同一个批次里极可能抽到另一段同样是“正常步行”或“电机正常稳态”的时间窗（**假负样本 False Negative**），过小的 $\tau$ 会产生巨大梯度把同类正常样本强行撕裂！
- 当 $\tau$ 适中（传感器 HAR 常用 $\tau \in [0.07, 0.2]$）时，难负样本推力与假负样本容忍度取得平衡。

---

## 2. 为什么图像随机裁剪与翻转搬到加速度计波形上会灾难性翻车？

对比学习学到什么特征，完全取决于正样本增强算子 $\mathcal{T}$ 抹掉了什么、保留了什么：**凡是被增强改变的属性，编码器都会被强迫对其“视而不见”**。计算机视觉 SimCLR 最核心的两招——**随机裁剪并插值放缩回原尺寸（Random Crop & Resize）**与**随机翻转（Random Flip）**——直接照搬到固定采样率的惯性或振动传感器波形上，会直接毁掉物理量纲与频率语义[7][9]：

1. **Random Crop & Resize = 人为篡改物理基频（频率减半/倍增失真）**：
   一张 $224 \times 224$ 的猫照片裁出中心 $112 \times 112$ 再双线性插值放大回 $224 \times 224$，画面里依然是一只猫（视觉物体具有空间尺度不变性）。
   但在固定硬件采样率 $f_s = 100\text{ Hz}$ 的加速度计窗口（长度 $L = 128$ 点，物理时长 $1.28\text{ s}$）中，采样间隔 $\Delta t = 10\text{ ms}$ 是绑定物理时钟的！如果你随机裁出其中 $64$ 个点（时长 $0.64\text{ s}$），再线性插值拉伸回 $128$ 个点的张量喂给 1D-CNN，原本每秒迈 $2$ 步的“快走”波形（基频 $2.0\text{ Hz}$）在离散采样轴上周期被拉长了一倍，**等效物理频率直接变成 $1.0\text{ Hz}$（变成老年代步慢走）；电机 $50\text{ Hz}$ 正常转频直接变成 $25\text{ Hz}$ 欠速故障**！InfoNCE 强迫编码器把 $f_0$ 和 $0.5 f_0$ 映射到同一个向量，等于直接废掉了卷积核测频与测转速的能力！
2. **幅值正负翻转（Sign Flip, $x \leftarrow -x$）= 颠倒地球重力方向**：
   三轴 MEMS 加速度计静止时测得的是支撑力反作用加速度（含大小 $1g \approx 9.81\text{ m/s}^2$ 的静态重力分量）。人正立站立时垂直轴均值约为 $+1g$，把通道乘以 $-1$ 相当于把受试者大头朝下倒吊起来，或把跌倒撞击的加速冲击反转成失重，彻底篡改姿态语义。
3. **细碎片段随机打乱（ Aggressive Permutation）= 制造人工高频阶跃伪影**：
   把一段平滑正弦振动切成 $8$ 小段随机重排拼接，切口处会出现原本不存在的垂直幅值跳变，在频域上表现为全频带高频白噪声泄漏，破坏冲击衰减包络与相位因果性。

### 传感器物理一致性时频增强对照表

| 增强算子 | 数学定义（输入 $x \in \mathbb{R}^{C \times L}$） | 对应的真实物理扰动 | 是否安全推荐 |
| :--- | :--- | :--- | :--- |
| **微幅高斯抖动 (Jittering)** | $x + \epsilon,\; \epsilon \sim \mathcal{N}(0, \sigma_J^2)$（归一化后 $\sigma_J \approx 0.03\sim 0.05$） | MEMS 热噪声与 ADC 量化底噪波动 | **必选**（高频微扰，不改主频与趋势） |
| **温和幅值缩放 (Scaling)** | $\alpha \odot x,\; \alpha \sim \mathcal{N}(1.0, 0.1^2)$（三轴共享标量 $\alpha$ 保方向） | 同一动作发力轻重差异、不同人步幅强弱 | **必选**（保频率与相位，幅度变化限 $\pm 15\%$ 内） |
| **三轴 $\mathrm{SO}(3)$ 刚体旋转**[7] | 对三轴矢量组乘正交旋转矩阵 $R \in \mathrm{SO}(3)$（$\det R=1, R^\top R=I$） | 手表佩戴松动偏转、传感器安装支架倾角偏差 | **三轴矢量强烈推荐**（严格保持合加速度模长 $\lVert R x_t\rVert_2 = \lVert x_t\rVert_2$ 与全部频谱不变；严禁用于温度/电压等非空间正交标量通道！） |
| **时频双域一致性 / 上下文对比 (TS-TCC / TF-C)**[3][11] | 弱增强视图（Jitter+Scale）与强增强视图跨步互预测未来隐状态；或时域+频域谱微扰对齐 | 迫使编码器抓长程动力学状态转移与频域主谐波 | **强烈推荐**（传感器基准上显著优于视觉 SimCLR[3]） |
| **裁剪并插值拉伸 (Crop & Resize)** | 截取子段 $\beta L$ 插值回 $L$ 点 | 等效改变采样时钟 $f_s \to \beta f_s$，主频漂移 $1/\beta$ 倍 | **禁用**（除非任务明确要求对转速完全不敏感；若只截子段不插值则允许） |

---

## 3. 最小可跟算例与物理一致性增强代码

### 3.1 手算算例：频率失真验证与假负样本梯度冲击

**算例 1（裁剪插值如何毁掉频率）**：设采样率 $f_s = 100\text{ Hz}$，窗长 $L = 100$ 点（$1.0\text{ s}$），输入 $4\text{ Hz}$ 纯振动信号 $x[n] = \sin\left(2\pi \cdot \frac{4}{100} n\right)$（窗内恰好包含 $4$ 个完整正弦周期，100 点 DFT 能量集中在第 $k=4$ 号频点，对应 $4\times \frac{100}{100} = 4.0\text{ Hz}$）。

- 若执行 $50\%$ Crop & Resize：取出前 $50$ 个点（仅含 $2$ 个完整周期），线性插值生成新的 $100$ 点序列 $\tilde{x}[n] \approx \sin\left(2\pi \cdot \frac{2}{100} n\right)$。做 100 点 DFT 后，峰值直接跳到第 $k=2$ 号频点（**变成 $2.0\text{ Hz}$**）！
- 反之，若对三轴信号 $v[n] = [\sin(2\pi\frac{4}{100}n),\; 0,\; 1.0]^\top$（含 $z$ 轴 $1g$ 重力）左乘绕 $x$ 轴旋转 $\theta = 30^\circ$ 的 $\mathrm{SO}(3)$ 矩阵，旋转后任意时刻模长 $\|\tilde{v}[n]\|_2 = \sqrt{\sin^2(\cdot) + (-\frac{1}{2})^2 + (\frac{\sqrt{3}}{2})^2} = \sqrt{\sin^2(\cdot) + 1}$ 与原模长一字不差，且三轴 DFT 主频严格锁定在第 $k=4$ 号频点（$4.0\text{ Hz}$）。

**算例 2（假负样本在过小温度 $\tau$ 下抢走梯度）**：设锚点 $z_1$（步行窗 A）与自身增强正样本 $z_2$ 相似度 $s_{1,2} = 0.80$；批次内有两个负样本：$z_3$（静坐窗，$s_{1,3} = 0.10$）和 $z_4$（同一人下一秒的步行窗 B——假负样本！$s_{1,4} = 0.78$）。

- 取过小温度 $\tau = 0.05$：$\exp(0.80/0.05) = e^{16.0} = 8.886\times 10^6$，$\exp(0.78/0.05) = e^{15.6} = 5.957\times 10^6$，$\exp(0.10/0.05) = e^{2.0} = 7.39$。此时假负样本 $z_4$ 抢走的排斥权重高达 $p_{1,4} = \frac{5.957}{8.886 + 5.957} = \mathbf{40.1\%}$！编码器被迫花四成力气把两段完全正常的步行拆开。
- 若改用无负样本的 **BYOL**[2]（在线网络预测动量目标网络 $\xi \leftarrow 0.996\xi + 0.004\theta$ 的输出，只拉近正对，不推远同批样本）或排除时间相邻窗口作为负样本，假负样本冲突即被消除，且在小 Batch（如 $N=16\sim 32$）边缘网关微调时不会崩溃。

```python
import torch
import torch.nn as nn
import torch.nn.functional as F


def so3_rotate_imu(x: torch.Tensor, max_angle_rad: float = 0.52) -> torch.Tensor:
    """
    对六轴 IMU [B, 6, L] (前3轴加速度 + 后3轴陀螺仪) 施加物理一致的随机 SO(3) 刚体旋转
    max_angle_rad=0.52 约对应 ±30 度安装/佩戴偏转，严格保持矢量模长与各轴频率不变
    """
    b = x.shape[0]
    device, dtype = x.device, x.dtype
    # 随机单位旋转轴 u: [B, 3] 与随机转角 theta: [B, 1, 1] (Rodrigues 旋转公式)
    axis = F.normalize(torch.randn(b, 3, device=device, dtype=dtype), dim=-1)
    theta = (torch.rand(b, 1, 1, device=device, dtype=dtype) * 2.0 - 1.0) * max_angle_rad

    ux, uy, uz = axis[:, 0], axis[:, 1], axis[:, 2]
    zero = torch.zeros_like(ux)
    # 反对称矩阵 K: [B, 3, 3]
    k_mat = torch.stack([
        zero, -uz, uy,
        uz, zero, -ux,
        -uy, ux, zero,
    ], dim=-1).reshape(b, 3, 3)
    eye = torch.eye(3, device=device, dtype=dtype).unsqueeze(0)
    rot = eye + torch.sin(theta) * k_mat + (1.0 - torch.cos(theta)) * (k_mat @ k_mat)

    acc_rot = rot @ x[:, 0:3, :]
    gyro_rot = rot @ x[:, 3:6, :]
    return torch.cat([acc_rot, gyro_rot], dim=1)


def augment_imu_view(x: torch.Tensor) -> torch.Tensor:
    """组合 SO(3) 刚体旋转 + 各向同性幅值微缩 + MEMS 高斯热噪声抖动"""
    out = so3_rotate_imu(x, max_angle_rad=0.4)
    scale = torch.empty(x.size(0), 1, 1, device=x.device).uniform_(0.9, 1.1)
    jitter = torch.randn_like(out) * 0.03
    return out * scale + jitter
```

---

## 4. 一手实验锚点：UCI-HAR 极低标签微调收益与方法对比

时序专用对比框架 **TS-TCC（Eldele et al., IJCAI 2021）**[3] 用弱增强（Jitter + Scale）与强增强（分段扰动 + Jitter）构造跨视图时间自回归预测（Temporal Contrasting）加上下文实例对比（Contextual Contrasting）。在标准可穿戴基准 **UCI-HAR**（30 名 $19\sim 48$ 岁受试者腰部佩戴智能手机，$50\text{ Hz}$ 采集六类日常活动：步行、上楼、下楼、静坐、站立、平躺，窗长 $L=128$）上的原论文实测结果直接量化了对比预训练的样本效率：

| 训练与评估协议（UCI-HAR 基准，Eldele et al. IJCAI 2021[3]） | 分类准确率 (Accuracy) | 宏平均 $F_1$ (Macro-F1) | 工程含义 |
| :--- | :---: | :---: | :--- |
| **100% 全量标签从头监督训练（3层 1D-CNN）** | $\sim 90.14\%$ | $\sim 90.2\%$ | 有充足人工标注时的性能基准线 |
| **TS-TCC 无标签预训练 + 冻结编码器仅训单层线性头（Linear Eval）** | **$90.37\% \pm 0.34\%$** | **$90.38\% \pm 0.39\%$** | 零标签学出的 128 维特征线性可分性已追平全监督网络 |
| **仅 1% 标注样本从头监督训练** | $\sim 47.6\%$ | $< 46\%$ | 每类仅几个标注窗口时，纯监督 CNN 严重过拟合崩溃 |
| **TS-TCC 无标签预训练 + 仅 1% 标注样本微调** | **$\sim 69.5\%\sim 70.0\%$** | **$\sim 68.8\%$** | 在极度缺标签的现场冷启动场景下，比纯监督拉高 **超 $22$ 个百分点** |

此外，Haresamudram 等人（IMWUT 2022）[5] 对 SimCLR、BYOL、CPC[6]、Multi-task SSL[8] 在跨用户（Leave-One-Subject-Out）和跨传感器位置（手腕预训练 $\to$ 脚踝/腰部微调）协议下的系统评测进一步证实：当目标域标注不足 $5\sim 10$ 分钟录音/波形时，对比预训练能稳定带来 $8\%\sim 20\%$ 的 F1 增益；一旦目标工位本身已有数万条高质量人工标注，从头监督训练即可追平预训练，无需多此一举。

---

## 5. 失效边界与工程代价

1. **工业单模态稳态流的“全批假负样本坍塌（Class Collision）”**：可穿戴 HAR 数据集里人一会儿走路、一会儿坐下，随机抽一个 Batch 天然包含多种动作充当真负样本；但在**工业预测性维护**现场，水泵连续 30 天都处于完全相同的恒速正常工况！此时抽一个 $N=128$ 的无标签 Batch 跑 SimCLR InfoNCE，$254$ 个负样本其实 $100\%$ 全是同一种正常状态，对比损失会强迫编码器放大微不足道的环境电磁底噪来硬分样本，学出的表示反而退化。**单一稳态占比 $>95\%$ 的工业流严禁直接跑实例级 InfoNCE**，应改用掩码波形重构（Masked Autoencoder）、BYOL 或单类超球紧凑损失（Deep SVDD）。
2. **跨采样率与跨安装刚度迁移失效**：1D-CNN 的卷积核尺寸绑定离散点数而非物理秒数。在 $100\text{ Hz}$ 数据上预训练的 `kernel_size=8` 对应 $80\text{ ms}$ 感受野，若直接迁移到省电模式下 $25\text{ Hz}$ 采样的终端节点，同一卷积核跨度变成 $320\text{ ms}$，频带特征彻底错位（迁移前必须先重采样对齐物理采样率）。同样，在人体软组织缓冲下预训练的 IMU 编码器，搬到刚性螺栓连接的金属机壳高频冲击振动（$>1\text{ kHz}$）上几乎无正迁移。
3. **MCU 端无法本地承担对比预训练的算力与内存墙**：对比预训练需要双分支前向传播、保留全部中间层激活张量做反向传播，并维持较大 Batch Size（SimCLR 常需 $N \ge 128$），峰值内存是单样本推理的数十倍，无法在几十 KB SRAM 的 MCU 上直接运行。标准工程分工必须是：**“网关/云端收集无标签现场流完成对比预训练 → 剪掉投影头 $g_\phi$、将骨干编码器 $f_\theta$ INT8 量化固化至 MCU Flash（3 层 1D-CNN 仅约 $35\sim 50\text{ KB}$）→ MCU 端冻结编码器，仅在 SRAM 中用现场几十个按键确认样本在线更新最后一层线性分类器（如 $128 \times 6$ 权重仅占 $3\text{ KB}$）”**。

## 参考文献

[1] T. Chen, S. Kornblith, M. Norouzi, and G. Hinton, "A Simple Framework for Contrastive Learning of Visual Representations (SimCLR)," in *Proc. ICML*, 2020, pp. 1597–1607.
[2] J.-B. Grill et al., "Bootstrap Your Own Latent: A New Approach to Self-Supervised Learning (BYOL)," in *Proc. NeurIPS*, 2020, pp. 21271–21284.
[3] E. Eldele et al., "Time-Series Representation Learning via Temporal and Contextual Contrasting (TS-TCC)," in *Proc. IJCAI*, 2021, pp. 2352–2359.
[4] C. I. Tang, I. Perez-Pozuelo, D. Spathis, and C. Mascolo, "Exploring Contrastive Learning in Human Activity Recognition for Healthcare," *arXiv preprint arXiv:2011.11542*, 2020.
[5] H. Haresamudram, I. Essa, and T. Plötz, "Assessing the State of Self-Supervised Human Activity Recognition using Wearables," *Proc. ACM IMWUT*, vol. 6, no. 3, pp. 1–47, 2022.
[6] A. van den Oord, Y. Li, and O. Vinyals, "Representation Learning with Contrastive Predictive Coding (CPC)," *arXiv preprint arXiv:1807.03748*, 2018.
[7] T. T. Um et al., "Data Augmentation of Wearable Sensor Data for Parkinson's Disease Monitoring using Convolutional Neural Networks," in *Proc. ACM ICMI*, 2017, pp. 216–220.
[8] A. Saeed, T. Ozcelebi, and J. Lukkien, "Multi-task Self-Supervised Learning for Human Activity Detection," *Proc. ACM IMWUT*, vol. 3, no. 2, pp. 1–30, 2019.
[9] B. Khaertdinov, E. Ghaleb, and S. Asteriadis, "Contrastive Self-Supervised Learning for Sensor-Based Human Activity Recognition," in *Proc. IEEE IJCB*, 2021, pp. 1–8.
[10] D. Anguita, A. Ghio, L. Oneto, X. Parra, and J. L. Reyes-Ortiz, "A Public Domain Dataset for Human Activity Recognition Using Smartphones (UCI-HAR)," in *Proc. ESANN*, 2013.
[11] X. Zhang, Z. Zhao, T. Tsiligkaridis, and M. Zitnik, "Self-Supervised Contrastive Pre-Training For Time Series via Time-Frequency Consistency (TF-C)," in *Proc. NeurIPS*, 2022, pp. 3988–4003.
