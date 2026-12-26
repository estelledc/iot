---
schema_version: '1.0'
id: relay-cooperative-communication-iot
title: 中继协作通信在IoT覆盖扩展中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - diversity-techniques-iot-reliability
  - lorawan-relay-coverage-extension
tags:
  - 中继通信
  - 协作分集
  - AF/DF
  - LoRaWAN Relay
  - 覆盖扩展
  - 虚拟MIMO
  - LPWAN
---
# 中继协作通信在IoT覆盖扩展中的应用

在跨三层钢筋混凝土楼板的地下泵房、深山输电塔背坡或全封闭冷库内部，末端无线传感器到最近室外宏站/网关的穿障路径损耗往往突破 $165 \sim 175\text{ dB}$，超出了单跳 LPWAN 或短距射频的物理灵敏度极限。如果为了救活角落里这 $5$ 只地下燃气表，专门在地下室凿墙拉光纤、申请市电再部署一台全功能 8 信道工业网关（单套综合施工成本数千至上万元），项目财务账本会当场亏穿。

**中继与协作通信（Relay & Cooperative Communication）** 利用无线传播损耗随距离 $d^n$（$n \in [2.5, 4.5]$）超线性暴涨的物理特性，在盲区与网关之间的视线拐角处放置一台低成本半双工中继节点（Relay，$R$）：一方面把单跳超长高损距离拆解为两跳低损短距；另一方面允许网关把“源端直达微弱信号”与“中继转发信号”做最大比合并（MRC），让只有单根天线的廉价传感器凭空组成**分布式虚拟多天线阵列（协作分集）**。

---

## 1. 拆跳降损定理与 AF / DF / 增量中继的数学边界

### 1.1 两跳路径损耗节省因子 $2^{n-1}$ 与半双工时隙税

设源传感器 $S$ 到网关 $D$ 直线距离为 $d$，路径损耗遵循 $L(d) \propto d^n$。若在连线中点（距两端各 $d/2$）放置中继 $R$，要使每跳接收端达到相同的目标解调信噪比，单跳发射功率只需正比于 $(d/2)^n = 2^{-n} d^n$。因此**源端 + 中继端两跳发射总射频能量**与单跳直传能量 $E_{\text{direct}} \propto d^n$ 的比值为：

$$\frac{E_{\text{2-hop,TX}}}{E_{\text{direct,TX}}} = \frac{(d/2)^n + (d/2)^n}{d^n} = 2 \cdot 2^{-n} = \frac{1}{2^{n-1}}$$

在城区/室内穿透环境（$n = 3.5$）下，两跳总发射射频能量仅为直传的 $\frac{1}{2^{2.5}} \approx \mathbf{17.7\%}$（每跳单端所需路径损耗预算直接**减少 $10\times 3.5\log_{10}(2) = 10.5\text{ dB}$**！）。
但必须看清它的硬币背面——**半双工复用税（Half-Duplex Multiplexing Tax）**：受限于低成本射频收发隔离，中继无法同频同时收发，一帧数据必须在**时隙 1（$S \to R, D$）** 和**时隙 2（$R \to D$）** 分两拍发完。若想维持与单跳直传相同的端到端比特吞吐率 $R_b$，每拍频谱效率就得翻倍至 $2 R_b$（所需信噪比门限从 $2^{R_b}-1$ 平方暴涨至 $2^{2R_b}-1$）！这也决定了**低码率物联网（$R_b \ll 1\text{ bps/Hz}$，处于线性功率受限区而非带宽受限区）恰恰是半双工中继最赚红利的黄金区间**。

```text
时隙 1 (源广播):    [源传感器 S] ────── h_SD (直达弱径, γ_SD) ────────────► [网关/目的端 D]
                         \                                                      ▲
                          └── h_SR (首跳 γ_SR) ──► [中继节点 R]                 │
时隙 2 (中继协作):                                      └─ h_RD (次跳 γ_RD) ────┘ (MRC 合并两时隙!)
```

### 1.2 AF、选择性 DF 与增量中继的中断概率闭合对比

按中继节点 $R$ 对第一拍接收信号的处理深度（Laneman-Tse-Wornell 经典协作框架），记三段链路的瞬时接收信噪比分别为 $\gamma_{SD}, \gamma_{SR}, \gamma_{RD}$：

| 协作中继协议 | 中继基带操作 | 目的端 $D$ 合并后等效信噪比 $\gamma_{\text{e2e}}$ | 分集阶数与致命物理软肋 |
|---|---|---|---|
| **放大转发 (AF，Amplify-and-Forward)** | 不解调，直接乘以模拟/数字增益 $G = \sqrt{\frac{P_R}{P_S\lvert h_{SR}\rvert^2 + N_0}}$ 转发 | $\gamma_{SD} + \frac{\gamma_{SR}\gamma_{RD}}{\gamma_{SR} + \gamma_{RD} + 1}$ | 满 **$2$ 阶分集**且对调制透明；但**连同首跳热噪声与同频干扰一起放大发射**，$S\text{--}R$ 弱时浪费中继电量放大白噪声 |
| **固定解码转发 (Fixed DF)** | 强制解调译码重编码转发 | 受限于木桶短板 $\min(\gamma_{SR},\, \gamma_{SD}+\gamma_{RD})$ | **分集阶数退化回 $1$ 阶**！一旦首跳 $S\text{--}R$ 衰落译错，中继把错包重发直接毁掉目的端合并（**严禁在无 CRC 校验门控下用固定 DF！**） |
| **选择性解码转发 (Selective DF)** | 译码并**验过 CRC** 才转发；CRC 失败则中继保持静默 | CRC 过时为 $\gamma_{SD} + \gamma_{RD}$；不过时为 $\gamma_{SD}$ | 恢复满 **$2$ 阶分集**，彻底斩断噪声与错包跨跳累积，是 LoRaWAN Relay / Thread / NB-IoT UE Relay 的工业标准选型 |
| **增量协作中继 (Incremental DF + HARQ)** | 目的端 $D$ 在时隙 1 若直达已解包成功则回 `ACK`，**仅在发 `NACK` 时中继才介入发时隙 2** | 按需激活两跳分集 | 在直达链路大概率畅通时**省掉第二拍，消除半双工 $1/2$ 空口时间惩罚**！ |

当现场存在 $K$ 个候选邻居节点可充当中继时，把所有 $K$ 个中继全叫起来接力会导致时隙开销缩至 $\frac{1}{K+1}$；**最优机会中继选择（Opportunistic Relay Selection，Bletsas et al.）** 证明只需挑出“首尾两跳短板最强”的**唯一 1 台最优中继**：

$$k^* = \arg\max_{k \in \{1,\dots,K\}} \min\!\big(\gamma_{S,k},\; \gamma_{k,D}\big)$$

每个候选中继在解包通过 CRC 后无需集中上报 CSI，只需在本地启动一个反比于信道质量的倒计时退避定时器 $T_k = \frac{\Lambda}{\min(\gamma_{S,k}, \gamma_{k,D})}$：瓶颈链路最好的 $k^*$ 最先倒数归零并发包，其余候选中继听到信道已有人接力即自动取消发送，以两拍固定开销拿满 **$K + 1$ 阶完整空间分集**！

---

## 2. 电池供电中继的“空闲监听死穴”与 LoRaWAN Relay WOR 算例

信息论论文里总把中继画成一个“随叫随到的接力手”，却回避了物联网最残酷的电池账本：**源传感器知道自己什么时候发包（平时睡死只有 $2\,\mu\text{A}$），但半双工中继不知道源传感器哪一毫秒会突然开口！**

### 2.1 算清电池中继“常开接收机”死得有多快

假设我们用一节大容量工业锂亚电池组（有效可用容量 $C_{\text{bat}} = 7,200\text{ mAh}$，$3.6\text{ V}$）做一个免拉市电的楼梯间 **LoRaWAN 电池中继**，搭载低功耗 Semtech SX1262 射频芯片（连续 RX 接收电流 $I_{\text{rx}} = 5.3\text{ mA}$，$+14\text{ dBm}$ TX 电流 $I_{\text{tx}} = 45\text{ mA}$，深度休眠 $I_{\text{sleep}} = 1.5\,\mu\text{A}$）：
- **错误方案（常开连续监听 RX）**：
    哪怕地下室里 10 只水表一整天总共只发 10 包数据，中继为了不错过这随机的 10 包，一天 24 小时开着接收机，仅空听耗电就让电池在 $\frac{7200\text{ mAh}}{5.3\text{ mA} \times 24\text{ h/day}} = \mathbf{56.6\text{ 天}}$（不到两个月！）彻底报废！

### 2.2 LoRaWAN Relay（TS011-1.0.0）WOR 唤醒无线电手算账本

为了在无市电楼梯间让电池中继撑满 $3 \sim 5$ 年，LoRa Alliance 在 **TS011-1.0.0 Relay 规范**中设计了精妙的 **WOR（Wake-on-Radio）周期信道活动检测（CAD）握手机制**：

```text
【电池中继 R】每 T_cad = 1.0 s 才睁眼做一次 2 符号极短 CAD 扫描 (仅耗 ~2.1 ms)，其余 997.9 ms 深睡!
      CAD     CAD     CAD     CAD (检出WOR啁啾!) ──► 打开RX收15B WOR帧并回WOR-ACK ──► 切目标频点收发真数据!
  ─────┴───────┴───────┴───────┴─────────────────────[WOR][ACK][UL Data]──► 转发至宏网关!
                               ▲
【地下表计 ED】先发一段持续 >1.02 s 的超长 WOR 前导啁啾扫过中继睡眠缝隙，把中继精准“敲醒”!
```

我们逐毫安秒手算这套 **TS011 电池中继挂载 $N = 8$ 只地下燃气表（每只表每小时上报 $1$ 次 $20\text{ B}$ 数据，即中继每天转发 $8 \times 24 = 192$ 包）** 的真实寿命，同时揭露**谁在替中继分担电量代价**：
1. **中继节点 $R$ 的每日三项电荷消耗**（设 WOR 扫描周期 $T_{\text{cad}} = 1.0\text{ s}$，WOR 信道配 SF9 / $125\text{ kHz}$，单符号 $4.096\text{ ms}$，一次 2 符号 CAD 含晶振唤醒总耗时 $t_{\text{cad}} = 8.5\text{ ms}$，平均电流 $5.0\text{ mA}$）：
    - **全天 $86,400$ 次空扫 CAD 监听电荷**：

        $$Q_{R,\text{cad}} = 86400 \times (5.0\text{ mA} \times 0.0085\text{ s}) = \mathbf{3672\text{ mAs}}\ (\text{折合 } 1.020\text{ mAh/day})$$

    - **全天深睡底流电荷**：$85660\text{ s} \times 0.0015\text{ mA} = \mathbf{128.5\text{ mAs}}$（$0.036\text{ mAh/day}$）；
    - **全天转发 $192$ 包业务电荷**（每次被敲醒后：收 WOR + 回 WOR-ACK + 收末端 SF9 业务帧 $185\text{ ms}$ + 用 SF7 $55\text{ ms}$ 快发给楼顶网关，单次收发约 $5.3\times 0.24 + 45\times 0.085 \approx 5.10\text{ mAs}$）：

        $$Q_{R,\text{fwd}} = 192 \times 5.10\text{ mAs} = \mathbf{979.2\text{ mAs}}\ (\text{折合 } 0.272\text{ mAh/day})$$

    - **电池中继总日耗电**：$1.020 + 0.036 + 0.272 = \mathbf{1.328\text{ mAh/day}}$！使用 $7200\text{ mAh}$ 电池组可稳稳服役 **$\frac{7200}{1.328 \times 365} \approx 14.8\text{ 年}$（工程扣除钝化自放电后保底 $>7$ 年）**，比常开 RX 寿命延长了 **$95$ 倍**！
2. **代价转移对账——末端地下表计多付了多少电？**
    为了确保 $100\%$ 盖住中继 $1.0\text{ s}$ 的睡眠周期，地下表计每次首次唤醒或失步重连发包前，若没有建立同步时间锚，就必须先盲发平均 $0.5\sim 1.02\text{ s}$ 的长 WOR 前导码（消耗 $45\text{ mA}\times 1.0\text{ s} = 45\text{ mAs}$）！正因如此，TS011 专门在 `WOR-ACK` 帧中回传了**中继的毫秒级 CAD 相位偏移量**——表计第一包敲醒对齐后，后续每小时发包只在算准的 CAD 窗口前提前 **$15\sim 20\text{ ms}$** 发短 WOR 帧即可精准命中，把末端表计的额外唤醒税砍掉了 $98\%$！

---

## 3. 真实失效边界与工程选型红线

1. **多跳级联的丢包率与时延“指数连乘崩塌”**：
    若单跳无线链路受偶发干扰单跳投递成功率为 $p_1 = 93\%$，走 $1$ 跳中继（共 $2$ 跳）无重传端到端成功率尚有 $0.93^2 = 86.5\%$；若偷懒串成 **$8$ 跳链式中继**，端到端一次成功率直接塌缩为 $0.93^8 = \mathbf{56.0\%}$！即便每跳引入最多 $2$ 次重传救回可靠性，中间节点重传引发的相邻跳同频自干扰（Intra-flow Interference）也会把端到端吞吐砍到单跳的 $\frac{1}{4}\sim \frac{1}{6}$，时延抖动放大十倍以上。因此 **LoRaWAN TS011 硬性锁死最多只允许 $1$ 跳中继（最多挂载 $16$ 台受控白名单终端）**，严禁串糖葫芦。
2. **免授权占空比法规在中继节点处的“漏斗锁死”**：
    在欧洲 EU868（$1\%$ 占空比上限，即每小时最多发射 $36\text{ s}$）区域，每只末端水表一小时只发 $0.2\text{ s}$ 毫无压力；但**中继节点要把所有下挂水表的上行帧外加 `WOR-ACK` 和下行控制帧全部代发一遍**！若单台中继贪心下挂 $50$ 只高频上报传感器，中继自己的发射累积时长会在半小时内率先撞上 $36\text{ s}$ 法规红线，直接静默拒转后续所有告警。
3. **“能拉网线加微网关，绝不用无线电池中继”的 TCO 分界线**：
    无线电池中继增加了双倍空口占用、跨跳故障排障黑盒（掉线时分不清是末端坏了还是中继死了）以及额外的电池更换工单。工程实践中：**只要盲区覆盖着超过 $15\sim 20$ 台终端且现场有弱电桥架/市电插座，直接加装一台百兆 PoE/4G 回传室内微网关永远比架设无线中继更稳、总拥有成本更低**；无线电池中继只应用于“零市电、零蜂窝信号且仅零星 $1\sim 10$ 只深井/防空洞表计”的极端补盲点。

## 参考文献

[1] J. N. Laneman, D. N. C. Tse, and G. W. Wornell, "Cooperative diversity in wireless networks: Efficient protocols and outage behavior," *IEEE Transactions on Information Theory*, vol. 50, no. 12, pp. 3062–3080, Dec. 2004.
[2] A. Bletsas, A. Khisti, D. P. Reed, and A. Lippman, "A simple cooperative diversity method based on network path selection," *IEEE Journal on Selected Areas in Communications*, vol. 24, no. 3, pp. 659–672, Mar. 2006.
[3] T. M. Cover and A. A. El Gamal, "Capacity theorems for the relay channel," *IEEE Transactions on Information Theory*, vol. 25, no. 5, pp. 572–584, Sept. 1979.
[4] LoRa Alliance, *LoRaWAN Relay Specification TS011-1.0.0*, Oct. 2022.
[5] A. Nosratinia, T. E. Hunter, and A. Hedayat, "Cooperative communication in wireless networks," *IEEE Communications Magazine*, vol. 42, no. 10, pp. 74–80, Oct. 2004.
[6] 3GPP, *Study on NR Sidelink Relay*, Technical Report TR 38.836, V17.0.0, Mar. 2021.
