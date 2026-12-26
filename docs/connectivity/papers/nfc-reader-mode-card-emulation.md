---
schema_version: '1.0'
id: nfc-reader-mode-card-emulation
title: NFC读卡器模式与卡模拟在IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - nfc-ndef-data-exchange
tags:
  - NFC
  - 读卡器模式
  - 卡模拟
  - HCE
  - 安全元件
  - 门禁
  - AID
---
# NFC读卡器模式与卡模拟在IoT中的应用

一台支持 NFC 的物联网设备（例如智能门锁面板、共享单车车锁、工位考勤机或智能手环），按通信主从角色严格分为两种工程工作模式（注：早期的点对点 P2P 模式已被 Android 10+ 弃用）：
- **读卡器/写卡器模式（Reader/Writer Mode）**：设备主动开启 $13.56\text{ MHz}$ 射频载波发射交变磁场，去给无源标签/实体门禁卡/手机供电并读写数据（典型如智能门锁读用户手里的门禁卡或手机）；
- **卡模拟模式（Card Emulation, CE）**：设备自身**关闭主动发射场**，把自己伪装成一张符合 `ISO/IEC 14443-4` 规范的无源非接触智能卡，靠外部读卡器的磁场触发负载调制回复指令（典型如智能手环/手机刷地铁闸机与公司门禁）。

在门禁、汽车数字钥匙（CCC Digital Key）和工业巡检落地时，决定系统安全性、刷卡响应速度和电池续航的，是**安全元件卡模拟（SE-CE）与主机卡模拟（HCE）的架构切分**以及读卡器侧的**低功耗寻卡轮询机制（LPCD）**。

---

## 1. 读卡器模式底层防碰撞与 ISO-DEP APDU 路由交互

当智能门锁读卡器芯片（如 NXP PN7160 / ST25R3916）开启 $13.56\text{ MHz}$ 磁场后，读卡器与一张 ISO 14443-4A 卡（或手机卡模拟）在 $150\text{ ms}$ 内走完以下确定性状态机：

```text
智能门锁读卡器 (PCD)                                  手机 / 加密门禁卡 (PICC)
  │──── 1. REQA / WUPA (26h / 52h) 唤醒寻卡 ───────────►│
  │◄─── 2. ATQA + 位帧防碰撞 (Cascade Level 1/2 UID) ───│ (多卡同时贴近时按位冲突树逐位裁决唯一 UID!)
  │──── 3. RATS (Request for Answer to Select) ────────►│ 协商最大帧长与通信速率 (106~848 kbps)
  │◄─── 4. ATS (进入 ISO-DEP 面向块双向半双工通道) ─────│
  │──── 5. SELECT AID (APDU: 00 A4 04 00 Lc [AID] 00) ─►│ ◄── 凭 5~16 字节应用标识符 AID 精准路由!
  │◄─── 6. 90 00 (选中目标门禁/车钥匙 Applet) ──────────│
  │◄═══ 7. 双向 AES-128 / ECC 挑战-响应鉴权 (APDU) ════►│ ◄── 核验动态签名后驱动电机开锁!
```

关键协议锚点——**应用标识符路由（AID Routing，ISO/IEC 7816-4）**：一部手机里可能同时装着 20 张公交卡、银行卡、小区门禁和汽车钥匙。读卡器发出的第一条 APDU 固定为 `SELECT by AID`（`CLA=0x00, INS=0xA4, P1=0x04, P2=0x00`），手机里的 **NFC 控制器（NFCC）路由表**根据收到的 `AID`（例如 `F0010203040506`）在微秒内决定把该指令直接转给硬件安全元件（eSE），还是唤醒手机主 CPU 交给操作系统里的 HCE 服务处理。

---

## 2. 安全元件卡模拟（SE-CE）vs 主机卡模拟（HCE）硬核对决

| 架构维度 | 硬件安全元件卡模拟（eSE / SIM-SWP CE） | 主机卡模拟（HCE，Host Card Emulation） |
|---|---|---|
| **指令执行与密钥位置** | 独立防篡改安全芯片（EAL5+/6+）经 **SWP / SPI** 直连 NFCC，**完全绕过主 CPU / OS** | NFCC 唤醒主 CPU，由 Android 后台 `HostApduService`（应用层进程）处理 APDU |
| **手机/手环关机没电时** | **依然可用！**（Express Transit / 备用电量模式支持关机后数小时仍靠 NFCC+eSE 刷卡开锁） | **彻底失效**（主 CPU 与操作系统必须开机唤醒） |
| **单次刷卡鉴权端到端延迟** | **$30 \sim 80\text{ ms}$**（无 OS 调度与冷启开销，地铁秒过闸） | **$120 \sim 350\text{ ms}$**（休眠唤醒主核与 App 进程冷启抖动大） |
| **抗 Root / 恶意软件窃取** | **极高**：即便手机被完全 Root，攻击者也读不出 eSE 里的私钥 | 较弱：依赖云端定时刷新的一次性短期令牌（Tokenization）或硬件 Keystore 兜底 |
| **生态准入门槛** | 极高：需与手机厂商（Apple Wallet / 手机厂商钱包）签署 eSE 空间租用商业协议 | **极低**：开发者写标准 Android App 声明 AID 即可零商务门槛上线（注：iOS 仅在特定地区开放有限 HCE） |

---

## 3. 不跳步手算算例：电池智能门锁“全功率寻卡” vs “LPCD 低功耗电容/电感检测”续航账本

**工程痛点**：家用电池智能门锁采用 8 节 AA 碱性电池（串联成 $6\text{ V}$ 组或降压等效可用容量 $C_{\text{bat}} = 4,000\text{ mAh}$），要求电池待机至少 **$12\text{ 个月}$**（不含电机开锁的纯待机寻卡平均电流红线必须压在 **$< 200\,\mu\text{A}$**）。
为了做到“用户把卡片/手机往面板上一贴，$0.3\text{ s}$ 内立刻开锁”，读卡器芯片必须每 $T_{\text{poll}} = 250\text{ ms}$（每秒 $4$ 次）检查一次面板前有没有卡靠近！

1. **方案 A：传统全功率射频寻卡（每次轮询全功率开启 $13.56\text{ MHz}$ 发射场发 `REQA`）**：
    - 全功率驱动 $13.56\text{ MHz}$ 线圈建立磁场、等待卡片电源电容充电并收发 `REQA/ATQA` 至少耗时 $t_{\text{rf}} = \mathbf{8.0\text{ ms}}$，发射电流高达 $I_{\text{rf}} = \mathbf{120\text{ mA}}$；休眠底流 $I_{\text{sleep}} = 10\,\mu\text{A}$；
    - 仅寻卡一项的平均工作电流高达：

        $$I_{\text{avg,A}} = \frac{120\text{ mA} \times 8.0\text{ ms} + 0.01\text{ mA} \times 242\text{ ms}}{250\text{ ms}} = \frac{0.960 + 0.0024}{0.250} \approx \mathbf{3.85\text{ mA}\ (3850\,\mu\text{A})!}$$

    - 算一下电池寿命：$\frac{4000\text{ mAh}}{3.85\text{ mA} \times 24\text{ h/day}} = \mathbf{43.3\text{ 天}}$！一个半月就把 8 节干电池抽空，客户直接退货！

2. **方案 B：开启读卡器芯片硬件低功耗检卡（LPCD，Low-Power Card Detection）**：
    原理：平时绝不发完整 `REQA` 报文，而是每 $250\text{ ms}$ 仅向线圈打入一个 **$t_{\text{lpcd}} = 40\,\mu\text{s}$** 的极短低幅度探测脉冲（电流 $I_{\text{lpcd}} = 30\text{ mA}$），通过片内 ADC 检测天线谐振回路的**幅度与相位微变**（只要有任何金属/NFC 卡片线圈靠近 $4\text{ cm}$，互感去谐立刻触发阈值中断），**只有确认有物体贴近时才真正打开 $120\text{ mA}$ 全功率射频执行 ISO 14443 通信！**
    - 无人刷卡时的寻卡平均电流骤降至：

        $$I_{\text{avg,B}} = \frac{30\text{ mA} \times 0.04\text{ ms} + 0.01\text{ mA} \times 249.96\text{ ms}}{250\text{ ms}} = \frac{0.0012 + 0.0025}{0.250} \approx \mathbf{14.8\,\mu\text{A}}$$

    - 功耗暴降 **$260$ 倍**！即便加上每天 20 次正常开锁通信与 MCU 待机，整锁待机电流轻松压进 $60\,\mu\text{A}$，8 节电池稳稳突破 **$18\sim 24\text{ 个月}$**！

---

## 4. 真实失效边界与门禁安全铁律

1. **严禁仅凭卡号 UID 开门（UID 克隆零门槛漏洞）**：
    无数廉价小区门禁与共享柜仅在读卡器模式读出卡片的 4 字节/7 字节明文 `UID` 就放行。市面上几十块钱的 UID 魔术卡（CUID）和带 NFC 的安卓手机几秒钟就能把任意门禁卡的 UID 完整复制！合规门禁**必须进入 ISO 14443-4 执行双向动态挑战—响应加密认证（如 MIFARE DESFire EV3 AES-128 或国密 SM4）**。
2. **中继攻击（Relay Attack）击穿“近场安全神话”**：
    虽然 NFC 物理磁场只有 $4\text{ cm}$，但攻击者可以用两部高速互联的手机/专用代理板：同伙 A 把读卡器贴近受害者口袋里的手机/门禁卡，把收到的 `APDU` 挑战经 5G/Wi-Fi 实时透传给站在 $500\text{ m}$ 外车门/门禁旁的同伙 B 的模拟卡！普通挑战—响应协议无法分辨这 $50\text{ ms}$ 网络转发延迟，高安全场景（如车钥匙）必须引入**严格帧等待时间门限（Distance Bounding / 超时 $< 5\text{ ms}$ 拒认）或叠加 UWB 厘米级飞行时间测距联合鉴权**。
3. **LPCD 环境温漂误唤醒导致电池早衰**：
    户外门锁经历白天 $+50^\circ\text{C}$ 暴晒与夜间 $-10^\circ\text{C}$ 降温，天线匹配电容的容值温漂和面板表面雨水滴落都会改变线圈静态阻抗，若 LPCD 基准阈值未开启**周期性自动基线重校准（Auto-Calibration）**，雨天或高温天读卡器会每秒误触发 $4$ 次全功率射频空扫，一夜之间退化回方案 A 抽干电池。

## 参考文献

[1] ISO/IEC, *Cards and security devices for personal identification — Contactless proximity objects — Part 3: Initialization and anticollision* & *Part 4: Transmission protocol*, ISO/IEC 14443-3/4:2018.
[2] ISO/IEC, *Identification cards — Integrated circuit cards — Part 4: Organization, security and commands for interchange (APDU & AID)*, ISO/IEC 7816-4:2020.
[3] Car Connectivity Consortium (CCC), *Digital Key Technical Specification Release 3.0*, 2021.
[4] NXP Semiconductors, *AN11783: PN5180 / PN7160 Low-Power Card Detection (LPCD) Design Guide*, Rev. 1.4, 2021.
[5] L. Francis, G. Hancke, K. Mayes, and K. Markantonakis, "Practical NFC peer-to-peer relay attack using mobile phones," in *Proc. RFIDSec*, Istanbul, Turkey, June 2010, pp. 35–49.
