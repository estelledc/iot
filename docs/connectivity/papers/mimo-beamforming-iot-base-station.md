---
schema_version: '1.0'
id: mimo-beamforming-iot-base-station
title: MIMO波束赋形在IoT基站中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 20
prerequisites:
  - mimo-iot-applications
tags:
  - MIMO
  - 波束赋形
  - Massive-MIMO
  - NB-IoT
  - 阵列增益
  - CSI
  - 基站
---
# MIMO波束赋形在IoT基站中的应用

物联网无线链路最核心的矛盾是**高度不对称的资源约束**：散布在野外的百万台传感器节点受限于几美元的 BOM 成本、火柴盒体积和纽扣/锂亚电池，只能配备单根低增益全向天线和 $+14\sim +23\text{ dBm}$ 的微弱发射功放；而另一端的蜂窝基站（gNB）或企业级网关接的是市电与光纤，完全承受得起 $8 \sim 64$ 阵元的天线阵列与专用基带算力。

**基站侧 MIMO 波束赋形（Base-Station Beamforming）** 正是把物理复杂度从百万终端“集中转移”到单个基站的杠杆机制：在不改动终端一颗螺丝钉的前提下，基站通过复数相位与幅度加权，将下行电磁波像探照灯一样聚焦在目标传感器方位、在上行用相干阵列孔径把淹没在热噪声与同频干扰中的微弱传感信号“捞”出来，同时在干扰源方向挖出深达 $-25\text{ dB}$ 的空间零陷（Spatial Nulling）。

---

## 1. 均匀线阵（ULA）方向矢量、阵列增益与波束宽度推导

设基站配备由 $M$ 个阵元按间距 $d$（通常取半波长 $d = \lambda/2$ 以消除栅瓣 Grating Lobes）等距排列的**均匀线阵（Uniform Linear Array, ULA）**。考虑远场平面波以偏离阵面法线角 $\theta \in [-\pi/2, \pi/2]$ 入射（或辐射），相邻阵元的几何波程差为 $\Delta l = d\sin\theta$，对应载波相位差 $\Delta\phi = \frac{2\pi d}{\lambda}\sin\theta$。归一化阵列导向矢量（Steering Vector）定义为：

$$\mathbf{a}(\theta) = \frac{1}{\sqrt{M}} \begin{bmatrix} 1, & e^{-j \frac{2\pi d}{\lambda}\sin\theta}, & e^{-j \frac{2\pi d}{\lambda} 2\sin\theta}, & \cdots, & e^{-j \frac{2\pi d}{\lambda}(M-1)\sin\theta} \end{bmatrix}^T \in \mathbb{C}^{M \times 1}$$

```text
远场平面波 (方向角 θ)              基站 M 元接收阵列 (间距 d = λ/2)
     \      \      \
      \      \      ▼  阵元 0 ──► × w_0* ──┐
       \      ▼  (多走 d·sinθ)             │
        \     阵元 1 ──────────► × w_1* ──┼──► Σ 相干叠加输出 y = w^H r
         ▼  (多走 2d·sinθ)                 │   (目标信号幅度 ×M 功率 ×M^2，白噪声功率仅 ×M
         阵元 2 ───────────────► × w_2* ──┘    ──► 净输出信噪比抬升 M 倍 = 10·log10(M) dB!)
```

### 1.1 相干阵列增益 $10\log_{10}M$ 与半功率波束宽度

在上行接收单个单天线传感器发来的视距信号 $\mathbf{r} = \sqrt{M P_r}\,\mathbf{a}(\theta_0) s + \mathbf{n}$（其中每根天线接收功率为 $P_r$，噪声 $\mathbf{n} \sim \mathcal{CN}(\mathbf{0}, \sigma_n^2 \mathbf{I}_M)$）时，基站取共轭匹配赋形权矢量 $\mathbf{w} = \mathbf{a}(\theta_0)$（即常规延迟求和/最大比合并）：
- 信号输出功率：$\mathbb{E}\big[\lvert \mathbf{w}^H \sqrt{M P_r}\mathbf{a}(\theta_0) s \rvert^2\big] = M P_r \lvert \mathbf{a}^H(\theta_0)\mathbf{a}(\theta_0) \rvert^2 = M \cdot P_r$；
- 独立热噪声输出功率：$\mathbb{E}\big[\lvert \mathbf{w}^H \mathbf{n} \rvert^2\big] = \mathbf{w}^H \sigma_n^2 \mathbf{I}_M \mathbf{w} = \sigma_n^2$；
- 合并后输出信噪比 $\gamma_{\text{BF}} = \frac{M P_r}{\sigma_n^2} = M \cdot \gamma_{\text{single}}$，稳稳赢取**阵列功率增益**：

$$G_{\text{array}}(\text{dB}) = 10\log_{10}(M)$$

与此同时，阵列在非目标方向 $\theta$ 的归一化阵列方向图（Array Factor）模值为：

$$\lvert AF(\theta; \theta_0) \rvert = \lvert \mathbf{a}^H(\theta_0)\mathbf{a}(\theta) \rvert = \frac{1}{M} \left\lvert \frac{\sin\!\left[\frac{M\pi d}{\lambda}(\sin\theta - \sin\theta_0)\right]}{\sin\!\left[\frac{\pi d}{\lambda}(\sin\theta - \sin\theta_0)\right]} \right\rvert$$

当取标准半波长间距 $d = \lambda/2$ 时，主瓣峰值两侧功率跌落一半（$-3\text{ dB}$）对应的**半功率波束宽度（HPBW）** 近似为：

$$\Delta\theta_{3\text{dB}} \approx \frac{0.886\, \lambda}{M d \cos\theta_0} = \frac{1.772}{M \cos\theta_0}\text{ (rad)} \approx \frac{101.5^\circ}{M \cos\theta_0}$$

例如法线方向（$\theta_0 = 0^\circ$）：$M = 8$ 阵元时主瓣宽约 $12.7^\circ$（增益 $+9.03\text{ dB}$）；$M = 64$ 阵元时主瓣锐化至 **$1.59^\circ$**（理论增益 $+18.06\text{ dB}$）。

### 1.2 抗 ISM 同频强干扰：MVDR / ZF 空间零陷（Null Steering）

在免授权频段（如多天线工业网关）或邻区强干扰蜂窝网中，比热噪声更致命的是特定方向 $\theta_{\text{int}}$ 处存在一个强干扰源（干噪比 $\text{INR} = +25\text{ dB}$）。若仍用常规匹配波束 $\mathbf{w} = \mathbf{a}(\theta_0)$，干扰信号落入第一旁瓣（仅衰减 $-13.3\text{ dB}$）仍会把目标传感器彻底淹没。

此时数字基带计算干扰加噪声采样协方差矩阵 $\mathbf{R}_{i+n} = \mathbb{E}[\mathbf{v}\mathbf{v}^H]$，改用**最小方差无失真响应（MVDR / Capon）波束赋形器**（在多用户已知信道矩阵 $\mathbf{H}$ 下对应 **MMSE / 迫零 ZF 接收机**）：

$$\mathbf{w}_{\text{MVDR}} = \frac{\mathbf{R}_{i+n}^{-1} \mathbf{a}(\theta_0)}{\mathbf{a}^H(\theta_0) \mathbf{R}_{i+n}^{-1} \mathbf{a}(\theta_0)}$$

只要阵元数 $M$ 大于强干扰源个数 $K_{\text{int}}$（拥有 $M - 1$ 个空间自由度），$\mathbf{R}_{i+n}^{-1}$ 会自动把方向图的零点精确钉在 $\theta_{\text{int}}$ 处（将干扰压低 $25\sim 35\text{ dB}$），而目标方向 $\theta_0$ 仅付出极微小的增益损失 $\Delta G = 10\log_{10}\big(1 - \lvert \mathbf{a}^H(\theta_0)\mathbf{a}(\theta_{\text{int}})\rvert^2\big)$！

---

## 2. 模拟、全数字与混合波束赋形硬件架构账本

为什么 5G 宏站 Sub-6 GHz 用全数字 Massive MIMO，而毫米波基站和百元级企业网关却不用？核心卡在**射频通道（RF Chain：LNA/PA + 混频器 + 高速 ADC/DAC）的成本与功耗**：

| 赋形硬件架构 | 射频通道数 $N_{\text{RF}}$ vs 阵元数 $M$ | 同时可生成的独立空间波束数 | 硬件功耗、CSI 机制与真实 IoT 基站落点 |
|---|---|---|---|
| **模拟/切换波束 (Analog / Butler Matrix)** | $N_{\text{RF}} = 1$（靠射频移相器或巴特勒矩阵切固定波束） | 同一时刻仅 **$1$ 个**指向波束 | **极省电廉价**，但同一时刻只能朝一个扇区听/发（不能同时全向盲收四面八方随机突发的 ALOHA 上行帧！适合定点轮询 RFID 读写器） |
| **全数字波束赋形 (Fully-Digital Massive MIMO)** | $N_{\text{RF}} = M$（如 5G Sub-6 GHz **64T64R** AAU） | 最多 **$M$ 个**全频带任意复权重波束 | 整站功耗 $600\sim 1100\text{ W}$；可在数字域**对不同 PRB、不同用户同时回溯合成几十条独立波束**，天然适配海量异步单天线传感器空分复用（SDMA） |
| **混合波束赋形 (Hybrid Beamforming)** | $1 < N_{\text{RF}} \ll M$（如 FR2 $28\text{ GHz}$ $N_{\text{RF}}=8$ 驱动 $M=256$ 振子） | 最多 **$N_{\text{RF}}$ 个**数字流 | 毫米波唯一可商用折中；靠 SSB 波束扫描（Beam Sweeping，最多 $64$ 个波束逐个轮发同步块）建立初始波束对，给移动 IoT 带来波束训练时延开销 |

---

## 3. 不跳步手算算例：Massive MIMO 基站上行抢救地下传感器与短包导频税

### 3.1 64T64R 基站上行链路增益与覆盖半径换算

某工业园区基于 $3.5\text{ GHz}$（n78 频段 TDD）5G 基站接入地下管廊里的单天线 RedCap / 蜂窝传感器（终端最大发射功率 $P_{\text{TX}} = 23\text{ dBm}$）。对比**传统 2R 扇区基站**与 **64T64R Massive MIMO AAU 基站**的上行解调边界：
1. **理想孔径倍数**：从 $M_1 = 2$ 升级到 $M_2 = 64$，阵元数增加 $32$ 倍，理论最大比合并阵列增益提升：

    $$\Delta G_{\text{ideal}} = 10\log_{10}\!\left(\frac{64}{2}\right) = \mathbf{+15.05\text{ dB}}$$

2. **扣除真实工程非理想折损（切忌把理想 $15\text{ dB}$ 直接写进合同！）**：
    - 紧凑二维平板阵（如 $8\times 4 \times 2$ 双极化）阵元互耦与边缘绕射效率折损：$-1.2\text{ dB}$；
    - 低信噪比短包上行 DMRS 信道估计误差（非完美 CSI 导致权矢量失配）：$-2.3\text{ dB}$；
    - 实际外场实测可稳拿的上行净链路预算增益为：

        $$\Delta G_{\text{net}} = 15.05 - 1.2 - 2.3 = \mathbf{+11.55\text{ dB}}$$

3. **换算覆盖半径与重复次数收益**：
    在城区非视距路径损耗指数 $n = 3.5$ 下，$+11.55\text{ dB}$ 净预算可把单站同速率覆盖半径扩大 $10^{11.55 / 35} = \mathbf{2.14\text{ 倍}}$（单站覆盖面积扩大 **$4.57\text{ 倍}$**）；若位置不动，则允许地下传感器将重复传输次数削减 $10^{11.55/10} \approx \mathbf{14\text{ 倍}}$，单次上报发射耗电直接降一个数量级！

### 3.2 短包 IoT 的“信道估计导频税”极限核算

为什么 Massive MIMO 到了每次只发 $20\text{ B}$ 的极短包 IoT 上，不能无脑让 $K = 32$ 台传感器在同一时频块上做空分多址（MU-MIMO）？**算清正交导频开销就明白了**！

在 TDD 系统中，基站有 $M = 64$ 根天线，同时空分复用 $K$ 台单天线终端。注意一个关键定理：**上行正交导频序列的最小符号开销取决于同时复用的终端数 $K$，而不是基站天线数 $M$**（因为每台终端只需发 1 根正交序列，基站 $64$ 根天线并行同时采样即可估出全部 $64\times K$ 维矩阵 $\mathbf{H}$）！
设分配 $1$ 个无线时隙（$14$ 个 OFDM 符号）× $2$ 个 PRB（$24$ 个子载波），总共只有 $N_c = 14 \times 24 = \mathbf{336\text{ 个时频资源粒子（RE）}}$：
- 若同一块资源只空分复用 **$K = 4$ 台**传感器，正交 DMRS 导频占 $2$ 个符号（$48\text{ RE}$，靠频分梳状 + 循环移位正交区分 $4$ 用户），导频开销占比仅 $48 / 336 = \mathbf{14.3\%}$，剩余 $288\text{ RE}$（QPSK $1/2$ 码率下承载 $288\text{ bits} = 36\text{ B}$）刚好装下每台传感器的 $32\text{ B}$ 小包，小区总空口吞吐净翻 **$4$ 倍**！
- 若贪心强塞 **$K = 24$ 台**传感器进这 $2$ 个 PRB，为了给 $24$ 台用户分配互不干扰的正交导频，光导频就要占掉约 $8$ 个 OFDM 符号（$192\text{ RE}$，导频税飙升至 **$57.1\%$**），且边缘弱终端单符号导频功率不足导致信道估计均方误差 $\text{MSE}$ 恶化，ZF/MMSE 矩阵求逆病态放大噪声，全部 $24$ 台终端一起译码失败！

---

## 4. 真实失效边界与现网落地四大暗礁

1. **FDD 频段的下行 CSI 反馈死结**：
    我国与欧美大量优质低频黄金覆盖频段（如 NB-IoT / LTE-M 所在的 $800/900\text{ MHz}$ Band 5/8/20）均为 **FDD（频分双工）**：上下行频差达 $45\text{ MHz}$，瞬时小尺度多径相位**不具备互易性**！如果基站有 $32$ 根发射天线，在 FDD 下行想做精准相干赋形，单天线传感器就得先测量 $32$ 端口 CSI-RS 导频再算码本 PMI 传回基站——光是测这 $32$ 端口导频和发反馈的电量，比收 $20\text{ B}$ 下行指令本身还高十倍！因此 **FDD 窄带物联网基站主要享受上行多天线接收 MRC 增益，而下行只能采用基于上行到达角（DoA）大尺度协方差的粗宽波束或固定广播扇区波束**。
2. **TDD 射频收发通道失配（Calibration Drift）毁掉下行焦点**：
    即便在 TDD 频段（如 $2.6\text{ GHz}$ n41 / $3.5\text{ GHz}$ n78），空中电磁信道 $\mathbf{H}_{\text{air}}$ 虽然互易，但基站 $64$ 路接收低噪放（RX LNA）与发射功放（TX PA）随环境温度漂移会产生各自的复增益相位偏差 $\mathbf{C}_{\text{RX}} \ne \mathbf{C}_{\text{TX}}$。若基站未执行周期性内部耦合网络自校准（相位误差超过 $25^\circ$），上行测准的波束发下行时会直接偏离地下传感器，阵列增益瞬间蒸发 $4\sim 8\text{ dB}$。
3. **广播同步信道的“木桶短板（SSB / NPSS Coverage Bottleneck）”**：
    业务数据信道（PDSCH/PUSCH）虽然可以靠对准单台传感器的高增益窄波束多赚 $+12\text{ dB}$，但传感器开机搜网时，基站根本不知道它在哪，**主辅同步信号（PSS/SSS）和系统广播块（MIB/SIB）必须覆盖整个扇区**！如果广播信道不配套采用**多窄波束时分轮扫（5G NR SSB Beam Sweeping）**，就会出现“业务信道预算够得着，但终端连小区同步信标都搜不到、永远入不了网”的木桶断板。
4. **导频污染（Pilot Contamination）与突发碰撞**：
    在免调度（Grant-free）海量接入或相邻小区复用相同短导频池时，一旦两台传感器抽到同一根导频序列，基站信道估计器得到的是两者的线性叠加 $\hat{\mathbf{h}} = \mathbf{h}_1 + \mathbf{h}_2$，随后下行波束会把一半能量精准投向干扰邻区终端，形成随天线数 $M \to \infty$ 也无法消除的干扰底限。

## 参考文献

[1] T. L. Marzetta, "Noncooperative cellular wireless with unlimited numbers of base station antennas," *IEEE Transactions on Wireless Communications*, vol. 9, no. 11, pp. 3590–3600, Nov. 2010.
[2] E. Björnson, E. G. Larsson, and T. L. Marzetta, "Massive MIMO: Ten myths and one critical question," *IEEE Communications Magazine*, vol. 54, no. 2, pp. 114–123, Feb. 2016.
[3] E. Björnson, J. Hoydis, and L. Sanguinetti, "Massive MIMO networks: Spectral, energy, and hardware efficiency," *Foundations and Trends in Signal Processing*, vol. 11, no. 3–4, pp. 154–655, 2017.
[4] H. L. Van Trees, *Optimum Array Processing (Part IV of Detection, Estimation, and Modulation Theory)*. New York, NY, USA: Wiley, 2002.
[5] K. Senel and E. G. Larsson, "Grant-free massive MTC-enabled massive MIMO: A compressive sensing approach," *IEEE Transactions on Communications*, vol. 66, no. 12, pp. 6164–6175, Dec. 2018.
[6] N. Blenn and F. Kuipers, "LoRaWAN in the wild: Measurements from The Things Network," arXiv:1706.03086, 2017.
[7] 3GPP, *NR; Physical layer procedures for data*, Technical Specification TS 38.214, V17.5.0, 2023.
