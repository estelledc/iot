---
schema_version: '1.0'
id: geographic-routing-gpsr-iot
title: 地理路由GPSR在IoT传感器网络中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - energy-efficient-routing-wsn
  - flooding-vs-routing-mesh-iot
tags:
- GPSR
- 地理路由
- 贪心转发
- 周边模式
- WSN
- 局部最小值
- 平面化
---

# 地理路由GPSR在IoT传感器网络中的应用

## 1. 为什么几千个移动节点里，传统路由表彻底跑不动？

在广域野外环境监测、无人机集群（FANET）或车联网（VANET）多跳自组网中，传统拓扑路由（如 AODV、OLSR 或 RPL）要求节点维护指向目的地的路由表项或频繁全网洪泛寻路。当节点规模达到数千台且拓扑频繁变化时，传统协议会遭遇两重崩溃：
1. **内存溢出**：低端 MCU 根本存不下数千条全网路由表；
2. **控制信令风暴**：拓扑刚收敛，某个节点一移动或休眠，全网又得重新泛洪更新路由表。

**GPSR（Greedy Perimeter Stateless Routing，Karp & Kung, ACM MobiCom 2000）** 提出了一种彻底**无状态（Stateless）**的思路：只要每个节点知道**自己的地理坐标**、**一跳邻居的坐标**（通过局部周期信标交换）以及**数据包头里写着的目的节点坐标 $D$**，转发决策完全在本地瞬间完成——全网节点无需保存任何端到端路由表，内存占用仅为 $O(\text{邻居数})$。

---

## 2. 双模式转发机制：贪心转发 vs 周边绕行（Perimeter Mode）

GPSR 将转发拆为两个互补模式，平时走直线，撞墙才绕路：

### 2.1 模式一：贪心转发（Greedy Forwarding）

当前持有数据包的节点 $u$ 检查其一跳邻居集合 $\mathcal{N}(u)$，挑选**距离目的地 $D$ 欧氏距离严格小于自己且最近**的那个邻居 $v^*$ 作为下一跳：

$$
v^* = \arg\min_{v \in \mathcal{N}(u)} \|v - D\|_2, \quad \text{且满足 } \|v^* - D\|_2 < \|u - D\|_2
$$

**致命失效点——局部最小值（Local Minimum / Void 空洞）**：
当节点 $u$ 前方正好有一个湖泊、建筑群或节点死区（空洞）时，虽然网络在绕过空洞后完全连通，但 $u$ 周围的一跳邻居到 $D$ 的直线距离**全都比 $u$ 自己更远**。此时贪心转发直接卡死！

```text
           [邻居 A]
          /
    [节点 u]       ( 无节点空洞 / 湖泊 )        [目的节点 D]
          \
           [邻居 B]
  * A 和 B 到 D 的距离都大于 u 到 D 的距离，贪心模式在 u 处陷入局部最小值！
```

### 2.2 模式二：局部平面化 + 右手定则周边模式（Perimeter Mode）

遇到局部最小值时，数据包切换为 **Perimeter Mode**，并在包头记录进入周边模式的起点坐标 $L_p$，沿着空洞边缘绕行，直到到达某个比 $L_p$ 离 $D$ 更近的节点才切回贪心模式。

但无线图里充满**交叉边（Crossing Edges）**，在有交叉边的非平面图上盲目套用右手定则会导致数据包陷入死循环！因此 GPSR 必须先用纯局部运算把一跳邻居图裁剪成**无交叉边的平面图（Planar Graph）**，常用 **加布里埃尔图（GG, Gabriel Graph）** 或 **相对邻域图（RNG）**：

- **Gabriel Graph（GG）本地裁剪判据**：对于 $u$ 与邻居 $v$ 之间的连边 $(u, v)$，以线段 $uv$ 为直径画一个圆；若存在任意公共邻居 $w$ 落在这个圆内部，则**删除边 $(u, v)$**。等价的平方距离不等式（无需开方，适合 MCU 整数运算）为：

    $$
    \text{若存在 } w \in \mathcal{N}(u) \text{ 使得 } d^2(u, v) > d^2(u, w) + d^2(v, w), \quad \text{则删除边 } (u, v)
    $$

完成局部平面化后，节点 $u$ 执行**右手定则（Right-Hand Rule）**：从上一跳入边方向开始，逆时针扫描平面化后的邻接边，选遇到的第一条边转发出去（相当于走迷宫时右手始终扶着墙走），从而保证紧贴空洞外轮廓绕过障碍物；当穿越线段 $\overline{L_p D}$ 进入更靠近 $D$ 的新面时，同步切换面（Face Routing）。

---

## 3. 定量算例：局部 GG 平面化裁剪与贪心/周边模式手算

设二维平面上有一组无线节点（通信半径 $R = 100\text{ m}$），各节点坐标如下：
- 当前节点 $u = (0, 0)$，目的节点 $D = (150, 0)$；
- $u$ 的一跳邻居有 $v = (80, 0)$ 与 $w = (40, 30)$（检查距离：$d(u,v) = 80 \le 100$，$d(u,w) = 50 \le 100$，$d(v,w) = \sqrt{40^2 + 30^2} = 50 \le 100$，三者两两互联）。

### 第一步：用 GG 不等式判断边 $(u, v)$ 是否应当保留
计算三条边的距离平方：
- $d^2(u, v) = (80 - 0)^2 + (0 - 0)^2 = 6400$
- $d^2(u, w) = (40 - 0)^2 + (30 - 0)^2 = 1600 + 900 = 2500$
- $d^2(v, w) = (80 - 40)^2 + (0 - 30)^2 = 1600 + 900 = 2500$

代入 GG 判据：

$$
d^2(u, w) + d^2(v, w) = 2500 + 2500 = 5000 < 6400 = d^2(u, v)
$$

**判定结果**：节点 $w$ 落在以 $uv$ 为直径的圆内（$\angle uwv > 90^\circ$），因此在平面化子图中**删除长边 $(u, v)$**，只保留短边 $(u, w)$ 和 $(w, v)$。这既消除了潜在交叉边，顺带把一条 $80\text{ m}$ 的高耗电长边拆成了两条 $50\text{ m}$ 的可靠短边。

### 第二步：如果 $v$ 不存在（前方出现空洞），判断模式切换
假设 $v$ 电池耗尽下线，$u = (0, 0)$ 仅剩两个向后偏移的邻居 $A = (-30, 60)$ 和 $B = (-30, -60)$：
- $d(u, D) = 150\text{ m}$；
- $d(A, D) = d(B, D) = \sqrt{(150 - (-30))^2 + 60^2} = \sqrt{32400 + 3600} \approx 189.7\text{ m} > 150\text{ m}$。

没有任何邻居比 $u$ 更靠近 $D$，贪心转发终止；GPSR 立刻把包头模式置为 `Perimeter`，记下 $L_p = (0, 0)$，按右手定则从指向 $D$ 的虚拟射线（$0^\circ$）逆时针扫到第一条平面边 $u \to A$（约 $116.6^\circ$），将数据包发给 $A$ 开始沿空洞上边缘绕行，直至绕过空洞到达某个距离 $D$ 小于 $150\text{ m}$ 的节点后重新切回贪心模式。

---

## 4. 失效边界与真实无线环境下的三大坑

GPSR 的数学证明建立在一个极其理想化的假设上——**单位圆盘图（UDG, Unit Disk Graph）**：假设所有节点通信范围是半径完全相同的完美圆形，且坐标 100% 精确。在真实 IoT 现场，这三条假设经常同时崩塌：

1. **非对称链路与障碍物破坏平面化（引发永久环路）**：现实中两节点间可能因一堵墙挡住而无法通信（即便距离很近），或者 A 能听到 B 但 B 听不到 A。这会导致相邻两节点各自算出的局部 GG 子图不一致，残留下交叉边，周边模式直接陷入无限死循环（只能靠 IP TTL 耗尽强行丢包）。后续改进协议如 **CLDP（Cross-Link Detection Protocol，Kim et al., NSDI 2005）** 必须通过显式探测帧才能在真实非 UDG 无线图上保证无环。
2. **定位误差（GPS / RSSI 漂移）误删连通边**：哪怕定位误差只有通信半径的 $10\%$，GG 判据也可能把关键的桥梁边误删，导致原本连通的平面图被硬生生切裂成孤岛。
3. **目的地位置服务（Location Service）的隐藏开销**：GPSR 假设源节点天生知道目标节点 $D$ 的最新坐标。如果汇聚节点是固定基站，坐标静态写死即可；但若是任意移动节点间互访（如车联网），必须额外运行一套分布式位置查询服务（如 GLS），其信令维护开销在高频移动下不容忽视。

---

## 5. 参考资料

- B. Karp and H. T. Kung, "GPSR: Greedy Perimeter Stateless Routing for Wireless Networks," *Proc. 6th ACM/IEEE International Conference on Mobile Computing and Networking (MobiCom)*, pp. 243–254, Aug. 2000.
- Y.-J. Kim, R. Govindan, B. Karp, and S. Shenker, "Geographic Routing Made Practical," *Proc. 2nd USENIX Symposium on Networked Systems Design and Implementation (NSDI)*, pp. 217–230, May 2005 (揭示真实无线非 UDG 图下 GG 平面化失效问题并提出 CLDP).
- P. Bose, P. Morin, I. Stojmenović, and J. Urrutia, "Routing with Guaranteed Delivery in Ad Hoc Wireless Networks," *Wireless Networks*, vol. 7, no. 6, pp. 609–616, Nov. 2001 (Face Routing 数学完备性证明).
