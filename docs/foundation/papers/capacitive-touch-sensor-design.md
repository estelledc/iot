---
schema_version: '1.0'
id: capacitive-touch-sensor-design
title: 电容式触摸传感器设计与抗干扰
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - switched-capacitor-circuit-sensor
  - esd-protection-circuit-design
tags:
  - 电容触摸
  - 自电容
  - 互电容
  - 人机界面
  - 抗干扰
  - MPR121
  - 防水
---
# 电容式触摸传感器设计与抗干扰

在智能门锁密码面板、电磁炉油水飞溅操控台以及户外充电桩无孔全密封按键上，取消机械微动开关直接消除了缝隙进水、弹片氧化与机械疲劳寿命瓶颈。但把一块覆在 $3\text{ mm}$ 钢化玻璃下的 PCB 铜箔变成高可靠按键，从来不是“调个库函数读个阈值”就能过关的：人体手指隔着玻璃耦合进来的有效电容增量 $\Delta C_f$ 通常只有 **$0.2\sim 1.5\text{ pF}$**，不到铜箔走线自身对地寄生基线电容 $C_p$（$10\sim 35\text{ pF}$）的 $5\%$；一旦遇上面板淋雨积水、劣质无地线开关电源注入的百伏级共模工频/高频噪声（IEC 61000-4-6[4]），或者外壳装配留下 $0.3\text{ mm}$ 空气隙，面板就会陷入“没人摸自己乱跳、戴上手套按死没反应”的量产噩梦。

要把电容触控做扎实，必须算清**自电容与互电容的反向电场物理、覆盖层串联空气隙电容衰减账本、开关电容电荷转移（Charge Transfer）量化电路以及驱动屏蔽防水架构**[1][2]。

---

## 1. 自电容 vs 互电容：手指靠近时电容到底变大还是变小？

这是触控硬件选型的第一道分水岭——两种拓扑在物理上对人体手指的电场响应方向**完全相反**[1][2]：

| 对比维度 | 自电容（Self-Capacitance） | 互电容（Mutual-Capacitance） |
|---|---|---|
| **电极结构** | 单电极对系统地（$1$ 个按键占 $1$ 根 MCU 引脚） | 发射极 `TX` 与接收极 `RX` 正交耦合交点（$M+N$ 根引脚扫描 $M \times N$ 矩阵） |
| **物理机理与变化方向** | 人体经大地与板地产生大面积空间容性耦合，手指按上等于并联了一条新对地电容支路，**总电容增大：$C_{\text{touch}} = C_p + \Delta C_f$** | `TX` 发出的电力线原本弧形跨接到 `RX`；接地的手指伸入上方拦截并吸走部分边缘电力线导回大地，**互电容减小：$C_{m,\text{touch}} = C_{m,0} - \Delta C_m$** |
| **多点触控鬼影（Ghosting）** | $2\times 2$ 行列自电容同时按下对角两点 $(X_1,Y_1)$ 与 $(X_2,Y_2)$ 时，无法区分 $(X_1,Y_2)$ 鬼点 | 逐根激励 `TX`、逐交点独立读取 `RX`，**真二维多点无鬼影** |
| **抗水珠/湿手表现** | 孤立水珠与接地水流都会大幅抬高 $C_p$，必须配合有源驱动屏蔽电极（Driven Shield）才能防误触 | 未接地的小水滴横跨 `TX-RX` 时因其高介电常数（$\varepsilon_r \approx 80$）反而使 **$C_m$ 增大**，与手指使 **$C_m$ 减小**符号相反，天生免疫孤立水珠误触发！ |
| **灵敏度与待机功耗** | 边缘场投射更高，适合单键、接近感应（Proximity）与 $\mu\text{A}$ 级电池唤醒按键（如门锁） | 耦合基线仅 $1\sim 3\text{ pF}$，适合滑条、触控板、密集矩阵键盘与潮湿厨房家电 |

---

## 2. 开关电容电荷转移（Charge Transfer）读出电路推导

现代触控 MCU（如 TI MSP430 CapTIvate[2]、Infineon PSoC CAPSENSE CSD[1]、Microchip QTouch）普遍摒弃易受温漂影响的外部 RC 振荡测频法，改用片上高精度**开关电容电荷转移（Switched-Capacitor Charge Transfer）或 $\Sigma\text{-}\Delta$ 电流调制器**。

```text
   相位 Φ1 (充电):  V_DD ──[ S1 闭合 ]──┬──[ S2 断开 ]──────┬──► 比较器 V_comp vs V_th
                                       │                  │
                                     C_x (待测焊盘 C_p+ΔC) C_s (片上大积分电容, 如 10 nF)
                                       │                  │
                                      GND                GND
   相位 Φ2 (转移):  [S1 断开, S2 闭合] ──► C_x 上的电荷平分注入大积分电容 C_s (重复计数 N 次直至达 V_th)
```

设待测按键电极总电容为 $C_x = C_p + \Delta C_f$，片上参考积分电容为 $C_s \gg C_x$（例如 $C_s = 10\text{ nF} = 10,000\text{ pF}$）：
1. 起始将 $C_s$ 彻底放电清零（$V_{C_s}[0] = 0$）。
2. 每个高频开关周期（如 $f_{\text{sw}} = 2\text{ MHz}$，无辐射扩频抖频调制）：
    - **相位 $\Phi_1$**：$S_1$ 闭合、$S_2$ 断开，将小按键电容 $C_x$ 充满至 $V_{\text{DD}}$（充电量 $Q = C_x V_{\text{DD}}$）；
    - **相位 $\Phi_2$**：$S_1$ 断开、$S_2$ 闭合，$C_x$ 与 $C_s$ 并联电荷共享，递推关系为：

        $$V_{C_s}[k] = \frac{C_s V_{C_s}[k-1] + C_x V_{\text{DD}}}{C_s + C_x} \implies V_{C_s}[N] = V_{\text{DD}}\left[1 - \left(\frac{C_s}{C_s + C_x}\right)^N\right]$$

3. 硬件计数器统计使积分电容电压爬升到固定比较门限 $V_{\text{th}}$（例如 $V_{\text{th}} = \frac{1}{2} V_{\text{DD}}$）所需的开关周期数 $N$。由于 $C_x \ll C_s$，利用 $\ln\left(1 + \frac{C_x}{C_s}\right) \approx \frac{C_x}{C_s}$ 可得精确闭式解：

    $$N(C_x) = \frac{\ln\left(\frac{V_{\text{DD}}}{V_{\text{DD}} - V_{\text{th}}}\right)}{\ln\left(1 + \frac{C_x}{C_s}\right)} \approx \ln\left(\frac{V_{\text{DD}}}{V_{\text{DD}} - V_{\text{th}}}\right) \cdot \frac{C_s}{C_x}$$

当手指按下使 $C_x$ 从 $C_p$ 增大到 $C_p + \Delta C_f$ 时，每次搬运的电荷包变大，充满 $C_s$ 所需的周期计数值 $N$ 减小，原始计数变化量（Raw Count Delta，即触摸信号强度 `Signal`）为：

$$\Delta N = N(C_p) - N(C_p + \Delta C_f) \approx N(C_p) \cdot \frac{\Delta C_f}{C_p + \Delta C_f}$$

**直接从公式看穿 PCB 布线第一铁律**：**基线寄生电容 $C_p$ 出现在分母上！** 如果工程师偷懒在按键焊盘正背面铺了整层实心 `GND` 铜皮，把基线寄生电容 $C_p$ 从 $10\text{ pF}$ 撑大到 $40\text{ pF}$，同样的手指触摸量 $\Delta C_f = 0.5\text{ pF}$ 产生的有效数字信号 $\Delta N$ 会直接**暴跌近 $4$ 倍**！因此触控焊盘下方及周围必须保持至少 $0.5\sim 1.5\text{ mm}$ 净空，双面板背面只允许铺设 $15\%\sim 25\%$ 稀疏网格地（Hatched Ground，线宽 $0.18\text{ mm}$ / 网格间距 $1.27\text{ mm}$）或有源驱动屏蔽网格[1][2]。

---

## 3. 最小可跟算例：覆盖层材质、致命空气隙惩罚与 $5:1$ 信噪比核算

设计一枚智能门锁自电容密码按键：圆形铜焊盘直径 $D = 10.0\text{ mm}$（面积 $A = \pi \times 5^2 = 78.54\text{ mm}^2 = 7.854 \times 10^{-5}\text{ m}^2$），采用电荷转移前端（积分电容 $C_s = 22\text{ nF}$，门限 $V_{\text{th}} = 0.632 V_{\text{DD}}$ 即 $\ln\frac{V_{\text{DD}}}{V_{\text{DD}}-V_{\text{th}}} = 1.00$），PCB 走线已优化使空载基线寄生电容 $C_p = 11.0\text{ pF}$。

### 3.1 第一步：核算钢化玻璃 vs 亚克力 vs 装配空气隙的真实 $\Delta C_f$

裸指指腹等效接地面积覆盖整个 $10\text{ mm}$ 焊盘，由平板加边缘修正系数（$\eta_{\text{fringe}} \approx 1.15$）估算手指耦合电容：

1. **方案 A：$3.0\text{ mm}$ 钢化玻璃面板 + 无气泡光学胶（OCA，$\varepsilon_{\text{glass}} = 7.0$，零空气隙）**：

    $$\Delta C_{f,\text{A}} \approx \eta_{\text{fringe}} \frac{\varepsilon_0 \varepsilon_{\text{glass}} A}{t_{\text{glass}}} = 1.15 \times \frac{8.854\times 10^{-12} \times 7.0 \times 7.854\times 10^{-5}}{3.0 \times 10^{-3}} = \mathbf{1.86\text{ pF}}$$

2. **方案 B：同样 $3.0\text{ mm}$ 玻璃，但结构件公差导致 PCB 与玻璃背面之间留有 $t_{\text{air}} = 0.30\text{ mm}$ 的空气隙（$\varepsilon_{\text{air}} = 1.0$）**：
    两层介质串联，等效距离除以介电常数相加：

    $$\Delta C_{f,\text{B}} = 1.15 \times \frac{\varepsilon_0 A}{\frac{t_{\text{glass}}}{\varepsilon_{\text{glass}}} + \frac{t_{\text{air}}}{\varepsilon_{\text{air}}}} = \frac{1.15 \times 8.854\times 10^{-12} \times 7.854\times 10^{-5}}{\frac{3.0\times 10^{-3}}{7.0} + \frac{0.30\times 10^{-3}}{1.0}} = \frac{7.997\times 10^{-16}}{(0.4286 + 0.3000)\times 10^{-3}} = \mathbf{1.10\text{ pF}}$$

    仅仅 **$0.3\text{ mm}$ 的肉眼微缝，直接吃掉了 $41\%$ 的触摸信号**（$0.3\text{ mm}$ 空气的磁/电阻挡力竟然与 $2.1\text{ mm}$ 实心玻璃相当）！若再戴上 $1.5\text{ mm}$ 冬季棉手套（等效空气/纤维 $\varepsilon_r \approx 1.4$），耦合电容更是骤降至 **$\Delta C_{f,\text{glove}} \approx 0.44\text{ pF}$**。因此，PCB 与外屏之间**必须采用压缩导电泡棉、弹簧顶针（Pogo Pin / 螺旋触控弹簧）或全贴合无基材双面胶（如 3M 467MP）彻底消灭空气隙**！

### 3.2 第二步：计数变化量 $\Delta N$ 与量产 $5:1$ 信噪比（SNR）硬门槛验算

在方案 A（无缝贴合 + 戴薄手套最坏场景 $\Delta C_f = 0.45\text{ pF}$）下：
- 未触摸基线计数值：$N_0 = 1.00 \times \frac{22,000\text{ pF}}{11.0\text{ pF}} = \mathbf{2000\text{ counts}}$；
- 戴手套按下计数值：$N_{\text{touch}} = \frac{22,000}{11.0 + 0.45} = \mathbf{1921\text{ counts}}$；
- 净信号幅度：`Signal` $= \Delta N = 2000 - 1921 = \mathbf{79\text{ counts}}$。

采集未触摸态连续 $1000$ 帧原始计数的峰峰值噪声 $N_{\text{pp}}$ 与均方根噪声 $\sigma_N$（在电池供电或合格电源下实测 $\sigma_N = 4.2\text{ counts}$，$N_{\text{pp}} \approx 22\text{ counts}$）：

$$\text{SNR}_{\text{rms}} = \frac{\text{Signal}}{\sigma_N} = \frac{79}{4.2} = \mathbf{18.8 : 1} \quad (\text{即使按严苛峰峰值信噪比 }\frac{79}{22} = 3.6:1\text{ 亦无重叠})$$

满足工业触控芯片（Infineon CAPSENSE / TI CapTIvate[1][2]）强制要求的 **所有最坏电源与温度工况下 $\text{SNR}_{\text{rms}} \ge 5:1$**（手指判决阈值 `Finger Threshold` 通常设为 $60\%\sim 75\%\ \text{Signal} \approx 52\text{ counts}$，外加 $10\text{ counts}$ 迟滞带 `Hysteresis` 防止边缘抖动连击）。

---

## 4. 失效边界、防水与强电磁抗扰工程设计

1. **无地线充电器共模噪声注入（Charger Noise / IEC 61000-4-6 崩溃）**：当电池供电设备插上廉价两脚反激式 USB 充电器（Y 电容漏电流引入几十伏开关频率及其谐波共模电压），人体相对设备板地变成一个强交流噪声源！一旦充电器开关频率或 $150\text{ kHz}\sim 80\text{ MHz}$ 射频场（IEC 61000-4-6 $3\text{ V}_{\text{rms}} / 10\text{ V}_{\text{rms}}$ 测试[4]）恰好撞上触控电荷转移的采样频率（或其奇次谐波混叠带），计数值会出现数百 counts 的巨幅正负跳变。
    - **硬核防线**：① 在每根触控走线靠近 MCU 引脚处串联 **$560\,\Omega \sim 4.7\text{ k}\Omega$ 限流阻尼电阻**（与引脚输入电容构成数十 $\text{MHz}$ 低通且限制 ESD 峰值电流，但阻值不可过大以免破坏电荷转移完全充放电建立时间 $5 R_s C_p < T_{\text{sw}}/2$！例如 $C_p = 15\text{ pF}, R_s = 1\text{ k}\Omega \implies 5\tau = 75\text{ ns}$，允许最高 $6\text{ MHz}$ 开关频率）；② 固件必须开启**多频跳频中值投票（Multi-Frequency Hopping，同时在 $f_1, f_2, f_3$ 三个互质采样频率测量取中位数）**，因为窄带传导干扰不可能同时命中三个互质频点[1][2]！
2. **连续水流接地与基线反向锁定（Negative Baseline Lock-up）**：户外门锁淋大雨时，若整片水流漫过面板并流向金属门框接地，相当于所有按键同时被一只巨大的“水手”按住。
    - **两级防水架构**：外围铺设与激励同相的 `Driven Shield` 屏蔽环消除孤立水珠；同时在按键群外围专门布一圈细长的**防水守卫电极（Guard Sensor）**——手指按单个按键时只触发目标键，而大片水流漫过时会**同时触发 Guard 通道与多颗按键**，固件立即临时挂起触控输出直到水流退去。
    - **负向基线死锁陷阱**：若人手指正按在按键上时设备刚通电（或大片水滴在慢速自适应基线追踪 IIR 滤波器把基线慢慢抬高后突然被擦干），实时读数会瞬间跌到基线下方变成大负数；若基线追踪器只慢速追踪，按键将在几十秒内彻底失灵！固件必须设置**负噪声复位阈值（Negative Noise Reset）**：当读数连续 $0.5\text{ s}$ 低于基线超过阈值时，说明是“开机按住后松手”或“擦掉了表面积水”，立即快速重置基线。
3. **温度骤变（热咖啡杯放到面板上）引起的慢漂误触发**：FR-4 板材与亚克力介电常数随温度正相关上升，慢漂追踪滤波器（Baseline Update）必须在检测到信号上升斜率远低于手指动作斜率（手指按下耗时 $30\sim 150\text{ ms}$，热传导耗时数秒）时持续跟随基线，并在单个按键连续触发超过最大超时时间（如 `Max_On_Duration = 15 s`）后执行防卡死重校准（需为电磁炉长按加减键保留豁免逻辑）。

## 参考文献

[1] Infineon Technologies / Cypress Semiconductor, *Application Note AN64846: Getting Started with CAPSENSE (CAPSENSE Design Guide)*, Rev. *AA, 2022.
[2] Texas Instruments, *CapTIvate Technology Guide: Capacitive Touch Sensing for MSP430 MCUs (SLAA755)*, 2020.
[3] NXP / Freescale Semiconductor, *MPR121: Proximity Capacitive Touch Sensor Controller Datasheet* and *Application Note AN3863: Designing Touch Sensing Electrodes*, 2010.
[4] IEC 61000-4-6:2013, *Electromagnetic compatibility (EMC) — Part 4-6: Testing and measurement techniques — Immunity to conducted disturbances, induced by radio-frequency fields*, International Electrotechnical Commission, 2013.
