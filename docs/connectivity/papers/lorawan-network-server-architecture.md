---
schema_version: '1.0'
id: lorawan-network-server-architecture
title: LoRaWAN网络服务器架构与数据流
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lorawan-gateway-design-deployment
tags:
  - LoRaWAN
  - 网络服务器
  - 去重
  - OTAA
  - Join Server
  - ChirpStack
  - 下行调度
---
# LoRaWAN网络服务器架构与数据流

与蜂窝网（4G/5G 基站 eNB/gNB 内部维护复杂的终端无线资源控制连接态 RRC，终端每次跨区都要执行基站间切换握手 Handover）完全相反，LoRaWAN 采用极度扁平的**“星型之星（Star-of-Stars）”无关联架构**：终端从来不绑定到某一台网关，网关也从来不保存任何一台终端的会话密钥或序列号——网关只做一件事，就是把空口解调出来的原始字节流附上射频时间戳与信噪比盲转上云。

这套设计把整张网络的全部协议状态机、密码学鉴权去重、多网关宏分集合并、ADR 闭环调速以及毫秒级精确下行选路压力，100% 集中压在了后端的**网络服务器（Network Server, NS）**身上。一旦 NS 的去重时间窗、非唯一 `DevAddr` 哈希碰撞消解或网关下行占空比令牌桶设计失当，哪怕前端架设了再昂贵的网关，整张网也会在高并发上行下陷入“鉴权 CPU 打满”或“全部错过 1 秒 `RX1` 窗口”的瘫痪状态。

---

## 1. 标准三权分立拓扑（TS002）：NS、JS 与 AS 的职责与密钥隔离边界

在 LoRa Alliance *Backend Interfaces (TS002-1.1.0)* 标准架构中，核心网绝不是一块把所有密钥混存一处的单体黑盒，而是按**控制面路由、入网根密钥托管、业务载荷解密**严格切分为三大独立网元（开源标杆实现如 **ChirpStack v4** 与 **The Things Stack** 均遵循此边界）：

```text
[终端 End-Device]
   │  LoRa CSS 广播 (无目标网关地址，全向辐射)
   ├──────────────────────┬──────────────────────┐
   ▼                      ▼                      ▼
[网关 GW-1]            [网关 GW-2]            [网关 GW-3]   (LoRa Basics Station: WebSocket/mTLS)
   └──────────────────────┼──────────────────────┘
                          ▼  (3 份重复帧在 10~150 ms 内先后涌入网关接入桥 Gateway Bridge)
             ┌─────────────────────────────────────────┐
             │       网络服务器 Network Server (NS)      │ ◄══► [Redis: 热会话态/去重锁/网关占空比桶]
             │ • 去重聚合窗 (Deduplication Window)      │ ◄══► [PostgreSQL: 设备台账/信道配置持久化]
             │ • DevAddr 候选集 AES-CMAC MIC 校验防重放 │
             │ • MAC 命令引擎 (ADR / 信道 / 状态巡检)   │
             │ • 最优下行网关评分与 RX1/RX2 JIT 准时下发│
             └────────────┬───────────────┬────────────┘
       (OTAA JoinReq/Ans) │               │ (仅上送已验真去重的加密 FRMPayload + RF 元数据)
                          ▼               ▼
             ┌─────────────────┐   ┌───────────────────────────┐
             │ Join Server (JS)│   │ 应用服务器 App Server (AS) │
             │ • HSM 托管根密钥│   │ • 持有 AppSKey 端到端解密 │
             │   AppKey/NwkKey │   │ • Payload Codec 物模型解析│
             │ • 派生会话密钥  │   │ • 推送 MQTT / Kafka / DB  │
             └─────────────────┘   └───────────────────────────┘
```

三网元之间的**零信任密码学隔离边界**决定了谁被攻破会泄露什么：
- **Join Server（JS）**：唯一持有设备出厂永久根密钥（LoRaWAN 1.0.x 的 `AppKey`，1.1 的 `AppKey` + `NwkKey`）。终端发起 OTAA `JoinRequest` 时，NS 自己无法校验或生成入网响应，必须通过 HTTPS/JSON（TS002 `JoinReq` 原语）转交对应的 JS；JS 验证通过并派生出会话密钥后，把**网络会话密钥（`NwkSKey` 或 1.1 的三把网络密钥）发给 NS**，把**加密封装好的应用会话密钥 `AppSKey` 透传给 AS**。
- **Network Server（NS）**：持有 `NwkSKey`，能校验每一帧报文的 4 字节 `MIC`（消息完整性码）、校验 32 位帧计数器 `FCntUp`、加密解密 `FPort = 0` / `FOpts` 中的空口控制 MAC 命令，但**完全无法解密 `FPort 1..223` 上的用户业务数据**！
- **Application Server（AS）**：持有 `AppSKey`，负责用 AES-128 CTR 解开传感器温度、水表读数明文并执行 Codec 物模型转换，但完全不插手网关路由、扩频因子与射频信道调度。

---

## 2. 上行毫秒级流水线：去重时间窗、非唯一 `DevAddr` 消解与 32 位 `FCnt` 重建

当一台终端发出一帧 20 字节上行包，周围 4 台网关同时收到并通过回程网陆续推入 NS 时，NS 内部必须在严格限定的百毫秒级预算内走完以下四道硬核处理工序：

### 2.1 第一道工序：多网关去重收集窗口（Deduplication Window）与 `RX1` 时序死线

由于第 1 台网关可能走厂区局域网光纤（回程延迟 $5\text{ ms}$），而第 4 台网关走弱覆盖 4G 物联网卡（回程延迟 $160\text{ ms}$），4 份完全相同的 `PHYPayload` 字节流并不是同一毫秒到达 NS 的！
- **收集锁机制**：NS 以整帧 `PHYPayload` 的二进制字节（或 SHA-256 摘要）作为 Redis 分布式锁的 Key。当**第一份副本**在时刻 $t_{\text{arr},1}$ 到达时，NS 并不会立刻往下游发，而是开启一个固定时长的**去重聚合定时器 $T_{\text{dedup}}$**（ChirpStack 默认配置为 **$200\text{ ms}$**），把窗口期内陆续赶到的第 2、3、4 台网关的射频元数据（`gateway_id`、`rssi`、`snr`、`fine_timestamp`、接收频点）全部追加进同一帧的 `rx_info[]` 数组里。
- **为什么 $T_{\text{dedup}}$ 绝对不能随便设成 $800\text{ ms}$？——手算 `RX1 = 1000 ms` 端到端时序预算**：
  终端在空口发完最后一个比特的瞬间（$t = 0\text{ ms}$）已经开始倒计时，将在精确的 **$t = 1000\text{ ms}$（`RECEIVE_DELAY1`）** 打开仅持续十几毫秒的 `RX1` 接收窗！在这 $1000\text{ ms}$ 死线之内，全链路必须跑完：

$$T_{\text{UL\_backhaul}} + T_{\text{dedup}} + T_{\text{NS\_MAC\_AS}} + T_{\text{DL\_backhaul}} + T_{\text{GW\_JIT\_margin}} \le \text{RECEIVE\_DELAY1}$$

  代入真实工业现场最坏分位数核算：
  1. 首台网关解调上送回程延迟 $T_{\text{UL\_backhaul}} \approx 60\text{ ms}$；
  2. NS 多网关去重等待窗 $T_{\text{dedup}} = \mathbf{200\text{ ms}}$（至 $t = 260\text{ ms}$ 截断出窗，迟于 $260\text{ ms}$ 到达的第 5 台慢速网关副本将被直接丢弃！）；
  3. NS 查库验 MIC、跑 ADR 状态机及读取待发下行队列 $T_{\text{NS\_MAC\_AS}} \approx 40\text{ ms}$（至 $t = 300\text{ ms}$）；
  4. `SX1302` 集中器硬件即时发送队列（JIT Queue）要求数据包至少提前 $T_{\text{GW\_JIT\_margin}} \approx 50\text{ ms}$ 写入 SPI 寄存器缓冲；
  5. 留给下行 4G 回程传输的最大容忍延迟仅剩：$T_{\text{DL\_backhaul, max}} = 1000 - 300 - 50 = \mathbf{650\text{ ms}}$！
  这组不跳步加减法直接解释了两个核心运维现象：第一，为什么启用 TDOA 定位或 4G 网关时去重窗通常锁定在 $150\sim 250\text{ ms}$；第二，为什么公网（如 TTN v3）干脆把全网默认 `RECEIVE_DELAY1` 改成了 **$5000\text{ ms}$（5 秒）**，以此换取充裕的跨洲漫游与去重时间裕度！

### 2.2 第二道工序：非唯一 `DevAddr` 碰撞消解与 16/32 位 `FCnt` 翻转恢复

很多刚接触 LoRaWAN 后端的开发者会写出一个致命的数据库 Schema Bug：`CREATE UNIQUE INDEX ON device_session (dev_addr)`——把 4 字节 `DevAddr` 当成全网唯一主键！
- **为什么 `DevAddr` 天然允许重复？**
  `DevAddr` 只有 32 位，在扣除高位的 `NetID` 网络前缀后，留给单张网络可分配的主机地址位 `NwkAddr` 往往只有 **7～25 位**（例如小型联盟成员分配到的地址块仅够几千到几万个地址，或者空口同时收到隔壁另一家企业私网撞号的设备广播）。当挂载百万级设备时，多台合法终端必然共享同一个 `DevAddr`！
- **NS 真实查库与密码学消歧流程**：
  1. NS 以帧头明文 4 字节 `DevAddr` 为索引，从 Redis 会话集合中拉出**所有当前绑定该 `DevAddr` 的候选设备会话列表 $\{S_1, S_2, \dots, S_k\}$**；
  2. **16 位截断帧计数器向 32 位完整计数器的高位拼接（防重放与翻转）**：为省空口字节，LoRaWAN 帧头 `FHDR.FCnt` 只传低 16 位 $\text{FCnt}_{\text{wire}} \in [0, 65535]$，而加密和算 MIC 必须代入完整的 32 位无符号整数 `FCntUp`！设候选会话 $S_i$ 上次成功接收并持久化的 32 位计数为 $C_{\text{last}}$（高 16 位为 $C_{\text{hi}} = \lfloor C_{\text{last}}/65536 \rfloor$，低 16 位为 $C_{\text{lo}} = C_{\text{last}} \bmod 65536$）：
     - 若 $\text{FCnt}_{\text{wire}} > C_{\text{lo}}$：未发生 16 位进位翻转，候选 32 位计数 $\hat{C} = (C_{\text{hi}} \ll 16) \mid \text{FCnt}_{\text{wire}}$；
     - 若 $\text{FCnt}_{\text{wire}} < C_{\text{lo}}$：说明终端在连续丢包期间低 16 位恰好跨过了 `65535 -> 0` 边界（进位翻转），候选 32 位计数 $\hat{C} = ((C_{\text{hi}} + 1) \ll 16) \mid \text{FCnt}_{\text{wire}}$；
     - （LoRaWAN 1.0.4 废除了早期 `MAX_FCNT_GAP = 16384` 超界即死锁的硬限制，但要求 $\hat{C} > C_{\text{last}}$ 严格单调递增以彻底阻断重放攻击！）
  3. **AES-128 CMAC 试算鉴别真身**：NS 将候选会话 $S_i$ 的 `NwkSKey` 与拼出的 32 位 $\hat{C}$ 填入认证块 $B_0$，计算 $\text{MIC}_{\text{calc}} = \text{ trunc}_{4\text{B}}(\text{AES-CMAC}(\text{NwkSKey}, B_0 \,\|\, \text{msg}))$。与空口帧尾 4 字节 `MIC` 完全相等的那唯一一个会话 $S_{i^*}$，就是这帧报文的真正合法主人！若全部候选会话均不匹配（外网野设备或重放伪造包），NS 静默丢弃。

---

## 3. 最优下行网关选择算法与占空比令牌桶调度

去重合并后，假设一帧上行被 3 台网关（`GW-A: SNR +6 dB`、`GW-B: SNR -4 dB`、`GW-C: SNR -14 dB`）同时收到，现在 NS 需要给这台终端下发一条 `LinkADRReq` 或应用层关阀指令——**NS 只能挑选其中唯一 1 台网关去发射这帧下行**（千万不能让多台网关同时发同一帧 LoRa 下行！因为没有相干预编码的多站同频发射会在重叠区产生剧烈的相消干涉与符号间干扰，直接毁掉解调）。

高可靠 NS 的下行调度器（Downlink Scheduler）按以下优先级决策树选网关与选窗口（`RX1` vs `RX2`）：

1. **硬门槛过滤（在线状态 + 网关法规占空比令牌桶）**：
   NS 在内存中为每一台网关的每一个法规子带（如 `EU868` 的 $1\%$ g1 子带与 $10\%$ g3 `RX2` 子带）实时维护滑动 1 小时发射时长账本 $\sum T_{\text{tx, subband}}$。
   - 检查信噪比最高的 `GW-A`：如果在 `RX1` 所在子带本小时剩余占空比配额不足以容纳本帧下行时长 $T_{\text{DL}}$，或者 `GW-A` 在目标微秒时刻已经被排期给另一台设备发射下行（半双工冲突），**立即跳过 `GW-A` 在 `RX1` 的调度**！
2. **链路对称链路裕量打分与 `RX1` / `RX2` 跨站切换**：
   - 对所有通过占空比与半双工空闲检查的 `(网关 g, 窗口 w ∈ {RX1, RX2})` 候选对，按**预期下行链路裕量**排序：

$$\text{Score}(g, w) = \text{SNR}_{\text{UL}}(g) - \text{SNR}_{\text{req}}(\text{DR}_w) + \left(P_{\text{tx,DL}}(w) - P_{\text{tx,DL,ref}}\right)$$

   - 看一个极漂亮的工程调度细节：若首选网关 `GW-A` 在 `RX1`（$1\%$ 占空比，$+14\text{ dBm}$）已被占满，NS 可以优选 **`GW-A` 的 `RX2` 窗口**（`EU868 RX2` 不仅有 $10\%$ 充裕占空比，还能以 $+27\text{ dBm}$ 发射，额外白捡 $+13\text{ dB}$ 功率增益！），或者退而选择次优网关 **`GW-B` 的 `RX1` 窗口**（$\text{SNR} = -4\text{ dB}$ 对 `SF9` 门限 $-12.5\text{ dB}$ 仍有 $8.5\text{ dB}$ 裕量），从而在高并发下把下行投递成功率拉满。

---

## 4. 真实失效边界与百万级集群高可用红线

1. **ABP 终端断电重启引发的 `FCnt` 归零“集体装死”事故**：
   现场调试最常见的一幕：工厂拉闸停电后再合闸，车间里所有采用 ABP（预置固定会话密钥）模式的传感器明明还在正常发包，网关日志里也看得到 `CRC_OK` 收包，但应用平台一条数据都没有！原因正是上面第 2.2 节的防重放铁律：**NS 的数据库里记着停电前该设备的 `FCntUp = 5420`，而终端单片机没把 `FCntUp` 实时存进非易失 EEPROM/FRAM，上电后从 `FCntUp = 0` 重新发包，$0 \le 5420$ 被 NS 判定为恶意重放攻击全部静默扔进垃圾桶**！根治手段只有两条：**生产环境强制使用 OTAA 入网**（每次上电重跑一次 OTAA Join 会合法派生全新会话密钥并把双端 `FCnt` 安全归零），严禁在管理后台图省事勾选“Disable Frame Counter Validation”（勾选即彻底裸奔，攻击者录下一帧“正常无火情”或“开锁”报文即可无限重放）。
2. **去重窗提前丢弃射频元数据导致 TDOA 定位瘫痪**：
   早期部分自研轻量级 NS 为了省带宽，在第一台网关报文到达时只存单条记录，把后到达的其他网关重复包在入口网关桥（Gateway Bridge）处直接丢掉——这会直接导致后端的 TDOA 地理定位引擎永远拿不到 $\ge 3$ 台网关的时间戳数组，也会让 ADR 误把远处低信噪比网关的 `SNR` 当成终端真实最佳链路而错误压低速率！去重必须是**“合并元数据数组 `rx_info[]`，去重业务载荷投递”**。
3. **Redis 热状态单点丢失与水平扩展分片准则**：
   在十万至百万节点规模下，高频读写的 `FCntUp`、20 帧 ADR 历史队列与 $200\text{ ms}$ 去重锁全压在内存数据库（Redis Cluster）中，而设备静态台账存于 PostgreSQL。架构设计必须保证同一 `DevAddr` 的去重 Key 散列到同一 Redis 槽位，并对 `FCntUp` 开启持久化或异步批量刷盘——否则一旦 Redis 内存实例重启回退了 `FCntDown`（NS 发往终端的下行帧计数器），终端同样会因收到小于本地记忆的 `FCntDown` 而把 NS 发来的所有 ADR 和控制指令全部当成重放包拒之门外！

## 参考文献

[1] LoRa Alliance, *LoRaWAN Backend Interfaces 1.1.0 Specification (TS002-1.1.0)*, Mar. 2020.
[2] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Oct. 2020.
[3] O. Brocaar, *ChirpStack Open-Source LoRaWAN Network Server Architecture v4 Documentation*, 2023.
[4] The Things Industries, *The Things Stack Architecture: Gateway Server, Network Server, Join Server, and Application Server*, Technical Documentation, 2023.
[5] R. B. Sorensen, D. M. Kim, J. J. Nielsen, and P. Popovski, "Analysis of Latency and MAC-Layer Performance for Class A LoRaWAN," *IEEE Wireless Communications Letters*, vol. 6, no. 5, pp. 566–569, Oct. 2017.
[6] Semtech Corporation, *LoRa Basics Station Protocol Specification*, 2020.
