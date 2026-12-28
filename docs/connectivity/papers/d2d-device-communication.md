---
schema_version: '1.0'
id: d2d-device-communication
title: D2D 设备直连通信
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
- cellular-iot-evolution-2g-5g
tags:
- 5G物联网
- 频谱与共存
- V2X车联网
---
# D2D 设备直连通信

## 1. 工程痛点：相距 5 米的两辆车为什么要绕道 2 公里外的基站和核心网传急刹警报？

在传统蜂窝网络（4G LTE / 5G NR）中，即使两台物联网设备或两辆紧挨着行驶的汽车物理距离只有 5 米，数据也必须沿 **`UE 1 → 上行空口 Uu → 基站 gNB → 核心网 UPF → 基站 gNB → 下行空口 Uu → UE 2`** 走一个大回环：
1. **双倍空口频谱消耗**：同一份消息白白占用了 1 次上行和 1 次下行授权频谱；
2. **绕行时延高且有盲区死穴**：走核心网端到端延迟常达 $20 \sim 60\text{ ms}$；更致命的是，一旦车辆驶入没有蜂窝基站信号的地下隧道、偏远高速或地震断电灾区，所有依赖基站中转的安全预警立刻彻底失灵！

为此，3GPP 从 Rel-12 ProSe（近距离服务）起步，经 Rel-14 LTE-V2X 到 **Rel-16/17 5G NR Sidelink（TS 38.211 / TS 38.300）**，正式定义了授权频段与 ITS 专用频段上的 **PC5 侧行链路（Sidelink）设备直连（D2D）**接口，使邻近设备不经基站中转即可在毫秒内直接单播、组播或广播交互。

---

## 2. PC5 侧行链路双模式资源调度架构（Mode 1 vs Mode 2）

```text
[有基站覆盖区: Mode 1 基站集中调度]                  [无基站覆盖区 / 独立 ITS 频段: Mode 2 自主感知]
              ┌──────────────┐
              │ 5G 基站 gNB  │ (经 Uu 下发 DCI Format 3_0
              └──────┬───────┘  精确指派无碰撞时频资源块)
                     ▼
   [UE 1 / 车辆 A] ══════════ PC5 Sidelink 直连空口 ══════════► [UE 2 / 车辆 B]
     • 信道: PSCCH (控制信道, 载 SCI 指示时频位置) + PSSCH (数据信道) + PSFCH (Rel-16 新增 HARQ 反馈!)
     • Mode 2 下: UE 自主监听过去 100~1100 ms 窗口，剔除被邻车预约占用的高 RSRP 资源，做半持续调度 (SPS)
```

| 对比维度 | NR Sidelink Mode 1（基站集中调度） | NR Sidelink Mode 2（终端自主感知 SPS） |
|----------|------------------------------------|----------------------------------------|
| **依赖蜂窝覆盖** | 必须处于 gNB 覆盖内（RRC_CONNECTED） | **完全脱离基站覆盖亦可独立工作（隧道/地下/灾区）** |
| **资源分配机制** | gNB 通过动态授权（DG）或配置授权（CG）全局排班 | 终端基于 **Sensing-Based SPS（感知半持续调度）** 自主挑干净时频块 |
| **密集碰撞概率** | **极低（基站全局无碰撞正交排布）** | 高密度路口（$>150$ 辆车）下存在隐藏终端碰撞与半双工漏收 |
| **端到端空口延迟** | 需先向 gNB 发调度请求（SR）再获授权（约 $4\sim 10\text{ ms}$） | 预约周期内直接发射，单跳直连低至 **$1 \sim 3\text{ ms}$** |

---

## 3. 定量手算算例：PC5 蜂窝复用（Underlay）干扰约束与 Uu 绕行频谱/时延账本

### 算例 A：频谱复用（In-band Underlay）下的 D2D 最大允许发射功率推导

当 D2D 对（$D_{\text{tx}} \to D_{\text{rx}}$，相距 $15\text{ m}$）复用小区内普通蜂窝用户（CUE）正在使用的上行频段时，必须保证 D2D 发射信号到达基站 gNB 的干扰功率不超过基站干扰红线 $I_{\text{th}} = -105\text{ dBm}$（以保住 CUE 正常上行解调）：
- 设 D2D 发射终端距基站 $d_{\text{D2B}} = 300\text{ m}$，在 $2.6\text{ GHz}$ 城市场景下的路径损耗实测为 $\text{PL}_{\text{D2B}} = 122\text{ dB}$（收发天线增益合计 $G = +5\text{ dBi}$）；
- 反推 D2D 终端在不干扰基站前提下的**最大合法发射功率 $P_{D, \max}$**：

    $$P_{D, \max} + G - \text{PL}_{\text{D2B}} \le I_{\text{th}} \implies P_{D, \max} \le -105 - 5 + 122 = \mathbf{+12\text{ dBm}}\ (15.8\text{ mW})$$

- 检查 $+12\text{ dBm}$ 是否够 $15\text{ m}$ 外直连伙伴 $D_{\text{rx}}$ 高速接收（$15\text{ m}$ 视距损耗 $\text{PL}_{\text{D2D}} \approx 64\text{ dB}$）：

    $$P_{r, \text{D2D}} = +12 - 64 = \mathbf{-52\text{ dBm}}$$

    相比接收噪底 $-100\text{ dBm}$ 仍拥有高达 **$+48\text{ dB}$ 的超高信噪比**！也就是说：**只要蜂窝用户与 D2D 对空间距离足够远，D2D 仅用极低功率就能白赚一条超高吞吐的复用信道，实现系统总频谱效率翻倍（Reuse Gain）**。

### 算例 B：5G NR-V2X Mode 2 半持续调度（SPS）高密碰撞与半双工约束

在 $5.9\text{ GHz}$ ITS 专频（$20\text{ MHz}$ 带宽，$30\text{ kHz}$ 子载波间隔，每时隙 $0.5\text{ ms}$，划分为 $4$ 个频域子信道）上，每辆车以 $10\text{ Hz}$（周期 $100\text{ ms} = 200$ 时隙）广播基础安全消息 BSM：
- 单周期内总正交时频资源块数 $M = 200 \times 4 = \mathbf{800\text{ 个资源块}}$；
- 但由于终端采用半双工射频（**同一 $0.5\text{ ms}$ 时隙内发射时绝对无法接收其他 3 个频域子信道上其他车辆发来的消息！**），哪怕零频域碰撞，只要两辆车恰巧挑中了同一时隙的不同子信道，彼此就会互相漏收（Half-Duplex Blindness）——在 $K = 100$ 辆邻车场景下，每辆车发包时约有 $1/200 = 0.5\%$ 的概率与另一特定车辆同时隙盲区；且当信道繁忙率（CBR）超过 $65\%$ 时，3GPP 拥塞控制（CR Limit）强制降低发包频率或发射功率以防 Mode 2 崩溃。

---

## 4. 失效边界与工程落地局限

1. **普通消费 IoT 模组缺乏 PC5 射频支持**：目前 3GPP PC5 Sidelink 芯片几乎集中在车规级 C-V2X 模组（如高通 SA515M、华为巴龙、移远 AG55x）和特种应急对讲终端，普通十几元的 Cat.1 / NB-IoT 模组并不支持 PC5 直连；园区近距低功耗直连仍以 BLE / Wi-Fi Direct / Thread 占绝对主流。
2. **Mode 2 脱离基站时的安全凭证吊销难题**：无基站覆盖时，车辆或终端只能依赖预置在 HSM 内的本地假名证书池验签，无法实时联网拉取最新证书吊销列表（CRL），需结合本地异常行为检测（Misbehavior Detection）剔除伪造位置广播的恶意节点。

---

## 5. Rel-17 / Rel-18 物联网扩展：UE-to-Network 中继与 SL-DRX 省电

早期 LTE-V2X / Rel-16 NR Sidelink 默认接收机是车载电瓶供电（$100\%$ 时间常开监听旁链路资源池），导致电池手表和传感器根本用不起。3GPP 在 **Rel-17 与 Rel-18** 补齐了两块决定物联网成败的拼图：
1. **旁链路非连续接收（SL-DRX，TS 38.321）**：
    首次在无基站直连的对等终端之间定义了对齐的 `on-duration` 唤醒监听窗与长休眠周期（并把广播/组播 QoS Profile 映射为统一的默认 SL-DRX 周期），让可穿戴设备与工业无线传感器在保持 D2D 邻居可达的同时，将旁路监听占空比压低至 $1\%\sim 5\%$。
2. **标准化 L2 / L3 UE-to-Network Relay（终端到网络中继，TS 38.300）**：
    当智能水表深处地下室完全搜不到基站信号（Out-of-Coverage）时，停在一楼走廊的市电智能插座、售货机或巡检机器人（Relay UE）通过 PC5 Sidelink 发现并接纳该水表（Remote UE）：
    - **Layer-2 Relay（PDCP/SDAP 端到端穿透）**：中继 UE 仅在 RLC/MAC 层做适配转发，水表的 **PDCP 加密与完整性保护直接穿透中继直达基站 gNB**——这意味着**哪怕借用陌生第三方的手机或设备充当中继跳板，中继者也绝对无法解密或篡改水表的任何一比特业务数据**，彻底解决了开放协作中继的信任死结！

## 参考文献

[1] 3GPP TS 38.300 & TS 38.211, *NR; Overall Description & Physical Channels and Modulation (Release 16/17 Sidelink / PC5)*, 2022–2023.  
[2] M. H. C. Garcia et al., "A Tutorial on 5G NR V2X Communications," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 3, pp. 1972–2026, 2021.  
[3] A. Asadi, Q. Wang, and V. Mancuso, "A Survey on Device-to-Device Communication in Cellular Networks," *IEEE Communications Surveys & Tutorials*, vol. 16, no. 4, pp. 1801–1819, 2014.
