---
template: home.html
title: 物联网全栈技术学习站
description: 从传感器物理信号、无线空口、网络协议到边缘计算、端侧智能与全栈安全的八层物联网技术学习站。
---

<section class="iot-hero" aria-labelledby="iot-title">
  <div class="iot-hero__copy">
    <p class="iot-hero__eyebrow">8-LAYER FULL-STACK IOT ENGINEERING</p>
    <h1 id="iot-title">从物理信号到端边智能，按八层依赖读懂物联网。</h1>
    <p class="iot-hero__lead">
      物联网不是“传感器加个 Wi-Fi 模块”：微伏级模拟物理量怎么抗干扰采样（L1），几十毫瓦射频怎么穿透混凝土墙或传出十公里（L2），几十 KB 内存怎么在丢包链路上可靠组网（L3），MCU、实时网关与云端怎么切分算力和功耗预算（L4–L5），暴露在现场的设备又怎么防物理提取与协议劫持（L6）。本站将 697 篇技术专题与论文精读按上下游信号流组织为八层，先算清跨层工程账，再进入具体协议与硬件细节。
    </p>
    <div class="iot-hero__actions">
      <a class="jx-action" href="roadmap/">按问题选学习路线</a>
      <a class="jx-action jx-action--secondary" href="foundation/">从 L1 感知与硬件开始</a>
      <a class="jx-action jx-action--secondary" href="tags/">按技术标签检索</a>
    </div>
    <p class="iot-hero__note"><strong>怎么查最快：</strong>第一次建立全栈概念请看下方<strong>一条真实信号链的八层账本</strong>；带着具体选型或论文问题来，直接点右侧对应层或查下方<strong>按工程问题快速定位表</strong>。</p>
  </div>

  <aside class="iot-stack-lab" aria-labelledby="stack-lab-title">
    <header class="iot-stack-lab__head">
      <div><span>SIGNAL &amp; SYSTEM STACK</span><strong id="stack-lab-title">自底向上（L1 → L8）看清输入输出边界</strong></div>
      <span>697 TOPICS</span>
    </header>
    <ol class="iot-stack-map">
      <li><a href="frontier/"><span class="iot-stack-map__id">L8</span><strong>前沿方向</strong><small>6G 通感一体 ISAC · RIS 超表面 · 无源 Ambient IoT</small><em>33 篇</em></a></li>
      <li><a href="applications/"><span class="iot-stack-map__id">L7</span><strong>综合应用</strong><small>工业预测维护 · V2X 车路协同 · 智能电网 · 医疗监测</small><em>34 篇</em></a></li>
      <li><a href="security/"><span class="iot-stack-map__id">L6</span><strong>安全与隐私</strong><small>SRAM PUF · TrustZone/TEE · 轻量密码 · 固件与入侵防护</small><em>36 篇</em></a></li>
      <li><a href="intelligence/"><span class="iot-stack-map__id">L5</span><strong>边缘智能</strong><small>INT8/INT4 量化 · 端边分割推理 · 联邦学习 · 多机协同 LLM</small><em>42 篇</em></a></li>
      <li><a href="computing/"><span class="iot-stack-map__id">L4</span><strong>计算平台</strong><small>PREEMPT_RT · KubeEdge · Wasm 沙箱 · eBPF · 任务卸载</small><em>29 篇</em></a></li>
      <li><a href="network/"><span class="iot-stack-map__id">L3</span><strong>网络协议</strong><small>6LoWPAN/RPL · MQTT 5.0 · CoAP/LwM2M · TSN 确定性网络</small><em>29 篇</em></a></li>
      <li><a href="connectivity/"><span class="iot-stack-map__id">L2</span><strong>无线接入</strong><small>BLE/星闪/UWB · Wi-Fi HaLow · LoRaWAN · NB-IoT/RedCap</small><em>219 篇</em></a></li>
      <li><a href="foundation/"><span class="iot-stack-map__id">L1</span><strong>感知与硬件</strong><small>传感器机理 · 模拟调理与 ADC · MCU/RTOS · 电池与能量收集</small><em>275 篇</em></a></li>
    </ol>
    <div class="iot-stack-lab__legend">
      <span>每层均含《概览导读》与《全部目录（catalog）》两个入口</span>
      <a href="roadmap/">查看五条专题路线 →</a>
    </div>
  </aside>
</section>

<div class="iot-prose" markdown>

## 为什么要按八层依赖来学？算一笔真实的端到云工程账

单看某一篇协议或算法很容易掉进局部最优。拿一个最典型的**工厂电机轴承振动监测节点**走一遍全栈，就能看清每一层是怎么卡住下一层的：

1. **L1 感知与硬件（物理量 → 数字采样流）**：轴承外圈早期裂纹的冲击谐波分布在数千赫兹。压电或宽带 MEMS 加速度计输出毫伏级模拟信号，先经有源抗混叠低通滤波器（如截止频率 $f_c = 10\text{ kHz}$）压住高频混叠噪声，再由 16-bit ADC 按采样率 $f_s = 25.6\text{ kHz}$ 经 DMA 双缓冲连续采集——**单通道原始数据率高达 $25600 \times 16 = 409.6\text{ kbps}$（每天约 $4.42\text{ GB}$）**。如果节点靠锂亚电池供电且要求续航 3 年，整机平均电流必须压在百微安量级，根本不可能全天候常开采集。
2. **L2 无线接入（比特流 → 无线电磁波）**：假如不加计算，直接把 $409.6\text{ kbps}$ 原始波形塞进 LoRaWAN（SF12 空口速率仅约 $293\text{ bps}$，且 Sub-GHz 免许可频段常受 $1\%$ 占空比限制），**连千分之一的原始数据都发不出去**；哪怕换成 BLE 5（2 Mbps PHY 实测有效吞吐约 $1.3\text{ Mbps}$），持续开射频（$10\text{–}20\text{ mA}$）也会在几天内榨干纽扣电池。无线制式的链路预算（如 NB-IoT 的 $164\text{ dB}$ 最大耦合损耗 vs 车间近距 Wi-Fi 6 / BLE）直接锁死了允许上传的数据体积与唤醒周期。
3. **L3 网络协议（链路帧 → 端到端可靠报文）**：受限无线链路（如 IEEE 802.15.4 物理帧最大 $127\text{ B}$）连标准 $40\text{ B}$ IPv6 报头都嫌奢侈，必须用 6LoWPAN 把报头压到 $2\text{–}7\text{ B}$；应用层在弱网低功耗下选 CoAP（4 字节 UDP 头）或 MQTT 5.0（2 字节最小固定头 + 2 字节主题别名）；若进入产线运动控制闭环（抖动要求 $<10\text{ }\mu\text{s}$），普通以太网排队尾部延迟会失控，必须切到 IEEE 802.1AS 时间同步 + 802.1Qbv 时间感知整形（TSN）。
4. **L4 计算平台 & L5 边缘智能（原始采样 → 本地特征/决策）**：既然带宽和电池都不允许传原始波形，就必须把算力前移。在 Cortex-M4F MCU（256 KB SRAM）上定时唤醒采一段 2048 点窗口，原地做加窗 FFT / Hilbert 包络解调或运行 INT8 量化的轻量 1D-CNN，只提取轴承特征故障频率（BPFO/BPFI）、RMS 与峭度指标——**把每秒 $51.2\text{ KB}$ 波形压缩成不到 $64\text{ B}$ 的诊断帧，上行通信量骤降近 1000 倍**，异常告警延迟压进 $10\text{ ms}$ 内；多台设备协同或大模型推理则进一步上移至车间边缘网关集群（KubeEdge / Wasm / 流水线并行推理）。
5. **L6 安全与隐私（横切全栈的信任根）**：节点散落在开放车间甚至野外，Flash 明文存密钥极易被探针提取克隆。硬件层需用 SRAM PUF（物理不可克隆函数）加模糊提取器现场恢复根密钥，启动层靠安全启动链验签固件防篡改，传输层在几十 KB 内存预算内选 DTLS 1.3 或 NIST 轻量认证加密标准 ASCON，防止攻击者伪造急停或故障报文。
6. **L7 综合应用 & L8 前沿演进**：前六层的选型折中最终在 L7 汇成行业系统（工业预测维护、V2X 车路协同、智能电网差动保护、可穿戴医疗监测），并在 L8 向无电池环境能量采集（3GPP Ambient IoT）、智能超表面（RIS）与 6G 通感一体化演进。

```mermaid
flowchart LR
    L1["L1 感知与硬件<br/>模拟调理 · ADC · MCU/RTOS"] --> L2["L2 无线接入<br/>链路预算 · 短距/LPWAN/5G"]
    L2 --> L3["L3 网络协议<br/>6LoWPAN · MQTT/CoAP · TSN"]
    L3 --> L4["L4 计算平台<br/>实时内核 · 容器/Wasm · 卸载"]
    L4 --> L5["L5 边缘智能<br/>量化蒸馏 · 分割/协同推理 · FL"]
    L5 --> L7["L7 综合应用<br/>IIoT · V2X · 智能电网 · IoMT"]
    L6["L6 安全与隐私（全栈横切）<br/>PUF/TEE · 安全启动 · 轻量加密 · DP"] -.-> L1
    L6 -.-> L3
    L6 -.-> L5
    L6 --> L7
    L2 -.-> L8["L8 前沿方向<br/>6G ISAC · RIS · Ambient IoT"]
    L5 -.-> L8
```

</div>

<section class="iot-layers" aria-labelledby="layers-heading">
  <div class="iot-layers__header">
    <p class="iot-hero__eyebrow">EIGHT TECHNICAL LAYERS</p>
    <h2 id="layers-heading">八层技术模块与覆盖范围</h2>
    <p>点击任意层进入本层技术导读与子方向地图；若已知目标关键词，也可直接查看每层的完整条目目录。</p>
  </div>
  <div class="iot-layers__grid">
    <a class="iot-layer-card" href="foundation/">
      <p class="iot-layer-card__eyebrow">Layer 1 · 275 篇</p>
      <h3>感知与硬件</h3>
      <p class="iot-layer-card__desc">MEMS/光学/气体/声学传感器物理机理，仪表放大、有源滤波与 ADC 误差预算，ARM Cortex-M / RISC-V / ESP32 架构、RTOS 实时调度、LDO/DC-DC 与微安级低功耗电源设计。</p>
      <span class="iot-layer-card__meta">foundation/ · 模拟前端 / MCU / RTOS / 能量收集</span>
    </a>
    <a class="iot-layer-card" href="connectivity/">
      <p class="iot-layer-card__eyebrow">Layer 2 · 219 篇</p>
      <h3>无线接入</h3>
      <p class="iot-layer-card__desc">BLE 6.0 信道探测、星闪、Wi-Fi 7/HaLow、ZigBee/Thread/Matter、UWB 飞行时间测距，LoRa CSS 扩频与 NB-IoT 164 dB 覆盖增强，5G RedCap、NTN 卫星物联网与反向散射通信。</p>
      <span class="iot-layer-card__meta">connectivity/ · 空口调制 / 链路预算 / MAC 接入</span>
    </a>
    <a class="iot-layer-card" href="network/">
      <p class="iot-layer-card__eyebrow">Layer 3 · 29 篇</p>
      <h3>网络协议</h3>
      <p class="iot-layer-card__desc">IPv6/6LoWPAN 报头压缩与 RPL 低功耗路由，MQTT 5.0、CoAP/LwM2M、DDS、OPC UA 报文机制，QUIC 弱网传输，以及 IEEE 1588 PTP 时钟同步与 TSN/DetNet 确定性有界时延网络。</p>
      <span class="iot-layer-card__meta">network/ · 受限路由 / 发布订阅 / 确定性时延</span>
    </a>
    <a class="iot-layer-card" href="computing/">
      <p class="iot-layer-card__eyebrow">Layer 4 · 29 篇</p>
      <h3>计算平台</h3>
      <p class="iot-layer-card__desc">云-边-端多层算力切分与 ETSI MEC 架构，PREEMPT_RT 实时 Linux、eBPF/XDP 数据面、WebAssembly/Unikernel 轻量沙箱，KubeEdge/OpenYurt/EdgeX 离线编排与任务卸载优化。</p>
      <span class="iot-layer-card__meta">computing/ · 实时系统 / 边缘编排 / 计算卸载</span>
    </a>
    <a class="iot-layer-card" href="intelligence/">
      <p class="iot-layer-card__eyebrow">Layer 5 · 42 篇</p>
      <h3>边缘智能</h3>
      <p class="iot-layer-card__desc">PTQ/QAT/GPTQ/AWQ 低比特量化、剪枝与知识蒸馏，硬件感知 NAS，端边 DNN 分割计算与早期退出，多设备流水线协作推理（Jupiter），以及 Non-IID 联邦学习与设备端在线训练。</p>
      <span class="iot-layer-card__meta">intelligence/ · 模型压缩 / 协同推理 / 联邦训练</span>
    </a>
    <a class="iot-layer-card" href="security/">
      <p class="iot-layer-card__eyebrow">Layer 6 · 36 篇</p>
      <h3>安全与隐私</h3>
      <p class="iot-layer-card__desc">SRAM/Arbiter PUF 硅指纹认证、安全启动根信任与固件逆向防护，ARM TrustZone / SGX / Keystone 可信执行环境，零信任架构、侧信道与对抗样本防御、差分隐私与安全聚合。</p>
      <span class="iot-layer-card__meta">security/ · 硬件信任根 / 轻量密码 / 隐私保护</span>
    </a>
    <a class="iot-layer-card" href="applications/">
      <p class="iot-layer-card__eyebrow">Layer 7 · 34 篇</p>
      <h3>综合应用</h3>
      <p class="iot-layer-card__desc">工业旋转机械振动分析与剩余寿命（RUL）预测维护，C-V2X 与 MEC 协同感知自动驾驶，多源融合室内定位，智能电网毫秒级保护、可穿戴医疗监测与冷链溯源系统。</p>
      <span class="iot-layer-card__meta">applications/ · 跨层系统集成 / 时延与成本账本</span>
    </a>
    <a class="iot-layer-card" href="frontier/">
      <p class="iot-layer-card__eyebrow">Layer 8 · 33 篇</p>
      <h3>前沿方向</h3>
      <p class="iot-layer-card__desc">6G 通感一体化（ISAC）波形与分辨率极限，可重构智能超表面（RIS）被动波束赋形，任务导向语义通信，3GPP Ambient IoT 零功耗组网，空天地海一体化与后量子密码迁移。</p>
      <span class="iot-layer-card__meta">frontier/ · 6G ISAC / RIS / 无源物联网</span>
    </a>
  </div>
</section>

<div class="iot-prose" markdown>

## 按工程与研究问题快速定位

如果你带着明确的技术问题来查阅，不必从第一页按顺序读，直接从下表切入对应的核心专题：

| 你想弄懂的具体问题 | 涉及层级 | 推荐切入专题 |
| --- | --- | --- |
| 工业现场模拟信号怎么抗干扰远传？ADC 采样、滤波与嵌入式 RTOS 怎么选？ | L1 | [4–20mA 电流环传输](foundation/papers/4-20ma-current-loop-industrial.md) · [有源滤波器拓扑对比](foundation/papers/active-filter-butterworth-chebyshev.md) · [IoT RTOS 对比](foundation/papers/rtos-comparison.md) |
| 电池供电设备在 BLE、星闪、LoRaWAN、NB-IoT、5G RedCap 之间怎么算功耗与距离账？ | L2 | [LPWAN 技术对比](connectivity/papers/lpwan-comparison.md) · [NB-IoT 覆盖增强重复传输](connectivity/papers/nbiot-coverage-enhancement-repetition.md) · [星闪 vs 蓝牙 6.0](connectivity/papers/sparklink-vs-ble6.md) |
| 厘米级室内/车钥匙无线测距是怎么靠飞行时间或载波相位算出来的？ | L2 / L7 | [UWB 超宽带高精度定位](connectivity/papers/uwb-positioning.md) · [室内定位技术综述](applications/papers/indoor-positioning-survey.md) |
| 弱网、几 KB 内存或微秒级确定性工控场景下，传输与消息协议该用哪套？ | L3 | [IoT 应用层协议对比](network/papers/iot-app-protocols.md) · [MQTT 5.0 深度解析](network/papers/mqtt5-deep-dive.md) · [CoAP 与 LwM2M](network/papers/coap-lwm2m-constrained.md) · [TSN/DetNet 确定性网络](network/papers/tsn-detnet-industrial.md) |
| 边缘节点怎么兼顾硬实时响应、轻量沙箱隔离与断网自治编排？ | L4 | [边缘计算与物联网综述](computing/papers/edge-computing-survey.md) · [PREEMPT_RT 实时 Linux](computing/papers/realtime-linux-preempt-rt.md) · [Wasm 边缘沙箱](computing/papers/wasm-edge-sandbox.md) · [KubeEdge vs OpenYurt](computing/papers/kubeedge-openyurt-comparison.md) |
| 8 GB 级边缘设备或 KB 级 MCU 怎么装下深度模型甚至 7B–13B 大语言模型？ | L1 / L5 | [TinyML 微控制器部署](foundation/papers/tinyml-mcu-deployment.md) · [边缘模型压缩全景](intelligence/papers/model-compression-edge.md) · [DNN 端边分割计算](intelligence/papers/split-computing.md) · [Jupiter 边缘协作 LLM 推理](intelligence/papers/jupiter.md) |
| 不烧写明文密钥怎么给低成本芯片做防克隆认证、安全启动与隐私训练？ | L6 | [PUF 物理不可克隆函数认证](security/papers/puf-device-authentication.md) · [安全启动与硬件信任根](security/papers/secure-boot-root-of-trust.md) · [TEE 边缘机密计算](security/papers/tee-edge-computing.md) · [联邦学习隐私保护](security/papers/federated-learning-privacy.md) |
| 通信波形怎么同时做雷达测距测速？无电池标签怎么接入蜂窝网？ | L2 / L8 | [6G 通感一体化 ISAC](frontier/papers/6g-isac-iot.md) · [RIS 智能超表面](frontier/papers/ris-intelligent-surface.md) · [反向散射通信](connectivity/papers/backscatter-communication.md) · [无源环境物联网 Ambient IoT](frontier/papers/ambient-iot-zero-energy.md) |

</div>

<section class="iot-cta">
  <h2>需要一条完整的进阶主线？</h2>
  <p>我们在《学习路线》中按嵌入式硬件、无线通信、受限网络协议、边缘 AI 系统与全栈安全整理了五条循序渐进的专题路径。</p>
  <div class="iot-hero__actions" style="justify-content: center;">
    <a class="jx-action" href="roadmap/">进入学习路线图</a>
    <a class="jx-action jx-action--secondary" href="https://github.com/estelledc/iot">GitHub 仓库</a>
  </div>
</section>
