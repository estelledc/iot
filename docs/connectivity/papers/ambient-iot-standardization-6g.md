---
schema_version: '1.0'
id: ambient-iot-standardization-6g
title: Ambient IoT 迈向 6G：标准化、潜力与挑战
layer: 2
content_type: paper_reading
difficulty: frontier
reading_time: 18
prerequisites:
  - backscatter-communication-ambient-iot
  - ambient-iot-zero-energy
tags:
  - Ambient IoT
  - 6G
  - 3GPP
  - 反向散射
  - 标准化
  - 无线接入
target_paper:
  title: "Ambient IoT towards 6G: Standardization, Potentials, and Challenges"
  authors:
    - Kan Zheng
    - Rongtao Xu
    - Jie Mei
    - Haojun Yang
    - Lei Lei
    - Xianbin Wang
  year: 2024
  doi: 10.48550/arXiv.2412.12519
  url: https://arxiv.org/abs/2412.12519
---
# Ambient IoT 迈向 6G：标准化、潜力与挑战

## 1. 核心痛点：蜂窝低功耗广域网与传统 RFID 之间的能力断层

在仓储物流盘点、冷链逐件温控、大型厂房资产追踪与室内环境监测等场景中，行业需要部署百亿级极低成本、免维护的无线节点。现有两类主流无线技术在物理约束上存在明显断层：

1. **蜂窝物联网（NB-IoT / eMTC / RedCap）功耗与成本过高**：即便经过裁剪，NB-IoT 终端仍包含锁相环（PLL）本振、功率放大器（PA）和石英晶振，发射峰值功耗达 $100\ \text{mW} \sim 500\ \text{mW}$，单片模组成本在数美元量级，且必须配备纽扣或柱状电池，无法贴附于单件快递包裹或一次性医用耗材上。
2. **传统无源 UHF RFID（ISO/IEC 18000-63 / EPC Gen2）缺乏广域组网与干扰管理能力**：无源 RFID 标签成本可压至数美分，依靠读写器连续波（CW）整流与反向散射工作，但其有效读距通常仅 $3\ \text{m} \sim 10\ \text{m}$，高度依赖人工手持机或门禁式专用读写器近距扫读，没有蜂窝基站的统一频谱调度、多小区干扰协调与连续移动性管理能力。

Kan Zheng 等人在论文 *Ambient IoT towards 6G: Standardization, Potentials, and Challenges*（arXiv:2412.12519，2024）中系统梳理了 3GPP Release 19（以 TR 22.840 需求研究和 TR 38.848 无线接入网研究为基线）向 6G 演进的 **Ambient IoT（环境物联网，简称 A-IoT）** 标准框架，拆解了无源/半无源反向散射接入蜂窝网的物理瓶颈，并基于 $925\ \text{MHz}$ USRP X310 原型系统给出了外场实测验证。

---

## 2. 3GPP A-IoT 设备分级与四种蜂窝接入拓扑

论文围绕 3GPP TR 38.848 标准基线，从**终端功耗/硬件能力分级**与**无线接入网（RAN）拓扑结构**两个维度界定了 A-IoT 的工程边界。

### 2.1 三类终端硬件分级（Device 1 / 2a / 2b）

3GPP 按“是否具备储能单元”与“是否具备独立有源载波生成能力”将 A-IoT 终端划分为三档：

| 设备类别 | 储能能力 | 上行信号生成机制 | 典型峰值功耗预算 | 接收与时钟架构 | 覆盖与成本定位 |
| --- | --- | --- | --- | --- | --- |
| **Device 1** | 无储能（或仅纳法级滤波电容） | 纯无源反向散射（无放大） | $\le 1\ \mu\text{W} \sim 10\ \mu\text{W}$ | 无本振包络检波 + 自由运行 RC 振荡器 | 成本最低（美分级），读距最短（数米至十余米） |
| **Device 2a** | 具备储能电容/微能量采集单元（太阳能/射频/温差） | 反向散射（可带反射放大器，仍依赖外部激励载波 CW） | 数十至数百 $\mu\text{W}$ | 低功耗包络/超再生检波 + 校准 RC/MEMS 时钟 | 利用储能跨时段供电，补偿反向散射损耗，读距扩展至数十米 |
| **Device 2b** | 具备储能单元与环境能量采集电路 | 主动生成超低功耗射频载波（OOK/FSK 有源发射，不依赖外部 CW） | 数百 $\mu\text{W} \sim 1\ \text{mW}$ | 极简锁频环/环形振荡器发射机 + 低中频/包络接收 | 免去外部连续波激励链路，广域覆盖可达百米级 |

### 2.2 四种标准接入拓扑（Topology 1–4）

由于无源反向散射存在严峻的“激励下行 + 散射上行”双程衰减，若强求所有无电池标签直接与数百米外的宏基站通信，链路预算会直接崩盘。3GPP 定义了四种网络拓扑：

```text
[Topology 1: 基站直连]
  gNB / BS <==================== Ua 空口直连 ====================> A-IoT Device
  (同一基站收发或宏站内收发分离；受双程路径损耗与单站自干扰双重制约)

[Topology 2: 中间节点转发]
  gNB / BS <==== Uu 空口 ====> Intermediate Node (Relay/IAB/UE) <====> A-IoT Device
  (中间节点近距提供 CW 激励并收集反向散射信号，把双程短距链路限制在数米至十余米内)

[Topology 3: 辅助节点协作双站]
  gNB / BS -------------------- 下行控制/数据 -------------------> A-IoT Device
     ^                                                                 |
     +--------- Assisting Node <------ 上行反向散射 (或反向分工) --------+
  (收发空间分离构成双站 Bistatic 反向散射，规避同频单站强连续波自干扰)

[Topology 4: 终端侧直连盘点]
   Core Network <==== Uu ====> Smartphone / Industrial UE <==========> A-IoT Device
  (利用手机或工业手持终端充当移动读写器，适合室内资产盘点与个人物品寻物)
```

---

## 3. 核心物理机理、自干扰约束与双程链路预算算例

### 3.1 负载阻抗调制与反射系数差

Device 1 与 Device 2a 没有有源上变频链路，其上行发射本质是**电磁散射截面调制**。设标签天线复阻抗为 $Z_a = R_a + j X_a$，芯片内部通过 CMOS 射频开关在两个负载阻抗 $Z_0, Z_1$ 之间切换，则状态 $i \in \{0, 1\}$ 下的功率波复反射系数为：

$$\Gamma_i = \frac{Z_i - Z_a^*}{Z_i + Z_a}$$

其中 $Z_a^* = R_a - j X_a$ 为天线共轭匹配阻抗。入射连续波功率为 $P_{\text{in}}$ 时，标签中用于信息承载的**调制散射功率**取决于两个状态反射系数在复平面上的欧氏距离平方（而非单状态反射率模值）：

$$P_{\text{back, mod}} = P_{\text{in}} \cdot \eta_{\text{mod}}, \qquad \eta_{\text{mod}} = \frac{1}{4}\lvert \Gamma_1 - \Gamma_0 \rvert^2$$

* **OOK（开关键控）**：取 $Z_0 = Z_a^*$（共轭匹配全吸收供能，$\Gamma_0 = 0$），$Z_1 = 0$（短路全反射，$\Gamma_1 = -1$）。此时 $\eta_{\text{mod}} = \frac{1}{4}\lvert -1 - 0 \rvert^2 = 0.25$（即理论固有调制损耗为 $-6.02\ \text{dB}$，另有部分能量被天线结构模式散射或吸收用于芯片整流）。
* **BPSK（二相相移键控）**：取理想短路与开路反相状态 $\Gamma_1 = +1,\ \Gamma_0 = -1$，则 $\eta_{\text{mod}} = \frac{1}{4}\lvert 1 - (-1) \rvert^2 = 1$（$0\ \text{dB}$ 调制效率，相比 OOK 高出 $6\ \text{dB}$ 散射能量，但完全反射期间芯片无法同步采集射频能量，需配合占空比供能或储能电容）。

### 3.2 单站双程路径损耗与自干扰方程

在单站（Monostatic）反向散射配置（如 Topology 1 或单天线读写器）中，读写器通过环形器（Circulator）或定向耦合器共用一副天线同时发射连续波 $P_{\text{tx}}$ 并接收距离 $d$ 处标签的散射回波。自由空间单程路径损耗为 $\text{FSPL}(d) = 20\log_{10}\!\left(\frac{4\pi d}{\lambda}\right)$，接收机端口获得的调制回波功率（单位 $\text{dBm}$）为：

$$P_{\text{rx}}(d) = P_{\text{tx}} + G_{\text{bs}} + G_{\text{tag}} - \text{FSPL}(d) + 10\log_{10}(\eta_{\text{mod}}) + G_{\text{tag}} + G_{\text{bs}} - \text{FSPL}(d) - L_{\text{ins}}$$

整理可见，回波功率随距离的四次方（$d^{-4}$，即双倍 $\text{FSPL}$）衰减！与此同时，发射端强连续波经环形器有限隔离度 $I_{\text{circ}}$ 及天线端口电压驻波比（VSWR）失配直接泄漏到接收链路，形成强自干扰功率：

$$P_{\text{SI}} = P_{\text{tx}} - \min\bigl(I_{\text{circ}},\ \text{RL}_{\text{ant}}\bigr)$$

其中 $\text{RL}_{\text{ant}} = -20\log_{10}\lvert \Gamma_{\text{ant}} \rvert$ 为基站天线端口回波损耗。

### 3.3 不跳步手算算例：复核论文 $925\ \text{MHz}$ 原型链路与 ADC 动态范围瓶颈

直接代入论文第 V 节原型系统的真实硬件参数逐项手算：

* **给定实验参数**：载波频率 $f = 925\ \text{MHz}$（波长 $\lambda = \frac{3 \times 10^8}{9.25 \times 10^8} \approx 0.3243\ \text{m}$）；基站（USRP X310）发射功率 $P_{\text{tx}} = 20\ \text{dBm}$；基站极化平板天线增益 $G_{\text{bs}} = 5\ \text{dBi}$；标签天线增益 $G_{\text{tag}} = 2\ \text{dBi}$；微波环形器（型号 QUEST Microwave SL8996C01）插入损耗 $L_{\text{ins}} = 0.4\ \text{dB}$，端口隔离度 $I_{\text{circ}} = 20\ \text{dB}$；信号带宽 $B = 1\ \text{MHz}$；实际开关与阻抗失配下的 OOK 调制损耗取 $10\log_{10}(\eta_{\text{mod}}) = -7.0\ \text{dB}$，接收机噪声系数 $\text{NF} = 6\ \text{dB}$。

1. **计算 $d_1 = 6\ \text{m}$ 与 $d_2 = 18\ \text{m}$ 处的双程路径损耗**：
    - 在 $d_1 = 6\ \text{m}$ 处，单程损耗：

        $$\text{FSPL}(6\ \text{m}) = 20\log_{10}\!\left(\frac{4\pi \times 6}{0.3243}\right) = 20\log_{10}(232.49) \approx 47.33\ \text{dB}$$

        双程空间损耗为 $2 \times 47.33 = 94.66\ \text{dB}$。
    - 当距离拉远 $3$ 倍至 $d_2 = 18\ \text{m}$ 时，单程损耗增加 $20\log_{10}(3) = 9.54\ \text{dB}$ 至 $56.87\ \text{dB}$，**双程空间损耗激增 $19.08\ \text{dB}$，达到 $113.74\ \text{dB}$**。

2. **计算基站接收端口的标签回波功率与热噪声底**：
    - $d_1 = 6\ \text{m}$ 时：

        $$P_{\text{rx}}(6\ \text{m}) = 20 + 2 \times (5 + 2) - 94.66 - 7.0 - 0.4 = 20 + 14 - 102.06 = -68.06\ \text{dBm}$$

    - $d_2 = 18\ \text{m}$ 时：

        $$P_{\text{rx}}(18\ \text{m}) = -68.06 - 19.08 = -87.14\ \text{dBm}$$

    - $1\ \text{MHz}$ 带宽下的接收机热噪声底为：

        $$N_{\text{floor}} = -174 + 10\log_{10}(10^6) + 6 = -108.0\ \text{dBm}$$

        若无自干扰，理想热噪声信噪比在 $18\ \text{m}$ 处仍可达 $-87.14 - (-108.0) = 20.86\ \text{dB}$。

3. **揭示真实瓶颈——强连续波自干扰（SI）淹没动态范围**：
    - $20\ \text{dBm}$ 发射信号经隔离度 $20\ \text{dB}$ 的环形器直接串入接收端口，产生泄漏功率 $P_{\text{SI}} = 20 - 20 = 0\ \text{dBm}$！
    - 在 $18\ \text{m}$ 处，自干扰比标签有效信号强 $\Delta P = 0 - (-87.14) = 87.14\ \text{dB}$。
    - 一颗有效位数 $\text{ENOB} = 12\ \text{bit}$ 的高速 ADC，其满量程量化信噪比动态范围仅为 $\text{DR} = 6.02 \times 12 + 1.76 = 74.0\ \text{dB} < 87.14\ \text{dB}$。若不在模拟前端压低 LNA 增益或做载波对消，接收机前端直接饱和削波；若衰减输入以防饱和，$-87.14\ \text{dBm}$ 的标签微弱信号又会掉进 ADC 量化噪声与本振相位噪声裙边（Phase Noise Skirt）之下。这正是单站反向散射实测在 $18\ \text{m}$ 附近 BER 急剧恶化的物理根源。

---

## 4. 论文原型系统与外场实验结果核对

不同于纯概念综述，论文第 V 节搭建了完整的软硬件原型并给出实测数据对比：

| 原型模块 / 测试项 | 具体工程配置与核对结果 |
| --- | --- |
| **基站 / 读写器平台** | 通用主机运行 UHD 驱动 + Ettus **USRP X310** SDR，外接 $5\ \text{dBi}$ 极化平板天线；收发共用天线通过 QUEST Microwave SL8996C01 环形器隔离（隔离度 $\approx 20\ \text{dB}$，插损 $0.4\ \text{dB}$） |
| **A-IoT 标签硬件** | $30\ \text{mm} \times 40\ \text{mm}$ 四层紧凑型 PCB，搭载超低功耗 ARM 微控制器驱动射频阻抗切换开关，外接 $2\ \text{dBi}$ 天线 |
| **空口工作参数** | 载波中心频率 $925\ \text{MHz}$，系统带宽 $1\ \text{MHz}$，基站发射功率 $20\ \text{dBm}$；测试调制包含 OOK 与 BPSK，速率档位涵盖 $256\ \text{kbps}$、$512\ \text{kbps}$、$1\ \text{Mbps}$ |
| **OOK vs BPSK 误码率交叉现象** | 在中高等信噪比区间，BPSK 凭借恒包络反相星座距离优势，BER 显著低于 OOK；但在**极低信噪比（如 $\text{SNR} \approx -5\ \text{dB}$）**条件下，相干解调载波相位跟踪失锁引发严重相位模糊，**非相干包络检测的 OOK 反而表现出比 BPSK 更低的 BER** |
| **距离与速率自适应折中** | 通信距离从 $6\ \text{m}$ 拉远至 $18\ \text{m}$ 时，固定高速率下 BER 呈指数攀升；将传输速率从 $1\ \text{Mbps}$ 依次下调至 $512\ \text{kbps}$ 和 $256\ \text{kbps}$，通过扩大单比特符号积分时长获取 $3\ \text{dB} \sim 6\ \text{dB}$ 处理增益，可在远端恢复可用误码率 |

---

## 5. 失效边界与迈向 6G 的硬工程挑战

1. **射频取能死区往往早于反向散射解调极限（下行供能受限）**：
    CMOS 肖特基/多级电荷泵射频整流电路存在非线性二极管开启电压阈值，冷启动输入射频功率门槛通常在 $-20\ \text{dBm} \sim -14\ \text{dBm}$（对应 $10\ \mu\text{W} \sim 40\ \mu\text{W}$）。在 $P_{\text{tx}} = 20\ \text{dBm}$、$G_{\text{bs}} = 5\ \text{dBi}$、$G_{\text{tag}} = 2\ \text{dBi}$ 下，到达标签的功率在 $6\ \text{m}$ 处已跌至 $20 + 5 + 2 - 47.33 = -20.33\ \text{dBm}$！这意味着纯无源 Device 1 在 $6\ \text{m}$ 以外根本无法靠该基站射频波冷启动，必须提高等效全向辐射功率（EIRP，如法规允许的 $33\ \text{dBm} \sim 36\ \text{dBm}$）、部署近距激励源（Topology 2/3）或采用带储能电容/光伏微取能的 Device 2a。
2. **强连续波自干扰与本振相位噪声**：
    单站环形器 $20\ \text{dB}$ 隔离度远远不够，天线周围金属货架反射回来的多径杂波还会持续漂移。工程落地必须叠加：(a) 标签侧**子载波频移调制**（例如用几百 $\text{kHz}$ 方波副载波把散射信号搬离直流 CW 泄漏与 $1/f$ 闪烁噪声区）；(b) 模拟可调衰减/移相自干扰对消回路（额外压制 $30\ \text{dB} \sim 40\ \text{dB}$）；或 (c) 走 Topology 3 收发异址双站架构。
3. **无晶振高时钟漂移与海量随机接入碰撞**：
    为省去晶振成本与启动功耗，Device 1 采用自由运行 RC 振荡器，频率偏差高达 $\pm 10{,}000\ \text{ppm} \sim \pm 100{,}000\ \text{ppm}$（即 $1\% \sim 10\%$），无法直接对齐窄带蜂窝子载波与精密时隙。当上千个标签在同一盘点周期响应时，传统帧时隙 ALOHA（FSA，理论最大信道利用率仅 $1/e \approx 36.8\%$）会发生剧烈碰撞，且标签微瓦级算力无法运行标准 5G AKA 鉴权或重型非对称加密，轻量级物理层/对称流密码安全协议仍是待突破瓶颈。

---

## 参考文献

1. Kan Zheng, Rongtao Xu, Jie Mei, Haojun Yang, Lei Lei, and Xianbin Wang, "Ambient IoT towards 6G: Standardization, Potentials, and Challenges," *arXiv preprint arXiv:2412.12519*, Dec. 2024.
2. 3GPP TR 38.848, "Study on Ambient IoT (Internet of Things) in RAN," V18.0.0, 3rd Generation Partnership Project, Sept. 2023.
3. 3GPP TR 22.840, "Study on Ambient Power-Enabled Internet of Things," V19.1.0, 3rd Generation Partnership Project, Sept. 2023.
4. Vincent Liu, Aaron Parks, Vamsi Talla, Shyamnath Gollakota, David Wetherall, and Joshua R. Smith, "Ambient Backscatter: Wireless Communication Out of Thin Air," in *Proc. ACM SIGCOMM*, Aug. 2013, pp. 39–50.
