---
schema_version: '1.0'
id: iot-zoo-reproducible-traffic-capture
title: IoT-Zoo：异构设备画像与可复现流量采集框架
layer: 7
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - network-traffic-anomaly-ml
  - devsecops-iot
  - edge-gateway-protocol-conversion
tags:
  - IoT Benchmark
  - Traffic Capture
  - Container
  - Reproducibility
  - Security Evaluation
target_paper:
  title: "IoT-Zoo: A Container-Based Framework for Heterogeneous IoT Device Profiles and Reproducible Traffic Capture"
  authors:
    - Vagner E. Quincozes
    - Diego Kreutz
    - Silvio E. Quincozes
  year: 2026
  doi: 10.5753/sbrc_estendido.2026.22847
  url: https://arxiv.org/abs/2606.15653v1
---
# IoT-Zoo：异构设备画像与可复现流量采集框架

训练和评测物联网异常流量入侵检测系统（IDS）、设备行为指纹分类器或边缘网关限流策略时，研究者长期卡在一个两难死结上：买几十种跨行业真实硬件搭物理测试床，不仅采购与接线维护昂贵，别人也无法在自己的服务器上复现一模一样的实验基线；而改用现有虚拟仿真测试床，许多平台虽然号称能拉起几百上千个节点，底层却只是把**两三种写死随机数的 Python 发包脚本无限克隆**（既有代表性测试床最多只覆盖约 $13$ 种设备画像）。这种“数量大但行为高度同质化”的合成流量，抹平了真实园区网里低频几字节温湿度计、多变量城市空气观测站与高码率 CCTV 监控视频流混杂交织的脉冲分布，导致在测试床上刷出 $99\%$ 准确率的机器学习 IDS 一上真实网关就大面积误报。

Vagner E. Quincozes、Diego Kreutz 与 Silvio E. Quincozes 发表在巴西计算机网络与分布式系统研讨会（*SBRC 2026 — Salão de Ferramentas*, pp. 94–104，DOI: `10.5753/sbrc_estendido.2026.22847`，获评 *Available, Functional, Sustainable, Reproducible* 全部四项开源工件徽章）的 **IoT-Zoo** 框架 [1]，正面解决的正是**设备画像异构性（Profile Diversity）与单命令可复现流量捕获**：基于 Containernet 与 Docker 封装了横跨多应用域的 **43 种真实数据驱动异构设备画像**，通过真实 **MQTT** 与 **RTSP** 协议栈重放流量并在虚拟交换机层自动生成带精确时间戳的 `.pcap` 基线数据。

---

## 1 架构与信号流：从数据集驱动画像到虚拟交换机 PCAP 捕获

IoT-Zoo 没有采用重量级全系统虚拟机（KVM/QEMU，单节点动辄吃掉数百 MB 至数 GB 内存），而是构建在 **Containernet**（Mininet 面向 Docker 容器节点的网络仿真分支 [2]）与 **Open vSwitch（OVS）** 之上。整个实验流水线的“输入 $\to$ 拓扑编排 $\to$ 协议发包 $\to$ 捕获输出”完全确定化：

```mermaid
flowchart LR
    A["真实多源传感数据集 & 视频源\n(含 Urban Observatory 等)"] --> B["43 种异构 Docker 设备画像\n(采样周期 / 载荷结构 / 协议绑定)"]
    C["场景拓扑与运行参数\n(run_experiment.py 单命令入口)"] --> D["Containernet + Open vSwitch\n隔离网络命名空间与多域交换拓扑"]
    B --> D
    D --> E["真实应用层流量交互\nMQTT Publish/Subscribe + RTSP 视频流"]
    E --> F["虚拟交换机端口自动抓包\n可复现标准 .pcap 数据集与资源日志"]
```

### 1.1 输入与核心模块拆解

1. **43 种数据集驱动设备画像（43 Heterogeneous Device Profiles）**：
    每个画像对应一个独立封装的轻量 Docker 容器角色，内部不靠纯白噪声随机凑字节，而是读取真实物联网数据集（其中核心智慧城市数据源集成了 **Urban Observatory** 的数百路真实物理传感器测量序列，涵盖空气质量监测、气象环境、水文水位、行人/交通计数等类别，并扩展覆盖智能农业、智能建筑、医疗健康、工业监测及 CCTV 视频监控等多领域场景）[1]。不同画像在以下四个维度呈现真实异构差异：
    - **传感模态与字段维度**：单标量节点（如单一温度值）vs 多变量聚合观测节点（同时打包 $\text{PM}_{2.5}$、$\text{NO}_2$、温湿度、气压 JSON/键值净荷）；
    - **上报节律（Update Rhythm）**：分钟级低占空比周期心跳、事件触发突发上报，以及连续高帧率媒体流；
    - **真实应用层协议栈**：轻量遥测统一走真实 **MQTT** 客户端与 Broker（完整经历 TCP 三次握手、`CONNECT`/`CONNACK`、`PUBLISH` QoS 交互与 `PINGREQ` 保活），视频监控节点走真实 **RTSP（Real-Time Streaming Protocol）** 音视频流传输，而非用 `iperf` 灌裸 UDP 假包；
    - **多域网络拓扑隔离**：通过 Containernet 编程定义多子网/多业务域（如市政环境域、农业传感域、安防视频域），经虚拟路由器与 Open vSwitch 互联。
2. **单命令生命周期编排与自动抓包**：
    利用 Ansible 环境初始化脚本与统一入口（`run_experiment.py`），自动按固定顺序完成：① 清理残留容器与虚拟网桥 $\to$ ② 实例化 OVS 交换机与链路拓扑 $\to$ ③ 启动 MQTT Broker / 流媒体服务端与 43 类设备容器 $\to$ ④ 在指定汇聚虚拟网卡挂载 `tcpdump` 捕获全量帧 $\to$ ⑤ 实验计时结束后优雅回收容器并输出结构化 `.pcap` 文件与容器 CPU/内存性能基线 [1]。

---

## 2 宿主机资源预算与高低速异构混合流量手算算例

许多初学者跑网络仿真时最常踩的坑是“没算宿主机内存与磁盘 I/O 账本，跑半小时把磁盘写爆或触发 Linux OOM Killer 杀容器导致 PCAP 截断失真”。我们直接基于 IoT-Zoo 论文与开源仓库公布的实测资源基线做完整定量推演 [1]：

### 2.1 论文实测资源基线锚点

- **单容器稳态内存开销**：论文对 Urban Observatory 驱动的多类遥测画像（如空气质量传感器、气象环境聚合节点等）实测表明，单个容器运行期稳态内存占用均值约为 **$48.6\text{ MiB}$**，跨运行轮次标准差仅约 **$\pm 2\text{ MiB}$**，具备高度可预测的边界；
- **官方分档硬件门限**：基础演示拓扑（Basic Demo）需 $\ge 2\text{ vCPU}$、$\ge 4\text{ GB RAM}$、$\ge 20\text{ GB}$ 磁盘；完整 43 画像多域拓扑（Full Topology）推荐 **$\ge 4\text{ vCPU}$、$\ge 8\text{ GB RAM}$、$40\text{–}50\text{ GB}$ 磁盘** [1]。

### 2.2 完整 43 画像拓扑在 8 GB 宿主机上的内存与 6 小时 PCAP 落盘账本手算

设定在一台 $4\text{ vCPU} / 8\text{ GiB}\ (8192\text{ MiB})\text{ RAM}$ 的 Linux 实验虚拟机上拉起全部 **43 个异构设备容器**（设其中 $40$ 个为不同上报频率的 MQTT 传感/聚合画像，$3$ 个为不同码率的 CCTV RTSP 视频监控画像），外加 $2$ 个服务端基础设施容器（MQTT Broker + RTSP 接收端）：

1. **宿主机内存余量核算**：
    - Ubuntu 宿主机内核、Docker 守护进程、Open vSwitch 内核模块与 `tcpdump` 抓包环形缓冲基线开销：$M_{\text{host}} \approx 1450\text{ MiB}$；
    - $40$ 个 MQTT 异构传感画像容器（按实测均值 $48.6\text{ MiB}$ 加 $2\sigma = 4.0\text{ MiB}$ 安全裕度，即 $52.6\text{ MiB}$/容器）：

        $$M_{\text{mqtt}} = 40 \times 52.6\text{ MiB} = 2104\text{ MiB}$$

    - $3$ 个 RTSP 视频流推流容器（含 FFmpeg/流媒体封装缓冲，单容器约 $140\text{ MiB}$）+ $2$ 个服务端容器（Mosquitto Broker 与流汇聚共约 $220\text{ MiB}$）：

        $$M_{\text{media+srv}} = 3 \times 140 + 220 = 640\text{ MiB}$$

    - **全拓扑峰值总内存需求**：

        $$M_{\text{total}} = 1450 + 2104 + 640 = \mathbf{4194\text{ MiB} \approx 4.10\text{ GiB}}$$

    这组数字清晰解释了为什么 $4\text{ GB}$ 内存机器只能跑缩减版 Demo（$4.10\text{ GiB}$ 已贴近触发 Swap 换页抖动红线），而升级到 **$8\text{ GB RAM}$** 后留有近 $3.9\text{ GiB}$ 页缓存（Page Cache）余量，可确保 `tcpdump` 顺序写盘零换页卡顿。

2. **高低速异构流混杂的报文比例与磁盘体积悬殊账本（连续采集 $T = 6\text{ h} = 21{,}600\text{ s}$）**：
    - **40 个 MQTT 遥测节点**：设各画像平均上报周期折合每节点每 $5\text{ s}$ 一次 `PUBLISH`（QoS 1，含应用层 JSON 净荷 $160\text{ B}$ + MQTT/TCP/IPv4/Ethernet 帧头 $68\text{ B} = 228\text{ B}$，外加 `PUBACK` 与 TCP ACK 共 $132\text{ B}$，单次上报双程总字节 $360\text{ B}$、共 $3$ 个以太网帧，加 $16\text{ B}\times 3 = 48\text{ B}$ PCAP 帧记录头为 $408\text{ B}$）：
    - 40 节点聚合包率：$\text{PPS}_{\text{mqtt}} = \frac{40}{5} \times 3 = \mathbf{24\text{ pkt/s}}$（6 小时总计 $518{,}400$ 个包）；
    - 6 小时落盘体积：$V_{\text{mqtt}} = \frac{40}{5} \times 408\text{ B/s} \times 21{,}600\text{ s} \approx 70.5\text{ MB}$。
    - **3 个 RTSP CCTV 视频节点**：每路推送 $1080\text{p}$ H.264 监控流（平均码率 $2.5\text{ Mbps}$，RTP/UDP 或 RTP/TCP 分片平均帧长 $1380\text{ B}$）：
    - 3 路视频聚合码率：$R_{\text{rtsp}} = 3 \times 2.5 = 7.5\text{ Mbps} = 937.5\text{ KB/s}$；
    - 3 路视频聚合包率：$\text{PPS}_{\text{rtsp}} \approx \frac{937{,}500}{1380} \approx \mathbf{679\text{ pkt/s}}$（6 小时总计约 $1.467\times 10^7$ 个包）；
    - 6 小时落盘体积（含 PCAP 记录头）：$V_{\text{rtsp}} \approx 0.95\text{ MB/s} \times 21{,}600\text{ s} \approx \mathbf{20.52\text{ GB}}$！

**工程洞察**：看清这组 **$70.5\text{ MB}$ vs $20.52\text{ GB}$** 的极端反差，就抓住了异构 IoT 网络流量评测的真问题——在真实园区交换机镜像口上，3 台摄像头吃掉了 **$99.6\%$ 的字节量**和 **$96.6\%$ 的数据包数**，而 40 个关键传感器（如水压、烟雾、门禁）的流量在字节占比中不到 **$0.4\%$**！如果 IDS 或流采集器只按全局包采样（如 1:100 随机抽样 NetFlow），低频 MQTT 传感器的异常篡改或慢速扫描包会被大象级 RTSP 视频流彻底淹没漏检；这正是 IoT-Zoo 坚持在同一套拓扑内同时混合 MQTT 传感器与 RTSP 视频画像的核心评测价值，也印证了官方要求预留 $40\text{–}50\text{ GB}$ 磁盘空间的物理原因。

---

## 3 与同类 IoT 仿真测试床的定位对比

| 评估维度 | 传统同质化脚本仿真（如纯 Mininet + `iperf`） | 全系统固件仿真（QEMU / 真实固件模拟） | **IoT-Zoo（Containernet + 数据集驱动画像）** [1] |
| :--- | :--- | :--- | :--- |
| **设备画像多样性** | 极低（常为 $1\text{–}5$ 种合成流量模板克隆） | 受限于可成功脱机引导的固件镜像数量（通常 $\le 13$ 种） | **43 种跨领域异构设备画像**（目前公开对比测试床中最高） |
| **应用层协议真实性** | 伪造包长/间隔，无真实协议握手状态机 | 完整嵌入式协议栈 | 真实 **MQTT** 与 **RTSP** 应用层载荷及会话状态机 |
| **单节点内存成本** | $< 15\text{ MiB}$（进程级） | $256\text{ MiB}\text{–}1\text{ GiB}$（独立客户机内核） | 约 **$48.6\text{ MiB}$**（遥测类容器稳态均值），单机 $8\text{ GB}$ 可跑全拓扑 |
| **实验复现门槛** | 依赖手工脚本拼接 | 固件提取与外设桩（Stub）移植极难 | 单命令部署 + 自动输出标准 `.pcap`，获 SBRC 全部 4 项可复现徽章 |

---

## 4 容器化流量仿真不可越界的四条失效边界

把 IoT-Zoo 生成的 `.pcap` 用于安全论文或网关压测时，必须清醒认识 **Docker 容器共享 Linux 内核**带来的物理保真度边界，绝不能用容器仿真去验证它天生模拟不了的底层特征：

1. **L3/L4 OS 协议栈指纹同质化（严禁用于底层 TCP/IP 栈指纹识别评测）**：
    真实智能家居里，ESP32 跑的是轻量 `lwIP` 协议栈，老旧摄像头跑的是裁剪版 Linux 2.6/3.x，工业网关跑的是 VxWorks 或 Zephyr——它们的 TCP 初始窗口大小、TCP Options 排列顺序、IP ID 递增规律与默认 TTL 千差万别。而在 IoT-Zoo 中，全部 43 个 Docker 容器**共享同一台宿主机 Linux 内核的网络协议栈**！所有容器发出的 TCP `SYN` 包在传输层协议栈指纹上完全一致。因此，IoT-Zoo 适合评测**应用层载荷/流统计级（Flow-level / Payload-level）IDS 与异常检测**，绝不能用来训练或宣称验证了“基于 TCP/IP 协议栈指纹的嵌入式 OS 识别算法”。
2. **缺失 L1/L2 无线空口物理损伤（无 CSMA 退避、无隐藏终端、无多径丢包）**：
    Containernet 默认通过 Linux 内核虚拟以太网卡对（`veth pair`）连接 OVS 虚拟交换机，底层等效于零误码、微秒级延迟的有线全双工内存拷贝。真实 Wi-Fi、Zigbee 或 LoRa 窄带无线网络中的信噪比骤降、半双工信道争用退避抖动与突发连串丢包不会自动出现；研究者若需测试弱网重传风暴，必须在 Containernet 的 `TCLink` 配置中显式挂载 Linux `tc netem`（注入带宽上限、威布尔/帕累托延迟抖动与 Gilbert-Elliott 突发丢包状态机）。
3. **缺失硬件石英晶振个体时钟偏斜（Clock Skew）**：
    真实物联网安全研究常利用每块电路板晶振独有的微秒级热频偏斜率（如 $+14\text{ ppm}$ vs $-8\text{ ppm}$ 的 TCP 时间戳斜率）做物理设备防伪指纹；而同一宿主机上的全部容器读取同一个内核单调时钟（`CLOCK_MONOTONIC`），时钟偏斜恒为零。
4. **宿主机 CPU 争用造成的报文到达间隔（IAT）污染边界**：
    如果在仅 $2\text{ vCPU}$ 的超售云主机上强行塞入上百个高帧率 RTSP 转码容器，Linux CFS 调度器的时间片排队会把原本均匀的 $20\text{ ms}$ 视频帧间隔扭曲成“停顿 $80\text{ ms}$ 后瞬间连喷 $4$ 帧”的伪突发特征。实验有效性的硬校验准则是：抓包全程必须同步监控宿主机 CPU 负载与 OVS `drop` 计数，确保单核峰值利用率 $< 75\%$ 且抓包内核缓冲区 `packets dropped by kernel == 0`，该轮 `.pcap` 才具备可采信的时序基线价值。

---

## 参考文献

[1] V. E. Quincozes, D. Kreutz, and S. E. Quincozes, "IoT-Zoo: A Container-Based Framework for Heterogeneous IoT Device Profiles and Reproducible Traffic Capture," in *Anais Estendidos do XLIV Simpósio Brasileiro de Redes de Computadores e Sistemas Distribuídos (SBRC 2026 — Salão de Ferramentas)*, Praia do Forte, Brazil, May 2026, pp. 94–104, doi: 10.5753/sbrc_estendido.2026.22847. (Preprint: arXiv:2606.15653).
[2] M. Peuster, H. Karl, and S. van Rossem, "MeDICINE: Rapid Prototyping of Production-Ready Network Services in Multi-PoP Environments," in *Proc. IEEE Conference on Network Function Virtualization and Software Defined Networks (NFV-SDN)*, Palo Alto, CA, USA, Nov. 2016, pp. 148–153. (Containernet foundational paper).
[3] X. Saez-de-Camara, J. L. Flores, C. Arellano, A. Urbieta, and U. Zurutuza, "Gotham Testbed: A Reproducible IoT Testbed for Security Experiments and Dataset Generation," *IEEE Transactions on Dependable and Secure Computing*, vol. 21, no. 1, pp. 186–203, Jan.–Feb. 2024.
[4] P. James, R. J. Dawson, N. Harris, and J. Jonczyk, "The Newcastle Urban Observatory: Engineering a Real-Time Sensor Network for City-Scale Observability," *Proceedings of the Institution of Civil Engineers - Smart Infrastructure and Construction*, 2022.
