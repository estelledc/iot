---
schema_version: '1.0'
id: encoder-rotary-absolute-incremental
title: 绝对值与增量式旋转编码器在IoT中的对比
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 18
prerequisites:
  - spi-protocol-modes-timing
tags:
  - 旋转编码器
  - 增量式
  - 绝对值
  - 磁电编码器
  - 格雷码
  - 位置反馈
  - SSI
---
# 绝对值与增量式旋转编码器在IoT中的对比

在智能水处理厂的电动蝶阀开度控制、光伏跟踪支架俯仰角伺服、云台电机闭环以及自动导引车（AGV）轮速里程计中，旋转编码器是把机械轴角位移 $\theta$ 与角速度 $\omega$ 转换成数字信号的唯一反馈基准。工程选型时最常犯的致命错误，是在不允许上电找零（Homing）的重载阀门或机械臂关节上误用了增量式编码器——一旦现场经历一次雷击断电重启，控制器彻底丢失当前绝对机械位置，若盲目驱动阀门回零撞上限位，轻则掰断限位销，重则引发管网水锤事故。

增量式（Incremental）与绝对值（Absolute）旋转编码器不仅在“断电是否失忆”上截然不同，其底层的**光电/磁电传感机理、四倍频硬件正交解码、格雷码防竞争冒险、多圈韦根（Wiegand）自发电记圈以及高速 RS-422/SSI/BiSS-C 差分抗扰链路**直接决定了 MCU 的中断负载与机械安装公差上限[1][3][4]。

---

## 1. 增量式与绝对值编码器底层物理与编码架构

### 1.1 增量式正交 `A/B/Z` 四倍频解码与硬件防抖机理

增量式编码器码盘沿圆周均匀刻有 $N_{\text{PPR}}$（Pulses Per Revolution，每转线数）个透光缝隙或交替磁极，由空间错开 $1/4$ 节距（即 **$90^\circ$ 电角度**）的 A、B 两个传感通道拾取，外加每转唯一一个基准零位窄脉冲 `Z`（Index）：

```text
   顺时针旋转 (A 超前 B 90°):              逆时针旋转 (B 超前 A 90°):
        ┌───┐   ┌───┐                           ┌───┐   ┌───┐
   A ───┘   └───┘   └───                   A ───┘   └───┘   └───
          ┌───┐   ┌───┐                       ┌───┐   ┌───┐
   B ─────┘   └───┘   └─                   B ─┘   └───┘   └───
     ▲  ▲ ▲ ▲                              状态跳变反向，硬件计数器自动递减
     1  2 3 4  (单个周期内 4 个跳变沿 => 分辨率提升 4 倍: N_CPR = 4 × N_PPR!)
```

- **四倍频分辨率增益**：同时捕获 A 相与 B 相的上升沿和下降沿，每转有效计数值（Counts Per Revolution, CPR）达到 $N_{\text{CPR}} = 4 N_{\text{PPR}}$，最小可分辨机械角步长为：

    $$\Delta\theta_{\text{inc}} = \frac{360^\circ}{4\,N_{\text{PPR}}}$$

- **正交状态机天然免疫单相机械抖动（Zero Bounce Drift）**：当电机停在某一光栅边缘做微米级高频机械颤振时，只有单个通道（如 A 相）在 `0 ↔ 1` 之间反复翻转，而 B 相保持恒定电平。MCU 内部的硬件正交编码器外设（如 STM32 `TIMx` 的 `TIM_ENCODERMODE_TI12` 模式[3]）依据 $(A, B)$ 两相历史与当前状态查表：A 相上升沿 `+1`、紧接着同位置 A 相下降沿 `-1`，计数值在 `K ↔ K+1` 原地往复而**绝不会单向累积虚假位移**（若误将单路脉冲接普通计数器，停机微振 1 分钟就会累积出几千脉冲的假转速！）。

### 1.2 绝对值编码器：格雷码、片上磁电 CORDIC 与多圈无源韦根记圈

绝对值编码器让圆周上每一个微小的角度扇区都拥有唯一的二进制数字编码，上电第一个微秒即可通过 SPI / SSI / BiSS-C 读出精确绝对角度：

1. **光电码盘为什么要强制用格雷码（Gray Code）而非自然二进制？**
    在自然二进制（Binary）中，角度从扇区 `0111`（$7$）跨入 `1000`（$8$）时，**4 个码道必须在同一纳米级瞬间同时翻转**；受光刻与光电管阈值微米级公差影响，物理上必然先后翻转，中间会短暂扫过 `1111`（$15$），导致控制器瞬间读出跳跃 $180^\circ$ 的恐怖毛刺！**格雷码**通过异或映射 $G = B \oplus (B \gg 1)$ 保证**任意两个相邻角度（包括首尾 $2^M-1 \to 0$）之间有且仅有 $1\text{ bit}$ 发生变化（汉明距离恒为 $1$）**，从物理根源消除了多道并行读取的竞争冒险（MCU 读入后再用 `for (mask = g >> 1; mask; mask >>= 1) g ^= mask;` 还原为二进制）。
2. **轴端非接触磁电绝对值芯片（Hall / AMR / TMR 正余弦解算）**：
    在粉尘、油污与强振动 IoT 场景中，玻璃/金属光栅码盘极易污染碎裂。现代磁电绝对值芯片（如 ams AS5048A 14-bit Hall[1]、MPS MA730 14-bit MagAlpha[2]、Infineon TLE5012B GMR）只需在转轴末端粘一颗直径 $6\text{ mm}$ 的径向充磁双极永磁铁，芯片内部十字正交霍尔/磁阻阵列实时采集旋转磁场的正余弦分量 $V_x = A\cos\theta,\ V_y = A\sin\theta$，经片上数字 **CORDIC（坐标旋转数字计算）** 硬件流水线在亚微秒内输出 $14\text{-bit}$（$16,384$ 步/圈，分辨率 $0.0219^\circ$）绝对角度。
3. **多圈绝对值（Multi-turn）断电怎么记住转了多少圈？**
    电动阀门或卷扬机全行程往往要转 $50\sim 2000$ 圈。一旦整机断电期间工人用摇把手动摇了 15 圈，单圈绝对值编码器只知道当前轴停在 $0\sim 360^\circ$ 内的哪个角，却丢掉了圈数。工业界有三种多圈记忆路线：
    - **机械钟表齿轮组**：多级减速齿轮带动副码盘，纯机械抗干扰，但体积大、有背隙磨损；
    - **后备锂电池常供低功耗磁圈计数器**：断电靠 $3.6\text{ V}$ 电池维持微安级霍尔唤醒记圈，缺点是 $3\sim 5$ 年必须进现场换电池；
    - **韦根效应自发电脉冲记圈（Wiegand Wire Energy Harvesting）**[5]：利用双稳态铁钴钒（FeCoV）扭应力合金丝，无论转轴在断电状态下转得多慢（哪怕接近 $0.001\text{ RPM}$ 蠕动！），当轴端磁场越过矫顽力阈值时，韦根丝磁畴瞬间发生巴克豪森（Barkhausen）雪崩翻转，在线圈中激发出宽度约 $20\,\mu\text{s}$、幅度 $2\sim 4\text{ V}$、能量达 **$100\sim 200\text{ nJ}$** 的恒定电脉冲——**用这股自发电脉冲直接唤醒一颗超低功耗铁电存储器（FRAM）芯片完成 `+1/-1` 圈数烧录**，实现终身免电池、免维护的真多圈绝对位置记忆！

### 1.3 全维度技术与接口选型对比表

| 对比维度 | 增量式（ABZ 正交） | 单圈绝对值（磁电 SPI / 光电 SSI） | 多圈绝对值（韦根/齿轮 SSI / BiSS-C） |
|---|---|---|---|
| **断电位置记忆** | 无（每次上电必须机械找零或仅测相对转速） | 单圈 $0^\circ\sim 360^\circ$ 内绝对保持 | 角度（如 $16\text{-bit}$）+ 圈数（如 $12\sim 16\text{-bit}$，$4096\sim 65536$ 圈）全保持 |
| **抗脉冲丢失累积误差** | 强电磁干扰打丢 1 个脉冲，零位永久偏移直到下次过 `Z` 相校准 | 每帧独立传输完整绝对坐标，上一帧受扰不影响下一帧自愈 | 同左，且 BiSS-C 协议内置 **6-bit/16-bit 硬件 CRC** 校验检错[4] |
| **主流物理接口** | 集电极开路（短距低速）、**RS-422 差分**（`A±, B±, Z±`，工业长线标准） | 板级短距 SPI / I²C / PWM；工业长线 **SSI**（同步串行差分） | **SSI**（单向主时钟同步，$100\text{ kHz}\sim 1.5\text{ MHz}$）、**BiSS-C**（双向高速 $<10\text{ MHz}$）、CANopen / Modbus |
| **典型 IoT 最佳场景** | AGV 车轮闭环测速、风扇/水泵转速监控、带限位开关的低成本步进闭环 | 云台关节、风向标、单圈球阀/蝶阀（行程 $0^\circ\sim 90^\circ$）、BLDC 磁场定向控制（FOC）电角度换相 | 闸门启闭机、多圈截止阀、太阳能跟踪推杆、重载机械臂关节 |

---

## 2. 最小可跟算例：高速脉冲吞吐、$M/T$ 测速量化边界与磁编偏心误差手算

### 2.1 算例一：为什么高速增量编码器绝对不能接 MCU 外部 GPIO 软件中断？

某工业分拣传送带伺服电机最高转速 $n_{\max} = 3000\text{ RPM}$（每秒 $50$ 转），同轴安装一台 $N_{\text{PPR}} = 2500\text{ PPR}$ 光电增量编码器：

1. **四倍频机械角分辨率**：

    $$\Delta\theta = \frac{360^\circ}{4 \times 2500} = \frac{360^\circ}{10,000} = \mathbf{0.036^\circ}\quad(129.6\text{ 角秒})$$

2. **最高转速下的单通道脉冲频率与四倍频总边沿速率**：

    $$f_{\text{A}} = \frac{n_{\max}}{60} \cdot N_{\text{PPR}} = 50\text{ r/s} \times 2500 = \mathbf{125.0\text{ kHz}}, \qquad f_{\text{edge}} = 4 f_{\text{A}} = \mathbf{500,000\text{ edges/s}}$$

    - **错误方案（接普通 GPIO EXTI 外部中断在 C 语言 ISR 里加减计数）**：每秒触发 $50$ 万次中断，相邻两次边沿间隔仅 **$2.0\,\mu\text{s}$**！一颗 $72\text{ MHz}$ Cortex-M3/M4 仅中断压栈/出栈（$12+12$ 周期）加函数分支就要吃掉 $>0.6\,\mu\text{s}$，CPU 负载超过 $35\%$，且只要高优先级无线/DMA 关中断超过 $2\,\mu\text{s}$ 就立刻**丢步失步**！
    - **正确方案（接 MCU 硬件定时器正交编码器模式，如 STM32 `TIM2/TIM3`）**：由纯硬件数字滤波器（可配置 $N=4\sim 8$ 次 `f_DTS` 采样一致性消毛刺）与硬件上下计数器自动跟踪，最高可吞吐 $>10\text{ MHz}$ 边沿，**CPU 中断占用率恒为 $0\%$**[3]！

### 2.2 算例二：伺服 $1\text{ ms}$ 速度环的“低速测频（M 法）量化崩盘”与 $M/T$ 法切换点

控制器的速度 PID 环每 $T_s = 1.0\text{ ms}$（$1\text{ kHz}$）计算一次瞬时转速。若只用简单的“**M 法**”（统计 $1\text{ ms}$ 内走过的编码器边沿数 $\Delta M$）：
- 速度最小量化台阶为 $\Delta n_M = \frac{60}{N_{\text{CPR}} \cdot T_s} = \frac{60}{10,000 \times 0.001\text{ s}} = \mathbf{6.0\text{ RPM}}$！
- 当电机以 $30\text{ RPM}$ 慢速蠕动时，$1\text{ ms}$ 内平均只来 $5$ 个脉冲（在 $4$ 和 $5$ 之间跳变，即反馈转速在 $24\text{ RPM}$ 和 $30\text{ RPM}$ 之间剧烈锯齿抖动，**相对量化噪声高达 $20\%$**，微分项 D 直接把电机震得啸叫！）。
- **工程切换为 $T$ 法 / $M/T$ 同步测周期法**：用片上 $f_{\text{clk}} = 100\text{ MHz}$ 高频基准时钟测量相邻编码器脉冲之间的精确时钟周期数 $m_{\text{clk}}$。在 $30\text{ RPM}$（脉冲率 $f_{\text{edge}} = \frac{30}{60}\times 10,000 = 5000\text{ Hz}$，单脉冲间隔 $0.20\text{ ms}$）下，$100\text{ MHz}$ 时钟计数值 $m_{\text{clk}} = 20,000$，测速相对量化误差瞬间从 $20\%$ 暴降至 **$\frac{1}{20,000} = \mathbf{0.005\%}$（$0.0015\text{ RPM}$）**！

### 2.3 算例三：轴端磁电绝对值编码器（AS5048A）的机械偏心角误差手算

许多硬件创客把一颗 $14\text{-bit}$（理论 LSB $= 0.022^\circ$）的 AS5048A[1] 焊在板子上，就以为自己真的拿到了 $0.022^\circ$ 的绝对角度精度——结果一测误差高达 **$1.5^\circ$**！元凶是**磁铁旋转轴心与芯片霍尔阵列几何中心的径向安装偏心距 $e$**。

对于半径 $R_{\text{mag}} = 3.0\text{ mm}$（直径 $6\text{ mm}$）的标准双极圆柱磁铁，若机械支架加工与贴片累计径向同轴度偏差 $e = 0.15\text{ mm}$（非常普遍的普通机加工公差），由几何偏心引起的全周一次谐波正弦角度非线性误差峰值为：

$$\Delta\theta_{\text{ecc, max}} \approx \arcsin\!\left(\frac{e}{R_{\text{mag}}}\right)\quad\text{或小角度近似}\quad \frac{e}{R_{\text{mag}}}\text{ rad}$$

（注：具体偶极场梯度系数约为 $0.5\sim 1.0 \times \frac{e}{R_{\text{mag}}}$，取一阶几何比 $\frac{0.15}{3.0} = 0.050\text{ rad}$）：

$$\Delta\theta_{\text{ecc}} \approx 0.050 \times \frac{180^\circ}{\pi} = \mathbf{2.86^\circ}\quad(\text{即便在芯片差分霍尔一阶梯度抑制 }\sim 70\%\text{ 后，残余非线性 INL 仍达 }\mathbf{\pm 0.6^\circ \sim \pm 0.9^\circ}\text{！})$$

这就是为什么 AS5048A 数据手册[1]明确标明：不经原位谐波自标定时的系统本征精度（INL）为 $\pm 0.5^\circ\sim \pm 1.1^\circ$（有效精度仅约 $9\sim 10\text{-bit}$，$14\text{-bit}$ 只是低噪微分分辨率！）。若要在关节电机上榨出 $< \pm 0.05^\circ$ 的真绝对精度，必须在装配完毕后让电机匀速空转一圈，拟合剥离一阶偏心与二阶椭圆磁场谐波：$\theta_{\text{cal}} = \theta_{\text{raw}} - \bigl[A_1\sin(\theta_{\text{raw}} + \phi_1) + A_2\sin(2\theta_{\text{raw}} + \phi_2)\bigr]$。

---

## 3. 失效边界与工程代价

1. **集电极开路（Open-Collector）单端长线传输的 RC 边沿坍塌与变频器共模误计数**：增量编码器输出选型若贪便宜选了 NPN 集电极开路单端输出（靠控制器端 $2.2\text{ k}\Omega$ 上拉电阻拉高），拖一根 $10\text{ m}$ 屏蔽电缆（分布电容约 $150\text{ pF/m} \implies C_{\text{cable}} = 1.5\text{ nF}$），其上升时间常数 $\tau_r = R_{\text{pullup}} C_{\text{cable}} = 2200 \times 1.5\times 10^{-9} = \mathbf{3.3\,\mu\text{s}}$（$10\%\to 90\%$ 上升沿高达 $7.3\,\mu\text{s}$）——当脉冲频率刚过 $60\text{ kHz}$，高电平还没爬上去就被拉低，波形直接退化成三角锯齿波丢脉冲！同时电机 PWM 变频器地线共模噪声直接串入单端参考地。**线长 $>1.0\text{ m}$ 或靠近电机动力线的编码器，必须 100% 强制选用 RS-422 / SSI 差分双绞线驱动（终端跨接 $120\,\Omega$ 匹配电阻）**！
2. **多圈单圈计数器 16-bit/32-bit 溢出回绕陷阱**：STM32 许多通用定时器（如 `TIM3/TIM4`）硬件 `CNT` 寄存器只有 **$16\text{-bit}$（$0\sim 65535$）**。在 $10,000\text{ CPR}$、$3000\text{ RPM}$ 下，每 **$131\text{ ms}$** 硬件计数器就会发生一次 `65535 -> 0` 回绕！如果固件用 `int32_t diff = cnt_now - cnt_prev;` 直接相减而不利用 16 位有符号补码截断 `(int16_t)(cnt_now - cnt_prev)`，每次过零都会爆出 $-65536$ 的巨幅飞车脉冲（或优先选用 32-bit 定时器 `TIM2/TIM5`）。
3. **轴端磁编码器被大电流动力线杂散磁场污染**：轴端磁铁在芯片表面提供的切向有效磁感应强度通常为 $30\sim 70\text{ mT}$。若编码器紧贴无磁屏蔽的电机大电流母排（例如 $100\text{ A}$ 相电流在 $10\text{ mm}$ 距离产生 $B = \frac{\mu_0 I}{2\pi r} = 2.0\text{ mT}$ 交变杂散磁场）或抱闸电磁铁线圈，外磁场矢量叠加会直接引起 $\arcsin(2/40) \approx \mathbf{2.9^\circ}$ 的随电流波动的动态角度失真！紧凑关节模组必须在磁编与抱闸/定子绕组之间加装坡莫合金（Mu-metal）或软铁导磁隔离罩，或升级为抗杂散外磁场干扰的**轴向梯度差分磁编码芯片**。

## 参考文献

[1] ams OSRAM AG, *AS5048A / AS5048B: 14-Bit Magnetic Rotary Position Sensor with Digital Angle (Interface) and PWM Output Datasheet*, Rev. 1.8, 2021.
[2] Monolithic Power Systems (MPS), *MA730: 14-Bit, Digital, Contactless Angle Sensor with ABZ Incremental & PWM Outputs Datasheet*, Rev. 1.02, 2020.
[3] STMicroelectronics, *Application Note AN4013: Introduction to timers for STM32 MCUs (Quadrature Encoder Interface Mode)*, Rev. 10, 2023.
[4] BiSS Association e.V., *BiSS Interface Protocol Description (BiSS C Unidirectional and Bidirectional Synchronous Serial Mode)*, Version C6, 2020.
[5] POSITAL Fraba, *Technical White Paper: Batteryless Multiturn Encoders Based on Wiegand Energy Harvesting Technology*, 2019.
