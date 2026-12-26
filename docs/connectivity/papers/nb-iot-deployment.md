---
schema_version: '1.0'
id: nb-iot-deployment
title: NB-IoT 规模部署：从标准到实践
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - cellular-iot-evolution-2g-5g
  - lte-cat-m1-vs-nbiot
tags:
  - NB-IoT
  - LPWAN
  - 规模部署
  - 覆盖增强
  - 智能抄表
  - 运营商
  - 带内部署
---
# NB-IoT 规模部署：从标准到实践

在全国数百万座基站上铺开一张服务上亿只地下管井水表、燃气表与消防烟感的物联网，最大的商业拦路虎从来不是基带算法，而是**没有多余的专属低频段频谱**。$800/900\text{ MHz}$ 黄金穿透频段早已被 2G GSM 与 4G LTE 瓜分殆尽；如果要求运营商为了物联网专门腾出 $5\text{ MHz}$ 频谱并重新爬塔换射频拉远单元（RRU），建网资本开支（CAPEX）将彻底击穿每连接每年仅数元人民币（不到 $1\text{ USD}$）的资费天花板。

3GPP Release 13 为 **NB-IoT** 定下的破局铁律是：**将整个系统的系统带宽死死卡在 $180\text{ kHz}$——恰好等于 4G LTE 的 1 个物理资源块（PRB），且小于 2G GSM 的 1 个 $200\text{ kHz}$ 载频**。凭借这一精巧的尺寸咬合，运营商无需新建铁塔，只需在现网 RRU 上做软件升级，就能像插积木一样以**独立部署（Standalone）、保护带部署（Guard-band）、带内部署（In-band）**三种形态见缝插针开网，并在物理层兑现 **$164\text{ dB}$ 最大耦合损耗（MCL）**。

---

## 1. 三种频谱嵌合模式与带内时频资源格避让机制

### 1.1 Standalone / Guard-band / In-band 射频架构对比

```text
(a) 独立部署 (Standalone)        (b) 保护带部署 (Guard-band)           (c) 带内部署 (In-band)
   重耕 1 个 200 kHz GSM 频点       塞入 10/20 MHz LTE 边缘保护带          直接借用 LTE 业务带内 1 个 PRB
  ┌───┬───────────┬───┐        ┌─────────────────────┬──────┐       ┌─────────┬──────┬─────────┐
  │GSM│  NB-IoT   │GSM│        │  LTE 100 PRBs (18M) │NB-IoT│       │ LTE PRB │NB-IoT│ LTE PRB │
  │200│  180 kHz  │200│        │  有效业务子载波区    │180kHz│       │  0..43  │PRB 44│ 45..99  │
  └───┴───────────┴───┘        └─────────────────────┴──────┘       └─────────┴──────┴─────────┘
  两侧各留 10 kHz 保护间隔         利用 LTE 边缘滚降空闲频谱               必须避让 LTE PDCCH 与 CRS!
  可独占 RRU +43 dBm (20W) 功放    共享 LTE RRU 功放总功率池               靠 +6 dB PSD 抬升从邻近 PRB 借功率
```

三种模式绝非简单的“频点位置不同”，而是直接改变了**基站下行可用发射功率、单个子帧内的可用资源粒子（RE）数量以及 $100\text{ kHz}$ 扫频栅格偏移校正**：

| 部署维度 | 独立部署 (Standalone) | 保护带部署 (Guard-band) | 带内部署 (In-band) |
|---|---|---|---|
| **频谱来源** | 清退 1 个 $200\text{ kHz}$ GSM ARFCN 频点 | $10\text{ MHz}$/$20\text{ MHz}$ LTE 载波两侧边缘保护带 | 现网 LTE 载波内部任意允许栅格对齐的 1 个 PRB |
| **下行单载波典型发射功率** | **$+43.0\text{ dBm}$（$20\text{ W}$）** | $+32.0\sim +35.0\text{ dBm}$（共享 LTE PA 功率池） | $+29.0\sim +35.0\text{ dBm}$（依赖 **$+6\text{ dB}$ PSD Boosting**） |
| **每子帧 ($1\text{ ms}$) 原始 RE 总数** | $12 \times 14 = 168\text{ REs}$ | $12 \times 14 = 168\text{ REs}$ | $12 \times 14 = 168\text{ REs}$ |
| **被宿主 LTE 强占打孔的 RE 数** | **$0\text{ REs}$**（无 LTE 控制与导频） | **$0\text{ REs}$**（处于 LTE 有效 PRB 之外） | **前 $1\sim 3$ 个符号 LTE PDCCH（至多 $36\text{ REs}$）+ LTE CRS（$8\sim 16\text{ REs}$）** |
| **扣除双天线 NRS 导频 ($8\text{ REs}$) 后净荷 RE** | **$160\text{ REs}$/子帧（$100\%$ 满载）** | **$160\text{ REs}$/子帧** | **仅剩 $116\sim 124\text{ REs}$/子帧（容量缩水约 $25\%$！）** |
| **$100\text{ kHz}$ 信道栅格偏移** | $0\text{ kHz}$（精确落于 $100\text{ kHz}$ 整数倍） | 需选边缘频点加 $\pm 2.5\text{ kHz}$ 或 $\pm 7.5\text{ kHz}$ 微调 | **仅特定 PRB 序号可用**（如 $20\text{ MHz}$ 偶/奇 PRB 偏移 $\pm 7.5\text{ kHz}$ / $\pm 2.5\text{ kHz}$） |

### 1.2 带内部署（In-band）的双重物理约束：栅格偏移与双导频打孔

为什么 In-band 模式不能随便挑 LTE 里的任意一个 PRB？
因为 NB-IoT 终端开机盲搜锚点载波（NPSS/NSSS）时，为了把全频段扫频耗时控制在秒级，规定按 **$100\text{ kHz}$ 信道栅格（Channel Raster）** 步进搜索，且接收机仅容忍最大 $\pm 7.5\text{ kHz}$ 的初始中心频偏。而在 $10\text{ MHz}$（50 个 PRB）或 $20\text{ MHz}$（100 个 PRB）偶数年宽度的 LTE 载波中，正中心是直流空子载波（DC Subcarrier），每个 PRB 宽 $180\text{ kHz}$——算下来各 PRB 的中心频率距离 LTE 中心频点为 $\pm (180k + 90 + 7.5)\text{ kHz}$！只有当这一偏移模 $100\text{ kHz}$ 余数恰好为 $\pm 2.5\text{ kHz}$ 或 $\pm 7.5\text{ kHz}$ 时才能作为锚点：例如在 **$20\text{ MHz}$（PRB $0\sim 99$）LTE 载波中，全网 100 个 PRB 里只有索引号为 `{4, 9, 14, 19, 24, 29, 34, 39, 44, 55, 60, 65, 70, 75, 80, 85, 90, 95}` 的 18 个 PRB 合法**！

更严苛的是同子帧正交共存。在 In-band 模式下，正在收发高速数据的 4G 手机并不知道某个 PRB 被划给了 NB-IoT，4G 手机依然会全带宽读取前 $1\sim 3$ 个 OFDM 符号的 `LTE PDCCH` 控制区以及全频带撒布的 `LTE CRS`（小区特定参考信号）。因此，In-band NB-IoT 的 `NPDCCH/NPDSCH` 必须在资源映射时**主动绕开所有 LTE PDCCH 符号和 LTE CRS 粒子**，同时还要插入自己的窄带参考信号 `NRS`：

```text
In-band NB-IoT 单子帧时频资源格 (1 PRB = 12 个 15kHz 子载波 × 14 个 OFDM 符号, 常规 CP)
符号索引 l:  0   1   2 │ 3   4   5   6 │ 7   8   9  10  11  12  13
          ┌───┬───┬───┼───────────────┼───────────────────────────┐
k = 11    │ P │ P │ P │ .   .   N0  N1│ .   .   .   .   .   N0  N1│  P  = 被宿主 LTE PDCCH 强占 (l=0..2)
k = 10    │ P │ P │ P │ .   C2  .   . │ .   .   .   .   .   .   . │  C0/C1/C2/C3 = 宿主 LTE 4端口 CRS (打孔避让!)
k = 9     │ P │ P │ P │ .   .   .   . │ C0  C1  .   .   C0  C1  . │  N0/N1 = NB-IoT 自身双端口参考信号 NRS
k = 8     │ P │ P │ P │ .   .   N1  N0│ .   .   .   .   .   N1  N0│  .  = 真正留给 NPDCCH/NPDSCH 的净荷 RE
  ...     │...│...│...│      ...      │            ...            │  (168 RE 扣去 36 PDCCH + 12~16 CRS + 8 NRS
k = 0     │ P │ P │ P │ C0  C1  .   . │ .   .   .   .   .   .   . │   仅剩 108 ~ 112 个可用数据 RE!)
          └───┴───┴───┴───────────────┴───────────────────────────┘
```

这也是中国电信早期将 $800\text{ MHz}$（Band 5）CDMA 退网频点拿来做 **Standalone 独立部署**、中国移动在 $900\text{ MHz}$（Band 8）优先重耕 GSM 频点做 Standalone 的核心物理动因：独立部署不仅没有 $25\%\sim 35\%$ 的 RE 打孔损耗，更能独享 $20\text{ W}$（$+43\text{ dBm}$）满额下行发射功率。

---

## 2. $164\text{ dB}$ 最大耦合损耗（MCL）完整链路预算不跳步手算

行业文档经常笼统地提一句“NB-IoT 比 GSM 多 $20\text{ dB}$ 覆盖，达到 $164\text{ dB}$ MCL”，却不交代这 $164\text{ dB}$ 在上下行功率极度不对称（基站发射 $+35\sim +43\text{ dBm}$，水表电池终端仅发射 $+23\text{ dBm}$）的情况下究竟是怎么两边同时配平的。

按 3GPP TR 45.820 Section 7.2 标准定义，**耦合损耗（Coupling Loss）严格定义为发射机天线端口到接收机天线端口之间的总路径衰减（已包含两端天线增益/损耗），即 $\text{MCL} = P_{\text{TX}} - S_{\text{RX,min}}$**。室温 $T_0 = 290\text{ K}$ 下热噪声功率谱密度为 $N_0 = 10\log_{10}(k_B T_0 / 1\text{ mW}) = \mathbf{-174.0\text{ dBm/Hz}}$。下面逐项手算上下行链路预算账本：

| 链路预算分项 | 上行 `NPUSCH` ($3.75\text{ kHz}$ 单音) | 下行 `NPDSCH` (Standalone 独立) | 下行 `NPDSCH` (In-band $+6\text{ dB}$ 借功率) | 物理公式与工程依据 |
|---|---|---|---|---|
| **[A] 天线口发射功率 $P_{\text{TX}}$** | **$+23.00\text{ dBm}$** ($200\text{ mW}$) | **$+43.00\text{ dBm}$** ($20\text{ W}$) | **$+35.00\text{ dBm}$** ($3.16\text{ W}$) | In-band: $2\times 40\text{ W}$ $20\text{ MHz}$ RRU 单 PRB $+29\text{ dBm} + 6\text{ dB}$ PSD 抬升 |
| **[B] 接收机有效信号带宽 $B$** | $3,750\text{ Hz}$ | $180,000\text{ Hz}$ | $180,000\text{ Hz}$ | 上行单音带宽仅为下行的 **$1/48$**！ |
| **[C] 带宽对数项 $10\log_{10}(B)$** | $+35.74\text{ dB}\cdot\text{Hz}$ | $+52.55\text{ dB}\cdot\text{Hz}$ | $+52.55\text{ dB}\cdot\text{Hz}$ | 上行靠极窄带直接省下 **$16.81\text{ dB}$** 噪声带宽！ |
| **[D] 接收机噪声系数 $\text{NF}$** | $5.00\text{ dB}$（宏站 RRU） | $7.00\text{ dB}$（低成本终端） | $7.00\text{ dB}$（低成本终端） | 3GPP 基准基站 LNA 优于终端单芯片射频 $2\sim 4\text{ dB}$ |
| **[E] 接收机输入热噪声底 $P_N$** | **$-133.26\text{ dBm}$** | **$-114.45\text{ dBm}$** | **$-114.45\text{ dBm}$** | $P_N = -174.0 + [\text{C}] + [\text{D}]$ |
| **[F] 接收天线分集增益 $G_{\text{div}}$** | $+3.00\text{ dB}$（基站 2Rx MRC） | $0.00\text{ dB}$（终端仅 1Rx） | $0.00\text{ dB}$（终端仅 1Rx） | 基站双极化双通道最大比合并（MRC）补偿上行功率弱势 |
| **[G] 目标 $164\text{ dB}$ 耦合损耗下接收功率** | **$-141.00\text{ dBm}$** | **$-121.00\text{ dBm}$** | **$-129.00\text{ dBm}$** | $P_{\text{RX}} = P_{\text{TX}} - 164.0\text{ dB}$ |
| **[H] 解调前单次输入信噪比 $\text{SNR}_{\text{in}}$** | **$-7.74\text{ dB}$** | **$-6.55\text{ dB}$** | **$-14.55\text{ dB}$** | $\text{SNR}_{\text{in}} = [\text{G}] - [\text{E}]$（全部淹没在热噪声底以下！） |
| **[I] 达标所需重复次数 $N_{\text{rep}}$ (实测含折损)** | $32\sim 64$ 次 ($+12\sim 14\text{ dB}$) | $32\sim 64$ 次 ($+12\sim 14\text{ dB}$) | **$256\sim 512$ 次** ($+19\sim 21\text{ dB}$) | 叠加分集与重复合并后，译码器等效 $\text{SNR}_{\text{eff}} \ge +5\sim +7\text{ dB}$ |
| **[J] 达标边缘有效净物理层速率** | $\sim 320\sim 600\text{ bps}$ | $\sim 650\sim 1100\text{ bps}$ | **$\sim 160\sim 280\text{ bps}$** | 用百倍时间扩张换回地下井盖内最后 $15\sim 20\text{ dB}$ 连通性 |

核对这张账本会立刻发现两个教科书很少点破的硬核工程真相：
1. **上行之所以能以 $0.2\text{ W}$ 发射功率配平下行 $20\text{ W}$（相差 $20\text{ dB}$），靠的正是 `[C]` 行的 $16.81\text{ dB}$ 带宽压缩（$3.75\text{ kHz}$ 对比 $180\text{ kHz}$）加上基站更低的噪声系数（$+2\text{ dB}$）与双天线接收分集（$+3\text{ dB}$）**：$16.81 + 2.0 + 3.0 = \mathbf{21.81\text{ dB}}$，分毫不差地抹平了终端发射功率的 $20\text{ dB}$ 先天劣势！
2. **In-band 带内部署真正的短板在下行而非上行**：In-band 下行单 PRB 即使开启 $+6\text{ dB}$ 功率谱密度抬升（PSD Boosting，代价是必须抽走相邻 4G LTE 业务 PRB 的功放功率额度），发射功率仍比 Standalone 低 $8\sim 11\text{ dB}$，导致解调前 $\text{SNR}_{\text{in}}$ 跌至 $-14.55\text{ dB}$。这就是为什么 3GPP TS 36.213 规定上行 `NPUSCH` 最大重复次数只需到 **$128$ 次**，而下行 `NPDCCH/NPDSCH` 最大重复次数必须开到惊人的 **$2048$ 次**！

---

## 3. 规模现网商用架构与业务错峰容量模型

在全国超 4 亿燃气表、水表与烟感连接中，单基站扇区动辄挂载数千至上万只终端。若应用层架构设计不当，极其脆弱的 $180\text{ kHz}$ 单载波会在瞬间被信令风暴冲垮。

### 3.1 凌晨零点“整点齐射”引发的 NPRACH 碰撞雪崩算例

许多传统表厂的嵌入式工程师习惯在 MCU RTC 里写死 `00:00:00` 整点唤醒上报昨日用水量。假设某老旧居民区单扇区下挂有 $M = 3000$ 只水表，RTC 晶振日累计偏差分布在 $\pm 15\text{ s}$（即全部集中在 $T_w = 30\text{ s}$ 窗口内同时发起随机接入）：
- 设该扇区配置 CE Level 0 的 `NPRACH` 周期为 $P_{\text{rach}} = 160\text{ ms}$，每次分配 $N_{\text{sc}} = 24$ 个正交 $3.75\text{ kHz}$ 随机接入子载波资源；
- 在 $30\text{ s}$ 窗口内，总可用接入槽位数为 $K = \frac{30}{0.16} \times 24 = \mathbf{4500\text{ 个前导码槽}}$；
- 当 $3000$ 只水表首次齐射时，平均负载 $\lambda = 3000 / 4500 = 0.667$，按时隙 Aloha 无碰撞概率 $P_{\text{succ},1} = e^{-\lambda} \approx 51.3\%$，有 **近 $1460$ 只水表在第一步就发生前导码碰撞失败**！
- 更致命的是**正反馈恶化机制**：根据 TS 36.321，接入失败的水表在短暂退避后不仅会重发，连续失败达到 `maxNumPreambleAttemptCE`（常设 3~5 次）后还会**自动升级到 CE Level 1 甚至 CE Level 2**（重复次数翻 $4\sim 32$ 倍），瞬间把锚点载波的 `NPDCCH` 搜索空间彻底堵死，引发长达半小时的雪崩拥塞，所有重传水表单晚多耗电 $20\sim 50\text{ 倍}$！

**工程强制规避准则**：表端固件必须用自身 `IMEI` 或 `IMSI` 的 CRC32 哈希值对业务允许窗口（如 `01:00 ~ 05:00` 共 $14,400\text{ s}$）取模打散唤醒时刻：

$$t_{\text{offset}} = \text{CRC32}(\text{IMEI}) \bmod 14400\text{ s}$$

打散后每秒平均接入请求仅 $3000 / 14400 = \mathbf{0.21\text{ 次/s}}$，`NPRACH` 碰撞率骤降至 **$< 0.15\%$**，一次接入成功率稳定在 $99.8\%$ 以上。

---

## 4. 真实失效边界与现网落地四大深坑

1. **In-band 模式下 4G 晚高峰对 NB-IoT 的“抽血限功”**：
   带内部署开启 $+6\text{ dB}$ PSD Boosting 的物理前提是：**宿主 4G LTE 载波当前有空闲 PRB 未调度，能把富余功放功率借给 NB-IoT PRB**。到了居民区晚上 `20:00~22:00` 刷短视频高峰期，4G PRB 占用率飙升至 $95\%$ 以上，RRU 为防功放总功率削顶失真，调度器被迫削减或取消 NB-IoT 的功率抬升额度，导致原本白天勉强能通的地下井底 CE2 表计在晚高峰集体失联。
2. **极少数 CE2“钉子户”吞噬全小区 $80\%$ 空口时频容量**：
   如 [NB-IoT 覆盖增强重复传输机制分析](nbiot-coverage-enhancement-repetition.md) 所证，1 只处于 $-138\text{ dBm}$ 铁皮箱内的 CE2 终端发一包数据占用的子帧时长顶得上 **数百只** CE0 正常终端。现网运维中常出现“小区里 $3\%$ 的劣质安装点吃光了 $75\%$ 的空口调度周期”。对于长期卡在 CE2 且重传率 $>30\%$ 的点位，将棒状天线引出井盖 $10\text{ cm}$ 换回 $15\text{ dB}$ 物理链路增益，远比压榨重复传输划算。
3. **跨省/跨国静态表计误触移动性重选风暴**：
   装在两省交界处或高层建筑窗口的烟感/表计，往往同时收到两座不同跟踪区（TAC）宏站的相近 RSRP 信号。若未正确配置同频/异频重选迟滞（`Qhyst`）或未开启控制面附着锁定，阴影衰落波动会诱发静态设备在两个 TAC 之间反复发起 **TAU（跟踪区更新）**，一年内抽干原本设计十年的原电池。
4. **“随时远程关阀”的业务幻觉与长休眠死锁**：
   燃气公司常按 4G 智能网关的思维要求“云端点一下关阀，3 秒内燃气表必须动作”。但靠电池撑 10 年的燃气表绝大部分时间处于 **PSM（完全关断接收机，网络不可寻呼）** 或数十分钟周期的 **eDRX** 状态（详见 [NB-IoT 省电模式 PSM 与 eDRX 配置优化](nbiot-power-saving-psm-edrx.md)）。若强行把 eDRX 寻呼周期压到 $20.48\text{ s}$，单节电池不到 14 个月就会耗尽。工程上必须将本地泄漏切断闭环下放到表端传感器 MCU 本地硬件直断，云端远程关阀明确签署“随下次周期唤醒或 eDRX 窗口生效”的异步 SLA。

## 参考文献

[1] Y.-P. E. Wang et al., "A Primer on 3GPP Narrowband Internet of Things," *IEEE Communications Magazine*, vol. 55, no. 3, pp. 117–123, Mar. 2017.
[2] 3GPP, "Cellular System Support for Ultra-Low Complexity and Low Throughput Internet of Things (CIoT)," Technical Report TR 45.820, V13.1.0, Nov. 2015.
[3] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); Physical channels and modulation," Technical Specification TS 36.211, V17.4.0, 2023.
[4] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); Physical layer procedures," Technical Specification TS 36.213, V17.5.0, 2023.
[5] M. Chen, Y. Miao, Y. Hao, and K. Hwang, "Narrow Band Internet of Things," *IEEE Access*, vol. 5, pp. 20557–20577, 2017.
[6] C. B. Mwakwata, H. Malik, M. Mahtab Alam, Y. Le Moullec, S. Parand, and S. Mumtaz, "Narrowband Internet of Things (NB-IoT): From Physical (PHY) and Media Access Control (MAC) Layers Perspectives," *Sensors*, vol. 19, no. 11, art. no. 2613, June 2019.
[7] J. Xu, J. Yao, L. Wang, Z. Ming, K. Wu, and L. Chen, "Narrowband Internet of Things: Evolutions, Technologies, and Open Issues," *IEEE Internet of Things Journal*, vol. 5, no. 3, pp. 1449–1462, June 2018.
