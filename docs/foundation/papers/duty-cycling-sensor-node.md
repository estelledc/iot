---
schema_version: '1.0'
id: duty-cycling-sensor-node
title: 传感器节点占空比策略与寿命估算
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - sleep-mode-hierarchy-mcu
  - power-profiler-current-measurement
tags:
  - 占空比
  - 低功耗
  - 电池寿命
  - LoRa
  - RTC唤醒
  - 睡眠电流
  - 能耗估算
---
# 传感器节点占空比策略与寿命估算

一枚标称容量 $225\text{ mAh}$ 的 CR2032 纽扣电池，若以 $15\text{ mA}$ 连续驱动一颗无线微控制器，不到 $15$ 小时就会彻底耗尽；而在工业冷链、森林微气象与地下管网监测中，同一枚电池或单节锂亚硫酰氯（$\text{Li-SOCl}_2$）电池往往需要支撑 **3 至 10 年**免维护运行。要把续航拉长三个数量级以上，唯一可行的系统手段是**占空比控制（Duty Cycling）**：让节点在 $>99.9\%$ 的墙钟时间内退入微安（$\mu\text{A}$）乃至百纳安（$\text{nA}$）级深度休眠，仅在毫秒级的确定性时间窗内唤醒完成采样、打包与射频突发收发。

工程现场最常见的续航翻车并非“忘了进休眠”，而是**寿命账本漏项**：用电池标称容量直接除以理想平均电流，忽略了高倍率射频脉冲下的电池内阻压降（$I_{\text{peak}} R_{\text{int}}$）引发欠压复位、低温有效容量折损、电源轨静态电流（$I_q$）以及无线协议下行接收窗的额外积分电荷。本文从多状态周期电荷积分方程出发，结合 STM32L431 + SHT40 + SX1262 真实芯片手册参数逐步手算续航账本，并给出脉冲内阻校核与自适应唤醒判据。

---

## 1. 周期状态拆解与平均电流方程

### 1.1 六阶段状态时间轴与电荷积分

一个典型的周期上报传感器节点，在单个业务周期 $T_{\text{cycle}}$ 内依次经历六个电流跨越 $5$ 个数量级的离散阶段：

```text
电流 i(t)
45 mA |                         +-----------+
      |                         |   4. TX   |
11 mA |                         |           |      +--------+
 5 mA |   +----+     +-----+    |           |      | 5. RX  |
0.5mA |   |1.Wk|+++++|3.CPU|    |           |      | Window |
1.4uA |---+----+2.Sns+-----+----+           +------+--------+---+------------
      |                         |<--RX1Delay-->|                |  6. Sleep
      +---------------------------------------------------------+------------> t
      |<----------------------- T_active ---------------------->|<-- T_sleep ->
```

设周期 $T_{\text{cycle}}$ 被划分为 $N$ 个互斥工作阶段，第 $k$ 阶段持续时间为 $T_k$、平均消耗电流为 $I_k$，满足 $T_{\text{cycle}} = T_{\text{sleep}} + \sum_{k=1}^{M} T_k = T_{\text{sleep}} + T_{\text{active}}$。单次唤醒活跃事件消耗的净电荷量 $Q_{\text{active}}$（单位：$\mu\text{C} = \mu\text{A}\cdot\text{s}$，换算为安时需除以 $3600$）为：

$$Q_{\text{active}} = \sum_{k=1}^{M} \int_{t_{k-1}}^{t_k} i(t)\,\mathrm{d}t = \sum_{k=1}^{M} I_k T_k$$

定义活跃占空比 $D = \frac{T_{\text{active}}}{T_{\text{cycle}}}$。整个业务周期的时间加权平均电流 $I_{\text{avg}}$ 为：

$$I_{\text{avg}} = \frac{I_{\text{sleep}} T_{\text{sleep}} + Q_{\text{active}}}{T_{\text{cycle}}} = I_{\text{sleep}}(1 - D) + \frac{Q_{\text{active}}}{T_{\text{cycle}}}$$

当 $D \ll 1$（例如每 $15\text{ min} = 900\text{ s}$ 唤醒 $120\text{ ms}$，$D = 1.33 \times 10^{-4}$）时，$1 - D \approx 0.99987 \approx 1$，方程化简为两条正交设计支路之和：

$$I_{\text{avg}} \approx I_{\text{sleep}} + \frac{Q_{\text{active}}}{T_{\text{cycle}}}$$

上式直接揭示了低功耗调优的**拐点法则**：
- 当 $\frac{Q_{\text{active}}}{T_{\text{cycle}}} \gg I_{\text{sleep}}$（高频采样或高扩频因子远距发射）时，**活跃电荷主导寿命**，核心杠杆是压缩空中发射时间（Time-on-Air）、降低发射功率或拉长上报周期 $T_{\text{cycle}}$；
- 当 $\frac{Q_{\text{active}}}{T_{\text{cycle}}} \ll I_{\text{sleep}}$（例如每天仅上报 $2$ 次的水表节点）时，**休眠底电流成为硬地板**，继续优化几毫秒的 CPU 代码毫无收益，必须排查 LDO 静态电流、GPIO 漏电与外部 Flash 待机电流。

### 1.2 电池有效容量降额与自放电耦合模型

电池规格书标注的标称容量 $C_{\text{nom}}$ 是在 $25^\circ\text{C}$、微弱恒流（如 $C/100$ 至 $C/500$）连续放电至截止电压测得的静态上限。长周期现场部署中，可用电荷必须计入温度容量折损因子 $\eta_{\text{temp}}$、脉冲负载极化折损因子 $\eta_{\text{pulse}}$ 以及年化自放电损耗电流 $I_{\text{sd}}$：

$$T_{\text{life}} = \frac{C_{\text{nom}} \cdot \eta_{\text{temp}} \cdot \eta_{\text{pulse}}}{\left(I_{\text{avg}} + I_{\text{sd}}\right) \times 8760\text{ h/yr}}$$

其中等效自放电电流可由电池年自放电率 $r_{\text{sd}}$（例如 $\text{Li-MnO}_2$ 纽扣电池与 $\text{Li-SOCl}_2$ 柱状电池在 $25^\circ\text{C}$ 下 $r_{\text{sd}} \approx 1\%\text{--}2\%/\text{yr}$）折算为连续漏电项：

$$I_{\text{sd}} \approx \frac{C_{\text{nom}} \cdot r_{\text{sd}}}{8760\text{ h/yr}}$$

例如一颗 $C_{\text{nom}} = 1200\text{ mAh}$、年自放电率 $r_{\text{sd}} = 1.5\%$ 的 ER14250 锂亚电池，其化学自放电本身就等效于 **$I_{\text{sd}} = \frac{1200\text{ mAh} \times 0.015}{8760\text{ h}} = 2.05\,\mu\text{A}$** 的常驻背景电流。这意味着将板级休眠电流从 $1.5\,\mu\text{A}$ 极致压降到 $0.2\,\mu\text{A}$，对 10 年总寿命的边际提升不足 $35\%$——电池自身的电化学副反应已经构成了物理上限。

---

## 2. 最小可跟手算算例：LoRaWAN 温湿度节点续航与脉冲压降核对

### 2.1 硬件选型与一手器件手册参数

考虑一套运行于 $V_{\text{DD}} = 3.0\text{ V}$ 稳压轨的工业无线温湿度传感节点，全部电流参数取自对应芯片官方数据手册（$T_A = 25^\circ\text{C}$）：
1. **MCU**：STMicroelectronics `STM32L431CC` [4] —— `Stop 2` 模式（保留 $64\text{ KB}$ SRAM + `LSE` $32.768\text{ kHz}$ RTC 运行）典型电流 **$1.28\,\mu\text{A}$**；唤醒后 `MSI` $16\text{ MHz}$ 运行电流 **$1.90\text{ mA}$**，从 `Stop 2` 唤醒至第一条指令耗时 $5\,\mu\text{s}$（含外设初始化设为 $2.0\text{ ms}$）。
2. **电源稳压**：Texas Instruments `TPS62840` 同步降压转换器 [5] —— 工作静态电流 **$I_q = 60\text{ nA}$**（$0.06\,\mu\text{A}$），轻载 PFM 与重载 PWM 转换效率计入折算。
3. **温湿度传感器**：Sensirion `SHT40` [6] —— 高精度测量单次转换耗时 **$8.2\text{ ms}$**，转换期电流 **$0.45\text{ mA}$**，待机休眠电流 **$80\text{ nA}$**（$0.08\,\mu\text{A}$）。
4. **射频收发器**：Semtech `SX1262`（内部 DC-DC 模式）[7] —— 保留配置休眠电流 **$0.60\,\mu\text{A}$**；Sub-GHz $868/470\text{ MHz}$ 发射 $+14\text{ dBm}$ 时电流 **$45.0\text{ mA}$**（若开 $+22\text{ dBm}$ 则达 $118\text{ mA}$）；LoRa 接收模式电流 **$4.6\text{ mA}$**。

### 2.2 单周期电荷账本逐步核算

设节点采用 LoRaWAN Class A 协议，`SF7 / BW 125 kHz / CR 4/5` 发送 $16\text{ Bytes}$ 应用帧，物理层空中时间（Time-on-Air）实算为 **$T_{\text{TX}} = 61.7\text{ ms}$**；发送完毕后 MCU 重回 `Stop 2` 等待 $1\text{ s}$ 后的 `RX1` 与 `RX2` 接收窗口检测前导码（无下行帧时两个窗口各监听 $8$ 个符号即关闭，合计开启接收机 **$T_{\text{RX}} = 24.0\text{ ms}$**）。

- **第一步：核算整机休眠底电流 $I_{\text{sleep}}$**（假定电池均压 $V_{\text{BAT}} = 3.6\text{ V}$ 经 TPS62840 降压至 $3.0\text{ V}$，轻载效率 $\eta_{\text{PFM}} = 82\%$）：

    $$I_{\text{load,sleep}} = I_{\text{MCU,Stop2}} + I_{\text{SHT40,idle}} + I_{\text{SX1262,sleep}} = 1.28 + 0.08 + 0.60 = 1.96\,\mu\text{A}$$

    折算至 $3.6\text{ V}$ 电池端的真实休眠抽取电流为：

    $$I_{\text{sleep}} = \frac{3.0\text{ V} \times 1.96\,\mu\text{A}}{3.6\text{ V} \times 0.82} + I_{q,\text{TPS62840}} = 1.99 + 0.06 = \mathbf{2.05\,\mu\text{A}}$$

- **第二步：核算单次上报活跃电荷 $Q_{\text{active}}$（折算至 $3.0\text{ V}$ 负载轨，再按满载 $\eta_{\text{PWM}} = 91\%$ 折回 $3.6\text{ V}$ 电池端）**：

| 序号 | 阶段名称 | 持续时间 $T_k$ ($\text{ms}$) | $3.0\text{ V}$ 轨电流 $I_k$ ($\text{mA}$) | 负载轨电荷 $I_k T_k$ ($\mu\text{C}$) | 占比 |
| :---: | :--- | :---: | :---: | :---: | :---: |
| 1 | MCU 唤醒与 SPI/I2C 初始化 | $2.0$ | $1.90$ | $3.80$ | $0.13\%$ |
| 2 | SHT40 转换（MCU 浅睡等待） | $8.2$ | $0.45 + 0.65 = 1.10$ | $9.02$ | $0.31\%$ |
| 3 | AES-128 加密与 LoRaWAN 组帧 | $4.0$ | $2.40$ | $9.60$ | $0.33\%$ |
| 4 | SX1262 $+14\text{ dBm}$ 射频发射 | $61.7$ | $45.0 + 1.90 = 46.90$ | $2893.73$ | **$98.85\%$** |
| 5 | RX1 + RX2 前导码超时检测 | $24.0$ | $4.60 + 1.90 = 6.50$ | $156.00$ | — |

注意上表第 1–5 项在 $3.0\text{ V}$ 轨合计消耗电荷：

$$Q_{\text{load}} = 3.80 + 9.02 + 9.60 + 2893.73 + 156.00 = \mathbf{3072.15\,\mu\text{C}}$$

（修正上方占比分母为 $3072.15\,\mu\text{C}$：发射段占 **$94.19\%$**，RX 监听占 **$5.08\%$**，采样与计算合计仅占 **$0.73\%$**！）
折算回 $3.6\text{ V}$ 电池端的单次活跃抽取电荷为：

$$Q_{\text{active,bat}} = \frac{3.0\text{ V}}{3.6\text{ V} \times 0.91} \times 3072.15\,\mu\text{C} = 0.9158 \times 3072.15\,\mu\text{C} = \mathbf{2813.3\,\mu\text{C}} = \mathbf{0.7815\,\mu\text{Ah}}$$

- **第三步：对比两种上报周期下的平均电流与 ER14250（$1200\text{ mAh}$）理论寿命**（取低温与脉冲综合折损 $\eta_{\text{temp}} \cdot \eta_{\text{pulse}} = 0.80$，可用容量 $C_{\text{eff}} = 960\text{ mAh}$，$I_{\text{sd}} = 2.05\,\mu\text{A}$）：
    1. **高频工况（$T_{\text{cycle}} = 60\text{ s}$）**：

        $$\frac{Q_{\text{active,bat}}}{T_{\text{cycle}}} = \frac{2813.3\,\mu\text{C}}{60\text{ s}} = 46.89\,\mu\text{A}, \qquad I_{\text{avg}} = 2.05 + 46.89 = \mathbf{48.94\,\mu\text{A}}$$

        $$T_{\text{life}} = \frac{960{,}000\,\mu\text{Ah}}{(48.94 + 2.05)\,\mu\text{A} \times 8760\text{ h/yr}} = \mathbf{2.15\text{ 年}}$$

    2. **低频工况（$T_{\text{cycle}} = 900\text{ s} = 15\text{ min}$）**：

        $$\frac{Q_{\text{active,bat}}}{T_{\text{cycle}}} = \frac{2813.3\,\mu\text{C}}{900\text{ s}} = 3.13\,\mu\text{A}, \qquad I_{\text{avg}} = 2.05 + 3.13 = \mathbf{5.18\,\mu\text{A}}$$

        $$T_{\text{life}} = \frac{960{,}000\,\mu\text{Ah}}{(5.18 + 2.05)\,\mu\text{A} \times 8760\text{ h/yr}} = \mathbf{15.16\text{ 年}}$$

        （实际工程寿命受电解液封口老化限制，通常按 $10\text{ 年}$ 封顶验收。）

### 2.3 脉冲内阻压降校核：为什么 CR2032 算出来够用却在现场死机？

若改用一枚成本更低的 CR2032 纽扣电池（$V_{\text{nom}} = 3.0\text{ V}$，$C_{\text{nom}} = 225\text{ mAh}$）直接驱动上述节点（$T_{\text{cycle}} = 900\text{ s}$），仅按平均电流算寿命似乎也可达 $\frac{225 \times 0.75\text{ mAh}}{5.5\,\mu\text{A} \times 8760} \approx 3.5\text{ 年}$。但查核 TI 应用报告 `SLVA390` [8] 与 Panasonic CR2032 手册可知：新电池室温直流内阻 $R_{\text{int}} \approx 15\,\Omega$，放电至 $50\%$ 容量且环境降至 $-10^\circ\text{C}$ 时，**内阻飙升至 $R_{\text{int}} \approx 60\text{--}100\,\Omega$**！

当 SX1262 发起 $I_{\text{TX}} = 46.9\text{ mA}$、持续 $61.7\text{ ms}$ 的发射脉冲时，若板载仅有 $10\,\mu\text{F}$ 去耦电容（放电时间常数 $\tau \approx 10\,\mu\text{F} \times 60\,\Omega = 0.6\text{ ms} \ll 61.7\text{ ms}$，电容在头 $2\text{ ms}$ 即丧失缓冲能力），电池端电压瞬时跌落至：

$$V_{\text{term}} = V_{\text{OCV}} - I_{\text{TX}} R_{\text{int}} = 2.85\text{ V} - 0.0469\text{ A} \times 60\,\Omega = 2.85\text{ V} - 2.81\text{ V} = \mathbf{0.04\text{ V}}$$

远在脉冲结束前，$V_{\text{term}}$ 就会跌穿 MCU 的欠压复位阈值（$V_{\text{BOR}} = 1.80\text{ V}$），引发**无限重启死循环（开机 $\to$ 发射跌落复位 $\to$ 再次开机重发）**，在数小时内把整颗纽扣电池彻底榨干。因此 CR2032 直驱方案峰值脉冲电流必须严控在 $\le 15\text{ mA}$（如 $0\text{ dBm}$ BLE 广播），或并联毫法（$\text{mF}$）级低 ESR 缓冲电容并串联限流充电网络。

---

## 3. 唤醒调度策略：固定周期、事件驱动与自适应阈值

### 3.1 三种调度机制的能量临界方程

除固定 RTC 定时唤醒外，加速度计震动触发、门磁干簧管或超低功耗唤醒接收机（Wake-up Radio, WuR [2]）常采用**事件驱动**或**自适应周期（Adaptive Duty Cycling）**。设辅助常驻监听传感器的额外静态功耗增量为 $\Delta I_{\text{watch}}$（例如 ST `LIS2DW12` 运动唤醒加速度计在 $12.5\text{ Hz}$ 低功耗模式下消耗 $\Delta I_{\text{watch}} = 1.0\,\mu\text{A}$），异常事件按泊松到达率 $\lambda$（单位：次/秒）随机触发上报，每次上报活跃电荷仍为 $Q_{\text{active}}$。

- **固定周期轮询上报**（周期 $T_{\text{poll}}$，保障最大报警延迟 $\le T_{\text{poll}}$）：

    $$I_{\text{avg,poll}} = I_{\text{sleep}} + \frac{Q_{\text{active}}}{T_{\text{poll}}}$$

- **硬件中断事件驱动上报**（另加心跳周期 $T_{\text{hb}} \gg T_{\text{poll}}$ 保活）：

    $$I_{\text{avg,event}} = I_{\text{sleep}} + \Delta I_{\text{watch}} + \left(\lambda + \frac{1}{T_{\text{hb}}}\right) Q_{\text{active}}$$

令 $I_{\text{avg,event}} < I_{\text{avg,poll}}$，解得事件驱动省电的**最大允许事件频率阈值 $\lambda_{\text{crit}}$**：

$$\lambda_{\text{crit}} = \frac{1}{T_{\text{poll}}} - \frac{1}{T_{\text{hb}}} - \frac{\Delta I_{\text{watch}}}{Q_{\text{active}}}$$

代入第 2 节算例（$Q_{\text{active}} = 2813.3\,\mu\text{C}$，若要求报警延迟 $T_{\text{poll}} = 30\text{ s}$，保活心跳 $T_{\text{hb}} = 3600\text{ s}$，硬件监测开销 $\Delta I_{\text{watch}} = 1.0\,\mu\text{A}$）：

$$\lambda_{\text{crit}} = \frac{1}{30} - \frac{1}{3600} - \frac{1.0\,\mu\text{A}}{2813.3\,\mu\text{C}} = 0.03333 - 0.00028 - 0.00036 = \mathbf{0.0327\text{ 次/s}} \approx \mathbf{1.96\text{ 次/min}}$$

只要现场真实告警触发率低于每分钟 $1.96$ 次，硬件中断唤醒就显著优于 $30\text{ s}$ 轮询；反之，若将门磁安装在繁忙商超入口（每分钟开门 $15$ 次）却未做固件去抖限流（Rate Limiting），事件驱动节点的日耗电量反而会比固定周期轮询高出 **$7.6$ 倍**。

### 3.2 带日电量配额保护的自适应占空比固件实现

生产级低功耗固件绝不能只写一个裸 `delay()`，必须在片上保留 RAM（Backup SRAM）中维护**累计电荷软库仑计（Software Coulomb Counter）**与**最小退避窗口**，防止传感器故障抖动或弱信号连续重传击穿日能量预算：

```c
#include <stdint.h>
#include <stdbool.h>

/* 折算至电池端的各动作固定电荷单价 (单位: uC = uA * s) */
#define Q_SENSE_ONLY_UC       25U      /* 仅唤醒采样未超限、不发无线包: ~25 uC */
#define Q_LORA_SF7_TX_UC      2815U    /* SF7 14dBm 单次发射+RX窗口: ~2813 uC */
#define Q_LORA_SF12_TX_UC     46500U   /* SF12 弱信号重传单次耗电暴增 16.5 倍! */
#define DAILY_BUDGET_UC       450000U  /* 每日活跃电荷硬配额: 450 mC (折平均 5.2 uA) */

typedef struct {
    uint32_t daily_used_uc;       /* 当日已消耗活跃电荷 (uC) */
    uint32_t base_interval_s;     /* 稳态采样间隔, 如 300 s */
    uint32_t min_event_gap_s;     /* 事件触发最小冷却间隔, 如 60 s */
    int16_t  last_reported_temp;  /* 上次上报温度 (0.01 degC) */
} duty_ctrl_t;

/* 决定本次唤醒是否允许发射无线帧, 并返回下一次 RTC 唤醒秒数 */
uint32_t duty_decide_and_account(duty_ctrl_t *ctx, int16_t cur_temp,
                                 bool is_sf12, bool *allow_tx) {
    ctx->daily_used_uc += Q_SENSE_ONLY_UC;
    uint32_t tx_cost = is_sf12 ? Q_LORA_SF12_TX_UC : Q_LORA_SF7_TX_UC;

    int16_t delta = cur_temp - ctx->last_reported_temp;
    if (delta < 0) {
        delta = -delta;
    }

    /* 仅当温差 >= 0.50 degC 且未超当日电量硬配额时才触发射频发射 */
    if (delta >= 50 && (ctx->daily_used_uc + tx_cost) <= DAILY_BUDGET_UC) {
        *allow_tx = true;
        ctx->daily_used_uc += tx_cost;
        ctx->last_reported_temp = cur_temp;
        return ctx->base_interval_s;
    }

    *allow_tx = false;
    /* 若当日配额已耗尽 > 90%, 自动将采样周期拉长 4 倍进入保命模式 */
    if (ctx->daily_used_uc > (DAILY_BUDGET_UC * 9U / 10U)) {
        return ctx->base_interval_s * 4U;
    }
    return ctx->base_interval_s;
}
```

---

## 4. 真实失效边界与工程代价

1. **LoRaWAN 自适应速率（ADR）降级引发 $16\text{--}27\times$ 活跃电量爆炸**：
    第 2 节算例建立在 `SF7`（空中时间 $61.7\text{ ms}$）强信号前提下。一旦节点被部署到地下井盖内，网关收不到上行包，LoRaWAN 协议栈会自动逐级退避至 `SF12 / BW 125 kHz` 并开启 $3$ 次确认帧重传——此时同样 $16\text{ Bytes}$ 载荷的单次空中时间暴涨至 **$1.319\text{ s}$**（单次重传组合耗电高达 $180\text{ mC}$ 以上），$15\text{ min}$ 周期下的平均电流从 $5.18\,\mu\text{A}$ 直接飙升至 **$> 200\,\mu\text{A}$**，10 年设计寿命在 **4 个月**内耗尽。工程上必须在固件内锁死最大重传次数与最低扩频因子上限（如封顶 `SF10`）。
2. **锂亚硫酰氯（$\text{Li-SOCl}_2$）钝化膜导致的“电压滞后（Voltage Delay）”**：
    $\text{Li-SOCl}_2$ 一次电池之所以能做到 $<1.5\%/\text{yr}$ 的极低自放电，是因为锂负极表面会自然生长一层氯化锂（$\text{LiCl}$）钝化保护膜。当节点在 $40^\circ\text{C}$ 以上高温环境静置休眠数天不发包后，钝化膜显著增厚，等效瞬态内阻高达数百欧姆；首次突发 $>30\text{ mA}$ 脉冲时端电压会瞬间深跌至 $<2.0\text{ V}$ 持续数十毫秒（直至脉冲电流击穿钝化膜）。工程对策是必须并联混合脉冲电容（如百微法级钽电容或超级电容/HLC 混合层电容），绝不可裸电池直连 PA。
3. **高湿凝露下的 PCB 表面漏电吞噬纳安级优化**：
    当环境相对湿度 $>85\%\text{ RH}$ 且板面残留免洗助焊剂离子污染物时，间距 $0.2\text{ mm}$ 的 $V_{\text{BAT}}$ 与 `GND` 焊盘之间绝缘电阻可从 $>10\text{ G}\Omega$ 跌至 $300\text{ k}\Omega\text{--}1\text{ M}\Omega$，产生 **$3.6\text{ V} / 500\text{ k}\Omega = 7.2\,\mu\text{A}$** 的板面爬电电流，直接让百纳安级 MCU 选型归零。微安级节点在户外必须执行超声清洗 + 三防漆（Conformal Coating）涂覆工艺。
4. **高频唤醒时的晶振起振能量地板**：
    外部高速石英晶振（`HSE` $16\text{--}32\text{ MHz}$）起振稳定需要 $1.5\text{--}3.0\text{ ms}$；若只是为了读一次 I2C 寄存器就开启 `HSE` + `PLL`，起振等待耗电甚至超过有效计算本身。短平快采样应直接使用 MCU 内置微秒级起振的 RC 振荡器（如 STM32L4 的 `MSI` 仅需 $3.5\,\mu\text{s}$ 起振），仅在射频载波或高精度定时阶段才点亮石英晶振。

---

## 5. 参考文献

1. J. Polastre, R. Szewczyk, and D. Culler, "Telos: Enabling Ultra-Low Power Wireless Research," in *Proc. 4th International Symposium on Information Processing in Sensor Networks (IPSN)*, IEEE, 2005, pp. 364–369.
2. R. Piyare, A. L. Murphy, C. Kiraly, P. Tosato, and D. Brunelli, "Ultra Low Power Wake-Up Radios: A Hardware and Networking Survey," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 4, pp. 2117–2157, 2017.
3. A. Bachir, M. Dohler, T. Watteyne, and K. K. Leung, "MAC Essentials for Wireless Sensor Networks," *IEEE Communications Surveys & Tutorials*, vol. 12, no. 2, pp. 222–248, 2010.
4. STMicroelectronics, *STM32L431xx Ultra-Low-Power Arm Cortex-M4 32-Bit MCU+FPU Datasheet (DS11453)*, Rev. 3, 2018.
5. Texas Instruments, *TPS62840 1.8-V to 6.5-V, 750-mA, 60-nA IQ Step-Down Converter Datasheet (SLVSEC6D)*, 2022.
6. Sensirion, *Datasheet SHT4x Smart Gadget / 4th Generation Relative Humidity and Temperature Sensor*, Version 6, 2023.
7. Semtech Corporation, *SX1261/2 Long Range, Low Power, sub-GHz RF Transceiver Datasheet (DS.SX1261-2.W.APP)*, Rev. 2.1, 2021.
8. M. Jensen, *Coin Cells and Peak Current Draw*, Texas Instruments White Paper (SWRA349), 2010.
