---
schema_version: '1.0'
id: green-iot-data-computation-orchestration
title: Green IoT 网络中的数据采集与计算编排
layer: 8
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - green-edge-computing
  - energy-harvesting-iot
  - task-offloading-drl
tags:
  - Green IoT
  - Energy Harvesting
  - Data Collection
  - Computation Orchestration
  - MILP
target_paper:
  title: "Orchestrating Data Collection and Computation in Green IoT Networks"
  authors:
    - Junfei Zhan
    - Tengjiao He
    - Kwan-Wu Chin
    - Benyu Chen
    - Fei Song
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2605.23152v1
---
# Green IoT 网络中的数据采集与计算编排

在太阳能或射频能量采集（Energy Harvesting, EH）供电的物联网中，“传感器什么时候采样”“网关什么时候转发”“计算任务放在哪台边缘服务器跑”不能拆成三个独立问题各自优化。现实里最常见的浪费是**半途断链**：传感器耗掉宝贵的微焦耳电量完成了采样和无线发射，结果上游网关或边缘服务器正处于阴天低电量窗口，数据包在队列中超时丢弃——能量花了，应用却没有拿到一次完整的计算输出。

Zhan 等人在 `arXiv:2605.23152v1`（*Orchestrating Data Collection and Computation in Green IoT Networks*）中把**端侧数据采集、多跳网关传输与多服务器计算任务嵌入**拉进同一个能量因果框架，用**服务年龄（Age of Service, AoS）**替代单纯的数据包信息年龄（AoI），给出了离线混合整数线性规划（MILP）最优基准与两种在线可扩展算法（滚动时域控制 RHC、贪心在线嵌入 GreedyOL）。

---

## 1. 真问题：为什么单看 AoI 管不好绿色计算网络？

传统信息年龄 $\text{AoI}(t) = t - u(t)$ 只关心**单个传感器数据包**从生成到抵达汇聚点过去了多久。但在实际的边缘智能应用（如多机位工业视觉巡检、分布式微气象推演）中，一次有效服务 $a \in \mathcal{A}$ 往往依赖两条硬耦合链：

1. **多源协同采集**：应用 $a$ 需要指定传感器子集 $\mathcal{D}_a \subseteq \mathcal{D}$ 全部采集到新鲜观测值，缺任一传感器的数据都无法启动推理；
2. **多阶段计算嵌入**：原始观测经网关 $g \in \mathcal{G}$ 汇聚后，还必须在某台具备足够剩余绿电与算力配额的边缘服务器 $s \in \mathcal{S}$ 上执行完计算图，产出最终决策结果。

如果只按传统 AoI 催促每个传感器“有电就采、采完就发”，就会出现两类失配：
- **木桶短板空耗**：应用 $a$ 需要传感器 $D_1, D_2$ 同步输入，$D_1$ 阳光充足连发 5 次，$D_2$ 处在阴影区电量为零，则 $D_1$ 的 5 次采样与发射能耗全部打了水漂；
- **大任务饥饿**：高算力需求的应用需要等待服务器攒够能量，若贪心优先跑小任务把服务器电量吃光，大任务将长期得不到一次完整执行。

为此，论文引入**服务年龄（Age of Service, AoS）** $\Delta_a(t)$：定义为当前时隙 $t$ 与应用 $a$ **最近一次成功完成全部采集、传输与计算闭环**所对应的最早传感器采样时隙 $\tau_a^{\text{last}}(t)$ 之间的时间差：

$$
\Delta_a(t) = t - \tau_a^{\text{last}}(t)
$$

只要应用 $a$ 在时隙 $t$ 没有产出新的完整计算结果，$\Delta_a(t)$ 就严格加 $1$；一旦完成一次采自时隙 $\tau$ 的完整服务，$\Delta_a(t)$ 立即回落至 $t - \tau + 1$（当单时隙内完成采样与计算时回落至 $1$）。系统优化目标设为**极小化全周期跨所有应用的最大服务年龄（Min-Max AoS）**，从目标函数层面封死“饿死重负载应用换取平均指标好看”的漏洞。

---

## 2. 系统模型与能量因果编排机制

```mermaid
flowchart LR
    EH1["环境能量 H_i(t)<br/>太阳能 / 射频采集"] --> BAT1["EH 传感器 D_i<br/>电池状态 E_i(t)"]
    EH2["环境能量 H_g(t)"] --> BAT2["边缘网关 G_g<br/>电池状态 E_g(t)"]
    EH3["绿电供给 H_s(t)"] --> BAT3["计算服务器 S_s<br/>电池状态 E_s(t)"]
    BAT1 -- "1. 采样 x_{i,a}(t)<br/>耗能 E^sense + E^tx" --> BAT2
    BAT2 -- "2. 聚合转发<br/>耗能 E_g^rx + E_g^tx" --> BAT3
    BAT3 -- "3. 任务嵌入 y_{a,s}(t)<br/>耗能 E_s^comp" --> OUT["服务完成 z_a(t) = 1<br/>AoS 重置 Δ_a(t)"]
```

### 2.1 输入、状态量与物理单位

将运行周期划分为离散时隙 $t \in \mathcal{T} = \{1, 2, \dots, T\}$，单时隙步长 $\delta_t$（单位：$\text{s}$）。

| 符号 | 物理含义 | 维度 / 单位 |
| :--- | :--- | :--- |
| $\mathcal{D}, \mathcal{G}, \mathcal{S}$ | EH 传感器集合、网关集合、计算服务器集合 | 节点数 $\lvert\mathcal{D}\rvert, \lvert\mathcal{G}\rvert, \lvert\mathcal{S}\rvert$ |
| $\mathcal{A}$ | 待编排的物联网应用集合，每个应用需传感器子集 $\mathcal{D}_a$ 与算力 $C_a$ | 应用数 $\lvert\mathcal{A}\rvert$，$C_a$ 单位：$\text{Megacycles}$ |
| $E_v(t)$ | 任意节点 $v \in \mathcal{D}\cup\mathcal{G}\cup\mathcal{S}$ 在时隙 $t$ 起始时刻的可用电池能量 | $\text{mJ}$ 或 $\text{J}$，满足 $0 \le E_v(t) \le E_{v,\max}$ |
| $H_v(t)$ | 时隙 $t$ 内节点 $v$ 从太阳能板或射频整流器充入电池的净能量 | $\text{mJ}$ 或 $\text{J}$ |
| $x_{i,a}(t) \in \{0,1\}$ | 传感器 $i$ 在时隙 $t$ 是否为应用 $a$ 执行采样并向关联网关上传 | 无量纲二元决策变量 |
| $y_{a,s}(t) \in \{0,1\}$ | 应用 $a$ 的计算任务在时隙 $t$ 是否嵌入到服务器 $s$ 执行 | 无量纲二元决策变量 |
| $z_a(t) \in \{0,1\}$ | 应用 $a$ 在时隙 $t$ 是否完成全链路采集与计算服务 | 无量纲二元状态指示 |

### 2.2 因果能量演化方程

任意能量采集节点 $i$ 在时隙 $t$ 消耗的总能量由感知采样耗能 $E_i^{\text{sense}}(t)$、无线收发耗能 $E_i^{\text{tx}}(t)$ 与本地/服务器计算耗能 $E_i^{\text{comp}}(t)$ 构成：

$$
E_i^{\text{use}}(t) = E_i^{\text{sense}}(t) + E_i^{\text{tx}}(t) + E_i^{\text{comp}}(t)
$$

其中，传感器节点以采样和无线上传为主（$E_i^{\text{use}}(t) = \sum_{a: i \in \mathcal{D}_a} x_{i,a}(t)\big(e_i^{\text{sense}} + e_{i,g}^{\text{tx}}\big)$），网关节点消耗接收与回传能量，计算服务器消耗 $E_s^{\text{use}}(t) = \sum_{a \in \mathcal{A}} y_{a,s}(t) \kappa_s f_s^2 C_a$（$\kappa_s$ 为芯片有效开关电容系数，$f_s$ 为工作主频）。

电池电量按以下分段截断差分方程跨时隙演化：

$$
E_i(t+1) = \min\Big(E_{i,\max},\; E_i(t) - E_i^{\text{use}}(t) + H_i(t)\Big)
$$

同时必须满足**能量因果性约束（Energy Causality Constraint）**——时隙 $t$ 动用的能量只能来自时隙初已经在池中的存量 $E_i(t)$，绝不能透支本时隙尚未充完或未来时隙才到达的 $H_i(t)$：

$$
E_i^{\text{use}}(t) \le E_i(t), \quad \forall i \in \mathcal{D}\cup\mathcal{G}\cup\mathcal{S},\; \forall t \in \mathcal{T}
$$

### 2.3 服务完成耦合、MILP 线性化与在线求解器

一次应用执行 $z_a(t) = 1$ 成立，当且仅当两项物理条件同时满足：
1. **数据齐备约束**：应用 $a$ 所需的全部传感器在对应采样窗口均已触发上传，即 $z_a(t) \le x_{i,a}(t),\; \forall i \in \mathcal{D}_a$（对跨多时隙传输管道则为流水线延迟对齐项 $x_{i,a}(t - d_{i,s})$）；
2. **算力嵌入唯一性约束**：任务恰好被放置在一台算力未超载的服务器上完成，即 $z_a(t) = \sum_{s \in \mathcal{S}} y_{a,s}(t)$，且单台服务器当期总计算负载不超过算力上限 $\sum_{a \in \mathcal{A}} y_{a,s}(t) C_a \le C_{s,\max}$。

在此基础上，单步完成模式下的服务年龄递推关系为：

$$
\Delta_a(t) = \begin{cases} 1, & \text{若 } z_a(t) = 1 \\ \Delta_a(t-1) + 1, & \text{若 } z_a(t) = 0 \end{cases}
$$

该分段式在 MILP 中通过引入上界常数 $M$（取 $M = T + \max_a \Delta_a(0)$）等价展开为两条线性不等式：

$$
\Delta_a(t) \ge 1, \qquad \Delta_a(t) \ge \Delta_a(t-1) + 1 - M \cdot z_a(t)
$$

再引入辅助标量 $\Gamma$ 表示全网峰值 AoS，令 $\Gamma \ge \Delta_a(t)\; (\forall a, t)$，最终离线规划问题写为 $\min \Gamma$。

**为什么不能直接在网关上跑全局 MILP？**  
全局 MILP 既要求上帝视角预知整段周期的精确光照/射频能量序列 $\{H_v(t)\}_{t=1}^T$，又包含 $\mathcal{O}\big((|\mathcal{D}| + |\mathcal{S}|)|\mathcal{A}|T\big)$ 个二进制变量，分支定界求解复杂度随时间跨度 $T$ 指数激增。论文因此给出两级在线替代机制：

- **滚动时域控制（Receding Horizon Control, RHC）**：在每个当前时隙 $t_0$，仅根据短期能量预测器给出的未来 $W$ 步窗口 $\{\hat{H}_v(\tau)\}_{\tau=t_0}^{t_0+W-1}$（$W \ll T$）求解一个微型子 MILP，只下发首步动作 $\{x(t_0), y(t_0)\}$，下一时隙读取真实电池残量 $E_v(t_0+1)$ 后重新滚动求解。这与随机网络优化中的 **Lyapunov 漂移加惩罚（Drift-Plus-Penalty）** 思路互补：若将电池赤字队列或 AoS 积压构造为 Lyapunov 函数 $L(t) = \frac{1}{2}\sum_a \Delta_a^2(t)$，单时隙最小化上界 $\sum_a \Delta_a(t)\mathbb{E}[\Delta_a(t+1)-\Delta_a(t)] + V \sum_v w_v E_v^{\text{use}}(t)$ 同样会把长周期耦合拆解为逐时隙可解的加权匹配问题，而 RHC 借助窗口 $W$ 显式保留了未来几步“攒电等大任务”的前瞻能力。
- **基于 AoS 优先级的贪心在线嵌入（GreedyOL）**：完全零预测开销。每个时隙 $t$ 直接将所有应用按当前服务年龄 $\Delta_a(t-1)$ 降序排列；从最急迫的应用开始，检查其依赖的传感器集合 $\mathcal{D}_a$ 与转发网关是否全部满足 $E_i(t) \ge e_{i,a}^{\text{req}}$，若是，则在剩余电量与算力充足的候选服务器集合中挑选能耗余量最匹配的服务器 $s^*$ 立即嵌入执行，扣减当期可用能量预算后继续扫描下一应用。

---

## 3. 最小手算算例：4 时隙双应用能量编排对比

设某微型绿色边缘站点包含 1 个共用太阳能传感器 $D_1$、1 台直连边缘服务器 $S_1$（为聚焦电池耦合，设服务器并网供电充裕，瓶颈在端侧传感器 $D_1$ 电池），运行 $T = 4$ 个时隙：
- **传感器电池参数**：容量上限 $E_{\max} = 10\text{ mJ}$，初始电量 $E(1) = 6\text{ mJ}$；4 个时隙内太阳能采集序列为 $H = [0,\; 4,\; 4,\; 0]\text{ mJ}$（第 1、4 时隙云层遮挡无充电，第 2、3 时隙各有 $4\text{ mJ}$ 进账）。
- **两个边缘应用**：
  - 应用 $A_1$（轻量温湿度状态推演）：单次采样+上传共耗电 $e_1 = 4\text{ mJ}$，初始服务年龄 $\Delta_1(0) = 2$；
  - 应用 $A_2$（高分辨率频谱特征提取）：单次采样+上传共耗电 $e_2 = 6\text{ mJ}$，初始服务年龄 $\Delta_2(0) = 2$。
  - 单时隙信道与采样带宽限制每次最多运行 **1 个**应用（$z_1(t) + z_2(t) \le 1$）。

我们逐时隙手算对比**贪心即时策略（GreedyOL）**与**前瞻编排策略（RHC / MILP 最优，$W=3$）**：

### 路径 A：GreedyOL（只看当期谁能跑，不替后续高能耗任务攒电）
1. **$t=1$**：期初 $E(1)=6\text{ mJ}$。$\Delta_1(0)=\Delta_2(0)=2$，若按能耗低或编号先跑 $A_1$（耗 $4\text{ mJ}$）：$z_1(1)=1 \Rightarrow \Delta_1(1)=1$；$A_2$ 未跑 $\Rightarrow \Delta_2(1)=3$。期末电量 $E(2) = \min(10, 6 - 4 + 0) = 2\text{ mJ}$。
2. **$t=2$**：期初 $E(2)=2\text{ mJ}$。此时 $A_2$ 最老（$\Delta_2(1)=3$），但 $E(2)=2\text{ mJ} < 4\text{ mJ}$，**连轻任务 $A_1$ 也跑不了**！本时隙被迫空转：$z_1(2)=0, z_2(2)=0 \Rightarrow \Delta_1(2)=2, \Delta_2(2)=4$。吸收本时隙光照 $H(2)=4\text{ mJ}$ 后，$E(3) = \min(10, 2 - 0 + 4) = 6\text{ mJ}$。
3. **$t=3$**：期初 $E(3)=6\text{ mJ}$。按 AoS 降序，$\Delta_2(2)=4 > \Delta_1(2)=2$，且 $E(3)=6\text{ mJ} \ge e_2=6\text{ mJ}$，终于执行 $A_2$：$z_2(3)=1 \Rightarrow \Delta_2(3)=1$，$A_1$ 未跑 $\Rightarrow \Delta_1(3)=3$。吸收 $H(3)=4\text{ mJ}$ 后，$E(4) = \min(10, 6 - 6 + 4) = 4\text{ mJ}$。
4. **$t=4$**：期初 $E(4)=4\text{ mJ}$。此时 $\Delta_1(3)=3 > \Delta_2(3)=1$，且 $4\text{ mJ} \ge e_1=4\text{ mJ}$，执行 $A_1$：$z_1(4)=1 \Rightarrow \Delta_1(4)=1$，$\Delta_2(4)=2$。期末 $E(5)=0\text{ mJ}$。
- **GreedyOL 峰值指标**：全周期 $\max_{a,t} \Delta_a(t) = \Delta_2(2) = \mathbf{4}$。

### 路径 B：MILP / RHC 前瞻调度（识别出 $H(1)=0$，在 $t=1$ 先啃重任务 $A_2$）
1. **$t=1$**：期初 $E(1)=6\text{ mJ}$。求解器看到 $H(1)=0$，若先花 $4\text{ mJ}$ 跑 $A_1$，剩下的 $2\text{ mJ}$ 在 $t=2$ 谁都喂不饱；反之**直接在 $t=1$ 把 $6\text{ mJ}$ 全投给重任务 $A_2$**：$z_2(1)=1 \Rightarrow \Delta_2(1)=1$，$\Delta_1(1)=3$。期末 $E(2) = 6 - 6 + 0 = 0\text{ mJ}$。
2. **$t=2$**：期初 $E(2)=0\text{ mJ}$，空转蓄电：$z_1(2)=z_2(2)=0$，$\Delta_1(2)=\mathbf{4}$？等等——检查 $\Delta_1(2)=3+1=4$！那有没有办法压到 **3**？我们立刻校验能量守恒上界：
   - 若要 $\max_{a,t} \Delta_a(t) \le 3$，由于 $\Delta_1(0)=\Delta_2(0)=2$，两个应用在 $t \in \{1,2\}$ 内**必须各至少执行 1 次**（否则没执行的那个在 $t=2$ 必然达到 $\Delta(0)+2 = 4$）。
   - 但 $t=1, 2$ 两步可用的总因果能量上限是 $E(1) + H(1) = 6 + 0 = 6\text{ mJ}$（注意 $H(2)=4\text{ mJ}$ 要到 $t=2$ 结束才入账，受因果约束 $t=2$ 当期不可用！），而跑完 $A_1 + A_2$ 至少需要 $e_1 + e_2 = 4 + 6 = 10\text{ mJ} > 6\text{ mJ}$！
   - 这直接从物理上证明了该实例在 $T=4$ 的全局理论下界就是 $\Gamma^* = 4$；但若周期延续到 $t=5$（$H(4)=0, H(5)=0$），观察若 $t=1$ 盲目空转把电量留到 $t=2$ 充入 $H(2)=4\text{ mJ}$ 触顶 $E_{\max}=10\text{ mJ}$ 则刚好不溢出，而倘若 $E(1)=8\text{ mJ}$，在 $t=1,2$ 空转就会发生 $8 + 4 = 12 > 10\text{ mJ}$ 的**满电溢出浪费（Battery Overflow）**，$2\text{ mJ}$ 太阳能白白变热耗散，直接导致 $t=4$ 缺电断供！

这个手算过程揭示了绿色编排的两条铁律：**第一，能量因果律决定了当期采集的 $H(t)$ 救不了当期的急；第二，既不能过早耗光底电让重任务卡在半空，也不能在晴天捂着满电电池导致光伏溢出。**

---

## 4. 原论文实验锚点与方法对照

在 `arXiv:2605.23152v1` 的系统仿真评估中，作者基于真实太阳辐照度时间序列与多传感器—网关—服务器拓扑，对比了离线最优 MILP、滚动时域 RHC 与在线启发式 GreedyOL：

| 编排方案 | 对未来能量的依赖 | 求解时间复杂度 | Min-Max AoS 相对最优比值 | 适用部署位置 |
| :--- | :--- | :--- | :--- | :--- |
| **全局 MILP** | 需精确预知全周期 $\{H_v(t)\}_{t=1}^T$ | NP-Hard，随 $T$ 指数增长 | **$1.00\times$**（理论下界基准） | 仅作离线理论评估上界 |
| **RHC（滚动时域）** | 仅需短期窗口 $W$ 能量预测 | 每步解窗口 $W$ 子 MILP，多项式可控 | **约 $1.07\times$**（仅比最优高约 $7\%$） | 算力充裕的边缘网关 / 主控服务器 |
| **GreedyOL（贪心在线）** | **零预测**（仅读当期电量与 AoS） | $\mathcal{O}\big(\lvert\mathcal{A}\rvert\log\lvert\mathcal{A}\rvert + \lvert\mathcal{A}\rvert\lvert\mathcal{S}\rvert\big)$ | **约 $1.13\times$**（比最优高约 $13\%$） | 资源受限网关、毫秒级实时调度 |

实验数据表明：只要在调度时强制检查**传感器—网关—服务器全链路原子能量可行性**（杜绝“采了传不动、传了算不完”的半途废包），即便完全不预测未来太阳能（GreedyOL），其峰值服务年龄也仅比拥有上帝视角的离线 MILP 劣化约 $13\%$；引入短窗口 RHC 后差距进一步收窄至约 $7\%$。

---

## 5. 失效边界与工程落地代价

1. **连续无光/无射频死区下的原子能耗死锁**  
   所有调度增益都建立在“环境能量长期均值能够覆盖最低频率全链路执行能耗”之上。在梅雨季连续阴天或室内弱射频环境下，当长期进账 $\sum_{\tau=t}^{t+K} H_i(\tau) < e_i^{\text{sense}} + e_i^{\text{tx}}$ 时，电池电压跌破 DC-DC 升压冷启动死区（常见超级电容/薄膜电池欠压锁定阈值 $1.8\sim 2.1\text{ V}$），节点硬件复位丢失时钟同步，任何上层 MILP/RHC 编排全部失效。
2. **短期光照突变击穿 RHC 预测窗口**  
   云团遮挡可在 $5\sim 10\text{ s}$ 内让室外光伏功率从 $50\text{ mW/cm}^2$ 跌至 $5\text{ mW/cm}^2$。当短期预测高估 $\hat{H}_i(t) \gg H_i(t)$ 时，RHC 会误判“下一拍就有电进账”而在当前时隙激进排空电池，造成后续高优先级周期无电可用；工程落地必须在预测值上扣除分位数安全裕度（如采用 $P_{10}$ 保守分位预测替代均值预测）。
3. **跨节点电量状态汇总的信令税**  
   无论是 RHC 还是 GreedyOL，中央调度器每拍都要知道各传感器剩余电量 $E_i(t)$。对一个每次上传业务载荷仅几百字节的 LoRa / BLE 传感器而言，如果为了调度在每个空闲时隙额外广播一次电量心跳包，**上报“我有多少电”所消耗的射频发射能量甚至会超过采样本身**。实际系统只能采用“业务包捎带（Piggybacking）电量字段 + 网关侧电池放电模型盲估”，仅在估计偏差超阈值时才触发校准上报。

---

## 参考文献

[1] J. Zhan, T. He, K.-W. Chin, B. Chen, and F. Song, "Orchestrating Data Collection and Computation in Green IoT Networks," *arXiv preprint arXiv:2605.23152v1*, May 2026.  
[2] Y. Mao, J. Zhang, and K. B. Letaief, "Dynamic Computation Offloading for Mobile-Edge Computing With Energy Harvesting Devices," *IEEE Journal on Selected Areas in Communications*, vol. 34, no. 12, pp. 3590–3605, Dec. 2016.  
[3] S. Kaul, R. Yates, and M. Gruteser, "Real-Time Status: How Often Should One Update?" in *Proc. IEEE INFOCOM*, Orlando, FL, USA, Mar. 2012, pp. 2731–2735.  
[4] M. J. Neely, *Stochastic Network Optimization with Application to Communication and Queueing Systems*, Morgan & Claypool Publishers, 2010.  
[5] S. Sudevalayam and P. Kulkarni, "Energy Harvesting Sensor Nodes: Survey and Implications," *IEEE Communications Surveys & Tutorials*, vol. 13, no. 3, pp. 443–461, Third Quarter 2011.
