# Layer 6：安全与隐私（Security & Privacy）

安全与隐私层横切物联网全栈，解决的核心工程矛盾是：**当设备直接暴露在无人值守的物理现场、MCU 仅有几十 KB SRAM 与微瓦/毫瓦级功耗预算、且服役周期长达 10–20 年时，如何建立不可伪造的硬件信任根、抵御空口与协议层劫持、保障固件供应链可信更新，并在数据不出域的前提下防止敏感信息与边缘模型被反演窃取？**

---

## 一、明确三类威胁模型与受限资源账本

设计或评审任何物联网安全机制，第一步不是堆砌密码算法名词，而是明确**攻击者拥有哪一级物理与网络能力**，并算清防御机制在目标硬件上的真实开销：

1. **Dolev-Yao 网络信道攻击者（无物理接触）**：
   - **攻击能力**：完全控制无线空口或局域/广域网链路，可任意窃听、丢弃、重放、篡改、注入报文或发动资源耗尽（DoS/连接 ID 耗尽），但无法突破密码学困难问题。
   - **资源约束与协议选型**：传统 Web 级 TLS 1.3 + X.509 证书链握手往往消耗数 KB 流量与数十 KB 堆内存；在 IEEE 802.15.4（物理帧上限 $127\text{ B}$）或 LoRa/NB-IoT 窄带链路上，必须转向 **NIST SP 800-232 (ASCON-128, $320\text{-bit}$ 海绵状态)** 轻量认证加密，或采用 **IETF EDHOC (RFC 9528, 三条消息总长约 $100\text{ B}$ 级) + OSCORE (RFC 8613)** / **DTLS 1.3 (RFC 9147)**；面对“先截获存储、待量子计算机成熟后解密（Harvest Now, Decrypt Later）”威胁の長周期基础设施，还需核算 **ML-KEM (FIPS 203) / ML-DSA (FIPS 204)** 公钥与签名膨胀带来的分片重传代价。
2. **物理邻近与侧信道/故障注入攻击者（拥有设备实体接触权）**：
   - **攻击能力**：传统云安全假设“服务器锁在机房里”，而智能电表、车联网终端与工业网关就挂在攻击者触手可及的墙上。攻击者可拆焊 SPI Flash 直读固件、接驳 UART/SWD 调试口、用采样电阻与近场电磁探头采集 AES/ECC 运算功耗轨迹执行**相关功耗分析（CPA）**，甚至通过电压毛刺（Voltage Glitching）跳过安全启动验签分支。
   - **硬件防御锚点**：明文写在普通 Flash 里的根密钥等于裸奔。必须依托 **SRAM PUF（硅工艺上电失配指纹 + BCH 模糊提取器现场恢复密钥，断电零驻留）**、不可篡改 **Boot ROM 安全启动链 + eFuse 单调防回滚计数器**、**ARM TrustZone-M / OP-TEE / RISC-V Keystone 硬件内存隔离**以及常量时间与布尔掩码密码实现。
3. **诚实但好奇（Honest-but-Curious）与拜占庭协同攻击者（数据与 AI 层）**：
   - **攻击能力**：云平台或联邦聚合服务器按协议执行计算，但试图从上传的智能电表高频曲线推断住户作息，或通过**深度梯度反演（DLG）**从联邦学习梯度中像素级还原终端私有数据；恶意参与方还可能注入后门投毒样本、发送物理世界对抗微扰（激光/超声/对抗贴纸）欺骗边缘 AI，乃至驱使自主 AI 智能体批量扫描利用遗留固件漏洞。
   - **隐私与鲁棒机制**：必须在通信开销、模型效用与安全性之间定量权衡**本地/中心差分隐私 $(\epsilon,\delta)\text{-DP}$**、**成对掩码安全聚合（SecAgg）**、**RLWE 同态加密**与**随机平滑认证鲁棒半径**。

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ L7 行业应用合规与业务安全：车联网 IEEE 1609.2 假名验签 · 工控 Modbus/OPC UA  │
├──────────────────────────────────────────────────────────────────────────────┤
│ L5 数据隐私与 AI 攻防：差分隐私 (ε,δ)-DP · 联邦安全聚合 · 同态/MPC · 对抗防御│
├──────────────────────────────────────────────────────────────────────────────┤
│ L3/L4 协议认证、入侵检测与固件闭环：EDHOC/DTLS 1.3 · PQC 迁移 · 边缘 IDS/OTA │
├──────────────────────────────────────────────────────────────────────────────┤
│ L1/L2 硅基信任根与物理防护：SRAM PUF · Boot ROM 安全启动 · TrustZone · 抗 CPA│
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、本层全部 36 篇专题与论文分类导览

本层 36 篇内容按防御纵深与技术栈划分为四大核心板块（也可直接查阅自动生成的[全部目录 `catalog.md`](catalog.md)）：

### 板块一：硬件信任根、物理侧信道与固件供应链安全（9 篇）
解决**“攻击者拿到设备实物或劫持上游构建/更新通道时，如何守住从硅片上电到全生命周期补丁的完整信任链”**：

| 专题 / 论文 | 核心机制与定量算账重点 | 难度 |
| --- | --- | --- |
| [IoT安全系统性综述：威胁分类、攻击面与纵深防御](papers/iot-security-systematic-review.md) | Dolev-Yao 与物理攻击者分层建模、Mirai 僵尸网络感染动力学、跨层防御资源开销总账 | 🟢 入门 |
| [PUF物理不可克隆函数：IoT设备的"硅指纹"认证](papers/puf-device-authentication.md) | SRAM PUF 片内/片间汉明距离分布、Fuzzy Extractor 纠错码参数 $(n,k,t)$ 与辅助数据最小熵泄漏公式、Arbiter PUF 机器学习建模防御 | 🟠 深入 |
| [安全启动链与 Root of Trust](papers/secure-boot-root-of-trust.md) | Boot ROM $\to$ BL2 $\to$ 内核逐级哈希验签时延预算、Verified vs Measured Boot (TPM PCR 扩展)、eFuse 单调计数器防降级 | 🟡 进阶 |
| [TEE与边缘计算安全：硬件隔离的信任锚](papers/tee-edge-computing.md) | ARM TrustZone-M (SAU/IDAU `SG` 跳板周期) vs TrustZone-A (SMC/OP-TEE) vs SGX/TDX vs RISC-V Keystone 内存与 TCB 账本、RFC 9334 RATS 远程证明 | 🟠 深入 |
| [侧信道攻击与防护](papers/side-channel-attack-defense.md) | CMOS 翻转汉明重量功耗模型、CPA 皮尔逊相关系数攻击最小轨迹数 $N \propto 1/\rho^2$ 算例、Welch's $t$ 检验 TVLA ($\lvert t \rvert > 4.5$)、常量时间与布尔掩码 | 🟡 进阶 |
| [IoT固件安全分析：从提取到防护的全链路](papers/firmware-security.md) | SPI/UART 提取、香农信息熵 $H(X)$ 区分明文代码/压缩文件系统/加密镜像算例、QEMU 系统重托管（FirmAE）与精确 MMIO 模糊测试（Fuzzware） | 🟠 深入 |
| [OTA 安全更新机制](papers/ota-secure-update.md) | IETF RFC 9019 / RFC 9124 SUIT CBOR 清单、Uptane 双仓库妥协隔离、MCUboot A/B 双槽试启动 `confirm` 原子回滚状态机与窄带差分包时间账本 | 🟡 进阶 |
| [SBOM 软件物料清单在 IoT 中的实践](papers/sbom-software-supply-chain.md) | 构建期 SPDX / CycloneDX 生成、嵌入式静态链接符号剥离盲区、VEX 可达性裁剪消除 CVE 误报风暴与欧盟 CRA 合规映射 | 🟡 进阶 |
| [IoT 供应链安全：从芯片到云端的信任链](papers/supply-chain-security-iot.md) | 硬件木马与仿冒检测、SLSA L1–L4 与 in-toto 构建溯源验证、IEEE 802.1AR 出厂设备身份注入与 NIST SP 800-161 C-SCRM 治理 | 🟡 进阶 |

---

### 板块二：轻量密码、后量子迁移、零信任认证与行业协议安全（9 篇）
解决**“受限空口 MTU、硬实时控制周期与抗量子长期保密需求下，加密握手、零信任接入与协议二进制实现如何落地”**：

| 专题 / 论文 | 核心机制与定量算账重点 | 难度 |
| --- | --- | --- |
| [后量子密码学在 IoT 中的迁移](papers/post-quantum-crypto-iot.md) | Module-LWE 困难问题、NIST FIPS 203 (ML-KEM) / FIPS 204 (ML-DSA) / FIPS 205 (SLH-DSA) 与 SP 800-232 (ASCON) 字节与 Cortex-M4 周期账本、受限 MTU 分片重传死线 | 🟡 进阶 |
| [MQTT、HTTP 与 HTTPS 在后量子密码下的 QERS 韧性评估](papers/qers-mqtt-post-quantum-cryptography.md) | `arXiv:2601.13423`：Basic/Tuned/Fusion 三级 QERS 多准则韧性评分公式、ESP32-C6 与树莓派 CM4 实测 PQC 握手开销与 MQTT 长连接摊销优势 | 🟠 深入 |
| [面向 IoT 的 QUIC 协议二进制与系统集成安全分析](papers/quic-binary-security-iot.md) | `arXiv:2607.03149`：BSISA 二进制反编译与网络流联合分类框架，4 款开源 QUIC 栈 $\times$ 6 类攻击实证揭示“编译存在但运行静默”的 Retry/防放大防御盲区 | 🟠 深入 |
| [零信任架构与IoT：从"城堡护城河"到"永不信任"](papers/zero-trust-iot.md) | NIST SP 800-207 PEP/PDP 控制面、mTLS 1.3 vs DTLS 1.3 (RFC 9147) vs IETF EDHOC (RFC 9528) + OSCORE (RFC 8613) 握手字节与重认证电量算例 | 🟡 进阶 |
| [身份联邦 FIDO2/WebAuthn 在 IoT 中的应用](papers/fido2-webauthn-iot.md) | W3C WebAuthn 与 CTAP2.1 CBOR 断言签名结构、源绑定（`rpIdHash`）彻底免疫钓鱼原理，以及无屏设备 FIDO Device Onboard (FDO) 零接触入网 | 🟡 进阶 |
| [工控 ICS 协议安全：从 Modbus 到 OPC UA 的攻防实战](papers/ics-protocol-security.md) | Modbus TCP 7B MBAP 明文指令注入风险、DNP3-SA 挑战响应 HMAC 与 OPC UA SecurityPolicy 签名加密在 $\le 10\text{ ms}$ PLC 扫描周期内的时延预算 | 🟡 进阶 |
| [车联网 V2X 安全：高速移动场景下的信任挑战](papers/v2x-security.md) | IEEE 1609.2 ECDSA-P256 安全头字节开销、百车 $10\text{ Hz}$ BSM 并发每秒千次椭圆曲线验签算力墙、SCMS 蝴蝶密钥扩展假名防追踪与 CRL 分发瓶颈 | 🟡 进阶 |
| [区块链赋能IoT安全：去中心化信任基础设施](papers/blockchain-iot-security.md) | PBFT $\mathcal{O}(N^2)$ 共识消息复杂度、全节点存储膨胀 vs 轻节点 SPV Merkle 证明 $\mathcal{O}(\log_2 M)$ 字节账本，以及中心化 PKI + 透明日志的理性对比边界 | 🟡 进阶 |
| [IoT 合规框架：NIST 与 ETSI EN 303 645 详解](papers/compliance-framework-nist-etsi.md) | ETSI EN 303 645 V2.1.1 核心强制条款、NIST IR 8259A 设备六项基线能力与欧盟《网络韧性法案》(EU 2024/2847) 工程落地清单 | 🟡 进阶 |

---

### 板块三：边缘入侵检测（IDS）、流量异常分析、蜜罐与自动化攻防（10 篇）
解决**“海量异构终端在线运行期间，如何在极低误报率预算下实时捕获已知/未知网络攻击，并应对 AI 自主漏洞利用”**：

| 专题 / 论文 | 核心机制与定量算账重点 | 难度 |
| --- | --- | --- |
| [边缘入侵检测系统：在资源受限环境中守护网络安全](papers/intrusion-detection-edge.md) | 包级 DPI vs 流级统计特征 RAM 账本、基础率谬误手算（正常流量 $99.9\%$ 时 $1\%$ FPR 为何造成超 $90\%$ 误告警）与端-边协同分层过滤 | 🟡 进阶 |
| [网络流量异常检测与机器学习](papers/network-traffic-anomaly-ml.md) | NetFlow/IPFIX 时序滑窗特征工程、自编码器重构阈值与孤立森林路径异常分、概念漂移退化与 TLS/QUIC 加密流量元数据检测边界 | 🟡 进阶 |
| [轻量级 IIoT 入侵检测模型的跨域泛化失败](papers/cross-domain-iiot-intrusion-detection.md) | `arXiv:2607.00553`：剖析单数据集内 F1 $>99\%$ 的轻量 IDS 在跨网络拓扑/跨基准迁移时因背景捷径特征（TTL/端口/流长偏移）崩溃的机理与消融 | 🔴 前沿 |
| [GNN 与 KAN 用于 IoT 网络入侵检测特征提取](papers/gnn-kan-iot-intrusion-detection.md) | `arXiv:2607.02981`：通信主机-流图拓扑构建、GNN 邻域聚合叠加 Kolmogorov-Arnold Networks（可学习 B 样条激活）对复杂攻击边界的拟合与参数效率 | 🔴 前沿 |
| [IoT 入侵检测中的深度强化学习综述](papers/drl-intrusion-detection-iot.md) | `arXiv:2405.20038`：IDS 序贯决策 MDP 形式化、DQN/DDPG/PPO/MARL 在 WSN 与 IIoT 中的分类对比、非对称误报/漏报奖励设计及在线试错风险边界 | 🟠 深入 |
| [F-ACVAE：隐私保护 IoT 入侵检测的联邦自适应条件 VAE](papers/federated-acvae-iot-intrusion-detection.md) | `arXiv:2607.04698`：条件 VAE 变分下界 $\mathcal{L}_{\text{ELBO}}$ 推导、联邦 Non-IID 场景下本地少数类攻击样本自适应合成与隐私-检测率折中 | 🔴 前沿 |
| [生成式 AI 与联邦学习用于入侵检测系统综述](papers/generative-ai-federated-learning-ids.md) | `arXiv:2607.01305`：GAN/VAE/Diffusion/LLM 与联邦 IDS 融合分类学——既用生成模型缓解类别失衡，又防范生成式模型投毒与梯度反演 | 🔴 前沿 |
| [IoT 蜜罐与诱骗技术](papers/honeypot-deception-iot.md) | 低交互协议仿真（Cowrie / Conpot 工控状态机）vs 高交互固件蜜罐、攻击者时延/指纹识破蜜罐机理及跳板横向逃逸隔离沙箱 | 🟡 进阶 |
| [DevSecOps for IoT：安全左移的嵌入式实践](papers/devsecops-iot.md) | 交叉编译 ELF 加固标志（NX/Canary/PIE）静态门禁、QEMU + AFL++ 覆盖率引导模糊测试流水线与确定性可重现构建 | 🟡 进阶 |
| [VEXAIoT：AI Agent 自主 IoT 漏洞利用](papers/vexaiot-agentic-vulnerability-exploitation.md) | `arXiv:2607.09653`：漏洞侦察规划器 + 攻击执行算子双智能体闭环，IoTGoat/Metasploitable2 $260$ 次执行达 $95.0\%$ 成功率的实证、失败模式与隔离红线 | 🔴 前沿 |

---

### 板块四：数据隐私计算、联邦安全与边缘 AI / 语义通信安全（8 篇）
解决**“多方传感数据联合统计与边缘智能推理中，如何用严格的数学界保护个体隐私并抵御针对模型与语义层的攻击”**：

| 专题 / 论文 | 核心机制与定量算账重点 | 难度 |
| --- | --- | --- |
| [差分隐私在IoT中的应用：用数学保障数据隐私](papers/differential-privacy-iot.md) | $(\epsilon,\delta)\text{-DP}$ 严格定义、拉普拉斯与高斯噪声标准差 $\sigma = \frac{\Delta_2 f \sqrt{2\ln(1.25/\delta)}}{\epsilon}$、智能电表连续流式上报隐私预算耗尽与本地随机响应（LDP）样本量账本 | 🟡 进阶 |
| [联邦学习隐私保护：从梯度泄露到多重防御](papers/federated-learning-privacy.md) | DLG 梯度反演攻击优化目标、Bonawitz 成对掩码安全聚合（SecAgg）掉线恢复与 $\mathcal{O}(N^2)$ 通信复杂度算例、DP-SGD 裁剪加噪与 TEE 混合防护 | 🟠 深入 |
| [同态加密实用化进展：从理论突破到 IoT 落地](papers/homomorphic-encryption-practical.md) | RLWE 多项式环 $\mathbb{Z}_q[X]/(X^N+1)$（BFV/CKKS）、$N=4096$ 下单条传感明文膨胀至百 KB 级密文的带宽算例与乘法深度噪声预算边界 | 🟠 深入 |
| [安全多方计算 MPC 在 IoT 中的应用](papers/secure-multiparty-computation.md) | 有限域 $\mathbb{F}_p$ 上 Shamir $(t,n)$ 门限秘密共享拉格朗日插值手算、Beaver 乘法三元组在线 1 轮交互机制与广域网多轮 RTT 瓶颈 | 🟠 深入 |
| [边缘AI对抗攻击与防御：当智能模型遭遇恶意对手](papers/adversarial-attacks-edge-ai.md) | PGD $\ell_\infty$ 对抗扰动、物理传感器信号注入（激光/超声/贴纸）、模型萃取与随机平滑 $\ell_2$ 认证鲁棒半径公式及边缘推理开销 | 🔴 前沿 |
| [LLM 与 IoT 生态：安全挑战、应用与部署边界](papers/llm-iot-security-survey.md) | `arXiv:2505.17586`：LLM 赋能固件审计/威胁解析 vs 间接提示注入劫持物理执行器、幻觉越权风险及端-边-云分级部署算存边界 | 🔴 前沿 |
| [IoT 中 AI 驱动的安全服务供应方案](papers/secure-ai-service-provisioning-iot.md) | `arXiv:2606.30701`：多租户异构 IoT 服务动态编排中的不可信节点威胁、AI 驱动持续信任评估与最小权限服务供应协议及延迟开销 | 🔴 前沿 |
| [语义 IoT 中的无线通信安全再思考](papers/semantic-iot-wireless-security.md) | `arXiv:2210.04474`：比特误码率高却仍泄露语义的“语义窃听”盲区、语义对抗投毒、隐蔽通信 KL 散度界 $D_{\text{KL}}(P_0 \;\Vert\; P_1)\le 2\epsilon^2$ 与功率分配算例 | 🔴 前沿 |

---

## 三、推荐问题驱动阅读路线

1. **嵌入式硬件与固件安全工程师主线**：`安全启动链与 Root of Trust` → `PUF物理不可克隆函数` → `侧信道攻击与防护` → `IoT固件安全分析` → `OTA 安全更新机制` → `SBOM 软件物料清单` → `后量子密码学在 IoT 中的迁移`。
2. **网络架构与工业/车联安全主线**：`IoT安全系统性综述` → `零信任架构与IoT` → `面向 IoT 的 QUIC 协议二进制与系统集成安全分析` → `工控 ICS 协议安全` / `车联网 V2X 安全` → `边缘入侵检测系统` → `轻量级 IIoT 入侵检测模型的跨域泛化失败`。
3. **边缘 AI 与隐私计算研究主线**：`差分隐私在IoT中的应用` → `联邦学习隐私保护` → `同态加密实用化进展` / `安全多方计算 MPC` → `边缘AI对抗攻击与防御` → `LLM 与 IoT 生态` → `VEXAIoT`。

---

## 四、跨层上下游耦合关系

```
Layer 1 (感知与硬件：SRAM PUF 熵源 · Boot ROM / eFuse 熔丝 · AES/ECC/TRNG 硬件引擎 · 功耗/电磁侧信道暴露面)
Layer 2 & 3 (无线接入与网络协议：127B 802.15.4 MTU 分片约束 · CoAP/OSCORE · MQTT/TLS · QUIC · TSN 时间窗口)
Layer 4 (计算平台：TrustZone-M / OP-TEE / SGX 硬件飞地 · eBPF 内核态包过滤 · Wasm/MicroVM 多租户沙箱隔离)
    │
    ▼ 提供硬件信任锚点，同时锁定密码与协议允许消耗的周期、内存和字节上限
Layer 6：安全与隐私（本层：硅基信任根 · 轻量/后量子密码认证 · 固件供应链与 IDS · 隐私计算与 AI 攻防）
    │
    ├──► 双向耦合 Layer 5（边缘智能）：保护分布式训练梯度与端侧模型免遭反演/对抗攻击；借力 GNN/VAE/DRL/LLM 提升异常与漏洞检测
    └──► 向上支撑 Layer 7（综合应用）& Layer 8（前沿方向）：满足车联网 ISO/SAE 21434 与 IEEE 1609.2、医疗隐私、工控 IEC 62443 及 6G 语义/后量子演进要求
```
