---
schema_version: '1.0'
id: digital-twin-iiot
title: 数字孪生与工业 IoT
layer: 7
content_type: survey
difficulty: advanced
reading_time: 30
prerequisites:
  - digital-twin-computing
  - iiot-predictive-maintenance
  - opc-ua-information-model-iot
  - digital-twin-edge-offloading
tags:
  - 数字孪生
  - IIoT
  - ISO 23247
  - 预测仿真
  - 能源优化
  - 5G
  - PINN
  - 虚拟调试
---
# 数字孪生与工业 IoT

制造业大量冠以“车间数字孪生（Digital Twin, DT）”名义的改造项目，上线后只剩一块大屏播放三维产线漫游动画，后台每 5 秒通过 Modbus TCP 轮询几个寄存器刷新弹窗数字——这种静态三维看板既不能给精密机床做微米级热伸长在线误差补偿，也不能在新产线投产前校验 PLC 互锁死锁（虚拟调试 Virtual Commissioning），更无法在变工况下做设备退化与能耗寻优。

真正能介入工业制造闭环的数字孪生系统（遵循 **ISO 23247:2021** 制造数字孪生四域架构 [1]），必须解决两道硬核物理与网络问题：
1. **常微分方程（ODE）状态漂移与同步频率耦合**：物理过程按连续时间微分方程演化，而虚拟模型靠离散网络报文校正；一旦采集传输延迟 $\tau$ 过大或物理参数（如摩擦系数、换热热阻）随磨损漂移而未做状态滤波闭环，虚拟体在几十秒内就会与真实机台分道扬镳。
2. **多机并发下的确定性总线与空口预算**：一条离散制造产线动辄数十台数控机床（CNC）与工业机器人以 $100\text{--}1000\,\text{Hz}$ 吐出高频状态流，传统 TCP 轮询的排队抖动会直接击穿毫秒级同步窗口，必须在 L2/L3 引入 **OPC UA PubSub（IEC 62541-14:2020）+ 时间敏感网络（TSN）** 确定性管道 [2][3]。

---

## 1 ISO 23247 四域映射与工业全栈架构

ISO 23247-2:2021 将制造业数字孪生严格解耦为四个交互域：**可观测制造要素（OME）**、**数据采集与设备控制实体（DCDCE）**、**核心数字孪生实体（Core Entity）**与**用户应用实体（User Entity）** [1]。结合工业资产管理壳标准 **IEC 63278-1:2023（Asset Administration Shell, AAS）** [4]，完整的 L1–L6 工业孪生技术栈如下：

```mermaid
flowchart TB
    subgraph OME["L1 可观测制造要素 (OME: 物理产线与硬件联锁)"]
        CNC["五轴 CNC / 工业机械臂伺服轴<br/>(光栅尺/编码器 1 kHz · 主轴电流 · PT100 温度)"]
        Proc["流程工业单元 (精馏塔/注塑机/空压站)<br/>(压力 · 流量 · 阀门开度 10~100 Hz)"]
        Safety["硬件安全 PLC (IEC 61508 SIL 3)<br/>(光幕 · 软硬超程限位 · 急停硬件回路)"]
    end

    subgraph Network["L2/L3 确定性采集与传输层 (DCDCE)"]
        gPTP["IEEE 802.1AS-2020 gPTP 亚微秒时钟源"]
        TSN["OPC UA PubSub UADP (EtherType 0xB62C)<br/>+ IEEE 802.1Qbv 时间感知整形器 (TAS)"]
        CPE["5G 工业专网 URLLC (3GPP Rel-16/17)<br/>(移动 AGV / 旋转台无线接入)"]
    end

    subgraph CoreDT["L4/L5 核心数字孪生实体 (边缘实时核 + 云端重仿真核)"]
        EKF["边缘状态估计与参数联合辨识核<br/>(EKF / UKF 在线校正物理 ODE 漂移参数)"]
        ROM["边缘降阶机理模型 / PINN 代理模型<br/>(主轴热变形软测量 · 动力学力矩残差监控)"]
        VC["工作站/云端高保真虚拟调试与排产推演<br/>(FMI/FMU 多物理场联合仿真 · PLC 硬件在环 HIL)"]
        AAS["IEC 63278-1 资产管理壳 (AAS) 语义子模型"]
    end

    subgraph SecGov["L6 安全护栏与运维应用实体 (User Entity)"]
        Guard["新息残差门禁 (3σ 漂移自动退回只读影子模式)"]
        App["在线热误差补偿 · 虚拟调试 · 空压/冷站 MPC 节能"]
    end

    CNC --> TSN
    Proc --> TSN
    gPTP -.->|"同步偏差 < 1 μs"| TSN
    CPE --> TSN
    TSN -->|"128 B 定长无代理组播帧"| EKF
    EKF --> ROM
    ROM --> Guard
    Guard -->|"补偿偏置量经安全 PLC 限幅"| Safety
    Safety --> CNC
    EKF -->|"死区压缩增量流"| AAS
    AAS --> VC
    VC --> App
```

### 四类工业数字孪生模型的算力与保真度分工

工业现场绝不会用单一三维网格模型包打天下，而是按控制周期切分模型形态 [5][6]：

| 模型形态 | 数学表达与输入输出 | 单步求解耗时 | 部署位置与核心工业用途 |
|---------|------------------|------------|----------------------|
| **几何与运动学模型** | 刚体齐次变换链 $\mathbf{T}_i(\mathbf{q}) \in SE(3)$ + 包围盒距离树 | $0.05\text{--}0.5\,\text{ms}$ | **边缘工控机 / HIL 台架**：多机干涉防撞、PLC 虚拟调试 I/O 触发验证 |
| **集总参数机理/降阶模型（ODE / ROM）** | 状态空间微分方程 $\dot{\mathbf{x}} = f(\mathbf{x},\mathbf{u};\boldsymbol{\theta})$ 或本征正交分解（POD）前 $r$ 阶模态 | $0.1\text{--}2.0\,\text{ms}$ | **边缘快环软测量**：无法直接插传感器的内部状态估计（主轴热伸长、反应釜内芯温度） |
| **物理信息混合模型（PINN / 灰箱残差）** | 已知机理方程 $\dot{\mathbf{x}}_{\text{phy}}$ + 神经网络拟合未知摩擦/结垢残差 $g_\phi(\mathbf{x},\mathbf{u})$ [7] | $1\text{--}10\,\text{ms}$ | **车间边缘 MEC 服务器**：轴承/刀具非线性退化跟踪、跨工况能耗预测 |
| **全阶三维多物理场（FEM / CFD）** | 百万网格偏微分方程（Navier-Stokes / 热弹耦合有限元） | 数分钟至数小时 | **离线HPC / 云端慢环**：新工艺窗口探索、为边缘 ROM 生成高保真训练快照 |

---

## 2 L2/L3 链路账本：OPC UA PubSub over TSN 帧结构与时延预算

传统 SCADA 使用的 OPC UA Client/Server（基于 TCP 会话轮询）在面对数十台高速运动装备同步时，TCP 拥塞重传与操作系统协议栈上下文切换会产生 $5\text{--}50\,\text{ms}$ 的长尾抖动。高实时工业孪生在车间骨干网普遍转向 **OPC UA PubSub UADP（IEC 62541-14:2020 二层无代理以太网组播）** 叠加 **IEEE 802.1Qbv-2015 时间感知整形器（Time-Aware Shaper, TAS）** [2][3]。

### 2.1 单台五轴 CNC 边缘孪生状态帧字节拆解

以 $f_s = 1\,\text{kHz}$（周期 $T_{\text{cyc}} = 1.0\,\text{ms}$）同步一台五轴联动加工中心为例，直接映射到以太网二层（EtherType `0xB62C`）的紧凑二进制帧结构为：

| 协议层字段 | 字节长度 | 包含内容与单位规格 |
|-----------|---------|------------------|
| **以太网二层 + 802.1Q 头** | $18\,\text{B}$ | 目的组播 MAC（6 B）+ 源 MAC（6 B）+ 802.1Q VLAN/PCP 优先级 7 标签（4 B）+ EtherType `0xB62C`（2 B） |
| **UADP NetworkMessage 头** | $14\,\text{B}$ | 版本与标志位（2 B）+ PublisherId（`UInt32`，4 B）+ WriterGroupId（2 B）+ SequenceNumber（2 B）+ GroupVersion（4 B） |
| **DataSetMessage 净载荷** | $92\,\text{B}$ | gPTP 硬件采样时间戳（`UInt64` ns，8 B）+ 5 轴实测位置/速度/q轴电流（$15\times\texttt{float32} = 60\,\text{B}$）+ 主轴转速/有功功率/3 路轴承与壳体 PT100 温度（$5\times\texttt{float32} = 20\,\text{B}$）+ 刀号与 PLC 状态掩码（4 B） |
| **以太网帧校验 FCS** | $4\,\text{B}$ | CRC-32 硬件校验 |
| **单帧物理层总长（含前导码+IFG）** | **$128\,\text{B}$**（线速占 $148\,\text{B}$） | 二层帧 $128\,\text{B}$ + 前导码/SFD（8 B）+ 帧间间隙 IFG（12 B）$= 148\,\text{B}$ 物理线路开销 |

### 2.2 整车间 60 台高速机台 $1\,\text{ms}$ TSN 周期链路与时延预算

设整条智能制造产线共有 **60 台**同规格五轴 CNC 与六轴机器人，接入 $1\,\text{Gbps}$ 全双工 TSN 工业以太网（最多跨越 4 跳交换机汇聚至车间边缘孪生服务器）：
1. **周期带宽占用率**：每 $1\,\text{ms}$ 周期内 60 台设备各发 1 帧，物理层总传输字节数为 $60 \times 148\,\text{B} = 8,880\,\text{Bytes} = 71,040\,\text{bits}$。在 $1\,\text{Gbps}$（$1\,\text{bit} = 1\,\text{ns}$）线速下，全部 60 帧串行排空耗时仅为：

    $$
    T_{\text{tx,total}} = \frac{71,040\,\text{bits}}{10^9\,\text{bit/s}} = \mathbf{71.04\,\mu\text{s}}
    $$

    **仅占 $1\,\text{ms}$ 控制周期带宽的 $7.1\%$**！
2. **IEEE 802.1Qbv 门控时延上界**：在交换机端口配置门控列表（Gate Control List, GCL），在每个 $1\,\text{ms}$ 周期起始前开启 **$12.3\,\mu\text{s}$ 保护带（Guard Band，恰好排空一帧最大 $1542\,\text{B}$ 普通 IT 背景以太网包）**，随后开启 $120\,\mu\text{s}$ 专属高优先级孪生窗口（PCP=7）。计入 4 跳交换机直通转发延迟（$4 \times 3.5\,\mu\text{s} = 14\,\mu\text{s}$）与 $200\,\text{m}$ 光纤传播延迟（$1.0\,\mu\text{s}$），**60 台设备的最坏端到端网络传输延迟严格锁定在 $\tau_{\text{net}} \le 86\,\mu\text{s}$，抖动 $< 1\,\mu\text{s}$**，剩余 $867\,\mu\text{s}$ 窗口仍可无损跑高清质检相机与 MES 文件传输。

---

## 3 L4/L5 物理 ODE 状态同步延迟与漂移误差手算账本

为什么工业数字孪生不能只在投产时标定一次物理参数就“开环直跑”？我们以精密加工中最具代表性的**电主轴热力学-热伸长一阶常微分方程（ODE）在线软测量孪生**为例，把传输滞后、离散步长与物理参数失配引发的误差一步步算透。

### 3.1 物理 ODE 与开环漂移误差方程

高速电主轴内部的刀具悬伸端无法在切削过程中直接贴位移传感器，但刀尖轴向热伸长 $\Delta L(t)$ 又是决定孔深与端面精度的头号误差源。主轴轴承与电机损耗发热过程遵循一阶集总热平衡 ODE：

$$
C_{\text{th}}\frac{\mathrm{d}T(t)}{\mathrm{d}t} = P_{\text{heat}}(t) - \frac{T(t) - T_{\text{amb}}}{R_{\text{th}}}, \qquad \Delta L(t) = \alpha_L L_{\text{eff}}\big(T(t) - T_0\big)
$$

其中：
- $T(t)$ 为主轴核心等效温度（单位 $\text{K}$），$T_{\text{amb}}$ 为环境/冷却液基准温度，$T_0$ 为冷态对刀基准温度；
- $P_{\text{heat}}(t)$ 为由主轴实测电流与转速折算的瞬时生热功率（单位 $\text{W}$）；
- $C_{\text{th}}$ 为主轴组件等效热容（单位 $\text{J/K}$），$R_{\text{th}}$ 为主轴向冷却水套与环境散逸的等效热阻（单位 $\text{K/W}$），热时间常数为 $\tau_{\text{th}} = R_{\text{th}} C_{\text{th}}$；
- $\alpha_L$ 为主轴钢材线膨胀系数（单位 $\text{K}^{-1}$），$L_{\text{eff}}$ 为主轴受热有效悬伸长度（单位 $\text{m}$）。

当孪生体以名义标定热阻 $\hat{R}_{\text{th}}$（与真实服役热阻存在冷却水垢/流量波动失配 $\Delta R_{\text{th}} = R_{\text{th}} - \hat{R}_{\text{th}}$）、功率采集传输滞后 $\tau$ 及状态校正间隔 $\Delta t_{\text{sync}}$ 运行时，若在两次测量校正之间仅靠物理 ODE 开环积分，温度估计误差 $e_T(\Delta t_{\text{sync}}) = T(\Delta t_{\text{sync}}) - \hat{T}(\Delta t_{\text{sync}})$ 包含两项叠加：

$$
\lvert e_T(\Delta t_{\text{sync}}) \rvert \approx \underbrace{\left\lvert \frac{\mathrm{d}T}{\mathrm{d}t} \right\rvert \tau}_{\text{链路滞后瞬态误差}} + \underbrace{P_{\text{heat}}\,\lvert \Delta R_{\text{th}} \rvert \left(1 - e^{-\Delta t_{\text{sync}} / (R_{\text{th}} C_{\text{th}})}\right)}_{\text{参数失配在同步间隔内的 ODE 积分漂移}}
$$

### 3.2 不跳步手算算例：$3.0\,\mu\text{m}$ 精密镗孔公差下的开环孪生 vs 边缘 EKF 闭环孪生

给定车间一台五轴卧式加工中心实测物理参数：
- 有效悬伸长 $L_{\text{eff}} = 0.25\,\text{m}$，轴承钢线膨胀系数 $\alpha_L = 11.5 \times 10^{-6}\,\text{K}^{-1}$，即温度每偏差 $1.0\,\text{K}$，刀尖轴向位置偏差：

    $$
    k_L = \alpha_L L_{\text{eff}} = 11.5 \times 10^{-6} \times 0.25 = \mathbf{2.875 \times 10^{-6}\,\text{m/K}} = \mathbf{2.875\,\mu\text{m/K}}
    $$

- 航空铝合金壳体精密镗孔要求热伸长软测量补偿残差 **$\lvert \delta L \rvert \le 3.0\,\mu\text{m}$**，反推允许的最大核心温度估计误差硬上限为：

    $$
    \lvert e_T \rvert_{\max} = \frac{3.0\,\mu\text{m}}{2.875\,\mu\text{m/K}} = \mathbf{1.043\,\text{K}}
    $$

- 工况突变：主轴从待机切入 $15,000\,\text{rpm}$ 重切削，折算发热功率阶跃至 $P_{\text{heat}} = 1,200\,\text{W}$；主轴等效热容 $C_{\text{th}} = 4,000\,\text{J/K}$，出厂标称热阻 $\hat{R}_{\text{th}} = 0.025\,\text{K/W}$；因半年服役后冷却水套轻微结垢且流量下降，真实热阻升至 $R_{\text{th}} = 0.030\,\text{K/W}$（失配 $\Delta R_{\text{th}} = +0.005\,\text{K/W}$，真实热时间常数 $\tau_{\text{th}} = 0.030 \times 4000 = 120\,\text{s}$）。

逐一对比三种孪生状态同步策略：

1. **方案 A：无在线温度闭环的纯机理开环孪生（或 $90\,\text{s}$ 慢轮询云看板）**
    - 稳态极限温升漂移：$P_{\text{heat}}\Delta R_{\text{th}} = 1200 \times 0.005 = 6.00\,\text{K}$；
    - 仅在 $\Delta t_{\text{sync}} = 90\,\text{s}$ 未校正窗口内，ODE 自由演化累积的温度漂移就已经达到：

        $$
        \lvert e_T(90\,\text{s}) \rvert = 6.00 \times \left(1 - e^{-90/120}\right) = 6.00 \times (1 - 0.4724) = \mathbf{3.166\,\text{K}}
        $$

    - 折算刀尖轴向补偿错位：$3.166 \times 2.875 = \mathbf{9.10\,\mu\text{m}}$（**超出 $3.0\,\mu\text{m}$ 公差上限 $3.03$ 倍，工件直接报废**）。

2. **方案 B：边缘 $10\,\text{Hz}$ 同步（$\Delta t_{\text{sync}} = 0.1\,\text{s}$，链路延迟 $\tau = 2\,\text{ms}$）+ 扩展卡尔曼滤波（EKF 状态-参数联合跟踪）**
    - 将状态向量扩维为 $\mathbf{z}_k = [T_k,\ R_{\text{th},k}]^\top$，每 $\Delta t_{\text{sync}} = 0.1\,\text{s}$ 读取一次埋在轴承外圈座孔的 PT100 温度测量值（A 级精度，测量噪声标准差 $\sigma_v = 0.15\,\text{K}$）做卡尔曼新息修正；
    - 切削初段最大升温速率 $\left\lvert \frac{\mathrm{d}T}{\mathrm{d}t} \right\rvert_{\max} = \frac{P_{\text{heat}}}{C_{\text{th}}} = \frac{1200}{4000} = 0.30\,\text{K/s}$，$2\,\text{ms}$ 传输延迟引入的滞后误差仅为 $0.30 \times 0.002 = 0.0006\,\text{K}$；
    - 单步 $0.1\,\text{s}$ 预测步内的参数失配增量仅为 $6.00 \times (1 - e^{-0.1/120}) = 0.0050\,\text{K}$；经过约 $15\text{--}25$ 步（$< 3\,\text{s}$）卡尔曼增益收敛后，在线辨识的 $\hat{R}_{\text{th}}$ 收敛至真实值 $0.030\,\text{K/W}$ 附近，稳态后验温度均方根误差压低至 $\sigma_{\text{post}} \approx 0.09\,\text{K}$（$3\sigma$ 上界 $0.27\,\text{K}$）；
    - 折算刀尖轴向补偿残差上界：$0.27 \times 2.875 = \mathbf{0.78\,\mu\text{m} \le 3.0\,\mu\text{m}}$（**留有 $74\%$ 安全裕度**）。

---

## 4 三大核心工业应用场景与一手基准

1. **虚拟调试（Virtual Commissioning, SiL / HiL）**：在新产线机械安装前，用遵循 **FMI 3.0（Functional Mock-up Interface, 2022）** 标准的运动学与传感器仿真单元（FMU）对接真实 PLC 控制器（Hardware-in-the-Loop, HiL），通过 PROFINET / EtherCAT 仿真卡以 $1\text{--}4\,\text{ms}$ 周期欺骗真实 PLC 的数字/模拟 I/O，提前暴露顺序功能图（SFC）中的夹具干涉、光电开关抖动竞态与急停恢复死锁 [5][8]。
2. **流程工业与设施制冷模型预测控制（MPC）节能**：在半导体洁净室冷站、数据中心与化工空压站中，利用校准后的热流体灰箱数字孪生在未来 $1\text{--}4\,\text{h}$ 滚动窗口内预测冷负荷与湿球温度响应，动态寻优冷水机组出水温度、冷却塔逼近度与水泵变频组合。例如 DeepMind 与 Google 数据中心冷却控制在严格安全边界内利用预测模型与闭环推荐降低了冷却系统分项能耗并改善了电源使用效率（PUE） [9][10]。工程审计时必须严格区分“冷却辅机分项节电率”与“全站总耗电（PUE）下降率”，严禁把冷机局部节电百分比直接乘到全厂总电表上。
3. **机理+数据混合的预测性维护（Physics-Informed PdM）**：在真实故障样本极度匮乏的重型装备（燃气轮机、风电齿轮箱）上，用数字孪生仿真正常工况下的理论振动/温度/压差基线，将实测值与孪生基线的**物理残差向量**送入异常检测器，大幅削减变负载、变环境温度引发的误报警 [6][7]。

---

## 5 L6 安全护栏与断网降级状态机

当数字孪生从“只读可视化”迈向“在线参数下发（如刀补偏置写入 CNC 宏变量、冷站设定点写入 BMS）”时，必须建立三道硬防线：

1. **新息残差 $3\sigma$ 自动熔断状态机**：
    - `CLOSED_LOOP_ACTIVE`：当传感器时间戳新鲜度 $\text{AoI} < 2\,\Delta t_{\text{sync}}$ 且滑动窗口卡尔曼新息残差 $\lVert y_k - h(\hat{\mathbf{x}}_{k|k-1}) \rVert < 3\sigma_v$ 时，允许向现场控制器写入限幅后的微调偏置量（如 CNC 每次刀补步进硬限幅 $\le 2.0\,\mu\text{m}$）；
    - `DEGRADED_HOLD`（网络连续丢包 $\ge 3$ 帧或 gPTP 失锁）：冻结最后一次有效补偿偏置，禁止基于无测量反馈的开环 ODE 外推继续改写现场寄存器，同时向操作台发黄色通讯降级告警；
    - `SHADOW_FALLBACK`（传感器故障或工况越界导致残差突破 $3\sigma_v$ 持续 $1.0\,\text{s}$）：立即撤回写权限退回**只读影子监控模式**，由现场 PLC / CNC 原生闭环接管，并触发异常快照落盘等待重标定。
2. **硬件安全 PLC 终审制（IEC 61508 / ISO 13849-1:2023）**：任何运行在 Linux 容器、GPU 服务器或 5G MEC 上的数字孪生程序均属于非安全级（Non-SIL）软件组件，严禁绕过现场安全 PLC 的软硬超程限位、扭矩限幅与急停安全继电器直驱伺服轴。
3. **核心工艺模型驻留与防逆向（IEC 62443）**：高精度数字孪生包含精确的模具热流道参数、化学反应动力学常数与节拍瓶颈，等同于工厂核心工艺配方。与上下游供应链或公有云协同交互时，核心机理 FMU 与权重应保留在厂内边缘 MEC，对外仅通过 AAS 标准子模型暴露脱敏后的产能状态、交期与碳足迹汇总接口 [4]。

---

## 6 失效边界与工程代价

1. **全阶仿真与实时控制的“维度诅咒”**：一套包含十万级有限元网格的焊接热变形或流体 CFD 模型单步迭代需数分钟，根本不可能塞进 $10\,\text{ms}$ 边缘控制环。强行在线跑粗糙网格会丢失局部应力集中，正确路径只能是“离线全阶采样 $\to$ 奇异值分解提取 POD/神经网络降阶模型（ROM）$\to$ 边缘毫秒级推理 + 在线残差校验” [6]。
2. **产线改型后的“孪生腐烂（Twin Rot）”维护税**：离散制造车间频繁更换工装夹具、调整传感器安装孔位或升级 PLC 梯形图程序。若没有把 CAD/PLM 变更、PLC 变量表导出与 AAS 语义映射接入自动化 CI/CD 回归流水线，人工逐点对齐几千个 OPC UA 节点标签的维护成本往往在投产 6 个月内就让数字孪生模型彻底失准废弃。
3. **车间无线空口尾延迟击穿快环**：在 5G 工业专网或 Wi-Fi 6 环境下，行车吊装大型金属构件产生的非视距（NLOS）快衰落与基站切换会将 P99.9 空口上行时延从标称 $10\,\text{ms}$ 推高至 $50\text{--}120\,\text{ms}$ [11]。因此，小于 $10\,\text{ms}$ 的轴级运动控制孪生必须走有线 TSN/工业以太网，无线链路仅承载移动 AGV 调度与数十毫秒级工艺监控闭环。

---

## 参考文献

[1] ISO, *Automation systems and integration — Digital twin framework for manufacturing — Part 1: Overview and general principles, Part 2: Reference architecture, Part 3: Digital representation of manufacturing elements, & Part 4: Information exchange*, ISO 23247-1:2021 to ISO 23247-4:2021, Oct. 2021.

[2] IEC, *OPC Unified Architecture — Part 14: PubSub*, IEC 62541-14:2020, International Electrotechnical Commission, 2020.

[3] IEEE, *IEEE Standard for Local and Metropolitan Area Networks — Bridges and Bridged Networks — Amendment 25: Enhancements for Scheduled Traffic (IEEE Std 802.1Qbv-2015)* & *Timing and Synchronization for Time-Sensitive Applications (IEEE Std 802.1AS-2020)*, IEEE, 2015 / 2020.

[4] IEC, *Asset Administration Shell for industrial applications — Part 1: Asset Administration Shell structure*, IEC 63278-1:2023, Dec. 2023.

[5] M. Grieves and J. Vickers, "Digital Twin: Mitigating Unpredictable, Undesirable Emergent Behavior in Complex Systems," in *Transdisciplinary Perspectives on Complex Systems*, Cham, Switzerland: Springer, 2017, pp. 85–113.

[6] F. Tao, H. Zhang, A. Liu, and A. Y. C. Nee, "Digital Twin in Industry: State-of-the-Art," *IEEE Transactions on Industrial Informatics*, vol. 15, no. 4, pp. 2405–2415, Apr. 2019.

[7] M. Raissi, P. Perdikaris, and G. E. Karniadakis, "Physics-informed neural networks: A deep learning framework for solving forward and inverse problems involving nonlinear partial differential equations," *Journal of Computational Physics*, vol. 378, pp. 686–707, Feb. 2019.

[8] Modelica Association, *Functional Mock-up Interface Specification*, Version 3.0, May 2022, https://fmi-standard.org/.

[9] R. Evans and J. Gao, *DeepMind AI Reduces Google Data Centre Cooling Bill by 40%*, DeepMind Technical Report / Blog, Jul. 2016.

[10] N. Lazic et al., "Data center cooling using model-predictive control," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 31, Montreal, QC, Canada, Dec. 2018, pp. 3814–3823.

[11] 5G-ACIA, *Integration of 5G with Time-Sensitive Networking for Industrial Communications*, 5G Alliance for Connected Industries and Automation White Paper, Feb. 2021.
