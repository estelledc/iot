---
schema_version: '1.0'
id: multi-satellite-noma-irsa-iot
title: 多卫星 NOMA-IRSA 随机接入用于 IoT 网络
layer: 8
content_type: paper_reading
difficulty: frontier
reading_time: 19
prerequisites:
  - satellite-iot-leo-connectivity
  - noma-iot-access
  - grant-free-access-massive-iot
tags:
  - Satellite IoT
  - NOMA
  - IRSA
  - Random Access
  - NTN
target_paper:
  title: "Multi-Satellite NOMA-Irregular Repetition Slotted ALOHA for IoT Networks"
  authors:
    - Estefanía Recayte
    - Carla Amatetti
  year: 2026
  doi: 10.1109/ICC52391.2025.11160766
  url: https://arxiv.org/abs/2601.00341v1
---
# 多卫星 NOMA-IRSA 随机接入用于 IoT 网络

一颗轨道高度 $550\text{ km}$ 的低轨（LEO）卫星单波束足迹动辄覆盖地面数万平方公里，辖区内可能有数十万台远洋货柜、农牧项圈或水文传感器偶发上报百字节级小数据包。如果沿用地面 4G/5G 的“先发随机接入请求 → 等卫星跨越上千公里回传上行授权（Grant）→ 再发数据”四步握手，不仅往返传播延迟高达数十毫秒，控制信令开销更是远超有效载荷本身。

因此卫星大规模物联网普遍倾向**免授权（Grant-Free）随机接入**。但在单颗卫星接收下，传统时隙 ALOHA 峰值吞吐率只有 $1/e \approx 0.368\text{ 包/时隙}$；即便升级到带连续干扰消除（SIC）的**不规则重复时隙 ALOHA（IRSA）**和**功率域非正交多址（NOMA）**，一旦信道负载升高或遭遇树木/地形遮挡擦除，迭代剥离图就会卡死（Stopping Set），产生居高不下的丢包率平层（Error Floor）。Recayte 与 Amatetti 发表于 *IEEE ICC 2025* 的这项研究（[arXiv:2601.00341](https://arxiv.org/abs/2601.00341v1)）抓住了现代巨型低轨星座（Mega-Constellations）的一个天然几何红利——**地面同一台终端往往同时处在 $k \ge 2$ 颗过顶卫星的共同视场内**，推导出多星空间接收分集下 NOMA-IRSA 的丢包率解析下界，并量化了终端重复发包能耗与多星覆盖之间的工程折中。

---

## 1. 协议机制：IRSA 二部图剥离 + 功率域 NOMA 捕获

设一个 MAC 帧包含 $M$ 个等长时隙，单帧内有 $U$ 台活跃地面 IoT 终端同时尝试免授权发包，定义归一化信道负载为 $G = U / M$（单位：活跃用户数/时隙）。

### 1.1 终端侧不规则重复与离散功率随机选取

每台活跃终端 $u$ 在同一帧内不只发 1 次，而是按预先优化的多项式**节点度分布（Degree Distribution）** $\Lambda(x) = \sum_{\ell=2}^{\ell_{\max}} \Lambda_\ell x^\ell$ 随机抽取副本重复次数 $\ell$（以概率 $\Lambda_\ell$ 在帧内均匀随机挑选 $\ell$ 个不同时隙发送同一数据包的副本，并在包头嵌入指向其余 $\ell - 1$ 个副本时隙位置的指针）。同时，每个副本从 $L$ 个离散发射功率档位 $\{P_1, P_2, \dots, P_L\}$ 中均匀随机抽取一档发送。

```text
MAC 帧 (M=5 个时隙)            星载/地面网关 SIC 图剥离 + NOMA 功率解调过程
┌────┬────┬────┬────┬────┐
│ S1 │ S2 │ S3 │ S4 │ S5 │
├────┼────┼────┼────┼────┤
│ u1 │    │ u1 │    │    │  u1 (度=2): S1(高功率P2), S3(低功率P1)
│ u2 │ u2 │    │ u2 │    │  u2 (度=3): S1(低功率P1), S2(孤立单包!), S4(P2)
│    │    │ u3 │ u3 │    │  u3 (度=2): S3(高功率P2), S4(低功率P1)
└────┴────┴────┴────┴────┘
  1. 先看 S2：仅含 u2 单个副本 (Singleton) ──► 直接解出 u2！顺着包内指针消去 S1 和 S4 中的 u2 干扰波形；
  2. 再看 S3：含 u3(高功率P2) + u1(低功率P1)，若 SINR >= 门限 γ (NOMA 功率捕获) ──► 先解出强信号 u3！
  3. 从 S3 减去 u3 重建波形后，S3 只剩弱信号 u1 ──► 级联解出 u1！三个碰撞用户在 5 个时隙内全部无损恢复。
```

### 1.2 NOMA-SIC 解码判据与卫星擦除信道

在任意一颗卫星接收机 $j \in \{1, \dots, k\}$ 上，每个用户链路经历独立的开关阴影/擦除信道（以概率 $\epsilon \in [0, 1)$ 发生深遮挡擦除，以概率 $1-\epsilon$ 正常到达卫星）。当多个未被擦除的副本落入同一时隙时，如果最高接收功率副本 $P_{(1)}$ 相对于同槽其余未消除副本与背景热噪声之和满足信干噪比门限 $\gamma$：

$$\text{SINR}_{(1)} = \frac{P_{(1)}}{\sigma_n^2 + \sum_{m \ge 2} P_{(m)}} \ge \gamma$$

卫星即可利用 **NOMA 功率捕获效应**率先解调出该强用户数据包，随后不仅在当前时隙通过串行干扰消除（SIC）剥离它，还利用其包头指针跨越到该用户在帧内发送的**其他所有碰撞时隙**剥离其全部孪生副本，触发多米诺骨牌式的迭代图解码（最大迭代次数 $I_{\max}$）。

---

## 2. 多卫星空间分集解析下界与手算数值算例

### 2.1 为什么多星联合丢包率需要专门推导下界？

设地面网关汇总 $k$ 颗可见 LEO 卫星各自的译码输出（只要 $k$ 颗卫星中**至少有 $1$ 颗**成功恢复出用户 $u$ 的数据包，该包即宣告投递成功）。注意不同卫星看到的是**同一群终端在同一个 MAC 帧里选出的同一组时隙位置图**（时隙拓扑空间相关），唯有各星与终端之间的阴影擦除事件（概率 $\epsilon$）和接收功率衰落相互独立，因此严格解析联合错误概率并非简单的独立乘积。

论文通过密度演化（Density Evolution, DE）追踪二部图边存活概率 $(p_i, q_i)$ 得到单星在负载 $G$ 与擦除率 $\epsilon$ 下的渐近译码失败率 $P_\epsilon(G)$。对于单颗卫星 $j$，用户 $u$ 未被解出的总概率由两部分组成——要么该星链路直接被遮挡擦除（概率 $\epsilon$），要么链路未擦除（概率 $1-\epsilon$）但在 SIC 迭代图中未能解开碰撞（概率 $P_\epsilon(G)$）：

$$\Pr[u \notin \mathcal{D}_j] = \epsilon + (1 - \epsilon)\,P_\epsilon(G)$$

由此论文推导出 $k$ 颗可见卫星协同接收时的系统级**丢包率解析下界（Packet Loss Rate Lower Bound）**：

$$\text{PLR}_B(G) = \Big[\, (1 - \epsilon)\,P_\epsilon(G) + \epsilon \,\Big]^k$$

### 2.2 最小手算算例：“多看一颗星（$k=1 \to 2$）”为什么有数量级跃变？

把真实卫星信道典型数值代进上式手算一遍，立刻能看清单星系统永远跨不过去的“擦除平层”是如何被第 $2$ 颗卫星击穿的：

设卫星仰角受林木/地形轻度遮挡的单链路擦除概率 $\epsilon = 0.05$（即单颗星有 $5\%$ 概率根本收不到某终端信号）；在中等高负载 $G = 0.8\text{ 用户/时隙}$ 下，经 NOMA-IRSA 迭代 SIC 解码后的残余冲突失败率为 $P_\epsilon(0.8) = 0.02$：
- **单卫星接收（$k = 1$）**：

    $$\text{PLR}_B^{(k=1)} = (1 - 0.05) \times 0.02 + 0.05 = 0.019 + 0.050 = \mathbf{6.90 \times 10^{-2}}\; (6.9\%)$$

    注意！哪怕把 NOMA 档位数加到无穷大、把碰撞失败率 $P_\epsilon(G)$ 优化到 $0$，单星丢包率也**死死卡在信道擦除下限 $\epsilon = 5.0\%$ 降不下去**！
- **双卫星同时可见（$k = 2$，仅多出 $1$ 颗过顶卫星）**：

    $$\text{PLR}_B^{(k=2)} = (0.069)^2 \approx \mathbf{4.76 \times 10^{-3}}\; (0.48\%)$$

    终端侧**一毫瓦发射功率都没多花、一个额外副本都没多发**，仅仅因为天空中多了第 $2$ 颗可见卫星做独立擦除分集，系统丢包率直接从 $6.9\%$ 暴降超过 **$14$ 倍**至 $0.48\%$！
- **三卫星同时可见（$k = 3$）**：

    $$\text{PLR}_B^{(k=3)} = (0.069)^3 \approx \mathbf{3.29 \times 10^{-4}}\; (0.033\%)$$

    丢包率进一步压入 $10^{-4}$ 工业高可靠区间。

---

## 3. 原论文核心实验结论与能耗—可靠性折中

论文在考虑真实卫星信道损伤条件下系统对比了不同可见卫星数 $k$、信道负载 $G$ 与终端能耗开销：

1. **“单颗额外卫星效应（One Extra Satellite Effect）”收益最陡峭**：从 $k=1$ 升级到 $k=2$ 带来了全场跨度最大的可靠性跃升与稳定吞吐区扩展——不仅把低负载区的擦除错误平层压低数个数量级，还推迟了高负载区（$G > 1$）SIC 瀑布区崩溃拐点的到来。
2. **用空间接收分集换取终端省电（降低重复度 $\bar{\ell}$）**：
    在 IRSA 与 NOMA 中，终端每多发一个重复副本或每选一次高功率档位，都在直接消耗宝贵的电池电量（终端总发射能耗正比于平均重复度 $\bar{\ell} = \sum_\ell \ell \Lambda_\ell$ 与平均功率 $\bar{P}$ 之积）。论文分析证明：在多星覆盖（$k \ge 2$）条件下，终端完全**不必采用激进的高重复度分布或悬殊功率档位**，用更低的平均重复次数就能达到单星高功耗方案无法企及的低丢包率，把复杂度和代价从“海量廉价地面电池终端”转移到了“星座网络侧”。

---

## 4. 真实工程局限与 NTN 部署硬边界

将 NOMA-IRSA 搬上真实低轨星座（如 3GPP IoT-NTN 演进系统）时，必须正视论文理想化模型之外的四处物理与系统摩擦：

1. **星间大时差导致的“帧与时隙失步”难题（最致命物理约束）**：
    模型默认同一地面终端发出的时隙帧在所有 $k$ 颗可见卫星上都整齐落在时隙边界内。现实中，终端到两颗不同轨道位置 LEO 卫星的斜距差极易达到 $300 \sim 600\text{ km}$，对应电磁波传播时延差 $\Delta \tau = \Delta d / c \approx \mathbf{1 \sim 2\text{ ms}}$！终端发信号时只能针对其中**一颗主锚点卫星**做定时提前（Timing Advance, TA）和多普勒频偏预补偿；到达第二颗副卫星时必然出现跨时隙错位与数十 kHz 残余频偏，副卫星必须改用异步无时隙 SIC（如 Contention Resolution Diversity Slotted ALOHA 的异步变体 ACRDA）并承担高昂的盲频偏搜索算力。
2. **非理想信道相位/幅度估计残差累积（SIC Error Propagation）**：
    完美剥离已解调副本要求接收机精确重构该信号在碰撞时隙的复基带波形（幅度、载波相位、符号定时与残余多普勒）。低信噪比卫星链路上哪怕留下 $5\%\sim 10\%$ 的波形重构残差，在剥离 2–3 层副本后残余干扰就会淹没底层弱功率 NOMA 信号。
3. **终端功放峰均比与动态范围开销**：
    功率域 NOMA 要求终端在多档离散发射功率间大幅切换（例如拉出 $6 \sim 10\text{ dB}$ 功率差才能满足捕获门限 $\gamma$）。对于靠纽扣/亚安时锂亚电池撑十年的低成本卫星 IoT 模组，高功率档位会迫使片上射频功放（PA）工作在低效率回退区或引发电池瞬时大电流压降。
4. **馈电回传与星间链路（ISL）带宽代价**：
    如果多颗透明转发（Bent-pipe）卫星在星上不具备再生译码能力，就必须把未解调的碰撞原始基带 IQ 采样流全量回传到同一个地面信关站联合做 SIC，回传带宽开销巨大；只有具备**星上再生基带处理载荷（On-Board Processing）**、各自在星上解完数据包再只传成功包 ID 的新一代卫星才具备商业可行性。

## 参考文献

[1] E. Recayte and C. Amatetti, "Multi-Satellite NOMA-Irregular Repetition Slotted ALOHA for IoT Networks," in *Proc. IEEE International Conference on Communications (ICC)*, 2025 / arXiv:2601.00341v1, 2026. DOI: 10.1109/ICC52391.2025.11160766.
[2] G. Liva, "Graph-Based Analysis and Optimization of Contention Resolution Diversity Slotted ALOHA," *IEEE Transactions on Communications*, vol. 59, no. 2, pp. 477–487, 2011.
[3] O. del Rio Herrero and R. De Gaudenzi, "High Efficiency Satellite Multiple Access Scheme for Signaling and Short Data Burst Transmission," *IEEE Transactions on Aerospace and Electronic Systems*, vol. 48, no. 4, pp. 2961–2989, 2012.
