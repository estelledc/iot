---
schema_version: '1.0'
id: device-to-device-d2d-communication
title: 设备到设备D2D通信在IoT中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - lte-cat-m1-vs-nbiot
  - grant-free-access-massive-iot
tags:
  - D2D
  - ProSe
  - Sidelink
  - 5G NR
  - 设备发现
  - 干扰管理
  - 工业IoT
---
# 设备到设备D2D通信在IoT中的应用

在智能车间里，两台相距仅 $8\text{ m}$ 的协作焊接机械臂或编队 AGV 需要每 $5\text{ ms}$ 交换一次防碰撞位姿与急停脉冲；在矿井坍塌或山火烧毁宏基站铁塔的灾区，相距 $100\text{ m}$ 的救援队生命体征手环与无人机中继急需就地组网。如果强行恪守传统蜂窝网“终端 A $\xrightarrow{\text{UL}}$ 数公里外基站 gNB $\to$ 核心网 UPF $\xrightarrow{\text{DL}}$ 终端 B”的迂回路径：第一，一包本地数据平白消耗双份上下行空口资源并多绕 $10\sim 30\text{ ms}$ 核心网传输时延；第二，原本近在咫尺只需 $-10\text{ dBm}$ 就能听清的邻居，被迫开满 $+23\text{ dBm}$ 功放去够远处的宏基站；第三，一旦基站断网，两台紧挨着的设备当场变成聋子。

**设备到设备直连通信（Device-to-Device, D2D，3GPP 标准体系中定义为 ProSe 近距服务与 PC5 Sidelink 旁链路）** 允许临近终端在蜂窝授权频段（或专用 ITS 频段）直接建立端到端物理信道，既能在基站覆盖内借基站调度获得远优于蓝牙/Wi-Fi Direct 的确定性抗干扰 QoS，又能在无基站覆盖（Out-of-Coverage）盲区自主同步直通或充当 **UE-to-Network Relay** 把地下传感器拉回蜂窝网。

---

## 1. 3GPP Sidelink 物理层架构演进：从 LTE ProSe 到 5G NR Sidelink

3GPP 的 D2D 演进经历了三代技术质变：Rel-12/13 **LTE ProSe** 最初面向公共安全对讲与广播发现（无物理层 HARQ 反馈，仅广播）；Rel-14/15 **LTE-V2X** 引入高机动半持续调度；到了 **Rel-16/17/18 5G NR Sidelink（TS 38.211 / 38.214 / 38.321）**，首次完整支持了**单播（Unicast）、组播（Groupcast）与广播（Broadcast）**、**物理层 1-symbol HARQ 反馈**及**面向低功耗商业 IoT 终端的非连续接收（SL-DRX）与层二中继**。

### 1.1 5G NR PC5 Sidelink 单时隙物理信道结构

为了在没有基站协调的半双工终端之间实现微秒级自包含收发，5G NR Sidelink（通常运行在上行频段或 $5.9\text{ GHz}$ 专用频段，采用 CP-OFDM 波形，支持 $15/30/60/120\text{ kHz}$ 子载波间隔）在一个 $14$ 符号的无线时隙内精心排布了四类物理信道与两级控制信息（Two-Stage SCI）：

```text
单个 5G NR Sidelink 时隙 (14 个 OFDM 符号，自包含 AGC 稳定 + 两级控制 + 数据 + HARQ + 收发切换保护!):
 符号0    符号1~2           符号3 ~ 符号10             符号11   符号12   符号13
┌─────┬─────────────┬───────────────────────────────┬────────┬───────┬────────┐
│ AGC │   PSCCH     │       PSSCH (业务载荷 +       │  GAP   │ PSFCH │  GAP   │
│训练 │ (1st-stage  │   2nd-stage SCI + 密集 DMRS)  │(TX->RX)│ (HARQ │(RX->TX)│
│复制 │  SCI 广播)  │                               │        │ACK/NAK│        │
└─────┴─────────────┴───────────────────────────────┴────────┴───────┴────────┘
```

为什么要把旁链路控制信息拆成 **Stage-1 SCI（放在 PSCCH）** 和 **Stage-2 SCI（嵌在 PSSCH）** 两截？这正是为了**旁路侦听抗碰撞与单播省电兼顾**：
- **1st-stage SCI（公开广播，所有邻居都能解）**：只装频域 PRB 占用位置、资源预留周期（Resource Reservation Period）和优先级 QoS！周围其他准备发包的 Mode 2 终端只需极低算力解出 Stage-1 SCI，就知道“未来第 $100\text{ ms}$ 这几个 PRB 已被预订，我得绕道走”，无需解调别人的业务数据；
- **2nd-stage SCI（定向标识）**：装载源/目的 Layer-2 ID、HARQ 进程号、新数据指示（NDI）及组播距离参数（用于基于物理距离的 NACK-only 省信道反馈：只有处于制动危险半径 $R_{\text{comm}}$ 内的邻居解包失败才在 `PSFCH` 发 NACK，半径外无关设备一律闭嘴！）；
- **首尾符号硬件细节**：符号 0 专门复制符号 1 波形供接收机自动增益控制（**AGC**）在 $30\,\mu\text{s}$ 内锁定远近悬殊达 $60\text{ dB}$ 的邻居信号电平；符号 11 与 13 留出 `GAP` 空符号供射频前端开关在发射与接收 `PSFCH` HARQ 反馈之间完成毫秒内翻转。

### 1.2 资源分配双模式：Mode 1（基站集中排班）vs Mode 2（终端侦听自治）

| 资源分配模式 | 调度大脑与适用覆盖状态 | 核心抗碰撞机制 | 典型工业/物联网落点 |
|---|---|---|---|
| **Mode 1（基站受控模式）** | 必须在 gNB 覆盖内（RRC_CONNECTED）；基站通过 **DCI Format 3_0** 动态分配或下发 **SL Configured Grant** | 基站全局掌握所有 D2D 对位置，**100% 消除同小区旁链路碰撞**，并精确协调与蜂窝上行 PUSCH 的正交隔离 | 5G 智慧工厂车间内机械臂/PLC/AGV 亚毫秒级硬实时协同闭环 |
| **Mode 2（终端自主模式）** | 覆盖内、覆盖边缘与**完全无基站盲区（Out-of-Coverage，靠 GNSS 或 SL-SSB 选主同步）** 均可运行 | **侦听 + 半持续预留（Sensing + SPS）**：终端回看过去 $1100\text{ ms}$ 侦听窗内的 Stage-1 SCI 与 RSRP，剔除已被高优预订的时频块，在剩余最干净的前 $20\%$ 资源池里随机抽取 | 车联网 V2V 盲区防撞、矿井/森林无公网传感器集群自组网、Rel-17 地下表计中继发现 |

---

## 2. 带内复用（In-band Underlay）干扰几何与功率节省手算算例

当运营商不划拨独立专用频谱（Overlay），而是让车间里的 D2D 传感器直接**共享复用宏小区正在使用的蜂窝上行频谱（In-band Underlay）**时，空间几何距离差能换来多惊人的频谱复用率与终端省电倍数？同时必须守住哪条不干扰基站的功率红线？我们来逐项手算。

**场景参数**：载频 $f_c = 3.5\text{ GHz}$（$1\text{ m}$ 基准损耗 $\text{FSPL}(1\text{ m}) = 43.3\text{ dB}$），厂区室内路径损耗指数 $n = 3.2$，接收端带宽 $BW = 1\text{ MHz}$ 的热噪声加噪声系数底噪均为 $N_{\text{floor}} = -174 + 60 + 6 = \mathbf{-108.0\text{ dBm}}$。
- **车间近距 D2D 对**：扭矩传感器 $D_{\text{tx}}$ 与旁侧边缘控制器 $D_{\text{rx}}$ 相距仅 **$d_{dd} = 10\text{ m}$**；
- **远端宏基站与蜂窝上行用户**：车间外宏基站 gNB 距离该 D2D 发射机 **$d_{d,\text{BS}} = 400\text{ m}$**；与此同时，车间另一侧有一台正常蜂窝终端 $C_{\text{tx}}$（距离 $D_{\text{rx}}$ 为 $d_{c,d} = 120\text{ m}$）正在同一 $1\text{ MHz}$ 上行频块以 $P_C = +15\text{ dBm}$ 向基站发包。

1. **若扭矩传感器走传统宏蜂窝迂回（$D_{\text{tx}} \to \text{gNB} \to D_{\text{rx}}$）**：
    $D_{\text{tx}}$ 到 $400\text{ m}$ 外基站的路径损耗为 $\text{PL}(400\text{ m}) = 43.3 + 32\log_{10}(400) = 43.3 + 83.27 = \mathbf{126.57\text{ dB}}$。要让基站拿到 $+15\text{ dB}$ 解调信噪比（接收功率 $-93.0\text{ dBm}$），传感器必须输出射频功率：

    $$P_{\text{TX,cell}} = -93.0 + 126.57 = \mathbf{+33.57\text{ dBm}}\quad (\text{甚至超出终端 }+23\text{ dBm}\text{ 上限，被迫缩窄带宽或重复!})$$

2. **改走 PC5 Sidelink 直连（$d_{dd} = 10\text{ m}$）并执行保护基站的功率上限控制**：
    - $10\text{ m}$ 直连路径损耗仅为：$\text{PL}(10\text{ m}) = 43.3 + 32\log_{10}(10) = \mathbf{75.3\text{ dB}}$（比去宏基站少亏 **$51.27\text{ dB}$**，即路径能量省了 **$13.4\text{ 万倍}$**！）；
    - **基站上行免受干扰硬约束**：为保证 D2D 泄漏到 $400\text{ m}$ 外基站 gNB 的干扰功率低于基站热噪底 $6\text{ dB}$ 以下（即 $I_{d\to\text{BS}} \le -114.0\text{ dBm}$，对蜂窝上行灵敏度抬升恶化 $<1\text{ dB}$），D2D 允许的最大发射功率上限为：

        $$P_{D,\max} \le -114.0 + \text{PL}(400\text{ m}) = -114.0 + 126.57 = \mathbf{+12.57\text{ dBm}}$$

    - 现在我们把扭矩传感器 D2D 发射功率低调地设为 **$P_D = -5.0\text{ dBm}$（仅 $0.316\text{ mW}$！比基站上限还留出 $17.5\text{ dB}$ 安全余量）**，核算控制器 $D_{\text{rx}}$ 处在被同频蜂窝用户 $C_{\text{tx}}$（$+15\text{ dBm}$，距 $120\text{ m}$）干扰下的真实接收 **SINR**：
    - 有用 D2D 接收信号功率：$S_{D} = -5.0 - 75.3 = \mathbf{-80.3\text{ dBm}}$（$9.33\times 10^{-12}\text{ W}$）；
    - 蜂窝用户 $C_{\text{tx}}$ 漏过来的同频干扰功率：$\text{PL}(120\text{ m}) = 43.3 + 32\log_{10}(120) = 109.8\text{ dB} \implies I_{C\to D} = +15.0 - 109.8 = \mathbf{-94.8\text{ dBm}}$（$3.31\times 10^{-13}\text{ W}$）；
    - 热噪声底：$N_{\text{floor}} = -108.0\text{ dBm}$（$1.58\times 10^{-14}\text{ W}$）；
    - 控制器 $D_{\text{rx}}$ 的合成信干噪比为：

        $$\text{SINR}_{D} = 10\log_{10}\!\left(\frac{9.33\times 10^{-12}}{3.31\times 10^{-13} + 1.58\times 10^{-14}}\right) = 10\log_{10}(26.9) = \mathbf{+14.3\text{ dB}}$$

**对账结论**：扭矩传感器仅用 **$-5\text{ dBm}$（$0.3\text{ mW}$）** 极微弱功率，就在与蜂窝用户 **$100\%$ 复用同一块频谱**的同时拿到了 $+14.3\text{ dB}$ 的高可靠直连链路，对 $400\text{ m}$ 外基站的干扰低至 $-131.6\text{ dBm}$（完全不可见），且端到端空口单跳时延从核心网迂回的 $18\text{ ms}$ 骤降至 **$1.0\text{ ms}$**！

---

## 3. Rel-17 / Rel-18 物联网杀手级扩展：UE-to-Network 中继与 SL-DRX 省电

早期 LTE-V2X / Rel-16 NR Sidelink 默认接收机是车载电瓶供电（$100\%$ 时间常开监听旁链路资源池），导致电池手表和传感器根本用不起。3GPP 在 **Rel-17 与 Rel-18** 补齐了两块决定物联网成败的拼图：
1. **旁链路非连续接收（SL-DRX，TS 38.321）**：
    首次在无基站直连的对等终端之间定义了对齐的 `on-duration` 唤醒监听窗与长休眠周期（并把广播/组播 QoS Profile 映射为统一的默认 SL-DRX 周期），让可穿戴设备与工业无线传感器在保持 D2D 邻居可达的同时，将旁路监听占空比压低至 $1\%\sim 5\%$。
2. **标准化 L2 / L3 UE-to-Network Relay（终端到网络中继，TS 38.300）**：
    当智能水表深处地下室完全搜不到基站信号（Out-of-Coverage）时，停在一楼走廊的市电智能插座、售货机或巡检机器人（Relay UE）通过 PC5 Sidelink 发现并接纳该水表（Remote UE）：
    - **Layer-2 Relay（PDCP/SDAP 端到端穿透）**：中继 UE 仅在 RLC/MAC 层做适配转发，水表的 **PDCP 加密与完整性保护直接穿透中继直达基站 gNB**——这意味着**哪怕借用陌生第三方的手机或设备充当中继跳板，中继者也绝对无法解密或篡改水表的任何一比特业务数据**，彻底解决了开放协作中继的信任死结！

---

## 4. 真实失效边界与工程落地四大死角

1. **半双工同槽互盲（Half-Duplex Deafness）**：
    这是 Mode 2 自主 Sidelink 最隐蔽的丢包元凶：如果传感器 A 和传感器 B 碰巧选了**同一个毫秒时隙**（哪怕它们选在不同的频域 PRB 上，根本没有频域碰撞！），由于低成本单射频收发机在发包的那 $1\text{ ms}$ 内必须切断自身接收低噪放（防本机发射烧毁），**正在发射的 A 和 B 互相彻底听不见对方在同一毫秒发出的报文**！对于周期性 SPS 预留，这会导致两台设备连续几十个周期一直“同槽互盲”丢包，必须依赖标准规定的随机资源重选计数器（Reselection Counter 归零强制换时隙）打破死锁。
2. **近远带内阻塞（In-Band Emissions, IBE）**：
    即使传感器 A 与传感器 B 分处同一时隙里相邻的两个不同频域 PRB（正交频分），如果 A 距离接收机 C 只有 $1\text{ m}$（到达功率 $-35\text{ dBm}$），而 B 距离 C 有 $150\text{ m}$（到达功率 $-98\text{ dBm}$，相差 $63\text{ dB}$），A 的功放三阶互调旁瓣与本振相位噪声（IBE 泄漏一般仅比主载波低 $25\sim 35\text{ dB}$）就会像瀑布一样灌进隔壁 B 的 PRB 里，把 B 彻底淹没！
3. **无基站盲区的同步源漂移（SyncRef 孤岛分裂）**：
    在地下矿井等既无基站（gNB）又无卫星（GNSS）授时的双盲区，终端靠竞争广播 `SL-SSB` 选举同步参考主节点（SyncRef UE）。一旦移动中的两群 AGV 各自选出不同的本地晶振主节点，当两群车在巷道交汇时，双方时隙边界错位达半个符号，会引发剧烈的跨符号互扰（ICI），必须配置严格的 `SL-SSB` 优先级层级收敛规则。
4. **主流低成本蜂窝 IoT 芯片裁剪现实**：
    务必核查模组选型手册：**现网几美元级的 NB-IoT、LTE Cat.1 bis 以及首批精简版 Rel-17 RedCap 商用模组绝大多数并未开启 PC5 Sidelink 射频与协议栈授权**（目前商用 PC5 芯片主力集中在高通/海思/联发科/宸芯的 C-V2X 与高端工业应急公专融合模组）。若仅需十米级低速免牌照传感器配对且无蜂窝级干扰协调刚需，直接板上集成一颗百美分 BLE 5.3 / IEEE 802.15.4 协处理器在 BOM 成本上远比强上蜂窝 Sidelink 划算。

## 参考文献

[1] A. Asadi, Q. Wang, and V. Mancuso, "A survey on device-to-device communication in cellular networks," *IEEE Communications Surveys & Tutorials*, vol. 16, no. 4, pp. 1801–1819, 4th Quart. 2014.
[2] M. H. C. Garcia et al., "A tutorial on 5G NR V2X communications," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 3, pp. 1972–2026, 3rd Quart. 2021.
[3] G. Fodor et al., "Design aspects of network assisted device-to-device communications," *IEEE Communications Magazine*, vol. 50, no. 3, pp. 170–177, Mar. 2012.
[4] S. Gyawali, S. Xu, Y. Qian, and R. Q. Hu, "Challenges and solutions for cellular based V2X communications," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 1, pp. 222–255, 1st Quart. 2021.
[5] 3GPP, *NR; Overall description; Stage-2* (Sidelink & UE-to-Network Relay §16), Technical Specification TS 38.300, V17.5.0, 2023.
[6] 3GPP, *Proximity-based services (ProSe) in the 5G System (5GS)*, Technical Specification TS 23.304, V17.5.0, 2023.
