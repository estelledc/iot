---
schema_version: '1.0'
id: frequency-band-regulation-iot
title: IoT无线频段法规：ISM/免许可/许可频段
layer: 2
content_type: tutorial
difficulty: beginner
reading_time: 18
prerequisites:
  - lpwan-comparison
  - dynamic-spectrum-access
tags:
- ISM
- 频谱法规
- 占空比
- Sub-GHz
- FCC
- ETSI
- SRRC
---

# IoT无线频段法规：ISM/免许可/许可频段

## 1. 硬件出海第一课：为什么实验室调通的无线板子，发到海外会被海关扣押？

无线电频谱是受各国法律严格管制的不可再生公共资源。很多初创团队在国内实验室里用一块 433 MHz 或 915 MHz 射频模块调通了产品，以为“免许可频段就是随便发”，结果量产出海时连续踩坑：
- 发往欧盟的 LoRa 传感器因未做 **1% 占空比限制**，根本过不了 CE（RED 指令）认证；
- 发往美国的 915 MHz 设备因单信道停留时间超过 **400 ms**，被 FCC Part 15 直接拒签；
- 在国内私自把欧标 868 MHz 设备开机发射，直接撞上中国移动/联通蜂窝频段，面临无线电管理机构（SRRC）行政处罚。

理解**许可频段（Licensed）**与**免许可/ISM/SRD 频段（Unlicensed）**的法规红线，是 IoT 硬件立项与协议选型的绝对前置条件。

---

## 2. 许可频段 vs 免许可频段：工程本质差异

| 对比维度 | 许可频段（Licensed Spectrum） | 免许可频段（ISM / SRD） |
| :--- | :--- | :--- |
| **典型 IoT 技术** | NB-IoT、LTE-M (Cat-M1)、4G/5G RedCap | Wi-Fi、BLE、Zigbee、Thread、LoRaWAN、DECT NR+ |
| **使用权限** | 运营商花数十亿拍卖独占，终端通过 SIM 卡按流量/连接付费 | 免费开放，设备只需通过发射功率、带宽与占用规则认证即可上市 |
| **发射功率上限** | 较高（典型终端 $+23\text{ dBm}$，基站 $+43\text{–}46\text{ dBm}$） | 严格受限（Sub-GHz 典型 $+14\text{ dBm}$ 到 $+30\text{ dBm}$，2.4 GHz 典型 $+10\text{–}20\text{ dBm}$） |
| **干扰与 QoS 保障** | 法律保护独占频段，基站集中调度，无外来非法同频干扰 | 公共草地，需承受同频 Wi-Fi/蓝牙/微波炉干扰，法规强制**占空比**或**跳频/LBT**约束 |

---

## 3. 全球三大区域 Sub-GHz 与 2.4 GHz 核心法规硬指标对照

国际电信联盟（ITU）将全球划分为 **Region 1（欧洲、非洲、中东）**、**Region 2（美洲）**、**Region 3（亚太）**。2.4 GHz（$2400\text{–}2483.5\text{ MHz}$）是全球唯一高度统一的免许可 ISM 频段，而 **Sub-GHz（1 GHz 以下）各国碎片化极严重**：

| 地区与监管机构 | 核心 Sub-GHz 频段 | 最大等效辐射功率（ERP/EIRP） | 核心信道接入/占用约束 | 典型认证标志 |
| :--- | :--- | :--- | :--- | :--- |
| **欧盟 ETSI** (EN 300 220-2) | `863–870 MHz`（含 `868.0–868.6 MHz`、`869.4–869.65 MHz`） | 典型 `+14 dBm` (25 mW) ERP；`869.4–869.65 MHz` 允许 `+27 dBm` (500 mW) | **严格占空比限制**：`868.0–868.6` 为 **$1\%$**；`868.7–869.2` 为 **$0.1\%$**；`869.4–869.65` 为 **$10\%$**（或采用 LBT+AFA） | **CE (RED)** |
| **美国 FCC** (47 CFR Part 15.247) | `902–928 MHz`（26 MHz 宽带） | 跳频（$\ge 50$ 信道）或数字宽带调制最高 **`+30 dBm` (1 W)** 传导功率（+6 dBi 天线即 `+36 dBm` EIRP） | **无硬性占空比限制**，但要求跳频单信道最大停留时间（Dwell Time）**$\le 400\text{ ms}$**（每 20 秒窗口内） | **FCC ID** |
| **中国 SRRC**（工信部 2019 年第 52 号公告） | `470–510 MHz`（微功率民用计量仪表专用）；`433.05–434.79 MHz` | `470–510 MHz` 最高 `+17 dBm` (50 mW) ERP（原放宽的宽带扩频已大幅收紧） | `470–510 MHz` 要求单次发射时间 **$\le 5\text{ s}$**，且非计量类通用广域 LoRa 需严格遵守微功率短距规定与型号核准 | **SRRC (CMIIT ID)** |
| **日本 ARIB** (STD-T108) | `920–928 MHz` | 典型 `+13 dBm` (20 mW) ERP（部分子带允许更高） | **强制 LBT（发射前先听 $\ge 5\text{ ms}$）** + 单次发射时长限制（典型 $\le 400\text{ ms}$ 或 $4\text{ s}$ 取决于子带） | **TELEC (MIC)** |

*注：2.4 GHz 全球通用频段中，欧盟 ETSI EN 300 328 限制普通非自适应宽带设备最大 `+10 dBm` EIRP、自适应（如 Wi-Fi/BLE LBT）最高 **`+20 dBm` (100 mW) EIRP**；美国 FCC Part 15.247 允许高达 `+30 dBm`（1 W）传导功率；中国 SRRC 允许 2.4 GHz 最大 `+20 dBm` EIRP。*

---

## 4. 定量算例：ETSI 1% 占空比下，LoRa SF12 每天最多能发多少个包？

很多产品经理拍脑袋要求“欧盟 868 MHz LoRa 追踪器每 1 分钟上报一次 GPS 坐标，还要开最高距离档位 SF12”。我们来用 ETSI EN 300 220-2 法规做一次硬核合法性校验：

### 已知条件
- 频段：`868.0–868.6 MHz`（LoRaWAN EU868 三个默认主信道所在地），法定最大占空比 $D = 1\% = 0.01$；
- 单个 GPS 数据包载荷 20 字节，加上 13 字节 LoRaWAN MAC 头，在 `SF12 / BW 125 kHz / CR 4/5` 下的空中发射时长（Time-on-Air）：$T_{\text{on}} \approx 1.483\text{ s}$。

### 法规合规边界手算
1. **每小时法定最大允许累计发射时间**：

    $$
    T_{\text{allow, hour}} = 3600\text{ s} \times 1\% = 36.0\text{ s/小时}
    $$

2. **发完一个包后必须强制静默的最短冷却时间（Off-Time）**：

    $$
    T_{\text{off}} = T_{\text{on}} \times \left(\frac{1}{D} - 1\right) = 1.483\text{ s} \times 99 \approx 146.8\text{ s} \approx 2.45\text{ 分钟}
    $$

3. **单小时与全天法定最大发包上限**：

    $$
    N_{\text{hour}} = \left\lfloor \frac{36.0}{1.483} \right\rfloor = 24\text{ 包/小时}, \qquad N_{\text{day}} = 24 \times 24 = 576\text{ 包/天}
    $$

**结论与工程纠偏**：
- “每分钟发 1 次 SF12” 需要每小时发射 $60 \times 1.483 = 89\text{ s}$（占空比 $2.47\%$），**直接触犯欧盟法律**，产品无法通过 CE 认证！
- **合法解法**：要么将上报周期放宽至 $\ge 3$ 分钟；要么启用 ADR 切到 `SF7`（$T_{\text{on}} \approx 0.062\text{ s}$，每小时合法上限飙升至 $580$ 包，每分钟发 1 次仅占空比 $0.1\%$）；要么在美国市场（FCC 915 MHz，无 1% 占空比限制）改用 `DR1–DR3` 确保单包 $T_{\text{on}} \le 400\text{ ms}$（注意：FCC 915 MHz 下 `SF12` 单包远超 $400\text{ ms}$，因此在 US915 区域规范中干脆**彻底禁用了 SF11 和 SF12**！）。

---

## 5. 失效边界与工程代价

1. **网关下行占空比是隐藏瓶颈**：法规不仅约束终端，**同样约束免许可网关**！欧盟 LoRaWAN 网关在 868.1/868.3/868.5 MHz 信道上回复 RX1 确认（ACK）同样受 1% 占空比限制（每小时仅能发射 36 秒）。如果网关下面挂了 500 台终端且全开 Confirmed 上行（要求每次回 ACK），网关几分钟就会把小时配额用光、彻底哑火。因此欧盟部署必须优先把下行放到 10% 占空比的 `869.525 MHz`（RX2）窗口，并默认使用 Unconfirmed 上行。
2. **全球一版硬件的射频滤波与认证成本**：Sub-GHz 在欧美中跨越 `470 / 868 / 915 MHz`，天线长度、SAW 声表面波滤波器与阻抗匹配网络无法共用，强行做全球兼容硬件会大幅拉高 BOM 与认证费（CE + FCC + SRRC + TELEC 四套测试费常达数万至数十万元）。如果业务带宽和功耗允许，优先评估全球统一的 **2.4 GHz** 或多频段蜂窝模组（NB-IoT/LTE-M）。

---

## 6. 参考资料

- ETSI EN 300 220-2 V3.2.1, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz; Part 2: Harmonised Standard for access to radio spectrum for non specific radio equipment*, 2018.
- FCC 47 CFR Part 15.247, *Operation within the bands 902–928 MHz, 2400–2483.5 MHz, and 5725–5850 MHz*.
- 中华人民共和国工业和信息化部, *2019 年第 52 号公告：微功率短距离无线电发射设备目录和技术要求*, 2019.
- LoRa Alliance, *RP002-1.0.4 LoRaWAN Regional Parameters* (全球各区域 EU868 / US915 / CN470 / AS923 信道、发射功率与 Dwell Time 规范), 2022.
