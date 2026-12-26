---
schema_version: '1.0'
id: carrier-aggregation-iot-throughput
title: 载波聚合在IoT高吞吐场景中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - cellular-iot-evolution-2g-5g
  - lte-cat-m1-vs-nbiot
tags:
  - 载波聚合
  - LTE
  - 5G NR
  - 吞吐量
  - PCell
  - SCell
  - 工业物联网
---
# 载波聚合在IoT高吞吐场景中的应用

绝大多数物联网传感器每月流量不过几兆字节，根本用不上宽带；但在**露天矿山无人驾驶重型矿卡**（单车搭载 6 路 1080p 环视低时延遥控视频 + 64 线激光雷达异常点云 + 毫秒级制动遥测，要求持续稳定的 **$120\sim 180\text{ Mbps}$ 上行回传**）、**电网巡检 8K 无人机移动图传背包**以及**高铁轨检车海量线阵相机实时上传**场景中，单条无线载波很快就会撞上物理天花板：运营商手里的低频黄金覆盖段（如 $700\text{ MHz}$ `n28` 或 $900\text{ MHz}$ `n8`）穿透远、绕射强，但单载波带宽只有可怜的 $10\sim 20\text{ MHz}$；中高频大带宽段（如 $3.5\text{ GHz}$ `n78` 或 $2.6\text{ GHz}$ `n41`）虽有 $100\text{ MHz}$ 频谱，却受制于公网 TDD 上行时隙仅占 $20\%\sim 25\%$ 以及矿坑台阶遮挡下的剧烈路径衰减。

**载波聚合（Carrier Aggregation, CA）**（定义于 3GPP TS 36.300 / TS 38.300，最多支持聚合 **16 个成员载波 CC**）正是把分散在不同频段或同频段的多个载波在 **MAC 层并行捆绑成一条粗逻辑管道** 的核心武器。然而，把面向智能手机“刷下行视频”优化的 CA 模组搬到“重上行、高温密封机箱、矿坑弱边缘”的工业现场时，如果不算清**双载波发射功率均摊倒挂（Power Splitting Penalty）**与**多射频链路热降频边界**，开双载波聚合甚至会出现“比单载波还慢甚至掉线”的反常事故！

---

## 1. 协议栈分叉架构、`PCell/SCell` 分工与毫秒级 MAC CE 启停

载波聚合并不是简单地在应用层插两张 SIM 卡跑多路径 TCP（MPTCP），而是在同一个基站（或共站基带单元 BBU）内，完全对上层 IP、TCP 与应用透明的**物理层 + MAC 层原生捆绑**：

```text
                ┌─────────────────────────────────────────────┐
  控制面 RRC ───►│     SDAP / PDCP / RLC (单连接统一加密排序)   │
  (仅走 PCell!) └──────────────────────┬──────────────────────┘
                                       ▼
                ┌─────────────────────────────────────────────┐
                │   MAC 层动态多载波复用调度器 (Multiplexing)  │◄── 下发 1/4 字节 MAC CE 比特图
                │   (按各载波实时信道质量切分数据块，秒级启停)  │    毫秒级激活/休眠任意 SCell!
                └──────────┬───────────────────────┬──────────┘
                           ▼                       ▼
              ┌────────────────────────┐ ┌────────────────────────┐
              │  CC #0: 主小区 (PCell)  │ │  CC #1: 辅小区 (SCell)  │ ... (最多至 CC #15)
              │ 独立 HARQ 实体 & 物理层 │ │ 独立 HARQ 实体 & 物理层 │
              │ (例如 n28 700MHz FDD)  │ │ (例如 n78 3.5GHz TDD)  │
              │ 必选常驻: 管RRC/NAS切换 │ │ 纯数据管道: 无包即关断RF│
              └────────────────────────┘ └────────────────────────┘
```

### 1.1 `PCell` 与 `SCell` 的严格职责隔离及三类频谱形态

1. **主小区（`PCell`, Primary Cell）**：整台终端的控制面生命线。只有 `PCell` 负责维护 `RRC` 连接、处理核心网 `NAS` 鉴权与移动切换触发，且默认由 `PCell` 的 `PUCCH` 统一汇总回传所有载波的上行控制反馈（Rel-15+ 允许配置一个 `PUCCH-SCell` 分担负担）。**`PCell` 一旦发生无线链路失败（RLF），整组聚合连接立即全盘断开重建**；而任意一个辅小区（`SCell`）信号恶化掉线，仅相当于少了一条数据支流，业务零中断！
2. **辅小区（`SCell`, Secondary Cell）与 MAC CE 极速按需唤醒**：如果让终端永远同时开着 3 套射频锁相环（PLL）和 ADC 监听 3 个频段，空闲功耗会翻 2.5 倍。因此，基站先通过较慢的 `RRCReconfiguration` 把可用的 `SCell` 预先配置给终端并置于**去激活休眠态（Deactivated）**；一旦检测到矿卡队列里有突发点云包待发，基站直接在 `PCell` 下发一条仅占 2~5 字节的 **MAC 控制元素（`SCell Activation/Deactivation MAC CE`，TS 38.321 `LCID = 57/58`）**，在 **$3\sim 24\text{ ms}$** 内瞬间唤醒 `SCell` 射频并入吞吐，发完立刻发一条去激活 MAC CE 关断 `SCell` 射频省电降温！
3. **三种频谱聚合形态的硬件代价差异**：
   - **带内连续聚合（Intra-band Contiguous，如两块紧挨着的 `n78` $100\text{ MHz} + 100\text{ MHz}$）**：射频最省——终端只需 **1 套宽带本振（LO）、1 套宽带功放（PA）与高速 ADC** 即可一次吞下；
   - **带内非连续聚合（Intra-band Non-contiguous）**：同频段内中间隔着别家运营商频谱，收发滤波器抑制带内杂散难度陡增；
   - **跨频段聚合（Inter-band CA，如低频 `n28` $700\text{ MHz}$ + 中频 `n78` $3.5\text{ GHz}$）**：工业广域覆盖的黄金组合（低频保底不断链，中频冲刺百兆吞吐），但硬件最贵——终端内部必须配备**两套完全独立的射频收发链路、两套双工器/滤波器、两组低中频本振甚至两颗独立功率放大器（Dual-PA）**！

---

## 2. 核心物理算例：矿坑边缘“上行双载波功率均摊倒挂”与 `UL Tx Switching` 破局

这是无人矿山与工业巡检车现场最经典的反直觉工程陷阱：**为什么矿卡开到矿坑深处边缘时，强开 `n28 + n78` 上行双载波聚合（UL CA），实测总上传速率不仅没增加，反而比关掉 `n78` 只用单载波还要慢一半？** 我们直接列出链路预算与香农有效吞吐手算全过程。

设定露天铁矿场景：矿坑顶部宏站同时开通 **`PCell = n28`（$703\text{--}733\text{ MHz}$ FDD，上行带宽 $B_1 = 20\text{ MHz}$，100% 时隙全上行）** 与 **`SCell = n78`（$3500\text{ MHz}$ TDD `DDDSU`，带宽 $B_2 = 100\text{ MHz}$，上行符号占空比 $\alpha_2 = 22.86\%$）**。车载工业 5G 终端受法规 Power Class 3 限制，**整机所有天线同时辐射的总发射功率上限严格封顶在 $P_{\text{CMAX}} = +23.0\text{ dBm}$（$200\text{ mW}$）**。

### 2.1 工况一：矿坑浅表好点区（距宏站 $d = 400\text{ m}$，高信噪比带宽受限区）

在 $400\text{ m}$ 视距下，两个频段的路径损耗都很小：
- 当同时开启双发上行 CA（每个载波分摊一半功率 $100\text{ mW} = +20.0\text{ dBm}$）时，到达基站的 `n28` 上行 $\text{SINR}_1 = +24\text{ dB}$、`**n78**` 上行 $\text{SINR}_2 = +21\text{ dB}$——**两者全部处于 $64\text{QAM}$ 高码率饱和平台区**（少 $3\text{ dB}$ 发射功率几乎不损失频谱效率！）：
  - `n28`（$20\text{ MHz}$ FDD 单流 $64\text{QAM}$）贡献持续上行吞吐：**$68.5\text{ Mbps}$**；
  - `n78`（$100\text{ MHz}$ TDD `DDDSU` 双流 $64\text{QAM}$）贡献持续上行吞吐：**$152.0\text{ Mbps}$**；
  - **好点区双载波合并总上行吞吐**：$R_{\text{good}} = 68.5 + 152.0 = \mathbf{220.5\text{ Mbps}}$（稳超 $150\text{ Mbps}$ 矿卡业务线！）。

### 2.2 工况二：驶入 $1.8\text{ km}$ 矿坑底坡道（功率受限区，“均摊功率 + MPR 回退”灾难爆发！）

当矿卡下到 $1.8\text{ km}$ 矿坑底部并受一处岩壁台阶半遮挡时，高频段 `n78`（$3500\text{ MHz}$）相比低频段 `n28`（$718\text{ MHz}$）遭遇双重物理暴击：
1. 自由空间频率衰减差：$\Delta L_{\text{FSPL}} = 20\log_{10}\!\left(\frac{3500}{718}\right) = \mathbf{+13.76\text{ dB}}$；
2. 岩壁刀刃绕射损耗差（菲涅尔绕射参量 $\nu \propto \sqrt{f}$）：高频多损耗 **$\mathbf{+6.24\text{ dB}}$**；
合计在同一位置，**`n78` 的上行路径损耗比 `n28` 整整大了 $20.0\text{ dB}$**！

假设此时若将终端全部 $+23.0\text{ dBm}$（$200\text{ mW}$）功率集中打在单载波上，基站测得的 `n28` 满功率单发信噪比为 **$\text{SINR}_{1,\text{full}} = +9.0\text{ dB}$**，而 `n78` 即使拿满 $+23\text{ dBm}$ 也由于路径损耗多 $20\text{ dB}$ 且带宽宽 $5\text{ 倍}$（噪声底再高 $10\log_{10}(5) = +6.99\text{ dB}$），全带宽满功率信噪比仅剩 **$\text{SINR}_{2,\text{full}} = 9.0 - 20.0 - 7.0 = \mathbf{-18.0\text{ dB}}$**（即便基站缩窄调度到 $10\text{ PRBs}$ 窄带，也仅有 $-4.0\text{ dB}$）。

看看此时如果**愚蠢地维持传统双载波同时并发 UL CA** 会发生什么：
- 首先，$200\text{ mW}$ 总功率一分为二，每个载波先掉 **$-3.0\text{ dB}$**（剩 $+20\text{ dBm}$）；
- 更要命的是，两路不同频率的大功率信号在终端天线双工/合路器处会非线性混频产生三阶互调杂散（IMD3），按 3GPP TS 38.101-1 Section 6.2.2A 规定，双载波上行并发必须额外执行 **$2.0\text{ dB}$ 最大功率回退（`MPR`, Maximum Power Reduction）**！即每条载波实际发射功率骤降至 **$+18.0\text{ dBm}$（较单发暴跌 $-5.0\text{ dB}$！）**。
- 代入修正香农实际编码吞吐模型 $R \approx \alpha \cdot B_{\text{eff}} \cdot \eta_{\text{link}}\cdot \log_2(1 + \text{SINR})$（取物理层实现效率因子 $\eta_{\text{link}} = 0.72$）：
  - **强开双发 UL CA 时**：`n78` 信噪比跌至 $-9\text{ dB}$ 以下，连续触发 $90\%$ HARQ 超时重传（有效贡献 **$\approx 0\text{ Mbps}$**，且大量乱序包阻塞上层 PDCP 重排序窗口！）；而原本健康的救命载波 `n28` 因被抽走 $5.0\text{ dB}$ 功率，信噪比从 $+9.0\text{ dB}$（线性值 $7.94$）跌至 **$+4.0\text{ dB}$（线性值 $2.51$）**：

$$R_{\text{UL-CA,edge}} = 1.0 \times 18.0\text{ MHz} \times 0.72 \times \log_2(1 + 2.51) = 12.96 \times 1.811 = \mathbf{23.48\text{ Mbps}}$$

  - **果断去激活 `n78` 上行（或启用 3GPP Rel-16 `UL Tx Switching` 动态时隙切发）时**：在 `n78` 为下行 `DDD` 的 $77\%$ 时间里，终端把 **$100\%$ 满额 $+23.0\text{ dBm}$ 零回退功率（若支持 Power Class 2 更可打到 $+26.0\text{ dBm}$！）** 全部灌给 `n28`（恢复 $+9.0\text{ dB}$ 甚至 $+12.0\text{ dB}$ 信噪比）：

$$R_{\text{Single/TxSwitch,edge}} = 1.0 \times 18.0\text{ MHz} \times 0.72 \times \log_2(1 + 7.94) = 12.96 \times 3.160 = \mathbf{40.96\text{ Mbps}}$$

（若开启 PC2 $+26\text{ dBm}$ 则直冲 **$52.8\text{ Mbps}$**！）**关掉拖后腿的第二上行载波，边缘真实上行吞吐反而立刻暴涨 $+74\%\sim +125\%$**！这就是为什么 3GPP Rel-16/17 专门发明了 **`1T2R / 2T2R UL Tx Switching`（上行发射射频链动态切换）**：在 TDD 为下行的时隙把两路 PA/发射资源全切给低频 FDD，在 TDD 上行时隙再按信道质量智能切向高频双流 MIMO，既省掉第三颗 PA 又彻底规避了边缘功率均摊悲剧。

---

## 3. 密封防爆机箱内的热失控降频账本（Thermal Throttling）

高吞吐 CA 工业模组（如高通骁龙 X62/X65/X75 级 M.2/LGA 模组）在开启 3CC~4CC 载波聚合外加双发 PA 持续满载回传视频时，整块模组的直流输入功耗高达 **$P_{\text{DC}} = 5.4\text{ W}$**（其中辐射出天线的射频功率仅 $+23\sim +26\text{ dBm} = 0.2\sim 0.4\text{ W}$，其余 **$P_{\text{heat}} = 5.0\text{ W}$ 全部就地转化成焦耳热**！）。

核算一台吊装在沙漠露天矿卡车顶的 **IP67 全密封无风扇铸铝网关** 的结温爬升：
- 盛夏正午太阳暴晒下，网关外周环境与铝壳内腔空气温度已达 **$T_{\text{amb}} = +62^\circ\text{C}$**；
- 如果结构工程师像装普通 SSD 硬盘一样，让 M.2 5G 模组悬空插在主板卡槽上，未通过高导热硅胶垫（$\ge 6\text{ W/(m}\cdot\text{K)}$）将模组屏蔽盖紧压在铸铝外壳散热鳍片上，模组结到内腔环境的总热阻高达 $\theta_{JA} = 11.5^\circ\text{C/W}$；
- 满载工作 8 分钟后，基带与射频芯片内部结温 $T_j$ 将直冲：

$$T_j = T_{\text{amb}} + P_{\text{heat}} \cdot \theta_{JA} = 62^\circ\text{C} + 5.0\text{ W} \times 11.5^\circ\text{C/W} = \mathbf{119.5^\circ\text{C} > 105^\circ\text{C}\text{（触发硬热保护红线！）}}$$

一旦模组片内温度传感器跨过 **$95^\circ\text{C}\sim 105^\circ\text{C}$** 阈值，基带固件内置的过温保护（Thermal Mitigation）会**第一刀直接强制去激活全部 `SCell` 载波聚合与 MIMO 多流、第二刀强行回退发射功率 $6\text{ dB}$、超过 $110^\circ\text{C}$ 直接断网进入飞行模式自保**！现场表现就是“早上发车测速 200 Mbps 完美达标，下午两点车跑着跑着画面突然卡死掉回 10 Mbps”。开启多载波聚合的工业网关，必须将模组到外壳冷壁的系统热阻严格压在 **$\theta_{JA,\text{sys}} \le 5.5^\circ\text{C/W}$** 以内。

---

## 4. 真实失效边界与招标验收四大铁律

1. **90% 的运营商公网默认只开了“下行 CA”，根本没买“上行 CA”基站 License**：
   这是工业客户采购高价 5G CA 网关后最憋屈的踩坑：消费级手机用户只关心下载测速，运营商为了节省单扇区数千 USD 的基站软件特性费，在现网宏站上普遍开通了 2CC/3CC **下行载波聚合（DL CA）**，却**默认关闭了上行载波聚合（UL CA）**！买回支持 UL CA 的顶级模组插上普通公网 5G 卡，上行依然只能跑在单载波上。工业项目立项前必须向当地运营商书面核实目标站点已激活的 **具体频段组合 UL CA 列表（如 `DC_28A_n78A` 或 `CA_n28A-n78A`）**。
2. **跨频段谐波自干扰致盲（Harmonic Self-Desensitization）**：
   在跨频段聚合中，如果低频上行发射频率的 **2 次或 3 次谐波** 恰好落入高频下行接收频带内，会产生灾难性的本机自致盲！最典型的恶魔组合就是 **`Band 3` / `n3`（上行发射 $1710\text{--}1785\text{ MHz}$）+ `n78`（下行接收 $3420\text{--}3570\text{ MHz}$）**：$1750\text{ MHz}$ 功放发射信号的 **2 次谐波（$2 \times 1750 = 3500\text{ MHz}$）** 分毫不差地正中 `n78` 接收机靶心！若双频天线隔离度不足 $30\text{ dB}$ 且射频前端未加装高阶低通谐波抑制滤波器（Diplexer），只要低频一发上行，`n78` 下行接收灵敏度瞬间劣化 $15\sim 25\text{ dB}$。
3. **`SCell` 盲唤醒几十毫秒迟滞导致突发小帧享受不到 CA 红利**：
   为省电处于去激活态的 `SCell` 被 MAC CE 唤醒并完成 AGC 增益锁定与信道质量（CSI）上报需要 $8\sim 34\text{ ms}$。如果工业传感器是每隔 2 秒突发上传一帧仅 $150\text{ KB}$ 的检测抓拍图，等 `SCell` 刚睡醒热好身，`PCell` 早就独自把这包数据传完了——多载波聚合只对**单次持续传输超过数百毫秒至秒级的大吞吐连续流**才产生真实收益。
4. **RedCap / eRedCap 与载波聚合完全互斥**：
   在架构规划时切勿混淆档位：如 [5G RedCap：为物联网量身定制的 5G 技术](5g-redcap-iot.md) 所述，3GPP Rel-17 RedCap 为了砍成本**在标准层面明确禁用了全部载波聚合（CA）与双连接（MR-DC）能力**。凡是业务明确要求 $>100\text{ Mbps}$ 上行或需要高低频多载波捆绑保矿山边缘吞吐的终端，必须选用标准 **5G eMBB 高等级工业模组（Rel-16/17 Sub-6 CA 平台）**，绝不能误选 RedCap 模组。

## 参考文献

[1] 3GPP, "NR; NR and NG-RAN Overall Description; Stage 2," Technical Specification TS 38.300, V18.1.0, 2024 (Carrier Aggregation & UL Tx Switching).
[2] 3GPP, "NR; Medium Access Control (MAC) protocol specification," Technical Specification TS 38.321, V17.6.0, 2023 (`SCell` Activation/Deactivation MAC CE).
[3] 3GPP, "NR; User Equipment (UE) radio transmission and reception; Part 1: Range 1 Standalone," Technical Specification TS 38.101-1, V18.5.0, 2024 (Inter-band CA MPR & Harmonic self-desensitization).
[4] K. I. Pedersen, F. Frederiksen, C. Rosa, H. Nguyen, L. G. U. Garcia, and Y. Wang, "Carrier Aggregation for LTE-Advanced: Functionality and Performance Aspects," *IEEE Communications Magazine*, vol. 49, no. 6, pp. 89–95, June 2011.
[5] G. Yuan, X. Zhang, W. Wang, and Y. Yang, "Carrier Aggregation for LTE-Advanced Mobile Communication Systems," *IEEE Communications Magazine*, vol. 48, no. 2, pp. 88–93, Feb. 2010.
[6] H. Holma, A. Toskala, and T. Nakamura, *5G Technology: 3GPP New Radio*, Chichester, U.K.: Wiley, 2020.
