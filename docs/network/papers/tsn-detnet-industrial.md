---
schema_version: '1.0'
id: tsn-detnet-industrial
title: TSN/DetNet 确定性网络：工业物联网的实时通信基石
layer: 3
content_type: survey
difficulty: advanced
reading_time: 28
prerequisites:
  - time-sync-ptp
  - opc-ua-tsn-industrial
tags:
  - TSN
  - DetNet
  - 802.1Qbv
  - 确定性网络
  - 工业以太网
  - 5G-TSN
  - FRER
---
# TSN/DetNet 确定性网络：工业物联网的实时通信基石

## 1. 工程痛点：为什么标准交换以太网跑不动硬实时控制

在汽车焊装多轴协同、印刷机械电子齿轮同步与变电站差动保护中，控制器与执行器按 $T_{\text{ctrl}} = 250\,\mu\text{s} \sim 1\,\text{ms}$ 的固定周期交互，要求端到端时延有严格上界、抖动控制在 $1\,\mu\text{s}$ 以内。

传统 IEEE 802.1Q 交换以太网即使开启严格优先级（Strict Priority, SP），把控制帧标记为最高优先级（PCP = 7），在工业现场与 IT 流量（机器视觉回传、文件备份）共网时依然会出现两类致命失控：

1. **非抢占大帧残余阻塞**：以太网 MAC 发送器一旦开始串行输出一帧数据，中途无法撤回。假设控制帧到达交换机出端口前 $1\,\text{ns}$，低优先级队列刚把一帧满载 $1500\,\text{B}$ MTU 的视频包送入 MAC：计入前导码（7 B）、帧起始定界符 SFD（1 B）、目的/源 MAC（12 B）、802.1Q VLAN 标签（4 B）、EtherType（2 B）、载荷（1500 B）、FCS 校验（4 B）及最小帧间间隙 IFG（12 B），物理层实际占用 $1542\,\text{B} = 12\,336\,\text{bit}$。在 $1\,\text{Gbps}$ 线速下，最高优先级控制帧必须原地等待：

    $$t_{\text{block}} = \frac{1542 \times 8}{10^9\,\text{bit/s}} = 12.336\,\mu\text{s}$$

    经过 5 跳交换机，仅低优先级残余帧造成的随机阻塞抖动就可累加至 $61.68\,\mu\text{s}$；一旦叠加多端口同优先级微突发（Microburst），尾延迟会跳变到数百微秒甚至毫秒级，导致伺服驱动器位置环失步。
2. **故障收敛过慢**：生成树协议（RSTP，IEEE 802.1D/Q）在链路断开后的重收敛耗时数十毫秒至秒级，而 $250\,\mu\text{s}$ 周期控制环连续丢帧 3～4 次（$< 1\,\text{ms}$）就会触发安全停机。

专用工业以太网（EtherCAT、PROFINET IRT、SERCOS III）靠定制从站芯片或封闭时隙解决了上述问题，但导致车间内控制网与 IT 网物理割裂。**IEEE 802.1 时间敏感网络（Time-Sensitive Networking, TSN）** 与 **IETF 确定性网络（Deterministic Networking, DetNet）** 的核心目标，是在标准以太网与 IP/MPLS 体系内用可数学证明的上界机制取代统计复用。

---

## 2. IEEE 802.1 TSN 核心机制拆解

TSN 不是单一协议，而是嵌入二层交换机数据面与控制面的模块化标准族，分别解决“统一时钟”“消除排队干扰”“压缩保护带”与“零切换容错”四个子问题。

| 标准编号 | 核心机制 | 解决的物理矛盾 |
|---|---|---|
| IEEE 802.1AS-2020 | gPTP 广义精确时间同步 | 为全网交换机提供亚微秒级对齐的公共硬件时钟（PHC） |
| IEEE 802.1Qbv-2015（并入 802.1Q-2022） | 时间感知整形器（TAS） | 按全局时间表周期性开关 8 个优先级队列门控，隔离控制帧与背景流 |
| IEEE 802.1Qbu-2016 & 802.3br-2016 | 帧抢占（Frame Preemption） | 允许高优先级 Express 帧切开传输中的低优先级大帧，压缩门控保护带 |
| IEEE 802.1Qci-2017 | 逐流过滤与管制（PSFP） | 在交换机入口按流与时间窗口丢弃越界突发或失步网卡的污染流量 |
| IEEE 802.1CB-2017 | 帧复制与消除（FRER） | 沿物理不相交双路径同时发包、收端按序列号去重，实现零切换时间容错 |
| IEEE 802.1Qcr-2020 | 异步流量整形（ATS） | 基于逐跳令牌桶紧急度整形，在无全网时钟同步条件下给出有界延迟 |
| IEEE 802.1Qcc-2018 | 集中配置模型（CUC / CNC） | 收集应用流 SLA 需求、统一求解全网门控时间表并经 NETCONF/YANG 下发 |

### 2.1 IEEE 802.1Qbv 时间感知整形器（TAS）与门控周期结构

交换机每个出端口维护 8 个业务类队列（Traffic Class, TC0～TC7），每个队列出口串联一个由硬件时钟驱动的电子开关（Gate）。**门控列表（Gate Control List, GCL）** 按周期 $T_{\text{cycle}}$ 循环执行条目 $(S_k, \Delta t_k)$，其中 $S_k \in \{0,1\}^8$ 为 8 位门状态掩码（`1` = 开门允许发送，`0` = 关门禁止出队），$\Delta t_k$ 为该状态持续时长。

为了确保在实时控制窗口 $T_{\text{RT}}$ 开启瞬间，链路上绝对没有尚未发完的尽力而为（Best-Effort, BE）残余帧，必须在实时窗口开启前插入一段**保护带（Guard Band, GB）**（或由交换芯片硬件执行 `MaxSDU` 剩余传输时间预检：凡在关门时刻前发不完的帧一律禁止出队）：

```text
|<----------------------------------- GCL 门控周期 T_cycle (例如 500 us) ----------------------------------->|
|                                                                                                            |
|  [ 保护带 Guard Band ]  [ 实时控制窗口 T_RT ]  [       尽力而为与诊断流量窗口 T_BE                         ] |
|  |<----- T_GB ------>|  |<---- W_ctrl ----->|  |<------------------ T_cycle - T_GB - W_ctrl ------------->| |
|                                                                                                            |
|  TC7 (周期运动控制): 0   1 (独占开门，零排队)   0 (关门)                                                    |
|  TC6 (非周期告警)  : 0   0                      1 (开门，严格优先级高于 TC0..5)                             |
|  TC0..5 (IT/视频)  : 0   0                      1 (开门；接近窗口末尾 T_GB 内禁止启动发不完的大帧)          |
+----------------------+-----------------------+-------------------------------------------------------------+
t = 0                t_open                 t_close                                                      T_cycle
```

### 2.2 保护带开销计算与 802.1Qbu/802.3br 帧抢占压缩

- **无帧抢占（纯 802.1Qbv）**：保护带长度必须覆盖最大非抢占帧的完整线速传输时间。对于带 VLAN 标签的 $1500\,\text{B}$ MTU 标准以太网帧（含前导码 8 B、帧头 18 B、载荷 1500 B、FCS 4 B、IFG 12 B，共 $L_{\max,\text{BE}} = 1542\,\text{B} = 12\,336\,\text{bit}$），在 $R = 1\,\text{Gbps}$ 链路上：

    $$T_{\text{GB, no-preempt}} = \frac{L_{\max,\text{BE}}}{R} = \frac{12\,336\,\text{bit}}{10^9\,\text{bit/s}} = 12.336\,\mu\text{s}$$

    若运动控制周期 $T_{\text{cycle}} = 250\,\mu\text{s}$，仅单个保护带就占去 $12.336 / 250 = 4.93\%$ 的周期预算；若一个周期内切分 3 个离散实时子窗口，近 $15\%$ 的带宽在保护带内无法发送大帧。

- **开启帧抢占（802.1Qbu + 802.3br）**：物理层 MAC 拆分为高实时 Express MAC（eMAC）与可抢占 Preemptable MAC（pMAC）。当 eMAC 帧就绪或门控即将切换时，只要当前正在发送的 pMAC 帧**已发字节 $\ge 60\,\text{B}$** 且**剩余未发字节 $\ge 64\,\text{B}$**，硬件即可在任意字节边界截断该帧，追加 4 B 分段校验码（mCRC）与帧间间隙后立即发 eMAC 帧，发完再用带续传定界符（SMD-C）与分段计数器的子帧恢复传输。
    因此，最坏不可抢占残余段发生在 pMAC 帧刚好还剩 $123\,\text{B}$ 帧体（差 1 B 无法拆成两个 $\ge 64\,\text{B}$ 合法最小片段）的临界时刻：
    - 按二层净帧口径（约 $124\,\text{B} = 992\,\text{bit}$）：传输耗时 $0.992\,\mu\text{s} \approx 1.0\,\mu\text{s}$；
    - 计入物理层前导码/SMD（8 B）与 IFG（12 B）后的完整线长（$123 + 20 = 143\,\text{B} = 1144\,\text{bit}$）：

        $$T_{\text{GB, preempt}} = \frac{143 \times 8}{10^9\,\text{bit/s}} = 1.144\,\mu\text{s}$$

    帧抢占将千兆链路上的保护带从 $12.336\,\mu\text{s}$ 压缩至约 $1\,\mu\text{s}$（缩减幅度超过 $90\%$）。

---

## 3. 多跳端到端有界时延公式与完整手算算例

### 3.1 逐跳流水线门控时延上界模型

考虑一条周期运动控制流从源节点（Talker）出发，经 $H$ 台采用存储转发（Store-and-Forward）的 TSN 交换机（共 $H+1$ 段物理链路）到达目的节点（Listener）。CNC 将沿途各跳 GCL 开门时刻按帧到达时刻逐跳移相（Green-Wave 流水线对齐），且已通过保护带消除低优先级残余帧阻塞。

单段链路与单台交换机的确定性耗时包含四项：

1. **线速串行化传输时延**：$d_{\text{tx}} = \dfrac{L_{\text{ctrl}}}{R}$，其中 $L_{\text{ctrl}}$ 为含前导码（8 B）与 IFG（12 B）的物理层总比特数，$R$ 为链路速率（bit/s）；
2. **介质电磁传播时延**：$d_{\text{prop}, h} = \dfrac{\ell_h}{v_p}$，其中 $\ell_h$ 为第 $h$ 段线缆长度（m），铜缆与石英光纤中信号传播速度 $v_p \approx 2 \times 10^8\,\text{m/s}$（即 $5\,\text{ns/m}$）；
3. **交换芯片内部转发延迟**：$d_{\text{proc}}$，从帧尾 FCS 校验完成到进入出端口队列门控前的固定硬件流水线查表时间；
4. **同窗口合流排队与时钟同步安全裕量**：若同一实时门控窗口内最多允许 $K$ 个等长同优先级控制帧汇聚竞争，最坏同级排队为 $(K - 1)d_{\text{tx}}$；设全网各节点相对主时钟的最大同步误差为 $\pm \epsilon_{\max}$（即相邻两节点间最大相对时钟偏差为 $2\epsilon_{\max}$），为防止上游发快或下游表慢导致帧在开门前到达或关门前发不完，每跳门控需留出对齐裕量 $\Delta_{\text{margin}} = 2\epsilon_{\max}$。

由此得到 $H$ 跳交换机（$H+1$ 段链路）的**端到端最坏时延严格上界**：

$$D_{\text{E2E}}^{\max} = (H + 1)\frac{L_{\text{ctrl}}}{R} + \sum_{h=1}^{H+1}\frac{\ell_h}{v_p} + H \cdot d_{\text{proc}} + H \cdot (K - 1)\frac{L_{\text{ctrl}}}{R} + H \cdot 2\epsilon_{\max}$$

且每台交换机分配给该实时窗口的**最小开门宽度**须满足：

$$W_{\min} = K \cdot \frac{L_{\text{ctrl}}}{R} + 2\epsilon_{\max}$$

### 3.2 焊装产线 4 跳千兆 TSN 手算算例

**输入工程参数**：
- 拓扑：主控运动 PLC → 4 台千兆 TSN 交换机（$H = 4, R = 10^9\,\text{bit/s}$）→ 末端伺服驱动器，共 5 段工业以太网双绞线，每段长 $\ell_h = 30\,\text{m}$；
- 控制周期与帧长：$T_{\text{cycle}} = 250\,\mu\text{s}$；二层以太网帧长 $108\,\text{B}$（含 MAC、VLAN、载荷与 FCS），加上 8 B 前导码/SFD 与 12 B IFG 后，物理层线长 $L_{\text{ctrl}} = 128\,\text{B} = 1024\,\text{bit}$；
- 交换机与同步指标：芯片转发处理延迟 $d_{\text{proc}} = 2.500\,\mu\text{s}$；全网 IEEE 802.1AS 硬件时间戳同步精度 $\epsilon_{\max} = \pm 200\,\text{ns} = 0.200\,\mu\text{s}$；每个实时窗口最多允许 $K = 2$ 条等长控制流合流。

**逐步核算**：
1. 单次线速传输时间：$d_{\text{tx}} = \dfrac{1024}{10^9} = 1.024\,\mu\text{s}$；5 段链路合计 $(4 + 1) \times 1.024 = 5.120\,\mu\text{s}$；
2. 5 段 $30\,\text{m}$ 网线传播时间：单段 $30 \times 5\,\text{ns} = 0.150\,\mu\text{s}$；5 段合计 $5 \times 0.150 = 0.750\,\mu\text{s}$；
3. 4 台交换机芯片内部处理时间：$4 \times 2.500 = 10.000\,\mu\text{s}$；
4. 4 跳同窗口双流合流最坏排队：$4 \times (2 - 1) \times 1.024 = 4.096\,\mu\text{s}$；
5. 4 跳时钟偏差对齐裕量：$4 \times (2 \times 0.200) = 1.600\,\mu\text{s}$。

将五项相加，端到端最坏时延上界为：

$$D_{\text{E2E}}^{\max} = 5.120 + 0.750 + 10.000 + 4.096 + 1.600 = 21.566\,\mu\text{s}$$

每跳交换机所需的最小门控开启宽度为：

$$W_{\min} = 2 \times 1.024 + 0.400 = 2.448\,\mu\text{s}$$

**工程对比结论**：在 $250\,\mu\text{s}$ 控制周期内，实时控制流最坏仅耗时 $21.566\,\mu\text{s}$，且每周期仅占用出端口 $2.448\,\mu\text{s}$（开启 802.1Qbu 抢占后连同 $1.144\,\mu\text{s}$ 保护带共 $3.592\,\mu\text{s}$，占总带宽 $1.44\%$），其余 $98.5\%$ 以上的链路容量可安全承载机器视觉与 IT 业务而不会给控制帧引入哪怕 $1\,\text{ns}$ 的额外排队。若关闭 802.1Qbv 退回普通严格优先级，仅 4 跳非抢占 $1542\,\text{B}$ 大帧就会叠加 $4 \times 12.336 = 49.344\,\mu\text{s}$ 的不可控抖动。

---

## 4. L2 TSN 与 L3 IETF DetNet 的边界对比

IEEE 802.1 TSN 工作在二层以太网桥接域（VLAN + MAC 寻址），适合单车间或单园区（通常数十跳以内）。当确定性流需要跨越多个三层子网、跨厂区路由骨干网或运营商城域网时，二层广播域与全网微秒级 GCL 移相不再可扩展，此时由 **IETF DetNet（RFC 8655 / RFC 8938）** 在 IP/MPLS 层接管。

### 4.1 DetNet 双子层架构与 PREOF

RFC 8655 与 RFC 8938 将 DetNet 数据面拆分为两个解耦子层：

```text
+-------------------------------------------------------------------+
|                   应用流 (OPC UA PubSub / IEC 61850)               |
+-------------------------------------------------------------------+
|  DetNet 服务子层 (Service Sub-layer): PREOF                       |
|   - PRF (Packet Replication): 入口节点按流复制报文送入多条显式路径 |
|   - PEF (Packet Elimination): 汇聚/出口节点按序列号丢弃重复副本    |
|   - POF (Packet Ordering)   : 利用重排缓冲消除双路径传播时延差乱序 |
+-------------------------------------------------------------------+
|  DetNet 转发子层 (Forwarding Sub-layer): 资源预留与显式选路        |
|   - 显式路径固定: MPLS-TE (S-Label/F-Label) 或 SRv6 SID 列表       |
|   - 拥塞保护与整形: 队列预留、CQF 循环排队转发、ATS 异步整形       |
+-------------------------------------------------------------------+
|        下层子网载体: IEEE 802.1 TSN 二层桥接域 / OTN 光传输网      |
+-------------------------------------------------------------------+
```

在 MPLS 数据面（RFC 8964）中，DetNet 报文在服务标签（S-Label）之上封装 32-bit DetNet 控制字（d-CW，高 4 位全 `0000`，低 28 位携带流序列号），用于跨三层路由器的 **PREOF（Packet Replication, Elimination, and Ordering Functions）**。相比二层 802.1CB FRER（使用 6 B R-TAG、`EtherType = 0xF1C1` 中的 16-bit 序列号，且通常不内置乱序重排），DetNet PREOF 增加了 **POF 保序功能**与 28-bit 大空间序列号，以应对广域双路径长度差达到数毫秒（千兆链路数毫秒即对应上千个报文在途）时的序列号回绕与乱序问题。

### 4.2 TSN 与 DetNet 核心工程边界对照

| 对比维度 | IEEE 802.1 TSN | IETF DetNet (RFC 8655 / 8938 / 8964 / 8939) |
|---|---|---|
| 协议层次与寻址 | L2 以太网（目的 MAC + VLAN VID + PCP） | L3 IP（六元组：IP/协议/端口/DSCP/Flow Label）或 MPLS（S-Label） |
| 覆盖拓扑尺度 | 局域网/车间桥接域（通常 $\le 7\sim 32$ 跳） | 跨子网园区骨干、多厂区互联、运营商城域/广域网 |
| 冗余与保序机制 | 802.1CB FRER（16-bit 序列号，复制+去重） | PREOF（MPLS d-CW 28-bit 序列号，复制+去重+显式保序 POF） |
| 主流整形调度 | 802.1Qbv 同步门控（TAS）+ 802.1Qbu 抢占 | 跨大网难维持微秒级逐包相位对齐，多用循环排队 CQF / 异步整形 ATS |
| 端到端时延/抖动上界 | 十余微秒～低毫秒，抖动 $< 1\,\mu\text{s}$ | 毫秒～数十毫秒（受长距光纤传播 $5\,\mu\text{s/km}$ 支配），有界抖动数十微秒～毫秒 |
| 跨层互通方式 | 作为 DetNet 的底层子网（RFC 9023 DetNet over TSN，在边界路由器做流映射） | 将整个 TSN 域视作三层拓扑中的一段有界延迟虚链路 |

---

## 5. 5G-TSN 桥接与传统工业以太网选型边界

在移动 AGV 与旋转机械臂滑环替换场景中，3GPP TS 23.501（Rel-16/17）将整个 5G 系统（UE ↔ gNB ↔ UPF）封装为一台对 CNC 透明的**逻辑 TSN 网桥**：终端侧部署设备侧转换器（DS-TT），UPF 侧部署网络侧转换器（NW-TT）。入口转换器打上 5G 内部时钟入口戳，出口转换器计算包在 5G 系统内的真实驻留时间（Residence Time），累加进 802.1AS `correctionField` 完成跨无线跨域对时。

但**无线空口物理规律决定了 5G-TSN 不能照搬有线 TSN 的微秒级指标**：即便采用 URLLC 免调度配置授权（Configured Grant）与迷你时隙（Mini-slot，2 个 OFDM 符号约 $71.4\,\mu\text{s}$ @ 30 kHz SCS），一旦遭遇车间金属多径深衰落触发一次 HARQ 物理层重传，单向空口时延就会增加 $0.5\sim 1.5\,\text{ms}$。因此：

- **板卡级/机台内极短周期伺服（周期 $\le 250\,\mu\text{s}$，抖动 $< 100\,\text{ns}$）**：**EtherCAT** 凭借飞读飞写（Processing-on-the-Fly，单帧穿过多台从站硬件寄存器仅耗时数百纳秒）在成本与极限周期上仍优于标准存储转发 TSN 交换网；
- **车间有线主干与多厂商 IT/OT 共网（周期 $250\,\mu\text{s} \sim 4\,\text{ms}$）**：**有线 TSN（802.1AS + 802.1Qbv + 802.1Qbu）** 消除协议孤岛，支持 OPC UA PubSub 与机器视觉共线；
- **移动设备无线接入（周期 $4\,\text{ms} \sim 20\,\text{ms}$）**：**5G 逻辑 TSN 桥**承载 AGV 编队调度与移动机械臂高层轨迹指令，底层微秒级电流/速度闭环必须留在车端本地控制器执行。

---

## 6. 失效边界与工程代价

1. **时钟失锁引发“实时帧撞门”灾难**：802.1Qbv 的零排队强依赖于 802.1AS 同步锁定。若主时钟（Grandmaster）掉线且交换机本地普通晶振频偏为 $20\,\text{ppm}$（即每秒漂移 $20\,\mu\text{s}$），仅失锁 $100\,\text{ms}$ 时钟偏差就会达到 $2\,\mu\text{s}$，突破算例中 $0.4\,\mu\text{s}$ 的对齐裕量。此时实时帧在关门期到达，被迫滞留整整一个门控周期 $T_{\text{cycle}}$，时延瞬间劣化数十倍。工程上必须配置热备 GM、监控同步偏移越界告警，并在 802.1Qci 入口过滤失步节点。
2. **全局 GCL 求解的组合爆炸与动态变更代价**：多跳多周期流的零抖动 GCL 编排可归约为可满足性模理论（SMT）或混合整数线性规划（MILP）NP-Hard 问题。百台交换机、数千条实时流拓扑下，新增一条流若重算全局相位表，求解耗时可达分钟级，且切换新旧 GCL 瞬间（`AdminBaseTime` 生效点）可能产生瞬态冲突。大规模车间应仅对最严苛的周期控制流启用 Qbv 门控，将其余告警流交给 802.1Qcr ATS 异步整形或严格优先级处理。
3. **全路径短板效应**：端到端路径上只要混入**任意一台**不支持 802.1AS 与 802.1Qbv 的普通商用交换机，确定性上界即刻作废，退化回微突发长尾排队。
4. **FRER / PREOF 双发带宽翻倍与共模失效**：802.1CB 与 DetNet PREOF 以**消耗双倍网络带宽**和收端重排缓冲区为代价换取零切换容错；若两条逻辑不相交路径在弱电井共用同一根光缆管道或同一台配电开关，单次挖掘或断电共模故障仍会同时切断双路。

---

## 参考文献

1. IEEE Std 802.1Q-2022, *IEEE Standard for Local and Metropolitan Area Networks—Bridges and Bridged Networks* (incorporating IEEE 802.1Qbv-2015 Scheduled Traffic, 802.1Qbu-2016 Frame Preemption, 802.1Qci-2017 PSFP, 802.1Qcc-2018 SRP Enhancements, and 802.1Qcr-2020 ATS).
2. IEEE Std 802.1AS-2020, *Timing and Synchronization for Time-Sensitive Applications*.
3. IEEE Std 802.3br-2016, *Specification and Management Parameters for Interspersing Express Traffic*.
4. IEEE Std 802.1CB-2017, *Frame Replication and Elimination for Reliability (FRER)*.
5. N. Finn, P. Thubert, B. Varga, and J. Farkas, "Deterministic Networking Architecture," IETF RFC 8655, Oct. 2019.
6. B. Varga, J. Farkas, L. Berger, A. Malis, and S. Bryant, "Deterministic Networking (DetNet) Data Plane Framework," IETF RFC 8938, Nov. 2020.
7. B. Varga et al., "Deterministic Networking (DetNet) Data Plane: MPLS," IETF RFC 8964, Jan. 2021.
8. B. Varga, J. Farkas, A. Malis, and S. Bryant, "Deterministic Networking (DetNet) Data Plane: IP over IEEE 802.1 Time-Sensitive Networking (TSN)," IETF RFC 9023, Jun. 2021.
9. 3GPP TS 23.501, *System Architecture for the 5G System (5GS)*, Clause 5.28 (Support for Time Sensitive Communications), Release 17/18.
10. A. Nasrallah et al., "Ultra-Low Latency (ULL) Networks: The IEEE TSN and IETF DetNet Standards and Related 5G ULL Research," *IEEE Communications Surveys & Tutorials*, vol. 21, no. 1, pp. 88–145, 2019.
11. S. S. Craciunas, R. S. Oliver, M. Chmelík, and W. Steiner, "Scheduling Real-Time Communication in IEEE 802.1Qbv Time Sensitive Networks," in *Proc. 24th International Conference on Real-Time Networks and Systems (RTNS)*, ACM, 2016, pp. 183–192.
