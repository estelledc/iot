---
schema_version: '1.0'
id: uwb-fira-car-digital-key
title: UWB FiRa数字车钥匙技术方案
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - uwb-ieee-802-15-4z-ranging
  - uwb-secure-ranging-distance-bounding
tags:
  - UWB
  - FiRa
  - CCC
  - 数字车钥匙
  - STS
  - 中继攻击
  - BLE
---
# UWB FiRa数字车钥匙技术方案

## 1. 系统矛盾：无感迎宾解锁如何兼顾“手机揣兜不掏、防中继盗车、且不抽干手机与蓄电池”？

把智能手机或智能手表变成汽车主力无感车钥匙（Passive Entry Passive Start, PEPS），必须同时满足三项相互打架的严苛车规约束：
1. **高耗电与常年待机的矛盾**：UWB 接收机开启一次监听的瞬时电流高达 $50 \sim 90\text{ mA}$。如果让汽车上的 4~6 颗 UWB 锚点和车主兜里的手机 24 小时常开 UWB 互相扫描，手机半天就烫手关机，停在机场两周的汽车 $12\text{ V}$ 铅酸小电瓶也会彻底亏电趴窝（车厂要求整车熄火静态暗电流分给数字钥匙子系统的配额通常 **$< 1.5\text{ mA}$**！）。
2. **分米级车内外切分刚需**：系统不仅要抗中继防盗，还必须精准区分**“车主站在驾驶门外 $15\text{ cm}$ 处（允许解锁车门，但严禁踩刹车一键启动引擎！）”**与**“手机放在车内中控台或后排座椅上（允许点火启动，且关门离车时绝不能把钥匙误锁在车内！）”**——只靠车顶 1 颗天线根本分不清一扇玻璃之隔的车内与车外。
3. **手机彻底没电关机后的应急兜底**：车主逛完商场手机电量 $0\%$ 自动关机黑屏时，必须仍能刷开门锁并发动汽车回家。

全球跨行业标准组织 **CCC（Car Connectivity Consortium，车联联盟）** 联合 **FiRa Consortium（Fine Ranging 联盟）** 在 **CCC Digital Key Release 3.0** 中制定了**“BLE 低功耗发现唤醒 + UWB (IEEE 802.15.4z) 安全精密定位 + NFC + 独立安全元件（SE）兜底”**的三射频协同异构架构，目前已成为 Apple CarKey、Samsung/Google Wallet 及主流新能源车型的统一量产标准。

---

## 2. BLE + UWB + NFC + SE 四模块协同架构与状态机

### 2.1 整车锚点拓扑与带外唤醒（Out-of-Band, OOB）流水线

典型量产车型在车身布置 **1 颗主蓝牙模块 + 4~6 颗 UWB 锚点**（例如四角保险杠/B 柱外侧 4 颗 + 座舱顶棚中控 1~2 颗，经高速 CAN FD 总线汇总至车身域控制器 BDC），配合主驾驶 B 柱与车内无线充电板处的 **2 颗 NFC 读卡器**：

```text
[车主手机: BLE SoC + UWB (SR100T/U1) + NFC + eSE 嵌入式安全元件]
   │
   ├─ 阶段 1 (30m ~ 10m 远距待机): 仅 BLE 低占空比扫描/广播 (< 50 μA 级)! UWB 彻底断电休眠!
   │         ──► 蓝牙发现配对车辆，建立 BLE GATT 加密通道
   │
   ├─ 阶段 2 (密钥派生与带外时隙协商 OOB):
   │         ──► 手机 eSE 与车端 SE 完成双向椭圆曲线认证 (标准/快速事务 Transaction)
   │         ──► 派生当次会话独占的 128-bit UWB `URSK` (UWB Ranging Secret Key) 及 STS IV
   │         ──► 经 BLE 下发 FiRa 测距参数: 信道(Ch9)、Ranging Block 周期(如 96/192ms)、各锚点微时隙表
   │
   ├─ 阶段 3 (10m ~ 0m 抵近交互): 按预排好的毫微秒时刻表定频唤醒 UWB!
   │         ──► 跑一对多广播非对称 DS-TWR + Config 1/3 动态 STS (单轮 6 帧仅开射频 ~2 ms!)
   │         ──► 多锚点距离向量 [d_1..d_5] + CIR 特征送入车端定位引擎划定三区动作:
   │             • 迎宾区 (Welcome Zone: 3m ~ 6m)  ──► 点亮迎宾灯、展开隐藏门把手
   │             • 解锁区 (Unlock Zone:  < 1.5m)   ──► 拉门把手或走近无感解锁；远离 > 2.5m 自动落锁
   │             • 启动区 (Interior Zone: 座舱内部) ──► 允许踩制动踏板挂挡行驶
   │
   └─ 应急分支 (手机 0% 电量黑屏关机):
             ──► 手机主板断电后，残余电量仍支持 NFC 控制器 + eSE 被动感应刷 B 柱解锁、贴中控点火!
```

### 2.2 FiRa 时间分层调度结构：Block $\to$ Round $\to$ Slot

为了把 UWB 射频开启占空比压到 **$1\% \sim 2\%$** 以内，FiRa MAC 将时间严格切分为三级嵌套网格：

```text
|<============================= 1 个 Ranging Block (例如 T_block = 192 ms) =============================>|
|                                                                                                        |
| [ Ranging Round 0 (活跃测距轮, 约 6~10 ms) ]  [            长达 ~184 ms 的 UWB 深度断电休眠期         ] |
| ┌──────┬──────┬──────┬──────┬──────┬──────┐                                                            |
| │Slot 0│Slot 1│Slot 2│Slot 3│Slot 4│Slot 5│   (注: 活跃轮索引由加密 Hopping 伪随机跳变，防定时狙击干扰)|
| │ RCM  │ Poll │Resp 1│Resp 2│Resp 3│Final │                                                            |
| └──────┴──────┴──────┴──────┴──────┴──────┘                                                            |
  每 Slot 宽 1~2 ms (1200~2400 RSTU, 1 RSTU = 1/1200 ms ≈ 0.833 μs)
```

1. **一对多测距大幅省电**：手机作为 Initiator（或车作为 Controller/Initiator）在一个 Round 内无需跟 5 个车端锚点各做一遍独立三帧握手（那需要 15 个 Slot），而是发 **1 帧 `Ranging Initiation (Poll)`** $\to$ 车上 5 个锚点按 Slot 2..6 依次回 **`Ranging Response 1..5`** $\to$ 手机发 **1 帧 `Ranging Final`** 广播收尾！7 个短帧在 **$7 \sim 10\text{ ms}$** 内一气呵成，随后 UWB 芯片立刻断电休眠 $182\text{ ms}$。
2. **动态 STS 密钥派生树**：车端 SE 与手机 eSE 绝不把主车钥匙长期私钥喂给 UWB 射频芯片，而是每次建连由 SE 内部通过 `HKDF / AES-CMAC` 派生出一次性会话根密钥 `URSK`，再由 UWB 子系统按 `Ranging Block Index` 动态滚动更新每轮的 `dURSK` 与 `StsCounter`，实现前向与后向会话隔离。

---

## 3. 定量算例：一对多车钥匙测距占空比功耗账本与车内外切分判据

### 3.1 算例一：迎宾跟踪期手机与车端 UWB 的真实平均电流核算

设车主走入距离车辆 $8\text{ m}$ 范围触发 UWB 跟踪，FiRa 会话参数配置为：
- 测距块周期 $T_{\text{block}} = 200\text{ ms}$（刷新率 $5\text{ Hz}$，车主步行速度 $1.4\text{ m/s}$ 下每步仅移动 $28\text{ cm}$，完全无感跟手）；
- 每轮采用 **1 手机对 5 车端锚点** 广播 DS-TWR（共 2 次 TX + 5 次 RX）：
    - 单帧 `Config 3`（纯同步头 + $64\ \mu\text{s}$ STS）空中时长 $T_{\text{pkt}} \approx 180\ \mu\text{s}$；
    - 计入每次收发前的 PLL 唤醒锁相与保护余量，手机单次 TX 耗电窗口约 $350\ \mu\text{s}$ @ $55\text{ mA}$；单次 RX 窗口约 $400\ \mu\text{s}$ @ $75\text{ mA}$；深睡底流 $I_{\text{uwb\_sleep}} = 5\ \mu\text{A}$。

逐步核算手机侧 UWB 芯片在活跃迎宾期的均摊电流：
1. 每 $200\text{ ms}$ 周期内的单轮总电荷消耗 $Q_{\text{round}}$：

    $$Q_{\text{round}} = 2 \times (55\text{ mA} \times 0.35\text{ ms}) + 5 \times (75\text{ mA} \times 0.40\text{ ms}) = 38.5\ \mu\text{C} + 150.0\ \mu\text{C} = \mathbf{188.5\ \mu\text{C}}$$

2. 折算 $5\text{ Hz}$ 连续测距下的**平均电流 $I_{\text{avg}}$ 与射频占空比**：

    $$\text{Duty Cycle} = \frac{2\times 0.35 + 5\times 0.40}{200\text{ ms}} = \frac{2.7\text{ ms}}{200\text{ ms}} = \mathbf{1.35\%}$$

    $$I_{\text{avg}} = 0.005\text{ mA} + \frac{188.5\ \mu\text{A}\cdot\text{s}}{0.200\text{ s}} = 0.005 + 0.9425 \approx \mathbf{0.95\text{ mA}}$$

**账本结论**：尽管 UWB 瞬时接收峰值高达 $75\text{ mA}$，依靠“BLE 远距守门（平时 $0\text{ mA}$ UWB）+ FiRa $1.35\%$ 极低占空比一对多广播时隙”，即使车主在车边站着聊天半小时，UWB 平均电流也还**不到 $1\text{ mA}$**（半小时仅耗掉手机 $4000\text{ mAh}$ 电池的 $0.012\%$！）；一旦车主锁车走出 $15\text{ m}$ 或长时间静止不移动，车端立即挂起 UWB 会话退回微安级 BLE 监听。

### 3.2 算例二：一窗之隔（$15\text{ cm}$）的车内 vs 车外切分为什么不能只做几何三边交会？

设汽车左前门玻璃宽厚比极薄：车主把手机揣在牛仔裤右兜紧贴主驾车门外侧（真实坐标在车门基准线外 $+12\text{ cm}$），而左兜遮挡了左前保险杠锚点 $A_1$，导致 $A_1$ 测距出现 $+22\text{ cm}$ 的人体穿透延迟正偏置——如果定位算法只用 4 个外圈锚点的距离解纯几何最小二乘，正偏置会把解算点硬生生**往车厢内部推过车门线 $-8\text{ cm}$，误判钥匙在车内允许熊孩子踩刹车挂挡把车开走（严重功能安全事故！）**！

因此量产车端定位引擎采用**“车内外锚点差分约束 + CIR 多径特征分类器”双保险**：
- 在座舱顶棚正中央额外部署一颗朝向车内的锚点 $A_{\text{in}}$：真在车内时，$A_{\text{in}}$ 拥有极高首达径信噪比（强 LOS），而车外保险杠锚点被金属车门板大幅衰减；真在门外紧贴玻璃时，外侧 B 柱/后视镜锚点呈现无遮挡纯净首达峰，而车内锚点经历斜穿车架遮挡；
- 将全部 $5\sim 6$ 颗锚点的 **`[DS-TWR 距离 d_i, 首达径功率 P_FP,i, 总功率比 P_FP,i/P_total,i, CIR 上升沿陡度]`** 组合成特征向量输入轻量级梯度提升树/神经网络分类器，在贴门 $\pm 10\text{ cm}$ 边界实现 $>99.5\%$ 的车内外判别准确率。

---

## 4. 真实失效边界与车规量产痛点

1. **人体“坐压遮挡（Back-Pocket Occlusion）”死角**：车主把手机揣在屁股后裤兜里、背对车门倒退走近或坐上全包裹金属加热丝真皮座椅时，人体躯干形成超过 $25\text{ dB}$ 的宽带射频阴影。若车身只在前后保险杠对角装了 2~3 颗锚点（早期减配方案），会出现走到门前 $0.5\text{ m}$ 才突然解出距离导致拉门把手“罚站”半秒的糟糕体验——高体验车型通常不可省掉左右两侧 B 柱/门槛梁锚点（至少 $\ge 4\sim 5$ 颗锚点环绕包络）。
2. **地下车库长时间停放的防亏电保护退化**：若车主家住一楼，卧室距楼下车位恰好 $8\text{ m}$ 处于 BLE 反复连接断开的临界乒乓边缘，一晚上唤醒几百次 UWB 会抽干电瓶。车端固件必须设计**静止超时阶梯休眠策略**（如连接后钥匙距离连续 3 分钟无向车门收敛趋势，自动拉长扫描周期直至挂起无感迎宾，下次拉动门把手微动开关再瞬间唤醒）。

---

## 参考文献

[1] Car Connectivity Consortium (CCC), *CCC Digital Key Release 3.0 Specification (BLE OOB, UWB Ranging, NFC & Applet Architecture)*, 2022–2024.  
[2] FiRa Consortium, *FiRa UWB PHY & MAC Technical Requirements and Consortium Interoperability Certification*, v2.0, 2023.  
[3] IEEE Std 802.15.4z-2020, *Enhanced Ultra Wideband (UWB) Physical Layers and Associated Ranging Techniques*, Aug. 2020.  
[4] NXP Semiconductors, *NCJ29D5 / Trimension Automotive UWB Smart Access Architecture & Localization White Paper*, 2023.
