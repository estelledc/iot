---
schema_version: '1.0'
id: wifi-halow-802-11ah
title: WiFi HaLow (802.11ah)：专为物联网设计的长距离 WiFi
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - wifi-6-ofdma-mu-mimo-iot
tags:
  - WiFiHaLow
  - 802.11ah
  - Sub-1GHz
  - OFDM
  - MCS
  - 信道带宽
  - 标准化
---
# WiFi HaLow (802.11ah)：专为物联网设计的长距离 WiFi

传统 2.4 GHz / 5 GHz Wi-Fi（IEEE 802.11n/ac/ax）直接运行在 TCP/IP 协议栈上，免去了私有协议网关转换，但最小信道带宽高达 $20\text{ MHz}$：宽带热噪声底抬高了接收门限，高频电磁波穿墙衰减剧烈，单台 AP 室外覆盖往往止步于 $100\sim 150\text{ m}$，且单 BSS 最大关联终端数被 11-bit AID 限制在 $2007$ 台以内。反观 LoRaWAN 或 Sigfox，虽然在 Sub-1 GHz 频段能传数公里，但空口速率仅有 $0.3\sim 50\text{ kbps}$，无法承载固件快速 OTA、双向 TLS 握手或低帧率红外/安防相机回传。

**IEEE 802.11ah-2016（Wi-Fi 联盟认证名称 Wi-Fi HaLow）** 填补了这一工程断层：它将 802.11ac 的 OFDM 物理层**整体降频 10 倍时钟（10× Down-clocking）** 并搬迁至 $1\text{ GHz}$ 以下免授权 ISM 频段，额外增设专用于远距覆盖的 **$1\text{ MHz}$ 窄带信道与 MCS10 频域重复模式**；同时在 MAC 层重写了 13-bit 分层关联标识符（支持 $8191$ 台终端）、受限接入窗口（RAW）与短帧头结构，实现了 $150\text{ kbps}\sim 86.7\text{ Mbps}$ 的原生 IP 长距离无线接入。

---

## 1. 全球 Sub-1 GHz 频谱碎片化与法规硬约束

与全球通用的 $2.4\text{ GHz}$ ISM 频段不同，Sub-1 GHz 免授权频段被各国无线电法规切分得高度碎片化，直接决定了 Wi-Fi HaLow 在不同市场能开启的最大信道带宽与发射功率上限：

| 监管区域 | 法规标准 | 可用频段范围 | 总频谱宽度 | 允许信道带宽 | 发射功率与占空比硬约束 |
|---|---|---|---|---|---|
| **北美（美国/加拿大）** | FCC 47 CFR Part 15.247 | $902\sim 928\text{ MHz}$ | $26\text{ MHz}$ | $1, 2, 4, 8, 16\text{ MHz}$ | 传导功率最高 $30\text{ dBm}$（$1\text{ W}$），无固定占空比死限（HaLow 主力优势市场） |
| **欧洲（CE）** | ETSI EN 300 220-2 | $863\sim 868\text{ MHz}$（及 $915\sim 919.4\text{ MHz}$ 部分国别） | $5\text{ MHz}$ | 仅 $1, 2\text{ MHz}$ | EIRP $\le 14\text{ dBm}$（$25\text{ mW}$），受 $1\%\sim 2.8\%$（带自适应礼貌接入 APC/LBT 可放宽至 $10\%$）占空比严苛限制 |
| **日本** | ARIB STD-T108 | $920\sim 928\text{ MHz}$（子段） | $\sim 7.6\text{ MHz}$ | $1, 2, 4\text{ MHz}$ | EIRP $\le 13\text{ dBm}$（$20\text{ mW}$），强制 LBT（先听后发）与单次最长发射时间（$\le 400\text{ ms}$）限制 |
| **澳大利亚/新西兰** | ACMA LIPD | $915\sim 928\text{ MHz}$ | $13\text{ MHz}$ | $1, 2, 4, 8\text{ MHz}$ | EIRP $\le 30\text{ dBm}$（$1\text{ W}$），适合农场广域组网 |

> **中国市场合规现实**：中国 $779\sim 787\text{ MHz}$ 微功率短距离频段发射功率限值极严（$10\text{ mW}$ EIRP），而 $840\sim 845\text{ MHz}$、$920\sim 925\text{ MHz}$ 主要分配给 RFID 与专用业务，且 $868/915\text{ MHz}$ 与 GSM/LTE 蜂窝频段紧邻或重叠；因此在中国境内落地前必须严格对照工信部微功率短距离无线电发射设备目录及型号核准（SRRC）细则，绝不可直接套用美规 $902\sim 928\text{ MHz}$ 模组。

---

## 2. 物理层（S1G PHY）：10 倍降频架构与 MCS10 算例

### 2.1 10× 时钟缩放与 $1\text{ MHz}$ 专属子载波结构

为了最大程度复用成熟硅片 IP，IEEE 802.11ah 将 IEEE 802.11ac（VHT PHY）的基带采样时钟精确放慢 $10$ 倍：原本的 $20/40/80/160\text{ MHz}$ 信道直接映射为 **$2/4/8/16\text{ MHz}$** S1G（Sub-1 GHz）信道，子载波间隔从 $312.5\text{ kHz}$ 缩窄至：

$$\Delta f = \frac{312.5\text{ kHz}}{10} = 31.25\text{ kHz}$$

对应地，IFFT/FFT 有效符号周期拉长 $10$ 倍至 $T_{\text{DFT}} = \frac{1}{\Delta f} = 32\,\mu\text{s}$；常规保护间隔（Normal GI）拉长至 $T_{\text{GI}} = 8\,\mu\text{s}$（短保护间隔 Short GI 为 $4\,\mu\text{s}$），单个完整 OFDM 符号周期为 $T_{\text{sym}} = 40\,\mu\text{s}$（Short GI 下为 $36\,\mu\text{s}$）。$8\,\mu\text{s}$ 的保护间隔足以抵抗光程差达 $c \cdot T_{\text{GI}} = 2.4\text{ km}$ 的室外远距多径时延扩展，彻底消除了公里级传输的符号间干扰（ISI）。

在此基础上，802.11ah 单独设计了一个非 802.11ac 简单缩放的 **$1\text{ MHz}$ 极窄带模式**（采用 32 点 FFT），各带宽模式的子载波分配如下：

| 信道带宽 $BW$ | FFT 点数 $N_{\text{FFT}}$ | 数据子载波数 $N_{\text{SD}}$ | 导频子载波数 $N_{\text{SP}}$ | 直流与边缘保护空子载波 | 支持空间流 $N_{\text{SS}}$ |
|---|---|---|---|---|---|
| **$1\text{ MHz}$** | $32$ | **$24$**（MCS10 下折半为 $12$） | $2$ | $6$ | 仅限 $1$ 流 |
| **$2\text{ MHz}$** | $64$ | **$52$** | $4$ | $8$ | $1\sim 4$ 流（IoT 芯片常为 $1$ 流） |
| **$4\text{ MHz}$** | $128$ | **$108$** | $6$ | $14$ | $1\sim 4$ 流 |
| **$8\text{ MHz}$** | $256$ | **$234$** | $8$ | $14$ | $1\sim 4$ 流 |
| **$16\text{ MHz}$** | $512$ | **$468$** | $16$ | $28$ | $1\sim 4$ 流 |

### 2.2 S1G PHY 速率公式与手算核对（含 MCS10 频域重复）

单空间流（$N_{\text{SS}} = 1$）下的物理层原始数据速率完全由有效数据子载波数 $N_{\text{SD}}$、每个子载波调制比特数 $N_{\text{BPSCS}}$、前向纠错码率 $R_c$（BCC 卷积码或 LDPC）与符号周期 $T_{\text{sym}}$ 决定：

$$R_{\text{PHY}} = \frac{N_{\text{SD}} \cdot N_{\text{BPSCS}} \cdot R_c \cdot N_{\text{SS}}}{T_{\text{sym}}}$$

为了在 $1\text{ MHz}$ 窄带下进一步榨取极限覆盖，802.11ah 专门定义了 **MCS10**：它在 **MCS0（BPSK，$N_{\text{BPSCS}}=1$，$R_c=1/2$）** 的基础上引入 **$2\times$ 频域子载波重复（2× Repetition）**——即把每 $12$ 个编码比特同时复制放置在上下半带的 $24$ 个数据子载波上（加固定相位旋转抑制峰均比 PAPR），等效有效数据子载波降为 $N_{\text{SD,eff}} = 12$，接收端做最大比合并（MRC）可再赢取 **$+3\text{ dB}$ 合并增益**（外加窄带更低的最小解调信噪比）。

我们用上述公式逐项手算三组代表性工作点的精确物理层速率（令 $N_{\text{SS}} = 1$）：
1. **$1\text{ MHz}$ 极限覆盖档（MCS10，BPSK，$R_c = 1/2$，$2\times$ 重复，Normal GI $T_{\text{sym}} = 40\,\mu\text{s}$）**：
    每个 OFDM 符号携带净信息比特 $N_{\text{DBPS}} = (24 / 2) \times 1 \times \frac{1}{2} = 6\text{ bits}$；

    $$R_{\text{PHY}}(\text{1 MHz, MCS10}) = \frac{6\text{ bits}}{40\times 10^{-6}\text{ s}} = \mathbf{150\text{ kbps}}$$

2. **$1\text{ MHz}$ 常规最高档（MCS7，64-QAM $N_{\text{BPSCS}}=6$，$R_c = 5/6$，Short GI $T_{\text{sym}} = 36\,\mu\text{s}$）**：
    $N_{\text{DBPS}} = 24 \times 6 \times \frac{5}{6} = 120\text{ bits}$；

    $$R_{\text{PHY}}(\text{1 MHz, MCS7, SGI}) = \frac{120\text{ bits}}{36\times 10^{-6}\text{ s}} \approx \mathbf{3.33\text{ Mbps}}$$

    （若支持可选 MCS9 256-QAM $R_c=5/6$，则 $N_{\text{DBPS}} = 160\text{ bits}$，速率为 **$4.44\text{ Mbps}$**。）
3. **$8\text{ MHz}$ 视频回传档（MCS7，64-QAM，$R_c = 5/6$，Short GI $T_{\text{sym}} = 36\,\mu\text{s}$，商用芯片如 Morse Micro MM6108 峰值档）**：
    $N_{\text{DBPS}} = 234 \times 6 \times \frac{5}{6} = 1170\text{ bits}$；

    $$R_{\text{PHY}}(\text{8 MHz, MCS7, SGI}) = \frac{1170\text{ bits}}{36\times 10^{-6}\text{ s}} = \mathbf{32.5\text{ Mbps}}$$

这组手算直接揭示了 HaLow 的物理本质：即便退守到最远距离的 **$1\text{ MHz}$ MCS10**，其 $150\text{ kbps}$ 速率依然是 LoRa SF12（$125\text{ kHz}$ 下仅 $293\text{ bps}$）的 **$512$ 倍**！

---

## 3. S1G MAC 层重构：如何撑起单 AP $8191$ 台低功耗节点

如果只把物理层搬到 $900\text{ MHz}$ 而沿用传统 802.11 MAC，上千台传感器同时靠 CSMA/CA 争抢 $1\text{ MHz}$ 窄信道会在几秒内陷入碰撞雪崩，且冗长的 Beacon 流量指示位图（TIM）和 MAC 帧头会把电池耗干。802.11ah 对 MAC 做了四刀手术：

### 3.1 13-bit 分层 AID 与分段 TIM 位图

传统 802.11 的关联标识符（AID）仅有效使用 11 bit（最大 $2007$ 台终端），Beacon 帧不得不广播扁平位图。802.11ah 将 AID 扩展至 **13 bit（支持 $1 \sim 8191$ 台关联站点）**，并按 4 级树状结构切分：

```text
 13-bit S1G Association ID (AID) 位域结构 (最多 8191 台 STA):
┌───────────┬───────────────┬───────────────────┬─────────────────────┐
│ Page (2b) │  Block (5b)   │  Sub-block (3b)   │  STA Index (3b)     │
│  4 Pages  │ 32 Blocks/Pg  │  8 Sub-blocks/Blk │  8 STAs/Sub-block   │
└───────────┴───────────────┴───────────────────┴─────────────────────┘
  4 × 32 × 8 × 8 = 8192 个槽位 (AID 0 保留给组播/广播，净可用 8191 台)
```

借助树状编码（Hierarchical TIM），AP 在 Beacon 中只需置位有下行缓存数据的顶层 Page/Block 摘要位（TIM Segmentation）。处于休眠唤醒态的传感器先看前几个比特发现本 Block 为 `0`，立即关断射频继续休眠，无需听完几百字节的完整 Beacon。

### 3.2 受限接入窗口（RAW，Restricted Access Window）

针对数千节点同时上报引发的隐藏终端碰撞（园区半径 $1\text{ km}$ 内两侧边缘节点相距 $2\text{ km}$，彼此完全听不到对方的载波，CSMA/CA 退化为纯 ALOHA），AP 在 Beacon 中下发 **RPS（RAW Parameter Set）信息元素**，将信道时间轴切成一个专门的受限接入窗口 $T_{\text{RAW}}$，再均分为 $N_{\text{RAW}}$ 个子时隙（Slot），仅允许指定 AID 子集的终端按哈希映射进各自时隙内执行短退避竞争：

$$i_{\text{slot}} = (x + N_{\text{offset}}) \bmod N_{\text{RAW}}$$

其中 $x$ 为该终端的 AID（或在允许列表中的位置索引），$N_{\text{offset}}$ 为随 Beacon 滚动的公平偏置量。如果单 AP 挂载 $2000$ 台电表，RAW 将其切成 $100$ 个时隙，每个时隙内同时苏醒争抢信道的节点瞬间从 $2000$ 台暴降至 **$20$ 台**，将跨区隐藏终端碰撞率压低一个数量级以上。

### 3.3 TWT（目标唤醒时间）与 Max Idle Period 延长

802.11ah 率先引入了后来被 Wi-Fi 6（802.11ax）吸收发扬的 **Target Wake Time（TWT）**：传感器与 AP 协商精确的未来唤醒微秒时刻与唤醒持续窗口（可长达数小时甚至数天），期间彻底跳过所有 DTIM Beacon 监听；同时将 BSS `Max Idle Period` 通过缩放因子扩展至数天级别，避免节点长时间休眠被 AP 踢出关联表而重新经历耗电的 WPA3（SAE）四次握手。

### 3.4 短 MAC 帧头（Short MAC Header）与 NDP 控制帧

在 $150\text{ kbps}$ 低速链路上，传统 802.11 数据帧 $26\sim 30\text{ B}$ 的三/四地址 MAC 头（加 $14\text{ B}$ ACK 帧）开销极其沉重。802.11ah 引入 **Short MAC Header**：用 2 字节的 **AID** 替代非 BSSID 一侧的 6 字节完整 MAC 地址，并裁掉冗余的 `Duration/ID` 与 `QoS/HT Control` 字段，把单跳数据帧头从 $26\sim 30\text{ B}$ 压缩至 **$10\sim 12\text{ B}$**；同时引入 **NDP（Null Data Packet）控制帧**，把原本需要完整 PHY 头 + $14\text{ B}$ MAC 载荷的 ACK/CTS/PS-Poll 直接编码进物理层 SIG 字段中（零 MAC 载荷），单次 ACK 空口占用时长缩短超过 $50\%$。

---

## 4. 真实失效边界与工程落地硬约束

1. **欧洲/亚洲频段的“带宽+占空比”双重锁喉**：
    许多宣传材料鼓吹的“$1\text{ km}$ 传几 Mbps 视频”**仅在北美/澳洲（$902\sim 928\text{ MHz}$，$4/8\text{ MHz}$ 信道 + $30\text{ dBm}$ 发射功率 + 无占空比死限）成立**！一旦设备销往欧洲（ETSI $863\sim 868\text{ MHz}$），发射 EIRP 被砍到 $14\text{ dBm}$（比北美低 $16\text{ dB}$，覆盖半径直接腰斩再腰斩），信道只剩 $1\sim 2\text{ MHz}$，且受 $2.8\%\sim 10\%$ 占空比限制，连续视频流会直接触发射频固件静默锁死。
2. **OFDM 高峰均比（PAPR）导致的发射峰值电流劣势**：
    与 LoRa（恒包络 CSS）或 BLE/FSK 不同，HaLow 依然是 $24\sim 468$ 子载波叠加的 **OFDM 波形**，峰均功率比（PAPR）高达 $8\sim 10\text{ dB}$。为了不让子载波互调失真超标（EVM 门限），片上功放（PA）必须留足功率回退，导致 $+20\text{ dBm}$ 发射时整机峰值电流普遍在 **$85\sim 130\text{ mA}$（$3.3\text{ V}$）**，无法直接用高内阻的 CR2032 纽扣电池驱动，必须搭配低内阻锂亚（$\text{Li-SOCl}_2$）并联超级电容或锂电供电。
3. **天线物理尺寸不可随芯片微缩**：
    $900\text{ MHz}$ 自由空间波长 $\lambda = c/f \approx 33.3\text{ cm}$，标准 $\lambda/4$ 单极子天线长度高达 **$8.3\text{ cm}$**（比 $2.4\text{ GHz}$ 的 $3.1\text{ cm}$ 长 $2.7$ 倍）。若强行塞进指甲盖大小的资产标签并改用紧凑陶瓷贴片天线，辐射效率往往暴跌至 $15\%\sim 25\%$（净亏 $-6\sim -8\text{ dB}$），把 Sub-1 GHz 赢来的路损优势当场吐回一半。
4. **单芯片生态集中与共存干扰**：
    截至目前，主流商用 S1G 硅片高度集中在 Morse Micro（MM6108 / MM8108）、Newracom（NRC7292 / NRC7394）与泰芯等少数厂商，模组 BOM 单价显著高于百美分级 ESP32-C3（$2.4\text{ GHz}$）。此外，在仓库内若同时部署了同频段（$915\text{ MHz}$ 或 $868\text{ MHz}$）的 UHF RFID 读写器（$+30\text{ dBm}$ 连续载波）或高密度 LoRa 网关，HaLow 的能量检测（ED）CCA 会频繁误判信道忙而诱发传输饥饿。

## 参考文献

[1] IEEE Standard for Information Technology—Telecommunications and Information Exchange Between Systems—Local and Metropolitan Area Networks—Specific Requirements—Part 11: Wireless LAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications Amendment 2: Sub 1 GHz License Exempt Operation, *IEEE Std 802.11ah-2016*, May 2017.
[2] E. Khorov, A. Lyakhov, A. Krotov, and A. Guschin, "A survey on IEEE 802.11ah: An enabling networking technology for smart cities," *Computer Communications*, vol. 58, pp. 53–69, Mar. 2015.
[3] M. Park, "IEEE 802.11ah: sub-1-GHz license-exempt operation for the internet of things," *IEEE Communications Magazine*, vol. 53, no. 9, pp. 145–151, Sept. 2015.
[4] T. Adame, A. Bel, B. Bellalta, J. Barcelo, and M. Oliver, "IEEE 802.11ah: the Wi-Fi approach for M2M communications," *IEEE Wireless Communications*, vol. 21, no. 6, pp. 144–152, Dec. 2014.
[5] L. Tian, S. Deronne, S. Latré, and J. Famaey, "Implementation and validation of an IEEE 802.11ah module for ns-3," in *Proc. Workshop on ns-3 (WNS3)*, Seattle, WA, USA, June 2016, pp. 49–56.
[6] Morse Micro, *MM6108 IEEE 802.11ah Wi-Fi HaLow SoC Datasheet*, Rev. 1.5, 2023.
[7] ETSI, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz; Part 2: Harmonised Standard for access to radio spectrum for non specific radio equipment*, ETSI EN 300 220-2 V3.3.1, 2018.
