---
schema_version: '1.0'
id: energy-efficient-routing-wsn
title: 无线传感器网络能量高效路由协议
layer: 2
content_type: survey
difficulty: advanced
reading_time: 22
prerequisites:
  - data-aggregation-wsn-energy
  - geographic-routing-gpsr-iot
  - mesh-network-self-healing-routing
tags:
  - WSN
  - LEACH
  - GPSR
  - 能量路由
  - 网络生命周期
  - 数据聚合
  - 多路径
---

# 无线传感器网络能量高效路由协议

## 1. 为什么最短跳数路由会把传感器网络提前“烧穿”？

在传统互联网（OSPF/BGP）中，路由器插着市电，路由协议的目标是找跳数最少或带宽最大的路径。但在电池供电、难以人工更换电池的无线传感器网络（WSN）中，**“永远选最短路径”恰恰是网络过早瘫痪的罪魁祸首**：

1. **单跳长距离传输能耗呈非线性暴涨**：根据一阶无线电模型，发射能耗与距离的 $\alpha$ 次方成正比（自由空间 $\alpha = 2$，地面多径衰减 $\alpha = 4$）。硬跨一条长边往往比分成两跳短边耗电得多；
2. **最短路径把流量死压在少数关键节点上**：即使链路很短，如果所有节点都把靠近汇聚节点（Sink）的同一批中继当成最优下一跳，这些中继的电池会在几周内耗尽，在基站周围形成一圈无法逾越的**能量空洞（Energy Hole / Funneling Effect）**——哪怕外围 90% 的节点还剩满格电，整个网络也已彻底失联。

因此，WSN 能量高效路由的核心目标从“单包时延最小”转变为**最大化网络生命周期**——通常用**首个节点死亡时间（FND, First Node Dead）**或**半数节点死亡时间（HND）**来衡量。

---

## 2. WSN 能量高效路由四大范式全景

按照网络拓扑组织与路径决策依据，WSN 经典节能路由可分为四类：

| 路由范式 | 代表协议 | 核心节能机制 | 优势 | 典型缺陷 |
| :--- | :--- | :--- | :--- | :--- |
| **平面数据中心型（Flat）** | SPIN (1999)、Directed Diffusion (2000) | 用元数据协商（`ADV-REQ-DATA`）消除重复广播，沿梯度反向汇聚数据 | 无中心拓扑维护，适应动态事件 | 洪泛兴趣包开销大，规模超百节点后可扩展性差 |
| **分层簇型（Hierarchical）** | LEACH (2000)、PEGASIS (2002)、HEED (2004) | 轮换选举簇头（CH）并在簇内执行数据聚合，大幅削减长距回传包数 | **负载均衡与数据融合收益最大** | 单跳簇头直连基站不适合超大面积区域；周期成簇有控制开销 |
| **地理位置型（Location-based）** | GEAR (2001)、GAF (2001)、GPSR | 仅凭自身与一跳邻居坐标做局部转发，用虚拟网格让冗余节点轮流休眠 | **零全网路由表状态**，内存极省 | 依赖定位（GPS/锚点），空洞区绕行路径变长 |
| **能量感知多路径型（Energy-Aware）** | Minimum-Cost Forwarding、RPL 能量扩展 | 在链路代价函数中同时惩罚**发射功耗**与**节点低剩余电量**，主动绕开快没电的中继 | 精准延缓能量空洞，无缝兼容现代 6LoWPAN/RPL 栈 | 需周期通告剩余电量，过多更新会引发路由震荡 |

---

## 3. 核心数学模型：能量感知链路代价函数与路径手算

### 3.1 距离 vs 剩余电量的联合代价模型

参考 Chang & Tassiulas（IEEE/ACM ToN 2004）的最大生命周期路由（Maximum Lifetime Routing）框架，从节点 $i$ 经无线链路发送单位比特到节点 $j$ 的综合路由代价 $c_{ij}$ 常构造为：

$$
c_{ij} = \frac{e_{\text{tx}}(d_{ij})}{E_{\text{rem}, i}^{\ \beta}} \propto \left(E_{\text{elec}} + \varepsilon_{\text{amp}} d_{ij}^{\alpha}\right) \cdot \left(\frac{E_{\text{init}}}{E_{\text{rem}, i}}\right)^{\beta}
$$

各符号物理意义：
- $E_{\text{elec}}$：射频电路每比特基础能耗（典型 $50\text{ nJ/bit}$）；
- $\varepsilon_{\text{amp}} d_{ij}^{\alpha}$：功率放大器克服距离 $d_{ij}$ 衰减的能耗（自由空间 $\alpha=2$ 时 $\varepsilon_{\text{fs}} = 10\text{ pJ/bit/m}^2$）；
- $E_{\text{rem}, i} / E_{\text{init}} \in (0, 1]$：节点 $i$ 当前剩余电量比例；
- $\beta \ge 0$：电量保护权重因子（$\beta = 0$ 退化为纯最小能耗路由；$\beta = 2$ 时，电量掉到 $20\%$ 的节点代价暴涨 $25$ 倍，强迫流量绕开）。

### 3.2 定量算例：为什么“绕路多走一跳”反而更省电且更长寿？

假设源节点 $S$ 距离汇聚节点 $D$ 为 $d_{SD} = 100\text{ m}$（自由空间 $\alpha = 2$，$E_{\text{elec}} = 50\text{ nJ/bit}$，$\varepsilon_{\text{fs}} = 10\text{ pJ/bit/m}^2 = 0.01\text{ nJ/bit/m}^2$），中间存在两个可选中继：
- **中继 $R_1$** 位于中点（$d_{SR_1} = d_{R_1 D} = 50\text{ m}$），但长期过载，剩余电量仅剩 $20\%$（$E_{\text{rem}, R_1}/E_{\text{init}} = 0.2$）；
- **中继 $R_2$** 略微偏离直线（$d_{SR_2} = d_{R_2 D} = 60\text{ m}$），剩余电量充足为 $80\%$（$E_{\text{rem}, R_2}/E_{\text{init}} = 0.8$）。

先算每条路径发送 1 bit 的**物理总能耗**（含中继接收能耗 $E_{\text{rx}} = E_{\text{elec}} = 50\text{ nJ/bit}$）：
1. **方案 1（$S \to D$ 单跳直达）**：

    $$
    E_{\text{direct}} = 50 + 0.01 \times 100^2 = 50 + 100 = 150\text{ nJ/bit}
    $$

2. **方案 2（经 $R_1$ 两跳，$50\text{ m} + 50\text{ m}$）**：

    $$
    E_{R_1} = \underbrace{(50 + 0.01\times 50^2)}_{S\to R_1\text{ 发}: 75} + \underbrace{50}_{R_1\text{ 收}} + \underbrace{(50 + 0.01\times 50^2)}_{R_1\to D\text{ 发}: 75} = 200\text{ nJ/bit}
    $$

    *注：在 $\alpha = 2$ 自由空间、$100\text{ m}$ 下直连更省电；但若进入地面多径区（$\alpha = 4$，$\varepsilon_{\text{mp}} = 0.0013\text{ pJ/bit/m}^4$），单跳直达功放能耗将飙升至 $130\text{ nJ/bit}$，两跳总能耗立刻反超直连！*
3. **引入剩余电量保护（取 $\beta = 2$）比较两条中继路径代价（仅看瓶颈中继的转发惩罚）**：
    - 经 $R_1$ 的转发代价：$75 \times (1/0.2)^2 = 75 \times 25 = 1875$；
    - 经 $R_2$ 的转发代价：$86 \times (1/0.8)^2 = 86 \times 1.5625 \approx 134.4$。

尽管 $R_2$ 物理距离多出 $20\text{ m}$、单次多耗 $22\text{ nJ/bit}$，但其加权路由代价仅为 $R_1$ 的 **$7.2\%$**。能量感知路由会果断把流量切向 $R_2$，避免 $R_1$ 提前耗尽电池导致网络割裂。

---

## 4. 缓解“能量空洞（Energy Hole）”的四大工程手段

只要汇聚节点固定不动，靠近它的第一跳环带必然承受全网所有流量。实际 WSN 部署中，解决能量空洞靠以下四招组合拳：

1. **非均匀分簇（Unequal Clustering，如 EEUC）**：靠近基站的簇故意把半径划小，减少簇内数据聚合消耗，把省下来的电量留给跨簇中继转发；
2. **非均匀节点部署**：在靠近基站的 1–2 跳核心环带人为多撒 2–3 倍密度的冗余节点或配置更大容量锂亚硫酰氯电池；
3. **移动汇聚节点（Mobile Sink）**：让无人机或巡检车沿规划路线移动采集数据，把单跳高负载从固定一圈节点均匀摊薄到整个监测区域；
4. **RPL 复合目标函数（OF）**：在现代 6LoWPAN/Wi-SUN 工程栈（RFC 6550/6551）中，将链路质量 `ETX` 与节点剩余能量 `Node Energy Object` 组合进路由度量，并通过滞回阈值（Hysteresis）防止电量微小变化引发频繁切父节点。

---

## 5. 失效边界与工程代价

1. **控制信令反噬（Overhead Trap）**：如果每次剩余电量下降 $1\%$ 就全网泛洪更新路由表，收发路由控制包耗掉的电量往往超过“选出更优路径”省下的电量。工程上必须使用粗粒度电量分档（如仅在电量跨过 $70\%/40\%/20\%$ 阶梯时触发通告）配合 Trickle 定时抑制。
2. **跨层失配导致“理论节能、实测费电”**：许多纯理论 WSN 路由论文假设射频发射完就瞬间零功耗，忽略了底层 MAC 的空闲监听能耗（占总功耗 80% 以上）。如果路由层为了负载均衡频繁切换下一跳，反而破坏了底层 ContikiMAC 的相位锁定（Phase-Lock），导致实际电流不降反升。
3. **端到端时延与丢包率恶化**：绕开低电量节点往往意味着跳数增加、链路变长，在多跳无线高误码环境下，每多一跳不仅增加延迟，还会推高重传概率，必须为路由代价设置跳数与 ETX 封顶门限。

---

## 6. 参考资料

- J. N. Al-Karaki and A. E. Kamal, "Routing Techniques in Wireless Sensor Networks: A Survey," *IEEE Wireless Communications*, vol. 11, no. 6, pp. 6–28, Dec. 2004.
- J.-H. Chang and L. Tassiulas, "Maximum Lifetime Routing in Wireless Sensor Networks," *IEEE/ACM Transactions on Networking*, vol. 12, no. 4, pp. 609–619, Aug. 2004.
- W. R. Heinzelman, A. Chandrakasan, and H. Balakrishnan, "Energy-Efficient Communication Protocol for Wireless Microsensor Networks," *Proc. HICSS*, 2000 (LEACH 与一阶无线电能耗模型).
- J.-P. Vasseur et al., *Routing Metrics Used for Path Calculation in Low-Power and Lossy Networks*, IETF RFC 6551, Mar. 2012 (RPL 节点能量与链路 ETX 复合度量标准).
