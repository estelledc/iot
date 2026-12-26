---
schema_version: '1.0'
id: reconfigurable-wireless-powered-networks
title: 面向无线供能通信网络的全可重构架构
layer: 8
content_type: paper_reading
difficulty: frontier
reading_time: 20
prerequisites:
  - swipt-energy-harvesting
  - ris-intelligent-surface
  - ambient-iot-zero-energy
tags:
  - Wireless Powered Communication
  - Energy Harvesting
  - Reconfigurable Antenna
  - Ambient IoT
  - 可持续连接
target_paper:
  title: "A Unified Fully Reconfigurable Architecture for Wireless Powered Communication Networks"
  authors:
    - Bingxin Zhang
    - Yizhe Zhao
    - Kun Yang
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2607.07447v1
---
# 面向无线供能通信网络的全可重构架构

无线供能通信网络（Wireless Powered Communication Network, WPCN）试图彻底免除海量物联网传感器的换电池成本：节点先在下行链路把空中的射频电磁波整流成直流电，再用这笔微瓦级能量驱动上行发射机回传传感数据。然而，传统固定天线 WPCN 一走出实验室就会撞上一堵物理硬墙——**双重远近效应（Doubly Near-Far Problem）**与**非视距（NLoS）遮挡死区**。

Zhang、Zhao 与 Yang 在 `arXiv:2607.07447v1`（*A Unified Fully Reconfigurable Architecture for Wireless Powered Communication Networks*）中指出：过去把可重构智能表面（RIS）、流体天线（FAS）、可移动天线（MA）和夹捏天线（PASS）割裂开来单点修补，救活了下行供能却救不活微弱的上行回传，或者改好了小尺度多径却跨不过大尺度路损。论文首次把这四类空间可重构技术整合进同一套端到端闭环架构，覆盖“能量信标发射 → 传播环境塑形 → IoT 终端接收/发射 → 基站多用户接收”全链路。

---

## 1. 真问题：双重远近效应是如何把远端节点“饿死”的？

在经典的 **Harvest-then-Transmit（先采能、后发数）** 协议（Ju & Zhang, 2014）中，设传感器 $k$ 到混合接入点（或共址能量信标/基站）的距离为 $d_k$，路径损耗指数为 $\alpha$（室内有遮挡环境常取 $\alpha = 3 \sim 4$）：

1. **下行无线能量传输（WET）先挨一刀**：能量信标以功率 $P_{\text{PB}}$ 发射，到达节点的射频功率按 $P_k^{\text{RF}} \propto P_{\text{PB}} d_k^{-\alpha}$ 衰减；不仅如此，射频整流二极管存在约 $-22\sim -10\text{ dBm}$ 的物理导通死区，距离稍远或被货架挡住，输入功率跌破阈值，整流转换效率直接塌缩至接近 $0$；
2. **上行无线信息传输（WIT）再挨第二刀**：节点好不容易攒下微焦耳级电能，作为上行发射功率 $p_k \propto d_k^{-\alpha}$ 发回基站时，无线信道又乘上一次 $d_k^{-\alpha}$ 衰减。

两者相乘，基站端接收到的上行信噪比与距离呈 **$d_k^{-2\alpha}$ 级联崩塌**！当 $\alpha = 3$ 时，远端节点距离仅比近端节点远 **2 倍**（例如从 $2.5\text{ m}$ 拉到 $5\text{ m}$），下行采到的能量缩水为 $2^{-3} = 1/8$，上行到达基站的信号能量再缩水 $1/8$，端到端等效接收功率暴跌 **$1/64$（$-18.1\text{ dB}$）**。如果调度器最大化系统总吞吐量，会把几乎全部上行时隙分给近端节点，远端节点彻底饥饿断联；如果强行保公平（Common-Throughput），整个网络的吞吐量又会被最差的那颗遮挡节点拖垮到趋近于零。

---

## 2. 四维全可重构 WPCN 架构与物理层数学模型

`arXiv:2607.07447v1` 的核心思路是**按空间尺度分工**：用介质波导夹捏天线（PASS）和智能反射面（RIS）消灭**大尺度路径损耗与遮挡**，同时用终端流体天线（FAS）和基站可移动天线（MA）在亚波长尺度消灭**小尺度多径深衰落与多用户空间干扰**。

```mermaid
flowchart TB
    PB["能量信标 Power Beacon<br/>夹捏天线系统 PASS (波导位置 x_p)"] -- "下行 WET<br/>近场强 LoS 馈能" --> DEV["IoT 传感节点 k<br/>流体天线 FAS (端口位置 u_k)<br/>+ 非线性射频整流器"]
    PB -- "下行能量反射增强" --> RIS["可重构智能表面 RIS<br/>相移矩阵 Θ = diag(e^{jθ_m})"]
    RIS -- "绕障聚焦能量" --> DEV
    DEV -- "上行 WIT<br/>直达/散射信息流" --> BS["基站接收端 Base Station<br/>可移动天线阵列 MA (阵元坐标 r_n)"]
    DEV -- "上行信息反射重构" --> RIS
    RIS -- "辅助上行级联信道" --> BS
```

### 2.1 四个可重构自由度的物理分工

| 部署位置 | 可重构技术 | 受控物理状态量 | 解决的核心瓶颈 | 硬件实现形态 |
| :--- | :--- | :--- | :--- | :--- |
| **能量信标侧** | **夹捏天线（PASS）** | 介质波导上激活辐射点坐标 $\mathbf{x}_p \in [0, L_{\text{wg}}]$ | **大尺度距离衰减**：把电波沿低损介质波导送到终端头顶数米内再辐射，变远场 NLoS 为短距 LoS | 氟树脂介质波导杆 + 可控介质夹捏耦合块（NTT DOCOMO 原型） |
| **传播环境侧** | **智能超表面（RIS）** | $M$ 个反射单元相位向量 $\boldsymbol{\theta} = [\theta_1,\dots,\theta_M]^T \in [0,2\pi)^M$ | **非视距遮挡**：为死角节点人工合成虚拟视距级联反射路径，兼顾下行聚能与上行增信 | 印刷贴片阵列 + PIN 二极管/变容二极管电控移相 |
| **IoT 终端侧** | **流体天线（FAS）** | 终端微小孔径内激活端口位置 $u_k \in \mathcal{U}_k$（共 $N_{\text{port}}$ 个离散槽位） | **单射频链多径深衰落**：微型传感器装不下多天线 MIMO，靠液态金属或像素射频开关滑出衰落零点 | 镓铟共晶液态金属微流控通道，或紧密耦合可重构像素贴片 |
| **基站接收侧** | **可移动天线（MA）** | $N_{\text{BS}}$ 个接收阵元的二维/三维空间位置 $\mathbf{R} = [\mathbf{r}_1,\dots,\mathbf{r}_{N_{\text{BS}}}]$ | **上行多用户空间相关性**：主动移动阵元拉开多节点信道向量夹角，抬升最小奇异值 | 步进电机/MEMS 导轨在数个波长区域 $\mathcal{C}_r$ 内驱动阵元 |

### 2.2 Harvest-then-Transmit 时间分配与非线性整流方程

设单帧周期为 $T$（单位：$\text{s}$），分为两个连续阶段：
1. **下行能量采集阶段（时长 $\tau_0$）**：能量信标通过波导辐射点 $\mathbf{x}_p$ 发射恒定功率 $P_{\text{PB}}$，配合 RIS 下行相移 $\mathbf{\Theta}^{\text{DL}}$ 与终端 FAS 下行选定端口 $u_k^{\text{DL}}$。第 $k$ 个 IoT 节点天线端口截获的射频功率为：

$$
P_k^{\text{RF}} = P_{\text{PB}} \left| h_{k}^{\text{PASS}}(\mathbf{x}_p, u_k^{\text{DL}}) + \big(\mathbf{h}_{r,k}(u_k^{\text{DL}})\big)^H \mathbf{\Theta}^{\text{DL}} \mathbf{g}_{\text{PB},r}(\mathbf{x}_p) \right|^2
$$

其中波导内传输损耗远小于自由空间球面扩散（典型介质波导损耗约 $0.05 \sim 0.2\text{ dB/m}$）。

2. **非线性射频-直流（RF-to-DC）整流转换**：真实肖特基二极管整流电路绝非恒定效率 $\eta P_k^{\text{RF}}$——低输入时有导通死区，高输入时受反向击穿电压钳位进入饱和。采用经典的 **Boshkovska 非线性 Logistic 整流模型**：

$$
P_k^{\text{DC}}\big(P_k^{\text{RF}}\big) = \frac{\Psi_k\big(P_k^{\text{RF}}\big) - M_k \Omega_k}{1 - \Omega_k}, \quad \text{其中 } \Psi_k(P) = \frac{M_k}{1 + \exp\big(-a_k(P - b_k)\big)},\;\; \Omega_k = \frac{1}{1 + \exp(a_k b_k)}
$$

式中各参数具有明确电路物理意义：
- $M_k$（单位：$\text{W}$）：整流器在强射频输入下的**最大直流饱和输出功率**；
- $a_k$（单位：$\text{W}^{-1}$）：反映二极管非线性开启斜率的电路敏感度常数；
- $b_k$（单位：$\text{W}$）：决定整流器导通拐点（死区中心阈值）的等效偏置功率。

节点 $k$ 在 $\tau_0$ 时长内采入储能电容的总直流能量为 $E_k^{\text{harv}} = \tau_0 P_k^{\text{DC}}\big(P_k^{\text{RF}}\big)$。

3. **上行信息传输阶段（时隙分配 $\{\tau_k\}_{k=1}^K$）**：时间分配须满足帧长约束：

$$
\tau_0 + \sum_{k=1}^{K} \tau_k \le T, \quad \tau_0 \ge 0,\; \tau_k \ge 0
$$

扣除节点基带维持、传感器采样以及 FAS 端口切换消耗的固定电路能量 $E_k^{\text{circ}}$ 后，节点 $k$ 在专属时隙 $\tau_k$（或并发空分时隙）内的最大可用上行射频发射功率为：

$$
p_k = \frac{\max\big(0,\; \tau_0 P_k^{\text{DC}}(P_k^{\text{RF}}) - E_k^{\text{circ}}\big)}{\tau_k}
$$

切换到上行最优配置 $(\mathbf{\Theta}^{\text{UL}}, u_k^{\text{UL}}, \mathbf{R})$ 并经基站接收合并向量 $\mathbf{w}_k$（$\|\mathbf{w}_k\|_2 = 1$）处理后，带宽 $B$ 下节点 $k$ 的单帧平均可达上行速率（单位：$\text{bps}$）为：

$$
R_k = \frac{\tau_k}{T} B \log_2\left(1 + \frac{p_k \left|\mathbf{w}_k^H \mathbf{h}_k^{\text{UL}}\big(\mathbf{\Theta}^{\text{UL}}, u_k^{\text{UL}}, \mathbf{R}\big)\right|^2}{\sigma^2}\right)
$$

全可重构 WPCN 的联合优化即在空间位置边界（$\mathbf{x}_p \in [0, L_{\text{wg}}],\; u_k \in \mathcal{U}_k,\; \mathbf{r}_n \in \mathcal{C}_r$）、RIS 单位模约束（$|\Theta_{m,m}|=1$）与时间预算下联合最大化 $\sum_k R_k$ 或最差节点速率 $\min_k R_k$（通常采用交替优化 AO：固定几何位置优化时间 $\boldsymbol{\tau}$ 与波束，再沿梯度/离散网格更新天线位置与 RIS 相位）。

---

## 3. 最小手算算例：从“导通死区零速率”到“全可重构打通闭环”

我们用一组完全可手算的真实微瓦级链路预算，看清全可重构架构到底在哪个物理环节救活了节点，以及时间分配 $(\tau_0, \tau_1)$ 如何折中。

### 3.1 物理场景参数设定
- **帧与频段参数**：帧长 $T = 100\text{ ms} = 0.1\text{ s}$，载波 $2.4\text{ GHz}$，上行信道带宽 $B = 200\text{ kHz}$，基站接收机热噪声功率 $\sigma^2 = -107\text{ dBm} = 2 \times 10^{-14}\text{ W}$；
- **供能与电路参数**：能量信标发射功率 $P_{\text{PB}} = 1\text{ W}$（$30\text{ dBm}$）；节点单帧固定电路与切换底噪开销 $E^{\text{circ}} = 1.0\,\mu\text{J}$；
- **非线性整流器实测标定参数**（微功耗 CMOS/肖特基整流级）：最大饱和输出 $M = 200\,\mu\text{W}$，斜率 $a = 5 \times 10^{4}\text{ W}^{-1}$，拐点 $b = 4 \times 10^{-5}\text{ W}$（即 $40\,\mu\text{W} = -14\text{ dBm}$）。先算出常数项 $ab = 2.0$，$\Omega = \frac{1}{1 + e^2} = \frac{1}{1 + 7.389} = 0.1192$，$1 - \Omega = 0.8808$，$M\Omega = 23.84\,\mu\text{W}$。

### 3.2 对照一：传统固定天线 WPCN（$d = 10\text{ m}$，货架轻度遮挡）
- 自由空间加遮挡与多径衰落使单程信道增益仅为 $|h|^2 = -67\text{ dB} = 2 \times 10^{-7}$；
- **下行接收射频功率**：$P^{\text{RF}}_{\text{trad}} = 1\text{ W} \times 2 \times 10^{-7} = 0.2\,\mu\text{W}$（$-37\text{ dBm}$）；
- **代入非线性整流方程**：$a(P^{\text{RF}}_{\text{trad}} - b) = 5\times 10^4 \times (0.2\times 10^{-6} - 40\times 10^{-6}) = -1.99$，$\Psi = \frac{200}{1 + e^{1.99}} = \frac{200}{1 + 7.316} = 24.05\,\mu\text{W}$；净直流输出 $P^{\text{DC}}_{\text{trad}} = \frac{24.05 - 23.84}{0.8808} \approx \mathbf{0.24\,\mu\text{W}}$（落入整流死区，实际转换效率不足 $12\%$ 且输出极其微弱）；
- 即便把整帧 $100\text{ ms}$ 全拿来采能，总采得能量也只有 $0.1\text{ s} \times 0.24\,\mu\text{W} = 0.024\,\mu\text{J} \ll E^{\text{circ}} = 1.0\,\mu\text{J}$。**节点连唤醒基带的 $1\,\mu\text{J}$ 门槛都凑不齐，上行吞吐量 $R_{\text{trad}} = 0\text{ bps}$！**

### 3.3 对照二：启用 PASS + FAS + RIS + MA 全可重构链路
1. **空间重构抬升信道增益**：
   - 沿货架顶部介质波导延伸 $9\text{ m}$（波导内传输损耗 $9 \times 0.15\text{ dB/m} = 1.35\text{ dB}$），在距节点仅 $d' = 1.8\text{ m}$ 处激活 PASS 夹捏辐射点，建立视距路径，路损收缩至 $-43.1\text{ dB}$；
   - 终端 FAS 在 $0.5\lambda$ 槽道内从衰落谷切至多径相干峰，叠加环境 RIS 反射聚束，再获 $+4.45\text{ dB}$ 增益；
   - 下行等效信道增益跃升至 $|h^{\text{DL}}|^2 = -40\text{ dB} = 10^{-4}$（提升 $27\text{ dB}$）；上行到基站经 RIS + 基站 MA 空间匹配后等效增益为 $|h^{\text{UL}}|^2 = -57\text{ dB} = 2 \times 10^{-6}$。
2. **非线性整流输出计算**：
   - 下行到达射频功率 $P^{\text{RF}} = 1\text{ W} \times 10^{-4} = 100\,\mu\text{W}$（$-10\text{ dBm}$，成功跨过拐点 $b=40\,\mu\text{W}$！）；
   - $a(P^{\text{RF}} - b) = 5\times 10^4 \times (100 - 40)\times 10^{-6} = +3.0$；
   - $\Psi(100\,\mu\text{W}) = \frac{200}{1 + e^{-3.0}} = \frac{200}{1 + 0.0498} = 190.5\,\mu\text{W}$；
   - 直流输出功率 $P^{\text{DC}} = \frac{190.5 - 23.84}{0.8808} = \mathbf{189.2\,\mu\text{W}}$！（注意：若继续盲目加大信标发射功率使 $P^{\text{RF}} = 500\,\mu\text{W}$，$P^{\text{DC}}$ 也只能逼近饱和上限 $\frac{200 - 23.84}{0.8808} = 200\,\mu\text{W}$，这正是线性模型算不出的**整流饱和天花板**。）
3. **Harvest-then-Transmit 时间切分 $(\tau_0, \tau_1)$ 对比**：
   - **方案 1（均衡分配 $\tau_0 = 50\text{ ms},\; \tau_1 = 50\text{ ms}$）**：
     - 采得能量 $E^{\text{harv}} = 0.05\text{ s} \times 189.2\,\mu\text{W} = 9.46\,\mu\text{J}$；
     - 扣除 $E^{\text{circ}} = 1.0\,\mu\text{J}$ 后净发射能量 $8.46\,\mu\text{J}$，上行功率 $p_1 = \frac{8.46\,\mu\text{J}}{0.05\text{ s}} = 169.2\,\mu\text{W}$；
     - 基站接收 $\text{SNR} = \frac{169.2\times 10^{-6} \times 2\times 10^{-6}}{2\times 10^{-14}} = 16.92$（$12.28\text{ dB}$）；
     - 帧平均速率 $R_1 = \frac{50}{100} \times 200\text{ kHz} \times \log_2(1 + 16.92) = 100\text{ kHz} \times 4.163 = \mathbf{416.3\text{ kbps}}$（单帧回传 $41,630\text{ bits}$）。
   - **方案 2（压缩采能、拉长传数 $\tau_0 = 20\text{ ms},\; \tau_1 = 80\text{ ms}$）**：
     - 采得能量 $E^{\text{harv}} = 0.02 \times 189.2 = 3.784\,\mu\text{J}$，净发射能量 $2.784\,\mu\text{J}$，上行功率 $p_1 = \frac{2.784}{0.08} = 34.8\,\mu\text{W}$；
     - 基站接收 $\text{SNR} = \frac{34.8\times 10^{-6} \times 2\times 10^{-6}}{2\times 10^{-14}} = 3.48$；
     - 帧平均速率 $R_1 = \frac{80}{100} \times 200\text{ kHz} \times \log_2(1 + 3.48) = 160\text{ kHz} \times 2.163 = \mathbf{346.1\text{ kbps}}$。
   - **物理启示**：在较高 SNR 区，对数项 $\log_2(1+\text{SNR})$ 增长缓慢，适当缩短 $\tau_0$ 把时间让给线性前因子 $\tau_1/T$ 能提升吞吐；但一旦 $\tau_0$ 缩得太短导致 $E^{\text{harv}}$ 逼近固定电路底噪 $E^{\text{circ}}$，有效发射功率坍缩，速率反而急剧倒退。

---

## 4. 失效边界与残酷的物理死穴

`arXiv:2607.07447v1` 在勾勒统一架构的同时，也直面了全可重构 WPCN 走向真实部署的三道硬门槛：

1. **信道状态信息（CSI）获取开销吞噬微瓦级采集能量（头号死穴）**  
   要把 PASS 夹捏点 $\mathbf{x}_p$、RIS 的 $M$ 个相移 $\mathbf{\Theta}$、终端 FAS 的 $N_{\text{port}}$ 个端口以及基站 MA 坐标 $\mathbf{R}$ 全部调准，前提是知道这些位置组合下的精确信道。但 RIS 本身无源不发导频，FAS 只有单条射频链，如果让无源 IoT 节点轮流在 $N_{\text{port}} = 16$ 个端口、配合 RIS $M = 64$ 个状态逐一发射上行导频做扫描，哪怕每个导频突发只耗 $0.5\,\mu\text{J}$，一轮扫描也要耗掉 **$32 \sim 500\,\mu\text{J}$**——**比节点在整帧 $\tau_0$ 里采集到的 $9.46\,\mu\text{J}$ 总能量高出一个数量级以上！** 因此，全可重构 WPCN 绝不能照搬传统 MIMO 的逐导频全信道估计，必须依赖基站侧基于位置先验/视觉定位的免导频波束表，或仅根据节点回传的 1-bit 整流电压比较反馈做粗粒度盲搜索。
2. **跨数量级的机械/流体与电子重构时延失配**  
   四类可重构器件的物理动作速度横跨 **5 个数量级**：
   - RIS PIN 二极管与像素射频开关切换：纳秒~微秒级（$< 10\,\mu\text{s}$）；
   - 液态金属微流控 FAS 驱动与压电微执行器：毫秒~十毫秒级（$1 \sim 50\text{ ms}$）；
   - 步进电机导轨驱动基站 MA 或机械移动波导夹捏块：数十毫秒~秒级（$50\text{ ms} \sim 1\text{ s}$）。
   若把机械动作放进 $100\text{ ms}$ 帧内做逐帧重配，天线还没挪到位这一帧就已经结束了，且步进电机耗电（瓦级）远超基站省下的射频功率。实际控制必须解耦为**双时间尺度（Two-Timescale Control）**：秒~分钟级根据统计信道（大尺度位置分布）移动 PASS 与 MA，毫秒级在帧内切换电子像素 FAS 与 RIS 相位。
3. **介质波导物理铺设限制与多夹捏点功率分流耦合**  
   PASS 能消灭大尺度路损的前提是在空间中实际拉设一条通往终端附近的介质波导（如工厂产线上方吊轨、智能仓储货架横梁），在旷野农田或开放街道根本无处架设；且同一根波导串联激发多个夹捏点服务多簇终端时，上游夹捏点耦合辐射出去的功率会直接削减下游波导内剩余导行功率，造成波导沿线新的“上游吃饱、下游挨饿”耦合约束。

---

## 参考文献

[1] B. Zhang, Y. Zhao, and K. Yang, "A Unified Fully Reconfigurable Architecture for Wireless Powered Communication Networks," *arXiv preprint arXiv:2607.07447v1*, July 2026.  
[2] H. Ju and R. Zhang, "Throughput Maximization in Wireless Powered Communication Networks," *IEEE Transactions on Wireless Communications*, vol. 13, no. 1, pp. 418–428, Jan. 2014.  
[3] E. Boshkovska, D. W. K. Ng, N. Zlatanov, and R. Schober, "Practical Non-Linear Energy Harvesting Model and Resource Allocation for SWIPT Systems," *IEEE Communications Letters*, vol. 19, no. 12, pp. 2082–2085, Dec. 2015.  
[4] K.-K. Wong, A. Shojaeifard, K.-F. Tong, and Y. Zhang, "Fluid Antenna Systems," *IEEE Transactions on Wireless Communications*, vol. 20, no. 3, pp. 1950–1962, Mar. 2021.  
[5] L. Zhu, W. Ma, and R. Zhang, "Movable Antennas for Wireless Communication: Opportunities and Challenges," *IEEE Communications Magazine*, vol. 62, no. 6, pp. 114–120, June 2024.  
[6] Z. Ding, R. Schober, and H. V. Poor, "Flexible-Antenna Systems: A Pinching-Antenna Perspective," *IEEE Transactions on Communications*, 2025 (early access / NTT DOCOMO pinching-antenna waveguide paradigm).
