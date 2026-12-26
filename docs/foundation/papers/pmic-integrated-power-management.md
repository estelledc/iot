---
schema_version: '1.0'
id: pmic-integrated-power-management
title: 集成PMIC电源管理芯片选型与设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - buck-converter-design-iot
  - battery-management-bms
  - power-sequencing-multi-rail
tags:
  - PMIC
  - 电源管理
  - Buck
  - LDO
  - 电池充电
  - 电量计
  - I2C
---
# 集成PMIC电源管理芯片选型与设计

在一块手腕穿戴式医疗贴片、TWS 充电盒或紧凑型多传感器 IoT 节点上，电源树往往同时需要：$1.2\text{ V}$ 核心数字轨、$1.8\text{ V}$ 传感器 I/O 轨、$3.0\text{ V}$ 洁净模拟/射频 LDO 轨、单节锂电池线性/开关充电管理、带防电池深度过放运输模式（Ship Mode）的电源路径管理（Power Path）、以及电量监测与硬件看门狗按键复位。如果用分立芯片（$2$ 颗 Buck + $2$ 颗 LDO + $1$ 颗充电 IC + $1$ 颗电量计 + $1$ 颗复位监控芯片）逐颗拼接，不仅要吃掉超过 **$350\sim 500\text{ mm}^2$ 的宝贵 PCB 面积**、焊接超过 $40$ 颗外围元件，而且各路静态电流 $I_q$ 简单叠加就能突破 $30\sim 80\,\mu\text{A}$，上电时序还得靠一堆 RC 延时电路凑合。

**集成电源管理芯片（Power Management IC, PMIC）**（如 Nordic nPM1300[1]、ADI MAX77654[2]、TI TPS65217 / BQ25185[3]）将上述全部电源轨、充电器、上电时序状态机与 I²C 动态调压（DVS）融进一颗 **$2.5\times 2.5\text{ mm}\sim 4\times 4\text{ mm}$** 的单芯片中，甚至通过**单电感多输出（SIMO）**架构只用一颗外部电感就能同时输出 3 路独立稳压开关电源[2]。

---

## 1. PMIC 核心内部架构与“电源路径（Power Path）”机制

```text
   USB 5V ──► [电源路径管理 Power Path / 输入限流 + 充电器] ──► V_SYS 系统总线
                             ▲  │                                   │
                             │  ▼ (剩余电流给电池 CC-CV 充电)        ├──► Buck 1 (1.8V 数字/MCU, η≈92%)
                       [单节锂电池 V_BAT]                            ├──► Buck 2 (1.2V 核心/NPU, I2C DVS)
                       (Ship Mode 机械隔离: < 100 nA!)              ├──► LDO / Load Switch (3.0V 洁净模拟/RF)
                                                                    └──► ADC 电量/NTC 监控 + 硬复位看门狗 (I2C)
```

### 1.1 为什么带电池的 IoT 设备必须重视 PMIC 的三大原生特性？

1. **动态电源路径管理（DPPM / Power Path）**：没有电源路径的普通充电芯片把电池和系统负载直接并在一起——当电池彻底放空到 $2.6\text{ V}$ 保护板锁死时，即便插上 USB 充电线，也必须等电池慢慢预充半小时升到 $3.2\text{ V}$ 以上设备才能开机；而带 Power Path 的 PMIC 在插入 USB 的第一个毫秒直接把 $5\text{ V}$ 降压成 $3.8\text{ V}$ `V_SYS` 瞬间点亮整机（**Dead-Battery Instant-On**），并把系统用剩的电流安全充入电池，彻底消除“边充边用导致充电截止检测失灵（无限浮充鼓包）”的隐患[1][3]。
2. **运输模式（Ship Mode）纳安级库存保电**：智能穿戴设备从工厂出货、海运、仓库积压到用户拆箱，往往在货架上躺 **$6\sim 18$ 个月**！即便整机深度休眠压到 $15\,\mu\text{A}$，一块 $100\text{ mAh}$ 小电池 $9$ 个月就会彻底过放饿死！现代 IoT PMIC 内置 `Ship Mode`（如 Nordic nPM1300 运输态电流仅 **$370\text{ nA}$**、MAX77654 低至 **$300\text{ nA}$**[1][2]），产线测试完毕发一条 I²C 指令彻底物理断开电池与 `V_SYS` 的 MOS 开关，直到用户首次插上充电器或长按实体键 $2\text{ s}$ 才唤醒上电！
3. **单电感多输出（SIMO）革命（如 ADI MAX77654[2]）**：传统 3 路 Buck 需要 3 颗体积庞大的绕线功率电感；SIMO PMIC 在芯片内部用高速多路开关矩阵分时复用**唯一一颗 $2.2\,\mu\text{H}$ 小电感**，轮流向 3 路输出电容泵送能量脉冲，把 3 路开关电源的 PCB 占板面积硬生生砍掉 $60\%$（代价是峰值单路输出电流与轻载纹波略受限于分时复用，适合总功率 $< 1\sim 1.5\text{ W}$ 的超小型穿戴/耳塞）。

### 1.2 三款主流低功耗 IoT PMIC 规格速查对比

| 芯片型号 | 集成电源轨 | 充电与特殊机制 | 静态电流 $I_q$ / 运输模式电流 | 封装与目标场景 |
|---|---|---|---|---|
| **Nordic nPM1300**[1] | 2× 200 mA 高效 Buck + 2× 100 mA LDO/负载开关 | $800\text{ mA}$ 线性充电 + Power Path + 燃料计库仑算法 + 硬件看门狗 | Buck 空载 **$0.8\,\mu\text{A}$**；Ship Mode **$370\text{ nA}$** | $3.1\times 2.4\text{ mm}$ WLCSP / $5\times 5$ QFN；与 nRF52/53/54 BLE/Matter 节点无缝配套 |
| **ADI MAX77654**[2] | **3 路 SIMO 单电感升降压 Buck-Boost** + 2× 100 mA LDO | $475\text{ mA}$ 智能充电 + Power Path + I²C 全可编程时序 | 3 路 SIMO 全开待机仅 **$6\,\mu\text{A}$**；Ship Mode **$300\text{ nA}$** | $2.79\times 2.33\text{ mm}$ WLP；极致紧凑 TWS 耳机、智能戒指与微型医疗贴片 |
| **TI BQ25185 + 多路 PMIC (TPS6521x)**[3] | 1× Power-Path 充电管理（或 3 Buck + 4 LDO 面向 MPU） | $1\text{ A}$ 线性充电 + 热调节 + 动态输入限流 | 电池独立待机 **$0.5\,\mu\text{A}$**；Ship Mode **$15\text{ nA}$** | 电池传感节点 / Linux MPU（AM335x/i.MX）多轨严格时序供电 |

---

## 2. 最小可跟算例：分立电源树 vs 集成 PMIC 的占板面积、热损耗与休眠续航对比

设计一块由 $200\text{ mAh}$ / $3.7\text{ V}$ 锂聚合物电池供电的 BLE 运动手环（$1.8\text{ V}$ 主控+传感器轨，$3.0\text{ V}$ 光学 PPG 轨，要求 $98\%$ 时间深度休眠，休眠负载电流合计 $8.0\,\mu\text{A}$）：

1. **方案 A（分立器件拼凑）**：
    - 独立锂电充电芯片（待机漏电 $3.0\,\mu\text{A}$）+ 独立 $1.8\text{ V}$ 通用 Buck（$I_q = 15.0\,\mu\text{A}$）+ 独立 $3.0\text{ V}$ 通用 LDO（$I_q = 20.0\,\mu\text{A}$）+ 独立外部硬件看门狗复位 IC（$4.0\,\mu\text{A}$）；
    - **纯电源树寄生静态电流合计**：$3 + 15 + 20 + 4 = \mathbf{42.0\,\mu\text{A}}$（竟然是主控真实负载 $8.0\,\mu\text{A}$ 的 **$5.25$ 倍**！），总休眠电流 $50.0\,\mu\text{A}$，纯待机续航仅 $\frac{200\text{ mAh}}{0.050\text{ mA}} = 4000\text{ h} \approx \mathbf{5.5\text{ 个月}}$；整套电源 BOM 占板约 **$280\text{ mm}^2$**。
2. **方案 B（单颗 Nordic nPM1300[1] 集成 PMIC）**：
    - 休眠期通过 I²C 关断 $3.0\text{ V}$ LDO（漏电 $<0.1\,\mu\text{A}$），仅保留 $1.8\text{ V}$ Buck 维持主控（Buck 自身 $I_q = 0.8\,\mu\text{A}$ + 芯片基础监控 $0.5\,\mu\text{A}$）；
    - **电源树自身静态损耗仅 $1.3\,\mu\text{A}$**，折算到 $3.7\text{ V}$ 电池侧的总休眠电流仅为：

        $$I_{\text{bat, sleep}} \approx 1.3\,\mu\text{A} + \frac{1.8\text{ V} \times 8.0\,\mu\text{A}}{3.7\text{ V} \times 0.85} = 1.3 + 4.58 = \mathbf{5.88\,\mu\text{A}}$$

    - 相比分立方案休眠电流暴降 **$8.5$ 倍**，且整套电源区连同电感电容仅占板 **$65\text{ mm}^2$**（缩小 $77\%$），在产线开启 `Ship Mode`（$0.37\,\mu\text{A}$）后货架存放 $2$ 年耗电还不到总容量的 $3.3\%$！

---

## 3. 失效边界与工程代价

1. **单芯片热密度集中导致线充过温降流（Thermal Regulation）**：高度集成的 $3\times 3\text{ mm}$ WLCSP/QFN PMIC 往往把线性充电器和多路 Buck/LDO 挤在同一块微小的硅片上。当用 $5\text{ V}$ USB 以 $500\text{ mA}$ 给 $3.3\text{ V}$ 亏电电池做线性充电时，单充电级发热量就达 $P = (5.0 - 3.3)\times 0.5 = \mathbf{0.85\text{ W}}$，在 $\theta_{JA} = 65^\circ\text{C/W}$ 的微小板上直接拉起 $+55^\circ\text{C}$ 温升触发芯片热折返（自动把充电电流腰斩导致充电慢一倍）！大电流（$>500\text{ mA}$）快充必须选用内部集成**开关降压型充电器（Switching Charger）**的 PMIC，并在芯片底部散热焊盘打满阵列接地过孔直通内层大铜皮。
2. **OTP 默认出厂配置“先有鸡还是先有蛋”陷阱**：PMIC 的输出电压和上电时序通常由出厂一次性熔丝（OTP）决定默认初始值，之后再由主 MCU 通过 I²C 微调。**千万不要买错默认 OTP 尾缀型号**——如果选了一颗默认 `BUCK1` 关断或输出 $3.3\text{ V}$ 的 PMIC 去给 $1.8\text{ V}$ 耐压的 MCU 供电，上电瞬间要么 MCU 没电根本没法发 I²C 去开电源（死锁），要么 $3.3\text{ V}$ 直接烧穿 $1.8\text{ V}$ MCU 核心！
3. **单点供应与交期绑定风险**：分立 Buck/LDO 满大街都有 Pin-to-Pin 国产与国际替代料；而高度集成 PMIC 几乎全是单一原厂独家封装与私有寄存器表（无直接替代料）。量产前必须核实原厂 10 年供货承诺（Longevity Program）并锁定稳定货源。

## 参考文献

[1] Nordic Semiconductor, *nPM1300: Ultra-Efficient Power Management IC (PMIC) Product Specification*, v1.1, 2023.
[2] Analog Devices / Maxim Integrated, *MAX77654: Ultra-Low Power PMIC Featuring Single-Inductor, 3-Output Buck-Boost, 2-LDOs, Power-Path Charger Datasheet*, Rev. 3, 2021.
[3] Texas Instruments, *BQ25185: 1-A Linear Battery Charger with Power Path Management and Ship Mode Datasheet (SLUSFB0)*, 2023.
