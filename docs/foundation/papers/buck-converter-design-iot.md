---
schema_version: '1.0'
id: buck-converter-design-iot
title: Buck降压转换器在IoT设备中的设计要点
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites: UNKNOWN
tags:
  - Buck
  - 降压转换器
  - 轻载效率
  - EMI
  - 电感选型
  - CCM
  - PFM
---
# Buck降压转换器在IoT设备中的设计要点

## 1. 工程痛点：为什么标称 94% 效率的同步 Buck 降压芯片装进电池节点，休眠效率反而跌破 10%，且把旁边的 2.4 GHz 蓝牙与 ADC 吵得无法工作？

**同步降压转换器（Synchronous Buck Converter）** 是把 $12\text{–}24\text{ V}$ 工业母线或 $3.6\text{–}4.2\text{ V}$ 锂电池高效转为 $3.3\text{ V}/1.8\text{ V}$ 系统电源轨的主力引擎。相比 LDO（效率硬锁死在 $V_{\text{out}} / V_{\text{in}}$），Buck 在大压差、大电流下能将发热量砍掉 $80\%$ 以上。但在 IoT 硬件设计中，以下四个坑最容易引发整机返工：
1. **强制 PWM（FPWM）模式在微安休眠期白烧毫安电**：通用工业 Buck 在轻载下仍保持 $1\text{–}2\text{ MHz}$ 强制连续开关，仅 MOSFET 栅极充放电与磁芯损耗就吃掉 $3\text{–}10\text{ mA}$ 空载电流，一夜耗光传感器电池！
2. **PFM 省电模式引发音频/模拟前端低频啸叫与噪声污染**：开启轻载脉冲频率调制（PFM/Eco-Mode）后，开关频率会随负载跌落到 $2\text{–}20\text{ kHz}$ 可闻频段，输出纹波峰峰值从 $10\text{ mV}$ 暴涨至 $50\text{–}80\text{ mV}$，不仅陶瓷电容压电啸叫，还会直接把噪声灌进高灵敏度麦克风与精密 ADC！
3. **高 $di/dt$ 热环路（Hot Loop）布局过大导致辐射 EMI 超标 15 dB**：把输入陶瓷电容 `C_in` 放得离芯片 `VIN`/`GND` 焊盘超过 $10\text{ mm}$，输入高频断续脉冲电流环路立刻变成一根高效宽带环形发射天线，直接击毁 CE/FCC 辐射测试。
4. **忽略 MLCC 直流偏置降容（DC Bias Derating）**：选了一颗微型 `0402 10 μF / 6.3V X5R` 电容做 $3.3\text{ V}$ 输出滤波，实际上在 $3.3\text{ V}$ 偏压下该电容有效容值缩水至仅 **$2.2\ \mu\text{F}$**，导致环路相位裕度丧失、输出震荡发烫！

---

## 2. 同步 Buck 功率级拓扑、热环路解剖与 CCM/PFM 双模切换

```text
           高 di/dt 热环路 (Hot Loop: 必须收紧到 < 3 mm², 严禁穿孔绕远!)
        ┌───────────────────────────────────────────────┐
        ▼                                               │
  V_in ─┬─── [C_in 低ESR陶瓷] ──┬──► [上管 HS-MOSFET] ──┼──(SW 节点: 铜皮面积尽量小以防 dv/dt 辐射!)
        │        (紧贴引脚!)    │                       │        │
        │                       │                       │      [电感 L] ──┬──► V_out (3.3V)
        │                       │   [下管 LS-MOSFET] ◄──┘                 ├─── [C_out] ──► GND
        └───────────────────────┴─────────┴───────────────────────────────┴─── [R_fb1/R_fb2] (远离 SW!)
```

| 工作模式 | 开关频率行为 | $10\ \mu\text{A}$ 极轻载效率 | 输出纹波特性 | 典型 IoT 选型策略 |
|----------|--------------|------------------------------|--------------|-------------------|
| **强制 PWM（FPWM / CCM）** | 固定高频（如 $1.2\text{ MHz}$） | 极差（$<5\%$） | **极低且频谱干净**（$<10\text{ mV}_{\text{pp}}$，全在高频易滤除） | 市电供电网关、精密模拟/射频发射期间强制切入 |
| **自动 PFM/PWM 跳频（Eco-Mode）** | 重载定频 PWM；轻载降频脉冲突发（Burst） | **极高（如 TI `TPS62740` $I_q = 360\text{ nA}$，在 $10\ \mu\text{A}$ 下效率仍达 $85\%$！）** | 轻载纹波放大至 $25\text{–}60\text{ mV}_{\text{pp}}$，频谱宽 | 电池供电微安级无线节点首选（敏感 ADC/射频轨后级可再串一颗高 PSRR 低压差 LDO 净化！） |

---

## 3. 核心功率级公式与完整不跳步 Buck 设计手算算例

**工程设计目标**：将工业 $V_{\text{in}} = 12.0\text{ V}$ 母线降压至 $V_{\text{out}} = 3.3\text{ V}$，最大持续负载电流 $I_{\text{out, max}} = 1.5\text{ A}$，选用开关频率 $f_{\text{sw}} = 1.0\text{ MHz}$ 的同步 Buck 控制器（要求电感纹波率 $r = \Delta I_L / I_{\text{out, max}} \approx 30\%$，输出电压纹波 $\Delta V_{\text{out, pp}} \le 15\text{ mV}$）。

### 3.1 第一步：占空比 $D$ 与功率电感 $L$ 精确计算

理想稳态占空比（计入 $\eta \approx 92\%$ 损耗修正）：

$$D = \frac{V_{\text{out}}}{V_{\text{in}} \cdot \eta} = \frac{3.3}{12.0 \times 0.92} \approx \mathbf{0.299}$$

按目标电感纹波电流 $\Delta I_L = 0.30 \times 1.5\text{ A} = 0.45\text{ A}$，由伏秒平衡 $V_L = L \frac{di}{dt}$ 求所需最小电感量：

$$L = \frac{(V_{\text{in}} - V_{\text{out}}) \cdot D}{f_{\text{sw}} \cdot \Delta I_L} = \frac{(12.0 - 3.3) \times 0.299}{1.0 \times 10^6 \times 0.45} = \frac{2.601}{4.5 \times 10^5} \approx \mathbf{5.78\ \mu\text{H}}$$

向上选取标准屏蔽功率电感 **$L = 6.8\ \mu\text{H}$**，复核实际电感纹波电流与饱和电流红线：
- 实际纹波：$\Delta I_L = \frac{8.7 \times 0.299}{10^6 \times 6.8 \times 10^{-6}} = \mathbf{0.383\text{ A}}$；
- 稳态峰值电流：$I_{L, \text{peak}} = I_{\text{out, max}} + \frac{\Delta I_L}{2} = 1.50 + 0.192 = \mathbf{1.692\text{ A}}$；
- **饱和电流硬指标**：须留 $1.4\times$ 以上瞬态过流/高温降额裕量（或大于芯片内部峰值限流值 $I_{\text{lim}}$），选用 **$I_{\text{sat}} \ge 2.8\text{ A}$、低直流电阻 $\text{DCR} \le 45\text{ m}\Omega$** 的一体成型合金粉芯电感（避免普通铁氧体饱和时电感量断崖暴跌瞬间炸管！）。

### 3.2 第二步：输出电容 $C_{\text{out}}$ 纹波与直流偏置真实容值校验

输出电压纹波由电容充放电三角波分量与等效串联电阻（ESR）分量合成：

$$\Delta V_{\text{out, pp}} \approx \frac{\Delta I_L}{8 f_{\text{sw}} C_{\text{eff}}} + \Delta I_L \cdot \text{ESR}$$

若选用两颗并联的 `0805 22 μF / 16V X7R` MLCC（实查 $3.3\text{ V}$ 偏压下直流降容约 $20\%$，单颗有效 $17.6\ \mu\text{F}$，两颗并联有效容值 $C_{\text{eff}} = 35.2\ \mu\text{F}$，并联 $\text{ESR} \approx 2.5\text{ m}\Omega$）：

$$\Delta V_{\text{out, pp}} = \frac{0.383}{8 \times 10^6 \times 35.2 \times 10^{-6}} + 0.383 \times 0.0025 = 1.36\text{ mV} + 0.96\text{ mV} = \mathbf{2.32\text{ mV}_{\text{pp}}} \ll 15\text{ mV}$$

### 3.3 第三步：反馈分压电阻与轻载静态损耗校验

若芯片基准电压 $V_{\text{FB}} = 0.600\text{ V}$，由 $V_{\text{out}} = V_{\text{FB}}(1 + R_1 / R_2)$ 得 $R_1 / R_2 = (3.3 / 0.6) - 1 = 4.50$。对于普通市电网关，选 $R_2 = 10\text{ k}\Omega, R_1 = 45.3\text{ k}\Omega$（分压电流 $60\ \mu\text{A}$，抗噪强）；**但对于电池微安级节点**，必须把分压阻值放大至 $R_2 = 200\text{ k}\Omega, R_1 = 910\text{ k}\Omega$（分压电流压至仅 $3\ \mu\text{A}$，并在 $R_1$ 上并联 $15\text{–}33\text{ pF}$ 前馈电容 $C_{\text{ff}}$ 加速瞬态响应），或直接选用免外置分压电阻的**固定电压输出型号（如 `TPS62740` 内置管脚编程 $0\ \mu\text{A}$ 分压损耗！）**。

---

## 4. 生产级硬件布局四条生死线

1. **输入陶瓷电容 `C_in`（10 μF + 100 nF 0402）必须与芯片 `VIN` 和 `PGND` 摆在 PCB 同一面且引线总长 $<3\text{ mm}$**，彻底压缩高频脉冲电流的磁场环路面积；
2. **`SW` 开关节点铜皮面积越小越好**：`SW` 节点以每秒百万次在 $0\text{ V} \leftrightarrow 12\text{ V}$ 间高速跳变，是大面积电场天线！只需用短而粗的矩形铜皮紧连芯片 `SW` 脚与电感一端，**严禁在 `SW` 下方走任何模拟信号、反馈线或晶振线**；
3. **功率地 `PGND` 与模拟信号地 `AGND` 单点星形汇合**于输出电容负极地焊盘，防止安培级脉动地电流抬偏 `FB` 基准电位导致输出电压飘移；
4. **选屏蔽一体成型电感**：非屏蔽工字电感漏磁严重，放在 MCU 晶振或传感器附近会直接耦合出 $1\text{ MHz}$ 干扰谱线。

---

## 5. 真实失效边界与轻载/高压保护

1. **最小导通时间（$t_{\text{on, min}}$）撞墙引发跳脉冲（Pulse Skipping）**：
   如果试图在 $f_{\text{sw}} = 2.2\text{ MHz}$（周期 $454\text{ ns}$）下把 $24\text{ V}$ 直接一步降到 $1.8\text{ V}$（需要占空比 $D = 7.5\%$，导通脉宽仅 **$34\text{ ns}$**！），而多数普通 Buck 芯片的硬件最小可控导通时间为 $t_{\text{on, min}} \approx 60\text{–}80\text{ ns}$，芯片根本关不断上管，被迫进入不规则跳频导致纹波剧增！大降压比（$V_{\text{in}} / V_{\text{out}} > 8$）必须把开关频率降至 $300\text{–}500\text{ kHz}$ 或采用 $24\text{ V} \to 5\text{ V} \to 1.8\text{ V}$ 两级降压。
2. **输入长导线热插拔 LC 谐振过压炸芯片**：
   把 $24\text{ V}$ 工业适配器通过 $1.5\text{ m}$ 导线（引线电感约 $1.5\ \mu\text{H}$）带电插入全贴片低 ESR MLCC 输入端时，导线电感与 MLCC 发生剧烈欠阻尼 LC 串联谐振，输入瞬间电压直接翻倍冲上 **$48\text{ V}$** 击穿 $30\text{ V}$ 耐压 Buck 芯片！长线供电入口必须并联一颗高 ESR 阻尼电解电容（$47\text{–}100\ \mu\text{F}$）或 TVS 管吸收热插拔振铃。

---

## 参考文献

[1] Texas Instruments, *Basic Calculation of a Buck Converter's Power Stage*, Application Report SLVA477B, 2015.  
[2] Texas Instruments, *TPS62740: 360-nA IQ Step-Down Converter for Low-Power Wireless Applications Datasheet*, Document SLVSB02B, 2014.  
[3] Analog Devices, *AN-136: Input Filter & Hot-Plug Ceramic Capacitor Ringing Damping for Switching Regulators*, Application Note, 2018.  
[4] R. W. Erickson and D. Maksimovic, *Fundamentals of Power Electronics*, 3rd ed., Springer, 2020 (Chapter 2 & Chapter 5: Buck CCM/DCM).
