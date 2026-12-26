---
schema_version: '1.0'
id: littlefs-filesystem-embedded
title: LittleFS文件系统在MCU Flash上的应用
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 16
prerequisites:
  - eeprom-vs-flash-data-storage
  - mcu-memory-map-flash-ram
tags:
  - LittleFS
  - NOR Flash
  - 磨损均衡
  - 掉电安全
  - SPI Flash
  - 嵌入式文件系统
  - OTA
---
# LittleFS文件系统在MCU Flash上的应用

把传统桌面或 SD 卡常用的 **FatFs（FAT16/FAT32）** 直接移植到微控制器外挂的 SPI NOR Flash（如 Winbond W25Q64，容量 $8\text{ MB}$，最小擦除扇区 $4\text{ KB}$，寿命 $100,000$ 次擦写[3]）上存传感器历史日志与 Wi-Fi 凭证，部署到农田或车载现场几个月就会迎来两场必发事故：第一，**随机掉电文件系统损坏变砖**——FAT 文件分配表必须原地覆写（擦除 $4\text{ KB}$ 扇区后再回写），一旦在擦完扇区、还没写完新表的 $40\text{ ms}$ 窗口内断电，整盘 FAT 表直接清零，开机挂载失败；第二，**局部扇区磨穿报废**——FAT 表固定在 Flash 头部 0 号扇区，每追加一条日志就擦写一次 0 号扇区，哪怕后面 $99\%$ 空间还崭新，头扇区几周内就会耗尽 $10$ 万次擦写寿命变成永久坏块。

ARM 团队专为微控制器 NOR Flash 设计的开源轻量级文件系统 **LittleFS**[1][2]，用**双块原子日志元数据对（Metadata Pairs） + 写时拷贝（Copy-On-Write, COW）CTZ 跳表 + 动态块级磨损均衡 + 严格有界静态 RAM（不随文件数量增长！）**，在仅需几 KB RAM 的 Cortex-M0+/M4 上实现了真正的“任意微秒拔电源、重启瞬间恢复到最近一次完整提交状态”。

---

## 1. 掉电原子性与动态磨损均衡的双层数据结构

LittleFS 把文件系统拆成两套各司其职的物理结构，确保**绝不在原地覆写任何仍在生效的旧数据**[1]：

```text
   [1. 元数据对 (Metadata Pair): 永远占用 2 个物理擦除块 A & B, 互为镜像原子交替提交]
   ┌───────────────────────────────┐      ┌───────────────────────────────┐
   │ Block A (Revision = 41)       │      │ Block B (Revision = 42, 最新!) │
   │  Tag 1: dir/cfg.bin ──► 指针  │      │  Tag 1: cfg.bin (旧记录)       │
   │  Tag 2: sensor.log ───► 指针  │ ───► │  Tag 2: sensor.log (追加新指针)│
   │  CRC-32C = 0x9A3F... [有效]   │      │  CRC-32C = 0x7C12... [有效!]   │
   └───────────────────────────────┘      └───────────────────────────────┘
   * 写入新提交时先追加写(或压实写)入另一块并附带 CRC-32C; 写到一半断电 => 新块 CRC 失败, 重启无缝回退 Block A!

   [2. 文件本体数据: 写时拷贝 (COW) + 反向 CTZ 跳表 (Count Trailing Zeros Skip-List)]
   Block 0 ◄── Block 1 ◄── Block 2 ◄── Block 3 ◄── Block 4 (块号 N 含指向 N - 2^x 的多级跳指针)
   * 仅需在元数据中记录【末块指针 + 长度】; 尾部追加 O(1) 零元数据修改; 随机定位仅需 O(log N) 跳读!
```

### 1.1 四大核心工程设计解析

1. **元数据对（Metadata Pairs）与压实搬迁（Compaction & Relocation）**：每个目录占用两个 $4\text{ KB}$ 擦除块。每次修改文件长度或小文件（小文件直接内联 Inline 塞进元数据块里，省去整块 $4\text{ KB}$ 浪费！）只需向当前块末尾**顺序追加几十字节的 Tag + CRC-32C**，**完全不需要擦除 Flash**！直到该块写满，才把有效条目压实（Compact）拷贝到配对块并递增版本号 `rev`。当某对块累计擦写达到预设阈值 `block_cycles`（典型设为 `500` 次）时，LittleFS 主动触发一次**块重定位（Relocation）**——从空闲池分配一对全新的物理块搬走元数据，把原本集中在头部的热点擦写均匀摊洒到全盘数千个块上[1][2]！
2. **反向 CTZ 跳表（无需原地改旧块指针的 COW 链表）**：如果用正向链表 `Block 0 -> Block 1 -> Block 2`，追加 `Block 2` 时必须修改 `Block 1` 的尾部指针，在 NOR Flash 上又逼出一次危险的原地擦除！LittleFS 把所有指针全部**反向指回前驱块**（`Block 2 -> Block 1 -> Block 0`），旧块写完即永久只读，新增块零旧块修改；同时利用索引 $N$ 的二进制末尾零个数 `ctz(N)` 插入指数跨距跳指针（如块 4 同时指向块 3、块 2、块 0），读取任意字节偏移最多只需 $\lceil \log_2 N \rceil$ 次跳读[1]。
3. **固定有界 RAM 的 `lookahead` 位图分配器**：嵌入式 MCU 往往只有 $32\sim 64\text{ KB}$ SRAM，装不下整盘的空闲块表。LittleFS 采用固定大小的滑动窗口位图（`lookahead_size`，哪怕只有 $16\text{ Bytes} = 128\text{ bits}$），扫描全盘块引用时只记录当前窗口内的 $128$ 个物理块是否空闲，用完后再滑动到下一个窗口——无论外部挂载的是 $1\text{ MB}$ 还是 $64\text{ MB}$ Flash，RAM 消耗始终锁定在开发者配置的**固定几百字节～几 KB 常数**，绝不发生 `malloc` 碎片崩溃！

### 1.2 嵌入式三大文件系统横评

| 对比维度 | **LittleFS** | **FatFs (FAT16/32)** | **SPIFFS** |
|---|---|---|---|
| **任意时刻掉电一致性** | **极高**（元数据对 + COW + CRC-32C 原子提交） | **差**（原地覆写 FAT 表，断电易毁盘，仅适用于带 FTL 保护或掉电电容的 SD 卡） | 中（无目录树，极端掉电仍可能残留孤儿页） |
| **动态磨损均衡** | **内置**（`block_cycles` 强制搬迁热块 + 全局轮转分配） | **无**（热扇区迅速磨穿 NOR Flash） | 内置静态磨损均衡 |
| **RAM 占用特性** | **严格静态有界**（约 `2 × cache_size + lookahead_size`，典型 $1\sim 4\text{ KB}$） | 中（需扇区缓冲 $512\text{ B}\sim 4\text{ KB}$） | 随文件与块数增大而增长 |
| **PC 读卡器直读兼容** | 不支持（需串口/USB MSC 导出或主机工具解析） | **原生全平台兼容** | 不支持 |

---

## 2. 最小可跟算例：W25Q64（8 MB NOR Flash）磨损均衡寿命与写入放大账本

某工业温湿度与电能记录仪挂载一颗 **Winbond W25Q64JV** SPI NOR Flash[3]：
- 总容量 $V_{\text{total}} = 8\text{ MB}$（$N_{\text{blocks}} = 2,048$ 个物理擦除扇区，单块擦除大小 `block_size` $= 4,096\text{ B}$，编程页 `prog_size` $= 256\text{ B}$）；
- 标称单扇区最小擦写寿命 $E_{\text{max}} = 100,000\text{ cycles}$；
- 业务负载：每 **$10\text{ s}$** 采集一条 $64\text{ B}$ 二进制记录并调用 `lfs_file_sync()` 强制落盘（每天 $8,640$ 次落盘，每年 $3,153,600$ 次落盘），保留最近 $4\text{ MB}$ 循环历史文件（其余 $4\text{ MB}$ 留作系统冗余、OTA 镜像与磨损均衡缓冲池）。

### 2.1 第一步：反例——如果直接用 FatFs 无磨损均衡原地写

每次 `f_sync()` 都会更新文件大小与目录项所在的同一块 $4\text{ KB}$ 固定扇区（触发 $1$ 次 $4\text{ KB}$ 擦除）：

$$T_{\text{life, FatFs}} = \frac{100,000\text{ cycles}}{8,640\text{ erases/day}} = \mathbf{11.57\text{ 天！}}$$

不到两周，Flash 的根目录扇区就会彻底磨穿报错！

### 2.2 第二步：改用 LittleFS（配置 `block_cycles = 500`，全盘 $1,024$ 个可轮转空余数据/元数据块）

1. **元数据追加写压缩擦除次数**：单次 `lfs_file_sync()` 更新文件长度 Tag 仅向当前 $4\text{ KB}$ 元数据块末尾追加约 $16\text{ Bytes}$（无需擦除！），一个 $4\text{ KB}$ 元数据块在触发压实擦除前可连续承受约 $\lfloor 4000 / 16 \rfloor = \mathbf{250\text{ 次}}$ 同步提交！因此每天 $8,640$ 次落盘仅引起元数据压实擦除 $\frac{8640}{250} \approx \mathbf{34.6\text{ 次/天}}$！
2. **文件数据块写入擦除**：每条记录 $64\text{ B}$，在 `prog_size = 256 B` 对齐下（或者攒 4 条满 1 页写入，若每次强制单条落盘按最坏写放大 $256\text{ B/次}$ 计），每天写入物理数据量 $8,640 \times 256\text{ B} = 2.212\text{ MB/天}$，折合消耗 $4\text{ KB}$ 物理擦除块 $\frac{2.212\text{ MB}}{4\text{ KB}} = \mathbf{540\text{ 块擦除/天}}$。
3. **全盘动态磨损均衡后的理论极限寿命**：
    全盘每天合计总物理块擦除次数 $E_{\text{day}} = 34.6 + 540 = 574.6\text{ 块/天}$；均匀轮转分布在 $1,024$ 个自由参与均衡的块池中，单块每天平均仅承受 $\frac{574.6}{1024} = \mathbf{0.561\text{ 次擦除/天}}$：

    $$T_{\text{life, LittleFS}} = \frac{100,000\text{ cycles}}{0.561\text{ erases/(block}\cdot\text{day)}} \approx 178,253\text{ 天} \approx \mathbf{488\text{ 年！}}$$

    即使考虑不完美均衡因子 $2\times$ 与更小的 $1\text{ MB}$ 空间，寿命仍远超 $20$ 年产品生命周期——相比 FatFs 实现了超过 **$10,000$ 倍**的存储可靠性跨越！

---

## 3. 移植核心：必须实现的 4 个底层块设备回调与静态缓冲区配置

```c
#include "lfs.h"

/* 静态分配缓冲, 零动态堆碎片: cache_size 必须为 read_size/prog_size 整数倍 */
static uint8_t lfs_read_buf[256];
static uint8_t lfs_prog_buf[256];
static uint8_t lfs_lookahead_buf[32]; /* 32 Bytes = 256 块滑动扫描窗口 */

static int w25q_read(const struct lfs_config *c, lfs_block_t block,
                     lfs_off_t off, void *buffer, lfs_size_t size) {
    uint32_t addr = block * c->block_size + off;
    return spi_flash_read(addr, buffer, size) == 0 ? LFS_ERR_OK : LFS_ERR_IO;
}

static int w25q_prog(const struct lfs_config *c, lfs_block_t block,
                     lfs_off_t off, const void *buffer, lfs_size_t size) {
    uint32_t addr = block * c->block_size + off;
    return spi_flash_page_program(addr, buffer, size) == 0 ? LFS_ERR_OK : LFS_ERR_IO;
}

static int w25q_erase(const struct lfs_config *c, lfs_block_t block) {
    return spi_flash_sector_erase_4k(block * c->block_size) == 0 ? LFS_ERR_OK : LFS_ERR_IO;
}

static int w25q_sync(const struct lfs_config *c) {
    return spi_flash_wait_busy_clear() == 0 ? LFS_ERR_OK : LFS_ERR_IO;
}

const struct lfs_config g_lfs_cfg = {
    .read  = w25q_read,
    .prog  = w25q_prog,
    .erase = w25q_erase,
    .sync  = w25q_sync,
    .read_size      = 16,
    .prog_size      = 256,   /* 对齐 W25Q64 256B 页编程, 严禁不对齐跨页写! */
    .block_size     = 4096,  /* 对齐 4KB 最小物理擦除扇区 */
    .block_count    = 2048,  /* 8 MB 总空间 */
    .cache_size     = 256,
    .lookahead_size = 32,
    .block_cycles   = 500,   /* 元数据对满 500 次擦除强制异地搬迁均衡 */
    .read_buffer      = lfs_read_buf,
    .prog_buffer      = lfs_prog_buf,
    .lookahead_buffer = lfs_lookahead_buf,
};
```

---

## 4. 失效边界与工程代价

1. **单目录挂载海量文件导致遍历与打开呈 $O(N)$ 退化**：LittleFS 的目录元数据对默认按链表串联存储所有文件头。如果在根目录下平铺塞入超过 **$500\sim 1000$ 个零碎小文件**，每次 `lfs_file_open()` 都要顺着元数据链表扫描校验 CRC，打开耗时与元数据压实抖动会飙升到数十乃至数百毫秒！工程上应把高频传感器样本合并为按天/按小时切分的固定长度二进制大文件，控制单目录文件数 $< 100$。
2. **磁盘占用率超过 $85\%\sim 90\%$ 后磨损均衡骤降**：由于 COW 机制在覆盖修改一个 $200\text{ KB}$ 配置文件时，新副本落盘完成前旧副本不能释放，磁盘必须始终保留大于“最大单文件体积 + $2\sim 4$ 个元数据块”的绝对空闲余量；且空闲块越少，可参与轮转的磨损均衡池越小，应由应用层定时环形淘汰旧日志，将占用率硬限制在 **$80\%$ 以下**。
3. **未关文件缓存丢数据与多线程锁缺失**：`lfs_file_write()` 在写满 `cache_size`（如 $256\text{ B}$）前数据仅驻留在 RAM 缓冲中，若此时掉电，尚未刷盘的尾字节仍会丢失（文件系统保持完好一致，但最后几条未 `sync` 的记录回滚），关键配置改完必须显式调用 `lfs_file_sync()` 或 `lfs_file_close()`；此外在 FreeRTOS/Zephyr 多任务并发访问时，必须在编译选项开启 `LFS_THREADSAFE` 并在 `lfs_config` 中注入互斥锁 `lock`/`unlock` 回调。

## 参考文献

[1] ARM Ltd. / C. Haster, *littlefs: A little fail-safe filesystem designed for microcontrollers — Technical Design Specification (`DESIGN.md`)*, GitHub `littlefs-project/littlefs`, v2.9, 2024.
[2] ARM Mbed OS, *LittleFileSystem Architecture and Power-Loss Resilience White Paper*, Arm Holdings, 2018.
[3] Winbond Electronics Corp., *W25Q64JV: 3V 64M-Bit Serial Flash Memory with Dual/Quad SPI Datasheet*, Rev. K, 2021.
