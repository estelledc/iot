---
schema_version: '1.0'
id: iot-massive-access-random-access
title: 大规模IoT随机接入与拥塞控制
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - grant-free-access-massive-iot
  - lpwan-capacity-planning-dense
tags:
  - 随机接入
  - RACH
  - ACB
  - EAB
  - 拥塞控制
  - mMTC
  - NB-IoT
---
# 大规模IoT随机接入与拥塞控制

人类手机上网的流量服从温和的异步泊松过程：即使一个宏基站覆盖 $3,000$ 名居民，同一毫秒点击屏幕发起随机接入（RACH）的通常不超过 $1\sim 2$ 人。然而物联网（mMTC）最凶险的流量形态是**物理事件耦合的同步海啸**：当整片街区停电后恢复来电、燃气管道压力越限、地震横波扫过或零点抄表定时器同时触发时，小区内 **$10,000 \sim 50,000$ 台休眠终端会在短短 $10\text{ s}$ 内齐刷刷苏醒抢发 `Msg1` 前导码**。

由于单个物理随机接入时机（PRACH Occasion）只有几十根正交前导序列（如 LTE/5G 标准 64 根序列扣除免竞争保留后仅剩 $M = 54$ 根，NB-IoT 单锚点载波 NPRACH 仅 $M = 48$ 个子载波），一旦并发尝试数跨过临界点 $n > M$，碰撞失败重传与新到达终端叠加，会在 $200\text{ ms}$ 内把随机接入信道彻底锁死为**零有效吞吐死局**，甚至连带掐断同一基站上的急救电话与车载告警。

---

## 1. 有限前导码碰撞数学模型与 3GPP Beta 突发流量分布

### 1.1 $M$ 序列单时隙随机接入的碰撞与极值公式

设单个随机接入时机（RAO）拥有 $M$ 个正交竞争资源（Zadoff-Chu 循环移位前导序列或 NPRACH 跳频子载波组），在该时隙内共有 $n$ 台终端独立等概率（$1/M$）随机抽取一根前导码发射。
1. **单台特定终端免于前导碰撞的概率**（其余 $n-1$ 台全部没抽中它这根序列）：

    $$P_{\text{succ,ue}}(n, M) = \left(1 - \frac{1}{M}\right)^{n-1} \approx e^{-\frac{n-1}{M}}$$

    （注：即便两台终端抽中同一根前导码时基站检出了能量并发出 `Msg2 RAR`，两台终端随后会在同一块上行资源上同时发 `Msg3`，在无强功率差捕获时依然在 `Msg3/Msg4` 竞争解决阶段撞毁。）
2. **该 RAO 时隙内全系统成功无碰撞接入的期望终端总数**：

    $$\mathbb{E}[N_{\text{succ}}] = n \left(1 - \frac{1}{M}\right)^{n-1} \approx n e^{-n/M}$$

    对 $n$ 求极值可知：当且仅当**单时隙并发竞争人数恰好等于总前导码数 $n^* = M$** 时，系统达到最大单槽接入吞吐 **$\mathbb{E}[N_{\text{succ}}]_{\max} \approx \frac{M}{e} \approx 0.3679 M$**（例如 $M = 54$ 时每时隙顶天只能放行 **$19.9$ 台**终端！）。一旦并发数涨到 $n = 400$（对于万级表计仅 $4\%$ 唤醒），单时隙成功期望人数反而从 $19.9$ 台暴跌至 $400 \times (53/54)^{399} = \mathbf{0.24\text{ 台}}$，**$99.94\%$ 的前导发射全部变成互相踩踏的废热**！

### 1.2 3GPP TR 37.868 Beta 分布突发到达模型

为了终结早期厂商用“24 小时均匀泊松分布”粉饰接入容量的假象，3GPP 在 **TR 37.868** 中规定压力测试必须采用 **Traffic Model 2（同步突发 Beta 分布模型）**：设小区内 $N_{\text{total}}$ 台机器终端在灾害/复电后的激活窗口 $[0, T_A]$（标准测试严苛设定 $T_A = 10\text{ s}$）内按 Beta 概率密度函数唤醒：

$$p(t) = \frac{t^{\alpha - 1}(T_A - t)^{\beta - 1}}{T_A^{\alpha + \beta - 1} \cdot B(\alpha, \beta)}, \qquad 0 \le t \le T_A$$

标准取形状参数 $\alpha = 3, \beta = 4$（Beta 函数 $B(3,4) = \frac{2!\,3!}{6!} = \frac{1}{60}$），其峰值出现在 $t_{\text{peak}} = \frac{\alpha - 1}{\alpha + \beta - 2} T_A = \mathbf{0.4\, T_A}$（即第 $4.0$ 秒），峰值瞬时到达速率高达平均速率的 **$2.0736$ 倍**：

$$\lambda_{\text{peak}} = N_{\text{total}} \cdot p(0.4 T_A) = N_{\text{total}} \cdot \frac{60 \times (0.4)^2 \times (0.6)^3}{T_A} = \mathbf{2.0736\, \frac{N_{\text{total}}}{T_A}}$$

当 $N_{\text{total}} = 30,000$、$T_A = 10\text{ s}$ 时，第 $4$ 秒瞬时涌入高达 **$6,221\text{ 次/秒}$** 的新鲜接入洪峰！

---

## 2. 四道防线协同：从空口准入阀门到核心网削峰

要把超过信道极限几十倍的洪峰平摊到安全水位 $n \approx M$ 附近，3GPP 构建了“接入前硬拦截 $\to$ 碰撞后时间打散 $\to$ 信道级隔离 $\to$ 核心网节流”四级联动防线：

```text
30,000 台突发唤醒终端
   │
   ▼ [第 1 道阀门: 接入前广播准入拦截 —— 终端根本不开功放，省电且保空口!]
┌─────────────────────────────────────────────────────────────────────────┐
│ • EAB (SIB14 / 5G UAC): 位图一刀切挂起低优先级延迟容忍表计 (Access Cat) │
│ • ACB (SIB2 ac-BarringFactor p): 抽随机数 u < p 才准进 RACH，否则睡 T_bar│
└──────────────────────────────────┬──────────────────────────────────────┘
                                   ▼ (仅放行 n ≈ M 台进入当前 RAO)
┌─────────────────────────────────────────────────────────────────────────┐
│ [第 2 道阀门: RACH 信道隔离与碰撞退避]                                   │
│ • NB-IoT 多载波分流 (Non-anchor NPRACH) + 按 CE0/1/2 独立划分前导子载波池│
│ • RAR Backoff Indicator (BI): 撞车终端在 [0, W_BI] (最高 960ms~1920ms) 退避│
└──────────────────────────────────┬──────────────────────────────────────┘
                                   ▼
┌─────────────────────────────────────────────────────────────────────────┐
│ [第 3/4 道阀门: RRC / NAS 核心网反压 (Back-pressure)]                    │
│ • RRC Reject (waitTime 1~16s) / NAS T3346 拥塞退避定时器防 AMF 信令雪崩 │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.1 ACB / 5G UAC 概率阀门与最优放行因子动态方程

在接入类别限制（**ACB**，5G NR 演进为更细粒度的统一接入控制 **UAC**，支持 64 个接入类别 Access Categories 与运营商自定义类别）中，基站在系统广播块（SIB2/SIB1）中实时下发两个参数：**放行概率因子 $p \in [0.05, 0.95]$** 与**基准禁止时长 $T_b \in \{4, 8, \dots, 512\}\text{ s}$**。
终端在发 `Msg1` 前先在本地生成均匀随机数 $u_1 \sim \mathcal{U}(0,1)$：
- 若 $u_1 < p$：准许立即发起 PRACH；
- 若 $u_1 \ge p$：**一毫瓦射频都不发**，再抽一个随机数 $u_2 \sim \mathcal{U}(0,1)$，在本地静默休眠随机禁止时间：

    $$T_{\text{bar}} = (0.7 + 0.6\, u_2) \times T_b \in [0.7 T_b,\, 1.3 T_b]$$

**最优动态 ACB 闭环控制律**：若基站通过统计上一周期空闲前导数 $M_{\text{idle}}$（由 $M_{\text{idle}} \approx M e^{-\hat{n}/M}$ 反推当前真实积压竞争人数估值 $\hat{n} = -M \ln(\max(M_{\text{idle}}, 0.5)/M)$），要想把下一时隙实际开火人数精准钳制在极值点 $M$，只需将广播放行概率动态设为：

$$p^* = \min\!\left(1,\; \frac{M}{\hat{n}}\right)$$

### 2.2 EAB（扩展接入限制）与 NB-IoT 覆盖等级分池

- **EAB（Extended Access Barring，LTE SIB14 / NB-IoT SIB14）**：ACB 依然会让 $(1-p)$ 之外的少量抄表终端挤占前导码；而在地震急救时刻，基站直接广播仅占几个比特的 EAB 位图，将配置了 `eab-PerPLMN` 的十万台智能水电气表**100% 静默冻结在终端内部**，把全部 54 根前导码留给高优先级消防传感器与人类急救终端。
- **NB-IoT NPRACH 的远近隔离（CE0 / CE1 / CE2 独立子载波池）**：在 NB-IoT $180\text{ kHz}$（$48$ 个 $3.75\text{ kHz}$ 子载波）上，地下室终端（CE2）发一次前导码要重复 $32\sim 128$ 次（耗时数百毫秒），而路边终端（CE0）只发 $1\sim 2$ 次（约 $5.6\text{ ms}$）。3GPP TS 36.211 将 48 个子载波按 `nprach-NumSubcarriers` 切分为独立的子频带（如 CE0 占 24 个、CE1 占 12 个、CE2 占 12 个）或配置不同的周期偏移，防止重复上百次的慢速深覆盖终端把浅覆盖高速接入通道全部堵死。

---

## 3. 不跳步手算算例：30,000 台电表复电风暴的无控崩盘 vs ACB+EAB 削峰

**现场参数**：某配电台区停电检修后合闸复电，小区内 **$N_{\text{total}} = 30,000$ 台**蜂窝终端在 $T_A = 10\text{ s}$ 内按 3GPP Beta(3,4) 模型苏醒上报状态（其中 $300$ 台为配网故障录波高优告警终端，其余 $29,700$ 台为普通居民电表“来电通知”低优终端）。
**基站 RACH 容量配置**：每 $10\text{ ms}$（每秒 $100$ 个 RAO 时隙）配置 $1$ 个 PRACH 时机，每个时隙可用竞争前导码 $M = 54$ 根（即理论最大吞吐天花板为 $100 \times \frac{54}{e} \approx \mathbf{1,986\text{ 台/秒}}$）。最多允许重传 `preambleTransMax = 10` 次。

1. **工况 A：未配置 EAB/ACB（默认全放行，$p = 1.0$）——2 秒内彻底休克**：
    - 在第 $t = 4.0\text{ s}$ 峰值时刻，仅新苏醒的终端就高达 $6,221\text{ 台/秒}$（每个 $10\text{ ms}$ RAO 涌入 $62.2$ 台新终端），再加上前 $3$ 秒撞车退避积压的约 $4,500\text{ 台/秒}$ 重试流，**单个 RAO 时隙同时开火人数飙至 $n \approx 107$ 台**；
    - 此时初步看似每槽还能过 $107(53/54)^{106} \approx 14.9$ 台，但每槽撞死的那 **$92$ 台**在 $20\text{ ms}$ 退避后立刻卷土重来，使第 $4.5\text{ s}$ 时单槽竞争人数滚雪球突破 **$n = 380$ 台**！
    - 单槽成功人数断崖跌至 $380 \times (53/54)^{379} = \mathbf{0.34\text{ 台}}$（每秒仅接通 $34$ 台！），**连那 $300$ 台关键配网故障录波器也遭池鱼之殃，超过 $96\%$ 连续重传 10 次耗尽失败掉网**！
2. **工况 B：开启 EAB 分级 + 动态 ACB（`p = 0.10`, `T_b = 64 s`）——高优 100% 秒通、全量平滑清零**：
    - **第 $0\sim 10\text{ s}$ 黄金抢险窗**：基站检测到 PRACH 占用率越过 $50\%$ 警戒线，立即置位 SIB14 **EAB** 冻结 $29,700$ 台普通居民电表。空口只剩 $300$ 台高优配网告警终端（峰值每秒仅 $62$ 台，即每 $10\text{ ms}$ RAO 仅 **$n = 0.62$ 台**）：

        $$P_{\text{succ,high-prio}} = \left(1 - \frac{1}{54}\right)^{0.62} \approx \mathbf{98.9\%}\quad (\text{首次直通，含 1 次快重传后 } <35\text{ ms } \mathbf{100\%} \text{ 送达!})$$

    - **第 $10\text{ s}$ 后解除 EAB，切入 ACB 限流消化 $29,700$ 台普通电表**：设 ACB `p = 0.05`、`T_b = 32 s`（平均休眠重试周期 $32\text{ s}$），$29,700$ 台积压电表每秒尝试通过 ACB 阀门的流量被精准削平至 $\approx 1,400\text{ 台/秒}$（单 RAO 仅 $n = 14 < 54$，单次无碰撞率 $(53/54)^{13} = \mathbf{78.5\%}$），大约在 **$22 \sim 35\text{ s}$ 内把近三万台电表井然有序全部消化完毕**，且每台电表平均少发了 $8$ 次无效满功率前导重传！

---

## 4. 真实失效边界与现网运维大坑

1. **SIB 系统广播修改周期（Modification Period）导致的“关闸慢半拍”**：
    纸面论文常假设基站每一帧（$10\text{ ms}$）都能实时调整 ACB 概率 $p$；但在真实 3GPP TS 36.331 / 38.331 规范中，系统信息（SIB）变更受限于寻呼通知与 **BCCH Modification Period（通常为 $640\text{ ms}\sim 2.56\text{ s}$，在 NB-IoT 省电配置下甚至长达 $10.24\sim 40.96\text{ s}$！）**。如果等海啸已经撞上来再去发 Paging 改 SIB2，前 $2.56\text{ s}$ 信道早就堵死了！因此高密度表计小区必须在固件侧内置**上电/复电随机延迟启动窗（Application-layer Random Hold-off，如复电后随机等 $0\sim 120\text{ s}$ 再调 AT 指令入网）**，绝不能把削峰责任全甩给基站广播。
2. **功率攀升（Power Ramping）引发的捕获失衡与边缘雪上加霜**：
    终端每次 RACH 失败重传时，默认会按 `powerRampingStep`（$2\text{ dB}$ 或 $4\text{ dB}$）调高发射功率。在拥塞发生时，并不是因为信号太弱基站没听见，而是因为**多人撞了同一根码**！盲目抬高功率不仅让电池电流翻倍，还会使近端重试节点的到达功率比边缘首传节点高出 $30\text{ dB}$，通过基站相关器旁瓣彻底淹没边缘弱节点。NB-IoT 与 Rel-16 NR 对此规定：若基站广播了拥塞退避指示（BI），终端应区分“覆盖受限”与“碰撞受限”，抑制无效功率猛踩。
3. **空口放行过猛直接冲垮核心网（AMF / UPF 信令风暴）**：
    即便一个配置了多载波的 5G 宏站把空口 RACH 容量扩充到每秒放行 $1,500$ 台设备，一旦全城 $500$ 个基站同时放行，核心网移动性管理网元（MME / AMF）在一秒内就会收到 **$75\text{ 万次}$** NAS Service Request 与密钥鉴权查询，直接打挂鉴权数据库（UDM/AUSF）！空口 RACH 参数调优必须与核心网 **NAS 层 `T3346` 退避定时器**做端到端容量对齐。

## 参考文献

[1] 3GPP, *Study on RAN Improvements for Machine-type Communications*, Technical Report TR 37.868, V11.0.0, Sept. 2011.
[2] A. Laya, L. Alonso, and J. Alonso-Zarate, "Is the random access channel of LTE and LTE-A suitable for M2M communications? A survey of alternatives," *IEEE Communications Surveys & Tutorials*, vol. 16, no. 1, pp. 4–16, 1st Quart. 2014.
[3] M. Hasan, E. Hossain, and D. Niyato, "Random access for machine-to-machine communication in LTE-advanced networks: Issues and approaches," *IEEE Communications Magazine*, vol. 51, no. 6, pp. 86–93, June 2013.
[4] C.-H. Wei, G. Bianchi, and R.-G. Cheng, "Modeling and analysis of random access channels with bursty arrivals in OFDMA wireless networks," *IEEE Transactions on Wireless Communications*, vol. 14, no. 4, pp. 1940–1953, Apr. 2015.
[5] 3GPP, *Evolved Universal Terrestrial Radio Access (E-UTRA); Medium Access Control (MAC) protocol specification*, Technical Specification TS 36.321, V17.2.0, 2022.
[6] 3GPP, *NR; Radio Resource Control (RRC) protocol specification* (Unified Access Control §5.3.14), Technical Specification TS 38.331, V17.5.0, 2023.
