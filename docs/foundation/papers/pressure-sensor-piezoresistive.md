---
schema_version: '1.0'
id: pressure-sensor-piezoresistive
title: 压阻式压力传感器工作原理与MEMS制造
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - bridge-circuit-sensor-excitation
tags:
  - 压阻效应
  - 压力传感器
  - MEMS
  - 惠斯通电桥
  - 温度补偿
  - 膜片
  - 工业IoT
---
# 压阻式压力传感器工作原理与MEMS制造

在工业液压管网变送器、无人机气压高度计、呼吸机气道微压监测及智能水表水锤诊断中，**硅基压阻式微机电系统（Piezoresistive MEMS）压力传感器**占据了最核心的出货份额。与靠几何截面积拉伸改变电阻的传统金属箔式应变片（应变灵敏度系数 $G \approx 2.0$）不同，单晶硅在机械应力下能通过能带分裂改变空穴/电子迁移率，使等效压阻灵敏度系数高达 $G \approx 80\text{–}150$ [1, 2]。但高灵敏度的物理背面是**极其剧烈的半导体温度交叉敏感性**——未经补偿的硅压阻电桥不仅存在零位温漂（TCO），其**灵敏度温度系数（Temperature Coefficient of Sensitivity, TCS）更达到约 $-0.18\%\text{ 至 }-0.24\%/\mathrm{K}$**（温升 $50\ \mathrm{K}$ 满量程直接缩水 $10\%$！）[2, 5]。只有打通晶向压阻张量、薄硅膜应力分布、恒流/数字二维温补与充油隔离封装全链路，才能把毫伏级电桥输出变成现场可信的 $0.1\%\ \mathrm{FS}$ 压力读数。

---

## 1. 单晶硅各向异性压阻物理与惠斯通电桥推演

### 1.1 (100) 硅晶圆 $\langle 110 \rangle$ 晶向压阻方程

金属导体的电阻 $R = \rho \frac{L}{A}$ 受力变化主要源于长度拉长、截面变细的泊松几何形变：$\frac{\Delta R}{R} = (1 + 2\nu)\varepsilon + \frac{\Delta\rho}{\rho}$，其中金属 $\frac{\Delta\rho}{\rho} \approx 0$，故 $G \approx 1 + 2 \times 0.3 = 1.6\text{–}2.0$。而在 1954 年 C. S. Smith 发现的半导体压阻效应中 [1]，单轴应力破坏了硅晶体立方对称性，引起价带轻/重空穴能带发生相对劈裂与载流子有效质量重分布，$\frac{\Delta\rho}{\rho}$ 比几何项大出 **50–100 倍**。

在主流 **(100) 晶面 n 型单晶硅衬底**上，通过硼离子注入沿互相垂直的 **$[110]$ 与 $[\bar{1}10]$ 晶向**制作 p 型扩散压敏电阻时，电阻相对变化率由纵向应力 $\sigma_l$（平行电流方向）与横向应力 $\sigma_t$（垂直电流方向）线性叠加决定 [2, 3]：

$$
\frac{\Delta R}{R} = \pi_l \, \sigma_l + \pi_t \, \sigma_t
$$

其中纵向压阻系数 $\pi_l = \frac{1}{2}(\pi_{11} + \pi_{12} + \pi_{44})$，横向压阻系数 $\pi_t = \frac{1}{2}(\pi_{11} + \pi_{12} - \pi_{44})$。对于 p 型硅，剪切分量 $\pi_{44}$（低掺杂室温约 $+138.1 \times 10^{-11}\ \mathrm{Pa}^{-1}$）远大于 $\pi_{11}, \pi_{12}$，使得 **$\pi_l \approx +\frac{1}{2}\pi_{44} > 0$ 且 $\pi_t \approx -\frac{1}{2}\pi_{44} < 0$（大小近似相等、符号严格相反！）** [1, 2]。

### 1.2 单臂电桥基线与四臂推挽惠斯通电桥方程

将压敏电阻接入激励电压为 $V_{\mathrm{exc}}$ 的惠斯通电桥：
- **单工作臂（1/4 桥）基准关系**：若电桥仅 1 个臂为纵向受拉压敏电阻 $R_1 = R + \Delta R$（其中 $\frac{\Delta R}{R} = \pi_l \sigma$），其余 3 个臂为不受应力的固定匹配电阻 $R$，在线性小信号 $\Delta R \ll R$ 下差分输出与激励电压之比为：

$$
\frac{\Delta V}{V_{\mathrm{exc}}} = \frac{R + \Delta R}{2R + \Delta R} - \frac{1}{2} \approx \frac{\Delta R}{4R} = \frac{\pi_l \, \sigma}{4}
$$

- **MEMS 四有效臂全桥推挽（Full-Bridge Push-Pull）倍增**：在周边固支的方形硅薄膜四条边中点最大弯曲应力区，沿同一 $[110]$ 方向布置四颗完全对称的 p 型电阻——上下两条边中点的 $R_1, R_4$ 电流平行于主法向拉应力（$\sigma_l \gg \sigma_t \implies \frac{\Delta R}{R} = +\delta$），左右两条边中点的 $R_2, R_3$ 电流垂直于主法向拉应力（$\sigma_t \gg \sigma_l$，因 $\pi_t \approx -\pi_l \implies \frac{\Delta R}{R} = -\delta$）：

```text
          方形 (100) 硅膜片俯视图                     全桥推挽差分连接
      ┌────────────[ R1: +ΔR ]────────────┐               V_exc (+)
      │  ┌─────────────────────────────┐  │                   │
      │  │                             │  │              ┌────┴────┐
      │ [R2]     硅薄膜受压下凹弯曲     [R3]│             R1(+ΔR)   R2(-ΔR)
      │ -ΔR      边缘产生最大拉应力     -ΔR│              ├► V+   V-◄┤
      │  │                             │  │             R3(-ΔR)   R4(+ΔR)
      │  └─────────────────────────────┘  │              └────┬────┘
      └────────────[ R4: +ΔR ]────────────┘                  GND
```

此时电桥输出精确放大为单臂桥的 **4 倍**，且四个同批注入电阻的共模温度阻值漂移（$\mathrm{TCR}$）在一阶上相互抵消：

$$
\frac{\Delta V}{V_{\mathrm{exc}}} = \frac{(R + \Delta R)^2 - (R - \Delta R)^2}{(2R)^2} = \frac{\Delta R}{R} \approx \pi_l \, \sigma_{\mathrm{edge}}
$$

---

## 2. 硅膜片应力、满量程输出与 TCS 温度漂移补偿手算算例

### 2.1 不跳步算例：$100\ \mathrm{kPa}$ 量程芯片结构设计与恒压 vs 恒流温漂账本

**设计输入**：设计一颗满量程表压 $P_{\mathrm{FS}} = 100\ \mathrm{kPa}$（$1\ \mathrm{bar}$）的工业级 MEMS 压阻芯体。选用周边固支方形单晶硅膜片（杨氏模量 $E_{\mathrm{Si}} = 169\ \mathrm{GPa}$，泊松比 $\nu = 0.28$），有效边长 $a = 1\,000\ \mu\mathrm{m}$，腐蚀控制膜厚 $h = 25\ \mu\mathrm{m}$（宽厚比 $a/h = 40$）。为降低非线性温漂，硼注入表面浓度选在中高掺杂 $N_A \approx 1.5 \times 10^{19}\ \mathrm{cm}^{-3}$，此时室温（$25\ ^\circ\mathrm{C}$）有效纵向压阻系数折减至 $\pi_{\mathrm{eff}} = 4.0 \times 10^{-10}\ \mathrm{Pa}^{-1}$，桥臂标称电阻 $R_0 = 5.0\ \mathrm{k\Omega}$，电阻正温度系数 $\mathrm{TCR} = +1\,800\ \mathrm{ppm/K}$（$+0.18\%/\mathrm{K}$），压阻系数负温度系数 $\mathrm{TCS}_V = -2\,000\ \mathrm{ppm/K}$（$-0.20\%/\mathrm{K}$）[2, 5]。

1. **校核大挠度几何线性度与断裂安全裕度**：
    - 方形固支薄板中心最大挠度 $w_0 = 0.0138 \frac{P a^4}{E_{\mathrm{Si}} h^3}$（已折入 $\nu = 0.28$ 刚度项）：

        $$w_0 = 0.0138 \times \frac{10^5\ \mathrm{Pa} \times (10^{-3}\ \mathrm{m})^4}{169 \times 10^9\ \mathrm{Pa} \times (25 \times 10^{-6}\ \mathrm{m})^3} = \mathbf{0.523\ \mu\mathrm{m}}$$

        因 $w_0 / h = 0.523 / 25 = \mathbf{2.09\%} \ll 20\%$（小挠度薄板线性判据 $w_0 < h/5$），几何非线性误差 $<0.15\%\ \mathrm{FS}$。
    - 四边中点表面最大法向弯曲拉应力 $\sigma_{\mathrm{edge}} \approx 0.308 \, P \left(\frac{a}{h}\right)^2$ [3]：

        $$\sigma_{\mathrm{edge}} = 0.308 \times 10^5\ \mathrm{Pa} \times 40^2 = \mathbf{49.28\ \mathrm{MPa}}$$

        远低于单晶硅湿法/干法刻蚀膜片断裂强度（$>1\,000\ \mathrm{MPa}$），具备 $>10\times$ 爆破过载裕度。

2. **计算室温满量程电桥电学输出**：
    - 桥臂相对阻值变化率：$\frac{\Delta R}{R_0} = \pi_{\mathrm{eff}} \, \sigma_{\mathrm{edge}} = 4.0 \times 10^{-10}\ \mathrm{Pa}^{-1} \times 49.28 \times 10^6\ \mathrm{Pa} = \mathbf{1.971\%}$。
    - 若仅用单有效臂（1/4 桥）：归一化灵敏度为 $\frac{\Delta R}{4 R_0} = 4.93\ \mathrm{mV/V}$；采用四臂推挽全桥：归一化灵敏度达 **$19.71\ \mathrm{mV/V}$**。
    - 在 $V_{\mathrm{exc}} = 3.30\ \mathrm{V}$ 恒压供电下，室温 $100\ \mathrm{kPa}$ 满量程差分输出为：

        $$\Delta V_{\mathrm{FS}}(25\ ^\circ\mathrm{C}) = 3.30\ \mathrm{V} \times 0.01971 = \mathbf{65.04\ \mathrm{mV}}$$

3. **核算 $-15\ ^\circ\mathrm{C}\text{ 至 }+85\ ^\circ\mathrm{C}$（跨度 $\Delta T = 100\ \mathrm{K}$）下的灵敏度漂移（TCS）与恒流自补偿奇迹**：
    - **若采用恒压源 $V_{\mathrm{exc}} = 3.30\ \mathrm{V}$ 供电**：当温度从 $25\ ^\circ\mathrm{C}$ 升至 $85\ ^\circ\mathrm{C}$（$\Delta T = +60\ \mathrm{K}$）时，压阻系数随晶格声子散射增强而跌落 $\mathrm{TCS}_V \cdot \Delta T = -0.20\%/\mathrm{K} \times 60\ \mathrm{K} = \mathbf{-12.0\%}$！满量程输出从 $65.04\ \mathrm{mV}$ 跌至 **$57.24\ \mathrm{mV}$**，若不补偿，真实 $100\ \mathrm{kPa}$ 压力会被直接误报为 $88\ \mathrm{kPa}$！
    - **若改为恒流源 $I_{\mathrm{exc}} = \frac{3.30\ \mathrm{V}}{5.0\ \mathrm{k\Omega}} = 0.660\ \mathrm{mA}$ 激励电桥** [5]：
        随着温度升高 $\Delta T$，电桥输入总等效电阻同步增大 $R_B(T) = R_0 (1 + \mathrm{TCR}\cdot \Delta T)$，迫使加在电桥两端的实际激励电压自动按正温度系数抬升 $V_B(T) = I_{\mathrm{exc}} R_0 (1 + \mathrm{TCR}\cdot \Delta T)$！代入输出方程：

        $$\Delta V_{\mathrm{FS}}(T) = I_{\mathrm{exc}} R_0 (1 + \mathrm{TCR}\cdot \Delta T) \cdot S_0 (1 + \mathrm{TCS}_V \cdot \Delta T) \approx \Delta V_{\mathrm{FS},0} \bigl[1 + (\mathrm{TCR} + \mathrm{TCS}_V)\Delta T\bigr]$$

        一正一负直接对冲：残余灵敏度温漂骤降至 $\mathrm{TCS}_I \approx +0.18\%/\mathrm{K} - 0.20\%/\mathrm{K} = \mathbf{-0.02\%/\mathrm{K}}$，**无需任何软件介入，仅靠一颗模拟恒流源就把全温区满度漂移直接压小了 10 倍**！在此基础上再配合传感器调理 ASIC（如 TI PGA309 或 Bosch BMP280/BMP390 片内 NVM 二维温度-压力高阶多项式 [4, 5]），即可将全温区综合总误差带（TEB）收敛至 $\pm 0.1\%\text{–}0.25\%\ \mathrm{FS}$。

---

## 3. 体硅微加工工艺、介质隔离封装与片上数字补偿实现

### 3.1 绝压、表压与 316L 充油隔离结构差异

1. **背面腐蚀与参考腔键合（体微加工 Bulk Micromachining）**：在双面抛光 (100) 硅晶圆正面完成硼离子注入压敏电桥与金属互连后，背面利用氢氧化钾（KOH）/ 四甲基氢氧化铵（TMAH）各向异性湿法腐蚀（沿 $\langle 111 \rangle$ 晶面自然形成 $54.74^\circ$ 倾角梯形腔并结合电化学自停止控制膜厚公差在 $\pm 0.5\ \mu\mathrm{m}$ 内）或深反应离子刻蚀（DRIE）掏空出薄硅膜；随后在真空腔内将硅片背面与热膨胀系数高度匹配的**硼硅玻璃（Pyrex 7740）在 $400\ ^\circ\mathrm{C}$、$800\text{–}1\,000\ \mathrm{V}$ 高压下执行阳极键合（Anodic Bonding）** [3]：
    - **绝压传感器（Absolute，如气压计 BMP390）**：玻璃底座无孔，封死高真空参考腔（残压 $<1\ \mathrm{Pa}$）；
    - **表压传感器（Gauge，如液位/轮胎表压）**：玻璃底座中心激光打穿导压通气孔，使膜片背面连通当地环境大气压。
2. **恶劣流体充油隔离封装（Media-Isolated Oil-Filled）**：裸硅膜片与铝键合焊盘一旦直接接触自来水、污水、制冷剂或酸碱蒸汽，数天内即发生电化学腐蚀断路。工业投入式液位计与管道变送器将 MEMS 裸片封装在焊接有 **316L 不锈钢或钛合金波纹隔离膜片** 的金属腔内，抽高真空后充注去气二甲基硅油（或氟油），外部流体压力经不锈钢波纹膜无损液压传递至内部硅芯片 [5]。

### 3.2 二阶数字温度先行补偿参考实现（Bosch BMP280/390 架构）

高度集成的数字气压芯片在出厂多温多压舱标定时，为每颗芯片独立烧写了 11–14 个 NVM 校准系数。主机端解算必须严格遵循“**先读原始温度解算高分辨率精细温度中间量 `t_fine`，再用 `t_fine` 动态修正压力电桥零位（Offset）与跨度（Span）**”的两步耦合顺序（注意防范 `var1 == 0` 除零与 32 位有符号整数移位溢出）[4]：

```c
#include <stdint.h>

typedef struct {
    uint16_t dig_T1; int16_t dig_T2, dig_T3;
    uint16_t dig_P1; int16_t dig_P2, dig_P3, dig_P4, dig_P5, dig_P6, dig_P7, dig_P8, dig_P9;
    int32_t  t_fine;
} bmp280_calib_t;

// 严格纯 64 位定点补偿 (完全无 FPU 依赖，适用于无浮点单元的 Cortex-M0+/M3 节点)，返回 Q24.8 定点 Pa (除以 256 即为 Pa)
uint32_t bmp280_compensate_pressure_q24_8(int32_t adc_T, int32_t adc_P, bmp280_calib_t *c) {
    // 第 1 步: 先解算片上硅温传感器精细温度字 t_fine
    int32_t t1 = ((((adc_T >> 3) - ((int32_t)c->dig_T1 << 1))) * ((int32_t)c->dig_T2)) >> 11;
    int32_t t2 = (((((adc_T >> 4) - ((int32_t)c->dig_T1)) * ((adc_T >> 4) - ((int32_t)c->dig_T1))) >> 12) *
                  ((int32_t)c->dig_T3)) >> 14;
    c->t_fine = t1 + t2;

    // 第 2 步: 用 t_fine 同步消除压阻电桥零位温漂 (TCO) 与灵敏度温漂 (TCS) 及二阶弯曲非线性
    int64_t var1 = ((int64_t)c->t_fine) - 128000;
    int64_t var2 = var1 * var1 * (int64_t)c->dig_P6;
    var2 = var2 + ((var1 * (int64_t)c->dig_P5) << 17);
    var2 = var2 + (((int64_t)c->dig_P4) << 35);
    var1 = ((var1 * var1 * (int64_t)c->dig_P3) >> 8) + ((var1 * (int64_t)c->dig_P2) << 12);
    var1 = (((((int64_t)1) << 47) + var1)) * ((int64_t)c->dig_P1) >> 33;
    if (var1 == 0) {
        return 0; // 防异常 NVM 全零除零硬故障
    }
    int64_t p = 1048576 - adc_P;
    p = (((p << 31) - var2) * 3125) / var1;
    var1 = (((int64_t)c->dig_P9) * (p >> 13) * (p >> 13)) >> 25;
    var2 = (((int64_t)c->dig_P8) * p) >> 19;
    p = ((p + var1 + var2) >> 8) + (((int64_t)c->dig_P7) << 4);
    return (uint32_t)p; // 输出单位: 1/256 Pa (例如返回 25939200 代表 101325.00 Pa)
}
```

---

## 4. 真实失效边界与工程防坑

1. **管网水锤瞬态（Water Hammer）一秒击穿 $10\times$ 稳态压力膜片**
    - **失效机理**：供水管道标称工作水压仅 $0.6\ \mathrm{MPa}$，工程师按常规 $2\times$ 余量选了 $1.0\ \mathrm{MPa}$ 量程（爆破压力 $3.0\ \mathrm{MPa}$）的压阻变送器。结果现场电磁阀在 $20\ \mathrm{ms}$ 内瞬间关阀截流，水柱动能转化为焦科夫斯基水锤压力波 $\Delta P = \rho c_s \Delta v \approx 1000 \times 1200 \times 3.5 = \mathbf{4.2\ \mathrm{MPa}}$，单次毫秒级尖峰直接震碎硅膜片！
    - **工程对策**：快速启闭电磁阀与柱塞泵出口**必须在传感器引压口前端加装多孔烧结金属脉冲阻尼器（Pressure Snubber，微孔节流滤除毫秒尖峰）**，或改用无空腔厚陶瓷电容/厚膜应变芯体。
2. **安装拧紧扭矩与过回流焊残余应力拉偏零点**
    - **失效机理**：① 消费级 LGA 金属盖微型气压计（如 BMP388）若焊盘下方走过孔、涂覆硬质三防漆或 PCB 锁螺丝紧邻芯片 $3\ \mathrm{mm}$ 以内，板弯应力传递到管壳会使读数无故偏移 $2\text{–}5\ \mathrm{hPa}$（海拔误跳 $20\text{–}40\ \mathrm{m}$）[4]；② 工业螺纹变送器用管钳大力拧死在变形法兰上，壳体径向挤压同样引起零点漂移。
    - **工程对策**：MEMS 芯片粘片（Die Attach）必须使用超软低模量有机硅贴片胶做机械应力去耦；工业变送器安装拧紧到位且静置热平衡后，必须在大气通气状态下执行一次**现场零点扣除（Zero Trim）**。
3. **投入式表压液位计“导气电缆”被扎带勒死或结露堵塞**
    - **失效机理**：投入水箱底部的表压式静压液位计（$P_{\mathrm{fluid}} - P_{\mathrm{atm}} = \rho g H$）电缆内部藏有一根直通膜片背面的细毛细导气管，用来实时平衡大气压波动。施工工人图整齐用尼龙扎带把电缆死死勒扁，或未在电缆接线盒顶端加装分子筛干燥管导致湿气冷凝水柱堵死毛细管，结果台风过境大气压下降 $30\ \mathrm{hPa}$ 时，水箱明明没进水，液位读数却凭空暴涨 $+0.30\ \mathrm{m}$！

---

## 5. 参考文献

[1] Smith, C. S. "Piezoresistance Effect in Germanium and Silicon." *Physical Review*, 94(1), 42–49, 1954.
[2] Barlian, A. A., Park, W.-T., Mallon, J. R., Rastegar, A. J., & Pruitt, B. L. "Review: Semiconductor Piezoresistance for Microsystems." *Proceedings of the IEEE*, 97(3), 513–552, 2009.
[3] Senturia, S. D. *Microsystem Design*. Springer, Chapters 9 & 18 (Case Study: Piezoresistive Pressure Sensor), 2001.
[4] Bosch Sensortec GmbH. *BMP280 / BMP390 Digital Pressure Sensor Datasheet*, Document BST-BMP280-DS001-26, 2021.
[5] Texas Instruments. *PGA309 Voltage Output Programmable Sensor Conditioner User's Guide (SBOU024B)* & *Bridge Sensor Signal Conditioning Application Report (SLAA034)*, 2018.
