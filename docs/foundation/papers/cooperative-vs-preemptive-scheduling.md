---
schema_version: '1.0'
id: cooperative-vs-preemptive-scheduling
title: 协作式与抢占式调度在资源受限设备中的权衡
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 15
prerequisites: UNKNOWN
tags:
  - 协作式调度
  - 抢占式调度
  - FreeRTOS
  - protothreads
  - 实时性
  - 栈开销
  - IoT
---
# 协作式与抢占式调度在资源受限设备中的权衡

## 1. 工程痛点：单栈协程超时失步与多栈抢占竞态撕裂

在 RAM 介于 2 KB 到 32 KB 之间的无线传感节点、智能电表采集器与工业执行器中，并发调度策略面临一对尖锐的物理矛盾：**协作式调度（Cooperative Scheduling）省掉独立任务栈与大部分锁开销，但脆弱于任何一段超时未让出的代码；抢占式调度（Preemptive Scheduling）隔离了长耗时任务对高优截止期的拖累，却要付出数倍的 SRAM 栈代价并暴露指令级数据竞态**。

下面两个现场故障直观展示了两者的边界：
- **协作式失步事故**：某基于 IEEE 802.15.4 TSCH（时间同步信道跳频）的工业无线节点采用 8 KB SRAM MCU 运行 Contiki-NG（事件驱动 + Protothreads 协作协程）。TSCH 协议要求节点在每 $10\text{ ms}$ 时隙内以 $\pm 1\text{ ms}$ 精度切换射频信道并应答 ACK。一名应用工程师在传感器校准协程中编写了外部 SPI NOR Flash 4 KB 扇区擦除等待循环（`while (flash_is_busy());`，典型耗时 $45\text{ ms}$），中间未通过 `PT_YIELD_UNTIL()` 交还控制权。结果单次擦除直接冻结整个协作调度器 $4.5$ 个时隙，父节点判定链路断开，触发全网重新入网风暴。
- **抢占式数据撕裂（Torn Read）与爆栈事故**：另一团队将该节点改为抢占式多线程系统，在 8 KB SRAM 里硬塞了 6 个抢占线程，为挤出空间将各线程栈压缩至 $384\text{ B}$。运行中暴露出两起故障：(1) 32 位 Cortex-M0+ 读取全局共享的 64 位微秒单调时间戳 `uint64_t g_us_time` 需要两条独立的 32 位 `LDR` 指令；当低优线程刚读完低 32 位 `0xFFFFFFFF`，高优采样线程或定时器更新了该变量进位至 `0x00000001_00000000`，低优线程恢复后读出高 32 位 `0x00000001`，拼出 `0x00000001_FFFFFFFF`——时间凭空向前跳变了 $4294.96\text{ s}$，导致流量积分算法瞬间溢出；(2) 射频重传叠加异常处理压栈超过 $384\text{ B}$，栈指针静默越界踩坏相邻线程控制块，引发偶发 HardFault。

---

## 2. 内核与编译器机制拆解：无栈协程 vs 独立栈抢占

### 2.1 协作式极简形态：Protothreads 无栈局部延续（Local Continuation）

传统协作线程（如开启 `configUSE_PREEMPTION = 0` 的 FreeRTOS 任务或 Zephyr 负优先级线程）虽然只在显式调用 `taskYIELD()` 时切换，但为了保留跨函数调用链的局部变量，每个线程依然需要分配数百字节的独立私有栈。

Adam Dunkels 为极端受限的无线传感器网络设计的 **Protothreads** 更进一步，利用 C 语言 `switch-case` 可以跨越嵌套块跳转的语法特性（Duff's Device 变体），实现了**完全共享单一 C 主栈的无栈协程**。每个 Protothread 的控制块 `struct pt` 在内存中仅占 **2 字节**（一个记录源码行号 `unsigned short lc` 的无符号短整型）：

```c
#include <stdint.h>
#include <stdbool.h>

/* Protothread 控制块：仅 2 字节 SRAM! */
struct pt {
    uint16_t lc; /* Local Continuation：记录上次挂起的代码行号 */
};

#define PT_WAITING 0
#define PT_YIELDED 1
#define PT_EXITED  2
#define PT_ENDED   3

#define PT_INIT(pt)   do { (pt)->lc = 0U; } while (0)
#define PT_BEGIN(pt)  { char PT_YIELD_FLAG = 1; switch ((pt)->lc) { case 0:

/* 条件不满足时记录当前 __LINE__ 并立即 return 回主调度循环，栈帧完全弹出释放! */
#define PT_WAIT_UNTIL(pt, condition)            \
    do {                                        \
        (pt)->lc = (uint16_t)__LINE__;          \
        case __LINE__:                          \
        if (!(condition)) { return PT_WAITING; }\
    } while (0)

#define PT_YIELD(pt)                            \
    do {                                        \
        PT_YIELD_FLAG = 0;                      \
        (pt)->lc = (uint16_t)__LINE__;          \
        case __LINE__:                          \
        if (PT_YIELD_FLAG == 0) { return PT_YIELDED; } \
    } while (0)

#define PT_END(pt)    } PT_YIELD_FLAG = 0; (pt)->lc = 0U; return PT_ENDED; }

/* 应用示例：非阻塞 SPI Flash 擦除协程（消除 45 ms 死等） */
int pt_flash_erase_sector(struct pt *pt, uint32_t sector_addr) {
    /* 注意：跨越 PT_WAIT_UNTIL 仍需保留的变量必须声明为 static 或放入上下文结构体! */
    static uint32_t s_start_ms;

    PT_BEGIN(pt);
    spi_flash_write_enable();
    spi_flash_send_erase_cmd(sector_addr); /* 发送 0x20 指令耗时仅 15 us */
    s_start_ms = hal_millis();

    /* 每次轮询若 Flash WIP 忙标志仍为 1，直接 return 让出 CPU 给 TSCH 射频协程 */
    PT_WAIT_UNTIL(pt, !spi_flash_is_wip() || ((hal_millis() - s_start_ms) > 100U));

    if (spi_flash_is_wip()) {
        log_flash_timeout();
    }
    PT_END(pt);
}
```

把上述宏展开后即可看清其零栈开销的本质：`PT_WAIT_UNTIL` 在条件为假时直接执行 C 语言 `return PT_WAITING;`，该函数在主栈上的临时栈帧被彻底销毁，下一个协程复用同一块栈顶内存；下次主循环再调 `pt_flash_erase_sector(&pt_erase, addr)` 时，函数入口 `switch (pt->lc)` 一步直接跳回上次挂起的那一行 `case __LINE__:` 重新评估条件。

### 2.2 抢占式独立栈切换与混合分层架构（Zephyr 优先级谱系）

与无栈协程相反，抢占式调度器必须能在**任意一条机器指令边界**（由外部外设中断或 SysTick 定时器中断触发）强行冻结当前线程，并切换到更高优先级的就绪线程：

```text
[Protothreads 协作共享单栈]               [抢占式多线程独立栈 + Zephyr 混合优先级轴]
主循环调用 PT_A -> return 弹栈            负优先级 (-CONFIG_NUM_COOP_PRIORITIES .. -1):
主循环调用 PT_B -> return 弹栈              协作式线程区 (一旦运行，除非自己 sleep/yield，
栈深度 = max(栈_A, 栈_B)                    连更高负优先级的协作线程也不能抢占它；只有硬件 ISR 能打断)
每个协程常驻开销 = 2 Bytes (lc)           ------------------------------------------------
                                          非负优先级 (0 .. CONFIG_NUM_PREEMPT_PRIORITIES-1):
                                            抢占式线程区 (0 最高；任何高优线程就绪立即通过
                                            PendSV 抢占低优抢占线程，但不能抢占正在跑的负优先级协作线程!)
                                          栈深度 = sum(各线程最深调用栈 + 寄存器上下文帧 + ISR 栈裕量)
```

Zephyr RTOS 的这一负/正双区优先级设计极具工程巧思：驱动底层总线事务或共享状态更新的短小任务可设为**负优先级协作线程**——它在执行完一轮事务主动 `k_yield()` 或阻塞等信号量前，天然不会被其他任何线程抢占（等效于零开销的无锁临界区，同时完全不阻塞硬件中断 ISR！）；而耗时较长的应用计算、协议解析和文件系统任务设为**非负优先级抢占线程**，按紧急程度随时被高优线程或协作线程抢占。

### 2.3 核心指标全景对比

| 技术维度 | 无栈协作（Protothreads） | 有栈协作（FreeRTOS 非抢占 / Zephyr 负优先级） | 完全抢占式（FreeRTOS 默认 / Zephyr 非负优先级） |
|----------|--------------------------|-----------------------------------------------|------------------------------------------------|
| 切换触发点 | 仅在当前函数顶层 `PT_WAIT/YIELD` 宏 | 任意调用深度的显式 `yield()` / 阻塞 API | 硬件中断退出、高优任务唤醒、时间片到期任意指令处 |
| 每任务常驻 RAM | `2 B`（状态行号）+ 静态上下文结构体 | `TCB (80–120 B)` + 独立调用栈（不含异步中断嵌套裕量） | `TCB (80–120 B)` + 独立调用栈 + 完整上下文帧（`68–200 B`） |
| 局部变量跨挂起 | **不支持**（栈已弹出，非 `static` 值丢失） | **完整支持**（私有栈保留所有层级局部变量） | **完整支持**（私有栈保留所有寄存器与局部变量） |
| 线程间共享变量 | 在两个 `YIELD` 之间天然原子（除 ISR 共享外） | 在两个 `yield/block` 之间天然对其他线程原子 | **非原子**，跨线程读写必须用互斥锁、原子指令或临界区 |
| 优先级反转风险 | 无（谁先跑完当前段谁让出，受最长段约束） | 无经典中优抢占型反转，但有非抢占阻塞上界 | **存在无界优先级反转**，互斥锁必须启用优先级继承（PIP） |
| 上下文切换耗时 | 函数 `return` + `switch` 跳转（约 `10–25` 周期） | 仅保存被调用者保存寄存器 `R4–R11, LR`（约 `45` 周期） | 硬件异常帧 + 软件帧 + PendSV 调度（约 `80–115` 周期） |

---

## 3. 最坏响应时间（WCRT）与 SRAM 预算的严格数学对比

判断受限设备该选协作式还是抢占式，不能停留在定性描述，可以直接用经典实时调度理论算出精确延迟与内存账本。

### 3.1 抢占式与协作式固定优先级 WCRT 方程

设单核 MCU 上有 $n$ 个周期或偶发任务 $\tau_1, \tau_2, \dots, \tau_n$，按固定优先级从高到低排列（$\tau_1$ 优先级最高）。每个任务参数为 $(C_i, T_i, D_i)$，分别代表单次最坏执行时间、最小到达周期与相对截止期（满足 $D_i \le T_i$）。

**1. 抢占式调度（Preemptive Fixed-Priority）**：
由 Liu & Layland（1973）给出 $D_i = T_i$ 且无共享锁阻塞时的速率单调（Rate-Monotonic, RM）充分可调度利用率上界：

$$
U = \sum_{i=1}^{n} \frac{C_i}{T_i} \le n \left( 2^{1/n} - 1 \right) \xrightarrow{n \to \infty} \ln 2 \approx 0.6931
$$

计入低优先级持锁导致的最大优先级继承阻塞时间 $B_i$ 后，Joseph & Pandya（1986）给出的精确最坏响应时间 $R_i^{\text{pre}}$ 为最小正不动点：

$$
R_i^{\text{pre},(k+1)} = C_i + B_i + \sum_{j=1}^{i-1} \left\lceil \frac{R_i^{\text{pre},(k)}}{T_j} \right\rceil C_j
$$

只要对所有 $i$ 收敛且 $R_i^{\text{pre}} \le D_i$，任务集在抢占式调度下 100% 保证硬实时不违约。

**2. 分段协作式调度（Cooperative / Deferred-Preemption）**：
设每个任务 $\tau_k$ 通过显式插入 `yield` 被切分为若干不可抢占执行段，定义全局（或低于 $\tau_i$ 的任务中）最长单段不可抢占执行时间为 $b_{\max,i} = \max_{m > i,\, s} c_{m,s}$。一旦任务 $\tau_i$ 的最后一段（或整段，若 $\tau_i$ 自身不可抢占）开始在 CPU 上执行，高优先级任务也不能打断该段，因此必须先求出**任务 $\tau_i$ 获得首次/最终段 CPU 控制权的最坏启动延迟** $w_i$（假设 $\tau_i$ 自身不分段，一旦启动即连续跑完 $C_i$）：

$$
w_i^{(k+1)} = b_{\max,i} + \sum_{j=1}^{i-1} \left( \left\lfloor \frac{w_i^{(k)}}{T_j} \right\rfloor + 1 \right) C_j, \quad R_i^{\text{coop}} = w_i + C_i
$$

注意上式中 $\lfloor w_i / T_j \rfloor + 1$ 与抢占式 $\lceil R_i / T_j \rceil$ 的微妙数学差异：即便 $w_i = 0$，在 $t = 0$ 时刻与 $\tau_i$ 同时释放的高优先级任务 $\tau_j$ 也会抢在 $\tau_i$ 启动之前先执行 1 次（$\lfloor 0 / T_j \rfloor + 1 = 1$）；而一旦 $\tau_i$ 在 $t = w_i$ 时刻启动，后续在 $(w_i, w_i + C_i)$ 期间到达的 $\tau_j$ 无法再打断它！

### 3.2 三任务传感器节点完整手算对比

设某 8 KB SRAM 工业传感节点包含以下 3 个任务：
- $\tau_1$（TSCH 无线时隙收发）：$C_1 = 0.40\text{ ms},\; T_1 = 2.0\text{ ms},\; D_1 = 2.0\text{ ms}$；
- $\tau_2$（振动采样 FFT 预处理）：$C_2 = 1.00\text{ ms},\; T_2 = 5.0\text{ ms},\; D_2 = 5.0\text{ ms}$；
- $\tau_3$（Flash 数据块校验与压缩）：$C_3 = 3.00\text{ ms},\; T_3 = 20.0\text{ ms},\; D_3 = 20.0\text{ ms}$。

先算总 CPU 利用率：

$$
U = \frac{0.40}{2.0} + \frac{1.00}{5.0} + \frac{3.00}{20.0} = 0.20 + 0.20 + 0.15 = 0.55
$$

对于 $n = 3$，Liu & Layland 上界为 $3(2^{1/3} - 1) \approx 0.7798$，由于 $0.55 \le 0.7798$，抢占式 RM 必定可调度。下面逐项核算三种具体实现方案的延迟与 RAM：

**方案一：抢占式 RTOS（假设互斥锁最大临界区 $B_1 = 0.05\text{ ms}, B_2 = 0.05\text{ ms}, B_3 = 0$）**
- $\tau_1$：$R_1^{\text{pre}} = 0.40 + 0.05 = 0.45\text{ ms} \le 2.0\text{ ms}$（通过）；
- $\tau_2$：初值 $R_2^{(0)} = 1.05\text{ ms}$，
  $R_2^{(1)} = 1.00 + 0.05 + \lceil 1.05 / 2.0 \rceil \times 0.40 = 1.05 + 1 \times 0.40 = 1.45\text{ ms} \le 5.0\text{ ms}$（收敛，通过）；
- $\tau_3$：初值 $R_3^{(0)} = 3.00\text{ ms}$，
  - $R_3^{(1)} = 3.00 + \lceil 3.00/2.0 \rceil \times 0.40 + \lceil 3.00/5.0 \rceil \times 1.00 = 3.00 + 0.80 + 1.00 = 4.80\text{ ms}$；
  - $R_3^{(2)} = 3.00 + \lceil 4.80/2.0 \rceil \times 0.40 + \lceil 4.80/5.0 \rceil \times 1.00 = 3.00 + 1.20 + 1.00 = 5.20\text{ ms}$；
  - $R_3^{(3)} = 3.00 + \lceil 5.20/2.0 \rceil \times 0.40 + \lceil 5.20/5.0 \rceil \times 1.00 = 3.00 + 1.20 + 2.00 = 6.20\text{ ms}$；
  - $R_3^{(4)} = 3.00 + \lceil 6.20/2.0 \rceil \times 0.40 + \lceil 6.20/5.0 \rceil \times 1.00 = 3.00 + 1.60 + 2.00 = 6.60\text{ ms}$；
  - $R_3^{(5)} = 3.00 + \lceil 6.60/2.0 \rceil \times 0.40 + \lceil 6.60/5.0 \rceil \times 1.00 = 6.60\text{ ms} \le 20.0\text{ ms}$（收敛，通过）。
- **SRAM 账本**（含 Idle 共 4 个线程 TCB $4 \times 96 = 384\text{ B}$，4 个独立栈 $512 + 768 + 1024 + 256 = 2560\text{ B}$，MSP $768\text{ B}$，内核全局 $320\text{ B}$）：合计 **$4032\text{ B}$**（占 8 KB SRAM 的 $49.2\%$）。

**方案二：未分段的纯协作式 Protothreads（$b_{\max,1} = \max(C_2, C_3) = 3.00\text{ ms}$）**
- $\tau_1$ 的最坏响应时间：$w_1 = b_{\max,1} = 3.00\text{ ms}$，

$$
R_1^{\text{coop\_raw}} = 3.00 + 0.40 = 3.40\text{ ms} > D_1 = 2.0\text{ ms} \quad (\text{违约失败!})
$$

尽管总 CPU 利用率只有 $55\%$，$\tau_3$ 的 $3.00\text{ ms}$ 连续压缩计算直接把 $\tau_1$ 堵死在截止期之外。

**方案三：显式 `PT_YIELD` 切片协作式（限定任意单步不可抢占段 $c_{\max} \le 0.60\text{ ms}$）**
将 $\tau_2$ 切为 2 段（每段 $0.50\text{ ms}$），将 $\tau_3$ 按 256 字节滑窗切为 5 段（每段 $0.60\text{ ms}$），每跑完一段调用 `PT_YIELD(pt)` 让调度器重扫高优协程：
- 此时 $\tau_1$ 面临的最大底层阻塞压低至 $b_{\max,1} = 0.60\text{ ms}$：

$$
R_1^{\text{coop\_sliced}} = 0.60 + 0.40 = 1.00\text{ ms} \le D_1 = 2.0\text{ ms} \quad (\text{达标，留足 } 1.0\text{ ms 裕量!})
$$

- **SRAM 账本**：3 个 `struct pt`（$3 \times 2 = 6\text{ B}$）+ 静态切片游标状态（$64\text{ B}$）+ 共享单一 MSP 栈（取单协程最深栈 $1024\text{ B} + \text{ISR } 384\text{ B} = 1408\text{ B}$）= **$1478\text{ B}$**，相比抢占式方案净省 **$2554\text{ B}$（节省 $63.3\%$ 调度与栈内存）**，同时免去了线程间共享缓冲区的互斥锁！

---

## 4. 真实失效边界与工程代价

1. **Protothreads 的三大 C 语言陷阱（极易写出静默乱码 bug）**：
   - **跨 `PT_WAIT/YIELD` 的栈变量蒸发**：凡是在 `PT_WAIT_UNTIL` 之前赋值、之后还要读取的变量，若未加 `static`（或未存入外部传入的 `ctx` 结构体），再次进入函数时栈上已是垃圾值，且当同一协程函数用于多个设备实例时，`static` 还会导致多实例串扰（多实例必须把状态全部放进 `struct my_task_ctx` 传指针）。
   - **禁止在 `PT_BEGIN` 与 `PT_END` 之间手写 `switch-case`**：因为 `PT_WAIT` 宏本身展开就是 `case __LINE__:`，若用户代码嵌套了一层 `switch`，编译器会把 `case __LINE__:` 绑定到用户的内层 `switch` 上，破坏跳转表甚至静默编译通过却跳错分支（GNU C 下可改用 `&&label` 地址表版本的 `lc-addrlabels.h` 规避）。
   - **子函数深层无法直接 `PT_WAIT`**：由于没有保存调用链栈帧，`PT_WAIT` 只能在当前 `PT_THREAD` 顶层展开；若子过程也需要等待，父协程必须用 `PT_SPAWN(pt, &child_pt, child_func(&child_pt))` 显式嵌套驱动子状态机。
2. **协作式对第三方闭源/标准代码零容忍**：
   你自己写的代码可以严格遵守“每 $0.5\text{ ms}$ 插一个 `PT_YIELD`”，但供应商提供的传感器融合算法库、RSA/ECC 验签库、FATFS/LittleFS 挂载扫描函数内部不可能插你的协程宏。只要存在一个耗时 $> D_{\min}$ 的外部黑盒调用，纯协作式架构就宣告破产。
3. **抢占式下的非原子数据与优先级反转代价**：
   在 32 位 MCU 上，任何 `uint64_t`、`double`、位域（Bit-field 读-改-写）以及多字段结构体在抢占式线程间的读写都不是原子的。引入互斥锁虽然保护了一致性，但若误用了不支持优先级继承的二值信号量充当锁，或者多把锁加锁顺序不一致（线程 A 先拿 `lock_spi` 再拿 `lock_log`，线程 B 先拿 `lock_log` 再拿 `lock_spi`），便会引入在协作式系统里根本不存在的死锁与无界优先级反转。

### 工程落地选型口诀
- **SRAM $\le 16\text{ KB}$ 且代码 100% 自主可控**：优先采用 **Protothreads / 事件驱动协作式 + 硬实时微秒环放定时 ISR**，并在 SysTick 或 DWT 周期计数器里挂载单步耗时监控断言（`assert((DWT->CYCCNT - t0) < MAX_SLICE_CYCLES)`），在开发期自动抓出漏写 `YIELD` 的超时段。
- **SRAM $\ge 32\text{ KB}$ 且集成复杂协议栈或重计算模块**：采用 **Zephyr 混合调度或 FreeRTOS 抢占式调度**，把短平快的共享总线事务收敛到单一高内聚服务线程（Active Object 模式：外部只通过消息队列发请求，不跨线程共享裸结构体），即可兼得抢占式的实时隔离与无锁的数据安全。

---

## 参考文献

[1] A. Dunkels, O. Schmidt, T. Voigt, and M. Ali, "Protothreads: Simplifying event-driven programming of memory-constrained embedded systems," in *Proceedings of the 4th International Conference on Embedded Networked Sensor Systems (ACM SenSys)*, pp. 29–42, 2006.
[2] C. L. Liu and J. W. Layland, "Scheduling algorithms for multiprogramming in a hard-real-time environment," *Journal of the ACM*, vol. 20, no. 1, pp. 46–61, 1973.
[3] M. Joseph and P. Pandya, "Finding response times in a real-time system," *The Computer Journal*, vol. 29, no. 5, pp. 390–395, 1986.
[4] G. C. Buttazzo, *Hard Real-Time Computing Systems: Predictable Scheduling Algorithms and Applications*, 3rd ed., Springer, 2011.
[5] Linux Foundation, *Zephyr Project Documentation: Kernel Scheduling (Cooperative and Preemptive Threads)*, LTS Release v3.7.0, 2024.
