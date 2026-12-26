---
schema_version: '1.0'
id: voltage-reference-precision-design
title: 精密电压基准源设计与噪声分析
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - adc-reference-voltage-design
  - low-noise-pcb-layout-analog
tags:
  - 电压基准
  - 带隙
  - 噪声
  - 温漂
  - ADC
  - 精密模拟
  - IoT
---
# 精密电压基准源设计与噪声分析

在绝对电压、单端电流环（$4\sim 20\text{ mA}$）、电化学恒电位与精密 DAC 校准输出等**非比例式（Non-Ratiometric）**测量系统中，ADC 与 DAC 的传递函数直接锚定在参考电压 $V_{\text{REF}}$ 上：

$$
D_{\text{out}} = 2^N \cdot \frac{V_{\text{IN}}}{V_{\text{REF}}}, \qquad V_{\text{DAC}} = \frac{D_{\text{in}}}{2^N} \cdot V_{\text{REF}}
$$

这意味着 **$V_{\text{REF}}$ 上的任何温漂、$0.1\sim 10\text{ Hz}$ 低频闪烁噪声与负载压降，都会按输入满量程比例 $1:1$ 复制为系统增益误差**。工程现场最常见的浪费，是花高价采购了 16-bit 或 24-bit 精密 ADC，却直接拿 $3.3\text{ V}$ 开关稳压器/LDO（温漂 $100\sim 150\text{ ppm}/^\circ\text{C}$）或片内粗糙基准充当 $V_{\text{REF}}$，导致全温区误差吞掉数十甚至上百个 LSB，实际准确度退化到还不如一颗配了精密基准的 12-bit ADC。

本文拆解带隙（Bandgap）、XFET 与埋层齐纳（Buried Zener）三大物理基准源的温度补偿与噪声机理，用不跳步算例定量计算 16-bit 与 24-bit 系统中温漂与 $1/f$ 噪声的 LSB 吞噬账本，并给出 SAR 动态基准抽流缓冲及 PCB 应力迟滞防护边界。

---

## 1. 三大电压基准物理架构对比：带隙、XFET 与埋层齐纳

### 1.1 带隙基准（Bandgap）的一阶与高阶曲率补偿

双极型晶体管的基极-发射极正向压降 $V_{\text{BE}}$ 具有负温度系数（CTAT，在室温下约为 $-2.0\text{ mV}/^\circ\text{C}$）；而两只工作在不同电流密度比 $J_1 / J_2 = M$ 下的对管，其压差 $\Delta V_{\text{BE}} = \frac{k_B T}{q}\ln M$ 与绝对温度严格成正比（PTAT，正温度系数，$+0.0862\ln M\text{ mV}/^\circ\text{C}$）。带隙基准通过精确电阻比 $K$ 将两者加权求和：

$$
V_{\text{BG}}(T) = V_{\text{BE}}(T) + K \cdot \frac{k_B T}{q}\ln M \approx 1.205\sim 1.225\text{ V}
$$

再经片内修调运放同相放大输出 $2.048\text{ V}$、$2.500\text{ V}$、$3.000\text{ V}$ 或 $4.096\text{ V}$。
- **固有物理局限**：$V_{\text{BE}}(T)$ 并非严格的直线，而是带有 $-T\ln T$ 非线性弯曲项！仅做一阶线性抵消的廉价带隙基准（如 REF30xx、LM4040），在 $25^\circ\text{C}$ 切点处斜率为零，但向低温 $-40^\circ\text{C}$ 与高温 $+125^\circ\text{C}$ 两侧呈抛物线下垂（温漂 $20\sim 100\text{ ppm}/^\circ\text{C}$）；高端带隙基准（如 TI REF50xx、REF70xx）必须引入二阶曲率修正电流，才能把全温区包络压进 $2\sim 3\text{ ppm}/^\circ\text{C}$。

### 1.2 埋层齐纳（Buried Zener）与结型场效应管（XFET）

- **埋层齐纳（如 ADI LTZ1000 / ADR1000、LTC6655 对比系列 AD587）**：表面齐纳击穿受硅-二氧化硅（$\text{Si-SiO}_2$）界面陷阱电荷随机捕获影响，$1/f$ 闪烁噪声与长期漂移很大。埋层齐纳通过离子注入把约 $+5.6\text{ V}\sim +6.5\text{ V}$ 的雪崩击穿结深埋在纯净单晶硅内部（正温漂约 $+2\text{ mV}/^\circ\text{C}$），再串联一只负温漂正向二极管（$-2\text{ mV}/^\circ\text{C}$）合成约 $7.0\sim 7.2\text{ V}$ 零温漂基准。其 **$0.1\sim 10\text{ Hz}$ 噪声（$\approx 1.2\text{ }\mu\text{V}_{\text{PP}}$）与年老化率（$< 2\text{ ppm/year}$）至今是固态基准的天花板**，代价是供电必须高于 $9\sim 12\text{ V}$ 且静态电流达毫安级（内置恒温槽时加热功耗数十毫瓦）。
- **XFET（Extra Implanted Junction FET，如 ADI ADR45xx 系列）**：利用两只不同沟道注入浓度的 JFET 夹断电压差（具备高线性度负温度系数且无双极型基极电流散粒噪声）与 PTAT 电流补偿，在单电源 $3\sim 5.5\text{ V}$ 低压供电下兼顾了 **$\le 1\sim 2\text{ ppm}/^\circ\text{C}$ 温漂与低至 $1\sim 2.7\text{ }\mu\text{V}_{\text{PP}}$ 的超低闪烁噪声**。

### 1.3 代表性真实器件手册参数对照

| 芯片型号 | 物理架构 / 拓扑 | 标称输出 $V_{\text{REF}}$ | 初始精度（$25^\circ\text{C}$ max） | 温漂 $\text{TC}_{\max}$（$-40\sim +125^\circ\text{C}$） | $0.1\sim 10\text{ Hz}$ 噪声 | 静态电流 $I_Q$（typ） | 长期老化（$1000\text{ h}$） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| TI LM4040A25 | 一阶带隙 / 并联 | $2.500\text{ V}$ | $\pm 0.1\%$ | $100\text{ ppm}/^\circ\text{C}$ | $35\text{ }\mu\text{V}_{\text{RMS}}$（宽带） | $\ge 60\text{ }\mu\text{A}$ 最小偏流 | $120\text{ ppm}$ |
| TI REF3030 | 一阶带隙 / 串联 | $3.000\text{ V}$ | $\pm 0.2\%$ | $50\text{ ppm}/^\circ\text{C}$ | $33\text{ }\mu\text{V}_{\text{PP}}$ | $42\text{ }\mu\text{A}$ | $70\text{ ppm}$（typ） |
| TI REF5025ID | 曲率补偿带隙 / 串联 | $2.500\text{ V}$ | $\pm 0.05\%$ | $3\text{ ppm}/^\circ\text{C}$ | $7.5\text{ }\mu\text{V}_{\text{PP}}$ | $800\text{ }\mu\text{A}$ | $50\text{ ppm}$（初千时） |
| ADI ADR4540B | XFET / 串联 | $4.096\text{ V}$ | $\pm 0.02\%$ | $2\text{ ppm}/^\circ\text{C}$（C 级 $1\text{ ppm}$） | $2.7\text{ }\mu\text{V}_{\text{PP}}$ | $700\text{ }\mu\text{A}$ | $25\text{ ppm}$ |
| ADI LTC6655BHLS8 | 精密低噪带隙 / 陶瓷封装 | $2.500\text{ V}$ | $\pm 0.025\%$ | $2\text{ ppm}/^\circ\text{C}$（$-40\sim +125^\circ\text{C}$） | $0.625\text{ }\mu\text{V}_{\text{PP}}$（$0.25\text{ ppm}_{\text{PP}}$） | $5.0\text{ mA}$ | $20\text{ ppm}$（LCC 瓷封） |
| ADI ADR1000 | 恒温槽埋层齐纳 | $6.62\text{ V}$ | 需外部微调 | $< 0.05\text{ ppm}/^\circ\text{C}$（恒温） | $0.9\text{ }\mu\text{V}_{\text{PP}}$ | $5\text{ mA}$ + 加热器电流 | $< 0.5\text{ ppm/year}$ |

---

## 2. 不跳步手算算例：温漂与 $0.1\sim 10\text{ Hz}$ 噪声在 16/24-bit 系统中的 LSB 吞噬账本

### 2.1 方框法（Box Method）温漂与 $1/f$ 不可平均定律

数据手册中的最大温度系数采用**方框法（Box Method）**定义：

$$
\text{TC}_{\text{box}}\text{ (ppm}/^\circ\text{C)} = \frac{V_{\max} - V_{\min}}{V_{\text{nom}} \cdot \left(T_{\max} - T_{\min}\right)} \times 10^6
$$

注意两条硬物理规律：
1. **单点室温校准只能消除初始偏差，消不掉温漂曲线**：因为每颗芯片在二阶/三阶拐点处的蝴蝶曲线（Butterfly Curve）走向各异，除非把整台设备塞进高低温箱做昂贵的多温点逐台标定，否则 $\text{TC}_{\text{box}}$ 就是户外/工业温变下的死误差上限。
2. **$0.1\sim 10\text{ Hz}$ 闪烁噪声（$1/f$ Noise）无法靠软件多点平均消除**：白噪声功率谱平坦，平均 $M$ 点可把噪声压低 $\sqrt{M}$ 倍；但 $1/f$ 噪声功率谱密度 $S_v(f) = K_f / f$ 在每十倍频程内能量相等（$0.01\sim 0.1\text{ Hz}$ 与 $0.1\sim 1\text{ Hz}$ 具有完全相同的均方根能量！）。当你为了“多平均”而把采集窗口从 $1\text{ s}$ 拉长到 $100\text{ s}$ 时，等效下限截止频率从 $1\text{ Hz}$ 降到 $0.01\text{ Hz}$，新纳入的超低频慢漂恰好抵消了高频段的收缩，峰峰值慢漂依然顽固盘踞！

### 2.2 算例 A：16-bit 工业采集系统（$V_{\text{IN}} = V_{\text{FS}} = 3.000\text{ V}$，工作温区 $-40^\circ\text{C}\sim +85^\circ\text{C}$）

16-bit 系统满量程 $2^{16} = 65\,536$ 码，单码步长：

$$
1\text{ LSB}_{16} = \frac{3.000\text{ V}}{65\,536} = 45.78\text{ }\mu\text{V}\quad (\text{相对占比 } 15.26\text{ ppm})
$$

假设在 $T_0 = +25^\circ\text{C}$ 完成出厂单点校准，现场最高/最低温偏离 $\Delta T_{\max} = \max(\lvert -40 - 25 \rvert, \lvert 85 - 25 \rvert) = 65^\circ\text{C}$（按全温区盒子跨度 $\Delta T_{\text{span}} = 125^\circ\text{C}$ 核算最坏漂移 $\Delta V_{\text{TC}} = V_{\text{nom}} \cdot \text{TC} \cdot \Delta T$）：

- **错误选型（用微功耗 REF3030，$\text{TC}_{\max} = 50\text{ ppm}/^\circ\text{C}$，$e_{n,1/f} = 33\text{ }\mu\text{V}_{\text{PP}}$）**：
    - 偏离 $25^\circ\text{C}$ 达 $65^\circ\text{C}$ 时的温漂电压（即便按半跨度 $65^\circ\text{C}$ 算）：

        $$
        \Delta V_{\text{TC}} = 3.000\text{ V} \times \left(50 \times 10^{-6}/^\circ\text{C}\right) \times 65^\circ\text{C} = 9.75\text{ mV} = \mathbf{213.0\text{ LSB}_{16}}!
        $$

    （若按方框全包络 $125^\circ\text{C}$ 极值差可达 $18.75\text{ mV} = 409.6\text{ LSB}_{16}$！）这颗 16-bit ADC 的全温区绝对准确度直接跌到了 $\log_2(65\,536 / 213) = \mathbf{8.26\text{ bits}}$！
    - 低频 $1/f$ 噪声占用：$\frac{33\text{ }\mu\text{V}_{\text{PP}}}{45.78\text{ }\mu\text{V}} = 0.72\text{ LSB}_{\text{PP}}$。
- **正确选型（换用 REF5030ID / MAX6070B，$\text{TC}_{\max} = 3\text{ ppm}/^\circ\text{C}$，$e_{n,1/f} \approx 9\text{ }\mu\text{V}_{\text{PP}}$）**：
    - $65^\circ\text{C}$ 温变下最大温漂：

        $$
        \Delta V_{\text{TC}} = 3.000\text{ V} \times \left(3 \times 10^{-6}/^\circ\text{C}\right) \times 65^\circ\text{C} = 585\text{ }\mu\text{V} = \mathbf{12.8\text{ LSB}_{16}} \quad (0.0195\%\text{ FS})
        $$

    - 低频噪声仅占 $0.20\text{ LSB}_{\text{PP}}$，在常温 $\pm 15^\circ\text{C}$ 机房内温漂仅 $2.9\text{ LSB}_{16}$，真正释放出 16-bit 精度。

### 2.3 算例 B：24-bit 精密电压测量中 $1/f$ 基准噪声如何卡死无闪烁上限

设 24-bit $\Sigma\Delta$ ADC（本身在 $5\text{ SPS}$、$G=1$ 下输入短路噪声仅 $0.6\text{ }\mu\text{V}_{\text{PP}}$）采用 **ADR4540B**（$V_{\text{REF}} = 4.096\text{ V}$，$1\text{ LSB}_{24} = \frac{4.096\text{ V}}{2^{24}} = \mathbf{0.244\text{ }\mu\text{V}}$，$0.1\sim 10\text{ Hz}$ 基准噪声 $V_{n,\text{ref}} = 2.7\text{ }\mu\text{V}_{\text{PP}}$）：
- **当输入接近零点（$V_{\text{IN}} = 10\text{ mV}$）时**：基准噪声向信号耦合的比例为 $\frac{V_{\text{IN}}}{V_{\text{REF}}} = \frac{10\text{ mV}}{4096\text{ mV}} = 0.00244$，耦合过来的基准噪声仅 $0.0066\text{ }\mu\text{V}_{\text{PP}}$，完全可忽略，系统总噪声等于 ADC 本底 $0.6\text{ }\mu\text{V}_{\text{PP}}$（占 $2.46\text{ LSB}_{24}$）。
- **当输入打到满量程（$V_{\text{IN}} = 4.096\text{ V}$）时**：基准噪声 $100\%$ 注入转换结果！总峰峰值噪声跃升为：

    $$
    V_{n,\text{total, PP}} = \sqrt{V_{n,\text{ADC, PP}}^2 + \left(\frac{V_{\text{IN}}}{V_{\text{REF}}} \cdot V_{n,\text{ref, PP}}\right)^2} = \sqrt{0.6^2 + 2.7^2} = 2.77\text{ }\mu\text{V}_{\text{PP}} = \mathbf{11.3\text{ LSB}_{24}}!
    $$

    满量程处的无闪烁峰峰值分辨率被基准源的 $1/f$ 噪声硬生生卡死在 $\log_2(4.096\text{ V} / 2.77\text{ }\mu\text{V}) = \mathbf{20.5\text{ bits}}$！若想在满度推进到 $22\text{ bits}$ 无闪烁，必须升级到 $0.625\text{ }\mu\text{V}_{\text{PP}}$ 的 LTC6655（或在基准后外挂由 $0.1\text{ Hz}$ 超大薄膜电容 C0G/聚丙烯 + 零漂运放构成的超低频有源滤波器，绝不能用漏电流巨大的铝电解电容做 $0.1\text{ Hz}$ 滤波！）。

---

## 3. SAR ADC 动态基准抽流缓冲与开尔文连接设计

### 3.1 为什么 SAR ADC 的 `REF` 引脚不能直接串一颗 $100\text{ }\Omega$ 滤波电阻

SAR ADC 在一次转换的 $N$ 个逐次逼近位判决时钟内，内部二进制电容 DAC 开关以数十 $\text{MHz}$ 频率高速切换，每一次位尝试（Bit Trial）都会从 `REF` 引脚瞬间抽走纳秒级尖峰脉冲电流，等效在采样率 $f_s$ 下产生与输入码字强相关的**动态平均抽流 $I_{\text{REF, avg}} \propto f_s \cdot C_{\text{DAC}} \cdot V_{\text{REF}}$**（例如 16-bit $1\text{ MSPS}$ SAR ADC 平均基准电流可达 $300\text{ }\mu\text{A}\sim 1\text{ mA}$，且在半量程码附近抽流最剧烈）。

- **灾难性接法**：在基准芯片输出与 SAR ADC `REF` 脚之间串一颗 $R = 100\text{ }\Omega$ 的 RC 降噪电阻！$500\text{ }\mu\text{A}$ 随输入电压变化的动态电流在 $100\text{ }\Omega$ 上产生高达 **$50\text{ mV}$（超过 $1000\text{ LSB}_{16}$）的非线性积分误差（INL 彻底崩盘）**！
- **正确驱动拓扑**：
    1. 在基准源输出后先接宽带 RC 降噪（如 $1\text{ k}\Omega + 10\text{ }\mu\text{F}$，截止频率 $15.9\text{ Hz}$ 把基准宽带白噪声全部滤净）；
    2. 紧跟一颗**宽带低输出阻抗零漂或低失调运放（如 OPA320 / ADA4805-1）做单位增益缓冲**；
    3. 在缓冲运放输出紧贴 SAR ADC `REF` 引脚（走线长度 $< 3\text{ mm}$）放置 **$10\text{ }\mu\text{F}\sim 22\text{ }\mu\text{F}$ 低 ESR X7R 储能大电容**，让每一个位判决瞬间的尖峰电荷全部由这颗本地大电容就地供给（使单次转换期间的电压跌落 $\Delta V_{\text{droop}} = \frac{Q_{\text{conv}}}{C_{\text{ref}}} \ll \frac{1}{2}\text{ LSB}$），而运放需针对 $10\text{ }\mu\text{F}$ 大容性负载设计双反馈（In-the-Loop RISO）或选本身在大电容负载下稳定的专用基准缓冲器（如 REF60xx 自带片内毫欧级缓冲器）。

```text
                       宽带降噪 RC          宽带大电容稳定缓冲器          本地电荷池
  [ADR4540 / REF5040]---[1 kOhm]---+--------(+) \                       (紧贴 ADC < 3mm)
                                   |             OPA320/REF6040 >---+------+---> SAR ADC VREF
                                [10 uF]   +--(-) /                  |      |
                                   |      |                         |   [22 uF X7R]
                                   |      +-----(Kelvin Sense+)-----+      |
                                  AGND                                  AGND (Kelvin REF_GND)
```

### 3.2 开尔文四线感知（Force / Sense）消除铜箔阻抗

$10\text{ mil}$ 宽、$1\text{ oz}$ 铜厚的 PCB 走线每厘米电阻约 $20\text{ m}\Omega$。若基准同时给电桥或电流环提供 $10\text{ mA}$ 负载电流，$3\text{ cm}$ 共享走线上的压降就有 $10\text{ mA} \times 60\text{ m}\Omega = 600\text{ }\mu\text{V}$（在 $4.096\text{ V}$ 16-bit 系统中吃掉 $9.6\text{ LSB}$！）。凡带 `OUT_F`/`OUT_S` 与 `GND_F`/`GND_S` 的精密基准（或缓冲运放反相反馈端），其 `Sense+` 与 `Sense-` 走线必须严禁分流任何电源/数字返回电流，单独成对走线直达 ADC 的 `REFP` 与 `REFGND` 焊盘根部再单点闭合。

---

## 4. 隐蔽工程失效边界：焊接热冲击、机械应力迟滞与长期老化

1. **塑封芯片 PCB 机械弯曲应力（Piezo-Resistive Stress）与吸湿膨胀**：环氧树脂塑封（SOIC-8、SOT-23、MSOP）会紧紧包裹内部硅裸片。当拧紧外壳安装螺钉导致 PCB 微弯、或空气湿度从 $30\%\text{ RH}$ 升至 $85\%\text{ RH}$ 引起塑封料吸湿膨胀时，硅片上的压阻应力可使原本 $2\text{ ppm}/^\circ\text{C}$ 的顶级基准输出**凭空漂移 $50\sim 300\text{ ppm}$**！
    - **硬对策**：在精密基准芯片四周铣出 **U 型或三面镂空应力释放槽（PCB Stress Relief Slot，仅留无应力一侧窄桥走线）**，严禁放置在螺钉孔、板边分板 V-Cut 槽 $15\text{ mm}$ 范围内；对湿度敏感的 20-bit+ 计量产品，必须换用无吸湿应力的**气密陶瓷封装（Hermetic Ceramic LCC，如 LTC6655LS8 / ADR45xxW 系列）**。
2. **回流焊热冲击与温度迟滞（Thermal Hysteresis）**：经历 $260^\circ\text{C}$ 无铅回流焊后，塑封基准内部应力处于亚稳态，上电前 $100\sim 300\text{ 小时}$ 输出会出现 $50\sim 150\text{ ppm}$ 的快速初态漂移；即使老化后，经历一次 $-40^\circ\text{C} \to +85^\circ\text{C} \to +25^\circ\text{C}$ 循环回到同一温度点，输出也会回不到原值（迟滞典型值 $20\sim 100\text{ ppm}$）。高精度仪器必须在贴片后执行 **$125^\circ\text{C}$ 高温烘烤老化（Burn-in）或高低温应力释放循环后，再进行最终出厂标定**。
3. **输出电容 ESR 禁区诱发基准内部 LDO 振荡**：许多串联型带隙基准（尤其是早期低压差拓扑如 REF30xx / LM4120 / ADR42x 的特定负载区）对输出端陶瓷电容的等效串联电阻（ESR）有严格稳定窗口（通常在手册中画作“隧道死亡区 Tunnel of Death”）：误并一颗 ESR 仅 $2\text{ m}\Omega$ 的大容量多层陶瓷电容（MLCC）可能消掉补偿零点，令基准输出叠加几十毫伏的百千赫自激波纹！务必逐页核查具体型号数据手册的 *Capacitive Load vs. ESR Stability* 曲线，必要时在 MLCC 上显式串联一颗 $0.22\sim 1.0\text{ }\Omega$ 阻尼电阻。

---

## 参考文献

1. Kester, W. *Data Conversion Handbook*, Chapter 7: *Data Converter Support Circuits — Voltage References*, Analog Devices / Newnes, 2005; Analog Devices Tutorial MT-087 *Voltage References*, 2009.
2. Wang, M. *Voltage Reference Selection Basics*, Texas Instruments White Paper SLYY154A, 2021.
3. Analog Devices. *ADR4520 / ADR4525 / ADR4530 / ADR4533 / ADR4540 / ADR4550 Ultralow Noise, High Accuracy Voltage References Datasheet*, Rev. D, 2022; *LTC6655 0.25ppm Noise, Low Drift Precision Reference Datasheet*, Rev. G, 2020.
4. Texas Instruments. *REF50xx Low-Noise, Very Low Drift, Precision Voltage Reference Datasheet* (SBOS410J), 2020; *REF30xx 50-ppm/degC max, 50-uA, SOT-23 Series Voltage Reference Datasheet* (SBVS032H), 2018.
5. Widlar, R. J. "New Developments in IC Voltage Regulators," *IEEE Journal of Solid-State Circuits*, vol. 6, no. 1, pp. 2–7, Feb. 1971; Brokaw, A. P. "A Simple Three-Terminal IC Bandgap Reference," *IEEE JSSC*, vol. 9, no. 6, pp. 388–393, Dec. 1974.
