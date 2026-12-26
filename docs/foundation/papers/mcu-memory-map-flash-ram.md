---
schema_version: '1.0'
id: mcu-memory-map-flash-ram
title: MCU存储器映射：Flash/SRAM/外设地址空间
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 15
prerequisites:
  - arm-cortex-m-architecture-overview
tags:
  - 存储器映射
  - Flash
  - SRAM
  - 外设寄存器
  - Cortex-M
  - 链接脚本
  - 位带
---
# MCU存储器映射：Flash/SRAM/外设地址空间

很多嵌入式初学者写裸机驱动时，一直把 `GPIOA->ODR |= (1 << 5);` 或链接脚本里的 `ORIGIN = 0x20000000` 当成死记硬背的神秘咒语——直到某天程序莫名触发 `HardFault`、`DMA` 往外设搬运全是乱码、或者开一个局部变量数组 `uint8_t buf[8192]` 就把整个系统栈踩穿死机，才意识到自己根本不知道代码、全局变量、堆栈和外设寄存器在 32 位物理地址总线里究竟住在哪里。

在 ARM Cortex-M 微控制器中，CPU 并没有像 x86 那样独立的 `IN/OUT` 端口指令，而是采用**统一编址的 4 GB（$2^{32}\text{ Bytes}$，`0x0000_0000`～`0xFFFF_FFFF`）线性地址空间**[1]：程序只读 Flash、可读写 SRAM、所有外设控制寄存器（MMIO）以及内核中断控制器（NVIC）全部按固定地址区间切分挂载在片上总线矩阵（AHB / APB）上。

---

## 1. ARM Cortex-M 标准 4 GB 地址空间硬分区

ARMv7-M / ARMv8-M 架构规范[1]把 $4\text{ GB}$ 地址空间预先划成 8 个固定区域（每区 $512\text{ MB}$），既规定了用途，也**硬性规定了各区域的默认总线缓存属性与内存顺序（Memory Ordering）**：

```text
0xFFFF_FFFF ┌─────────────────────────────────────────────────────────────┐
            │ 0xE000_0000 ~ 0xFFFF_FFFF: 私有外设总线 PPB & 系统区 (512MB)  │ ◄── NVIC, SysTick, SCB->VTOR, DWT (强顺序 Strongly-Ordered)
0xE000_0000 ├─────────────────────────────────────────────────────────────┤
            │ 0xA000_0000 ~ 0xDFFF_FFFF: 外部设备 External Device (1 GB)   │ ◄── 外部 QSPI/FMC 控制口 (Device 属性, 禁止乱序/合并)
0xA000_0000 ├─────────────────────────────────────────────────────────────┤
            │ 0x6000_0000 ~ 0x9FFF_FFFF: 外部 RAM / QSPI XIP (1 GB)       │ ◄── 外部 SDRAM / Octo-SPI 内存映射
0x6000_0000 ├─────────────────────────────────────────────────────────────┤
            │ 0x4000_0000 ~ 0x5FFF_FFFF: 片上外设 MMIO 区 (512 MB)         │ ◄── GPIO, UART, SPI, ADC, TIM (Device 属性, 须用 volatile!)
0x4000_0000 ├─────────────────────────────────────────────────────────────┤
            │ 0x2000_0000 ~ 0x3FFF_FFFF: 片上 SRAM 区 (512 MB)             │ ◄── .data, .bss, Heap(向上), Stack(向下); 含 Bit-Band 别名
0x2000_0000 ├─────────────────────────────────────────────────────────────┤
            │ 0x0000_0000 ~ 0x1FFF_FFFF: 代码区 Code (512 MB)              │ ◄── 内部 Flash (如 STM32 在 0x0800_0000 并别名映射到 0x0000_0000)
0x0000_0000 └─────────────────────────────────────────────────────────────┘
```

### 1.1 三个最关键的硬件微架构细节

1. **物理存储远小于 4 GB，访问空洞直接 `BusFault`**：一颗 STM32F407VG 实际只有 $1\text{ MB}$ Flash（`0x0800_0000`～`0x080F_FFFF`）和 $192\text{ KB}$ SRAM（$128\text{ KB}$ 主 SRAM `0x2000_0000` + $64\text{ KB}$ 紧耦合 CCM RAM `0x1000_0000`）[2]，其余 $99.9\%$ 的地址区间未连接任何物理存储译码器，指针越界踩进保留区就会立即触发硬件 `BusFault / HardFault`。
2. **Cortex-M4/M7 多总线矩阵的 DMA 盲区（CCM / DTCM 陷阱！）**：许多高性能 MCU（如 STM32F4 的 `0x1000_0000` CCM RAM、STM32H7 的 `0x2000_0000` DTCM RAM）为了实现零等待单周期极速存取，把这段 RAM 直接焊在 CPU 核的专用数据总线上，**片上通用 DMA 控制器在物理布线上根本连不到这块 RAM**！如果把 SPI/ADC 的 DMA 目标缓冲区开在 CCM/DTCM 里，DMA 传输要么静默卡死，要么报传输错误（TEIF）。
3. **MMIO 外设寄存器为什么强制加 `volatile`？** 外设区（`0x4000_0000` 起）的寄存器状态随时会被外部引脚电平或硬件状态机改变（例如 `while (!(UART->SR & RXNE));`）。若不加 `volatile` 修饰，GCC `-O2` 优化器会以为这段内存没人改写，直接把状态寄存器读一次缓存在 CPU 通用寄存器里变成永久死循环！

---

## 2. 链接脚本（Linker Script）与 Flash/SRAM 段排布算例

编译生成的 `.elf` 固件由链接器（`arm-none-eabi-ld`）依据 `.ld` 链接脚本精确安放到 Flash 与 SRAM 中[3]：

```ld
MEMORY
{
  FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 512K
  SRAM  (rwx) : ORIGIN = 0x20000000, LENGTH = 128K
}

SECTIONS
{
  /* 1. 中断向量表、指令代码 .text、只读常量 .rodata 常驻 Flash */
  .text : { KEEP(*(.isr_vector)) *(.text*) *(.rodata*) } > FLASH

  /* 2. 有初值的全局变量 .data: 掉电初值存在 Flash (AT>FLASH), 运行时拷贝到 SRAM */
  _sidata = LOADADDR(.data);
  .data : { _sdata = .; *(.data*) _edata = .; } > SRAM AT> FLASH

  /* 3. 未初始化/零初值全局变量 .bss: 仅占 SRAM, 启动汇编清零, 不占 Flash 空间 */
  .bss  : { _sbss = .;  *(.bss*) *(COMMON) _ebss = .; } > SRAM
}
```

### 2.1 最小可跟算例：128 KB SRAM 内存账本与 Cortex-M3/M4 位带（Bit-Band）地址手算

1. **SRAM 溢出碰撞核算**：假设上述 $128\text{ KB}$（$131,072\text{ B}$，地址 `0x2000_0000`～`0x2001_FFFF`）SRAM 中，编译后 `arm-none-eabi-size` 报出：
    - `.text = 184,320 B`，`.data = 4,096 B`，`.bss = 96,256 B`（含静态任务栈与 DMA 缓冲）。
    - **Flash 实际占用** $= \text{.text} + \text{.data} = 184,320 + 4,096 = \mathbf{188,416\text{ B}}$（$184\text{ KB} / 512\text{ KB} = 35.9\%$）；
    - **SRAM 静态占用** $= \text{.data} + \text{.bss} = 4,096 + 96,256 = \mathbf{100,352\text{ B}}$（$98.0\text{ KB}$），剩余给堆（Heap，从 `0x2001_8800` 向上长）和主栈（MSP，从顶部 `0x2002_0000` 向下长）的自由总空间仅剩 **$30.0\text{ KB}$**。若在深层中断回调里定义了大局部数组，栈指针 `SP` 向下跌破 `0x2001_8800` 就会静默覆盖 `.bss` 尾部全局变量！
2. **Cortex-M3/M4 硬件位带（Bit-Band）原子单比特地址换算**：
    在多线程/中断并发改写同一寄存器不同比特时，常规“读-改-写（Read-Modify-Write）”三指令序列可能被中断打断引发竞争。Cortex-M3/M4 在外设区基址 `0x4000_0000`（$1\text{ MB}$ 位带区）映射到别名区 `0x4200_0000`（$32\text{ MB}$），公式为[1]：

    $$\text{AliasAddr} = \text{AliasBase} + 32 \times (\text{ByteAddr} - \text{BitBandBase}) + 4 \times \text{BitNum}$$

    例如要原子翻转 `GPIOA->ODR`（假设地址 `0x4002_0014`）的第 `5` 比特：
    - 字节偏移：$0\text{x}4002\_0014 - 0\text{x}4000\_0000 = 0\text{x}20014$；
    - 乘以 $32$（左移 5 位）：$0\text{x}20014 \times 32 = 0\text{x}400280$；
    - 加上 $4 \times 5 = 20 = 0\text{x}14 \implies \text{AliasAddr} = \mathbf{0\text{x}4240\_0294}$。
    向 `*(volatile uint32_t *)0x42400294 = 1;` 执行单条 `STR` 写指令，硬件总线自动完成不可打断的原子置位（注：Cortex-M0/M0+/M7 不支持位带，STM32 GPIO 可改用硬件专设的原子置位/复位寄存器 `GPIOx->BSRR` 实现同等效果！）。

---

## 3. 失效边界与工程代价

1. **Cortex-M7 D-Cache 与 DMA 内存一致性撕裂**：在带数据缓存（L1 D-Cache）的 Cortex-M7（如 STM32H7）上，CPU 写入发送缓冲的数据可能还停留在 Cache 里没刷回物理 SRAM，DMA 直接从物理 SRAM 搬走的全是旧垃圾数据！必须用 **MPU（内存保护单元）** 把 DMA 缓冲所在的 SRAM 区域设为 `Non-Cacheable`，或在启动 DMA 前后显式调用 `SCB_CleanDCache_by_Addr()` / `SCB_InvalidateDCache_by_Addr()`（且地址与长度严格 $32\text{ B}$ Cache Line 对齐）。
2. **忘记将大只读查表加 `const` 导致白白吞噬珍贵 SRAM**：在 C 语言中写 `uint8_t font_table[16384] = {...};` 而不加 `const` 修饰符，编译器会把它归入 `.data` 段——**同时吃掉 $16\text{ KB}$ Flash 和 $16\text{ KB}$ SRAM**，还拖慢开机拷贝时间！加上 `const` 后直接归入 `.rodata` 留在 Flash 中，零 SRAM 消耗。
3. **结构体未对齐访问（Unaligned Access）在 Cortex-M0 上直接崩溃**：Cortex-M3/M4 硬件支持部分非对齐 32 位访问（有周期惩罚），但 **Cortex-M0/M0+ 严禁非对齐访问**——将网络字节流里偏移 $+1$ 字节的 `uint8_t *p` 强转为 `*(uint32_t *)(p + 1)` 读取会瞬间触发 `HardFault`，跨平台解析协议帧必须一律用 `memcpy()` 或逐字节移位拼装。

## 参考文献

[1] Arm Ltd., *Cortex-M4 Devices Generic User Guide (DUI 0553B)*, Chapter 2.2: Memory model and Bit-banding, 2011–2021.
[2] STMicroelectronics, *RM0090 Reference Manual: STM32F405/415, STM32F407/417, STM32F427/437 and STM32F429/439 advanced Arm-based 32-bit MCUs*, Rev. 20, 2023.
[3] Free Software Foundation, *Using LD: The GNU Linker Manual*, Section 3: Linker Scripts, 2023.
