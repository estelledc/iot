---
schema_version: '1.0'
id: lora-spread-factor-optimization
title: LoRa扩频因子SF优化与链路预算计算
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - link-budget-calculation-lpwan
tags:
  - LoRa
  - 扩频因子
  - 链路预算
  - CSS
  - 空中时间
  - ADR
  - 占空比
---
# LoRa扩频因子SF优化与链路预算计算

在 LoRa 私有网与 LoRaWAN 公网部署中，现场固件工程师最容易犯的致命错误是：“为了保证信号穿墙不断线，干脆把所有终端出厂全部写死在最高扩频因子 `SF12`”。这个决定表面上换来了 $-137\text{ dBm}$ 的极限接收灵敏度，实际上却引发了灾难性的连锁反噬：同一帧 20 字节报文在 `SF12` 下的空中占用时间（Time on Air, ToA）暴涨到 `SF7` 的 **$23.3$ 倍**，不仅让单颗锂电池的射频发射耗电激增二十余倍、在欧盟 `EU868` $1\%$ 占空比法规下将单日发包上限卡死在 655 包，更让全网纯 ALOHA 无线信道的碰撞概率呈指数级恶化，几百台设备就足以把网关空口彻底堵死。

要把 LoRa 物理层的四个核心旋钮——**扩频因子（Spreading Factor, $SF$）**、**信号带宽（Bandwidth, $BW$）**、**前向纠错编码率（Coding Rate, $CR$）** 与 **低速率优化位（Low Data Rate Optimization, $DE$）** 调到最优平衡点，必须先拆开啁啾扩频（Chirp Spread Spectrum, CSS）的基带解调数学机理，并掌握 Semtech 官方精确到毫秒级的空口时间手算公式。

---

## 1. CSS 啁啾扩频解调物理机制：为什么 `SF12` 能在噪声下 $20\text{ dB}$ 解码？

传统 FSK（频移键控）用固定频点承载比特，为了在低信噪比下解调只能不断压窄滤波器带宽，一旦低成本晶振出现几千赫兹的温度频偏就会直接脱锁。LoRa 采用的 **CSS（啁啾扩频）** 走了另一条路线：它把每一个符号的能量均匀涂抹在宽度为 $BW$（常用 $125\text{ kHz}$、$250\text{ kHz}$ 或 $500\text{ kHz}$）的频带内，让瞬时频率随时间以固定斜率 $\mu = \frac{BW}{T_s}$ 线性爬升（Up-chirp），到达上边界 $f_c + \frac{BW}{2}$ 后瞬间折返（Wrap-around）至下边界 $f_c - \frac{BW}{2}$ 继续爬升。

### 1.1 循环移位编码与 De-chirp + FFT 能量汇聚

设扩频因子为 $SF \in \{7, 8, 9, 10, 11, 12\}$。一个 CSS 符号携带 $SF$ 个原始比特，共有 $M = 2^{SF}$ 种可能的离散起始频率偏移状态（对应 $2^{SF}$ 个码片 Chip，码片速率 $R_c = BW\text{ chips/s}$）。因此，**单个 CSS 符号的持续时间 $T_s$** 为：

$$T_s = \frac{2^{SF}}{BW}$$

对于要传输的符号值 $k \in \{0, 1, \dots, 2^{SF}-1\}$，发射端在基带生成的离散时间归一化复包络（以采样周期 $T_c = 1/BW$ 采样，$n = 0, 1, \dots, 2^{SF}-1$）为循环移位线性调频波形（Vangelista, 2017）：

$$s_k[n] = \frac{1}{\sqrt{2^{SF}}} \exp\!\left(j 2\pi \left[ \frac{(n + k) \bmod 2^{SF}}{2^{SF}} - \frac{1}{2} \right] \frac{(n + k) \bmod 2^{SF}}{2} \right)$$

接收端解调时执行极其精巧的两步操作（**De-chirp 混频 + $2^{SF}$ 点 FFT**）：
1. 将收到的含噪信号 $r[n] = s_k[n] + w[n]$ 逐点乘以本地生成的**共轭基准下啁啾（Base Down-chirp, $s_0^*[n]$）**；
2. 相乘后二次相位项完全抵消，原本分散在整个时长 $T_s$、带宽 $BW$ 上的啁啾信号瞬间坍缩成**单一离散复正弦单音** $\tilde{r}[n] \propto e^{j 2\pi \frac{k}{2^{SF}} n}$！
3. 对 $\tilde{r}[n]$ 做一次 $2^{SF}$ 点快速傅里叶变换（FFT），整个符号 $2^{SF}$ 个采样点的信号幅度同相相干叠加到第 $k$ 个 FFT 频点桶（Bin）上，而加性高斯白噪声在所有频点桶上非相干分散。

```text
频率 f
  ▲   基准 Up-chirp (k=0)     循环移位符号 (k=2^{SF-1})       De-chirp 后做 2^SF 点 FFT
+BW/2 ┤      /│                    /│    │                   幅度 ▲       █ 峰值落入 Bin k
      │    /  │                  /  │    │  ──(× Base Down)──►    │       █ (相干增益 2^SF)
  0   ┤  /    │                │    │  / │                        │ ▃▁▄▂▁▂█▂▃▁▃▂ 底噪均值
-BW/2 ┤/      │                │    │/   │                        └──────────────► FFT Bin
      └───────┴───► 时间 t     └────┴────┴───► 时间 t             0       k    2^SF-1
      0      T_s               0   T_s/2 T_s
```

这正是 LoRa 负信噪比解调能力的物理根源——**扩频处理增益 $G_p$**：

$$G_p = 10\log_{10}\!\left(2^{SF}\right) \approx 3.01 \times SF\text{ (dB)}$$

当 $SF=12$ 时，处理增益高达 $10\log_{10}(4096) = \mathbf{36.12\text{ dB}}$！即便信道输入信噪比跌至 $-20\text{ dB}$，经过 $4096$ 点 FFT 汇聚后，目标频点桶的峰值信噪比也被拉回到 $+16.12\text{ dB}$，足以稳健判决峰值位置。每当 $SF$ 增加 1 级，符号码片数翻倍（$+3.01\text{ dB}$ 积分增益），扣除约 $0.5\text{ dB}$ 的非相干检波与频点桶数量翻倍虚警惩罚，解调门限 $\text{SNR}_{\lim}(SF)$ 净改善约 **$2.5\text{ dB}$**。

### 1.2 六档扩频因子物理参数全景对照表（$BW = 125\text{ kHz}, NF = 6\text{ dB}$）

结合前向纠错汉明码率 $\text{CR}_{\text{rate}} = \frac{4}{4 + CR_{\text{idx}}}$（其中 $CR_{\text{idx}} \in \{1, 2, 3, 4\}$ 分别对应码率 $4/5, 4/6, 4/7, 4/8$），LoRa 的物理层原始有效比特率 $R_b$ 与灵敏度 $S_{\text{rx}}$ 公式为：

$$R_b = SF \cdot \frac{BW}{2^{SF}} \cdot \frac{4}{4 + CR_{\text{idx}}}, \qquad S_{\text{rx}} = -174 + 10\log_{10}(BW) + NF + \text{SNR}_{\lim}(SF)$$

以最通用的 $BW = 125\text{ kHz}$、$CR_{\text{idx}} = 1$（即 $CR = 4/5$）、SX1262 接收噪声系数 $NF = 6\text{ dB}$（底噪 $-117.03\text{ dBm}$）为例，六档 $SF$ 的硬指标严格对应如下：

| 扩频因子 $SF$ | 码片数 $2^{SF}$ | 符号周期 $T_s$ ($\text{ms}$) | 原始比特率 $R_b$ ($\text{bps}$) | 解调门限 $\text{SNR}_{\lim}$ ($\text{dB}$) | 理论接收灵敏度 $S_{\text{rx}}$ ($\text{dBm}$) | 低速率优化 $DE$ 默认值 |
|---|---|---|---|---|---|---|
| **SF7** | $128$ | $1.024$ | $5468.8$ | $-7.5$ | $-124.5$ | $0$（关闭） |
| **SF8** | $256$ | $2.048$ | $3125.0$ | $-10.0$ | $-127.0$ | $0$（关闭） |
| **SF9** | $512$ | $4.096$ | $1757.8$ | $-12.5$ | $-129.5$ | $0$（关闭） |
| **SF10** | $1024$ | $8.192$ | $976.6$ | $-15.0$ | $-132.0$ | $0$（关闭） |
| **SF11** | $2048$ | $16.384$ | $537.1$ | $-17.5$ | $-134.5$ | $1$（强制开启） |
| **SF12** | $4096$ | $32.768$ | $293.0$ | $-20.0$ | $-137.0$ | $1$（强制开启） |

---

## 2. Semtech AN1200.22 精确空口时间（ToA）公式与不跳步手算

LoRa 物理帧由三部分串联组成：**前导码（Preamble）** + **可选显式物理头（PHDR + PHDR_CRC，固定按 `CR=4/8` 强保护编码）** + **载荷与 16 位物理层 CRC**。

```text
|<─────────── T_preamble ───────────>|<────────────── T_payload (n_payload * T_s) ──────────────>|
+------------------+--------+--------+----------------+-------------------------------+----------+
| N_pre 个 Up-chirp| 2 Sync | 2.25   | PHDR + CRC     | PHYPayload (PL 字节)          | PHY CRC  |
| (LoRaWAN 默认 8) | Words  | Down   | (IH=0 时显式含)| [MHDR|MACPayload|MIC]         | (CRC=1)  |
+------------------+--------+--------+----------------+-------------------------------+----------+
```

根据 Semtech *AN1200.22* 规范，整帧精确空中传输时间 $T_{\text{packet}}$ 由下组闭式方程完全决定：

$$T_{\text{preamble}} = \left(N_{\text{preamble}} + 4.25\right) \cdot T_s$$

$$n_{\text{payload}} = 8 + \max\!\left( \left\lceil \frac{8\cdot PL - 4\cdot SF + 28 + 16\cdot CRC - 20\cdot IH}{4\cdot (SF - 2\cdot DE)} \right\rceil \cdot (CR_{\text{idx}} + 4),\ 0 \right)$$

$$T_{\text{packet}} = T_{\text{preamble}} + n_{\text{payload}} \cdot T_s$$

公式中每一项开关的物理意义必须抠准：
- $PL$：送入物理层调制的字节总数（对 LoRaWAN 而言，$PL$ 是完整的 `PHYPayload` 长度，即 **应用层载荷字节数 $+ 13\text{ B}$ 基础 MAC/MIC 头尾 $+ \text{FOpts}$ 长度**，绝不能只代应用载荷！）；
- $N_{\text{preamble}}$：可编程前导码符号数，LoRaWAN 标准固定为 $8$（外加硬件自动附加的 $2$ 个同步字啁啾与 $2.25$ 个反向基准下啁啾，合计 $12.25$ 个符号周期）；
- $IH$：隐式头标志。显式头（LoRaWAN 标准默认）取 $IH = 0$；仅在定长载荷点对点私有协议省去物理头时取 $IH = 1$；
- $CRC$：物理层载荷 CRC 开关。LoRaWAN **上行帧强制开启取 $CRC = 1$**，**下行帧为节省下行空口时间固定关闭取 $CRC = 0$**；
- $DE$：低数据速率优化开关。当单个符号时长 $T_s \ge 16\text{ ms}$（即 $BW=125\text{ kHz}$ 下的 `SF11` 与 `SF12`）时，一帧持续超 $1$ 秒，发射期间收发晶振微小的温漂就足以导致符号频点桶偏移超过半个 Bin（$\frac{125000}{4096 \times 2} \approx 15.26\text{ Hz}$）！开启 $DE = 1$ 后，每个符号放弃最低 2 个比特（分母变为 $SF - 2$），将频点桶间距放宽 4 倍以容忍晶振漂移。

### 2.1 手算算例：同一帧 `PL = 20 B` 上行报文在 `SF7` vs `SF12` 下的毫秒数与占空比天花板

设终端上报 7 字节温湿度/电压数据，无附加 MAC 命令，加上 LoRaWAN 固定 13 字节开销得 $PL = 20\text{ B}$；采用 EU868 标准上行参数：$BW = 125\text{ kHz}$，$CR_{\text{idx}} = 1$（`CR=4/5`），$N_{\text{preamble}} = 8$，$IH = 0$，$CRC = 1$。

1. **`SF7`（$DE = 0$）逐项代入**：
   - 符号周期：$T_s = \frac{128}{125000} = 1.024\text{ ms}$；
   - 前导码时长：$T_{\text{preamble}} = (8 + 4.25) \times 1.024 = \mathbf{12.544\text{ ms}}$；
   - 载荷交织块向上取整项分子：$8\times 20 - 4\times 7 + 28 + 16\times 1 - 20\times 0 = 160 - 28 + 28 + 16 = 176$；
   - 分母：$4 \times (7 - 0) = 28$；商向上取整：$\lceil 176 / 28 \rceil = \lceil 6.2857 \rceil = 7$；
   - 载荷符号数：$n_{\text{payload}} = 8 + 7 \times (1 + 4) = \mathbf{43\text{ symbols}}$；
   - 载荷时长：$T_{\text{payload}} = 43 \times 1.024 = 44.032\text{ ms}$；
   - **整帧空口时间**：$T_{\text{packet, SF7}} = 12.544 + 44.032 = \mathbf{56.576\text{ ms}}$。

2. **`SF12`（$T_s = 32.768\text{ ms} \ge 16\text{ ms} \implies DE = 1$）逐项代入**：
   - 符号周期：$T_s = \frac{4096}{125000} = 32.768\text{ ms}$；
   - 前导码时长：$T_{\text{preamble}} = 12.25 \times 32.768 = \mathbf{401.408\text{ ms}}$；
   - 分子：$8\times 20 - 4\times 12 + 28 + 16 - 0 = 160 - 48 + 28 + 16 = 156$；
   - 分母（注意 $DE=1$ 扣掉 2 bit）：$4 \times (12 - 2\times 1) = 40$；商向上取整：$\lceil 156 / 40 \rceil = \lceil 3.9 \rceil = 4$；
   - 载荷符号数：$n_{\text{payload}} = 8 + 4 \times 5 = \mathbf{28\text{ symbols}}$；
   - 载荷时长：$T_{\text{payload}} = 28 \times 32.768 = 917.504\text{ ms}$；
   - **整帧空口时间**：$T_{\text{packet, SF12}} = 401.408 + 917.504 = \mathbf{1318.912\text{ ms}}$（约 $1.319\text{ s}$）！

3. **三大工程冲击核算**：
   - **单帧发射电量差距（$23.31\times$）**：SX1262 在 $+14\text{ dBm}$ 发射时工作电流 $I_{\text{tx}} \approx 45\text{ mA}$。发一包 `SF7` 仅消耗电荷 $45\text{ mA} \times 0.05658\text{ s} = \mathbf{2.55\text{ mC}}$；而发一包 `SF12` 消耗 $45\text{ mA} \times 1.3189\text{ s} = \mathbf{59.35\text{ mC}}$！
   - **ETSI EU868 法规占空比死限**：在 $868.0\sim 868.6\text{ MHz}$（g1 子带，$d_{\text{DC}} = 1\%$）下，单台设备全天 24 小时（$86{,}400\text{ s}$）累计允许发射总时长上限为 $864\text{ s/day}$，且任意发完一包后必须静默等待 $T_{\text{off}} = T_{\text{packet}} \cdot (\frac{1}{d_{\text{DC}}} - 1) = 99\,T_{\text{packet}}$：
     - `SF7` 每天理论最多可发 $\lfloor 864 / 0.056576 \rfloor = \mathbf{15{,}271\text{ 包}}$，包后静默 $5.60\text{ s}$；
     - `SF12` 每天最多只能发 $\lfloor 864 / 1.318912 \rfloor = \mathbf{655\text{ 包}}$，发完一包必须强制闭嘴 **$130.57\text{ s}$**（若落入 $0.1\%$ 占空比子带，全天仅剩 $65$ 包，静默间隔长达 $21.96$ 分钟！）；若在社区网 The Things Network（TTN 公平使用策略：每节点每天累计上行空口上限仅 **$30\text{ s/day}$**），`SF12` 每天发 **$22$ 包** 就直接违规触顶！
   - **阶梯量化效应（Payload Step Effect）**：注意上面向上取整函数 $\lceil \cdot \rceil$！在 `SF12, DE=1` 下，当 $PL = 20\text{ B}$ 时分子为 $156$，$156/40 = 3.9 \to 4$；只要应用载荷哪怕多加 **1 个字节**（$PL = 21\text{ B}$，分子变 $164$，$\lceil 164/40 \rceil = 5$），$n_{\text{payload}}$ 就会瞬间跳增 $5$ 个符号，空口时间平白暴增 $5 \times 32.768 = \mathbf{163.84\text{ ms}}$！因此在设计二进制载荷结构时，必须卡着 $\lceil \cdot \rceil$ 的跳变台阶对齐字节数。

---

## 3. 多维联合优化准则：SF 分配、准正交碰撞边界与区域约束

在掌握链路预算 $\text{MAPL}_{\text{eff}}$ 后，单节点与全网的 $SF$ 选型应遵循以下三条硬准则：

1. **最小可行 SF 原则（Minimum Viable SF）**：
   设路测或链路预算测得某固定安装点到达最近网关的预期平均接收功率为 $\bar{P}_{\text{rx}}$，扣除阴影与干扰余量 $M_{\text{total}}$ 后，从 `SF7` 开始向上查找第一个满足 $\bar{P}_{\text{rx}} - M_{\text{total}} \ge S_{\text{rx}}(SF)$ 的档位：

$$SF^* = \min \left\{ SF \in \{7,\dots,12\} \;\middle|\; S_{\text{rx}}(SF) \le \bar{P}_{\text{rx}} - M_{\text{total}} \right\}$$

   固定节点入网后应开启网络侧 **ADR（自适应数据速率）**，由网络服务器采集近 20 帧峰值/分位数 SNR 自动下发 `LinkADRReq` 将近处节点压回 `SF7/SF8`。
2. **跨 SF 并非绝对正交（Croce et al. 准正交隔离矩阵）**：
   不要迷信“不同 SF 在同一频点互不干扰”！Croce 等人（IEEE Comm. Lett., 2018）通过基带互相关推导与 USRP 实测证明：不同 $SF_i$ 与 $SF_j$ 的啁啾扫频斜率不同，虽然互相关峰值被摊平，但残余能量并非为零——跨 SF 共存不丢包的临界信干比（Co-channel Rejection SIR）约为 **$-16\text{ dB}$（`SF7` 抗 `SF12`）至 $-25\text{ dB}$（`SF12` 抗 `SF7`）**。如果一台距离网关仅 $30\text{ m}$ 的近端设备以 $+14\text{ dBm}$ 发射（到达网关 $-55\text{ dBm}$），而 $3\text{ km}$ 外一台边缘设备以 `SF12` 发射（到达网关 $-130\text{ dBm}$），两者功率差高达 **$75\text{ dB} \gg 25\text{ dB}$**！此时近端强信号即便处于不同 $SF$，也会通过跨 SF 互相关旁瓣与网关 ADC 动态范围压缩把远端弱信号彻底淹没（远近效应 Near-Far Effect）。因此近端节点在降到 `SF7` 后，**必须继续通过 ADR 下调发射功率 $P_{\text{tx}}$**。
3. **北美 FCC / 澳洲 AU915 $400\text{ ms}$ 驻留时间硬红线（Dwell Time）**：
   在遵循 FCC 47 CFR Part 15.247 跳频条款的区域（如 `US915` 或启用 Dwell Time 时的 `AS923`），法规禁止单次发射在同一跳频信道上连续停留超过 **$400\text{ ms}$**！对照第 2 节算例可知：`BW=125 kHz` 下的 `SF11` 与 `SF12` 光是前导码就已经达到 $200.7\text{ ms}$ 和 $401.4\text{ ms}$！因此 **LoRaWAN `US915` 区域参数（RP002）直接在协议层废除了 `SF11/SF12 @ 125 kHz` 数据速率档位**，最高扩频只允许到 `DR0 (SF10 / 125 kHz)`，并且将 `DR0` 的最大 MAC 应用载荷严格砍到仅 **$11\text{ B}$**（确保整帧 $\text{ToA} \le 370.7\text{ ms} < 400\text{ ms}$）。跨国固件若不按区域查 `RP002` 最大载荷表硬发 50 字节包，在北美频段会直接被协议栈拒绝发送。

---

## 4. 真实失效边界与工程代价

1. **高速移动多普勒频移与时间选择性快衰落击穿 `SF11/SF12`**：
   CSS 的一个固有物理弱点是**频率偏移与时间偏移（符号采样点）在 De-chirp 后相互耦合**。在 `SF12 / 125 kHz` 下，相邻 FFT 频点桶间距仅为 $\Delta f_{\text{bin}} = \frac{125000}{4096} = \mathbf{30.52\text{ Hz}}$，且一帧长达 $1.32\text{ s}$。当终端装在时速 $80\text{ km/h}$（$22.2\text{ m/s}$）的货车上工作于 $915\text{ MHz}$ 时，多普勒频移达 $f_D = \frac{v}{c}f_c \approx 67.8\text{ Hz}$（超过 2 个 Bin！），更重要的是信道相干时间 $T_c \approx \frac{0.423}{f_D} \approx \mathbf{6.2\text{ ms}} \ll T_s (32.77\text{ ms})$——在一个啁啾符号还没扫完之前，多径信道相位就已经剧烈翻转了 5 次，导致 FFT 相干积分彻底散架！实验表明车速超过 $40\text{ km/h}$ 时必须将扩频因子限制在 **`SF7`～`SF9`** 以内并关闭网络侧慢速 ADR。
2. **盲目拉高编码率 `CR=4/8` 反使丢包恶化**：
   把编码率从 `CR=4/5` 改为 `CR=4/8` 只能对抗极短促的微秒级脉冲毛刺（4 bit 汉明码最多纠正块内少量比特翻转），无法挽救持续几十毫秒的同频碰撞或深衰落，却白白把载荷符号数拉长了 $(4+4)/(1+4) = \mathbf{1.6\times}$，使空中被其他节点撞上的窗口面积扩大 $60\%$。除极强脉冲电火花工业现场外，LoRaWAN 统一保持 `CR=4/5` 不变。
3. **极端严寒下廉价普通晶振（XO）导致 `SF12` 频偏失锁**：
   Semtech SX1262 应用笔记明确要求：当符号带宽与扩频因子满足 $BW = 125\text{ kHz}, SF12$（或更窄的 $62.5\text{ kHz}$）时，收发两端总频率容差上限收窄；更重要的是发射持续 $1.3\sim 2.5\text{ s}$ 期间，PA 功放自身发热传导至紧邻的普通无源晶振，引发帧内热漂移（Chirp-rate Drift），直接导致网关解调 CRC 校验失败。远距离 `SF12` 户外终端应在硬件 BOM 中增配成本约 $0.3\sim 0.5\text{ 美元}$ 的 **TCXO（温补晶振，由 SX1262 `DIO3` 引脚按需供电唤醒）**。

## 参考文献

[1] Semtech Corporation, *LoRa Modulation Basics*, Application Note AN1200.22, Rev. 2, May 2015.
[2] Semtech Corporation, *SX1261/2 Long Range, Low Power, sub-GHz RF Transceiver Datasheet*, Rev. 2.1, Dec. 2021.
[3] L. Vangelista, "Frequency Shift Chirp Modulation: The LoRa Modulation," *IEEE Signal Processing Letters*, vol. 24, no. 12, pp. 1818–1821, Dec. 2017.
[4] D. Croce, M. Gucciardo, S. Mangione, G. Santaromita, and I. Tinnirello, "Impact of LoRa Imperfect Orthogonality: Analysis of Link-Level Performance," *IEEE Communications Letters*, vol. 22, no. 4, pp. 796–799, Apr. 2018.
[5] M. C. Bor, U. Roedig, T. Voigt, and J. M. Alonso, "Do LoRa Low-Power Wide-Area Networks Scale?" in *Proc. 19th ACM International Conference on Modeling, Analysis and Simulation of Wireless and Mobile Systems (MSWiM)*, Nov. 2016, pp. 59–67.
[6] LoRa Alliance, *LoRaWAN Regional Parameters (RP002-1.0.4)*, Nov. 2022.
[7] FCC, *Code of Federal Regulations, Title 47, Part 15.247: Operation within the bands 902–928 MHz, 2400–2483.5 MHz, and 5725–5850 MHz*, 2023.
