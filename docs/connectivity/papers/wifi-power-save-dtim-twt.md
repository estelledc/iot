---
schema_version: '1.0'
id: wifi-power-save-dtim-twt
title: WiFi省电机制DTIM/TWT在IoT中的配置
layer: 2
content_type: tutorial
difficulty: intermediate
reading_time: 14
prerequisites:
  - wifi-6-ofdma-mu-mimo-iot
tags:
  - DTIM
  - TWT
  - PSM
  - 省电
  - Beacon
  - IoT功耗
  - 802.11ax
---
# WiFi省电机制DTIM/TWT在IoT中的配置

一块容量 $1500\text{ mAh}$ 的 CR123A 锂电池若要在温湿度传感器或智能门锁中维持 $2$ 年（$17{,}520\text{ h}$）寿命，扣去自放电与截止电压折损（按 $85\%$ 可用容量 $1275\text{ mAh}$ 计），全系统允许的平均工作电流上限仅为 **$72.8\ \mu\text{A}$**。然而主流 $2.4\text{ GHz}$ Wi-Fi SoC 在打开接收机持续监听信道（Active RX）时的电流高达 $60\text{--}100\text{ mA}$——相差超过一千倍，不关射频连一整天都撑不过去[4]。

传统 IEEE 802.11 省电模式（Legacy PSM）靠周期性起床听接入点（AP）的信标帧（Beacon）与**交付流量指示图（Delivery Traffic Indication Map, DTIM）**省电，但它有两个无法回避的工程硬伤：一是即使整整一小时没有任何业务数据，终端仍被迫每隔几百毫秒打开射频听一次 Beacon，且局域网内的 ARP、mDNS、DHCP 广播帧会在每个 DTIM 周期把所有休眠设备集体吵醒；二是 AP 的缓存超时限制使睡眠间隔很难拉长到数秒以上。IEEE 802.11ax（Wi-Fi 6）引入的**目标唤醒时间（Target Wake Time, TWT）**允许终端与 AP 按微秒级尾数-指数公式单独签约唤醒时刻，可将睡眠周期直接推至分钟乃至小时级，彻底砍掉无效信标监听[1][2][3]。

## 一、从 Legacy PSM / DTIM 到 Wi-Fi 6 TWT 的帧结构与交互拆解

### 1. TIM / DTIM 信息元素字节结构与唤醒时序
在 Legacy PSM 下，站点（STA）发送帧控制字段 `Power Management (PM) = 1` 的 Null Data 帧通知 AP 进入休眠；AP 开始为该 STA 缓存下行单播帧（按关联标识符 `AID` 索引，$1 \le \text{AID} \le 2007$），并在每帧 Beacon（间隔通常为 $100\text{ TU} = 100 \times 1024\ \mu\text{s} = 102.4\text{ ms}$）中携带 **TIM 信息元素（`Element ID = 5`）**[1]：

```text
|<-------------------------------- IEEE 802.11 TIM 信息元素 (Element ID = 5) -------------------------------->|
+--------------+----------+--------------+---------------+--------------------------+-------------------------+
| Element ID   | Length   | DTIM Count   | DTIM Period   | Bitmap Control           | Partial Virtual Bitmap  |
| 1 B (= 5)    | 1 B      | 1 B (倒计数) | 1 B (周期 N)  | 1 B: Bit0=组播, Bit1~7偏移| 1 ~ 251 B (按位映射 AID) |
+--------------+----------+--------------+---------------+--------------------------+-------------------------+
  * DTIM Count = 0 的那一帧 Beacon 即为 DTIM Beacon; 紧跟其后 AP 立即广播所有缓存的组播/广播帧
  * Partial Virtual Bitmap 第 k 位为 1 表示 AID=k 的休眠 STA 有缓存单播帧待取
```

- **单播拉取瓶颈（PS-Poll vs U-APSD）**：早期 STA 看到自己的 `AID` 置位后发送 `PS-Poll` 控制帧，每发一次只能取回 1 帧缓存数据，多帧下行往返极慢；IEEE 802.11e 引入 **U-APSD（WMM-PS）** 后，STA 发送一帧上行 QoS Null 触发帧即可让 AP 在同一服务期（Service Period, SP）连续倾泻多帧缓存下行数据，直至帧头标记 `EOSP = 1` 立即重新入睡[1]。
- **Listen Interval 跳听与组播冲突**：STA 关联时可声明 `Listen Interval = L`（每隔 $L$ 个 Beacon 才醒一次），跳过中间的 DTIM Beacon 以进一步省电，但代价是**必然漏掉休眠期间 AP 在 `DTIM Count = 0` 后直接广播发出的 ARP 请求或组播控制帧**，导致局域网主机 ping 不通该设备。

### 2. IEEE 802.11ax TWT 信息元素与唤醒周期编码公式
Wi-Fi 6 的 **Individual TWT（个体 TWT）** 彻底解除 STA 对 Beacon TIM 的绑定[2][3]。关联后 STA 与 AP 交换 TWT Setup Action 帧协商出一组专属唤醒日程，核心参数封装在 **TWT Element（`Element ID = 216`）** 中：

```text
|<------------------------------------- IEEE 802.11ax Individual TWT 参数集字段 ------------------------------------->|
+-------------------+-----------------------+-----------------------+--------------------+-----------+---------------+
| Request Type      | Target Wake Time      | Min Wake Duration     | Wake Interval      | TWT       | NDP Paging    |
| 2 B (含5位指数 E) | 8 B (TSF 微秒绝对时刻)| 1 B (单位 256 us/1TU) | Mantissa M (2 B)   | Channel   | (可选 4 B)    |
+-------------------+-----------------------+-----------------------+--------------------+-----------+---------------+
  Request Type 内部位域: [Setup Cmd: 3b] [Trigger: 1b] [Implicit: 1b] [Flow Type: 1b] [Flow ID: 3b] [Exponent E: 5b] [Prot: 1b]
```

两个决定功耗账本的核心编码公式（出自 IEEE Std 802.11ax-2021 Clause 9.4.2.199[2]）：
1. **TWT 唤醒间隔 $T_{\text{wake}}$**：由 16 位无符号尾数 $M$（`Wake Interval Mantissa`）与 5 位无符号指数 $E$（`Wake Interval Exponent`, $0 \le E \le 31$）共同决定，单位为微秒（$\mu\text{s}$）：

    $$T_{\text{wake}} = M \times 2^E \quad (\mu\text{s})$$

    例如取 $M = 58{,}594,\ E = 10$，则 $T_{\text{wake}} = 58{,}594 \times 1024\ \mu\text{s} = 60{,}000{,}256\ \mu\text{s} \approx \mathbf{60.0\text{ s}}$；若取 $M = 54{,}932,\ E = 16$，则 $T_{\text{wake}} \approx \mathbf{3600.0\text{ s} = 1\text{ 小时}}$。
2. **单次最小唤醒窗口 $T_{\text{SP}}$**：由 `Nominal Minimum TWT Wake Duration`（8 位字段 $D$）及 `Control` 字节中的 `Wake Duration Unit` 位（$u=0$ 代表 $256\ \mu\text{s}$，$u=1$ 代表 $1\text{ TU} = 1024\ \mu\text{s}$）决定。在 **Implicit（隐式）+ Unannounced（免通告 `Flow Type=1`）** 组合下，双方按固定周期 $T_{\text{wake}}$ 自动推进下一次唤醒时刻，无需每次重发协商帧，且 STA 一醒即可直接接收触发帧或发送数据，控制信令压缩到极致[3]。

## 二、平均电流数学模型与 CR123A 电池寿命不跳步手算

### 1. 含晶振频偏保护窗的电荷平衡方程
低功耗 Wi-Fi 传感器在睡眠期间依靠低频实时时钟（RTC，频率 $32.768\text{ kHz}$）计时。设 AP 主时钟频偏为 $\pm \delta_{\text{AP}}$，终端睡眠时钟频偏为 $\pm \delta_{\text{STA}}$（单位均为 $\text{ppm} = 10^{-6}$）。经过睡眠时长 $T_{\text{sleep}}$ 后，为保证最坏双向反向漂移下仍不漏收 AP 在目标时刻发出的 Beacon 或 TWT Trigger 帧，终端**必须提前打开接收机的保护时间（Guard Time）**为：

$$T_{\text{guard}} = (\lvert \delta_{\text{AP}} \rvert + \lvert \delta_{\text{STA}} \rvert) \times 10^{-6} \cdot T_{\text{sleep}}$$

（若考虑唤醒抖动与双侧对称容差，接收窗口总展宽通常取 $1.5 \sim 2 \times T_{\text{guard}}$。）

在任意周期 $T_{\text{cycle}}$ 内，将射频与 MCU 的电流剖面分解为深度/轻度睡眠底座电流 $I_{\text{sleep}}$、每次监听唤醒（含射频锁相环稳定、保护窗等待与帧接收）的电荷消耗 $Q_{\text{listen}}$、以及每次业务上报（每 $T_{\text{data}}$ 秒一次）的收发总电荷 $Q_{\text{txrx}}$，则稳态平均电流 $I_{\text{avg}}$ 为：

$$I_{\text{avg}} = I_{\text{sleep}} + \frac{Q_{\text{listen}}(T_{\text{wake}})}{T_{\text{wake}}} + \frac{Q_{\text{txrx}}}{T_{\text{data}}}$$

### 2. 三种省电配置下的完整电量手算对比
**硬件与业务基准参数**（参考 ESP32-C6 Wi-Fi 6 SoC 实测档位[4]）：
- 供电电池：CR123A 锂锰电池，标称 $1500\text{ mAh}$，扣除自放电与低温裕度后可用容量 $C_{\text{eff}} = \mathbf{1275\text{ mAh}}$；
- 保持关联态 Light-Sleep 底座电流（SRAM 保持 + 外置 $32.768\text{ kHz}$ 晶振）：$I_{\text{sleep}} = 35\ \mu\text{A} = \mathbf{0.035\text{ mA}}$；
- 时钟精度：AP 晶振 $\pm 20\text{ ppm}$，终端外置 $32.768\text{ kHz}$ 晶振 $\pm 20\text{ ppm}$，合计数率差上限 $\Delta \delta = 40\text{ ppm}$（注意：若省掉外置晶振改用片内 RC 振荡器，$\delta_{\text{STA}} \approx \pm 500\text{ ppm}$，保护窗会暴涨 $13$ 倍！）；
- 射频电流：监听接收 $I_{\text{rx}} = 62\text{ mA}$，发射（$+15\text{ dBm}$）$I_{\text{tx}} = 210\text{ mA}$，PLL 唤醒/休眠过渡开销折合每次 $Q_{\text{boot}} = 0.08\text{ mA}\cdot\text{s}$；
- 业务流量：每 **$T_{\text{data}} = 60\text{ s}$** 上报一次 $128\text{ B}$ 加密遥测包并收应用层确认（有效发射 $1.2\text{ ms}$ + 接收与协议栈处理 $4.5\text{ ms}$）：

    $$Q_{\text{txrx}} = 0.08 + 210 \times 0.0012 + 62 \times 0.0045 = 0.08 + 0.252 + 0.279 = \mathbf{0.611\text{ mA}\cdot\text{s}}$$

    仅业务数据本身分摊到 $60\text{ s}$ 的平均电流贡献极小：$\frac{0.611}{60} = 0.0102\text{ mA} = \mathbf{10.2\ \mu\text{A}}$。真正的胜负手全在监听唤醒项 $\frac{Q_{\text{listen}}}{T_{\text{wake}}}$！

下面逐项手算三种配置的电流与续航：

1. **方案 A：Legacy PSM 默认配置（`Beacon = 102.4 ms`, `DTIM = 3` $\Rightarrow T_{\text{wake}} = 0.3072\text{ s}$）**
    - 保护时间：$T_{\text{guard}} = 40 \times 10^{-6} \times 0.3072\text{ s} = 12.3\ \mu\text{s}$（极小，受限于 AP 信标信道争用抖动，实际每次听 Beacon 射频开启 $T_{\text{rx, bcn}} \approx 2.8\text{ ms}$）；
    - 单次听信标电荷：$Q_{\text{listen, A}} = 0.08 + 62 \times 0.0028 = 0.2536\text{ mA}\cdot\text{s}$；
    - 平均电流：

        $$I_{\text{avg, A}} = 0.035 + \frac{0.2536}{0.3072} + 0.0102 = 0.035 + 0.8255 + 0.0102 = \mathbf{0.871\text{ mA}\ (871\ \mu\text{A})}$$

    - 电池理论续航：$T_{\text{life, A}} = \frac{1275\text{ mAh}}{0.871\text{ mA}} = 1464\text{ h} \approx \mathbf{61.0\text{ 天}}$（绝大部分电量都烧在每秒 3.25 次空听 Beacon 上，若局域网还有广播包，续航跌破 40 天）。

2. **方案 B：Legacy PSM 拉大跳听（`Listen Interval = 10` $\Rightarrow T_{\text{wake}} = 1.024\text{ s}$）**
    - 保护时间：$40\text{ ppm} \times 1.024\text{ s} \approx 41\ \mu\text{s}$，单次听信标开启约 $2.9\text{ ms}$，$Q_{\text{listen, B}} = 0.08 + 62 \times 0.0029 = 0.2598\text{ mA}\cdot\text{s}$；
    - 平均电流：

        $$I_{\text{avg, B}} = 0.035 + \frac{0.2598}{1.024} + 0.0102 = 0.035 + 0.2537 + 0.0102 = \mathbf{0.299\text{ mA}\ (299\ \mu\text{A})}$$

    - 电池理论续航：$\frac{1275}{0.299} = 4264\text{ h} \approx \mathbf{177.7\text{ 天}}$（仍不到半年，且已丧失组播可达性）。

3. **方案 C：Wi-Fi 6 Individual TWT（签约 $T_{\text{wake}} = 60.0\text{ s}$，唤醒即顺带完成 $60\text{ s}$ 一次的数据收发）**
    - $60\text{ s}$ 睡眠累积的双向时钟频偏保护窗：$2 \times T_{\text{guard}} = 2 \times 40 \times 10^{-6} \times 60\text{ s} = \mathbf{4.8\text{ ms}}$；
    - 由于唤醒时刻直接与 $60\text{ s}$ 业务上报对齐合并，无需任何额外空听信标，只需把 $4.8\text{ ms}$ 频偏提前监听开销叠加进 $60\text{ s}$ 一次的业务窗口：$Q_{\text{guard}} = 62 \times 0.0048 = 0.2976\text{ mA}\cdot\text{s}$；
    - 单周期（$60\text{ s}$）总动态电荷：$Q_{\text{total, C}} = Q_{\text{txrx}} + Q_{\text{guard}} = 0.611 + 0.2976 = \mathbf{0.9086\text{ mA}\cdot\text{s}}$；
    - 平均电流：

        $$I_{\text{avg, C}} = 0.035 + \frac{0.9086}{60.0} = 0.035 + 0.0151 = \mathbf{0.0501\text{ mA}\ (50.1\ \mu\text{A})}$$

    - 电池理论续航：$\frac{1275\text{ mAh}}{0.0501\text{ mA}} = 25{,}449\text{ h} \approx \mathbf{2.91\text{ 年}}$！相比默认 `DTIM=3` 整整延长了 **$17.4$ 倍**，跨过了 $2$ 年免换电池红线。

## 三、五种 Wi-Fi 省电工作模式工程对照表

| 省电模式 | 标准依据 | 唤醒触发源 | 典型睡眠跨度 | 云端主动下行最大延迟 | 广播/组播干扰敏感度 | 适用物联网终端形态 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Active（CAM）** | IEEE 802.11-1997 | 持续开接收机 | $0\text{ ms}$ | $< 5\text{ ms}$ | 全收 | 市电摄像头、智能音箱、网关 |
| **Legacy PSM (PS-Poll)** | IEEE 802.11-2020 Cl. 11.2[1] | Beacon TIM / DTIM | $102.4\text{ ms}\text{--}2\text{ s}$ | $N_{\text{DTIM}} \times \text{BI}$（或 $L \times \text{BI}$） | **极高**（每个 DTIM 广播必醒） | 旧款 Wi-Fi 4 插座、常供电面板 |
| **WMM-PS (U-APSD)** | IEEE 802.11e / 802.11-2020 | DTIM + 上行 QoS 触发帧 | $102.4\text{ ms}\text{--}2\text{ s}$ | 同 PSM，突发多帧排空更快 | 高（仍需听 DTIM） | VoIP 对讲门铃、手持扫码枪 |
| **Individual TWT** | IEEE 802.11ax-2021 Cl. 26.8[2] | 双方签约 TSF 定时点 | $100\text{ ms}\text{--}\text{数小时}$ | 严格等于 $T_{\text{wake}}$ | **免疫**（非 TWT SP 内全关射频） | 电池门锁、温湿度计、无线水浸表 |
| **Broadcast TWT** | IEEE 802.11ax-2021 Cl. 26.8[2] | AP 信标通告公共 TWT SP | $200\text{ ms}\text{--}\text{数十秒}$ | 公共广播日程周期 | 仅在签约组播 SP 内接收 | 百节点同步轮询工业传感器群 |
| **Deep-Sleep 断连重连** | 芯片应用层电源管理 | 外部 GPIO 中断 / RTC | 数十分钟 $\sim$ 数天 | **无法主动下行**（仅上行捎带） | 完全断网免疫 | 每日上报 1–4 次的燃气/土壤节点 |

> **何时反而该选“Deep-Sleep 断连重连”而非 TWT？** 当上报间隔拉长到 **$30\text{ 分钟}$以上**且不需要云端随时远程唤醒时，保持关联态 Light-Sleep 的 $35\ \mu\text{A}$ SRAM 保活漏电会成为大头（占上例方案 C 总功耗的 $70\%$）。此时彻底断开 Wi-Fi 进入 $5\text{--}10\ \mu\text{A}$ Deep-Sleep，每次醒来花 $1.2\text{ s}$（静态 IP + 缓存 PMK/信道免全信道扫描，约消耗 $180\text{ mA}\cdot\text{s}$ 电荷，分摊到 $3600\text{ s}$ 仅 $50\ \mu\text{A}$）重连上报，无需 Wi-Fi 6 AP 配合也能拿到微安级平均功耗。

## 四、失效边界与工程避坑清单

1. **AP 最大空闲踢人超时（IEEE 802.11v `BSS Max Idle Period`）冲突**：大量企业级与家用路由器默认开启 `bss_max_idle = 300 s`（5 分钟无任何帧交互即发送 Disassociation 踢掉 STA 并释放缓存）。若终端协商了 $T_{\text{wake}} = 600\text{ s}$ 的 TWT 却未在关联请求中携带 `WNM-Sleep Mode` 或 `BSS Max Idle Period` 延长请求，每次醒来都会发现已被踢下线，被迫执行全套扫描重关联，电池寿命瞬间腰斩。
2. **省掉外置 $32.768\text{ kHz}$ 晶振导致 TWT 脱靶**：部分低成本模组为了省 $0.05$ 美元物料（BOM）成本，在睡眠态使用片内 $136\text{ kHz}$ RC 振荡器计时（温漂高达 $\pm 500 \sim \pm 1500\text{ ppm}$）。睡眠 $60\text{ s}$ 后时间误差高达 $\pm 60\text{ ms}$，远超 TWT 最小唤醒窗口 $T_{\text{SP}}$（通常 $8\text{--}32\text{ ms}$），导致终端在 AP 发送触发帧之后才醒来，连续漏收后触发 TWT 拆除（Teardown）。**凡启用 $>5\text{ s}$ 长周期 TWT 的硬件板卡，必须焊接 $\le \pm 20\text{ ppm}$ 的外置 $32.768\text{ kHz}$ 晶振并开启周期性温度校准**。
3. **家用 Wi-Fi 6 路由器 TWT 假支持与静默拒绝**：Wi-Fi CERTIFIED 6 对消费级 AP 的 Individual TWT 参数范围支持并非全量一致——部分早期家用路由器在收到 `TWT Setup Request` 时直接回复 `Reject` 或强制改写（`Dictate`）为 $<5\text{ s}$ 的短周期[3][5]。固件状态机必须编写三级自动回退链：`Individual TWT 协商 -> 校验返回码 Accept/Alternate -> 若被拒则降级为 Listen Interval=10 的 Legacy PSM -> 若上报周期 >15 min 则自动切入静态 IP Deep-Sleep 短连模式`。
4. **TCP 保活与云端 NAT 映射超时反噬省电**：若应用层维持 MQTT over TCP 长连接，家庭宽带光猫的 NAT 表项通常在 $60\text{--}300\text{ s}$ 无包时老化回收；若 MQTT `KeepAlive` 设得比 TWT 周期短，应用层定时器会强行提前打断 TWT 睡眠发心跳包。长周期 TWT 节点应优先改用基于 UDP + Connection ID 的 CoAP/DTLS 1.2/1.3（RFC 9146），把应用层心跳放宽到与 $T_{\text{wake}}$ 整数倍严格对齐。

## 参考文献

1. IEEE, *IEEE Std 802.11-2020: Wireless LAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications* (Clause 9.4.2.6 TIM Element & Clause 11.2 Power Management), Dec. 2020.
2. IEEE, *IEEE Std 802.11ax-2021: Enhancements for High-Efficiency WLAN* (Clause 9.4.2.199 TWT Element & Clause 26.8 Target Wake Time Operation), May 2021.
3. M. Nurchis and B. Bellalta, "Target Wake Time: Scheduled Access in IEEE 802.11ax WLANs," *IEEE Wireless Communications*, vol. 26, no. 2, pp. 142–150, Apr. 2019.
4. Espressif Systems, *ESP32-C6 Series Datasheet* (v1.3, Section 5.4 Current Consumption in Active and Low-Power Modes), 2024.
5. E. Khorov, A. Kiryanov, A. Lyakhov, and G. Bianchi, "A Tutorial on IEEE 802.11ax High Efficiency WLANs," *IEEE Communications Surveys & Tutorials*, vol. 21, no. 1, pp. 197–216, Firstquarter 2019.
6. C. Chen, R. A. J. Stewart, and M. Park, "Target Wake Time (TWT) Power Save for IoT Devices in IEEE 802.11ax," in *Proc. IEEE WCNC*, 2020, pp. 1–6.
