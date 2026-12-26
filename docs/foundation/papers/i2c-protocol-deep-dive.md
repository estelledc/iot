---
schema_version: '1.0'
id: i2c-protocol-deep-dive
title: I2C总线协议深度解析：地址/时序/仲裁
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites:
  - i2c-vs-spi-selection-guide
tags:
  - I2C
  - 开漏
  - 仲裁
  - 时钟拉伸
  - 嵌入式总线
  - NXP
  - 上拉电阻
---
# I2C总线协议深度解析：地址/时序/仲裁

一块传感器节点板往往同时挂载温湿度计、气压计、实时时钟（RTC）、EEPROM 和电源管理芯片（PMIC）。如果每个外设都独占一组点对点串口或独立片选线，MCU 的几十个 GPIO 很快耗尽，双面板走线也会陷入交叉死局。I2C（Inter-Integrated Circuit，由 Philips 于 1982 年提出，现由 NXP UM10204 规范维护）只用**串行数据线（SDA）**与**串行时钟线（SCL）**两根信号线，在同一总线上实现多从机寻址、字节级硬件应答与多主机无损仲裁[1]。

代价直接落在物理层上：为了防止多个芯片同时驱动总线造成电源对地短路，I2C 放弃了推挽输出，改用**开漏（Open-Drain）下拉 + 外部电阻上拉**。这一个电路选择，决定了 I2C 的上升沿速度上限、上拉电阻计算公式、多主机仲裁规则以及“从机卡死 SDA”的总线死锁故障。

---

## 1. 物理层：开漏“线与”电路与上拉电阻上下界推导

### 1.1 为什么必须用开漏结构

所有挂载在 I2C 总线上的主从设备，其 SDA 与 SCL 引脚内部均只保留下拉 NMOS 管（或 NPN 集电极开路管），砍掉了上拉 PMOS 管：

```text
VDD (3.3 V / 1.8 V)
  |           |
 [Rp]        [Rp]          <-- 外部上拉电阻（决定高电平充电速度）
  |           |
  +-----------+--------------- SCL (串行时钟线，双向：主机发时钟，从机可拉低拉伸)
  |
  +--------------------------- SDA (串行数据线，双向：地址 / 数据 / ACK)
  |           |
+-+--+     +--+--+
|NMOS|     |NMOS|          <-- 芯片内部仅能导通拉低（输出 0）或关断高阻（释放为 1）
+-+--+     +--+--+
  |           |
 GND         GND
 (Master)    (Slave 1 ... N)
```

只要总线上**任意一颗芯片**导通内部 NMOS，总线电平就被拉低为逻辑 `0`；只有**所有芯片同时关断 NMOS**，总线才由上拉电阻 $R_p$ 对总线总寄生电容 $C_b$ 充电升至逻辑 `1`。这种天然的**“线与（Wired-AND）”**逻辑同时解决了三个硬件难题：

1. **杜绝推挽冲突短路**：若采用推挽输出，主机输出高电平（PMOS 导通接 $V_{DD}$）而从机同时回传低电平 ACK（NMOS 导通接 GND），会形成毫安至数十毫安的低阻直通电流；开漏结构下任何时刻只有下拉通路，绝无电源对地短路。
2. **零硬件开销实现多主仲裁与时钟同步**：任何节点只要检测到“自己释放了总线，但总线仍为低电平”，就立刻知道有其他节点正在主导低电平。
3. **跨电压域电平兼容**：只要器件引脚耐压允许，1.8 V 与 3.3 V 逻辑可通过双 NMOS 电平转换器（如 BSS138 双向电路）无缝桥接。

### 1.2 上拉电阻 $R_p$ 精确上下界公式与手算算例

工程现场最常见的错误是不看走线电容和速率，无脑焊两颗 $4.7\text{ k}\Omega$ 电阻。根据 NXP UM10204 第 7 章与 TI 应用笔记 SLVA689，$R_p$ 受到**低电平灌电流能力（决定下界 $R_{p,\min}$）**与**RC 上升时间上限（决定上界 $R_{p,\max}$）**的双重夹逼[1][2]：

1. **最小阻值下界 $R_{p,\min}$（防止低电平拉不下去）**
    当某个器件导通 NMOS 拉低总线时，流过 $R_p$ 的电流全部灌入该引脚。为保证总线低电平不超过规范规定的最大低电平输出阈值 $V_{OL,\max}$（$V_{DD} > 2\text{ V}$ 标准/快速模式下，$I_{OL} = 3\text{ mA}$ 时要求 $V_{OL,\max} = 0.4\text{ V}$）：

    $$R_{p,\min} = \frac{V_{DD} - V_{OL,\max}}{I_{OL}}$$

    若 $R_p < R_{p,\min}$，下拉 NMOS 压降抬升超过 $0.4\text{ V}$，后级接收器面临逻辑 `0` 识别裕量不足的风险。

2. **最大阻值上界 $R_{p,\max}$（防止上升沿过缓违例）**
    当所有 NMOS 关断时，$R_p$ 对总线总电容 $C_b$（包含走线电容、过孔电容与所有挂载芯片引脚输入电容 $C_i$ 之和）按指数规律充电：

    $$V(t) = V_{DD}\left(1 - e^{-\frac{t}{R_p C_b}}\right)$$

    NXP UM10204 定义 CMOS 输入低阈值上限 $V_{IL,\max} = 0.3 V_{DD}$、高阈值下限 $V_{IH,\min} = 0.7 V_{DD}$，信号上升时间 $t_r$ 定义为电压从 $0.3 V_{DD}$ 爬升到 $0.7 V_{DD}$ 所需时间：
    - 到达 $0.3 V_{DD}$ 的时刻：$1 - e^{-t_1/(R_p C_b)} = 0.3 \implies t_1 = -R_p C_b \ln(0.7) \approx 0.3567 R_p C_b$
    - 到达 $0.7 V_{DD}$ 的时刻：$1 - e^{-t_2/(R_p C_b)} = 0.7 \implies t_2 = -R_p C_b \ln(0.3) \approx 1.2040 R_p C_b$
    两者相减得到上升时间解析式：

    $$t_r = t_2 - t_1 = R_p C_b \ln\left(\frac{0.7}{0.3}\right) \approx 0.8473 \cdot R_p \cdot C_b \implies R_{p,\max} = \frac{t_{r,\max}}{0.8473 \cdot C_b}$$

#### 不跳步手算算例（$3.3\text{ V}$ 系统、$C_b = 200\text{ pF}$、$400\text{ kHz}$ 快速模式）

设一块多传感器主板供电 $V_{DD} = 3.3\text{ V}$，挂载 MCU 与 6 颗外设（每颗引脚电容约 $10\text{ pF}$，共 $70\text{ pF}$），外加连接器与 $25\text{ cm}$ 走线分布电容 $130\text{ pF}$，总电容 $C_b = 200\text{ pF}$，运行在 **Fast-mode（$400\text{ kHz}$）**。查 UM10204 Table 10，Fast-mode 要求 $t_{r,\max} = 300\text{ ns}$，$I_{OL} = 3\text{ mA}$ 时 $V_{OL,\max} = 0.4\text{ V}$[1]：

- **算下界**：

    $$R_{p,\min} = \frac{3.3\text{ V} - 0.4\text{ V}}{3 \times 10^{-3}\text{ A}} = \frac{2.9}{0.003} \approx 966.7\text{ }\Omega$$

- **算上界**：

    $$R_{p,\max} = \frac{300 \times 10^{-9}\text{ s}}{0.8473 \times 200 \times 10^{-12}\text{ F}} = \frac{300}{0.16946} \approx 1770.3\text{ }\Omega$$

合法阻值窗口仅为 **$967\text{ }\Omega \le R_p \le 1.77\text{ k}\Omega$**，工程上应选 E24 标准阻值 **$1.2\text{ k}\Omega$ 或 $1.5\text{ k}\Omega$**。如果照搬开发板习惯焊上 $4.7\text{ k}\Omega$，实际上升时间将恶化至 $t_r = 0.8473 \times 4700 \times 200\text{ pF} \approx 796\text{ ns}$，远超 $300\text{ ns}$ 上限，直接导致 $400\text{ kHz}$ 下高电平采样窗口坍塌、偶发丢 ACK。

---

## 2. 帧结构、寻址空间与复合原子事务

### 2.1 START / STOP 边沿与字节帧时序

在正常数据位传输期间，规范强制要求 **SDA 只能在 SCL 为低电平时翻转，在 SCL 高电平期间必须保持稳定**。唯一打破这条铁律的例外，就是帧边界标志：

- **起始条件（START, S）**：SCL 保持高电平时，SDA 发生由高到低的下降沿。
- **停止条件（STOP, P）**：SCL 保持高电平时，SDA 发生由低到高的上升沿。

```text
SCL: ‾‾‾‾\___/‾‾‾\___/‾‾‾\___ ... ___/‾‾‾\___/‾‾‾‾‾‾
SDA: ‾‾\_____/===D7==\___/=== ... ===\___/ACK\___/‾‾
       ^START  (MSB first, SCL低变/高采)   ^第9拍   ^STOP
```

所有地址与数据均按 **8-bit 字节、高位在前（MSB First）** 传输。每传完 8 个数据位，第 9 个 SCL 时钟周期由发送方释放 SDA，**接收方拉低 SDA 表示应答（ACK，电平 `0`）**，保持高阻则为非应答（NACK，电平 `1`）。

### 2.2 7 位与 10 位地址映射

START 之后的第 1 个字节由 **7 位从机地址（Bit 7..1）+ 1 位读写方向位（Bit 0：`0` 为主机写，`1` 为主机读）** 组成。注意 7 位理论空间（128 个编码）并非全部可用，NXP UM10204 Table 4 保留了首尾两个区块[1]：

| 7 位地址范围（十六进制） | 二进制前缀 + R/W | 规范定义用途 |
|--------------------------|------------------|--------------|
| `0x00` | `0000 000` + `0`/`1` | `0`：广播通用呼叫（General Call）；`1`：START 字节 |
| `0x01`–`0x07` | `0000 001`–`0000 111` | CBUS 兼容、高速模式主控码（`0000 1xx`）等保留地址 |
| `0x08`–`0x77` | `0001 xxx`–`1110 xxx` | **常规可用 7 位从机地址（共 112 个）** |
| `0x78`–`0x7B` | `1111 0 A9 A8` + R/W | **10 位寻址前缀**（后跟第 2 字节 `A7..A0`） |
| `0x7C`–`0x7F` | `1111 1xx` + R/W | 器件 ID 读取（Device ID）与未来保留扩展 |

同型号传感器往往只开放 1~2 个地址引脚（例如 Bosch BME280 仅支持 `0x76` 与 `0x77`）。当同一系统需挂载 4 颗以上同型号芯片时，必须使用 I2C 多路开关（如 TI TCA9548A，自身占 `0x70`，通过写入 1 字节通道掩码将主总线分时切向 8 条独立子总线，同时还能隔离各分支电容）[4]。

### 2.3 重复启动（Repeated Start, Sr）为什么不可替代

读取传感器内部指定寄存器（例如读取地址 `0x76` 器件的 `0xF7` 压力寄存器）必须先写寄存器偏移量、再切换为读方向：

```text
[S] [0x76<<1 | W(0)] [ACK] [0xF7] [ACK] [Sr] [0x76<<1 | R(1)] [ACK] [Data_0] [ACK] [Data_1] [NACK] [P]
     主机发 0xEC       从回   写指针 从回   不发P! 主机发 0xED      从回   从发字节  主回   末字节   主回!
```

两个极易写错的细节：
1. **为什么中间用 `[Sr]` 而不是 `[P] + [S]`**：在多主机或带后台状态机的从机中，一旦发出 `STOP`，总线即变为空闲态，另一主机可立刻插队改写该从机的寄存器指针；部分传感器在收到 `STOP` 后甚至会自动复位内部地址游标。`Sr` 在不释放总线所有权的前提下无缝翻转读写方向，保证了“指定寄存器地址 + 读取内容”的原子性。
2. **读事务最后一字节必须由主机发 `NACK`**：读模式下 SDA 由从机驱动。如果主机在最后一字节仍回复 `ACK(0)`，从机会认为主机还要继续读下一字节，在第 9 拍结束后立刻拉低 SDA 准备输出下一字节的最高位 `0`——此时主机想发 `STOP`（要求 SDA 由低变高），却发现 SDA 被从机死死拉在低电平，直接引发帧尾冲突。

---

## 3. 速度等级、关键时序参数与多主仲裁机制

### 3.1 四档速度模式电气与时序约束

查 NXP UM10204 Rev. 7.0 Table 10 & Table 11，核心速率档位及硬时序门限如下[1]：

| 参数符号 | 物理含义 | Standard-mode ($100\text{ kHz}$) | Fast-mode ($400\text{ kHz}$) | Fast-mode Plus ($1\text{ MHz}$) | High-speed ($3.4\text{ MHz}$, $C_b \le 100\text{ pF}$) |
|----------|----------|----------------------------------|------------------------------|---------------------------------|--------------------------------------------------------|
| $f_{\text{SCL}}$ | SCL 时钟频率范围 | $0\text{–}100\text{ kHz}$ | $0\text{–}400\text{ kHz}$ | $0\text{–}1000\text{ kHz}$ | $0\text{–}3.4\text{ MHz}$（主机含有源电流源上拉） |
| $t_{\text{LOW}}$ | SCL 低电平最短持续时间 | $\ge 4.7\text{ }\mu\text{s}$ | $\ge 1.3\text{ }\mu\text{s}$ | $\ge 0.5\text{ }\mu\text{s}$ | $\ge 160\text{ ns}$ |
| $t_{\text{HIGH}}$ | SCL 高电平最短持续时间 | $\ge 4.0\text{ }\mu\text{s}$ | $\ge 0.6\text{ }\mu\text{s}$ | $\ge 0.26\text{ }\mu\text{s}$ | $\ge 60\text{ ns}$ |
| $t_{\text{HD;STA}}$ | START 后 SCL 拉低前保持时间 | $\ge 4.0\text{ }\mu\text{s}$ | $\ge 0.6\text{ }\mu\text{s}$ | $\ge 0.26\text{ }\mu\text{s}$ | $\ge 160\text{ ns}$（Sr） |
| $t_{\text{SU;DAT}}$ | SCL 上升沿前数据最短建立时间 | $\ge 250\text{ ns}$ | $\ge 100\text{ ns}$ | $\ge 50\text{ ns}$ | $\ge 10\text{ ns}$ |
| $t_{r,\max}$ | SDA/SCL 最大允许上升时间 | $\le 1000\text{ ns}$ | $\le 300\text{ ns}$ | $\le 120\text{ ns}$ | $\le 40\text{ ns}$（SDA）/ $10\text{–}40\text{ ns}$（SCL） |
| $C_{b,\max}$ | 总线最大允许寄生电容 | $400\text{ pF}$ | $400\text{ pF}$ | $550\text{ pF}$（$I_{OL}=20\text{ mA}$） | $100\text{ pF}$（满速 $3.4\text{ MHz}$） |

### 3.2 时钟拉伸（Clock Stretching）与多主机逐位无损仲裁

- **时钟拉伸**：当从机来不及准备数据（如片内 SAR ADC 正在转换或 MCU 从机进入中断），可在第 9 拍 ACK 后主动导通 SCL 下拉管，将 SCL 钳位在低电平。主机释放 SCL 后必须回读 SCL 实际引脚电平；只要发现 SCL 仍为低，主机的 `t_HIGH` 计数器就必须暂停等待，直到从机释放 SCL 真正变高后才继续计时。**纯 GPIO 模拟（Bit-banging）主机若只写 `SCL=1` 而不回读 SCL 电平，遇到带时钟拉伸的传感器必出乱码**。
- **逐位无损仲裁**：当主机 A（欲访问 `0x4C` = `1001100b`）与主机 B（欲访问 `0x4A` = `1001010b`）同时在空闲总线发起 START 时，两者首先通过 SCL 线与完成**时钟同步**（低电平取最长者，高电平取最短者），随后在每个 SCL 高电平拍回读 SDA：

```text
位序 (MSB->):   Bit6  Bit5  Bit4  Bit3  Bit2 (决胜位!)
主机 A 输出:     1     0     0     1     1 (关断 NMOS，期望 SDA=1)
主机 B 输出:     1     0     0     1     0 (导通 NMOS，强制拉低 SDA=0)
SDA 实际电平:    1     0     0     1     0  <-- 线与结果：0 覆盖 1
仲裁结果:      一致  一致  一致  一致   A 读回 0 != 1，立刻关闭主控退出！B 毫发无损继续传输！
```

由于退出方 A 在前面所有位上与胜出方 B 发送的波形完全重合，而在产生分歧的 Bit 2 只是关断了自身 NMOS，因此 **B 的帧既不丢位也不需要重传**。地址数值更小（高含 `0` 更多）的事务天然拥有更高仲裁优先级。

---

## 4. 固件驱动陷阱与总线死锁恢复实战

### 4.1 7 位地址左移陷阱与死锁成因

在 STM32 HAL 库（如 `HAL_I2C_Mem_Read`）中，`DevAddress` 参数要求传入**已左移 1 位的 8 位首字节基址**（即 `0x76 << 1 = 0xEC`），而 Linux `i2c-dev` 与 Zephyr API 则传入未移位的 **7 位原始地址 `0x76`**。直接混填会导致访问到完全错误的地址并收到 NACK[3]。

更凶险的量产级故障是**总线死锁（SDA Stuck Low）**：
假设主机正在读取从机数据，从机刚移出字节的某一位 `0`（内部 NMOS 导通拉低 SDA），此时**主机因看门狗超时、电源跌落或热调试按下了复位键**。主机复位后 I2C 控制器回到空闲态，认为“SDA 为低 = 总线忙”，于是永远拒绝发出 START；而没有独立复位脚的传感器从机仍在傻等下一个 SCL 时钟沿，死死拉住 SDA 不放，整条总线永久瘫痪。

### 4.2 标准 9 时钟开漏解锁代码（严禁推挽硬怼）

根据 NXP UM10204 Section 3.1.16，上电初始化或检测到 `BUSY` 标志卡死时，主机必须临时将 SCL/SDA 接管为**开漏 GPIO（`GPIO_MODE_OUTPUT_OD`，严禁设为推挽输出，否则主机拉高瞬间会与拉低 SDA 的从机形成电源短路！）**，手动送出最多 9 个 SCL 脉冲让从机吐完残余字节并采样到高电平 NACK，最后补发一个干净的 STOP[1][3]：

```c
#include "stm32f4xx_hal.h"

void i2c1_bus_recovery(I2C_HandleTypeDef *hi2c) {
    GPIO_InitTypeDef gpio = {0};
    HAL_I2C_DeInit(hi2c);

    /* 关键：必须配置为开漏输出 (OUTPUT_OD)，初始置高释放总线 */
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_6 | GPIO_PIN_7, GPIO_PIN_SET); // PB6=SCL, PB7=SDA
    gpio.Pin   = GPIO_PIN_6 | GPIO_PIN_7;
    gpio.Mode  = GPIO_MODE_OUTPUT_OD;
    gpio.Pull  = GPIO_NOPULL;
    gpio.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOB, &gpio);

    /* 最多送出 9 个 SCL 脉冲（8 数据位 + 1 NACK 位），一旦从机释放 SDA 即可提前结束 */
    for (int i = 0; i < 9; i++) {
        if (HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_7) == GPIO_PIN_SET) {
            break;
        }
        HAL_GPIO_WritePin(GPIOB, GPIO_PIN_6, GPIO_PIN_RESET);
        delay_us(5);
        HAL_GPIO_WritePin(GPIOB, GPIO_PIN_6, GPIO_PIN_SET);
        delay_us(5);
    }

    /* 手动构造标准 STOP 条件：SCL 为高期间，SDA 由低拉高 */
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_6, GPIO_PIN_RESET);
    delay_us(5);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_RESET);
    delay_us(5);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_6, GPIO_PIN_SET);
    delay_us(5);
    HAL_GPIO_WritePin(GPIOB, GPIO_PIN_7, GPIO_PIN_SET);
    delay_us(5);

    /* 重新初始化硬件 I2C 外设控制器 */
    MX_I2C1_Init();
}
```

---

## 5. 失效边界与工程权衡

1. **线缆长度与电容硬墙**：Fast-mode 下 $C_b \le 400\text{ pF}$ 是死线。普通排线或非屏蔽线缆分布电容约为 $50\text{–}100\text{ pF/m}$，线长超过 $0.5\text{–}1\text{ m}$ 时不仅 RC 上升沿违例，SDA 与 SCL 紧邻平行走线的互容串扰还会诱发伪 START/STOP 毛刺。跨机柜或 $>1\text{ m}$ 板间通信应改用差分 RS-485、CAN 或专用差分 I2C 缓冲芯片（如 NXP PCA9615）。
2. **局部断电引发的 ESD 钳位倒灌漏电**：低功耗节点常通过负载开关关断某颗传感器的 $V_{DD}$ 以省电。若该传感器挂在保持上拉的活跃 I2C 总线上，总线 $3.3\text{ V}$ 高电平会经由断电芯片引脚内部的 **ESD 保护二极管（Pin $\to V_{DD}$）倒灌进已断电的电源轨**，既把整条 SDA/SCL 钳死在约 $0.6\text{ V}$ 导致总线瘫痪，又产生数毫安漏电。必须把分域电源芯片隔离在带掉电高阻隔离（Powered-off High-Z）特性的 I2C 开关（如 PCA9543A/TCA9548A）之后[4]。
3. **有效载荷开销与吞吐天花板**：每传 1 字节需消耗 9 个时钟周期，外加起始寻址字节（9 拍）与起止建立时间；即便跑到 $400\text{ kHz}$，持续刷 $128 \times 64$ 单色屏幕或转存数百 KB 波形也会长期占满总线，大吞吐外设必须分流至 SPI 或升级至推挽驱动的 MIPI I3C。

---

## 参考文献

1. NXP Semiconductors, *I2C-bus specification and user manual*, Document UM10204, Rev. 7.0, Oct. 2021.
2. Texas Instruments, *I2C Bus Pullup Resistor Calculation*, Application Report SLVA689, Feb. 2015.
3. STMicroelectronics, *Description of STM32F4 HAL and low-layer drivers*, User Manual UM1725, Rev. 8, 2023.
4. Texas Instruments, *TCA9548A Low-Voltage 8-Channel I2C Switch with Reset*, Datasheet SCPS207G, Oct. 2019.
