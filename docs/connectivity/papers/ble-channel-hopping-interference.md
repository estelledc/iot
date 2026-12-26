---
schema_version: '1.0'
id: ble-channel-hopping-interference
title: BLE跳频机制与2.4GHz干扰规避
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - ble-5-features-coded-phy
  - wifi-coexistence-ble-zigbee
tags:
  - BLE
  - AFH
  - 跳频
  - 2.4GHz
  - WiFi共存
  - CSA
  - 干扰
---
# BLE跳频机制与2.4GHz干扰规避

## 1. 拥挤 2.4 GHz ISM 频段中的窄带生存问题

$2.4\text{ GHz}$ 工业、科学与医疗（ISM）免许可频段（$2400\sim 2483.5\text{ MHz}$）同时承载着高功率 Wi-Fi（IEEE 802.11b/g/n/ax/be，单信道带宽 $20/40\text{ MHz}$，发射功率 $+17\sim +23\text{ dBm}$）、Zigbee/Thread（IEEE 802.15.4，带宽 $2\text{ MHz}$）、无线键鼠私有 $2.4\text{ GHz}$ 协议以及商用微波炉磁控管（在 $2450\text{ MHz}$ 附近产生峰值数百瓦的工频周期宽带噪声泄漏）[1][2]。

相比之下，BLE 单信道带宽仅 $2\text{ MHz}$，常见电池节点发射功率仅 $0\sim +4\text{ dBm}$。若像固定频点协议那样驻留在单一频点，只要撞上一个高负载 $20\text{ MHz}$ Wi-Fi 接入点（覆盖连续 $10$ 个 BLE 信道），误包率（PER）就会飙升至 $50\%$ 以上直至连接监督超时断开。BLE 之所以能在强干扰下维持微安级可靠连接，依靠两层正交机制：**广播信道在频谱空隙上的非单调物理排布**，以及连接态**逐事件自适应跳频（AFH）与信道选择算法（CSA #1 / CSA #2）**[1]。

---

## 2. BLE 40 信道非单调映射与 Wi-Fi Ch 1/6/11 频谱重叠图

### 2.1 物理射频索引 $k$ 到逻辑信道号 $c$ 的精确映射

BLE 在 $2402\sim 2480\text{ MHz}$ 之间按 $2\text{ MHz}$ 间隔划分出 $40$ 个物理载波，物理频点满足 $f(k) = 2402 + 2k\text{ MHz}\ (k \in \{0, 1, \dots, 39\})$。但链路层**逻辑信道号 $c$** 并非按频率递增编号，而是把三个主广播信道（37、38、39）抽离出来塞进 Wi-Fi 经典三互不重叠信道（Ch 1: $2412\text{ MHz}$、Ch 6: $2437\text{ MHz}$、Ch 11: $2462\text{ MHz}$，各自占用约 $\pm 9\sim 10\text{ MHz}$）的边缘保护带中（Bluetooth Core Spec v5.4, Vol 6, Part B, §1.4.1）[1]：

$$
f_{\text{MHz}}(c) = \begin{cases} 2404 + 2c, & c \in [0, 10]\quad (\text{数据信道 } 0\sim 10:\ 2404\sim 2424\text{ MHz}) \\ 2406 + 2c, & c \in [11, 36]\ \ (\text{数据信道 } 11\sim 36:\ 2428\sim 2478\text{ MHz}) \\ 2402, & c = 37\qquad\quad (\text{主广播信道 } 37,\ k = 0) \\ 2426, & c = 38\qquad\quad (\text{主广播信道 } 38,\ k = 12) \\ 2480, & c = 39\qquad\quad (\text{主广播信道 } 39,\ k = 39) \end{cases}
$$

### 2.2 2.4 GHz Wi-Fi（Ch 1 / 6 / 11）与 BLE 40 信道频谱重叠全景图

以 IEEE 802.11n/ax $20\text{ MHz}$ OFDM 信道（有效子载波带宽约 $17.5\sim 18\text{ MHz}$，主瓣覆盖中心频点 $\pm 9\text{ MHz}$）为基准，BLE 40 个信道在频谱上的被压制区与干净空隙如下：

```text
频率 (MHz): 2402  2404..2420  2422 2424 2426  2428..2446  2448 2450 2452  2454..2470  2472..2478 2480
             |    |<--18M-->|  |    |    |    |<--18M-->|  |    |    |    |<--18M-->|  |<--6M-->|  |
Wi-Fi 20MHz: .   [==== Wi-Fi Ch 1 ====]  .   [==== Wi-Fi Ch 6 ====]  .   [=== Wi-Fi Ch 11 ===]     .
                 (2412 MHz, 2403-2421)       (2437 MHz, 2428-2446)       (2462 MHz, 2453-2471)
             |        |        |    |    |        |        |    |    |        |           |        |
BLE 信道号: [37]  [Data 0..8] [9] [10] [38]  [Data 11..20][21] [22] [23] [Data 24..32][Data 33..36][39]
信道角色:   广播   被Ch1覆盖  空隙 空隙 广播   被Ch6覆盖  空隙 空隙 边缘  被Ch11覆盖   高段干净区  广播
```

从频谱图可以直接读出两条硬结论：
1. **广播存活机制**：当北美/国内最常见的企业 Wi-Fi `1 + 6 + 11` 三信道满载并发时，BLE 广播信道 **37（$2402\text{ MHz}$）、38（$2426\text{ MHz}$）、39（$2480\text{ MHz}$）** 全部避开了三个 Wi-Fi 主瓣，确保设备发现与连接建立（`CONNECT_IND`）不被锁死。
2. **连接态干净数据信道池**：即便 Wi-Fi `1 + 6 + 11` 同时打满，BLE 37 个数据信道中依然留有 **8 至 9 个避开 Wi-Fi OFDM 主瓣的干净数据信道**——即间隙中的 **Ch 9（$2422\text{ MHz}$）、Ch 10（$2424\text{ MHz}$）、Ch 21（$2448\text{ MHz}$）、Ch 22（$2450\text{ MHz}$）**（Ch 23 $2452\text{ MHz}$ 贴近 Ch 11 下边缘）以及高频端 **Ch 33–36（$2472\sim 2478\text{ MHz}$）**。AFH 的核心任务正是识别并把通信收敛到这组干净子集上。

---

## 3. 自适应跳频（AFH）、最少可用信道数 $N_{\min}$ 与 CSA #1 / CSA #2 推演

### 3.1 37 比特信道图、`LL_CHANNEL_MAP_IND` 与 $N_{\min}$ 双重边界

在 BLE 连接中，中心设备（Central）持续统计各数据信道的 CRC 校验失败率、重传率或背景 RSSI 底噪，维护一张 **5 字节（低 37 位有效）的信道图 `ChM`（Channel Map）**：第 $c$ 比特 $M[c] = 1$ 代表信道可用（Used），$M[c] = 0$ 代表信道已被屏蔽（Unused）。所有 $M[c]=1$ 的信道按编号升序排列构成重映射表 `remappingTable[0 .. N_used - 1]`，其中可用信道总数为 $N_{\text{used}}$[1]。

- **同步切换机制**：Central 需要更新信道图时，发送链路层控制包 `LL_CHANNEL_MAP_IND`（含 5 B 新 `ChM` + 2 B `Instant` 目标连接事件计数，规定 `Instant` 至少设在当前 `connEventCounter` 之后 $6$ 个连接事件以上）。主从双方在 `connEventCounter == Instant` 的那一拍同时启用新表，避免半途失步断连[1]。
- **最少可用信道数 $N_{\min}$ 的协议边界与无线电法规边界**：
  - **协议下界（$N_{\min} = 2$）**：Bluetooth Core Spec v5.4 Vol 6 Part B §4.5.8.1 规定 `ChM` 中至少保留 **$N_{\min} = 2$ 个可用数据信道**（写 `0` 或 `1` 个可用信道属于非法 PDU）。
  - **高功率射频法规下界（$N_{\text{reg}} \ge 15$）**：若设备发射功率超过 $+10\text{ dBm}$（例如 $+18\sim +20\text{ dBm}$ 工业远程网关），为满足 FCC 47 CFR §15.247 或 ETSI EN 300 328 对跳频扩频系统（FHSS）的功率谱豁免条款，控制器固件通常强制要求 $N_{\text{used}} \ge 15$（否则必须退回数字传输系统 DTS 规则，受限于 $\le 8\text{ dBm / 3 kHz}$ 功率谱密度上限而触发硬件自动降功率）[3]。

### 3.2 CSA #1（BLE 4.0）线性累加与取模偏斜缺陷

CSA #1 是有状态递推算法（Core Spec Vol 6 Part B §4.5.8.2）。连接建立时 `CONNECT_IND` 协商固定步长 $\text{hopIncrement} \in [5, 16]$，初始状态 $f^{\text{unmapped}}_{0} = 0$。每次进入新连接事件 $n+1$，先计算未映射信道：

$$
f^{\text{unmapped}}_{n+1} = \left(f^{\text{unmapped}}_{n} + \text{hopIncrement}\right) \bmod 37
$$

再查信道位图 $M[f^{\text{unmapped}}_{n+1}]$：
- 若 $M[f^{\text{unmapped}}_{n+1}] = 1$（该信道干净）：直接使用 $c_{n+1} = f^{\text{unmapped}}_{n+1}$；
- 若 $M[f^{\text{unmapped}}_{n+1}] = 0$（该信道被屏蔽）：通过取模索引查表重映射：

$$
r = f^{\text{unmapped}}_{n+1} \bmod N_{\text{used}}, \qquad c_{n+1} = \text{remappingTable}[r]
$$

**CSA #1 的三项固有缺陷**：
1. **周期极短且完全可预测**：由于 $37$ 是质数，任意 $\text{hopIncrement} \in [5, 16]$ 均与 $37$ 互质，跳频序列严格每 $37$ 个连接事件完全重复一次；攻击者嗅探 2 个包即可推算出后续全部频点执行跟随式窄带阻塞干扰；
2. **不支持无状态跳步（只适用传统 ACL 连接）**：不能应用于无连接周期性广播（`AUX_SYNC_IND`）或 BIS 广播音频，因为中途加入的接收机不知道历史递推状态；
3. **非均匀重映射偏斜（Modulo Bias）**：当 $37$ 不能被 $N_{\text{used}}$ 整除时，排在 `remappingTable` 前部的低索引信道被抽中的概率显著高于尾部信道（例如当 $N_{\text{used}} = 19$ 时，$37 - 19 = 18$ 个坏信道被重映射到索引 $0\sim 17$，使得前 $18$ 个信道每周期被访问 $2$ 次，而第 $19$ 个信道仅被访问 $1$ 次，局部信道拥塞翻倍）。

### 3.3 CSA #2（BLE 5.0+）无状态伪随机置换与等概率缩放映射

CSA #2 彻底改为**无状态函数**（Core Spec Vol 6 Part B §4.5.8.3），输入仅为当前链路的 16 位信道标识符 `channelIdentifier`（由 32 位访问地址高低半字异或生成：$\text{channelIdentifier} = \text{AA}_{31:16} \oplus \text{AA}_{15:0}$）与 16 位事件计数器 `counter`（连接态为 `connEventCounter`，周期广播为 `paEventCounter`）[1]：

1. **三轮乘加模与比特置换生成 16 位伪随机数 `prn_e`**：定义位反转置换算子 $\text{PERM}(x)$（分别对高 8 位与低 8 位各自做比特倒序）与乘加模算子 $\text{MAM}(a, b) = (17 \times a + b) \bmod 2^{16}$。令 $x_0 = \text{counter} \oplus \text{channelIdentifier}$，依次执行 3 次 $x_{i} = \text{MAM}(\text{PERM}(x_{i-1}),\ \text{channelIdentifier})$，最终再异或一次 `channelIdentifier` 得到均匀分布在 $[0, 65535]$ 的伪随机数 `prn_e`。
2. **未映射信道计算**：

$$
f^{\text{unmapped}}_{n} = \text{prn\_e} \bmod 37
$$

3. **无偏线性缩放重映射**：当 $M[f^{\text{unmapped}}_{n}] = 0$ 时，不再对 $f^{\text{unmapped}}_{n}$ 取模，而是直接用 16 位 `prn_e` 乘以 $N_{\text{used}}$ 右移 16 位做定点均匀缩放：

$$
\text{remappingIndex} = \left\lfloor \frac{N_{\text{used}} \times \text{prn\_e}}{2^{16}} \right\rfloor, \qquad c_n = \text{remappingTable}[\text{remappingIndex}]
$$

由于 $2^{16} = 65536 \gg 37$，每个可用信道被重映射命中的概率偏差被压缩到 $< \frac{1}{1771} \approx 0.056\%$，序列周期扩展至 $2^{16} = 65536$ 个事件，且同一房间内不同 `Access Address` 的数十条 BLE 链路跳频轨迹彼此正交解耦。

---

## 4. 手算算例：Wi-Fi Ch 1/6/11 压制仅剩 8 个干净信道时 CSA #1 vs CSA #2 逐拍推演

设办公室 Wi-Fi Ch 1/6/11 满载，Central 通过 `LL_CHANNEL_MAP_IND` 将被覆盖的 29 个信道全部清零，仅保留 §2.2 中的 **8 个干净信道**（$N_{\text{used}} = 8 \ge N_{\min}=2$）：

$$
\text{remappingTable}[0..7] = [9,\ 10,\ 21,\ 22,\ 33,\ 34,\ 35,\ 36]
$$

### 4.1 CSA #1 连续 4 个连接事件手算（设 $\text{hopIncrement} = 9$，$f^{\text{unmapped}}_0 = 0$）

- **事件 $n = 1$**：$f^{\text{unmapped}}_1 = (0 + 9) \bmod 37 = 9$。查表知 $9 \in \text{remappingTable}$（$M[9] = 1$），无需重映射，直接跳至 **$c_1 = 9$（$2422\text{ MHz}$）**。
- **事件 $n = 2$**：$f^{\text{unmapped}}_2 = (9 + 9) \bmod 37 = 18$（$2442\text{ MHz}$，正处 Wi-Fi Ch 6 中心，$M[18] = 0$）。触发重映射：$r = 18 \bmod 8 = 2 \implies c_2 = \text{remappingTable}[2] = \mathbf{21}$（**$2448\text{ MHz}$**）。
- **事件 $n = 3$**：$f^{\text{unmapped}}_3 = (18 + 9) \bmod 37 = 27$（$2460\text{ MHz}$，正处 Wi-Fi Ch 11，$M[27] = 0$）。重映射：$r = 27 \bmod 8 = 3 \implies c_3 = \text{remappingTable}[3] = \mathbf{22}$（**$2450\text{ MHz}$**）。
- **事件 $n = 4$**：$f^{\text{unmapped}}_4 = (27 + 9) \bmod 37 = 36$。查表知 $M[36] = 1$，直接跳至 **$c_4 = 36$（$2478\text{ MHz}$）**。

核算一轮 37 拍内的信道访问频次：29 个屏蔽态对 $8$ 取模时，余数 $0,1,2,3,4$（因为 $29 = 3 \times 8 + 5$，且需扣除 $9\bmod 8=1, 10\bmod 8=2$ 等自身未屏蔽点：直接遍历 $f \notin \{9,10,21,22,33,34,35,36\}$ 对 $8$ 取模，余数 $0$ 命中 $\{0,8,16,24,32\}$ 共 $5$ 次 $+ 0$ 直中 $= 5$ 次？注意 `remappingTable[0] = 9` 自身还有 $f=9$ 的 1 次直中！因此 `Ch 9` 总共被命中 **$1 + 5 = 6$ 次**，而 `remappingTable[7] = 36` 在重映射中命中 $\{7,15,23,31\}$ 共 $4$ 次 $+ 1$ 次直中 $= 5$ 次；若取 $N_{\text{used}} = 18$，最高与最低信道访问比更会拉大到 $3:2$）。

### 4.2 CSA #2 单拍定点重映射手算

设同一信道图下，链路 `Access Address = 0x5A3C9F12`，则：

$$
\text{channelIdentifier} = \text{0x5A3C} \oplus \text{0x9F12} = \text{0xC52E}\ (50478)
$$

假设在某连接事件 `counter` 经 3 轮 `PERM + MAM` 算得 16 位伪随机数 $\text{prn\_e} = 41205$：
1. 未映射信道：$f^{\text{unmapped}} = 41205 \bmod 37 = 41205 - 37 \times 1113 = 41205 - 41181 = 24$（$2454\text{ MHz}$，被 Wi-Fi Ch 11 覆盖，$M[24] = 0$）。
2. 执行 CSA #2 无偏重映射：

$$
\text{remappingIndex} = \left\lfloor \frac{8 \times 41205}{65536} \right\rfloor = \left\lfloor \frac{329640}{65536} \right\rfloor = \lfloor 5.0299 \rfloor = 5
$$

3. 查表得最终物理发射信道：$c = \text{remappingTable}[5] = \mathbf{34}$（对应 $2406 + 2 \times 34 = \mathbf{2474\text{ MHz}}$），落在远离所有 Wi-Fi 主瓣的高段干净区。

---

## 5. 失效边界与工程代价

1. **共板 / 同芯片强信号阻塞（LNA 前端饱和失敏）——AFH 救不了物理近场阻塞**：在集成 Wi-Fi + BLE 的双模网关或 Combo SoC（如 ESP32 系列、nRF5340 + nRF7002）中，两根天线间距往往不足 $15\text{ mm}$（甚至共用单刀双掷射频开关）。当 Wi-Fi PA 在 Ch 1（$2412\text{ MHz}$）以 $+20\text{ dBm}$ 发射时，哪怕 AFH 已经把 BLE 跳到干净的 Ch 36（$2478\text{ MHz}$，频差 $66\text{ MHz}$），耦合进 BLE 低噪声放大器（LNA）的带外功率仍高达 $-5\sim 0\text{ dBm}$，直接超过 LNA 的 $1\text{ dB}$ 压缩点（$P_{1\text{dB}} \approx -10\sim -15\text{ dBm}$），把整个接收前端推入非线性饱和而无法解调任何数据包！此类场景必须启用硬件 **3 线制 PTA（Packet Traffic Arbitration：`REQUEST` / `PRIORITY` / `GRANT`）** 做微秒级时分复用，并在 BLE 连接临近监督超时或传输 CIS 等时音频帧时将 BLE `PRIORITY` 拉高抢占天线[4]。
2. **Wi-Fi $40\text{ MHz}$ 宽信道与欧洲/国内 Ch 13 封杀广播信道 39**：若周边路由器违规开启 $2.4\text{ GHz}$ `40 MHz` 频宽模式（如 Ch 3+7 占满 $2402\sim 2442\text{ MHz}$），或启用了 Ch 13（中心 $2472\text{ MHz}$，覆盖 $2462\sim 2482\text{ MHz}$），不仅高段干净数据信道 Ch 33–36 全军覆没，连**主广播信道 39（$2480\text{ MHz}$）也会被直接淹没**。由于主广播信道 37/38/39 不支持 AFH，发现阶段的扫描超时率会显著抬升；工业现场必须通过无线控制器关闭 $2.4\text{ GHz}$ $40\text{ MHz}$ 频宽并锁定 `1 / 6 / 11` $20\text{ MHz}$ 规划。
3. **信道图更新 `Instant` 丢失引发 `0x28 Instant Passed` 断连**：AFH 只能在连接存活期间渐进更新。当移动终端（如 AGV 小车）高速驶入强干扰区，旧可用信道瞬间全部劣化，导致 Central 发出的 `LL_CHANNEL_MAP_IND` 在到达 `Instant` 前连续重传失败，从机错过切换时刻后双端跳频序列彻底失步，直接以 HCI 错误码 `0x28`（Instant Passed）或 `0x08`（Connection Timeout）断连。高动态工业小车因此不宜把信道图裁减得过窄（建议保留 $N_{\text{used}} \ge 12$ 以维持跨区频率分集），并保证 `Supervision_Timeout >= 6 × (1 + Peripheral_Latency) × Conn_Interval`。
4. **USB 3.x 高速差分线宽带底噪抬升**：USB 3.0/3.2 Gen 1 的 $5\text{ Gbps}$ NRZ 数据流基频谱恰好覆盖 $0\sim 2.5\text{ GHz}$，未良好屏蔽的网关 USB 3.0 座子或排线会在整段 $2400\sim 2483.5\text{ MHz}$ 上均匀抬高底噪 $10\sim 20\text{ dB}$[5]。此时 37 个信道同时劣化，AFH 无干净信道可跳；硬件排版必须在 USB 3.0 连接器做 $360^\circ$ 接地屏蔽罩并将 BLE 天线拉远至 $\ge 30\text{ mm}$。

---

## 6. 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Vol. 6, Part B, Sec. 1.4.1 (RF Channels) & Sec. 4.5.8 (Data Channel Index Selection: CSA #1 and CSA #2), Jan. 2023.
[2] A. Sikora and V. F. Groza, "Coexistence of IEEE 802.15.4 with other Systems in the 2.4 GHz-ISM-Band," in *Proc. IEEE Instrumentation and Measurement Technology Conference (IMTC)*, Ottawa, Canada, May 2005, pp. 1786–1791.
[3] ETSI, *EN 300 328 V2.2.2: Wideband transmission systems; Data transmission equipment operating in the 2.4 GHz band*, Sec. 4.3.1 (Adaptive Frequency Hopping requirements), 2019.
[4] IEEE, *IEEE Std 802.15.2-2003: Coexistence of Wireless Personal Area Networks with Other Wireless Devices Operating in Unlicensed Frequency Bands* (PTA Collaborative Coexistence Mechanism), 2003.
[5] Intel Corporation, *USB 3.0\* Radio Frequency Interference Impact on 2.4 GHz Wireless Devices*, White Paper, Apr. 2012.
