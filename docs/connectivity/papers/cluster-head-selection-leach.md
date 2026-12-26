---
schema_version: '1.0'
id: cluster-head-selection-leach
title: 簇头选择LEACH协议与改进算法
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites: UNKNOWN
tags:
  - LEACH
  - 簇头选择
  - WSN路由
  - HEED
  - DEEC
  - 能量均衡
  - 分层路由
---
# 簇头选择LEACH协议与改进算法

## 1. 工程痛点：为什么无线传感网“直接发给基站”和“固定选几个中继”都会过早死网？

在野外大面积部署的电池供电无线传感器网络（WSN，如百米见方农田布设 100 枚节点，基站位于百米之外）中，射频传输能耗随距离呈平方甚至四次方暴涨：
- **所有节点直连远端基站（Direct Transmission）**：远离基站的节点几周就耗尽电池率先死亡，远端监测区形成大面积盲区；
- **多跳最短路直传或固定簇头（Static Clustering）**：最靠近基站的一圈中继节点或固定充当汇聚簇头（Cluster Head, CH）的节点，被迫替全网几十个邻居转发数据包并持续开着接收机，电量被瞬间抽干，引发“能量空洞（Energy Hole）”导致整网瘫痪。

Heinzelman 等人在 HICSS 2000 / IEEE TWC 2002 [1][2] 提出的 **LEACH（Low-Energy Adaptive Clustering Hierarchy）** 开创了**分层分簇 + 周期轮换簇头 + 簇内数据融合（Data Aggregation）**三大核心机制，将全网重负载均匀摊派到所有节点头上，使网络首节点死亡时间（FND）延长数倍。

---

## 2. LEACH 概率阈值机制与最优簇头比例 $k_{\text{opt}}$ 推导

### 2.1 分轮（Round）状态机与动态选主阈值 $T(n)$

LEACH 将时间切分为等长的轮次（Round），每轮分**建簇阶段（Set-up Phase）**与**稳态传输阶段（Steady-State Phase）**：

```text
[第 r 轮 Set-up 建簇阶段]                               [Steady-State 稳态采集阶段]
 1. 各未当过簇头的节点生成 u ~ U(0,1), 若 u < T(n) 成为簇头  4. 成员节点仅在自己的 TDMA 时隙唤醒发包，其余时间关射频深睡!
 2. 新簇头广播 ADV，普通节点按最强 RSSI 选择入簇发 Join-Req  5. 簇头汇总全部成员数据做均值/极值融合 (N包压缩为1包!)
 3. 簇头为簇内成员分配正交 TDMA 时隙表并广播                 6. 簇头将融合后的 1 包单跳直发远端基站
```

设全网节点数 $N$，期望每轮当选的簇头比例为 $p$（即每 $1/p$ 轮每个节点恰好轮流当选 1 次簇头）。在第 $r$ 轮，仅允许在最近 $r \bmod (1/p)$ 轮内**尚未当过簇头的候选集合 $G$** 参与竞选，其当选概率阈值 $T(n)$ 精确定义为：

$$T(n) = \begin{cases} \dfrac{p}{1 - p \cdot \big(r \bmod \frac{1}{p}\big)}, & n \in G \\ 0, & n \notin G \end{cases}$$

**边界直觉核验**：设 $p = 0.1$（每 10 轮为一个大周期）。第 0 轮全员概率 $T = 0.100$；第 5 轮已有一半节点当过簇头，剩余节点阈值自动升至 $\frac{0.1}{1 - 0.5} = 0.200$；到第 9 轮（最后 1 轮），阈值精准等于 $\frac{0.1}{1 - 0.9} = \mathbf{1.000}$，确保剩下的节点 $100\%$ 轮上值班，然后清零 $G$ 开启下一大周期。

### 2.2 一阶无线电能耗模型与最优簇数 $k_{\text{opt}}$ 公式

按 Heinzelman 一阶无线电模型，发送 $l\text{ bits}$ 跨越距离 $d$ 的能耗为：

$$E_{\text{TX}}(l, d) = \begin{cases} l E_{\text{elec}} + l \varepsilon_{\text{fs}} d^2, & d < d_0 \\ l E_{\text{elec}} + l \varepsilon_{\text{mp}} d^4, & d \ge d_0 \end{cases}, \qquad d_0 = \sqrt{\frac{\varepsilon_{\text{fs}}}{\varepsilon_{\text{mp}}}}$$

接收能耗 $E_{\text{RX}}(l) = l E_{\text{elec}}$，簇头融合能耗 $E_{\text{DA}}$（典型参数：$E_{\text{elec}} = 50\text{ nJ/bit}$，$\varepsilon_{\text{fs}} = 10\text{ pJ/bit/m}^2$，$\varepsilon_{\text{mp}} = 0.0013\text{ pJ/bit/m}^4 \Rightarrow d_0 \approx 87.7\text{ m}$，$E_{\text{DA}} = 5\text{ nJ/bit/signal}$）。

在边长为 $M \times M$ 的监测区内均匀分布 $N$ 个节点、划为 $k$ 个簇时，总能耗对 $k$ 求导置零，得到**理论最优簇头数量 $k_{\text{opt}}$** [2]：

$$k_{\text{opt}} = \frac{\sqrt{N}}{\sqrt{2\pi}} \sqrt{\frac{\varepsilon_{\text{fs}}}{\varepsilon_{\text{mp}}}} \frac{M}{d_{\text{toBS}}^2}$$

- 簇头太少（$k \ll k_{\text{opt}}$）：单个簇半径过大，成员节点发给簇头的距离能耗激增；
- 簇头太多（$k \gg k_{\text{opt}}$）：每个簇头都要把包长距发给远端基站，丢失了数据聚合省电红利。

---

## 3. 最小手算算例：最优簇数计算与标准 LEACH 盲目选主的低电惨案

设农田面积 $M = 100\text{ m}$，部署 $N = 100$ 枚节点，基站位于农田外平均距离 $d_{\text{toBS}} = 120\text{ m}$（$> d_0 = 87.7\text{ m}$，适用四次方多径模型）：
1. **代入最优簇头数公式**：

    $$k_{\text{opt}} = \frac{\sqrt{100}}{\sqrt{2\pi}} \times 87.7 \times \frac{100}{120^2} = \frac{10}{2.5066} \times 87.7 \times \frac{100}{14400} \approx \mathbf{2.43} \implies \text{取 } k_{\text{opt}} = 3 \sim 5\text{ 个簇头 } (p \approx 0.05)$$

2. **核算单轮发送 $l = 4000\text{ bits}$ 的节能对比**：
    - 若 100 节点全部直连 $120\text{ m}$ 外基站：单节点能耗 $= 4000 \times (50\times 10^{-9} + 0.0013\times 10^{-12} \times 120^4) = 0.20 + 1.078 = 1.278\text{ mJ}$，全网单轮耗电 **$127.8\text{ mJ}$**；
    - 若选 $k = 5$ 个簇头（每簇 19 个成员平均距簇头 $22\text{ m}$）：95 个成员发给簇头仅耗 $95 \times 4000 \times (50\times 10^{-9} + 10\times 10^{-12} \times 22^2) = \mathbf{20.8\text{ mJ}}$；5 个簇头接收+融合+直传基站合计仅耗 $5 \times (19\times 0.20 + 20\times 0.02 + 1.278) = \mathbf{27.4\text{ mJ}}$；全网单轮总耗电骤降至 **$48.2\text{ mJ}$（单轮立省 $62.3\%$！）**。

---

## 4. 标准 LEACH 致命缺陷与主流改进算法（LEACH-C / HEED / DEEC）对比

原始 LEACH 完全靠独立掷骰子选主，在真实工程中有三大缺陷：
1. **不看剩余电量（可能选中只剩 $2\%$ 电量的残血节点当簇头，半轮就饿死失联）**；
2. **不看空间分布（可能随机把 5 个簇头全掷在西北角，东南角节点被迫超远距发射）**；
3. **假设所有簇头都能单跳直达基站（大面积园区根本做不到，必须多跳）**。

| 算法名称 | 核心改进机制 | 关键选主准则公式 / 特点 | 适用边界与额外代价 |
|----------|--------------|-------------------------|--------------------|
| **LEACH** [1] | 分布式概率轮换 | $T(n)$ 仅与轮次有关，零全局通信 | 仅限同构小网、单跳可达基站；首节点死亡偏早 |
| **LEACH-C** [2] | 基站集中模拟退火分簇 | 每轮各节点上报坐标与剩余电量，基站剔除低于均值电量者再全局选址 | 拓扑最均匀；需 GPS/定位且每轮增加集中上报开销 |
| **HEED** [3] | 混合能量+邻居度分布式迭代 | 初始当选概率 $CH_{\text{prob}} = C_{\text{prob}} \cdot \frac{E_{\text{residual}}}{E_{\max}}$，辅以簇内通信代价择优 | 无需位置信息、保证簇头分布均匀、支持多跳；建簇需多轮控制包交互 |
| **DEEC / SEP** [4] | 面向异构电池网络的加权概率 | 按节点残余电量与全网平均电量之比 $p_i = p_{\text{opt}} \frac{E_i(r)}{\bar{E}(r)}$ 分配选主权重 | 节点换新电池或混布高能/低能节点时寿命延长最显著；需估算全网平均能量 |

**工程现实边界**：在现代工业无线标准（如 Thread/RPL、WirelessHART）中，纯粹“每分钟全网推倒重来重新建簇”的纯随机 LEACH 极少直接照搬（因为频繁重选主、重建 TDMA 时隙与密钥同步的控制开销过大），但其核心思想——**残余电量加权路由度量 + 低占空比 TDMA 调度 + 边缘汇聚压缩**——已被广泛吸收进现代低功耗多跳协议栈中。

---

## 参考文献

[1] W. R. Heinzelman, A. Chandrakasan, and H. Balakrishnan, "Energy-Efficient Communication Protocol for Wireless Microsensor Networks," in *Proc. 33rd Hawaii International Conference on System Sciences (HICSS)*, Jan. 2000.  
[2] W. B. Heinzelman, A. P. Chandrakasan, and H. Balakrishnan, "An Application-Specific Protocol Architecture for Wireless Microsensor Networks," *IEEE Transactions on Wireless Communications*, vol. 1, no. 4, pp. 660–670, Oct. 2002.  
[3] O. Younis and S. Fahmy, "HEED: A Hybrid, Energy-Efficient, Distributed Clustering Approach for Ad Hoc Sensor Networks," *IEEE Transactions on Mobile Computing*, vol. 3, no. 4, pp. 366–379, Oct. 2004.  
[4] L. Qing, Q. Zhu, and M. Wang, "Design of a Distributed Energy-Efficient Clustering Algorithm for Heterogeneous Wireless Sensor Networks (DEEC)," *Computer Communications*, vol. 29, no. 12, pp. 2230–2237, Aug. 2006.
