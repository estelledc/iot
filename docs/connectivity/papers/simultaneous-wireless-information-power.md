---
schema_version: '1.0'
id: simultaneous-wireless-information-power
title: 无线信息与能量同传SWIPT在IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 14
prerequisites: UNKNOWN
tags:
  - SWIPT
  - 能量收集
  - 无线供电
  - 功率分割
  - 时间切换
  - 无电池IoT
  - RF能量
---
# 无线信息与能量同传SWIPT在IoT中的应用

## 1. 工程痛点：为什么不能拿同一股接收射频信号“边解码、边充电”？

在无电池工业监测标签、植入式医疗传感器与密集仓储节点中，如果基站或专用读写器发射的同一束电磁波既能传输下行控制指令（Information），又能给终端整流蓄能（Power），就能彻底省去更换电池的巨额人力。这就是 **SWIPT（Simultaneous Wireless Information and Power Transfer，无线信息与能量同传）** 的工程愿景。

然而，早期信息论论文假设的“理想接收机能对同一份接收波形无损同时提取信息与能量”在物理电路上**根本无法实现**：

1. **物理毁灭性读取**：能量收集电路（肖特基二极管倍压整流器 + 储能电容）为了尽可能榨干射频交流功率，必须把整股高频交流电流全额灌入非线性二极管整流桥变成直流电——一旦整流成平滑直流，载波上承载的相位与幅度高频调制信息就被彻底摧毁；反之，若送入信息接收机（LNA $\to$ 混频器 $\to$ ADC），能量则全消耗在热噪声与有源电路偏置中。
2. **$50\ \text{dB} \sim 80\ \text{dB}$ 的巨大灵敏度代差**：普通 IoT 信息接收机在 **$-90\ \text{dBm} \sim -110\ \text{dBm}$**（皮瓦级）就能完美解调数据；而射频整流电路受限于二极管导通门槛电压（约 $0.15\ \text{V} \sim 0.3\ \text{V}$），至少需要 **$-20\ \text{dBm} \sim -10\ \text{dBm}$**（数十微瓦级）入射射频功率才能输出有效直流电！

---

## 2. 实用 SWIPT 接收机架构与速率-能量（Rate-Energy）权衡方程

Zhang 与 Ho（IEEE TWC 2013）提出用物理上可实现的**时域切分（TS）**与**功率切分（PS）**两类实用接收机架构，把接收到的电磁波在进入非线性整流之前精确劈成两路：

```text
[架构 1: 时间切换接收机 (Time Switching, TS)]
  天线 ──► 高速射频单刀双掷开关 (SPDT) ──┬── (时长 alpha * T)     ──► 整流器 + 储能电容 (收集能量 E)
                                         └── (时长 (1-alpha) * T) ──► 信息解码器 ID (解调信息 R)

[架构 2: 功率分割接收机 (Power Splitting, PS)]
  天线 ──► 可调射频功分器 (Splitter) ────┬── (功率比例 rho)       ──► 整流器 + 储能电容 (收集能量 E)
                                         └── (功率比例 1 - rho)   ──► 信息解码器 ID (解调信息 R)
```

设节点天线端口捕获的射频输入功率为 $P_{\text{in}} = P_t \lvert h \rvert^2$，天线噪声功率为 $\sigma_a^2$，接收机射频到基带电路引入的附加处理噪声为 $\sigma_c^2$，非线性射频-直流转换效率为 $\eta(P_{\text{eh}}) \in (0, 1)$（注意：真实整流效率不是常数，而是随输入功率先升后饱和的非线性函数！）。

1. **时间切换（TS，占空比 $\alpha \in [0, 1]$）的速率-能量边界**：

    $$E_{\text{TS}}(\alpha) = \alpha\, T \cdot \eta(P_{\text{in}})\, P_{\text{in}}, \qquad R_{\text{TS}}(\alpha) = (1 - \alpha)\, B \log_2\!\left(1 + \frac{P_{\text{in}}}{\sigma_a^2 + \sigma_c^2}\right)$$

2. **功率分割（PS，分流比 $\rho \in [0, 1]$）的速率-能量边界**：

    $$E_{\text{PS}}(\rho) = T \cdot \eta(\rho P_{\text{in}})\, \rho P_{\text{in}}, \qquad R_{\text{PS}}(\rho) = B \log_2\!\left(1 + \frac{(1 - \rho) P_{\text{in}}}{(1 - \rho)\sigma_a^2 + \sigma_c^2}\right)$$

**核心理论洞察**：在线性整流效率近似下，PS 方案的速率-能量（R-E）帕累托前沿**严格包络并优于 TS**（因为对数函数 $\log_2(1+\text{SNR})$ 是凹函数，保持全时段收信而仅削减部分功率造成的速率损失，远小于直接砍掉 $\alpha$ 比例的时间！）。但工程上在极低入射功率（$-15\ \text{dBm}$ 附近）时，PS 劈掉一半功率可能让整流输入跌破二极管死区阈值（$\eta(\rho P_{\text{in}}) \to 0$），此时反而是让整流器在 $\alpha T$ 内独享全功率的 **TS 架构**更容易冷启动！

---

## 3. 不跳步手算算例：多天线能量波束成形下 TS 与 PS 架构的速率-能量定量账本

* **场景设定**：室内 $915\ \text{MHz}$ 智能仓储读写器配备 $M = 4$ 根发射天线（总发射功率 $P_t = 1\ \text{W} = 30\ \text{dBm}$，波束对准标签提供 $+6\ \text{dBi}$ 阵列增益 + 单天线 $3\ \text{dBi}$ 增益，等效 $\text{EIRP} = 39\ \text{dBm}$），向距离 $d = 5\ \text{m}$ 处的无电池 SWIPT 传感器（标签天线增益 $G_r = 2\ \text{dBi}$）供电并下发指令。
* **信道与电路参数**：带宽 $B = 100\ \text{kHz}$；接收机总等效噪声功率 $\sigma_a^2 + \sigma_c^2 = -114\ \text{dBm}$（$3.98 \times 10^{-15}\ \text{W}$），主要由后端电路噪声 $\sigma_c^2$ 主导；帧长 $T = 1.0\ \text{s}$；实测倍压肖特基整流效率曲线为：输入 $-10\ \text{dBm}$ 时 $\eta = 35\%$，输入 $-13\ \text{dBm}$ 时 $\eta = 24\%$，输入 $-17\ \text{dBm}$ 时 $\eta = 10\%$。

1. **计算标签天线端口捕获的总射频功率 $P_{\text{in}}$**：
    - $915\ \text{MHz}$（$\lambda = 0.3279\ \text{m}$）在 $d = 5\ \text{m}$ 处的自由空间损耗：

        $$\text{FSPL}(5\ \text{m}) = 20\log_{10}\!\left(\frac{4\pi \times 5}{0.3279}\right) = 20\log_{10}(191.6) = \mathbf{45.65\ \text{dB}}$$

    - 天线端收到的射频功率（计入 $2\ \text{dB}$ 室内极化失配损耗）：

        $$P_{\text{in}} = 39 + 2 - 45.65 - 2.0 = \mathbf{-6.65\ \text{dBm}} \quad (\approx 216.3\ \mu\text{W})$$

    - 满功率收信时的信噪比：$\text{SNR}_{\max} = -6.65 - (-114) = 107.35\ \text{dB}$（极度充裕！）。

2. **对比方案 A（TS 时间切换，取 $\alpha = 0.8$ 供电、$0.2$ 通信）**：
    - 收集直流能量（满额 $-6.65\ \text{dBm}$ 落入高效率区，取 $\eta \approx 40\%$）：

        $$E_{\text{TS}} = 0.8 \times 1.0\ \text{s} \times 0.40 \times 216.3\ \mu\text{W} = \mathbf{69.2\ \mu\text{J}}$$

    - 下行可达速率（仅占 $0.2\ \text{s}$，按实用 16-QAM 限幅 $4\ \text{bps/Hz}$ 计，而非盲算香农 $35\ \text{bps/Hz}$）：

        $$R_{\text{TS}} = 0.2 \times 100\ \text{kHz} \times 4\ \text{bps/Hz} = \mathbf{80\ \text{kbps}}$$

3. **对比方案 B（PS 功率分割，取 $\rho = 0.99$ 供电、仅留 $1 - \rho = 0.01$ 即 $-20\ \text{dB}$ 给信息解码！）**：
    - 送到整流器的功率：$\rho P_{\text{in}} = 0.99 \times 216.3 = 214.1\ \mu\text{W}$（$-6.69\ \text{dBm}$，$\eta \approx 40\%$），**整整 $1.0\ \text{s}$ 不间断充电**：

        $$E_{\text{PS}} = 1.0\ \text{s} \times 0.40 \times 214.1\ \mu\text{W} = \mathbf{85.6\ \mu\text{J}} \quad (\text{比 TS 多充 } 23.7\%！)$$

    - 留给信息解码支路的射频功率：$(1 - \rho)P_{\text{in}} = -6.65 - 20 = \mathbf{-26.65\ \text{dBm}}$！此时信噪比仍高达 $-26.65 - (-114) = \mathbf{87.35\ \text{dB}}$，全时段轻松跑满实用 $4\ \text{bps/Hz}$ 调制：

        $$R_{\text{PS}} = 1.0 \times 100\ \text{kHz} \times 4\ \text{bps/Hz} = \mathbf{400\ \text{kbps}} \quad (\text{速率达到 TS 的 } 5\ \text{倍！})$$

    - **核心工程启示**：由于能量门限（$-10\ \text{dBm}$）与信息门限（$-100\ \text{dBm}$）存在几十个 $\text{dB}$ 的悬殊落差，在强近场供电区用 **PS 把 $99\%$ 功率送去整流、只抠出 $1\%$（$-20\ \text{dB}$ 耦合器抽头）送给解码器**，几乎能实现“能量与速率双赢”！

---

## 4. 四类 SWIPT 接收机架构工程对比

| 架构类型 | 硬件实现核心器件 | 射频插入损耗 | 动态调节难度 | 适用场景 |
| --- | --- | --- | --- | --- |
| **时间切换 (TS)** | 商用 CMOS SPDT 射频开关（几美分） | 低（$0.3\text{–}0.6\ \text{dB}$） | 极易（MCU GPIO 定时切占空比） | 弱场冷启动、超低成本无源标签 |
| **功率分割 (PS)** | 定向耦合器（固定比）或可调功分器 | 固定耦合器低；可调电路损耗高（$1\text{–}3\ \text{dB}$） | 固定比例极简，动态无级调节昂贵 | 强近场持续供电+高速下行控制 |
| **天线切换 (AS)** | 多根天线分别专职收信与整流 | 无功分器损耗 | 中等（需多天线空间） | 较大尺寸工业仪表、多天线中继节点 |
| **集成接收机 (IntRx)** | 复用整流包络检波器直接读 OOK 能量起伏 | 最低（省去独立混频器/LNA 功耗） | 仅支持低速能量调制（OOK/ASK） | 微瓦级 Ambient IoT / 零功耗唤醒 |

---

## 5. 真实失效边界与工程踩坑点

1. **整流器非线性特性改写“最优通信波形”**：
    高斯白噪声类信号（如高 PAPR 的多载波 OFDM）在相同平均功率下，其高峰值脉冲能把肖特基二极管推入高导电区，因此 **高 PAPR 多音波形（Multisine）的射频-直流整流效率显著高于恒包络单载波**！但过高 PAPR 又会触发二极管反向击穿饱和（Saturation）与发端 PA 失真，因此现代 SWIPT 必须做联合非线性波形优化（Clerckx & Bayguzina, IEEE TSP 2016），不能套用线性整流模型。
2. **FCC/ETSI 辐射安全（SAR）与 EIRP 法规死锁覆盖距离**：
    在免授权 ISM 频段，FCC 规定最大 EIRP 仅 $36\ \text{dBm}$（$4\ \text{W}$），欧洲 ETSI 在 $868\ \text{MHz}$ 更是严限 $14\text{–}27\ \text{dBm}$。在 $36\ \text{dBm}$ 发射下，超过 $10\text{–}15\ \text{m}$ 自由空间入射功率就跌破 $-20\ \text{dBm}$（$10\ \mu\text{W}$），连普通 MCU 的静态漏电流都补不回来。SWIPT **绝对不是“隔着 50 米给传感器无线充大电”的魔法**，而是严格限定在 **$1\ \text{m} \sim 10\ \text{m}$ 近中场微瓦级供电**（配合储能超级电容攒电脉冲工作）。

---

## 参考文献

1. Rui Zhang and Chin Keong Ho, "MIMO Broadcasting for Simultaneous Wireless Information and Power Transfer," *IEEE Transactions on Wireless Communications*, vol. 12, no. 5, pp. 1989–2001, May 2013.
2. Xun Zhou, Rui Zhang, and Chin Keong Ho, "Wireless Information and Power Transfer: Architecture Design and Rate-Energy Tradeoff," *IEEE Transactions on Communications*, vol. 61, no. 11, pp. 4754–4767, Nov. 2013.
3. Bruno Clerckx, Rui Zhang, Robert Schober, Derrick Wing Kwan Ng, Dong In Kim, and H. Vincent Poor, "Fundamentals of Wireless Information and Power Transfer: From RF Energy Harvester Models to Signal and System Designs," *IEEE Journal on Selected Areas in Communications*, vol. 37, no. 1, pp. 4–33, Jan. 2019.
4. Elena Boshkovska, Derrick Wing Kwan Ng, Nikola Zlatanov, and Robert Schober, "Practical Non-Linear Energy Harvesting Model and Resource Allocation for SWIPT Systems," *IEEE Communications Letters*, vol. 19, no. 12, pp. 2082–2085, Dec. 2015.
