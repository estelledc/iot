---
schema_version: '1.0'
id: embedded-fat-filesystem
title: 嵌入式FAT文件系统FatFs移植与SD卡操作
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 16
prerequisites:
  - sd-emmc-storage-embedded
  - littlefs-filesystem-embedded
tags:
  - FatFs
  - FAT32
  - SD卡
  - SPI
  - SDIO
  - 数据记录
  - 嵌入式文件系统
---

# 嵌入式FAT文件系统FatFs移植与SD卡操作

车载黑匣子、气象野外记录仪或医疗 Holter 连续心电采集仪，需要把每天几百兆字节的传感器原始波形存入 MicroSD 卡，并让运维人员拔卡插进普通 Windows/macOS 电脑就能直接双击打开 CSV/BIN 文件。如果直接裸写 SD 卡物理扇区，电脑根本不认盘；而嵌入式 MCU（几十 KB SRAM）又跑不动 Linux VFS。

**ChaN FatFs** 是嵌入式领域事实标准的开源通用 FAT/exFAT 文件系统模块（纯 ANSI C 编写，代码与底层存储介质完全解耦，最小配置仅需约 **$5\text{–}12\text{ KB}$ Flash 与 $1\text{ KB}$ 工作区 SRAM**）。但把 FatFs 移植到真实量产设备里，80% 的现场故障不在“挂不上盘”，而在**单扇区碎写导致 SD 卡写速跌成龟速**与**电池拔出瞬间掉电把 FAT32 分配表彻底破坏成 `RAW` 乱码盘**。

---

## 1. FatFs 分层架构与 `diskio.c` 底层五函数移植契约

FatFs 通过极其干净的五函数块设备接口层（`diskio.h / diskio.c`）将上层文件 API（`f_mount / f_open / f_write / f_sync`）与底层物理总线（SPI、4-bit SDIO/SDMMC 或 USB MSC）完全隔离：

```text
用户应用层:  f_mount() / f_open() / f_write() / f_sync() / f_close()
                                  │
FatFs 核心层 (ff.c, 平台无关): 解析 MBR/BPB 引导扇区 ──► 查 FAT32 簇链 ──► 算物理 LBA 扇区号
                                  │  (统一按 512 字节扇区 LBA 调度)
底层块接口层 (diskio.c, 开发者实现):
  1. disk_initialize(pdrv) : 上电初始化 SD 卡 (CMD0 -> CMD8 -> ACMD41 判定 SDSC/SDHC 块寻址)
  2. disk_status(pdrv)     : 返回卡插入与就绪状态标志
  3. disk_read(pdrv, buff, sector, count)  : 读连续 count 个 512B 扇区 (单块 CMD17 / 多块 CMD18)
  4. disk_write(pdrv, buff, sector, count) : 写连续 count 个 512B 扇区 (单块 CMD24 / 多块 CMD25)
  5. disk_ioctl(pdrv, cmd, buff)           : CTRL_SYNC(等待卡内部编程结束!), GET_SECTOR_COUNT
                                  │
硬件外设层:  SPI (1-bit, 引脚少)  或  SDMMC / SDIO (4-bit 并行 + DMA, 高速)
```

### 1.1 SPI 模式 vs 4-bit SDIO 模式带宽精算

| 硬件接口模式 | 有效引脚数 | 典型时钟 | 理论总线带宽 | 考虑卡内部写擦延迟后实测连续写入速率 | 适用场景 |
|--------------|-----------|----------|--------------|--------------------------------------|----------|
| **SPI 模式 (1-bit)** | 4 根（CS/SCK/MOSI/MISO） | $18\text{–}25\text{ MHz}$ | $2.25\text{–}3.12\text{ MB/s}$ | **$0.4\text{–}1.5\text{ MB/s}$**（每块均有协议轮询开销） | 温湿度/GPS 低速日志、无 SDIO 外设的低端 MCU |
| **SDIO 4-bit + DMA** | 6 根（CLK/CMD/D0–D3） | $24\text{–}50\text{ MHz}$ | $12.0\text{–}25.0\text{ MB/s}$ | **$4.0\text{–}14.0\text{ MB/s}$**（多块 DMA 写入） | 高速多通道振动采样、音频/MJPEG 视频本地录存 |

### 1.2 最小 `disk_write()` 与 `CTRL_SYNC` 移植要点（STM32 SDMMC DMA 示例）

```c
#include "diskio.h"
#include "stm32f4xx_hal.h"

extern SD_HandleTypeDef hsd;
extern volatile uint8_t sd_tx_cplt; /* 由 HAL_SD_TxCpltCallback 置 1 */

DRESULT disk_write(BYTE pdrv, const BYTE *buff, LBA_t sector, UINT count) {
    if (pdrv != 0 || count == 0) return RES_PARERR;

    /* 注意：在 Cortex-M7 (带 D-Cache) 芯片上，启动 DMA 前必须执行 SCB_CleanDCache_by_Addr!
     * 且 SDMMC 内部 IDMA 要求 buff 地址 4 字节对齐，非对齐缓冲区须拷贝至对齐中转区 */
    sd_tx_cplt = 0;
    if (HAL_SD_WriteBlocks_DMA(&hsd, (uint8_t *)buff, (uint32_t)sector, count) != HAL_OK) {
        return RES_ERROR;
    }

    uint32_t t0 = HAL_GetTick();
    while (!sd_tx_cplt) {
        if ((HAL_GetTick() - t0) > 2000U) return RES_ERROR;
    }
    /* 关键：DMA 搬完只代表数据进卡内 RAM 缓存，必须轮询等待 SD 卡内部 NAND 编程回退到 TRANSFER 状态! */
    while (HAL_SD_GetCardState(&hsd) != HAL_SD_CARD_TRANSFER) {
        if ((HAL_GetTick() - t0) > 2000U) return RES_ERROR;
    }
    return RES_OK;
}
```

---

## 2. 为什么每采一行写 32 字节会把 SD 卡拖慢 50 倍并迅速写坏？

很多日志固件在采集循环里每次拼出 32 字节 CSV 文本就调一次 `f_write(&fil, line, 32, &bw)` 紧接着调 `f_sync(&fil)`：
1. **写放大（Write Amplification）灾难**：SD 卡内部物理存储是 NAND Flash，最小物理擦除块（Allocation Unit, AU）高达 **$4\text{ MB}$**，最小页编程单元是 $8\text{–}16\text{ KB}$。每次 `f_sync()` 强制刷写 512 字节文件数据扇区 + 512 字节 FAT 分配表扇区 + 512 字节目录项更新大小（共 3 次随机单块写入），会触发卡内 FTL 控制器频繁搬迁整块物理页，导致单次 `f_sync()` 偶发卡顿 **$150\text{–}500\text{ ms}$**（把正在采样的实时 FIFO 冲溢出丢数！），并造成高达 **$256\times$ 的写放大**。
2. **正确的高吞吐双缓冲攒批写入策略（Cluster-Aligned Buffering）**：
   - 在片上 SRAM 中开辟两块与簇边界或大页对齐的乒乓缓冲（例如各 **$4\text{ KB}$ 或 $8\text{ KB}$**，即 $8\text{–}16$ 个连续扇区）；
   - 采集任务只往内存写缓冲里拼数据（零卡顿微秒级返回）；写满 $4\text{ KB}$ 后由低优先级存储任务一次性调用 `f_write(&fil, buf, 4096, &bw)`，触发底层高速多块命令 `CMD25` 连续写入，并按需每隔数秒或写满 $64\text{ KB}$ 再调一次 `f_sync()` 更新目录项；
   - **进阶提速绝招——`f_expand()` 预分配连续簇**：打开新日志文件时直接调用 FatFs 内置的 `f_expand(&fil, 10*1024*1024, 1)` 一次性在 FAT 表中锁定 $10\text{ MB}$ 物理连续簇，后续整段记录过程**完全不再回头随机修改 FAT 表**，消除 $90\%$ 的写卡顿毛刺！

---

## 3. FAT32 掉电损坏根源与防变砖工程方案

FAT32 诞生于 1996 年，**本身完全没有日志事务（Journaling）或写时复制（Copy-on-Write）机制**！在执行 `f_sync()` 期间，FatFs 需要先后写三个不同物理位置：**数据扇区 $\to$ FAT1/FAT2 簇链 $\to$ 目录项文件长度**。一旦在中间任意一步电池被拔掉：
- 轻则最新写入的数据变成孤立碎片簇（`LOST.DIR`），文件长度仍显示为 `0 Bytes`；
- 重则正在改写的 FAT 表扇区半截损坏，插上 PC 后 Windows 弹出“需要格式化驱动器”，整张卡几十天的数据全军覆没。

**量产级工业数据记录仪的三道护城河**：
1. **硬件掉电预警 + 储能电容（Power-Fail Holdup）**：主电源入口用比较器监测输入跌落（比 $3.3\text{ V}$ 跌落早 $10\text{–}30\text{ ms}$ 触发高优先级中断），靠板载超级电容或 $1000\text{ }\mu\text{F}$ 储能电解电容维持 $100\text{–}200\text{ ms}$ 供电，中断内立刻停止新采集并完整收尾当前 `f_sync()` 后优雅卸载文件系统。
2. **多文件轮转切片（Log Rotation）**：绝不把 1 个月的数据全往同一个 `data.csv` 里追加！按小时或每 $10\text{ MB}$ 关闭当前文件并新建 `20261225_14.bin`，即使极端异常断电，也最多损失当前未关闭的最后 1 个切片，历史已关闭文件 100% 完好。
3. **存储架构分工边界（FatFs vs LittleFS）**：**片上或板载焊接式 SPI NOR Flash（存储设备配置、证书、OTA 镜像、关键日志）严禁使用 FatFs**，应一律采用原生支持掉电原子性写时复制与动态磨损均衡的 **LittleFS**；**唯有需要插拔 SD 卡直接对接 PC 读卡器的大容量外部存储**，才使用 FatFs（并在 `ffconf.h` 中对 $> 32\text{ GB}$ SDXC 卡按需开启 `FF_FS_EXFAT = 1`）。

---

## 参考文献

1. ChaN. (2024). *FatFs — Generic FAT Filesystem Module Documentation & Application Note* (`http://elm-chan.org/fsw/ff/`).
2. SD Association. (2022). *SD Specifications Part 1: Physical Layer Simplified Specification* (Version 9.00: SPI Mode, SD Bus Mode, CMD17/18/24/25 & Busy Signaling).
3. Microsoft Corporation. (2000). *FAT32 File System Specification (FAT: General Overview of On-Disk Format)*.
4. Arm Mbed / LittleFS Project. (2023). *LittleFS Design Specification* (Power-Loss Resilience & Wear Leveling Comparison vs FAT).
