---
schema_version: '1.0'
id: uart-rs232-rs485-comparison
title: UART与RS-232/RS-485物理层对比
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites:
  - i2c-vs-spi-selection-guide
  - modbus-rtu-tcp-industrial-iot
tags:
  - UART
  - RS-232
  - RS-485
  - 串口
  - 差分信号
  - 工业总线
  - IoT
---
# UART与RS-232/RS-485物理层对比

嵌入式现场最常见的两类串口事故，一是把“UART 帧格式”和“RS-232 / RS-485 物理层电平”混为一谈，直接拿外部设备 DB9 口的 $\pm 12\text{ V}$ RS-232 信号硬捅进 MCU $3.3\text{ V}$ GPIO 引脚当场击穿芯片；二是在几百米工业 Modbus RS-485 总线上照搬网上的 $5\text{ V}$ 偏置电阻阻值去接 $3.3\text{ V}$ 收发器、或者在软件里看着 `TXE`（发送数据寄存器空）标志就急着拉低 `DE` 方向引脚，导致每帧最后一个 CRC 校验字节被拦腰斩断、通信时通时断。

清晰切分职责边界：**UART 是数据链路层的异步起止式比特成帧器**（只管发 0/1 时序，不管用几伏电压传）；**TTL、TIA/EIA-232-F 与 TIA/EIA-485-A 则是物理层电气标准**（决定信号走单端还是平衡差分、抗多大共模地电位差、能挂多少节点跑多远）。本文严格推导 UART 异步波特率累积时钟容差上限、手算双端 $120\text{ }\Omega$ 匹配下的 $3.3\text{ V}/5\text{ V}$ RS-485 外部失效保护偏置电阻网络，并给出防末字节截断的嵌入式驱动与长线浪涌隔离边界。

---

## 1. UART 异步成帧时序与累积波特率时钟容差推导

### 1.1 起止式异步帧与 $16\times$ 过采样恢复机制

UART 没有随路时钟线（`SCLK`），空闲线保持逻辑高电平（Mark，`1`）。发送端以一个固定低电平**起始位（Start Bit，`0`）**的下降沿作为整帧的时间同步锚点，随后依次移出 $5\sim 8$ 位数据（LSB 低位在前）、可选的奇/偶校验位（Parity Bit），最后以 $1\sim 2$ 位高电平**停止位（Stop Bit，`1`）**强行拉开帧间边沿，确保下一帧起始位必定产生清晰下降沿：

```text
  空闲(1) | Start |  D0  |  D1  |  D2  |  D3  |  D4  |  D5  |  D6  |  D7  |Parity| Stop | 空闲
  --------+       +------+------+------+------+------+------+------+------+------+------+------
          |___0___|__b0__|__b1__|__b2__|__b3__|__b4__|__b5__|__b6__|__b7__|__P___|  1
          ^                                                                         ^
      t = 0 (检测到下降沿同步清零计数器)                            t = 10.5 * T_RX (采样停止位中心!)
```

现代 MCU（如 STM32 USART）接收器内部以目标波特率 $16$ 倍的采样时钟（$f_{\text{oversamp}} = 16 \cdot f_{\text{baud}}$）扫描 `RX` 引脚：捕获到下降沿后，连续在第 $8, 9, 10$ 个细分时钟做三取二多数表决确认不是毛刺，随后每隔 $16$ 个细分时钟在每个比特眼图的正中央采样一次。

### 1.2 为什么单侧时钟频偏必须严控在 $\pm 1.8\%\sim \pm 2.0\%$ 以内

设发送端实际位周期为 $T_{\text{TX}}$，接收端本地位周期为 $T_{\text{RX}} = T_{\text{TX}}(1 \pm \varepsilon_{\text{total}})$，其中 $\varepsilon_{\text{total}} = \lvert \varepsilon_{\text{TX}} \rvert + \lvert \varepsilon_{\text{RX}} \rvert$ 为收发两端时钟相对频偏绝对值之和。
由于**每一帧只在起始位下降沿重新对齐一次相位**，频偏会在帧内逐位线性累积，到最后一拍**停止位（Stop Bit）**采样点处累积时间偏差达到峰值！对工业 Modbus RTU 标准规定的 **11 位帧（8E1：1 起始 + 8 数据 + 1 偶校验 + 1 停止）**，停止位理论中心位于起始下降沿之后的 **$N_{\text{center}} = 10.5$ 个接收位周期**处（8N1 帧则为 $9.5$ 个位周期）。

不发生帧错误（Framing Error）与位错位的硬物理条件是：**停止位采样时刻不能滑出该比特半周期窗口 $\pm 0.5 T_{\text{TX}}$**，同时必须扣除三项固有硬件损耗：
1. **$16\times$ 过采样检测起始下降沿的初始量化抖动**：最大滞后 $\Delta t_{\text{quant}} = \frac{1}{16} T_{\text{TX}} = 0.0625 T_{\text{TX}}$；
2. **三点多数表决窗口半宽**：占 $\frac{1}{16} T_{\text{TX}} = 0.0625 T_{\text{TX}}$；
3. **RS-232/RS-485 收发器与长电缆上升/下降沿不对称引起的脉宽畸变（Pulse-Width Distortion / Skew）**：保守计入 $\Delta t_{\text{skew}} \approx 0.05 T_{\text{TX}}$。

代入 $10.5$ 位累积偏移不等式：

$$
10.5 \cdot \varepsilon_{\text{total}} \cdot T_{\text{TX}} < \left(0.5 - 0.0625 - 0.0625 - 0.05\right) T_{\text{TX}} = 0.325 \, T_{\text{TX}}
$$

$$
\varepsilon_{\text{total}} = \lvert \varepsilon_{\text{TX}} \rvert + \lvert \varepsilon_{\text{RX}} \rvert < \frac{0.325}{10.5} = \mathbf{3.10\%}
$$

（即便忽略脉宽畸变与表决半宽，仅算 $16\times$ 量化，11 位帧极限总容差也只有 $\frac{0.5 - 0.0625}{10.5} = 4.17\%$；理想无限采样极限为 $\frac{0.5}{10.5} = 4.76\%$。）
将 $3.10\%\sim 4.0\%$ 的总预算平分给收发两端，**每一台设备的波特率综合误差（含晶振温漂 + MCU 波特率分频器整数/小数舍入误差）必须控制在 $\pm 1.5\%\sim \pm 2.0\%$ 以内**！
- **真实翻车现场**：为省 $0.1\text{ USD}$ 晶振成本，启用廉价 MCU 片内未校准 RC 振荡器（常温出厂 $\pm 1\%$，但在户外 $-40^\circ\text{C}$ 严寒或 $+85^\circ\text{C}$ 暴晒下漂移至 **$\pm 3.5\%\sim \pm 5\%$**），加上 MCU 主频分频凑 $115\,200\text{ bps}$ 时的 $+0.8\%$ 分频余数误差——夏天实验室测一万帧零丢包，冬天装到北方室外电表箱里立刻大面积报 `UART Framing Error` 乱码！凡跨温区异步串口节点，建议使用外部石英晶振（$\pm 20\sim 50\text{ ppm} = \pm 0.005\%$）或全温区工厂修调至 $\le \pm 1.0\%$ 的高精度时钟源。

---

## 2. TTL、TIA/EIA-232-F 与 TIA/EIA-485-A 物理层定量对比

| 电气与拓扑指标 | 板级 CMOS/TTL UART | TIA/EIA-232-F（RS-232） | TIA/EIA-485-A（RS-485） |
| :--- | :--- | :--- | :--- |
| 信号传输方式 | 单端（参考板内 GND） | 单端负逻辑（参考公共 GND 线） | **平衡双绞线差分（$V_{\text{AB}} = V_A - V_B$）** |
| 驱动输出摆幅（带载） | $0\text{ V}$ / $3.3\text{ V}$（或 $5\text{ V}$） | 逻辑 `1`：$-5\sim -15\text{ V}$；逻辑 `0`：$+5\sim +15\text{ V}$ | $\lvert V_{\text{AB}} \rvert \ge 1.5\text{ V}$（驱动 $54\text{ }\Omega$ 双终端满载） |
| 接收判决门限 | $< 0.3 V_{\text{DD}}$ 为 `0`；$> 0.7 V_{\text{DD}}$ 为 `1` | $> +3\text{ V}$ 判逻辑 `0`；$< -3\text{ V}$ 判逻辑 `1` | $V_A - V_B \ge +200\text{ mV}$ 判 `1`；$\le -200\text{ mV}$ 判 `0`（注：TIA 标准定义 B 负 A 正为 Mark/1，注意部分芯片厂商 A/B 命名反置！） |
| 允许共模电压范围 $V_{\text{CM}}$ | $-0.3\text{ V}\sim V_{\text{DD}}+0.3\text{ V}$ | 依赖地线压降（容忍约 $\pm 2\text{ V}$） | **$-7.0\text{ V}\sim +12.0\text{ V}$** |
| 总线拓扑与最大负载数 | 点对点（1 发 1 收） | 点对点全双工（1 发 1 收） | 多点线性菊花链：**32 个单位负载（UL）**（1/8 UL 芯片支持 **256 节点**） |
| 最高速率 / 最远距离 | 板内 $< 0.5\text{ m}$（数 $\text{Mbps}$） | 标准限电缆电容 $\le 2500\text{ pF}$（$19.2\text{ kbps}$ 下约 $15\text{ m}$） | **$10\text{ Mbps}\text{ @ }12\text{ m}$** 至 **$100\text{ kbps}\text{ @ }1200\text{ m}$** |

*注：务必警惕 RS-485 业界历史悠久的 **A/B 极性命名乌龙**——TIA/EIA-485-A 官方标准把反相端定义为 `A`、同相端定义为 `B`；但以 Maxim MAX485、TI SN75176 为代表的绝大多数芯片厂商数据手册均把**同相端（空闲偏高线，`D+`）标为 `A`、反相端（空闲偏低线，`D-`）标为 `B`**（空闲 Mark 逻辑 `1` 时 $V_A - V_B > +200\text{ mV}$，对应 `RO = HIGH`）。跨厂商对接时一律按 **`D+ / Non-Inverting` 对 `D+`、`D- / Inverting` 对 `D-`** 核对！*

---

## 3. RS-485 终端匹配与外部失效保护（Failsafe）偏置网络手算算例

### 3.1 为什么 $120\text{ }\Omega$ 只能接在主干首尾两端，以及分支桩线（Stub）极限

工业屏蔽双绞线（如 Belden 9841 / RVSP $2\times 0.75\text{ mm}^2$）的高频分布电感与分布电容决定了其特征阻抗 $Z_0 = \sqrt{L' / C'} \approx \mathbf{120\text{ }\Omega}$。当信号边沿传输时间大于收发器上升时间 $t_r$ 的 $1/6$ 时，未端接的开路末端反射系数 $\Gamma = \frac{\infty - Z_0}{\infty + Z_0} = +1$，反射波叠加造成严重过冲振铃误翻转。
- 必须在**菊花链物理最远的首、尾两个端点各跨接一颗 $R_T = 120\text{ }\Omega$ 电阻**（直流并联等效 $60\text{ }\Omega$），严禁在中间每一个从机节点都焊上 $120\text{ }\Omega$（若 10 个节点都焊 $120\text{ }\Omega$，总线负载跌至 $12\text{ }\Omega$，远低于 RS-485 驱动器最小额定负载 $54\text{ }\Omega$，输出摆幅崩溃且芯片过热保护！）。
- 从主干 T 型引出到各从机电路板的分支短线（Stub）最大允许长度为 $L_{\text{stub, max}} = \frac{t_r \cdot v_p}{10}$（电磁波在双绞线中波速 $v_p \approx 0.66 c \approx 2.0 \times 10^8\text{ m/s}$）：对于摆率未限制的 $10\text{ Mbps}$ 高速收发器（$t_r = 15\text{ ns}$），**分支线不得超过 $0.30\text{ m}$**；改用限摆率（Slew-Rate Limited，如 $250\text{ kbps}$ 的 MAX487 / THVD1410，$t_r \approx 300\text{ ns}$）可将允许分支放宽至 $6.0\text{ m}$，大幅提升车间布线容错度。

### 3.2 不跳步手算算例：为什么照抄 $5\text{ V}$ 系统的 $560\text{ }\Omega$ 偏置电阻在 $3.3\text{ V}$ 总线上必失效！

半双工 RS-485 总线在所有节点都释放发送器（`DE = 0`）的帧间空闲期，总线上没有任何主动驱动源，双端 $120\text{ }\Omega$ 终端电阻会把差分电压拉到 **$V_{\text{AB}} = 0\text{ V}$**——恰好掉进传统收发器 $[-200\text{ mV},\; +200\text{ mV}]$ 的**不确定死区**！外界稍微耦合 $30\text{ mV}$ 变频器噪声，接收器输出 `RO` 就会疯狂翻转吐出满屏 `0x00 / 0xFF` 垃圾字节，把 MCU 中断彻底淹死。

外部失效保护（External Failsafe Biasing，参见 TI SLLA272D）在主机端用上拉电阻 $R_{\text{pull}}$ 将 `A` 拉向 $V_{\text{CC}}$，用下拉电阻 $R_{\text{pull}}$ 将 `B` 拉向 $\text{GND}$：

```text
  V_CC (3.3 V 或 5.0 V)
   |
  [R_pull]  (主机单点偏置上拉)
   |
   +-------> 总线 A (D+) ========[ 首端 120 Ohm || 32 UL 输入阻抗 || 末端 120 Ohm ]========
                                                    |
                                               [ R_eq = 51.7 Ohm ]
                                                    |
   +-------> 总线 B (D-) ==================================================================
   |
  [R_pull]  (主机单点偏置下拉)
   |
  GND
```

**逐步严谨核算**：
1. **计算满载总线的真实等效差分并联电阻 $R_{\text{eq}}$**：
    - 首尾两颗 $120\text{ }\Omega$ 终端电阻并联：$R_{T,\text{total}} = 120 \parallel 120 = 60.0\text{ }\Omega$；
    - 标准 1 单位负载（1 UL）定义为共模输入阻抗 $\ge 12\text{ k}\Omega$，满挂 $32\text{ UL}$ 节点时并联输入阻抗为 $R_{\text{in, 32UL}} = \frac{12\,000\text{ }\Omega}{32} = 375.0\text{ }\Omega$；
    - 总差分负载等效电阻：

        $$
        R_{\text{eq}} = 60.0\text{ }\Omega \parallel 375.0\text{ }\Omega = \frac{60 \times 375}{60 + 375} = \mathbf{51.72\text{ }\Omega}
        $$

2. **检验网上照抄的 $R_{\text{pull}} = 560\text{ }\Omega$ 接入 $3.3\text{ V} \pm 5\%$（最低 $V_{\text{CC, min}} = 3.135\text{ V}$）系统会发生什么**：

    $$
    V_{\text{AB, idle}} = V_{\text{CC, min}} \cdot \frac{R_{\text{eq}}}{2 R_{\text{pull}} + R_{\text{eq}}} = 3.135\text{ V} \times \frac{51.72}{2 \times 560 + 51.72} = 3.135 \times \frac{51.72}{1171.72} = \mathbf{138.4\text{ mV}} < 200\text{ mV}!
    $$

    **算例铁证**：$138.4\text{ mV}$ 根本越不过 $+200\text{ mV}$ 门限，偏置彻底失效！
3. **反推 $3.3\text{ V}$ 系统达标所需的 $R_{\text{pull}}$ 及驱动过载检查**：
    为留出 $50\text{ mV}$ 抗噪裕量，要求 $V_{\text{AB, idle}} \ge 250\text{ mV}$：

    $$
    \frac{51.72}{2 R_{\text{pull}} + 51.72} \ge \frac{0.250}{3.135} = 0.07974 \implies 2 R_{\text{pull}} \le \frac{51.72}{0.07974} - 51.72 = 596.9\text{ }\Omega \implies R_{\text{pull}} \le \mathbf{298\text{ }\Omega}
    $$

    若选 $R_{\text{pull}} = 270\text{ }\Omega$：一方面空闲静态白白烧掉 $\frac{3.3\text{ V}}{591.7\text{ }\Omega} = 5.58\text{ mA}$ 电流；另一方面 $2 R_{\text{pull}} = 540\text{ }\Omega$ 并联在 $51.72\text{ }\Omega$ 上使总负载进一步跌至 **$47.2\text{ }\Omega < 54\text{ }\Omega$**（已经突破 TIA/EIA-485-A 规定的驱动器最重负载底线 $54\text{ }\Omega$！）。
4. **现代工业最优解：选用内置真失效保护（Internal True-Failsafe）收发器**：
    现代收发器（如 TI **THVD1450 / SN65HVD72**、ADI **ADM3485E**）将接收器判决门限非对称平移至 **$-200\text{ mV}\sim -50\text{ mV}$**（只要 $V_{\text{AB}} \ge -50\text{ mV}$，包括终端短接的 $0\text{ V}$ 态，芯片硬件确保输出确定逻辑 `1`）！再搭配 $1/8\text{ UL}$（输入阻抗 $96\text{ k}\Omega$），只需极轻的 $1.5\sim 4.7\text{ k}\Omega$ 弱偏置（甚至完全省去偏置电阻）即可在开路、短路、空闲三种状态下 $100\%$ 免疫乱码。

---

## 4. 半双工 `DE` 转向截断 Bug 修复与地环路隔离边界

### 4.1 经典固件 Bug：误判 `TXE` 提前拉低 `DE` 斩断末尾 CRC 字节

UART 发送器内部是**双缓冲流水线**：数据寄存器（`TDR`）$\to$ 10 位移位寄存器（`Shift Register`）。当软件把最后一字节写入 `TDR` 时，`TDR` 立刻把字节腾挪进移位寄存器并置位 **`TXE`（Transmit Data Register Empty）**——但此时**最后这个字节的 10 个比特才刚刚准备往引脚上移第一位**！在 $9600\text{ bps}$ 下移完这 10 位还要整整 **$1.04\text{ ms}$**。若在 `TXE` 中断里立刻把 RS-485 `DE` 引脚拉低关断驱动器，最后一字节被当场腰斩，Modbus CRC16 校验永远失败！

**正确 C 固件实现（必须等待移位寄存器彻底排空的 `TC` 传输完成标志，或启用 STM32 硬件自动 `DE` 控制 `USART_CR3_DEM`）**：

```c
#include <stdint.h>

/* 寄存器位掩码示意 (以 STM32 USART ISR 寄存器为例) */
#define UART_ISR_TXE   (1UL << 7)  /* 发送数据寄存器空 (仅可填下一字节, 移位未完!) */
#define UART_ISR_TC    (1UL << 6)  /* 传输彻底完成 (最后一个停止位已移出引脚!) */
#define UART_ICR_TCCF  (1UL << 6)  /* 写 1 清除 TC 标志 */

extern volatile uint32_t * const USART_ISR;
extern volatile uint32_t * const USART_ICR;
extern volatile uint32_t * const USART_TDR;
extern void rs485_set_de(int enable);
extern void delay_us(uint32_t us);

void rs485_send_frame_blocking(const uint8_t *frame, uint16_t len) {
    if (len == 0u) {
        return;
    }

    /* 1. 拉高 DE 切入发送态, 留 2~5 us 驱动器开启建立余量 */
    rs485_set_de(1);
    delay_us(3);

    /* 2. 先清除历史 TC 标志 */
    *USART_ICR = UART_ICR_TCCF;

    /* 3. 按 TXE 流水填装全部字节 */
    for (uint16_t i = 0; i < len; i++) {
        while ((*USART_ISR & UART_ISR_TXE) == 0u) {
            /* 等待 TDR 空 */
        }
        *USART_TDR = frame[i];
    }

    /* 4. 关键! 必须死等 TC=1 (最后一字节的停止位已完整发到总线上) */
    while ((*USART_ISR & UART_ISR_TC) == 0u) {
        /* 等待移位寄存器排空 */
    }

    /* 5. 立即释放总线切回接收态, 防止从机快速应答首字节冲突 */
    rs485_set_de(0);
}
```

### 4.2 工业现场失效边界

1. **跨厂房地电位差（GPD）击穿 $-7\text{ V}\sim +12\text{ V}$ 共模极限**：大功率变频电机启动或雷击泄放时，相距 $300\text{ m}$ 的两个配电箱保护地（PE）之间常出现数十伏甚至上百伏的瞬态地电位差！
    - 若只拉 A、B 两根线不拉信号参考地，远端对本地共模电压直接越过 $+12\text{ V}$ 烧毁收发器；
    - 若直接用粗铜线把两端本地 `GND` 硬连在一起，数安培的工频地环路电流会顺着你的串口地线狂流烧焦 PCB 铜箔！
    - **唯一工程正解**：跨建筑或 $> 50\text{ m}$ 工业 RS-485 节点必须采用**电气隔离 RS-485 收发器**（如 TI ISO1410 / ADI ADM2483，搭配隔离 $5\text{ V}$ 微型 DC-DC 模块 B0505S），让总线侧浮动地 `GND_ISO` 通过第三根参考导线（串联 $100\text{ }\Omega / 0.5\text{ W}$ 限流电阻防地环路大电流）互连，将上千伏地电位差挡在 $2.5\sim 5\text{ kV}_{\text{RMS}}$ 二氧化硅/聚酰亚胺隔离栅之外；同时在 A/B 对 `GND_ISO` 布置非对称 **SM712 专用 RS-485 TVS 管**（精确钳位 $-7\text{ V} / +12\text{ V}$）加自恢复保险丝/TBU 抵御 IEC 61000-4-5 浪涌。
2. **单节点死机锁死 `DE = HIGH` 瘫痪整条总线（Babbling Idiot）**：总线上任意一台从机若软件跑飞把 `DE` 死死拉高，整条 128 节点总线全部失联。高可靠从机应在 `DE` 引脚前串接由 `TXD` 边沿单稳态重触发的硬件超时门（若 `DE` 持续为高且 `TXD` 超过 $20\text{ ms}$ 无翻转则硬件强制切断 `DE`），或采用免方向控制的自动流向收发器（如 THVD1406）。

---

## 参考文献

1. Telecommunications Industry Association (TIA). *TIA/EIA-485-A: Electrical Characteristics of Generators and Receivers for Use in Balanced Digital Multipoint Systems*, 1998; *TIA/EIA-232-F: Interface Between Data Terminal Equipment and Data Circuit-Terminating Equipment Employing Serial Binary Data Interchange*, 1997.
2. Kugelstadt, T. *The RS-485 Design Guide*, Texas Instruments Application Report SLLA272D, 2021; *Failsafe Biasing of Differential Buses*, TI Application Report SLYT324, 2009.
3. Marais, H. *RS-485/RS-422 Circuit Implementation Guide*, Analog Devices Application Note AN-960, 2008.
4. Modbus Organization. *MODBUS over Serial Line Specification and Implementation Guide V1.02*, 2006.
5. Texas Instruments. *THVD1450 5-V RS-485 Transceiver with +/-18-kV IEC ESD Protection Datasheet* (SLLSF85D), 2021; STMicroelectronics *RM0090 STM32F405/415/407/417 Reference Manual* (Section 30: USART), Rev. 20, 2023.
