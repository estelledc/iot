---
schema_version: '1.0'
id: z-wave-vs-zigbee-smart-home
title: Z-Wave与Zigbee智能家居协议对比
layer: 2
content_type: comparison
difficulty: beginner
reading_time: 16
prerequisites:
  - z-wave-protocol-smart-home
  - zigbee-3-0-protocol-stack
tags:
  - Z-Wave
  - Zigbee
  - 智能家居
  - 协议对比
  - Mesh
  - 选型
  - Sub-GHz
---
# Z-Wave与Zigbee智能家居协议对比

## 1. 现场矛盾：穿两堵钢筋混凝土墙的北美安防刚需 vs 全球单 SKU 海量生态

在欧美独栋住宅的家庭安防（门锁、车库门控、地下室水阀）市场，**Z-Wave**（物理/MAC 层标准化为 **ITU-T G.9959**，现由 Z-Wave Alliance 管理）常年占据极高份额；而在公寓全屋智能照明、海量低成本传感器与跨国出货单品中，**Zigbee 3.0**（基于 **IEEE 802.15.4**，由 CSA 管理）则呈压倒性规模优势。

这种分化绝非营销偶然，而是由**工作载波频率（Sub-GHz $868/908\text{ MHz}$ vs 全球 $2.4\text{ GHz}$ ISM）**与**路由架构（控制器集中式 4 跳源路由 + Z-Wave LR 星型扩展 vs 分布式 AODV 多跳网格）**两条硬物理与协议分界线决定的。

---

## 2. Sub-GHz 绕射穿墙链路预算推导：为什么 Z-Wave 单跳天然多赚 $8.6 \sim 16\text{ dB}$

电磁波在室内的覆盖半径取决于链路预算（Link Budget = 发射功率 $-$ 自由空间与穿墙损耗 $-$ 接收灵敏度门限）。很多工程师误以为“发射功率都是 $0\text{ dBm}$ 时不同频段穿得差不多”，直接用 **Friis 自由空间传输方程**即可算出物理铁律：

$$P_r(d) = P_t + G_t + G_r - 20\log_{10}\!\left(\frac{4\pi d f}{c}\right)$$

在发射功率 $P_t$、收发天线增益 $(G_t, G_r)$ 与传播距离 $d$ 完全相同时，接收天线有效捕获孔径面积 $A_e = \frac{\lambda^2}{4\pi} G_r \propto \frac{1}{f^2}$。对比 **Zigbee 2.4 GHz**（中心频率取 $f_{\text{zig}} = 2440\text{ MHz}$）与 **Z-Wave Sub-GHz**（北美频段 $f_{\text{US}} = 908.42\text{ MHz}$，欧洲/中国频段 $f_{\text{EU}} = 868.42\text{ MHz}$）的自由空间路径损耗差值 $\Delta L_{\text{FSPL}}$：

$$\begin{aligned}
\Delta L_{\text{FSPL, US}} &= 20\log_{10}\!\left(\frac{2440\text{ MHz}}{908.42\text{ MHz}}\right) = 20\log_{10}(2.6860) = \mathbf{8.58\text{ dB}} \\
\Delta L_{\text{FSPL, EU}} &= 20\log_{10}\!\left(\frac{2440\text{ MHz}}{868.42\text{ MHz}}\right) = 20\log_{10}(2.8097) = \mathbf{8.97\text{ dB}}
\end{aligned}$$

也就是说，哪怕在空旷无遮挡空间里，**Sub-GHz 波长（$\lambda \approx 33 \sim 34.5\text{ cm}$）是 2.4 GHz（$\lambda \approx 12.3\text{ cm}$）的近 3 倍，天然就在自由空间路径损耗上白赚了 $\mathbf{8.6 \sim 9.0\text{ dB}}$**！

### 2.1 隔两堵承重墙的室内单跳极限距离手算对比

进入真实钢筋混凝土住宅后，优势进一步被三项物理效应叠加放大：
1. **建材介质穿透损耗差异**：电磁波穿过一堵 $15\text{ cm}$ 厚混凝土砖墙时，$900\text{ MHz}$ 频段实测衰减约 $L_{\text{wall,900M}} \approx 8.5\text{ dB}$，而 $2.44\text{ GHz}$ 波长接近钢筋网格间距且电介质吸收更强，单墙衰减升至 $L_{\text{wall,2.4G}} \approx 13.0\text{ dB}$（每穿一堵墙再拉开 **$4.5\text{ dB}$** 差距！）；
2. **窄带接收噪底与抗同频干扰**：Z-Wave 经典速率为 $9.6 / 40 / 100\text{ kbps}$（FSK/GFSK 调制，700/800 系列芯片 @$100\text{ kbps}$ 接收灵敏度约 $-103\text{ dBm}$），且 **$868/908\text{ MHz}$ 彻底避开了家里 Wi-Fi 路由器、蓝牙耳机和微波炉（$2450\text{ MHz}$）高达 $+10 \sim +25\text{ dB}$ 的带内突发底噪抬升**！

采用室内对数距离加穿墙损耗模型 $PL(d) = PL(1\text{ m}) + 10 n \log_{10}(d) + k \cdot L_{\text{wall}}$（取室内多径衰减指数 $n = 3.0$，同在 $0\text{ dBm}$ 发射、$-102\text{ dBm}$ 接收门限且预留 $10\text{ dB}$ 衰落余量，即最大允许总路损 $PL_{\max} = 92\text{ dB}$，信号需穿透 $k = 2$ 堵混凝土墙）：

- **Zigbee 2.4 GHz**（$PL(1\text{ m}) = 40.2\text{ dB}$，两堵墙扣 $2 \times 13.0 = 26.0\text{ dB}$）：

    $$30\log_{10}(d_{\max,\text{zig}}) = 92 - 40.2 - 26.0 = 25.8\text{ dB} \implies d_{\max,\text{zig}} = 10^{25.8/30} \approx \mathbf{7.24\text{ m}}$$

- **Z-Wave 868 MHz**（$PL(1\text{ m}) = 31.2\text{ dB}$，两堵墙扣 $2 \times 8.5 = 17.0\text{ dB}$，合计比 2.4 GHz 多出 **$18.0\text{ dB}$ 净预算**）：

    $$30\log_{10}(d_{\max,\text{zw}}) = 92 - 31.2 - 17.0 = 43.8\text{ dB} \implies d_{\max,\text{zw}} = 10^{43.8/30} \approx \mathbf{28.84\text{ m}}$$

**结论**：同样 $0\text{ dBm}$ 穿两堵实心墙，Zigbee 单跳超过 $7 \sim 8\text{ m}$ 就必须依赖中途加装常电智能插座接力中继；而 Z-Wave 单跳即可穿透两层楼板直达 **$28\text{ m}$** 开外的地下室水阀——这就是大户型安防偏爱 Sub-GHz 的物理根基。

---

## 3. Sub-GHz 的沉重代价：全球频段碎片化与欧洲 $1\%$ 占空比紧箍咒

既然 Sub-GHz 穿墙这么猛，为什么跨国消费电子巨头却更愿意推 2.4 GHz 的 Zigbee / Thread？因为 **全球根本不存在统一的免许可 Sub-GHz 频段**：

| 国家/地区法规 | Z-Wave 中心频率范围 | 跨区通电的法律与工程后果 |
|---------------|---------------------|--------------------------|
| **欧洲 / 中国 (CE / SRRC)** | $868.40 / 868.42 / 869.85\text{ MHz}$ | **ETSI EN 300 220 强制 $1\%$ 小时发射占空比限制**（每小时累计空中发射时长不得超过 $36\text{ s}$！） |
| **北美 (FCC Part 15)** | $908.40 / 908.42 / 916.00\text{ MHz}$ | 若将北美 $908\text{ MHz}$ 水货设备带到欧洲/中国插电发射，**直接撞进当地运营商 GSM-900 / LTE Band 8 蜂窝移动通信授权频段，属违法无线电干扰**！ |
| **澳大利亚/新西兰** | $919.80 / 921.40\text{ MHz}$ | 射频前端声表滤波器（SAW Filter）、天线匹配网络与无委认证必须按地区拆成独立硬件 SKU |
| **日本 (ARIB)** | $922 \sim 926\text{ MHz}$ | 供应链库存备货复杂度翻 4–6 倍；反观 2.4 GHz Zigbee 全球一套硬件通吃 |

更要命的是欧洲 $868\text{ MHz}$ 的 **$1\%$ 占空比（Duty Cycle）红线**：每 $3600\text{ s}$ 只准网关射频发射 $36\text{ s}$。在 $40\text{ kbps}$ 或 $100\text{ kbps}$ 速率下给一把 Z-Wave 门锁做 $200\text{ KiB}$ 固件 OTA 升级，网关发满 $36\text{ s}$ 数据就必须强行停机静默等待占空比窗口恢复，导致一次 OTA 动辄耗时数十分钟甚至跨小时。

---

## 4. 拓扑与路由架构对决：4 跳源路由（232 节点）vs AODV 多跳 vs Z-Wave LR 星型革命

除了物理层频段，两者的网络层路由哲学完全走向了两个极端：

```mermaid
flowchart TB
    subgraph ZWaveClassic["1. 经典 Z-Wave Mesh (8-bit NodeID ≤ 232 节点, 严格 ≤ 4 跳中继)"]
        ZC["主控制器 Primary Controller (NodeID=1)<br/>集中持有全网 232×232 邻居连接位矩阵 (6.7 KB)<br/>发包头硬写入完整源路由 [R1, R2, R3, R4]"]
        ZC -->|"最多经过 4 个中继器 (共 5 段无线链路)"| ZR1["中继 1"] --> ZR2["中继 2"] --> ZR3["中继 3"] --> ZR4["中继 4"] --> ZLock["终点门锁"]
    end

    subgraph ZWaveLR["2. Z-Wave Long Range (ZWLR, 12-bit NodeID ≤ 4000 节点, 0 跳纯星型直连!)"]
        ZLR_Hub["ZWLR 主网关 (+14 ~ +30 dBm 动态功控 + 100 kbps DSSS)"]
        ZLR_Hub ===|"彻底废除多跳中继! >130 dB 链路预算千米级一跳直达"| ZLR_Dev["远端院门锁 / 园区传感器"]
    end

    subgraph ZigbeeMesh["3. Zigbee 3.0 PRO Mesh (16-bit 短地址 ≤ 65535 地址空间, 最大 30 跳)"]
        ZBC["协调器 + 路由器分布式维护路由表<br/>AODV 按需发现 + Many-to-One 汇聚源路由"]
        ZBC <--> ZBR_A["Router A"] <--> ZBR_B["Router B"] <--> ZBR_N["... 按链路代价动态选路 ..."]
    end
```

### 4.1 经典 Z-Wave 的“232 节点 + 4 跳源路由”硬边界

- **为什么经典 Z-Wave 死锁在 232 个节点？** 因为 ITU-T G.9959 帧头的源/目 `NodeID` 只有 **$8\text{ bit}$（`0x00`–`0xFF`）**，其中 `0` 无效、`0xFF (255)` 为广播、`0xE9`–`0xFE`（`233`–`254`）被协议保留作虚拟节点与管理用途，可用单播 ID 精确只剩 **`1..232` 共 232 个**。
- **集中式源路由表与 4 跳上限**：Z-Wave 中继节点自己不跑分布式路由协议；主控制器独自维护一张 $232 \times 232\text{ bit}$（$6{,}728\text{ B}$）的全网邻居邻接矩阵，算出最佳路径后把最多 **4 个中继节点 ID**（占帧头 $4\text{ B}$）直接塞进数据包头按站接力。如果中途某只中继插座被拔掉导致全部预设源路由失败，发送端会退化触发全网洪泛的 **`Explorer Frame`（探索帧）** 动态重搜路径——在百节点网络中频繁拔插常电插座极易引发 `Explorer Frame` 拥塞延迟飙升至数秒。

### 4.2 Z-Wave Long Range（ZWLR）为什么干脆废除了 Mesh？

为了突破 232 节点天花板与 4 跳转发抖动，Z-Wave 800 系列引入了 **Z-Wave Long Range（ZWLR，北美已商用，欧洲规范于 2024 年落地）**：
- **扩至 12-bit `NodeID`**：单网并发节点容量直接从 $232$ 跃升至 **$4{,}000$ 台**（适合智慧公寓整栋楼宇单网关覆盖）；
- **砍掉多跳中继，改走高增益星型直连（Star Topology）**：采用 $100\text{ kbps}$ DSSS O-QPSK 扩频提升约 $9\text{ dB}$ 接收灵敏度（达 $-112\text{ dBm}$），并允许网关与终端在法规框架内最高推到 $+14 \sim +30\text{ dBm}$ 发射功率（配合每包动态闭环自适应降功率 TPC 以保住纽扣电池 10 年寿命）。链路预算突破 $130 \sim 140\text{ dB}$ 后，室外视距超 $1.5\text{ km}$、室内穿四层楼一跳直达，彻底消灭了中继跳数延迟与中继插座掉电引发的路由震荡！

### 4.3 全面工程选型对照矩阵

| 核心对比指标 | Z-Wave Plus v2 / Z-Wave LR | Zigbee 3.0 (PRO R22/R23) |
|--------------|----------------------------|--------------------------|
| **物理层标准与频段** | ITU-T G.9959，地区性 Sub-GHz ($868 \sim 926\text{ MHz}$) | IEEE 802.15.4，全球 $2.4\text{ GHz}$ (另有极少欧版 Sub-GHz) |
| **空中速率与单帧容量** | $9.6 / 40 / 100\text{ kbps}$，MPDU $\le 64 \sim 170\text{ B}$ | $250\text{ kbps}$ ($2.4\text{ GHz}$)，PSDU $\le 127\text{ B}$ |
| **单网节点数与最大跳数** | 经典 Mesh：**$232$ 节点 / $4$ 跳**；ZWLR：**$4000$ 节点 / $0$ 跳星型** | 16-bit 地址空间 $65{,}535$（单网关实务承载 $100 \sim 300$ 节点），默认上限 $10 \sim 30$ 跳 |
| **硅片供应链与 BOM 成本** | 长期由 Silicon Labs 独家供应芯片（近年逐步开放源码标准），模组单价显著偏高 | TI、Silicon Labs、NXP、Nordic、泰凌微、乐鑫等十余家激烈竞争，模组成本极低 |
| **入网安全机制** | **Security 2 (S2)**：Curve25519 ECDH 密钥交换 + 5 位 DSK 扫码防中间人 + AES-128-CCM | **Install Code**：设备唯一预烧码经 MMO-Hash 导出 Link Key 加密分发 Network Key (AES-128-CCM*) |
| **跨品牌互操作一致性** | **极高**：从物理层到应用层 Command Class 强制过联盟一致性认证，几乎无私有魔改方言 | Zigbee 3.0 大幅收敛，但廉价白牌传感器仍常见自定义私有 Cluster (`0xFCxx`) 需网关写 Quirks 适配 |
| **接入 Matter 路径** | 均无原生 IPv6，必须且只能通过 **Matter Bridge** 网关映射为被桥接端点 | 同左（不过 2.4 GHz Zigbee 芯片硬件可直接刷成原生 Matter over Thread 固件，Z-Wave 射频硬件不可转 Thread） |

---

## 5. 失效边界与踩坑清单

1. **海淘跨区 Z-Wave 设备引发的射频合规与无法配网事故**：国内或欧洲网关（$868.4\text{ MHz}$）绝对搜不到美版亚马逊海淘回来的 Z-Wave 门锁（$908.4\text{ MHz}$），且私自给美版设备通电发射会干扰本地蜂窝基站上行频段。跨国出货产品务必做硬件区域频锁或直接选 2.4 GHz 方案。
2. **老旧 Z-Wave `S0` 安全降级拖垮空口吞吐**：早期 Z-Wave `Security 0 (S0)` 每发一条开关指令需要来回交互 **3 倍**以上的随机数请求（Nonce Get / Nonce Report / Encapsulated Msg）报文！在 $40\text{ kbps}$ 多跳网络里只要混入几台按 `S0` 模式入网的频繁上报电量插座，就会把整网拖成数秒延迟。现代部署必须强制全员走 **`S2 Authenticated / Unauthenticated`**（支持单帧内联同步 Nonce SPAN，零额外握手往返），对非安防类老旧传感器宁可不加密也勿开 `S0`。
3. **Zigbee 穿厚墙强行拉大距离导致电池速死**：在别墅跨钢筋混凝土地板场景若强上 Zigbee 却不在楼梯间补装常电路由器，末端电池门磁每次发包都要连续跑满 3–5 次 MAC+APS 重传，实际耗电会飙升至标称值的 $4 \sim 8$ 倍。

---

## 参考文献

[1] ITU-T, *Recommendation G.9959: Short range narrow-band digital radiocommunication transceivers — PHY, MAC, SAR and LLC layer specifications*, International Telecommunication Union, Jan. 2015.  
[2] Z-Wave Alliance, *Z-Wave Command Class & Z-Wave Long Range (ZWLR) System Specifications / Security 2 (S2) Specification*, Technical Specifications, 2020–2024.  
[3] ETSI, *EN 300 220-2 V3.2.1: Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz (Duty Cycle Limits)*, European Standard, June 2018.  
[4] Connectivity Standards Alliance (CSA), *Zigbee PRO 2023 Specification (Revision 23)* & *Zigbee Base Device Behavior Specification v3.0.1*, 2023.
