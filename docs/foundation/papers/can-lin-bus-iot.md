---
schema_version: '1.0'
id: can-lin-bus-iot
title: CAN/LIN 总线在 IoT 中的应用
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 16
prerequisites: UNKNOWN
tags:
  - CAN
  - LIN
  - 工业总线
  - CAN FD
  - 车联网
  - 差分信号
  - 仲裁
---
# CAN/LIN 总线在 IoT 中的应用

## 1. 工程痛点：为什么把 UART/RS-485 搬到强电磁干扰的电池柜或机器人关节上频繁碰撞丢帧，而 CAN/LIN 却能实现“零冲突确定性仲裁 + 极低成本分层组网”？

在商用车联网（T-Box）、储能电池簇管理（BMS）、工业协作机器人关节与农机自动化控制中，多节点实时总线面临三大严峻挑战：
1. **多主并发碰撞毁帧**：普通 RS-485 只能靠主站单线程轮询（Polling），一旦某个从节点发生紧急过流告警，必须苦等主站轮询到自己才能上报；若强行多主抢发，两帧在物理线上叠加撞毁，整包作废重传。
2. **总线终端电阻漏贴或支线（Stub）过长引发显隐性反射**：把 CAN 总线接成星型拓扑或只在单端贴一颗 $120\ \Omega$ 电阻，在 $500\text{ kbps}\text{–}1\text{ Mbps}$ 下反射波直接扭曲采样点电平，疯狂触发 `Bit Error` 和 `Stuff Error` 直到节点进入 `Bus-Off` 离线锁定。
3. **全车/全机一律上 CAN 导致小执行器 BOM 爆炸**：车窗电机、氛围灯、座椅温度开关这类只需几十字节每秒、对微秒级延迟不敏感的低速子节点，若全部配 CAN 控制器 + 外部晶振 + 差分收发器，单节点仅通信硬件就要多花 `1.2–2.0 USD`。

汽车与工业电子给出了教科书级的分层答案：**骨干实时控制网络用差分多主无损仲裁的 CAN / CAN FD（ISO 11898-1:2015），末端低速低成本传感/执行子网用单线主从免晶振的 LIN（ISO 17987）**！

---

## 2. CAN / CAN FD 线与无损仲裁机理与 LIN 单线主从架构对比

### 2.1 CAN 物理层显性（Dominant `0`）压倒隐性（Recessive `1`）的无损逐位仲裁

CAN 总线由 `CAN_H` 和 `CAN_L` 组成 $120\ \Omega$ 特征阻抗双绞差分线：
- **隐性态（逻辑 `1`）**：收发器释放总线，两端通过 $120\ \Omega$ 终端电阻回到共模中心 $V_{\text{CANH}} \approx V_{\text{CANL}} \approx 2.5\text{ V}$（$V_{\text{diff}} \approx 0\text{ V}$）；
- **显性态（逻辑 `0`）**：任一节点拉高 `CAN_H` 至 $3.5\text{ V}$、拉低 `CAN_L` 至 $1.5\text{ V}$（$V_{\text{diff}} \approx +2.0\text{ V}$）。

```text
多主并发零冲突仲裁实例 (节点 A 发 ID = 0x102，节点 B 同微秒发 ID = 0x105)：
  Bit 位序 :  10   9   8   7   6   5   4   3   2   1   0
  节点 A TX:   0   0   1   0   0   0   0   0   0   1   0   (0x102)
  节点 B TX:   0   0   1   0   0   0   0   0   1   0   1   (0x105)
  总线电平 :   0   0   1   0   0   0   0   0  [0]  1   0   ◄── 第 2 位节点 A 发显性 0，节点 B 发隐性 1！
                                               ▲
  节点 B 边发边回读 RXD 发现“我发 1 总线却是 0” ──► 瞬间静默退出发送转入接收态！
  节点 A 全程毫无察觉，1 比特时间都不浪费，继续完整发出高优急停帧 (零碰撞、零重传)!
```

### 2.2 经典 CAN 2.0B vs CAN FD vs LIN 2.2A 核心规格横评

| 架构维度 | 经典 CAN 2.0A/B（ISO 11898-1） | **CAN FD（Flexible Data-Rate）** | **LIN 2.2A / ISO 17987** |
|----------|--------------------------------|----------------------------------|--------------------------|
| **物理介质与拓扑** | 2 线差分双绞，两端各接 $120\ \Omega$ 终端 | 同左（需用支持 $5\text{ Mbps}$ 的高速收发器如 `TJA1044GT`） | **1 线单端 $12\text{ V}$ 开漏**（主节点 $1\text{ k}\Omega$ 上拉，免终端电阻） |
| **仲裁与速率** | 多主无损仲裁，最高 **$1\text{ Mbps}$**（$<40\text{ m}$） | 仲裁段 $\le 1\text{ Mbps}$，**数据段切换提速至 $2\text{–}5\text{ Mbps}$** | **单主多从严格时间表调度（TDMA）**，最高 **$20\text{ kbps}$**（常用 $19.2\text{ kbps}$） |
| **单帧有效载荷** | 最多 **$8\text{ Bytes}$** | 跃升至 **$64\text{ Bytes}$**（大幅削减 OTA 与雷达点云分包开销！） | $1\text{–}8\text{ Bytes}$ |
| **时钟与节点 BOM** | 必须高精度石英晶振（容差 $\le \pm 0.5\%$） | 必须高精度晶振（$\le \pm 0.2\%$） | **从机靠同步场 `0x55` 自动锁定主时钟，可省外部晶振**（单节点仅需普通 UART + `0.25 USD` `TJA1021`！） |

---

## 3. 核心位定时（Bit Timing）配置与总线负载率不跳步手算算例

### 3.1 算例一：STM32 `bxCAN / FDCAN` 精确 $500\text{ kbps}$ 位定时与采样点（$87.5\%$）手算

CiA 301（CANopen）与车厂规范强烈推荐将 CAN 位采样点设定在 **$75\% \sim 87.5\%$** 处，以留足最大传播延迟补偿与重同步跳宽（SJW）。一个完整标称位时间 $t_{\text{bit}}$ 由 4 段整数倍时间份额（Time Quanta, $t_q = \frac{\text{BRP}}{f_{\text{CAN\_CLK}}}$）拼成：

$$N_{\text{tq}} = \underbrace{1}_{\text{SYNC\_SEG}} + \underbrace{T_{\text{BS1}}}_{\text{PROP\_SEG} + \text{PHASE\_SEG1}} + \underbrace{T_{\text{BS2}}}_{\text{PHASE\_SEG2}}, \qquad \text{Sample Point} = \frac{1 + T_{\text{BS1}}}{N_{\text{tq}}}$$

**代入参数计算**：设 STM32F4 `APB1` 供给 `bxCAN` 的外设时钟为 $f_{\text{CAN\_CLK}} = 42.0\text{ MHz}$，目标波特率 $B = 500\text{ kbps}$（$t_{\text{bit}} = 2.000\ \mu\text{s}$），目标采样点 $87.5\%$：
1. 选每比特总份额数 $N_{\text{tq}} = 16\ t_q$（或 $14\ t_q$，注意 $42\text{ MHz} / 500\text{ kHz} = 84$ 必须是整数倍！拆解因数 $84 = 6 \times 14$，故取预分频 **$\text{BRP} = 6$**，$t_q = 6 / 42\text{ MHz} = 142.86\text{ ns}$，总份额数 **$N_{\text{tq}} = 14\ t_q$**！）；
2. 分配各段长度：令 `SYNC_SEG = 1`，`BS1 = 11`（含传播段与相位缓冲段 1），`BS2 = 2`（相位缓冲段 2），`SJW = 1`（或 `2`，须满足 $\text{SJW} \le \min(4, T_{\text{BS2}})$）：
    - 总份额校验：$1 + 11 + 2 = 14\ t_q \implies B = \frac{42\text{ MHz}}{6 \times 14} = \mathbf{500.000\text{ kbps}}$（零波特率误差！）；
    - 采样点位置校验：

        $$\text{SP} = \frac{1 + 11}{14} = \frac{12}{14} \approx \mathbf{85.7\%} \in [75\%, 87.5\%]\ (\text{最优窗口!})$$

3. **核验此配置容许的最大晶振时钟频偏 $\Delta f_{\max}$**：

    $$\Delta f_{\max} = \min\!\left(\frac{\text{SJW}}{20 \, N_{\text{tq}}},\ \frac{\min(T_{\text{BS1}}, T_{\text{BS2}})}{2(13 N_{\text{tq}} - T_{\text{BS2}})}\right) = \min\!\left(\frac{2}{280},\ \frac{2}{2(182 - 2)}\right) = \min(0.714\%,\ 0.556\%) = \mathbf{\pm 0.556\%}$$

    这就是为什么 CAN 节点**绝对不能使用精度只有 $\pm 1\%\text{–}2\%$ 的片内 RC 振荡器（HSI）**，必须外挂石英晶振（$\pm 50\text{ ppm} = \pm 0.005\%$）的数学证明！

### 3.2 算例二：CAN 总线实时负载率（Bus Load）红线校验

一条标准 11-bit ID、满载 8 字节数据的经典 CAN 帧，含起始/控制/CRC15/ACK/EOF 与最坏位填充（约 $15\%$ 额外填充位）后，单帧平均长度约 **$L_{\text{frame}} \approx 125\text{ bits}$**。若储能 BMS 集群内有 20 个模块，每个模块每 $20\text{ ms}$（$50\text{ Hz}$）发送 2 帧遥测报文（全网每秒 $20 \times 50 \times 2 = 2{,}000\text{ frames/s}$），在 $500\text{ kbps}$ 总线上的实时负载率为：

$$U_{\text{bus}} = \frac{2{,}000\text{ frames/s} \times 125\text{ bits}}{500{,}000\text{ bps}} = \frac{250{,}000}{500{,}000} = \mathbf{50.0\%}$$

工程铁律：**实时控制系统 CAN 稳态总线负载必须压在 $\le 40\% \sim 50\%$**（一旦超过 $70\%$，低优先级报文的最坏排队延迟将呈指数爆炸引发超时掉线！）；若需继续翻倍上报量，应平滑升级至 **CAN FD（64 字节载荷 + $2\text{ Mbps}$ 数据段）**，同等吞吐下负载率直接骤降至 **$11\%$**！

---

## 4. 生产级 C 实现：LIN 帧同步头（Break + `0x55` + PID 奇偶校验）与 CAN `Bus-Off` 硬件自动恢复

```c
#include <stdint.h>

/* 1. LIN 2.x 受保护标识符 PID (Protected Identifier) 奇偶位精确编码：
 * 低 6 位为帧 ID (0..59 常规帧)，bit6 = P0 (偶校验), bit7 = P1 (奇校验)
 * P0 = ID0 ^ ID1 ^ ID2 ^ ID4
 * P1 = ~(ID1 ^ ID3 ^ ID4 ^ ID5) */
uint8_t lin_calc_pid(uint8_t id6) {
    id6 &= 0x3FU;
    uint8_t p0 = ((id6 >> 0U) ^ (id6 >> 1U) ^ (id6 >> 2U) ^ (id6 >> 4U)) & 0x01U;
    uint8_t p1 = (~((id6 >> 1U) ^ (id6 >> 3U) ^ (id6 >> 4U) ^ (id6 >> 5U))) & 0x01U;
    return (uint8_t)(id6 | (p0 << 6U) | (p1 << 7U));
}

/* 2. LIN 2.x 增强型校验和（Enhanced Checksum）：覆盖 PID 与 1..8 字节数据，采用进位回卷加后取反 */
uint8_t lin_calc_enhanced_checksum(uint8_t pid, const uint8_t *data, uint8_t len) {
    uint16_t sum = pid;
    for (uint8_t i = 0; i < len; i++) {
        sum += data[i];
        if (sum >= 256U) {
            sum -= 255U; /* 8-bit 进位回卷加 (Carry-Wrap Addition) */
        }
    }
    return (uint8_t)(~sum & 0xFFU);
}
```

---

## 5. 真实失效边界与硬件防坑准则

1. **CAN `Bus-Off`（发送错误计数器 $\text{TEC} > 255$）永久离线锁死**：
    当现场短暂发生总线对地短路或强变频器干扰时，发包节点 $\text{TEC}$ 迅速冲破 255 进入 `Bus-Off` 自我隔离态以防拖死全网。如果初始化时漏开 **`ABOM = ENABLE`（自动离线恢复）** 且软件没有做退避重连状态机（例如先快恢复 $100\text{ ms}$ 试 5 次，仍失败转慢恢复 $1\text{ s}$），节点即使在干扰消失后也会**永远失联直到人工断电重启**！
2. **禁止在 CAN 收发器前端并联大电容滤除干扰**：
    $1\text{ Mbps}$ CAN 比特宽度仅 $1\ \mu\text{s}$，若随手在 `CAN_H/CAN_L` 对地贴了 $10\text{ nF}$ 滤波电容，差分边沿直接拖垮成三角波！ESD 保护必须选用专为高速 CAN 设计的超低结电容双向 TVS（如 `PESD1CAN` / `NUP2105L`，结电容 $< 15\text{ pF}$，工作电压 $\pm 24\text{ V}$ 兼容 $24\text{ V}$ 卡车蓄电池误短接！），并采用**分裂终端（Split Termination：$60\ \Omega + 60\ \Omega$ 中点经 $4.7\text{ nF}$ 电容接地）**强力吸收高频共模辐射。

---

## 参考文献

[1] ISO (International Organization for Standardization), *ISO 11898-1:2015 — Road Vehicles — Controller Area Network (CAN) — Part 1: Data Link Layer and Physical Signalling (Classical CAN & CAN FD)*, 2015.  
[2] ISO, *ISO 17987-3:2016 — Road Vehicles — Local Interconnect Network (LIN) — Part 3: Protocol Specification*, 2016.  
[3] CAN in Automation (CiA), *CiA 301 / CiA 601-1: CANopen & CAN FD Bit-Timing and Physical Layer Recommendations*, 2021.  
[4] Texas Instruments, *Introduction to the Controller Area Network (CAN)*, Application Report SLOA101B, 2016.
