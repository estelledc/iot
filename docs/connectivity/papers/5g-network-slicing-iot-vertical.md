---
schema_version: '1.0'
id: 5g-network-slicing-iot-vertical
title: 5G 网络切片在 IoT 垂直行业中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 24
prerequisites:
  - 5g-mmtc-massive-iot-connection
  - 5g-urllc-industrial-iot
  - private-5g-networks
tags:
  - 网络切片
  - S-NSSAI
  - eMBB
  - URLLC
  - mMTC
  - NFV
  - SDN
  - 垂直行业
---
# 5G 网络切片在 IoT 垂直行业中的应用

在一座覆盖工业园区与配电网节点的 5G 基站扇区内，往往同时承载着三类需求截然冲突的物联网流量：**配电网差动保护装置**要求空口单向延迟稳定在 $1\sim 2\text{ ms}$ 以内且零排队丢包；**车间巡检 AGV 与机器视觉质检相机**周期性喷发数十 Mbps 的突发关键帧（I-Frame）；**数万只水电气与温振表计**则在后台持续汇入海量小包（业务特征参见 [5G mMTC 大规模连接](5g-mmtc-massive-iot-connection.md) 与 [5G URLLC 工业通信](5g-urllc-industrial-iot.md)）。

如果三股流量在无线接入网（RAN）共享同一个先入先出（FIFO）队列，AGV 摄像头一帧 $200\text{ KB}$ 的视频突发就能塞满接下来数个时隙的全部物理资源块（Physical Resource Block, PRB），将配网差动保护采样帧挤出 $5\text{ ms}$ 门限引发电网开关误跳闸；反之，如果在核心网和基站间按每类业务的**峰值带宽**切死互不借用的物理硬隔离分区，平时 $80\%$ 的空闲毫秒内昂贵的授权频谱白白空转，抄表与视频队列却在隔壁分区严重拥塞。5G 网络切片在垂直行业真正的技术决胜点，并非核心网云容器虚拟化，而是**接入网空口侧（gNB MAC 层）PRB 硬预留与带保底动态优先级抢占调度的定量权衡** [1, 3, 4]。

---

## 1. 从核心网 S-NSSAI 到基站空口 PRB 仲裁的信号链路

在 3GPP TS 23.501 与 TS 38.300 架构中，每一个端到端切片由 **单网络切片选择辅助信息（S-NSSAI）** 唯一标识：`S-NSSAI = 8-bit SST（切片/服务类型：1=eMBB, 2=URLLC, 3=MIoT）+ 24-bit SD（行业租户区分符）` [1]。当数据包进入基站分布单元（gNB-DU）的 MAC 调度器后，逻辑切片必须落地为每个时隙（如 $0.5\text{ ms}$）在 $N_{\text{PRB}}$ 个时频资源块上的精确切割动作：

```text
 [行业终端/网关] ── URSP 规则按业务端口匹配 S-NSSAI ──► 建立独立 PDU 会话 (绑定 5QI QoS 流)
                                                               │
 ┌─────────────────────────────────────────────────────────────▼───────────────────────────────────┐
 │ [5GC + 承载网隔离层] 独立或专属 UPF 分流 (园区本地卸载) ──► FlexE / SRv6 确定性承载队列 ──► gNB-CU │
 └─────────────────────────────────────────────────────────────┬───────────────────────────────────┘
                                                               ▼ 映射至切片感知无线承载 (DRB + 5QI)
 ┌─────────────────────────────────────────────────────────────────────────────────────────────────┐
 │ [gNB-DU MAC 空口两级切片调度器 (每时隙 0.5 ms 仲裁 N_PRB 个资源块)]                                │
 │  1. RRM Policy 配额池 (TS 28.541): DedicatedRatio(硬独占) | MinRatio(SLA保底) | MaxRatio(上限)    │
 │  2. 5QI 绝对优先级抢占 + Mini-slot (2/4 OFDM 符号) 打孔插入 (DCI 2_4 通知被抢占 eMBB 终端)         │
 └─────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### 1.1 3GPP RAN 切片三档资源配额模型（TS 28.541）

为打破“纯静态硬切浪费”与“纯动态混跑失控”的二元对立，**3GPP TS 28.541（5G 网络资源模型）** 在基站小区级为每个切片 $s \in \{1, \dots, S\}$ 定义了三组物理资源块比例边界 [2]：
1. **独占硬预留比例 $r_{\text{ded},s}$（`rrmPolicyDedicatedRatio`）**：无论切片 $s$ 当前有无数据，这部分 PRB 绝对锁定给切片 $s$，其他切片连 1 个空闲符号也不准借用（等效于频域硬切或独立带宽部分 BWP，零跨切片耦合，但空闲即浪费）；
2. **保底共享下限 $r_{\min,s}$（`rrmPolicyMinRatio`，满足 $\sum_s r_{\min,s} \le 100\%$）**：当切片 $s$ 有队列积压时，调度器**无条件优先保障**其至少拿到 $N_{\min,s} = \lfloor r_{\min,s} N_{\text{PRB}} \rfloor$ 个 PRB；一旦切片 $s$ 在本时隙无包可发，未用完的保底份额 $(N_{\min,s} - D_s(t))$ 立即在同一毫秒下放回公共共享池供其他活跃切片借用；
3. **弹性封顶上限 $r_{\max,s}$（`rrmPolicyMaxRatio`）**：防止大流量视频切片在空闲期无限制吞噬资源或推高邻区同频干扰。

同时，在单时隙内部，调度器结合 **3GPP TS 23.501 Table 5.7.4-1 标准 5QI 参数**（例如离散自动化/电网差动保护采用时延关键型 `5QI = 83`，默认优先级 $19$、包时延预算 $\text{PDB} = 10\text{ ms}$、误包率上限 $10^{-4}$；视频流采用 `5QI = 6`，优先级 $60$，$\text{PDB} = 300\text{ ms}$）执行两阶段分配与符号级打孔抢占（Preemption，TS 38.213 DCI Format `2_4`）[1, 5]。

---

## 2. 手算算例：电网差动保护 / 车间 AGV / 海量抄表三切片共站容量与时延折中

现对一座 $3.5\text{ GHz}$ 区域工业/电力混合基站（专网部署选项对比参见 [5G 工业专网架构](private-5g-networks.md)）进行逐时隙 PRB 账本核算，定量对比**无隔离混跑**、**PRB 静态硬预留**与**保底动态共享 + Mini-slot 抢占**三种机制下的空口时延与容量生灭：

### 2.1 基站空口物理容量与三切片负载画像

- **小区空口总池**：信道带宽 $B = 40\text{ MHz}$，子载波间隔 $\text{SCS} = 30\text{ kHz}$（每时隙长 $T_{\text{slot}} = \mathbf{0.5\text{ ms}}$，含 14 个 OFDM 符号，单符号长 $35.71\,\mu\text{s}$）。查 **3GPP TS 38.104 Table 5.3.2-1**，单时隙可用总资源池严格为 **$N_{\text{PRB}} = 106\text{ PRBs}$**。为聚焦上行回传瓶颈，考察上行增强帧结构下的连续上行可用时隙流（每上行时隙容量 $106\text{ PRBs}$）。
- **三切片真实并发需求**：
    1. **切片 S1（配电网差动保护，`SST=2, 5QI=83`）**：辖区 15 台开关站保护终端每 $1.0\text{ ms}$（即每隔 1 个上行时隙：偶时隙突发、奇时隙静默）同步上传三相电流相量包；采用高可靠低码率 QPSK（$R_c = 120/1024$），每台占 $2\text{ PRBs}$。因此偶时隙瞬时刚需 $D_1^{\text{even}} = 15 \times 2 = \mathbf{30\text{ PRBs}}$，奇时隙 $D_1^{\text{odd}} = \mathbf{0\text{ PRBs}}$（时间平均需求 $\bar{D}_1 = 15\text{ PRBs/slot}$）。**硬红线：空口排队 + 传输总延迟 $\le 1.0\text{ ms}$**。
    2. **切片 S2（车间 AGV 视觉巡检，`SST=1, 5QI=6`）**：8 台 AGV 持续回传 1080p 视频与状态（16-QAM），常态稳态需求 $D_2^{\text{norm}} = 56\text{ PRBs/slot}$；但每 $500\text{ ms}$ 出现一次持续 6 个时隙的视频关键帧（I-Frame）并发洪峰，瞬时请求冲高至 $D_2^{\text{burst}} = \mathbf{90\text{ PRBs/slot}}$（长期平均 $\bar{D}_2 \approx 57\text{ PRBs/slot}$）。
    3. **切片 S3（园区海量能耗与环境抄表，`SST=3, 5QI=9`）**：泊松平滑到达，平均请求服务率 $\bar{D}_3 = \mathbf{25\text{ PRBs/slot}}$，可容忍 $200\text{ ms}$ 排队。

先看全局资源不等式：三切片长期平均总需求为 $\bar{D}_{\text{sum}} = 15 + 57 + 25 = \mathbf{97\text{ PRBs/slot}} < 106\text{ PRBs/slot}$（物理载波总容量原本充裕）；但偶时隙叠加关键帧的瞬时洪峰高达 $30 + 90 + 25 = \mathbf{145\text{ PRBs/slot}} > 106\text{ PRBs}$。

### 2.2 三种 RAN 切片调度方案逐项手算对决

1. **方案 A：无切片混池 FIFO 调度（违背 URLLC 时延红线）**
    - 在 AGV 关键帧持续 6 个时隙的洪峰期内，S2 与 S3 每时隙灌入 $90 + 25 = 115\text{ PRBs}$，6 个时隙累计超出单槽容量并形成约 $210\text{ PRBs}$ 的未清空发送缓冲积压；
    - 此时到达的 S1 差动保护 $30\text{ PRBs}$ 采样包若排在缓冲队尾，仅清空前方 $210\text{ PRBs}$ 队列就需等待 $\lceil 210 / 106 \rceil = 2$ 个完整时隙（$1.0\text{ ms}$），加上自身传输 1 个时隙（$0.5\text{ ms}$）与 TDD 下行阻断等待（至少 $0.5\sim 1.0\text{ ms}$），**S1 空口尾部时延冲至 $2.0\sim 2.5\text{ ms} > 1.0\text{ ms}$**，直接触发电力继电保护拒动或误闭锁。

2. **方案 B：PRB 静态硬隔离（`DedicatedRatio` 锁死，引发抄表切片队列崩溃）**
    - 为确保 S1 偶时隙 $30\text{ PRBs}$ 零等待、S2 常态及半数洪峰流畅，工程师静态锁死硬分区：S1 独占 $N_{\text{ded},1} = \mathbf{30\text{ PRBs}}$（$28.3\%$），S2 独占 $N_{\text{ded},2} = \mathbf{66\text{ PRBs}}$（$62.3\%$），剩余留给 S3 抄表切片的硬分区仅剩：

        $$N_{\text{ded},3} = 106 - 30 - 66 = \mathbf{10\text{ PRBs/slot}}$$

    - **核算灾难后果**：
    - **频谱空转损耗**：S1 在所有奇数时隙无包可发，其名下的 $30\text{ PRBs}$ 被硬件栅栏死锁，仅这一项就永久浪费全站 $\frac{15}{106} = \mathbf{14.15\%}$ 的黄金频谱；
    - **S3 抄表切片队列爆炸**：S3 平均每时隙到达 $\bar{D}_3 = 25\text{ PRBs}$ 业务，分到的最大服务能力却被卡死在 $10\text{ PRBs/slot}$，排队论业务强度 $\rho_3 = \frac{25}{10} = \mathbf{2.50 > 1}$！缓冲队列无限发散直至内存溢出丢包，数万只水电表疯狂触发应用层重传，反过来把接入网 RACH 拖入风暴；与此同时，S2 在 $90\text{ PRBs}$ 关键帧突发时也因借不到闲置资源而每时隙被削掉 $24\text{ PRBs}$ 出现马赛克。

3. **方案 C：RRM 保底动态共享（`MinRatio`）+ 2-Symbol Mini-slot 抢占（最优工程解）**
    - 配置 `DedicatedRatio = 0`（取消死锁栅栏），设定保底配额：`S1 MinRatio = 30% (32 PRBs)`（优先级 19，开启 2-符号 Mini-slot 抢占）、`S2 MinRatio = 55% (58 PRBs)`（优先级 60，`MaxRatio = 85%` 即 $90\text{ PRBs}$）、`S3 MinRatio = 15% (16 PRBs)`（优先级 90，`MaxRatio = 100%` 闲时尽用）。
    - **逐时隙动态流转核算**：
    - **偶时隙（S1 突发 $30\text{ PRBs}$）**：S1 享有最高优先级与 $32\text{ PRBs}$ 保底额度，当即拿走 $30\text{ PRBs}$；即便 S1 数据在时隙第 3 个符号才突发抵达，gNB 直接在后续 **2 个 OFDM 符号（仅 $2 \times 35.71\,\mu\text{s} = \mathbf{71.4\,\mu\text{s}}$！）** 内打孔抢占正在发视频的子载波立即发出，把 S1 空口延迟死死钉在 **$0.15\sim 0.50\text{ ms}$**（$100\%$ 满足 $\le 1.0\text{ ms}$ 红线）；
    - **奇时隙（S1 静默 $0\text{ PRBs}$）**：S1 未动用的 $32\text{ PRBs}$ 在当个 $0.5\text{ ms}$ 自动回流入共享池！若恰逢 S2 关键帧洪峰，S2 可拿满上限 $90\text{ PRBs}$ 实现零花屏，余下 $16\text{ PRBs}$ 仍归 S3 保底；
    - **常态时隙（S1 均占 $15$，S2 占 $56$）**：S3 抄表切片平均每时隙可分得剩余全部容量 $C_3 = 106 - 15 - 56 = \mathbf{35\text{ PRBs/slot}} > 25\text{ PRBs/slot}$，服务负载率降至 $\rho_3 = \frac{25}{35} = \mathbf{0.714 < 1}$，队列平稳清空，全小区频谱有效负载率高达 $\frac{97}{106} = \mathbf{91.5\%}$！

| RAN 切片隔离机制 | S1 差动保护空口尾部时延 | S2 视频 I-Frame 突发可得峰值 | S3 抄表切片稳态负载率 $\rho_3$ | 空口频谱浪费率 |
| :--- | :--- | :--- | :--- | :--- |
| **A. 无切片 FIFO 混池** | **$2.0\sim 2.5\text{ ms}$（越限跳闸）** | $90\text{ PRBs}$ | $0.915$（全局混排） | $0\%$ |
| **B. 静态 PRB 硬预留** | $\le 0.50\text{ ms}$（达标） | 卡死在 $66\text{ PRBs}$（花屏） | **$\rho_3 = 2.50 > 1$（溢出崩溃）** | **$\ge 14.2\%$ 永久空转** |
| **C. 保底共享 + 符号抢占** | **$0.15\sim 0.50\text{ ms}$（达标）** | 奇时隙拿满 **$90\text{ PRBs}$** | **$\rho_3 = 0.714 < 1$（平稳收敛）** | **$0\%$（闲时全借出）** |

---

## 3. 失效边界与工程落地陷阱

1. **邻区同频干扰击穿单站 PRB 隔离**：无线电磁波不认识本基站的逻辑切片表。即使本小区给 S1 差动保护预留了编号 `#0~#29` 的 PRB，如果相邻扇区同一毫秒恰好在 `#0~#29` PRB 上满功率给手机发高清视频，小区交界处 DTU 的接收 SINR 会从 $+15\text{ dB}$ 暴跌至 $-2\text{ dB}$。由链路自适应定律，终端 MCS 从 16-QAM 跌回极低码率 QPSK，传同样字节所需的 PRB 数量瞬间膨胀 **$4\sim 5$ 倍**（从 $30\text{ PRBs}$ 涨到 $120\text{ PRBs}$），直接撑破本小区的保底配额！因此广域高可靠切片必须在相邻基站间实施跨站同频 PRB 协同静默或对齐同一子带分配给低占空比 URLLC [4]。
2. **公网 TDD 帧结构锁死上行物理时延底线**：国内运营商公网 5G 主力载波普遍采用下行倾斜的 `DDDDDDDSUU`（$5\text{ ms}$ 周期内连续 7 个下行时隙，仅 2 个上行时隙）或 $2.5\text{ ms}$ 双周期帧结构。在连续 7 个下行时隙（长达 **$3.5\text{ ms}$**）的物理静默期内，无论切片优先级设到多高，终端连半个上行比特都不允许发射。因此凡是要求上行端到端确定性延迟 $\le 4\text{ ms}$ 的工业闭环运动控制，在公网共享宏站上物理不可达，必须切换至工业专网 `DSUUU` 上行增强帧结构或辅以 FDD 上行载波 [6]。
3. **终端模组 URSP 多切片并发断层**：3GPP 规范设计了一台终端通过 **UE 路由选择策略（URSP）** 同时拉起多个不同 `S-NSSAI` 的 PDU 会话（例如同一台车间边缘网关把 PLC 报文送进 `SST=2` 切片、把监控视频送进 `SST=1` 切片）；但现网大量低成本工业 5G CPE 与模组固件仅支持单默认切片会话，若不在采购选型时实测模组 AT 指令与内核多网卡绑定对多 `S-NSSAI` 并发的支持度，整套多切片设计会在终端侧退化为单管道混传。

---

## 参考文献

1. 3GPP TS 23.501, *System architecture for the 5G System (5GS); Stage 2*, Release 17/18, 2023 (Section 5.15 Network Slicing; Table 5.7.4-1 Standardized 5QI to QoS characteristics mapping).
2. 3GPP TS 28.541, *Management and orchestration; 5G Network Resource Model (NRM); Stage 2 and stage 3*, Release 17, 2023 (`RRMPolicyRatio`: `rrmPolicyDedicatedRatio`, `rrmPolicyMinRatio`, `rrmPolicyMaxRatio`).
3. 3GPP TS 38.104, *NR; Base Station (BS) radio transmission and reception*, Release 17, 2023 (Table 5.3.2-1 Transmission bandwidth configuration $N_{\text{RB}}$ for FR1).
4. X. Foukas, G. Patounas, A. Elmokashfi, and M. K. Marina, "Network Slicing in 5G: Survey and Challenges," *IEEE Communications Magazine*, vol. 55, no. 5, pp. 94–100, May 2017.
5. 3GPP TS 38.213, *NR; Physical layer procedures for control*, Release 17, 2023 (Section 11.2 Downlink preemption indication DCI format 2_4).
6. 5G-ACIA (5G Alliance for Connected Industries and Automation), *5G Non-Public Networks for Industrial Scenarios*, White Paper, July 2019 (and *Using 5G Network Slicing in Industrial Scenarios*, 2023).
