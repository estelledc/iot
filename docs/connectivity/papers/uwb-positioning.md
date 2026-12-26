---
schema_version: '1.0'
id: uwb-positioning
title: UWB 超宽带高精度定位技术
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites: UNKNOWN
tags:
  - UWB
  - 室内定位
  - TWR
  - TDoA
  - AoA
  - 802.15.4z
  - 资产追踪
---
# UWB 超宽带高精度定位技术

## 1. 物理本质：为什么 500 MHz 纳秒窄脉冲能在强多径车间测准 10 厘米？

在钢结构工厂车间、地下车库和密集货架仓库中，任何基于 $2.4\text{ GHz}$ 窄带信号（带宽 $1 \sim 20\text{ MHz}$）的定位方案都会栽在**多径混叠（Multipath Overlapping）**上：当电磁波从发射端直达接收端（Line-of-Sight, LOS，设距离 $5.0\text{ m}$，飞行时间 $16.68\text{ ns}$）的同时，旁边金属立柱的反射波只多走了 $0.6\text{ m}$（延迟 $\Delta\tau = 2.0\text{ ns}$）到达天线。

根据傅里叶时频反比关系，无线电符号在时域上的脉冲主瓣宽度近似为 $\tau_p \approx \frac{1}{B}$：
- 对于带宽 $B = 2\text{ MHz}$ 的蓝牙信号，单个码元持续长达 **$500\text{ ns}$（对应空中空间跨度 $150\text{ m}$）**——晚到 $2\text{ ns}$ 的反射波与直达波 $99.6\%$ 重叠糊成一团，接收机看到的是合成波形剧烈变形后的错误相位与幅度；
- 而 **UWB（Ultra-Wideband，超宽带，FCC/ITU 定义 $-10\text{ dB}$ 绝对带宽 $B \ge 500\text{ MHz}$ 或相对带宽 $\ge 20\%$）** 直接发射持续时间仅 **$\tau_p \approx 2\text{ ns}$**（若采用 $1.3\text{ GHz}$ 宽信道如 Ch9/Ch4 甚至低至 $< 1\text{ ns}$）的极窄脉冲（Impulse Radio, IR-UWB）！

```text
信道冲激响应幅度 |h(τ)|
  ▲
  │        │<-- Δτ = 2.0 ns (仅差 60 cm 程差，两个脉冲在时间轴上已彻底分家！)
  │       ╭┴╮
  │       │ │ 首达直达径 (First-Path, t_FP) <-- 领先边沿检测器精准锁存此处的首达时刻！
  │       │ │       ╭─╮
  │       │ │       │ │ 强金属反射径 (哪怕反射幅度比直达波更高，只要落在后面就绝不误锁)
  │ ──────┴─┴───────┴─┴───────╭─╮──────────► 传播延迟 τ (ns)
                              └─┘ 远端二次反射
```

在时域信道冲激响应（CIR）累加器中，UWB 接收芯片（如 Qorvo DW3000、NXP Trimension SR150）不抓“能量最强的峰值”，而是通过反卷积与恒虚警门限向前搜索**最早跃出底噪的首达径前沿（Leading-Edge / First-Path Detection）**，加上芯片内部基于信噪比内插的亚纳秒精细时间戳（最小计时 LSB 达 $\frac{1}{128 \times 499.2\text{ MHz}} \approx \mathbf{15.65\text{ ps}}$，对应真空光程仅 **$4.69\text{ mm}$**！），从物理底层奠定了 **$\pm 5 \sim 15\text{ cm}$** 的测距精度。

---

## 2. 全球频谱功率谱密度红线（$-41.3\text{ dBm/MHz}$）与链路覆盖预算

既然 UWB 横跨 $500\text{ MHz} \sim 1\text{ GHz}$ 超宽频谱（主要使用 $3.1 \sim 10.6\text{ GHz}$，全球最通用的黄金互操作信道为 **Channel 5：$6489.6\text{ MHz}$** 与 **Channel 9：$7987.2\text{ MHz}$**，带宽均为 $499.2\text{ MHz}$），如何避免干扰同频段的 5G/Wi-Fi 6E 与卫星链路？

FCC、ETSI 与中国工信部无线电管理局（2024 年新版 UWB 管理规定：重点开放 $7163 \sim 8812\text{ MHz}$ 频段，覆盖 **Ch9**，而 Ch5 在国内新增设备中受限！）均施加了极其严苛的**平均等效全向辐射功率谱密度（PSD）硬上限**：

$$\text{PSD}_{\max} = -41.3\text{ dBm/MHz}$$

我们可以立刻手算出一个 $B = 500\text{ MHz}$ UWB 信道的**最大合法总平均发射功率 $P_{t,\max}$**：

$$P_{t,\max} = -41.3\text{ dBm/MHz} + 10\log_{10}(500\text{ MHz}) = -41.3 + 26.99 = \mathbf{-14.31\text{ dBm}} \approx \mathbf{37\ \mu\text{W}}$$

总平均功率仅有 **37 微瓦**（不到普通 $+20\text{ dBm}$ Wi-Fi 路由器的 **两千五百分之一**）！UWB 之所以还能传 $20 \sim 60\text{ m}$，靠的是把这微弱的平均能量浓缩进极低占空比的纳秒脉冲峰值里，并在接收端将前导码（Preamble，如 64~1024 个三元完美自相关 Ipatov 序列符号）做相干累加积分获取高达 $+20 \sim +30\text{ dB}$ 的脉冲压缩处理增益。但 $-41.3\text{ dBm/MHz}$ 的法规天花板也决定了 **UWB 绝不可能像 LoRa 那样单跳穿几公里，室内高可靠 RTLS 锚点部署间距通常为 $15 \sim 35\text{ m}$**。

---

## 3. 三大定位解算体制：DS-TWR vs UL-TDoA vs PDoA 单站测向

从一维“点到点距离”变成三维空间坐标 $(x, y, z)$，工程上有三种核心系统架构，其时钟同步成本、标签电池寿命与并发容量截然不同：

| 体制维度 | 双向飞行时间测距（DS-TWR） | 上行到达时间差（UL-TDoA） | 到达相位差单站定位（TWR + PDoA） |
|----------|----------------------------|---------------------------|----------------------------------|
| **空中消息交互** | 标签必须与周边 3~4 个基站逐一完成 **3 帧（或广播 4 帧）往返握手**（收+发） | 标签**仅需“盲广播”1 帧极短闪烁包（Blink，无需开接收机！）**，周边基站同时收听 | 标签与单台双天线手机/锚点做 TWR 测距，同时双天线测载波相位差 $\Delta\phi$ 解角度 |
| **基站间时钟同步要求** | **零基站间同步要求**（每条链路往返自消频偏，施工拉电即用！） | **极苛刻：所有基站时钟必须维持 $< 0.2 \sim 0.5\text{ ns}$ 严格同步**（有线 PTP/SyncE 或无线参考信标同步） | 单设备独立完成，零外部基建 |
| **单信道并发标签容量** | 低（单次 4 站测距耗时 $3 \sim 8\text{ ms}$，10 Hz 刷新下仅容忍数十个标签） | **极高**（单次 Blink 仅约 $150 \sim 300\ \mu\text{s}$，配合 ALOHA/TDMA 单区轻松支撑 **上千枚标签**） | 点对点或小群组交互 |
| **标签功耗（纽扣电池）** | 高（UWB RX 电流常高达 $50 \sim 90\text{ mA}$ 比 TX 还费电，需可充锂电） | **极低**（全程零 RX 开窗，发完 $0.2\text{ ms}$ 即睡，CR2477 纽扣电池可撑 **2~5 年**） | 中（通常由 BLE 先唤醒，靠近 10m 内才开 UWB） |
| **几何交会方程** | 多球面交会：$\lVert\mathbf{p} - \mathbf{a}_i\rVert_2 = d_i$ | 多双曲面交会：$\lVert\mathbf{p} - \mathbf{a}_i\rVert_2 - \lVert\mathbf{p} - \mathbf{a}_1\rVert_2 = c(t_i - t_1)$ | 极坐标直接定点：$(d \cos\theta, d \sin\theta)$ |

---

## 4. 几何精度衰减因子（GDOP）手算算例与 NLOS 失效边界

很多现场工程师买了 $\pm 10\text{ cm}$ 测距精度的 UWB 模组，挂在走廊一测定位误差却飙到 **$2.5\text{ m}$**，大呼芯片造假——其实这是违背了**锚点几何精度因子（GDOP，Geometric Dilution of Precision）**铁律！

### 4.1 二维线性化雅可比矩阵与狭长走廊共线退化算例

设二维平面内未知标签真值位置为 $\mathbf{p} = (x, y)^T$，$N$ 个基站坐标为 $\mathbf{a}_i = (x_i, y_i)^T$，真实距离 $r_i = \lVert\mathbf{p} - \mathbf{a}_i\rVert_2$。对测距观测方程在 $\mathbf{p}$ 处一阶泰勒展开 $\Delta \mathbf{r} = \mathbf{H} \Delta \mathbf{p} + \mathbf{e}$（设各链路测距误差独立同分布、标准差均为 $\sigma_r = 0.10\text{ m}$），其中几何方向余弦雅可比矩阵 $\mathbf{H} \in \mathbb{R}^{N \times 2}$ 的第 $i$ 行为指向第 $i$ 个基站的单位视线向量：

$$\mathbf{H}_i = \begin{bmatrix} \dfrac{x - x_i}{r_i} & \dfrac{y - y_i}{r_i} \end{bmatrix} = \begin{bmatrix} \cos\alpha_i & \sin\alpha_i \end{bmatrix}$$

最小二乘位置估计误差协方差为 $\text{Cov}(\Delta \mathbf{p}) = \sigma_r^2 (\mathbf{H}^T \mathbf{H})^{-1}$，定义水平精度衰减因子 $\text{HDOP} = \sqrt{\text{tr}\big((\mathbf{H}^T \mathbf{H})^{-1}\big)}$，则最终二维定位均方根误差为 **$\sigma_{\text{pos}} = \text{HDOP} \times \sigma_r$**：

- **好布局（正方形车间四角围合，标签在中心，$\alpha = 45^\circ, 135^\circ, 225^\circ, 315^\circ$）**：

    $$\mathbf{H}^T \mathbf{H} = \begin{bmatrix} \sum \cos^2\alpha_i & \sum \cos\alpha_i\sin\alpha_i \\ \sum \cos\alpha_i\sin\alpha_i & \sum \sin^2\alpha_i \end{bmatrix} = \begin{bmatrix} 2 & 0 \\ 0 & 2 \end{bmatrix} \implies (\mathbf{H}^T\mathbf{H})^{-1} = \begin{bmatrix} 0.5 & 0 \\ 0 & 0.5 \end{bmatrix}$$

    $$\text{HDOP} = \sqrt{0.5 + 0.5} = \mathbf{1.00} \implies \sigma_{\text{pos}} = 1.00 \times 10\text{ cm} = \mathbf{10.0\text{ cm}}$$

- **坏布局（狭长走廊两台基站沿 $x$ 轴前后排成一线，夹角差仅 $\pm 6^\circ$：$\alpha_1 = +6^\circ, \alpha_2 = -6^\circ, \alpha_3 = 174^\circ, \alpha_4 = 186^\circ$）**：
    - $\sum \cos^2\alpha_i = 4 \cos^2 6^\circ \approx 3.956$，但横向 $\sum \sin^2\alpha_i = 4 \sin^2 6^\circ \approx \mathbf{0.0437}$！
    - 求逆得 $(\mathbf{H}^T\mathbf{H})^{-1} = \text{diag}(0.253,\; \mathbf{22.88}) \implies \text{HDOP} = \sqrt{0.253 + 22.88} \approx \mathbf{4.81}$！
    - 在垂直于走廊的 $y$ 轴方向，区区 $10\text{ cm}$ 的测距抖动直接被病态矩阵放大 $\sqrt{22.88} = 4.78$ 倍至 **$\sigma_y \approx 48\text{ cm}$（$3\sigma$ 跳变近 $1.5\text{ m}$）**！若想测准三维高度 $z$，所有吸顶基站若装在同一个水平天花板平面上（垂直张角全接近 $0$），$Z$ 轴 $\text{VDOP}$ 常高达 $5 \sim 15$，这也是为什么**需要测高时基站必须高低错落安装或融合气压计**。

### 4.2 三大现场失效边界

1. **人体水袋与厚金属完遮挡（Hard NLOS 正偏置）**：人体 $70\%$ 是水，对 $6.5 / 8.0\text{ GHz}$ 高频电磁波吸收高达 $15 \sim 30\text{ dB}$。当工人身体完全挡死胸前工牌与背后基站的直达径时，直达脉冲彻底淹没在底噪之下，接收机退而锁定墙壁反射波，必然产生**单向恒正的距离高估（$+0.5 \sim +3.0\text{ m}$）**——定位滤波器必须根据“首达径功率 $P_{\text{FP}}$ 与总接收功率 $P_{\text{total}}$ 的差值 $> 6\sim 10\text{ dB}$”实时识别 NLOS 链路并降权剔除，或融合 IMU 行人航位推算（PDR）平滑过渡。
2. **产线板级天线延迟未校准（Antenna Delay Bias）**：从芯片数字时间戳寄存器到天线辐射相心的 PCB 走线与巴伦引入约 $150\text{ ns}$（折合虚增光程 **$45\text{ m}$**！）的内部固定群延时，且随批次与环境温度微漂。每批硬件出厂必须在已知精确基准距离（如激光测距仪标定的 $5.000\text{ m}$）下写入 OTP 校准 `TX/RX Antenna Delay`，否则固定偏置可达 $\pm 30\text{ cm}$。
3. **各国信道法规割裂（特别是中国 2024 新规）**：以往海外方案爱用的 **Ch5 ($6.5\text{ GHz}$)** 因与国内未来 6G IMT 规划频段重叠，中国工信部自 2024 年起停止新核准该频段 UWB 设备，转向 **Ch9 ($7.9872\text{ GHz}$)**；跨国硬件选型务必选择支持 **Ch9** 的射频器件与宽带天线。

---

## 参考文献

[1] IEEE Std 802.15.4z-2020, *IEEE Standard for Low-Rate Wireless Networks—Amendment 1: Enhanced Ultra Wideband (UWB) Physical Layers (PHYs) and Associated Ranging Techniques*, Aug. 2020.  
[2] Z. Sahinoglu, S. Gezici, and I. Guvenc, *Ultra-Wideband Positioning Systems: Theoretical Limits, Ranging Algorithms, and Protocols*, Cambridge University Press, 2008.  
[3] Qorvo (Decawave), *APS006 / APS011: Channel Effects on Communications Range and Sources of Error in DW1000/DW3000 Based Two-Way Ranging Systems*, Application Notes, 2020–2023.  
[4] 中华人民共和国工业和信息化部, 《超宽带（UWB）设备无线电管理暂行规定》（工信部无〔2024〕77号，7163–8812 MHz 频段规范）, 2024.
