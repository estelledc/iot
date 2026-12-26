---
schema_version: '1.0'
id: matter-commissioning-flow
title: Matter设备入网调试流程详解
layer: 2
content_type: tutorial
difficulty: intermediate
reading_time: 20
prerequisites:
  - matter-protocol-architecture
  - matter-device-types-clusters
tags:
  - Matter
  - Commissioning
  - PASE
  - CASE
  - DAC
  - Fabric
  - SPAKE2+
---
# Matter设备入网调试流程详解

## 1. 工程痛点：为什么无线配网是安全漏洞与客诉翻车的重灾区

一颗刚拆封的无线智能灯或门锁，既没有连上家里 Wi-Fi / Thread 网络，屏幕与键盘也一概没有，却必须在不可信的开放空中信道上完成三件性命攸关的事：**① 确认手机连上的是用户手里这台设备而非隔壁邻居家的同款设备；② 在防窃听、防字典穷举的前提下下发家庭网络密钥；③ 鉴别硬件不是刷了克隆固件的山寨假货，并为其签发长期公钥操作证书**。

传统 Wi-Fi SmartConfig（利用 UDP 广播包长编码 Wi-Fi 密码）或固定出厂 PIN 码配对存在两个致命软肋：一是空中报文特征一旦被被动抓包，几位数短配对码在显卡上不到 $0.1\text{ s}$ 即可被离线哈希撞库攻破；二是配网跨越多条异构链路（先走 BLE 下发凭证，断开 BLE 后切去 Wi-Fi / Thread 局域网找设备），中间任何一步超时都会把设备卡在“已连上路由器却没写入证书”的半残孤儿状态。

Matter 的 **Commissioning（入网调试）** 流程用 **SPAKE2+（RFC 9382）密码认证密钥交换 + 三级硬件设备真伪证书链（PAA/PAI/DAC）+ `ArmFailSafe` 事务回滚定时器** 彻底堵死了上述漏洞。

---

## 2. Commissioning 全流程端到端序列图

一个未配网新设备（Commissionee）由手机控制器（Commissioner）引导进入目标生态 Fabric 的完整协议交互跨越 **BLE 临时信道（PASE 会话）** 与 **IPv6 业务网络（CASE 会话）** 两个阶段：

```mermaid
sequenceDiagram
    autonumber
    participant User as 用户 / 二维码
    participant Comm as Commissioner<br/>(手机 App / 生态中枢)
    participant Dev as Commissionee<br/>(待入网 Matter 设备)
    participant Net as 家庭 IPv6 网络<br/>(Wi-Fi AP / Thread BR)

    User->>Comm: 扫描 QR Code (提取 12-bit Discriminator + 27-bit Passcode)
    Dev-->>Comm: BLE 广播 Service 0xFFF6 (含 Discriminator 与 VID/PID)
    Comm->>Dev: BLE GATT 连接 + BTP 传输握手 (C1 写 / C2 Indicate)
    rect rgb(235, 245, 255)
        Note over Comm,Dev: 阶段一：PASE 密码认证会话建立 (基于 RFC 9382 SPAKE2+)
        Comm->>Dev: PBKDFParamRequest (携带 Commissioner 随机数)
        Dev->>Comm: PBKDFParamResponse (返回设备 Salt 与迭代次数 c)
        Comm->>Dev: Pake1 (掩码临时公钥 X = x·G + w0·M)
        Dev->>Comm: Pake2 (掩码临时公钥 Y = y·G + w0·N + 校验值 cB)
        Comm->>Dev: Pake3 (校验值 cA) ──▶ 双方导出 AES-128-CCM 会话密钥
    end
    rect rgb(255, 246, 230)
        Note over Comm,Dev: 阶段二：原子事务保护、设备真伪鉴别与 NOC 操作证书注入 (走 PASE 加密)
        Comm->>Dev: GeneralCommissioning::ArmFailSafe(Expiry=60s..900s)
        Comm->>Dev: OperationalCredentials::CertificateChainRequest(DAC / PAI)
        Dev->>Comm: 返回设备证书 DAC 与厂商中间证书 PAI
        Comm->>Dev: AttestationRequest(32B AttestationNonce)
        Dev->>Comm: AttestationResponse(DAC 私钥签名认证声明 CD + Nonce)
        Note over Comm: 校验 PAA→PAI→DAC 链及 CSA DCL 合规账本
        Comm->>Dev: CSRRequest(32B CSRNonce)
        Dev->>Comm: CSRResponse(生成全新 P-256 操作密钥对并签发 NOCSR)
        Comm->>Dev: AddTrustedRootCertificate(RCAC) + AddNOC(NOC, ICAC, IPK, AdminNodeId)
    end
    rect rgb(235, 255, 240)
        Note over Comm,Net: 阶段三：网络配置切换、IPv6 发现与 CASE 证书会话收尾
        Comm->>Dev: NetworkCommissioning::AddOrUpdate[WiFi/Thread]Network + ConnectNetwork
        Dev->>Net: 关联 Wi-Fi AP 或经 MLE 附着 Thread Mesh，获取 IPv6 地址
        Dev-->>Net: 发布 DNS-SD / SRP 服务: <CompressedFabricId>-<NodeId>._matter._tcp
        Note over Comm,Dev: 断开 BLE，后续全部跑在局域网 IPv6 UDP:5540 上
        Comm->>Dev: CASE Sigma1 / Sigma2 / Sigma3 (双向验证 NOC，建立长期会话)
        Comm->>Dev: GeneralCommissioning::CommissioningComplete() (解除 Fail-Safe 锁定)
    end
```

### 2.1 Setup Payload（二维码）位宽拆解与 BLE BTP 握手

设备机身上的 `MT:...` Base38 二维码解码后是一个紧凑的 **88-bit 二进制头**（无可扩展 TLV 时）：
- `Version` (3 bit) + `Vendor ID` (16 bit) + `Product ID` (16 bit) + `Custom Flow` (2 bit) + `Discovery Capabilities` (8 bit 位图：Bit 1 表示开启 BLE，Bit 2 表示已在 IP 网内)；
- **`Discriminator`（12 bit，取值 `0..4095`）**：当装修现场电工一次拉闸给整屋 20 盏同款筒灯同时上电时，所有灯都会在 BLE UUID `0xFFF6` 的广播数据中打出各自的 12-bit 区分码，手机扫码后直接过滤出精确匹配的那一盏（碰撞概率仅 $1/4096$）；
- **`Setup Passcode`（27 bit，有效十进制范围 `00000001`–`99999998`）**：规范显式拉黑了 `00000000`、`11111111`…`99999999`、`12345678`、`87654321` 共 12 组弱口令。

建立 BLE GATT 连接后，由于 Matter 证书链报文（数百字节）远超基础 BLE ATT MTU（$23\text{ B}$），双方在写特征 `C1`（`18EE2EF5-263D-4559-959F-4F9C429F9D11`）与指示特征 `C2`（`...9D12`）上先完成 **BTP（Bluetooth Transport Protocol）** 握手，协商最大 ATT 分段尺寸（常见 $244\text{ B}$）与滑动接收窗口大小（如 $6$ 帧），为上层提供可靠的字节流管道。

---

## 3. SPAKE2+ (RFC 9382) 防离线字典穷举数学推导

**核心拷问**：27-bit 的配对码 `Passcode` 满打满算不到 $10^8 \approx 2^{26.6}$ 种可能。如果有人架设蓝牙嗅探器（Ubertooth / SDR）完整录下了手机与门锁之间的 PASE 握手全过程，为什么他拿回实验室用 8 张 RTX 4090 也算不出这串 8 位数字配对码？而且即便把门锁拆开读出 Flash 固件，也找不到明文配对码？

这完全归功于 **SPAKE2+（非对称增强型口令认证密钥交换，RFC 9382）** 在 NIST P-256 素数阶椭圆曲线群 $\mathbb{G}$（阶为大素数 $p \approx 2^{256}$，基点为 $G$）上的代数掩码构造。协议公开固定了两个“无后门常数点” $M, N \in \mathbb{G}$（由特定哈希种子生成，谁也不知道它们相对基点 $G$ 的离散对数 $\log_G M$ 与 $\log_G N$）。

### 3.1 产线预置阶段：设备端不存明文口令（非对称 Verifier）

出厂烧录时，产线工具为每台设备独立生成随机盐 `salt`（$16 \sim 32\text{ B}$）与迭代次数 $c \in [1000, 100000]$，对 27-bit 配对码 $pw$ 执行慢哈希扩展出 $80\text{ B}$ 伪随机字节并均分为两段（各 $40\text{ B}$ 以消除模偏差）：

$$(w_0' \parallel w_1') = \text{PBKDF2-HMAC-SHA256}(pw,\ \text{salt},\ c,\ 80\text{ B})$$

$$w_0 = w_0' \bmod p, \qquad w_1 = w_1' \bmod p, \qquad L = w_1 \cdot G$$

**关键安全隔离**：产线**只在设备 Flash 中烧入验证元组 $(\text{salt}, c, w_0, L)$**，立即销毁 $pw$ 与标量 $w_1$！攻击者即使通过 SWD 调试口偷出设备 Flash 里的 $L$，由于无法在 P-256 曲线上求离散对数反解 $w_1$，不能直接假冒手机（Prover）发起认证；若想针对这台设备逆向撞库找回 $pw$，每试一个候选口令都必须跑满 $c$ 轮（例如 $10{,}000$ 轮）PBKDF2，彻底封死预计算彩虹表。

### 3.2 空中握手阶段：盲化群元素交换与共享秘密抵消

1. **`Pake1`（手机端 Prover 发送）**：手机扫码拿到 $pw$，并在 `PBKDFParamResponse` 中获知该设备的 `salt` 与 $c$，现场算出 $(w_0, w_1)$。手机抽取高熵一次性随机私钥 $x \xleftarrow{\$} [0, p-1]$，用 $w_0 \cdot M$ 把真实临时公钥 $x \cdot G$ “盲化掩盖”后发出：

    $$X = x \cdot G + w_0 \cdot M$$

2. **`Pake2`（设备端 Verifier 发送）**：设备抽取一次性随机私钥 $y \xleftarrow{\$} [0, p-1]$，用 $w_0 \cdot N$ 盲化后得到 $Y$：

    $$Y = y \cdot G + w_0 \cdot N$$

3. **双方各自剥离掩码，计算两项共享椭圆曲线点 $(Z, V)$**：
    - **手机端（持有 $x, w_0, w_1$）** 收到 $Y$ 后减去 $w_0 \cdot N$ 还原出 $y \cdot G$，分别乘以 $x$ 和 $w_1$：

        $$Z = x \cdot (Y - w_0 \cdot N) = x y \cdot G, \qquad V = w_1 \cdot (Y - w_0 \cdot N) = w_1 y \cdot G$$

    - **设备端（仅持有 $y, w_0, L = w_1 \cdot G$，没有 $w_1$！）** 收到 $X$ 后减去 $w_0 \cdot M$ 还原出 $x \cdot G$，并直接用 $y$ 乘以预存公钥点 $L$：

        $$Z = y \cdot (X - w_0 \cdot M) = y x \cdot G = x y \cdot G, \qquad V = y \cdot L = y (w_1 \cdot G) = w_1 y \cdot G$$

4. **全转录哈希与双向确认**：双方将上下文标识、公开点及刚算出的共享点拼接为转录块 $TT = \text{Context} \parallel M \parallel N \parallel X \parallel Y \parallel Z \parallel V \parallel w_0$，经 SHA-256 与 HKDF 派生出双向确认码 $(c_A, c_B)$ 及 PASE 会话的 $128\text{-bit}$ `AES-CCM` 读写密钥。

### 3.3 安全性与在线爆破概率手算

- **为什么被动抓包绝对无法离线字典穷举？** 在素数阶循环群 $\mathbb{G}$ 中，因为 $x$ 在 $[0, p-1]$ 上均匀随机且仅用一次，对于任意猜测的候选口令 $\hat{w}_0$，总存在唯一对应的 $\hat{x} = (x + (\text{log}_G M)(w_0 - \hat{w}_0)) \bmod p$ 使得 $\hat{x}\cdot G + \hat{w}_0\cdot M$ 恰好等于抓包截获的 $X$！也就是说，空中传输的 $X$ 与 $Y$ 在信息论上与均匀随机群元素完全不可区分——只有拿到后续的确认 MAC $c_B$ 才能检验，而 $c_B$ 同时绑定了 $Z = xyG$（计算 Diffie-Hellman 难题保护），旁听者连 $1$ 次离线验算的抓手都没有。
- **主动在线试错速率上限核算**：攻击者唯一剩下的路是伪装成手机不断跟设备现场握手猜码，**每完整交互一次 PASE 只能排除 $1$ 个候选口令**。Matter 规范强制要求设备实施配网失败限速且每个配网窗口最多允许累计失败 $N_{\text{max}} = 20$ 次即强行关闭广播窗口。在 27-bit 有效口令池（约 $9.9999986 \times 10^7$ 个合法值）下，单个 15 分钟配网窗口内主动在线盲猜命中的概率上限仅为：

    $$P_{\text{brute}} = \frac{N_{\text{max}}}{|\mathcal{P}|} \approx \frac{20}{10^8} = \mathbf{2.0 \times 10^{-7}}$$

    想要靠在线穷举达到 $50\%$ 命中率，需要人类连续不断地手动按设备复位键重开窗口 **$250\text{ 万次}$**。

---

## 4. 设备真伪证书链（PAA → PAI → DAC）与 NOC 签发转换

PASE 只证明了“手机知道印在壳子上的配对码”，但还没证明“这颗芯片是经过 CSA 认证的正品硬件”。紧接着在 PASE 加密通道内执行两套截然不同的 PKI 操作：

1. **查户口（Device Attestation，硬件出厂只读身份）**：
    - 三级 X.509v3 椭圆曲线证书链：**`PAA`（Product Attestation Authority，CSA 或授权大厂根 CA，锚定在公开分布式合规账本 DCL 上）$\longrightarrow$ `PAI`（Product Attestation Intermediate，特定厂商/产品线中间 CA）$\longrightarrow$ `DAC`（Device Attestation Certificate，每颗芯片产线唯一烧录的设备叶证书，私钥锁在安全元件或 OTP/受保护闪存区）**。
    - 控制器发出 $32\text{ B}$ 随机挑战 `AttestationNonce`，设备用 `DAC` 私钥对（CSA 官方签发的认证声明 `Certification Declaration, CD` + `AttestationNonce`）做 ECDSA-SHA256 签名返回。控制器不仅核验签名链直达 DCL 信任根，还交叉比对 `DAC`、`PAI`、`CD` 与 `Basic Information` 中的 `VendorID` / `ProductID` 是否严丝合缝，有一处篡改即中止入网。
2. **发工牌（Operational Credentials，运行期 Fabric 身份）**：
    - 出厂 `DAC` 绝不用于日常开关灯通信（否则跨生态可通过固定 `DAC` 追踪同一台物理设备）。设备收到 `CSRRequest` 后，在片内实时生成**全新的 P-256 操作密钥对**并返回签名请求 `NOCSR`。
    - 控制器所属生态的本地或云端 Fabric CA 签发 **`NOC`（Node Operational Certificate，主体的 Matter 专用 OID 中编码了 64-bit `FabricId` 与分配给该设备的 64-bit `NodeId`）**，连同生态根证书 `RCAC` 和对称身份保护密钥 `IPK` 一并写入设备。

---

## 5. 双协议栈配网期的 MCU Flash 与 SRAM 峰值账本

许多初学者选型 Matter over Thread 芯片时，看到 802.15.4 协议栈只要几十 KB 内存就贸然选了 $512\text{ KB}$ Flash / $64\text{ KB}$ RAM 的老款芯片，结果连 SDK 都编不过去。原因正是 **Commissioning 阶段必须让 BLE GATT 协议栈、Thread/6LoWPAN 协议栈、Matter 核心栈与 mbedTLS/PSA 椭圆曲线密码库四套子系统在片上同时驻留**！

以主流 Cortex-M33 Matter over Thread SoC（如 nRF52840 / EFR32MG24 / ESP32-H2）实测固件剖面核算：

| 子系统模块 | 代码与常量 Flash 占用 | 静态 + 运行期峰值 SRAM 占用 | 峰值触发时刻说明 |
|------------|-----------------------|-----------------------------|------------------|
| BLE Controller + Host (GATT/BTP) | $115 \sim 145\text{ KiB}$ | $18 \sim 26\text{ KiB}$ | 仅配网或重开多管理员窗口时激活 |
| OpenThread (802.15.4 + 6LoWPAN + MLE/SRP) | $160 \sim 210\text{ KiB}$ | $28 \sim 38\text{ KiB}$ | `ConnectNetwork` 附着入网及日常运行 |
| Matter Core (IM + TLV + PASE/CASE + Clusters) | $240 \sim 310\text{ KiB}$ | $45 \sim 65\text{ KiB}$ | Fabric 表、会话池与订阅缓冲区 |
| 密码学库 (mbedTLS / PSA P-256 + X.509 + AES) | $65 \sim 95\text{ KiB}$ | **$16 \sim 24\text{ KiB}$（瞬态堆峰值）** | 校验 PAA→PAI→DAC 链与生成 NOCSR 时 |
| RTOS 内核、驱动、Bootloader 与 NVS 管理 | $60 \sim 85\text{ KiB}$ | $20 \sim 28\text{ KiB}$ | 线程栈与中断上下文 |
| **单镜像合计（不含双分区 OTA 备份槽）** | **$640 \sim 845\text{ KiB}$** | **$127 \sim 181\text{ KiB}$** | **`ConnectNetwork` 切换瞬间双射频并发最高** |

**硬件选型铁律**：若要支持安全双备份槽（A/B Bank）OTA 固件升级，无外挂 SPI Flash 的单芯片方案需要 **$\ge 1.5 \sim 2.0\text{ MB}$ Flash**（或 $1\text{ MB}$ 片内 Flash + $1\text{ MB}$ 外置 QSPI Flash 存放待升级镜像）以及 **$\ge 256\text{ KB}$ SRAM**。

---

## 6. 失效边界与现场排障生死线

1. **`ConnectNetwork` 链路切换断层（“卡在 80% 找不到设备”）**：这是现场占比超过 $60\%$ 的配网失败点。设备收到 Thread Dataset 或 Wi-Fi 密码并入网后，**能不能被手机完成最后一步 CASE 握手，完全取决于手机与设备之间的 IPv6 路由及 DNS-SD（`_matter._tcp`）双向可见性**。若家里没有在线的 Thread Border Router、或者手机连在开启了访客隔离的 `5 GHz` Wi-Fi 而设备连在另一个二层隔离的 `2.4 GHz` IoT VLAN，CASE `Sigma1` 永远发不过去。
2. **`ArmFailSafe` 超时回滚误伤慢速信道扫描**：`ArmFailSafe` 默认常设为 $60\text{ s}$。若设备在全信道（802.15.4 Ch 11–26 或 Wi-Fi 双频 30+ 信道）弱信号环境下重试关联耗光了这 $60\text{ s}$，控制器还没来得及发 `CommissioningComplete`，设备侧 Fail-Safe 定时器一到就会**自动原子清空刚才写入的 `RCAC`、`NOC` 和网络密码**，瞬间退回出厂未配网态。控制器端在调用耗时的 `ScanNetworks` / `ConnectNetwork` 前必须主动续期（Re-arm）`ArmFailSafe`。
3. **系统时钟失步导致 NOC 有效期校验失败**：X.509 `NOC` 证书带有 `NotBefore` 与 `NotAfter` 时间戳。刚上电无 RTC 电池的灯具不知道当前世界时（UTC），Matter 允许其依靠“固件编译时间 / 证书已知最新签发时间（Last Known Good Time）”做宽松下界校验；但若产线编译脚本把 `Last Known Good Time` 误写成了未来年份，或控制器系统时间错乱，CASE `Sigma2` 证书校验将直接报 `CERT_EXPIRED`。

---

## 参考文献

[1] Connectivity Standards Alliance (CSA), *Matter Core Specification Version 1.3*, Section 3.9 (PASE & SPAKE2+), Section 4.14 (CASE Sigma Protocol), Chapter 5 (Commissioning) & Chapter 6 (Device Attestation), May 2024.  
[2] W. Ladd, *SPAKE2+, an Augmented Password-Authenticated Key Exchange (PAKE) Protocol*, IETF RFC 9382, Sept. 2023.  
[3] Connectivity Standards Alliance (CSA), *Distributed Compliance Ledger (DCL) & Matter Device Attestation Policy*, Technical Specification, 2023–2024.  
[4] Nordic Semiconductor, *Memory Footprint Optimization in Matter over Thread Applications (nRF Connect SDK Documentation)*, Technical Guide, 2024.
