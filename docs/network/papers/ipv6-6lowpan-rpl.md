---
schema_version: '1.0'
id: ipv6-6lowpan-rpl
title: IPv6/6LoWPAN/RPL：物联网 IP 化协议栈
layer: 3
content_type: technical_analysis
difficulty: intermediate
reading_time: 26
prerequisites:
  - coap-lwm2m-constrained
tags:
  - IPv6
  - 6LoWPAN
  - RPL
  - Thread
  - Matter
  - DODAG
  - IEEE 802.15.4
---
# IPv6/6LoWPAN/RPL：物联网 IP 化协议栈

## 1. 物理帧长硬冲突：127 字节无线短帧装不下 1280 字节 IPv6 MTU

让低功耗无线传感节点直接拥有端到端 IPv6 地址，可以彻底摆脱私有现场总线网关的协议割裂（这也是智能家居 Matter over Thread 与工业智能电网 Wi-SUN 的共同技术路线）。但在把标准 IPv6 架到 **IEEE 802.15.4**（2.4 GHz 速率 $250\text{ kbps}$）物理层之上时，首先撞上一道硬算术墙：

1. **MTU 差了整整 10 倍**：IPv6 规范（RFC 8200）强制要求下层链路最小支持 **1280 B MTU**；而 IEEE 802.15.4 物理层 PSDU 最大长度仅有 **127 B**。
2. **报头挤占殆尽有效净荷**：拆开一帧开启链路层安全的 802.15.4 单播帧（64-bit 扩展 MAC 地址 + AES-CCM*-128 加密与 16 B MIC 校验）：

    $$127\text{ B (PHY)} - 2\text{ B (FCS)} - 23\text{ B (MAC Hdr)} - 21\text{ B (Link Security)} = \mathbf{81\text{ B}}$$

    留给网络层以上的空间只剩 **81 B**！如果直接放进未压缩的 **40 B IPv6 基本头 + 8 B UDP 头（共 48 B）**，协议头瞬间吞掉 **59.3%** 的可用帧空间，应用层连一条 36 B 的带签名传感器报文都要被迫跨帧分片。
3. **有损多跳拓扑的路由难题**：低功耗有损网络（LLN）节点通信半径仅数十米，需多跳网格中继；链路误包率随环境实时剧变，传统基于周期全网洪泛的路由协议会迅速榨干终端电池。

为此，IETF 6LoWPAN 与 ROLL 工作组构建了两层关键机制：**位于数据链路层与 IPv6 之间的 6LoWPAN 适配层（RFC 4944 / RFC 6282）负责报头极限无损压缩与帧分片**；**位于网络层的 RPL（RFC 6550）负责在有损网格中按链路质量动态维护有向无环图（DODAG）路由**。

---

## 2. 6LoWPAN 适配层：IPHC/NHC 如何把 48 B 报头压到 6 字节？

### 2.1 LOWPAN_IPHC（RFC 6282）与 UDP NHC 逐位映射机制

RFC 6282 的压缩核心思想是**消除跨层冗余与利用高频默认常量**：例如 IPv6 `Version` 永远是 `6`；`Payload Length` 可直接由 802.15.4 MAC 帧总长度反推；而链路本地地址（`fe80::/64`）或基于 SLAAC 生成的 64-bit 接口标识符（IID），本来就已经写在紧贴着的外层 802.15.4 MAC 源/目的地址里，完全可以 **0 字节省略（Elided）**！

```text
[LOWPAN_IPHC 基础 2 字节控制头 (Dispatch = 011b)]
  0   1   2   3   4   5   6   7   8   9  10  11  12  13  14  15
+---+---+---+---+---+---+---+---+---+---+---+---+---+---+---+---+
| 0 | 1 | 1 |   TF  |NH | HLIM  |CID|SAC|  SAM  | M |DAC|  DAM  |
+---+---+---+---+---+---+---+---+---+---+---+---+---+---+---+---+
  │           │       │     │     │   │     │     │   │     └── 目的地址压缩模式 (11b=全省略由MAC推导)
  │           │       │     │     │   │     │     │   └──────── 目的地址是否基于上下文前缀 (Context)
  │           │       │     │     │   │     │     └──────────── 是否为多播目的地址 (0=单播)
  │           │       │     │     │   │     └────────────────── 源地址压缩模式 (11b=全省略由MAC推导)
  │           │       │     │     │   └──────────────────────── 源地址无状态(0:fe80::) 还是有状态上下文(1)
  │           │       │     │     └──────────────────────────── 是否追加 1B 上下文标识符扩展 (CID)
  │           │       │     └────────────────────────────────── Hop Limit: 01=1, 10=64, 11=255 (0字节内联!)
  │           │       └──────────────────────────────────────── Next Header: 1=紧跟 LOWPAN_NHC 压缩传输层头
  │           └──────────────────────────────────────────────── Traffic Class & Flow Label: 11b=全为0，0字节!
  └──────────────────────────────────────────────────────────── IPHC 固定分派码 011b

[紧随其后的 LOWPAN_NHC UDP 压缩头 (前5位固定 11110b)]
+---+---+---+---+---+---+---+---+-------------------------------+-------------------+
| 1 | 1 | 1 | 1 | 0 | C |   P   | 压缩后源/目的端口 (1B ~ 4B)   | UDP Checksum (2B) |
+---+---+---+---+---+---+---+---+-------------------------------+-------------------+
                      │     └── P=11b: 若双端端口均在 61616..61631 (0xF0B0..0xF0BF), 压成 4b+4b = 1 字节!
                      └──────── C=0: 保留 2B UDP 校验和 (IPv6 强制完整性保护，通常不省)
```

### 2.2 压缩账本逐字节手算对照

我们精确核对从 **48 B（40 B IPv6 + 8 B UDP）** 到不同路由场景下的压缩后字节数：

| 通信场景 | IPv6 压缩后字节拆解 | UDP NHC 字节拆解 | 总报头大小（原 48 B） | 节省比例 |
|----------|---------------------|------------------|-----------------------|----------|
| **场景 A：单跳链路本地通信**（`fe80::IID` 均由 64b MAC 推导，`HopLimit=64`，`TC/FL=0`，端口 `61616=0xF0B0`） | `IPHC` 基础头 **2 B**（地址 0 B，长度 0 B，HLIM 0 B） | `NHC` 控制 **1 B** + 双 4-bit 端口 **1 B** + 校验和 **2 B** = **4 B** | **$2 + 4 = 6\text{ B}$** | **87.5%** |
| **场景 B：全网可路由全局单播地址**（共享同一 6LoWPAN Context 0 前缀 `2001:db8:1::/64`，源 IID 由 MAC 推导，目的节点用 16-bit 短地址内联，标准 CoAP 端口 `5683`） | `IPHC` **2 B** + 目的 16b 短地址 **2 B** = **4 B**（默认 Context 0 可省 CID 字节） | `NHC` 控制 **1 B** + 双 16-bit 端口 **4 B** + 校验和 **2 B** = **7 B** | **$4 + 7 = 11\text{ B}$** | **77.1%** |
| **场景 C：跨外网访问任意公网云主机**（源全局前缀用 Context 压缩 + MAC 推导 IID = 0 B；公网目的 IPv6 无上下文需完整内联 **16 B**，并附带 RPL Hop-by-Hop Option **6 B**） | `IPHC` **2 B** + 公网目的 IP **16 B** + RPL HBH **6 B** = **24 B** | `NHC` + 标准双端口 + 校验和 = **7 B** | **$24 + 7 = 31\text{ B}$** | **35.4%** |

### 2.3 分片传输（FRAG1 / FRAGN）与丢包指数放大陷阱

一旦压缩后的 IPv6 包加上应用层载荷超过 802.15.4 单帧剩余的 $\sim 81\text{ B}$，RFC 4944 就会把数据报切为首片 `FRAG1`（含 4 B 分片头：`11000` + 11-bit `datagram_size` + 16-bit `datagram_tag`）和后续片 `FRAGN`（含 5 B 分片头，多 1 B 以 8 字节为单位的 `datagram_offset`）。

**为什么工程上极力避免触发 6LoWPAN 分片？** 因为经典 RFC 4944 分片**没有单分片选择性重传机制**——只要丢失其中任意 1 片，接收端重组超时（最长 60 秒占着宝贵的重组 RAM 槽位！）就会丢弃整个 IPv6 包！
设一个 $500\text{ B}$ 的 DTLS 证书握手包被切成 $k = 7$ 个 802.15.4 分片，经过 $H = 3$ 跳到达边界路由器，若每跳单帧残余丢包率（MAC 重传后）为 $p = 5\%$：
- 单片跨越 3 跳存活概率为 $(1 - 0.05)^3 = 0.8574$；
- 全部 7 片一齐成功到达并重组的整包投递成功率骤跌至：

    $$\text{PDR}_{\text{reasm}} = \big[(1 - p)^H\big]^k = (0.8574)^7 \approx \mathbf{34.1\%}$$

超过 **65.9% 的整包失败率**会触发上层超时整包重发，瞬间引发信道死锁（为此 IETF 后续补充了 RFC 8930 虚拟重组转发与 RFC 8931 选择性分片恢复 SFR，但最稳健的防线仍是在应用层用 CoAP `Block` 控制单包不超 64 B）。

---

## 3. RPL 低功耗有损网络路由（RFC 6550）与 MRHOF/ETX 算例

### 3.1 DODAG 构建、Trickle 抑制与三类 ICMPv6 控制消息

RPL 将多跳传感网组织成以**边界路由器（6LBR）为根节点（Root）**的**面向目的地有向无环图（DODAG）**：

```text
                [ 6LBR 边界路由器 (Root, Rank = 256) ]
                     /                         \
      ETX = 1.10    /  DIO 向下广播 Rank         \  ETX = 1.50
                   v                             v
         [ 路由节点 A (Rank = 396) ]     [ 路由节点 B (Rank = 448) ]
                   \                             /
      ETX = 1.25    \   DAO 向上汇报子孙可达    /  ETX = 1.05
                     \                         /
                  [ 叶节点 C: 候选父集 {A, B}, 选最优父节点 ]
```

- **`DIO`（DODAG Information Object）**：自顶向下由 Trickle 定时器控制广播，携带 `RPLInstanceID`、`DODAGID`、`Version`、目标函数代码及发送者自身的 **`Rank`（离根的逻辑单调递增距离，严格防止路由环路）**。拓扑稳定期 Trickle 发送周期从 $I_{\min}$（如 $8\text{ ms}\sim 1\text{ s}$）倍增至 $I_{\max}$（数十分钟），将稳态控制开销压至接近零；一旦检测到环路或新节点发出 **`DIS`（Solicitation）**，Trickle 立即重置回 $I_{\min}$ 快速修复。
- **`DAO`（Destination Advertisement Object）**：子节点向上汇报自身前缀以建立**下行路由**，分两种互斥模式：
    1. **Storing Mode（存储模式）**：每个中间路由器都在 RAM 中维护整棵子树的下行路由表——点到点转发路径更短，但靠近根部的一跳主干节点容易因设备规模增长而爆掉几 KB 的路由表内存；
    2. **Non-Storing Mode（非存储模式）**：所有中间节点**零下行路由表（$\mathcal{O}(1)$ 内存）**，DAO 直达 6LBR 根部汇总出全网拓扑树；下行发包时由 6LBR 在 IPv6 扩展头中压入 **SRH（Source Routing Header，源路由头）** 逐跳指路——代价是树越深，下行源路由报头越长，越容易撑爆 81 B 帧上限触发分片。

### 3.2 MRHOF（RFC 6719）与 ETX 路径代价及迟滞防抖手算

如果只按最少跳数选路（OF0），节点极易挑中距离最远、处于通信边缘（高丢包）的一跳长链路。生产中最常用的是基于 **ETX（Expected Transmission Count，期望传输次数）** 的 **MRHOF（带迟滞的最小秩目标函数，RFC 6719）**：

设单跳前向投递率为 $d_f$、反向确认成功率为 $d_r$，则单跳一次成功拿到 MAC ACK 的期望发包次数 $\text{ETX} = \frac{1}{d_f \cdot d_r} \ge 1.0$。在 RFC 6550/6719 定点整数表示中，基准步长取 `MinHopRankIncrease = 128`（即理想无损单跳 $\text{ETX}=1.0$ 对应增量 $128$，根初始 $\text{Rank}(\text{Root}) = 256$），节点 $N$ 经候选父节点 $P$ 的路径秩计算式为：

$$\text{Rank}(N \mid P) = \text{Rank}(P) + \lfloor 128 \times \text{ETX}(N, P) \rfloor$$

**手算选父与迟滞（Hysteresis）防抖推演**：
设上图叶节点 $C$ 当前绑定首选父节点 $A$，收到 $A$ 与 $B$ 的 `DIO` 及实测链路质量如下：
- 经父节点 $A$：$\text{Rank}(A) = 396$，当前 $C \leftrightarrow A$ 实测 $\text{ETX}(C, A) = 1.25$：

    $$\text{PathCost}(C \to A) = 396 + \lfloor 128 \times 1.25 \rfloor = 396 + 160 = \mathbf{556}$$

- 经邻居节点 $B$：$\text{Rank}(B) = 448$，当前 $C \leftrightarrow B$ 距离极近，实测 $\text{ETX}(C, B) = 1.05$：

    $$\text{PathCost}(C \to B) = 448 + \lfloor 128 \times 1.05 \rfloor = 448 + 134 = \mathbf{582}$$

由于 $556 < 582$，$C$ 保持 $A$ 为首选父节点。

紧接着，有人走过遮挡了 $C \leftrightarrow A$ 链路，使 $\text{ETX}(C, A)$ 短暂劣化至 $1.50$，此时：
- 新代价 $\text{PathCost}'(C \to A) = 396 + \lfloor 128 \times 1.50 \rfloor = 396 + 192 = \mathbf{588} > \text{PathCost}(C \to B) = 582$。
- **$C$ 会立刻切向 $B$ 吗？不会！** MRHOF 规定了迟滞阈值 `PARENT_SWITCH_THRESHOLD = 192`（即 $1.5 \times 128$）：只有当新候选父节点比当前首选父节点的路径代价至少小 `192` 时才触发切换：

    $$\text{PathCost}'(C \to A) - \text{PathCost}(C \to B) = 588 - 582 = 6 < 192$$

因此 $C$ 按兵不动，成功过滤掉人员走动造成的瞬态多径阴影抖动，避免了无谓的 `DAO` 更新风暴；只有当 $C \leftrightarrow A$ 持续恶化至 $\text{ETX} > 2.95$（代价差超过 $192$）时才真正执行父节点切换。

---

## 4. 工程化收敛与失效边界：裸 RPL vs Thread / Wi-SUN

1. **Storing 与 Non-Storing 混网路由黑洞**：RFC 6550 留下大量可选参数组合，若同一 DODAG 内混入了 Storing 与 Non-Storing 固件节点，下行报文会在模式交界处直接因为缺路由表且无源路由头而静默黑洞丢弃；不同开源栈（Contiki-NG、Zephyr、RIOT）若 OF 参数不对齐也无法互通。
2. **Thread 对裸协议栈的工程收敛**：智能家居 **Thread（支撑 Matter）** 保留了 `IEEE 802.15.4 + 6LoWPAN IPHC + UDP`，但在路由层果断弃用了复杂的通用 RPL，改用针对最多 32 台活跃路由器紧耦合定制的距离矢量协议（MLE + 类 RIPng 链路代价同步）并**强制全网开启链路层与入网 Commissioning 加密**，换取了跨厂商开箱认证互操作；而大规模公用事业抄表（数千节点长距离多跳）则由 **Wi-SUN FAN** 采用严格 Profile 化的 `6LoWPAN + RPL Non-Storing + 802.15.4g/e TSCH 跳频` 规模落地。
3. **非对称链路与 LPWAN 错配边界**：6LoWPAN + RPL 依赖双向链路 ACK 测算 ETX 且支持百字节帧；在单包仅十几字节、严格占空比限制的星型 **LoRaWAN** 上绝不能生搬 6LoWPAN/RPL，必须换用 **SCHC（Static Context Header Compression，RFC 8724）** 靠预置静态规则表把 IPv6/UDP/CoAP 头压成 1~2 字节 Rule ID。

---

## 参考文献

[1] J. Hui and P. Thubert, "Compression Format for IPv6 Datagrams over IEEE 802.15.4-Based Networks," IETF RFC 6282, Sep. 2011.  
[2] G. Montenegro, N. Kushalnagar, J. Hui, and D. Culler, "Transmission of IPv6 Packets over IEEE 802.15.4 Networks," IETF RFC 4944, Sep. 2007.  
[3] T. Winter et al., "RPL: IPv6 Routing Protocol for Low-Power and Lossy Networks," IETF RFC 6550, Mar. 2012.  
[4] O. Gnawali and P. Levis, "The Minimum Rank with Hysteresis Objective Function," IETF RFC 6719, Sep. 2012.  
[5] P. Thubert, Ed., "An Architecture for IPv6 over the TSCH Mode of IEEE 802.15.4," IETF RFC 9030, May 2021; "6LoWPAN Selective Fragment Recovery," IETF RFC 8931, Nov. 2020.  
[6] A. Minaburo, L. Toutain, C. Gomez, D. Barthel, and J. C. Zuniga, "SCHC: Generic Framework for Static Context Header Compression and Fragmentation," IETF RFC 8724, Apr. 2020.  
[7] Thread Group, "Thread 1.3.0 / 1.4 Specification," Technical Specification, 2023–2024.
