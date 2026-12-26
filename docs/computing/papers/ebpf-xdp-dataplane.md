---
schema_version: '1.0'
id: ebpf-xdp-dataplane
title: eBPF/XDP 数据平面编程在 IoT 网关中的应用
layer: 4
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - realtime-linux-preempt-rt
  - service-mesh-edge
tags:
  - eBPF
  - XDP
  - Cilium
  - DDoS防护
  - IoT网关
  - libbpf
  - AF_XDP
---
# eBPF/XDP 数据平面编程在 IoT 网关中的应用

工业与园区边缘网关常见硬件配置为 2–4 核 ARM Cortex-A53/A72（主频 1.2–1.8 GHz，无大容量三级缓存）、512 MiB–2 GiB LPDDR4 内存，千兆以太网口同时汇聚上千台传感器的 UDP/CoAP/MQTT 报文，并直接暴露在车间局域网或公网边缘。当网内某台固件故障的 PLC 产生广播风暴，或外网涌入 64 Bytes 最小帧的 UDP 扫描洪泛时（1 Gbps 线速可达 $1.488\text{ Mpps}$），传统的 `iptables` / `nftables` 防火墙会迅速拖垮整台网关。

根本原因不在规则匹配算法本身，而在**数据包进入过滤钩子的时机太晚**：内核必须先由网卡驱动完成 DMA 映射同步，在软中断（`NET_RX_SOFTIRQ`）中调用 `__alloc_skb()` 动态分配并初始化超过 256 Bytes 的 `struct sk_buff` 控制块，建立协议头指针与引用计数，之后才能走到 Netfilter 的 `NF_INET_PRE_ROUTING` 钩子把包丢掉。高频分配和释放 `sk_buff` 就会耗尽单核全部时钟周期，导致合法的 Modbus-TCP 控制指令与 MQTT 心跳在网卡环形队列（RX Ring）溢出丢失。

**eBPF（extended Berkeley Packet Filter）** 与 **XDP（eXpress Data Path）** 将用户定义的沙箱字节码前移到网卡驱动的收包循环内部、**`sk_buff` 分配之前**直接裁决原始 DMA 内存页，用软件在通用嵌入式 CPU 上实现每秒数百万包级的过滤、限速与分流 [1, 2]。

---

## 1. XDP 在 Linux 网络收包路径中的精确位置

理解 XDP 性能来源与硬件约束的关键，是看清以太网帧从物理网口进入 Linux 内核内存的完整数据路径，以及 XDP 三种挂载模式（Offloaded、Native、Generic）各自的拦截点 [1, 5]：

```text
 物理网口 (1GbE NIC)
    │  1. 以太网帧到达，通过 PCIe/AXI DMA 写入内存 Page Pool (rx_ring 描述符队列)
    │     ┌──────────────────────────────────────────────────────────┐
    ├────▶│ [模式 A] Offloaded XDP (SmartNIC 芯片内执行，零宿主 CPU) │──▶ XDP_DROP / TX
    │     └──────────────────────────────────────────────────────────┘
    ▼
 硬中断关闭 → 触发 NAPI poll() 驱动收包循环 (运行在软中断上下文)
    │  2. 驱动从 rx_ring 取出 DMA 缓冲区地址，栈上构造极轻量 struct xdp_buff
    │     (仅含 data / data_end / data_meta / rxq 指针，尚未分配 sk_buff！)
    │     ┌──────────────────────────────────────────────────────────┐
    ├────▶│ [模式 B] Native / Driver XDP (驱动 ndo_bpf 钩子内执行)   │
    │     └────────┬────────────┬──────────────┬──────────────┬──────┘
    │              │XDP_DROP    │XDP_TX        │XDP_REDIRECT  │XDP_PASS
    │              ▼            ▼              ▼              │
    │         原地回收重用   直接写入同网卡  送往 cpumap /     │
    │         DMA 内存页     TX Ring 发回    devmap / AF_XDP   │
    ▼◀────────────────────────────────────────────────────────┘
 3. 调用 napi_alloc_skb() 分配并初始化 struct sk_buff (>256B 元数据 + 原子计数)
    │
    ▼
 netif_receive_skb_core() 进入通用网络设备层
    │     ┌──────────────────────────────────────────────────────────┐
    ├────▶│ [模式 C] Generic / SKB XDP (无驱动支持时的兼容回退路径)   │──▶ kfree_skb()
    │     └──────────────────────────────────────────────────────────┘
    ▼
 tc ingress (cls_bpf) ──▶ Netfilter (iptables/nftables) ──▶ TCP/UDP Socket ──▶ 用户态进程
```

### 1.1 三种挂载模式与五种裁决动作

| 挂载模式 | 加载标志 | 执行位置 | `sk_buff` 分配 | 硬件与驱动前提 |
|---------|---------|---------|---------------|---------------|
| **Offloaded** | `XDP_FLAGS_HW_MODE` | 智能网卡 NPU/FPGA | 无 | 需支持 BPF 卸载的 SmartNIC（如 Netronome NFP）；嵌入式网关极少配备 |
| **Native (Driver)** | `XDP_FLAGS_DRV_MODE` | 网卡驱动 NAPI `poll()` 内 | **无（核心收益源）** | 网卡内核驱动必须实现 XDP RX 环形缓冲管理（如 `igb`、`ixgbe`、`mlx5`、`virtio_net`、新版 `stmmac`/`mvneta`） |
| **Generic (SKB)** | `XDP_FLAGS_SKB_MODE` | `netif_receive_skb_core()` | **已分配（失去免分配红利）** | 任意 Linux 网络接口均可挂载，仅用于功能验证或无驱动支持时的回退 |

XDP 程序每次执行接收一个 `struct xdp_md *ctx` 上下文（内核态映射到 `struct xdp_buff`），并返回一个 32 位整型动作码：

1. **`XDP_DROP`**：当场丢弃报文，驱动直接将当前 DMA 内存页重新放回 RX Ring 复用，无任何内存分配与释放开销。
2. **`XDP_PASS`**：放行报文，驱动随后为其分配 `sk_buff` 并送入常规 Linux TCP/IP 协议栈。
3. **`XDP_TX`**：报文在原地修改（如交换源/目的 MAC 与 IP、写入 SYN Cookie 或 CoAP 响应）后，直接推入同一张网卡的发送队列（TX Ring）发回。
4. **`XDP_REDIRECT`**：绕过内核协议栈，将帧直接重定向到另一张物理网卡（`BPF_MAP_TYPE_DEVMAP`）、另一颗 CPU 核心（`BPF_MAP_TYPE_CPUMAP`），或通过 `BPF_MAP_TYPE_XSKMAP` 零拷贝送入用户态 **`AF_XDP`** 套接字的共享内存环形队列（UMEM）[1]。
5. **`XDP_ABORTED`**：表示程序内部发生异常错误而丢包，同时触发内核 `trace_xdp_exception` 跟踪点供排障；正常业务过滤严禁返回该值。

---

## 2. eBPF 验证器（Verifier）安全证明与 CO-RE 机制

XDP 代码直接运行在内核特权态，一旦出现死循环或野指针写越界就会导致整机 Kernel Panic。Linux 内核并非靠运行时虚拟机解释隔离，而是在 `bpf(BPF_PROG_LOAD, ...)` 系统调用加载阶段，由**内核验证器（Verifier）**对 eBPF 字节码做静态形式化证明，通过后再由 **JIT 编译器**直接翻译成宿主机原生机器码（`aarch64` 或 `x86_64` 指令）[2, 4]。

### 2.1 验证器的两道静态检查门禁

eBPF 采用 64 位精简寄存器架构：拥有 `R0`–`R10` 共 11 个寄存器（`R1` 传入上下文指针，`R0` 存放返回值，`R10` 为只读栈基址指针，**调用栈总大小硬限制为 512 Bytes**）。验证器按以下规则穷举所有可执行路径 [4]：

1. **控制流有界性证明**：早期内核强制要求控制流图（CFG）为严格有向无环图（DAG），禁止一切后向跳转；Linux 5.3 起支持**有界循环（Bounded Loops）**（验证器通过抽象状态跟踪证明循环计数器在有限步内必然终止），Linux 5.17 起提供 `bpf_loop()` 辅助函数。所有可能分支展开后的验证指令遍历总数不得超过 `BPF_COMPLEXITY_LIMIT_INSNS`（Linux 5.2+ 为 $1,000,000$ 条状态指令）。
2. **寄存器类型与报文指针边界跟踪**：验证器对每条路径维护所有寄存器的抽象类型（如标量 `SCALAR_VALUE`、报文指针 `PTR_TO_PACKET`、报文尾 `PTR_TO_PACKET_END`、可空 Map 指针 `PTR_TO_MAP_VALUE_OR_NULL`）及数值上下界 `[umin, umax]`。
    - 凡是 `bpf_map_lookup_elem()` 返回的指针，**必须先做非空判断 `if (!val) return ...;`**，验证器才会将其类型晋升为可解引用的 `PTR_TO_MAP_VALUE`。
    - 凡是解引用 `PTR_TO_PACKET` 读取长度为 $L$ 的协议头，**必须在解引用前显式比较 `if ((void *)hdr + L > data_end) return ...;`**。验证器识别该不等式后，才会把该分支下 `data` 指针的安全可读范围（`range`）推进 $L$ 字节；漏写任何一层或算术写法被 LLVM 优化变形导致验证器无法推导上界，程序都会被直接拒绝加载。

### 2.2 为什么边缘网关必须用 `libbpf + CO-RE` 而非 BCC

早期 eBPF 工具链 **BCC** 在目标机器上启动时需要调用内置的 Clang/LLVM 前端，读取本地安装的完整 Linux Kernel Headers 现场编译 C 代码：不仅安装包高达数百 MiB，编译峰值内存更常突破 300–500 MiB，在 512 MiB 内存的边缘网关上会直接触发 OOM。

生产环境统一采用 **`libbpf` + CO-RE（Compile Once – Run Everywhere）** [6, 9]：
- 在云端或开发机交叉编译出仅数十 KiB 的 ELF 字节码文件（`.bpf.o`），内置字段访问重定位记录；
- 目标网关内核开启 `CONFIG_DEBUG_INFO_BTF=y`，内核镜像内嵌仅约 2–4 MiB 的紧凑二进制类型信息 `/sys/kernel/btf/vmlinux`；
- 网关侧极轻量的 C/Go/Rust 加载器（静态二进制可压至数 MiB）读取宿主 BTF，自动重定位不同内核版本间的结构体字段偏移后调用 `bpf()` 加载。

---

## 3. 代码实战：IoT 网关异常 UDP 过滤与无锁遥测上报

下面是一段符合内核验证器规范的 `libbpf` XDP C 程序（`iot_xdp_guard.bpf.c`）。它针对边缘网关完成三件事：
1. 逐层做 `data_end` 指针边界校验，正确处理带选项的**变长 IPv4 头部**（`iph->ihl * 4`）；
2. 查 `BPF_MAP_TYPE_LRU_HASH` 封禁黑名单源 IP，并拦截针对未授权高危 UDP 端口（如暴露在外的内部调试端口 `1900` SSDP 反射源或非法 Modbus-UDP 端口）的扫描包；
3. 使用 **`BPF_MAP_TYPE_PERCPU_ARRAY`** 实现多核零锁争用的包/字节计数器，并用 **`BPF_MAP_TYPE_RINGBUF`**（Linux 5.8+ 共享环形缓冲区）按 $1/1024$ 采样率向用户态推送被拦截的异常五元组，避免洪泛期间用户态告警日志反过来打爆 CPU [6, 10]。

```c
// SPDX-License-Identifier: GPL-2.0
#include <linux/bpf.h>
#include <linux/if_ether.h>
#include <linux/ip.h>
#include <linux/in.h>
#include <linux/udp.h>
#include <bpf/bpf_helpers.h>
#include <bpf/bpf_endian.h>

enum verdict_idx {
    STAT_PASS = 0,
    STAT_DROP = 1,
    STAT_MAX  = 2,
};

struct pkt_stats {
    __u64 rx_packets;
    __u64 rx_bytes;
};

struct drop_event {
    __u32 src_ip;
    __u16 dst_port;
    __u16 pkt_len;
};

/* 1. 每核独立统计数组：消除多核 cacheline 乒乓与自旋锁开销 */
struct {
    __uint(type, BPF_MAP_TYPE_PERCPU_ARRAY);
    __uint(max_entries, STAT_MAX);
    __type(key, __u32);
    __type(value, struct pkt_stats);
} xdp_stats_map SEC(".maps");

/* 2. LRU 哈希黑名单：满容量自动淘汰最久未命中源 IP，防随机源扫描撑爆网关内存 */
struct {
    __uint(type, BPF_MAP_TYPE_LRU_HASH);
    __uint(max_entries, 16384);
    __type(key, __u32);   /* IPv4 网络字节序地址 */
    __type(value, __u64); /* 封禁命中计数 */
} blocklist_ip_map SEC(".maps");

/* 3. Ring Buffer：256 KiB 环形队列向用户态守护进程异步上报采样告警 */
struct {
    __uint(type, BPF_MAP_TYPE_RINGBUF);
    __uint(max_entries, 256 * 1024);
} drop_events_rb SEC(".maps");

static __always_inline void record_stat(__u32 idx, __u64 bytes)
{
    struct pkt_stats *rec = bpf_map_lookup_elem(&xdp_stats_map, &idx);
    if (rec) {
        rec->rx_packets += 1;
        rec->rx_bytes += bytes;
    }
}

SEC("xdp")
int iot_xdp_udp_guard(struct xdp_md *ctx)
{
    void *data     = (void *)(long)ctx->data;
    void *data_end = (void *)(long)ctx->data_end;
    __u64 pkt_len  = (__u8 *)data_end - (__u8 *)data;

    /* 第一步：校验并解析 14B 以太网帧头 */
    struct ethhdr *eth = data;
    if ((void *)(eth + 1) > data_end)
        return XDP_PASS;

    if (eth->h_proto != bpf_htons(ETH_P_IP)) {
        record_stat(STAT_PASS, pkt_len);
        return XDP_PASS;
    }

    /* 第二步：校验最小 20B IPv4 头并处理变长 IHL */
    struct iphdr *iph = (void *)(eth + 1);
    if ((void *)(iph + 1) > data_end)
        return XDP_DROP;

    if (iph->ihl < 5)
        return XDP_DROP;

    __u32 ip_hdr_len = (__u32)iph->ihl * 4;
    if ((void *)iph + ip_hdr_len > data_end)
        return XDP_DROP;

    /* 查黑名单源 IP */
    __u32 src_ip = iph->saddr;
    __u64 *hit_cnt = bpf_map_lookup_elem(&blocklist_ip_map, &src_ip);
    if (hit_cnt) {
        __sync_fetch_and_add(hit_cnt, 1);
        record_stat(STAT_DROP, pkt_len);
        return XDP_DROP;
    }

    if (iph->protocol != IPPROTO_UDP) {
        record_stat(STAT_PASS, pkt_len);
        return XDP_PASS;
    }

    /* 第三步：按实际 IP 头长度定位并校验 8B UDP 头 */
    struct udphdr *udph = (void *)iph + ip_hdr_len;
    if ((void *)(udph + 1) > data_end)
        return XDP_DROP;

    __u16 dport = bpf_ntohs(udph->dest);

    /* 仅放行网关合法 IoT 数据端口：CoAP(5683/5684) 与自定义遥测 UDP(9000)
     * 并放行客户端临时响应端口 (32768-65535)，拦截其余低位端口扫描如 SSDP(1900) */
    int allowed = (dport == 5683 || dport == 5684 || dport == 9000 || dport >= 32768);
    if (!allowed) {
        record_stat(STAT_DROP, pkt_len);

        /* 按 1/1024 采样写入 RingBuf，防止 DDoS 时事件队列溢出及用户态过载 */
        if ((bpf_get_prandom_u32() & 0x3FF) == 0) {
            struct drop_event *ev = bpf_ringbuf_reserve(&drop_events_rb, sizeof(*ev), 0);
            if (ev) {
                ev->src_ip   = src_ip;
                ev->dst_port = dport;
                ev->pkt_len  = (__u16)pkt_len;
                bpf_ringbuf_submit(ev, 0);
            }
        }
        return XDP_DROP;
    }

    record_stat(STAT_PASS, pkt_len);
    return XDP_PASS;
}

char _license[] SEC("license") = "GPL";
```

---

## 4. 最小定量算例：1 Gbps 64 B 小包冲击下的指令与纳秒预算

用一组可手算的物理与微架构参数，对比传统 `iptables` 协议栈丢包与 Native XDP 丢包在边缘 ARM 网关上的单核生死线。

### 4.1 现场参数设定

- **网关硬件**：4 核 ARM Cortex-A72 处理器，主频 $f_{\text{cpu}} = 1.5\text{ GHz}$（每核每秒拥有 $1.5 \times 10^9$ 个时钟周期），配备 1 Gbps 全双工以太网口（驱动支持 Native XDP）。
- **异常流量**：外部涌入满线速的 $64\text{ Bytes}$ 最小以太网帧（14 B MAC 头 + 20 B IPv4 头 + 8 B UDP 头 + 18 B 载荷 + 4 B FCS 校验）。

### 4.2 第一步：计算线速包到达率与每包时间预算

在 IEEE 802.3 以太网物理层上，每发出一帧 $64\text{ B}$ 数据包，线缆上还必须附加 $7\text{ B}$ 前导码（Preamble）、$1\text{ B}$ 帧起始定界符（SFD）以及 $12\text{ B}$ 最小帧间间隙（IFG）。因此单包实际消耗的线缆比特数为：

$$L_{\text{wire}} = (7 + 1 + 64 + 12)\text{ Bytes} \times 8\text{ bits/Byte} = 84 \times 8 = 672\text{ bits/pkt}$$

1 Gbps（$10^9\text{ bit/s}$）网口在 64 B 小包下的理论极限包到达率 $R_{\max}$ 为：

$$R_{\max} = \frac{10^9\text{ bit/s}}{672\text{ bits/pkt}} \approx 1.4881\text{ Mpps}\quad (1,488,095\text{ pkt/s})$$

留给 CPU 处理每一个数据包的平均时间预算 $T_{\text{budget}}$ 与单核时钟周期预算 $C_{\text{budget}}$ 为：

$$T_{\text{budget}} = \frac{1}{R_{\max}} = 672\text{ ns/pkt}, \qquad C_{\text{budget}} = 672\text{ ns} \times 1.5\text{ cycles/ns} = 1008\text{ cycles/pkt}$$

### 4.3 第二步：对比两条路径的每包周期消耗

参照 Høiland-Jørgensen 等人在 CoNEXT 2018 论文（Table 2，对比 Native XDP `XDP_DROP` 24.0 Mpps vs `iptables raw DROP` 4.2 Mpps vs `iptables filter` 更低吞吐）及 Scholz 等人（IEEE NOMS 2018）的内核路径剖析 [1, 5]，将单包处理周期拆解到 $1.5\text{ GHz}$ Cortex-A72 核心上：

1. **路径一：标准内核收包 + `iptables -t filter -A INPUT -j DROP`**
    - DMA 解映射 + `napi_alloc_skb()` 分配内存与结构体清零：约 $420\text{ cycles}$；
    - 以太网与 IPv4 基础合法性检查、路由/Netfilter Hook 遍历与规则匹配：约 $1050\text{ cycles}$；
    - `kfree_skb()` 原子递减引用计数并归还 slab 内存：约 $280\text{ cycles}$；
    - **单包合计消耗**：$C_{\text{ipt}} \approx 1750\text{ cycles/pkt}$（对应耗时 $1167\text{ ns/pkt} > 672\text{ ns/pkt}$）。
    - **结果**：单核极限丢包能力仅为 $\frac{1.5 \times 10^9}{1750} \approx 0.857\text{ Mpps} < 1.488\text{ Mpps}$。负责网卡队列中断的 CPU 核心软中断（`%si`）飙至 **100%**，每秒约 $63$ 万个数据包在进入内核前就在网卡 RX Ring 溢出无差别丢弃，同网口的正常 MQTT/Modbus 业务连接全部断连超时。

2. **路径二：Native XDP（运行第 3 节的 `iot_xdp_udp_guard` 执行 `XDP_DROP`）**
    - 驱动 NAPI 循环栈上填充 `xdp_buff` 指针：约 $55\text{ cycles}$；
    - JIT 后的 eBPF 包头边界检查 + LRU Hash 查询（L1/L2 Cache 命中）+ Per-CPU 数组自增：约 $110\text{ cycles}$；
    - 原地重用 RX Ring DMA 页描述符：约 $45\text{ cycles}$；
    - **单包合计消耗**：$C_{\text{xdp}} \approx 210\text{ cycles/pkt}$（对应耗时 $140\text{ ns/pkt}$）。
    - **结果**：全量吸收 $1.488\text{ Mpps}$ 线速攻击流量仅占用单核：

        $$\text{CPU}_{\text{single-core}} = \frac{210\text{ cycles}}{1008\text{ cycles}} \approx 20.8\%$$

        （折合整机 4 核仅消耗 $5.2\%$ 算力），合法端口报文通过 `XDP_PASS` 零阻塞进入内核栈，网关业务毫秒级响应不受干扰。

---

## 5. 边缘 Kubernetes 网络数据面：Cilium 与 `AF_XDP`

除独立网关过滤外，eBPF 在边缘计算平台还有两类主流落地形态：

1. **Cilium 替代 `kube-proxy` iptables 规则链** [3]：在运行 K3s / KubeEdge 的边缘节点上，传统 `kube-proxy` 每增加一个 Kubernetes Service 就在 `iptables` 中追加多条线性匹配规则，规则更新需全量序列化锁表。Cilium 利用 Socket 层 eBPF（挂在 `connect()` / `sendmsg()` 系统调用本身）与 TC eBPF 直接通过 BPF Hash Map 完成 $O(1)$ 服务虚拟 IP（ClusterIP）转换，省去了数据包进出 Pod `veth` 虚拟网卡对时的多层 Netfilter 遍历，同时可在内核态实现基于身份（Identity）的网络隔离策略。
2. **`AF_XDP` 零拷贝用户态旁路** [1]：当工业边缘节点需要运行自定义实时以太网主站（如高周期 EtherCAT / PROFINET 软主站或高速协议网关），嫌 DPDK 独占整张物理网卡并烧满 100% 轮询核心太重时，可通过 XDP 程序将特定 EtherType 或 UDP 端口报文 `XDP_REDIRECT` 到 `AF_XDP` 套接字（其余 SSH/管理流量仍 `XDP_PASS` 走标准 Linux 内核栈），兼顾微秒级用户态零拷贝收包与常规 Linux 网络共存。

---

## 6. 失效边界与工程代价

在将 eBPF/XDP 引入生产 IoT 网关前，必须逐项核查以下四条硬边界：

1. **网卡驱动无 Native 支持时的性能断崖**：许多低成本工业网关采用的 USB 转以太网芯片、Wi-Fi 无线网卡或老旧 SoC 厂商私有 BSP 内核驱动（如未合入主线的旧版 4.9/4.19 厂商内核驱动）**未实现 Native XDP 钩子**。此时强挂 XDP 会退化为 Generic（SKB）模式——数据包依然先经历完整的 `alloc_skb()` 才执行 BPF，吞吐相比 Native XDP 暴跌 $3\times\text{–}6\times$，几乎退回到 `tc ingress` 水平。选型前必须核查驱动源码中是否实现了 `.ndo_bpf` 与 `XDP_SETUP_PROG`。
2. **XDP 仅覆盖入向（RX）且无传输层流重组能力**：XDP 严格挂载在网卡**接收路径**，无法拦截或整形网关本机发出的出向（TX）流量（出向 QoS 限速或报文改写必须改用 `tc egress` eBPF 钩子）。同时 XDP 看到的是独立单帧：若传感器应用层载荷跨多个 IP 分片或跨多个 TCP 分段（如长 JSON / TLS 记录），XDP 无法做流重组，深度七层协议解析必须上移至 Socket Filter / `sk_msg` 或用户态代理。
3. **嵌入式裁剪内核缺少 BTF 与 Map 内存锁死**：OpenWrt、Buildroot 或厂商定制 Linux 镜像常默认关闭 `CONFIG_DEBUG_INFO_BTF` 甚至 `CONFIG_BPF_JIT`（关闭 JIT 回退到内核解释器会使 eBPF 执行变慢 $3\times\text{–}5\times$）。此外，大多数 BPF Map（如 `HASH`、`ARRAY`、`RINGBUF`）在创建时即锁定物理内存（不可 swap），在 512 MiB 网关上若误配 `max_entries = 1048576` 的大 Value Map，会在加载瞬间吃掉上百 MiB 内存。
4. **开启 XDP 对 GRO/硬件卸载的副作用**：部分网卡驱动在挂载 Native XDP 时要求单帧必须放入单个内存页（Linux 5.18 引入 Multi-buffer XDP 前不支持 Jumbo Frame 跨页帧），且可能改变硬件校验和卸载或 Generic Receive Offload（GRO）行为，导致通过 `XDP_PASS` 放行的大流量 TCP 吞吐略有下降，上线前必须用 `iperf3` 同时实测小包抗洪与正常 TCP 大包吞吐。

---

## 参考文献

[1] T. Høiland-Jørgensen, J. D. Brouer, D. Borkmann, J. Fastabend, T. Herbert, D. Ahern, and D. Miller, "The eXpress Data Path: Fast Programmable Packet Processing in the Operating System Kernel," in *Proc. ACM CoNEXT*, Heraklion, Greece, Dec. 2018, pp. 54–66.

[2] M. A. M. Vieira, M. S. Castanho, R. D. G. Pacífico, E. R. S. Santos, E. P. M. Câmara Júnior, and L. F. M. Vieira, "Fast Packet Processing with eBPF and XDP: Concepts, Code, Challenges, and Applications," *ACM Computing Surveys*, vol. 53, no. 1, Art. 16, pp. 1–36, Feb. 2020.

[3] Cilium Authors, "Cilium: eBPF-based Networking, Observability, and Security Documentation," CNCF Graduated Project. https://docs.cilium.io/

[4] Linux Kernel Organization, "eBPF Verifier — The Linux Kernel Documentation (`Documentation/bpf/verifier.rst`)." https://docs.kernel.org/bpf/verifier.html

[5] D. Scholz, D. Raumer, P. Emmerich, A. Kurtz, K. Lesiak, and G. Carle, "Performance Implications of Packet Filtering with Linux eBPF," in *Proc. 30th International Teletraffic Congress (ITC 30)*, Vienna, Austria, Sep. 2018, pp. 209–217.

[6] libbpf Authors, "libbpf: Automated upstream mirror for libbpf stand-alone build." https://github.com/libbpf/libbpf

[7] A. Fabre, "L4Drop: XDP DDoS Mitigations," Cloudflare Technical Blog, 2018. https://blog.cloudflare.com/l4drop-xdp-ebpf-based-ddos-mitigations/

[8] Meta Incubator, "Katran: A High Performance Layer 4 Load Balancer." https://github.com/facebookincubator/katran

[9] A. Nakryiko, "BPF CO-RE (Compile Once – Run Everywhere) Reference Guide," 2020. https://nakryiko.com/posts/bpf-core-reference-guide/

[10] T. Høiland-Jørgensen et al., "XDP Hands-On Tutorial," XDP Project. https://github.com/xdp-project/xdp-tutorial
