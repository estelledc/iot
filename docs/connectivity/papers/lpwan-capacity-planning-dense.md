---
schema_version: '1.0'
id: lpwan-capacity-planning-dense
title: LPWAN密集部署容量规划与干扰分析
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - lpwan-comparison
  - low-power-wide-area-network-survey
  - lpwan-mac-layer-comparison
tags:
  - LPWAN
  - 容量规划
  - ALOHA
  - ADR
  - 占空比
  - NB-IoT
  - 网关密度
---
# LPWAN密集部署容量规划与干扰分析

在实验室做完 20 台样机的外场打点路测后，项目组最容易掉进的一个致命盲区是**把“覆盖达标（Coverage-limited）”误当成“容量达标（Capacity-limited）”**：路测证明一座高塔基站或楼顶网关的信号能覆盖半径 $3\text{ km}$（面积 $28.3\,\text{km}^2$），于是规划师直接按 $28.3\,\text{km}^2$ 一个站点采购网关。等到智慧城区的 50,000 只水表、燃气表、停车地磁和垃圾桶传感器陆续装完过半时，怪事发生了——设备明明信号格数（RSSI）满格，分组到达率（PDR）却在早高峰断崖式跌破 $60\%$，电池重传电流飙升两倍。

高密度城域 LPWAN 的容量绝不是按设备总数线性拍出来的，而是严格受制于**空口时频正交资源池体积**与**媒体接入控制（MAC）碰撞损耗函数**。把 **LoRaWAN（多信道准正交离散 ALOHA）**、**Sigfox（二维连续时频超窄带 3 次重发 ALOHA）** 与 **3GPP NB-IoT（$180\text{ kHz}$ 资源单元正交调度 + 深覆盖重传吞噬）** 三套截然不同的容量闭合数学方程放进同一个智慧城市业务剖面下逐项对算，才能算出真正不翻车的站点密度下界。

---

## 1. 三大 LPWAN 容量机制的精确数学模型

在做城域网容量规划前，必须先统一容量验收契约：容量 $N_{\max}$ 不是连接表里能躺多少个死设备，而是**在忙时峰值小时（Busy-Hour）流量到达率 $\lambda_{\text{BH}}$ 下，全网第 95 百分位（边缘弱覆盖层）终端的单次业务分组到达率满足 $\text{PDR} \ge P_{\text{target}}$（如 $90\%$ 或 $99\%$）时所能承载的最大活跃终端数**。

```text
1) LoRaWAN (离散信道 c × 扩频因子 SF 网格上的纯 ALOHA):
   频率 ▲  Ch 1..8 (125 kHz) ──► 仅 8 条离散车道；同车道同 SF 碰撞窗 = 2*ToA；异网同频负载直接指数相乘恶化！

2) Sigfox UNB (192 kHz 连续频带内随机挑频点 f ∈ [0, B_sys]，单包 100 Hz 盲发 3 次):
   频率 ▲  [─f1─]        [─f2─]           [─f3─]  ──► 任何落入 [f_k - B_sig, f_k + B_sig] (200 Hz 碰撞带) 且
        └────────────────────────────────────► 时间   时间重叠 2*T_sub 的邻居都会撞毁该副本；3 副本只要活 1 个即成！

3) 3GPP NB-IoT (180 kHz 授权单载波，基站 NPDCCH 统一排班分配 NPUSCH 资源单元 RU):
   频率 ▲  12 个 15 kHz (或 48 个 3.75 kHz) 正交音 ──► 数据段 0 碰撞！但地下室节点触发 N_rep = 64~128 次重传时，
        └─[NPRACH 抢前导]─[═══ NPUSCH 无碰撞排班数据块 (重传大户一口吞掉 64 倍时隙！) ═══]─► 时间
```

### 1.1 模型一：多网共存下的 LoRaWAN 离散信道-SF 碰撞容量方程

设目标区域内我方专网拥有 $N_{\text{ch}}$ 个 $125\text{ kHz}$ 上行信道，在第 $m \in \{7,\dots,12\}$ 号扩频因子层上挂有我方节点 $N_{\text{own},m}$ 台（忙时单台发包率 $\lambda_{\text{BH}}$，帧空口时间 $T_m$）；同时由于处于免许可 ISM 频段，**同一城区的其他企业私网或公网（外部不可控同频背景网）**也在相同频段与 SF 上贡献了外部背景到达率 $\Lambda_{\text{ext},m}$（单位：包/秒）。

由于纯 ALOHA 泊松合流的可加性，我方单帧在单台网关上的无碰撞存活率等于**自身不自撞概率**与**不被外网撞毁概率**的乘积：

$$\text{PDR}_{\text{LoRa},m} = \exp\!\left(-2 \cdot \frac{N_{\text{own},m} \lambda_{\text{BH}} + \Lambda_{\text{ext},m}}{N_{\text{ch}}} \cdot T_m\right) = \underbrace{\exp(-2 G_{\text{own},m})}_{\text{本网自碰撞衰减}} \cdot \underbrace{\exp(-2 G_{\text{ext},m})}_{\text{异网背景干扰硬折扣！}}$$

看清等式右边第二项的杀伤力：如果隔壁智慧水务公司已经在同一频段铺了一张高负载 `SF12` 网络吃掉了 $G_{\text{ext},12} = 0.04$ 的信道负载（使空口背景碰撞底损已经吃掉 $1 - e^{-0.08} = 7.7\%$），那么我方新网要保住总 $\text{PDR} \ge 90\%$（总允许负载 $G_{\text{tot}} \le 0.0527$），留给我方自己的净可用容量配额就只剩 $0.0527 - 0.04 = \mathbf{0.0127}$——**直接被邻居砍掉了 $76\%$ 的网关容量**！这正是免许可频段必须先扫频测底噪与信道占用率再谈容量规划的数学根源。

### 1.2 模型二：Sigfox 二维连续时频 ALOHA 与 3 副本分集容量方程

不少人直觉以为：“Sigfox 运营总带宽 $B_{\text{sys}} = 192\text{ kHz}$，单个信号带宽 $B_{\text{sig}} = 100\text{ Hz}$，相当于有 $192000 / 100 = 1920$ 个正交频点，容量肯定无敌！”——**算错了两处关键物理系数**（拉低了整整 4 倍）：
1. **无栅格连续选频的双倍频域脆弱窗（$2 B_{\text{sig}}$）**：终端并非对齐在离散 $100\text{ Hz}$ 正交子载波格上（廉价晶振做不到几赫兹绝对对齐），而是在连续频谱轴上随机选中心频率 $f_0$！只要另一台设备的随机中心频率落在 $[f_0 - B_{\text{sig}},\, f_0 + B_{\text{sig}}]$（宽度为 **$2 B_{\text{sig}} = 200\text{ Hz}$**，若计入收发滤波器滚降保护甚至达 $250\sim 300\text{ Hz}$）内，频谱就会重叠互扰！
2. **时域双倍脆弱窗（$2 T_{\text{sub}}$）叠加 3 次重发总负载膨胀 3 倍**：一帧 12 字节满载 Sigfox 报文单次发射时长高达 $T_{\text{sub}} \approx \mathbf{2.0\text{ s}}$，且每条业务消息强制在 3 个不同随机频点连发 **$R = 3$ 次**！设基站覆盖内总业务消息到达率为 $\Lambda_{\text{msg}}$（消息/秒），则空口物理子帧总到达率为 $3 \Lambda_{\text{msg}}$。

在时频二维泊松平面上，**单个子帧副本**在“时间窗 $2 T_{\text{sub}}$ × 频率窗 $2 B_{\text{sig}}$”矩形碰撞盒内不撞上任何其他子帧的概率 $p_{1}$，以及**连发 3 次至少有 1 次成功解调**的最终业务送达率 $\text{PDR}_{\text{Sigfox}}$ 为：

$$p_1 = \exp\!\left( - (3 \Lambda_{\text{msg}}) \cdot (2 T_{\text{sub}}) \cdot \left(\frac{2 B_{\text{sig}}}{B_{\text{sys}}}\right) \right) = \exp\!\left( -\frac{12\, \Lambda_{\text{msg}}\, T_{\text{sub}}\, B_{\text{sig}}}{B_{\text{sys}}} \right)$$

$$\text{PDR}_{\text{Sigfox}} = 1 - (1 - p_1)^3$$

看一眼这个漂亮的闭合式有多好算：若要求 $\text{PDR}_{\text{Sigfox}} \ge 90\%$，则要求 $(1 - p_1)^3 \le 0.10 \implies 1 - p_1 \le 0.4642 \implies p_1 \ge \mathbf{0.5358}$（看！因为有 3 次独立频分副本兜底，单次副本碰撞丢包率高达 **$46.4\%$** 时，整体业务送达率依然能稳守 **$90\%$**！）。代入 $B_{\text{sys}} = 192{,}000\text{ Hz}$，$B_{\text{sig}} = 100\text{ Hz}$（有效碰撞窗按实测滤波器滚降取 $2 B_{\text{eff}} = 250\text{ Hz}$），$T_{\text{sub}} = 2.0\text{ s}$：

$$-\ln(0.5358) = 0.6240 = 3 \Lambda_{\text{msg,max}} \times (2 \times 2.0) \times \frac{250}{192{,}000} \implies \Lambda_{\text{msg,max}} \approx \mathbf{39.9\text{ 条业务消息/秒}}$$

即**单座无扇区全向 Sigfox 基站在 $90\%$ 送达率下每小时最高可吞吐约 $39.9 \times 3600 \approx \mathbf{143{,}600\text{ 条短消息/小时}}$**——在单包仅 $12\text{ B}$ 超小报文前提下，频域海量微通道确实赋予了 UNB 远超单台 8 通道 LoRa 网关的上行并发上限，但代价是彻底牺牲了单包字节体积与下行带宽。

### 1.3 模型三：3GPP NB-IoT 单载波（$180\text{ kHz}$）资源单元（RU）账本与深覆盖重传塌缩

NB-IoT 在单个 $180\text{ kHz}$ PRB 载波上采用基站集中调度（仅开头的 `NPRACH` 随机接入前导存在极短暂竞争，后续 `NPUSCH` 业务数据段由基站 `NPDCCH` 精确分派时频格，**数据段零碰撞**！）。
- 在 $15\text{ kHz}$ 子载波间隔下，上行单载波共有 **12 个正交子载波音（Tones）**，每秒总时频容积为 $12\text{ Tones} \times 1000\text{ ms} = 12{,}000\text{ Tone}\cdot\text{ms/s}$。
- 扣除周期性预留给 `NPRACH` 随机接入前导窗及收发切换间隙（约占 $20\%$ 上行开销）后，净留给 `NPUSCH` 数据传输的容量约为 **$9600\text{ Tone}\cdot\text{ms/s}$**。
- 3GPP 定义的最小调度颗粒是 **资源单元（Resource Unit, RU）**：例如单音（1-Tone, $15\text{ kHz}$）连续发 $8\text{ ms}$ 为 $1\text{ RU}$（占 $8\text{ Tone}\cdot\text{ms}$），12 音并发 $1\text{ ms}$ 亦为 $1\text{ RU}$（占 $12\text{ Tone}\cdot\text{ms}$）。发送一帧含 CoAP/UDP/IP 头约 $50\sim 85\text{ B}$ 的完整上行小包，在良好覆盖（**CE Level 0，重传次数 $N_{\text{rep}} = 1$**）下大约只需消耗 **$2\sim 4\text{ 个 RU}$（约 $24\sim 32\text{ Tone}\cdot\text{ms}$）**。
- **致命转折——深覆盖重传吞噬定律**：当水表被装进深层地下室触发 **CE Level 2（例如需要重传 $N_{\text{rep}} = 64$ 次才能攒够解调信噪比）** 时，同一帧 50 字节报文在空口霸占的物理资源瞬间膨胀 **$64\text{ 倍}$**（一口吃掉 $64 \times 32 = \mathbf{2048\text{ Tone}\cdot\text{ms}}$，外加下行 `NPDCCH` 调度信令也必须跟着重复数十次！）！

---

## 2. 不跳步手算算例：$25\,\text{km}^2$ 智慧城区 60,000 台混合终端容量与站点规划对决

现在我们接手一个真实的区县级智慧城市网规任务：
- **地理面积与终端总量**：建成区面积 $A = 25\,\text{km}^2$，共铺设 **$N_{\text{tot}} = 60{,}000$ 台** 终端（含 40,000 只地下管网/户内智能水气表，每 4 小时上报 1 次；20,000 只路侧智慧停车位地磁，忙时每 20 分钟上报 1 次状态变更）；
- **忙时峰值聚合流量（Busy-Hour Offered Load）**：
  - 水气表虽然日均每小时仅 $0.25$ 包，但在早间用水高峰与夜间定时抄读窗口存在 **忙时集中系数 $\kappa = 2.0$**，即忙时贡献 $40{,}000 \times 0.25 \times 2.0 = 20{,}000\text{ 包/小时}$；
  - 路侧停车地磁在早高峰 08:00–09:00 平均每台触发 $3$ 包/小时，贡献 $20{,}000 \times 3 = 60{,}000\text{ 包/小时}$；
  - **全区忙时总上行报文洪峰**：$\Lambda_{\text{city, BH}} = 20{,}000 + 60{,}000 = \mathbf{80{,}000\text{ 包/小时}} = \mathbf{22.22\text{ 包/秒}}$！
- **深度覆盖残酷现实**：全区 $30\%$ 的流量来自地下井盖/楼道深处（对应 LoRa `SF11/SF12` 或 NB-IoT `CE Level 2, N_rep = 32`），$40\%$ 来自中等遮挡（LoRa `SF9/SF10` 或 NB-IoT `CE Level 1, N_rep = 8`），仅 $30\%$ 来自良好视距（LoRa `SF7/SF8` 或 NB-IoT `CE Level 0, N_rep = 1`）。合同要求忙时全网 **$\text{PDR} \ge 92\%$**。

### 2.1 若全部采用自建 8 通道 LoRaWAN 专网，最少要建多少座网关？

1. **先算当前覆盖深度下的全网加权平均空口时长 $\overline{\text{ToA}}$**（设每包 `PL = 24 B`，查公式：`SF7/8` 均值 $0.09\text{ s}$，`SF9/10` 均值 $0.31\text{ s}$，`SF11/12` 均值 $1.15\text{ s}$）：
   - 如果只按“信号刚能通”的稀疏网关覆盖（$30\%$ 流量卡在 `SF11/12`）：

$$\overline{\text{ToA}}_{\text{sparse}} = 0.30 \times 0.09 + 0.40 \times 0.31 + 0.30 \times 1.15 = 0.027 + 0.124 + 0.345 = \mathbf{0.496\text{ s/包}}$$

   - 全城每秒产生的总射频空口时间需求高达：$22.22\text{ 包/s} \times 0.496\text{ s/包} = \mathbf{11.02\text{ Erlang（爱尔兰）}}$！
2. **计入 $\text{PDR} \ge 92\%$ 门限与外部免许可干扰安全裕度**：
   - 目标 $\text{PDR} = 92\% \implies 2 G_{\text{tot}} \le -\ln(0.92) = 0.08338 \implies G_{\text{tot}} \le \mathbf{0.0417}$；
   - 预留 $25\%$ 容量抵御城区外部同频野设备背景干扰，我方可用净单信道负载上限 $G_{\text{own}} = 0.0417 \times 0.75 = \mathbf{0.0313}$；
   - 单座 8 通道网关（保守计入多 SF 准正交有效复用因子 $K_{\text{SF}} = 2.0$，因高 SF 占比偏大限制了均衡度）所能消化的最大净爱尔兰流量为：$8 \times 2.0 \times 0.0313 = \mathbf{0.501\text{ Erlang/网关}}$！
   - 若维持稀疏高 SF 分布，光靠堆容量就需要 $\lceil 11.02 / 0.501 \rceil = \mathbf{22\text{ 座网关}}$；而更重要的是：**一旦在 $25\,\text{km}^2$ 城区内均匀铺开 $20\sim 24$ 座楼顶网关（平均单站服务面积压小至 $1.1\,\text{km}^2$，站间距缩至 $\sim 1.15\text{ km}$！）**，ADR 会自动把原本 $30\%$ 的 `SF11/12` 比例大幅压缩至 $5\%$ 以内，使全网平均 $\overline{\text{ToA}}$ 反过来从 $0.496\text{ s}$ 骤降至 **$0.18\text{ s}$**，同时每点具备双站空间宏分集，使 **22～25 座室外 8 通道网关**在覆盖与忙时容量双维度同时获得 $>96\%$ 的宽裕送达率！
   - 反观如果前期轻信“一座网关管 $3\text{ km}$ 半径、$25\,\text{km}^2$ 只建 **2 座网关**”，忙时负载将超载 **11 倍**，早高峰丢包率直接超过 $80\%$！

### 2.2 若全部接入运营商现网 NB-IoT（每座宏基站 3 个扇区，每扇区仅开 1 个 $180\text{ kHz}$ 单载波），会堵死吗？

1. **核算包含深覆盖重传后的单包平均资源消耗**：
   - 设单帧基础开销为 $30\text{ Tone}\cdot\text{ms}$；
   - 按 $30\%$ `CE0` ($1\times$)、$40\%$ `CE1` ($8\times$)、$30\%$ `CE2` ($32\times$) 加权计算**真实单包平均等效重传倍数 $\overline{N_{\text{rep}}}$**：

$$\overline{N_{\text{rep}}} = 0.30 \times 1 + 0.40 \times 8 + 0.30 \times 32 = 0.3 + 3.2 + 9.6 = \mathbf{13.1\text{ 倍}}$$

   （注意看：虽然只有 $30\%$ 的表在深井 `CE2`，它们却拉高了全网平均资源消耗 **$13.1$ 倍**！）
   - 每包平均消耗上行时频资源：$13.1 \times 30 = \mathbf{393\text{ Tone}\cdot\text{ms/包}}$。
2. **核算单扇区单载波每秒可处理包数与全区所需基站数**：
   - 单个 $180\text{ kHz}$ NB-IoT 扇区载波每秒净可用上行资源为 $9600\text{ Tone}\cdot\text{ms/s}$，按 $70\%$ 调度安全水位运行（防突发排队抖动），单扇区最大稳态吞吐为：

$$C_{\text{sector, NB}} = \frac{9600 \times 0.70}{393} \approx \mathbf{17.1\text{ 包/秒}} \ (\text{每小时 } 61{,}560\text{ 包})$$

   - 一座标准三扇区（3-Sector）运营商铁塔宏基站即可提供 $3 \times 17.1 = \mathbf{51.3\text{ 包/秒}}$（**每小时 18.4 万包**！）的无碰撞吞吐能力——光是 **1 座** 三扇区宏基站的容量就已经超过了整个 $25\,\text{km}^2$ 城区 60,000 台设备的早高峰洪峰（$22.22\text{ 包/秒}$）！而在真实 $25\,\text{km}^2$ 城区里，运营商现网通常已经密集矗立着 **25～40 座** 宏基站（75～120 个扇区）。
   - 这一组定量对照揭示了城域网规划的核心规律：**在免许可 LoRaWAN 城域网中，往往是“ALOHA 碰撞容量与压低高 SF 需求”倒逼加密网关站址；而在授权频谱 NB-IoT 网络中，正交调度使稳态容量极其充沛，决定站点密度的几乎纯粹是地下室 $164\text{ dB}$ 穿透覆盖以及停电恢复瞬间的 `NPRACH` 接入风暴**。

---

## 3. 真实失效边界与高密度混合组网策略

1. **停电恢复/整点上报瞬间的 `NPRACH` 与 ALOHA 脉冲崩溃**：
   上面的稳态计算假设 $80{,}000\text{ 包/小时}$ 在 3600 秒内随机均匀散开（$22.2\text{ 包/秒}$）。即便是在数据段零碰撞的 NB-IoT 中，设备发数据前也必须先在只有 **12～48 个子载波前导码（Subcarrier Preambles）** 的 `NPRACH` 随机接入窗里用 Slotted-ALOHA 抢票！一旦某个拥有 5000 台市电/备电终端的小区遭遇拉闸停电又在某一秒同时来电，5000 台模组在同一秒抢 48 个 `NPRACH` 前导码，接入碰撞率瞬间逼近 $100\%$。**所有密集部署终端固件必须硬编码上电/重连随机退避窗（$0 \sim 300\text{ s}$ 均匀抖动）**。
2. **热区非均匀聚簇效应（Hotspot Clustering）击穿“全市平均密度”假设**：
   不要拿总设备数除以城市总面积算“平均每平方公里 2400 台很安全”！在大型商业综合体、立体停车场或集装箱码头，**单栋建筑 $0.05\,\text{km}^2$ 内可能垂直叠放 4000 只表计与传感标签（局部密度高达 $80{,}000\text{ 台/km}^2$，是城市均值的 33 倍！）**。对于这类超高密室内垂直热区，必须在楼内电梯井/弱电间专门布设微功率室内皮网关（Indoor Pico-Gateway），通过楼板天然隔离将楼内终端全部就近吸纳进 `SF7 @ +2 dBm` 极低功率微蜂窝，绝不让它们用满功率 `SF12` 穿透外墙去污染室外宏网关频谱。
3. **听前先说（LBT / CSMA）在长距离 LPWAN 中的“隐藏节点失灵”**：
   在日本 `AS923` 或韩国 `KR920` 等法规强制启用 **LBT（Listen-Before-Talk，发包前先侦听信道 $-80\text{ dBm}$ 能量门限 $5\text{ ms}$）** 的地区，工程师常误以为有了 LBT 就不会撞包了。实际上，在半径 $2\text{ km}$ 的星型网关两侧，城东地下室的水表 A 与城西地下室的水表 B 相距 $3.5\text{ km}$ 且隔着几十栋大楼（彼此之间路径损耗 $> 180\text{ dB}$），**A 发射时 B 的接收机里连 $-150\text{ dBm}$ 都听不到（100% 判定信道空闲直接开火！）**，结果两股电磁波在架设于高空楼顶的网关天线处正面相撞——在广域星型拓扑中，几乎所有边缘节点互为**隐藏节点（Hidden Terminals）**，LBT 只能防同楼层邻居互撞，绝不能替代多网关分集与 ADR 容量规划。

## 参考文献

[1] O. Georgiou and U. Raza, "Low Power Wide Area Network Analysis: Can LoRa Scale?" *IEEE Wireless Communications Letters*, vol. 6, no. 2, pp. 162–165, Apr. 2017.
[2] F. Adelantado, X. Vilajosana, P. Tuset-Peiro, B. Martinez, J. Melia-Segui, and T. Watteyne, "Understanding the Limits of LoRaWAN," *IEEE Communications Magazine*, vol. 55, no. 9, pp. 34–40, Sept. 2017.
[3] K. Mikhaylov, J. Petaejaejaervi, and T. Haenninen, "Analysis of Capacity and Scalability of the LoRa Low Power Wide Area Network Technology," in *Proc. 22nd European Wireless Conference (EW)*, Oulu, Finland, May 2016, pp. 1–6.
[4] A. Lavric, A. I. Petrariu, and V. Popa, "Long Range Sigfox Communication Protocol Scalability Analysis Under Large-Scale, High-Density Conditions," *IEEE Access*, vol. 7, pp. 35816–35825, 2019.
[5] 3GPP, "Cellular System Support for Ultra-Low Complexity and Low Throughput Internet of Things (CIoT)," Technical Report TR 45.820, V13.1.0 (Annex E: Capacity Evaluation Methodology, 52,547 devices/sector benchmark), Nov. 2015.
[6] B. Vejlgaard, M. Lauridsen, H. Nguyen, I. Z. Kovacs, P. Mogensen, and M. Sorensen, "Coverage and Capacity Analysis of Sigfox, LoRa, GPRS, and NB-IoT," in *Proc. IEEE 85th Vehicular Technology Conference (VTC Spring)*, Sydney, NSW, Australia, June 2017, pp. 1–5.
