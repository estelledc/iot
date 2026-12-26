---
schema_version: '1.0'
id: strain-gauge-wheatstone-bridge
title: 应变片与惠斯通电桥测量电路
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - bridge-circuit-sensor-excitation
  - instrumentation-amplifier-ina
  - load-cell-hx711-interface
tags:
  - 应变片
  - 惠斯通电桥
  - 称重
  - 仪表放大器
  - 温度补偿
  - 信号调理
  - IoT
---
# 应变片与惠斯通电桥测量电路

在智能仓储料斗称重、桥梁结构健康监测（SHM）与机器人关节力矩反馈中，铝合金或合金钢弹性体在额定安全载荷下的表面微应变（Microstrain）通常不超过 $500\sim 1500\text{ }\mu\varepsilon$（即形变率 $0.05\%\sim 0.15\%$）。贴附其上的金属箔应变片阻值仅发生约 $0.1\%\sim 0.3\%$ 的微弱变化——以 $350\text{ }\Omega$ 应变片承受 $1\text{ }\mu\varepsilon$ 分辨率要求为例，对应的电阻变化只有 $0.7\text{ m}\Omega$。直接用恒流源加单端 ADC 测量时，不仅 $350\text{ }\Omega$ 巨大的基线直流电压会吃光 ADC 动态范围，而且环境温度哪怕波动 $1^\circ\text{C}$，金属与基底热膨胀差异产生的视在应变就能淹没数十微应变的真实力学信号。

惠斯通电桥（Wheatstone Bridge）通过差分对消剥离了静态基线电阻，并在相邻桥臂间天然消去共模温漂，将微欧级电阻变化转化为毫伏级纯差分信号。本文完整推导 1/4 桥、半桥与全桥的精确传递函数与非线性项，核算自热功耗密度上限与比例式 24-bit 称重链路噪声，并拆解引线压降、蠕变与安装失效边界。

---

## 1. 电阻应变效应与惠斯通电桥严格推导

### 1.1 灵敏系数（Gauge Factor）物理来源

金属导体长度为 $L$、截面积为 $A$、电阻率为 $\rho$，标称电阻 $R = \rho L / A$。对其取全微分并引入材料泊松比 $\nu = -(\Delta D / D)/(\Delta L / L)$，轴向应变 $\varepsilon = \Delta L / L$ 引起的相对电阻变化率为：

$$
\frac{\Delta R}{R} = (1 + 2\nu)\varepsilon + \frac{\Delta \rho / \rho}{\varepsilon}\varepsilon = GF \cdot \varepsilon
$$

式中无量纲比例常数 $GF$ 即为应变片灵敏系数：
- **康铜（Constantan，Cu-Ni 合金）与卡玛合金（Karma，Ni-Cr-Al-Fe）**：几何形变项 $1 + 2\nu \approx 1.6$，压阻效应项约 $0.4\sim 0.5$，合计 **$GF \approx 2.0\sim 2.1$**，非线性度 $< 0.05\%$，可通过热处理匹配钢（$11\text{ ppm}/^\circ\text{C}$）或铝（$23\text{ ppm}/^\circ\text{C}$）的热膨胀系数实现自温补。
- **单晶硅半导体应变片**：压阻项主导，$GF$ 高达 $100\sim 175$，但电阻温度系数与灵敏度温漂大两个数量级，仅用于片上做精密温补的硅压阻压力芯体。

### 1.2 1/4 桥、半桥与全桥传递函数及非线性误差

```text
                V_EX (+)  [同时接入 ADC REFP 实现比例测量]
                   |
          +--------+--------+
          |                 |
        [R_1]             [R_2]
          |                 |
  OUT+ <--+    ΔV_OUT       +--> OUT-
          |                 |
        [R_4]             [R_3]
          |                 |
          +--------+--------+
                   |
                  GND     [同时接入 ADC REFN]
```

按上图桥臂编号，差分输出电压与激励电压 $V_{\text{EX}}$ 的精确比值为：

$$
\frac{\Delta V_{\text{OUT}}}{V_{\text{EX}}} = \frac{R_4}{R_1 + R_4} - \frac{R_3}{R_2 + R_3} = \frac{R_2 R_4 - R_1 R_3}{(R_1 + R_4)(R_2 + R_3)}
$$

设初始平衡时四臂标称阻值均为 $R$，分别考察典型贴片构型：

1. **单臂工作 1/4 桥**（$R_4 = R + \Delta R$，$R_1 = R_2 = R_3 = R$）：

    $$
    \frac{\Delta V_{\text{OUT}}}{V_{\text{EX}}} = \frac{R + \Delta R}{2R + \Delta R} - \frac{1}{2} = \frac{\Delta R / R}{4\left(1 + \frac{\Delta R}{2R}\right)} = \frac{GF \cdot \varepsilon}{4\left(1 + \frac{GF \cdot \varepsilon}{2}\right)} \approx \frac{GF \cdot \varepsilon}{4}
    $$

    - **固有非线性误差**：分母含有 $\frac{GF \cdot \varepsilon}{2}$。当测量大应变 $\varepsilon = 5000\text{ }\mu\varepsilon$、$GF = 2.0$ 时，线性近似 $\frac{GF \cdot \varepsilon}{4}$ 会产生 $\delta_{\text{NL}} \approx \frac{GF \cdot \varepsilon}{2} = 0.5\%$ 的原理性非线性，必须在固件中按反函数 $\varepsilon = \frac{4(\Delta V / V_{\text{EX}})}{GF \cdot [1 - 2(\Delta V / V_{\text{EX}})]}$ 修正。
    - **无自温补能力**：环境升温 $\Delta T$ 引起的 $\Delta R_T$ 与受力 $\Delta R_\varepsilon$ 无法区分。

2. **拉压对称半桥**（悬臂梁上表面受拉 $R_4 = R + \Delta R + \Delta R_T$，下表面受压 $R_1 = R - \Delta R + \Delta R_T$；$R_2 = R_3 = R$）：

    $$
    \frac{\Delta V_{\text{OUT}}}{V_{\text{EX}}} = \frac{R + \Delta R + \Delta R_T}{2R + 2\Delta R_T} - \frac{1}{2} = \frac{\Delta R}{2(R + \Delta R_T)} \approx \frac{GF \cdot \varepsilon}{2}
    $$

    - **收益**：共模温漂 $\Delta R_T$ 在分子中完全相减归零，灵敏度提升至 1/4 桥的 $2$ 倍，且分母中力学项 $+\Delta R$ 与 $-\Delta R$ 完全抵消，消除了桥路原理性非线性。

3. **四臂差动全桥**（双剪切梁/S 型称重传感器：$R_2 = R_4 = R + \Delta R$ 受拉，$R_1 = R_3 = R - \Delta R$ 受压）：

    $$
    \frac{\Delta V_{\text{OUT}}}{V_{\text{EX}}} = \frac{R + \Delta R}{2R} - \frac{R - \Delta R}{2R} = \frac{\Delta R}{R} = GF \cdot \varepsilon
    $$

    - 若为柱式轴向传感器（两臂贴主应力方向受 $+\varepsilon$，另两臂横向贴附感受泊松收缩 $-\nu\varepsilon$，取钢材 $\nu = 0.3$），则输出为 $\frac{\Delta V_{\text{OUT}}}{V_{\text{EX}}} = \frac{GF(1 + \nu)\varepsilon}{2} = 0.65 \cdot GF \cdot \varepsilon$。工业标准称重传感器通常设计在额定满载时输出灵敏度 **$S_{\text{LC}} = 2.0\text{ mV/V}$**（对应等效全桥应变 $1000\text{ }\mu\varepsilon$）。

| 桥路拓扑 | 有效工作片 | 输出电压比 $\Delta V_{\text{OUT}} / V_{\text{EX}}$ | 桥路原理非线性 | 温度自补偿 | 典型适用构件 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1/4 桥（三线制） | 1 | $\frac{GF \cdot \varepsilon}{4(1 + GF\cdot\varepsilon/2)}$ | 有（$\approx \frac{1}{2}GF\cdot\varepsilon$） | 无（需贴补偿虚片） | 局部单点表面应力普查 |
| 半桥（拉压对称） | 2 | $\frac{GF \cdot \varepsilon}{2}$ | 零 | 抵消一阶热输出 | 悬臂弯曲梁、纯弯矩测量 |
| 全桥（四臂拉压） | 4 | $GF \cdot \varepsilon$ | 零 | 四臂对称抵消最佳 | 工业称重传感器、扭矩轴 |
| 全桥（双轴泊松） | 4 | $\frac{1+\nu}{2} GF \cdot \varepsilon$ | 极小（$<0.02\%$） | 抵消轴向热膨胀 | 柱式压向测力计 |

---

## 2. 激励自热功率限制与长电缆六线制补偿

### 2.1 栅区功率密度与自热零漂算例

提高激励电压 $V_{\text{EX}}$ 能成比例增大微伏输出，但电桥总功耗 $P_{\text{total}} = \frac{V_{\text{EX}}^2}{R_{\text{bridge}}}$，单枚应变片分担功率为：

$$
P_{\text{gauge}} = \frac{(V_{\text{EX}} / 2)^2}{R_g} = \frac{V_{\text{EX}}^2}{4 R_g}
$$

根据 Vishay Micro-Measurements 技术规范 TN-502，应变片敏感栅不发生热零漂的允许功率密度 $p_D = P_{\text{gauge}} / A_{\text{grid}}$ 强依赖于被测基底的导热率：
- **厚铝板/铜件**（优良散热体）：允许 $3.1\sim 7.8\text{ mW/mm}^2$；
- **普通结构钢**：允许 $1.6\sim 3.1\text{ mW/mm}^2$；
- **玻璃钢复合材料（CFRP/GFRP）或工程塑料**（绝热基底）：仅允许 **$0.3\sim 0.8\text{ mW/mm}^2$**！

**核算算例**：将敏感栅面积 $A_{\text{grid}} = 3.0\text{ mm} \times 2.0\text{ mm} = 6.0\text{ mm}^2$ 的 **$120\text{ }\Omega$** 应变片贴在碳纤维无人机机臂上，若按传统工业仪表直接施加 $V_{\text{EX}} = 10\text{ V}$：

$$
P_{\text{gauge}} = \frac{10^2}{4 \times 120\text{ }\Omega} = 208.3\text{ mW} \implies p_D = \frac{208.3\text{ mW}}{6.0\text{ mm}^2} = 34.7\text{ mW/mm}^2
$$

功率密度超出复合材料上限 **43 倍**，上电数秒内胶层局部温升超过 $15^\circ\text{C}$，读数持续蠕变且无法归零！改用 **$350\text{ }\Omega$ 或 $1000\text{ }\Omega$ 应变片 + $V_{\text{EX}} = 3.3\text{ V}$ 脉冲占空比激励**（例如 $350\text{ }\Omega$ 在 $3.3\text{ V}$ 下连续功率 $P_{\text{gauge}} = \frac{3.3^2}{4 \times 350} = 7.78\text{ mW}$，功率密度 $1.3\text{ mW/mm}^2$；再配合 $10\%$ 占空比脉冲供电降至 $0.13\text{ mW/mm}^2$），即可同时解决自热漂移与电池续航瓶颈（连续 $3.3\text{ V}/350\text{ }\Omega = 9.43\text{ mA}$ 经 $10\%$ 占空比降至 $0.94\text{ mA}$）。

### 2.2 四线制电缆压降陷阱与六线制开尔文遥感（Sense）

工业地磅或塔吊称重传感器常拖带 $20\text{ m}$ 电缆。假设四线制电缆单根铜阻 $R_w = 1.5\text{ }\Omega$，传感器桥阻 $R_b = 350\text{ }\Omega$，板端发出的激励电压为 $V_{\text{SRC}} = 5.000\text{ V}$，真正加到桥体根部的电压被分压衰减为：

$$
V_{\text{EX, bridge}} = V_{\text{SRC}} \cdot \frac{R_b}{R_b + 2 R_w} = 5.000 \times \frac{350}{350 + 3.0} = 4.9575\text{ V}
$$

不仅直接损失 $0.85\%$ 灵敏度（增益误差），更严重的是夏季电缆升温 $30^\circ\text{C}$ 时，$2 R_w$ 增加 $3.0 \times 0.00393 \times 30 = 0.354\text{ }\Omega$，产生 **$-0.10\%$ 的满量程温度增益漂移**（超出 OIML C3 级电子秤 $0.03\%$ 总误差限值 3 倍！）。

**解决方法（六线制全比例接法）**：增设一对不走电流的反馈线 `SENSE+`、`SENSE-`，在传感器壳体内部直接与 `EXC+`、`EXC-` 并接，拉回板端直接驱动 24-bit ADC 的基准端 `REFP`、`REFN`。此时 ADC 基准电压恒等于桥体真实激励电压 $V_{\text{REF}} = V_{\text{EX, bridge}}$，电缆压降与激励电源温漂在比例式转换 $\frac{\Delta V_{\text{OUT}}}{V_{\text{EX, bridge}}}$ 中 $100\%$ 抵消。

---

## 3. 完整 24-bit 称重链路噪声与分度值手算算例

### 3.1 设计目标：OIML C3 级 $30\text{ kg}$ 台秤（检定分度数 $n = 3000$，显示分辨率 $1\text{ g}$）

- **称重传感器参数**：量程 $C_{\max} = 30\text{ kg}$，灵敏度 $S = 2.0\text{ mV/V}$，输入阻抗 $380\text{ }\Omega$，输出阻抗 $350\text{ }\Omega$。
- **激励与前端选型**：$V_{\text{EX}} = V_{\text{REF}} = 3.3\text{ V}$ 全比例供电；模拟前端分别核算 **低成本专用芯片 HX711** 与 **工业级 ADS1232 / AD7190**。

### 3.2 逐步微伏预算核算

1. **满量程信号与单克（$1\text{ g} = 1/30\,000$ 量程）微伏增量**：
    - 满载 $30\text{ kg}$ 差分输出：

        $$
        \Delta V_{\text{FS}} = S \cdot V_{\text{EX}} = 2.0\text{ mV/V} \times 3.3\text{ V} = 6.60\text{ mV} = 6600\text{ }\mu\text{V}
        $$

    - 检定分度值 $e = 10\text{ g}$（$3000$ 分度）对应电压：$\Delta V_{10\text{g}} = \frac{6600\text{ }\mu\text{V}}{3000} = 2.20\text{ }\mu\text{V}$。
    - 内部精细显示 $d = 1\text{ g}$（$30\,000$ 分度）对应电压：

        $$
        \Delta V_{1\text{g}} = \frac{6600\text{ }\mu\text{V}}{30\,000} = 0.22\text{ }\mu\text{V} = 220\text{ nV}
        $$

2. **对比方案 A：Avia HX711（通道 A，PGA = 128，采样率 $10\text{ SPS}$）**：
    - 查阅 HX711 数据手册：输入折合均方根噪声 $V_{n,\text{RMS}} = 50\text{ nV}_{\text{RMS}}$（$10\text{ SPS}$），对应 $99.9\%$ 置信度峰峰值闪烁噪声为：

        $$
        V_{n,\text{PP}} = 6.6 \times 50\text{ nV} = 330\text{ nV}_{\text{PP}} = 0.33\text{ }\mu\text{V}_{\text{PP}}
        $$

    - **核算结论**：单次未滤波读数峰峰值抖动为 $\frac{0.33\text{ }\mu\text{V}}{0.22\text{ }\mu\text{V/g}} = 1.5\text{ g}$。它能稳稳满足 $10\text{ g}$ 检定分度，但要稳定显示 $1\text{ g}$ 不跳字，固件需做 $8$ 点滑动平均（将白噪声压低 $\sqrt{8} = 2.83$ 倍至 $0.12\text{ }\mu\text{V}_{\text{PP}} \approx 0.53\text{ g}_{\text{PP}}$，代价是阶跃响应延迟增至 $0.8\text{ s}$），且需注意 HX711 输入失调温漂高达 $\pm 0.4\text{ mV}$（满量程 $6\%$），必须依赖上电去皮与零点跟踪算法。

3. **对比方案 B：TI ADS1232（PGA = 128，$10\text{ SPS}$）**：
    - 查阅 ADS1232 数据手册（SBAS350F Table 1，$V_{\text{REF}} = 3.3\text{ V}$ 同阶外推）：$10\text{ SPS}$、$G=128$ 时输入折合噪声 $V_{n,\text{RMS}} = 17\text{ nV}_{\text{RMS}}$，峰峰值噪声仅 **$110\text{ nV}_{\text{PP}}$**！
    - **核算结论**：无需长窗口平均，单点无闪烁分辨力即达 $\frac{6600\text{ }\mu\text{V}}{0.11\text{ }\mu\text{V}} = 60\,000$ 码（$0.5\text{ g}$ 级），输入失调温漂仅 $10\text{ nV}/^\circ\text{C}$（环境变 $20^\circ\text{C}$ 零漂仅 $0.2\text{ }\mu\text{V} < 1\text{ g}$），可直接用于贸易结算衡器。

---

## 4. 固件实现：HX711 时序临界保护与脉冲休眠控制

HX711 采用非标准双线同步串口（`DOUT` + `PD_SCK`），**最隐蔽的现场 Bug 来自 RTOS/无线中断抢占**：HX711 规定当 `PD_SCK` 高电平持续超过 **$60\text{ }\mu\text{s}$** 时，芯片立即复位并进入掉电模式（Power-Down）！若 MCU 在移位循环中拉高 `PD_SCK` 后恰好被 BLE/Wi-Fi 协议栈中断抢占 $100\text{ }\mu\text{s}$，当次读数不仅被截断为 `0x7FFFFF` 或乱码，还会打乱后续通道/增益脉冲计数。因此在拉高至拉低 `PD_SCK` 的 $1\text{ }\mu\text{s}$ 窗口内必须包裹关中断临界区：

```c
#include <stdbool.h>
#include <stdint.h>

/* 平台抽象接口: GPIO 读写、微秒延时与中断临界区 */
extern int  gpio_read_dout(void);
extern void gpio_write_sck(int level);
extern void delay_us(uint32_t us);
extern uint32_t enter_critical_section(void);
extern void exit_critical_section(uint32_t primask);

typedef enum {
    HX711_CHA_GAIN_128 = 1, /* 共 25 个脉冲 */
    HX711_CHB_GAIN_32  = 2, /* 共 26 个脉冲 */
    HX711_CHA_GAIN_64  = 3  /* 共 27 个脉冲 */
} hx711_mode_t;

/**
 * @brief 读取一次 24-bit 有符号补码称重采样 (防中断拉长 SCK 误进掉电)
 */
bool hx711_read_raw(hx711_mode_t next_mode, int32_t *out_code) {
    /* DOUT 为高表示 ADC 仍在转换中 */
    if (gpio_read_dout() != 0) {
        return false;
    }

    uint32_t raw = 0;
    for (int i = 0; i < 24; i++) {
        uint32_t mask = enter_critical_section();
        gpio_write_sck(1);
        delay_us(1); /* 手册要求 T3: 0.2 us ~ 50 us (典型 1 us, 严禁 > 60 us!) */
        uint32_t bit = (gpio_read_dout() != 0) ? 1u : 0u;
        gpio_write_sck(0);
        exit_critical_section(mask);

        raw = (raw << 1) | bit;
        delay_us(1); /* 手册要求 T4 >= 0.2 us */
    }

    /* 发送第 25~27 个脉冲锁存下次转换的通道与增益 */
    for (int p = 0; p < (int)next_mode; p++) {
        uint32_t mask = enter_critical_section();
        gpio_write_sck(1);
        delay_us(1);
        gpio_write_sck(0);
        exit_critical_section(mask);
        delay_us(1);
    }

    /* 24-bit 二进制补码符号扩展至 int32_t */
    if ((raw & 0x00800000u) != 0u) {
        raw |= 0xFF000000u;
    }
    *out_code = (int32_t)raw;
    return true;
}

/**
 * @brief 电池供电节点采样完毕后主动关断电桥激励与 ADC (< 1.5 uA)
 *        注意: 唤醒拉低 PD_SCK 后必须丢弃前 4 个建立周期 (10 SPS 下约 400 ms)!
 */
void hx711_enter_power_down(void) {
    gpio_write_sck(0);
    delay_us(1);
    gpio_write_sck(1);
    delay_us(80); /* 保持高电平 > 60 us 进入掉电并关断片外 PNP 桥压稳压管 */
}
```

---

## 5. 工程失效边界与现场排障

1. **长期静载蠕变（Creep）与滞后（Hysteresis）**：工业料仓常年处于半满静载，铝合金弹性体晶界滑移与环氧胶层松弛会导致读数在数小时至数周内单向漂移（典型 C3 传感器 $30\text{ min}$ 蠕变为 $\pm 0.02\%\sim \pm 0.03\%\text{ FS}$）。动态台秤可通过空载“零点自动跟踪（Zero-Tracking）”消除，但**连续不腾空的储罐料位监测绝不能开启自动零点跟踪**（否则缓慢进料会被误判为零漂吃掉），必须选用密封激光焊接不锈钢波纹管/剪切梁传感器并配合温度传感器做二元零点补偿。
2. **粘贴与防潮绝缘崩溃**：现场自贴应变片时，若胶层混入微气泡或偏离主应力轴 $\theta = 5^\circ$，轴向应变读数即按 $\cos^2\theta$ 衰减并混入横向剪切分量；潮湿环境下若聚氨酯/硅橡胶防护层开裂，应变片对金属构件绝缘电阻从 $> 1000\text{ M}\Omega$ 跌至 $10\text{ M}\Omega$，相当于给单侧桥臂并联了 $10\text{ M}\Omega$ 电阻，在 $350\text{ }\Omega$ 桥路中直接造成 $\frac{350}{4 \times 10^7} \approx 8.75\text{ }\mu\varepsilon$ 的虚假漂移。现场验收要求桥体对壳体绝缘电阻 $\ge 2000\text{ M}\Omega$（$50\text{ V}$ 兆欧表，严禁用 $500\text{ V}$ 击穿应变栅！）。
3. **机械冲击过载屈服与旁路寄生力**：螺栓紧固力矩不均、横向管道热膨胀顶死料斗（Shunt Force）或叉车砸落超过 $150\%\text{ FS}$ 安全过载限值，会使弹性体进入塑性变形，表现为卸载后空载码值永久偏移超过满量程 $5\%$。结构设计必须在传感器旁设置限位止挡螺栓（留 $0.5\sim 1.0\text{ mm}$ 间隙）与柔性波纹管软连接。
4. **单电源 INA 共模输入死区**：分立设计若用单电源 $3.3\text{ V}$ 供电的仪表放大器放大桥路输出，桥路共模电压固定在 $V_{\text{EX}}/2 = 1.65\text{ V}$；但若将 INA 的 `REF` 引脚接地且传感器出现微小的负向失调（空载输出 $-0.5\text{ mV}$），输出就会死死撞在 $0\text{ V}$ 下轨无法测出零点偏移！单电源电桥 INA 的 `REF` 引脚必须用低输出阻抗运放缓冲抬升至 $0.2\text{ V}\sim V_{\text{DD}}/2$。

---

## 参考文献

1. Hoffmann, K. *An Introduction to Measurements using Strain Gages*, Hottinger Baldwin Messtechnik GmbH (HBM), Darmstadt, 1989.
2. Vishay Precision Group (Micro-Measurements). *Optimizing Strain Gage Excitation Levels*, Tech Note TN-502, 2015; *Errors Due to Wheatstone Bridge Nonlinearity*, Tech Note TN-507, 2010.
3. Texas Instruments. *ADS1232 / ADS1234 24-Bit Analog-to-Digital Converter for Bridge Sensors Datasheet* (SBAS350F), 2015.
4. Avia Semiconductor. *HX711 24-Bit Analog-to-Digital Converter (ADC) for Weigh Scales Datasheet*, Rev. 1.0, 2014.
5. OIML R 60-1. *Metrological Regulation for Load Cells — Part 1: Metrological and Technical Requirements*, International Organization of Legal Metrology, 2021.
