---
schema_version: '1.0'
id: satellite-iot
title: 卫星物联网：天地一体的连接覆盖
layer: 2
content_type: survey
difficulty: intermediate
reading_time: 18
prerequisites:
  - cellular-iot-evolution-2g-5g
tags:
  - 卫星物联网
  - NTN
  - LEO
  - D2S
  - NB-IoT
  - 天地一体
  - 混合连接
---
# 卫星物联网：天地一体的连接覆盖

## 1. 工程痛点：为什么 80% 地球表面无法靠地面基站解决物联网回传？

地球表面约 $71\%$ 是海洋，剩余 $29\%$ 陆地中又有大量沙漠、极地、深山林区、远洋航线与跨国油气管廊。在这些区域架设地面蜂窝宏站面临不可逾越的物理与经济账：单座偏远地区离网基站（含铁塔、光伏储能电池组与微波/光纤回传）初期建设成本超过 $10\ \text{万}$ 美元，年运维折旧高昂，而覆盖半径内可能仅有几十台水文站或数百头放牧牲畜，每连接月收入（ARPU）不足 $1$ 美元，商业上彻底无解。

**卫星物联网（Satellite IoT）**将无线接入网基站抬升至太空轨道，形成“地面网络保密集热点、卫星网络保广域兜底”的天地一体架构。但在做系统选型时，工程师必须在**轨道高度（LEO / MEO / GEO）、频段选择（VHF/UHF / L / S / Ka）、接入形态（直连 D2S vs 卫星回传网关）以及协议标准（3GPP NTN vs 专有体制）**四个正交维度上精准权衡。

---

## 2. 卫星物联网全景架构与四大核心设计维度

### 2.1 两种端到端接入拓扑：直连（Direct-to-Satellite）与间接汇聚（Satellite Backhaul）

```text
[形态 A: 终端直连卫星 (Direct-to-Satellite, D2S / D2D)]
  电池传感终端 (全向小天线, 23 dBm) ══(L/S/UHF 窄带直连)══► LEO/GEO 卫星 ──► 信关站 ──► IoT 云平台
  特点: 无需部署任何地面网关，适合单兵、孤立集装箱、野生动物、跨洋船舶；但单条消息字节成本高、禁室内使用

[形态 B: 本地汇聚 + 卫星宽带回传 (Indirect / Backhaul)]
  数百台廉价 LoRa/BLE/Zigbee 节点 ──► 太阳能边缘网关 ══(Starlink Ku/Ka 或 GEO VSAT)══► 卫星 ──► 云平台
  特点: 终端沿用几美元超低功耗芯片，几百台设备均摊一条卫星宽带链路费用，适合偏远矿山、农牧场、海上风电平台
```

### 2.2 三类轨道（LEO / MEO / GEO）核心物理指标对比

| 轨道类型 | 典型高度 $h$ | 单向传播时延 | 自由空间损耗（$2\ \text{GHz}$ 天顶） | 多普勒频移 | 全球连续覆盖所需星数 | 物联网核心定位 |
| --- | --- | --- | --- | --- | --- | --- |
| **LEO（低地球轨道）** | $500 \sim 1200\ \text{km}$ | $2 \sim 6\ \text{ms}$ | **$152 \sim 160\ \text{dB}$** | 极大（$\pm 40\text{–}50\ \text{kHz}$） | 数十至数百颗（或十几颗做存储转发） | 低功耗小天线 D2S 直连主力、高速宽带回传（Starlink/OneWeb） |
| **MEO（中地球轨道）** | $8000 \sim 20000\ \text{km}$ | $27 \sim 70\ \text{ms}$ | $176 \sim 184\ \text{dB}$ | 中等（$\pm 5\text{–}15\ \text{kHz}$） | $10 \sim 20$ 颗（如 O3b） | 海上钻井平台、邮轮等高吞吐中继回传，极少做微功耗 D2S |
| **GEO（地球同步轨道）** | $35{,}786\ \text{km}$ | **$120 \sim 140\ \text{ms}$** | **$189.5\ \text{dB}$** | 极小（$< 100\ \text{Hz}$） | 仅 **$3 \sim 4$ 颗**（南北纬 $75^\circ$ 内） | 存量 L/S 波段卫星复用（Inmarsat/Skylo NTN）、固定站低速监测 |

### 2.3 工作频段物理特性与降雨衰减约束

* **UHF / VHF（$137\text{–}400\ \text{MHz}$）与 Sub-GHz ISM（$868/915\ \text{MHz}$）**：自由空间损耗最低、基本无雨衰、绕射能力最好，但可用频谱极窄（几十至几百 $\text{kHz}$），且地面工业电磁干扰与星载天线物理尺寸偏大。
* **L 波段（$1\text{–}2\ \text{GHz}$）与 S 波段（$2\text{–}4\ \text{GHz}$）**：**3GPP NTN 与商用卫星 IoT 的黄金频段**（如 Band n255/n256）。几乎不受暴雨衰减影响（雨衰 $< 0.2\ \text{dB}$），同时天线尺寸可缩至几厘米贴片塞进普通终端。
* **Ku（$12\text{–}18\ \text{GHz}$）与 Ka 波段（$26.5\text{–}40\ \text{GHz}$）**：拥有数 $\text{GHz}$ 宽带资源，适合宽带回传网关，但**降雨衰减剧烈**（暴雨下 Ka 波段雨衰可达 $10\text{–}25\ \text{dB}$），且必须采用大口径或高功耗相控阵定向天线，不适合纽扣电池终端直连。

---

## 3. 不跳步手算算例：偏远牧场 200 台终端选“每台直连卫星 (D2S)”还是“LoRa 汇聚 + 卫星回传”的 3 年 TCO 与链路账本？

某偏远草原牧场方圆 $8\ \text{km} \times 8\ \text{km}$，需部署 $N = 200$ 个固定饮水槽水位/水质及围栏门磁传感器（非大范围跨区游走），每台每小时上报 $30\ \text{Bytes}$ 状态，运行 $3$ 年（$36$ 个月）。比较两种工程架构的链路预算与总拥有成本（TCO）：

### 3.1 方案一：200 台终端全部采用 D2S 卫星直连（3GPP Rel-17 GEO/LEO NTN 模组）

* **硬件成本**：支持 GNSS + 卫星 NTN 的双模模组及右旋圆极化（RHCP）陶瓷天线单套比普通 LoRa 贵约 $28$ 美元（单节点总 BOM $45$ 美元），$200$ 台硬件成本 $= 200 \times 45 = \mathbf{9{,}000\ \text{美元}}$。
* **流量与资费**：每台每月发 $24 \times 30 \times 30\ \text{B} = 21.6\ \text{KB}$（计入协议头约 $35\ \text{KB/月}$）；商用卫星 IoT 最低月套餐按 $2.5\ \text{美元/台/月}$ 计，36 个月总资费 $= 200 \times 2.5 \times 36 = \mathbf{18{,}000\ \text{美元}}$。
* **3 年总成本 $\text{TCO}_1$**：$9{,}000 + 18{,}000 = \mathbf{27{,}000\ \text{美元}}$（且所有装在铁皮水槽盖下方的节点都必须额外拉外置馈线引出露天顶面！）。

### 3.2 方案二：200 台 Sub-GHz LoRaWAN 节点 + 1 座高点太阳能 LoRa 网关（配 1 套卫星宽带/中速回传）

* **先核验地面汇聚链路预算（$470\ \text{MHz}$，半径 $R = 5.66\ \text{km}$ 对角线距离）**：
    - 节点发射 $14\ \text{dBm}$ + 天线 $2\ \text{dBi}$，网关立杆高 $15\ \text{m}$ 配 $6\ \text{dBi}$ 玻璃钢全向天线；
    - 草原开阔地 $470\ \text{MHz}$ 实测近似双射线/Okumura-Hata 农村路损（$5.66\ \text{km}$）：$\text{PL} \approx 101.0 + 18\ \text{dB (地形起伏余量)} = 119.0\ \text{dB}$；
    - 网关接收功率 $P_{\text{rx}} = 14 + 2 + 6 - 119.0 = -97.0\ \text{dBm}$；对比 LoRa SF10 ($125\ \text{kHz}$) 接收灵敏度 $-132\ \text{dBm}$，留有高达 **$35.0\ \text{dB}$ 富余链路裕度**！单座网关即可无死角覆盖全场 $200$ 台节点。
* **核算 3 年总成本 $\text{TCO}_2$**：
    - $200$ 台 LoRa 传感器单套 BOM $14$ 美元 $\implies 2{,}800\ \text{美元}$；
    - $1$ 座离网太阳能 LoRaWAN 网关 + 卫星回传终端（含立杆、$100\ \text{W}$ 光伏板与磷酸铁锂电池箱）$\implies 1{,}600\ \text{美元}$；
    - $1$ 条汇聚卫星回传月租（全场总流量仅 $200 \times 35\ \text{KB} = 7\ \text{MB/月}$，商用低速卫星数据套餐约 $50\ \text{美元/月}$）$\implies 50 \times 36 = 1{,}800\ \text{美元}$。
    - **3 年总成本 $\text{TCO}_2$**：$2{,}800 + 1{,}600 + 1{,}800 = \mathbf{6{,}200\ \text{美元}}$（**直降 $77\%$**！）。

* **选型铁律推导**：设单节点 D2S 相比本地节点的 3 年综合增量成本为 $\Delta C_{\text{node}}$（本例为 $121$ 美元），单座太阳能汇聚网关+卫星回传 3 年成本为 $C_{\text{gw}}$（本例为 $3{,}400$ 美元）。盈亏平衡节点密度阈值为：

    $$N^* = \left\lceil \frac{C_{\text{gw}}}{\Delta C_{\text{node}}} \right\rceil = \left\lceil \frac{3{,}400}{121} \right\rceil = \mathbf{29\ \text{台}}$$

    **工程结论**：凡是集中在 $10\ \text{km}$ 半径内、节点数 $> 30$ 台的固定场站，必选“本地 LPWAN + 卫星回传”；凡是高度分散、跨国/跨海自由流动的单体资产（集装箱、远洋浮标、单兵救援信标），必选“D2S 卫星直连”。

---

## 4. 两大技术路线演进：3GPP NTN 标准化 vs 专有卫星体制

1. **3GPP NTN（Rel-17 / Rel-18 / Rel-19）**：统一手机与物联网芯片基带，依托规模经济将模组单价压向 $10$ 美元以下，允许运营商通过一张 eSIM 卡实现“地面蜂窝优先、无网自动漫游至卫星”。Rel-18/19 进一步推进星载再生载荷（gNB 上星）、增强移动性切换与高频段（Ka 波段）支持。
2. **专有低功耗体制（Iridium / Kinéis / LR-FHSS / Swarm）**：摆脱 3GPP 复杂控制面信令与强制 GNSS 约束，可在无 GNSS 定位下直接发超短非同步突发包（单包仅耗几毫焦），在极低功耗野生动物项圈、军工/海事高可靠专用频段仍具不可替代性。

---

## 5. 真实失效边界与工程踩坑点

1. **太阳能汇聚网关的“单点失效”与冬季连阴雪断电**：
    采用“本地汇聚 + 卫星回传”时，若全矿区仅立 $1$ 座网关，雷击、光伏板积雪或锂电池在 $-30\ ^\circ\text{C}$ 低温下放电失效会导致 $200$ 台设备同时失联；关键场站必须配置双网关异地冗余与低温钛酸锂/铅碳电池。
2. **跨国落地牌照（Landing Rights）的法律红线**：
    无线电频谱主权属于各国政府。即便低轨卫星每 95 分钟飞过全球每一个国家上空，未经当地电信监管机构（如中国工信部、美国 FCC、印度 DoT）批准落地许可，终端在该国境内向境外星座发射射频信号属于非法设台行为。出海产品设计前必须核对目标卫星服务商的**合法覆盖国别清单（Country Authorization Matrix）**。

---

## 参考文献

1. 3GPP TR 38.811, *Study on New Radio (NR) to Support Non-Terrestrial Networks*, V15.4.0, Sept. 2020.
2. 3GPP TR 36.763, *Study on NB-IoT / eMTC Support for Non-Terrestrial Networks (NTN)*, V17.0.0, June 2021.
3. Marco Centenaro et al., "A Survey on Technologies, Standards and Open Challenges in Satellite IoT," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 3, pp. 1693–1720, 2021.
4. ITU-R Recommendation P.618-13, *Propagation Data and Prediction Methods Required for the Design of Earth-Space Telecommunication Systems*, International Telecommunication Union, Dec. 2017.
