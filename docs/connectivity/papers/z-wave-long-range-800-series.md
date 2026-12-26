---
schema_version: '1.0'
id: z-wave-long-range-800-series
title: Z-Wave Long Range 800系列芯片新特性
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - z-wave-protocol-smart-home
tags:
  - Z-Wave
  - Long Range
  - ZWLR
  - 800系列
  - DSSS
  - Silicon Labs
  - TrustZone
---
# Z-Wave Long Range 800系列芯片新特性

## 1. 工程痛点：经典 Z-Wave Mesh 在大型园区、多户公寓与门禁外院的三大上限

经典 Z-Wave（基于 ITU-T G.9959 Sub-GHz 协议）在家庭智能家居中以极低干扰和强穿墙闻名，但当物业、酒店与智慧公寓试图将其推广到整栋百户住宅楼、大型庭院大门锁或地下车库水浸监测时，经典 Z-Wave Mesh 撞上了三面硬墙：

1. **单网最多 232 节点的地址天花板**：经典 Z-Wave 采用 8-bit Node ID（扣除广播/保留地址仅剩 $232$ 个节点），一整栋拥有 500 个智能门锁与温控器的长租公寓不得不切分成多套互不连通的孤岛子网与多台网关。
2. **4 跳 Mesh 中继的延迟抖动与路由表维护开销**：庭院门口离室内网关 $150\ \text{m}$，经典 Z-Wave 必须靠沿途常供电插座做 3–4 跳接力，单跳中继路由重建延迟可达数秒，且中间只要有一个装修工人拔掉走廊插座，整条外院链路瞬间断裂。
3. **固定高发射功率烧干门锁纽扣电池**：早期 500/700 系列芯片缺乏精细闭环动态发射功率控制，近在网关 $3\ \text{m}$ 旁的门磁依然按高功率满发，浪费大量电量。

**Z-Wave Long Range（ZWLR）协议规范**与 **Silicon Labs 800 系列芯片平台（EFR32ZG23 SoC / ZGM230S 模组）**通过彻底引入**“纯星型直连（4000 节点） + $100\ \text{kbps}$ DSSS 扩频物理层 + 高达 $+30\ \text{dBm}$ 动态功率控制 + ARM Cortex-M33 Secure Vault 硬件安全”**，直接把 Z-Wave 从室内客厅拉到了 $1.6\ \text{km}$（1 英里）以上的园区级覆盖！

---

## 2. ZWLR 物理层/网络层架构革新与 800 系列硬件核心升级

### 2.1 从 232 节点 Mesh 到 4000 节点纯星型（Star）的根本转变

```text
[经典 Z-Wave Mesh (8-bit Node ID, <= 232 节点)]
  网关 ──► 插座中继 1 ──► 插座中继 2 ──► 庭院门锁 (最多 4 跳, 9.6/40/100 kbps FSK/GFSK, 需维护全网路由表)

[Z-Wave Long Range (ZWLR, 12-bit Node ID, <= 4000 节点, 纯单跳星型直连!)]
  网关 (912 / 920 MHz US, 或 864 / 866 MHz EU) ◄════════ 单跳直连 (> 1.6 km 视距) ════════► 任意 4000 台终端
  - 彻底砍掉 Mesh 中继转发逻辑! 延迟确定、零路由表膨胀、电池节点无需依赖任何中间插电插座!
  - 仍与经典 Z-Wave Mesh 在同一台 800 系列网关上原生双模共存（老节点继续走 Mesh，远距新节点走 ZWLR）!
```

### 2.2 物理层 DSSS O-QPSK 扩频与动态闭环功控（Dynamic Power Control）

* **抗噪扩频物理层**：ZWLR 抛弃了经典 Z-Wave $100\ \text{kbps}$ 无扩频 GFSK，改用 **$100\ \text{kbps}$ DSSS O-QPSK 扩频调制**（在北美 US_LR 占用 $912\ \text{MHz}$ 与 $920\ \text{MHz}$ 两条专用信道，符合 FCC Part 15.247 宽带数字调制 DTS 规则——$6\ \text{dB}$ 带宽 $\ge 500\ \text{kHz}$！欧洲 EU_LR 采用 $864\ \text{MHz}$ 与 $866\ \text{MHz}$ 信道）。凭借扩频处理增益，在保持 $100\ \text{kbps}$ 实用高速（门锁开锁响应 $< 100\ \text{ms}$）的同时，接收灵敏度大幅下探至 **$-110\ \text{dBm}$**（较经典 $100\ \text{kbps}$ GFSK 的 $-97\ \text{dBm}$ 整整提升了 **$13\ \text{dB}$**！）。
* **动态发射功率控制（Dynamic Tx Power Control）**：每次交互时，网关将测得的瞬时 RSSI 与背景噪底反馈给终端，终端以 $1\ \text{dB}$ 步进自动在 **$-6\ \text{dBm}$ 至 $+14\ \text{dBm}$（800 系列片上集成 PA，美标外挂 FEM 最高合法支持 $+30\ \text{dBm}$！）** 之间闭环调节发射功率——离网关近的门磁自动降到 $0\ \text{dBm}$ 极省电发包，几百米外停车场水浸传感器自动拉满功率穿透障碍！

### 2.3 Silicon Labs 800 系列（EFR32ZG23）相对 700 系列（EFR32ZG14）关键硬件跨越

| 硬件/协议指标 | Z-Wave 700 系列 (EFR32ZG14) | Z-Wave 800 系列 (EFR32ZG23 / ZGM230S) | 工程实质提升 |
| --- | --- | --- | --- |
| **主核与存储** | ARM Cortex-M4 ($39\ \text{MHz}$), $512\ \text{KB}$ Flash / $64\ \text{KB}$ RAM | **ARM Cortex-M33 ($78\ \text{MHz}$)**, $512\ \text{KB}$ Flash / $64\ \text{KB}$ RAM | 算力翻倍，支持 TrustZone 硬件隔离 |
| **片上集成最高发射功率** | $+14\ \text{dBm}$ | 最高 **$+20\ \text{dBm}$**（部分版本 $+14\ \text{dBm}$ / $+20\ \text{dBm}$ 集成 PA） | 免外挂昂贵 FEM 功放即可拉远 ZWLR 覆盖 |
| **ZWLR $100\ \text{kbps}$ 接收灵敏度** | 约 $-106\ \text{dBm}$ | **$-110\ \text{dBm}$**（$9.6\ \text{kbps}$ R1 可达 $-114\ \text{dBm}$） | 灵敏度再增 $4\ \text{dB}$ |
| **射频接收电流 / 发射电流 ($+14\ \text{dBm}$)** | RX $\approx 5.4\ \text{mA}$ / TX $\approx 33\ \text{mA}$ | **RX $\approx 4.0\ \text{mA}$** / **TX $\approx 25\ \text{mA}$**（EM2 休眠仅 $1.2\ \mu\text{A}$） | 射频动态功耗直降 **$25\% \sim 30\%$** |
| **安全认证等级** | S2 (Curve25519 + AES-128) 软件/基础硬件加速 | **PSA Certified Level 3 (Secure Vault High)**：PUF 物理不可克隆密钥、防侧信道 DPA 攻击、安全启动 | 防物理拆机读 Flash 提取全楼门锁根密钥 |

---

## 3. 不跳步手算算例：ZWLR 800 系列“一英里（$1.6\ \text{km}$）视距覆盖”与闭环功控纽扣电池 10 年续航核算

### 算例 A：验证北美 $912\ \text{MHz}$ ZWLR 单跳 $1.6\ \text{km}$ 视距与穿楼链路预算

* **给定 EFR32ZG23 实测硬件参数**：中心频率 $f = 912\ \text{MHz}$（$\lambda = 0.3289\ \text{m}$）；终端与网关均采用 800 系列片上集成 PA 发射 **$P_{\text{tx}} = +20\ \text{dBm}$**（若仅用常规 $+14\ \text{dBm}$ 档位结果减 $6\ \text{dB}$），收发天线增益均为 $G_{\text{tx}} = G_{\text{rx}} = 2.0\ \text{dBi}$，ZWLR $100\ \text{kbps}$ DSSS 接收灵敏度 $P_{\text{sens}} = \mathbf{-110.0\ \text{dBm}}$。

1. **计算系统最大允许路径损耗（MAPL）**：

    $$\text{MAPL} = P_{\text{tx}} + G_{\text{tx}} + G_{\text{rx}} - P_{\text{sens}} = 20 + 2 + 2 - (-110.0) = \mathbf{134.0\ \text{dB}}$$

2. **核验 $d = 1.6\ \text{km}$（$1\ \text{mile}$）视距链路裕度**：
    - 自由空间损耗：

        $$\text{FSPL}(1.6\ \text{km}) = 32.45 + 20\log_{10}(912) + 20\log_{10}(1.6) = 32.45 + 59.20 + 4.08 = \mathbf{95.73\ \text{dB}}$$

    - 计入近地非理想反射与树木轻微遮挡附加损耗 $22.0\ \text{dB}$（实际总路损 $117.73\ \text{dB}$），剩余链路裕度仍高达：

        $$M_{\text{link}} = 134.0 - 117.73 = \mathbf{+16.27\ \text{dB}}$$

    - 即使终端降至常规 $+14\ \text{dBm}$ 档位，在 $1.6\ \text{km}$ 视距处仍有 $+10.27\ \text{dB}$ 余量！若换成大型公寓室内穿楼场景（$d = 60\ \text{m}$，自由空间 $67.2\ \text{dB}$），剩余高达 **$66.8\ \text{dB}$** 可用于穿透 **$5 \sim 6$ 层钢筋混凝土楼板**，一楼大厅一台网关直连六楼门锁，彻底告别逐层布设中继插座！

### 算例 B：CR2032 纽扣电池（$220\ \text{mAh}$）在 800 系列闭环动态功控下的 10 年寿命验证

假设一颗卧室门磁传感器（离客厅网关 $10\ \text{m}$），采用 CR2032 电池（可用容量 $200\ \text{mAh}$），每天触发开关门上报 $20$ 次，每次发 $30\ \text{Bytes}$ 帧（$100\ \text{kbps}$ 空中仅 $2.4\ \text{ms}$，含 MCU 唤醒/加密/收 ACK 共活跃 $8\ \text{ms}$）：
* **未开功控（固定 $+14\ \text{dBm}$ 满发，$I_{\text{tx}} = 25\ \text{mA}$）**：单次事件耗电约 $25\ \text{mA} \times 3\ \text{ms} + 4\ \text{mA} \times 5\ \text{ms} = 95\ \mu\text{A}\cdot\text{s}$，每日 $20$ 次耗电 $1900\ \mu\text{A}\cdot\text{s} \implies$ 均流 $0.022\ \mu\text{A}$？不，按一天 $86{,}400\ \text{s}$ 算：$\frac{1900\ \mu\text{A}\cdot\text{s}}{86400\ \text{s}} = 0.022\ \mu\text{A}$（若每 10 分钟心跳 + 唤醒重传总计日活跃 $1.5\ \text{s}$ 发射，则发射均流为 $25\ \text{mA} \times \frac{1.5}{86400} = 0.43\ \mu\text{A}$）；
* **核心主导项是 EM2 深度休眠底电流**：800 系列 EM2 底电流仅 **$1.2\ \mu\text{A}$**（配合 FLiRS 听音门锁唤醒周期 $1\ \text{s}$ 约 $2.5\ \mu\text{A}$），加上闭环功控把近距发射降至 $0\ \text{dBm}$（$I_{\text{tx}}$ 从 $25\ \text{mA}$ 骤降至 **$6\ \text{mA}$**，最关键的是**极大降低了 CR2032 高内阻纽扣电池的峰值拉垮压降**——CR2032 内阻在低温下高达 $30\text{–}50\ \Omega$，$25\ \text{mA}$ 脉冲会导致电池电压瞬跌 $1.0\ \text{V}$ 直接触发欠压复位，而 $6\ \text{mA}$ 脉冲压降仅 $0.2\ \text{V}$，使电池真实可放出的有效容量提高 $40\%$ 以上！），整机总均流约 **$1.8\ \mu\text{A}$**，理论续航 $\frac{200{,}000\ \mu\text{Ah}}{1.8\ \mu\text{A} \times 8760\ \text{h/年}} \approx \mathbf{12.7\ \text{年}}$（受电池 $10$ 年化学自放电封顶）。

---

## 4. 真实失效边界与生态选型权衡

1. **ZWLR 与 Matter 生态的割裂与桥接代价**：
    Matter 原生直跑在 IPv6（Thread + Wi-Fi）之上，而 Z-Wave / ZWLR 是非 IP 专属协议栈，且芯片供应高度集中于 **Silicon Labs 独家（虽已开放 Z-Wave Source 规范但第三方商用量产芯片极少）**。要让 ZWLR 门锁接入 Apple Home / Google Home，必须经过带 **Matter Bridge（桥接器）** 功能的家庭中枢网关转换。
2. **欧标（EU_LR）$868\ \text{MHz}$ 仍受 ETSI 占空比与 $+14\ \text{dBm}$ 法规约束**：
    宣传中常提的“$+30\ \text{dBm}$ 发射功率与超远距星型”仅适用于遵循 FCC Part 15.247 的北美 US_LR 频段；在欧洲 EU_LR 频段，受 ETSI EN 300 220 法规限制，发射功率被压低至 $+14\ \text{dBm}$ 且受占空比/LBT 管制，单跳最大覆盖距离比北美版本明显缩水，跨国部署必须按目标国别实测链路预算。

---

## 参考文献

1. Z-Wave Alliance, *Z-Wave Long Range (ZWLR) Technical Specification & PHY/MAC Overview*, Beaverton, OR, 2020–2024.
2. Silicon Labs, *EFR32ZG23 Z-Wave 800 SoC Data Sheet & ZGM230S SiP Module Reference Manual*, Rev. 1.3, Austin, TX, 2023.
3. ITU-T Recommendation G.9959, *Short Range Narrow-Band Digital Radiocommunication Transceivers — PHY, MAC, SAR and LLC Layer Specifications*, International Telecommunication Union, Jan. 2015.
4. Federal Communications Commission (FCC), *Title 47 CFR Part 15.247 — Digital Transmission Systems (DTS) Operation in 902–928 MHz*, 2023.
