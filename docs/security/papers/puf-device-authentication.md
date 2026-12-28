---
schema_version: '1.0'
id: puf-device-authentication
title: PUF物理不可克隆函数：IoT设备的"硅指纹"认证
layer: 6
content_type: technical_analysis
difficulty: advanced
reading_time: 20
prerequisites:
- secure-boot-root-of-trust
- firmware-security
tags:
- 可靠性与认证
---
# PUF物理不可克隆函数：IoT设备的"硅指纹"认证

把设备根密钥静态烧写在 MCU 片内 Flash 或外挂 EEPROM 中，在攻击者拥有物理接触权的物联网现场面临两个致命软肋：一是拆焊芯片或利用调试口/电压毛刺绕过读保护后，可直接导出固件镜像批量克隆设备身份；二是在代工厂产线上向百万颗廉价传感器安全注入唯一密钥，需要昂贵的硬件安全模块（HSM）屏蔽产线与专有安全烧录工装。

**物理不可克隆函数（Physical Unclonable Function, PUF）** 利用 CMOS 晶圆制造过程中无法被光刻工艺完全消除的亚微米随机物理涨落（如晶体管氧化层厚度、掺杂浓度导致的阈值电压 $V_{\text{th}}$ 微小失配或互连线传播延迟差），在芯片**上电瞬间动态提取唯一数字响应，断电后内存即无任何密钥驻留**[1][2]。

## 一、两大主流硅基 PUF 的电路物理机理与强弱二分

按挑战-响应对（Challenge-Response Pair, CRP）空间规模，工程上严格区分**弱 PUF（Weak PUF，CRP 数量很少甚至只有唯一上电状态，专用于派生片内根密钥，响应严禁明文出片）**与**强 PUF（Strong PUF，CRP 数量随位宽指数增长，曾尝试直接用于挑战-响应协议）**。

```
[1] 6T SRAM PUF (弱 PUF - 商业主流)         [2] n 级 Arbiter PUF (强 PUF - 易被 ML 建模)
        VDD                                   c_1      c_2            c_n
      ┌──┴──┐                                  │        │              │
   ┌──┤ INV1├───┬───► Q (上电亚稳态竞争:      ─►☒───────►☒───── ... ───►☒──► D ┐
   │  └─────┘   │    V_th1 < V_th2 => Q=1     ─►☒───────►☒───── ... ───►☒──► C ┴─► 仲裁触发器 R ∈ {0,1}
   │  ┌─────┐   │    V_th1 > V_th2 => Q=0)    (每级开关直通 c_i=0 或交叉 c_i=1, 比较上下两路总纳秒延迟差)
   └──┤ INV2├───┘
```

### 1. SRAM PUF（弱 PUF，MCU 量产主力）
标准 6 管静态随机存储器（6T-SRAM）单元由一对对称设计的交叉耦合反相器组成。芯片从完全掉电状态重新上电时，未初始化的 SRAM 单元陷入亚稳态，最终倒向逻辑 `0` 还是 `1` 完全取决于两侧晶体管阈值电压的纳米级工艺失配极性[4][9]。
- **核心工程优势**：直接复用 MCU 片上现成的未初始化 SRAM 区域（如启动早期 Boot ROM 读取的 $1\text{--}4\text{ KB}$ 专用 SRAM 段），**零额外定制模拟版图面积**（已在 NXP LPC55S6x、STM32H5 等商用 MCU 中内置为硬件密钥管理器 IP[10]）。
- **物理噪声**：约 $85\%\text{--}95\%$ 的单元具有强偏置，在 $-40^\circ\text{C} \sim +125^\circ\text{C}$ 宽温、$\pm 10\%$ 供电波动及 NBTI 长期老化下始终输出同一比特；但剩余 $5\%\text{--}15\%$ 接近对称平衡点的“边缘单元”会受热噪声影响随机翻转，原始片内误比特率（$\text{BER}_{\text{intra}}$）通常在 **$3\%\text{--}15\%$** 之间，**绝不能直接把原始 SRAM 上电值塞进 AES 当密钥**（AES 雪崩效应下错 $1\text{ bit}$ 解密即彻底乱码）。

### 2. Arbiter PUF 与环形振荡器 RO-PUF
- **Arbiter PUF（强 PUF）**：脉冲同时进入上下两条由 $n$ 级多路复用开关（由 $n\text{-bit}$ 挑战向量 $\mathbf{c} \in \{-1, +1\}^n$ 控制直通或交叉）串联而成的等长路径，末端 D 触发器仲裁哪一路脉冲先到。尽管 $n=64$ 时拥有 $2^{64}$ 个挑战空间，但其物理总延迟差 $\Delta D(\mathbf{c}) = \mathbf{w}^T \boldsymbol{\Phi}(\mathbf{c})$ 对奇偶变换特征向量 $\boldsymbol{\Phi}(\mathbf{c}) \in \{-1, +1\}^{n+1}$ **严格呈线性可分关系**！
- **RO-PUF**：对比片上多组同布局环形振荡器的自由振荡频率 $f_i > f_j$ 输出比特，FPGA 移植无需手工对称布线，但持续翻转功耗与面积远高于 SRAM PUF[2]。

## 二、定量评价指标与模糊提取器（Fuzzy Extractor）熵账本

### 1. 唯一性（片间汉明距离）与可靠性（片内汉明距离）
对 $M$ 颗同型号芯片测量 $n\text{-bit}$ 响应 $\mathbf{r}_u$，并对同一颗芯片在不同温压下重复测量 $T$ 次得到 $\mathbf{r}_{u, t}'$：

$$\text{Uniqueness (片间均值)} = \frac{2}{M(M-1)} \sum_{u=1}^{M-1}\sum_{v=u+1}^M \frac{\text{HD}(\mathbf{r}_u, \mathbf{r}_v)}{n} \times 100\% \quad (\text{理想值 } 50\%)$$

$$\text{Reliability (片内可靠度)} = 100\% - \frac{1}{T} \sum_{t=1}^T \frac{\text{HD}(\mathbf{r}_u, \mathbf{r}_{u,t}')}{n} \times 100\% = 100\% - \text{BER}_{\text{intra}}$$

若制造版图存在系统性梯度偏置（例如全片 `1` 的比例占 $62\%$），片间汉明距离会偏离 $50\%$，导致实际最小熵（Min-entropy）大幅缩水。

### 2. Fuzzy Extractor（安全草图 + 强提取器）纠错与熵泄漏手算
为将含噪原始响应 $\mathbf{r}$（设每次上电测量 $\mathbf{r}'$ 与出厂注册基准 $\mathbf{r}$ 的汉明距离 $\text{HD}(\mathbf{r}, \mathbf{r}') \le t$）零差错地还原为 $128\text{-bit}$ 密码根密钥 $K$，工业界普遍采用 Dodis 等人定义的 **Code-Offset 模糊提取器**[2][11]：

- **出厂注册（Gen，仅一次）**：芯片上电读出原始响应 $\mathbf{r} \in \{0,1\}^n$；利用片上真随机数发生器（TRNG）生成随机码字 $\mathbf{c} \in \mathcal{C}$（其中 $\mathcal{C}$ 为能纠正最多 $t$ 个比特错误的 $[n, k, 2t+1]$ 二进制分组纠错码，如 BCH 码），计算并把**公开辅助数据（Helper Data）$\mathbf{w} = \mathbf{r} \oplus \mathbf{c}$** 写入普通非加密 Flash；同时由通用哈希/KDF 提取根密钥 $K = \text{KDF}(\mathbf{r})$。
- **每次上电重建（Rep，现场运行）**：读出带噪响应 $\mathbf{r}' = \mathbf{r} \oplus \mathbf{e}$（噪声权重 $\|\mathbf{e}\|_1 \le t$），从 Flash 读出 $\mathbf{w}$ 相异或：

    $$\mathbf{w} \oplus \mathbf{r}' = (\mathbf{r} \oplus \mathbf{c}) \oplus (\mathbf{r} \oplus \mathbf{e}) = \mathbf{c} \oplus \mathbf{e}$$

    将其送入 BCH 译码器纠掉误差 $\mathbf{e}$ 恢复精确码字 $\mathbf{c}$，再计算 $\mathbf{r} = \mathbf{c} \oplus \mathbf{w}$ 并派生出分毫不差的密钥 $K = \text{KDF}(\mathbf{r})$，用完立即清零栈内缓冲。

**关键安全算例（辅助数据 $\mathbf{w}$ 泄露了多少熵？需要多少原始 SRAM 比特才能保住 $128\text{-bit}$ 安全强度？）**：
攻击者拆读 Flash 可以免费拿到公开辅助数据 $\mathbf{w} = \mathbf{r} \oplus \mathbf{c}$。由于码字 $\mathbf{c}$ 仅选自维数为 $k$ 的线性子空间，$\mathbf{w}$ 必然暴露了 $\mathbf{r}$ 落在哪个陪集（Coset）中，造成 **$n - k$ 比特的理论最大信息泄漏**！若每个原始 SRAM 单元的独立最小熵率为 $h_{\min} \in (0, 1]$，则给定 $\mathbf{w}$ 后攻击者猜测 $\mathbf{r}$ 剩余的条件最小熵下界为：

$$\tilde{H}_\infty(\mathbf{r} \mid \mathbf{w}) \ge n \cdot h_{\min} - (n - k) = k - n(1 - h_{\min})$$

代入一组真实嵌入式设计数字：设最坏高低温老化下 $\text{BER}_{\text{intra}} \approx 6\%$，为使密钥重建失败率低于 $10^{-9}$（尾部二项分布上界），选取单个码块为 **$\text{BCH}(255, 47, t=36)$**（码长 $n_0 = 255$，信息维 $k_0 = 47$，单块最多纠 $36\text{ bit}$ 错，可容忍单块高达 $14.1\%$ 突发翻转），且实测 SRAM 偏置使每比特最小熵为 $h_{\min} = 0.88$：
- **单个 $255\text{-bit}$ 码块**扣除辅助数据泄漏后仅剩净安全熵：

    $$\Delta H_{\text{block}} \ge 47 - 255 \times (1 - 0.88) = 47 - 30.6 = 16.4\text{ bits}$$

- 要提取真正具备 **$128\text{-bit}$ 密码学安全强度**的 AES/ECC 根密钥，绝不能只读 $255\text{ bit}$ SRAM，而必须并行拼接的码块数为：

    $$B = \left\lceil \frac{128}{16.4} \right\rceil = \mathbf{8\text{ 个码块}}$$

- **总物理资源账本**：需占用未初始化 SRAM 共 $8 \times 255 = 2040\text{ bits} = \mathbf{255\text{ Bytes}}$，普通 Flash 存储辅助数据 $\mathbf{w}$ 同样仅需 **$255\text{ Bytes}$**（若叠加外层重复码级联 Concatenated Repetition + BCH 码，通常占用约 $512\text{ B} \sim 1\text{ KB}$ SRAM）。如果不算这笔熵泄漏账，只拿 $1$ 个码块（净熵 $16.4\text{ bits}$）去喂 SHA-256，看似输出 $256\text{ bit}$ 密钥，实际攻击者拿到 Flash 里的 $\mathbf{w}$ 后只需穷举约 $2^{17}$ 次就能秒破根密钥！

## 三、强 PUF 的机器学习建模崩溃与工程架构准则

为什么现代商用芯片几乎全部放弃裸奔强 PUF 挑战-响应协议，统一收敛到“SRAM 弱 PUF + 模糊提取器 + 标准对称/公钥密码”？

- **线性可分与建模攻击实证**：Rührmair 等人[3]早在硅片实测数据上证明，标准 $64\text{-bit}$ Arbiter PUF 仅需窃听约 **$650\text{--}2{,}000$ 个明文 CRP**，用逻辑回归（Logistic Regression）在数秒内即可训练出预测准确率 **$>99\%$** 的软件克隆模型；即便堆叠 $4\text{--}5$ 路异或构造 XOR Arbiter PUF，在 CMA-ES、可靠性侧信道（Becker, CHES 2015，利用边缘延迟噪声反推单路权重）及深度神经网络/Transformer 攻击下[5][7]，数十万条 CRP 内依然会被攻破。
- **正确量产落地范式**：严禁将原始 PUF 位流直接发往空口。正确链路是：**Boot ROM 上电读取专用 SRAM 段 $\to$ 模糊提取器纠错压缩产出 $128/256\text{-bit}$ 硬件唯一密钥（HUK）$\to$ 送入硬件 KDF（NIST SP 800-108）派生固件解密密钥与 IEEE 802.1AR 设备身份椭圆曲线私钥 $\to$ 立即擦除原始 SRAM 段并由总线防火墙锁死访问权限**。

## 四、失效边界与工程避坑清单

1. **短时间断电数据残留（Data Remanence）**：低温下 SRAM 掉电几十毫秒至数秒内电容电荷未完全泄放，快速热复位可能读出上一轮写入的数据而非随机初值。硬件启动流程必须确认上电复位（POR）掉电阈值，且用于 PUF 的物理 SRAM 地址严禁在运行期被应用程序写入固定规律数据（防止长期高电平偏置引发 NBTI 晶体管定向老化印记[12]）。
2. **Helper Data 篡改攻击（Helper Data Manipulation）**：若攻击者故意修改普通 Flash 中的辅助数据 $\mathbf{w}$，观察设备是否因纠错失败报错或通过侧信道泄露特定比特位置[7]，可逐比特试探恢复 $\mathbf{r}$。因此模糊提取器必须在恢复出 $\mathbf{r}$ 后校验绑定在辅助数据上的消息认证码 $\text{HMAC}(K_{\text{mac}}, \mathbf{w})$，校验失败立即熔断清零，绝不向外部暴露纠错位数细节。
3. **硅片侵入式聚焦离子束（FIB）与光子发射探测**：Helfmeier 等人[12]证实，在实验室高预算微米级开盖背面红外光子发射分析（Photon Emission Analysis）下，攻击者甚至能直接物理观测并克隆 SRAM 单元阵列初值。面对国家级实验室高成本物理拆解威胁的金融/军工节点，仍需选用带主动防篡改金属屏蔽网格（Tamper Mesh）的独立安全元件（SE）。

## 五、参考固件实现：启动早期 SRAM PUF 读取与辅助数据重构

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

## 参考文献

[1] B. Gassend, D. Clarke, M. van Dijk, and S. Devadas, "Silicon Physical Random Functions," Proc. 9th ACM Conf. Computer and Communications Security (CCS), 2002, pp. 148–160.
[2] C. Herder, M.-D. Yu, F. Koushanfar, and S. Devadas, "Physical Unclonable Functions and Applications: A Tutorial," Proc. IEEE, vol. 102, no. 8, pp. 1126–1141, Aug. 2014.
[3] U. Rührmair et al., "PUF Modeling Attacks on Simulated and Silicon Data," IEEE Trans. Information Forensics and Security, vol. 8, no. 11, pp. 1876–1891, Nov. 2013.
[4] J. Guajardo, S. S. Kumar, G.-J. Schrijen, and P. Tuyls, "FPGA Intrinsic PUFs and Their Use for IP Protection," Proc. Cryptographic Hardware and Embedded Systems (CHES), LNCS 4727, 2007, pp. 63–80.
[5] G. T. Becker, "The Gap Between Promise and Reality: On the Insecurity of XOR Arbiter PUFs," Proc. Cryptographic Hardware and Embedded Systems (CHES), LNCS 9293, 2015, pp. 535–555.
[6] Y. Dodis, R. Ostrovsky, L. Reyzin, and A. Smith, "Fuzzy Extractors: How to Generate Strong Keys from Biometrics and Other Noisy Data," SIAM J. Computing, vol. 38, no. 1, pp. 97–139, 2008.
[7] J. Delvaux, "Machine-Learning Attacks on PolyPUFs, OB-PUFs, RPUFs, LHS-PUFs, and PUF-FSMs," IEEE Trans. Information Forensics and Security, vol. 14, no. 8, pp. 2043–2058, Aug. 2019.
[8] R. Maes, *Physically Unclonable Functions: Constructions, Properties and Applications*. Berlin, Germany: Springer, 2013.
[9] D. E. Holcomb, W. P. Burleson, and K. Fu, "Power-Up SRAM State as an Identifying Fingerprint and Source of True Random Numbers," IEEE Trans. Computers, vol. 58, no. 9, pp. 1198–1210, Sep. 2009.
[10] NXP Semiconductors, "LPC55S6x Security Features and SRAM PUF Key Management," Application Note AN13079, Rev. 2, 2023.
[11] J. Delvaux, D. Gu, D. Schellekens, and I. Verbauwhede, "Helper Data Algorithms for PUF-Based Key Generation: Overview and Analysis," IEEE Trans. Computer-Aided Design of Integrated Circuits and Systems, vol. 34, no. 6, pp. 889–902, Jun. 2015.
[12] C. Helfmeier, C. Boit, D. Nedospasov, and J.-P. Seifert, "Cloning Physically Unclonable Functions," Proc. IEEE Int. Symp. Hardware-Oriented Security and Trust (HOST), 2013, pp. 1–6.
