---
schema_version: '1.0'
id: bare-metal-state-machine-pattern
title: 裸机编程状态机模式与事件驱动架构
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - bare-metal-vs-rtos-decision
tags:
  - 状态机
  - FSM
  - HSM
  - 事件驱动
  - 裸机
  - QP
  - 嵌入式架构
---
# 裸机编程状态机模式与事件驱动架构

## 1. 工程痛点：超级循环阻塞与隐式状态爆炸

在只有 16 KB–64 KB Flash、4 KB–36 KB SRAM 的微控制器（如 STM32G071、nRF52810、MSP430FR5994）上，固件工程师最常写出的初始结构是顺序轮询的超级循环（Super-Loop）：在一个 `while (1)` 里依次调用传感器读取、串口协议解析、按键消抖和执行器驱动。当功能模块不超过两个时，这种写法直观且零开销；一旦接入通信协议栈、超时重传与硬件故障保护，超级循环会在两个维度同时失控。

**第一是阻塞调用拖垮全局响应延迟**。某智能门锁节点采用 64 MHz Cortex-M0+ MCU，主循环依次执行温湿度传感器 I2C 阻塞转换（耗时 $12\text{ ms}$）、NFC 寻卡轮询（耗时 $15\text{ ms}$）、BLE 串口帧解析与 H 桥电机堵转检测。当用户刷卡的瞬间恰好落入温湿度测量忙等待窗口，BLE 串口以 $115200\text{ bps}$ 连续涌入鉴权帧（每字节间隔约 $86.8\ \mu\text{s}$），硬件 UART 若未配大缓冲 DMA，不到 $1\text{ ms}$ 就会触发接收溢出错误（ORE）；更严重的是，电机在机械卡死后的堵转电流高达 $1.8\text{ A}$，原本要求 $2\text{ ms}$ 内切断 PWM，却因主循环被 $27\text{ ms}$ 的传感器轮询卡住而烧毁驱动 MOS 管。

**第二是布尔标志散落导致的隐式状态爆炸**。为了打补丁绕开阻塞，开发者往往在中断和主循环之间塞入大量全局标志位：`g_ble_connected`、`g_auth_passed`、`g_motor_running`、`g_motor_jammed`、`g_low_battery`、`g_ota_active`、`g_door_ajar`。7 个布尔标志在数学上构成 $2^7 = 128$ 种潜在状态组合，而散落在各处 `if (!g_ota_active && g_auth_passed && !g_motor_jammed)` 中的条件分支只覆盖了正常路径上的十余种组合。一旦现场出现“电机正在开锁途中（`g_motor_running == 1`）蓝牙意外断连（`g_ble_connected` 变 `0`）且同时触发欠压告警”的边缘时序，没有任何分支负责执行关停电机 PWM 的清理动作，固件随即陷入死锁。

解决这两个痛点的标准裸机工程架构，是将**什么时候做（事件异步采集与排队派发）**与**当前处于什么阶段该做什么（显式状态机转换）**彻底解耦：中断服务程序（ISR）只负责将物理信号封装为事件推入无锁环形队列，主循环以“运行至完成”（Run-to-Completion, RTC）语义取出事件喂给显式状态机，空闲时立即执行 `WFI`（Wait For Interrupt）指令休眠。

---

## 2. 有限状态机（FSM）与层次状态机（HSM）机制拆解

### 2.1 扩展有限状态机的形式化定义

嵌入式固件使用的不是纯学术界的识别自动机，而是带守卫条件与进入/退出动作的扩展有限状态机（Extended Finite State Machine, EFSM，融合 Moore 与 Mealy 模型），可定义为六元组：

$$
M = (S, \Sigma, V, G, A, \delta, s_0)
$$

其中各符号的工程物理意义如下：
- $S$：有限离散状态集合（如 `STATE_LOCKED`、`STATE_UNLOCKING`、`STATE_FAULT`），任一时刻系统有且仅有一个活动叶子状态；
- $\Sigma$：离散事件信号集合（如 `EVT_CARD_VALID`、`EVT_MOTOR_OC`、`EVT_TIMEOUT_500MS`），每个事件可携带只读参数载荷（如卡号、ADC 电流采样值）；
- $V$：扩展状态变量集合（如重试计数器 `retry_cnt`），仅在不便拆分为独立离散状态时辅助使用；
- $G$：布尔守卫条件（Guard）集合，形式为 $V$ 与事件参数的谓词（如 `[retry_cnt < 3]`），只有守卫为真时转移才发生；
- $A$：动作函数集合，严格区分为**进入动作**（`ENTRY`，进入某状态必执行，用于开启定时器或使能外设）、**退出动作**（`EXIT`，离开某状态必执行，用于关闭 PWM 或释放资源，无论经由哪条路径离开都保证成对清理）、**迁移动作**与**内部动作**（不改变状态、不触发 `EXIT`/`ENTRY`）；
- $\delta: S \times \Sigma \times G \rightarrow S \times A$：状态转移函数；$s_0 \in S$ 为上电初始状态。

### 2.2 平面状态爆炸与 HSM 状态压缩原理

在真实通信或控制协议中，系统往往存在多层正交或父子嵌套逻辑。设某 BLE 门锁控制器包含 4 个工作子阶段（空闲待命、鉴权交互、电机驱动、开锁保持），加上 3 个连接子阶段（广播中、已连接未加密、已加密会话）。如果用平面 FSM（Flat FSM）展开，状态数为笛卡尔积或全排列级增长，每个子状态都要重复处理“硬件过流告警”“看门狗心跳”“低电量降级”“蓝牙意外断连”等共性事件。

若平面状态数为 $N_s$，共性异常事件数为 $N_{\text{common}}$，平面表驱动需要编写并测试 $N_s \times N_{\text{common}}$ 条重复转移规则。David Harel 提出的层次状态机（Hierarchical State Machine, HSM / Statecharts）引入**状态继承（Behavioral Inheritance）**：子状态未处理的事件自动向上冒泡给父状态（Superstate）处理。

```text
+-----------------------------------------------------------------------+
| 父状态: S_OPERATIONAL                                                 |
| [ENTRY]: 启动硬件看门狗喂狗周期                                       |
| [EVT_OVERCURRENT] -> 统一跳转至 S_FAULT (所有子状态自动复用该保护!)    |
|                                                                       |
|  +--------------------+   EVT_AUTH_OK    +-------------------------+  |
|  | 子状态: S_LOCKED   | ---------------> | 子状态: S_UNLOCKING     |  |
|  | [ENTRY]: 绿灯灭    |                  | [ENTRY]: PWM=80%, 定2s  |  |
|  +--------------------+                  | [EXIT]:  PWM=0%, 停定时 |  |
|            ^                             +-------------------------+  |
|            | EVT_LOCK_DONE / EVT_TIMEOUT_2S           |               |
|            +------------------------------------------+               |
+-----------------------------------------------------------------------+
                                   |
                                   | EVT_OVERCURRENT (任意子状态冒泡触发)
                                   v
                    +------------------------------+
                    | 独立故障态: S_FAULT          |
                    | [ENTRY]: 切断H桥使能, 蜂鸣器 |
                    +------------------------------+
```

在上面结构中，当系统处于 `S_UNLOCKING` 时突然收到硬件比较器发出的 `EVT_OVERCURRENT`：
1. 派发器先调用 `S_UNLOCKING` 处理函数，该子状态未捕获 `EVT_OVERCURRENT`，返回父状态指针 `&S_OPERATIONAL`；
2. 派发器在父状态捕获该事件，目标状态定为 `S_FAULT`；
3. 内核求解源状态 `S_UNLOCKING` 与目标状态 `S_FAULT` 的**最小公共祖先**（Least Common Ancestor, LCA，此处为根状态 `TOP`），沿路径**自底向上依次执行退出动作**：先执行 `S_UNLOCKING` 的 `[EXIT]`（确保 PWM 归零、软件定时器停表），再执行 `S_OPERATIONAL` 的 `[EXIT]`，最后执行 `S_FAULT` 的 `[ENTRY]`。
这一机制从根源上消灭了“异常跳转漏关电机 PWM”的资源泄漏缺陷。

### 2.3 三种 C 语言实现架构对比与可编译代码

工程中常按状态规模选用嵌套 `switch-case`、Flash 常量表驱动或函数指针 HSM：

| 评估维度 | 双层 `switch-case` | `.rodata` 常量表驱动 FSM | 函数指针层次状态机（HSM/QP 风格） |
|----------|--------------------|--------------------------|-----------------------------------|
| 代码体积（Flash） | 最小（`< 1 KB`） | 中（表头 + 函数指针数组，`1–3 KB`） | 派发引擎约 `1.2–2.5 KB`，状态越多越省 |
| 实例 SRAM 开销 | `2–4 B`（枚举变量） | `4–8 B`（当前状态 + 表指针） | `4–12 B`（当前状态函数指针） |
| `ENTRY`/`EXIT` 保证 | 需手工两阶段包装，易漏 | 引擎统一在状态变更时调用 | 引擎按 LCA 路径严格自底向上/自顶向下执行 |
| 共性异常处理开销 | $O(N_s \cdot N_{\text{common}})$ 重复分支 | $O(N_s \cdot N_{\text{common}})$ 重复表项 | $O(N_{\text{common}})$ 父状态单点收口 |
| 适用规模 | $\le 5$ 个平面状态 | $5–15$ 个平面状态、需离线审表 | $\ge 8$ 个带嵌套协议/外设生命周期的状态 |

下面给出工业级**无锁环形事件队列 + 带 `ENTRY`/`EXIT` 保证与父状态事件冒泡的轻量 HSM**完整可编译 C99 核心实现（不依赖任何动态内存 `malloc`）：

```c
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/* 1. 事件定义：信号枚举 + 紧凑参数载荷（总长 8 字节，32 位对齐） */
typedef enum {
    SIG_ENTRY = 0,       /* 内核保留：进入状态动作 */
    SIG_EXIT,            /* 内核保留：退出状态动作 */
    SIG_INIT,            /* 内核保留：初始伪状态转换 */
    SIG_AUTH_OK,         /* 业务事件：鉴权通过 */
    SIG_LOCK_LIMIT_HIT,  /* 业务事件：锁舌到位微动开关触发 */
    SIG_TIMEOUT_2S,      /* 业务事件：2 秒开锁超时 */
    SIG_OVERCURRENT,     /* 紧急事件：电机电流越限 */
    SIG_FAULT_CLEAR      /* 业务事件：管理员复位故障 */
} Signal_t;

typedef struct {
    uint16_t sig;        /* Signal_t */
    uint16_t param_u16;  /* 附加参数，例如电流 mA 值或错误码 */
    uint32_t timestamp;  /* SysTick 毫秒戳 */
} Event_t;

/* 2. HSM 状态函数签名与返回值语义 */
struct Hsm_tag;
typedef uint8_t HsmRet_t;
#define HSM_HANDLED   ((HsmRet_t)0U) /* 事件已在当前状态内部消化 */
#define HSM_TRAN      ((HsmRet_t)1U) /* 发生状态迁移，目标存入 me->temp */
#define HSM_SUPER     ((HsmRet_t)2U) /* 未处理，向上冒泡至 me->temp 指向的父状态 */
#define HSM_IGNORED   ((HsmRet_t)3U) /* 到达根状态仍未处理，安全丢弃 */

typedef HsmRet_t (*StateHandler_t)(struct Hsm_tag * const me, const Event_t * const e);

typedef struct Hsm_tag {
    StateHandler_t state; /* 当前活动叶子状态 */
    StateHandler_t temp;  /* 派发过程暂存目标状态或父状态 */
} Hsm_t;

#define HSM_TRAN_TO(me_, target_) ((me_)->temp = (target_), HSM_TRAN)
#define HSM_SUPER_OF(me_, super_) ((me_)->temp = (super_),  HSM_SUPER)
#define HSM_MAX_DEPTH 6U

/* 根状态：吞掉所有未处理的顶层事件 */
static HsmRet_t Hsm_top(Hsm_t * const me, const Event_t * const e) {
    (void)me; (void)e;
    return HSM_IGNORED;
}

/* 查询某个状态的直接父状态（发一个无副作用的空探测信号） */
static StateHandler_t Hsm_get_super(Hsm_t * const me, StateHandler_t s) {
    static const Event_t probe = { .sig = 0xFFFFU, .param_u16 = 0U, .timestamp = 0U };
    if (s == &Hsm_top) { return NULL; }
    (void)s(me, &probe);
    return me->temp;
}

/* 3. HSM RTC 事件派发核心（支持最大深度 6 层的任意跨层 LCA 退出/进入） */
void Hsm_dispatch(Hsm_t * const me, const Event_t * const e) {
    static const Event_t evt_exit  = { .sig = SIG_EXIT,  0U, 0U };
    static const Event_t evt_entry = { .sig = SIG_ENTRY, 0U, 0U };

    StateHandler_t src = me->state;
    StateHandler_t s   = src;
    HsmRet_t r;

    /* 自底向上冒泡寻找处理该事件的祖先状态 s */
    do {
        r = s(me, e);
        if (r == HSM_SUPER) {
            s = me->temp;
        }
    } while (r == HSM_SUPER);

    if (r != HSM_TRAN) {
        return; /* 内部转移或忽略，不触发任何 EXIT/ENTRY */
    }

    StateHandler_t target = me->temp;

    /* 第一步：从当前叶子 src 一直退到实际拦截事件的祖先 s */
    StateHandler_t cur = src;
    while (cur != s) {
        (void)cur(me, &evt_exit);
        cur = Hsm_get_super(me, cur);
    }

    /* 记录目标状态 target 到根的祖先链 */
    StateHandler_t target_path[HSM_MAX_DEPTH];
    uint8_t t_len = 0U;
    for (StateHandler_t p = target; (p != NULL) && (t_len < HSM_MAX_DEPTH);
         p = Hsm_get_super(me, p)) {
        target_path[t_len++] = p;
    }

    /* 第二步：从 s 继续向上找与 target_path 的最小公共祖先（LCA） */
    int8_t lca_idx = -1;
    cur = s;
    while (cur != NULL) {
        if (cur == target) {
            /* 自转移（s == target）：退出 s 再重新进入 target */
            (void)cur(me, &evt_exit);
            lca_idx = 1; /* target_path[0] 即 target */
            break;
        }
        for (uint8_t i = 0U; i < t_len; ++i) {
            if (target_path[i] == cur) {
                lca_idx = (int8_t)i;
                break;
            }
        }
        if (lca_idx >= 0) { break; }
        if (cur != &Hsm_top) { (void)cur(me, &evt_exit); }
        cur = Hsm_get_super(me, cur);
    }

    /* 第三步：从 LCA 的下一层自顶向下依次执行 ENTRY 直达 target */
    for (int8_t i = lca_idx - 1; i >= 0; --i) {
        (void)target_path[i](me, &evt_entry);
    }
    me->state = target;
}

/* 4. ISR 安全的定长环形事件队列（2 的幂容量，256 字节零碎片） */
#define EVT_QUEUE_CAP 32U
#define EVT_QUEUE_MASK (EVT_QUEUE_CAP - 1U)

typedef struct {
    Event_t  buf[EVT_QUEUE_CAP];
    volatile uint8_t head;
    volatile uint8_t tail;
    volatile uint8_t high_watermark;
    volatile uint16_t drop_count;
} EvtQueue_t;

/* 临界区接口：Cortex-M 上对应 __get_PRIMASK() / __disable_irq() */
extern uint32_t cpu_irq_save(void);
extern void     cpu_irq_restore(uint32_t primask);

bool EvtQueue_post_isr(EvtQueue_t * const q, uint16_t sig, uint16_t param, uint32_t now_ms) {
    uint32_t key = cpu_irq_save(); /* 关中断时间严格 < 20 个时钟周期 */
    uint8_t next_head = (uint8_t)((q->head + 1U) & EVT_QUEUE_MASK);
    if (next_head == q->tail) {
        q->drop_count++;
        cpu_irq_restore(key);
        return false; /* 队列满：调用方对安全事件须触发故障安全停机 */
    }
    q->buf[q->head].sig       = sig;
    q->buf[q->head].param_u16 = param;
    q->buf[q->head].timestamp = now_ms;
    q->head = next_head;

    uint8_t used = (uint8_t)((q->head - q->tail) & EVT_QUEUE_MASK);
    if (used > q->high_watermark) { q->high_watermark = used; }
    cpu_irq_restore(key);
    return true;
}

bool EvtQueue_pop(EvtQueue_t * const q, Event_t * const out) {
    uint32_t key = cpu_irq_save();
    if (q->head == q->tail) {
        cpu_irq_restore(key);
        return false;
    }
    *out = q->buf[q->tail];
    q->tail = (uint8_t)((q->tail + 1U) & EVT_QUEUE_MASK);
    cpu_irq_restore(key);
    return true;
}
```

在裸机主循环中，配合关中断检查的原子睡眠序列如下（避免在“查队列空”到“执行 `WFI`”之间发生中断唤醒丢失，即 Lost-Wakeup 竞态）：

```c
void bare_metal_event_loop(Hsm_t *app_hsm, EvtQueue_t *q) {
    Event_t e;
    for (;;) {
        while (EvtQueue_pop(q, &e)) {
            Hsm_dispatch(app_hsm, &e);
        }
        /* 原子休眠检查：PRIMASK=1 时新中断挂起仍能立即唤醒 WFI，但不会跳进 ISR */
        uint32_t key = cpu_irq_save();
        if (q->head == q->tail) {
            __asm volatile ("dsb" ::: "memory");
            __asm volatile ("wfi" ::: "memory");
        }
        cpu_irq_restore(key); /* 开中断瞬间立即响应刚才唤醒 WFI 的外设 ISR */
    }
}
```

---

## 3. 事件队列深度与最坏响应时间（WCRT）不跳步手算

裸机事件驱动架构虽然消灭了轮询忙等待，但单栈主循环派发器本质上属于**非抢占式运行至完成（Non-Preemptive RTC）调度**。一旦某个状态转换动作正在主循环中执行，即便有更高优先级的紧急事件进入优先队列，也必须等当前这次 `Hsm_dispatch()` 返回后才能被取出处理。

### 3.1 非抢占 RTC 最坏响应时间与队列深度公式

设系统将事件划分为 $n$ 个优先级类别（$1$ 为最高优先级，$n$ 为最低优先级），第 $i$ 类事件的最小到达间隔（周期）为 $T_i$，单次状态派发最坏执行耗时为 $C_i$，所有外设 ISR 抢占主循环的总开销折算后，优先级 $i$ 事件从入队到完成状态迁移的最坏响应时间 $R_i$ 满足不动点方程：

$$
w_i^{(k+1)} = B_{\max} + \sum_{j < i} \left( \left\lfloor \frac{w_i^{(k)}}{T_j} \right\rfloor + 1 \right) C_j, \quad R_i = w_i + C_i
$$

其中启动等待时间 $w_i$ 的第一项 $B_{\max}$ 为**系统中任意低优先级单步 RTC 动作的最长不可抢占耗时**：

$$
B_{\max} = \max_{m > i} C_m
$$

若使用单一 FIFO 队列（不区分事件优先级），则新到达事件排在所有同时刻突发入队事件之后，单次爆发窗口 $\Delta t = \max_m C_m$ 内的队列最小不溢出容量下界 $Q_{\min}$ 为：

$$
Q_{\min} = 1 + \sum_{k=1}^{n} \left\lceil \frac{C_{\text{max\_step}}}{T_k} \right\rceil
$$

### 3.2 门锁控制器具体数值手算

以前述 64 MHz Cortex-M0+ 智能门锁为例，系统包含 3 类异步事件源：
- $E_1$（最高优）：电机 H 桥电流 ADC 阈值比较事件，最短触发间隔 $T_1 = 2.0\text{ ms}$，处理耗时 $C_1 = 0.15\text{ ms}$，“关断 PWM”硬截止期 $D_1 = 2.0\text{ ms}$；
- $E_2$（中优）：BLE 串口帧完整性校验与协议状态推进，最短帧间隔 $T_2 = 7.5\text{ ms}$（BLE 最小连接间隔），单帧处理耗时 $C_2 = 0.60\text{ ms}$，截止期 $D_2 = 7.5\text{ ms}$；
- $E_3$（低优）：开锁审计日志写入内部 Flash。

**情形 A（错误做法：未拆解长耗时 Flash 操作）**：
STM32G0 单页（2 KB）Flash 擦除在 CPU 阻塞等待下耗时高达 $C_3 = 22.0\text{ ms}$。
即便给 $E_1$ 单独建最高优先级队列，$j < 1$ 求和项为 $0$，其启动延迟仍受 $B_{\max} = C_3 = 22.0\text{ ms}$ 拖累：

$$
R_1 = B_{\max} + C_1 = 22.0 + 0.15 = 22.15\text{ ms} \gg D_1 = 2.0\text{ ms}
$$

不仅电机保护超时 $11$ 倍，而且在这 $22.0\text{ ms}$ 阻塞期内，进队积压的事件总数达到：

$$
N_{\text{backlog}} = \left\lceil \frac{22.0}{2.0} \right\rceil + \left\lceil \frac{22.0}{7.5} \right\rceil = 11 + 3 = 14\text{ 条}
$$

**情形 B（正确重构：将长耗时操作拆成微步事件链）**：
改为外挂 SPI FRAM 或分片双缓冲日志写入（每次 RTC 步骤仅发 64 字节 DMA 传输即立即返回，DMA 完成中断再投递 `SIG_LOG_CHUNK_DONE`），此时低优单步耗时被削减至 $C_3' = 0.35\text{ ms}$。
现在整个系统的最长不可抢占步变为 $E_2$ 的 $C_2 = 0.60\text{ ms}$：
1. 核算最高优事件 $E_1$（采用高/低双队列，故 $E_1$ 不排在已入队但未启动的 $E_2$ 后面，$B_{\max,1} = \max(C_2, C_3') = 0.60\text{ ms}$）：

$$
R_1 = 0.60 + 0.15 = 0.75\text{ ms} \le D_1 = 2.0\text{ ms} \quad (\text{留有 } 1.25\text{ ms 安全裕量})
$$

2. 核算中优事件 $E_2$（$B_{\max,2} = C_3' = 0.35\text{ ms}$，高优干扰源为 $E_1$）：
   - 初值 $w_2^{(0)} = 0.35 + C_1 = 0.50\text{ ms}$；
   - 第 1 次迭代：$w_2^{(1)} = 0.35 + \left(\lfloor 0.50 / 2.0 \rfloor + 1\right) \times 0.15 = 0.35 + 1 \times 0.15 = 0.50\text{ ms}$（收敛）；
   - 得到 $R_2 = w_2 + C_2 = 0.50 + 0.60 = 1.10\text{ ms} \le D_2 = 7.5\text{ ms}$。

3. 核算单一 32 槽事件队列的内存与突发容量：
   - 最长单步 $C_{\text{max\_step}} = 0.60\text{ ms}$ 期间，突发到达上界 $Q_{\min} = 1 + \lceil 0.60/2.0 \rceil + \lceil 0.60/7.5 \rceil + \lceil 0.60/50.0 \rceil = 1 + 1 + 1 + 1 = 4$ 条；
   - 分配 `EVT_QUEUE_CAP = 32` 槽提供 $8$ 倍突发裕量，总 SRAM 占用仅为 $32 \times 8\text{ B} + 8\text{ B} = 264\text{ B}$，不足 36 KB SRAM 的 $0.75\%$。

---

## 4. 真实失效边界与工程代价

1. **大算力原子算法击穿裸机 RTC 模型（硬边界）**：
   裸机事件驱动得以成立的唯一数学前提是**所有 RTC 状态动作耗时 $C_k < \min_i D_i$**。一旦业务引入了无法手工切碎为亚毫秒步进的计算密集型库——例如软件椭圆曲线验签（Cortex-M0+ 上单次 ECDSA-P256 耗时 $80\text{ ms}–250\text{ ms}$）、JPEG 解码或文件系统全盘垃圾回收——裸机主循环必定违背毫秒级控制截止期。此时只有两条出路：要么把毫秒级硬实时环完全挪入高优先级定时中断 ISR，要么升级为抢占式内核（如 QP/C 内置的抢占式 QK 单栈内核或 FreeRTOS/Zephyr）。
2. **在 ISR 内直接调用 `Hsm_dispatch()` 引发并发重入破坏**：
   新手常为了“省掉队列延迟”而在 UART 或 GPIO 中断里直接调状态派发函数。若主循环正在把 `me->state` 从 `S_A` 切往 `S_B`（已执行完 `S_A` 的 `EXIT`，尚未写完 `me->state = S_B`），此时中断打断并再次重入 `Hsm_dispatch(me, ...)`，`me->temp` 会被覆盖，导致状态指针跳向非法组合甚至两次执行同一 `EXIT` 函数。铁律是**每个活动对象（Active Object）的状态机实例严格绑定单一执行上下文，ISR 只能调用 `EvtQueue_post_isr()`**。
3. **事件队列溢出静默吞掉生命周期边界事件**：
   周期性高频采样事件（如 1 kHz 加速度计 `SIG_ACCEL_SAMPLE`）若与偶发关键状态事件（如 `SIG_BLE_DISCONNECT`、`SIG_TIMEOUT`）混用同一无界限入队逻辑，一旦主循环偶发抖动填满队列，后到达的 `SIG_TIMEOUT` 被丢弃，状态机将永远停在等待超时的中间态（假死）。工程改进方案是：(a) 为高频数据流单独建覆盖式环形数据缓冲（Ring Buffer），只在跨水位时向状态机发一条边沿通知（Edge Triggered Event）；(b) 对安全与定时器事件使用高优先级队列，一旦 `post` 返回 `false` 立即置位故障寄存器并走受控安全停机，严禁静默忽略返回值。
4. **HSM 自转移与内部转移混淆引发硬件毛刺**：
   在 `S_UNLOCKING` 状态下收到“用户重复刷卡延长开锁 2 秒”事件时，若误写为 `HSM_TRAN_TO(me, &S_unlocking)`（外部自转移），引擎会先执行 `[EXIT]`（关断电机 PWM 数微秒）再执行 `[ENTRY]`（重开 PWM），在电机绕组上产生反向感应电动势尖峰；正确写法是直接重置软件定时器并返回 `HSM_HANDLED`（内部转移）。

---

## 参考文献

[1] D. Harel, "Statecharts: A visual formalism for complex systems," *Science of Computer Programming*, vol. 8, no. 3, pp. 231–274, 1987.
[2] M. Samek, *Practical UML Statecharts in C/C++: Event-Driven Programming for Embedded Systems* (PSiCC2), 2nd ed., Newnes / Elsevier, 2008.
[3] Quantum Leaps, *QP/C Real-Time Embedded Framework & Active Object Reference Manual*, Version 7.3, 2023.
[4] M. Barr and A. Massa, *Programming Embedded Systems: With C and GNU Development Tools*, 2nd ed., O'Reilly Media, 2006.
[5] Arm Limited, *ARMv6-M Architecture Reference Manual* (WFI / PRIMASK Exception Model), Document ID DDI 0419E, 2018.
