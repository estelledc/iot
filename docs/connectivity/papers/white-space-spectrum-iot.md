---
schema_version: '1.0'
id: white-space-spectrum-iot
title: 电视白频谱TVWS在IoT中的大范围连接
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - cognitive-radio-spectrum
tags:
  - TVWS
  - 白频谱
  - 认知无线电
  - 地理位置数据库
  - IEEE-802.22
  - 农村覆盖
  - LPWAN
---
# 电视白频谱TVWS在IoT中的大范围连接

## 1. 工程痛点：广袤农林与偏远乡村的“中高速宽带物联网回传真空”

在偏远大型农场（数千公顷无人机高清遥感图传、自动拖拉机监控）、林区视频防火监测与偏远风电场中，现有通信技术存在明显的带宽-距离断层：

* **$2.4/5\ \text{GHz}$ Wi-Fi 与微波点对点回传**：在树冠茂密、丘陵起伏的非视距（NLOS）农村环境中，穿透树林衰减高达 $15\text{–}30\ \text{dB}$，几十米就断链；
* **Sub-GHz LoRa / Sigfox**：虽然能打 $10\ \text{km}$，但带宽仅 $125\ \text{kHz}$、速率几 $\text{kbps}$，完全传不了监控视频或农场边缘汇聚的多路高频数据流；
* **拉设光缆或建 4G/5G 宏站**：每公里光缆施工与铁塔维护在人烟稀少的广袤农田根本无法收回投资。

与此同时，地面模拟电视向数字电视（DTV）切换后，在黄金 **VHF/UHF 频段（$470\ \text{MHz} \sim 790\ \text{MHz}$）** 的农村地区留下了大片未被当地电视台占用的空闲电视频道（每频道宽 $6\ \text{MHz}$ [北美] 或 $8\ \text{MHz}$ [欧洲/中国]）以及相邻电视台之间的地理保护带——这就是**电视白频谱（TV White Spaces, TVWS）**，兼得“Sub-GHz 超强穿林绕射力”与“数十 $\text{MHz}$ 宽带吞吐能力”。

---

## 2. TVWS 动态频谱合规架构：为什么监管放弃“纯频谱感知”，强制转向地理位置数据库（WSDB）？

早期认知无线电理论设想让终端自己监听电视信号强弱来判断信道是否空闲（纯频谱感知 Spectrum Sensing），但美国 FCC（Part 15 Subpart H）与英国 Ofcom 在外场实测后发现：**隐藏主用户问题（Hidden Incumbent Problem）在工程上无解**——若白频谱基站恰好躲在山坡或混凝土谷仓后，它听不到 $40\ \text{km}$ 外微弱的 DTV 广播信号（低于 $-114\ \text{dBm}$），误判信道空闲而满功率发射，结果把山坡另一侧正常看电视的村民画面彻底干扰雪花！

因此，全球 TVWS 商用法规统一确立了**“云端地理位置数据库（White Space Database, WSDB）强制查询 + 严格邻道发射模板”**架构：

```text
TVWS 固定主基站 (Fixed WSD, 内置高精度 GPS)
  │─── 1. 每 24 小时 (或移动超 50m 时) 通过回传网向 FCC/Ofcom 认证 WSDB 上报精确经纬度与天线挂高 HAAT
  │◄── 2. WSDB 结合地形数字高程模型 (ITM) 与 DTV 发射塔台账，返回合法可用频道清单 + 各频道最大允许 EIRP！
  │
  ▼ (仅在授权频道内工作，默认 Mode I 从属终端无须直连数据库，由已获授权的 Mode II 主基站统一调度)
广域农田/林区无线回传 (IEEE 802.22 WRAN / IEEE 802.11af "Super Wi-Fi") ◄──► 边缘 IoT 汇聚节点 / 农机终端
```

### 2.1 两大核心 IEEE TVWS 标准对比

* **IEEE 802.22（WRAN，无线区域网）**：面向广域点对多点农村宽带与农业骨干回传，物理层采用 OFDMA（$6/7/8\ \text{MHz}$ 信道，最高支持多信道绑定），基站最大 EIRP 可达 **$4\ \text{W}\ (36\ \text{dBm})$**（特定农村高增益固定站最高可达 $10\text{–}16\ \text{W}$），单站标称覆盖半径 **$10\ \text{km} \sim 30\ \text{km}$**，单 $6\ \text{MHz}$ 信道峰值速率约 $18\text{–}22\ \text{Mbps}$。
* **IEEE 802.11af（“Super Wi-Fi”）**：将标准 Wi-Fi 802.11ac 物理层时钟降频适配到 $6/7/8\ \text{MHz}$ 电视频道（单流最高约 $26.7\ \text{Mbps}$，4 信道绑定 + 4×4 MIMO 可超 $400\ \text{Mbps}$），复用成熟 Wi-Fi MAC 栈但将覆盖距离从几十米拉远至 **$1\ \text{km} \sim 5\ \text{km}$**。

---

## 3. 不跳步手算算例：$600\ \text{MHz}$ TVWS（$6\ \text{MHz}$ 带宽）vs $2.4\ \text{GHz}$ Wi-Fi 在丘陵林区 $5\ \text{km}$ 回传的链路生死对比

* **场景设定**：林区防火铁塔（天线挂高 $h_t = 30\ \text{m}$）向 $d = 5.0\ \text{km}$ 外山坳里的边缘摄像头+传感汇聚站（天线挂高 $h_r = 5\ \text{m}$，中间隔着 $200\ \text{m}$ 宽针叶林带）建立 $4\ \text{Mbps}$ 中速双向无线回传。
* **给定参数**：
    - 两者发射等效全向辐射功率同取 FCC 固定点对多点典型上限 $\text{EIRP} = 36\ \text{dBm}$（$4\ \text{W}$），接收端全向天线增益 $G_r = 6\ \text{dBi}$，接收机噪声系数 $\text{NF} = 6.0\ \text{dB}$；
    - 两种方案在 $6\ \text{MHz}$ 与 $20\ \text{MHz}$ 带宽下跑 QPSK 码率 $1/2$（所需 $\text{SNR}_{\min} = 5.0\ \text{dB}$，均远满足 $4\ \text{Mbps}$ 需求）；
    - 参考 **ITU-R P.833-10 植被穿透衰减经验模型**（$200\ \text{m}$ 林带附加衰减）：$600\ \text{MHz}$ 约 **$L_{\text{veg, 600}} = 12.0\ \text{dB}$**，$2450\ \text{MHz}$ 飙升至 **$L_{\text{veg, 2.4G}} = 28.0\ \text{dB}$**；丘陵阴影衰落余量同取 $10.0\ \text{dB}$。

1. **核算 $600\ \text{MHz}$ TVWS（$B = 6\ \text{MHz}$）链路预算**：
    - 自由空间损耗（$d = 5\ \text{km}$）：

        $$\text{FSPL}_{600} = 32.45 + 20\log_{10}(600) + 20\log_{10}(5.0) = 32.45 + 55.56 + 13.98 = \mathbf{101.99\ \text{dB}}$$

    - 接收信号功率：$P_{\text{rx, 600}} = 36 + 6 - 101.99 - 12.0 - 10.0 = \mathbf{-81.99\ \text{dBm}}$；
    - $6\ \text{MHz}$ 带宽下接收灵敏度：

        $$P_{\text{sens, 600}} = -174 + 10\log_{10}(6 \times 10^6) + 6.0 + 5.0 = -174 + 67.78 + 11.0 = \mathbf{-95.22\ \text{dBm}}$$

    - **TVWS 剩余链路裕度**：$-81.99 - (-95.22) = \mathbf{+13.23\ \text{dB}}$（穿过 $200\ \text{m}$ 森林跨越 $5\ \text{km}$ 后仍可稳定传输 $6\ \text{Mbps}$ 高清回传流！）。

2. **核算 $2.45\ \text{GHz}$ Wi-Fi（$B = 20\ \text{MHz}$）链路预算**：
    - 自由空间损耗：$\text{FSPL}_{2450} = 32.45 + 67.78 + 13.98 = \mathbf{114.21\ \text{dB}}$（多亏 $12.22\ \text{dB}$）；
    - 接收信号功率：$P_{\text{rx, 2.4G}} = 36 + 6 - 114.21 - 28.0 - 10.0 = \mathbf{-110.21\ \text{dBm}}$；
    - $20\ \text{MHz}$ 带宽下接收灵敏度：$P_{\text{sens, 2.4G}} = -174 + 73.01 + 6.0 + 5.0 = \mathbf{-89.99\ \text{dBm}}$（更宽的噪声带宽又多亏 $5.23\ \text{dB}$！）；
    - **$2.4\ \text{GHz}$ 链路裕度**：$-110.21 - (-89.99) = \mathbf{-20.22\ \text{dB}}$（彻底淹没在噪声底之下，综合比 TVWS 惨输 **$33.45\ \text{dB}$**！）。

---

## 4. TVWS 农村广域回传 vs 替代方案对比

| 技术方案 | 非视距穿林能力 | 典型单跳覆盖与带宽 | 频谱使用费 | 核心短板 |
| --- | --- | --- | --- | --- |
| **TVWS (802.22 / 802.11af)** | **极强**（$470\text{–}790\ \text{MHz}$） | $5\text{–}15\ \text{km}$，$5\text{–}20\ \text{Mbps}$ | 免牌照费（仅少量 WSDB 年费） | 芯片产量极小导致设备贵、跨国法规碎片、城市无空闲频道 |
| **私有 $5.8\ \text{GHz}$ 微波网桥** | 极弱（必须严格清澈视距 LOS） | $10\text{–}30\ \text{km}$，$100\text{–}500\ \text{Mbps}$ | 免费 ISM | 一排高树或一座土丘就能彻底阻断 |
| **私有 Sub-GHz LoRa / Wi-SUN** | 极强 | $3\text{–}15\ \text{km}$，$0.3\text{–}300\ \text{kbps}$ | 免费 ISM | 带宽太窄，无法承载视频与农机宽带回传 |
| **LEO 卫星宽带回传 (Starlink)** | 需对空开阔视野 | 全球任意地点，$50\text{–}200\ \text{Mbps}$ | 较高（月租 $50\text{–}150$ 美元） | 持续月租高、终端功耗 $40\text{–}80\ \text{W}$ 吃太阳能板 |

---

## 5. 真实失效边界与商业化落地瓶颈

1. **大中城市几乎没有“白频谱”，且 5G $600/700\ \text{MHz}$ 黄金频段重耕持续蚕食空间**：
    TVWS 仅在电视台稀疏的偏远乡村拥有 $5 \sim 15$ 个连续空闲频道；在北上广深、纽约、伦敦等大城市，UHF 频段被数字电视、无线话筒（PMSE）与新拍卖的 5G $700\ \text{MHz}$ 广电/运营商频段塞得水泄不通，几乎查不到可用频道。
2. **极其严苛的邻道泄漏比（ACLR）硬件滤波代价**：
    为了防止紧挨着在播电视台的 TVWS 基站干扰电视机，FCC 强制要求 TVWS 发射机在紧邻频道上的带外功率谱密度压低至 **$-72.8\ \text{dBm} / 100\ \text{kHz}$** 以下（ACLR 要求高达 **$55\text{–}70\ \text{dB}$**！）。这使得普通低成本功放必须大幅功率回退（Back-off）并配昂贵的高线性度可调腔体滤波器，推高了设备单价与功耗——因此 TVWS 适合做**农场/林区边缘汇聚骨干回传**，绝不适合直接塞进几美元的电池终端里。

---

## 参考文献

1. Federal Communications Commission (FCC), *Title 47 CFR Part 15 Subpart H — Television Band Devices (White Space Devices)*, Electronic Code of Federal Regulations, 2022.
2. IEEE Std 802.22-2019, *IEEE Standard for Information Technology — Cognitive Wireless RAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications*, IEEE, 2019.
3. IEEE Std 802.11af-2013, *Amendment 5: Television White Spaces (TVWS) Operation*, IEEE, Feb. 2014.
4. ITU-R Recommendation P.833-10, *Attenuation in Vegetation*, International Telecommunication Union, Sept. 2021.
5. Adriana B. Flores, Ryan E. Guerra, Edward W. Knightly, Peter Ecclesine, and Santosh Pandey, "IEEE 802.11af: A Standard for TV White Space Spectrum Sharing," *IEEE Communications Magazine*, vol. 51, no. 10, pp. 92–100, Oct. 2013.
