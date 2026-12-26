---
schema_version: '1.0'
id: iiot-predictive-maintenance
title: 工业 IoT 预测性维护
layer: 7
content_type: technical_analysis
difficulty: advanced
reading_time: 28
prerequisites:
  - tinyml-anomaly-detection-vibration
  - piezoelectric-vibration-sensor
tags:
  - 预测性维护
  - IIoT
  - 振动分析
  - RUL
  - 边缘AI
  - PHM
  - 故障诊断
---
# 工业 IoT 预测性维护

在连续化工、晶圆制造与汽车焊装产线上，一台主循环泵或高速电主轴突发抱轴停机，单小时产线停摆与在制品报废损失往往高达数万至数十万美元；而按固定日历工时拆机换轴承的定期预防性维护（Preventive Maintenance），又会把大量尚处于稳定服役期的健康轴承提前报废，甚至因重装对中不良引入人为早期故障。工业物联网预测性维护（Predictive Maintenance, PdM）要解决的核心工程问题是：**如何在强背景转频干扰与车间严格的网络隔离约束下，从高频振动、电流与温度信号中提前数天至数周捕捉微米级疲劳剥落冲击，并在边缘侧以极低上行带宽完成异常检测、故障部位定位与剩余使用寿命（Remaining Useful Life, RUL）估计**。

要让这套系统在真实工厂落地，必须同时算清两本硬账：一是**旋转机械故障冲击的物理传递与包络解调机制**（为什么早期点蚀直接看总有效值 RMS 毫无反应），二是**高频采样原始波形与边缘特征提取之间的带宽压缩与隔离网安全账本**。

---

## 1 全栈架构：从轴承座加速度计到 MES 工单闭环

工业现场的预测性维护严禁让云端或边缘 AI 容器越过可编程逻辑控制器（PLC）直接拉停高压电机。完整的 L1–L6 分层闭环如下：

```mermaid
flowchart TB
    subgraph L1["L1 物理传感与模拟前端"]
        Acc["三轴压电 IEPE / 宽带 MEMS 加速度计<br/>(刚性螺柱安装于轴承座负载区, fs = 25.6 kHz)"]
        Tacho["光电/霍尔键相转速计 + PT100 温度 + CT 电流<br/>(同步采集瞬时轴转频 fr 与负载工况)"]
        HardTrip["硬件振动保护继电器 / PLC 联锁回路<br/>(ISO 20816 Zone D 硬阈值直跳接触器)"]
    end

    subgraph L4L5["L4/L5 产线旁边缘网关 (快环信号处理与推理)"]
        DSP["抗混叠滤波 + 角域重采样 + 时域统计<br/>(v_RMS · 峰值 · 峭度 Kurtosis · 波峰因子)"]
        Env["共振带通滤波 + Hilbert 包络解调<br/>(提取 BPFO · BPFI · BSF · FTF 特征谱幅值)"]
        AI["轻量化诊断与退化推理 (INT8 1D-CNN / PINN)<br/>(工况分桶健康指数 HI + RUL 置信区间)"]
        Buf["本地环形闪存队列 (SQLite / 波形黑匣子)<br/>(断网暂存特征流 + 超阈值 0.64 s 原始快照)"]
    end

    subgraph L2L6["L2/L3/L6 OT-IT 边界与企业应用慢环"]
        Diode["工业防火墙 / 单向网闸 (IEC 62443 区域隔离)<br/>(OPC UA PubSub / MQTT over TLS 只读北向输出)"]
        MES["制造执行系统 (MES) / 计算机化维护管理系统 (CMMS)<br/>(排产窗口对齐 · 备件申领 · 检修工单闭环复核)"]
    end

    Acc -->|"24-bit 同步采样流"| DSP
    Tacho -->|"转速脉冲 + 4-20 mA"| DSP
    Acc -->|"模拟量直连"| HardTrip
    DSP --> Env
    Env --> AI
    AI -->|"稳态 256 B/10s 特征帧"| Buf
    Buf --> Diode
    Diode --> MES
```

---

## 2 L1 传感物理与滚动轴承特征故障频率

### 2.1 传感器选型与安装刚度对高频冲击的截断效应

旋转机械约 $40\%\text{--}50\%$ 的机械失效源于滚动轴承与齿轮啮合退化 [1]。早期轴承滚道表面出现几十微米宽的疲劳点蚀（Spalling）时，滚动体每次滚过缺陷边缘都会撞击激起持续时间仅亚毫秒级的微弱宽带冲击脉冲。能否抓到这组脉冲，首先取决于传感器带宽与安装接触刚度：

| 传感器与安装方式 | 有效 $3\,\text{dB}$ 平坦带宽 | 本底噪声密度 | 单点硬件成本量级 | 工程适用边界 |
|----------------|--------------------------|------------|----------------|------------|
| **工业 IEPE 压电加速度计 + M6 螺柱刚性安装** | $0.5\,\text{Hz}\text{--}15\,\text{kHz}$ | $5\text{--}20\,\mu g/\sqrt{\text{Hz}}$ | $150\text{--}600$ 美元 | 主泵、压缩机、精密主轴等关键机台，能完整保留高频共振包络 |
| **宽带三轴 MEMS（如 ST IIS3DWB）+ 环氧树脂胶粘** | $\text{DC}\text{--}6.3\,\text{kHz}$（ODR $26.7\,\text{kHz}$） | $75\text{--}110\,\mu g/\sqrt{\text{Hz}}$ | $15\text{--}60$ 美元 | 大规模辅机泵群、风机无线/有线巡检节点，性价比高 [2] |
| **双面磁座吸合安装** | 接触谐振跌至 $2\text{--}3\,\text{kHz}$ | 受表面粗糙度调制 | 附配件 $10\text{--}30$ 美元 | 仅适合手持点检或低频不平衡/不对中排查，会滤除早期轴承高频冲击 |

**采样率硬约束**：若要覆盖最高 $10\,\text{kHz}$ 的结构高频共振带并留出抗混叠数字滤波器过渡带，模数转换器（ADC）采样率通常取 **$f_s = 25.6\,\text{kHz}$**（对应奈奎斯特折叠频率 $12.8\,\text{kHz}$，$24\text{-bit}$ $\Sigma\text{-}\Delta$ ADC 动态范围 $>100\,\text{dB}$）。

### 2.2 滚动轴承四大特征故障频率公式

设轴的实际旋转频率为 $f_r = \text{RPM}/60$（单位 $\text{Hz}$），轴承内含 $N_b$ 颗滚动体，每颗滚动体直径为 $d$，轴承节圆直径（内外滚道中心圆直径）为 $D$，接触角为 $\alpha$。在纯滚动无打滑假设下，依据行星运动学速度关系，四个部位发生局部剥落时的周期性撞击特征频率为 [3]：

1. **外圈滚道缺陷通过频率（Ball Pass Frequency Outer, $\text{BPFO}$）**（外圈固定在轴承座上，滚动体公转依次碾过外圈固定缺陷点）：

    $$
    \text{BPFO} = \frac{N_b}{2} f_r \left(1 - \frac{d}{D}\cos\alpha\right)
    $$

2. **内圈滚道缺陷通过频率（Ball Pass Frequency Inner, $\text{BPFI}$）**（内圈随轴以 $f_r$ 高速旋转，相对滚动体公转迎面相向运动，因此撞击频率高于外圈，且受负载区进出调制常伴随 $\text{BPFI} \pm f_r$ 边频带）：

    $$
    \text{BPFI} = \frac{N_b}{2} f_r \left(1 + \frac{d}{D}\cos\alpha\right)
    $$

3. **滚动体自转缺陷频率（Ball Spin Frequency, $\text{BSF}$）**（滚动体上一处缺陷每自转一圈分别撞击内圈与外圈各一次，包络谱中常表现为 $2\times\text{BSF}$ 主峰）：

    $$
    \text{BSF} = \frac{D}{2d} f_r \left[1 - \left(\frac{d}{D}\cos\alpha\right)^2\right]
    $$

4. **保持架公转特征频率（Fundamental Train Frequency, $\text{FTF}$）**：

    $$
    \text{FTF} = \frac{1}{2} f_r \left(1 - \frac{d}{D}\cos\alpha\right)
    $$

注意 $\text{BPFO} + \text{BPFI} = N_b f_r$，且由于几何比值 $d/D$ 不是有理整数，上述四个特征频率均为轴转频 $f_r$ 的**非整数倍（Non-synchronous）**——这正是工程上将轴承剥落与转子质量不平衡（严格 $1\times f_r$）、联轴器不对中（严格 $2\times f_r, 3\times f_r$）及工频电磁振动（$2\times 50\,\text{Hz} = 100\,\text{Hz}$）区分开来的核心物理指纹。

---

## 3 L4/L5 边缘信号处理与诊断算法：峭度、包络解调与 RUL

### 3.1 为什么直接做普通 FFT 抓不到早期轴承裂纹？

早期微点蚀产生的冲击力脉宽极窄（约 $0.1\,\text{ms}$），总能量不到整机转子不平衡与流体脉动振动能量的 $1\%$。在直接对原始加速度波形 $x[n]$ 做快速傅里叶变换（FFT）得到的频谱中：
- 低频段（$0\text{--}500\,\text{Hz}$）完全被高能量的 $1\times f_r, 2\times f_r$ 淹没，$\text{BPFO}$ 基频处几乎看不到尖峰；
- 窄脉冲真正干的事情，是像小锤敲钟一样周期性地激起了轴承座或传感器壳体在高频段（例如 $f_c \in [2.5, 6.5]\,\text{kHz}$）的**结构固有共振**。此时的振动信号在数学上是高频共振载波被低频故障重复率 $f_{\text{fault}}$（如 $\text{BPFO}$）做**幅值调制（Amplitude Modulation）**的结果，能量分散在高频共振中心频率两侧的密集边带 $f_c \pm k\cdot f_{\text{fault}}$ 中。

### 3.2 峭度（Kurtosis）与 Hilbert 包络解调不跳步流水线

边缘网关在一个采样时间窗 $N$ 个采样点（输入张量 $\mathbf{x} \in \mathbb{R}^{N}$，单位 $\text{m/s}^2$）上依次执行两级物理特征提取（遵循 **ISO 13373-1:2002** 与 **ISO 13373-2:2016** 振动监测与信号处理标准 [4]）：

1. **时域冲击敏感度指标——峭度（Kurtosis）与有效值联合判据**：
    对零均值化后的离散序列 $x_1, \dots, x_N$（均值 $\mu = \frac{1}{N}\sum_{n=1}^N x_n$，标准差 $\sigma = \sqrt{\frac{1}{N}\sum_{n=1}^N (x_n - \mu)^2}$），归一化四阶中心矩（峭度）定义为：

    $$
    K = \frac{\frac{1}{N}\sum_{n=1}^{N} (x_n - \mu)^4}{\sigma^4}
    $$

    - **健康轴承**：表面粗糙度引起的随机摩擦接近高斯白噪声，理论峭度 **$K \approx 3.0$**；
    - **早期局部点蚀**：偶发尖锐冲击使尾部分布变厚，总有效值 $\sigma$ 几乎未涨，但四次方项急剧放大，峭度迅速攀升至 **$K \in [4.5, 15.0]$**；
    - **晚期全面剥落陷阱**：当滚道整圈都磨烂时，稀疏脉冲退化为高幅值连续随机噪声，分母 $\sigma^4$ 暴涨，**峭度反而从高位跌回 $3.0\text{--}3.5$**！因此工程状态机绝对不能单看峭度报警，必须与 $10\text{--}1000\,\text{Hz}$ 积分得到的振动速度有效值 $v_{\text{RMS}}$（按 **ISO 20816-3:2022** 工业机器振动烈度标准划界 [5]）做或门联合锁定。

2. **Hilbert 包络解调（Envelope Demodulation）四步变换**：
    - **步骤 1（带通截取共振区）**：用四阶巴特沃斯带通滤波器（通带 $[f_{\text{low}}, f_{\text{high}}]$，例如 $[2.5, 6.5]\,\text{kHz}$，避开低频大振幅转频干扰）滤出高频调制冲击波 $x_{\text{bp}}[n]$；
    - **步骤 2（构造解析信号）**：通过频域移相 $-90^\circ$ 求得希尔伯特变换 $\hat{x}_{\text{bp}}[n] = \mathcal{H}\{x_{\text{bp}}[n]\}$，拼成复解析信号：

        $$
        z[n] = x_{\text{bp}}[n] + j\,\hat{x}_{\text{bp}}[n]
        $$

    - **步骤 3（取模剥离载波得包络）**：计算瞬时包络幅值并去除直流分量：

        $$
        e[n] = \lvert z[n] \rvert - \frac{1}{N}\sum_{k=0}^{N-1}\lvert z[k] \rvert = \sqrt{x_{\text{bp}}^2[n] + \hat{x}_{\text{bp}}^2[n]} - \bar{e}
        $$

    - **步骤 4（包络谱检索特征阶次）**：对 $e[n]$ 乘汉宁窗后做实数 FFT，得到包络功率谱 $E(f) = \frac{2}{N}\lvert \text{FFT}\{w[n]e[n]\} \rvert$。此时原本藏在几千赫兹共振带里的调制周期被直接搬移回基带，在 $E(\text{BPFO})$、$E(2\cdot\text{BPFO})$ 或 $E(\text{BPFI})$ 处浮现出清晰的离散谱线 [3]。

### 3.3 从异常检测到 RUL 预测的模型分工

在物理特征之上，边缘侧与平台侧按数据完备度分层部署三类模型：
- **无监督异常检测（零故障样本冷启动）**：以多频带包络能量、峭度、$v_{\text{RMS}}$、电机定子电流基波负载比与轴承温升构成特征向量 $\mathbf{f}_t \in \mathbb{R}^{16}$，按转速/负载工况分桶（Regime Bucketing）训练马氏距离、Isolation Forest 或轻量化自编码器，消除“满载正常振动比空载故障振动还大”的误报。
- **故障分类诊断**：结合包络谱阶次特征输入 LightGBM 或量化后的 INT8 1D-CNN，输出正常、内圈剥落、外圈剥落、滚动体缺陷、不对中、松动等类别及贡献频段解释。
- **剩余使用寿命（RUL）退化外推**：对已检出早期裂纹进入劣化期的机台，构建单调健康指数（Health Indicator, HI），结合物理疲劳裂纹扩展 Paris 定律 $\frac{\mathrm{d}a}{\mathrm{d}N_{\text{cyc}}} = C(\Delta K_{\text{stress}})^m$ 约束的物理信息神经网络（PINN）或状态空间粒子滤波（Particle Filter），在线更新退化速率参数，输出到达 **ISO 20816-3:2022 Zone C/D 停机阈值（如刚性基础中型电机 $v_{\text{RMS}} = 4.5\,\text{mm/s}$）** 的剩余小时数及 $90\%$ 预测区间 [5][6]。

---

## 4 不跳步手算算例：轴承故障频率定位与车间百通道带宽账本

### 算例 1：6205-2RS 深沟球轴承特征频率与采样窗长核算

以工业电机驱动端常用的 **SKF 6205-2RS 深沟球轴承**（这也是凯斯西储大学 CWRU 轴承公开基准试验台的驱动端轴承型号 [7]）为例，已知几何与运行参数：
- 滚动体颗数 $N_b = 9$，滚动体直径 $d = 7.94\,\text{mm}$，节圆直径 $D = 39.04\,\text{mm}$，深沟球轴承径向负载接触角 $\alpha = 0^\circ$（$\cos\alpha = 1$）；
- 键相传感器实测四极异步电机满载转速 $\text{RPM} = 1797\,\text{r/min}$，边缘网关采样率 $f_s = 25,600\,\text{Hz}$，单帧 FFT 采样点数 $N = 16,384$。

**第 1 步：计算转频与几何直径比**

$$
f_r = \frac{1797}{60} = 29.95\,\text{Hz}, \qquad \frac{d}{D}\cos\alpha = \frac{7.94}{39.04} \times 1 = 0.20338
$$

**第 2 步：逐一代入公式算出四个特征故障频率**
- 外圈故障频率：

    $$
    \text{BPFO} = \frac{9}{2} \times 29.95 \times (1 - 0.20338) = 134.775 \times 0.79662 = \mathbf{107.36\,\text{Hz}}\quad(\approx 3.585\,f_r)
    $$

- 内圈故障频率：

    $$
    \text{BPFI} = \frac{9}{2} \times 29.95 \times (1 + 0.20338) = 134.775 \times 1.20338 = \mathbf{162.19\,\text{Hz}}\quad(\approx 5.415\,f_r)
    $$

- 滚动体自转频率：

    $$
    \text{BSF} = \frac{39.04}{2 \times 7.94} \times 29.95 \times (1 - 0.20338^2) = 2.4584 \times 29.95 \times 0.95864 = \mathbf{70.58\,\text{Hz}}\quad(2\times\text{BSF} = 141.17\,\text{Hz})
    $$

- 保持架公转频率：

    $$
    \text{FTF} = \frac{1}{2} \times 29.95 \times (1 - 0.20338) = \mathbf{11.93\,\text{Hz}}\quad(\approx 0.398\,f_r)
    $$

**第 3 步：校验边缘包络谱频率分辨率能否避开谐波混淆**
在 $f_s = 25,600\,\text{Hz}$、点数 $N = 16,384$ 下，单帧采集时长 $T_{\text{win}} = \frac{16384}{25600} = 0.64\,\text{s}$，频谱栅格分辨率为：

$$
\Delta f = \frac{f_s}{N} = \frac{25600}{16384} = \mathbf{1.5625\,\text{Hz}}
$$

检查邻近转频谐波与工频干扰：$3\times f_r = 89.85\,\text{Hz}$，$2\times\text{电网工频} = 100.00\,\text{Hz}$，$4\times f_r = 119.80\,\text{Hz}$。$\text{BPFO} = 107.36\,\text{Hz}$ 距离最近的 $100\,\text{Hz}$ 电磁振动峰值相差 $7.36\,\text{Hz}$（约 $4.7$ 个频率 bin），距离 $4\times f_r$ 相差 $12.44\,\text{Hz}$（约 $8.0$ 个频率 bin）——**分辨率完全足以无歧义剥离外圈点蚀与电气/机械转频谐波**；反之，若为了省内存把窗长砍到 $N = 1024$ 点（$\Delta f = 25\,\text{Hz}$），$\text{BPFO}$ 就会与 $100\,\text{Hz}$ 及 $4\times f_r$ 糊进同一个频点导致彻底误诊！

---

### 算例 2：百台泵群 $25.6\,\text{kHz}$ 原始上云 vs 边缘特征压缩带宽与经济账本

设某晶圆厂动力车间部署 **100 台**关键真空泵与冷却水循环泵，每台泵安装 1 颗三轴振动传感器（3 通道 $\times 25.6\,\text{kHz} \times 24\text{-bit}$ = 3 Bytes/样本）+ 1 路温度与电流监测：

1. **方案 A（原始波形全量实时回传中心平台）**：
    - 单台泵原始净数据率：$3 \times 25,600 \times 3\,\text{B/s} = 230,400\,\text{B/s} = 225\,\text{KiB/s}$（计入 TCP/IP 与 MQTT 封装开销约 $1.95\,\text{Mbps}$）；
    - 100 台泵并发总上行带宽：**$195\,\text{Mbps}$ 持续吞吐**，日增原始数据量：$230,400 \times 100 \times 86,400 = \mathbf{1.99\,\text{TB/天}}$（年存储膨胀约 $726\,\text{TB}$），车间无线网关或跨网闸带宽直接饱和。
2. **方案 B（边缘网关本地 FFT/包络解调 + 异常触发波形快照）**：
    - **稳态周期上报**：边缘网关（如搭载 ARM Cortex-A53/A72 的工业网关）每 $10\,\text{s}$ 采集一段 $0.64\,\text{s}$ 窗口，本地耗时 $< 8\,\text{ms}$ 完成带通滤波、Hilbert 包络 FFT 与 INT8 1D-CNN 推理，仅封装上传 **1 帧特征报文**：含时间戳与机台 ID（16 B）、转速/电流/温度（12 B）、三轴 $v_{\text{RMS}}$/加速度 RMS/峰值/峭度（$3\times 4\times 4 = 48\,\text{B}$）、三轴四大轴承特征包络幅值与前三阶转频幅值（$3\times 7\times 4 = 84\,\text{B}$）、健康指数 HI 与诊断状态码（16 B）及协议头开销（80 B），单帧共计 **$256\,\text{Bytes}$**；
    - **稳态总带宽**：单台平均速率 $25.6\,\text{B/s}$，100 台合计仅 **$2.56\,\text{KB/s}$（$20.48\,\text{kbps}$）**，日数据量仅 **$221.2\,\text{MB/天}$**；
    - **异常快照触发**：仅当某台泵峭度突增 $>4.5$ 或 $v_{\text{RMS}}$ 越过 **ISO 20816-3 Zone B/C 预警线（$2.8\,\text{mm/s}$）** 时，网关才额外打包上传一段 $0.64\,\text{s}$ 三轴原始波形（$3 \times 16384 \times 3\,\text{B} = 147.46\,\text{KB}$）供机械工程师复核包络谱。即使全车间每天触发 20 次预警快照（共 $2.95\,\text{MB}$），**总网络与存储开销相对全量回传压缩比仍高达约 $8,900:1$**。
3. **停机盈亏平衡点核算**：若单套工业级三轴传感 + 边缘网关分摊软硬件实施成本为 $1,200$ 美元/台（100 台总投入 $12$ 万美元，年运维订阅 $1.8$ 万美元），只要该瓶颈车间单次非计划抱轴停机损失为 $4.5$ 万美元，**全年仅需提前识别并避免 3 次突发非计划停机（挽回损失 $13.5$ 万美元），即可在首年收回全部硬件与实施投入**；反之，若部署在随时有冷备机切换、坏了也不影响主产线节拍的普通排风扇上（单次故障停机损失接近 0 美元），盲目上 PdM 就永远算不平 ROI。

---

## 5 L6 安全合规与断网降级状态机

工业现场的预测性维护系统横跨 OT 生产控制网与 IT 运维管理网，必须严格遵循 **IEC 62443-3-3** 工业通信网络安全分区规范与确定性降级设计：

1. **读写权限硬物理隔离**：振动边缘网关对 PLC / 变频器（获取转速、负载电流）仅开放**只读采集接口**，北向经工业DMZ 区或单向数据二极管将 OPC UA / MQTT TLS 1.3 告警推送至 MES/CMMS 生成检修工单。**绝对禁止**算法容器下发任何停机或调速控制帧；当轴承劣化到危及人身与设备安全的极限（例如 **ISO 20816-3 Zone D：$v_{\text{RMS}} \ge 4.5\,\text{mm/s}$** 或轴承温度 $\ge 95\,^\circ\text{C}$ 持续 $2.0\,\text{s}$）时，必须由本机硬接线振动保护继电器或安全 PLC 直接切断主接触器。
2. **北向断网本地自治状态机**：
    - `ONLINE_MONITORING`：网关每 $10\,\text{s}$ 上报特征帧，每小时接收一次平台侧下发的工况基线更新；
    - `OFFLINE_AUTONOMOUS`（检测到 MQTT/OPC UA 北向连接超时 $>30\,\text{s}$）：网关冻结当前已签名的 INT8 模型权重与 ISO 20816 本地阈值表，特征流与异常原始波形写入本地工业级 eMMC/SSD 环形缓冲区（按单台 $2.2\,\text{MB/天}$ 计，$16\,\text{GB}$ 本地分区可离线无损缓存 **70 台泵连续 100 天**的特征与告警快照），同时通过本地 Modbus RTU 继电器点亮车间机台旁三色声光警示柱通知巡检员；
    - `RECONNECT_BACKFILL`（链路恢复）：按单调递增序列号与硬件 RTC 时间戳限速异步补传积压告警与特征，防止百台网关同时重连引发消息代理风暴。

---

## 6 失效边界与工程陷阱

1. **变转速工况下的频谱涂抹（Spectral Smearing）**：前文公式假设采样窗口 $0.64\,\text{s}$ 内轴转频 $f_r$ 恒定。对于风力发电机、伺服主轴、变频加减速冲压机或矿用提升机，窗口内转速剧烈波动会导致 $\text{BPFO}$ 在频谱上被拉宽抹平甚至彻底消失！此类变工况设备**严禁直接做等时间间隔 FFT**，必须同步接入编码器或键相脉冲，在边缘 DSP 上先做**计算阶次跟踪（Computed Order Tracking / 角域等角度重采样）**，把横轴从赫兹（$\text{Hz}$）变换为每转阶次（Orders），才能恢复尖锐的故障谱线 [3]。
2. **公开实验室基准的跨机台泛化幻觉**：学术论文在 CWRU 等电火花人工切槽轴承数据集上常报告 $98\%\text{--}99.9\%$ 的分类准确率，但已有机械动力学权威复现实验（Smith & Randall, 2015 [7]）指出，很多深度模型实际上学到的是不同试验批次的台架背景机械谐振指纹而非轴承缺陷本身；一旦把 A 台电机上训练的端到端原始波形 1D-CNN 直接迁移到同型号但地脚螺栓预紧力、联轴器刚度略有不同的 B 台电机上，准确率会断崖跌落 $20\text{--}40$ 个百分点。**工程铁律**：输入端必须先做包络阶次归一化与工况分桶物理对齐，绝不拿原始时域波形硬训黑箱分类器去跨机台裸跑 [7][8]。
3. **极低速重载轴承（$< 60\,\text{rpm}$）加速度能量失灵**：在回转窑、盾构机主轴承或风电主轴等超低转速场景下，滚动体滚过裂纹的撞击相对速度极低，宏观加速度冲击能量被淹没在热噪声中（普通 $10\,\text{kHz}$ 压电振动方案失效），此时必须切换至 $100\text{--}500\,\text{kHz}$ 高频**声发射（Acoustic Emission, AE）**应力波传感或在线铁谱油液磨粒监测。

---

## 参考文献

[1] Y. Lei, N. Li, L. Guo, N. Li, T. Yan, and J. Lin, "Machinery health prognostics: A systematic review from data acquisition to RUL prediction," *Mechanical Systems and Signal Processing*, vol. 104, pp. 799–834, May 2018.

[2] STMicroelectronics, *IIS3DWB: Ultra-wide-bandwidth, low-noise, 3-axis digital vibration sensor Datasheet*, Rev. 4, 2023.

[3] R. B. Randall and J. Antoni, "Rolling element bearing diagnostics—A tutorial," *Mechanical Systems and Signal Processing*, vol. 25, no. 2, pp. 485–520, Feb. 2011.

[4] ISO, *Condition monitoring and diagnostics of machines — Vibration condition monitoring — Part 1: General procedures (ISO 13373-1:2002) & Part 2: Processing, analysis and presentation of vibration data (ISO 13373-2:2016)*, International Organization for Standardization, 2002 / 2016.

[5] ISO, *Mechanical vibration — Measurement and evaluation of machine vibration — Part 1: General guidelines (ISO 20816-1:2016) & Part 3: Industrial machinery with a power rating above 15 kW and operating speeds between 120 r/min and 30 000 r/min (ISO 20816-3:2022)*, International Organization for Standardization, 2016 / 2022.

[6] A. Saxena, K. Goebel, D. Simon, and N. Eklund, "Damage propagation modeling for aircraft engine run-to-failure simulation," in *Proc. Int. Conf. Prognostics and Health Management (PHM)*, Denver, CO, USA, Oct. 2008, pp. 1–9 (NASA C-MAPSS Benchmark).

[7] W. A. Smith and R. B. Randall, "Rolling element bearing diagnostics using the Case Western Reserve University data: A benchmark study," *Mechanical Systems and Signal Processing*, vol. 64–65, pp. 100–131, Dec. 2015.

[8] W. Li et al., "Deep transfer learning for intelligent fault diagnosis: Survey and perspective," *Mechanical Systems and Signal Processing*, vol. 167, Art. no. 108581, Mar. 2022.
