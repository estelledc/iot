---
schema_version: '1.0'
id: weightless-protocol-iot-lpwan
title: Weightless协议族在IoT LPWAN中的定位
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - lpwan-comparison
tags:
  - Weightless
  - LPWAN
  - Weightless-P
  - TVWS
  - LoRaWAN
  - 生态
  - 开放标准
---
# Weightless协议族在IoT LPWAN中的定位

## 1. 工程痛点：纯 ALOHA 碰撞丢包与单向确认缺失下的 LPWAN 工业级诉求

在 2012–2016 年 LPWAN 标准群雄逐鹿时期，LoRaWAN 与 Sigfox 虽然凭借极低芯片成本迅速铺开，但在早期架构上暴露出两个令工业与公用事业客户头疼的短板：

1. **纯 ALOHA 随机盲发导致高密度容量坍塌**：当单座基站下接入数千台周期抄表终端时，未协调的随机发包理论信道利用率上限被死锁在 **$1/(2e) \approx 18.4\%$**；一旦叠加下行确认帧（Confirmed Uplink），半双工网关发下行时直接盲掉所有并发上行，容量急剧雪崩。
2. **下行控制与可靠 OTA 能力极弱**：Sigfox 几乎无下行能力，早期 LoRaWAN Class A 也只能在发完上行后的两个极短窗口内收下行，且物理层由 Semtech 单一专利芯片垄断。

由英国 Weightless SIG 推出的开放标准家族——尤其是第三代主力 **Weightless-P**——试图用**完全基于通用窄带商用射频芯片（非专利锁定）、同步时分+频分调度（TDMA/FDMA）与 100% 双向对称可靠确认**，在免授权 Sub-GHz 频段上造出“媲美蜂窝调度质量、却免运营商牌照费”的工业 LPWAN。

---

## 2. Weightless 三代协议演进与 Weightless-P 核心机制拆解

### 2.1 三代演进谱系：从 TVWS 到同步窄带双向调度

| 标准版本 | 频谱与物理层体制 | 速率与方向性 | 工程命运与定位 |
| --- | --- | --- | --- |
| **Weightless-W** (2013) | 电视白频谱（TVWS, $470\text{–}790\ \text{MHz}$），多阶调制 + 扩频 | $1\ \text{kbps} \sim 10\ \text{Mbps}$，双向 | 全球各国 TVWS 法规迟缓、地理数据库接入成本高，**已停止商用推进** |
| **Weightless-N** (2015) | Sub-GHz ISM 超窄带 UNB（$200\ \text{Hz}$ 频宽，DBPSK，类似 Sigfox） | $30\text{–}100\ \text{bps}$，**仅单向上行** | 极低成本抄表补位，缺乏双向控制与生态，被 LoRaWAN/NB-IoT 边缘化 |
| **Weightless-P** (2016) | Sub-GHz ISM 窄带 **$12.5\ \text{kHz}$ 信道**，GMSK / OQPSK + 卷积 FEC | **$200\ \text{bps} \sim 100\ \text{kbps}$，全双向对称确认** | **技术最完备主力版**：原生 TDMA/FDMA 同步调度、完整 ARQ/ACK 与组播 OTA |

### 2.2 Weightless-P 同步 TDMA/FDMA 超帧结构

与 LoRaWAN 终端“想发就发”的异步 ALOHA 不同，Weightless-P 基站像精简版 4G/NB-IoT 基站一样周期广播下行同步头，把时间与 $12.5\ \text{kHz}$ 频点精确切片分配给终端：

```text
|<--------------------------- Weightless-P 同步帧周期 (Frame) --------------------------->|
| 下行同步与调度分配 (DL Sync + Resource Allocation) | 下行数据槽 (DL) | 上行调度槽 (UL) | 随机接入槽 (RACH) |
| (告知每个终端在哪个精确微秒槽 & 哪个 12.5 kHz 信道收发) | (支持组播 OTA!) | (零碰撞独占槽!) | (仅新入网/突发申请用)|
```

* **自适应调制与速率（ADR）**：单 $12.5\ \text{kHz}$ 信道内，物理层根据链路余量在 **GMSK（恒包络高效率功放）**与 **OQPSK（叠加扩频因子 $SF = 1, 2, 4, 8$）**之间无缝切换，速率覆盖 **$625\ \text{bps}$（长距高灵敏度）至 $100\ \text{kbps}$（近距高速，甚至支持短距绑定多信道）**；
* **硬件非垄断设计**：由于标准采用常规 GMSK/OQPSK 调制，理论上任何支持 $12.5\ \text{kHz}$ 窄带的商用 Sub-GHz 芯片（如 TI CC1310、Silicon Labs EFR32FG）均可通过固件跑通物理层。

---

## 3. 不跳步手算算例：Weightless-P $12.5\ \text{kHz}$ 窄带链路预算与同步 TDMA 相比纯 ALOHA 的容量增益

* **设定对比场景**：在欧洲 $868\ \text{MHz}$ 免授权频段（总计划出 $B_{\text{tot}} = 100\ \text{kHz}$ 带宽），对比 **Weightless-P（划分为 $8$ 个 $12.5\ \text{kHz}$ 正交信道，同步 TDMA 调度）**与**纯异步 ALOHA 窄带系统**在同等 $P_{\text{tx}} = 14\ \text{dBm}$ 下的链路灵敏度与最大并发容量。

1. **核算 Weightless-P 最远覆盖模式（$625\ \text{bps}$，OQPSK $SF = 8$ + 码率 $1/2$ 卷积码）接收灵敏度**：
    - 基站噪声系数 $\text{NF} = 4.0\ \text{dB}$，单信道带宽 $B_{\text{ch}} = 12.5\ \text{kHz}$（$10\log_{10}(12{,}500) = 40.97\ \text{dB}\cdot\text{Hz}$）；
    - 信道热噪声底：$N_{\text{floor}} = -174 + 40.97 + 4.0 = \mathbf{-129.03\ \text{dBm}}$；
    - 借助 $SF = 8$ 扩频（$+9.03\ \text{dB}$ 处理增益）与 $R = 1/2$ 卷积编码增益，解调门限等效所需带宽信噪比压至 $\text{SNR}_{\min} \approx \mathbf{-6.0\ \text{dB}}$；
    - **基站接收灵敏度**：$P_{\text{sens}} = -129.03 + (-6.0) = \mathbf{-135.0\ \text{dBm}}$；
    - **最大耦合损耗（MCL，含基站 $5\ \text{dBi}$ 天线）**：$\text{MCL} = 14 + 5 - (-135.0) = \mathbf{154.0\ \text{dB}}$（略逊于 LoRa SF12 的 $157\text{–}160\ \text{dB}$，但足以覆盖城市 $2\ \text{km}$、郊区 $5\text{–}8\ \text{km}$）。

2. **核算同步 TDMA 调度 vs 纯异步 ALOHA 的有效吞吐量鸿沟**：
    - 假设每个终端发送 $25\ \text{Bytes}$ 含开销帧（$200\ \text{bits}$），在中速 $6.25\ \text{kbps}$ 档位下，单帧空口时长 $T_{\text{pkt}} = 32\ \text{ms}$。
    - **纯异步 ALOHA**：在 $8$ 个 $12.5\ \text{kHz}$ 信道上，最高无崩盘负载仅 $G = 0.5$，最大有效信道利用率 $\eta_{\text{ALOHA}} = \frac{1}{2e} \approx \mathbf{18.39\%}$，全系统峰值有效包吞吐为：

        $$S_{\text{ALOHA}} = 8 \times \frac{0.1839}{0.032\ \text{s}} \approx \mathbf{46.0\ \text{包/秒}}$$

        且在峰值点上仍有 $1 - e^{-1} = \mathbf{63.2\%}$ 的发包因碰撞失败必须重传！
    - **Weightless-P 同步 TDMA 调度**：扣除 $20\%$ 下行同步信标、资源分配表与保护带开销后，剩余 **$80\%$** 均为零碰撞独占时隙（$\eta_{\text{TDMA}} = 80\%$）：

        $$S_{\text{WP}} = 8 \times \frac{0.80}{0.032\ \text{s}} = \mathbf{200.0\ \text{包/秒}} \quad (\text{有效容量是纯 ALOHA 的 } \mathbf{4.35\ \text{倍}}，且碰撞丢包率趋近于 } 0！)$$

---

## 4. 为什么技术架构扎实优雅的 Weightless-P，最终却在商业生态上败给了 LoRaWAN 与 NB-IoT？

这是物联网工程选型中极其经典的一课——**“协议论文上的指标优雅，不等于产业生态的胜利”**：

1. **卡在两大巨头的“夹心死角”**：
    - 当客户需要**免牌照、极简自建私网、超长距覆盖**时，Semtech 用开放联盟 + 极易上手的模块生态把 **LoRaWAN** 做成了全球事实标准，且单跳覆盖比 Weightless-P 还多出 $5\text{–}8\ \text{dB}$ 余量；
    - 当客户真正需要**同步调度、大并发高可靠、全双向确认与安全 OTA**时，电信运营商与芯片巨头（高通、华为、联发科）直接把 **3GPP NB-IoT** 铺满全国基站并把模组价格打到了 $3\text{–}5$ 美元，还自带授权频谱免干扰保护！Weightless-P 既没有 NB-IoT 的授权频谱保护，又没有 LoRaWAN 庞大的开源与供应链底座。
2. **同步调度的隐性电池成本**：
    要维持全网 TDMA 同步，Weightless-P 终端必须定期醒来接收基站同步信标并校准晶振。对于每天只发 $1$ 条心跳的极低频传感器，同步维护耗电反而高于 LoRaWAN Class A“醒来盲发 50 ms 直接深睡”的极简模式。
3. **芯片与网关供应商过度集中**：
    尽管标准号称开源免专利锁定，但实际量产完整协议栈与商用基站的企业屈指可数（如 Ubiik 等少数垂直能源/电力表计方案商），导致采购议价权与长期供应链抗风险能力远弱于 LoRaWAN 与 3GPP 蜂窝。

---

## 5. 选型边界结论

当前新建通用物联网项目**不应首选 Weightless 作为主接入协议**；仅在特定存量专网（如基于 Ubiik 私有电表/AMI 部署）或研究“免授权频段同步窄带 TDMA/FDMA 调度机制”时具备极高参考价值。其核心工程思想（窄带同步调度 + 双向自适应速率）已被后续的 **DECT NR+ (ETSI DECT-2020)**、**Wi-SUN** 与 **3GPP NB-IoT** 充分吸收。

---

## 参考文献

1. Weightless SIG, *Weightless-P System Specification*, Version 1.02, Weightless Special Interest Group, 2016.
2. Usman Raza, Parag Kulkarni, and Mahesh Sooriyabandara, "Low Power Wide Area Networks: An Overview," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 2, pp. 855–873, 2017.
3. William Webb, *Understanding Weightless: Technology, Equipment, and Network Deployment for M2M Communications in White Space*, Cambridge University Press, 2012.
4. Kais Mekki, Eddy Bajic, Frederic Chaxel, and Fernand Meyer, "A Comparative Study of LPWAN Technologies for Large-Scale IoT Deployment," *ICT Express*, vol. 5, no. 1, pp. 1–7, Mar. 2019.
