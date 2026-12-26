---
schema_version: '1.0'
id: private-5g-networks
title: 私有 5G 网络在工业 IoT 中的部署
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - 5g-private-network-industrial-iot
  - cellular-iot-evolution-2g-5g
tags:
  - 私有5G
  - URLLC
  - 网络切片
  - CBRS
  - SA组网
  - 工业物联网
  - 边缘核心网
---
# 私有 5G 网络在工业 IoT 中的部署

如果说 [5G 专网在工业 IoT 中的部署模式](5g-private-network-industrial-iot.md) 解决了“核心网 `UPF` 与控制面摆在哪里”的架构划分问题，那么真正把一台台私有 5G 小基站（Pico-gNB / pRRU）吊装进充满大型龙门吊、钢卷货架和焊接电弧的重型制造车间时，射频与系统工程师立刻要回答三个实打实的落地硬问题：
1. **没有电信运营商天价拍卖的全国牌照，企业合法的专网无线频谱从哪来、怎么防干扰？**
2. **车间上百台 AGV 与 4K 工业视觉相机同时往上传流，单站上行容量怎么算、小基站间距按什么传播模型布点？**
3. **面对单价便宜十倍的企业级 Wi-Fi 6 AP，到底在什么定量边界下才值得掏钱上私有 5G SA？**

本文直接从全球工业专网频谱动态共享协议（以美国 CBRS `n48` 三级 SAS 与德/日/中本地牌照为例）、3GPP TR 38.901 `InF` 金属厂房信道损耗手算、上行增强型 TDD 时隙容量规划以及与 Wi-Fi 6 的移动切换定量对比切入，给出完整的工程设计账本。

---

## 1. 全球工业私有 5G 频谱制度与 CBRS 三级动态共享协议

无线电频谱是受国家法律严格管控的排他性物理资源。企业不能像买一台 Wi-Fi 路由器那样随便买台 5G 基站插电发射授权频段，否则当日就会触发无线电管理委员会干扰查处。全球主要工业国为此开辟了截然不同的**企业本地专网频谱通道**：

| 国家 / 监管机构 | 专网主力 5G 频段 (3GPP Band) | 带宽规模 | 准入与分配机制 | 功率上限与工程特征 |
|---|---|---|---|---|
| **德国 (BNetzA)** | **$3700\text{--}3800\text{ MHz}$** (`n78` 顶段) | $100\text{ MHz}$ | **园区地理围栏本地直批牌照**（按带宽 $\times$ 年限 $\times$ 厂区平方公里公式透明计费，数千欧元即可获批） | 厂界内独占免干扰，宝马、博世、西门子等超 350 家工厂已建独立 `SNPN` |
| **美国 (FCC)** | **$3550\text{--}3700\text{ MHz}$** (**CBRS `n48`**) | $150\text{ MHz}$ | **SAS 三级动态频谱共享**（原住民军用雷达 $>$ `PAL` 县级优先牌照 $>$ `GAA` 免牌照普惠接入） | 室内 Cat-A 基站限 $+30\text{ dBm}/10\text{ MHz}$；室外 Cat-B 达 $+47\text{ dBm}/10\text{ MHz}$ |
| **日本 (MIC)** | **$4600\text{--}4900\text{ MHz}$** (`n79`) 及 $28\text{ GHz}$ (`n257`) | $300\text{ MHz}$ (Sub-6) | **Local 5G 企业园区牌照制**（允许制造厂、港口、自治体单独申请建筑红线内使用） | 彻底与全国四大运营商公网频段物理错开，允许自由定制上行 TDD 帧！ |
| **中国 (MIIT)** | **$5925\text{--}6125\text{ MHz}$ / $24.75\text{--}25.15\text{ GHz}$**（专网）及运营商 **$4.9\text{ GHz}$ (`n79`)** | $200\text{ MHz}$ / $400\text{ MHz}$ | 工信部核发**工业互联网企业专用频率许可证**（如中国商飞首张 5G 工业专网证），或与运营商合建 `n79` 异频室分专网 | `n79` 与室外 `n78`/700M 公网完全异频无干扰，是国内重工车间首选 |

### 1.1 CBRS `n48` 三级 SAS 动态频谱避让状态机解析

以全球私有 5G 部署量极高的 **CBRS（Citizens Broadband Radio Service）** 为例，由于美国海军舰载相控阵雷达仍偶尔在沿海使用 $3.55\text{--}3.70\text{ GHz}$，FCC 设计了“**环境感知传感器（ESC） + 云端频谱接入系统（SAS） + 公民宽带无线电设备（CBSD，即私有 5G 基站）**”实时闭环：

```text
沿海 ESC 雷达监测站 ──(检测到军舰雷达脉冲!)──► 云端 SAS 频谱调度中心 (Google / Federated Wireless)
                                                       ▲  │
        1. HTTPS/TLS 注册经纬度/天线高度/功率类别 ─────┘  │ 2. Grant 授权可用 10 MHz 频点组合
        3. 每 60~240 秒必须发 Heartbeat 心跳续租! ◄───────┘    (若军舰靠近，Heartbeat 立即返回
           [企业车间 CBSD (私有 5G gNB)]                        SUSPEND_GRANT 强制 300 秒内退频切换!)
```

- **Tier 1（原住民 Incumbent）**：军用雷达与固定卫星地球站，拥有最高生杀大权；
- **Tier 2（优先接入牌照 `PAL`）**：在 $3550\text{--}3650\text{ MHz}$ 内按县级行政区拍卖最多 7 张 $10\text{ MHz}$ 牌照，免受同级及下级抢占；
- **Tier 3（一般授权接入 `GAA`）**：至少保底留出 **$80\text{ MHz}$**（及任何闲置的 PAL 频段）供任意工厂免费注册使用！任何一台私有 5G 基站（CBSD）断网失去 SAS 心跳授权超过 `grantExpireTime`（通常 $60\sim 240\text{ s}$），射频功放必须依法自动静默停发。

---

## 2. 车间上行容量与金属厂房覆盖布点不跳步手算

消费级公网 85% 流量是手机刷视频（重下行、轻上行）；**工业物联网恰好完全倒挂——80% 以上的流量是车间高清视觉检测与激光雷达点云往边缘服务器回传（重上行、轻下行）**！如果照抄公网基站规划公式，建成当天就会遭遇上行严重拥塞。

### 2.1 算例一：汽车焊装车间 $461\text{ Mbps}$ 持续上行容量核算（`DDDSU` vs 私有 `DSUUU`）

设某座长 $180\text{ m} \times$ 宽 $120\text{ m}$（面积 $21,600\,\text{m}^2$，层高 $12\text{ m}$）的汽车焊装车间内并发运行两类核心无线设备：
- **50 台激光 SLAM 导航重载 AMR 物料车**：每台实时回传点云抽稀图、双目避障流与运动状态，持续上行码率 $2.5\text{ Mbps} \implies 50 \times 2.5 = \mathbf{125.0\text{ Mbps}}$；
- **14 工位柔性焊缝 4K 高速线阵 AOI 视觉质检台**：每台焊完一帧立刻突发上传无损压缩图像流，持续等效上行码率 $24.0\text{ Mbps} \implies 14 \times 24.0 = \mathbf{336.0\text{ Mbps}}$；
- **全车间并发持续上行总吞吐刚需**：$R_{\text{UL,req}} = 125.0 + 336.0 = \mathbf{461.0\text{ Mbps}}$（另需预留 $25\%$ 突发安全余量，即目标设计上行总容量 **$\ge 576\text{ Mbps}$**）。

假设车间获批使用 **$100\text{ MHz}$ TDD 专网带宽**（$\mu=1$，$\Delta f = 30\text{ kHz}$，有效占用 $273\text{ PRBs} = 98.28\text{ MHz}$）。计入车间边缘终端非理想信噪比、小区间干扰与工业终端 2 发 4 收上行多用户空分复用（UL MU-MIMO），单小区全时段满符号基准平均上行频谱效率实测典型值为 **$\overline{\eta}_{\text{UL}} = 3.8\text{ bit/s/Hz/cell}$**（扣除 $\text{OH}_{\text{UL}} = 8\%$ 控制导频开销）：

1. **错误方案：直接沿用公网标准 `DDDSU` 帧结构（$2.5\text{ ms}$ 周期，共 $5 \times 14 = 70$ 个符号）**：
   3 个下行时隙（$42\text{ D}$）$+$ 1 个特殊时隙（`10D : 2G : 2U`）$+$ 1 个上行时隙（$14\text{ U}$），全周期真正分给上行的符号占比仅为：

$$\alpha_{\text{UL,DDDSU}} = \frac{14 + 2}{70} = \frac{16}{70} = \mathbf{22.86\%}$$

   单个 $100\text{ MHz}$ 小区的实际上行可用净容量仅为：

$$C_{\text{UL,DDDSU}} = 98.28\text{ MHz} \times 3.8\text{ bps/Hz} \times 0.2286 \times (1 - 0.08) = \mathbf{78.5\text{ Mbps/小区！}}$$

   为了撑起 $576\text{ Mbps}$ 车间总需求，**必须在两万平米车间里硬塞进 $\lceil 576 / 78.5 \rceil = \mathbf{8\text{ 个独立基带分裂小区}}$**！而在毫无隔墙遮挡的开敞厂房内塞入 8 个同频 $100\text{ MHz}$ 小区，严重的邻区同频上行干扰会把 $\overline{\eta}_{\text{UL}}$ 腰斩至 $1.8\text{ bps/Hz}$ 以下，陷入“越加站干扰越大、容量越不够”的死循环。

2. **正确方案：异频隔离私有 5G（如 `n79` $4.9\text{ GHz}$）重配为上行主导帧 `DSUUU`**：
   将 $2.5\text{ ms}$ 周期重配为：1 个下行时隙（$14\text{ D}$，足够承载全部 PLC 控制指令）$+$ 1 个特殊时隙（`6D : 2G : 6U`）$+$ **连续 3 个全上行时隙（$42\text{ U}$）**！此时上行有效符号占比一举跃升至：

$$\alpha_{\text{UL,DSUUU}} = \frac{42 + 6}{70} = \frac{48}{70} = \mathbf{68.57\%\text{（原公网帧的 }3.0\text{ 倍！）}}$$

   单小区上行可用净容量飙升至 **$C_{\text{UL,DSUUU}} = \mathbf{235.6\text{ Mbps/小区}}$**——全车间仅需划分 **3 个分区宏/微基带小区（每区挂 2~3 台分布式 pRRU 头端做射频拉远合并）**，即可交付 **$706.8\text{ Mbps} > 576\text{ Mbps}$** 的充裕上行带宽！

### 2.2 算例二：3GPP TR 38.901 `InF-DH` 重金属车间路径损耗与站距手算

不能用办公室玻璃隔断模型去算重工车间！3GPP TR 38.901 Table 7.4.1-1 专门针对高密度金属机床厂房定义了 **`InF-DH`（Indoor Factory with Dense clutter and High base station，即小基站吊装在行车梁上方 $h_{\text{BS}} = 8\text{ m}$、地面密集金属加工中心高度 $h_c = 3\text{ m}$、终端高度 $h_{\text{UT}} = 1.5\text{ m}$）** 实测信道模型。其非视距（NLOS）路径损耗公式为：

$$\text{PL}_{\text{LOS}} = 31.84 + 21.50\log_{10}(d_{3\text{D}}) + 19.00\log_{10}(f_{c,\text{GHz}})$$

$$\text{PL}_{\text{InF-DH}} = 33.63 + 21.90\log_{10}(d_{3\text{D}}) + 20.00\log_{10}(f_{c,\text{GHz}}), \qquad \text{PL}_{\text{NLOS}} = \max\!\left(\text{PL}_{\text{LOS}},\, \text{PL}_{\text{InF-DH}}\right)$$

且车间大型金属反射体引起的对数正态阴影衰落标准差高达 **$\sigma_{\text{SF}} = 7.2\text{ dB}$**！
检验在 $f_c = 4.85\text{ GHz}$（`n79` 频段，$\log_{10}(4.85) = 0.6857$）、单站覆盖边缘三维距离 $d_{3\text{D}} = 50\text{ m}$（$\log_{10}(50) = 1.6990$）处，工业网关能否稳稳跑通 $64\text{QAM}$ 高速上行：
1. **中值路径损耗**：$\text{PL}_{\text{InF-DH}} = 33.63 + 21.90 \times 1.6990 + 20.00 \times 0.6857 = 33.63 + 37.21 + 13.71 = \mathbf{84.55\text{ dB}}$；
2. **叠加 $99\%$ 边缘覆盖可靠度阴影衰落裕量**（$2.33 \times \sigma_{\text{SF}} = 2.33 \times 7.2 = \mathbf{+16.78\text{ dB}}$）及人体/叉车瞬态阻挡余量 $+3.0\text{ dB}$，**最坏边缘总路径损耗 $L_{\text{max}} = \mathbf{104.33\text{ dB}}$**；
3. **上行接收信噪比校核**：工业 5G CPE 发射功率 $P_{\text{TX}} = +23.0\text{ dBm}$（外置吸盘天线 $G_t = +2.0\text{ dBi}$），天花板 pRRU 接收天线增益 $G_r = +6.0\text{ dBi}$（噪声系数 $\text{NF} = 4.0\text{ dB}$）。单台相机分配 $40\text{ PRBs}$（带宽 $B = 14.4\text{ MHz}$，$10\log_{10} B = 71.58\text{ dB}\cdot\text{Hz}$）：
   - 到达 pRRU 接收功率：$P_{\text{RX}} = 23.0 + 2.0 + 6.0 - 104.33 = \mathbf{-73.33\text{ dBm}}$；
   - pRRU $14.4\text{ MHz}$ 热噪声底：$P_N = -174.0 + 71.58 + 4.0 = \mathbf{-98.42\text{ dBm}}$；
   - **最坏 $99\%$ 遮挡点上行解调信噪比**：$\text{SNR}_{\text{UL}} = -73.33 - (-98.42) = \mathbf{+25.09\text{ dB}}$（叠加 4 天线 MRC 接收增益后稳超 $+28\text{ dB}$，满跑 $64\text{QAM}$ 高码率绰绰有余！）。这也定量验证了重工金属厂房内 $4.9\text{ GHz}$ 顶装 pRRU **按 $40\sim 55\text{ m}$ 半径（$70\sim 90\text{ m}$ 站间距）网格化交叉布点**的黄金准则。

---

## 3. 私有 5G SA 对比工业 Wi-Fi 6：为什么移动 AGV 在 Wi-Fi 下总掉线？

很多 IT 部门看到 Wi-Fi 6 AP 仅售 $300\text{ USD}$、单流也能跑几百兆，便质疑花数十万 USD 建私有 5G 的必要性。二者在物理与 MAC 层真正的生死分水岭不在静止测速，而在**移动漫游切换控制权归属**与**免竞争确定性底噪**：

| 硬核对比维度 | 企业级工业 Wi-Fi 6 (IEEE 802.11ax) | 工业私有 5G SA (3GPP Rel-16/17) | 车间现场直接表现 |
|---|---|---|---|
| **漫游切换发起与决策权** | **终端网卡自决（Client-Driven）** | **基站网络集中强控（Network-Controlled）** | Wi-Fi 网卡存在严重“黏滞 AP（Sticky Client）”顽疾，死抓 $-78\text{ dBm}$ 远端老 AP 不放直到断流才盲扫！ |
| **跨基站切换业务中断黑窗** | 即使开 `802.11k/v/r` 快速漫游，跨信道扫频+四次握手仍中断 **$25\sim 120\text{ ms}$**（无 11r 则达 $500\text{ ms}+$） | 常规 Xn 切换 $15\sim 30\text{ ms}$；开启 Rel-16 **DAPS（双激活协议栈切换）用户面中断趋近 $\mathbf{0\text{ ms}}$** | 以 $2.5\text{ m/s}$ 穿梭的 AGV 在 Wi-Fi 漫游瞬间连续丢 5~10 帧心跳直接触发原地安全急停抱死 |
| **单站发射功率与覆盖面积** | 免授权受限 EIRP $+20\sim +23\text{ dBm}$（$0.1\sim 0.2\text{ W}$），单 AP 覆盖 $300\sim 800\,\text{m}^2$ | 授权频段室内 pRRU $+24\sim +33\text{ dBm}$，室外宏站 $+46\text{ dBm}$（$40\text{ W}$），**1 台顶 5~15 台 AP** | 露天集装箱码头、百米高立体冷库用 Wi-Fi 需布设上百台高空 AP，维护极难 |
| **空口信道介质访问机制** | 本质仍含 **CSMA/CA 听音退避**（隔壁访客开手机热点同频抢信道即引发退避抖动） | **100% 授权频谱集中时频排程 + 免授权 CG** | 私有 5G 彻底免疫员工私开手机热点、蓝牙扫码枪与微波炉的同频碰撞 |
| **终端网卡与建网单价** | **极低**（Wi-Fi 6 芯片仅 $2\sim 5\text{ USD}$） | **高**（工业 5G CPE/模组 $50\sim 250\text{ USD}$；RedCap 正压向 $15\text{ USD}$） | 固定工位扫码枪、电子看板留给 Wi-Fi 6；移动 AGV 与闭环控制上私有 5G！ |

---

## 4. 真实失效边界与落地避坑铁律

1. **沿海/军港周边 CBRS `GAA` 频谱遭雷达驱逐引发瞬间停摆**：
   在北美使用免费 CBRS `GAA` 频段建厂的沿海仓库或港口，每当海军舰艇编队驶过外海触发 ESC 传感器告警，SAS 云平台会在 `Heartbeat Response` 中强令相关频点在 $300\text{ s}$ 内下线重分配。若周边所有备用 `GAA` 信道当时正被邻近园区占满，车间无线带宽将瞬间腰斩甚至断网。关键产线在共享频段地区必须竞拍保底的 **`PAL` 优先牌照** 或申请独占本地许可频段。
2. **金属车间超大时延扩展（RMS Delay Spread）击穿 $\mu=2$ 短循环前缀**：
   为了追求亚毫秒低时延，有的厂商在高达 $20\text{ m}$ 的全钢结构飞机总装厂房里强开 $\mu = 2$（$60\text{ kHz}$ 子载波间隔），此时常规循环前缀（Normal CP）缩短至仅 **$T_{\text{CP}} = 1.17\,\mu\text{s}$（对应最大允许反射光程差仅 $351\text{ m}$）**！而在空旷巨型金属厂房中，电磁波在钢屋顶与铝机身之间多次镜面反射，远端多径残余能量往往拖尾超过 $1.3\sim 1.8\,\mu\text{s}$，直接越过 CP 引发严重的符号间干扰（ISI）导致高阶 QAM 误码平台（Error Floor）。此类巨型金属空间应退回 $\mu=1$（$T_{\text{CP}} = 2.34\,\mu\text{s}$）或开启 $\mu=2$ 的扩展循环前缀（Extended CP）。
3. **拿开源核心网（Open5GS / free5GC + srsRAN / OAI）直接上生产线的运维灾难**：
   实验室里用一台通用工作站加 USRP 软件无线电跑通 `Open5GS + srsRAN` 只需几千 USD，吸引不少中小企业想自己攒一套商用专网。但在 7×24 小时工业现场，开源协议栈普遍缺乏商业级双机热备会话同步（HA）、电信级射频 DPD（数字预失真功放线性化）、多基站 Xn/DAPS 无损切换互操作认证以及高并发内核态 `GTP-U` 无锁转发稳定性，一旦发生内存泄漏或切换死锁无人能兜底，仅限高校科研与产线前期算法验证，正式投产必须采用通过 3GPP 一致性与工业温宽认证的商用小站与轻量化 5GC。

## 参考文献

[1] 3GPP, "Study on channel model for frequencies from 0.5 to 100 GHz," Technical Report TR 38.901, V17.1.0, Dec. 2023 (Section 7.2 & Table 7.4.1-1: Indoor Factory `InF` models).
[2] M. Palola et al., "Live Field Trial of Stand-Alone 5G Non-Public Network for Industrial Automation," *IEEE Access*, vol. 9, pp. 145612–145625, 2021.
[3] M. M. Sohul, M. Yao, T. Yang, and J. H. Reed, "Spectrum Access System for the Citizen Broadband Radio Service," *IEEE Communications Magazine*, vol. 53, no. 7, pp. 18–25, July 2015.
[4] E. J. Oughton, W. Lehr, K. Katsaros, I. Selinis, D. Bubley, and J. Kusuma, "Revisiting Wireless Internet Connectivity: 5G vs Wi-Fi 6," *Telecommunications Policy*, vol. 45, no. 5, art. no. 102127, June 2021.
[5] A. Mahmood et al., "Industrial IoT in 5G-and-Beyond Networks: Vision, Architecture, and Design Trends," *IEEE Transactions on Industrial Informatics*, vol. 18, no. 6, pp. 4122–4137, June 2022.
[6] WINNF, "Signaling Protocols and Procedures for Citizens Broadband Radio Service (CBRS): Spectrum Access System (SAS) – Citizens Broadband Radio Service Device (CBSD) Interface Technical Specification," WInnForum Standard WINNF-TS-0016, V1.2.6, 2022.
