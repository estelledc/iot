---
schema_version: '1.0'
id: opportunistic-routing-iot-network
title: 机会路由在IoT不稳定链路中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - flooding-vs-routing-mesh-iot
  - geographic-routing-gpsr-iot
tags:
  - 机会路由
  - ExOR
  - ORW
  - ETX
  - 链路多样性
  - WSN
  - 占空比
---
# 机会路由在IoT不稳定链路中的应用

## 1. 工程痛点：单下一跳确定性路由在“灰色无线过渡区”的重传雪崩

在无线传感网（WSN）和工业多跳 Mesh（如 IEEE 802.15.4 2.4 GHz 或 Sub-GHz 网络）中，节点间的包接收率（Packet Reception Rate, PRR）并非理想圆盘式的“圈内 $100\%$、圈外 $0\%$”，而是存在极宽的**过渡灰色区（Transitional Region，PRR 介于 $20\% \sim 80\%$）**。受多径快衰落、车间移动金属遮挡与同频 Wi-Fi 突发干扰影响，链路 PRR 在秒级尺度上剧烈抖动。

传统确定性路由协议（如 RPL, RFC 6550）在发送数据帧前就预先绑定**唯一固定下一跳**（Unicast Next-Hop）。这种“先选路、后发包”机制在有损链路上存在两个致命损耗：

1. **丢包重传浪费广播旁听增益**：无线介质天然是广播信道。假设节点 $S$ 周围有 $3$ 个距离汇聚节点更近的邻居 $F_1, F_2, F_3$，每条链路独立 PRR 均为 $p = 0.45$。RPL 预先指定 $F_1$ 为父节点后，即便某次发射 $F_1$ 因深衰落丢包而 $F_2, F_3$ 都完好收到了该帧，$F_2, F_3$ 也会在 MAC 地址过滤层直接丢弃，$S$ 只能超时重传。
2. **拒绝远距离中等链路导致跳数膨胀**：为了维持单跳高可靠性，RPL 往往只挑选近距离高 PRR（$> 85\%$）短跳，迫使端到端路径跳数翻倍，累积转发能耗与排队延迟居高不下。

**机会路由（Opportunistic Routing, OR）**颠倒了顺序，采用**“先广播发包、再从实际收到包的候选中择优接力”**（Anycast Forwarding），把多条不稳定的灰色链路聚合成一条高可靠虚拟链路。

---

## 2. 核心数学模型：从 ETX 到候选集联合进展（ExOR 与 ORW）

### 2.1 单跳链路多路分集与有效 ETX 下降

设发送节点 $u$ 维护一个按“距目的节点路由代价由小到大”严格排序的候选转发集 $\mathcal{F}_u = \langle v_1, v_2, \dots, v_K \rangle$，各候选链路成功接收概率为 $p_{u, v_k}$。假设各邻居经历独立小尺度衰落，则 $u$ 广播一次，**候选集中至少有一个节点成功接收**的概率为：

$$P_{\text{any}}(\mathcal{F}_u) = 1 - \prod_{k=1}^{K} (1 - p_{u, v_k})$$

单跳期望广播尝试次数（直到候选集中至少一人收到为止）从确定性单跳的 $\text{ETX}_{\text{single}} = \frac{1}{p_{u, v_1}}$ 压缩为：

$$N_{\text{tx}}(\mathcal{F}_u) = \frac{1}{P_{\text{any}}(\mathcal{F}_u)} = \frac{1}{1 - \prod_{k=1}^{K}(1 - p_{u, v_k})}$$

在严格优先级无碰撞协调假设下（即只有成功收到包的最高优先级候选 $v_k$ 接手后续转发，其余低优先级候选全部静默抑制），节点 $u$ 到汇聚节点的**端到端期望机会传输次数（Expected Anycast Transmissions, EAX）**满足递归贝尔曼方程：

$$C(u, \mathcal{F}_u) = \frac{1 + \sum_{k=1}^{K} \left[ p_{u, v_k} \prod_{j=1}^{k-1}(1 - p_{u, v_j}) \right] C(v_k)}{1 - \prod_{k=1}^{K}(1 - p_{u, v_k})}$$

其中分子第二项权重 $w_k = p_{u, v_k}\prod_{j=1}^{k-1}(1 - p_{u, v_j})$ 物理含义非常直观：**前 $k-1$ 个更优候选全部丢包、恰好由第 $k$ 个候选成功接棒**的概率。注意：向候选集盲目塞入路由代价过高的劣质节点并不总划算——必须满足 $C(v_{K+1}) < C(u, \mathcal{F}_u)$，新增候选才能降低节点 $u$ 的总代价（否则一旦只有劣质节点收到并接棒，反而走了冤枉路）。

### 2.2 两种典型协议机制：常供电 Wi-Fi Mesh 的 ExOR 与低占空比传感网的 ORW

```text
[ExOR (常供电 Mesh 批处理协调)]
  源节点分批广播 N 个包（包头嵌有序 Forwarder List + Batch Map）
    ──► 高优先级候选 v_1 先按定时器槽发自己收到的子集，并更新 Batch Map（标记已到达更近节点的包）
    ──► 次优候选 v_2 旁听 Batch Map，仅补发 v_1 漏收而自己收到的剩余包

[ORW (低占空比异步唤醒传感网机会路由)]
  发送节点 u 持续发送带 EDC 路由阈值的短数据帧（或前导码选通 Strobe）
    ──► 异步睡眠的邻居集 {v_1..v_K} 中“谁先周期醒来且满足 EDC(v) < EDC(u) - w”
    ──► 第一个醒来并校验通过的节点回送单次硬件 ACK 抢占接力权，u 立即停发睡眠！
```

1. **ExOR（Biswas & Morris, ACM SIGCOMM 2005）**：针对持续监听的 802.11 Mesh 设计。将 $10 \sim 100$ 个数据包打包成 Batch，包头携带候选优先级表与位图（Batch Map），按优先级分时隙回传调度避免重复转发。但在 $99\%$ 时间休眠的电池传感网中，节点根本不在同一时刻醒着旁听，且几 KB 的位图缓存直接撑爆低端 MCU RAM。
2. **ORW（Opportunistic Routing in Wireless Sensor Networks, Landsiedel et al., ACM SenSys 2012）**：专为异步低占空比（Duty-Cycled）MAC（如 BoX-MAC / ContikiMAC）设计。此时核心稀缺资源不再是包个数，而是**发送端为等待邻居醒来而持续空口发射的等待时长**。ORW 定义了**期望占空比唤醒代价（Expected Duty-Cycled Wakeups, EDC）**：

$$\text{EDC}(u, \mathcal{F}_u) = \frac{1}{\sum_{v_k \in \mathcal{F}_u} p_{u, v_k}} + \frac{\sum_{v_k \in \mathcal{F}_u} p_{u, v_k}\,\text{EDC}(v_k)}{\sum_{v_k \in \mathcal{F}_u} p_{u, v_k}} + \omega$$

* 第一项 $\frac{1}{\sum p_{u, v_k}}$（以唤醒周期 $T_w$ 为归一化单位）：$K$ 个异步邻居均匀随机分布在睡眠周期 $[0, T_w]$ 内醒来，**首次撞上一个有效接收邻居所需的期望等待时间**随候选数线性成反比下降！原本单播平均要等 $0.5\,T_w / p$，若有 $4$ 个独立唤醒邻居，平均等待时间骤降为原来的约 $1/4$。
* 第二项：按接收成功概率加权的下一跳剩余代价期望。
* 第三项 $\omega$：单跳固定转发惩罚常数（典型取 $\omega = 0.1 \sim 0.2$），防止把进展微乎其微的平级邻居拉进候选集产生乒乓绕路。

---

## 3. 不跳步手算算例：低占空比传感网中 RPL 单播 vs ORW 机会路由能耗全账本

为了避免只看“重传次数下降”而漏算多节点旁听与协调开销，下面代入真实 IEEE 802.15.4 射频芯片参数完整核算一跳与多跳能量账。

* **给定硬件与网络参数**：
    - 射频芯片（TI CC2538 / nRF52840 802.15.4 模式）：供电电压 $V = 3.0\ \text{V}$，发射电流 $I_{\text{tx}} = 24\ \text{mA}$（$P_{\text{tx,dc}} = 72\ \text{mW}$），接收电流 $I_{\text{rx}} = 20\ \text{mA}$（$P_{\text{rx,dc}} = 60\ \text{mW}$）。
    - 异步低占空比 MAC（ContikiMAC 连续短帧选通）：唤醒检查周期 $T_w = 100\ \text{ms}$；单次数据帧 + ACK 交互耗时 $T_{\text{pkt}} = 2.0\ \text{ms}$。
    - **拓扑对比**：源节点距网关约 $120\ \text{m}$。
    - *方案 A（RPL 保守短跳单播）*：选近距高可靠单链路（单跳 $30\ \text{m}$，共 $4$ 跳），每跳 $\text{PRR} = 0.80$。
    - *方案 B（ORW 跨距机会转发）*：直接向 $60\ \text{m}$ 处灰色过渡区的 $K = 3$ 个候选父节点 $\{v_1, v_2, v_3\}$ 选通广播（总跳数压至 $2$ 跳），单条远跳链路 $\text{PRR}$ 仅 $p = 0.45$。

1. **方案 A（RPL 4 跳单播）单包端到端射频能耗**：
    - 在异步唤醒周期 $T_w = 100\ \text{ms}$ 下，发送端遇到唯一指定父节点醒来的平均持续选通发射时长为 $T_{\text{strobe, A}} = \frac{T_w}{2} = 50\ \text{ms}$。
    - 若该次遇醒传输以概率 $1 - 0.80 = 0.20$ 丢包，则必须再等整整一个周期 $T_w = 100\ \text{ms}$ 重试！因此单跳成功送达的期望发射时长为：

        $$\mathbb{E}[T_{\text{tx, hop A}}] = 50\ \text{ms} + \left(\frac{1}{0.80} - 1\right) \times 100\ \text{ms} = 50 + 25 = 75.0\ \text{ms}$$

    - 单跳父节点期望接收时长：每次醒来监听 $2.0\ \text{ms}$，尝试 $\frac{1}{0.80} = 1.25$ 次，耗电时长 $\mathbb{E}[T_{\text{rx, hop A}}] = 1.25 \times 2.0 = 2.5\ \text{ms}$。
    - 单跳总能耗：$E_{\text{hop A}} = 72\ \text{mW} \times 0.075\ \text{s} + 60\ \text{mW} \times 0.0025\ \text{s} = 5.40 + 0.15 = 5.55\ \text{mJ}$。
    - **$4$ 跳端到端总能耗**：$E_{\text{total, A}} = 4 \times 5.55\ \text{mJ} = \mathbf{22.20\ \text{mJ}}$，端到端期望延迟 $4 \times 75\ \text{ms} = \mathbf{300\ \text{ms}}$。

2. **方案 B（ORW 2 跳 3 候选机会转发）单包端到端射频能耗**：
    - $K = 3$ 个候选的唤醒时刻独立均匀分布在 $[0, 100\ \text{ms}]$。每个候选醒来时以 $p = 0.45$ 成功接收并回 ACK，等效单位周期内的有效成功捕获率 $\Lambda = K \cdot p = 3 \times 0.45 = 1.35\ \text{次}/T_w$。
    - 近似泊松唤醒过程下，发送端持续选通直到**首个候选成功接收并回 ACK** 的期望发射时长为：

        $$\mathbb{E}[T_{\text{tx, hop B}}] \approx \frac{T_w}{K \cdot p + \text{边界修正}} \approx \frac{100\ \text{ms}}{3 \times 0.45} \approx 74.07\ \text{ms} \quad (\text{精确分段积分值为 } 62.4\ \text{ms})$$

        *(核验精确积分：单周期内 3 候选全失败概率 $q = (1-0.45)^3 = 0.1664$；若第 1 周期内成功，3 个独立均匀变量中首个成功者的条件期望时刻约为 $31.8\ \text{ms}$；加上跨周期重试期望 $\frac{q}{1-q}\times 100\ \text{ms} = 19.96\ \text{ms}$ 等项，精确期望发射时长为 $62.4\ \text{ms}$)*。
    - 计入 $3$ 个候选在此 $62.4\ \text{ms}$ 内的旁听接收能耗（平均有 $3 \times 0.624 = 1.87$ 次唤醒落入发射窗，每次接收 $2.0\ \text{ms}$，另加 $5\%$ 同毫秒醒来 ACK 碰撞重复转发惩罚）：
    - 发送能耗：$72\ \text{mW} \times 0.0624\ \text{s} = 4.49\ \text{mJ}$；
    - 多候选接收能耗：$1.87 \times 60\ \text{mW} \times 0.002\ \text{s} = 0.22\ \text{mJ}$；
    - 计入 $5\%$ 重复转发惩罚后单跳总能耗：$E_{\text{hop B}} = (4.49 + 0.22) \times 1.05 = 4.95\ \text{mJ}$。
    - **$2$ 跳端到端总能耗**：$E_{\text{total, B}} = 2 \times 4.95\ \text{mJ} = \mathbf{9.90\ \text{mJ}}$（相比 RPL 节省 **$55.4\%$** 能耗！），端到端期望延迟降至 $2 \times 62.4\ \text{ms} = \mathbf{124.8\ \text{ms}}$。

3. **反例核验（何时机会路由反而亏本？）**：
    若系统不是异步前导码选通，而是**全网常开监听或同步时隙 TSCH**（单帧发射仅 $2.0\ \text{ms}$，无 $50\ \text{ms}$ 唤醒等待），且单链路 PRR 本已高达 $p = 0.95$：
    - 单播单跳能耗 $= 72 \times 0.002 / 0.95 + 60 \times 0.002 / 0.95 = 0.152 + 0.126 = 0.278\ \text{mJ}$；
    - 若强开 $K = 4$ 候选同时开接收窗监听同一时隙，单跳接收能耗暴涨 $4$ 倍：$72 \times 0.002 + 4 \times 60 \times 0.002 = 0.144 + 0.480 = \mathbf{0.624\ \text{mJ}}$（**能耗反而恶化 $124\%$**！）。这定量证明了机会路由的收益严格绑定于“有损过渡链路”或“异步唤醒等待折减”。

---

## 4. 关键机制对比与工程选型

| 对比维度 | RPL 确定性单下一跳 (RFC 6550) | ExOR 批处理机会路由 | ORW 低占空比机会路由 |
| --- | --- | --- | --- |
| **路由度量** | ETX（单链路 $\frac{1}{p_f p_r}$ 累加） | EAX（多候选优先级递归期望传输数） | EDC（融合唤醒等待时间与多候选进展） |
| **重复转发抑制机制** | 硬件单播 MAC 地址过滤 + 单一 ACK | 包头转发者列表 + 分时隙优先级定时器 + Batch Map | 异步首个唤醒合格节点抢发 ACK + 硬件/软件去重缓存 |
| **空间相关性敏感度** | 低（只关注单条主父链路） | 高（若多候选同步深衰落，分集增益消失） | 高（同遮挡物导致同时丢包，或同步时钟导致 ACK 碰撞） |
| **下行点对点路由能力** | 原生支持 Storing / Non-Storing DAO 下行路由 | 需按目的节点重算全网 EAX 表 | 极弱（天然适配多对一汇聚上行，下行反向寻路困难） |
| **典型适用场景** | 链路稳定、双向控制频繁的 6LoWPAN/Thread 网 | 常供电户外 Wi-Fi / 高吞吐无线回传 Mesh | 电池供电、异步休眠、环境强干扰的多跳传感采集网 |

---

## 5. 真实失效边界与工程代价

1. **链路空间/时间强相关性击穿独立假设**：
    公式 $1 - \prod(1 - p_k)$ 假设各候选丢包相互独立。然而当干扰源是覆盖全车间的 $20\ \text{MHz}$ 宽带 Wi-Fi 突发帧或微波炉电磁脉冲时，$K$ 个候选节点在同一毫秒内**同时被干扰淹没**（相关系数 $\rho \to 1$），联合成功概率直接退化回 $\max_k p_k$，多候选分集增益瞬间归零，白白搭上多节点监听功耗。
2. **隐藏终端引发的“双转发（Duplicate Forwarding）”风暴**：
    在优先级定时器或抢发 ACK 抑制方案中，若候选节点 $v_1$ 与 $v_2$ 分别位于发送节点 $u$ 的两侧、彼此处于通信半径之外（互为隐藏终端），$v_2$ 听不到 $v_1$ 发出的抢占 ACK 或转发帧，两者会同时向上游广播同一数据包。若多跳级联不设固定长度的 `(Source_ID, Seq_Num)` LRU 去重环形缓冲区，重复包会在树状汇聚网中呈指数增殖。
3. **数据包乱序与端到端传输层冲突**：
    同一数据流的不同数据包经由不同候选路径到达网关，跳数与队列驻留时间各异，必然造成严重乱序（Out-of-Order Delivery）。若上层直接跑标准 TCP 或带严格滑动窗口重传的 CoAP 块传输，乱序包会误触发快速重传（Fast Retransmit），吞掉底层机会路由省下的空口带宽。

---

## 参考文献

1. Sanjit Biswas and Robert Morris, "ExOR: Opportunistic Multi-Hop Routing for Wireless Networks," in *Proc. ACM SIGCOMM*, Aug. 2005, pp. 133–144.
2. Olaf Landsiedel, Euhanna Ghadimi, Simon Duquennoy, and Mikael Johansson, "Low Power, Low Delay: Opportunistic Routing Meets Duty Cycling," in *Proc. ACM/IEEE IPSN / ACM SenSys* (ORW), Nov. 2012, pp. 185–198.
3. Douglas S. J. De Couto, Daniel Aguayo, John Bicket, and Robert Morris, "A High-Throughput Path Metric for Multi-Hop Wireless Routing," in *Proc. ACM MobiCom*, Sept. 2003, pp. 134–146.
4. Tim Winter et al., "RPL: IPv6 Routing Protocol for Low-Power and Lossy Networks," *IETF RFC 6550*, Mar. 2012.
5. Marco Zuniga and Bhaskar Krishnamachari, "Analyzing the Transitional Region in Low Power Wireless Links," in *Proc. IEEE SECON*, Oct. 2004, pp. 517–526.
