---
schema_version: '1.0'
id: hart-protocol-4-20ma-digital
title: HART协议4-20mA叠加数字通信
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - io-link-sensor-actuator-interface
tags:
- HART
- 4-20mA
- FSK
- WirelessHART
- HART-IP
- 过程自动化
- 预测维护
---
# HART协议4-20mA叠加数字通信

在炼油、化工、制药与火电厂的过程控制现场，两线制 **`4–20 mA` 模拟电流环**之所以统治半个多世纪，是因为串联闭合回路中电流处处相等（不受数百米导线欧姆压降影响），且活零点 **`4 mA`（对应 $0\%$ 量程）** 能与 **`0 mA` 断线故障**及 **NAMUR NE 43 超量程告警（$< 3.6\,\text{mA}$ 或 $> 21.0\,\text{mA}$）** 在硬件上一眼区分。然而纯模拟环存在致命盲区：**两根铜线只能传 1 个过程变量（PV）**——科里奥利质量流量计内部同时测出了质量流量、介质密度与管体温度，阀门定位器内部已经检出了阀杆静摩擦力爬升与气室微漏，却因模拟通道塞不下而沦为哑巴信息；仪表改量程或零点漂移校准更是逼迫维护人员开防爆作业票爬上数十米塔器手拧按键。

如果直接拆掉 `4–20 mA` 换装全数字总线，不仅要停产重做安全仪表系统（SIS / SIL 2–3）回路认证，还要更换全厂 DCS 模拟量输入（AI）卡件。**HART（Highway Addressable Remote Transducer，IEC 61158 Type 20）** [1][2] 给出了零停产兼容解法：保留 `4–20 mA` 直流或准直流（带宽 $< 25\,\text{Hz}$）承载毫秒级实时主控信号，同时在同一对导线上**频分叠加均值为零的 Bell 202 连续相位频移键控（CPFSK）交流数字信号**，在不惊动既有 DCS 控制回路的前提下开辟出双向多变量与预测性维护通道。

---

## 1 模拟/数字频分叠加电路与 HART 帧结构拆解

### 1.1 两线制回路阻抗约束与频域解耦信号链

HART 物理层规范（**`HCF_SPEC-54`**）[2] 采用 **Bell 202 CPFSK** 调制，波特率固定为 **$1200\,\text{bps}$**：
- **逻辑 `'1'`（Mark）**：正弦频率 $f_1 = 1200\,\text{Hz} \pm 1\%$；
- **逻辑 `'0'`（Space）**：正弦频率 $f_0 = 2200\,\text{Hz} \pm 1\%$（相位连续切换以压制高频旁瓣串扰）；
- **主从非对称激励方式**：现场从站（两线制变送器）内部通过动态微调自身取电阱电流产生 **$\pm 0.5\,\text{mA}$（即 $1.0\,\text{mA}_{\text{pp}}$，规范容差 $0.8\text{--}1.2\,\text{mA}_{\text{pp}}$）** 的交流电流调制；主站（DCS 卡件或并联手操器）则通过隔直电容向回路注入 **$400\text{--}800\,\text{mV}_{\text{pp}}$（标称 $500\,\text{mV}_{\text{pp}}$）** 的电压源调制。

```text
[ 现场危险区 (Zone 0/1) ]              屏蔽双绞线 (R_wire, C_cable)          [ 控制室安全区 (机柜间) ]
+--------------------------+                                               +-----------------------------------+
| 智能压力/温度变送器 (从站) |======(+)============================(+)======>| 安全栅 (Z_barrier)                |
|  - 最小端电压 V_min=12V  |                |                              |  (注意: 必须为 HART 透明型高交流阻抗!)|
|  - DC 恒流阱: 4 ~ 20 mA  |            [C_cable]                          +-----------------+-----------------+
|  - FSK 电流源: +-0.5 mA  |                |                                                |
|  - 隔直带通接收解调器     |<=====(-)============================(-)=======+---[ R_sense = 250 Ohm ]---+
+--------------------------+                                                |        |                  |
                                                                            |        v (1.0 ~ 5.0 V DC) |
  频域严格正交分离：                                                        |   [25 Hz 低通滤波器]      |
  - 4-20 mA 过程变化频谱: DC ~ 25 Hz  ---> 经低通进 DCS AI ADC (FSK 积分均值=0!) |   [DCS 16-bit AI ADC]     |
  - HART CPFSK 信号频谱: 900 ~ 2500 Hz -> 经隔直带通进 HART Modem (1200/2200Hz) |                           |
                                                                           (-)  [C_couple] + [900-2500Hz BPF]
                                                                            +-------[ HART FSK Modem ]--+
                                                                                  (手持通讯器 / HART 多路采集器)
```

**为什么回路中必须串联至少 $230\,\Omega$（工程标配 $250\,\Omega$）的采样负载电阻？**
从站发出的信号是**交流电流源 $\Delta I = 1.0\,\text{mA}_{\text{pp}}$**。如果控制室只接了一台零内阻的 $24\,\text{V}$ 理想稳压电源而未串负载电阻，交流电流流过电源极低的内阻（$< 1\,\Omega$）产生的电压纹波不足 $1\,\text{mV}$，并联在导线上的手操器或采集器根本听不到任何信号！规范强制要求在 $500\text{--}10\,000\,\text{Hz}$ 频段内，电源与安全栅加采样电阻呈现的**回路交流负载总阻抗必须落在 $230\,\Omega \le \lvert Z_{\text{load}} \rvert \le 600\,\Omega$** 区间——在标准 $250\,\Omega$ 采样电阻上，$1.0\,\text{mA}_{\text{pp}}$ 恰好转换出 **$250\,\text{mV}_{\text{pp}}$** 的清晰电压摆幅（远高于 HART 接收机规定的 **$120\,\text{mV}_{\text{pp}}$ 最小灵敏度门限**与 $80\,\text{mV}_{\text{pp}}$ 静默门限）。

### 1.2 数据链路层帧结构（`HCF_SPEC-81`）字节拆解

每个字节按标准异步串口 **11 bits/Byte** 发送（`1` 起始位 `'0'` + `8` 数据位 LSB 在前 + `1` **奇校验位 Odd Parity** + `1` 停止位 `'1'`），净字节速率为 $1200 / 11 = \mathbf{109.09\,\text{Bytes/s}}$（每字节耗时 **$9.167\,\text{ms}$**）。HART 5/6/7 统一采用如下长帧格式 [1]：

```text
+------------+-----------+---------------+------------+---------+-----------+---------------+------------+----------+
| Preamble   | Delimiter | Long Address  | Expansion  | Command | ByteCount | Response/Stat | Data       | CheckByte|
| (5 ~ 20 B) |   (1 B)   |    (5 B)      | (0 ~ 3 B)  |  (1 B)  |   (1 B)   | (仅从站应答 2B)| (0 ~ 253B) |  (1 B)   |
+------------+-----------+---------------+------------+---------+-----------+---------------+------------+----------+
  0xFF...0xFF  0x82(STX)  Bit39: MasterID              0~30:通用  后续Status  1B CommStatus   IEEE 754    从 Delimiter
  锁相与载波检测 0x86(ACK)  Bit38: BurstFlag             32~126:常规 +Data总长  1B DevStatus    单精度浮点   到 Data 末尾
               0x81(BACK) 低38b: 厂商+设备唯一ID        128~253:专有           (NAMUR NE 107)  PV/SV/TV/QV 逐字节纵向XOR!
```

- **双主站令牌仲裁（Primary Master + Secondary Master）**：HART 原生允许**第一主站**（DCS 或边缘 IoT 多路复用器，`MasterID = 1`）与**第二主站**（现场防爆手操器，`MasterID = 0`）同时并联在线路上，利用链路层 `RT1 / RT2` 交替等待定时器共享半双工信道而绝不冲突。
- **三层命令集与通用互操作**：无需任何私有驱动，任何网关只需发 **通用命令 `Cmd 3`** 即可一次性读回当前模拟电流值及 **4 个 IEEE 754 浮点数动态变量（PV 主变量、SV 第二变量、TV 第三变量、QV 第四变量）与工程单位码**；发 **`Cmd 48`（Read Additional Transmitter Status）** 即可提取最多 $25\,\text{Bytes}$ 的传感器膜片过载、电子仓超温、引压管堵塞等预测性维护位图。

---

## 2 核心电路公式与电缆 RC 截止频率 / 事务周期手算账本

### 2.1 直流压降预算、电缆 RC 时间常数上限（$\tau \le 65\,\mu\text{s}$）与带宽公式

一条长距 HART 回路要同时跑通模拟与数字，必须同时跨过**直流电压下限**与**交流高频衰减上限**两道门槛 [2]：
1. **直流端电压方程**（按 NAMUR NE 43 满超量程故障高电流 $I_{\max} = 21.5\,\text{mA}$ 校核，确保故障态变送器不掉电重启）：

    $$
    V_{\text{tx,min\_actual}} = V_{\text{supply}} - V_{\text{drop,isolator}} - I_{\max}\left(R_{\text{sense}} + R_{\text{barrier}} + 2 r_w L\right) \ge V_{\text{tx,spec}}
    $$

2. **电缆分布电容一阶低通衰减与 `HCF_SPEC-54` RC 红线**：
    长屏蔽电缆的总分布电容 $C_{\text{cable}} = c_w L$ 与两端设备输入电容 $C_{\text{dev}}$ 并联构成总旁路电容 $C_{\text{total}} = C_{\text{cable}} + C_{\text{dev}}$，与回路总等效串联电阻 $R_{\text{loop}} = R_{\text{sense}} + R_{\text{barrier,ac}} + 2 r_w L$ 形成一阶 RC 低通滤波器，时间常数为 $\tau = R_{\text{loop}} C_{\text{total}}$。规范硬性要求：

    $$
    \tau = R_{\text{loop}} C_{\text{total}} \le \mathbf{65\,\mu\text{s}} \qquad \Longleftrightarrow \qquad f_{-3\text{dB}} = \frac{1}{2\pi R_{\text{loop}} C_{\text{total}}} \ge \mathbf{2\,448.5\,\text{Hz}} > f_{\text{Space}}(2200\,\text{Hz})
    $$

    在逻辑 `'0'` 高频载波 $f_0 = 2200\,\text{Hz}$ 处，采样电阻 $R_{\text{sense}}$ 上实得峰峰值电压为：

    $$
    V_{\text{FSK,pp}}(f_0) = \frac{\Delta I_{\text{pp}} \cdot R_{\text{sense}}}{\sqrt{1 + \left(2\pi f_0 R_{\text{loop}} C_{\text{total}}\right)^2}} \ge 120\,\text{mV}_{\text{pp}}\quad(\text{留 }3\text{--}6\,\text{dB 抗噪裕度须 }\ge 170\,\text{mV}_{\text{pp}})
    $$

### 2.2 不跳步手算算例：1.2 km 罐区变送器合格校核 vs 错配齐纳安全栅丢包事故复盘

某石化罐区液位变送器最低工作端电压 $V_{\text{tx,spec}} = 12.0\,\text{V}$，内部等效端口电容 $5\,\text{nF}$；控制室供电 $V_{\text{supply}} = 24.0\,\text{V}$，DCS 采样电阻 $R_{\text{sense}} = 250\,\Omega$，Modem 端口电容 $5\,\text{nF}$；敷设 $L = 1.2\,\text{km}$ 屏蔽双绞线（单芯电阻 $r_w = 22\,\Omega/\text{km}$，线间分布电容 $c_w = 115\,\text{pF/m}$）。

1. **正确方案（采用 HART 透明型有源隔离安全栅：直流压降 $2.2\,\text{V}$，频带内等效串联交流阻抗 $R_{\text{barrier,ac}} \approx 40\,\Omega$）**：
    - **直流校核**（$I_{\max} = 21.5\,\text{mA}$，线阻 $R_{\text{wire}} = 2 \times 22 \times 1.2 = 52.8\,\Omega$）：

        $$
        V_{\text{tx}} = 24.0 - 2.2 - 0.0215 \times (250 + 52.8) = 21.8 - 6.51 = \mathbf{15.29\,\text{V}} \ge 12.0\,\text{V} \quad (\text{裕度 }+3.29\,\text{V})
        $$

    - **交流 RC 与 FSK 摆幅校核**：
    - 回路总电容：$C_{\text{total}} = 115\,\text{pF/m} \times 1200\,\text{m} + (5 + 5)\,\text{nF} = 138 + 10 = \mathbf{148\,\text{nF}}$；
    - 回路交流总电阻：$R_{\text{loop}} = 250 + 40 + 52.8 = \mathbf{342.8\,\Omega}$；
    - RC 时间常数与 $-3\,\text{dB}$ 截止频率：

        $$
        \tau = 342.8\,\Omega \times 148 \times 10^{-9}\,\text{F} = \mathbf{50.73\,\mu\text{s}} \le 65\,\mu\text{s}, \qquad f_{-3\text{dB}} = \frac{1}{2\pi \times 50.73 \times 10^{-6}} = \mathbf{3\,137\,\text{Hz}}
        $$

    - 在 $2200\,\text{Hz}$ Space 频点上的接收峰峰值电压（取变送器最坏下限电流摆幅 $\Delta I_{\text{pp}} = 0.8\,\text{mA}_{\text{pp}}$，标称 $1.0\,\text{mA}_{\text{pp}}$）：

        $$
        V_{\text{FSK,pp}}(2200\,\text{Hz}) = \frac{0.8\,\text{mA} \times 250\,\Omega}{\sqrt{1 + (2\pi \times 2200 \times 50.73 \times 10^{-6})^2}} = \frac{200\,\text{mV}_{\text{pp}}}{\sqrt{1 + 0.701^2}} = \frac{200}{1.221} = \mathbf{163.8\,\text{mV}_{\text{pp}}} > 120\,\text{mV}_{\text{pp}}
        $$

        （标称 $1.0\,\text{mA}_{\text{pp}}$ 下达 **$204.8\,\text{mV}_{\text{pp}}$**，误码率 $< 10^{-6}$）。

2. **现场高频踩坑反例（误用普通无源齐纳安全栅 $R_{\text{barrier}} = 340\,\Omega$ 且拉长至 $2.2\,\text{km}$ 普通高电容多芯缆 $c_w = 180\,\text{pF/m}$）**：
    - 线阻 $96.8\,\Omega \implies R_{\text{loop}} = 250 + 340 + 96.8 = 686.8\,\Omega$；总电容 $C_{\text{total}} = 396 + 10 = 406\,\text{nF}$；
    - 时间常数飙升至 $\tau = 686.8 \times 406\,\text{nF} = \mathbf{278.8\,\mu\text{s}}$（**超标 $4.3$ 倍**！截止频率跌至 **$571\,\text{Hz}$**）；
    - $2200\,\text{Hz}$ 高频分量被重度滤除：$V_{\text{FSK,pp}}(2200\,\text{Hz}) = \frac{200}{\sqrt{1 + (2200/571)^2}} = \mathbf{50.2\,\text{mV}_{\text{pp}}} < 80\,\text{mV}_{\text{pp}}$ 静默门限！现场表现为**中控室 `4–20 mA` 液位读数毫厘不差，但 HART 手操器与网关只收得到 $1200\,\text{Hz}$ 的 `'1'`、彻底丢掉 $2200\,\text{Hz}$ 的 `'0'`，100% 报奇偶校验错误无法联机**。

3. **核算一次 `Cmd 3` 事务真实耗时（为什么 HART 轮询极限只有 $\sim 2\,\text{Hz}$）**：
    - 主站请求帧：$5\,\text{B}$ 前导码 + $1\,\text{B}$ 定界符 + $5\,\text{B}$ 地址 + $1\,\text{B}$ 命令 + $1\,\text{B}$ 长度 + $1\,\text{B}$ 校验 = **$14\,\text{Bytes}$** $\implies 14 \times 9.167\,\text{ms} = 128.3\,\text{ms}$；
    - 从站解调计算与载波建立等待（`STO` 规范上限允许 $256\,\text{ms}$，现代仪表典型实测 $\approx 35\,\text{ms}$）；
    - 从站响应帧：$5\,\text{B}$ 前导码 + $8\,\text{B}$ 头 + $2\,\text{B}$ 状态 + $24\,\text{B}$ 数据（电流 $4\,\text{B}$ + 4 组 `1B 单位 + 4B 浮点` = $20\,\text{B}$）+ $1\,\text{B}$ 校验 = **$40\,\text{Bytes}$** $\implies 40 \times 9.167\,\text{ms} = 366.7\,\text{ms}$；
    - 链路释放与主站轮转间隔 $\approx 30\,\text{ms}$ $\implies$ **单次完整问答总时长 $T_{\text{txn}} \approx 128.3 + 35 + 366.7 + 30 = \mathbf{560\,\text{ms}}$**（约 **$1.78$ 次/秒**；若开启 **Burst Mode 突发主动连发** 省去请求帧，可提速至约 **$2.5\text{--}3.0$ 次/秒**）。

---

## 3 有线 HART、WirelessHART、IO-Link 与 Ethernet-APL 选型对比

| 技术维度 | 有线 HART 7 (HCF_SPEC-54/81) | WirelessHART (IEC 62591:2016) | IO-Link (IEC 61131-9) | Ethernet-APL (10BASE-T1L) |
| :--- | :--- | :--- | :--- | :--- |
| **物理介质与调制** | 两线 `4–20 mA` + Bell 202 CPFSK | $2.4\,\text{GHz}$ 802.15.4 O-QPSK + 15 信道 TSCH 跳频 | 三线非屏蔽 $24\,\text{V}$ 推挽 UART | 单对屏蔽双绞线 4B3T PAM-3 |
| **数字净速率** | **$1.2\,\text{kbps}$** ($109\,\text{B/s}$) | $250\,\text{kbps}$ 空口（单表秒级上报） | $4.8 / 38.4 / \mathbf{230.4\,\text{kbps}}$ | **$10\,\text{Mbps}$ 全双工** |
| **最大传输距离** | 单点 **$\le 1500\,\text{m}$**（受 $\tau \le 65\,\mu\text{s}$ 限） | 单跳 $50\text{--}200\,\text{m}$（多跳自组网） | 严格 **$\le 20\,\text{m}$**（点对点） | 干线 $1000\,\text{m}$ + 本安支线 $200\,\text{m}$ |
| **防爆本安能力** | 原生支持 Zone 0 `Ex ia` | 电池本安封装直装 Zone 0/1 | 需配专用本安耦合器，较少进 Zone 0 | `2-WISE Ex ia` 原生进 Zone 0 ($540\,\text{mW}$) |
| **典型单周期延迟** | 数字 $350\text{--}600\,\text{ms}$（模拟 $<20\,\text{ms}$） | 百毫秒至数秒（10 ms 时隙调度） | **$0.4\text{--}2.3\,\text{ms}$** | $< 1\,\text{ms}$ |
| **核心不可替代定位** | **全球存量过程仪表零停产提取诊断** | **老厂无布线罐区/旋转塔器加装** | **离散产线光电/气动末端快换** | 新建化工数字化工厂全 IP 现场层 |

（离散制造传感器接口详见 [io-link-sensor-actuator-interface](io-link-sensor-actuator-interface.md)；过程工业无线双雄对比详见 [isa100-11a-industrial-wireless](isa100-11a-industrial-wireless.md)；SPE 演进路线详见 [ethernet-single-pair-spe-iot](ethernet-single-pair-spe-iot.md)。）

---

## 4 存量工厂 IoT 旁路采集架构与失效边界

1. **老旧 DCS AI 卡件旁路改造（HART Multiplexer vs WirelessHART Adapter）**：许多早期投运的工厂虽然现场装的全是智能 HART 变送器，但机柜内的老式 DCS AI 卡件未内置 HART Modem（甚至内部并联了大容量工频滤波电容直接把 $1200/2200\,\text{Hz}$ 短路掉！）。改造时：
    - 若在机柜间加装 **外置多通道 HART 多路复用器（HART Mux，一台轮询 32/64 路）** 并通过 `HART-IP`（TCP/UDP 端口 `5094`）转 [OPC UA](opc-ua-information-model-iot.md)，必须先核实老 AI 卡件输入端对 $1\text{--}2.5\,\text{kHz}$ 的输入阻抗是否 $\ge 5\,\text{k}\Omega$，否则需在 AI 卡前端串入专用 HART 隔离滤波端子；
    - 若在现场变送器接线盒内直接并联一颗回路取电或自带锂亚电池的 **WirelessHART 适配器**，注意回路取电型适配器会额外串联约 $1.0\text{--}1.5\,\text{V}$ 二极管压降，接入前必须按第 2.2 节公式复核 $21.5\,\text{mA}$ 满电流下变送器端电压不跌破 $V_{\text{tx,spec}}$！
2. **多点数字模式（Multidrop Mode）的电流预算陷阱**：HART 虽支持在同一对导线上并联最多 15（HART 5）或 63（HART 7）台变送器（全部固定锁死在 `4 mA` 静态取电，放弃模拟信号纯走数字轮询），但 15 台表合计抽走 $15 \times 4\,\text{mA} = 60\,\text{mA}$ 电流，在 $250\,\Omega$ 电阻上就会产生 $15\,\text{V}$ 巨额压降导致全线掉电（此时采样电阻必须降为 $230\,\Omega$ 且只能挂 2–4 台，或改用专用低阻恒压总线源），而且 $15$ 台表轮询一圈耗时长达 **$8.4\,\text{s}$**，工程上新建多点采集已被 Ethernet-APL 或 RS-485 Modbus 全面取代。
3. **写保护跳线与网络安全单向隔离**：HART 协议本身在两线铜缆上**没有任何密码学身份认证**！一旦旁路 IoT 网关被入侵，攻击者若能下发 `Cmd 35`（修改量程上下限）或 `Cmd 40`（强制固定输出电流 Loop Test Mode，例如把真实超压的 $19\,\text{mA}$ 强制锁死在假正常的 $12\,\text{mA}$！），将直接致盲 DCS 与安全联锁！**OT 安全硬规**：用于预测性维护的旁路 HART Mux 必须在硬件/固件层开启 **只读锁定（仅放行读命令，物理拦截写命令）**，关键 SIS 安全变送器本体必须拨上硬件 **Write-Protect 物理写保护跳线**。

---

## 参考文献

1. FieldComm Group, *HART Communication Protocol Specification — Data Link Layer Specification (`HCF_SPEC-81`) & Universal / Common Practice Command Specifications (`HCF_SPEC-127`, `HCF_SPEC-151`)*, Revision 7.7, 2021.
2. FieldComm Group, *FSK Physical Layer Specification (`HCF_SPEC-54`)*, Revision 8.1; adopted in IEC 61158-2 / Type 20, International Electrotechnical Commission, 2019.
3. IEC, *Industrial networks — Wireless communication network and communication profiles — WirelessHART*, IEC 62591:2016, Apr. 2016.
4. NAMUR, *Standardisation of the Signal Level for the Failure Information of Digital Transmitters (NE 43)* & *Self-Monitoring and Diagnosis of Field Devices (NE 107)*, User Association of Automation Technology in Process Industries, 2003 / 2017.
5. R. Bowden, *HART Application Guide*, FieldComm Group / HART Communication Foundation, 2018.
