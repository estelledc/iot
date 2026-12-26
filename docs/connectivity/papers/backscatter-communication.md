---
schema_version: '1.0'
id: backscatter-communication
title: 反向散射通信：迈向零功耗物联网
layer: 2
content_type: survey
difficulty: advanced
reading_time: 22
prerequisites:
  - backscatter-communication-ambient-iot
  - link-budget-calculation-lpwan
tags:
  - 反向散射
  - 零功耗
  - RFID
  - WiFi Backscatter
  - Ambient IoT
  - 能量收集
  - 超低功耗
---
# 反向散射通信：迈向零功耗物联网

在主动式低功耗无线收发机（BLE、Zigbee、LoRa）中，超过 $85\%$ 的瞬时功耗并未花在基带数字逻辑上，而是被两块模拟射频电路吞噬：合成高频载波的锁相环压控振荡器（PLL/VCO，消耗数毫瓦）与驱动天线的射频功率放大器（PA，消耗 $15\sim 150\text{ mW}$）。这一定律决定了任何自带载波源的主动射频芯片都难以靠环境微弱能量（微瓦级室内光或环境射频）连续自持运行。

反向散射通信（Backscatter Communication）从物理架构上彻底砍掉了标签侧的振荡器与功放：由外部激励源（读写器、Wi-Fi 接入点或蜂窝基站）提供入射电磁波，无源或半无源标签仅使用微瓦级 CMOS 射频开关在离散负载阻抗之间切换，通过改变天线端口的复反射系数将基带比特调制到散射回波上，使射频发射侧功耗从数十毫瓦降至 $1\sim 20\,\mu\text{W}$ [1, 3, 6]。

---

## 1. 负载阻抗调制物理模型与信号流

反向散射标签的天线同时承担**电磁波捕获整流供能**与**可变雷达散射截面调制**两项职责，其射频前端信号流如下：

```text
 外部入射载波 s_inc(t) = A_c·exp(j2π f_c t)
         │
         ▼
   [标签天线 Za = Ra + jXa] ──► 结构散射场 E_struct (与负载无关的固定背景散射)
         │
         ├──► 多级倍压整流器 (Rectenna) ──► 储能电容 C_store ──► 超低功耗基带/传感器 (1~10 μW)
         │                                                            │
         ▼                                                            │ 基带编码流 b(t) / 副载波 f_s
   [CMOS 射频阻抗开关阵列] ◄───────────────────────────────────────────┘
    切换离散负载 Z_L^(i) ∈ {Z_L^(0), Z_L^(1), ..., Z_L^(M-1)}
         │
         ▼
   天线模反射波 s_refl(t) ∝ Γ_i · s_inc(t) ═══► 接收机 (须从强直达波 DLI 中剥离微弱边带)
```

### 1.1 Kurokawa 功率波复反射系数方程

设标签天线的输入复阻抗为 $Z_a = R_a + j X_a$（其中 $R_a$ 为辐射电阻与欧姆损耗电阻之和，$X_a$ 为天线电抗），其共轭匹配阻抗为 $Z_a^* = R_a - j X_a$。当基带控制射频开关将端口负载切换至第 $i$ 个复阻抗状态 $Z_L^{(i)} = R_L^{(i)} + j X_L^{(i)}$ 时，天线端口的功率波复反射系数 $\Gamma_i$ 为 [5, 6]：

$$\Gamma_i = \frac{Z_L^{(i)} - Z_a^*}{Z_L^{(i)} + Z_a}, \qquad |\Gamma_i| \le 1$$

远场接收机观测到的总散射电场由与负载无关的天线结构模项 $A_s$（典型偶极子 $A_s \approx 1$）与受 $\Gamma_i$ 线性调制的天线模项叠加而成。当标签在两个阻抗状态 $Z_L^{(0)}$ 与 $Z_L^{(1)}$ 之间以等概率切换传输二进制序列时：
1. **芯片吸收用于整流供能的平均功率比例 $\eta_{\text{harv}}$** 取决于未被反射回去的功率分数：

    $$\eta_{\text{harv}} = \frac{1}{2}\left(1 - |\Gamma_0|^2\right) + \frac{1}{2}\left(1 - |\Gamma_1|^2\right) = 1 - \frac{|\Gamma_0|^2 + |\Gamma_1|^2}{2}$$

2. **承载有效比特信息的差模调制散射效率 $\eta_{\text{mod}}$**（剔除仅作为未调制载波背景的直流中心点 $\bar{\Gamma} = \frac{\Gamma_0 + \Gamma_1}{2}$ 后，边带交流分量与入射最大可用功率的比值）为 [5]：

    $$\eta_{\text{mod}} = \frac{1}{4}\big|\Gamma_0 - \Gamma_1\big|^2, \qquad L_{\text{mod}}(\text{dB}) = -10 \log_{10}(\eta_{\text{mod}})$$

上述两式构成了无源标签最核心的**供能—通信折中约束**：$|\Gamma_0 - \Gamma_1|$ 越大，反射信号在星座平面上的欧氏距离越远、调制损耗 $L_{\text{mod}}$ 越小，但 $|\Gamma_i|^2$ 随之增大，整流器吸取的直流电能就越少。

### 1.2 手算算例：OOK 吸能优先态 vs BPSK 反射优先态的调制损耗对决

设一枚 $915\text{ MHz}$ 无源传感标签的折叠偶极子天线设计为感性阻抗 $Z_a = 50 - j100\,\Omega$（以便直接与容性整流芯片共轭匹配，共轭点 $Z_a^* = 50 + j100\,\Omega$）：

- **方案 1（OOK 吸能/短路调制：兼顾无电池持续供能）**
    - 状态 `0`（匹配吸能态）：开关断开，天线直连共轭匹配整流器 $Z_L^{(0)} = 50 + j100\,\Omega$：

        $$\Gamma_0 = \frac{(50 + j100) - (50 + j100)}{(50 + j100) + (50 - j100)} = 0$$

    - 状态 `1`（短路全反射态）：NMOS 开关导通将端口短路 $Z_L^{(1)} = 0\,\Omega$：

        $$\Gamma_1 = \frac{0 - (50 + j100)}{0 + (50 - j100)} = \frac{-(50 + j100)^2}{50^2 + 100^2} = \frac{7500 - j10000}{12500} = 0.6 - j0.8 \quad (|\Gamma_1| = 1.0)$$

    - **能量与调制账本**：
    - 平均整流吸能比例：$\eta_{\text{harv},1} = 1 - \frac{0^2 + 1.0^2}{2} = \mathbf{50\%}$（供能仅损失 $3.01\text{ dB}$）；
    - 差模散射调制效率：$\eta_{\text{mod},1} = \frac{1}{4}|0 - (0.6 - j0.8)|^2 = \frac{1}{4}(1.0) = \mathbf{0.25}$，对应调制插入损耗 $L_{\text{mod},1} = -10\log_{10}(0.25) = \mathbf{6.02\text{ dB}}$。

- **方案 2（理想反相 BPSK 调制：追求最远回传距离）**
    - 在短路态 $Z_L^{(1)} = 0\,\Omega$（$\Gamma_1 = 0.6 - j0.8$）与纯电抗开路共轭态（使 $\Gamma_0 = -\Gamma_1 = -0.6 + j0.8$，$|\Gamma_0| = 1.0$）之间切换：
    - 差模散射调制效率：$\eta_{\text{mod},2} = \frac{1}{4}|(-0.6+j0.8) - (0.6-j0.8)|^2 = \frac{1}{4}(4.0) = \mathbf{1.00}$，调制损耗降至 **$0\text{ dB}$**（比 OOK 方案白赚 $+6.02\text{ dB}$ 反向链路预算 [5]）；
    - **致命代价**：两态模值均为 $1$，整流吸能比例 $\eta_{\text{harv},2} = 1 - \frac{1 + 1}{2} = \mathbf{0\%}$！标签在发包期间完全断绝能量输入，若片上储能电容不足以撑过整帧时长，MCU 会在半帧处欠压复位。因此纯无源标签普遍采用方案 1（或调节占空比），仅在带储能电容的半无源标签上启用方案 2 或 4-QAM 阻抗网络 [5]。

---

## 2. 三类系统拓扑与副载波频移抗自干扰机制

反向散射系统的读取距离上限直接取决于**载波源、标签与接收机的空间几何关系**以及**直达波自干扰（Direct-Link Interference, DLI）** 的抑制能力（链路预算基线参见 [LPWAN 链路预算计算](link-budget-calculation-lpwan.md)）：

| 架构拓扑 | 激励源与接收机关系 | 直达波自干扰（DLI）强度 | 典型覆盖量级 | 代表系统与标准 |
| :--- | :--- | :--- | :--- | :--- |
| **单基地（Monostatic）** | 同一读写器自发连续波并自收反射波 | 极强（读写器 $+30\text{ dBm}$ TX 经环行器泄漏约 $-5\sim -15\text{ dBm}$） | $3\sim 12\text{ m}$ | UHF RFID（ISO/IEC 18000-63 / EPC Gen2） |
| **双基地（Bistatic）** | 独立低成本单音激励器（Carrier Emitter）与远端接收机分离 | 中低（可拉大空间距离并配合副载波大频移滤除） | $20\sim 300+\text{ m}$ | Passive Wi-Fi [3]、LoRea / LoRa Backscatter [7] |
| **环境式（Ambient）** | 无专用激励器，直接借用空中既有 TV、Wi-Fi、BLE 或蜂窝下行波形 | 极难消除（直达波本身是未知宽带随机调制信号，比反射波高 $50\sim 80\text{ dB}$） | $0.5\sim 5\text{ m}$（无放大） | SIGCOMM'13 Ambient Backscatter [1]、Wi-Fi Backscatter [2]、3GPP Ambient IoT [8] |

### 2.1 副载波频移（Frequency-Shifted Backscatter）解耦直达波

在双基地与商用 Wi-Fi/BLE 兼容反向散射（如 Passive Wi-Fi [3]、Interscatter [4]）中，若标签直接在原载频 $f_c$ 上开关调制，微弱的 $-90\text{ dBm}$ 反射信号会被同信道 $-25\text{ dBm}$ 的激励源直达波彻底掩盖。工程破局手段是用频率为 $f_s$（如 $20\text{ MHz}$）的超低功耗数字环形振荡器产生方波驱动射频开关，将反射信号整体搬移到相邻洁净信道 $f_c + f_s$：

设入射单音载波为 $\cos(2\pi f_c t)$，开关在 $\pm 1$ 之间以方波 $\text{sgn}[\cos(2\pi f_s t)]$ 翻转并叠加基带相位调制 $\theta(t)$。由方波傅里叶级数展开：

$$s_{\text{refl}}(t) \propto \cos(2\pi f_c t) \cdot \frac{4}{\pi}\cos\big(2\pi f_s t + \theta(t)\big) = \frac{2}{\pi}\cos\big(2\pi(f_c + f_s)t + \theta(t)\big) + \frac{2}{\pi}\cos\big(2\pi(f_c - f_s)t - \theta(t)\big)$$

- **频移收益**：标准手机或 Wi-Fi 网卡只需调谐到目标信道 $f_c + f_s$，利用自身成熟的中频声表/数字信道滤波器即可将原信道 $f_c$ 上的强直达波抑制 $50\text{ dB}$ 以上；
- **方波混频代价**：能量分摊到上下两个边带及三次/五次奇次谐波，单边带幅度系数为 $2/\pi$，引入额外的混频转换损耗 $-20\log_{10}(2/\pi) = \mathbf{3.92\text{ dB}}$（若采用双开关正交 I/Q 阻抗网络实现单边带反射，可消除镜像边带污染并挽回 $3\text{ dB}$ 功率 [4]）。
- **跨协议波形合成**：Interscatter [4] 让手机蓝牙芯片在 $f_c = 2402\text{ MHz}$（BLE 广播信道）发射未调制单音连续波，标签用 $f_s = 20\text{ MHz}$ 副载波频移并整形出 802.11b DSSS 码片，在 $2422\text{ MHz}$（Wi-Fi Ch 3）由标准 Wi-Fi 网卡直接解调，标签射频功耗仅 **$28\,\mu\text{W}$**；PLoRa [7] 则将空中环境 LoRa 下行 Chirp 包在标签侧乘上不同循环频偏的 Chirp 副载波，搬移至空闲 LoRa 信道由现成网关在数百米外解码。

---

## 3. 失效边界与工程代价

1. **双程乘性路径损耗（$d_1^{-2} d_2^{-2}$）锁死对称距离**：当激励源与接收机都不贴近标签（例如单基地 $d_1 = d_2 = d$）时，接收功率按 $d^{-4}$ 衰减——距离每拉远 $10$ 倍，回波功率暴跌 **$40\text{ dB}$**（有源通信仅跌 $20\text{ dB}$）。所有宣称达到“百米至公里级”的无源反向散射实验（如 Passive Wi-Fi、PLoRa），无一例外都依赖**非对称双基地部署**（必须把激励源摆在距标签 $0.5\sim 3\text{ m}$ 范围内以喂饱前向链路，才能让标签到网关的 $d_2$ 拉远至百米级）[3, 7]（蜂窝场景覆盖半径定量核算详见 [反向散射通信在环境IoT中的应用](backscatter-communication-ambient-iot.md)）。
2. **方波高次谐波与片上时钟频偏破坏频谱合规**：无电池标签省去了毫瓦级石英晶体振荡器，改用微瓦级 CMOS 环形振荡器产生数十 MHz 频移副载波，其中心频率随温度与供电电压纹波漂移高达 $\pm 3000\sim \pm 10000\text{ ppm}$（在 $20\text{ MHz}$ 副载波上偏离达 $60\sim 200\text{ kHz}$），不仅超出 OFDM 接收机载波频偏捕获窗口，其方波的 $3 f_s, 5 f_s$ 奇次谐波还会跌入其他相邻免授权信道引发邻道干扰。
3. **突发环境载波导致吞吐率随机饿死**：在纯环境反向散射（借用办公区 Wi-Fi 数据帧）下，标签只有在环境 AP 恰好发包的微秒窗口内才能“搭便车”反射数据。深夜网络空闲无流量时，标签即使检测到火灾温度越限也发不出半个比特；工程商用系统（如电子货架标签与医疗冷链贴纸）普遍需要网关按固定周期补发专用激励信标。
4. **微瓦算力天花板下的明文裸奔风险**：完整跑一次椭圆曲线签名（ECDSA）或重型 TLS 握手所需的数毫焦能量，足以耗干无源标签数分钟收集的全部电荷。传统 EPC Gen2 标签因此长期明文广播 ID，易遭受百米外高增益定向天线窃听与重放伪造；新一代环境 IoT 标签必须硬件硬化超轻量级流密码/认证原语（如耗能亚微焦级的 ASCON 或 PRESENT-80）。

---

## 参考文献

1. V. Liu, A. Parks, V. Talla, S. Gollakota, D. Wetherall, and J. R. Smith, "Ambient Backscatter: Wireless Communication Out of Thin Air," in *Proc. ACM SIGCOMM*, Hong Kong, China, Aug. 2013, pp. 39–50.
2. B. Kellogg, A. Parks, S. Gollakota, J. R. Smith, and D. Wetherall, "Wi-Fi Backscatter: Internet Connectivity for RF-Powered Devices," in *Proc. ACM SIGCOMM*, Chicago, IL, USA, Aug. 2014, pp. 607–618.
3. B. Kellogg, V. Talla, S. Gollakota, and J. R. Smith, "Passive Wi-Fi: Bringing Low Power to Wi-Fi Transmissions," in *Proc. USENIX NSDI*, Santa Clara, CA, USA, Mar. 2016, pp. 151–164.
4. V. Iyer, V. Talla, B. Kellogg, S. Gollakota, and J. R. Smith, "Inter-Technology Backscatter: Towards Internet Connectivity for Implanted Devices," in *Proc. ACM SIGCOMM*, Florianópolis, Brazil, Aug. 2016, pp. 356–369.
5. S. J. Thomas, E. Wheeler, J. Teizer, and M. S. Reynolds, "Quadrature Amplitude Modulated Backscatter in Passive and Semipassive UHF RFID Systems," *IEEE Transactions on Microwave Theory and Techniques*, vol. 60, no. 4, pp. 1175–1182, Apr. 2012.
6. C. Boyer and S. Roy, "Backscatter Communication and RFID: Coding, Energy, and MIMO Analysis," *IEEE Transactions on Communications*, vol. 62, no. 3, pp. 770–785, Mar. 2014.
7. Y. Peng, L. Shangguan, Y. Hu, Y. Qian, X. Lin, X. Chen, D. Fang, and K. Jamieson, "PLoRa: A Passive Long-Range Data Network from Ambient LoRa Transmissions," in *Proc. ACM SIGCOMM*, Budapest, Hungary, Aug. 2018, pp. 147–160.
8. 3GPP TR 38.848, *Study on Ambient IoT (Internet of Things) in RAN*, Release 18, v18.0.0, Sept. 2023.
