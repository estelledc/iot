---
schema_version: '1.0'
id: satellite-direct-to-device-nbiot
title: 卫星直连设备NTN NB-IoT技术分析
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - nbiot-coverage-enhancement-repetition
  - satellite-iot
tags:
  - NTN
  - NB-IoT
  - 卫星直连
  - 多普勒预补偿
  - 定时提前
  - LEO
  - 3GPP Rel-17
---
# 卫星直连设备NTN NB-IoT技术分析

## 1. 工程痛点：地面 NB-IoT 协议栈直接“对天发射”为何会在 1 毫秒内彻底失锁？

地面蜂窝网仅覆盖全球不到 $20\%$ 的陆地面积与极少海域，远洋货轮冷链、跨国油气管道与高原牧场急需用标准手机/物联网芯片直接连接低轨（LEO）或地球同步轨道（GEO）卫星（Direct-to-Device, D2D）。然而，**3GPP Rel-13/14 地面 NB-IoT（窄带物联网）的物理层与 MAC 定时器全都是按“基站静止、小区半径 $\le 35\ \text{km}$”设计的**。一旦把基站搬到 $600\ \text{km}$ 高空、以 $7.56\ \text{km/s}$ 狂飙的 LEO 卫星上，地面协议栈会在三个物理硬指标上当场瘫痪：

1. **巨额多普勒频移直接撕裂 $3.75/15\ \text{kHz}$ 子载波正交性**：地面 NB-IoT 仅容忍几百赫兹频偏；而在 S 波段（$2\ \text{GHz}$）$600\ \text{km}$ LEO 轨道上，卫星过境时的多普勒频移高达 **$\pm 48\ \text{kHz}$**（达到 $15\ \text{kHz}$ 子载波间隔的 **$3.2$ 倍**！），且频移变化率高达 $544\ \text{Hz/s}$，传统 NPSS 同步序列完全搜不到网。
2. **往返传播时延（RTT）撑爆随机接入定时提前（TA）与 HARQ 进程**：地面 NB-IoT 最大定时提前量（Timing Advance）仅覆盖约 $0.67\ \text{ms}$（对应 $100\ \text{km}$ 半径），且 HARQ 反馈定时器仅数毫秒；而 LEO 卫星的端到端 RTT 为 $8\ \text{ms} \sim 26\ \text{ms}$，GEO 静止轨道（$35{,}786\ \text{km}$）更是高达 **$540\ \text{ms}$**！如果不改协议，终端发完前导码还没等到卫星回信，MAC 定时器就已经报超时失败。
3. **自由空间路径损耗激增 $50\ \text{dB}$ 以上**：$2\ \text{GHz}$ 下 $600\ \text{km}$ 星地斜距的自由空间损耗高达 **$154\ \text{dB} \sim 165\ \text{dB}$**（GEO 轨道更是超过 $190\ \text{dB}$），单靠全向 $0\ \text{dBi}$ 终端天线和 $23\ \text{dBm}$ 发射功率，链路预算几乎被压到香农极限边缘。

**3GPP Release 17 IoT-NTN（TS 36.300 / TS 36.211 / TR 36.763）**通过引入终端 GNSS 自主预补偿、公共偏移量 $K_{\text{offset}}$ 定时器与关闭 HARQ 反馈等外科手术式改造，让标准 NB-IoT / eMTC 芯片得以直接连通卫星。

---

## 2. 3GPP Rel-17 IoT-NTN 核心物理层与 MAC 改造机制

### 2.1 星历广播 + 终端 GNSS 自主双预补偿（定时与多普勒）

```text
                [LEO 卫星 (透明转发 Bent-Pipe 模式, 高度 h=600 km)]
                 │                                       ▲
  下行广播 SIB31 │ (携带星历 Ephemeris: 卫星三维位置 r_sat、 │ 上行发送前，终端结合自身 GNSS 坐标 r_ue:
  + 公共延迟 K_offset)                                    │  1. 计算精确星地斜距 d(t) ──► 预补偿定时提前 TA_ue = 2*d(t)/c
                 ▼                                       │  2. 计算径向相对速度 v_r  ──► 预补偿多普勒 f_pre = -f_c * (v_r/c)
                [IoT-NTN 终端 (带 GNSS 芯片, 23 dBm 全向天线)]
```

1. **多普勒预补偿（Doppler Pre-compensation）**：
    卫星先在星上或信关站补偿掉波束中心点的**公共多普勒频移**；随后，终端从系统广播消息 **`SIB31`** 中解出卫星实时轨道星历（三维位置矢量 $\mathbf{r}_{\text{sat}}$ 与速度矢量 $\mathbf{v}_{\text{sat}}$），结合终端内置 GNSS 测得的自身坐标 $\mathbf{r}_{\text{ue}}$，直接算出相对径向速度 $v_r = \frac{(\mathbf{r}_{\text{sat}} - \mathbf{r}_{\text{ue}})\cdot \mathbf{v}_{\text{sat}}}{\lVert \mathbf{r}_{\text{sat}} - \mathbf{r}_{\text{ue}} \rVert}$，在上行发射前把本振频率主动反向预偏：

    $$\Delta f_{\text{pre}} = - f_c \cdot \frac{v_r}{c}$$

    这样信号到达卫星星载接收机时，频偏已被抵消至残余 $< 50\ \text{Hz}$，完好落回 $3.75\ \text{kHz}$ 单音（Single-Tone）子载波网格内！
2. **闭环定时提前分解（Common TA + UE-specific TA）**：
    3GPP 将总往返时延拆成两段：$T_{\text{TA}} = T_{\text{TA, common}} + T_{\text{TA, UE}}$。馈电链路（信关站 $\leftrightarrow$ 卫星）时延由网络通过 SIB31 下发公共偏移 $T_{\text{TA, common}}$；服务链路（卫星 $\leftrightarrow$ 终端）双程时延 $T_{\text{TA, UE}} = \frac{2d(t)}{c}$ 由终端通过 GNSS 与星历自行计算并在发 NPRACH 随机接入前导码前就提前发送，消除不同仰角终端到达卫星的碰撞错位。
3. **MAC 定时器扩张（$K_{\text{offset}}$）与可选关闭 HARQ 反馈**：
    - 所有上行调度授权（DCI）到实际发送 NPUSCH、以及响应窗的偏移量统一叠加一个小区级偏移量 $K_{\text{offset}}$（覆盖星地 RTT，LEO 典型 $15\text{–}30\ \text{ms}$，GEO 达 $550\ \text{ms}$）。
    - 针对长 RTT 导致仅有的 $2$ 个 NB-IoT HARQ 进程被“等 ACK”彻底卡死（吞吐暴跌）的问题，Rel-17 允许网络配置**禁用 HARQ 反馈（HARQ Feedback Disabling）**，改用物理层大次数重复（Repetition，最高 $128$ 次）与 RLC 层选择性重传换取连续流水线吞吐。

---

## 3. 不跳步手算算例：$600\ \text{km}$ LEO 卫星（$2\ \text{GHz}$ S 波段）多普勒频移与上行链路预算

* **给定 3GPP TR 36.763 典型参数**：
    - 卫星轨道高度 $h = 600\ \text{km}$，地球平均半径 $R_E = 6371\ \text{km}$，终端处于波束边缘最低通信仰角 $\theta = 30^\circ$；
    - 载波频段：3GPP NTN Band n256（S 波段，$f_c = 2.0\ \text{GHz}$，波长 $\lambda = 0.15\ \text{m}$）；
    - 卫星轨道线速度 $v_{\text{sat}} = \sqrt{\frac{\mu}{R_E + h}} \approx 7.558\ \text{km/s}$（$\mu = 3.986 \times 10^5\ \text{km}^3/\text{s}^2$）；
    - **上行发射与星载接收参数**：终端发射功率 $P_{\text{tx}} = 23\ \text{dBm}$，全向天线增益 $G_{\text{ue}} = 0\ \text{dBi}$；采用 NB-IoT 最强覆盖上行单音模式（Single-Tone，$\Delta f = 3.75\ \text{kHz}$ 有效噪声带宽！），重复次数 $N_{\text{rep}} = 32$；卫星端高增益相控阵天线接收品质因数 $(G/T)_{\text{sat}} = 1.1\ \text{dB/K}$（3GPP Set-1 LEO 再生/透明基准，$G_{\text{sat}} \approx 30\ \text{dBi}$，等效噪声温度 $T_{\text{sys}} \approx 776\ \text{K}$）；大气/闪烁与极化总额外损耗 $L_{\text{extra}} = 3.5\ \text{dB}$。

1. **计算 $30^\circ$ 仰角下的精确星地斜距 $d$ 与单向传播时延**：
    由球面三角形几何关系：

    $$d = \sqrt{(R_E \sin\theta)^2 + 2 R_E h + h^2} - R_E \sin\theta$$

    代入 $R_E \sin 30^\circ = 3185.5\ \text{km}$，$2 R_E h + h^2 = 2 \times 6371 \times 600 + 600^2 = 7{,}645{,}200 + 360{,}000 = 8{,}005{,}200\ \text{km}^2$：

    $$d = \sqrt{3185.5^2 + 8{,}005{,}200} - 3185.5 = \sqrt{18{,}152{,}610} - 3185.5 = 4260.6 - 3185.5 = \mathbf{1075.1\ \text{km}}$$

    单向服务链路传播延迟 $t_{\text{prop}} = \frac{1075.1 \times 10^3}{3 \times 10^8} = \mathbf{3.58\ \text{ms}}$（透明转发双程服务+馈电总 RTT 约 $14\text{–}16\ \text{ms}$）。

2. **计算最大多普勒频移 $\Delta f_{\max}$**：
    地心角对应的最大径向速度分量为 $v_{r,\max} = v_{\text{sat}} \cdot \frac{R_E}{R_E + h}\cos\theta = 7558 \times \frac{6371}{6971} \times \cos 30^\circ = 7558 \times 0.9139 \times 0.8660 = 5981.7\ \text{m/s}$。代入多普勒公式：

    $$\Delta f_{\max} = f_c \cdot \frac{v_{r,\max}}{c} = 2.0 \times 10^9 \times \frac{5981.7}{3 \times 10^8} = \mathbf{39.88\ \text{kHz}}$$

    *(若仰角降至 $10^\circ$，最大频移达 $45.3\ \text{kHz}$——高达 $3.75\ \text{kHz}$ 单音带宽的 **$12$ 倍**！不靠 GNSS 预补偿根本无法解调。)*

3. **核算上行单音 $3.75\ \text{kHz}$ 载噪比 $C/N_0$ 与链路裕度**：
    - 自由空间路径损耗：

        $$\text{FSPL}(1075.1\ \text{km}) = 20\log_{10}\!\left(\frac{4\pi \times 1.0751 \times 10^6}{0.15}\right) = 20\log_{10}(9.007 \times 10^7) = \mathbf{159.09\ \text{dB}}$$

    - 利用卫星工程标准 $C/N_0$ 方程（玻尔兹曼常数 $k_B = -228.6\ \text{dBW/(Hz}\cdot\text{K)} = -198.6\ \text{dBm/(Hz}\cdot\text{K)}$）：

        $$C/N_0 = \text{EIRP}_{\text{ue}} - \text{FSPL} - L_{\text{extra}} + (G/T)_{\text{sat}} - k_B$$

        $$C/N_0 = 23.0 - 159.09 - 3.5 + 1.1 - (-198.6) = \mathbf{60.11\ \text{dB}\cdot\text{Hz}}$$

    - 折算到 $B = 3.75\ \text{kHz}$（$10\log_{10}(3750) = 35.74\ \text{dB}\cdot\text{Hz}$）子载波内的瞬时信噪比：

        $$\text{SNR}_{\text{1-rep}} = 60.11 - 35.74 = \mathbf{+24.37\ \text{dB}} \quad (\text{不对！注意！上式用 } \text{dBm} \text{ 时 } k_B = -198.6\ \text{dBm/Hz/K}\text{，核验物理量纲！})$$

    - **严格量纲复核**：$P_{\text{tx}} = 23\ \text{dBm} = -7\ \text{dBW}$；到达卫星天线的各向同性功率密度折算 $P_{\text{iso}} = -7 - 159.09 - 3.5 = -169.59\ \text{dBW}$；星载天线 $G_{\text{sat}} = 30\ \text{dBi}$ 收得信号 $C = -139.59\ \text{dBW} = -109.59\ \text{dBm}$；热噪谱密度 $N_0 = -228.6 + 10\log_{10}(776) = -228.6 + 28.9 = -199.7\ \text{dBW/Hz} = -169.7\ \text{dBm/Hz}$；于是 $C/N_0 = -139.59 - (-199.7) = \mathbf{60.11\ \text{dB}\cdot\text{Hz}}$，单音 $3.75\ \text{kHz}$ 噪声功率 $N = -169.7 + 35.74 = -133.96\ \text{dBm}$，$\text{SNR} = -109.59 - (-133.96) = +24.37\ \text{dB}$！
    - **关键物理洞察**：在**晴空无遮挡（LOS）**下，依托 $30\ \text{dBi}$ 卫星大口径天线与 $3.75\ \text{kHz}$ 极窄带聚能，LEO 上行其实拥有高达 $+24\ \text{dB}$ 的充裕信噪比（哪怕移到 $35{,}786\ \text{km}$ 的 GEO 卫星，路径损耗再增 $30.4\ \text{dB}$ 至 $189.5\ \text{dB}$，单次 $\text{SNR} = -6.0\ \text{dB}$，再靠 $N_{\text{rep}} = 32$ 次相干/非相干合并提供约 $+12\ \text{dB}$ 增益，仍可轻松在 $+6\ \text{dB}$ 闭环解调！）。

---

## 4. LEO vs GEO 轨道 IoT-NTN 参数横评

| 对比维度 | LEO 低轨 NTN ($600\ \text{km}$) | GEO 地球同步轨道 NTN ($35{,}786\ \text{km}$) |
| --- | --- | --- |
| **单向传播延迟 / 端到端 RTT** | $2\text{–}4\ \text{ms}$ / 透明转发 $15\text{–}26\ \text{ms}$ | $120\text{–}135\ \text{ms}$ / 透明转发 **$500\text{–}560\ \text{ms}$** |
| **最大多普勒频移（$2\ \text{GHz}$）** | 极大（**$\pm 45\ \text{kHz}$**，高动态变化率） | 极小（仅卫星轨控微漂，约 **$\pm 50\ \text{Hz}$**） |
| **自由空间路径损耗（$2\ \text{GHz}$）** | $154\ \text{dB} \sim 165\ \text{dB}$ | **$190\ \text{dB} \sim 193\ \text{dB}$**（比 LEO 恶劣约 $30\ \text{dB}$） |
| **单星过境可见时间与切换** | 仅 $5\text{–}10$ 分钟，需频繁切换与波束重选 | 24 小时常驻固定仰角，**零星间切换** |
| **商用代表与部署现状** | Sateliot、OQ Technology（3GPP Rel-17 LEO） | Skylo（复用 Inmarsat/Viasat/EchoStar 存量 GEO 卫星，已量产手机/追踪器） |

---

## 5. 真实失效边界与工程踩坑点

1. **GNSS 失效或冷启动慢导致终端被标准禁止发射**：
    3GPP Rel-17 IoT-NTN 强制要求终端具备有效 GNSS 定位才能执行上行多普勒与定时预补偿。如果终端被装在集装箱铁皮内部、茂密雨林下或遭遇 GNSS 恶意欺骗，定位失败时终端将**无法计算预补偿量而被标准协议禁止发射**；且每次唤醒先搜 GNSS 星（冷启动 $30\ \text{s}$，均流 $30\ \text{mA}$）所消耗的电量，往往比发一包 NB-IoT 卫星报文还多好几倍！（3GPP Rel-18/19 正在研究免 GNSS 定位增强）。
2. **极脆弱的建筑穿透能力（仅限室外开阔天空 LOS）**：
    虽然上述算例显示晴空 LOS 有 $24\ \text{dB}$ 裕度，但 S 波段 $2\ \text{GHz}$ 穿入普通钢筋混凝土楼宇或金属货柜会立刻引入 **$25\ \text{dB} \sim 40\ \text{dB}$** 穿透损耗，GEO 轨道更是连厚树冠（$10\ \text{dB}$ 衰减）都吃不消。卫星直连 NB-IoT 是**室外广域补盲技术，绝不能替代地下室和室内地面基站**。
3. **LEO 间歇覆盖（Discontinuous Coverage）下的盲目搜网耗干电池**：
    在星座尚未组满数百颗星的初期阶段，某地每天可能只有几段 $8$ 分钟的过境窗口。若终端沿用地面模组逻辑每 5 分钟盲扫一次频段，电池会在几周内彻底耗尽。固件必须结合下发的卫星星历表，在本地计算下一次卫星过境的精准时间窗（Satellite Visibility Prediction），其余时间强制锁死在深度 PSM 休眠态。

---

## 参考文献

1. 3GPP TR 36.763, *Study on Narrow-Band Internet of Things (NB-IoT) / Enhanced Machine Type Communication (eMTC) Support for Non-Terrestrial Networks (NTN)*, V17.0.0, June 2021.
2. 3GPP TS 36.300, *Evolved Universal Terrestrial Radio Access (E-UTRA) and Evolved Universal Terrestrial Radio Access Network (E-UTRAN); Overall Description (Rel-17 IoT-NTN)*, V17.4.0, 2023.
3. Xingqin Lin, Stefan Rommer, Sebastian Euler, Emre A. Yavuz, and Robert S. Karlsson, "5G from Space: An Overview of 3GPP Non-Terrestrial Networks," *IEEE Communications Standards Magazine*, vol. 5, no. 4, pp. 147–153, Dec. 2021.
4. Oltjon Kodheli et al., "Satellite Communications in the New Space Era: A Survey and Future Challenges," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 1, pp. 70–109, 2021.
