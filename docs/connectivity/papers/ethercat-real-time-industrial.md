---
schema_version: '1.0'
id: ethercat-real-time-industrial
title: EtherCAT 实时工业以太网在 IoT 中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - ethernet-industrial-iot-tsn
  - deterministic-networking-detnet
tags:
  - EtherCAT
  - 飞读飞写
  - 分布式时钟
  - 运动控制
  - CoE
  - FSoE
  - 工业以太网
---
# EtherCAT 实时工业以太网在 IoT 中的应用

在半导体晶圆键合机、锂电池卷绕机与多关节工业机器人等高速运动控制场景中，50 至 100 个伺服驱动器需要以 **$100\text{--}250\,\mu\text{s}$** 的固定周期同步交换位置、速度与转矩指令，且轴间采样时刻偏差必须压在 **$< 100\,\text{ns}$** 以内。若直接采用标准交换式百兆以太网（100BASE-TX + IEEE 802.1D 存储转发交换机），系统会在两个物理环节直接崩溃：
1. **最小帧长填充导致的有效带宽坍塌**：单个伺服轴每周期仅需 $12\,\text{Bytes}$ 控制字与目标位置，但标准以太网要求二层帧长至少 $64\,\text{Bytes}$（计入 $8\,\text{B}$ 前导码与 $12\,\text{B}$ 帧间隙共占线路 $84\,\text{Bytes}$），有效载荷利用率低至 $12 / 84 = \mathbf{14.3\%}$；主站轮询 50 个轴需收发 100 个独立短帧，单靠线速串行化就耗去 $100 \times 84 \times 80\,\text{ns} = 672\,\mu\text{s}$。
2. **多级存储转发延迟与排队抖动**：普通交换机必须收齐整帧并校验 FCS 后才查表转发，每跳引入 $10\text{--}30\,\mu\text{s}$ 延迟；一旦混入任何 TCP 背景探测帧，排队抖动会放大至百微秒级，直接引发多轴插补轨迹畸变与机械共振。

**EtherCAT（Ethernet for Control Automation Technology，IEC 61158 Type 12 / IEC 61784-2 CPF 12）** [1][2] 保留标准 IEEE 802.3 百兆/千兆物理层，彻底废除从站间的交换机与逐站单播短帧，改用**单帧多子报文聚合 + 从站专用硬件飞读飞写（Processing-on-the-Fly）+ 硬件分布式时钟（Distributed Clocks, DC）**，将百兆线缆压榨出超过 $90\%$ 的过程数据有效利用率与亚微秒级同步抖动。

---

## 1 协议帧结构与飞读飞写（On-the-Fly）硬件流水线

### 1.1 EtherCAT 以太网帧与子报文（Datagram）字节拆解

EtherCAT 直接封装在标准 IEEE 802.3 以太网二层帧内，使用专用以太网类型 **`EtherType = 0x88A4`**（也可封装于 UDP/IP 端口 `0x88A4` 用于跨子网非硬实时路由，但硬实时闭环一律走原生二层帧）[1]。单帧内部可串联多个面向不同逻辑地址或物理从站的**子报文（EtherCAT Datagram）**：

```text
+-----------------------------------------------------------------------------------+
| 标准 IEEE 802.3 以太网物理与二层外壳 (共 38 Bytes 线路开销)                         |
| Preamble+SFD (8B) | Dest MAC (6B) | Src MAC (6B) | EtherType=0x88A4 (2B)          |
|                   |=====> [ EtherCAT Frame Payload: 46 ~ 1500 Bytes ] <=====|     |
|                                                  | FCS (4B) | IFG (12B)           |
+-----------------------------------------------------------------------------------+
                                   |
                                   v
+------------------------+----------------------------------------------------------+
| EtherCAT Frame Header  |  Datagram 1  |  Datagram 2  |  ...  |  Datagram K        |
| (2 Bytes)              |  (12 + N1 B) |  (12 + N2 B) |       |  (12 + NK B)       |
+------------------------+----------------------------------------------------------+
  Bits 0..10 : Length (后续所有子报文总字节数)
  Bit  11    : Reserved (0)
  Bits 12..15: Type (0x1 = EtherCAT DLPDU 过程数据控制帧)

单个子报文 (EtherCAT Datagram) 字节级解剖：
+--------+--------+------------------+-------------+---------+---------------+---------+
| Cmd    | Idx    | Address          | Len/R/C/M   | IRQ     | Data          | WKC     |
| (1 B)  | (1 B)  | (4 B)            | (2 B)       | (2 B)   | (N Bytes)     | (2 B)   |
+--------+--------+------------------+-------------+---------+---------------+---------+
  - Cmd (寻址与读写命令码):
      APRD/APWR (自增物理位置读写, 用于拓扑扫描)
      FPRD/FPWR (配置站点别名地址读写)
      BRD/BWR   (广播读写)
      LRD/LWR/LRW (32 位逻辑空间读/写/原位读写交换 —— 周期过程数据主力指令!)
      ARMW/FRMW (自增/配置地址读并多写 —— 分布式时钟 DC 锁相主力指令!)
  - Idx: 主站事务索引号 (防丢帧/重放核对)
  - Address: 物理寻址时为 [16-bit Slave Addr + 16-bit ESC Offset]; 逻辑寻址时为 32-bit 逻辑地址
  - Len/R/C/M: 低 11 bits 为 Data 字节长度 N; Bit 14 = C (环路端口状态); Bit 15 = M (1=后续仍有子报文)
  - IRQ: 从站事件中断掩码汇总
  - Data: 长度 N 字节的过程载荷 (LRW 模式下主站填下行输出值, 从站飞过时原位替换为上行输入值)
  - WKC (Working Counter, 工作计数器): 初值由主站置 0; 每有一个从站成功执行读/写, 硬件自动累加 WKC!
```

### 1.2 从站控制器（ESC）内部的 FMMU 与 SyncManager 机制

普通 MCU 内置的标准以太网 MAC 采用 DMA 收完整个帧并校验 FCS 后才触发接收中断，**物理上无法实现飞读飞写**。因此每个 EtherCAT 从站必须配备专用硬件 **ESC（EtherCAT Slave Controller，如 Beckhoff ET1100、Microchip LAN9252/9253 或 FPGA IP 核）**，其内部信号流如下：

```text
           前级从站 / 主站                                       后级从站
          ================                                    ============
Port 0 RX ---> [ PHY ] ---> (MII 25MHz x 4bit) --->+
                                                   |
               +-----------------------------------+
               v
     [ ESC 硬件比特流解析与 FMMU 地址映射流水线 (延迟 ~0.35 - 0.85 us) ]
       |-- 1. 识别 LRW 32-bit 逻辑地址命中本从站 FMMU 窗口:
       |      当场从比特流拷走 Master 下行指令 -> 写入 SyncManager 3缓冲区
       |      同时将 SyncManager 2 已锁存的本地传感器反馈原位覆盖进同一比特槽!
       |-- 2. 在子报文尾部将 WKC 自动加 3 (读成功 +1, 写成功 +2 => LRW 合计 +3)
       |-- 3. 重新计算以太网尾部 32-bit CRC (FCS) 并透明推向下一端口
               |
               +---> Port 1 TX ---> [ PHY ] ------------------> 下游从站 Port 0 RX
                                                                       |
Port 0 TX <--- [ PHY ] <--- ESC 返回直通环回路径 <--- Port 1 RX <------+ (最末站内部自环折返)
```

- **FMMU（Fieldbus Memory Management Unit，现场总线内存管理单元）**：类似 CPU 的硬件 MMU，以**比特（bit）级粒度**将主站连续编址的 $4\,\text{GB}$ 全局逻辑地址空间映射到本从站 ESC 本地物理寄存器。例如 50 个单比特光电开关分属不同工位，FMMU 可将它们拼进同一个 `LRW` 子报文的连续 $7\,\text{Bytes}$ 内，彻底消灭字节对齐浪费。
- **SyncManager（同步管理器三缓冲防撕裂机制）**：ESC 线速读写内存与从站本地 MCU（通过 SPI 或并行 PDI 总线访问 ESC）完全异步。若双方同时读写同一块 RAM，会出现“高字节是新周期位置、低字节是旧周期位置”的数据撕裂（Data Tearing）。SyncManager 硬件维护 **3 块交替切换的物理缓冲区**，确保 ESC 飞写总能拿到空闲写缓冲，而本地伺服 DSP 永远读取最近一次完整校验通过的一致快照。
- **WKC（工作计数器）零开销故障定位**：以 `LRW` 命令控制 $N=50$ 台伺服驱动器为例，每台从站成功提取下行指令（$+1$）并塞入上行反馈（$+2$），会使子报文尾部的 `WKC` 递增 $3$。主站收回帧后只需检查 `WKC == 150`（$50 \times 3$）即可在单周期内确认全部 50 台驱动器读写完好；一旦某台驱动器掉电或状态机退出 `OP`（Operational）态，`WKC` 立即变为 $147$，主站当场触发安全停机并启动诊断读。

---

## 2 分布式时钟（DC）同步机制与微秒级周期手算账本

### 2.1 分布式时钟（Distributed Clocks）传播延迟标定与锁相

多轴联动的瓶颈不仅在于帧发得快，更在于第 1 号从站与第 50 号从站收到同一帧的物理时刻相差数十微秒。EtherCAT DC 机制将**拓扑中第一个支持 DC 的从站选为参考时钟（Reference Clock）**（主站本身也被驯服至该参考时钟，从而彻底免疫主站工控机操作系统 PCIe/中断抖动）[1]：
1. **逐端口往返传播延迟测量**：主站周期广播写端口时间戳寄存器 `0x0900`。由于逻辑环路中每一帧在“去程”经过从站 $k$ 的 Port 0（记本地时刻 $t_{k,0}$），在“回程”从下游折返经过 Port 1（记本地时刻 $t_{k,1}$），主站收集各端口时间戳树后，即可精确解算每段网线加 PHY 的单向传输延迟 $T_{\text{offset},k}$。
2. **`ARMW` 在线漂移补偿**：每个实时周期内，主站发送一条 `ARMW`（Auto-increment Physical Read Multiple Write）子报文：第 1 台参考从站将自身 $64\text{-bit}$ 纳秒时钟读入报文数据区，后续第 $2 \sim N$ 台从站在报文飞过时读取该参考时间，加上预标定的传输延迟补偿，驱动片内数字锁相环（PLL）微调本地计数器步进。
3. **`SYNC0 / SYNC1` 硬件中断统一触发**：所有从站收到数据后**绝不立刻执行动作**，而是等待各自校准后的本地 DC 时钟共同走到预设绝对时刻 $T_{\text{act}}$，同时产生硬件 `SYNC0` 脉冲锁存编码器并更新 PWM 占空比，实测全网轴间同步抖动 **$\lvert \Delta t_{\text{DC}} \rvert < 20\text{--}50\,\text{ns}$**。

### 2.2 不跳步手算算例：50 轴伺服 + 10 块背板 I/O 的 $125\,\mu\text{s}$ 循环周期账本

现设计一条锂电涂布卷绕产线：1 台工控机主站连接 **10 块 EBUS 背板高速数字/模拟 I/O 模块**（共占 $32\,\text{Bytes}$ 过程数据）与 **50 台 100BASE-TX 伺服驱动器**（每轴采用 `CoE` CIA 402 周期同步位置模式 CSP：下行控制字 $2\,\text{B}$ + 目标位置 $4\,\text{B}$ + 速度前馈 $4\,\text{B}$ + 转矩偏置 $2\,\text{B} = 12\,\text{Bytes}$；上行状态字 $2\,\text{B}$ + 实际位置 $4\,\text{B}$ + 实际速度 $4\,\text{B}$ + 跟随误差 $2\,\text{B} = 12\,\text{Bytes}$）。线缆总长 $L_{\text{cable}} = 80\,\text{m}$（Cat5e 双绞线传播速度 $v_p = 2.0 \times 10^8\,\text{m/s}$）。

我们来严格核算主站能否跑通 **$T_{\text{target}} = 125\,\mu\text{s}$（$8\,\text{kHz}$）** 硬实时控制周期：

1. **计算单帧线路总字节数 $B_{\text{wire}}$（利用 `LRW` 原位交换省半带宽）**：
    - 若不用 `LRW` 而分开用 `LWR` + `LRD`，50 轴需 $50 \times (12 + 12) = 1200\,\text{B}$；采用 **`LRW` 原位读写交换**后，每个轴的下行 $12\,\text{B}$ 与上行 $12\,\text{B}$ 复用同一段 $12\,\text{B}$ 报文载荷槽，总过程载荷仅需：

        $$
        N_{\text{PDO}} = 50 \times 12 + 32 = \mathbf{632\,\text{Bytes}}
        $$

    - 整帧结构装配：
    - 以太网物理层前导码/SFD（$8\,\text{B}$）+ 二层 MAC 头与 `0x88A4`（$14\,\text{B}$）+ EtherCAT 帧头（$2\,\text{B}$）= $24\,\text{B}$；
    - 子报文 1（`LRW` 全网过程数据）：$10\,\text{B}$ 头 + $632\,\text{B}$ 数据 + $2\,\text{B}$ WKC = $644\,\text{B}$；
    - 子报文 2（`ARMW` 64-bit DC 时钟同步）：$10\,\text{B}$ 头 + $8\,\text{B}$ 时间戳 + $2\,\text{B}$ WKC = $20\,\text{B}$；
    - 子报文 3（`BRD` 从站 AL 状态寄存器轮询）：$10\,\text{B}$ 头 + $2\,\text{B}$ 状态 + $2\,\text{B}$ WKC = $14\,\text{B}$；
    - 以太网尾部 FCS（$4\,\text{B}$）+ 帧间最小间隔 IFG（$12\,\text{B}$）= $16\,\text{B}$。
    - **线路总长**：

        $$
        B_{\text{wire}} = 24 + 644 + 20 + 14 + 16 = \mathbf{718\,\text{Bytes}} \quad (\text{二层帧长 }698\,\text{B} < 1518\,\text{B}\text{ MTU，单帧搞定！})
        $$

    - **过程数据有效载荷占比**：$632 / 718 = \mathbf{88.02\%}$。

2. **计算百兆物理层串行发送时长 $T_{\text{tx}}$**：
    在 $100\,\text{Mbps}$ 线速（每比特 $10\,\text{ns}$，每字节 $80\,\text{ns}$）下，主站网卡从吐出第 1 比特到吐完最后 1 比特耗时：

    $$
    T_{\text{tx}} = 718 \times 80\,\text{ns} = \mathbf{57.44\,\mu\text{s}}
    $$

3. **计算全环路硬件飞读飞写与线缆往返传播延迟 $T_{\text{prop}}$**：
    由于去程与回程与发送流水线重叠，整个帧的**最后 1 比特**返回主站 RX 端口的时刻等于 $T_{\text{tx}} + T_{\text{prop}}$：
    - 10 块 EBUS 背板 LVDS 模块往返硬件延迟：单块去程 $0.08\,\mu\text{s}$ + 回程 $0.06\,\mu\text{s} = 0.14\,\mu\text{s} \implies 10 \times 0.14 = \mathbf{1.40\,\mu\text{s}}$；
    - 50 台 100BASE-TX 伺服驱动器（采用工业低延迟 PHY 如 TI DP83826E + ET1100 ESC，MII 接口单站去程转发延迟 $t_{\text{fwd}} = 0.42\,\mu\text{s}$，回程直通延迟 $t_{\text{ret}} = 0.38\,\mu\text{s}$，往返合计 $0.80\,\mu\text{s}$/站）：

        $$
        T_{\text{ESC,50}} = 50 \times (0.42 + 0.38)\,\mu\text{s} = \mathbf{40.00\,\mu\text{s}}
        $$

    - $80\,\text{m}$ 双绞线往返光速延迟：

        $$
        T_{\text{wire}} = \frac{2 \times 80\,\text{m}}{2.0 \times 10^8\,\text{m/s}} = \mathbf{0.80\,\mu\text{s}}
        $$

    - **硬件环路总传播延迟**：$T_{\text{prop}} = 1.40 + 40.00 + 0.80 = \mathbf{42.20\,\mu\text{s}}$。

4. **全周期闭环时间账本汇总**：
    - 第 $0\,\mu\text{s}$ 主站网卡开始发帧 $\to$ 第 $42.20\,\mu\text{s}$ 首比特已绕完 60 个从站回到主站 RX $\to$ 第 $57.44 + 42.20 = \mathbf{99.64\,\mu\text{s}}$ 整帧最后 1 比特收齐并完成 DMA 入内存！
    - 留给主站实时内核（如 Linux `PREEMPT_RT` + IgH EtherLab 或 TwinCAT 实时核）做插补轨迹解算与组下一帧的时间裕度为：

        $$
        T_{\text{margin}} = 125.00 - 99.64 = \mathbf{25.36\,\mu\text{s}}
        $$

    - 在现代 x86 工控机（单核隔离 `isolcpus` + 轮询式网卡驱动免中断开销）上，50 轴三次样条插补与 PDO 拷贝仅需 $8\text{--}12\,\mu\text{s}$，**$125\,\mu\text{s}$ 周期完全确定性收敛**（若升级至 `EtherCAT G` $1\,\text{Gbps}$ 物理层，$T_{\text{tx}}$ 缩至 $5.74\,\mu\text{s}$，同规模周期可进一步压至 $62.5\,\mu\text{s}$ 以内）。

---

## 3 应用层邮箱协议、功能安全（FSoE）与工业以太网横向对比

EtherCAT 在数据链路层之上定义了非周期**邮箱（Mailbox）通道**与多种应用层行规 [1][3]：
- **CoE（CANopen over EtherCAT，IEC 61158-6-12）**：继承 CiA 301 对象字典（Object Dictionary）与 CiA 402 伺服驱动状态机；启动阶段通过邮箱 `SDO` 配置 PDO 映射表，运行期完全走零协议头开销的周期 `PDO`。
- **EoE（Ethernet over EtherCAT）**：把标准 TCP/IP 以太网帧切片塞入空闲邮箱时隙隧道传输，使工程师能通过同一根网线访问伺服驱动器内置的 Web 示波器（**严禁**高流量持续抓包以免挤占 SDO 诊断带宽）。
- **FSoE（Safety over EtherCAT，IEC 61784-3-12）**：遵循“黑色通道（Black Channel）”原则，在普通周期 PDO 内嵌入独立 **16-bit 安全 CRC + 安全序列号 + 主从双向安全看门狗**，不依赖底层交换芯片安全认证即可达到 **IEC 61508 SIL 3 / ISO 13849-1 PL e** 功能安全等级 [3]。

| 核心技术指标 | EtherCAT (IEC 61158 Type 12) | PROFINET IRT (Type 10) | EtherNet/IP + CIP Sync | IEEE 802.1 TSN (Qbv+Qbu+AS) |
| :--- | :--- | :--- | :--- | :--- |
| **物理层与速率** | 100BASE-TX / EBUS（G 版支持 1G/10G） | 100BASE-TX（专用 IRT ASIC 交换） | 100M / 1G 标准交换以太网 | 100M / 1G / 10G 标准 IEEE 802.3 |
| **帧处理机制** | **单帧多站硬件飞读飞写（On-the-Fly）** | 时隙硬件直通交换（Cut-Through） | 标准交换机存储转发 + UDP 单播/多播 | 硬件门控时隙调度（TAS）+ 帧抢占 |
| **典型最短控制周期** | **$31.25\text{--}125\,\mu\text{s}$** | $250\,\mu\text{s}\text{--}1\,\text{ms}$ | $1\text{--}4\,\text{ms}$ | $125\,\mu\text{s}\text{--}1\,\text{ms}$ |
| **全网时钟同步抖动** | **DC 硬件锁相 $< 20\text{--}50\,\text{ns}$** | PTCP 硬件同步 $< 100\,\text{ns}$ | IEEE 1588 PTP $< 200\,\text{ns}\text{--}1\,\mu\text{s}$ | IEEE 802.1AS-2020 $< 100\,\text{ns}$ |
| **短载荷带宽效率** | **$85\%\text{--}92\%$（多站共享一帧头）** | 中（每站或分组独立帧开销） | 低（每设备独立 IP/UDP/以太网头） | 中（依赖应用层聚合或 OPC UA UADP） |
| **IT/OT 同缆混跑能力** | 弱（IT 流量必须经主站 EoE 切片代理） | 中（周期分为 IRT 保留区与 NRT 开放区） | 强（原生标准 TCP/UDP，但实时性弱） | **极强（标准多队列门控原生融合）** |

（关于 TSN 门控与帧抢占的延迟上界证明，参见姊妹篇 [ethernet-industrial-iot-tsn](ethernet-industrial-iot-tsn.md)。）

---

## 4 IIoT 边缘网关集成架构与工程失效边界

### 4.1 硬实时控制环与北向 IoT 数据解耦架构

将 EtherCAT 接入工业物联网（IIoT）云平台时，**严禁将云端采集代理或外部交换机直接串入 EtherCAT 实时物理环路**。规范架构采用双网口工控机（IPC）分层隔离：
- **南向硬实时网卡（NIC 1）**：运行无协议栈干扰的专用轮询驱动（如 Intel `i210` + IgH / TwinCAT 实时驱动），独占绑定隔离 CPU 核心，执行 $125\,\mu\text{s}$ 运动控制闭环；
- **片内无锁环形缓冲区（Lock-Free Ring Buffer）**：实时核每周期将过程数据与 `WKC`、DC 偏差、伺服电流峰值拷入共享内存无锁队列，耗时 $< 200\,\text{ns}$；
- **北向非实时网卡（NIC 2）**：运行于普通 Linux 用户态，对 $8\,\text{kHz}$ 原始电流/跟随误差波形提取有效值（RMS）、频域特征或降采样至 $10\text{--}100\,\text{Hz}$，再经 [OPC UA PubSub / MQTT](opc-ua-pubsub-mqtt-integration.md) 安全上云。

### 4.2 真实工程失效边界与排障要点

1. **x86 主站 BIOS SMI（系统管理中断）击穿 $125\,\mu\text{s}$ 周期**：商用主板若未关闭 USB Legacy Support、CPU C-States 动态降频或电源管理，BIOS 固件会周期性触发不可屏蔽的 **SMI 中断**，直接冻结 CPU 长达 $30\text{--}150\,\mu\text{s}$（连实时内核 `PREEMPT_RT` 都无法拦截！），导致主站发帧错失从站 DC `SYNC0` 锁存窗口，从站报 `0x001A Synchronization Error` 集体掉出 `OP` 态。**对策**：上机必跑 `cyclictest` + `hwlatdetector` 连续压测 24 小时，要求最大硬件延迟尖峰 $< 10\,\mu\text{s}$。
2. **劣质非工业 PHY 引入百纳秒级弹性缓冲抖动**：部分消费级百兆 PHY 内部接收弹性缓冲（Elasticity Buffer）延迟随上电相位随机跳变 $40\text{--}120\,\text{ns}$，且断链检测慢于 $10\,\text{ms}$，导致环网冗余（Cable Redundancy，主站双网口首尾闭环）在断线瞬间的自动折返切换超时丢帧。从站硬件选型必须严格遵循 ETG PHY Selection Guide 清单。
3. **机柜大功率变频器共模干扰打碎 FCS 导致 WKC 跳零**：伺服动力线与未接地的非屏蔽网线并行敷设时，$dv/dt > 10\,\text{kV}/\mu\text{s}$ 的 IGBT 开关噪声耦合进双绞线；由于 EtherCAT 全网共享**同一个以太网帧**，任何一站网线产生 1 个比特翻转都会使后续所有站或主站 FCS 校验失败整帧作废。**排障利器**：读取各从站 ESC 寄存器 `0x0300–0x030D`（各端口 `RX Error Counter` 与 `Forwarded RX Error Counter`）——**第一个出现本地 `RX Error` 激增而上游 `Forwarded Error` 为 0 的端口，就是精确的故障网线或接地不良节点**！

---

## 参考文献

1. IEC, *Industrial communication networks — Fieldbus specifications — Part 4-12: Data-link layer protocol specification — Type 12 elements (IEC 61158-4-12:2019) & Part 6-12: Application layer protocol specification — Type 12 elements (IEC 61158-6-12:2019)*, International Electrotechnical Commission, 2019.
2. EtherCAT Technology Group (ETG), *ETG.1000 Series: EtherCAT Specification — Part 3: Data Link Layer Services, Part 4: Data Link Layer Protocol, Part 6: Application Layer Protocol*, V1.0.4, 2022.
3. IEC, *Industrial communication networks — Profiles — Part 3-12: Functional safety fieldbuses — Additional specifications for CPF 12 (FSoE)*, IEC 61784-3-12:2021, 2021.
4. G. Prytz, "A performance analysis of EtherCAT and PROFINET IRT," in *Proc. IEEE International Conference on Emerging Technologies and Factory Automation (ETFA)*, Hamburg, Germany, Sept. 2008, pp. 408–415.
5. I. Cena, S. Scanzio, A. Valenzano, and C. Zunino, "Evaluation of the real-time properties of open-source EtherCAT masters," in *Proc. IEEE International Workshop on Factory Communication Systems (WFCS)*, Nancy, France, May 2010, pp. 105–114.
6. Beckhoff Automation, *ET1100 EtherCAT Slave Controller Hardware Data Sheet — Section II: Register Description & Distributed Clocks*, Version 2.2, 2021.
