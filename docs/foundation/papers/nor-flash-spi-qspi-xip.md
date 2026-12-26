---
schema_version: '1.0'
id: nor-flash-spi-qspi-xip
title: NOR Flash SPI/QSPI接口与XIP执行
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - spi-protocol-modes-timing
  - nand-flash-wear-leveling-ftl
tags:
  - NOR Flash
  - QSPI
  - XIP
  - SPI
  - 嵌入式存储
  - 启动
  - 存储器映射
---
# NOR Flash SPI/QSPI接口与XIP执行

现代 AIoT 无线 SoC（如 ESP32-S3、NXP i.MX RT1060 跨界 MCU、STM32H750）为了用先进 $22\sim 40\text{ nm}$ 逻辑工艺大幅压低硅片成本（先进逻辑工艺内嵌大容量嵌入式 Flash 极昂贵！），片内往往只留了 $0\sim 128\text{ KB}$ 内部 Flash，却把几 MB 乃至几十 MB 的应用程序代码、LVGL 图形字库和 TinyML 模型权重全部外挂在一颗 **$8$ 脚 SOIC-8 封装的 QSPI NOR Flash**（如 Winbond W25Q128JV[1]）上。

CPU 如何能**不先把这 $8\text{ MB}$ 代码全拷贝进昂贵的片内 SRAM**，而是像访问内部 Flash 一样直接用指针取指执行？答案就是 **QSPI（Quad SPI）四线高速接口 + 内存映射原地执行（XIP, Execute-In-Place） + 片上 L1 指令缓存（I-Cache）**[1][2][3]。

---

## 1. 从 1 线 SPI 到 8 线 Octal-DDR：带宽演进与 QSPI 帧结构

传统标准 SPI 只有一根单向输入线 `MOSI` 和一根单向输出线 `MISO`，每个时钟周期仅传 $1\text{ bit}$；而 **Quad SPI（QSPI）** 将原来的 `MOSI`、`MISO`、`WP#`、`HOLD#` 四根引脚复用为双向四线数据总线 `IO0~IO3`，每个时钟沿并行吞吐 $4\text{ bits}$（双倍数据速率 **DTR/DDR** 上下沿同时采样则达 $8\text{ bits/周期}$）[1][2]：

```text
  QSPI 四线快速读帧时序 (指令 0xEB: Fast Read Quad I/O, 1-4-4 模式):
  [Cmd: 0xEB] ──► [Addr: 24-bit] ──► [Mode: 0xA0] ──► [Dummy: 4~6 周期] ──► [Data: IO0~IO3 连续字节流]
   (1 线, 8clk)    (4 线, 6clk)       (4 线, 2clk)     (等待 Flash 内部译码)    (每 2 个时钟出 1 Byte!)
```

### 1.1 关键硬件机制：Dummy Cycle 与连续读免指令（Continuous Read / XIP Mode）

1. **为什么高速读必须插 `Dummy Cycles`（空周期）？** NOR Flash 内部感应放大器从浮栅阵列译码读出首个字节需要固定的物理建立时间（约 $30\sim 50\text{ ns}$）。当 `SCK` 高达 $104\sim 133\text{ MHz}$（周期仅 $7.5\sim 9.6\text{ ns}$）时，必须在地址发完后插入 $4\sim 6$ 个空时钟周期让 Flash 内部完成阵列译码，否则前几个字节全是错码！
2. **连续读模式（Mode Byte = `0xA0`）消除指令税**：开启 XIP 连续读后，后续每一次非连续缓存行（Cache Line）跳转取指都**省去了前导 8 个单线指令时钟 `0xEB`**，直接从 4 线发送 24-bit 地址开始，大幅降低分支跳转惩罚！

| 接口模式 | 数据线宽 & 触发沿 | 典型最高时钟 $f_{\text{SCK}}$ | 理论峰值顺序吞吐率 | 典型芯片代表 |
|---|---|---|---|---|
| **Standard SPI (1-1-1)** | 1 线 SDR | $50\text{ MHz}$ | $6.25\text{ MB/s}$ | 通用低速配置存储 |
| **Dual SPI (1-2-2)** | 2 线 SDR | $104\text{ MHz}$ | $26.0\text{ MB/s}$ | 低引脚数 SPI Flash |
| **Quad SPI (1-4-4 / 4-4-4)** | 4 线 SDR | $104\sim 133\text{ MHz}$ | **$52.0 \sim 66.5\text{ MB/s}$** | Winbond W25Q128JV[1]、ESP32-S3 |
| **Octal-SPI DTR (8-8-8 DDR)** | 8 线双沿 DDR | $166\sim 200\text{ MHz}$ | **$332 \sim 400\text{ MB/s}$** | Macronix MX25LM51245G、STM32H7/U5[2] |

---

## 2. 最小可跟算例：QSPI XIP 缓存缺失惩罚（Cache Miss Penalty）与理论吞吐手算

考察一颗主频 **$f_{\text{CPU}} = 240\text{ MHz}$**（单周期 $4.17\text{ ns}$）的 MCU，通过 **Quad SPI SDR（$f_{\text{SCK}} = 80.0\text{ MHz}$，单周期 $12.5\text{ ns}$）** 以 XIP 方式运行存放在 W25Q128JV 上的代码，片内配 $32\text{ KB}$ L1 指令缓存（每条 Cache Line $= 32\text{ Bytes}$）。

1. **纯顺序流理论极限吞吐率**：
    每时钟传送 $4\text{ bits} = 0.5\text{ Byte}$：

    $$R_{\text{seq}} = 80.0\text{ MHz} \times 0.5\text{ B/cycle} = \mathbf{40.0\text{ MB/s}}$$

2. **一次 I-Cache Miss 填充整条 $32\text{ B}$ 缓存行的真实总线耗时**（采用 `0xEB` 连续读免指令模式：6 周期地址 + 2 周期 Mode + 4 周期 Dummy + $32\text{ B} \times 2 = 64$ 周期数据，外加 2 周期 `CS#` 释放建立时间）：

    $$N_{\text{SCK}} = 6 + 2 + 4 + 64 + 2 = \mathbf{78\text{ 个 QSPI 时钟周期}}$$

    折合绝对物理耗时与 CPU 空等停顿周期数：

    $$t_{\text{miss}} = 78 \times 12.5\text{ ns} = \mathbf{975\text{ ns}\quad(\text{让 }240\text{ MHz CPU 原地停顿 }\mathbf{234\text{ 个指令周期}！})}$$

3. **有效执行效率对比**：
    - 若代码局部性良好，I-Cache 命中率高达 $98\%$（每执行 $50$ 次 32-bit 取指才触发 $1$ 次 Miss），均摊到每条指令的等效 CPI 仅增加约 $0.25$，**XIP 性能可达片内 SRAM 运行的 $80\%\sim 90\%$**！
    - 若关闭 I-Cache 裸跑 XIP，每次跳转/取指都吃下 $1\text{ }\mu\text{s}$ 停顿，CPU 等效主频直接从 $240\text{ MHz}$ 暴跌至不足 $15\text{ MHz}$！

---

## 3. 失效边界与工程红线

1. **XIP 运行期间执行擦写同颗 Flash 导致系统瞬间 `HardFault` 死锁（头号大坑！）**：绝大多数普通单 Bank NOR Flash（如 W25Q128JV）**不支持“边写边读（Read-While-Write, RWW）”**——一旦发起 $4\text{ KB}$ 扇区擦除（耗时 $45\sim 400\text{ ms}$）或页编程（$0.7\sim 3\text{ ms}$），在 `BUSY` 标志清零前，Flash 总线对任何 XIP 取指请求都无法返回有效指令！如果此时恰逢一个中断服务程序（ISR）触发且其代码位于外部 XIP Flash 中，CPU 立即取到全 `0xFF` 垃圾指令直接崩溃！
    - **硬核规范**：凡是擦写同颗 XIP Flash 的底层驱动函数、以及期间不允许关闭的高实时中断向量表与 ISR，**必须通过 `__attribute__((section(".ramfunc")))` 链接属性强制常驻片内 SRAM 执行**，并在擦写前关闭非 RAM 中断[3]。
2. **高速 QSPI PCB 走线等长与阻抗失配**：当 `SCK` 超过 $80\sim 133\text{ MHz}$ 且处于双沿 DDR 模式时，四根数据线 `IO0~IO3` 与 `SCK` 之间走线长度差必须控制在 **$\pm 2.5\text{ mm}$ 以内**，全线远离高频开关电源电感，并在驱动端靠近 MCU 引脚串联 $22\sim 33\,\Omega$ 源端匹配电阻抑制过冲振铃。
3. **忘记配置 `QE (Quad Enable)` 非易失状态位**：许多 SPI Flash 出厂默认 `Status Register-2` 中的 `QE` 比特为 `0`（保持 `IO2/IO3` 为硬件写保护 `WP#` 与 `HOLD#` 功能），直接发 `0xEB` 四线读命令会全盘读出乱码，产线初始化必须先用单线 SPI 写使能并置位 `QE = 1`。

## 参考文献

[1] Winbond Electronics Corp., *W25Q128JV: 3V 128M-Bit Serial Flash Memory with Dual/Quad SPI Datasheet*, Rev. H, 2021.
[2] STMicroelectronics, *Application Note AN4760: Quad-SPI interface on STM32 microcontrollers and microprocessors*, Rev. 5, 2022.
[3] NXP Semiconductors, *Application Note AN12238: i.MX RT Series Performance Optimization (FlexSPI XIP & Cache)*, 2020.
