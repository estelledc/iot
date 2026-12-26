---
schema_version: '1.0'
id: indoor-positioning-survey
title: 室内定位技术综述
layer: 7
content_type: survey
difficulty: beginner
reading_time: 26
prerequisites:
  - uwb-positioning
  - ble-direction-finding-aoa-aod
tags:
  - 室内定位
  - UWB
  - BLE AoA
  - WiFi RTT
  - VLP
  - 融合定位
  - Channel Sounding
---
# 室内定位技术综述

全球导航卫星系统（GNSS）卫星距离地表约 $20{,}200\text{ km}$，到达地面空旷处的接收功率已微弱至 $-130\text{ dBm}$ 量级；一旦进入大型商场、地下车库、医院病房或重型钢结构智能工厂，钢筋混凝土楼板附加 $25\text{–}40\text{ dB}$ 穿透衰减直接掐断卫星直视信号，残余衍射波在金属货架与玻璃幕墙间多次反射，可产生数十米的伪距偏移。

室内定位系统（Indoor Positioning System, IPS）没有“一种技术包打天下”的银弹：商场顾客手机寻车只能复用现有 Wi-Fi AP 与蓝牙信标（零额外终端硬件，接受 $1\text{–}3\text{ m}$ 误差），而立体仓库高速穿梭的自动导引车（AGV）和汽车总装线扭矩扳手防错则要求 $< 10\text{–}20\text{ cm}$ 的确定性分米级边界与 $< 50\text{ ms}$ 更新延迟 [1][2]。理解室内定位选型，本质上是算清**接收信号强度（RSSI）**、**精细往返飞行时间（Wi-Fi FTM RTT）**、**天线阵列载波相位差（BLE AoA）**与**超宽带双边双向测距（UWB DS-TWR）**四套底层物理测量方程的误差放大系数与硬件部署代价。

---

## 1 四大物理层定位方程推导与手算算例

### 1.1 RSSI 对数距离路径损耗与距离误差指数放大

任何蓝牙信标（iBeacon）、Wi-Fi 网卡或 Zigbee 节点无需专门测距硬件就能直接读取接收信号强度指示（RSSI）。自由空间与室内阴影衰落下的**对数距离路径损耗模型（Log-Distance Path Loss Model）**为：

$$P_r(d) = P_r(d_0) - 10 n \log_{10}\left(\frac{d}{d_0}\right) + X_\sigma, \qquad X_\sigma \sim \mathcal{N}(0, \sigma_{\text{dB}}^2)$$

其中 $d_0 = 1.0\text{ m}$ 为参考距离，$P_r(d_0)$ 为 $1\text{ m}$ 处标定接收功率（单位：$\text{dBm}$），$n$ 为环境路径损耗指数（开阔展厅约 $2.0\text{–}2.2$，办公隔断与仓储货架约 $2.5\text{–}3.5$），$X_\sigma$ 为零均值高斯对数正态阴影衰落（单位：$\text{dB}$，室内人体走动与多径相消使标准差通常高达 $\sigma_{\text{dB}} = 3\text{–}6\text{ dB}$）。

忽略未知噪声项反解最大似然距离估计 $\hat{d}$：

$$\hat{d} = d_0 \cdot 10^{\frac{P_r(d_0) - P_r(d)}{10 n}}$$

对 $P_r(d)$ 求一阶泰勒展开误差传播，测距标准差 $\sigma_d$ 与真实距离 $d$ 成**线性正比放大**：

$$\sigma_d \approx \left|\frac{\partial \hat{d}}{\partial P_r}\right| \sigma_{\text{dB}} = \frac{\ln 10}{10 n} \, \sigma_{\text{dB}} \cdot d$$

**手算算例**：某仓库 BLE 信标标定 $P_r(1\text{ m}) = -59.0\text{ dBm}$，环境指数 $n = 2.5$，多径与人体遮挡起伏 $\sigma_{\text{dB}} = 4.0\text{ dB}$。当推车位于真实距离 $d = 10.0\text{ m}$ 处时，理想均值为 $-59.0 - 25\log_{10}(10) = -84.0\text{ dBm}$；一旦工人身体挡住视线引起 $-4.0\text{ dB}$ 衰落（实测 $P_r = -88.0\text{ dBm}$），解算距离直接跳变为：

$$\hat{d} = 1.0 \times 10^{\frac{-59.0 - (-88.0)}{25.0}} = 10^{1.16} = \mathbf{14.45\text{ m}}$$

仅仅 $4\text{ dB}$ 的正常波动就在 $10\text{ m}$ 处制造了 **$+4.45\text{ m}$** 的测距偏差（理论一阶标准差 $\sigma_d \approx \frac{2.3026}{25} \times 4.0 \times 10.0 = 3.68\text{ m}$）。因此纯 RSSI 几何三边定位在室内基本不可用，经典系统 **RADAR**（Bahl & Padmanabhan, *IEEE INFOCOM*, 2000）改走**位置指纹匹配（Fingerprinting）**——离线按网格采集多 AP 信号强度向量建库，在线用 $k$-近邻（kNN）或概率匹配把误差压回 $2\text{–}4\text{ m}$，代价是展柜陈设一变或 AP 换位置就得重采指纹库 [3][4]。

---

### 1.2 Wi-Fi IEEE 802.11mc FTM 精细定时往返测距（RTT）

为摆脱功率衰落的不可靠性，`IEEE Std 802.11mc-2016`（现已并入 `IEEE Std 802.11-2020`）定义了**精细定时测量（Fine Timing Measurement, FTM）**协议，无需手机与 AP 时钟预先同步，通过记录四次硬件时间戳测量电磁波双程飞行时间（RTT）[5]：

1. AP（Responder）在本地时刻 $t_1$ 发出 FTM 帧，手机（Initiator）在手机时钟 $t_2$ 捕获帧到达时刻；
2. 手机经过内部协议栈与射频收发切换周转时间后，在手机时钟 $t_3$ 回传 ACK 确认帧，AP 在本地时刻 $t_4$ 捕获到达时刻；
3. AP 在下一帧将 $(t_1, t_4)$ 带回给手机，手机扣除自身内部停留时长 $(t_3 - t_2)$ 求得双程净飞行时间与距离：

$$\text{RTT} = (t_4 - t_1) - (t_3 - t_2), \qquad \hat{d} = \frac{c \cdot \text{RTT}}{2}$$

其中光速 $c \approx 0.29979\text{ m/ns}$（即**时间每偏 $1\text{ ns}$，单程距离误差约 $15\text{ cm}$**）。

**物理带宽分辨率边界手算**：接收机在室内多径簇中能否把“最短直视首达径”与“墙壁反射晚到 $2\text{ m}$ 的多径”剥离开，受限于信号带宽 $B$ 决定的时间分辨极限 $\Delta \tau \approx \frac{1}{B}$（对应空间径差分辨力 $\Delta d = \frac{c}{2B}$）：
- $20\text{ MHz}$ 窄带 Wi-Fi：$\Delta d = \frac{3\times 10^8}{2 \times 20\times 10^6} = \mathbf{7.50\text{ m}}$（直视径与墙面反射径完全糊成一团峰，误差数米）；
- $80\text{ MHz}$ 信道（Wi-Fi 5/6 主流）：$\Delta d = \frac{3\times 10^8}{2 \times 80\times 10^6} = \mathbf{1.875\text{ m}}$（结合超分辨率首径搜索与多帧平均，商用实测精度落入 $1\text{–}2\text{ m}$）；
- $320\text{ MHz}$ 超宽信道（Wi-Fi 7 / IEEE 802.11be）：$\Delta d = \mathbf{0.469\text{ m}}$，具备冲击亚米级的物理基础，但仍需标定不同品牌手机射频前端滤波器固定的纳秒级硬件群时延偏置。

---

### 1.3 BLE 5.1 到达角（AoA）天线阵列相位差几何

Bluetooth SIG 在 **Bluetooth Core Specification 5.1（2019）** 中引入测向功能（Direction Finding）[6]：资产标签只配单根低成本天线和一颗纽扣电池，在广播包 CRC 之后追加一段全 `1` 不加扰的纯正弦**恒定单音扩展（Constant Tone Extension, CTE，$16\text{–}160\ \mu\text{s}$）**；安装在天花板上的定位基站配备多阵元天线阵列，通过高速射频开关以 $1\text{–}2\ \mu\text{s}$ 时隙轮流切换各阵元采集正交 IQ 相位（其中参考天线周期性重采以剥离收发本振频偏引起的线性相位旋转）。

对间距为 $d$ 的均匀线阵（ULA），设载波波长为 $\lambda = c / f_c$，远场平面波入射方向与阵列法线夹角为 $\theta \in (-\pi/2, \pi/2)$，相邻阵元的空间波程差为 $\Delta r = d \sin\theta$，对应载波相位差 $\Delta \psi$（单位：$\text{rad}$）：

$$\Delta \psi = \frac{2\pi d \sin\theta}{\lambda} \implies \theta = \arcsin\left(\frac{\lambda \cdot \Delta \psi}{2\pi d}\right)$$

**空间防混叠约束**：相位测量主值区间为 $[-\pi, \pi)$，为使任意入射角 $\theta \in [-90^\circ, +90^\circ]$ 都不发生 $2\pi$ 整周模糊，必须满足 $\frac{2\pi d}{\lambda} \le \pi \implies \mathbf{d \le \frac{\lambda}{2}}$。

**手算算例**：蓝牙信道中心频率 $f_c = 2.440\text{ GHz}$，波长 $\lambda = \frac{3.0\times 10^8}{2.440\times 10^9} = 0.12295\text{ m} \approx 12.30\text{ cm}$，故阵元间距上限 $\lambda/2 = 6.15\text{ cm}$，工程设计取 $d = 6.00\text{ cm} = 0.060\text{ m}$。
1. 基站剥离频偏斜率后测得相邻阵元相位差 $\Delta \psi = +1.533\text{ rad}$（$87.8^\circ$），解算入射俯仰角：

    $$\sin\theta = \frac{0.12295 \times 1.533}{2\pi \times 0.060} = \frac{0.18848}{0.37699} = 0.5000 \implies \theta = \mathbf{30.0^\circ}$$

2. 若基站吸顶安装净高 $H = 4.00\text{ m}$，标签离地 $h_{\text{tag}} = 1.00\text{ m}$（垂直高差 $\Delta H = 3.00\text{ m}$），则标签相对基站正下方的水平投影距离为 $x = \Delta H \tan 30.0^\circ = 3.00 \times 0.5774 = \mathbf{1.73\text{ m}}$。
3. **远距角误差发散边界**：若天花板金属风管多径反射引入 $\delta\theta = 5^\circ$（$0.0873\text{ rad}$）的测角偏差，在基站正下方（$\theta \approx 0^\circ$）水平偏移仅 $\Delta H \tan 5^\circ = \mathbf{0.26\text{ m}}$；但当标签走到水平距离 $9.0\text{ m}$ 远处（$\theta \approx 71.6^\circ$）时，水平位置误差按 $\Delta H \sec^2\theta \cdot \delta\theta = 3.0 \times 10.0 \times 0.0873 = \mathbf{2.62\text{ m}}$ 急剧发散！这决定了 BLE AoA 基站必须按净高的 $2\text{–}3$ 倍（约 $8\text{–}15\text{ m}$ 网格）密集吸顶布设。

（此外，**Bluetooth Core Specification 6.0（2024）** 新增了 **Channel Sounding（信道探测）** [7]，在 $2.4\text{ GHz}$ 全频段跨最高 72 个物理信道测量双端相位斜率 $\Delta \phi / \Delta f$ 实现基于相位的测距 PBR，并叠加 RTT 往返时间交叉检验以防御中继放大攻击，在单天线手机生态中把蓝牙测距推进到亚米级。）

---

### 1.4 UWB IEEE 802.15.4z 双边双向测距（DS-TWR）消除晶振频偏推导与手算

超宽带（UWB，`IEEE Std 802.15.4z-2020`）使用带宽 $\ge 500\text{ MHz}$ 的纳秒级窄脉冲（时间分辨力 $\le 2\text{ ns}$，空间多径分辨力 $30\text{ cm}$，结合前导码首径能量阈值检测可达厘米级定时）[8]。但在硬件上，低成本标签与基站各自搭载独立石英晶振，标称频率偏差容限通常为 **$\pm 20\text{ ppm}$（$2 \times 10^{-5}$）**。

#### 为什么单边双向测距（SS-TWR）会被晶振频偏彻底毁掉？

设标签 A 与基站 B 的真实时钟倍率分别为 $k_A = 1 + e_A$ 和 $k_B = 1 + e_B$，真实单程飞行时间为 $T_{\text{prop}}$。若只做一轮往返（A 发 Poll $\to$ B 经真实延迟 $T_{\text{replyB}}$ 回 Resp $\to$ A 收），A 用本地时钟测得 $\hat{T}_{\text{roundA}} = k_A (2 T_{\text{prop}} + T_{\text{replyB}})$，B 把自己本地定时的回复延迟 $\hat{T}_{\text{replyB}} = k_B T_{\text{replyB}}$ 填在报文里发给 A。A 直接相减除以 2：

$$\hat{T}_{\text{prop}}^{\text{SS}} = \frac{\hat{T}_{\text{roundA}} - \hat{T}_{\text{replyB}}}{2} = T_{\text{prop}} + e_A T_{\text{prop}} + \frac{1}{2}(e_A - e_B) T_{\text{replyB}}$$

看最后一项 $\frac{1}{2}(e_A - e_B) T_{\text{replyB}}$：电磁波飞 $15\text{ m}$ 只需 $50\text{ ns}$，而 MCU 从中断唤醒、组包到启动射频发射的周转时间 $T_{\text{replyB}}$ 长达数百微秒（$5\times 10^5\text{ ns}$，比飞行时间大 **一万倍**）！$10^{-5}$ 量级的晶振频差乘上百微秒周转时间，直接产生十纳秒级（**数米级**）测距巨差！

#### 非对称双边双向测距（Asymmetric DS-TWR）代数相消推导

Neirynck 等人（WPNC 2016）推导并被 UWB 芯片（如 DW1000/DW3000）广泛采用的三帧非对称 DS-TWR 协议 [9]，只需在 B 回复 Resp 后，由 A 经过任意周转延迟 $T_{\text{reply2}}$ 再补发第 3 帧 Final：
- 第一轮往返（A 计时）：$\hat{T}_{\text{round1}} = k_A (2 T_{\text{prop}} + T_{\text{reply1}})$，以及 A 的第二次回复周转 $\hat{T}_{\text{reply2}} = k_A T_{\text{reply2}}$；
- 第二轮往返（B 计时）：B 的第一次回复周转 $\hat{T}_{\text{reply1}} = k_B T_{\text{reply1}}$，以及 $\hat{T}_{\text{round2}} = k_B (2 T_{\text{prop}} + T_{\text{reply2}})$。

用这四个带各自晶振偏差的实测计数值构造比值估计器：

$$\hat{T}_{\text{prop}}^{\text{DS}} = \frac{\hat{T}_{\text{round1}} \hat{T}_{\text{round2}} - \hat{T}_{\text{reply1}} \hat{T}_{\text{reply2}}}{\hat{T}_{\text{round1}} + \hat{T}_{\text{round2}} + \hat{T}_{\text{reply1}} + \hat{T}_{\text{reply2}}}$$

**把 $k_A, k_B$ 代入分子展开验证奇迹般的相消过程**：

$$\begin{aligned}
\text{分子} &= k_A k_B \Big[(2 T_{\text{prop}} + T_{\text{reply1}})(2 T_{\text{prop}} + T_{\text{reply2}}) - T_{\text{reply1}} T_{\text{reply2}}\Big] \\
&= k_A k_B \Big[4 T_{\text{prop}}^2 + 2 T_{\text{prop}} T_{\text{reply1}} + 2 T_{\text{prop}} T_{\text{reply2}}\Big] \\
&= k_A k_B \cdot T_{\text{prop}} \Big[(2 T_{\text{prop}} + T_{\text{reply1}}) + (2 T_{\text{prop}} + T_{\text{reply2}}) + T_{\text{reply1}} + T_{\text{reply2}}\Big] \\
&= k_A k_B \cdot T_{\text{prop}} \Big(T_{\text{round1}} + T_{\text{round2}} + T_{\text{reply1}} + T_{\text{reply2}}\Big)
\end{aligned}$$

再看分母：$k_A(T_{\text{round1}} + T_{\text{reply2}}) + k_B(T_{\text{round2}} + T_{\text{reply1}})$。当 $k_A = 1 + e_A, k_B = 1 + e_B$ 且 $|e_A|, |e_B| \ll 1$ 时，高达数百微秒的 $T_{\text{reply1}} T_{\text{reply2}}$ 乘积项在分子中**一分不剩地精确抵消**，甚至不需要强制两轮回复时间相等（$T_{\text{reply1}} \neq T_{\text{reply2}}$ 照样成立）！残余相对误差严格塌缩至晶振偏差本身与微小飞行时间 $T_{\text{prop}}$ 的乘积：

$$\hat{T}_{\text{prop}}^{\text{DS}} \approx T_{\text{prop}} \left(1 + \frac{e_A + e_B}{2}\right)$$

#### 完整数字对比手算算例

设定真实物理距离 $d = 15.000\text{ m}$，真空/空气光速 $c = 0.299792\text{ m/ns}$，故真实单程飞行时间 **$T_{\text{prop}} = 50.0347\text{ ns}$**。
设 B 回复耗时 $T_{\text{reply1}} = 400{,}000.0\text{ ns}$（$400\ \mu\text{s}$），A 第二步回复耗时 $T_{\text{reply2}} = 600{,}000.0\text{ ns}$（$600\ \mu\text{s}$，严重非对称）；标签晶振偏快 $e_A = +20\text{ ppm}$（$k_A = 1.000020$），基站晶振偏慢 $e_B = -10\text{ ppm}$（$k_B = 0.999990$）：

1. **双方芯片寄存器读出的四个本地计数值**：
    - $\hat{T}_{\text{round1}} = 1.000020 \times (100.0694 + 400{,}000.0) = 400{,}108.0714\text{ ns}$
    - $\hat{T}_{\text{reply1}} = 0.999990 \times 400{,}000.0 = 399{,}996.0000\text{ ns}$
    - $\hat{T}_{\text{reply2}} = 1.000020 \times 600{,}000.0 = 600{,}012.0000\text{ ns}$
    - $\hat{T}_{\text{round2}} = 0.999990 \times (100.0694 + 600{,}000.0) = 600{,}094.0684\text{ ns}$
2. **若用单边 SS-TWR 解算**：

    $$\hat{T}_{\text{prop}}^{\text{SS}} = \frac{400{,}108.0714 - 399{,}996.0000}{2} = 56.0357\text{ ns} \implies \hat{d}_{\text{SS}} = \mathbf{16.799\text{ m}}$$

    **测距误差高达 $+1.799\text{ m}$**，厘米级定位彻底破产！
3. **改用非对称 DS-TWR 公式解算**：
    - 分子 $= 400{,}108.0714 \times 600{,}094.0684 - 399{,}996.0000 \times 600{,}012.0000 = 240{,}102{,}484{,}872.6 - 240{,}002{,}399{,}952.0 = 100{,}084{,}920.6\text{ ns}^2$
    - 分母 $= 400{,}108.0714 + 600{,}094.0684 + 399{,}996.0000 + 600{,}012.0000 = 2{,}000{,}210.14\text{ ns}$
    - $\hat{T}_{\text{prop}}^{\text{DS}} = \frac{100{,}084{,}920.6}{2{,}000{,}210.14} = \mathbf{50.0372\text{ ns}} \implies \hat{d}_{\text{DS}} = \mathbf{15.0007\text{ m}}$
    晶振频偏残余误差从 $+1.799\text{ m}$ 直接暴跌至 **$+0.7\text{ mm}$（亚毫米级）**！这正是 UWB 无需昂贵原子钟、仅靠廉价石英晶振就能实现 $10\text{ cm}$ 级测距的数学基石。

---

## 2 主流室内定位路线全景工程对照

| 核心维度 | UWB (`IEEE 802.15.4z-2020`) | BLE 5.1 AoA / 6.0 CS | Wi-Fi FTM RTT (`802.11-2020`) | 可见光定位（VLP） | 无源 UHF RFID (`ISO 18000-63`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **物理观测值** | 纳秒脉冲飞行时间 ToF / TDoA | 阵列载波相位差 AoA；6.0 多频相位 PBR+RTT | $20\text{–}320\text{ MHz}$ OFDM 双程 RTT | 高频调制 LED 光斑图像投影 / 光电 PD | 反向散射过门读取 / 载波相位 |
| **典型实测精度** | LOS **$10\text{–}30\text{ cm}$**；弱 NLOS $0.4\text{–}1.0\text{ m}$ | AoA 开阔 **$0.5\text{–}1.2\text{ m}$**；复杂区 $1.5\text{–}3\text{ m}$ | $80\text{ MHz}$ 下 **$1.0\text{–}2.5\text{ m}$** | 相机直视灯具下 **$10\text{–}50\text{ cm}$** | 门禁级 $1\text{–}3\text{ m}$（合成孔径移动盘点可达分米级） |
| **单基站有效半径** | $20\text{–}40\text{ m}$ | AoA 吸顶高差 $2\text{–}3$ 倍（$8\text{–}15\text{ m}$） | $25\text{–}40\text{ m}$（复用企业级 AP） | 仅限灯具光锥直视覆盖区 | $3\text{–}10\text{ m}$ |
| **标签终端功耗** | DS-TWR 双向收发约数十 mW；下行/上行 TDoA 单发极省电 | 极低（纽扣电池广播数年） | 高（手机 Wi-Fi 扫描与帧交互耗电显著） | 高（若用手机前置摄像头连续拍顶灯） | **零电池**（射频能量采集唤醒） |
| **防中继安全测距** | **原生硬件支持**（加密脉冲序列 STS） | BLE 5.1 AoA 不防中继；**BLE 6.0 CS 支持 PBR+RTT 防中继** | 传统帧无物理层防早峰保护 | 光不穿墙，具备天然房间物理隔离 | 无安全测距能力 |
| **首选工程场景** | 工业 AGV 闭环导引、无钥匙汽车数字钥匙、危化厂人员安全围栏 | 医院输液泵/轮椅资产追踪、人员工牌定位 | 机场/大型商场顾客手机室内导航 | 强电磁敏感手术室、博物馆展柜导览 | 服装/仓储托盘出入库批量过门核验 |

---

## 3 L4–L6 多传感器紧耦合滤波、防中继安全与失效降级

### 3.1 非视距（NLOS）拒止与 UWB + IMU 紧耦合状态机

在仓库金属货架巷道内，直视路径一旦被叉车钢叉彻底挡死，UWB 脉冲仅剩绕射或货架反射径，飞行时间必定出现**单向正偏置（Positive Bias，$+0.5\text{–}3.0\text{ m}$）**；若直接送入最小二乘三边解算，定位轨迹会猛烈跳变撞向货架。工业级定位引擎在 L4/L5 边缘侧执行**误差状态扩展卡尔曼滤波（ES-EKF）紧耦合** [10]：

1. **高频航迹预测（$100\text{–}200\text{ Hz}$）**：由车载里程计/轮速计或穿戴式六轴惯性测量单元（IMU，如果是行人足部挂载则结合零速更新 ZUPT）积分递推短时位置与姿态协方差矩阵 $\mathbf{P}_{k|k-1}$；
2. **新息马氏距离门限剔除（Chi-Square Innovation Gating）**：每收到单个基站 $i$ 发回的原始测距值 $z_i$（无需凑齐 4 个基站也能单边更新！），计算预测距离残差（新息）$\nu_i = z_i - \|\hat{\mathbf{p}}_{k|k-1} - \mathbf{p}_{\text{anchor}, i}\|_2$ 以及结合首径功率与总接收功率差值（$P_{\text{total}} - P_{\text{FP}} > 6\text{ dB}$ 提示严重 NLOS）动态膨胀后的测量方差 $R_i$；若归一化新息平方 $\frac{\nu_i^2}{S_i} > \gamma_{\chi^2}$（如 $99\%$ 置信度卡方门限），直接将该条多径污染测距判为离群值丢弃或降权为 Cauchy 鲁棒核；
3. **几何精度因子（GDOP）退化保护与断链降级**：当可见 LOS 基站跌至 $< 2$ 个或 $\text{GDOP} > 6.0$ 超过 $3\text{ s}$ 时，AGV 定位模块从 `UWB_TIGHT_FUSED` 降级为 `DEAD_RECKONING_HOLD`（纯轮速+IMU/激光反光板局部推算，同时下发限速指令将 AGV 车速压半）；若航迹推算累计不确定椭球长半轴超过巷道安全间隙（如 $> 0.25\text{ m}$）仍未恢复锚点锁定，立即切入 `SAFE_STOP` 驻车报警，严禁盲开。

### 3.2 L6 安全合规：物理层防中继攻击（STS）与轨迹隐私边界

- **无钥匙进入中继/早峰注入攻击防护**：在早期 `IEEE 802.15.4a` 确定性前导码下，窃贼可在车主口袋与车门之间架设双端中继器或提前猜测确定性脉冲相位注入伪造“早到峰（Ghost Peak）”，把 $30\text{ m}$ 外的车钥匙伪装成 $1\text{ m}$ 内拉开车门。`IEEE Std 802.15.4z-2020` 引入基于 AES-128 确定性随机比特生成器（DRBG）同步生成的**加扰时间戳序列（Scrambled Timestamp Sequence, STS）**——每个脉冲的极性对外部攻击者完全不可预测，提前盲猜注入的能量无法通过相关峰累加检验，彻底封死物理层缩短距离攻击 [8]。
- **人员连续轨迹隐私合规**：商场顾客手机 MAC 地址若固定不变，被动嗅探探针即可跨日拼出个人消费动线。现代 iOS/Android 已强制启用扫描期随机化 MAC 地址，因此被动 Wi-Fi/BLE 嗅探已无法跨会话追踪个体；企业内部员工工牌/医院定位系统依据《个人信息保护法》与 GDPR 最小必要原则，必须实施**边缘区域事件脱敏**（正常工况仅上报区域人数统计或“离岗超限事件”，紧急呼救 SOS 或火警清点态才解锁个体实时坐标流，且历史明细轨迹设定 $7\text{–}30$ 天自动滚动覆写销毁）。

---

## 参考文献

[1] F. Zafari, A. Gkelias, and K. K. Leung, "A Survey of Indoor Localization Systems and Technologies," *IEEE Communications Surveys & Tutorials*, vol. 21, no. 3, pp. 2568–2599, Thirdquarter 2019.
[2] Y. Gu, A. Lo, and I. Niemegeers, "A Survey of Indoor Positioning Systems for Wireless Personal Networks," *IEEE Communications Surveys & Tutorials*, vol. 11, no. 1, pp. 13–32, First Quarter 2009.
[3] P. Bahl and V. N. Padmanabhan, "RADAR: An In-Building RF-Based User Location and Tracking System," in *Proc. IEEE INFOCOM*, Tel Aviv, Israel, Mar. 2000, vol. 2, pp. 775–784.
[4] S. He and S.-H. G. Chan, "Wi-Fi Fingerprint-Based Indoor Positioning: Recent Advances and Comparisons," *IEEE Communications Surveys & Tutorials*, vol. 18, no. 1, pp. 466–490, Firstquarter 2016.
[5] IEEE Std 802.11-2020, "IEEE Standard for Information Technology—Telecommunications and Information Exchange between Systems—Local and Metropolitan Area Networks—Specific Requirements—Part 11: Wireless LAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications (incorporating Fine Timing Measurement from 802.11mc-2016)," IEEE, Feb. 2021.
[6] Bluetooth SIG, "Bluetooth Core Specification Version 5.1 (Direction Finding Using Bluetooth Low Energy)," Jan. 2019.
[7] Bluetooth SIG, "Bluetooth Core Specification Version 6.0 (Bluetooth Channel Sounding)," Sep. 2024.
[8] IEEE Std 802.15.4z-2020, "IEEE Standard for Low-Rate Wireless Networks—Amendment 1: Enhanced Ultra Wideband (UWB) Physical Layers (PHYs) and Associated Ranging Techniques," IEEE, Aug. 2020.
[9] D. Neirynck, E. Luk, and M. McLaughlin, "An Alternative Double-Sided Two-Way Ranging Method," in *Proc. 13th Workshop on Positioning, Navigation and Communications (WPNC)*, Bremen, Germany, Oct. 2016, pp. 1–4.
[10] D. Dardari, P. Closas, and P. M. Djurić, "Indoor Tracking: Theory, Methods, and Technologies," *IEEE Transactions on Vehicular Technology*, vol. 64, no. 4, pp. 1263–1278, Apr. 2015.
[11] A. Alarifi et al., "Ultra Wideband Indoor Positioning Technologies: Analysis and Recent Advances," *Sensors*, vol. 16, no. 5, Art. no. 707, May 2016.
