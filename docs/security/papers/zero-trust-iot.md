---
schema_version: '1.0'
id: zero-trust-iot
title: 零信任架构与IoT：从"城堡护城河"到"永不信任"
layer: 6
content_type: technical_analysis
difficulty: advanced
reading_time: 24
prerequisites:
  - compliance-framework-nist-etsi
  - intrusion-detection-edge
  - sbom-software-supply-chain
tags:
  - 零信任
  - ZTA
  - 微分段
  - MUD
  - NIST-800-207
  - 持续认证
  - PEP-PDP
---
# 零信任架构与IoT：从"城堡护城河"到"永不信任"

传统园区与工厂网络依赖“边界防火墙集中设防、内网同子网设备默认互信”的平面网络模型。这种模型在物联网（IoT）场景下一触即溃：一台接入内网 Wi-Fi 或二层交换机的廉价温湿度显示屏、网络打印机或智能门禁一旦因固件漏洞被远程接管，攻击者无需再过任何防火墙，就能在同一二层广播域内直接扫描并向 PLC、数据库或视频存储服务器发起横向攻击。

依据 **NIST SP 800-207《零信任架构（Zero Trust Architecture, ZTA）》**[1]，零信任的核心工程要求只有一句话：**网络位置（如“身处内网 VLAN”）不再赋予任何隐式信任；每一次资源访问与会话建立都必须基于密码学设备身份、软件完整性状态与最小权限策略做显式认证与动态授权**。

然而，把源于企业办公云（如 Google BeyondCorp [8]）的零信任搬进物联网，立刻会撞上受限终端的物理铁壁：只有 $64\text{ KB}$ RAM、跑在 $127\text{ B}$ 帧长 IEEE 802.15.4 链路与纽扣电池上的传感器，既装不下企业级零信任客户端代理（Agent），也承受不起动辄数千字节的传统双向 X.509 mTLS 握手。本文拆解 NIST SP 800-207 的 **PEP/PDP 控制面与网关代理落位**、**IETF MUD（RFC 8520）确定性微分段**，重点建立 **mTLS 1.3 vs DTLS 1.3 vs IETF EDHOC (RFC 9528) + OSCORE (RFC 8613) 的精确字节级轻量密码协议栈对比**，并通过手算会话重认证能耗账本划清物联网零信任的真实工程边界。

---

## 1. NIST SP 800-207 在受限 IoT 中的 PEP / PDP 拓扑落位

NIST SP 800-207 [1] 将零信任系统划分为**控制平面（策略决策点 PDP = 策略引擎 PE + 策略管理器 PA）**与**数据平面（策略执行点 PEP）**。针对算力跨度从 8 位裸机传感器到边缘 Linux 容器的异构 IoT 现场，PEP 不能强求统一装在终端内部，必须采用**“端侧轻量密码身份 + 网关代理式 PEP”**双轨落位：

```text
                       ┌──────────────────────────────────────────────────────┐
                       │              控制平面: PDP (策略引擎 PE + PA)          │
                       │  输入信号: PKI/设备唯一证书 | MUD 描述文件 (RFC 8520) │
                       │            启动远程证明摘要 | SBOM 漏洞态势 | 流量基线 │
                       └──────────────────────────┬───────────────────────────┘
                                                  │ 下发会话令牌 / 动态 eBPF·SDN 白名单规则
        ┌─────────────────────────────────────────┴───────────────────────────────────┐
        ▼ (形态 A: 受限 IP/6LoWPAN 节点端到端零信任)                                   ▼ (形态 B: 遗留无密码串口/Modbus 终端代理式零信任)
[Cortex-M33 传感器] ═══(EDHOC 101-242B 双向握手 + OSCORE 逐包认证)═══► [边缘接入网关 PEP] ◄══(物理点对点短线)══ [存量明文 PLC]
  (内置 PUF/SE 根密钥，无隐式网段特权，跨代理保端到端安全)               (代为终止 mTLS/SPIFFE 身份，强制执行 MUD 功能码与目的白名单)
```

### 1.1 IETF MUD（RFC 8520）：用确定性设备契约实现自动化微分段

给办公笔记本写零信任访问列表很难，因为员工每天访问的网站千变万化；但**物联网终端的功能在出厂那一刻就是高度收敛且确定的**——一台网络摄像头永远只应该向指定的本地 NVR 视频存储 IP 发送 RTSP 流、向本地 NTP 服务器对时、向厂商固定签名域名拉取 OTA 固件，**绝无任何理由主动向内网其他摄像头的 `TCP/23` 或 PLC 的 `TCP/502` 发起连接**！

IETF **RFC 8520《制造商使用描述（Manufacturer Usage Description, MUD）》**[2] 将这一物理规律标准化为机器可自动执行的零信任契约：
1. 设备入网时（通过 802.1X EAP-TLS 证书扩展、DHCP Option 161 或 LLDP），向接入交换机/网关上报一个厂商签名的 `MUD URL`；
2. 本地 **MUD Manager（充当 PDP 组件）**拉取并验签对应的 YANG/JSON 格式 MUD 文件，解析出该型号设备**仅被允许的入站/出站协议、端口与逻辑角色（如 `my-controller`、指定云域名）**；
3. PDP 自动将其编译为接入交换机端口 ACL、SDN 流表或网关 `eBPF/nftables` 微分段规则（PEP 执行），默认拒绝（Default-Deny）契约之外的一切东西向与南北向包 [9]。即便该摄像头次日爆出未公开 0-day 被黑客拿下 Root 权限，攻击脚本发出的第一条内网横向扫描包也会在交换机接入端口被直接丢弃并触发态势降级。

---

## 2. 受限零信任轻量密码协议栈硬核对比：mTLS 1.3 vs DTLS 1.3 vs EDHOC + OSCORE

零信任第二条铁律是“**所有通信不论身处内网外网一律双向密码学认证与加密**”。但在低功耗有损无线网（LPWAN / IEEE 802.15.4 6LoWPAN，物理层最大帧长 MTU 仅 $127\text{ Bytes}$；LoRaWAN 低速扩频下最大单帧载荷仅 $51\text{--}222\text{ Bytes}$）上，直接套用 IT 领域的 mTLS 1.3 会遭遇严重的协议体积碰撞。

2024 年 3 月 IETF 正式发布 **RFC 9528（EDHOC：基于 COSE 的临时 Diffie-Hellman 认证密钥交换）**[5]，与 **RFC 8613（OSCORE：受限 RESTful 环境对象级安全）**[6] 共同构成了受限物联网零信任的黄金轻量安全栈。我们将三套标准协议的真实线缆字节开销逐项拆开对照：

| 协议维度 | **mTLS 1.3** (RFC 8446 [3]) | **DTLS 1.3** (RFC 9147 [4]) | **EDHOC (RFC 9528 [5]) + OSCORE (RFC 8613 [6])** |
| :--- | :--- | :--- | :--- |
| **底层传输承载** | 强依赖 **TCP**（先走 3 次握手，丢包有队头阻塞） | **UDP**（无连接，支持 Connection ID 抗 NAT 漂移） | **协议无关！** 可直接跑在 CoAP (UDP/TCP)、BLE GATT、LoRaWAN 甚至裸链路帧上 |
| **编码格式** | TLS 定制二进制 + ASN.1 DER X.509 证书 | TLS/DTLS 二进制记录层（紧凑头最少 $2\text{--}5\text{ B}$） | 极简 **CBOR (RFC 8949)** + **COSE (RFC 9052)** + C509 / CWT 紧凑凭证 |
| **双向认证握手总字节数** | X.509 双向证书链：**$\approx 2{,}000\text{--}3{,}800\text{ B}$**（PSK/RPK 裁剪后约 $550\text{--}900\text{ B}$） | X.509 双向证书：**$\approx 1{,}300\text{--}2{,}600\text{ B}$**（PSK/RPK 裁剪后约 $420\text{--}750\text{ B}$） | **仅需 $101\text{--}242\text{ Bytes}$（共 3 条极短消息！）**[5] |
| **数据期每包安全头+标签开销** | $5\text{ B}$ TLS 记录头 + $16\text{ B}$ AEAD Tag + $1\text{ B}$ ContentType $= \mathbf{22\text{ B}}$（另加 TCP 头 $20\text{--}32\text{ B}$） | 紧凑头 $2\text{--}5\text{ B}$ + $8/16\text{ B}$ AEAD Tag $= \mathbf{10\text{--}21\text{ B}}$ | OSCORE 压缩选项（约 $5\text{--}12\text{ B}$）+ $8\text{ B}$ AES-CCM-16-64-128 Tag $= \mathbf{13\text{--}20\text{ B}}$ |
| **跨越边缘 CoAP 代理的端到端性** | **在反向代理处被迫解密终止**（代理被攻破则明文全泄） | **在 CoAP-HTTP/CoAP 代理处被迫终止** | **真正跨代理端到端加密！** 仅暴露转发所需外层 CoAP 路由头，内层 URI 与载荷在代理处保持密文 |
| **802.15.4（净荷 ~96 B/帧）分片表现** | 握手需拆 **25–40 个分片** + TCP ACK 往返 | 握手需拆 **14–28 个分片** | **零分片（或最多 2 帧）！** 3 条握手消息每条均可单帧直达 |

### 2.1 EDHOC（RFC 9528 Section 1.2）三条握手消息的精确字节账单

为什么 EDHOC 能把同样具备 **128-bit 安全强度 + 椭圆曲线前向保密（X25519 或 P-256 ECDHE） + 双向非对称身份认证** 的握手从两千多字节压到 **101 字节**？它砍掉了所有传统 TLS 冗余协商文本扩展，用单字节 CBOR 整数表示密码套件，并允许双方仅发送短密钥标识符（`kid`）或紧凑证书 SHA-256 截断指纹（`x5t`）来索引预分发/MUD 登记的公钥（数据源自 **RFC 9528 Section 1.2 Table 1** [5]）：

```text
发起方 Initiator (受限传感器 I)                                    响应方 Responder (零信任网关 / 服务端 R)
       │                                                                      │
       ├── Message 1: METHOD, SUITES_I, G_X (32B 临时公钥), C_I ─────────────►│  [固定仅 37 Bytes!]
       │                                                                      │
       │◄─ Message 2: G_Y (32B 临时公钥) || Enc( C_R, ID_CRED_R, Sig_or_MAC_2 )┤  [Static DH+kid: 45 B | ECDSA+kid: 102 B]
       │                                                                      │
       ├── Message 3: AEAD_Enc( ID_CRED_I, Sig_or_MAC_3 ) ───────────────────►│  [Static DH+kid: 19 B | ECDSA+kid:  77 B]
       │                                                                      │
       ▼               双端由 EDHOC Exporter 无缝派生出 OSCORE 主密钥与盐值 (Master Secret & Salt)             ▼
```

| 认证密钥类型与凭证标识方式（RFC 9528 Section 1.2）[5] | Message 1 (Bytes) | Message 2 (Bytes) | Message 3 (Bytes) | **完整双向认证握手总体积** |
| :--- | :---: | :---: | :---: | :---: |
| **静态 DH 认证密钥 + 单字节 `kid` 标识** | $37$ | $45$ | $19$ | **$101\text{ Bytes}$** |
| **静态 DH 认证密钥 + 证书哈希 `x5t` 标识** | $37$ | $58$ | $33$ | **$128\text{ Bytes}$** |
| **ECDSA / Ed25519 签名密钥 + 单字节 `kid` 标识** | $37$ | $102$ | $77$ | **$216\text{ Bytes}$** |
| **ECDSA / Ed25519 签名密钥 + 证书哈希 `x5t` 标识** | $37$ | $115$ | $90$ | **$242\text{ Bytes}$** |

握手一结束，调用 `EDHOC_Exporter` 直接在双方内存中生成 **OSCORE 安全上下文**，后续每条 CoAP 传感器读写请求都自带严格递增的 `Partial IV`（序列号防重放）与 8 字节 AEAD 认证标签——既满足了零信任“逐请求认证与最小权限绑定”，又没有压垮窄带无线空口。

---

## 3. 最小手算算例：零信任“持续会话重认证”的电池能耗与暴露窗口账本

零信任原则要求**“按短期会话动态授予访问、定期重认证轮换会话密钥以限制凭证泄露影响窗”**[1]。但在电池供电的物联网终端上，如果照搬互联网微服务“每 5 分钟强制断开重做一次完整双向证书握手”的策略，电池能撑多久？我们用精确公式算一遍。

**硬件与链路基准参数**：
- 终端电源：$1{,}900\text{ J}$ 有效可用电量的 CR2032 纽扣电池（设计目标寿命 $\ge 5$ 年，故分配给**安全重认证握手的五年总能量预算上限设为电池总量的 $2\% = 38\text{ J}$，即每年不超过 $7.6\text{ J}$**）；
- 无线空口：IEEE 802.15.4（$250\text{ kbps}$，收发功率 $45\text{ mW}$，每收发 $1\text{ Byte}$ 射频耗能 **$e_{\text{RF}} = 1.44\,\mu\text{J/B}$**）；
- MCU 密码协处理器（Cortex-M33 + 硬件 ECC/AES 加速器）：完成一次 ECDHE + 签名/验签（双端交互中本端执行 1 次密钥生成、1 次共享秘密计算、1 次签名、1 次验签）耗电约 **$E_{\text{ECC}} = 0.42\text{ mJ}$**（若无硬件加速纯软件跑则约 $2.8\text{ mJ}$）。

现在对比三种零信任重认证配置方案的**单次握手能耗 $E_{\text{hs}}$** 与**全年能耗 $E_{\text{year}}$**：

1. **错误照搬方案 A（每 $5\text{ 分钟}$ 强制重跑一次完整双向 X.509 DTLS 握手，往返共 $2{,}200\text{ Bytes}$ + 约 $15\%$ 分片重传开销 $= 2{,}530\text{ B}$）**：
    - 单次重认证能耗：

        $$E_{\text{hs}}^{(A)} = 2{,}530\text{ B} \times 1.44\,\mu\text{J/B} + 0.42\text{ mJ} = 3.643\text{ mJ} + 0.420\text{ mJ} = \mathbf{4.063\text{ mJ}}$$

    - 每年重认证次数 $N_{5\text{min}} = \frac{365 \times 24 \times 60}{5} = 105{,}120\text{ 次/年}$；
    - **全年仅握手耗电**：

        $$E_{\text{year}}^{(A)} = 105{,}120 \times 4.063\text{ mJ} = \mathbf{427.1\text{ J/年}}$$

        **每年狂吞整颗电池 $22.5\%$ 的总电量**（超出 $7.6\text{ J}$ 安全预算 **$56$ 倍**！），五年寿命传感器不到两年就因频繁重握手彻底断电阵亡！

2. **物联网原生零信任方案 B（每 $4\text{ 小时}$ 执行一次 EDHOC `ECDSA+kid` $216\text{ B}$ 握手轮换主密钥 + 期间每包走 OSCORE 序列号认证 + 网关侧近实时异常即时吊销）**：
    - 单次 EDHOC 重认证能耗（无分片重传惩罚）：

        $$E_{\text{hs}}^{(B)} = 216\text{ B} \times 1.44\,\mu\text{J/B} + 0.42\text{ mJ} = 0.311\text{ mJ} + 0.420\text{ mJ} = \mathbf{0.731\text{ mJ}}$$

        （若采用静态 DH `101 B` 模式，单次更低至 $0.145 + 0.21 = \mathbf{0.355\text{ mJ}}$，比传统 X.509 握手省电 **$11.4\times$**！）
    - 每年重认证次数（每 $4\text{ h}$ 一次，每天 $6$ 次）$N_{4\text{h}} = 365 \times 6 = 2{,}190\text{ 次/年}$；
    - **全年握手总耗电**：

        $$E_{\text{year}}^{(B)} = 2{,}190 \times 0.731\text{ mJ} = \mathbf{1.60\text{ J/年}}$$

        **仅占纽扣电池总电量的 $0.084\%$/年**（远低于 $7.6\text{ J}$ 预算）！

> **为什么方案 B 没有因为“4 小时轮换一次会话密钥”而降低零信任安全性？**
> 因为在方案 B 中，“持续信任评估（Continuous Trust Evaluation）”与“密码重握手”实现了**读写解耦**：数据面上每一条 CoAP/OSCORE 请求都带着密码学绑定的 `Sender ID` 与 `Partial IV`；控制面上的边缘网关 PEP 实时核验该设备的 MUD 行为轮廓与流量速率——**一旦某传感器在会话第 10 秒出现越权访问企图，网关 PEP 无需等待 4 小时到期，可在 $< 1\text{ ms}$ 内直接从本地内存吊销其 OSCORE 安全上下文（即时切断会话）**！只有周期性的前向保密密钥滚动才需要唤醒终端跑 $216\text{ B}$ 的 EDHOC。

---

## 4. 动态信任评估、开源组件与工程失效边界

### 4.1 多维动态态势信号与分级处置（严禁单一软分数直接硬拉闸）

在边缘网关 PDP 中，设备的实时信任状态不应依赖拍脑袋凑权重的单一魔法总分，而应拆分为**硬性准入否决项（Hard Gates）**与**软性行为降级信号（Soft Signals）**：
- **硬性否决项（不满足即拒绝建链或切入隔离修复 VLAN）**：① 硬件设备证书签名无效或已被 CRL/OCSP 吊销；② 启动远程证明（Remote Attestation，如基于 IETF RATS RFC 9334）上报的固件哈希与授权发布清单不匹配；③ 访问目标超出 MUD 白名单契约；
- **软性降级信号（触发限流、镜像深检或提升重认证频率）**：① 设备 SBOM 检出新披露高危 CVE 但现场尚未到停机补丁窗口；② 流量包速率或时间间隔偏离历史自编码器基线（但目标 IP 仍在合法列表内）。

### 4.2 主流零信任基础设施在边缘/IoT 的适配矩阵

| 开源 / 标准组件 | 技术定位 | 在 IoT / 边缘零信任中的最佳落位 | 不适用的物理边界 |
| :--- | :--- | :--- | :--- |
| **SPIFFE / SPIRE** | 自动化短生命周期工作负载身份（X.509-SVID / JWT-SVID） | 边缘 Linux 网关上的容器微服务与协议适配器自动轮换身份 | 无法直接装进无 POSIX 操作系统的裸机 Cortex-M MCU |
| **eBPF / Cilium** | 内核态身份感知 L3/L4/L7 线速策略执行点（PEP） | 边缘服务器与现代 Linux 工业网关上的微秒级微分段 | 旧内核（$< 4.19$）嵌入式裁剪路由器不支持完整 eBPF 特性 |
| **OpenZiti** | 应用内嵌零信任覆盖网络（暗端口，无公网监听暴露面） | 跨公网远程运维通道、带 C-SDK 的中高端智能终端 | 几十 KB RAM 的 802.15.4 极受限传感节点 |
| **uoscore-uedhoc** | 符合 RFC 9528 / RFC 8613 的极简 C 实现 | **Zephyr / FreeRTOS 受限 MCU 终端（Flash 占用约 $15\text{--}30\text{ KB}$）** | 仅保护 CoAP/REST 对象层，非通用任意 TCP 字节流隧道 |

### 4.3 三大生死攸关的工程失效边界

1. **云端 PDP 断网时的“Fail-Closed 停产灾难”**：办公网零信任在连不上认证中心时默认 `Fail-Closed`（全部拒绝访问，员工最多暂停办公半小时）；**但在医院手术室监护网、化工厂闭环控制网或地下矿井物联网中，外网光纤被挖断导致边缘网关连不上云端全局 PDP 时，如果网关 PEP 机械执行 `Fail-Closed` 掐断本地传感器到控制器的会话，将直接酿成人员伤亡或生产事故！**
    - **硬性架构要求**：边缘网关必须内置**本地自治 PDP 副本与策略/吊销列表持久化缓存**。广域网断连期间转入 **`Fail-Operational`（降级确定性最小权限运行模式）**：维持断网前已认证通过的本地闭环控制白名单（MUD 基础控制流），仅冻结远程运维接入、外部配置修改与新未知设备入网请求。
2. **MUD 文件供应链失准与厂商弃养边界**：现实中大量白牌传感器厂商根本不提供 RFC 8520 MUD 文件，或者固件 OTA 升级新增了一个合法云遥测端口却忘了同步更新签名 MUD 文件，导致网关升级后全量误阻断。落地时网关须具备**“上线首周沙箱自学习生成候选本地 MUD 契约 $\to$ 架构师审核签名固化 $\to$ 固件升级金丝雀灰度放行”**的兜底能力 [9]。
3. **网关代理单点失陷风险**：对于形态 B 中的无密码遗产 PLC，所有零信任保证终止于近端接入网关 PEP。若网关与 PLC 之间跨过了无人看管的走廊交换机，攻击者插线进该二层交换机仍可直打明文 PLC——因此代理式 PEP 必须遵循**“一柜一代理”或点对点物理直连端口隔离（Private VLAN）**，把未加密最后一米锁在带锁电气柜内部。

---

## 参考文献

[1] S. Rose, O. Borchert, S. Mitchell, and S. Connelly, *Zero Trust Architecture*, NIST Special Publication (SP) 800-207, National Institute of Standards and Technology, Aug. 2020.
[2] E. Lear, R. Droms, and D. Romascanu, *Manufacturer Usage Description Specification*, IETF RFC 8520, Mar. 2019.
[3] E. Rescorla, *The Transport Layer Security (TLS) Protocol Version 1.3*, IETF RFC 8446, Aug. 2018.
[4] E. Rescorla, H. Tschofenig, and N. Modadugu, *The Datagram Transport Layer Security (DTLS) Protocol Version 1.3*, IETF RFC 9147, Apr. 2022.
[5] G. Selander, J. Mattsson, and F. Palombini, *Ephemeral Diffie-Hellman Over COSE (EDHOC)*, IETF RFC 9528, Mar. 2024.
[6] G. Selander, J. Mattsson, F. Palombini, and L. Seitz, *Object Security for Constrained RESTful Environments (OSCORE)*, IETF RFC 8613, July 2019.
[7] H. Birkholz, D. Thaler, M. Richardson, N. Smith, and W. Pan, *Remote ATtestation procedureS (RATS) Architecture*, IETF RFC 9334, Jan. 2023.
[8] R. Ward and B. Beyer, "BeyondCorp: A New Approach to Enterprise Security," *USENIX ;login:*, vol. 39, no. 6, pp. 6–11, Dec. 2014.
[9] A. Hamza, H. H. Gharakheili, and V. Sivaraman, "IoT Network Security: Requirements, Threats, and Countermeasures" and "Clear as MUD: Generating, Validating and Applying IoT Behavioral Profiles," in *Proc. ACM SIGCOMM Workshop on IoT Security and Privacy*, pp. 8–14, 2018.
[10] A. Kerman et al., *Implementing a Zero Trust Architecture*, NIST Special Publication 1800-35, National Cybersecurity Center of Excellence (NCCoE), 2023.
