---
schema_version: '1.0'
id: side-channel-attack-defense
title: 侧信道攻击与防护
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - secure-boot-root-of-trust
  - puf-device-authentication
tags:
- 侧信道
- DPA
- CPA
- 掩码
- ChipWhisperer
- 硬件安全
- 常量时间
---
# 侧信道攻击与防护

AES-128 在纯数学黑盒模型下暴力穷举密钥需要 $2^{128}$ 次运算，穷尽全人类算力也无法破解；但把同一段标准 C 语言编写的未防护 AES-128 烧进一颗暴露在室外的智能门锁或电表微控制器（如 Cortex-M4 / AVR）中，攻击者只需在其 `VCC` 供电回路串联一颗 $10\text{ }\Omega$ 采样电阻、挂上百美元级开源采集板（如 ChipWhisperer[3]）捕获 **50 到 200 条加密电流波形**，笔记本电脑运行不到 3 秒即可逐字节完整恢复出 16 字节根密钥！

**侧信道攻击（Side-Channel Attack, SCA）** 绕开了密码算法的抽象代数边界，直接测量硅晶体管翻转时的物理副产物——**动态功耗电流、指令执行周期、近场电磁辐射（EM）与微架构缓存命中时延**——利用秘密中间值与物理观测量之间的统计相关性分而治之（Divide-and-Conquer）击穿密钥空间[1][2][7]。

## 一、物理泄漏根源：CMOS 动态功耗与两类功耗模型

数字 CMOS 逻辑门的静态漏电流极小，功耗主要产生于寄存器或总线从 `0 → 1` 或 `1 → 0` 电平翻转时对负载电容 $C_L$ 充放电的瞬态电流冲击。单周期内翻转比特的动态能量消耗近似正比于：

$$E_{\text{dyn}} \propto C_L V_{dd}^2 \cdot N_{\text{flip}}$$

在同步时钟微控制器上，这形成了两类最经典的功耗泄漏模型[2][7]：

1. **汉明重量模型（Hamming Weight, HW）**：当微控制器通过预充零（Pre-charged to `0x00`）的内部数据总线加载一个 8 位敏感字节 $v \in \{0, \dots, 255\}$ 时，瞬时电流峰值正比于 $v$ 中二进制 `1` 的个数 $\text{HW}(v) = \sum_{j=0}^7 v_j \in [0, 8]$；
2. **汉明距离模型（Hamming Distance, HD）**：当 CMOS 寄存器由上一拍旧值 $v_{\text{prev}}$ 直接覆写为新值 $v_{\text{curr}}$（常见于硬件 AES 轮寄存器翻转）时，瞬时电流正比于发生翻转的位数 $\text{HD}(v_{\text{prev}}, v_{\text{curr}}) = \text{HW}(v_{\text{prev}} \oplus v_{\text{curr}})$。

```
明文第 i 字节 P_i ──►( ⊕ 真实子密钥字节 K* )──►[ AES S-Box 非线性查表 ]──► 敏感中间字节 V = SBox(P_i ⊕ K*)
                                                                                  │
                                                       数据总线电容充放电 ◄─────────┘
                                                               │
示波器/ChipWhisperer ◄── 分流电阻压降 V_shunt(t) = α·HW(V) + β + N_noise(t)
```

看清“分而治之”如何把指数复杂度降成常数级枚举：在 AES-128 第一轮 `SubBytes` 处，第 $i$ 个输出字节 $V_i = \text{SBox}(P_i \oplus K_i)$ **仅依赖第 $i$ 个已知明文字节 $P_i$ 和第 $i$ 个未知密钥字节 $K_i \in \{0, \dots, 255\}$**！攻击者无需联合猜测 $2^{128}$ 种全密钥，而是对 16 个字节**逐字节独立穷举 $256$ 种候选值**——总搜索空间从 $2^{128} \approx 3.4 \times 10^{38}$ 骤降为 $16 \times 256 = \mathbf{4096}$ 次查表计算！

## 二、相关功耗分析（CPA）数学推导与攻破所需最小轨迹数算例

Brier 等人在 CHES 2004 提出的**相关功耗分析（Correlation Power Analysis, CPA）**[2] 是评估嵌入式软件密码最锋利的标尺：

1. **采集矩阵**：输入 $N$ 条随机明文，同步采集每条加密过程的 $T$ 个采样点电流波形，构成实测轨迹矩阵 $W \in \mathbb{R}^{N \times T}$（$w_{n,t}$ 为第 $n$ 次加密在采样时刻 $t$ 的电压值）；
2. **构建假设功耗矩阵**：针对目标字节的每一个猜测值 $\hat{k} \in \{0, \dots, 255\}$，对全部 $N$ 个已知明文字节计算理论汉明重量向量 $\mathbf{h}(\hat{k})$：

    $$h_{n, \hat{k}} = \text{HW}\!\left(\text{SBox}(p_n \oplus \hat{k})\right), \qquad n = 1, \dots, N$$

3. **计算皮尔逊相关系数矩阵 $R \in \mathbb{R}^{256 \times T}$**：

    $$\hat{\rho}(\hat{k}, t) = \frac{\sum_{n=1}^N \left(h_{n, \hat{k}} - \bar{h}_{\hat{k}}\right)\left(w_{n,t} - \bar{w}_t\right)}{\sqrt{\sum_{n=1}^N \left(h_{n, \hat{k}} - \bar{h}_{\hat{k}}\right)^2 \sum_{n=1}^N \left(w_{n,t} - \bar{w}_t\right)^2}}$$

由于 AES S-Box 具有极强的非线性混淆特性，只要猜测错了哪怕 $1\text{ bit}$（$\hat{k} \neq k^*$），$h_{n, \hat{k}}$ 与真实中间值的汉明重量几乎统计独立，全时间轴相关系数收敛于 $0$（仅在 $\pm \frac{3}{\sqrt{N}}$ 白噪声带内波动）；唯有命中真密钥 $\hat{k} = k^*$ 且对齐 S-Box 读总线采样时刻 $t^*$ 时，$|\hat{\rho}(k^*, t^*)|$ 会拔地而起刺破噪声带！

### 定量算例：信噪比（SNR）如何决定攻破密钥所需的轨迹条数 $N_{\min}$？
设单采样点实测功耗 $W = \alpha H + B_{\text{noise}}$，其中有用信号方差 $\sigma_{\text{sig}}^2 = \alpha^2 \text{Var}(\text{HW}) = 2\alpha^2$（8 比特均匀随机变量的汉明重量服从 $\text{Binomial}(8, 0.5)$，方差恒为 $8 \times 0.25 = 2.0$），环境与无关电路开关高斯噪声方差为 $\sigma_{\text{noise}}^2$。定义侧信道信噪比 $\text{SNR} = \frac{\sigma_{\text{sig}}^2}{\sigma_{\text{noise}}^2}$。

真密钥在泄漏时刻的理论总体相关系数 $\rho_{\max}$ 与攻破 $256$ 选 $1$ 猜测所需最小轨迹数 $N_{\min}$（Mangard et al. 统计置信界，要求真峰以 $>99.9\%$ 概率高于其余 $255$ 个假猜测的最大噪声极值，$z_{1-\alpha} \approx 3.72$）满足近似关系[7]：

$$\rho_{\max} = \frac{1}{\sqrt{1 + \frac{1}{\text{SNR}}}}, \qquad N_{\min} \approx 3 + 8 \left(\frac{z_{1-\alpha}}{\ln\frac{1+\rho_{\max}}{1-\rho_{\max}}}\right)^2 \approx \frac{28}{\rho_{\max}^2}$$

代入两类真实硬件对比：
- **8/32 位单核顺序执行 MCU（如 STM32F3/F4 软件查表 AES）**：无乱序流水线背景干扰，实测 $\text{SNR} \approx 0.25$，则 $\rho_{\max} = \frac{1}{\sqrt{1 + 4}} \approx 0.447$，攻破所需轨迹数仅需 $N_{\min} \approx \frac{28}{0.20} = \mathbf{140\text{ 条}}$！
- **多核乱序 Cortex-A 网关或叠加硬件高斯噪声引擎**：并发总线噪声将信噪比压低 $100$ 倍至 $\text{SNR} = 0.0025$，此时 $\rho_{\max} \approx 0.050$，所需轨迹数按 $1/\rho_{\max}^2$ 平方放大至 $N_{\min} \approx \frac{28}{0.0025} = \mathbf{11{,}200\text{ 条}}$——**单纯靠加噪（Hiding）只能把攻击门槛从百条推到万条（在硬件 AES 每秒可采数千条下仍只需几秒），无法从根本上消灭一阶相关性！**

## 三、时序侧信道（Timing Attack）与常量时间（Constant-Time）编码铁律

与需要物理接触接探头的功耗/电磁分析不同，**时序侧信道无需触碰硬件，隔着互联网测响应微秒差就能实施远程攻击**[6]！嵌入式 C 代码中最致命的三大非常量时间反模式及其修复准则如下：

1. **秘密字节提前短路比较（`memcmp` 验证 HMAC / PIN 码漏洞）**：
    标准 `memcmp(mac_recv, mac_calc, 32)` 一遇到第 1 个不相等的字节就立即 `return`。攻击者逐位试探第 0 字节的 $256$ 种取值：前 0 字节猜对时循环会多跑一次进入第 1 字节比较，耗时微增几个纳秒，统计多次中位数即可将 $2^{256}$ 暴力猜解坍缩为 $32 \times 256 = 8192$ 次请求！
   ```c
   /* 常量时间 32B MAC 校验：无任何依赖秘密值的提前跳转分支 */
   int ct_verify_tag32(const uint8_t a[32], const uint8_t b[32]) {
       volatile uint8_t diff = 0;
       for (size_t i = 0; i < 32; i++) {
           diff |= (uint8_t)(a[i] ^ b[i]);
       }
       /* 将非零值统一折叠到最低位并取反：相等返回 1，不等返回 0 */
       return (int)(1U & ((diff - 1U) >> 8));
   }
   ```
2. **以秘密值为下标查缓存表（Cache-Timing，如 AES $T$-table 查表实现）**：在带数据缓存（D-Cache）的 Cortex-M7 / Cortex-A 上，`Te0[state[0] ^ rk[0]]` 会把秘密索引映射到不同 Cache Line，引发命中/未命中的几十周期差异[6]——**软件实现应改用 Bitsliced AES（纯位运算，零内存查表）或直接调用硬件 AES 指令集**。
3. **非对称密码秘密标量分支**：RSA 朴素“平方-乘”或 ECC 朴素 Double-and-Add 在私钥比特为 `1` 时多做一次点加（不仅耗时更长，单条 SPA 功耗波形上都能肉眼数出私钥的 `0/1` 序列！）——必须改用 **Montgomery Ladder（无论比特是 0 还是 1，每轮严格固定执行一次点加和一次倍点）**。

## 四、抗 DPA/CPA 布尔掩码（Masking）原理与 TVLA 泄漏检测门禁

要从代数根源上斩断一阶 CPA 相关性，必须引入**秘密共享掩码（Boolean Masking）**[5][10]：在每轮加密开始前由片上 TRNG 均匀随机抽取掩码字节 $m \sim \mathcal{U}(\{0,1\}^8)$，将敏感中间状态 $v$ 拆成两份分片 $(v_0, v_1) = (v \oplus m,\; m)$ 全程隔离运算，任何时刻绝不让未掩码的真实值 $v$ 在任何寄存器或总线上合体出现！
- 因为单分片 $v_0 = v \oplus m$ 服从与 $v$ 完全统计独立的均匀分布，任意单时刻采样点功耗与真密钥的一阶相关系数恒严格等于 **$0$**；
- 攻击者被迫升级为**二阶 DPA/CPA**（联合两个不同时刻 $t_1, t_2$ 的中心化功耗乘积 $(W(t_1) - \bar{W}_1)(W(t_2) - \bar{W}_2)$），此时有效信噪比变为 $\text{SNR}_{2\text{nd}} \approx \text{SNR}^2 / 2$，所需轨迹数按噪声方差的**四次方**暴涨至十万至百万条以上[5]！

### 量产测试门禁：TVLA Welch's $t$ 检验（ISO/IEC 17825）
在芯片或密码固件准出审计（遵循 **ISO/IEC 17825:2024** 与 **NIST FIPS 140-3** 非侵入式缓解规范[11][12]）时，工程团队使用**测试向量泄漏评估（TVLA, Test Vector Leakage Assessment）**[4] 作为自动化回归哨兵：交替采集一组**固定明文加密轨迹**（$N_A$ 条，均值 $\hat{\mu}_A(t)$、样本方差 $s_A^2(t)$）与一组**随机明文加密轨迹**（$N_B$ 条，均值 $\hat{\mu}_B(t)$、样本方差 $s_B^2(t)$），逐采样点计算 Welch 双样本 $t$ 统计量：

$$t(t) = \frac{\hat{\mu}_A(t) - \hat{\mu}_B(t)}{\sqrt{\frac{s_A^2(t)}{N_A} + \frac{s_B^2(t)}{N_B}}}$$

在无任何数据依赖泄漏的原假设下，$t$ 服从标准正态分布；一旦时间轴上任意一点出现 **$|t| > 4.5$**（单点偶然越界概率 $< 6.8 \times 10^{-6}$），即判定在当前轨迹量级下检出显著侧信道统计差异，必须反查汇编指令与硬件寄存器复用。

## 五、编译器与微架构破坏掩码的真实失效边界

许多团队在 C 代码层面写对了布尔掩码 `v0 = v ^ m;`，一上示波器做 TVLA 却在几百条内就冲破 $|t| > 4.5$，根因出在软件抽象层之下的两处暗礁：

1. **编译器优化与物理寄存器覆写（Register Overwrite Leakage）**：`-O2/-O3` 编译器可能调换异或求值顺序产生短暂去掩码中间值；更隐蔽的是，即使 C 变量分开，若编译器把分片 $v_0 = v \oplus m$ 分配在刚存过分片 $v_1 = m$ 的同一个 ARM 通用寄存器 `R3` 上，寄存器翻转时的**汉明距离**恰好等于 $\text{HD}(m,\; v \oplus m) = \text{HW}(m \oplus v \oplus m) = \mathbf{HW(v)}$——硬件总线瞬间自己把掩码异或消掉了！抗侧信道掩码关键路径必须在手写汇编中隔离寄存器并在两次分片加载之间插入随机清零屏障。
2. **组合逻辑门毛刺（Hardware Glitches）**：在 FPGA/ASIC 硬件 S-Box 电路中，两路输入信号到达异或门存在皮秒级布线延迟差，组合逻辑稳定前的瞬态毛刺翻转次数会重新耦合两个掩码分片——硬件级防护必须采用满足无毛刺非完备性（Non-completeness）的 **Threshold Implementation (TI) / Domain-Oriented Masking (DOM)** 并在分片域间插入同步触发器寄存器隔离[9]。

## 参考文献

[1] P. Kocher, J. Jaffe, and B. Jun, "Differential Power Analysis," Proc. Advances in Cryptology (CRYPTO), LNCS 1666, 1999, pp. 388–397.
[2] E. Brier, C. Clavier, and F. Olivier, "Correlation Power Analysis with a Leakage Model," Proc. Cryptographic Hardware and Embedded Systems (CHES), LNCS 3156, 2004, pp. 16–29.
[3] C. O'Flynn and Z. D. Chen, "ChipWhisperer: An Open-Source Platform for Hardware Embedded Security Research," Proc. Constructive Side-Channel Analysis and Secure Design (COSADE), LNCS 8622, 2014, pp. 243–260.
[4] T. Schneider and A. Moradi, "Leakage Assessment Methodology: A Clear Roadmap for Side-Channel Evaluations," Proc. Cryptographic Hardware and Embedded Systems (CHES), LNCS 9293, 2015, pp. 495–513.
[5] M. Rivain and E. Prouff, "Provably Secure Higher-Order Masking of AES," Proc. Cryptographic Hardware and Embedded Systems (CHES), LNCS 6225, 2010, pp. 413–427.
[6] D. J. Bernstein, "Cache-Timing Attacks on AES," Technical Report, Univ. of Illinois at Chicago, Apr. 2005.
[7] S. Mangard, E. Oswald, and T. Popp, *Power Analysis Attacks: Revealing the Secrets of Smart Cards*. Boston, MA, USA: Springer, 2007.
[8] S. Nikova, C. Rechberger, and V. Rijmen, "Threshold Implementations Against Side-Channel Attacks and Glitches," Proc. Information and Communications Security (ICICS), LNCS 4307, 2006, pp. 529–545.
[9] H. Gross, S. Mangard, and T. Korak, "Domain-Oriented Masking: Compact Masked Hardware Implementations with Arbitrary Protection Order," Proc. ACM Workshop Theory of Implementation Security (TIS), 2016, pp. 3.
[10] S. Chari, C. S. Jutla, J. R. Rao, and P. Rohatgi, "Towards Sound Approaches to Counteract Power-Analysis Attacks," Proc. Advances in Cryptology (CRYPTO), LNCS 1666, 1999, pp. 398–412.
[11] ISO/IEC, *Information technology — Security techniques — Testing methods for the mitigation of non-invasive attack classes against cryptographic modules*, ISO/IEC 17825:2024, 2024.
[12] NIST, *Security Requirements for Cryptographic Modules*, Federal Information Processing Standards Publication (FIPS) 140-3, Mar. 2019.
