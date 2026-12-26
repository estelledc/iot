---
schema_version: '1.0'
id: dtls-tls13-comparison
title: DTLS 与 TLS 1.3 在 IoT 协议安全中的对比
layer: 3
content_type: comparison
difficulty: intermediate
reading_time: 20
prerequisites:
  - iot-app-protocols
  - coap-lwm2m-constrained
tags:
  - DTLS
  - TLS
  - IoT安全
  - PSK
  - mbedTLS
  - CoAP
  - MQTT
  - 握手
---
# DTLS 与 TLS 1.3 在 IoT 协议安全中的对比

## 1. 工程痛点：为什么不能直接把 TLS 1.3 记录层套在 UDP 包上？

CoAP 与 LwM2M 选择 UDP 是为了免除 TCP 三次握手与连接态维护开销；但当工程师尝试给 UDP 加上传输层加密时，很快会发现**直接把标准 TLS 1.3（RFC 8446 [1]）的数据记录搬到 UDP 上，只要丢一个包就会整条会话作废**：

1. **隐式序列号失步导致 AEAD 解密雪崩**：TLS 1.3 为了节省字节，**在记录头里完全没有放序列号字段**！收发双方各自在内存里维护一个 $64\text{-bit}$ 隐式递增计数器 `seq_num` 来异或生成 AES-GCM / CCM 的 Nonce。在可靠有序的 TCP 上这毫无问题；但在 UDP 上，只要第 $5$ 号包在空中丢了或比第 $6$ 号包晚到 $1\text{ ms}$，接收端就会拿 `seq = 5` 的 Nonce 去解密第 $6$ 号包，AEAD 认证标签必定校验失败——而在 TLS 1.3 规范中，一条记录解密失败意味着遭遇篡改，必须立即发送 `bad_record_mac` 致命告警销毁整条连接！
2. **大握手证书无流式重传与伪造源 IP 反射放大**：X.509 证书链往往长达 $1.2\text{–}3.0\text{ KiB}$，在 TCP 下由内核自动切段并按字节重传；在 UDP 下若依赖 IP 层分片，丢一片则整包静默蒸发，且攻击者只需伪造受害者源 IP 发一个百字节 UDP `ClientHello`，就能诱导未做地址校验的服务端回发数千字节证书链，构成数十倍反射 DDoS 攻击。

**DTLS 1.3（RFC 9147 [2]）** 正是为了在不可靠、可乱序、且客户端 `IP:Port` 随蜂窝 NAT 频繁漂移的 UDP 数据报上，以最小头部字节重建与 TLS 1.3 完全等价的密码学安全性。

---

## 2. 记录层字节位图对比：TLS 1.3 vs DTLS 1.2 vs DTLS 1.3 Unified Header

### 2.1 TLS 1.3 固定 5 字节头 vs DTLS 1.3 变长 Unified Header

在旧版 DTLS 1.2（RFC 6347）中，为了显式携带 `Epoch`（$2\text{ B}$）与 `Sequence Number`（$6\text{ B}$），每包记录头臃肿到了固定的 **$13\text{ Bytes}$**。2022 年发布的 **DTLS 1.3（RFC 9147 §4）** 彻底砍掉了历史兼容版本号，设计出最低仅需 **$2\text{ Bytes}$** 的 **Unified Header**——在单 UDP 包单记录模式下，甚至比运行在 TCP 上的 TLS 1.3（$5\text{ B}$ 记录头）还要省 $3\text{ B}$！

```text
[A] TLS 1.3 TLSCiphertext 记录层 (RFC 8446 §5.2，运行于 TCP 之上，固定 5B 头)
+-------------------+-------------------------+-------------------+----------------------------+
| opaque_type = 23  | legacy_version = 0x0303 |   length (2B)     | AEAD(Plaintext + 1B Type   |
|     (1 Byte)      |        (2 Bytes)        | (最大 16384+256)  | + Padding) + 16B/8B Tag    |
+-------------------+-------------------------+-------------------+----------------------------+
  * 无显式序列号！完全依赖 TCP 严格按序不丢包来同步双端 64-bit 隐式计数器。

[B] DTLS 1.3 Unified Header 记录层 (RFC 9147 §4，运行于 UDP 之上，变长 2..13+ Bytes)
 0 1 2 3 4 5 6 7
+-+-+-+-+-+-+-+-+
|0|0|1|C|S|L|E E|   首字节 (1 Byte): 固定前缀 001 | C(含CID) | S(序号长) | L(含长度) | EE(Epoch低2位)
+-+-+-+-+-+-+-+-+
| Connection ID |   可选 (当 C=1): 长度由握手协商 (如 4~8 Bytes)，抗 NAT 重绑定免重握手！
+-+-+-+-+-+-+-+-+
|  Sequence No  |   必选: S=0 -> 8-bit (1 Byte); S=1 -> 16-bit (2 Bytes) [经 Record Number 掩码加密]
+-+-+-+-+-+-+-+-+
|    Length     |   可选 (当 L=1): 16-bit (2 Bytes); 当 L=0 时直接由外层 UDP 包长推算，省 2 Bytes！
+-+-+-+-+-+-+-+-+
|    AEAD Ciphertext (Plaintext + 1B Inner ContentType + Padding) + 16B (GCM) / 8B (CCM-8) Tag  |
+-----------------------------------------------------------------------------------------------+
```

Unified Header 首字节每一位的工程含义：
- **`C`（Connection ID present）**：置 `1` 时紧跟协商好的定长 CID。NB-IoT 或蜂窝水表休眠 $12$ 小时唤醒后，运营商 NAT 分配的外网 `IP:Port` 早已改变；服务端不看 UDP 四元组，直接凭这 $4\text{ B}$ CID 查出原 DTLS 会话密钥直接解密，**实现真 $0\text{ RTT}$ 免握手唤醒上报**（此前 DTLS 1.2 需额外打 RFC 9146 补丁 [3]）。
- **`S`（Sequence Number length）**：将完整的 $48\text{-bit}$ 序列号截断为最低 $8\text{ bits}$（`1 B`）或 $16\text{ bits}$（`2 B`）传输，并通过对密文采样做 AES/ChaCha 掩码加密（Record Number Encryption），防止中间网络监控者通过序号差值窥探设备发包频率与丢包率。
- **`L`（Length present）**：当一个 UDP 数据报只装一条 DTLS 记录时置 `L = 0`，直接用 UDP 载荷总长定位帧尾，白省 $2\text{ B}$。
- **`EE`（Epoch 低 2 位）**：标识密钥世代（`0` 无保护、`1` 0-RTT、`2` Handshake、`3` 初始应用数据及后续 `KeyUpdate` 轮转），允许密钥轮换过渡期内新旧两代密钥乱序并存而不解错包。

**极限受限链路开销对比**：在 IEEE 802.15.4 传感网上选用 `C=0, S=0, L=0`（$2\text{ B}$ Unified Header）配合 IoT 短标签密码套件 `TLS_AES_128_CCM_8_SHA256`（$8\text{ B}$ AEAD Tag + $1\text{ B}$ 内层类型），**DTLS 1.3 每包总密码学封装开销仅 $2 + 1 + 8 = \mathbf{11\text{ Bytes}}$**（对比旧版 DTLS 1.2 + GCM 的 $13 + 8\text{ (显式 Nonce)} + 16 = 37\text{ Bytes}$，每包立省 **$26\text{ Bytes}$**！）。

---

## 3. 核心安全状态机与不跳步手算算例

### 3.1 算例一：截断序列号还原与 64-bit 位图滑动防重放窗口推演

既然 UDP 允许乱序和被攻击者截获重放，DTLS 1.3 接收端每收到一个数据包必须走完**“解掩码还原完整 64-bit 序号 $\rightarrow$ 查滑动窗口拦截重放 $\rightarrow$ AEAD 验签解密 $\rightarrow$ 认证通过后推进窗口”**四步严格原子序列（RFC 9147 §4.2.2 & §4.5.1 [2]）。

设当前连接处于 `Epoch = 3`（应用数据态），首字节 `S = 0`（线上仅传 $8\text{-bit}$ 截断序号 $\tilde{s} \in [0, 255]$），接收端为当前 Epoch 维护两个状态变量：
- $W_{\text{top}}$：迄今**已通过 AEAD 认证**的最大完整 $48\text{-bit}$ 序列号；
- `bitmap`：一个 $64\text{-bit}$ 无符号整数（窗口宽度 $W = 64$，覆盖合法序号区间 $[W_{\text{top}} - 63,\ W_{\text{top}}]$；第 $k \in [0, 63]$ 个比特 `(bitmap >> k) & 1` 记录序列号 $W_{\text{top}} - k$ 是否已接收过）。

#### 逐步状态机手算走查

- **初始稳态**：前 $100$ 个包（`seq = 1..100`）已按序验签收妥。此时：
  $W_{\text{top}} = 100$，合法窗口为 $[37, 100]$，`bitmap = 0xFFFFFFFFFFFFFFFF`（64 位全 `1`）。

- **事件 1（丢包/乱序跳跃：先收到 `seq = 105` 的包，线上截断值 $\tilde{s} = 105 \bmod 256 = 105$）**：
  1. **序号最近邻重建**：在 $W_{\text{top}} = 100$ 的 $\pm 128$（$2^7$）邻域 $[0, 228]$ 内，低 8 位等于 $105$ 的唯一完整整数是 $\hat{s} = 105$。
  2. **窗口预检**：$\hat{s} = 105 > W_{\text{top}}$，落在窗口右侧（全新未来包），允许进入解密，但**此时严禁提前修改 $W_{\text{top}}$ 与 `bitmap`**！
     > **防 DoS 铁律**：如果在 AEAD 认证通过前就右移窗口，攻击者只需随手伪造一个 `seq = 50000` 的乱码包发过来，就会把 $W_{\text{top}}$ 推到 $50000$，导致真设备随后发来的 `seq = 106..49936` 全部因“落在窗口左侧太旧”被接收端直接丢弃，一包即可瘫痪连接！
  3. **构造 96-bit AEAD Nonce 并验签**：将 `epoch = 3`（高 16 位）与 `seq = 105`（低 48 位）拼成 $64\text{-bit}$ 整数，左侧补零至 $96\text{ bits}$ 后与握手派生的静态 `write_iv` 逐位异或：$\text{Nonce} = \text{write\_iv} \oplus (0^{32} \parallel \text{epoch}_{16} \parallel \hat{s}_{48})$，送入 AES-128-GCM 校验 $16\text{ B}$ Tag $\rightarrow$ **验证通过**！
  4. **原子推进窗口**：右移步长 $\Delta = 105 - 100 = 5$，执行 `bitmap = (bitmap << 5) | 1ULL`（二进制最低 6 位变为 `...100001`，对应 `105` 已收，`104, 103, 102, 101` 为 `0` 待收），更新 $W_{\text{top}} = 105$，窗口更新为 $[42, 105]$。

- **事件 2（迟到的乱序真包到达：$\hat{s} = 102$）**：
  计算距右边界偏移 $d = W_{\text{top}} - \hat{s} = 105 - 102 = 3 \in [0, 63]$；检查 `(bitmap >> 3) & 1 == 0`（确认未收过）$\rightarrow$ AEAD 解密通过 $\rightarrow$ 置位 `bitmap |= (1ULL << 3)`（最低 6 位变为 `...101001`），数据正常上交 CoAP 层！

- **事件 3（攻击者截获重放 $\hat{s} = 102$）**：
  偏移 $d = 3$，查位图 `(bitmap >> 3) & 1 == 1` $\rightarrow$ **连 AES 解密都不做，记录层 O(1) 位运算直接静默丢弃**。

- **事件 4（滞留过久的超窗旧包：$\hat{s} = 40$）**：
  偏移 $d = 105 - 40 = 65 \ge 64$（小于窗口左界 $42$）$\rightarrow$ 直接静默丢弃。

### 3.2 机制二：防反射放大的无状态 `HelloRetryRequest` + Cookie 握手与分片 ACK

```mermaid
sequenceDiagram
  participant C as "CoAP 受限终端 (UDP)"
  participant S as "DTLS 1.3 服务端 (无状态防 DDoS 开启)"
  C->>S: ClientHello_1 (KeyShare X25519, ~130 B)
  Note over S: 零会话内存分配！计算 Cookie = HMAC(K_srv, Client_IP||Port||Hash(CH1))
  S->>C: HelloRetryRequest (携带 Cookie 扩展, ~90 B < 来包长度，零放大！)
  C->>S: ClientHello_2 (回传原样 Cookie, 证明真实拥有该源 IP)
  Note over S: HMAC 校验通过，正式分配连接状态并发送分片证书链
  S->>C: ServerHello + EncryptedExtensions + Certificate(Frag 1..k) + CertVerify + Finished
  Note over C,S: 若 Frag 2 在弱网丢失，DTLS 1.3 客户端发 ACK 帧仅列出已收分片，服务端只重传 Frag 2！
  C->>S: Finished (+ 首条加密 CoAP 请求)
```

- **对比 DTLS 1.2 的两大质变**：① DTLS 1.2 借用专用的 `HelloVerifyRequest`，而 DTLS 1.3 直接统一进 TLS 1.3 标准的 `HelloRetryRequest` + `cookie` 扩展；② **最核心的弱网救星是显式 `ACK` 消息（RFC 9147 §7）**——在旧版 DTLS 1.2 中，服务端发出的 $1,500\text{ B}$ 证书飞行组如果在 6LoWPAN/NB-IoT 上被切成 $12$ 片，只要丢了第 $9$ 片，超时后必须把全部 $12$ 片整组重发；DTLS 1.3 引入了精确到握手消息字节区间（Fragment Offset/Length）的 `ACK` 记录，**丢哪一片只重传哪一片**。

### 3.3 算例三：Cortex-M4 受限 MCU 上 PSK vs X.509 ECDSA 证书的 RAM / 算力 / 流量账本

在一颗主频 $64\text{ MHz}$ 的 Cortex-M4 微控制器（$64\text{ KiB}$ SRAM，运行裁剪版 Mbed TLS 3.x）上，选择哪种认证套件直接决定系统能不能跑起来：

| 认证与密码套件方案 | 完整握手往返总流量 | 64 MHz M4 软算耗时 (无硬件 ECC) | 带硬件 CRYPTO/PKA 耗时 | Mbed TLS 峰值 RAM 占用 | 密钥运维边界 |
|--------------------|--------------------|---------------------------------|------------------------|------------------------|--------------|
| **PSK 对称预共享密钥** (`TLS_AES_128_CCM_8_SHA256`, PSK-only) | **$\approx 290\text{–}360\text{ B}$** (不分片！) | **$< 4\text{ ms}$** (纯哈希/AES) | **$< 1\text{ ms}$** | **$9\text{–}14\text{ KiB}$** | 极省资源，无前向保密（除非配 `(EC)DHE-PSK`）；**严禁全批次烧录同一把全局 PSK**，必须一机一钥注入安全区 |
| **Raw Public Key** (RFC 7250 [5], `ECDHE-ECDSA-P256`) | **$\approx 480\text{–}620\text{ B}$** (省去 X.509 链) | $220\text{–}420\text{ ms}$ (3~4 次标量乘) | $12\text{–}25\text{ ms}$ | **$18\text{–}26\text{ KiB}$** | 砍掉了沉重的 ASN.1 X.509 解析器与 CA 链开销；要求出厂在平台侧预登记设备公钥指纹 |
| **双向 X.509 证书 mTLS** (两级 `ECDSA-P256` 证书链) | **$\approx 1,800\text{–}2,800\text{ B}$** (窄带必分片) | **$380\text{–}750\text{ ms}$** (5~7 次标量乘) | $20\text{–}45\text{ ms}$ | **$30\text{–}48\text{ KiB}$** (注) | 支持大规模 CA 签发、自动轮换与 CRL/吊销，适合网关与富资源终端 |

> **注（缓冲区裁剪必做项）**：上表 $30\text{–}48\text{ KiB}$ RAM 的前提是通过 **RFC 8449 `record_size_limit` 扩展** [4] 将最大记录分片协商压至 $1,024\text{–}2,048\text{ B}$；若保留 TLS 默认 $16\text{ KiB}$ 双缓冲，仅收发 Buffer 就占 $32\text{ KiB}$，加上大数运算堆栈必定击穿 $64\text{ KiB}$ SRAM。

---

## 4. 选型边界与失效条件：TLS 1.3 vs DTLS 1.3 vs OSCORE/EDHOC

1. **MQTT / AMQP / HTTPS 长连接走 TCP $\rightarrow$ 必选 TLS 1.3**
   - 开启 PSK 会话票据恢复（Session Resumption）摊薄重连开销，但**对所有控制类写指令强制禁用 `0-RTT Early Data`**，杜绝攻击者重放抓包重复触发阀门开关。
2. **CoAP / LwM2M 走 UDP 且端到端直连云端 $\rightarrow$ 选 DTLS 1.3（强制开启 Connection ID）**
   - **关键失效坑**：蜂窝与家用路由器 UDP NAT 映射常在 $30\text{–}60\text{ s}$ 无包后悄悄销毁。若未开启 DTLS Connection ID，设备睡醒发包虽然源端口变了，服务端立刻因找不到四元组而丢包报错，逼迫设备每次唤醒都重跑高耗电的完整握手！开启 CID 后，一次握手即可跨数天休眠持续复用。
3. **跨 CoAP-HTTP 反向代理或多跳 6LoWPAN 极受限节点 $\rightarrow$ 放弃 DTLS，改用 OSCORE（RFC 8613 [6]）+ EDHOC（RFC 9528 [7]）**
   - **DTLS 的代理盲区**：DTLS 加密的是整个 UDP 载荷，边缘 CoAP 缓存代理或 CoAP-to-HTTP 转换网关如果不终结 DTLS 就完全看不见路由 Option，而一旦在网关终结 DTLS，网关内存里就暴露了全部明文。**OSCORE** 改为在 CoAP **应用层对象级**只加密敏感 Payload 与敏感 Option（保留代理转发必需的外层路由头），配合基于 CBOR 的极轻量密钥协商 **EDHOC**（完整 ECDH 握手仅约 **$100\text{–}220\text{ Bytes}$**，仅为 DTLS 证书握手的十分之一！），是目前 Class 1 级 802.15.4 / LoRaWAN 节点的最优安全演进路径。

---

## 参考文献

[1] E. Rescorla, "The Transport Layer Security (TLS) Protocol Version 1.3," IETF RFC 8446, Aug. 2018.

[2] E. Rescorla, H. Tschofenig, and N. Modadugu, "The Datagram Transport Layer Security (DTLS) Protocol Version 1.3," IETF RFC 9147, Apr. 2022.

[3] E. Rescorla, Ed., H. Tschofenig, Ed., T. Fossati, and A. Kraus, "Connection Identifier for DTLS 1.2," IETF RFC 9146, Mar. 2022.

[4] M. Thomson, "Record Size Limit Extension for TLS," IETF RFC 8449, Aug. 2018.

[5] P. Wouters, Ed., H. Tschofenig, Ed., J. Gilmore, S. Weiler, and T. Kivinen, "Using Raw Public Keys in Transport Layer Security (TLS) and Datagram Transport Layer Security (DTLS)," IETF RFC 7250, Jun. 2014.

[6] G. Selander, J. Mattsson, F. Palombini, and L. Seitz, "Object Security for Constrained RESTful Environments (OSCORE)," IETF RFC 8613, Jul. 2019.

[7] G. Selander, J. Preuß Mattsson, and F. Palombini, "Ephemeral Diffie-Hellman Over COSE (EDHOC)," IETF RFC 9528, Mar. 2024.
