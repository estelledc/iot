---
schema_version: '1.0'
id: iot-spectrum-sharing-dynamic
title: IoT动态频谱共享与频谱数据库
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - dynamic-spectrum-access
  - cognitive-radio-spectrum
tags:
  - 动态频谱共享
  - CBRS
  - SAS
  - LSA
  - 频谱数据库
  - GAA
  - DSA
---
# IoT动态频谱共享与频谱数据库

工业企业想自建 5G/LTE 私有物联网专网时，头号拦路虎并不是基站设备贵，而是**买不起专属授权频谱**（运营商全国 3.5 GHz 频谱拍卖动辄数十亿美元）；反观免授权的 2.4 GHz / 5 GHz ISM 频段，又因为没有任何准入协调、谁都能架 AP 抢信道，无法满足港口岸桥、自动化矿区和智慧工厂的确定性 QoS。同时，大量归属海军雷达、卫星固定业务地面站（FSS）和广电部门的优质中低频段，在 $90\%$ 以上的地理面积与时间里其实处于空置状态。

**基于频谱数据库的动态频谱共享（Database-Driven Dynamic Spectrum Sharing, DSS）** 放弃了早期认知无线电“全靠终端盲扫感知频谱（易受隐藏节点失效）”的纯学术路线，改由**云端集中式频谱访问系统（SAS / AFC）结合环境感知传感器网（ESC）**，在严格保护主用户（Incumbent）不受有害干扰的前提下，把闲置授权频段按地理坐标、天线高度与时间窗动态租借给企业物联网基站——代表性工业落地为美国 **CBRS（3.55–3.70 GHz，150 MHz 宽带）**、欧洲 **LSA（2.3–2.4 GHz）** 与全球 6 GHz 标准功率 Wi-Fi 的 **AFC（自动频率协调）**。

---

## 1. 美国 CBRS 三层共享架构（FCC Part 96）与 SAS 闭环协议

美国 FCC 在 $3550\sim 3700\text{ MHz}$（3GPP Band 48 / n48，共 $150\text{ MHz}$）建成了全球最成熟的动态频谱商业样板，将用户按绝对抢占优先级分为三层：

```text
第 1 层 [Incumbent 主用户]: 海军舰载雷达、固定卫星地面站 ──► 绝对最高优先，ESC 沿海传感器一旦听见雷达，SAS 60s 内强清场!
         │ (干扰保护门限: 聚合干扰功率密度 I_agg ≤ -144 dBm / 10 MHz)
第 2 层 [PAL 优先接入牌照]: 县级拍卖的 10 MHz 信道 (单县最多 70 MHz，10年租期) ──► 付费独享防干扰，面向港口/矿区/运营商
         │ (保护轮廓边界内受到 SAS 保护)
第 3 层 [GAA 通用授权接入]: 剩余全部空闲信道 (含未使用的 PAL 信道!) ──► 零频谱牌照费，但受 SAS 集中分配信道与发射功率!
```

### 1.1 CBSD 基站接入 SAS 的 WINNF 心跳状态机
不同于 Wi-Fi 买来插电就能发，任何 CBRS 基站（**CBSD**，分为室内低功率 Category A $\text{EIRP} \le 30\text{ dBm}/10\text{ MHz}$ 与室外高功率 Category B $\text{EIRP} \le 47\text{ dBm}/10\text{ MHz}$）都必须通过专业安装认证（CPI）锁死精准经纬度与挂高，并执行 **WINNF TS-0016 SAS-CBSD 协议**：
1. **注册（Registration）**：CBSD 携带 X.509 硬件证书、FCC ID、GPS 坐标与天线 3D 方向图向云端 SAS 注册；
2. **频谱查询与授权（Spectrum Inquiry & Grant Request）**：SAS 计算该点位对周边所有雷达/卫星保护点及现存 PAL 用户的电磁聚合干扰，下发带有效期的频段与最大 EIRP 授权（Grant）；
3. **强制周期心跳（Heartbeat，典型 $60\sim 240\text{ s}$）**：CBSD 必须按时向 SAS 续约心跳——一旦沿海 ESC 传感器检测到军舰雷达开机，或者 CBSD 与云端 SAS 断网失联超过心跳宽限期（如 $60\text{ s}$），**基站固件必须在 $60\text{ s}$ 内硬关断射频功放停止发射**！

---

## 2. 聚合干扰预算数学模型与不跳步手算算例

为什么 SAS 必须做全局集中计算，而不能让每台企业基站自己算？因为**干扰是线性功率叠加（Aggregate Interference）**！哪怕单台企业基站到达保护点的信号远低于红线，方圆 $30\text{ km}$ 内同时开机的 $50$ 台工厂小基站累加起来照样会击穿主用户接收机门限！

设第 $k$ 台 CBSD（$k = 1,\dots,N$）的等效全向辐射功率为 $P_k$（线性瓦特），沿地形传播至保护点（如海岸 DPA 移动点或卫星地面站）的路径损耗（按 ITM Longley-Rice 地形模型计算）为 $L_k$，雷达/卫星接收天线指向该方向的增益为 $G_{r,k}$。SAS 必须强制保证全部 $N$ 台基站的**聚合干扰功率**严守主用户保护门限 $I_{\text{th}}$：

$$I_{\text{agg}} = \sum_{k=1}^{N} \frac{P_k \cdot G_{r,k}}{L_k} \le I_{\text{th}}$$

### 手算算例：保护点聚合红线反推单台工厂 CBSD 功率上限（Move List 退避）

**场景参数**：某沿海工业区距离海岸动态保护区（DPA）监测点 $d = 25\text{ km}$，区域内计划部署 **$N = 20$ 台**相同参数的 Category B 室外私有 5G n48 基站（均使用同一 $10\text{ MHz}$ 信道），卫星/雷达主用户在该 $10\text{ MHz}$ 信道上的总聚合干扰红线为 **$I_{\text{th}} = -104.0\text{ dBm}$**（换算线性功率 $I_{\text{th}} = 10^{-10.4}\text{ mW} = \mathbf{3.981\times 10^{-11}\text{ mW}}$）。经 ITM 地形绕射计算，每台基站到保护点的路径损耗均为 $L_k = 148.0\text{ dB}$，主用户接收天线旁瓣增益为 $G_{r,k} = 0\text{ dBi}$。

1. **多站聚合惩罚（Aggregate Interference Margin）**：
    $N = 20$ 台基站功率等权线性叠加，相比单台基站多产生了：

    $$\Delta I_{\text{agg}} = 10\log_{10}(20) = \mathbf{+13.01\text{ dB}}$$

2. **均摊到每台 CBSD 的允许到达干扰功率**：

    $$I_{\text{per-BS,max}} = I_{\text{th}} - 10\log_{10}(N) = -104.0 - 13.01 = \mathbf{-117.01\text{ dBm}}$$

3. **反解每台工厂基站允许的最大发射 EIRP**：

    $$P_{\text{EIRP,max}} = I_{\text{per-BS,max}} + L_k - G_{r,k} = -117.01 + 148.0 - 0 = \mathbf{+30.99\text{ dBm}\ (\text{约 } 1.26\text{ W})}$$

    虽然硬件标称 Category B 基站最大可发 $+47\text{ dBm}$（$50\text{ W}$），但为了不把 $25\text{ km}$ 外的 $20$ 站聚合干扰推过红线，SAS 会强行把每台基站的 Grant 功率压低 $16\text{ dB}$ 至 $+31\text{ dBm}$；如果后续又新进来 $80$ 台工厂基站（总数涨到 $100$ 台），聚合惩罚扩大到 $20\text{ dB}$，所有基站都会被 SAS 在下次心跳同步再砍 $7\text{ dB}$ 发射功率！

---

## 3. 6 GHz Wi-Fi AFC 与欧洲 LSA 对比

| 动态共享体制 | 频段与带宽 | 主用户类型 | 协调架构与 IoT 商业化成熟度 |
|---|---|---|---|
| **美国 CBRS (SAS)** | $3550\sim 3700\text{ MHz}$ ($150\text{ MHz}$) | 海军雷达、FSS 卫星 | **全球最成熟**：超 $35\text{ 万}$ 台 CBSD 商用，赋能港口/仓储/矿区免牌照私有 5G/LTE 专网 |
| **美国/多国 6 GHz AFC** | $5925\sim 6425$ & $6525\sim 6875\text{ MHz}$ | 固定点对点微波回传链路（FS） | 专为**室外/高功率 Standard Power Wi-Fi 6E/7 AP（$36\text{ dBm}$ EIRP）** 开放，AP 每日查一次 AFC 数据库拿可用信道与功率表 |
| **欧洲 LSA / eLSA** | $2300\sim 2400\text{ MHz}$ / $3.8\sim 4.2\text{ GHz}$ | 无线摄像回传（PMSE）、遥测、卫星 | 双层长期契约式共享（无 GAA 免费层），欧洲正演进至本地低/中功率工业专网频段审批 |

---

## 4. 真实失效边界与企业专网落地避坑

1. **“GAA 免费层无同层防撞保证”导致的园区邻区互扰**：
    在 CBRS 的免费 GAA 层，SAS 只严格保证不干扰主用户和付费 PAL 用户，却**不承诺阻止隔壁仓库也架设一套 GAA 基站和你抢同一段频谱**！高密度工业园区若全挤在 GAA 层，邻厂之间依然会爆发 TDD 上下行时隙不对齐引发的剧烈基站间跨链路干扰（CLI）。关键产线要么拍下本地 PAL 牌照，要么联合邻厂接入同一家 SAS 运营商做 GAA 协同分频。
2. **云端 SAS 断网引发的“心跳超时集体停服”**：
    若工厂唯一一条外网光纤被挖断导致本地所有 CBSD 连续 $60\sim 240\text{ s}$ 连不上云端 SAS，哪怕厂房内部局域网和核心网 UPF 完好无损，基站也必须按 FCC 法规强制关断射频！**工业防断铁律**：接入 SAS 的企业私有专网必须为 SAS 域名网关配备**有线宽带 + 异网公网 4G/5G 双路冗余外网心跳通道**，防止外网断线牵连厂内专网全灭。
3. **动态撤频（Relinquishment）打断硬实时工业闭环**：
    沿海港口部署 CBRS 时，军舰雷达演习触发 DPA 清场，SAS 会命令基站在 $60\text{ s}$ 内切频或降功率。切换频点瞬间终端需要重新接入（中断数百毫秒至数秒），因此**不能把生命安全急停回路孤注一掷押在可能被主用户随时征用的动态共享信道上**，必须保留跨频段备份信道或双连接兜底。

## 参考文献

[1] Federal Communications Commission (FCC), *Code of Federal Regulations, Title 47, Part 96 — Citizens Broadband Radio Service*, 2024.
[2] Wireless Innovation Forum (WInnForum), *Signaling Protocols and Procedures for Citizens Broadband Radio Service (CBRS): Spectrum Access System (SAS) – Citizens Broadband Radio Service Device (CBSD) Interface Technical Specification*, WINNF-TS-0016, V1.2.6, 2021.
[3] M. M. Sohul, M. Yao, T. Yang, and J. H. Reed, "Spectrum access system for the citizen broadband radio service," *IEEE Communications Magazine*, vol. 53, no. 7, pp. 18–25, July 2015.
[4] Wi-Fi Alliance, *Automated Frequency Coordination (AFC) System to AFC Device Interface Specification*, Version 1.4, 2023.
[5] ETSI, *Reconfigurable Radio Systems (RRS); System requirements for operation of Mobile Broadband Systems in the 2 300 MHz - 2 400 MHz band under Licensed Shared Access (LSA)*, TS 103 154, V1.1.1, 2014.
