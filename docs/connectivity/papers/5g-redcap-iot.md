---
schema_version: '1.0'
id: 5g-redcap-iot
title: 5G RedCap：为物联网量身定制的 5G 技术
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 22
prerequisites:
  - cellular-iot-evolution-2g-5g
  - lte-cat-m1-vs-nbiot
  - 5g-nr-redcap-iot-device
tags:
  - RedCap
  - eRedCap
  - NB-IoT
  - LTE-M
  - 5G-IoT
  - 模组选型
  - 网络切片
  - 运营商部署
---
# 5G RedCap：为物联网量身定制的 5G 技术

在 3GPP Release 15/16 时代，任何想接入 5G NR（New Radio）空口的工业网关、电力差动保护终端或无线安防球机，都被一条硬性标准红线卡住咽喉：**所有 FR1（Sub-6 GHz）5G 终端必须强制支持 $100\text{ MHz}$ 超宽信道带宽、至少 4 根接收天线（4Rx MIMO，特定低频段豁免为 2Rx）以及 $256\text{QAM}$ 高阶调制**。这套为旗舰智能手机量身定制的豪华配置，让早期 5G 工业模组单价高达 $45\sim 80\text{ USD}$、满载功耗突破 $3.5\sim 5\text{ W}$、多根外置天线根本塞不进智能手表或紧凑型传感器外壳；而另一头仅售 $3\sim 5\text{ USD}$ 的 NB-IoT 与 LTE-M/Cat.1 bis 既接不进原生 5G SA 网络切片与低时延 URLLC 管道，上行带宽也撑不起一路 $8\text{ Mbps}$ 的 1080p 工业视觉质检视频流。

为了填平“低速 LPWAN（$<10\text{ Mbps}$）”与“满血 5G eMBB（$>1\text{ Gbps}$）”之间巨大的成本与能力断层，3GPP 在 **Release 17（TR 38.875 / TS 38.306）正式推出 RedCap（Reduced Capability，又称 NR-Light）**，并在 **Release 18（TR 38.865）进一步推出 eRedCap（enhanced RedCap）**——通过外科手术般砍掉五分之四带宽、一半至四分之三天线分支以及昂贵的双工器，把原生 5G 模组晶圆与射频前端成本直接砍掉 $60\%\sim 70\%$。

---

## 1. 全系蜂窝物联网与满血 5G NR 硬核裁剪对比矩阵

RedCap 的降本绝非含糊的“芯片工艺进步”，而是每一刀都精准砍在基带 FFT/LDPC 算力、射频收发链路数与前端声表/体声波（SAW/BAW）滤波器数量上：

| 核心物理/协议指标 | 满血 5G NR eMBB (Rel-15/16) | **5G RedCap (Rel-17)** | **5G eRedCap (Rel-18)** | 4G LTE Cat-4 / Cat.1 bis | LTE-M / NB-IoT (Rel-13/14) |
|---|---|---|---|---|---|
| **FR1 最大射频带宽** | **$100\text{ MHz}$** | **$20\text{ MHz}$** | 射频 $20\text{ MHz}$ (**数据限 $5\text{ MHz}$**) | $20\text{ MHz}$ | $1.4\text{ MHz}$ / $180\text{ kHz}$ |
| **FR2 毫米波最大带宽** | $400\text{ MHz}$ | $100\text{ MHz}$（可选） | 不面向 FR2 | 不支持 | 不支持 |
| **强制接收天线分支数** | **$4\text{Rx}$**（部分低频 $2\text{Rx}$） | **$1\text{Rx}$ 或 $2\text{Rx}$** | **$1\text{Rx}$ 或 $2\text{Rx}$** | Cat-4: $2\text{Rx}$ / Cat.1 bis: $1\text{Rx}$ | $1\text{Rx}$ |
| **最大下行 MIMO 层数** | $4$ 层 | $1$ 层 ($1\text{Rx}$) 或 $2$ 层 ($2\text{Rx}$) | $1$ 层或 $2$ 层 | $2$ 层 / $1$ 层 | $1$ 层 |
| **最高调制阶数 (DL/UL)** | $256\text{QAM}$ / $256\text{QAM}$ | **$64\text{QAM}$**（可选 $256\text{QAM}$） | $64\text{QAM}$ | $64\text{QAM}$ / $16\text{QAM}$ | $16\text{QAM}$ / QPSK |
| **双工体制与双工器** | 全双工 FDD / TDD | 全双工 FDD/TDD 或 **半双工 HD-FDD Type A** | 同左 | 全双工 FDD / TDD | 半双工 HD-FDD 为主 |
| **载波聚合 (CA) 与双连接** | 支持最高 16CC CA / MR-DC | **全部砍除**（仅单载波） | **全部砍除** | Cat-4/1 无 CA | 无 CA |
| **FDD 下行理论峰值** | $\sim 2,337\text{ Mbps}$ | **$81.9\text{ Mbps}$ ($1\text{R}$) / $163.7\text{ Mbps}$ ($2\text{R}$)** | **协议硬限速 $10.0\text{ Mbps}$** | $150\text{ Mbps}$ / $10.3\text{ Mbps}$ | $1\text{ Mbps}$ / $127\text{ kbps}$ |
| **原生 5G SA 切片/定位/SDT** | 完整支持 | **完整继承 (`S-NSSAI`, `RRC_INACTIVE SDT`)** | **完整继承 + 超长空闲 eDRX** | **完全不支持 5GC 切片** | 仅极少数网接 5GC，无切片 |

### 1.1 为什么砍掉双工器（HD-FDD Type A）与多天线能暴降 $65\%$ 射频成本？

打开一颗多频段 5G 模组的金属屏蔽盖，最占面积也最贵的往往不是中心那颗纳米级 CMOS 基带芯片，而是外围密密麻麻的**射频前端（RFFE）无源器件**：
1. **天线分支减半/减四分之三（$4\text{Rx} \to 2\text{Rx}/1\text{Rx}$）**：每少一路接收通道，在支持的全部 10 个主流频段上就**整套省掉 10 颗频段声表滤波器（SAW）、多路低噪放（LNA）、射频开关触点以及外壳天线馈线**——单这一刀直接削减约 $30\%\sim 40\%$ 的射频前端 BOM 与一半天线净空区，智能手表才得以装进蜂窝 5G；
2. **可选半双工 HD-FDD Type A 消灭双工器（Duplexer）**：在全双工 FDD 频段（如 $700\text{ MHz}$ n28、$1800\text{ MHz}$ n3），发射机以 $+23\text{ dBm}$ 大功率发信号的同时，同一根天线上的接收机要听 $-100\text{ dBm}$ 的微弱下行信号，每个频段都必须配一颗昂贵且不可集成的高隔离度体声波双工器（BAW/SAW Duplexer，单颗成本 $0.3\sim 0.8\text{ USD}$）。一旦启用 **HD-FDD Type A**（同一时刻要么发、要么收，中间留出微秒级保护符号切换），整排昂贵的双工器全部被一颗几美分的宽带单刀双掷射频开关（SPDT Switch）替代！

---

## 2. 峰值速率精确手算与 BWP 空口共存机制

### 2.1 按 3GPP TS 38.306 公式逐项手算满血 5G NR vs RedCap 峰值吞吐

3GPP TS 38.306 Section 4.1.2 给出了全行业统一的 5G NR 物理层近似最大数据速率计算公式（单位：$\text{Mbps}$）：

$$R = 10^{-6} \cdot \sum_{j=1}^{J} \left( v_{\text{Layers}}^{(j)} \cdot Q_m^{(j)} \cdot f^{(j)} \cdot R_{\max} \cdot \frac{N_{\text{PRB}}^{\text{BW}(j),\mu} \cdot 12}{T_s^\mu} \cdot \left(1 - \text{OH}^{(j)}\right) \right)$$

先把公式里每一个符号翻译成直白的物理量并代入 FR1 主力子载波间隔 **$\mu = 1$（$\Delta f = 30\text{ kHz}$）** 的标准常数：
- $J$：聚合载波数（RedCap 砍掉 CA，故 $J = 1$；缩放因子 $f^{(1)} = 1.0$）；
- $v_{\text{Layers}}$：MIMO 空间流层数；$Q_m$：每符号调制比特数（$256\text{QAM} \implies 8$；$64\text{QAM} \implies 6$）；
- $R_{\max} = \dfrac{948}{1024} = \mathbf{0.92578125}$（LDPC 信道编码允许的最高码率上限）；
- $T_s^\mu = \dfrac{10^{-3}\text{ s}}{14 \cdot 2^\mu}$：单个 OFDM 符号平均时长；取 $\mu = 1$ 时，$T_s^1 = \dfrac{10^{-3}}{28} \approx \mathbf{35.7143\,\mu\text{s}}$；
- $N_{\text{PRB}}^{\text{BW},\mu}$：带宽内最大可用 PRB 数（查 TS 38.101-1 Table 5.3.2-1：$\Delta f = 30\text{ kHz}$ 下，**$100\text{ MHz}$ 含 $273\text{ PRBs}$**，**$20\text{ MHz}$ 含 $51\text{ PRBs}$**）；
- $\text{OH}$：控制信道与导频固定开销比例（FR1 标准规定 **下行 $\text{OH}_{\text{DL}} = 0.14$**，**上行 $\text{OH}_{\text{UL}} = 0.08$**）。

逐一不跳步手算三种典型配置的理论峰值：
1. **满血 5G NR（$100\text{ MHz} = 273\text{ PRBs}$，$4$ 层 MIMO，$256\text{QAM}$，$Q_m = 8$，全双工 FDD 下行）**：
   每秒总资源粒子流速为 $\frac{273 \times 12}{10^{-3}/28} = 273 \times 12 \times 28,000 = \mathbf{91,728,000\text{ RE/s}}$；

$$R_{\text{DL,Full}} = 10^{-6} \times 4 \times 8 \times 0.92578125 \times 91.728 \times 10^6 \times (1 - 0.14) = \mathbf{2,337.0\text{ Mbps}}$$

2. **Rel-17 RedCap 双天线版（$20\text{ MHz} = 51\text{ PRBs}$，$2$ 层 MIMO，$64\text{QAM}$，$Q_m = 6$）**：
   每秒总资源粒子流速缩减为 $51 \times 12 \times 28,000 = \mathbf{17,136,000\text{ RE/s}}$；
   - **FDD 全双工下行峰值**：

$$R_{\text{DL,RedCap-2R}} = 10^{-6} \times 2 \times 6 \times 0.92578125 \times 17.136 \times 10^6 \times 0.86 = \mathbf{163.72\text{ Mbps}}$$

   - **单天线 $1\text{Rx}$ 版（$v_{\text{Layers}} = 1$）FDD 下行峰值**：直接减半为 **$\mathbf{81.86\text{ Mbps}}$**（若工作在半双工 HD-FDD 或国内 $3.5\text{ GHz}$ n78 TDD `DDDSU` $7:3$ 下行时隙配比下，实得 TDD 下行峰值约为 $163.72 \times 0.714 = \mathbf{116.9\text{ Mbps}}$（$2\text{R}$）与 **$58.5\text{ Mbps}$**（$1\text{R}$））；
   - **RedCap 上行峰值（单发天线 $v_{\text{Layers}} = 1$，$64\text{QAM}$，$Q_m = 6$，$\text{OH}_{\text{UL}} = 0.08$）**：
     FDD 上行为 $10^{-6} \times 1 \times 6 \times 0.92578 \times 17.136 \times 10^6 \times 0.92 = \mathbf{87.58\text{ Mbps}}$；国内 TDD `DDDSU`（上行占空比约 $25\%$）下实测上行峰值为 **$\sim 21.9\text{ Mbps}$**（足以同时回传 2~4 路 H.265 4K 工业检测视频流！）。

3. **Rel-18 eRedCap 的精妙“射频不缩、基带限速”策略**：
   为什么 Rel-18 eRedCap 想把成本进一步压向 4G Cat-1 级别（速率降至 $10\text{ Mbps}$），却**不直接把射频总带宽砍到 $5\text{ MHz}$**？
   因为现网 5G SA 宏站的同步广播块（SSB）与初始控制资源集（`CORESET#0`）动辄跨度达 $10\sim 20\text{ MHz}$！如果把终端射频滤波器死砍到 $5\text{ MHz}$，全国现网基站连广播都没法给它发，需要大规模重配现网控制信道。因此 Rel-18 采取了极聪明的折中：**保留 $20\text{ MHz}$ 射频前端确保顺利读取同步广播和 BWP 控制信道，仅在物理层基带译码器处强制限制每时隙调度的数据信道（`PDSCH/PUSCH`）PRB 数不超过 $5\text{ MHz}$（25 PRBs @ $15\text{ kHz}$ SCS）且硬限速 $10\text{ Mbps}$**，既零摩擦兼容现网 5G 小区，又把基带 HARQ 软比特缓存 SRAM 与 LDPC 译码核面积再砍掉 $30\%$！

### 2.2 $100\text{ MHz}$ 大载波里的 $20\text{ MHz}$ BWP 共存与早期身份识别

一台最大只能看清 $20\text{ MHz}$ 频谱的 RedCap 相机，如何与旗舰手机共用同一个 $100\text{ MHz}$ 5G 基站而不被基站误派超宽任务？靠的是 5G NR 原生的 **BWP（Bandwidth Part，部分带宽）** 机制与 **早期身份识别（Early Identification）**：

```text
100 MHz 5G NR 宏站载波 (273 PRBs @ 30 kHz SCS)
┌────────────────────────────────────────────────────────────────────────────┐
│                [满血 eMBB 手机活跃 BWP: 100 MHz 全带宽高速收发]              │
│   ┌───────────────────────┐                     ┌──────────────────────┐   │
│   │RedCap 专属初始/专属BWP│                     │ 另一组 RedCap 跳频BWP│   │
│   │   (≤ 20 MHz, 51 PRB)  │                     │  (≤ 20 MHz, 无SSB可选)│   │
│   └───────────────────────┘                     └──────────────────────┘   │
└────────────────────────────────────────────────────────────────────────────┘
  1. SIB1 检查 `intraFreqReselectionRedCap` 确认本小区准许 RedCap 驻留 (防误入未升级基站);
  2. 随机接入 Msg1 (专属 PRACH 前导码池) 或 Msg3 (专属 LCID) 第一时间亮明 "我是 RedCap";
  3. 基站立即避免向其下发 >20 MHz 的 Msg4/PDSCH，并将其切入 ≤20 MHz RedCap 专属 BWP!
```

此外，为了满足电池供电传感器的长续航与高频小包低时延需求，RedCap 完整引入了 **`RRC_INACTIVE` 状态下的小数据传输（SDT, Small Data Transmission）**（无需切回 `RRC_CONNECTED` 即可直接在预配置授权 CG 或两步 RACH MsgA 中捎带发完上行数据）以及最长 **$10,485.76\text{ s}$（$2.91\text{ 小时}$）的 5G 空闲态/非激活态 eDRX**。

---

## 3. 真实失效边界与选型避坑红线

1. **只开通 5G NSA（非独立组网）的运营商网络中 RedCap 100% 无法入网**：
   RedCap 从标准第一行起就是**纯 5G SA（Standalone，独立组网，直连 5GC 核心网）** 特性，彻底砍掉了与 4G LTE 双连接（EN-DC）的第二套射频链路。在中国大陆（三大运营商已建成全球最大的超 300 万站 5G SA 网络）RedCap 可即插即用；但对于出口欧美、东南亚的项目必须高度警惕——截至目前海外仍有大量运营商停留在 **5G NSA 模式**（仅少数头部运营商刚启动 SA 商用），纯单模 5G RedCap 终端在当地开机将完全搜不到可用网络，出海模组必须选配 **5G RedCap + 4G LTE Cat-4/Cat-1 双模回退** SKU。
2. **天线从 $4\text{Rx}$ 砍到 $1\text{Rx}$ 引发的 $6\text{ dB}$ 下行覆盖缩水陷阱**：
   物理规律从不讲情面：相比 $4\text{Rx}$ 智能手机，单接收天线（$1\text{Rx}$）RedCap 终端在物理上直接**损失了 $10\log_{10}(4/1) = \mathbf{6.0\text{ dB}}$ 的接收阵列孔径增益外加多径瑞利衰落分集增益（在 $\text{BLER}=10\%$ 下合计恶化达 $7\sim 9\text{ dB}$）**！如果在 $3.5\text{ GHz}$（n78）高频宏站边缘部署 $1\text{Rx}$ RedCap 摄像头，原本手机还有 2 格信号的地方，RedCap 下行 `PDCCH` 与 `Msg4` 极易率先解调失败（尽管 TS 38.213 为此增加了 `Msg4` 重复与控制聚合等级补偿，仍会吃掉大量基站边缘容量）。工业现场及弱覆盖区强烈优先选用 **$2\text{Rx}$ 双天线 RedCap 模组** 或锁定 **$700/900\text{ MHz}$（n28/n8）低频段 5G 层**。
3. **短期内强行用 RedCap 替代 $3.5\text{ USD}$ 的 LTE Cat.1 bis 会遭遇严峻 BOM 倒挂**：
   在无需 5G 网络切片隔离、无需 $<15\text{ ms}$ 低时延、上行速率不超过 $2\text{ Mbps}$ 的消费类共享设备（如共享充电宝、智能收银音箱）上，极其成熟的 4G LTE Cat.1 bis 模组价格已下探至 $3\sim 4\text{ USD}$，而当前第一代商用 5G RedCap 模组（如搭载骁龙 X35、联发科 T300 或紫光展锐 V517 平台）价格仍处于 $12\sim 22\text{ USD}$ 区间。选型铁律是：**需要 5G 专网本地 UPF 不出园、需要 5QI/切片确定性时延或需要 $10\sim 50\text{ Mbps}$ 视频回传才上 RedCap；纯公网廉价透传管道在 2028 年前继续用 Cat.1 bis / NB-IoT 性价比更高**（未来将由 Rel-18 eRedCap 随 4G 频谱退网自然接棒）。

## 参考文献

[1] S. N. K. Veedu et al., "Toward Smaller and Lower-Cost 5G Devices with RedCap," *IEEE Communications Magazine*, vol. 60, no. 9, pp. 29–35, Sept. 2022.
[2] 3GPP, "Study on support of reduced capability NR devices," Technical Report TR 38.875, V17.0.0, Mar. 2021.
[3] 3GPP, "Study on further NR RedCap UE complexity reduction," Technical Report TR 38.865, V18.0.0, Mar. 2023.
[4] 3GPP, "NR; User Equipment (UE) radio access capabilities," Technical Specification TS 38.306, V18.2.0, 2024.
[5] 3GPP, "NR; User Equipment (UE) radio transmission and reception; Part 1: Range 1 Standalone," Technical Specification TS 38.101-1, V18.5.0, 2024.
[6] S. Moloudi et al., "5G New Radio Release 18: Evolution Toward 5G-Advanced," *IEEE Communications Standards Magazine*, vol. 8, no. 1, pp. 56–63, Mar. 2024.
