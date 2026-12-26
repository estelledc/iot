---
schema_version: '1.0'
id: tee-edge-computing
title: TEE与边缘计算安全：硬件隔离的信任锚
layer: 6
content_type: technical_analysis
difficulty: advanced
reading_time: 24
prerequisites:
  - secure-boot-root-of-trust
  - arm-trustzone-iot-security
  - side-channel-attack-defense
tags:
- TEE
- TrustZone
- SGX
- TDX
- Keystone
- 机密计算
- 远程证明
---
# TEE与边缘计算安全：硬件隔离的信任锚

边缘网关与智能传感器往往运行着数十万至数千万行代码的复杂协议栈、Linux 内核、容器守护进程与第三方应用。只要网络服务中爆出一个内存破坏漏洞或远程命令注入，攻击者就能提权拿到宿主操作系统的 `root` 权限。在“操作系统与虚拟机监控器（Hypervisor）本身已不可信”的严酷前提下，如果设备私钥、车联假名证书或核心专有 AI 模型权重以明文躺在同一片普通物理内存中，`root` 进程只需一行 `dd if=/dev/mem` 即可将其洗劫一空。

**可信执行环境（Trusted Execution Environment, TEE）** 通过 CPU 微架构与片上总线内存控制器的硬件级强制访问控制，将一小块敏感代码与数据（如密码签名服务、安全 OTA 验签或机密模型解密推理）圈入与宿主 OS 物理隔离的执行域，将**可信计算基（Trusted Computing Base, TCB）**从数千万行通用 OS 缩减至数千至数万行受严格审计的安全固件，并支持通过**远程证明（Remote Attestation）**向云端密码学证实“当前飞地内运行的确实是未经篡改的正版度量二进制”[5][11]。

## 一、四类主流边缘与终端 TEE 的硬件隔离微架构拆解

从百 KB 级微控制器（MCU）到多核边缘服务器，硬件隔离原语在总线位、页表加密与世界切换延迟上存在数量级差异：

```
[A] ARM TrustZone-M (Cortex-M33/M55 MCU)          [B] ARM TrustZone-A (Cortex-A 边缘网关)
  ┌───────────────────┐  ┌───────────────────┐      ┌─────────────────┐    ┌─────────────────┐
  │ Non-Secure World  │  │   Secure World    │      │  Normal World   │    │  Secure World   │
  │ FreeRTOS + TCP/IP │  │ TF-M · 密钥/加解密│      │ EL0 App/EL1 Linux│   │ S-EL0 TA/OP-TEE │
  └─────────┬─────────┘  └─────────▲─────────┘      └────────┬────────┘    └────────▲────────┘
            │ 直接硬件函数调用     │                         │ SMC 陷入 EL3 Monitor │
            └──► NSC (SG 指令跳板) ┘                         └────► ATF (EL3) ──────┘
  [硬件强制: SAU/IDAU 地址比较 + AHB 总线 HNONSEC]   [硬件强制: AXI 总线 NS 位 + TZASC DRAM 分区]
```

### 1. ARM TrustZone-M（Armv8-M：Cortex-M23 / M33 / M55 / M85）
专为无 MMU 的低功耗微控制器设计（典型如 STM32H5/U5、Nordic nRF5340、NXP LPC55S6x），**不设高开销的异常监控层**：
- **地址划分原语**：由芯片出厂固化的 **IDAU（Implementation Defined Attribution Unit）** 与安全启动代码配置的 **SAU（Security Attribution Unit，通常支持 8 个可配置物理地址段）** 在单周期内判定每次访存地址属于安全区（S）、非安全区（NS）还是**非安全可调用跳板区（Non-Secure Callable, NSC）**；片上外设（DMA、SPI、Crypto 引擎）与 SRAM 块同步由 MPC/PPC 控制器按 AHB/AXI 总线 `HNONSEC` 信号做硬件拦截。
- **跨世界切换延迟**：普通世界调用安全 API 时，无需触发软中断陷入更高特权级，只需跳转到 NSC 区第一条强制为 `SG`（Secure Gateway）的指令即可切入安全态，返回时执行 `BXNS`（硬件自动擦除或压栈保护安全寄存器防泄露）——**单次跨世界调用仅消耗约 $20\text{--}60$ 个时钟周期**（在 $160\text{ MHz}$ 主频下不到 $0.4\text{ }\mu\text{s}$），参考开源固件 **TF-M（Trusted Firmware-M）** 最小配置 Flash 占用可压至 **$32\text{--}64\text{ KB}$**。

### 2. ARM TrustZone-A 与 Armv9 CCA（Cortex-A 边缘网关）
面向带 MMU 的应用处理器（如树莓派 CM4、NXP i.MX8M、车规 S32G）：
- **双世界切换**：普通世界 Linux（EL1）执行 `SMC`（Secure Monitor Call）指令陷入最高特权级 **EL3 安全监控器（TF-A）**，保存完整通用与浮点上下文后切入安全世界 **S-EL1（OP-TEE OS）** 及用户态受信任应用（TA，遵循 GlobalPlatform TEE Internal Core API v1.3.1[12]），由 **TZASC（TrustZone Address Space Controller）** 在物理 DRAM 控制器侧阻断 NS 主设备（含未授权 GPU/DMA）读写安全内存。单次完整往返切换（Linux 用户态 $\to$ 内核驱动 $\to$ EL3 $\to$ OP-TEE TA $\to$ 返回）通常消耗 **$3{,}000\text{--}15{,}000$ 个 CPU 周期**（数微秒至十余微秒）。
- **Armv9 CCA（Confidential Compute Architecture）**[9]：解决传统 TrustZone“所有安全应用挤在单一 Secure World、且只能分两个世界”的瓶颈，引入动态 **Realm World** 与粒度页保护表（GPT），支持边缘多租户容器/VM 动态创建互不信任的机密飞地。

### 3. Intel SGX / TDX（x86 高算力工控与边缘微数据中心）
- **SGX（进程级飞地 Enclave）**[2]：甚至不信任 BIOS、OS 与 Hypervisor，甚至防御针对主板 DDR 总线的冷启动/逻辑分析仪物理窃听——CPU 片内集成**内存加密引擎（MEE）**，数据一旦离开 LLC 缓存写入 DRAM 即按地址微调 AES 加密（早期客户端 SGX 受限于 $128/256\text{ MB}$ EPC 容量且已从消费级酷睿退场；至强 Xeon Scalable 服务器级 SGX 支持百 GB 级加密内存，但脱离了 AES-GCM 完整性树改用 AES-XTS 加密）。代价是必须拆分重构应用代码（ECALL/OCALL 跨界约 **$8{,}000\text{--}20{,}000$ 周期**，且在飞地内无法直接发起 `syscall`）。
- **TDX（虚拟机级机密计算）**[4]：以整台虚拟机（Trust Domain）为隔离粒度，借助 SEAM 模块与按 VM 独立密钥的内存加密，无需重写存量边缘 AI 容器业务代码即可实现宿主机 `root` 隔离（高端边缘 AI 场景还可结合 NVIDIA Hopper H100 PCIe/NVLink 硬件机密 GPU 延伸隔离边界[8]）。

### 4. RISC-V Keystone（开源可裁剪软硬协同 TEE）
Lee 等人在 EuroSys 2020 提出的 **Keystone**[3] 无需专用闭源内存加密硬件，直接复用标准 RISC-V 特权架构中的 **PMP（Physical Memory Protection）寄存器** 与运行在最高特权级 **M-mode 的开源安全监控器（Sanctum/Keystone SM）** 动态划分飞地与页表隔离，安全监控器核心 TCB 代码量仅约 **$< 10{,}000$ 行 C/汇编**，极易做形式化验证与定制裁剪。

| 架构对比维度 | TrustZone-M (Cortex-M33) | TrustZone-A + OP-TEE | Intel SGX / TDX (Xeon) | RISC-V Keystone |
| --- | --- | --- | --- | --- |
| **硬件强制原语** | SAU/IDAU + 总线 NS 位 | AXI NS 位 + TZASC | 页表检查 + **DRAM 硬件加密** | M-mode PMP 物理内存保护 |
| **DRAM 物理探针防护** | 无（片内 SRAM 无需走外总线） | **默认无**（外挂 DDR 走明文） | **有**（AES-XTS / MEE） | 默认无（依赖片上或外加引擎） |
| **单次跨界切换代价** | $\sim 20\text{--}60$ 周期（亚微秒） | $\sim 3\text{k--}15\text{k}$ 周期（微秒级） | SGX ECALL $\sim 8\text{k--}20\text{k}$ 周期 | $\sim 5\text{k--}15\text{k}$ 周期 |
| **隔离实例拓扑** | 单一安全固件域 | 单一安全 OS + 多隔离 TA | 多独立 Enclave / 多机密 VM | 多动态 Enclave |
| **核心安全固件 TCB** | TF-M $\sim 32\text{--}128\text{ KB}$ | TF-A + OP-TEE $\sim 256\text{--}512\text{ KB}$ | CPU 微码 + 签名飞地库 | M-mode SM $< 10\text{k}$ LoC |

## 二、定量工程账本：边缘 AI 逐层跨界调用 vs 整块安全内存推理

许多边缘团队在保护专有视觉模型权重时，为了省安全世界内存，设计出“模型每一层卷积/注意力都从 Linux 普通世界 `ioctl` 调一次 OP-TEE / SGX 飞地算完再拷回”的错误架构。算一笔真实的切换与拷贝时间账：

设边缘网关运行一个 $L = 60$ 层的轻量视觉/时序网络，主频 $f_{\text{cpu}} = 2.0\text{ GHz}$，每层跨世界交互需执行 $1$ 次往返切换（设含驱动陷入与缓存冲刷共 $12{,}000$ 周期 $= 6\text{ }\mu\text{s}$），且每层需在非安全共享内存（Shared Memory）与飞地私有安全内存之间双向校验并拷贝 $1\text{ MB}$ 中间激活张量（防 TOCTOU 双重读取攻击必须先拷入私有区再计算！设内存有效拷贝带宽为 $8\text{ GB/s}$）：

1. **逐层跨界切分开销**：
   - $60$ 次跨界切换纯系统税：$60 \times 6\text{ }\mu\text{s} = 0.36\text{ ms}$；
   - $60$ 层双向防御性内存深拷贝（共 $2 \times 60 = 120\text{ MB}$）：$\frac{120\text{ MB}}{8192\text{ MB/s}} \approx \mathbf{14.65\text{ ms}}$；
   - 还会彻底打断 NPU/GPU 的算子融合流水线（因为大多数廉价边缘 SoC 的 NPU 并未接入 TZASC 安全世界动态切换，迫使安全层退回 CPU 软算，推理延迟直接从 $15\text{ ms}$ 暴涨至数百毫秒）！
2. **正确工程切分准则**[10]：
   - 若 SoC 的 NPU 支持 TZASC 安全 DMA 隔离，应分配一块连续安全 CMA 物理内存，**一次 SMC 跨界传入加密输入帧，在安全世界内部一口气跑完全部 $60$ 层后仅传出几十字节分类/控制结果**（深拷贝骤降至 $< 1\text{ MB}$，切换税仅 $6\text{ }\mu\text{s}$）；
   - 若 NPU 仅位于普通世界且只需保护模型知识产权（或仅末端分类头含商业敏感阈值），则将主干特征提取留在普通世界 NPU，仅将轻量级密钥管理、许可证远程证明及末端几层个性化权重放入 TEE（同时防范中间特征反演攻击）。

## 三、遵循 IETF RATS (RFC 9334) 的远程证明协议流

光有本地硬件隔离还不够：云端密钥管理系统（KMS）在把解密密钥发给远端车间网关前，如何确认对端不是攻击者用 Python 脚本伪造的假飞地？必须执行**远程证明（Remote Attestation，标准角色架构见 IETF RFC 9334 RATS）**[11]：

```
边缘设备 Attester (TEE + 硬件信任根)           验证服务 Verifier               密钥/业务方 Relying Party
  │ 1. 启动时度量飞地代码哈希 H = SHA256(Code)     │                                  │
  │◄─────────────── 2. 下发随机挑战 Nonce (防重放) ───────────────────────────────────┤
  │ 3. 硬件派生证明私钥 sk_att 对                  │                                  │
  │    Evidence = (H || Config || Nonce || PK_eph) │                                  │
  │    签名并附芯片出厂证书链 ────────────────────►│ 4. 校验芯片厂商根证 + 比对黄金度量值│
  │                                                │─── 5. 签发短期 Attestation Result►│
  │◄─────────────── 6. 用飞地临时公钥 PK_eph 加密下发模型解密密钥 K_model ────────────┤
```

关键密码学绑定在于第 3 步与第 6 步：证明报告 `Evidence` 的载荷中必须嵌入飞地在私有安全内存内刚生成的临时公钥 $\text{PK}_{\text{eph}}$（或其哈希 $\text{SHA256}(\text{PK}_{\text{eph}})$）。这样即使宿主 Linux `root` 拦截了所有网卡流量，也因为拿不到飞地内的临时私钥 $\text{sk}_{\text{eph}}$ 而无法解开第 6 步下发的业务密钥 $K_{\text{model}}$。

## 四、真实攻击面与工程失效边界

把“放进 TEE”等同于“绝对安全”是严重的架构失职[5][6]：

1. **微架构与页错误侧信道彻底穿透内存隔离**：SGX 与 TrustZone 虽然阻断了普通世界直接 `LDR` 读取飞地地址，但双方**共享同一颗物理 CPU 核心的 L1/L2/LLC 缓存、分支预测器与页表机制**。恶意宿主机 OS（在 SGX 威胁模型下完全掌控页表）可主动撤销飞地代码页的 `Present` 位制造受控缺页中断（Controlled-Channel Attack），以 $4\text{ KB}$ 页粒度追踪飞地执行分支；Foreshadow、SGX-Step 与缓存 Prime+Probe 更能在不破译内存加密的情况下提取飞地内的非固定时间 RSA/AES 密钥[6]。因此飞地内密码与敏感分支代码**必须严格按常量时间（Constant-Time）编写**。
2. **TrustZone 外挂 DRAM 明文暴露面**：绝大多数 ARM Cortex-A 嵌入式 SoC 的 TZASC **只做地址权限过滤，不对片外 DDR 总线加密**！如果攻击者能拆开网关外壳，在 DDR 颗粒引脚上挂接高频逻辑分析仪或实施冷启动残余电荷提取，TrustZone 安全世界落在片外 DRAM 里的数据仍是明文（高敏根密钥在 Cortex-A 上应锁定在片内 OCRAM / Secure SRAM 或外挂独立 SE 中）。
3. **密封存储（Sealed Storage）重放回滚攻击**：TEE 将状态加密落盘交给普通世界文件系统保管时，恶意 OS 可将加密文件偷偷替换回昨天保存的旧密文文件（例如把“剩余试用次数 $= 100$”的合法旧密文覆盖回“剩余次数 $= 0$”的新密文）。防回滚必须将密封密钥或元数据绑定到 **RPMB（eMMC 重放保护内存块，带 HMAC 鉴权硬件单调计数器）** 或独立安全芯片内的防掉电单调计数器。

## 参考文献

[1] Arm Limited, *Armv8-M Architecture Reference Manual* (TrustZone for Armv8-M / SAU & IDAU Specification), Arm DDI 0553B.w, 2023.
[2] V. Costan and S. Devadas, "Intel SGX Explained," IACR Cryptology ePrint Archive, Paper 2016/086, 2016.
[3] D. Lee, D. Kohlbrenner, S. Shinde, K. Asanović, and D. Song, "Keystone: An Open Framework for Architecting Trusted Execution Environments," Proc. 15th European Conf. Computer Systems (EuroSys), 2020, Art. 38, pp. 1–16.
[4] Intel Corporation, "Intel Trust Domain Extensions (Intel TDX) Module Base Architecture Specification," Document 348549-004US, 2024.
[5] M. Sabt, M. Achemlal, and A. Bouabdallah, "Trusted Execution Environment: What It Is, and What It Is Not," Proc. IEEE TrustCom/BigDataSE/ISPA, vol. 1, 2015, pp. 57–64.
[6] J. Van Bulck et al., "A Tale of Two Worlds: Assessing the Vulnerability of Enclave Shielding Runtimes," Proc. ACM SIGSAC Conf. Computer and Communications Security (CCS), 2019, pp. 1741–1758.
[7] S. Pinto and N. Santos, "Demystifying Arm TrustZone: A Comprehensive Survey," ACM Computing Surveys, vol. 51, no. 6, Art. 130, pp. 1–36, Jan. 2019.
[8] NVIDIA Corporation, "NVIDIA H100 Tensor Core GPU Confidential Computing Architecture Whitepaper," Technical Brief, 2023.
[9] X. Li et al., "Design and Verification of the Arm Confidential Compute Architecture," Proc. 16th USENIX Symp. Operating Systems Design and Implementation (OSDI), 2022, pp. 465–484.
[10] F. Mo et al., "PPFL: Privacy-Preserving Federated Learning with Trusted Execution Environments," Proc. 19th Annu. Int. Conf. Mobile Systems, Applications, and Services (MobiSys), 2021, pp. 94–108.
[11] H. Birkholz, D. Thaler, M. Richardson, N. Smith, and W. Pan, "Remote ATtestation procedureS (RATS) Architecture," IETF RFC 9334, Jan. 2023.
[12] GlobalPlatform, "TEE Internal Core API Specification," Version 1.3.1, GPD_SPE_010, Jul. 2021.
