---
schema_version: '1.0'
id: phy-layer-security-iot
title: 物理层安全在IoT无线通信中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - ble-security-pairing-bonding
  - fading-multipath-iot-channel
tags:
  - 物理层安全
  - 保密容量
  - 人工噪声
  - 信道密钥
  - RF指纹
  - 窃听信道
  - IoT安全
---
# 物理层安全在IoT无线通信中的应用

## 1. 工程痛点：纯密码学防线在超低功耗与长生命周期 IoT 终端上的盲区

现代无线物联网普遍以 AES-128-CCM（如 IEEE 802.15.4 / BLE / LoRaWAN）和 ECC 公钥握手作为安全基石，但工程落地上仍面临三类仅靠密码学难以闭环的痛点：

1. **微瓦级无源/半无源终端算力与密钥注入瓶颈**：无电池 Ambient IoT 标签或一次性冷链传感器总功耗预算仅几微瓦至几十微瓦，无法承受椭圆曲线 Diffie-Hellman（ECDH）数百毫秒的模幂运算与毫焦级能耗；产线预烧录对称根密钥又面临固件提取与大规模密钥轮换难题。
2. **“先录制后破解”与长生命周期量子威胁**：智能电表、工业管道与车联网节点服役周期长达 $10 \sim 15$ 年。无线广播信号可被被动窃听者（Eavesdropper）零痕迹全量落盘，一旦根密钥外泄或未来公钥交换被攻破，历史密文将被批量回溯解密。
3. **重放与克隆身份冒充**：即便攻击者拿不到上层密钥，也可使用软件无线电（SDR）伪造合法节点的 MAC 地址发起关联洪泛或中继重放，上层协议栈在完成昂贵的验签前就已被耗尽算力与电量。

**物理层安全（Physical Layer Security, PLS）**直接利用无线传播信道的内禀物理属性——**空间方向差异、多径短时互易去相关以及射频前端模拟器件制造公差**，在基带信号与电磁波传播层提供抗窃听、免预置密钥协商与硬件级设备指纹鉴别。在工程架构中，PLS **不是为了取代 AES 对称加密**，而是作为物理层纵深防御与轻量级密钥源。

---

## 2. 核心物理与信息论机制

### 2.1 Wyner 窃听信道与保密容量（Secrecy Capacity）

1975 年 Aaron D. Wyner 建立了离散无记忆窃听信道模型，随后推广至高斯与衰落无线信道。设合法发送方（Alice）发射功率为 $P$，合法接收方（Bob）与被动窃听者（Eve）的瞬时接收信噪比分别为 $\gamma_B = \frac{P\lvert h_B \rvert^2}{\sigma_B^2}$ 和 $\gamma_E = \frac{P\lvert h_E \rvert^2}{\sigma_E^2}$。在单天线高斯信道下，**保密容量 $C_s$（单位：$\text{bps/Hz}$）**定义为在保证 Eve 对消息的互信息渐近趋于零（$\frac{1}{n}I(M; Z^n) \to 0$）的前提下，Alice 向 Bob 可靠传输的最大速率：

$$C_s = \bigl[C_B - C_E\bigr]^+ = \max\Bigl\{\log_2(1 + \gamma_B) - \log_2(1 + \gamma_E),\ 0\Bigr\}$$

其核心编码机制并非“加密”，而是**陪集随机化（Coset Coding / Wiretap Coding）**：若主信道容量 $C_B = 4\ \text{bps/Hz}$、窃听信道容量 $C_E = 1.5\ \text{bps/Hz}$，Alice 构造总速率略低于 $4\ \text{bps/Hz}$ 的码本，其中塞入 $1.5\ \text{bps/Hz}$ 的真随机混淆比特来“灌满并耗尽”Eve 的译码自由度，剩余 $2.5\ \text{bps/Hz}$ 承载真实机密载荷——Bob 因信噪比高于总码率可一并解出消息与随机比特，而 Eve 因信道容量不足产生译码模糊，后验分布退化为均匀猜测。

### 2.2 被动窃听者位置未知时的杀手锏：零空间人工噪声（Artificial Noise, AN）

单天线系统的致命软肋在于：**一旦窃听者 Eve 比合法节点 Bob 离发射端更近（$\gamma_E \ge \gamma_B$），保密容量立即归零（$C_s = 0$）**，且被动窃听者不发任何信号，Alice 根本不知道 Eve 的信道 $h_E$！

Goel 与 Negi（IEEE TWC 2008）提出的**零空间人工噪声注入**彻底打破了距离劣势。在网关/基站配备 $N_t \ge 2$ 根天线的非对称 IoT 场景（网关多天线、终端单天线）中，网关通过上行导频测得合法节点信道向量 $\mathbf{h}_B \in \mathbb{C}^{N_t \times 1}$，将总功率 $P$ 按比例 $\phi \in (0, 1)$ 分配给主波束，剩余 $(1 - \phi)P$ 均匀注入 $\mathbf{h}_B^H$ 的正交零空间基底矩阵 $\mathbf{W}_{\text{AN}} \in \mathbb{C}^{N_t \times (N_t - 1)}$（满足 $\mathbf{h}_B^H \mathbf{W}_{\text{AN}} = \mathbf{0}$，且列正交归一化）：

```text
机密符号 s ──► 匹配波束权重 w = h_B / ||h_B|| (功率 phi*P) ─────────┐
                                                                    ├──► x = w_s + W_AN*z ──► N_t 天线发射
高斯伪噪向量 z ──► 正交零空间投影矩阵 W_AN (h_B^H * W_AN = 0) ──────┘
                        │
                        ├──► 到达 Bob: y_B = h_B^H*w_s + 0 + n_B (人工噪声在空间精确自相消！)
                        └──► 到达 Eve: y_E = h_E^H*w_s + h_E^H*W_AN*z + n_E (人工噪声化为强同频干扰！)
```

发射信号向量写为：

$$\mathbf{x} = \sqrt{\phi P}\,\frac{\mathbf{h}_B}{\lVert \mathbf{h}_B \rVert} s + \sqrt{\frac{(1 - \phi)P}{N_t - 1}}\,\mathbf{W}_{\text{AN}}\mathbf{z}$$

其中 $\mathbb{E}[\lvert s \rvert^2] = 1$，$\mathbf{z} \sim \mathcal{CN}(\mathbf{0}, \mathbf{I}_{N_t - 1})$。此时 Bob 与 Eve 的有效信干噪比（SINR）彻底脱钩：

$$\gamma_B = \frac{\phi P \lVert \mathbf{h}_B \rVert^2}{\sigma_B^2}, \qquad \gamma_E = \frac{\phi P \frac{\lvert \mathbf{h}_E^H \mathbf{h}_B \rvert^2}{\lVert \mathbf{h}_B \rVert^2}}{\sigma_E^2 + \frac{(1 - \phi)P}{N_t - 1}\lVert \mathbf{h}_E^H \mathbf{W}_{\text{AN}} \rVert^2}$$

只要 Eve 没有与 Bob 贴在小于半波长（$\lambda/2$）的同一空间主瓣轴线上，即便 Eve 贴到网关几米以内，距离越近其收到的功率信号与**人工噪声干扰同比例放大**，$\gamma_E$ 被死死钉在极低水平！

### 2.3 基于信道互易性的物理层密钥生成（PKG）与射频指纹（RFF）

1. **TDD 信道互易密钥生成**：在相干时间 $T_c \approx \frac{0.423}{f_d}$ 内，Alice 与 Bob 双向互发导频测量无线信道（如 OFDM 各子载波复增益 CSI 或 RSSI 序列），由电磁互易定理知 $h_{A \to B}(t) = h_{B \to A}(t)$；而相距大于 $\lambda/2$（$2.4\ \text{GHz}$ 下仅 $6.25\ \text{cm}$）的富散射环境中，Eve 观测到的信道 $h_{A \to E}$ 与主信道空间去相关。标准四步流水线为：**双向信道探测（Probing） $\to$ 双门限带保护间隔量化（Quantization） $\to$ 信息调和纠错（Information Reconciliation，如 Cascade 或 LDPC 校验子交互） $\to$ 隐私放大（Privacy Amplification，如 SHA-256 哈希压缩抹除调和泄漏比特）**，最终提炼出一致的 128-bit AES 会话密钥。
2. **射频硬件指纹（RF Fingerprinting）**：利用晶振载波频偏（CFO）、I/Q 幅相不平衡、功放非线性 AM-AM/AM-PM 失真与上电瞬态包络爬升曲线识别物理网卡硬件，拦截软件篡改 MAC 地址的伪造接入。

---

## 3. 不跳步手算算例：窃听者近距贴靠（$10\ \text{m}$ vs $30\ \text{m}$）时的零空间人工噪声救援账本

* **场景设定**：工厂 $2.4\ \text{GHz}$ 无线网关向距离 $d_B = 30\ \text{m}$ 的传感器 Bob 下发敏感控制参数；被动窃听者 Eve 潜伏在距网关仅 $d_E = 10\ \text{m}$（且方位角与 Bob 错开）的走廊外。
* **给定射频参数**：发射总功率 $P = 20\ \text{dBm}$（$100\ \text{mW}$）；室内路径损耗模型 $\text{PL}(d) = 40 + 30\log_{10}(d)\ \text{dB}$；信号带宽 $1\ \text{MHz}$，Bob 与 Eve 的热噪声底均为 $\sigma_B^2 = \sigma_E^2 = -100\ \text{dBm}$（$10^{-10}\ \text{mW}$）。

1. **基准测试——单天线网关（$N_t = 1$）：保密彻底破产**：
    - Bob 路径损耗：$\text{PL}(30\ \text{m}) = 40 + 30\log_{10}(30) = 40 + 44.31 = 84.31\ \text{dB}$，接收信噪比 $\gamma_B = 20 - 84.31 - (-100) = 35.69\ \text{dB}$（线性值 $3706.8$），$C_B = \log_2(3707.8) = 11.86\ \text{bps/Hz}$。
    - Eve 路径损耗：$\text{PL}(10\ \text{m}) = 40 + 30\log_{10}(10) = 70.00\ \text{dB}$（比 Bob 强 $14.31\ \text{dB}$！），接收信噪比 $\gamma_E = 20 - 70.00 - (-100) = 50.00\ \text{dB}$（线性值 $100{,}000$），$C_E = \log_2(100{,}001) = 16.61\ \text{bps/Hz}$。
    - **单天线保密容量**：$C_s = \max(11.86 - 16.61,\ 0) = \mathbf{0\ \text{bps/Hz}}$。Eve 可以毫无悬念地解调出每一个符号。

2. **升级为 $N_t = 4$ 天线网关 + 零空间人工噪声（取功率分配 $\phi = 0.5$）**：
    - 设多径归一化后，$4$ 天线阵列对 Bob 的信道范数平方等于 $4$ 倍单天线平均路径增益：$\lVert \mathbf{h}_B \rVert^2 = 4 \times 10^{-8.431}$。
    - **计算 Bob 端信噪比 $\gamma_B$**：人工噪声满足 $\mathbf{h}_B^H \mathbf{W}_{\text{AN}} = \mathbf{0}$ 完全抵消，有用信号获得 $N_t = 4$（$+6.02\ \text{dB}$）阵列波束增益，扣去功率分半（$\phi = 0.5 \implies -3.01\ \text{dB}$），净增 $+3.01\ \text{dB}$：

        $$\gamma_{B, \text{AN}} = 35.69 + 6.02 - 3.01 = 38.70\ \text{dB} \quad (\text{线性值 } 7413.1)$$

        合法主信道容量提升至 $C_B = \log_2(1 + 7413.1) = \mathbf{12.86\ \text{bps/Hz}}$。
    - **计算近距窃听者 Eve 的信干噪比 $\gamma_E$**：
        Eve 的信道向量 $\mathbf{h}_E$（总范数平方 $\lVert \mathbf{h}_E \rVert^2 = 4 \times 10^{-7.0}$）与未知方向 $\mathbf{h}_B$ 独立，其在 $1$ 维主波束方向上的期望投影功率占 $1/N_t = 1/4$（即有用接收信号功率为 $\phi P \cdot 10^{-7.0} = 0.5 \times 100\ \text{mW} \times 10^{-7} = 5.0 \times 10^{-6}\ \text{mW} = -53.01\ \text{dBm}$）；而在 $N_t - 1 = 3$ 维正交零空间上的期望投影功率占 $3/4$，每维人工噪声分得功率 $\frac{(1-\phi)P}{3}$，合计落入 Eve 接收机的同频人工噪声干扰功率为：

        $$I_{\text{AN} \to E} = \frac{(1 - 0.5) \times 100\ \text{mW}}{3} \times \bigl(3 \times 10^{-7.0}\bigr) = 5.0 \times 10^{-6}\ \text{mW} \quad (-53.01\ \text{dBm})$$

        注意这股人工噪声比热噪声底（$-100\ \text{dBm}$）整整高出 **$47\ \text{dB}$**，完全主导了分母！于是 Eve 的有效 SINR 从 $50\ \text{dB}$ 暴跌至：

        $$\gamma_{E, \text{AN}} = \frac{5.0 \times 10^{-6}}{10^{-10} + 5.0 \times 10^{-6}} \approx 1.000 \quad (0.00\ \text{dB})$$

        窃听信道容量被死死压制到 $C_E = \log_2(1 + 1.0) = \mathbf{1.00\ \text{bps/Hz}}$！
    - **核算最终保密容量**：

        $$C_s = C_B - C_E = 12.86 - 1.00 = \mathbf{11.86\ \text{bps/Hz}}$$

    - **物理洞察**：哪怕 Eve 再往网关推进到 $1\ \text{m}$ 处，其有用信号与人工噪声同时再涨 $30\ \text{dB}$，$\gamma_{E,\text{AN}}$ 依然被锁死在 $0\ \text{dB}$ 左右，彻底免疫近距被动窃听！

---

## 4. 四类物理层安全技术工程对比

| 技术路线 | 核心物理依托 | 终端侧硬件开销 | 典型生成/保护指标 | 主要工程短板 |
| --- | --- | --- | --- | --- |
| **安全波束成形 + 人工噪声** | 空间自由度与零空间正交投影 | 零额外开销（复杂度全在多天线网关） | 抵抗未知位置近距被动窃听，抬升 $C_s$ | 需网关具备 $N_t \ge 4$ 天线与精准 CSI；不防主动导频污染 |
| **TDD 信道互易密钥生成** | 多径短时互易性与半波长空间去相关 | 极低（仅需读取现有 RSSI 或 OFDM CSI） | 密钥生成率约 $1 \sim 50\ \text{bps}$（视多普勒变化率） | 静态室内信道长期平坦不变，熵源枯竭（密钥生成率趋零） |
| **协作友好干扰（Friendly Jamming）** | 邻近空闲节点发射预共享伪随机序列 | 需全网微秒级同步与预置种子 | 单天线网亦可压低窃听者 SINR | 额外消耗协助节点电池电量，同步偏差会误伤合法接收方 |
| **射频指纹认证（RF Fingerprinting）** | 晶振频偏、I/Q 失衡、PA 非线性瞬态 | 终端零改动；网关需高采样率 I/Q 采集 | 同型号网卡区分准确率可达 $90\% \sim 98\%$ | 芯片温漂（$-20\ ^\circ\text{C} \to +70\ ^\circ\text{C}$）与老化会导致指纹漂移误拒 |

---

## 5. 真实失效边界与工程代价

1. **静态环境下的“零熵陷阱”与主动导频注入攻击（Pilot Contamination）**：
    在无人走动的地下管廊或夜间仓库中，无线信道包络几个小时几乎是一条直线。若强行对平坦 RSSI 做量化，生成的比特串全是长连 `0` 或长连 `1`，极易被窃听者根据几何位置建模猜中。更危险的是主动攻击者 Mallory 在上行信道探测阶段同步发射高功率伪造导频，网关估计出的信道向量变成 $\hat{\mathbf{h}} = \mathbf{h}_B + \alpha \mathbf{h}_M$，导致网关把波束主瓣直接对准攻击者、同时让人工噪声泄漏进合法节点 Bob（零空间失配）！
2. **CSI 估计误差破坏零空间正交性**：
    实际系统中上行导频存在量化误差与处理延迟 $\Delta t$，真实信道变为 $\mathbf{h}_B = \hat{\mathbf{h}}_B + \mathbf{e}$。人工噪声将向 Bob 泄漏干扰功率 $\frac{(1-\phi)P}{N_t - 1}\lVert \mathbf{e}^H \mathbf{W}_{\text{AN}} \rVert^2$。当节点高速移动或低功耗射频前端量化粗糙时，自泄漏人工噪声会反噬合法链路的误码率。
3. **射频指纹的跨温区泛化崩塌**：
    实验室恒温 $25\ ^\circ\text{C}$ 下训练的深度学习/统计 RF 指纹分类器，一旦放到户外冬夏 $60\ ^\circ\text{C}$ 温差或不同多径房间中，晶振频偏随温度变化数十 $\text{ppm}$、多径信道卷积改变星座瞬态轨迹，极易引发高虚警率（把合法老设备拒之门外）。因此工程上 PLS 必须与轻量级密码学（如用物理层信道密钥动态派生 AES-128 会话密钥）协同组网，严禁裸奔替代应用层认证。

---

## 参考文献

1. Aaron D. Wyner, "The Wire-Tap Channel," *Bell System Technical Journal*, vol. 54, no. 8, pp. 1355–1387, Oct. 1975.
2. Satashu Goel and Rohit Negi, "Guaranteeing Secrecy Using Artificial Noise," *IEEE Transactions on Wireless Communications*, vol. 7, no. 6, pp. 2180–2189, June 2008.
3. Suhas Mathur, Wade Trappe, Narayan Mandayam, Chunxuan Ye, and Alex Reznik, "Radio-Telepathy: Extracting a Secret Key from an Unauthenticated Wireless Channel," in *Proc. ACM MobiCom*, Sept. 2008, pp. 128–139.
4. Junqing Zhang, Trung Q. Duong, Alan Marshall, and Roger Woods, "Key Generation From Wireless Channels: A Review," *IEEE Access*, vol. 4, pp. 614–626, Mar. 2016.
5. Boris Danev, Davide Zanetti, and Srdjan Capkun, "On Physical-Layer Identification of Wireless Devices," *ACM Computing Surveys*, vol. 45, no. 1, pp. 1–29, Nov. 2012.
