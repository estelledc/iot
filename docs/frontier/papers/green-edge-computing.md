---
schema_version: '1.0'
id: green-edge-computing
title: 绿色边缘计算
layer: 8
content_type: technical_analysis
difficulty: beginner
reading_time: 25
prerequisites:
  - green-edge-scheduling
tags:
- 绿色边缘计算
- DVFS
- 碳感知调度
- 可再生能源
- 能量采集
- MEC
- 休眠管理
- 可持续IoT
---
# 绿色边缘计算

超大规模云数据中心依托集中液冷与自由冷却，能把电能使用效率（Power Usage Effectiveness, $\text{PUE} = P_{\text{总设施}} / P_{\text{IT设备}}$）压到 $1.10 \sim 1.15$；而散落在高速公路龙门架、通信铁塔脚下与工厂车间的边缘服务器机柜，空间局促、空调能效差，实测 $\text{PUE}$ 常高达 $1.5 \sim 2.0$——算力还没花掉 $1\text{ W}$，散热风扇和电源转换先赔进去 $0.5 \sim 1.0\text{ W}$。更麻烦的是**非能量正比陷阱（Non-Energy-Proportionality）**：一台未做深度电源管理的边缘服务器在 CPU 利用率仅 $10\%$ 的空闲期，主板静态漏电、DRAM 刷新与网卡轮询仍会吃掉满载功耗的 $35\% \sim 50\%$。

绿色边缘计算解决的不是喊环保口号，而是三笔硬核工程账：**芯片层怎么通过动态调压调频（DVFS）与深睡门控砍掉动态与静态功耗；系统层怎么跟着电网边际碳强度与光伏曲线平移负载且不被网络传输能耗反噬；离网边缘站怎么在消纳风光绿电的同时算清储能电池的循环寿命折损。**

---

## 1. 芯片与板级功耗物理模型：DVFS 为什么有“省电临界点”？

### 1.1 CMOS 动态翻转与静态漏电方程

边缘处理器（CPU/NPU/MCU）与板级系统的瞬时总功耗 $P_{\text{tot}}$ 由三部分叠加：

$$
P_{\text{tot}}(V_{\text{dd}}, f, T_{\text{j}}) = \underbrace{\alpha C_{\text{eff}} V_{\text{dd}}^2 f}_{P_{\text{dyn}}\text{（动态翻转功耗）}} + \underbrace{V_{\text{dd}} I_{\text{leak}}(V_{\text{dd}}, T_{\text{j}})}_{P_{\text{leak}}\text{（亚阈值与栅极漏电）}} + P_{\text{board}}
$$

式中每一个符号对应明确的电路物理量：
- $\alpha \in (0, 1]$：每时钟周期逻辑门的平均翻转活动因子（与指令混合度相关）；
- $C_{\text{eff}}$（单位：$\text{F}$，常见 $\text{nF}$ 级）：参与翻转的晶体管等效负载总电容；
- $V_{\text{dd}}$（单位：$\text{V}$）：核供电电压；$f$（单位：$\text{Hz}$）：工作时钟频率；
- $I_{\text{leak}}(V_{\text{dd}}, T_{\text{j}})$（单位：$\text{A}$）：随结温 $T_{\text{j}}$ 指数攀升的晶体管漏电流；
- $P_{\text{board}}$（单位：$\text{W}$）：DRAM 自刷新、NVMe 待机、DC-DC 转换损耗与网口 PHY 维持的固定板级底噪。

在 CMOS 工艺线性工作区内，门电路充电延迟决定了给定电压 $V_{\text{dd}}$ 所能支撑的最高稳定频率近似满足 $f \propto (V_{\text{dd}} - V_{\text{th}})$（$V_{\text{th}}$ 为晶体管开启阈值电压）。因此，当动态电压频率调节（DVFS）在下调频率 $f$ 的同时**同步下调供电电压 $V_{\text{dd}}$** 时：
1. **瞬时动态功率呈近似立方下降**：$P_{\text{dyn}} \propto f^3$；
2. **固定计算量的单任务动态能耗呈近似平方下降**：执行总时钟周期数为 $W$（单位：$\text{cycles}$）的任务需要时间 $T_{\text{exec}} = W / f$，因此动态部分消耗的焦耳数为：

$$
E_{\text{dyn}}(W) = P_{\text{dyn}} \cdot T_{\text{exec}} = \left(\alpha C_{\text{eff}} V_{\text{dd}}^2 f\right) \cdot \frac{W}{f} = \alpha C_{\text{eff}} V_{\text{dd}}^2 W
$$

看到这里很容易得出一个错误直觉：“既然 $E_{\text{dyn}}$ 正比于 $V_{\text{dd}}^2$，那只要不超时，把频率降得越低岂不是越省电？”**错！因为静态底噪 $(P_{\text{leak}} + P_{\text{board}})$ 乘的是拉长后的执行时间 $W / f$！** 一旦频率降过头，电压撞上阈值地板 $V_{\text{th}}$ 降不动了，拉长的运行时间会让静态底噪把省下来的动态能耗加倍吃回去。

### 1.2 最小手算算例：三档 OPP 调频与“跑完即睡（Race-to-Sleep）”账本

考察一台部署在路侧机柜的 ARM 边缘计算节点，处理周期到达的毫米波点云聚类任务。
- **任务规格**：单帧任务计算量 $W = 1.0 \times 10^9\text{ cycles}$（$1.0\text{ Gcycles}$），硬截止周期窗口 $D = 1.2\text{ s}$（做完任务的剩余窗口时间立即切入 Deep Sleep C-state，深睡整板功耗 $P_{\text{sleep}} = 0.20\text{ W}$，唤醒开销已计入窗口裕度）；
- **芯片与板级实测参数**：等效开关电容 $\alpha C_{\text{eff}} = 2.5\text{ nF} = 2.5 \times 10^{-9}\text{ F}$；活跃态静态漏电加 DRAM/主板固定底噪 $P_{\text{static}} = P_{\text{leak}} + P_{\text{board}} = 1.80\text{ W}$；
- 内核 `cpufreq` 提供三个离散工作点（Operating Performance Points, OPP）：
  - **OPP-High**：$f_3 = 2.0\text{ GHz},\; V_3 = 1.10\text{ V}$
  - **OPP-Mid**：$f_2 = 1.0\text{ GHz},\; V_2 = 0.80\text{ V}$
  - **OPP-Low**：$f_1 = 0.4\text{ GHz},\; V_1 = 0.70\text{ V}$（接近逻辑门最低维持电压，继续降频几乎无法再降压）

我们逐步手算每个工作点在单个 $1.2\text{ s}$ 周期内的精确能量账：

1. **OPP-High（$2.0\text{ GHz}, 1.10\text{ V}$——全速冲刺后休眠）**：
   - 瞬时动态功率：$P_{\text{dyn},3} = 2.5\times 10^{-9} \times (1.10)^2 \times 2.0\times 10^9 = \mathbf{6.05\text{ W}}$；
   - 活跃总功率：$P_{\text{act},3} = 6.05 + 1.80 = 7.85\text{ W}$；
   - 执行耗时：$T_{\text{exec},3} = \frac{1.0\times 10^9}{2.0\times 10^9} = \mathbf{0.50\text{ s}} \le 1.2\text{ s}$（满足截止期，剩余深睡时长 $T_{\text{sleep},3} = 1.20 - 0.50 = 0.70\text{ s}$）；
   - 周期总能耗：$E_3 = 7.85\text{ W} \times 0.50\text{ s} + 0.20\text{ W} \times 0.70\text{ s} = 3.925 + 0.140 = \mathbf{4.065\text{ J}}$。

2. **OPP-Mid（$1.0\text{ GHz}, 0.80\text{ V}$——Deadline-Aware DVFS 甜点档）**：
   - 瞬时动态功率：$P_{\text{dyn},2} = 2.5\times 10^{-9} \times (0.80)^2 \times 1.0\times 10^9 = \mathbf{1.60\text{ W}}$（频率降一半，动态功率从 $6.05\text{ W}$ 暴跌至 $1.60\text{ W}$，**削减 $73.6\%$**！）；
   - 活跃总功率：$P_{\text{act},2} = 1.60 + 1.80 = 3.40\text{ W}$；
   - 执行耗时：$T_{\text{exec},2} = \frac{1.0\times 10^9}{1.0\times 10^9} = \mathbf{1.00\text{ s}} \le 1.2\text{ s}$（恰在截止期内完成，剩余深睡时长 $0.20\text{ s}$）；
   - 周期总能耗：$E_2 = 3.40\text{ W} \times 1.00\text{ s} + 0.20\text{ W} \times 0.20\text{ s} = 3.400 + 0.040 = \mathbf{3.440\text{ J}}$（相对全速档净省电 **$15.4\%$**，其中芯片动态能耗从 $3.025\text{ J}$ 压到 $1.600\text{ J}$）。

3. **OPP-Low（$0.4\text{ GHz}, 0.70\text{ V}$——掉入低频反噬陷阱）**：
   - 执行耗时：$T_{\text{exec},1} = \frac{1.0\times 10^9}{0.4\times 10^9} = \mathbf{2.50\text{ s}} > 1.2\text{ s}$，首先直接击穿实时截止期！
   - 更关键的是，即便业务换成无严格截止期的后台批处理（把统计窗口拉长到 $2.50\text{ s}$ 对比单任务总耗电）：
     - OPP-Low 在 $2.50\text{ s}$ 内耗电：$P_{\text{dyn},1} = 2.5\times 10^{-9}\times (0.70)^2 \times 0.4\times 10^9 = 0.49\text{ W}$，加上 $1.80\text{ W}$ 静态底噪，单任务耗电 $(0.49 + 1.80) \times 2.50\text{ s} = \mathbf{5.725\text{ J}}$；
     - 而用 OPP-Mid 跑 $1.00\text{ s}$ 再深睡 $1.50\text{ s}$ 总耗电仅为 $3.40 \times 1.00 + 0.20 \times 1.50 = \mathbf{3.700\text{ J}}$！

| 工作档位 | 频率 / 电压 | 瞬时动态功率 $P_{\text{dyn}}$ | 任务耗时 $T_{\text{exec}}$ | $1.2\text{ s}$ 窗口总能耗 | $2.5\text{ s}$ 批处理总能耗 | 工程判定 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **OPP-High** | $2.0\text{ GHz} / 1.10\text{ V}$ | $6.05\text{ W}$ | $0.50\text{ s}$ | $4.065\text{ J}$ | $4.325\text{ J}$ | 高压开销偏大，仅突发满载用 |
| **OPP-Mid** | $1.0\text{ GHz} / 0.80\text{ V}$ | $1.60\text{ W}$ | $1.00\text{ s}$ | **$3.440\text{ J}$（最优）** | **$3.700\text{ J}$（最优）** | 能量能效比甜点频率 $f_{\text{ee}}^*$ |
| **OPP-Low** | $0.4\text{ GHz} / 0.70\text{ V}$ | $0.49\text{ W}$ | $2.50\text{ s}$ | 超时违约 | $5.725\text{ J}$（反增 $54.7\%$） | 低于临界频率，静态底噪反噬 |

这就是 Le Sueur 与 Heiser 在 *HotPower* 2010 中阐明的硬规律：**Deadline-Aware DVFS 的下限绝不是芯片最低频，而是满足 $\max(f_{\text{deadline}},\; f_{\text{crit}})$ 的能效拐点频率**（其中 $f_{\text{crit}}$ 满足 $\frac{\partial E_{\text{task}}(f)}{\partial f} = 0$）；当所需频率低于 $f_{\text{crit}}$ 时，正确做法是以 $f_{\text{crit}}$ 快速跑完后立即关断电源域进入 Deep C-state（Race-to-Sleep）。

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class OPP:
    freq_hz: float
    voltage_v: float

def select_optimal_opp(
    workload_cycles: float,
    window_sec: float,
    opps: list[OPP],
    c_eff_f: float,
    p_static_w: float,
    p_sleep_w: float,
) -> tuple[OPP, float]:
    """在满足截止时间窗口的档位中，联合计算动态+静态+深睡总能耗最小的工作点。"""
    best_opp: OPP | None = None
    best_energy_j = float("inf")
    for opp in sorted(opps, key=lambda x: x.freq_hz):
        t_exec = workload_cycles / opp.freq_hz
        if t_exec > window_sec:
            continue
        p_dyn = c_eff_f * (opp.voltage_v ** 2) * opp.freq_hz
        e_active = (p_dyn + p_static_w) * t_exec
        e_sleep = p_sleep_w * (window_sec - t_exec)
        e_total = e_active + e_sleep
        if e_total < best_energy_j:
            best_energy_j = e_total
            best_opp = opp
    if best_opp is None:
        raise ValueError("No OPP can meet the deadline window")
    return best_opp, best_energy_j
```

---

## 2. 碳感知时空调度：什么时候迁移反而增加总碳排？

“省电（少用千瓦时）”不等于“减碳（少排克二氧化碳）”，因为电网每度电的**边际碳排放强度（Marginal Carbon Intensity, $CI(t)$，单位：$\text{gCO}_2\text{eq/kWh}$）**随时间与地域剧烈波动：西北/午间光伏大发时可低至 $50 \sim 120\text{ gCO}_2/\text{kWh}$，而晚高峰煤电/燃气调峰机组顶上时高达 $600 \sim 850\text{ gCO}_2/\text{kWh}$。

```mermaid
flowchart LR
    TASK["边缘作业队列<br/>输入体积 D_data (GB)<br/>计算耗电 E_comp (kWh)"] --> CLS{"延迟容忍度分类"}
    CLS -- "硬实时 (< 50 ms)<br/>工业闭环 / 车路协同" --> LOC["本地立即执行<br/>应用 DVFS 甜点档"]
    CLS -- "弹性批处理 (小时级 SLA)<br/>视频归档重训 / 日志压缩" --> OPT["碳感知时空优化器"]
    OPT -- "时间平移 (同节点无传输开销)" --> TIME["推迟至本地正午光伏低谷窗口 t*<br/>(Google VCC 虚拟容量曲线限流)"]
    OPT -- "空间迁移 (仅当 ΔC_net < ΔC_comp)" --> SPACE["跨域迁往绿电富余边缘站 B"]
```

### 2.1 空间迁移的传输碳税判据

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

---

## 3. 风光离网边缘供电与储能电池寿命折损边界

在野外油田、输电铁塔、林区与海岛边缘站点，节点依靠“光伏组件 + MPPT DC-DC + 磷酸铁锂（$\text{LiFePO}_4$）蓄电池”离网运行。

### 3.1 环境能量采集密度与边缘负载量级鸿沟

首先要彻底分清**微瓦级无源/微传感节点**与**瓦级边缘计算网关**在物理供能上的鸿沟（绝不能拿室内射频采集去幻想驱动边缘 GPU）：

| 供能形式 | 实测可用功率密度（标准工况） | $10\text{ cm}^2$ 采集器净功率 | 能驱动的真实负载上限 |
| :--- | :--- | :--- | :--- |
| **室外直射光伏**（AM1.5, $\eta \approx 20\%$） | $15 \sim 20\text{ mW/cm}^2$ | $150 \sim 200\text{ mW}$（$1\text{ m}^2$ 板约 $180\text{ W}$） | 单块 $1\sim 2\text{ m}^2$ 光伏板配电池可支撑 $15\sim 40\text{ W}$ 边缘网关 |
| **室内照明光伏**（$200\sim 500\text{ lux}$） | $10 \sim 50\,\mu\text{W/cm}^2$ | $0.1 \sim 0.5\text{ mW}$ | 仅够低占空比 BLE / 电子价签，带不动 Linux 网关 |
| **工业温差热电（TEG）**（$\Delta T = 30\text{ K}$） | $1 \sim 5\text{ mW/cm}^2$ | $10 \sim 50\text{ mW}$ | 电机外壁振动频谱 MCU（间歇唤醒上传） |
| **压电/电磁机械振动** | $0.05 \sim 0.5\text{ mW/cm}^2$ | $0.5 \sim 5\text{ mW}$ | 桥梁/轴承冲击事件触发传感器 |
| **环境远场 RF 射频** | $0.1 \sim 10\,\mu\text{W/cm}^2$ | $1 \sim 100\,\mu\text{W}$ | 无电池反向散射（Ambient IoT 标签） |

### 3.2 为什么“白天的太阳应当白天算完”，别轻易存进电池夜里算？

在配有光伏和锂电池的边缘基站（如通信铁塔混合供电柜）中，若把白天光伏高峰期可执行的训练/批处理任务推迟到夜间靠蓄电池放电执行，会连续付出两笔隐性物理代价：

1. **双向充放电转换损耗**：光伏 MPPT 充入电池再经 DC-DC 放出的往返能量效率（Round-Trip Efficiency）约为 $\eta_{\text{bat}} \approx 85\% \sim 90\%$，白白烧掉 $10\% \sim 15\%$ 的绿电；
2. **放电深度（DoD）加速电化学循环老化**：锂离子电池的等效满充满放循环寿命随单次放电深度 $\text{DoD} \in (0, 1]$ 呈非线性幂律衰减（Wöhler 疲劳经验关系）：

$$
N_{\text{fail}}(\text{DoD}) \approx N_{100\%} \cdot (\text{DoD})^{-k_p}, \quad (k_p \approx 1.3 \sim 1.6)
$$

举例而言，若一组容量 $2\text{ kWh}$、更换成本（含人工上山吊装运维）$3000\text{ 元}$ 的铁锂电池组在 $100\%\text{ DoD}$ 下寿命为 $3000$ 次循环，每通过电池周转 $1\text{ kWh}$ 电量的**储能折旧成本（LCOS）**高达 $\frac{3000}{2 \times 3000 \times 0.88} \approx \mathbf{0.57\text{ 元/kWh}}$——甚至高于工商业谷电电价！如果夜间户外机箱跌破 $0^\circ\text{C}$，低温充电还会诱发负极析锂枝晶并永久折损容量。因此，离网绿色边缘调度的第一铁律是**光伏功率直驱跟算（Solar-Following Execution）**：正午光伏功率超出负载且电池趋近浮充上限时，立刻拉高本地 CPU/NPU 频率清空批处理积压队列，就地把原本会被弃光限功率浪费的自由电子转化为计算结果，把电池容量严格留给夜间安防看守底线业务。

---

## 4. 失效边界与工程落地陷阱

1. **深度休眠唤醒延迟击穿微秒/毫秒级尾延迟 SLA**  
   进程级轻睡（C1/C1E）唤醒仅需数微秒，但省电有限；整机挂起到内存（Suspend-to-RAM，功耗降至 $5\%\sim 10\%$）或网卡/PCIe NPU 断电重枚举往往需要 **$50\text{ ms} \sim 500\text{ ms}$**，冷启动开机更长达 $20 \sim 60\text{ s}$。在突发泊松到达流下，盲目深睡会让首包 $P_{99}$ 尾延迟直接违约；生产集群必须保留最小热备核心池（Warm Pool），或利用智能网卡（SmartNIC / Wake-on-LAN 硬件包过滤）在普通心跳包到达时代答、仅在业务帧到达时才触发主 SoC 唤醒。
2. **平均电网碳强度 vs 边际电网碳强度口径误导**  
   很多公开碳排 API 返回的是区域电网**平均碳强度**（总碳排 / 总发电量），但边缘节点多耗（或少耗）$1\text{ kWh}$ 电时，实际增减出力的是当前电网的**边际调峰机组（Marginal Generator）**。在弃风弃光未发生的时段，哪怕区域平均风光占比已达 $50\%$，光伏早已满发上网，你此时移入的新增负载实际 $100\%$ 由边际燃煤/燃气调峰机组买单！真正有效的碳感知调度必须接入边际碳排信号（Marginal Operating Emissions Rate, MOER）或直接读取本地并网逆变器的弃光限功率遥测。
3. **机箱高温导致漏电正反馈热失控**  
   户外无空调被动散热边缘盒在夏季暴晒下内部环境温度可达 $55^\circ\text{C}$，芯片结温 $T_{\text{j}}$ 从 $45^\circ\text{C}$ 升至 $95^\circ\text{C}$ 时，亚阈值漏电流 $I_{\text{leak}}$ 可激增 **$3 \sim 5$ 倍**——不仅吃光 DVFS 省下的那点动态功率，还会触发热节流（Thermal Throttling）强制锁死低频，引发任务积压与过热恶性循环。

---

## 参考文献

[1] L. A. Barroso and U. Hölzle, "The Case for Energy-Proportional Computing," *Computer*, vol. 40, no. 12, pp. 33–37, Dec. 2007.  
[2] E. Le Sueur and G. Heiser, "Dynamic Voltage and Frequency Scaling: The Laws of Diminishing Returns," in *Proc. USENIX Workshop on Power Aware Computing and Systems (HotPower)*, Vancouver, BC, Canada, Oct. 2010, pp. 1–8.  
[3] A. Radovanović et al., "Carbon-Aware Computing for Datacenters," *IEEE Transactions on Power Systems*, vol. 38, no. 2, pp. 1270–1280, Mar. 2023.  
[4] P. Wiesner, I. Behnke, D. Scheinert, K. Gontarska, and L. Thamsen, "Let's Wait Awhile: How Temporal Workload Shifting Can Reduce Carbon Emissions in the Cloud," in *Proc. 22nd International Middleware Conference (ACM Middleware)*, Québec, Canada, Dec. 2021, pp. 260–272.  
[5] Y. Mao, J. Zhang, and K. B. Letaief, "Dynamic Computation Offloading for Mobile-Edge Computing With Energy Harvesting Devices," *IEEE Journal on Selected Areas in Communications*, vol. 34, no. 12, pp. 3590–3605, Dec. 2016.  
[6] S. Sudevalayam and P. Kulkarni, "Energy Harvesting Sensor Nodes: Survey and Implications," *IEEE Communications Surveys & Tutorials*, vol. 13, no. 3, pp. 443–461, Third Quarter 2011.
