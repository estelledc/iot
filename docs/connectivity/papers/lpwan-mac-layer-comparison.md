---
schema_version: '1.0'
id: lpwan-mac-layer-comparison
title: LPWAN MAC层协议对比：LoRaWAN/Sigfox/NB-IoT
layer: 2
content_type: comparison
difficulty: intermediate
reading_time: 20
prerequisites:
  - lpwan-comparison
  - low-power-wide-area-network-survey
tags:
  - MAC
  - LoRaWAN
  - Sigfox
  - NB-IoT
  - ALOHA
  - 调度
  - Class-A
---
# LPWAN MAC层协议对比：LoRaWAN/Sigfox/NB-IoT

LPWAN 三大主力协议——**LoRaWAN、Sigfox 与 NB-IoT**——在物理层都能做到 $150 \sim 164\text{ dB}$ 的超强链路预算，但在**介质访问控制层（MAC）** 却走向了三条截然相反的哲学路线：
- **Sigfox** 把“免协调、免同步、零信道预约”推到极致（纯盲发 + 3 次随机频时重复），换取极致的芯片廉价与休眠省电，却几乎放弃了双向控制与下行能力；
- **LoRaWAN** 采用“异步纯 ALOHA 上行 + 上行后紧跟极短双接收窗口（`RX1`/`RX2`）”的折中状态机，兼顾免授权自建网低功耗与按需下行控制；
- **NB-IoT** 直接继承 3GPP 蜂窝网的**基站全集中式时频排班调度（NPRACH 竞争接入 $\to$ NPDCCH 动态下发精确时频资源格 $\to$ NPUSCH 无碰撞专用发送 + 物理层 HARQ）**，以更高的同步与控制面信令能耗，换取免授权网络望尘莫及的高密承载容量与双向确定性 QoS。

---

## 1. 三大 LPWAN MAC 帧交互时序与核心机制深度对照

```text
1) Sigfox (纯随机频分盲发 3 次，极简无握手):
   终端 TX: [Frame f1]──[Frame f2]──[Frame f3]──(仅请求下行时等20s开25s RX窗)──► 深度休眠

2) LoRaWAN Class A (异步纯 ALOHA + 双固定定时下行窗口):
   终端:    [UL Data]──(睡1s)──[RX1 极短窗]──(睡1s)──[RX2 极短窗]──► 深度休眠 (无上行则永不收下行!)

3) NB-IoT (严格时钟同步 + 集中式调度 + 闭环 HARQ):
   终端:    [搜NPSS/NSSS同步]─►[NPRACH前导]◄─[RAR分配]─►[NPDCCH授权]─►[NPUSCH专属无碰撞发送]◄─[HARQ ACK]─► T3324 ─► PSM休眠
```

### 1.1 MAC 层全维度硬参数对照矩阵

| MAC 层维度 | LoRaWAN (TS001-1.0.4 Class A) | Sigfox (0G UNB Protocol) | NB-IoT (3GPP TS 36.321 Rel-13/14) |
|---|---|---|---|
| **多址接入体制** | 纯 ALOHA（随机选信道 + 6 档 SF 准正交） | **R-FDMA（随机频时纯 ALOHA + 强制 3 次重复）** | 接入用时隙 ALOHA（NPRACH），**数据传输为基站集中式正交调度（SC-FDMA / OFDMA）** |
| **时钟同步需求** | Class A **免同步**（Class B 需 $128\text{ s}$ 信标同步） | **完全免同步** | **强同步**（每次醒来需锁基站 NPSS/NSSS 帧边界与频偏） |
| **物理/MAC 帧头开销** | 最小 **$13\text{ B}$**（MHDR 1B + DevAddr 4B + FCtrl 1B + FCnt 2B + FPort 1B + MIC 4B） | 固定 **$14\text{ B}$**（前导+帧同步+4B ID+校验） | RRC/PDCP/RLC/MAC 多层头（经 RoHC 压缩后仍显著高于裸 L2 帧） |
| **单帧最大业务载荷** | EU868 下 **$51\text{ B}$**（SF12）至 **$222\text{ B}$**（SF7） | 死限：**上行 $12\text{ B}$ / 下行 $8\text{ B}$** | 支持分段传输，单 TB 高达 **$2536\text{ bits}$（$317\text{ B}$，Cat-NB2）**，总包无硬限 |
| **下行机制与日上限** | 仅在每次上行后开 `RX1`/`RX2`；受网关 $1\%/10\%$ 占空比死限 | 每日最多 **$4$ 次下行（总计仅 $32\text{ B/天}$！）** | **全天候双向对等**：支持随时寻呼（eDRX 周期低至 $20.48\text{ s}$），无占空比死限 |
| **可靠性保障机制** | 可选 Confirmed Uplink（最多重传 8 次）+ 多网关宏分集 | 固定 3 次跳频重复 + 多基站宏分集（无逐包重传） | 物理层重复（最高 $128/2048$ 次）+ **异步自适应 HARQ** + RLC AM 确认重传 |

---

## 2. 不跳步手算算例：单节点日发 24 包 $12\text{ B}$ 传感数据的“MAC 效率与电量对决”

**统一业务基准**：某室外水表每天上报 $24$ 次（每小时 $1$ 次），每次有效应用载荷 **$L_{\text{app}} = 12\text{ Bytes}$**，不要求下行控制（仅偶尔收配置），位于中度城区覆盖（中等路损，LoRa 跑 SF9、NB-IoT 跑 CE Level 0）。对比三者在 MAC 层的**净荷比、单次空口消耗与电量账本**（供电均取 $3.3\text{ V}$）：

1. **LoRaWAN Class A（EU868，SF9 / $125\text{ kHz}$，CR $4/5$，Unconfirmed）**：
   - MAC 封装总长：$13\text{ B 头} + 12\text{ B 载荷} = \mathbf{25\text{ B}}$（净荷效率 $12/25 = \mathbf{48.0\%}$）；
   - 单次发射空口时长（Semtech 公式）：$T_{\text{tx}} = \mathbf{205.8\text{ ms}}$（发射 $+14\text{ dBm}$ 电流 $45\text{ mA} \implies q_{\text{tx}} = 9.26\text{ mAs}$）；
   - 开 `RX1` + `RX2` 极短前导检测超时窗（共约 $35\text{ ms}$，接收电流 $5.5\text{ mA} \implies q_{\text{rx}} = 0.19\text{ mAs}$）；
   - **单次上报总射频电荷**：$9.26 + 0.19 = \mathbf{9.45\text{ mAs}}$！日均 $24$ 次通信耗电仅 $0.063\text{ mAh/day}$。

2. **Sigfox（RC1 欧洲 $868\text{ MHz}$，$100\text{ bps}$ DBPSK，强制发 $3$ 帧）**：
   - 帧总长：$14\text{ B 头} + 12\text{ B 载荷} = 26\text{ B} = 208\text{ bits}$，单帧发射长达 $2.08\text{ s}$，**强制连发 3 帧总空口时长高达 $T_{\text{tx}} = \mathbf{6.24\text{ s}}$**！
   - 发射 $+14\text{ dBm}$ 电流 $45\text{ mA}$，且免开 RX 接收窗：
   - **单次上报总射频电荷**：$45\text{ mA} \times 6.24\text{ s} = \mathbf{280.8\text{ mAs}}$（是 LoRa SF9 的 **$29.7$ 倍**！虽然免去了 RX，但极慢的 $100\text{ bps}$ × 3 次重复把发射电荷拉得极高！仅适合每天发 $1\sim 4$ 包的极稀疏资产）。

3. **NB-IoT（Rel-13/14，CE0 浅覆盖，PSM 模式 + CP-CIoT 小数据控制面直传免建 DRB）**：
   - 醒来后必须先开接收机同步 NPSS/NSSS + 读 SIB（耗时约 $150\text{ ms}$，RX 电流 $50\text{ mA} \implies 7.5\text{ mAs}$）；
   - NPRACH 接入 + `Msg2/3/4` 捎带 $12\text{ B}$ 数据（含 CoAP/UDP/IP 头约 $50\text{ B}$）与 HARQ 确认：累计 TX（$+23\text{ dBm}$，$200\text{ mA}$）约 $80\text{ ms} \implies 16.0\text{ mAs}$，累计 RX（监听 NPDCCH 调度与 `T3324` 活跃释放定时器，设为最小 $2\text{ s}$ 缩减或开启 RAI 释放辅助指示立即回睡约 $400\text{ ms}$）$\implies 20.0\text{ mAs}$；
   - **单次上报总射频电荷（开启 RAI 快速释放优化后）**：$7.5 + 16.0 + 20.0 = \mathbf{43.5\text{ mAs}}$（若未开 RAI 而傻等默认 `T3324 = 10 s` 监听寻呼，单次耗电会暴涨至 **$>180\text{ mAs}$**！）。

**定量反转结论**：在中等覆盖、每小时 1 包的小数据业务下，LoRaWAN Class A 靠无同步短帧在单包能耗上碾压 Sigfox 与 NB-IoT；但一旦把小区设备密度推高到**每平方公里 $20,000$ 台并发**，纯 ALOHA 的 LoRaWAN/Sigfox 碰撞率骤升，唯有集中式无碰撞排班的 **NB-IoT MAC** 还能稳住 $99\%$ 以上的高可靠投递率与大体积双向 OTA！

---

## 3. 真实失效边界与 MAC 层选型死角

1. **LoRaWAN 网关下行占空比锁死引发的“Confirmed Uplink 雪崩”**：
   LoRaWAN 终端侧觉得发 Confirmed 确认帧很安全，但 EU868 网关在 `RX1` 默认频段也受 $1\%$ 占空比死限（每小时全网所有设备总共只能抢到 $36\text{ s}$ 下行 ACK 时间，约 $200\sim 400$ 个 ACK！）。一旦一个网关下挂了 $500$ 台开启 Confirmed 模式的水表，网关下行队列瞬间溢出拒回 ACK，导致终端触发最多 $8$ 次重传并降阶到 SF12，全网彻底瘫痪。
2. **NB-IoT 漏配 RAI（Release Assistance Indicator）导致的电池腰斩**：
   NB-IoT MAC 严格遵循 RRC 连接态状态机：发完那 $12\text{ B}$ 数据后，如果终端固件忘了在 MAC/NAS 层置位 Rel-14 的 **`RAI = 01`（告知基站“后面没数据了，立刻把我释放回 PSM 休眠！”）**，基站会按默认 RRC 不活动定时器（常设为 $10\sim 20\text{ s}$）一直让模组开着接收机空等，把原本 $43\text{ mAs}$ 的一包数据硬生生烧掉 $500\text{ mAs}$！
3. **Sigfox 8 字节下行天花板彻底封死安全密钥轮换与 OTA**：
   $8\text{ Bytes}$ 下行连一个 128-bit（$16\text{ B}$）的 AES 会话密钥都装不下，更谈不上远程修复固件漏洞，因此在需要满足欧盟 CE RED 网络安全（EN 18031）强制 OTA 能力的现代物联网项目中，Sigfox 架构面临严峻合规退场压力。

## 参考文献

[1] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Oct. 2020.
[2] 3GPP, *Evolved Universal Terrestrial Radio Access (E-UTRA); Medium Access Control (MAC) protocol specification*, Technical Specification TS 36.321, V17.2.0, 2022.
[3] Sigfox, *Sigfox Connected Objects: Radio Specifications*, Rev. 1.5, 2020.
[4] K. Mekki, E. Bajic, F. Chaxel, and F. Meyer, "A comparative study of LPWAN technologies for large-scale IoT deployment," *ICT Express*, vol. 5, no. 1, pp. 1–7, Mar. 2019.
[5] A. Augustin, J. Yi, T. Clausen, and W. M. Townsley, "A study of LoRa: Long range & low power networks for the Internet of Things," *Sensors*, vol. 16, no. 9, Art. no. 1466, Sept. 2016.
[6] R. Sinha, Y. Wei, and S.-H. Hwang, "A survey on LPWA technology: LoRa and NB-IoT," *ICT Express*, vol. 3, no. 1, pp. 14–21, Mar. 2017.
