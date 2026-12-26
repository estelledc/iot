---
schema_version: '1.0'
id: ble-audio-le-audio-lc3
title: LE Audio与LC3编解码器在IoT音频中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - ble-5-features-coded-phy
  - ble-connection-parameter-optimization
tags:
  - LE Audio
  - LC3
  - Auracast
  - CIS
  - BIS
  - BLE音频
  - 助听器
---
# LE Audio与LC3编解码器在IoT音频中的应用

## 1. 经典蓝牙音频在低功耗 IoT 中的三道工程死结

在 Bluetooth 5.2 引入低功耗音频（LE Audio）之前，无线音频长期运行在经典蓝牙（BR/EDR）的 A2DP（高级音频分发配置文件）与 HFP（免提配置文件）之上。把这套架构搬进助听器、真无线立体声（TWS）耳塞、工业巡检对讲终端或电池供电的远场语音传感器时，会直接撞上三个物理与协议瓶颈：

1. **高码率与射频功耗越界**：A2DP 强制要求支持子带编码器（SBC）。为达到高保真立体声听感，48 kHz 采样率下 SBC 通常运行在 $345\text{ kbps}$（Joint Stereo, Bitpool = 53）。维持 BR/EDR 链路与解码器工作常消耗 $10\sim 18\text{ mA}$ 电流，而一枚 312 号助听器锌空电池容量仅约 $160\text{ mAh}$（工作电压 $1.4\text{ V}$），难以支撑全天候双耳同步流式收发[1][2]。
2. **双耳拓扑割裂与通话音质跳变**：传统 A2DP 仅定义点对点单条异步无连接逻辑链路（ACL）。手机向左右两只独立耳塞发声时，必须依赖芯片商私有的监听转发（Sniffing/Relay）机制来维持左右声道微秒级同步；一旦触发麦克风语音上行，链路必须从 A2DP 切换至 HFP（mSBC $16\text{ kHz}$ 宽带语音或 CVSD $8\text{ kHz}$ 窄带语音），媒体下行采样率随之暴跌。
3. **无一对多广播承载，且 ACL 无限重传拖垮实时性**：传统 GATT/ACL 链路层采用无限重传直到连接监督超时（Supervision Timeout），一旦遭遇 $2.4\text{ GHz}$ Wi-Fi 突发干扰，旧音频帧会阻塞后续所有新帧，把端到端抖动缓冲被迫拉大到 $120\sim 200\text{ ms}$。

LE Audio 从链路层到编解码器做了彻底替换：底层在 BLE 物理层（1M / 2M / Coded PHY）之上新增**等时通道（Isochronous Channels）**，引入带刷空超时（Flush Timeout）的时间有界重传；编码层用**低复杂度通信编解码器（LC3）**取代 SBC，在约一半比特率下获得同级或更优主观音质，并原生提供**连接等时流（CIS）**与**广播等时流（BIS / Auracast）**两套拓扑[1][2][3]。

---

## 2. LE Audio 协议栈与 CIS / BIS 等时通道时序机制

### 2.1 分层协议架构与控制/数据面解耦

LE Audio 将**流控制面（GATT）**与**音频数据面（ISO）**严格分离：

```text
+-----------------------------------------------------------------------+
| 应用场景 Profile: TMAP (通话与媒体) | HAP (助听器) | PBP (公共广播)   |
+-----------------------------------------------------------------------+
| 通用协调层: CAP (Common Audio Profile) — 多设备协调集 CSIP/CSIS       |
+-----------------------------------+-----------------------------------+
| 基础音频流控制 (BAP):             | 音频渲染与控制服务:               |
| • PACS (已发布音频能力寄存器)     | • VCS (音量) / MCS (媒体控制)     |
| • ASCS (ASE 状态机: Codec/QoS)    | • TBS (电话承载) / MICP (麦克风)  |
| • BASS (广播音频扫描委托/PAST)    |                                   |
+-----------------------------------+-----------------------------------+
| 控制承载: EATT / ATT / L2CAP      | 数据适配: ISOAL (分段/非分段帧)   |
+-----------------------------------+-----------------------------------+
| 链路层 (Link Layer): ACL 连接     | 链路层: CIS (点对点) / BIS (广播) |
| 物理层 (BLE PHY): 1M / 2M / Coded PHY (2402–2480 MHz, CSA #2 跳频)    |
+-----------------------------------------------------------------------+
```

- **控制面建立流程（以单播 CIS 为例）**：中心设备（如手机或语音网关）先通过 GATT 读取外设的 **PACS（Published Audio Capabilities Service）** 获取支持的采样率、帧长与声道位置；随后写入 **ASCS（Audio Stream Control Service）** 中的音频流端点（ASE）特征值，依次推进状态机：`Idle → Codec Configured → QoS Configured → Enabling → Streaming`[3]。
- **等时适配层（ISOAL）**：当应用层 LC3 帧周期（如 $7.5\text{ ms}$ 或 $10\text{ ms}$）与链路层 `ISO_Interval` 对齐时，采用 **Unframed PDU**（零额外分片头，延迟最低）；若采样率（如 $44.1\text{ kHz}$，实际帧周期 $10 \times \frac{48}{44.1} \approx 10.884\text{ ms}$）与 $1.25\text{ ms}$ 整数倍的 `ISO_Interval` 无法整除，则切换为 **Framed PDU**，嵌入 24-bit `Time_Offset` 恢复精确播放时刻[1]。

### 2.2 CIS（连接等时流）与 CIG 双耳微秒级同步

在单播场景中，同一音频源发往左耳和右耳的多条 CIS 被编入同一个**连接等时组（CIG, Connected Isochronous Group）**。链路层在每个 `ISO_Interval`（取值 $5\text{ ms} \sim 4\text{ s}$，步进 $1.25\text{ ms}$）内按子事件（Subevent）调度传输与重传[1]：

```text
|<---------------------------- ISO_Interval (例: 10.0 ms) --------------------------->|
|<------- CIG_Sync_Delay ------->|
|                                |<-- 统一音频渲染基准点 (Presentation Delay 起点)
|                                |
| [CIS_L SE1]   [CIS_L SE2(RTN)] |
| <-> 150us     <->              |
|       [CIS_R SE1]   [CIS_R SE2]|
+-------+-------+-----+----------+----------------------------------------------------+
^       ^             ^          ^
|       |             |          +-- CIG 锚点同步边界：左右耳据此消除传输先后带来的声道相位差
|       |             +-- CIS_R_Sync_Delay
|       +-- Interleaved 交错调度 (左耳子事件1 -> 右耳子事件1 -> 重传子事件2)
+-- CIG Anchor Point (Event Counter n)
```

CIG/CIS 的五个核心调度寄存器决定了延迟、吞吐与抗丢包能力的定量取舍（Bluetooth Core Spec v5.4, Vol 6, Part B, §4.5.13）[1]：

| 链路层参数 | 物理含义与步进单位 | 典型音频取值 | 工程影响 |
|------------|--------------------|--------------|----------|
| `ISO_Interval` | 相邻两个等时事件锚点的时间间隔（$1.25\text{ ms}$ 整数倍） | $7.5\text{ ms}$ 或 $10\text{ ms}$ | 与 LC3 帧长 $1:1$ 对齐可启用 Unframed 模式，省去分片等待 |
| `NSE` | 单条 CIS 在每个 `ISO_Interval` 内的最大子事件数（$1\sim 31$） | $2\sim 4$ | 决定单周期内可用于首发 + 重传的总时隙机会 |
| `BN` | 突发数（Burst Number）：每个 `ISO_Interval` 新注入的载荷包数 | $1$（常规流）或 $2$ | `BN = 1` 时每周期发 1 帧 LC3；`NSE / BN - 1` 即重传机会 |
| `FT` | 刷空超时（Flush Timeout，单位：`ISO_Interval` 个数，$1\sim 255$） | $1\sim 2$（低延迟）、$3+$（音乐） | 数据包驻留超过 `FT × ISO_Interval` 仍未收到 ACK 则**强制丢弃**，绝不阻塞下一帧 |
| `CIG_Sync_Delay` | CIG 锚点到本组所有 CIS 子事件全部结束的时间偏移 | 数毫秒级 | 左耳与右耳各自加上 `CIS_Sync_Delay` 与固定的 `Presentation_Delay`（如 $20\sim 40\text{ ms}$），使双耳 DAC 出声偏差控制在晶振漂移级（$< 10\ \mu\text{s}$） |

### 2.3 BIS（广播等时流）与 Auracast 无连接发现链

**广播等时组（BIG）**包含一条或多条单向 **BIS**（例如机场候机厅同一广播源同时播发中文、英文两条 BIS）。由于没有上行 ACK，BIS 采用**预设盲重传（Pre-transmission / IRC, Immediate Repetition Count）**机制提升可靠性，并通过三级广播指针链完成无连接发现与同步（PBP v1.0 / BAP v1.0.1）[3][5]：

1. **主广播信道（37/38/39）**：发送 `ADV_EXT_IND`，携带 `AuxPtr` 指向辅助数据信道。
2. **扩展广播信道（0–36）**：发送 `AUX_ADV_IND`，包含广播名称、PBP 广播音频公告以及指向周期广播的 `SyncInfo`。
3. **周期广播（`AUX_SYNC_IND`）**：周期携带 **BASE（Basic Audio Announcements）** 结构（描述采样率、LC3 配置、各条 BIS 的语言元数据）以及链路层 `BIGInfo`（给出 BIS 跳频参数、子事件布局与加密标志）。接收端锁定目标 BIS 后，仅在该声道对应的微秒级子事件窗口唤醒射频接收；若加密标志置位，则用 16 字节 `Broadcast_Code` 经 `h8`/`h6` 密钥派生函数生成 `BIG_LTK`，以 AES-CCM 解密载荷[1]。

---

## 3. LC3 编解码器信号流水线与帧尺寸/算法延迟公式

### 3.1 LC3 编码变换链路（输入 → 中间过程 → 输出）

LC3（Low Complexity Communication Codec, v1.0）针对语音和音乐混合信号设计，支持采样率 $f_s \in \{8, 16, 24, 32, 44.1, 48\}\text{ kHz}$ 与帧长 $N_{ms} \in \{7.5\text{ ms}, 10\text{ ms}\}$[2][6]：

```text
输入 PCM 帧 x[n] (长度 N_F = f_s * N_ms 采样点, 16/24-bit 整型)
   │
   ├──► 1. 低延迟改进离散余弦变换 (LD-MDCT)
   │       采用非对称分析/综合窗，将传统 MDCT 的 100% 帧长前瞻缩减至 2.5 ms (10 ms 帧) 或 4.0 ms (7.5 ms 帧)
   │       输出 N_F 个频域谱线 X[k]
   │
   ├──► 2. 带宽检测 + 频谱噪声整形 (SNS, Spectral Noise Shaping)
   │       按 Bark 临界频带划分为 64 个频带，提取 16 个包络比例因子，经金字塔矢量量化 (PVQ) 压缩为固定 38 bits，
   │       对频谱做白化整形，使后续标量量化误差随人耳掩蔽曲线分布
   │
   ├──► 3. 时域噪声整形 (TNS) + 长期后置滤波基音提取 (LTPF)
   │       TNS 抑制瞬态敲击声的前回声 (Pre-echo)；LTPF 提取语音基音周期 (Pitch Lag) 供解码端增强谐波清晰度
   │
   └──► 4. 全局增益调整 + 算术熵编码 (Arithmetic Coding) + 残差量化
           严格截断/填充至目标字节数 N_bytes (20 ~ 400 B)，输出定长 LC3 压缩帧
```

### 3.2 帧字节数与算法延迟精确公式

根据 LC3 Specification v1.0 §3.2.5，给定单声道目标比特率 $R$（单位：$\text{bps}$）与帧长 $N_{ms} \in \{7.5, 10\}\text{ ms}$[2]：

- 对于 $f_s \in \{8, 16, 24, 32, 48\}\text{ kHz}$，单帧压缩输出字节数 $N_{\text{bytes}}$ 为：

$$
N_{\text{bytes}} = \left\lfloor \frac{R \cdot N_{ms}}{8000} \right\rfloor, \qquad N_{\text{bytes}} \in [20, 400]
$$

- 对于 $f_s = 44.1\text{ kHz}$，帧内采样点数固定按 $48\text{ kHz}$ 档位取 $N_F = 480$（对应 $10\text{ ms}$ 档，实际物理帧时长 $T_{\text{frame}} = \frac{480}{44100} \approx 10.884\text{ ms}$）或 $N_F = 360$（对应 $7.5\text{ ms}$ 档，实际物理帧时长 $8.163\text{ ms}$），字节数按 $N_{\text{bytes}} = \lfloor \frac{R \cdot N_F}{8 \cdot 44100} \rfloor$ 计算。
- **编码+解码固有算法延迟** $D_{\text{algo}}$ 由一帧采样收集时间 $T_{\text{frame}}$ 与 LD-MDCT 非对称窗前瞻时间（Lookahead, $T_{\text{la}}$）相加决定[2][6]：

$$
D_{\text{algo}} = T_{\text{frame}} + T_{\text{la}} = \begin{cases} 10.0\text{ ms} + 2.5\text{ ms} = 12.5\text{ ms}, & N_{ms} = 10\text{ ms}\ (f_s \neq 44.1\text{ kHz}) \\ 7.5\text{ ms} + 4.0\text{ ms} = 11.5\text{ ms}, & N_{ms} = 7.5\text{ ms}\ (f_s \neq 44.1\text{ kHz}) \end{cases}
$$

---

## 4. 手算算例：48 kHz 立体声下 LC3 (BLE 2M CIS) 与经典 SBC (A2DP) 的码率、空口占空比及延迟核算

考虑一副双耳 TWS 耳机播放 $48\text{ kHz}$ 立体声音频，对比经典蓝牙 **A2DP SBC 高音质配置**与 **LE Audio LC3 标准配置**的端到端资源开销。

### 4.1 编码比特率与帧体积对比

1. **经典 A2DP SBC**（$f_s = 48\text{ kHz}$，Joint Stereo $n_{\text{ch}}=2$，子带数 $M=8$，块长 $B=16$，`Bitpool` $= 53$）：
   - 单帧采样点数 $= M \times B = 8 \times 16 = 128$ 点，帧周期 $T_{\text{SBC}} = \frac{128}{48000} = 2.667\text{ ms}$。
   - 按 A2DP Spec §12.9 SBC 帧字节公式（含 $4\text{ B}$ 帧头、每个声道每子带 $4\text{ bit}$ 比例因子及 Joint Stereo $8\text{ bit}$ 接合标志）：

$$
N_{\text{SBC}} = 4 + \frac{4 \cdot M \cdot n_{\text{ch}}}{8} + \left\lceil \frac{B \cdot \text{Bitpool} + M}{8} \right\rceil = 4 + 8 + \left\lceil \frac{16 \times 53 + 8}{8} \right\rceil = 12 + 107 = 119\text{ B}
$$

   - 立体声总码率 $R_{\text{SBC}} = \frac{119 \times 8}{2.667 \times 10^{-3}} = 357.0\text{ kbps}$（若非 Joint Stereo 则为 $345.0\text{ kbps}$）。
2. **LE Audio LC3**（BAP 标准 `48_4` QoS 档：$f_s = 48\text{ kHz}$，$N_{ms} = 10\text{ ms}$，每声道独立一条 CIS，单声道目标码率 $R_{\text{ch}} = 96\text{ kbps}$）：
   - 单声道单帧字节数：

$$
N_{\text{LC3,ch}} = \left\lfloor \frac{96000 \times 10}{8000} \right\rfloor = 120\text{ B}
$$

   - 左右双声道总码率 $R_{\text{LC3,total}} = 2 \times 96\text{ kbps} = 192.0\text{ kbps}$。相比 SBC 削减了 **$46.2\%$ 的空中净荷比特率**；而在 Bluetooth SIG / Fraunhofer IIS 依据 ITU-R BS.1534 (MUSHRA) 执行的盲听测试中，$160\sim 192\text{ kbps}$ 双声道 LC3 的平均主观得分已高于 $345\text{ kbps}$ SBC[6]。

### 4.2 BLE 2M PHY 空口时间与射频占空比核算

设手机与左右耳建立同一 CIG 下的两条加密 CIS（`ISO_Interval` $= 10.0\text{ ms}$，`BN` $= 1$，重传次数 `RTN` $= 2$ 即 `NSE` $= 3$，运行于 **BLE 2M PHY**，符号速率 $2\text{ Mbps} = 0.5\ \mu\text{s/bit}$，帧间隔 $T_{\text{IFS}} = 150\ \mu\text{s}$，子事件最小间隔 $T_{\text{MSS}} = 150\ \mu\text{s}$）：

- **单帧 CIS 下行包长度**：2M PHY 前导码（$2\text{ B}$）+ 访问地址（$4\text{ B}$）+ CIS PDU 头（$2\text{ B}$）+ Unframed LC3 载荷（$120\text{ B}$）+ AES-CCM MIC（$4\text{ B}$）+ CRC（$3\text{ B}$）$= 135\text{ B} = 1080\text{ bits}$。发射时长：

$$
T_{\text{TX}} = 1080 \times 0.5\ \mu\text{s} = 540\ \mu\text{s}
$$

- **耳塞返回空 CIS Null ACK 包长度**：前导码（$2\text{ B}$）+ 访问地址（$4\text{ B}$）+ CIS PDU 头（$2\text{ B}$）+ CRC（$3\text{ B}$）$= 11\text{ B} = 88\text{ bits}$，时长 $T_{\text{ACK}} = 44\ \mu\text{s}$。
- **单次 CIS 子事件事务总耗时**（含下行→ACK 的 $T_{\text{IFS}}$ 与子事件衔接 $T_{\text{MSS}}$）：

$$
T_{\text{SE}} = T_{\text{TX}} + T_{\text{IFS}} + T_{\text{ACK}} + T_{\text{MSS}} = 540 + 150 + 44 + 150 = 884\ \mu\text{s}
$$

- **占空比结论**：
  - 在误包率 $\text{PER} = 5\%$ 的典型室内环境中，单只耳塞每 $10\text{ ms}$ 平均仅需唤醒接收 $1.05 \times (540 + 150 + 44)\ \mu\text{s} \approx 0.77\text{ ms}$，**射频活跃占空比仅 $7.7\%$**；
  - 即便左右两只耳塞在某一周期全部耗尽 $3$ 次传输机会（`NSE = 3`），手机侧最大空口占用也仅为 $2 \times 3 \times 884\ \mu\text{s} = 5.304\text{ ms} < 10.0\text{ ms}$，仍留出 $4.70\text{ ms}$ 余量供 GATT 控制包或与同芯片 Wi-Fi 时分共存。

### 4.3 端到端低延迟预算拆解

取 `FT = 1`（当周期刷空）、$N_{ms} = 7.5\text{ ms}$ 低延迟配置（BAP `48_1` 档，`ISO_Interval` $= 7.5\text{ ms}$）计算麦克风/音源到耳塞扬声器的单向总延迟：

$$
\begin{aligned}
D_{\text{E2E}} &= D_{\text{ADC/DMA}} + D_{\text{algo(7.5ms)}} + D_{\text{MCU\_enc}} + D_{\text{CIG\_Sync}} + D_{\text{MCU\_dec}} + D_{\text{DAC}} \\
&\approx 0.5\text{ ms} + 11.5\text{ ms} + 1.4\text{ ms} + 4.5\text{ ms} + 0.8\text{ ms} + 0.5\text{ ms} = 19.2\text{ ms}
\end{aligned}
$$

该 $19.2\text{ ms}$ 端到端延迟将传统 A2DP 的 $150\text{ ms}+$ 压缩了近一个数量级，满足游戏音画同步与助听器唇音同步（HAP 要求端到端延迟 $\le 20\sim 30\text{ ms}$）的硬约束[4]。

---

## 5. 失效边界与工程代价

1. **`FT = 1` 极低延迟与 Wi-Fi 突发干扰的直接冲突**：`FT = 1` 意味着数据包必须在当前单个 $7.5\text{ ms}$ 或 $10\text{ ms}$ `ISO_Interval` 内成功送达；若同频段 Wi-Fi 正在执行长帧聚合（A-MPDU TXOP 持续 $4\sim 6\text{ ms}$）且单芯片 PTA（分组流量仲裁）把天线判给 Wi-Fi，该音频帧会直接超时刷空，触发解码端 LC3 丢包隐藏（PLC）插值。连续丢包 $> 3$ 帧时，PLC 会对谐波做增益衰减以避免爆音，听感出现明显吞字。音乐回放场景应设 `FT = 2~3`、`BN = 1`、`NSE = 4`，用 $+10\sim 20\text{ ms}$ 固定传输延迟换取跨周期重传免疫。
2. **助听器声学梳状滤波（Comb Filtering）物理边界**：开放式耳塞或通气孔助听器中，外界直达声穿过耳道仅需 $< 0.1\text{ ms}$，若经过无线链路的放大声滞后 $15\sim 20\text{ ms}$ 叠加，会在人耳内产生周期为 $\Delta f = 1/\Delta t \approx 50\sim 67\text{ Hz}$ 的频谱波峰波谷干涉（金属空洞音）。因此助听器**本地环境拾音放大绝不能绕经 BLE 空口**，必须由耳塞本地 DSP 在 $< 2\sim 3\text{ ms}$ 内闭环完成，LE Audio CIS/BIS 仅承载手机流媒体、电话或场馆 Auracast 远端音源[4]。
3. **嵌入式 MCU 算力与内存天花板**：在 ARM Cortex-M33（带 DSP 指令集与 FPU）上，单路 $48\text{ kHz}$ LC3 编码约消耗 $25\sim 32\text{ MCPS}$，解码约消耗 $12\sim 16\text{ MCPS}$，每条流静态 RAM 约占 $8\sim 12\text{ KB}$。若单颗 $64\text{ MHz}$ Cortex-M4 同时跑双声道编码与 BLE 协议栈中断，CPU 占用率会逼近饱和导致等时事件错过锚点。工程上需采用双核异构 SoC（如 nRF5340：$128\text{ MHz}$ 应用核跑双路 LC3，$64\text{ MHz}$ 网络核独立跑 Link Layer ISO 调度），或在工业语音传感节点降采样至 $16\text{ kHz} / 32\text{ kbps}$（单核编码仅需 $\sim 8\text{ MCPS}$）。
4. **BIS 无反馈覆盖盲区**：Auracast 广播流无链路层 ACK，也无针对慢速边缘接收机的自适应降码率机制。在大型场馆边缘，一旦信噪比跌破 2M PHY 解调门限（约 $-92\sim -95\text{ dBm}$），接收机会突发静音；大型公共广播部署需降为 1M PHY 并配置 `IRC = 2~3` 与交错时隙（Interleaved BIS Arrangement）拉开发射时间分集。

---

## 6. 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Vol. 6, Part B, Sec. 4.4.6 & 4.5.13–4.5.14 (Isochronous Channels) and Part G (ISOAL), Jan. 2023.
[2] Bluetooth SIG, *Low Complexity Communication Codec (LC3) Specification*, Version 1.0, Sep. 2020.
[3] Bluetooth SIG, *Basic Audio Profile (BAP) Specification*, Version 1.0.1, May 2022.
[4] Bluetooth SIG, *Hearing Access Profile (HAP) Specification*, Version 1.0, Jun. 2022.
[5] Bluetooth SIG, *Public Broadcast Profile (PBP) Specification*, Version 1.0, Jun. 2022.
[6] M. Schnell et al., "LC3 and LC3plus: The New Audio Coding Standards for Bluetooth and DECT," *AES Convention / ETSI TS 103 634 Technical Paper*, Fraunhofer IIS & Ericsson, 2020.
