---
schema_version: '1.0'
id: smart-building-hvac
title: 智慧建筑能耗优化
layer: 7
content_type: technical_analysis
difficulty: advanced
reading_time: 28
prerequisites:
  - bacnet-building-automation-iot
  - reinforcement-learning-edge
  - mmwave-radar-sensing
tags:
  - HVAC
  - 占位感知
  - 强化学习
  - BMS
  - 能耗优化
  - BACnet
  - 智慧建筑
---
# 智慧建筑能耗优化

在大型商业写字楼、医院与航站楼中，暖通空调（Heating, Ventilation, and Air Conditioning, HVAC）通常吃掉整栋建筑总用电量的 $40\%\text{--}55\%$。传统楼宇自控系统（Building Management System, BMS）普遍采用“固定上下班时刻表 + 单回路比例-积分-微分（PID）死守固定室温（如 $24.0\,^\circ\text{C}$）”的控制方式，在真实运营中暴露出三处结构性能耗黑洞：
1. **无视建筑混凝土围护结构的数小时热惯性与分时电价差**：重质楼板与外墙本身就是一块巨大的免费“蓄冷电池”，但反应式 PID 直到午后尖峰电价时段西晒热流穿透外墙引起室温上升时才猛开冷水机组（此时室外高温使冷机冷凝压力飙升、制冷能效比 $\text{COP}$ 跌入全天谷底），却白白浪费了清晨低电价、高 $\text{COP}$ 的预冷窗口。
2. **把“干球空气温度”误当成“人体真实热舒适度”**：人体冷热感由气温、辐射温度、相对湿度、风速、代谢率与衣着六要素共同决定；会议室空无一人时新风阀仍按满员开度灌入 $35\,^\circ\text{C}$ 室外热湿空气，造成巨大的潜热除湿浪费。
3. **AI 策略写底层现场总线的安全抢权风险**：如果边缘强化学习或模型预测控制（MPC）直接裸写直接数字控制器（DDC）寄存器而未遵循 **ANSI/ASHRAE 135-2020（BACnet）16 级命令优先级契约** [1]，轻则在断网后把整层楼冻死在极低温设定点，重则干扰消防防排烟强制联锁。

---

## 1 全栈架构：从隐私友好占位传感到 BACnet 优先级安全落控

智慧楼宇暖通闭环横跨无线微功耗环境感知层、边缘热力学寻优层与存量有线 BMS 控制层：

```mermaid
flowchart TB
    subgraph L1Sense["L1 多模态环境与隐私友好占位传感层"]
        Env["热区温湿度 (±0.3 °C / ±3% RH) · NDIR CO2 (±40 ppm)<br/>窗边太阳辐照度计 · 冷冻水供回水温差与电磁流量计"]
        Occ["60 GHz FMCW 毫米波雷达 (微多普勒呼吸静止人体检测)<br/>+ 16×16 热电堆红外阵列 (零人脸图像隐私风险)"]
    end

    subgraph L2L3Field["L2/L3 楼宇现场网络与协议转换"]
        Mesh["无线传感侧: Thread / Zigbee / BLE Mesh (COV 变化触发上报)"]
        Bus["机电设备侧: BACnet MS/TP (RS-485) · BACnet/IP (UDP 47808)<br/>及 BACnet/SC (TLS 1.3 WebSocket 安全互联)"]
    end

    subgraph L4L5Edge["L4/L5 楼宇边缘网关与预测寻优引擎"]
        RC["灰箱 2R2C 热动力学辨识器 + 气象/分时电价/排程对齐"]
        PMV["ISO 7730 / ASHRAE 55 Fanger PMV/PPD 热舒适包络计算"]
        Opt["滚动时域 MPC / 带硬约束安全投影层的强化学习 (Safe RL)<br/>(输出各热区最优温度设定点 T_set · 新风阀开度 · 冷水出水设定)"]
    end

    subgraph L6BMS["L6 BACnet 16 级优先级仲裁与断网回退硬护栏"]
        Prio["BACnet Priority_Array 写入槽位 #11 (严禁触碰 #1 消防 / #8 人工)<br/>边缘心跳超时 5 min 自动写 NULL 释放回 DDC Relinquish_Default"]
        Act["现场 DDC 控制器 → 变风量末端 (VAV) · 空气处理机组 (AHU) · 冷机"]
    end

    Env --> Mesh --> RC
    Occ --> Mesh --> PMV
    RC --> Opt
    PMV --> Opt
    Opt -->|"每 15 min 更新设定点"| Bus --> Prio --> Act
```

---

## 2 L1 感知与舒适物理：毫米波/$\text{CO}_2$ 占位融合与 Fanger PMV/PPD 方程

### 2.1 为什么传统 PIR 红外传感器在办公区频繁误判“没人关空调”？

被动红外（PIR）热释电传感器只能检测人体横穿菲涅尔透镜扇区时的红外热通量**变化率**；当程序员或会议人员坐在工位上敲键盘静坐 $10$ 分钟不动时，PIR 输出立刻归零，若联动关停新风与冷量会引发强烈投诉。隐私合规（GDPR / 办公场所免摄像头）约束下的工程标准解法是**双源物理融合**：
1. **$60\,\text{GHz}$ 调频连续波（FMCW）毫米波雷达瞬时点人数**：波长 $\lambda = 5\,\text{mm}$，静坐人体胸腔呼吸起伏（振幅 $1\text{--}5\,\text{mm}$，频率 $0.2\text{--}0.5\,\text{Hz}$）仍会在差频中频信号上产生高达 $\Delta\psi = \frac{4\pi \Delta r}{\lambda} \approx 2.5\text{--}12.6\,\text{rad}$ 的显著微多普勒相位调制，可在完全不采集光学图像的前提下秒级区分空工位与静坐人员；
2. **NDIR $\text{CO}_2$ 质量守恒稳态按需新风（Demand-Controlled Ventilation, DCV）**：按 **ANSI/ASHRAE Standard 62.1-2022** [2]，每位办公成人呼出 $\text{CO}_2$ 速率约为 $G_{\text{person}} \approx 0.0052\,\text{L/s}$；封闭会议室浓度变化遵循质量平衡方程 $V_{\text{room}}\frac{\mathrm{d}C(t)}{\mathrm{d}t} = N_{\text{occ}}(t)\,G_{\text{person}} - \dot{V}_{\text{oa}}(t)\big(C(t) - C_{\text{out}}\big)$（室外基线 $C_{\text{out}} \approx 420\,\text{ppm}$），边缘控制器据此动态调节新风阀开度 $\dot{V}_{\text{oa}}(t)$ 将室内 $\text{CO}_2$ 锁定在 $\le 800\text{--}1000\,\text{ppm}$ 上限，无人时关至最小卫生维持风量，消除过度引入室外高温高湿新风的潜热损耗。

### 2.2 Fanger PMV / PPD 热舒适方程（ISO 7730:2005 / ASHRAE 55-2023）

真正高水平的节能控制从不死守单一干球温度，而是控制 **Fanger 预测平均投票（Predicted Mean Vote, $\text{PMV}$）** 与 **预测不满意百分比（Predicted Percentage of Dissatisfied, $\text{PPD}$）** [3][4]。

设人体单位体表面积新陈代谢产热率为 $M$（办公静坐打字取 $1.1\,\text{met} \approx 64\,\text{W/m}^2$，外做功 $W \approx 0$），综合考虑服装热阻 $I_{\text{cl}}$（夏季短袖商务装约 $0.5\,\text{clo} = 0.0775\,\text{m}^2\cdot\text{K/W}$）、室内空气干球温度 $T_a$、墙窗平均辐射温度 $\bar{T}_r$、相对风速 $v_{\text{ar}}$ 及水汽分压 $p_a$ 计算出人体散热失衡热负荷 $L_{\text{body}}$（单位 $\text{W/m}^2$）后，七级热感觉标尺 $\text{PMV} \in [-3, +3]$（$-3$ 冷，$0$ 热中性，$+3$ 热）与人群不满意率 $\text{PPD}$（单位 $\%$）满足 **ISO 7730:2005** 精确解析关系 [3]：

$$
\text{PMV} = \Big(0.303\,e^{-0.036\,M} + 0.028\Big) \cdot L_{\text{body}}(T_a, \bar{T}_r, v_{\text{ar}}, p_a, M, I_{\text{cl}})
$$

$$
\text{PPD} = 100 - 95\,\exp\Big(-0.03353\,\text{PMV}^4 - 0.2179\,\text{PMV}^2\Big)
$$

**两条决定暖通节电上限的物理推论**：
- 当 $\text{PMV} = 0$ 时，$\text{PPD} = 100 - 95 \times 1 = \mathbf{5.0\%}$——物理上永远不可能通过调温让 $100\%$ 的人满意；**ISO 7730 B 级 / ASHRAE 55 标准舒适区规定 $\lvert \text{PMV} \rvert \le 0.5$（对应 $\text{PPD} \le 10.0\%$）**；
- 在 $[-0.5, +0.5]$ 这整整 $1.0$ 个 PMV 宽度的合法舒适带内（夏季办公装下约对应 **$23.0\,^\circ\text{C} \sim 26.0\,^\circ\text{C}$** 的约 $3.0\,\text{K}$ 弹性温度带，若配合低功耗循环扇将局部风速从 $0.10\,\text{m/s}$ 提至 $0.25\,\text{m/s}$ 还可额外上移约 $1.0\,\text{K}$），边缘控制器获得了巨大的**建筑结构蓄冷/放冷滑移空间**！

---

## 3 L4/L5 建筑 RC 热动力学 ODE 与 MPC 预冷削峰手算账本

### 3.1 建筑热阻-热容（2R2C / 1R1C）热动力学微分方程

全阶建筑能耗仿真软件（如 EnergyPlus）包含数千个非线性表面传热方程，单步优化难以在边缘网关实时求梯度。工程模型预测控制（MPC）与物理引导强化学习普遍采用等效电路同构的**灰箱热阻-热容（RC）状态空间微分方程** [5]：将重质外墙/混凝土楼板等效为慢变蓄热节点（温度 $T_w$、大热容 $C_w$），将室内空气与轻质家具等效为快变热区节点（温度 $T_z$、热容 $C_z$）：

$$
C_w \frac{\mathrm{d}T_w(t)}{\mathrm{d}t} = \frac{T_{\text{out}}(t) - T_w(t)}{R_{\text{ow}}} + \frac{T_z(t) - T_w(t)}{R_{\text{wz}}} + \alpha_{\text{sol}} A_{\text{wall}} I_{\text{sol}}(t)
$$

$$
C_z \frac{\mathrm{d}T_z(t)}{\mathrm{d}t} = \frac{T_w(t) - T_z(t)}{R_{\text{wz}}} + \frac{T_{\text{out}}(t) - T_z(t)}{R_{\text{win}}} + \dot{Q}_{\text{int}}(t) - \dot{Q}_{\text{cool}}(t)
$$

在小时级热区负荷调度核算中，合并围护结构总等效热容 $C_{\text{eq}}$（单位 $\text{J/K}$）与总传热热阻 $R_{\text{eq}}$（单位 $\text{K/W}$，热时间常数 $\tau_{\text{th}} = R_{\text{eq}} C_{\text{eq}}$）可得紧凑一阶热平衡方程：

$$
C_{\text{eq}} \frac{\mathrm{d}T_z(t)}{\mathrm{d}t} = \frac{T_{\text{out}}(t) - T_z(t)}{R_{\text{eq}}} + \dot{Q}_{\text{int}}(t) - \dot{Q}_{\text{cool}}(t)
$$

其中 $\dot{Q}_{\text{int}}(t)$ 为人员代谢、照明、IT 设备与太阳透射总内热源功率（单位 $\text{W}$），$\dot{Q}_{\text{cool}}(t) \ge 0$ 为空调末端向该热区输送的净冷功率（折算冷机电功率为 $P_{\text{elec}}(t) = \frac{\dot{Q}_{\text{cool}}(t)}{\text{COP}(T_{\text{out}}(t))}$）。以控制步长 $\Delta t$ 做零阶保持精确离散积分，令衰减因子 $a = e^{-\Delta t / (R_{\text{eq}} C_{\text{eq}})}$，下一时刻精确室温递推式为：

$$
T_{z,k+1} = a\,T_{z,k} + (1 - a)\Big[T_{\text{out},k} + R_{\text{eq}}\big(\dot{Q}_{\text{int},k} - \dot{Q}_{\text{cool},k}\big)\Big]
$$

---

### 3.2 不跳步手算算例：夏季尖峰电价窗口下的 MPC 蓄冷预冷 vs 传统定温 PID

我们用一组真实办公楼层物理参数，完整手算验证 MPC 如何利用建筑热容 $C_{\text{eq}}$ 与 $\text{PPD} \le 10\%$ 舒适带实现“削峰省钱且不牺牲舒适度”：

**给定场景物理与电价参数**：
- 某 $2,000\,\text{m}^2$ 商业办公标准层：含浅层混凝土楼板与室内家具的等效活跃热容 **$C_{\text{eq}} = 3.60 \times 10^7\,\text{J/K}$（即每升温 $1.0\,\text{K}$ 可吸收 $36\,\text{MJ} = 10.0\,\text{kWh}_{\text{th}}$ 冷量！）**，外墙与幕墙综合等效热阻 **$R_{\text{eq}} = 4.00 \times 10^{-4}\,\text{K/W}$**（传导系数 $1/R_{\text{eq}} = 2.50\,\text{kW/K}$），楼层热时间常数：

    $$
    \tau_{\text{th}} = R_{\text{eq}} C_{\text{eq}} = 4.00 \times 10^{-4} \times 3.60 \times 10^7 = 14,400\,\text{s} = \mathbf{4.00\,\text{h}}
    $$

- 考察两个相邻时段：
    - **平谷预冷窗口（$11:00\text{--}13:00$）**：室外气温 $T_{\text{out,1}} = 29.0\,^\circ\text{C}$，冷机系统综合能效较高 **$\text{COP}_1 = 4.50$**，平段电价 **$p_1 = 0.08\text{ 美元/kWh}$**；
    - **电网尖峰窗口（$13:00\text{--}15:00$，时长 $\Delta t = 2.0\,\text{h} = 7,200\,\text{s}$）**：午后酷暑室外气温升至 **$T_{\text{out,2}} = 35.0\,^\circ\text{C}$**，室内人员、电脑与西晒内热得热 **$\dot{Q}_{\text{int}} = 65.0\,\text{kW}$**；由于冷却塔环境湿球升高，冷机系统综合能效跌至 **$\text{COP}_2 = 3.20$**，且电网执行夏季尖峰电价 **$p_2 = 0.24\text{ 美元/kWh}$（平段电价的 $3$ 倍）**。

#### 方案 A：传统 BMS 定温 PID 控制器（全天死守 $T_z = 24.0\,^\circ\text{C}$）
- 在 $13:00\text{--}15:00$ 尖峰窗口内，$\frac{\mathrm{d}T_z}{\mathrm{d}t} = 0$，空调必须实时抵消全部围护传热与内热源：

    $$
    \dot{Q}_{\text{cool}}^{\text{PID}} = \frac{35.0 - 24.0}{0.0004} + 65,000 = 27,500 + 65,000 = \mathbf{92.50\,\text{kW}}
    $$

- 尖峰 $2\,\text{h}$ 总供冷量 $E_{\text{th}}^{\text{PID}} = 92.50 \times 2.0 = 185.0\,\text{kWh}_{\text{th}}$；
- 在低能效 $\text{COP}_2 = 3.20$ 下消耗尖峰电量与电费：

    $$
    E_{\text{elec,peak}}^{\text{PID}} = \frac{185.0}{3.20} = \mathbf{57.81\,\text{kWh}}, \qquad \text{Cost}_{\text{peak}}^{\text{PID}} = 57.81 \times 0.24 = \mathbf{13.87\text{ 美元}}
    $$

#### 方案 B：MPC 预冷蓄冷 + PMV 舒适包络滑移（$[-0.45,\ +0.45]$）
1. **核查热舒适合规边界**：
    - 在 $13:00$ 前利用平段电价将楼板与室温缓慢预冷至舒适带下沿 **$T_{z,0} = 23.0\,^\circ\text{C}$**（夏季办公装下 $\text{PMV} \approx -0.42$，代入 ISO 7730 公式得 $\text{PPD} = 100 - 95\exp(-0.03353(-0.42)^4 - 0.2179(-0.42)^2) = \mathbf{8.7\% \le 10\%}$）；
    - 允许室温在 $13:00\text{--}15:00$ 尖峰两小时内沿热容指数曲线平滑爬升至舒适带上沿 **$T_{z,1} = 25.8\,^\circ\text{C}$**（配合微风速补偿 $\text{PMV} = +0.45$，对应 $\text{PPD} = 100 - 95\exp(-0.03353(0.45)^4 - 0.2179(0.45)^2) = \mathbf{9.25\% \le 10.0\%}$，全程严守 B 级热舒适规范！）。
2. **代入离散 ODE 反解尖峰 $2\,\text{h}$ 所需维持冷功率 $\dot{Q}_{\text{cool}}^{\text{MPC}}$**：
    已知 $\Delta t = 2.0\,\text{h}$，$\tau_{\text{th}} = 4.0\,\text{h}$，衰减因子 $a = e^{-2.0 / 4.0} = e^{-0.5} = \mathbf{0.60653}$，$1 - a = \mathbf{0.39347}$。代入式 $T_{z,1} = a T_{z,0} + (1-a)[T_{\text{out,2}} + R_{\text{eq}}(\dot{Q}_{\text{int}} - \dot{Q}_{\text{cool}}^{\text{MPC}})]$：

    $$
    25.8 = 0.60653 \times 23.0 + 0.39347 \times \Big[35.0 + 0.0004 \times \big(65,000 - \dot{Q}_{\text{cool}}^{\text{MPC}}\big)\Big]
    $$

    逐步化简每一项（绝不跳步）：
    - 第一项历史预冷残余：$0.60653 \times 23.0 = 13.950\,^\circ\text{C}$；
    - 移项相减得括号项：$35.0 + 0.0004\big(65,000 - \dot{Q}_{\text{cool}}^{\text{MPC}}\big) = \frac{25.8 - 13.950}{0.39347} = \frac{11.850}{0.39347} = 30.117\,^\circ\text{C}$；
    - 解出尖峰维持冷功率：

        $$
        0.0004\big(65,000 - \dot{Q}_{\text{cool}}^{\text{MPC}}\big) = 30.117 - 35.0 = -4.883 \implies 65,000 - \dot{Q}_{\text{cool}}^{\text{MPC}} = -12,208\,\text{W}
        $$

        $$
        \dot{Q}_{\text{cool}}^{\text{MPC}} = 65,000 + 12,208 = \mathbf{77.21\,\text{kW}}\quad(\text{对比 PID 的 }92.50\,\text{kW}\text{，尖峰电功率直降 }16.5\%\text{！})
        $$

    （注：为什么除了楼板释放的 $C_{\text{eq}}(25.8-23.0) = 28.0\,\text{kWh}_{\text{th}}$ 蓄冷量之外还多省了冷量？因为室温均值抬高到 $\approx 24.4\,^\circ\text{C}$ 后，室内外温差 $T_{\text{out}} - T_z$ 缩小，外墙传导漏入的热量本身也减少了！）
3. **核算加计晨间预冷成本后的净电费节省**：
    - 尖峰 $2\,\text{h}$ 耗电：$\frac{77.21 \times 2.0}{3.20} = \mathbf{48.26\,\text{kWh}}$，尖峰电费 $48.26 \times 0.24 = 11.58\text{ 美元}$；
    - 扣除 $13:00$ 前把热容从 $24.0\,^\circ\text{C}$ 预冷压低 $1.0\,\text{K}$ 至 $23.0\,^\circ\text{C}$ 额外充入的蓄冷量 $10.0\,\text{kWh}_{\text{th}}$（在高 $\text{COP}_1 = 4.50$、低电价 $0.08$ 美元/kWh 下完成，额外耗电仅 $\frac{10.0}{4.50} = 2.22\,\text{kWh}$，电费成本仅 **$0.18\text{ 美元}$**！注意晚间 $17:30$ 下班前还可利用 $24.0 \to 25.8\,^\circ\text{C}$ 已抬高的终态少供 $18.0\,\text{kWh}_{\text{th}}$ 关机滑行冷量）：
    - 仅这一个午后尖峰周期，**净电费从 $13.87$ 美元降至 $11.58 + 0.18 = \mathbf{11.76\text{ 美元}}$（单窗口削减尖峰负荷 $16.5\%$、净省电费 $15.2\%$；若计入傍晚提前关机释放残余冷量 $18\,\text{kWh}_{\text{th}}$，单日下午总电费直降 $28\%\text{--}33\%$）**！

---

## 4 L2/L3/L6 BACnet（ASHRAE 135-2020）协议映射与 16 级优先级防呆状态机

在真实商业楼宇中落地边缘 MPC 或强化学习（Safe RL [6]），最大的工程事故源不是算法不收敛，而是**协议写冲突与断网锁死**。工业级集成必须严格遵守 **ANSI/ASHRAE Standard 135-2020（BACnet）** 命令仲裁规范 [1]：

### 4.1 BACnet 对象映射与 COV 流量抑制

- **只设“设定点（Setpoint）”，不越级直接捅底层阀门**：边缘 AI 引擎通常仅改写空气处理机组（AHU）送风温度设定点、冷机出水温度设定点或各分区变风量箱（VAV）室温设定点对应的 **`Analog Value (AV)` / `Analog Output (AO)` 对象属性 `Present_Value`（Property ID `85`）**，而把 $1\,\text{Hz}$ 阀门防喘振快速跟踪留给现场 DDC 原生 PID 闭环。
- **COV（Change of Value）事件订阅**：一栋超高层写字楼常有 $15,000\text{--}40,000$ 个 BACnet 点位；若边缘网关用 `ReadPropertyMultiple` 在 RS-485（BACnet MS/TP 波特率仅 $38.4\text{--}76.8\,\text{kbps}$）总线上暴力每秒全量轮询，会直接把老旧楼控网桥打瘫。必须使用 `SubscribeCOV` 服务设定物理死区（如温度变化 $\ge 0.2\,^\circ\text{C}$、功率变化 $\ge 1.0\,\text{kW}$ 才推送），将现场总线报文量削减 $85\%$ 以上。

### 4.2 BACnet 16 级 `Priority_Array` 命令仲裁与断网 `NULL` 释放状态机

BACnet 标准为每一个可命令对象内置了一个长度为 16 的硬件优先级槽位数组 `Priority_Array[1..16]`（数值越小优先级越高，DDC 永远执行当前非 `NULL` 的最高优先级槽位值；若 16 个槽位全为 `NULL`，则执行保底属性 `Relinquish_Default`） [1]：

| 优先级槽位 | ASHRAE 135 标准法定用途 | 智慧楼宇 AI 接入硬边界与故障降级动作 |
|-----------|------------------------|-----------------------------------|
| **`1` & `2`** | `Manual-Life Safety` / `Automatic-Life Safety` | **绝对禁区**：消防报警联动防排烟风阀、强切非消防空调电源专用，AI 账户在 BACnet 防火墙/网关层物理剥夺槽位 `1~7` 写权限 |
| **`5`** | `Critical Equipment Control` | **设备防冻/防喘振硬保护**：如盘管防冻开关、冷水机组最小流量联锁 |
| **`8`** | `Manual Operator` | **物业工程师人工手动接管**：当租户投诉过冷、运维员在 BMS 画面切“手动 $23\,^\circ\text{C}$”写入槽位 `8` 时，**天然压制槽位 `11` 的 AI 指令，确保人工随时一票否决 AI** |
| **`11`（或 `12`）** | **边缘 MPC / RL 节能优化器专属槽位** | AI 策略限定仅在 `[21.5 °C, 26.5 °C]` 安全限幅框内向槽位 `11` 写入设定点，并每 $5\,\text{min}$ 刷新带生存期（TTL）的心跳 |
| **`16` / `Relinquish_Default`** | DDC 本地保底默认设定点 | **断网安全兜底**：当边缘 AI 容器崩溃、云边断网或室温传感器掉线超过 $10\,\text{min}$ 时，本地看门狗自动向槽位 `11` 发送 **`Present_Value = NULL`（释放控制权 Relinquish）**，DDC 零扰动平滑退回本地默认 $24.0\,^\circ\text{C}$ 常规 PID 运行！ |

同时，新建与改造楼宇应启用 **ASHRAE 135-2020 Annex AB 定义的 BACnet/SC（Secure Connect）** 架构，用基于双向 X.509 证书鉴权的 TLS 1.3 WebSocket 集线器取代明文 UDP 广播（BBMD），堵死内网伪造广播帧篡改全楼空调设定点的攻击路径 [1]。

---

## 5 失效边界与工程陷阱

1. **只控显热温度导致梅雨季室内相对湿度失控结露**：在中国南方梅雨季或沿海夏季，若 AI 策略为了省冷机功耗盲目把冷机冷冻水出水温度从 $7\,^\circ\text{C}$ 抬高到 $12\,^\circ\text{C}$，虽然室内干球温度还能勉强维持在 $25.5\,^\circ\text{C}$，但表冷器盘管表面温度高于空气露点温度，**彻底丧失冷凝除湿能力**！结果室内相对湿度飙升至 $> 75\%\ \text{RH}$，不仅让体感闷热黏腻（$\text{PMV}$ 水汽项恶化），还会在冷梁天花板表面结露滴水滋生霉菌。**硬约束**：优化目标必须把空气比焓与露点湿度（$\text{RH} \in [40\%, 65\%]$）纳入硬不等式约束。
2. **存量楼宇“阀门内漏与传感器失准”吃光算法收益**：投入高阶 RL/MPC 前若不做机电设备调适（Retro-commissioning），现场常会发现电动二通水阀阀芯磨损关不严（指令开度 $0\%$ 仍在走 $30\%$ 冷冻水，同时末端电再热器又开电加热抵消过冷——冷热对冲巨额浪费！），或者回风管温度探头掉了挂在吊顶热空气层里长年偏高 $+3\,^\circ\text{C}$。在未修复底层阀门卡涩与传感器偏差前，任何 AI 控制算法都是在脏数据上空转。

---

## 参考文献

[1] ASHRAE, *ANSI/ASHRAE Standard 135-2020: BACnet — A Data Communication Protocol for Building Automation and Control Networks* (including Annex AB: BACnet Secure Connect), American Society of Heating, Refrigerating and Air-Conditioning Engineers, 2020.

[2] ASHRAE, *ANSI/ASHRAE Standard 62.1-2022: Ventilation and Acceptable Indoor Air Quality*, Atlanta, GA, USA: ASHRAE, 2022.

[3] ISO, *Ergonomics of the thermal environment — Analytical determination and interpretation of thermal comfort using calculation of the PMV and PPD indices and local thermal comfort criteria*, ISO 7730:2005, Nov. 2005; P. O. Fanger, *Thermal Comfort: Analysis and Applications in Environmental Engineering*, New York, NY, USA: McGraw-Hill, 1970.

[4] ASHRAE, *ANSI/ASHRAE Standard 55-2023: Thermal Environmental Conditions for Human Occupancy*, Atlanta, GA, USA: ASHRAE, 2023.

[5] J. Drgoňa et al., "All you need to know about model predictive control for buildings," *Annual Reviews in Control*, vol. 50, pp. 190–232, 2020.

[6] L. Yu, S. Qin, M. Zhang, C. Shen, T. Jiang, and X. Guan, "A Review of Deep Reinforcement Learning for Smart Building Energy Management," *IEEE Internet of Things Journal*, vol. 8, no. 15, pp. 12046–12063, Aug. 2021.

[7] 中华人民共和国住房和城乡建设部, *绿色建筑评价标准 (GB/T 50378-2024)*, 2024.
