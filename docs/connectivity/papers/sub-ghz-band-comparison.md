---
schema_version: '1.0'
id: sub-ghz-band-comparison
title: Sub-GHz 频段技术对比：穿墙利器的选择之道
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 14
prerequisites:
  - lpwan-comparison
tags:
  - Sub-GHz
  - LoRa
  - Sigfox
  - Wi-SUN
  - 链路预算
  - ISM
  - 传播
---
# Sub-GHz 频段技术对比：穿墙利器的选择之道

## 1. 工程痛点：Sub-GHz 没有“全球统一频段”，选错频点直接面临合规卡死或天线效率坍塌

相比 $2.4\ \text{GHz}$ 在全球几乎一致开放，**$1\ \text{GHz}$ 以下免授权频段（Sub-GHz ISM / SRD）在物理传播、天线尺寸与各国无线电法规上呈现严重碎片化**：

1. **法规碎片化迫使多 SKU 硬件维护**：欧洲主力是 $868\ \text{MHz}$（严控 $1\%$ 占空比、$14\ \text{dBm}$ 上限），北美主力是 $902\text{–}928\ \text{MHz}$（无固定占空比但强制跳频或宽带扩频、允许高达 $30\ \text{dBm}$ 发射），中国主力是 $470\text{–}510\ \text{MHz}$（工信部微功率标准规定单频点发射时间与功率限值），而 $433\ \text{MHz}$ 虽在欧亚广泛开放，却在北美被限制为极低场强的间歇遥控频段。
2. **“频率越低一定传得越远”的物理陷阱**：单看弗里斯自由空间路径损耗公式，频率从 $868\ \text{MHz}$ 降到 $433\ \text{MHz}$ 理论路损立省 $6.02\ \text{dB}$；但波长同步拉长了一倍（从 $34.6\ \text{cm}$ 涨到 $69.3\ \text{cm}$）。当终端外壳被工业设计死锁在 $35\ \text{mm} \times 35\ \text{mm}$ 钥匙扣或水表盒内时，$433\ \text{MHz}$ 严重电小天线的辐射效率会暴跌 $8\ \text{dB} \sim 12\ \text{dB}$，**反而打不过同尺寸下的 $868/915\ \text{MHz}$**！

---

## 2. 全球四大主流 Sub-GHz 免授权频段硬规格横评

| 频段 | 主力合规区域与核心法规 | 波长 $\lambda$ / $\lambda/4$ 单极子长度 | 典型最大发射功率 (ERP/EIRP) | 核心接入约束（占空比 / LBT / 跳频） | 典型生态与场景 |
| --- | --- | --- | --- | --- | --- |
| **$433\ \text{MHz}$** ($433.05\text{–}434.79$) | 欧洲 (ETSI EN 300 220)、中国 ($433\ \text{MHz}$ 限窄带微功率) | $69.2\ \text{cm}$ / **$17.3\ \text{cm}$** | 欧 $10\ \text{dBm}$ ERP；中 $10\ \text{dBm}$ | 欧 $10\%$ 或 $1\%$ 占空比；总带宽仅 $1.74\ \text{MHz}$ 极拥挤 | 车库遥控器、胎压 TPMS、老旧气象站（大尺寸外置天线优先） |
| **$470\text{–}510\ \text{MHz}$** | 中国专属 (工信部无〔2019〕256号 F/G 类) | $61.2\ \text{cm}$ / **$15.3\ \text{cm}$** | 民用计量表具最高 **$17\ \text{dBm}$**（$50\ \text{mW}$ ERP） | 单次发射时长限制、指定民用抄表子频段 | 中国智能水表/燃气表 LoRaWAN (CN470)、私有抄表网 |
| **$868\ \text{MHz}$** ($863\text{–}870$) | 欧洲、中东、非洲、印度 (ETSI EN 300 220) | $34.6\ \text{cm}$ / **$8.6\ \text{cm}$** | 常规 $14\ \text{dBm}$ ERP（$869.4\text{–}869.65$ 子带可达 $27\ \text{dBm}$） | 严格 **$0.1\% / 1\% / 10\%$ 占空比**或 LBT+AFA 礼貌接入 | 欧洲 LoRaWAN (EU868)、Sigfox RC1、Wireless M-Bus、Z-Wave EU |
| **$915\ \text{MHz}$** ($902\text{–}928$) | 北美、澳新、拉美 (FCC Part 15.247) | $32.8\ \text{cm}$ / **$8.2\ \text{cm}$** | 扩频/跳频最高 **$30\ \text{dBm}$** 传导 + $6\ \text{dBi}$ = **$36\ \text{dBm}$ EIRP** | **无占空比上限**！但强制 $500\ \text{kHz}$ 以上 DTS 扩频或 $\ge 50$ 信道 FHSS（驻留 $\le 0.4\ \text{s}$） | 北美 LoRaWAN (US915)、Wi-SUN FAN、Z-Wave LR、Sidewalk |

---

## 3. 不跳步手算算例：同尺寸小外壳（$40\ \text{mm}$ PCB）下 $433\ \text{MHz}$ vs $868\ \text{MHz}$ vs $2.4\ \text{GHz}$ 真实链路预算谁胜出？

* **物理与外壳约束**：设计一款紧凑型楼宇烟感报警器（外壳直径仅 $45\ \text{mm}$，只能采用板载 PCB 倒 F / 螺旋天线，无外置拉杆），通信距离 $d = 200\ \text{m}$，穿透 $2$ 堵 $20\ \text{cm}$ 砖混隔墙，发射功率统一按欧洲免授权常规上限 $P_{\text{tx}} = 10\ \text{dBm}$（$433$）与 $14\ \text{dBm}$（$868$ / $2450$），网关端统一使用标准尺寸外置全向天线（$G_{\text{rx}} = 3\ \text{dBi}$），接收灵敏度同为 $-110\ \text{dBm}$（$50\ \text{kbps}$ GFSK）。
* **核心物理模型**：
  1. 自由空间路损：$\text{FSPL}(f, d) = 32.45 + 20\log_{10}(f_{\text{MHz}}) + 20\log_{10}(d_{\text{km}})$；
  2. 两堵砖混隔墙穿透损耗（参考 ITU-R P.2040 实测近似）：$433\ \text{MHz}$ 约 $8\ \text{dB}$，$868\ \text{MHz}$ 约 $11\ \text{dB}$，$2450\ \text{MHz}$ 约 $18\ \text{dB}$；
  3. **电小 PCB 天线真实辐射效率（含地平面缩水惩罚）**：
     - $2450\ \text{MHz}$（$\lambda/4 = 30.6\ \text{mm} < 45\ \text{mm}$）：地平面尺寸充足，PCB 天线辐射效率达 $65\%$，等效增益 $G_{\text{tx, 2.4G}} \approx \mathbf{0\ \text{dBi}}$；
     - $868\ \text{MHz}$（$\lambda/4 = 86.4\ \text{mm}$，地平面约 $\lambda/8$）：适当加集总电感匹配，效率约 $35\%$，等效增益 $G_{\text{tx, 868}} \approx \mathbf{-3.0\ \text{dBi}}$；
     - $433\ \text{MHz}$（$\lambda/4 = 173\ \text{mm}$，地平面不足 $\lambda/15$！）：受 Chu-Harrington 物理极限与导体损耗拖累，辐射电阻跌破 $1\ \Omega$，实测效率仅 $6\% \sim 10\%$，等效增益暴跌至 $G_{\text{tx, 433}} \approx \mathbf{-10.5\ \text{dBi}}$！

逐项代入计算接收功率 $P_{\text{rx}} = P_{\text{tx}} + G_{\text{tx}} + G_{\text{rx}} - \text{FSPL}(0.2\ \text{km}) - L_{\text{wall}}$：

1. **$2450\ \text{MHz}$ 链路**：
   - $\text{FSPL} = 32.45 + 20\log_{10}(2450) + 20\log_{10}(0.2) = 32.45 + 67.78 - 13.98 = 86.25\ \text{dB}$；
   - $P_{\text{rx, 2.4G}} = 14 + 0 + 3 - 86.25 - 18.0 = \mathbf{-87.25\ \text{dBm}}$（链路裕度 **$22.75\ \text{dB}$**）。
2. **$433\ \text{MHz}$ 链路**：
   - $\text{FSPL} = 32.45 + 20\log_{10}(433) - 13.98 = 32.45 + 52.73 - 13.98 = 71.20\ \text{dB}$（比 $2.4\ \text{GHz}$ 省了 $15.05\ \text{dB}$！）；
   - 然而扣去法规低 $4\ \text{dB}$ 发射功率与 $-10.5\ \text{dBi}$ 极差电小天线增益后：
     $P_{\text{rx, 433}} = 10 + (-10.5) + 3 - 71.20 - 8.0 = \mathbf{-76.70\ \text{dBm}}$（链路裕度 **$33.30\ \text{dB}$**）。
3. **$868\ \text{MHz}$ 链路**：
   - $\text{FSPL} = 32.45 + 20\log_{10}(868) - 13.98 = 32.45 + 58.77 - 13.98 = 77.24\ \text{dB}$；
   - $P_{\text{rx, 868}} = 14 + (-3.0) + 3 - 77.24 - 11.0 = \mathbf{-74.24\ \text{dBm}}$（链路裕度 **$35.76\ \text{dB}$**——**综合夺冠！**）。

**工程结论**：在小体积无外置拉杆的嵌入式终端中，**$868/915\ \text{MHz}$ 是穿墙损耗、天线辐射效率与可用带宽的最佳工程甜蜜点**；只有当你有空间装一根 $15\text{–}17\ \text{cm}$ 长的外置弹簧/胶棒天线时，$433/470\ \text{MHz}$ 的低频传播红利才能真正完全兑现！

---

## 4. Sub-GHz 主流协议栈生态选型指南

* **广域超远距极低速率（$< 10\ \text{kbps}$，几公里星型）**：选 **LoRaWAN**（可自建网关，EU868/US915/CN470 成熟）或 **Sigfox**（免自建网关，纯极小字节上报）。
* **城市公用事业大网多跳 Mesh（几十至几百 $\text{kbps}$，原生 IPv6）**：选 **Wi-SUN FAN**（基于 IEEE 802.15.4g/e + 6LoWPAN + RPL，日本与北美智能电表、路灯事实标准）。
* **欧洲强制合规水/热/气表直读**：选 **Wireless M-Bus（EN 13757-4）**（$868/169\ \text{MHz}$）。
* **智能家居门锁/安防超远距星型**：选 **Z-Wave Long Range**（$915/868\ \text{MHz}$，单星型支持 4000 节点，覆盖超 $1.5\ \text{km}$）。

---

## 5. 真实失效边界与出海硬件设计原则

1. **全球出货的单板多频射频前端陷阱**：
   $470\ \text{MHz}$ 与 $915\ \text{MHz}$ 相差整整一倍频程，同一个 LC 匹配与谐波抑制低通滤波器（LPF）绝对不能同时兼顾两个频段！若给 $470\ \text{MHz}$ 板子硬刷 $915\ \text{MHz}$ 固件，$470\ \text{MHz}$ 的低通滤波器会直接把 $915\ \text{MHz}$ 主信号衰减掉 $30\ \text{dB}$。出海产品应选用双射频口芯片（如 Semtech SX1262/LR1121 或 TI CC1352P），为低频（$433/470$）与高频（$868/915$）分别铺设独立匹配滤波路径并通过贴片 0 $\Omega$ 电阻或射频开关切换。
2. **窄带拥挤频段的同频阻塞**：
   $433\ \text{MHz}$ 仅宽 $1.74\ \text{MHz}$，小区门口无数劣质 OOK 汽车钥匙与遥控卷闸门常年在 $433.92\ \text{MHz}$ 乱发宽带杂散。设计 $433\ \text{MHz}$ 工业节点时必须刻意避开 $433.92\ \text{MHz} \pm 150\ \text{kHz}$ 垃圾重灾区，并启用硬件白化与强 CRC-16 过滤。

---

## 参考文献

1. ETSI EN 300 220-1 & EN 300 220-2, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz*, V3.2.1, 2018.
2. Federal Communications Commission (FCC), *Title 47 CFR Part 15.247 & Part 15.249*, Electronic Code of Federal Regulations, 2023.
3. 中华人民共和国工业和信息化部, 《微功率短距离无线电发射设备目录和技术要求》（工信部无〔2019〕256号）, 2019.
4. ITU-R Recommendation P.2040-2, *Effects of Building Materials and Structures on Radiowave Propagation above about 100 MHz*, Sept. 2021.
5. Texas Instruments, *Sub-1 GHz RF Design Guide & Antenna Selection Quick Guide (SWRA640)*, Dallas, TX, 2020.
