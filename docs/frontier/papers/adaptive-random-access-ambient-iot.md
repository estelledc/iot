---
schema_version: '1.0'
id: adaptive-random-access-ambient-iot
title: 3GPP Ambient IoT 上行上报的自适应竞争随机接入
layer: 8
content_type: paper_reading
difficulty: frontier
reading_time: 19
prerequisites:
  - ambient-iot-standardization-6g
  - grant-free-access-massive-iot
  - iot-massive-access-random-access
tags:
  - Ambient IoT
  - 3GPP
  - Random Access
  - Energy Harvesting
  - Massive IoT
target_paper:
  title: "Adaptive Contention-based Random Access for Uplink Reporting in 3GPP Ambient IoT Networks"
  authors:
    - David E. Ruiz-Guirola
    - Samer Nasser
    - Bikramjit Singh
    - Henrique Duarte Moura
    - Andrey Belogaev
    - Jeroen Famaey
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2605.04966v1
---
# 3GPP Ambient IoT 上行上报的自适应竞争随机接入

在传统蜂窝大规模物联网（如 NB-IoT）中，哪怕上千台终端在随机接入信道（RACH）发生碰撞，终端自带的锂电池也足以支撑它做指数退避重传。但到了 **3GPP Release 19 环境物联网（Ambient IoT, A-IoT）** 场景，这一前提彻底失效：无电池或仅带微法级储能电容的标签靠环境射频/光能采集工作，单次充能积攒的微焦耳（$\mu\text{J}$）能量往往**只够发一两次极短突发包**。

一旦基站或读写器（Reader）下发一条寻呼（Paging）指令盘点仓配货架上的数千枚标签，所有当前电量达标的标签在同一批接入机会（Access Opportunities, AOs）里盲目抢发，不仅会在空口撞得颗粒无收，还会瞬间抽干储能电容，导致大批标签跌入欠压掉电（Energy Outage）死区，连下一轮寻呼都听不见。Ruiz-Guirola 等人的论文（[arXiv:2605.04966](https://arxiv.org/abs/2605.04966v1)）针对 3GPP A-IoT 寻呼触发的竞争随机接入（CBRA）框架，提出了一套**能量采集感知（EH-aware）的读写器广播自适应接入概率控制机制**，在不给极简标签增加复杂状态负担的前提下稳住了碰撞率与盘点轮次。

---

## 1. 系统模型：储能电容门限与寻呼触发 CBRA 流程

论文严格对齐 3GPP TR 38.848 / Rel-19 A-IoT 的“读写器（gNB 或中间节点）$\leftrightarrow$ 无电池设备”双链路交互框架，将单枚标签的物理供能与协议接入耦合建模：

### 1.1 电容电压门限与二元运行状态

每枚无电池标签配备环境能量采集器与储能电容 $C$，记时刻 $t$ 的电容端电压为 $V(t)$（对应瞬时储能 $E(t) = \frac{1}{2} C V^2(t)$）。硬件电路存在严格的最低工作开启门限 $V_{\min}$（对应最低激活能量 $E_{\min} = \frac{1}{2} C V_{\min}^2$）：

$$S_i(t) = \begin{cases} \text{ON（可监听与接入）}, & V_i(t) \ge V_{\min} \\ \text{OFF（能量枯竭断流）}, & V_i(t) < V_{\min} \end{cases}$$

- 当 $S_i(t) = \text{OFF}$ 时，标签包络检波与基带逻辑关闭，**完全漏听当前轮次的下行寻呼（Reader-to-Device, R2D）**，只能在后台静默充电；
- 当 $S_i(t) = \text{ON}$ 且尚未完成本轮数据上报时，标签解调 R2D 寻呼帧（消耗解码能量 $E_{\text{rx}}$），若决定发起上行传输（Device-to-Reader, D2R），则再消耗一笔远大于接收的上行突发能量 $E_{\text{tx}}$（对于主动微功率发射的 Device C 或需维持高频反射时钟与传感读数的 Device B，$E_{\text{tx}}$ 会造成显著的电容电压跌落 $\Delta V$）。

### 1.2 寻呼触发的竞争接入（Paging-Triggered CBRA）交互时序

```text
Reader (gNB/中间读写器)                         A-IoT 标签群 (总规模 N, 待上报集合 U_r)
        │                                                       │
        ├── 1. R2D Paging 广播帧 (携带可用时隙数 M 与接入概率 p_a) ──►│ [仅 V_i >= V_min 的活跃子集 A_r 能解码]
        │                                                       ├── 依概率 p_a 投硬币决定本轮是否参与竞争
        │                                                       ├── 若参与：在 {1..M} 个接入机会(AO)中均匀选 1 个
        │◄─ 2. D2R 上行随机接入突发 / 小数据包上报 ──────────────┤ [耗能 E_tx；若同一 AO 仅 1 台发送则成功]
        │   (统计本轮空闲/成功/碰撞 AO 数量，更新下一轮 p_a)       │ [若 >=2 台选同一 AO 则碰撞失败，且白白耗掉电容电量！]
        ├── 3. R2D ACK / 下一轮 Paging (第 r+1 轮) ──────────────►│ [成功标签退场；碰撞掉电标签需等电容回充至 V_min]
```

这里暴露出无源网络与有源网络最本质的动力学差异：**在有源 Slotted ALOHA 中，碰撞只浪费当前时隙；在 A-IoT 中，一次碰撞不仅浪费时隙，还会把标签打入 $V_i < V_{\min}$ 的充电静默期，拉长后续多轮寻呼的长尾收敛时间**。

---

## 2. 核心机制：EH-Aware 接入概率自适应控制与手算算例

### 2.1 固定接入与盲退避为什么失灵？

假设单轮寻呼帧后跟随 $M$ 个正交接入机会（AOs，可为时隙或时频前导码资源），当前处于 `ON` 状态且有数据待报的就绪标签数为 $K_r = |\mathcal{A}_r|$。若每枚就绪标签以统一接入概率 $p_a \in (0, 1]$ 决定在本轮发包、并均匀随机挑选 $M$ 个 AO 之一，则单个 AO 恰好只有 $1$ 枚标签发送（无碰撞成功捕获）的概率，以及全帧期望成功上报标签数 $\mathbb{E}[S_r]$ 为：

$$\mathbb{P}(\text{单 AO 成功}) = \binom{K_r}{1}\frac{p_a}{M}\left(1 - \frac{p_a}{M}\right)^{K_r - 1}, \qquad \mathbb{E}[S_r] = K_r p_a \left(1 - \frac{p_a}{M}\right)^{K_r - 1} \approx K_r p_a \exp\!\left(-\frac{K_r p_a}{M}\right)$$

对 $p_a$ 求导可知，令瞬时空口吞吐率最大（达到 $e^{-1} \approx 36.8\%$ 理论峰值）的最优激活负载应满足 $K_r p_a^* = M$，即：

$$p_a^* = \min\!\left(1,\; \frac{M}{\hat{K}_r}\right)$$

传统随机接入不知道有多少标签刚才还在 `OFF` 充电、这一轮突然充饱电跨过 $V_{\min}$ 涌入竞争池 $\mathcal{A}_r$。论文设计的 **EH-aware 自适应控制器** 将计算复杂度全部留在算力充裕的 Reader 一侧：
1. Reader 根据上一轮 $M$ 个 AO 观测到的**空闲时隙比例 $f_0$、成功时隙比例 $f_1$ 与碰撞时隙比例 $f_c$**，结合环境能量到达速率统计规律（预估本轮从 `OFF` 恢复到 `ON` 的新增唤醒标签流量 $\Delta \hat{K}_{\text{EH}}$），在线追踪当前实际就绪竞争规模 $\hat{K}_r$；
2. Reader 在本轮下行 Paging 报文中仅嵌入一个量化后的**接入概率引导参数 $p_a$**（几比特开销）；
3. 标签侧零状态记忆负担：只要 $V_i \ge V_{\min}$ 解码出 Paging，就生成一个伪随机数 $u \sim \mathcal{U}(0,1)$；若 $u \le p_a$ 则挑一个 AO 发送，若 $u > p_a$ 则**本轮主动弃权休眠，把电容里宝贵的电荷留到下一轮寻呼**，避免无谓碰撞放电。

### 2.2 最小数值算例：看懂“主动缓发”如何同时救活吞吐与电量

设仓配读写器单轮提供 $M = 20$ 个接入时隙，货架上共有 $N = 250$ 枚标签待盘点，当前时刻有 $K_1 = 100$ 枚标签电容电压达到 $V_{\min}$ 处于 `ON` 态。设单次上行发射耗能占可用电容余量的 $80\%$（即一旦碰撞失败，标签立刻跌破 $V_{\min}$，至少要停歇 $3$ 轮才能重新充满）：

- **无控制盲抢基线（$p_a = 1.0$）**：
  $100$ 枚就绪标签全部挤进 $20$ 个时隙，归一化负载 $G = K_1 p_a / M = 100 / 20 = 5.0$。
  单轮期望成功标签数仅为 $\mathbb{E}[S_1] \approx 100 \times e^{-5.0} \approx \mathbf{0.67\text{ 枚}}$（几乎全军覆没）！更致命的是，其余 **约 $99$ 枚标签全部因碰撞白白耗尽电容能量跌入 `OFF` 断电态**，接下来连续两三轮寻呼空口反而陷入“无标签可用”的饥饿空转。
- **Reader 广播自适应概率（$p_a = M / K_1 = 20 / 100 = 0.20$）**：
  期望参与本轮发送的标签数被精准限流在 $100 \times 0.20 = 20$ 枚（$G = 1.0$）。
  单轮期望成功数跃升至 $\mathbb{E}[S_1] = 20 \times (1 - 1/20)^{99 \times 0.2} \approx 20 \times e^{-1} \approx \mathbf{7.36\text{ 枚}}$（单轮有效吞吐提升 **$11$ 倍**）！同时，抽签未中的 **$80$ 枚标签一微焦耳发射能量都没浪费**，稳稳保持 $V_i \ge V_{\min}$ 的满电 `ON` 状态，在紧接着的第 $2$ 轮寻呼中立即可用。

---

## 3. 原论文仿真结论与性能权衡

论文在符合 3GPP A-IoT 微瓦级功耗与间歇采集特性的密集部署场景下对比了传统固定概率 CBRA、纯信道退避方案与所提 EH-aware 自适应方案（Section IV）：

1. **高密度下碰撞率近似锁定为常数**：随着小区内标签总数大幅增长，无协调基线的碰撞概率急剧飙升至接近 $100\%$；而 EH-aware 广播机制通过动态压低 $p_a$，将每轮实际走上空口的活跃竞争负载锚定在 $M$ 附近，使**碰撞率在密集扩展时保持近似恒定**。
2. **显著削减完成全量上报所需的平均寻呼轮次（$\tau$）**：由于消除了“集体碰撞 $\to$ 集体欠压掉电 $\to$ 多轮空等回充”的恶性振荡，收集完目标标签报告所需的平均寻呼周期数 $\tau$ 显著缩短，直接压低了仓储盘点或环境批量抄表的端到端完成时延。
3. **微焦耳级能量利用率大幅改善**：将碰撞重传次数压到最低后，单枚标签平均完成一次有效上报消耗的累计采集能量显著下降，在弱光/弱射频边缘覆盖区（低充电速率）优势尤为突出。

---

## 4. 真实工程局限与落地边界

1. **隐藏终端与充电速率异构失配**：
   Reader 只能观测到已跨过 $V_{\min}$ 并尝试发送的标签反馈。如果场景内一部分标签正对射频波束/灯光（毫秒级充满），另一部分躲在金属阴影区（数十秒才充满一次），全局单一广播概率 $p_a$ 对阴影区刚攒够一次电量的标签偏保守（若抽签弃权，电容漏电可能导致它再次跌破 $V_{\min}$）。工程上需扩展为**按电容电压裕量分档的差异化接入概率**（电量极度充裕或即将漏电者赋予不同权重）。
2. **极简 Type A 标签的伪随机数硬件代价**：
   3GPP Device Type A 芯片逻辑预算仅数千等效门、功耗低于 $10\,\mu\text{W}$。要求标签解析可变多比特概率字段并生成高质量均匀伪随机数（LFSR），仍需占用额外的下行帧比特与数字门电路；若多枚低成本标签的伪随机种子相关性过高，仍会出现同步扎堆碰撞。
3. **多读写器交叠区的寻呼干扰**：
   论文聚焦单 Reader 管辖下的上行统计闭环；在实际大型立体仓库中，多个室内 Reader 覆盖区重叠，邻区未协调的 R2D 寻呼载波会干扰本区极微弱的 D2R 反向散射回波，使“空闲/碰撞时隙检测”本身出现误判，从而误导 $\hat{K}_r$ 负载估计。

## 参考文献

[1] D. E. Ruiz-Guirola, S. Nasser, B. Singh, H. D. Moura, A. Belogaev, J. Famaey, E. Katranaras, M. Shahabi, and O. L. A. López, "Adaptive Contention-based Random Access for Uplink Reporting in 3GPP Ambient IoT Networks," arXiv:2605.04966v1, 2026.
[2] 3GPP, "Study on Ambient IoT (Internet of Things) in NR," Technical Report TR 38.848, V18.0.0, 2023.
[3] L. G. Roberts, "ALOHA Packet System With and Without Slots and Capture," ACM SIGCOMM Computer Communication Review, vol. 5, no. 2, pp. 28–42, 1975.
