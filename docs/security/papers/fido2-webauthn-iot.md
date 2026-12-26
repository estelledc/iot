---
schema_version: '1.0'
id: fido2-webauthn-iot
title: 身份联邦 FIDO2/WebAuthn 在 IoT 中的应用
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - puf-device-authentication
  - secure-boot-root-of-trust
  - ota-secure-update
tags:
  - FIDO2
  - WebAuthn
  - Passkeys
  - 设备认证
  - FDO
  - 安全元件
  - CTAP2
  - IoT身份
---
# 身份联邦 FIDO2/WebAuthn 在 IoT 中的应用

## 1. 现实痛点：为什么预共享口令与传统 PKI 撑不住大规模边缘认证

在工业边缘网关运维登录、智能楼宇门禁授权以及百万级传感器自动化入网中，传统身份认证长期陷在两难困境里：

- **静态口令与预共享密钥（PSK）**：一旦运维平台数据库被脱库或产线烧录清单外泄，全网设备即面临批量撞库接管；更致命的是，口令完全不绑定通信对端的域名身份，运维人员只要被骗连入高仿钓鱼网关控制台，输入的口令与动态验证码（OTP）就会被中间人实时转发劫持。
- **传统自建 X.509 PKI 体系**：虽然采用非对称公私钥，但要求企业维护高安全等级的私有 CA、周期性证书轮换与在线吊销查询（CRL / OCSP），且针对“尚未确定最终买家的通用出厂硬件”，工厂根本无法在出厂那刻就把买家的私有 CA 根证书提前写进设备里。

FIDO2 体系通过 **W3C WebAuthn Level 2**[1]（客户端与依赖方服务器之间的标准应用层协议）与 **FIDO CTAP2.1**[2]（客户端宿主与硬件认证器之间的本地通信协议），配合面向无人值守物联网设备的 **FIDO Device Onboard（FDO v1.1）**[3] 规范，分别解决了**“人到边缘网关的防钓鱼硬件强认证”**与**“无屏受限设备从工厂到买家的零接触密码学所有权移交”**两大核心工程问题。

---

## 2. W3C WebAuthn Level 2 与 CTAP2.1 协议交互流及字节级结构

在运维人员接入工业边缘网关控制台（或智能家居本地中枢）的场景中，FIDO2 由三类实体构成严格隔离的信任链：**依赖方（Relying Party, RP，网关或云后台，仅存公钥）** $\leftrightarrow$ **客户端（Client，浏览器或本地代理，负责校验 TLS 源域名 `origin`）** $\leftrightarrow$ **认证器（Authenticator，USB/NFC/BLE 硬件安全密钥或板载 TPM 2.0 / 安全元件 SE，私钥永不导出）**。

```
  [依赖方 RP: gw.factory.internal]       [客户端 Client (浏览器/宿主)]         [硬件认证器 SE / 漫游密钥]
   1. 生成 32B 随机 challenge ─────────► 校验 TLS 真实域名 origin
                                         构造 clientDataJSON 并算 SHA-256
                                         ──── CTAP2.1 CBOR (0x01 / 0x02) ────► SE 内部查/生密钥 (P-256/Ed25519)
                                                                               递增非易失计数器 signCount
                                                                               对 authData || clientDataHash 签名
   3. 核验 rpIdHash、origin、flags ◄──── 封装 PublicKeyCredential 响应 ◄────── 返回 CBOR 签名与 authData
      校验 signCount 严格递增 + 公钥验签
```

### 2.1 注册阶段（`authenticatorMakeCredential`, 命令字节 `0x01`）
当网关后台（RP ID 设为 `"gw.factory.internal"`）发起新运维密钥绑定时，下发至少 $16\text{ B}$（推荐 $32\text{ B}$）密码学随机挑战值 `challenge` 及允许的 COSE 公钥算法列表（依据 RFC 8152 / RFC 9053[4]：`-7` 代表 **ES256** 即 ECDSA over P-256 with SHA-256；`-8` 代表 **EdDSA / Ed25519**）。

客户端校验证书域名后通过 USB HID / BLE / NFC 向认证器发送 **CTAP2.1 CBOR 编码请求**：
```text
authenticatorMakeCredential (0x01) CBOR 参数映射：
  0x01 (clientDataHash) : h'<32-byte SHA-256 of clientDataJSON>'
  0x02 (rp)             : {"id": "gw.factory.internal", "name": "Factory Edge GW"}
  0x03 (user)           : {"id": h'88a1...0f', "name": "ops-admin"}
  0x04 (pubKeyCredParams): [{"type": "public-key", "alg": -7}, {"type": "public-key", "alg": -8}]
  0x07 (options)        : {"rk": true, "uv": true}   # rk=可发现驻留凭证, uv=强制本地PIN/指纹核验
```
安全元件在芯片内部生成专属于该 `rp.id` 的非对称密钥对 $(sk_{\text{cred}}, pk_{\text{cred}})$，返回 CBOR 编码的 `attestationObject`，内含验证器数据 `authData`（含新生成的 `credentialId` 与 COSE 公钥字节）以及由硬件出厂证明私钥签署的 `attStmt`（证明该密钥确实诞生于通过认证的真实硬件 SE 而非恶意软件模拟器）。

### 2.2 认证阶段（`authenticatorGetAssertion`, 命令字节 `0x02`）与签名防钓鱼字节算式
登录验证时，认证器硬件签名引擎绝不是简单地对服务端发来的随机数裸签，而是对 **`authenticatorData` 与 `clientDataHash` 的精确拼接字节流**执行 ECDSA / Ed25519 签名[1][2]：

$$
\text{SignedPayload} = \underbrace{\text{rpIdHash}}_{32\text{ B}} \parallel \underbrace{\text{flags}}_{1\text{ B}} \parallel \underbrace{\text{signCount}}_{4\text{ B (Big-Endian)}} \parallel \underbrace{\text{clientDataHash}}_{32\text{ B}}
$$

（无扩展字段时固定为 **$32 + 1 + 4 + 32 = 69\text{ Bytes}$**）。逐字段看清它如何在物理与数学上封死三类攻击：

1. **为什么中间人高仿钓鱼网站 $100\%$ 失效（双端域名硬绑定）**：
    假设攻击者搭了一个一模一样的假网关登录页 `https://gw-factory.evil.com`，诱骗拥有真实硬件密钥的运维工程师插上密钥并按下了指纹确认：
    - 客户端宿主在构建 `clientDataJSON` 时，直接读取底层 TLS 握手验证过的真实源域名，强制写入 `"origin": "https://gw-factory.evil.com"`，并依据同源策略拒绝钓鱼页面冒领 `"gw.factory.internal"` 作为 `rpId`；
    - 认证器收到的 `rp.id` 是 `"gw-factory.evil.com"`，第一是不匹配真实网关注册的 `credentialId`（对于非驻留密钥，认证器常用芯片主密钥 $K_{\text{wrap}}$ 对私钥与 `rpId` 做认证加密封装成 `credentialId`，`rpId` 一换直接解封校验失败拒签！）；第二即便签出响应，`rpIdHash` 也是 `SHA-256("gw-factory.evil.com")`，中间人把这串 $69\text{ B}$ 签名转发给真网关 `gw.factory.internal` 时，`rpIdHash` 与 `clientDataJSON.origin` 双双失配，当场验签失败！
2. **`flags`（1 Byte 位掩码）强制在场与核身策略**：
    - `Bit 0 (UP, User Present)`：硬件电容按键被真实物理触摸（阻止后台木马在用户不知情时静默批量调用安全密钥签名）；
    - `Bit 2 (UV, User Verified)`：在认证器本地通过了 PIN 码或片上指纹比对（即使硬件钥匙遗落在工位被外人捡到，无 PIN 也置不了 `UV=1`）。
3. **`signCount`（4 Bytes 无符号大端单调计数器）抓捕硬件克隆**：
    每次调用 `authenticatorGetAssertion`，安全元件内部的非易失计数器严格加 1 并签入报文中。RP 后台持久化保存该凭证上次成功认证的计数值 $C_{\text{last}}$：若某次合法签名解出的 $C_{\text{new}} \le C_{\text{last}}$（针对实现了非零计数器的硬件 SE），说明存在两把持有同一私钥的克隆设备在交替使用（或安全元件外部加密存储惨遭旧快照回滚重放），网关立即锁定该凭证并触发安全审计告警！

---

## 3. 无屏受限 IoT 设备的两条落地路径与适用边界

把 FIDO 搬进物联网时，最常见的架构错误是不分青红皂白地喊“给每个传感器装 WebAuthn / Passkeys”。必须严格区分**交互式边缘管理**与**无人值守设备入网**两条完全不同的技术栈：

### 3.1 严禁将消费级云同步 Passkeys 用于工业设备机器身份
消费级通行密钥（Synced Passkeys）的核心卖点是方便个人用户换手机：私钥允许被加密打包并通过 iCloud Keychain 或 Google 账号跨多台终端云端同步。但在物联网机器对机器（M2M）身份中，**设备私钥一旦允许离开单颗硬件芯片同步到云端密码库，就违背了“单点物理攻破不影响其他设备”的硬件信任根底线**。IoT 设备凭证必须锁定为**硬件绑定不可导出凭证（Device-bound Non-exportable Credential）**，且无人值守接口须配置 `userVerification = discouraged`（因为野外传感器上根本没有人类手指去按电容键）。

### 3.2 路径一：现场近场漫游认证器运维无屏设备（BLE / NFC CTAP2.1）
对于安装在配电箱或机柜内、没有屏幕和键盘的工业控制器/PLC 网关，现场工程师排障时无需插串口输固定密码：手机或工牌硬件认证器通过 **BLE（蓝牙低功耗）或 NFC** 与现场网关建立本地绑定，或工程师用手机浏览器扫码代理网关发出的 WebAuthn 挑战，经 CTAP2.1 完成近场物理接触授权后，网关签发有效期仅 $15\text{ 分钟}$ 的受限调试会话。

### 3.3 路径二：无人值守设备零接触入网——FIDO Device Onboard（FDO v1.1）
对于成千上万台出厂装进纸箱发往全球不同客户现场的无屏传感器/摄像头，它们既没有浏览器栈，也没有人工逐台扫码配网的条件。FIDO 联盟为此专门制定了 **FDO（FIDO Device Onboard v1.1）**[3] 延迟绑定（Late-Binding）协议，通过一张密码学签名链构成的**所有权凭证（Ownership Voucher, OV）**实现从晶圆代工厂到最终业主云平台的零接触移交：

| FDO 协议阶段 | 交互主体 | 输入与密码学动作 | 输出状态 |
| --- | --- | --- | --- |
| **DI（Device Initialization）** | 产线烧录站 $\leftrightarrow$ 待出厂设备 | 设备在片上安全元件（如 ATECC608B / SE050 / TPM）[5]内生成唯一设备公私钥对，向产线输出公钥证明，写入会合服务器（Rendezvous）根信任锚 | 产线生成初始**所有权凭证头部（OV Header）**随物流电子单流转；工厂无需知晓最终买家是谁 |
| **TO0（Transfer Ownership 0）** | 最终业主平台（Owner）$\leftrightarrow$ 会合服务器（RV） | 供应链每一级分销商在 OV 上追加下一手买家的公钥签名（构成不可伪造的哈希签名背书链）；最终业主持完整 OV 向 RV 注册自己管理后台的当前 IP/DNS | RV 缓存 `Device_GUID -> Owner_Address` 的带签名限时路由映射 |
| **TO1（Transfer Ownership 1）** | 现场首次上电设备 $\leftrightarrow$ 会合服务器（RV） | 设备在现场通电连上基础外网后，以设备身份签名向 RV 发起寻主请求（`ProveToRV`） | 设备拿回经最终业主私钥签名的重定向连接块（`TO1D` blob） |
| **TO2（Transfer Ownership 2）** | 现场设备 $\leftrightarrow$ 最终业主平台（Owner） | **双向零信任互验**：业主通过设备实体证明令牌（EAT, RFC 9711）校验设备真身；设备顺着 OV 哈希签名链从出厂根公钥一路验到当前业主公钥，确认对方是合法买主 | 在加密隧道内自动下发生产业务身份（如 MQTT mTLS 客户端证书）、Wi-Fi/专网配置与基线固件，正式接管 |

---

## 4. 协议集成账本与真实失效边界

### 4.1 与受限物联网长连接协议（MQTT / CoAP）的衔接范式
FIDO2 / FDO 解决的是**入网认领与会话握手瞬间的非对称身份鉴别**，绝对不能在传感器每毫秒发一条 MQTT 温湿度报文时都跑一遍完整的挑战-响应非对称签名！标准生产架构采用**“非对称硬件认证 + 短寿命绑定会话令牌”**两级流水线：

1. 网关或支持硬件 ECC 的节点以 FIDO 凭证（或 FDO TO2 下发的硬件绑定客户端密钥）完成握手验签；
2. 认证服务签发短有效期（如 $15\text{–}60\text{ 分钟}$）的 **CBOR Web Token（CWT, RFC 8392）**[6] 或紧凑 JWT，并在令牌 `cnf` 声明中绑定当前底层 TLS/DTLS 连接证书指纹或证明密钥（Proof-of-Possession，防止令牌被嗅探截获后在另一台机器上重放）；
3. 节点凭该轻量令牌承载高频 MQTT `PUBLISH` 或 CoAP/OSCORE 业务流，令牌到期前在后台静默用 SE 刷签续期。

### 4.2 四条工程失效边界与避坑指南
1. **8/16 位超低功耗裸机节点的协议栈门槛**：完整 WebAuthn 依赖 `clientDataJSON` UTF-8 字符串规范化拼接与 HTTPS，FDO 虽全面采用二进制 CBOR/COSE 编码，但仍需跑多阶段非对称椭圆曲线验签与网络套接字（通常需要数百 KB Flash 与数十 KB RAM，适合 ESP32-S3 / STM32H5 / Cortex-A 级设备）。对于仅有 $16\text{ KB}$ Flash 的极简 Zigbee / Sub-GHz 传感器，不应强塞 FIDO 栈，而应在边缘网关终结 FDO/WebAuthn，末端无线链路采用基于 CBOR 的超轻量密钥协商 **IETF EDHOC（RFC 9528）**[7]。
2. **出厂直接证明（Direct Attestation）的供应链连坐与隐私泄露风险**：硬件认证器出厂烧录的批次证明私钥（Batch Attestation Key，为防单台被追踪，通常每 $10\text{ 万}$ 颗同批次芯片共享同一把证明证书）一旦在代工厂产线泄露，整批 $10\text{ 万}$ 颗芯片的硬件真伪证明将必须被集体吊销！同时，对外公开应用若强制索取 Direct Attestation，会直接向第三方暴露用户家里买的是哪个厂商哪一批次的传感器型号——仅企业内网资产准入应强制开启企业级/直接证明，公网消费级业务应采用匿名或隐私增强证明模式。
3. **克隆计数器在多副本灾备服务端下的误报陷阱**：如果企业部署了主备双活 RP 认证节点，且两节点间的 `signCount` 数据库采用最终一致性异步复制，设备先连主节点将计数器更到 `105`，下一秒切到尚未同步的备节点（仍记着 `104`）更到 `106`，随后主库同步覆盖或乱序，就会误触发 `signCount <= lastCount` 的防克隆熔断把合法设备踢下线！**铁律**：校验与更新 `signCount` 的存储层必须保证针对单 `credentialId` 的强一致性原子比较并交换（CAS）。
4. **物理防拆缺失导致恢复出厂洗白**：在 FDO 部署中，如果设备未启用安全启动（Secure Boot）锁定会合信任锚与 GUID，攻击者捡到野外设备后通过暴露的 SWD/UART 调试口重刷空白固件即可抹去原业主绑定。FDO 初始信任根必须烧入芯片一次性可编程熔丝（OTP / eFuse）并彻底熔断量产调试接口。

## 参考文献

[1] W3C, "Web Authentication: An API for Accessing Public Key Credentials Level 2," W3C Recommendation, Apr. 2021.
[2] FIDO Alliance, "Client to Authenticator Protocol (CTAP) Proposed Standard v2.1," FIDO Alliance Specification, Jun. 2021.
[3] FIDO Alliance, "FIDO Device Onboard (FDO) Specification v1.1," FIDO Alliance Proposed Standard, Apr. 2022.
[4] J. Schaad, "CBOR Object Signing and Encryption (COSE): Structures and Process," IETF RFC 9052 (and RFC 9053 Algorithms), Aug. 2022.
[5] Microchip Technology Inc., "ATECC608B CryptoAuthentication Device Summary Datasheet," DS40002237B, 2021.
[6] M. Jones, E. Wahlstroem, S. Erdtman, and H. Tschofenig, "CBOR Web Token (CWT)," IETF RFC 8392, May 2018.
[7] G. Selander, J. Preuß Mattsson, and F. Palombini, "Ephemeral Diffie-Hellman Over COSE (EDHOC)," IETF RFC 9528, Mar. 2024.
[8] D. Grassi, M. Garcia, and N. Lefkovitz, "Digital Identity Guidelines: Authentication and Lifecycle Management," NIST Special Publication (SP) 800-63B, Jun. 2017.
