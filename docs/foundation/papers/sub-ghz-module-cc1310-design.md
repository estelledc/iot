---
schema_version: '1.0'
id: sub-ghz-module-cc1310-design
title: Sub-GHz无线模组CC1310硬件设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lora-chip-architecture
  - pcb-antenna-design-iot
  - crystal-oscillator-selection-iot
tags:
  - Sub-GHz
  - CC1310
  - TI
  - 射频硬件
  - 智能表计
  - 远距离
  - IoT
---
# Sub-GHz无线模组CC1310硬件设计

在地下管井智能水表、高层楼宇配电集抄与大跨度仓储温湿度监测网络中，$2.4\text{ GHz}$ 频段（BLE / Zigbee / Wi-Fi）常常面临双重物理困境：一是波长仅 $12.5\text{ cm}$，穿过两堵钢筋混凝土承重墙或铸铁井盖边缘缝隙时衰减高达 $25\sim 40\text{ dB}$；二是消费级路由器与蓝牙设备密集拥挤，底噪抬升严重。

转向 $1\text{ GHz}$ 以下的 **Sub-GHz 免许可频段**（如中国无线抄表专用 $470\sim 510\text{ MHz}$、全球 $433\text{ MHz}$、欧洲 $868\text{ MHz}$ 与北美 $915\text{ MHz}$），可在相同发射功率下直接赢回 $9\sim 15\text{ dB}$ 的自由空间链路预算与更强的障碍物绕射能力。德州仪器（TI）**CC1310** 将 ARM Cortex-M3 主控、Cortex-M0 射频基带以及独立运行的超低功耗传感器控制器（Sensor Controller Engine, SCE）集成在单颗芯片内，但其硬件落地成败高度依赖差分巴伦阻抗匹配、窄带晶振频偏预算、天线电尺寸效率与纽扣电池低温脉冲压降抑制。

---

## 1. Sub-GHz 传播物理增益与窄带/扩频路线定位

### 1.1 Friis 自由空间路径损耗与菲涅耳绕射优势

根据 Friis 传输方程，收发距离为 $d$（单位：$\text{km}$）、载波频率为 $f$（单位：$\text{MHz}$）时的自由空间路径损耗（FSPL）为：

$$
\text{FSPL(dB)} = 32.44 + 20 \log_{10}(d_{\text{km}}) + 20 \log_{10}(f_{\text{MHz}})
$$

仅从电磁波有效接收孔径（$A_e = \frac{\lambda^2 G_r}{4\pi}$）角度看，频率每降低一半，空间路径损耗即减少 **$6.02\text{ dB}$**（在自由空间等效于通信距离翻倍）：
- $433.92\text{ MHz}$（$\lambda = 69.1\text{ cm}$）相比 $2440\text{ MHz}$（$\lambda = 12.3\text{ cm}$），仅自由空间损耗就低了 $20\log_{10}(2440 / 433.92) = \mathbf{15.0\text{ dB}}$；
- $470\text{ MHz}$（$\lambda = 63.8\text{ cm}$）相比 $2440\text{ MHz}$ 低 **$14.3\text{ dB}$**；$868\text{ MHz}$（$\lambda = 34.6\text{ cm}$）相比 $2440\text{ MHz}$ 低 **$9.0\text{ dB}$**。
- 同时，钢筋混凝土墙内的钢筋网格间距（通常 $15\sim 20\text{ cm}$）与 $2.4\text{ GHz}$ 半波长同量级，形成强反射屏蔽；而长波长的 Sub-GHz 电磁波不仅介质吸收损耗小（单堵 $20\text{ cm}$ 混凝土墙衰减约 $6\sim 9\text{ dB}$，而 $2.4\text{ GHz}$ 达 $14\sim 18\text{ dB}$），在建筑物拐角处的刀刃绕射损耗也显著更低。

### 1.2 CC1310（窄带/中速 GFSK/LRM）与 SX1276/SX1262（LoRa 扩频）的工程取舍

| 对比维度 | TI CC1310（无线 SoC） | Semtech SX1262 / SX1276 + 外挂 MCU | 硬件架构选型判据 |
| :--- | :--- | :--- | :--- |
| **芯片集成形态** | **三核单芯片 SoC**（Cortex-M3 + RF M0 + SCE） | 纯射频收发器（SPI 接口，必须外配 STM32L 等主控） | CC1310 省去一颗外部 MCU 及双晶振，PCB 面积缩小 $35\%+$ |
| **物理层调制** | 2-GFSK / 4-GFSK、OOK、TI 长距扩频模式（LRM, DSSS） | LoRa 线性调频扩频（CSS）+ GFSK | 50 kbps 高速发包（缩短空中时间省电）选 CC1310；极限弱信号抗噪选 LoRa |
| **典型接收灵敏度** | $-110\text{ dBm}$（@ $50\text{ kbps}$ GFSK, $868\text{ MHz}$）；$-124\text{ dBm}$（@ $625\text{ bps}$ LRM） | $-137\sim -148\text{ dBm}$（@ $\text{SF12}$, $\text{BW}=125\text{ kHz}$, 约 $293\text{ bps}$） | 单跳 $3\sim 10\text{ km}$ 稀疏郊区选 LoRa；楼宇密集百米～千米高频集抄选 CC1310 |
| **接收态与发射态电流** | **RX 仅 $5.4\text{ mA}$**；TX $+14\text{ dBm}$ 为 $13.4\text{ mA}$（@ $868\text{ MHz}$, DCDC 开） | RX 约 $4.6\sim 10.8\text{ mA}$（仅射频芯片，不含外挂 MCU 功耗） | $50\text{ kbps}$ 下 CC1310 发完 32 字节仅耗时 $6\text{ ms}$，单包能耗仅 LoRa SF12 的 **$1/150$**！ |

---

## 2. CC1310 异构三核架构与微安级自主传感机制

查阅 TI *CC1310 Datasheet*（SWRS183），芯片内部由三个各司其职的处理器域与一套自适应电源管理系统组成：

```
┌─────────────────────────────────────────────────────────────────────────┐
│                       TI CC1310 SimpleLink SoC                          │
│                                                                         │
│  ┌─────────────────────────┐      ┌──────────────────────────────────┐  │
│  │ 主处理器: ARM Cortex-M3 │      │ 射频核: ARM Cortex-M0 Radio Core │  │
│  │ 48 MHz, 128KB Flash     │◄────►│ 固化 ROM 物理层 + RAM Patch      │  │
│  │ 20KB SRAM (运行 TI-RTOS)│ 邮箱 │ 自动控制 PLL/AGC/前导码/CRC/AES  │  │
│  └────────────┬────────────┘      └─────────────────┬────────────────┘  │
│               │ 共享 2KB 超低漏电 ULL SRAM          │                   │
│               ▼                                     ▼                   │
│  ┌────────────────────────────────────┐    ┌─────────────────────────┐  │
│  │ 传感器控制器: Sensor Controller    │    │ 差分射频前端 RF_P / RF_N│  │
│  │ 16-bit 专用 RISC 状态机 (AUX 域)   │    │ +14 dBm PA / 低噪 LNA   │  │
│  │ 主核休眠时独立轮询 12-bit ADC/I2C  │    └─────────────────────────┘  │
│  └────────────────────────────────────┘                                 │
└─────────────────────────────────────────────────────────────────────────┘
```

1. **为什么需要独立的 Sensor Controller Engine（SCE）？**
    在无磁电感脉冲水表（LC 谐振阻尼检测无磁金属转盘旋转）中，传感器必须以 **$16\sim 32\text{ Hz}$** 的频率不间断采样叶片位置，而无线抄表每天只需上传 $1\sim 2$ 次。如果每次采样都唤醒 $48\text{ MHz}$ 的 Cortex-M3 主核与主系统总线，平均电流将突破 $150\,\mu\text{A}$。
    CC1310 将 `AUX` 域中的 SCE 设计为仅配 $2\text{ KB}$ 超低漏电 RAM 的极简 16-bit 处理器：当 Cortex-M3 与 $20\text{ KB}$ 主 SRAM 全部处于深度待机（Standby，基础电流仅 **$0.7\,\mu\text{A}$**）时，SCE 可利用 $2\text{ MHz}$ 快启 RC 时钟在几微秒内完成一次 ADC 采样或 LC 计数比较，随后立即睡回 $32.768\text{ kHz}$ 节拍——**实现 $1\text{ Hz}$ 连续 12-bit ADC 阈值监测的总平均电流仅约 $0.95\sim 1.2\,\mu\text{A}$**，只有检测到水流累积满 $1\text{ m}^3$ 或发生磁攻击拆表告警时才发中断唤醒 Cortex-M3 启动无线栈。

---

## 3. 射频前端、时钟频偏与低温电池电源硬件设计

### 3.1 差分射频巴伦匹配（Balun）与偏置拓扑选择

CC1310 的射频引脚 `RF_P` 与 `RF_N` 为差分平衡端口，而外接弹簧天线或同轴接口为 $50\,\Omega$ 单端不平衡负载，同时功率放大器（PA）需要直流偏置且必须滤除二次、三次谐波（如 $470\text{ MHz} \times 2 = 940\text{ MHz}$ 恰好落入蜂窝通信下行频段，超标将直接导致 SRRC/CE 杂散认证失败）。

```
CC1310 封装引脚               分立 LC 晶格巴伦 (Lattice Balun)             五阶谐波低通滤波器         50Ω 天线端口
   RF_P ─────────┬───────[ L_b1 ]───────┬────────[ C_dc ]────────┬───────[ L_f1 ]───┬───[ L_f2 ]───┬────► ANT
                 │                      │                        │                  │              │
   RF_N ───┬─────┼───────[ C_b1 ]───────┘                        │                  │              │
           │     │                                               │                  │              │
   RX_TX ──┼──[ L_bias ] (外偏置电感, 提升 PA 效率约 +1 dB)      [ C_b2 ]          [ C_f1 ]       [ C_f2 ]
           │     │                                               │                  │              │
          [C_rx] └───────[ C_p ]─────────────────────────────────┴──────────────────┴──────────────┴────► GND
```

- **外部偏置（External Bias，使用 `RX_TX` 引脚） vs 内部偏置（Internal Bias）**：在 $+14\text{ dBm}$ 满功率输出需求下，推荐使用 `RX_TX` 外接偏置电感拓扑；若追求极致精简 BOM 面积，可选用 Johanson Technology 针对 CC1310 定制的 `0805` 单颗低温共烧陶瓷集成巴伦（如 $868/915\text{ MHz}$ 专用 `0896BM15A0001` 或 $433\text{ MHz}$ 专用 `0433BM15A0001`，内置巴伦与谐波滤波器，将 11 颗 0402 分立阻容缩减为 1 颗器件，但固件 `ccfg.c` 中的 `SET_CCFG_MODE_CONF_VDDR_EXT_LOAD` 与 `rfSettings` 偏置模式位必须与实际硬件一一对应，配错会导致发射功率暴跌 $10\text{ dB}$ 以上！）。
- **天线物理尺寸硬约束**：在 $433\text{ MHz}$ 下，$\lambda/4 \approx 17.3\text{ cm}$。若强行把天线做成一块长仅 $25\text{ mm}$ 的微型 PCB 曲流走线或贴片陶瓷天线（电小天线 $ka \ll 1$），根据 **Chu-Harrington 极限**，辐射效率往往跌至 $10\%\sim 20\%$（白白损失 $-7\sim -10\text{ dB}$ 增益，把 Sub-GHz 省下来的路径优势全部亏光！），且阻抗带宽极窄，人手靠近或装入塑料水表壳后中心频率立即偏谐失配。表计终端应优先预留空间布置谐振螺旋弹簧天线或外引鞭状天线，并在馈点用矢量网络分析仪（VNA）**带着最终塑料外壳与电池原位调校 $\pi$ 型预留匹配位**，确保工作频段回波损耗 $S_{11} < -10\text{ dB}$（$\text{VSWR} < 2.0$）。

### 3.2 $24\text{ MHz}$ 射频主晶振负载电容与窄带频偏陷阱

CC1310 要求一颗 **$24\text{ MHz}$ 基频石英晶振**作为射频锁相环（PLL）基准。特别注意：**CC1310 芯片内部集成了可软件微调的片上负载电容阵列（Internal Cap-Array，默认等效负载电容 $C_L \approx 7\sim 9\text{ pF}$）**！因此在标准参考设计中，`X24M_P` 与 `X24M_N` 引脚外部**严禁再按老习惯盲目焊接两颗 $15\text{ pF}$ 外置负载电容**，否则总负载电容翻倍会把射频载波强行拉偏数十 ppm 甚至导致晶振停振。

---

## 4. 最小手算算例：窄带晶振频偏失锁与低温纽扣电池储能电容设计

### 4.1 算例一：为什么窄带 Sub-GHz 绝不能随便用 $\pm 30\text{ ppm}$ 廉价晶振？

设某远距离传感器网络工作在 $f_c = 868.300\text{ MHz}$，为了追求高灵敏度（$-117\text{ dBm}$），工程师在 SmartRF Studio 中配置了 **$4.8\text{ kbps}$ 窄带 2-GFSK 模式**：频偏 $\Delta f_{\text{dev}} = \pm 2.4\text{ kHz}$，按卡森公式（Carson's Rule）信号占用带宽为：

$$
B_{\text{sig}} = 2 \left( \Delta f_{\text{dev}} + \frac{R_b}{2} \right) = 2 \times (2.4 + 2.4)\text{ kHz} = 9.6\text{ kHz}
$$

若将接收机中频信道滤波器带宽设为 $B_{\text{RX}} = 34\text{ kHz}$，而采购为了省 $0.3$ 元将收发两端的 $24\text{ MHz}$ 晶振换成了综合容差为 **$\pm 30\text{ ppm}$**（初始频差 $\pm 15\text{ ppm}$ + $-40\sim +85\,^\circ\text{C}$ 温漂 $\pm 12\text{ ppm}$ + 5 年老化 $\pm 3\text{ ppm}$）的普通晶振：

1. **单端最大载波频率偏移**：

    $$\Delta f_{\text{single}} = 868.300\times 10^6\text{ Hz} \times 30\times 10^{-6} = \pm 26.05\text{ kHz}$$

2. **当发射机置于夏日暴晒井盖下（偏 $+26.05\text{ kHz}$）、接收网关置于空调机房（偏 $-26.05\text{ kHz}$）时，最坏收发相对载波差**：

    $$\Delta f_{\text{total}} = 26.05 - (-26.05) = \mathbf{52.10\text{ kHz}}$$

3. **信道滤波器所需最小通行带宽**：

    $$B_{\text{RX,min}} = B_{\text{sig}} + \Delta f_{\text{total}} = 9.6\text{ kHz} + 52.1\text{ kHz} = \mathbf{61.7\text{ kHz}} > 34\text{ kHz}$$

**后果**：夏日高温时段信号能量会彻底滑出 $34\text{ kHz}$ 接收滤波器通带之外，导致链路在距离网关仅 $10$ 米处也 **100% 丢包断联**！
- **解决途径**：要么把接收带宽放宽至 $78\text{ kHz}$（代价是热噪声底噪抬升 $10\log_{10}(78/34) = 3.6\text{ dB}$，损失约 $35\%$ 通信距离）；要么选用全温区总频偏 $\le \pm 10\text{ ppm}$ 的高稳晶振甚至 $\pm 2\text{ ppm}$ TCXO（此时 $\Delta f_{\text{total}} \le 3.5\text{ kHz}$，可放心启用超窄带接收）。

### 4.2 算例二：CR2032 在 $-20\,^\circ\text{C}$ 发射瞬间的欠压复位与储能电容 $C_{\text{bulk}}$ 核算

设某冷库无线温度标签由一枚半旧的 CR2032 纽扣电池供电，在 $-20\,^\circ\text{C}$ 低温下：
- 电池开路电压降至 $V_{\text{OC}} = 2.75\text{ V}$，但电解液黏度剧增导致电池等效串联内阻飙升至 **$R_{\text{bat}} = 45\,\Omega$**；
- CC1310 欠压掉电复位（BOD）阈值为 $V_{\text{BOD}} = 1.80\text{ V}$（留 $0.20\text{ V}$ 安全裕量，要求发射结束时 `VDDS` 不得低于 $V_{\min} = 2.00\text{ V}$）；
- 标签以 $50\text{ kbps}$ 速率、$+14\text{ dBm}$ 功率（开启片上 DCDC 时 $I_{\text{TX}} = 13.4\text{ mA}$）突发发送一帧 $30\text{ Byte}$ 数据包（含 4B 前导码 + 4B 同步字 + 30B 载荷 + 2B CRC = $320\text{ bits}$），射频持续发射时间 $t_{\text{TX}} = \frac{320}{50,000} + 1.6\text{ ms (PLL 启动)} = 8.0\text{ ms}$。

1. **若仅放一颗 $1\,\mu\text{F}$ 去耦电容（时间常数 $R_{\text{bat}} C = 45\,\mu\text{s} \ll 8.0\text{ ms}$）**：
    发射开始不到 $0.2\text{ ms}$，`VDDS` 电压即直接跌落至：

    $$V_{\text{VDDS}} = V_{\text{OC}} - I_{\text{TX}} R_{\text{bat}} = 2.75\text{ V} - 0.0134\text{ A} \times 45\,\Omega = 2.75 - 0.603 = 2.147\text{ V}$$

    若电池末期 $R_{\text{bat}}$ 进一步老化至 $80\,\Omega$，$V_{\text{VDDS}} = 2.75 - 1.072 = \mathbf{1.68\text{ V} < 1.80\text{ V}}$，每次一发包就立刻触发 BOD 死机重启，陷入“上电 $\to$ 发包 $\to$ 掉电重启”的无限死循环！
2. **并联大容量低漏电缓冲电容 $C_{\text{bulk}}$**：
    在 $R_{\text{bat}} = 80\,\Omega$ 极限老化工况下，假设发射期间电池平均贡献电流约 $\bar{I}_{\text{bat}} \approx \frac{2.75 - 2.38}{80} \approx 4.6\text{ mA}$，其余差额电流 $\Delta I = 13.4 - 4.6 = 8.8\text{ mA}$ 必须在 $t_{\text{TX}} = 8.0\text{ ms}$ 内由缓冲电容放电支撑，且总压降 $\Delta V \le 2.75 - 2.00 = 0.75\text{ V}$：

    $$C_{\text{bulk}} \ge \frac{\Delta I \cdot t_{\text{TX}}}{\Delta V} = \frac{8.8\times 10^{-3}\text{ A} \times 8.0\times 10^{-3}\text{ s}}{0.75\text{ V}} = \mathbf{93.9\,\mu\text{F}}$$

    考虑到 MLCC 在直流偏置与 $-20\,^\circ\text{C}$ 下的容量衰减（X5R/X7R 约衰减 $30\%\sim 40\%$），工程上应在 `VDDS` 总线并联 **两颗 $100\,\mu\text{F} / 6.3\text{ V}$ 低漏电陶瓷电容（注意筛选绝缘漏电流 $< 0.3\,\mu\text{A}$，慎用高漏电劣质钽电容！）**，或限制单包时长、利用 CC1310 内置的 `BatMon` 电池电压监测器在低温低压时自动将发射功率回退至 $+10\text{ dBm}$（$I_{\text{TX}}$ 降至 $9.5\text{ mA}$）。

---

## 5. 各国 Sub-GHz 无线电法规与 PCB 布局铁律

### 5.1 全球主要地区免许可 Sub-GHz 法规硬边界

Sub-GHz 不像 $2.4\text{ GHz}$ 全球通用，出口硬件必须在频段、发射功率与**空中占空比（Duty Cycle）**上严格匹配目的国无线电法规：

| 地区与法规标准 | 常用频段范围 | 功率上限（ERP / EIRP） | 占空比 / 接入机制硬约束 |
| :--- | :--- | :--- | :--- |
| **中国（工信部 2019 年第 52 号公告）** | $470\sim 510\text{ MHz}$（民用无线计量仪表专用） | $\le 50\text{ mW}$（$+17\text{ dBm}$ ERP） | 单次发射持续时间 **$\le 5\text{ s}$**；仅限计量表计使用，禁止部署在车联网等非表计场景 |
| **中国（微功率短距离通用）** | $433.05\sim 434.79\text{ MHz}$ | $\le 10\text{ mW}$（$+10\text{ dBm}$ ERP） | 频带较窄，门禁/车钥匙干扰源多 |
| **欧盟（ETSI EN 300 220-2）** | $868.0\sim 868.6\text{ MHz}$（g1 子频段）<br>$869.4\sim 869.65\text{ MHz}$（g3 高功率子频段） | g1: $\le 25\text{ mW}$（$+14\text{ dBm}$ ERP）<br>g3: $\le 500\text{ mW}$（$+27\text{ dBm}$ ERP） | g1 强制 **占空比 $\le 1\%$**（每小时累计发射不得超过 $36\text{ s}$！），或启用 LBT+AFA 礼貌侦听；g3 占空比 $\le 10\%$ |
| **北美（FCC 47 CFR Part 15.247）** | $902\sim 928\text{ MHz}$ | 最高 $+30\text{ dBm}$（$1\text{ W}$ 传导） | **窄带定频受严限**（Part 15.249 场强仅约 $-1\text{ dBm}$）！要用高功率必须运行 **$\ge 50$ 信道跳频（FHSS）** 或 $-6\text{ dB}$ 带宽 $\ge 500\text{ kHz}$ 的数字宽带调制 |

### 5.2 CC1310 射频板级布局自检红线（依据 TI SWRA429 / SWRA640）

1. **片上 DCDC 电感 `DCDC_SW` 噪声隔离**：CC1310 内部集成了 $1.68\text{ V}$ 降压开关稳压器（外挂一颗 $10\,\mu\text{H}$ 功率电感与 $10\sim 22\,\mu\text{F}$ 输出电容至 `VDDR`）。该 $1.5\text{ MHz}$ 开关回路必须紧贴 `DCDC_SW` 引脚形成最小环路，且**严禁与 `RF_P`/`RF_N` 巴伦电感平行紧邻摆放**，否则开关谐波磁场互感耦合进射频输入端会直接恶化接收灵敏度 $6\sim 12\text{ dB}$。
2. **QFN 底部散热接地盘（EGP）过孔阵列**：CC1310 全芯片只有一个唯一的接地参考端——即封装底部的裸露焊盘（没有独立的周边 GND 引脚！）。该焊盘**必须打满不少于 $3\times 3 = 9$ 个（$7\times 7\text{ mm}$ RGZ 封装推荐 $4\times 4 = 16$ 个）孔径 $0.2\sim 0.3\text{ mm}$ 的接地过孔直通完整的第二层主地平面**；过孔过少引入的几百皮亨共地电感不仅破坏巴伦相位平衡，还会导致三次谐波辐射严重超标。
3. **射频走线下方地平面零切割**：巴伦与低通滤波器至天线座的 $50\,\Omega$ 微带线/共面波导正下方参考地层严禁穿过任何 SPI/UART 数字信号线；两侧包地铜皮须沿线每隔 $\le \lambda / 20$（约 $1.5\sim 3\text{ mm}$）打一排缝合屏蔽过孔（Via Fence）抑制表面波串扰。

---

## 参考文献

1. Texas Instruments, *CC1310 SimpleLink Ultra-Low-Power Sub-1 GHz Wireless MCU Datasheet*, SWRS183H, Revised 2020.
2. Texas Instruments, *CC13xx/CC26xx Hardware Configuration and PCB Design Considerations*, Application Report SWRA640G, 2022.
3. Texas Instruments, *Crystal Oscillator and Crystal Selection for the CC26xx and CC13xx Family of Wireless MCUs*, Application Report SWRA495J, 2021.
4. ETSI EN 300 220-2 V3.2.1, *Short Range Devices (SRD) Operating in the Frequency Range 25 MHz to 1 000 MHz — Part 2: Harmonised Standard for Access to Radio Spectrum*, 2018.
5. 中华人民共和国工业和信息化部, 《微功率短距离无线电发射设备目录和技术要求》（工信部公告 2019 年第 52 号，附件第（七）项 470–510 MHz 无线计量设备规范）, 2019.
