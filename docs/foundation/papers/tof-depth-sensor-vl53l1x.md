---
schema_version: '1.0'
id: tof-depth-sensor-vl53l1x
title: ToF深度传感器VL53L1X原理与应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lidar-sensor-tof-principles
  - i2c-protocol-deep-dive
tags:
  - ToF
  - VL53L1X
  - 飞行时间
  - 测距
  - ST
  - 深度传感
  - IoT
---
# ToF深度传感器VL53L1X原理与应用

在智能垃圾桶满溢监测、无接触水龙头/电梯按键唤醒、仓储货架余量盘点与小型 AGV 近场防跌落悬崖检测中，传统测距方案各有死穴：红外强度反射式传感器会被深色衣服与白色纸箱高达 $10:1$ 的反射率差异严重误导（把近处的黑衣当成远处的白墙）；$40\text{ kHz}$ 超声波探头不仅体积庞大、存在 $15\sim 25\text{ cm}$ 近距余振盲区，宽达 $30^\circ\sim 60^\circ$ 的声锥在狭窄容器内还会打到侧壁产生虚假早回波。

意法半导体（STMicroelectronics）的 **VL53L1X** 在仅 $4.9 \times 2.5 \times 1.56\text{ mm}$ 的微型光学 LGA 封装内，集成了 $940\text{ nm}$ 垂直腔面发射激光器（VCSEL，符合 IEC 60825-1 Class 1 人眼安全）、$16 \times 16$ 单光子雪崩二极管（SPAD）接收阵列与片上光子飞行时间直方图处理器，实现了不受目标表面颜色反射率欺骗的毫米级绝对距离测量（最远 $4.0\text{ m}$）。但要在带保护盖板的真实外壳和户外阳光下跑稳 VL53L1X，必须吃透单光子统计直方图的泊松散粒噪声信噪比方程、脉冲重复频率混叠边界，以及保护玻璃光学串扰（Cover-Glass Crosstalk）的标定机制。

---

## 1. 直接飞行时间（dToF）与单光子统计直方图如何突破皮秒计时极限？

### 1.1 $6.67\text{ ps}$ 时间分辨率的物理挑战

电磁波在空气中的传播速度约为 $c \approx 2.997\times 10^8\text{ m/s}$。激光脉冲射向距离为 $d$ 的目标并返回传感器，往返总飞行时间 $t_{\text{ToF}}$ 为：

$$
t_{\text{ToF}} = \frac{2 d}{c} \implies d = \frac{c \cdot t_{\text{ToF}}}{2}
$$

这意味着目标距离每改变 **$1\text{ mm}$**，光脉冲的往返飞行时间仅变化 **$6.67\text{ ps}$（$6.67\times 10^{-12}\text{ s}$）**！任何几美元的低功耗 CMOS 芯片都不可能内置一颗 $150\text{ GHz}$ 的数字计数器去直接卡单次脉冲的边沿。

VL53L1X 的核心机制是**时间相关单光子计数（Time-Correlated Single-Photon Counting, TCSPC）直方图累积**：
1. **盖革模式 SPAD 阵列**：每个 SPAD 像素被反向偏置在雪崩击穿电压之上（过偏压状态）。哪怕只有**单个 $940\text{ nm}$ 光子**打入耗尽区激发一对电子-空穴，也会立即触发宏观雪崩电流脉冲，经片上主动/被动淬灭电路（Quenching）在纳秒内复位等待下一个光子。
2. **百万脉冲统计质心估计**：在一次测量时序预算（Timing Budget，可设为 $15\sim 500\text{ ms}$）内，VCSEL 以几十兆赫兹的脉冲重复频率连续发射**数십万至数百万次**亚纳秒激光脉冲，片上时间数字转换器（TDC）将每一次 SPAD 触发事件累加进对应的时间分箱（Time Bin）中，构建出光子到达时间的离散直方图：

```
光子计数值 (Counts)
   ▲                  ╭──╮  ◄─ 目标真实反射高斯回波峰 (质心位置 t_peak -> 精确解算毫米距离!)
   │                 ╱│  │╲
   │  ╭─╮           ╱ │  │ ╲
   │  │ │ ◄─ 盖板内 ╱  │  │  ╲
   ├──┴─┴──────────┴──┴──┴───┴────────────── ◄─ 环境阳光均匀背景泊松均值基底 N_amb
   0  t_glass        t_peak                 时间分箱 t (ns)
```

虽然激光器单脉冲脉宽（FWHM）与 SPAD 抖动合起来有几百皮秒（对应单光子距离标准差 $\sigma_{\text{single}} \approx 40\sim 80\text{ mm}$），但根据中心极限定理，当信号峰累积了 $N_{\text{sig}}$ 个有效回波光子后，对直方图主峰求**质心（Centroid）**可将测距随机抖动压缩 $\sqrt{N_{\text{sig}}}$ 倍——累积 $10,000$ 个光子即可把统计标准差从 $60\text{ mm}$ 压低至 **$0.6\text{ mm}$**！

### 1.2 太阳背景光泊松散粒噪声与三种测距模式的底层折中

为什么 $940\text{ nm}$ 窄带光学滤光片（选在大气水汽强烈吸收太阳辐射的凹陷窗口）在户外盛夏正午直射阳光下，依然会让测距上限从室内的 $4.0\text{ m}$ 缩水到 $0.7\sim 1.4\text{ m}$？

环境阳光光子随机均匀地打在 SPAD 上，在每个直方图时间分箱中形成平均值为 $N_{\text{amb}}$ 的直流背景台基。芯片虽然可以轻松从直方图中减去背景均值 $\bar{N}_{\text{amb}}$，但光子到达服从**泊松分布（Poisson Distribution）**——均值为 $N_{\text{amb}}$ 的随机过程天生伴随着无法消除的**方差等于均值的散粒噪声波动（Shot Noise，$\sigma_{\text{amb}} = \sqrt{N_{\text{amb}}}$）**！信号峰有效光子数 $N_{\text{sig}}$ 对总噪声的信噪比（SNR）与测距随机标准差 $\sigma_d$ 满足：

$$
\text{SNR} = \frac{N_{\text{sig}}}{\sqrt{N_{\text{sig}} + \alpha_{\text{bg}} N_{\text{amb}}}}, \qquad \sigma_d \approx \frac{c \cdot \sigma_t}{2 \cdot \text{SNR}}
$$

同时，连续脉冲列存在**最大无模糊距离（Unambiguous Range）$d_{\text{ambig}} = \frac{c}{2 f_{\text{PRF}}}$**：若上一发激光脉冲从远处墙壁反射回来时下一发激光已经发出，就会发生距离折叠（Wrap-around Aliasing，VL53L1X 通过双交错脉冲频率检测折叠并报状态码 `Status = 7`）。这直接解释了 VL53L1X 三档距离模式（Distance Mode）的硬件参数折中（依据 ST *DS12198*）：

| 测距模式 | 内部脉冲重复频率（PRF）倾向 | 暗室白靶（$88\%$ 反射率）最大量程 | 户外强环境光下（灰靶 $17\%$）最大量程 | 物理本质原因 |
| :--- | :--- | :--- | :--- | :--- |
| **Short（短距模式）** | **最高**（折叠窗口约 $1.3\sim 1.4\text{ m}$） | $136\text{ cm}$ | **$135\text{ cm}$（抗阳光最强！）** | 相同积分时间内发射脉冲次数最多，信号光子 $N_{\text{sig}}$ 堆得最高，压倒阳光散粒噪声 $\sqrt{N_{\text{amb}}}$ |
| **Medium（中距模式）** | 中等 | $290\text{ cm}$ | $76\text{ cm}$ | 平衡脉冲重复频率与无模糊距离 |
| **Long（长距模式）** | **最低**（拉长脉冲间隔防止 $4\text{ m}$ 内回波折叠） | **$360\sim 400\text{ cm}$** | **$73\text{ cm}$（强光下急剧恶化）** | 单位时间内脉冲发数最少，远距低反射目标回波光子 $N_{\text{sig}} \propto \frac{\rho}{d^2}$ 极少，瞬间被 $\sqrt{N_{\text{amb}}}$ 淹没 |

---

## 2. 可编程 $16 \times 16$ SPAD 视场角（ROI）与保护盖板光学串扰

### 2.1 纯电子可编程 ROI 缩窄视场角

VL53L1X 的发射端覆盖整个 **$27^\circ$ 对角视场锥**，但接收透镜将反射光斑成像在一块 **$16 \times 16 = 256$ 个独立可开关的 SPAD 像素矩阵**上。通过软件配置感兴趣区域（Region of Interest, ROI）的中心坐标 `(X, Y)` 与尺寸（最小可缩至 **$4 \times 4$ 个 SPAD**）：
- **缩窄视场避开细管侧壁**：在直径仅 $15\text{ cm}$ 的窄桶液位监测中，$27^\circ$ 全视场在 $0.5\text{ m}$ 深度就会打到桶壁；将接收 ROI 电子裁切为居中的 $4 \times 4$ 阵列，可将有效接收视场角收窄至 **$15^\circ$**，无需改动任何外部光学透镜！
- **无运动部件伪二维扫描**：在门框人数进出统计中，交替将两个 $8 \times 16$ 的子 ROI 偏置在矩阵左侧（外门区）与右侧（内门区），根据两个区域距离突降的先后时间差即可在单颗低成本传感器上精确判别行人“进门”还是“出门”。

### 2.2 外壳保护盖板（Cover Glass）光学串扰的致命拉偏

工业产品绝不可能把脆弱的裸传感器芯片直接暴露在灰尘水汽中，前方必须加装聚碳酸酯（PC）、PMMA 亚克力或钢化玻璃视窗。然而哪怕是高透光玻璃，前后两个空气-玻璃折射率界面也会产生约 **$4\% + 4\% = 8\%$ 的菲涅耳镜面内反射**，外加盖板表面指纹油污的漫散射！

```
  [VCSEL 940nm]      [SPAD 接收阵列]
       │  ╲              ╱  ▲
═══════╪═══╲════════════╱═══╪═══════  ◄─ 若保护玻璃与芯片间气隙 d_gap 过大且无中间遮光橡胶垫圈:
       │    ╲──► 玻璃内反射 ┘   │        近距盖板直接把大量光子弹进 SPAD (距离 ≈ 0 mm)!
───────┼────────────────────┼───────
       │                    │
       ▼ (飞向 1.2m 外深色目标, 仅极少量光子返回)
```

在单峰质心解算器看来，距离 $0\text{ mm}$ 处的盖板串扰光子数 $N_{\text{xtalk}}$ 与距离 $d_{\text{true}}$ 处的真实目标回波光子数 $N_{\text{sig}}$ 若在时间窗内部分混叠（或超出串扰补偿上限），解算距离 $\hat{d}$ 会被按光子权重强行向零点拉近：

$$
\hat{d} \approx \frac{N_{\text{sig}} \cdot d_{\text{true}} + N_{\text{xtalk}} \cdot 0}{N_{\text{sig}} + N_{\text{xtalk}}} = \frac{d_{\text{true}}}{1 + N_{\text{xtalk}} / N_{\text{sig}}}
$$

这会导致极其诡异的现场现象：**对着近处白纸测得很准（$N_{\text{sig}} \gg N_{\text{xtalk}}$），一旦目标退远到 $1.5\text{ m}$ 或是换成黑色箱子（$N_{\text{sig}}$ 按 $1/d^2$ 骤降到与 $N_{\text{xtalk}}$ 同量级），距离读数不是报超时，而是突然倒退报成 $0.4\text{ m}$ 甚至 $0.1\text{ m}$**！
- **结构设计红线**（依据 ST *AN4907*）：保护盖板内表面距离传感器顶面气隙**必须严格压在 $< 0.5\text{ mm}$**；若机械公差必须留 $> 1\text{ mm}$ 气隙，**必须在发射孔与接收孔正中间贴合双孔海绵/硅胶遮光密封垫（Dual-Cavity Optical Gasket）**从物理上彻底隔断盖板内全反射通道，并在产线整机装配后执行一次 `VL53L1X_CalibrateXtalk()` 写入 Flash。

---

## 3. 最小手算算例：户外阳光散粒噪声测距抖动与盖板串扰拉偏核算

### 3.1 算例一：室内暗光 vs 户外直射阳光下的信噪比与毫米抖动对比

设 VL53L1X 内部等效单光子脉宽时间标准差 $\sigma_t = 350\text{ ps}$（对应单光子空间尺度 $\frac{c \cdot \sigma_t}{2} = 52.45\text{ mm}$），配置时序预算 $T_{\text{budget}} = 33\text{ ms}$，对准 $d = 2.00\text{ m}$ 处的灰色纸箱（反射率 $17\%$）：
- 在此距离与反射率下，有效目标信号回波总计数为 $N_{\text{sig}} = 900\text{ counts}$；
- 背景噪声加权因子取 $\alpha_{\text{bg}} = 2.0$（扣除直方图背景均值时的双窗口差分方差系数）。

1. **工况 A（室内普通照明，直方图单峰积分窗内的背景环境光计数 $N_{\text{amb,in}} = 150\text{ counts}$）**：

    $$\text{SNR}_{\text{in}} = \frac{900}{\sqrt{900 + 2.0 \times 150}} = \frac{900}{\sqrt{1200}} = \frac{900}{34.64} = \mathbf{25.98}$$

    $$\sigma_{d,\text{in}} \approx \frac{52.45\text{ mm}}{25.98} = \mathbf{2.02\text{ mm}} \quad (\text{读数稳定在 } 2000 \pm 2\text{ mm})$$

2. **工况 B（户外正午阳光照射目标表面，背景 $940\text{ nm}$ 红外太阳光子涌入，$N_{\text{amb,out}} = 28,000\text{ counts}$）**：

    $$\text{SNR}_{\text{out}} = \frac{900}{\sqrt{900 + 2.0 \times 28,000}} = \frac{900}{\sqrt{56,900}} = \frac{900}{238.54} = \mathbf{3.77}$$

    - 若传感器有效检出阈值要求 $\text{SNR}_{\min} \ge 5.0$，此时 `RangeStatus` 将直接报 **`Status = 1`（Sigma Fail，噪声抖动超差）或 `Status = 2`（Signal Fail，信号太弱）**！
    - **如何用时序预算救回来？** 将单次测量时序预算从 $33\text{ ms}$ 拉长 $4$ 倍至 **$132\text{ ms}$**：信号光子与环境光子同步增长 $4$ 倍（$N_{\text{sig}}' = 3600$，$N_{\text{amb}}' = 112,000$），信噪比按 $\sqrt{4} = 2$ 倍提升至 $\text{SNR}' = \mathbf{7.55} > 5.0$，测距标准差回落至 $\sigma_d' = \frac{52.45}{7.55} = \mathbf{6.95\text{ mm}}$，重新稳定锁定 $2.0\text{ m}$ 目标（代价是单次测距耗电从 $0.66\text{ mAs}$ 增至 $2.64\text{ mAs}$）。

### 3.2 算例二：未做串扰标定且指纹脏污盖板引起的暗色目标近偏误差

设一颗装在透明亚克力窗后且未放双孔遮光垫的传感器，盖板寄生串扰回波速率恒为 $R_{\text{xtalk}} = 0.80\text{ MCPS}$（百万计数每秒，对应 $d \approx 15\text{ mm}$）：
- 当前方 $d_{\text{true}} = 800\text{ mm}$ 处站着穿**白色反光背心**的人员时，目标回波高达 $R_{\text{sig,white}} = 12.0\text{ MCPS}$，未校准时质心被拉偏至：

    $$\hat{d}_{\text{white}} \approx \frac{12.0 \times 800 + 0.8 \times 15}{12.0 + 0.8} = \mathbf{750.9\text{ mm}} \quad (\text{偏近 } 49\text{ mm})$$

- 当同一位置 $800\text{ mm}$ 处换成穿**黑色吸光呢绒大衣**的人员（$940\text{ nm}$ 反射率仅 $6\%$）时，目标回波骤降至 $R_{\text{sig,black}} = 0.90\text{ MCPS}$，与盖板串扰旗鼓相当：

    $$\hat{d}_{\text{black}} \approx \frac{0.90 \times 800 + 0.80 \times 15}{0.90 + 0.80} = \frac{732}{1.70} = \mathbf{430.6\text{ mm}} \quad (\text{暴跌偏近 } 369\text{ mm，误差达 } 46\%!)$$

---

## 4. 寄存器真相与 ST Ultra Lite Driver（ULD）低功耗中断实战

### 4.1 避开“裸写两三个寄存器就能测距”的常见误区

阅读网上一些碎片代码时需特别注意：VL53L1X 内部有一颗需要加载默认固件修补参数与校准表的状态机，**不能仅靠翻转软复位寄存器 `0x0000` 就直接启动测距**！而且它的真实寄存器地址（依据 ST 官方 **UM2510** *VL53L1X Ultra Lite Driver* `VL53L1X_api.c`，整個驱动仅 4 个 C 文件、编译后不足 $3\text{ KB}$ Flash）为：
- `0x010F`（16-bit 大端读取）：芯片身份标识 **`0xEACC`**（其中 `0x010F` `MODEL_ID` = `0xEA`，`0x0110` `MODULE_TYPE` = `0xCC`）；
- `0x002D ~ 0x0087`：上电待 `VL53L1X_BootState()` 就绪后，必须连续写入 91 字节官方初始化配置表；
- `0x0089`：`RESULT__RANGE_STATUS`（必须检查转换后的 `RangeStatus == 0` 才采信距离值！若 `RangeStatus` 为 `1/2/4/7`，此时距离寄存器里装的是无效废数或折叠假值）；
- `0x0096`（16-bit）：`RESULT__FINAL_CROSSTALK_CORRECTED_RANGE_MM_SD0`（经串扰校正后的毫米距离）。

### 4.2 多颗 VL53L1X 共享同一条 I2C 总线的硬件地址重分配与窗口唤醒

VL53L1X 的默认 7-bit I2C 从机地址固定为 `0x29`（无硬件地址选择拨码脚，且地址存于易失性 RAM 中，掉电即恢复 `0x29`）。如果扫地机/AGV 前方需要同时挂载 3 颗 VL53L1X（左、中、右避障），必须为每颗芯片的 **`XSHUT`（硬件关断复位脚，低电平有效）** 分配一根独立的 MCU GPIO，按以下标准流程动态分派新地址并启用自主距离窗口中断（Autonomous Window Threshold，传感器自己按 `InterMeasurementInMs` 周期睡醒测距，只有物体闯入 `[Low, High]` 毫米窗口才拉低 `GPIO1` 唤醒深度睡眠的 MCU）：

```c
#include <stdint.h>
#include <stdbool.h>
#include "VL53L1X_api.h"

#define NUM_TOF_SENSORS  3

/* 注意: ST ULD API 传入的 dev 地址约定为左移 1 位后的 8-bit I2C 地址 (默认 0x52 = 0x29 << 1) */
#define TOF_DEFAULT_ADDR_8B  0x52
static const uint8_t k_assigned_addrs_8b[NUM_TOF_SENSORS] = { 0x54, 0x56, 0x58 };

extern void hw_set_xshut_pin(uint8_t idx, bool high);
extern void hw_delay_ms(uint32_t ms);

/* 上电多传感器动态改址 + 低功耗硬件窗口中断配置 */
int tof_array_init_autonomous(uint16_t alert_dist_mm) {
    /* 第一步: 先把所有传感器的 XSHUT 全部拉低置于硬关断态 (防 I2C 0x52 地址总线冲突!) */
    for (uint8_t i = 0; i < NUM_TOF_SENSORS; i++) {
        hw_set_xshut_pin(i, false);
    }
    hw_delay_ms(5);

    /* 第二步: 逐颗释放 XSHUT, 在默认地址 0x52 上初始化并改写至唯一新地址 */
    for (uint8_t i = 0; i < NUM_TOF_SENSORS; i++) {
        hw_set_xshut_pin(i, true);
        hw_delay_ms(3);

        uint8_t boot_state = 0;
        uint16_t timeout = 100;
        while (boot_state == 0 && timeout-- > 0) {
            VL53L1X_BootState(TOF_DEFAULT_ADDR_8B, &boot_state);
            hw_delay_ms(2);
        }
        if (boot_state == 0) return -1;

        uint16_t sensor_id = 0;
        VL53L1X_GetSensorId(TOF_DEFAULT_ADDR_8B, &sensor_id);
        if (sensor_id != 0xEACC) return -2; /* 校验 0x010F..0x0110 真实硬件签名 */

        if (VL53L1X_SensorInit(TOF_DEFAULT_ADDR_8B) != 0) return -3;
        if (VL53L1X_SetI2CAddress(TOF_DEFAULT_ADDR_8B, k_assigned_addrs_8b[i]) != 0) return -4;

        uint8_t dev = k_assigned_addrs_8b[i];
        /* 短距抗阳光模式 (1=Short, 2=Long), 33ms 积分预算, 每 200ms 自主唤醒测一次 */
        VL53L1X_SetDistanceMode(dev, 1);
        VL53L1X_SetTimingBudgetInMs(dev, 33);
        VL53L1X_SetInterMeasurementInMs(dev, 200); /* 必须 >= TimingBudget + 4ms! */

        /* 缩小接收 ROI 至中心 8x8 SPAD, 压窄视场角减少地面多径反射 */
        VL53L1X_SetROI(dev, 8, 8);

        /* 配置硬件阈值中断: 仅当实测距离 < alert_dist_mm (WindowMode=0: Below) 时才触发 GPIO1 中断唤醒 MCU */
        VL53L1X_SetDistanceThreshold(dev, alert_dist_mm, alert_dist_mm, 0, 1);
        VL53L1X_StartRanging(dev);
    }
    return 0;
}

/* GPIO1 外部中断唤醒 MCU 后读取并校验 RangeStatus */
bool tof_read_valid_mm(uint8_t sensor_idx, uint16_t *out_mm) {
    uint8_t dev = k_assigned_addrs_8b[sensor_idx];
    uint8_t range_status = 255;
    uint16_t dist = 0;

    VL53L1X_GetRangeStatus(dev, &range_status);
    VL53L1X_GetDistance(dev, &dist);
    VL53L1X_ClearInterrupt(dev); /* 必须清中断, 否则下一次采样不会更新寄存器 */

    /* 仅当 RangeStatus == 0 (Valid) 时距离值才有效; Status 1/2/4/7 必须丢弃! */
    if (range_status == 0) {
        *out_mm = dist;
        return true;
    }
    return false;
}
```

---

## 5. 物理失效边界与升级选型路线

1. **镜面水洼与透明玻璃门（Specular Reflection & Glass Pass-Through）**：
    - 商场全透明落地玻璃门：$940\text{ nm}$ 激光会以 $>90\%$ 的透射率直接穿出玻璃门射向门外背景，同时玻璃表面微弱反射构成双峰干扰，导致 AGV 直接一头撞上玻璃门（此类场景必须与 $40\text{ kHz}$ 超声波传感器异构融合——声波在空气/玻璃声阻抗悬殊界面发生 $99.9\%$ 强反射！）。
    - 斜向照射光滑瓷砖或平静水面：激光发生镜面反射飞向天花板，几乎没有漫反射光子回到 SPAD 孔径（报 `Signal Fail`），或者经天花板二次反射回来导致**多径过远假距离（Multipath Over-ranging）**。液位非接触测量若针对纯净透明水且安装倾角非严格垂直，需加装漫反射浮球或改用 $60\sim 80\text{ GHz}$ 毫米波液位雷达。
2. **单直方图混合像素难题与多区 dToF（VL53L5CX / VL53L8CX）升级**：VL53L1X 虽然有 $16 \times 16$ 个 SPAD，但在任意时刻被选通的 ROI 内所有 SPAD 输出是**并入同一个单通道直方图累加器**的。如果视场内一半照在 $0.5\text{ m}$ 处的桌角、另一半照在 $1.2\text{ m}$ 处的墙壁上，单通道质心提取可能会输出介于两者之间根本不存在的 **$0.85\text{ m}$ 幻影距离**！若应用需要同时分辨前景边缘与背景、识别人体姿态或手势轨迹，应直接升级选用内置多通道并行直方图引擎的 **$8 \times 8 = 64$ 独立测距区 dToF 传感器（如 ST VL53L5CX 或低功耗 SPI 接口的 VL53L8CX）**。

---

## 参考文献

1. STMicroelectronics, *VL53L1X: A New Generation, Long Distance Ranging Time-of-Flight Sensor Based on ST's FlightSense Technology Datasheet*, DS12198 Rev 7, 2023.
2. STMicroelectronics, *UM2510: A Guide to Using the VL53L1X Ultra Lite Driver*, User Manual Rev 4, 2021.
3. STMicroelectronics, *AN4907: VL53L0X / VL53L1X Cover Window Guidelines* (Optical Crosstalk Physics, Air Gap Limits, and Dual-Cavity Gasket Design), Application Note Rev 2, 2018.
4. Pellegrini, S., Buller, G. S., Smith, J. M., Wallace, A. M., & Cova, S., "Laser-Based Distance Measurement Using Picosecond Resolution Time-Correlated Single-Photon Counting," *Measurement Science and Technology*, vol. 11, no. 6, pp. 712–716, 2000.
5. IEC 60825-1:2014, *Safety of Laser Products — Part 1: Equipment Classification and Requirements* (Class 1 Eye-Safe Accessible Emission Limits at 940 nm).
