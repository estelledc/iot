---
schema_version: '1.0'
id: wireless-charging-iot
title: 物联网设备无线充电技术与线圈设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lithium-battery-charging-profile
  - emc-fundamentals-iot-device
tags:
  - 无线充电
  - Qi
  - 感应耦合
  - 线圈设计
  - WPT
  - 电池充电
  - IoT
---
# 物联网设备无线充电技术与线圈设计

在需要 IP68 全密封防腐蚀的智能电动牙刷、水下传感采集浮标、防爆工业巡检手持机以及无裸露金属触点的智能戒指中，传统 USB-C 充电口或弹簧 pogo 触点是整机防水密封最薄弱的漏水点与电化学腐蚀故障源。**近场磁感应 / 磁共振无线能量传输（Inductive / Magnetic Resonant WPT）**通过在底座发射线圈（TX）与终端接收线圈（RX）之间建立交变磁场，实现了全塑封无孔隔空补能。

然而，将面向大尺寸智能手机的 **Qi（WPC）无线充电**直接搬到体积仅硬币大小、内部紧贴锂电池与金属屏蔽罩的微型 IoT 节点上，常常遭遇三连击：小线圈耦合系数 $k$ 骤降导致效率跌破 $40\%$、线圈紧贴电池铝壳产生剧烈涡流发热触发过温保护、以及异物检测（FOD）参数没调准导致底座把合法设备当成金属硬币拒绝供电。攻克这些硬件瓶颈必须从耦合谐振品质因数方程、平面线圈电感计算、铁氧体磁屏蔽片选型和带内反向散射控制环路入手。

---

## 1. 近场磁耦合谐振效率方程与 Qi / Qi2 标准架构

### 1.1 耦合系数 $k$、品质因数 $Q$ 与最大链路效率闭式解

发射线圈（自感 $L_1$、等效串联电阻 $R_1$、无载品质因数 $Q_1 = \frac{\omega L_1}{R_1}$）与接收线圈（$L_2, R_2, Q_2 = \frac{\omega L_2}{R_2}$）通过互感 $M = k \sqrt{L_1 L_2}$ 耦合（$k \in [0, 1]$ 为磁耦合系数）。在双侧串联-串联（SS）或串联-并联（SP）谐振调谐至角频率 $\omega_0 = \frac{1}{\sqrt{L_1 C_1}} = \frac{1}{\sqrt{L_2 C_2}}$ 时，定义系统核心无量纲**磁耦合优值因子（Figure of Merit）$U$**：

$$
U = k \sqrt{Q_1 Q_2}
$$

当接收端匹配至最优等效交流负载电阻 $R_{L,\text{opt}} = R_2 \sqrt{1 + U^2}$ 时，线圈间（不含逆变与整流损耗）的**理论最大能量传输效率 $\eta_{\max}$** 为：

$$
\eta_{\max} = \frac{U^2}{\left( 1 + \sqrt{1 + U^2} \right)^2}
$$

这一简洁方程揭示了近场无线充电的根本设计哲学：
- **紧耦合磁感应（如 WPC Qi，工作频段 $110\sim 205\text{ kHz}$ BPP / $360\text{ kHz}$ Qi2 MPP）**：线圈间距通常仅 $2\sim 6\text{ mm}$，$k \approx 0.4\sim 0.7$，线圈 $Q$ 值只需 $30\sim 80$，优值 $U \approx 20\sim 40$，纯线圈传输效率轻松超过 **$90\%$**（整机端到端效率 $70\%\sim 82\%$）；
- **松耦合磁共振（如 AirFuel Resonant / NFC WLC $6.78\text{ MHz}$ 或 $13.56\text{ MHz}$）**：当线圈拉开至数厘米或微型戒指天线尺寸极小导致 $k$ 跌至 $0.05\sim 0.15$ 时，必须把工作频率抬高至 MHz 级以制造出 $Q \ge 100\sim 250$ 的高 $Q$ 谐振线圈，强行维持 $U = k \sqrt{Q_1 Q_2} > 5$ 才能保住 $> 65\%$ 的链路效率！

### 1.2 Qi 闭环稳压与带内反向散射通信机制

```text
【发射端 TX 底座】                                      【IoT 接收端 RX (如 TI BQ51013B / ST STWLC38)】
DC 电源 ──► [全桥/半桥逆变器] ──► [C_tx]──[L_tx]  ════►  [L_rx]──[C_rx] ──► [同步全桥整流] ──► [LDO/Buck] ──► 锂电池充电
               ▲                    (110~205 kHz) 气隙         │                                 ▲
               │                                               ▼                                 │
        [PID 调频/调压] ◄── [线圈电流/电压 ASK 解调] ◄═══ [并联调制电容/电阻开关 C_mod] ◄── [2 kbps 误差控制包 CEP]
```

Qi 系统无需额外蓝牙/Wi-Fi 模块即可完成精密功率闭环：接收芯片每 $250\text{ ms}$ 周期性地通过快速切换并联在接收谐振槽上的调制电容（**ASK 负载反向散射调制**，数据率 $2\text{ kbps}$ 差分双相编码），向发射底座回传**控制误差包（Control Error Packet, CEP）**与**实测接收功率包（Received Power Packet, RPP）**。发射底座解调后微调逆变器开关频率（向谐振峰靠拢增大功率，远离谐振峰减小功率）或输入电压，将接收端整流电压精准钉死在目标值。

---

## 2. 微型 IoT 接收线圈（PCB 平面螺旋 vs 利兹线绕线）与磁屏蔽设计

### 2.1 PCB 平面螺旋线圈电感估算（Modified Wheeler 公式）

对于超薄穿戴手环与紧凑传感器，可将接收线圈直接印制在 2 层/4 层 PCB 上（或 FPC 柔性板）。正方形/圆形平面螺旋线圈的电感 $L$（单位：$\text{nH}$）可用经典的 **Mohan / Modified Wheeler 闭式公式**估算：

$$
L = K_1 \, \mu_0 \, \frac{N^2 \, d_{\text{avg}}}{1 + K_2 \, \rho}, \qquad d_{\text{avg}} = \frac{d_{\text{out}} + d_{\text{in}}}{2}, \qquad \rho = \frac{d_{\text{out}} - d_{\text{in}}}{d_{\text{out}} + d_{\text{in}}}
$$

其中圆形螺旋常数 $K_1 = 2.25, K_2 = 3.55$（正方形 $K_1 = 2.34, K_2 = 2.75$），$N$ 为匝数，$\rho$ 为填充比。
**工程取舍**：普通 $1\text{ oz}$（$35\,\mu\text{m}$）PCB 平面铜箔在 $100\sim 200\text{ kHz}$ 下直流电阻 $R_{\text{DC}}$ 往往高达 $1.5\sim 4.0\,\Omega$（导致 $Q$ 值偏低仅 $5\sim 15$，只适合 $< 1\text{ W}$ 的 NFC WLC $13.56\text{ MHz}$ 或超微功率应用）；若充电功率达到 **$2.5\sim 15\text{ W}$**，必须选用多股绞合绝缘漆包线绕制的**利兹线（Litz Wire）空心扁平线圈**以同时压低直流电阻与趋肤/邻近效应交流损耗！

### 2.2 为什么接收线圈背面必须紧贴铁氧体磁屏蔽片（Ferrite Sheet）？

在智能手表或紧凑 IoT 节点中，接收线圈背面距离 $1\text{ mm}$ 处就是金属锂聚合物电池铝塑包装膜或主板的完整铜地平面！如果没有磁屏蔽层：
1. 交变磁力线直接穿入电池铝膜与 PCB 铺铜，根据楞次定律激发出剧烈的**反向涡流（Eddy Current）**；
2. 涡流一方面产生反向抵消磁场把有效电感 $L_2$ 砍掉 $30\%\sim 50\%$（谐振点严重偏谐失配！），另一方面把发射功率直接转化为电阻焦耳热，**几分钟内把锂电池烤至 $> 60\,^\circ\text{C}$ 引发鼓包起火风险**！
- **铁律**：接收线圈与电池/主板之间**必须全覆盖贴合一层厚度 $0.1\sim 0.3\text{ mm}$ 的高导磁率、低磁芯损耗烧结铁氧体或纳米晶磁屏蔽片**（如 TDK `IFL` / Wurth `WE-FSFS`，在 $150\text{ kHz}$ 下 $\mu' \approx 120\sim 300, \mu'' < 5$），为磁力线提供低磁阻闭合回路，既完全屏蔽背面涡流，又将线圈互感耦合系数提升 $20\%\sim 35\%$。

---

## 3. 最小手算算例：松耦合微型线圈效率对比、双谐振电容计算与 FOD 异物热耗预算

### 3.1 算例一：微型 IoT 节点低耦合系数（$k = 0.25$）下，PCB 铜线圈 vs 利兹线线圈的效率分水岭

设某防水工业手环接收线圈外径仅 $18\text{ mm}$，发射底座线圈 $Q_1 = 60$，隔着 $4\text{ mm}$ 塑料防水壳实测耦合系数 $k = 0.25$：
1. **方案 A（廉价 $1\text{ oz}$ PCB 平面印制线圈，$L_2 = 12\,\mu\text{H}, R_2 = 2.2\,\Omega$ @ $150\text{ kHz}$）**：
    - 接收线圈品质因数 $Q_{2,A} = \frac{2\pi (1.5\times 10^5)(12\times 10^{-6})}{2.2} = \mathbf{5.14}$；
    - 优值因子 $U_A = 0.25 \sqrt{60 \times 5.14} = \mathbf{4.39}$；
    - 理论线圈极限效率：

        $$\eta_{\max,A} = \frac{4.39^2}{(1 + \sqrt{1 + 4.39^2})^2} = \frac{19.27}{(1 + 4.502)^2} = \frac{19.27}{30.27} = \mathbf{63.7\%}$$

    - 叠加整流与稳压损耗后整机效率跌破 **$50\%$**，充 $2.5\text{ W}$ 电发热量高达 $2.5\text{ W}$，手环烫手！
2. **方案 B（改用 40 股细利兹线扁平绕线线圈 + $0.2\text{ mm}$ 铁氧体背衬，$L_2 = 12\,\mu\text{H}, R_2 = 0.35\,\Omega$ @ $150\text{ kHz}$）**：
    - 接收品质因数跃升至 $Q_{2,B} = \frac{11.31}{0.35} = \mathbf{32.3}$；
    - 优值因子 $U_B = 0.25 \sqrt{60 \times 32.3} = \mathbf{11.0}$；
    - 理论线圈极限效率飙升至：

        $$\eta_{\max,B} = \frac{11.0^2}{(1 + \sqrt{1 + 11.0^2})^2} = \frac{121.0}{(12.045)^2} = \mathbf{83.4\%}$$

    - 仅更换线圈材质就将废热削减了超过一半！

### 3.2 算例二：TI `BQ51013B` Qi 接收端双谐振电容 $C_1$（主谐振）与 $C_2$（检测谐振）精确配值

依据 WPC Qi 规范（及 TI `BQ51013B` Datasheet Section 9.2），接收端在 $L_s$ 串联主谐振电容 $C_1$（调谐至工作频点 $f_s = 100\text{ kHz}$），同时还需并联一颗辅助检测电容 $C_2$ 使并联谐振落于 **$f_d = 1.0\text{ MHz}$**（供底座在待机微功耗 Ping 阶段精准区分合法 Qi 设备与金属硬币！）。设贴上铁氧体并装入成品外壳后用 LCR 电桥在 $100\text{ kHz}$ 实测的**真实在板电感** $L_s' = 14.0\,\mu\text{H}$（注意：**绝不能拿裸线圈标称电感算电容**，贴上铁氧体会使电感暴增 $30\%\sim 50\%$！）：

1. **主串联谐振电容 $C_1$（选耐压 $\ge 50\text{ V}$ 的低损耗 C0G/NP0 陶瓷电容！严禁用 X5R/Y5V，否则大交流电压下直流偏置效应导致容值暴跌谐振漂移）**：

    $$C_1 = \frac{1}{(2\pi f_s)^2 L_s'} = \frac{1}{(2\pi \times 10^5)^2 \times 14.0\times 10^{-6}} = \mathbf{180.9\text{ nF}} \quad (\text{选用 } 100\text{ nF} + 82\text{ nF}\text{ C0G 并联})$$

2. **辅助并联检测电容 $C_2$**（满足 $f_d = \frac{1}{2\pi \sqrt{L_s' \frac{C_1 C_2}{C_1 + C_2}}} = 1.0\text{ MHz}$）：

    $$C_2 = \left[ (2\pi f_d)^2 L_s' - \frac{1}{C_1} \right]^{-1} = \left[ (2\pi\times 10^6)^2 (14\times 10^{-6}) - \frac{1}{1.809\times 10^{-7}} \right]^{-1} = \mathbf{1.83\text{ nF}} \quad (\text{选标准 } 1.8\text{ nF}\text{ C0G})$$

---

## 4. 异物检测（FOD）与微型 IoT 失效边界

1. **金属异物检测（Foreign Object Detection, FOD）漏报与误报**：若一枚一元硬币或金属回形针掉在无线充电座与设备之间，强交变磁场会在硬币内产生数瓦涡流热，几十秒内即可熔化外壳。Qi 通过**功率损耗账本法**拦截异物：$P_{\text{loss}} = P_{\text{tx,out}} - P_{\text{rx,reported}}$；一旦核算的未知损耗超过阈值（如 $350\sim 500\text{ mW}$）底座立即停机闪烁告警。如果工程师在设计接收板时忘了按实测整流损耗标定 `FOD` 校准电阻（导致接收端上报的 `RPP` 偏低），底座就会把自家正常设备误杀为金属异物反复断充！
2. **NFC 无线充电（NFC WLC, $13.56\text{ MHz}$）替代 Qi 的微型化边界**：对于尺寸小于 $15\text{ mm}$、功率需求仅 $0.25\sim 1.0\text{ W}$ 的超微型蓝牙耳塞、智能戒指或触控笔，强塞一颗 $150\text{ kHz}$ Qi 线圈太厚太大；此时应切换至 **NFC Forum WLC（Wireless Charging Specification）**——直接复用设备原有的超薄 $13.56\text{ MHz}$ NFC 柔性天线，既完成近场配对鉴权又同步完成最高 $1\text{ W}$ 无线充电。
3. **充电时的传感器 EMI 干扰与磁力计饱和**：$110\sim 360\text{ kHz}$ 的安培级交变充电电流会在设备内部激发强烈近场交变磁场，不仅会彻底饱和板载三轴地磁传感器（并可能磁化附近铁磁件留下永久硬磁偏置），还会耦合进高阻抗模拟传感器与音频麦克风。固件应在检测到充电器接入（`CHG_OK`）时自动暂停磁力计标定与敏感微弱传感采集。

---

## 参考文献

1. Wireless Power Consortium (WPC), *Qi Wireless Power Transfer System Specification* (Version 1.3.2 & Qi2 Magnetic Power Profile / MPP), 2023.
2. Kurs, A., Karalis, A., Moffatt, R., Joannopoulos, J. D., Fisher, P., & Soljačić, M., "Wireless Power Transfer via Strongly Coupled Magnetic Resonances," *Science*, vol. 317, no. 5834, pp. 83–86, 2007.
3. Mohan, S. S., Hershenson, M. D. M., Boyd, S. P., & Lee, T. H., "Simple Accurate Expressions for Planar Spiral Inductances," *IEEE Journal of Solid-State Circuits*, vol. 34, no. 10, pp. 1419–1424, 1999.
4. Texas Instruments, *BQ51013B: Highly Integrated Wireless Receiver Power Supply Datasheet* (SLUSB62D: Dual-Resonant `C1`/`C2` Tuning & FOD Calibration), 2016.
5. NFC Forum, *Wireless Charging Specification (WLC) Version 2.0* (13.56 MHz Ultra-Compact IoT Charging up to 1 W), 2021.
