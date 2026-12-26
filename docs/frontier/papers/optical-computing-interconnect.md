---
schema_version: '1.0'
id: optical-computing-interconnect
title: 光计算与光互连：用光速重塑计算架构
layer: 8
content_type: technical_analysis
difficulty: intermediate
reading_time: 25
prerequisites:
  - optical-sensors-iot
  - optical-wireless-communication-iot
  - neuromorphic-sensing
tags:
- 光计算
- 硅光子学
- 光互连
- CPO
- 光神经网络
- MZI
- WDM
- IoT边缘
---
# 光计算与光互连：用光速重塑计算架构

当算力芯片之间的数据通道速率迈向单通道 $112\sim 224\text{ Gbps}$（PAM4 调制，奈奎斯特基频高达 $28\sim 56\text{ GHz}$）时，传统 PCB 铜走线直接撞上了麦克斯韦电磁损耗墙：高频交流电被迫挤在铜导体表面极薄的一层内流动——**趋肤效应（Skin Effect）**使趋肤深度 $\delta_s = \sqrt{\frac{\rho}{\pi f \mu_0}}$ 在 $56\text{ GHz}$ 下缩减至仅 **$0.28\,\mu\text{m}$**（导体电阻损耗随 $\sqrt{f}$ 增长），叠加板材介质极化损耗（随 $f$ 线性增长），电信号在环氧板材上仅仅走过 $20\sim 30\text{ cm}$ 就会衰减超过 $30\sim 40\text{ dB}$。为了从严重畸变的眼图中把比特救回来，高速电接口（SerDes）与重定时器 DSP 必须消耗 **$15\sim 25\text{ pJ/bit}$** 的高昂能耗。

硅光子学（Silicon Photonics）从两条路径切入这一瓶颈：在**数据搬运侧**，共封装光学（Co-Packaged Optics, CPO）把硅光引擎直接贴装到交换芯片/算力芯片毫米级近旁，把跨机柜互连能效压到 **$3.5\sim 5\text{ pJ/bit}$**；在**线性代数侧**，马赫-曾德尔干涉仪（MZI）网格利用相干光波干涉在皮秒级传播光程内无焦耳热地完成矩阵-向量乘法 [1]。但必须看清工程全貌：**光电/电光转换（高速 DAC/ADC）吞噬了光计算芯片 $80\%$ 以上的系统总功耗，加上缺乏实用化的全光非线性激活函数与片上光随机存储器（光 SRAM）**，决定了通用光计算加速器在可预见的周期内只能驻留在云与大型边缘机房，绝不可能塞进毫瓦至瓦级的端侧 IoT 终端。

---

## 1. 马赫-曾德尔干涉仪（MZI）光程相位调制与酉矩阵 $U \in U(N)$ 分解

### 1.1 单个 $2 \times 2$ MZI 的波导干涉传递矩阵

相干硅光线性计算的基本积木是 $2 \times 2$ 马赫-曾德尔干涉仪（Mach-Zehnder Interferometer, MZI）[1, 2]。它由两个分光比为 $50:50$ 的定向耦合器（Directional Coupler，理想传输矩阵 $T_{\text{BS}} = \frac{1}{\sqrt{2}}\begin{bmatrix} 1 & i \\ i & 1 \end{bmatrix}$）、一段位于双臂之间的内部差分相移器 $\theta \in [0, \pi]$ 以及输入端的外部相移器 $\phi \in [0, 2\pi)$ 串联而成：

```
输入光场 E_in,1 ──[ 外相移 phi ]──╲ ╱──[ 内相移 theta ]──╲ ╱── 输出光场 E_out,1
                                   X                     X
输入光场 E_in,2 ─────────────────╱ ╲───────────────────╱ ╲── 输出光场 E_out,2
                              50:50 分束器          50:50 合束器
```

相移器的物理机制是改变长度 $L_{\text{ps}}$ 波导的有效折射率 $\Delta n_{\text{eff}}$（硅的热光系数 $\frac{dn}{dT} \approx 1.86 \times 10^{-4}\,\text{K}^{-1}$，通过微型金属加热电阻控温；或利用硅 PN 结载流子色散电光效应），从而在工作波长 $\lambda$（通信 C 波段常取 $\lambda = 1550\text{ nm}$）上引入受控光程相位差：

$$
\Delta\varphi = \frac{2\pi}{\lambda}\, \Delta n_{\text{eff}}\, L_{\text{ps}}
$$

将四段光路矩阵顺序相乘，得到单个 MZI 对双路复振幅光场向量 $E_{\text{in}} = [E_{\text{in},1}, E_{\text{in},2}]^\top \in \mathbb{C}^2$ 的精确 $2 \times 2$ 酉变换矩阵 $T_{\text{MZI}}(\theta, \phi) \in U(2)$ [1, 2]：

$$
\begin{aligned}
T_{\text{MZI}}(\theta, \phi) &= \frac{1}{\sqrt{2}}\begin{bmatrix} 1 & i \\ i & 1 \end{bmatrix} \begin{bmatrix} e^{i\theta} & 0 \\ 0 & 1 \end{bmatrix} \frac{1}{\sqrt{2}}\begin{bmatrix} 1 & i \\ i & 1 \end{bmatrix} \begin{bmatrix} e^{i\phi} & 0 \\ 0 & 1 \end{bmatrix} \\
&= i e^{i\theta / 2} \begin{bmatrix} e^{i\phi}\sin(\theta / 2) & \cos(\theta / 2) \\ e^{i\phi}\cos(\theta / 2) & -\sin(\theta / 2) \end{bmatrix}
\end{aligned}
$$

每一项的物理动作一目了然：调节内部相位 $\theta$ 从 $0$ 变到 $\pi$，上臂输出光功率占比 $\sin^2(\theta/2)$ 就从 $0$（全交叉 Cross 态）连续平滑地变为 $1$（直通 Bar 态），实现任意连续权重分光；外部相位 $\phi$ 则精确控制两路光波的复数相对相位（对应正负号与复平面旋转）。

### 1.2 Clements 网格实现任意矩阵乘法 $W = U \Sigma V^\dagger$

神经网络全连接层或卷积展开后的权重矩阵 $W \in \mathbb{R}^{M \times N}$ 并非酉矩阵（不保持能量守恒）。Shen 等 [1] 利用奇异值分解（SVD）将任意实/复权重矩阵拆成三段光路级联：

$$
W = U\, \Sigma\, V^\dagger
$$

- **$V^\dagger \in U(N)$ 与 $U \in U(M)$**：根据 Clements 等提出的对称矩形干涉仪网格分解定理 [2]，任意 $N \times N$ 酉矩阵都可以精确分解为 **$\frac{N(N - 1)}{2}$ 个 $2 \times 2$ MZI** 排成的深度为 $N$ 的交错矩形网格（相比早期三角形 Reck 网格，Clements 矩形网格每条光路穿过的耦合器层数完全相等，大幅减轻了由波导插入损耗不均引起的矩阵失真）；
- **$\Sigma = \text{diag}(\sigma_1, \dots, \sigma_{\min(M,N)})$**：奇异值对角阵只需 $N$ 路独立可变光衰减器（VOA）或半导体光放大器（SOA）按比例缩放各通道振幅即可实现。

**光速传播延迟手算**：在硅绝缘体（SOI）条形波导中，群折射率约为 $n_g \approx 4.0$，单个热光 MZI 单元长约 $300\,\mu\text{m}$。对于一个 $64 \times 64$ 规模的酉矩阵网格（光路深度 $64$ 级，物理总长 $L_{\text{mesh}} \approx 64 \times 300\,\mu\text{m} = 1.92\text{ cm}$），输入调制光波穿过整个网格完成 $64 \times 64 = 4,096$ 次复数乘加（折合 $16,384$ 次实数乘加）所需的纯光学飞行时间仅为：

$$
t_{\text{flight}} = \frac{n_g \cdot L_{\text{mesh}}}{c} = \frac{4.0 \times 0.0192\text{ m}}{3.0 \times 10^8\text{ m/s}} = \mathbf{2.56 \times 10^{-10}\text{ s}} = \mathbf{256\text{ ps}}
$$

且如果在一根波导中同时注入波分复用（WDM）的 $16$ 个不同激光波长 $\lambda_1, \dots, \lambda_{16}$（如利用微环光频梳与相变材料 $\text{Ge}_2\text{Sb}_2\text{Te}_5$ 存内光子张量核 [4]），同一套物理权重网格可同时并行处理 $16$ 组输入特征向量而互不串扰。

---

## 2. 硅光互连（CPO）对比铜缆 SerDes 的 $\text{pJ/bit}$ 能效账本

相比尚在攻克精度的光计算，**硅光互连（Optical Interconnect）**已经在 AI 智算中心与核心边缘机房大规模落地。原因直接写在跨芯片数据传输的 $\text{pJ/bit}$ 能量账本里：

| 互连架构 | 传输介质与电走线长度 | 单通道速率与无中继距离 | 端到端链路能效 ($\text{pJ/bit}$) | $51.2\text{ Tbps}$ 交换芯片仅 I/O 功耗 | 核心物理瓶颈 |
|---|---|---|---|---|---|
| **无源直连铜缆 (DAC)** | 屏蔽双轴铜缆 ($<1.5\sim 2\text{ m}$) | $112/224\text{G}$ PAM4，极短距 | $6\sim 10\text{ pJ/bit}$ (纯芯片侧 SerDes) | $310\sim 510\text{ W}$ | $>2\text{ m}$ 趋肤与介质损耗淹没信号，线束粗重堵死风道 |
| **传统前面板可插拔光模块 (OSFP)** | 交换 ASIC $\xrightarrow{25\text{ cm PCB}}$ 前面板 DSP 重定时器 $\to$ 光模块 | $800\text{G} / 1.6\text{T}$，光纤达 $500\text{ m}\sim 10\text{ km}$ | **$16\sim 22\text{ pJ/bit}$** | **$820\sim 1,126\text{ W}$（占整机功耗近半！）** | $25\text{ cm}$ PCB 走线迫使芯片侧与光模块内置两级高耗电 DSP SerDes |
| **共封装光学 (CPO 硅光引擎)** [5] | ASIC 与硅光微环/MZM 芯粒同基板直连 (**电走线 $<1.5\text{ cm}$**) | 多波长 WDM 光纤直出，达百米至千米 | **$3.5\sim 5.0\text{ pJ/bit}$**（微环二代目标 $1.5\text{ pJ/bit}$） | **$180\sim 256\text{ W}$（直省 $>700\text{ W}$）** | 外置连续波激光源（ELS）耦合与共封装良率/返修难 |

**物理本质**：光子在二氧化硅单模光纤（$1550\text{ nm}$ 损耗仅 $0.2\text{ dB/km}$）中传输几乎不随调制带宽升高而增加损耗，不存在铜线的趋肤效应与电磁串扰。CPO 把电走线缩短到厘米以内后，直接砍掉了最耗电的长距均衡 DSP 与重定时器（Retimer），只用极简短距裸芯片互连（XSR/USR SerDes）直接驱动硅光微环调制器 [5]。

---

## 3. 为什么光计算短期内绝无可能下沉到端侧 IoT 终端？（三大物理死穴）

许多商业宣传把“光穿过波导不发热”包装成“能效高达百 TOPS/W 甚至 fJ/MAC，即将装进智能摄像头和无人机”。只要把**外围光电接口与存储全系统边界**画全，就会立刻看到阻止光计算进入低功耗端侧 IoT 的三堵硬墙：

### 3.1 死穴一：光电/电光转换（高速 DAC + 驱动 + TIA + ADC）吃掉 $>85\%$ 动态功耗！

传感器、内存与网络协议全是数字电信号。为了喂给光矩阵乘一次输入并读出结果，每个周期都必须走完 **数字电信号 $\xrightarrow{\text{DAC + 调制器驱动}}$ 光场 $\xrightarrow{\text{MZI 网格}}$ 光电流 $\xrightarrow{\text{跨阻放大器 TIA + ADC}}$ 数字电信号** 的完整 O-E-O 转换链！

让我们为一颗运行在采样率 $f_s = 10\text{ GS/s}$ 的 **$64 \times 64$ 硅光张量核**算一笔不掺水的全系统功耗与有效精度账：

1. **输入电转光（64 路 $8\text{-bit}$ $10\text{ GS/s}$ DAC + 调制器高频摆幅驱动器）**：每通道约耗电 $25\sim 40\text{ mW}$，$64$ 通道合计 **$1.60\sim 2.56\text{ W}$**；
2. **输出光转电（64 路光电二极管 + 低噪宽带 TIA + $8\text{-bit}$ $10\text{ GS/s}$ ADC）**：高速 ADC 受热噪声与比较器功耗制约（Walden 品质因数约 $30\sim 60\text{ fJ/conversion-step}$），连同高增益 TIA 每通道约耗电 $30\sim 55\text{ mW}$，$64$ 通道合计 **$1.92\sim 3.52\text{ W}$**；
3. **外置激光源与热光相位保持功耗**：考虑激光器电光墙插效率（Wall-Plug Efficiency 仅 $15\%\sim 25\%$）及芯片耦合/波导分光损耗（约 $10\sim 12\text{ dB}$），稳频连续激光源耗电约 **$0.3\sim 0.6\text{ W}$**；**更致命的是热光相移器静态功耗**：$64 \times 64$ 双酉矩阵共含 $2 \times \frac{64 \times 63}{2} = 4,032$ 个 MZI（多达 $8,064$ 个相移电阻），传统硅热光加热器维持一个 $\pi$ 相移需持续通电 $10\sim 15\text{ mW}$——若不改用非易失相变材料（PCM）[4] 或微机电（MEMS）结构，**仅维持权重不掉就要白烧 $40\sim 80\text{ W}$ 加热功率**！
4. **有效位数（ENOB）被散粒噪声锁死在 $4\sim 6\text{ bits}$**：光电探测器光电流 $I_{\text{pd}}$ 存在量子散粒噪声 $\sigma_{\text{shot}} = \sqrt{2 q I_{\text{pd}} B}$（$q$ 为电子电荷，$B = 5\text{ GHz}$ 为带宽）。当单通道到达探测器的光功率仅 $50\,\mu\text{W}$（响应度 $1\text{ A/W} \implies I_{\text{pd}} = 50\,\mu\text{A}$）时，仅散粒噪声加 TIA 热噪声就把信噪比限制在 $\sim 32\text{ dB}$，**等效计算精度仅剩 $\text{ENOB} \approx 5\text{ bits}$**；若想把精度提上 $2\text{ bits}$（信噪比 $+12\text{ dB}$），激光功率必须暴涨 $16$ 倍！

**结论**：小规模矩阵（如 $N \le 64$）下，$O(N)$ 的 DAC/ADC 转换功耗（$3.5\sim 6.0\text{ W}$）完全碾压了光域省下的计算能耗，单颗 $5\text{ nm}$ 纯电子 CMOS NPU 在 $2\text{ W}$ 功耗下跑精确 INT8 乘加无论面积（单个硅光 MZI 面积 $300\,\mu\text{m} \times 50\,\mu\text{m}$ 比单个晶体管大 **$10^6$ 倍**！）还是能效都全面胜出；只有当矩阵单次复用维度极大（$N \ge 256$）且在数据中心满负荷批处理时，每次 DAC/ADC 转换分摊到 $N$ 次乘加上的能量才显现收益。

### 3.2 死穴二：缺乏低功耗全光非线性激活函数与片上光缓存（无光 SRAM）

1. **光子互不作用导致全光 ReLU / Softmax 极难**：光子是玻色子，在常规低功率硅波导中两束光交叉穿过根本不发生非线性相互作用。要在纯光域触发光学克尔非线性或饱和吸收，需要极高的局部光强；因此当前实用光神经网络每算完一层线性矩阵乘，**都必须经 ADC 变回数字电信号，在 CMOS 电路里算完 ReLU / LayerNorm / Softmax，再经 DAC 重新调制成光进下一层**——层层 O-E-O 转换把光速延迟优势彻底拖回电子时钟周期。
2. **光停不下来，没有“光 SRAM”存 KV-Cache**：光在硅波导里每纳秒狂奔 $7.5\text{ cm}$，无法像电荷锁在 CMOS 6T-SRAM 双稳态触发器里那样零移动原地驻留。大语言模型推理所需的数 GB KV-Cache 和残差连接中间特征图，100% 仍得存回电子 DRAM / SRAM 中。
3. **热漂移噩梦**：硅的折射率对温度极度敏感（$\frac{dn}{dT} = 1.86 \times 10^{-4}\,\text{K}^{-1}$），对一段 $300\,\mu\text{m}$ 相移臂，环境温度仅仅波动 **$\Delta T = 2\,\text{K}$**，光程相位就会漂移 $\Delta\varphi = \frac{2\pi}{1.55\,\mu\text{m}} \times 1.86\times 10^{-4} \times 2 \times 300\,\mu\text{m} \approx \mathbf{0.45\text{ rad}}$（超过 $25^\circ$ 相位误差），64 级级联后输出矩阵面目全非！在 $-40\,^\circ\text{C}\sim +85\,^\circ\text{C}$ 剧烈温变的户外车载/工业 IoT 现场维持恒温闭环（TEC 半导体制冷器动辄耗电数瓦）完全得不偿失。

!!! tip "光计算在 IoT 感知前端唯一真正有潜力的切口：无源衍射光学预处理（$D^2NN$）"
    既然电转光（DAC）最费电，唯一避开 DAC 的办法是**直接处理环境中本来就是光的自然场景输入**！Lin 等提出的全光衍射深度神经网络（$D^2NN$）[3] 用多层微纳加工的透明相位超表面（类似超薄无源透镜组）直接架在 CMOS 图像传感器镜头前方，让入射自然光在穿过镜片的几十皮秒内通过惠更斯-菲涅尔衍射完成特征提取或光学隐私脱敏（如在成像前光学模糊人脸、仅保留跌倒姿态特征），**光学推理部分完全零供电**，最后仅在焦平面 CMOS 像素阵列上做一次常规曝光读出。代价是物理镜片一旦蚀刻出厂，权重即永久固化，无法通过 OTA 升级模型参数。

---

## 4. 可核对代码：$U(N)$ MZI 干涉仪相位物理仿真与温漂/ADC 量化失真审计

```python
import numpy as np


def mzi_unitary_2x2(theta: float, phi: float) -> np.ndarray:
    """
    单个 2x2 马赫-曾德尔干涉仪 (MZI) 精确复传输矩阵 T_MZI(theta, phi) in U(2)。
    参考: Clements et al., Optica, 2016; Shen et al., Nature Photonics, 2017.
    """
    phase_global = 1j * np.exp(1j * theta / 2.0)
    mat = np.array([
        [np.exp(1j * phi) * np.sin(theta / 2.0), np.cos(theta / 2.0)],
        [np.exp(1j * phi) * np.cos(theta / 2.0), -np.sin(theta / 2.0)],
    ], dtype=np.complex128)
    return phase_global * mat


def simulate_clements_mesh_thermal_drift(
    n_dim: int = 8,
    delta_temp_kelvin: float = 1.5,
    arm_length_um: float = 300.0,
    wavelength_um: float = 1.55,
    adc_bits: int = 5,
    seed: int = 42,
) -> dict[str, float]:
    """
    构建 N 维 Clements 矩形 MZI 酉网格，定量测算:
    1) 无温控补偿下环境温变 delta_T (硅 dn/dT = 1.86e-4 /K) 导致的矩阵算子相对误差;
    2) 叠加 5-bit 光电 ADC 量化噪声后的向量乘法输出相对误差。
    """
    rng = np.random.default_rng(seed)
    dn_dt_si = 1.86e-4  # 硅热光系数 (K^-1)
    # 假设双臂不对称有效残余温漂占臂长 20% (若有源加热臂与参考臂局部热梯度不均)
    thermal_phase_drift = (2.0 * np.pi / wavelength_um) * dn_dt_si * delta_temp_kelvin * (0.20 * arm_length_um)

    u_ideal = np.eye(n_dim, dtype=np.complex128)
    u_drifted = np.eye(n_dim, dtype=np.complex128)

    # 深度为 N 的 Clements 交错奇偶层 2x2 旋转级联
    for layer in range(n_dim):
        offset = layer % 2
        l_ideal = np.eye(n_dim, dtype=np.complex128)
        l_drift = np.eye(n_dim, dtype=np.complex128)
        for ch in range(offset, n_dim - 1, 2):
            theta = float(rng.uniform(0.1, np.pi - 0.1))
            phi = float(rng.uniform(0.0, 2.0 * np.pi))
            l_ideal[ch : ch + 2, ch : ch + 2] = mzi_unitary_2x2(theta, phi)
            l_drift[ch : ch + 2, ch : ch + 2] = mzi_unitary_2x2(
                theta + thermal_phase_drift, phi + thermal_phase_drift
            )
        u_ideal = l_ideal @ u_ideal
        u_drifted = l_drift @ u_drifted

    # 测试随机输入光场向量 x
    x_in = rng.normal(0.0, 1.0, size=n_dim) + 0j
    y_ideal = u_ideal @ x_in
    y_thermal = u_drifted @ x_in

    # 模拟输出端低有效位数 (ENOB = adc_bits) 光电探测 ADC 量化
    full_scale = max(np.max(np.abs(y_thermal.real)), np.max(np.abs(y_thermal.imag)), 1e-8)
    q_levels = (2 ** (adc_bits - 1)) - 1
    y_quant = (
        np.round(y_thermal.real / full_scale * q_levels) / q_levels * full_scale
        + 1j * np.round(y_thermal.imag / full_scale * q_levels) / q_levels * full_scale
    )

    unitary_check_err = float(np.linalg.norm(u_ideal.conj().T @ u_ideal - np.eye(n_dim)))
    thermal_rel_err = float(np.linalg.norm(y_thermal - y_ideal) / np.linalg.norm(y_ideal))
    total_rel_err = float(np.linalg.norm(y_quant - y_ideal) / np.linalg.norm(y_ideal))

    return {
        "unitary_orthogonality_err": round(unitary_check_err, 12),
        "per_mzi_phase_drift_rad": round(float(thermal_phase_drift), 4),
        "thermal_only_rel_error_pct": round(thermal_rel_err * 100.0, 2),
        "thermal_plus_5bit_adc_error_pct": round(total_rel_err * 100.0, 2),
    }


if __name__ == "__main__":
    print("8x8 MZI Mesh Drift Audit (dT=1.5K, 5-bit ADC):", simulate_clements_mesh_thermal_drift())
```

---

## 参考文献

[1] Y. Shen et al., "Deep Learning with Coherent Nanophotonic Circuits," *Nature Photonics*, vol. 11, no. 7, pp. 441–446, 2017.

[2] W. R. Clements, P. C. Humphreys, B. J. Metcalf, W. S. Kolthammer, and I. A. Walmsley, "Optimal Design for Universal Multiport Interferometers," *Optica*, vol. 3, no. 12, pp. 1460–1465, 2016.

[3] X. Lin, Y. Rivenson, N. T. Yardimci, M. Veli, Y. Luo, M. Jarrahi, and A. Ozcan, "All-Optical Machine Learning Using Diffractive Deep Neural Networks," *Science*, vol. 361, no. 6406, pp. 1004–1008, 2018.

[4] J. Feldmann et al., "Parallel Convolutional Processing Using an Integrated Photonic Tensor Core," *Nature*, vol. 589, no. 7840, pp. 52–58, 2021.

[5] M. T. Wade et al., "TeraPHY: A Chiplet Technology for Low-Power, High-Bandwidth In-Package Optical I/O," *IEEE Micro*, vol. 40, no. 2, pp. 63–71, 2020.

[6] B. J. Shastri et al., "Photonics for Artificial Intelligence and Neuromorphic Computing," *Nature Photonics*, vol. 15, no. 2, pp. 102–114, 2021.

[7] W. Bogaerts et al., "Programmable Photonic Circuits," *Nature*, vol. 586, no. 7828, pp. 207–216, 2020.
