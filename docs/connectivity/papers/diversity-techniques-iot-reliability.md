---
schema_version: '1.0'
id: diversity-techniques-iot-reliability
title: 分集技术提高IoT无线链路可靠性
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - fading-multipath-iot-channel
  - forward-error-correction-iot
tags:
  - 分集
  - MRC
  - 宏分集
  - LoRaWAN
  - NB-IoT
  - 衰落
  - 可靠性
---
# 分集技术提高IoT无线链路可靠性

在钢结构车间、自动化立体仓库或城市楼宇缝隙中，无线传感器即使平均接收信号强度（RSSI）高于灵敏度 $15\text{ dB}$，依然会频繁出现偶发性“莫名丢包”。罪魁祸首是**多径瑞利深衰落（Rayleigh Deep Fade）**：多条经金属面反射的电磁波恰好在接收天线处反相抵消，使瞬时信噪比瞬间跌落 $20 \sim 30\text{ dB}$。在单天线单信道（无分集）链路上，中断概率随平均信噪比仅按**一次幂反比（$1/\bar{\gamma}$）** 缓慢下降——要想把丢包率从 $10^{-1}$ 压到工业告警要求的 $10^{-4}$，单靠硬堆发射功率需要整整 **$+30\text{ dB}$（放大 $1000$ 倍发射功率）**，这在法规限值与电池供电下绝无可能。

**分集技术（Diversity）** 不去硬刚单条死胡同的深衰落，而是从空间、频率、时间或极化维度构造 $L$ 条衰落统计独立的信号支路：只要 $L$ 条支路不同时掉进深坑，通信就能存活，把中断概率陡峭改写为**$L$ 次幂指数级下降（$1/\bar{\gamma}^L$）**，是低功耗无线链路用最小功率换取“几个 9”可靠性的核心武器。

---

## 1. 瑞利衰落中断代价与 $L$ 阶分集斜率公式

设窄带平坦瑞利衰落信道复增益 $h \sim \mathcal{CN}(0, 1)$，瞬时接收信噪比 $\gamma = \lvert h \rvert^2 \bar{\gamma}$ 服从均值为 $\bar{\gamma}$ 的指数分布，概率密度函数为 $f_\gamma(\gamma) = \frac{1}{\bar{\gamma}} e^{-\gamma / \bar{\gamma}}$。若调制编码方案要求瞬时信噪比不低于门限 $\gamma_{\text{th}}$ 才能成功解包，则**单支路（$L=1$）中断概率**为：

$$P_{\text{out},1} = \Pr(\gamma < \gamma_{\text{th}}) = \int_0^{\gamma_{\text{th}}} \frac{1}{\bar{\gamma}} e^{-\gamma/\bar{\gamma}}\,d\gamma = 1 - e^{-\gamma_{\text{th}}/\bar{\gamma}} \approx \frac{\gamma_{\text{th}}}{\bar{\gamma}} \qquad (\bar{\gamma} \gg \gamma_{\text{th}})$$

现在，若接收端能拿到 $L$ 条**相互独立且同分布（i.i.d.）** 的瑞利衰落副本 $\{\gamma_1, \gamma_2, \dots, \gamma_L\}$，哪怕只采用最简单的**选择合并（Selection Combining, SC）**——即哪条支路当前最强就挑哪条（$\gamma_{\text{SC}} = \max_{1\le l \le L} \gamma_l$），只有当全部 $L$ 条支路同时低于 $\gamma_{\text{th}}$ 时才会发生丢包：

$$P_{\text{out,SC}} = \Pr\!\big(\max_l \gamma_l < \gamma_{\text{th}}\big) = \prod_{l=1}^{L} \Pr(\gamma_l < \gamma_{\text{th}}) = \left(1 - e^{-\gamma_{\text{th}}/\bar{\gamma}}\right)^L \approx \left(\frac{\gamma_{\text{th}}}{\bar{\gamma}}\right)^L$$

这个指数 $L$ 被称为**分集阶数（Diversity Order）**。对比两者的功率账本：当目标丢包率为 $P_{\text{out}} = 10^{-3}$ 时：
- 无分集（$L=1$）：要求平均信噪比余量 $\frac{\bar{\gamma}}{\gamma_{\text{th}}} \approx 10^3 = \mathbf{+30.0\text{ dB}}$；
- 三阶独立分集（$L=3$）：仅要求 $\left(\frac{\bar{\gamma}}{\gamma_{\text{th}}}\right)^3 = 10^3 \implies \frac{\bar{\gamma}}{\gamma_{\text{th}}} = 10 = \mathbf{+10.0\text{ dB}}$！**凭空省下了 $20\text{ dB}$（$100$ 倍）的发射功率余量**！

---

## 2. 三种接收合并准则与四大物理独立源边界

### 2.1 选择合并（SC）、等增益合并（EGC）与最大比合并（MRC）

在单网关/基站内部拥有多根射频接收通道（微分集）时，按硬件成本与复数基带信息完整度分为三级线性合并器 $y = \sum_{l=1}^L w_l^* r_l$（其中 $r_l = h_l s + n_l$）：

| 合并机制 | 复权重 $w_l$ | 输出信噪比 $\gamma_{\text{out}}$ | i.i.d. 瑞利下平均输出信噪比 $\bar{\gamma}_{\text{out}}$ | 硬件开销与 IoT 适用端 |
|---|---|---|---|---|
| **选择合并 (SC)** | 仅最大支路置 $1$，余置 $0$ | $\max_{l} \gamma_l$ | $\bar{\gamma} \sum_{l=1}^{L} \frac{1}{l}$（$L=2$ 时 $+1.76\text{ dB}$；$L=4$ 时 $+3.19\text{ dB}$） | 仅需 1 套解调链 + 射频开关切 RSSI 最高天线（低成本网关/AP） |
| **等增益合并 (EGC)** | $e^{j\angle h_l}$（仅对齐相位） | $\frac{\left(\sum_{l=1}^L \sqrt{\gamma_l}\right)^2}{L}$ | $\bar{\gamma}\left[1 + (L-1)\frac{\pi}{4}\right]$（略低于 MRC 约 $0.9\text{ dB}$） | 需 $L$ 路同相锁相，无需精确估计每路幅度包络 |
| **最大比合并 (MRC)** | $h_l$（共轭匹配+幅度加权） | **$\sum_{l=1}^{L} \gamma_l$** | **$L \cdot \bar{\gamma}$**（$L=2$ 时 $+3.01\text{ dB}$；$L=4$ 时 $+6.02\text{ dB}$） | 需 $L$ 套独立射频/ADC 与精确 CSI，输出服从 $2L$ 自由度卡方分布（线性最优） |

注意 MRC 同时赢取了两份收益：既把平均信噪比线性抬高了 $10\log_{10}L\text{ dB}$（**阵列能量增益**），又把尾部中断曲线斜率陡化到了 $L$ 阶（**抗衰落分集增益**）。

### 2.2 四种物理分集成立的严格独立条件（为什么很多现场“假分集”无效？）

公式 $P_{\text{out}} \propto \bar{\gamma}^{-L}$ 成立的命门是**各支路衰落相关系数 $\rho \to 0$**。一旦设计触犯以下物理相干尺度，分集增益会瞬间缩水为零：

1. **空间分集（微分集 vs 多网关宏分集）**：
    - **同站多天线微分集**：在丰富散射室内，两根天线间距满足 $d \ge \frac{\lambda}{2}$（遵循贝塞尔函数零点 $J_0(2\pi d/\lambda) \approx 0$）即可使小尺度多径包络去相关；但在铁塔高架宏站（散射角扩展仅 $3^\circ\sim 5^\circ$），天线间距必须拉开到 **$10\lambda \sim 20\lambda$**（$868\text{ MHz}$ 下达 $3.5\sim 7\text{ m}$！）才能去相关。更要命的是，同站双天线面对同一栋大楼阻挡时，**大尺度阴影衰落 $100\%$ 完全相关**！
    - **跨网关宏分集（Macro-diversity，LoRaWAN / Sigfox 杀手锏）**：LoRaWAN 上行不绑定单一网关，终端广播一帧，方圆数公里内 $M$ 台不同方位的网关同时接收并经网络服务器（NS）去重。因为 $M$ 台网关从不同街角照射目标，**连大尺度建筑阴影遮挡（$X_{\sigma,m}$）也一并打散独立化**！
2. **频率分集（跳频跨度必须大于相干带宽 $B_c$）**：
    多径时延扩展均方根为 $\sigma_\tau$ 的信道，其频域平坦相关范围即**相干带宽**约为 $B_c \approx \frac{1}{5\sigma_\tau}$。
    - 算一笔硬账：在普通中小型车间，多径均方根时延扩展约为 $\sigma_\tau = 50\text{ ns} \implies B_c \approx \mathbf{4.0\text{ MHz}}$！
    - 如果你在 EU868 频段仅在 $868.1\text{ MHz}$、$868.3\text{ MHz}$、$868.5\text{ MHz}$（总跨度仅 $0.4\text{ MHz} \ll 4.0\text{ MHz}$）三个紧邻信道间跳频重传，这三个频点处于**同一个宽带深衰落凹坑里**（频域相关系数 $\rho > 0.9$），对抗多径深衰落几乎无效（仅能躲避某个 $125\text{ kHz}$ 频点上的窄带同频干扰）！反观 BLE 自适应跳频横跨 $2402\sim 2480\text{ MHz}$（$78\text{ MHz} \gg B_c$），每次跳频都能抽到完全独立的瑞利信道。
3. **时间分集（重传间隔必须大于相干时间 $T_c$）——揭穿静态传感器连续重复的误区**：
    信道变化快慢由最大多普勒频移 $f_d = \frac{v}{c}f_c$ 决定，**相干时间** $T_c \approx \frac{0.423}{f_d}$。
    对于焊死在地下室墙上的**静止水表**（$v \to 0$，周围无行人走动），信道相干时间长达**数秒乃至数分钟**！此时 NB-IoT 在几百毫秒内连续背靠背重复发送 $N = 32$ 次（且未开启跨窄带跳频）：这 $32$ 次看到的是**完全冻结的同一个衰落系数 $h$**！它在数学上只提供 **$10\log_{10}(32) = +15\text{ dB}$ 的相干累积能量平移**，分集阶数依然是 **$L = 1$**（一旦 $h$ 恰好落在 $-25\text{ dB}$ 零陷点，连发 $32$ 次照样全军覆没！这也是 3GPP 为 NB-IoT 引入跨载波/窄带频率跳变 Chaining 的根本原因）。
4. **极化分集（紧凑终端/网关救星）**：
    在无法拉开几米间距的室内网关或手持终端内，采用 $\pm 45^\circ$ 正交双极化天线：经室内墙体货架多次反射去极化后，正交两极化支路相关系数通常低于 $0.3$，在零额外体积下白拿接近 $L=2$ 的分集阶数（需注意视距无反射空旷区交叉极化鉴别度高，未对齐极化会有 $3\text{ dB}$ 投影损耗）。

---

## 3. 不跳步手算算例：重型机床车间 LoRaWAN 宏分集改造账本

**现场痛点**：某汽车冲压车间（$200\text{ m}\times 150\text{ m}$）部署了 $400$ 个模具无线温振监测节点（不开启重传以省电并压低空口碰撞），车间中心吊顶仅安装 $1$ 台单天线 LoRaWAN 网关。由于冲压龙门架与行车遮挡，边缘传感器平均接收信噪比仅比 SF9 解调门限高出 **$10.0\text{ dB}$**（即 $\bar{\gamma}/\gamma_{\text{th}} = 10$），且行车移动造成约 $15\%$ 概率的局部重度金属遮挡（遮挡态丢包率飙至 $60\%$，无遮挡态服从瑞利衰落）。

我们来手算**“单网关硬提功率”**与**“对角布设 3 台异构位置网关（$M=3$ 宏分集）”**的真实丢包率与成本账：

1. **改造前（单网关 $M=1$）综合丢包率 $P_{\text{loss},1}$**：
    - 无行车遮挡时（占 $85\%$ 时间），瑞利衰落中断率：$p_{\text{ray}} = 1 - e^{-1/10} \approx \mathbf{0.0952\ (9.52\%)}$；
    - 有行车遮挡时（占 $15\%$ 时间），中断率：$p_{\text{blk}} = \mathbf{0.60\ (60.0\%)}$；
    - 单网关全天期望丢包率：

        $$P_{\text{loss},1} = 0.85 \times 0.0952 + 0.15 \times 0.60 = 0.0809 + 0.0900 = \mathbf{17.09\%}$$

2. **方案 A：不加网关，把终端配置强行从 SF9 升到 SF11（相当于链路预算硬加 $+5.0\text{ dB}$，使 $\bar{\gamma}/\gamma_{\text{th}} = 31.6$，行车遮挡态丢包率降至 $30\%$）**：
    - 终端空口时间暴涨 $4$ 倍（电池寿命缩水至 $1/4$，且纯 ALOHA 碰撞率翻 $4$ 倍）！
    - 即便不计新增碰撞，剩余丢包率仍高达：

        $$P_{\text{loss,A}} = 0.85 \times (1 - e^{-1/31.6}) + 0.15 \times 0.30 = 0.0265 + 0.0450 = \mathbf{7.15\%}\quad (\text{远未达工业 } <1\% \text{ 要求!})$$

3. **方案 B：终端维持 SF9 一行固件不改，在车间北墙、东南角、西南角分立架设 $M = 3$ 台网关（宏分集）**：
    由于一台行车不可能同时挡住指向三个不同墙角的视线（遮挡事件近似互斥或独立，单条视线被行车挡住概率仍为 $15\%$，各网关平均余量均为 $+10\text{ dB}$），网络服务器只要从任意 $1$ 台网关收到 CRC 正确的帧即算投递成功！假设三方向路径相互独立，三台网关**同时接收失败**的概率为：

    $$P_{\text{loss},3} = \left(P_{\text{loss},1}\right)^3 = (0.1709)^3 \approx \mathbf{0.00499\ (0.50\%)}$$

    若再算入不同角度距离缩短带来的中值路损改善（最近两台网关平均余量升至 $+13\text{ dB}$，单路失败率降至 $0.85(1-e^{-1/20})+0.15(0.45) = 10.9\%$），则三网关联合丢包率压至 **$(0.109)^3 \approx 0.13\%$（投递成功率 $99.87\%$）**——终端零额外耗电、零固件改动，仅靠两台千元级室内网关就解决了硬堆功率永远救不活的金属遮挡死结！

---

## 4. 真实失效边界与工程避坑指南

1. **宏分集的下行“半双工回程黑洞”**：
    LoRaWAN 宏分集对**上行（Uplink）**是天然白赚的（$M$ 台网关一起听），但**下行（Downlink ACK / 控制指令）**却不能让 $M$ 台网关同时同频发射——否则多台网关未做纳秒级符号相位相干对齐，会在终端天线处形成剧烈的人造多径干涉自相残杀！因此网络服务器每次只能挑 $M$ 台里刚刚收包 SNR 最高的那 **唯一 $1$ 台网关**下发 ACK，且这台网关在发射下行帧的几十到几百毫秒内，其 SX1302 射频前端因收发开关切换会**彻底失聪，丢弃该时刻车间里所有其他节点的全部 $8$ 个信道上行包**！所以在多网关高可靠架构中，应优先依靠宏分集保障无确认帧（Unconfirmed）达到 $99.9\%$，严禁滥用全员 Confirmed ACK。
2. **共址遮挡（Common Blockage）击穿独立性假设**：
    如果水表装在全封闭铸铁井盖正下方，或者冷链标签被整托盘铝箔包装袋严密包裹——损耗发生在距离终端天线 $5\text{ cm}$ 的**近场源头**！此时无论外面架设 $3$ 台还是 $30$ 台宏分集网关，所有支路都共享同一个 $-35\text{ dB}$ 源头衰减（相关系数 $\rho \to 1$），宏分集完全失效，只能通过引出外置棒状/吸盘天线破局。
3. **小终端强塞双天线的互耦反噬**：
    在直径 $4\text{ cm}$ 的 Sub-GHz 追踪器电路板上强行摆两根间距仅 $2\text{ cm}$（约 $0.06\lambda$）的 PCB 天线做空间分集，不仅空间包络相关性高达 $\rho_{\text{env}} > 0.85$，更会因近场强电磁互耦（$\lvert S_{21} \rvert > -5\text{ dB}$）把一半能量耦合进另一根天线的匹配负载里烧成热量，总辐射效率比做好单根高效率天线还低 $3\sim 4\text{ dB}$。**工程铁律**：Sub-GHz 与紧凑 $2.4\text{ GHz}$ 传感器端一律坚守单天线，把空间/极化/宏分集全部上移到网关和基站侧。

## 参考文献

[1] A. Goldsmith, *Wireless Communications*. Cambridge, U.K.: Cambridge Univ. Press, 2005, ch. 7.
[2] D. G. Brennan, "Linear diversity combining techniques," *Proceedings of the IRE*, vol. 47, no. 6, pp. 1075–1102, June 1959.
[3] M. Centenaro, L. Vangelista, A. Zanella, and M. Zorzi, "Long-range communications in unlicensed bands: The rising stars in the IoT and smart city scenarios," *IEEE Wireless Communications*, vol. 23, no. 5, pp. 60–67, Oct. 2016.
[4] A. Dongare, R. Narayanan, A. Gadre, A. Luong, A. Balanuta, S. Kumar, B. Iannucci, and A. Rowe, "Charm: Exploiting geographical diversity through coherent combining in low-power wide-area networks," in *Proc. ACM/IEEE IPSN*, Porto, Portugal, Apr. 2018, pp. 60–71.
[5] Y.-P. E. Wang et al., "A primer on 3GPP narrowband Internet of Things," *IEEE Communications Magazine*, vol. 55, no. 3, pp. 117–123, Mar. 2017.
[6] R. Vaughan and J. B. Andersen, *Channels, Propagation and Antennas for Mobile Communications*. London, U.K.: IET, 2003.
