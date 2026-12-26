---
schema_version: '1.0'
id: qers-mqtt-post-quantum-cryptography
title: MQTT、HTTP 与 HTTPS 在后量子密码下的 QERS 韧性评估
layer: 6
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - post-quantum-crypto-iot
  - mqtt5-deep-dive
  - compliance-framework-nist-etsi
tags:
  - Post-Quantum Cryptography
  - MQTT
  - HTTP
  - IIoT
  - Security Metrics
target_paper:
  title: "Quantum Encryption Resilience Score (QERS) for MQTT, HTTP, and HTTPS under Post-Quantum Cryptography in Computer, IoT, and IIoT Systems"
  authors:
    - Jonatan Rassekhnia
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2601.13423v1
---
# MQTT、HTTP 与 HTTPS 在后量子密码下的 QERS 韧性评估

服役寿命长达 10–15 年的工业传感器与边缘网关正面临“现在截获密文、待容错量子计算机成熟后离线破解（Harvest Now, Decrypt Later）”的长期威胁。然而，将传统 ECDHE / ECDSA 替换为 NIST 标准后量子密码（如 FIPS 203 ML-KEM 密钥封装与 FIPS 204 ML-DSA 数字签名）时，公钥、密文与证书链体积会膨胀十倍至数十倍。在只有几百 KB SRAM 的微控制器与弱无线链路上，单纯比较算法安全比特数毫无工程指导意义——如果一次后量子 TLS 握手就引发无线分片丢包、耗尽连接池或榨干电池，系统可用性会先于密码安全性崩溃。

Jonatan Rassekhnia 在 `arXiv:2601.13423` 中提出了**量子加密韧性评分（Quantum Encryption Resilience Score, QERS）**多准则决策框架，并在真实嵌入式硬件（ESP32-C6 微控制器与 Raspberry Pi CM4 工业计算模块）上对 MQTT（含 TLS/PQC 承载）、HTTP 与 HTTPS 进行了端到端实测对比，定量回答“哪种物联网应用层传输模式最能承受后量子迁移开销”。

## 一、传统单维密码评测在 IoT 现场的失灵

在桌面或云端服务器上，ML-KEM-768（公钥 $1184\text{ B}$、密文 $1088\text{ B}$）与 ML-DSA-65（公钥 $1952\text{ B}$、签名 $3309\text{ B}$）的数论变换（NTT）仅需几十微秒，多传几 KB 握手字节在千兆光纤上几乎无法察觉。但在边缘与工业物联网（IIoT）现场，协议架构差异会将这几 KB 的密码膨胀急剧放大：

1. **短连接重复握手税 vs 长连接会话摊销**：HTTP/HTTPS 若采用短连接或频繁重建连接，每次上报几十字节的温湿度遥测都要重新走一遍数 KB 的 PQC 证书链校验与密钥封装；而 MQTT 基于单一持久化 TCP/TLS 会话复用（Keep-Alive），一次 PQC 握手开销可摊销到成千上万条后续轻量 `PUBLISH` 报文中。
2. **弱无线信号（低 RSSI）下的分片级联丢包**：当单个 TLS `ServerHello + Certificate + CertificateVerify` 飞行帧从经典 ECC 的约 $1.2\text{ KB}$ 膨胀至后量子链路的 $8\text{--}15\text{ KB}$ 时，跨越 $1500\text{ B}$ 以太网/Wi-Fi MTU 所需的 TCP 分段数从 $1$ 个激增至 $6\text{--}10$ 个。在车间电磁干扰导致单包丢包率为 $p$ 的弱网下，完整收齐 $m$ 个握手分段的无重传成功率 $(1 - p)^m$ 随 $m$ 指数下跌，进而拖长 CPU 忙等与射频开启能耗。

```
┌────────────────────────────┐      1 次 PQC-TLS 握手 (~9-12 KB)      ┌────────────────────┐
│ ESP32-C6 / CM4 传感客户端  │ ═════════════════════════════════════► │  边缘 Broker / 网关 │
│                            │ ── MQTT PUBLISH (2B头 + 载荷, 复用会话)► │  (对称 AES-GCM 加密)│
│  [对比 HTTPS 短连接/轮询]   │ ── 每次事务面临连接维护或重复 PQC 握手 ─► │  HTTP/HTTPS 服务端  │
└────────────────────────────┘                                        └────────────────────┘
```

## 二、QERS 三级定量评分模型拆解

为避免“只看握手延迟忽略安全强度”或“只看安全级别忽略 MCU 内存溢出”，论文构建了从快速基线到硬件细粒度融合的三级 QERS 公式（均将异构物理指标线性或极值归一化到统一无量纲区间，基准满分为 $\text{MS}$，典型取 $\text{MS} = 100$）。

### 1. 基础评分（$\text{QERS}_{\text{basic}}$）：网络传输层快速筛查
仅提取端到端握手与传输延迟 $L_{\text{norm}}$、协议与密码字节开销 $O_{\text{norm}}$ 以及弱网丢包率 $P_{\text{loss, norm}}$ 三项归一化惩罚因子：

$$\text{QERS}_{\text{basic}} = \text{MS} - \left(\alpha L_{\text{norm}} + \beta O_{\text{norm}} + \gamma P_{\text{loss, norm}}\right)$$

其中 $\alpha, \beta, \gamma > 0$ 为满足场景偏好的权重系数。开销惩罚越低，韧性得分越接近 $\text{MS}$。

### 2. 硬件调优评分（$\text{QERS}_{\text{tuned}}$）：嵌入端侧算存能与信道质量
针对电池供电或硬实时 IIoT 节点，进一步纳入 CPU 利用率 $C$、单次事务能耗 $E$、后量子密钥/密文体积压力 $K$ 作为惩罚项，并引入无线接收信号强度指示 $R$（归一化信道裕度）作为环境补偿项：

$$\text{QERS}_{\text{tuned}} = \text{MS} - \left(\alpha L + \beta O + \gamma P_{\text{loss}} + \delta C + \zeta E + \eta K - \epsilon R\right)$$

通过调整权重向量 $(\alpha, \beta, \gamma, \delta, \zeta, \eta, \epsilon)$，工程师可针对“纽扣电池远程抄表（放大能耗权重 $\zeta$ 与字节权重 $\beta$）”与“产线市电 PLC 网关（放大延迟权重 $\alpha$）”输出定制化排序。

### 3. 性能-安全融合评分（$\text{QERS}_{\text{fusion}}$）：双向解耦聚合
将全部观测指标显式拆分为**系统性能代价子分 $P_{\text{cost}}$**（值越大代表时延、内存、能耗负担越重）与**密码安全强度子分 $S_{\text{sec}}$**（综合 NIST 安全等级 L1/L3/L5、前向保密性与抗量子攻击裕度，值越大越安全）：

$$P_{\text{cost}} = \sum_{i} w_i C_i, \qquad S_{\text{sec}} = \sum_{j} u_j B_j$$

$$\text{QERS}_{\text{fusion}} = \alpha_{\text{perf}}\left(\text{MS} - P_{\text{cost}}\right) + \beta_{\text{sec}} S_{\text{sec}}$$

这一拆分看清了明文 HTTP 的假象：无加密 HTTP 虽然在 $P_{\text{cost}}$ 上开销极低（$\text{MS} - P_{\text{cost}}$ 很高），但其抗量子安全子分 $S_{\text{sec}} = 0$，在安全权重 $\beta_{\text{sec}}$ 占主导的工业合规场景下综合 $\text{QERS}_{\text{fusion}}$ 立即垫底。

## 三、手算算例：PQC 握手膨胀在 MQTT 长连接与 HTTPS 轮询下的账本对比

用一组可复核的具体协议字节与时间数字，还原为什么论文实测中 MQTT 在后量子约束下显著优于 HTTPS 周期性请求：

设网关边缘链路采用混合后量子套件 `X25519MLKEM768` + 两级 `ML-DSA-65` 证书链，单次完整 TLS 1.3 PQC 握手双向上下行总交互字节约为 $B_{\text{hs}} = 11{,}200\text{ B}$；会话建立后，对称数据面采用 `AES-256-GCM`（每条记录附加约 $29\text{ B}$ TLS 记录头与认证标签）。终端每分钟上报 $1$ 次 $32\text{ B}$ 传感器状态，连续运行 $1\text{ 小时}$（共 $N = 60$ 次上报）：

1. **MQTT over PQC-TLS（持久会话复用）**：
   - 仅在第 $0$ 分钟执行 $1$ 次 PQC 握手：$11{,}200\text{ B}$；
   - 每次上报仅发 MQTT `PUBLISH`（QoS 0 最小报文约 $16\text{ B}$ 主题+固定头 $+$ $32\text{ B}$ 载荷 $= 48\text{ B}$），套上 TLS 记录与 TCP/IP 头（$40\text{ B}$）后单次约 $117\text{ B}$，$60$ 次共 $60 \times 117 = 7{,}020\text{ B}$（外加少量心跳包约 $1{,}000\text{ B}$）；
   - **1 小时总流量 $\approx 19.2\text{ KB}$**，平均每次遥测分摊的 PQC 成本仅 **$320\text{ B}$**。
2. **HTTPS over PQC-TLS（无会话票据缓存的短连接轮询）**：
   - 若因微控制器 TLS 会话缓存受限或网关负载均衡超时导致每次上报均触发完整 PQC 握手，$60$ 次握手仅密码学协商就消耗 $60 \times 11{,}200 = 672{,}000\text{ B}$；
   - 加上 HTTP 头部（每次请求+响应约 $350\text{ B}$），**1 小时总流量高达 $\approx 696\text{ KB}$**——是 MQTT 模式的 **$36$ 倍以上**！

假设两者处于相同的安全强度等级 $S_{\text{sec}} = 85$，设定 $\text{MS} = 100$、$\alpha_{\text{perf}} = 0.5, \beta_{\text{sec}} = 0.5$：MQTT 凭借低摊销将归一化性能代价压在 $P_{\text{cost, MQTT}} = 18$，得 $\text{QERS}_{\text{fusion}} = 0.5(100 - 18) + 0.5(85) = \mathbf{83.5}$；而频繁重建连接的 HTTPS 因带宽、时延与射频能耗代价飙升至 $P_{\text{cost, HTTPS}} = 74$，得分跌至 $0.5(100 - 74) + 0.5(85) = \mathbf{55.5}$。

## 四、原论文实证环境与核心结论

论文在两档典型嵌入式硬件平台上构建了受控测试床：

| 测试维度 | 硬件与协议配置 | 关键实证发现 |
| --- | --- | --- |
| **微控制器终端** | **ESP32-C6**（RISC-V $160\text{ MHz}$，$512\text{ KB}$ SRAM，支持 Wi-Fi 6 / 802.15.4） | PQC 握手阶段栈内存峰值与公钥验签耗时是首要瓶颈；一旦完成握手进入对称加密稳态，MQTT 数据帧 CPU 占用与经典 TLS 几乎无异 |
| **工业边缘模块** | **Raspberry Pi CM4**（四核 Cortex-A72，$1\text{--}8\text{ GB}$ RAM） | 具备充足内存运行 `liboqs` / OQS-OpenSSL 全套参数集（ML-KEM-512/768/1024），瓶颈从算力转向弱 RSSI 下的多包握手重传尾延迟 |
| **三协议横向排名** | MQTT（TLS/PQC）、HTTP（明文基线）、HTTPS（TLS/PQC） | 明文 HTTP 因零抗量子保护在安全融合分中淘汰；在安全协议内部，**MQTT 在全系列 PQC 参数集与弱信道条件下均取得最高 QERS 韧性分** |

## 五、方法局限与工程适用边界

在直接引用 QERS 分数指导产线选型前，需看清以下三点边界：

1. **主观权重敏感性**：$\text{QERS}_{\text{basic/tuned/fusion}}$ 本质上是线性加权多属性效用函数，权重 $(\alpha, \beta, \dots)$ 与各物理量的归一化上下界（Min-Max 锚点）直接决定最终分值排序。跨团队复用时必须公开原始毫秒数、千字节数与毫焦耳能耗，不能只报一个聚合后的单数字 QERS。
2. **TLS 会话恢复（PSK / 0-RTT Ticket）的影响**：若 HTTPS 客户端开启了 HTTP/2 长连接复用或 TLS 1.3 PSK 会话票据恢复（避开每次重跑 ML-DSA 证书链与完整 KEM），其与 MQTT 的长期开销差距会大幅收窄；反之，若 MQTT 客户端处于高丢包移动环境频繁断线重连且未配会话恢复，也会退化进“PQC 握手风暴”。
3. **极受限非 TCP 链路的缺位**：本论文测试聚焦于基于 TCP 的 MQTT 与 HTTP/HTTPS（Wi-Fi / 以太网级 MTU）。对于无法承载 TCP 和 $10\text{ KB}$ 级 X.509 PQC 证书链的 Sub-GHz LoRaWAN 或 802.15.4 网络，仍需转向基于预共享密钥（PSK + ASCON）或轻量压缩证书（CBOR C509 + EDHOC 后量子扩展）路线。

## 参考文献

[1] J. Rassekhnia, "Quantum Encryption Resilience Score (QERS) for MQTT, HTTP, and HTTPS under Post-Quantum Cryptography in Computer, IoT, and IIoT Systems," arXiv:2601.13423v1, 2026.
[2] NIST, "FIPS 203: Module-Lattice-Based Key-Encapsulation Mechanism Standard (ML-KEM)," National Institute of Standards and Technology, Aug. 2024.
[3] NIST, "FIPS 204: Module-Lattice-Based Digital Signature Standard (ML-DSA)," National Institute of Standards and Technology, Aug. 2024.
[4] OASIS Standard, "MQTT Version 5.0," OASIS Open, Mar. 2019.
[5] D. Stebila, S. Fluhrer, and S. Gueron, "Hybrid Key Exchange in TLS 1.3," IETF draft-ietf-tls-hybrid-design, 2024.
