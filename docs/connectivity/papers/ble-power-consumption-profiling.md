---
schema_version: '1.0'
id: ble-power-consumption-profiling
title: BLE功耗分析：广播/连接/休眠各阶段
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - ble-connection-parameter-optimization
tags:
  - BLE
  - 功耗
  - 广播间隔
  - 连接间隔
  - Slave Latency
  - PPK2
  - DCDC
---
# BLE功耗分析：广播/连接/休眠各阶段

## 1. 工程痛点：万用表测不准的微秒脉冲与“三个月没电”事故

在低功耗蓝牙（BLE）固件开发中，硬件标着“休眠仅 $1.5\ \mu\text{A}$、一颗 CR2032 可用 3 年”，量产发到客户手里却三个月就全军覆没。这类功耗翻车事故主要源于两个盲区：
1. **高动态范围脉冲测量失真**：BLE 设备 $99.5\%$ 的时间处于 $1 \sim 3\ \mu\text{A}$ 的深睡态（System ON RAM Retention），每隔几百毫秒瞬间跳变到 $5 \sim 15\text{ mA}$ 维持 $1 \sim 3\text{ ms}$（跨度达 $10{,}000:1$）。普通手持万用表的采样率只有几次每秒，且微安档高达数百欧姆的分流取样电阻（Burden Voltage）会在射频发射瞬间把芯片供电拉塌重启，根本测不出真实电荷积分。
2. **漏算隐性唤醒窗口开销**：很多工程师只拿“射频发包比特数 $\div 1\text{ Mbps} \times$ 发射电流”估算功耗，完全漏掉了每次事件前后的 **高频晶振（HFXO 32MHz）起振预热、协议栈预处理、37/38/39 三信道切换锁相（PLL Settling）、`150 μs T_IFS` 帧间隙以及主从晶振频偏强制展宽的接收窗口（Window Widening）**——在短包场景下，这些前后辅助阶段的耗电占到单次无线事件总电荷的 **$60\%$ 以上**！

---

## 2. 单次 BLE 无线事件的微观电流波形五阶段解剖

无论是一次三信道可连接广播事件（`ADV_IND`），还是一次主从连接事件（Connection Event），用高精度源表或 Nordic Power Profiler Kit II（PPK2，$100\text{ ksps}$ 自动量程切换）抓取毫秒级电流曲线 $I(t)$，都严格拆解为以下五个物理阶段：

```text
电流 I(t)
  ▲
8mA│                 ┌───┐       ┌───┐       ┌───┐     (Ch37/38/39 三次 TX 峰值, 约 5~8 mA @ 0dBm)
6mA│                 │TX │   ┌──┐│TX │   ┌──┐│TX │   ┌──┐ (每次 TX 后切 RX 听 SCAN_REQ/CONNECT_IND, ~4.5 mA)
4mA│            ┌───┐│37 │┌─┐│RX││38 │┌─┐│RX││39 │┌─┐│RX│
2mA│       ┌───┐│CPU││   ││ ││  ││   ││ ││  ││   ││ ││  │┌───┐
   │  ─────┘1  └┘ 2 └┘ 3 └┘4└┘  └┘   └┘ └┘  └┘   └┘ └┘  └┘ 5 └──────── (深睡基线 I_sleep ≈ 1.8 μA)
   └───────┼────┼────┼───┼──┼─────────────────────────────────┼────────► 时间 t (总宽约 2.2 ~ 3.5 ms)
         预热  协议  发射 T_IFS                              后处理入睡
        HFXO  组包       150μs
```

以开启片内 **DC/DC 降压转换器**（$3.0\text{ V}$ 电池输入效率约 $82\%\sim 88\%$，相比纯 LDO 线性稳压直接省电约 $35\%\sim 45\%$！）的现代 Cortex-M33/M4 BLE SoC（$0\text{ dBm}$ 发射功率）为例，单次事件电荷积分 $Q_{\text{evt}} = \int_{t_0}^{t_1} I(t)\,\mathrm{d}t$ 逐项拆算如下：

| 阶段序号与物理动作 | 持续时长 $\Delta t_k$ | 典型电流 $I_k$ (@3.0V DCDC) | 消耗电荷 $q_k = I_k \Delta t_k$ ($\mu\text{C} = \mu\text{A}\cdot\text{s}$) |
|--------------------|-----------------------|-----------------------------|---------------------------------------------------------------------------|
| **1. 电源唤醒与 32MHz HFXO 起振稳频** | $350\ \mu\text{s}$ | $1.2\text{ mA}$ | $0.42\ \mu\text{C}$ |
| **2. MCU 协议栈装填 DMA 与射频 PLL 锁定** | $220\ \mu\text{s}$ | $3.2\text{ mA}$ | $0.70\ \mu\text{C}$ |
| **3. 射频 TX 发射**（如 1M PHY 空包 80 μs / 31B 广播 376 μs） | $80 \sim 376\ \mu\text{s}$ | $5.2\text{ mA}$ (0 dBm) | $0.42 \sim 1.96\ \mu\text{C}$ |
| **4. `T_IFS` 切换（150 μs）+ RX 监听窗口**（含频偏展宽） | $250\ \mu\text{s}$ | $2.5 \sim 4.6\text{ mA}$ | $0.95\ \mu\text{C}$ |
| **5. 状态机后处理、LFXO 定时器重装与关断进深睡** | $180\ \mu\text{s}$ | $2.4\text{ mA}$ | $0.43\ \mu\text{C}$ |

- **单次空保活连接事件（1 次 RX + 1 次 TX，无应用载荷）总电荷**：$Q_{\text{conn\_empty}} \approx \mathbf{3.1 \sim 4.2\ \mu\text{C}}$；
- **单次三信道全发可连接广播事件（37/38/39 连续走三遍 TX+T_IFS+RX）总电荷**：$Q_{\text{adv\_3ch}} \approx \mathbf{9.5 \sim 13.5\ \mu\text{C}}$（若是只发不听的 `ADV_NONCONN_IND` 纯信标，省掉三次 RX 监听窗口后可降至 **$6.2 \sim 7.8\ \mu\text{C}$**）。

---

## 3. 全局平均电流公式与 CR2032 电池寿命手算算例

任何周期工作的 BLE 设备，其长期稳态平均电流 $I_{\text{avg}}$ 均由**休眠静态漏电 + 无线周期事件均摊电流 + 传感器/应用唤醒均摊电流**线性叠加决定：

$$I_{\text{avg}} = I_{\text{sleep}} + \frac{Q_{\text{ble\_evt}}}{T_{\text{eff}}} + \frac{Q_{\text{sensor}}}{T_{\text{sample}}}$$

注意式中两个极易算错的协议机制细节：
1. **广播态随机抖动 `advDelay`**：蓝牙规范规定实际广播周期 $T_{\text{adv\_eff}} = T_{\text{adv\_int}} + \mathbb{E}[\text{advDelay}]$，其中 `advDelay` 为每次均匀分布在 $[0, 10]\text{ ms}$ 的伪随机防碰撞偏置（期望均值 $+5\text{ ms}$）。
2. **连接态从机延迟（`Slave Latency` = $L$）与晶振频偏窗口展宽（Window Widening）**：
    - 当无上行数据要发时，从机允许连续跳过 $L$ 个连接事件不唤醒，有效保活唤醒间隔拉长至 $T_{\text{eff}} = (1 + L) \cdot T_{\text{conn}}$；
    - **但 $T_{\text{eff}}$ 绝不是越大越省电（存在最佳拐点！）**：因为休眠期间主从两端的 $32.768\text{ kHz}$ 低频睡眠时钟（假设主机频偏 $\pm 50\text{ ppm}$、从机外置晶振 $\pm 20\text{ ppm}$，合计最坏相对漂移 $\text{SCA}_{\text{total}} = 70\text{ ppm}$）在不断跑偏！休眠了 $T_{\text{eff}}$ 秒再醒来时，从机无法确知主机究竟在哪一微秒发包，**必须提前打开接收机空等一段展宽窗口 $T_{\text{widen}}$**：

        $$T_{\text{widen}} = 2 \times \left(\frac{\text{SCA}_{\text{master}} + \text{SCA}_{\text{slave}}}{10^6}\right) \times T_{\text{eff}}$$

        若从机省掉了外置 32.768 kHz 晶振改用片内廉价 RC 振荡器（频偏高达 $\pm 500\text{ ppm}$），当 $T_{\text{eff}} = 4.0\text{ s}$ 时，仅双边频偏不确定窗口就宽达 $2 \times 550 \times 10^{-6} \times 4.0\text{ s} = \mathbf{4.4\text{ ms}}$——每次醒来光开着 $4.6\text{ mA}$ 接收机干等主机就要多烧掉 $20.2\ \mu\text{C}$ 电荷，反而比 $1\text{ s}$ 醒一次更费电！

### 3.1 完整手算算例：资产防丢标签（CR2032 $225\text{ mAh}$）两阶段续航预算

设一枚蓝牙资产标签使用一颗 CR2032（标称 $225\text{ mAh}$，扣除自放电与脉冲压降截至电压余量，有效可用容量取 $C_{\text{eff}} = 190\text{ mAh} = 190{,}000\ \mu\text{Ah}$），底睡电流（含 32KB RAM 保持与 RTC 定时器）$I_{\text{sleep}} = 1.8\ \mu\text{A}$：

- **模式 A：未配对连接，纯三信道广播态（对比快广播 $100\text{ ms}$ vs 省电广播 $1000\text{ ms}$，单次广播总电荷 $Q_{\text{adv}} = 11.0\ \mu\text{C}$）**：
    1. $T_{\text{adv}} = 100\text{ ms}$（加均值 $5\text{ ms}$ `advDelay` 得 $T_{\text{eff}} = 0.105\text{ s}$）：

        $$I_{\text{avg, 100ms}} = 1.8\ \mu\text{A} + \frac{11.0\ \mu\text{C}}{0.105\text{ s}} = 1.8 + 104.76 = \mathbf{106.56\ \mu\text{A}} \implies \text{续航} = \frac{190{,}000}{106.56 \times 24} \approx \mathbf{74.3\text{ 天}}$$

        （这就是为什么默认照抄开发板 Demo `100ms` 广播间隔，不到三个月必没电！）
    2. 将广播间隔调至 $T_{\text{adv}} = 1000\text{ ms}$（$T_{\text{eff}} = 1.005\text{ s}$）：

        $$I_{\text{avg, 1s}} = 1.8\ \mu\text{A} + \frac{11.0\ \mu\text{C}}{1.005\text{ s}} = 1.8 + 10.95 = \mathbf{12.75\ \mu\text{A}} \implies \text{续航} = \frac{190{,}000}{12.75 \times 24 \times 365} \approx \mathbf{1.70\text{ 年}}$$

- **模式 B：手机后台已连接保活态（`connInterval` $= 500\text{ ms}$，`Slave Latency` $= 3 \Rightarrow T_{\text{eff}} = 2.0\text{ s}$，双端晶振合计 $70\text{ ppm}$）**：
    - 展宽时间 $T_{\text{widen}} = 2 \times 70\times 10^{-6} \times 2.0\text{ s} = 280\ \mu\text{s}$，折算额外 RX 电荷 $280\ \mu\text{s} \times 4.6\text{ mA} = 1.29\ \mu\text{C}$；
    - 单次保活连接事件总电荷 $Q_{\text{conn}} = 3.5\text{ (基础)} + 1.29\text{ (展宽)} = 4.79\ \mu\text{C}$；
    - 连接保活平均电流：

        $$I_{\text{avg, conn}} = 1.8\ \mu\text{A} + \frac{4.79\ \mu\text{C}}{2.0\text{ s}} = 1.8 + 2.40 = \mathbf{4.20\ \mu\text{A}} \implies \text{续航} = \frac{190{,}000}{4.20 \times 24 \times 365} \approx \mathbf{5.16\text{ 年}}$$

    **反直觉但极其重要的工程结论**：配置了合理长连接间隔与 `Slave Latency` 的 **BLE 已连接态（$4.2\ \mu\text{A}$，单信道定点收发）反而比 $1\text{ s}$ 未连接广播态（$12.8\ \mu\text{A}$，每次必须连发 37/38/39 三个信道）还要省电 3 倍！**

---

## 4. 硬件与固件低功耗排障生死线

1. **未关调试串口（UART RX）或悬空 GPIO 引脚漏电**：忘记在量产固件关闭 `CONFIG_SERIAL`（UART 接收器需要高频时钟常开，直接贡献 **$300 \sim 600\ \mu\text{A}$** 底流！）或把未接外设的 GPIO 留在悬空高阻输入态引发 CMOS 施密特触发器中间电平直通电流，会让前面精心抠出来的微安级射频优化瞬间归零。
2. **CR2032 低温高内阻与去耦电容账本**：在 $-10^\circ\text{C}$ 户外冬季，CR2032 等效内阻 $R_{\text{int}}$ 可飙升至 $80\ \Omega$ 以上。一次 $10\text{ mA}$ 射频峰值脉冲就会产生 $\Delta V = 0.01\text{ A} \times 80\ \Omega = 0.80\text{ V}$ 瞬间压降（从 $2.8\text{ V}$ 直接跌穿 $2.0\text{ V}$ 闪存擦写/复位红线）。硬件必须在 `VDD` 靠近芯片处并联 **$10 \sim 22\ \mu\text{F}$ 低漏电陶瓷缓冲电容**充当瞬态电荷水池，并在固件里限制低温下的最大发射功率不超过 $+0 \sim +4\text{ dBm}$。

---

## 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification Version 5.4*, Vol. 6, Part B, Section 4.2.2 (advDelay) & Section 4.5.7 (Window Widening), 2023.  
[2] S. Kamath and J. Lindh, *Measuring Bluetooth Low Energy Power Consumption*, Texas Instruments Application Report SWRA478D, 2019.  
[3] Nordic Semiconductor, *Online Power Profiler for Bluetooth LE & Power Profiler Kit II (PPK2) User Guide*, Technical Documentation, 2023–2024.
