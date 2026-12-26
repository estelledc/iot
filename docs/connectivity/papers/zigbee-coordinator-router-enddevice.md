---
schema_version: '1.0'
id: zigbee-coordinator-router-enddevice
title: Zigbee协调器/路由器/终端设备角色分析
layer: 2
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites:
  - zigbee-3-0-protocol-stack
tags:
  - Zigbee
  - 协调器
  - 路由器
  - 终端设备
  - Mesh角色
  - 信任中心
  - 低功耗
---
# Zigbee协调器/路由器/终端设备角色分析

## 1. 工程痛点：为什么角色配错或参数失配会让全屋传感器在半夜集体掉线

在一张 Zigbee 网络里，每一台物理设备在编译和建网瞬间就必须锁定三种互斥逻辑角色之一：**协调器（Zigbee Coordinator, `ZC`）**、**路由器（Zigbee Router, `ZR`）** 或 **终端设备（Zigbee End Device, `ZED`）**。

实际项目交付中最频发的三类瘫痪事故，全出在对这三个角色的硬件内存表与定时契约理解不透上：
1. **网关芯片单点换新导致全屋百台设备失联**：网关主板雷击损坏后换上一台新网关，以为把 `PAN ID` 和信道设成一样就能接管，结果全屋设备因信任中心身份与安全帧计数器校验失败，一包数据都收不到；
2. **电池设备误编译为 `ZR` 两天耗尽电量，或整层楼全是电池 `ZED` 导致父节点子表爆满拒入**；
3. **休眠传感器为了省电把轮询周期改成 $30\text{ s}$，结果上行报警完全正常，网关下发的任何参数配置和查询却 100% 必丢包**——正好撞死在 IEEE 802.15.4 父节点间接缓存的 **`7.68 秒`** 物理超时红线上！

---

## 2. `ZC / ZR / ZED` 三角色协议契约与片上内存表矩阵

底层 IEEE 802.15.4 将硬件划分为全功能设备（**FFD**，实现完整 MAC 状态机）与精简功能设备（**RFD**，砍掉信标生成与关联接纳逻辑），映射到 Zigbee 三角色的精确工程边界如下：

| 核心能力与资源指标 | 协调器 (`ZC`, FFD) | 路由器 (`ZR`, FFD) | 终端设备 (`ZED`, RFD/FFD) |
|--------------------|--------------------|--------------------|---------------------------|
| **全网数量与网络地址** | **有且仅有 1 台**，固定短地址 **`0x0000`** | $0 \sim$ 数百台，随机分配 16-bit 短地址 | $0 \sim$ 数百台，随机分配 16-bit 短地址 |
| **供电与接收机状态** | 市电常供，`RxOnWhenIdle = TRUE`（常听） | **必须市电常供**，`RxOnWhenIdle = TRUE` | 纽扣/干电池供电，`RxOnWhenIdle = FALSE`（平时关射频深睡 $1 \sim 2\ \mu\text{A}$） |
| **建网、接纳子节点与路由** | 信道能量扫描创世建网、允许子节点挂靠、参与多跳转发 | 加入已有网络、允许子节点挂靠、参与多跳转发与被动广播确认 | **严禁转发任何包、严禁带子节点**；所有收发必须经唯一父节点（`ZC` 或某台 `ZR`）代理 |
| **信任中心（Trust Center）** | 集中式网络中**唯一担任 TC**：审批全网入网（`Update Device`）、存储与轮换独享 `TCLK` 链路密钥 | 仅将新子节点的入网请求封装为 APS 隧道上报给 `ZC` 审批 | 被认证对象 |

---

## 3. 协调器（`ZC`）信任中心单点瓶颈与无感克隆迁移四要素

### 3.1 廉价 NCP 协调器的 `Key Table` 与并发入网瓶颈

在集中式安全网（Centralized Security Network，Zigbee 3.0 默认形态）中，哪怕某颗新门磁是在三楼通过某台 `ZR` 灯泡关联进来的，`ZR` 自己手里也没有权力给它发密钥，必须发一条 `APS Update Device` 穿过三跳网格请示一楼的 `ZC`（`0x0000`），再由 `ZC` 单播下发加密的 `Transport Key` 并在 $5\text{ s}$ 内完成 **独享 `TCLK`（Trust Center Link Key）** 协商核验。

这就给 `ZC` 射频协处理器（NCP，如片上仅 $32 \sim 64\text{ KB}$ RAM 的老款 CC2530 或低配 EFR32 固件）埋下了两道容量瓶颈：
1. **独享链路密钥表（`Link Key Table`）槽位耗尽**：如果 NCP 固件在片内 Flash 只划了 `32` 个独享 `TCLK` 槽位，当家里接入第 `33` 台 Zigbee 3.0 设备时，要不直接拒绝密钥交换踢出网络，要不退化复用哈希派生密钥（`Transient / Hashed Link Key`，以网关主密钥对设备 `EUI-64` 实时做 HMAC 派生，从而在主机侧突破芯片固定表项限制——**这也是百节点大型网关的必选架构**）。
2. **批量上电入网风暴**：电工拉合总闸让 60 盏新灯同一秒发起 `Association + TCLK Exchange`（每盏灯要跟 `0x0000` 来回交互 6–8 条带 APS ACK 的加密帧），会瞬间挤爆 `ZC` 的并发 `APS Transaction` 池导致大半灯具超时退网。工程上网关必须采用**分批限时开窗（`PermitJoining` 每次开 $60 \sim 180\text{ s}$，按回路分闸上电）**。

### 3.2 `ZC` 硬件损毁后的“零重配网热替换”四项硬克隆条件

如果网关主板坏了，要换一台新网关上去让全屋 100 颗埋在棚顶和墙里的 Zigbee 设备**不用按复位键直接恢复通信**，新网关从云端备份恢复到新射频芯片时必须 100% 还原以下四项底层状态（缺一不可）：
1. **相同的 64-bit IEEE `EUI-64` 物理地址**（所有节点内存里的 `trustCenterAddress` 都死绑定了旧协调器的 64-bit MAC，新芯片必须将自定义 `EUI-64` 覆写为旧网关值！）；
2. **相同的 `Channel`、16-bit `PAN ID` 与 64-bit `Extended PAN ID`**；
3. **相同的当前 `Network Key`（含 `Key Sequence Number`）以及全部设备的 `TCLK` 密钥表（或哈希主种子）**；
4. **大幅向前跳变的 `NWK/APS Outgoing Security Frame Counter`（例如在备份时刻计数器的基础上强制 `+ 8192`）**！如果忘了恢复计数器直接从 `0` 开始发包，全屋路由器会判定新网关发出的所有指令均为重放攻击并全部静默丢弃。

---

## 4. 路由器（`ZR`）内存表约束与终端（`ZED`）`7.68 秒` 间接缓冲超时精确推导

```mermaid
sequenceDiagram
    participant GW as 协调器网关 (0x0000)
    participant ZR as 父节点路由器 (ZR, 常供电)
    participant ZED as 休眠门磁终端 (ZED, 电池供电)

    Note over ZED: 绝大部分时间关断射频深睡 (1.5 μA)
    GW->>ZR: 下发查询/配置报文 (目标为 ZED 短地址)
    Note over ZR: 查子表发现 ZED 是 RxOnWhenIdle=FALSE 休眠子节点!<br/>存入本地【间接发送缓冲区】并启动 7.68 s 销毁倒计时!
    alt 正常情况: ZED 轮询周期 T_poll = 4.0 s (< 7.68 s)
        ZED->>ZR: 醒来发送 IEEE 802.15.4 MAC Data Request (0x04)
        ZR-->>ZED: 硬件在 192 μs 内秒回 MAC ACK (置位 Frame Pending = 1!)
        Note over ZED: 见 Frame Pending = 1，保持接收机不睡继续听 ~2~5 ms
        ZR->>ZED: 吐出缓存的下行数据包
        ZED-->>ZR: 回复 MAC ACK (+ 应用层 APS ACK) ──▶ 关射频回睡!
    else 翻车事故: ZED 为省电把轮询周期改成了 T_poll = 30.0 s (> 7.68 s!)
        Note over ZR: t = 7.68 s 倒计时到期! 父节点强制丢弃缓存包 (MAC_TRANSACTION_EXPIRED 0xF0)!
        ZED->>ZR: t = 30.0 s 姗姗来迟发送 MAC Data Request
        ZR-->>ZED: 硬件回 MAC ACK (Frame Pending = 0, 包早就扔了!) ──▶ 下行 100% 永久丢包!
    end
```

### 4.1 为什么父节点间接缓存超时偏偏是 **`7.68 秒`**？（从物理层符号速率一步步推出来）

在 Silicon Labs EmberZNet（`EMBER_INDIRECT_TRANSMISSION_TIMEOUT = 7680`）或 TI Z-Stack 中，父节点替休眠子设备暂存下行报文的默认生命周期都是精确的 **$7.68\text{ s}$**。这不是拍脑袋定的经验值，而是由 **IEEE Std 802.15.4 MAC 层标准常量**严格算出来的：

1. **2.4 GHz O-QPSK 符号周期 $T_{\text{sym}}$**：物理层比特率 $250\text{ kbps}$，每 4 个比特映射为 1 个 32-chip 扩频符号，故符号速率为：

    $$R_s = \frac{250{,}000\text{ bit/s}}{4\text{ bit/symbol}} = 62{,}500\text{ symbols/s} \implies T_{\text{sym}} = \frac{1}{62{,}500}\text{ s} = \mathbf{16\ \mu\text{s}}$$

2. **基础超帧时长 `aBaseSuperframeDuration`**：IEEE 802.15.4 规定 1 个基础超帧固定包含 $16$ 个时隙，每个时隙固定 $60$ 个符号，总计 **$960\text{ symbols}$**：

    $$T_{\text{base\_sf}} = 960 \times 16\ \mu\text{s} = \mathbf{15{,}360\ \mu\text{s}} = \mathbf{15.36\text{ ms}}$$

3. **间接事务持久计数 `macTransactionPersistenceTime`**：Zigbee PRO 规范将该 MAC PIB 属性默认设定为 **`0x01F4`（十进制 `500` 个基础超帧周期）**。两者相乘：

    $$T_{\text{indirect}} = 500 \times 15.36\text{ ms} = \mathbf{7{,}680\text{ ms}} = \mathbf{7.68\text{ s}}$$

**为什么父节点 `ZR` 不能干脆替子节点把包存上 5 分钟？**
算一算 `ZR` 的片上 SRAM 就明白了！一颗单价几块钱的智能灯泡 `ZR` 最多允许挂靠 $16 \sim 32$ 个休眠传感器子节点，但为了省内存，它的**全芯片共享间接数据包缓冲池（Indirect Packet Pool）往往总共只有 $4 \sim 8$ 个 $128\text{ B}$ 槽位**！如果把存活期拉长到 5 分钟，只要有两三颗没电拆掉的僵尸门磁占住缓冲槽不来取包，整颗灯泡路由器在 5 分钟内就再也没法给其他正常在线的温湿度计和门锁转发任何下行指令了。

### 4.2 既要纽扣电池用 5 年（慢轮询 $> 5$ 分钟），又要下行不丢包的正解

理解了 `7.68 s` 红线，必须严格区分两个完全不同的超时定时器，并用标准 ZCL **`Poll Control Cluster (0x0020)`** 协同：

1. **子表老化剔除定时器（`End Device Timeout`，Zigbee PRO R21+ 引入）**：只管“父节点多久没听到这颗 `ZED` 的任何动静就把它从 `Child Table` 除名腾坑”（通过入网时 `End Device Timeout Request` 协商，可合法设为 $256\text{ 分钟}$ 甚至数天），**它绝不会延长 `7.68 s` 的数据包缓存寿命**！
2. **标准长休眠解法**：
    - 需要秒级被手机随时唤醒的执行器（如**智能门锁、智能窗帘电机**，电池容量大，用 4–8 节 AA 干电池）：必须把稳态轮询周期锁死在 **$T_{\text{poll}} \le 1.0 \sim 5.0\text{ s} < 7.68\text{ s}$**（并在 `Node Descriptor` 置位 `Extended Timeout`，让发送方 APS 重传等待时间从 $1.6\text{ s}$ 自动放宽至 $\sim 9\text{ s}$）；
    - 极小容量的纽扣电池传感器（如 CR2032 温湿度计）：平时按 **`Long Poll Interval`（如 $300\text{ s}$）** 慢轮询保活；每隔例如 $30\text{ 分钟}$ 主动向网关发一帧 **`Poll Control::Check-in` 命令**，随即自动切入持续 $10\text{ s}$ 的 **`Fast Poll Mode`（每 $0.25\text{ s}$ 高频轮询一次）**。网关平时把要改的采样阈值先存在自己充裕的数据库里，一收到 `Check-in` 立刻在接下来的 $10\text{ s}$ 高速窗口内一气呵成下发完毕！

---

## 5. 失效边界与现场部署铁律

1. **“智能灯被墙壁机械物理开关拉断电”引发的雪崩孤儿潮**：这是家庭现场最隐蔽的网状网杀手！许多用户装了 Zigbee 智能灯泡（常电 `ZR`，自动吸纳了周围 10 颗电池门窗磁做自己的子节点），但家人习惯顺手按下墙上的**传统机械翘板开关**把灯泡物理断电。灯泡一断电，挂在它名下的 10 颗门窗磁瞬间同时丢爹，在下一次发包连续收不到父节点 MAC ACK 后集体发起全信道 `Rejoin Request` 找新爹，期间不仅造成数秒至数十秒的安防漏报，每天反复拉闸还会让纽扣电池传感器因频繁全信道扫描提前半年没电！**工程铁律：充当骨干路由的智能灯必须搭配“凌动开关 / 转无线模式智能墙壁开关（保持灯具 24 小时不断市电）”，或优先靠永不拔电的智能墙插与零火线智能墙壁开关构建 `ZR` 骨干网**。
2. **边缘弱信号父节点“粘滞不放”（Sticky Parent）**：`ZED` 只有在**连续 100% 收不到当前父节点的 MAC ACK** 时才会触发 `Orphan / Rejoin` 换爹。即使旧父节点隔了两堵墙 RSSI 跌到 $-92\text{ dBm}$（丢包重传率高达 $60\%$），只要三次硬件重传里偶尔还能蹭回一个 ACK，`ZED` 就会死死抱住这个远端劣质父节点不撒手，哪怕它正下方 $1\text{ m}$ 处刚新插了一只信号 $-40\text{ dBm}$ 的新智能插座！高质量固件应在监测到长期平均父链路重传率 $>30\%$ 时主动在空闲期触发一次择优 `Secure Rejoin` 刷新父节点。

---

## 参考文献

[1] Connectivity Standards Alliance (CSA), *Zigbee PRO 2023 Specification (Revision 23)*, Section 3.6.1 (Device Roles), Section 3.6.10 (`End Device Timeout` Child Aging) & Chapter 4 (Trust Center Operations), 2023.  
[2] IEEE Computer Society, *IEEE Std 802.15.4-2020*, Clause 6.7.2 (Indirect Data Transmission) & Clause 8.4.3 (`macTransactionPersistenceTime` & `aBaseSuperframeDuration`), July 2020.  
[3] Connectivity Standards Alliance (CSA), *Zigbee Cluster Library Specification Revision 8*, Section 3.16 (`Poll Control` Cluster `0x0020`), 2021.  
[4] Silicon Labs, *UG103.02: Zigbee Fundamentals — Parent/Child Indirect Transmission Timeout and End Device Polling*, Technical User Guide, 2023.
