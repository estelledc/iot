---
schema_version: '1.0'
id: ble-security-pairing-bonding
title: BLE安全机制：配对/绑定/加密详解
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - ble-gatt-profile-custom-service
tags:
  - BLE
  - 配对
  - 绑定
  - LE Secure Connections
  - SMP
  - RPA
  - AES-CCM
---
# BLE安全机制：配对/绑定/加密详解

## 1. BLE 安全管理器（SMP）的三阶段职责切分

在智能门锁、胰岛素泵、车载蓝牙数字钥匙与工业 PLC 调试口中，无线链路同时面临三种物理威胁：**被动全信道嗅探**（如 Ubertooth / 宽带 SDR 同时录制全部 40 个 BLE 信道）、**主动中间人劫持**（MITM，如双网卡中继同时欺骗手机与外设）以及**基于固定 MAC 地址的行踪长期追踪**。

BLE 通过运行在固定 L2CAP 通道 **CID `0x0006`** 上的**安全管理器协议（SMP, Security Manager Protocol）**结合链路层硬件密码引擎，把防护拆成三个严格区分的动作（Bluetooth Core Spec v5.4, Vol 3, Part H）[1]：

1. **配对（Pairing）**：通信双方协商输入输出（IO）能力，执行临时认证与密钥交换，派生出当前会话加密密钥（BLE 4.0/4.1 传统配对生成短期密钥 `STK`；BLE 4.2+ **LE Secure Connections** 直接通过椭圆曲线 ECDH 生成长期密钥 `LTK`）。
2. **链路层加密（Link-Layer Encryption）**：控制器以配对所得会话密钥启动硬件 **AES-128-CCM**，对后续每一个链路层数据包附加 32-bit 消息完整性校验码（`MIC`）与 39-bit 单调递增包计数器防重放。
3. **绑定与隐私（Bonding & Privacy）**：双方在加密链路上额外分发并持久化存储长期凭证——包括重连快速开加密用的 `LTK`、用于解析随机变化 MAC 地址的**身份解析密钥（`IRK`）**以及数据签名密钥（`CSRK`），使下次重连仅需一次 `LL_ENC_REQ` 握手即可恢复加密，无需再次打扰用户输码[1][2]。

---

## 2. 为什么 Legacy Pairing（BLE 4.0/4.1）的 6 位 PIN 码会被毫秒级秒破？

### 2.1 Legacy Pairing 的对称承诺机制（`c1` 与 `s1`）

在 BLE 4.0/4.1 传统配对（Legacy Pairing）中，因为早期芯片没有公钥密码硬件，双方不跑非对称密钥交换，而是把全部机密寄托在一个 128-bit 的**临时密钥 `TK`（Temporary Key）**上[1]：
- **Just Works 模式**：`TK` 固定全零（`0x00000000_00000000_00000000_00000000`），熵为 **$0\text{ bit}$**；
- **6 位十进制 Passkey Entry 模式**：用户在手机输入外设屏幕显示的 `000000`–`999999`，高位补零填入 `TK`（取值 `0x000000`–`0x0F423F`），总密钥空间仅 **$10^6 \approx 2^{19.93}$ 种可能**！

阶段 2 认证时，主设备（Initiator）和从设备（Responder）各自生成 128-bit 随机数 $M_{\text{rand}}$ 与 $S_{\text{rand}}$，调用基于两次 AES-128 异或加密的确认值函数 $c_1$ 交换承诺值，随后**直接在空中明文发送各自的随机数 $M_{\text{rand}}, S_{\text{rand}}$**：

$$
M_{\text{confirm}} = c_1\left(\text{TK},\ M_{\text{rand}},\ \text{preq},\ \text{pres},\ \text{iat},\ \text{ia},\ \text{rat},\ \text{ra}\right)
$$

校验通过后，双方直接用 $s_1$ 函数混合生成会话加密密钥 `STK`：

$$
\text{STK} = s_1(\text{TK},\ S_{\text{rand}},\ M_{\text{rand}}) = \text{AES-128}_{\text{TK}}\left(S_{\text{rand}[63:0]} \,\|\, M_{\text{rand}[63:0]}\right)
$$

### 2.2 被动嗅探离线暴力秒破手算

仔细审视上面 $M_{\text{confirm}}$ 的全部 8 个输入参数：
- `preq`（Pairing Request 7 B）、`pres`（Pairing Response 7 B）、主从地址与类型 `iat, ia, rat, ra` 全部在连接与阶段 1 明文广播；
- $M_{\text{confirm}}$ 与紧随其后的 $M_{\text{rand}}$ 也在阶段 2 明文广播！

这意味着被动坐在一旁抓包的攻击者（如 Mike Ryan 在 USENIX WOOT 2013 演示的 `crackle` 工具[3]），手握除 `TK` 以外的所有已知常数：
- 若为 **Just Works**，攻击者直接代入 $\text{TK} = 0$ 即可当场算出 `STK`；
- 若为 **6 位 PIN 码 Passkey Entry**，攻击者只需在本地循环遍历 $\text{TK} \in [0, 999999]$，每次做 2 次 AES-128 指令校验是否等于抓到的 $M_{\text{confirm}}$。现代笔记本单核启用 AES-NI 硬件指令每秒可执行 $> 5 \times 10^7$ 次 AES-128 加密，穷举全部 $10^6$ 个 Passkey 耗时仅：

$$
T_{\text{crack}} = \frac{2 \times 10^6\text{ AES ops}}{5 \times 10^7\text{ ops/s}} = \mathbf{0.04\text{ s}\ (40\text{ 毫秒})}
$$

一旦算出 `TK`，立刻代入 $s_1$ 解出 `STK`，进而解密阶段 3 所有密钥分发包，永久夺取绑定后的 `LTK` 与 `IRK`！**结论：Legacy Pairing 的 6 位 Passkey 在被动抓包面前几乎等同于明文裸奔，新产品固件必须彻底禁用 Legacy Pairing 回退（强制开启 `SC Only Mode`）**[1][2]。

---

## 3. LE Secure Connections（BLE 4.2+）FIPS P-256 ECDH 与逐轮密码学推演

LE Secure Connections（LE SC）引入了 **FIPS 186-4 NIST P-256（`secp256r1`）椭圆曲线迪菲-赫尔曼密钥交换（ECDH）**：保密性由 256-bit 椭圆曲线离散对数难题承担，6 位数字不再参与派生会话密钥，而纯粹用作检验公钥有没有被中间人掉包的带外认证探针[1]。

### 3.1 公钥交换与曲线合法性硬校验（防 CVE-2018-5383 非法曲线攻击）

主设备 $A$ 与从设备 $B$ 各自生成临时私钥 $sk_A, sk_B \in [1, n-1]$ 与曲线公钥点 $PK_A = (PK_{ax}, PK_{ay}) = sk_A \cdot G$、$PK_B = (PK_{bx}, PK_{by}) = sk_B \cdot G$，通过 `SMP Pairing Public Key (0x0C)`（$64\text{ B}$：$X\ 32\text{ B} + Y\ 32\text{ B}$）互换公钥，各自算出共享秘密 $X$ 坐标：

$$
\text{DHKey} = \text{x-coord}(sk_A \cdot PK_B) = \text{x-coord}(sk_B \cdot PK_A) \in \{0, 1\}^{256}
$$

> **安全实现硬门槛**：接收端在执行标量乘法前，**必须显式验证对端发来的 $(x, y)$ 严格满足 P-256 曲线方程 $y^2 \equiv x^3 - 3x + b \pmod p$**！否则攻击者可构造阶极小的低扭曲伪造点发起非法曲线攻击（Invalid Curve Attack, CVE-2018-5383），迫使 `DHKey` 坍缩而窃取共享秘密。

被动嗅探者即便抓下全过程空中包，因无法从 $PK_A, PK_B$ 反解 $sk_A, sk_B$，连 **Just Works 模式下的被动窃听也被彻底封死**。为继续防御**主动篡改公钥的中间人（MITM）**，LE SC 根据设备 IO 能力分流为两种逐轮验证协议：

### 3.2 Numeric Comparison（数字比对：双端均有屏幕 + 确认键）

1. **非对称先承诺防反射**：从设备 $B$ 生成 128-bit 随机数 $N_b$，先用 AES-CMAC 函数 $f_4$ 计算并发送承诺值，**此时主设备尚未发送 $N_a$**：

$$
C_b = f_4(PK_{bx},\ PK_{ax},\ N_b,\ \text{0x00}) = \text{AES-CMAC}_{N_b}\left(PK_{bx} \,\|\, PK_{ax} \,\|\, \text{0x00}\right)
$$

2. **随机数揭示与 6 位对账码生成**：主设备 $A$ 发送随机数 $N_a$，从设备 $B$ 随后发送 $N_b$；$A$ 验算 $C_b$ 一致后，双方各自用 $g_2$（AES-CMAC）算出并显示 6 位数字供用户肉眼核对：

$$
V = g_2(PK_{ax},\ PK_{bx},\ N_a,\ N_b) \bmod 10^6
$$

- **为什么主动中间人无法凑出相同 6 位码？** 若中间人 $M$ 截获并替换了双向公钥（$A \leftrightarrow M$ 用 $PK_M$，$M \leftrightarrow B$ 用 $PK_M$），$B$ 早已用 $C_b$ 锁死了 $N_b$，而 $M$ 必须在看到 $A$ 的 $N_a$ 之前先向 $A$ 发送自己的承诺 $C_M$（锁死 $N_{M1}$）。当 $N_a$ 发出后，两端屏幕数字全部确定且不可更改，$M$ 撞大运使两侧 6 位数字恰好相等的概率严格等于 **$10^{-6}$（百万分之一）**！

### 3.3 LE SC Passkey Entry（20 轮逐比特渐进披露：一端输入、一端显示）

当一端是键盘输入、另一端显示 6 位码 $r \in [0, 999999]$（写成 20 位二进制 $r = (r_{19} r_{18} \dots r_1 r_0)_2$）时，如果还像 Legacy 那样一轮把整个 $r$ 放进哈希，主动中间人故意失败一次拿到随机数后就能离线算出整个固定 PIN 码。LE SC 改为**严格串行循环 20 轮（$i = 0, 1, \dots, 19$），每轮只承诺 1 个比特 $r_i \in \{0, 1\}$，且每轮重新抽取全新的 128-bit 随机数 $N_{ai}, N_{bi}$**[1]：

```text
第 i 轮 (i = 0 .. 19, 验证 Passkey 第 i 比特 r_i ∈ {0, 1}):
  Initiator A (已知 r_i)                                  Responder B (已知 r_i)
       |  1. 抽新随机数 N_ai, 算 C_ai = f4(PKax,PKbx,N_ai, 0x80+r_i) |
       | ------------------------ C_ai ----------------------------> |
       |  2. B 抽新随机数 N_bi, 算 C_bi = f4(PKbx,PKax,N_bi, 0x80+r_i)|
       | <----------------------- C_bi ----------------------------- |
       | ------------------------ N_ai ----------------------------> | (B 验算 C_ai, 错则立刻中止配对!)
       | <----------------------- N_bi ----------------------------- | (A 验算 C_bi, 错则立刻中止配对!)
```

- **密码学收益**：
  1. 被动窃听者就算看懂了全部 20 轮揭晓的 $r_i$，手里没有 ECDH `DHKey`，依然**完全算不出 `LTK`**；
  2. 主动中间人猜错第 $i$ 比特的概率为 $50\%$，一旦猜错当场被踢断，**每次失败的主动攻击最多只能试探出 PIN 码的 1~2 个比特**，同时立即触发 SMP 规范强制要求的**重复失败指数退避惩罚计时器（Repeated Attempts Timer）**，封死在线暴力猜解。

20 轮全部通过后，双方调用 `f5(DHKey, N_a, N_b, A, B)` 一次性派生出 128-bit `MacKey` 与 128-bit **`LTK`**，再用 `f6(MacKey, ...)` 互换 `DHKey Check`（$E_a, E_b$）完成双向密钥确认，切入链路层 AES-128-CCM 加密（13 字节 Nonce = `39-bit packetCounter || 1-bit directionBit || 64-bit IV`）[1]。

---

## 4. 可解析私有地址（RPA）`ah(IRK, prand)` 手算与硬件解析时序

### 4.1 为什么设备 MAC 地址每 15 分钟变一次，已绑定手机仍能瞬间认出它？

如果智能手表或蓝牙钥匙广播固定的 48-bit Public MAC 地址，商场或路口的蓝牙探针就能跨天追踪佩戴者轨迹。BLE 隐私机制采用**可解析私有地址（RPA, Resolvable Private Address）**，每隔 `RPA_Timeout`（规范默认 $900\text{ s} = 15\text{ 分钟}$）重新生成一次 48-bit 空中 MAC 地址，结构拆为高 24 位随机数 `prand` 与低 24 位密码学标签 `hash`（Core Spec v5.4, Vol 6, Part B, §1.3.2.2）[1]：

```text
48-bit 可解析私有地址 (RPA):
+------------+--------------------------+------------------------------------+
| Bits 47:46 |        Bits 45:24        |             Bits 23:0              |
|   0b01     |   22-bit 随机比特流       |     hash = ah(IRK, prand) (24-bit) |
+------------+--------------------------+------------------------------------+
|<------------ prand (24-bit) --------->|<---------- hash (24-bit) --------->|
  (0b01 标识 RPA; 0b11 为静态随机地址; 0b00 为不可解析私有地址)
```

地址哈希函数 `ah(IRK, prand)` 将 3 字节 `prand` 高位补 13 个 `0x00` 拼成 16 字节块，用绑定阶段分发的 128-bit **`IRK`** 做一次单块 AES-128-ECB 加密，截取密文最低 24 比特：

$$
\text{hash} = \text{ah}(\text{IRK},\ \text{prand}) = \text{AES-128}_{\text{IRK}}\left(\underbrace{\text{0x00}\dots\text{0x00}}_{13\text{ B}} \,\|\, \text{prand}_{[23:0]}\right) \bmod 2^{24}
$$

### 4.2 具体字节生成与 $150\ \mu\text{s}$ 帧间硬件解析预算手算

1. **生成端手算推演**：
   - 设手表与手机绑定时分发的 `IRK` 为 16 字节密钥 $K_{\text{IRK}}$。
   - 15 分钟定时器到期，手表 RNG 抽出 22 位随机值，将最高两位强制置为 `0b01`（即最高字节位于 `0x40`–`0x7F` 区间），得到 $\text{prand} = \text{0x5A3F12}$（校验：`0x5A = 0b01011010`，最高两位确为 `01`）。
   - 构造 16 字节 AES 输入明文块：`00 00 00 00 00 00 00 00 00 00 00 00 00 5A 3F 12`。
   - 设经 $\text{AES-128}_{K_{\text{IRK}}}$ 加密输出的 16 字节密文末尾 3 字节为 `9C 4E 07`（即 $\text{hash} = \text{0x9C4E07}$）。
   - 拼接得到接下来 15 分钟在空中广播的新 MAC 地址：**`5A:3F:12:9C:4E:07`**。外部陌生探针没有 $K_{\text{IRK}}$，看到的只是每 15 分钟彻底换一张无关联的新面孔。

2. **接收端控制器 $T_{\text{IFS}} = 150\ \mu\text{s}$ 实时解析硬约束**：
   - 当手机扫到一帧源地址为 `5A:3F:12:9C:4E:07` 的定向或可连接广播包时，若要决定是否立刻回发 `CONNECT_IND` 或 `SCAN_REQ`，**必须在严格的 $T_{\text{IFS}} = 150\ \mu\text{s}$ 帧间空隙内判定该地址是不是自己的绑定外设**！
   - 若把数据包通过 HCI UART/USB 传给主 CPU 操作系统做软件遍历，仅总线延迟就达数毫秒，早已错过 $150\ \mu\text{s}$ 响应窗。因此 BLE 4.2+ 提出了**链路层隐私（LL Privacy 1.2）**：主机预先把已绑定的 $N_{\text{bond}}$ 把 `IRK` 写入蓝牙控制器的硬件**解析列表（Resolving List，常见芯片容量 $8\sim 32$ 槽位）**。
   - 控制器硬件 AES 引擎单次 128-bit 块加密仅耗时约 $0.8\ \mu\text{s}$；遍历比对全部 $16$ 个已绑定设备的 `ah(IRK_k, 0x5A3F12) == 0x9C4E07`，总硬件耗时仅：

$$
T_{\text{resolve}} = 16 \times 0.8\ \mu\text{s} = \mathbf{12.8\ \mu\text{s}} \ll T_{\text{IFS}} = 150\ \mu\text{s}
$$

完全赶得上在当前广播事件当拍直接发起毫秒级快速重连！

---

## 5. 失效边界与工程代价

1. **密钥熵降级攻击（KNOB / BLE Key Size Downgrade）**：SMP `Pairing Request / Response` 第 5 字节 `Maximum Encryption Key Size` 允许协商 $7\sim 16\text{ B}$（$56\sim 128\text{ bits}$）的密钥有效长度；若协商为 $7\text{ B}$，生成的 `LTK` 高 9 字节会被协议栈强制清零，退化到可被 GPU 集群离线爆破的 $56\text{-bit}$ 强度[4]！生产固件（如 Zephyr）必须显式配置最小加密密钥长度为 **16 字节**（默认 `BT_SMP_MIN_ENC_KEY_SIZE=16` 并开启 `CONFIG_BT_SMP_SC_ONLY=y`），收到 `< 16` 的协商请求直接返回 `0x06 Encryption Key Size` 拒绝配对。
2. **重连认证绕过漏洞（BLESA, BLE Spoofing Attack）**：部分外设把 GATT 特征权限错误地配置为普通 `BT_GATT_PERM_READ / WRITE`（Level 1 无加密即可访问），却误以为“只要首次配对绑过定，以后重连自然是安全的”[5]。实际上，主动攻击者可以伪装成已绑定外设的 MAC 向手机发起重连（或向未加密态外设直接发 ATT 读写），拒绝启动 `LL_ENC_REQ` 而直接明文读写未设加密门禁的特征值！**安全铁律：配对本身不保护任何 GATT 数据，只有把每一个敏感特征值和它对应的 `CCCD` 描述符显式标为 `PERM_READ_AUTHEN / PERM_WRITE_AUTHEN`（要求 Mode 1 Level 4 认证加密），ATT 服务器才会在未加密重连上强制拦截并返回 `Insufficient Encryption / Authentication`**。
3. **无屏幕无键盘（Headless IoT）设备的 Just Works 主动中间人盲区**：绝大多数传感器既无显示屏也无数字键盘（`IO Capability = NoInputNoOutput`），即使开启了 LE Secure Connections，也会自动回落到 **LE SC Just Works**（Mode 1 Level 2）——它虽能 100% 防被动抓包，但**对配对瞬间在场的主动 MITM 毫无抵抗力**。工程补救手段有二：一是在产品外壳贴印唯一高熵二维码（内含设备公钥哈希与 128-bit **OOB 带外随机秘密**），手机扫码经 OOB 模式完成 Level 4 认证配对；二是在配对建成 BLE 通道后，在应用层再跑一轮基于出厂预置设备证书（如 ATECC608 / TrustZone 硬件私钥）的 ECDSA 双向质询认证。
4. **跨传输层密钥派生风险（CTKD / BLURtooth, CVE-2020-15802）**：双模（BR/EDR + BLE）芯片若启用了 `CT2 / LinkKey` 跨传输派生标志，且未限制未认证链路覆盖已认证密钥，攻击者可通过安全性较弱的一侧配对去覆盖另一侧高权限绑定密钥；纯低功耗单模产品应关闭 BR/EDR 交叉派生标志位。

---

## 6. 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Vol. 3, Part H (Security Manager Specification: `c1`, `s1`, `f4`, `f5`, `f6`, `g2`, `ah`) & Vol. 6, Part B, Sec. 1.3.2.2 (RPA) & Part E (AES-CCM), Jan. 2023.
[2] J. Padgette et al., *Guide to Bluetooth Security*, NIST Special Publication 800-121 Revision 2, National Institute of Standards and Technology, May 2017.
[3] M. Ryan, "Bluetooth: With Low Energy Comes Low Security," in *Proc. 7th USENIX Workshop on Offensive Technologies (WOOT)*, Washington, D.C., Aug. 2013.
[4] D. Antonioli, N. O. Tippenhauer, and K. Rasmussen, "Key Negotiation Downgrade Attacks on Bluetooth and Bluetooth Low Energy," *ACM Transactions on Privacy and Security (TOPS)* / USENIX Security Extension, vol. 23, no. 3, pp. 1–28, 2020.
[5] J. Wu et al., "BLESA: Spoofing Attacks against Reconnections in Bluetooth Low Energy," in *Proc. 14th USENIX Workshop on Offensive Technologies (WOOT)*, Aug. 2020.
