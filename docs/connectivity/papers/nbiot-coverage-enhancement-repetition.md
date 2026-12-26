---
schema_version: '1.0'
id: nbiot-coverage-enhancement-repetition
title: NB-IoT覆盖增强重复传输机制分析
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - nb-iot-deployment
  - lte-cat-m1-vs-nbiot
tags:
  - NB-IoT
  - 覆盖增强
  - 重复传输
  - MCL
  - CE-Level
  - Chase合并
  - 链路预算
---
# NB-IoT覆盖增强重复传输机制分析

当智能水表被安装在地下 $1.5\text{ m}$ 深的潮湿砖混管井内、头顶还盖着一层厚达 $25\text{ mm}$ 的球墨铸铁井盖时，单是铸铁井盖与井壁掠射损耗就会吃掉 $25\sim 35\text{ dB}$ 电磁波能量，使基站与终端天线端口间的总路径耦合损耗飙升至 **$155\sim 164\text{ dB}$**。此时终端受法规和单节锂电池限制，发射功率被死死封顶在 $+23\text{ dBm}$（$200\text{ mW}$）；到达基站天线口的微弱上行信号低至 **$-141\text{ dBm}$**，即使在 $3.75\text{ kHz}$ 超窄带下，依然比基站接收机热噪声底（$-133.26\text{ dBm}$）还要低 **$7.7\text{ dB}$**！

在单次发射功率无法提高、带宽已缩至物理极限的前提下，把淹没在噪声底以下 $-7\sim -15\text{ dB}$ 的信号捞出来的唯一信息论武器，就是**用时间换信噪比——重复传输（Repetition Transmission）与接收端软比特合并**。但“重复 $N$ 次”绝非免费的午餐：晶振残余频偏会让相干合并增益在毫秒级外迅速打折饱和，而成百上千次的重复更会让单台井底终端的能耗暴涨数十倍、直接吞干整个扇区的时频容量。

---

## 1. 覆盖增强等级（CE Level）状态机与全信道重复参数体系

如果让小区里所有水表不分青红皂白一律重复 128 次，窗台边信号极好的表计也会在几周内烧干电池。为此，3GPP TS 36.321 与 TS 36.331 设计了 **3 级覆盖增强（Coverage Enhancement Level：CE Level 0、CE Level 1、CE Level 2）** 自适应分级机制。

### 1.1 基于 NRSRP 门限的接入分级与攀升闭环

基站在系统广播块 `SIB2-NB` 的 `nprach-ParametersList` 中下发两个窄带参考信号接收功率（NRSRP）判决门限（例如 $P_{\text{th1}} = -115\text{ dBm}$，$P_{\text{th2}} = -128\text{ dBm}$），并为每个 CE 等级划分独立的随机接入子载波池与前导码重复次数：

```text
终端开机同步 NPSS/NSSS ──► 测量下行锚点 NRSRP ──► 对比 SIB2-NB 广播门限 (例: -115 / -128 dBm)
                                                      │
         ┌────────────────────────────────────────────┼────────────────────────────────────────────┐
         ▼ NRSRP ≥ -115 dBm                           ▼ -128 ≤ NRSRP < -115 dBm                    ▼ NRSRP < -128 dBm
   [CE Level 0: 正常覆盖]                       [CE Level 1: 中度遮挡]                       [CE Level 2: 极端深覆盖]
   MCL ≈ 144 dB                                 MCL ≈ 154 dB                                 MCL ≤ 164 dB
   NPRACH 重复: 1 ~ 2 次                        NPRACH 重复: 4 ~ 16 次                       NPRACH 重复: 32 ~ 128 次
         │                                            │                                            │
         └─► 若尝试 maxNumPreambleAttemptCE 次无响应 ─┴─► 自动向更高一级 CE 攀升重试! ─────────────┘
```

一旦终端以某个 CE 等级发起 `NPRACH` 并被基站捕获，基站便根据该等级绑定对应的 `NPDCCH` 搜索空间最大重复次数 $R_{\max}$，并在下行控制信息（DCI Format N0/N1）中显式动态指定本次上行或下行数据块的精确重复次数 $N_{\text{rep}}$：

| 物理信道 | 承载核心内容 | 3GPP TS 36.211 / 36.213 允许的重复次数集合 $N_{\text{rep}}$ | 交织与跳频颗粒度 |
|---|---|---|---|
| **`NPRACH`** | 随机接入前导码（4 符号组单音跳频） | $\{1, 2, 4, 8, 16, 32, 64, 128\}$ | 每组 $5.6\text{ ms}$（Format 0）或 $6.4\text{ ms}$（Format 1），组间伪随机两级跳频 |
| **`NPDCCH`** | 上下行调度授权 DCI N0 / N1 / N2 | $\{1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048\}$ | 按子帧连续重复（扣除 NPSS/NSSS/NPBCH/SIB1-NB 占用的子帧） |
| **`NPDSCH`** | 下行用户数据与 SIB 系统广播 | $\{1, 2, 4, 8, 16, 32, 64, 128, 192, 256, 384, 512, 768, 1024, 1536, 2048\}$ | 每 $\min(N_{\text{rep}}, 4)$ 个子帧循环重复同一符号块，防长周期信道漂移 |
| **`NPUSCH` Fmt 1** | 上行用户数据块（最大 TBS $1000/2536\text{ bits}$） | $\{1, 2, 4, 8, 16, 32, 64, 128\}$ | 以**资源单元（RU）**为底座，内部按 $N_{\text{slots}}^{\text{UL}}$ 时隙分块循环重复 |
| **`NPUSCH` Fmt 2** | 上行 HARQ ACK/NACK（1 比特指示） | $\{1, 2, 4, 8, 16, 32, 64, 128\}$ | 单音 4 时隙（$15\text{ kHz}$ 为 $2\text{ ms}$；$3.75\text{ kHz}$ 为 $8\text{ ms}$）为基础单元重复 |

注意上行 `NPUSCH Format 1` 的基本时间账单单位不是 $1\text{ ms}$ 子帧，而是 **资源单元（Resource Unit, RU）**（TS 36.211 Table 10.1.2.3-1）：
- $15\text{ kHz}$ 12 音（占满 $180\text{ kHz}$）：$1\text{ RU} = 2\text{ slots} = \mathbf{1\text{ ms}}$；
- $15\text{ kHz}$ 6 音 / 3 音 / 1 音：$1\text{ RU}$ 分别为 **$2\text{ ms}$ / $4\text{ ms}$ / $8\text{ ms}$**；
- **$3.75\text{ kHz}$ 单音**：$1\text{ RU} = 16\text{ slots} \times 2\text{ ms} = \mathbf{32\text{ ms}}$！若一个传输块分配 $4\text{ RUs}$ 且重复 $N_{\text{rep}} = 64$ 次，光这一包上行数据就要不间断发射 $4 \times 32\text{ ms} \times 64 = \mathbf{8.192\text{ 秒}}$！

---

## 2. 合并增益数学推演：理想 Chase 合并 vs 晶振频偏非相干折损

为什么工程实测中把重复次数从 $1$ 加到 $128$ 次，永远拿不到理论上的 $10\log_{10}(128) = 21.07\text{ dB}$ 增益，到最后甚至出现严重的**边际增益饱和**？我们直接写出基带接收机的信号模型来算清这笔物理折损账。

### 2.1 理想全相干合并（Ideal Coherent Chase Combining）

NB-IoT 重复传输采用相同的编码冗余版本（固定 `RV0`，或少量循环冗余），属于典型的 **Chase 合并**。设发射复符号为 $x$（$\mathbb{E}[\lvert x \rvert^2] = 1$），单次接收采样为 $y_k = h_k x + w_k$（$k = 1,\dots,N_{\text{rep}}$），其中加性高斯白噪声 $w_k \sim \mathcal{CN}(0, \sigma_w^2)$ 相互独立，单次输入信噪比为 $\text{SNR}_1 = \frac{\lvert h \rvert^2}{\sigma_w^2}$。

若在全部 $N_{\text{rep}}$ 次重复跨越的数秒时间内，信道复增益 $h_k \equiv h$ 完全恒定、且收发两端本振**零频偏、零相位漂移**，接收机可直接做同相相干累加 $z = \sum_{k=1}^{N_{\text{rep}}} h^* y_k = N_{\text{rep}}\lvert h \rvert^2 x + \sum_{k=1}^{N_{\text{rep}}} h^* w_k$。此时有用信号幅度按 $N_{\text{rep}}$ 线性相加（功率变为 $N_{\text{rep}}^2$ 倍），独立噪声功率按 $N_{\text{rep}}$ 倍相加，合并后信噪比为：

$$\text{SNR}_{\text{coh}} = \frac{\left(N_{\text{rep}} \lvert h \rvert^2\right)^2}{N_{\text{rep}} \lvert h \rvert^2 \sigma_w^2} = N_{\text{rep}} \cdot \text{SNR}_1 \quad \Longrightarrow \quad \Delta G_{\text{ideal}} = 10\log_{10}(N_{\text{rep}})\text{ [dB]}$$

### 2.2 残余载波频偏（CFO）相位旋转与分段非相干平方律损失

真实水表模组为了控成本，普遍采用普通温补晶振（TCXO）或晶体，锁定下行 `NPSS/NSSS` 后仍存在 **$0.05\sim 0.15\text{ ppm}$ 的残余载波频偏 $\Delta f_{\text{res}}$**。在 $f_c = 900\text{ MHz}$ 频段，$0.1\text{ ppm}$ 频偏即为 **$\Delta f_{\text{res}} = 90\text{ Hz}$**！

如果在时长 $T_{\text{coh}}$ 内强行不重估相位直接做相干积分，连续旋转的相位因子 $e^{j 2\pi \Delta f_{\text{res}} t}$ 会造成严酷的 $\text{sinc}$ 包络相消衰减：

$$\eta_{\text{CFO}}(T_{\text{coh}}) = \left\lvert \frac{1}{T_{\text{coh}}} \int_0^{T_{\text{coh}}} e^{j 2\pi \Delta f_{\text{res}} t}\,dt \right\rvert^2 = \text{sinc}^2\!\left(\Delta f_{\text{res}} T_{\text{coh}}\right) = \left(\frac{\sin(\pi \Delta f_{\text{res}} T_{\text{coh}})}{\pi \Delta f_{\text{res}} T_{\text{coh}}}\right)^2$$

代入 $\Delta f_{\text{res}} = 90\text{ Hz}$ 一算便知要害：只要相干积分时间拉长到 **$T_{\text{coh}} = 5.5\text{ ms}$**，$\Delta f_{\text{res}} T_{\text{coh}} \approx 0.5$，幅度功率衰减就高达 $\text{sinc}^2(0.5) = (2/\pi)^2 \approx 0.405$（**白白损失 $-3.9\text{ dB}$**）；若拉到 $T_{\text{coh}} = 11.1\text{ ms}$，信号干脆**正负抵消归零**！

因此，物理层基带**绝对不能跨越几十毫秒做单段全相干累加**（这也是 TS 36.211 规定 `NPUSCH` 每 $2$ 或 $4$ 个时隙就打断交替循环重复的根本原因！）。接收机必须把 $N_{\text{rep}}$ 次重复切成 $M = N_{\text{rep}} / N_c$ 个短相干块（每块长仅数毫秒，内部含 $N_c$ 次相干累加并独立依靠 `DMRS/NRS` 估计信道 $\hat{h}_m$），块与块之间再做对数似然比（LLR）软合并。但在深覆盖极低信噪比区（$\text{SNR}_1 = -10\text{ dB} = 0.1$），短块内的信道估计值 $\hat{h}_m = h_m + e_m$ 本身被强噪声污染（估计误差方差 $\sigma_e^2 \propto \frac{\sigma_w^2}{N_{\text{pilot}}}$）。用带噪信道估计 $\hat{h}_m^*$ 去解调带噪数据 $y_m$ 时，“噪声乘噪声”项 $\hat{e}_m^* w_m$ 会引发著名的**非相干平方律损失（Square-Law Combining Loss）**，有效合并信噪比退化为：

$$\text{SNR}_{\text{eff}} \approx \frac{M \cdot (N_c\,\text{SNR}_1)^2}{(N_c\,\text{SNR}_1)\left(1 + \frac{1}{\kappa_{\text{pilot}}}\right) + \frac{1}{\kappa_{\text{pilot}}}}$$

式中 $\kappa_{\text{pilot}}$ 为块内导频能量对单次符号噪声的等效滤波倍数。当块内信噪比 $N_c\,\text{SNR}_1 \ll 1$ 时，$\text{SNR}_{\text{eff}}$ 随块数 $M$ 仅按 **$\sqrt{M}$**（即 **$5\log_{10} M\text{ dB}$**，而非 $10\log_{10} M\text{ dB}$）缓慢爬升！

代入一组典型深覆盖实参（单次输入 $\text{SNR}_1 = -10\text{ dB} = 0.1$，单相干块合并 $N_c = 4$ 次、导频跨时隙滤波因子 $\kappa_{\text{pilot}} = 2.5$）手算对比理论值与真实增益：

| 重复次数 $N_{\text{rep}}$ | 分段结构 ($N_c \times M$) | 理想全相干增益 $10\log_{10} N_{\text{rep}}$ | 含信道估计误差与残余频偏的实得增益 | 累积折损差距 | 单次翻倍带来的边际净收益 |
|---|---|---|---|---|---|
| **$1$** | $1 \times 1$ | $0.00\text{ dB}$ | $0.00\text{ dB}$ | $0.0\text{ dB}$ | — |
| **$4$** | $4 \times 1$ | $+6.02\text{ dB}$ | **$+4.95\text{ dB}$** | $-1.07\text{ dB}$ | $+4.95\text{ dB}$ |
| **$16$** | $4 \times 4$ | $+12.04\text{ dB}$ | **$+9.82\text{ dB}$** | $-2.22\text{ dB}$ | $+2.4\text{ dB}$ / 每次翻倍 |
| **$64$** | $4 \times 16$ | $+18.06\text{ dB}$ | **$+14.55\text{ dB}$** | **$-3.51\text{ dB}$** | $+2.3\text{ dB}$ / 每次翻倍 |
| **$128$** | $4 \times 32$ | $+21.07\text{ dB}$ | **$+16.85\text{ dB}$** | **$-4.22\text{ dB}$** | **空口时间翻倍仅多换回 $+2.3\text{ dB}$！** |

---

## 3. 空口资源与电池吞噬账本：1 只 CE2 水表 = 512 只 CE0 水表

把重复机制放回小区多用户调度视角，可以算出一笔令网络规划工程师触目惊心的时频吞噬账。

设两只智能水表都要向云端发送一包 **$100\text{ Bytes}$（$800\text{ bits}$，加上 CRC 与 MAC 头取标准 `TBS = 1000 bits`）** 的上行抄表报文：
1. **水表甲（安装在地面楼道窗边，CE Level 0，$\text{MCL} = 135\text{ dB}$）**：
   - 基站调度器通过 $N_{\text{rep}}=1$ 的 `NPDCCH`（$1\text{ ms}$）分配 **$15\text{ kHz}$ 12 音满带宽模式**，$I_{\text{TBS}}=12, I_{\text{RU}}=2$（占用 $4\text{ RUs}$，每 RU 长 $1\text{ ms}$），重复次数 **$N_{\text{rep}} = 1$**；
   - `NPUSCH` 实际发射时长：$T_{\text{TX,CE0}} = 4 \times 1\text{ ms} \times 1 = \mathbf{4.0\text{ ms}}$（占满 12 个 $15\text{ kHz}$ 子载波，时频面积 $= 4\text{ ms} \times 180\text{ kHz} = \mathbf{720\text{ Hz}\cdot\text{s}}$）；
   - 发射期消耗电池电荷（$I_{\text{TX}} = 220\text{ mA}$）：$Q_{\text{TX,CE0}} = 220\text{ mA} \times 0.004\text{ s} = \mathbf{0.88\text{ mC}}$。
2. **水表乙（安装在深层铸铁井底，CE Level 2，$\text{MCL} = 163\text{ dB}$）**：
   - 基站为压低噪声底，切换为 **$3.75\text{ kHz}$ 单音模式**，且为降码率取 $I_{\text{RU}}=3$（占用 $6\text{ RUs}$，每 RU 长 **$32\text{ ms}$**），分配重复次数 **$N_{\text{rep}} = 64$**；
   - `NPUSCH` 连续不间断发射时长：

$$T_{\text{TX,CE2}} = 6\text{ RUs} \times 32\text{ ms/RU} \times 64 = \mathbf{12,288\text{ ms}} \approx \mathbf{12.29\text{ 秒}}$$

   - 即使按频谱宽度折算（$3.75\text{ kHz}$ 占 $180\text{ kHz}$ 的 $1/48$），其占用的绝对时频面积高达 $12.288\text{ s} \times 3.75\text{ kHz} = \mathbf{46,080\text{ Hz}\cdot\text{s}}$——**足足是窗边水表甲的 $64\text{ 倍}$**；若计入配套的 $N_{\text{rep}}=64$ `NPRACH`（约 $0.4\text{ s}$）与两次 $N_{\text{rep}}=256$ 的全带宽 `NPDCCH`（占满 $180\text{ kHz}$ 达 $0.51\text{ s}$），**单只 CE2 水表一次上报吃掉的小区总调度资源相当于 $400\sim 550$ 只 CE0 水表**！
   - 发射期消耗电池电荷：$Q_{\text{TX,CE2}} = 220\text{ mA} \times 12.288\text{ s} = \mathbf{2,703\text{ mC}}$（**高达水表甲发射耗电的 $3072\text{ 倍}$**！）。

---

## 4. 真实失效边界与工程调优铁律

1. **地下完全静止信道丧失“时间分集”，深衰落零点堆重复也救不活**：
   移动通信教科书常说“拉长传输时间能获得时间分集对抗瑞利快衰落”。但深埋地下的水表与头顶宏站之间全是钢筋水泥静态反射体，多普勒相干时间长达**数分钟甚至数小时**！如果水表天线恰好落在多径干涉相消驻波零点（深衰落凹坑深达 $-20\text{ dB}$），在 $12\text{ s}$ 重复周期内信道根本没有任何变化，堆满 $128$ 次重复依然解不出码。现场施工时将天线位置平移半个波长（$900\text{ MHz}$ 下仅 **$\lambda/2 \approx 16.7\text{ cm}$**），往往就能跳出驻波零点凭空找回 $10\sim 15\text{ dB}$ 信噪比。
2. **CE 等级“只升不降”固件黏滞陷阱**：
   一辆环卫洒水车临时停在井盖上方挡住信号 $5\text{ 分钟}$，水表恰好在此刻唤醒，因接入失败自动攀升至 **CE Level 2**。许多劣质模组固件或应用逻辑在恢复连接后将上次成功的 CE 等级缓存死锁，或者在 `RRC Release` 前未随最新 `NRSRP` 回退——导致洒水车开走后的未来三年里，这只原本处于 CE0 的水表每天都在傻傻按 $64$ 次重复狂烧电池！固件必须确保每次从 PSM 唤醒发起 `NPRACH` 前**重新实测最新下行 `NRSRP` 重新定级**。
3. **$12\text{ 秒}$ 连续满功率发射诱发低温锂电钝化膜欠压复位**：
   单次 $4\text{ ms}$ 的 CE0 发射靠板上电容储能就能撑过去；而 CE2 连续 **$12.3\text{ s}$** 抽走 $220\text{ mA}$ 恒定大电流，任何微法级滤波电容都会在头 $5\text{ ms}$ 放空，后续全靠电池化学反应硬扛。在北方冬季 $-15^\circ\text{C}$ 井下，未并联混合层电容（HLC/脉冲超级电容）的单节 $\text{Li-SOCl}_2$ 能量型电池会在发射第 $3\sim 5\text{ 秒}$ 跌破 $2.7\text{ V}$ 发生复位，陷入“唤醒 $\to$ 发到一半掉电重启 $\to$ 再唤醒重发”的死亡循环，几天内彻底抽干整节电池。

## 参考文献

[1] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); Physical channels and modulation," Technical Specification TS 36.211, V17.4.0, 2023.
[2] 3GPP, "Evolved Universal Terrestrial Radio Access (E-UTRA); Physical layer procedures," Technical Specification TS 36.213, V17.5.0, 2023.
[3] A. Adhikary, X. Lin, and Y.-P. E. Wang, "Performance Evaluation of NB-IoT Coverage," in *Proc. IEEE 84th Vehicular Technology Conference (VTC-Fall)*, Montreal, QC, Canada, Sept. 2016, pp. 1–5.
[4] O. Liberg, M. Sundberg, Y.-P. E. Wang, J. Bergman, J. Sachs, and G. Wikström, *Cellular Internet of Things: From Massive Deployments to Critical 5G Applications*, 2nd ed. London, U.K.: Academic Press, 2020.
[5] C. Yu, L. Yu, Y. Wu, Y. He, and Q. Lu, "Uplink Scheduling and Link Adaptation for Narrowband Internet of Things Systems," *IEEE Access*, vol. 5, pp. 1724–1734, 2017.
[6] R. Sinha, Y. Wei, and S.-H. Hwang, "A Survey on LPWA Technology: LoRa and NB-IoT," *ICT Express*, vol. 3, no. 1, pp. 14–21, Mar. 2017.
