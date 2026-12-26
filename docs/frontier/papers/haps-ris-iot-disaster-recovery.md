---
schema_version: '1.0'
id: haps-ris-iot-disaster-recovery
title: HAPS-RIS 辅助 IoT 网络用于灾害恢复与应急响应
layer: 8
content_type: paper_reading
difficulty: frontier
reading_time: 20
prerequisites:
  - ris-intelligent-surface
  - space-air-ground-iot
  - satellite-iot-leo-connectivity
tags:
  - HAPS
  - RIS
  - Disaster Recovery
  - Emergency IoT
  - 6G网络
target_paper:
  title: "HAPS-RIS-assisted IoT Networks for Disaster Recovery and Emergency Response: Architecture, Application Scenarios, and Open Challenges"
  authors:
    - Bilal Karaman
    - Ilhan Basturk
    - Engin Zeydan
    - Ferdi Kara
    - Esra Aycan Beyazit
    - Sezai Taskin
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2603.17054v1
---
# HAPS-RIS 辅助 IoT 网络用于灾害恢复与应急响应

大地震、特大洪涝或森林大火发生后的黄金 72 小时内，地面蜂窝铁塔倒塌、光缆中断、市电停摆，灾区现场部署的余震监测仪、水位计、生命体征手环与搜救机器人瞬间沦为信息孤岛。派系留无人机（UAV）升空虽快，但覆盖半径仅数公里且续航以小时计；调低轨卫星（LEO）虽能广域覆盖，但卫星以 $7.8\text{ km/s}$ 高速掠过头顶，波束驻留短且地面受灾网关直连链路预算极为吃紧。

驻留在距地面约 **$20\text{ km}$ 平流层**的高空平台（High-Altitude Platform Station, HAPS，如太阳能飞艇或长航时平流层气球）兼具准静止驻留（数周至数月）与数十公里视距覆盖半径的优势。然而，如果在 HAPS 底部挂载传统的**纯无源智能超表面（Passive RIS）**充当灾区回传反射中继，立刻会撞上致命的物理死墙——**$20\text{ km}$ 级双跳距离的“乘性路径损耗（Multiplicative Fading）”会把反射信号衰减到彻底淹没在热噪声里**。Karaman 等人发表在 *IEEE Internet of Things Magazine* 的这项工作（[arXiv:2603.17054](https://arxiv.org/abs/2603.17054v1)）提出在 HAPS 上搭载**动态可调子连接有源超表面（Dynamically Adjustable Sub-Connected Active RIS）**，用极少量共享功率放大器（PA）配合开关矩阵打破高空双跳衰落，为半径 $50\text{ km}$ 灾区内的上千台 IoT 网关重建高吞吐回传链路。

---

## 1. 系统架构与高空无源 RIS 的“乘性路损”死结

### 1.1 两级应急汇聚拓扑

论文并未不切实际地要求灾区泥瓦砾下的纽扣传感器直接往 $20\text{ km}$ 高空发信号，而是采用工程上可落地的**“短距本地汇聚 + HAPS-RIS 广域回传”**两跳分层架构：

```text
                       [ 平流层 HAPS (~20 km 高度) ]
                   搭载大规模动态可调子连接有源 RIS (N = 30,000 单元)
                         ╱                       ╲
       视距莱斯级联信道 G (馈电链路)         视距莱斯级联信道 h_k (服务链路, 覆盖半径 R <= 50 km)
                       ╱                           ╲
        [ 灾区外完好地面核心信关站 ]             [ 灾区现场 1,000 台应急 IoT 网关 ]
             (Cloud / 应急指挥中心)                   ▲      ▲      ▲
                                                      │ 短距低功耗链路 (BLE / LoRa / Wi-Fi)
                                               [ 废墟生命探测 / 余震传感 / 救援单兵终端 ]
```

### 1.2 为什么 $20\text{ km}$ 高空挂纯无源 RIS 会算不平链路预算？

把账算清楚就能明白论文的核心动机。记信关站到 HAPS-RIS 的斜距为 $d_1$，HAPS-RIS 到灾区边缘网关的斜距为 $d_2$。在平流层高度 $H = 20\text{ km}$、灾区边缘水平半径 $R = 50\text{ km}$ 时，边缘斜距高达 $d_2 = \sqrt{20^2 + 50^2} \approx 53.85\text{ km}$，假设馈电斜距 $d_1 = 30\text{ km}$。

对于 $N$ 单元**纯无源 RIS**（反射幅度 $|\beta_n| \le 1$），双跳级联自由空间路径损耗正比于两段路损的**乘积**而非总和：

$$\text{PL}_{\text{passive}} \propto \frac{N^2 \lambda^4}{(4\pi)^4\, d_1^2\, d_2^2}$$

代一组 Sub-6GHz 典型频点（$f_c = 3\text{ GHz}$，波长 $\lambda = 0.1\text{ m}$）手算单单元双跳基础路损：
- 第一跳（$d_1 = 30\text{ km}$）：$\text{FSPL}_1 = 20\log_{10}\!\left(\frac{4\pi \times 3\times 10^4}{0.1}\right) \approx \mathbf{131.5\text{ dB}}$；
- 第二跳（$d_2 = 53.85\text{ km}$）：$\text{FSPL}_2 = 20\log_{10}\!\left(\frac{4\pi \times 5.385\times 10^4}{0.1}\right) \approx \mathbf{136.6\text{ dB}}$；
- 两跳级联总路损高达 $131.5 + 136.6 = \mathbf{268.1\text{ dB}}$！即便堆上 $N = 30,000$ 个无源单元做理想同相波束聚焦，阵列相干增益 $20\log_{10}(30000) \approx 89.5\text{ dB}$ 扣回后，净路径损耗仍然高达 **$178.6\text{ dB}$**——灾区大多数网关信噪比严重不足，下行速率跌入谷底。

---

## 2. 核心创新：动态可调子连接有源 RIS（Sub-Connected Active RIS）

如果在 $30,000$ 个超表面单元背后**每个单元都配一个独立有源功率放大器（全连接有源 RIS, Fully-Connected Active RIS）**，虽然能补足增益，但 $30,000$ 路有源射频放大器的直流静态功耗、重量与散热会直接压垮太阳能供电的 HAPS 飞艇载荷预算。

论文提出的折中架构是**带运行时开关重构的子连接有源 RIS**：

1. **分组共享有源功放（Sub-Connected Grouping）**：
    整块 $N$ 单元超表面只配备少量有源功率放大器（PA），每组 $L$ 个相邻反射单元（例如仿真典型配置 $L = 1000$，则 $30,000$ 个单元仅需 $K_{\text{PA}} = N / L = 30$ 个有源 PA 模块）共享同一级反射放大链路，而每个单元仍保留独立的低功耗移相器 $\theta_n \in [0, 2\pi)$。
2. **动态开关矩阵重构（SPDT / PIN 开关网络）**：
    不同于出厂焊死分组的静态子连接，论文在单元与 PA 阵列之间引入单刀双掷（SPDT）/ PIN 二极管开关矩阵 $S \in \{0, 1\}^{N \times K_{\text{PA}}}$。在应急救援不同阶段（例如初期广域低速搜救信标扫描 vs 中期局部废墟高清视频回传），控制器可以**在运行时动态改变连接到每个活跃 PA 的单元数量或关断闲置 PA**，按实时太阳能发电余量与业务流量动态伸缩放大增益与直流功耗。
3. **含放大热噪声的信号模型**：
    记有源 RIS 的反射对角矩阵为 $\Phi = A\,\Theta$，其中 $\Theta = \text{diag}(e^{j\theta_1}, \dots, e^{j\theta_N})$ 为相位对齐矩阵，$A = \text{diag}(a_1, \dots, a_N)$ 为受子连接开关与 PA 增益约束的放大系数（$a_n > 1$）。与无源 RIS 不同，有源放大器会同时放大入射到面板上的热噪声 $\mathbf{v} \sim \mathcal{CN}(\mathbf{0}, \sigma_v^2 \mathbf{I}_N)$，因此第 $k$ 台地面网关接收到的基带信号为：

    $$y_k = \mathbf{h}_k^H \Phi \mathbf{G}\mathbf{w} x + \underbrace{\mathbf{h}_k^H \Phi \mathbf{v}}_{\text{有源 RIS 放大并反射的附加噪声}} + n_k$$

    系统联合优化发射波束 $\mathbf{w}$、移相矩阵 $\Theta$ 与子连接开关分组映射（受限于 HAPS 面板最大反射发射功率 $\|\Phi \mathbf{G}\mathbf{w}\|^2 + \|\Phi\|_F^2 \sigma_v^2 \le P_{\text{RIS}}^{\max}$），在压制附加放大噪声的同时最大化灾区网关和速率或系统能效（$\text{EE} = R_{\text{sum}} / P_{\text{total}}$，单位 $\text{bits/J}$）。

---

## 3. 原论文仿真设定与定量实验结论

论文构建了将地心地固坐标（ECEF）映射到灾区东北天局部坐标（ENU）的三维莱斯（Rician LoS 主导）大气衰减信道仿真平台，核心设定与实证数字如下：

- **场景规模**：半径 **$50\text{ km}$** 的城市受灾区域，随机散布 **$1,000$ 台地面应急 IoT 网关**；平流层 HAPS 挂载 **$N = 30,000$ 个超表面单元**，重点评估子连接粒度 $L = 1000$ 等配置。
- **边缘网关最差速率托底效应（核心定量对比）**：
    - 采用**传统纯无源 RIS** 时，受制于高空双跳乘性衰落，灾区内**约 $70\%$ 的 IoT 网关下行数据速率低于 $70\text{ Mbps}$**，边缘网关回传严重受阻；
    - 切换为**动态可调子连接有源 RIS**（如 $L = 1000$ 配置）后，**即便处于覆盖边缘的最差网关也能稳定达到 $\ge 70\text{ Mbps}$ 的最低保障速率**，将全场网关的 QoS 下界整体抬过及格线，上下行系统总和速率实现倍数级跃升。
- **发射功率灵敏度与系统能效（EE）**：在该 HAPS-RIS 架构下，地面信关站发射功率每增加 **$1\text{ dB}$**，可转化为网关侧 **$20 \sim 30\text{ Mbps}$** 的直接速率增长；而在系统总能效对比中，动态子连接有源 RIS 凭借极少的 PA 链路数（相比全连接有源 RIS 削减两个数量级的有源射频静态功耗），在严格的平流层供电上限下取得了显著优于纯无源 RIS 和全连接有源 RIS 的能量效率。

---

## 4. 真实物理挑战与应急落地边界

阅读该架构时，不能把仿真里的理想波束对准直接等同于震后即刻可用的成熟装备，以下四道硬门槛决定了其真实工程边界：

1. **平流层风切变引起的姿态抖动与窄波束失准**：
    $30,000$ 单元超大孔径超表面形成的是极窄的高增益铅笔波束（波束宽度往往小于 $1^\circ$）。平流层 $20\text{ km}$ 高度虽比对流层平稳，仍存在风速变化引起的飞艇滚转/俯仰微摆动：哪怕平台姿态偏转 **$0.5^\circ$**，投射到 $50\text{ km}$ 斜距地面上的波束足迹就会瞬间横移 $50000 \times \tan(0.5^\circ) \approx \mathbf{436\text{ m}}$，直接偏出目标网关！必须配套高频 IMU 姿态感知与毫秒级电子相位补偿闭环。
2. **千网关级联信道估计（CSI）与带外控制开销**：
    要在灾区地面基础设施全毁的条件下，为 $1,000$ 台网关与 $30,000$ 个超表面单元获取实时信道状态并下发相位/开关配置，导频开销巨大；工程上高度依赖网关上报 GNSS 位置做基于几何位置（Location-based）的开环波束指向，一旦废墟峡谷内 GNSS 拒止，盲波束扫描时延会急剧膨胀。
3. **昼夜太阳能供电落差与夜间降级**：
    平流层飞艇白天靠大面积光伏膜供电，但长达 10–12 小时的夜间完全依赖机载高比能锂硫/锂离子储能电池，严寒低温（平流层约 $-55^\circ\text{C}$）进一步压缩电池放电能力——夜间正是需要通过动态开关关断部分有源 PA、收缩服务带宽以保核心生命信标不断连的刚需场景。
4. **有源反射自激振荡风险**：
    在同一块紧凑轻质柔性面板上集成高增益反射放大器，若输入输出端口电磁隔离度不足于放大增益，极易触发寄生正反馈自激振荡，硬件射频隔离设计难度远高于普通贴墙无源 RIS。

## 参考文献

[1] B. Karaman, I. Basturk, E. Zeydan, F. Kara, E. A. Beyazit, S. Taskin, and H. Yanikomeroglu, "HAPS-RIS-assisted IoT Networks for Disaster Recovery and Emergency Response: Architecture, Application Scenarios, and Open Challenges," *IEEE Internet of Things Magazine* / arXiv:2603.17054v1, 2026.
[2] Z. Zhang et al., "Active RIS vs. Passive RIS: Which Will Prevail in 6G?" *IEEE Transactions on Communications*, vol. 71, no. 3, pp. 1707–1725, 2023.
[3] G. Kurt et al., "A Vision and Framework for the High Altitude Platform Station (HAPS) Networks of the Future," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 2, pp. 729–779, 2021.
