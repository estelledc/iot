---
schema_version: '1.0'
id: cognitive-radio-spectrum-sensing-iot
title: 认知无线电频谱感知在IoT中的应用前景
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites: UNKNOWN
tags:
  - 认知无线电
  - 频谱感知
  - TVWS
  - 动态频谱接入
  - 协作感知
  - 能量检测
  - IoT频谱
---
# 认知无线电频谱感知在IoT中的应用前景

## 1. 工程痛点：免许可频段拥堵不堪，而大量授权频段却在 80% 时间里空转

$2.4\text{ GHz}$ 与 $868/915\text{ MHz}$ ISM 频段已被 Wi-Fi、BLE、Zigbee 和 LoRa 挤得水泄不通，而广电 VHF/UHF 电视白频谱（TVWS）及部分雷达/专网频段在特定时空维度下的实际信道占用率极低。**认知无线电（Cognitive Radio, CR）**允许物联网次级用户（Secondary User, SU）在**不干扰授权主用户（Primary User, PU）**的前提下见缝插针接入空闲“频谱空洞（Spectrum Hole）”。

但要把频谱感知真正搬上电池供电的 IoT 终端，立刻撞上两道硬物理墙：
1. **隐藏主用户与阴影衰落**：单个传感节点恰好躲在建筑物阴影后，听不见正在发射的授权基站，贸然发射就会干扰主用户；
2. **噪声不确定度导致的“信噪比墙（SNR Wall）”**：受限终端无法精确标定自身前端热噪声方差随温度的微小漂移，低于某一信噪比门限后，哪怕把采样时间拉长到无穷大也根本测不准信道到底有没有主用户！

---

## 2. 二元假设检验与三大感知算法对比

频谱感知本质上是在 $N$ 个复基带采样点 $y[n]$ 上求解二元假设检验：

$$\mathcal{H}_0 \text{（信道空闲）}: y[n] = w[n], \qquad \mathcal{H}_1 \text{（主用户占用）}: y[n] = h \cdot s[n] + w[n]$$

其中 $w[n] \sim \mathcal{CN}(0, \sigma_w^2)$ 为加性高斯白噪声，$s[n]$ 为主用户信号，$h$ 为信道增益。

| 感知算法 | 判决统计量原理 | 是否需要主用户先验知识 | 抗噪声不确定度 | IoT 终端算力与能耗代价 |
|----------|----------------|------------------------|----------------|------------------------|
| **能量检测（Energy Detection, ED）** | $T_{\text{ED}} = \frac{1}{N}\sum_{n=1}^{N} \lvert y[n] \rvert^2 \gtrless \lambda$ | **不需要**（盲检测） | **极差（存在 SNR Wall）** | 最低（仅平方累加，MCU 可跑） |
| **匹配滤波器（Matched Filter）** | 与已知前导码/导频做相干互相关 | 需要完整波形与定时同步 | 最好（最优最大 SNR） | 中（需针对每种 PU 定制接收机） |
| **循环平稳特征检测（Cyclostationary）** | 利用调制载波/符号周期的谱相关函数（SCF） | 需要已知符号率/载频周期 | **极强**（白噪声无循环平稳性） | 极高（二维 FFT，仅网关/FPGA 可跑） |

### 2.1 能量检测虚警概率 $P_{fa}$、检测概率 $P_d$ 与“SNR 墙”定理

在无噪声不确定度的理想大样本（$N \gg 1$）条件下，给定噪声方差 $\sigma_w^2$ 与接收信噪比 $\gamma = P_s / \sigma_w^2$，中心极限定理给出能量检测的虚警率与检测率 [1]：

$$P_{fa} = Q\!\left(\left(\frac{\lambda}{\sigma_w^2} - 1\right)\sqrt{N}\right), \qquad P_d = Q\!\left(\left(\frac{\lambda}{\sigma_w^2} - 1 - \gamma\right)\frac{\sqrt{N}}{1 + \gamma}\right)$$

**Tandra & Sahai 噪声不确定度“SNR 墙” [2]**：现实中廉价 IoT 射频前端随温度与老化存在 $\pm \rho_{\text{dB}}$ 的噪声功率标定误差（记线性因子 $\rho = 10^{\rho_{\text{dB}}/10} \ge 1$，真实噪声方差落在 $[\sigma_w^2/\rho,\; \rho\sigma_w^2]$）。最坏情况下，若信号功率仍不足以越过噪声上界与下界之差，能量检测彻底失灵，由此定义不可逾越的 **SNR Wall**：

$$\text{SNR}_{\text{wall}} = \frac{\rho^2 - 1}{\rho}$$

---

## 3. 最小手算算例：1 dB 噪声误差锁死能量检测，以及多节点协作感知（CSS）破局

### 算例 A：仅 $1.0\text{ dB}$ 噪声标定误差带来的 SNR Wall

设一块廉价 Sub-GHz 模组的前端噪声系数温漂不确定度为 $\rho_{\text{dB}} = 1.0\text{ dB}$（线性比 $\rho = 10^{0.1} \approx 1.2589$）：

$$\text{SNR}_{\text{wall}} = \frac{1.2589^2 - 1}{1.2589} = \frac{1.5849 - 1}{1.2589} \approx 0.4646 \implies \mathbf{-3.33\text{ dB}}$$

**物理判决**：哪怕你的 MCU 连续采样 10 秒钟（$N = 10^7$ 个点），能量检测器也**永远无法可靠检出信噪比低于 $-3.33\text{ dB}$ 的微弱主用户信号**（而 IEEE 802.22 TVWS 法规要求检出低至 $-20\text{ dB}$ 的电视信号！）。

### 算例 B：$K = 5$ 个节点协作频谱感知（OR 融合法则）拯救阴影隐藏节点

设 $K = 5$ 台空间分散的边缘节点各自独立执行频谱感知并将 1-bit 硬判决上报给融合中心（FC），单节点因阴影衰落导致漏检率偏高（单节点检测率仅 $P_d = 0.70$，虚警率 $P_{fa} = 0.05$）。融合中心采用保守的 **OR 规则**（只要任意 1 台节点报告“有主用户”，全组即退避静默）：
- **全局协作检测率 $Q_d$**：

    $$Q_d = 1 - (1 - P_d)^K = 1 - (1 - 0.70)^5 = 1 - 0.00243 = \mathbf{99.76\%}$$

    （漏检概率从 $30\%$ 骤降至 **$0.24\%$**，几乎彻底消除阴影隐藏干扰！）
- **全局协作虚警率 $Q_{fa}$ 代价**：

    $$Q_{fa} = 1 - (1 - P_{fa})^K = 1 - (1 - 0.05)^5 = \mathbf{22.62\%}$$

    （虽然保住了主用户安全，但有 $22.6\%$ 的空闲好时机被误报浪费——工程上改用 $k\text{-out-of-}K$ 多数表决如 $k=2$ 可将 $Q_{fa}$ 压回 **$2.26\%$**，同时维持 $Q_d = \mathbf{96.9\%}$）。

---

## 4. 失效边界与工程落地现实

1. **纯终端本地频谱感知已基本被“地理数据库驱动（Database-Driven）”取代**：由于单靠能量检测撞死在 $-3\text{ dB}$ SNR Wall 上，且高阶循环平稳检测功耗远超电池节点预算，FCC 与 ETSI 现行商用规范（如 TVWS 与美国 3.5 GHz CBRS）**不再信任廉价终端自己“听一听就随便发”**，而是要求设备先通过已有窄带链路向云端频谱管理数据库（SAS / WSDB）报位置坐标获取合法可用信道清单，仅由极少数常供电专用高敏探针（ESC）负责监听雷达信号。
2. **控制信道悖论与感知-吞吐折中**：协作感知要求节点把判决结果传回融合中心，需要一条免干扰的公共控制信道（CCC）；且感知时间 $\tau_s$ 占帧周期 $T$ 的比例越大，留给业务传输的有效吞吐 $(1 - \tau_s/T) C$ 越低，频繁唤醒听频谱还会快速消耗传感节点电量。

---

## 参考文献

[1] T. Yucek and H. Arslan, "A Survey of Spectrum Sensing Algorithms for Cognitive Radio Applications," *IEEE Communications Surveys & Tutorials*, vol. 11, no. 1, pp. 116–130, 2009.  
[2] R. Tandra and A. Sahai, "SNR Walls for Signal Detection," *IEEE Journal of Selected Topics in Signal Processing*, vol. 2, no. 1, pp. 4–17, Feb. 2008.  
[3] I. F. Akyildiz, B. F. Lo, and R. Balakrishnan, "Cooperative Spectrum Sensing in Cognitive Radio Networks: A Survey," *Physical Communication*, vol. 4, no. 1, pp. 40–62, Mar. 2011.
