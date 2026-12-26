---
schema_version: '1.0'
id: sensor-data-fusion-kalman-filter
title: 传感器数据融合卡尔曼滤波实现详解
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 20
prerequisites:
  - sensor-calibration-polynomial-fit
  - sensor-fault-detection-isolation
tags:
  - 卡尔曼滤波
  - 数据融合
  - EKF
  - IMU
  - GPS
  - 互补滤波
  - IoT
---
# 传感器数据融合卡尔曼滤波实现详解

在无人机定高、AGV 室内外无缝里程定位与冷链集装箱追踪节点中，没有任何一颗单一物理传感器能够同时兼顾“高频低延迟”与“长期零漂移”：MEMS 加速度计与陀螺仪能以 $200\sim 1000\text{ Hz}$ 捕捉毫秒级机动，但加速度中哪怕夹杂 $5\text{ mg}$（$0.049\text{ m/s}^2$）的未补偿温漂零偏，二次积分 $60\text{ 秒}$ 后位置就会飘飞 $\frac{1}{2} b_a t^2 = 88.2\text{ m}$；反之，气压高度计、GNSS 或轮式里程计没有时间积分发散，却存在 $1\sim 10\text{ Hz}$ 更新率低、单帧噪声大（气压计风切变抖动 $\pm 0.5\text{ m}$）或隧道短暂丢星的缺陷。

卡尔曼滤波器（Kalman Filter, KF）在线性高斯状态空间假设下给出了最小均方误差（MMSE）递归最优估计器：它只需维护当前状态均值向量与误差协方差矩阵，不必存储历史轨迹，就能利用状态变量间的跨维度协方差（Cross-Covariance），用低频位置观测顺带修正未被直接测量的速度甚至传感器零偏。本文给出完整的离散五方程矩阵维度定义、**不跳步手算两轮二维 IMU+气压计高度/速度融合迭代**、约瑟夫（Joseph）数值稳定 C 实现以及非线性 EKF 失效边界。

---

## 1. 离散时间线性卡尔曼滤波五方程与物理维度

### 1.1 状态空间与噪声统计模型

设系统在离散时刻 $k$（采样周期 $\Delta t$）的真实隐藏状态向量为 $\mathbf{x}_k \in \mathbb{R}^n$，外部已知控制输入（在导航融合中常将高频 IMU 比力/角速度作为动力学驱动输入）为 $\mathbf{u}_{k-1} \in \mathbb{R}^m$，低频传感器观测向量为 $\mathbf{z}_k \in \mathbb{R}^p$：

$$
\begin{aligned}
\mathbf{x}_k &= \mathbf{F}_{k-1} \mathbf{x}_{k-1} + \mathbf{B}_{k-1} \mathbf{u}_{k-1} + \mathbf{w}_{k-1}, \qquad &&\mathbf{w}_{k-1} \sim \mathcal{N}(\mathbf{0},\; \mathbf{Q}_{k-1}) \\
\mathbf{z}_k &= \mathbf{H}_k \mathbf{x}_k + \mathbf{v}_k, \qquad &&\mathbf{v}_k \sim \mathcal{N}(\mathbf{0},\; \mathbf{R}_k)
\end{aligned}
$$

各矩阵维度与物理意义严格定义如下：
- $\mathbf{F}_{k-1} \in \mathbb{R}^{n\times n}$：状态转移矩阵（由连续时间微分方程离散化 $e^{\mathbf{A}\Delta t}$ 得到）；
- $\mathbf{B}_{k-1} \in \mathbb{R}^{n\times m}$：控制输入驱动矩阵；
- $\mathbf{H}_k \in \mathbb{R}^{p\times n}$：观测映射矩阵，将 $n$ 维内部状态投影到 $p$ 维传感器读数空间；
- $\mathbf{Q}_{k-1} \in \mathbb{R}^{n\times n}$（对称半正定）：过程噪声协方差矩阵，量化未建模机动冲击与 IMU 输入白噪声；
- $\mathbf{R}_k \in \mathbb{R}^{p\times p}$（对称正定）：测量噪声协方差矩阵，由观测传感器实测白噪声方差决定；
- $\mathbf{P}_k \in \mathbb{R}^{n\times n}$（对称正定）：状态估计误差协方差矩阵 $\mathbb{E}\big[(\mathbf{x}_k - \hat{\mathbf{x}}_k)(\mathbf{x}_k - \hat{\mathbf{x}}_k)^\top\big]$，对角线元素是各状态的不确定度方差，**非对角线元素 $P_{ij}$ 编码了不同状态误差之间的耦合相关性**。

### 1.2 预测–更新递归五方程（含防发散 Joseph 协方差形式）

**第一阶段：时间更新 / 预测步（每当高频 IMU 采样到达时执行）**
1. **先验状态外推**：

    $$
    \hat{\mathbf{x}}_{k|k-1} = \mathbf{F}_{k-1} \hat{\mathbf{x}}_{k-1|k-1} + \mathbf{B}_{k-1} \mathbf{u}_{k-1}
    $$

2. **先验协方差膨胀**（无观测纠正时，不确定度因 $\mathbf{F}$ 耦合传播与 $\mathbf{Q}$ 注入而单调增大）：

    $$
    \mathbf{P}_{k|k-1} = \mathbf{F}_{k-1} \mathbf{P}_{k-1|k-1} \mathbf{F}_{k-1}^\top + \mathbf{Q}_{k-1}
    $$

**第二阶段：测量更新 / 校正步（仅当低频观测 $\mathbf{z}_k$ 到达时执行）**
3. **新息（Innovation）协方差与最优卡尔曼增益 $\mathbf{K}_k \in \mathbb{R}^{n\times p}$**：

    $$
    \mathbf{r}_k = \mathbf{z}_k - \mathbf{H}_k \hat{\mathbf{x}}_{k|k-1}, \qquad \mathbf{S}_k = \mathbf{H}_k \mathbf{P}_{k|k-1} \mathbf{H}_k^\top + \mathbf{R}_k, \qquad \mathbf{K}_k = \mathbf{P}_{k|k-1} \mathbf{H}_k^\top \mathbf{S}_k^{-1}
    $$

4. **后验状态修正**：

    $$
    \hat{\mathbf{x}}_{k|k} = \hat{\mathbf{x}}_{k|k-1} + \mathbf{K}_k \mathbf{r}_k
    $$

5. **后验协方差收缩（约瑟夫对称正定形式，Joseph Form）**：
    教科书简写式 $\mathbf{P}_{k|k} = (\mathbf{I} - \mathbf{K}_k \mathbf{H}_k)\mathbf{P}_{k|k-1}$ 仅在 $\mathbf{K}_k$ 无限精度最优时成立；在 MCU 单精度 `float32`（24 位尾数）运算中，两个相近矩阵相减极易因舍入误差破坏对称性甚至令对角线出现负方差，引发增益 $\mathbf{K}$ 符号翻转爆炸！**嵌入式工程代码应采用天然保持对称半正定的 Joseph 形式**：

    $$
    \mathbf{P}_{k|k} = (\mathbf{I} - \mathbf{K}_k \mathbf{H}_k) \mathbf{P}_{k|k-1} (\mathbf{I} - \mathbf{K}_k \mathbf{H}_k)^\top + \mathbf{K}_k \mathbf{R}_k \mathbf{K}_k^\top
    $$

---

## 2. 不跳步数值手算算例：二维垂直高度+速度（IMU + 气压计）两拍完整推演

只有亲手算完一个二维矩阵迭代，才能真正看懂：**为什么气压计明明只测高度 $h$（根本不测速度 $v$），卡尔曼滤波器却能自动算出非零的速度修正增益 $K_v$ 把漂移的速度拉回来？**

### 2.1 物理模型与已知数值设定

巡检无人机沿垂直轴 $z$ 上升，采样步长 $\Delta t = 0.1\text{ s}$：
- 状态向量 $\mathbf{x}_k = \begin{bmatrix} h_k \\ v_k \end{bmatrix}$（高度单位 $\text{m}$，垂直速度单位 $\text{m/s}$）；控制输入 $u_k = a_{z,k}$（已扣除重力 $g$ 后的垂直运动加速度，单位 $\text{m/s}^2$）。
- 牛顿匀加速运动学矩阵与气压计观测矩阵：

    $$
    \mathbf{F} = \begin{bmatrix} 1 & \Delta t \\ 0 & 1 \end{bmatrix} = \begin{bmatrix} 1 & 0.1 \\ 0 & 1 \end{bmatrix}, \qquad \mathbf{B} = \begin{bmatrix} \frac{1}{2}\Delta t^2 \\ \Delta t \end{bmatrix} = \begin{bmatrix} 0.005 \\ 0.1 \end{bmatrix}, \qquad \mathbf{H} = \begin{bmatrix} 1 & 0 \end{bmatrix}
    $$

- 噪声协方差与 $k=0$ 初值：
    - 设加速度计白噪声引起的离散过程噪声（为便于手算跟检取规整对角近似）$\mathbf{Q} = \begin{bmatrix} 0.01 & 0 \\ 0 & 0.04 \end{bmatrix}$；
    - 气压高度计单次测量标准差 $\sigma_{\text{baro}} = 0.5\text{ m} \implies$ 标量测量方差 $R = 0.5^2 = \mathbf{0.25}\text{ m}^2$；
    - $k=0$ 悬停初态：$\hat{\mathbf{x}}_{0|0} = \begin{bmatrix} 10.00 \\ 0.00 \end{bmatrix}$，初始误差协方差对角解耦 $\mathbf{P}_{0|0} = \begin{bmatrix} 0.20 & 0.00 \\ 0.00 & 0.50 \end{bmatrix}$。

### 2.2 第 1 拍（$k = 1$，$t = 0.1\text{ s}$）：输入 $u_0 = +2.0\text{ m/s}^2$，气压计测得 $z_1 = 10.30\text{ m}$

1. **状态预测**：

    $$
    \hat{\mathbf{x}}_{1|0} = \begin{bmatrix} 1 & 0.1 \\ 0 & 1 \end{bmatrix} \begin{bmatrix} 10.00 \\ 0.00 \end{bmatrix} + \begin{bmatrix} 0.005 \\ 0.1 \end{bmatrix} (2.0) = \begin{bmatrix} 10.00 \\ 0.00 \end{bmatrix} + \begin{bmatrix} 0.01 \\ 0.20 \end{bmatrix} = \begin{bmatrix} \mathbf{10.01\text{ m}} \\ \mathbf{0.20\text{ m/s}} \end{bmatrix}
    $$

2. **协方差预测（看清楚非对角线项 $0.05$ 是怎么长出来的！）**：
    先算 $\mathbf{F}\mathbf{P}_{0|0} = \begin{bmatrix} 1 & 0.1 \\ 0 & 1 \end{bmatrix} \begin{bmatrix} 0.20 & 0 \\ 0 & 0.50 \end{bmatrix} = \begin{bmatrix} 0.20 & 0.05 \\ 0 & 0.50 \end{bmatrix}$，再右乘 $\mathbf{F}^\top = \begin{bmatrix} 1 & 0 \\ 0.1 & 1 \end{bmatrix}$ 并加 $\mathbf{Q}$：

    $$
    \mathbf{P}_{1|0} = \begin{bmatrix} 0.20 + 0.05\times 0.1 & 0.05 \\ 0.50\times 0.1 & 0.50 \end{bmatrix} + \begin{bmatrix} 0.01 & 0 \\ 0 & 0.04 \end{bmatrix} = \begin{bmatrix} \mathbf{0.215} & \mathbf{0.050} \\ \mathbf{0.050} & \mathbf{0.540} \end{bmatrix}
    $$

    *物理人话解读*：因为 $h_1 = h_0 + 0.1 v_0$，上一拍的速度误差正相关地传递给了这一拍的高度误差，生成了非对角耦合协方差 $P_{hv} = +0.050$！
3. **计算新息 $r_1$、新息方差 $S_1$ 与二维卡尔曼增益 $\mathbf{K}_1$**：
    - 新息（气压计比预测高出 $0.29\text{ m}$）：

        $$
        r_1 = z_1 - \mathbf{H}\hat{\mathbf{x}}_{1|0} = 10.30 - 10.01 = \mathbf{+0.290\text{ m}}
        $$

    - 新息标量方差：

        $$
        S_1 = \mathbf{H}\mathbf{P}_{1|0}\mathbf{H}^\top + R = P_{1|0,\,11} + R = 0.215 + 0.250 = \mathbf{0.465\text{ m}^2}
        $$

    - 卡尔曼增益列向量：

        $$
        \mathbf{K}_1 = \mathbf{P}_{1|0}\mathbf{H}^\top S_1^{-1} = \begin{bmatrix} 0.215 \\ 0.050 \end{bmatrix} \times \frac{1}{0.465} = \begin{bmatrix} \mathbf{0.4624} \\ \mathbf{0.1075\text{ s}^{-1}} \end{bmatrix}
        $$

    *看增益第二行 $K_v = 0.1075\text{ s}^{-1}$*：正因为 $P_{hv} = 0.050 > 0$，滤波器推断“既然实际高度比预测高了 $+0.29\text{ m}$，说明刚才的速度大概率也估低了”，于是自动分配 $0.1075$ 的权重去上调速度！
4. **状态更新与协方差收缩**：

    $$
    \hat{\mathbf{x}}_{1|1} = \begin{bmatrix} 10.01 \\ 0.20 \end{bmatrix} + \begin{bmatrix} 0.4624 \\ 0.1075 \end{bmatrix} (0.290) = \begin{bmatrix} 10.01 + 0.1341 \\ 0.20 + 0.0312 \end{bmatrix} = \begin{bmatrix} \mathbf{10.1441\text{ m}} \\ \mathbf{0.2312\text{ m/s}} \end{bmatrix}
    $$

    $$
    \mathbf{P}_{1|1} = \left(\begin{bmatrix} 1 & 0 \\ 0 & 1 \end{bmatrix} - \begin{bmatrix} 0.4624 & 0 \\ 0.1075 & 0 \end{bmatrix}\right) \begin{bmatrix} 0.215 & 0.050 \\ 0.050 & 0.540 \end{bmatrix} = \begin{bmatrix} \mathbf{0.1156} & \mathbf{0.0269} \\ \mathbf{0.0269} & \mathbf{0.5346} \end{bmatrix}
    $$

    高度方差从预测时的 $0.215$ 迅速压低至 $0.1156$（比气压计自身方差 $0.25$ 更准！）。

### 2.3 第 2 拍（$k = 2$，$t = 0.2\text{ s}$）：输入 $u_1 = +2.0\text{ m/s}^2$，气压计测得 $z_2 = 10.22\text{ m}$

1. **预测步**：

    $$
    \hat{\mathbf{x}}_{2|1} = \begin{bmatrix} 10.1441 + 0.1(0.2312) + 0.01 \\ 0.2312 + 0.20 \end{bmatrix} = \begin{bmatrix} \mathbf{10.1772\text{ m}} \\ \mathbf{0.4312\text{ m/s}} \end{bmatrix}
    $$

    $$
    \mathbf{P}_{2|1} = \begin{bmatrix} 1 & 0.1 \\ 0 & 1 \end{bmatrix} \begin{bmatrix} 0.1156 & 0.0269 \\ 0.0269 & 0.5346 \end{bmatrix} \begin{bmatrix} 1 & 0 \\ 0.1 & 1 \end{bmatrix} + \begin{bmatrix} 0.01 & 0 \\ 0 & 0.04 \end{bmatrix} = \begin{bmatrix} \mathbf{0.1363} & \mathbf{0.0804} \\ \mathbf{0.0804} & \mathbf{0.5746} \end{bmatrix}
    $$

    （注意跨维协方差 $P_{hv}$ 已增长到 $0.0804$，滤波器对“位置变化反映速度误差”的耦合把握越来越强！）
2. **更新步**：
    - 新息 $r_2 = 10.2200 - 10.1772 = \mathbf{+0.0428\text{ m}}$；
    - 新息方差 $S_2 = 0.1363 + 0.2500 = \mathbf{0.3863\text{ m}^2}$；
    - 卡尔曼增益 $\mathbf{K}_2 = \frac{1}{0.3863}\begin{bmatrix} 0.1363 \\ 0.0804 \end{bmatrix} = \begin{bmatrix} \mathbf{0.3528} \\ \mathbf{0.2081\text{ s}^{-1}} \end{bmatrix}$（高度增益下降以抑制气压计毛刺，而速度观测耦合增益翻倍至 $0.2081$！）；
    - 后验估计：$\hat{\mathbf{x}}_{2|2} = \begin{bmatrix} \mathbf{10.1923\text{ m}} \\ \mathbf{0.4401\text{ m/s}} \end{bmatrix}$，$\mathbf{P}_{2|2} = \begin{bmatrix} \mathbf{0.0882} & \mathbf{0.0520} \\ \mathbf{0.0520} & \mathbf{0.5579} \end{bmatrix}$。

---

## 3. 嵌入式 C 语言实现：异步多速率 3 维增广状态（高度 + 速度 + 加速度零偏）

在真实硬件中，如果不把加速度计的常值/慢变零偏 $b_a$ 放进状态向量里一起估计，任何恒定零偏都会把速度一直拉偏。将状态增广为三维 $\mathbf{x} = [h,\; v,\; b_a]^\top$（动力学 $h_k = h_{k-1} + v_{k-1}\Delta t + \frac{1}{2}(a_{\text{meas}} - b_a)\Delta t^2$，$v_k = v_{k-1} + (a_{\text{meas}} - b_a)\Delta t$，$b_{a,k} = b_{a,k-1}$），以下无动态内存分配、采用 **Joseph 对称更新** 的 C 代码可直接运行在 Cortex-M4F MCU 上（预测步 $200\text{ Hz}$，观测更新步 $20\text{ Hz}$ 异步触发）：

```c
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    float x[3];       /* [0]: h (m), [1]: v (m/s), [2]: b_a (m/s^2, 加速度计零偏) */
    float P[3][3];    /* 3x3 状态误差协方差矩阵 */
    float sigma_a2;   /* 加速度计白噪声方差 (m/s^2)^2 */
    float sigma_ba2;  /* 零偏随机游走率方差 (m/s^3)^2 * dt */
} alt_kf3_t;

void alt_kf3_init(alt_kf3_t *kf, float h0, float sigma_acc, float sigma_bias_rw) {
    kf->x[0] = h0;
    kf->x[1] = 0.0f;
    kf->x[2] = 0.0f;

    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            kf->P[i][j] = 0.0f;
        }
    }
    kf->P[0][0] = 1.0f;
    kf->P[1][1] = 1.0f;
    kf->P[2][2] = 0.25f; /* 初始允许 +/- 0.5 m/s^2 零偏不确定度 */
    kf->sigma_a2  = sigma_acc * sigma_acc;
    kf->sigma_ba2 = sigma_bias_rw * sigma_bias_rw;
}

/**
 * @brief 200 Hz IMU 驱动预测步: a_meas 为扣除 1g 重力后的垂直加速度 (m/s^2)
 */
void alt_kf3_predict(alt_kf3_t *kf, float a_meas, float dt) {
    float a_net = a_meas - kf->x[2];
    float dt2_half = 0.5f * dt * dt;

    /* 1. 状态外推 x_{k|k-1} */
    kf->x[0] += kf->x[1] * dt + a_net * dt2_half;
    kf->x[1] += a_net * dt;
    /* x[2] (零偏随机游走模型预测均值不变) */

    /* 2. F 矩阵: [[1, dt, -0.5*dt^2], [0, 1, -dt], [0, 0, 1]] */
    float F[3][3] = {
        {1.0f, dt,   -dt2_half},
        {0.0f, 1.0f, -dt      },
        {0.0f, 0.0f,  1.0f    }
    };

    /* FP = F * P */
    float FP[3][3] = {{0}};
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            FP[i][j] = F[i][0] * kf->P[0][j] + F[i][1] * kf->P[1][j] + F[i][2] * kf->P[2][j];
        }
    }
    /* P_{k|k-1} = FP * F^T + Q (连续白噪声精确离散化 Q) */
    float dt2 = dt * dt;
    float dt3 = dt2 * dt;
    float dt4 = dt2 * dt2;
    float Q[3][3] = {
        {0.25f * dt4 * kf->sigma_a2, 0.5f * dt3 * kf->sigma_a2, 0.0f},
        {0.5f  * dt3 * kf->sigma_a2,        dt2 * kf->sigma_a2, 0.0f},
        {0.0f,                       0.0f,                      kf->sigma_ba2 * dt}
    };

    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            kf->P[i][j] = FP[i][0] * F[j][0] + FP[i][1] * F[j][1] + FP[i][2] * F[j][2] + Q[i][j];
        }
    }
}

/**
 * @brief 20 Hz 气压计测量更新步 (H = [1, 0, 0], Joseph 对称正定协方差更新)
 */
bool alt_kf3_update_baro(alt_kf3_t *kf, float z_baro, float r_var) {
    float innov = z_baro - kf->x[0];
    float S = kf->P[0][0] + r_var;
    if (S <= 1e-9f) {
        return false;
    }

    /* 卡尔曼增益 K = P[:,0] / S */
    float K[3] = {
        kf->P[0][0] / S,
        kf->P[1][0] / S,
        kf->P[2][0] / S
    };

    /* 状态修正 */
    for (int i = 0; i < 3; i++) {
        kf->x[i] += K[i] * innov;
    }

    /* Joseph 形式: P = (I - K*H) * P_prior * (I - K*H)^T + K * R * K^T */
    float A[3][3] = {
        {1.0f - K[0], 0.0f, 0.0f},
        {      -K[1], 1.0f, 0.0f},
        {      -K[2], 0.0f, 1.0f}
    };
    float AP[3][3] = {{0}};
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            AP[i][j] = A[i][0] * kf->P[0][j] + A[i][1] * kf->P[1][j] + A[i][2] * kf->P[2][j];
        }
    }
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            float p_ij = AP[i][0] * A[j][0] + AP[i][1] * A[j][1] + AP[i][2] * A[j][2]
                       + K[i] * r_var * K[j];
            kf->P[i][j] = p_ij;
        }
    }
    /* 强制对折平均消除任何浮点非对称尾差 */
    for (int i = 0; i < 3; i++) {
        for (int j = i + 1; j < 3; j++) {
            float sym = 0.5f * (kf->P[i][j] + kf->P[j][i]);
            kf->P[i][j] = sym;
            kf->P[j][i] = sym;
        }
    }
    return true;
}
```

---

## 4. 非线性扩展（EKF）与工程失效边界

当状态转移或观测呈非线性 $\mathbf{x}_k = f(\mathbf{x}_{k-1}, \mathbf{u}_{k-1}) + \mathbf{w}_{k-1}$、$\mathbf{z}_k = h(\mathbf{x}_k) + \mathbf{v}_k$（例如三维四元数旋转、UWB 测距 $d = \sqrt{(x-x_i)^2 + (y-y_i)^2}$、锂电池 OCV-SOC 曲线）时，扩展卡尔曼滤波（EKF）在当前估计点处计算一阶泰勒雅可比矩阵 $\mathbf{F}_{k-1} = \left.\frac{\partial f}{\partial \mathbf{x}}\right|_{\hat{\mathbf{x}}_{k-1|k-1}}$ 与 $\mathbf{H}_k = \left.\frac{\partial h}{\partial \mathbf{x}}\right|_{\hat{\mathbf{x}}_{k|k-1}}$ 代入协方差方程。现场部署最容易踩中以下四条崩溃红线：

1. **大初值误差触发 EKF 雅可比虚假过自信发散（Linearization Divergence）**：在 UWB 测距或磁力计航向初始化时，若初始位置/航向猜偏了 $90^\circ$，在错误点求出的雅可比梯度 $\mathbf{H}_k$ 方向全错，却依然把协方差 $\mathbf{P}_{k|k}$ 急剧缩水；一旦 $\mathbf{P}$ 缩得接近零，后续真观测进不来（$\mathbf{K}_k \to \mathbf{0}$），滤波器永久锁死在假轨迹上！对强非线性或大初值不确定系统，必须先用几何三边测量/TRIAD 粗对齐初值，或升级为免雅可比采样点的**无迹卡尔曼滤波（UKF）**及**误差状态卡尔曼滤波（ESKF / Indirect KF）**。
2. **非高斯野值（GNSS 城市峡谷多径反射 $50\text{ m}$ 跳变）瞬间拉垮高斯平方损失**：标准 KF 的最优性严格建立在高斯白噪声假设上，重尾野值会按线性增益把整个状态向量硬拽跑偏，连带污染速度与零偏估计。更新步执行前**必须串接归一化新息平方（NIS）卡方门限检验 $\mathbf{r}_k^\top \mathbf{S}_k^{-1} \mathbf{r}_k \le \chi^2_\alpha$**（超限则拒绝该次野值或启用 Huber 鲁棒饱和权重）。
3. **不可观测子空间（Unobservability）协方差无界暴涨**：例如仅靠加速度计和陀螺仪（无磁力计、无双天线 GNSS 速度矢量）悬停静止时，偏航角（Yaw）与水平位置均处于不可观测子空间，对应维度的协方差 $P_{\psi\psi}$ 会随时间无限增长直至浮点溢出或污染其他耦合项。设计增广状态前必须校验能观性矩阵 $\mathcal{O} = [\mathbf{H}^\top, (\mathbf{H}\mathbf{F})^\top, \dots]^\top$ 的秩。
4. **多传感器时间戳不同步（Out-of-Sequence Measurement, OOSM）**：GNSS NMEA 串口解析延迟常达 $80\sim 150\text{ ms}$。若把 $100\text{ ms}$ 前采集的旧位置观测直接与当前时刻 $\hat{\mathbf{x}}_{k|k-1}$ 相减做新息，机动转弯时 $10\text{ m/s} \times 0.1\text{ s} = 1.0\text{ m}$ 的时间错位会被滤波器误认为加速度计出现了巨额反方向零偏！高速运动融合必须为 IMU 建立环形状态缓冲队列（Ring Buffer），按硬件 PPS 时间戳回溯对齐后再重播（Re-propagate）至当前时刻。

---

## 参考文献

1. Kalman, R. E. "A New Approach to Linear Filtering and Prediction Problems," *Transactions of the ASME — Journal of Basic Engineering*, vol. 82, Series D, pp. 35–45, 1960.
2. Simon, D. *Optimal State Estimation: Kalman, $H_\infty$, and Nonlinear Approaches*, John Wiley & Sons, 2006.
3. Bar-Shalom, Y., Li, X. R., & Kirubarajan, T. *Estimation with Applications to Tracking and Navigation: Theory, Algorithms and Software*, John Wiley & Sons, 2001.
4. Solà, J. *Quaternion kinematics for the error-state Kalman filter*, arXiv:1711.02508, 2017.
5. Mahony, R., Hamel, T., & Pflimlin, J.-M. "Nonlinear Complementary Filters on the Special Orthogonal Group," *IEEE Transactions on Automatic Control*, vol. 53, no. 5, pp. 1203–1218, June 2008.
