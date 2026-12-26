---
schema_version: '1.0'
id: relay-solid-state-relay-iot
title: 继电器与固态继电器在IoT控制中的选型
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 14
prerequisites:
  - pwm-motor-control-embedded
tags:
  - 继电器
  - 固态继电器
  - SSR
  - 强电控制
  - 光耦
  - 触点
  - IoT执行器
---
# 继电器与固态继电器在IoT控制中的选型

在智能墙壁开关、充电桩接触器前级、农业灌溉电磁阀与工业温控烘箱中，微控制器（MCU）必须用 $3.3\ \mathrm{V}$ 毫安级逻辑引脚安全隔离并通断 $220\ \mathrm{V}_{\mathrm{AC}}$ 市电或 $24\text{–}48\ \mathrm{V}_{\mathrm{DC}}$ 动力负载。工程现场最惨重的两类批量退货恰恰来自把**机电继电器（Electromechanical Relay, EMR）**与**固态继电器（Solid-State Relay, SSR）**用反了边界：在开关电源 LED 灯带负载上盲目用微型机械继电器，**合闸瞬间 $50\times$ 电容充电浪涌在几天内就把银合金触点直接熔焊粘死（常通断不开）**；而在紧凑型 $86$ 暗盒里改用双向可控硅 SSR 切 $10\ \mathrm{A}$ 电暖器，**$1.2\ \mathrm{V}$ 半导体导通压降产生的 $12\ \mathrm{W}$ 焦耳热散不出去，十分钟就把塑料壳体烘软自燃** [1, 2, 4]。

---

## 1. 机械触点拉弧弹跳 vs 半导体通态压降与关断漏流

### 1.1 机电继电器（EMR）的触点物理与直流灭弧死穴

EMR 依靠线圈安匝磁动势吸合衔铁，带动动触点（常见材质：$\mathrm{AgNi}$ 适合阻性负载、$\mathrm{AgSnO_2}$ 氧化锡银抗浪涌熔焊能力最佳 [1, 3]）与静触点物理压紧。
- **核心优势**：闭合后金属接触电阻极低（$R_c \approx 5\text{–}50\ \mathrm{m\Omega}$），通断 $10\ \mathrm{A}$ 电流自身仅发热 $I^2 R_c = 0.5\text{–}5.0\ \mathrm{W}$ 无需巨大散热片；断开后为真实空气隙，**关断漏电流严格为零**，且短时浪涌过载耐受力远强于同体积晶闸管。
- **三大物理短板**：
    1. **触点机械弹跳（Contact Bounce）**：衔铁撞击瞬间动静触点会反复弹开碰撞 $3\text{–}10$ 次（持续 $1\text{–}8\ \mathrm{ms}$），每一次微弹开在容性大电流下都会拉出微电弧熔化触点表层金属，冷却后焊死在一起！
    2. **直流高压电弧极难熄灭**：同一颗标称 `10 A / 250 VAC` 的继电器，其直流分断能力通常骤降至 **`10 A / 28–30 VDC`**（若去切 $110\ \mathrm{V}_{\mathrm{DC}}$ 光伏或直流母线，允许电流甚至跌至 $<0.3\ \mathrm{A}$！）[1, 3]。原因在于 $50\ \mathrm{Hz}$ 交流电每 $10\ \mathrm{ms}$ 必然自然过零一次自动熄灭触点电弧，而直流电流永不过零，一旦电压高于起弧电位（约 $15\text{–}20\ \mathrm{V}$）就会拉出持续高温等离子体电弧直接把继电器烧成火球！
    3. **有限电气寿命**：额定满载下典型电气寿命为 $5 \times 10^4 \text{–} 2 \times 10^5$ 次；若在 PID 温控炉上每 $5\ \mathrm{s}$ 通断一次，不到 **7 天（$1.2 \times 10^5$ 次）**触点即烧蚀报废。

### 1.2 固态继电器（SSR）的内部拓扑与过零/随机触发分工

SSR 输入端由红外 LED 发光穿过高耐压透明绝缘介质实现光电隔离（耐压 $2\,500\text{–}4\,000\ \mathrm{V}_{\mathrm{AC}}$），输出端必须按**交流（AC）与直流（DC）严格区分功率半导体器件，绝不可混接** [2, 5]：
- **交流 SSR（双向晶闸管 TRIAC 或反并联双单向晶闸管 Back-to-Back SCR）**：晶闸管一旦导通必须等待交流负载电流自然过零（低于维持电流 $I_H$）才能关断——**若误把交流 TRIAC SSR 接到直流电源上，触发导通一次后即使撤掉 MCU 控制信号也永远关不断了**！
    - **过零触发型（Zero-Crossing，如 MOC3063 + BTA16 / Crydom D2425）**：仅当市电瞬时电压处于零点附近窗口（$\lvert v_{\mathrm{line}} \rvert < 15\text{–}20\ \mathrm{V}$）才发出门极触发脉冲，彻底消灭合闸电流阶跃与射频传导 EMI，是阻性加热棒与常规照明的首选；
    - **随机相位触发型（Random-Fire，如 MOC3023 系）**：MCU 给电瞬间立即导通，用于可控硅移相斩波调压或高功率因数强感性变压器负载（强感性负载电压过零时电流滞后约 $90^\circ$，过零型有时反而引起半波直流偏磁饱和，随机型可在电压峰值附近合闸抑制铁芯磁饱和浪涌！）[2]。
- **直流/交直通用光电 MOSFET SSR（Photo-MOS，如 Toshiba TLP241A 或大功率 DC MOSFET SSR）**：利用光伏二极管阵列发电驱动单向或背靠背双 N-MOSFET，导通呈纯阻性 $R_{\mathrm{DS(on)}}$（无固定结压降，小电流几乎零发热），微秒级高频开关且无极性死锁。

| 核心工程维度 | 机电继电器（EMR，普通 / 磁保持） | 交流晶闸管固态继电器（TRIAC/SCR SSR） | 直流/通用 Photo-MOSFET SSR |
| :--- | :--- | :--- | :--- |
| **额定满载电气寿命** | $5 \times 10^4 \text{–} 2 \times 10^5$ 次 | **$> 10^8$ 次**（仅受热循环焊料疲劳限制） | **$> 10^8$ 次** |
| **$10\ \mathrm{A}$ 负载通态损耗** | **极低**：$I^2 R_c \approx 0.5\text{–}2.0\ \mathrm{W}$ | **极高**：$I \cdot V_{\mathrm{on}} \approx \mathbf{11\text{–}15\ \mathrm{W}}$（必配铝散热器） | 取决于 $I^2 R_{\mathrm{DS(on)}}$（大电流分立 MOS 可 $<1\ \mathrm{W}$） |
| **关断态输出漏电流** | **$0\ \mathrm{mA}$（物理断开）** | **$1\text{–}8\ \mathrm{mA}_{\mathrm{rms}}$**（内部 RC 吸收回路及晶闸管漏流） | $1\ \mathrm{nA}\text{–}10\ \mu\mathrm{A}$（极低） |
| **线圈/输入保持功耗** | 普通型 $200\text{–}500\ \mathrm{mW}$；**磁保持型 $0\ \mathrm{mW}$** | 输入 LED 约 $15\text{–}40\ \mathrm{mW}$ | 输入 LED 约 $5\text{–}15\ \mathrm{mW}$ |
| **抗 $I^2 t$ 短路/灯丝浪涌** | 强（金属热容大） | 弱（晶闸管结热容极小，过流 $10\ \mathrm{ms}$ 即击穿） | 弱（须配快熔保险丝或硬件退饱和保护） |

---

## 2. SSR 导通压降散热片热阻与线圈快速灭弧驱动手算算例

### 2.1 不跳步算例：密闭电控箱内 $12\ \mathrm{A}$ 交流 SSR 散热器热阻刚性核算

某工业恒温电热反应箱由 MCU 输出 $1\ \mathrm{Hz}$ PWM 占空比驱动一颗额定标称 `25 A` 的反并联 SCR 交流固态继电器（如 Sensata/Crydom D2425 [2]），控制 $220\ \mathrm{V}_{\mathrm{AC}}$、$2.64\ \mathrm{kW}$ 阻性加热管（稳态有效值电流 $I_{\mathrm{rms}} = 12.0\ \mathrm{A}$）。查阅数据手册：
- 晶闸管通态阈值电压 $V_{T0} = 0.85\ \mathrm{V}$，动态斜率电阻 $r_T = 22\ \mathrm{m\Omega}$（或手册标称 $12\ \mathrm{A}$ 下等效满波压降 $V_{\mathrm{on,eff}} \approx 1.15\ \mathrm{V}$）；
- 芯片结到金属底板内热阻 $R_{\theta JC} = 1.05\ ^\circ\mathrm{C/W}$；
- 底板涂导热硅脂/导热垫到铝散热器接触热阻 $R_{\theta CS} = 0.20\ ^\circ\mathrm{C/W}$；
- 晶闸管绝对最高允许结温 $T_{j,\max} = 125\ ^\circ\mathrm{C}$（工程长寿命降额控制结温上限 **$T_{j,\mathrm{design}} \le 105\ ^\circ\mathrm{C}$**）；夏季电控柜内部最高环境温度 $T_a = 50\ ^\circ\mathrm{C}$。

1. **精确计算正弦满导通周期的 SSR 发热功率 $P_d$**：
    对于正弦波 $i(t) = \sqrt{2} I_{\mathrm{rms}} \sin(\omega t)$，平均值 $I_{\mathrm{avg}} = \frac{2\sqrt{2}}{\pi} I_{\mathrm{rms}} \approx 0.9003 \, I_{\mathrm{rms}}$，精确导通损耗为 [2]：

    $$P_d = V_{T0} \cdot I_{\mathrm{avg}} + r_T \cdot I_{\mathrm{rms}}^2 = 0.85\ \mathrm{V} \times (0.9003 \times 12.0\ \mathrm{A}) + 0.022\ \Omega \times (12.0\ \mathrm{A})^2 = 9.18\ \mathrm{W} + 3.17\ \mathrm{W} = \mathbf{12.35\ \mathrm{W}}$$

    （与工程速算公式 $P_d \approx I_{\mathrm{rms}} \cdot V_{\mathrm{on,eff}} = 12.0 \times 1.03\text{–}1.15 \approx 12.4\text{–}13.8\ \mathrm{W}$ 完全一致。）

2. **核验“不装散热器裸装在导轨上”会怎样？**
    裸 SSR 模块依靠自身塑料壳与小铜底板对空气自然散热的热阻 $R_{\theta JA,\mathrm{bare}} \approx 11.5\ ^\circ\mathrm{C/W}$。若直接裸装通入 $12\ \mathrm{A}$（哪怕只有标称 `25 A` 的一半！），稳态结温将冲向：

    $$T_{j,\mathrm{bare}} = 50\ ^\circ\mathrm{C} + 12.35\ \mathrm{W} \times 11.5\ ^\circ\mathrm{C/W} = \mathbf{192.0\ ^\circ\mathrm{C}} \gg 125\ ^\circ\mathrm{C}\text{！}$$

    **这就是无数新手被“25A 固态继电器”铭牌误导烧管的真相**：不装大铝散热器，25A SSR 在 $50\ ^\circ\mathrm{C}$ 环温下的安全连续电流上限仅有 $\sim 4.5\ \mathrm{A}$！

3. **反推必须选配的铝型材散热器最高允许热阻 $R_{\theta SA}$**：

    $$R_{\theta JA,\max} = \frac{T_{j,\mathrm{design}} - T_a}{P_d} = \frac{105 - 50}{12.35} = \mathbf{4.45\ ^\circ\mathrm{C/W}}$$

    $$R_{\theta SA} \le R_{\theta JA,\max} - R_{\theta JC} - R_{\theta CS} = 4.45 - 1.05 - 0.20 = \mathbf{3.20\ ^\circ\mathrm{C/W}}$$

    必须选配自然对流热阻 $\le 3.0\ ^\circ\mathrm{C/W}$（并且竖直安装鳍片以保持烟囱对流通道，水平横放需再打 8 折降额）的梳齿铝散热器，底板中心实测壳温应满足 $T_C = T_j - P_d R_{\theta JC} \le 105 - 12.35 \times 1.05 = \mathbf{92.0\ ^\circ\mathrm{C}}$。

### 2.2 机械继电器线圈续流陷阱：为什么“只并一颗 1N4007”会让触点寿命减半？

几乎所有入门教程都画着“在继电器线圈两端直接反并一颗 `1N4007 / 1N4148` 续流二极管保护驱动三极管”。这确实保护了三极管，却在**大负载机械继电器上埋下了触点早衰隐患**（TE Connectivity 应用笔记 `13C3311` 明确警告 [1]）：

```text
  [慢释放错误接法: 单并普通二极管]                [高寿命标准接法: 齐纳管 + 续流二极管钳位]
       +12V_COIL                                       +12V_COIL
         ├───[ L_coil, R_coil ]───┐                      ├───[ L_coil, R_coil ]───┐
         └───|<| (1N4148, 0.7V) ──┤                      └───|<|──|>| (Zener 24V)─┤
                                  ▼                                               ▼
                        [N-MOSFET V_DS_max=60V]                         [N-MOSFET V_DS=12+24.7=36.7V]
```

- **物理原因**：当 MOSFET 关断时，线圈存储的磁能 $\frac{1}{2} L I_0^2$ 必须消耗掉衔铁磁场才会消失。若只并一颗普通二极管，线圈端电压被死死钳在仅 $V_F \approx 0.7\ \mathrm{V}$，线圈电流按极慢的 $\tau = L / R_{\mathrm{coil}}$ 衰减，**衔铁释放速度变慢 $3\times\text{–}5\times$**（例如从 $3\ \mathrm{ms}$ 拖长到 $14\ \mathrm{ms}$）！触点慢吞吞地拉开，主回路电弧驻留时间翻了几倍，触点电气寿命可暴跌 **$50\%$ 以上**！
- **工程最优解**：在线圈续流二极管支路**反向串联一颗齐纳稳压管 $D_Z$**（如 $12\ \mathrm{V}$ 线圈配 $24\ \mathrm{V}$ 齐纳管，搭配耐压 $60\ \mathrm{V}$ 的驱动 NMOS 如 BSS138/2N7002），关断瞬间允许漏极飞升至 $12 + 24.7 = 36.7\ \mathrm{V}$（安全低于 $60\ \mathrm{V}$ 耐压），以 $35\times$ 的高反向电压迅速抽干线圈磁能，衔铁释放时间与线圈悬空裸断几乎一样干脆利落！
- **电池供电农业阀门终极省电方案**：选用**磁保持继电器（Magnetic Latching Relay，内置永磁体）**，仅在开阀/关阀切换瞬间用 H 桥驱动芯片（如国芯思辰/纳芯微专用磁保持驱动 IC）打一发 $30\ \mathrm{ms}$ 正/反向脉冲，其余 23 小时 59 分 59 秒**保持功耗严格为 $0\ \mathrm{mW}$**。

---

## 3. 混合无弧开关（Hybrid Relay + SSR）拓扑与强弱电安规红线

### 3.1 兼得零发热与百万次无弧寿命的混合并联架构

在既要切 $16\ \mathrm{A}$ 大电流 LED 照明/电容负载、又塞不进大型散热片的智能配电模块中，高端工业控制器采用**“小体积过零 SSR 与机械继电器触点并联”的混合开关（Hybrid Switch）**时序：

```c
// 混合无弧分合闸状态机: SSR 承担过零瞬间浪涌与灭弧 (仅导通 20ms 几乎零温升)，EMR 承担长期零压降导通!
void hybrid_switch_turn_on(void) {
    ssr_set(true);          // T = 0 ms: 先在市电过零点无弧导通 SSR，吸收电容充电尖峰
    delay_ms(15);           // 等待大于半个工频周期确保 SSR 已完全导通钳住两端电压 (~1.2V)
    emr_coil_set(true);     // T = 15 ms: 机械继电器在两端仅 1.2V 零压差下“冷闭合”，彻底消灭触点弹跳熔焊!
    delay_ms(15);           // 等待机械触点完成吸合与弹跳稳定 (耗时 <10ms)
    ssr_set(false);         // T = 30 ms: 关断 SSR，稳态 16A 电流全部走 10 mOhm 机械触点，无需散热片!
}

void hybrid_switch_turn_off(void) {
    ssr_set(true);          // T = 0 ms: 先重新打开 SSR 建立并联旁路
    delay_ms(5);
    emr_coil_set(false);    // T = 5 ms: 机械继电器先断开，电流平滑转移至 SSR，触点间压差仅 1.2V 完全无拉弧!
    delay_ms(15);           // 等待机械触点彻底拉开足够绝缘开距
    ssr_set(false);         // T = 20 ms: SSR 在下一个交流电流自然过零点安静关断!
}
```

### 3.2 真实失效边界与市电 PCB 安规硬约束

1. **交流 SSR 关断漏电流导致小功率 LED 球泡灯“半夜鬼火闪烁”**
    - **失效机理**：交流 SSR 输出端内部跨接有抑制电压突变误触发的 **RC 吸收网络（Snubber，$C_s \approx 10\text{–}47\ \mathrm{nF}$）**。在 $220\ \mathrm{V}_{\mathrm{AC}} / 50\ \mathrm{Hz}$ 下，即使 SSR 处于彻底关断态，容抗 $X_C = \frac{1}{2\pi \times 50 \times 22\ \mathrm{nF}} \approx 145\ \mathrm{k\Omega}$ 仍会持续漏过 **$I_{\mathrm{leak}} \approx 1.5\text{–}3.5\ \mathrm{mA}_{\mathrm{rms}}$** 的电流！该漏电流流过 $3\text{–}5\ \mathrm{W}$ 高灵敏 LED 吸顶灯的输入整流电解电容缓慢充电，每过几秒充到驱动 IC 启动电压就“啪”地闪亮一下（俗称鬼火 Ghost Flashing）。
    - **工程对策**：小功率 LED 照明回路优先选 $\mathrm{AgSnO_2}$ 机械继电器或无 RC 吸收的低漏流 MOSFET 型 SSR；若必须用晶闸管 SSR，需在灯具负载两端并联安规 X2 泄放电容或假负载电阻分流漏电流。
2. **感性负载关断高 $dv/dt$ 击穿与过流选错保险丝**
    - **失效机理**：① 切断大电感电磁阀/接触器线圈瞬间，端电压上升率超过晶闸管临界换向换流率（$\mathrm{dv/dt} > 200\text{–}500\ \mathrm{V/\mu s}$），SSR 发生误重触发关不断，必须在 SSR 两端紧贴并联 **压敏电阻（MOV，$220\ \mathrm{V}_{\mathrm{AC}}$ 市电选 `10D471K / 14D471K` 标称 $470\ \mathrm{V}$ 切勿错选 $270\ \mathrm{V}$ 否则电网波动即炸裂！）** [2]；② 普通慢熔玻璃管保险丝熔断需几十毫秒，来不及保护 $10\ \mathrm{ms}$ 就烧穿的晶闸管——保护半导体 SSR 防短路**必须串联超快熔半导体专用保险丝（Semiconductor High-Speed Fuse，满足保险丝熔断 $I^2 t_{\mathrm{fuse}} <$ SSR 手册极限 $I^2 t_{\mathrm{SSR}}$）** [2, 5]。
3. **PCB 强弱电隔离安规底线（IEC 62368-1 / UL 60730-1 [6]）**
    - $220\text{–}240\ \mathrm{V}_{\mathrm{AC}}$ 过压类别 II、污染等级 2 下，市电一次侧铜皮与低压 MCU 触摸侧之间必须满足**加强绝缘（Reinforced Insulation）：电气间隙（Clearance）$\ge 5.5\text{–}6.0\ \mathrm{mm}$、爬电距离（Creepage）$\ge 6.4\text{–}8.0\ \mathrm{mm}$**；继电器线圈脚与触点脚跨界下方必须在 PCB 铣出宽度 **$\ge 1.5\text{–}2.0\ \mathrm{mm}$ 的镂空隔离槽（Milled Air Slot）**阻断焊剂污染爬电，严禁任何低压 GND 覆铜伸入继电器触点侧下方！

---

## 4. 参考文献

[1] TE Connectivity (Potter & Brumfield). *Coil Suppression Can Reduce Relay Life* (Application Note 13C3311) & *Contact Arc Phenomenon / Relay Selection Guide* (13C3236), 2020.
[2] Sensata Technologies (Crydom). *Solid State Relays Technical Manual — Thermal Management, Overcurrent $I^2t$ Protection, and Load Considerations*, 2022.
[3] International Electrotechnical Commission. *IEC 61810-1:2015 Electromechanical Elementary Relays — Part 1: General and Safety Requirements*, 2015.
[4] Omron Electronic Components. *Technical Explanation for Electromechanical Relays (G5RL) and Solid-State Relays (G3NA / G3VM MOSFET Relays)*, 2023.
[5] International Electrotechnical Commission. *IEC 62314:2022 Solid-State Relays*, Edition 2.0, 2022.
[6] International Electrotechnical Commission. *IEC 60664-1:2020 Insulation Coordination for Equipment within Low-Voltage Supply Systems*; & *IEC 62368-1 / UL 60730-1*.
