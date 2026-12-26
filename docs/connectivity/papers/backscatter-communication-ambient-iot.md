---
schema_version: '1.0'
id: backscatter-communication-ambient-iot
title: 反向散射通信在环境IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - backscatter-communication
  - link-budget-calculation-lpwan
tags:
  - Ambient IoT
  - 环境反向散射
  - RFID
  - 能量收集
  - 3GPP
  - WiFi Backscatter
  - 无电池
---
# 反向散射通信在环境IoT中的应用

无源超高频 RFID（ISO/IEC 18000-63）虽然实现了美分级无电池标签，但必须依赖工作人员手持读写器或过门龙门架在数米内抵近扫描，无法像蜂窝网络一样对整座立体仓库、冷链车厢或地下变电站实施无人值守的连续在线盘点；反之，蜂窝 NB-IoT 虽具备百米至公里级覆盖，其数美元的模组 BOM 成本与百毫安级发射峰值电流又决定了它永远不可能贴上单个快递信封或药品包装盒。

为弥合“无源 RFID 覆盖太短”与“NB-IoT 成本功耗太高”之间的空白，3GPP 在 Release 18 完成 **TR 38.848（Study on Ambient IoT in RAN）** 技术评估，并在 Release 19 正式启动无线空口规范制定：利用无处不在的 5G NR 基站与用户终端（UE）充当激励与汇聚基础设施，支撑完全无电池或依靠环境光/射频/热能微储能的超低复杂度环境物联网（Ambient IoT）节点 [1, 2]。

---

## 1. 3GPP Ambient IoT 拓扑与三类终端（Device A/B/C）架构

依据 **3GPP TR 38.848 Section 4.1 & 4.2** [1]，环境物联网按“谁给标签发载波/唤醒信令、谁收反射波”定义了两类最核心的无线接入网拓扑，并按储能能力与发信硬件严格划分了三档终端等级（反射系数物理调制原理参见 [反向散射通信基础](backscatter-communication.md)）：

```text
【Topology 1：基站直连拓扑 (gNB ◄═══► Ambient IoT Device)】
  5G 微基站/宏站 (gNB) ──── 下行连续波/激励帧 (d1) ────► [Ambient IoT 标签]
       ▲                                                       │
       └────────── 反向散射回波或极简主动上行 (d2 = d1) ─────────┘
  *痛点：d1 = d2 较大，前向射频整流冷启动与双程乘性路损最为苛刻。

【Topology 2：中间节点辅助拓扑 (gNB ◄══► UE/Relay ◄══► Ambient IoT Device)】
  5G 基站 (gNB) ◄══ 标准 NR 空口 ══► 车间网关/智能手机 (中间节点) ◄══ 近距激励/反射 (1~10 m) ══► [标签]
  *优势：由近处中间节点就近补能激励 (缩短 d1)，彻底绕开基站远距能量墙。
```

### 1.1 3GPP 三类终端硬件与功耗分级

| 终端等级（TR 38.848） | 能量存储配置 | 上行发信物理机制 | 峰值活跃功耗目标 | 复杂度对标 |
| :--- | :--- | :--- | :--- | :--- |
| **Device A（纯无源）** | 无储能（仅几 nF 瞬态稳压电容） | **纯无源负载阻抗切换反向散射**（无任何信号放大，调制损耗约 $-6\text{ dB}$） | **$\le 1\,\mu\text{W} \sim 10\,\mu\text{W}$** | 增强型蜂窝频段 UHF RFID |
| **Device B（储能反射放大）** | 有储能（微电容/薄膜储能，靠光伏/RF/压电收集） | **带反射放大器的反向散射**（不自建载波本振，靠隧道二极管/亚阈值负阻电路提供 $+10\sim +20\text{ dB}$ 反射增益） | 数十 $\mu\text{W} \sim$ 数百 $\mu\text{W}$ | 带负阻增益的半无源传感器 |
| **Device C（储能极简主动）** | 有储能（环境能量收集充入电容） | **超低功耗主动载波生成与发射**（集成极简开环环形振荡器/PLL，主动发 $-10\sim 0\text{ dBm}$ OOK/FSK） | **$\sim 1\text{ mW}$（上限 $\le 10\text{ mW}$）** | 免电池微瓦待机主动信标 |

---

## 2. 双门槛链路预算方程：能量墙 vs 解调墙

有源低功耗广域网（见 [LPWAN 链路预算计算](link-budget-calculation-lpwan.md)）只需核算接收端信噪比单一门槛；而环境反向散射通信必须**同时满足前向整流激活与反向回波解调两道联立不等式** [1, 3]。

设工作载频为 $f_c$，距离 $d$ 处的单程路径损耗（含多径衰落安全裕量 $M_{\text{fade}}$）记为 $L(d)$（单位：$\text{dB}$）。激励源等效全向辐射功率为 $\text{EIRP}_{\text{TX}} = P_{\text{TX}} + G_{\text{TX}}$，标签天线增益为 $G_{\text{tag}}$，接收机天线增益为 $G_{\text{RX}}$、解调灵敏度为 $S_{\text{RX}}$。

1. **第一道门槛：前向射频供能激活不等式（针对无其它能源的 Device A，或纯靠 RF 涓流充电的 Device B）**
    到达标签芯片输入端的可用射频功率 $P_{\text{in,tag}}$ 必须跨越整流器开启并支撑基带工作所需的最低射频输入门限 $P_{\text{act}}$：

    $$P_{\text{in,tag}}(\text{dBm}) = \text{EIRP}_{\text{TX}} + G_{\text{tag}} - L(d_1) \ge P_{\text{act}}$$

    其中 $P_{\text{act}} = 10\log_{10}\left(\frac{P_{\text{DC,load}}}{\eta_{\text{RF-DC}}}\right)$，受限于肖特基或 CMOS 二极管导通阈值电压（$\sim 150\sim 300\text{ mV}$），在微弱场强下整流效率 $\eta_{\text{RF-DC}}$ 急剧跌落至 $5\%\sim 15\%$。

2. **第二道门槛：反向回波解调灵敏度不等式**
    - 对 **Device A 与 Device B（反向散射体制）**，设标签反射增益为 $G_{\text{refl}}$（Device A 为纯无源调制损耗，$G_{\text{refl,A}} \approx -6\text{ dB}$；Device B 由微电容供电开启负阻反射放大，$G_{\text{refl,B}} \approx +15\text{ dB}$），到达接收机的边带信号功率为：

        $$P_{\text{RX,BS}}(\text{dBm}) = \underbrace{\big[\text{EIRP}_{\text{TX}} + G_{\text{tag}} - L(d_1)\big]}_{P_{\text{in,tag}}} + G_{\text{refl}} + G_{\text{tag}} + G_{\text{RX}} - L(d_2) \ge S_{\text{RX}}$$

        在基站自发自收的 Topology 1（$d_1 = d_2 = d$）下，路径损耗出现**双倍扣减 $-2 L(d)$**！
    - 对 **Device C（主动极简发射体制）**，标签在储能电容电压达标后直接以发射功率 $P_{\text{TX,C}}$ 主动辐射窄带波形，彻底斩断前向传播损耗对反向信号的乘性拖累，退化为单程衰减：

        $$P_{\text{RX,C}}(\text{dBm}) = P_{\text{TX,C}} + G_{\text{tag}} + G_{\text{RX}} - L(d_2) \ge S_{\text{RX}}$$

---

## 3. 手算算例：Topology 1 基站直连下 Device A / B / C 覆盖半径对比

现将上述方程置于同一座大型工业智能仓库内进行同场手算，定量揭示为什么 3GPP 必须划分 A/B/C 三类终端 [1]：

- **统一系统与传播参数**：
    - 频段：Sub-1 GHz 蜂窝频段 $f_c = 900\text{ MHz}$（波长 $\lambda = 0.333\text{ m}$，$1\text{ m}$ 自由空间基准损耗 $20\log_{10}(4\pi / 0.3333) = 31.53\text{ dB}$）；
    - 车间多货架路径损耗模型：取室内路径损耗指数 $n = 3.0$，外加多径与极化失配裕量 $M_{\text{fade}} = 10\text{ dB}$，则单程总损耗与距离 $d$（单位：$\text{m}$）的确定关系为：

        $$L(d) = 31.53 + 30 \log_{10}(d) + 10 = 41.53 + 30 \log_{10}(d) \quad (\text{dB})$$

    - 基站侧（Topology 1 单站共址，$d_1 = d_2 = d$）：微基站下行激励 $\text{EIRP}_{\text{TX}} = +33\text{ dBm}$（$2\text{ W}$），接收天线增益 $G_{\text{RX}} = +6\text{ dBi}$；上行窄带接收带宽 $B = 10\text{ kHz}$，噪声系数 $\text{NF} = 5\text{ dB}$，非相干 FSK/OOK 解调门限 $\text{SNR}_{\min} = 8\text{ dB}$，假设基站自干扰已压至噪底，则接收灵敏度为：

        $$S_{\text{RX}} = -174 + 10\log_{10}(10^4) + 5 + 8 = \mathbf{-121.0\text{ dBm}}$$

    - 标签天线增益：印刷偶极子 $G_{\text{tag}} = 0\text{ dBi}$。

### 3.1 三类终端覆盖半径逐步推演

1. **Device A（纯无源，无储能，基带功耗 $P_{\text{DC}} = 1\,\mu\text{W} = -30\text{ dBm}$）**
    - **算能量墙**：弱场下 CMOS 整流效率 $\eta_{\text{RF-DC}} = 10\%$（$-10\text{ dB}$），故最低射频激活输入功率 $P_{\text{act,A}} = -30 - (-10) = \mathbf{-20.0\text{ dBm}}$。由前向供能不等式：

        $$33.0 + 0 - L(d) \ge -20.0 \implies L(d) \le 53.0\text{ dB}$$

        代入 $41.53 + 30\log_{10}(d) \le 53.0 \implies \log_{10}(d) \le \frac{11.47}{30} = 0.3823 \implies d_{\text{energy,A}} = 10^{0.3823} = \mathbf{2.41\text{ m}}$。
    - **算解调墙**：取无源调制损耗 $G_{\text{refl,A}} = -6.0\text{ dB}$，由反向灵敏度不等式：

        $$33.0 - 6.0 + 6.0 - 2 L(d) \ge -121.0 \implies 2 L(d) \le 154.0 \implies L(d) \le 77.0\text{ dB}$$

        解得 $\log_{10}(d) \le \frac{35.47}{30} = 1.1823 \implies d_{\text{comms,A}} = 10^{1.1823} = \mathbf{15.22\text{ m}}$。
    - **真实覆盖半径**：$R_A = \min(2.41\text{ m},\, 15.22\text{ m}) = \mathbf{2.41\text{ m}}$。
    - *物理诊断*：Device A 根本不是死在基站听不见，而是死在 $2.4\text{ m}$ 以外射频场强跌破 $-20\text{ dBm}$ 后整流器无法冷启动！因此 **Device A 绝无可能由高挂天花板或铁塔上的蜂窝基站直连驱动**，只能用在 Topology 2（由货架隔板上的读写中继或工人兜里的 5G 手机在 $1\sim 2\text{ m}$ 内近场唤醒）。

2. **Device B（室内微光/涓流储能电容 + $+15\text{ dB}$ 负阻反射放大器，活跃功耗 $80\,\mu\text{W}$）**
    - 借助贴片非晶硅微型光伏膜（室内 $200\text{ lux}$ 照度下 $2\text{ cm}^2$ 即可持续采集 $\sim 20\,\mu\text{W}$，攒电 1 秒足以供能发包 $250\text{ ms}$），彻底解除前向射频实时冷启动束缚；唤醒发包时开启亚阈值负阻反射放大（$G_{\text{refl,B}} = +15.0\text{ dB}$）：

        $$33.0 + 15.0 + 6.0 - 2 L(d) \ge -121.0 \implies 2 L(d) \le 175.0 \implies L(d) \le \mathbf{87.5\text{ dB}}$$

        解得 $\log_{10}(d) \le \frac{87.5 - 41.53}{30} = 1.5323 \implies R_B = 10^{1.5323} = \mathbf{34.07\text{ m}}$。
    - *物理诊断*：单颗室内顶置 5G 微站即可实现直径约 $68\text{ m}$（逾 $3600\text{ m}^2$ 标准仓储分区）的无电池全域盘点！

3. **Device C（微电容储能 + $-10\text{ dBm}$ 极简主动 FSK 发射机，发包期峰值功耗 $1.2\text{ mW}$）**
    - 平时深度休眠功耗 $< 1\,\mu\text{W}$，电容充满后以 $P_{\text{TX,C}} = -10.0\text{ dBm}$（$100\,\mu\text{W}$ 射频输出）主动发 $5\text{ ms}$ 短包（单包仅耗电 $6\,\mu\text{J}$）。反向单程链路预算：

        $$-10.0 + 0 + 6.0 - L(d) \ge -121.0 \implies L(d) \le \mathbf{117.0\text{ dB}}$$

        解得 $\log_{10}(d) \le \frac{117.0 - 41.53}{30} = 2.5157 \implies R_C = 10^{2.5157} = \mathbf{327.8\text{ m}}$。

| 3GPP 终端等级 | 瓶颈限制机理 | 最大允许单程路损 $L_{\max}$ | 同一车间微站直连半径 ($n=3.0$) | 推荐网络拓扑 |
| :--- | :--- | :--- | :--- | :--- |
| **Device A（纯无源，$\sim 1\,\mu\text{W}$）** | **前向整流冷启动墙** ($-20\text{ dBm}$) | $53.0\text{ dB}$ | **$2.4\text{ m}$** | Topology 2（手机/货架近距节点激励） |
| **Device B（储能 + $+15\text{ dB}$ 反射放大）** | 反向双程乘性路损 ($2 L(d)$) | $87.5\text{ dB}$ | **$34.1\text{ m}$** | Topology 1 室内微站 / Topology 2 |
| **Device C（储能 + $-10\text{ dBm}$ 主动 TX）** | 反向单程接收灵敏度 ($L(d)$) | $117.0\text{ dB}$ | **$327.8\text{ m}$** | Topology 1 室内外宏站/微站广覆盖 |

---

## 4. 环境反向散射与 3GPP 空口落地的工程挑战

### 4.1 蜂窝频分/时分双工激励波与自干扰隔离

传统 UHF RFID 读写器可以独占信道发射纯净单音连续波（CW）；但在 5G NR 授权频段内，若在 TDD 载波上让同一 gNB 边发下行 CW 激励边收同频反射波，需要逾 $110\text{ dB}$ 全双工自干扰消除硬件，现网存量基站完全不具备该硬件。因此 3GPP Rel-19 重点收敛两条免基站硬件大改的工程路线 [1, 2]：
- **FDD 上下行跨频段频移**：基站在 FDD 下行频段（或保护带）发激励波，Device A/B 标签利用大频移或倍频混频把反射信号搬入 FDD 上行频段（相差数十 MHz），但无晶振标签生成数十 MHz 精准频偏会显著推高功耗；
- **异站/中间节点双基地收发（Topology 2）**：由相邻微站或车间锚点 UE 在上行授权资源块内就近发纯单音激励，基站在隔开小频偏（如 $100\sim 500\text{ kHz}$）的邻近 PRB 上用常规上行接收机直接解调。

### 4.2 无晶振标签的极端时钟频偏（$\pm 10^4\text{ ppm}$）

为将标签 BOM 压至十美分级并消除起振能耗，Device A 与部分 Device B 不焊接石英晶振，全靠片上 RC 或环形振荡器提取符号定时与副载波，频率容差劣至 $1000\sim 10000\text{ ppm}$（$0.1\%\sim 1\%$，而标准 NR UE 要求 $\le \pm 0.1\text{ ppm}$）。这导致标签无法直接映射到标准 5G NR $15\text{ kHz}$ 正交 OFDM 子载波网格（否则严重的载波间干扰 ICI 会毁掉邻近手机业务），必须在 NR 带内切出独立的窄带保护子带（Guard Band / Standalone Resource），并采用对频偏不敏感的曼彻斯特编码 OOK 或宽频偏包络 FSK 波形 [1]。

### 4.3 万级标签盘点碰撞与微焦级安全预算

一座立体仓库同时存在 $10^4$ 枚货箱标签时，无源标签既没有高精度时钟跑 TDMA，也听不见彼此的微弱反射波（无法做 CSMA 载波侦听）。空口必须沿用改进型帧时隙 ALOHA（Framed Slotted ALOHA，动态 $Q$ 值调节时隙总数 $N_{\text{slot}} = 2^Q$）：在无捕获效应的经典单包接收模型下，当帧长等于标签数时最大吞吐效率上限仅为 $1/e \approx \mathbf{36.8\%}$，万枚标签全盘点需耗费约 $2.7 \times 10^4$ 个时隙 [3]。同时，Device B/C 在电容充放电的微焦耳预算内只能执行对称分组密码（如 128-bit AES 硬件协处理器单块加密耗能 $< 5\text{ nJ}$，或轻量认证加密 ASCON）滚动会话令牌，严禁照搬互联网证书握手协议栈。

---

## 参考文献

1. 3GPP TR 38.848, *Study on Ambient IoT (Internet of Things) in RAN*, Release 18, v18.0.0, Sept. 2023 (Section 4 Deployment topologies & device categorization; Section 6 Link budget evaluations).
2. 3GPP RP-234058, *New SID: Study on solutions for Ambient IoT (Internet of Things) in NR*, RAN#102, Dec. 2023 (Release 19 RAN1/RAN2/RAN4 study item description).
3. C. Boyer and S. Roy, "Backscatter Communication and RFID: Coding, Energy, and MIMO Analysis," *IEEE Transactions on Communications*, vol. 62, no. 3, pp. 770–785, Mar. 2014.
4. V. Liu, A. Parks, V. Talla, S. Gollakota, D. Wetherall, and J. R. Smith, "Ambient Backscatter: Wireless Communication Out of Thin Air," in *Proc. ACM SIGCOMM*, Aug. 2013, pp. 39–50.
5. B. Kellogg, V. Talla, S. Gollakota, and J. R. Smith, "Passive Wi-Fi: Bringing Low Power to Wi-Fi Transmissions," in *Proc. USENIX NSDI*, Mar. 2016, pp. 151–164.
6. F. Amato, C. W. Peterson, B. P. Degnan, and G. D. Durgin, " Tunneling RFID Tags for Long-Range and Low-Power Microwave Applications," *IEEE Journal of Radio Frequency Identification*, vol. 2, no. 2, pp. 93–103, June 2018 (Device B reflection amplifier foundation).
