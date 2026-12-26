---
schema_version: '1.0'
id: cognitive-radio-spectrum
title: 认知无线电与动态频谱共享
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 24
prerequisites: UNKNOWN
tags:
  - 认知无线电
  - 动态频谱共享
  - CBRS
  - SAS
  - TVWS
  - 频谱感知
  - DSA
---
# 认知无线电与动态频谱共享

## 1. 工程痛点：静态专属频谱拍卖太贵，非授权 ISM 频段又毫无干扰保障

建设港口、矿山或大型工厂的工业专网时，企业面临一条频谱鸿沟：
- **向电信监管机构购买全国性专属授权频谱（Licensed Spectrum）**：单块中频段频谱拍卖动辄数十亿美元，普通工业企业根本买不起；
- **挤进 $2.4 / 5\text{ GHz}$ 非授权 ISM 频段（Wi-Fi / LoRa）**：免牌照免费用，但隔壁仓库的无线摄像头或叉车热点随时可以把信道占满，没有任何法规级别的抗干扰保护。

**动态频谱共享（Dynamic Spectrum Sharing, DSS / DSA）**打破了“要么花天价独占、要么零保护混战”的二元对立，通过云端频谱协调数据库（SAS）与三层分级准入机制，把军用雷达、卫星地球站与模拟电视的闲置授权频谱在安全可控的前提下按区域、按小时开放给工业专网与物联网使用。

---

## 2. 三大主流动态共享范式与美国 3.5 GHz CBRS 三层架构

### 2.1 三类频谱共享物理模型

| 共享范式 | 物理干扰控制规则 | 典型工程代表 | 终端硬件复杂度 |
|----------|------------------|--------------|----------------|
| **Interweave（穿插式/频谱空洞）** | 仅在主用户**未占用**的时间或地理空隙发射，主用户一出现立刻让道 | TVWS 电视白频谱、Wi-Fi 5GHz DFS 气象雷达避让 | 低~中 |
| **Underlay（衬底式/功率红线）** | 与主用户同时同频发射，但把发射功率谱密度压到极低干扰温度红线以下 | **UWB（$-41.3\text{ dBm/MHz}$）**、扩频衬底通信 | 低（但覆盖距离受限） |
| **Overlay（覆盖式/协作编码）** | 次级用户已知主用户码本，用脏纸编码或中继协作抵消自身对主用户的干扰 | 学术前沿理论模型 | 极高（尚未商用） |

### 2.2 全球最成熟的商用范式：CBRS（$3550 \sim 3700\text{ MHz}$）三层分级与 SAS 架构

美国 FCC 划出 $150\text{ MHz}$ 的 $3.5\text{ GHz}$ 频段（CBRS，3GPP Band 48）作为工业私有 LTE/5G 专网黄金频谱，采用**三层严格抢占优先级 + 云端频谱访问系统（SAS）**：

```text
+------------------------------------------------------------------------------+
| Tier 1: 原有授权用户 (Incumbent Access) — 海军舰载雷达、固定卫星地球站       |
|         拥有绝对最高优先级；由海岸线专用环境感知探针网络 (ESC) 实时监测雷达  |
+-------------------------------------+----------------------------------------+
                                      │ ESC 检测到雷达活动 ──► 60秒内强制清空对应频段
                                      ▼
+------------------------------------------------------------------------------+
| Tier 2: 优先接入许可 (PAL, Priority Access License) — 按县级拍卖的 10MHz 频块|
|         港口/大型工厂以低廉区域价购得，受 SAS 保护免受第三层同频干扰         |
+-------------------------------------+----------------------------------------+
                                      ▼  (未使用的 PAL 频块与剩余频谱动态开放)
+------------------------------------------------------------------------------+
| Tier 3: 通用授权接入 (GAA, General Authorized Access) — 免费“类非授权”准入  |
|         无需拍卖牌照，但每台基站 (CBSD) 必须经 HTTPS 向 SAS 注册并定时领心跳 |
+------------------------------------------------------------------------------+
```

**核心工作流（WINNF WinnForum 接口）**：每台 CBRS 小基站（CBSD）开机后**严禁擅自发射射频信号**，必须先通过固定宽带向认证的云端 **SAS（Spectrum Access System）** 提交 GPS 坐标、挂高、天线方位角与功率档位（Cat A 室内 $\le 30\text{ dBm/10MHz}$，Cat B 室外 $\le 47\text{ dBm/10MHz}$）。SAS 结合三维地形传播模型（ITM 传播计算）核算对所有周边一级/二级用户的聚合干扰不超过红线后，才签发带有效期的频谱授权（Grant）；CBSD 必须每隔 $60 \sim 240\text{ s}$ 向 SAS 续签心跳，一旦心跳超时或收到 `SUSPEND` 指令，必须在 **60 秒内强制关闭射频发射**！

---

## 3. 定量算例：聚合干扰温度（Interference Temperature）与 CBRS 保护区半径核算

设沿海某一级军用雷达接收机在 $3.6\text{ GHz}$ 的允许最大同频聚合干扰门限为 $I_{\max} = -144\text{ dBm/MHz}$（即保护 $10\text{ MHz}$ 带宽内总干扰不超过 $I_{\text{tot}} = -144 + 10\log_{10}(10) = \mathbf{-134\text{ dBm}}$）。

某港口计划在距雷达监测点 $d$ 处部署 $N = 10$ 台同频室外 Cat B 工业专网小基站（每台发往雷达方向的等效全向辐射功率 $\text{EIRP} = +40\text{ dBm/10MHz}$，雷达接收天线旁瓣增益 $G_r = 0\text{ dBi}$）：
1. **10 台基站功率累加的聚合抬升**：若均处于相近距离，10 台基站不相关功率叠加比单台高 $10\log_{10}(10) = \mathbf{+10\text{ dB}}$，等效总发射功率 $\text{EIRP}_{\text{agg}} = 40 + 10 = +50\text{ dBm}$；
2. **所需最小路径损耗 $\text{PL}_{\min}$**：

    $$\text{PL}_{\min} = \text{EIRP}_{\text{agg}} + G_r - I_{\text{tot}} = 50 + 0 - (-134) = \mathbf{184\text{ dB}}$$

3. **对比自由空间 vs 实际绕射地形**：仅靠自由空间（$3.6\text{ GHz}$ 在 $100\text{ km}$ 处 $\text{FSPL} \approx 143.6\text{ dB}$）远不够 $184\text{ dB}$，因此 SAS 必须结合地球曲率与山体地形绕射损耗（ITM 模型增加 $40+\text{ dB}$）精准划定动态保护区（DPA）——如果靠传统静态“一刀切”半径，整片沿海城市 $150\text{ km}$ 内都无法用该频段；而靠 **SAS + ESC 实时感知**，只有当军舰雷达真实驶入并开机时，才短暂撤回该方向小基站的 Grant（可平滑切换至未受影响的相邻 $20\text{ MHz}$ 信道），平时释放出超过 **$90\%$ 的时空频谱利用率**！

---

## 4. 失效边界与工程部署约束

1. **SAS 广域网断连导致本地专网“自杀关射频”风险**：由于法规强制要求 CBSD 周期性续签 SAS 心跳，若工厂外网宽带意外中断超过心跳宽限期（数分钟），哪怕车间内本地 5G 核心网（UPF）完好无损，CBSD 也会依法自动关闭射频发射导致全场 AGV 停摆！工业关键专网必须为 SAS 通道配置双运营商有线+蜂窝冗余回传。
2. **区域法规不可直接跨国照搬**：CBRS 是美国 FCC 独有制度；欧洲（德国 3.7–3.8 GHz、英国 Shared Access 3.8–4.2 GHz）与中国（工信部 5925–6125 MHz 工业专网试点及运营商共建共享）采用的是地方专用频谱申领模式而非 SAS 动态抢占，跨国出海设备必须按目标国频段与法规认证选型。

---

## 参考文献

[1] FCC, *47 CFR Part 96 — Citizens Broadband Radio Service (CBRS)*, Federal Communications Commission, 2015–2023.  
[2] Wireless Innovation Forum (WInnForum), *Signaling Protocols and Procedures for Citizens Broadband Radio Service (CBRS): Spectrum Access System (SAS) – CBSD Interface Technical Specification (WINNF-TS-0016)*, v1.2.6, 2022.  
[3] S. Haykin, "Cognitive Radio: Brain-Empowered Wireless Communications," *IEEE Journal on Selected Areas in Communications*, vol. 23, no. 2, pp. 201–220, Feb. 2005.
