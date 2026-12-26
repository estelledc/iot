---
schema_version: '1.0'
id: multi-sensor-fusion
title: 多传感器融合技术综述
layer: 1
content_type: survey
difficulty: intermediate
reading_time: 16
prerequisites:
  - sensor-data-fusion-kalman-filter
  - imu-inertial-navigation
tags:
  - 传感器融合
  - 卡尔曼滤波
  - 互补滤波
  - IMU
  - GPS
  - 点云
  - 边缘感知
---
# 多传感器融合技术综述

任何单一物理传感器的频响带宽与长期稳定性都存在天然的物理互斥：一颗消费级 MEMS 惯性测量单元（IMU，如 Bosch BMI270[5]）能以 $200\sim 1600\text{ Hz}$ 输出毫秒级角速度与比力，但即使经过温补，残余 $3^\circ/\text{h}\sim 10^\circ/\text{h}$ 的陀螺零偏不稳定性在经过一次积分（姿态角误差 $\Delta\theta \propto b_\omega t$）加上重力投影二次积分（位置误差 $\Delta p \approx \frac{1}{6} g b_\omega t^3$）后，独自推算 $60\text{ s}$ 就会发散数十米；反之，GNSS 模块（如 u-blox MAX-M10S[6]）定位误差长期有界、绝不随时间发散，但更新率仅 $1\sim 10\text{ Hz}$、高楼峡谷存在多径跳变，且进入室内/隧道即完全失锁。

**多传感器融合（Multi-Sensor Fusion）** 的本质不是“把几个读数简单求平均”，而是在**频域或概率状态空间**里，用低频无漂移传感器锁死低频基准，用高频低延迟传感器填充动态过程，同时在时空坐标对齐的前提下最小化后验估计协方差。

---

## 1. 数据层、特征层与决策层融合的工程账本

按信息合并发生在信号处理链路的哪一级，边缘设备上的融合架构分为三层，各自对片上总线带宽、时钟同步精度与算力的开销差异悬殊：

| 融合层级 | 输入数据形态 | 典型算法代表 | 时间同步容差 | 优势与硬件代价 |
|---|---|---|---|---|
| **数据层（前融合）** | 原始采样量测（IMU 角速度/比力、原始伪距、像素/回波） | 紧耦合 EKF/ESKF、互补滤波、因子图优化 | 亚毫秒～$1\text{ ms}$ | 保留全部原始信噪比，遮挡下可降级维持（如少于 4 颗卫星仍能用伪距约束）；数据吞吐与算力开销最高 |
| **特征层（中融合）** | 局部提纯特征（视觉角点、雷达点云簇、UWB 测距值） | 联合概率数据关联（JPDA）、BEV 特征拼接 | $2\sim 10\text{ ms}$ | 通信字节压缩 $10\sim 100$ 倍，是边缘网关与移动机器人的主流折中；特征提取阶段丢失的弱目标无法在后端找回 |
| **决策层（后融合）** | 各传感器独立输出的轨迹/分类置信度 | 贝叶斯后验乘积、Dempster-Shafer 证据理论、协方差交叉（CI） | $10\sim 100\text{ ms}$ | 模块化最好，单传感器损坏可无缝隔离；忽略了跨模态底层相关性，次优精度 |

---

## 2. 频域视角：互补滤波器的严格传递函数推导

在只有几十 KB RAM 的 Cortex-M0+/M4 微控制器上估计倾角（Roll/Pitch），**互补滤波器（Complementary Filter）** 是计算开销最小（每次更新仅数次乘加）且物理意义最透明的融合算法[2][3]。

设真实俯仰角为 $\theta(t)$：
- **加速度计倾角观测** $\theta_{\text{acc}}(t) = \text{atan2}(-a_x, \sqrt{a_y^2 + a_z^2}) \approx \theta(t) + n_{\text{acc}}(t)$：静态无累积漂移，但机身振动与线性运动加速度会注入严重的高频噪声 $n_{\text{acc}}(t)$；
- **陀螺仪角速度观测** $\omega_{\text{gyro}}(t) = \dot{\theta}(t) + b_\omega + n_g(t)$：积分 $\int \omega_{\text{gyro}}\,dt$ 高频平滑，但常值/慢变零偏 $b_\omega$ 经积分变成斜坡发散 $\frac{b_\omega}{s}$。

在拉普拉斯频域（复频率 $s$）中，构造一阶时间常数为 $\tau$（对应截止频率 $f_c = \frac{1}{2\pi\tau}$）的低通滤波器 $H_{\text{LPF}}(s) = \frac{1}{1 + \tau s}$ 与高通滤波器 $H_{\text{HPF}}(s) = \frac{\tau s}{1 + \tau s}$，两者之和恒等于 $1$：

$$\hat{\Theta}(s) = \underbrace{\frac{\tau s}{1 + \tau s}}_{H_{\text{HPF}}(s)} \cdot \underbrace{\frac{\Omega_{\text{gyro}}(s)}{s}}_{\text{陀螺积分角}} + \underbrace{\frac{1}{1 + \tau s}}_{H_{\text{LPF}}(s)} \cdot \Theta_{\text{acc}}(s)$$

将 $\Omega_{\text{gyro}}(s) = s\Theta(s) + B_\omega(s)$ 与 $\Theta_{\text{acc}}(s) = \Theta(s) + N_{\text{acc}}(s)$ 代入上式化简：

$$\hat{\Theta}(s) = \underbrace{\left(\frac{\tau s}{1 + \tau s} + \frac{1}{1 + \tau s}\right)}_{=\,1} \Theta(s) + \frac{\tau}{1 + \tau s} B_\omega(s) + \frac{1}{1 + \tau s} N_{\text{acc}}(s)$$

物理意义一目了然：
1. **真实角度 $\Theta(s)$ 全频段无失真通过**（幅频增益恒为 $1$，零相位滞后！）；
2. **陀螺常值零偏** $B_\omega(s) = b_\omega / s$ 原本积分后会发散到 $\infty$，现在稳态终值被锁死为有界小常数 $\lim_{s\to 0} s \cdot \frac{\tau}{1+\tau s}\frac{b_\omega}{s} = \tau b_\omega$（例如 $\tau = 0.5\text{ s}$、$b_\omega = 0.1^\circ/\text{s}$ 时，稳态偏角仅 $0.05^\circ$，若在三维 $SO(3)$ 群上引入 Mahony PI 积分反馈项 $K_I$ 更可将常值零偏稳态误差彻底消为零[2]）；
3. **加速度计高频振动噪声** $N_{\text{acc}}(s)$ 在 $f \gg f_c$ 处以 $-20\text{ dB/dec}$ 被衰减滤除。

将其按采样周期 $\Delta t$ 离散化（令系数 $\alpha = \frac{\tau}{\tau + \Delta t} \in (0, 1)$），即得到嵌入式固件经典的单行递推式：

$$\hat{\theta}_k = \alpha \bigl(\hat{\theta}_{k-1} + \omega_{\text{gyro}, k}\,\Delta t\bigr) + (1 - \alpha)\,\theta_{\text{acc}, k}$$

---

## 3. 概率状态空间视角：卡尔曼滤波与误差状态 EKF（ESKF）

当需要同时估计三维位置、速度、四元数姿态并在线剥离传感器三轴零偏 $\mathbf{x} = [\mathbf{p}^T, \mathbf{v}^T, \mathbf{q}^T, \mathbf{b}_a^T, \mathbf{b}_\omega^T]^T$（15/16 维状态）时，固定权重的互补滤波无法动态适应卫星遮挡或传感器信噪比跳变，必须引入以协方差为权重的**卡尔曼滤波（KF / EKF）**[1][4]。

### 3.1 扩展卡尔曼滤波（EKF）五步闭环与数值稳定约瑟夫形式

设非线性离散运动学与观测模型为 $\mathbf{x}_k = f(\mathbf{x}_{k-1}, \mathbf{u}_k) + \mathbf{w}_k$（$\mathbf{w}_k \sim \mathcal{N}(\mathbf{0}, \mathbf{Q}_k)$）与 $\mathbf{z}_k = h(\mathbf{x}_k) + \mathbf{v}_k$（$\mathbf{v}_k \sim \mathcal{N}(\mathbf{0}, \mathbf{R}_k)$），雅可比矩阵分别为 $\mathbf{F}_k = \left.\frac{\partial f}{\partial \mathbf{x}}\right\rvert_{\hat{\mathbf{x}}_{k-1|k-1}}$ 和 $\mathbf{H}_k = \left.\frac{\partial h}{\partial \mathbf{x}}\right\rvert_{\hat{\mathbf{x}}_{k|k-1}}$：

1. **状态先验预测（高频 IMU 驱动）**：$\hat{\mathbf{x}}_{k|k-1} = f(\hat{\mathbf{x}}_{k-1|k-1}, \mathbf{u}_k)$
2. **协方差传播**：$\mathbf{P}_{k|k-1} = \mathbf{F}_k \mathbf{P}_{k-1|k-1} \mathbf{F}_k^T + \mathbf{Q}_k$
3. **卡尔曼增益求解（低频 GNSS/UWB 到达时触发）**：

    $$\mathbf{K}_k = \mathbf{P}_{k|k-1}\mathbf{H}_k^T \bigl(\mathbf{H}_k \mathbf{P}_{k|k-1}\mathbf{H}_k^T + \mathbf{R}_k\bigr)^{-1}$$

4. **状态后验修正**：$\hat{\mathbf{x}}_{k|k} = \hat{\mathbf{x}}_{k|k-1} + \mathbf{K}_k \bigl(\mathbf{z}_k - h(\hat{\mathbf{x}}_{k|k-1})\bigr)$
5. **协方差约瑟夫（Joseph）对称正定更新**（在 MCU 单精度 `float32` 下替代易失去对称正定性的 $(\mathbf{I}-\mathbf{K}\mathbf{H})\mathbf{P}$）：

    $$\mathbf{P}_{k|k} = (\mathbf{I} - \mathbf{K}_k \mathbf{H}_k)\mathbf{P}_{k|k-1}(\mathbf{I} - \mathbf{K}_k \mathbf{H}_k)^T + \mathbf{K}_k \mathbf{R}_k \mathbf{K}_k^T$$

> **三维姿态工程要点**：单位四元数 $\mathbf{q} \in S^3$ 受模长约束 $\|\mathbf{q}\|=1$，若直接放进 EKF 做 $4\times 4$ 协方差加减会导致协方差矩阵秩亏奇异。工业标准做法是采用**误差状态卡尔曼滤波（ESKF，Solà 2017[4]）**：名义状态用 4 维四元数无近似积分，滤波器只维护 $3$ 维切空间微小旋转角误差 $\delta\boldsymbol{\theta} \in \mathbb{R}^3$（共 15 维满秩协方差），每次量测更新后通过 $\mathbf{q} \leftarrow \mathbf{q} \otimes \begin{bmatrix}1 \\ \frac{1}{2}\delta\hat{\boldsymbol{\theta}}\end{bmatrix}$ 注入名义四元数并将 $\delta\hat{\boldsymbol{\theta}}$ 清零。

---

## 4. 最小可跟算例：IMU 推算漂移账本与 GNSS 量测融合一步手算

考虑一台户外巡检机器人在平地沿 $x$ 轴直线行驶，搭载 Bosch BMI270（以 $200\text{ Hz}$ 积分推算）与 u-blox MAX-M10S GNSS（$1\text{ Hz}$ 单点定位）。

### 4.1 第一部分：为什么 GNSS 断联 60 秒后纯 MEMS 惯导必崩？

取 BMI270 实测参数（手册 BST-BMI270-DS000[5]）：加速度计噪声密度 $n_a = 120\,\mu g/\sqrt{\text{Hz}}$，温度变化后的残余未补偿零偏 $b_a = 2.0\text{ mg} \approx 0.0196\text{ m/s}^2$；陀螺残余零偏 $b_\omega = 0.02^\circ/\text{s} = 3.49 \times 10^{-4}\text{ rad/s}$。当机器人钻入地下通道 GNSS 失锁 $T = 60\text{ s}$ 时：

1. **加速度计零偏直接二次积分漂移**：

    $$\Delta x_{\text{acc}} = \frac{1}{2} b_a T^2 = 0.5 \times 0.0196 \times 60^2 = \mathbf{35.28\text{ m}}$$

2. **陀螺俯仰零偏引起重力错投的“三次方爆炸”**（更致命的主因！）：$60\text{ s}$ 内俯仰角累积漂移 $\Delta\theta(t) = b_\omega t$（末态偏 $1.2^\circ$），水平轴被错误耦合进重力分量 $g \sin\Delta\theta(t) \approx g b_\omega t$，对时间做两次积分得到位置误差：

    $$\Delta x_{\text{tilt}} = \int_0^T \int_0^\tau g b_\omega u\,du\,d\tau = \frac{1}{6} g b_\omega T^3 = \frac{1}{6} \times 9.81 \times 3.49\times 10^{-4} \times 60^3 = \mathbf{123.25\text{ m}}$$

两者叠加，$60\text{ s}$ 纯 MEMS 惯导位置误差突破 **$150\text{ m}$**！这就是为什么无人车与巡检机器人在隧道内必须引入轮速编码器（零速更新 ZUPT / 里程计约束）或激光/视觉里程计做多模态融合。

### 4.2 第二部分：GNSS 恢复时刻的一步卡尔曼增益与方差压缩手算

设机器人在地面正常行驶，上一秒融合后位置估计后验标准差为 $0.60\text{ m}$；经过 $1.0\text{ s}$ 的 IMU 推算后，先验位置预测值为 $\hat{x}_{k|k-1} = 10.20\text{ m}$，先验位置不确定度膨胀至 $\sigma_{\text{pred}} = 0.80\text{ m}$（先验方差 $P_{k|k-1} = 0.80^2 = 0.64\text{ m}^2$）。

此时到达一帧 MAX-M10S 位置观测 $z_k = 11.00\text{ m}$，GNSS 接收机依据水平精度因子（HDOP）上报当前观测标准差为 $\sigma_{\text{gnss}} = 1.60\text{ m}$（观测方差 $R_k = 1.60^2 = 2.56\text{ m}^2$，直接观测矩阵 $H = 1$）：

1. **计算卡尔曼增益 $K_k$**：

    $$K_k = \frac{P_{k|k-1}}{P_{k|k-1} + R_k} = \frac{0.64}{0.64 + 2.56} = \frac{0.64}{3.20} = \mathbf{0.20}$$

    因为 IMU 短期预测方差（$0.64$）比单帧 GNSS 噪声方差（$2.56$）小 $4$ 倍，滤波器自动赋予 IMU 先验 $80\%$ 权重、GNSS 新息 $20\%$ 权重。
2. **计算融合后验位置 $\hat{x}_{k|k}$**：

    $$\hat{x}_{k|k} = \hat{x}_{k|k-1} + K_k (z_k - \hat{x}_{k|k-1}) = 10.20 + 0.20 \times (11.00 - 10.20) = \mathbf{10.36\text{ m}}$$

3. **计算融合后验方差 $P_{k|k}$**：

    $$P_{k|k} = (1 - K_k) P_{k|k-1} = 0.80 \times 0.64 = 0.512\text{ m}^2 \implies \sigma_{\text{post}} = \sqrt{0.512} \approx \mathbf{0.716\text{ m}}$$

    验证信息可加性：$P_{k|k}^{-1} = 0.64^{-1} + 2.56^{-1} = 1.5625 + 0.390625 = 1.953125\text{ m}^{-2} \implies P_{k|k} = 0.512\text{ m}^2$。**两个有噪传感器融合后的后验方差严格小于其中任何一个单独传感器的方差**（$0.716\text{ m} < 0.80\text{ m} < 1.60\text{ m}$）。

---

## 5. 时空标定硬约束与真实失效边界

1. **硬件时间戳失步（$10\text{ ms}$ 延迟毁掉厘米级算法）**：融合公式默认同一时刻 $t_k$ 的观测对齐。当无人机以角速度 $\omega = 120^\circ/\text{s}$ 机动或车辆以 $v = 15\text{ m/s}$ 行驶时，若相机曝光中点与 IMU 硬件中断之间存在未经标定的 $10\text{ ms}$ USB/UART 传输抖动，将直接引入 **$1.2^\circ$ 旋转错位与 $15\text{ cm}$ 平移残差**，比传感器本身的本底噪声大一个数量级。多传感器硬件设计必须将 GNSS `1PPS`、相机 `FSYNC` 与 IMU `INT/DRDY` 接入同一个 MCU 硬件定时器输入捕获通道打统一单调硬件时间戳。
2. **非高斯重尾野值击穿 $L_2$ 卡尔曼最优性**：标准卡尔曼滤波仅在高斯白噪声下最优。城市峡谷 GNSS 非视距（NLOS）反射或 UWB 金属遮挡会产生突然跳变 $+15\text{ m}$ 的重尾非高斯野值，而接收机内部固件有时仍错误上报较小方差 $R_k$，一把将滤波器状态拽偏。工程上必须在量测更新前强制插入**新息马氏距离卡方检验（$\chi^2$ Gating）**：当 $\mathbf{r}_k^T (\mathbf{H}_k \mathbf{P}_{k|k-1}\mathbf{H}_k^T + \mathbf{R}_k)^{-1}\mathbf{r}_k > \gamma_{0.99}$ 时直接丢弃该帧野值或退化为 Huber 鲁棒核权重。
3. **航向角（Yaw）不可观退化**：在仅由“加速度计 + 陀螺仪 + 单天线 GNSS 位置”组成的融合系统中，重力矢量 $\mathbf{g}$ 平行于航向旋转轴，当机器人在原地静止或做匀速直线运动（无侧向/纵向加速度激励）时，**航向角误差与陀螺 $z$ 轴零偏在数学上完全不可观**！若强加室内受电机电流干扰的磁力计，则会引发航向乱跳；工程上须在静止时冻结航向协方差，或采用双天线 RTK 定向 / 视觉特征约束航向。
4. **外参杆臂（Lever-Arm）热变形与振动松动**：LiDAR-相机或 IMU-GNSS 天线之间的刚体变换 $\mathbf{T}_{AB} \in SE(3)$ 在车架颠簸或 $-20^\circ\text{C}\sim +70^\circ\text{C}$ 温差膨胀下发生 $0.3^\circ$ 支架形变，在 $50\text{ m}$ 远处就会导致激光点云与图像像素错位 $26\text{ cm}$，需在边缘端维护在线外参微调状态。

## 参考文献

[1] R. E. Kalman, "A New Approach to Linear Filtering and Prediction Problems," *Transactions of the ASME, Journal of Basic Engineering*, vol. 82, no. 1, pp. 35–45, 1960.
[2] R. Mahony, T. Hamel, and J.-M. Pflimlin, "Nonlinear Complementary Filters on the Special Orthogonal Group," *IEEE Transactions on Automatic Control*, vol. 53, no. 5, pp. 1203–1218, 2008.
[3] S. O. H. Madgwick, A. J. L. Harrison, and R. Vaidyanathan, "Estimation of IMU and MARG orientation using a gradient descent algorithm," in *Proc. IEEE International Conference on Rehabilitation Robotics (ICORR)*, 2011, pp. 1–7.
[4] J. Solà, "Quaternion kinematics for the error-state Kalman filter," *arXiv preprint arXiv:1711.02508*, 2017.
[5] Bosch Sensortec, *BMI270: Ultra-low power smart inertial measurement unit Datasheet*, Document BST-BMI270-DS000-02, 2023.
[6] u-blox, *MAX-M10S: Ultra-low-power standard precision GNSS module Data Sheet*, Document UBX-20035208, 2022.
