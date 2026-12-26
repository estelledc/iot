---
schema_version: '1.0'
id: lora-vs-sigfox-vs-nbiot
title: LoRa/Sigfox/NB-IoT LPWAN技术全面对比
layer: 2
content_type: comparison
difficulty: beginner
reading_time: 16
prerequisites:
  - lpwan-comparison
tags:
  - LPWAN
  - LoRaWAN
  - Sigfox
  - NB-IoT
  - 技术选型
  - 总拥有成本
  - 双向通信
---
# LoRa/Sigfox/NB-IoT LPWAN技术全面对比

给分布式水气表、农田土壤探针或跨市物流周转箱选定无线通信底座时，硬件架构师经常面对三份看似都能满足“电池用 5 年、传输数公里”的芯片方案：**LoRa/LoRaWAN**、**Sigfox（0G 超窄带）** 与 **3GPP NB-IoT**。如果只比纸面最大耦合损耗（$154\sim 164\text{ dB}$），三者几乎处于同一梯队；但一旦进入量产交付，选错路线的代价往往是毁灭性的——选了 Sigfox 却发现无法给现场带 Bug 的固件做空中升级（OTA），选了 NB-IoT 却在没有蜂窝基站的偏远矿区彻底失联，或者在深层地下室因为重传功耗把锂电池在半年内抽干。

这三种主流低功耗广域网（LPWAN）的本质分歧，在于它们在**频谱所有权（免许可 ISM vs 运营商授权频谱）**、**物理层抗噪路径（宽带啁啾扩频 vs 百赫兹超窄带 vs 窄带正交调度重传）**以及**网络主权与成本结构（自建 CAPEX vs 订阅 OPEX）**上做出了截然相反的工程切割。

---

## 1. 物理层波形与协议栈开销解剖：10 字节业务数据在空口到底发了什么？

决定终端单包耗电量、双向控制能力与抗干扰底线的，是物理层信号带宽与协议栈握手开销。我们先看同样发送 **10 字节传感器净荷（Application Payload）** 时，三套协议在空口上的真实帧结构与握手动作对比：

```text
1) Sigfox UNB 上行（无连接，单帧固定极窄带盲发 3 次频分跳变）：
   +----------+-----------+----------+---------------+---------+---------+
   | Preamble | FrameSync | DevID    | App Payload   | AuthMAC | FCS CRC |  × 连续 3 个随机微频点
   |  (19 b)  |  (13 b)   | (32 b/4B)| (0~96 b/12 B) | (16~40b)| (16 b)  |    (100 Hz DBPSK, ~2.0s/次)
   +----------+-----------+----------+---------------+---------+---------+

2) LoRaWAN Class A 上行（OTAA 入网一次后，无连接纯 ALOHA 即发即睡）：
   +-----------------+------------+---------+------+-------+---------------+---------+---------+
   | CSS Preamble    | PHDR+CRC   | MHDR    |DevAdr|FCtrl+ | App Payload   | AES MIC | PHY CRC |
   | (8+4.25 symbols)| (显式头)   | (1 B)   |(4 B) |FCnt(4)| (10 B 加密)   | (4 B)   | (2 B)   |
   +-----------------+------------+---------+------+-------+---------------+---------+---------+
   (总 PHYPayload = 23 B；SF7/125kHz 仅需 61.7 ms，SF12/125kHz 需 1482.8 ms；发完 1s/2s 开短窗即休眠)

3) NB-IoT 上行（3GPP Rel-13/14 同步蜂窝调度，从 PSM 深睡唤醒发送）：
   [扫频同步 NPSS/NSSS] ──► [NPRACH 随机接入前导] ──► [收 RAR 上行授权] ──► [NPUSCH 发送 UDP/CoAP+IP/Non-IP]
   ──► [等待基站 HARQ ACK 与 RRC 释放定时器 (Inactivity Timer 2~10s)] ──► [进入 eDRX / PSM 深睡]
```

### 1.1 三大路线核心技术指标严格对照表

基于 LoRa Alliance *TS001-1.0.4 / RP002-1.0.4*、Sigfox *Device Radio Specifications* 与 3GPP *TR 45.820 / TS 36.211 (Rel-13/14)* 标准参数横向对比如下：

| 核心技术维度 | LoRa / LoRaWAN | Sigfox (0G Network) | NB-IoT (3GPP Cat-NB1 / NB2) |
|---|---|---|---|
| **工作频谱性质** | 免许可 Sub-GHz ISM（EU868 / US915 / CN470 / AS923） | 免许可 Sub-GHz ISM（EU 868.13 MHz / US 902.2 MHz 等） | **运营商授权蜂窝频段**（如 B8 900 MHz / B5 850 MHz / B20 800 MHz） |
| **物理层调制波形** | **CSS 啁啾扩频**（Semtech 专利 IP 生态） | **UNB 超窄带**：上行 DBPSK，下行 GFSK | 下行 OFDMA（$15\text{ kHz}$ 子载波），上行 **SC-FDMA**（$3.75 / 15\text{ kHz}$） |
| **单信道占用带宽** | $125\text{ kHz}$（主）/ $250\text{ kHz}$ / $500\text{ kHz}$ | **$100\text{ Hz}$**（RC1 欧区）/ $600\text{ Hz}$（RC2 美区） | **$180\text{ kHz}$**（有效占用，保护带共 $200\text{ kHz}$ PRB） |
| **物理层峰值速率** | $293\text{ bps}$（SF12）～ $5.47\text{ kbps}$（SF7，$125\text{ kHz}$）；FSK 档 $50\text{ kbps}$ | **$100\text{ bps}$**（RC1）/ $600\text{ bps}$（RC2） | Cat-NB1：上行 $\sim 62.5\text{ kbps}$ / 下行 $26\text{ kbps}$；Cat-NB2 破 $120\text{ kbps}$ |
| **单帧最大应用净荷** | **51 B ～ 242 B**（随区域与 SF 动态收缩，US915 DR0 仅 11 B） | **上行硬上限 12 B，下行硬上限 8 B** | **1600 B**（PDCP 层 MTU，天然承载标准 IPv6/UDP/CoAP/DTLS） |
| **每日发包配额与法规上限** | 受区域占空比（如 EU868 $1\%$ 约 $655\sim 15271$ 包/天）限制，私网无条数硬锁 | **上行最多 140 条/天，下行最多 4 条/天**（协议与占空比双重锁死） | 无免许可占空比限制，仅受运营商资费套餐流量包约束 |
| **最大耦合损耗（MCL）** | 约 **$154\sim 157\text{ dB}$**（$+14\sim +17\text{ dBm}$ TX，$-137\text{ dBm}$ RX） | 约 **$158\sim 162\text{ dB}$**（$+14\sim +22\text{ dBm}$ TX，$-142\text{ dBm}$ RX） | **$164\text{ dB}$**（$+23\text{ dBm}$ TX，基站高增益天线 + 最多 128 次重传合并） |
| **双向控制与固件 OTA** | Class A 随上行捎带；**Class C + 组播 FUOTA** 可升百 KB 差分包 | **仅终端上行请求时被动拉取 8 B 下行**，彻底无法做固件 OTA | **完整双向调度 + HARQ 重传**，支持全量差分固件单播/SC-PTM 升级 |
| **建网主权与商业主体** | **可 100% 私有化部署**（网关+开源 ChirpStack），数据不出园区 | 依赖当地独家 0G 运营商（母公司 2022 年破产重组由 **UnaBiz** 接管） | 依赖电信运营商基站与核心网（需插 SIM / 贴片 eSIM 卡） |

---

## 2. 双向控制、功耗剖面与“单包毫焦耳能量账”对比

为什么很多宣称“10 年免换电池”的方案在现场撑不过 2 年？因为不同协议的**能量消耗结构**完全不同——不能只看微安级睡眠电流，必须核算**每次上报全流程消耗的电荷量（毫库仑 $\text{mC}$ 或焦耳 $\text{J}$）**！

### 2.1 单次上报电荷消耗不跳步手算（以 $3.6\text{ V}$ $\text{Li-SOCl}_2$ 电池发送 10 字节净荷为例）

我们把三款代表性量产模组在**中等信号覆盖（室内窗边，约 $142\text{ dB}$ 路径损耗）**下发送一帧 10 字节净荷的电流-时间积分逐项算清：

1. **LoRaWAN（Semtech SX1262 模组，`SF9 / 125 kHz`，$\text{ToA} = 205.8\text{ ms}$，$+14\text{ dBm}$ 发射电流 $45\text{ mA}$，无确认上行）**：
   - MCU 采样与组包唤醒：$5\text{ mA} \times 0.02\text{ s} = 0.10\text{ mC}$；
   - 射频发射阶段：$45\text{ mA} \times 0.2058\text{ s} = 9.26\text{ mC}$；
   - 1 秒与 2 秒后打开 `RX1`/`RX2` 短前导检测（无下行时 CAD/符号超时即关，各开 $15\text{ ms}$，接收电流 $5.5\text{ mA}$）：$5.5\text{ mA} \times 0.03\text{ s} = 0.17\text{ mC}$；
   - **单次上报总电荷**：$Q_{\text{LoRa, SF9}} \approx \mathbf{9.53\text{ mC}}$（若近距离 ADR 降至 `SF7`，仅需 **$3.1\text{ mC}$**；若地下室恶化至 `SF12` $1.48\text{ s}$，升至 **$67.0\text{ mC}$**）。

2. **Sigfox（RC1 欧区 $100\text{ bps}$，$+14\text{ dBm}$ 发射电流 $45\text{ mA}$，连发 3 帧以换取频分时间分集）**：
   - 10 字节净荷对应 Sigfox 满帧约 $208\text{ bits}$，单帧发射时长 $2.08\text{ s}$；协议默认连发 3 次（总发射时长高达 **$6.24\text{ s}$**！）：
   - 射频发射阶段：$45\text{ mA} \times 6.24\text{ s} = \mathbf{280.8\text{ mC}}$（若只发 1 次非冗余短状态位，约 $55\sim 95\text{ mC}$；若请求下行，还需额外开启长达数秒至数十秒的接收等待窗口，再耗 $80\sim 150\text{ mC}$）。
   - 这揭示了一个反直觉事实：**虽然 Sigfox 硬件极简，但由于 $100\text{ bps}$ 超低速率叠加强制 3 次重发，其单包空口发射时间比 `SF9` LoRa 长 30 倍！Sigfox 只有在“每天只发 1～2 包”的极低频次下才能维持长续航**。

3. **NB-IoT（3GPP Rel-14 模组如 BC260Y / SARA-R4，$+23\text{ dBm}$ 发射电流 $220\text{ mA}$，接收/空闲监听电流 $45\text{ mA}$，开启 PSM + RAI 快速释放）**：
   - 从 PSM 深睡唤醒、下行同步与 NPRACH 随机接入握手：平均电流 $65\text{ mA} \times 0.6\text{ s} = 39.0\text{ mC}$；
   - NPUSCH 上行发送 UDP/CoAP 包（CE Level 0 良好覆盖约 $0.1\text{ s}$；中等覆盖 CE Level 1 重传 8 次约 $0.45\text{ s}$）：$220\text{ mA} \times 0.45\text{ s} = 99.0\text{ mC}$；
   - **尾部监听陷阱（RRC Inactivity Tail）**：如果终端和应用服务器**没有启用 Rel-14 RAI（Release Assistance Indicator，告知基站“发完这包无需回包，立刻释放 RRC 连接”）**，终端被迫在连接态干等 $10\text{ s}$ 释放定时器：$45\text{ mA} \times 10\text{ s} = \mathbf{450.0\text{ mC}}$！若正确启用 RAI（尾部压缩至 $0.3\text{ s}$）：$45\text{ mA} \times 0.3\text{ s} = 13.5\text{ mC}$；
   - **单次上报总电荷**：启用 RAI 时 $Q_{\text{NB, CE1}} \approx \mathbf{151.5\text{ mC}}$；未启用 RAI 时高达 **$588\text{ mC}$**（若跌入地下室 CE Level 2 触发 64～128 次重传，单包电荷甚至突破 **$1500\sim 2500\text{ mC}$**）！

结论清晰可核对：**每 15 分钟上报一次的高频传感，LoRaWAN（`SF7`～`SF9`）的单包能耗比 NB-IoT 低一个数量级以上；而一天只上报 1 次的深井表计，NB-IoT 每天耗电 $151.5\text{ mC} = 0.042\text{ mAh}$，一颗 $8500\text{ mAh}$ C 型锂亚电池（扣除自放电按 $70\%$ 可用容量 $5950\text{ mAh}$ 计）依然能轻松支撑 10 年以上**。

---

## 3. 五年总拥有成本（5-Year TCO）盈亏平衡点推演

企业选型不能只盯模组 BOM 差价，必须把五年总拥有成本拆成关于**部署终端总数 $N$** 的分段线性方程：

$$\text{TCO}_{\text{5yr}}(N) = N \cdot \left(C_{\text{mod}} + 5 \cdot C_{\text{sub}}\right) + M_{\text{gw}}(N) \cdot \left(C_{\text{gw,capex}} + 5 \cdot C_{\text{gw,opex}}\right) + 5 \cdot C_{\text{server}}$$

代入当前主流工程采购基准（统一折算为美元核算）：
- **私有 LoRaWAN**：模组含外围 BOM $C_{\text{mod,LoRa}} = 3.5\text{ 美元}$，年连接费 $C_{\text{sub}} = 0$；室外工业级 8 通道网关含防雷安装 $C_{\text{gw,capex}} = 800\text{ 美元}$，单网关年均 4G 回程与电费维保 $C_{\text{gw,opex}} = 200\text{ 美元}$（单网关五年总成本 $1800\text{ 美元}$）；私有云 ChirpStack 运维分摊 $C_{\text{server}} = 300\text{ 美元/年}$（五年 $1500\text{ 美元}$）。
- **运营商 NB-IoT**：模组含贴片 SIM 与授权频段射频前端 $C_{\text{mod,NB}} = 4.5\text{ 美元}$，零网关建设成本（$M_{\text{gw}} = 0$），运营商物联网卡年资费 $C_{\text{sub,NB}}$（中国内地集采极其低廉，约 $1.5\sim 3.0\text{ 美元/年}$；欧美漫游卡常达 $4.0\sim 12.0\text{ 美元/年}$）。
- **Sigfox 公网（限有覆盖国家）**：简易单向/弱双向模组 $C_{\text{mod,Sig}} = 2.5\text{ 美元}$，零自建网关，按日发包档位年订阅费 $C_{\text{sub,Sig}} \approx 1.5\sim 6.0\text{ 美元/年}$。

以**单个 $3\,\text{km}^2$ 化工园区或大型物流园（仅需 $M_{\text{gw}} = 2$ 台互备 LoRaWAN 网关即可全覆盖）**、对比年卡费 $C_{\text{sub,NB}} = 3.0\text{ 美元/年}$ 的 NB-IoT 为例，求解五年 TCO 相等的临界节点数 $N^*$：

$$3.5 N^* + 2 \times 1800 + 1500 = (4.5 + 5 \times 3.0) N^* \implies 3.5 N^* + 5100 = 19.5 N^* \implies N^* = \frac{5100}{16.0} \approx \mathbf{319\text{ 台}}$$

- 当园区内集中部署 **$N > 320\text{ 台}$** 传感器时，自建双网关私有 LoRaWAN 的五年总成本就已全面低于 NB-IoT（若部署 $2000$ 台，私有 LoRaWAN 五年总投入 $12{,}100\text{ 美元}$，而 NB-IoT 需 $39{,}000\text{ 美元}$，立省 **$69\%$**，且工业数据完全留存在厂区内网）；
- 反之，若 $2000$ 台燃气表**零散分布在全市 $500\,\text{km}^2$ 的上千个小区**，自建 LoRaWAN 需要架设并维护 $80$ 台网关（光基建与五年运维就高达 $14.5\text{ 万美元}$），此时直接复用运营商现成基站的 NB-IoT 拥有压倒性的成本与免维护优势！

---

## 4. 真实失效边界与地区落地选型铁律

1. **地理与商业版图硬约束（先查覆盖再画原理图）**：
   - 在**中国内地市场**，Sigfox 从未大规模建成商用公网，实际工程选型几乎是 **“广域市政分散表计走三大运营商 NB-IoT（900 MHz B8 / 850 MHz B5），封闭园区/油田/变电站/农业大棚走 LoRa CN470 私网”** 的双轨格局；
   - 在**北美市场**，部分运营商已关停或弱化 NB-IoT 转而主推 **LTE-M（Cat-M1）**，而 LoRaWAN `US915` 公私网与亚马逊 Sidewalk 生态极其活跃；
   - 在**西欧与日韩市场**，UnaBiz 接管后的 Sigfox 0G 网络在法、西、日等地仍有存量跨国托盘追踪应用，但新立项必须核查目标国 0G 运营商合同续存期，并在 PCB 上预留引脚兼容的 LoRa/蜂窝双模替换方案。
2. **NB-IoT 省电休眠（PSM）与秒级远程控制不可兼得**：
   产品经理常误以为“NB-IoT 双向能力强，所以既能用电池撑 10 年，又能随时手机一点 2 秒内远程开锁/关阀”。这是完全违背 3GPP 协议机理的幻想：**处于 PSM（Power Saving Mode）深睡态的 NB-IoT 模组关闭了射频寻呼接收，基站发来的下行指令只能在核心网缓存，直到底层 `T3412` 周期定时器超时或设备主动发上行包时才能收下**！若要保持 $20\text{ s}$ 级被叫唤醒，必须改用 **eDRX（扩展非连续接收）**，而周期性监听寻呼信道会直接把日均耗电拉高数倍至十余倍。同理，电池供电的 LoRaWAN 若想实现有界延迟下行，也面临 Class B 信标同步或缩短 Class A 心跳周期的功耗折中。
3. **免许可频段同频恶化 vs 蜂窝核心网信令风暴**：
   LoRa 与 Sigfox 共处免许可 Sub-GHz ISM 频段，无法获得法律层面的独占频谱保护，邻近园区新增大功率私有无线电台即可抬高底噪导致丢包率爬升；而 NB-IoT 虽无外部异构干扰，但在全市大面积停电恢复瞬间，数万只市电/备电终端同时发起 `NPRACH` 随机接入前导码碰撞，同样会引发小区级接入拥塞，必须在固件层严格落实上电随机退避抖动（Random Backoff Jitter）。

## 参考文献

[1] U. Raza, P. Kulkarni, and M. Sooriyabandara, "Low Power Wide Area Networks: An Overview," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 2, pp. 855–873, 2nd Quart. 2017.
[2] K. Mekki, E. Bajic, F. Chaxel, and F. Meyer, "A Comparative Study of LPWAN Technologies for Large-Scale IoT Deployment," *ICT Express*, vol. 5, no. 1, pp. 1–7, Mar. 2019.
[3] M. Lauridsen, H. Nguyen, B. Vejlgaard, I. Z. Kovacs, P. Mogensen, and M. Sorensen, "Coverage Comparison of GPRS, NB-IoT, LoRa, and Sigfox in a 7800 km² Area," in *Proc. IEEE 85th Vehicular Technology Conference (VTC Spring)*, June 2017, pp. 1–5.
[4] 3GPP, "Cellular System Support for Ultra-Low Complexity and Low Throughput Internet of Things (CIoT)," Technical Report TR 45.820, V13.1.0, Nov. 2015.
[5] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Oct. 2020.
[6] Sigfox (UnaBiz), *Sigfox Connected Objects: Radio Specifications*, Rev. 1.7, 2021.
[7] F. Adelantado, X. Vilajosana, P. Tuset-Peiro, B. Martinez, J. Melia-Segui, and T. Watteyne, "Understanding the Limits of LoRaWAN," *IEEE Communications Magazine*, vol. 55, no. 9, pp. 34–40, Sept. 2017.
