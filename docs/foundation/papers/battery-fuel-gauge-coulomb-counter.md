---
schema_version: '1.0'
id: battery-fuel-gauge-coulomb-counter
title: 电池电量计库仑计法与电压法对比
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 15
prerequisites:
  - battery-management-bms
  - battery-life-estimation-model
tags:
  - SOC
  - 库仑计
  - 电压法
  - Fuel Gauge
  - 电池
  - 卡尔曼滤波
  - IoT功耗
---
# 电池电量计库仑计法与电压法对比

## 1. 工程痛点：为什么便携 IoT 终端显示还有 35% 电量，一开蜂窝发射或进冷库就瞬间断电关机，插上充电器又秒跳回 60%？

精确估计剩余荷电状态（**State of Charge, $\text{SoC} \in [0\%, 100\%]$**）是决定可穿戴设备、无线巡检仪和太阳能储能节点用户体验与安全关机保存数据的核心。然而工程中最常见的两种朴素测电做法都会在现场狠狠翻车：
1. **纯开路电压查表法（OCV-Only）在负载瞬变与平坦放电平台彻底失灵**：当蜂窝模组突发抽取 $1.5\text{ A}$ 脉冲时，锂电池内阻（$R_{\text{int}} \approx 80\text{–}250\text{ m}\Omega$）产生高达 $0.15\text{–}0.35\text{ V}$ 的瞬时欧姆压降 $I \cdot R_{\text{int}}$，导致电压法误报电量暴跌 $30\%$；更致命的是对于 **磷酸铁锂（$\text{LiFePO}_4$）** 或 **锂亚硫酰氯（$\text{Li-SOCl}_2$）** 电池，在 $20\% \sim 85\%$ 电量区间内开路电压几乎是一条水平直线（压差不足 $30\text{ mV}$），哪怕 $10\text{ mV}$ 的 ADC 温漂就能把 $\text{SoC}$ 算错 $25\%$！
2. **纯库仑计数积分法（Coulomb Counting）的零偏积分无限发散**：在电池负极串入毫欧采样电阻对电流积分看似完美，但一方面**根本不知道初始上电时电池里原本有多少电**，另一方面哪怕采样 ADC 仅有 $50\ \mu\text{A}$ 的极微弱失调电流误差，连续积分 30 天就会白白攒出 $36\text{ mAh}$ 累积漂移，且完全感知不到电池老化循环后满充容量 $Q_{\max}$ 缩水 $20\%$ 以及自放电损失！

现代高精度电量计（Fuel Gauge，如 TI **Impedance Track** `BQ27441`/`BQ27Z561`、ADI **ModelGauge m5** `MAX17260`）的本质，正是将 **开路电压电化学模型 + 库仑计数积分 + 在线内阻与容量衰减学习（EKF / 阻抗跟踪）** 深度融合。

---

## 2. 电压法、库仑计数法与混合融合架构对比

```text
                       [电流采样 R_sense (5~20 mΩ) ──► 16-bit Σ-Δ ADC]
                                              │ i(t)
                                              ▼
                                     [库仑计数积分器] ──► 高频动态短时精度极高 (抗脉冲压降!)
                                      SoC_cc(t) = SoC0 - (1/Q_max) ∫ η·i(t) dt
                                              │
                                              ▼  (EKF 卡尔曼融合 / 静置期 OCV 锚定 + 在线 R_int/Q_max 学习)
                                       [最终精确 SoC & 剩余运行时间 TTE]
                                              ▲
                                              │
  [端电压 V_term + 电池温度 T] ──► [IR 压降补偿 V_ocv = V_term + I·R_int(T,SoC)] ──► OCV-SoC 查表 (消除长期漂移!)
```

| 技术路线 | 核心测量输入 | 典型误差（三元锂 NMC） | 对 $\text{LiFePO}_4$ 平坦平台适用性 | 典型硬件代表与 BOM 成本 |
|----------|--------------|------------------------|-------------------------------------|-------------------------|
| **纯端电压查表法（ADC 分压）** | 仅 $V_{\text{term}}$ | $\pm 10\% \sim \pm 25\%$ | **完全不可用**（误差 $>40\%$） | MCU 内置 ADC + 2 颗电阻（约 `0.02 USD`） |
| **模型补偿电压法（无检流电阻）** | $V_{\text{term}} + T$ + 动态负载瞬态滤波 | $\pm 3\% \sim \pm 5\%$ | 较差（不推荐用于 $\text{LiFePO}_4$） | ADI `MAX17048`（ModelGauge，极小封装，约 `0.60 USD`） |
| **纯库仑计积分法** | $R_{\text{sense}}$ 电流积分 | 短时 $<1\%$，**长期随天漂移发散** | 短时可用，需定期满充强制复位 $100\%$ | ADI `LTC2941` / MCU 外接 INA + 软件积分 |
| **混合融合法（Impedance Track / EKF）** | $V_{\text{term}} + I(t) + T$ + 在线内阻/老化追踪 | **全生命周期全温区 $\pm 1\% \sim \pm 2\%$** | **极佳**（TI `BQ34Z100-G1` / ADI `MAX17260` 均原生支持） | TI `BQ27441`/`BQ27Z561`、ADI `MAX17260`（约 `0.90–2.50 USD`） |

---

## 3. 核心数学方程与两套不跳步误差手算算例

### 3.1 算例一：纯库仑计 ADC 失调电压引起的 30 天累积 $\text{SoC}$ 漂移定量核算

库仑计数法的离散递推公式（采样周期 $\Delta t$，电池当前真实可用容量 $Q_{\max}$，充放电库仑效率 $\eta \approx 0.995$）为：

$$\text{SoC}[k] = \text{SoC}[k - 1] - \frac{\eta \cdot I_{\text{meas}}[k] \cdot \Delta t}{3600 \cdot Q_{\max}\ (\text{Ah})}$$

**误差算例**：某低功耗穿戴节点配 $Q_{\max} = 400\text{ mAh}$ 锂聚合物电池，采用 $R_{\text{sense}} = 10\text{ m}\Omega$ 采样电阻。如果工程师用一颗普通片内/外置运放（输入失调电压 $V_{\text{OS}} = 50\ \mu\text{V}$）自行搭建库仑计，等效在休眠期持续存在的虚拟偏置电流误差为：

$$I_{\text{err}} = \frac{V_{\text{OS}}}{R_{\text{sense}}} = \frac{50 \times 10^{-6}\text{ V}}{0.010\ \Omega} = \mathbf{5.0\text{ mA}}$$

连续工作 $30\text{ 天}$（$720\text{ 小时}$）后，仅仅这个看似微不足道的 $50\ \mu\text{V}$ 失调就会累积出：

$$\Delta Q_{\text{drift}} = 5.0\text{ mA} \times 720\text{ h} = \mathbf{3{,}600\text{ mAh}} = \mathbf{900\%\text{ 电池容量误差!}}$$

**为什么专用电量计 IC（如 `MAX17260`、`BQ27441`）不会发散？**
1. 芯片内部集成**斩波零漂 16-bit $\Sigma\text{-}\Delta$ 电流积分器**，输入失调电压压低至 **$< 1\ \mu\text{V}$**（等效电流偏置 $< 100\ \mu\text{A}$），并具备休眠死区归零门限；
2. 每当设备进入低负载静置状态超过 $30\text{ 分钟}$（极化电压弛豫归零），电量计自动测量高精度开路电压 $V_{\text{OCV}}$ 并与库仑计积分值执行加权卡尔曼修正，把长期漂移永远锁死在 $\pm 1\%$ 以内！

### 3.2 算例二：一阶 Thevenin 等效电路低温内阻激增导致的“35% 电量提前欠压关机”手算

一节 $1000\text{ mAh}$ 锂离子电池在 $25\,^\circ\text{C}$ 常温下内阻 $R_0(25\,^\circ\text{C}) = 75\text{ m}\Omega$，但在户外 **$-10\,^\circ\text{C}$** 低温下电解液黏度剧增，内阻飙升至 $R_0(-10\,^\circ\text{C}) = 420\text{ m}\Omega$！当电池真实剩余荷电 $\text{SoC} = 35\%$（对应 $V_{\text{OCV}} = 3.74\text{ V}$）时，NB-IoT / 4G 模组发起 $I_{\text{tx}} = 1.6\text{ A}$ 发射脉冲，电池端电压瞬间跌落至：

$$V_{\text{term}} = V_{\text{OCV}} - I_{\text{tx}} \cdot R_0(-10\,^\circ\text{C}) = 3.74\text{ V} - 1.6\text{ A} \times 0.420\ \Omega = 3.74 - 0.672 = \mathbf{3.068\text{ V}}$$

若系统保护截止电压为 $V_{\text{cutoff}} = 3.10\text{ V}$，系统将在显示 **$35\%$ 电量时直接硬掉电关机**！而支持**阻抗跟踪（Impedance Track）**的高级电量计会实时测算当前温度下的真实内阻 $R_0(T)$，将“在当前典型负载 $I_{\text{load}}$ 下到达 $V_{\text{cutoff}}$ 前真正还能放出来的有效容量”定义为 $0\%$ 终点，从而在低温下提前把可用电量平滑折算并准确预警关机。

---

## 4. 生产级 C 实现：一阶互补/简化 EKF 混合 $\text{SoC}$ 估计算法与 I2C 读取封装

在无法增加独立电量计芯片、仅有电池电压 ADC 与电流采样通道的 MCU 节点上，可按如下双权重自适应融合模型将库仑计数与静置 OCV 结合：

```c
#include <stdint.h>
#include <stdbool.h>
#include <math.h>

typedef struct {
    float soc;          /* 当前估计荷电状态 0.0f .. 1.0f */
    float q_max_as;     /* 当前电池满充总电荷量 (安培·秒 = mAh * 3.6f) */
    float r_int_ohm;    /* 当前温度下的动态电池等效内阻 (Ohm) */
    uint32_t relax_sec; /* 连续低电流静置时长计数 (用于判定极化电压是否弛豫完毕) */
} hybrid_soc_t;

extern float ocv_lut_to_soc(float v_ocv_volts); /* 离线实测电池放电 OCV-SoC 分段查找表 */

/* 每 1 秒周期调用：i_discharge_a > 0 表示放电电流，< 0 表示充电电流 */
float hybrid_soc_update_1hz(hybrid_soc_t *st, float v_term_v, float i_discharge_a) {
    /* 1. 预测步：库仑计数积分（放电效率 1.0，充电效率 0.99） */
    float eta = (i_discharge_a >= 0.0f) ? 1.0f : 0.99f;
    float soc_pred = st->soc - (eta * i_discharge_a * 1.0f) / st->q_max_as;

    /* 2. 观测步：IR 欧姆压降补偿估算近似 OCV，并根据负载平稳度动态调整卡尔曼融合增益 K */
    float v_ocv_est = v_term_v + i_discharge_a * st->r_int_ohm;
    float soc_ocv   = ocv_lut_to_soc(v_ocv_est);

    float k_gain;
    if (fabsf(i_discharge_a) < 0.02f) {
        st->relax_sec++;
        /* 静置超过 15 分钟且处于非平坦斜率区：极化电压已消失，给予 OCV 较高纠偏权重消除积分漂移 */
        k_gain = (st->relax_sec > 900U) ? 0.08f : 0.01f;
    } else {
        st->relax_sec = 0U;
        /* 动态大脉冲负载期：几乎完全信任库仑计数，仅留 0.1% 极微弱平滑牵引，彻底消除电量跳变！ */
        k_gain = 0.001f;
    }

    st->soc = soc_pred + k_gain * (soc_ocv - soc_pred);
    if (st->soc > 1.0f) st->soc = 1.0f;
    if (st->soc < 0.0f) st->soc = 0.0f;
    return st->soc;
}
```

---

## 5. 真实失效边界与硬件 PCB 布局红线

1. **毫欧采样电阻 $R_{\text{sense}}$ 必须采用四线开尔文走线（Kelvin Sensing）**：
   $10\text{ m}\Omega$ 采样电阻上走过 $1\text{ A}$ 电流时压降仅 $10\text{ mV}$；而一段 $5\text{ mm}$ 长、$1\text{ mm}$ 宽的 $1\text{ oz}$ 铜箔电阻就高达 $2.5\text{ m}\Omega$！如果电量计的 `SRP/SRN` 差分采样线不是直接从电阻两个**焊盘内侧正中心**单独引出并紧密双线并行布线，而是随便挂在大电流地铜皮上，铜箔压降会直接引入 **$25\%$ 的电流计量增益误差**！
2. **锂亚硫酰氯（$\text{Li-SOCl}_2$）一次性电池绝对不能用电压法**：
   智能水表/燃气表常用的 $3.6\text{ V}$ `ER14505` 锂亚电池从 $95\%$ 电量一直放到 $5\%$ 电量期间电压稳如泰山停在 $3.60\text{ V}$，临死前几天才断崖跌落。这类电池必须用专用微功耗库仑计（如 TI `BQ35100` EOS 寿命终结监测模式，休眠电流仅 $50\text{ nA}$）结合固件对每次射频/采样事件按标定库仑数累加核算。

---

## 参考文献

[1] Texas Instruments, *Theory and Implementation of Impedance Track Battery Fuel-Gauging Algorithm*, Application Report SLUA450A, 2016.  
[2] Analog Devices / Maxim Integrated, *MAX17260 Ultra-Low Power ModelGauge m5 EZ Fuel Gauge Datasheet*, Rev. 5, 2022.  
[3] G. L. Plett, *Battery Management Systems, Volume I: Battery Modeling & Volume II: Equivalent-Circuit Methods*, Artech House, 2015 (Extended Kalman Filter SoC Estimation).  
[4] Texas Instruments, *BQ35100 Primary (Non-Rechargeable) Lithium Battery Gauge and End-Of-Service Monitor Datasheet*, Document SLUSCM6C, 2020.
