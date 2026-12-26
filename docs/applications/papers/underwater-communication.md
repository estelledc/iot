---
schema_version: '1.0'
id: underwater-communication
title: 水下通信与探测技术
layer: 7
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites:
  - ocean-buoy-sensor-network
tags:
- 水下通信
- 水声通信
- 水下光通信
- UWSN
- AUV
- SOFAR
- 水下定位
- 海洋物联网
---
# 水下通信与探测技术

陆地物联网习以为常的 Wi-Fi、蓝牙、LoRa 与 5G 在进入海水的一瞬间就会集体残废：海水富含氯化钠等强电解质，平均电导率高达 $\sigma \approx 4.0\text{ S/m}$，$2.4\text{ GHz}$ 微波每前进 **$1\text{ 米}$** 就会被欧姆涡流损耗吸收近 **$1700\text{ dB}$**（在海水中走不出 $15\text{ cm}$），连 $1.575\text{ GHz}$ GNSS 卫星导航信号也在水皮表面即刻清零。

脱离电磁波舒适区后，水下物联网（Underwater Wireless Sensor Networks, UWSN）被迫分裂成两条物理特性极端的互补路线：**中远距离（百米至数十公里）唯一可用的水声通信**（传播速度仅 $c \approx 1500\text{ m/s}$，比光速慢 **5 个数量级**，且高频吸收把可用带宽死死锁在几千到几十千赫兹），以及**近距离清澈水体（$10\text{–}100\text{ m}$）用于水下机器人对接高速卸数（Mbps–Gbps 级）的 $450\text{–}532\text{ nm}$ 蓝绿光无线通信** [1][2]。

---

## 1 水下电磁、声学与蓝绿光三大物理信道定量边界（L1/L2）

### 1.1 算例一：为什么 $2.4\text{ GHz}$ 射频在水下连 $15\text{ cm}$ 都传不过去？

良导体介质（当 $\sigma \gg 2\pi f \varepsilon$）中电磁波的趋肤深度（Skin Depth, 幅值衰减至 $1/e$ 的距离）$\delta$ 与每米分贝衰减率 $\alpha_{\text{RF}}$ 为：

$$
\delta = \frac{1}{\sqrt{\pi\,f\,\mu_0\,\sigma}}, \qquad \alpha_{\text{RF}} = \frac{20\log_{10}(e)}{\delta} \approx \frac{8.686}{\delta}\;\;(\text{dB/m})
$$

代入海水典型电导率 $\sigma = 4.0\text{ S/m}$、真空磁导率 $\mu_0 = 4\pi \times 10^{-7}\text{ H/m}$：
- **在 $f = 2.4\text{ GHz}$ 频段**：

$$
\delta_{2.4\text{G}} = \frac{1}{\sqrt{\pi \times 2.4 \times 10^9 \times 4\pi \times 10^{-7} \times 4.0}} = \frac{1}{\sqrt{3.790 \times 10^4}} \approx 5.14 \times 10^{-3}\text{ m} = \mathbf{5.14\text{ mm}}
$$

$$
\alpha_{2.4\text{G}} = \frac{8.686}{0.00514\text{ m}} \approx \mathbf{1690\text{ dB/m}}
$$

  哪怕无线收发器拥有 $150\text{ dB}$ 的极限链路预算，穿过 **$9\text{ cm}$** 海水就已耗尽全部能量！即便降频到 $10\text{ MHz}$ 短波，$\delta \approx 7.96\text{ cm}$，每米仍衰减 $109\text{ dB/m}$；只有降到海军核潜艇单向告警用的极低频（ELF, $f = 76\text{ Hz}$），趋肤深度才扩大到 $\delta \approx 28.8\text{ m}$（每百米衰减约 $30\text{ dB}$），但此时载波带宽极窄，传输速率低至**每分钟几个比特**且需架设数十公里长的陆基大地偶极天线，物联网节点根本无法发射。

### 1.2 三条水下物理传输路线硬指标对照

| 物理载体 | 实用工作频段/波段 | 传播速度 $v$ | 典型有效距离 | 可达数据速率 | 核心物理软肋与适用任务 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **水声通信（Acoustic）** | $1\text{ kHz}\text{–}100\text{ kHz}$（超短距可达 $500\text{ kHz}$） | **$\approx 1450\text{–}1540\text{ m/s}$** | $100\text{ m}\text{–}50\text{ km}$ | $0.1\text{–}30\text{ kbps}$ | 带宽窄、传播时延高达 **$0.67\text{ s/km}$**、温跃层折射阴影区、严重多径与多普勒时间伸缩 [1]；用于远距指令遥测与声学测距定位 |
| **水下蓝绿光（UWOC）** | 蓝绿透光窗口 **$450\text{–}532\text{ nm}$**（LED 或 LD 激光） | $\approx 2.25 \times 10^8\text{ m/s}$ | 清澈深海 $20\text{–}100\text{ m}$；浑浊近岸 $<5\text{ m}$ | **$1\text{ Mbps}\text{–}1\text{ Gbps}$** | 受泥沙浮游植物米氏散射（Beer-Lambert $e^{-c(\lambda)d}$）与太阳背景光强烈限制，激光需高精度光束对准 [2]；用于 AUV 悬停抵近高速卸数 |
| **磁感应（Magnetic Induction）** | 近场交变磁场 $1\text{–}100\text{ kHz}$ | 近光速相速度 | $0.5\text{–}10\text{ m}$ | $1\text{–}100\text{ kbps}$ | 偶极磁场随距离按 $1/r^3$ 极快跌落；不受泥沙浑浊与多径影响，专用于 AUV 水下无线充电坞对位握手 |

---

## 2 水声信道物理特性与链路预算手算

### 2.1 海水声速剖面（Mackenzie 方程）与声线弯曲盲区

海水中声速并非恒定常数，而是随温度 $T$（$^\circ\text{C}$）、实用盐度 $S$（PSU）和深度 $D$（$\text{m}$）变化（温度每升 $1\,^\circ\text{C}$ 声速约增 $4.5\text{ m/s}$，深度每增 $100\text{ m}$ 静压使声速约增 $1.6\text{ m/s}$），工程计算广泛采用 **Mackenzie 九项经验公式**（1981，适用误差 $<0.07\text{ m/s}$）[3]：

$$
c(T, S, D) = 1448.96 + 4.591 T - 5.304 \times 10^{-2} T^2 + 2.374 \times 10^{-4} T^3 + 1.340(S - 35) + 1.630 \times 10^{-2} D + 1.675 \times 10^{-7} D^2 - \dots
$$

由于表层海水温暖声速快，往下进入主温跃层（$100\text{–}1000\text{ m}$）温度骤降使声速变慢，再往深海高压主导使声速重新变快，在约 $1000\text{ m}$ 深度形成声速极小值轴（**SOFAR 深海声道**）。根据斯涅尔折射定律（Snell's Law），声线总是向声速更慢的水层弯曲——这既能让深海声道轴附近的低频声波不触碰海面海底折射传播上千公里，也会在夏季浅海强烈日照表面形成**向下急剧弯曲的声学阴影死区（Shadow Zone）**：两个相距仅 $2\text{ km}$ 的浅表层节点，即便发射功率再大，声束也会全部折向海底而无法直达对方！

### 2.2 算例二：Thorp 频率吸收公式与 $5\text{ km}$ 水声通信“距离—带宽紧箍咒”手算

为什么远距离水声 Modem 不能像无线电那样搬到几十兆赫兹拿大带宽？因为海水中硼酸（$\text{B(OH)}_3$，约 $1\text{ kHz}$ 弛豫频率）与硫酸镁（$\text{MgSO}_4$，约 $100\text{ kHz}$ 弛豫频率）的化学弛豫及纯水黏滞损耗使声吸收系数 $\alpha(f)$ 随频率平方暴涨。经典 **Thorp 经验吸收公式**（频率 $f$ 以 $\text{kHz}$ 为单位，输出 $\alpha(f)$ 单位为 $\text{dB/km}$）为 [1][4]：

$$
\alpha(f) = \frac{0.11\,f^2}{1 + f^2} + \frac{44\,f^2}{4100 + f^2} + 2.75 \times 10^{-4}\,f^2 + 0.003
$$

单向距离 $R$（设 $R_{\text{m}}$ 以米计，$R_{\text{km}} = R_{\text{m}}/1000$）上的水声总传播损耗 $TL(R, f)$ 由几何扩展与介质吸收两部分叠加（取浅海与深海过渡的实用扩展因子 $k = 1.5$）：

$$
TL(R, f) = k \cdot 10\log_{10}(R_{\text{m}}) + \alpha(f)\cdot R_{\text{km}}
$$

**手算对比同一 $R = 5.0\text{ km}$（$5000\text{ m}$）海底传感链路上，$f_1 = 12\text{ kHz}$ 中低频载波与 $f_2 = 50\text{ kHz}$ 高频宽带载波的生死差距**：

1. **计算两频段的每公里化学黏滞吸收 $\alpha(f)$**：
   - 在 **$f_1 = 12\text{ kHz}$**（$f_1^2 = 144$）：

$$
\alpha(12) = \frac{0.11 \times 144}{145} + \frac{44 \times 144}{4244} + 2.75 \times 10^{-4} \times 144 + 0.003 = 0.109 + 1.493 + 0.040 + 0.003 \approx \mathbf{1.65\text{ dB/km}}
$$

   - 在 **$f_2 = 50\text{ kHz}$**（$f_2^2 = 2500$）：

$$
\alpha(50) = \frac{0.11 \times 2500}{2501} + \frac{44 \times 2500}{6600} + 2.75 \times 10^{-4} \times 2500 + 0.003 = 0.110 + 16.667 + 0.688 + 0.003 \approx \mathbf{17.47\text{ dB/km}}
$$

2. **计算 $5.0\text{ km}$ 总传播损耗 $TL$ 与接收信噪比 $\text{SNR}$**：
   几何扩展项相同：$15\log_{10}(5000) = 15 \times 3.699 = 55.48\text{ dB}$。
   设压电陶瓷换能器电声发射功率约 $25\text{ W}$（无指向性声源级 $SL \approx 185\text{ dB re } 1\,\mu\text{Pa @ 1 m}$）：
   - **$12\text{ kHz}$ 链路**（可用带宽 $B_1 = 4\text{ kHz}$，$3$ 级海况与远洋航运 Wenz 环境噪声谱级 $NL_0(12\text{ kHz}) \approx 52\text{ dB re } 1\,\mu\text{Pa}^2/\text{Hz}$，带内总噪声 $NL_1 = 52 + 10\log_{10}(4000) = 88.0\text{ dB}$）：

$$
TL(5\text{ km}, 12\text{ kHz}) = 55.48 + 1.65 \times 5.0 = \mathbf{63.73\text{ dB}}
$$

$$
\text{SNR}_{12\text{k}} = SL - TL - NL_1 = 185.0 - 63.73 - 88.0 = \mathbf{+33.27\text{ dB}} \quad (\text{高裕度闭合 QPSK/OFDM 约 } 4\text{–}6\text{ kbps})
$$

   - **$50\text{ kHz}$ 链路**（即便热/海况谱级略低 $NL_0(50\text{ kHz}) \approx 42\text{ dB}$，取 $B_2 = 20\text{ kHz}$ 则带内总噪声 $NL_2 = 42 + 43.0 = 85.0\text{ dB}$）：

$$
TL(5\text{ km}, 50\text{ kHz}) = 55.48 + 17.47 \times 5.0 = 55.48 + 87.35 = \mathbf{142.83\text{ dB}}
$$

$$
\text{SNR}_{50\text{k}} = 185.0 - 142.83 - 85.0 = \mathbf{-42.83\text{ dB}} \quad (\text{信号彻底淹没在海洋背景噪声下 42 dB!})
$$

要想在 $50\text{ kHz}$ 把这 $79.1\text{ dB}$ 吸收差距硬顶回来，需要把发射声功率放大 $10^{7.91} \approx 8100\text{ 万倍}$（换能器周围海水早已空化沸腾！）。这从物理上锁死了水声通信著名的**“距离 × 速率乘积天花板”**（实用极限通常在 **$40\text{–}100\text{ km}\cdot\text{kbps}$** 量级：$10\text{ km}$ 只能跑几 kbps，要跑 $50\text{ kbps}$ 距离就必须缩回 $1\text{ km}$ 以内）[1][5]。

---

## 3 跨层协议栈重构：为什么陆地 OFDM、CSMA/CA 与 TCP 在水下全线崩溃？（L2→L4）

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ 海面跨介质锚定/无人艇网关 (Surface Gateway: RF/Iridium 卫星 ◄──► 水下声学头) │
└───────────────────────────────▲──────────────────────────────────────────────┘
                                │ L2/L3 长时延声学骨干 (JANUS STANAG 4748 / TDMA)
                                │ (仅走稀疏状态摘要、AUV 导航信标与控制指令)
┌───────────────────────────────┴──────────────────────────────────────────────┐
│ 海底观测节点网 (锚定温盐/管线泄漏声发射节点)  ◄══[近距 15m 蓝绿光 20 Mbps]══► AUV 巡航数据骡子│
│  └── 无 GNSS 融合定位: 捷联惯导 INS + 多普勒计程仪 DVL 底跟踪 + USBL/LBL 声学基线修正 │
└──────────────────────────────────────────────────────────────────────────────┘
```

1. **物理层（L1）：宽带多普勒时间尺度压缩（非简单频移！）**
   陆地高铁 $360\text{ km/h}$（$100\text{ m/s}$）相对光速的多普勒因子仅 $v/c = 3.3 \times 10^{-7}$；而水下机器人（AUV）仅以 **$v = 3.0\text{ m/s}$** 慢速巡航，相对声速 $1500\text{ m/s}$ 的多普勒因子就高达 **$\Delta = v/c = 2.0 \times 10^{-3}$（比高铁蜂窝恶劣 $6000\times$！）**。且水声信号带宽与载频处于同一数量级（非窄带条件，带宽载频比 $B/f_c \sim 0.3\text{–}0.5$），多普勒效应不是所有子载波平移同一个 $\Delta f$，而是整个时域波形被重采样压缩/拉伸 $s\big((1+\Delta)t\big)$——直接破坏 OFDM 子载波正交性引发严重载波间干扰（ICI）。因此水声 OFDM 接收机必须先用前导线性调频（LFM）脉冲精确估计尺度因子 $\hat{\Delta}$ 做**宽带多速率重采样还原**，再用稀疏压缩感知信道估计对抗长达 $20\text{–}100\text{ ms}$ 的海面海底多径回波扩展 [1]；异构厂商互通则采用北约公开标准 **JANUS（STANAG 4748，$11.52\text{ kHz}$ 中心频段跳频 FSK）** 作为水下“公共握手语” [6]。

2. **MAC 与传输层（L2/L3）：$0.67\text{ s/km}$ 传播延迟击穿 RTS/CTS 与停等 ARQ**
   在 $3\text{ km}$ 水声链路上，单向传播就要 **$2.0\text{ s}$**：
   - 若照搬 Wi-Fi 的 CSMA/CA（载波侦听 + RTS/CTS 四次握手）：节点 A 侦听信道空闲时，节点 B $1.5\text{ 秒}$ 前发出的声波还在半路水中游，载波侦听完全失明；而发一个 $20\text{ B}$ 数据包（传输耗时 $40\text{ ms}$）若先做 RTS-CTS-DATA-ACK 往返，光在水中等回音就要白耗 **$8.0\text{ s}$**，信道利用率跌破 $0.5\%$！水下 MAC 必须摒弃高频握手，改用基于精密授时的 **时隙预约 TDMA（将传播时延纳入时隙交叠调度，即在回音路上流水线并发发包）** 或长前导码唤醒；
   - 若照搬标准 TCP：往返数秒延迟加声信道突发高误包（$\text{PER} \sim 5\%\text{–}20\%$）会被 TCP 拥塞控制误判为路由器队列溢出，拥塞窗口永久锁死在最小值。水下可靠传输普遍采用**无连接喷泉码 / 随机线性网络编码（RLNC）前向纠错（FEC）+ 选择性块确认（Block Selective Repeat）**，并用 **AUV 数据骡子（Data Mule）** 定期巡游至海底节点 $10\text{–}20\text{ m}$ 视距内开启 $450/520\text{ nm}$ 蓝绿光 Modem 秒级抽走 GB 级高清声呐/视频日志 [2]。

3. **水下无 GNSS 导航定位架构（L4/L5）**：
   AUV 下潜后靠光纤/MEMS 捷联惯导（INS）积分推算位姿，纯 INS 位置误差按时间二次方发散；工程标配在机腹加装四波束 **多普勒计程仪（Doppler Velocity Log, DVL）** 对海底发射高频声束测对地三维速度，将无界漂移压制为**航程的 $0.1\%\text{–}0.5\%$**（走 $10\text{ km}$ 漂移 $10\text{–}50\text{ m}$），再定期通过母船水下 **超短基线（USBL，单换能器多阵元相位差测向 + 往返测距）** 或海底预置 **长基线信标阵（LBL，米级绝对精度）** 做扩展卡尔曼滤波/因子图位置闭环修正。

---

## 4 真实失效边界与海洋工程代价

1. **水声发射百倍收发功耗不对称与海洋哺乳动物生态红线**：
   水声 Modem 待机接收仅耗电 $0.1\text{–}0.5\text{ W}$，而驱动压电换能器做 $5\text{ km}$ 声学发射瞬时电功率高达 **$20\text{–}60\text{ W}$**（收发功耗比超过 $100:1$，与陆地 BLE 收发相当的特性完全相反！），任何路由环路或重传风暴都会迅速抽干海底电池。此外，大于 $180\text{–}195\text{ dB re } 1\,\mu\text{Pa}$ 的中频强声脉冲位于海豚、喙鲸听觉敏感带，近距离连续发射可能损伤海洋哺乳动物听觉或导致搁浅，在海洋保护区受严格环评声源级与占空比管制。
2. **鼓虾（Snapping Shrimp）脉冲噪声与螺旋桨空化淹没浅海信道**：
   在温暖浅海礁石与养殖网箱区，成千上万只枪虾（鼓虾）闭合巨螯产生空化气泡溃灭冲击波，形成频谱一路延伸到 $200\text{ kHz}$ 的强烈**非高斯重尾脉冲噪声（$\alpha$-稳定分布）**——按高斯白噪声最优设计的最小二乘均衡器与维特比软译码器误码率会急剧恶化，接收前端必须引入非线性中值限幅（Blanking/Clipping）或 Huber 鲁棒度量译码。
3. **近岸浑浊水体与阳光散射废掉蓝绿光链路**：
   清澈大洋（Jerlov I 类水，衰减系数 $c_{\text{opt}} \approx 0.05\text{ m}^{-1}$）中蓝绿激光可通达 $50\text{–}100\text{ m}$；但到了河口港口浑浊水体（$c_{\text{opt}} \ge 1.5\text{–}2.5\text{ m}^{-1}$），由 Beer-Lambert 定律 $e^{-c_{\text{opt}} d}$ 可知仅前进 **$10\text{ m}$** 光强就衰减 $e^{-20} \approx 2 \times 10^{-9}$（$-87\text{ dB}$）且脉冲因多重前向散射被严重拉宽，白昼浅水区还会让太阳下行背景光直接使单光子雪崩二极管（SPAD）/光电倍增管（PMT）饱和致盲。浑浊港区 AUV 对接必须预留 $200\text{–}500\text{ kHz}$ 高频近距声学或水下湿插拔/电感耦合兜底通道。

---

## 参考文献

[1] M. Stojanovic and J. Preisig, "Underwater Acoustic Communication Channels: Propagation Models and Statistical Characterization," *IEEE Communications Magazine*, vol. 47, no. 1, pp. 84–89, Jan. 2009.
[2] Z. Zeng, S. Fu, H. Zhang, Y. Dong, and J. Cheng, "A Survey of Underwater Optical Wireless Communications," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 1, pp. 204–237, Firstquarter 2017.
[3] K. V. Mackenzie, "Nine-term equation for sound speed in the oceans," *Journal of the Acoustical Society of America*, vol. 70, no. 3, pp. 807–812, Sep. 1981.
[4] R. J. Urick, *Principles of Underwater Sound*, 3rd ed., New York, NY, USA: McGraw-Hill, 1983.
[5] M. Stojanovic, "On the relationship between capacity and distance in an underwater acoustic communication channel," *ACM SIGMOBILE Mobile Computing and Communications Review*, vol. 11, no. 4, pp. 34–43, Oct. 2007.
[6] J. Potter, J. Alves, D. Green, G. Zappa, I. Nissen, and K. McCoy, "The JANUS underwater communications standard," in *Proc. Underwater Communications and Networking (UComms)*, Sestri Levante, Italy, Sep. 2014, pp. 1–4 (NATO STANAG 4748).
