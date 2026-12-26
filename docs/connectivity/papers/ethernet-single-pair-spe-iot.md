---
schema_version: '1.0'
id: ethernet-single-pair-spe-iot
title: 单对以太网 SPE 在 IoT 边缘连接中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - hart-protocol-4-20ma-digital
  - ethernet-industrial-iot-tsn
tags:
  - SPE
  - 10BASE-T1L
  - PoDL
  - Ethernet-APL
  - 单对以太网
  - 过程自动化
  - 现场连接
---
# 单对以太网 SPE 在 IoT 边缘连接中的应用

在化工炼化厂、大型水务管网与楼宇暖通自控的“最后 $1000\,\text{m}$”现场层，工业网络长期处于一道尴尬的物理断层中：
- **标准四对以太网（100BASE-TX / 1000BASE-T + PoE）**虽具备原生 IP 寻址与高带宽，但双绞线距离死锁在 **$100\,\text{m}$** 上限，4 对 8 芯线缆粗重、RJ45 连接器不耐振动腐蚀，且标准 PoE（$48\,\text{V}$、数十瓦）因电火花能量远超氢气/甲烷最小点燃能量，**严禁直接进入 Zone 0 / Zone 1 本质安全防爆危险区**；
- **传统两线制 `4–20 mA` / [HART](hart-protocol-4-20ma-digital.md) / PROFIBUS PA** 虽能靠一对双绞线拉满 $1000\,\text{m}$ 以上并满足防爆本安（`Ex ia`）同缆供电，但数字速率仅有 **$1.2\,\text{kbps}\text{--}31.25\,\text{kbps}$**，且现场仪表可用功率被卡在 $< 45\,\text{mW}$，迫使工厂堆砌大量协议转换网关，把宝贵的频谱诊断与多参数数据截留在控制柜外。

**单对以太网（Single Pair Ethernet, SPE）**——特别是 **IEEE 802.3cg-2019（`10BASE-T1L` / `10BASE-T1S`）** [1] 结合 **数据线供电（PoDL，IEEE 802.3bu / 802.3cg Clause 104）** [2] 与过程工业防爆扩展 **Ethernet-APL（IEC TS 63444 / 2-WISE IEC TS 60079-47）** [3][4]——用**一对平衡双绞线**同时实现 $10\,\text{Mbps}$ 原生全双工 IP 通信、最远 **$1000\,\text{m}$** 传输与本安/非本安同缆直流供电，彻底打通了从云端/控制器直达防爆现场仪表的端到端以太网底座。

---

## 1 物理层信号链路、PoDL 耦合网络与 PLCA 多点机制

### 1.1 `10BASE-T1L` 全双工回波抵消与 PoDL 同缆供电电路拓扑

`10BASE-T1L`（IEEE 802.3cg Clause 146）在一对特征阻抗 $100\,\Omega$ 的屏蔽或非屏蔽双绞线上实现 **$10\,\text{Mbps}$ 全双工**传输 [1]：
- **4B3T + PAM-3 三电平调制**：发送端先经自同步扰码器打散长连 0/1，再用 **`4B3T` 块编码**将每 $4\,\text{bits}$ 数据映射为 $3$ 个三进制符号（`+1`, `0`, `-1`），以 **符号率 $f_s = 7.5\,\text{MBaud}$** 驱动 **PAM-3** 脉冲幅度调制（$7.5\,\text{MBaud} \times \frac{4}{3}\,\text{bits/sym} = 10.0\,\text{Mbps}$）。根据奈奎斯特准则，主瓣信号能量集中在直流以上至 **$3.75\,\text{MHz}$** 的低频窄带内，从而大幅压低千米线缆的高频趋肤效应衰减！
- **双幅度档位**：支持 **$2.4\,\text{V}_{\text{pp}}$**（长距高抗扰模式，适用 $1000\,\text{m}$ `18 AWG` 干线）与 **$1.0\,\text{V}_{\text{pp}}$**（低幅值模式，专用于防爆本安支线与短距低功耗场景）。
- **混合电桥与自适应回波抵消（DSP Echo Canceller）**：由于收发共用同一对铜线，本地 AFE 通过混合电路（Hybrid）与数字自适应 FIR 回波抵消滤波器实时减去自身发射波形，从高达 $+35\,\text{dB}$ 的本地强自干扰下剥离出千米外衰减逾 $25\,\text{dB}$ 的远端微弱信号。

直流供电（PoDL）与高频 PAM-3 信号通过无源 LC 幻象网络（Phantom Coupling）严格解耦，互不干扰：

```text
[ PSE 供电交换机端口 ]                                 100 Ohm 单对双绞线 (最长 1000 m)              [ PD 受电现场传感器 ]
+-------------------------------+                                                                  +------------------------------+
| 10BASE-T1L PHY (PAM-3 7.5MBd) |---[ C_DC ]---+                                      +---[ C_DC ]-| 10BASE-T1L PHY + MAC         |
|  (终端匹配 R_term = 100 Ohm)   |---[ C_DC ]---|---+                              +---|---[ C_DC ]-|  (如 ADI ADIN1110 SPI MACPHY)|
+-------------------------------+              |   |                              |   |            +------------------------------+
                                              [L_1][L_2]  差模耦合电感 (CDI)      [L_1][L_2]
                                               |   |     (高频高阻 >1kOhm @100kHz |   |
+-------------------------------+              |   |      直流低阻 R_dc < 1 Ohm)  |   |            +------------------------------+
| PoDL PSE 控制器 + SCCP 握手   |--------------+   |                              |   +------------| PoDL PD 控制器 + DC/DC 稳压  |
| (24V / 48V DC 或 APL 15V Ex ia)|-----------------+==============================+----------------| (输出 3.3V 给 MCU 与雷达前端)|
+-------------------------------+                  <=== I_dc (+) 去程 / (-) 回程 ===>              +------------------------------+
   注: C_DC 隔直电容阻断直流进入 PHY 变压器; L_1/L_2 扼流电感阻止直流电源低内阻短路掉 100 kHz ~ 20 MHz 的 PAM-3 交流差分信号。
```

### 1.2 `10BASE-T1S` 多点总线与 PLCA（物理层冲突避免）帧时序

针对机柜内、车载区域控制器与楼宇照明等短距多节点降本场景，**`10BASE-T1S`（IEEE 802.3cg Clause 147/148）**允许在同一对最长 $25\,\text{m}$ 的非屏蔽双绞线上直接并联挂接 **至少 8 个（工程扩展可达 16–32 个）节点**，省去交换机端口成本 [1]：
- 物理层采用 `4B5B` 编码 + 差分曼彻斯特编码（`DME`，时钟自恢复，无需长训练回波抵消器，符号率 $12.5\,\text{MBaud}$）。
- 为彻底根除传统半双工以太网 CSMA/CD 随机退避的不确定冲突，Clause 148 引入 **PLCA（Physical Layer Collision Avoidance）**：由主协调节点（`Node ID = 0`）每轮广播一个 $20\text{-bit}$ 的物理层 **`BEACON`** 同步脉冲，随后 `Node 0, 1, ..., N-1` 依次获得专属**发送机会窗口（Transmit Opportunity, `TO`）**。若某节点在本轮无帧要发，其他节点监听到短短 $20\text{--}32\,\text{bit}$ 时间（仅 **$2.0\text{--}3.2\,\mu\text{s}$**！）静默后立即让渡给下一号节点——既有令牌环的**零碰撞确定性延迟上界**，又没有空转固定 TDMA 时隙的带宽浪费。

---

## 2 核心物理公式与千米供电 / 本安防爆功率手算账本

### 2.1 长距双绞线直流压降与受电端最大可用功率方程

设供电端（PSE）输出最小保证直流电压为 $V_{\text{PSE}}$，单根导线单位长度直流电阻为 $r_w$（单位 $\Omega/\text{km}$），双绞线长度为 $L$（单位 $\text{km}$），两端连接器与耦合扼流电感总串联内阻为 $R_{\text{ext}}$，则双线闭合回路总直流电阻为：

$$
R_{\text{loop}} = 2 r_w L + R_{\text{ext}}
$$

当现场受电设备（PD）拉取恒定功率 $P_{\text{PD}}$、对应回路直流电流为 $I$ 时，受电端端口电压为 $V_{\text{PD}} = V_{\text{PSE}} - I R_{\text{loop}}$，满足二次功率平衡方程：

$$
P_{\text{PD}} = V_{\text{PD}} I = V_{\text{PSE}} I - I^2 R_{\text{loop}} \quad \Longleftrightarrow \quad R_{\text{loop}} I^2 - V_{\text{PSE}} I + P_{\text{PD}} = 0
$$

方程有实数稳定解（不发生电压坍塌）的理论极限功率为 $P_{\max,\text{theor}} = \frac{V_{\text{PSE}}^2}{4 R_{\text{loop}}}$；工程稳定工作点必须取**小电流高电压根**：

$$
I = \frac{V_{\text{PSE}} - \sqrt{V_{\text{PSE}}^2 - 4 R_{\text{loop}} P_{\text{PD}}}}{2 R_{\text{loop}}}, \qquad \eta_{\text{line}} = \frac{P_{\text{PD}}}{V_{\text{PSE}} I} = 1 - \frac{I R_{\text{loop}}}{V_{\text{PSE}}}
$$

### 2.2 不跳步手算算例：1 km PoDL Class 12 与防爆区 Ethernet-APL 2-WISE 账本对比

我们用两组真实工程参数算清“单对双绞线到底能送多远、能供多少瓦电”：

#### 场景 A：非防爆长距隧道监测（`10BASE-T1L` + `IEEE 802.3cg PoDL Class 12`，距离 $L = 1.0\,\text{km}$）
选用标准工业现场总线电缆 **IEC 61158-2 Type A（`18 AWG`，截面积 $0.8\,\text{mm}^2$）**，其在 $20^\circ\text{C}$ 下单芯电阻 $r_{20} = 22.0\,\Omega/\text{km}$；考虑夏季管廊最高环温 $60^\circ\text{C}$ 铜阻温升系数（$+0.393\%/^\circ\text{C}$，上升 $40^\circ\text{C}$ 增大 $15.7\%$），最坏单芯热态电阻 $r_{60} = 22.0 \times 1.157 = \mathbf{25.45\,\Omega/\text{km}}$。加上两端耦合电感与端子内阻 $R_{\text{ext}} = 2.1\,\Omega$：
1. **最坏热态回路总电阻**：

    $$
    R_{\text{loop}} = 2 \times 25.45 \times 1.0 + 2.1 = \mathbf{53.0\,\Omega} \quad (\text{满足 PoDL Class 12 标准规定 } R_{\text{loop,max}} \le 65\,\Omega)
    $$

2. **核算满载 $P_{\text{PD}} = 8.4\,\text{W}$（PoDL Class 12 额定受电功率）下的电流与端电压**：
    依据 IEEE 802.3cg Table 104-4a，Class 12 PSE 端口最低输出电压 $V_{\text{PSE,min}} = 47.5\,\text{V}$。代入二次方程 $53.0 I^2 - 47.5 I + 8.4 = 0$：
    - 判别式：$\Delta = 47.5^2 - 4 \times 53.0 \times 8.4 = 2256.25 - 1780.80 = \mathbf{475.45}$，$\sqrt{\Delta} = \mathbf{21.805\,\text{V}}$；
    - 回路工作电流：

        $$
        I = \frac{47.5 - 21.805}{2 \times 53.0} = \frac{25.695}{106.0} = \mathbf{0.2424\,\text{A}} \ (242.4\,\text{mA})
        $$

    - 千米线缆压降与 PD 终端电压：

        $$
        \Delta V_{\text{line}} = 0.2424 \times 53.0 = \mathbf{12.85\,\text{V}}, \qquad V_{\text{PD}} = 47.5 - 12.85 = \mathbf{34.65\,\text{V}} \ge 30.0\,\text{V}\text{ (Class 12 最低下限，合格！)}
        $$

    - 铜损与输电效率：$P_{\text{loss}} = I^2 R_{\text{loop}} = 0.2424^2 \times 53.0 = \mathbf{3.11\,\text{W}}$，输电效率 $\eta = \frac{8.4}{8.4 + 3.11} = \mathbf{72.98\%}$。$8.4\,\text{W}$ 足以同时驱动多通道振动加速度计、边缘 Cortex-M7/A35 频谱分析板与激光甲烷探头！

#### 场景 B：化工罐区 Zone 0 本质安全防爆支线（`Ethernet-APL Spur Port Class A / 2-WISE Ex ia`，$L = 200\,\text{m}$）
在氢气/乙炔易燃易爆区，**IEC TS 60079-47（2-WISE）**将现场交换机支线端口（Spur）最高开路安全电压锁死在 $U_o \le 15.0\,\text{V}$、短路安全电流 $I_o \le 179\text{--}260\,\text{mA}$，正常工作带载最低输出电压 $V_{\text{PSE,spur}} = 9.6\,\text{V}$ [4]：
- $200\,\text{m}$ Type A 电缆（$60^\circ\text{C}$ 热态）加端子总阻：$R_{\text{spur}} = 2 \times 25.45 \times 0.2 + 0.4 = \mathbf{10.58\,\Omega}$；
- 仪表按 **APL Power Class A** 满额抽取 $I = 60\,\text{mA}$ 电流时：
    - 线缆压降仅 $\Delta V = 0.060 \times 10.58 = \mathbf{0.635\,\text{V}}$；
    - 仪表端最低电压 $V_{\text{PD}} = 9.6 - 0.635 = \mathbf{8.965\,\text{V}}$，保证可用功率 **$P_{\text{PD}} \approx 540\,\text{mW}$**；
- **对比传统两线制 `4–20 mA` 变送器**：为表示 $0\%$ 下限及故障低电流（$3.6\,\text{mA}$），整台仪表电路最多只能用 $3.5\,\text{mA} \times 12\,\text{V} = \mathbf{42\,\text{mW}}$！Ethernet-APL 在完全保留 Zone 0 `Ex ia` 本安等级与两芯旧电缆复用能力的同时，**把可用电功率提升了 $12.8$ 倍，把数字带宽从 $1.2\,\text{kbps}$ 提升了 $8333$ 倍（至 $10\,\text{Mbps}$）**。

---

## 3 IEEE 单对以太网（SPE）标准族与传统现场链路参数对比

| 物理层标准 | 线芯与双工/拓扑 | 调制编码与符号率 | 净速率 | 最大距离 | 供电机制与功率档 | 典型工业/车载场景 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **4–20 mA + HART** | 1 对双绞线（点对点） | 模拟直流 + Bell 202 FSK | $1.2\,\text{kbps}$ | $> 1500\,\text{m}$ | 电流环自供电（$\sim 42\,\text{mW}$） | 存量化工过程单变量变送器 |
| **10BASE-T1L** (802.3cg Cl.146) | 1 对双绞线（全双工点对点） | 4B3T + PAM-3 ($7.5\,\text{MBd}$) | $10\,\text{Mbps}$ | **$1000\,\text{m}$** (18 AWG) | PoDL Class 10–15 ($1.23\text{--}52\,\text{W}$) | 楼宇自控、管廊长距 IP 传感器 |
| **Ethernet-APL** (IEC TS 63444) | 1 对屏蔽线（干线+支线） | 同 10BASE-T1L ($1.0/2.4\,\text{V}_{\text{pp}}$) | $10\,\text{Mbps}$ | 干线 $1000\,\text{m}$ / 支线 $200\,\text{m}$ | **2-WISE Ex ia** ($0.54\,\text{W}$ Spur) | **防爆过程工厂（PROFINET/OPC UA）** |
| **10BASE-T1S** (802.3cg Cl.147) | 1 对非屏蔽（**半双工多点总线**） | 4B5B + DME ($12.5\,\text{MBd}$) + **PLCA** | $10\,\text{Mbps}$ | $25\,\text{m}$（$\ge 8$ 节点） | 工程受限（多点耦合电感叠加难） | 电控柜内 I/O 总线、车载区域边缘 |
| **100BASE-T1** (802.3bw) | 1 对双绞线（全双工点对点） | 3B2T + PAM-3 ($66.7\,\text{MBd}$) | $100\,\text{Mbps}$ | $15\,\text{m}$（工业屏蔽至 $40\,\text{m}$） | PoDL Class 0–9 ($0.5\text{--}50\,\text{W}$) | 车载雷达/相机、机器人关节内线束 |
| **1000BASE-T1** (802.3bp) | 1 对双绞线（全双工点对点） | 80B81B + PAM-3 ($750\,\text{MBd}$) | $1\,\text{Gbps}$ | $15\,\text{m}$（Type B 屏蔽 $40\,\text{m}$） | PoDL | 车载激光雷达/域控主干 |

---

## 4 真实失效边界与工程踩坑点

1. **PoDL 耦合电感直流磁饱和击穿回波抵消器**：在图 1 幻象电路中，差模耦合电感 `CDI` 既要让百毫安级直流无损流过，又必须在 $100\,\text{kHz}\text{--}20\,\text{MHz}$ 全频段对差分信号维持 $> 1\,\text{k}\Omega$ 高阻抗（电感量通常需 $\ge 150\text{--}330\,\mu\text{H}$）。若选型时忽略了电感在最高环温与最大 PoDL 负载电流下的**饱和电流余量（$I_{\text{sat}}$）**，或者两臂绕组电感不对称度 $> 1\%$，铁氧体磁芯一旦部分饱和，感量骤降会把信号线低频端直接拉向电源低内阻，导致端口回波损耗（Return Loss）恶化 $> 10\,\text{dB}$，远端 `10BASE-T1L` 回波抵消器彻底失锁断链，同时把开关电源共模纹波直接灌成差分误码！
2. **复用老厂多芯电缆违反 `2-WISE` 本安分布电容/电感红线**：棕地改造复用旧 `4–20 mA` 电缆前，必须实测线缆分布参数是否符合 **IEC TS 60079-47 `2-WISE` 本安边界**：电缆分布电容 **$C_c \le 200\,\text{nF/km}$**、电感电阻比 **$L_c / R_c \le 30\,\mu\text{H}/\Omega$**（或单段最大电感 $L_c \le 3\,\text{mH/km}$）。若误将未独立屏蔽的多对共享护套大电容控制电缆接入 APL 本安口，一方面短路时线缆储能火花超标破坏防爆合规，另一方面线对间近端串扰（NEXT）与特征阻抗偏离 $100\,\Omega \pm 20\,\Omega$ 会使 $1000\,\text{m}$ 距离缩水一半以上（现场需读取 PHY 内部 **SQI 信号质量指示 / MSE 均方误差寄存器** 验收，要求裕度 $\text{SNR} > 20\,\text{dB}$）。
3. **`10BASE-T1S` 多点分支桩线（Stub）与节点电容叠加**：`10BASE-T1S` 多点总线只应在两端挂 $100\,\Omega$ 终端电阻，中间每个并联节点的引出桩线长度必须严格控制在 **$< 10\,\text{cm}$**，且单节点 MDI 输入寄生电容需 $< 15\,\text{pF}$（多点若强加笨重的无源 PoDL 电感，十几个电感并联会把总线低频阻抗直接短路，因此 `10BASE-T1S` 多点供电通常改用额外两芯电源线或专用有源高阻恒流抽头）。

---

## 参考文献

1. IEEE, *IEEE Standard for Ethernet — Amendment 5: Physical Layers Specifications and Management Parameters for 10 Mb/s Operation and Associated Power Delivery over a Single Balanced Pair of Conductors*, IEEE Std 802.3cg-2019 (merged into IEEE Std 802.3-2022 Clauses 104, 146, 147, 148), Nov. 2019.
2. IEEE, *IEEE Standard for Ethernet — Amendment 8: Physical Layer and Management Parameters for Power over Data Lines (PoDL) of Single Balanced Twisted-Pair Ethernet*, IEEE Std 802.3bu-2016, Dec. 2016.
3. IEC, *Industrial networks — Ethernet-APL port profile specification*, IEC TS 63444:2023, International Electrotechnical Commission, 2023.
4. IEC, *Explosive atmospheres — Part 47: Equipment protection by 2-Wire Intrinsically Safe Ethernet concept (2-WISE)*, IEC TS 60079-47:2021, 2021.
5. PI, FieldComm Group, ODVA, and OPC Foundation, *Ethernet-APL Engineering Guideline — Planning, Installation, and Commissioning*, Version 1.2, 2022.
6. Analog Devices, *ADIN1100 / ADIN1110 Robust, Industrial, Low Power 10BASE-T1L Ethernet PHY / MAC-PHY Data Sheet & PoDL Coupling Network Design Guide*, Rev. B, 2022.
