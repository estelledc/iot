---
schema_version: '1.0'
id: power-sequencing-multi-rail
title: 多路电源上电时序设计与保护
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - buck-converter-design-iot
  - decoupling-capacitor-placement
tags:
  - 上电时序
  - 多电源轨
  - 闩锁
  - 电源监控
  - 时序控制器
  - 复位
  - 欠压锁定
---
# 多路电源上电时序设计与保护

在基于异构多核 SoC（如 NXP i.MX8M、TI AM62x、STM32MP1）或 FPGA（如 AMD/Xilinx Zynq-7000）的工业物联网网关中，单颗主芯片往往划分出 **4 至 6 条独立供电轨**：内核轨 $V_{\mathrm{CORE}}$（$0.8\text{–}1.0\ \mathrm{V}$）、模拟/锁相环轨 $V_{\mathrm{PLL}}$（$1.8\ \mathrm{V}$）、内存接口轨 $V_{\mathrm{DDR}}$（$1.1\text{–}1.35\ \mathrm{V}$）以及外设输入输出轨 $V_{\mathrm{IO}}$（$3.3\ \mathrm{V}$）。如果硬件设计图省事把所有 DC-DC 的使能脚（`EN`）全部绑在输入总线上同时启动，或者只做了上电延迟却忽略了**意外拔电时的反向泄放顺序与外设信号倒灌**，现场就会爆发三类顽疾：**低温或快拔快插时偶发死机卡死在启动前（内部 POR 未触发）、eMMC/Flash 在掉电瞬间写坏分区表，甚至 CMOS 寄生可控硅被触发大电流闩锁（Latch-Up）永久烧穿芯片** [1, 2, 3]。

---

## 1. CMOS 寄生闩锁（Latch-Up）与电流倒灌物理机理

### 1.1 寄生 PNPN 晶闸管正反馈导通条件

在体硅 CMOS 工艺中，PMOS 制作在接高电位电源的 N 阱（N-Well）内，NMOS 制作在接地的 P 型衬底（P-Substrate）上。相邻的 $\mathrm{P}^+$ 源漏、N 阱、P 衬底与 $\mathrm{N}^+$ 源漏天然构成一对耦合的**寄生纵向 PNP 管与横向 NPN 管（即四层 PNPN 可控硅 SCR 结构）** [1, 5]：

```text
   V_IO / 外部引脚过压注入
          │
          ▼  (> V_well + 0.65 V 正偏导通!)
    [ P+ 源极 / ESD 钳位阳极 ]
          │
          ▼
    ┌── N-Well ──┐◄─── R_well ─── V_DD_Well (若该轨尚未上电处于 0 V 浮空/低阻!)
    │  寄生 PNP  │──────────┐
    └─────┬──────┘          │ 集电极电流灌入 P 衬底电阻 R_sub 抬高基极电位
          │                 ▼
          │          ┌── P-Sub ───┐
          └─────────►│  寄生 NPN  │─── R_sub ───► GND
                     └─────┬──────┘
                           ▼
                    形成 V_DD → GND 低阻死锁短路通路 (仅彻底断电可解除!)
```

当两个寄生双极晶体管的共射电流增益乘积满足 $\beta_{\mathrm{PNP}} \cdot \beta_{\mathrm{NPN}} \ge 1$，且注入电流在阱电阻 $R_{\mathrm{well}}$ 或衬底电阻 $R_{\mathrm{sub}}$ 上压降超过硅结开启电压 $V_{BE(\mathrm{on})} \approx 0.65\ \mathrm{V}$ 时，SCR 进入自持再生导通——即便外部过压瞬态消失，电源轨对地仍维持 $1\text{–}2\ \mathrm{V}$ 低阻大电流直至铝互连熔断烧毁 [1, 5]。

### 1.2 为什么多轨 SoC 普遍要求“Core 先于 I/O”或严格限制轨间压差？

SoC 数据手册对上电顺序的要求（例如 Xilinx Zynq-7000 规定上电顺序为 $V_{\mathrm{CCINT}}\ (1.0\ \mathrm{V}) \rightarrow V_{\mathrm{CCBRAM}}\ (1.0\ \mathrm{V}) \rightarrow V_{\mathrm{CCAUX}}\ (1.8\ \mathrm{V}) \rightarrow V_{\mathrm{CCO}}\ (3.3\ \mathrm{V})$，且下电顺序严格相反 [2]）直接来自三条内部电路硬边界：
1. **电平移位器（Level Shifter）控制权确定性**：I/O 缓冲器输出高阻（Hi-Z）还是推挽输出，由 $1.0\ \mathrm{V}$ 内核逻辑生成的使能信号经跨电压域电平移位器控制。若 $3.3\ \mathrm{V}$ $V_{\mathrm{CCO}}$ 先满电而 $1.0\ \mathrm{V}$ 内核为 $0\ \mathrm{V}$，电平移位器输入悬空不确定，外部几十个 GPIO 会在几毫秒内**随机乱吐 $3.3\ \mathrm{V}$ 毛刺**，误触发外部继电器、电机驱动半桥直通炸管或写乱总线 [2, 3]。
2. **内部跨电源域 ESD 二极管与轨间最大压差 $\Delta V_{\max}$**：许多多轨接口或双电压缓冲器内部存在跨接在 $V_{\mathrm{IO}}$ 与 $V_{\mathrm{AUX}}$ 之间的静电保护路径，手册规定任意时刻 $V_{\mathrm{IO}} - V_{\mathrm{AUX}} < 2.0\ \mathrm{V}$，违例即发生内部大电流串轨。
3. **外设带电倒灌产生“幽灵残压（Phantom Voltage）”锁死 POR**：即使电源树本身顺序正确，若板上某路一直由备用电池或外部 USB 串口模块供电的芯片把 `UART_TX = 3.3 V` 直接灌入尚未上电的主 MCU 引脚，电流会顺着引脚上拉 ESD 二极管倒灌进主芯片的 $V_{\mathrm{IO}}$ 电源母线，将 $V_{\mathrm{IO}}$ 顶在 $1.1\text{–}1.6\ \mathrm{V}$ 的半死不活残压上——下次正式上电时电压不从低于 $0.2\ \mathrm{V}$ 的零点单调爬升，**片上上电复位检测器（POR）因未跨过下限复位释放阈值而拒绝复位状态机**，整机假死！

---

## 2. 倒灌闩锁风险、浪涌电流与对称掉电泄放手算算例

### 2.1 不跳步算例一：外部 $3.3\ \mathrm{V}$ 串口倒灌电流与 JEDEC JESD78 闩锁边界校核

设某工业网关外接一颗独立供电的 RS-485 / 无线通信子卡，子卡先完成上电并将推挽输出信号线拉高至 $V_{\mathrm{ext}} = 3.3\ \mathrm{V}$（子卡输出内阻 $R_{\mathrm{out}} \approx 15\ \Omega$，串联匹配电阻 $R_s = 22\ \Omega$），而主控 SoC 的 $V_{\mathrm{IO}}$ 此时尚处于 $0\ \mathrm{V}$（或正被主动泄放管拉地）：
1. **计算经 SoC 引脚内部 ESD 上钳位二极管（正向压降 $V_F \approx 0.62\ \mathrm{V}$）注入芯片的稳态倒灌电流**：

    $$I_{\mathrm{inj}} = \frac{V_{\mathrm{ext}} - 0 - V_F}{R_{\mathrm{out}} + R_s} = \frac{3.30 - 0.62}{15 + 22} = \frac{2.68\ \mathrm{V}}{37\ \Omega} = \mathbf{72.4\ \mathrm{mA}}$$

2. **对照器件绝对最大额定值与高温闩锁阈值**：
    - 绝大多数工业 MCU/SoC 数据手册规定单引脚最大允许连续钳位注入电流 $\lvert I_{\mathrm{IK}} \rvert \le \mathbf{10\text{–}20\ \mathrm{mA}}$（$72.4\ \mathrm{mA}$ 超标 $3.6\times\text{–}7.2\times$，长期运行直接烧断内部 ESD 金属引线）；
    - 虽然工业芯片常温通过 JEDEC JESD78F Class I（$\pm 100\ \mathrm{mA}$）测试，但在 **Class II 高温工况（结温 $105\text{–}125\ ^\circ\mathrm{C}$）下，硅衬底电阻率上升且双极 $\beta$ 增大，闩锁触发阈值电流可下降 $30\%\text{–}50\%$** [1]；多根 SPI/UART 数据线同时倒灌极易突破阱电位触发门槛。
3. **硬件根治手段**：跨独立电源域的总线之间必须插入具备 **`Ioff`（Partial-Power-Down 局部掉电高阻隔离）** 特性的双电源电平转换/缓冲器（如 TI SN74AVC4T245 或 TXU0204）——只要任一侧 $V_{CC} = 0\ \mathrm{V}$，其两侧 I/O 自动呈现高阻无上钳位二极管通路，倒灌漏电流压低至 $< 5\ \mu\mathrm{A}$。

### 2.2 不跳步算例二：掉电顺序反转灾难与主动泄放（Active Discharge）电阻核算

很多团队精心用前级 `Power-Good (PG)` 级联了完美的上电顺序：$1.0\ \mathrm{V}$ 内核（输出总电容 $C_{\mathrm{core}} = 220\ \mu\mathrm{F}$，运行负载电流 $I_{\mathrm{core}} = 600\ \mathrm{mA}$）先上电 $\rightarrow$ $3.3\ \mathrm{V}$ I/O 轨（输出总电容 $C_{\mathrm{io}} = 100\ \mu\mathrm{F}$，轻载外设电流仅 $I_{\mathrm{io}} = 2.5\ \mathrm{mA}$）后上电。

**核算突然拔掉 $12\ \mathrm{V}$ 主电源适配器时的自然掉电时间**（假设两路 Buck 同时检测到 $12\ \mathrm{V}$ UVLO 停振关断）：
- **$1.0\ \mathrm{V}$ 内核轨跌至 $0.2\ \mathrm{V}$ 耗时**：

    $$\Delta t_{\mathrm{core}} \approx \frac{C_{\mathrm{core}} \cdot \Delta V_{\mathrm{core}}}{I_{\mathrm{core}}} = \frac{220 \times 10^{-6}\ \mathrm{F} \times (1.0 - 0.2)\ \mathrm{V}}{0.600\ \mathrm{A}} = \mathbf{0.293\ \mathrm{ms}}$$

- **$3.3\ \mathrm{V}$ I/O 轨自然跌至 $0.5\ \mathrm{V}$ 耗时**：

    $$\Delta t_{\mathrm{io,natural}} \approx \frac{C_{\mathrm{io}} \cdot \Delta V_{\mathrm{io}}}{I_{\mathrm{io}}} = \frac{100 \times 10^{-6}\ \mathrm{F} \times (3.3 - 0.5)\ \mathrm{V}}{0.0025\ \mathrm{A}} = \mathbf{112.0\ \mathrm{ms}}$$

- **失效诊断**：掉电瞬间顺序**彻底反转**！内核在 $0.3\ \mathrm{ms}$ 内就死透归零了，而 $3.3\ \mathrm{V}$ I/O 母线却在长达 **$111.7\ \mathrm{ms}$** 的时间窗口里孤零零地高悬在 $2\text{–}3\ \mathrm{V}$，每次拔插电源都在对芯片施加一次百毫秒级违例应力！
- **主动泄放闭环整改**：
    1. 在 $12\ \mathrm{V}$ 输入端配置大容量储能电容或分压提前量比较器（Early Power-Fail Warning，例如跌破 $9.0\ \mathrm{V}$ 立即告警，距离 Buck 最低工作输入 $4.5\ \mathrm{V}$ 留出 $15\ \mathrm{ms}$ 缓冲窗口）；
    2. 为 $3.3\ \mathrm{V}$ 轨选用带**片内主动泄放 MOSFET（Active Discharge，典型导通泄放电阻 $R_{\mathrm{dis}} = 20\ \Omega$）**的负载开关（如 TI TPS22919）或时序器（如 TI LM3880 [4] 反向关断序列）：一旦触发下电，先关断 $3.3\ \mathrm{V}$ 开关并闭合 $20\ \Omega$ 泄放管，其在 $3\tau$ 内泄放至 $5\%$（$0.16\ \mathrm{V}$）的时间为：

        $$t_{\mathrm{io,dis}} = 3 \cdot R_{\mathrm{dis}} \cdot C_{\mathrm{io}} = 3 \times 20\ \Omega \times 100 \times 10^{-6}\ \mathrm{F} = \mathbf{6.0\ \mathrm{ms}}$$

        同时泄放瞬间峰值脉冲功率 $P_{\mathrm{peak}} = \frac{3.3^2}{20} = 0.545\ \mathrm{W}$、总耗散单次能量仅 $E = \frac{1}{2} C_{\mathrm{io}} V^2 = \mathbf{0.545\ \mathrm{mJ}}$（片内小信号 MOS 管轻松承受）；待 $6\ \mathrm{ms}$ 后 $3.3\ \mathrm{V}$ 彻底泄净，时序器再拉低 $1.0\ \mathrm{V}$ 内核 `EN`，实现严格镜像对称的上下电闭环！

---

## 3. 四类工程实现拓扑与参考架构

| 时序控制拓扑 | 控制精度 | 支持对称反向掉电？ | 故障联动关断？ | 适用复杂度与工程评价 |
| :--- | :--- | :--- | :--- | :--- |
| **RC 阻容延时推 `EN`** | $\pm 25\%\text{–}40\%$（受电容公差与温漂支配） | **否**（快拔快插残压未放净必乱序！） | 否 | **量产严禁用于核心 SoC/FPGA**；仅限非关键外设浪涌错峰 |
| **前级 `PG` 链式级联 `EN`** | $\pm 3\%\text{–}8\%$（真正监测前级电压达标） | 否（仅管上电，掉电需外加监控） | 单向级联掉电 | 2–3 轨简单单向上电系统的最高性价比方案 [3] |
| **专用硬件时序器（如 LM3880 / ADM1186）** [4, 6] | $\pm 1\%\text{–}2\%$ 精密比较器 + 毫秒定时 | **是**（严格镜像逆序 `FLAG3→2→1`） | 支持任一轨欠压全局关断 | 3–6 轨工业网关与 FPGA 标准解，无需烧写复杂固件 |
| **配套集成 PMIC（如 TPS65219 / PCA9450）** | 寄存器/NVM OTP 固化状态机 | **是**（内置各轨主动泄放开关） | 支持看门狗、热关断与看门复位 | i.MX8M / AM62x 官方首选，单芯片包办多路 Buck+LDO+POR |

```text
12V_IN ──► [防反接理想二极管 LM74700 + TVS] ──┬──► [Early UVLO 比较器 (<9.0V 拉低 SEQ_EN)]
                                              │          │
                                              │          ▼
                                              │   [TI LM3880 三通道双向时序器]
                                              │     ├── FLAG1 (T+2ms)  ──► [Buck 1: 1.0V_CORE] ── PG1 ──┐
                                              │     ├── FLAG2 (T+12ms) ──► [Buck 2: 1.8V_AUX ] ── PG2 ──┼──► [与门 + 监控器 TPS3890]
                                              │     └── FLAG3 (T+22ms) ──► [Buck 3: 3.3V_IO  ] ── PG3 ──┘        │ (全部达标延后 20ms)
                                              └──────────────(任一轨供电；掉电按 FLAG3→2→1 逆序触发 20Ω 泄放)     ▼
                                                                                                            POR_RESET_N ──► SoC
```

---

## 4. 真实失效边界与示波器调测红线

1. **开漏 `PG` 上拉到了错误的电源轨导致超耐压击穿或死锁**
    - **失效机理**：DC-DC 的 `PG` 引脚是开漏（Open-Drain）输出。① 若把第 1 级 $5\ \mathrm{V}$ 预稳压器的 `PG` 直接上拉到 $5\ \mathrm{V}$ 再连给第 2 级低压芯核 Buck（如 TLV62569，`EN` 脚绝对最大耐压 $V_{\mathrm{IN}} + 0.3\ \mathrm{V}$ 或最高 $3.6\ \mathrm{V}$），当后级由 $3.3\ \mathrm{V}$ 母线供电时 `EN` 脚直接过压击穿；② 反之若把第 1 级的 `PG` 错误上拉到了第 2 级**自己的输出端**，第 2 级未启动输出为 $0\ \mathrm{V}$，`EN` 永远得不到高电平，全板陷入死锁无法开机！
    - **工程对策**：开漏 `PG` 应上拉至始终在线且不超过后级 `EN` 绝对耐压的独立辅助基准/前级低压轨，或经电阻分压限幅。
2. **预偏置启动（Pre-Biased Startup）同步整流下管反抽负尖峰**
    - **失效机理**：热重启或幽灵残压使输出电容上还留着 $1.2\ \mathrm{V}$ 残压时再次使能同步 Buck；若选用的廉价同步 Buck 不支持 **Pre-Biased Soft-Start**（软启动内部参考电压从 $0\ \mathrm{V}$ 爬升期间强制关闭下管同步整流 NMOS），下管一导通就会把输出电容上的 $1.2\ \mathrm{V}$ 残压猛烈倒抽回电感，在芯片供电脚拉出深达 $-0.5\ \mathrm{V}$ 的破坏性负电压尖峰！
3. **四通道示波器量产签核必测四张极端波形（不可只测常温冷开机）**
    - 必须同时挂接 `V_CORE`、`V_AUX/DDR`、`V_IO` 与 `POR_RESET_N` 四通道探头，逐项通过：① **单调性检查**（上升沿严禁出现回沟台阶，否则片内局部 POR 误动作）；② **满载与空载拔电逆序检查**（确认全过程 $V_{\mathrm{IO}} - V_{\mathrm{CORE}}$ 从未越界）；③ **快速抖动掉电重上电（Brownout Glitch Test）**：用可编程电源模拟电网闪断，将输入从 $12\ \mathrm{V}$ 跌至 $4.2\ \mathrm{V}$ 停留 $5\ \mathrm{ms}\text{、}20\ \mathrm{ms}\text{、}100\ \mathrm{ms}$ 后立即恢复 $12\ \mathrm{V}$ 连续循环 $500$ 次，验证 `POR_RESET_N` 每次均能可靠拉低并在所有轨稳定后干净释放 [2, 3]。

---

## 5. 参考文献

[1] JEDEC Solid State Technology Association. *JESD78F: IC Latch-Up Test*, 2022.
[2] AMD / Xilinx, Inc. *Zynq-7000 SoC DC and AC Switching Characteristics Data Sheet (DS191 /DS187)* & *7 Series FPGAs Packaging and Pinout (UG475, Power-On/Off Power Supply Sequencing)*, 2022.
[3] Texas Instruments. *Power-Supply Sequencing for FPGAs*, Application Report SLVA470A, 2017.
[4] Texas Instruments. *LM3880 Simple Power Sequencer Datasheet*, Document SNVS680H, 2021.
[5] Winningham, C. *A Study of the Latch-Up Phenomenon in CMOS Integrated Circuits*, Analog Devices Application Note AN-113.
[6] Analog Devices, Inc. *ADM1186 Quad Voltage Sequencer and Monitor with Programmable Timing Datasheet*, Rev. C.
