---
schema_version: '1.0'
id: 5g-mmtc-massive-iot-connection
title: 5G mMTC 大规模 IoT 连接场景分析
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 24
prerequisites:
  - cellular-iot-evolution-2g-5g
  - lte-cat-m1-vs-nbiot
  - nbiot-power-saving-psm-edrx
tags:
  - mMTC
  - NB-IoT
  - LTE-M
  - 大规模接入
  - 连接密度
  - PSM
  - eDRX
  - Ambient-IoT
---
# 5G mMTC 大规模 IoT 连接场景分析

ITU-R M.2083 / M.2410（IMT-2020）与 3GPP TR 38.913 为大规模机器类通信（massive Machine-Type Communication, mMTC）设定了三项刚性物理边界：**每平方公里连接密度 $\ge 10^6\text{ devices/km}^2$、最大耦合损耗（MCL）达 $164\text{ dB}$（穿透地下管廊与金属表箱）、单节 $5\text{ Wh}$ 电池续航 $\ge 10$ 年** [1, 2]。

在城区典型宏基站网格（站间距 $\text{ISD} = 500\text{ m}$，三扇区六边形蜂窝，单基站覆盖面积 $\frac{\sqrt{3}}{2} \times 0.5^2 = 0.2165\text{ km}^2$，单扇区约 $0.072\text{ km}^2$）下，$10^6/\text{km}^2$ 意味着**单个扇区需要挂载约 $72,000$ 台终端**。这些水电气表计与状态传感器单次仅上传 $20\sim 200\text{ B}$ 短报文，全扇区净数据吞吐率相加不过几十 kbps，根本撑不满数据信道；真正令基站崩溃的是**随机接入信道（RACH）前导码碰撞雪崩**与**连接建链信令风暴**——传统蜂窝架构为搬运 $30\text{ B}$ 读数，需要在空口交互十余条 RRC 与核心网 NAS 控制消息，一旦遭遇区域停电后复电齐发，数千台节点在几秒内抢夺几十条正交前导码，直接将接入网锁死 [3, 4]。

---

## 1. 5G NR 带内共存演进与短包极简接入架构

面对海量窄带终端，3GPP 在 Release 15–17 并未推翻重造一套全新的“NR 窄带波形”，而是确立了高性价比的双轨演进架构（蜂窝代际背景参见 [蜂窝物联网 2G–5G 演进](cellular-iot-evolution-2g-5g.md) 与 [LTE Cat-M1 与 NB-IoT 对比](lte-cat-m1-vs-nbiot.md)）：
1. **空口带内打孔共存（In-Band Coexistence）**：由于 NB-IoT（带宽 $180\text{ kHz} = 1\text{ PRB}$）与 LTE-M（带宽 $1.08\text{ MHz} = 6\text{ PRB}$）均构建在 $15\text{ kHz}$ 正交子载波网格之上，3GPP TS 38.211 / TS 36.300 允许运营商直接在 **5G NR 宽带载波内部预留指定 RB（或利用 NR 边缘保护带 Guard-Band）嵌入 NB-IoT 与 LTE-M 载波**，共用同一套 5G 射频拉远单元（RRU），并经演进基站直连 5G 核心网（5GC AMF/SMF/UPF）享受切片与统一鉴权。ITU-R 已正式认证“NR + NB-IoT/LTE-M”联合技术集全面达标 IMT-2020 mMTC 百万连接指标 [2, 5]。
2. **控制面握手裁剪（4-Step RACH $\to$ 2-Step RACH / EDT / PUR）**：将“先建全套连接、再发几十字节、最后拆链”压缩为一步或两步早数传。

```text
【5G NR 宽带频谱内的 mMTC 原生带内共存 (SCS = 15 kHz 对齐网格)】
 ┌───────────┬──────────────┬────────────────────────┬───────────────────────────┬───────────┐
 │NR 保护带内 │  5G NR 数据  │  LTE-M 带内嵌入 (6 PRB) │      5G NR eMBB / RedCap  │ NB-IoT    │
 │NB-IoT 1PRB│  BWP 资源池  │     (1.08 MHz 窄带)     │        宽带调度区         │ 带内 1PRB │
 └───────────┴──────────────┴────────────────────────┴───────────────────────────┴───────────┘

【随机接入与短包早传信令裁剪：4-Step RACH vs Rel-16 2-Step RACH / EDT】
  传统 4-Step + 建链:  UE ──Msg1(Preamble)──► gNB ◄──Msg2(RAR+UL Grant)── UE ──Msg3(RRCReq)──► gNB ◄──Msg4── ... [再发数据，≥3 RTT]
  2-Step RACH / EDT:  UE ══MsgA (PRACH 前导码 + PUSCH 50B 加密传感净荷一并发出)══► gNB
                      UE ◄══MsgB (竞争解决确认 + 应用层 ACK，随即挂起回休眠)══════ gNB   [仅 1 RTT，信令砍半!]
```

---

## 2. 随机接入前导码碰撞模型与百万密度手算算例

### 2.1 正交前导码竞争碰撞概率推导

在单个物理随机接入时机（PRACH Occasion, RO）内，基站配置 $M$ 个正交竞争前导码（5G NR 为 Zadoff-Chu 根序列循环移位，单 RO 最大 $64$ 个码，扣除切换专用码后竞争池常取 $M = 48\sim 54$；NB-IoT NPRACH 为 $M \in \{12, 24, 36, 48\}$ 个 $3.75\text{ kHz}$ 单音跳频子载波）[4, 5]。

假设在同一 RO 内共有 $K$ 台物联网终端独立、均匀随机地从 $M$ 个前导码中挑选 1 个并发发送：
1. **特定终端视角下的个体前导码碰撞概率 $P_{\text{coll,UE}}$**：某终端选定码 $m$ 后，其余 $K - 1$ 台终端全部未选中码 $m$ 的无冲突概率为 $\left(1 - \frac{1}{M}\right)^{K-1}$，因此该终端与至少另一台终端撞码（导致 Msg3 解码失败或退避）的概率为：

    $$P_{\text{coll,UE}}(K, M) = 1 - \left(1 - \frac{1}{M}\right)^{K-1}$$

    （若统计该 RO 内任意特定前导码被选中或按总体 $K$ 次独立投掷近似，亦常写作 $P_{\text{coll}}(K, M) = 1 - \left(1 - \frac{1}{M}\right)^K$；当 $M$ 较大时两者数值紧邻）。
2. **单 RO 期望成功接入终端数（RACH 吞吐率）$S(K, M)$**：

    $$S(K, M) = K \left(1 - \frac{1}{M}\right)^{K-1} \approx K \, e^{-K / M}$$

    对 $K$ 求极值可知：当单次并发请求数 $K = M$ 时，单 RO 期望成功放行数达到硬物理上限 **$S_{\max} = M / e \approx 0.368 M$**（即 $48$ 个前导码每个周期最多成功放行 $17.6$ 台设备）；一旦瞬时到达加退避重传使 $K > M$，成功放行数随指数项急剧坍塌，信道坠入死锁。

### 2.2 手算算例：单扇区 $72,000$ 台电表在“日常错峰”vs“停电复电风暴”下的碰撞生死线

设定单扇区（$0.072\text{ km}^2$，达标 $10^6/\text{km}^2$ 密度）驻留 $N_{\text{UE}} = 72,000$ 台智能电表；基站每 $T_{\text{RO}} = 40\text{ ms}$ 开放 1 个随机接入时机（每秒 $f_{\text{RO}} = 25\text{ RO/s}$），每个 RO 配置 **$M = 48$ 个**竞争前导码（理论极限放行能力为 $25 \times 48 / e = \mathbf{441.5\text{ 台/s}}$）。

1. **工况 A：日常稳态周期错峰上报（每台电表每 $15\text{ 分钟} = 900\text{ s}$ 唤醒上报 1 包）**
    - 扇区总平均接入到达率：$\lambda_A = \frac{72,000}{900\text{ s}} = \mathbf{80\text{ 次/s}}$（仅为 RACH 极限容量的 $18.1\%$）；
    - 每个 RO 到达的平均并发终端数：$K_A = \frac{80}{25} = \mathbf{3.2\text{ 台}}$（取典型并发峰值 $K = 4$ 核算）：

        $$P_{\text{coll,UE}}(4, 48) = 1 - \left(1 - \frac{1}{48}\right)^{4-1} = 1 - (0.97917)^3 = \mathbf{6.12\%}$$

        （按 $1 - (1 - 1/48)^4$ 核算为 $8.08\%$）。超过 $92\%\sim 94\%$ 的电表一次握手成功，零星碰撞在 1 次随机退避后即被彻底消化，百万级连接密度平稳运行。

2. **工况 B：台风抢修后变压器合闸复电风暴（仅 $10\%$ 即 $7,200$ 台同相线电表在上电后 $5\text{ s}$ 内齐发上电告警）**
    - 瞬时初传到达率暴涨至 $\lambda_B = \frac{7,200}{5\text{ s}} = \mathbf{1,440\text{ 次/s}}$（超出极限容量 $3.26$ 倍！）；
    - 单个 RO 仅初传并发数就达到 $K_B = \frac{1440}{25} = \mathbf{57.6 \approx 58\text{ 台}}$。代入碰撞方程：

        $$P_{\text{coll,UE}}(58, 48) = 1 - \left(1 - \frac{1}{48}\right)^{57} = 1 - 0.3012 = \mathbf{69.88\%} \quad \Big(\text{按 } 1-(1-1/48)^{58} \text{ 为 } \mathbf{70.51\%}\Big)$$

    - **雪崩滚雪球推演**：第 1 秒内每个 RO 仅成功放行 $58 \times 0.3012 = 17.5$ 台，却留下 **$40.5$ 台失败终端**在 $200\sim 500\text{ ms}$ 退避窗口后重新涌入后续 RO！到第 2 秒末，单 RO 并发数叠加冲上 $K = 120$，此时碰撞率恶化至 $1 - (47/48)^{119} = \mathbf{91.8\%}$，单 RO 实际放行量反而暴跌至 $120 \times 0.082 = \mathbf{9.8\text{ 台}}$——系统彻底陷入“越重传越堵、越堵越耗尽电池”的活锁瘫痪！

3. **破局控制律验算（ACB / UAC 接入准入概率控制）**：
    基站检测到前导码占用率越限，立即在系统广播块（SIB）下发统一接入控制（Unified Access Control, UAC）准入概率因子 $p_{\text{pass}} = 0.25$（强制 $75\%$ 终端在本地推迟 $4\sim 16\text{ s}$ 再试）：单 RO 实际发射并发数被削峰至 $K_{\text{eff}} = 58 \times 0.25 \approx 14.5\text{ 台}$，碰撞率瞬间回落至 $1 - (47/48)^{14} = \mathbf{25.5\%}$，单 RO 稳定放行 $14.5 \times 0.745 = 10.8\text{ 台}$（每秒消化 $270$ 台），在约 $27\text{ s}$ 内无死锁排空全部 $7,200$ 条复电告警 [3, 4]。

---

## 3. 深覆盖（MCL $164\text{ dB}$）对连接容量的非线性吞噬

“单小区能挂多少万台设备”绝不是一个脱离覆盖等级的固定常数。NB-IoT 之所以能在地下两层水表井实现 $164\text{ dB}$ 最大耦合损耗（比 GSM 高出 $20\text{ dB}$），全靠**用时间换信噪比**——在物理层对同一数据块与控制信道重复发送 $N_{\text{rep}}$ 次（省电状态机细节参见 [NB-IoT PSM 与 eDRX 省电机制](nbiot-power-saving-psm-edrx.md)）：

| 覆盖增强等级 | 目标 MCL 上限 | 典型物理层重复次数 $N_{\text{rep}}$ | 传输 $50\text{ B}$ 上行占用空口时长 | 相对浅层终端的资源消耗倍率 |
| :--- | :--- | :--- | :--- | :--- |
| **CE Level 0（室外/窗边）** | $144\text{ dB}$ | $1 \sim 2$ 次 | $\sim 16\sim 32\text{ ms}$ | **$1\times$（容量基准）** |
| **CE Level 1（室内弱覆盖）** | $154\text{ dB}$ | $8 \sim 16$ 次 | $\sim 130\sim 260\text{ ms}$ | **$8\sim 16\times$** |
| **CE Level 2（地下管井/金属箱）** | **$164\text{ dB}$** | **$64 \sim 128$ 次** | **$1.0\sim 2.5\text{ s}$** | **$64\sim 128\times$！** |

**工程容量换算铁律**：1 台掉入 CE2 深覆盖等级的地下井盖传感器，每上报一次 $50\text{ B}$ 心跳包所霸占的窄带子载波秒数与电池毫焦电量，**等价于 $64\sim 128$ 台室外 CE0 电表的总和** [5]。在单个 $180\text{ kHz}$ NB-IoT 载波上，若 $100\%$ 终端处于 CE0，每小时可轻松调度逾 $10$ 万包；但只要辖区内有 **$15\%$ 的终端掉入 CE2 满重复态**，这 $15\%$ 的节点就会吃掉全载波超过 $90\%$ 的上行时频资源，令单载波有效容量直接缩水近 **10 倍**！

---

## 4. 失效边界与演进工程取舍

1. **固件整点硬编码引发“人造 DDoS 风暴”**：现场最常见的运维灾难并非基站故障，而是终端固件工程师在代码里写死了 `00:00:00` 整点唤醒抄表上传，把原本可平滑分摊在 $86,400\text{ s}$ 内的流量压缩到同一秒引爆 RACH 死锁。所有 mMTC 终端固件必须用设备唯一 `IMEI/IMSI` 哈希值做跨小时均匀打散，并在断网重连环路内置指数退避加均匀随机抖动（Jitter）。
2. **预配置上行资源（PUR）优于盲目非正交多址（NOMA）**：学术界曾广泛探讨免调度码域/功率域非正交多址（Grant-Free NOMA），但由于海量低成本节点开环功控误差常达 $\pm 6\text{ dB}$ 且活跃用户稀疏盲检测算力极重，3GPP Rel-15–17 并未将 NOMA 纳入商用必选规范；相反，针对静止周期上报的水电气表，Rel-16 在 NB-IoT/LTE-M 中落地的**预配置上行资源（Preconfigured Uplink Resources, PUR, TS 36.300）** 直接为终端静态分配专属周期时频槽——终端睡醒后**连 RACH 前导码都不用发**，直接在约定毫秒发包即睡，彻底将碰撞率降为零 [5]。
3. **PSM 极致省电与下行控制不可达的死结**：开启省电模式（PSM）将休眠电流压至 $3\,\mu\text{A}$ 后，终端射频接收机完全断电，核心网下发的应急关阀指令只能干等终端下一次主动发上行包（例如 24 小时后）后的几秒活跃窗口才能送达；燃气紧急切断等既要微安待机又要秒级下行唤醒的场景，必须改用 eDRX（如 $20.48\text{ s}\sim 81.92\text{ s}$ 寻呼周期）并配合 Rel-15/16 窄带唤醒信号（Wake-Up Signal, MWUS/NWUS）折中电池容量。

---

## 参考文献

1. ITU-R Recommendation M.2083-0, *IMT Vision — Framework and overall objectives of the future development of IMT for 2020 and beyond*, Sept. 2015 (and ITU-R Report M.2410-0, *Minimum requirements related to technical performance for IMT-2020 radio interface(s)*, Nov. 2017: $10^6\text{ devices/km}^2$ connection density).
2. 3GPP TR 38.913, *Study on Scenarios and Requirements for Next Generation Access Technologies*, Release 17, v17.0.0, Mar. 2022.
3. C. Bockelmann, N. Pratas, H. Nikopour, K. Au, T. Svensson, C. Stefanovic, P. Popovski, and A. Dekorsy, "Massive Machine-Type Communications in 5G: Physical and MAC-Layer Solutions," *IEEE Communications Magazine*, vol. 54, no. 9, pp. 59–65, Sept. 2016.
4. M. Hasan, E. Hossain, and D. Niyato, "Random Access for Machine-to-Machine Communication in LTE-Advanced Networks: Issues and Approaches," *IEEE Communications Magazine*, vol. 51, no. 6, pp. 86–93, June 2013.
5. 3GPP TS 36.300, *E-UTRA and E-UTRAN; Overall description; Stage 2*, Release 16/17 (Annex & clauses on NB-IoT / eMTC in-band NR coexistence, Early Data Transmission EDT, and Preconfigured Uplink Resources PUR).
6. 3GPP TS 38.300, *NR; NR and NG-RAN Overall Description; Stage 2*, Release 17, 2023 (Section 9.2.6 2-step Random Access Procedure).
