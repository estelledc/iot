---
schema_version: '1.0'
id: true-random-number-generator-trng
title: 真随机数发生器TRNG原理与IoT安全应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - arm-trustzone-iot-security
  - secure-element-se-iot
  - puf-physical-unclonable-function
tags:
  - TRNG
  - 熵源
  - 密码学
  - IoT安全
  - 随机数
  - NIST
  - 密钥生成
---
# 真随机数发生器TRNG原理与IoT安全应用

在物联网设备 TLS 1.3 双向握手、ECDSA 固件签名、AES-GCM 会话初始化向量（Nonce/IV）以及 LoRaWAN OTAA 入网 `DevNonce` 生成中，密码算法本身的数学强度往往极难被正面攻破，整个安全链条最脆弱的命门反而落在**随机数不可预测性**上。历史上最著名的灾难之一是 2010 年 PlayStation 3 ECDSA 签名私钥彻底泄露：系统生成签名时没有使用真随机临时数 $k$，而重复使用了同一个固定常量 $k$，攻击者仅凭两条公开签名就用一道初等代数除法直接解出了主私钥 $d_A = \frac{s_2 z_1 - s_1 z_2}{r(s_1 - s_2)} \bmod n$。在无硬盘、无鼠标键盘的嵌入式 MCU 上，如果仅靠 `srand(HAL_GetTick())` 这种可猜测的伪随机数发生器（PRNG），数百万台同时上电的设备会生成完全相同的密钥。

**硬件真随机数发生器（True Random Number Generator, TRNG）**利用半导体物理层不可逆的量子/热随机噪声提取真实物理熵，再经实时健康自检与密码学提取器（Conditioner）去偏，为确定性随机比特发生器（DRBG）注入不可预测的种子。

---

## 1. TRNG 四级硬件流水线与主流片上物理熵源

符合 **NIST SP 800-90B** 与德国联邦信息安全办公室 **BSI AIS 31（PTG.2 / PTG.3）** 认证规范的片上 TRNG 绝不是把噪声源直接吐给 CPU，而必须包含四个严格串联的硬件子系统：

```text
┌────────────────┐   ┌────────────────┐   ┌───────────────────────┐   ┌────────────────────┐
│ 1. 物理熵源     │──►│ 2. 数字化采样器 │──►│ 3. 连续在线健康测试   │──►│ 4. 密码学调节/白化  │
│ (热噪声/环振抖动│   │ (比较器/触发器) │   │ (NIST 90B RCT + APT)  │   │ (SHA-256 / AES-CBC │
│  /亚稳态/SRAM)  │   │                 │   │ 异常立即封锁输出并告警 │   │  或 种子化 CTR-DRBG)│
└────────────────┘   └────────────────┘   └───────────────────────┘   └────────────────────┘
```

### 1.1 主流片上物理熵源对比

1. **多路自由运行环形振荡器相位抖动（Free-Running Ring Oscillator Jitter, RO-TRNG）**：
    这是 STM32、ESP32、nRF52 等绝大多数 CMOS MCU 内置 TRNG 的主力方案（纯标准数字逻辑门即可综合，无需模拟工艺选项）。由奇数个（如 $3, 5, 7$ 级）反相器首尾相接构成的环振，其每一级门延迟都叠加了晶体管沟道热噪声与 $1/f$ 闪烁噪声；经过 $T_{\text{acc}}$ 的累积时间后，相位抖动方差按布朗随机游走线性增长：

    $$
    \sigma_{\Delta t}^2(T_{\text{acc}}) = \kappa^2 \, T_{\text{acc}}
    $$

    当用低频采样时钟去锁存高频环振（或多条互质级数环振异或输出）的电平，只要累积时间抖动标准差 $\sigma_{\Delta t}$ 达到或超过环振半周期 $T_{\text{RO}}/2$ 的量级，采样落点在逻辑 `0` 或 `1` 上就具备高物理不可预测性。
2. **电阻约翰逊-奈奎斯特热噪声 / 齐纳雪崩噪声（Thermal / Avalanche Noise）**：
    物理电阻 $R$ 在绝对温度 $T$ 与带宽 $B$ 内的热噪声均方根电压为 $v_{n,\text{rms}} = \sqrt{4 k_B T R B}$。该方案白噪声谱极其平坦，但模拟电压仅微伏级，需要高增益低失调放大器与屏蔽层防止电源纹波注入锁频。
3. **亚稳态交叉耦合锁存器（Metastable SR Latch / Flip-Flop，如 Intel Bull Mountain）**：
    将一对对称反相器同时预充电至高电平后释放，在器件对称点处由极微小的热噪声涨落随机决定最终倒向 `0` 还是 `1`，并配反馈调节回路动态微调偏置电流抵消工艺失配（维持 $P(1) \approx 50\%$），吞吐率可达数百 Mbps 至 Gbps。

### 1.2 为什么不能把“TRNG 原始比特”与“PRNG/DRBG”混为一谈？

| 维度 | 物理 TRNG 熵源 | 密码学安全 DRBG（如 NIST SP 800-90A AES-CTR-DRBG） | 工业 IoT 正确联合用法 |
| :--- | :--- | :--- | :--- |
| **随机性根源** | 不可逆物理噪声（非确定性） | 确定性密码学单向置换函数 | **TRNG 仅用于产生 256-bit 真随机种子并定期 Reseed** |
| **产出速率与功耗** | 较慢（MCU 片上通常 $10\text{ kbps}\sim 2\text{ Mbps}$），需持续开启模拟/高频环振耗电 | 极快（硬件 AES 加速下 $>100\text{ Mbps}$），按需唤醒 | **由 DRBG 承担高频 TLS/Nonce 批量产出**，同时保证前向与后向安全性 |
| **统计均匀性** | 原始比特常存在 $0/1$ 比例偏置或相邻比特相关性 | 通过全部 NIST SP 800-22 统计检验 | **严禁直接跳过调节器使用未经白化的原始熵源比特** |

---

## 2. 最小熵度量、NIST SP 800-90B 在线健康测试与去偏调节

### 2.1 为什么密码学评估必须用“最小熵 $H_\infty$”而不是香农熵？

设一个有偏二进制熵源输出 `1` 的概率为 $p = 0.70$、输出 `0` 的概率为 $1-p = 0.30$。香农熵衡量的是平均编码长度，而密码学攻击者关心的是**猜中最大概率输出（最坏情况）的难度**，因此 NIST SP 800-90B 强制采用**最小熵（Min-Entropy, $H_\infty$）**：

$$
H_\infty = -\log_2 \left( \max_{x \in \mathcal{X}} P(X = x) \right)
$$

上例中香农熵 $H_1 = -0.7\log_2 0.7 - 0.3\log_2 0.3 = 0.881\text{ bit}$，但攻击者每次只需固定猜 `1` 就有 $70\%$ 概率猜中，真实密码学最小熵仅有 $H_\infty = -\log_2(0.70) = \mathbf{0.515\text{ bit/sample}}$！

### 2.2 NIST SP 800-90B 强制在线健康自检（Continuous Health Tests）

当芯片遭遇极端低温、电源欠压或外部恶意射频注入攻击时，环形振荡器可能突然停振卡死在全 `0`/全 `1`，或者被外部信号锁相变成周期方波。为了在毫秒内截断坏随机数进入密钥生成流程，硬件/驱动必须对**调节前的原始熵源输出**持续运行两项强制测试：

1. **重复计数测试（Repetition Count Test, RCT）**：检测熵源卡死在单一常值。连续出现相同样本数达到截断阈值 $C_{\text{RCT}}$ 即刻报错停机：

    $$C_{\text{RCT}} = 1 + \left\lceil \frac{-\log_2(\alpha)}{H} \right\rceil$$

    其中 $\alpha$ 为允许的误报率（NIST 800-90B 默认 $\alpha = 2^{-20} \approx 9.5\times 10^{-7}$），$H$ 为标称单样本最小熵。
2. **自适应比例测试（Adaptive Proportion Test, APT）**：检测局部窗口内某一符号出现频率异常偏高（例如环振偏置漂移导致 `1` 占比升至 $80\%$）。取窗口大小 $W$（二值熵源固定 $W = 512$），以窗口第 1 个样本 $A$ 为参考，统计随后 $W-1$ 个样本中等于 $A$ 的次数，超过阈值 $C_{\text{APT}}$（由二项分布尾概率 $\le \alpha$ 查表确定）即触发故障封锁。

### 2.3 去偏调节器（Conditioning）：冯·诺依曼提取器 vs 密码学哈希提取

- **冯·诺依曼去偏（Von Neumann Debiaser）**：将原始比特两两配对，`00` 与 `11` 丢弃，`01` 输出 `0`，`10` 输出 `1`。对**严格独立同分布（i.i.d.）**的有偏源能输出绝对无偏的 $50/50$ 序列，输出效率 $2p(1-p) \le 25\%$。但它的致命弱点是：**一旦相邻比特存在一阶马尔可夫相关性（如 `01` 比 `10` 更容易发生），冯·诺依曼去偏会彻底失效！**
- **密码学压缩提取器（SHA-256 / AES-CBC-MAC Conditioner）**：NIST SP 800-90B 推荐直接将远超目标输出长度的原始噪声样本喂入 SHA-256。依据**剩余哈希引理（Leftover Hash Lemma）**，只要输入原始数据块携带的总最小熵 $H_{\text{in}}$ 达到目标输出位宽 $n_{\text{out}}$ 的至少 $2$ 倍（即过采样压缩比 $\ge 2:1$），输出即在统计意义上与理想均匀真随机分布不可区分（全变差距离 $\le 2^{-64}$）。

---

## 3. 最小手算算例：NIST 800-90B RCT 阈值与 256-bit AES 密钥过采样输入预算

设某物联网 MCU 片上环形振荡器熵源在全温区（$-40\sim +85\,^\circ\text{C}$）与供电波动（$1.8\sim 3.6\text{ V}$）最坏工况下，经离线 NIST 800-90B 熵评估工具套件实测标定的单比特最小熵保守下界为 **$H = 0.65\text{ bit/raw\_bit}$**。

### 第一步：计算在线重复计数测试（RCT）硬停机阈值 $C_{\text{RCT}}$

取标准误报概率上限 $\alpha = 2^{-20}$（即 $-\log_2(\alpha) = 20$）：

$$
C_{\text{RCT}} = 1 + \left\lceil \frac{20}{0.65} \right\rceil = 1 + \lceil 30.769 \rceil = 1 + 31 = \mathbf{32}
$$

**工程意义**：只要硬件监控器捕获到原始熵源连续吐出 **$32$ 个相同的 `0` 或 `1`**，即可在 $99.9999\%$ 置信度下判定熵源发生卡死或被注入攻击，立即置位故障中断并清空输出缓冲，禁止向 TLS 协议栈交付任何字节。

### 第二步：计算生成一颗满熵 256-bit AES 主密钥所需的原始采样比特数

我们需要向 SHA-256 调节器喂入足够多的原始噪声比特 $N_{\text{raw}}$，使输入携带的总最小熵满足 NIST SP 800-90B Full-Entropy（满熵，要求 $H_{\text{in}} \ge 2 \times n_{\text{out}}$ 或至少 $n_{\text{out}} + 64$，此处按严格 $2\times$ 裕量 $H_{\text{in}} \ge 512\text{ bits}$）：

$$
N_{\text{raw}} \ge \frac{512\text{ bits}}{0.65\text{ bit/raw\_bit}} = 787.7\text{ bits}
$$

按 32-bit 硬件寄存器对齐并向上取整至 64 字节（SHA-256 整数消息块），取 **$N_{\text{raw}} = 1024\text{ bits}$（$128\text{ Bytes}$）** 输入 `SHA-256` 压缩提取出 $32\text{ Bytes}$（$256\text{ bits}$）满熵种子：
- 实际注入总熵量：$1024 \times 0.65 = \mathbf{665.6\text{ bits}} > 512\text{ bits}$；
- 如果改用无校验的冯·诺依曼去偏（设偏置 $p=0.64$，有效产出率 $2\times 0.64 \times 0.36 = 0.4608$，每对 2 比特产出 $0.4608$ 比特即总效率 $23\%$），生成 256 比特平均需消耗约 $1112$ 比特且耗时随机不定，更无法抵抗时序自相关！密码学 SHA-256 调节器不仅吞吐率恒定、延迟确定，还同时免疫比特间相关性。

---

## 4. 参考固件实现：STM32 硬件 RNG 故障自检与 NIST RCT/SHA-256 调节封装

在 STM32L4 / U5 / H7 等 MCU 上调用片上 `RNG` 外设时，切忌写一个死循环盲读 `RNG->DR`：必须开启时钟错误检测（`CED`），每次读取前检查种子错误状态位（`SECS`）与时钟错误状态位（`CECS`），并在硬件外再叠加一层固件级重复计数校验与安全清零：

```c
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "stm32l4xx_hal.h"

/* 假设外部链接了 mbedTLS 或硬件 HASH 外设的 SHA-256 接口 */
extern void hw_sha256_compute(const uint8_t *in, size_t len, uint8_t out32[32]);

#define TRNG_RAW_POOL_BYTES  128  /* 1024 bits 原始熵源 -> 压缩为 256 bits 满熵种子 */
#define RCT_WORD_REPEAT_MAX  2    /* 连续两次读到完全相同的 32-bit 字 (概率 2^-32) 即判故障 */

typedef enum {
    TRNG_OK = 0,
    TRNG_ERR_CLOCK_FAULT,
    TRNG_ERR_SEED_FAULT,
    TRNG_ERR_RCT_STUCK,
    TRNG_ERR_TIMEOUT
} trng_status_t;

static trng_status_t stm32_read_raw_word_checked(RNG_HandleTypeDef *hrng, uint32_t *out_word) {
    uint32_t timeout = 50000;

    while (__HAL_RNG_GET_FLAG(hrng, RNG_FLAG_DRDY) == RESET) {
        if (__HAL_RNG_GET_FLAG(hrng, RNG_FLAG_CECS) != RESET) {
            return TRNG_ERR_CLOCK_FAULT; /* RNG 48MHz 时钟异常或过慢 */
        }
        if (__HAL_RNG_GET_FLAG(hrng, RNG_FLAG_SECS) != RESET) {
            /* 硬件内置健康监测捕获到连续 64 位相同或异常序列: 必须复位 RNG 外设重试 */
            __HAL_RNG_CLEAR_IT(hrng, RNG_IT_SEI);
            return TRNG_ERR_SEED_FAULT;
        }
        if (--timeout == 0) {
            return TRNG_ERR_TIMEOUT;
        }
    }

    uint32_t val = hrng->Instance->DR;
    /* 依据 STM32 参考手册 RM0351: 读出的 32-bit 值为 0 时可能是未就绪保护值, 应丢弃校验 */
    if (val == 0x00000000UL || val == 0xFFFFFFFFUL) {
        return TRNG_ERR_SEED_FAULT;
    }
    *out_word = val;
    return TRNG_OK;
}

/* 生成 32 字节 (256-bit) 满熵密码学种子 (含字级重复检测 + SHA-256 压缩调节) */
trng_status_t trng_generate_seed256(RNG_HandleTypeDef *hrng, uint8_t seed_out[32]) {
    uint32_t raw_words[TRNG_RAW_POOL_BYTES / 4];
    uint32_t prev_word = 0;
    uint32_t repeat_cnt = 0;

    for (size_t i = 0; i < (TRNG_RAW_POOL_BYTES / 4); i++) {
        uint32_t w = 0;
        trng_status_t st = stm32_read_raw_word_checked(hrng, &w);
        if (st != TRNG_OK) {
            memset(raw_words, 0, sizeof(raw_words));
            return st;
        }
        if (i > 0 && w == prev_word) {
            if (++repeat_cnt >= RCT_WORD_REPEAT_MAX) {
                memset(raw_words, 0, sizeof(raw_words));
                return TRNG_ERR_RCT_STUCK;
            }
        } else {
            repeat_cnt = 0;
        }
        prev_word    = w;
        raw_words[i] = w;
    }

    /* 使用 SHA-256 密码学调节器将 1024-bit 原始噪声压缩白化为 256-bit 满熵输出 */
    hw_sha256_compute((const uint8_t *)raw_words, sizeof(raw_words), seed_out);

    /* 立即擦除栈上原始熵源中间态, 防止内存转储侧信道泄露 */
    volatile uint8_t *p = (volatile uint8_t *)raw_words;
    for (size_t k = 0; k < sizeof(raw_words); k++) p[k] = 0;

    return TRNG_OK;
}
```

---

## 5. 物理攻击向量与嵌入式工程失效边界

1. **射频/电磁频率注入攻击（Frequency Injection Attack, FIA）锁死环形振荡器**：Markettos 与 Moore（CHES 2009）以及后续大量硬件安全实验证明，如果攻击者将一根微小近场电磁探针贴近未屏蔽的 MCU 封装表面，发射与片上 TRNG 环形振荡器谐振频率相近的正弦射频干扰信号，环振相位会被外部电磁场**注入锁定（Injection Locking）**！此时环振不再受内部热噪声支配，而变成确定性周期方波——若芯片没有 NIST 800-90B 在线健康检测，生成的密钥熵直接坍缩到近乎为零。防御手段包括：采用多路异构互质频率环振、金属屏蔽罩 + 片上主动检测盾，以及强制运行 RCT/APT 在线健康封锁。
2. **ESP32 射频关闭时的“假 TRNG”大坑**：在 Espressif ESP32 系列芯片中，硬件 RNG 寄存器 `RNG_DATA_REG` 的真实物理熵源来自 **Wi-Fi / Bluetooth 射频基带热噪声或 SAR ADC 底层噪声**。如果固件在尚未开启 Wi-Fi/BT 且未调用 `bootloader_random_enable()` 开启内部 ADC 熵源的纯休眠唤醒阶段就直接读取 `esp_random()`，**硬件 RNG 退化为确定性伪随机数（纯时钟移位输出）**！务必在官方文档规定的熵源使能状态下提取初始种子。
3. **低温与欠压环境下的热噪声衰减**：热噪声功率 $4 k_B T R B$ 与绝对温度 $T$ 成正比，且超低温（$-40\,^\circ\text{C}$）会改变 CMOS 阈值电压导致环振起振变慢、抖动收窄。宽温工业产品绝不可只在 $25\,^\circ\text{C}$ 实验室跑一遍 NIST SP 800-22 就签字量产，必须在高低温箱极限角点（$-40\,^\circ\text{C}@1.8\text{ V}$ 与 $+85\,^\circ\text{C}@3.6\text{ V}$）分别采集百万比特原始未调节样本验证最小熵下界。

---

## 参考文献

1. Turan, M. S., Barker, E., Kelsey, J., et al., *Recommendation for the Entropy Sources Used for Random Bit Generation*, NIST Special Publication 800-90B, National Institute of Standards and Technology, 2018.
2. Barker, E., & Kelsey, J., *Recommendation for Random Number Generation Using Deterministic Random Bit Generators*, NIST Special Publication 800-90A Rev. 1, 2015.
3. Killmann, W., & Schindler, W., *A Proposal for: Functionality Classes for Random Number Generators (AIS 31)*, Version 2.0 / 3.0 Draft, Bundesamt für Sicherheit in der Informationstechnik (BSI), 2011 / 2022.
4. Markettos, A. T., & Moore, S. W., "The Frequency Injection Attack on Ring-Oscillator-Based True Random Number Generators," *Proceedings of CHES 2009*, LNCS vol. 5747, pp. 317–331, Springer, 2009.
5. STMicroelectronics, *AN4230: STM32 Microcontroller Random Number Generation Validation Using the NIST Statistical Test Suite*, Application Note Rev 7, 2023.
6. Espressif Systems, *ESP32 Technical Reference Manual* (Chapter 26: Random Number Generator — RF/SAR ADC Entropy Source Preconditions), v5.1, 2023.
