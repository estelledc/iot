---
schema_version: '1.0'
id: reverse-polarity-protection-circuit
title: 反接保护与过压保护电路设计
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 14
prerequisites:
  - esd-protection-circuit-design
tags:
  - 反接保护
  - MOSFET
  - TVS
  - 过压保护
  - ESD
  - 理想二极管
  - 电源保护
---
# 反接保护与过压保护电路设计

野外与工业现场的物联网节点在安装运维时面临三大供电接口灾难：**电池装反或 $24\text{ V}$ 工业直流端子正负极接反**、**感性电磁阀关断与雷击感应在电缆上耦合出百伏级微秒浪涌**、以及**维修员误把 $24\text{ V}$ 适配器插进 $5\text{ V}$ 传感器供电口造成的持续过压**。若无前端保护链，后级 LDO/DC-DC 与 MCU 内部的 CMOS 寄生体二极管会在反接瞬间正向导通数安培大电流，在百毫秒内烧穿键合线或炸裂封装。

而在低功耗电池节点中，保护电路自身还背负着严苛的“零存在感”指标：不能白白吃掉 $0.4\text{ V}$ 二极管正向压降导致电池提前欠压关机，更不能在高温下产生百微安级反向漏电流抽干休眠电量。本文拆解**高侧 P-MOSFET 反接保护（含最易画反的漏源极方向与栅极齐纳钳位）、理想二极管控制器与“保险丝 + TVS + 有源过压关断（OVP）”三级防护链**，并通过完整手算校核电池压降与 $8/20\,\mu\text{s}$ 浪涌钳位裕度。

---

## 1. 反接保护拓扑演进与物理机理

### 1.1 为什么肖特基二极管在低压电池节点中不可接受？

在供电正极串联一颗二极管是最原始的防反方案：普通硅整流管（如 `1N4007`）正向压降 $V_F \approx 0.7\text{--}0.9\text{ V}$；改用低压降肖特基二极管（Schottky Diode，如 `MBR0520L` [3]）虽可将大电流压降压至 $V_F \approx 0.35\text{--}0.40\text{ V}$，却带来了两个针对电池节点的致命缺陷：
1. **有效放电电压窗被砍掉一大截**：两节碱性电池或单节锂电放电末期电压低至 $2.2\text{--}3.0\text{ V}$，扣掉 $0.38\text{ V}$ 肖特基压降后直接跌穿后级 $2.0\text{--}2.7\text{ V}$ 欠压门槛，导致电池剩余 $15\%\text{--}25\%$ 电量无法释放；
2. **高温反向漏电流暴增百倍**：低势垒高度肖特基管在 $25^\circ\text{C}$ 反向漏电已达数十微安，升至 $60\text{--}85^\circ\text{C}$ 时反向漏电高达 **$150\,\mu\text{A}\text{--}2\text{ mA}$**！在双电源（如主电池 + USB 外部供电）防倒灌电路中，USB 供电时肖特基管承受反压，其百微安反向漏电流会持续灌入不可充电的一次锂电池，引发鼓包起火隐患。

### 1.2 高侧 P-MOSFET 反接保护：漏极（Drain）必须接输入！

利用 P 沟道功率 MOSFET 极低的导通电阻 $R_{\text{DS(on)}}$（数十毫欧）替代二极管，可将正向压降压至毫伏级 [1][2]。**原理图设计的第一铁律是：输入电源 $V_{\text{IN}}$ 必须接漏极（Drain, D），负载侧 $V_{\text{OUT}}$ 必须接源极（Source, S）——与常规高侧负载开关的方向恰好相反！**

```text
(A) 低压电池高侧 P-MOS 反接保护 (V_IN <= |V_GS,max|, 如 1.8V ~ 5.5V 电池轨)
                  +-------[ 体二极管 D_body: 阳极在 D, 阴极在 S! ]-------+
                  |                       ---|>|---                      |
V_IN (电池+) -----+--- Drain (D)     [ P-MOSFET Q1 ]     Source (S) -----+-----> V_OUT (后级负载)
                                       Gate (G)
                                          |
GND  (电池-) -----------------------------+------------------------------------> GND

(B) 宽压工业轨高侧 P-MOS 反接保护 (如 12V / 24V 供电, 必须加齐纳管钳位 V_GS 防击穿栅氧!)
V_IN (+24V) ------+--- Drain (D)     [ P-MOSFET Q1 ]     Source (S) -----+-----> V_OUT
                                       Gate (G)                          |
                                          +---------[|< Zener D_Z 12V]---+ (限制 V_SG <= 12V < 20V 极限)
                                          |
                                        [R_G = 100 kOhm]
                                          |
GND  -------------------------------------+------------------------------------> GND
```

逐态核对其导通与关断物理过程（以图 A 为例，设 Q1 开启阈值 $V_{\text{th}} = -0.8\text{ V}$）：
1. **电池正接上电瞬间（$V_{\text{IN}} = +3.6\text{ V}$）**：
    刚接触瞬间沟道尚未开启，但由于 P-MOS 体二极管阳极在 D、阴极在 S，**体二极管率先正向导通**，把源极电位拉升至 $V_S \approx V_{\text{IN}} - 0.7\text{ V} = +2.9\text{ V}$；此时栅极接地（$V_G = 0\text{ V}$），栅源电压 $V_{GS} = V_G - V_S = -2.9\text{ V} < V_{\text{th}} (-0.8\text{ V})$，**P-MOS 沟道瞬间完全导通**，沟道电阻 $R_{\text{DS(on)}}$ 将体二极管彻底旁路，稳态 $V_S = V_{\text{IN}} - I_L R_{\text{DS(on)}} \approx +3.58\text{ V}$！
2. **电池装反瞬间（$V_{\text{IN}} = -3.6\text{ V}$ relative to `GND`）**：
    漏极处于 $-3.6\text{ V}$ 低电位，体二极管（阳极 `-3.6 V` $\to$ 阴极 `0 V`）**承受反向偏置彻底截止**；后级负载无电故源极 $V_S = 0\text{ V}$，栅极 $V_G = 0\text{ V}$，于是 **$V_{GS} = 0\text{ V}$**，P-MOS 沟道保持死死关断，负载端零负压、零反向电流！

> **致命错接警示**：若按常规高侧开关习惯把 $V_{\text{IN}}$ 错接到源极 S、$V_{\text{OUT}}$ 接到漏极 D，一旦电池装反（$V_S = -3.6\text{ V}$），体二极管（阳极 D `0 V` $\to$ 阴极 S `-3.6 V`）将**直接正向导通**，反向大电流毫无阻拦地穿过后级芯片接地回路并把整板烧毁！

### 1.3 低侧 N-MOS、高侧 P-MOS 与理想二极管控制器横向对比

| 保护拓扑 | 典型正向压降（@$500\text{ mA}$） | 保护电路自身静态电流 $I_q$ | 能否阻断 $V_{\text{OUT}} > V_{\text{IN}}$ 反向倒灌？ | 核心局限与适用场景 |
| :--- | :---: | :---: | :---: | :--- |
| **串联肖特基二极管** | $320\text{--}450\text{ mV}$ | $0$（但高温反向漏电 $>100\,\mu\text{A}$） | 能（受限于高温 $I_R$） | 压降大，仅适于 $\ge 9\text{ V}$ 非电池宽裕供电 |
| **低侧 N-MOSFET（串在 GND）** | **$8\text{--}20\text{ mV}$**（同尺寸 NMOS $R_{\text{DS(on)}}$ 更低） | **$0\text{ nA}$**（无齐纳钳位时） | **不能** | **抬高并切断系统地基准**！严禁用于带外接有线通信（RS-485/UART 共地）节点，仅适于全封闭纯无线电池盒 |
| **高侧 P-MOSFET（无齐纳）** | $15\text{--}40\text{ mV}$ | **$0\text{ nA}$** | **不能**（见第 4 节失效边界！） | 完整保留公共 GND；单电源低压电池（$\le 8\text{ V}$）首选 |
| **专用理想二极管 IC**（如 `MAX40200` / `LM74700-Q1` [5]） | $15\text{--}45\text{ mV}$ | $400\text{ nA}\text{--}18\,\mu\text{A}$ | **能！**（微秒级比较器主动关断防反灌） | 双电源自动无缝切换（如“主电池 + USB/太阳能 OR-ing”）唯一合规方案 |

---

## 2. 过压与浪涌三级协同防护架构

P-MOSFET 只能防反接，一旦输入端窜入正向高压浪涌或误接 $24\text{ V}$ 直流源，P-MOSFET 反而会欢快导通把高压直灌后级！完整工业接口必须按能量泄放与时间尺度构建**三级协同防护链**：

```text
工业接线端子                                                [三级协同保护区]
V_IN_PORT -----> [ 1. 慢熔保险丝 / PTC F1 ] ----+----> [ 3. 有源 OVP / eFuse (如 TPS2595 / LTC4365) ] ----> V_SYS (安全轨)
                 (毫秒~秒级: 持续过流/TVS短路熔断)|      (百纳秒~微秒级: V_IN > V_OVP 时断开串联背靠背 MOS,
                                              [2. 单向 TVS]  持续误接 28V 直流零发热、不烧保险丝、故障解除自恢复!)
                                              (亚纳秒级: 吸收 8/20 us 高能瞬态浪涌尖峰, 把电压硬钳在 V_C 以下)
                                                |
GND_PORT  --------------------------------------+---------------------------------------------------------> GND
```

各级电压阈值必须严格满足单调嵌套不等式，任何两级倒挂都会引发误动作或后级击穿：

$$V_{\text{nom,max}} < V_{\text{OVP\_trip}} < V_{\text{RWM,TVS}} \le V_{\text{BR,min,TVS}} < V_{C,\text{max,TVS}} < V_{\text{abs\_max,OVP\_IC}}$$

注意一个新手极易搞反的级联顺序：若系统既有 **TVS 吸收微秒雷击浪涌**，又有**耐高压有源 OVP 关断芯片（如 ADI `LTC4365` 输入耐压高达 $+60\text{ V} / -40\text{ V}$，或 TI `TPS2595` 输入耐压 $+20\text{ V}$）**，TVS 的工作截止电压 $V_{\text{RWM}}$ 应设在**高于误接直流适配器电压、但钳位电压 $V_C$ 低于 OVP 芯片极限耐压**的位置！例如 $5\text{ V}$ 端口需要防“长期误插 $24\text{ V}$ 电源适配器不冒烟”：
- 若错选 `SMAJ5.0A`（击穿电压仅 $6.4\text{ V}$），误插 $24\text{ V}$ 直流源瞬间 TVS 就会持续导通数十安培烧成短路并熔断保险丝，设备返修；
- 正确设计是：后端选用输入耐压 $60\text{ V}$ 的 `LTC4365` 把 `OVP` 关断门限设在 **$5.8\text{ V}$**（误插 $24\text{ V}$ 时在 $1\,\mu\text{s}$ 内安静断开 MOSFET 保护后级，零发热自恢复），前端 TVS 则选用 `SMAJ26A`（$V_{\text{RWM}} = 26\text{ V} > 24\text{ V}$ 误插直流不动作，而在遭遇千伏浪涌时把尖峰钳位在 $V_C = 42.1\text{ V} < 60\text{ V}$ 保护 `LTC4365` 不被浪涌击穿）！

---

## 3. 最小可跟手算算例：低压电池损耗对比与 24 V 工业浪涌钳位核算

### 3.1 算例一：$3.0\text{ V}$ 锂锰电池节点（峰值 $500\text{ mA}$）肖特基 vs P-MOSFET 定量账本

设某无线传感器由单枚 CR123A 锂锰电池供电（标称 $3.0\text{ V}$，低温末期开路电压 $2.35\text{ V}$，后级稳压器带载最低输入电压要求 $V_{\text{UVLO}} = 2.15\text{ V}$），射频突发发射电流 $I_{\text{peak}} = 500\text{ mA}$：

1. **方案 A：串联低压降肖特基二极管 `MBR0520L` [3]**：
    - 在 $I_F = 500\text{ mA}$、$T_J = 25^\circ\text{C}$ 下，手册最大正向压降 **$V_F = 0.38\text{ V}$**（低温 $-20^\circ\text{C}$ 下肖特基 $V_F$ 反而进一步升高至 **$\approx 0.44\text{ V}$**！）；
    - 发射瞬间到达后级输入端的电压仅剩：$V_{\text{OUT}} = 2.35 - 0.44 = \mathbf{1.91\text{ V}} < 2.15\text{ V}$（**直接触发欠压关机，低温剩余电量全部报废！**）；
    - 脉冲导通热损耗：$P_D = 0.38\text{ V} \times 0.50\text{ A} = \mathbf{190\text{ mW}}$。
2. **方案 B：串联 SOT-23 低阈值 P-MOSFET `Vishay Si2333DDS`**：
    - 在电池末期栅源驱动仅 $\lvert V_{GS} \rvert \approx 2.3\text{ V}$（查手册 $V_{GS} = -2.5\text{ V}$ 档）时，最大导通电阻 $R_{\text{DS(on)}} = 42\text{ m}\Omega$（考虑结温修正取 $50\text{ m}\Omega$）；
    - 发射瞬间压降：$\Delta V = I_{\text{peak}} R_{\text{DS(on)}} = 0.50\text{ A} \times 0.050\,\Omega = \mathbf{25.0\text{ mV}}$（仅为肖特基压降的 **$1/17.6$**！）；
    - 到达后级电压：$V_{\text{OUT}} = 2.35 - 0.025 = \mathbf{2.325\text{ V}} > 2.15\text{ V}$（**低温满负荷平稳发包**）；
    - 脉冲导通热损耗：$P_D = I_{\text{peak}}^2 R_{\text{DS(on)}} = (0.50)^2 \times 0.050 = \mathbf{12.5\text{ mW}}$，且单电池无齐纳支路时休眠附加静态电流严格为 **$0\text{ nA}$**。

### 3.2 算例二：$24\text{ V}$ 工业传感器 IEC 61000-4-5 浪涌钳位与栅极钳位电阻核算

设工业网关额定直流供电 $V_{\text{IN}} = 24\text{ V} \pm 10\%$（常规最高 $26.4\text{ V}$），需通过 IEC 61000-4-5 电源线差模浪涌测试（开路试验电压 $V_{\text{surge}} = 1000\text{ V}$，发生器等效内阻 $R_{\text{gen}} = 42\,\Omega$，输出 $8/20\,\mu\text{s}$ 电流波 [4]），同时采用图 1(B) 的 P-MOSFET（$V_{GS,\text{max}} = \pm 20\text{ V}$）做输入反接保护：

1. **核算浪涌峰值脉冲电流 $I_{PP}$ 与 TVS 钳位电压 $V_C$**：
    选用 Littelfuse `SMBJ28A`（$600\text{ W}$ 封装：反向截止电压 $V_{\text{RWM}} = 28.0\text{ V} > 26.4\text{ V}$，击穿电压 $V_{\text{BR}} \in [31.1, 34.4]\text{ V}$，手册标注在最大额定脉冲 $I_{PP,\text{rated}} = 13.2\text{ A}$ 时最大钳位电压 $V_{C,\text{max}} = 45.4\text{ V}$ [6]）。
    估算其等效动态内阻：

    $$R_{\text{dyn}} \approx \frac{V_{C,\text{max}} - V_{\text{BR,max}}}{I_{PP,\text{rated}}} = \frac{45.4 - 34.4}{13.2\text{ A}} = \mathbf{0.833\,\Omega}$$

    在 $1000\text{ V} / 42\,\Omega$ 浪涌冲击下，实际流经 TVS 的峰值电流 $I_{PP}$ 为：

    $$I_{PP} = \frac{V_{\text{surge}} - V_{\text{BR,max}}}{R_{\text{gen}} + R_{\text{dyn}}} = \frac{1000 - 34.4}{42 + 0.833} = \mathbf{22.54\text{ A}} > 13.2\text{ A}$$

    **一算立刻发现隐患**！$600\text{ W}$ 的 `SMBJ28A` 最大额定电流仅 $13.2\text{ A}$，在 $22.54\text{ A}$ 下会过载烧毁！必须升级为 $1500\text{ W}$ 的 **`SMCJ28A`**（手册额定 $I_{PP,\text{rated}} = 33.0\text{ A} > 22.54\text{ A}$，$V_{C,\text{max}} = 45.4\text{ V}$），此时实际浪涌钳位电压为：

    $$V_C(22.54\text{ A}) \approx 34.4 + (45.4 - 34.4) \times \frac{22.54}{33.0} = \mathbf{41.9\text{ V}}$$

    据此得出硬性选型指标：**后级串联 P-MOSFET 的漏源耐压 $\lvert V_{DS,\text{max}}\rvert$ 以及 DC-DC 转换器的极限输入耐压 $V_{\text{IN,abs\_max}}$ 必须 $\ge 60\text{ V}$**（若选了 $36\text{ V}$ 耐压的普通工业 Buck，哪怕前端焊了 `SMCJ28A` 也会在第一次浪涌测试时被 $41.9\text{ V}$ 钳位残压当场击穿！）。
2. **核算 P-MOSFET 栅极齐纳钳位支路电流与功耗**：
    图 1(B) 中选 $V_Z = 12\text{ V}$ 齐纳管与 $R_G = 100\text{ k}\Omega$ 下拉电阻。正常 $24\text{ V}$ 供电时，齐纳管将 $V_{SG}$ 稳在 $12\text{ V}$（远低于 $20\text{ V}$ 栅氧击穿极限），流经 $R_G$ 的常驻偏置电流为：

    $$I_{R_G} = \frac{V_{\text{IN}} - V_Z}{R_G} = \frac{24\text{ V} - 12\text{ V}}{100\text{ k}\Omega} = \mathbf{120\,\mu\text{A}}, \qquad P_{R_G} = \frac{12^2}{100\text{ k}\Omega} = \mathbf{1.44\text{ mW}}$$

    在有线工业供电下 $1.44\text{ mW}$ 微不足道；但在 $41.9\text{ V}$ 浪涌瞬态下 $P_{R_G,\text{peak}} = \frac{(41.9 - 12)^2}{100\text{ k}\Omega} = 8.9\text{ mW}$，普通 `0603` 贴片电阻安全裕量充沛。

---

## 4. 真实失效边界与工程代价

1. **单颗高侧 P-MOSFET 无法阻断“输出高于输入（$V_{\text{OUT}} > V_{\text{IN}}$）”的反向电流倒灌！**
    这是双电源供电（例如主电池经 P-MOS 接系统轨 $V_{\text{SYS}}$，同时外部 USB $5.0\text{ V}$ 也接入 $V_{\text{SYS}}$）最凶险的设计事故！回顾图 1(A)：当外部 $5.0\text{ V}$ 接入使源极 $V_S = +5.0\text{ V}$ 时，由于栅极 $V_G = 0\text{ V}$，栅源电压为 $V_{GS} = -5.0\text{ V} < V_{\text{th}}$——**P-MOSFET 沟道是双向对称导通的欧姆电阻**，$5.0\text{ V}$ 电源会顺着完全导通的沟道直接反向灌进 $3.0\text{ V}$ 一次锂电池导致爆炸！双电源合路（Power OR-ing）**严禁使用单颗自偏置 P-MOSFET**，必须使用**带反向电流比较器的理想二极管控制器（如 `LM74700-Q1` / `MAX40200`）**或**背靠背双 MOSFET 负载开关**。
2. **输入大电容保持导致的动态反接负压冲击**：
    若在反接保护 P-MOSFET 的后端并联了 $220\,\mu\text{F}$ 大储能电容（已充满 $+24\text{ V}$），此时操作工迅速拔下插头并在电容放电完之前瞬间反插（$V_{\text{IN}} = -24\text{ V}$）：在反插瞬间，源极仍维持 $+24\text{ V}$，而漏极瞬间变为 $-24\text{ V}$！此时：
    - 漏源两端承受**两倍电源电压** $\lvert V_{DS} \rvert = 24 - (-24) = \mathbf{48\text{ V}}$（因此 $24\text{ V}$ 系统所选 P-MOS 的 $V_{DS}$ 额定值必须 $\ge 60\text{ V}$，选 $30\text{ V}$ 管子必炸！）；
    - 在栅极电荷通过 $R_G = 100\text{ k}\Omega$ 释放完之前（时间常数 $\tau = R_G C_{\text{iss}} = 100\text{ k}\Omega \times 1\text{ nF} = \mathbf{100\,\mu\text{s}}$），P-MOS 在头 $100\,\mu\text{s}$ 内仍处于导通态，输出电容会向反接输入源倒灌巨大短路电流脉冲。需快速热插拔防反的场景应在栅源间并联加速关断三极管或直接采用微秒级响应的理想二极管控制器。
3. **TVS 短路失效模式缺乏上游保险丝配合引发燃烧**：
    TVS 二极管遭遇超出其额定焦耳能量的极端过压时，其标准失效物理形态是**硅片熔融永久金属化短路（Fail-Short）**。若 TVS 前端没有串联能量匹配的保险丝或可恢复 PTC，短路后的 TVS 会在额定直流母线上持续流过数十安培故障电流直至烧穿 PCB 铜箔起火。
4. **选型遗漏逻辑电平栅极阈值（$V_{\text{th}}$ 过高导致低压半导通烧管）**：
    老型号工业功率 PMOS（如 `IRF9540`）是在 $V_{GS} = -10\text{ V}$ 下标定导通电阻的，其开启阈值 $V_{\text{th}}$ 高达 $-2.0\text{--}-4.0\text{ V}$；若误将其放到 $3.3\text{ V}$ 电池系统中，管子只能工作在高阻亚阈值放大区（等效电阻数欧姆至数十欧姆），大电流脉冲下既供不出电压又严重发热。$3.0\text{--}3.6\text{ V}$ 电池轨必须选用明确标注了 **$V_{GS} = -1.8\text{ V}$ 或 $-2.5\text{ V}$ 档 $R_{\text{DS(on)}}$ 保证值**的超低阈值 Trench MOSFET。

---

## 5. 参考文献

1. J. Falin, *Reverse Current/Battery Protection Circuits*, Texas Instruments Application Report `SLVA139`, 2003.
2. Infineon Technologies, *Reverse Battery Protection for Automotive and Industrial Applications*, Application Note `AN 2012-02`, 2012.
3. ON Semiconductor, *MBR0520LT1G Surface Mount Schottky Power Rectifier Datasheet*, Rev. 9, 2016.
4. International Electrotechnical Commission (IEC), *IEC 61000-4-5: Electromagnetic Compatibility (EMC) — Part 4-5: Testing and Measurement Techniques — Surge Immunity Test*, Edition 3.1, 2017.
5. Texas Instruments, *LM74700-Q1 Low IQ Always ON Smart Diode Controller Datasheet (SNOSD17E)*, 2021.
6. Littelfuse Inc., *SMBJ and SMCJ Series Surface Mount Transient Voltage Suppressor Datasheets*, 2022.
7. Analog Devices, *LTC4365 Overvoltage, Undervoltage and Reverse Supply Protection Controller Datasheet*, Rev. C, 2019.
