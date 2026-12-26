---
schema_version: '1.0'
id: sensor-fault-detection-isolation
title: 传感器故障检测与隔离FDI方法
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - sensor-data-fusion-kalman-filter
  - sensor-aging-drift-compensation
tags:
  - FDI
  - 故障检测
  - 故障隔离
  - 冗余
  - 残差
  - 传感器诊断
  - IoT
---
# 传感器故障检测与隔离FDI方法

在无人值守的智慧水务加氯泵站、燃气管道压力终端与农田自动滴灌控制节点中，一颗坏掉的传感器如果不被识别隔离，往往比整机断电更危险：I2C 湿度探头内部寄存器卡死（Stuck-at）在干燥值会让水泵彻夜狂灌淹毁大棚；气压高度计进水结冰产生 $+15\text{ m}$ 阶跃偏置（Bias）如果直接喂进卡尔曼融合器，会立刻把无人机垂直速度与加速度零偏全部带崩坠机。

传感器故障检测与隔离（Fault Detection and Isolation, FDI）以及后续的容错重构（Fault-Tolerant Reconfiguration）构成了自主感知系统的免疫防线：先以给定虚警率 $\alpha$ 统计判决**“是否存在故障（Detection）”**，再通过硬件多数表决或结构化解析冗余矩阵定位**“具体哪一路通道坏了（Isolation）”**，最后将该通道从控制/融合环路平滑切除降级运行。本文严格推导卡尔曼新息卡方（$\chi^2$）检验、捕获慢漂移的序贯累积和（Page's CUSUM）方程与结构化残差隔离签名表，并通过完整数值手算揭示“斜坡慢漂移拖垮卡尔曼滤波器”的致命陷阱。

---

## 1. 传感器五类故障数学模型与可检测性特征

设第 $i$ 路传感器真实物理量为 $y_i(k)$，正常高斯测量白噪声为 $v_i(k) \sim \mathcal{N}(0, \sigma_i^2)$。常见现场故障可统一建模为加性/乘性畸变：

| 故障模式 | 数学观测表达式 $z_i(k)$ | 一阶均值与二阶方差统计指纹 | 物理诱因实例 | 单拍阈值可检性 |
| :--- | :--- | :--- | :--- | :--- |
| 阶跃偏置（Step Bias） | $y_i(k) + b \cdot u(k - k_0)$ | 残差均值突跳 $+b$，方差不变 | 机械碰撞失调、基准电源跌落、多径跳变 | 高（$\lvert b \rvert > 3\sigma$ 时） |
| 渐变漂移（Incipient Drift） | $y_i(k) + \eta (k - k_0) \Delta t$ | 残差均值极缓慢爬坡，方差不变 | 催化/电化学中毒老化、探头结垢积灰 | **最难（易拖偏观测器）** |
| 数据冻结卡死（Stuck-at） | $z_i(k_0) \equiv C$（常数） | **滑动窗口样本方差跌落至 $0$** | ADC 转换状态机死锁、传感器端缓存未刷新 | 需最小方差下界检验！ |
| 增益缩放（Scale / Gain） | $(1 + \delta_g) y_i(k) + v_i(k)$ | 残差幅度与信号绝对大小成正比 | 四线电桥激励线接触不良分压、光学窗口脏污 | 低量程区隐蔽，高量程显现 |
| 噪声劣化 / 间歇接触 | $y_i(k) + \kappa v_i(k)\; (\kappa \gg 1)$ | 残差均值仍为 $0$，**二阶方差暴增 $\kappa^2$ 倍** | 接线端子松动打火、屏蔽层断裂引入变频器干扰 | 需滑动方差卡方上界检验 |

---

## 2. 基于模型的新息卡方（$\chi^2$）检验与序贯 CUSUM 漂移检验

### 2.1 卡尔曼归一化新息平方（NIS）卡方检验推导

在线性高斯状态估计器中，当系统无故障（零假设 $H_0$）且模型匹配时，$p$ 维测量新息（残差）向量 $\mathbf{r}_k = \mathbf{z}_k - \mathbf{H}_k \hat{\mathbf{x}}_{k|k-1} \in \mathbb{R}^p$ 是严格零均值、协方差为 $\mathbf{S}_k = \mathbf{H}_k \mathbf{P}_{k|k-1} \mathbf{H}_k^\top + \mathbf{R}_k$ 的多元高斯白噪声序列：$\mathbf{r}_k \sim \mathcal{N}(\mathbf{0}, \mathbf{S}_k)$。

构造二次型马氏距离平方——即**归一化新息平方（Normalized Innovation Squared, NIS）统计量** $\gamma_k$：

$$
\gamma_k = \mathbf{r}_k^\top \mathbf{S}_k^{-1} \mathbf{r}_k
$$

由于 $\mathbf{S}_k^{-1/2} \mathbf{r}_k$ 是 $p$ 个相互独立的标准正态随机变量 $\mathcal{N}(0, 1)$，其平方和在 $H_0$ 下严格服从**自由度为 $p$ 的卡方分布 $\chi^2(p)$**（期望均值 $\mathbb{E}[\gamma_k] = p$，方差 $2p$）！
给定系统允许的单步虚警概率 $\alpha$（例如 $\alpha = 0.01$ 或 $\alpha = 0.001$），查卡方分位数表得硬判决门限 $\chi^2_\alpha(p)$：

$$
\gamma_k = \mathbf{r}_k^\top \mathbf{S}_k^{-1} \mathbf{r}_k \underset{H_0}{\overset{H_1}{\gtrless}} \chi^2_\alpha(p)
$$

| 观测维度 $p$ | $\alpha = 0.05$ 门限 | $\alpha = 0.01$ 门限 | $\alpha = 0.0027$（等效单维 $3\sigma$）门限 | $\alpha = 0.001$ 门限 |
| :--- | :--- | :--- | :--- | :--- |
| $p = 1$（标量通道） | $3.841$ | $6.635$ | $9.000$ | $10.828$ |
| $p = 2$（双维观测） | $5.991$ | $9.210$ | $11.829$ | $13.816$ |
| $p = 3$（三维位置/三轴） | $7.815$ | $11.345$ | $14.156$ | $16.266$ |

若要同时捕获“残差均值未变但噪声方差膨胀”或“微弱持续偏置”，可对最近 $W$ 拍互不相关的新息求滑动窗口累加和 $\Gamma_{k,W} = \sum_{j=k-W+1}^k \gamma_j$，它在 $H_0$ 下服从自由度为 **$W \cdot p$** 的卡方分布 $\chi^2(W p)$；逆に若 $\Gamma_{k,W}$ 跌破卡方分布**左尾下分位点** $\chi^2_{1-\alpha}(W p)$（残差死水一潭远小于物理热噪声下限），则精准报警**传感器卡死（Stuck-at）或测量噪声矩阵 $\mathbf{R}$ 设得虚大**！

### 2.2 捕获亚阈值慢漂移：Page 双边序贯累积和（CUSUM）对数似然比

单步卡方检验的软肋在于**对幅度为 $1.0\sigma \sim 2.0\sigma$ 的微小偏置/慢漂移极不敏感**：以 $p=1$、门限 $\chi^2_{0.0027}(1) = 9.0$（即 $\lvert r_k \rvert > 3\sigma_r$）为例，若传感器发生了 $+1.5\sigma_r$ 的恒定偏差，单拍触发报警的概率仅为 $6.7\%$（漏检率高达 **$93.3\%$**！）。

对标准化标量残差 $\tilde{r}_k = r_k / \sqrt{S_k} \sim \mathcal{N}(0, 1)$，欲以最快速度检测幅度至少为 $\nu$（以标准差倍数计，通常取 $\nu = 0.5\sim 1.0$）的正负均值偏移，根据高斯分布对数似然比 $\ln\frac{p(\tilde{r}_k \mid \mu = \pm \nu)}{p(\tilde{r}_k \mid \mu = 0)} = \pm \nu \left(\tilde{r}_k \mp \frac{\nu}{2}\right)$，得到 **Page 双边 CUSUM 递推统计量**：

$$
\begin{aligned}
g_k^+ &= \max\left(0,\; g_{k-1}^+ + \tilde{r}_k - \frac{\nu}{2}\right) \\
g_k^- &= \max\left(0,\; g_{k-1}^- - \tilde{r}_k - \frac{\nu}{2}\right)
\end{aligned}
$$

- **无故障时（$\mathbb{E}[\tilde{r}_k] = 0$）**：每拍增量均值 $-\nu/2 < 0$，两路累加器被死死压在 $0$ 地板上；
- **出现 $+\Delta \mu$ 正向漂移时（$\Delta \mu > \nu/2$）**：每拍平均净增 $(\Delta \mu - \nu/2) > 0$，$g_k^+$ 呈斜坡线性抬升，在平均约 $N_{\text{delay}} \approx \frac{h}{\Delta \mu - \nu/2}$ 拍内击穿决策门限 $h$（典型取 $\nu = 1.0,\; h = 4.0\sim 5.0$，无故障平均虚警间隔 $\text{ARL}_0 > 900\sim 2500$ 拍，而对 $1.5\sigma$ 偏移仅需 $4.0 / (1.5 - 0.5) = \mathbf{4\sim 5}$ 拍即可锁定报警！）。

---

## 3. 不跳步数值手算算例：双冗余气压计 + IMU 节点的卡方检测与通道隔离

### 3.1 故障注入场景与先验矩阵

无人机搭载 IMU 预测出当前时刻先验高度 $\hat{h}_{k|k-1} = 100.00\text{ m}$、先验高度方差 $P_{hh} = 0.10\text{ m}^2$。机上装有两颗独立气压高度计同时观测高度 $h$：
- 观测矩阵 $\mathbf{H} = \begin{bmatrix} 1 \\ 1 \end{bmatrix}$（假设仅对高度维检验，$p = 2$），两颗气压计独立测量方差均为 $\sigma_b^2 = 0.15\text{ m}^2 \implies \mathbf{R} = \begin{bmatrix} 0.15 & 0 \\ 0 & 0.15 \end{bmatrix}$。
- 在第 $k$ 拍，1 号气压计静压孔结冰产生偏置故障，读数为 $z_{k,1} = 101.80\text{ m}$；2 号气压计正常，读数为 $z_{k,2} = 99.90\text{ m}$。设定显著性水平 $\alpha = 0.01$（查表得二维卡方门限 **$\chi^2_{0.01}(2) = 9.210$**，单维隔离门限 **$\chi^2_{0.01}(1) = 6.635$**）。

### 3.2 四步手算推演：检测 $\to$ 求逆 $\to$ 通道隔离 $\to$ 容错重构

**第 1 步：计算二维新息向量 $\mathbf{r}_k$ 与耦合新息协方差矩阵 $\mathbf{S}_k$**

$$
\mathbf{r}_k = \mathbf{z}_k - \mathbf{H}\hat{h}_{k|k-1} = \begin{bmatrix} 101.80 - 100.00 \\ 99.90 - 100.00 \end{bmatrix} = \begin{bmatrix} \mathbf{+1.80\text{ m}} \\ \mathbf{-0.10\text{ m}} \end{bmatrix}
$$

$$
\mathbf{S}_k = \mathbf{H} P_{hh} \mathbf{H}^\top + \mathbf{R} = \begin{bmatrix} 1 \\ 1 \end{bmatrix} (0.10) \begin{bmatrix} 1 & 1 \end{bmatrix} + \begin{bmatrix} 0.15 & 0 \\ 0 & 0.15 \end{bmatrix} = \begin{bmatrix} \mathbf{0.25} & \mathbf{0.10} \\ \mathbf{0.10} & \mathbf{0.25} \end{bmatrix}\text{ m}^2
$$

（注意 $\mathbf{S}_k$ 非对角线为 $0.10\neq 0$，因为两路新息共享同一个先验预测误差 $\tilde{h}_{k|k-1}$！）

**第 2 步：精确求 $\mathbf{S}_k^{-1}$ 并计算联合 NIS 统计量 $\gamma_k$**
二维矩阵行列式 $\det(\mathbf{S}_k) = 0.25 \times 0.25 - 0.10 \times 0.10 = 0.0625 - 0.0100 = \mathbf{0.0525}$：

$$
\mathbf{S}_k^{-1} = \frac{1}{0.0525} \begin{bmatrix} 0.25 & -0.10 \\ -0.10 & 0.25 \end{bmatrix} = \begin{bmatrix} 4.7619 & -1.9048 \\ -1.9048 & 4.7619 \end{bmatrix}\text{ m}^{-2}
$$

计算二次型 $\gamma_k = \mathbf{r}_k^\top \mathbf{S}_k^{-1} \mathbf{r}_k$：
- 先算 $\mathbf{S}_k^{-1}\mathbf{r}_k = \begin{bmatrix} 4.7619(1.80) - 1.9048(-0.10) \\ -1.9048(1.80) + 4.7619(-0.10) \end{bmatrix} = \begin{bmatrix} 8.5714 + 0.1905 \\ -3.4286 - 0.4762 \end{bmatrix} = \begin{bmatrix} 8.7619 \\ -3.9048 \end{bmatrix}$；
- 再左乘 $\mathbf{r}_k^\top = [1.80,\; -0.10]$：

    $$
    \gamma_k = 1.80 \times 8.7619 + (-0.10) \times (-3.9048) = 15.7714 + 0.3905 = \mathbf{16.162} > \chi^2_{0.01}(2) = 9.210!
    $$

**检测结论**：联合卡方统计量显著超限，立即拉响全局异常警报，**冻结联合测量更新，严禁把 $+1.80\text{ m}$ 脏数据喂进状态器**！

**第 3 步：结构化残差故障隔离（区分“1 号坏”“2 号坏”还是“IMU 预测本身飞了”）**
构造 3 条结构化边缘检验残差，生成如下**故障签名矩阵（Fault Signature Matrix）**：
- $d_1 = \frac{r_{k,1}^2}{S_{k,11}} = \frac{(1.80)^2}{0.25} = \mathbf{12.96} > 6.635$（置 `1`：气压计 1 与 IMU 不一致）；
- $d_2 = \frac{r_{k,2}^2}{S_{k,22}} = \frac{(-0.10)^2}{0.25} = \mathbf{0.04} \le 6.635$（置 `0`：气压计 2 与 IMU 高度吻合）；
- $d_{12} = \frac{(z_{k,1} - z_{k,2})^2}{\sigma_{b1}^2 + \sigma_{b2}^2} = \frac{(1.90)^2}{0.30} = \mathbf{12.03} > 6.635$（置 `1`：纯硬件直接互比不一致，彻底剥离了 IMU 模型误差！）。

| 候选故障源 | $d_1$（Baro1 vs IMU） | $d_2$（Baro2 vs IMU） | $d_{12}$（Baro1 vs Baro2） | 实测二进制签名匹配 |
| :--- | :--- | :--- | :--- | :--- |
| 无故障正常态 | `0` | `0` | `0` | 不匹配 |
| **气压计 1 故障** | **`1`** | **`0`** | **`1`** | **精准命中 `[1, 0, 1]`！** |
| 气压计 2 故障 | `0` | `1` | `1` | 不匹配 |
| IMU 先验预测故障（如强过载削顶） | `1` | `1` | `0` | 不匹配 |

**第 4 步：容错重构（Reconfiguration）**
精准隔离出 1 号气压计后，仅用健康的 2 号气压计单通道执行标量卡尔曼更新：$K^{(2)} = \frac{0.10}{0.25} = 0.40$，$\hat{h}_{k|k} = 100.00 + 0.40(-0.10) = \mathbf{99.96\text{ m}}$，$P_{hh}^+ = (1 - 0.40)\times 0.10 = 0.06\text{ m}^2$，控制回路零冲击无缝续行！

---

## 4. 资源受限 MCU 在线诊断 C 实现（卡死 + NIS 卡方 + CUSUM 状态机）

```c
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

typedef enum {
    CH_HEALTHY = 0,
    CH_SUSPECT = 1, /* 瞬态野值观察态: 暂停融合但不永久拉黑 */
    CH_ISOLATED = 2 /* 确认永久故障: 彻底切除并上报运维告警 */
} fdi_state_t;

typedef struct {
    fdi_state_t state;
    float cusum_pos;
    float cusum_neg;
    float last_raw;
    uint16_t stuck_cnt;
    uint8_t  nis_fail_streak;
} fdi_channel_t;

/**
 * @brief 单通道低开销在线 FDI 检验 (RAM 仅 24 字节/通道)
 * @param z_raw      当前传感器原始读数
 * @param z_pred     模型/融合器先验预测值 (H * x_pred)
 * @param s_var      新息标量方差 (H * P * H^T + R)
 * @param eps_stuck  最小物理底噪分辨率 (连续不变超过 stuck_limit 拍判 ADC 卡死)
 */
fdi_state_t fdi_eval_scalar_channel(fdi_channel_t *ch,
                                    float z_raw,
                                    float z_pred,
                                    float s_var,
                                    float eps_stuck,
                                    uint16_t stuck_limit) {
    if (ch->state == CH_ISOLATED) {
        return CH_ISOLATED;
    }

    /* 1. 硬件/寄存器冻结卡死检测 (Stuck-at Zero-Variance Check) */
    if (fabsf(z_raw - ch->last_raw) <= eps_stuck) {
        if (++ch->stuck_cnt >= stuck_limit) {
            ch->state = CH_ISOLATED;
            return CH_ISOLATED;
        }
    } else {
        ch->stuck_cnt = 0;
        ch->last_raw = z_raw;
    }

    /* 2. 单拍 NIS 卡方门限检验 (p=1, alpha=0.0027 -> chi2 = 9.0, 即 3-sigma) */
    if (s_var <= 1e-12f || isnan(z_raw)) {
        ch->state = CH_ISOLATED;
        return CH_ISOLATED;
    }
    float innov = z_raw - z_pred;
    float nis = (innov * innov) / s_var;

    if (nis > 9.0f) {
        ch->nis_fail_streak++;
        /* 连续 5 拍超卡方门限确认硬偏置故障; 偶发 1~4 拍作为野值拦截跳过当拍更新 */
        ch->state = (ch->nis_fail_streak >= 5u) ? CH_ISOLATED : CH_SUSPECT;
        return ch->state;
    }
    ch->nis_fail_streak = 0;

    /* 3. Page 双边 CUSUM 捕获亚阈值慢漂移 (nu = 1.0 sigma, 阈值 h = 5.0 sigma) */
    float norm_r = innov / sqrtf(s_var);
    const float half_nu = 0.5f;
    const float h_thresh = 5.0f;

    ch->cusum_pos = fmaxf(0.0f, ch->cusum_pos + norm_r - half_nu);
    ch->cusum_neg = fmaxf(0.0f, ch->cusum_neg - norm_r - half_nu);

    if (ch->cusum_pos > h_thresh || ch->cusum_neg > h_thresh) {
        ch->state = CH_ISOLATED;
        return CH_ISOLATED;
    }

    ch->state = CH_HEALTHY;
    return CH_HEALTHY;
}
```

---

## 5. 真实工程失效边界

1. **斜坡慢漂移“温水煮青蛙”污染卡尔曼状态（Filter Smearing / Poisoning）**：
    这是模型残差 FDI 最阴险的死穴！如果一颗无硬件冗余的传感器以极慢速率（每拍仅偏移 $0.05\sigma$）发生斜坡漂移，不仅单拍 NIS $\gamma_k \ll \chi^2_\alpha$ 毫发无损，而且**每一次更新都会把卡尔曼内部状态 $\hat{\mathbf{x}}_{k|k}$（甚至把无辜的 IMU 零偏估计 $b_a$）一点点往故障方向拽过去**！结果预测值跟着故障读数一起跑，新息 $\mathbf{r}_k = \mathbf{z}_k - \mathbf{H}\hat{\mathbf{x}}_{k|k-1}$ 始终接近于零，连挂在该新息上的 CUSUM 都会被骗过！
    - **唯一根治手段**：对于慢漂移故障，不能仅检验被该传感器自身污染过的闭环主滤波器新息，必须引入**直接不依赖被检通道的独立解析冗余/硬件异构参考**，或运行**联邦卡尔曼滤波器组（Federated / Bank of Sub-Filters，每个子滤波器排除不同传感器，以主-子状态差做慢漂移卡方检验，如航空 RAIM 完好性算法）**。
2. **共因失效（Common-Cause Failure）击穿三模冗余（TMR）**：把三颗同型号模拟压力传感器挂在同一颗 $3.3\text{ V}$ LDO 和同一个航空插头上做“三取二表决”，一旦 LDO 电压跌落至 $2.8\text{ V}$ 或插头进水腐蚀共地线，三颗传感器同步向下偏漂 $15\%$，两两差值依然为 $0$，TMR 投票器会满怀信心地把错误低压当作真值输出！安全仪表系统（IEC 61508 SIL 2/3）要求冗余通道必须具备**异构物理原理（例如 1 路压阻 + 1 路电容式 / 超声液位）+ 独立供电轨与独立接插件**。
3. **误把单拍电磁脉冲野值当永久故障“拉黑（False Isolation）”**：工业现场继电器吸合常引发持续 $1\sim 2$ 个采样周期的毛刺。若一见 $\gamma_k > \chi^2_\alpha$ 就立刻把传感器永久置为 `ISOLATED`，运行一天后所有冗余传感器就全被误杀光了。必须区分**瞬态野值剔除（Gating / `CH_SUSPECT`：当拍跳过更新，后续继续观察）**与**持久故障确认（连续 $M$ 拍超限或滑动窗口失败率 $> 60\%$ 才永久切除）**。
4. **通道切除瞬间的控制量阶跃冲击（Bumpless Transfer）**：当主控 PID 正在跟踪的传感器被隔离、瞬间切换到存在 $0.5^\circ\text{C}$ 固有偏差的备用传感器或虚拟软测量值时，观测值的阶跃跳变会让 PID 微分项 $K_d \frac{de}{dt}$ 打出满幅阀门冲击。重构切换必须在控制器侧配套执行一阶斜坡过渡（Slew-Rate Limiting）或无扰切换积分器重对齐。

---

## 参考文献

1. Basseville, M., & Nikiforov, I. V. *Detection of Abrupt Changes: Theory and Application*, Prentice Hall, 1993.
2. Blanke, M., Kinnaert, M., Lunze, J., & Staroswiecki, M. *Diagnosis and Fault-Tolerant Control*, 3rd ed., Springer, 2016.
3. Isermann, R. *Fault-Diagnosis Systems: An Introduction from Fault Detection to Fault Tolerance*, Springer, 2006.
4. Ding, S. X. *Model-Based Fault Diagnosis Techniques: Design Schemes, Algorithms, and Tools*, 2nd ed., Springer, 2013.
5. International Electrotechnical Commission (IEC). *IEC 61508:2010 Functional safety of electrical/electronic/programmable electronic safety-related systems*, Edition 2.0, 2010.
