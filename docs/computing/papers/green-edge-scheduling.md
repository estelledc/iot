---
schema_version: '1.0'
id: green-edge-scheduling
title: 绿色边缘调度策略
layer: 4
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
- resource-management-heterogeneous
- mec-5g-integration
tags:
- 低功耗
- 能量收集
- 容器与云边编排
- 任务卸载与调度
---
# 绿色边缘调度策略

边缘计算节点的能耗与碳排放问题来自两个非常具体的现场硬约束：第一，部署在输电线路铁塔、油气管道阀室、野外生态站与高速龙门架上的离网边缘盒，完全依赖**光伏组件 + 磷酸铁锂电池**供电，一旦连续阴雨天仍按满频满帧跑视觉分析与批量重传，凌晨电池电压跌穿欠压锁定阈值（UVLO）就会导致整站掉线失联；第二，接入市电的园区边缘微机柜普遍存在严重的**非能量比例性（Non-Energy-Proportionality）**——正如 Barroso 与 Hölzle 指出的经典规律，服务器在 $10\%$ 极低负载或空转时的整机功耗仍高达满载峰值功耗的 $35\%\text{--}50\%$ [1]，叠加户外防尘机柜空调散热效率低下（局部 $\text{PUE}$ 常达 $1.4\text{--}1.8$），大量可延迟批任务在夜间高煤电碳强度时段低效运行。

绿色边缘调度的本质不是空喊环保口号，而是将**芯片级 CMOS 动态调频调压（DVFS）**、**储能电池荷电状态（SoC）轨迹约束**与**电网时变碳强度信号 $I_c(t)$** 统一写进边缘资源调度器的数学约束中，在不击穿实时业务 SLA 的前提下压降焦耳能耗与碳足迹。

---

## 1 CMOS 动态功耗物理模型与 DVFS 能耗—时延折中

### 1.1 动态立方律、执行能耗与最优能效频率推导

现代边缘 SoC（CPU 簇与 GPU/NPU）的总瞬时功率 $P(f)$ 由两部分构成：与翻转频率无关的**底座静态与外围功耗 $P_{\text{static}}$**（含晶体管亚阈值漏电、DRAM 自刷新、PMIC 转换损耗与主板外设底座），以及晶体管电容充放电产生的**动态开关功耗 $P_{\text{dyn}}(f)$**：

$$
P(f) = P_{\text{static}} + P_{\text{dyn}}(f), \qquad P_{\text{dyn}} = \alpha C_{\text{eff}} V^2 f
$$

其中 $\alpha$ 为门电路平均翻转活动率，$C_{\text{eff}}$ 为等效开关负载电容，$V$ 为核心供电电压，$f$ 为时钟频率。在 **DVFS（Dynamic Voltage and Frequency Scaling）** 的常规调频区间内，为维持信号建立时间裕量，核心供电电压 $V$ 必须随频率 $f$ 近似线性升降（$V \propto f$）。将硬件工艺常数合并为标定系数 $\kappa$（单位：$\text{W/Hz}^3$），动态功耗呈现关于频率的**三次方增长**：

$$
P_{\text{dyn}}(f) = \kappa f^3
$$

考察一个总指令周期需求固定为 $C$（单位：$\text{Cycles}$）的计算密集型边缘任务（且不随频率改变指令数）：
1. **任务执行时间**：

    $$
    T(f) = \frac{C}{f}
    $$

2. **纯动态计算能耗**（功率乘时间，频率降一次方，动态能耗按**平方律**下降）：

    $$
    E_{\text{dyn}}(f) = P_{\text{dyn}}(f) \cdot T(f) = \left(\kappa f^3\right) \cdot \frac{C}{f} = \kappa f^2 C
    $$

3. **计入底座静态功耗的整机总活跃能耗**：

    $$
    E_{\text{total}}(f) = E_{\text{dyn}}(f) + P_{\text{static}} \cdot T(f) = \kappa C f^2 + \frac{P_{\text{static}} C}{f}
    $$

**关键物理拐点（为什么降频不能无限降到底？）**：
如果只看 $E_{\text{dyn}} = \kappa f^2 C$，似乎频率压得越低越省电；但一旦计入底座功耗 $P_{\text{static}}$，频率过低会导致执行时间 $T = C/f$ 急剧拉长，底座白烧的时间压倒了动态省下的电！对 $E_{\text{total}}(f)$ 关于 $f$ 求一阶导数并令其为零：

$$
\frac{\mathrm{d}E_{\text{total}}}{\mathrm{d}f} = 2\kappa C f - \frac{P_{\text{static}} C}{f^2} = 0 \implies f_{\text{opt}} = \left(\frac{P_{\text{static}}}{2\kappa}\right)^{1/3}
$$

由此得出芯片级节能调度的两条刚性准则：
- 当任务截止期 $D$ 允许的目标频率 $f_D = C/D \ge f_{\text{opt}}$ 时，**贴着截止期匀速降频（Just-in-Time DVFS，取 $f = \max(f_D, f_{\text{opt}})$）**最为省电；
- 若所需频率已经低于 $f_{\text{opt}}$，继续降频反而更费电！此时应**保持在 $f_{\text{opt}}$ 快速跑完，随即立刻将核心切入深度睡眠关断态（Race-to-Sleep / Deep C-State）**以砍断 $P_{\text{static}}$ [2]。

### 1.2 最小数值算例：DVFS 降频 $30\%$ 省下多少焦耳？

设某边缘工控盒 ARM Cortex-A78 计算簇执行一批激光点云地面分割任务，总时钟周期需求 $C = 4.0 \times 10^9\ \text{cycles}$，控制回路给定截止时间 $D = 3.0\ \text{s}$。板级功耗仪实测标定参数为：动态系数 $\kappa = 1.25 \times 10^{-27}\ \text{W/Hz}^3$，活跃态主板+内存底座功耗 $P_{\text{static}} = 2.0\ \text{W}$（且因后台常驻守护进程，任务跑完后的空闲间隙若不进深度休眠仍维持 $2.0\ \text{W}$ 空耗）。

先算该平台的临界最优能效频率：

$$
f_{\text{opt}} = \left(\frac{2.0}{2 \times 1.25 \times 10^{-27}}\right)^{1/3} = \left(0.8 \times 10^{27}\right)^{1/3} \approx 0.928\ \text{GHz}
$$

对比三种频率策略在单次任务及整个 $3.0\ \text{s}$ 周期窗口内的真实能耗账本：

| 频率档位 | 动态功率 $P_{\text{dyn}}=\kappa f^3$ | 执行耗时 $T=C/f$ | 纯动态能耗 $E_{\text{dyn}}=\kappa f^2 C$ | 活跃期静态能耗 $P_{\text{static}} T$ | 单任务总活跃能耗 $E_{\text{total}}$ | $3.0\ \text{s}$ 周期整机耗能（空闲未休眠） | 截止期合规性 |
|---------|-----------------------------------|-----------------|----------------------------------------|-----------------------------------|----------------------------------|---------------------------------------|------------|
| **档位 A：满频冲刺** $f_1 = 2.0\ \text{GHz}$ | $10.00\ \text{W}$ | $2.000\ \text{s}$ | $20.00\ \text{J}$ | $4.00\ \text{J}$ | $24.00\ \text{J}$ | $24.00 + 2.0\times 1.0 = \mathbf{26.00\ \text{J}}$ | 达标（余 $1.0\ \text{s}$） |
| **档位 B：贴死线降频** $f_2 = 1.4\ \text{GHz}$（$-30\%$） | **$3.43\ \text{W}$（降 $65.7\%$）** | $2.857\ \text{s}$ | **$9.80\ \text{J}$（降 $51.0\%$）** | $5.71\ \text{J}$ | **$15.51\ \text{J}$（省 $35.4\%$）** | $15.51 + 2.0\times 0.143 = \mathbf{15.80\ \text{J}}$（**省 $39.2\%$**） | **恰好达标** |
| **档位 C：过度降频反例** $f_3 = 0.5\ \text{GHz}$（$< f_{\text{opt}}$） | $0.156\ \text{W}$ | $8.000\ \text{s}$ | $1.25\ \text{J}$ | $16.00\ \text{J}$（底座拖死） | $17.25\ \text{J}$（反比 $0.93\ \text{GHz}$ 的 $12.9\ \text{J}$ 更费电） | 超时跨周期 | **严重违约** |

在 Jetson Orin / Linux 边缘节点上，该机制通过 `cpufreq` 的 `schedutil` 调速器、`nvpmodel` 预设功率档位或 `nvidia-smi -pl` 功率封顶（Power Capping）直接落地 [2]。

---

## 2 光伏—储能 SoC 约束与碳强度加权调度模型

对于配备屋顶/杆载光伏（PV）与锂电池储能（BESS）、同时可由市电兜底（或完全离网，即 $P_{\text{grid}}(t) \equiv 0$）的边缘站点，能量管理与计算调度构成如下闭环系统：

```mermaid
flowchart LR
    PV["光伏组件 + MPPT<br/>实时发电 P_pv(t)"] --> Bus["直流/交流母线<br/>功率平衡节点"]
    Grid["区域市电输入 P_grid(t)<br/>时变碳强度 I_c(t) (gCO2/kWh)"] --> Bus
    Bat["磷酸铁锂储能电池<br/>容量 B_cap · 实时荷电状态 SoC(t)"] <-->|"充电 P_ch(t) / 放电 P_dis(t)"| Bus
    Bus -->|"站点总耗电 = PUE(T_amb) × P_IT(t)"| Node["边缘计算节点"]

    EMS["本地电表 / BMS / 碳强度 API"] -->|"上报 SoC(t), P_pv(t), I_c(t), 机柜温度"| Sched["碳与能量感知调度器"]
    Sched -->|"1. 硬实时流: 立即执行<br/>2. 弹性批任务: 时间/空间迁移<br/>3. 低电量分级卸载 (Load Shedding)"| Node
```

### 2.1 电池 SoC 动力学与碳强度加权优化公式

将调度规划周期（如未来 $H = 24$ 小时）离散化为步长 $\Delta t$（如 $15\ \text{min} = 0.25\ \text{h}$）的时间槽 $t \in \{1, \dots, T\}$：

1. **站点功率平衡与 PUE 耦合**：
    设节点 $k$ 在时隙 $t$ 的基础加动态计算总 IT 功率为 $P_{\text{IT},k}(t)$，受户外环境温度 $T_{\text{amb}}(t)$ 影响的机柜冷却系数为 $\text{PUE}_k(t) \ge 1$，光伏可用功率为 $P_{\text{pv},k}(t)$，电池充、放电功率分别为 $P_{\text{ch},k}(t) \ge 0$ 与 $P_{\text{dis},k}(t) \ge 0$，则需从大电网购入的净市电功率为：

    $$
    P_{\text{grid},k}(t) = \max\left(0,\ \text{PUE}_k(t)\,P_{\text{IT},k}(t) + P_{\text{ch},k}(t) - P_{\text{pv},k}(t) - P_{\text{dis},k}(t)\right)
    $$

    （本地光伏直供或光伏余电存入电池再放出的部分，$P_{\text{grid},k}(t) = 0$，其边际运营碳排放为零）。

2. **储能电池荷电状态（SoC）演化与寿命保护边界**：
    设电池额定能量容量为 $B_{\text{cap},k}$（单位：$\text{kWh}$），充放电转换效率分别为 $\eta_{\text{ch}}, \eta_{\text{dis}} \in (0, 1)$：

    $$
    \text{SoC}_k(t+1) = \text{SoC}_k(t) + \frac{\left(\eta_{\text{ch}} P_{\text{ch},k}(t) - \frac{1}{\eta_{\text{dis}}} P_{\text{dis},k}(t)\right)\Delta t}{B_{\text{cap},k}}
    $$

    为防止深度过放导致电芯不可逆析锂与容量骤降，全时段强制施加硬边界：

    $$
    \text{SoC}_{\min} \le \text{SoC}_k(t) \le \text{SoC}_{\max}, \qquad \forall t \quad (\text{工程典型值：}\text{SoC}_{\min} = 20\%,\ \text{SoC}_{\max} = 95\%)
    $$

3. **碳强度加权联合调度目标函数**：
    将待调度负载划分为**硬实时集 $\mathcal{J}_{\text{RT}}$**（到达即刻绑定本地执行，不延迟）与**可延迟弹性批任务集 $\mathcal{J}_{\text{flex}}$**（如全天难例视频重扫、边缘联邦学习梯度微调、Parquet 归档压缩；任务 $j$ 在到达时刻 $a_j$ 与截止死线 $d_j$ 之间分配执行指示变量 $x_{j,k,t} \in \{0, 1\}$）。记节点 $k$ 所在电网区域在时隙 $t$ 的碳强度为 $I_{c,k}(t)$（单位：$\text{gCO}_2\text{eq/kWh}$，来自本地电力计量或 Electricity Maps / WattTime 边际排放预测 [3][4]），跨节点搬运任务 $j$ 输入数据的广域网传输能耗折算碳成本为 $C^{\text{net}}_{j,k}$，电池充放电循环折旧与内嵌碳摊销系数为 $\lambda_{\text{bat}}$（单位：$\text{gCO}_2\text{eq/kWh}$）：

    $$
    \min_{x_{j,k,t}} \sum_{t=1}^{T} \sum_{k=1}^{K} \Big[ I_{c,k}(t) \cdot P_{\text{grid},k}(t)\Delta t + \lambda_{\text{bat}}\left(P_{\text{ch},k}(t) + P_{\text{dis},k}(t)\right)\Delta t \Big] + \sum_{j \in \mathcal{J}_{\text{flex}}} \sum_{k=1}^{K} y_{j,k} C^{\text{net}}_{j,k}
    $$

    受限于每个弹性任务必须在死线前完成：$\sum_{k=1}^{K}\sum_{t=a_j}^{d_j} x_{j,k,t} = 1\ (\forall j \in \mathcal{J}_{\text{flex}})$。加入 $\lambda_{\text{bat}}$ 项至关重要——它能阻止调度器为了贪图微小的电网碳差而频繁满充满放循环摧毁昂贵的储能电池（锂电池制造本身携带约 $60\text{--}100\ \text{kgCO}_2\text{eq/kWh}$ 的高额内嵌碳 [5]）。

### 2.2 数值算例：时间迁移（Temporal Shifting）vs 盲目空间迁移的碳账本

某园区边缘服务器在夜间 `22:00` 生成一批 $25\ \text{GB}$ 的产线全天质检异常复盘与特征重索引批任务，最晚需在次日 `15:00` 前完成。该任务在本地边缘 GPU 节点需满载运行 $2.0$ 小时，产生额外增量 IT 功率 $\Delta P_{\text{IT}} = 150\ \text{W}$（机柜 $\text{PUE} = 1.30$，即增量设施总耗电 $\Delta E_{\text{local}} = 0.150 \times 1.30 \times 2.0 = \mathbf{0.390\ \text{kWh}}$）。

对比三种调度策略的真实碳排放：
1. **策略 1（到达即跑，22:00 夜间煤电高峰）**：此时屋顶光伏 $P_{\text{pv}} = 0$，储能电池已降至夜间备电保护线 $\text{SoC}_{\min} = 25\%$ 不允许放电，增量电耗全由市电供给；夜间本地电网碳强度 $I_c(22\text{:00}) = 640\ \text{gCO}_2\text{/kWh}$：

    $$
    \text{Carbon}_1 = 0.390\ \text{kWh} \times 640\ \text{gCO}_2\text{/kWh} = \mathbf{249.6\ \text{gCO}_2}
    $$

2. **策略 2（本地时间迁移至次日 11:30–13:30 光伏大发窗口）**：正午本地屋顶光伏出力 $P_{\text{pv}} = 420\ \text{W}$，扣除常规实时负载 $180\ \text{W}$ 后仍有 $240\ \text{W}$ 富余绿电，完全覆盖该批任务的 $195\ \text{W}$ 设施增量功率（$\Delta P_{\text{grid}} = 0$）：
    - 本地弃光就地消纳时，增量购电运营碳 **$\text{Carbon}_{2\text{a}} = \mathbf{0\ \text{gCO}_2}$（减排 $100\%$）**；
    - 即便该站点无自建光伏、纯靠大电网供电，午间区域电网因风光出力占比上升使碳强度降至 $I_c(12\text{:00}) = 290\ \text{gCO}_2\text{/kWh}$，运营碳也降至 $0.390 \times 290 = \mathbf{113.1\ \text{gCO}_2}$（**零硬件改动直接减排 $54.7\%$**）[3]。
3. **策略 3（盲目跨区空间迁移反例：把 25 GB 原始视频传往西部水电低碳云区计算）**：设远端水电数据中心 $\text{PUE} = 1.12$、电网碳强度极低 $I_{c,\text{remote}} = 60\ \text{gCO}_2\text{/kWh}$，云端计算本身仅排碳 $0.336 \times 60 = 20.2\ \text{gCO}_2$；**但是**，将 $25\ \text{GB}$ 数据跨广域接入网、城域路由器与骨干光传输网搬运上云（按电信传输网典型能耗强度 $0.02\ \text{kWh/GB}$ 计算，网络传输总耗电 $25 \times 0.02 = \mathbf{0.50\ \text{kWh}}$，沿途平均电网碳强度 $480\ \text{gCO}_2\text{/kWh}$），仅网络搬运就排放了 $0.50 \times 480 = \mathbf{240.0\ \text{gCO}_2}$，合计 **$260.2\ \text{gCO}_2$**——**比留在本地煤电高峰跑还要高，且白白占满园区上行带宽！**
    - **空间迁移铁律**：只有**“输入数据体积小、计算耗能极大”**（即高计算通信比 $\frac{E_{\text{compute}}}{\text{Data\_GB}} \gg 0.1\ \text{kWh/GB}$，如大模型长时重训练）的任务才值得跨地域追逐低碳电；对于原始视频/点云重数据边缘任务，**“数据不动、就地等低碳时间窗”**永远优于远距离搬运原始数据。

---

## 3 软件碳强度（SCI）核算与离网节点分级降级状态机

### 3.1 计入硬件内嵌碳的 SCI 度量

边缘设备生命周期通常仅 3–5 年且平均利用率偏低，制造晶圆、外壳与电池产生的**内嵌碳（Embodied Carbon）**占全生命周期总碳排的比例常达 $40\%\text{--}60\%$ [5]。按照 Green Software Foundation 发布的 **SCI（Software Carbon Intensity）规范** [6]，每处理一个功能单元 $R$（如每推理 1 万帧图像）的真实碳强度为：

$$
\text{SCI} = \frac{E \cdot I_c + M}{R}, \qquad M = \text{TE} \cdot \frac{\Delta t}{T_{\text{life}}} \cdot \frac{R_{\text{reserved}}}{R_{\text{total}}}
$$

其中 $\text{TE}$ 为边缘服务器出厂总内嵌碳（例如一台工业边缘盒含机壳电源约 $180\ \text{kgCO}_2\text{eq}$），$T_{\text{life}}$ 为实际服役寿命，$\frac{R_{\text{reserved}}}{R_{\text{total}}}$ 为该服务占用的资源份额。公式直接表明：**通过防尘防过热设计将边缘硬件服役期从 3 年延长到 6 年，能直接将分摊内嵌碳 $M$ 砍半**；反之，为了省一点运营电而在高温时段强行满载加速主板电容与闪存报废，在全生命周期碳账本上是得不偿失的。

### 3.2 离网太阳能边缘节点的 SoC 分级卸载（Load Shedding）状态机

在无市电兜底的野外离网节点上，能量调度的最高目标是**永远不因欠压死机丧失基础感知与求救通信**。生产系统应按 BMS 实时上报的 $\text{SoC}$ 实施带回差的硬状态机切换：
- **富余态（$\text{SoC} \ge 60\%$ 或 MPPT 处于浮充弃光态）**：放行全部实时推理 + 启动本地积压的批处理、模型下载与全量日志同步；
- **常规守恒态（$35\% \le \text{SoC} < 60\%$）**：挂起所有 `Best-Effort` 批任务与大文件上传，实时视觉切入贴死线 DVFS 节能档；
- **警戒降级态（$18\% \le \text{SoC} < 35\%$）**：视觉抽帧降级（如从 $15\ \text{fps}$ 降至 $2\ \text{fps}$ 事件触发）并切换超轻量 INT8 小模型，关闭高功耗协处理器电源域；
- **生存保命态（$\text{SoC} < 18\%$）**：主 Linux SoC 保存现场后执行系统级挂起休眠（Suspend-to-RAM / 断电），仅保留毫瓦级外部 **MCU 看门狗 + LoRa/NB-IoT 窄带心跳与开关量入侵传感器**值守，待次日日出 $\text{SoC}$ 充回 $28\%$ 以上再硬件唤醒主计算板。

---

## 4 失效边界与工程代价

1. **正午“光伏峰值 = 户外机柜最高环温”的热冲突陷阱**：夏季正午 12:00–14:00 既是光伏发电出力最高、碳强度最低的黄金绿电窗，也是户外金属机柜受太阳直射内部环温冲上 $45\text{--}55^\circ\text{C}$ 的最恶劣热窗口！若调度器只看碳信号在正午把批任务全塞满，会导致风扇满转功耗激增（恶化 $\text{PUE}$）、SoC 结温破 $90^\circ\text{C}$ 触发硬件热节流，更严重的是**锂电池在 $>45^\circ\text{C}$ 高温下大倍率充放电会急剧加速容量衰减甚至诱发热失控**。因此**机柜环温与电芯温度必须是高于碳优化的一票否决硬约束**（超温时只允许把光伏绿电温和充入做过隔热风道的电池，把重计算推迟到傍晚降温后由电池绿电释放执行）。
2. **电网平均碳强度与边际碳强度（MOER）口径错位**：某省电网展示的“当前平均碳强度较低”可能只是因为存量水电/核电基荷大，但此刻边缘集群突然新拉起 1 MW 批负载所触发的**电网边际调峰机组**却可能是燃气或燃煤火电机组（即边际排放率 MOER 依然很高）[4]。做大规模多站点空间调度时，应优先参考边际排放信号或站点直连的分布式绿电表计实测余量。
3. **频繁休眠唤醒的硬件冲击与冷启动违约**：对旋转机械硬盘（HDD）频繁启停（Spin-down/up）会大幅折损磁头寿命，对承载在线推理的边缘 GPU 彻底断电休眠后再拉起需经历数秒级驱动初始化与模型重加载。节点合并休眠（Consolidation）仅适用于无状态或分钟级容忍度的批处理工作池，在线 SLA 节点应采用 DVFS 功率封顶而非整机断电。

---

## 5 碳感知时空调度：跨节点迁移的传输碳税判据

“省电（少用千瓦时）”不等于“减碳（少排克二氧化碳）”，因为电网每度电的**边际碳排放强度（Marginal Carbon Intensity, $CI(t)$，单位：$\text{gCO}_2\text{eq/kWh}$）**随时间与地域剧烈波动：西北/午间光伏大发时可低至 $50 \sim 120\text{ gCO}_2/\text{kWh}$，而晚高峰煤电/燃气调峰机组顶上时高达 $600 \sim 850\text{ gCO}_2/\text{kWh}$。

```mermaid
flowchart LR
    TASK["边缘作业队列<br/>输入体积 D_data (GB)<br/>计算耗电 E_comp (kWh)"] --> CLS{"延迟容忍度分类"}
    CLS -- "硬实时 (< 50 ms)<br/>工业闭环 / 车路协同" --> LOC["本地立即执行<br/>应用 DVFS 甜点档"]
    CLS -- "弹性批处理 (小时级 SLA)<br/>视频归档重训 / 日志压缩" --> OPT["碳感知时空优化器"]
    OPT -- "时间平移 (同节点无传输开销)" --> TIME["推迟至本地正午光伏低谷窗口 t*<br/>(Google VCC 虚拟容量曲线限流)"]
    OPT -- "空间迁移 (仅当 ΔC_net < ΔC_comp)" --> SPACE["跨域迁往绿电富余边缘站 B"]
```

### 5.1 空间迁移的传输碳税判据

许多论文鼓吹“把东部的边缘任务实时迁移到西部绿电节点”，却故意漏算了广域骨干网搬运原始物联网视频/点云数据的**网络传输能耗**。设待处理原始数据体积为 $D_{\text{GB}}$（单位：$\text{GB}$），服务器单次处理 IT 计算电量为 $E_{\text{IT}}$（单位：$\text{kWh}$）：
- **留在本地站点 $A$ 执行的总碳排**：

$$
C_{\text{local}} = E_{\text{IT}} \cdot \text{PUE}_A \cdot CI_A
$$

- **跨广域网迁移到绿电站点 $B$ 执行的总碳排**（设沿途接入网+城域光传输+核心路由器转发单位数据的综合网络耗电强度为 $e_{\text{net}}$，单位：$\text{kWh/GB}$，沿途电网平均碳强度为 $\overline{CI}_{\text{path}}$）：

$$
C_{\text{remote}} = E_{\text{IT}} \cdot \text{PUE}_B \cdot CI_B + D_{\text{GB}} \cdot e_{\text{net}} \cdot \overline{CI}_{\text{path}}
$$

只有当 $C_{\text{remote}} < C_{\text{local}}$，即计算密集度满足下式时，跨节点空间迁移才真正减碳：

$$
\frac{E_{\text{IT}}}{D_{\text{GB}}} > \frac{e_{\text{net}} \cdot \overline{CI}_{\text{path}}}{\text{PUE}_A CI_A - \text{PUE}_B CI_B}
$$

**一句话手算验真**：设 $\text{PUE}_A = 1.6, CI_A = 650\text{ gCO}_2/\text{kWh}$（本地每度 IT 电排碳 $1040\text{ g}$），目标绿电站 $\text{PUE}_B = 1.3, CI_B = 100\text{ gCO}_2/\text{kWh}$（每度 IT 电排碳 $130\text{ g}$），广域传输能耗 $e_{\text{net}} = 0.04\text{ kWh/GB}$，路径碳强度 $\overline{CI}_{\text{path}} = 500\text{ gCO}_2/\text{kWh}$（每传 $1\text{ GB}$ 产生传输碳税 $20\text{ gCO}_2$）。
- **任务 1（轻量视频转码/特征抽取）**：传 $10\text{ GB}$ 原始监控流，计算仅耗电 $E_{\text{IT}} = 0.15\text{ kWh}$。本地算排碳 $0.15 \times 1040 = \mathbf{156\text{ g}}$；迁去绿电站算，计算排碳 $0.15 \times 130 = 19.5\text{ g}$，但网络搬运 $10\text{ GB}$ 先排了 $10 \times 20 = 200\text{ g}$，合计 **$\mathbf{219.5\text{ g}}$——越迁碳排越高（净增 $40.7\%$）！**
- **任务 2（端侧已抽取特征后的本地大模型微调）**：仅上传 $0.2\text{ GB}$ 压缩特征，训练耗电 $E_{\text{IT}} = 2.0\text{ kWh}$。本地算排碳 $2080\text{ g}$；迁移后计算 $260\text{ g}$ + 传输 $4\text{ g}$ = **$\mathbf{264\text{ g}}$（净减碳 $87.3\%$）**。

结论极其清晰：**原始高带宽低算密数据必须就地提取特征，绝不跨网裸迁；只有高算密（高 $\text{kWh/GB}$）或零传输开销的同节点时间平移（如 Google Carbon-Intelligent Computing 的虚拟容量曲线 VCC 配额塑形）才真正划算。**

## 参考文献

[1] L. A. Barroso and U. Hölzle, "The Case for Energy-Proportional Computing," *Computer* (IEEE), vol. 40, no. 12, pp. 33–37, Dec. 2007.

[2] NVIDIA Corporation, *Jetson Orin Series Power Management, DVFS, and `nvpmodel` Developer Guide*, https://docs.nvidia.com/jetson/.

[3] A. Radovanovic et al., "Carbon-Aware Computing for Datacenters," *IEEE Transactions on Power Systems*, vol. 38, no. 2, pp. 1270–1280, Mar. 2023 (Google Carbon-Intelligent Computing).

[4] P. Wiesner, I. Behnke, D. Scheinert, K. Gontarska, and L. Thamsen, "Let's Wait Awhile: How Temporal Workload Shifting Can Reduce Carbon Emissions in the Cloud," in *Proc. 22nd International Middleware Conference (Middleware)*, ACM, 2021, pp. 260–272.

[5] B. Acun et al., "Carbon Explorer: A Holistic Framework for Designing Carbon Aware Datacenters," in *Proc. 28th ACM International Conference on Architectural Support for Programming Languages and Operating Systems (ASPLOS)*, vol. 2, 2023, pp. 118–132.

[6] Green Software Foundation, *Software Carbon Intensity (SCI) Specification (ISO/IEC 21031:2024)*, https://sci.greensoftware.foundation/.
