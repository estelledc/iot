---
schema_version: '1.0'
id: power-side-channel-tinyml-anomaly-detection
title: 基于功耗侧信道数据的自治 TinyML 异常检测
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 18
prerequisites:
  - edge-anomaly-detection
  - tinyml-mcu-deployment
  - side-channel-attack-defense
tags:
  - TinyML
  - Power Side-Channel
  - Anomaly Detection
  - MCU
  - On-Device Training
target_paper:
  title: "Fully Autonomous Z-Score-Based TinyML Anomaly Detection on Resource-Constrained MCUs Using Power Side-Channel Data"
  authors:
    - Abdulrahman Albaiz
    - Fathi Amsaad
  year: 2026
  doi: 10.1109/SATC69565.2026.11542250
  url: https://arxiv.org/abs/2604.08581v1
---
# 基于功耗侧信道数据的自治 TinyML 异常检测

给已投产的嵌入式控制器或封闭机电设备加装异常检测（无论是抓恶意固件篡改还是抓执行器机械故障），传统驻机软件代理（On-Host Agent）会撞上两堵硬墙：

1. **侵占被测系统资源且缺乏隔离性**：在被监测固件内部插入特征统计与模型推理任务，会抢占紧缺的实时中断响应预算与栈空间；更致命的是，一旦被测固件遭到控制流劫持或 Rootkit 篡改，运行在同一地址空间下的检测代码会被攻击者一并屏蔽[3][4]。
2. **离线云端训练难以适配单机个体差异**：不同批次家电压缩机、工业继电器或嵌入式开发板存在明显的器件公差与老化差异，把所有节点的电流波形传回云端离线训练再下发模型，不仅暴露网络依赖，还会因个体偏移产生大量误报。

Albaiz 与 Amsaad 在 `arXiv:2604.08581v1`（IEEE SATC 2026）[1] 中展示了一条极简而实用的工程路径：**用外部非侵入式功耗侧信道（Power Side-Channel）做物理探针，把在线特征提取、基线自学习（On-Device Autonomous Calibration）与 Z-score 实时异常判定全部塞进一颗独立的低功耗 STM32 微控制器中**。系统全程不改被测设备一行固件、不连外部云服务器，仅靠 **约 $3.3\text{ KB}$ SRAM 与 $63\text{ KB}$ Flash**，就在真实设备连续 14 天测试中实现了数十微秒级推理与零漏报/零误报的稳态异常检出[1]。

---

## 1. 物理信号链：从供电母线电流轨迹 $I(t)$ 到数字 RMS 特征

功耗侧信道监测的物理根基在于：**无论是机电负载的机械卡滞/温控失灵，还是被测 MCU 内部执行的指令序列变更（例如正常休眠轮询被篡改为高频加密外传或死循环），都会直接改变供电回路的瞬时动态电流轨迹 $I(t)$**[1][3]。

### 1.1 两类非侵入式电流传感前端

根据被测对象电流幅值与频带需求，硬件前端采用以下两种电路之一接入监测 MCU（如 STM32 系列）的 12-bit 逐次逼近型模数转换器（SAR ADC，参考电压 $V_{\text{ref}} = 3.3\text{ V}$，量化分辨率 $\Delta V = \frac{3.3}{4095} \approx 0.806\text{ mV/LSB}$）：

1. **霍尔效应电流传感器前端（面向安培级家电/工业执行器，原论文实验方案[1]）**：
   将被测负载供电线串入 **ACS712** 线性霍尔电流传感器，原边与副边天然电气隔离。传感器将瞬时电流 $I(t)$ 线性转换为以静态零点 $V_{\text{offset}}$ 为中心的模拟电压（经分压匹配 $3.3\text{ V}$ ADC 量程后有效灵敏度记为 $S$，典型规格 $66\sim 185\text{ mV/A}$）：

    $$V_{\text{adc}}(t) = V_{\text{offset}} + S \cdot I(t)$$

2. **精密分流电阻 + 电流检测放大器前端（面向毫安级嵌入式板卡/MCU 指令级侧信道[3][4]）**：
   在被测芯片 $V_{DD}$ 供电轨串联低寄生电感精密分流电阻 $R_{\text{shunt}}$（典型值 $0.1\,\Omega\sim 1.0\,\Omega$，压降控制在 $<50\text{ mV}$ 以免影响被测 MCU 正常供电），经零漂移仪表/电流检测放大器（如 INA219 / INA240，增益 $G = 20\sim 100$）放大后送入监测 ADC：

    $$V_{\text{adc}}(t) = V_{\text{ref\_mid}} + G \cdot R_{\text{shunt}} \cdot I(t)$$

### 1.2 窗口化数字转换与均方根（RMS）特征提取

监测端 STM32 以采样率 $f_s$ 通过定时器触发 ADC + DMA 连续采集长度为 $M$ 的离散数字码窗口 $\{c_{t,1}, c_{t,2}, \dots, c_{t,M}\} \in [0, 4095]^M$（对应第 $t$ 个时间窗）。

1. **去直流零偏并还原物理电流（单位：$\text{A}$）**：利用空载标定或窗口均值扣除零偏码值 $c_{\text{offset}}$，按标度因子 $\kappa = \frac{V_{\text{ref}}}{4095 \cdot S}$（分流电阻方案中 $S = G \cdot R_{\text{shunt}}$）还原瞬时电流：

    $$i_{t,m} = \kappa \cdot \left(c_{t,m} - c_{\text{offset}}\right), \quad m = 1, \dots, M$$

2. **窗口级 RMS 电流计算**[1]：对于交流供电设备（如 $50/60\text{ Hz}$ 家电压缩机）或周期脉冲数字电路，瞬时采样值随相位剧烈摆动，因此在完整整数周期窗口 $M$ 上提取均方根（Root Mean Square, RMS）电流作为核心特征标量 $x_t$：

    $$x_t = I_{\text{rms}}(t) = \sqrt{\frac{1}{M} \sum_{m=1}^{M} i_{t,m}^2}$$

    若需捕捉更细粒度的波形畸变（如恶意指令注入造成的局部电流尖峰或谐波异常），可在同一 DMA 缓冲区上同步提取窗口峰值电流 $I_{\text{peak}}(t) = \max_m |i_{t,m}|$、峰值因子（Crest Factor $= I_{\text{peak}} / I_{\text{rms}}$）与一阶差分能量，组成低维特征向量 $\mathbf{x}_t \in \mathbb{R}^D$（$D \le 8$）。

---

## 2. 端侧全自治基线学习与 Z-Score / TinyML 级联判异

论文强调“**全自治（Fully Autonomous）**”：设备在现场上电后，无需 PC 下发预训练权重，直接在 MCU 片上经历“**本地自学习阶段（Autonomous Training Phase）→ 实时监控推理阶段（Inference Phase）**”两态切换[1]。

### 2.1 Welford 在线增量均值与方差算法（$\mathcal{O}(1)$ 内存自训练）

假设自学习阶段需要观测最初 $N_{\text{cal}}$ 个正常窗口（例如以 $1\text{ Hz}$ 窗口率连续观测数小时至数天，共数万个样本）。如果把所有 $x_1, \dots, x_{N_{\text{cal}}}$ 全部存进数组再求均值与标准差，仅 `float32` 数组就要吃掉上百 KB SRAM；而若直接累加 $\sum x_t$ 与 $\sum x_t^2$，在单精度浮点下又会遭遇大数吃小数与灾难性相减抵消。

嵌入式端标准解法是采用 **Welford 在线递推算法**[2]，在片上只维护 **3 个标量寄存器** $(n, \mu_n, M_{2,n})$（初始化 $n=0, \mu_0=0, M_{2,0}=0$）。每到达一个新训练窗口特征 $x_n$，执行常数步原地更新：

$$n \leftarrow n + 1$$

$$\delta = x_n - \mu_{n-1}, \quad \mu_n = \mu_{n-1} + \frac{\delta}{n}$$

$$M_{2,n} = M_{2,n-1} + \delta \cdot (x_n - \mu_n)$$

当 $n = N_{\text{cal}}$ 自学习期结束时，立即得到数值稳定的基线均值 $\mu$ 与无偏样本标准差 $\sigma$：

$$\mu = \mu_{N_{\text{cal}}}, \quad \sigma = \sqrt{\frac{M_{2, N_{\text{cal}}}}{N_{\text{cal}} - 1}}$$

整个自学习阶段无论持续 10 分钟还是 14 天，**历史样本缓冲区开销恒为 $0\text{ Bytes}$，统计状态寄存器仅占 $12\text{ Bytes}$**。

### 2.2 Z-Score 阈值自适应校准与可选二级微型 TinyML 模型

进入实时推理阶段后，对每个新窗口 $x_t$ 计算归一化 Z-score 异常度[1]：

$$z_t = \frac{|x_t - \mu_t|}{\sigma_t + \epsilon}$$

其中 $\epsilon = 10^{-6}\text{ A}$ 防止恒流稳态负载下 $\sigma_t \approx 0$ 引发浮点除零溢出。

- **单级自治统计判异（原论文主架构[1]）**：设定阈值 $\gamma$（高斯分布假设下 $\gamma = 3.0$ 覆盖 $99.73\%$ 正常波动；针对偏态负载波动，可在自学习期末段额外扫描一轮校验窗，取最大观测 Z-score 乘以安全裕度系数 $\eta = 1.25$，即 $\gamma = \eta \cdot \max_{t \in \text{val}} z_t$ 实现自适应校准）。为滤除电网开关瞬态浪涌毛刺，要求**连续 $K$ 个窗口满足 $z_t > \gamma$** 才拉高硬件告警引脚。
- **缓慢温漂的带门控基线追踪**：运行期环境温度缓变会引起电流基准微移。仅当当前窗口严格满足正常深区条件（如 $z_t < 1.5$）时，才允许以极小指数步长 $\alpha_{\text{drift}} = 10^{-4}$ 慢速更新基线：

    $$\mu_{t+1} = (1 - \alpha_{\text{drift}})\mu_t + \alpha_{\text{drift}} x_t, \quad \sigma_{t+1}^2 = (1 - \alpha_{\text{drift}})\sigma_t^2 + \alpha_{\text{drift}}(x_t - \mu_t)^2$$

    一旦 $z_t \ge 1.5$ 立即冻结 $(\mu_t, \sigma_t)$，防止异常信号反过来污染正常基线。
- **二级轻量 TinyML 协同（多特征场景扩展）**：当提取了 $D$ 维侧信道特征（RMS、峰值因子、频段能量比）需捕捉多特征组合异常时，将各维独立计算的 Z-score 标准化向量 $\tilde{\mathbf{x}}_t = (\mathbf{x}_t - \boldsymbol{\mu}) \oslash (\boldsymbol{\sigma} + \epsilon) \in \mathbb{R}^D$ 直接作为已完美归一化的输入送入 INT8 微型全连接自编码器（如 $8 \to 4 \to 2 \to 4 \to 8$）或微型单类分类头：第一级单维 $\max_j |z_{t,j}| > \gamma_1$ 快速拦截显著幅值异常，未越界样本再经百字节级 TinyML 网络抓跨维比例失常。

---

## 3. 最小可跟算例与 KB 级 SRAM 内存账本

### 3.1 手算算例：ADC 采样 → Welford 基线生成 → 微秒级告警

设监测端为 **STM32（12-bit ADC, $V_{\text{ref}}=3.3\text{ V}$）+ 分压适配后的电流探头（等效灵敏度 $S = 100\text{ mV/A}$，零电流偏置码 $c_{\text{offset}} = 2048$）**，则单 LSB 对应电流量化步长为 $\kappa = \frac{3.3}{4095 \times 0.100} = 8.059\text{ mA/LSB}$。

假设自学习阶段简化取 $N_{\text{cal}} = 4$ 个正常稳态窗口，测得窗口 $I_{\text{rms}}$ 依次为 $x_1 = 0.80\text{ A}, x_2 = 0.84\text{ A}, x_3 = 0.78\text{ A}, x_4 = 0.82\text{ A}$，逐步手算 Welford 寄存器：

1. $n=1$: $\mu_1 = 0.8000,\; M_{2,1} = 0.0000$
2. $n=2$: $\delta = 0.84 - 0.80 = +0.0400 \implies \mu_2 = 0.80 + \frac{0.04}{2} = 0.8200,\; M_{2,2} = 0 + 0.04 \times (0.84 - 0.82) = 0.00080$
3. $n=3$: $\delta = 0.78 - 0.82 = -0.0400 \implies \mu_3 = 0.82 - \frac{0.04}{3} = 0.8067,\; M_{2,3} = 0.00080 + (-0.04)\times(0.78 - 0.8067) = 0.001867$
4. $n=4$: $\delta = 0.82 - 0.8067 = +0.0133 \implies \mu_4 = 0.8067 + \frac{0.0133}{4} = \mathbf{0.8100\text{ A}},\; M_{2,4} = 0.001867 + 0.0133 \times (0.82 - 0.8100) = \mathbf{0.00200}$
5. **固化基线**：$\mu = 0.8100\text{ A}$，$\sigma = \sqrt{0.00200 / (4 - 1)} = \mathbf{0.02582\text{ A}}$，设告警门限 $\gamma = 3.5$。
6. **推理时刻 $t=5$**（被测控制器风扇卡滞或后台被植入高频异常发送任务，电流抬升至 $x_5 = 0.96\text{ A}$，仅比均值高 $150\text{ mA}$）：

    $$z_5 = \frac{|0.9600 - 0.8100|}{0.02582 + 10^{-6}} = \frac{0.1500}{0.02582} = \mathbf{5.81} > 3.5 \implies \text{检出异常！}$$

### 3.2 STM32 实测结果与逐字节内存拆解

Albaiz 与 Amsaad[1] 在 **STM32 微控制器 + ACS712** 硬件平台上，针对一台家用小型冰箱（Mini-Fridge）采集了连续 **14 天**的正常运行与诱发异常（如门封漏冷、温控失常）功耗侧信道数据集进行端到端验证：

- **实测检测精度**：测试集上取得 **Precision $= 1.00$、Recall $= 1.00$（$F_1 = 1.00$）** 的零误报/零漏报分离效果（因冰箱压缩机失常周期与稳态周期的积分电流能量差异显著）[1]；
- **实测资源消耗**：单次推理耗时仅 **数十微秒（tens of $\mu\text{s}$）**，全固件总占用仅 **约 $3.3\text{ KB}$ SRAM 与 $63\text{ KB}$ Flash**[1]。

把这 **$3.3\text{ KB}$ SRAM** 拆到字节级别，可以清晰看到端侧侧信道方案为什么能跑在最廉价的 $8\sim 32\text{ KB}$ RAM 单片机上：

| 内存模块 | 数据结构与尺寸明细 | SRAM 占用 | Flash 占用 |
| :--- | :--- | :--- | :--- |
| **ADC DMA 乒乓采样缓冲** | `uint16_t adc_buf[2][512]`（双缓冲半满/全满中断无损采样） | $2,048\text{ B}$ ($2.0\text{ KB}$) | $0\text{ B}$ |
| **Welford 与 Z-score 状态机** | `n` (`uint32`), `mu`, `m2`, `sigma`, `gamma`, 防抖计数器等 | $< 64\text{ B}$ | $< 1\text{ KB}$ (代码) |
| **MCU 运行栈与外设驱动 (HAL)** | 主栈 MSP (`1 KB`) + ADC/DMA/UART/Timer 句柄结构体 | $\approx 1,200\text{ B}$ ($1.2\text{ KB}$) | $\approx 62\text{ KB}$ (含标准数学库/驱动) |
| **单级系统合计（对齐原论文实测[1]）** | — | **$\approx 3.3\text{ KB}$** | **$\approx 63\text{ KB}$** |
| *(可选扩展)* **二级 INT8 微型 AE ($8\to 4\to 2\to 4\to 8$)** | 权重 $80\text{ B}$ + 量化参数 $64\text{ B}$ + 乒乓激活缓冲 $128\text{ B}$ | $+0.2\text{ KB}$ | $+2.5\text{ KB}$ (含算子) |

```c
/* 嵌入式 C99 核心状态机：零动态内存分配的自治 Welford 自学习 + 门控 Z-score 判异 */
#include <math.h>
#include <stdint.h>
#include <stdbool.h>

typedef struct {
    uint32_t n;
    uint32_t cal_target;     /* 自学习窗口总数 N_cal */
    float mu;
    float m2;
    float sigma;
    float threshold;         /* Z-score 阈值 gamma */
    uint8_t debounce_cnt;
    uint8_t debounce_limit;  /* 连续越界窗口数 K */
    bool calibrated;
} SideChannelDetector;

bool sc_detector_step(SideChannelDetector *det, float i_rms, float *out_z) {
    if (!det->calibrated) {
        det->n += 1U;
        float delta = i_rms - det->mu;
        det->mu += delta / (float)det->n;
        det->m2 += delta * (i_rms - det->mu);
        if (det->n >= det->cal_target && det->cal_target > 1U) {
            det->sigma = sqrtf(det->m2 / (float)(det->n - 1U));
            det->calibrated = true;
        }
        *out_z = 0.0f;
        return false;
    }

    float z = fabsf(i_rms - det->mu) / (det->sigma + 1e-6f);
    *out_z = z;

    /* 仅在深正常区极慢速跟踪环境温漂，异常疑似区立即冻结基线 */
    if (z < 1.5f) {
        const float alpha = 1e-4f;
        float diff = i_rms - det->mu;
        det->mu += alpha * diff;
        det->sigma = sqrtf((1.0f - alpha) * det->sigma * det->sigma + alpha * diff * diff);
    }

    if (z > det->threshold) {
        if (det->debounce_cnt < 255U) det->debounce_cnt++;
    } else {
        det->debounce_cnt = 0U;
    }
    return (det->debounce_cnt >= det->debounce_limit);
}
```

---

## 4. 失效边界与工程代价

原论文在小冰箱数据集上拿到 $1.00$ 的 Precision/Recall，是因为单一机电负载的异常功耗跨度大且工况相对规整[1]。将其推广到复杂嵌入式安全与多工况工业节点时，有四道必须提前设防的物理边界：

1. **多模态合法功率档混叠（单峰高斯假设失效）**：如果被测设备存在多个合法工作态（例如物联网节点每分钟在“深度休眠 $20\,\mu\text{A}$”、“传感器采样 $4\text{ mA}$”、“LoRa 发射 $110\text{ mA}$”三档间切换，或变频家电多档调速），强行用**单一组** $(\mu, \sigma)$ 拟合双峰/三峰分布，会导致算出的标准差 $\sigma$ 极大（例如 $\sigma = 45\text{ mA}$）。此时若恶意固件在休眠态偷偷维持 $15\text{ mA}$ CPU 后台运算，虽然比正常休眠高了 $750$ 倍，但算出的 $z_t$ 依然小于 $1.0$，彻底漏报！工程上必须先按功率幅值做端侧 1D K-Means 分簇或状态切分，**为每个工作态分别维护独立的 $(\mu_k, \sigma_k)$**。
2. **指令级篡改检测的带宽墙与 RTOS 中断抖动**：用百 Hz 至几 kHz 的 ADC 采样 RMS 抓机电故障与长耗时死循环绰绰有余；但若目标是抓被测 MCU 内“仅篡改几十条汇编指令”的精细固件木马[3][4]：
   - 板上电源去耦电容（$100\text{ nF} + 10\,\mu\text{F}$）本质是一个硬件低通滤波器，会把纳秒级高频指令电流尖峰直接抹平（侧信道监测必须在靠近芯片 $V_{DD}$ 引脚、去耦电容内侧串入分流电阻）；
   - 跑了 FreeRTOS / Zephyr 的多任务固件存在异步定时器中断与消息队列调度抖动，同一段代码每次执行的时间偏移会使细粒度电流波形失步，大幅抬高基线方差。
3. **自治冷启动污染（Poisoned Calibration）**：全自治自学习隐含了一条强假设——**上电后的前 $N_{\text{cal}}$ 个窗口设备必然处于健康无攻击状态**。若设备上电时就已经带病运行（如轴承已磨损或出厂即被植入持久化恶意固件），异常功耗会被直接固化进正常基线 $\mu$ 中导致永久失明。高安全场景需在出厂洁净环境下完成首次基线烧录并锁死 Flash 基线区。
4. **霍尔器件零点温漂**：ACS712 等开环霍尔电流传感器的零电流输出电压 $V_{\text{offset}}$ 随环境温度变化存在数毫伏级热漂移（折算等效零点漂移可达数十毫安），在小电流负载下若不做交流高通去均值或温度补偿，昼夜温差会直接推高假阳性告警。

## 参考文献

[1] A. Albaiz and F. Amsaad, "Fully Autonomous Z-Score-Based TinyML Anomaly Detection on Resource-Constrained MCUs Using Power Side-Channel Data," *arXiv preprint arXiv:2604.08581v1* (also in *Proc. IEEE SATC*, DOI: `10.1109/SATC69565.2026.11542250`), 2026.
[2] B. P. Welford, "Note on a Method for Calculating Corrected Sums of Squares and Products," *Technometrics*, vol. 4, no. 3, pp. 419–420, 1962.
[3] S. S. Clark et al., "WattsUpDoc: Power Side Channels to Nonintrusively Discover Untargeted Malware on Embedded Medical Devices," in *Proc. USENIX Workshop on Health Information Technologies (HealthTech)*, 2013.
[4] Y. Liu, L. Wei, Z. Zhou, K. Zhang, W. Xu, and Q. Xu, "On Code Execution Tracking via Power Side-Channel," in *Proc. ACM CCS*, 2016, pp. 1019–1031.
