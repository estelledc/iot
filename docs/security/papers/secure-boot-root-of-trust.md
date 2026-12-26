---
schema_version: '1.0'
id: secure-boot-root-of-trust
title: 安全启动链与 Root of Trust
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - firmware-security
  - ota-secure-update
tags:
- 安全启动
- Root of Trust
- TPM
- MCUboot
- SBSFU
- 防回滚
- 信任链
- 安全元件
---
# 安全启动链与 Root of Trust

无论设备运行时配置了多强壮的 TLS 加密、防火墙或 TEE 飞地，如果攻击者能够通过未设防的本地固件升级包、SPI 闪存编程器或引导加载程序（Bootloader）环境变量注入，在操作系统内核启动**之前**篡改了底层启动镜像，所有上层安全策略都会在第一条恶意指令取得最高特权级时灰飞烟灭。

**安全启动（Secure Boot）** 的本质是一条严格的数学归纳法信任传递链：归纳起点是物理上绝对不可被软件改写的**硬件信任根（Hardware Root of Trust, RoT）**；归纳步骤是**第 $i$ 级代码在把 CPU 指令指针（PC）移交给第 $i+1$ 级镜像之前，必须先用锚定在上一级的公钥验证第 $i+1$ 级镜像的密码学数字签名与单调防回滚版本号**[1][12]。

## 一、多级信任传递架构与硬件信任根原语

无论是运行裸机/RTOS 的微控制器，还是运行嵌入式 Linux 的多核边缘网关，上电后的控制流都遵循自底向上的单向验签门禁：

```
[芯片物理不可变层]                               [可更新 Flash / eMMC 存储层]
┌──────────────────────────────┐    1. 读公钥   ┌───────────────────────────────┐
│ Mask Boot ROM (固化于硅掩膜)  │◄───────────────│ OTP / eFuse 熔丝区             │
│  • 硬件 SHA / ECC / RSA 引擎 │                │  • SHA256(PK_root) 根公钥哈希  │
└──────────────┬───────────────┘                │  • JTAG 锁定位 · 防回滚单调熔丝│
               │ 2. 校验签名与防回滚计数        └───────────────────────────────┘
               ▼
┌──────────────────────────────┐  3. 验签加载   ┌───────────────────────────────┐
│ Stage 1: 一级安全引导         │──────────────►│ Stage 2/3: OS 内核与根文件系统 │
│ (MCUboot / TF-A BL2)         │                │ • MCU: 签名 App Slot A        │
│ • 初始化时钟/DRAM/安全防火墙 │                │ • Linux: FIT Image + dm-verity│
└──────────────────────────────┘                └───────────────────────────────┘
```

注意图中的一个关键工程细节：为什么一次性可编程熔丝（OTP / eFuse）里烧写的往往不是整把公钥，而是 **`SHA-256(PK_root)`（仅 $256\text{ bits} = 32\text{ Bytes}$）**？
- 片上高可靠性反熔丝（Anti-fuse / eFuse）硅面积极其昂贵（通常整颗 SoC 仅提供几百至几千比特用户熔丝区）。若直接烧写一把 RSA-3072 公钥需消耗 $3072\text{ bits}$，若未来迁移至后量子签名 ML-DSA-65 公钥更需 $1952\text{ Bytes} = 15{,}616\text{ bits}$，根本装不下！
- 工程标准做法是将完整根公钥 `PK_root` 随镜像头部一起放在普通大容量 Flash 中；Boot ROM 上电后先对 Flash 里的 `PK_root` 算一次 `SHA-256`，与 eFuse 里的 $256\text{-bit}$ 摘要逐位比对一致后，再用该 `PK_root` 验证镜像头的数字签名——用 $32\text{ B}$ 熔丝实现了对任意长度公钥算法的密码敏捷性锚定。

### 两类启动保证的严格区分：Verified Boot vs Measured Boot

| 技术维度 | 验证启动（Verified Boot / Enforcing） | 度量启动（Measured Boot / Attesting） |
| --- | --- | --- |
| **验签/度量失败动作** | **硬阻断**：立即中止跳转，回退备用 A/B 槽或进入安全故障停机态 | **不强制阻断启动**：将每一级的实际哈希链式扩展锁入硬件寄存器 |
| **核心密码学运算** | 公钥验签 $\text{Verify}_{\text{PK}}(H(\text{Image}), \sigma) \stackrel{?}{=} 1$ | **TPM 2.0 PCR 不可逆扩展**[3]：$\text{PCR}_{\text{new}} \leftarrow \text{SHA256}(\text{PCR}_{\text{old}} \mathbin{\Vert} H(\text{Image}))$ |
| **防篡改机制** | 恶意固件根本拿不到 CPU 执行权 | 恶意 OS 即使跑起来，也无法伪造或回退已被污染的 PCR 值（因为 TPM 只开放 `PCR_Extend` 指令，禁止任意覆写 `PCR_Write`），因而在解封磁盘密钥（TPM Unseal）或向云端远程证明时立刻露馅 |
| **典型工程组合** | MCUboot[4]、STM32 SBSFU[2]、Android AVB 2.0[8]、UEFI Secure Boot | 边缘服务器/工控网关常采用 **Verified + Measured 双重叠加**（先验签放行，再写 TPM 2.0 PCR 供零信任入网证明） |

## 二、定量启动时延账本：汽车与工业节点的毫秒级冷启动死线

安全启动绝不是“直接挑最长的密钥签上去就行”。在汽车 CAN 总线 ECU（行业规范常要求上电后 **$\le 50\text{--}100\text{ ms}$** 内必须回复首帧网络管理报文）或工业断电快恢复 PLC 中，**纯软件验签足以直接导致启动超时违约**！

算一笔主频 $f_{\text{cpu}} = 80\text{ MHz}$ 的典型 32 位微控制器（Cortex-M4 / M33）验证一包 $M = 512\text{ KB}$ 应用固件的真实冷启动密码耗时账：
验证分两步——① 遍历读取全部 $512\text{ KB}$ Flash 计算 `SHA-256` 镜像摘要；② 对 $32\text{ B}$ 摘要执行一次公钥数字签名验证：

1. **方案甲：无硬件密码加速器（纯软件 C/汇编实现，如 `mbedTLS` / `tinycrypt`）**：
    - 软件 `SHA-256`（约 $18\text{ cycles/Byte}$）：$512 \times 1024 \times 18 \approx 9.44 \times 10^6\text{ cycles} \implies \frac{9.44\text{ M}}{80\text{ MHz}} \approx \mathbf{118.0\text{ ms}}$；
    - 软件 `ECDSA-P256` 验签（双标量乘 $u_1 G + u_2 Q$，约 $6.5 \times 10^6\text{ cycles}$）：$\frac{6.5\text{ M}}{80\text{ MHz}} \approx \mathbf{81.3\text{ ms}}$（若改用 `Ed25519` 约 $35\text{ ms}$；若用 `RSA-2048` 公钥指数 $e = 65537$ 仅需 $17$ 次模乘，软件验签反而只需约 **$6\text{--}10\text{ ms}$**！）；
    - **总验签延迟**：纯软件 `SHA-256 + ECDSA-P256` 高达 **$199.3\text{ ms}$**，直接突破 $100\text{ ms}$ 车载冷启动红线！
2. **方案乙：片上 DMA + 硬件 SHA 引擎 + 硬件 PKA（公钥加速器）**：
    - DMA 直喂硬件 `SHA-256`（吞吐受限于片上 Flash 总线带宽，约 $2\text{ cycles/Byte}$）：$\approx \mathbf{13.1\text{ ms}}$；
    - 硬件 PKA 协处理器 `ECDSA-P256` 验签：$\approx \mathbf{3.5\text{ ms}}$；
    - **总验签延迟压降至 $\mathbf{16.6\text{ ms}}$**（若搭配外置 I2C 安全芯片如 ATECC608B[5]，注意 $400\text{ kHz}$ I2C 总线传数据极慢，必须由 MCU 本地算完 $512\text{ KB}$ 的 `SHA-256`，仅把 $32\text{ B}$ 摘要和 $64\text{ B}$ 签名发过 I2C 让安全芯片验签，否则传 $512\text{ KB}$ 过 I2C 就要耗时十几秒！）。

## 三、MCUboot 镜像头结构、三级密钥分层与防回滚（Anti-Rollback）

开源标准引导加载器 **MCUboot**[4] 将每个应用槽位（Slot）封装为确定性的二进制结构：`[32B Header] + [Protected TLVs] + [Firmware Payload] + [Unprotected Signature TLVs]`：

1. **防降级（Anti-Rollback）硬件单调计数器**：
    假如厂商在固件 `v1.2` 中修复了一个高危远程溢出漏洞并签发新包，但攻击者手里保存着一年前由**同一把厂商合法私钥**签过名的 `v1.0` 正版旧固件包！如果没有防回滚机制，攻击者先把合法 `v1.0` 刷回设备（数字签名 100% 校验通过！），紧接着就能用公开的 `v1.0` 漏洞接管设备。
    - **硬件强制绑定**：镜像受保护 TLV 中携带安全版本号 `sec_cnt`（仅在修复安全漏洞时递增，普通功能小修补不递增以节省熔丝）。每当新固件 `v1.2`（`sec_cnt = 4`）通过试启动自检调用 `boot_set_confirmed()` 后，安全世界将片上 OTP 熔丝位温度计码烧写推进至第 4 位（`0b00001111`），或递增 RPMB/SE 内的防篡改单调计数器 $C_{\text{hw}} \leftarrow 4$。此后 Bootloader 强制校验：

        $$\text{Image.sec\_cnt} \ge C_{\text{hw}}$$

        任何 `sec_cnt < 4` 的正版历史签名包在验签通过后仍会被版本门禁直接拒之门外[4][12]。
2. **根密钥离线与次级签名密钥吊销**：
    eFuse 一旦烧死 `SHA256(PK_root)` 即终身不可更改。若 CI 构建服务器直接拿 `SK_root` 签每日固件，一旦服务器被入侵整批百万台硬件永久作废。工业级 PKI 必须将 `SK_root` 锁在物理离线金库 HSM 中，仅用于签发 $1\text{--}2$ 年有效期的**中级固件签名证书 `Cert_fw`**，并在 eFuse 预留 $4\text{--}8\text{ bit}$ **密钥吊销位掩码（Key Revocation Bitmask）**：一旦某把在线签名密钥疑似泄露，立即通过离线根签发启用下一号槽位证书的应急升级包，现场熔断旧证书编号位。

## 四、高频致命失效边界（为什么开了 Secure Boot 仍被一击打穿？）

1. **TOCTOU（检查时间与使用时间差）双重读取漏洞**：在外挂 QSPI Flash + 应用处理器的架构中，如果 Boot ROM 在片外 QSPI Flash 上**原地流式读取一遍做哈希验签**，验签通过后再**重新从外挂 QSPI Flash 读取第二遍加载进内部 SRAM 执行**——物理攻击者只需在 QSPI 引脚上并联一颗低成本 FPGA 模拟器：第一遍验签读时喂给芯片合法的正版签名固件，一检测到验签完成进入第二遍执行读，毫秒级切换喂入恶意代码！**铁律：必须先将待验镜像一次性拷入外部无法篡改的片内私有 SRAM/受保护 DRAM，对内存中的副本验签通过后直接从该内存跳转执行（Copy-then-Verify-in-RAM）**。
2. **电压/电磁故障注入（Fault Injection / Glitching）跳过判等分支**：在 `if (verify_sig(...) == 0) jump_to_app();` 的单点判断处，攻击者在验签返回比较的纳秒级时间窗内对 MCU `VCORE` 引脚施加一个亚微秒级欠压毛刺，可能令 CPU 跳过 `BNE` 条件跳转指令直接落入启动分支。高安全 Boot ROM 必须采用**冗余双校验、复杂非平凡魔数返回值（如成功返回 `0x5A3C96E1` 而非 `0`/`1`）、随机循环指令抖动以及硬件欠压毛刺检测器（Glitch Detector）**。
3. **只验内核不锁根文件系统与调试口**：许多嵌入式 Linux 项目用 U-Boot FIT Image 验签了 `zImage` 内核，却把根文件系统做成未校验的读写 `ext4` 分区，或量产时忘记烧断 JTAG/SWD 读出保护熔丝（如 STM32 RDP Level 2）及关闭 U-Boot 串口 `bootdelay` 中断按键——攻击者短接串口按回车改一行 `bootargs init=/bin/sh` 或直接挂载篡改 `/etc/init.d`，整条安全启动链当场沦为摆设（只读 SquashFS 必须配合内核 **dm-verity Merkle 哈希树**逐 $4\text{ KB}$ 块动态校验才能把信任链闭环延伸到用户态[8]）。

## 参考文献

[1] Arm Limited, "Platform Security Architecture (PSA) Firmware Framework and Trusted Boot Specification," Arm DEN0063 / PSA Certified Level 2 & 3 Guidelines, 2023.
[2] STMicroelectronics, "Getting Started with STM32CubeExpansion SBSFU (Secure Boot and Secure Firmware Update)," User Manual UM2262, Rev. 6, 2023.
[3] Trusted Computing Group (TCG), *Trusted Platform Module Library Specification, Family "2.0", Level 00, Revision 01.59*, Nov. 2019.
[4] MCUboot Project, "MCUboot Design and Image Format Specification," Linux Foundation / Juul Labs Open Source Documentation, v2.1.0, 2024.
[5] Microchip Technology Inc., "ATECC608B CryptoAuthentication Device Complete Datasheet," DS40002237B, 2021.
[6] Infineon Technologies, "OPTIGA Trust M V3 Security Solution Reference Manual," Rev. 1.4, 2023.
[7] NXP Semiconductors, "EdgeLock SE050: Plug & Trust Secure Element Product Data Sheet," Rev. 3.4, 2022.
[8] Android Open Source Project (AOSP), "Android Verified Boot 2.0 (AVB) & dm-verity Design Specification," Google, 2023.
[9] K. Eldefrawy, G. Tsudik, A. Francillon, and D. Perito, "SMART: Secure and Minimal Architecture for (Establishing Dynamic) Root of Trust," Proc. 19th Annu. Network and Distributed System Security Symp. (NDSS), 2012, pp. 1–15.
[10] N. Timmers, A. Spruyt, and M. Witteman, "Controlling PC on ARM Using Fault Injection," Proc. Workshop Fault Diagnosis and Tolerance in Cryptography (FDTC), IEEE, 2016, pp. 25–35.
[11] GlobalPlatform, "Root of Trust Definitions and Requirements," Version 1.1, GPC_SPE_101, May 2020.
[12] A. Regenscheid, "Platform Firmware Resiliency Guidelines," NIST Special Publication 800-193, National Institute of Standards and Technology, May 2018.
