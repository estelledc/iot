---
schema_version: '1.0'
id: space-air-ground-iot
title: 天地一体化 IoT 网络
layer: 8
content_type: technical_analysis
difficulty: advanced
reading_time: 32
prerequisites:
  - satellite-iot
  - satellite-iot-leo-connectivity
tags:
- SAGIN
- LEO
- NTN
- 卫星物联网
- UAV
- HAP
- 天地一体化
- 3GPP
---
# 天地一体化 IoT 网络

受制于光纤铺设与铁塔供电的经济边界，地面蜂窝移动通信网仅覆盖了全球约 $20\%\sim 30\%$ 的陆地面积（按地球全表面积计不足 $10\%$）。而远洋集装箱冷链、荒漠油气长输管线、高山水文地质灾害监测、极地浮标与跨洲林牧追踪等核心物联网资产，恰恰大量分布在这 $90\%$ 的地面蜂窝盲区里。

**天地一体化网络（Space-Air-Ground Integrated Network, SAGIN）** 将地球静止轨道（GEO）与低轨（LEO）卫星星座、平流层高空平台（HAPS）、低空无人机（UAV）和地面蜂窝/LPWAN 网纳入统一的 3GPP 非地面网络（NTN，自 Rel-17 正式冻结首版规范，Rel-18/19 持续演进）协议栈。但把地面原本只跑几公里的 NB-IoT 或 5G NR 协议直接打向 $600\text{ km}$ 太空、以 $7.5\text{ km/s}$ 掠过头顶的卫星，物理层与协议层立刻要算平四笔硬账：**近 $160\text{ dB}$ 的自由空间路损、远超子载波间隔的剧烈多普勒频偏、毫秒级波束内差分时延，以及频繁过顶切换对十年电池寿命的吞噬**。

---

## 1. 四层立体拓扑与轨道几何定量对比

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ 太空层 (Space): GEO (35,786 km, 静止广域) / LEO 星座 (300–1,500 km, 约7.5 km/s) │
├────────────────────────────────────────────────────────────────────────────┤
│ 临近空间/空中层 (Air): 平流层 HAPS (~20 km, 准静止区域锚点) / 低空 UAV (0.1–5 km) │
├────────────────────────────────────────────────────────────────────────────┤
│ 地面层 (Ground): 蜂窝宏/微站 (gNB)、地面信关站 (NTN Gateway)、本地 LoRa/BLE 网关 │
└────────────────────────────────────────────────────────────────────────────┘
```

各层平台并不是简单的“谁替代谁”，而是由轨道力学与电磁传播速度 $c = 3\times 10^8\text{ m/s}$ 锁死了截然不同的物理工作区间：

| 平台层级 | 典型轨道/飞行高度 $h$ | 单节点覆盖半径 | 单跳双程传播往返 RTT | 相对地面径向速度 | 核心优势与 IoT 业务定位 |
|---|---|---|---|---|---|
| **GEO 高轨卫星** | $35,786\text{ km}$ | 数千 $\text{km}$（3 颗覆盖全球除极区） | **$477 \sim 540\text{ ms}$**（透明转发翻倍） | $\approx 0$（地球同步静止） | **免切换、零过顶空窗**；路损极高（$\sim 190\text{ dB}$），适合高功率海事/固定气象站低频告警 |
| **LEO 低轨星座** | $500 \sim 1,200\text{ km}$ | $300 \sim 1,000\text{ km}$ | **$4 \sim 25\text{ ms}$** | **高达 $\pm 7.5\text{ km/s}$** | 路损较 GEO 低约 $30\sim 35\text{ dB}$，手机/低功耗模组可直连；但单星过顶仅 **$4\sim 10\text{ 分钟}$** |
| **平流层 HAPS** | $18 \sim 22\text{ km}$ | $30 \sim 100\text{ km}$ | $0.13 \sim 0.7\text{ ms}$ | 准静止（抗平流层风） | 亚毫秒地面级时延 + 大视距角，适合灾后应急回传与矿区/海域区域专网 |
| **低空 UAV** | $0.1 \sim 5\text{ km}$ | $1 \sim 10\text{ km}$ | $< 0.05\text{ ms}$ | 几十 $\text{m/s}$ 灵活机动 | 按需飞抵无网传感器头顶“近距抄表（Data Mule）”，受限于小时级续航 |

---

## 2. LEO 卫星 IoT 三大物理层硬方程与 S 频段手算账本

为什么标准地面 NB-IoT 模组刷个普通固件连不上低轨卫星，必须升级支持 **3GPP Rel-17 IoT-NTN（TR 36.763 / TS 36.300）**？用一颗轨道高度 **$h = 600\text{ km}$**、工作在 **S 频段 $f_c = 2.0\text{ GHz}$（波长 $\lambda = 0.15\text{ m}$）** 的典型 LEO 物联网卫星把三个物理方程亲手算一遍就全明白了（取地球平均半径 $R_E = 6371\text{ km}$，地球引力常数 $\mu = 3.986\times 10^{14}\text{ m}^3/\text{s}^2$）。

### 2.1 斜距、自由空间路损与终端微弱功率预算

当终端观测卫星的仰角为 $\alpha \in (0, 90^\circ]$ 时，星地几何斜距 $d(\alpha)$ 由余弦定理精确给出：

$$d(\alpha) = \sqrt{(R_E + h)^2 - R_E^2 \cos^2\alpha} - R_E \sin\alpha$$

- **星下点天顶（$\alpha = 90^\circ$）**：最短距离 $d(90^\circ) = h = 600\text{ km}$；
- **低仰角边缘接入（$\alpha = 30^\circ$，工程常用最低可用仰角）**：

    $$d(30^\circ) = \sqrt{6971^2 - 6371^2 \times 0.75} - 6371 \times 0.5 = \sqrt{48594841 - 30442231} - 3185.5 \approx \mathbf{1,075.1\text{ km}}$$

- **对应自由空间路径损耗（FSPL）**：

    $$\text{FSPL}(30^\circ) = 20\log_{10}\!\left(\frac{4\pi \times 1.0751\times 10^6}{0.15}\right) \approx \mathbf{159.1\text{ dB}}$$

算算链路有多紧：一颗靠干电池供电的地面 IoT 终端最大发射功率只有 **$23\text{ dBm}$（$200\text{ mW}$）**、全向贴片天线增益 $0\text{ dBi}$，穿过大气闪烁与林木阴影余量（$-3\sim -6\text{ dB}$）到达 $1075\text{ km}$ 外的卫星天线口面时，信号只剩 **$-140\text{ dBm}$ 量级**！之所以还能解调出来，全靠两个代价换取：一是卫星侧展开高增益相控阵点波束天线（接收增益 $G_r \approx 30 \sim 35\text{ dBi}$），二是地面终端降速到极窄带宽（如 NB-IoT 单音 $3.75\text{ kHz}$ 或 $15\text{ kHz}$ 子载波）并进行数十次重复发送（Repetitions）拉高积分能量——代价则是单包空口发射时长拉长到数百毫秒，功耗剧增。

### 2.2 高达 $\pm 48\text{ kHz}$ 的多普勒频移直接冲垮窄带子载波正交性

高度 $h = 600\text{ km}$ 圆轨道卫星的线速度为：

$$v_{\text{sat}} = \sqrt{\frac{\mu}{R_E + h}} = \sqrt{\frac{3.986\times 10^{14}}{6.971\times 10^6}} \approx \mathbf{7.56\text{ km/s}}$$

在低仰角过顶边缘，卫星视线方向的最大径向速度分量可达 $v_{r,\max} = v_{\text{sat}} \frac{R_E}{R_E + h}\cos\alpha$。在 $\alpha = 30^\circ$ 时，$v_{r} \approx 7560 \times \frac{6371}{6971} \times 0.866 \approx \mathbf{5.98\text{ km/s}}$，由此产生的载波多普勒频移为：

$$\Delta f_D = \pm \frac{v_r}{c}\,f_c = \pm \frac{5980}{3\times 10^8} \times 2.0\times 10^9 \approx \mathbf{\pm 39.9\text{ kHz}}\quad (\text{极低仰角 } 10^\circ \text{ 时达 } \mathbf{\pm 47.6\text{ kHz}})$$

看看这个数字有多可怕：**NB-IoT 整个子载波间隔才只有 $15\text{ kHz}$（单音模式甚至只有 $3.75\text{ kHz}$）**！近 $48\text{ kHz}$ 的频偏是子载波间隔的 **$3 \sim 12$ 倍**，如果不做预补偿直接发射，上行信号在卫星接收端已经偏出好几个信道之外。因此 **3GPP Rel-17 IoT-NTN 强制要求终端具备 GNSS 定位能力并读取卫星广播星历（SIB31）**——终端在开口发第一个前导码之前，先在本地根据自身经纬度与卫星瞬时位置速度向量算出 $\Delta f_D$，在基带主动反向预偏置 $-\Delta f_D$ 把载频拉正！

### 2.3 定时提前（TA）与 HARQ 进程停摆改造

同样在 $h=600\text{ km}$ 下，星下点（$600\text{ km}$）与同一波束边缘（$1075\text{ km}$）两台终端到卫星的单程距离相差 $\Delta d = 475\text{ km}$，单程传播时延差 $\Delta \tau = \mathbf{1.58\text{ ms}}$（地面蜂窝一个 $10\text{ km}$ 宏小区最大时延差仅 $33\,\mu\text{s}$）。终端同样必须靠“GNSS 位置 + 卫星星历”在接入前开环预补偿绝大部分**定时提前量（Timing Advance, TA）**，把残余同步误差压进随机接入循环前缀窗口内。

此外，透明转发（Bent-pipe）卫星下“终端 → 卫星 → 地面信关站”单向光程可超 $2500\text{ km}$，双程 HARQ 确认往返时间（RTT）达 $20\sim 30\text{ ms}$（GEO 更是超 $500\text{ ms}$）。地面协议原本等 $4\text{ ms}$ 就收 ACK 的停等机制在太空链路上会长时间空等挂起：3GPP NTN 对此一方面将最大并行 HARQ 进程数扩充至 32 个，另一方面允许在时延不敏感或高信噪比 IoT 遥测中**直接关闭特定 HARQ 反馈（HARQ Disabling）**，靠物理层盲重复或上层重传减少终端开接收窗听 ACK 的耗电。

---

## 3. 过顶窗口省电对齐与跨层断续路由（DTN）

### 3.1 为什么不对齐星历的 eDRX/PSM 会把十年电池几个月耗光？

在稀疏星座建设的早期阶段（非数千颗满编连续覆盖），轨道上可能每隔 $40$ 分钟才有 $1$ 颗物联网卫星掠过牧场上空 $6$ 分钟。
如果套用地面常规的固定周期唤醒（eDRX）：终端在没有卫星过顶的 $34$ 分钟里反复徒劳开机搜网（每次全频段盲搜+大频偏扫描耗时数秒、电流数十毫安），等卫星真正过顶的那 $6$ 分钟它反而正好睡进省电模式（PSM）错过了窗口！

因此天地一体化 IoT 终端的电源状态机必须从“固定时钟周期驱动”改为**“简化星历过顶表（Ephemeris Pass Prediction）驱动”**：在每次成功连星通信时顺带增量更新未来 24–72 小时的轨道两行根数（TLE）或压缩星历参数，平时彻底断掉射频电源进入微安级深睡（$< 3\,\mu\text{A}$），**只在预测仰角 $\alpha \ge 25^\circ$ 的高信噪比天顶窗口精准提前几秒唤醒一次发完缓存数据**（高仰角不仅能避开遮挡，还能比 $10^\circ$ 低仰角少走近千公里斜距、省下 $6\sim 8\text{ dB}$ 发射能耗）。

### 3.2 跨层传输协议替换：抛弃端到端 TCP，默认 Bundle Protocol（DTN）

```text
偏远传感器 ──(LoRa/BLE)──► 本地汇集网关 ──[存储转发队列: 断连等待 0~40 min]──► LEO 卫星 / 巡检 UAV ──► 云端
```

在间歇可见、时延剧烈跳变（地面 $<10\text{ ms} \leftrightarrow$ LEO $30\text{ ms} \leftrightarrow$ GEO $600\text{ ms}$）且误码偶发的 SAGIN 链路上，端到端 TCP 会把传播大时延和无线瞬时丢包误判为网络拥塞，导致拥塞窗口反复腰斩、三次握手超时重传耗尽电量。工程协议栈设计遵循三条硬准则：
1. **传输与会话解耦**：间歇过顶链路采用 **延迟/中断容忍网络（DTN，IETF RFC 9171 Bundle Protocol v7）** 的逐跳持久化“存储—携带—转发（Store-Carry-and-Forward）”语义；持续在线卫星回传优先采用无队头阻塞、支持 0-RTT 连接迁移的 **QUIC / CoAP over UDP**；
2. **地面锚点汇聚优于单表直连**：除非是救生信标、远洋独立集装箱等孤立移动单体必须做卫星直连（Direct-to-Device），凡是成片部署的农田、光伏电站或管网传感器，**“终端百毫瓦级短距 LoRa/Sub-GHz 汇入太阳能边缘网关 + 网关高增益定向/相控阵天线统一回传卫星”**在单节点 BOM 成本与电池寿命上始终比让几百个传感器各自直连卫星划算一个数量级。

---

## 4. 真实商用瓶颈与落地红线

1. **GNSS 强绑定带来的硬件成本、功耗与拒止脆弱性**：
    3GPP IoT-NTN 把开环多普勒与定时补偿压在了终端本地 GNSS 模块肩上。这意味着：第一，每颗卫星 IoT 模组不仅多了 GNSS 射频前端与天线 BOM，每次冷启动搜星定位本身就要额外消耗 $15\sim 30\text{ s} \times 30\text{ mA}$ 的显著电量；第二，一旦集装箱被塞进甲板底层半遮挡区或战时/峡谷遭遇 **GNSS 信号拒止/欺骗**，终端连上行同步补偿量都算不出来，整条卫星通信链路随之瘫痪（Rel-19/20 正在攻关免 GNSS 或网络辅助粗定位回退，但容量代价极高）。
2. **频谱跨国监管割裂与同频干扰红线**：
    经典移动卫星服务（MSS，L/S 频段约 $1.6/2.0\text{ GHz}$）带宽极窄（往往仅几 MHz 到几十 MHz），全球协调但容量天花板明显；而新兴“手机/存量模组直连卫星（Supplemental Coverage from Space）”借用地面运营商蜂窝频段时，几十公里宽的卫星波束边界极难在国境线或邻省交界处像地面铁塔那样精确截断，跨国频谱主权许可与对地面宏网的同频底噪抬升制约了全球漫游“一套 SKU 通吃”。
3. **低轨星座单星寿命短（$5\sim 7$ 年）与可持续资费闭环**：
    数千颗 LEO 卫星每 5–7 年就需整批离轨补网，星座折旧与地面全球信关站/星间激光链路（ISL）重资产投入巨大；对单台每月只贡献几百 KB 遥测流量、年付费意愿仅几美元的廉价行业传感器而言，必须精确核算每字节卫星资费是否低于业务漏检损失。

## 参考文献

[1] 3GPP, "Solutions for NR to Support Non-Terrestrial Networks (NTN)," Technical Report TR 38.821, V16.2.0, 2023.
[2] 3GPP, "Study on Narrow-Band Internet of Things (NB-IoT) / Enhanced Machine Type Communication (eMTC) Support for Non-Terrestrial Networks (NTN)," Technical Report TR 36.763, V17.0.0, 2021.
[3] O. Kodheli et al., "Satellite Communications in the New Space Era: A Survey and Future Challenges," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 1, pp. 70–109, 1st Quart. 2021.
[4] J. Liu, Y. Shi, Z. M. Fadlullah, and N. Kato, "Space-Air-Ground Integrated Network: A Survey," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 4, pp. 2714–2741, 4th Quart. 2018.
[5] S. Burleigh, K. Fall, and E. Birrane, "Bundle Protocol Version 7," IETF RFC 9171, Jan. 2022.
