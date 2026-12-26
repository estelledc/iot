---
schema_version: '1.0'
id: semantic-iot-wireless-security
title: 语义 IoT 中的无线通信安全再思考
layer: 6
content_type: paper_reading
difficulty: frontier
reading_time: 22
prerequisites:
  - iot-security-systematic-review
  - zero-trust-iot
  - semantic-communication-iot-future
tags:
  - 语义通信
  - IoT安全
  - 物理层安全
  - 隐蔽通信
  - 加密
  - 6G
target_paper:
  title: "Rethinking Wireless Communication Security in Semantic Internet of Things"
  authors:
    - Hongyang Du
    - Jiacheng Wang
    - Dusit Niyato
    - Jiawen Kang
    - Zehui Xiong
    - Mohsen Guizani
    - Dong In Kim
  year: 2022
  doi: 10.48550/arXiv.2210.04474
  url: https://arxiv.org/abs/2210.04474
---
# 语义 IoT 中的无线通信安全再思考

## 1. 核心冲突：为什么传统“比特级”无线安全指标在语义通信中失灵

传统物联网无线通信遵循香农分离架构（信源压缩 $\to$ AES 加密 $\to$ 信道编码 $\to$ 数字调制），其安全边界建立在**精确比特流（Bit-stream）**之上：

- 对密码学加密而言，接收端只要有 1 个比特翻转未纠回，AES-GCM 认证标签就会校验失败整包丢弃，或者分组密码雪崩效应使明文彻底乱码；
- 对传统物理层安全（Physical Layer Security, PLS）而言，只要设法把窃听者（Eve）的信道容量压到发送码率以下、迫使其误比特率（BER）升高，就认为守住了机密性。

然而在面向 6G 的**语义物联网（Semantic IoT, SIoT）**中，终端不再执着于逐比特无损还原，而是采用基于深度学习的联合信源信道编码（DeepJSCC / DeepSC）[2][3]：传感器将原始图像、语音或文本直接映射为连续或低维任务语义特征向量 $\mathbf{z} \in \mathbb{C}^K$，经功率归一化后直接通过无线信道发射，以换取数量级的带宽压缩并消除数字通信在低信噪比下的“悬崖效应（Cliff Effect）”。

Du 等人（`arXiv:2210.04474` / 正式发表于 *IEEE Wireless Communications*, 2023）[1] 一针见血地指出了由此引发的安全范式剧变：**在语义通信中，“误码率高”绝不等于“语义安全”！** 即使无线衰落或人工噪声让窃听端等效 BER 高达 $10^{-1}$，只要窃听者拥有同构或预训练对齐的语义解码器，依然能从布满噪声的潜空间特征里解码出“3 号化工阀门压力越限”或监控画面中的人脸身份；反过来，即使物理信道信噪比极高，如果窃听者缺失目标任务的共享知识库（Knowledge Base, KB），她也无法把接收到的潜向量还原成有意义的语义。

---

## 2. 三大经典无线安全技术在语义 IoT 下的重构与数学指标

原论文系统对比了**物理层安全（PLS）**、**隐蔽通信（Covert Communication）**与**密码学加密（Encryption）**迁入 SIoT 后的机理变化，并定义了两项核心量化指标。

```
[信源数据 s] + [本地共享知识库 K_B]
      │
      ▼ (语义编码器 f_θ：压缩为 K 维语义复符号 z，K << 传统比特符号数 N)
  [无线发射机 Alice (功率 P_t)]
      ├───► 主信道 (γ_B) ──► [合法接收机 Bob + 匹配知识库 K_B] ──► 重建 ŝ_B (高 PSNR / 高 BLEU)
      ├───► 窃听信道 (γ_E) ─► [窃听者 Eve + 失配知识库 K_E]   ──► 衡量语义保密中断概率 P_sso
      └───► 监听信道 (γ_W) ─► [监听者 Warden Willy 能量检测]  ──► 衡量检测失败概率 P_df (KL 散度约束)
```

### 2.1 物理层安全：从比特保密容量到语义保密中断概率（SSOP）
在传统 Wyner 窃听信道模型中，瞬时比特保密容量定义为合法信道容量与窃听信道容量之差：

$$
C_s = \left[\log_2(1 + \gamma_B) - \log_2(1 + \gamma_E)\right]^+ \quad (\text{bits/s/Hz})
$$

当 $C_s < R_s$（目标保密比特率）时即发生传统保密中断。但在 SIoT 中，任务成败由任务级语义相似度函数 $\mathcal{M}(\mathbf{s}, \hat{\mathbf{s}})$ 度量——例如文本传输采用 **BLEU** 分数，视觉重构采用 **PSNR / SSIM** 或反向感知失真 **LPIPS**。

Du 等人结合窃听端的物理接收信噪比 $\gamma_E$ 与**语义解码错误概率（Semantic Decoding Error Probability, SDEP）**，重新定义了**语义保密中断概率（Semantic Secrecy Outage Probability, SSOP）**：当窃听者恢复出的语义相似度跨过系统允许的最大信息泄露阈值 $\xi_{\text{sec}}$（或合法接收端恢复质量跌破最低可用阈值 $\xi_{\text{bob}}$）时，判定发生语义安全中断。单看机密性泄露侧，其形式化表达为：

$$
P_{\text{sso}} = \Pr\Big(\mathcal{M}\big(\mathbf{s}, \hat{\mathbf{s}}_E(\gamma_E, \mathcal{K}_E)\big) \ge \xi_{\text{sec}}\Big)
$$

其中 $\mathcal{K}_E$ 表示窃听者掌握的背景知识库与解码器先验。

- **一手实验锚点（Du et al., 2023 视觉语义案例）**：在 CelebAMask-HQ 图像数据集（训练 200 epochs）的无线语义传输仿真中，合法接收端通过匹配的语义编解码器获得 $\text{PSNR} > 24\text{ dB}$（高预算下逼近 $30\text{ dB}$）、感知失真 $\text{LPIPS} < 0.075$ 的高质量恢复；与此同时，若利用非对称共享知识库设计将窃听端的语义解码错误率（SDEP）推高至 **$70\%$**，发射机在达成同等保密中断概率（SSOP）目标时，所需的发射信噪比（SNR）比传统比特级物理层安全方案**降低了约 $5.5\text{ dB}$**[1]。

### 2.2 语义隐蔽通信：检测失败概率（DFP）与 KL 散度边界
物理层安全和加密只保护“内容不被看懂”，而军事侦察、关键基础设施巡检传感器往往还需要**隐蔽通信（Covert Communication / Low Probability of Detection）**——连“传感器正在发数据”这一事实都要向无线电监听者（Warden Willy）隐藏。

设监听者在观察窗口内采集 $K$ 个信道复样本，执行二元假设检验：

- 零假设 $\mathcal{H}_0$（Alice 静默）：监听端只收到背景复高斯白噪声 $\mathbf{y}_w \sim P_0 = \mathcal{CN}(\mathbf{0}, \sigma_w^2 \mathbf{I}_K)$；
- 备择假设 $\mathcal{H}_1$（Alice 发射功率为 $P_t$ 的语义符号）：监听端收到信号加噪声，边缘分布记为 $P_1$。

设监听者的虚警概率为 $\mathbb{P}_{\text{FA}} = \Pr(\text{判 }\mathcal{H}_1 \mid \mathcal{H}_0)$，漏检概率为 $\mathbb{P}_{\text{MD}} = \Pr(\text{判 }\mathcal{H}_0 \mid \mathcal{H}_1)$。原论文采用**检测失败概率（Detection Failure Probability, DFP）** $P_{\text{df}} = \mathbb{P}_{\text{FA}} + \mathbb{P}_{\text{MD}}$ 度量隐蔽性（无偏盲猜时 $P_{\text{df}} = 1$）。即便监听者使用理论上最优的 Neyman-Pearson 似然比检验，由全变差距离（Total Variation）与 Pinsker 不等式也可给出严格下界[1][4]：

$$
P_{\text{df}} \ge 1 - \mathcal{V}(P_0, P_1) \ge 1 - \sqrt{\frac{1}{2} D_{\text{KL}}(P_0 \parallel P_1)}
$$

要强制监听者的检测失败概率满足 $P_{\text{df}} \ge 1 - \epsilon$（其中 $\epsilon \in (0, 0.5)$ 为隐蔽容差，越小越难被发现），只需将分布间的 Kullback-Leibler（KL）散度限制在：

$$
D_{\text{KL}}(P_0 \parallel P_1) \le 2\epsilon^2
$$

### 2.3 手算算例：为什么语义压缩能换来 $9.0\text{ dB}$ 的隐蔽发射功率裕度
把这个公式变成具体的无线功率账单，就能看懂语义通信对隐蔽传输的物理增益：

设监听信道增益模平方为 $|h_w|^2$，单符号监听接收信噪比为 $\gamma_w = \frac{P_t |h_w|^2}{\sigma_w^2}$。对于 $K$ 个独立同分布的零均值高斯编码实部/虚部自由度（这儿以 $K$ 个复高斯信道符号计，满足 $P_1 = \mathcal{CN}(\mathbf{0}, (\sigma_w^2 + P_t|h_w|^2)\mathbf{I}_K)$）：

$$
D_{\text{KL}}(P_0 \parallel P_1) = K \left[\ln(1 + \gamma_w) - \frac{\gamma_w}{1 + \gamma_w}\right]
$$

在隐蔽通信要求的低监听信噪比区间（$\gamma_w \ll 1$），利用泰勒展开 $\ln(1+\gamma_w) - \frac{\gamma_w}{1+\gamma_w} = \frac{1}{2}\gamma_w^2 + \mathcal{O}(\gamma_w^3)$，代入 $D_{\text{KL}}(P_0 \parallel P_1) \le 2\epsilon^2$ 可直接解出单符号最大允许监听信噪比（平方根定律 Square Root Law）：

$$
\frac{K}{2}\gamma_w^2 \le 2\epsilon^2 \implies \gamma_{w,\max} \approx \frac{2\epsilon}{\sqrt{K}}
$$

**代入具体巡检场景数字对比**（给定隐蔽指标 $\epsilon = 0.05$，即要求监听者检测失败概率 $P_{\text{df}} \ge 0.95$）：

1. **传统比特压缩图像传输**：一张轻量裁剪后的工业仪表盘 JPEG 图像约 $8\text{ KB} = 65{,}536\text{ bits}$，采用 QPSK（每复符号 $2\text{ bits}$）需连续发射 $K_{\text{bit}} = 32{,}768$ 个信道符号。此时单符号监听信噪比上限为：

    $$
    \gamma_{w,\max}^{(\text{bit})} \approx \frac{2 \times 0.05}{\sqrt{32768}} = \frac{0.10}{181.02} \approx 5.52 \times 10^{-4} \quad (-32.58\text{ dB})
    $$

    在如此极端的功率压制下，合法接收机 Bob 的信噪比也同步跌入深谷，一旦跌破 LDPC + QPSK 译码门限就会触发“悬崖效应”，JPEG 文件头损坏导致整张图完全打不开。

2. **语义特征传输（SIoT）**：端侧语义编码器只提取仪表指针角度与告警状态潜向量，仅用 $K_{\text{sem}} = 512$ 个复符号完成传输（符号数压缩 $64$ 倍）。同样满足 $D_{\text{KL}} \le 2\epsilon^2$ 时，允许的单符号监听信噪比上限放宽为：

    $$
    \gamma_{w,\max}^{(\text{sem})} \approx \frac{2 \times 0.05}{\sqrt{512}} = \frac{0.10}{22.63} \approx 4.42 \times 10^{-3} \quad (-23.55\text{ dB})
    $$

3. **净增益核算**：因为发射持续符号数缩短了 $64$ 倍，在不增加总暴露KL散度的前提下，终端可以将每个语义符号的发射功率 $P_t$ 直接提高 $\sqrt{64} = 8$ 倍（即 **$+9.03\text{ dB}$**）！合法接收端拿到高出 $9\text{ dB}$ 的信噪比，配合语义解码器的平滑降级特性，足以稳定还原告警任务语义。

### 2.4 密码学加密在语义链路中的两难处境
既然物理层安全有假设前提，为什么不直接上 AES-256 加密？Du 等人对比指出了模拟/数字两条路线的结构性冲突：

- **先量化成比特再 AES 加密（Digital Semantic + Crypto）**：一旦对语义特征做标量/矢量量化（VQ）并套上 AES-GCM，密文比特对信道误码极其敏感——只要无线信道漏过 1 bit 错误，整块密文认证失败，直接丢失模拟 DeepJSCC 最宝贵的“信道越差画面越模糊但不断连”的平滑降级能力。
- **直接在连续潜向量空间做轻量扰动/神经网络加密（Analog Semantic Crypto）**：目前学术界尝试用对抗训练生成密钥控制的语义混淆层（Semantic Encryption），但它往往缺乏传统分组密码在自适应选择明文攻击（IND-CCA2）下的严格数学可证明安全性，容易被掌握大量明密文特征对的攻击者通过潜空间线性/流形对齐（Latent Space Alignment）逆向剥离[1]。

---

## 3. 语义层特有的新型攻击面与防御机制

除了被动窃听与流量监测，SIoT 还引入了三类直击深度学习编解码器弱点的主动攻击：

| 攻击类型 | 攻击作用位置 | 具体实现机理 | 工程防御手段 |
| --- | --- | --- | --- |
| **无线空口对抗微扰（Over-the-Air Semantic Jamming）** | 无线物理信道叠加 | 攻击者不靠高功率白噪声硬压信噪比，而是根据公开或探测到的语义编码器雅可比方向，在空口发射微弱定制扰动 $\mathbf{n}_{\text{adv}}$，使接收特征跨越分类决策边界（如把“设备正常”翻转为“紧急停机”） | 在编码训练阶段引入信道级对抗训练（Adversarial JSCC Training）与随机特征掩码 |
| **共享知识库投毒（Knowledge Base Poisoning）** | 端-边知识库同步与更新期 | 攻击者篡改边缘节点缓存的语义先验词表或视觉原型特征，导致即便无线信道零误码、加密完好，解码器仍系统性输出错误指令语义 | 知识库增量包强制走数字签名与 Merkle 哈希树完整性校验（对齐安全 OTA 机制） |
| **语义模型反演窃听（Model Inversion Eavesdropping）** | 侧信道或弱保护潜向量截获 | 窃听者利用公开发布的基础视觉/语言预训练模型，针对截获的含噪语义符号训练特征对齐映射网络，跨模型还原隐私语义 | 结合任务导向信息瓶颈（Information Bottleneck）剥离与任务无关的隐私属性（如只传跌倒姿态骨骼特征，剥离人脸纹理） |

---

## 4. 真实落地局限与物理层失效边界

在评估是否将语义无线安全引入实际 IoT 系统时，必须看清以下三条硬边界：

1. **与现行商用数字射频芯片不兼容**：市面上所有的商用 Wi-Fi、BLE、LoRa、NB-IoT 乃至 5G RedCap 模组，其基带硬件均焊死了“比特帧封装 + CRC + 数字调制译码”流水线，根本不允许应用层绕过 MAC/PHY 直接往空口发连续实数模拟张量（Analog DeepJSCC）。短期内能在商用芯片落地的只有**数字语义通信（如基于 VQ-VAE 码本索引 + 标准加密传输）**。
2. **被动静默窃听者的 CSI 不可知性**：物理层安全公式 $P_{\text{sso}}$ 和人工噪声波束赋形高度依赖发射机知道窃听信道统计特性（$\gamma_E$ 分布）或假设合法端信道优于窃听端。现实中，攻击者完全可以把高增益定向天线架设在距离工业传感器仅数米的围墙外保持纯被动静默接收（此时 $\gamma_E \gg \gamma_B$，且发射机毫不知情），单纯依赖物理层信噪比优势将瞬间失效，必须叠加基于密钥的语义混淆或应用层认证加密。
3. **终端编码能耗倒挂**：在 Cortex-M 级电池供电节点上，硬件 AES-128-CCM 加密 $1\text{ KB}$ 数据仅消耗微焦耳（$\mu\text{J}$）级能量、耗时几十微秒；而跑一次轻量卷积/Transformer 语义编码器需要数千万次乘累加（MACs），能耗高出两到三个数量级。只有当原始载荷极大（如高清视频流、高频声学阵列）使空口射频发射能耗远超本地 NPU 推理能耗时，语义压缩安全传输在能效账本上才划算。

## 参考文献

[1] H. Du, J. Wang, D. Niyato, J. Kang, Z. Xiong, M. Guizani, and D. I. Kim, "Rethinking Wireless Communication Security in Semantic Internet of Things," *IEEE Wireless Communications*, vol. 30, no. 3, pp. 36–43, Jun. 2023, doi: 10.1109/MWC.011.2200547 (preprint arXiv:2210.04474).
[2] E. Bourtsoulatze, D. B. Kurka, and D. Gündüz, "Deep Joint Source-Channel Coding for Wireless Image Transmission," *IEEE Transactions on Cognitive Communications and Networking*, vol. 5, no. 3, pp. 567–579, Sep. 2019.
[3] H. Xie, Z. Qin, G. Y. Li, and B.-H. Juang, "Deep Learning Enabled Semantic Communication Systems," *IEEE Transactions on Signal Processing*, vol. 69, pp. 2663–2675, Apr. 2021.
[4] B. A. Bash, D. Goeckel, and D. Towsley, "Limits of Reliable Communication with Low Probability of Detection on AWGN Channels," *IEEE Journal on Selected Areas in Communications*, vol. 31, no. 9, pp. 1921–1930, Sep. 2013.
[5] X. Luo, H.-H. Chen, and Q. Guo, "Semantic Communications: Overview, Open Issues, and Future Research Directions," *IEEE Wireless Communications*, vol. 29, no. 1, pp. 210–219, Feb. 2022.
