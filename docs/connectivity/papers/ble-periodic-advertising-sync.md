---
schema_version: '1.0'
id: ble-periodic-advertising-sync
title: BLE周期性广播与同步传输应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - ble-5-features-coded-phy
  - ble-power-consumption-profiling
tags:
  - BLE
  - 周期性广播
  - PAST
  - PAwR
  - Auracast
  - 同步
  - ESL
---
# BLE周期性广播与同步传输应用

## 1. 传统广播随机抖动与 ACL 连接上限在万级节点面前的双重失灵

考虑一家大型仓储超市部署 **10,000 个纽扣电池供电的电子货架标签（ESL, Electronic Shelf Label）**，要求单个接入点（AP）覆盖数千个价签，在数秒内下发变价指令并**逐一收回每个价签的刷屏确认（ACK）与电池电压告警**，同时价签电池必须撑满 $5$ 年。用 BLE 4.x 的两种传统通信模式去解这道题都会彻底碰壁：

1. **传统无连接广播（Legacy Advertising）盲扫功耗失控且无上行 ACK**：为防多设备持续碰撞，BLE 规范强制在每次传统广播间隔上叠加 $0\sim 10\text{ ms}$ 的伪随机抖动 `advDelay`[1]。接收端无法预知下一包精确到达时刻，只能高频开启高功耗射频扫描窗口（数毫安级），纽扣电池几个月即告耗尽；且纯广播单向下行，AP 根本不知道哪个价签漏收了变价指令。
2. **传统 ACL 连接模式撞死在控制器状态表上限**：BLE Central 控制器需要为每条存活连接维护独立的连接锚点、跳频状态、加密计数器与缓冲区，主流嵌入式与网关芯片并发连接上限仅为 $20\sim 32$ 条（即便分时轮询建连，与 10,000 个价签逐一握手建连、交换 GATT 再断连也要耗时数十分钟）。

BLE 5.0 引入的**周期性广播（Periodic Advertising, PA）**、BLE 5.1 的**同步转移（PAST）**以及 BLE 5.4 专为大规模双向无连接传感/价签设计的**带响应周期性广播（PAwR, Periodic Advertising with Responses）**，正是把“无连接状态零内存膨胀”与“微秒级 TDMA 同步双向时隙”合二为一的标准解法[1][2]。

---

## 2. 扩展广播指针链、`AUX_SYNC_IND` 与时钟漂移窗口展宽方程

### 2.1 三级指针引导的确定性数据信道跳频链

周期性广播将“慢速异步发现”和“精确等周期数据列车”彻底剥离到不同物理信道上（Bluetooth Core Spec v5.4, Vol 6, Part B, §2.3.4 & §4.4.2）[1]：

```text
主广播信道 (37 / 38 / 39)            数据信道 (0 ~ 36, 异步辅助)          数据信道 (0 ~ 36, CSA #2 确定性跳频, 零 advDelay!)
+-----------------------+            +--------------------------+         +-------------------+         +-------------------+
|     ADV_EXT_IND       | --AuxPtr-> |       AUX_ADV_IND        |         |   AUX_SYNC_IND    |         |   AUX_SYNC_IND    |
| (仅含扩展头指针, 极短) |            | 含 18 B SyncInfo:        | --Sync->| Event k (Ch c_k)  |         | Event k+1 (Ch c') |
+-----------------------+            | Offset/Interval/ChM/AA/  |         +-------------------+         +-------------------+
                                     | CRCInit/paEventCounter   |         |<------- 严格固定 paInterval (1.25ms 整数倍) ----->|
                                     +--------------------------+
```

- **`SyncInfo`（18 字节）核心字段**：包含下一拍同步包的精确时间偏移 `Sync Packet Offset`、严格恒定的周期 `Interval`（编码单位 $1.25\text{ ms}$，合法范围 $7.5\text{ ms} \sim 81.91875\text{ s}$，**彻底取消随机 `advDelay`**）、37 比特可用信道图 `ChM` + 广播端睡眠时钟精度 `SCA`、专用的 4 字节访问地址 `AA`、3 字节 `CRCInit` 以及当前 16 位事件计数 `paEventCounter`。
- 一旦接收机通过一次扫描拿到 `SyncInfo`，即可彻底关闭主广播信道扫描器，仅根据 `(paEventCounter, AA, ChM)` 独立运行 **CSA #2 算法**算出下一拍落在哪个数据信道，并在包到达前提前几百微秒精准开窗接收！单次 `AUX_SYNC_IND` 载荷最高 $254\text{ B}$，并可通过 `AUX_CHAIN_IND` 链式拼接至 $1650\text{ B}$[1]。

### 2.2 睡眠时钟精度（SCA）与同步接收窗口展宽公式

休眠期间主从两端依靠 $32.768\text{ kHz}$ 晶振或片内 RC 振荡器计时。设广播者（AP）睡眠时钟精度为 $\text{SCA}_{\text{AP}}$（单位：$\text{ppm}$），接收端（标签）时钟精度为 $\text{SCA}_{\text{tag}}$（单位：$\text{ppm}$），周期广播间隔为 $T_{\text{PA}}$。当连续跳过或丢包导致距上次成功收包锚点经过了 $k$ 个周期（时间跨度 $\Delta T = k \cdot T_{\text{PA}}$）时，为保证绝不漏掉包头前导码，接收端必须将提前开窗与滞后关窗总计展宽 $W_{\text{widen}}(k)$（Core Spec Vol 6 Part B §4.4.3 / §4.5.7）[1]：

$$
W_{\text{widen}}(k) = 2 \times \left(\frac{\text{SCA}_{\text{AP}} + \text{SCA}_{\text{tag}}}{10^6}\right) \cdot \left(k \cdot T_{\text{PA}}\right) + 16\ \mu\text{s}
$$

- **晶振选型对比算例**：若周期 $T_{\text{PA}} = 2.0\text{ s}$，$\text{SCA}_{\text{AP}} = 50\text{ ppm}$：
  - 标签采用外置 $20\text{ ppm}$ $32.768\text{ kHz}$ 晶振（总误差 $70\text{ ppm}$）：单周期窗口展宽仅 $2 \times 70 \times 10^{-6} \times 2.0\text{ s} + 16\ \mu\text{s} = \mathbf{296\ \mu\text{s}}$；
  - 标签为省 $0.03$ 美元 BOM 改用片内 $500\text{ ppm}$ RC 振荡器（总误差 $550\text{ ppm}$）：单周期展宽暴增至 $\mathbf{2216\ \mu\text{s}}$，一旦偶发连续丢包 $2$ 次（$k = 3$），空听窗口就拉宽至 **$6.63\text{ ms}$**，射频空转耗电反超有用收包耗电 $8$ 倍以上！因此长间隔同步节点必须焊接外部低频晶振或高频校准 RC。

### 2.3 PAST（BLE 5.1 周期性广播同步转移）

对于完全不具备扫描大内存的微型助听器或初始化入网的价签，**PAST（Periodic Advertising Sync Transfer）** 允许手机或配置网关先替它完成扫描同步，随后在一条临时短连接上发送 34 字节链路层控制包 `LL_PERIODIC_SYNC_IND`，把 `SyncInfo` 连同相对于当前连接事件计数的微秒级对齐锚点直接“喂”给目标设备，使其一步跳入同步接收态，省去全部盲扫电量[1]。

---

## 3. PAwR（BLE 5.4 带响应周期性广播）双层时隙结构

BLE 5.4 推出的 **PAwR** 在原单向 `paInterval` 内部切分出两级时分多址（TDMA）网格：**子事件（Subevents）**与**响应时隙（Response Slots）**（Core Spec v5.4, Vol 6, Part B, §4.4.2.11）[1][2]：

```text
|<======================================= paInterval (例: 1.60 s) ======================================>|
|                                                                                                        |
|-- Subevent 0 --|-- Subevent 1 --| ... |------------------------- Subevent s -------------------------|..
|<-- SE_Intvl -->|<-- SE_Intvl -->|     |<-------------------- Subevent_Interval --------------------->|
                                        |                                                              |
                                        | [AUX_SYNC_SUBEVENT_IND]       [RSP 0][RSP 1]...[RSP N_RS-1]  |
                                        | (AP 下行点名/广播指令)        (被点名标签在同一数据信道回传) |
                                        |<----- Response_Slot_Delay --->|<-Spacing->|                  |
```

四个核心硬件定时器参数：
1. `Num_Subevents`（$N_{\text{SE}} \in [1, 128]$）与 `Subevent_Interval`（步进 $1.25\text{ ms}$）：将一个大周期均分为最多 $128$ 个子事件；**每个终端只订阅自己所属的 1 个子事件（Group）**，其余 $N_{\text{SE}} - 1$ 个子事件期间彻底休眠！
2. `Response_Slot_Delay`（步进 $1.25\text{ ms}$）：子事件起始锚点到第 0 个上行响应时隙开启之间的时间间隔（必须大于下行包时长加上终端解析指令并翻转射频 TX 的处理时间）。
3. `Num_Response_Slots`（$N_{\text{RS}} \in [1, 255]$）与 `Response_Slot_Spacing`（步进 $0.125\text{ ms} = 125\ \mu\text{s}$）：若终端在下行包 `AUX_SYNC_SUBEVENT_IND` 中解析到第 $j$ 条指令点了自己的 ID，就在第 $j$ 个响应时隙内、**复用当前子事件跳到的同一个数据信道**，向 AP 发回无连接上行帧 `AUX_SYNC_SUBEVENT_RSP`[1][2]。

---

## 4. 手算算例：万级（10,000 个）电子货架标签（ESL）无连接双向时隙容量与功耗核算

下面严格遵循蓝牙 SIG **Electronic Shelf Label Profile (ESLP) v1.0** 的编址规范，手算单台超市吸顶 AP 管理 **10,000 个 ESL 价签**时的理论地址容量、双向确认吞吐率以及单标签微安级功耗账本[2]。

### 4.1 ESL 编址上限与分组映射

ESLP v1.0 为同步在同一 PAwR 列车下的每个价签分配一个 16-bit 逻辑地址：
- 高位 `Group_ID`（$7\text{ bits}$，取值 $0\sim 127$）：一对一映射到 PAwR 的子事件索引 $s \in [0, 127]$；
- 低位 `ESL_ID`（$8\text{ bits}$，单组内有效个体地址 $0\sim 254$，`0xFF` 保留作组内广播）。

因此，**单条 PAwR 广播列车原生无连接可寻址上限为**：

$$
N_{\max,\text{train}} = 128\text{ Groups} \times 255\text{ ESL\_IDs/Group} = \mathbf{32,640\text{ 个价签}}
$$

要承载 $10,000$ 个价签，我们将其均匀分配到 **$N_{\text{SE}} = 80$ 个子事件（Group $0\sim 79$）**中，每组挂载 $125$ 个价签（$< 255$，留足货架扩容裕度）。

### 4.2 时隙微秒级排布与万级双向轮询吞吐率手算

为兼顾超市金属货架走廊 $25\sim 35\text{ m}$ 覆盖半径，物理层选用 **BLE 1M PHY**（$1\ \mu\text{s/bit}$），设定大周期与子事件定时寄存器如下：
- 大周期 `paInterval`：$T_{\text{PA}} = 1.60\text{ s}$（编码值 $1280 \times 1.25\text{ ms}$）；
- 子事件数 $N_{\text{SE}} = 80$，子事件间隔 `Subevent_Interval` $= 20.0\text{ ms}$（编码值 $16 \times 1.25\text{ ms}$；校验：$80 \times 20.0\text{ ms} = 1.60\text{ s}$，恰好无重叠铺满整个周期）。

现在逐微秒核验**单个 $20.0\text{ ms}$ 子事件内部**能容纳多少个双向指令-响应事务：
1. **AP 下行包 `AUX_SYNC_SUBEVENT_IND` 时长**：设单拍同时点名本组内的 **$M = 12$ 个价签**（按 ESL TLV 格式，每条 `Ping / Display Timed Image / LED Control` 短指令占 $5\sim 6\text{ B}$，$12$ 条指令共 $72\text{ B}$ 应用净荷，加上 AES-CCM 加密载荷封装与扩展广播物理帧头共 $94\text{ B} = 752\ \mu\text{s}$）。
2. **`Response_Slot_Delay` 设定**：设为 **$2.50\text{ ms}$**（$2 \times 1.25\text{ ms} = 2500\ \mu\text{s}$）。下行包在 $752\ \mu\text{s}$ 发完后，留给被点名的 12 个价签长达 $2500 - 752 = \mathbf{1748\ \mu\text{s}}$ 的裕度完成 AES-CCM 解密、TLV 解析与 PLL 锁相环切入 TX 态。
3. **上行响应时隙排布**：设置 `Num_Response_Slots` $N_{\text{RS}} = 12$，每个时隙宽度 `Response_Slot_Spacing` $= \mathbf{1.125\text{ ms}}$（$9 \times 0.125\text{ ms} = 1125\ \mu\text{s}$）。
   - 被第 $j\ (j \in [0, 11])$ 条 TLV 点名的价签，严格在 $t = 2.50\text{ ms} + j \times 1.125\text{ ms}$ 时刻发射 `AUX_SYNC_SUBEVENT_RSP`（携带电池状态、屏幕温度与传感器状态 TLV，整帧约 $26\text{ B} = 208\ \mu\text{s}$），在 $1125\ \mu\text{s}$ 时隙内留有 $917\ \mu\text{s}$ 保护间隔，彻底杜绝相邻时隙串扰！
4. **单子事件总占用校核**：

$$
T_{\text{SE\_used}} = T_{\text{delay}} + N_{\text{RS}} \times T_{\text{spacing}} = 2.50\text{ ms} + 12 \times 1.125\text{ ms} = \mathbf{16.00\text{ ms}} < 20.00\text{ ms}
$$

每个子事件末尾还剩 $4.00\text{ ms}$ 空白窗口供 AP 切换下一拍跳频信道或插入短 ACL 连接包！

5. **万级节点全量双向点名容量结论**：
   - 单个 $1.60\text{ s}$ 周期内，AP 无连接完成的**双向（下行指令 + 上行独立 ACK）节点总数**为：

$$
C_{\text{cycle}} = N_{\text{SE}} \times N_{\text{RS}} = 80 \times 12 = \mathbf{960\text{ 个标签/周期}} \quad (\text{等效吞吐 } \mathbf{600\text{ 个双向事务/秒}})
$$

   - 对全场 **$10,000$ 个价签**完成一轮 100% 带独立上行回执的双向巡检或预置画面切换，总耗时仅为：

$$
T_{10\text{k}} = \left\lceil \frac{10,000}{960} \right\rceil \times 1.60\text{ s} = 11 \times 1.60\text{ s} = \mathbf{17.6\text{ s}}
$$

   且全过程 AP 链路层**维护的 ACL 连接数为 0**！（注：当少数价签需要传输 $8\sim 15\text{ KB}$ 全新三色电子墨水屏点阵大图时，AP 通过 PAwR 下行指令按需唤醒该价签发起几百毫秒的临时 ACL + GATT 对象传输服务 OTS 高速突发传图，传完即断，平时始终驻留在零连接 PAwR 轨道上[2]）。

### 4.3 价签端 5 年纽扣电池电流账本

每个价签每 $T_{\text{PA}} = 1.60\text{ s}$ **只唤醒监听归属自己的那 1 个子事件**（绝不监听另外 79 个子事件）：
- 设 AP 与价签均采用晶振（$\text{SCA}_{\text{AP}} + \text{SCA}_{\text{tag}} = 50 + 30 = 80\text{ ppm}$），单周期窗口展宽 $W_{\text{widen}}(1) = 2 \times 80 \times 10^{-6} \times 1.60\text{ s} + 16\ \mu\text{s} = 272\ \mu\text{s}$。
- 单次同步收听有效射频开启时长 $t_{\text{RX}} \approx 752\ \mu\text{s} + 272\ \mu\text{s} + 200\ \mu\text{s}\text{ (PLL)} \approx 1.22\text{ ms}$，按 $5.4\text{ mA}$ 接收电流计消耗电荷 $6.59\ \mu\text{C}$，加 MCU 唤醒与解密 $2.40\ \mu\text{C}$，单周期总同步电荷 $Q_{\text{sync}} \approx 9.0\ \mu\text{C}$。
- 叠加深度休眠电流 $I_{\text{sleep}} = 1.4\ \mu\text{A}$，价签全天候待机监听平均电流仅为：

$$
I_{\text{tag,avg}} = 1.4\ \mu\text{A} + \frac{9.0\ \mu\text{C}}{1.60\text{ s}} = 1.4 + 5.63 = \mathbf{7.03\ \mu\text{A}}
$$

使用两枚并联 CR2450（或单枚 $600\text{ mAh}$ 级锂锰扣式电池，扣除墨水屏每日 2 次刷屏能耗与自放电后留给射频待机 $400\text{ mAh}$），纯同步监听续航高达 $\frac{400,000\ \mu\text{Ah}}{7.03\ \mu\text{A}} \approx 56,900\text{ h} \approx \mathbf{6.5\text{ 年}}$！

---

## 5. 失效边界与工程代价

1. **所有响应时隙锁死在同一频点带来的窄带突发团灭风险**：根据 Core Spec v5.4 §4.4.2.11，同一个子事件内的下行包 `AUX_SYNC_SUBEVENT_IND` 与紧随其后的全部 $N_{\text{RS}}$ 个上行 `AUX_SYNC_SUBEVENT_RSP` **全部运行在 CSA #2 为该子事件选定的同一个数据信道 $c_s$ 上**！如果在那 $16\text{ ms}$ 内该信道恰好撞上邻近 Wi-Fi AP 发送数据帧，不仅下行点名会丢，即便下行侥幸收到，后续 12 个价签的上行响应也会在同一脏信道上集体失败。工程上 AP 必须实时统计各信道的响应缺失率并通过 `SyncInfo` / 信道图更新（`ACAD` 通道中的 Channel Map Update Indication）动态剔除被 Wi-Fi 占用的信道。
2. **远近效应与同信道多 AP 自干扰**：同一大型卖场往往吸顶部署 $10\sim 20$ 台 ESL AP。由于 PAwR 在 37 个数据信道上伪随机跳频，不同 AP 的子事件不可避免会在空间重叠区发生时频碰撞；且价签发射功率（$0\text{ dBm}$）远低于 AP（$+10\sim +20\text{ dBm}$），邻区 AP 的强下行包极易淹没本区边缘价签发回的微弱 `AUX_SYNC_SUBEVENT_RSP`（$-85\text{ dBm}$）。多 AP 部署必须引入后端时间同步（如以太网 IEEE 1588 PTP 同步各 AP 的子事件起始边界，错峰分配下行与上行窗口，或为相邻 AP 划分正交数据信道子集）。
3. **失步后的重同步电量悬崖**：若价签被人手或金属推车连续遮挡超过 `Sync_Timeout`（例如连续丢失 $6\sim 10$ 个周期），窗口展宽成本已超过维持同步收益，链路层被迫上报 `Sync Lost`。此时如果固件立刻开启高占空比全信道扫描寻找 `ADV_EXT_IND`，几分钟的盲扫就会烧掉相当于平时数周同步待机的电量！健壮的 ESL 固件必须采用**指数退避慢扫描（或等待工作人员手持器 PAST 重新注入同步）**，严禁失步后无限全速盲扫。

---

## 6. 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Vol. 6, Part B, Sec. 2.3.4 (Extended Advertising Payload Format), Sec. 4.4.2.11 (Periodic Advertising with Responses - PAwR), and Sec. 5.1.13 (PAST), Jan. 2023.
[2] Bluetooth SIG, *Electronic Shelf Label Profile (ESLP)* and *Electronic Shelf Label Service (ESLS) Specification*, Version 1.0, Feb. 2023.
[3] M. Woolley, *Bluetooth Core Specification Version 5.4 Technical Overview* (PAwR, Encrypted Advertising Data, LE GATT Security Levels), Bluetooth SIG Technical Paper, 2023.
[4] Zephyr Project, *Periodic Advertising with Responses (PAwR) Advertiser and Synchronizer Sample Implementation Guide*, nRF Connect SDK / Zephyr v3.6, 2024.
