---
schema_version: '1.0'
id: smart-grid-edge
title: 智能电网边缘计算
layer: 7
content_type: technical_analysis
difficulty: advanced
reading_time: 26
prerequisites:
  - edge-computing-survey
  - power-line-communication-plc-iot
  - reinforcement-learning-edge
tags:
  - 智能电网
  - 边缘计算
  - AMI
  - 需求响应
  - 分布式能源
  - 故障自愈
  - 虚拟电厂
---
# 智能电网边缘计算

高比例分布式屋顶光伏、台区储能与大功率电动汽车超充桩大规模接入配电网后，传统“火电水电集中发电 $\to$ 单向逐级降压配电”的稳态假设被彻底打破：午间阳光充足时低压台区出现反向倒送潮流导致末端电压越上限（$> +7\%$ 额定电压），傍晚归家高峰数十台 $60\text{--}120\,\text{kW}$ 快充桩同时启动又使配电变压器分钟级过载；而在高压变电站内部，短路故障切除从电流互感器采样、合并单元组帧、保护测控装置逻辑判别到断路器跳闸报文送达，整个过程层网络传输窗口被严格锁死在 **$< 3.0\,\text{ms}$** 以内 [1]。

把这些量测全部打回省级调度主站或公有云做集中决策在物理上完全不可行：一是广域网 $40\text{--}150\,\text{ms}$ 的往返延迟早已错过继电保护与毫秒级一次调频窗口，轻则烧毁开关柜，重则诱发连锁脱网；二是单座 $220\,\text{kV}$ 数字化变电站过程层每秒产生的数百兆比特原始采样波形（Sampled Values, SV）与千万只高级量测体系（AMI）电表的秒级曲线会直接塞爆北向主干网。智能电网边缘计算的本质，是按**毫秒级继电保护、百毫秒级相量稳控、秒至分钟级台区源网荷储协调**三个硬实时梯度，将算力与确定性通信下沉到变电站间隔层、配电台区融合终端（TTU）与用户侧能源路由器。

---

## 1 全栈架构：变电站过程层 — 配电台区 — 用户侧三级边缘

结合 **IEC 61850** 电力自动化通信体系 [1][2]、**IEEE C37.118.1 / IEC 60255-118-1** 同步相量标准 [3] 与 **IEC 62351** 电力数据安全规范 [4]，智能电网边缘全栈架构如下：

```mermaid
flowchart TB
    subgraph SubEdge["1. 变电站硬实时边缘 (微秒授时 · < 3 ms 保护闭环)"]
        CTPT["电子式/传统互感器 + 合并单元 (MU)<br/>(IEC 61850-9-2LE SV 采样值: 4000 Hz, EtherType 0x88BA)"]
        GPS["北斗 / GPS + IEEE 1588v2 PTP 时钟源<br/>(授时精度 <= 1 μs, 锁定同步相量零相位基准)"]
        IED["间隔层保护测控 IED & 同步相量装置 (PMU)<br/>(差动/距离保护 · GOOSE 跳闸帧 < 3 ms, EtherType 0x88B8)"]
        SubSrv["站端边缘智能服务器<br/>(行波故障测距 · 故障录波 COMTRADE 截取 · IEC 62351 网关)"]
    end

    subgraph DistEdge["2. 配电台区融合边缘 (TTU / 配电房工控机: 100 ms ~ 分钟级)"]
        uPMU["配网微同步相量 (μPMU) & 馈线终端 (FTU/DTU)<br/>(小电流接地选线 · 秒级故障隔离与联络开关自愈转供)"]
        TTU["台区智能融合终端 (TTU, 管辖 100~500 户)<br/>(HPLC 宽带载波抄表聚合 · 光伏逆变器无功调压 · 有序充电 MPC)"]
    end

    subgraph UserCloud["3. 用户侧边缘与主站市场慢环 (秒 ~ 日前尺度)"]
        DER["用户能源路由器 / 光储充本地控制器<br/>(接收 OpenADR 信号 · 断网退回 P-f / Q-V 下垂自治)"]
        Main["调度主站 (WAMS / DMS) & 虚拟电厂 (VPP) 聚合云<br/>(广域低频振荡监控 · 日前/日内电力现货市场出清)"]
    end

    GPS -.->|"1PPS + PTP (< 1 μs)"| CTPT
    GPS -.->|"1PPS + PTP (< 1 μs)"| IED
    GPS -.->|"授时对齐"| uPMU
    CTPT -->|"二层组播 SV 流 (~4.5 Mbps/间隔)"| IED
    IED -->|"GOOSE 指数重传跳闸 + HMAC"| CTPT
    CTPT --> SubSrv
    IED --> SubSrv
    uPMU --> TTU
    DER <-->|"HPLC / RS-485 / 本地以太网"| TTU
    SubSrv -->|"仅传相量 (50 fps) + 故障快照"| Main
    TTU -->|"边缘聚合负荷与灵活性容量"| Main
```

---

## 2 L1 传感物理：同步相量测量（PMU）$1\,\mu\text{s}$ 授时误差与 $\text{TVE} < 1\%$ 严格推演

在跨区域电网功角稳定监测与高渗透率配电网单相接地故障选线中，仅测量电压电流有效值幅值远远不够，必须精确比对相隔数十公里的两个节点在同一绝对时刻的**工频相角差 $\theta_1 - \theta_2$**（有功潮流 $P \approx \frac{V_1 V_2}{X}\sin(\theta_1 - \theta_2)$ 直接由相角差驱动）。这正是同步相量测量装置（Phasor Measurement Unit, PMU）的核心职责 [3]。

### 2.1 授时偏差 $\Delta t$ 向相角误差 $\Delta\phi$ 与综合矢量误差（TVE）的物理传递

设标称电网基波频率为 $f_0$（中国与欧洲为 $50\,\text{Hz}$，北美为 $60\,\text{Hz}$），某母线真实基波余弦电压波形为：

$$
x(t) = X_m \cos(2\pi f_0 t + \phi)
$$

依据 **IEEE Std C37.118.1-2011** 及后续合并国际标准 **IEC/IEEE 60255-118-1:2018** [3]，该信号在协调世界时（UTC）整秒脉冲（1PPS）上升沿时刻对应的同步相量定义为复数 $\mathbf{X} = X_r + j X_i = \frac{X_m}{\sqrt{2}} e^{j\phi}$。

如果某台边缘 PMU 的本地采样时钟相对标准 UTC 存在**授时同步偏差 $\Delta t$**（即本地以为的 $t$ 实际对应真实物理时刻 $t + \Delta t$），被测波形相位直接平移，导致的**相角测量误差 $\Delta\phi$** 为：

$$
\Delta\phi = 2\pi f_0 \Delta t \quad (\text{单位: }\text{rad}) \qquad \Longleftrightarrow \qquad \Delta\phi^\circ = 360^\circ \cdot f_0 \cdot \Delta t
$$

标准采用**综合矢量误差（Total Vector Error, $\text{TVE}$）**同时约束幅值误差与相角误差，定义为测量相量 $\hat{\mathbf{X}}$ 与理论真实相量 $\mathbf{X}$ 之差的模长占真实相量模长的百分比，并强制规定稳态测量必须满足 **$\text{TVE} < 1.0\%$** [3]：

$$
\text{TVE} = \frac{\lvert \hat{\mathbf{X}} - \mathbf{X} \rvert}{\lvert \mathbf{X} \rvert} = \sqrt{\frac{(\hat{X}_r - X_r)^2 + (\hat{X}_i - X_i)^2}{X_r^2 + X_i^2}}
$$

当传感器幅值标定理想（$\lvert \hat{\mathbf{X}} \rvert = \lvert \mathbf{X} \rvert$）、误差完全由时钟不同步引起的相角偏移 $\Delta\phi$ 贡献时，在复平面等腰三角形中应用余弦定理：

$$
\text{TVE}_{\text{time}} = \sqrt{1^2 + 1^2 - 2\cos(\Delta\phi)} = 2\,\left\lvert \sin\left(\frac{\Delta\phi}{2}\right) \right\rvert \approx \lvert \Delta\phi \rvert = 2\pi f_0 \lvert \Delta t \rvert
$$

### 2.2 不跳步手算算例 1：$1\,\mu\text{s}$ 硬件授时 vs 普通 NTP 对时为何决定电网生死？

我们在 $f_0 = 50\,\text{Hz}$ 工频电网下逐项手算三组典型时钟源产生的相角误差与 $\text{TVE}$ 账本：

1. **标准北斗 / GPS 秒脉冲 + IEEE 1588v2 硬件时间戳授时（$\Delta t = 1.0\,\mu\text{s} = 10^{-6}\,\text{s}$）**：
    - 相角弧度误差：

        $$
        \Delta\phi = 2\pi \times 50 \times 10^{-6} = 100\pi \times 10^{-6} = \mathbf{3.1416 \times 10^{-4}\,\text{rad}}
        $$

    - 折合角度误差：

        $$
        \Delta\phi^\circ = 360^\circ \times 50 \times 10^{-6} = \mathbf{0.018^\circ}\quad(\text{在 }60\,\text{Hz}\text{ 电网下为 }0.0216^\circ)
        $$

    - 对应的纯授时 $\text{TVE}$：

        $$
        \text{TVE}(1\,\mu\text{s}) = 2\sin\left(\frac{3.1416 \times 10^{-4}}{2}\right) \approx 3.1416 \times 10^{-4} = \mathbf{0.0314\%} \ll 1.0\%
        $$

        仅消耗了 $1.0\%$ 误差总预算的约 **$1/32$**！这是因为真实变电站中电磁式电压/电流互感器（PT/CT）和模拟抗混叠滤波器本身就会吃掉 $0.2\%\text{--}0.5\%$ 的幅相误差，时钟源必须压到 $1\,\mu\text{s}$ 级才能确保整机合成 $\text{TVE}$ 稳过 $1\%$ 红线（尤其配电网公里级短馈线首末端真实潮流相角差本身往往只有 $0.05^\circ\text{--}0.2^\circ$，$\mu\text{PMU}$ 甚至要求授时优于 $100\text{--}500\,\text{ns}$）。

2. **反推 $\text{TVE} = 1.0\%$ 的理论纯授时绝对崩溃上限 $\Delta t_{\max}$**：
    令 $2\sin(\Delta\phi_{\max}/2) = 0.01 \implies \Delta\phi_{\max} \approx 0.01000\,\text{rad}$（折合 **$0.5730^\circ$**），解得最大允许时钟偏差：

    $$
    \Delta t_{\max}(50\,\text{Hz}) = \frac{0.01000}{2\pi \times 50} = \mathbf{31.83\,\mu\text{s}} \qquad \Big(\text{若为 }60\,\text{Hz}\text{ 电网，}\Delta t_{\max} = \frac{0.01}{120\pi} = \mathbf{26.53\,\mu\text{s}}\Big)
    $$

    任何超过 $31.8\,\mu\text{s}$ 的时钟漂移，哪怕 ADC 位数再高，也会单凭时间错位直接判 PMU 不合格！

3. **反面事故算例：误用普通 Linux 软件 NTP 对时（典型局域网抖动 $\Delta t = 2.0\,\text{ms} = 2\times 10^{-3}\,\text{s}$）**：
    - 相角偏转：$\Delta\phi^\circ = 360^\circ \times 50 \times 0.002 = \mathbf{36.0^\circ}$（$\Delta\phi = 0.6283\,\text{rad}$）；
    - 精确代入正弦式算 $\text{TVE}$：

        $$
        \text{TVE}(2\,\text{ms}) = 2\sin\left(\frac{36.0^\circ}{2}\right) = 2\sin(18^\circ) = 2 \times 0.3090 = \mathbf{61.80\%}
        $$

        **超标 $61.8$ 倍**！$36^\circ$ 的虚假功角差会让广域稳控系统误以为联络线已经发生灾难性功角失步，直接触发误切机或误解列停电事故。

---

## 3 L2/L3 变电站确定性链路：IEC 61850 GOOSE $< 3\,\text{ms}$ 与 SV 采样值带宽账本

为什么变电站过程层和间隔层之间的跳闸与采样报文严禁走标准 TCP/IP + JSON/MQTT？因为 TCP 三次握手、滑动窗口队头阻塞与超时重传动辄耗时数十毫秒。**IEC 61850-8-1:2011+AMD1:2020（GOOSE）** 与 **IEC 61850-9-2:2011+AMD1:2020（SV）** 直接将应用层协议数据单元（APDU）映射到 **IEEE 802.1Q 以太网二层组播帧**，彻底砍掉 IP/TCP 层 [1][2]：

### 3.1 GOOSE $< 3\,\text{ms}$ 跳闸时延拆解与变周期突发重传机制

依据 **IEC 61850-5:2013** 传输时间等级 **TT6（Fast messages — Trip，P1/P2/P3 变电站跳闸与闭锁）**，从发送端保护 IED 应用逻辑产生物理跳闸布尔量到接收端智能终端断路器收到有效动作指令，**总传输时延必须 $< 3.0\,\text{ms}$** [1]：
- **协议栈裁剪与优先级抢占**：以太网帧类型 `EtherType = 0x88B8`，携带 802.1Q VLAN 标签并将用户优先级设为最高档 `PCP = 6` 或 `7`，单帧总长通常仅 $110\text{--}160\,\text{Bytes}$；
- **无 ACK 指数退避心跳状态机**：既然砍掉了 TCP 确认重传，如何在电磁强干扰下保证跳闸帧不丢？GOOSE 采用**状态号 `stNum` + 序列号 `sqNum` 变心跳连续轰炸机制**：
    - 无故障稳态时，`stNum` 不变、`sqNum` 递增，以慢周期 $T_0 = 1000\,\text{ms}$ 发送链路保活心跳；
    - 一旦检出短路跳闸事件，`stNum` 立即加 1、`sqNum` 归 0，在第 $0\,\text{ms}$ 瞬发首帧后，不等待任何回执，紧接着按 **$T_1 = 2\,\text{ms} \to 2\,\text{ms} \to 4\,\text{ms} \to 8\,\text{ms} \dots \to T_0$** 密集连发相同状态帧（即使首帧受电弧强电磁脉冲干扰丢包，第 $2\,\text{ms}$ 的备份帧仍能在 $3\,\text{ms}$ 窗口边缘送达！）；
- **$3.0\,\text{ms}$ 逐段毫秒预算**：发送端保护 IED ASN.1 BER 编码与 DMA 入网口（$0.45\,\text{ms}$）+ 过程层千兆工业交换机高优先级队列排空与转发（最多等待 1 帧最大背景包 $12.3\,\mu\text{s}$ + 2 跳交换延迟 $\approx 0.05\,\text{ms}$）+ 接收端智能终端中断收包、ASN.1 解码与 `HMAC-SHA256` 验签（$0.55\,\text{ms}$）= **端到端实测约 $1.05\,\text{ms} < 3.0\,\text{ms}$**（留有约 $1.95\,\text{ms}$ 安全裕度）。

### 3.2 不跳步手算算例 2：全站 IEC 61850-9-2LE SV 原始波形 vs 边缘压缩带宽账本

按照电力行业互操作规范 **IEC 61850-9-2LE（Implementation Guideline for Digital Interface to Instrument Transformers）** [2]：
- **保护级采样率**：每工频周期固定采样 $80$ 点，在 $50\,\text{Hz}$ 电网下采样率 **$f_{s,\text{prot}} = 80 \times 50 = 4,000\,\text{Hz}$**（每 $250\,\mu\text{s}$ 必须发 1 帧，每帧含 1 个 ASDU）；电能质量与谐波监测级则为每周波 $256$ 点（$f_{s,\text{pq}} = 12,800\,\text{Hz}$，每帧打包 8 个 ASDU，发包率 $1,600\,\text{fps}$）。
- **单帧 SV 字节精确构成（80 点/周波保护流）**：
    - 测量净荷：三相四线电流（$I_A, I_B, I_C, I_N$）+ 三相四线电压（$U_A, U_B, U_C, U_N$）共 $8$ 个通道，每通道含 `INT32` 瞬时值（$4\,\text{B}$）+ `Quality` 品质位标志（$4\,\text{B}$），净采样数据 $= 8 \times 8 = 64\,\text{B}$；
    - 协议开销：ASN.1 标签、`svID` 字符串、采样计数器 `smpCnt`（$0\text{--}3999$）、同步标志 `smpSynch`、APDU 头（约 $42\,\text{B}$）+ 以太网二层 MAC/802.1Q VLAN/`EtherType 0x88BA`/FCS（$22\,\text{B}$）$\implies$ **二层帧长 $L_{\text{SV}} = 128\,\text{Bytes}$**（计入物理层 8 B 前导码 + 12 B 帧间隙 IFG，线路实际占 $148\,\text{Bytes}$）。

逐级核算一座含 **36 个开关间隔（36 台合并单元 MU）** 的 $220\,\text{kV}$ 变电站数据洪流：
1. **单台合并单元（MU）持续码率**：
    - 二层净吞吐：$128\,\text{B} \times 8\,\text{bit} \times 4,000\,\text{fps} = \mathbf{4.096\,\text{Mbps}}$（物理线速占用 $148 \times 8 \times 4000 = \mathbf{4.736\,\text{Mbps}}$）。
2. **全站 36 台 MU 并发过程层原始总流量**：
    - 仅保护级 SV 流已达 $36 \times 4.736 = \mathbf{170.50\,\text{Mbps}}$（日产生原始波形 **$1.59\,\text{TB/天}$**）；若同时开启 12 路关键馈线的 $256$ 点/周波电能质量流（单路约 $11.5\,\text{Mbps}$），过程层总原始流量突破 **$308\,\text{Mbps}$**！
3. **站端边缘计算压缩收益**：
    - 过程层交换机通过 IEEE 802.1Q VLAN 与组播过滤将 $4,000\,\text{Hz}$ SV 流严格锁在各自间隔子网内供本地保护 IED 毫秒级消费；
    - 北向调度广域测量系统（WAMS）只需 PMU 边缘提取的 **$50\,\text{帧/秒}$ 同步相量流**（单间隔每帧含正序及分相相量、频率 $f$、频偏变化率 $\text{ROCOF} = \mathrm{d}f/\mathrm{d}t$ 共约 $84\,\text{B} \implies 33.6\,\text{kbps/间隔}$，36 个间隔合计仅 **$1.21\,\text{Mbps}$**），外加跳闸事件触发时由站端边缘服务器截取故障前后 $1.0\,\text{s}$ 的 COMTRADE 录波快照（单次约 $512\,\text{KB}$）按需上送——**北向广域网持续带宽削减达 $140:1$**。

---

## 4 台区源网荷储边缘协同与需求响应（OpenADR / MPC）

在 $10\,\text{kV}/400\,\text{V}$ 低压配电台区侧，台区智能融合终端（TTU）通过高速电力线宽带载波（HPLC，工作频段 $0.7\text{--}12\,\text{MHz}$，物理层速率数 Mbps）与 RS-485/以太网汇聚数百块智能电表、屋顶光伏逆变器与充电桩控制器 [5][6]：
- **百毫秒至秒级本地无功/有功调压**：当午间光伏大发导致台区末端电压突破 $220\,\text{V} \times 1.07 = 235.4\,\text{V}$ 国标上限时，TTU 无需请示云端，直接基于本地就地电压灵敏度矩阵调节光伏逆变器按 $\cos\varphi(P)$ 或 $Q(U)$ 曲线吸收感性无功功率，优先消纳绿电而不盲目切机弃光；
- **分钟级有序充电与自动需求响应（ADR）**：云端虚拟电厂（VPP）通过 **OpenADR 2.0b（IEC 62746-10-1:2018）/ OpenADR 3.0（2023）** 下发分时电价或削峰容量目标包；台区边缘运行滚动时域模型预测控制（MPC）或带安全投影层的强化学习策略，在确保配变负载率 $\le 80\%$ 硬热限的前提下动态平滑 EV 充电功率包络 [6]。

---

## 5 L6 电力网络物理安全（IEC 62351）与断网孤岛自治状态机

2015 年乌克兰变电站断电事件证明，一旦攻击者渗透进配网控制链路伪造遥合/遥分指令并刷死串口网关固件，可造成数十万户数小时停电。智能电网边缘节点必须落实两道硬底线：

1. **为什么 GOOSE 报文严禁用 RSA 签名，而必须用 IEC 62351-6 HMAC？**
    在嵌入式保护 IED 的处理器上计算一次 2048-bit RSA/ECDSA 非对称公钥签名与验签需耗时 $1.5\text{--}8.0\,\text{ms}$，单凭密码学运算就会直接击穿 GOOSE **$< 3.0\,\text{ms}$** 的硬跳闸预算！为此，**IEC 62351-6:2020** 专门针对 GOOSE 与 SV 规定了基于预分发对称会话密钥的 **`HMAC-SHA256` 或 `AES-GMAC` 消息认证码扩展字段** [4]：单帧完整性签名与验签耗时仅 **$20\text{--}60\,\mu\text{s}$**，结合严格递增的 `stNum`、`sqNum` 与时间戳窗口校验，可在零破坏 $3\,\text{ms}$ 实时上限的前提下彻底拦截伪造跳闸帧与重放攻击。
2. **广域网（WAN）断联与主站失联四态自治降级状态机**：
    - `GRID_COORDINATED`（主站光纤/5G 专网畅通，PTP/北斗锁定）：响应主站 AGC/AVC 指令与 VPP 市场需求响应；
    - `GNSS_HOLDOVER`（北斗/GPS 卫星信号受欺骗或遮挡丢失）：站端时钟源自动切入**恒温晶振/铷钟守时模式（Holdover）**；一旦累计守时不确定度逼近 $15\,\mu\text{s}$ 警戒线，PMU 自动在输出帧 `STAT` 状态字置位“时间质量劣化标志位（Time Quality Flag）”，防止远端主站拿失准相角误动稳控切机；
    - `LOCAL_FEEDER_AUTONOMY`（北向 WAN 回传中断）：变电站间隔层差动/过流保护与配电馈线级 GOOSE 故障自愈环网柜**完全不受影响**；台区 TTU 冻结最后一份安全配变容量上限，切换为本地基于母线实测电流与末端电压反馈的闭环限流控压模式；
    - `MICROGRID_DROOP_ISLAND`（外部大电网故障失压触发并网点 PCC 孤岛脱离）：微电网边缘储能变流器（PCS）必须在 $< 20\,\text{ms}$ 内从并网恒功率（$P\text{-}Q$）模式无缝切换至**本地有功-频率 / 无功-电压下垂自治控制（$\omega = \omega_0 - m_p(P - P_0),\ V = V_0 - n_q(Q - Q_0)$）**，完全脱离外部通信网独立撑起医院/通信基站等一类重要负荷的电压与频率稳定。

---

## 6 失效边界与工程陷阱

1. **双向潮流导致传统单向过流保护“拒动与误动”**：老旧配电线路按单向辐射网整定三段式过流保护；高密度分布式光伏接入后，相邻馈线短路时本侧光伏逆变器会向故障点倒送短路电流，可能引起健康馈线出口开关误跳闸，同时光伏受电力电子限流器约束（最大故障电流仅 $1.1\text{--}1.5$ 倍额定电流）又让传统大电流速断保护看不见故障。改造高渗透率台区不能只加边缘 AI 算法盒，必须同步升级带**方向元件或差动保护**的智能开关并重做整定校验。
2. **高频电表非侵入式负荷辨识（NILM）的户主隐私泄露**：秒级有功/无功电流谐波指纹能精确反推出住户何时离家、何时开启特定家电甚至作息规律。智能电表与集中器边缘侧必须执行**台区级聚合脱敏与最小粒度上送原则**（计费只传 15 分钟积分电量，秒级电能质量特征仅在台区 TTU 本地闪存闭环消纳、不出台区物理边界）。

---

## 参考文献

[1] IEC, *Communication networks and systems for power utility automation — Part 5: Communication requirements for functions and device models (IEC 61850-5:2013) & Part 8-1: Specific communication service mapping (SCSM) — Mappings to MMS and to ISO/IEC 8802-3 (IEC 61850-8-1:2011+AMD1:2020)*, International Electrotechnical Commission, 2013 / 2020.

[2] IEC, *Communication networks and systems for power utility automation — Part 9-2: Specific communication service mapping (SCSM) — Sampled values over ISO/IEC 8802-3*, IEC 61850-9-2:2011+AMD1:2020, 2020; UCA International Users Group, *Implementation Guideline for Digital Interface to Instrument Transformers Using IEC 61850-9-2 (9-2LE)*, Rev. 2.1, 2004.

[3] IEEE / IEC, *IEEE/IEC International Standard — Measuring relays and protection equipment — Part 118-1: Synchrophasor for power systems — Measurements*, IEC/IEEE 60255-118-1:2018 (superseding IEEE Std C37.118.1-2011), Dec. 2018.

[4] IEC, *Power systems management and associated information exchange — Data and communications security — Part 6: Security for IEC 61850*, IEC 62351-6:2020, Oct. 2020.

[5] NIST, *NIST Framework and Roadmap for Smart Grid Interoperability Standards, Release 4.0*, NIST Special Publication 1108r4, Feb. 2021.

[6] IEC / OpenADR Alliance, *Systems interface between customer energy management system and the power management system — Part 10-1: Open automated demand response (OpenADR 2.0b)*, IEC 62746-10-1:2018, 2018; OpenADR Alliance, *OpenADR 3.0 Specification*, Nov. 2023.
