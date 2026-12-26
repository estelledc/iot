---
schema_version: '1.0'
id: leakage-current-reduction-iot
title: IoT设备漏电流控制与PCB设计注意事项
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - ldo-vs-dcdc-power-supply
  - duty-cycling-sensor-node
tags:
  - 漏电流
  - 低功耗
  - GPIO配置
  - 负载开关
  - PCB设计
  - 休眠电流
---
# IoT设备漏电流控制与PCB设计注意事项

无数电池供电 IoT 硬件团队在首版打样实测时都经历过同一场崩溃：MCU 数据手册白纸黑字写着 `Stop2` 深度休眠电流仅 **$1.5\,\mu\text{A}$**，传感器待机 **$0.5\,\mu\text{A}$**，工程师按理论 $2\,\mu\text{A}$ 算出一颗 CR2032 纽扣电池能撑 $5$ 年——结果万用表一串上去，整板休眠电流死活卡在 **$185\,\mu\text{A}$**，电池不到两个月就耗干！

真相是：**整板睡眠电流从来不是 MCU 单颗芯片的指标，而是电源树静态电流 $I_q$、电阻分压器、悬空 GPIO 直通电流、跨电源域 ESD 二极管倒灌、大容量电解/钽电容漏电以及助焊剂受潮表面漏电六大隐蔽通路的并联总和**[1][2][3]。要把整板休眠压进 $5\,\mu\text{A}$ 以内，必须像做财务审计一样逐条支路核算到纳安（$\text{nA}$）级。

---

## 1. 六大隐蔽漏电通路的物理机理与定量拆解

```text
   电池 V_BAT (3.6 V)
     ├──► [1. 稳压器自身静态电流 I_q]        (普通 AMS1117 高达 5,000 μA; TPS7A02 仅 0.025 μA!)
     ├──► [2. 电池电压采样分压电阻 R1+R2]     (100k+100k 常通直接白烧 18 μA!)
     ├──► [3. 外部传感器/Flash 待机电流]      (无 Load Switch 切断时常驻 15~50 μA)
     ├──► [4. GPIO 悬空直通 & 上拉/倒灌]      (悬空 CMOS 输入端中间电平直通烧 50~300 μA!)
     ├──► [5. 保护与储能器件反向漏电]         (普通大功率肖特基/TVS/钽电容高温漏电飙升数十 μA!)
     └──► [6. PCB 免洗助焊剂吸湿表面漏电]     (高湿下 3.6V 跨 10 MΩ 残留膜漏电 0.36~5 μA!)
```

### 1.1 容易被忽略的三个致命“电路刺客”

1. **悬空数字输入引脚（Floating CMOS Input）的施密特直通电流**：
   CMOS 反相器输入端由上方 PMOS 和下方 NMOS 串联构成。如果一根未使用的 MCU 引脚（或外部已被断电芯片输出的信号线）被配置为**数字输入模式且无上下拉**，空气静电会把栅极电压漂移到 $\sim V_{\text{DD}}/2$ 中间禁区——导致上下两颗 MOS 管**同时半导通（Shoot-Through）**，单根引脚就能平白吸走 **$30\sim 200\,\mu\text{A}$** 电流！
   - **固件铁律**：进入深度休眠前，所有未使用引脚以及连向已断电外设的引脚，必须全部配置为 **`Analog Input`（模拟模式，硬件彻底断开数字施密特触发器输入缓冲！）**[1]，而非浮空数字输入！
2. **电池分压 ADC 采样网络常通漏电**：
   若直接用 $R_1 = 100\text{ k}\Omega$ 与 $R_2 = 100\text{ k}\Omega$ 串联在 $3.6\text{ V}$ 电池两端送进 ADC 引脚，即使每天只采一次电量，分压电阻一年 365 天都在不停白烧 $I = \frac{3.6\text{ V}}{200\text{ k}\Omega} = \mathbf{18.0\,\mu\text{A}}$！
   - **正确做法**：用一颗超低漏电 NMOS/PMOS 开关（或直接用 MCU 开漏引脚做低端开关，注意引脚耐压须高于 $V_{\text{BAT}}$）只在采样前 $1\text{ ms}$ 接通分压网络，采完立刻关断；若受限必须常通，须放大至 $1\sim 10\text{ M}\Omega$ 并在 ADC 入口并联一颗 $100\text{ nF}$ C0G/X7R 电容提供低交流采样源阻抗[2]。
3. **跨电源域 GPIO 倒灌（Back-Powering via ESD Clamp Diodes）**：
   工程师用负载开关（如 TI TPS22916，关断漏电仅 $10\text{ nA}$[3]）切断了 I²C 传感器电源 `V_SENS`，但传感器 `SDA/SCL` 的 $4.7\text{ k}\Omega$ 上拉电阻却错接在了常通的 `V_MCU` 轨上！结果 `V_MCU` 的 $3.3\text{ V}$ 通过上拉电阻顺着传感器引脚内部对 `VDD` 的 ESD 钳位二极管反向灌入 `V_SENS`，使传感器既关不死又额外狂漏数百微安。**所有受负载开关控制的外设，其 I²C 上拉电阻必须接在受控电源轨 `V_SENS` 侧，且 MCU 在关断负载开关前必须先把所有相连信号脚输出拉低或切模拟高阻**！

---

## 2. 最小可跟算例：从 $186.5\,\mu\text{A}$ 压降至 $3.18\,\mu\text{A}$ 的整板休眠漏电审计账本

假设一台由 **CR2477 纽扣电池（额定 $1000\text{ mAh}$，实际有效可用 $850\text{ mAh}$，电压 $3.0\text{ V}$）** 供电的温湿度传感节点，初版 PCB 实测深度休眠电流高达 **$186.5\,\mu\text{A}$**（续航仅 $\frac{850\text{ mAh}}{0.1865\text{ mA}} = 4,558\text{ h} \approx \mathbf{6.3\text{ 个月}}$）。按支路逐项审计并整改：

| 漏电支路 | 初版踩坑器件 / 配置 | 初版实测漏电 | 整改硬件 / 固件措施 | 整改后漏电 |
|---|---|---|---|---|
| **1. 主 LDO 静态电流 $I_q$** | 通用低成本 LDO ($I_q = 65\,\mu\text{A}$) | $65.00\,\mu\text{A}$ | 换用超低 $I_q$ LDO（TI **TPS7A02**，$I_q = 25\text{ nA}$[4]） | **$0.025\,\mu\text{A}$** |
| **2. 电池采样分压器** | $100\text{ k}\Omega + 100\text{ k}\Omega$ 常挂 $3.0\text{ V}$ 电池 | $15.00\,\mu\text{A}$ | 串联 PMOS 栅极受控通断（$60\text{ s}$ 导通 $1\text{ ms}$，关断漏电 $5\text{ nA}$） | **$0.005\,\mu\text{A}$** |
| **3. 外部 SPI NOR Flash** | 仅拉高 `CS` 未发休眠指令（Standby $18\,\mu\text{A}$） | $18.00\,\mu\text{A}$ | 发送 `0xB9` Deep Power-Down 指令或负载开关断电（TPS22916[3]） | **$0.010\,\mu\text{A}$** |
| **4. 2 根悬空 GPIO + 1 根按键上拉误接地** | 未设 `Analog` 态 + 常闭按键用 $47\text{ k}\Omega$ 上拉 | $72.00\,\mu\text{A}$ | 全未用脚设 `Analog Input`；常闭按键改脉冲扫描或 $1\text{ M}\Omega$ | **$0.050\,\mu\text{A}$** |
| **5. 储能钽电容 + 防反接肖特基** | $47\,\mu\text{F}$ 钽电容 ($5\,\mu\text{A}$) + 肖特基反偏 ($8\,\mu\text{A}$) | $13.00\,\mu\text{A}$ | 改用低漏电 MLCC + PMOS 零压降防反接 | **$0.090\,\mu\text{A}$** |
| **6. MCU 本体 + 外部 RTC + 传感器休眠** | STM32L4 Stop2 ($1.5\,\mu\text{A}$) + SHT40 ($0.4\,\mu\text{A}$) + 漏电裕量 | $3.50\,\mu\text{A}$ | 保持不变 + 超声波去离子水洗净助焊剂 | **$3.000\,\mu\text{A}$** |
| **整板睡眠总电流合计** | — | **$186.50\,\mu\text{A}$** | **整改后压降 $58.6$ 倍！** | **$3.18\,\mu\text{A}$** |

整改后仅看睡眠底流（叠加低占空比 BLE 广播平均电流 $4.5\,\mu\text{A}$，总均流 $7.68\,\mu\text{A}$），同一颗纽扣电池的理论续航从 **$6.3$ 个月直接跃升至超过 $10$ 年**（已触及纽扣电池自身化学自放电寿命上限）！

---

## 3. PCB 版图与洗板工艺控制（纳安级防潮设计）

当整板休眠电流进入 $<5\,\mu\text{A}$ 区间时，PCB 基材表面绝缘电阻（Surface Insulation Resistance, SIR）本身就会成为不可忽视的并联漏电电阻：

1. **助焊剂残留清洗与吸湿失效**：手工补焊或低品质免洗焊膏在芯片引脚底部留下的松香/有机酸活性剂在 $85\%\ \text{RH}$ 潮湿空气中吸湿离解，可把相邻 $0.2\text{ mm}$ 焊盘间的表面绝缘电阻从 $>10^{12}\,\Omega$ 拉垮到 $1\sim 10\text{ M}\Omega$——仅 $3.3\text{ V}$ 跨过 $2\text{ M}\Omega$ 污渍就产生 $1.65\,\mu\text{A}$ 寄生漏电！微安级电池板必须做去离子水/异丙醇超声波清洗并烘烤，必要时喷涂高 SIR 丙烯酸或硅酮三防漆。
2. **高阻节点等电位保护环（Guard Ring）**：对于 $10\text{ M}\Omega$ 分压节点、$32.768\text{ kHz}$ 晶振脚或电化学微电流输入端，在 PCB 顶层/底层走线四周布一圈与该节点**等电位**的保护铜环（并挖空该区域阻焊绿油或涂覆高阻防潮漆），彻底截断来自邻近 $V_{\text{BAT}}$ 电源铜皮沿板面爬行的表面漏电流。
3. **测试工具陷阱**：不要用普通手持数字万用表的 $\text{mA}$ 档测微安级脉冲睡眠电流（$\text{mA}$ 档内部采样电阻仅 $1\,\Omega$，分辨率不够；而切到 $\mu\text{A}$ 档时内部采样电阻高达 $100\sim 1000\,\Omega$，无线发射 $100\text{ mA}$ 瞬间压降 $>10\text{ V}$ 直接让 MCU 掉电重启！）。必须使用支持纳安～安培无感自动切档的电源分析仪（如 Nordic PPK2、Otii Arc 或 Keysight N6705C）。

---

## 4. 失效边界与工程代价

1. **高温下的半导体漏电指数失控**：常温 $25^\circ\text{C}$ 下实测只有 $100\text{ nA}$ 的 ESD TVS 二极管、肖特基二极管或 MCU 内部 SRAM 保持漏电，在户外暴晒机箱 **$85^\circ\text{C}$ 高温下会暴涨 $10\sim 100$ 倍**（每升温 $10^\circ\text{C}$ 漏电流近似翻倍）！汽车与户外节点必须把整板放进 $60^\circ\text{C}/85^\circ\text{C}$ 恒温箱实测高温休眠电流，绝不能只凭室温万用表读数签发电池寿命承诺。
2. **负载开关开启瞬间的涌流跌落（Inrush Current Brownout）**：用 PMOS 负载开关给外部挂着 $22\,\mu\text{F}$ 去耦电容的蜂窝/传感器模块重新上电时，如果开关瞬间全导通（上升时间 $<10\,\mu\text{s}$），巨大的电容充电浪涌电流 $I_{\text{inrush}} = C \frac{dV}{dt}$ 会瞬间把高内阻纽扣电池（CR2032 内阻达 $15\sim 40\,\Omega$）拉垮触发 MCU 欠压复位（BOR）！必须选用带受控压摆率软启动（Controlled Slew Rate，$t_{\text{rise}} = 0.5\sim 2\text{ ms}$）的集成负载开关（如 TPS22916[3]）。

## 参考文献

[1] STMicroelectronics, *Application Note AN4899: STM32 Microcontroller GPIO Hardware Settings and Low-Power Consumption*, Rev. 3, 2022.
[2] Texas Instruments, *Application Report SLVA450A: Reducing Power Consumption in Battery-Powered Systems*, 2018.
[3] Texas Instruments, *TPS22916xx: 5.5-V, 2-A, 60-mΩ On-Resistance, Ultra-Low Leakage Load Switch Datasheet (SLVSD59C)*, 2020.
[4] Texas Instruments, *TPS7A02: Nanopower IQ, 25-nA, 200-mA, Low-Dropout Voltage Regulator Datasheet (SBVS384B)*, 2021.
