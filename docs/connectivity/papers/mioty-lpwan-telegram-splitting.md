---
schema_version: '1.0'
id: mioty-lpwan-telegram-splitting
title: MIOTY LPWAN电报分割技术分析
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 20
prerequisites:
  - lorawan-scalability
tags:
  - MIOTY
  - LPWAN
  - Telegram-Splitting
  - ETSI-TS-103-357
  - DBPSK
  - 工业物联网
  - 抗干扰
---
# MIOTY LPWAN电报分割技术分析

在欧洲 $868\text{ MHz}$ 或北美 $915\text{ MHz}$ 免授权 Sub-GHz ISM 频段部署十万级工业传感网时，传统连续整包发射的 LPWAN（如 LoRaWAN SF11/SF12 连续发射长达 $0.8 \sim 1.5\text{ s}$，Sigfox 单帧长达 $2.08\text{ s}$）存在一个致命物理软肋：**长达一两秒的整帧连续占用同一窄带频点，就像靶场上一个站着一动不动的巨型活靶子**——只要这一两秒内附近有任何一台设备在同频点冒头碰撞 $30\text{ ms}$，整帧数据就会因 CRC 失败而报废！

德国弗劳恩霍夫集成电路研究所（Fraunhofer IIS）提出并推动 **ETSI TS 103 357** 标准化的 **MIOTY（基于 TS-UNB，电报分割超窄带 Telegram Splitting Ultra-Narrowband）** 用一种截然不同的物理层哲学彻底重构了抗干扰能力：**发包前先把整条短报文经高冗余前向纠错编码，再打碎成 $24$ 个极短（仅 $\sim 15\text{ ms}$）的超窄带微子包，按伪随机时频跳变图案分散撒在几秒宽的时频网格里——哪怕其中整整一半（$50\%$）的子包在空中被撞毁或被强干扰彻底淹没，基站依然能 100% 无损拼回原始完整电报！**

---

## 1. TS-UNB 电报分割核心流水线与时频跳变图谱

在 ETSI TS 103 357（EU868 典型标准模式 `EU1`，数据速率 $512\text{ bps}$ GMSK/MSK 超窄带，瞬时占用带宽仅约 $2.38\text{ kHz}$，跨越总带宽 $200\text{ kHz}$ 的 $84$ 个伪随机跳频子载波）中，一帧 $10\text{ Bytes}$ 应用载荷经历以下四步抗毁蜕变：

```text
原始 10 B 载荷 ─► 1. 加协议头 + CRC-16 + 1/3 码率卷积编码 (冗余膨胀 3×!)
               ─► 2. 跨子包深度位交织 (Interleaving)
               ─► 3. 切分为 N = 24 个独立微子包 (每个子包仅 24 bit，空口驻留仅 ~15 ms!)
               ─► 4. 按伪随机时频跳变图 (Time-Frequency Hopping Pattern) 撒入 ~3.5 s × 200 kHz 网格:

频率 (200 kHz 总宽，84 个窄带子信道)
  ^     [p3]             [p11]               [p19]
  |  [p1]       [p7]              [p15]               [p23]
  |         [p5]      [p10]  [X被撞毁!]   [p18]
  |      [p2]     [p6]           [p14]         [p22]
  +──────────────────────────────────────────────────────────► 时间 t (~3.5 s 跨度)
    (每个子包之间有数十~数百毫秒静默间隙，单个突发干扰最多毁掉 1~2 个子包，其余子包安然无恙!)
```

这套机制同时锁定了三大物理红利：
1. **极短子包脆弱窗口（$15\text{ ms}$ vs LoRa SF12 的 $1480\text{ ms}$）**：单个子包的碰撞脆弱时间缩短了近 **$100$ 倍**，哪怕同频段满天飞着其他 LoRa 或 FSK 突发包，绝大多数时间空隙都会被 MIOTY 子包轻松躲开；
2. **天然免疫 $50\%$ 子包全损**：得益于 $R_c = 1/3$ 高冗余卷积码（叠加跨 24 个子包的深度交织）与导频同步冗余，接收端只要在 24 个子包里成功捞回任意 **$12$ 个以上干净子包（丢包容忍度高达 $50\%$！）**，Viterbi 软判决译码器就能 100% 完美还原整条电报；
3. **支持高速移动多普勒抗性**：普通超窄带（如 Sigfox $100\text{ Hz}$）极怕车载多普勒频移；而 MIOTY 单个子包仅持续 $15\text{ ms}$，且每个核心同步子包自带独立导频做逐子包相干频偏跟踪，因此即便安装在时速 **$120\text{ km/h}$** 的物流卡车上依然能稳定解码！

---

## 2. 不跳步手算算例：强干扰下“整包发送” vs “MIOTY 24 子包分割”的存活率悬殊对决

我们来用严谨的二项分布数学，手算高密度 ISM 干扰下 MIOTY 到底有多“打不死”。

**干扰背景设定**：某拥挤欧洲工业区 $868\text{ MHz}$ 频段存在严重的同频突发干扰，导致任意一个随机频点在任意时刻的瞬时干扰占空率（单次传输撞上干扰而被毁的概率）高达 **$p_{\text{hit}} = 20\%$（$0.20$）**。
1. **对比基准：传统连续整包传输（如 $1$ 次发射，只要中途任意时段撞上干扰即整包报废，且不重传）**：
    设整包在单频点连续停留，撞上干扰即丢包，单包存活率充其量只有 $P_{\text{succ,single}} = 1 - 0.20 = \mathbf{80.0\%}$（若整包时长是子包的 $10$ 倍，脆弱窗扩大后存活率更是跌破 $15\%$！）。
2. **MIOTY 电报分割（$N = 24$ 个独立时频跳变子包，允许最多 $K = 12$ 个子包被彻底撞毁）**：
    假设各子包跳入不同频率和时刻，受干扰事件近似独立同分布，损坏子包总数 $X \sim \text{Binomial}(24,\, 0.20)$。整条电报彻底失败的概率仅为损坏数超过 $12$ 个的右尾概率：

    $$P_{\text{fail,MIOTY}} = \Pr(X \ge 13) = \sum_{k=13}^{24} \binom{24}{k} (0.20)^k (0.80)^{24-k}$$

    我们来计算主导项 $k = 13$ 与 $k = 14$：
    - $\binom{24}{13} = 2,496,144$；$(0.20)^{13} = 8.192\times 10^{-10}$；$(0.80)^{11} = 0.085899$：

        $$\Pr(X = 13) = 2.496\times 10^6 \times 8.192\times 10^{-10} \times 0.0859 \approx \mathbf{1.756\times 10^{-4}}$$

    - $\Pr(X = 14) = \binom{24}{14}(0.2)^{14}(0.8)^{10} \approx \mathbf{3.45\times 10^{-5}}$；后续高阶项呈几何衰减（总和 $\approx 6\times 10^{-6}$）；
    - **MIOTY 整帧投递失败总概率**：$P_{\text{fail,MIOTY}} \approx \mathbf{2.16\times 10^{-4}\ (0.0216\%)}$！
    - **MIOTY 整帧投递成功率**：$1 - 2.16\times 10^{-4} = \mathbf{99.978\%}$！

**手算震撼结果**：在同样 $20\%$ 单子包毁损率的恶劣工业干扰环境下，整包发送丢包率高达 $20\% \sim 85\%$，而 MIOTY 电报分割在**零重传、零下行 ACK** 的前提下把投递成功率硬生生拉到了 **$99.978\%$**——这正是单台 MIOTY 基站（$200\text{ kHz}$ 带宽）在仿真与实测中能够支撑每日高达 **$150\text{ 万条}$** 上行报文（容量远超纯 ALOHA LoRaWAN 单网关数倍）的底层数学密码！

### 2.1 空口时间与法规占空比手算
虽然 24 个子包在时间轴上前后跨度约 $3.5\text{ s}$，但**真正打开功放发射的总累计空口时长（On-Air Time）仅为 $24 \times 15\text{ ms} = \mathbf{360\text{ ms}}$**（其余 $3.14\text{ s}$ 射频功放完全关断进入微安休眠！）。因此按 ETSI $1\%$ 占空比（日上限 $864\text{ s}$）核算，单台 MIOTY 终端每日最多可发 $\frac{864}{0.36} = \mathbf{2,400\text{ 条电报}}$，且在低载荷下的发射能耗反而低于 LoRa SF11/SF12！

---

## 3. 真实失效边界与工程选型短板

1. **端到端首包延迟天生长达 $3.5 \sim 5\text{ s}$**：
    因为 24 个微子包必须按伪随机间隔分散在 $3.5\text{ s}$ 时间跨度内发完（哪怕收满前 12~15 个子包可提前早停译码，仍需 $1.8\sim 2.5\text{ s}$），因此 MIOTY **完全不适合毫秒/百毫秒级实时控制闭环或交互式按键响应**，仅聚焦于延迟容忍的高密度遥测与表计抄读。
2. **极度受限的载荷上限与双向/OTA 短板**：
    标准 MIOTY 电报净荷通常设计在 **$10 \sim 245\text{ Bytes}$**（最省电标准档仅 $10\text{ B}$），且双向模式（Class Z / Bi-directional）对终端同步精度和基站下行发射能力要求较高，**不适合大规模整机固件无线 OTA（FUOTA）**。
3. **生态规模与模组供应链远逊于 LoRaWAN / NB-IoT**：
    虽然 MIOTY 是开放的 ETSI TS 103 357 标准（并非单一芯片厂专利黑盒，可在 TI CC1312R / Silicon Labs EFR32FG / STM32WL 等通用 Sub-GHz 射频 MCU 上纯软件实现终端协议栈），但基站端需要极高算力的软件无线电（SDR）对整个 $200\text{ kHz}$ 频带内并发重叠的数百条随机时频跳变图案做盲相关性捕获与多用户分离，导致商业基站选型较少、现网公共运营商覆盖几乎为零，目前主要在欧洲/北美大型工业园区自建专网（油气田、智慧大楼、水务集团）中落地。

## 参考文献

[1] ETSI, *Short Range Devices; Low Throughput Networks (LTN); Protocols interfaces for Medium Access Control (MAC) and Physical Layer (PHY) — Telegram Splitting Ultra Narrow Band (TS-UNB)*, Technical Specification TS 103 357, V1.1.1, June 2018.
[2] G. Kilian, M. Breiling, H. H. Petkov, H. Lieske, F. Beer, J. Robert, and A. Heuberger, "Increasing transmission reliability for telemetry systems using telegram splitting," *IEEE Transactions on Communications*, vol. 63, no. 3, pp. 949–961, Mar. 2015.
[3] G. Kilian, H. Petkov, R. Psiuk, H. Lieske, F. Beer, J. Robert, and A. Heuberger, "Improved coverage for low-power telemetry systems using telegram splitting," in *Proc. European Wireless*, Guildford, U.K., Apr. 2013, pp. 1–6.
[4] mioty Alliance, *mioty Technical Overview and Architecture White Paper*, 2022.
[5] A. Lavric, A. I. Petrariu, V. Mutescu, E. Coca, and V. Popa, "Internet of Things concept in the context of the COVID-19 pandemic: A multi-sensor application design (with MIOTY vs LoRaWAN capacity benchmarking)," *IEEE Access*, vol. 10, pp. 13653–13667, 2022.
