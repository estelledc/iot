---
schema_version: '1.0'
id: ultrasonic-distance-measurement
title: 超声波测距原理与IoT应用设计
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites:
  - tof-depth-sensor-vl53l1x
  - timer-counter-pwm-capture
tags:
  - 超声波
  - 测距
  - 液位
  - 回波
  - HC-SR04
  - 传感器
  - IoT
---
# 超声波测距原理与IoT应用设计

在智能市政雨水井液位监控、露天粮仓料位测量、透明玻璃门防撞以及汽车低速倒车雷达中，光学激光/ToF 测距传感器常常因为阳光直射饱和、水雾粉尘散射或直接穿透透明玻璃而失效。**空气耦合超声波测距（Air-Coupled Ultrasonic Ranging，典型中心频率 $40\text{ kHz}$）**利用压电陶瓷换能器发射机械纵波，几乎不受物体表面颜色、环境光照与透明度的影响——空气（声阻抗 $Z_{\text{air}} \approx 415\text{ Pa}\cdot\text{s/m}$）与水、玻璃、塑料（声阻抗 $> 1.5\times 10^6\text{ Pa}\cdot\text{s/m}$）之间悬殊的声阻抗失配使界面声能反射率超过 **$99.9\%$**。

但超声波远非“测出高电平时间除以 58”那么简单：空气声速在冬夏温差下剧烈漂移达 $10\%$；压电换能器发完脉冲后的机械余振（Ring-Down）会在近端制造高达 $20\text{ cm}$ 的致命测距盲区；宽达 $30^\circ$ 的主瓣声锥不仅会在窄井筒内产生侧壁虚假早回波，遇到光滑斜墙时还会发生镜面反射导致彻底漏检。

---

## 1. 空气声学传播物理、温度漂移与波束方向性

### 1.1 飞行时间（ToF）与空气声速热力学方程

超声波测距通过测量声脉冲从发射端出发、经目标界面反射回到接收端的往返时间 $t_{\text{ToF}}$ 计算距离 $d$：

$$
d = \frac{c(T) \cdot t_{\text{ToF}}}{2}
$$

理想气体中绝热纵波声速 $c = \sqrt{\frac{\gamma R_{\text{gas}} T_K}{M}}$（空气比热比 $\gamma \approx 1.40$，绝对温度 $T_K = T_C + 273.15\text{ K}$）。在常见户外环境温度范围（$-30\,^\circ\text{C} \sim +60\,^\circ\text{C}$）内，对平方根做一阶泰勒展开得到极精确的工程声速补偿公式（误差 $< 0.05\%$）：

$$
c(T_C) = 331.3 \sqrt{1 + \frac{T_C}{273.15}} \approx 331.3 + 0.606 \, T_C \quad (\text{单位：m/s})
$$

相对湿度 $0\% \to 100\%$ 对室温声速的额外影响小于 $+0.35\%$（因水蒸气分子量小于氮氧气体），而**温度每变化 $10\,^\circ\text{C}$，声速即漂移 $6.06\text{ m/s}$（相对误差约 $1.77\%$）**。任何工作在户外的超声波液位计如果不配片上温度传感器（如 DS18B20 / NTC / SHT40）做实时声速修正，绝不可能达到厘米级精度。

### 1.2 圆形活塞换能器的声束发散角与盲区物理成因

```text
【单探头收发一体 (如防水型 JSN-SR04T)】             【双探头收发分体 (如 HC-SR04)】
   激励脉冲 (8~16 周期 40kHz)                           发射探头 TX ────► 声锥波束
       │                                                                    │
       ▼                                                接收探头 RX ◄──── 反射回波
  [ 单个密封压电铝壳换能器 ]                                  ▲
       │                                                      │ 仍存在经 PCB 板面传播的
       └─► 激励停止后铝壳因高机械 Q 值持续余振 1.0~1.5ms        │ 机械耦合串扰 (约 120~180us)
           (盲区高达 18 ~ 25 cm!)                             └─► 盲区缩减至 2 ~ 3 cm
```

1. **盲区（Blind Zone / Dead Zone）的本质是压电换能器机械余振**：
    压电陶瓷片与铝合金防水壳体构成一个高机械品质因数（$Q_m \approx 15\sim 40$）的弹簧-质量谐振器。即便驱动电路发完 $8$ 个 $40\text{ kHz}$ 脉冲（耗时 $200\,\mu\text{s}$）后立刻切断激励，铝壳仍会在惯性下继续自由衰减振荡（Ring-Down）长达 **$T_{\text{ring}} = 0.8\sim 1.5\text{ ms}$**，在单探头收发一体电路的接收放大端饱和出几十毫伏的余振拖尾，彻底淹没近距离真实回波：

    $$d_{\text{blind}} = \frac{c \cdot T_{\text{ring}}}{2}$$

    - **防水单探头（如 JSN-SR04T / 倒车雷达探头）**：全铝壳密封导致高 $Q_m$，余振长达 $1.1\sim 1.4\text{ ms}$，硬件盲区高达 **$20\sim 25\text{ cm}$**；
    - **开放式双探头（如 HC-SR04）**：发射与接收物理分离，仅需跳过几百微秒的板面机械直达声耦合，盲区可压低至 **$2\sim 3\text{ cm}$**，但裸露金属防尘网**完全不防水**，结露进水即报废。
    - 工业高端单探头（如 TI `PGA460` / `TUSS4470` 芯片方案）采用**反向相位主动阻尼制动脉冲**与**时间可变增益放大器（TVG / Time-Varying Gain）**——近场压低增益避开余振、远场随时间自动抬高增益补偿声波衰减，可将防水单探头盲区压缩至 $8\sim 12\text{ cm}$。

2. **波束锥角（Beam Angle）由衍射孔径决定**：
    直径为 $D$ 的圆形活塞换能器辐射波长为 $\lambda = c / f$ 的声波时，远场主瓣 $-3\text{ dB}$ 半角 $\theta_{-3\text{dB}}$ 满足第一类贝塞尔函数指向性公式：

    $$
    \sin\theta_{-3\text{dB}} \approx 0.514 \, \frac{\lambda}{D}
    $$

    对于 $40\text{ kHz}$ 常见直径 $D = 16\text{ mm}$ 的探头（室温 $\lambda = \frac{343.4}{40000} = 8.585\text{ mm}$），$\sin\theta_{-3\text{dB}} = 0.514 \times \frac{8.585}{16} = 0.2758 \implies \theta_{-3\text{dB}} \approx \mathbf{16.0^\circ}$（**总全波束锥角约 $32^\circ$**，$-6\text{ dB}$ 有效探测锥角更宽达 **$45^\circ\sim 60^\circ$**！）。在深 $3\text{ m}$ 处，声斑直径已扩张至 $2 \times 3.0 \times \tan 16^\circ \approx \mathbf{1.72\text{ m}}$！

---

## 2. 主流超声波测距模块与芯片方案对比

| 方案类型 | 代表型号 | 防护与探头形态 | 有效量程与近距盲区 | 通信接口与功耗 | 工程适用边界 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **开放分体入门模组** | HC-SR04 / US-100 | 裸露铝网（不防水），双探头 | $2\sim 400\text{ cm}$（盲区 $2\text{ cm}$） | GPIO `TRIG/ECHO`（US-100 带温补串口），工作 $15\text{ mA}$ | 室内干燥原型、桌面避障；**严禁用于室外或潮湿液位** |
| **防水分体密封模组** | 电应普 A02YYUW（双防水头） | IP67 封闭式双探头 | $3\sim 450\text{ cm}$（盲区 **$3\text{ cm}$**） | UART 自动校验帧，$3.3\sim 5\text{ V}$，待机 $< 5\,\mu\text{A}$（受控版） | 智能垃圾桶满溢检测、室内外中短距防溅水避障 |
| **防水单探头模组** | JSN-SR04T / SR04M-2 | IP67 汽车级单铝壳探头 | $22\sim 600\text{ cm}$（盲区 **$20\sim 22\text{ cm}$**） | `TRIG/ECHO` 或 UART | 深水箱/蓄水池顶部安装（顶部必须预留 $> 25\text{ cm}$ 净空余量） |
| **工业超声 AFE 芯片** | TI `PGA460` / `TUSS4470` | 自由选配 $40\sim 300\text{ kHz}$ 工业探头 | $0.1\sim 11\text{ m}$（支持 128 点原始回波包络读取） | UART / SPI + 可编程 TVG 曲线 | 车载 APA 泊车、工业化工储罐、可识别多重液面/泡沫干扰回波 |

---

## 3. 最小手算算例：户外冬夏温度误差、脉冲间隔串扰与井筒侧壁回波校验

### 3.1 算例一：不做温度补偿在冬夏户外储水罐产生的 $28.5\text{ cm}$ 测距漂移

某北方露天消防水箱深 $H = 3.50\text{ m}$，顶部安装防水超声波液位计。固件偷懒把声速写死为 $20\,^\circ\text{C}$ 常量 $c_{20} = 343.4\text{ m/s}$（即直接用 `d_cm = t_us / 58.24`）。某日水箱真实液面距离探头为 **$d_{\text{true}} = 3.000\text{ m}$**：

1. **冬季寒潮（罐内空气温度 $T_1 = -15\,^\circ\text{C}$）**：
    - 真实声速：$c(-15\,^\circ\text{C}) = 331.3 + 0.606 \times (-15) = \mathbf{322.21\text{ m/s}}$；
    - 物理真实回波时间：$t_{\text{ToF},1} = \frac{2 \times 3.000}{322.21} = \mathbf{18,621\,\mu\text{s}}$；
    - 未温补固件算出的假距离：$\hat{d}_1 = \frac{343.4 \times 0.018621}{2} = \mathbf{3.197\text{ m}}$（**偏大 $+19.7\text{ cm}$**，误报液位偏低导致水泵过度抽水溢流！）。
2. **盛夏暴晒（封闭铁皮罐顶空气温度 $T_2 = +50\,^\circ\text{C}$）**：
    - 真实声速：$c(+50\,^\circ\text{C}) = 331.3 + 0.606 \times 50 = \mathbf{361.60\text{ m/s}}$；
    - 物理真实回波时间：$t_{\text{ToF},2} = \frac{2 \times 3.000}{361.60} = \mathbf{16,593\,\mu\text{s}}$；
    - 未温补固件算出的假距离：$\hat{d}_2 = \frac{343.4 \times 0.016593}{2} = \mathbf{2.849\text{ m}}$（**偏小 $-15.1\text{ cm}$**）。

仅冬夏温差就制造出高达 **$34.8\text{ cm}$** 的峰峰值测量漂移！加装一颗 $\pm 0.3\,^\circ\text{C}$ 温度传感器实时修正 $c(T_C)$ 后，温度引入的误差可压缩至 $\frac{0.606 \times 0.3}{343} \times 3.0\text{ m} = \mathbf{1.6\text{ mm}}$。

### 3.2 算例二：窄口径雨水井筒（直径 $0.8\text{ m}$）的侧壁最早干扰距离核算

若把上述 $-3\text{ dB}$ 半角 $\theta = 16.0^\circ$ 的 $40\text{ kHz}$ 探头居中装在一口内径 $D_{\text{well}} = 0.80\text{ m}$（半径 $r = 0.40\text{ m}$）的混凝土检查井顶部：
- 声锥边缘触碰粗糙井壁的临界垂直深度 $h_{\text{hit}}$ 为：

    $$h_{\text{hit}} = \frac{r}{\tan(16.0^\circ)} = \frac{0.40\text{ m}}{0.2867} = \mathbf{1.395\text{ m}}$$

- 如果井壁在 $1.5\text{ m}$ 深度处有一级铁爬梯或进水管凸起，声波会先打在爬梯上返回强回波，导致真实水面低于 $1.5\text{ m}$ 时液位计永久卡死在 $1.5\text{ m}$！
- **物理对策**：根据 $\sin\theta \approx 0.514 \frac{\lambda}{D}$，提高工作频率（例如改用 $75\sim 200\text{ kHz}$ 窄波束工业探头，波长缩短 $2\sim 5$ 倍）或加大发射孔径，可将波束全角收窄至 **$6^\circ\sim 10^\circ$**，或者为探头加装内壁贴吸音棉的声学导波管。

---

## 4. 参考固件实现：硬件定时器输入捕获（非阻塞）+ 中值滤波与温补

在嵌入式产品中，**严禁使用 Arduino 式的阻塞函数 `pulseIn()`**：当目标超出量程无回波时，阻塞等待 $30\sim 200\text{ ms}$ 会直接饿死看门狗并打断 BLE/Wi-Fi 通信协议栈。正确实现方式是利用 MCU 硬件定时器的**双边沿输入捕获（Input Capture, $1\text{ MHz}$ 计数时钟，分辨率 $1\,\mu\text{s}$）**在后台捕获 `ECHO` 上升沿与下降沿时间戳，并对连续 $5$ 次采样做中值滤波剔除多径孤立野值：

```c
#include <stdint.h>
#include <stdbool.h>

typedef struct {
    volatile uint32_t rise_us;
    volatile uint32_t pulse_us;
    volatile bool     capture_done;
    volatile bool     waiting_fall;
} us_ic_capture_t;

static us_ic_capture_t s_ic = {0};

/* 在硬件定时器输入捕获中断 (TIMx_CC_IRQHandler) 中调用, 定时器计数频率 1 MHz (1 tick = 1 us) */
void ultrasonic_ic_isr(uint32_t captured_cnt_us, bool is_rising_edge) {
    if (is_rising_edge) {
        s_ic.rise_us      = captured_cnt_us;
        s_ic.waiting_fall = true;
    } else if (s_ic.waiting_fall) {
        /* 利用无符号 32-bit 减法天然免疫计数器溢出回绕 (假定 ARR = 0xFFFFFFFF) */
        s_ic.pulse_us     = captured_cnt_us - s_ic.rise_us;
        s_ic.waiting_fall = false;
        s_ic.capture_done = true;
    }
}

/* 由飞行时间 (us) 与实时环境温度 (°C) 精确解算毫米距离 (mm) */
bool ultrasonic_tof_to_mm(uint32_t tof_us, float ambient_temp_c,
                          uint16_t blind_min_mm, uint16_t max_range_mm,
                          uint16_t *out_mm) {
    /* 物理合理性预筛选: 避免回波超时死锁 (如 40ms 以上) */
    if (tof_us < 100U || tof_us > 40000U) {
        return false;
    }
    /* c(T) = 331.3 + 0.606 * T_c (m/s) -> 换算为 mm/us 即除以 1000 */
    float speed_mm_per_us = (331.3f + 0.606f * ambient_temp_c) * 0.001f;
    float dist_mm         = 0.5f * speed_mm_per_us * (float)tof_us;

    if (dist_mm < (float)blind_min_mm || dist_mm > (float)max_range_mm) {
        return false;
    }
    *out_mm = (uint16_t)(dist_mm + 0.5f);
    return true;
}

/* 5 点中值滤波: 彻底剔除单次交叉串扰或偶发风噪毛刺 */
uint16_t median5_u16(uint16_t buf[5]) {
    uint16_t a[5];
    for (int i = 0; i < 5; i++) a[i] = buf[i];
    for (int i = 1; i < 5; i++) {
        uint16_t key = a[i];
        int j = i - 1;
        while (j >= 0 && a[j] > key) {
            a[j + 1] = a[j];
            j--;
        }
        a[j + 1] = key;
    }
    return a[2];
}
```

---

## 5. 现场物理失效边界与多传感器抗串扰规则

1. **光滑斜面的镜面反射漏检（Specular Reflection Miss）**：$40\text{ kHz}$ 超声波波长 $\lambda = 8.6\text{ mm}$，远大于玻璃、抛光大理石、钢板或金属车身的表面粗糙度。根据声学镜面反射定律，当声束以超过 **$15^\circ\sim 20^\circ$** 的倾斜角射向一面光滑斜墙时，声能会像台球一样被完全弹向斜前方房间深处，几乎没有回波回到发射探头！传感器要么报“无障碍物”，要么收到经多面墙壁二次弹回的**虚假远距离**。移动机器人避障必须将超声波与激光/ToF 融合，并控制探头法线贴近障碍物主入射面。
2. **吸音多孔介质与水面泡沫衰减**：毛绒织物、厚棉衣、多孔隔音海绵以及污水处理池表面厚达数厘米的肥皂/曝气泡沫，其内部微孔与 $40\text{ kHz}$ 声波发生剧烈黏滞摩擦耗散，回波衰减高达 $20\sim 40\text{ dB}$，导致测距上限缩水 $70\%$ 以上。污水处理厂高泡沫液位场景应放弃超声波，改用 $80\text{ GHz}$ FMCW 调频连续波雷达液位计（毫米波穿透干泡沫直达液面）。
3. **发射间隔过短引起的前后帧回波串扰（Ghost Echo）与多探头轮询**：在空旷混响车间内，一次强声脉冲在墙壁间来回反弹衰减需要 $40\sim 60\text{ ms}$。如果驱动固件以 $50\text{ Hz}$（间隔 $20\text{ ms}$）高频触发单颗探头，上一帧在远处墙壁延迟 $25\text{ ms}$ 才弹回来的残余回波会被误当成当前帧发射后 $5\text{ ms}$（$0.85\text{ m}$）处的近距鬼影障碍物！**工程铁律**：单探头触发周期必须 **$\ge 60\text{ ms}$**；AGV 车身周围布置 $4\sim 8$ 颗超声波探头时，必须按**对角交叉时分轮询（TDMA）**顺序错峰触发，确保空间相邻的两颗探头绝不同时发射。

---

## 参考文献

1. Kuttruff, H., *Ultrasonics: Fundamentals and Applications*, Elsevier Applied Science, 1991 (Chapter 3: Piston Transducer Directivity & Air Absorption).
2. Texas Instruments, *PGA460 Ultrasonic Signal Processor and Transducer Driver Datasheet* (SLASEC8C) & *PGA460 Ultrasonic Module Hardware and Software Optimization* (SLAA732B), 2018.
3. Cramer, O., "The Variation of the Specific Heat Ratio and the Speed of Sound in Air with Temperature, Pressure, Humidity, and $\text{CO}_2$ Concentration," *Journal of the Acoustical Society of America*, vol. 93, no. 5, pp. 2510–2516, 1993.
4. MaxBotix Inc., *Ultrasonic Sensor Beam Patterns, Target Reflectivity, and Multi-Sensor Chaining Application Notes*, Technical Reference, 2021.
5. Borenstein, J., & Koren, Y., "Noise Rejection for Ultrasonic Sensors in Mobile Robot Applications," *Proceedings of IEEE International Conference on Robotics and Automation (ICRA)*, pp. 1727–1732, 1992.
