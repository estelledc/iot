---
schema_version: '1.0'
id: coexistence-management-iot-spectrum
title: IoT频谱共存管理与干扰协调
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
- wifi-coexistence-ble-zigbee
- frequency-band-regulation-iot
tags:
- Wi-Fi
- Zigbee
- 频谱与共存
---
# IoT频谱共存管理与干扰协调


## 1. 工程痛点：非对称的免授权频段——强功率宽带如何把窄带传感器逼入饥饿

2.4 GHz（`2400–2483.5 MHz`）与 Sub-GHz（如 `863–870 MHz`、`902–928 MHz`、`470–510 MHz`）免授权 ISM 频段之所以频繁发生跨制式崩溃，根源不在于"设备多"，而在于**物理层带宽、发射功率与空闲信道评估（CCA）门限的极端不对称**[1][2][3]：

- 一台企业级 2.4 GHz Wi-Fi AP 单信道占 **$20\text{ MHz}$**，发射功率 **$+20\text{ dBm}$（$100\text{ mW}$）**；而同一天花板下的 Zigbee/Thread 传感器仅占 **$2\text{ MHz}$**，发射功率 **$0\text{ dBm}$ 至 $+5\text{ dBm}$（$1\text{--}3.2\text{ mW}$）**；
- 更致命的是**跨制式"耳聋"（Asymmetric CCA）**：两者调制完全不同（OFDM vs O-QPSK DSSS），无法互解前导码，只能退回纯能量检测（Energy Detection, ED）。IEEE 802.11 对非 Wi-Fi 信号的能量退避门限高达 **$-62\text{ dBm}$**（在 $20\text{ MHz}$ 上积分）[4]，而 IEEE 802.15.4 的能量检测门限约为 **$-75\text{ dBm}$**（在 $2\text{ MHz}$ 上积分）[5]。当 $0\text{ dBm}$ 的 Zigbee 传感器距 Wi-Fi AP $8\text{ m}$ 发射时，到达 AP 天线的功率约 $-64\text{ dBm}$——**低于 Wi-Fi 的 $-62\text{ dBm}$ 退避线，Wi-Fi 根本当它不存在，直接开 $+20\text{ dBm}$ 当头砸碎正在空中的 Zigbee 帧**；反过来，Zigbee 在 $40\text{ m}$ 外都能听到 Wi-Fi 超过 $-75\text{ dBm}$，吓得一直不敢发包（信道饥饿）！

因此，频谱共存绝不能寄希望于"各自的 CSMA 自动礼让"，必须依靠**精确到 MHz 的频谱缝隙规划、板级硬件 PTA 三线时域仲裁，以及 Sub-GHz 法规级占空比与 LBT 约束设计**。

## 2. 2.4 GHz ISM（`2400–2483.5 MHz`）精确中心频率重叠图谱

先把三大制式的法定信道中心频率公式摆齐[4][5][6]：

- **Wi-Fi（IEEE 802.11g/n/ax，20 MHz 信道宽）**：$f_{\text{WiFi}}(c) = 2407 + 5c\text{ MHz}$（北美标准三非重叠信道为 **Ch 1 = `2412 MHz`**、**Ch 6 = `2437 MHz`**、**Ch 11 = `2462 MHz`**；OFDM 有效子载波跨度约 $\pm 9\text{ MHz}$，发射频谱模板主瓣占 $\pm 11\text{ MHz}$）。
- **Zigbee / Thread（IEEE 802.15.4，2 MHz 信道宽，5 MHz 步进）**：$f_{15.4}(k) = 2405 + 5(k - 11)\text{ MHz}$，$k \in \{11, 12, \dots, 26\}$（从 `2405 MHz` 到 `2480 MHz` 共 16 个信道，有效带宽 $\pm 1\text{ MHz}$）。
- **BLE（2 MHz 信道步进，共 40 个物理频点）**：$f_{\text{BLE}}(n) = 2402 + 2n\text{ MHz}$，$n \in \{0..39\}$。其中三个极其关键的**广播信道（Advertising Channels）**特意钉在 Wi-Fi Ch 1/6/11 的夹缝与两端：**Adv Ch 37 = `2402 MHz`**、**Adv Ch 38 = `2426 MHz`**、**Adv Ch 39 = `2480 MHz`**！

```text
频率(MHz): 2400  2405  2412       2423 2425 2426      2437       2448 2450 2451      2462       2473 2475 2480 2483.5
            │     │     │          │    │    │         │          │    │    │         │          │    │    │     │
Wi-Fi 20M:  │  ┌────────┴──────────┐    │    ┌─────────┴──────────┐    │    ┌─────────┴──────────┐    │    │     │
            │  │   Wi-Fi Ch 1      │    │    │    Wi-Fi Ch 6      │    │    │   Wi-Fi Ch 11      │    │    │     │
            │  │  (2401 ~ 2423)    │    │    │   (2426 ~ 2448)    │    │    │  (2451 ~ 2473)     │    │    │     │
            │  └───────────────────┘    │    └────────────────────┘    │    └────────────────────┘    │    │     │
Zigbee 2M:  │    11 12  13  14         [15]    16  17  18  19         [20]    21  22  23  24         [25] [26]   │
            │   (全部被 Ch1 覆盖!)      ▲     (全部被 Ch6 覆盖!)       ▲     (全部被 Ch11 覆盖!)      ▲    ▲     │
BLE 广播:  [37]                         └─── [38]                      │                              │   [39]   │
         (2402)                        (Zigbee15=2425 / BLE38=2426) (Zigbee20=2450)             (2475) (2480)
```

### 2.1 全频点精确重叠核对表

| 频段区间 (MHz) | Wi-Fi 20 MHz 占用状态 | 落入该区间的 Zigbee/Thread 信道（中心频率） | 落入该区间的 BLE 信道（中心频率） | 共存安全性结论 |
|---------------|---------------------|------------------------------------------|---------------------------------|--------------|
| `2400 – 2403` | Ch 1 低端裙边外侧 | 无 | **BLE Adv Ch 37 (`2402`)** | **安全空隙**（避开 Wi-Fi Ch 1 OFDM 子载波） |
| `2404 – 2422` | **Wi-Fi Ch 1 (`2412`) 主瓣** | Ch 11 (`2405`), Ch 12 (`2410`), Ch 13 (`2415`), Ch 14 (`2420`) | Data Ch 0–9 (`2404–2422`) | **完全重叠**（高负载 Wi-Fi 下 Zigbee PER 飙升） |
| `2423 – 2426` | Ch 1 与 Ch 6 保护夹缝 | **Zigbee Ch 15 (`2425`)** | Data Ch 10 (`2424`), **BLE Adv Ch 38 (`2426`)** | **非重叠空隙 #1**（仍受邻道肩部滚降轻微影响） |
| `2427 – 2447` | **Wi-Fi Ch 6 (`2437`) 主瓣** | Ch 16 (`2430`), Ch 17 (`2435`), Ch 18 (`2440`), Ch 19 (`2445`) | Data Ch 11–20 (`2428–2446`) | **完全重叠** |
| `2448 – 2451` | Ch 6 与 Ch 11 保护夹缝 | **Zigbee Ch 20 (`2450`)** | Data Ch 21, 22 (`2448, 2450`) | **非重叠空隙 #2** |
| `2452 – 2472` | **Wi-Fi Ch 11 (`2462`) 主瓣** | Ch 21 (`2455`), Ch 22 (`2460`), Ch 23 (`2465`), Ch 24 (`2470`) | Data Ch 23–33 (`2452–2472`) | **完全重叠** |
| `2473 – 2483.5` | Ch 11 高端外侧（美标无 Ch 12/13） | **Zigbee Ch 25 (`2475`)**, **Zigbee Ch 26 (`2480`)** | Data Ch 34–36 (`2474–2478`), **BLE Adv Ch 39 (`2480`)** | **最佳净空区 #3**（注：Ch 26 紧邻 `2483.5 MHz` 禁带，FCC 限制最大发射功率常需降回 $+5\text{--}+10\text{ dBm}$[7]） |

**一张表看清铁律**：在标准企业/家庭 Wi-Fi `1 / 6 / 11` 三信道满铺的环境中，16 个 Zigbee/Thread 信道有 **12 个被正面碾压**，**唯有 `Ch 15`、`Ch 20`、`Ch 25`、`Ch 26` 这 4 个信道落在非重叠空隙里**（其中 `Ch 25` 兼具远离 Wi-Fi Ch 11 主瓣与无需像 `Ch 26` 那样大幅削减 FCC 带边功率的双重优势，是工程首选频点；若欧洲/国内现场有人违规开启了 Wi-Fi Ch 13 `2472 MHz` 或 `40 MHz` 宽信道绑定，则 `Ch 15/20/25` 也会沦陷，只剩 `Ch 26` 边缘求生）。

## 3. 板级同机时域协调：硬件 PTA 三线握手机制

当 Wi-Fi 与 BLE/Zigbee 集成在同一台网关或终端主板上时，由于近场耦合极强，单靠错开频率仍可能发生带外阻塞，必须启用 IEEE 802.15.2 演进而来的硬件 **PTA（Packet Traffic Arbitration，包流量仲裁）三线接口**[1][8]：

```text
 [802.15.4 / BLE 协处理器]                                [Wi-Fi 主芯片内嵌 PTA 仲裁器]
        GPIO_REQ  ─────────── REQUEST (申请占用空口) ───────────►
        GPIO_PRI  ─────────── PRIORITY (高=ACK/锚点, 低=扫描) ──►  比较当前 Wi-Fi 状态与优先级
        GPIO_GNT  ◄────────── GRANT (批准发射/静默 Wi-Fi PA) ────
```

1. **`REQUEST`（请求线，从机 $\to$ Wi-Fi）**：BLE 或 802.15.4 准备收发前提前 $50\text{--}120\,\mu\text{s}$ 拉高，直至本帧（含等待对端 `Imm-ACK` 的 $544\,\mu\text{s}$ 窗口）彻底结束才释放；
2. **`PRIORITY`（优先级线，从机 $\to$ Wi-Fi）**：区分生死帧与普通帧。例如 BLE 连接监督超时（Supervision Timeout）前的最后一个锚点事件、802.15.4 正在回传的硬件 `Imm-ACK` 拉高为**高优先级**；后台被动扫描拉低为**低优先级**；
3. **`GRANT`（授权线，Wi-Fi $\to$ 从机）**：若 `PRIORITY = High` 且 Wi-Fi 当前未在发送不可打断的信标帧（Beacon），Wi-Fi 仲裁器在 $\le 25\,\mu\text{s}$ 内拉有效 `GRANT`，同时切断自身 Wi-Fi PA 发射（若空间隔离度不足以支持同时接收，则连射频开关一并切给从机）；若未获 `GRANT`，从机中止本次发送并进入 MAC 退避，避免同板撞车白费电量（关于 PTA 电平采样微秒级波形与 AFH 跳频重映射公式，详见配套篇 `wifi-coexistence-ble-zigbee`）。

## 4. Sub-GHz 免授权频谱协调：占空比（Duty Cycle）vs LBT + AFA 手算

转到 Sub-GHz 频段（无 Wi-Fi 干扰），频谱变成窄带 LPWAN（LoRaWAN、Wi-SUN、Sigfox、无线表计）之间的共享博弈，各国无线电法规用两条截然不同的物理杠杆强制公平共享：

### 4.1 欧洲 ETSI EN 300 220 占空比硬上限手算

在欧洲 `868.0–868.6 MHz` 核心上行子带（Sub-band g1，最大 ERP $+14\text{ dBm}$），若不采用 LBT+AFA，法规强制要求单台设备的**每小时累计发射占空比 $\text{DC} \le 1\%$**[9]，即每 $3{,}600\text{ s}$ 内总空中发射时长上限为：

$$
T_{\text{TX,max/hr}} = 3{,}600\text{ s} \times 1\% = \mathbf{36.0\text{ s/h}}
$$

用该硬红线核算一包 24 字节应用载荷（总 LoRa PHY 载荷 37 字节，带宽 $125\text{ kHz}$，编码率 $4/5$，8 符号前导码）在不同扩频因子下的**单设备每小时法定包数极限**：

- **近处 SF7**：符号周期 $T_s = \frac{2^7}{125\text{ kHz}} = 1.024\text{ ms}$，单帧空口时长 $T_{\text{ToA}} \approx \mathbf{71.9\text{ ms}}$ $\implies$ 每小时最多发 $\lfloor 36 / 0.0719 \rfloor = \mathbf{500\text{ 包/h}}$（最快每 $7.2\text{ s}$ 一包）；
- **远距极限 SF12**：符号周期 $T_s = \frac{2^{12}}{125\text{ kHz}} = 32.768\text{ ms}$，单帧空口时长暴涨 $26$ 倍至 $T_{\text{ToA}} \approx \mathbf{1{,}974\text{ ms}}$ $\implies$ 每小时最多只能发 $\lfloor 36 / 1.974 \rfloor = \mathbf{18\text{ 包/h}}$（两次发包平均间隔不得短于 **$200\text{ s}$**）！

不仅终端受限，**LoRaWAN 网关同样是一台免授权射频设备**！如果一台网关在 $1\%$ 子带上需要给 500 个 SF12 节点回下行确认（`Confirmed Uplink` ACK，单帧约 $1.15\text{ s}$），每小时最多只能回 $\lfloor 36 / 1.15 \rfloor = \mathbf{31\text{ 个 ACK}}$——这就是为什么 LoRaWAN 架构严禁对海量节点全部开启 `Confirmed Uplink`（网关下行占空比会率先枯竭瘫痪，工程上必须利用 `869.525 MHz` $+27\text{ dBm}$ / **$10\%$ 占空比**的 g3 子带专门承载 `RX2` 下行）[10]。

### 4.2 先听后发 + 自适应频率捷变（LBT + AFA）与隐藏终端代价

根据 ETSI EN 300 220-1（及日本 ARIB STD-T108 920 MHz 强制 LBT 规则），若设备在发射前执行不少于 $t_{\text{CCA}} = 5\text{ ms}$ 的空闲信道监听（门限约 $-80\text{ dBm}$ 至 $-85\text{ dBm}$），遇到信道忙则自动跳到另一空闲频点（AFA），单信道占空比上限可从 $1\%$ 放宽至 **$2.8\%$（多子带累计可达 $100\text{ s/h}$）**[9]。但 LBT 在广域 LPWAN 中有明显边界：

1. **大半径星形网的隐藏终端失效**：节点 A 在网关以北 $3\text{ km}$，节点 B 在网关以南 $3\text{ km}$，两者相距 $6\text{ km}$ 互相完全听不到对方（LBT 全判为空闲），同时发射仍在网关天线上碰撞，网络容量上限依然收敛回纯/分槽 ALOHA（最大信道归一化吞吐 $\frac{1}{2e} \approx 18.4\%$）[10]；
2. **监听底电开销**：每次发包前多开 $5\text{ ms}$ 接收机（约 $6\text{--}10\text{ mA}$），对仅发 $2\text{ ms}$ 高速 FSK 短帧的超低功耗节点会使单次通信能耗增加 $15\%\text{--}25\%$。

## 5. 失效边界与现场共存治理清单

1. **Wi-Fi `40 MHz` 宽信道与"自动信道（Auto-Channel）"毁灭静态规划**：只要园区 IT 管理员在 2.4 GHz AP 上勾选了 `20/40 MHz Auto` 或每晚自动扫频跳信道，原本留给 Zigbee 的 `Ch 15` 和 `Ch 20` 缝隙瞬间被 $40\text{ MHz}$ 主瓣填平，邻居 AP 跳到 Ch 3 / Ch 8 更会把整个频段涂满。**治理红线**：企业与医院园区必须由 IT 与楼宇自控联合签发《2.4 GHz 频谱冻结基线》——**强制 2.4 GHz Wi-Fi 锁死 `20 MHz` 带宽、仅用 `Ch 1/6/11`、将高吞吐终端引导（Band Steering）至 5 GHz / 6 GHz，并把 2.4 GHz AP 发射功率下调至 $+11\text{--}+14\text{ dBm}$**。
2. **非通信工业与消费干扰源无视任何协议**：茶水间微波炉磁控管泄漏（以 $2450\text{ MHz}$ 为中心扫过 `2430–2470 MHz`，脉冲峰值功率比通信信号高出 $30\text{ dB}$ 以上，直接盖死 Wi-Fi Ch 6/11 与 Zigbee Ch 16–24）、未屏蔽的 USB 3.0 线缆宽带白噪声（覆盖 `2.4–2.5 GHz`）[11]。此类宽带物理干扰无法靠 PTA 协调，只能靠物理距离拉远（自由空间距离每翻一倍衰减 $6\text{ dB}$，室内障碍下衰减 $9\text{--}12\text{ dB}$）、选 `Zigbee Ch 15 / 26` 避开 `2450 MHz` 中心，或改走 Sub-GHz / 有线总线。
3. **同频网关紧贴安装的自残**：弱电井里施工队常把 Wi-Fi AP 和 Zigbee/BLE 网关用扎带绑在同一块金属托盘上（间距 $<10\text{ cm}$）。近场高达 $-15\text{ dBm}$ 的带外辐射会让接收机前端 LNA 彻底阻塞脱敏——现场安装规范必须强制**异制式网关/AP 物理间距 $\ge 1.5\text{--}2.0\text{ m}$**（约 $55\text{--}60\text{ dB}$ 空间隔离度）。

## 参考文献

[1] IEEE, *IEEE Recommended Practice for Information Technology — Coexistence of Wireless Personal Area Networks with Other Wireless Devices Operating in Unlicensed Frequency Bands*, IEEE Std 802.15.2-2003.

[2] S. Pollin et al., "Distributed Cognitive Coexistence of 802.15.4 with 802.11," in *Proc. 1st International Conference on CrownCom*, Jun. 2006, pp. 1–5.

[3] R. D. Gomes, M. A. Alencar, M. S. Fonseca, and I. E. Fonseca, "IoT Coexistence in ISM Bands: A Survey," *IEEE Access*, vol. 8, pp. 183955–183978, 2020.

[4] IEEE, *IEEE Standard for Information Technology — Wireless LAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications*, IEEE Std 802.11-2020（2.4 GHz 信道中心频率与 `-62 dBm` ED-CCA 规范）.

[5] IEEE, *IEEE Standard for Low-Rate Wireless Networks*, IEEE Std 802.15.4-2020（2450 MHz O-QPSK 信道 `11–26` 频率公式与 CCA Mode 1/2/3 定义）.

[6] Bluetooth SIG, *Bluetooth Core Specification*, v5.4, Vol. 6, Part A, Section 2（RF Channels `0–39` 与 Advertising Channels `37/38/39` 频率映射）.

[7] U.S. FCC, 47 CFR Part 15, §15.247 & §15.205（`2483.5 MHz` 受限频段带外辐射限制对 Zigbee Ch 26 发射功率的约束）.

[8] Silicon Labs, *AN1017: Zigbee and Thread Coexistence with Wi-Fi*, Application Note Rev. 1.7, 2022.

[9] ETSI, *Short Range Devices (SRD) Operating in the Frequency Range 25 MHz to 1 000 MHz; Part 1 & Part 2*, ETSI EN 300 220-1 v3.1.1 / EN 300 220-2 v3.2.1, 2018（占空比 $0.1\%/1\%/10\%$ 与 LBT+AFA 条款）.

[10] F. Adelantado et al., "Understanding the Limits of LoRaWAN," *IEEE Communications Magazine*, vol. 55, no. 9, pp. 34–40, Sep. 2017.

[11] ETSI, *Wideband Transmission Systems; Data Transmission Equipment Operating in the 2.4 GHz Band*, ETSI EN 300 328, v2.2.2, 2019.
