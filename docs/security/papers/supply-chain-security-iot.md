---
schema_version: '1.0'
id: supply-chain-security-iot
title: IoT 供应链安全：从芯片到云端的信任链
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 25
prerequisites:
  - sbom-software-supply-chain
  - secure-boot-root-of-trust
  - ota-secure-update
tags:
- 供应链安全
- SBOM
- SLSA
- 硬件木马
- 安全启动
- NIST-800-161
- 安全供应
---
# IoT 供应链安全：从芯片到云端的信任链

一台物联网设备在最终通电接入客户内网之前，要跨越漫长而割裂的全球物理与数字供应链：**第三方 RTL 硅知识产权核（IP Core）$\to$ 晶圆代工与封测厂 $\to$ 芯片原厂 BSP SDK 与开源依赖库 $\to$ 研发交叉编译 CI 构建机 $\to$ 外包 EMS 贴片与固件烧录代工厂 $\to$ 经销物流与现场零接触入网**。

攻击者早已发现：与其在现场一台台硬啃开了安全启动和 TLS 的终端，不如直接攻陷上游**构建服务器（如 SolarWinds Sunburst 在编译瞬间注入后门，让厂商自己的合法 HSM 私钥给木马签上正版数字签名！）**[9]、投毒开源基础组件（如 2024 年 XZ Utils `liblzma` 构建脚本后门[10]），或在外包代工厂烧录工装上截留根密钥超量盗产克隆机（Overproduction & Cloning）[6]。一旦上游失守，设备端的安全启动不仅拦不住攻击，反而会成为帮攻击者拒绝非官方修复的帮凶。

## 一、软硬双链条全栈供应链攻击面与信任断裂点

将物联网供应链按“硅片物理流”与“固件代码流”两条汇合线拆开，逐站锁定核心信任断裂点（体系框架对齐 **NIST SP 800-161 Rev. 1 C-SCRM**[1]）：

```
[硅片与硬件制造链]
 第三方 RTL IP ──► 晶圆制造/封测 ──► 元器件分销(防翻新/仿冒IC) ──► 外包 EMS PCB 贴片与产测烧录工装
       │                                                                    │
  (硬件木马 HT)                                                (产线窃取明文烧录密钥 / 超量灰色克隆机)
                                                                            ▼
[固件与软件构建链]                                                ┌────────────────────┐
 开源库/原厂 SDK ──► Git 源码仓 ──► CI 交叉编译机 ──► HSM 镜像签名 ─►│ 出厂设备 (IDevID)  │──► 客户现场 FDO 入网
       │                                 │                        └────────────────────┘
 (XZ/依赖投毒)               (SolarWinds 式构建环境篡改)
```

| 供应链环节 | 典型高危攻击模式 | 为何传统末端防御失效 | 核心密码学与工程反制锚点 |
| --- | --- | --- | --- |
| **开源与 SDK 依赖** | 恶意维护者后门（XZ Utils）、同名抢注包（Typosquatting）、陈旧闭源 `.a` 库 | 代码在进入自家仓库前已带毒，正版编译+正版签名一路绿灯 | 锁定依赖树密码学哈希（`west.lock` / Yocto `sha256sum`）、双人源码加构建脚本审查、构建期 SBOM[5] |
| **CI/CD 交叉构建机** | 入侵持久驻留构建节点，在编译器写 `.o` 后、送 HSM 签名前篡改二进制（SolarWinds） | HSM 只认送签哈希，分不清送来的哈希是否真由干净 Git 源码编出 | **SLSA L3 短暂隔离构建器 + in-toto 多步签名布局 + 可重现构建（Reproducible Builds）**[4][7] |
| **外包代工产线（EMS）** | 烧录电脑感染木马拷走整批设备私钥，或代工厂夜班私自多贴 5000 块板刷同一镜像当水货卖 | 克隆机拥有 100% 合法的固件签名与完全相同的共享凭证 | **IEEE 802.1AR 芯片原厂/安全元件内部生成私钥（私钥永不出片）+ HSM 加密烧录配额令牌**[3] |
| **物流周转与现场交付** | 运输途中拆盒重焊篡改 SPI Flash / 植入飞线嗅探模块（Interdiction），或默认配网口令劫持 | 客户首次上电前物理无人看管 | 带防拆篡改度量的远程证明 + **FIDO Device Onboard (FDO) 延迟绑定所有权凭证**[8] |

## 二、软件构建完整性：in-toto 密码学布局、SLSA L3 与可重现构建验证

如果连 CI 编译服务器本身都可能被入侵，如何确保最终送到 HSM 去签名的 `firmware.bin` 毫厘不差地对应经过两位工程师代码评审的那次 Git Commit？

### 1. SLSA（Supply-chain Levels for Software Artifacts）与 in-toto 链路核验
由 Google 发起并交由 OpenSSF 维护的 **SLSA v1.0**[4] 与 CNCF **in-toto 框架**[7] 用密码学收据锁死构建流水线：
- **短暂隔离无根构建环境（Ephemeral Hermetic Builder, SLSA Build L3）**：每次固件发布编译在全新拉起、**彻底断绝外网访问（Hermetic，仅能读取内部已校验 SHA-256 的源码镜像缓存，杜绝编译脚本联网偷拉后门载荷）**的一次性沙箱中执行，编完立即销毁虚拟机，消除跨次构建驻留后门；
- **in-toto 多阶段步进证明（Link Metadata）**：项目安全负责人离线用根密钥签发一份 `root.layout`，严格规定：
  1. `tag-release` 步骤必须满足至少 $2$ 把不同研发工程师硬件密钥（YubiKey SSH 签名）的产物哈希一致；
  2. `cross-compile` 步骤产出的 `firmware.bin` 摘要必须由隔离构建器自动签发 **SLSA Provenance（溯源声明，精确记录输入 Git Commit SHA、编译器容器镜像摘要与全部编译标志）**；
  3. **HSM 固件签名前置门禁**：HSM 签名网关在动用 `SK_firmware` 签发正式 OTA 包前，自动校验整条 `in-toto` 证据链与 SLSA Provenance 签名——任何绕过 Git 评审直接在构建机塞入的野生二进制均会被 HSM 拒签！

### 2. 确定性可重现构建（Reproducible Builds）消除编译器信任盲区
即便用了隔离构建器，如果交叉编译器容器本身被植入了 Ken Thompson 式“信任信任（Trusting Trust）”后门怎么办？终极技术防线是**逐比特可重现构建**：让位于两套完全独立基础设施（甚至不同操作系统宿主）上的构建机编译同一份 Git Commit，要求产出的两份 `firmware.bin` 的 **`SHA-256` 逐比特 100% 相等**！

在嵌入式 C/C++ 交叉编译（`arm-none-eabi-gcc`）中，默认连续编两次同一源码算出的哈希**一定不同**，必须精准铲除三类非确定性噪音源：
1. **剥离编译时间宏**：彻底禁用源码中的 `__DATE__` 与 `__TIME__` 宏（加 `-Werror=date-time` 强制报错），统一注入受控环境变量 `SOURCE_DATE_EPOCH`（绑定为最后一次 Git Commit 的 Unix 时间戳）；
2. **消除宿主绝对路径泄漏**：断言宏 `__FILE__` 与 DWARF 调试段会把构建机工作目录（如 `/home/runner/build_892/src/main.c`）硬编码进 `.rodata` 段——必须强制开启 GCC 参数 `-ffile-prefix-map=${BUILD_DIR}=.`；
3. **固定归档与文件系统打包顺序**：静态库 `ar` 必须加确定性标志 `ar Drc`（抹平文件 `uid/gid/mtime`），构建 `SquashFS` 镜像时显式指定 `-all-root -no-exports -mkfs-time $SOURCE_DATE_EPOCH` 并按字典序固定目录遍历顺序。

## 三、不可信外包代工厂（EMS）的安全供应（Zero-Trust Provisioning）与防超产账本

硬件量产往往委托给第三方代工厂（EMS）。如果品牌商把 `100,000` 个设备身份私钥打包成 CSV 明文发给代工厂产测电脑写入 Flash，无异于把全系产品的根信任直接拱手让人。

### 1. IEEE 802.1AR 设备身份（IDevID）与片内密钥自举
遵循 **IEEE 802.1AR-2018 安全设备标识标准**[3]，零信任产线注入遵循两条铁律：
- **私钥在芯片肚子里自己生，一辈子不出片**：产测工装通过 UART/SWD 向芯片内的安全元件（如 EdgeLock SE050 / ATECC608B）或 SRAM PUF 安全固件发送一条 `GenerateKeyPair()` 指令；芯片利用自身硬件 TRNG 在隔离区内生成唯一椭圆曲线公私钥对 $(\text{PK}_i, \text{SK}_i)$，**仅将公钥 $\text{PK}_i$（附带芯片原厂背书证明）导出给产测工装**；
- **配额受限的产线 HSM 证书签发器**：品牌商放在代工厂机柜里的防拆硬件黑盒（Provisioning Appliance / 云端联动 HSM）内置经过预授权的**精确生产配额计数器（例如某订单仅授权签发 $N_{\text{quota}} = 50{,}000$ 张 `IDevID` 出厂 X.509/CBOR 设备证书）**。每签发一颗芯片扣减 $1$ 个配额并实时登记设备公钥指纹至品牌商透明审计日志——代工厂即便夜班偷偷多贴 $5{,}000$ 块一模一样的电路板，因拿不到品牌商 CA 签发的 `IDevID` 证书，水货克隆机在云端接入网关处一步也登不上去！

### 2. FIDO Device Onboard (FDO)：买的时候还不知道卖给谁，怎么实现现场零接触安全认领？
传统物联网最痛的“最后一公里”矛盾是：工厂生产网关时，根本不知道这台盒子三个月后会被卖给甲医院还是乙工厂（无法在出厂时预烧客户的私有云域名和根证书）；若留一个 `admin/admin` 本地配网热点让现场电工去手机连，又带来了巨大的大规模配置漏洞。

**FIDO 联盟制定的 FDO 标准（FIDO Device Onboard v1.1）**[8] 通过**密码学所有权凭证（Ownership Voucher）延迟绑定**彻底解开了这个死结：

```
[1. 代工厂出厂] 设备内部生成受 RoT 保护的身份密钥，工厂生成签名的 Ownership Voucher V_0 (含设备公钥哈希)
       │
[2. 供应链流转] 硬件不开箱！品牌商 ──(把 V_0 追加签名转交给经销商 PK_dist)──► 经销商 ──(追加签名转交给最终客户 PK_owner)──► V_n
       │        (链式凭证: H(PK_dev) ──► PK_mfg ──► PK_dist ──► PK_owner，全程无需给设备通电!)
[3. 客户现场通电] 设备首次联网联系 Rendezvous (RV) 引导服，验证客户服务器持有的最终 Voucher 链 V_n 与私钥签名，
                  自动将信任根无缝移交至客户私有云 (注入 LDevID 业务证书并永久关闭首次认领通道)!
```

### 算例：批次仿冒芯片抽检的统计学盲区（为什么物理抽检防不住定向植入？）
在元器件来料检验（IQC）中，针对拆机翻新件或硬件木马（Hardware Trojan）[6]，中小厂商常依赖抽样 X 射线或电参数测试。算一笔简单的**超几何分布漏检概率账**：
设一批采购的 $N = 10{,}000$ 颗电源管理或通信芯片中，不良分销商恶意混入了 $M = 100$ 颗植入了后门或翻新的问题芯片（掺假比例 $1\%$）。若质检部门随机抽取 $n = 50$ 颗做破坏性开盖/侧信道金样比对，**一颗问题芯片都没抽中（全绿放行）的概率**高达：

$$P(\text{零检出}) = \frac{\binom{N - M}{n}}{\binom{N}{n}} \approx \left(1 - \frac{M}{N}\right)^n = 0.99^{50} \approx \mathbf{60.5\%}$$

超过六成概率会漏网！这从概率论上证明了：**物理抽检只能防范整批假货，防不住小比例定向硬件植入**——关键密钥运算必须锁定在具备原厂密码学出生证明（芯片级 Attestation / PUF 认证）的安全芯片内，并在运行期结合网络与功耗行为异常基线做纵深兜底。

## 四、局限性与工程落地优先级边界

1. **硬件木马（Silicon Hardware Trojan）的检测成本天花板**[6]：在晶圆掩膜或第三方闭源 RTL IP 核中植入仅由极罕见 64 位特定魔数报文序列触发的几个逻辑门木马，常规功能测试与小样本侧信道信噪比根本测不出来。绝大多数物联网 OEM 不具备自建可信晶圆厂的能力，现实工程解法是**采购具备 CC EAL5+/EAL6+ 或 FIPS 140-3 认证的主流原厂安全元件（SE）承载根信任，并在网关架构上对不可信外围通信模组（如基带芯片）实施 IOMMU / 总线防火墙零信任隔离**（即使基带模组含后门，也无法通过 DMA 读写主控安全内存）。
2. **中小团队落地优先级阶梯（切忌本末倒置）**：不要在连安全启动都没开、Git 仓库里还躺着明文私钥的时候去空谈 SLSA L4。最高投资回报比的递进顺序始终是：**① 硬件安全启动 + 独立每设备身份密钥（消灭一破百破）$\to$ ② 构建期自动化 SBOM + VEX 漏洞扫描（摸清家底）$\to$ ③ 短暂隔离 CI 构建 + 双人审核 + 离线 HSM 固件签名（守住 OTA 管道）$\to$ ④ 可重现构建与 FDO 零接触产权流转**。

## 参考文献

[1] J. Boyens, A. Smith, N. Bartol, K. Winkler, A. Holbrook, and M. Fallon, *Cybersecurity Supply Chain Risk Management Practices for Systems and Organizations*, NIST Special Publication 800-161 Rev. 1, May 2022.
[2] Cybersecurity and Infrastructure Security Agency (CISA) and NSA, "Defending Against Software Supply Chain Attacks," Joint Cybersecurity Technical Guidance, Apr. 2021.
[3] IEEE Computer Society, *IEEE Standard for Local and Metropolitan Area Networks — Secure Device Identity*, IEEE Std 802.1AR-2018, Aug. 2018.
[4] Open Source Security Foundation (OpenSSF), "Supply-chain Levels for Software Artifacts (SLSA) Specification Version 1.0," Linux Foundation Specification, Apr. 2023.
[5] National Telecommunications and Information Administration (NTIA), "The Minimum Elements For a Software Bill of Materials (SBOM)," U.S. Dept. of Commerce, Jul. 2021.
[6] M. Tehranipoor and F. Koushanfar, "A Survey of Hardware Trojan Taxonomy and Detection," IEEE Design & Test of Computers, vol. 27, no. 1, pp. 10–25, Jan.–Feb. 2010.
[7] S. Torres-Arias, H. Afzali, T. K. Kuppusamy, R. Curtmola, and J. Cappos, "in-toto: Providing Farm-to-Table Guarantees for Bits and Bytes," Proc. 28th USENIX Security Symp., 2019, pp. 1393–1410.
[8] FIDO Alliance, "FIDO Device Onboard (FDO) Specification Version 1.1," FIDO Proposed Standard, Apr. 2022.
[9] S. Peisert et al., "Perspectives on the SolarWinds Incident," IEEE Security & Privacy, vol. 19, no. 2, pp. 7–13, Mar.–Apr. 2021.
[10] P. Przymus and T. Durieux, "Anatomy of the XZ Utils (`CVE-2024-3094`) Social Engineering and Build System Supply-Chain Backdoor," IEEE Software, vol. 41, no. 5, 2024.
[11] C. Lamb and S. Zacchiroli, "Reproducible Builds: Increasing the Integrity of Software Supply Chains," IEEE Software, vol. 39, no. 2, pp. 62–70, Mar.–Apr. 2022.
[12] M. Souppaya, K. Scarfone, and D. Dodson, "Secure Software Development Framework (SSDF) Version 1.1," NIST Special Publication 800-218, Feb. 2022.
