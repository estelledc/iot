---
schema_version: '1.0'
id: satellite-iot-leo-connectivity
title: 卫星IoT LEO低轨星座连接方案
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - satellite-iot
tags:
  - LEO
  - 卫星IoT
  - 星座
  - 存储转发
  - 链路预算
  - Iridium
  - 混合连接
---
# 卫星IoT LEO低轨星座连接方案

## 1. 工程痛点：从“高轨大锅盖”到“低轨微终端”的轨道几何约束

早期卫星物联网（如传统 GEO 同步轨道终端）必须面对 $35{,}786\ \text{km}$ 带来的 $190\ \text{dB}$ 路径损耗，迫使终端配备大尺寸定向抛物面天线与数瓦级功放，无法装进电池供电的小型资产追踪器。将卫星大幅压低至 **$500\ \text{km} \sim 1200\ \text{km}$ 低地球轨道（LEO）** 虽然一口气削减了 $30\ \text{dB}$ 路损并让全向小天线直连成为可能，却同时引入了全新的星座系统工程难题：

1. **单星过境快、覆盖碎片化**：在 $550\ \text{km}$ 高度，卫星绕地一圈仅约 $95.6$ 分钟，地面终端单次看到一颗卫星的有效高仰角窗口（$\theta \ge 15^\circ$）只有 **$6 \sim 9$ 分钟**！要实现全球任意经纬度 $24$ 小时不间断实时在线，需要部署数十至数百颗卫星并构建激光星间链路（ISL），资本开支极其庞大。
2. **偏远无地面信关站（Gateway）时的回传断路**：当低轨卫星飞越太平洋中部或南极洲上空时，其波束视野内根本没有地面光纤信关站。如果卫星只做“弯管透明转发（Bent-Pipe）”，卫星收到货轮传感器的报文后无处落地，只能当场丢弃！

因此，现代 LEO 卫星 IoT 星座演化出**“星上再生存储转发（Store-and-Forward）”、“星间链路实时接力（ISL）”**与**“地面蜂窝/LoRa + LEO 卫星混合双模”**三大工程架构。

---

## 2. LEO 星座通信架构与覆盖几何模型

### 2.1 三种星载回传模式对比

```text
[模式 1: 透明弯管 (Bent-Pipe)]
  终端 ──► LEO 卫星 (仅变频放大) ──► 必须在同一波束可见圈内的地面信关站 (无星上基带，海上易失联)

[模式 2: 星上再生 + 存储转发 (Store-and-Forward, 如 Kinéis / Astrocast / Swarm)]
  终端 ──► LEO 卫星 (星上解调存 Flash) ──[绕飞 15~60 分钟至信关站上空]──► 高速 X/Ka 波段下传至地面站
  (仅需 12~25 颗低成本立方星即可覆盖全球！代价是端到端时延从秒级放宽至数十分钟)

[模式 3: 完整星间链路星座 (ISL, 如 Iridium NEXT 66 颗极轨星)]
  终端 ──► LEO 卫星 1 ══(Ka/激光星间链路)══► LEO 卫星 2 ══► 陆地信关站
  (全球含南北极 100% 实时在线，SBD 短突发消息延迟 < 20 秒，但卫星与模组单价最高)
```

### 2.2 轨道周期、波束足迹与最大过境时间公式

设地球半径 $R_E = 6371\ \text{km}$，LEO 圆轨道高度 $h$，地球引力常数 $\mu = 3.986 \times 10^5\ \text{km}^3/\text{s}^2$：

1. **开普勒轨道周期 $T_{\text{orb}}$ 与角速度 $\omega_s$**：

    $$T_{\text{orb}} = 2\pi \sqrt{\frac{(R_E + h)^3}{\mu}}, \qquad \omega_s = \frac{2\pi}{T_{\text{orb}}}$$

2. **最小通信仰角 $\theta_{\min}$ 下的地心半张角 $\psi$ 与单星地面覆盖直径 $D_{\text{cov}}$**：
    由正弦定理 $\frac{\sin(\pi/2 + \theta_{\min})}{R_E + h} = \frac{\sin\eta}{R_E}$（$\eta$ 为卫星视角半角），得地心半张角：

    $$\psi = \arccos\!\left(\frac{R_E}{R_E + h}\cos\theta_{\min}\right) - \theta_{\min}, \qquad D_{\text{cov}} = 2 R_E \psi$$

3. **星下点正顶过境的最长可见窗口时间 $T_{\text{pass, max}}$**（忽略地球自转一阶近似）：

    $$T_{\text{pass, max}} \approx \frac{2\psi}{\omega_s} = \frac{\psi}{\pi}\, T_{\text{orb}}$$

---

## 3. 不跳步手算算例：$550\ \text{km}$ 存储转发 LEO 星座的过境窗口与单星多址接入容量核算

假设一家能源公司使用 $h = 550\ \text{km}$ 极轨存储转发 LEO 星座（如基于 LoRa-E / LR-FHSS 或 L 波段窄带体制），要求终端最小通信仰角 $\theta_{\min} = 20^\circ$（避开山地树木遮挡），单颗卫星星上部署 $4$ 个独立接收通道，每个通道在 $137\ \text{kHz}$ 带宽内通过 LR-FHSS 跳频可同时解调 $30$ 路并发小包，单包长度 $T_{\text{pkt}} = 1.2\ \text{s}$。

1. **核算轨道周期 $T_{\text{orb}}$ 与单星覆盖足迹直径 $D_{\text{cov}}$**：
    - 轨道半径 $r = R_E + h = 6371 + 550 = 6921\ \text{km}$；
    - 轨道周期：

        $$T_{\text{orb}} = 2\pi \sqrt{\frac{6921^3}{3.986 \times 10^5}} = 2\pi \sqrt{8.3168 \times 10^5} = 2\pi \times 911.96 = \mathbf{5730\ \text{s}} \quad (95.5\ \text{分钟})$$

    - 最小仰角 $\theta_{\min} = 20^\circ$（$0.3491\ \text{rad}$，$\cos 20^\circ = 0.9397$）下的地心半张角 $\psi$：

        $$\psi = \arccos\!\left(\frac{6371}{6921} \times 0.9397\right) - 0.3491 = \arccos(0.8650) - 0.3491 = 0.5257 - 0.3491 = \mathbf{0.1766\ \text{rad}} \quad (10.12^\circ)$$

    - 地面足迹直径与覆盖面积：

        $$D_{\text{cov}} = 2 \times 6371 \times 0.1766 = \mathbf{2250\ \text{km}}, \qquad A_{\text{cov}} \approx \pi \left(\frac{D_{\text{cov}}}{2}\right)^2 \approx \mathbf{3.98 \times 10^6\ \text{km}^2}$$

2. **核算单次正顶过境最长可见时长 $T_{\text{pass, max}}$**：

    $$T_{\text{pass, max}} = \frac{0.1766}{\pi} \times 5730\ \text{s} \approx \mathbf{322\ \text{s}} \quad (5.37\ \text{分钟！})$$

    *(注意：非正顶斜掠过境时窗口还会进一步缩水至 $2 \sim 4$ 分钟！)*

3. **核算星下千万平方公里内的海量终端碰撞极限（Aloha 瓶颈）**：
    因为一颗 LEO 卫星的足迹面积高达近 **$400\ \text{万}\ \text{km}^2$**（相当于半个中国陆地面积！），足迹内所有未协调终端都在朝同一颗卫星发包！
    - 设足迹内有 $N = 100{,}000$ 台畜牧/管网终端，每台在卫星过境的 $322\ \text{s}$ 内随机发送 $1$ 个 $1.2\ \text{s}$ 数据包，全星上 $4 \times 30 = 120$ 个等效正交时频槽的总负载率为：

        $$G = \frac{N \cdot T_{\text{pkt}}}{120 \cdot T_{\text{pass, max}}} = \frac{100{,}000 \times 1.2}{120 \times 322} = \mathbf{3.106\ \text{packets/slot}}$$

    - 按纯 ALOHA 单包碰撞成功率 $P_{\text{succ}} = e^{-2G}$ 计算，若不引入 LR-FHSS 报文碎片跳频冗余（Header 复制 3 份 + Payload 切分 50 毫秒跳频碎片 + $1/3$ 卷积码），裸包成功率将惨跌至 $e^{-6.21} = \mathbf{0.20\%}$！这就是为什么 Lacuna Space / Echostar 等 LEO 卫星 LoRa 方案必须放弃传统单一信道 LoRa CSS，全面转向 **LR-FHSS（Long Range Frequency Hopping Spread Spectrum）** 来消化超大足迹内的同频碰撞。

---

## 4. 主流商用 LEO 卫星 IoT 星座技术横评

| 星座平台 | 轨高与星数形态 | 工作频段与空口体制 | 典型时延与回传模式 | 终端发射功率与模组特征 | 典型单条消息资费与场景 |
| --- | --- | --- | --- | --- | --- |
| **Iridium Certus / SBD** | $780\ \text{km}$，66 颗极轨星 + ISL | L 波段 ($1616\text{–}1626.5\ \text{MHz}$)，专有 TDMA/FDMA | **实时 $< 20\ \text{s}$**，全球含南北极 | 峰值约 $1.6\ \text{W}\ (32\ \text{dBm})$，大体积高价模组 | 贵（按字节计费），远洋科考、航空应急、极地救援 |
| **Kinéis / Argos** | $650\ \text{km}$，25 颗微纳星 | UHF $400\ \text{MHz}$ 专用频段，低速超窄带 | 存储转发（平均重访 $15\text{–}30$ 分钟） | 极低功耗（$100\text{–}500\ \text{mW}$），超小贴片 | 中低，野生动物追踪、浮标海洋监测、渔船 VMS |
| **Astrocast** | $550\ \text{km}$，LEO 纳米星群 | L 波段授权频谱，专有双向低速扩频 | 存储转发（数十分钟至小时级） | 低功耗（$< 2\ \text{W}$ 峰值），紧凑型模组 | 中低，农业灌溉、能源管道、偏远环境遥测 |
| **LoRaWAN + LR-FHSS (如 Lacuna)** | $500\text{–}600\ \text{km}$ | Sub-GHz ISM / S 波段，LR-FHSS 跳频 | 存储转发（小时级） | 复用低成本 Semtech LR1121 芯片（$14\text{–}22\ \text{dBm}$） | 极低，全球海量低频次传感器补盲 |
| **3GPP Rel-17 NTN LEO (如 Sateliot)** | $500\text{–}600\ \text{km}$ | 授权蜂窝频段，标准 NB-IoT / eMTC | 存储转发逐步演进至 ISL 实时 | 直接复用商用蜂窝芯片（仅固件升级） | 低，蜂窝+卫星无缝双模漫游 |

---

## 5. 真实失效边界与混合组网工程原则

1. **高仰角遮挡与动态多普勒拉低实际有效过境率**：
    虽然几何公式算出仰角 $20^\circ$ 下足迹有 $2250\ \text{km}$，但在峡谷、高大集装箱堆场或摇晃的远洋甲板上，低于 $35^\circ$ 仰角的链路会被周围金属结构完全挡死，实际可用窗口可能压缩到每次不足 $2$ 分钟，且必须选用**右旋圆极化（RHCP）高仰角半球覆盖天线**（切忌直接把地面垂直极化鞭状天线竖着装——鞭状天线在头顶天顶角 $90^\circ$ 处正好是辐射零陷死区！）。
2. **带宽极度稀缺，严禁跑聊天式 TCP/TLS 交互协议**：
    存储转发 LEO 链路一次过境只能收发几十至几百字节，且根本没有实时双向握手通道。工程上必须彻底剥离 TCP/HTTP/MQTT，改用无状态二进制打包（CBOR / Protobuf / 紧凑位域帧）单向发射，并配合地面蜂窝/LoRa 做**混合双模路由（Hybrid Connectivity）**：$95\%$ 处于港内与公路网的时间走廉价 $4\text{G}$/NB-IoT，仅在失联进入无人区/公海时自动降级唤醒卫星链路，只报经纬度与核心告警字节。

---

## 参考文献

1. Israel Leyva-Mayorga, Beatriz Soret, Maik Röper, Dirk Wübben, Bho Matthiesen, Armin Dekorsy, and Petar Popovski, "LEO Small-Satellite Constellations for 5G and Beyond-5G Communications," *IEEE Access*, vol. 8, pp. 184955–184964, Oct. 2020.
2. Marco Centenaro, Cristina E. Costa, Fabrizio Granelli, Claudio Sacchi, and Lorenzo Vangelista, "A Survey on Technologies, Standards and Open Challenges in Satellite IoT," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 3, pp. 1693–1720, 2021.
3. G. Boquet, P. Tuset-Peiró, F. Adelantado, T. Watteyne, and X. Vilajosana, "LR-FHSS: Overview and Performance Analysis," *IEEE Communications Magazine*, vol. 59, no. 3, pp. 30–36, Mar. 2021.
4. Gérard Maral, Michel Bousquet, and Zhili Sun, *Satellite Communications Systems: Systems, Techniques and Technology*, 6th ed., Wiley, 2020.
