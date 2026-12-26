---
schema_version: '1.0'
id: eeprom-vs-flash-data-storage
title: EEPROM与Flash在IoT配置存储中的对比
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 16
prerequisites:
  - nor-flash-spi-qspi-xip
  - mcu-memory-map-flash-ram
tags:
  - EEPROM
  - NOR-Flash
  - 配置存储
  - 磨损均衡
  - I2C
  - 非易失存储
  - Flash模拟EEPROM
---

# EEPROM与Flash在IoT配置存储中的对比

智能电表每 15 分钟要将累计电量（16 字节）掉电不丢地落盘保存，工业节点每次远程改配 Wi-Fi 凭证或传感器零点校准系数也要立刻持久化。如果工程师图省一颗外置 EEPROM 的 BOM 成本，直接把这 16 字节固定写在 MCU 片上 NOR Flash 的最后一个扇区里：每次改写 16 字节都必须先把整块 $4\text{ KB}$（或 STM32F4 上高达 $128\text{ KB}$！）的扇区全部擦成 `0xFF` 再重写。不仅**每分钟写 1 次的计数器会在短短 7 天内把 $10{,}000$ 次擦写寿命的片上 Flash 彻底写穿报废**，更致命的是如果恰好在“擦完扇区、还没来得及写回新数据”的那 $50\text{ ms}$ 窗口内停电，整块设备的出厂校准参数与设备密钥会当场清零变砖！

**EEPROM** 与 **NOR Flash** 底层同属浮栅（Floating-Gate）非易失存储物理家族，但在单元晶体管面积、最小擦除粒度与擦写寿命上做出了截然不同的工程取舍。

---

## 1. 底层物理与系统级参数硬对比

| 核心参数维度 | **独立串行 EEPROM（如 AT24C64 / M24M01）** | **片外 SPI NOR Flash（如 W25Q64）** | **MCU 片上 NOR Flash（模拟 EEPROM）** |
|--------------|--------------------------------------------|-------------------------------------|---------------------------------------|
| **单元结构与密度** | 双管单元（选通管 + 浮栅管），面积大，容量小（$256\text{ B–}256\text{ KB}$） | 单管浮栅阵，高密度大容量（$1\text{ MB–}64\text{ MB}$） | 与代码区共享片上阵列（$64\text{ KB–}2\text{ MB}$） |
| **最小擦除粒度** | **按字节（Byte-Erasable）**，芯片内部自动透明擦写 | **按扇区（Sector = $4\text{ KB}$）**，改 1 字节须整扇区擦除 | **按页/扇区（$2\text{ KB}$ 至 $128\text{ KB}$！）** |
| **编程规则** | 任意地址直接覆写新值 | 只能将位从 **`1` 写为 `0`**；`0 -> 1` 必须整扇区擦除 | 同左（且 STM32H7/L4 等支持 ECC 的芯片严禁对同一 64/256-bit 写字重复二次编程！） |
| **单单元擦写寿命 (P/E)** | **$1{,}000{,}000\text{ 次}$（$10^6$ 级）** | **$100{,}000\text{ 次}$（$10^5$ 级）** | **$10{,}000\text{ 次}$（$10^4$ 级，如 STM32F4/L4 手册标称）** |
| **写入/擦除耗时** | 页写（$32\text{–}128\text{ B}$）固定 **$3\text{–}5\text{ ms}$** | 擦 $4\text{ KB}$ 扇区 **$45\text{–}400\text{ ms}$**；页编程 $0.7\text{–}3\text{ ms}$ | 擦 $2\text{ KB}$ 页约 $20\text{ ms}$；擦 $128\text{ KB}$ 扇区长达 **$1\text{–}2\text{ s}$**（单 Bank 芯片期间 **CPU 取指全冻结暂停响应中断！**） |
| **数据保持期 (Retention)** | $40\text{–}100\text{ 年}$ ($@ 25^\circ\text{C}\text{–}55^\circ\text{C}$) | $20\text{ 年}$ | $10\text{–}30\text{ 年}$（高温 $85^\circ\text{C}$ 且接近擦写末期会大幅缩短） |

---

## 2. 磨损寿命定量核算：为什么“追加日志环形磨损均衡”能把 Flash 寿命放大 500 倍？

设业务记录（含头字段与 CRC32 校验）占 $S_{\text{rec}} = 16\text{ Bytes}$，每分钟落盘保存 1 次（每天 $1440$ 次，每年 $525{,}600$ 次），目标产品寿命 **$10\text{ 年}$（总写入次数 $N_{\text{total}} = 5.256 \times 10^6$ 次）**：

### 方案 A：原地覆写片上 NOR Flash 单扇区（$N_{\text{PE}} = 10{,}000$ 次）
每次写入都要擦除该扇区 1 次，理论寿命仅为：

$$
T_{\text{naive}} = \frac{10{,}000}{1440\text{ 次/天}} = \mathbf{6.94\text{ 天}}!
$$

哪怕换用 $10^6$ 次寿命的外部 I²C EEPROM 原地反复覆写同一固定地址，寿命也只有 $1{,}000{,}000 / 525{,}600 = \mathbf{1.90\text{ 年}} < 10\text{ 年}$！

### 方案 B：NOR Flash 追加写环形磨损均衡（Append-Only Wear Leveling）
拨出 $K = 4$ 个独立 $4\text{ KB}$ 扇区（总空间 $S_{\text{pool}} = 16\text{ KB}$，其中 1 个扇区留作安全垃圾回收换页缓冲，有效轮转容量 $S_{\text{eff}} = 3 \times 4096 = 12{,}288\text{ Bytes}$）。每次更新**不擦除旧记录**，而是顺着当前扇区里的空白 `0xFF` 区域向后追加一条带单调递增序号 `seq` 与 `CRC32` 的新记录；只有当当前扇区写满（共容纳 $4096 / 16 = 256$ 条记录）后，才把最新一条有效配置搬迁到下一个已擦干净的扇区并最后擦除旧扇区！

磨损放大倍数等于单个有效池容纳的记录槽位数 $M_{\text{slots}} = S_{\text{eff}} / S_{\text{rec}} = 12{,}288 / 16 = \mathbf{768\text{ 倍}}$：

$$
T_{\text{wear-leveled}} = \frac{N_{\text{PE}} \cdot M_{\text{slots}}}{f_{\text{write}}} = \frac{10{,}000 \times 768}{525{,}600\text{ 次/年}} = \mathbf{14.61\text{ 年}} > 10\text{ 年}!
$$

如果将此策略跑在 $10^5$ 次寿命的外部 SPI NOR Flash（W25Qxx）上，寿命更可达 $146\text{ 年}$！这也正是 **ST 官方 EEPROM 模拟库（AN4894）**、**Zephyr NVS（Non-Volatile Storage）** 与 **ESP-IDF NVS** 底层实现的核心数学原理。

---

## 3. 掉电原子性（Power-Fail Safety）记录格式设计

在工业现场任何一毫秒都可能突然断电，因此无论用 EEPROM 还是 Flash 模拟，都绝不能直接写裸结构体，必须设计**双区/追加 + 尾部提交魔数 + CRC32 校验**的原子日志帧：

```text
单条 16-Byte 掉电安全存储记录帧 (对齐 64-bit / 8-Byte Flash ECC 写入字!)
+------------------+------------------+------------------+------------------+
|  seq_num (4 B)   |  payload (6 B)   |   crc32 (4 B)    | commit_tag (2 B) |
| 单调递增写入序号 |  核心配置/电量值 |  前10字节校验和  | 最后写入 0x5AA5! |
+------------------+------------------+------------------+------------------+
开机恢复扫描规则:
  遍历所有有效扇区，仅接受 (commit_tag == 0x5AA5 && crc32_ok) 的记录中 seq_num 最大者;
  若上次写到一半突然断电，该半截记录要么 commit_tag 仍为 0xFFFF，要么 crc32 失败，
  启动时自动被安全丢弃，系统无缝回退到上一条完整有效的 seq_num - 1 版本!
```

---

## 4. 两大芯片级致命隐蔽踩坑（新手最容易写挂硬件）

1. **I²C EEPROM 跨页写入回卷覆盖（Page Boundary Roll-Over Bug）**：
   一颗 AT24C64（$8\text{ KB}$）的内部页写入缓冲区大小仅为 **$32\text{ Bytes}$**（地址边界 `0x0000, 0x0020, 0x0040...`）。如果驱动从地址 `0x0018` 开始一次性连续发送 16 字节写入指令，前 8 字节会写进 `0x0018..0x001F`，**后 8 字节不会自动进位到 `0x0020`，而是悄无声息地回卷覆盖掉本页开头的 `0x0000..0x0007`！** 写 EEPROM 驱动必须在循环中按页边界强制拆包，且每包写完后必须执行 **ACK 轮询（ACK Polling）** 或延时 $5\text{ ms}$ 等待内部电荷泵完成编程。
2. **单 Bank MCU 片上 Flash 擦除导致硬实时中断彻底失明**：
   很多低成本单 Bank Flash MCU（如 STM32F103 / F405 / G0）在执行内部 Flash 扇区擦除（耗时 $20\text{ ms–}1\text{ s}$）期间，**整个 Flash 总线被写控制器锁死，CPU 无法读取任何位于 Flash 里的指令与中断向量表**！这会导致运行中的电机 FOC 定时中断、BLE 连接超时保活或看门狗喂狗全部被硬生生卡死甚至直接断连复位！
   - **解决路径**：① 将高频中断向量与 ISR 搬到片上 SRAM（`.ramfunc`）执行；② 选用**双 Bank（Dual-Bank）支持 Read-While-Write（RWW）** 的 MCU（擦 Bank 2 时 CPU 照常在 Bank 1 全速跑代码）；③ 对频繁掉电保存且硬实时要求严苛的设备，老老实实外挂一颗 I²C EEPROM 或无限次零等待写入的 **FRAM**（如 MB85RC64）。

---

## 参考文献

1. STMicroelectronics. (2023). *AN4894: EEPROM Emulation Techniques and Software for STM32 Microcontrollers* (Wear Leveling, Dual-Page Transfer, and ECC Alignment).
2. Microchip Technology. (2021). *AT24C64D I2C-Compatible Two-Wire Serial EEPROM Datasheet* (Section 6.2: Page Write & Acknowledge Polling).
3. Winbond Electronics. (2022). *W25Q64JV 64M-bit Serial Flash Memory Datasheet* (Sector Erase Timing & Endurance Specifications).
4. Zephyr Project Documentation. (2024). *Non-Volatile Storage (NVS) Subsystem Design*. Linux Foundation.
