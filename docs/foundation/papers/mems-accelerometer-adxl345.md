---
schema_version: '1.0'
id: mems-accelerometer-adxl345
title: MEMS加速度计ADXL345原理与运动检测
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 15
prerequisites:
  - mems-fabrication-process-survey
tags:
  - ADXL345
  - MEMS
  - 加速度计
  - 运动检测
  - SPI
  - I2C
  - 倾斜检测
---
# MEMS加速度计ADXL345原理与运动检测

在一枚纽扣电池供电三年的冷链资产追踪标签、智能安全帽或可穿戴手环里，如果让主控 MCU 以 $100\text{ Hz}$ 醒着轮询三轴加速度计去判断“包裹有没有被摔落”“设备有没有被人敲击唤醒”，MCU 光是频繁唤醒搬数据就会在几周内把电池抽干。

Analog Devices 经典的 **ADXL345** 三轴数字 MEMS 加速度计确立了现代低功耗惯性传感器的标准架构：一方面利用硅微机械**差分梳齿电容电桥**在 $\pm 2\text{ g}$ 到 $\pm 16\text{ g}$ 全量程保持恒定 $3.9\text{ mg/LSB}$（最高 13-bit）的线性分辨率；另一方面在传感器硅片内部硬化了**活动/静止（Activity/Inactivity）、自由落体（Free-Fall）、单击/双击（Single/Double Tap）状态机与 32 级深度硬件 FIFO**，让主控 MCU 在 99.9% 的时间里彻底断钟深睡，只在物理事件真正发生时由一根 `INT1` 引脚精准拍醒[1]。

---

## 1. 硅微机械物理机制：弹簧—质量块方程与差分电容线性化

### 1.1 比力（Specific Force）与二阶微机械传递函数

MEMS 加速度计在多晶硅表面微加工出一块由折叠硅悬臂梁（总等效刚度为 $k$）悬挂的可动质量块（Proof Mass，质量为 $m$，微克量级），腔体内残留气体提供挤压膜阻尼系数 $b$[1][4]。当外壳受到沿敏感轴方向的外部运动加速度 $a_{\text{ext}}$ 与地球引力场投影 $g_{\text{proj}}$ 时，质量块相对于外壳基底的微位移 $x$ 满足二阶强迫振动微分方程：

$$m\ddot{x} + b\dot{x} + k x = -m (a_{\text{ext}} - g_{\text{proj}})$$

其机械谐振角频率为 $\omega_0 = \sqrt{k / m}$（表面微机械结构谐振频率 $f_0 = \frac{\omega_0}{2\pi}$ 通常在数 $\text{kHz}$ 至十余 $\text{kHz}$）。在远低于机械谐振频率的测量通带（$\omega \ll \omega_0$）内，惯性项与阻尼项可忽略，微位移严格正比于**比力（运动加速度与反向重力场矢量的叠加）**：

$$x \approx -\frac{m}{k}(a_{\text{ext}} - g_{\text{proj}}) = -\frac{a_{\text{total}}}{\omega_0^2}$$

*(这解释了两个核心直觉：① 水平静置在桌面上时，$a_{\text{ext}} = 0$，但桌面对外壳向上的支撑力平衡了向下重力，质量块下垂，Z 轴输出恒为 **$+1.0\text{ g}$**；② **自由落体跌落空中时**，外壳与内部质量块以完全相同的重力加速度 $g$ 同步下坠，$a_{\text{ext}} = g_{\text{proj}}$，悬臂梁恢复自然零形变，**X、Y、Z 三轴读数同时归零（$0\text{ g}$）**！)*

### 1.2 为什么必须做成左右对称的“差分梳齿电容”

```text
  固定电极 C1 (+)    可动质量块梳齿 (受向左加速度, 向右惯性偏移 +x)    固定电极 C2 (-)
       │                 │                                               │
       │<-- 间隙 d0+x -->│<----------------- 间隙 d0-x ----------------->│
```

设静止零位时可动梳齿距左右两侧固定极板间距均为 $d_0$（微米级），重叠极板总有效面积为 $A$。发生微位移 $x$（$\lvert x \rvert \ll d_0$）时，单侧平板电容 $C_2(x) = \frac{\varepsilon A}{d_0 - x}$ 是位移 $x$ 的高度非线性反比例函数！但如果将左右两侧极板接成**半桥差分电容比率读出**（由片上高频反相方波激励 + 电荷积分同步解调器直接测量 $\frac{C_2 - C_1}{C_2 + C_1}$）：

$$\frac{C_2 - C_1}{C_2 + C_1} = \frac{\frac{\varepsilon A}{d_0 - x} - \frac{\varepsilon A}{d_0 + x}}{\frac{\varepsilon A}{d_0 - x} + \frac{\varepsilon A}{d_0 + x}} = \frac{(d_0 + x) - (d_0 - x)}{(d_0 + x) + (d_0 - x)} = \mathbf{\frac{x}{d_0}}$$

**分母中的非线性项 $(d_0^2 - x^2)$ 与介电常数温漂 $\varepsilon(T)$ 被 $100\%$ 精确约掉**，输出比值与位移 $x$（即加速度 $a$）在整个行程内呈严格的纯一阶线性关系[4]！

---

## 2. ADXL345 核心规格核查、双接口陷阱与自由落体参数手算

### 2.1 真实手册电气规格（纠正功耗与分辨率常见误读）

查阅 Analog Devices **ADXL345 Datasheet Rev. G** Table 1 & Table 7（$V_S = 2.5\text{ V}$）[1]：
- **全分辨率（`FULL_RES = 1`）与固定 10-bit 模式的区别**：默认 `FULL_RES = 0` 时所有量程固定为 10-bit（在 $\pm 16\text{ g}$ 下步进粗达 $31.2\text{ mg/LSB}$）；将寄存器 `DATA_FORMAT (0x31)` 的 `Bit 3 (FULL_RES)` 置 `1` 后，比例因子全量程锁定为 **$\frac{1}{256}\text{ g/LSB} \approx 3.9\text{ mg/LSB}$**（$\pm 2\text{ g}$ 为 10-bit，$\pm 4\text{ g}$ 为 11-bit，$\pm 8\text{ g}$ 为 12-bit，$\pm 16\text{ g}$ 自动扩展至 **13-bit**）。
- **真实工作电流账本**：在 $100\text{ Hz}$ 输出数据率（ODR，`BW_RATE = 0x0A`）正常低噪模式下，实测供电电流为 **$140\text{ }\mu\text{A}$**（开启 `LOW_POWER` 位牺牲噪声可降至 $90\text{ }\mu\text{A}$；降至 $12.5\text{ Hz}$ 低功耗模式为 **$40\text{ }\mu\text{A}$**；$0.1\text{ Hz}$ 唤醒监听低至 **$23\text{ }\mu\text{A}$**；待机态 `Measure=0` 为 **$0.1\text{ }\mu\text{A}$**）[1]。
- **I2C / SPI 硬件引脚生死约束**：走 **I2C 模式**时，**`CS` 引脚必须直接硬连到 $V_{DD\text{ I/O}}$**（悬空会导致芯片随机切入 SPI 死机），且 `ALT ADDRESS`（`SDO` 脚）接 `GND` 时 7 位从机地址为 **`0x53`**，接 $V_{DD\text{ I/O}}$ 时为 **`0x1D`**；走 **SPI 模式**时，**必须配置 MCU 为 SPI Mode 3（`CPOL = 1, CPHA = 1`，空闲时钟高电平、第二个边沿采样）**，误配成默认 Mode 0 会导致读写最高位随机翻转[1]！

### 2.2 不跳步算例：自由落体保护（Free-Fall）阈值与跌落高度/响应裕量手算

场景：为一台工业手持扫码终端设计“桌面 $H = 1.0\text{ m}$ 意外滑落空中触发保护（紧急收起机械镜头/刷写断电日志）”中断，配置 ADXL345 的 `THRESH_FF (0x28)` 与 `TIME_FF (0x29)`[1][2]：

1. **物理跌落总飞行时间计算**：
    从 $H = 1.0\text{ m}$ 高度自由坠落至水泥地面，由 $H = \frac{1}{2} g t_{\text{total}}^2$（取 $g = 9.81\text{ m/s}^2$）：

    $$t_{\text{total}} = \sqrt{\frac{2 H}{g}} = \sqrt{\frac{2 \times 1.0}{9.81}} \approx \mathbf{0.4515\text{ s}} = \mathbf{451.5\text{ ms}}$$

2. **设定失重加速度门限 `THRESH_FF`（比例因子 $62.5\text{ mg/LSB}$ 无符号）**：
    理想平动自由落体三轴均为 $0\text{ g}$，但手持设备滑落时往往伴随空中翻滚旋转，离心加速度 $a_c = \omega^2 r$（设芯片偏离质心 $r = 4\text{ cm}$，翻滚角速度 $2\text{ 圈/秒} = 4\pi\text{ rad/s}$）会在局部轴上产生残余加速度：

    $$a_c = (4\pi)^2 \times 0.04\text{ m} \approx 6.32\text{ m/s}^2 \approx 0.64\text{ g}\text{（极端快旋）};\quad \text{常规滑落翻滚约 } 0.2\text{–}0.35\text{ g}$$

    加之芯片零偏公差（$\pm 40\text{–}150\text{ mg}$），手册推荐门限区间为 $300\text{–}600\text{ mg}$。选 **`THRESH_FF = 0x07`**（$7 \times 62.5\text{ mg} = \mathbf{437.5\text{ mg}}$）：只有当 $|a_x|, |a_y|, |a_z|$ **三轴绝对值同时小于 $0.438\text{ g}$** 时（逻辑 AND）才开始计时。
3. **设定持续失重时间 `TIME_FF`（比例因子 $5\text{ ms/LSB}$）与最小防误触高度核验**：
    人手正常快速向下挥动或拍桌子时可能短暂过零 $20\text{–}50\text{ ms}$。若设 **`TIME_FF = 0x16`**（$22 \times 5\text{ ms} = \mathbf{110\text{ ms}}$）：
    - 触发中断时设备已下落的距离（即最小触发跌落高度门槛）：

        $$h_{\text{trig}} = \frac{1}{2} g t_{\text{FF}}^2 = 0.5 \times 9.81 \times (0.110)^2 \approx \mathbf{0.0593\text{ m}} = \mathbf{5.9\text{ cm}}$$

        任何小于 $5.9\text{ cm}$ 的桌面颠簸颠跳绝不误触发！
    - 距离撞击地面还留给 MCU 执行紧急写 Flash 保护的剩余抢救时间：

        $$\Delta t_{\text{rescue}} = t_{\text{total}} - t_{\text{FF}} = 451.5\text{ ms} - 110.0\text{ ms} = \mathbf{341.5\text{ ms}} \quad (\text{足够擦写数十页 Flash 并切断高压执行器！})$$

---

## 3. 硬件联动自动休眠、32 级 FIFO 驱动与双轴倾角解算代码

### 3.1 完整寄存器配置与三轴读取 + 全姿态倾角 C 实现

利用 `ACT_INACT_CTL (0x27)` 的 **AC 交流耦合活动检测**（自动以进入静止瞬间的当前姿态重力分量为基准作差，无论设备斜放还是倒扣都能精准检测微小移动！）配合 `POWER_CTL (0x2D)` 的 **`LINK` + `AUTO_SLEEP`** 位，无需 MCU 介入即可由硬件自动在“静止 $12.5\text{ Hz}$ 省电监听 $\leftrightarrow$ 拿起瞬间切回 $100\text{ Hz}$ 采样并拉高 `INT1` 唤醒 MCU”之间切换[1][3]：

```c
#include <stdint.h>
#include <math.h>

#define ADXL345_I2C_ADDR7       0x53U   /* ALT_ADDRESS (Pin 12) 接 GND */
#define REG_DEVID               0x00U   /* 固定为 0xE5 */
#define REG_THRESH_ACT          0x24U   /* 62.5 mg/LSB */
#define REG_THRESH_INACT        0x25U   /* 62.5 mg/LSB */
#define REG_TIME_INACT          0x26U   /* 1 s/LSB */
#define REG_ACT_INACT_CTL       0x27U
#define REG_THRESH_FF           0x28U   /* 62.5 mg/LSB */
#define REG_TIME_FF             0x29U   /* 5 ms/LSB */
#define REG_BW_RATE             0x2CU
#define REG_POWER_CTL           0x2DU
#define REG_INT_ENABLE          0x2EU
#define REG_INT_MAP             0x2FU
#define REG_INT_SOURCE          0x30U   /* 读此寄存器自动清零锁存中断标志! */
#define REG_DATA_FORMAT         0x31U
#define REG_DATAX0              0x32U
#define REG_FIFO_CTL            0x38U

extern int i2c_reg_write(uint8_t addr7, uint8_t reg, uint8_t val);
extern int i2c_reg_read_multi(uint8_t addr7, uint8_t reg, uint8_t *buf, uint16_t len);

int adxl345_init_motion_wakeup(void) {
    uint8_t id = 0;
    if (i2c_reg_read_multi(ADXL345_I2C_ADDR7, REG_DEVID, &id, 1) != 0 || id != 0xE5U) {
        return -1; /* 总线或芯片异常 */
    }
    /* 1. 配置前先置 Standby 态 (Measure=0)，防止半途改阈值误触发中断 */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_POWER_CTL, 0x00U);

    /* 2. 全分辨率模式 (3.9 mg/LSB) + +-16g 量程 (0x08 | 0x03 = 0x0B) */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_DATA_FORMAT, 0x0BU);
    /* 3. 活跃期 ODR = 100 Hz (0x0A)，开启 32 级 Stream FIFO 水位 24 帧批量搬运 */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_BW_RATE, 0x0AU);
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_FIFO_CTL, (0x02U << 6) | 24U);

    /* 4. 活动唤醒 (>250 mg AC 变化) + 静止休眠 (<125 mg AC 波动持续 5 秒) + 自由落体 (437.5mg, 110ms) */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_THRESH_ACT,   4U);    /* 4 * 62.5 = 250 mg */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_THRESH_INACT, 2U);    /* 2 * 62.5 = 125 mg */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_TIME_INACT,   5U);    /* 5 s */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_ACT_INACT_CTL, 0xFFU);/* AC 耦合 + XYZ 全使能 */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_THRESH_FF,    7U);    /* 437.5 mg */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_TIME_FF,      22U);   /* 110 ms */

    /* 5. 将 Activity(Bit4) 与 Free_Fall(Bit2) 映射至 INT1 引脚；注意先配 MAP 再开 ENABLE! */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_INT_MAP,    0x00U);   /* 0 表示路由到 INT1 */
    i2c_reg_write(ADXL345_I2C_ADDR7, REG_INT_ENABLE, (1U << 4) | (1U << 2));

    /* 6. 开启 LINK(Bit5) + AUTO_SLEEP(Bit4) + MEASURE(Bit3)，休眠期自动降频至 8 Hz (Wakeup=01b) */
    return i2c_reg_write(ADXL345_I2C_ADDR7, REG_POWER_CTL, 0x39U);
}

/* 一次性突发连读 6 字节 (0x32..0x37，保证同帧采样锁存一致性！) 并计算静力横滚/俯仰倾角 */
int adxl345_read_g_and_tilt(float g_xyz[3], float *roll_deg, float *pitch_deg) {
    uint8_t raw[6];
    if (i2c_reg_read_multi(ADXL345_I2C_ADDR7, REG_DATAX0, raw, 6) != 0) return -1;

    int16_t xi = (int16_t)(((uint16_t)raw[1] << 8) | raw[0]);
    int16_t yi = (int16_t)(((uint16_t)raw[3] << 8) | raw[2]);
    int16_t zi = (int16_t)(((uint16_t)raw[5] << 8) | raw[4]);

    /* FULL_RES 精确标度：1/256 g/LSB = 0.00390625f */
    const float k_scale = 1.0f / 256.0f;
    g_xyz[0] = (float)xi * k_scale;
    g_xyz[1] = (float)yi * k_scale;
    g_xyz[2] = (float)zi * k_scale;

    /* 双轴反正切倾角 (AN-1057)：仅在合加速度 ||a|| 接近 1g (无剧烈运动线性加速度) 时有效! */
    const float rad2deg = 57.2957795f;
    *roll_deg  = atan2f(g_xyz[1], g_xyz[2]) * rad2deg;
    *pitch_deg = atan2f(-g_xyz[0], sqrtf(g_xyz[1] * g_xyz[1] + g_xyz[2] * g_xyz[2])) * rad2deg;
    return 0;
}
```
*(关键防锁死细节：ADXL345 的活动/落体/敲击中断均为**锁存型高电平**，MCU 被 `INT1` 唤醒后**必须读一次 `INT_SOURCE (0x30)` 寄存器**，芯片才会拉低清除 `INT1` 引脚电平，否则边沿触发的 MCU 外部中断将永远无法响应下一次唤醒！)*[1]

---

## 4. 失效边界与现代替代选型红线

1. **纯加速度计绝不能在运动振动中解算姿态角，也测不了航向角（Yaw）**：
    - 绕铅垂重力轴（Z 轴）水平旋转时，重力在 X/Y/Z 轴上的投影纹丝不动，任何三轴加速度计对水平航向角（Yaw）都**完全致盲**；
    - 车辆加速刹车或无人机机架高频振动时，运动加速度 $a_{\text{ext}}$ 与重力 $g$ 在物理上不可区分，`atan2` 算出的倾角会剧烈摆动几十度，动态姿态必须融合三轴 MEMS 陀螺仪（6 轴 IMU 互补滤波或扩展卡尔曼滤波 EKF）[3]。
2. **噪声密度与工业轴承故障诊断天花板**：ADXL345 宽带噪声密度约为 **$290\text{ }\mu\text{g}/\sqrt{\text{Hz}}$**（$100\text{ Hz}$ ODR 下均方根噪声约 $2.9\text{ mg}_{\text{rms}}$，倾角底噪约 $0.17^\circ$），且回流焊机械应力会引起最高 $\pm 150\text{ mg}$ 的初始 Z 轴零点偏移（上板后必须做六面或单点水平零偏标定写入 `OFSX/Y/Z` 寄存器）[1]。若用于精密桥梁微倾角（$< 0.01^\circ$）或早期轴承微弱剥落高频包络诊断，ADXL345 底噪高出十倍，必须换用超低噪声 **ADI ADXL355（$22.5\text{ }\mu\text{g}/\sqrt{\text{Hz}}$）**。
3. **超低功耗常开与真假芯片防坑**：ADXL345 问世逾十五年，在新型纽扣电池穿戴设计中，其 $40\text{–}140\text{ }\mu\text{A}$ 功耗已被新一代超低功耗加速度计大幅超越（例如 **Bosch BMA400** 正常全性能仅 $14\text{ }\mu\text{A}$、低功耗监听低至 $0.8\text{–}3.5\text{ }\mu\text{A}$；**ST LIS2DW12** $50\text{ Hz}$ 低功耗模式仅 $5\text{ }\mu\text{A}$；或直接选带机器学习核心 MLC 的 6 轴 **LSM6DSV16X**）[5]。此外电商散料市场充斥打磨翻新假 ADXL345（Z 轴灵敏度严重偏离或 FIFO 损坏），量产上电自检应利用 `DATA_FORMAT` 的 **`SELF_TEST` 位（静电吸合自检力验证三轴跨度跳变是否落在手册规定窗口内）** 拦截失效器件[1]。

---

## 参考文献

1. Analog Devices, *ADXL345 3-Axis, $\pm 2\text{ g}/\pm 4\text{ g}/\pm 8\text{ g}/\pm 16\text{ g}$ Digital Accelerometer*, Datasheet Rev. G, 2022.
2. H. Jia, *Free-Fall Detection Using 3-Axis Accelerometers*, Analog Devices Application Note AN-1023, 2009.
3. C. J. Fisher, *Using an Accelerometer for Inclination Sensing*, Analog Devices Application Note AN-1057, 2010.
4. V. Kaajakari, *Practical MEMS: Design of Microsystems, Accelerometers, Gyroscopes, RF MEMS, Optical MEMS, and Microfluidic Systems*, Small Gear Publishing, 2009, ch. 5 & ch. 15.
5. STMicroelectronics, *LIS2DW12 MEMS Digital Output Motion Sensor: Ultra-Low-Power High-Performance Three-Axis "Femto" Accelerometer*, Datasheet DS11811, Rev. 7, 2021.
