---
schema_version: '1.0'
id: wake-on-radio-lpwan
title: 无线唤醒与LPWAN低功耗接收技术
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - duty-cycling-sensor-node
  - sleep-mode-hierarchy-mcu
  - lora-chip-architecture
tags:
  - 无线唤醒
  - WoR
  - LPWAN
  - 低功耗接收
  - 占空比
  - IoT
  - 异步唤醒
---
# 无线唤醒与LPWAN低功耗接收技术

在智能阀门远程应急关断、仓储电子价签即时刷新、以及无线火灾联动声光报警网络中，终端节点由电池供电并要求续航 $3\sim 5$ 年，却又必须在网关随时下发控制指令后的 **$1\sim 5\text{ 秒}$** 内立刻响应——这直接撞上了低功耗无线通信的根本矛盾（**空闲监听能耗墙，Idle Listening Problem**）：一颗常规 Sub-GHz 接收机只要打开 LNA、混频器与 PLL 锁相环监听信道，即便空中没有任何发给它的数据包，也会持续消耗 **$5\sim 15\text{ mA}$** 电流，一枚 CR2032 纽扣电池在 $15\text{ 小时}$ 内就会耗尽。

LoRaWAN Class A 通过“只有节点自己主动上报之后才顺便开 2 秒下行窗”规避了空闲监听，但这无法支持随时异步下行控制。**无线唤醒（Wake-on-Radio, WoR）**与**专用超低功耗唤醒接收机（Wake-up Receiver, WuRx）**是解决“电池数年续航”与“随时异步低延迟可达”矛盾的两大核心物理层/MAC 层架构。

---

## 1. 两条技术路线：前导码周期采样（WoR / CAD） vs 独立超低功耗唤醒接收机（WuRx）

```text
【路线 A：单芯片前导码采样 WoR / LoRa CAD (如 TI CC1310 / Semtech SX1262)】
  接收端: [深睡 1uA]──[快启抓 RSSI/CAD: 1.5ms @ 5.5mA]──[深睡]──[抓包命中!]──► [全速接收 Payload]
          |<───────── 监听周期 T_check (如 1.0 s) ─────────>|
  发送端:               [长前导码 Preamble (长度必须 >= T_check + T_rx)        ][SYNC][PAYLOAD]

【路线 B：双接收机硬件架构 — 主收发器 + 独立微瓦级 WuRx (如 OOK 包络检波 / 125kHz AS3933)】
  接收端主射频 (SX1262): [深度关断 0.6 uA .......................................] ──► [中断唤醒收包]
  独立副接收机 (WuRx):   [常开包络检波 + 16-bit 地址相关器 (~1~10 uA) ── 命中地址!]──┘
  发送端:               [短 OOK 唤醒帧 WuP (~10 ms, 含节点地址)] ──► [正常高速数据帧]
```

### 1.1 路线 A：前导码周期采样（Duty-Cycled Preamble Sampling / eWOR / CAD）

主射频芯片绝大部分时间处于 $1\,\mu\text{A}$ 深度睡眠，依靠内部 $32.768\text{ kHz}$ 睡眠定时器每隔 $T_{\text{check}}$ 自动苏醒一次，用极短的检测窗口 $T_{\text{rx}}$（仅需 $0.5\sim 3\text{ ms}$，无需唤醒主 MCU！）探测空中是否存在有效载波或前导码：
- **TI CC1310/CC1312 `CMD_PROP_RX_SNIFF`**：由片上 Cortex-M0 射频核在 $150\,\mu\text{s}$ 内完成快速 PLL 锁定并联合检测 **RSSI 能量门限 + 前导码质量（PQT）**；未命中则立刻睡回，命中才拉高中断唤醒主 Cortex-M3 收包。
- **Semtech SX1262 LoRa 硬件 `CAD`（Channel Activity Detection）**：利用 LoRa 线性调频扩频（CSS）正交相关性，只需监听 **$2\sim 4$ 个前导符号时间**即可在低于底噪 $-15\text{ dB}$ 的极弱信号下检出前导码，抗同频非 LoRa 噪声误唤醒能力远优于纯 RSSI 门限！

### 1.2 路线 B：独立常开唤醒接收机（WuRx）的物理天花板

专用 WuRx 彻底抛弃耗电的本振 PLL 与混频器，采用无源零偏肖特基二极管射频包络检波器 + 纳瓦级 OOK 基带相关器（识别 16-bit 节点地址），将常开监听电流压至 **$1\sim 15\,\mu\text{A}$**，实现了真正的零轮询延迟（$< 20\text{ ms}$）且不浪费发送端长前导。
但无源包络检波存在无法绕开的**物理灵敏度失配（Range Mismatch）**：没有 LNA 与窄带超外差滤波，微瓦级 WuRx 的接收灵敏度通常只有 **$-50\sim -75\text{ dBm}$**（有效唤醒距离 $10\sim 80\text{ m}$），与主 LoRa 收发器 **$-137\text{ dBm}$**（数公里）相差高达 **$60\sim 80\text{ dB}$**！

| 方案对比 | 监听平均电流 | 下行响应延迟 | 有效通信距离 | 发送端前导开销 | 典型适用场景 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **常开主接收机（Always-On）** | $5\sim 15\text{ mA}$ | $< 10\text{ ms}$ | 满链路距离（数 km） | 正常短前导 | 市电供电网关/路由器（电池绝对不可行） |
| **前导采样 WoR / LoRa CAD** | **$5\sim 40\,\mu\text{A}$** | $0.5\sim 5\text{ s}$（$\approx T_{\text{check}}/2$） | **满链路距离（$-110\sim -137\text{ dBm}$）** | 高（发射端须发长度 $\ge T_{\text{check}}$ 的长前导） | 智能水阀远程控制、中远距异步低功耗节点 |
| **专用超低功耗 WuRx（射频 OOK）** | **$1\sim 15\,\mu\text{A}$** | **$10\sim 50\text{ ms}$** | 短（$10\sim 80\text{ m}$，灵敏度约 $-60\text{ dBm}$） | 极低（$10\text{ ms}$ 短唤醒包） | 仓库货架、楼宇近距低延迟传感器集群 |
| **低频磁耦合唤醒（$125\text{ kHz}$ AS3933）** | **$2.7\,\mu\text{A}$**（三轴监听） | $< 15\text{ ms}$ | 极短（$2\sim 8\text{ m}$ 近场磁场） | 低 | 汽车无钥匙进入（PEPS）、胎压监测（TPMS）激活 |

---

## 2. 最小手算算例：WoR 接收平均电流与系统级最优监听周期 $T_{\text{check}}^*$ 闭式推导

### 2.1 算例一：TI CC1310 $868\text{ MHz}$ Sniff Mode（WoR）$2\text{ Hz}$ 监听的电池寿命核算

设一台由 $1200\text{ mAh}$ 锂亚电池供电的远程控制水阀采用 TI CC1310（$50\text{ kbps}$ 2-GFSK），配置 `CMD_PROP_RX_SNIFF` 每 **$T_{\text{check}} = 500\text{ ms}$** 苏醒检测一次信道：
- 深度睡眠基础电流 $I_{\text{sleep}} = 0.8\,\mu\text{A}$；
- 单次 Sniff 唤醒总有效耗电折算（含晶振起振、PLL 锁定、检测 $4\text{ Bytes}$ 前导码与 RSSI 判定）：等效窗口 $T_{\text{rx}} = 1.40\text{ ms}$，接收态电流 $I_{\text{rx}} = 5.4\text{ mA}$（单次唤醒电荷 $q_{\text{sniff}} = 5400\,\mu\text{A}\times 0.0014\text{ s} = \mathbf{7.56\,\mu\text{As}}$）；
- 发送端网关（市电供电）每次下发关阀指令时，必须发送长度 $T_{\text{pre}} = T_{\text{check}} + 2 T_{\text{rx}} = 503\text{ ms}$ 的长前导码（在 $50\text{ kbps}$ 下为 $3,144\text{ Bytes}$ 交替 `0xAA`）。

1. **无干扰干净信道下的监听平均电流**：

    $$I_{\text{avg,clean}} = I_{\text{sleep}} + \frac{T_{\text{rx}}}{T_{\text{check}}} I_{\text{rx}} = 0.8\,\mu\text{A} + \frac{1.40\text{ ms}}{500\text{ ms}} \times 5400\,\mu\text{A} = 0.8 + 15.12 = \mathbf{15.92\,\mu\text{A}}$$

    理论续航：$\frac{1,200,000\,\mu\text{Ah}}{15.92\,\mu\text{A} \times 8760\text{ h/yr}} = \mathbf{8.60\text{ 年}}$，且平均关阀响应延迟仅 **$0.25\text{ 秒}$**！

### 2.2 算例二：当收发双方均为电池供电节点时，如何求系统总能耗最小的最优周期 $T_{\text{check}}^*$？

若两台电池供电节点点对点通信（每秒发包频率为 $f_{\text{pkt}}$，例如平均每小时发 $1$ 包即 $f_{\text{pkt}} = \frac{1}{3600}\text{ Hz}$），监听间隔 $T_{\text{check}}$ 设得太短会导致接收方频繁醒来耗电，设得太长又会迫使发送方每次发射超长前导码耗电！列写收发双方总平均电流目标函数：

$$
I_{\text{sys}}(T_{\text{check}}) = I_{\text{sleep}} + \underbrace{\frac{T_{\text{rx}} \, I_{\text{rx}}}{T_{\text{check}}}}_{\text{接收方周期监听}} + \underbrace{f_{\text{pkt}} \cdot T_{\text{check}} \cdot I_{\text{tx}}}_{\text{发送方长前导发射}}
$$

对 $T_{\text{check}}$ 求一阶导数并令其为零 $\frac{d I_{\text{sys}}}{d T_{\text{check}}} = -\frac{T_{\text{rx}} I_{\text{rx}}}{T_{\text{check}}^2} + f_{\text{pkt}} I_{\text{tx}} = 0$，立即得到**系统全局最优监听周期闭式解**：

$$
T_{\text{check}}^* = \sqrt{\frac{T_{\text{rx}} \, I_{\text{rx}}}{f_{\text{pkt}} \, I_{\text{tx}}}}
$$

代入参数：$T_{\text{rx}} = 1.4\text{ ms}$，$I_{\text{rx}} = 5.4\text{ mA}$，$I_{\text{tx}} = 13.4\text{ mA}$（$+14\text{ dBm}$），$f_{\text{pkt}} = \frac{1}{3600}\text{ Hz}$：

$$
T_{\text{check}}^* = \sqrt{\frac{0.0014 \times 5.4}{(1/3600) \times 13.4}} = \sqrt{\frac{0.00756}{0.003722}} = \sqrt{2.031} = \mathbf{1.425\text{ 秒}}
$$

此时接收方监听平均电流（$5.30\,\mu\text{A}$）与发送方长前导平均电流（$5.30\,\mu\text{A}$）精确相等，系统总平均无线开销被压至全局最低点 **$10.6\,\mu\text{A}$**！

---

## 3. 参考固件配置：Semtech SX1262 硬件自主 LoRa CAD 周期监听模式

在 LoRa 节点上实现 WoR，切忌用纯 RSSI 检测（LoRa 信号常藏在热噪声底之下，RSSI 根本看不见！），而应配置 SX1262 的硬件 `SetCadParams` + `SetCad` 自动状态机，在极低功耗下仅检测 LoRa 扩频啁啾前导：

```c
#include <stdint.h>
#include <stdbool.h>

/* Semtech SX1262 SPI 操作码 (依据 SX1261/2 Datasheet Rev 2.1) */
#define SX1262_CMD_SET_CAD_PARAMS    0x88
#define SX1262_CMD_SET_CAD           0xC5
#define SX1262_CMD_SET_SLEEP         0x84
#define SX1262_IRQ_CAD_DONE          (1U << 7)
#define SX1262_IRQ_CAD_DETECTED      (1U << 8)

extern void sx1262_spi_write_cmd(uint8_t opcode, const uint8_t *params, uint8_t len);
extern void sx1262_enter_rx_single(uint32_t timeout_ms);
extern void mcu_enter_stop2_ms(uint32_t sleep_ms);

/* 配置 SF9 / BW 125 kHz 下的最优 CAD 检测参数 (Semtech AN1200.48 推荐值):
 * cadSymbolNum = 0x02 (4 个符号), cadDetPeak = 24, cadDetMin = 10,
 * cadExitMode  = 0x01 (CAD_RX: 若检出前导码, 芯片硬件自动无缝转入 RX 收包, 无需等 MCU 干预!)
 */
void lora_wor_init_cad_sf9(void) {
    uint8_t params[7] = {
        0x02,       /* 4 symbols CAD 窗口 (~16.4 ms @ SF9/125kHz, 极大降低虚警误唤醒!) */
        24,         /* cadDetPeak: 依据 SF9 推荐峰值相关性门限 */
        10,         /* cadDetMin */
        0x01,       /* cadExitMode: 检出有效 LoRa 活动后硬件直接进 RX, 未检出退回 STDBY_RC */
        0x00, 0x10, 0x00 /* rxTimeout (步长 15.625 us -> 约 64 ms 覆盖前导尾部至包头) */
    };
    sx1262_spi_write_cmd(SX1262_CMD_SET_CAD_PARAMS, params, sizeof(params));
}

/* 周期唤醒执行单次 CAD 探测; 仅当 DIO1 触发 CAD_DETECTED 才唤醒主协议栈收包 */
void lora_wor_duty_cycle_step(uint32_t check_interval_ms) {
    sx1262_spi_write_cmd(SX1262_CMD_SET_CAD, NULL, 0);
    /* 等待 DIO1 硬件中断唤醒 MCU (期间 MCU 进 Sleep); 若无 CAD_DETECTED: */
    uint8_t sleep_cfg = 0x04; /* Warm Start (保留寄存器配置, 电流 ~0.6 uA) */
    sx1262_spi_write_cmd(SX1262_CMD_SET_SLEEP, &sleep_cfg, 1);
    mcu_enter_stop2_ms(check_interval_ms);
}
```

---

## 4. 现场失效边界：虚警风暴与法规占空比违例

1. **同频噪声引发的“虚警唤醒风暴（False Wake-Up Storm）”**：在 433 MHz 或 868 MHz 繁忙城区，如果 `Sniff Mode` 只靠单一固定 RSSI 门限（如 `-100 dBm`）触发接收，附近汽车遥控钥匙、变频器杂散或邻网流量每秒钟都能触发节点白白醒来进入全速接收数十毫秒，瞬间把平均电流从 $15\,\mu\text{A}$ 拉爆到 $500\,\mu\text{A}$！**必须同时启用前导码符号相关性判定（PQT / LoRa CAD）+ 动态底噪自适应门限**，绝不单独依赖静态 RSSI 门限。
2. **欧洲 ETSI 1% 占空比法规封死超长前导**：在欧洲 $868.0\sim 868.6\text{ MHz}$ 子频段（ETSI EN 300 220-2 强制规定占空比 $\le 1\%$，即每小时累计发射不得超过 $36\text{ s}$），如果一台网关需要用 $1.0\text{ s}$ 长前导轮流唤醒 $50$ 台终端节点，发到第 36 台就彻底耗光了一整小时的法定发射额度！密集多节点下行唤醒必须改用**带时间同步的信标槽位机制（如 LoRaWAN Class B 同步 Ping Slot 或 IEEE 802.15.4e TSCH）**，用全网公共同步信标取代冗长的单播前导码。

---

## 参考文献

1. Piyare, R., Murphy, A. L., Kiraly, C., Tosato, P., & Brunelli, D., "Ultra Low Power Wake-Up Radios: A Hardware and Networking Survey," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 4, pp. 2117–2157, 2017.
2. Texas Instruments, *SWRA538: CC13xx Wake-on-Radio (WoR) Using `CMD_PROP_RX_SNIFF`*, Application Note, 2017.
3. Semtech Corporation, *AN1200.48: SX1261/SX1262 LoRa Channel Activity Detection (CAD) Performance Evaluation*, Application Note Rev 1.0, 2019.
4. ams AG, *AS3933: 3D Low-Power 125 kHz Wake-Up Receiver Datasheet*, Rev. 1.7, 2015.
5. LoRa Alliance, *LoRaWAN 1.0.4 Specification* (Class A / Class B Synchronized Beacon & Ping Slot Downlink Architecture), 2020.
