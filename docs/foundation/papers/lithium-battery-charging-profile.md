---
schema_version: '1.0'
id: lithium-battery-charging-profile
title: 锂电池CC-CV充电曲线与充电IC设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - battery-management-bms
  - battery-fuel-gauge-coulomb-counter
tags:
  - 锂电池
  - CC-CV
  - 充电IC
  - NTC
  - 电源路径
  - IoT电池
---
# 锂电池CC-CV充电曲线与充电IC设计

给单节钴酸锂/三元锂聚合物电芯（标称 $3.7\text{ V}$，满充截止 $4.20\text{ V}$）充电时，两条电化学红线决定了绝不能采用恒压硬灌或无终止涓流浮充：其一，当电芯极电压超过 $4.25\text{ V}$ 时，正极晶格过度脱锂坍塌并伴随电解液剧烈氧化产气，负极石墨嵌入速率饱和导致金属锂枝晶（Lithium Plating）析出刺穿隔膜引发热失控；其二，当电芯曾因长期存放过放至 $<2.5\text{ V}$ 时，负极铜集流体已开始发生电化学溶解，若直接施加 $1\text{C}$ 大电流快充，溶解的铜离子会在隔膜上还原析出造成内部微短路。

标准**四阶段预处理—恒流—恒压—截止（Trickle/Pre-charge $\to$ CC $\to$ CV $\to$ Termination）**曲线正是为严守这两条边界而生。而在物联网终端硬件设计中，真正决定产品可靠性的往往不是充电曲线本身，而是**动态电源路径管理（DPPM，防止系统负载干扰充电截止判定）**与 **JEITA 负温度系数热敏电阻（NTC）低温防析锂温控窗**。本文推导 CC-CV 转换点的内阻方程与 NTC 分压电阻网络，并逐步手算充电时长、线性充电器结温与无电源路径引发的安全定时器误锁死边界。

---

## 1. 四阶段充电状态机与内阻转换方程

### 1.1 端电压、开路电压与 CC-CV 切换物理过程

充电芯片在引脚上感知到的电芯端电压 $V_{\text{BAT}}(t)$ 并非电芯内部真实的电化学开路电势 $V_{\text{OCV}}(\text{SoC})$，而是叠加了充电电流 $I_{\text{CHG}}(t)$ 在电芯欧姆内阻与极化内阻 $R_{\text{cell}}$ 上的压降：

$$V_{\text{BAT}}(t) = V_{\text{OCV}}\!\left(\text{SoC}(t)\right) + I_{\text{CHG}}(t) \cdot R_{\text{cell}}(T, \text{Age})$$

四阶段充电状态机的精确跃迁门限（以 TI `BQ24075` [1] 与 `BQ25180` [2] 标准 $4.20\text{ V}$ 单节规格为例）如下图所示：

```text
电压 V_BAT (V) / 电流 I_CHG
4.20 V |                           . . . . . . ._______________________ V_REG (4.20V +/- 0.5%)
       |                       . '             |                       |
       |                   . '   [2. CC 恒流]   |   [3. CV 恒压降流]    | [4. 截止 & 复充滞回]
3.00 V |         . - - - ' --------------------+-----------------------+-------- V_LOWV (3.0V)
       |     . ' |                             |                       |
I_CC   |=========|=============================.                       |
       |         |                              \                      |
0.1I_CC|---------+                               \                     |
0.05I  |  [1.预充]|                                ' - - - - - - - - - -+-------- I_TERM (截止点)
  0    +---------+-----------------------------+-----------------------+--------> 时间 t
       0        t_pre                         t_CC                    t_done
```

1. **阶段 1：预充电（Pre-charge，$V_{\text{BAT}} < V_{\text{LOWV}} = 3.0\text{ V}$）**：
    芯片强制将充电电流限制在 **$I_{\text{PRE}} = 0.10 I_{\text{CC}}$**，以温和电流修复深度过放电芯的负极 SEI（固体电解质界面）钝化膜。若在预充安全定时器（典型 $30\text{--}45\text{ min}$）超时后 $V_{\text{BAT}}$ 仍未升破 $3.0\text{ V}$，判定电芯内部已永久短路损坏，立即锁死关断并报故障。
2. **阶段 2：恒流快充（Constant Current, CC，$3.0\text{ V} \le V_{\text{BAT}} < V_{\text{REG}} = 4.20\text{ V}$）**：
    以设定恒流 $I_{\text{CC}}$（小型物联网电芯推荐 $0.2\text{C}\text{--}0.5\text{C}$ 以兼顾循环寿命与外壳温升）快速补电。注意：当端电压 $V_{\text{BAT}}$ 触及 $V_{\text{REG}} = 4.20\text{ V}$ 切入 CV 阶段的瞬间，电芯内部真实开路电势仅为：

    $$V_{\text{OCV}}(t_{\text{CC}}) = V_{\text{REG}} - I_{\text{CC}} R_{\text{cell}}$$

    可见**电芯老化或低温导致内阻 $R_{\text{cell}}$ 越大，触发 CC 转 CV 的时刻就越早**（例如高内阻老化电芯在 $\text{SoC} \approx 60\%$ 时端电压就顶到了 $4.20\text{ V}$），导致后续 CV 拖尾阶段显著拉长！
3. **阶段 3：恒压减流（Constant Voltage, CV，$V_{\text{BAT}} \equiv 4.20\text{ V} \pm 0.5\%$）**：
    环路将端电压精密钳位在 $4.20\text{ V}$（稳压精度必须优于 $\pm 0.5\% = \pm 21\text{ mV}$：偏高 $+50\text{ mV}$ 会使循环寿命腰斩并引发安全风险，偏低 $-50\text{ mV}$ 则损失约 $7\%\text{--}9\%$ 可用容量）。随着浓差极化消退与 $V_{\text{OCV}}$ 渐近逼近 $4.20\text{ V}$，充电电流近似按一阶指数衰减：

    $$I_{\text{CHG}}(t) \approx I_{\text{CC}} \exp\!\left(-\frac{t - t_{\text{CC}}}{\tau_{\text{CV}}}\right)$$

4. **阶段 4：充电截止与复充滞回（Termination & Recharge）**：
    当电流衰减至截止阈值 **$I_{\text{TERM}} = (0.05\text{--}0.10)\,I_{\text{CC}}$** 时，充电器必须**彻底切断充电电流**（锂电严禁像铅酸电池那样长期挂微电流浮充，持续浮充会不断催化电解液分解产气鼓包！）。此后仅当自放电或负载消耗使 $V_{\text{BAT}}$ 回落至复充门限 $V_{\text{RECH}} = V_{\text{REG}} - \Delta V_{\text{rech}}$（典型 $4.05\text{--}4.10\text{ V}$）以下时，才重新唤醒下一轮补电。

---

## 2. 电源路径管理（DPPM）与弱输入抗塌陷（VINDPM）

为什么把一颗廉价单引脚充电 IC（如 `MCP73831` [3]）的输出与无线 MCU 负载一起直接并联在电芯正极上，会在量产现场频繁报充电超时故障？对照下方两种硬件架构一看便知：

```text
(A) 无电源路径直连架构 (如 MCP73831: 充电输出与系统负载共用同一节点 BAT)
USB 5V ---> [ 充电调整管 Q_chg ] ---+---> I_SYS (如蜂窝/Wi-Fi 模组常驻平均电流 35 mA!)
                                   |
                                [ 电芯 BAT ] (I_TERM 设为 15 mA -> 芯片测得总电流 I_SYS + I_BAT >= 35 mA,
                                              永远降不到 15 mA 截止线! 导致电芯被持续 4.2V 浮充直至超时报错!)

(B) 动态电源路径管理 DPPM 架构 (如 TI BQ24075 / BQ25180: 独立拆分 SYS 系统母线与 BAT 电池支路)
USB 5V ---> [ 输入限流管 Q1 ] ---+-----------------------> V_SYS (优先直供系统负载! 哪怕电池过放 2.4V 或拔除也能秒开机)
                                |
                          [ 电池充放管 Q2 (独立检流!) ]
                                |
                             [ 电芯 BAT ] (Q2 仅测量纯流入电芯的净电流 I_BAT, 满电即精准截止 Q2;
                                           若系统瞬时峰值超出 USB 限流, Q2 自动反向导通由电池补足差额!)
```

此外，当充电输入端接的是**小型户外光伏板或细长高阻 USB 线缆**时，一旦充电器按额定 $500\text{ mA}$ 全速抽流，光伏板或长线缆端电压会瞬间跌穿充电 IC 的欠压锁定线（$V_{\text{UVLO}} \approx 3.4\text{ V}$），导致“启动抽流 $\to$ 输入塌陷关机 $\to$ 空载电压弹回重启”的高频**打嗝振荡（Hiccup Oscillation）**。支持 **VINDPM（Input Voltage Dynamic Power Management，输入电压动态调节，如 `BQ25180` / `BQ24074`）** 的芯片会在检测到 $V_{\text{IN}}$ 跌至预设下限（如 $4.50\text{ V}$）时，主动线性下调充电电流，把弱电源稳稳钳在最大可用功率边缘而不塌陷。

---

## 3. 最小可跟手算算例：充电时长/热设计账本与 JEITA NTC 温控网络

### 3.1 算例一：$500\text{ mAh}$ 锂聚合物电芯充电时长与线性充电器结温校核

设采用 TI `BQ24075`（`QFN-16` 封装，正确焊接底部散热焊盘时热阻 $R_{\theta\text{JA}} = 47.2^\circ\text{C/W}$ [1]）由 USB $V_{\text{IN}} = 5.0\text{ V}$ 对一颗 $C_{\text{nom}} = 500\text{ mAh}$、室温内阻 $R_{\text{cell}} = 180\text{ m}\Omega$ 的锂聚合物电芯充电。系统负载稳态电流 $I_{\text{SYS}} = 30\text{ mA}$，设定快充电流 $I_{\text{CC}} = 250\text{ mA}$（$0.5\text{C}$），截止电流 $I_{\text{TERM}} = 25\text{ mA}$（$0.1 I_{\text{CC}}$）：

1. **计算 CC 转 CV 切换点的真实开路电势与充入容量**：

    $$V_{\text{OCV}}(t_{\text{CC}}) = 4.200\text{ V} - 0.250\text{ A} \times 0.180\,\Omega = \mathbf{4.155\text{ V}}$$

    查三元/钴酸锂标准 OCV-SoC 曲线，$4.155\text{ V}$ 约对应 $\text{SoC}_{\text{CC}} \approx 88\%$。若电芯从 $\text{SoC}_0 = 10\%$（$3.35\text{ V}$，无需预充）起充：
    - **CC 阶段耗时**：

        $$T_{\text{CC}} = \frac{(0.88 - 0.10) \times 500\text{ mAh}}{250\text{ mA}} = \frac{390\text{ mAh}}{250\text{ mA}} = \mathbf{1.56\text{ h}}\; (93.6\text{ min})$$

    - **CV 阶段耗时**：剩余 $12\%$ 容量（$60\text{ mAh}$）在电流从 $I_{\text{CC}} = 250\text{ mA}$ 指数衰减至 $I_{\text{TERM}} = 25\text{ mA}$ 期间充入。由 $\int_{0}^{T_{\text{CV}}} I_{\text{CC}} e^{-t/\tau_{\text{CV}}}\mathrm{d}t = \tau_{\text{CV}}(I_{\text{CC}} - I_{\text{TERM}}) = \Delta Q_{\text{CV}}$，解得：

        $$\tau_{\text{CV}} = \frac{60\text{ mAh}}{(250 - 25)\text{ mA}} = 0.2667\text{ h}, \qquad T_{\text{CV}} = \tau_{\text{CV}} \ln\!\left(\frac{I_{\text{CC}}}{I_{\text{TERM}}}\right) = 0.2667 \times \ln(10) = \mathbf{0.614\text{ h}}\; (36.8\text{ min})$$

    - **总满充耗时**：$T_{\text{total}} = 1.56 + 0.614 = \mathbf{2.17\text{ h}}\; (\approx 130\text{ min})$。
2. **校核最恶劣热工况下的硅片结温 $T_J$**：
    线性充电 IC 的最大发热时刻出现在**刚跨过 $3.0\text{ V}$ 预充门限切入全额 $250\text{ mA}$ CC 快充的瞬间**（此时压差最大！），且输入端 Q1 同时承载 $I_{\text{SYS}} = 30\text{ mA}$（设 `V_SYS` 稳在 $4.4\text{ V}$）：

    $$P_{D,\text{max}} = (5.0 - 4.4)\text{ V} \times 0.030\text{ A} + (5.0 - 3.0)\text{ V} \times 0.250\text{ A} = 0.018 + 0.500 = \mathbf{0.518\text{ W}}$$

    在机壳环境温度 $T_A = 45^\circ\text{C}$ 下，芯片结温为：

    $$T_J = 45^\circ\text{C} + 0.518\text{ W} \times 47.2^\circ\text{C/W} = \mathbf{69.4^\circ\text{C}} \ll 125^\circ\text{C}$$

    热裕量充裕；但若快充电流贪大提高到 $1.2\text{ A}$（$P_D = 2.42\text{ W}$，$\Delta T_J = 114^\circ\text{C}$，$T_J \to 159^\circ\text{C}$），线性充电器就会撞上 $125^\circ\text{C}$ 热折返环路（Thermal Regulation）被迫降流，此时必须改用开关型充电芯片（如 TI `BQ25620`）。

### 3.2 算例二：JEITA 低温防析锂 NTC 热敏电阻偏置网络精确求解

**锂离子电芯严禁在电芯温度 $< 0^\circ\text{C}$ 下以常规电流充电** [5]！低温下石墨负极锂离子固相扩散系数暴跌一个数量级以上，来不及嵌入石墨层间的锂离子会直接在负极表面还原为针状金属锂枝晶，造成不可逆容量跳水乃至穿刺起火。日本电子信息技术产业协会 **JEITA 温控规范** [4] 定义了五段温度安全策略：
- **$T < 0^\circ\text{C}$（Cold）**：严禁充电，彻底挂起；
- **$0^\circ\text{C} \le T < 10^\circ\text{C}$（Cool）**：充电电流减半（$\le 0.5 I_{\text{CC}}$）防析锂；
- **$10^\circ\text{C} \le T < 45^\circ\text{C}$（Normal）**：全额 $I_{\text{CC}}$ 与 $4.20\text{ V}$ 正常充电；
- **$45^\circ\text{C} \le T < 60^\circ\text{C}$（Warm）**：满充截止电压下调至 **$4.05\text{--}4.10\text{ V}$** 防高温正极电解液氧化；
- **$T \ge 60^\circ\text{C}$（Hot）**：严禁充电，立即停充。

以带比例电压型 `TS` 引脚的充电 IC 为例：芯片内部提供基准源 $V_{\text{BIAS}}$，要求通过外部分压电阻 $R_{T1}$（上拉）与 $R_{T2}$（与 NTC 并联修正斜率）配置，使得在 $T_{\text{cold}} = 0^\circ\text{C}$ 时分压比恰好命中低温关断门限 $\alpha_{\text{cold}} = \frac{V_{\text{TS,cold}}}{V_{\text{BIAS}}} = 0.735$，在 $T_{\text{hot}} = 45^\circ\text{C}$（或 $60^\circ\text{C}$）时命中高温门限 $\alpha_{\text{hot}} = \frac{V_{\text{TS,hot}}}{V_{\text{BIAS}}} = 0.340$：

```text
V_BIAS ----[ R_T1 ]----+--------------+-----> TS 引脚 (测量比例 V_TS / V_BIAS)
                       |              |
                    [ R_T2 ]    [ R_NTC(T) ] (必须紧贴电芯铝塑膜表面固定!)
                       |              |
GND    ----------------+--------------+
```

选用工业标准 `103AT` NTC 热敏电阻（$25^\circ\text{C}$ 标称阻值 $R_{25} = 10.0\text{ k}\Omega$，$B_{25/85} = 3435\text{ K}$）：
1. **由 $\beta$ 方程计算 $0^\circ\text{C}$（$273.15\text{ K}$）与 $45^\circ\text{C}$（$318.15\text{ K}$）下的 NTC 真实阻值**：

    $$R_{\text{NTC}}(0^\circ\text{C}) = 10.0\text{ k}\Omega \times \exp\!\left[3435 \times \left(\frac{1}{273.15} - \frac{1}{298.15}\right)\right] = 10.0 \times e^{1.0539} = \mathbf{28.69\text{ k}\Omega}$$

    （注：`103AT` 厂家分度表实测值为 $27.28\text{ k}\Omega$，工程计算优先取厂家分度表实测值 $R_C = 27.28\text{ k}\Omega$；同理查表/公式在 $45^\circ\text{C}$ 下 $R_H = 10.0 \times e^{-0.7244} = \mathbf{4.85\text{ k}\Omega}$，在 $60^\circ\text{C}$ 下 $R_{60} = \mathbf{3.02\text{ k}\Omega}$）。
2. **联立线性方程组反解精确匹配电阻 $R_{T1}$ 与 $R_{T2}$**（以 $0^\circ\text{C}$ 停充 $R_C = 27.28\text{ k}\Omega \leftrightarrow \alpha_C = 0.735$、$60^\circ\text{C}$ 停充 $R_{60} = 3.02\text{ k}\Omega \leftrightarrow \alpha_H = 0.340$ 为例）：
    记并联等效电阻 $R_{p}(T) = \frac{R_{T2} R_{\text{NTC}}(T)}{R_{T2} + R_{\text{NTC}}(T)}$，分压比 $\alpha = \frac{R_p}{R_{T1} + R_p} \implies R_p = \frac{\alpha}{1 - \alpha} R_{T1}$。令 $k_C = \frac{0.735}{0.265} = 2.7736$，$k_H = \frac{0.340}{0.660} = 0.5152$，由 $\frac{1}{R_{T2}} + \frac{1}{R_C} = \frac{1}{k_C R_{T1}}$ 与 $\frac{1}{R_{T2}} + \frac{1}{R_{60}} = \frac{1}{k_H R_{T1}}$ 两式相减消去 $R_{T2}$：

    $$R_{T1} = \frac{\frac{1}{k_H} - \frac{1}{k_C}}{\frac{1}{R_{60}} - \frac{1}{R_C}} = \frac{1.9410 - 0.3605}{\frac{1}{3.02} - \frac{1}{27.28}}\text{ k}\Omega = \frac{1.5805}{0.3311 - 0.0367}\text{ k}\Omega = \mathbf{5.37\text{ k}\Omega}$$

    代回求得：

    $$\frac{1}{R_{T2}} = \frac{1}{2.7736 \times 5.37} - \frac{1}{27.28} = 0.0671 - 0.0367 = 0.0304\text{ k}\Omega^{-1} \implies R_{T2} = \mathbf{32.9\text{ k}\Omega}$$

    选用 E96 系列 $1\%$ 精密电阻 **$R_{T1} = 5.36\text{ k}\Omega$、$R_{T2} = 33.2\text{ k}\Omega$** 即可将高低端保护温控点误差锁死在 $\pm 0.5^\circ\text{C}$ 以内！

### 3.3 I2C 智能充电芯片（`BQ25180` 类）仓储运输模式（Ship Mode）与 JEITA 配置代码

对于出厂后需在仓库静置半年以上的可穿戴或传感器成品，必须通过 I2C 激活充电 IC 的 **Ship Mode（仓储断电模式）**，彻底关断电池到 `SYS` 轨的内部场效应管 Q2，将整机电池漏电流压至 **$< 15\text{ nA}$**（直到用户首次插上 USB 充电器自动唤醒）：

```c
#include <stdint.h>
#include <stdbool.h>

/* 硬件 I2C 读写桩函数 */
bool i2c_write_reg(uint8_t dev_addr, uint8_t reg, uint8_t val);
bool i2c_read_reg(uint8_t dev_addr, uint8_t reg, uint8_t *val);

#define BQ25180_ADDR          0x6AU
#define REG_VBAT_CTRL         0x03U  /* 满充电压 V_REG 配置: 3.5V + code * 10mV */
#define REG_ICHG_CTRL         0x04U  /* 快充电流配置 */
#define REG_TMR_ILIM          0x07U  /* 安全定时器与输入限流 */
#define REG_SHIP_RST          0x09U  /* Ship Mode 仓储断电控制 */
#define REG_TS_CONTROL        0x0AU  /* JEITA 温控降压/降流策略使能 */

/* 初始化 250 mA / 4.20V CC-CV 充电 + JEITA 硬件温控保护 */
bool charger_init_jeita_profile(bool is_lifepo4_cell) {
    /* 严防化学体系配错! LiFePO4 满充必须设为 3.60V (code=10), 三元/钴酸锂设为 4.20V (code=70) */
    uint8_t vreg_code = is_lifepo4_cell ? 10U : 70U;
    if (!i2c_write_reg(BQ25180_ADDR, REG_VBAT_CTRL, vreg_code)) {
        return false;
    }

    /* 开启硬件 JEITA: 0~10 degC 自动 0.5x 降流, 45~60 degC 自动下调 V_REG 至 4.05V */
    if (!i2c_write_reg(BQ25180_ADDR, REG_TS_CONTROL, 0x1DU)) {
        return false;
    }

    /* 使能 6 小时快充硬件看门狗安全定时器, 防止老化微短路电芯无限充电 */
    return i2c_write_reg(BQ25180_ADDR, REG_TMR_ILIM, 0x2AU);
}

/* 产线测试完毕装箱前调用: 切断 BAT->SYS 路径进入 <15 nA 仓储模式 */
bool charger_enter_ship_mode(void) {
    return i2c_write_reg(BQ25180_ADDR, REG_SHIP_RST, 0x20U);
}
```

---

## 4. 真实失效边界与工程代价

1. **NTC 焊在主控板上测“板温”而非贴电芯测“芯温”的致命错觉**：
    很多小型 PCB 为了省去带 3 线插头的电池线束，直接把 `0402` NTC 贴片电阻焊在充电芯片旁边！这会引发双向致命误判：在冬季户外 $-10^\circ\text{C}$ 环境下刚插上 USB 充电时，充电 IC 自身发热 $0.5\text{ W}$ 在 $10$ 秒内就把旁边的板载 NTC 烤暖到 $+15^\circ\text{C}$，充电器误以为温度正常而向实际上仍处于 **$-8^\circ\text{C}$ 冰冻状态的电芯全流快充**，直接诱发负极析锂内短路！NTC 探头必须紧贴电芯袋表面并用导热胶固定，实在用板载 NTC 时必须与发热 IC 之间开隔热槽且留足低温余量。
2. **磷酸铁锂（$\text{LiFePO}_4$，$3.60\text{ V}$）误用 $4.20\text{ V}$ 充电芯片当场报废**：
    户外严寒/高温太阳能传感器常改用更耐寒安全的 $\text{LiFePO}_4$ 电芯（标称平台 $3.20\text{ V}$，**满充截止上限 $3.60\text{--}3.65\text{ V}$**）。若维修或改版时沿用了固定 $4.20\text{ V}$ 输出的硬连线充电 IC（如 `MCP73831-4.2` 或 `TP4056`），首次充电就会将 $\text{LiFePO}_4$ 严重过充 $600\text{ mV}$，电解液在数十分钟内剧烈分解气胀冲破防爆阀。
3. **仅靠充电 IC 充当唯一防线、省略电芯独立保护板（PCM）**：
    充电 IC 与电芯保护板（如 `DW01A` + 双共漏 MOSFET，设定硬件过压硬切断 $4.28\text{ V}$、过放硬切断 $2.50\text{ V}$、短路微秒切断）在安全架构上属于**两道必须相互独立的冗余屏障**（符合 IEC 62133-2 单一故障安全准则）。一旦充电 IC 因静电击穿发生调整管漏源短路，$5.0\text{ V}$ USB 电压会直接硬灌入电芯；没有独立 PCM 兜底的软包锂电芯将直接燃烧。
4. **超小微安级物联网电芯（$< 50\text{ mAh}$ 纽扣/针型锂电）的最小截止电流盲区**：
    若电芯容量仅 $25\text{ mAh}$，按 $0.5\text{C}$ 充电时 $I_{\text{CC}} = 12.5\text{ mA}$，要求的 $0.1\text{C}$ 截止电流低至 **$I_{\text{TERM}} = 1.25\text{ mA}$**。而许多面向手机设计的 $1\text{--}2\text{ A}$ 充电芯片最小电流检测分辨率只到 $15\text{--}30\text{ mA}$，根本无法可靠检测 $1.25\text{ mA}$ 截止点。低于 $100\text{ mAh}$ 的微小型电芯必须选用专为可穿戴设计的毫安级高精度线性充电器（如 `BQ25180`，支持低至 $0.5\text{ mA}$ 的截止电流精度）。

---

## 5. 参考文献

1. Texas Instruments, *BQ2407x Standalone 1-Cell 1.5-A Linear Battery Charger with PowerPath Datasheet (SLUS851N)*, 2022.
2. Texas Instruments, *BQ25180 I2C Controlled, 1-Cell, 1-A Linear Battery Charger with Power Path and Ship Mode Datasheet (SLUSDV9B)*, 2023.
3. Microchip Technology, *MCP73831/2 Miniature Single-Cell, Fully Integrated Li-Ion, Li-Polymer Charge Management Controllers Datasheet (DS20001984H)*, 2020.
4. Japan Electronics and Information Technology Industries Association (JEITA) and Battery Association of Japan, *A Guide to the Safe Use of Secondary Lithium Ion Batteries in Notebook-type Personal Computers*, 2007.
5. T. Waldmann, M. Wilka, M. Kasper, M. Fleischhammer, and M. Wohlfahrt-Mehrens, "Temperature Dependent Ageing Mechanisms in Lithium-Ion Batteries — A Post-Mortem Study," *Journal of Power Sources*, vol. 262, pp. 129–135, 2014.
6. International Electrotechnical Commission (IEC), *IEC 62133-2: Secondary Cells and Batteries Containing Alkaline or Other Non-Acid Electrolytes — Safety Requirements for Portable Sealed Secondary Lithium Systems*, 2017.
