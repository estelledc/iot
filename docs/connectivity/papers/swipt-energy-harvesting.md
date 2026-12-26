---
schema_version: '1.0'
id: swipt-energy-harvesting
title: 射频能量收集与通信一体化 SWIPT
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - noma-iot-access
tags:
  - SWIPT
  - 能量收集
  - WPT
  - 整流
  - Rate-Energy
  - Powercast
  - 无电池
---
# 射频能量收集与通信一体化 SWIPT

## 1. 工程痛点：从射频空间场强到微控制器稳定 3.3 V 供电的“三道硬件死关”

射频能量收集（RF Energy Harvesting, RFEH）与 SWIPT 试图让墙体内部、旋转电机轴上或混凝土桥梁里的传感器彻底告别电池，直接靠专用射频供电源（如 $915\ \text{MHz}$ Powercaster）或环境广播/Wi-Fi 射频波持续工作。但在把理论功率预算做成真实电路板时，绝大多数原型会卡死在三道硬件非线性门槛上：

1. **整流二极管开启压降死区（Dead Zone）**：在 $-20\ \text{dBm}$（$10\ \mu\text{W}$）入射功率下，匹配到 $50\ \Omega$ 天线端口的正弦波峰值电压仅为 $V_{\text{pk}} = \sqrt{2 \times 50 \times 10^{-5}} = \mathbf{31.6\ \text{mV}}$！这远低于普通硅二极管（$0.7\ \text{V}$）甚至零偏置肖特基二极管（如 SMS7630，$V_f \approx 0.15\ \text{V}$）的导通阈值，直流输出几乎为零。
2. **输入阻抗随功率剧烈漂移导致匹配失效**：整流二极管是强非线性器件，其等效复阻抗 $Z_{\text{rect}}(P_{\text{in}}, R_L)$ 随入射功率从 $-20\ \text{dBm}$ 变到 $0\ \text{dBm}$ 发生剧烈移动。在 $-10\ \text{dBm}$ 调到完美 $\text{S}_{11} < -20\ \text{dB}$ 的 LC 匹配网络，挪近一点到了 $+5\ \text{dBm}$ 时回波损耗就会恶化并反射掉一半能量。
3. **功率倒挂：射频输入几十微瓦 vs 无线芯片发射瞬时几十毫瓦**：哪怕环境能持续提供 $50\ \mu\text{W}$ 直流电，一颗 BLE 或 Sub-GHz 芯片发射一帧瞬间需要 $30\ \text{mW}$（高出 $600$ 倍！），绝不能直接供电，必须经过**高效率储能电容缓冲 + 滞回冷启动电源管理（PMIC）**实现“长时间细水长流蓄能 $\to$ 毫秒级脉冲爆发传感与通信”的间歇计算模式（Intermittent Computing）。

---

## 2. 整流天线（Rectenna）电路拓扑、非线性模型与电源管理流水线

```text
入射射频波 P_in (915 MHz / 2.4 GHz)
  │
  ▼ [50 Ohm 天线] ──► [高 Q 集总 LC 阻抗匹配网络 (把 31 mV 无源升压 3~5 倍!)]
  │
  ▼ [多级 Dickson / Greinacher 肖特基倍压整流桥]
  │   (RF-to-DC 转换效率 eta(P_in)，非线性先升后饱和)
  ▼ [超低静态电流 PMIC (如 TI BQ25570 / Powercast P2110B, I_q < 500 nA)]
  │   - MPPT 最大功率点跟踪 (维持整流输出处于最优负载电阻 R_opt)
  │   - 储能电容 C_store (低漏电钽电容/超级电容) 蓄能至 V_high (3.3 V)
  │   - 滞回比较器导通开关 ──► 向 MCU + 传感器 + 射频芯片脉冲供电 ──► 跌至 V_low (2.0 V) 关断重充！
```

### 2.1 非线性射频能量收集逻辑斯蒂模型（Boshkovska et al., IEEE CL 2015）

实测整流电路输出直流功率 $P_{\text{dc}}$ 并不随输入功率 $P_{\text{in}}$ 线性无限增长，而是受限于低压开启门限与高压二极管反向击穿饱和上限 $M_{\text{sat}}$，广泛采用 S 型逻辑斯蒂拟合方程精确建模：

$$P_{\text{dc}}(P_{\text{in}}) = \frac{\Psi(P_{\text{in}}) - M_{\text{sat}}\,\Omega}{1 - \Omega}, \qquad \Psi(P_{\text{in}}) = \frac{M_{\text{sat}}}{1 + e^{-a(P_{\text{in}} - b)}}, \qquad \Omega = \frac{1}{1 + e^{ab}}$$

其中 $M_{\text{sat}}$ 为单支路最大饱和直流功率，$a, b$ 由实测肖特基二极管倍压级数与负载阻抗拟合决定。当 $P_{\text{in}} \to 0$ 时 $P_{\text{dc}} \to 0$；当 $P_{\text{in}}$ 越过击穿点后 $P_{\text{dc}}$ 趋平锁定于 $M_{\text{sat}}$。

### 2.2 脉冲间歇工作周期与储能电容充放电方程

设储能电容容值为 $C$，PMIC 开启阈值电压为 $V_{\text{high}}$，欠压关断阈值电压为 $V_{\text{low}}$，则每次唤醒放出的可用有效能量为：

$$E_{\text{burst}} = \frac{1}{2} C \left(V_{\text{high}}^2 - V_{\text{low}}^2\right)$$

每次脉冲完成一次完整“MCU 启动 + 温湿度采样 + 射频发包”消耗能量 $E_{\text{task}}$（需满足 $E_{\text{burst}} \ge E_{\text{task}}$），若整流后净流入电容的平均充电功率为 $P_{\text{net}} = P_{\text{dc}} - P_{\text{leak}}$（扣去电容自漏电与 PMIC 静态功耗），则系统可持续运行的最短上报间隔（充电周期）为：

$$T_{\text{charge}} = \frac{E_{\text{burst}}}{P_{\text{dc}} - P_{\text{leak}}}$$

---

## 3. 不跳步手算算例：$915\ \text{MHz}$ Powercast 无线供电下无电池 BLE 传感器的实测上报周期账本

* **现场配置**：冷库货架顶部署一颗 FCC Part 15.247 合规的 $915\ \text{MHz}$ 专用射频发射器（Powercast TX91501，$\text{EIRP} = 36\ \text{dBm} = 4\ \text{W}$），向距离 $d = 4.0\ \text{m}$ 处的无电池温度传感器持续供能（标签配 $6\ \text{dBi}$ 定向贴片接收天线 + Powercast P2110B 射频收集芯片）。
* **实测组件参数**：
    - 室内额外多径/极化失配损耗 $L_{\text{misc}} = 3.0\ \text{dB}$；
    - 储能电容 $C = 220\ \mu\text{F}$（低漏电聚合物钽电容，漏电流 $I_{\text{leak}} = 1.0\ \mu\text{A}$ @ $3.0\ \text{V}$，即 $P_{\text{leak}} \approx 3.0\ \mu\text{W}$）；
    - PMIC 导通与关断电压：$V_{\text{high}} = 3.3\ \text{V}$，$V_{\text{low}} = 2.0\ \text{V}$；
    - 单次任务能耗（MCU 唤醒 + 读 I2C 温度 + 3 信道 BLE 广播发射 $0\ \text{dBm}$ 耗时 $5\ \text{ms}$）：$E_{\text{task}} = 180\ \mu\text{J}$。

1. **计算标签天线端口收到的射频功率 $P_{\text{in}}$**：
    - $915\ \text{MHz}$（$\lambda = 0.3279\ \text{m}$）在 $d = 4.0\ \text{m}$ 处自由空间路损：

        $$\text{FSPL}(4\ \text{m}) = 20\log_{10}\!\left(\frac{4\pi \times 4.0}{0.3279}\right) = 20\log_{10}(153.29) = \mathbf{43.71\ \text{dB}}$$

    - 到达 P2110B 射频输入引脚的功率：

        $$P_{\text{in}} = 36.0 + 6.0 - 43.71 - 3.0 = \mathbf{-4.71\ \text{dBm}} \quad (\approx 338.1\ \mu\text{W})$$

2. **计算整流输出的净直流充电功率 $P_{\text{net}}$**：
    - 查 P2110B 数据手册在 $-5\ \text{dBm}$ 输入处的实测 RF-to-DC 转换效率 $\eta \approx \mathbf{45\%}$：

        $$P_{\text{dc}} = 0.45 \times 338.1\ \mu\text{W} = \mathbf{152.1\ \mu\text{W}}$$

    - 扣除电容与 PMIC 静态损耗（$P_{\text{leak}} = 3.0\ \mu\text{W}$），净蓄能功率 $P_{\text{net}} = 152.1 - 3.0 = \mathbf{149.1\ \mu\text{W}}$。

3. **验证单次脉冲放能是否够发一帧，并计算稳定上报周期**：
    - 电容从 $3.3\ \text{V}$ 放电至 $2.0\ \text{V}$ 释放的有效能量：

        $$E_{\text{burst}} = \frac{1}{2} \times 220 \times 10^{-6} \times \bigl(3.3^2 - 2.0^2\bigr) = 110 \times 10^{-6} \times (10.89 - 4.00) = \mathbf{757.9\ \mu\text{J}}$$

        由于 $757.9\ \mu\text{J} \gg 180\ \mu\text{J}$（留有 $4.2$ 倍安全裕度，可轻松覆盖冷启动漏耗与连续 3 次广播），每次唤醒只需放出 $180\ \mu\text{J}$（电压仅微跌至 $3.04\ \text{V}$）即可立刻休眠续充！
    - 稳态连续上报周期：

        $$T_{\text{report}} = \frac{180\ \mu\text{J}}{149.1\ \mu\text{W}} = \mathbf{1.21\ \text{秒/次}}$$

4. **推演距离拉远至 $d = 12\ \text{m}$（$3$ 倍距离）的断崖恶化**：
    - 距离 $\times 3 \implies$ 路损剧增 $+9.54\ \text{dB}$，$P_{\text{in}}$ 暴跌至 **$-14.25\ \text{dBm}$**（$37.6\ \mu\text{W}$）；
    - 同时整流效率因跌入二极管非线性弱场区从 $45\%$ 腰斩至 $\eta \approx \mathbf{12\%}$！
    - 输出直流功率骤降至 $P_{\text{dc}} = 0.12 \times 37.6 = \mathbf{4.51\ \mu\text{W}}$，扣去 $3.0\ \mu\text{W}$ 漏电后仅剩 **$1.51\ \mu\text{W}$**！
    - 上报周期瞬间从 $1.21\ \text{s}$ 恶化 **$98$ 倍**至 **$119\ \text{秒/次}$**！再远 $2\ \text{m}$ 到达 $14\ \text{m}$，漏电流彻底吃光整流输出，节点永久无法开机！

---

## 4. 环境射频取能 vs 其他微能量收集源工程对比

| 环境能源类型 | 典型可用功率密度 | 能量收集转换效率 | 核心优势 | 致命短板 |
| --- | --- | --- | --- | --- |
| **专用近中场 RF (WPT/SWIPT)** | $10\ \mu\text{W} \sim 500\ \mu\text{W/cm}^2$（$1\text{–}5\ \text{m}$） | $20\% \sim 55\%$（高场强） | **全天候可控按需供能**，穿非金属外壳、暗室可用 | 距离平方衰减极快，受 FCC/ETSI EIRP 上限死锁 |
| **纯环境野生 RF (Wi-Fi/电视/基站)** | **$0.01\ \mu\text{W} \sim 1\ \mu\text{W/cm}^2$** | $< 5\% \sim 15\%$ | 无需部署专用发射源 | 功率密度极微弱，仅够极低频反向散射标签，带不动主动蓝牙发射 |
| **室内光伏 (非晶硅/钙钛矿)** | $10\ \mu\text{W} \sim 100\ \mu\text{W/cm}^2$（200–500 lux） | $10\% \sim 25\%$ | 成本低、输出电压高易冷启动 | 黑暗仓库、管道井、抽屉内部完全无光失效 |
| **热电温差 (TEG)** | $20\ \mu\text{W} \sim 1\ \text{mW/cm}^2$（$\Delta T = 5\text{–}15\ \text{K}$） | $1\% \sim 5\%$ | 贴附蒸汽管道/电机壳体极稳定 | 需要明显且持续的温度梯度，散热片体积大 |

---

## 5. 真实失效边界与硬件设计红线

1. **盲选超级电容的漏电流坑死微瓦级系统**：
    许多初学者随手焊一颗 $0.1\ \text{F}$ 廉价双电层超级电容，其标称稳态漏电流高达 $15\ \mu\text{A} \sim 50\ \mu\text{A}$（对应 $45\ \mu\text{W} \sim 150\ \mu\text{W}$ 内部自耗！）。如果远场整流输出只有 $40\ \mu\text{W}$，所有能量全被超级电容自己漏光，电压永远卡在 $0.8\ \text{V}$ 上不去。微瓦级 RF 取能必须选用漏电流 $< 1\ \mu\text{A}$ 的低漏电 MLCC/钽电容或固态微电池，容量精准卡在刚好够撑 $2 \sim 3$ 次任务脉冲即可。
2. **多径相消盲区（Null Spots）导致货架上部分标签永不醒来**：
    单频 $915\ \text{MHz}$ 连续波在金属货架间反射会形成间距半波长（$16.4\ \text{cm}$）的驻波波节，波节处场强暴跌 $25\ \text{dB}$。工业部署必须采用**跳频供能（FHSS 扫频发射）或圆极化天线 + 多点发射源**把驻波波节动态抹平。

---

## 参考文献

1. Powercast Corporation, *P2110B 915 MHz RF Powerharvester Receiver Datasheet*, Rev. D, Pittsburgh, PA, 2020.
2. Bruno Clerckx et al., "Fundamentals of Wireless Information and Power Transfer: From RF Energy Harvester Models to Signal and System Designs," *IEEE Journal on Selected Areas in Communications*, vol. 37, no. 1, pp. 4–33, Jan. 2019.
3. Elena Boshkovska, Derrick Wing Kwan Ng, Nikola Zlatanov, and Robert Schober, "Practical Non-Linear Energy Harvesting Model and Resource Allocation for SWIPT Systems," *IEEE Communications Letters*, vol. 19, no. 12, pp. 2082–2085, Dec. 2015.
4. Texas Instruments, *BQ25570 Nano-Power Boost Charger and Buck Converter for Energy Harvester Powered Applications*, SLUSAA3, 2019.
