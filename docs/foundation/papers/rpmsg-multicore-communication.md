---
schema_version: '1.0'
id: rpmsg-multicore-communication
title: RPMsg多核异构通信在IoT SoC中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - rtos-ipc-mechanisms-survey
  - embedded-linux-vs-rtos-iot
tags:
  - RPMsg
  - remoteproc
  - 异构多核
  - OpenAMP
  - virtio
  - AMP
  - IoT SoC
---
# RPMsg多核异构通信在IoT SoC中的应用

在工业 PLC 边缘网关、智能电机驱动HMI 一体机与自动驾驶/具身智能底盘控制器中，系统往往同时面临两类相互冲突的软件需求：一方面需要运行完整的嵌入式 Linux 承载 TCP/IP、TLS 安全云连接、容器化推理与 Qt 图形界面；另一方面又需要微秒级确定性硬实时响应（如 $20\text{ kHz}$ FOC 电机电流环、高速 ADC DMA 采样或 $1\text{ ms}$ 工业现场总线同步），而标准 Linux 内核的页表缺页、调度延迟与垃圾回收随时可能引入数毫秒抖动。

现代异构多核 IoT SoC（如 ST `STM32MP1`、NXP `i.MX 8M Plus`、TI `AM62x`）在同一颗硅片内同时封装了运行 Linux 的 **Cortex-A 应用核**与运行 FreeRTOS/Zephyr/裸机的 **Cortex-M / Cortex-R 实时核**，构成**非对称多处理（AMP）**系统。如果工程师土法手写一块裸共享内存加几个全局标志位来做核间通信，很快就会在 Cache 一致性脏数据、多服务并发覆写、大核重启后小核状态失步等并发死锁中焦头烂额。**RPMsg（Remote Processor Messaging）**与 **remoteproc**（Linux 内核原生标准框架，RTOS 侧对应 **OpenAMP / RPMsg-Lite**）用基于 `virtio` 无锁双环形队列 + 硬件邮箱中断的标准协议栈彻底解决了异构多核生命周期管理与多通道消息路由问题。

---

## 1. RPMsg + remoteproc 四层协议栈与无锁 VRing 共享内存机理

### 1.1 分层架构：如何复用同一条物理链路？

```text
┌─────────────────────────────────────┐         ┌──────────────────────────────────────┐
│    主核 Cortex-A (Linux Kernel)      │         │    协核 Cortex-M / R (FreeRTOS/裸机) │
│  [应用层: /dev/rpmsg0, rpmsg_char]   │         │  [应用任务: 传感采样 / 电机闭环任务]   │
├─────────────────────────────────────┤         ├──────────────────────────────────────┤
│  RPMsg Bus & Named Endpoints (端口)  │◄══逻辑══►│  OpenAMP / RPMsg-Lite Endpoints      │
│  ("rpmsg-tty", "sensor-ctrl", ...)  │  复用    │  (动态名称服务公告 Name Service NS)   │
├─────────────────────────────────────┤         ├──────────────────────────────────────┤
│  virtio-rpmsg 传输层 (vring0/vring1) │         │  virtio-vring 轻量实现               │
├─────────────────────────────────────┤         ├──────────────────────────────────────┤
│  remoteproc 固件加载/启停/看门狗恢复  │         │  Resource Table (.resource_table ELF)│
└──────────────────┬──────────────────┘         └───────────────────┬──────────────────┘
                   │          共享片上 SRAM / DDR 保留区             │
                   ▼       (必须配置为 Non-Cacheable / 显式刷洗!)     ▼
        ┌───────────────────────────────────────────────────────────────────┐
        │   VRing0 (A -> M)  │  VRing1 (M -> A)  │  Fixed Buffer Pool (N×512B)│
        └────────────────────┴───────────────────┴──────────────────────────┘
                   ▲                                                ▲
                   └────────── 硬件核间邮箱中断 (IPCC / MU) ──────────┘
```

### 1.2 无锁单生产者—单消费者（SPSC）双环机制

RPMsg 底层复用虚拟化标准的 **`virtio` 环形描述符队列（VRing）**，每个传输方向分配一条独立 VRing（如 `vring0` 专供 A 核发给 M 核，`vring1` 专供 M 核发给 A 核）。每条 VRing 包含三张数据结构表：
1. **Descriptor Table（描述符表）**：存放 $N$ 个共享缓冲块的物理基地址 `addr` 与长度 `len`（标准默认每个缓冲块 **$512\text{ Bytes}$**，其中 $16\text{ Bytes}$ 为 `rpmsg_hdr` 路由头，净有效载荷上限 **$496\text{ Bytes}$**）；
2. **Available Ring（可用环，仅由发送核写 `idx`、接收核读）**：发送核填完数据并执行内存写屏障（`DMB`）后，将描述符索引写入 Available 环并递增 `avail->idx`，随后写硬件邮箱寄存器（如 STM32MP1 `IPCC` 或 i.MX8 `MU`）向对端发出门铃中断（Doorbell IRQ）；
3. **Used Ring（已用环，仅由接收核写 `idx`、发送核读）**：接收核读完数据后，把释放的描述符索引写入 Used 环并递增 `used->idx`，归还缓冲池。

因为 **Available 环与 Used 环的写权限在物理核之间严格互斥**，跨异构核通信完全不需要跨总线的硬件自旋锁（避免了 Cortex-A 与 Cortex-M 之间因独占监视器不互通导致的锁死）！

### 1.3 `remoteproc` 固件加载与 `.resource_table` 握手契约

Linux 内核通过 `remoteproc` 子系统以标准化 `sysfs` 接口控制协核全生命周期：
- 向 `/sys/class/remoteproc/remoteproc0/firmware` 写入实时核编译产出的 `.elf` 文件名，向 `state` 写入 `start`；
- Linux 解析 ELF 文件内专门的 `.resource_table` 段——该表由实时核固件声明自己需要多大共享内存、多少个 VRing 缓冲块、虚拟设备 ID 以及崩溃追踪日志缓冲区（`trace0`）；
- Linux 根据资源表在设备树（Device Tree）预留的 `reserved-memory` 物理地址中分配 `vdev0vring0`、`vdev0vring1` 和 `vdev0buffer`，写回物理地址到 `.resource_table`，然后释放协核复位引脚；
- 协核启动完成后，向固定保留端口 `0x35`（Name Service Announcement）发送包含自身端点名称字符串（如 `"rpmsg-sensor-ch"`）的公告帧，触发 Linux 自动匹配并 `probe()` 对应的内核驱动或用户态 `/dev/rpmsgX` 字符设备。

---

## 2. 最小手算算例：RPMsg 载荷开销、共享内存占用与零拷贝大数据分流边界

### 2.1 算例一：标准 RPMsg 双环缓冲池内存账本与 $1\text{ kHz}$ 传感器流吞吐校验

设在 STM32MP157 平台上配置默认参数：单缓冲块尺寸 $B = 512\text{ Bytes}$（头 $16\text{ B}$ + 最大载荷 $496\text{ B}$），双向各分配 $N = 128$ 个描述符槽位（合计 $256$ 个缓冲块）：

1. **共享内存精确占用**：
   - 数据缓冲池：`256 × 512 B = 131,072 Bytes`（**$128\text{ KB}$**）；
   - 两条 VRing 元数据区（每条按 $4\text{ KB}$ 页对齐含 Desc + Avail + Used 环）：`2 × 4 KB = 8 KB`；
   - 总计仅需在设备树预留 **$136\sim 144\text{ KB}$** 共享 SRAM / DDR。
2. **传输 1 kHz 工业 IMU + 电机状态帧的带宽利用率**：
   假设 Cortex-M4 实时核每 $1\text{ ms}$ 打包 1 帧 $64\text{ B}$ 控制遥测数据发往 Linux（净速率 $64\text{ KB/s}$），每帧连头占 $80\text{ B}$：
   - 若每帧都发 1 次邮箱中断，Linux 端每秒需响应 **$1000$ 次硬中断 + 软中断上下文切换**（占用单核 Cortex-A7 约 $3\%\sim 5\%$ CPU 调度开销）；
   - 若在 M4 端每 **$7$ 帧聚合打包为 1 个 RPMsg 包**（$7 \times 64 = 448\text{ B} < 496\text{ B}$ 最大载荷），邮箱中断频率立降 $7$ 倍至 **$143\text{ Hz}$**，传输延迟仍控制在 $7\text{ ms}$ 以内！

### 2.2 算例二：为什么千万不要用标准 RPMsg 直接搬运高速音频/原始波形流？

假设 Cortex-M7 以 $200\text{ kSPS}$ 采集 16-bit 8 通道工业振动波形，持续数据率高达 $200,000 \times 2 \times 8 = \mathbf{3.2\text{ MB/s}}$：
- 若强行拆分成 $496\text{ B}$ 的 RPMsg 消息包逐个拷贝发送：每秒需触发 $\frac{3,200,000}{496} = \mathbf{6,452\text{ 次/秒}}$ 的中断与双端内存拷贝，不仅把 M7 与 Linux 内核拖进中断风暴，还极易打满 VRing 丢包！
- **工业标准零拷贝大流架构（Control Plane + Data Plane 分离）**：在设备树额外预留一块 $1\sim 4\text{ MB}$ 的 **DMA-BUF / 共享环形大缓冲（Shared Ring Buffer）**，M 核用硬件 DMA 直接将 $64\text{ KB}$ 一整块原始波形写入共享大缓冲，写完后**只通过 RPMsg 发送一条仅 $16\text{ Bytes}$ 的控制描述符消息** `{phys_offset, byte_len, seq_id}`！中断频率瞬间从 $6452\text{ Hz}$ 暴跌至 **$50\text{ Hz}$**，且全程零数据拷贝。

---

## 3. 参考配置与代码：Linux 设备树预留内存与 Cortex-M 端 RPMsg-Lite 零拷贝收发

### 3.1 Linux 设备树（Device Tree）强制 `no-map` 保留内存片段

```dts
reserved-memory {
    #address-cells = <1>;
    #size-cells = <1>;
    ranges;

    /* 必须声明 no-map: 彻底禁止 Linux 内存管理单元 (MMU) 将该物理区映射进普通带 Cache 的线性页表! */
    vdev0vring0: vdev0vring0@10040000 {
        compatible = "shared-dma-pool";
        reg = <0x10040000 0x1000>;
        no-map;
    };
    vdev0vring1: vdev0vring1@10041000 {
        compatible = "shared-dma-pool";
        reg = <0x10041000 0x1000>;
        no-map;
    };
    vdev0buffer: vdev0buffer@10042000 {
        compatible = "shared-dma-pool";
        reg = <0x10042000 0x4000>;
        no-map;
    };
};
```

### 3.2 Cortex-M 实时核端（NXP `RPMsg-Lite` 零拷贝发送模式）

```c
#include <stdint.h>
#include <string.h>
#include "rpmsg_lite.h"
#include "rpmsg_ns.h"

#define LOCAL_EPT_ADDR   30U
#define REMOTE_EPT_ADDR  40U

typedef struct __attribute__((packed)) {
    uint32_t seq_id;
    uint32_t shm_offset;
    uint32_t payload_bytes;
    uint32_t crc32;
} dma_chunk_notify_t;

/* 使用零拷贝 API (rpmsg_lite_alloc_tx_buffer + send_nocopy) 直接在共享内存原地构造消息, 省去中间栈拷贝 */
int mcore_notify_dma_chunk(struct rpmsg_lite_instance *rpmsg_inst,
                           struct rpmsg_lite_endpoint *local_ept,
                           uint32_t seq, uint32_t offset, uint32_t bytes, uint32_t crc) {
    uint32_t max_len = 0;
    void *tx_buf = rpmsg_lite_alloc_tx_buffer(rpmsg_inst, &max_len, RL_BLOCK);
    if (!tx_buf || max_len < sizeof(dma_chunk_notify_t)) {
        return -1;
    }

    dma_chunk_notify_t *msg = (dma_chunk_notify_t *)tx_buf;
    msg->seq_id        = seq;
    msg->shm_offset    = offset;
    msg->payload_bytes = bytes;
    msg->crc32         = crc;

    /* 内部自动插入数据内存屏障 (__DMB) 并触发硬件 MU/IPCC 邮箱中断通知 Linux */
    return rpmsg_lite_send_nocopy(rpmsg_inst, local_ept, REMOTE_EPT_ADDR,
                                  tx_buf, sizeof(dma_chunk_notify_t));
}
```

---

## 4. 异构多核调试常见死穴与失效边界

1. **Cache 一致性撕裂导致“收到全零或上一帧陈旧数据”**：Cortex-A 核带有复杂的 L1/L2 数据缓存（D-Cache），高端 Cortex-M7 也带有独立 D-Cache，而大多数入门/中端 SoC 的 A 核与 M 核之间**没有硬件缓存一致性互联（如 ACE/CHI）**！如果共享内存区忘了在 Linux 设备树标记 `no-map`（或 M7 端忘了在 MPU 中将该段内存配置为 `Normal Non-Cacheable / Strongly Ordered`），A 核写完消息后数据还躺在其私有的 L1 D-Cache 里没刷进 DDR，M 核一收到中断直接读物理内存读到的全是旧垃圾数据！**铁律**：共享 VRing 与大缓冲要么两核均配置为 **Non-Cacheable**，要么发送前显式 `DCache_Clean`、接收前显式 `DCache_Invalidate` 并配内存屏障。
2. **外设归属冲突（Resource Conflict）引发无声死机**：Linux 启动时会按照设备树初始化全部启用的外设引脚与时钟。如果 `SPI2` 与 `TIM3` 已经划归 Cortex-M 实时核独占控制，却忘了在 Linux 设备树中将其设为 `status = "disabled"`，Linux 驱动会在开机瞬间重置 `SPI2` 寄存器并关闭其父级时钟门控，直接令实时核发生总线错误崩溃！
3. **主核 Linux 内核崩溃/重启时的协核孤岛状态**：在工业控制中，即便 Linux 因网络栈 OOM 崩溃或 OTA 升级重启，Cortex-M 实时核往往必须保持不间断运行控制电机与阀门安全。此时实时核不能把 `rpmsg_lite_send()` 写成无限死等 `RL_BLOCK`——一旦 Linux 挂掉停止回收 `Used Ring`，阻塞发送会直接拖死实时核控制环路！实时控制任务必须使用非阻塞超时发送（`RL_DONT_BLOCK`），并在检测到通道心跳超时后自动进入安全本地自治态等待 Linux 复联。

---

## 参考文献

1. Linux Kernel Documentation, *Remote Processor Messaging (rpmsg) Framework* & *Remote Processor Framework (remoteproc)*, kernel.org, 2024.
2. OpenAMP Project (Linaro / Xilinx / ST / NXP), *Open Asymmetric Multi-Processing (OpenAMP) Specification & Library*, GitHub `OpenAMP/open-amp`, 2023.
3. OASIS Standard, *Virtual I/O Device (VIRTIO) Version 1.2* (Section 2.7: Split Virtqueues — Descriptor, Available, and Used Rings), 2022.
4. STMicroelectronics, *AN5617: STM32MP1 Series Inter-Processor Communication (IPCC / OpenAMP / RPMsg)*, Application Note Rev 2, 2021.
5. NXP Semiconductors, *RPMsg-Lite User's Guide & Zero-Copy Buffer Management*, MCUXpresso SDK Documentation, 2023.
