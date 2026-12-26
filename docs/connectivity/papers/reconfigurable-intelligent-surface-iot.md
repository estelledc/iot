---
schema_version: '1.0'
id: reconfigurable-intelligent-surface-iot
title: 可重构智能表面RIS辅助IoT通信
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - radio-propagation-model-iot
  - fading-multipath-iot-channel
tags:
  - RIS
  - 可重构智能表面
  - 波束成形
  - 覆盖增强
  - 6G
  - NLOS
  - 超表面
---
# 可重构智能表面RIS辅助IoT通信

在地下综合管廊、重型金属冲压车间与多层钢筋混凝土冷库中，蜂窝基站或园区网关到传感器的视距（LOS）路径常被厚重金属结构体完全截断，产生 $25\sim 45\text{ dB}$ 的深阴影盲区（传播损耗机理参见 [物联网无线电传播模型](radio-propagation-model-iot.md)）。传统补盲手段是增设全功能微基站或有源射频中继器，但每台有源节点都需要铺设市电、配置高功耗混频/功放链路并承受转发处理时延。

可重构智能表面（Reconfigurable Intelligent Surface, RIS，亦称智能反射面 IRS）提供了一条无源电磁调控路径：在一块轻薄平面介质板上排布 $N$ 个亚波长金属谐振贴片，每个贴片集成一颗低功耗 PIN 二极管或变容二极管。RIS **不搭载任何射频本振、模数转换器或功率放大器**，仅靠现场可编程门阵列（FPGA）或微控制器（MCU）改变各单元的偏置电压，动态调整每个散射单元的反射相移 $\theta_n \in [0, 2\pi)$，将原本向四面八方弥散损耗的电磁波在目标 IoT 终端处同相相干叠加，在不注入任何热噪声的前提下重构出一条虚拟视距链路 [1, 2]。

---

## 1. 无源相移矩阵与乘性路径损耗物理模型

考虑单天线基站（TX）、拥有 $N$ 个无源反射单元的平面 RIS 与单天线盲区物联网传感器（RX）组成的下行链路（根据信道互易性，同频 TDD 上行链路完全对称）：

```text
 [基站 TX] ═══════ 直达链路 h_d ≈ 0 (被金属机组/承重墙完全阻断) ═══════► [盲区 IoT 节点 RX]
     │                                                                       ▲
     │ 入射信道向量 h_1 ∈ C^(N×1)                                              │ 反射信道向量 h_2^T ∈ C^(1×N)
     │ (距离 d1, 各单元相位 -φ_{1,n})                                         │ (距离 d2, 各单元相位 -φ_{2,n})
     ▼                                                                       │
 ┌───────────────────────────────────────────────────────────────────────────┴───┐
 │  [RIS 超表面阵列：N = N_x × N_y 个亚波长贴片单元，间距 λ/2]                      │
 │  对角反射相移矩阵 Θ = diag(β·exp(jθ_1), β·exp(jθ_2), ..., β·exp(jθ_N))         │
 └───────────────────────────────────────▲───────────────────────────────────────┘
                                         │ 1-bit / 2-bit 偏置码本字
                              [RIS 控制器 (MCU/FPGA) ◄── 低速控制链路 ── 基站]
```

### 1.1 $N$ 单元相干叠加与 $\propto N^2 / (d_1^2 d_2^2)$ 功率定律

设发射信号为 $x$（平均功率 $\mathbb{E}[|x|^2] = P_{\text{TX}}$），直达视距路径被金属障碍完全遮挡（$h_d = 0$，多径衰落背景参见 [物联网多径衰落信道](fading-multipath-iot-channel.md)）。基站到 RIS 的基带等效信道向量为 $\mathbf{h}_1 = \big[h_{1,1}, \dots, h_{1,N}\big]^T \in \mathbb{C}^{N \times 1}$，RIS 到传感器的信道向量为 $\mathbf{h}_2 = \big[h_{2,1}, \dots, h_{2,N}\big]^T \in \mathbb{C}^{N \times 1}$。

RIS 的电磁响应由 $N \times N$ 对角复反射矩阵 $\mathbf{\Theta}$ 描述（无源阵列无跨单元耦合放大，非对角元全为零）[1]：

$$\mathbf{\Theta} = \operatorname{diag}\left(\beta_1 e^{j\theta_1},\, \beta_2 e^{j\theta_2},\, \dots,\, \beta_N e^{j\theta_N}\right)$$

其中 $\beta_n \in (0, 1]$ 为第 $n$ 个单元的幅度反射效率（受介质损耗与欧姆电阻限制，典型 $\beta \approx 0.85\sim 0.92$），$\theta_n \in [0, 2\pi)$ 为可控反射相移。传感器接收到的基带信号 $y$ 为：

$$y = \mathbf{h}_2^T \mathbf{\Theta} \mathbf{h}_1 \, x + z = \left( \sum_{n=1}^{N} |h_{2,n}|\,|h_{1,n}|\,\beta_n \, e^{j\left(\theta_n - \phi_{1,n} - \phi_{2,n}\right)} \right) x + z$$

式中 $-\phi_{1,n}$ 与 $-\phi_{2,n}$ 分别为第 $n$ 条级联路径在第一段（TX $\to$ 单元 $n$）与第二段（单元 $n$ $\to$ RX）累积的传输滞后相位，$z \sim \mathcal{CN}(0, \sigma_z^2)$ 为终端本地接收机热噪声（**RIS 自身不产生额外加性放大噪声**）。

当控制器将每个单元的反射相移精确补偿至级联相位反相（相干波束对齐条件）：

$$\theta_n^{\star} = \left(\phi_{1,n} + \phi_{2,n}\right) \bmod 2\pi$$

所有 $N$ 个复数项的相位全部归零并沿正实轴直接代数相加。在远场视距分段假设下（即 TX 到 RIS 距离 $d_1$、RIS 到 RX 距离 $d_2$ 均处于瑞利远场区），设单个亚波长单元的有效方向性增益为 $G_e$（有效截获面积 $A_e = \frac{\lambda^2}{4\pi} G_e$），基站与终端天线增益分别为 $G_{\text{TX}}, G_{\text{RX}}$，令 $\beta_n = \beta$，则单条级联子径的幅度乘积为 $|h_{2,n}|\,|h_{1,n}| = \frac{\sqrt{G_{\text{TX}} G_{\text{RX}}}\, G_e \lambda^2}{(4\pi)^2 \, d_1 d_2}$。将 $N$ 项同相求和并平方后，终端接收信号功率 $P_{\text{RX}}$ 严格遵循如下比例定律 [1, 3]：

$$P_{\text{RX}}(d_1, d_2) = P_{\text{TX}} \, G_{\text{TX}} \, G_{\text{RX}} \cdot \frac{N^2 \, \beta^2 \, G_e^2 \, \lambda^4}{(4\pi)^4 \, d_1^2 \, d_2^2} \cdot \eta_{\text{quant}}(b)$$

公式清晰揭示了 RIS 物理层最核心的两组对抗关系：
1. **分子 $N^2$（渐近平方阵列增益）**：第一个 $N$ 来自 $N$ 块单元拼接出 $N$ 倍物理截获面积，从空中兜住了 $N$ 倍入射电磁功率；第二个 $N$ 来自 $N$ 个次级辐射源在目标方向上的相干波束赋形增益（需注意：当 $d_1$ 或 $d_2$ 极小进入极近场导致面板立体角趋于饱和时，增益会平滑收敛，绝不会违背能量守恒使 $P_{\text{RX}} > P_{\text{TX}}$）[3]；
2. **分母 $d_1^2 d_2^2$（乘性路径损耗）**：电磁波在 RIS 处未被有源重塑放大，两段空间距离的自由空间衰减不是相加而是**相乘**；
3. **离散相位量化因子 $\eta_{\text{quant}}(b)$**：工程硬件为控成本常采用 $b$-bit PIN 二极管离散移相（如 $b=1$ 仅提供 $\{0, \pi\}$ 两态；$b=2$ 提供 $\{0, \pi/2, \pi, 3\pi/2\}$ 四态）。残余相位误差在 $[-\pi/2^b, \pi/2^b]$ 均匀分布，导致相干合成功率打折：

    $$\eta_{\text{quant}}(b) = \left(\frac{\sin(\pi / 2^b)}{\pi / 2^b}\right)^2 = \begin{cases} (2/\pi)^2 \approx 0.405 \;\; (\mathbf{-3.92\text{ dB}}), & b = 1\text{ bit} \\ (2\sqrt{2}/\pi)^2 \approx 0.811 \;\; (\mathbf{-0.91\text{ dB}}), & b = 2\text{ bits} \end{cases}$$

    可见 2-bit 量化已逼近连续相移理论极限（仅差不到 $1\text{ dB}$），继续堆叠高比特变容管性价比极低。

---

## 2. 手算算例：为什么 RIS 放链路中间必死，紧贴终端才能活？

许多初次接触 RIS 的工程师误把 RIS 当作传统有源中继器，习惯将其挂在基站与盲区传感器的**正中间**。下面用真实物理参数手算证明：**把 RIS 放在链路中点恰恰踩中了乘性路径损耗的最深死谷** [1, 3]。

### 2.1 工业车间补盲参数设定

- **几何与频段**：车间 5G 专网微站到冲压机床背后盲区 RedCap 传感器总折线距离恒为 $D = d_1 + d_2 = 100\text{ m}$；工作载频 $f_c = 3.5\text{ GHz}$（波长 $\lambda = 0.0857\text{ m}$，$1\text{ m}$ 自由空间基准损耗 $\text{FSPL}(1\text{ m}) = 20\log_{10}(4\pi / 0.0857) = \mathbf{43.33\text{ dB}}$）。
- **收发机指标**：微站发射功率 $P_{\text{TX}} = +20\text{ dBm}$，定向扇区天线增益 $G_{\text{TX}} = +6\text{ dBi}$；传感器全向天线 $G_{\text{RX}} = 0\text{ dBi}$，$20\text{ MHz}$ 带宽下维持 16-QAM 稳定上报所需的最低接收功率门限（含 $8\text{ dB}$ 车间快衰落裕量）为 $P_{\text{req}} = \mathbf{-78.0\text{ dBm}}$。
- **RIS 面板参数**：选用一块紧凑型 $10 \times 10$ 共 **$N = 100$ 单元**的 1-bit PIN 二极管超表面（$\lambda/2$ 单元间距，面板边长仅 $42.9\text{ cm} \times 42.9\text{ cm}$）；单贴片方向性增益 $G_e = +3\text{ dBi}$，介质反射幅度损耗 $\beta^2 = -1.0\text{ dB}$，1-bit 相位量化损耗 $-3.92\text{ dB}$。

### 2.2 逐步核算三种悬挂位置的接收功率

先提取与位置无关的常数功率预算项：
- $N = 100$ 块单元提供的净无源反射增益总和为：

    $$G_{\text{RIS}} = 20\log_{10}(100) + 2 G_e(\text{dB}) + 10\log_{10}(\beta^2) + 10\log_{10}(\eta_{\text{quant}}) = 40.0 + 6.0 - 1.0 - 3.92 = \mathbf{+41.08\text{ dB}}$$

- 代入双段自由空间路径损耗 $\text{FSPL}(d_1) + \text{FSPL}(d_2) = 86.66 + 20\log_{10}(d_1 \cdot d_2)$，任意选址 $(d_1, d_2)$ 下的终端接收功率为：

    $$P_{\text{RX}}(\text{dBm}) = \underbrace{20.0 + 6.0 + 0}_{26.0\text{ dBm}} + 41.08 - 86.66 - 20\log_{10}(d_1 \cdot d_2) = \mathbf{-19.58 - 20\log_{10}(d_1 \cdot d_2)}$$

现在在总跨度 $d_1 + d_2 = 100\text{ m}$ 约束下，对比三种部署方案：

| RIS 悬挂选址方案 | 分段距离 $(d_1, d_2)$ | 距离乘积 $d_1 \cdot d_2$ | 乘性距离损耗 $20\log_{10}(d_1 d_2)$ | 终端接收功率 $P_{\text{RX}}$ | 对比解调门限 ($-78\text{ dBm}$) 结论 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **A. 链路正中点（错误直觉）** | $d_1 = 50\text{ m},\; d_2 = 50\text{ m}$ | $2500\text{ m}^2$ | **$67.96\text{ dB}$** | **$-87.54\text{ dBm}$** | **断连失效**（亏缺 $9.54\text{ dB}$） |
| **B. 偏向传感器 10 m 处** | $d_1 = 90\text{ m},\; d_2 = 10\text{ m}$ | $900\text{ m}^2$ | $59.08\text{ dB}$ | $-78.66\text{ dBm}$ | 处于临界丢包边缘 |
| **C. 紧贴机床拐角上方 2 m** | $d_1 = 98\text{ m},\; d_2 = 2\text{ m}$ | **$196\text{ m}^2$** | **$45.85\text{ dB}$** | **$-65.43\text{ dBm}$** | **稳定连通**（净赚 $+12.57\text{ dB}$ 裕量！） |
| **D. 紧贴基站侧 2 m（对称点）** | $d_1 = 2\text{ m},\; d_2 = 98\text{ m}$ | **$196\text{ m}^2$** | **$45.85\text{ dB}$** | **$-65.43\text{ dBm}$** | **稳定连通**（等效于无源扩束天线） |

**物理规律总结**：在固定跨度 $d_1 + d_2 = D$ 下，函数 $f(d_1) = d_1(D - d_1)$ 是一条开口向下的抛物线——**正中心 $d_1 = d_2 = D/2$ 恰恰是乘积最大、接收信号最弱的全局最差位置**！把同一块 $100$ 单元 RIS 从过道中点（$50\text{ m}$）挪到机床旁拐角立柱（距传感器 $2\text{ m}$），硬件不花一分钱，接收功率直接暴涨 $20\log_{10}(2500 / 196) = \mathbf{+22.11\text{ dB}}$（**能量增强 $163$ 倍**）。这与解码转发（Decode-and-Forward）有源中继“放中点容量最大”的工程常识恰好完全相反 [1, 3]。

---

## 3. 失效边界与工程代价

### 3.1 无源引发的信道估计维度灾难（导频耗电陷阱）

因为 RIS 板上没有模数转换器与混频接收链路，它自己根本测不出 $\mathbf{h}_1$ 和 $\mathbf{h}_2$，只能由传感器发导频（或测下行导频），在基站端联合辨识 $N$ 维级联乘积信道 $\operatorname{diag}(\mathbf{h}_2) \mathbf{h}_1$。根据线性最小二乘可辨识性条件，在无稀疏先验时，每轮信道更新至少需要经历 **$N$ 个正交导频时隙**（$N=256$ 时若每时隙 $0.5\text{ ms}$，光扫完一轮导频就要耗费 **$128\text{ ms}$**！）[2, 3]。对于原本唤醒 $2\text{ ms}$ 发完数据就去睡的电池传感器，陪着 RIS 扫 $128\text{ ms}$ 导频会让电池寿命缩短几十倍。
- **工程妥协**：物联网场景严禁逐单元逐帧盲做级联 CSI 估计，必须将相邻 $4 \times 4$ 个贴片捆绑为同一子块（Sub-surface Grouping，把自由度从 $256$ 压到 $16$），并基于车间固定工位几何坐标预置 $8\sim 16$ 组静态空间指向波束码本（Hierarchical Beam Codebook），仅在设备移位丢包时才触发粗—细两级码本扫描。

### 3.2 近场球面波失配与宽带斜视（Beam Squint）

当 RIS 紧贴终端或基站部署（如前例 $d_2 = 2\text{ m}$），若为了追求更大增益将阵列扩大到 $32 \times 32$（孔径对角线 $D_{\text{array}} = \sqrt{2} \times 16\lambda \approx 1.94\text{ m}$），其夫琅禾费远场瑞利距离为：

$$d_{\text{Rayleigh}} = \frac{2 D_{\text{array}}^2}{\lambda} = \frac{2 \times 1.94^2}{0.0857} \approx \mathbf{87.8\text{ m}}$$

此时 $d_2 = 2\text{ m} \ll d_{\text{Rayleigh}}$，电磁波前呈现显著的**近场球面波曲率**：若控制器仍套用远场平面波线性相位梯度码本，面板边缘单元与中心单元的光程差可超数个波长，相干增益直接坍塌。大孔径近站/近终端部署必须改用三维球面聚焦码本（同时绑定角度与距离 $(r, \theta, \varphi)$）。此外，PIN 二极管在宽带信号下仅提供固定相移而非真实时间延迟（True-Time-Delay），带宽超过载频 $5\%$ 时边缘子载波聚焦点会发生空间偏移。

### 3.3 控制背板静态功耗并非“真零功耗”

“无源反射”仅指不放大射频信号，不代表控制电路不耗电。一颗高频 PIN 二极管在正向导通态（ON 态）通常需要 $2\sim 5\text{ mA}$ 偏置电流（压降约 $0.9\text{ V}$，单管静态功耗 $2\sim 4.5\text{ mW}$）[4]。一块 $32 \times 32 = 1024$ 单元的 1-bit RIS 在随机码本下平均有一半（512 颗）二极管处于导通态，仅偏置电流就持续消耗 $1.0\sim 2.3\text{ W}$，外加 FPGA 控制板与无线同步模组（约 $1.5\sim 3\text{ W}$），整板功耗达 **$2.5\sim 5\text{ W}$**——虽然远低于 $40\text{ W}$ 级有源微基站，但仍需拉低压直流供电或配较大面积工业光伏板，在评估免布线成本时绝不可忽略（若改用反向偏置变容二极管或磁保持/MEMS 锁存开关，方可将维持态射频阵列偏置电流压至毫瓦以下）。

---

## 参考文献

1. Q. Wu and R. Zhang, "Intelligent Reflecting Surface Enhanced Wireless Network via Joint Active and Passive Beamforming," *IEEE Transactions on Wireless Communications*, vol. 18, no. 11, pp. 5394–5409, Nov. 2019.
2. E. Basar, M. Di Renzo, J. De Rosny, M. Debbah, M.-S. Alouini, and R. Zhang, "Wireless Communications Through Reconfigurable Intelligent Surfaces," *IEEE Access*, vol. 7, pp. 116753–116773, Aug. 2019.
3. E. Björnson, Ö. Özdogan, and E. G. Larsson, "Reconfigurable Intelligent Surfaces: Three Myths and Two Critical Questions," *IEEE Communications Magazine*, vol. 58, no. 12, pp. 90–96, Dec. 2020.
4. W. Tang, M. Z. Chen, X. Chen, J. Y. Dai, Y. Han, M. Di Renzo, Y. Zeng, S. Jin, Q. Cheng, and T. J. Cui, "Wireless Communications with Reconfigurable Intelligent Surface: Path Loss Modeling and Experimental Measurement," *IEEE Transactions on Wireless Communications*, vol. 20, no. 1, pp. 421–439, Jan. 2021.
5. Q. Wu, S. Zhang, B. Zheng, C. You, and R. Zhang, "Intelligent Reflecting Surface-Aided Wireless Communications: A Tutorial," *IEEE Transactions on Communications*, vol. 69, no. 5, pp. 3313–3351, May 2021.
