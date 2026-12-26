---
schema_version: '1.0'
id: smart-traffic-signal
title: 智慧城市交通信号优化
layer: 7
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites:
  - reinforcement-learning-edge
  - edge-ai-video-analytics
  - v2x-autonomous-driving
tags:
- 交通信号
- ATSC
- SCATS
- SCOOT
- 强化学习
- 绿波协调
- SUMO
---
# 智慧城市交通信号优化

早晚高峰的城市十字路口经常出现一种刺眼的低效场面：南北向早已没有车通过，绿灯却还在空放 $25\text{ s}$；与此同时，东西向左转待转区排队长龙已经倒灌（Spillback）堵死了上游路口的直行出口。传统的分时段固定配时（Time-of-Day, TOD）把几个月前人工数车算出的静态表写死在信号机里，既看不见突发的降雨缓行、事故占道和球赛散场车流，也无法在下游路段堵死时主动收紧上游绿灯。

自适应交通信号控制（Adaptive Traffic Signal Control, ATSC）是一套典型的“路侧边缘感知 + 实时运筹控制 + 硬件安全互锁”物联网闭环系统：L1 检测器以毫秒至秒级采样捕获到达流率与进口排队长度，L4/L5 边缘信号机或区域协调器在线求解周期、绿信比与相位差，L6 独立硬件绿冲突监测器与断联降级状态机保证任何算法或网络故障都不会酿成十字路口双向同绿撞车事故。

---

## 1 L1–L3 路口感知物理层与信号机通信链路预算

信号控制算法的上限首先取决于检测器能不能看准“停车线前有没有车走（饱和度）”与“队尾排到了多少米外（排队长度）”：

| 检测技术 | 物理传感机理与采样率 | 核心输出物理量 | 常见失效场景 | 协议与单路带宽量级 |
| :--- | :--- | :--- | :--- | :--- |
| **埋地电感线圈** | $20\text{–}150\text{ kHz}$ LC 振荡回路，车底盘铁磁金属涡流使电感量下降 $\Delta L/L \approx 1\%\text{–}5\%$、谐振频率上升，采样率 $200\text{–}1000\text{ Hz}$ | 车辆存在脉冲、时间占有率（Occupancy %）、车头时距 | 重载卡车碾压切槽沥青断裂；只能看点，看不见整条排队长度 | 干接点 I/O 或 RS-485，$< 2\text{ kbps}$ |
| **多目标毫米波雷达** | $24\text{ GHz}$ 或 $77\text{–}81\text{ GHz}$ FMCW 调频连续波，拍频测距（$0\text{–}250\text{ m}$）+ 多普勒相移测速，刷新率 $10\text{–}20\text{ Hz}$ | 分车道目标距离 $r$、径向速度 $v_r$、动态队尾位置 | 完全静止车队零多普勒易与路侧护栏杂波混淆（需静态背景差分） | CAN / RS-485 / 以太网结构化目标流，$30\text{–}150\text{ kbps}$/向 |
| **路侧 AI 视频检测** | 枪机 1080p/4K@25fps + 路口边缘盒子（如 16 TOPS NPU）运行车辆检测与多目标跟踪（ByteTrack） | 分车型流量、转向轨迹、排队长度、非机动车/行人等待人数 | 夜间远光灯眩光、暴雨镜头水珠、大货车遮挡后方小轿车 | H.265 局域网入边缘盒 $4\text{ Mbps}$/路；边缘盒入信号机仅结构化统计帧 $< 20\text{ kbps}$ |
| **地磁车检器** | 三轴 AMR 磁阻芯片测地磁场微扰（$\pm 5\text{–}50\ \mu\text{T}$），采样 $10\text{–}50\text{ Hz}$ | 断面过车计数与时间占有率 | 邻道大型公交车横向磁串扰；电池寿终更换需封道 | Sub-1GHz 无线汇入路侧接收机，$< 1\text{ kbps}$ |

**信号机内部与中心控制链路（L2/L3）**：
依据中国国家标准 `GB 25280-2016`《道路交通信号控制机》与公安行业标准 `GA/T 1049`（交通信号控制系统通信协议）/ 北美 `NTCIP 1202`，路侧边缘视觉与雷达数据在机柜内通过百兆以太网或 RS-485 汇总至信号机主控板；信号机上报区域中心的状态报文（当前步色、各相位流量占有率、故障码）单帧仅 $120\text{–}400\text{ B}$，按 $1\text{ Hz}$ 上报仅占 **$1\text{–}3.2\text{ kbps}$** 带宽，经公安交管光纤专网或 4G/5G VPDN 专网承载，中心至路口端到端往返时延通常 $< 40\text{ ms}$ [1]。

---

## 2 配时理论基石：Webster 最优信号周期公式与四相位手算算例

不管是传统自适应系统还是深度强化学习，理解十字路口延误与容量的物理关系都必须从 F. V. Webster 于 1958 年建立的经典配时公式出发 [2]。

### 2.1 物理量定义与公式

设一个信号周期包含 $n$ 个冲突相位：
1. **相位关键流量比 $y_i$ 与总流量比 $Y$**：第 $i$ 相位中，若某进口车道组实测到达流率为 $q_i$（单位：$\text{veh/h}$），绿灯期间连续放行的最大饱和流率为 $s_i$（单位：$\text{veh/h}$，单条标准直行车道典型值约 $1800\text{ veh/h}$），则该相位需要占用的最小绿灯时间比例为 $y_i = \frac{q_i}{s_i}$（同相位多方向取最大值）。全周期所有关键相位的总流量比为：

    $$Y = \sum_{i=1}^{n} y_i = \sum_{i=1}^{n} \frac{q_i}{s_i}$$

2. **周期总损失时间 $L$**：每次相位切换时，头车驾驶员反应加起步加速损失 $l_{\text{start},i}$（约 $2.0\text{–}2.5\text{ s}$），相位末黄灯 $A_i$（典型 $3.0\text{ s}$）加全红清空时间 $R_{\text{all},i}$（典型 $2.0\text{ s}$）组成绿灯间隔 $I_i = A_i + R_{\text{all},i} = 5.0\text{ s}$，扣除黄灯初段仍被抢行车辆利用的时长 $e_{\text{yellow}} \approx 1.5\text{–}2.0\text{ s}$ 后，单相位净损失时间 $l_i = l_{\text{start},i} + I_i - e_{\text{yellow}}$（工程典型值 $3.5\text{ s}$/相位），全周期总损失时间 $L = \sum_{i=1}^{n} l_i$。
3. **Webster 最小总延误最优周期 $C_0$**（单位：$\text{s}$）：

    $$C_0 = \frac{1.5 L + 5}{1 - Y}$$

    直观物理意义：周期太短，黄灯与全红切换太频繁，损失时间占比 $L/C$ 吞噬通行能力；周期太长，红灯等待队列过长拉高平均等待时间。$C_0$ 正是使全路口车均延误曲线取极小值的平衡点。
4. **有效绿灯分配 $g_{e,i}$ 与显示绿灯 $G_i$**：
    全周期可用有效绿灯总时长 $G_e = C_0 - L$，按各相位流量比权重等饱和度分配：

    $$g_{e,i} = \frac{y_i}{Y} (C_0 - L), \qquad G_i = g_{e,i} + l_i - I_i$$

### 2.2 标准四相位十字路口不跳步手算算例

**现场检测输入**：某主干道十字路口早高峰采用“东西直行 $\to$ 东西左转 $\to$ 南北直行 $\to$ 南北左转”四相位方案（$n = 4$）。每相位绿灯间隔 $I_i = 3.0\text{ s}\text{（黄）} + 2.0\text{ s}\text{（全红）} = 5.0\text{ s}$，单相位净损失时间 $l_i = 3.5\text{ s}$，故周期总损失时间 **$L = 4 \times 3.5 = 14.0\text{ s}$**。过去 $15\text{ min}$ 雷达与线圈折算小时流率如下：

| 相位编号 $i$ | 放行流向 | 关键车道组到达流率 $q_i$ ($\text{veh/h}$) | 车道组饱和流率 $s_i$ ($\text{veh/h}$) | 关键流量比 $y_i = q_i / s_i$ |
| :--- | :--- | :--- | :--- | :--- |
| $\phi_1$ | 东西直行（双向各 2 直行道，东向关键） | $936$ | $3600$ | $936 / 3600 = 0.260$ |
| $\phi_2$ | 东西专用左转（1 左转道） | $255$ | $1700$ | $255 / 1700 = 0.150$ |
| $\phi_3$ | 南北直行（双向各 2 直行道，北向关键） | $792$ | $3600$ | $792 / 3600 = 0.220$ |
| $\phi_4$ | 南北专用左转（1 左转道） | $187$ | $1700$ | $187 / 1700 = 0.110$ |

**逐步求解**：
1. 计算总关键流量比 $Y$：

    $$Y = 0.260 + 0.150 + 0.220 + 0.110 = 0.740$$

2. 代入 Webster 公式求最优周期 $C_0$：

    $$C_0 = \frac{1.5 \times 14.0 + 5}{1 - 0.740} = \frac{21.0 + 5.0}{0.260} = \frac{26.0}{0.260} = \mathbf{100.0\text{ s}}$$

3. 计算全周期总有效绿灯时间 $G_e$：

    $$G_e = C_0 - L = 100.0 - 14.0 = 86.0\text{ s}$$

4. 计算各相位有效绿灯 $g_{e,i}$ 与灯盘实际点亮的显示绿灯秒数 $G_i = g_{e,i} + 3.5 - 5.0 = g_{e,i} - 1.5\text{ s}$（取整校验）：
    - $\phi_1$（东西直）：$g_{e,1} = \frac{0.260}{0.740} \times 86.0 = 30.22\text{ s} \implies G_1 = 28.7\text{ s} \approx \mathbf{29\text{ s}}$
    - $\phi_2$（东西左）：$g_{e,2} = \frac{0.150}{0.740} \times 86.0 = 17.43\text{ s} \implies G_2 = 15.9\text{ s} \approx \mathbf{16\text{ s}}$
    - $\phi_3$（南北直）：$g_{e,3} = \frac{0.220}{0.740} \times 86.0 = 25.57\text{ s} \implies G_3 = 24.1\text{ s} \approx \mathbf{24\text{ s}}$
    - $\phi_4$（南北左）：$g_{e,4} = \frac{0.110}{0.740} \times 86.0 = 12.78\text{ s} \implies G_4 = 11.3\text{ s} \approx \mathbf{11\text{ s}}$
5. **周期闭环校验与行人过街硬约束核查**：
    四个相位显示绿灯之和 $\sum G_i = 29 + 16 + 24 + 11 = 80\text{ s}$，加上 $4$ 个相位切换间隔 $\sum I_i = 4 \times 5 = 20\text{ s}$，总和恰好等于 **$100\text{ s}$**。
    再核查随直行相位同放的人行横道最小绿灯硬约束：若南北干道宽 $L_{\text{cross}} = 24\text{ m}$，行人安全步速 $v_{\text{ped}} = 1.2\text{ m/s}$，行人起步保护 $7\text{ s}$，则随东西直行（$\phi_1$）同放的横穿南北马路行人最小总通行时间需 $7 + 24/1.2 = 27\text{ s} \le G_1 (29\text{ s})$，合规通过！

> **Webster 公式的过饱和崩溃边界**：注意分母 $(1 - Y)$——当高峰车流激增使 $Y \to 0.90$ 时，$C_0$ 飙升至 $260\text{ s}$；一旦 $Y \ge 1.0$（到达需求超过路口物理容量上限，过饱和拥堵），分母 $\le 0$，Webster 公式直接发散失效！工程中信号周期必须施加上下界截断 $C \in [50\text{ s}, 180\text{ s}]$，过饱和时必须切换为排队均衡与防回顶（Anti-Spillback）控制。

---

## 3 自适应系统演进：SCATS / SCOOT、最大压力（Max-Pressure）与 DRL

### 3.1 工程标杆系统：SCATS vs SCOOT

- **SCATS**（Sims & Dobinson, *IEEE TVT*, 1980）[3]：在紧贴停车线处布设线圈，测量绿灯期间有效利用间隙计算**饱和度（Degree of Saturation, DS）**，从预置方案库中动态选择并平滑调整周期、绿信比和子区绿波相位差。对上游检测器依赖低，抗单点损坏能力强。
- **SCOOT**（Hunt et al., *Traffic Engineering & Control*, 1982）[4]：在**上游路段入口处**（距停车线 $50\text{–}300\text{ m}$）布设检测器，实时构建**周期流量轮廓（Cyclic Flow Profile, CFP）**预测车队到达时刻，每周期前对绿信比做 $\pm 1\text{–}4\text{ s}$ 渐进微调、每数分钟对周期和相位差做小步微调。响应车队离散性更精细，但一旦上游检测器损坏或路段中间有大型商场出入口进出车流，CFP 排队模型就会累计漂移。

### 3.2 最大压力控制（Max-Pressure）队列稳定性机制

Pravin Varaiya 于 2013 年在 *Transportation Research Part C* 提出 **Max-Pressure（最大压力）** 路网信号控制理论 [5]，无需知道全局起终点 OD 需求矩阵，仅靠各路口本地上下游队列差即可在理论上达到路网最大稳定吞吐域（Throughput Optimality）：

1. **转向流权重（队列差）**：对于从上游进口车道 $l$ 驶入下游接收路段 $m$ 的车流移动 $(l, m)$，设 $x(l)$ 为进口道 $l$ 当前排队车辆数，$x(p)$ 为下游路段 $m$ 末端继续分流向各出口车道 $p$ 的排队数，$r(m, p)$ 为对应的转向比例，则该转向流的净队列权重为：

    $$w(l, m) = x(l) - \sum_{p} r(m, p)\, x(p)$$

2. **候选相位总压力**：每个可选无冲突相位 $\phi$ 的总压力 $P(\phi)$ 为该相位同时放行的所有车流饱和流率 $s(l,m)$ 与权重乘积之和：

    $$P(\phi) = \sum_{(l, m) \in \phi} s(l, m) \cdot w(l, m)$$

    每个决策时间槽挑选压力最大的相位 $\phi^* = \arg\max_{\phi} P(\phi)$ 放行。
3. **为什么它天然防止下游回顶锁死（最小数字推演）**：
    假设东西直行进口排了 $x(l_1) = 18$ 辆车，但其下游接收路段已经被前一个路口堵死，队尾排了 $\sum r x(p) = 20$ 辆车，则东西直行净权重 $w_1 = 18 - 20 = -2 \le 0$（压力为负或截断为零！）；而南北直行进口虽只排了 $x(l_2) = 9$ 辆车，但下游畅通仅有 $2$ 辆车，净权重 $w_2 = 9 - 2 = +7 > 0$。传统只看本路口进口排队的感应控制会继续给东西向放绿灯把车塞进十字路口中心酿成网格锁死（Gridlock），而 Max-Pressure 算出南北相位压力更高，自动切给南北畅通方向泄流！

### 3.3 深度强化学习（DRL）配时设计（PressLight, Wei et al., KDD 2019）

直接用“总等待时间”做强化学习奖励在路网多智能体训练中极难对齐理论最优解。Wei 等人在 **PressLight**（KDD 2019）中将 Max-Pressure 物理量嵌入马尔可夫决策过程 [6]，并在微观交通仿真器 **SUMO**（Lopez et al., *IEEE ITSC*, 2018）[7] 上通过 `TraCI` 接口闭环验证：

- **状态空间 $s_t$**（维度 $1 + 4 \times N_{\text{lane}}$）：当前激活相位独热编码 + 本路口各进口车道分段（如距停车线 $0\text{–}50\text{ m}$、$50\text{–}150\text{ m}$、$>150\text{ m}$）车辆数 + 相邻下游出口道车辆数。
- **动作空间 $a_t$**：每 $\Delta t = 5\text{ s}$（决策时间步）在“保持当前相位”或“切换至下一目标相位（自动插入 $3\text{ s}$ 黄灯 + $2\text{ s}$ 全红过渡期）”间选择；**输出层强制挂载安全动作掩码（Action Mask）**——若当前相位已点亮绿灯时长 $t_{\text{green}} < G_{\min}$（如机动车主相 $15\text{ s}$、行人同放相 $27\text{ s}$），强制屏蔽一切切换动作；若某弱势支路红灯等待已达最大红灯上限 $R_{\max} = 120\text{ s}$，强制触发防饿死切换。
- **奖励函数 $r_t$**：直接定义为路口总压力绝对值的负值 $r_t = - \left| \sum_{(l,m)} \big(x_t(l) - \sum_p r(m,p) x_t(p)\big) \right|$，使 Bellman 累计折现回报最大化与路网李雅普诺夫队列稳定性严格同向。

---

## 4 L6 交管合规与检测断联回退状态机

交通信号机是关乎人身伤亡的安全关键基础设施。依据 `GB 25280-2016`、`GA/T 527.1-2015`《道路交通信号控制方式 第 1 部分：通用技术条件》及 `GA/T 527.2-2024`（通行状态与控制效益评估指标及方法）[1][8]，任何 AI 边缘盒子或云端优化器都**绝对不允许直接驱动强电可控硅灯盘**，必须运行在“松耦合下发配时建议 + 信号机主控校验 + 独立硬件绿冲突监测（MMU）”的三道防火墙之下：

```mermaid
stateDiagram-v2
    [*] --> TOD_FIXED_PLAN: 信号机冷启动自检通过
    TOD_FIXED_PLAN --> ADAPTIVE_EDGE_OPT: 检测器健康度 == 100% & 边缘心跳 < 1 s & 连续3周期影子校验合规
    ADAPTIVE_EDGE_OPT --> LOCAL_ACTUATED: 中心/边缘盒子网络断联 > 3 s 但本地线圈/雷达工作正常
    LOCAL_ACTUATED --> ADAPTIVE_EDGE_OPT: 边缘链路恢复且平滑相位差过渡完成
    ADAPTIVE_EDGE_OPT --> TOD_FIXED_PLAN: 任一关键进口雷达/视频故障(数据冻结/越界) 或 雾霾遮挡置信度 < 0.6
    LOCAL_ACTUATED --> TOD_FIXED_PLAN: 本地检测器断线开路/短路告警
    TOD_FIXED_PLAN --> HARDWARE_YELLOW_FLASH: 独立MMU检测到冲突绿灯/红灯全灭 (< 200 ms 硬件继电器物理切断)
    ADAPTIVE_EDGE_OPT --> HARDWARE_YELLOW_FLASH: 独立MMU检测到冲突绿灯/红灯全灭 (< 200 ms 硬件继电器物理切断)
```

1. **检测器脏数据熔断（切回 `TOD_FIXED_PLAN`）**：若路侧相机夜间被故障路灯直射或线圈断线，输出恒为 `0`（假空道）或恒为 `100%`（假死堵），自适应算法会把该方向绿灯压到最短或拉到最长，造成灾难性瘫痪。信号机主控实时对检测器流做心跳与统计合理性检验（如高峰时段连续 $5$ 分钟流量突降为 $0$ 而相邻上游路口正常放车），判定传感器失真后在下一周期边界无扰回退至本地 Flash 固化的分时段固定配时表（TOD），过渡期间每周期调整周期长不超过 $15\%$ 以防相位突变。
2. **独立硬件绿冲突监测单元（MMU）**：信号机内设一块与主控 CPU 物理隔离、不跑操作系统的独立监测单片机或 CPLD，直接用电压互感电路采样输出到灯杆的 $220\text{ V}$ 交流强电回路。一旦检测到冲突方向同时得电亮绿灯、或某方向红绿黄全灭超过 **$200\text{–}300\text{ ms}$**，硬件继电器立即物理切断可控硅供电回路，强制全路口跳入**黄闪（Yellow Flash）**故障保护态并锁死，直至人工现场排查复位。

---

## 5 真实失效边界与 Sim-to-Real 鸿沟

1. **SUMO 仿真到中国混合交通现场的失真（Sim-to-Real Gap）**：在 SUMO 标准 Krauss 跟驰模型中，所有车辆严守车道线、行人绝不闯红灯；而在真实城市路口，外卖电动车在机动车道穿插、右转机动车被过街行人流持续截断后倒灌堵死直右合用道、网约车在路口 $30\text{ m}$ 内违停上下客，都会让实际饱和流率 $s_i$ 从理论 $1800\text{ veh/h}$ 骤跌至 $900\text{–}1200\text{ veh/h}$。未经现场实测饱和流率重标定的 RL 模型直接上线必然配时失衡。
2. **干道双向绿波的几何数学死锁**：双向绿波要求路口间距 $D$、设计车速 $v$ 与公共信号周期 $C$ 满足半周期整数倍共振条件 $\frac{2D}{v} \approx k \cdot C\ (k \in \mathbb{Z}^+)$。当老城区相邻路口间距参差不齐（如一段 $280\text{ m}$、下一段 $430\text{ m}$）时，物理上不存在同时让双向车流都不遇红灯的相位差解，MAXBAND 混合整数规划只能保早高峰进城主向带宽、对出城次向做折中妥协 [9]。
3. **收益评估的基准陷阱**：工程汇报常见的“延误下降 $20\%$”若拿三年未调优的过时固定配时表做基线，其中往往有 $12\%\text{–}15\%$ 仅靠用最新流量重算一遍 Webster 固定配时就能拿到；评价 AI 自适应算法的真实净增益，必须在同等季节流量下与**经过交通工程师精细标定后的现行 TOD / SCATS / Max-Pressure** 做严格 A/B 时段轮换对照（参见 Surtrac 匹兹堡实地测试框架 [10]）。

---

## 参考文献

[1] 国家质量监督检验检疫总局, 国家标准化管理委员会, "道路交通信号控制机（GB 25280-2016）," 中国标准出版社, 2016.
[2] F. V. Webster, "Traffic Signal Settings," *Road Research Technical Paper*, No. 39, Her Majesty's Stationery Office (HMSO), London, UK, 1958.
[3] A. G. Sims and K. W. Dobinson, "The Sydney Coordinated Adaptive Traffic (SCAT) System Philosophy and Benefits," *IEEE Transactions on Vehicular Technology*, vol. 29, no. 2, pp. 130–137, May 1980.
[4] P. B. Hunt, D. I. Robertson, R. D. Bretherton, and M. C. Royle, "The SCOOT on-line traffic signal optimisation technique," *Traffic Engineering & Control*, vol. 23, no. 4, pp. 190–192, Apr. 1982.
[5] P. Varaiya, "Max pressure control of a network of signalized intersections," *Transportation Research Part C: Emerging Technologies*, vol. 36, pp. 177–195, Nov. 2013.
[6] H. Wei et al., "PressLight: Learning Max Pressure Control to Coordinate Traffic Signals in Arterial Network," in *Proc. 25th ACM SIGKDD International Conference on Knowledge Discovery & Data Mining (KDD)*, Anchorage, AK, USA, Aug. 2019, pp. 1290–1298.
[7] P. A. Lopez et al., "Microscopic Traffic Simulation using SUMO," in *Proc. 21st International Conference on Intelligent Transportation Systems (ITSC)*, Maui, HI, USA, Nov. 2018, pp. 2575–2582.
[8] 中华人民共和国公安部, "道路交通信号控制方式 第 1 部分：通用技术条件（GA/T 527.1-2015）；第 2 部分：通行状态与控制效益评估指标及方法（GA/T 527.2-2024）," 2015 / 2024.
[9] J. D. C. Little, M. D. Kelson, and N. H. Gartner, "MAXBAND: A Program for Setting Signals on Arteries and Triangular Networks," *Transportation Research Record*, no. 795, pp. 40–46, 1981.
[10] S. F. Smith, G. J. Barlow, X.-F. Xie, and Z. B. Rubinstein, "Smart Urban Signal Networks: Initial Application of the SURTRAC Adaptive Traffic Signal Control System," in *Proc. 23rd International Conference on Automated Planning and Scheduling (ICAPS)*, Rome, Italy, Jun. 2013, pp. 434–442.
