---
schema_version: '1.0'
id: roaming-global-iot-sim-esim
title: 全球IoT漫游SIM/eSIM连接管理
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - esim-iot-remote-provisioning
tags:
  - eSIM
  - eUICC
  - 漫游
  - Multi-IMSI
  - SGP.02
  - IoT连接管理
  - 永久漫游
---
# 全球IoT漫游SIM/eSIM连接管理

## 1. 工程痛点：出海设备“一张卡走天下”为何频繁触发永久漫游封停与高额延迟？

当集装箱追踪器、新能源工程机械或共享两轮车从中国工厂出货，分散部署到欧盟、北美、巴西和印度等数十个国家时，蜂窝连接管理面临三个难以用单张普通实体 SIM 卡解决的硬约束：

1. **永久漫游监管禁令（Permanent Roaming Restrictions）**：巴西（Anatel）、印度、土耳其、阿联酋以及北美部分运营商严禁境外 IMSI 在本地网络长期驻留超过 $60 \sim 90$ 天。一旦触发风控，拜访地运营商（VPLMN）会直接阻断 Attach 或在无通知的情况下将设备踢下线，导致海外数万台设备失联。
2. **漫游归属路由（Home-Routed Roaming）带来的物理绕路与功耗暴增**：传统国际漫游默认采用 Home-Routed 模式——哪怕设备在德国柏林、云服务器也在法兰克福，所有 IP 分组仍须经由跨洋 GRX/IPX 骨干网绕回中国归属地核心网（HPLMN PGW/UPF）落地再折返欧洲，单次往返时延（RTT）从 $25\ \text{ms}$ 飙升至 $300\ \text{ms} \sim 450\ \text{ms}$；对于 NB-IoT / LTE-M 电池终端，TCP/TLS 握手与 CoAP 重传等待窗口翻倍，直接拉高射频活跃时长。
3. **单一 SKU 制造与多国换卡物流冲突**：若为每个国家单独采购当地运营商实体 SIM 卡并维护独立 BOM 与产线烧录，库存与售后换卡成本将彻底击穿低毛利 IoT 硬件模型；且工业终端普遍采用焊死在 PCB 上的 MFF2 工业贴片封装（耐 $-40\ ^\circ\text{C} \sim +105\ ^\circ\text{C}$ 震动），根本无法人工插拔换卡。

---

## 2. 核心架构机制：Multi-IMSI、GSMA SGP.02 与新一代 SGP.32

为在“单一贴片硬件 SKU”上同时满足多国合规本地化接入与自动故障切网，行业演化出三条核心技术路线：

```text
[方案 A: Multi-IMSI 漫游卡]
  SIM Java Card Applet 内置 3~8 个预置 IMSI (如欧盟/北美/亚太 Sponsor IMSI)
  ──► 监听终端 MCC 位置更新 ──► 本地自动切换对应 IMSI 触发 REFRESH 重搜网 (无须下载新 Profile，但换不了新运营商根密钥)

[方案 B: GSMA SGP.02 (M2M 推模式 Push Model)]
  运营商 SM-DP ──(生成加密 Profile)──► SM-SR (路由网关) ──(SMS/CAT_TP 强推送)──► eUICC 芯片
  (强绑定特定 SM-SR，更换运营商需昂贵的 SM-SR Swap，对低功耗休眠 NB-IoT 极不友好)

[方案 C: GSMA SGP.32 (2023 新一代 IoT 拉模式 Pull Model)]
  设备端 IPA (IoT Profile Assistant) ──(通过 IP/CoAP 主动向 eIM 请求)──► eIM (IoT 远程管理器)
                                                                              │
  eUICC 芯片 ◄──(经 IPA 通过标准 HTTPS/TLS 从 SM-DP+ 直接拉取加密 Profile)─────+
  (彻底废除 SM-SR 锁定，支持批量 OTA 远程切换为巴西/印度本地 MNO Profile，完美适配 PSM/eDRX 休眠终端！)
```

### 2.1 网络选择状态机（Steering of Roaming, SoR）与本地落地（LBO）

终端开机搜网严格遵循 3GPP TS 23.122 优先级队列：`HPLMN`（归属网） $\to$ `UPLMN`（用户控制优选列表） $\to$ `OPLMN`（运营商控制列表，存储在 SIM 卡 `EF_OPLMNwACT` 文件中，可通过 OTA 更新） $\to$ 信号最强可用网。同时，卡内 `EF_FPLMN`（禁用网络列表，通常仅 $4$ 个槽位）记录曾拒绝过 Attach（如 `Cause #11 PLMN not allowed`）的网络。在漫游架构上，**本地突破（Local Breakout, LBO）**允许数据包在拜访地 PGW/UPF 直接出网，将时延压低至 $30\ \text{ms}$ 以内，但需逐国与当地运营商签署双边结算协议。

---

## 3. 不跳步手算算例：跨洋 Home-Routed 漫游 vs 本地 eSIM Profile 的 NB-IoT 电池能耗账本

假设一批部署在德国慕尼黑的 NB-IoT 智能垃圾桶传感器（电池容量 $E_{\text{bat}} = 2400\ \text{mAh}$ @ $3.6\ \text{V}$），每天上报 $4$ 次满溢状态（每年 $1460$ 次），单次上报采用 DTLS 1.2 + CoAP（完整握手/恢复含 $3$ 轮 RTT 交互）。模组工作在覆盖增强 ECL 0：发射电流 $I_{\text{tx}} = 120\ \text{mA}$，接收/等待响应电流 $I_{\text{rx}} = 45\ \text{mA}$，RRC 空闲态 $I_{\text{idle}} = 3\ \text{mA}$，PSM 深度休眠电流 $I_{\text{psm}} = 3\ \mu\text{A}$。

* **场景 A（中国归属漫游卡，Home-Routed 绕行上海核心网再回欧洲云）**：
  - 单次无线+跨洋回程 $\text{RTT}_A = 420\ \text{ms}$；
  - 每次上报：射频有效发射 $T_{\text{tx}} = 0.6\ \text{s}$，因跨洋高 RTT 导致接收监听与等待窗口拉长至 $T_{\text{rx,A}} = 3 \times 0.42\ \text{s} + 0.8\ \text{s} = 2.06\ \text{s}$；且每次切网/漫游信令偶发重选，令单次 RRC 连接释放前维持 $T_{\text{idle}} = 10\ \text{s}$。
  - 单次上报耗电量：

    $$Q_{\text{tx+rx,A}} = \frac{120\ \text{mA} \times 0.6\ \text{s} + 45\ \text{mA} \times 2.06\ \text{s} + 3\ \text{mA} \times 10\ \text{s}}{3600\ \text{s/h}} = \frac{72 + 92.7 + 30}{3600} = 0.05408\ \text{mAh}$$

  - 叠加一个更容易被忽视的杀手：**跨洋漫游断网重搜（PLMN Scan）**。假设由于漫游协议优先级抖动，终端每周触发 $1$ 次全频段重搜（持续 $45\ \text{s}$，均流 $55\ \text{mA}$），年耗电 $52 \times \frac{55 \times 45}{3600} = 35.75\ \text{mAh/年}$。
  - 合计年耗电量（含全年 $8760\ \text{h}$ PSM 休眠 $8760 \times 0.003 = 26.28\ \text{mAh}$）：

    $$Q_{\text{year,A}} = 1460 \times 0.05408 + 35.75 + 26.28 = 78.96 + 35.75 + 26.28 = \mathbf{140.99\ \text{mAh/年}}$$

* **场景 B（通过 GSMA SGP.32 远程切为德国本地 MNO Profile，本地落地）**：
  - 单次本地 $\text{RTT}_B = 45\ \text{ms}$，接收等待时长压缩至 $T_{\text{rx,B}} = 3 \times 0.045 + 0.5 = 0.635\ \text{s}$；利用 3GPP Rel-14 `RAI`（Release Assistance Indication）指示发完即释放 RRC（$T_{\text{idle}} = 0.5\ \text{s}$），且无跨网漫游重搜。
  - 单次上报耗电量：

    $$Q_{\text{tx+rx,B}} = \frac{120 \times 0.6 + 45 \times 0.635 + 3 \times 0.5}{3600} = \frac{72 + 28.58 + 1.5}{3600} = 0.02836\ \text{mAh}$$

  - 合计年耗电量（含 $26.28\ \text{mAh}$ PSM）：

    $$Q_{\text{year,B}} = 1460 \times 0.02836 + 26.28 = 41.41 + 26.28 = \mathbf{67.69\ \text{mAh/年}}$$

* **寿命量化对比**（按锂亚电池 $85\%$ 可用容量 $2040\ \text{mAh}$ 折算）：
  - 场景 A 漫游卡理论电化学寿命：$2040 / 140.99 \approx \mathbf{14.5\ \text{年}}$（若计入低温与自放电仅约 $7 \sim 8$ 年）；
  - 场景 B 本地 eSIM 仅消耗 **$48\%$** 电量，直接把电池容量需求砍半，或者将上报频次翻倍而不缩短服役寿命！

---

## 4. 四种全球蜂窝连接架构横向对比

| 架构方案 | 合规突破永久漫游 | 换网灵活性与锁定风险 | 终端协议栈/硬件开销 | 典型单卡部署规模与适用场景 |
| --- | --- | --- | --- | --- |
| **单 IMSI 传统漫游 SIM** | 差（极易触发高危国封停） | 高锁定（绑定发卡运营商漫游协议） | 零额外开销（普通 2FF/MFF2） | 短期跨境移动资产（集装箱、随车追踪器） |
| **Multi-IMSI 漫游卡** | 中（仅限卡商预谈妥的少数地区） | 中等（无须换卡但受限于预置 Applet 数量） | 极低（卡内 STK 自动切 IMSI） | 区域固定、流量小的千级至万级出海终端 |
| **GSMA SGP.02 (M2M eSIM)** | 强（可下载当地 MNO Profile） | 差（SM-SR 集成费与迁移费高昂） | 需支持 SMS/BIP 推送通道 | 传统车联网（T-Box）与常供电工业路由器 |
| **GSMA SGP.32 (IoT eSIM)** | **极强（原生多国本地化 Profile）** | **极低锁定**（标准化 eIM + SM-DP+ 解耦） | 模组或 eUICC 内置轻量 IPA（IP/CoAP） | 全球规模化部署、长寿命低功耗 NB-IoT/LTE-M/RedCap |

---

## 5. 真实失效边界与现场排障死穴

1. **`EF_FPLMN` 禁用列表写满引发“假死砖机”**：
   当 Multi-IMSI 或漫游卡在地下车库边缘反复尝试注册被拜访网拒绝时，运营商下发 `Cause #11 / #14` 会将该国唯一支持 NB-IoT 的网络写入 SIM 卡的 `EF_FPLMN` 文件。哪怕设备后来搬到信号满格的地面，模组也会跳过 `EF_FPLMN` 里的网络导致永远注册不上！固件必须在连续搜网失败后主动发送 `AT+CRSM` 指令清空 `EF_FPLMN`（写回 `FF`）并重启射频栈。
2. **eSIM 远程切 Profile 期间的“失联变砖（Fallback Failure）”**：
   执行 SGP.32/SGP.02 远程启用新 Profile 后，如果新运营商的 APN 配置错误或当地基站尚未开通数据业务，终端将彻底失去 IP 连接，云端 eIM 再也下发不了回滚指令！任何商用 eUICC 必须开启 **硬件级自动回滚定时器（Rollback Mechanism）**：新 Profile 激活后若在规定时间内（如 $10 \sim 30$ 分钟）未收到 eIM 确认报文，eUICC 必须自动切回上一个已知可用的 Bootstrap/Fallback Profile。
3. **PSM 休眠模组收不到 SGP.02 短信推送**：
   处于 3GPP PSM 深度休眠态（如每 24 小时仅唤醒 10 秒）的 NB-IoT 终端在休眠期间完全关闭射频，SGP.02 依赖的 SM-SR SMS 推送会因网络侧缓存超时（Validity Period 到期）被直接丢弃，永远完不成切卡。因此低功耗广域网必须采用由设备唤醒后**主动发起拉取**的 SGP.32（IPA Pull）架构。

---

## 参考文献

1. GSMA Official Document SGP.32, *eSIM IoT Technical Specification*, Version 1.2, GSM Association, 2024.
2. GSMA Official Document SGP.02, *Remote Provisioning Architecture for Embedded UICC Technical Specification*, Version 4.2, GSM Association, 2020.
3. 3GPP TS 23.122, *Non-Access-Stratum (NAS) functions related to Mobile Station (MS) in idle mode (PLMN Selection & EF_FPLMN)*, Release 17, 2022.
4. 3GPP TS 24.301, *Non-Access-Stratum (NAS) protocol for Evolved Packet System (EPS) — Stage 3*, Release 17, 2022.
5. BEREC, *Report on Permanent Roaming in M2M/IoT Services*, Body of European Regulators for Electronic Communications, BoR (21) 128, 2021.
