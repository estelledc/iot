---
schema_version: '1.0'
id: v2x-security
title: 车联网 V2X 安全：高速移动场景下的信任挑战
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 25
prerequisites:
  - v2x-autonomous-driving
  - tee-edge-computing
tags:
  - V2X
  - SCMS
  - 假名证书
  - IEEE-1609.2
  - C-V2X
  - Sybil
  - 不当行为检测
---
# 车联网 V2X 安全：高速移动场景下的信任挑战

车联网（Vehicle-to-Everything, V2X）是整个物联网领域安全约束最苛刻的极端场景，因为它要求系统在**时速 $120\text{ km/h}$ 的动态拓扑**下同时解开三个看似互相冲突的死结：
1. **公开广播下的毫秒级防伪认证（Integrity & Authenticity without Handshake）**：前车急刹发出的基本安全消息（BSM / CAM）是面向周围所有陌生车辆的一对多无线广播，根本没有时间做 TLS/EDHOC 点对点握手（端到端碰撞预警硬时延上限 $< 100\text{ ms}$）；一旦攻击者能伪造一条“前方 20 米静止障碍物”或伪造 20 辆幽灵车（Sybil 攻击），就会直接诱发高速追尾或瘫痪路口交通；
2. **极端高并发非对称验签吞吐**：每辆车以 $10\text{ Hz}$ 广播数字签名报文，在 $100\text{--}300$ 辆邻车交汇的繁忙路口，车载单元（OBU）每秒钟必须验完 **$1{,}000\text{--}3{,}000$ 个椭圆曲线签名**；
3. **车主轨迹零追踪隐私 vs 作恶车辆全网精准吊销（Conditional Anonymity）**：如果每条广播 BSM 都附带绑定车架号（VIN）的终身证书，任何在路边架设廉价接收天线的第三方都能精确绘制全市每辆私家车全年的出行轨迹[8]；反之若完全匿名，被攻破的合法持证车辆一旦持续广播假坐标，系统又该如何把它踢出信任网？

本文基于北美 **IEEE 1609.2-2022**[1] / **SCMS**[3][6]、欧洲 **ETSI TS 103 097**[2] / **ETSI TS 102 941 V2.1.1**[9] 与 **3GPP TS 33.536**[4]，逐层手算 BSM 广播报文字节开销与千次每秒 ECDSA 验签算力账本，完整推导 **SCMS 蝴蝶密钥扩展（Butterfly Key Expansion）**的椭圆曲线盲化防关联公式，并剖析链接种子 CRL 压缩与物理层/运动学不当行为检测（Misbehavior Detection）的工程边界。

---

## 1. IEEE 1609.2-2022 安全报文结构与 100 车并发验签 / 空口带宽手算账本

### 1.1 V2V 安全广播为什么“只签名、不加密”？

在 V2X 四大通信形态（车对车 V2V、车对路侧 V2I、车对行人 V2P、车对云网 V2N）中，V2N（如远程诊断与 OTA 升级）走标准蜂窝双向加密隧道；而承载交叉口碰撞预警、紧急电子制动灯（EEBL）的 **V2V BSM（北美 SAE J2735）与 CAM/DENM（欧洲 ETSI）广播报文一律不加密（明文净荷 + 数字签名）**[1][2]。原因非常直接：广播接收者是通信半径 $300\text{ m}$ 内瞬息万变的全体邻车，任何邻车必须在收到单帧的第一毫秒内直接读出你的经纬度、速度与减速度，不存在协商群组会话密钥的时间窗口，且位置运动状态本就是向周边公开的物理避撞信号。

### 1.2 IEEE 1609.2 SPDU 字节级开销拆解（摘要模式 vs 完整证书模式）

如果照搬互联网 Web 的 ASN.1 DER 编码 X.509 证书（单张证书 $800\text{--}1{,}200\text{ B}$），一张证书就会把无线空口塞爆。**IEEE 1609.2-2022**[1] 与 **ETSI TS 103 097**[2] 专门定制了基于 COER（Canonical Octet Encoding Rules）的紧凑安全协议数据单元（SPDU，`Ieee1609Dot2Data`），并采用 **“9 帧发证书摘要 + 1 帧（或按需）附带完整紧凑假名证书”** 的混合广播策略：

```text
+---------------------------------------------------------------------------------------------------+
|                             IEEE 1609.2 SignedData SPDU 广播帧结构                                 |
+-------------------+-------------------------+--------------------------+--------------------------+
| HeaderInfo        | ToBeSigned Payload      | SignerIdentifier         | Signature (ECDSA P-256)  |
| • PSID (如 0x20)  | • BSM 运动学净荷        | [日常 9/10 帧: Digest]   | • R 点压缩编码 (33 B)     |
| • GenerationTime  |   (经纬度/车速/航向角/  |   HashedId8 (仅 8 Bytes!)| • s 标量 (32 B)           |
|   (64-bit 微秒戳) |    制动/加速度/尺寸)    | [每 1s 或轮换首帧: Cert] |                          |
| • Location (可选) |                         |   紧凑假名证书 (110~190B)|                          |
|    ~15–22 Bytes   |      ~80–120 Bytes      |     8 B  或  110–190 B   |        64–65 Bytes       |
+-------------------+-------------------------+--------------------------+--------------------------+
|<-------------- 待签名数据区 (TBSData) ------------->|
                                              |<------- 安全头部/凭证与签名总开销: 90 B ~ 275 B ----->|
```

注意图中两种模式的安全字节开销差异：
- **证书摘要模式（`HashedId8`，占常规帧的 $90\%$）**：HeaderInfo（约 $18\text{ B}$）+ `HashedId8`（$8\text{ B}$）+ ECDSA-P256 签名（$65\text{ B}$）$\approx \mathbf{91\text{ Bytes}}$ 安全开销；接收车用 8 字节哈希在本地邻车证书缓存池中命中已验过的公钥直接验签；
- **完整假名证书附带模式（`Certificate`，每 $1\text{ s}$ 周期发 1 次，或在假名刚轮换、收到新进邻车未知摘要请求时立即触发）**：若采用 **SCMS ECQV 隐式证书（Implicit Certificate）**，证书本身仅约 $110\text{--}130\text{ B}$，整包安全总开销约 **$190\text{--}215\text{ Bytes}$**；若采用 **ETSI / IEEE 显式证书（Explicit Certificate，自带 PCA 的 $64\text{ B}$ ECDSA 签名）**，证书约 $160\text{--}190\text{ B}$，单包安全总开销高达 **$240\text{--}275\text{ Bytes}$**（是 $100\text{ B}$ BSM 业务净荷本身的两倍以上！）。

### 1.3 最小手算算例：100 辆邻车 × 10 Hz 广播下的车载验签算力与空口吞吐硬账本

设自车驶入双向八车道城市立交路口，有效通信半径内同时存在 $N = 100$ 辆联网邻车，每辆车严格按 $f = 10\text{ Hz}$（周期 $T = 100\text{ ms}$）广播签名 BSM 报文（其中每秒 9 帧走 `HashedId8` 摘要模式，每秒 1 帧附带显式紧凑假名证书；BSM 净荷取 $100\text{ B}$）：

1. **空口带宽占用账本**：
    - 单车每秒发出的 9 帧摘要报文体积：$9 \times (100 + 91)\text{ B} = 1{,}719\text{ B}$；
    - 单车每秒发出的 1 帧完整证书报文体积：$1 \times (100 + 250)\text{ B} = 350\text{ B}$；
    - $100$ 辆邻车总应用层安全广播码率（尚未计入底层 C-V2X PC5 / 802.11p 物理层前导与 MAC 头）：

        $$R_{\text{air}} = 100 \times (1{,}719 + 350)\text{ B/s} \times 8\text{ bit/B} = 206{,}900 \times 8 = \mathbf{1.655\text{ Mbps}}$$

        （其中**纯密码学安全头与证书开销占到了 $100 \times (9 \times 91 + 250) \times 8 = \mathbf{0.855\text{ Mbps}}$，超过总业务比特流的一半**！在 $10\text{ MHz}$ V2X 专用频段约 $6\text{ Mbps}$ 的可靠广播信道容量上限下，安全头开销直接决定了无拥塞最大可容纳车辆密度。）

2. **每秒椭圆曲线验签算力账本（为什么软件 CPU 必崩、必须上车载 HSM？）**：
    - **BSM 报文级验签速率**：$100\text{ 辆} \times 10\text{ Hz} = \mathbf{1{,}000\text{ 次/秒 ECDSA-P256 验签}}$；
    - **假名证书链验签叠加**：新驶入视野的邻车及每 5 分钟轮换假名的邻车需要验证其显式假名证书上的 PCA 签名（常态每秒约 $10\text{--}30$ 次；若路口红灯起步后 100 辆车因刚驶过同一 Mix-Zone 同步轮换假名，该秒内将瞬间叠加 $+100$ 次证书验签，峰值达 **$1{,}100\text{ 次/秒}$**；而在 $250$ 车严重高速拥堵场景下更会飙升至 **$2{,}500+\text{ 次/秒}$**！）；
    - **软件实现 vs 硬件 HSM 时延生死线**：
    - 在车载通信盒通用嵌入式 CPU（如单核 ARM Cortex-A53 $1.2\text{ GHz}$）上，纯软件执行一次常数时间 ECDSA-P256 双标量点乘验签 $R' = u_1 G + u_2 P$ 约需 **$0.9\text{--}1.4\text{ ms}$**。应对 $1{,}000\text{ 次/秒}$ 报文即需占用 **$900\text{--}1{,}400\text{ ms/s}$（单核 $100\%$ 饱和过载）**！一旦排队积压，前车急刹报文的验签排队延迟突破 $100\text{ ms}$，AEB 协同预警彻底失效；
    - 量产车载 V2X 模组必须配备专用**硬件公钥密码加速引擎（V2X HSM，标称性能硬门槛通常要求 $\ge 2{,}500\text{--}5{,}000\text{ ECDSA-P256 verifications/s}$，单次验签延迟 $\le 0.25\text{ ms}$）**，并在协议栈入口实行**威胁优先级按需验签（Verify-on-Demand）**：优先对携带紧急事件标志（如急刹硬减速度 $> 4\text{ m/s}^2$）及与自车预测碰撞时间 $\text{TTC} = \frac{\Delta d}{\Delta v} < 3\text{ s}$ 的近距车辆报文插队验签，远距对向车道常规巡航帧在算力吃紧时按比例抽样。

---

## 2. SCMS 蝴蝶密钥扩展（Butterfly Key Expansion）与防轨迹追踪数学机制

为了不让长期固定公钥暴露车主行踪，每辆车必须频繁更换互不关联的**短期假名证书（Pseudonym Certificates）**（例如北美 SCMS 典型配置为每周并发使用 $20$ 张假名证书，每 $5$ 分钟或行驶超过一定距离随机轮换一张，并**严格同步随机更换底层无线 MAC 地址与 IPv6 接口标识**，防止攻击者跨协议层把新旧假名重新串起来 [6][8]）。

这就引出了一个极妙的密码工程难题：一辆车三年生命周期需要超过 **$3{,}000$ 张假名证书**！如果车端生成 $3{,}000$ 对公私钥上传申请，不仅蜂窝上行流量巨大，更致命的是——**负责受理车辆实名认证的注册机构（RA）或负责签发证书的假名证书机构（PCA）只要看一眼“这 3000 张公钥是同一个实名账户申请的”，内部人员就能轻易追踪任何一辆车！**

Brecht 等人设计的美国 **SCMS 蝴蝶密钥扩展（Butterfly Key Expansion）**[3][6] 与欧洲 **ETSI TS 102 941 V2.1.1**[9] 通过**“职责分权（Separation of Duties）+ 椭圆曲线同态点加盲化”**彻底堵死了单机构追踪漏洞。下面给出不跳步的椭圆曲线数学推演：

```text
[车载 OBU / HSM]                      [注册机构 RA (知实名，不知最终证书)]        [假名机构 PCA (签证书，不知属于哪台车)]
1. 生成单组签名种子私钥 a ∈ Z_q
   计算种子公钥 A = a·G 与 PRF 种子 k
   ─────── 仅上传 1 组 (A, k) ──────► 2. 验证车辆合法注册身份;
                                         按索引 i=1..M (如 3000 张) 展开:
                                         B_i = A + f_k(i)·G  (RA 不知私钥 a!)
                                         将不同车辆的单张请求 {B_i} 彻底混合洗牌 ──► 3. 生成随机盲化标量 c_i ∈ Z_q
                                                                                       叠加盲化点得最终假名公钥:
                                                                                       P_i = B_i + c_i·G = (a + f_k(i) + c_i)·G
                                                                                       签发证书 Cert(P_i)，将 (Cert, c_i)
                                      ◄────── 原路转发车端公钥加密包裹 ─────────────── 用车端加密公钥封包盲返
4. 解密得 Cert(P_i) 与 c_i;
   在 HSM 内一步还原第 i 张假名私钥:
   p_i = (a + f_k(i) + c_i) mod q !
```

### 2.1 数学正确性与双向隐私隔离核验

设 NIST P-256 椭圆曲线群生成元为 $G$，素数阶为 $q$，$f_k: \mathbb{N} \to \mathbb{Z}_q$ 为基于 AES 的密码学伪随机函数（PRF）：
1. **为什么车端算出的私钥 $p_i$ 恰好匹配 PCA 签发的公钥 $P_i$？**
    由椭圆曲线标量乘的分配律：

    $$p_i \cdot G = \left( (a + f_k(i) + c_i) \bmod q \right) G = a G + f_k(i) G + c_i G = A + f_k(i) G + c_i G = B_i + c_i G = P_i$$

    （注：实际 SCMS 默认使用更紧凑的 **ECQV 隐式证书**，此时 $c_i$ 替换为哈希绑定证书身份数据的隐式重构标量 $e_i = \operatorname{Hash}(\text{Cert}_i)$，原理完全同构且省去单独的 CA 签名字段，单张证书再省约 $64\text{ B}$ [6]。）
2. **为什么没有任何单一权力机构能追踪车主？**
    - **对注册机构（RA）**：RA 知道车主真实身份和展开后的全部中间点 $\{B_1, B_2, \dots, B_M\}$；但由于 PCA 返回的包裹是用车端专属加密公钥封死的，RA **拿不到盲化标量 $c_i$**。当 RA 在马路上截获广播公钥 $P_i = B_i + c_i G$ 时，因未知随机点 $c_i G$ 的遮蔽，$P_i$ 在群中与均匀随机点统计不可区分，RA 无法把路上的 $P_i$ 映射回任何已知的 $B_i$！
    - **对假名机构（PCA）**：PCA 虽然亲手签发了路上跑的每一张 $P_i$，但 RA 在把单张请求递交给 PCA 之前，已经把**成千上万台不同车辆的请求打乱混洗（Batch Shuffling）**，PCA 根本不知道哪两张请求 $B_i$ 和 $B_j$ 来自同一辆车！
    - **唯有合法追责时多方协同**：每张假名证书中还嵌有一个 $9\text{ Bytes}$ 的**链接值（Linkage Value, $LV_i$）**，由两个相互独立的链接机构 $\text{LA}_1, \text{LA}_2$ 分别用各自秘密链接种子 $ls_1(t), ls_2(t)$ 派生预链接值后异或生成：$LV_i = \operatorname{PLV}_1(i) \oplus \operatorname{PLV}_2(i)$（PCA 只看到异或结果，单独 $\text{LA}_1$ 或 $\text{LA}_2$ 均无法关联）。只有当**不当行为管理中心（MA）**收到确凿攻击举报并走完审计授权，才能联合 PCA、RA、$\text{LA}_1$、$\text{LA}_2$ 四方反查并一次性吊销该车。

---

## 3. 证书吊销（CRL）带宽爆炸算例与链接种子压缩

一旦某辆车的车载 HSM 被物理破解或内部传感器故障持续乱发假刹车信号，必须将其移出全网信任集。在拥有数千万辆汽车的国家路网上，**假名证书吊销列表（CRL）的体积控制是决定 PKI 生死的工程瓶颈**。

我们来手算对比**传统逐张枚举吊销**与 **SCMS 链接种子（Linkage Seed）聚合吊销**的体积差距：
- 假设某大都市圈累计有 $M_{\text{rev}} = 10{,}000$ 辆被盗、报废失控或确认恶意攻击的车辆处于未过期的吊销有效期内；
- 每辆车已预下载了未来 1 年的假名池：每周 $20$ 张 $\times 52$ 周 $= 1{,}040$ 张有效假名证书，即全网共有 **$10{,}000 \times 1{,}040 = 1.04 \times 10^7$（一千零四十万）张待吊销假名证书**！
- **方案 A（传统枚举每张证书的 8 字节 `HashedId8` ID）**：

    $$\text{Size}_{\text{CRL\_enum}} = 1.04 \times 10^7 \times 8\text{ Bytes} = \mathbf{83.2\text{ MB}}$$

    让每辆高速行驶的汽车通过路侧 RSU 或蜂窝网频繁同步 $83\text{ MB}$ 的 CRL 既耗费巨额流量，更无法塞进车载 HSM 仅有的几百 KB 安全查找内存！
- **方案 B（SCMS 公布被吊销车辆的对称链接种子 $\text{ls}_1, \text{ls}_2$）**[3][6]：
    由于该车未来所有周期的假名链接值 $LV_i$ 全部由一对 $16\text{ B}$ 的根链接种子确定性哈希链单向派生，MA 只需在 CRL 中公布每辆作恶车的两个 $16\text{ B}$ 当前周期链接种子（外加元数据共约 **$36\text{ Bytes/车}$**）：

    $$\text{Size}_{\text{CRL\_seed}} = 10{,}000 \times 36\text{ Bytes} = \mathbf{360\text{ KB}}$$

    **CRL 传输体积暴降 $231$ 倍**！接收车在后台展开本地哈希布隆过滤器（Bloom Filter）后，每次收到 BSM 只需做一次 $O(1)$ 内存哈希比对即可拦截该作恶车未来几千张尚未露面的全部假名！

---

## 4. 合法持证作恶（Insider Misbehavior）检测、C-V2X 演进与失效边界

### 4.1 为什么光靠数字签名挡不住 Sybil 与虚假路况攻击？

ECDSA 验签通过只能证明“**发包者确实持有 PCA 签发的有效私钥**”，绝对不能证明“**报文里写的经纬度和速度是真的**”！攻击者只需在自己车顶接一台 SDR 软件无线电，或者从三台报废车拆出合法 OBU 模块，就能用真证书签发“我正以 $0\text{ km/h}$ 横停在高速路中央”的假 BSM，甚至同时轮流使用同一时间窗内允许并发激活的多张有效假名证书伪造出“前方 20 辆车大堵车”的 **Sybil 幻影车流**[5][7]。

因此，车载安全栈在完成密码学验签之后，必须串联一层**本地物理与运动学不当行为检测器（Local Misbehavior Detection, MBD）**[5]：
1. **单车运动学合理性与卡尔曼轨迹连续性检验（Plausibility & Consistency Checks）**：
    - 位置跳变检验：若同一假名连续两帧（$\Delta t = 0.1\text{ s}$）上报的欧氏位移 $\lVert \mathbf{p}_t - \mathbf{p}_{t-1} \rVert_2 > v_{\max} \Delta t + 2\sigma_{\text{GPS}}$（例如 $0.1\text{ s}$ 内瞬移 $15\text{ m}$ 对应超音速 $540\text{ km/h}$），或位置数值与上报速度积分 $\mathbf{p}_{t-1} + \mathbf{v}_{t-1}\Delta t$ 残差超出马氏距离门限，立即标记为伪造轨迹；
    - 地图几何重叠检验：两辆不同假名的车辆在同一时刻上报的车身矩形框发生超过 $50\%$ 物理空间重叠却无碰撞减速度，大概率为同一攻击源发出的多假名 Sybil 幻影。
2. **本车多模态传感器交叉印证（Sensor Fusion Cross-Verification）**：当收到前向 $40\text{ m}$ 无遮挡视距内某假名发来的“紧急停车”BSM，而本车毫米波雷达、激光雷达与前视摄像头在该方位角测得空旷畅通时，自动驾驶规控绝不能盲信单源 V2X 报文直接一脚急刹抱死（否则极易造成后车真实追尾），而应将该假名降权转入警戒预备减速状态，并打包签名证据上报 MA [5]。
3. **物理层信道特征反 Sybil**[7]：即使攻击者同时用 10 张不同合法假名证书交替发包，只要它们出自同一根车载发射天线，接收端多天线阵列测得的到达角（AoA）、多普勒频移曲线与信道状态信息（CSI）就会高度重合，可在物理层一举揪出一人分饰多车的 Sybil 簇。

### 4.2 DSRC (802.11p/bd) 与 5G C-V2X (3GPP TS 33.536) 的安全分工边界

在通信制式从早期 IEEE 802.11p（DSRC）全面转向 **LTE-V2X / 5G NR-V2X（3GPP Release 16/17）** 的进程中，必须厘清接入层与应用层安全的边界 [4]：
- **PC5 直连旁路广播（Mode 4 / NR Mode 2，无基站覆盖隧道/郊外仍可用）**：3GPP **TS 33.536**[4] 明确规定，对于一对多安全广播业务，**PC5 接入层不提供对称空口加密与组播源认证**，安全责任完全由上层 **IEEE 1609.2 / ETSI TS 103 097 / 中国 C-ITS（GB/T 37988 / YD/T 3957 SM2 国密椭圆曲线体系）** 的假名证书签名承担！5G NR-V2X 新增的 PC5 PDCP 安全保护仅适用于已完成单播建链（Unicast Direct Link，如编队行驶两车点对点高带宽传感器共享）的场景。

### 4.3 三大现实工程失效边界

1. **同步静默轮换导致的碰撞盲窗**：为防止攻击者用匀速外推把轮换前的一帧 `(假名 A, 位置 x)` 与 $100\text{ ms}$ 后轮换的一帧 `(假名 B, 位置 x + v·0.1s)` 直接连成一条线，部分隐私方案曾提议轮换假名时“无线静默数秒（Silent Period）”。**在真实高速自动驾驶中严禁长静默期**——时速 $120\text{ km/h}$ 下静默 $2\text{ s}$ 等于盲开 $66.7\text{ m}$，安全标准强制要求在急刹、变道或路口冲突区内推迟假名轮换，可用性永远高于轨迹抗关联度。
2. **GNSS 欺骗对时间戳防重放的连带打击**：IEEE 1609.2 靠 64 位微秒级 `GenerationTime` 时间窗防重放攻击，而车载 OBU 的高精度时钟通常驯服于 GPS/北斗授时信号。若攻击者先用低成本软件无线电发射伪造卫星导航信号（GNSS Spoofing）把受害车系统时间拨偏数分钟，该车不仅定位漂移，更会把周围所有正常邻车的合法 BSM 全部判定为“时间戳过期重放包”而整片丢弃！车载时钟必须配备高稳晶振守时与蜂窝基站/RSU 安全时间源交叉校验。
3. **跨区域密码算法与 PKI 互认壁垒**：北美采用 NIST P-256，欧洲并用 P-256 与 BrainpoolP256r1，中国车联网标准采用 **SM2 椭圆曲线签名 + SM3 杂凑 + SM4 对称算法**。面向全球出口的量产车载 HSM 芯片必须同时在硬件层固化 P-256、Brainpool 与 SM2 三套椭圆曲线点乘微码，否则跨境或跨标准测试场将直接丧失线速验签能力。

---

## 参考文献

[1] IEEE, *IEEE Standard for Wireless Access in Vehicular Environments—Security Services for Applications and Management Messages*, IEEE Std 1609.2-2022, 2022.
[2] ETSI, *Intelligent Transport Systems (ITS); Security; Security Header and Certificate Formats*, ETSI TS 103 097 V2.1.1, Oct. 2021.
[3] W. Whyte, A. Weimerskirch, V. Kumar, and T. Hehn, "A Security Credential Management System for V2V Communications," in *Proc. IEEE Vehicular Networking Conference (VNC)*, pp. 1–8, 2013.
[4] 3GPP, *Technical Specification Group Services and System Aspects; Security Aspects of 3GPP Support for Advanced V2X Services (Release 17)*, 3GPP TS 33.536 V17.2.0, Mar. 2023.
[5] R. W. van der Heijden, S. Dietzel, T. Leinmüller, and F. Kargl, "Survey on Misbehavior Detection in Cooperative Intelligent Transportation Systems," *IEEE Communications Surveys & Tutorials*, vol. 21, no. 1, pp. 779–811, 2019.
[6] B. Brecht et al., "A Security Credential Management System for V2X Communications," *IEEE Transactions on Intelligent Transportation Systems*, vol. 19, no. 12, pp. 3850–3871, Dec. 2018.
[7] Y. Yao, B. Xiao, G. Wu, X. Liu, Z. Yu, K. Zhang, and X. Zhou, "Multi-Channel Based Sybil Attack Detection in Vehicular Ad Hoc Networks Using RSSI," *IEEE Transactions on Mobile Computing*, vol. 18, no. 2, pp. 362–375, 2019.
[8] J. Petit, F. Schaub, M. Feiri, and F. Kargl, "Pseudonym Schemes in Vehicular Networks: A Survey," *IEEE Communications Surveys & Tutorials*, vol. 17, no. 1, pp. 228–255, 2015.
[9] ETSI, *Intelligent Transport Systems (ITS); Security; Trust and Privacy Management*, ETSI TS 102 941 V2.1.1, Nov. 2022.
