---
schema_version: '1.0'
id: rf-front-end-lna-pa-design
title: 射频前端LNA/PA设计基础与指标
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - rf-filter-saw-baw-iot
  - antenna-impedance-matching-network
tags:
  - LNA
  - PA
  - FEM
  - 噪声系数
  - PAE
  - 射频前端
  - IoT
---
# 射频前端LNA/PA设计基础与指标

当单芯片蓝牙/Zigbee/Thread（如 nRF52840、EFR32）或 Sub-GHz LoRa / Wi-Fi 6 SoC 内置收发器的 $+4\text{–}+10\ \mathrm{dBm}$ 发射功率与 $5\text{–}7\ \mathrm{dB}$ 接收噪声系数无法穿透两堵钢筋混凝土承重墙或覆盖数公里园区时，硬件架构必须外挂集成**低噪声放大器（LNA）、功率放大器（PA）与收发切换开关（SPDT）的射频前端模组（Front-End Module, FEM，如 Skyworks SKY66112-11 或 TI CC2592）**[5, 6]。然而射频前端绝不是“串进去就能拉远距离”的数字缓冲器——**把声表滤波器（SAW）放错位置直接毁掉级联噪声系数、未做邻道强干扰 LNA 旁路（Bypass）把混频器交调顶死、未给高均峰比 OFDM 信号预留 PA $1\ \mathrm{dB}$ 压缩点功率回退导致频谱再生（ACPR）超标，或是换了一根高增益天线直接突破法规 EIRP 上限**，是无线硬件定型送检时最高发的四类翻车事故 [1, 2, 3]。

---

## 1. 接收链路 Friis 级联噪声与三阶交调截点（IIP3）矛盾

### 1.1 Friis 级联噪声方程与接收机热噪声极限灵敏度

室温 $T_0 = 290\ \mathrm{K}$ 下，$1\ \mathrm{Hz}$ 带宽内的匹配热噪声基底功率为 $k_B T_0 = 4.00 \times 10^{-21}\ \mathrm{W/Hz} = \mathbf{-174\ \mathrm{dBm/Hz}}$。设级联接收前端第 $k$ 级的**线性噪声因子**为 $F_k = 10^{\mathrm{NF}_k / 10}$（无源滤波器/开关的噪声系数在热平衡下严格等于其插入损耗 $\mathrm{NF}_k = \mathrm{IL}_k\ [\mathrm{dB}]$，对应线性功率增益 $G_k = 1 / F_k < 1$），根据 **H. T. Friis 级联噪声定理** [4]，系统总噪声因子 $F_{\mathrm{tot}}$ 与最低可解调接收灵敏度 $S_{\mathrm{RX}}$ 为：

$$
F_{\mathrm{tot}} = F_1 + \frac{F_2 - 1}{G_1} + \frac{F_3 - 1}{G_1 G_2} + \cdots, \qquad S_{\mathrm{RX}}\ [\mathrm{dBm}] = -174 + 10\log_{10}(F_{\mathrm{tot}}) + 10\log_{10}(\mathrm{BW}) + \mathrm{SNR}_{\min}
$$

其中 $\mathrm{BW}$ 为信号等效解调噪声带宽（$\mathrm{Hz}$），$\mathrm{SNR}_{\min}$ 为目标误包率下的基带解调门限（如 $1\ \mathrm{Mbps}$ BLE GFSK 约 $9\text{–}10\ \mathrm{dB}$，LoRa `SF12` 扩频可低至 $-20\ \mathrm{dB}$）。Friis 公式揭示了两条铁律：① **天线到 LNA 输入引脚之间的任何无源损耗（SPDT 开关插损、SAW 滤波器插损、过长微带线损耗）都会 $1:1$ 毫无折扣地直接加到整机 $\mathrm{NF}_{\mathrm{tot}}$（$\mathrm{dB}$）上**；② LNA 自身的增益 $G_{\mathrm{LNA}}$ 足够高（$12\text{–}18\ \mathrm{dB}$）时，能将后级廉价 SoC 内部混频器的高噪声彻底除小压扁。

### 1.2 抗阻塞线性度：级联输入三阶交调截点（$\mathrm{IIP3}$）的反向制约

既然 LNA 增益越高越能压低噪声，为什么不能把 LNA 增益做到 $30\ \mathrm{dB}$？答案是**三阶交调失真（IMD3）** [1]。当工作在 $f_0 = 2\,440\ \mathrm{MHz}$ 的传感器旁边恰好有一台强功率路由器在邻近两个信道 $f_1 = 2\,445\ \mathrm{MHz}$ 和 $f_2 = 2\,450\ \mathrm{MHz}$ 发射干扰波时，非线性放大器的三次项产生两个三阶交调产物 $2 f_1 - f_2 = \mathbf{2\,440\ \mathrm{MHz}}$，**不偏不倚正好砸在有用信号信道正中央，任何后端基带滤波器都无法滤除**！

用线性毫瓦（$\mathrm{mW}$）表示各级输入三阶截点 $p_{\mathrm{IIP3},k} = 10^{\mathrm{IIP3}_k[\mathrm{dBm}]/10}$ 与线性功率增益 $G_k$，最坏同相叠加下的**级联输入三阶截点 $p_{\mathrm{IIP3,tot}}$** 为 [1]：

$$
\frac{1}{p_{\mathrm{IIP3,tot}}} = \frac{1}{p_{\mathrm{IIP3},1}} + \frac{G_1}{p_{\mathrm{IIP3},2}} + \frac{G_1 G_2}{p_{\mathrm{IIP3},3}} + \cdots
$$

注意它与 Friis 公式**结构完全相反**：前级增益 $G_1 G_2$ 站在了最后一项的**分子**上！前级 LNA 增益越大，灌进后级 SoC 混频器的干扰幅度越大，系统总 $\mathrm{IIP3}_{\mathrm{tot}}$ 反而被拉得越低！

### 1.3 不跳步算例：外置 FEM 接收链路 $\mathrm{NF}$、灵敏度与 $\mathrm{IIP3}$ 完整联算

考察一个恶劣工业 $2.4\ \mathrm{GHz}$ IEEE 802.15.4 / Thread 网关接收前端（等效带宽 $\mathrm{BW} = 2.0\ \mathrm{MHz} \implies 10\log_{10}(\mathrm{BW}) = 63.01\ \mathrm{dBHz}$，解调门限 $\mathrm{SNR}_{\min} = 4.0\ \mathrm{dB}$）。为防止隔壁车间 Wi-Fi AP 带外强信号直接打饱 LNA，采用“**天线 $\rightarrow$ 前置 SAW 带通滤波器（级 1）$\rightarrow$ SKY66112-11 FEM 内部开关+LNA（级 2）$\rightarrow$ 主控 SoC 内部接收机（级 3）**”架构：
- **级 1（无源 SAW 滤波器）**：插入损耗 $\mathrm{IL}_1 = 1.8\ \mathrm{dB} \implies F_1 = 10^{0.18} = 1.5136$，$G_1 = 1 / 1.5136 = 0.6607$，无源器件 $p_{\mathrm{IIP3},1} \to \infty$；
- **级 2（FEM LNA 高增益档 [5]）**：$\mathrm{NF}_2 = 1.9\ \mathrm{dB} \implies F_2 = 10^{0.19} = 1.5488$，增益 $G_{2,\mathrm{dB}} = +12.0\ \mathrm{dB} \implies G_2 = 15.849$，$\mathrm{IIP3}_2 = +3.0\ \mathrm{dBm} \implies p_{\mathrm{IIP3},2} = 1.995\ \mathrm{mW}$；
- **级 3（SoC 内部接收口）**：$\mathrm{NF}_3 = 6.5\ \mathrm{dB} \implies F_3 = 10^{0.65} = 4.4668$，$\mathrm{IIP3}_3 = -4.0\ \mathrm{dBm} \implies p_{\mathrm{IIP3},3} = 0.3981\ \mathrm{mW}$。

1. **手算级联噪声系数与接收灵敏度增益**：

    $$F_{\mathrm{tot}} = 1.5136 + \frac{1.5488 - 1}{0.6607} + \frac{4.4668 - 1}{0.6607 \times 15.849} = 1.5136 + 0.8306 + 0.3311 = \mathbf{2.6753}$$

    $$\mathrm{NF}_{\mathrm{tot}} = 10 \log_{10}(2.6753) = \mathbf{4.27\ \mathrm{dB}}$$

    $$S_{\mathrm{RX,FEM}} = -174 + 4.27 + 63.01 + 4.0 = \mathbf{-102.72\ \mathrm{dBm}}$$

    （对比不加 FEM 直接“SAW + 裸 SoC”时的 $\mathrm{NF} = 1.8 + 6.5 = 8.30\ \mathrm{dB}$、灵敏度 $-98.69\ \mathrm{dBm}$，外置 LNA 实打实赢回了 **$+4.03\ \mathrm{dB}$ 接收灵敏度**，在室内对数距离路径损耗指数 $n \approx 3.0$ 下相当于扩大约 $36\%$ 穿墙覆盖半径。）

2. **手算级联三阶截点 $\mathrm{IIP3}_{\mathrm{tot}}$ 与 LNA Bypass 自动增益切换必要性**：

    $$\frac{1}{p_{\mathrm{IIP3,tot}}} = 0 + \frac{0.6607}{1.995\ \mathrm{mW}} + \frac{0.6607 \times 15.849}{0.3981\ \mathrm{mW}} = 0.3312 + 26.303 = \mathbf{26.634\ \mathrm{mW}^{-1}}$$

    $$p_{\mathrm{IIP3,tot}} = \frac{1}{26.634} = 0.03755\ \mathrm{mW} \implies \mathrm{IIP3}_{\mathrm{tot}} = 10 \log_{10}(0.03755) = \mathbf{-14.25\ \mathrm{dBm}}$$

    看清第 3 项贡献了 **$98.8\%$** 的非线性恶化！当目标节点就贴在网关 $0.5\ \mathrm{m}$ 旁发射 $+10\ \mathrm{dBm}$ 信号（网关天线口收到 $-18\ \mathrm{dBm}$）时，已经逼近压缩点（理论三阶多项式输入 $1\ \mathrm{dB}$ 压缩点 $P_{1\mathrm{dB}} \approx \mathrm{IIP3} - 9.6\ \mathrm{dB} \approx \mathbf{-23.9\ \mathrm{dBm}}$ [1]）发生近场阻塞丢包！因此固件一旦读到 `RSSI > -35 dBm`，**必须立即拉控制脚将 SKY66112-11 切入 `LNA Bypass` 直通衰减档**（$G_{2,\mathrm{dB}} = -2.0\ \mathrm{dB}$），瞬间将系统 $\mathrm{IIP3}_{\mathrm{tot}}$ 抬升 $+14\ \mathrm{dB}$ 至 $-0.2\ \mathrm{dBm}$，完美兼顾远距弱信号灵敏度与近场抗强阻塞！

---

## 2. 发射功放（PA）$1\ \mathrm{dB}$ 压缩回退、附加效率（PAE）与热耗散手算

### 2.1 恒包络调制（Class E/F）vs 高 PAPR 正交频分复用（Class AB 回退陷阱）

功率放大器的**功率附加效率（Power-Added Efficiency, PAE）**定义为净增射频功率占直流供电功率 $P_{\mathrm{DC}} = V_{\mathrm{DD}} I_{\mathrm{DC}}$ 的比例，剩余部分全部转化为芯片焦耳热 $P_{\mathrm{heat}}$ [2]：

$$
\mathrm{PAE} = \frac{P_{\mathrm{out}} - P_{\mathrm{in}}}{P_{\mathrm{DC}}}, \qquad P_{\mathrm{heat}} = P_{\mathrm{DC}} - (P_{\mathrm{out}} - P_{\mathrm{in}}) \approx P_{\mathrm{DC}} - P_{\mathrm{out}}
$$

为什么 LoRa / BLE 功放又省电又凉快，而 Wi-Fi 6 / LTE Cat.1 功放一发包就烫手费电？核心分水岭在于调制波形的**峰均功率比（Peak-to-Average Power Ratio, PAPR）**：

| 无线制式与调制波形 | 包络特征与 $\mathrm{PAPR}$ | 允许的 PA 偏置工作类 | 工作点相对输出 $1\ \mathrm{dB}$ 压缩点（$\mathrm{OP}_{1\mathrm{dB}}$） | 典型实测工作 $\mathrm{PAE}$ |
| :--- | :--- | :--- | :--- | :--- |
| **BLE (GFSK) / LoRa (CSS)** | **恒包络**（幅度恒定，信息全在瞬时频偏，$\mathrm{PAPR} \approx 0\ \mathrm{dB}$） | **开关类 Class E / F 或深度饱和 Class C** | **无需回退**，直接贴在饱和区运行（谐波靠后端 LPF 滤除） | **$50\%\text{–}68\%$** |
| **Zigbee / Thread (O-QPSK)** | 准恒包络（半正弦成形，$\mathrm{PAPR} \approx 0\text{–}2\ \mathrm{dB}$） | 高效 Class AB 轻度饱和 | 仅需 $1\text{–}2\ \mathrm{dB}$ 轻微回退 | $38\%\text{–}48\%$ |
| **Wi-Fi 6 (64/256-QAM OFDM)** | **强非恒包络**（多子载波同相叠加尖峰，$\mathrm{PAPR} \approx 8\text{–}10\ \mathrm{dB}$） | **高线性 Class AB** | **平均输出功率必须从 $\mathrm{OP}_{1\mathrm{dB}}$ 大幅回退（Back-Off）$7\text{–}9\ \mathrm{dB}$！** | **跌至 $14\%\text{–}22\%$！** |

### 2.2 不跳步算例：Wi-Fi PA $8\ \mathrm{dB}$ 功率回退电流账本与 SoC 过激励炸谱事故

设某 $2.4\ \mathrm{GHz}$ Wi-Fi/BLE 双模 FEM 内部 Class-AB PA 的小信号线性增益 $G_{\mathrm{PA}} = 26.0\ \mathrm{dB}$，输出 $1\ \mathrm{dB}$ 压缩点 $\mathrm{OP}_{1\mathrm{dB}} = +26.0\ \mathrm{dBm}$（$398.1\ \mathrm{mW}$），在 $\mathrm{OP}_{1\mathrm{dB}}$ 峰值点处效率 $\mathrm{PAE}_{\mathrm{max}} = 40\%$（供电 $V_{\mathrm{DD}} = 3.3\ \mathrm{V}$）。

1. **发射 Wi-Fi 802.11n/ax MCS7（64-QAM OFDM，要求 $\mathrm{EVM} \le -28\ \mathrm{dB}$，需从 $\mathrm{OP}_{1\mathrm{dB}}$ 回退 $8.0\ \mathrm{dB}$）**：
    - 最大合规线性平均发射功率：$P_{\mathrm{out,avg}} = +26.0 - 8.0 = \mathbf{+18.0\ \mathrm{dBm}}$（$63.10\ \mathrm{mW}$）。
    - 对应的主控 SoC 射频输出口激励功率**必须精确衰减设定在**：

        $$P_{\mathrm{in,SoC}} = P_{\mathrm{out,avg}} - G_{\mathrm{PA}} = +18.0 - 26.0 = \mathbf{-8.0\ \mathrm{dBm}}\ (0.158\ \mathrm{mW})$$

        > **致命新手错误**：许多工程师以为“想发最大功率就把 SoC 内部功率寄存器也拉满到 $+10\ \mathrm{dBm}$ 再喂给外置 PA”——$+10\ \mathrm{dBm} + 26\ \mathrm{dB} = +36\ \mathrm{dBm}$ 比 $\mathrm{OP}_{1\mathrm{dB}}$ 超出了整整 $10\ \mathrm{dB}$，PA 被严重打穿深度削顶，OFDM 星座图糊成一团（对端根本解不出包，重传率 $100\%$），邻道功率泄漏（ACPR）超标 $25\ \mathrm{dB}$，甚至直接烧毁 PA 栅极输入端！
    - **核算回退区的真实效率与发热**：对于传统固定偏置 Class-AB 放大器，电压摆幅随功率回退按 $\sqrt{P}$ 下降，而静态偏置加直流平均电流下降缓慢，导致 $\mathrm{PAE}$ 近似按功率回退幅度的平方根至线性比例崩塌（$8\ \mathrm{dB}$ 回退下实测 $\mathrm{PAE}_{\mathrm{backoff}} \approx 16.5\%$）[2]：

        $$P_{\mathrm{DC}} = \frac{63.10 - 0.16}{0.165} = \mathbf{381.5\ \mathrm{mW}} \implies I_{\mathrm{DD}} = \frac{0.3815\ \mathrm{W}}{3.3\ \mathrm{V}} = \mathbf{115.6\ \mathrm{mA}}$$

        $$P_{\mathrm{heat}} = 381.5 - 63.1 = \mathbf{318.4\ \mathrm{mW}}$$

        输出仅 $63\ \mathrm{mW}$ 电磁波，却在 $3 \times 3\ \mathrm{mm}$ QFN 芯片底部焊盘上集中释放 **$318\ \mathrm{mW}$ 热功率**！因此 FEM 底部中心接地焊盘（Exposed Thermal Pad）**必须打满 $3 \times 3$ 阵列的 $\varnothing 0.25\ \mathrm{mm}$ 接地导热过孔直通主 GND 铜平面**，既排热又提供极低源极寄生电感（若少打过孔引入 $0.5\ \mathrm{nH}$ 源极寄生电感，$2.4\ \mathrm{GHz}$ 下不仅增益掉 $2\ \mathrm{dB}$，还极易破坏 Rollett 稳定因子 $K < 1$ 引发高频自激！）。

---

## 3. 法规等效全向辐射功率（EIRP）与谐波杂散硬约束

全球无线电认证（中国 SRRC、欧盟 ETSI EN 300 328 [3]、美国 FCC Part 15.247 [7]）考核的从来不只是芯片引脚上的传导功率 $P_{\mathrm{TX,cond}}$，而是计入馈线/滤波器损耗 $L_{\mathrm{feed}}$ 与天线峰值方向性增益 $G_{\mathrm{ant}}$（单位：$\mathrm{dBi}$）后的**等效全向辐射功率（EIRP）**：

$$
\mathrm{EIRP}\ [\mathrm{dBm}] = P_{\mathrm{TX,cond}}\ [\mathrm{dBm}] - L_{\mathrm{feed}}\ [\mathrm{dB}] + G_{\mathrm{ant}}\ [\mathrm{dBi}]
$$

1. **换外置高增益玻璃钢天线直接导致欧盟/中国认证违法超标**：
    在欧盟 CE（ETSI EN 300 328 [3]）与中国 $2.4\ \mathrm{GHz}$ 宽带数据传输规范中，**总 $\mathrm{EIRP}$ 硬上限为 $+20.0\ \mathrm{dBm}$（$100\ \mathrm{mW}$）**（且 OFDM 功率谱密度上限为 $+10\ \mathrm{dBm/MHz}$）。若原本使用 $G_{\mathrm{ant}} = +2.0\ \mathrm{dBi}$ 的 PCB 天线、馈线损耗 $0.5\ \mathrm{dB}$，传导功率可设到 $+18.5\ \mathrm{dBm}$（$\mathrm{EIRP} = +20.0\ \mathrm{dBm}$ 刚好压线合规）；一旦现场客户私自拧上一根 $+8.0\ \mathrm{dBi}$ 的高增益室外全向鞭状天线，$\mathrm{EIRP}$ 飙升至 **$+26.0\ \mathrm{dBm}$（超标 4 倍）**！要合法搭配 $+8.0\ \mathrm{dBi}$ 天线，固件必须把传导发射功率反向回调至 $\le +12.5\ \mathrm{dBm}$（此时接收链路依然享受 $+8.0\ \mathrm{dBi}$ 的高增益收益，上行和下行链路对称性反而更好！）。
2. **Sub-GHz 二次/三次谐波精准砸进蜂窝手机频段**：
    $868\ \mathrm{MHz} / 915\ \mathrm{MHz}$ LoRa 开关类高效 PA 出口含有极强的二次谐波（$1\,736\ \mathrm{MHz} / 1\,830\ \mathrm{MHz}$，正好落在 **LTE Band 3 手机通信频段**）与三次谐波（$2\,604\ \mathrm{MHz} / 2\,745\ \mathrm{MHz}$，落在 **LTE Band 7/41**）。法规强制要求 $1\ \mathrm{GHz}$ 以上辐射杂散 **$\le -30\ \mathrm{dBm}$（ETSI 部分受保护频段甚至严至 $-36\text{ 至 }-54\ \mathrm{dBm}$）**——PA 出口与天线之间**绝对不可省掉多阶 $LC$ 椭圆低通/谐波陷波匹配网络**（对二次谐波抑制度须 $> 50\ \mathrm{dB}$）。
3. **天线严重失配（高 VSWR）与 TDD 热切换烧穿 SPDT 开关**：
    - 金属门锁或水表井盖紧贴天线导致驻波比恶化至 $\mathrm{VSWR} = 6:1$（反射功率占比 $\lvert \Gamma \rvert^2 = \left(\frac{6-1}{6+1}\right)^2 = 51\%$）时，正向波与反射波在 PA 漏极叠加出近 $2\times$ 电压峰值，极易击穿低压 CMOS PA 栅氧（须在手册确认 `Ruggedness 10:1 VSWR No Damage` 指标）；
    - TDD 收发切换时，MCU GPIO 控制时序必须严格遵循**“先拉低 `PA_EN` 等 $1\text{–}2\ \mu\mathrm{s}$ 射频包络泄尽 $\rightarrow$ 再翻转 `SPDT_CTRL` 切向 `RX`”**的冷切换（Cold-Switching）顺序，严禁在 $+22\ \mathrm{dBm}$ 满功率发射半途带电硬切 SPDT 开关（Hot-Switching 会瞬间打穿 SOI 开关管栅沟道！）。

---

## 4. 参考文献

[1] Razavi, B. *RF Microelectronics*, 2nd ed., Prentice Hall, Chapter 2 (Basic Concepts in RF Design: Nonlinearity and Noise), 2011.
[2] Cripps, S. C. *RF Power Amplifiers for Wireless Communications*, 2nd ed., Artech House, 2006.
[3] ETSI. *EN 300 328 V2.2.2: Wideband Transmission Systems; Data Transmission Equipment Operating in the 2.4 GHz Band*, 2019.
[4] Friis, H. T. "Noise Figures of Radio Receivers." *Proceedings of the IRE*, 32(7), 419–422, 1944.
[5] Skyworks Solutions, Inc. *SKY66112-11: 2.4 GHz Bluetooth Low Energy / 802.15.4 / Thread / Zigbee Front-End Module Datasheet*, Document 203225J, 2021.
[6] Texas Instruments. *CC2592 2.4-GHz Range Extender Datasheet*, Document SWRS159A, 2015.
[7] Federal Communications Commission (FCC). *47 CFR § 15.247: Operation within the Bands 902–928 MHz, 2400–2483.5 MHz, and 5725–5850 MHz*.
