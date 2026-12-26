# 第二层：无线接入与物理连接 (Connectivity)

## 本层解决的核心物理矛盾：两个方程锁死的“不可能四角”

物联网接入层之所以演化出数十种无线制式与工业总线，绝不是标准组织偏爱重复造轮子，而是电磁波传播受**香农信道容量定理（Shannon-Hartley Theorem）**与**弗里斯链路预算方程（Friis Link Budget）**的刚性物理支配——**没有任何一种接入技术能同时做到“几公里远距、几十 Mbps 高吞吐、微安级纽扣电池十年续航、且亚毫秒确定性低时延”**。

### 1. 香农极限：带宽 $B$、信噪比 $\text{SNR}$ 与数据速率 $C$ 的交换律

在带宽为 $B$（$\text{Hz}$）、接收信号功率为 $S$、加性高斯白噪声功率为 $N = k_B T_0 B \cdot F$ 的信道上，无差错信息传输速率上界为：

$$C = B \log_2\!\left(1 + \frac{S}{N}\right) = B \log_2(1 + \text{SNR}) \quad [\text{bits/s}]$$

- **向高吞吐妥协（Wi-Fi 6/7、5G eMBB/RedCap）**：必须拉宽信道带宽 $B$（$20 \sim 320\text{ MHz}$）并维持高 $\text{SNR}$（如 64-QAM/256-QAM 要求 $\text{SNR} > 22 \sim 30\text{ dB}$），直接推高射频前端线性功耗（数百毫瓦至数瓦）并缩短单跳覆盖半径。
- **向极限远距弱信号妥协（LoRa CSS、NB-IoT）**：当地下管井信号淹没在热噪声底以下（$\text{SNR} \ll 1$，例如 LoRa SF12 可在 $\text{SNR} = -20\text{ dB}$ 解调），由一阶泰勒展开 $\ln(1+x) \approx x$ 得 $C \approx 1.44\, B \cdot \text{SNR}$——**只能靠成百上千倍地牺牲传输速率（跌至 $250\text{ bps} \sim \text{数 kbps}$）来换取处理增益**。
- **向厘米级测距妥协（UWB IEEE 802.15.4z）**：多径首达波时间分辨力 $\Delta \tau \approx \frac{1}{2B}$。只有把瞬时带宽拉到 $B \ge 500\text{ MHz}$，才能获得 $\Delta d = c \cdot \Delta \tau \approx 30\text{ cm}$ 的物理多径分离能力（配合过采样与高信噪比达到 $\pm 5 \sim 10\text{ cm}$ 测距精度）。

### 2. 链路预算与热噪声底：算清信号到底能传多远

对发射功率为 $P_t$（$\text{dBm}$）、收发天线增益为 $G_t, G_r$（$\text{dBi}$）、路径损耗为 $\text{PL}(d)$（$\text{dB}$）的无线链路，接收端功率 $P_r$ 必须高于接收机灵敏度门限 $S_{\min}$（留出阴影衰落裕量 $M_{\text{fade}}$）：

$$P_r(d) = P_t + G_t + G_r - \text{PL}(d) \ge S_{\min} + M_{\text{fade}}$$

$$S_{\min} = -174\text{ dBm/Hz} + 10\log_{10}(B) + \text{NF} + \text{SNR}_{\min}$$

其中常温（$290\text{ K}$）热噪声功率谱密度固定为 $-174\text{ dBm/Hz}$，$\text{NF}$ 为射频低噪放噪声系数，自由空间路径损耗 $\text{FSPL}(d, f) = 20\log_{10}(d) + 20\log_{10}(f) - 147.55\text{ dB}$。
- **频率翻倍，损耗立增 $6\text{ dB}$**：这解释了为什么 $868/915\text{ MHz}$ Sub-GHz 信号（Z-Wave、LoRa、Wi-Fi HaLow）天生比 $2.4\text{ GHz}$（BLE、Zigbee）少损失约 $8.8\text{ dB}$ 空间衰减且墙体绕射更强；
- **带宽收窄 1000 倍，噪底直降 $30\text{ dB}$**：NB-IoT 单音子载波仅 $3.75\text{ kHz}$（对比 Wi-Fi $20\text{ MHz}$ 收窄 $5333\times$，噪底低 $37.3\text{ dB}$），叠加重传合并才实现了 **$164\text{ dB}$ 最大耦合损耗（MCL）** 的深井穿透。

### 3. 主流物联网无线接入制式核心工程参数横评

| 接入制式 | 工作频段 | 典型净速率 | 单跳覆盖量级 | 峰值发射电流 (@3V) | 拓扑与定位/实时特长 |
|----------|----------|------------|--------------|--------------------|---------------------|
| **BLE 5.4 / 6.0** | $2.4\text{ GHz}$ ISM | $125\text{ kbps} \sim 1.4\text{ Mbps}$ | $10 \sim 200\text{ m}$ (Coded) | $4 \sim 15\text{ mA}$ (0~8 dBm) | 手机原生直连、微安级连接休眠、AoA/CS 分米级测距 |
| **星闪 SparkLink (SLE/SLB)** | $2.4 / 5\text{ GHz}$ | $2 \sim \text{百 Mbps}$ | $10 \sim 100\text{ m}$ | $6 \sim 40\text{ mA}$ | Polar 码 + $20.83\ \mu\text{s}$ 超短帧集中调度，车载/外设低抖动 |
| **UWB (802.15.4z)** | $3.1 \sim 10.6\text{ GHz}$ | $0.85 \sim 27\text{ Mbps}$ | $10 \sim 50\text{ m}$ | $30 \sim 90\text{ mA}$ | $\ge 500\text{ MHz}$ 纳秒脉冲，DS-TWR + STS 防中继厘米级测距 |
| **Zigbee / Thread** | $2.4\text{ GHz}$ (802.15.4) | $250\text{ kbps}$ (PHY) | $20 \sim 70\text{ m/跳}$ | $6 \sim 20\text{ mA}$ | 自愈多跳 Mesh（Thread 原生 6LoWPAN IPv6 承载 Matter） |
| **UHF 无源 RFID** | $860 \sim 960\text{ MHz}$ | $40 \sim 640\text{ kbps}$ | $3 \sim 12\text{ m}$ (受充能限) | **标签无电池 ($0\text{ mA}$)** | 读写器射频整流供能 + 反向散射，每秒数百标签群读 |
| **Wi-Fi 6 / HaLow** | $2.4/5/6\text{ GHz}$ / Sub-1G | $0.15 \sim 1000+\text{ Mbps}$ | $30 \sim 1000\text{ m}$ (11ah) | $80 \sim 300\text{ mA}$ | 视频/OTA 大吞吐直连 IP，TWT 协商休眠降低待机功耗 |
| **LoRaWAN** | $433/470/868/915\text{ MHz}$ | $0.29 \sim 50\text{ kbps}$ | $2 \sim 15\text{ km}$ | $25 \sim 120\text{ mA}$ (14~20 dBm) | 非授权频段自建网关，CSS 扩频高链路预算，占空比受限 |
| **NB-IoT / 5G RedCap** | 运营商授权频段 | $20\text{ kbps} \sim 150\text{ Mbps}$ | 基站广域覆盖 | $100 \sim 350\text{ mA}$ (23 dBm) | 免自建网关、PSM/eDRX 多年续航（NB-IoT）与工业移动中速（RedCap） |

---

## 本层全量 219 篇技术卡片分类导览

本层共收录 **219 篇**技术解析与方案对比，按制式谱系与底层物理/工程问题划分为以下十个子技术栈：


### 一、蓝牙（BLE / LE Audio / Mesh / 测向）与星闪（SparkLink）（14 篇）

覆盖 2.4 GHz 低功耗短距连接的主力技术栈：从 BLE 广播/GATT/连接参数与微安级电流积分、DLE 吞吐极限、Coded PHY 扩距、CSA #2 跳频、LE Secure Connections 配对、LE Audio LC3 等时通道、PAwR 万级电子价签、AoA/AoD 阵列相位测向，到 BLE 6.0 Channel Sounding 与星闪（SparkLink SLE/SLB）Polar 码超短帧架构对比。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [BLE 5.0新特性：Coded PHY与远距离通信](papers/ble-5-features-coded-phy.md) | 🟡 进阶 | `ble-5-features-coded-phy` |
| [LE Audio与LC3编解码器在IoT音频中的应用](papers/ble-audio-le-audio-lc3.md) | 🟠 深入 | `ble-audio-le-audio-lc3` |
| [BLE信标iBeacon与Eddystone协议对比](papers/ble-beacon-ibeacon-eddystone.md) | 🟢 入门 | `ble-beacon-ibeacon-eddystone` |
| [BLE跳频机制与2.4GHz干扰规避](papers/ble-channel-hopping-interference.md) | 🟡 进阶 | `ble-channel-hopping-interference` |
| [BLE连接参数优化与功耗平衡策略](papers/ble-connection-parameter-optimization.md) | 🟡 进阶 | `ble-connection-parameter-optimization` |
| [BLE测向技术AoA/AoD室内定位原理](papers/ble-direction-finding-aoa-aod.md) | 🟠 深入 | `ble-direction-finding-aoa-aod` |
| [BLE GATT自定义服务与特征值设计](papers/ble-gatt-profile-custom-service.md) | 🟢 入门 | `ble-gatt-profile-custom-service` |
| [BLE Mesh组网架构与消息转发机制](papers/ble-mesh-networking-architecture.md) | 🟡 进阶 | `ble-mesh-networking-architecture` |
| [BLE周期性广播与同步传输应用](papers/ble-periodic-advertising-sync.md) | 🟠 深入 | `ble-periodic-advertising-sync` |
| [BLE功耗分析：广播/连接/休眠各阶段](papers/ble-power-consumption-profiling.md) | 🟡 进阶 | `ble-power-consumption-profiling` |
| [BLE安全机制：配对/绑定/加密详解](papers/ble-security-pairing-bonding.md) | 🟡 进阶 | `ble-security-pairing-bonding` |
| [BLE数据长度扩展DLE与吞吐量优化](papers/ble-throughput-optimization-dle.md) | 🟡 进阶 | `ble-throughput-optimization-dle` |
| [短距离无线技术对比：BLE/WiFi/Zigbee/Thread](papers/short-range-wireless-comparison.md) | 🟢 入门 | `short-range-wireless-comparison` |
| [星闪(SparkLink) vs 蓝牙 6.0：下一代短距无线技术对决](papers/sparklink-vs-ble6.md) | 🟡 进阶 | `sparklink-vs-ble6` |

### 二、超宽带（UWB）精密测距、防中继与室内定位（5 篇）

围绕 $\ge 500\text{ MHz}$ 纳秒脉冲无线电的时间分辨率优势，深入拆解 IEEE 802.15.4z HRP/LRP 物理层、SS-TWR 与 DS-TWR 双边双向测距消除晶振频偏推导、STS 加密时间戳序列抵御物理层中继攻击（Distance Bounding）及 FiRa / CCC 数字车钥匙架构。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [UWB FiRa数字车钥匙技术方案](papers/uwb-fira-car-digital-key.md) | 🟠 深入 | `uwb-fira-car-digital-key` |
| [UWB IEEE 802.15.4z精密测距协议](papers/uwb-ieee-802-15-4z-ranging.md) | 🟠 深入 | `uwb-ieee-802-15-4z-ranging` |
| [UWB 超宽带高精度定位技术](papers/uwb-positioning.md) | 🟡 进阶 | `uwb-positioning` |
| [UWB安全测距与距离限界协议](papers/uwb-secure-ranging-distance-bounding.md) | 🟠 深入 | `uwb-secure-ranging-distance-bounding` |
| [UWB与BLE室内定位精度对比](papers/uwb-vs-ble-indoor-positioning.md) | 🟡 进阶 | `uwb-vs-ble-indoor-positioning` |

### 三、IEEE 802.15.4 / Zigbee / Thread / Matter / Z-Wave 局域网状网（19 篇）

面向智能家居、楼宇与邻里低功耗自组网：涵盖 Zigbee 3.0 协议栈、AODV/Many-to-One 路由、Green Power 微焦耳动能采集、Thread 6LoWPAN/MLE 无单点边界路由架构、Matter 基于 IPv6 的 SPAKE2+/CASE 入网调试与 Cluster 数据模型，以及 Sub-GHz Z-Wave 与 Amazon Sidewalk。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [Amazon Sidewalk 邻里 IoT 网络技术分析](papers/amazon-sidewalk-neighborhood-iot.md) | 🟡 进阶 | `amazon-sidewalk-neighborhood-iot` |
| [Matter桥接器连接传统非Matter设备](papers/matter-bridge-legacy-device.md) | 🟡 进阶 | `matter-bridge-legacy-device` |
| [Matter设备入网调试流程详解](papers/matter-commissioning-flow.md) | 🟡 进阶 | `matter-commissioning-flow` |
| [Matter设备类型与Cluster数据模型](papers/matter-device-types-clusters.md) | 🟡 进阶 | `matter-device-types-clusters` |
| [Matter over Thread与Matter over WiFi对比](papers/matter-over-thread-vs-wifi.md) | 🟡 进阶 | `matter-over-thread-vs-wifi` |
| [Matter协议架构与设备互操作性](papers/matter-protocol-architecture.md) | 🟢 入门 | `matter-protocol-architecture` |
| [Thread边界路由器设计与IPv6互联](papers/thread-border-router-design.md) | 🟡 进阶 | `thread-border-router-design` |
| [Thread网络调试入网流程与安全凭证](papers/thread-network-commissioning.md) | 🟡 进阶 | `thread-network-commissioning` |
| [Thread协议与OpenThread开源实现概述](papers/thread-protocol-openthread-overview.md) | 🟢 入门 | `thread-protocol-openthread-overview` |
| [Z-Wave Long Range 800系列芯片新特性](papers/z-wave-long-range-800-series.md) | 🟡 进阶 | `z-wave-long-range-800-series` |
| [Z-Wave协议在智能家居中的定位与特点](papers/z-wave-protocol-smart-home.md) | 🟢 入门 | `z-wave-protocol-smart-home` |
| [Z-Wave与Zigbee智能家居协议对比](papers/z-wave-vs-zigbee-smart-home.md) | 🟢 入门 | `z-wave-vs-zigbee-smart-home` |
| [Zigbee 3.0协议栈架构与互操作性](papers/zigbee-3-0-protocol-stack.md) | 🟡 进阶 | `zigbee-3-0-protocol-stack` |
| [Zigbee协调器/路由器/终端设备角色分析](papers/zigbee-coordinator-router-enddevice.md) | 🟢 入门 | `zigbee-coordinator-router-enddevice` |
| [Zigbee Green Power能量采集设备协议](papers/zigbee-green-power-energy-harvest.md) | 🟡 进阶 | `zigbee-green-power-energy-harvest` |
| [ZigBee/Matter/Thread：智能家居协议演进](papers/zigbee-matter-thread.md) | 🟢 入门 | `zigbee-matter-thread` |
| [Zigbee Mesh路由AODV算法分析](papers/zigbee-mesh-routing-aodv.md) | 🟠 深入 | `zigbee-mesh-routing-aodv` |
| [Zigbee OTA固件升级机制与实现](papers/zigbee-ota-upgrade-mechanism.md) | 🟡 进阶 | `zigbee-ota-upgrade-mechanism` |
| [Zigbee/Thread/BLE Mesh组网技术对比](papers/zigbee-vs-thread-vs-ble-mesh.md) | 🟡 进阶 | `zigbee-vs-thread-vs-ble-mesh` |

### 四、RFID / NFC 近场识别、无线充能与无源反向散射（Ambient IoT）（14 篇）

突破电池维护瓶颈的近零功耗与无源接入：包含 13.56 MHz 电感耦合 NFC（NDEF/卡模拟/WLC 充电协同）、UHF 无源 RAIN RFID（EPC Gen2 时隙 ALOHA 防碰撞与双程 $d^{-4}$ 雷达链路预算）、433 MHz 有源 DASH7、射频携能通信 SWIPT 及迈向 3GPP Rel-18/19/6G 的环境反向散射（Ambient IoT）。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [Ambient IoT 迈向 6G：标准化、潜力与挑战](papers/ambient-iot-standardization-6g.md) | 🔴 前沿 | `ambient-iot-standardization-6g` |
| [反向散射通信在环境IoT中的应用](papers/backscatter-communication-ambient-iot.md) | 🟠 深入 | `backscatter-communication-ambient-iot` |
| [反向散射通信：迈向零功耗物联网](papers/backscatter-communication.md) | 🟠 深入 | `backscatter-communication` |
| [DASH7有源RFID协议在IoT中的应用](papers/dash7-active-rfid-protocol.md) | 🟡 进阶 | `dash7-active-rfid-protocol` |
| [NFC NDEF数据交换格式与标签类型](papers/nfc-ndef-data-exchange.md) | 🟢 入门 | `nfc-ndef-data-exchange` |
| [NFC读卡器模式与卡模拟在IoT中的应用](papers/nfc-reader-mode-card-emulation.md) | 🟡 进阶 | `nfc-reader-mode-card-emulation` |
| [NFC与Qi无线充电集成方案](papers/nfc-wireless-charging-qi-integration.md) | 🟡 进阶 | `nfc-wireless-charging-qi-integration` |
| [Ambient IoT 物理层设计：信道、信号与链路预算](papers/physical-layer-ambient-iot.md) | 🔴 前沿 | `physical-layer-ambient-iot` |
| [RAIN RFID EPC Gen2协议与读写器设计](papers/rfid-rain-protocol-epc-gen2.md) | 🟡 进阶 | `rfid-rain-protocol-epc-gen2` |
| [UHF RFID无源标签在IoT资产追踪中的应用](papers/rfid-uhf-passive-tag-iot.md) | 🟢 入门 | `rfid-uhf-passive-tag-iot` |
| [RFID/NFC/条码在IoT识别中的对比选型](papers/rfid-vs-nfc-vs-barcode.md) | 🟢 入门 | `rfid-vs-nfc-vs-barcode` |
| [无线信息与能量同传SWIPT在IoT中的应用](papers/simultaneous-wireless-information-power.md) | 🟠 深入 | `simultaneous-wireless-information-power` |
| [射频能量收集与通信一体化 SWIPT](papers/swipt-energy-harvesting.md) | 🟡 进阶 | `swipt-energy-harvesting` |
| [无线电力传输在IoT设备充电中的应用](papers/wireless-power-transfer-iot-charging.md) | 🟡 进阶 | `wireless-power-transfer-iot-charging` |

### 五、Wi-Fi（Wi-Fi 6 / 6E / 7 / HaLow）高吞吐接入与省电扩展（12 篇）

解析 IEEE 802.11 家族向密集与低功耗物联网的演进：Wi-Fi 6 OFDMA/TWT 定时唤醒省电、6 GHz 频谱扩展、Wi-Fi 7 MLO 多链路确定性潜力、Sub-1GHz 远距 Wi-Fi HaLow（802.11ah）、ESP-MESH 自组网、WPA3-SAE 安全、802.11r 快速漫游及 SmartConfig/BLE 配网机制。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [WiFi 6 OFDMA与MU-MIMO在IoT密集部署中的优势](papers/wifi-6-ofdma-mu-mimo-iot.md) | 🟠 深入 | `wifi-6-ofdma-mu-mimo-iot` |
| [WiFi 6E 6GHz频段对IoT应用的影响](papers/wifi-6e-6ghz-band-iot.md) | 🟠 深入 | `wifi-6e-6ghz-band-iot` |
| [WiFi与BLE/Zigbee 2.4GHz共存干扰管理](papers/wifi-coexistence-ble-zigbee.md) | 🟡 进阶 | `wifi-coexistence-ble-zigbee` |
| [WiFi Direct P2P在IoT设备间直连通信中的应用](papers/wifi-direct-p2p-iot-communication.md) | 🟡 进阶 | `wifi-direct-p2p-iot-communication` |
| [WiFi HaLow 802.11ah Sub-1GHz IoT长距离通信](papers/wifi-halow-802-11ah-iot.md) | 🟡 进阶 | `wifi-halow-802-11ah-iot` |
| [WiFi HaLow (802.11ah)：专为物联网设计的长距离 WiFi](papers/wifi-halow-802-11ah.md) | 🟡 进阶 | `wifi-halow-802-11ah` |
| [WiFi Mesh ESP-MESH自组网架构分析](papers/wifi-mesh-esp-mesh-architecture.md) | 🟡 进阶 | `wifi-mesh-esp-mesh-architecture` |
| [WiFi省电机制DTIM/TWT在IoT中的配置](papers/wifi-power-save-dtim-twt.md) | 🟡 进阶 | `wifi-power-save-dtim-twt` |
| [WiFi配网技术SmartConfig/SoftAP/BLE辅助对比](papers/wifi-provisioning-smartconfig.md) | 🟢 入门 | `wifi-provisioning-smartconfig` |
| [WiFi快速漫游802.11r在移动IoT中的应用](papers/wifi-roaming-802-11r-iot.md) | 🟠 深入 | `wifi-roaming-802-11r-iot` |
| [WPA3在IoT设备中的实现与安全增强](papers/wifi-security-wpa3-iot-device.md) | 🟡 进阶 | `wifi-security-wpa3-iot-device` |
| [WiFi 7 (802.11be) 对物联网接入的适用性分析](papers/wifi7-iot.md) | 🟡 进阶 | `wifi7-iot` |

### 六、低功耗广域网（LoRaWAN / Sub-GHz / Sigfox / MIOTY / W-MBus）（27 篇）

聚焦非授权频段公里级低功耗广域覆盖：Chirp 扩频（CSS）正交扩频因子 SF7–SF12 链路预算、LoRaWAN Class A/B/C、ADR 速率自适应、FUOTA 组播升级与 TDOA 定位，以及超窄带 Sigfox、电报分割抗干扰 MIOTY、TVWS 白频谱与智能计量 Wireless M-Bus。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [Helium去中心化IoT网络经济模型分析](papers/helium-network-decentralized-iot.md) | 🟡 进阶 | `helium-network-decentralized-iot` |
| [LPWAN链路预算计算与覆盖估算](papers/link-budget-calculation-lpwan.md) | 🟡 进阶 | `link-budget-calculation-lpwan` |
| [LoRa扩频因子SF优化与链路预算计算](papers/lora-spread-factor-optimization.md) | 🟡 进阶 | `lora-spread-factor-optimization` |
| [LoRa/Sigfox/NB-IoT LPWAN技术全面对比](papers/lora-vs-sigfox-vs-nbiot.md) | 🟢 入门 | `lora-vs-sigfox-vs-nbiot` |
| [LoRaWAN ADR自适应速率算法深度分析](papers/lorawan-adr-algorithm-analysis.md) | 🟠 深入 | `lorawan-adr-algorithm-analysis` |
| [LoRaWAN Class A/B/C工作模式对比分析](papers/lorawan-class-a-b-c-comparison.md) | 🟢 入门 | `lorawan-class-a-b-c-comparison` |
| [LoRaWAN网关设计与部署规划](papers/lorawan-gateway-design-deployment.md) | 🟡 进阶 | `lorawan-gateway-design-deployment` |
| [LoRaWAN地理定位TDOA技术分析](papers/lorawan-geolocation-tdoa.md) | 🟠 深入 | `lorawan-geolocation-tdoa` |
| [LoRaWAN组播固件更新FUOTA机制](papers/lorawan-multicast-firmware-update.md) | 🟠 深入 | `lorawan-multicast-firmware-update` |
| [LoRaWAN网络服务器架构与数据流](papers/lorawan-network-server-architecture.md) | 🟡 进阶 | `lorawan-network-server-architecture` |
| [LoRaWAN中继节点覆盖扩展方案](papers/lorawan-relay-coverage-extension.md) | 🟡 进阶 | `lorawan-relay-coverage-extension` |
| [LoRaWAN网络可扩展性：从单网关到大规模部署](papers/lorawan-scalability.md) | 🟠 深入 | `lorawan-scalability` |
| [LoRaWAN安全密钥体系与入网流程](papers/lorawan-security-keys-join.md) | 🟡 进阶 | `lorawan-security-keys-join` |
| [低功耗广域网LPWAN技术综合综述](papers/low-power-wide-area-network-survey.md) | 🟢 入门 | `low-power-wide-area-network-survey` |
| [LPWAN密集部署容量规划与干扰分析](papers/lpwan-capacity-planning-dense.md) | 🟠 深入 | `lpwan-capacity-planning-dense` |
| [LPWAN 技术全面对比：LoRaWAN vs NB-IoT vs LTE-M vs Sigfox](papers/lpwan-comparison.md) | 🟢 入门 | `lpwan-comparison` |
| [LPWAN技术间干扰共存研究](papers/lpwan-interference-coexistence-study.md) | 🟠 深入 | `lpwan-interference-coexistence-study` |
| [LPWAN MAC层协议对比：LoRaWAN/Sigfox/NB-IoT](papers/lpwan-mac-layer-comparison.md) | 🟡 进阶 | `lpwan-mac-layer-comparison` |
| [MIOTY LPWAN电报分割技术分析](papers/mioty-lpwan-telegram-splitting.md) | 🟠 深入 | `mioty-lpwan-telegram-splitting` |
| [NB-Fi协议在IoT中的技术特点分析](papers/nb-fi-protocol-iot-russia.md) | 🟡 进阶 | `nb-fi-protocol-iot-russia` |
| [Sigfox 0G网络架构与超窄带技术](papers/sigfox-0g-network-architecture.md) | 🟡 进阶 | `sigfox-0g-network-architecture` |
| [Sub-GHz 频段技术对比：穿墙利器的选择之道](papers/sub-ghz-band-comparison.md) | 🟡 进阶 | `sub-ghz-band-comparison` |
| [Sub-GHz私有协议设计与频段规划](papers/sub-ghz-proprietary-protocol.md) | 🟡 进阶 | `sub-ghz-proprietary-protocol` |
| [Sub-GHz频段穿透力与传输距离优势分析](papers/sub-ghz-range-penetration-advantage.md) | 🟢 入门 | `sub-ghz-range-penetration-advantage` |
| [Weightless协议族在IoT LPWAN中的定位](papers/weightless-protocol-iot-lpwan.md) | 🟡 进阶 | `weightless-protocol-iot-lpwan` |
| [电视白频谱TVWS在IoT中的大范围连接](papers/white-space-spectrum-iot.md) | 🟡 进阶 | `white-space-spectrum-iot` |
| [Wireless M-Bus无线抄表在智能水表中的应用](papers/wireless-mbus-smart-metering.md) | 🟡 进阶 | `wireless-mbus-smart-metering` |

### 七、蜂窝物联网（NB-IoT / LTE-M / 5G RedCap / mMTC / URLLC / eSIM）与卫星 NTN（29 篇）

依托运营商授权频谱与星地融合广域基础设施：从 2G/3G 退网演进、NB-IoT 164 dB MCL 重复传输覆盖增强与 PSM/eDRX 十年续航、LTE-M 移动语音支撑，到 5G mMTC 免授权随机接入、URLLC 工业高可靠、Rel-17/18 RedCap 裁剪降本、5G 工业专网、eSIM/iSIM 远程发卡与 3GPP NTN 低轨卫星直连。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [5G mMTC 大规模 IoT 连接场景分析](papers/5g-mmtc-massive-iot-connection.md) | 🟠 深入 | `5g-mmtc-massive-iot-connection` |
| [5G 网络切片在 IoT 垂直行业中的应用](papers/5g-network-slicing-iot-vertical.md) | 🟠 深入 | `5g-network-slicing-iot-vertical` |
| [5G NR RedCap 精简能力设备 IoT 应用](papers/5g-nr-redcap-iot-device.md) | 🟠 深入 | `5g-nr-redcap-iot-device` |
| [5G 专网在工业 IoT 中的部署模式](papers/5g-private-network-industrial-iot.md) | 🟡 进阶 | `5g-private-network-industrial-iot` |
| [5G RedCap：为物联网量身定制的 5G 技术](papers/5g-redcap-iot.md) | 🟡 进阶 | `5g-redcap-iot` |
| [5G URLLC 超可靠低时延在工业 IoT 中的应用](papers/5g-urllc-industrial-iot.md) | 🟠 深入 | `5g-urllc-industrial-iot` |
| [载波聚合在IoT高吞吐场景中的应用](papers/carrier-aggregation-iot-throughput.md) | 🟠 深入 | `carrier-aggregation-iot-throughput` |
| [蜂窝IoT演进：从2G到5G的技术路线](papers/cellular-iot-evolution-2g-5g.md) | 🟢 入门 | `cellular-iot-evolution-2g-5g` |
| [D2D 设备直连通信](papers/d2d-device-communication.md) | 🟡 进阶 | `d2d-device-communication` |
| [DECT-2020 NR+非蜂窝5G IoT标准](papers/dect-2020-nr-plus-iot.md) | 🟠 深入 | `dect-2020-nr-plus-iot` |
| [DECT-2020 NR：从无绳电话到工业物联网的蜕变](papers/dect-2020-nr.md) | 🟡 进阶 | `dect-2020-nr` |
| [设备到设备D2D通信在IoT中的应用](papers/device-to-device-d2d-communication.md) | 🟠 深入 | `device-to-device-d2d-communication` |
| [eSIM IoT 远程配置与运营商切换](papers/esim-iot-remote-provisioning.md) | 🟡 进阶 | `esim-iot-remote-provisioning` |
| [免授权接入在大规模IoT连接中的方案](papers/grant-free-access-massive-iot.md) | 🟠 深入 | `grant-free-access-massive-iot` |
| [大规模IoT随机接入与拥塞控制](papers/iot-massive-access-random-access.md) | 🟠 深入 | `iot-massive-access-random-access` |
| [IoT SIM管理平台技术架构](papers/iot-sim-management-platform.md) | 🟡 进阶 | `iot-sim-management-platform` |
| [iSIM集成SIM在IoT芯片中的嵌入方案](papers/isim-integrated-sim-iot.md) | 🟠 深入 | `isim-integrated-sim-iot` |
| [LTE Cat-M1与NB-IoT技术选型决策](papers/lte-cat-m1-vs-nbiot.md) | 🟡 进阶 | `lte-cat-m1-vs-nbiot` |
| [NB-IoT 规模部署：从标准到实践](papers/nb-iot-deployment.md) | 🟡 进阶 | `nb-iot-deployment` |
| [NB-IoT覆盖增强重复传输机制分析](papers/nbiot-coverage-enhancement-repetition.md) | 🟠 深入 | `nbiot-coverage-enhancement-repetition` |
| [NB-IoT定位技术OTDOA/E-CID精度分析](papers/nbiot-positioning-otdoa-ecid.md) | 🟠 深入 | `nbiot-positioning-otdoa-ecid` |
| [NB-IoT省电模式PSM与eDRX配置优化](papers/nbiot-power-saving-psm-edrx.md) | 🟡 进阶 | `nbiot-power-saving-psm-edrx` |
| [NB-IoT Release 14增强特性与性能提升](papers/nbiot-release-14-features.md) | 🟡 进阶 | `nbiot-release-14-features` |
| [私有 5G 网络在工业 IoT 中的部署](papers/private-5g-networks.md) | 🟡 进阶 | `private-5g-networks` |
| [私有LTE CBRS频段IoT部署方案](papers/private-lte-cbrs-iot-deployment.md) | 🟠 深入 | `private-lte-cbrs-iot-deployment` |
| [全球IoT漫游SIM/eSIM连接管理](papers/roaming-global-iot-sim-esim.md) | 🟡 进阶 | `roaming-global-iot-sim-esim` |
| [卫星直连设备NTN NB-IoT技术分析](papers/satellite-direct-to-device-nbiot.md) | 🟠 深入 | `satellite-direct-to-device-nbiot` |
| [卫星IoT LEO低轨星座连接方案](papers/satellite-iot-leo-connectivity.md) | 🟠 深入 | `satellite-iot-leo-connectivity` |
| [卫星物联网：天地一体的连接覆盖](papers/satellite-iot.md) | 🟡 进阶 | `satellite-iot` |

### 八、工业现场总线、实时工业以太网与电力/楼宇专用通信（21 篇）

连接工业传感器、执行器、车载 ECU 与楼宇机电设备的有线/无线确定性链路：CAN / CAN FD 双速率仲裁限制、EtherCAT 飞读飞写、PROFINET、单对以太网 SPE（10BASE-T1L）、链路级 TSN/PTP、IO-Link、4-20mA HART、WirelessHART / ISA100.11a TSCH 跳频，以及电力线载波 PLC、DLMS/COSEM、M-Bus、KNX、BACnet 与 DALI。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [BACnet楼宇自动化IoT通信协议](papers/bacnet-building-automation-iot.md) | 🟡 进阶 | `bacnet-building-automation-iot` |
| [CAN总线协议在车联网IoT中的应用](papers/can-bus-protocol-automotive-iot.md) | 🟡 进阶 | `can-bus-protocol-automotive-iot` |
| [CAN FD灵活数据速率协议增强分析](papers/can-fd-flexible-data-rate.md) | 🟡 进阶 | `can-fd-flexible-data-rate` |
| [DALI数字照明控制在IoT智能照明中的应用](papers/dali-lighting-control-iot.md) | 🟢 入门 | `dali-lighting-control-iot` |
| [确定性网络DetNet在工业IoT中的应用](papers/deterministic-networking-detnet.md) | 🟠 深入 | `deterministic-networking-detnet` |
| [DLMS/COSEM智能电表通信协议标准](papers/dlms-cosem-smart-meter-protocol.md) | 🟡 进阶 | `dlms-cosem-smart-meter-protocol` |
| [EtherCAT 实时工业以太网在 IoT 中的应用](papers/ethercat-real-time-industrial.md) | 🟠 深入 | `ethercat-real-time-industrial` |
| [工业以太网 TSN 时间敏感网络在 IoT 中的应用](papers/ethernet-industrial-iot-tsn.md) | 🟠 深入 | `ethernet-industrial-iot-tsn` |
| [单对以太网 SPE 在 IoT 边缘连接中的应用](papers/ethernet-single-pair-spe-iot.md) | 🟡 进阶 | `ethernet-single-pair-spe-iot` |
| [HART协议4-20mA叠加数字通信](papers/hart-protocol-4-20ma-digital.md) | 🟡 进阶 | `hart-protocol-4-20ma-digital` |
| [IO-Link传感器执行器智能接口标准](papers/io-link-sensor-actuator-interface.md) | 🟡 进阶 | `io-link-sensor-actuator-interface` |
| [ISA100.11a工业无线标准与应用](papers/isa100-11a-industrial-wireless.md) | 🟠 深入 | `isa100-11a-industrial-wireless` |
| [KNX智能建筑协议在IoT中的定位](papers/knx-smart-building-protocol.md) | 🟢 入门 | `knx-smart-building-protocol` |
| [M-Bus抄表协议在IoT智能计量中的应用](papers/mbus-metering-protocol-iot.md) | 🟡 进阶 | `mbus-metering-protocol-iot` |
| [网络时间同步PTP IEEE 1588在IoT中的实现](papers/network-synchronization-ptp-ieee1588.md) | 🟠 深入 | `network-synchronization-ptp-ieee1588` |
| [OPC UA信息模型在IoT数据互操作中的作用](papers/opc-ua-information-model-iot.md) | 🟡 进阶 | `opc-ua-information-model-iot` |
| [OPC UA PubSub与MQTT集成方案](papers/opc-ua-pubsub-mqtt-integration.md) | 🟠 深入 | `opc-ua-pubsub-mqtt-integration` |
| [电力线通信PLC在IoT智能电网中的应用](papers/power-line-communication-plc-iot.md) | 🟡 进阶 | `power-line-communication-plc-iot` |
| [PROFINET/PROFIBUS工业IoT通信协议](papers/profinet-profibus-industrial-iot.md) | 🟡 进阶 | `profinet-profibus-industrial-iot` |
| [时间敏感网络TSN在IoT确定性通信中的标准](papers/time-sensitive-networking-tsn-iot.md) | 🟠 深入 | `time-sensitive-networking-tsn-iot` |
| [WirelessHART工业无线传感器网络](papers/wireless-hart-industrial-sensor.md) | 🟡 进阶 | `wireless-hart-industrial-sensor` |

### 九、无线物理层（信道/调制编码/天线/MIMO/RIS/光与声）与 MAC 调度（40 篇）

抽丝剥茧无线通信底层物理与介质访问控制机制：多径瑞利/莱斯衰落、FSK/OFDM/CSS 调制与 AMC、DSSS/FHSS 扩频与 FEC 编码增益、多频天线与 OTA 暗室测量、MIMO/NOMA/全双工自干扰对消、RIS 智能超表面乘性损耗边界、可见光 LiFi/水声/太赫兹/分子通信，以及 CSMA/ALOHA、占空比 MAC、TDMA 与微瓦级唤醒接收机（WuRx）。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [自适应调制编码 AMC 在 IoT 中的实现](papers/adaptive-modulation-coding-iot.md) | 🟠 深入 | `adaptive-modulation-coding-iot` |
| [室内外天线传播特性与IoT部署考量](papers/antenna-propagation-indoor-outdoor.md) | 🟡 进阶 | `antenna-propagation-indoor-outdoor` |
| [天线OTA测试与辐射性能评估](papers/antenna-testing-ota-measurement.md) | 🟠 深入 | `antenna-testing-ota-measurement` |
| [认知无线电频谱感知在IoT中的应用前景](papers/cognitive-radio-spectrum-sensing-iot.md) | 🟠 深入 | `cognitive-radio-spectrum-sensing-iot` |
| [认知无线电与动态频谱共享](papers/cognitive-radio-spectrum.md) | 🟡 进阶 | `cognitive-radio-spectrum` |
| [压缩感知在IoT数据采集中的应用](papers/compressive-sensing-iot-data.md) | 🟠 深入 | `compressive-sensing-iot-data` |
| [竞争式MAC协议CSMA/ALOHA在IoT中的应用](papers/contention-based-mac-csma-aloha.md) | 🟡 进阶 | `contention-based-mac-csma-aloha` |
| [分集技术提高IoT无线链路可靠性](papers/diversity-techniques-iot-reliability.md) | 🟠 深入 | `diversity-techniques-iot-reliability` |
| [占空比MAC协议在IoT低功耗通信中的设计](papers/duty-cycle-mac-protocol-iot.md) | 🟠 深入 | `duty-cycle-mac-protocol-iot` |
| [动态频谱接入技术：从固定车道到智能导航](papers/dynamic-spectrum-access.md) | 🟡 进阶 | `dynamic-spectrum-access` |
| [衰落与多径效应对 IoT 无线信道的影响](papers/fading-multipath-iot-channel.md) | 🟠 深入 | `fading-multipath-iot-channel` |
| [前向纠错 FEC 在 IoT 低功耗通信中的应用](papers/forward-error-correction-iot.md) | 🟠 深入 | `forward-error-correction-iot` |
| [全双工无线电在IoT中的自干扰消除](papers/full-duplex-radio-iot.md) | 🟠 深入 | `full-duplex-radio-iot` |
| [红外通信IrDA在IoT遥控中的应用与局限](papers/infrared-communication-irda-iot.md) | 🟢 入门 | `infrared-communication-irda-iot` |
| [IoT动态频谱共享与频谱数据库](papers/iot-spectrum-sharing-dynamic.md) | 🟠 深入 | `iot-spectrum-sharing-dynamic` |
| [可见光通信 LiFi 技术：用灯光传数据](papers/lifi-visible-light-communication.md) | 🟡 进阶 | `lifi-visible-light-communication` |
| [MIMO波束赋形在IoT基站中的应用](papers/mimo-beamforming-iot-base-station.md) | 🟠 深入 | `mimo-beamforming-iot-base-station` |
| [MIMO 技术在 IoT 中的应用](papers/mimo-iot-applications.md) | 🟡 进阶 | `mimo-iot-applications` |
| [IoT调制方式对比：FSK/LoRa/OFDM/CSS](papers/modulation-schemes-iot-comparison.md) | 🟡 进阶 | `modulation-schemes-iot-comparison` |
| [分子通信在生物IoT纳米网络中的前沿](papers/molecular-communication-bio-iot.md) | 🟠 深入 | `molecular-communication-bio-iot` |
| [多频段天线在IoT多模设备中的设计](papers/multi-band-antenna-iot-device.md) | 🟠 深入 | `multi-band-antenna-iot-device` |
| [网络编码在IoT吞吐量提升中的应用](papers/network-coding-iot-throughput.md) | 🟠 深入 | `network-coding-iot-throughput` |
| [NOMA 非正交多址接入技术：让更多设备"同时说话"](papers/noma-iot-access.md) | 🟡 进阶 | `noma-iot-access` |
| [非正交多址NOMA在大规模IoT中的应用](papers/non-orthogonal-multiple-access-noma.md) | 🟠 深入 | `non-orthogonal-multiple-access-noma` |
| [光无线通信OWC在IoT中的应用场景](papers/optical-wireless-communication-iot.md) | 🟠 深入 | `optical-wireless-communication-iot` |
| [物理层安全在IoT无线通信中的应用](papers/phy-layer-security-iot.md) | 🟠 深入 | `phy-layer-security-iot` |
| [无线电传播模型在IoT覆盖规划中的应用](papers/radio-propagation-model-iot.md) | 🟡 进阶 | `radio-propagation-model-iot` |
| [可重构智能表面RIS辅助IoT通信](papers/reconfigurable-intelligent-surface-iot.md) | 🟠 深入 | `reconfigurable-intelligent-surface-iot` |
| [中继协作通信在IoT覆盖扩展中的应用](papers/relay-cooperative-communication-iot.md) | 🟠 深入 | `relay-cooperative-communication-iot` |
| [中继协作通信：IoT 网络的"接力赛跑"](papers/relay-cooperative-communication.md) | 🟡 进阶 | `relay-cooperative-communication` |
| [语义通信在未来IoT中的应用前景](papers/semantic-communication-iot-future.md) | 🟠 深入 | `semantic-communication-iot-future` |
| [扩频技术DSSS/FHSS在IoT抗干扰中的应用](papers/spread-spectrum-dsss-fhss-iot.md) | 🟡 进阶 | `spread-spectrum-dsss-fhss-iot` |
| [扩频技术DSSS与FHSS在IoT抗干扰中的原理](papers/spread-spectrum-dsss-fhss.md) | 🟡 进阶 | `spread-spectrum-dsss-fhss` |
| [TDMA调度式MAC在工业IoT中的确定性通信](papers/tdma-scheduled-mac-iot.md) | 🟠 深入 | `tdma-scheduled-mac-iot` |
| [太赫兹通信在未来IoT中的潜力与挑战](papers/terahertz-communication-future-iot.md) | 🟠 深入 | `terahertz-communication-future-iot` |
| [太赫兹通信在 IoT 中的前景](papers/thz-communication-iot.md) | 🟡 进阶 | `thz-communication-iot` |
| [水下声学通信在海洋IoT中的应用](papers/underwater-acoustic-communication-iot.md) | 🟠 深入 | `underwater-acoustic-communication-iot` |
| [可见光通信LiFi在IoT室内定位中的应用](papers/visible-light-communication-lifi.md) | 🟠 深入 | `visible-light-communication-lifi` |
| [唤醒接收器在IoT MAC层中的超低功耗设计](papers/wake-up-receiver-iot-mac.md) | 🟠 深入 | `wake-up-receiver-iot-mac` |
| [无线安全干扰检测与抗干扰策略](papers/wireless-security-jamming-detection.md) | 🟠 深入 | `wireless-security-jamming-detection` |

### 十、Mesh 自组网路由、多模射频网关、频谱共存测试与选型规划（38 篇）

解决真实工程落地中的组网规模、多无线电干扰与全生命周期成本（TCO）问题：泛洪 vs 路由与 LEACH/GPSR/Wirepas 大规模自愈拓扑、Host+RCP 射频协处理器与多制式网关隔离度设计、2.4 GHz PTA 共存仲裁、SDR 原型与信道模拟器/协议分析仪排障、射频法规认证（FCC/CE/SRRC）、信息年龄（AoI）及网络覆盖规划。

| 技术卡片 | 难度 | 标识 (`id`) |
|----------|------|-------------|
| [信息年龄 AoI 在 IoT 数据新鲜度中的度量](papers/age-of-information-iot-freshness.md) | 🟠 深入 | `age-of-information-iot-freshness` |
| [AI 驱动的 IoT 网络优化与自配置](papers/ai-driven-network-optimization-iot.md) | 🟠 深入 | `ai-driven-network-optimization-iot` |
| [簇头选择LEACH协议与改进算法](papers/cluster-head-selection-leach.md) | 🟠 深入 | `cluster-head-selection-leach` |
| [IoT频谱共存管理与干扰协调](papers/coexistence-management-iot-spectrum.md) | 🟠 深入 | `coexistence-management-iot-spectrum` |
| [IoT连接技术TCO总拥有成本分析](papers/connectivity-cost-analysis-tco.md) | 🟡 进阶 | `connectivity-cost-analysis-tco` |
| [跨层设计在IoT协议栈优化中的方法](papers/cross-layer-design-iot-protocol.md) | 🟠 深入 | `cross-layer-design-iot-protocol` |
| [无线传感器网络数据聚合节能策略](papers/data-aggregation-wsn-energy.md) | 🟡 进阶 | `data-aggregation-wsn-energy` |
| [无线传感器网络能量高效路由协议](papers/energy-efficient-routing-wsn.md) | 🟠 深入 | `energy-efficient-routing-wsn` |
| [联邦学习在 IoT 通信优化中的应用](papers/federated-learning-iot-communication.md) | 🟠 深入 | `federated-learning-iot-communication` |
| [Mesh 网络泛洪与路由转发策略对比](papers/flooding-vs-routing-mesh-iot.md) | 🟡 进阶 | `flooding-vs-routing-mesh-iot` |
| [IoT无线频段法规：ISM/免许可/许可频段](papers/frequency-band-regulation-iot.md) | 🟢 入门 | `frequency-band-regulation-iot` |
| [地理路由GPSR在IoT传感器网络中的应用](papers/geographic-routing-gpsr-iot.md) | 🟠 深入 | `geographic-routing-gpsr-iot` |
| [异构网络IoT设备切换与连接选择](papers/heterogeneous-network-iot-handover.md) | 🟠 深入 | `heterogeneous-network-iot-handover` |
| [混合连接多协议IoT网关设计](papers/hybrid-connectivity-multi-protocol.md) | 🟡 进阶 | `hybrid-connectivity-multi-protocol` |
| [数字孪生在IoT连接规划中的应用](papers/iot-connectivity-digital-twin-planning.md) | 🟠 深入 | `iot-connectivity-digital-twin-planning` |
| [IoT连接技术能效对比与优化方向](papers/iot-connectivity-energy-efficiency.md) | 🟡 进阶 | `iot-connectivity-energy-efficiency` |
| [IoT连接技术端到端时延分析](papers/iot-connectivity-latency-analysis.md) | 🟡 进阶 | `iot-connectivity-latency-analysis` |
| [2024年IoT连接技术市场趋势分析](papers/iot-connectivity-market-trends-2024.md) | 🟢 入门 | `iot-connectivity-market-trends-2024` |
| [IoT连接可靠性指标与SLA定义](papers/iot-connectivity-reliability-metrics.md) | 🟡 进阶 | `iot-connectivity-reliability-metrics` |
| [IoT连接技术选型决策框架](papers/iot-connectivity-selection-framework.md) | 🟢 入门 | `iot-connectivity-selection-framework` |
| [IoT连接标准化组织与标准演进](papers/iot-connectivity-standardization-bodies.md) | 🟢 入门 | `iot-connectivity-standardization-bodies` |
| [IoT网关多协议转换设计与实现](papers/iot-gateway-multi-protocol-design.md) | 🟡 进阶 | `iot-gateway-multi-protocol-design` |
| [IoT网络规划工具与覆盖仿真](papers/iot-network-planning-tool.md) | 🟡 进阶 | `iot-network-planning-tool` |
| [IoT协议互操作性与协议转换网关](papers/iot-protocol-interoperability-gateway.md) | 🟡 进阶 | `iot-protocol-interoperability-gateway` |
| [IoT无线设备射频认证流程与测试](papers/iot-radio-certification-process.md) | 🟡 进阶 | `iot-radio-certification-process` |
| [IoT射频协处理器架构与主控分工](papers/iot-radio-coprocessor-architecture.md) | 🟡 进阶 | `iot-radio-coprocessor-architecture` |
| [Mesh网络可扩展性分析与节点容量](papers/mesh-network-scalability-analysis.md) | 🟠 深入 | `mesh-network-scalability-analysis` |
| [Mesh网络自愈路由与链路修复机制](papers/mesh-network-self-healing-routing.md) | 🟡 进阶 | `mesh-network-self-healing-routing` |
| [Mesh 自组网拓扑设计与优化](papers/mesh-networking-topology.md) | 🟡 进阶 | `mesh-networking-topology` |
| [多制式网关设计与实现：IoT 世界的"万能翻译官"](papers/multi-protocol-gateway.md) | 🟡 进阶 | `multi-protocol-gateway` |
| [多射频连接管理与无缝切换策略](papers/multi-radio-connectivity-management.md) | 🟠 深入 | `multi-radio-connectivity-management` |
| [机会路由在IoT不稳定链路中的应用](papers/opportunistic-routing-iot-network.md) | 🟠 深入 | `opportunistic-routing-iot-network` |
| [协议分析仪在无线IoT调试中的使用](papers/protocol-analyzer-wireless-debug.md) | 🟡 进阶 | `protocol-analyzer-wireless-debug` |
| [协议翻译与语义互操作在IoT中的挑战](papers/protocol-translation-semantic-interop.md) | 🟠 深入 | `protocol-translation-semantic-interop` |
| [射频干扰排查与IoT现场调试方法](papers/rf-interference-troubleshooting.md) | 🟡 进阶 | `rf-interference-troubleshooting` |
| [软件定义无线电SDR在IoT原型中的应用](papers/software-defined-radio-sdr-iot.md) | 🟡 进阶 | `software-defined-radio-sdr-iot` |
| [无线信道模拟器在IoT通信测试中的应用](papers/wireless-channel-emulator-testing.md) | 🟠 深入 | `wireless-channel-emulator-testing` |
| [Wirepas Mesh大规模IoT自组网技术](papers/wirepas-mesh-massive-iot.md) | 🟡 进阶 | `wirepas-mesh-massive-iot` |

---

## 按工程问题选读路线

- **纽扣电池短距设备、手机配件与数字车钥匙研发**：
  [短距离无线技术对比](papers/short-range-wireless-comparison.md) → [BLE功耗分析](papers/ble-power-consumption-profiling.md) → [BLE连接参数优化](papers/ble-connection-parameter-optimization.md) → [BLE数据长度扩展DLE](papers/ble-throughput-optimization-dle.md) → [星闪 vs 蓝牙 6.0](papers/sparklink-vs-ble6.md) → [UWB IEEE 802.15.4z精密测距](papers/uwb-ieee-802-15-4z-ranging.md) → [UWB FiRa数字车钥匙](papers/uwb-fira-car-digital-key.md)
- **智能家居与商业楼宇低功耗自组网（Mesh + Matter 生态）**：
  [ZigBee/Matter/Thread 演进](papers/zigbee-matter-thread.md) → [Thread协议与OpenThread概述](papers/thread-protocol-openthread-overview.md) → [Thread边界路由器设计](papers/thread-border-router-design.md) → [Matter协议架构](papers/matter-protocol-architecture.md) → [Matter设备入网调试流程](papers/matter-commissioning-flow.md) → [WiFi与BLE/Zigbee 2.4GHz共存](papers/wifi-coexistence-ble-zigbee.md)
- **公里级低功耗广域传感、表计与资产追踪（LPWAN / 蜂窝 / 无源）**：
  [LPWAN 技术全面对比](papers/lpwan-comparison.md) → [LPWAN链路预算计算](papers/link-budget-calculation-lpwan.md) → [LoRaWAN网络可扩展性](papers/lorawan-scalability.md) → [NB-IoT省电模式PSM与eDRX](papers/nbiot-power-saving-psm-edrx.md) → [5G NR RedCap IoT应用](papers/5g-nr-redcap-iot-device.md) → [RAIN RFID EPC Gen2协议](papers/rfid-rain-protocol-epc-gen2.md) → [反向散射与环境IoT](papers/backscatter-communication-ambient-iot.md)

---

## 与上下游各层的接口关系

- **向下承接 [第一层：感知与硬件](../foundation/index.md)**：射频收发器直接受制于第一层电源管理（DCDC 纹波与纽扣电池脉冲内阻压降）、PCB 净空区天线阻抗匹配（$50\ \Omega$ VSWR）、晶振频偏（ppm 级漂移直接决定连接窗口展宽与 TWR 测距误差）以及 UART/SPI 主控-射频协处理器（RCP）接口带宽。
- **向上决定 [第三层：网络协议](../network/index.md) 的设计边界**：本层空口帧长（如 802.15.4 的 $127\text{ B}$、BLE 默认 `ATT_MTU` 或 LoRa SF12 的 $51\text{ B}$）与丢包/休眠特性，直接迫使第三层采用 6LoWPAN/SCHC 报头压缩、CoAP UDP 无连接交互或 LwM2M Queue Mode。
- **横向耦合 [第六层：安全与隐私](../security/index.md)**：开放无线信道天然暴露于被动窃听、重放、窄带阻塞干扰与物理层中继放大攻击，必须结合本层跳频扩频（FHSS/DSSS）、WPA3/LE Secure Connections 密钥协商与 UWB STS 物理层距离限界协议构建纵深防线。
