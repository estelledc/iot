---
schema_version: '1.0'
id: secure-multiparty-computation
title: 安全多方计算 MPC 在 IoT 中的应用
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 24
prerequisites:
  - homomorphic-encryption-practical
  - differential-privacy-iot
tags:
  - MPC
  - 安全多方计算
  - 秘密共享
  - SPDZ
  - 隐私计算
  - 混淆电路
  - IoT隐私
---
# 安全多方计算 MPC 在 IoT 中的应用

## 1. 现实问题：没有可信第三方，又算不动全同态加密时怎么办

考虑跨机构工业物联网协作的典型场景：同一化工园区内三家独立企业的环境监测网关，需要联合定位挥发性有机物（VOCs）跨厂界异常扩散源头，或者多家配电网运营商需要联合核算跨区潮流安全裕度。各方既不愿意把关乎商业机密的实时产线传感器原始流明文交给某一家代算，也无法承受全同态加密（FHE）在深层非线性比较电路上高出数千倍的 CPU 算力消耗。

安全多方计算（Secure Multi-Party Computation, MPC）[1][2] 走了与同态加密截然相反的工程路线：**用多方之间的多轮网络通信，换取接近明文速率的极轻量本地模算术运算**。只要合谋作恶的参与方数量不超过安全门限，现实协议的交互视图在数学上与“存在一个绝对可信的理想黑盒帮大家算完只公布最终答案”完全不可区分。但在物联网场景落地 MPC，真正的天花板从来不是单次整数加乘法有多慢，而是**每一次串行乘法与大小比较带来的跨广域网往返时延（WAN RTT）累加**。

---

## 2. 核心原语一：Shamir $(t, n)$ 门限秘密共享与有限域 $\mathbb{F}_p$ 手算算例

秘密共享是绝大多数多方算术 MPC 协议（如 BGW[3] 等诚实多数协议）的底座。Shamir（CACM 1979）[4] 利用“平面上 $t$ 个横坐标互异的点唯一确定一条 $t-1$ 次多项式”的代数定理，在素数有限域 $\mathbb{F}_p$（所有运算对素数 $p$ 取模）上实现了**信息论安全**的 $(t, n)$ 门限拆分。

### 2.1 代数构造与拉格朗日插值公式
1. **份额生成（Share）**：持有私有传感器读数 $s \in \mathbb{F}_p$ 的终端，使用硬件真随机数发生器独立均匀采样 $t - 1$ 个随机系数 $a_1, a_2, \dots, a_{t-1} \sim \mathcal{U}(\mathbb{F}_p)$，构造 $t - 1$ 次随机多项式（将秘密 $s$ 藏在常数项 $f(0)$ 处）：

    $$
    f(X) = \left(s + a_1 X + a_2 X^2 + \dots + a_{t-1} X^{t-1}\right) \bmod p
    $$

    向第 $i \in \{1, 2, \dots, n\}$ 个边缘计算节点通过独立加密通道发送份额 $(i, y_i)$，其中 $y_i = f(i)$。
    - **为什么必须在有限域 $\mathbb{F}_p$ 而不是普通实数/整数上做？** 如果在普通整数上算 $s + a_1 X$，只要观察 $y_i$ 的数值大小量级就能倒推出 $s$ 的上界范围！而在模素数 $\mathbb{F}_p$ 上，哪怕 $t-1$ 个节点合谋拿出全部 $t-1$ 个份额，对于猜测的任意候选秘密 $s' \in \{0, \dots, p-1\}$，都恰存在**唯一一条**合法的 $t-1$ 次多项式同时穿过 $(0, s')$ 和这 $t-1$ 个已知点——攻击者即使拥有无限算力也得不到关于 $s$ 的哪怕 $1\text{ bit}$ 信息。
2. **零通信加法同态**：若两台传感器分别用 $t-1$ 次多项式 $f(X), g(X)$ 向同一组节点分发了秘密 $s_A, s_B$，各计算节点 $i$ 只需在**纯本地**计算 $z_i = (y_{A,i} + y_{B,i}) \bmod p$，所得 $z_i$ 天然就是新多项式 $h(X) = (f+g)(X)$ 在点 $i$ 处的求值，其常数项恰为 $(s_A + s_B) \bmod p$，全程零网络报文！
3. **门限重构（Reconstruct）**：任意收集到 $t$ 个存活节点子集 $I \subseteq \{1, \dots, n\}$（$|I| = t$）的份额后，在 $X = 0$ 处执行模 $p$ 拉格朗日插值还原常数项：

    $$
    s = f(0) = \sum_{j \in I} y_j \cdot \lambda_j \bmod p, \qquad \lambda_j = \prod_{m \in I, \, m \neq j} (-m) \cdot (j - m)^{-1} \bmod p
    $$

    其中 $(j - m)^{-1}$ 表示在模 $p$ 下的乘法逆元（由扩展欧几里得算法或费马小定理 $(j-m)^{p-2} \bmod p$ 求得）。

### 2.2 不跳步小质数域手算算例
设某高压开关柜传感器测得局部放电脉冲计数 $s = 14$，采用 **$(t = 2, n = 3)$ 门限方案**在有限域 **$\mathbb{F}_{17}$**（素数 $p = 17$）上拆分给 3 台互不隶属的边缘服务器 $P_1, P_2, P_3$：

1. **终端拆分**：传感器抽取随机斜率 $a_1 = 9 \in \mathbb{F}_{17}$，构造一次多项式 $f(X) = (14 + 9X) \bmod 17$：
    - 发给 $P_1$ ($X = 1$)：$y_1 = (14 + 9 \times 1) \bmod 17 = 23 \bmod 17 = 6$；
    - 发给 $P_2$ ($X = 2$)：$y_2 = (14 + 9 \times 2) \bmod 17 = 32 \bmod 17 = 15$；
    - 发给 $P_3$ ($X = 3$)：$y_3 = (14 + 9 \times 3) \bmod 17 = 41 \bmod 17 = 7$。
   单独看 $P_1$ 持有的 $6$、$P_2$ 持有的 $15$ 或 $P_3$ 持有的 $7$，均服从 $\mathbb{F}_{17}$ 上的均匀分布。

2. **容错重构（假设 $P_2$ 网络断连，仅由存活集 $I = \{1, 3\}$ 恢复秘密）**：
    - 先求模 $17$ 乘法逆元：对于 $j = 1, m = 3$，分子为 $-3$，分母为 $1 - 3 = -2$，比值 $(-3) \cdot (-2)^{-1} \equiv 3 \cdot 2^{-1} \pmod{17}$。因 $2 \times 9 = 18 \equiv 1 \pmod{17}$，故 $2^{-1} \equiv 9 \pmod{17}$；
    - 计算 $P_1$ 的拉格朗日权重 $\lambda_1$：

        $$
        \lambda_1 = 3 \times 9 \bmod 17 = 27 \bmod 17 = 10
        $$

    - 计算 $P_3$ ($j = 3, m = 1$) 的拉格朗日权重 $\lambda_3$：分子为 $-1 \equiv 16$，分母为 $3 - 1 = 2$（逆元仍为 $9$）：

        $$
        \lambda_3 = 16 \times 9 \bmod 17 = 144 \bmod 17 = 8
        $$

        （自检恒等式：所有拉格朗日基在 $0$ 处之和必为 $1$，核对 $(10 + 8) \bmod 17 = 18 \bmod 17 = 1$，完全正确！）
    - 加权插值恢复秘密 $s$：

        $$
        s = (y_1 \cdot \lambda_1 + y_3 \cdot \lambda_3) \bmod 17 = (6 \times 10 + 7 \times 8) \bmod 17 = 116 \bmod 17 = 14
        $$

        （因 $17 \times 6 = 102$，$116 - 102 = 14$），在容忍 1 个节点离线的情况下一字不差还原出原始读数 $14$。

---

## 3. 核心原语二：Beaver 乘法三元组与 1 轮在线秘密乘法

加法秘密共享 $[x] = (x_1, \dots, x_n)$（满足 $\sum_{i=1}^n x_i \equiv x \pmod p$，可对抗高达 $n - 1$ 方不诚实多数合谋，如 SPDZ 协议族[5]）做线性加减和明文常数倍乘完全免费，但**做两个秘密的乘法 $[z] = [x \cdot y]$ 无法纯本地完成**，因为 $(x_1 + x_2)(y_1 + y_2) = x_1 y_1 + x_1 y_2 + x_2 y_1 + x_2 y_2$ 出现了跨节点交叉项 $x_1 y_2$ 和 $x_2 y_1$。

Beaver（CRYPTO 1991）[6] 提出的**预计算随机乘法三元组（Beaver Multiplication Triples）**将昂贵的密码学开销全部挪到了业务数据产生之前的**离线阶段（Offline Phase）**，使实时数据到来后的**在线阶段（Online Phase）**每次乘法只需 **1 轮极轻量的明文差值广播**。

### 3.1 在线 1 轮广播协议流程
假设离线阶段（利用 Silent OT 不经意传输扩展[7]或同态加密，在夜间空闲带宽生成并存入本地磁盘）已为各方分发好一组与业务数据彻底独立的均匀随机三元组加法份额 $([a], [b], [c])$，满足 $c \equiv a \cdot b \pmod p$，且无任何参与方知道 $a, b, c$ 的真值。当在线阶段需要计算私有特征乘积 $[x \cdot y]$ 时：

```
  [离线预备] 各节点 P_i 持有随机三元组份额 (a_i, b_i, c_i)，满足 ∑c_i = (∑a_i)(∑b_i) mod p
       │
       ▼
  [在线第 1 步：1 轮并行公开广播]
   各节点本地计算掩码差 d_i = (x_i - a_i) mod p，e_i = (y_i - b_i) mod p 并向全网广播；
   各方汇总得到公开常数 d = ∑d_i = (x - a) mod p，e = ∑e_i = (y - b) mod p
   (因 a, b 为一次性均匀随机掩码，公开 d, e 等同于一次性密码本加密，零信息泄露！)
       │
       ▼
  [在线第 2 步：纯本地线性组装乘积份额 z_i]
   P_1 计算：z_1 = (c_1 + d · b_1 + e · a_1 + d · e) mod p
   P_i (i≥2)：z_i = (c_i + d · b_i + e · a_i) mod p         ──► 满足 ∑z_i ≡ x · y (mod p)
```

**代数正确性一行证毕**（注意公开交叉常数项 $d \cdot e$ 只能由约定好的唯一一个节点如 $P_1$ 加上一次，其余节点不加）：

$$
\sum_{i=1}^n z_i \equiv \sum_{i=1}^n c_i + d \sum_{i=1}^n b_i + e \sum_{i=1}^n a_i + d \cdot e \equiv ab + (x - a)b + (y - b)a + (x - a)(y - b) \equiv xy \pmod p
$$

（在抗**恶意敌手**的 SPDZ 协议[5]中，防止某个恶意网关在广播 $d_i$ 时故意瞎编假数字篡改结果的方法是：给每个秘密份额额外绑定一个全局随机密钥 $\alpha$ 的信息论消息认证码份额 $[\gamma(x)] = [\alpha \cdot x]$，计算结束公开结果前批量做一次线性组合 MAC 零校验，任何篡改都会以 $1 - \frac{1}{p}$ 的概率当场露馅中止协议）。

### 3.2 Beaver 乘法手算核对（两方网关 $\mathbb{F}_{17}$ 实例）
设两台工业网关 $P_1, P_2$ 在 $\mathbb{F}_{17}$ 上联合计算功率乘积 $P = U \cdot I$，真实电压 $x = 6$（加法份额 $x_1 = 10, x_2 = 13$，因 $10+13=23 \equiv 6 \pmod{17}$），真实电流 $y = 5$（加法份额 $y_1 = 2, y_2 = 3$），目标真值 $6 \times 5 = 30 \equiv 13 \pmod{17}$。
离线池中取出一组 Beaver 三元组（幕后真值 $a = 4, b = 7, c = 28 \equiv 11$）：$P_1$ 持 $(a_1 = 1, b_1 = 12, c_1 = 5)$，$P_2$ 持 $(a_2 = 3, b_2 = 12, c_2 = 6)$（验证 $12+12=24 \equiv 7$，$5+6=11$）：

1. **1 轮差值广播**：
    - $P_1$ 广播 $d_1 = (10 - 1) \bmod 17 = 9$，$e_1 = (2 - 12) \bmod 17 = 7$；
    - $P_2$ 广播 $d_2 = (13 - 3) \bmod 17 = 10$，$e_2 = (3 - 12) \bmod 17 = 8$；
    - 双方相加得到公开掩码差 $d = (9 + 10) \bmod 17 = 2$，$e = (7 + 8) \bmod 17 = 15$（只看到 $2$ 和 $15$，$P_1$ 仍完全推不出 $y=5$，$P_2$ 也推不出 $x=6$）。
2. **本地组装输出份额**：
    - $P_1$（负责加常数项 $d \cdot e = 2 \times 15 = 30$）：

        $$
        z_1 = (c_1 + d \cdot b_1 + e \cdot a_1 + d \cdot e) \bmod 17 = (5 + 2 \times 12 + 15 \times 1 + 30) \bmod 17 = 74 \bmod 17 = 6
        $$

    - $P_2$（不加 $d \cdot e$）：

        $$
        z_2 = (c_2 + d \cdot b_2 + e \cdot a_2) \bmod 17 = (6 + 2 \times 12 + 15 \times 3) \bmod 17 = 75 \bmod 17 = 7
        $$

3. **结果验证**：$(z_1 + z_2) \bmod 17 = (6 + 7) \bmod 17 = 13$，与明文真值 $30 \bmod 17 = 13$ 严丝合缝！整个在线阶段每方仅发出 $2$ 个单字节数字，耗时在微秒级。

---

## 4. 真正的落地生死线：跨广域网 RTT 时延瓶颈与混合架构

既然单次 Beaver 乘法本地运算只需几微秒、通信仅几十字节，为什么不能直接在物联网传感器之间跑深度神经网络 MPC 推理？**死穴在于串行电路轮次（Sequential Rounds）与广域网往返延迟（RTT）的乘积！**

### 4.1 局域网 vs 跨城广域网的延迟账单手算
在同一层内的上万次并行乘法（例如矩阵向量乘 $W \mathbf{x}$），可以把所有 $d_i, e_i$ 打包在**同一个 TCP/QUIC 报文**里用 **1 轮 RTT** 并行广播完；但**层与层之间具有数据依赖的串行乘法，以及每一次非线性大小比较（如 ReLU $\max(0, x)$ 或阈值告警 $x > \tau$）**，都必须等上一轮广播收齐后才能启动下一轮！
在算术-布尔混合协议（如两方 ABY[8] 或三方诚实多数 ABY3[9]）中，判断一个 32-bit 定点秘密数的正负号（提取最高符号位 MSB）需要转换到布尔共享跑对数深度进位加法器树（约 $\log_2 32 + 2 \approx 7$ 轮串行与门通信），或转换到双轮常数轮混淆电路（Yao's Garbled Circuits）[1]（但每门需传输数百字节对称密文真值表）。

核算一个极轻量的 **4 层故障分类多层感知机**（含 4 层线性矩阵乘 + 3 层 ReLU 激活，算术乘法 $4$ 轮 + 比特提取比较 $3 \times 6 = 18$ 轮，合计 **$R_{\text{rounds}} = 22$ 轮串行交互**）的单次在线推理延迟下界 $T_{\text{comm}} \ge R_{\text{rounds}} \times \text{RTT}$：

| 部署网络拓扑 | 典型单轮往返时延 $\text{RTT}$ | 仅空等报文往返的硬延迟下界（$22 \times \text{RTT}$） | 工程可行性判定 |
| --- | --- | --- | --- |
| **同机柜 / 园区边缘万兆内网** | $0.25\text{ ms}$ | **$5.5\text{ ms}$** | **高频实时可用**（支撑百 Hz 级联合监测） |
| **同城跨厂区光纤专线** | $4.0\text{ ms}$ | **$88\text{ ms}$** | 准实时可用（分钟/秒级调度与异常打分） |
| **跨省公网 / 4G-5G 蜂窝回传** | $45\text{ ms}$ | **$990\text{ ms}$（近 $1\text{ s}$）** | 仅适合低频批处理（把几百条样本塞进同一批摊销轮次） |
| **窄带无线 Mesh / 卫星 IoT 终端直连** | $400\text{–}800\text{ ms}$ | **$8.8\text{–}17.6\text{ s}$**（未计丢包重传阻塞） | **彻底不可行**（单节点休眠即锁死全网状态机） |

### 4.2 IoT 唯一正确的分层部署模式：Client-Server 外包秘密共享
在工程实践中，**绝不能让电池供电的无线传感器 MCU 亲自留在在线交互环里跑 22 轮 Beaver 广播**！工业界（如基于 MP-SPDZ[10] 或 CrypTen[11] 的边缘隐私分析系统）标准采用**输入客户端外包模式（Input-Client Outsourcing Model）**：

1. **末端传感器（Input Clients，单包发完即休眠）**：传感器 MCU 采集到读数 $x$ 后，只做最简单的模减法生成 $3$ 份加法秘密份额 $x_1, x_2 \sim \mathcal{U}(\mathbb{Z}_{2^{64}})$，$x_3 = (x - x_1 - x_2) \bmod 2^{64}$，分别通过三条独立的 mTLS / DTLS 通道一次性推送给由三家不同利益方（如设备商、厂方、第三方监管院）托管的 **3 台边缘计算服务器**，发完立刻进深度休眠，后续零交互！
2. **机房级计算服务器（Computing Peers，高速内网跑 ABY3 / SPDZ）**：这 3 台常电高带宽服务器通过专线互联，在几毫秒内跑完多轮 Beaver 乘法与混淆/布尔比较，最后只把聚合告警结果重构发给授权运维终端。

---

## 5. 失效边界与工程踩坑警示

1. **“共谋假设”在同云同厂商部署下沦为皇帝的新衣**：三方诚实多数协议（如 ABY3，性能比不诚实多数恶意 SPDZ 快一个数量级以上）的绝对前提是 **3 台计算服务器中至多只有 1 台被攻陷，任意 2 台绝不串通**！如果某项目为了省运维成本，把 3 个 MPC 容器实例全开在同一个 AWS/阿里云账号下的同一个 Kubernetes 集群里，宿主机管理员或单次云账号凭证泄露就能同时导出 2 个容器内存里的份额，当场拼出全部明文——这种“单信任域伪多方部署”在安全审计中属于零分架构。
2. **离线 Beaver 三元组库存耗尽导致在线断流**：每次乘法消耗的三元组**绝对禁止重复使用**（若用同一组 $(a,b,c)$ 掩码两次不同的业务数据 $x$ 和 $x'$，攻击者将两次公开广播的 $d = x - a$ 与 $d' = x' - a$ 相减即得明文差 $x - x'$，彻底破产！）。高频连续监测系统必须监控离线三元组缓冲池水位，一旦夜间预计算速率跟不上白天峰值消耗，在线推理将被迫降级阻塞。
3. **MPC 只保护“计算过程不泄密”，绝不保护“计算结果不反推输入”**：这是一个极高频的合规误区！假设只有两家工厂做 MPC 求和 $S = x_1 + x_2$ 并向双方公布精确结果 $S$，甲厂用 $S$ 减去自己的输入 $x_1$ 就直接拿到了乙厂的精确商业机密 $x_2$！即使有 10 家参与求均值，连续多轮查询也可能通过差分方程组反解个体。当联合计算结果需要对外或向参与方开放时，必须在 MPC 电路的**最后一步（解密重构之前）在秘密共享域内联合生成并叠加差分隐私噪声**（MPC + DP 闭环），兼顾过程保密与输出抗反演。

## 参考文献

[1] A. C.-C. Yao, "How to Generate and Exchange Secrets," in *Proc. 27th Annual Symposium on Foundations of Computer Science (FOCS)*, Toronto, ON, Canada, Oct. 1986, pp. 162–167.
[2] O. Goldreich, S. Micali, and A. Wigderson, "How to Play ANY Mental Game," in *Proc. 19th Annual ACM Symposium on Theory of Computing (STOC)*, New York, NY, USA, May 1987, pp. 218–229.
[3] M. Ben-Or, S. Goldwasser, and A. Wigderson, "Completeness Theorems for Non-Cryptographic Fault-Tolerant Distributed Computation," in *Proc. 20th Annual ACM Symposium on Theory of Computing (STOC)*, Chicago, IL, USA, May 1988, pp. 1–10.
[4] A. Shamir, "How to Share a Secret," *Communications of the ACM*, vol. 22, no. 11, pp. 612–613, Nov. 1979.
[5] I. Damgård, V. Pastro, N. Smart, and S. Zakarias, "Multiparty Computation from Somewhat Homomorphic Encryption," in *Proc. Annual Cryptology Conference (CRYPTO)*, Santa Barbara, CA, USA, Aug. 2012, pp. 643–662.
[6] D. Beaver, "Efficient Multiparty Protocols Using Circuit Randomization," in *Proc. Annual International Cryptology Conference (CRYPTO)*, Santa Barbara, CA, USA, Aug. 1991, pp. 420–432.
[7] E. Boyle, G. Couteau, N. Gilboa, Y. Ishai, L. Kohl, P. Rindal, and P. Scholl, "Efficient Two-Round OT Extension and Silent Non-Interactive Secure Computation," in *Proc. ACM SIGSAC Conference on Computer and Communications Security (CCS)*, London, UK, Nov. 2019, pp. 291–308.
[8] D. Demmler, T. Schneider, and M. Zohner, "ABY -- A Framework for Efficient Mixed-Protocol Secure Two-Party Computation," in *Proc. Network and Distributed System Security Symposium (NDSS)*, San Diego, CA, USA, Feb. 2015.
[9] P. Mohassel and P. Rindal, "ABY3: A Mixed Protocol Framework for Machine Learning," in *Proc. ACM SIGSAC Conference on Computer and Communications Security (CCS)*, Toronto, ON, Canada, Oct. 2018, pp. 35–52.
[10] M. Keller, "MP-SPDZ: A Versatile Framework for Multi-Party Computation," in *Proc. ACM SIGSAC Conference on Computer and Communications Security (CCS)*, Nov. 2020, pp. 1575–1590.
[11] B. Knott, S. Venkataraman, A. Hannun, S. Sengupta, M. Ibrahim, and L. van der Maaten, "CrypTen: Secure Multi-Party Computation Meets Machine Learning," in *Proc. Advances in Neural Information Processing Systems (NeurIPS)*, vol. 34, Dec. 2021, pp. 4961–4973.
