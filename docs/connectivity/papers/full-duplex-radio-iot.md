---
schema_version: '1.0'
id: full-duplex-radio-iot
title: 全双工无线电在IoT中的自干扰消除
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - cognitive-radio-spectrum
  - fading-multipath-iot-channel
tags:
  - 全双工
  - 自干扰消除
  - SIC
  - 中继
  - RFID
  - IBFD
  - 频谱效率
---
# 全双工无线电在IoT中的自干扰消除

传统无线收发机受限于本机强发射信号对微弱接收链路的淹没，只能采用时分双工（TDD，收发交替占一半时间）或频分双工（FDD，收发隔开两个独立频段并依赖高昂的声表/体声波双工滤波器）。带内全双工（In-Band Full-Duplex, IBFD）试图在同一载波频率 $f_c$、同一时刻并发收发，理论上可将单链路频谱效率翻倍，并在无线多跳中继中实现“边收边转”以砍掉一倍转发时隙 [1, 2]。

横亘在 IBFD 面前的核心物理障碍是极端悬殊的功率跨度：当节点以 $+20\text{ dBm}$（$100\text{ mW}$）发射时，几厘米外的本机接收链路正试图解调远端传感器传来的 $-88\text{ dBm}$ 微弱信号，而接收机热噪声底位于 $-100\text{ dBm}$（$10^{-10}\text{ mW}$）。本机自干扰（Self-Interference, SI）比噪底高出 **$120\text{ dB}$（$10^{12}$ 倍，一万亿倍）**。若不在射频前端与基带之间构建严密的分级自干扰消除（Self-Interference Cancellation, SIC）体系，接收机的低噪声放大器（LNA）与模数转换器（ADC）会在第一时间削顶饱和，令数字基带彻底失明 [1, 2]。

---

## 1. 三级级联自干扰消除架构与物理模型

任何单一域的隔离手段都无法独立跨越 $120\text{ dB}$ 鸿沟：无源天线隔离受限于波长尺寸与外壳近场反射，上限约 $30\sim 40\text{ dB}$；纯数字基带消除虽然灵活，却救不了早已在模拟前端饱和溢出的 ADC。实用全双工收发机必须按 **“无源天线/环行器隔离 $\to$ 射频模拟多抽头对消 $\to$ 基带非线性数字对消”** 三级流水线逐级削峰 [1, 3]：

```text
                       [TX 链路]
基带 x[n] ──► DAC ──► 上变频(本振 φ_TX) ──► PA (+20 dBm, 含奇次互调 IM3/IM5 + PA 噪底)
                                              │                  │
                   ┌─── 耦合器参考抽头 ────────┘                  ▼
                   │  (连同 PA 失真一并采样!)          [第1级：环行器/正交极化天线隔离]
                   ▼                                        (-35 dB 物理隔离)
     [第2级：RF 模拟多抽头 FIR 对消网络]                          │
      K 路微带延迟 τ_k + 可调衰减/移相 w_k                        │ 残余 SI: -15 dBm
                   │                                             ▼
                   └──────────────► ( - ) ◄──────────────── RX 天线端口 (含远端信号 -88 dBm)
                                      │
                                      │ 残余 SI: -60 dBm (-45 dB 模拟对消，落入 ADC 线性窗!)
                                      ▼
                       LNA ──► 下变频(共享本振) ──► 14-bit ADC (无削顶采样)
                                                         │
                                                         ▼
     x[n], x[n]|x[n]|², x[n]|x[n]|⁴ ──► [第3级：基带 Hammerstein 非线性数字对消]
                                                         │ (-40 dB 数字残余抹除)
                                                         ▼
                                            净输出: 残余 SI ≤ -100 dBm (压至热噪底) + 远端 s[n]
```

### 1.1 含功放非线性与相位噪声的接收基带模型

设本机期望发送的复基带采样序列为 $x[n]$。由于发射功放（PA）工作在接近压缩区的高效率区间，其输出不仅包含线性放大项，还包含无法被带通滤波器滤除的**奇次带内互调失真**（偶次谐波落在倍频带外，已被射频滤波器滤除）[2]。经过第 1 级天线隔离与第 2 级模拟对消后，ADC 输出的数字基带信号 $y[n]$ 可精确分解为：

$$y[n] = s[n] + \underbrace{\sum_{l=0}^{L-1} h_{1}[l]\, x[n-l]}_{\text{残余线性多径自干扰}} + \underbrace{\sum_{\substack{p=3,5,7}} \sum_{l=0}^{L-1} h_{p}[l]\, x[n-l]\,\big|x[n-l]\big|^{p-1}}_{\text{PA 奇次非线性记忆多径分量 (Hammerstein 模型)}} + w_{\text{PN}}[n] + z[n]$$

式中各项物理量含义如下：
- $s[n]$：远端物联网节点发来的期望信号（多径信道特性参见 [物联网多径衰落信道](fading-multipath-iot-channel.md)）；
- $h_1[l]$：模拟对消器未能完全抵消的室内环境反射与机壳散射线性冲激响应（记忆长度 $L$ 个采样周期）；
- $h_p[l]$（$p=3,5,7$）：功放第 $p$ 阶奇次非线性分量经多径耦合信道后的等效系数；若数字域只对线性项 $x[n]$ 建模，三阶互调（IM3）会将数字消除深度卡死在 $20\sim 25\text{ dB}$ [2]；
- $w_{\text{PN}}[n]$：即使收发混频器共享同一本振（LO），自干扰信号经过路径延迟 $\tau_d$ 后，收发相位噪声差 $\Delta\phi(t) = \phi(t) - \phi(t - \tau_d)$ 仍会产生无法被数字基带获知的去相关相位噪声基底；
- $z[n] \sim \mathcal{CN}(0, \sigma_z^2)$：接收机热噪声（功率为 $P_{\text{noise}}$）。

### 1.2 ADC 动态范围硬约束方程

一颗有效位数为 $\text{ENOB}$（Effective Number of Bits）的 ADC，在预留多载波波形峰均功率比 $\text{PAPR}$（单位：$\text{dB}$）防削顶裕量后，其瞬时无饱和可用动态范围 $\text{DR}_{\text{ADC}}$ 为：

$$\text{DR}_{\text{ADC}} = 6.02 \cdot \text{ENOB} + 1.76 - \text{PAPR} \quad (\text{dB})$$

若进入 ADC 的残余自干扰功率为 $P_{\text{SI,ADC}}$，为避免削顶，ADC 满量程上限必须设为 $P_{\text{FS}} = P_{\text{SI,ADC}} + \text{PAPR}$，这导致折合到输入端的 ADC 量化噪声底被抬升至：

$$P_{\text{quant}} = P_{\text{FS}} - (6.02 \cdot \text{ENOB} + 1.76) = P_{\text{SI,ADC}} - \text{DR}_{\text{ADC}}$$

要使量化噪声不恶化接收机灵敏度，必须满足 $P_{\text{quant}} \le P_{\text{noise}} - 10\text{ dB}$，即**进入 ADC 前的天线加模拟总隔离度必须把残余自干扰压到噪底上方 $\text{DR}_{\text{ADC}} - 10\text{ dB}$ 以内**。

---

## 2. 手算算例：$+20\text{ dBm}$ 全双工网关 $120\text{ dB}$ 逐级隔离账本

考察一台运行在 $2.4\text{ GHz}$ 频段的全双工边缘汇聚网关（或无线中继器），系统参数如下：
- 信道带宽 $B = 10\text{ MHz}$，接收机前端噪声系数 $\text{NF} = 4\text{ dB}$；
- 本机发射功率 $P_{\text{TX}} = +20\text{ dBm}$，PA 输出三阶交调截点 $\text{OIP3} = +33\text{ dBm}$；
- 远端传感器到达信号功率 $P_{\text{sig}} = -88\text{ dBm}$，解调要求 $\text{SINR} \ge 9\text{ dB}$；
- 接收机采用 14-bit 高动态 ADC（实测高频有效位数 $\text{ENOB} = 11.5\text{ bits}$），信号峰均比 $\text{PAPR} = 10\text{ dB}$。

### 2.1 第一步：核算热噪声底与总自干扰消除目标

室温（$290\text{ K}$）热噪声功率谱密度为 $-174\text{ dBm/Hz}$，在 $10\text{ MHz}$ 带宽内的接收机热噪声底为：

$$P_{\text{noise}} = -174\text{ dBm/Hz} + 10 \log_{10}(10 \times 10^6\text{ Hz}) + 4\text{ dB} = -174 + 70 + 4 = \mathbf{-100\text{ dBm}}$$

当残余自干扰被压低至与热噪声底相等（$P_{\text{res,SI}} = -100\text{ dBm}$）时，总干扰加噪声底为 $-100 + 10\log_{10}(1 + 1) = -97\text{ dBm}$，远端 $-88\text{ dBm}$ 信号获得 $-88 - (-97) = \mathbf{9\text{ dB}}$ 净 SINR，恰好满足解调门限。因此全链路所需总隔离度为：

$$G_{\text{total,req}} = P_{\text{TX}} - P_{\text{res,SI}} = (+20\text{ dBm}) - (-100\text{ dBm}) = \mathbf{120\text{ dB}}$$

### 2.2 第二步：三级逐级功率流与非线性/ADC 校核

| 消除层级 | 工程手段与关键物理约束 | 本级消除量 | 级后主自干扰功率 | 级后 PA IM3 非线性分量 |
| :--- | :--- | :--- | :--- | :--- |
| **发射端口基准** | PA 输出 $+20\text{ dBm}$；$\text{IM3} \approx P_{\text{TX}} - 2(\text{OIP3}-P_{\text{TX}}) = -6\text{ dBm}$ | $0\text{ dB}$ | $+20\text{ dBm}$ | $-6\text{ dBm}$ |
| **1. 天线/环行器域** | 三端口环行器或双极化对称抵消天线（受天线端口回波损耗限制） | **$35\text{ dB}$** | $-15\text{ dBm}$ | $-41\text{ dBm}$ |
| **2. 模拟射频域** | PA 输出端耦合抽头 + 8 路微带延迟线（$0.4\text{ ns}$ 步进）压控衰减对消 | **$45\text{ dB}$** | **$-60\text{ dBm}$** | $-75\text{ dBm}$ |
| **3. 基带数字域** | 14-bit ADC 采样 + 1/3/5 阶 Hammerstein 最小二乘多径重构相减 | **$40\text{ dB}$** | **$-100\text{ dBm}$** | $-105\text{ dBm}$ |
| **三级级联合计** | 残余 SI 等于热噪声底（总噪底仅抬升 $3\text{ dB}$ 至 $-97\text{ dBm}$） | **$120\text{ dB}$** | $\le P_{\text{noise}}$ | 淹没于热噪底以下 |

**关键节点验算**：
1. **ADC 量化死区校核**：经前两级合计 $35 + 45 = 80\text{ dB}$ 隔离后，进入 ADC 的残余自干扰为 $P_{\text{SI,ADC}} = -60\text{ dBm}$。该 14-bit ADC（$\text{ENOB} = 11.5$，$\text{PAPR} = 10\text{ dB}$）的可用动态范围为：

    $$\text{DR}_{\text{ADC}} = 6.02 \times 11.5 + 1.76 - 10 = \mathbf{60.99\text{ dB}}$$

    此时折合输入端的 ADC 量化噪声底为 $P_{\text{quant}} = -60 - 60.99 = \mathbf{-120.99\text{ dBm}}$，低于热噪声底（$-100\text{ dBm}$）近 $21\text{ dB}$，对接收灵敏度几乎零损伤。*反证*：倘若省去第 2 级模拟射频对消，直接让 $-15\text{ dBm}$ 进 ADC，量化噪底将飙升至 $-15 - 60.99 = \mathbf{-75.99\text{ dBm}}$，比 $-88\text{ dBm}$ 的远端有用信号还高 $12\text{ dB}$，后端任何数字算法都回天乏术。
2. **为什么模拟抽头必须取自 PA 输出端之后**？表中 PA 产生的带内三阶互调分量高达 $-6\text{ dBm}$，经环行器 $35\text{ dB}$ 衰减后仍有 $-41\text{ dBm}$。由于模拟对消器直接从 PA 输出端耦合参考波形，该参考波形天然携带了一模一样的 PA IM3 失真与 PA 宽带热噪声，从而在射频合成器处将 IM3 一并压低至 $-75\text{ dBm}$；最后由数字域 Hammerstein 滤波器把残余 $-60\text{ dBm}$ 线性分量和 $-75\text{ dBm}$ 非线性分量同步抹平至 $-100\text{ dBm}$ [2]。

### 2.3 基带非线性数字 SIC 最小二乘实现

以下代码展示了含 $p \in \{1, 3, 5\}$ 奇次多项式基与 $L$ 阶多径记忆的数字基带自干扰重构与抵消过程：

```python
import numpy as np

def hammerstein_digital_sic(tx: np.ndarray, rx: np.ndarray, taps: int = 16, max_order: int = 5) -> np.ndarray:
    """
    基于并行 Hammerstein 奇次多项式模型的基带数字自干扰消除
    tx: 已知发射复基带序列, shape (N,)
    rx: ADC 接收复基带序列 (含残余自干扰 + 远端有用信号 + 热噪声), shape (N,)
    """
    n_samples = len(tx)
    basis_cols = []
    orders = range(1, max_order + 1, 2)  # 奇次非线性阶数: 1, 3, 5
    for p in orders:
        nl_sig = tx * (np.abs(tx) ** (p - 1))
        for delay in range(taps):
            shifted = np.zeros(n_samples, dtype=np.complex128)
            shifted[delay:] = nl_sig[: n_samples - delay]
            basis_cols.append(shifted)

    # 构造设计矩阵 X: shape (N, num_orders * taps)，利用静默导频段最小二乘辨识残余信道 h
    X = np.column_stack(basis_cols)
    h_hat, _, _, _ = np.linalg.lstsq(X, rx, rcond=None)
    return rx - X @ h_hat
```

---

## 3. 失效边界与 IoT 工程落地死穴

尽管实验室原型已验证 $110\sim 120\text{ dB}$ 自干扰消除 [2, 3]，但全双工**至今无法放进纽扣电池或干电池供电的终端侧 IoT 传感器**，原因在于三道刚性物理边界：

### 3.1 尺寸、功耗与 BOM 死穴（为何挡住电池终端）

1. **无源隔离体积限制**：在 Sub-GHz（如 $868\text{ MHz}$，波长 $\lambda = 34.5\text{ cm}$）频段，微尺寸传感器（PCB $< 3\text{ cm}$）既摆不开半波长双天线间距，也装不下铁氧体磁性环行器；片上 CMOS 有源电子环行器自身会注入 $8\sim 12\text{ dB}$ 额外噪声系数，且在 $+10\text{ dBm}$ 以上即发生压缩失真 [3]。
2. **毫瓦账本彻底倒挂**：一颗标准半双工 BLE 或 Zigbee SoC 接收态整机功耗仅 $12\sim 20\text{ mW}$，使用 8–10 bit 低功耗 ADC；而全双工链路必须常开高动态 12–14 bit 高速 ADC（$\sim 60\sim 100\text{ mW}$）、8 抽头有源射频模拟调谐网络（$\sim 40\text{ mW}$）以及每秒执行数亿次复数乘加的非线性自适应滤波器（$\sim 150\text{ mW}$）。仅 SIC 辅助电路的静态功耗（$250+\text{ mW}$）就超过 CR2032 纽扣电池（峰值安全电流 $15\text{ mA} \times 3\text{ V} = 45\text{ mW}$）的物理极限 $5$ 倍以上。

### 3.2 近场动态反射使模拟抽头瞬间失配

模拟对消网络的抽头权重 $w_k$ 针对当前周围电磁散射环境标定。在工业车间中，一旦金属叉车或机械臂从全双工网关天线旁 $0.5\text{ m}$ 掠过，近场强反射路径在数毫秒内发生幅度与相位剧变，模拟对消深度可从 $45\text{ dB}$ 骤跌至 $15\text{ dB}$，导致 ADC 瞬时过载削顶。模拟域必须配置亚毫秒级梯度搜索硬件控制环，不能依赖慢速 MCU 轮询。

### 3.3 IoT 中真正落地的三大非对称形态

因此，物联网工程实践遵循 **“网络侧/读写器侧全双工，终端侧极简半双工”** 的非对称分工：

| 落地形态 | 全双工驻留点 | 终端侧硬件 | 解决的真实痛点与工程指标 |
| :--- | :--- | :--- | :--- |
| **UHF RFID 单基地读写器** | 固定式/手持读写器（EPC Gen2） | 无源标签（仅阻抗开关） | 读写器持续发射 $+30\text{ dBm}$ 连续波为标签供能，同时靠环行器 + 载波泄漏对消芯片解调 $-80\text{ dBm}$ 反向散射边带 [5] |
| **市电工业无线中继器** | 车间壁挂中继节点 | 半双工传感器 | 消除传统半双工中继“先收一槽、再发一槽”的 $2\times$ 时隙惩罚，降低多跳汇聚时延与频谱消耗（频谱协同参见 [认知无线电与频谱共享](cognitive-radio-spectrum.md)） |
| **5G-Advanced 基站 SBFD** | 3GPP Rel-18 宏站/微站 [4] | 半双工 RedCap / NR 终端 | **子带非重叠全双工（Subband Non-overlapping Full Duplex, TR 38.858）**：基站在同一时隙不同子带同时收发，免去相邻频率双工器保护带，让半双工工业传感器随时发出低时延上行包，无需苦等 TDD 上行帧 |

---

## 参考文献

1. A. Sabharwal, P. Schniter, D. Guo, D. W. Bliss, S. Rangarajan, and R. Wichman, "In-Band Full-Duplex Wireless: Challenges and Opportunities," *IEEE Journal on Selected Areas in Communications*, vol. 32, no. 9, pp. 1637–1652, Sept. 2014.
2. D. Bharadia, E. McMilin, and S. Katti, "Full Duplex Radios," in *Proc. ACM SIGCOMM*, Hong Kong, China, Aug. 2013, pp. 375–386.
3. K. E. Kolodziej, B. T. Perry, and J. S. Herd, "In-Band Full-Duplex Technology: Techniques and Systems Survey," *IEEE Transactions on Microwave Theory and Techniques*, vol. 67, no. 7, pp. 3025–3041, July 2019.
4. 3GPP TR 38.858, *Study on evolution of NR duplex operation*, Release 18, v18.1.0, Dec. 2023 (Subband Non-overlapping Full Duplex at gNB).
5. M. Duarte, C. Dick, and A. Sabharwal, "Experiment-Driven Characterization of Full-Duplex Wireless Systems," *IEEE Transactions on Wireless Communications*, vol. 11, no. 12, pp. 4296–4307, Dec. 2012.
6. ISO/IEC 18000-63:2021, *Information technology — Radio frequency identification for item management — Part 63: Parameters for air interface communications at 860 MHz to 960 MHz Type C*, 2021.
