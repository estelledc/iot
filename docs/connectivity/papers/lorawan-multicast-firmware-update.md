---
schema_version: '1.0'
id: lorawan-multicast-firmware-update
title: LoRaWAN组播固件更新FUOTA机制
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - lorawan-class-a-b-c-comparison
tags:
  - LoRaWAN
  - FUOTA
  - 组播
  - FEC
  - 固件更新
  - 时钟同步
  - Class C
---
# LoRaWAN组播固件更新FUOTA机制

当部署在全市街头的 2000 只电池供电 LoRaWAN 智能燃气表被曝出一个计量状态机漏洞或加密协议隐患时，如果企图沿用 Wi-Fi 或 4G 设备的“逐台建立单播连接下载固件”思路，整个网关空口会立刻陷入算术级绝境：哪怕每份固件已经压缩到 $24\text{ KB}$（按单帧净荷 $48\text{ B}$ 拆为 512 包，在 `SF9 / 125 kHz` 下每包空口时间约 $0.39\text{ s}$，单台表累计发射空口时间约 $200\text{ s}$），给 2000 台表逐一下发就需要占用网关 **$400{,}000\text{ s}$** 的纯下行发射时长；再卡上欧洲 `EU868 RX2` 频点 **$10\%$ 的网关下行法规占空比上限**，这台半双工网关必须不眠不休连续广播 **$4{,}000{,}000\text{ s} \approx 46.3\text{ 天}$**，且在这一个半月里网关因频繁发射下行造成全网常规上行遥测彻底瘫痪！

为了在“百比特每秒极窄速率、严格网关下行占空比、纯无线广播无逐包 ACK 反馈（否则 2000 台表同时回 ACK 会瞬间撞死空口）”三大物理死锁下完成群体升级，LoRa Alliance 制定了一套由三份应用层标准严密咬合而成的 **空中固件更新（Firmware Update Over-The-Air, FUOTA）协议栈**：利用**应用层秒级时钟对齐（TS003）**与**远程组播会话预约（TS005）**让上千台平时深睡在 Class A 的电池表在同一秒集体醒来切入临时 Class C，再通过**基于有限域 $\mathbb{F}_2$ 奇偶校验矩阵的纠删码分片广播（TS004）**把 46 天的单播灾难压缩进 **35 分钟的一次性组播会话**。

---

## 1. LoRaWAN FUOTA 三大标准协议栈协同流水线

标准 LoRaWAN MAC 层（*TS001*）本身根本不知道什么是“固件文件”或“预约组播时间”。FUOTA 完全构建在应用层特定保留端口（`FPort 200 / 201 / 202`）之上，无需改动网关底层固件，全流程分五个确定性阶段推进：

```text
[FUOTA 服务器 / AS]                                              [1 ~ N 台 Class A 电池终端]
        │                                                                    │
  阶段1 │ ◄══ AppTimeReq (FPort 202, 携带终端本地 32-bit DeviceTime) ════════ │ (日常 Class A 上行捎带)
  (TS003) ══► AppTimeAns (返回整数秒差值 TimeCorrection, 对齐 GPS 纪元 ±1s) ═► │
        │                                                                    │
  阶段2 │ ══► McGroupSetupReq (FPort 200, 单播下发 McAddr + 加密 McKey) ════► │ 派生组播会话密钥:
  (TS005) ══► FragSessionSetupReq (FPort 201, 声明 M=512 片 × S=48B 及填充) ► │ McAppSKey / McNwkSKey
        │ ══► McClassCSessionReq (预约 T_start = 凌晨02:00:00 切入 Class C) ► │ ◄══ 单播回复 SetupAns
        │                                                                    │
  ══════╪══════════════════ 到达预约 GPS 时刻 T_start ═══════════════════════╪══════
        │                                                                    ▼
  阶段3 │ ══► [组播广播] DataFragment #1 .. #M (原始数据片)          ┌───────────────────┐
  (TS004) ══► [组播广播] DataFragment #M+1 .. #M+R (GF(2) 纠删冗余片)│ 全员临时开启 Class C │
        │     (全程零上行 ACK！各终端本地跑增量高斯消元填补随机丢包) │ 监听组播频点 McAddr │
        │                                                            └───────┬───────────┘
  阶段4 │ ═══ 会话超时或本地提前拼齐全部 M 片 ═══════════════════════════════► │ 立即退回 Class A 深睡！
        │ ◄══ (随机退避抖动后) 上报 FragSessionStatus + 验签切换 A/B 分区 ═══ │ (极少数未拼齐者单播补片)
```

### 1.1 三大核心规范的端口、安全派生与字节职责

| 标准编号与名称 | 专用 `FPort` | 核心交互帧与安全机制 | 解决的工程死结 |
|---|---|---|---|
| **TS003** *Application Layer Clock Sync* | `202` | `AppTimeReq` ($5\text{ B}$) / `AppTimeAns` ($5\text{ B}$)；注：若网络已支持 LoRaWAN 1.0.3+ MAC 层 `DeviceTimeReq/Ans`（精度 $\pm 100\text{ ms}$），可直接替代 | 电池终端 MCU 晶振跑一年可漂移数十分钟；未对齐绝对 GPS 秒钟前，无法在同一时刻集体醒来切入 Class C |
| **TS005** *Remote Multicast Setup* | `200` | `McGroupSetupReq` 下发组地址 `McAddr` 及用每台设备独有的 `McKEKey` 加密保护的 `McKey_encrypted`；终端本地用 AES-128 解出 `McKey` 后派生组内共享的 `McAppSKey` 与 `McNwkSKey`；`McClassCSessionReq` 设定起始时刻、超时幂次（$2^{\text{TimeOut}}\text{ s}$）、组播频点与 DR | 组播帧不能复用单播帧计数器，也严禁出厂把同一把静态组播密钥硬编码在万台固件里（防单台被拆解拖垮全网）；动态建组用完即焚 |
| **TS004** *Fragmented Data Block Transport* | `201` | `FragSessionSetupReq` 定义分片总数 $M$、每片字节数 $S$；`DataFragment` 帧头仅占 **$2\text{ B}$**（`[15:14] FragIndex` + `[13:0] N`，最多支持 $2^{14}-1 = 16{,}383$ 个编码片！） | 将几十 KB 二进制镜像切碎塞进单帧几十字节 MTU，并在各终端丢包位置完全不同的广播信道上免重传原地恢复完整文件 |

---

## 2. TS004 有限域 $\mathbb{F}_2$ 矩阵纠删码（FEC）原理与增量高斯消元

为什么组播不能用“丢了哪片就请求服务器重发哪片（ARQ）”？设组内有 $K = 1000$ 台终端，每台终端独立随机丢包率仅为 $p = 5\%$：对于任意**特定**的第 $i$ 号分片，1000 台设备里至少有一台没收到的概率高达 $1 - (1 - 0.05)^{1000} = \mathbf{1 - 5.29\times 10^{-23} \approx 100\%}$！这意味着如果按传统重传补齐，服务器几乎得把所有 512 个分片全部再重播好几遍，还会引发 1000 台设备同时上报缺片清单的空口碰撞雪崩。

### 2.1 系统纠删编码（Systematic Erasure Code over $\text{GF}(2)$）数学构造

TS004 采用极适合低算力 Cortex-M0+/M4 单片机（无需浮点与大表乘法，纯按位异或 `XOR`）的**伪随机二进制生成矩阵纠删码**：
1. 将待发固件（或差分补丁包，末尾补零对齐并附带整体 CRC）均分为 $M$ 个等长原始数据分片 $\mathbf{u}_1, \mathbf{u}_2, \dots, \mathbf{u}_M \in \{0,1\}^{8S}$。
2. **前 $N = 1 \dots M$ 帧（系统直传阶段）**：服务器按顺序原样广播未编码分片 $\mathbf{w}_n = \mathbf{u}_n$（信道极好的近端终端收满前 $M$ 帧后甚至无需任何矩阵运算即可提前收工关机回睡！）。
3. **第 $N = M+1 \dots M+R$ 帧（编码冗余阶段）**：对于每一个冗余片序号 $m = N - M \in \{1, 2, \dots, R\}$，收发双方把序号 $m$ 作为确定性种子喂给同一个 **23 阶伪随机二进制序列发生器（PRBS23，特征多项式 $1 + x^{18} + x^{23}$）**，在本地凭空生成同一行长度为 $M$ 的稀疏/半稠密布尔系数向量 $\mathbf{a}_m = [a_{m,1}, a_{m,2}, \dots, a_{m,M}] \in \mathbb{F}_2^M$（空口无需传输这 $M$ 个系数比特，仅传 14 位帧序号 $N$ 即可完全同步！），并将选中的原始分片逐字节异或生成编码片 $\mathbf{c}_m$：

$$\mathbf{c}_m = \bigoplus_{j=1}^{M} a_{m,j} \cdot \mathbf{u}_j \quad \in \{0,1\}^{8S}$$

   （注：当分片数 $M$ 为 2 的整数次幂时，TS004 特化了奇偶行掩码以进一步消除短环线性相关概率，确保任意抓到 $M + \epsilon$ 个分片即可满秩可逆，平均仅需多收 $\epsilon \approx 1 \sim 3$ 个冗余片即可以 $>99\%$ 概率令二进制方程组满秩 $\text{rank}(\mathbf{G}_{\text{rx}}) = M$！）

### 2.2 终端侧低内存原地增量高斯消元（On-the-fly Gaussian Elimination）

很多嵌入式工程师担心：“$M = 512$ 个分片解线性方程组，难道要在只有 $32\text{ KB}$ RAM 的 STM32L0 上开一个巨大的矩阵？”——完全不需要！
- **数据本体直接落盘外部/内部 Flash 接收槽**（占 $M \times S = 24\text{ KB}$ Flash），RAM 里**只需维护一张上三角布尔位图矩阵（Bit-Matrix）**！
- 对 $M = 512$ 而言，上三角布尔矩阵总比特数仅为 $\frac{M(M+1)}{2} \approx 131{,}328\text{ bits} \approx \mathbf{16.03\text{ KB RAM}}$（若把 $24\text{ KB}$ 固件切成 $S = 96\text{ B} \implies M = 256$ 片，RAM 矩阵开销更是骤降至仅 **$\frac{256 \times 257}{2 \times 8} \approx 4.02\text{ KB}$**！）。
- 每收到一帧带冗余片 $\mathbf{c}_m$，MCU 重建 $M$ 比特行向量 $\mathbf{a}_m$：凡是第 $j$ 位为 $1$ 且第 $j$ 个原始分片早先已收妥（或上三角第 $j$ 主元行已存在），就消去该位并同步对数据缓冲区做一次 32 位字宽 `XOR`；若消元后剩余行非零，则将其首个非零位 $j^*$ 登记为新主元行存入第 $j^*$ 槽位！只要主元计数器攒满 $M$ 个，回代异或瞬间还原全部丢失分片。

---

## 3. 不跳步手算算例：1000 只燃气表升级 $24\text{ KB}$ 差分包的墙钟时间、成功率与耗电账

我们把整套工程参数摆上桌面，算清一次真实生产级 FUOTA 的全部硬指标：
- **升级规模与包体**：覆盖区内 $K = 1000$ 只电池燃气表；全量固件原为 $128\text{ KB}$，采用嵌入式二进制差分算法（如 `bsdiff` / `JANPatch`）生成仅 **$24{,}576\text{ B}$（$24.0\text{ KB}$）** 的加密签名差分补丁；
- **分片与纠删配置**：选用 `EU868 RX2` 专用高功率组播频点（$869.525\text{ MHz}$，法规允许网关下行占空比 **$d_{\text{DC}} = 10\%$**、发射功率 $+27\text{ dBm}$），组播速率定为 **`DR3 (SF9 / 125 kHz)`**（*RP002* 规定 `EU868 DR3` 最大 MAC 应用净荷为 $115\text{ B}$）。为把终端 RAM 矩阵开销压进 **$4.1\text{ KB}$**，取单分片净荷 $S = 96\text{ B}$：
  - **原始分片总数**：$M = \frac{24{,}576}{96} = \mathbf{256\text{ 片}}$；
  - 加上 $2\text{ B}$ `DataFragment` 应用头与 $13\text{ B}$ LoRaWAN MAC/MIC 开销（组播无 `FOpts`），物理层总长 $PL = 96 + 2 + 13 = \mathbf{111\text{ B}}$（严格 $\le 115 + 13\text{ B}$ 限制）；
  - 现场实测最差边缘终端的组播随机丢包率 $p_{\text{loss}} = 10\%$，服务器配置 **$25\%$ 纠删冗余率**，即额外广播 $R = 0.25 \times 256 = \mathbf{64\text{ 片}}$ 编码冗余片，总广播帧数 $N_{\text{total}} = 256 + 64 = \mathbf{320\text{ 帧}}$。

### 3.1 逐项手算单帧 ToA、法规墙钟耗时与千台一次性成功率

1. **单帧组播下行空口时间 $T_{\text{frag}}$（注意 LoRaWAN 下行固定关闭物理层 CRC，即 $CRC = 0$，且 `SF9` 下 $DE = 0, IH = 0, CR_{\text{idx}} = 1, T_s = 4.096\text{ ms}$）**：

$$T_{\text{preamble}} = 12.25 \times 4.096 = 50.176\text{ ms}$$

$$n_{\text{payload}} = 8 + \left\lceil \frac{8\times 111 - 4\times 9 + 28 + 0 - 0}{4 \times 9} \right\rceil \times 5 = 8 + \left\lceil \frac{880}{36} \right\rceil \times 5 = 8 + 25 \times 5 = \mathbf{133\text{ symbols}}$$

$$T_{\text{frag}} = 50.176 + 133 \times 4.096 = 50.176 + 544.768 = \mathbf{594.944\text{ ms}} \ (\approx 0.595\text{ s})$$

2. **网关累计纯空口发射时间与 $10\%$ 占空比墙钟总时长 $T_{\text{wall}}$**：
   - 320 帧累计纯射频时间：$T_{\text{air, total}} = 320 \times 0.594944\text{ s} = \mathbf{190.38\text{ s}}$（仅 $3.17\text{ 分钟}$！）；
   - 受 $d_{\text{DC}} = 10\%$ 占空比硬约束，网关每发完 $0.595\text{ s}$ 必须间隔静默 $9 \times 0.595 = 5.355\text{ s}$（即每 **$5.95\text{ s}$** 发 1 帧）：

$$T_{\text{wall}} = \frac{T_{\text{air, total}}}{d_{\text{DC}}} = \frac{190.38\text{ s}}{0.10} = \mathbf{1903.8\text{ s}} \approx \mathbf{31.73\text{ 分钟}}$$

   **原本单播需要 46.3 天的全网升级，凌晨两点开启组播仅需不到 32 分钟即全部广播完毕**，且每两帧之间留有长达 $5.35\text{ s}$ 的网关接收空闲期，夜间零星上行告警包仍能以 $90\%$ 概率正常穿透！

3. **边缘终端（$p_{\text{loss}} = 10\%$）与全网 1000 台一次性免补片成功率**：
   - 在总共 320 帧中，丢包率 $10\%$ 的最差边缘表期望收到 $320 \times 0.9 = 288$ 帧（只需收齐 $256 + 2 = 258$ 帧即可满秩解码，足足多出 $30$ 帧裕量，约 $3.3$ 个标准差！）；
   - 按二项分布计算单台边缘表丢失超过 $62$ 帧（导致收到不足 $258$ 帧而解码失败）的概率：

$$P_{\text{fail, edge}} = \sum_{k=63}^{320} \binom{320}{k} (0.10)^k (0.90)^{320-k} \approx \mathbf{6.8 \times 10^{-5}} \ (0.0068\%)$$

   - 即便全网 1000 台表全都处于这个最恶劣的 $10\%$ 丢包边缘，一次性组播结束后期望失败的台数也仅有 $1000 \times 6.8\times 10^{-5} = \mathbf{0.068\text{ 台}}$（即 **$93.4\%$ 概率全网 1000 台表一台不落 100% 一次性升级成功**；哪怕偶有一两台深井表差了几片，凌晨三点后零星单播补几帧即可彻底收尾）。

4. **单台电池终端在此次 FUOTA 中付出的精确电池代价**：
   - 终端在 `SessionTime` 醒来切入 Class C 持续监听最多 $31.73\text{ 分钟}$（$1904\text{ s}$，好信号终端在第 256 帧即 $25.4\text{ 分钟}$ 就已提前拼齐关机回睡！），SX1262 接收电流 $5.2\text{ mA}$，加上事前 3 帧单播握手与事后 1 帧状态回报：

$$Q_{\text{FUOTA}} \approx 5.2\text{ mA} \times 1904\text{ s} + 4 \times 9\text{ mC} \approx \mathbf{9937\text{ mC}} = \mathbf{2.76\text{ mAh}}$$

   - **$2.76\text{ mAh}$ 仅占一节 $2400\text{ mAh}$ AA 锂亚电池可用容量的 $0.14\%$**！一年升级两次，十年累计吃掉的电量也不足电池总量的 $3\%$。

---

## 4. 真实失效边界与防“群体变砖”安全底线

1. **异构 SF 分布下的“木桶最短板”速率死结**：
   组播帧没有针对单台设备的 ADR，同一组播组（`McAddr`）只能选定**唯一一个固定的数据速率**广播。如果把全市 950 台 `SF7`～`SF9` 良好覆盖表和 50 台处于深地下室只能听见 `SF12` 的极弱信号表强行塞进同一个组播组，为了照顾那 50 台表，全组被迫降级用 `SF12` 广播——不仅单帧载荷上限腰斩（`EU868 DR0` 仅 $51\text{ B}$）、分片数翻倍，每帧空口时间更暴涨到 $2.4\text{ s}$，直接把组播会话时长从 **$32\text{ 分钟}$ 拖长到 $7.5\text{ 小时}$**，让那 950 台正常表平白陪绑耗掉 $14\times$ 的冤枉电！**工程铁律：必须按日常 ADR 稳定后的 SNR 分层建组——95% 的主力设备用 `SF8/SF9` 快速组播升级，剩下 5% 的极弱边缘表单独拉一个 `SF11/SF12` 慢速夜间组播组**。
2. **千台设备会话结束瞬间“同秒抢发状态汇报”撞瘫网关**：
   当第 256 或第 320 帧组播刚发完的那一秒，全网 1000 台终端同时拼齐固件！如果固件傻乎乎地在拼齐瞬间立刻发起上行 `FragSessionStatus` 报喜，1000 台终端会在同一毫秒在空口撞成一团浆糊。TS004 专门在状态查询中设计了 `BlockAckDelay` 随机退避窗口：**终端固件在组播会话结束后的所有上行回报，必须强制乘上均匀分布在 $[0,\, T_{\text{jitter}}]$（例如 $0 \sim 1800\text{ s}$）内的真随机退避定时器**。
3. **无双分区（Dual-Bank A/B）与无非对称签名校验 = 远程集体变砖武器**：
   记住：TS005 的组播加密密钥 `McAppSKey` 与组播认证密钥 `McNwkSKey` **在这 1000 台终端的内存里是完全相同的对称密钥**！这意味着攻击者只要撬开路边**任意 1 台**表计通过调试口提取出当前组播会话的 `McAppSKey` 与 `McNwkSKey`，就能架一台 SDR 伪造网关在空口广播带合法 MIC 的恶意固件分片，瞬间控制其余 999 台表！因此 FUOTA 终端 Bootloader **必须满足两条生死红线**：
   - **非对称公钥数字签名验签（ECDSA-P256 或 Ed25519）**：固件镜像头部必须携带厂商离线 HSM 私钥签发的数字签名，终端 MCU 只存不可篡改的**公钥**；即便组播对称密钥全泄，攻击者也绝对伪造不出合法的椭圆曲线签名；
   - **Flash 双区（Bank A / Bank B 或外部 SPI Flash 暂存 + 带看门狗回滚计数器）**：分片校验与差分合成必须在备用分区离线完成，验签 100% 通过后置试运行标志重启；新固件启动后若在 10 分钟内未能成功完成首次入网握手并清零硬件看门狗标志，Bootloader 自动无感回滚至旧版本分区，确保现场零人工拆表救砖。

## 参考文献

[1] LoRa Alliance, *LoRaWAN Application Layer Clock Synchronization Specification v1.0.0 (TS003-1.0.0)*, Sept. 2018 (and v2.0.0, 2022).
[2] LoRa Alliance, *LoRaWAN Fragmented Data Block Transport Specification v1.0.0 (TS004-1.0.0)*, Sept. 2018 (and v2.0.0, 2022).
[3] LoRa Alliance, *LoRaWAN Remote Multicast Setup Specification v1.0.0 (TS005-1.0.0)*, Sept. 2018 (and v2.0.0, 2022).
[4] K. Abdelfadeel, T. Farrell, D. McDonald, and D. Pesch, "How to Make Firmware Updates over LoRaWAN Possible," in *Proc. IEEE 21st International Symposium on "A World of Wireless, Mobile and Multimedia Networks" (WoWMoM)*, Cork, Ireland, Aug. 2020, pp. 16–25.
[5] J. Jongboom, *Firmware Updates Over Low-Power Wide Area Networks*, Semtech / Arm Technical White Paper, 2019.
[6] LoRa Alliance, *LoRaWAN Regional Parameters (RP002-1.0.4)*, Nov. 2022.
