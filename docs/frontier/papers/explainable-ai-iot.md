---
schema_version: '1.0'
id: explainable-ai-iot
title: 可解释 AI for IoT：让黑箱决策变得透明
layer: 8
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites: UNKNOWN
tags:
- 可解释AI
- XAI
- SHAP
- LIME
- 边缘推理
- 时序解释
- IoT合规
- 反事实解释
---
# 可解释 AI for IoT：让黑箱决策变得透明

当部署在风力发电机舱、配电网馈线终端或穿戴式心电（ECG）监护仪上的边缘神经网络输出一个孤零零的故障概率 $f(x) = 0.94$ 时，现场运维与临床体系面临双重死锁：第一，值班工程师无法区分这个 $0.94$ 是由轴承内圈故障特征频带（$120\text{ Hz}$ 包络能量）触发的真实预警，还是由接地松动引入的 $50\text{ Hz}$ 工频毛刺骗过了卷积核，因而不敢下达代价数万元的停机检修令；第二，欧盟《人工智能法案》（EU AI Act, Regulation 2024/1689）[8] 将关键基础设施控制与医疗监测设备划入高风险 AI 系统，强制要求每次自动化决策具备可审计的特征归因记录。

然而，在只有几百 KB SRAM 的微控制器（MCU，如 STM32H7）或几瓦功耗的 ARM 边缘网关上直接套用主流事后解释（Post-hoc XAI）工具会立刻碰壁：**精确 Shapley 值的计算复杂度随传感器特征数呈 $2^{|F|}$ 指数爆炸**，而用局部线性平面近似黑箱的 **LIME 在工业传感器常见的强非线性硬阈值跳变处会给出完全误导甚至符号反转的虚假解释**。边缘 XAI 设计必须在复杂度账本与数学公理边界内选型。

---

## 1. Shapley 值与 SHAP 的精确定义及 $2^{|F|}$ 指数爆炸算例

### 1.1 Shapley 值公式与四大唯一性公理

合作博弈论中的 Shapley 值 [1] 与 Lundberg 和 Lee 统一提出的 SHAP（SHapley Additive exPlanations）[3] 将单次模型预测 $f(x)$ 相对于背景基线期望 $\phi_0 = \mathbb{E}[f(X)]$ 的偏移量，公平地分配给特征全集 $F = \{1, 2, \dots, |F|\}$ 中的每一路传感器特征 $i$。特征 $i$ 的归因值 $\phi_i$ 定义为它在所有不包含 $i$ 的特征子集（联盟）$S \subseteq F \setminus \{i\}$ 上的加权边际贡献之和：

$$
\phi_i = \sum_{S \subseteq F \setminus \{i\}} \frac{|S|!\,(|F| - |S| - 1)!}{|F|!} \Big[ f(S \cup \{i\}) - f(S) \Big]
$$

公式中每一项的具体物理与概率含义如下：

- $f(S)$：只观测到传感器子集 $S$ 的实测读数 $x_S$，而将其余未选传感器 $F \setminus S$ 按背景分布积分边缘化（或用正常工况基线样本填充）后的条件期望预测 $\mathbb{E}[f(X) \mid X_S = x_S]$；
- $f(S \cup \{i\}) - f(S)$：在已知子集 $S$ 读数的前提下，新接入第 $i$ 路传感器读数使模型告警概率产生的净增量；
- $\frac{|S|!\,(|F| - |S| - 1)!}{|F|!}$：排列组合权重——把 $|F|$ 路传感器按随机顺序依次接入系统共有 $|F|!$ 种全排列，其中恰好以集合 $S$ 排在 $i$ 之前（有 $|S|!$ 种排法）、其余 $|F|-|S|-1$ 个特征排在 $i$ 之后的排列占比。

Shapley 值之所以成为监管审计的黄金基准，是因为它是数学上**唯一**同时满足以下四条公理的可加归因方法 [3]：**局部准确性（效率公理）** $\sum_{i=1}^{|F|} \phi_i = f(x) - f(\varnothing)$（各传感器贡献加起来严丝合缝等于总预测减基线，不丢不漏）、**对称性**（作用完全相同的两路冗余传感器获得相等归因）、**虚拟性**（在任何子集中都不改变输出的无关噪声通道 $\phi_i = 0$）以及**可加性**（随机森林多棵树归因等于单树归因之和）。

### 1.2 三传感器协同故障手算算例与 $2^{|F|}$ 指数爆炸账本

**（1）最小可跟手算算例（$|F| = 3$ 路传感器，$2^3 = 8$ 个子集）**

设某水泵边缘分类器输入 3 路特征 $F = \{V\text{ (振动)}, T\text{ (温升)}, C\text{ (电流)}\}$，正常基线故障概率 $f(\varnothing) = 0.10$。当前发生气蚀并发轴承摩擦，实测样本在全部 $8$ 个特征子集上的模型输出如下：

- 单特征：$f(\{V\}) = 0.30,\; f(\{T\}) = 0.20,\; f(\{C\}) = 0.10$；
- 双特征：$f(\{V, T\}) = 0.80$（振动与温升同时走高触发强协同交叉非线性！），$f(\{V, C\}) = 0.30,\; f(\{T, C\}) = 0.20$；
- 全特征：$f(\{V, T, C\}) = 0.86$。

逐项代入 Shapley 公式手算振动通道 $\phi_V$（$|F| = 3,\; |F|! = 6$）：

- $S = \varnothing$（$|S|=0$，权重 $\frac{0!\,2!}{6} = \frac{1}{3}$）：$\frac{1}{3}\times(0.30 - 0.10) = \frac{0.20}{3}$；
- $S = \{T\}$（$|S|=1$，权重 $\frac{1!\,1!}{6} = \frac{1}{6}$）：$\frac{1}{6}\times(0.80 - 0.20) = \frac{0.60}{6}$；
- $S = \{C\}$（$|S|=1$，权重 $\frac{1!\,1!}{6} = \frac{1}{6}$）：$\frac{1}{6}\times(0.30 - 0.10) = \frac{0.20}{6}$；
- $S = \{T, C\}$（$|S|=2$，权重 $\frac{2!\,0!}{6} = \frac{1}{3}$）：$\frac{1}{3}\times(0.86 - 0.20) = \frac{0.66}{3}$。

求和得 $\phi_V = \frac{0.40 + 0.60 + 0.20 + 1.32}{6} = \frac{2.52}{6} = \mathbf{+0.42}$。同理算出温升归因 $\phi_T = \frac{1}{3}(0.10) + \frac{1}{6}(0.50) + \frac{1}{6}(0.10) + \frac{1}{3}(0.56) = \frac{1.92}{6} = \mathbf{+0.32}$，电流归因 $\phi_C = \frac{1}{3}(0) + \frac{1}{6}(0) + \frac{1}{6}(0) + \frac{1}{3}(0.86 - 0.80) = \mathbf{+0.02}$。

核对效率公理：$\phi_V + \phi_T + \phi_C = 0.42 + 0.32 + 0.02 = \mathbf{0.76} = f(F) - f(\varnothing) = 0.86 - 0.10$。注意看朴素“单特征置零消融法”会漏掉什么：单独看电流 $f(\{C\}) - f(\varnothing) = 0$，但当 $V, T$ 同时高企时电流提供了 $+0.06$ 的确认增量，Shapley 精确按 $\frac{1}{3}$ 排列权重给 $\phi_C$ 记了 $+0.02$，并把 $V, T$ 之间的协同增益公平均摊到了两者头上。

**（2）$|F| \ge 32$ 时的 $2^{|F|}$ 端侧算力灾难**

一旦回到真实工业网关，哪怕只接 4 路三轴加速度计、每轴提取 8 个频带能量，输入维度就达到 $|F| = 32$（常见时序滑动窗更是 $|F| = 128\sim 1024$）：

- $|F| = 32$ 时，精确评估所有子集需要调用模型 **$2^{32} = 4,294,967,296 \approx 4.29 \times 10^9$ 次**！
- 即便模型在 STM32H7 MCU（Cortex-M7 @ $480\text{ MHz}$）上单次前向推理极快，只需 $0.5\text{ ms}$，算完**单次报警**的精确 SHAP 也要耗时 $4.29 \times 10^9 \times 0.5\text{ ms} = 2.15 \times 10^6\text{ s} \approx \mathbf{24.9\text{ 天}}$；当 $|F| = 64$ 时，$2^{64} \approx 1.84 \times 10^{19}$ 次推理相当于 **$2.92 \times 10^8$ 年**。

---

## 2. 多项式与梯度加速方案：TreeSHAP vs 积分梯度（IG）

要在毫秒至百毫秒预算内在边缘跑通具备公理保障的归因，必须放弃模型无关的暴力枚举，利用特定模型结构把指数复杂度压回多项式或常数次反向传播：

### 2.1 TreeSHAP：树模型上的精确多项式加速

工业表格型与频域统计特征预测性维护（PdM）中，LightGBM / XGBoost / 随机森林往往比深度网络精度更高、内存更省。Lundberg 等提出的 **TreeSHAP** [5] 利用决策树分支路径上的子集权重动态规划递推，无需做任何蒙特卡洛近似，就能把**精确**树路径 Shapley 值的计算复杂度从 $O(T L 2^{|F|})$ 直接降为多项式级：

$$
\mathcal{O}\!\left(T \cdot L \cdot D^2\right)
$$

其中 $T$ 为决策树棵数，$L$ 为单棵树最大叶子节点数，$D$ 为最大树深。

- **板级耗时核算**：一个典型的工业轴承故障分类 LightGBM 模型取 $T = 50$ 棵树、最大叶节点 $L = 32$、树深 $D = 5$，即使输入特征多达 $|F| = 64$ 维，单次精确 TreeSHAP 仅需约 $T \cdot L \cdot D^2 = 50 \times 32 \times 25 = \mathbf{40,000}$ 次基础浮点乘加，在 Cortex-M7 MCU 上耗时 **$<0.5\text{ ms}$**（Cortex-A53 网关上 **$<0.05\text{ ms}$**），且树结构+路径状态工作缓冲装进 **$<32\text{ KiB}$ SRAM** 绰绰有余——**这是资源受限边缘表格/特征级告警唯一兼具理论精确性与硬实时性能的首选方案**。

### 2.2 积分梯度（Integrated Gradients, IG）：深度网络饱和盲区的解法

对于端到端吃原始一维波形（如 1D-CNN 心电分类）或图像的深度网络，TreeSHAP 不适用。很多轻量代码直接用“输入乘梯度” $x_i \cdot \frac{\partial f(x)}{\partial x_i}$ 充当归因，但这在激活饱和区会严重失效：例如某过温分类器 $f(x) = \text{sigmoid}\big(10 \cdot (x - 80)\big)$，当温度飙到极危险的 $x = 95\,^\circ\text{C}$ 时，Sigmoid 进入平坦饱和区，导数 $\frac{\partial f}{\partial x} \approx 0$，**输入乘梯度会荒谬地报告“$95\,^\circ\text{C}$ 高温对本次报警贡献为 $0$”**！

Sundararajan 等提出的**积分梯度（IG）**[4] 沿正常基线样本 $x'$ 到当前异常样本 $x$ 的直线路径对偏导数做黎曼积分近似（取 $m = 20\sim 50$ 个插值点）：

$$
\text{IG}_i(x) = (x_i - x'_i) \int_{0}^{1} \frac{\partial f\!\big(x' + \alpha (x - x')\big)}{\partial x_i}\, d\alpha \approx (x_i - x'_i)\, \frac{1}{m} \sum_{k=1}^{m} \frac{\partial f\!\left(x' + \frac{k}{m}(x - x')\right)}{\partial x_i}
$$

积分路径必然扫过 $x = 80\,^\circ\text{C}$ 的陡峭跳变区，把全部梯度增量完整积分进来，严格满足**完备性公理** $\sum_{i=1}^{|F|} \text{IG}_i(x) = f(x) - f(x')$。

- **端侧代价边界**：IG 需要执行 $m$ 次前向+反向传播（通常 $m = 32$）。在带 PyTorch/LibTorch 的边缘 Linux 网关（如 Jetson / 树莓派）上，一次 1D-CNN 反传约 $1.5\text{ ms}$，$m = 32$ 批处理仅需 $15\sim 30\text{ ms}$，完全可行；但在纯推理框架 **TFLite Micro 的裸机 MCU** 上，不仅运行时默认剥离了自动求导算子（Autograd），而且保存反传中间激活图会撑爆 $256\text{ KiB}$ SRAM，此时只能离线导出符号雅可比或改用频段遮挡测试。

| XAI 方法 | 时间复杂度 / 调用次数 | 是否满足局部加和完备性 | MCU ($<512\text{ KB}$ SRAM) 可行性 | 边缘网关 (Linux SoC) 实时性 |
|---|---|---|---|---|
| 精确 Shapley 枚举 | $\mathcal{O}(2^{\lvert F \rvert})$ 次前向 | 是 | 不可行（$\lvert F \rvert \ge 20$ 即卡死） | 不可行 |
| **TreeSHAP**（仅树模型） | $\mathcal{O}(T L D^2)$ 标量运算 | **是（精确）** | **极佳（亚毫秒，零反传）** | **极佳（微秒级）** |
| KernelSHAP / LIME | $N_s = 500\sim 2000$ 次前向 + 矩阵求逆 | KernelSHAP 近似满足 / LIME 否 | 差（耗时数百毫秒至数秒） | 仅适合秒级异步工单解释 |
| `Grad * Input` | $1$ 次前向 + $1$ 次反传 | **否（激活饱和区归零失真！）** | 需手写反传算子且存激活 | 快（毫秒级，但高风险失真） |
| **积分梯度 (IG)** | $m = 20\sim 50$ 次前向+反传 | **是（随 $m$ 收敛）** | 难（SRAM 存不下计算图） | **好（批处理 $15\sim 40\text{ ms}$）** |

---

## 3. LIME 在强非线性传感阈值跳变处的解释欺骗风险

LIME（Local Interpretable Model-agnostic Explanations）[2] 的思路看似通用：在待解释样本 $x$ 周围随机撒 $N_s$ 个高斯微扰点 $z^{(k)} = x + \xi^{(k)}$（$\xi^{(k)} \sim \mathcal{N}(0, \sigma_L^2 I)$），送入黑箱模型拿到预测 $f(z^{(k)})$，然后按距离核权重 $\pi_x(z) = \exp\!\big(-\|x - z\|_2^2 / \nu^2\big)$ 拟合一个稀疏加权线性回归代理模型 $g(z) = w_0 + w^\top z$，直接把斜率 $w_i$ 当作特征重要性汇报给运维人员。

**在连续平滑的图像/文本空间里勉强能用的局部切平面假设，放到充斥着硬物理保护阈值、共振窄带与阶跃开关的工业 IoT 模型上，会产生三种严重的“解释欺骗（Explanation Deception）”**：

1. **亚阈值平台失明（Sub-threshold Plateau Blindness）**
   设锅炉压力联锁模型的真实逻辑包含硬阶跃 $f(x_1, x_2) = \mathbb{I}(x_1 > 85.0\,^\circ\text{C}) \cdot \text{sigmoid}(x_2)$。当前温度已升至危险临界点 $x_1 = 84.7\,^\circ\text{C}$（距跳闸仅差 $0.3\,^\circ\text{C}$）。若 LIME 扰动半径设得偏窄（如归一化标准差对应 $\sigma_L = 0.08\,^\circ\text{C}$），$99.9\%$ 的采样点全部落在 $x_1 < 85.0\,^\circ\text{C}$ 的平坦区内，$f(z)$ 对 $x_1$ 的变化完全为零，LIME 拟合出的斜率 **$w_1 \approx 0$**——告诉操作员“温度对风险毫无影响”。
2. **共振窄带对称抵消与斜率符号反转（Resonance Cancellation & Sign Flip）**
   机械结构共振故障往往表现为带通窗口响应：例如转速落入共振区 $[2950, 3050]\text{ RPM}$ 时振动剧增触发告警 $f(x_1) = \exp\!\big(-((x_1 - 3000)/30)^2\big)$。当主轴恰好卡在最危险的共振峰值中心 $x_1 = 3000\text{ RPM}$ 触发报警（$f = 1.0$）时，LIME 在 $3000\text{ RPM}$ 左右对称采样：往左扰动 $f$ 下降，往右扰动 $f$ 也对称下降！用一条直线去拟合山峰顶点，**最小二乘斜率精确等于 $w_1 \approx 0$**（若当前在 $3005\text{ RPM}$，拟合斜率甚至变成负数 $w_1 < 0$，诱导操作员错误地误判“转速越高越安全”！）。
3. **违反物理耦合定律的分布外（OOD）采样与对抗伪装**
   各通道独立加高斯噪声会造出大量真实世界绝不可能存在的物理状态（如“水泵出口压力 $1.2\text{ MPa}$ 但电机工作电流为 $0\text{ A}$”）。黑箱神经网络在这些从未训练过的 OOD 空白区决策边界是任意乱画的，LIME 采到这些点拟合出的权重反映的是模型在物理禁区里的噪声伪影；Slack 等更在实验上证明 [6]，恶意第三方固件只需配一个 OOD 检测器——在正常流形上按偏见/后门逻辑判决，一旦检测到 LIME 的非物理高斯扰动点就切换回无害特征输出，就能 **100% 欺骗 LIME 和采样版 KernelSHAP 的合规审计**。

```
共振带峰值 x = 3000 RPM 处的 LIME 局部线性拟合欺骗示意:
  f(x)
  1.0 |          *  <-- 当前告警点 (3000 RPM, f=1.0)
      |    ----*---*----  <-- LIME 拟合出的局部水平切线: 斜率 w_1 ≈ 0 !
      |       *     *        (向两侧对称扰动时 f(z) 均下降，正负斜率互相抵消)
  0.0 +---------------------> 转速 x_1 (RPM)
            2950  3000  3050
```

此外，在无 FPU 加速的低端 MCU 上，LIME 每次解释除了要跑 $N_s = 500$ 次模型前向（耗时数百毫秒），还要在片上分配 $(500 \times |F|)$ 浮点矩阵并求解加权正规方程 $(Z^\top \Pi Z + \lambda I)^{-1} Z^\top \Pi y$，无论内存还是延迟都远劣于固有可解释的广义可加模型（GAM / EBM）或决策树 + TreeSHAP。

---

## 4. 可核对代码：精确 Shapley、积分梯度与 LIME 阈值欺骗复现

```python
import itertools
import numpy as np


def exact_shapley_3sensor() -> dict[str, float]:
    """复现 1.2 节三传感器 (V, T, C) 协同故障精确 Shapley 手算算例"""
    v_table = {
        frozenset(): 0.10,
        frozenset(["V"]): 0.30,
        frozenset(["T"]): 0.20,
        frozenset(["C"]): 0.10,
        frozenset(["V", "T"]): 0.80,
        frozenset(["V", "C"]): 0.30,
        frozenset(["T", "C"]): 0.20,
        frozenset(["V", "T", "C"]): 0.86,
    }
    features = ["V", "T", "C"]
    n = len(features)
    fact = np.math.factorial
    phi = {}
    for feat in features:
        others = [f for f in features if f != feat]
        val = 0.0
        for r in range(n):
            for subset in itertools.combinations(others, r):
                s_set = frozenset(subset)
                weight = fact(len(s_set)) * fact(n - len(s_set) - 1) / fact(n)
                val += weight * (v_table[s_set | {feat}] - v_table[s_set])
        phi[feat] = round(val, 4)
    return phi


def demonstrate_lime_resonance_deception(seed: int = 0) -> dict[str, float]:
    """
    复现第 3 节 LIME 在机械共振窄带峰值 (x0 = 3000 RPM) 处的归因归零欺骗，
    并对比积分梯度 (IG, 基线 x' = 2800 RPM 正常怠速) 的真实归因。
    """
    rng = np.random.default_rng(seed)

    # 真实物理告警模型: x1 为转速(3000 RPM 共振峰), x2 为无关背景微弱线性漂移
    def blackbox_alarm(x: np.ndarray) -> np.ndarray:
        resonance = 0.90 * np.exp(-(((x[:, 0] - 3000.0) / 30.0) ** 2))
        minor_drift = 0.05 * ((x[:, 1] - 25.0) / 10.0)
        return np.clip(resonance + minor_drift, 0.0, 1.0)

    x_alarm = np.array([3000.0, 35.0])      # 当前处于共振最高危峰值: f = 0.95
    x_baseline = np.array([2800.0, 25.0])   # 正常工况基线: f = 0.00

    # 1. LIME 局部高斯扰动线性拟合 (500 次采样, 归一化尺度扰动)
    scales = np.array([40.0, 5.0])
    z_norm = rng.normal(0.0, 1.0, size=(1000, 2))
    z_phys = x_alarm + z_norm * scales
    y_perturbed = blackbox_alarm(z_phys)
    weights = np.exp(-np.sum(z_norm ** 2, axis=1) / 1.0)

    # 加权岭回归求解局部线性系数 w
    X_design = np.column_stack([np.ones(len(z_norm)), z_norm])
    W_diag = weights[:, None]
    beta = np.linalg.solve(
        X_design.T @ (W_diag * X_design) + 1e-4 * np.eye(3),
        X_design.T @ (weights * y_perturbed),
    )
    lime_w_rpm, lime_w_temp = float(beta[1]), float(beta[2])

    # 2. 积分梯度 (IG, m=50 步黎曼近似)
    m = 50
    alphas = np.linspace(1.0 / m, 1.0, m)[:, None]
    path_pts = x_baseline + alphas * (x_alarm - x_baseline)
    # 解析梯度 df/dx1, df/dx2
    df_dx1 = 0.90 * np.exp(-(((path_pts[:, 0] - 3000.0) / 30.0) ** 2)) * (
        -2.0 * (path_pts[:, 0] - 3000.0) / (30.0 ** 2)
    )
    df_dx2 = np.full(m, 0.05 / 10.0)
    ig_rpm = float((x_alarm[0] - x_baseline[0]) * np.mean(df_dx1))
    ig_temp = float((x_alarm[1] - x_baseline[1]) * np.mean(df_dx2))

    return {
        "alarm_score": round(float(blackbox_alarm(x_alarm[None, :])[0]), 4),
        "lime_slope_rpm_resonance": round(lime_w_rpm, 4),   # ~0.000! 把最大元凶判为 0!
        "lime_slope_minor_temp": round(lime_w_temp, 4),     # ~0.025 (反而排第一!)
        "ig_attr_rpm_resonance": round(ig_rpm, 4),          # ~0.900 (准确捕获 +0.90 贡献)
        "ig_attr_minor_temp": round(ig_temp, 4),            # ~0.050 (两者之和 = 0.95)
    }


if __name__ == "__main__":
    print("3-Sensor Exact Shapley:", exact_shapley_3sensor())
    print("LIME Deception vs IG:", demonstrate_lime_resonance_deception())
```

---

## 5. 商业落地鸿沟与工程选型准则

1. **事后归因绝不等于可操作的物理处方（Attribution $\neq$ Counterfactual Actionability）**：SHAP 或 IG 告诉运维人员“排气温度特征对本次故障评分贡献了 $+0.48$”，并不意味着拿冰水去浇排气管就能修好机器（排气高温往往只是燃烧室爆震的下游果）。若需要输出面向操作员的调节建议，生成的反事实解释（Counterfactual Explanation）[7] 必须强制加上**物理单调性与执行器可达域约束**（例如不允许输出“把环境气温降低 $15\,^\circ\text{C}$”或“把已磨损轴承运行小时数减少 $500\text{ h}$”这类不可逆的荒谬反事实）。
2. **固有可解释模型优先于“黑箱 + 事后打补丁”**：在传感器通道数 $<100$ 的工业与医疗边缘指标任务上，先测试单调约束梯度提升树（LightGBM + TreeSHAP）或可解释提升机（Explainable Boosting Machine, EBM：$g(\mathbb{E}[y]) = \beta_0 + \sum f_i(x_i) + \sum f_{ij}(x_i, x_j)$）。如果深度黑箱相比树模型只提升了 $0.5\%$ 的离线 AUC，却换来十倍推理开销和不稳定的事后解释，工程上应果断选树模型或 GAM。
3. **长序列原始波形必须先投影到物理有意义的时频基再解释**：直接对 $4096$ 个采样点的原始加速度波形跑点级 IG 或遮挡解释，输出的是“第 $1843$ 个微秒采样点贡献最大”——没有任何机械工程师能读懂单个采样点的意义。必须先按短时傅里叶变换（STFT）包络特征频带（如轴承内圈故障频率 BPFI、外圈 BPFO 及其倍频）或心动周期波形段（P 波、QRS 波群、ST 段）切分语义块，在物理语义单元上计算归因与完备性审计日志。

---

## 参考文献

[1] L. S. Shapley, "A Value for $n$-Person Games," in *Contributions to the Theory of Games, Volume II* (Annals of Mathematics Studies, no. 28), H. W. Kuhn and A. W. Tucker, Eds. Princeton, NJ: Princeton University Press, pp. 307–317, 1953.

[2] M. T. Ribeiro, S. Singh, and C. Guestrin, "'Why Should I Trust You?': Explaining the Predictions of Any Classifier," in *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining (KDD)*, pp. 1135–1144, 2016.

[3] S. M. Lundberg and S.-I. Lee, "A Unified Approach to Interpreting Model Predictions," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, pp. 4765–4774, 2017.

[4] M. Sundararajan, A. Taly, and Q. Yan, "Axiomatic Attribution for Deep Networks," in *Proceedings of the 34th International Conference on Machine Learning (ICML)*, PMLR, vol. 70, pp. 3319–3328, 2017.

[5] S. M. Lundberg, G. Erion, H. Chen, A. DeGrave, J. M. Prutkin, B. Nair, R. Katz, J. Himmelfarb, N. Bansal, and S.-I. Lee, "From Local Explanations to Global Understanding with Explainable AI for Trees," *Nature Machine Intelligence*, vol. 2, no. 1, pp. 56–67, 2020.

[6] D. Slack, S. Hilgard, E. Jia, S. Singh, and H. Lakkaraju, "Fooling LIME and SHAP: Adversarial Attacks on Post Hoc Explanation Methods," in *Proceedings of the AAAI/ACM Conference on AI, Ethics, and Society (AIES)*, pp. 180–186, 2020.

[7] R. K. Mothilal, A. Sharma, and C. Tan, "Explaining Machine Learning Classifiers through Diverse Counterfactual Explanations," in *Proceedings of the Conference on Fairness, Accountability, and Transparency (FAT\*)*, pp. 607–617, 2020.

[8] European Union, "Regulation (EU) 2024/1689 of the European Parliament and of the Council Laying Down Harmonised Rules on Artificial Intelligence (Artificial Intelligence Act)," *Official Journal of the European Union*, L 2024/1689, Jul. 2024.
