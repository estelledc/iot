---
schema_version: '1.0'
id: mcu-boot-process-secure-boot
title: MCU启动流程与安全启动链实现
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - bootloader-design-embedded
  - mcu-memory-map-flash-ram
tags:
  - Secure Boot
  - Bootloader
  - OTP
  - ECDSA
  - MCUboot
  - 反回滚
  - 信任根
---
# MCU启动流程与安全启动链实现

把一台带有 Wi-Fi 或蜂窝 OTA 升级能力的工业门锁、充电桩或智能电表部署到无人看守的野外后，如果主控 MCU 上电就盲目直接执行 Flash 里的应用程序：攻击者只需拆开外壳接上 SWD/JTAG 调试口（或者在空中劫持未验签的 OTA 固件包），就能往 Flash 里刷入篡改后的恶意固件——偷取设备私钥、伪造电表读数甚至把几十万台设备变成僵尸网络。

**安全启动（Secure Boot）** 的核心思想是**建立不可篡改的硬件信任根（Root of Trust, RoT），在每一级代码拿到 CPU 控制权之前，用非对称密码学数字签名核验其完整性和合法发布者身份**；只有验签通过才允许跳转执行，同时借助一次性可编程熔丝（OTP / eFuse）中的单调安全版本号彻底封堵“拿旧版本已知漏洞固件降级覆盖”的回滚攻击[1][2][3]。

---

## 1. Cortex-M 上电复位到 `main()` 的精确硬件时序

在谈安全验签前，必须先看清 ARM Cortex-M 内核[1]从电源稳定释放复位信号（`NRST` 拉高）后的前 6 步硬件原子动作：

1. **硬件自动取主栈指针（MSP）**：内核不执行任何指令，直接通过硬件总线从复位基址（通常 `0x0000_0000` 映射到内部 Flash `0x0800_0000` 或芯片出厂固化的掩膜 Boot ROM）读取前 $4$ 字节装入 `MSP`；
2. **硬件取复位向量（Reset_Handler）**：读取偏移 `+0x04` 处的 $4$ 字节地址装入程序计数器 `PC`（最低位 `LSB = 1` 表示 Thumb 状态）；
3. **启动汇编初始化内存段**：`Reset_Handler` 把初始化全局变量（`.data` 段）从 Flash 加载地址（LMA）逐字拷贝到 SRAM 运行地址（VMA），并将未初始化全局变量区（`.bss` 段）清零；
4. **时钟与 FPU 初始化**：执行 `SystemInit()` 配置 PLL 倍频与 Flash 等待周期（Wait States）；
5. **进入 C 运行时与 `main()`**：若使用 Bootloader，则在跳往 App 前必须关闭全部外设中断、重置 `MSP`、并**改写系统控制块的中断向量表偏移寄存器 `SCB->VTOR = APP_BASE_ADDR`**（忘记重定位 `VTOR` 是跳转后一触发中断就 HardFault 死机的头号元凶！）。

---

## 2. 逐级密码学信任链（Chain of Trust）与反回滚机制

```text
  [Stage 0: 硬件不可变信任根 RoT]
   片内只读掩膜 Boot ROM + OTP/eFuse 熔丝 (烧录公钥哈希 SHA-256(PubKey) + 禁用 SWD/JTAG)
         │  ① 计算 Stage 1 哈希并验证 ECDSA-P256 / Ed25519 签名
         ▼  ② 核对镜像安全版本号 V_img >= OTP 单调计数器 V_otp
  [Stage 1: 不可变/受保护安全引导程序 (如 MCUboot / STM32 SBSFU)]
         │  ① 校验 Active App 镜像 TLV 尾部 ECDSA 签名与 SHA-256 摘要
         ▼  ② 校验通过 → 锁死保护区 (MPU/HDP/TrustZone) → 重定位 VTOR 跳转 App
  [Stage 2: 业务应用固件 (FreeRTOS / Zephyr Application)]
```

### 2.1 三大核心安全部件缺一不可

1. **公钥哈希烧录进 OTP / eFuse（绝不能存放在普通可擦写 Flash！）**：如果校验签名用的公钥本身存在可擦写的普通 Flash 里，攻击者直接把“恶意固件 + 自己的假公钥”打包一起刷进去就能 $100\%$ 绕过验签！量产烧录时必须把签名公钥（或其 $32\text{ Bytes}$ SHA-256 摘要，如 ESP32-S3 Secure Boot V2[4]）永久烧熔进只能写一次的 **eFuse / OTP** 区域（烧断后物理不可逆改写），而对应的**签名私钥**永远锁在公司离线硬件安全模块（HSM）内，绝不出现在任何设备或开发者笔记本上。
2. **硬件反回滚计数器（Anti-Rollback Monotonic Counter）**：假设 v1.0 固件带有正规官方签名，但后来被发现存在远程溢出漏洞，厂商发布了修复版 v2.0。若没有反回滚保护，攻击者只需把当年合法签名的旧版 v1.0 镜像重新灌回设备就能合法通过验签并利用旧漏洞提权！MCUboot 与芯片 OTP 通过**单调递增安全版本号熔丝位图**（每升一个重大安全大版本在 eFuse 中多烧熔 1 bit，如 `0x01 -> 0x03 -> 0x07`）强制拒绝任何 `image_security_counter < otp_counter` 的旧镜像[3][4]。
3. **读保护（RDP）与调试口永久封锁**：必须同步配置片上调试访问控制（如 STM32 的 RDP Level 2 永久关闭 SWD/JTAG、或带认证密钥解锁的调试门禁），并启用隐藏保护区（HDP）在跳转 App 前对 Bootloader 秘钥/上下文物理隐藏，防止应用层漏洞反向读取引导层资产[2]。

### 2.2 商用主流安全启动方案对比

| 方案名称 | 硬件信任根来源 | 默认签名算法 | 开源/生态与特点 |
|---|---|---|---|
| **MCUboot**（Zephyr / Mynewt / Nordic NCS 主力）[3] | 配合芯片片内不可变 ROM 或写保护 Flash 槽 | **ECDSA-P256**、Ed25519、RSA-2048/3072 | 完全开源（Apache-2.0），原生集成 A/B 双槽原子回滚交换与镜像加密 |
| **STM32 SBSFU / ST-iROT**[2] | STM32H5/U5/L5 内置 TrustZone + HDP + OTP | ECDSA-P256 + SHA-256（硬件 PKA/HASH 加速） | 与 ST 硬件安全生命周期状态机深度绑定，通过 PSA Certified Level 3 认证 |
| **ESP32-S3 Secure Boot V2**[4] | 片上掩膜 ROM + 4096-bit eFuse | RSA-3072-PSS / **ECDSA-P256** | 原生支持与 XTS-AES-256 外部 SPI Flash 硬件实时加解密联动，防拆芯片读明文代码 |

---

## 3. 最小可跟算例：Cortex-M4 启动验签延迟与 MCUboot 镜像头部开销账本

一台采用 **STM32L4 / nRF52840（Cortex-M4F @ $64\text{ MHz}$）** + **MCUboot**[3] 的无线传感节点，主业务应用固件大小 $S_{\text{app}} = 256\text{ KB}$（$262,144\text{ Bytes}$），选用 **SHA-256 + ECDSA-P256** 验签方案。

1. **存储空间账本（MCUboot 镜像布局）**：
   - `Image Header`（含魔数 `0x96f3b83d`、加载地址、版本号、安全计数器、镜像长度）：固定 **$32\text{ B}$**（按 Flash 写入对齐至 $512\text{ B}$）；
   - `TLV 尾部元数据区`（SHA-256 摘要 $32\text{ B}$ + 公钥哈希 $32\text{ B}$ + ECDSA-P256 DER 签名 $72\text{ B}$ + TLV 头）：合计仅约 **$160\text{ B}$**（额外 Flash 开销 $<0.1\%$！）；
   - MCUboot 引导程序本身占用独立受保护起始扇区约 **$32\sim 48\text{ KB}$**。
2. **每次冷启动验签耗时对比（纯软件 vs 硬件加密加速器）**：
   - **SHA-256 扫全量 $256\text{ KB}$ 镜像**：软件实现约 $18\text{ cycles/Byte} \implies \frac{262,144 \times 18}{64\times 10^6} = \mathbf{73.7\text{ ms}}$；开启硬件 SHA-256 DMA 引擎（约 $1.5\text{ cycles/Byte}$）骤降至 **$6.1\text{ ms}$**；
   - **ECDSA-P256 验签（1 次双标量点乘）**：纯软 mbedTLS 约 **$155\text{ ms}$**；硬件 PKA 仅 **$7.2\text{ ms}$**；
   - **总安全启动附加延迟**：纯软件约 **$229\text{ ms}$**（对工业网关/门锁完全可接受，但对要求 $<20\text{ ms}$ 从深度关机快速上电发包的超低功耗节点会多烧 $3.5\text{ mJ}$！），而带硬件加密加速器的芯片仅增加 **$13.3\text{ ms}$**（且从 `Stop/Sleep` 浅休眠唤醒不走冷复位，零验签开销）。

---

## 4. 失效边界与工程代价

1. **TOCTOU（检查时到使用时竞态）与外部非受控 SPI Flash 替换攻击**：若主控把应用代码存在外部 SPI NOR Flash 上并启用 XIP 直接运行，而安全启动只在开机时把外部 Flash 扫一遍验签通过后就直接 XIP 执行——高级物理攻击者可在验签刚通过的微秒级瞬间用夹具切换片选信号换上一颗恶意 Flash 芯片！对于外部 XIP 固件，**必须联动硬件片上实时解密（如 ESP32 XTS-AES 或 NXP BEE/OTFAD）**，或者把受检镜像完整拷贝进片内受保护 SRAM/内部 Flash 后再执行。
2. **故障注入（Voltage Glitching / EMFI）跳过 `if (verify_ok)` 分支**：仅用一行简单的 `if (ecdsa_verify() == 0) jump_to_app();` 在面对硬件毛刺注入攻击（在条件跳转指令瞬间把 `VDD` 拉低 $30\text{ ns}$ 翻转 CPU 指令流）时极其脆弱。高安全等级 Bootloader（如 MCUboot 硬化模式[3]）必须使用**非零复杂魔数双校验（如 `FIH_SUCCESS = 0x5555AA55`）、随机延时抖动与冗余复检**抗毛刺攻击。
3. **产线烧错 eFuse / 私钥丢失直接造成整批硬件永久变砖**：一旦向 eFuse 烧录了错误的公钥哈希并开启 `RDP Level 2`，该芯片将永远拒绝一切调试器和未来合法固件，彻底报废无法返修！产线烧录必须先在未锁死状态跑完一次“真验签 + 业务自检”，最后一步才执行不可逆熔丝锁死；签名私钥须建立多地离线冷备与 HSM 轮换预案（如 ESP32 V2 支持在 eFuse 预留 3 个独立公钥摘要槽，支持私钥泄露后作废旧槽启用备用公钥[4]）。

## 参考文献

[1] Arm Ltd., *Armv7-M Architecture Reference Manual (DDI 0403E)* and *Armv8-M Architecture Reference Manual (DDI 0553B)*, 2021.
[2] STMicroelectronics, *User Manual UM2262: Getting started with the X-CUBE-SBSFU STM32Cube Expansion Package (Secure Boot and Secure Firmware Update)*, Rev. 8, 2022.
[3] MCUboot Project (Linaro / Trusted Firmware), *MCUboot Design Specification & Fault Injection Hardening (FIH)*, docs.mcuboot.com, v2.0, 2023.
[4] Espressif Systems, *ESP32-S3 Technical Reference Manual & ESP-IDF Secure Boot V2 / Flash Encryption Guide*, 2023.
