---
schema_version: '1.0'
id: lorawan-security-keys-join
title: LoRaWAN安全密钥体系与入网流程
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - lpwan-comparison
  - low-power-wide-area-network-survey
tags:
  - LoRaWAN
  - OTAA
  - ABP
  - AES-128
  - AppKey
  - Join Server
  - 安全元件
---
# LoRaWAN安全密钥体系与入网流程

在互联网与 Wi-Fi/4G 设备上，传输安全默认交给 TLS 1.3 或 DTLS：客户端与服务器先交互数千字节的 X.509 公钥证书链、完成椭圆曲线 ECDHE 密钥交换，每条记录再附带 16 字节 GCM 认证标签。但如果把一次 $3.5\text{ KB}$ 的标准 DTLS 握手搬到 LoRaWAN `SF12 / 125 kHz`（最大应用净荷仅 $51\text{ B}$、物理比特率 $293\text{ bps}$、欧洲 `EU868` 占空比限制 $1\%$）上，光是建链握手就要拆成 70 多帧往返传输，耗掉整整 **2.5 小时的墙钟等待时间**与极可观的电池电量，中间只要撞丢一帧就得重头再来。

为了在**“单帧载荷低至 11～51 字节、整帧认证开销不超过 4 字节、且终端 Cortex-M0+ 单片机只需内置一个正向 `AES-128 Encrypt` 硬件核（无需实现 AES 解密电路与非对称公钥大数库）”**的苛刻硬件预算下实现电信级防伪造、防重放与网络/应用双层数据隔离，LoRaWAN 专门基于对称分组密码 **AES-128（NIST FIPS 197）** 构造了一套精巧的 **CTR 流式载荷加密 + CMAC 消息完整性校验（NIST SP 800-38B）+ 空中激活（OTAA）免传密钥派生体系**。只有把每一个 16 字节密码块的拼接字节与计数器约束抠透，才能避开现场高频发生的“ABP 掉电密钥流重用裸奔”与“固件明文根密钥被 SWD 批量拖库”等致命安全事故。

---

## 1. 根密钥与会话密钥层级：从 LoRaWAN 1.0.4 单根到 1.1 双根演进

LoRaWAN 安全架构的第一设计原则是**网络运营商（Network Server, NS）与业务拥有者（Application Server, AS）分权制衡**：哪怕提供公共网关与 NS 的第三方平台被黑客彻底拖库，攻击者也只能看到谁在什么时候发了多少字节，而无法解密传感器测得的工业配方、水气读数或 GPS 坐标。

### 1.1 LoRaWAN 1.0.4 vs LoRaWAN 1.1 密钥派生树对照

- **LoRaWAN 1.0.4（当前现网最广泛部署的精简稳定基线，TS001-1.0.4）**：每台设备出厂烧录唯一一把 128 位永久根密钥 **`AppKey`**（配合全球唯一 64 位设备标识 `DevEUI` 与入网服务器标识 `JoinEUI`）。每次执行 OTAA 入网握手后，从 `AppKey` 派生出两把互不相关的 128 位动态会话密钥：
  1. **`NwkSKey`（网络会话密钥，设备 + NS 持有）**：负责计算与校验整帧 4 字节 `MIC`，并对 `FPort = 0` 中的纯 MAC 控制命令加密；
  2. **`AppSKey`（应用会话密钥，设备 + AS 持有）**：负责对 `FPort 1..223` 中的业务载荷 `FRMPayload` 做端到端加密。
- **1.0.x 架构的两个隐患与 LoRaWAN 1.1 的双根密钥加固**：
  在 1.0.x 中，第一，放在帧头 `FHDR.FOpts`（最多 15 字节）里捎带的 MAC 命令竟然是**明文未加密**传输的（仅受整帧 `MIC` 防篡改保护，窃听者能看清信道与 ADR 调度细节）；第二，在跨运营商漫游或外包 JS 时，单一 `AppKey` 既生网络密钥又生应用密钥，若归属地 NS 接触根材料则威胁 `AppSKey` 隔离，且下行帧计数器共用引发漫游转发状态纠缠。
  为此 **LoRaWAN 1.1** 将出厂根密钥一分为二：**`NwkKey`（专职网络根密钥）** 与 **`AppKey`（专职应用根密钥）**。`AppKey` 专用于派生 `AppSKey`；`NwkKey` 则细分派生出三把网络侧会话密钥——**`FNwkSIntKey`**（转发网关侧上行 MIC）、**`SNwkSIntKey`**（服务侧下行 MIC 与上行高半部 MIC）以及 **`NwkSEncKey`**（**将 `FOpts` 捎带的 MAC 命令也全部纳入 AES-128 加密**！），并把上下行帧计数器拆分为 `NFCntDown`（网络 MAC 专用）与 `AFCntDown`（应用层专用）。

```text
[LoRaWAN 1.0.4 单根派生树]                         [LoRaWAN 1.1 双根漫游隔离派生树]
   AppKey (128-bit, 设备 + JS)                    NwkKey (128-bit)            AppKey (128-bit)
       ├──► NwkSKey (设备 + NS: 验MIC + FPort0)       ├──► FNwkSIntKey (转发NS)    └──► AppSKey (设备 + AS)
       └──► AppSKey (设备 + AS: 业务端到端机密)       ├──► SNwkSIntKey (服务NS)
                                                      └──► NwkSEncKey  (加密 FOpts + FPort0 MAC 命令!)
```

---

## 2. OTAA 空中激活字节解剖：为什么 `JoinAccept` 在服务端要反过来用“AES 解密”？

空中激活（Over-The-Air Activation, OTAA）让设备在空口不传输任何一比特密钥本身的前提下，与云端 Join Server（JS）协商出全新的 `DevAddr` 与会话密钥，并将双端帧计数器安全清零。

### 2.1 `JoinRequest`（固定 23 字节明文）与 `DevNonce` 单调递增铁律

```text
OTAA 上行 JoinRequest PHYPayload (固定 23 Bytes，不加密，防篡改靠末尾 4B MIC)：
+------------+-------------------+-------------------+-------------------+-------------------+
| MHDR (1 B) | JoinEUI (8 Bytes) | DevEUI (8 Bytes)  | DevNonce (2 Bytes)| MIC (4 Bytes)     |
|   0x00     | IEEE EUI-64 小端序| IEEE EUI-64 小端序| 16-bit 单调递增!  | AES-CMAC(AppKey)  |
+------------+-------------------+-------------------+-------------------+-------------------+

OTAA 下行 JoinAccept PHYPayload (17 Bytes，或携带可选 CFList 信道表时为 33 Bytes)：
+------------+-------------------------------------------------------------------------------+
| MHDR (1 B) | AES128_Decrypt(AppKey/NwkKey,  JoinNonce(3B) | NetID(3B) | DevAddr(4B) |      |
|   0x20     |                DLSettings(1B) | RxDelay(1B) | [CFList(16B)] | MIC(4B) )       |
+------------+-------------------------------------------------------------------------------+
```

这里有两处极具工程智慧的硬核细节（*TS001-1.0.4* Section 6.2）：
1. **从“随机 `DevNonce`”到“非易失单调递增 `DevNonce`”的生死补丁（防生日悖论锁死）**：
   在早年的 LoRaWAN 1.0.0～1.0.2 中，规范曾把 2 字节（16 位，共 $65{,}536$ 个可能值）`DevNonce` 定义为“真随机数”，并要求 JS 记录该设备历史用过的所有 `DevNonce` 以防攻击者录下 `JoinRequest` 重放。结果大规模商用立刻撞上了**生日悖论（Birthday Paradox）**：从 $65{,}536$ 个数里随机抽样，仅需入网约 $\sqrt{\frac{\pi}{2} \times 65536} \approx \mathbf{320\text{ 次}}$，撞上历史旧随机数的概率就已经超过 $50\%$！导致信号边缘频繁重入网的表计被 JS 误判为重放攻击而永久失联。
   因此 **LoRaWAN 1.0.4（及 1.1）彻底废除了随机 `DevNonce`，强制规定 `DevNonce` 从 `0` 开始每发一次 `JoinRequest` 严格加 `1` 并实时存入终端非易失存储器（NVM）**；JS 只需保存该设备上次成功入网的最后一个整数 `DevNonce_last`，凡是收到 $\text{DevNonce} \le \text{DevNonce\_last}$ 一律拒绝——既把存储空间从一张哈希表砍成了 **2 个字节**，又彻底保证在满 $65{,}536$ 次入网前 **零碰撞拒收**！
2. **`JoinAccept` 的“服务端反用 `AES_Decrypt`、终端正用 `AES_Encrypt`”硬件省硅技巧**：
   仔细看上图 `JoinAccept` 的外框：JS 在云端给 `JoinAccept`（16 字节或 32 字节整块，含内层 `MIC`）加密时，调用的竟然是 **`AES128_Decrypt(AppKey, plaintext)`（AES 逆变换）**！为什么？因为这样一来，资源极度受限的终端芯片收到密文后，直接调用其硬件射频核或 ROM 里现成的**正向 `AES128_Encrypt(AppKey, ciphertext)`** 就能还原出明文 `JoinAccept`！而后续数据帧的 CTR 流密码和 CMAC 签名同样**只用到正向 `AES128_Encrypt`**——整台物联网终端终生不需要实现一门 AES 逆S盒（Inverse S-Box）与逆列混淆解密电路，直接省掉近一半密码模块硅片面积或数 KB Flash 代码！

### 2.2 会话密钥派生精确 16 字节输入块公式（LoRaWAN 1.0.4）

终端解开 `JoinAccept` 并验过 4 字节 `MIC` 后，终端与云端 JS 各自独立把 3 字节 `JoinNonce`（旧称 `AppNonce`）、3 字节 `NetID` 与刚才的 2 字节 `DevNonce` 按小端序拼入 16 字节分组（末尾补 7 个 `0x00` 字节对齐），经单次 AES-128 正向加密一步生成两把会话密钥：

$$\text{NwkSKey} = \text{AES128\_Encrypt}\Big(\text{AppKey},\; \texttt{0x01} \,\|\, \text{JoinNonce}_{(3\text{B})} \,\|\, \text{NetID}_{(3\text{B})} \,\|\, \text{DevNonce}_{(2\text{B})} \,\|\, \texttt{0x00}^{7}\Big)$$

$$\text{AppSKey} = \text{AES128\_Encrypt}\Big(\text{AppKey},\; \texttt{0x02} \,\|\, \text{JoinNonce}_{(3\text{B})} \,\|\, \text{NetID}_{(3\text{B})} \,\|\, \text{DevNonce}_{(2\text{B})} \,\|\, \texttt{0x00}^{7}\Big)$$

两个输入分组仅首字节相差 $1\text{ bit}$（`0x01` vs `0x02`），依靠 AES 严格的雪崩效应保证由 `NwkSKey` 反推 `AppSKey` 在计算上等价于暴力穷举 $2^{128}$ 密钥空间。

---

## 3. 日常数据帧零膨胀加密（AES-CTR）与 4 字节防篡改认证（AES-CMAC）不跳步推演

入网完成后，终端发送任意长度为 $L$ 字节的应用明文 $\mathbf{P}$（`FRMPayload`）时，为什么加密后的密文长度**一字节都不增加（零分组填充膨胀）**？因为 LoRaWAN 没有采用必须补齐 16 字节倍数的 AES-CBC，而是采用 **AES-128 CTR（计数器流密码模式）**，随后再套一层 **先加密后认证（Encrypt-then-MAC）** 的 4 字节截断 CMAC。

### 3.1 逐字节手算构造流密码块 $A_i$ 与认证块 $B_0$

设某设备已完成 OTAA 入网，获配 `DevAddr = 0x26011A3B`（小端序字节流：`3B 1A 01 26`），当前为第 $15$ 帧**上行**数据（方向标志 $\text{Dir} = \texttt{0x00}$；若是下行帧则 $\text{Dir} = \texttt{0x01}$），完整 32 位帧计数器 `FCntUp = 15`（小端序 4 字节：`0F 00 00 00`），应用端口 `FPort = 1`，待发送 10 字节温湿度传感器明文 $\mathbf{P} \in \{0,1\}^{80}$：

1. **第一步：生成密钥流块 $S_i = \text{AES128\_Encrypt}(K, A_i)$ 加密载荷**
   - 因 `FPort = 1`（非 0），选用密钥 $K = \text{AppSKey}$（若 `FPort = 0` 纯 MAC 命令则选 $K = \text{NwkSKey}$）；
   - 需要生成的 16 字节块数为 $k = \lceil L / 16 \rceil = \lceil 10 / 16 \rceil = \mathbf{1\text{ 块}}$（序号 $i = 1$）；
   - 构造精确的 16 字节计数器块 $A_1$：

$$A_i = \underbrace{\texttt{0x01}}_{1\text{B}} \,\|\, \underbrace{\texttt{0x00000000}}_{4\text{B}} \,\|\, \underbrace{\text{Dir}}_{1\text{B}} \,\|\, \underbrace{\text{DevAddr}}_{4\text{B (LE)}} \,\|\, \underbrace{\text{FCnt}}_{4\text{B (LE)}} \,\|\, \underbrace{\texttt{0x00}}_{1\text{B}} \,\|\, \underbrace{i}_{1\text{B}}$$

   - 代入本例具体十六进制字节：`A_1 = 01 00 00 00 00 | 00 | 3B 1A 01 26 | 0F 00 00 00 | 00 | 01`（严丝合缝共 $1+4+1+4+4+1+1 = \mathbf{16\text{ Bytes}}$！）；
   - 计算 $S_1 = \text{AES128\_Encrypt}(\text{AppSKey}, A_1)$，取 $S_1$ 的前 10 个字节与 10 字节传感器明文 $\mathbf{P}$ 逐字节异或（`XOR`），直接输出 **10 字节密文 $\mathbf{C} = \mathbf{P} \oplus S_1[0..9]$**！

2. **第二步：构造前导块 $B_0$ 计算整帧 4 字节 `MIC`**
   - 将 1 字节 `MHDR`、8 字节 `FHDR`（`DevAddr 4B | FCtrl 1B | FCnt_lo 2B`，假设无 `FOpts` 故为 7B）、1 字节 `FPort = 0x01` 与刚算出的 10 字节密文 $\mathbf{C}$ 拼成待签名消息体 $\text{msg} = \text{MHDR} \,\|\, \text{FHDR} \,\|\, \text{FPort} \,\|\, \mathbf{C}$，总长度 $\text{len}(\text{msg}) = 1 + 7 + 1 + 10 = \mathbf{19\text{ Bytes}}$（`0x13`）；
   - 构造精确的 16 字节 CCM* 风格认证头块 $B_0$：

$$B_0 = \underbrace{\texttt{0x49}}_{1\text{B}} \,\|\, \underbrace{\texttt{0x00000000}}_{4\text{B}} \,\|\, \underbrace{\text{Dir}}_{1\text{B}} \,\|\, \underbrace{\text{DevAddr}}_{4\text{B (LE)}} \,\|\, \underbrace{\text{FCnt}}_{4\text{B (LE)}} \,\|\, \underbrace{\texttt{0x00}}_{1\text{B}} \,\|\, \underbrace{\text{len}(\text{msg})}_{1\text{B}}$$

   - 代入本例字节：`B_0 = 49 00 00 00 00 | 00 | 3B 1A 01 26 | 0F 00 00 00 | 00 | 13`（同样精确 $16\text{ Bytes}$！注意其中的 `FCnt` 放的是完整 **32 位** `0F 00 00 00`，尽管空口 `FHDR` 里只发低 16 位 `0F 00`——这就是为什么高 16 位一旦不同步，MIC 校验就会 100% 失败！）；
   - 用 `NwkSKey` 对拼接串 $(B_0 \,\|\, \text{msg})$（共 $16 + 19 = 35\text{ B}$）执行标准 **AES-128 CMAC**，截取输出的最高前 4 个字节 `cmac[0..3]` 追加到报文末尾作为 `MIC` 发送上空口。

---

## 4. 真实失效边界与致命密码学误用事故剖析

1. **头号灾难：ABP 模式重启 `FCnt` 回零引发“两次一密（Two-Time Pad）”明文瞬间裸奔！**
   再看一眼上面加密块 $A_i$ 的组成公式：`0x01 | 0x00^4 | Dir | DevAddr | FCnt | 0x00 | i`！
   在 **ABP（Activation By Personalization，出厂写死静态 `DevAddr`、`AppSKey`、`NwkSKey` 终身不换）** 模式下，如果终端单片机看门狗复位或换电池断电重启，且固件没把 `FCnt` 存入 EEPROM，重启后 `FCnt` 重新从 `0, 1, 2...` 开始计数——**此时对于同一个 `FCnt = 15`，所有的输入字节（`AppSKey`、`Dir`、`DevAddr`、`FCnt = 15`）与重启前那次 `FCnt = 15` 100% 逐比特雷同，AES 输出的伪随机密钥流 $S_1$ 也必然 100% 相同**！
   攻击者在空口被动录下重启前后的两帧 `FCnt = 15` 密文 $\mathbf{C}_{\text{old}}$ 与 $\mathbf{C}_{\text{new}}$，根本不需要破解 AES-128，只需把两段密文直接按位异或：

$$\mathbf{C}_{\text{old}} \oplus \mathbf{C}_{\text{new}} = (\mathbf{P}_{\text{old}} \oplus S_1) \oplus (\mathbf{P}_{\text{new}} \oplus S_1) = \mathbf{P}_{\text{old}} \oplus \mathbf{P}_{\text{new}}$$

   密钥流 $S_1$ 当场彻底抵消！而物联网传感器报文格式高度固定（例如 JSON 键名、固定头部魔法字或已知心跳零值帧 $\mathbf{P}_{\text{old}}$），攻击者利用已知明文异或瞬间就能还原出整条未知密钥流 $S_1$，进而直接解出新帧全部明文（Avoine et al., FC 2019）！**生产红线：严禁在量产产品中使用无非易失计数器的 ABP，100% 默认采用 OTAA**。

2. **恶意/失陷第三方 NS 的“比特翻转盲改攻击（CTR Bit-Flipping）”**：
   前面提到，NS 持有 `NwkSKey` 却没有 `AppSKey`。这保证了 NS **看不见**业务明文；但请注意：**整帧唯一的完整性校验码 `MIC` 是由 `NwkSKey` 算出来的**！如果企业租用了不可信的公共 NS，恶意 NS 虽然解不开 AES-CTR 密文 $\mathbf{C}$，但由于流密码具有逐比特线性延展性（Malleability），恶意 NS 可以故意把密文第 3 字节的最低位翻转（$C'[2] = C[2] \oplus \texttt{0x01}$，使 AS 解密出来的明文开关状态从 `0` 精确变成 `1`！），然后再用自己手里的 `NwkSKey` **合法重算一个全新的正确 `MIC`** 交给下游 AS！如果应用层高安全控制指令（如远程合闸、改计费单价）跨越了第三方公共 NS，**必须在 `FRMPayload` 应用层内部再附带 2～4 字节由 `AppSKey`（或独立业务密钥）计算的端到端应用层 MAC**。

3. **MCU 片内 Flash 硬编码 `AppKey` 被物理拆解拖库 vs 硬件安全元件（Secure Element）**：
   部署在荒郊野外的农业传感器或共享单车锁随时可能被竞争对手拧回家。若把 `AppKey` 明文存放在未开启读保护（RDP Level 2）的普通 MCU Flash 里，或更糟——为了产线省事给全批次 10,000 台设备烧了**同一把共享 `AppKey`**，攻击者只要花 10 分钟用逻辑分析仪或廉价 ST-Link/J-Link 从 1 台板子上读出固件，全网 10,000 台设备瞬间彻底沦陷！
   量产高安全方案应采用**硬件安全元件（Secure Element，如 Microchip `ATECC608B-TNGLORA` 或 ST `STSAFE-A110`，单颗批量 BOM 仅约 $0.35\sim 0.55\text{ 美元}$）** 或集成硬件 TrustZone/KMS 的无线 SoC（如 `STM32WL55`）：根密钥在芯片晶圆厂安全注入并永久锁死在防侧信道硬件槽内，产线工人连密钥明文都接触不到（只扫芯片表面二维码将 `JoinEUI + Claim PIN` 导入云端联盟 Join Server），入网派生与 CMAC 运算全部在安全芯片内部闭环完成，MCU 主内存永远接触不到根密钥半个字节。

## 参考文献

[1] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Chapter 4.3.3 (MAC Frame Payload Encryption & MIC) & Chapter 6.2 (Over-The-Air Activation), Oct. 2020.
[2] LoRa Alliance, *LoRaWAN 1.1 Specification*, Oct. 2017.
[3] NIST, *Recommendation for Block Cipher Modes of Operation: The CMAC Mode for Authentication*, NIST Special Publication 800-38B, May 2005.
[4] G. Avoine and L. Ferreira, "Rescuing LoRaWAN 1.0," in *Proc. 23rd International Conference on Financial Cryptography and Data Security (FC)*, Lecture Notes in Computer Science, vol. 11598, Feb. 2019, pp. 253–271.
[5] X. Yang, E. Karampatzakis, C. Doerr, and F. Kuipers, "Security Vulnerabilities in LoRaWAN," in *Proc. IEEE/ACM Third International Conference on Internet-of-Things Design and Implementation (IoTDI)*, Orlando, FL, USA, Apr. 2018, pp. 129–140.
[6] E. Aras, G. S. Ramachandran, P. Lawrence, and D. Hughes, "Exploring the Security Vulnerabilities of LoRa," in *Proc. 3rd IEEE International Conference on Cybernetics (CYBCONF)*, June 2017, pp. 1–6.
