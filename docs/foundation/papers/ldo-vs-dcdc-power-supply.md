---
schema_version: '1.0'
id: ldo-vs-dcdc-power-supply
title: LDO与DC-DC电源转换器效率对比与选型
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 15
prerequisites:
  - buck-converter-design-iot
tags:
  - LDO
  - DC-DC
  - 降压转换
  - 电源效率
  - 低功耗IoT
  - 纹波噪声
---
# LDO与DC-DC电源转换器效率对比与选型

把一节标称 $3.7\text{ V}$（满电 $4.2\text{ V}$）的锂离子电池降压为 $1.8\text{ V}$ 给传感器与无线微控制器供电时，若随便抓一颗经典低压差线性稳压器（Low-Dropout Regulator, LDO，如 `AMS1117-1.8`），会同时踩中两个致命陷阱：第一，满载压差 $(3.7 - 1.8)\text{ V} = 1.9\text{ V}$ 全部在调整管上转化为焦耳热，能量转换效率不到 $49\%$；第二，哪怕后级 MCU 进入 $1\,\mu\text{A}$ 深度休眠，`AMS1117` 自身高达 **$5\text{ mA}$** 的静态地电流（Ground/Quiescent Current, $I_q$）也会在几天内抽干整块电池。反之，若为了追求 $92\%$ 的峰值效率把同步降压开关转换器（Synchronous Buck DC-DC）直连到高精度 24-bit ADC 或射频低噪声放大器（LNA）电源脚，毫伏级的开关纹波与 $\text{MHz}$ 谐波又会把有效位数（ENOB）和接收灵敏度彻底污染。

因此，物联网电源树选型从来不是背诵“DC-DC 比 LDO 效率高”的教条，而是同时求解**全周期任务加权效率、封装热阻结温上限与频域电源抑制比（PSRR）**三道定量方程。本文推导计入 $I_q$ 的精确效率与电感纹波方程，并用真实超低功耗芯片（TI `TPS7A02` vs `TPS62840`）逐步手算睡眠/活跃双态电池电流账本与热关断边界。

---

## 1. 物理机理与核心电路方程

### 1.1 LDO 线性稳压：欧姆分压耗散、热阻结温与高频 PSRR 退化

现代超低功耗 CMOS LDO 由带隙基准（$V_{\text{ref}}$）、微功耗误差放大器、PMOS 串联调整管（Pass FET）与反馈电阻分压网络构成：

```text
V_in ----+----[ PMOS Pass FET (可变沟道电阻 R_pass) ]----+----+-----> V_out (负载电流 I_L)
         |                       ^                      |    |
         |                       | 栅极负反馈驱动        [R1] [C_out]
         +--> [V_ref + 误差放大器 (自身消耗静态电流 I_q)]<-+    |
                                 |                      [R2] |
                                GND <--------------------+----+
```

1. **全量程精确效率方程（含轻载 $I_q$ 项）**：
    输入端总电流为 $I_{\text{in}} = I_L + I_q$，因此任意负载电流 $I_L$ 下的真实效率 $\eta_{\text{LDO}}$ 为：

    $$\eta_{\text{LDO}}(I_L) = \frac{P_{\text{out}}}{P_{\text{in}}} = \frac{V_{\text{out}} I_L}{V_{\text{in}} \left(I_L + I_q\right)}$$

    - 重载极限（$I_L \gg I_q$）：$\eta_{\text{LDO}} \approx \frac{V_{\text{out}}}{V_{\text{in}}}$，效率上限被输入输出电压比死死卡住；
    - 微安级休眠极限（当 $I_L$ 与 $I_q$ 同量级）：若 $I_L = 1\,\mu\text{A}$ 而选用了 $I_q = 50\,\mu\text{A}$ 的普通 LDO，哪怕 $V_{\text{in}} = 3.3\text{ V} \to V_{\text{out}} = 3.0\text{ V}$ 压差极小，真实效率也暴跌至 $\frac{3.0 \times 1}{3.3 \times 51} = \mathbf{1.78\%}$！
2. **最小压差（Dropout Voltage）与封装结温方程**：
    当电池放电使 $V_{\text{in}}$ 逼近 $V_{\text{out}}$ 时，误差放大器将 PMOS 栅极拉到最低，PMOS 退入深线性欧姆区，维持稳压所需的最小压差为 $V_{\text{DO}} = I_L \cdot R_{\text{DS(on),pass}}$；一旦 $V_{\text{in}} < V_{\text{out}} + V_{\text{DO}}$，环路失去增益，输出跟随输入直接塌陷且纹波原样直通。芯片内部热耗散功率 $P_D$ 与稳态硅片结温 $T_J$ 为：

    $$P_{D,\text{LDO}} = \left(V_{\text{in}} - V_{\text{out}}\right) I_L + V_{\text{in}} I_q, \qquad T_J = T_A + P_{D,\text{LDO}} \cdot R_{\theta\text{JA}}$$

3. **PSRR（电源抑制比）的频域盲区**：
    手册首页宣传的“$\text{PSRR} = 75\text{ dB}$”通常仅在 $100\text{ Hz}\text{--}1\text{ kHz}$ 低频成立！随着频率升高超过误差放大器的单位增益带宽（超低 $I_q$ LDO 的环路带宽往往只有 $10\text{--}100\text{ kHz}$），主动负反馈彻底失效，$1\text{--}3\text{ MHz}$（恰好是前级 DC-DC 的开关基波频率！）处的纹波衰减几乎只能靠输出陶瓷电容 $C_{\text{out}}$ 的阻抗分压，实测 PSRR 常跌至 **$15\text{--}30\text{ dB}$** [3]。

### 1.2 同步降压 DC-DC（Synchronous Buck）：电感伏秒平衡与 PWM/PFM 双模切换

同步降压转换器用上管高侧开关（HS-FET，导通占空比 $D$）与下管同步整流开关（LS-FET，导通 $1-D$）交替把 $V_{\text{in}}$ 斩波为方波，经功率电感 $L$ 与输出电容 $C_{\text{out}}$ 无损储能滤波后还原为直流 $V_{\text{out}}$：

```text
V_in ----[ HS-FET (导通 D*T_sw) ]----+----[ 功率电感 L, DCR ]----+-----> V_out
                                    |  SW 开关节点               |
                                 [ LS-FET ]                   [C_out, ESR]
                                 (导通 (1-D)*T_sw)               |
                                    |                            |
                                   GND <-------------------------+
```

1. **连续导通模式（CCM）伏秒平衡与电感电流纹波 $\Delta I_L$**：
    稳态下电感两端单周期净磁链增量为零：$(V_{\text{in}} - V_{\text{out}}) D T_{\text{sw}} = V_{\text{out}}(1 - D) T_{\text{sw}}$（忽略导通压降时 $D = \frac{V_{\text{out}}}{V_{\text{in}}}$）。开关频率 $f_{\text{sw}} = 1/T_{\text{sw}}$ 下的峰峰值电感纹波电流 $\Delta I_L$ 与输出电压纹波 $\Delta V_{\text{out}}$ 为：

    $$\Delta I_L = \frac{\left(V_{\text{in}} - V_{\text{out}}\right) D}{f_{\text{sw}} L} = \frac{V_{\text{out}}\left(V_{\text{in}} - V_{\text{out}}\right)}{V_{\text{in}} f_{\text{sw}} L}, \qquad \Delta V_{\text{out}} \approx \Delta I_L \left(R_{\text{ESR}} + \frac{1}{8 f_{\text{sw}} C_{\text{out}}}\right)$$

    当负载电流降至临界值 $I_{L,\text{crit}} = \frac{1}{2}\Delta I_L$ 以下时，电感电流在周期末归零，进入断续导通模式（DCM）。
2. **为什么 IoT 专用 Buck 必须具备自动 PFM（脉冲频率调制）模式？**
    同步 Buck 的损耗由导通欧姆损耗 $P_{\text{cond}} = I_{L,\text{rms}}^2 (R_{\text{DS(on)}} + R_{\text{DCR}})$ 与**固定频率开关损耗** $P_{\text{sw}} = \left(Q_{g,\text{tot}} V_{\text{drv}} + \frac{1}{2} C_{\text{oss}} V_{\text{in}}^2\right) f_{\text{sw}}$ 组成。若强制固定 $f_{\text{sw}} = 2\text{ MHz}$ 连续开关（Forced PWM），单是每秒两百万次充放栅极电荷就要白白消耗数毫安电流，微安负载下效率趋近于 $0\%$！
    现代纳安级 Buck（如 TI `TPS62840` [2]）在轻载下自动切入 **PFM / 滞回休眠模式**：向 $C_{\text{out}}$ 打入一串短脉冲将电压充高约 $1\%$ 后立即关断上下管与振荡器，仅留 **$I_q = 60\text{ nA}$** 的超低功耗比较器监视 $V_{\text{out}}$；等微安负载慢慢把电容电压拉回下限时再补一发脉冲。由于等效脉冲频率 $f_{\text{PFM}} \propto I_L$，开关损耗随负载同比缩减，使其在 **$10\,\mu\text{A}$ 极轻载下依然保持 $\ge 80\%$ 转换效率**！

---

## 2. 最小可跟手算算例：全周期任务加权效率、电感选型与热崩校核

### 2.1 算例一：锂电 $3.7\text{ V} \to 1.8\text{ V}$ 节点上三款真实芯片的续航大比拼

设某单节锂离子电池（标称平台 $V_{\text{in}} = 3.70\text{ V}$，有效容量 $500\text{ mAh}$）为 $V_{\text{out}} = 1.80\text{ V}$ 数字与传感器总线供电。节点工作剖面为：**$99.9\%$ 时间处于深度休眠（$I_{\text{sleep,load}} = 2.0\,\mu\text{A}$），$0.1\%$ 时间唤醒高速采样与本地推理（$I_{\text{act,load}} = 80.0\text{ mA}$）**。

负载侧平均输出功率为：

$$P_{\text{out,avg}} = 1.80\text{ V} \times \left(0.999 \times 2.0\,\mu\text{A} + 0.001 \times 80{,}000\,\mu\text{A}\right) = 1.80 \times \left(2.00 + 80.0\right)\,\mu\text{W} = \mathbf{147.6\,\mu\text{W}}$$

现对比三种真实量产器件在**电池端（$3.70\text{ V}$）抽走的平均输入电流 $I_{\text{bat,avg}}$** 与全周期加权有效效率 $\eta_{\text{weighted}} = \frac{P_{\text{out,avg}}}{3.70\text{ V} \times I_{\text{bat,avg}}}$：

1. **方案 A：传统工业 LDO（`TLV1117-18`，实测 $I_q = 5.0\text{ mA}$）**：
    - 休眠期电池电流：$2.0\,\mu\text{A} + 5000\,\mu\text{A} = 5002\,\mu\text{A}$；
    - 活跃期电池电流：$80\text{ mA} + 5.0\text{ mA} = 85.0\text{ mA}$；
    - 周期加权电池电流：$I_{\text{bat,avg}} = 0.999 \times 5002 + 0.001 \times 85{,}000 = \mathbf{5082\,\mu\text{A}}$；
    - 全周期加权效率：$\eta_{\text{weighted}} = \frac{147.6\,\mu\text{W}}{3.70 \times 5082\,\mu\text{W}} = \mathbf{0.78\%}$，$500\text{ mAh}$ 电池仅撑 **$4.1\text{ 天}$**！
2. **方案 B：纳安级超低功耗 LDO（TI `TPS7A0218` [1]，手册典型 $I_q = 25\text{ nA} = 0.025\,\mu\text{A}$）**：
    - 休眠期电池电流：$I_{\text{in,sleep}} = 2.0 + 0.025 = 2.025\,\mu\text{A}$；
    - 活跃期电池电流：$I_{\text{in,act}} = 80{,}000 + 0.025 \approx 80{,}000\,\mu\text{A}$（线性稳压输入电流严格等于输出电流加 $I_q$，压差功率在管芯发热）；
    - 周期加权电池电流：$I_{\text{bat,avg}} = 0.999 \times 2.025 + 0.001 \times 80{,}000 = 2.023 + 80.00 = \mathbf{82.02\,\mu\text{A}}$；
    - 全周期加权效率：$\eta_{\text{weighted}} = \frac{147.6\,\mu\text{W}}{3.70 \times 82.02\,\mu\text{W}} = \mathbf{48.64\%}$，电池续航提升至 **$254\text{ 天}$**。
3. **方案 C：纳安级自动 PFM/PWM 同步 Buck（TI `TPS62840` [2]，$I_q = 60\text{ nA}$；查手册 Figure 1 效率曲线：$3.6\text{ V}\to 1.8\text{ V}$ 在 $2\,\mu\text{A}$ 负载下含 $I_q$ 总效率 $\eta_{\text{sleep}} = 76\%$，在 $80\text{ mA}$ 负载下 $\eta_{\text{act}} = 91.5\%$）**：
    - 休眠期电池端输入电流：$I_{\text{in,sleep}} = \frac{1.80\text{ V} \times 2.0\,\mu\text{A}}{3.70\text{ V} \times 0.76} = \mathbf{1.28\,\mu\text{A}}$（甚至低于 LDO 的 $2.025\,\mu\text{A}$！因为降压能量变换把电流也按变比缩小了！）；
    - 活跃期电池端输入电流：$I_{\text{in,act}} = \frac{1.80\text{ V} \times 80{,}000\,\mu\text{A}}{3.70\text{ V} \times 0.915} = \mathbf{42{,}534\,\mu\text{A}}$；
    - 周期加权电池电流：$I_{\text{bat,avg}} = 0.999 \times 1.28 + 0.001 \times 42{,}534 = 1.28 + 42.53 = \mathbf{43.81\,\mu\text{A}}$；
    - 全周期加权效率：$\eta_{\text{weighted}} = \frac{147.6\,\mu\text{W}}{3.70 \times 43.81\,\mu\text{W}} = \mathbf{91.06\%}$，电池续航高达 **$475\text{ 天}$（比超低功耗 LDO 再延长 $1.87$ 倍！）**。

> **何时 `TPS7A02` 这类纳安 LDO 反而反超 Buck？**
> 一是**小压差场景**（例如 $\text{LiFePO}_4$ 电池 $3.2\text{ V} \to 3.0\text{ V}$，$\eta_{\text{LDO}} = 93.7\%$ 直接追平 Buck 且省去一颗功率电感成本与体积）；二是**极低占空比纳安休眠主导场景**（若活跃占空比仅 $0.0001\%$、休眠负载仅 $100\text{ nA}$，`TPS7A02` 的 $25\text{ nA}$ $I_q$ 总耗电低于 Buck 的比较器底噪且零电磁干扰）。

### 2.2 算例二：Buck 电感纹波计算与 LDO SOT-23 封装热关断红线

1. **`TPS62840` 电感纹波与峰值饱和电流核对**（$V_{\text{in,max}} = 4.2\text{ V}$，$V_{\text{out}} = 1.8\text{ V}$，标称开关频率 $f_{\text{sw}} = 1.8\text{ MHz}$，选用 $L = 2.2\,\mu\text{H}$ 叠层/绕线功率电感，最大负载 $I_{L,\text{max}} = 300\text{ mA}$）：

    $$\Delta I_L = \frac{1.8\text{ V} \times (4.2 - 1.8)\text{ V}}{4.2\text{ V} \times 1.8 \times 10^6\text{ Hz} \times 2.2 \times 10^{-6}\text{ H}} = \frac{4.32}{16.632}\text{ A} = \mathbf{0.260\text{ A}}\; (260\text{ mA})$$

    - CCM/DCM 切换临界负载：$I_{L,\text{crit}} = \frac{1}{2}\Delta I_L = 130\text{ mA}$；
    - 电感峰值电流：$I_{L,\text{peak}} = I_{L,\text{max}} + \frac{1}{2}\Delta I_L = 300 + 130 = \mathbf{430\text{ mA}}$。考虑 $+30\%$ 温升与公差安全裕度，所选电感的**磁芯饱和电流 $I_{\text{sat}}$（电感量下降 $30\%$ 对应电流）必须 $\ge 560\text{ mA}$**。
2. **USB $5.0\text{ V} \to 1.8\text{ V}$ @ $300\text{ mA}$ 持续供电下的 LDO 热崩验证**：
    若在蜂窝/Wi-Fi 模组数字核上误用 SOT-23-5 封装 LDO（标准 JEDEC 板上热阻 $R_{\theta\text{JA}} = 212^\circ\text{C/W}$）在 $T_A = 45^\circ\text{C}$ 机壳内连续输出 $300\text{ mA}$：

    $$P_{D,\text{LDO}} = (5.0 - 1.8)\text{ V} \times 0.30\text{ A} = \mathbf{0.96\text{ W}}$$

    $$T_J = 45^\circ\text{C} + 0.96\text{ W} \times 212^\circ\text{C/W} = \mathbf{248.5^\circ\text{C}} \gg T_{J,\text{shutdown}}\; (160^\circ\text{C})$$

    上电不到 $1$ 秒，LDO 就会触发过温保护（OTP）反复打嗝关断！而同样工况下采用 $\eta = 90\%$ 的 SOT-563/SON 封装同步 Buck，芯片自身热耗散仅为 $P_{D,\text{Buck}} = 0.54\text{ W} \times \frac{1 - 0.90}{0.90} = \mathbf{0.060\text{ W}}$，温升不足 **$8^\circ\text{C}$**。

---

## 3. 混合供电树架构：射频与精密模拟轨的“Buck + 低压差后级 LDO”

既要夺取开关电源的高效率，又要给 PLL 压控振荡器（VCO）和 24-bit $\Sigma\text{-}\Delta$ ADC 提供微伏级超净电源，行业标准解法是**“预稳压 Buck + 微压差高 PSRR LDO”两级级联** [3]：

```text
Li-ion 3.0~4.2V ---> [ 同步 Buck (如 TPS62840) ] --+--> 2.05 V 数字核心轨 (MCU / Flash / 数字 IO)
                      (主压降由此高效率承担: >91%)  |
                                                   +--> [磁珠 + C] --> [高PSRR RF LDO (如 TPS7A20-1.8)] --> 1.80 V 射频/ADC 净轨
                                                                        (仅留 250 mV 最小裕量压差! 发热极小且滤除开关纹波)
```

该混合拓扑的定量精妙之处在于：
- 主压降 $(4.2 - 2.05)\text{ V} = 2.15\text{ V}$ 由效率 $92\%$ 的 Buck 无热转换；
- 后级高 PSRR LDO（如 TI `TPS7A20` [4]，输出噪声仅 $6.5\,\mu\text{V}_{\text{rms}}$，在 $1\text{ MHz}$ 高频处仍保有 $> 40\text{ dB}$ PSRR）输入仅比输出高 **$\Delta V_{\text{headroom}} = 250\text{ mV}$**（高于其满载压差 $V_{\text{DO}} \approx 110\text{ mV}$ 并预留瞬态纹波余量），因此后级 LDO 自身效率高达 $\frac{1.80}{2.05} = 87.8\%$，两级级联总效率仍达 **$0.92 \times 0.878 = 80.8\%$**（远高于单级 LDO 的 $42.9\%$），同时将 Buck 的 $10\text{ mV}_{\text{pp}}$ 开关纹波压制到 **$100\,\mu\text{V}_{\text{pp}}$** 以下。

| 评估维度 | 超低 $I_q$ LDO（如 `TPS7A02`） | 超低 $I_q$ 同步 Buck（如 `TPS62840`） | Buck + 后级 RF LDO 级联 |
| :--- | :--- | :--- | :--- |
| **大压差重载效率（$4.2\text{ V}\to 1.8\text{ V}$）** | 低（$\approx 42.9\%$，余量全发热） | **高（$90\%\text{--}93\%$）** | **中高（$80\%\text{--}84\%$）** |
| **输出纹波与宽带底噪** | **极优（$10\text{--}50\,\mu\text{V}_{\text{rms}}$，无开关频率）** | 中差（PWM $3\text{--}10\text{ mV}$；PFM $15\text{--}30\text{ mV}$） | **极优（$<100\,\mu\text{V}_{\text{pp}}$）** |
| **外围 BOM 与占板面积** | **极简（芯片 + 2 颗 0402 电容，$\approx 3\text{ mm}^2$）** | 芯片 + 功率电感 + 2–3 颗电容（$\approx 12\text{ mm}^2$） | 两级合计 $\approx 16\text{ mm}^2$ |
| **PCB 布局与 EMC 风险** | 极低，无高频 $\mathrm{d}i/\mathrm{d}t$ 热环路 | **高**（输入电容与开关管热环路过大易辐射超标） | 中（仅前级需严控热环路） |

---

## 4. 真实失效边界与工程代价

1. **PFM 轻载间歇脉冲频率落入音频与射频 PLL 环路带宽**：
    Buck 在重载 PWM 模式下开关频率固定在 $1.8\text{--}2.5\text{ MHz}$，远离基带且易于 LC 滤除；但在几毫安轻载（如 BLE 接收监听或麦克风录音态）退入 PFM 模式时，突发脉冲包络重复频率会滑落至 **$2\text{ kHz}\text{--}80\text{ kHz}$**，且纹波幅值比 PWM 模式大 $2\text{--}3$ 倍！这会直接在 MEMS 麦克风模拟轨产生刺耳的啸叫底噪，或在射频本振载波两侧调制出近端杂散边带。对策是选用带 `MODE` 引脚的 Buck，在开启射频接收或音频采集的几毫秒窗口内用 GPIO 临时拉高切回**强制固定频率 PWM（Forced PWM）**，完事再放回 Auto PFM 睡觉。
2. **多层陶瓷电容（MLCC）直流偏置降额（DC-Bias Derating）引爆环路自激**：
    一颗标称 `10 uF / 6.3V / 0402 / X5R` 的微型陶瓷电容，在施加 $3.3\text{ V}$ 直流工作电压（加 $-20^\circ\text{C}$ 低温）后，铁电畴饱和会导致**真实有效电容量暴跌 $60\%\text{--}75\%$（仅剩 $2.5\text{--}4.0\,\mu\text{F}$）**！这不仅会让 Buck 输出纹波翻倍，更可能跌破芯片内部补偿网络要求的最小有效输出电容下限（$C_{\text{eff,min}}$），诱发次谐波振荡。选型必须核查电容厂商的 DC-Bias 实测曲线，优先选 `0603 / 10V~16V / X7R` 规格。
3. **功率电感硬饱和导致开关管瞬间过流烧毁**：
    铁氧体功率电感一旦瞬态电流跨过饱和拐点 $I_{\text{sat}}$，电感量 $L$ 会在百纳秒内断崖跌落 $70\%$ 以上，电感退化为一根纯铜丝，$\mathrm{d}i/\mathrm{d}t = (V_{\text{in}} - V_{\text{out}})/L$ 暴增数倍；若超过高侧 MOSFET 逐周期限流比较器的响应盲区（Leading-Edge Blanking Time, $\approx 50\text{ ns}$），单周期电流失控即可直接击穿芯片内部开关管。
4. **Buck 输入热环路（Hot Loop）走线拉长导致 CISPR 辐射摸底失败**：
    在降压拓扑中，**纹波电流跳变最剧烈（高 $\mathrm{d}i/\mathrm{d}t$ 梯形断续波）的是输入侧而非输出侧**！输入陶瓷电容 $C_{\text{in}}$、芯片 `VIN` 引脚与 `PGND` 引脚围成的“热环路”面积哪怕只多拉长 $5\text{ mm}$ 或跨了一颗地过孔，寄生电感 $L_{\text{loop}} \approx 5\text{ nH}$ 就会在 `SW` 边沿激起数十 $\text{MHz}\text{--}200\text{ MHz}$ 的强烈振铃尖峰，不仅有击穿开关管耐压的风险，更是小型物联网产品辐射发射（RE）认证不过的头号元凶。$C_{\text{in}}$ 必须与芯片同层紧贴引脚摆放，绝不允许先穿孔到背面再连地。

---

## 5. 参考文献

1. Texas Instruments, *TPS7A02 Nanopower IQ, 200-mA, Low-Dropout Voltage Regulator Datasheet (SBVS409E)*, 2023.
2. Texas Instruments, *TPS62840 1.8-V to 6.5-V, 750-mA, 60-nA IQ Step-Down Converter Datasheet (SLVSEC6D)*, 2022.
3. J. Teel, *Understanding Power Supply Ripple Rejection in Linear Regulators*, Texas Instruments Analog Design Journal (`SLYT202`), 2005.
4. Texas Instruments, *TPS7A20 300-mA, Ultra-Low-Noise, Low-IQ, High-PSRR Low-Dropout Linear Regulator Datasheet (SBVS378F)*, 2023.
5. R. W. Erickson and D. Maksimovic, *Fundamentals of Power Electronics*, 3rd ed. Cham, Switzerland: Springer, 2020, ch. 2–5.
6. Analog Devices, *Minimizing Switching Regulator Residue in Linear Regulator Outputs*, Application Note `AN-101` (Jim Williams), 2005.
