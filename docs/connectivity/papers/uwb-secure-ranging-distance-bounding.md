---
schema_version: '1.0'
id: uwb-secure-ranging-distance-bounding
title: UWB安全测距与距离限界协议
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - uwb-ieee-802-15-4z-ranging
tags:
  - UWB
  - 距离限界
  - STS
  - 中继攻击
  - Distance-Bounding
  - FiRa
  - CCC
---
# UWB安全测距与距离限界协议

## 1. 安全痛点：既然光速不可超越，攻击者是怎么把 50 米外的旧版 UWB“骗近”到 1 米的？

很多人有一个危险的直觉误区：*“中继放大攻击（Relay Attack）只能骗过蓝牙 RSSI；UWB 测的是电磁波真实飞行时间（ToF），攻击者的中继电缆和放大器只会增加延迟（把距离变远），绝不可能超越光速把远处的车钥匙变近！”*

**这个直觉在早期 IEEE 802.15.4a（无 STS 的传统 UWB）上是完全错误的！** 苏黎世联邦理工学院（ETH Zurich，Leu / Singh 等人 [2][3]）在真机上证明：即使不破解上层 AES 载荷加密，攻击者依然能针对传统 UWB 物理层实施**“距离缩短攻击（Distance Reduction Attack）”**，把远在几十米外的钥匙伪造成就在车门旁 $1\text{ m}$ 内！

之所以能“逆转时间”，漏洞出在传统 802.15.4a 测距用的**前导码（SYNC Preamble）是全公开、周期重复的确定性序列**：
1. **Cicada / Ghost Peak（蝉鸣/鬼峰注入）攻击**：传统前导码每个符号长达约 $1\ \mu\text{s}$（对应 $300\text{ m}$ 光程！），且内容全球公开。当 $50\text{ m}$ 外真钥匙正在慢吞吞发送漫长的前导码时，车旁的恶意发射机根本不用等整帧收完，而是**提前几百纳秒向汽车接收机注入一串高功率伪造脉冲**。汽车 UWB 接收机在做前导码滑动互相关累加生成信道冲激响应（CIR）时，在真实直达峰**前面**几米处就会被伪造出一个超过检测门限的“假首达峰（Ghost Early Peak）”，当场把到达时间戳 $t_2$ 提前了几十纳秒，测出距离瞬间缩短十余米！
2. **Early-Detect / Late-Commit（早检晚提 ED/LC）攻击**：攻击者在真钥匙发送固定前导码/SFD 符号的前几个脉冲瞬间就猜出整个已知符号，并抢先几百纳秒在车旁合成发射后半段脉冲，同样实现物理层“时间提前”。

为了在物理定律与密码学上同时封死一切“把距离改短”的可能，**密码学距离限界协议（Distance-Bounding Protocol，Brands & Chaum 1993 [4]）**与 **IEEE 802.15.4z STS（Scrambled Timestamp Sequence，加扰时间戳序列）**应运而生。

---

## 2. 距离限界（Distance Bounding）安全公理与 IEEE 802.15.4z STS 生成机制

### 2.1 距离限界的物理-密码双重铁律

一个安全的距离限界测距协议只需向验证者（Verifier，如汽车）提供一项严格的单边物理保证：**测量出的距离上限 $\hat{d}$ 永远大于或等于真实证明者（Prover，如真车钥匙）所处的实际物理距离 $d_{\text{true}}$（允许攻击者垫长距离导致不开门，但绝不允许以可忽略以上的概率把远距缩短 $\hat{d} < d_{\text{true}} - \epsilon$）**。

要实现这一保证，用于提取飞行时间戳 $t_{\text{RX}}$ 的那段物理层脉冲序列必须同时满足：
1. **零先验不可预测性（Unpredictability）**：脉冲极性（$+1 / -1$）在发射出天线的那一纳秒之前，对外界任何第三方完全等价于真随机白噪声——攻击者无法提前 $1\text{ ns}$ 预知并抢发“早到脉冲”（封死 ED/LC）；
2. **无周期自相关旁瓣（Zero Periodic Repetition）**：序列绝不重复，攻击者注入任何盲猜随机脉冲在接收端长序列互相关器中只会变成均值为零的不相干底噪，无法聚焦出哪怕一个窄伪峰（需要猜对数百个连续脉冲相位，概率低至 $2^{-k}$，封死 Ghost Peak）。

### 2.2 IEEE 802.15.4z AES-128 DRBG STS 硬件流水线

IEEE 802.15.4z 将上述思想直接固化进 UWB 芯片基带硬件（见标准 §15.2.9）：收发双方事先通过安全通道（如蓝牙安全配对 + 安全元件 SE）协商好共享的 $128\text{-bit}$ 会话密钥 `phyHrpUwbStsKey` 与 $128\text{-bit}$ 初始向量 `phyHrpUwbStsV`（内含随每帧严格单调递增的 **32-bit `cryptoStsCounter` 防重放计数器**）：

```text
  [128-bit STS Key]          [128-bit V = Upper96 || 32-bit StsCounter (每段递增 +1)]
          │                                        │
          └──────────────────►┌────────────────────▼───────────────────┐
                              │   AES-128-ECB 确定性随机比特生成器     │
                              │          (CTR-DRBG 硬件引擎)           │
                              └────────────────────┬───────────────────┘
                                                   │ 每次吐出 128 bits 密码学伪随机流
                                                   ▼
                         bit = 0 ──► +1 极性脉冲 │ bit = 1 ──► -1 极性脉冲
                         (每两个活动脉冲间插入 7 个零芯片防码间串扰, 脉冲速率 62.4 MHz)
                                                   │
                                                   ▼
               生成长 32 / 64 / 128 μs (含数千个不可预测 ±1 脉冲) 的 STS 物理波形发射!
```

**接收端双门禁校验（不仅测时间，更验 CIR 物理质量！）**：
接收芯片内部同步用同一把密钥与计数器跑出完全相同的本地期望 STS 模板，与天线收到的射频信号做互相关生成独立的 **STS CIR（完全抛弃不安全的公开 SYNC Preamble CIR，后者仅用于粗捕获 AGC 与载波同步！）**。芯片必须同时通过两道硬门禁才认可该时间戳有效：
1. **主峰能量与噪声底之比（FOM / Peak-to-Noise Ratio）达标**：证明收到的是持有真 `STS Key` 发出的完整匹配序列；
2. **首达径领先峰窗口内无异常抬升伪影（Leading-Edge Consistency Check）**：对比公开前导码算出的粗 ToA 与加密 STS 算出的精 ToA 之差 $|\Delta t_{\text{preamble-STS}}|$ 必须落在几纳秒正常硬件容差内——一旦有人在前导码或 STS 里打高功率盲猜干扰脉冲企图造鬼峰（Ghost Peak），STS 底噪方差立刻异常飙升，硬件直接将质量品质因数（Figure of Merit）判为不及格丢弃本轮测距！

---

## 3. 定量安全算例：盲猜注入造出“提前 1.5 米假峰”的攻击成功率与中继物理下界

### 3.1 算例一：针对 64 μs STS 的高功率盲猜鬼峰（Ghost Peak）攻击概率核算

在 Singh 等人（USENIX Security 2021 [3]）揭示的极端物理层攻击模型中，攻击者知道自己猜不对整段 $64\ \mu\text{s}$ 的加密 STS（在 $62.4\text{ MHz}$ 脉冲重复率下，扣除头尾 $1\ \mu\text{s}$ 保护带，单段有效加密脉冲数高达 $N_p = 62 \times 62.4 \approx \mathbf{3{,}868\text{ 个 }\pm 1\text{ 脉冲}}$），于是试图把发射功率拉高 $30\text{ dB}$（幅度放大 $A = 31.6\times$）发一串随机盲猜脉冲 $\mathbf{g} \in \{-1, +1\}^{N_p}$，指望靠“瞎猫碰死耗子”在距主峰提前 $\tau_{\text{early}} = 5\text{ ns}$（缩短 $1.5\text{ m}$）的抽头处碰巧叠加出一个超过首达检测阈值 $\gamma$ 的假相关峰。

我们来手算这个盲猜互相关随机游走的统计分布：
- 攻击者随机脉冲 $g_i$ 与真密钥模板脉冲 $s_i \in \{-1, +1\}$ 独立不相关，单脉冲乘积 $X_i = g_i s_i$ 以各 $0.5$ 概率取 $+1$ 或 $-1$（均值 $\mu = 0$，方差 $\sigma_0^2 = 1$）；
- 经过 $N_p = 3{,}868$ 个脉冲相干累加后：
    - **持有真密钥的合法信号主峰幅度**：所有脉冲完全同相相加，$R_{\text{legit}} = N_p = \mathbf{3{,}868}$；
    - **攻击者盲猜序列在任意提前抽头处的相关值**：$R_{\text{atk}} = A \sum_{i=1}^{N_p} X_i$，由中心极限定理服从均值为 $0$、标准差为 $\sigma_{\text{atk}} = A \sqrt{N_p}$ 的高斯分布！
- **关键防御要点**：如果低端接收机愚蠢地使用“固定绝对电压门限”去抓首达峰，攻击者把功率放大 $A=100\times$ 确实会让 $\sigma_{\text{atk}}$ 变大越过固定死门限！但 **符合 FiRa / 802.15.4z 安全认证的接收机采用的是“相对于当前 STS 段自身测量噪声均方根 $\hat{\sigma}_{\text{noise}}$ 的自适应恒虚警（CFAR）归一化门限”**：
    - 当攻击者把注入功率放大 $A$ 倍时，整个 STS 相关窗口内的背景噪声标准差 $\hat{\sigma}_{\text{noise}}$ 同步被它自己垫高了 $A$ 倍（分子分母里的放大倍数 $A$ 被直接约掉！）；
    - 攻击者在指定提前抽头处要想产生一个超过当地噪声标准差 $k = 6$ 倍（$6\sigma$ 门限，且同时不触发噪声底抬高异常报警）的归一化假峰，其单次成功概率受高斯尾分布（Chernoff/Q 函数界）严格封死：

        $$P_{\text{false\_early}} = Q(6.0) = \frac{1}{\sqrt{2\pi}}\int_{6}^{\infty} e^{-u^2/2}\,\mathrm{d}u \approx \mathbf{9.87 \times 10^{-10}}$$

    配合连续多轮（如连续 3~5 个 Ranging Block，计数器每轮跳变）独立验证，攻击者连续蒙混过关的概率低于 $10^{-27}$，在物理工程上彻底归零！

### 3.2 算例二：纯物理放大中继器的最小时间惩罚下界

若攻击者完全放弃篡改波形，老老实实用一套超高速宽带射频采样/光纤中继器把卧室里的钥匙信号原封不动搬到车边：
- 设真钥匙在楼上距车直线 $d_{\text{true}} = 25.0\text{ m}$；
- 即使攻击者拥有**零延迟神级放大器**（实际宽带低噪放+滤波电缆至少额外引入 $5 \sim 20\text{ ns}$ 器件群延时），电磁波从真钥匙传到卧室门口攻击者天线 A（$2\text{ m}$），再经光纤/无线传到楼下车旁攻击者天线 B（至少走 $25\text{ m}$ 几何折线，光纤折射率 $n \approx 1.47$ 更慢！），单程飞行时间至少为 $\frac{25\text{ m}}{c} \approx 83.4\text{ ns}$；
- 车辆 DS-TWR 测出的距离必然是 $\hat{d} = d_{\text{true}} + d_{\text{cable\_delay}} \ge \mathbf{26.5\text{ m}} \gg 2.0\text{ m}$（车门解锁安全围栏半径），车门纹丝不动。

---

## 4. 失效边界与系统级安全漏洞警示

1. **物理测距再硬，也防不住“主机侧蓝牙/SE 逻辑层被绕过”**：UWB STS 只能证明“那颗持有 `STS Key` 的 UWB 芯片确实在 1.5 米内”。如果车厂在固件实现上犯了低级错误——例如没有把 `STS Key` 派生隔离在独立安全元件（Secure Element / TEE）内，或者车门 BCM 控制器只听蓝牙 MCU 发来的一条无签名明文 CAN 指令“已测完距请开门”，攻击者直接通过 OBD 接口或蓝牙协议栈漏洞注入 CAN 报文就能绕开整个 UWB！
2. **`cryptoStsCounter` 失步重同步与防回滚边界**：每个测距块消耗一次计数器，绝对禁止同一把会话密钥复用同一个 `StsCounter` 值（否则攻击者可录制历史合法 STS 波形尝试相干分析）。当车主在远离车辆处误触或丢包导致双端计数器偏差超过接收滑动窗口时，必须通过带防重放挑战随机数（Nonce）的带外安全信道（BLE SMP/CCC 安全通道）重新派生全新的 `STS Session Key`。

---

## 参考文献

[1] IEEE Std 802.15.4z-2020, *IEEE Standard for Low-Rate Wireless Networks—Amendment 1: Enhanced UWB PHYs and Associated Ranging Techniques (Section 15.2.9 Scrambled Timestamp Sequence)*, Aug. 2020.  
[2] P. Leu, M. Singh, M. Roeschlin, K. Paterson, and S. Capkun, "Message Time of Arrival Codes: A Fundamental Primitive for Secure Distance Measurement," in *Proc. IEEE Symposium on Security and Privacy (S&P)*, 2020, pp. 500–516.  
[3] M. Singh, M. Roeschlin, E. Zalzala, P. Leu, and S. Capkun, "Security Analysis of IEEE 802.15.4z/HRP UWB Time-of-Flight Distance Measurement (Ghost Peak Attacks and Countermeasures)," in *Proc. ACM WiSec*, 2021.  
[4] S. Brands and D. Chaum, "Distance-Bounding Protocols," in *Proc. Advances in Cryptology — EUROCRYPT '93*, Springer, 1994, pp. 344–359.
