---
schema_version: '1.0'
id: puf-physical-unclonable-function
title: 物理不可克隆函数PUF设备指纹技术
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - arm-trustzone-iot-security
tags:
  - PUF
  - 硬件安全
  - 设备指纹
  - SRAM PUF
  - 密钥生成
  - 模糊提取
  - IoT安全
---
# 物理不可克隆函数PUF设备指纹技术

在传统物联网终端安全架构中，设备唯一根密钥（Root Key）被烧录在片上 Flash、EEPROM 或一次性可编程熔丝（eFuse/OTP）中。这带来两大工程痛点：第一，在代工厂产线上向百万台设备逐台注入唯一私钥需要极其昂贵的硬件安全模块（HSM）与严格物理隔离的加密产线，稍有疏漏就会发生密钥批量泄露与山寨克隆；第二，静止躺在非易失性存储器中的密钥一旦落入物理攻击者手中，可通过芯片开盖（Decapsulation）、扫描电子显微镜（SEM）或微探针（Microprobing）直接读出。

**物理不可克隆函数（Physical Unclonable Function, PUF）**利用半导体深亚微米光刻制造中**不可避免且连芯片原厂都无法精确复现的随机工艺涨落**（如晶体管沟道随机掺杂波动引起的阈值电压 $V_{\text{th}}$ 失配），在设备上电瞬间动态“生长”出芯片专属密钥，断电后密钥在硅片上彻底归零不留任何静态痕迹。

---

## 1. 硅片 PUF 物理熵机理与三大质量度量

### 1.1 主流硅片 PUF 电路结构对比

1. **SRAM PUF（弱 PUF，当前商用 IoT MCU 绝对主流）**：
    每个标准 6T SRAM 存储单元由两个首尾交叉耦合的反相器组成。断电后重新上电瞬间，由于制造工艺随机涨落，左侧与右侧 MOSFET 的阈值电压存在数毫伏至数十毫伏的固有随机失配 $\Delta V_{\text{th}} = V_{\text{th},L} - V_{\text{th},R}$。这一失配像倾斜的硬币一样强迫该单元每次上电都大概率稳定落向固定逻辑态（`0` 或 `1`）。由于几乎每颗 MCU 都自带现成的 SRAM，**SRAM PUF 几乎零额外硅片面积成本**（已被 NXP LPC55S6x / i.MX RT、Microchip PolarFire 与 Intrinsic ID QuiddiKey 大规模量产）。
2. **环形振荡器 PUF（RO PUF）**：
    在硅片上排布 $N$ 条版图几何完全相同的环形振荡器，制造涨落使各环振频率 $f_i$ 呈现随机高斯分布；每次按挑战索引挑选一对环振 $(i, j)$，用计数器在相同门控窗口下比较 $f_i > f_j$ 输出 1 比特响应。对温度电压线性共模漂移免疫性较好，但占用较多逻辑面积。
3. **仲裁器 PUF（Arbiter PUF，强 PUF）**：
    让一个脉冲沿两条由 $n$ 级交叉开关（由 $n$-bit 挑战字 `Challenge` 控制直通或交叉）构成的对称延迟链赛跑，末端的 D 触发器作为仲裁器裁定哪条路径先到达。理论上拥有 $2^n$ 组指数级挑战-响应对（CRP），但已被证明其总延迟是各级延迟差的线性加和，**容易被逻辑回归/CMA-ES 机器学习建模攻破**（收集几千组公开 CRP 即可达到 $>99\%$ 预测率），因此现代强 PUF 必须加装 XOR 非线性混淆或哈希保护。

### 1.2 量化评估 PUF 品质的三大统计指标

记芯片 $u$ 对挑战 $C$ 的 $n$-bit 响应为 $R_u$，片间海明距离为 $\text{HD}(R_u, R_v)$：

- **唯一性（Uniqueness，理想值 $50\%$）**：衡量任意两颗不同芯片指纹的区分度：

    $$U = \frac{2}{M(M-1)} \sum_{u=1}^{M-1} \sum_{v=u+1}^{M} \frac{\text{HD}(R_u, R_v)}{n} \times 100\%$$

- **可靠性（Reliability，理想值 $100\%$）**：同一颗芯片在 $-40\sim +85\,^\circ\text{C}$ 温度变化与 $\pm 10\%$ 电压波动下重复上电 $K$ 次的稳定度（对应误码率 $\text{BER} = 1 - \text{Reliability}$，典型 SRAM PUF 在极端温压下的原生误码率达 **$3\%\sim 12\%$**）：

    $$\text{Rel} = \left( 1 - \frac{1}{K} \sum_{t=1}^{K} \frac{\text{HD}(R_u^{\text{ref}}, R_{u,t})}{n} \right) \times 100\%$$

- **均匀性（Uniformity，理想值 $50\%$）**：单颗芯片响应中 `1` 的比特占比，防止全局工艺偏置（如全片偏 `1`）拉低最小熵。

---

## 2. 核心难题突破：模糊提取器（Fuzzy Extractor）如何从含噪指纹恢复精确密钥？

密码学密钥对错误零容忍——AES-128 密钥哪怕只有 **1 比特翻转**，解密结果就会彻底乱码；而真实 SRAM PUF 在冬夏温差下每次上电有 $5\%\sim 10\%$ 的“犹豫单元（Skewed/Unstable Cells，其 $\Delta V_{\text{th}} \approx 0$）”会发生随机翻转！

**模糊提取器（Dodis et al., 2004）**结合**纠错码（ECC，如 BCH / Reed-Muller / 级联重复码）**与**密码学哈希隐私放大（Privacy Amplification）**，分“注册（Enrollment）”与“重构（Reconstruction）”两阶段完美弥合了物理噪声与精确密钥之间的鸿沟（以经典的**代码偏移构造 Code-Offset Construction** 为例）：

```text
【阶段一：产线/首次上电注册 (Enrollment) — 仅执行一次】
  1. 芯片随机生成真随机密钥种子 S (128-bit) ──► [BCH 纠错编码器] ──► 合法码字 C (例如 1024-bit)
  2. 上电读取未初始化 SRAM PUF 原始指纹 W (1024-bit)
  3. 计算公开辅助数据 (Helper Data): H = C ⊕ W  ──► 写入普通明文 Flash 存储 (泄露也不怕!)
  4. 隐私放大提取最终根密钥: K_root = HKDF-SHA256(W) (仅驻留加密引擎 RAM, 绝不写 Flash!)

【阶段二：每次正常开机重构 (Reconstruction) — 极端温压下】
  1. 上电读取含噪 SRAM 指纹 W' = W ⊕ e (其中 e 为 5%~10% 温度噪声翻转误差向量)
  2. 从普通 Flash 读回公开辅助数据 H, 异或还原含噪码字: C' = H ⊕ W' = (C ⊕ W) ⊕ (W ⊕ e) = C ⊕ e
  3. 送入 [BCH 纠错解码器]: 只要噪声错误比特数 wt(e) <= t_max, 精确纠出误差向量 e 并还原纯净 W = W' ⊕ e!
  4. 计算 K_root = HKDF-SHA256(W) ──► 与注册期 100% 逐比特严格一致!
```

> **为什么明文存储公开辅助数据 $H = C \oplus W$ 不会泄露根密钥？**
> 信息论证明：假设 $W$ 的原始长度为 $N$ 比特、有效最小熵为 $H_\infty(W)$，码字 $C$ 携带 $k$ 比特随机信息、引入 $N - k$ 比特冗余校验位；攻击者即使完全窃取了明文 $H$，从中至多只能获知关于 $W$ 的 $N - k$ 比特线性校验约束（称为熵损失），$W$ 残余的条件最小熵仍满足 $\tilde{H}_\infty(W \mid H) \ge H_\infty(W) - (N - k)$！只要精心设计过采样长度 $N$ 让残余熵超过 $128\text{ bits}$，经 SHA-256 隐私放大后提取的 128-bit 密钥在信息论上与理想真随机密钥不可区分。

---

## 3. 最小手算算例：SRAM PUF 误码率、BCH 纠错失败率与最小 SRAM 字节预算

设我们要为一颗工作在工业宽温（$-40\sim +85\,^\circ\text{C}$）的物联网 MCU 设计一套 **128-bit 安全强度**的 SRAM PUF 密钥重构引擎，要求全温区密钥重构失败率（False Rejection Rate, FRR）**$< 10^{-6}$**（百万次冷启动允许失败不足 1 次）。

### 已知物理测试数据
- 实测该工艺节点 SRAM PUF 在最坏 $-40\,^\circ\text{C}$ 与老化 10 年工况下的单比特翻转误码率上限为 **$p = 0.08$（$8\%$）**，单比特最小熵保守下界为 **$h_{\min} = 0.85\text{ bit/cell}$**。

### 第一步：选择级联码字尺寸与纠错能力校验

采用工程界在 MCU 上极易实现的**两级级联纠错结构**：
- **内码（3 比特重复码，Repetition Code $[3, 1, 3]$，3 取 2 多数表决）**：将每 3 个物理 SRAM 单元多数表决合并为 1 个逻辑比特，出错概率（至少 2 个物理比特同时翻转）骤降至：

    $$p_{\text{inner}} = \binom{3}{2} p^2 (1-p) + \binom{3}{3} p^3 = 3 \times (0.08)^2 \times 0.92 + (0.08)^3 = 0.017664 + 0.000512 = \mathbf{0.01818} \quad (1.82\%)$$

- **外码（标准二进制 $\text{BCH}(n=255, k=131, t=18)$ 码）**：每 $255$ 比特码字携带 $k = 131$ 比特有效信息（满足 $\ge 128\text{ bit}$），最多可纠正 **$t = 18$ 比特**任意错误！
    - 在 $n = 255$ 个逻辑比特中，平均期望错误比特数仅 $\mu_e = 255 \times 0.01818 = \mathbf{4.64\text{ bits}}$；
    - 错误比特数超过最大纠错能力 $t = 18$ 的二项分布上尾概率（即密钥重构失败率 FRR）：

        $$\text{FRR} = \sum_{j=19}^{255} \binom{255}{j} (0.01818)^j (1 - 0.01818)^{255-j} \approx \mathbf{1.4 \times 10^{-7}} < 10^{-6} \quad (\text{完全达标!})$$

### 第二步：核算所需物理 SRAM 大小与残余安全熵

1. **所需未初始化物理 SRAM 字节数**：

    $$N_{\text{phys}} = 255 \times 3 = 765\text{ bits} \implies \text{按字节对齐仅需 } \mathbf{96\text{ Bytes}}\text{ SRAM!}$$

    （实际片上如 NXP LPC55S69 专用 PUF SRAM 分配约 $1\sim 4\text{ KB}$ 以支撑多组密钥与更高安全裕量。）
2. **公开辅助数据泄露后的残余最小熵核算**：
    - 765 比特原始物理指纹总最小熵：$765 \times 0.85 = 650.25\text{ bits}$；
    - 公开辅助数据 $H$ 的冗余校验位数（$N_{\text{phys}} - k = 765 - 131 = 634\text{ bits}$）：注意 $650.25 - 634 = 16.25\text{ bits}$ **严重不足 128-bit！**
    - **关键设计洞见**：这组手算直接暴露了一个初学者常犯的密码学大坑——**若用纯 Code-Offset 构造保护 $k=131$ 的单块码字且 $p$ 较高，大冗余度纠错码会让辅助数据把熵几乎泄光**！正确工程做法是将输入扩展为 **2 块独立 $\text{BCH}(255, 131, 18)$**（共 $1530$ 物理比特，或改用软判决可靠性筛选先挑出 $765$ 个高稳定单元使 $p$ 降至 $<2\%$、直接用 $\text{BCH}(255, 179, 10)$ 省去 3 倍重复码），此时 1 块 $\text{BCH}(255, 179, 10)$ 仅消耗 $255 - 179 = 76\text{ bits}$ 冗余，残余熵高达 $255 \times 0.85 - 76 = \mathbf{140.75\text{ bits}} > 128\text{ bits}$！

---

## 4. 参考固件实现：启动早期 SRAM PUF 读取与辅助数据重构框架

在 ARM Cortex-M 上自行验证或集成 SRAM PUF 时，**最关键的底层细节是执行时机**：C 运行时启动代码（`Reset_Handler`）在跳入 `main()` 之前会自动将 `.bss` 段全部清零、将 `.data` 段从 Flash 拷贝覆盖进 SRAM！因此必须在链接脚本（`.ld`）中划出一块 `NOLOAD` 专属未初始化段 `.sram_puf_raw`，并在 `Reset_Handler` 最前几行（或系统刚冷启动尚未被软件改写前）第一时间读取并立即在提取后主动清零该内存块：

```c
#include <stdint.h>
#include <stdbool.h>
#include <string.h>

/* 链接脚本中声明为 (NOLOAD) 独立保留段, 严禁启动汇编清零覆盖! */
__attribute__((section(".sram_puf_raw"), used))
static volatile uint8_t g_puf_sram_window[128];

/* 外部链接的 BCH 编解码与 HKDF-SHA256 接口 */
extern void bch_encode_block(const uint8_t *msg, uint8_t *codeword, size_t cw_len);
extern bool bch_decode_correct(uint8_t *noisy_cw, size_t cw_len, uint8_t *out_msg);
extern void hkdf_sha256_extract(const uint8_t *ikm, size_t ikm_len,
                                const char *info, uint8_t out_key[32]);

static void secure_zero(volatile void *ptr, size_t len) {
    volatile uint8_t *p = (volatile uint8_t *)ptr;
    while (len--) *p++ = 0;
}

/* 开机从 SRAM PUF + Flash 公开辅助数据重构 256-bit 根密钥 (绝不落盘!) */
bool puf_reconstruct_root_key(const uint8_t *helper_data_flash, size_t cw_len,
                              uint8_t out_root_key[32]) {
    if (cw_len > sizeof(g_puf_sram_window)) return false;

    uint8_t w_noisy[128];
    uint8_t c_noisy[128];
    uint8_t recovered_seed[32];

    /* 1. 逐字节读取冷上电后的原生 SRAM 物理状态, 并立刻销毁原始窗口防应用层窥探 */
    for (size_t i = 0; i < cw_len; i++) {
        w_noisy[i] = g_puf_sram_window[i];
    }
    secure_zero(g_puf_sram_window, sizeof(g_puf_sram_window));

    /* 2. Code-Offset 异或还原含噪码字: C' = H ^ W' = C ^ e */
    for (size_t i = 0; i < cw_len; i++) {
        c_noisy[i] = helper_data_flash[i] ^ w_noisy[i];
    }

    /* 3. 执行 BCH 纠错解码, 恢复与注册阶段 100% 一致的原始种子 S */
    bool ok = bch_decode_correct(c_noisy, cw_len, recovered_seed);
    if (ok) {
        /* 4. 隐私放大派生根密钥 (密钥仅保存在加密协处理器/受保护 RAM 中) */
        hkdf_sha256_extract(recovered_seed, sizeof(recovered_seed),
                            "IOT_DEVICE_ROOT_KEY_V1", out_root_key);
    }

    /* 5. 强制清除栈上一切中间敏感数据 */
    secure_zero(w_noisy, sizeof(w_noisy));
    secure_zero(c_noisy, sizeof(c_noisy));
    secure_zero(recovered_seed, sizeof(recovered_seed));
    return ok;
}
```

---

## 5. 硬件老化、数据残留与真实工程失效边界

1. **软复位（Warm Reset）导致 SRAM PUF 彻底失效**：SRAM PUF 依赖的是**彻底断电归零后再重新上电**瞬间的阈值竞争。如果设备只发生看门狗软件复位、按了 `NRST` 复位键，或者电源轨上挂着一颗 $470\,\mu\text{F}$ 大电容导致断电 $200\text{ ms}$ 后 `VDD` 仍残留在 $0.6\text{ V}$ 以上（Data Remanence，SRAM 数据保持压低至 $0.4\sim 0.5\text{ V}$！），SRAM 里留着的还是上次关机前的旧数据（比如全 `0` 擦除态），根本不会产生 PUF 指纹！商用带硬件 PUF IP 的芯片（如 NXP LPC55S6x）会为专用 PUF SRAM 配备独立片上电源门控开关与快速放电管，每次调用 `PUF_Start()` 时由硬件在微秒内强制彻底拉空供电再重上电。
2. **偏置温度不稳定性（BTI）老化导致的长期翻转**：如果一颗 SRAM 单元在长达 5 年的使用中 99% 时间一直存放着逻辑 `1`，反相器管子会因负偏置温度不稳定性（NBTI）产生单侧阈值电压漂移，使该单元下次冷启动时越来越倾向于反相状态，导致 5 年后老旧设备的原生误码率从 $4\%$ 爬升至 $10\%$。对策是在产线高温烘烤（Burn-in）后筛选最稳定的单元，或在闲置期翻转存储态做抗老化均衡。
3. **辅助数据篡改攻击（Helper Data Manipulation）**：虽然公开辅助数据 $H$ 泄露本身不暴露密钥，但如果攻击者能恶意篡改 Flash 里的 $H$ 并观测设备重构是否报错，就可以通过侧信道逐比特试探出底层指纹 $W$！因此公开辅助数据在 Flash 中**不需要加密，但必须附带完整性校验（如绑定设备证书或 HMAC/MAC 签名验证）**。

---

## 参考文献

1. Dodis, Y., Ostrovsky, R., Reyzin, L., & Smith, A., "Fuzzy Extractors: How to Generate Strong Keys from Biometrics and Other Noisy Data," *SIAM Journal on Computing*, vol. 38, no. 1, pp. 97–139, 2008 (Originally EUROCRYPT 2004).
2. Guajardo, J., Kumar, S. S., Schrijen, G.-J., & Tuyls, P., "FPGA Intrinsic PUFs and Their Use for IP Protection," *Proceedings of CHES 2007*, LNCS vol. 4727, pp. 63–80, Springer, 2007 (Foundational SRAM PUF Paper).
3. Rührmair, U., Sehnke, F., Sölter, J., et al., "Modeling Attacks on Physical Unclonable Functions," *Proceedings of ACM CCS 2010*, pp. 237–249, 2010.
4. Maes, R., *Physically Unclonable Functions: Constructions, Properties and Applications*, Springer, 2013 (BCH / Concatenated Helper Data Entropy Loss Analysis).
5. NXP Semiconductors, *AN12324: LPC55S6x PUF (Physically Unclonable Function) Usage and Key Management*, Application Note Rev 1, 2020.
