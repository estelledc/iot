---
schema_version: '1.0'
id: dect-2020-nr-plus-iot
title: DECT-2020 NR+非蜂窝5G IoT标准
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - dect-2020-nr
  - frequency-band-regulation-iot
tags:
- DECT-2020
- NR+
- IMT-2020
- Mesh
- 1.9GHz
- 非蜂窝5G
- Nordic
---

# DECT-2020 NR+非蜂窝5G IoT标准

## 1. 工业大规模建网的夹缝：为什么公网 5G 太贵，Wi-Fi/Zigbee 又扛不住规模？

当电网公司要在城市里部署 100 万块智能电表，或工厂要在重金属车间里连接数万个无线传感器时，现有无线方案往往陷入两难：

- **公网蜂窝（NB-IoT / 5G）**：需要向运营商按月缴纳 SIM 卡流量费，建私有 5G 专网又面临昂贵的许可频谱拍卖、核心网（5GC）与基站设备成本；
- **2.4 GHz 免许可短距（Wi-Fi / Zigbee / BLE Mesh）**：2.4 GHz 频段与办公 Wi-Fi、蓝牙严重互扰；Zigbee/Thread 在单网规模超过数百节点后路由广播风暴加剧，难以支撑每平方公里数十万节点的海量密度（mMTC）或亚毫秒工业确定性时延（URLLC）。

**DECT-2020 NR+（简称 NR+，标准号 ETSI TS 103 636）** 是全球首个被国际电信联盟（ITU-R）正式纳入 **IMT-2020（5G）** 标准家族的**非蜂窝（Non-Cellular）**无线技术。它把现代 5G 级物理层（CP-OFDM、HARQ、LDPC/Turbo 编码）装进了**全球通用的 1.9 GHz 免许可专用频段**，并且彻底去掉了蜂窝基站、SIM 卡与中心核心网，允许任意企业零频谱费自建大规模自组织 Mesh 网络。

---

## 2. 系统架构：无中心集群树 Mesh 与动态角色切换

与蜂窝网络严格区分“昂贵基站（gNB）”与“终端（UE）”不同，NR+ 网络中的所有无线设备（Radio Device，简称 **RD**）在硬件与协议栈上生而平等，按运行时承担的拓扑角色动态划分：

- **FT（Fixed Termination，固定端接/簇头）**：负责广播网络信标、为下属节点分配无线资源并将流量路由向汇聚网关（Sink）；
- **PT（Portable Termination，便携端接/叶节点）**：只与上级 FT 通信，保持极低占空比休眠；
- **FT+PT 双模中继**：同时作为上级节点的 PT 和下级节点的 FT，构成**多跳自愈树状 Mesh（Cluster-Tree Mesh）**。

```text
                  [互联网 / 工业云平台]
                          ▲
                  [Sink (根 FT 网关)]
                 /                  \
       [RD-1 (FT+PT)]            [RD-2 (FT+PT)]   <-- 任意市电节点可自动升级为 FT 路由
        /          \                    \
  [RD-3 (PT)]  [RD-4 (FT+PT)]       [RD-5 (PT)]   <-- 无线链路全自动选频与多跳自愈
                     |
               [RD-6 (PT)]                        <-- 电池节点仅做 PT，平时深度休眠
```

### 2.1 去中心化频谱协调（免核心网的干扰规避）

因为工作在免许可频段，NR+ 必须在不依赖中心频率规划的前提下与同频邻居和平共处。每个 FT 在开机和运行期持续扫描本地 1.9 GHz 信道集合，测量各信道的 RSSI 占用度，自主选择最干净的子信道作为本簇工作频点；发包前结合 **LBT（先听后说）** 与基于子时隙的动态调度，把同频碰撞压到极低水平。

---

## 3. IMT-2020 5G 硬核指标拆解与容量算例

ITU-R M.2410 对 5G 的 **mMTC（海量机器类通信）** 与 **URLLC（超可靠低时延通信）** 规定了严苛的最低技术准入门槛。ETSI DECT-2020 NR+ 通过独立评估组（IEG）验证满足这两项指标：

| 5G 场景维度 | ITU-R IMT-2020 准入门槛 | DECT-2020 NR+ 关键支撑机制 |
| :--- | :--- | :--- |
| **mMTC 连接密度** | $\ge 1{,}000{,}000\text{ 台/km}^2$（每台每 2 小时发 32 B，丢包率 $\le 1\%$） | 多跳 Mesh 复用空间频谱 + $1.728\text{ MHz}$ 窄带多信道 + 极短随机接入开销 |
| **URLLC 空口时延** | 单向用户面时延 $\le 1\text{ ms}$，可靠性 $\ge 99.999\%$ | $10\text{ ms}$ 帧划分为 24 个时隙（单时隙 $0.4167\text{ ms}$）+ 快速 HARQ 重传 + 多天线/分集 |

### 3.1 定量算例：单时隙时延边界与 mMTC 吞吐负载校核

**算例 A（为什么 NR+ 能做到亚毫秒级单跳空口时延？）**

ETSI TS 103 636-3 定义标准无线帧长 $T_{\text{frame}} = 10\text{ ms}$，包含 $N_{\text{slot}} = 24$ 个时隙，子载波间隔缩放因子 $\mu \in \{1, 2, 4, 8\}$（默认 $\mu = 1$ 时子载波间隔 $\Delta f = 27\text{ kHz}$，信道带宽 $1.728\text{ MHz}$）：

$$
T_{\text{slot}} = \frac{10\text{ ms}}{24} \approx 0.4167\text{ ms}
$$

当开启高速低时延档位（如 $\mu = 4$，子载波间隔 $108\text{ kHz}$，信道带宽 $6.912\text{ MHz}$），一个子时隙仅约 $0.104\text{ ms}$。一次单向短包发送加上硬件基带处理，可在 **$< 1\text{ ms}$** 内送达接收端，并留出余量完成一次快速 HARQ-ACK 重传。

**算例 B（$10^6\text{ 设备/km}^2$ 的实际网络流量压力）**

按 ITU-R mMTC 评估基准：每平方公里 $N = 10^6$ 台智能表计，每台每 $T = 7200\text{ s}$（2 小时）上报 1 个 $L = 32\text{ B}$ 有效载荷包。全网平均数据速率需求为：

$$
R_{\text{agg}} = \frac{N \cdot L \cdot 8}{T} = \frac{10^6 \times 32 \times 8}{7200} \approx 35.56\text{ kbps/km}^2
$$

净吞吐看似不高，真正的瓶颈在于**极高设备密度下的信道竞争与网关扇出上限**。传统星型 LPWAN（如单网关 LoRaWAN）在 1 平方公里内承受 $10^6$ 节点并发随机接入会产生严重碰撞；NR+ 靠**空间复用 Mesh**（将 $1\text{ km}^2$ 拆成数百个低发射功率的小簇，节点仅用几 dBm 功率与邻近 FT 通信）把每簇接入压力分散到几十至数百台，从而在无中心协调的情况下达成 mMTC 密度要求。

---

## 4. NR+ 与私有 5G、LoRaWAN、Wi-SUN 的工程定位对比

| 维度 | DECT-2020 NR+ | 私有 5G (3GPP NR) | Wi-SUN (IEEE 802.15.4g) | LoRaWAN |
| :--- | :--- | :--- | :--- | :--- |
| **核心频段** | 全球专用 1.9 GHz（免许可，且兼容多频段） | 许可频段 / CBRS | Sub-GHz ISM（470/868/915 MHz） | Sub-GHz ISM |
| **建网与运营费** | 无频谱费、无 SIM 费、无需核心网 | 基站 + 核心网 + 频谱成本极高 | 无频谱费，需边界路由器 | 无频谱费，需网关 + NS |
| **典型单跳吞吐** | 数 Mbps（最高支持多流超百 Mbps 规格） | 数百 Mbps–Gbps | $50\text{–}300\text{ kbps}$ | $0.3\text{–}50\text{ kbps}$ |
| **原生拓扑** | **去中心化多跳 Mesh** | 单跳星型 | 多跳 RPL Mesh | 单跳星型 |
| **核心落点** | 智能电网 AMI、工业无线控制、大型楼宇/无线音频 | 园区大带宽视频、AGV 高速移动 | 智能电表、路灯 | 广域超低速率传感 |

---

## 5. 失效边界与工程代价

1. **1.9 GHz 频段各国法规并非 100% 同步**：虽然 1880–1900 MHz（欧洲）与 1920–1930 MHz（北美 UPCS）在全球多数国家免许可且避开了拥挤的 2.4 GHz，但中国、印度及部分国家在 1.9 GHz 存在与蜂窝 TD-SCDMA/5G 频段的划分差异，跨国产品需按区域配置频段或等待当地无线电核准。
2. **多跳 Mesh 的中继功耗代价**：纯电池节点只能做叶节点（PT）；若想维持整个 Mesh 的低时延与高可靠转发，网络中必须有足够密度的**市电供电节点**（如电表、路灯、工厂机台）充当常在线的 FT 中继。
3. **芯片与模组生态尚在早期扩张期**：目前商业量产芯片主要由 **Nordic Semiconductor（nRF9161 / nRF9151 SiP）** 配合 **Wirepas（5G Mesh 协议栈）** 推动，芯片供应商数量远少于 3GPP 蜂窝或 Wi-Fi/BLE 阵营，供应链单一风险需在立项阶段评估。

---

## 6. 参考资料

- ETSI TS 103 636-1 / -2 / -3 / -4 / -5 (V1.4.1 / V1.5.1), *DECT-2020 New Radio (NR): Overview; Radio reception and transmission requirements; Physical layer; MAC layer; DLC and Convergence layer*, 2023–2024.
- ITU-R Recommendation M.2150-1, *Detailed specifications of the terrestrial radio interfaces of International Mobile Telecommunications-2020 (IMT-2020)* (第 4.7 节正式收录 DECT-2020 NR 作为非蜂窝 5G 空口技术), 2022.
- R. Kovalchukov, D. Moltchanov, J. Pirskanen, J. Säe, J. Numminen, Y. Koucheryavy, and M. Valkama, "DECT-2020 New Radio: The Next Step Toward 5G Massive Machine-Type Communications," *IEEE Communications Magazine*, vol. 60, no. 6, pp. 58–64, June 2022.
