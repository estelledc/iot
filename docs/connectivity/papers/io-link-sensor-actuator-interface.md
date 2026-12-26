---
schema_version: '1.0'
id: io-link-sensor-actuator-interface
title: IO-Link传感器执行器智能接口标准
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - hart-protocol-4-20ma-digital
  - ethercat-real-time-industrial
tags:
- IO-Link
- IEC 61131-9
- 智能传感器
- IODD
- 离散制造
- IO-Link Wireless
- 预测维护
---
# IO-Link传感器执行器智能接口标准

在汽车焊装、3C 精密装配与高速包装等离散制造产线上，一台机台周围往往密布数百只漫反射光电开关、电感式接近传感器、激光测距探头与气动阀岛。传统接法采用三线制 $24\,\text{V}$ PNP/NPN 开关量（DI/DO）或 $0\text{--}10\,\text{V}$ 模拟量接入 PLC，在柔性生产中暴露出四大硬伤：
1. **混线换型停机长**：同一工位切换深色与浅色包装盒时，操作工必须停机钻进护栏逐只手拧传感器灵敏度电位器；
2. **故障与过程异常真假难辨**：光电透镜蒙尘使接收光强裕量从 $300\%$ 缓慢跌至 $105\%$ 时，开关量输出依然只报 `'1'`，直到彻底遮蔽误动作导致整线急停；
3. **模拟量双重转换损耗与电磁串扰**：传感器内部 MCU 明明已有 16 位数字测量值，却要先经 DAC 转成 $0\text{--}10\,\text{V}$ 走非屏蔽线（沿途吃进变频器共模噪声），再进 PLC AI 卡做第二次 ADC 量化；
4. **备件更换易设错参数**：夜班换上一只同型号新传感器后，因漏设延时滤波或上下限阈值引发批量废品。

如果给每只几十元人民币的光电开关都塞进双网口 [EtherCAT](ethercat-real-time-industrial.md) ESC 芯片和屏蔽 RJ45/M12 D-coded 网线，体积、功耗和 BOM 成本都会翻数倍。**IO-Link（国际标准 IEC 61131-9:2022，规范原名 SDCI：Single-drop digital communication interface for small sensors and actuators）** [1][2] 专攻这“最后 $20\,\text{m}$”：完全复用传统工业传感器最廉价的**三芯非屏蔽标准电缆与 M12/M8 连接器**，通过**点对点 $24\,\text{V}$ 半双工异步串口**把双向数字过程量、非周期参数配置（ISDU）与预测性诊断事件直通到现场总线主站。

---

## 1 物理层兼容机制、唤醒脉冲与 M-Sequence 帧结构拆解

### 1.1 M12 针脚兼容与 `WURQ` 电流唤醒握手物理过程

IO-Link **不是多点现场总线，而是严格的星型点对点（Single-Drop）接口**：通常将一台 4 口或 8 口 IP67 防护等级的 **IO-Link 主站（Master）** 直接锁在机架上，主站北向走 EtherCAT / PROFINET / EtherNet/IP 回 PLC，南向每个端口用一段 **$\le 20\,\text{m}$** 的三芯（Port Class A）或五芯（Port Class B，为大功率电磁阀独立隔离提供第二路 $24\,\text{V}$ 动力电 `P24/N24`）非屏蔽电缆连接 1 只传感器或执行器 [1][2]：

```text
IO-Link Master Port (Class A, M12 A-coded)        <= 20 m 3芯非屏蔽线 (截面积 >=0.34 mm^2)       IO-Link Device (传感器)
+----------------------------------------+                                                   +--------------------------+
| Pin 1 (L+) : +24 V DC (18~30V, <=200mA)|==================================================>| L+ 传感器逻辑与光机供电  |
| Pin 3 (L-) : 0 V GND 参考地             |==================================================>| L- 参考地                |
| Pin 4 (C/Q): 双模可编程收发器           |<=================================================>| C/Q:                     |
|   - SIO 兼容态: 标准 24V DI 输入/DO 输出|   1. 上电默认 SIO 24V 开关量态 (向后兼容普通接近开关!) |  - 默认 PNP 开关量输出   |
|   - SDCI 通信态: 24V 推挽半双工 UART    |   2. 主站打入 80 us / >=500 mA 反向短路唤醒脉冲(WURQ)|  - 检出 WURQ 后切入 UART |
|   (High: L+ -2V ~ L+, Low: < 2V~8V)    |   3. 依次以 COM3(230.4k)->COM2(38.4k)->COM1(4.8k) |    回复 0xA2 握手帧锁定! |
| Pin 2 (I/Q): 辅助 DI/DO (可选四线)      |      发送测试报文自动探测锁定从站波特率!            |                          |
+----------------------------------------+                                                   +--------------------------+
```

- **高抗扰 $24\,\text{V}$ 推挽逻辑电平**：不同于 RS-232 或 $3.3\,\text{V}$ TTL，IO-Link 直接在 `C/Q` 单根线上跑 **$24\,\text{V}$ 全摆幅单端推挽脉冲**（逻辑 `'0'` 为高电平接近 $24\,\text{V}$，逻辑 `'1'` 为低电平 $< 8\,\text{V}$），无需屏蔽层与终端匹配电阻即可扛住焊装车间强电磁脉冲。
- **零跳线向后兼容（SIO vs SDCI）与 `WURQ` 唤醒电流脉冲**：IO-Link 传感器直接插到老式普通 PLC DI 卡上就能当普通 $24\,\text{V}$ PNP 光电开关用；反过来普通开关也能插到 IO-Link 主站口上用。切换秘诀在于主站主动发起的**唤醒电流请求（Wake-Up Request, `WURQ`）**：主站先测知当前 `C/Q` 被从站拉高（或拉低），随即瞬间反转极性强行输出一段持续 **$t_{\text{WU}} = 75\text{--}85\,\mu\text{s}$、峰值 $\ge 500\,\text{mA}$** 的过流脉冲！从站专用收发器芯片（如 TI TIOL111、ADI MAX14827）内部过流检测器捕获到该特定脉宽的短路特征后，立即接管引脚切入 UART 模式，等待主站依次按 **COM3（$230.4\,\text{kbps}$）$\to$ COM2（$38.4\,\text{kbps}$）$\to$ COM1（$4.8\,\text{kbps}$）** 握手建链。

### 1.2 M-Sequence 周期报文帧字节解剖与三通道时分复用

一旦进入正常循环态（`OPERATE`），通信严格遵循**主站发问、从站紧接应答**的主从轮询纪律（从站绝不擅自抢发，彻底消灭半双工冲突）。每个单字节采用 **11 bits UART 格式**（`1` 起始位 `'0'` + `8` 数据位 + `1` **偶校验位 Even Parity** + `1` 停止位 `'1'`）。一次主从往返事务称为一个 **M-Sequence** [1]：

```text
|<-------------- 主站下行请求 (Master Message) ------------->|<- t1 ->|<-------- 从站上行应答 (Device Response) -------->|<- t2 ->|
+------------+------------+-------------------+--------------+        +-------------------+--------------+------------+
| MC (1 B)   | CKT (1 B)  | Master PD (0~32B) | Master OD    |        | Device PD (0~32B) | Device OD    | CKS (1 B)  |
+------------+------------+-------------------+--------------+        +-------------------+--------------+------------+
  Bit 7: R/W   Bit7..6:     下行执行器设定值    非周期数据切片          上行传感器实时测量值  非周期参数/   Bit 7: EventFlag!
  Bit6..5:Ch   M-seq Type   (如阀岛开度/指示灯) (1 / 2 / 8 / 32B)      (如距离+反射率, 最长  诊断切片回传   Bit 6: PD Invalid
  Bit4..0:Addr Bit5..0:6位                                             单帧支持 0~32 Bytes)              Bit5..0: 6位XOR校验
               压缩XOR校验

三大逻辑数据通道在同一条 M-Sequence 内的确定性切片共生：
  1. 过程数据 (Process Data, PD): 每周期必传! 满带宽硬实时刷新 (0 ~ 32 Bytes 输入/输出)。
  2. 按需数据 (On-request Data, OD): 每周期顺带捎 1~32 Bytes 切片, 多周期拼成完整 ISDU 读写参数/IODD/设备序列号, 绝不打断 PD!
  3. 事件告警 (Events): 从站检测到“镜头污染/超温/短路”时, 只需在周期应答尾部置位 CKS.Bit7 (EventFlag=1), 诱导主站走诊断通道拉取事件码!
```

---

## 2 核心时序公式、最小循环周期与 $20\,\text{m}$ 物理上限手算账本

### 2.1 M-Sequence 最短循环周期方程与电缆寄生电容充放电极限

1. **单次 M-Sequence 最短物理周期 $T_{\text{cyc,min}}$**：
    设波特率为 $R_{\text{baud}}$（单比特时长 $T_{\text{bit}} = 1 / R_{\text{baud}}$，单字节 11 比特时长 $T_{\text{byte}} = 11 / R_{\text{baud}}$），主站下行总字节数为 $M_{\text{down}}$，从站上行总字节数为 $M_{\text{up}}$，主站字节间间隔之和为 $\Delta_{\text{M}}$，从站收完下行帧到开始推上行首比特的转向反应时间为 $t_1$（标准规定 $1\,T_{\text{bit}} \le t_1 \le 10\,T_{\text{bit}}$），从站字节间间隔之和为 $\Delta_{\text{D}}$，主站两轮周期之间的恢复与处理间隔为 $t_2$（标准要求 $t_2 \ge 3\,T_{\text{bit}}$，主站芯片调度步进通常按 $100\,\mu\text{s}$ 量化）：

    $$
    T_{\text{M-seq}} = (M_{\text{down}} + M_{\text{up}}) \cdot \frac{11}{R_{\text{baud}}} + t_1 + t_2 + \Delta_{\text{M}} + \Delta_{\text{D}}
    $$

2. **为什么非屏蔽线距离被严格锁死在 $L_{\max} = 20\,\text{m}$？**
    在最高速 **COM3（$R_{\text{baud}} = 230.4\,\text{kbps}$，$T_{\text{bit}} = 4.340\,\mu\text{s}$）** 下，为防止采样点码间串扰，脉冲上升/下降沿必须远小于 $0.25\,T_{\text{bit}} \approx 1.08\,\mu\text{s}$；同时为了控制非屏蔽线的对外辐射发射（CISPR 11 EMC 限值），IO-Link 收发器专门限制了输出驱动压摆率与最大驱动电流（典型工作驱动限流 $I_{\text{drv}} \approx 100\text{--}150\,\text{mA}$）。标准规定 $20\,\text{m}$ 线缆加两端保护 TVS 二极管的总对地寄生电容上限为 **$C_{\text{line,max}} \le 3.0\,\text{nF}$**（按普通三芯护套线 $100\text{--}120\,\text{pF/m} \times 20\,\text{m} = 2.0\text{--}2.4\,\text{nF}$ + 两端 TVS 管各 $300\,\text{pF}$ 恰好卡满 $3.0\,\text{nF}$！）。将 $3.0\,\text{nF}$ 电容充放电摆满 $\Delta V = 24\,\text{V}$ 所需的最短物理过渡时间为：

    $$
    t_{\text{edge}} = \frac{C_{\text{line}} \cdot \Delta V}{I_{\text{drv}}} = \frac{3.0 \times 10^{-9}\,\text{F} \times 24\,\text{V}}{0.10\,\text{A}} = \mathbf{0.72\,\mu\text{s}}
    $$

    一旦用户私自把电缆加长到 $50\,\text{m}$（$C_{\text{line}} \approx 6.6\,\text{nF}$），充放电沿拉宽至 **$1.58\,\mu\text{s} > 0.36\,T_{\text{bit}}$**，COM3 眼图直接闭合导致偶校验与 `CKT/CKS` 连续报错掉线！

### 2.2 不跳步手算算例：COM3 激光测距传感器 $0.4\,\text{ms}$ 周期与配方换型/备件自动恢复耗时

某锂电极片纠偏工位选用一只 **COM3（$230.4\,\text{kbps}$）** 激光位移传感器，周期上送 `2 Bytes` 位移值（`INT16`，分辨率 $1\,\mu\text{m}$），采用标准 **`TYPE_2_2` M-Sequence**（主站发 `MC + CKT` 或带写 `OD` 共 $2\text{--}3\,\text{B}$；读态下主站发 $M_{\text{down}} = 2\,\text{B}$，从站回 $2\,\text{B}$ `PD` + $1\,\text{B}$ `OD` 切片 + $1\,\text{B}$ `CKS` 共 $M_{\text{up}} = 4\,\text{B}$）。

1. **逐微秒核算单轮硬实时循环周期**：
    - 单比特时长：$T_{\text{bit}} = \frac{1}{230\,400} = \mathbf{4.3403\,\mu\text{s}}$；单字节（11 bits）时长：$T_{\text{byte}} = 11 \times 4.3403 = \mathbf{47.743\,\mu\text{s}}$；
    - 串口有效字节发射总时长（$2 + 4 = 6\,\text{Bytes}$，DMA 紧凑连发 $\Delta_{\text{M}} = \Delta_{\text{D}} = 0$）：

        $$
        T_{\text{uart}} = 6 \times 47.743\,\mu\text{s} = \mathbf{286.46\,\mu\text{s}}
        $$

    - 加上从站硬件反应时间最大值 $t_1 = 8\,T_{\text{bit}} = \mathbf{34.72\,\mu\text{s}}$ 与主站周期切换间隔 $t_2 = \mathbf{78.82\,\mu\text{s}}$：

        $$
        T_{\text{M-seq}} = 286.46 + 34.72 + 78.82 = \mathbf{400.0\,\mu\text{s}} = \mathbf{0.40\,\text{ms}} \quad (\text{刷新率高达 }\mathbf{2.5\,\text{kHz}}\text{！})
        $$

    - **对照 COM2（$38.4\,\text{kbps}$，$T_{\text{byte}} = 286.46\,\mu\text{s}$）**：同样 $6\,\text{Bytes}$ 帧光串口发送就要 $1.719\,\text{ms}$，计入 $t_1, t_2$ 后最短标准周期为 **`2.3 ms`**（相差近 $6$ 倍）。选型高速纠偏探头时必须认准 IODD 文件中的 `COM3` 与 `MinCycleTime = 0.4 ms` 标识！

2. **核算“夜班坏件盲换自动灌参（Data Storage）”与在线换型下载时间**：
    IO-Link V1.1 规定主站内置非易失 **Data Storage（DS，每端口最大备份 $2\,\text{KB}$ 参数区）**。当工人拔掉损坏传感器、插上一只同 `VendorID + DeviceID` 的全新出厂传感器时，主站自动比对 `DS_Checksum` 发现不一致，随即通过每周期 `1 Byte`（写态下 `TYPE_2_2` 主站每周期下发 $1\,\text{B}$ `OD` 切片）的 **ISDU（Indexed Service Data Unit）** 管道自动静默刷入备份的 $120\,\text{Bytes}$ 标定阈值与滤波参数：
    - 加上 ISDU 头部、索引与校验开销约 $16\,\text{Bytes}$，总计需切分为 $136$ 个周期切片；
    - 在 $0.40\,\text{ms}$ 循环周期下，整套参数自动下载并校验生效总耗时仅为：

        $$
        T_{\text{restore}} = 136 \times 0.40\,\text{ms} = \mathbf{54.4\,\text{ms}}
        $$

        全过程无需打开电脑或 IODD 配置软件，且在运行期下发新产品配方时**周期过程数据 `PD` 全程零中断照常传输**！

---

## 3 IO-Link 有线三档速率、IO-Link Wireless 与传统接口对比表

针对转盘工位、机械手末端抓手及磁悬浮滑块等无法拖链拉线的痛点，**IO-Link Wireless（IEC 61131-9 无线扩展规范 V1.1）** 在 $2.4\,\text{GHz}$ ISM 频段采用确定性 **TDMA + 频分跳频（FDMA/FHSS）**，保证在距离 $\le 10\text{--}20\,\text{m}$ 车间内以 **$5.0\,\text{ms}$** 确定性延迟与 $10^{-9}$ 级目标丢包率（3 次确定性重传内）同时连接单主站最多 **40 个无线节点（5 Track × 8 Slot）**，且上层 IODD 与 PLC 功能块与有线版 100% 兼容 [3]。

| 接口标准 | 电缆与连接器 | 传输速率 / 最短周期 | 最大距离 | 供电能力 | 核心工程优势与边界 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **传统 24V DI/DO + 0–10V** | 3 芯线（模拟须屏蔽） | 开关量 $<0.1\,\text{ms}$；模拟受滤波限 | 数十至百米 | 共享 $24\,\text{V}$ | 零协议成本；无任何诊断与远程改参能力 |
| **IO-Link COM1** | 3 芯非屏蔽，M8/M12 | $4.8\,\text{kbps}$ / 典型周期 $\ge 18\,\text{ms}$ | **$\le 20\,\text{m}$** | Port A $\le 200\,\text{mA}$ | 早期极简低功耗开关（新设计已较少采用） |
| **IO-Link COM2** | 3 芯/5 芯非屏蔽，M12 | $38.4\,\text{kbps}$ / 典型周期 **$2.3\,\text{ms}$** | **$\le 20\,\text{m}$** | Port B 独立动力电可达数 A | 主流压力/温度/流量/超声波传感器与气动阀岛 |
| **IO-Link COM3** | 3 芯/5 芯非屏蔽，M12 | **$230.4\,\text{kbps}$** / 最短周期 **$0.4\,\text{ms}$** | **$\le 20\,\text{m}$** | 同上 | 高速激光测距、色彩传感器、RFID 读写头、智能夹爪 |
| **IO-Link Wireless** | $2.4\,\text{GHz}$ GFSK 空口（无通信线） | 空口 $1\,\text{Mbps}$ / 确定性周期 **$5.0\,\text{ms}$** | $10\text{--}20\,\text{m}$ | 电池或滑环/无线感应供电 | 旋转分度盘、机器人快换盘（Tool Changer）免滑环磨损 |

---

## 4 真实失效边界与工程踩坑点

1. **把“主站端口 $0.4\,\text{ms}$ 周期”误当成“PLC 到传感器端到端 $0.4\,\text{ms}$ 闭环”**：IO-Link 与上位 EtherCAT/PROFINET 总线之间是**异步双周期解耦**的！信号要经历“传感器内部采样滤波（$0.5\text{--}2\,\text{ms}$）$\to$ IO-Link 串口 M-sequence 传输（$0.4\text{--}2.3\,\text{ms}$）$\to$ IO-Link 主站 MCU 拼包缓冲（$0.5\text{--}1\,\text{ms}$）$\to$ 上位 PLC 总线扫描周期（$1\text{--}4\,\text{ms}$）”，端到端总延迟通常在 **$2.5\text{--}8\,\text{ms}$** 且无法像 EtherCAT DC 那样实现百纳秒级硬件锁相采样。因此，**高速色标飞拍锁存或探针触发（Touch Probe）绝不能走 IO-Link UART 帧**——正确做法是利用四线制传感器的 **`Pin 2` 硬开关量直通脚**直接进 EtherCAT 高速微秒锁存端子，而 `Pin 4 (C/Q)` 只跑 IO-Link 传光强裕量与远程阈值配置！
2. **Port Class A 与 Class B 供电混插烧毁或急停不断电**：Port Class A 端口的 `Pin 1/3 (L+/L-)` 最大持续供电电流通常限制在 **$200\,\text{mA}$**（部分增强型主站支持 $500\,\text{mA}$），且在安全门打开触发安全急停（STO）切断动力电源时不能断掉传感器逻辑电（否则重新上电唤醒握手要丢百毫秒诊断）。大电流气动阀岛或步进执行器**必须接 Port Class B 五芯端口**：`Pin 1/3` 供不断电的传感器与芯片逻辑，**`Pin 2/5 (P24/N24)` 经安全继电器独立供电磁阀线圈动力电且两者参考地电气隔离**——若用错普通四芯 A 型线强接 B 型阀岛，轻则过流保护锁死端口，重则旁路掉安全急停回路！
3. **TVS 浪涌保护管选型过大吃掉 COM3 眼图**：部分自研 IO-Link 从站工程师为追求高 ESD/浪涌等级，在 `C/Q` 引脚对地并联了寄生电容高达 $1.5\text{--}2.5\,\text{nF}$ 的大功率普通电源 SMBJ24A TVS 管，单颗管子就吃光了整条 $20\,\text{m}$ 电缆的电容预算（规范要求从站内部对地总电容 **$\le 500\,\text{pF}$**！），导致接 $3\,\text{m}$ 短线在实验室能通 COM3，一上车间接 $18\,\text{m}$ 拖链电缆立刻降级甚至断联。

---

## 参考文献

1. IO-Link Community, *IO-Link Interface and System Specification*, Version 1.1.3, June 2019 (Version 1.1.4, 2024).
2. IEC, *Programmable controllers — Part 9: Single-drop digital communication interface for small sensors and actuators (SDCI)*, IEC 61131-9:2022, Edition 2.0, International Electrotechnical Commission, 2022.
3. IO-Link Community, *IO-Link Wireless System Extensions — Specification*, Version 1.1, Mar. 2021.
4. IO-Link Community, *IODD (IO Device Description) Specification*, Version 1.1.2, 2020.
5. Texas Instruments, *TIOL111 / TIOL112 IO-Link Device Transceiver Data Sheet & Surge/EMC Protection Design Guide (SLAA889)*, 2021.
