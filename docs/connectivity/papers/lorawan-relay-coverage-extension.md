---
schema_version: '1.0'
id: lorawan-relay-coverage-extension
title: LoRaWAN中继节点覆盖扩展方案
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lorawan-gateway-design-deployment
tags:
  - LoRaWAN
  - 中继
  - TS011
  - WOR
  - 覆盖扩展
  - 盲区
  - 电池
---
# LoRaWAN中继节点覆盖扩展方案

在整栋居民楼或化工厂区的 LoRaWAN 部署收尾阶段，最让工程队头疼的往往不是前 $95\%$ 的正常表计，而是藏在**地下二层水泵房、深层钢筋混凝土管廊或山脊背面阀门井**里的最后 **5～10 只“孤岛盲区表”**。即使把这些盲区终端推到极限的 `SF12`，它们离楼顶主网关仍差 $15\text{ dB}$ 链路预算；而如果为了这寥寥几只表专门在地下二层新增一台完整网关，不仅要花数百美元买 8 通道集中器硬件，还得在没有 4G 信号的地下室协调物业凿墙拉网线、接 220V 市电审批——单点补盲施工费甚至比那 10 只水表加起来还贵五倍。

为了用**零网线回程、零市电布线、百元级单通道电池硬件**啃下这种局部深层盲区，LoRa Alliance 于 2022 年正式发布了 **LoRaWAN Relay 中继规范（*TS011-1.0.0*）**：把一台同样只靠锂电池供电的单通道 `SX1262` 终端级设备钉在一楼楼梯间墙壁（既能用中高扩频看见地下二层盲区表，又能以 `SF7`～`SF9` 轻松打通楼顶主网关），做**单跳射频透明接力转发**。这一方案在物理层最大的技术挑战在于：**既然中继节点自己也只靠一颗锂电池要撑 5～10 年，不能像网关那样 24 小时常开接收机，它是如何在深睡中瞬间捕捉到盲区终端随时可能发出的上行包的？**

---

## 1. TS011 无线唤醒（Wake-on-Radio, WOR）与硬件 CAD 侦听时序

TS011 的核心功底，是用 Semtech `SX1261/1262` 芯片内置的**硬件信道活动检测（Channel Activity Detection, CAD）**与**自适应同步长/短前导无线唤醒（WOR）**，把中继节点的待机监听平均电流压进了**数十微安级**！

### 1.1 非同步长前导初捕 vs 同步后毫秒级短前导维持

中继节点（Relay）并不是时刻醒着，而是按固定周期 $T_{\text{CAD}}$（规范支持 $1\text{ s}$、$500\text{ ms}$、$250\text{ ms}$ 等，最典型省电档为 **$T_{\text{CAD}} = 1.0\text{ s}$**）在最多 2 个专用 WOR 信道上极短暂醒来做一次硬件 CAD 扫描：
- **一次硬件 CAD 有多快？** `SX1262` 无需收完整帧前导，只需抓取 **$2 \sim 4$ 个啁啾符号（Symbols）** 与本地理想啁啾做能量峰值互相关（例如在 `SF9 / 125 kHz` 下，$T_s = 4.096\text{ ms}$，一次 2 符号 CAD 加上射频锁相环启动仅需约 **$10.5\text{ ms}$**，接收峰值电流仅 $5.2\text{ mA}$）！若空口干净无啁啾，芯片在 $10.5\text{ ms}$ 内直接拉低中断脚自动掉电回睡，剩余 $989.5\text{ ms}$ 保持 $1.5\,\mu\text{A}$ 深睡！

```text
1) 首次失步盲唤醒（Unsynchronized WOR：终端不知中继何时醒，必须发 >1000ms 超长前导码全覆盖！）：
中继 CAD 轴:  ──[CAD 10ms]───────────(休眠 990 ms)───────────[CAD 10ms 命中！]──► 开窗收 WOR 帧 ──► 回 WOR ACK
终端发射轴:        [═══════════ 超长 WOR Preamble (~1025 ms) ═══════════][WOR 帧 15B] ◄──(校准中继相位!)──┘
                                                                                           │
2) 同步后日常唤醒（Synchronized WOR：终端已记住中继 CAD 精确时刻，前导瞬间缩至 15~25 ms！）：▼
终端后续上行:                                            [短前导 20ms][加密 WOR 帧]─►[标准 LoRaWAN 上行帧]
中继接力流向:                                            [CAD 命中+验 WOR MIC]─►[回 WOR ACK]─►[收上行帧]
                                                                                                 │
                                  [楼顶主网关 -> NS] ◄──(封装进 FPort 226 ForwardUplinkReq 转发)──┘
                                         │
                                         └──► (若有下行) 在中继发射后 18s (RXR 窗) 发回中继 ─► 转交终端 RX1/RX2
```

看懂上面两段图的对比，就看懂了 TS011 为什么绝不是简单的“私有透传模块”：
1. **为什么要专门发一帧 15 字节加密 `WOR Frame` + 回一帧 `WOR ACK`？**
   - **防恶意唤醒耗电攻击（Battery Exhaustion DoS）**：如果中继只要检测到任何 LoRa 前导就傻开接收机等几秒钟，附近别人家不相关的普通 LoRa 设备每发一包都会把中继唤醒抽电！TS011 规定终端在唤醒前导后紧跟一帧短小精悍的 `WOR Frame`（携带即将发送的真实业务数据信道频点、`SF` 及用会话衍生密钥 `WorSKey` 计算的 **4 字节 AES-CMAC MIC**）；中继一旦校验 `WOR Frame` 的 `DevAddr` 不在本地白名单（Relay Access Control List，最多管理 **16 台** 受控终端）或 `MIC` 错误，**立刻中断接收关机回睡**，把外部干扰损耗锁死在毫秒级。
   - **同步相位把终端超长前导砍掉 $98\%$**：在盲区终端第一次入网或长期静默失步时，终端必须硬发射一段长达 $> 1.0\text{ s}$ 的超长前导码去“逮”中继的 $1\text{ s}$ CAD 针眼（极其耗费终端自己的电池！）。一旦中继在 `WOR ACK` 中把自身距离下一次 CAD 扫描的**微秒级相位偏移（`CADPeriodicity` & `XTALAccuracy` & `PeriodOffset`）**告诉了终端，从第二包开始，盲区终端就能掐着表在中继即将睁眼的前几毫秒才发一段仅含 **$4\sim 8$ 个符号（约 $20\text{ ms}$）的短前导**，把盲区终端自己的唤醒发射开销直接砍掉 **$98\%$**！

---

## 2. 端到端安全透传结构与拉长版下行窗口（`18 s RXR`）

在中继模式下，**中继节点本身也是一台标准入网的 LoRaWAN Class A 终端**（拥有自己的 `DevAddr_Relay`、`NwkSKey_Relay` 与 `AppSKey_Relay`），它完全没有盲区子终端的 `AppSKey` 或 `NwkSKey`，无法篡改或偷窥子终端的业务明文：

```text
中继转发给主网关的 FPort = 226 (Relay专用端口) PHYPayload 嵌套结构：
+--------+--------------+--------+-----------+--------------------------+--------------------------+-----------+
| MHDR   | FHDR (中继的 | FPort  | Relay     | UplinkMetadata (6 Bytes) | 原始盲区子终端完整       | 中继计算的|
| (1 B)  | DevAddr/FCnt)| = 226  | Metadata  | [WOR信道|子终端RSSI/SNR| | PHYPayload (含子终端自   | 外层 MIC  |
|        | (7+ Bytes)   | (1 B)  |           |  子终端DR]               | 己的 MHDR..FRMPayload..MIC)| (4 B)    |
+--------+--------------+--------+-----------+--------------------------+--------------------------+-----------+
                                              |<══════ 用中继 AppSKey_Relay 加密保护后上送 NS ══════>|
```

由于多了一跳无线接力，标准 Class A 的 `1 s / 2 s` 接收窗完全来不及走完“子终端 → 中继 → 主网关 → NS → 主网关 → 中继 → 子终端”的双程接力！为此 TS011 专门重排了全套双向接收窗口时间轴：
- 盲区子终端进入中继模式后，将其上行结束后的接收窗口延迟**拉长至数十秒级**（实际交由中继直接接管子终端的近场回包时序，或等待中继从 NS 取回下行）；
- 更关键的是**中继节点自己的专用中继下行窗 `RXR`**：中继把封装好的 `FPort 226` 包发给主网关后，除了保留中继自身管理用的常规 `RX1 (1 s)` / `RX2 (2 s)` 外，会在 **$t_0 + \text{RELAY\_RXR\_DELAY}$（规范定义为 $18\text{ s}$！）** 打开专用的 **`RXR` 窗口**，接收 NS 针对刚才那台盲区子终端生成的 `ForwardDownlinkReq` 响应包，解出内层子终端下行帧后再转发给正在等待的盲区子终端！

---

## 3. 不跳步手算算例：一节 D 型锂亚电池能让中继带 10 只地下室水表撑满 8 年吗？

很多采购人员听信口头宣传以为“随便两节 5 号电池就能做中继”，上线半年中继电池就彻底耗尽导致下面 10 只水表集体断联。我们必须把 **CAD 持续监听底耗** 与 **接收+转发双倍空口耗电** 以及 **法规占空比天花板** 全部摆在明面上逐项手算！

### 3.1 硬件与业务拓扑参数设定

- **供电基准**：中继采用工业表计标准 **ER34615 D 型 $3.6\text{ V}$ $\text{Li-SOCl}_2$ 大容量锂亚电池 + 并联 HLC/超级脉冲电容**（标称容量 $19{,}000\text{ mAh}$，扣除 8 年自放电与低温裕量后按 **$75\%$ 净可用容量 $= 14{,}250\text{ mAh} = 51{,}300{,}000\text{ mC}$** 计）；射频采用 `SX1262`（深睡电流 $I_{\text{sleep}} = 2.0\,\mu\text{A}$，$+14\text{ dBm}$ 发射电流 $I_{\text{tx}} = 45\text{ mA}$，DC-DC 接收/CAD 电流 $I_{\text{rx}} = 5.2\text{ mA}$）。
- **挂载规模与速率**：该中继放置在地下一层楼梯口，固定白名单挂载 **$K = 10$ 只** 地下二层盲区水表，每只水表**每 2 小时上报 1 次**（即单表每天 $12$ 包，10 只表合计每天需中继接力转发 **$N_{\text{fwd}} = 120\text{ 包/天}$**，纯上行抄表，每天仅抽样下发 $2$ 次下行配置）。
- **两跳射频参数**：
  - **第一跳（盲区水表 $\to$ 中继，短距穿一层楼板）**：同步 WOR 与业务上行均采用 **`SF9 / 125 kHz`**（$T_s = 4.096\text{ ms}$）；水表原始 `PHYPayload = 20 B`（$\text{ToA}_1 = 185.3\text{ ms}$）；同步后短 WOR 唤醒帧收发交互（含 `WOR Frame` 接收与短 `WOR ACK` 回复）实测中继每次耗费 $T_{\text{rx,wor}} \approx 45\text{ ms}$ 接收 $+ T_{\text{tx,ack}} \approx 38\text{ ms}$ 发射；
  - **第二跳（中继 $\to$ 楼顶主网关，一楼窗口视距条件极佳）**：经 ADR 锁定在 **`SF7 / 125 kHz`**！注意 `FPort 226` 封装给原 `20 B` 载荷外层又套上了约 $19\text{ B}$ 中继头尾与元数据，使中继发往主网关的总物理帧长增至 $PL_{\text{relay}} = 39\text{ B}$——代入 `SF7` 公式算出第二跳发射时长仅为 **$\text{ToA}_2 = 82.2\text{ ms}$**（外加 `RX1/RX2/RXR` 短前导空检合计 $25\text{ ms}$）！

### 3.2 中继节点全天四笔电荷支出逐项清算

1. **第一笔（最大头！全天 $86{,}400$ 次 1 秒周期双信道 CAD 空口扫描）**：
   - 中继每 $1.0\text{ s}$ 醒来扫 2 个 WOR 信道（`SF9` 下每个信道 2 符号 CAD + 频综切换耗时约 $9.5\text{ ms}$，双信道每次共开接收机 $T_{\text{cad,dual}} = \mathbf{19.0\text{ ms}}$）：
   - 全天 CAD 总通电时长：$86{,}400 \times 0.019\text{ s} = \mathbf{1641.6\text{ s/day}}$；
   - **日均 CAD 扫描电荷**：$Q_{\text{CAD}} = 1641.6\text{ s} \times 5.2\text{ mA} = \mathbf{8536.3\text{ mC/day}}$！
2. **第二笔（每天接力处理 120 包盲区水表上行的收+发开销）**：
   - 单包中继接收总时长：收 WOR 帧 ($45\text{ ms}$) + 收水表 `SF9` 业务包 ($185.3\text{ ms}$) + 自检转发后接收窗 ($25\text{ ms}$) $= 255.3\text{ ms} \implies 0.2553 \times 5.2 = 1.33\text{ mC}$；
   - 单包中继发射总时长：回 `WOR ACK` ($38\text{ ms}$) + 用 `SF7` 向网关转发 $39\text{ B}$ 封装包 ($82.2\text{ ms}$) $= 120.2\text{ ms} \implies 0.1202 \times 45 = 5.41\text{ mC}$；
   - 120 包合计转发电荷：$Q_{\text{fwd}} = 120 \times (1.33 + 5.41) = \mathbf{808.8\text{ mC/day}}$（外加 2 次下行转发约 $35\text{ mC/day}$）。
3. **第三笔（深睡静态底流）**：
   - $Q_{\text{sleep}} = 0.002\text{ mA} \times (86400 - 1642)\text{ s} \approx \mathbf{169.5\text{ mC/day}}$。
4. **汇总日均总耗电与真实服役寿命**：

$$Q_{\text{relay, total}} = 8536.3 + 808.8 + 35.0 + 169.5 = \mathbf{9549.6\text{ mC/day}} \ (\approx 2.653\text{ mAh/day},\ \text{平均电流 } 110.5\,\mu\text{A})$$

$$\text{Life}_{\text{D-cell}} = \frac{14{,}250\text{ mAh}}{2.653\text{ mAh/day} \times 365\text{ days/yr}} = \mathbf{14.72\text{ 年}}$$

这笔账给出了两个极其宝贵的工程真相：
- **真相一**：配一节 **$19\text{ Ah}$ D 型锂亚电池**，带 10 只每两小时一报的水表**完全可以稳跑 8～10 年**；但如果贪图外壳小巧只装了一节 **$2400\text{ mAh}$ AA 电池**（可用 $1800\text{ mAh}$），光靠每秒一次的 CAD 扫描（占总耗电的 **$89.4\%$**！），哪怕一台水表都不挂，电池也会在 $\frac{1800}{2.653 \times 365} = \mathbf{1.86\text{ 年}}$ 内彻底耗干！
- **真相二（第二跳 `SF` 决定生死）**：上面算例之所以转发耗电低、不触碰占空比红线，全靠**把中继安装在一楼信号好点使第二跳跑在 `SF7`（$82.2\text{ ms}$）**！如果中继选址偷懒也塞在地下深处被迫用 `SF12` 向主网关转发 $39\text{ B}$ 大包（单包 $\text{ToA}_2$ 暴涨至 **$2.14\text{ s}$**！），不仅转发发射耗电激增 $18\times$，在 `EU868` $1\%$ 占空比下每转完一包中继就得强制闭嘴 **$212\text{ s}$（3.5 分钟）**，期间其他 9 只水表发来的包会被直接限流拒转！

---

## 4. 真实失效边界与选址架构红线

1. **TS011 严格限定“单跳受控星型扩展（最多 16 台白名单子设备）”，绝对不是多跳自组网 Mesh**：
   LoRa Alliance 之所以坚决禁止在 TS011 中引入二级、三级链式中继（Multi-hop Relay），是因为 Sub-GHz 窄带半双工信道每多跳一次，空口占用翻倍、端到端时延从 $1\text{ s}$ 放大到数十秒、且中间任一电池节点欠压都会引发整棵子树雪崩失联。**TS011 规范将单台中继的白名单子终端上限硬锁在 16 台以内**：如果某地下大型车库有 **80 只** 车位地磁或水表处于盲区，绝对不要摆 6 台电池中继去挤同一片空口，老老实实拉一根网线或用 4G 信号放大器装一台标准 8 通道微网关（Pico Gateway），五年总成本与可靠性远胜中继群！
2. **中继选址“桥头堡黄金法则”**：
   现场安装中继前必须拿手持路测仪站在拟装位置实测双向指标：**往上对主网关的信噪比必须保证稳定跑在 `SF7`～`SF9`（$\text{SNR} \ge -5\text{ dB}$），往下对所有盲区子终端在 `SF9`～`SF11` 下的丢包率 $< 2\%$**。若找不到同时看清两头的中点（例如深达地下四层的人防车库），无线单跳中继物理不可行，应改用电梯井/弱电井有线 RS-485 / M-Bus 集中上引至一楼再转 LoRaWAN。
3. **非同步重入网风暴抽干盲区子终端电池**：
   当那台一楼中继因为更换电池或物业装修被断电拆下三天时，地下二层的 10 只水表每次发包收不到 `WOR ACK`，在连续失败达到阈值后会退回**非同步盲唤醒态**——每次尝试上行都要硬发长达 $> 1.0\text{ s}$ 的满功率超长 WOR 前导码！如果固件没有设计指数退避（Exponential Backoff，如连续失联后将盲扫尝试间隔从 2 小时逐步退避至 12～24 小时），三天中继断电就可能吃掉子终端一整年的电池预算。

## 参考文献

[1] LoRa Alliance, *LoRaWAN Relay Specification v1.0.0 (TS011-1.0.0)*, Sept. 2022.
[2] Semtech Corporation, *Understanding the LoRaWAN Relay Specification and SX126x CAD/WOR Implementation*, Application Note, 2023.
[3] Semtech Corporation, *SX1261/2 Long Range, Low Power, sub-GHz RF Transceiver Datasheet* (Section 13.4 Channel Activity Detection), Rev. 2.1, Dec. 2021.
[4] C. Caillouet, M. Heusse, and F. Rousseau, "Optimal Placement of Gateways and Relays in LoRaWAN Networks," in *Proc. IEEE Global Information Infrastructure and Networking Symposium (GIIS)*, Oct. 2019.
[5] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Oct. 2020.
[6] ETSI, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz*, ETSI EN 300 220-2 V3.3.1, 2023.
