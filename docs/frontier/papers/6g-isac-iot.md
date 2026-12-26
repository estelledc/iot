---
schema_version: '1.0'
id: 6g-isac-iot
title: 6G 通感一体化（ISAC）与 IoT
layer: 8
content_type: technical_analysis
difficulty: advanced
reading_time: 30
prerequisites:
  - ris-intelligent-surface
tags:
- ISAC
- 通感一体化
- 6G
- OFDM
- RIS
- 感知通信
- IoT
- 波形设计
---
# 6G 通感一体化（ISAC）与 IoT

在智慧交通路口、自动化立体仓库与无人机巡检空域里，传统架构必须同时架设两套射频设备：一套蜂窝或 Wi-Fi 基站负责收发数据包，另一套毫米波/激光雷达负责探测车辆、行人与AGV的位置速度。这不仅造成射频前端、天线孔径与供电布线的双重硬件开销，更在日益拥挤的 Sub-6GHz（FR1/FR3，如 $7\sim 24\text{ GHz}$ 新中频）与毫米波（FR2）频段引发严重的频谱争抢。

**通感一体化（Integrated Sensing and Communication, ISAC）** 旨在用同一套天线阵列、同一段频谱甚至同一帧无线波形同时完成信息传输与无源目标雷达探测（即目标本身无需佩戴电子标签，直接靠散射回波测距、测速、测角）。ITU-R 在 IMT-2030（6G 总体框架建议书 M.2160）中已正式将“通信与感知融合”确立为 6G 六大核心场景之一，3GPP Rel-18（TR 22.837）与 Rel-19、IEEE 802.11bf（WLAN Sensing）也同步启动了标准化进程。但把“传比特的波形”拿去当“测目标的尺子”，在物理层上必须直面分辨率极限、克拉美-罗下界（CRB）功率折中以及超过 $100\text{ dB}$ 的全双工自干扰死墙。

---

## 1. 系统演进层级与基站感知拓扑

按射频硬件与基带波形的耦合深度，ISAC 分为三个工程阶段，每升一级对现网射频链路改造的要求截然不同：

| 融合阶段 | 频谱与波形关系 | 硬件与协议耦合方式 | 工程改造成本与瓶颈 |
|---|---|---|---|
| **Level 1：频谱共存** | 同频段、两套独立波形 | 通信基站与独立雷达各自收发，靠时分/空分零陷做互干扰抑制 | 零硬件复用收益，仅缓解频谱紧缺，跨系统实时干扰协调开销大 |
| **Level 2：互助协作** | 物理波形分立、信息面互通 | 雷达测出的障碍物方位辅助毫米波通信快速对准波束（免盲扫）；通信网回传雷达点云 | 保留双套射频，适用于车路协同 RSU 先期试点 |
| **Level 3：波形硬件一体** | **单一双功能波形（DFRC）** | 共用同一套数字基带、DAC/ADC、功放与大规模天线阵，一次发射兼顾下行解调与回波提取 | 节省一套硬件与频谱，但单站同频收发面临剧烈**自干扰饱和** |

在拓扑选型上，单站感知（Monostatic：同一台 gNB 既发又收自身回波）时钟天然完全同步，不需要复杂的跨站相位校准，但发射信号直接漏入本机接收机；双站/多站感知（Bistatic/Multistatic：A 站发、B 站或终端收散射波）彻底规避了同站自干扰，却把难题转移到了**纳秒级跨站时钟/载波相位同步**（$1\text{ ns}$ 同步偏差即带来 $0.3\text{ m}$ 双程/单程测距漂移）。

---

## 2. 核心信号模型：OFDM 二维 FFT 测距测速与物理分辨率公式

现网 4G/5G NR 与 Wi-Fi 均以 **OFDM（正交频分复用）** 为基础波形。理解 ISAC 无需推倒重造波形，先看一帧标准 OFDM 通信信号打在散射目标上反射回来时，接收机是如何把“通信调制符号”剥掉、直接提纯出距离和速度的。

### 2.1 OFDM 回波矩阵与符号除法（Element-wise Division）

设基站发射一帧含 $M$ 个连续 OFDM 符号、每个符号含 $N$ 个正交子载波的信号，子载波间隔为 $\Delta f$（总带宽 $B = N\Delta f$），单个含循环前缀（CP）的完整符号总时长为 $T_{\text{sym}} = \frac{1}{\Delta f} + T_{\text{CP}}$，载波中心频率为 $f_c$（波长 $\lambda = c/f_c$）。记第 $m \in \{0,\dots,M-1\}$ 个符号、第 $n \in \{0,\dots,N-1\}$ 个子载波上承载的已知通信调制符号（如 QAM 数据或导频）为 $X_{n,m}$。

若空间中存在 $K$ 个散射目标，第 $k$ 个目标距离单站基站为 $R_k$（双程往返时延 $\tau_k = \frac{2 R_k}{c}$）、径向相对速度为 $v_k$（双程多普勒频移 $f_{D,k} = \frac{2 v_k f_c}{c} = \frac{2 v_k}{\lambda}$）。只要往返时延不超过循环前缀长度（$\tau_k \le T_{\text{CP}}$），接收端去掉 CP 做常规 FFT 后，第 $(n,m)$ 个资源格上的回波频域观测 $Y_{n,m}$ 为：

$$Y_{n,m} = \sum_{k=1}^{K} \alpha_k\, X_{n,m}\, e^{-j 2\pi n \Delta f \tau_k}\, e^{j 2\pi m T_{\text{sym}} f_{D,k}} + W_{n,m}$$

式中 $\alpha_k$ 为包含双程路径损耗与雷达散射截面积（RCS）的复衰减系数，$W_{n,m}$ 为加性高斯白噪声。由于单站基站**完全知道自己刚才发出去的通信符号 $X_{n,m}$**，只需在频域逐格除以 $X_{n,m}$（对高阶 QAM 可加正则项防零点放大噪声），就能彻底剥离随机通信数据带来的波形起伏，得到纯净的信道感知矩阵 $H_{n,m}$：

$$H_{n,m} = \frac{Y_{n,m}}{X_{n,m}} = \sum_{k=1}^{K} \alpha_k\, \underbrace{e^{-j 2\pi n \Delta f \left(\frac{2 R_k}{c}\right)}}_{\text{沿子载波维 } n \text{ 线性相移}} \cdot \underbrace{e^{j 2\pi m T_{\text{sym}} \left(\frac{2 v_k f_c}{c}\right)}}_{\text{沿符号时间维 } m \text{ 线性相移}} + \tilde{W}_{n,m}$$

对矩阵 $H \in \mathbb{C}^{N \times M}$ 的列（子载波维 $n$）做 $N$ 点 **IFFT**、对行（慢时间符号维 $m$）做 $M$ 点 **FFT**，峰值落点直接给出目标的距离与径向速度，再经恒虚警率（CFAR）门限检测输出点云！

```text
发射基带 X[n,m] ──► IFFT + 插 CP ──► PA 天线发射 ──► 照射无源目标 (R_k, v_k)
       │                                                    │
       │ (本地已知发射符号)                                  ▼
       └──────────► 频域逐格相除 Y[n,m]/X[n,m] ◄── 去 CP + FFT ◄── LNA 接收散射回波
                               │
                     ┌─────────┴─────────┐
                     ▼                   ▼
              沿子载波 n 做 IFFT    沿符号 m 做 FFT
                     └─────────┬─────────┘
                               ▼
                 距离-多普勒谱 (Range-Doppler Map) ──► 2D-CFAR 检测 ──► (R_k, v_k)
```

### 2.2 四大硬核物理极限公式与 NR FR2 毫米波手算算例

上述二维傅里叶变换把感知性能死死锚定在四个通信帧结构参数上：
1. **距离分辨率**（能把前后两个相邻目标分开的最小间距）：$\Delta R = \dfrac{c}{2 B}$
2. **CP 无失真最大测距上限**（超过则破坏子载波正交性引发符号间干扰 ISI）：$R_{\max,\text{CP}} = \dfrac{c \cdot T_{\text{CP}}}{2}$
3. **速度分辨率**（取决于一帧相参积累总时长 $T_f = M T_{\text{sym}}$）：$\Delta v = \dfrac{c}{2 f_c T_f} = \dfrac{\lambda}{2 M T_{\text{sym}}}$
4. **最大不模糊测速上限**（符号采样率奈奎斯特极限）：$v_{\max} = \pm \dfrac{\lambda}{4 T_{\text{sym}}}$

代入一套真实的 **5G-Advanced / 6G 毫米波基站参数**手算一遍，工程优劣一目了然：
设中心载频 $f_c = 28\text{ GHz}$（波长 $\lambda \approx 1.071\times 10^{-2}\text{ m}$），采用 NR 标准子载波间隔 $\Delta f = 120\text{ kHz}$，分配连续带宽 $B = 400\text{ MHz}$；此时有效符号时长 $T_u = 1/\Delta f \approx 8.33\,\mu\text{s}$，常规循环前缀 $T_{\text{CP}} \approx 0.59\,\mu\text{s}$，完整符号周期 $T_{\text{sym}} \approx 8.92\,\mu\text{s}$。取 $10\text{ ms}$ 无线帧（共 $M = 1120$ 个连续符号）做一次相参积累：
- **距离分辨率**：$\Delta R = \frac{3\times 10^8}{2 \times 400\times 10^6} = \mathbf{0.375\text{ m}}$（足以在园区道路级分辨行人、叉车与轿车；若上探 6G 亚太赫兹 $B = 4\text{ GHz}$，则精细至 **$3.75\text{ cm}$**）；
- **速度分辨率**：$\Delta v = \frac{1.071\times 10^{-2}}{2 \times 0.01\text{ s}} \approx \mathbf{0.536\text{ m/s}}$（约 $1.93\text{ km/h}$，可清晰分辨慢步行人与静止路牌）；
- **最大不模糊速度**：$v_{\max} = \pm \frac{1.071\times 10^{-2}}{4 \times 8.92\times 10^{-6}} \approx \mathbf{\pm 300\text{ m/s}}$（高速车联网绰绰有余）；
- **CP 测距死穴暴露**：$R_{\max,\text{CP}} = \frac{3\times 10^8 \times 0.59\times 10^{-6}}{2} = \mathbf{88.5\text{ m}}$！

最后一行手算直接暴露了复用通信帧做雷达的硬伤：**现网 5G NR 毫米波的常规循环前缀只够无失真探测 $88.5\text{ m}$ 以内的目标**！要想测 $200\text{ m}$ 外的路口来车，就必须专门插入加长版 CP（Extended CP），而拉长 CP 会直接白白吃掉 $15\%\sim 25\%$ 的下行通信有效吞吐率。在超高机动双选信道下，**OTFS（正交时频空间调制）** 将符号直接调制在时延-多普勒（Delay-Doppler）域，抗多普勒频偏更稳健，但三维联合检测译码复杂度远高于标准 OFDM。

---

## 3. 通感固有折中：香农容量与感知克拉美-罗下界（CRB）

在发射总功率 $P_T$ 与阵列孔径固定时，“传得快”与“看清准”在数学上争夺同一份功率与空间波束资源：
- **通信追求香农速率最大化**：$R_c = B \log_2\!\left(1 + \frac{|\mathbf{h}_c^H \mathbf{w}|^2}{\sigma_c^2}\right)$，要求发射协方差矩阵对准**通信接收机**信道主特征方向，并在频域按注水定理分配功率；
- **感知追求参数估计方差的克拉美-罗下界（CRB）最小化**：例如单目标时延（测距）估计方差下界反比于接收回波信噪比与**均方根有效带宽 $\beta_{\text{rms}}^2$** 的乘积：

$$\text{Var}(\hat{R}) \ge \text{CRB}(R) = \frac{c^2}{32 \pi^2 \cdot \text{SNR}_{\text{echo}} \cdot \beta_{\text{rms}}^2}, \qquad \beta_{\text{rms}}^2 = \frac{\int f^2 |S(f)|^2\,df}{\int |S(f)|^2\,df}$$

这组对比揭示了两处不可兼得的物理拉锯：
1. **空间子空间冲突**：通信终端在路口东侧，待监测的无标签横穿行人在北侧斑马线。波束能量往北侧感知方向多分一毫瓦，东侧通信用户的接收 SINR 就实打实掉一分，形成一条非凸的 **Rate–CRB Pareto 边界**（常用半正定松弛 SDR 或交替流形优化求解双功能发射预编码矩阵 $\mathbf{W}$）；
2. **频域功率分布冲突**：为了把 $\text{CRB}(R)$ 压到最小，公式里的 $f^2$ 加权项偏爱**把功率往频带左右两端边缘推（U 型频谱）**以拉大均方根带宽 $\beta_{\text{rms}}$；而通信信道编码与低峰均比（PAPR）往往要求频带中间平坦填充。

---

## 4. 真实失效边界与现网落地四大硬槛

1. **单站全双工自干扰高达 $100 \sim 120\text{ dB}$（首要硬件拦路虎）**：
   传统脉冲雷达发完短脉冲就关断发射机听回波（存在近距盲区）；而 OFDM 连续帧发送时长达数毫秒，发射天线一边以 $+43\text{ dBm}$（$20\text{ W}$）大功率发下行信号，紧挨着的接收链路一边要听 $100\text{ m}$ 外雷达散射截面积 $\sigma_{\text{RCS}} = 1\,\text{m}^2$ 目标反射回来的微弱回波。按双程雷达方程 $P_r = \frac{P_t G^2 \lambda^2 \sigma_{\text{RCS}}}{(4\pi)^3 R^4}$ 计算，$28\text{ GHz}$（天线增益 $25\text{ dBi}$）在 $100\text{ m}$ 处的回波功率仅为 **$-85.4\text{ dBm}$**，与发射端相差近 **$128\text{ dB}$**！如果没有“天线物理隔离 + 射频模拟对消 + 数字非线性残余对消”三级联手压掉 $100\text{ dB}$ 以上泄漏，直达泄漏信号在第一级低噪放（LNA）和 ADC 处就已经彻底饱和削顶。
2. **强静态环境杂波淹没慢速 IoT 目标**：
   室内货架、厂房金属龙门架与地面反射的零多普勒静态强杂波功率往往比呼吸起伏的卧床老人或缓行 AGV 高出 $40\sim 60\text{ dB}$。一旦微风吹动树枝或风扇叶片产生微多普勒杂波展宽，慢速目标在距离-多普勒谱上极易被杂波旁瓣吞没，必须维护动态背景杂波底图（MTI / 杂波抑制滤波）。
3. **多基站相参感知的纳秒级时钟壁垒**：
   現网 5G TDD 基站间空口同步要求仅为 $\pm 1.5\,\mu\text{s}$（对应 $450\text{ m}$ 光程差！）。这个精度对通信保护间隔绰绰有余，拿来做双站/多站联合 ToA 测距则完全不可用——要把双站定位误差压进亚米级，站点间必须升级至亚纳秒级白兔（White Rabbit）/ 增强型 IEEE 1588v2 光纤精密授时或视线参考信标校准。
4. **“无标签被动监控”引发的物理层隐私合规真空**：
   通信隐私靠 TLS/AES 加密比特载荷即可保护；但 ISAC 照射空间电磁波获取呼吸心率、步态轨迹时，被感知对象甚至没有开机联网，完全无法在协议层“拒绝连接”。在家庭 Wi-Fi Sensing（IEEE 802.11bf）与公共蜂窝网落地前，必须在边缘基带强制执行原始 IQ 回波就地销毁、仅上报脱敏占用统计的硬隔离机制。

## 参考文献

[1] F. Liu, Y. Cui, C. Masouros, J. Xu, T. X. Han, Y. C. Eldar, and S. Buzzi, "Integrated Sensing and Communications: Toward Dual-Functional Wireless Networks for 6G and Beyond," *IEEE Journal on Selected Areas in Communications*, vol. 40, no. 6, pp. 1728–1767, June 2022.
[2] A. Liu et al., "A Survey on Fundamental Limits of Integrated Sensing and Communication," *IEEE Communications Surveys & Tutorials*, vol. 24, no. 2, pp. 994–1034, 2022.
[3] C. Sturm and W. Wiesbeck, "Waveform Design and Signal Processing Aspects for Fusion of Wireless Communications and Radar Sensing," *Proceedings of the IEEE*, vol. 99, no. 7, pp. 1236–1259, July 2011.
[4] J. A. Zhang et al., "Enabling Joint Communication and Radar Sensing in Mobile Networks—A Survey," *IEEE Communications Surveys & Tutorials*, vol. 24, no. 1, pp. 306–345, 2022.
[5] 3GPP, "Feasibility Study on Integrated Sensing and Communication," Technical Report TR 22.837, V19.4.0, 2024.
[6] ITU-R, "Framework and Overall Objectives of the Future Development of IMT for 2030 and Beyond," Recommendation ITU-R M.2160-0, Nov. 2023.
[7] IEEE Standard for Information Technology—Telecommunications and Information Exchange Between Systems Local and Metropolitan Area Networks—Specific Requirements—Part 11: Wireless LAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications Amendment: Enhancements for Wireless Local Area Network (WLAN) Sensing, *IEEE Std 802.11bf*, 2024.
