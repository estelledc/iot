---
schema_version: '1.0'
id: wifi-halow-802-11ah-iot
title: WiFi HaLow 802.11ah Sub-1GHz IoT长距离通信
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - wifi-halow-802-11ah
tags:
  - WiFiHaLow
  - 802.11ah
  - Sub-1GHz
  - LPWAN
  - TWT
  - RAW
  - 农业物联网
---
# WiFi HaLow 802.11ah Sub-1GHz IoT长距离通信

在大型温室农场、露天光伏电站与跨厂房园区部署物联网时，系统架构师常陷入“两难死角”：如果选 **LoRaWAN**，一基网关虽能覆盖 $3\sim 5\text{ km}$，但几百 bps 的空口速率和每日占空比配额连一张 $50\text{ KB}$ 的虫情抓拍快照或一次 $512\text{ KB}$ 的边缘模型差分包都发不动，且终端没有 IP 地址，所有业务必须先在网关侧剥壳转换；如果选传统 **$2.4\text{ GHz}$ Wi-Fi**，原生支持 MQTT over TLS 与 HTTP OTA，但果树冠层或两堵砖混承重墙就能把信号吃掉 $30\text{ dB}$ 以上，每隔 $80\text{ m}$ 就得拉网线或架太阳能中继 AP。

在姊妹篇 [WiFi HaLow (802.11ah)：专为物联网设计的长距离 WiFi](wifi-halow-802-11ah.md) 拆解了 S1G 物理层 10 倍降频与 MAC 帧结构的基础上，本文聚焦**系统级工程落地账本**：定量核算 $915\text{ MHz}$ $1\text{ MHz}$ 窄带相比 $2.4\text{ GHz}$ $20\text{ MHz}$ Wi-Fi 究竟赢了多少分贝链路预算、TWT 休眠下的真实电池毫安时寿命，以及与 LoRaWAN / NB-IoT 的选型分界线和同频共存冲突。

---

## 1. 链路预算逐项对账：HaLow 凭什么比 2.4 GHz Wi-Fi 远 $6\sim 8$ 倍？

许多工程师误以为 HaLow 传得远仅仅是因为“频率从 $2.4\text{ GHz}$ 降到 $900\text{ MHz}$ 穿墙好”。事实上，把链路预算表拆开逐项核对，HaLow 对 $2.4\text{ GHz}$ Wi-Fi 的 **$+25.4\text{ dB}$ 系统级优势**由三笔完全不同的物理收益叠加而成：

### 1.1 三笔物理分贝收益拆解

设对比基准为：**方案 A（$2.44\text{ GHz}$ 802.11n/ax，$20\text{ MHz}$ 带宽，最低阶 MCS0 BPSK $1/2$）** 对比 **方案 B（$915\text{ MHz}$ 802.11ah，$1\text{ MHz}$ 带宽，最低阶 MCS10 BPSK $1/2$ + $2\times$ 频域重复）**，两端均取相同发射功率 $P_{\text{TX}} = +20\text{ dBm}$、收发天线净增益 $G_t = G_r = 0\text{ dBi}$、接收机噪声系数 $NF = 5.0\text{ dB}$：

1. **第一笔：Friis 波长孔径收益（$+8.52\text{ dB}$）**
    自由空间路径损耗 $\text{FSPL}(d, f) = 20\log_{10}\!\left(\frac{4\pi d f}{c}\right)$。在相同距离 $d$ 下，$915\text{ MHz}$ 接收天线的有效电磁捕获孔径 $A_e = \frac{\lambda^2}{4\pi}G_r$ 比 $2440\text{ MHz}$ 大 $(2440/915)^2 = 7.11$ 倍，直接少亏：

    $$\Delta L_{\text{freq}} = 20\log_{10}\!\left(\frac{2440\text{ MHz}}{915\text{ MHz}}\right) \approx \mathbf{+8.52\text{ dB}}$$

2. **第二笔：信道带宽压缩 $20$ 倍带来的热噪声底下降（$+13.01\text{ dB}$）**
    室温 $T_0 = 290\text{ K}$ 下接收机等效输入热噪声底为 $N = -174 + 10\log_{10}(BW) + NF\text{ (dBm)}$：
    - 方案 A（$BW = 20\text{ MHz}$）：$N_{\text{20M}} = -174 + 73.01 + 5.0 = -95.99\text{ dBm}$；
    - 方案 B（$BW = 1\text{ MHz}$）：$N_{\text{1M}} = -174 + 60.00 + 5.0 = -109.00\text{ dBm}$；
    仅靠把接收滤波器带宽收窄到 $1/20$，底噪就直接沉下去 **$+13.01\text{ dB}$**！
3. **第三笔：MCS10 双子载波频域重复合并增益（约 $+3.0 \sim +3.9\text{ dB}$）**
    $20\text{ MHz}$ MCS0（BPSK $1/2$）满足 $10\%$ PER 所需的最小解调信噪比约为 $\text{SNR}_{\min} \approx +4.0\text{ dB}$，对应接收灵敏度 $S_{\text{A}} = -95.99 + 4.0 \approx \mathbf{-92.0\text{ dBm}}$；
    而 HaLow $1\text{ MHz}$ MCS10 在 BPSK $1/2$ 之上叠加 $2\times$ 子载波重复最大比合并（MRC），最小解调信噪比降至 $\text{SNR}_{\min} \approx +0.1\text{ dB}$（商用芯片如 Morse Micro MM6108 实测 MCS10 灵敏度达 $-108\sim -109\text{ dBm}$），对应灵敏度 $S_{\text{B}} \approx \mathbf{-108.9\text{ dBm}}$。

### 1.2 室外果园/园区覆盖半径换算算例

汇总两套方案的最大允许路径损耗（$\text{MAPL} = P_{\text{TX}} + G_t + G_r - S_{\text{rx}}$），留出相同的 $M_{\text{fade}} = 10\text{ dB}$ 对数正态阴影衰落余量：
- **$2.44\text{ GHz}$ Wi-Fi（MCS0）**：$\text{MAPL}_{\text{eff,A}} = 20 - (-92.0) - 10 = \mathbf{102.0\text{ dB}}$；
- **$915\text{ MHz}$ HaLow（MCS10）**：$\text{MAPL}_{\text{eff,B}} = 20 - (-108.9) - 10 = \mathbf{118.9\text{ dB}}$（灵敏度净赢 $16.9\text{ dB}$，再加上高频参考距离 $d_0=1\text{ m}$ 处少亏的 $8.52\text{ dB}$，**总链路优势达 $+25.4\text{ dB}$**！）。

代入农业果园与轻工业园区的实测对数距离路径损耗模型 $\text{PL}(d) = \text{FSPL}(1\text{ m}, f) + 10 n \log_{10}(d/1\text{ m})$（取低矮天线灌木/厂区路径损耗指数 $n = 3.0$，另有树冠/墙体附加穿透损耗：$2.44\text{ GHz}$ 穿过两排湿润果树冠层损 $12\text{ dB}$，$915\text{ MHz}$ 损 $5\text{ dB}$）：
- **$2.44\text{ GHz}$ Wi-Fi**：$1\text{ m}$ 基准损耗 $\text{FSPL}(1\text{ m}, 2440\text{ MHz}) = 40.2\text{ dB}$，扣除冠层损耗 $12\text{ dB}$ 后剩余距离预算 $102.0 - 40.2 - 12.0 = 49.8\text{ dB}$：

    $$d_{\max,\text{A}} = 10^{\frac{49.8}{10 \times 3.0}} = 10^{1.66} \approx \mathbf{45.7\text{ m}}$$

- **$915\text{ MHz}$ HaLow**：$1\text{ m}$ 基准损耗 $\text{FSPL}(1\text{ m}, 915\text{ MHz}) = 31.7\text{ dB}$，扣除冠层损耗 $5\text{ dB}$ 后剩余距离预算 $118.9 - 31.7 - 5.0 = 82.2\text{ dB}$：

    $$d_{\max,\text{B}} = 10^{\frac{82.2}{10 \times 3.0}} = 10^{2.74} \approx \mathbf{549.5\text{ m}}$$

    （若将 AP 架高至 $10\text{ m}$ 灯杆使主路径趋近视距郊区 $n = 2.5$，则 $d_{\max,\text{B}} = 10^{82.2/25} \approx \mathbf{1.94\text{ km}}$！）

同样的 $+20\text{ dBm}$ 发射功率下，单台 HaLow AP 的覆盖面积 $\pi d_{\max}^2$ 是传统 $2.4\text{ GHz}$ AP 的 **$(549.5/45.7)^2 \approx 144$ 倍**，这就是为什么百公顷农场用 1~2 台高架 HaLow AP 即可替代上百台 Mesh 路由中继。

---

## 2. 原生 IP 电池续航手算：TWT 唤醒下的库仑账本

“跑完整 TCP/IP + WPA3 + TLS 的 Wi-Fi 节点能不能靠电池撑 5 年？”不能拍脑袋回答，必须逐毫秒核算一次唤醒周期的电荷消耗 $Q_{\text{cycle}}$。

```text
HaLow 传感器 TWT 周期电流剖面 (以每 T_period = 300 s 上报 1 次 256 B MQTT/TLS 数据为例):
电流 I(t)
  ^
110mA |            ┌───┐                         <-- TX 数据帧 (2 MHz MCS2, 1.3 ms)
 42mA |        ┌───┘   └───┬───┐                 <-- RX CCA/TWT同步 + 等 NDP ACK + TLS会话复用
  3mA |    ┌───┘           │   └───┐             <-- MCU 唤醒采样传感器 + AES/TLS 封包 (8 ms)
1.8uA |────┘               │       └───────────  <-- TWT 深度休眠 (跳过全部 DTIM Beacon, ~299.98 s)
      +────────────────────┴───────────────────► 时间 t
```

以典型的 S1G SoC（参考 Morse Micro MM6108 + Cortex-M33 主控，$V_{\text{DD}} = 3.3\text{ V}$）配置在 **$2\text{ MHz}$ 信道 MCS2（QPSK $3/4$，速率 $1.95\text{ Mbps}$）**、开启 **TWT 协商每 $T_{\text{period}} = 300\text{ s}$（$5\text{ min}$）唤醒一次**上报 $256\text{ B}$ 加密传感载荷（TLS Session Resumption 免重握手，含 TCP/IP/Short-MAC 总空口字节约 $340\text{ B} = 2720\text{ bits}$）为例：

1. **MCU 唤醒采样与协议栈封包**：时长 $t_{\text{mcu}} = 8\text{ ms}$，电流 $I_{\text{mcu}} = 3.5\text{ mA} \implies q_1 = 0.028\text{ mAs}$；
2. **射频晶振启动、CCA 侦听与 NDP ACK 接收**：总接收/建立时长 $t_{\text{rx}} = 3.2\text{ ms}$，电流 $I_{\text{rx}} = 42\text{ mA} \implies q_2 = 0.1344\text{ mAs}$；
3. **S1G 数据帧发射（$+20\text{ dBm}$）**：PHY 前导码（$560\,\mu\text{s}$）+ 数据帧（$2720 / 1.95\text{ Mbps} \approx 1.40\text{ ms}$）$\approx 2.0\text{ ms}$，计入 $15\%$ 重传期望后 $t_{\text{tx}} = 2.3\text{ ms}$，电流 $I_{\text{tx}} = 110\text{ mA} \implies q_3 = 0.253\text{ mAs}$；
4. **周期性 AP 时钟校准与 WPA3 密钥轮换平摊开销**：每小时一次 Beacon 微调同步，折合每 $300\text{ s}$ 周期 $q_4 \approx 0.045\text{ mAs}$；
5. **TWT 深度睡眠底流**：时长 $t_{\text{sleep}} \approx 299.986\text{ s}$，整板休眠电流（SoC 保持关联状态 RAM + RTC + 传感器待机）$I_{\text{sleep}} = 2.5\,\mu\text{A} = 0.0025\text{ mA} \implies q_5 = 299.986 \times 0.0025 \approx 0.750\text{ mAs}$。

单周期（$300\text{ s}$）总消耗电荷为：

$$Q_{\text{cycle}} = 0.028 + 0.1344 + 0.253 + 0.045 + 0.750 = 1.2104\text{ mAs}$$

等效连续平均工作电流为：

$$I_{\text{avg}} = \frac{Q_{\text{cycle}}}{T_{\text{period}}} = \frac{1.2104\text{ mAs}}{300\text{ s}} \approx \mathbf{4.03\,\mu\text{A}}$$

若使用一节工业 ER18505 锂亚硫酰氯电池（标称 $3600\text{ mAh}$，并联脉冲电容并扣除年均 $2\%$ 自放电与高低温老化后按 $70\%$ 有效可用容量 $2520\text{ mAh}$ 计），理论续航可达 $\frac{2520\text{ mAh}}{0.00403\text{ mA} \times 8760\text{ h/yr}} > 10\text{ 年}$（实际受电池电解液干涸寿命限制通常按 **$6\sim 8$ 年**设计）；即便把业务升级为**每天额外回传 $4$ 张各 $80\text{ KB}$ 的病虫害高清压缩图**（日增发射时间 $\frac{320\text{ KB}\times 8}{1.95\text{ Mbps}} \approx 1.35\text{ s}$，日增电荷 $1.35 \times 110 \approx 148.5\text{ mAs}$，折合日增 $0.041\text{ mAh}$），年额外耗电仅 $15\text{ mAh}$，电池依然轻松服役 $5$ 年以上——而每天回传 $320\text{ KB}$ 图像在 LoRaWAN 上根本超出了 EU868 法定占空比极限！

---

## 3. HaLow vs LoRaWAN vs NB-IoT 工程选型分水岭

在广域/园区物联网选型时，三项技术不存在谁取代谁，而是严格按**单次载荷体积、IP 端到端需求与基建归属权**划界：

| 工程决策维度 | Wi-Fi HaLow (802.11ah) | LoRaWAN (Sub-GHz CSS) | NB-IoT (3GPP Rel-13/14) |
|---|---|---|---|
| **有效数据吞吐区间** | **$150\text{ kbps} \sim 32.5\text{ Mbps}$**（1~8 MHz 单流） | $0.29\text{ kbps} \sim 21.9\text{ kbps}$（125 kHz） | $20\text{ kbps} \sim 127\text{ kbps}$（Cat-NB2） |
| **极限最大耦合损耗 (MCL)** | 约 **$138 \sim 148\text{ dB}$**（1 MHz MCS10） | **$155 \sim 162\text{ dB}$**（SF12 噪底以下解调） | **$164\text{ dB}$**（最高 128/2048 次重复） |
| **协议栈与安全形态** | **原生 IPv4/IPv6、TCP/UDP、TLS 1.3、WPA3** | 非 IP 裸二进制帧（AES-128 L2/App 双密钥） | 支持 Non-IP (NIDD) 或 IPv6/UDP/CoAP/DTLS |
| **整包固件 OTA 能力** | **极强**：单节点分钟级直拉数 MB 固件 | 极弱：单播极慢，必须靠 Class B/C 组播 FUOTA 分片数小时 | 中等：单播百 KB 级可行，深覆盖高重复下极耗电 |
| **基础设施与资费模式** | 企业自建私有 AP（零月租，一次 CAPEX） | 企业自建网关（零月租） | 依赖运营商蜂窝基站（零建站，按 SIM 卡缴年费 OPEX） |
| **黄金匹配场景** | 园区低功耗抓拍相机、工业预测性维护高频振动波形（$10\text{ kHz}$ 原始帧）、智慧温室视频+控制融合网 | 地下管井水气表、跨十公里牧场牛羊项圈（每小时几十字节） | 跨城分散无自建网关条件的共享设备、市政智能烟感/水表 |

---

## 4. 真实失效边界与现网踩坑预警

1. **与同频段 LoRa / RFID 的“不对称隐性碰撞”**：
    在 $902\sim 928\text{ MHz}$ 或 $868\text{ MHz}$ 园区内，若同时运行 HaLow 与 LoRaWAN：
    - HaLow 的 $1\sim 2\text{ MHz}$ OFDM 信号功率谱密度平坦，一旦在网关附近突发发射，会把整个 $1\sim 2\text{ MHz}$ 内的 $5\sim 8$ 个 LoRa $125\text{ kHz}$ 信道底噪同时抬高 $15\sim 25\text{ dB}$，打断正在持续数百毫秒的 LoRa SF11/SF12 长帧；
    - 反过来，远端 LoRa 节点到达 HaLow STA 处的信号功率可能只有 $-125\text{ dBm}$，低于 HaLow 约 $-95\text{ dBm}$ 的能量检测（ED-CCA）门限，HaLow 会认为信道空闲直接开火，造成**单向压制**。同场混布必须做严格的频段硬隔离（例如将 LoRa 锁在 $903.9\sim 905.3\text{ MHz}$ FSB2，将 HaLow 固定在 $920\sim 928\text{ MHz}$ 高段）。
2. **TCP Keep-Alive 与 ARP 广播风暴击穿休眠预算**：
    把传统 Linux/RTOS 上的标准云端 SDK 原封不动迁到 HaLow 电池终端上，是最常见的续航翻车原因：哪怕物理层配好了 $300\text{ s}$ TWT，若应用层留着 $30\text{ s}$ 一次的 TCP Keep-Alive，或局域网内未在 AP 侧开启 **Proxy ARP / 广播组播过滤（GTK 延迟更新）**，终端每分钟都会被无用的局域网广播唤醒，平均电流从 $4\,\mu\text{A}$ 暴涨百倍至 $400\,\mu\text{A}$ 以上，几个月就把电池抽干。
3. **跨国出货的 SKU 锁区与功率跌落**：
    北美 $1\text{ W}$（$30\text{ dBm}$）实测的“穿三堵墙 $800\text{ m}$ 高清视频流”到了欧洲 CE 市场（限 $14\text{ dBm}$ EIRP + $1/2\text{ MHz}$ 窄信道 + 占空比门禁），链路预算瞬间缩水 $16\text{ dB}$、峰值带宽缩水 $4\sim 8$ 倍，视频流直接卡死。全球化硬件必须在射频前端和天线匹配阶段按目标大区拆分 BOM 并锁定国家码（Country IE）。

## 参考文献

[1] IEEE, *IEEE Std 802.11ah-2016: Sub 1 GHz License Exempt Operation*, May 2017.
[2] V. Baños-Gonzalez, M. S. Afaqui, E. Lopez-Aguilera, and E. Garcia-Villegas, "IEEE 802.11ah: A technology to face the IoT challenge," *Sensors*, vol. 16, no. 11, Art. no. 1960, Nov. 2016.
[3] S. Aust, R. V. Prasad, and I. G. M. M. Niemegeers, "Outdoor long-range WLANs: A lesson for IEEE 802.11ah," *IEEE Communications Surveys & Tutorials*, vol. 17, no. 3, pp. 1761–1775, 3rd Quart. 2015.
[4] M. Nurchis and B. Bellalta, "Target wake time: Scheduled access in IEEE 802.11ax WLANs," *IEEE Wireless Communications*, vol. 26, no. 2, pp. 142–150, Apr. 2019.
[5] A. Hazmi, J. Rinne, and M. Valkama, "Feasibility study of IEEE 802.11ah radio technology for IoT and M2M use cases," in *Proc. IEEE Globecom Workshops*, Anaheim, CA, USA, Dec. 2012, pp. 1687–1692.
[6] J. Ortin, M. Cesana, and A. Redondi, "Augmenting LoRaWAN performance with listen before talk," *IEEE Transactions on Wireless Communications*, vol. 18, no. 6, pp. 3113–3128, June 2019.
