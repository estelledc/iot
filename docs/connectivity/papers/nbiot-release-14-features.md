---
schema_version: '1.0'
id: nbiot-release-14-features
title: NB-IoT Release 14增强特性与性能提升
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - nb-iot-deployment
  - cellular-iot-evolution-2g-5g
tags:
  - NB-IoT
  - Release-14
  - Cat-NB2
  - 多载波
  - SC-PTM
  - 定位
  - 移动性
---
# NB-IoT Release 14增强特性与性能提升

2016 年冻结的 3GPP Release 13（**Cat-NB1**）用创纪录的速度跑通了 NB-IoT 首版商用，但在随后的首批百万级表计与资产追踪外场部署中，立刻撞上了四堵硬墙：
1. **单进程 HARQ 停等阻塞**：下行有效峰值被卡死在 $\sim 26\text{ kbps}$，传一包 $200\text{ KB}$ 固件补丁要霸占信道好几分钟；
2. **锚点单载波独木桥**：所有终端的随机接入（`NPRACH`）与寻呼（Paging）全部挤在唯一的锚点载波上，单扇区挂满数万表计后信令区率先堵死；
3. **单播固件升级（FOTA）引发扇区瘫痪**：同小区几千只水表升级同一份固件，基站只能一只接一只重复单播发送几千遍；
4. **$+23\text{ dBm}$ 功放门槛过高且无原生定位**：小型纽扣电池或柔性贴片传感器扛不住 $220\text{ mA}$ 峰值电流，无 GNSS 的物流托盘也无法获知粗略位置。

仅隔一年冻结的 **3GPP Release 14（定义新一代终端类别 Cat-NB2）**，针对上述四大瓶颈逐一动了精准的外科手术。当今市面上在售的主流商用 NB-IoT 芯片（如海思 Boudica 200、移芯 EC616/EC618、Nordic nRF9160）均以 **Rel-14 Cat-NB2** 为硬件基线。

---

## 1. Rel-13 Cat-NB1 到 Rel-14 Cat-NB2 核心升级矩阵

对比 3GPP TS 36.306 与 TS 36.300 在两个版本中的协议红线，Rel-14 在**完全不拓宽 $180\text{ kHz}$ 单载波带宽、不提高最高调制阶数（仍保持 QPSK）**的前提下，从协议流水线与载波编排里榨出了近 **5 倍下行吞吐**与 **16 倍小区扩容上限**：

| 核心技术维度 | Release 13 (`Cat-NB1`) | Release 14 (`Cat-NB2`) | 底层机制变化与工程收益 |
|---|---|---|---|
| **最大下行传输块 (`Max DL TBS`)** | **$680\text{ bits}$** | **$2,536\text{ bits}$** | 单次调度携带净荷扩大 $3.73\times$，大幅摊薄控制头开销 |
| **最大上行传输块 (`Max UL TBS`)** | **$1,000\text{ bits}$** | **$2,536\text{ bits}$** | 单包即可装入完整 $300\text{ B}$ TLS/DTLS 握手帧或波形特征包 |
| **并行 HARQ 进程数** | 下行 $1$ 个 / 上行 $1$ 个 | **下行 $2$ 个 / 上行 $2$ 个**（可选能力） | 填平收发转换与译码等待空窗，吞吐率翻倍跃迁 |
| **物理层峰值吞吐率** | DL $\sim 26.1\text{ kbps}$ / UL $\sim 62.5\text{ kbps}$ | **DL $\sim 126.8\text{ kbps}$ / UL $\sim 158.5\text{ kbps}$** | FOTA 下载时间缩短至原来的 $1/4 \sim 1/5$，显著省电 |
| **非锚点载波能力** | 仅连接态业务分流（接入/寻呼全挤锚点） | **非锚点直接支持 `NPRACH` 随机接入与寻呼** | 最多 $1$ 锚点 $+ 15$ 非锚点全负荷并行，彻底解除锚点瓶颈 |
| **组播能力 (`SC-PTM`)** | 不支持（仅单播） | **原生支持单小区点对多点组播 (`G-RNTI`)** | 一份固件全小区数千终端同时接听，空口耗时暴降百倍 |
| **新增低功率等级** | Class 3 ($+23\text{ dBm}$) / Class 5 ($+20\text{ dBm}$) | **新增 Power Class 6 ($+14\text{ dBm} \approx 25\text{ mW}$)** | 峰值发射电流压至 $\sim 65\text{ mA}$，纽扣电池可直驱 |
| **原生蜂窝定位** | 仅粗略 Cell-ID | **新增 `NPRS` 参考信号 + OTDOA / E-CID / UTDOA** | 免外挂 GNSS 芯片实现数十至百米级集装箱追踪 |
| **连接态移动性与最大半径** | 无连接态重建；半径 $\sim 35\sim 40\text{ km}$ | **支持连接态 `RRC Re-establishment`；最大半径 $100\sim 135\text{ km}$** | 解决低速移动掉线死锁，覆盖海岛/牧区超远宏站 |

---

## 2. 核心机制与不跳步手算算例

### 2.1 算例一：为什么不改带宽和调制，双 HARQ + 大 TBS 能让峰值速率暴涨 4.8 倍？

很多工程师疑惑：既然 Cat-NB1 和 Cat-NB2 都用 $180\text{ kHz}$ 带宽、下行都只用 QPSK 调制（每资源粒子 $2\text{ bits}$），为什么峰值速率能从 $26\text{ kbps}$ 跳到 $127\text{ kbps}$？我们直接画出 **3GPP TS 36.213 规定的毫秒级子帧时序流水线** 手算一遍。

在半双工 HD-FDD 且 $N_{\text{rep}}=1$（CE0 理想信道）下，协议强制规定了严格的跨信道处理保护间隔：
- 基站发完 $1\text{ ms}$ `NPDCCH`（携带 DCI N1 下行授权）后，至少间隔 **$4\text{ ms}$** 才能开始发 `NPDSCH` 数据；
- 终端收完最后一帧 `NPDSCH` 后，基带低主频 CPU 需要至少 **$12\text{ ms}$** 完成维特比译码与收发本振频点切换，随后发 $2\text{ ms}$ 的 `NPUSCH Format 2`（HARQ-ACK）；
- 基站收完 ACK 后再隔约 **$3\sim 4\text{ ms}$** 才能下发下一轮 `NPDCCH`：

```text
(1) Rel-13 Cat-NB1 单 HARQ 进程停等流水线 (Max TBS = 680 bits, 占 3 ms NPDSCH):
时间轴 (ms): 0   1       5         8                     20    22      26
             ├───┼───────┼─────────┼─────────────────────┼─────┼───────┤
下行链路 DL: │DCI│ (4ms) │NPDSCH #0│     (完全空置!)     │     │ (4ms) │下一轮 DCI...
上行链路 UL: │   │       │ (680 b) │◄── 12ms 译码切换 ──►│ ACK │       │
             └───┴───────┴─────────┴─────────────────────┴─────┴───────┘
             ◄────────────── 单轮完整周期 T_NB1 = 26 ms ───────────────►

(2) Rel-14 Cat-NB2 双 HARQ 进程交错流水线 (Max TBS = 2536 bits, 占 8 ms NPDSCH):
时间轴 (ms): 0   1     5            13 14    18           26 27 29  31        40
             ├───┼─────┼────────────┼──┼─────┼────────────┼──┼──┼───┼─────────┤
进程 #0 (DL):│DC0│(4ms)│ NPDSCH #0  │  │     │(等12ms译码)│  │  │   │         │
进程 #1 (DL):│   │     │ (2536 bit) │DC1(4ms)│ NPDSCH #1  │  │  │   │(等译码) │
上行 ACK(UL):│   │     │            │  │     │ (2536 bit) │A0│  │   │      A1 │
             └───┴─────┴────────────┴──┴─────┴────────────┴──┴──┴───┴─────────┘
             ◄──────────────── 双进程乒乓周期 T_NB2 ≈ 40 ms (共传 5072 bits) ──►
```

逐项核算两代流水线的真实物理层吞吐上限：
1. **Rel-13 Cat-NB1 单进程吞吐**：
   在整个 $T_{\text{NB1}} = 1 + 4 + 3 + 12 + 2 + 4 = \mathbf{26\text{ ms}}$ 周期里，真正用来传下行数据的 `NPDSCH` 只有短短 **$3\text{ ms}$**（信道时间利用率低至 **$11.5\%$**，其余 $88.5\%$ 全在空等！）：

$$R_{\text{DL,NB1}} = \frac{680\text{ bits}}{26 \times 10^{-3}\text{ s}} = \mathbf{26.15\text{ kbps}}$$

2. **Rel-14 Cat-NB2 双进程乒乓吞吐**：
   首先，`Max TBS` 放宽至 **$2536\text{ bits}$**（映射在 $8\text{ ms}$ 连续 `NPDSCH` 子帧上），单次调度的控制头摊薄比例大幅改善；更关键的是，当进程 `#0` 在第 $13\text{ ms}$ 发完进入漫长的 $12\text{ ms}$ 终端译码等待期时，基站在第 $13\text{ ms}$ 立刻插空发出进程 `#1` 的 `NPDCCH` 并在第 $18\sim 26\text{ ms}$ 连续灌入第二个 $2536\text{ bits}$！在扣除半双工上行 `ACK0/ACK1` 占用的反转窗口后，单轮双包完整乒乓周期仅需 $T_{\text{NB2}} \approx \mathbf{40\text{ ms}}$（`NPDSCH` 占 $16\text{ ms}$，有效载荷占空比跃升至 **$40\%$**）：

$$R_{\text{DL,NB2}} = \frac{2 \times 2536\text{ bits}}{40 \times 10^{-3}\text{ s}} = \frac{5072\text{ bits}}{0.040\text{ s}} = \mathbf{126.80\text{ kbps}}$$

同理，上行 `NPUSCH Format 1`（$15\text{ kHz}$ 12 音）在 Cat-NB2 下单进程可发 `TBS = 2536 bits`（占 $8\text{ RUs} = 8\text{ ms}$），双 HARQ 进程交错掩盖 `NPDCCH` 授权等待后，两包总周期约 $32\text{ ms}$，实得上行物理峰值速率 $R_{\text{UL,NB2}} = \frac{5072}{0.032} = \mathbf{158.50\text{ kbps}}$！

### 2.2 非锚点载波（Non-Anchor Carrier）全功能分流架构

在 Rel-13 中，一个小区哪怕配了 3 个 $180\text{ kHz}$ 载波，所有水表开机找网、读系统消息、听寻呼以及发起 `NPRACH` 第一步随机接入，**100% 都要挤在唯一的锚点载波（Anchor Carrier）上**，只有等 `RRC Connection Setup` 建链到一半时才能被踢去非锚点载波传数据——锚点依旧是卡死全网的漏斗口。

Rel-14 彻底打通了非锚点载波的任督二脉（最多允许 $1$ 个锚点 $+ 15$ 个非锚点载波）：
- **锚点载波**只负责广播同步信号（`NPSS/NSSS`）与主系统信息（`MIB-NB/SIB-NB`）；
- 在 `SIB22-NB` 中下发非锚点资源池权重列表后，处于空闲态的 Cat-NB2 终端按自身 **`IMSI mod N` 哈希均匀散列驻留到各个非锚点载波上监听寻呼（Paging），并在需要发包时直接在非锚点载波上发射 `NPRACH` 前导码**！单扇区接入与寻呼吞吐容量随载波数呈严格的 **$K$ 倍线性扩展**。

### 2.3 算例二：SC-PTM 组播固件升级对小区空口的拯救账本

假设某老旧小区单个 NB-IoT 扇区下挂有 **$M = 4,000$ 只智能燃气表**，现发现安全漏洞需紧急下发一包 **$128\text{ KB}$（$1,048,576\text{ bits}$）** 的差分加密固件包（设小区终端平均落于 CE0/CE1 混合态，单播有效净速率 $22\text{ kbps}$）：
1. **传统 Rel-13 单播轮询（Unicast FOTA）**：
   单只表下载耗时 $t_1 = \frac{1.049 \times 10^6}{22 \times 10^3} = 47.7\text{ s}$（计入建链与重传约 **$58\text{ s}$**）。$4,000$ 只表逐一排队单播占满整条载波的总时长为：

$$T_{\text{unicast}} = 4,000 \times 58\text{ s} = 232,000\text{ s} = \mathbf{64.4\text{ 小时（连续霸占扇区近三天三夜！）}}$$

2. **Rel-14 SC-PTM 单小区点对多点组播（Multicast FOTA）**：
   核心网 MBMS 网关通过 `SC-MCCH`（组播控制信道）广播临时组标识 **`G-RNTI`**，约定凌晨 `03:00:00` 全区 $4,000$ 只燃气表同时唤醒监听同一条 `SC-MTCH`（组播业务信道，映射在 `NPDSCH` 上）。
   **关键物理约束**：因为 $4,000$ 只表不可能同时给基站回传 HARQ ACK/NACK（否则上行瞬间撞死），**SC-PTM 物理层彻底关闭了 HARQ 反馈**！为了覆盖少数深覆盖表计并容忍随机无线丢包，基站采取“按小区边缘 CE1 速率稳健下发（设净速率 $12\text{ kbps}$）+ 应用层叠加 **$20\%$ 喷泉码/RaptorQ 前向纠错冗余块**（任意丢包 $\le 18\%$ 均无需重传直接本地解码恢复）”：

$$T_{\text{SC-PTM}} = \frac{1.049 \times 10^6 \times 1.20}{12 \times 10^3\text{ bps}} = \mathbf{104.9\text{ 秒（不到 2 分钟全区 4000 只表同步升级完毕！）}}$$

空口总占用时间从 $64.4\text{ 小时}$ 骤降至 $105\text{ 秒}$（外加极少量漏包终端低于 $2\%$ 的单播补洞），**空口频谱开销削减了 $99.9\%$ 以上**。

---

## 3. Power Class 6（$+14\text{ dBm}$）的硬币两面：纽扣电池直驱与 $9\text{ dB}$ 链路折损

为了把 NB-IoT 塞进智能药盒、冷链一次性温控贴纸与微型资产防拆标签（通常仅靠一颗 **CR2032 锂锰纽扣电池**供电，标称容量 $220\text{ mAh}$，最大脉冲放电电流仅容忍 $30\sim 50\text{ mA}$），Rel-14 新增了 **Power Class 6**，允许终端最大发射功率从 $+23\text{ dBm}$（$200\text{ mW}$）下调 $9\text{ dB}$ 至 **$+14\text{ dBm}$（$25.1\text{ mW}$）**。

这一裁剪让射频功放无需外置高功率砷化镓（GaAs）PA，直接集成进 CMOS 收发机晶圆内，发射态总电流从 $220\text{ mA}$ 暴降至 **$55\sim 70\text{ mA}$**（配合小型陶瓷电容即可由纽扣或薄片电池驱动）。但其**物理代价必须写进系统链路预算红线**：上行发射功率硬砍 $9\text{ dB}$ 后，即便打满 $N_{\text{rep}} = 128$ 次重复，**终端上行最大耦合损耗（MCL）上限也从 $164\text{ dB}$ 硬生生退化至 $155\text{ dB}$**！因此 Power Class 6 终端**严禁用于地下管井或全封闭金属柜**，仅限地面室外、车厢或浅层室内场景。

---

## 4. 真实失效边界与商用选型防坑指南

1. **“芯片支持 Rel-14” $\neq$ “现网基站买齐了 Rel-14 软件 License”**：
   这是国内与海外招投标最高发的事故：终端侧采购了标称 Cat-NB2 的模组，但当地运营商基站为了省软件授权费，**既未开通双 HARQ 调度 License，更未部署核心网 BM-SC 多媒体广播组播网元（导致 `SC-PTM` 全网不可用）**！一旦基站 `SIB2-NB` 未置位双 HARQ 支持，所有 Cat-NB2 模组入网后会自动退化回 Rel-13 单进程模式，实测 FOTA 速率立刻从预期的 $100\text{ kbps}$ 跌回 $20\text{ kbps}$。立项前必须在目标城市实网抓包核验 `UE-Capability-NB` 交互与 `SC-MCCH` 广播状态。
2. **多音高速上行（12-tone）在小区边缘引发功率谱密度稀释掉线**：
   Cat-NB2 要跑出 $158.5\text{ kbps}$ 上行峰值，必须同时铺满 12 个 $15\text{ kHz}$ 子载波（占满 $180\text{ kHz}$）。由于终端总功率封顶在 $+23\text{ dBm}$，分摊到每个子载波上的功率仅为 $+23 - 10\log_{10}(12) = \mathbf{+12.2\text{ dBm}}$，比 $3.75\text{ kHz}$ 单音模式的功率谱密度**暴跌了 $16.8\text{ dB}$**！因此 $100+\text{ kbps}$ 的高速率**只存在于距离基站较近的 CE0 核心好点区（$\text{MCL} < 142\text{ dB}$）**，到了地下室照样退回几百 $\text{bps}$ 的单音慢车。
3. **SC-PTM 组播与 PSM 长休眠终端的“时间窗失之交臂”**：
   处于 $24\text{ 小时}$ PSM 休眠态的表计完全关断了接收机，根本听不到基站临时发起的 `SC-MCCH` 组播通知。工程上要做组播 FOTA，必须提前 **48 小时** 在每只表各自正常唤醒上报的短暂窗口内，先通过单播指令下发“统一预约唤醒时刻（如后天凌晨 `03:00:00` 退出 PSM 保持 `RRC_IDLE` 驻留 10 分钟）”，待全网表计集结对齐后再触发组播流。

## 参考文献

[1] A. Hoglund et al., "Overview of 3GPP Release 14 Enhanced NB-IoT," *IEEE Network*, vol. 31, no. 6, pp. 16–22, Nov./Dec. 2017.
[2] J. Xu, J. Yao, L. Wang, Z. Ming, K. Wu, and L. Chen, "Narrowband Internet of Things: Evolutions, Technologies, and Open Issues," *IEEE Internet of Things Journal*, vol. 5, no. 3, pp. 1449–1462, June 2018.
[3] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); User Equipment (UE) radio access capabilities," Technical Specification TS 36.306, V14.8.0 / V17.2.0, 2022.
[4] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA) and Evolved Universal Terrestrial Radio Access Network (E-UTRAN); Overall description; Stage 2," Technical Specification TS 36.300, V17.5.0, 2023.
[5] C. Singhal et al., "SC-PTM Multicast Delivery for Massive NB-IoT Firmware Updates," *IEEE Communications Standards Magazine*, vol. 4, no. 2, pp. 46–52, June 2020.
[6] O. Liberg, M. Sundberg, Y.-P. E. Wang, J. Bergman, J. Sachs, and G. Wikström, *Cellular Internet of Things: From Massive Deployments to Critical 5G Applications*, 2nd ed. London, U.K.: Academic Press, 2020.
