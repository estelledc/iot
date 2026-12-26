---
schema_version: '1.0'
id: failure-mode-analysis-fmea-iot
title: IoT硬件失效模式分析FMEA方法
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 18
prerequisites:
  - accelerated-life-testing-iot
  - derating-component-reliability
tags:
  - FMEA
  - DFMEA
  - RPN
  - 可靠性
  - 失效模式
  - IoT硬件
  - FTA
---

# IoT硬件失效模式分析FMEA方法

大多数中小型物联网硬件团队习惯在第一版试产（EVT/DVT）后靠“测出 Bug 再飞线改板”推进量产。但有一类灾难性缺陷在实验室几十台样机上根本测不出来——例如户外锂电池充电电路里的 NTC 温度检测电阻虚焊开路时，充电芯片误判电池处于极寒低温而停止保护、或者某批 MLCC 贴片电容因板弯裂纹短路引发锂电热失控起火。这类低概率高后果故障一旦在几万台出货设备中爆发，召回与安全赔偿足以瞬间摧毁整条产品线。

**设计失效模式与影响分析（DFMEA, Design Failure Mode and Effects Analysis）**是一种在**原理图冻结与 PCB 投板之前**执行的系统化**自底向上（Bottom-Up）**风险预审方法：逐个假设每一个元器件、接口或子模块发生开路、短路、参数漂移等失效，追踪它向上传导引发的整机后果，并用结构化优先级强制把高危单点失效在画板阶段消灭在萌芽中。

---

## 1. 为什么 AIAG-VDA (2019) 新版 FMEA 废除了传统的 RPN 乘积排序？

传统 FMEA 对每条失效链从 1 到 10 打三个分：**严重度 $S$（Severity）**、**发生度 $O$（Occurrence）**、**探测度 $D$（Detection，越高代表越难在出厂前发现）**，然后把三者相乘得到风险优先数：

$$
\mathrm{RPN} = S \times O \times D \in [1,\; 1000]
$$

**传统 $\mathrm{RPN}$ 乘积存在一个致命的数学盲区**——它把安全起火风险和外观瑕疵风险当成可线性抵消的算术因子：
- **失效条目 A（锂电池过充起火）**：$S = 10$（危及人身安全起火），$O = 2$（发生概率较低），$D = 2$（产线测试较易检出）$\implies \mathrm{RPN}_A = 10 \times 2 \times 2 = \mathbf{40}$；
- **失效条目 B（状态 LED 虚焊不亮）**：$S = 4$（轻微功能不便），$O = 5$（中等发生率），$D = 5$（目检易漏）$\implies \mathrm{RPN}_B = 4 \times 5 \times 5 = \mathbf{100}$！

按旧版“只整改 $\mathrm{RPN} > 80$”的机械门槛，团队会全力去修 LED 焊盘，却把会烧毁房屋的锂电池过充隐患（$\mathrm{RPN} = 40$）直接放行！

为此，北美汽车工业行动集团与德国汽车工业联合会于 2019 年联合发布 **AIAG-VDA FMEA 手册**，正式用**措施优先级（AP, Action Priority：高 `H` / 中 `M` / 低 `L`）逻辑查表**取代了简单乘法 $\mathrm{RPN}$：
- **严重度 $S \in \{9, 10\}$（涉及人身伤害或违背强制法规）拥有绝对一票否决权**：只要 $O \ge 2$ 且未做到绝对物理防错，无论 $D$ 多低，AP 直接定为 **`H`（高优先级，必须修改设计消除根因或增加冗余保护）**；
- 整改动作严格遵循优先级阶梯：**设计消除失效机理（降低 $S$ 或 $O$）$\gg$ 增加在线实时诊断/保护（降低 $S$）$\gg$ 仅靠增加产线人工检验（仅降低 $D$，最不可靠）**。

---

## 2. 实战案例：户外太阳能锂电 LoRa 传感器节点 DFMEA 核心表

下面针对一台典型的户外锂电物联网终端（包含电源入口与锂电充电管理、MCU 与看门狗、工业接口与无线射频）给出可直接套用的精简 DFMEA 工程工作表（体现整改前后的 $S/O/D$ 与 AP 演进）：

| 模块 / 器件 | 潜在失效模式 | 整机影响（本地 $\to$ 终端） | 潜在根因 | $S$ | 现行预防 / 探测措施 | $O$ | $D$ | 原 AP | **硬件设计整改措施** | 改后 $S/O/D$ | 新 AP |
|-------------|--------------|-----------------------------|---------|-----|---------------------|-----|-----|-------|---------------------|--------------|-------|
| **锂电充电 IC + NTC 测温** | NTC 焊点开路或排线脱落 | 充电管理误读极低温或高温，若未设硬件窗口锁定则低温大电流强充析锂起火 | 振动疲劳或组装漏插接插件 | **10** | 仅固件轮询 ADC 报警 | 3 | 6 | **H** | 选用原生带 JEITA 硬件 `TS` 窗口比较器的充电 IC（开路/短路硬件自动禁止充电），加独立二级双金属热熔断器 | $10/2/2$ | **L/M** (双层硬件防错) |
| **电源入口 $12\text{ V}$ 贴片 MLCC** | 陶瓷体机械应力裂纹导致**低阻短路** | 电源轨直接对地大电流短路，PCB 局部碳化冒烟起火 | 摆放离拼板 V-Cut 边缘 $< 2\text{ mm}$，分板折弯拉裂 | **9** | 无降额检查，仅普通直焊 | 4 | 7 | **H** | 入口必加保险丝/PTC 限流；改用软端头（Flex-Term）或串联双电容防单颗短路；MLCC 长边平行于 V-Cut 且退距 $\ge 5\text{ mm}$ | $6/2/3$ | **L** |
| **I²C 温湿度传感器** | 静电干扰导致从机拉死 `SCL/SDA` 低电平 | I²C 总线永久挂死，主控若死等则整机失联 | 户外探头线缆无 ESD 保护且固件无超时 | 7 | 仅芯片内置 HBM，无硬件断电控制 | 5 | 5 | **H** | 总线入口加 TVS + 限流电阻；传感器供电改由 MCU GPIO/PMOS 可控，检测超时后发 9 个 `SCL` 脉冲解锁或硬断电重启 | $4/2/3$ | **L** |
| **外部看门狗 / 主控晶振** | 低温 $-35^\circ\text{C}$ 外部高速晶振不起振 | 节点冷启动死机无法联网，需人工爬塔更换 | 晶振负载电容匹配裕量不足，负阻 $R_{\text{neg}} < 5\text{ ESR}$ | 7 | 常温桌面测试正常 | 4 | 8 | **H** | 实测负阻保证 $\ge 5\times \mathrm{ESR}$；开启片上 CSS 时钟失效自动切换内部 HSI 并结合片上 IWDG 复位 | $4/2/3$ | **L** |

---

## 3. DFMEA（自底向上）与故障树分析 FTA（自顶向下）的协同

单一使用 DFMEA 存在一个结构性盲区：**它天然只枚举单器件单一失效，很难发现“两件看似无害的小故障同时发生时引发的联合灾难”**（例如“主继电器触点粘连”**且**“电流检测分流器开路”同时发生）。
- **DFMEA（自底向上）**：从 BOM 里每颗器件/引脚出发，穷举单点失效模式，适合保证**覆盖度无遗漏**；
- **FTA 故障树分析（自顶向下）**：从顶层绝不允许发生的灾难事件（如“电池包热失控”或“阀门误开启”）出发，利用逻辑 `AND` 门与 `OR` 门逐层向下拆解，精准揪出所有**最小割集（Minimal Cut Sets）**与**共因失效（CCF，例如两路冗余保护共用同一颗 LDO 供电！）**。

高可靠工业与车规物联网硬件的标准评审流程是：**先画 FTA 锁定顶层安全红线与共因失效，再逐页原理图过 DFMEA 把具体器件降额、保护与诊断落地到 BOM 清单中**。

---

## 参考文献

1. AIAG & VDA. (2019). *Failure Mode and Effects Analysis: FMEA Handbook (Design FMEA, Process FMEA, Supplemental FMEA for Monitoring & System Response)* (1st ed.).
2. IEC 60812:2018. *Failure Modes and Effects Analysis (FMEA and FMECA)*. International Electrotechnical Commission.
3. IEC 61025:2006. *Fault Tree Analysis (FTA)*. International Electrotechnical Commission.
4. Carlson, C. S. (2012). *Effective FMEAs: Achieving Safe, Reliable, and Economical Products and Processes Using Failure Mode and Effects Analysis*. Wiley.
