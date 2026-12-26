# 学习路线图：按系统依赖与工程目标选读

物联网横跨模拟电路、嵌入式软件、无线通信、网络协议、分布式边缘系统、端侧机器学习与硬件安全。脱离上下游约束单看一个名词，很容易陷入“背完参数表却不会做系统折中”的困境。

本页先给出**八层之间的真实输入/输出接口与物理量级约束**，再按五个不同技术方向提供可直接跟读的专题路径。

---

## 一、八层系统的输入输出与硬约束总表

读任何一层的专题或论文时，先看它在下面这张表里吃进什么、吐出什么、受哪项物理预算限制：

| 层级 | 核心转换（输入 → 输出） | 关键工程指标与典型量级 | 向下依赖 / 向上暴露 | 全量目录 |
| --- | --- | --- | --- | --- |
| **[L1 感知与硬件](foundation/index.md)** | 温度/振动/光/气体等连续物理量 → 抗混叠调理 → ADC 离散数字采样流 | 信号幅度 $\mu\text{V–mV}$；ADC $12\text{–}24\text{ bit}$；MCU RAM 数十 $\text{KB}$、休眠电流 $\mu\text{A}$ 级 | 决定采样信噪比、本地可用内存与整机电池寿命上限 | [275 篇目录](foundation/catalog.md) |
| **[L2 无线接入](connectivity/index.md)** | 基带比特帧 → 信道编码与射频调制波形 → 无线信道解调恢复帧 | 接收灵敏度 $-90\text{ 至 }-148\text{ dBm}$；距离 $1\text{ m–}15\text{ km}$（卫星达千公里）；空口速率 $300\text{ bps–Gbps}$ | 受 L1 天线尺寸与电池峰值电流约束；决定 L3 最大帧长（MTU）、丢包率与唤醒时延 | [219 篇目录](connectivity/catalog.md) |
| **[L3 网络协议](network/index.md)** | 单跳链路帧 → 压缩寻址、多跳路由、可靠/实时端到端应用报文 | 6LoWPAN 压缩头 $2\text{–}7\text{ B}$；MQTT/CoAP 最小头 $2\text{–}4\text{ B}$；TSN 同步抖动 $<\mu\text{s}$、控制周期 $\le 1\text{ ms}$ | 在 L2 受限 MTU 与高丢包上维持连接语义；向 L4/L5 提供消息订阅与确定性时延管道 | [29 篇目录](network/catalog.md) |
| **[L4 计算平台](computing/index.md)** | 多源设备报文与本地任务 → 实时调度、沙箱隔离与端-边-云卸载执行 | RTOS/PREEMPT_RT 中断延迟 $\mu\text{s}$ 级；Wasm 冷启动 $<1\text{ ms}$；边缘网关功耗 $5\text{–}50\text{ W}$ | 依托 L3 网络状态做断网自治与任务迁移；为 L5 模型推理提供内存与异构算力（CPU/GPU/NPU）调度 | [29 篇目录](computing/catalog.md) |
| **[L5 边缘智能](intelligence/index.md)** | 高维时序/视觉/多模态张量 → 压缩/分割/协同推理或分布式训练更新 | INT8/INT4 量化压缩 $4\text{–}8\times$；MCU 侧模型 $<256\text{ KB}$；边缘多机协作跑 $7\text{B–}13\text{B}$ 模型 | 受 L1/L4 内存带宽与 L2/L3 上行带宽共同夹击；把高维原始数据浓缩为低带宽结构化决策 | [42 篇目录](intelligence/catalog.md) |
| **[L6 安全与隐私](security/index.md)** | 暴露的硬件、固件、链路与模型梯度 → 可验证身份、机密执行与隐私保护输出 | SRAM PUF 唯一性汉明距离 $\approx 50\%$；轻量密码 ASCON 低门数开销；差分隐私预算 $(\epsilon, \delta)$ | 横切 L1（硬件根信任）→ L3（DTLS/零信任）→ L5（防梯度泄露与对抗攻击） | [36 篇目录](security/catalog.md) |
| **[L7 综合应用](applications/index.md)** | 行业现场物理过程 → 感知-传输-边缘决策-执行机构闭环系统 | V2X 协同感知端到端数十 $\text{ms}$；工业振动采样 $1\text{–}50\text{ kHz}$；电网/智能电表生命周期 $10\text{–}15\text{ 年}$ | 综合调用 L1–L6 并给出真实的可靠性、合规与停机经济账（ROI） | [34 篇目录](applications/catalog.md) |
| **[L8 前沿方向](frontier/index.md)** | 传统通感分离与电池供电瓶颈 → 通感一体、智能反射环境与微瓦无源智能 | mmWave ISAC 测距分辨率 $\Delta r = c/(2B)$（厘米级）；Ambient IoT 微瓦级能量采集与反向散射 | 重塑下一代 L1/L2 物理层极限与 L4/L5 边缘原生智能范式 | [33 篇目录](frontier/catalog.md) |

---

## 二、五条问题驱动的专题路线

根据你当前的背景和目标，任选一条主线切入：

### 路线 A：嵌入式传感、模拟前端与低功耗系统开发
**适合人群**：做传感器节点板卡、MCU 固件、低功耗电源或端侧信号采集的工程师与学生。  
**主线逻辑**：先把模拟信号无失真送进 ADC → 再搞清 MCU 内核、总线与 RTOS 并发 → 最后算清微安级休眠功耗与片上轻量推理。

1. **模拟信号传输与调理**：[4–20mA 电流环在工业 IoT 中的信号传输](foundation/papers/4-20ma-current-loop-industrial.md) → [有源滤波器 Butterworth 与 Chebyshev 拓扑对比](foundation/papers/active-filter-butterworth-chebyshev.md)（弄清为什么工业长线用电流不用电压、抗混叠滤波阶数与建立时间怎么取舍）。
2. **传感器物理机理与误差源**：[MEMS 传感器技术综述](foundation/papers/mems-sensors-survey.md) → [IMU 惯性导航与姿态解算](foundation/papers/imu-inertial-navigation.md) → [多传感器融合方法](foundation/papers/multi-sensor-fusion.md)（掌握零偏稳定性、噪声密度与温漂标定）。
3. **MCU 平台与车载/工业现场总线**：[ESP32 物联网开发平台分析](foundation/papers/esp32-iot-prototyping.md) → [RISC-V 在物联网中的应用](foundation/papers/risc-v-iot.md) → [CAN/LIN 总线在物联网中的应用](foundation/papers/can-lin-bus-iot.md)。
4. **实时操作系统调度**：[IoT 实时操作系统对比：FreeRTOS vs Zephyr vs LiteOS vs TinyOS](foundation/papers/rtos-comparison.md)（对比抢占式调度、中断延迟、设备树构建与 Flash/RAM 占用）。
5. **电池预算与微瓦能量收集**：[物联网低功耗设计模式](foundation/papers/low-power-design-patterns.md) → [电池管理系统 BMS](foundation/papers/battery-management-bms.md) → [IoT 能量收集技术](foundation/papers/energy-harvesting-iot.md)（计算占空比平均电流与间歇计算检查点开销）。
6. **在 KB 级内存上跑模型**：[TinyML：在微控制器上部署机器学习](foundation/papers/tinyml-mcu-deployment.md) → [边缘 AI 加速器对比](foundation/papers/edge-tpu-benchmark.md)。

---

### 路线 B：无线空口、链路预算与高精度无线定位
**适合人群**：关注无线通信选型、射频链路预算、LPWAN 大规模接入、室内/车用定位及 5G/6G 物联网演进的读者。  
**主线逻辑**：从近距高速/低时延空口 → 远距超窄带/扩频链路预算 → 5G 裁剪与卫星覆盖 → 零功耗反向散射与通感一体。

1. **短距无线与局域 Mesh**：[星闪 (SparkLink) vs 蓝牙 6.0](connectivity/papers/sparklink-vs-ble6.md) → [ZigBee / Matter / Thread 智能家居协议演进](connectivity/papers/zigbee-matter-thread.md) → [Mesh 网络拓扑对比](connectivity/papers/mesh-networking-topology.md)。
2. **高精度飞行时间与相位测距**：[UWB 超宽带高精度定位技术](connectivity/papers/uwb-positioning.md) → [室内定位技术综述](applications/papers/indoor-positioning-survey.md)（算清双向测距 TWR 时钟漂移抵消、TDoA 同步要求与多径非视距误差）。
3. **低功耗广域网（LPWAN）链路预算与容量极限**：[LPWAN 技术全面对比](connectivity/papers/lpwan-comparison.md) → [LoRaWAN 网络可扩展性](connectivity/papers/lorawan-scalability.md) → [NB-IoT 规模部署](connectivity/papers/nb-iot-deployment.md) → [NB-IoT 覆盖增强重复传输机制](connectivity/papers/nbiot-coverage-enhancement-repetition.md)（理解扩频因子正交性、ALOHA 碰撞瓶颈与 $10\log_{10}N$ 重复合并增益饱和）。
4. **Wi-Fi 演进、5G RedCap 与空天地连接**：[Wi-Fi HaLow (802.11ah)](connectivity/papers/wifi-halow-802-11ah.md) → [Wi-Fi 7 对物联网接入的适用性](connectivity/papers/wifi7-iot.md) → [5G RedCap](connectivity/papers/5g-redcap-iot.md) → [卫星物联网：天地一体连接](connectivity/papers/satellite-iot.md)。
5. **无源通信与 6G 物理层前沿**：[反向散射通信](connectivity/papers/backscatter-communication.md) → [无源环境物联网 Ambient IoT](frontier/papers/ambient-iot-zero-energy.md) → [RIS 智能超表面](frontier/papers/ris-intelligent-surface.md) → [6G 通感一体化 ISAC](frontier/papers/6g-isac-iot.md)。

---

### 路线 C：受限网络协议栈与工业确定性通信
**适合人群**：开发物联网通信中间件、边缘协议转换网关、车内/工业实时以太网及弱网传输协议的读者。  
**主线逻辑**：先把 IP 压进百字节无线帧 → 再对比发布/订阅与请求/响应应用协议 → 最后攻克亚微秒时钟同步与有界延迟调度。

1. **受限设备 IP 化与低功耗路由**：[IPv6 / 6LoWPAN / RPL 协议栈](network/papers/ipv6-6lowpan-rpl.md) → [AI 驱动的无线传感网路由优化](network/papers/wsn-routing-drl.md)（掌握 IPHC 报头压缩、分片重组与 DODAG 路由拓扑维护）。
2. **应用层通信语义与报文开销**：[IoT 应用层协议全面对比](network/papers/iot-app-protocols.md) → [MQTT 5.0 深度解析](network/papers/mqtt5-deep-dive.md) → [CoAP 与 LwM2M](network/papers/coap-lwm2m-constrained.md) → [DDS 数据分发服务](network/papers/dds-data-distribution.md)。
3. **移动弱网传输与安全握手**：[QUIC 协议在 IoT 中的适用性](network/papers/quic-iot-applicability.md) → [DTLS 与 TLS 1.3 在 IoT 中的对比](network/papers/dtls-tls13-comparison.md)（分析 TCP 队头阻塞、0-RTT 恢复与受限链路握手放大攻击防护）。
4. **精密时间同步与工业确定性网络**：[精密时间同步协议：从 NTP 到 IEEE 1588 PTP](network/papers/time-sync-ptp.md) → [TSN/DetNet 确定性网络](network/papers/tsn-detnet-industrial.md) → [OPC UA over TSN 工业互联融合](network/papers/opc-ua-tsn-industrial.md) → [边缘网关协议转换架构](network/papers/edge-gateway-protocol-conversion.md)。
5. **可编程与新型网络架构**：[软件定义网络 SDN-IoT](network/papers/sdn-iot-networking.md) → [5G 网络切片与物联网](network/papers/network-slicing-iot.md) → [命名数据网络 NDN-IoT](network/papers/named-data-networking-iot.md)。

---

### 路线 D：边缘计算运行时与端边协同 AI 系统
**适合人群**：从事边缘基础设施、容器/Wasm 轻量运行时、模型压缩部署、端边协同大模型推理与联邦学习的研究者和工程师。  
**主线逻辑**：先搭好边缘实时内核与编排底座 → 算清任务卸载的时延-能耗账 → 再用压缩、切分与流水线并行把大模型落到端边集群。

1. **云-边-端计算架构与卸载优化**：[边缘计算与物联网综述](computing/papers/edge-computing-survey.md) → [MEC 与 5G 深度融合](computing/papers/mec-5g-integration.md) → [深度强化学习驱动的计算卸载](computing/papers/task-offloading-drl.md) → [异构边缘资源管理](computing/papers/resource-management-heterogeneous.md)。
2. **边缘内核、轻量沙箱与云边编排**：[实时 Linux PREEMPT_RT](computing/papers/realtime-linux-preempt-rt.md) → [eBPF/XDP 高性能数据面](computing/papers/ebpf-xdp-dataplane.md) → [WebAssembly 边缘沙箱](computing/papers/wasm-edge-sandbox.md) → [Serverless 边缘计算](computing/papers/serverless-edge.md) → [KubeEdge vs OpenYurt vs K3s](computing/papers/kubeedge-openyurt-comparison.md)。
3. **端侧模型压缩与轻量化设计**：[边缘 AI 模型压缩技术全景](intelligence/papers/model-compression-edge.md) → [LLM 量化：GPTQ 与 AWQ](intelligence/papers/llm-quantization-gptq-awq.md) → [知识蒸馏在边缘部署的应用](intelligence/papers/knowledge-distillation-edge.md) → [NAS 自动化边缘模型设计](intelligence/papers/nas-edge-models.md)。
4. **端边分割计算与多设备协作推理**：[分割计算：DNN 端-边最优切分](intelligence/papers/split-computing.md) → [协作推理系统全景](intelligence/papers/collaborative-inference-survey.md) → [Jupiter：边缘设备协作 LLM 推理](intelligence/papers/jupiter.md) → [边缘视频分析系统](intelligence/papers/edge-ai-video-analytics.md)。
5. **分布式与持续学习**：[联邦学习与物联网](intelligence/papers/federated-learning-iot.md) → [设备端在线训练](intelligence/papers/on-device-training.md) → [边缘持续学习](intelligence/papers/continual-learning-edge.md)。

---

### 路线 E：物联网全栈安全、固件防护与隐私计算
**适合人群**：关注硬件信任根、嵌入式固件攻防、车联网/工控安全及隐私保护机器学习的读者。  
**主线逻辑**：从芯片物理硅指纹与启动链出发 → 保护运行时内存与固件升级 → 构建网络零信任与入侵检测 → 守住数据与模型隐私。

1. **全栈攻击面建模**：[IoT 安全系统性综述](security/papers/iot-security-systematic-review.md) → [侧信道攻击与防御](security/papers/side-channel-attack-defense.md)。
2. **芯片身份、安全启动与固件安全**：[PUF 物理不可克隆函数设备认证](security/papers/puf-device-authentication.md) → [安全启动与硬件信任根](security/papers/secure-boot-root-of-trust.md) → [IoT 固件安全分析](security/papers/firmware-security.md) → [OTA 安全固件更新](security/papers/ota-secure-update.md)。
3. **机密计算与网络零信任**：[TEE 与边缘计算安全](security/papers/tee-edge-computing.md) → [零信任架构与 IoT](security/papers/zero-trust-iot.md) → [工业控制系统协议安全](security/papers/ics-protocol-security.md) → [V2X 车联网安全](security/papers/v2x-security.md)。
4. **智能入侵检测与 AI 攻防**：[边缘入侵检测系统](security/papers/intrusion-detection-edge.md) → [边缘 AI 对抗攻击与防御](security/papers/adversarial-attacks-edge-ai.md)。
5. **数据隐私与抗量子演进**：[差分隐私在 IoT 中的应用](security/papers/differential-privacy-iot.md) → [联邦学习隐私保护](security/papers/federated-learning-privacy.md) → [后量子密码在 IoT 中的迁移](security/papers/post-quantum-crypto-iot.md)。

---

## 三、想看行业完整落地案例？

读完单层机制后，推荐进入 **[Layer 7 综合应用](applications/index.md)** 对照真实行业的跨层系统设计：

- **工业制造**：[工业 IoT 预测性维护](applications/papers/iiot-predictive-maintenance.md) · [数字孪生与工业 IoT](applications/papers/digital-twin-iiot.md)
- **智能交通**：[V2X 与自动驾驶边缘计算](applications/papers/v2x-autonomous-driving.md) · [无人机 IoT 巡检系统](applications/papers/drone-iot-inspection.md)
- **能源与基础设施**：[智能电网边缘计算](applications/papers/smart-grid-edge.md) · [智慧建筑 HVAC 能耗优化](applications/papers/smart-building-hvac.md) · [智慧农业物联网](applications/papers/smart-agriculture-iot.md)
- **医疗与民生**：[IoMT 实时健康监测](applications/papers/iomt-health-monitoring.md) · [冷链物流全程溯源](applications/papers/cold-chain-traceability.md)
