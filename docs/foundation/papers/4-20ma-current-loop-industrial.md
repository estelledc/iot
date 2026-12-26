---
schema_version: '1.0'
id: 4-20ma-current-loop-industrial
title: 4-20mA电流环在工业IoT中的信号传输
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites:
  - current-sense-resistor-shunt
  - adc-calibration-offset-gain-error
tags:
  - 4-20mA
  - 电流环
  - 工业传感
  - HART
  - NAMUR
  - 变送器
  - 信号调理
---

# 4-20mA电流环在工业IoT中的信号传输

在化工厂区或轧钢车间里，现场压力变送器与中控室 PLC / 物联网边缘网关之间往往隔着 $200\text{–}1000\text{ m}$ 桥架电缆，桥架旁紧挨着 $400\text{ V}$ 大功率变频电机动力线。如果直接用 $0\text{–}10\text{ V}$ 或 $0\text{–}5\text{ V}$ 模拟电压传信号，不出 50 米就会同时撞上三重物理失效：现场机柜与中控柜之间存在 $1\text{–}5\text{ V}$ 的工频地电位差 $\Delta V_{\text{GND}}$ 直接叠加在读数上、高输入阻抗接收端把长电缆变成拾取变频器高频电场干扰的天线，而且当读数为 $0\text{ V}$ 时系统根本分不清是“管道压力真为零”还是“信号线被挖断了”。

诞生于 20 世纪 50 年代气动信号（$3\text{–}15\text{ psi}$）电气化标准（ISA-50.00.01 / IEC 60381-1）的 **$4\text{–}20\text{ mA}$ 电流环**，至今仍是工业物联网现场存量占比超过 70% 的模拟接口。它用一条极其干净的模拟电路原理同时解决了抗干扰、长距离压降免疫、断线自诊断与两线制远端无源取电四个工程难题。

---

## 1. 为什么电流环能抗百米干扰？（澄清 $0\text{–}10\text{ V}$ 与电流环的真实阻抗物理）

初学者常看到一种错误解释，以为“$0\text{–}10\text{ V}$ 接收端输入电阻只有几百欧，所以跟几十欧导线分压产生百分之十几的误差”。**这违背真实电路常识**——任何标准工业 $0\text{–}10\text{ V}$ 采集卡的输入阻抗 $R_{\text{in}}$ 都高达 **$100\text{ k}\Omega\text{–}10\text{ M}\Omega$**，单靠 $50\text{ }\Omega$ 导线电阻的静态分压其实不足 $0.05\%$。$0\text{–}10\text{ V}$ 在长距离工业现场真正崩溃的原因是**高阻抗节点对耦合噪声与地电位差的零防御力**：

1. **电容耦合电磁干扰（EMI）对比**：设邻近动力线通过线间寄生电容向信号线注入了 $I_{\text{noise}} = 10\text{ }\mu\text{A}$ 的开关毛刺电流。
    - 在 **$0\text{–}10\text{ V}$ 电压环**中（若发送端经限流电阻输出或高频下传输线阻抗高，接收端 $R_{\text{in}} = 100\text{ k}\Omega$），高频干扰电流在输入阻抗上可感应出百毫伏至数伏的电压尖峰；更重要的是，发送端参考地与接收端参考地之间的工频地电位差 $\Delta V_{\text{GND}}$（例如 $1.2\text{ V}$）会 $1:1$ 窜入单端电压读数，直接造成 **$12\%$ 满量程误差**！
    - 在 **$4\text{–}20\text{ mA}$ 电流环**中，变送器是一个动态输出阻抗 $Z_{\text{out}} > 1\text{ M}\Omega$ 的受控恒流源，接收端仅跨接一颗低阻精密采样电阻 **$R_{\text{sense}} = 250\text{ }\Omega$**（或 $100\text{ }\Omega$）。串联闭合回路中电流处处相等，沿线几十欧姆导线压降与数伏特的地电位浮动完全由变送器内部调整管的管压降（顺应电压，Compliance Voltage）自动吸收，只要不突破电源裕量，回路直流电流严格等于设定值 $I_{\text{sig}}$；而外部电容耦合进来的 $10\text{ }\mu\text{A}$ 干扰电流流过低阻 $250\text{ }\Omega$（并联抗混叠电容后交流阻抗更低）仅产生 $\le 2.5\text{ mV}$ 压降，滤除后几乎不可见。
2. **“活零点（Live Zero）”的双重使命**：下限选 $4\text{ mA}$ 而非 $0\text{ mA}$，一是把 $0\text{ mA}$（电缆断线或供电跳闸）与量程 $0\%$（精确输出 $4.000\text{ mA}$）从物理上彻底区分开；二是这保底的 **$4\text{ mA}$ 静态电流正好为远端变送器自身的传感器、ADC 与 MCU 提供工作电源**，从而省去单独铺设供电电缆，实现**两线制（Loop-Powered）**传输。

---

## 2. 两线制电流环回路电压预算与功耗边界手算

两线制（2-Wire）变送器串联在 $+24\text{ V}$ 直流电源与接收端采样电阻之间，电源与信号共用唯一一对双绞屏蔽线：

```
                     ┌──────────── 远端两线制变送器 (最低维持压降 V_tx,min) ────────────┐
  +24V DC (±10%) ────┤ (+)  [LDO <3.2mA 供传感器+MCU+DAC] ──► [V-to-I 调整管 Q1]  (-) ├────┐
   (工业开关电源)    └──────────────────────────────────────────────────────────────────┘    │
       │                                                                                     │ R_wire (单程线阻)
       │         ┌────────── 中控室 AI 采集卡 / IoT 网关模拟前端 ──────────┐                 ▼
      GND ───────┤───────┬───────────────[ R_sense = 250 Ω ]───────────────┴───[TVS + 限流/防反二极管 V_drop]
                         │                       │
                        GND              RC 抗混叠滤波 ──► 16/24-bit ADC
```

在设计两线制变送器或核算最远布线距离时，必须同时满足**大电流端（$22\text{ mA}$ 故障满偏）的电压顺应预算**与**小电流端（$3.5\text{ mA}$ 故障下偏）的器件功耗预算**这两条硬不等式。

### 2.1 回路最大允许负载电阻 $R_{\text{loop,max}}$ 精算

在最严苛工况下：工业 $24\text{ V}$ 电源处于 $-10\%$ 欠压下限（$V_{\text{supply,min}} = 21.6\text{ V}$），变送器需要输出 NAMUR NE43 高端故障报警电流 $I_{\text{max}} = 21.5\text{ mA}$（$0.0215\text{ A}$）。设变送器自身维持正常工作所需的最低端子电压（Minimum Terminal Voltage）为 $V_{\text{tx,min}} = 10.0\text{ V}$，回路防反接肖特基二极管与浪涌保护压降 $V_{\text{drop}} = 0.6\text{ V}$，网关采样电阻 $R_{\text{sense}} = 250\text{ }\Omega$：

1. 扣除变送器最低维持电压与二极管压降后，留给外部线阻与采样电阻的总顺应电压裕量为：

    $$
    V_{\text{compliance}} = V_{\text{supply,min}} - V_{\text{tx,min}} - V_{\text{drop}} = 21.6 - 10.0 - 0.6 = 11.0\text{ V}
    $$

2. 外部回路允许的最大总电阻为：

    $$
    R_{\text{ext,max}} = \frac{V_{\text{compliance}}}{I_{\text{max}}} = \frac{11.0\text{ V}}{0.0215\text{ A}} \approx 511.6\text{ }\Omega
    $$

3. 扣除接收端采样电阻 $R_{\text{sense}} = 250\text{ }\Omega$（若串接了带 $250\text{ }\Omega$ 内阻的隔离安全栅还需再扣 $250\text{ }\Omega$！），留给往返双绞铜缆的最大允许线阻为 $R_{\text{wire,max}} = 511.6 - 250 = 261.6\text{ }\Omega$。采用标准 $0.75\text{ mm}^2$（约 AWG 18，单根直流电阻约 $24.5\text{ }\Omega/\text{km}$，往返每公里 $49\text{ }\Omega$）工业屏蔽双绞线，最大无削顶传输距离高达 $261.6 / 49 \approx 5.3\text{ km}$（实际工程受分布电容与 HART 交流衰减限制，常规控制在 $1.5\text{–}2\text{ km}$ 以内）。

> **致命削顶边界**：如果回路里既串了 $250\text{ }\Omega$ 现场数显表头，又串了 $250\text{ }\Omega$ 安全栅和 $250\text{ }\Omega$ PLC 采样电阻（外部总阻 $750\text{ }\Omega$），在 $20\text{ mA}$ 时外部压降就高达 $15.0\text{ V}$，留给变送器的端子电压只剩 $21.6 - 15.0 - 0.6 = 6.0\text{ V} < V_{\text{tx,min}}(10\text{ V})$！此时调整管进入饱和区失去恒流能力，输出电流会被死死卡在约 $14.6\text{ mA}$（对应 $66\%$ 假读数），无论现场压力再怎么升高读数也纹丝不动！

### 2.2 两线制变送器的 $3.5\text{ mA}$ 生死功耗红线

两线制变送器为了能够输出 NAMUR NE43 规定的低端故障报警电流（$\le 3.6\text{ mA}$，典型设为 $3.5\text{ mA}$），**整块变送器电路板上所有芯片（电桥激励 + 仪表放大器 + $\Sigma\Delta$ ADC + 超低功耗 MCU + 环路 DAC 静态电流）的总消耗电流 $I_{\text{quiescent}}$ 必须严格 $< 3.2\text{–}3.4\text{ mA}$**，余下部分由环路 DAC 的并联调整管旁路补齐到目标电流 $I_{\text{loop}} \in [3.5, 22]\text{ mA}$！
一旦选错了一颗运行电流 $12\text{ mA}$ 的主控 MCU 或直接点亮了一颗 $10\text{ mA}$ 的电源指示 LED，变送器的零点电流就会被强行顶高到 $> 12\text{ mA}$，永远无法回落到 $4\text{ mA}$——遇到红外气体传感器、超声换能器或电磁流量计励磁线圈等大功耗负载时，就必须改用供电与信号分离的**三线制或四线制**接线。

---

## 3. 发送端与网关接收端硬件电路设计

### 3.1 变送器端：环路专用 V/I 驱动器（TI XTR115/XTR111 vs ADI AD5420）

- **两线制环路供电型**（如 TI **XTR115 / XTR116** 或 ADI **AD5421** 16 位 SPI 环路 DAC）：芯片自带低压差稳压器（从环路吸取 $< 200\text{–}300\text{ }\mu\text{A}$ 静态电流，向外提供稳定的 $3.3\text{ V}/5\text{ V}$ 电源和精密基准源供 MCU 与传感器使用），注意被供电的传感器与 MCU 的局部参考地 `IRET` 是**浮动的（不与远端 24V 电源地直接短接）**，所有本地返回电流必须全部汇回 `IRET` 引脚被电流反馈环路精确计量，若局部地误触金属外壳接地，漏掉的电流会直接变成输出误差！
- **三线制独立供电型**（如 TI **XTR111** 或 ADI **AD5420**）：拥有独立 `GND`，跨导转换关系由一颗外部高精度设定电阻 $R_{\text{SET}}$ 决定（例如 XTR111 满足 $I_{\text{OUT}} = 10 \cdot \frac{V_{\text{IN}}}{R_{\text{SET}}}$，取 $R_{\text{SET}} = 2.50\text{ k}\Omega$ 时，$0.1\text{–}0.5\text{ V}$ 或经分压的 $0.5\text{–}2.5\text{ V}$ 线性映射为 $4\text{–}20\text{ mA}$，满量程非线性度 $< 0.015\%$）。

### 3.2 IoT 网关接收端：$3.3\text{ V}$ ADC 采样、防误接 $24\text{ V}$ 烧毁保护与误差链核算

现代低功耗 MCU / 独立 ADC 多采用 $V_{\text{REF}} = 2.5\text{ V}$ 或 $3.3\text{ V}$ 供电，若直接沿用老式 PLC 的 $250\text{ }\Omega$ 采样电阻，在 $20\text{ mA}$ 时产生 $5.0\text{ V}$ 电压会直接击穿 $3.3\text{ V}$ ADC 引脚！更常见的是现场电工接线失误，**把 $+24\text{ V}$ 电源正极不经变送器直接短接到了网关 AI+ 端子上**：若无前端限流，瞬间流过 $150\text{ }\Omega$ 采样电阻的电流高达 $24 / 150 = 160\text{ mA}$，耗散功率 $P = \frac{24^2}{150} = 3.84\text{ W}$，0805 精密贴片电阻会在半秒内冒烟烧毁！

工业网关模拟输入通道的标准防护与调理参数设计如下：
1. **采样电阻阻值与温漂选型**：适配 $V_{\text{REF}} = 3.3\text{ V}$（或 $2.5\text{ V}$）ADC 时，常选 **$R_{\text{sense}} = 150\text{ }\Omega$**（或 **$100\text{ }\Omega$**）：
    - 在 $R_{\text{sense}} = 150\text{ }\Omega$ 下：$4\text{ mA} \to 0.600\text{ V}$，$20\text{ mA} \to 3.000\text{ V}$，$21.5\text{ mA}$ 故障上限 $\to 3.225\text{ V} < 3.3\text{ V}$，完全不削顶；正常满载功耗仅 $0.0215^2 \times 150 \approx 69.3\text{ mW}$。
    - **温漂核算**：必须选用初始容差 $\le \pm 0.05\%\text{–}0.1\%$、温度系数 $\mathrm{TCR} \le \pm 10\text{–}25\text{ ppm}/^\circ\text{C}$ 的精密薄膜电阻（Thin-Film）。若贪便宜用了 $\pm 1\% / 200\text{ ppm}/^\circ\text{C}$ 的普通厚膜电阻，机柜温升 $\Delta T = 40^\circ\text{C}$ 就会凭空产生 $200 \times 40 = 8000\text{ ppm} = 0.8\%$ 的温漂，把后端 16 位 ADC 的精度毁得一干二净。
2. **输入过流与浪涌保护**：在 AI+ 入口串联自恢复保险丝（PTC）或耗尽型 MOSFET 电子限流器（钳位在 $28\text{–}35\text{ mA}$），并联 $30\text{ V}$ TVS 管吸收 IEC 61000-4-5 浪涌；在 $R_{\text{sense}}$ 后级经 $R_f = 10\text{ k}\Omega, C_f = 100\text{ nF}$ 一阶抗混叠低通滤波（$f_c \approx 159\text{ Hz}$）及钳位肖特基进入 ADC，即使采样电阻端短暂冲高到 $24\text{ V}$，$10\text{ k}\Omega$ 也将灌入 ADC 保护二极管的电流限制在 $< 2.1\text{ mA}$ 安全范围内。
3. **端到端均方根（RSS）误差链手算**：设变送器满量程误差 $e_{\text{tx}} = 0.075\%$，采样电阻初始精度+温漂 $e_{\text{R}} = 0.10\%$，16 位 ADC 积分非线性与增益误差 $e_{\text{ADC}} = 0.02\%$，外部基准源（如 REF3033 / ADR4525）误差 $e_{\text{ref}} = 0.05\%$。由于线阻误差为 $0\%$，四项独立随机误差的均方根总不确定度为：

    $$
    e_{\text{total,RSS}} = \sqrt{0.075^2 + 0.10^2 + 0.02^2 + 0.05^2}\% = \sqrt{0.018525}\% \approx 0.136\%\text{ FS}
    $$

---

## 4. NAMUR NE43 故障诊断代码与 HART 数模同传机制

### 4.1 NAMUR NE43 状态机与工程量线性转换（C 语言实现）

德国工业过程控制标准 **NAMUR NE43** 统一规范了利用正常测量区间 $[4.0, 20.0]\text{ mA}$ 两侧的裕量带传递变送器自诊断故障（避免把传感器探头损坏当成极限工况触发错误联锁）：

| 回路实测电流 $I_{\text{loop}}$ | NAMUR NE43 状态判定 | 物理成因与网关处置动作 |
|-------------------------------|---------------------|------------------------|
| $I < 3.60\text{ mA}$ | **低端故障 / 断线 (`FAULT_LOW_BURN`)** | 信号线开路、24V 掉电，或变送器内部自检故障主动下拉至 $\le 3.5\text{ mA}$ |
| $3.60\text{ mA} \le I < 4.00\text{ mA}$ | **量程下溢缓冲 (`UNDER_RANGE`)** | 有效测量（零点轻微负漂或微负压），按线性外推或钳位至下限 `LRV` |
| **$4.00\text{ mA} \le I \le 20.00\text{ mA}$** | **正常测量区间 (`NORMAL`)** | 工程量 $\mathrm{PV} = \mathrm{LRV} + \frac{I - 4.0}{16.0} \cdot (\mathrm{URV} - \mathrm{LRV})$ |
| $20.00\text{ mA} < I \le 20.50\text{ mA}$（至 $21.0\text{ mA}$） | **量程上溢缓冲 (`OVER_RANGE`)** | 过程量轻微超满度但传感器未坏，保留有效读数并置位超限预警 |
| $I > 21.00\text{ mA}$ | **高端故障 (`FAULT_HIGH_BURN`)** | 变送器检测到敏感元件损坏主动拉满至 $\ge 21.5\text{ mA}$，或电缆对电源短路 |

```c
#include <stdint.h>
#include <math.h>

typedef enum {
    LOOP_OK = 0,
    LOOP_UNDER_RANGE,
    LOOP_OVER_RANGE,
    LOOP_FAULT_WIRE_OPEN_OR_LOW,  /* < 3.6 mA */
    LOOP_FAULT_SENSOR_HIGH        /* > 21.0 mA */
} namur_ne43_status_t;

/* 16-bit 单端 ADC 采集转换：默认 R_sense = 150.0 Ohm, V_ref = 3.300 V */
namur_ne43_status_t current_loop_decode(uint16_t adc_code, float v_ref, float r_sense,
                                        float lrv, float urv,
                                        float *out_ma, float *out_pv) {
    float v_sense = ((float)adc_code / 65535.0f) * v_ref;
    float i_ma    = (v_sense / r_sense) * 1000.0f;
    *out_ma = i_ma;

    if (i_ma < 3.60f) {
        *out_pv = NAN;
        return LOOP_FAULT_WIRE_OPEN_OR_LOW;
    }
    if (i_ma > 21.00f) {
        *out_pv = NAN;
        return LOOP_FAULT_SENSOR_HIGH;
    }

    *out_pv = lrv + ((i_ma - 4.0f) / 16.0f) * (urv - lrv);
    if (i_ma < 4.00f)  return LOOP_UNDER_RANGE;
    if (i_ma > 20.50f) return LOOP_OVER_RANGE;
    return LOOP_OK;
}
```

### 4.2 HART 协议：为什么接入 HART 调制解调器必须要求回路串联 $\ge 230\text{–}250\text{ }\Omega$ 阻抗？

**HART（Highway Addressable Remote Transducer，IEC 61158）**在不中断原有 $4\text{–}20\text{ mA}$ 模拟控制环的前提下，采用 **Bell 202 频移键控（FSK，波特率 $1200\text{ bps}$）**在直流电流上叠加峰峰值 $1.0\text{ mA}_{\text{pp}}$（即 $\pm 0.5\text{ mA}$ 正弦交流）的数字调制波：逻辑 `'1'`（Mark）对应 $1200\text{ Hz}$，逻辑 `'0'`（Space）对应 $2200\text{ Hz}$。
- **模拟控制零干扰**：由于连续相位正弦波在一个周期内的积分为零，后端截止频率 $< 25\text{ Hz}$ 的模拟控制回路低通滤波器会把 $1200/2200\text{ Hz}$ 纹波彻底滤平，完全不影响原有 $4\text{–}20\text{ mA}$ 平均值；同时数字通道可双向读写序列号、量程组态及最多 4 个附加过程变量（如质量流量计同时上报质量流量、密度与介质温度）。
- **高频现场踩坑点（HART 交流短路失效）**：$24\text{ V}$ 开关电源输出端并联有几百微法的电解滤波电容，对 $1200\text{ Hz}$ 交流信号而言等效于**近乎 $0\text{ }\Omega$ 的交流短路**！如果现场施工在网关侧用了极小的 $50\text{ }\Omega$ 采样电阻（或没串采样电阻直接把手操器夹在电源和变送器两端），变送器吐出的 $\pm 0.5\text{ mA}$ 交流电流没法在回路上建立起 HART 规范要求的最低接收电压（$\ge 120\text{ mV}_{\text{pp}}$），导致 HART 通信 100% 握手失败。因此 HART 物理层强制要求电源与变送器之间串联总交流负载阻抗满足 **$230\text{ }\Omega \le R_{\text{loop}} \le 1100\text{ }\Omega$**！

---

## 5. 接地失效边界与选型取舍

1. **两端共地引发地环路（Ground Loop）分流误差**：多通道非隔离网关采集多台现场变送器时，必须严格遵守**接收端单点接地、变送器侧信号回路对大地浮空**原则，且电缆金属屏蔽层仅在中控柜侧单端接机壳保护地（现场侧剪齐绝缘包裹悬空）。一旦变送器负端在现场意外搭铁接地，两地之间的工频 $50\text{ Hz}$ 地电位差就会通过信号负线与采样电阻形成旁路环流，导致读数出现几十赫兹周期性大幅跳动——多路跨车间强干扰场景必须在通道间加装隔离运放、数字隔离器 + 独立隔离 DC-DC，或输入侧有源电流环隔离栅。
2. **带宽物理上限**：受制于长双绞线的几百纳法分布电容、两线制低功耗运放压摆率及 HART 低通滤波要求，$4\text{–}20\text{ mA}$ 环路的有效信号带宽通常仅 **$0\text{–}10\text{ Hz}$（最高不过几百赫兹）**，专用于温度、压力、液位、流量、气体浓度等慢变过程量；若需采集电机轴承 $10\text{ kHz}$ 高频振动原始波形，必须改用 IEPE（恒流源激励 + 交流电压耦合输出）加速度传感器或本地计算特征值后再把包络 RMS 转为 $4\text{–}20\text{ mA}$ 输出（4–20mA 振动变送器）。

---

## 参考文献

1. ISA-50.00.01-1975 (R2012) & IEC 60381-1:1982. *Analogue Signals for Process Control Systems — Part 1: Direct Current Signals*. International Society of Automation / IEC.
2. NAMUR Recommendation NE 43. (2003). *Standardisation of the Signal Level for the Failure Information of Digital Transmitters*. User Association of Automation Technology in Process Industries.
3. FieldComm Group / IEC 61158. *HART Field Communication Protocol Specification* (HCF_SPEC-54, Physical Layer Specification for FSK Bell 202 Current Loop).
4. Texas Instruments. (2015 / 2022). *XTR111 Precision Voltage-to-Current Converter/Transmitter Datasheet* (SBOS375) & *XTR115/XTR116 4-20mA Current-Loop Transmitters Datasheet* (SBOS124).
5. Analog Devices. (2016). *CN-0314 / AD5420 & AD5421 16-Bit Loop-Powered 4 mA to 20 mA DAC Datasheets*.
