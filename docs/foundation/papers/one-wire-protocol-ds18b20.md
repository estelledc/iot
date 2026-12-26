---
schema_version: '1.0'
id: one-wire-protocol-ds18b20
title: 1-Wire协议与DS18B20温度传感器实战
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 16
prerequisites:
  - humidity-sensor-capacitive-resistive
  - ntc-thermistor-linearization
tags:
  - 1-Wire
  - DS18B20
  - 温度传感器
  - 单总线
  - CRC
  - 寄生供电
---
# 1-Wire协议与DS18B20温度传感器实战

在粮仓测温电缆、冷链车厢或机柜多点巡检中，往往需要沿着一根十几米长的护套线每隔一米布置一个测温点。如果用模拟 NTC 热敏电阻，20 个测温点就要拉 21 芯线束，长线电阻与接头氧化还会把阻值漂移直接叠加进温度读数；如果用 I2C 数字温度计，线缆超过 1 米就会因分布电容超标而挂死，且同型号芯片静态地址最多只够挂 4~8 颗。

Dallas Semiconductor（后并入 Maxim Integrated，现属 Analog Devices）设计的 **1-Wire 单总线协议** 与经典数字温度计 **DS18B20** 把线束压到了物理极限：**最少仅需 1 根开漏数据线（`DQ`）加 1 根公共地线（`GND`）**，即可在同一条总线上挂载数十颗同型号传感器，依靠每颗芯片出厂激光刻录的 **64 位全球唯一 ROM ID** 逐点寻址，并利用脉宽调制时隙（Time Slot）和 CRC-8 校验抵抗长线模拟衰减[1][2]。

---

## 1. 硬件拓扑与寄生供电电流账本

### 1.1 外部三线供电 vs 两线寄生供电电路

DS18B20 只有三个引脚：`GND`、`DQ`（开漏数据脚）与 `VDD`（$3.0\text{–}5.5\text{ V}$）。根据现场线芯数量，支持两种供电接法[1]：

```text
【接法 A：外部三线供电（工业多点/高温场景首选）】
  VCC (3.3 V) ---+-----------------------------------+
                 |                                   |
               [4.7k]                               VDD
                 |                                   |
  MCU GPIO ------+------------------- DQ ----------- DQ   (DS18B20 #1 ... #N)
  GND ---------------------------------------------- GND

【接法 B：两线寄生供电（Parasitic Power，省掉远程电源线）】
  VCC (3.3 V) ---+--------+
                 |        | (Source)
               [4.7k]   [PMOS 强上拉管] <-- Gate 接 MCU 另一控制脚 (转换期间导通!)
                 |        | (Drain)
  MCU GPIO ------+--------+---------- DQ ----------- DQ   (DS18B20: VDD 必须短接 GND!)
  GND ---------------------------------------+------ GND
                                             +------ VDD
```

### 1.2 为什么寄生供电转换期间只靠 $4.7\text{ k}\Omega$ 必败（压降手算）

在两线寄生供电模式下，DS18B20 内部通过单向整流二极管从 `DQ` 高电平向片内约 **$C_{\text{CPP}} \approx 800\text{ pF}$** 的储能电容充电；当总线在 $60\text{ }\mu\text{s}$ 读写时隙内短暂拉低时，芯片内部逻辑消耗仅约 $I_{\text{L}} \approx 5\text{ }\mu\text{A}$，储能电容电压跌落 $\Delta V = \frac{I_{\text{L}} \cdot \Delta t}{C_{\text{CPP}}} = \frac{5\text{ }\mu\text{A} \times 60\text{ }\mu\text{s}}{800\text{ pF}} = 0.375\text{ V}$，仍足以维持芯片数字状态机不掉电[1]。

然而，一旦主机发出温度转换命令 `Convert T (0x44)` 或写入 EEPROM 命令 `Copy Scratchpad (0x48)`，DS18B20 片内高精度 $\Sigma\Delta$ 测温电路全速运转，工作电流瞬间跃升至 **$I_{\text{DDS}} = 1.0\text{–}1.5\text{ mA}$（最长持续 $750\text{ ms}$）**[1]！
如果此时仍只靠外部 $R_p = 4.7\text{ k}\Omega$ 上拉电阻供电（设 $V_{CC} = 3.3\text{ V}$）：

$$V_{\text{DQ}} = V_{CC} - I_{\text{DDS}} \cdot R_p = 3.3\text{ V} - 1.5\text{ mA} \times 4.7\text{ k}\Omega = 3.3\text{ V} - 7.05\text{ V} \implies \text{电压直接坍塌至最低维持电压以下！}$$

DS18B20 要求最低工作电压 $V_{DD,\min} = 3.0\text{ V}$。一旦 `DQ` 跌破 $2.8\text{ V}$，芯片内部发生欠压上电复位（POR），暂存器瞬间变回出厂上电默认值 **`+85.0 °C`（`0x0550`）**！

**硬性工程规则**：
1. 寄生供电必须在主机发完 `0x44` 命令最后一个 bit 后的 **$10\text{ }\mu\text{s}$ 以内**，导通低内阻 PMOS 管将 `DQ` 直接硬拉到 $V_{CC}$（强上拉期间整条总线不可进行任何其他通信）；
2. 当环境温度 **$> +100\text{ }^\circ\text{C}$** 时，芯片内部硅漏电流急剧增大，寄生电容无法撑过通信低电平时隙，**数据手册明确禁止在 $> 100\text{ }^\circ\text{C}$ 环境下使用寄生供电，必须改用外部三线 `VDD` 供电**[1]。

---

## 2. 微秒级脉宽时隙（Time Slot）与关中断死穴

### 2.1 无时钟线的自同步脉宽编码

1-Wire 没有 `SCL` 时钟线。它的每一位（1-bit）传输都由**主机主动拉低 `DQ` 的下降沿**作为时间零点（$t = 0$），靠低电平持续时长编码 `0` 和 `1`（低位在前 **LSB First**，严格对齐 Maxim AN126 标准速率参数）[1][2]：

```text
1. 复位与存在检测 (Reset & Presence):
   DQ: ‾‾\______________________/‾‾‾\______________/‾‾‾‾‾‾‾‾‾‾
         |<--- t_RSTL >=480us ->|   |<-- 60~240us ->|
           主机拉低复位            15~60us后从机拉低应答 (主机在释放后 70us 采样!)

2. 写 0 时隙 (Write-0 Slot, 总长 60~120us, 间隔恢复 t_REC >= 1us):
   DQ: ‾‾\_____________________________________/‾‾‾‾
         |<---------- 拉低 60~120us ---------->|  (从机在下降沿后 15~60us 窗口采样到 0)

3. 写 1 时隙 (Write-1 Slot):
   DQ: ‾‾\____/‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾
         |6us |<---- 释放 >=55us ------------------>|  (15us 前必须升回高电平，从机采样到 1)

4. 读时隙 (Read Slot —— 最严苛的 15us 主机采样死线!):
   DQ: ‾‾\____/‾‾‾(从机发1则高) 或 ___(从机发0则继续拉低)___/‾‾‾‾
         |6us |  ^ 主机必须在下降沿起 15us 内完成采样！(例: 拉低 3~6us + 等待 9us = 第 12~15us 读脚)
```

### 2.2 为什么中断抢占 $15\text{ }\mu\text{s}$ 就会毁掉通信

看上面“写 1”和“读时隙”的精确时间窗口：
- 主机执行 `OW_LOW()` 拉低总线准备发起“读时隙”，计划延时 $4\text{ }\mu\text{s}$ 后释放总线，再延时 $9\text{ }\mu\text{s}$（即 $t = 13\text{ }\mu\text{s}$）读取 GPIO 电平。
- 如果在 `OW_LOW()` 刚执行完的瞬间，RTOS 的 `SysTick`、UART 接收中断或蓝牙协议栈射频中断抢占了 CPU 哪怕 **$20\text{ }\mu\text{s}$**：
    1. 在“写 1”时隙中，`DQ` 被意外多拉低了 $20\text{ }\mu\text{s}$，从机在 $t = 15\text{–}30\text{ }\mu\text{s}$ 采样到低电平，**把主机的 `1` 误判成了 `0`**！
    2. 在“读”时隙中，从机拉低表示的 `0` 只维持到 $t = 15\text{–}60\text{ }\mu\text{s}$ 便释放，主机从中断返回时早已错过 $t \le 15\text{ }\mu\text{s}$ 有效采样窗，**把从机的 `0` 误读成上拉后的 `1`**！

**正确工程做法**：**在每一个独立单比特时隙（约 $65\text{ }\mu\text{s}$）内部用 `__disable_irq()` / `__enable_irq()` 包裹临界区，而在两个 bit 之间的高电平空闲期开中断**！由于 1-Wire 两个 bit 之间的空闲间隔（$t_{\text{REC}}$）只规定了最小值 $\ge 1\text{ }\mu\text{s}$ 而**没有上限（允许无限长暂停）**，这种“逐比特关中断”写法既保证了每个 $65\text{ }\mu\text{s}$ 时隙内零抖动，又把系统全局最大中断响应延迟严格压在 $< 70\text{ }\mu\text{s}$，绝不会像“整帧关中断 $5\text{ ms}$”那样搞挂电机控制或无线协议栈！

---

## 3. 64 位 ROM 寻址、暂存器结构与温度/CRC-8 手算算例

### 3.1 64 位 ROM ID 与多点广播并发转换

每颗 DS18B20 的 64 位 ROM 按字节依次为：`[Byte 0: 家族码 0x28]` + `[Byte 1..6: 48 位唯一序列号]` + `[Byte 7: 前 56 位的 CRC-8]`[1]。主机每次事务必须严格遵循三步走：**① 复位检测存在脉冲 $\to$ ② ROM 寻址命令 $\to$ ③ DS18B20 功能命令**。

- **单总线挂 20 颗传感器的吞吐优化**：12-bit 满分辨率单次测温耗时高达 $t_{\text{CONV}} = 750\text{ ms}$。若逐颗点名启动转换再等待，轮询一圈 20 颗需要 $20 \times 0.75\text{ s} = 15\text{ s}$。正确做法是先发 **`Skip ROM (0xCC)` + `Convert T (0x44)`** 广播命令（外部供电模式下 20 颗同时在后台并行转换），只需统一等待 **一次 $750\text{ ms}$**，随后循环 20 次发送 **`Match ROM (0x55)` + 64-bit ID + `Read Scratchpad (0xBE)`** 逐颗取回 9 字节结果（每颗读取耗时约 $6\text{ ms}$，20 颗总周期从 $15\text{ s}$ 缩减至 **$0.87\text{ s}$**）！

### 3.2 9 字节暂存器（Scratchpad）温度补码与 CRC-8 手算核验

`Read Scratchpad (0xBE)` 返回 9 字节，其中 Byte 0（LSB）与 Byte 1（MSB）组成 **16 位有符号二进制补码**，高 5 位（`Bit 15..11`）全为符号扩展位 `S`，12-bit 分辨率（配置字节 Byte 4 = `0x7F`）下最小步进为 $2^{-4} = 0.0625\text{ }^\circ\text{C/LSB}$[1]：

```text
Byte 1 (MSB): [ S  | S  | S  | S  | S  | 2^6 | 2^5 | 2^4 ]
Byte 0 (LSB): [ 2^3| 2^2| 2^1| 2^0|2^-1|2^-2 |2^-3 |2^-4 ]
```

#### 算例 1：正负温度原始码还原
- **正温**：读回 `Byte 0 = 0x91`、`Byte 1 = 0x01`，合成 `int16_t raw = 0x0191`（高 5 位全 `0`，十进制 $+401$）：

    $$T = 401 \times 0.0625\text{ }^\circ\text{C} = +25.0625\text{ }^\circ\text{C}$$

- **负温**：读回 `Byte 0 = 0x5E`、`Byte 1 = 0xFF`，合成十六进制 `0xFF5E`（高 5 位全 `1`，作为 16 位有符号补码对应十进制 $-(65536 - 65374) = -162$）：

    $$T = -162 \times 0.0625\text{ }^\circ\text{C} = -10.1250\text{ }^\circ\text{C}$$

    *注：若配置为 9/10/11-bit 分辨率（转换时间分别缩短为 $93.75 / 187.5 / 375\text{ ms}$），Byte 0 的低 3/2/1 位在芯片内未定义，解码前必须按分辨率用掩码清零低位！*

#### 算例 2：Byte 8 的 CRC-8（$x^8 + x^5 + x^4 + 1$）校验验证
长线上只要有一次电磁脉冲干扰使 `DQ` 多出一个毛刺，读回的温度就可能跳变几十度；而总线彻底断路时上拉电阻会让主机读回全 `0xFF`（若不校验 CRC，会被误算成 `-0.0625 °C`！）。
1-Wire CRC-8 生成多项式为 $G(x) = x^8 + x^5 + x^4 + 1$（LSB-first 反射异或掩码为 **`0x8C`**，初始值 `0x00`）。
以刚上电读取 $+25.0625\text{ }^\circ\text{C}$ 时的真实 8 字节暂存器 `91 01 4B 46 7F FF 0C 10` 为例，代入反射移位算法所得 CRC-8 精确等于 **`0x70`**；且当总线断线读回 9 字节全 `0xFF` 时，前 8 字节 `FF FF FF FF FF FF FF FF` 算出的 CRC 为 `0x35 != 0xFF`（仅全 `0x00` 时 CRC 为 `0x00`，需额外判断前 8 字节不全为 `0x00` 即可拦截短路对地故障）！

---

## 4. Cortex-M DWT 硬件周期级驱动参考实现

以下代码基于 Cortex-M `DWT->CYCCNT` 硬件时钟周期计数器实现亚微秒精度时序，并在每个单比特时隙内执行最小粒度关中断保护：

```c
#include "stm32f4xx_hal.h"

/* DQ 引脚必须初始化为 GPIO_MODE_OUTPUT_OD (开漏输出)，无需来回切换输入/输出方向寄存器！ */
#define OW_PORT     GPIOA
#define OW_PIN      GPIO_PIN_1
#define OW_LOW()    (OW_PORT->BSRR = (uint32_t)OW_PIN << 16U)
#define OW_REL()    (OW_PORT->BSRR = OW_PIN)                  /* 开漏置 1 即释放总线高阻 */
#define OW_READ()   ((OW_PORT->IDR & OW_PIN) ? 1U : 0U)

static inline void ow_delay_us(uint32_t us) {
    uint32_t start = DWT->CYCCNT;
    uint32_t ticks = us * (SystemCoreClock / 1000000U);
    while ((DWT->CYCCNT - start) < ticks) { __NOP(); }
}

/* 单比特写时隙：临界区仅锁 ~65 us，时隙间完全放开中断 */
static void ow_write_bit(uint8_t bit) {
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    if (bit) {
        OW_LOW();
        ow_delay_us(6);    /* t_LOW1: 1~15 us 规范窗口中心 */
        OW_REL();
        __set_PRIMASK(primask);
        ow_delay_us(64);   /* 释放后无需关中断，满足总时隙 >=60 us + 恢复时间 */
    } else {
        OW_LOW();
        ow_delay_us(60);   /* t_LOW0: 60~120 us */
        OW_REL();
        __set_PRIMASK(primask);
        ow_delay_us(10);
    }
}

/* 单比特读时隙：严格在下降沿起第 13 us 采样（远早于 15 us 死线） */
static uint8_t ow_read_bit(void) {
    uint8_t bit;
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    OW_LOW();
    ow_delay_us(4);        /* 拉低发起时隙 (>1 us) */
    OW_REL();
    ow_delay_us(9);        /* 4 + 9 = 13 us <= 15 us 最大有效窗口！ */
    bit = OW_READ();
    __set_PRIMASK(primask);
    ow_delay_us(55);       /* 等待从机释放并补足 60 us 时隙与恢复间隔 */
    return bit;
}

uint8_t ow_crc8(const uint8_t *data, uint8_t len) {
    uint8_t crc = 0x00;
    for (uint8_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (uint8_t b = 0; b < 8; b++) {
            crc = (crc & 0x01U) ? ((crc >> 1) ^ 0x8CU) : (crc >> 1);
        }
    }
    return crc;
}
```

---

## 5. 失效边界与长线组网红线

1. **读回恒定 `+85.0 °C`（`0x0550`）与 `-0.0625 °C` 的排障定位**：
    - 读回 `+85.0 °C` **且 CRC-8 校验竟然通过**！这不是传感器坏了，而是 `0x0550` 正是 DS18B20 芯片上电复位后暂存器里的合法出厂初值——说明要么主机没发 `0x44` 就直接去读了，要么转换等待时间不足 $750\text{ ms}$，要么寄生供电期间缺强上拉导致芯片转换中途欠压重启回了初值[1]。
    - 读回全 `0x00`（总线对地短路）时 `ow_crc8` 也会算出 `0x00 == buf[8]`，因此驱动代码必须加一行 **`(buf[4] & 0x9FU) == 0x1FU`（核验配置字节固定保留位 `0xx11111b`）**，才能 100% 拦截对地短路假帧！
2. **长线星形拓扑反射与 RC 边沿坍塌（Maxim AN148）**：当线缆超过 $20\text{–}30\text{ m}$ 时（如 CAT5 网线分布电容约 $52\text{ pF/m}$，$50\text{ m}$ 即达 $2600\text{ pF}$！），若用 $4.7\text{ k}\Omega$ 上拉，仅 RC 上升时间 $0.8473 \times 4700 \times 2.6\text{ nF} \approx 10.4\text{ }\mu\text{s}$，主机在读时隙释放总线后第 $13\text{ }\mu\text{s}$ 采样时电压才刚爬过阈值边缘，极易把 `1` 误读成 `0`！根据 Maxim AN148 长线组网准则[3]：
    - 严禁从同一接线盒向四面八方拉出等长分支的**星形拓扑（Stub 阻抗失配反射会劈裂下降沿触发假时隙）**，必须走**手拉手菊花链主干（主干分支引线 $< 3\text{ m}$）**；
    - 超过 $30\text{ m}$ 必须采用外部三线供电（CAT5 一对双绞走 `DQ + GND`，另一对走 `VDD + GND`），上拉电阻降至 **$1.0\text{–}2.2\text{ k}\Omega$**（主控端串联 $100\text{ }\Omega$ 阻尼电阻防振铃），超过 $60\text{–}100\text{ m}$ 应改用带动态斜率控制与有源上拉的专用 I2C-to-1-Wire 桥接芯片 **DS2482-100 / DS2484**[4]。
3. **市售假冒/兼容克隆芯片差异**：市场上低价流通的大量非原厂 DS18B20 克隆品，有的不支持寄生供电，有的配置寄存器固定锁死在 12-bit 无法改写，甚至转换时间超过 $800\text{ ms}$。工业量产设计应从正规授权渠道采购或改用带标准 I2C/RS-485 隔离前端的数字测温方案。

---

## 参考文献

1. Analog Devices / Maxim Integrated, *DS18B20 Programmable Resolution 1-Wire Digital Thermometer*, Datasheet 19-7487, Rev. 6, Jul. 2019.
2. Maxim Integrated, *1-Wire Communication Through Software*, Application Note AN126, May 2002.
3. Maxim Integrated, *Guidelines for Reliable Long Line 1-Wire Networks*, Application Note AN148, Sep. 2008.
4. Analog Devices / Maxim Integrated, *DS2484 Single-Channel 1-Wire Master with Adjustable Timing and Sleep Mode*, Datasheet 19-6091, Rev. 3, 2015.
