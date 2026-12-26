---
schema_version: '1.0'
id: lorawan-scalability
title: LoRaWAN网络可扩展性：从单网关到大规模部署
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - lora-spread-factor-optimization
  - lorawan-adr-algorithm-analysis
tags:
  - LoRaWAN
  - 可扩展性
  - ALOHA
  - 碰撞
  - ADR
  - 网关密度
  - 容量规划
---
# LoRaWAN网络可扩展性：从单网关到大规模部署

商业宣传手册里经常印着一句极具迷惑性的口号：“单台 LoRaWAN 网关可接入 10,000 至 50,000 台终端”。而当市政工程团队真把 3000 只每隔 15 分钟上报一次的井盖与路灯传感器挂到同一座楼顶网关下时，后台统计的分组到达率（Packet Delivery Ratio, PDR）往往已经跌破 $55\%$，甚至一旦打开确认重传（Confirmed Uplink）就会在半小时内引发全网丢包率突破 $90\%$ 的信道雪崩。

原因在于，LoRaWAN Class A 为了把电池终端的休眠协议开销压到极致，在 MAC 层彻底放弃了载波侦听（CSMA/CA）与基站集中时隙调度，采用的是最原始的**无协调纯 ALOHA（Pure ALOHA）随机盲发**。早在 2016 年，Bor 等人（ACM MSWiM 2016）和 Georgiou & Raza（IEEE WCL 2017）就通过随机几何与实测揭示了 LoRaWAN 规模化的真实物理边界：单网关究竟能撑起 120 台还是 30,000 台终端，完全取决于**纯 ALOHA $2 T_{\text{pkt}}$ 脆弱碰撞窗**、**同扩频因子 $+6\text{ dB}$ 捕获效应（Capture Effect）**、**跨扩频因子非完全正交泄露**以及**多网关空间宏分集（Macro-Diversity）**四股力量的定量博弈。

---

## 1. 物理与 MAC 碰撞数学模型：从朴素纯 ALOHA 到随机几何捕获边界

### 1.1 朴素纯 ALOHA 脆弱窗口与 $18.4\%$ 吞吐死墙

设在某单一频率信道、单一扩频因子 $SF_m$（$m \in \{7,\dots,12\}$）组成的虚拟子信道上，共有 $N_m$ 台同构终端各自独立按平均时间间隔 $T_{\text{period}}$ 随机唤醒发包，单帧物理层完整空口时间为 $T_{\text{pkt}}(SF_m)$。合流到达过程逼近速率为 $\lambda_m = \frac{N_m}{T_{\text{period}}}$（单位：包/秒）的泊松过程，该虚拟子信道的**归一化到达负载 $G_m$** 定义为：

$$G_m = \lambda_m \cdot T_{\text{pkt}}(SF_m) = \frac{N_m \cdot T_{\text{pkt}}(SF_m)}{T_{\text{period}}}$$

```text
目标参考帧 i (时长 T_pkt):                 [═════════ Frame i (T_pkt) ═════════]
会撞毁 Frame i 的前序干扰帧:  [═════ Interferer A ═════]
会撞毁 Frame i 的后序干扰帧:                                         [═════ Interferer B ═════]
                              |<─────────────── 脆弱碰撞窗口长度 = 2 * T_pkt ───────────────>|
                              t0 - T_pkt                t0                     t0 + T_pkt
```

如上图所示，在最悲观的**“零捕获效应假设（只要两个同频同 SF 包在时间上有哪怕 $1\text{ ms}$ 重叠就双双损毁）”**下，参考帧 $i$ 安全送达的充要条件是在长达 **$2 T_{\text{pkt}}$** 的脆弱时间窗内没有任何其他节点发包。由泊松分布零事件概率直接导出无碰撞送达率 $\text{PDR}_{\text{naive}}$ 与有效信道归一化吞吐量 $S_m$：

$$\text{PDR}_{\text{naive}}(G_m) = \exp(-2 G_m), \qquad S_m = G_m \cdot \exp(-2 G_m)$$

对 $S_m$ 求导令 $\frac{dS_m}{dG_m} = (1 - 2G_m)e^{-2G_m} = 0$，即得著名的纯 ALOHA 理论吞吐天花板：**当 $G_m = 0.5$ 时，信道最大有效利用率仅为 $S_{\max} = \frac{1}{2e} \approx \mathbf{18.39\%}$**！更要命的是，在 $G_m = 0.5$ 这个吞吐极值点上，单包送达率其实已经惨跌至 $e^{-1} = \mathbf{36.8\%}$（高达 $63.2\%$ 的报文都在空口相撞灰飞烟灭！）。如果工业业务要求单次无重传 **$\text{PDR} \ge 90\%$**，就必须把子信道负载死死压在 $G_m \le -\frac{1}{2}\ln(0.90) = \mathbf{0.05268}$（即**信道真实时间占用率连 $5.3\%$ 都不能超过**）！

### 1.2 真实射频解调真相：同 SF 捕获效应（$\ge +6\text{ dB}$）与跨 SF 非完全正交矩阵

朴素 ALOHA 模型漏掉了两个相反方向的物理层电磁真相（Georgiou & Raza, 2017; Croce et al., 2018）：

1. **利好修正——同 SF 强信号捕获效应（Co-SF Capture Effect）**：
   当两帧同频同 SF 的啁啾信号在网关重叠时，它们并**不一定同归于尽**！Semtech 实测与恒包络 CSS 解调理论表明：只要目标帧的接收功率比同时重叠的同 SF 干扰帧高出约 **$\gamma_{\text{cap}} = +6\text{ dB}$（功率线性比 $4:1$，且前导码未被晚到的更强帧截胡锁相）**，De-chirp FFT 后目标频点桶的峰值依然能清晰压过干扰峰完成无误码解调！在服从瑞利衰落与空间均匀分布的小区中，近端强信号在碰撞时有可观概率靠 $+6\text{ dB}$ 功率优势“踩着远端弱信号存活”，将单信道极限峰值吞吐从 $18.4\%$ 温和抬升至约 **$24\%\sim 31\%$**——但注意其残酷的副作用：**牺牲品几乎全是处于小区边缘的远端弱信号节点（边缘不公平性）**！

2. **利空修正——跨 SF 准正交击穿（Imperfect Inter-SF Orthogonality）**：
   教材上常把 `SF7`～`SF12` 画成 6 条互不干扰的平行车道，但不同扫频斜率的啁啾信号在同一 $125\text{ kHz}$ 频带内做互相关时，干扰能量只是被均匀摊薄到了 $2^{SF}$ 个 FFT 频点桶上，**绝非数学严格正交（内积不为零）**！Croce 等人（2018）通过解析与硬件实测给出了 **跨 SF 临界信干比矩阵 $\mathbf{\Gamma} = [\gamma_{i,j}]$（单位：$\text{dB}$，当目标 $SF_i$ 的功率减去干扰 $SF_j$ 的功率低于下表门限时，目标帧照样被跨 SF 撞毁）**：

| 目标信号 \ 干扰信号 | `SF7` 干扰 | `SF8` 干扰 | `SF9` 干扰 | `SF10` 干扰 | `SF11` 干扰 | `SF12` 干扰 |
|---|---|---|---|---|---|---|
| **目标 `SF7`** | **$+6.0$** | $-16.0$ | $-18.0$ | $-19.0$ | $-19.0$ | $-20.0$ |
| **目标 `SF8`** | $-24.0$ | **$+6.0$** | $-20.0$ | $-22.0$ | $-22.0$ | $-22.0$ |
| **目标 `SF9`** | $-27.0$ | $-27.0$ | **$+6.0$** | $-23.0$ | $-25.0$ | $-25.0$ |
| **目标 `SF10`** | $-30.0$ | $-30.0$ | $-30.0$ | **$+6.0$** | $-26.0$ | $-28.0$ |
| **目标 `SF11`** | $-33.0$ | $-33.0$ | $-33.0$ | $-33.0$ | **$+6.0$** | $-29.0$ |
| **目标 `SF12`** | $-36.0$ | $-36.0$ | $-36.0$ | $-36.0$ | $-36.0$ | **$+6.0$** |

仔细审视这张矩阵的对角线与左下/右上三角：
- 对角线清一色为 **$+6.0\text{ dB}$**（同 SF 碰撞必须比对手强 $6\text{ dB}$ 才能活）；
- 右上角 `目标 SF7` 遭遇 `干扰 SF8` 时门限仅为 **$-16.0\text{ dB}$**！在半径 $2\text{ km}$ 的小区里，近处 $50\text{ m}$ 终端（接收电平 $-55\text{ dBm}$）与远处 $1.8\text{ km}$ 终端（接收电平 $-125\text{ dBm}$）的天然路径损耗差距高达 **$70\text{ dB} \gg 16\sim 36\text{ dB}$**！如果不靠 ADR 把近处节点的发射功率同步压低，近处一台满功率节点的跨 SF 泄漏足以把远处正在解调的不同 SF 弱信号直接击穿（Mahmood et al., IEEE TII 2019 证明在高密度单网关下，跨 SF 干扰会吃掉理想正交假设容量的 $15\%\sim 30\%$）。

---

## 2. 扩频因子分配陷阱与“等空口时间均衡（EXPLoRa-AT）”优化

为什么在开启了距离自适应 ADR 的单网关网络里，明明属于 `SF12` 的边缘设备只占全网总台数的 $10\%$，却最先发生严重的拥塞崩溃？

### 2.1 不跳步手算算例：按面积均匀分布 vs 等空口时间分配（EXPLoRa-AT）容量对比

设某单座 8 通道（$N_{\text{ch}} = 8$）`EU868` 网关覆盖一片圆形城区，共部署 **$N_{\text{total}} = 4000$ 台** 传感器，每台每 **15 分钟（$T_{\text{period}} = 900\text{ s}$）** 发送一帧 `PL = 20 B` 无确认上行报文。要求各扩频因子分层的送达率均满足 **$\text{PDR}_m \ge 90\%$**（即每条单信道单 SF 负载 $G_m \le 0.0527$）。

1. **陷阱方案（单纯按圆环面积距离就近选 SF，如无负载感知的常规 ADR）**：
   在圆形小区中，距离圆心越远的外环面积 $2\pi r\,dr$ 反而越大！典型城区实测距离-SF 分布比例常呈现“两头或中后段臃肿”：`SF7: 25%, SF8: 20%, SF9: 18%, SF10: 15%, SF11: 12%, SF12: 10%`。我们来算这 $4000$ 台设备分摊到 8 个频点上时，`SF7` 层与最外圈 `SF12` 层各自的真实归一化碰撞负载 $G_m = \frac{N_{\text{total}} \cdot p_m \cdot T_{\text{pkt}}(SF_m)}{N_{\text{ch}} \cdot T_{\text{period}}}$：
   - **`SF7` 层**（占比 $p_7 = 25\% \implies 1000\text{ 台}$，$T_{\text{pkt}} = 0.05658\text{ s}$）：

$$G_7 = \frac{1000 \times 0.05658}{8 \times 900} = \mathbf{0.00786} \implies \text{PDR}_7 \approx e^{-2\times 0.00786} = \mathbf{98.44\%}\ \text{（极度空闲！）}$$

   - **`SF12` 层**（仅占 $p_{12} = 10\% \implies 400\text{ 台}$，但 $T_{\text{pkt}} = 1.31891\text{ s}$，是 `SF7` 的 $23.31\times$！）：

$$G_{12} = \frac{400 \times 1.31891}{8 \times 900} = \mathbf{0.07327} > 0.0527 \implies \text{PDR}_{12} \approx e^{-2\times 0.07327} = \mathbf{86.37\%}\ \text{（率先违约崩盘！）}$$

   - 若把总设备数翻倍到 $8000$ 台，`SF7` 送达率依然高达 $96.9\%$，而最外圈 $800$ 台 `SF12` 设备的送达率直接跌至 $e^{-0.293} = \mathbf{74.6\%}$！这就是著名的**“高 SF 空口黑洞”**：仅占 $10\%$ 数量的 `SF12` 节点吃掉了比 $25\%$ `SF7` 节点多出近 **$10$ 倍** 的信道时间！

2. **最优均衡律——等空口时间分配（EXPLoRa-AT, Cuomo et al., 2017）**：
   要想让 6 个准正交 SF 车道同时达到相同的碰撞负载上限 $G_7 = G_8 = \dots = G_{12}$，各 SF 容纳的设备数量比例 $p_m^*$ 必须**严格反比于该档位的单包空口时间 $T_{\text{pkt}}(SF_m)$**：

$$p_m^* = \frac{1 / T_{\text{pkt}}(SF_m)}{\sum_{j=7}^{12} 1 / T_{\text{pkt}}(SF_j)}$$

   将 `PL = 20 B` 六档精确 $\text{ToA}$ 的倒数（$1/0.05658 = 17.67,\; 1/0.10291 = 9.72,\; 1/0.18534 = 5.40,\; 1/0.37069 = 2.70,\; 1/0.74138 = 1.35,\; 1/1.31891 = 0.758$，倒数总和 $\Sigma = \mathbf{37.60\text{ s}^{-1}}$）代入，直接得出黄金配比：
   - **`SF7`: $47.0\%$**，**`SF8`: $25.8\%$**，**`SF9`: $14.4\%$**，**`SF10`: $7.2\%$**，**`SF11`: $3.6\%$**，**`SF12`: 仅允许占 $2.0\%$**！
   - 在满足这套物理链路预算允许的前提下（若超过 $2\%$ 的节点物理上非用 `SF12` 不可，说明网关站间距太大，**必须加密网关密度把外环切薄**！），单台 8 通道网关在 15 分钟上报周期、全网每一层均严格保证 $\text{PDR} \ge 90\%$（$G_m = 0.0527$）下的**理论最大承载设备总数**为：

$$N_{\max,\text{1GW}} = G_{\max} \cdot N_{\text{ch}} \cdot T_{\text{period}} \cdot \sum_{j=7}^{12} \frac{1}{T_{\text{pkt}}(SF_j)} = 0.0527 \times 8 \times 900 \times 37.60 \approx \mathbf{14{,}267\text{ 台}}$$

   这行算式把一切商业吹嘘彻底拉回硬核地面：**在 15 分钟一包、`20 B` 载荷、$90\%$ 送达率且 SF 分布被优化到理论极致的条件下，单座 8 通道网关的极限天花板就是 1.4 万台；而在真实城区约 $8\%\sim 12\%$ 节点卡在 `SF11/SF12` 的常态分布下，单网关可靠承载上限实打实落在 $2500 \sim 5000\text{ 台}$**！

---

## 3. 从单站到城域网：为什么网关数量翻倍，系统容量不止翻倍？（超线性扩容效应）

在传统蜂窝或 Wi-Fi 网络中，加密基站虽然能做空间频谱复用，但同频邻区干扰（Inter-Cell Interference）也会随之加剧。而在全网共享同一 NS 的多网关 LoRaWAN 部署中，把同一片 $10\,\text{km}^2$ 园区内的网关数量从 $1$ 台增加到 $4$ 台，全网有效容量往往能暴涨 **$6 \sim 10$ 倍**（超线性增益 Super-linear Scaling），源自三重物理叠加效应：

```text
[单网关孤岛 (半径 2.0 km)]                       [4 网关交叠网格 (站间距 1.0 km)]
• 大量外环与背阴节点被迫跑在 SF11/SF12 (ToA >0.7s)  • 95% 节点距最近网关 <600m，ADR 全员压回 SF7/SF8！
• 单站一旦遭遇瞬时同频脉冲或下行半双工即 100% 丢包  • 空间宏分集：GW-1 正在发下行致盲或被近端撞包时，
                                                   1 km 外的 GW-2 / GW-3 照常解调上送 NS 去重合并！
```

1. **SF 分布整体左移削减空口总积分面积**：站间距减半后，原本距单站 $1.8\text{ km}$ 跑 `SF12`（$1319\text{ ms}$）的终端，现在距离新网关仅 $500\text{ m}$，经 ADR 自动收敛至 `SF7/SF8`（$57\sim 103\text{ ms}$）——**终端发出的总电磁波持续时长直接缩水 $90\%$ 以上**，连邻近网关受到的背景碰撞概率也同步锐减！
2. **多站空间接收宏分集（Spatial Macro-Diversity）对抗局部碰撞与半双工致盲**：
   只要周围 $M_{\text{cov}}$ 台网关中的**任意 1 台**避开了局部阴影衰落、局部近端同频干扰且恰好未处于下行发射半双工闭锁态，这帧报文就能在 NS 成功入库。若单站独立丢包率为 $p = 15\%$，双站交叠覆盖下的联合丢包率直接跌至 $p^2 = \mathbf{2.25\%}$，三站交叠更压至 $p^3 = \mathbf{0.34\%}$！
3. **下行占空比池线性扩容**：NS 可以把全网待发的 `LinkADRReq` 与业务控制下行均匀分摊调度给 4 台网关各自的 `1% / 10%` 占空比令牌桶，解开了单站下行瓶颈。

---

## 4. 真实失效边界与规模化部署四大禁忌

1. **“全员开启 Confirmed 确认帧” = 大规模网络的自杀开关**：
   许多软件背景的架构师习惯了 TCP 的可靠传输思维，要求固件把每一帧周期性温湿度上报都设为 `Confirmed Data Up`（没收到网关 `ACK` 就连重传 3～8 次）。正如前文网关章节与 Adelantado 等人（IEEE Comm. Mag., 2017）严格证明的那样：**网关是半双工且受 $1\%/10\%$ 下行占空比死锁的**！当 3000 台设备哪怕只有 $10\%$ 因偶发碰撞没拿到 ACK 并发起重传，重传流量立刻把碰撞率推高到 $30\%$，网关为了回海量 ACK 频繁切入发射态导致自身 8 路接收机持续失聪，短短十几分钟内就会把全网推进“$100\%$ 重传、有效吞吐趋零”的**拥塞死锁雪崩**！**生产铁律：周期性遥测 100% 强制使用 Unconfirmed 无确认帧（靠多网关分集或 `NbTrans=2` 保可靠性）；仅低频突发告警或状态变更才允许使用应用层聚合确认**。
2. **定时整点同步唤醒风暴（Synchronized Cron Storm）**：
   如果经 TS003 校时后的 5000 只智能电表固件里都写着 `if (minute == 0 && second == 0) send_uplink();`——每天每个整点的第 0 秒，5000 台电表在同一秒钟同时往 8 个信道开火，瞬间负载 $G \to \infty$，碰撞率接近 **$100\%$**！所有周期性上报固件必须在每次定时器基准上叠加**均匀覆盖整个允许汇报窗口（例如 $\text{Uniform}[0, 600\text{ s}]$，并以 `DevEUI` 哈希作独立随机数种子防止同批次上电伪随机序列雷同！）的去同步抖动**。
3. **信道规划忽视集中器硬件带宽组限制**：
   在 `CN470`（共 96 个上行信道）或 `US915`（共 64 个 $125\text{ kHz}$ 上行信道）部署多台网关时，由于单台 8 通道 `SX1302` 网关一次只能监听其中一个 **8 信道子带（Sub-band，如 US915 FSB2 Channels 8–15）**：如果把相邻两台网关配成了**完全不相交的两个子带（如 GW-1 听 FSB1，GW-2 听 FSB2）**，虽然总频谱拓宽到了 16 个信道，但一旦 GW-1 断电，锁定在 FSB1 信道掩码下的终端将**彻底无法被旁边的 GW-2 接管（丧失宏分集容灾）**！工业高可靠专网推荐**同一地理网格内至少 2～3 台交叠网关共享同一 8 信道子带做宏分集互备**，再在更大片区间做错频子带复用。

## 参考文献

[1] M. C. Bor, U. Roedig, T. Voigt, and J. M. Alonso, "Do LoRa Low-Power Wide-Area Networks Scale?" in *Proc. 19th ACM International Conference on Modeling, Analysis and Simulation of Wireless and Mobile Systems (MSWiM)*, Malta, Nov. 2016, pp. 59–67.
[2] O. Georgiou and U. Raza, "Low Power Wide Area Network Analysis: Can LoRa Scale?" *IEEE Wireless Communications Letters*, vol. 6, no. 2, pp. 162–165, Apr. 2017.
[3] F. Adelantado, X. Vilajosana, P. Tuset-Peiro, B. Martinez, J. Melia-Segui, and T. Watteyne, "Understanding the Limits of LoRaWAN," *IEEE Communications Magazine*, vol. 55, no. 9, pp. 34–40, Sept. 2017.
[4] A. Mahmood, E. Sisinni, L. Guntupalli, R. Rondón, S. A. Hassan, and M. Gidlund, "Scalability Analysis of a LoRa Network Under Imperfect Orthogonality," *IEEE Transactions on Industrial Informatics*, vol. 15, no. 3, pp. 1425–1436, Mar. 2019.
[5] D. Croce, M. Gucciardo, S. Mangione, G. Santaromita, and I. Tinnirello, "Impact of LoRa Imperfect Orthogonality: Analysis of Link-Level Performance," *IEEE Communications Letters*, vol. 22, no. 4, pp. 796–799, Apr. 2018.
[6] F. Cuomo, M. Campo, A. Caponi, G. Bianchi, G. Rossini, and P. Pisani, "EXPLoRa: Extending the Performance of LoRa by Suitable Spreading Factor Allocations," in *Proc. IEEE 13th International Conference on Wireless and Mobile Computing, Networking and Communications (WiMob)*, Oct. 2017, pp. 1–8.
