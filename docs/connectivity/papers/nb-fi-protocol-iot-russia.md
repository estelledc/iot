---
schema_version: '1.0'
id: nb-fi-protocol-iot-russia
title: NB-Fi协议在IoT中的技术特点分析
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - lpwan-comparison
  - lora-vs-sigfox-vs-nbiot
tags:
  - NB-Fi
  - LPWAN
  - 超窄带
  - WAVIoT
  - UNB
  - 俄罗斯
  - Sigfox对比
---
# NB-Fi协议在IoT中的技术特点分析

在免授权 Sub-GHz 超窄带（Ultra-Narrowband, UNB）LPWAN 阵营中，法国 Sigfox 凭借 $100\text{ Hz}$ 极窄信号与闭源运营商网络一度声名大噪，但它的两处硬伤却让众多公用事业表计客户望而却步：**一是每日仅限 $4$ 次、每次 $8\text{ Bytes}$ 的残缺下行能力（无法对远程阀门或智能电表做灵活双向控制与计费参数下发）；二是网络架构强绑定单一全球运营商，企业无法自建私有基站**。

由俄罗斯 WAVIoT 公司主导开发并在俄罗斯联邦国家标准体系中被采纳为 **GOST R 70036（及 PNST 354）** 的 **NB-Fi（Narrowband Fidelity）** 协议，走了一条“**开放规范 + 双向对称超窄带 + 可自建私有基站**”的差异化路线：它把单个信道宽度极致压缩至 **$50\text{ Hz}$**（比 Sigfox 的 $100\text{ Hz}$ 还窄一半！），配合速率自适应（$50\text{ bps} \sim 25.6\text{ kbps}$）、独立全双工基站收发架构与基于 SDR 的软件化基带，在欧亚智能水电气表与配网监测市场形成了独特的区域生态。

---

## 1. NB-Fi 物理层极致窄带机理与灵敏度核算

### 1.1 $50\text{ Hz}$ 超窄带 DBPSK 的热噪声底极限手算

NB-Fi 运行在免授权 Sub-GHz ISM 频段（俄罗斯标准 $868.7\sim 869.2\text{ MHz}$，总宽 $500\text{ kHz}$；亦可配置在 $433/915\text{ MHz}$）。其最远距离挡位采用 **DBPSK（差分二相相移键控）**，占用物理带宽仅 **$BW = 50\text{ Hz}$**（数据速率 $R_b = 50\text{ bps}$），外加前向纠错（卷积码 + 交织）保护。

代入热噪声底与接收灵敏度基本物理公式（设基站接收机低噪放噪声系数 $NF = 3.5\text{ dB}$，DBPSK 叠加 FEC 后达到 $10^{-3}$ 误比特率所需最小信噪比 $\text{SNR}_{\min} \approx +5.5\text{ dB}$）：
1. **$50\text{ Hz}$ 信道热噪声底功率**：

    $$N_{50\text{Hz}} = -174 + 10\log_{10}(50) = -174 + 16.99 = \mathbf{-157.01\text{ dBm}}$$

2. **基站侧极限接收灵敏度 $S_{\text{rx}}$**：

    $$S_{\text{rx}} = -157.01 + 3.5 + 5.5 = \mathbf{-148.01\text{ dBm}}$$

    （对比 LoRa SF12 $125\text{ kHz}$ 灵敏度 $-137\text{ dBm}$ 深了约 **$11\text{ dB}$**！）。
3. **最大耦合损耗（MCL）与覆盖核算**：
    在俄罗斯 $868.8\text{ MHz}$ 法规允许的 $+14\text{ dBm}$（$25\text{ mW}$）发射功率下，配基站 $+6\text{ dBi}$ 高增益玻璃钢天线与终端 $0\text{ dBi}$ 天线（扣除 $2\text{ dB}$ 馈线损），理论极限最大允许路径损耗高达：

    $$\text{MAPL} = 14 + 6 - 2 - (-148.0) = \mathbf{166.0\text{ dB}}$$

    在城区非视距条件下轻松实现 $3\sim 6\text{ km}$ 深度地下室穿透，在开阔草原郊区视距可达 $15\sim 30\text{ km}$！

### 1.2 NB-Fi vs Sigfox vs LoRaWAN 架构核心差异

| 技术参数 | NB-Fi (GOST R / WAVIoT) | Sigfox (0G UNB) | LoRaWAN (CSS) |
|---|---|---|---|
| **物理层调制与带宽** | DBPSK / BPSK，**$50\text{ Hz}\sim 25.6\text{ kHz}$ 自适应** | DBPSK，$100\text{ Hz}$（欧美 $600\text{ Hz}$） | 啁啾扩频 CSS，$125/250/500\text{ kHz}$ |
| **速率自适应范围** | $50 / 400 / 3200 / 25600\text{ bps}$ 连续跳档 | 固定 $100\text{ bps}$（美区 $600\text{ bps}$） | $293\text{ bps}\sim 21.9\text{ kbps}$（SF7~SF12） |
| **双向对称性与载荷** | **全双向支持**（含 DRX 定时接收与 CRX 连续监听，支持分片大包传输） | 极度非对称（上行 $12\text{ B}$ / 下行限 $4\times 8\text{ B/天}$） | Class A/B/C 双向，$51\sim 222\text{ B/帧}$ |
| **加密体系** | 原生支持 **XTEA / 俄罗斯国标 GOST 28147-89 (Magma) / AES** | AES-128 可选（部分早期无端到端加密） | 标准 AES-128 双层密钥（NwkSKey + AppSKey） |
| **基站与建网模式** | **SDR 全双工基站**（独立上下行收发通道，**支持企业完全私有化建网**） | 封闭公网运营商（现正转型开放模组） | 高度开放私有/公网混合生态 |

---

## 2. 物理层隐性代价手算：晶振温漂墙与空口时长账本

既然把信道缩到 $50\text{ Hz}$ 能多赚 $11\text{ dB}$ 灵敏度，为什么全世界不都把带宽缩到 $50\text{ Hz}$？算清下面两笔硬物理账就能立刻看破 UNB 的代价边界：

1. **晶振频率漂移（CFO）与基站全频段盲搜算力税**：
    一颗普通几美分的石英晶振（XTAL）在 $-40^\circ\text{C}\sim +85^\circ\text{C}$ 俄罗斯严寒户外温宽下，频偏高达 $\pm 20\text{ ppm}$。在 $868.8\text{ MHz}$ 载频下，终端实际发出的中心频率会漂移：

    $$\Delta f_{\text{CFO}} = 868.8\times 10^6 \times 20\times 10^{-6} = \mathbf{\pm 17,376\text{ Hz}\ (\pm 17.4\text{ kHz})!}$$

    这个频偏竟然是 **$50\text{ Hz}$ 信号带宽本身的 $347$ 倍**！
    - **后果一（下行灾难）**：终端如果自己开 $50\text{ Hz}$ 窄滤波器去听基站下行，根本听不到漂在 $17\text{ kHz}$ 外的基站信号！因此 NB-Fi 终端必须配备高稳昂贵的 **TCXO（温补晶振，$\pm 0.5\sim \pm 1.5\text{ ppm}$）**，并在每次收到基站下行帧时做闭环频偏跟踪校准（把下行带宽设得比上行宽）；
    - **后果二（基站 SDR 高算力）**：基站不能预设信道网格，必须用高动态范围 ADC 对整个 $500\text{ kHz}$ 频带做连续高点数实时 FFT（例如每根频谱仓宽仅 $10\text{ Hz}$ 的 $65,536$ 点滑窗 FFT 频谱瀑布流），才能把随机漂移在任意频点上的数千条 $50\text{ Hz}$ 细丝一一捞出来！
2. **极低速率下的单帧发射时长与电池峰值压力**：
    在最低速 $50\text{ bps}$ 档位，发一帧含前导码、$4\text{ B}$ 设备 ID、$8\text{ B}$ 业务载荷、FEC 冗余与 CRC 的完整帧（约 $288\text{ bits}$），单次连续发射时长高达：

    $$T_{\text{tx}} = \frac{288\text{ bits}}{50\text{ bps}} = \mathbf{5.76\text{ 秒!}}$$

    以 $+14\text{ dBm}$ 典型射频发射电流 $45\text{ mA}$ 计算，发一包就要消耗 **$259.2\text{ mAs}$**，并且长达 $5.76\text{ s}$ 的连续发射在欧洲 ETSI $1\%$ 占空比限制下每小时最多只能发 $6$ 包，且对低温下锂亚电池的持续放电电压平台提出严苛挑战（因此 NB-Fi 协议强制引入了**类似 ADR 的自适应速率切换**，信号好的节点自动跳升至 $400\text{ bps}$ 或 $3200\text{ bps}$ 把发包时长压回 $90\text{ ms}$！）。

---

## 3. 真实失效边界与全球化选型约束

1. **地缘合规与全球供应链孤岛风险**：
    NB-Fi 协议的原生芯片（如基于 AX5043 / STM32WL 移植协议栈或 WAVIoT 自研 NB-Fi 芯片）、基站设备与标准演进高度集中在俄罗斯及独联体国家（顺应当地国家标准 GOST 与数据主权要求）。对于面向欧美、亚太或全球多区域出货的物联网企业，NB-Fi 缺乏多芯片大厂互操作生态与全球公网覆盖，供应链单一锁定风险极高。
2. **多普勒与快衰落死区**：
    在 $50\text{ bps}$ 模式下，单比特持续长达 $20\text{ ms}$。即便汽车以 $36\text{ km/h}$（$10\text{ m/s}$）低速行驶，$868\text{ MHz}$ 多普勒频移达 $29\text{ Hz}$（超过信号带宽一半！），相干时间仅 $14.6\text{ ms} < 20\text{ ms}$，彻底击穿 DBPSK 相邻比特相位差分假设。因此 NB-Fi 低速长距档**严格局限于完全静止的固定表计（水表/电表/热表）**，绝不可用于车载移动追踪。

## 参考文献

[1] Rosstandart (Federal Agency on Technical Regulating and Metrology), *Information technology — Internet of Things — Protocol of wireless data transmission based on narrow-band modulation of radio signal (NB-Fi)*, Preliminary National Standard PNST 354-2019 / GOST R 70036, Moscow, Russia.
[2] WAVIoT, *NB-Fi Open Protocol Specification (Physical, Link, and Transport Layers)*, Rev. 2.1, 2020.
[3] M. Stusek, D. Moltchanov, P. Masek, K. Mikhaylov, O. Zeman, M. Roubicek, Y. Koucheryavy, and J. Hosek, "Accuracy assessment and cross-validation of LPWAN propagation models in urban scenarios," *IEEE Access*, vol. 8, pp. 154625–154636, 2020.
[4] U. Raza, P. Kulkarni, and M. Sooriyabandara, "Low power wide area networks: An overview," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 2, pp. 855–873, 2nd Quart. 2017.
[5] A. Finnegan and S. Brown, "A comparative survey of LPWA networking," arXiv:1802.04222, Feb. 2018.
