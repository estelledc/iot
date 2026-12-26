---
schema_version: '1.0'
id: arm-trustzone-iot-security
title: ARM TrustZone在IoT安全隔离中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - arm-cortex-m-architecture-overview
  - secure-element-se-iot
tags:
  - TrustZone
  - TEE
  - ARMv8-M
  - SAU
  - TF-M
  - PSA
  - IoT安全
---
# ARM TrustZone在IoT安全隔离中的应用

## 1. 工程痛点：扁平地址空间 MCU 为何挡不住一次缓冲区溢出

在传统 ARMv7-M（如 Cortex-M3/M4）联网终端上，MQTT/HTTP 解析器、第三方 Wi-Fi/BLE 主机栈、RTOS 调度器与 TLS 设备私钥全部挤在同一个扁平的 4 GB 物理地址空间内。即便启用了内存保护单元（MPU），RTOS 内核或任何一个运行在特权级（Privileged）的外设中断服务程序一旦被畸形网络包触发栈溢出或任意地址读漏洞，攻击者便可直接读取片上 Flash 中存放云端认证私钥的扇区，或改写系统控制块（`SCB->VTOR`）劫持整个设备。

早期高安全终端的补救做法是在板级外挂一颗独立安全元件（Secure Element，如 ATECC608B 或 SE050），通过 I2C/SPI 总线请求硬件签名。但这带来了两笔沉重账单：一是每台设备增加 `0.35–0.90 USD` 的芯片与布板 BOM，二是 I2C 总线（400 kHz）传输数据加唤醒 SE 动辄耗时数十毫秒，且主控与 SE 之间的明文总线仍可能被逻辑分析仪嗅探重放。

ARMv8-M（Cortex-M23/M33/M55/M85）引入的 **TrustZone for ARMv8-M（简称 TrustZone-M）** 在单颗 MCU 内部用硬件门电路把 CPU 状态、栈指针、内存总线、NVIC 中断和片上外设一刀切为**安全世界（Secure, S）**与**非安全世界（Non-Secure, NS）**。非安全侧即便整个 RTOS 内核被彻底攻破（拿到 Non-Secure Privileged 最高权限），任何读取安全 Flash 密钥或篡改安全外设寄存器的总线事务都会在硬件层直接被拦截并触发 `SecureFault`[1][2]。

## 2. TrustZone-M 硬件隔离机制不跳步拆解

### 2.1 正交双世界状态机与四栈指针物理隔离

与需要安全监控模式（EL3 Monitor）中转、上下文切换高达上千周期的应用核 TrustZone-A 不同，TrustZone-M 将安全状态（Secure / Non-Secure）做成了与处理器模式（Thread / Handler）完全正交的硬件状态位，并把栈指针寄存器从 2 个倍增为 **4 个独立物理寄存器**：`MSP_S`、`PSP_S`、`MSP_NS`、`PSP_NS`（同时在 Mainline 核上为四个栈分别配备硬件栈下溢边界寄存器 `MSPLIM_S`、`PSPLIM_S`、`MSPLIM_NS`、`PSPLIM_NS`）[1][2]。

芯片上电复位后，CPU 强制从 **Secure 状态**启动，执行安全引导（Secure Boot）并配置完内存与外设边界后，通过 `BXNS` 指令降权跳入非安全应用的复位向量。

### 2.2 IDAU 与 SAU 联合判定逻辑（极易踩反的“取高安全级”铁律）

CPU 发出的每一笔取指或数据读写地址 $A$，都会并行送入两套硬件属性单元判定该地址属于 **Secure（S）**、**Non-Secure Callable（NSC，安全网关入口区）** 还是 **Non-Secure（NS）**[1]：
1. **IDAU（Implementation Defined Attribution Unit）**：芯片厂商在硅片出厂时用硬连线或总线控制器（如 STM32L5/U5 的 GTZC 全局 TrustZone 控制器）定义的地址属性映射（例如将 `0x0C00_0000` 别名段映射为安全 Flash，`0x0800_0000` 映射为非安全 Flash）。
2. **SAU（Security Attribution Unit）**：集成在 Cortex-M 内核私有外设空间（基址 `0xE000_EDD0`）的软件可编程单元，通常支持 8 个区域（Region 0–7，按 32 字节粒度对齐）。

**关键硬件判定规则（切勿写反！）**：
在 ARMv8-M 规范中，当 SAU 使能（`SAU->CTRL.ENABLE = 1`）时，**任何未命中任何已启用 SAU Region 的地址，SAU 默认将其判定为 Secure（S）**！已启用的 SAU Region 并不是用来“圈出安全区”，而是用来在默认全安全的空间上**开出 Non-Secure（`RLAR.NSC = 0`）或 Non-Secure Callable（`RLAR.NSC = 1`）窗口**！最终合并属性遵循**安全优先（Most Restrictive Wins）**原则[1]：

```text
地址 A ──┬──► [ IDAU (硅厂总线硬连线属性) ] ──┐
         │                                    ├──► 合并仲裁器: 取更高安全等级!
         └──► [ SAU  (内核 8 区域寄存器表) ] ──┘    - 任一方判为 S  ==> 最终为 S
               * 未命中任何 SAU Region ==> S        - 双方均为 NS   ==> 最终为 NS
               * 命中且 RLAR.NSC = 0  ==> NS        - SAU=NSC 且 IDAU 允许 NSC ==> 最终为 NSC
               * 命中且 RLAR.NSC = 1  ==> NSC
```

配置 SAU 区域的寄存器级 CMSIS C 代码示例（以 512 KB Flash / 256 KB SRAM 的 Cortex-M33 为例）：

```c
#include "arm_cmse.h"
#include "stm32u5xx.h"

void tz_sau_init(void) {
    /* 配置前先关闭 SAU */
    SAU->CTRL = 0U;

    /* Region 0: 0x0C03_F000 - 0x0C03_FFFF (4 KB) 设为 NSC 安全网关贴面表 (Veneer)
     * RBAR 高 27 位为 32B 对齐基址; RLAR 高 27 位为结束地址上限, Bit1=NSC, Bit0=ENABLE */
    SAU->RNR  = 0U;
    SAU->RBAR = (0x0C03F000UL & SAU_RBAR_BADDR_Msk);
    SAU->RLAR = (0x0C03FFE0UL & SAU_RLAR_LADDR_Msk) | SAU_RLAR_NSC_Msk | SAU_RLAR_ENABLE_Msk;

    /* Region 1: 0x0804_0000 - 0x0807_FFFF (256 KB) 开放给 Non-Secure 应用 Flash (NSC=0) */
    SAU->RNR  = 1U;
    SAU->RBAR = (0x08040000UL & SAU_RBAR_BADDR_Msk);
    SAU->RLAR = (0x0807FFE0UL & SAU_RLAR_LADDR_Msk) | SAU_RLAR_ENABLE_Msk;

    /* Region 2: 0x2001_0000 - 0x2003_FFFF (192 KB) 开放给 Non-Secure 应用 SRAM (NSC=0)
     * 注: 0x0C00_0000-0x0C03_EFFF (安全 Flash) 与 0x3000_0000-0x3000_FFFF (安全 SRAM)
     *     故意不放入任何 SAU Region, 由硬件默认锁定为纯 Secure (S)! */
    SAU->RNR  = 2U;
    SAU->RBAR = (0x20010000UL & SAU_RBAR_BADDR_Msk);
    SAU->RLAR = (0x2003FFE0UL & SAU_RLAR_LADDR_Msk) | SAU_RLAR_ENABLE_Msk;

    /* 使能 SAU: 此后所有未命中区域均受 Secure 硬件强隔离保护 */
    SAU->CTRL = SAU_CTRL_ENABLE_Msk;
    __DSB();
    __ISB();
}
```

### 2.3 `SG` 安全网关指令、`TT` 指针验权与防混淆代理人漏洞

非安全代码绝不能随便跳入安全代码的任意偏移地址（否则就是经典的 ROP 攻击）。硬件规定：非安全状态跳入安全世界的**唯一合法入口**，是目标地址落在 **NSC 区域**且该地址的第一条指令必须是 **`SG`（Secure Gateway，16 位机器码 `0xE97F E97F`）**。若非安全代码尝试跳转到普通 `S` 区，或跳转到 `NSC` 区中非 `SG` 指令的中间位置，CPU 硬件当场触发 `SecureFault (INVEP)`[1][2]：

```text
[Non-Secure 应用]                 [NSC 区域 Veneer]              [Secure 区域密码服务]
  BL veneer_psa_sign  ─────────►  SG   (硬件切状态 NS->S,       
                                        保存返回码并切栈)
                                  B.W  __acle_se_psa_sign ────► 1. TT 指令校验 NS 缓冲区权限
                                                                2. 立即深拷贝输入到本地 S 栈
                                                                3. 执行硬件 ECDSA 签名
  恢复 NS 执行        ◄─────────  编译器清零 R0-R3/R12/APS      4. BXNS lr (切回 NS 状态与栈)
                                  残留机密寄存器后返回  ◄──────┘
```

NSC 入口函数最致命的安全漏洞是**混淆代理人攻击（Confused Deputy）**与 **TOCTOU（检查时与使用时竞态）**：恶意非安全代码故意传入一个指向安全世界密钥区（例如 `0x3000_0100`）的伪造输出指针 `sig_out`，诱骗拥有最高权限的安全函数把签名结果覆盖写到安全内存里！因此，每一个 `__attribute__((cmse_nonsecure_entry))` 函数**必须**使用 ARMv8-M 专用的 **`TT`（Test Target）指令**（封装为 `cmse_check_address_range`）查询该指针区间对 Non-Secure 状态是否具备合法读写权限，并立刻将数据拷贝到安全栈局部变量中防止非安全侧的 DMA 或高优先级 NS 中断在中途篡改参数[2][6]：

```c
#include <arm_cmse.h>
#include <string.h>

__attribute__((cmse_nonsecure_entry))
int32_t secure_ecdsa_sign_sha256(const uint8_t *ns_hash, size_t hash_len,
                                 uint8_t *ns_sig, size_t sig_buf_len) {
    uint8_t local_hash[32];
    uint8_t local_sig[64];

    if (hash_len != 32U || sig_buf_len < 64U) {
        return -1;
    }
    /* 1. 硬件 TT 指令逐块探测: 确认整段缓冲区全部位于 Non-Secure 区且 NS 具备对应读/写权限!
     *    若攻击者传入跨越 S/NS 边界的地址或 NULL, cmse_check_address_range 直接返回 NULL */
    if (cmse_check_address_range((void *)ns_hash, 32U, CMSE_NONSECURE) == NULL) {
        return -2;
    }
    if (cmse_check_address_range((void *)ns_sig, 64U, CMSE_NONSECURE | CMSE_MPU_READWRITE) == NULL) {
        return -3;
    }

    /* 2. 防 TOCTOU 竞态: 立即深拷贝输入摘要到安全栈 (MSP_S/PSP_S), 切断非安全侧 DMA 异步篡改 */
    memcpy(local_hash, ns_hash, 32U);

    /* 3. 使用仅驻留于 Secure Flash/PKA 的设备私钥完成 P-256 签名 */
    int32_t rc = internal_pka_ecdsa_p256_sign(local_hash, local_sig);
    if (rc == 0) {
        memcpy(ns_sig, local_sig, 64U);
    }
    /* 4. 清零安全栈上的临时敏感缓冲; 编译器生成的 BXNS 尾声会自动擦除未用作返回值的通用寄存器 */
    memset(local_sig, 0, sizeof(local_sig));
    return rc;
}
```

## 3. 定量算例：跨世界调用周期开销、中断切换与 TF-M 存储税账本

### 3.1 跨界调用与跨世界中断抢占的精确周期模型

单次从非安全应用调用 NSC 安全函数再返回的纯边界切换周期开销 $C_{\text{nsc\_call}}$（不含业务函数体本身，零等待内存下以 Cortex-M33 为准）由五部分组成：

$$
C_{\text{nsc\_call}} = C_{\text{BL\_veneer}} + C_{\text{SG+B.W}} + C_{\text{TT\_check}} + C_{\text{reg\_scrub}} + C_{\text{BXNS}}
$$

逐项代入 Cortex-M33 TRM 实测指令周期[1][6]：
- $C_{\text{BL\_veneer}} = 3\text{ cycles}$（`BL` 跳转至 NSC 贴面表）；
- $C_{\text{SG+B.W}} = 3 + 2 = 5\text{ cycles}$（`SG` 验证安全状态并把 `LR` 最低位清零标记来自 NS，再跳入真实安全函数）；
- $C_{\text{TT\_check}} \approx 18\text{ cycles}$（对两个缓冲区起止地址执行两次 `TT` 指令及位掩码分支检查，每次约 9 周期）；
- $C_{\text{reg\_scrub}} = 6\text{ cycles}$（返回前编译器自动插入 `MOV` 清零 `R1–R3, R12` 及 `MSR APSR` 清除标志位，防止通过条件码侧信道泄露密钥比特）；
- $C_{\text{BXNS}} = 4\text{ cycles}$（恢复非安全状态与栈视图）。

求和得单次同步 NSC 网关往返开销：

$$
C_{\text{nsc\_call}} = 3 + 5 + 18 + 6 + 4 = 36\text{ cycles}
$$

在主频 $f_{\text{CPU}} = 110\text{ MHz}$（STM32L552）或 $160\text{ MHz}$（STM32U585）下：
- 若为 **TLS 1.3 握手阶段的 ECDSA-P256 签名**：1 次握手调用 2 次安全接口，边界耗时仅 $\frac{2 \times 36}{160\text{ MHz}} = 0.45\ \mu\text{s}$，而硬件 PKA 椭圆曲线签名本身约需 $4.2\text{ ms}$，跨界开销占比仅为 **$0.01\%$**，完全可忽略。
- 但若固件架构设计失误，把 **SPI 逐字节收发**放进安全世界，让非安全代码每发 1 字节调一次 NSC 函数传输 $N = 4096$ 字节报文，加上每次 `memcpy` 与校验共 56 周期，总额外开销暴涨为 $4096 \times 56 = 229\,376\text{ cycles}$（在 $110\text{ MHz}$ 下白白烧掉 $2.08\text{ ms}$ CPU 时间）！因此 **NSC 接口粒度必须是“整块消息摘要/整帧密文”而非字节级 I/O**。

再核算**非安全高优先级中断抢占安全世界执行**的实时性边界：当 CPU 正在 Secure 状态运算，此时归属 Non-Secure 的电机过流中断（配置 `NVIC->ITNS` 将该 IRQ 路由给 NS）触发时，为防止安全寄存器内容暴露给非安全 ISR，硬件必须把**全部安全通用寄存器（`R0–R12, LR, PC, xPSR`，共 17 个字 = 68 字节；若启用安全浮点 `FPCCR.TS=1` 且已触碰 FPU，还需压入全部 `S0–S31, FPSCR` 共 136 字节）**全部自动压入安全栈并把寄存器清零后，才跳入 NS ISR！此时最坏中断入口延迟从常规的 $12\text{ cycles}$ 拉长至：

$$
C_{\text{S}\to\text{NS\_IRQ}} = 23\text{ cycles}\ (\text{纯整数上下文}) \quad \text{或} \quad 56\text{ cycles}\ (\text{含 FPU 完整安全擦除压栈})
$$

在 $160\text{ MHz}$ 下，56 周期对应 $350\text{ ns}$——虽仍保持严格硬件确定性，但硬实时电机控制必须确认安全栈 `MSP_S` 预留了至少 `208 Bytes` 的跨界中断压栈余量！

### 3.2 TF-M（Trusted Firmware-M）双镜像 Flash / SRAM 容量预算

选用支持 TrustZone-M 的芯片时，应用工程师真正可用的 Flash 容量 $F_{\text{app}}$ 满足如下双区 OTA 约束方程：

$$
F_{\text{total}} \ge 2 \times \left( F_{\text{TF-M}} + F_{\text{NSC}} + F_{\text{app}} \right) + F_{\text{BL2}} + F_{\text{ITS/PS}}
$$

以 PSA Certified Level 2 典型量产配置（MCUboot 二级安全引导 `BL2` + TF-M Medium Profile 含 Crypto/Internal Trusted Storage/Initial Attestation + 双槽防变砖回滚升级）代入真实编译尺寸[3][5]：
- $F_{\text{BL2}} = 40\text{ KB}$，$F_{\text{ITS/PS}} = 32\text{ KB}$（安全内部可信存储扇区）；
- $F_{\text{TF-M}} = 92\text{ KB}$，$F_{\text{NSC}} = 4\text{ KB}$；
- 若单芯片总 Flash $F_{\text{total}} = 512\text{ KB}$（如入门型号 STM32L552CE），代入上式反解应用最大单槽体积：

$$
F_{\text{app}} \le \frac{512 - 40 - 32}{2} - (92 + 4) = 220 - 96 = \mathbf{124\text{ KB}}
$$

512 KB 的芯片扣除安全底座与双槽 OTA 后，留给非安全侧 FreeRTOS + LwIP/MQTT + 业务代码的只剩 **124 KB**！这就是为什么启用完整 TF-M + 双区安全 OTA 的联网终端，**物理 Flash 选型起步门槛应定在 1 MB（如 STM32U575/U585 或 nRF5340）**。

## 4. 真实失效边界与硬件安全代价

1. **片上 DMA 绕过内核 SAU 的总线侧门**：SAU 和 IDAU 位于 CPU 内核取指与访存出口，**管不住芯片总线上独立的非安全 DMA 主控制器**！如果只配了内核 SAU，却忘记在芯片级总线防火墙（如 STM32 的 GTZC `TZSC`/`MPCBB` 块级内存保护控制器，或 NXP LPC55S69 的 AHB Secure Controller）中把安全 SRAM 与安全外设锁为 Secure-Only，被攻破的非安全代码只需启动一次非安全 DMA 传输，就能绕过 CPU 直接把安全 RAM 里的会话密钥搬进非安全缓冲区[5]。
2. **TrustZone-M 不等于抗物理拆焊安全元件（SE）**：普通通用 TrustZone MCU（PSA Level 1 / Level 2）抵御的是**软件越权与板级调试口探测**，其标准 CMOS 金属层与无掩码硬件 AES 并不具备金融级 SE（EAL5+/EAL6+ 或带物理防篡改网格的 PSA Level 3 芯片如 STM32U585 配硬件 HUK 与差分功耗防护）的抗激光故障注入（Laser Fault Injection）和电磁侧信道（EMA/CPA）能力。若设备部署在攻击者可抱回家开盖分析的高价值场景（如充电桩计费模块、共享单车离线扣费锁），必须核查芯片是否具备硬件唯一根密钥（HUK）、电压/时钟毛刺检测器与有效防回滚单调计数器。
3. **调试端口（SWD/JTAG）生命周期锁死事故**：量产闭合安全链路必须将芯片读保护/调试状态推进到关闭安全调试（如 STM32 `RDP Level 1/2` 配合 `TZEN=1`，或配置 ADAC 安全认证调试证书）。一旦在未预留安全固件认证回退机制的情况下锁死至最高等级（如 `RDP Level 2`），现场出现安全世界死锁 bug 时芯片将永久无法通过 SWD 连接重刷，整批 PCBA 只能报废换芯片。

## 参考文献

[1] Arm Ltd., *Armv8-M Architecture Reference Manual*, ARM DDI 0553B.w, 2022.
[2] Arm Ltd., *Armv8-M Security Extensions: Requirements on Development Tools (CMSE)*, ARM ECM0359818 / IHI 0073, 2021.
[3] Trusted Firmware Project, *Trusted Firmware-M (TF-M) Technical Documentation & Memory Footprint Benchmark v2.1*, Linaro / Arm, 2024.
[4] PSA Joint Stakeholder Agreement, *PSA Certified Level 2 & Level 3 Security Requirements*, Version 3.0, 2023.
[5] STMicroelectronics, *AN5347: STM32L5 Series and STM32U5 Series TrustZone Features*, Rev 5, 2023.
[6] Joseph Yiu, *The Definitive Guide to Arm Cortex-M23 and Cortex-M33 Processors* (Chapters 7 & 15: TrustZone Architecture and CMSE Software Development), Newnes, 2020.
