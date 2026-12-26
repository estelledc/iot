---
schema_version: '1.0'
id: relay-cooperative-communication
title: 中继协作通信：IoT 网络的"接力赛跑"
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - diversity-techniques-iot-reliability
tags:
  - 中继
  - AF
  - DF
  - 协作分集
  - 全双工中继
  - 缓冲辅助中继
  - UAV中继
---
# 中继协作通信：IoT 网络的"接力赛跑"

## 1. 工程痛点：单天线受限终端装不下 MIMO，如何对抗 $30\ \text{dB}$ 多径深衰落与地库遮挡？

在地下管网水表、大型钢结构车间传感器与偏远农田土壤监测节点中，无线链路同时面临**大尺度遮挡路损**与**小尺度瑞利（Rayleigh）多径深衰落**的双重打击：

1. **大尺度路径损耗指数高（$\alpha = 3.5 \sim 4.5$）**：传感器受限于纽扣或锂亚电池内阻，最大发射功率通常仅 $0\ \text{dBm} \sim 14\ \text{dBm}$，单跳直达基站时常差 $15\ \text{dB} \sim 25\ \text{dB}$ 链路预算。
2. **单天线终端无法做物理多天线空间分集**：在瑞利平坦衰落信道下，单根天线直传链路的瞬时信噪比 $\gamma$ 服从指数分布，在目标速率 $R$ 下的**中断概率（Outage Probability）仅随平均信噪比一阶缓慢下降（$P_{\text{out}} \propto \overline{\gamma}^{-1}$）**——要把丢包中断率从 $10^{-1}$ 压到 $10^{-3}$，单跳直传必须硬堆 **$+20\ \text{dB}$（$100$ 倍！）发射功率**！而指甲盖大小的 Sub-GHz（波长 $34\ \text{cm} \sim 69\ \text{cm}$）传感器根本塞不下间距 $\ge \lambda/2$ 的多根独立天线。

**中继与协作通信（Relay & Cooperative Communication，Laneman, Tse & Wornell, IEEE TIT 2004）**利用无线信道的广播本质，让邻近空闲节点充当虚拟天线阵列的一部分：既把一段长距离高衰减链路拆成两段短距高信噪比链路（**路径损耗几何增益**），又让目的端合并直达信号与中继转发信号，使中断概率斜率陡增为 $\overline{\gamma}^{-2}$ 乃至 $\overline{\gamma}^{-(K+1)}$（**虚拟空间分集增益**）。

---

## 2. 核心协议模型：AF、DF、机会中继选择与全双工自干扰

### 2.1 半双工双时隙信号模型与端到端信噪比精确推导

标准半双工单中继系统包含源节点 $S$、中继节点 $R$ 和目的节点 $D$，一帧传输平分为两个正交时隙（因为占用了双倍时长，要达到与单时隙直传相同的端到端频谱效率 $R\ [\text{bps/Hz}]$，两时隙协议每时隙承载的瞬时星座互信息必须翻倍至 $2R$，对应信噪比门限从 $\gamma_{\text{th, dir}} = 2^R - 1$ 抬高至 $\gamma_{\text{th, coop}} = 2^{2R} - 1$）：

```text
时隙 1 (广播阶段):  源节点 S 发射符号 x (功率 P_s)
                      ├──► 直达目的端 D:  y_{sd} = h_{sd} * x + n_{sd}   (缓存待合并！)
                      └──► 到达中继端 R:  y_{sr} = h_{sr} * x + n_{sr}

时隙 2 (协作阶段):  源节点 S 静默，中继 R 处理后向目的端 D 发射 (功率 P_r)
                      └──► 到达目的端 D:  y_{rd} = h_{rd} * x_r + n_{rd}
                    目的端 D 对 (y_{sd}, y_{rd}) 执行最大比合并 (MRC) 解调！
```

设各跳瞬时接收信噪比分别为 $\gamma_{sd} = \frac{P_s\lvert h_{sd}\rvert^2}{N_0}$、$\gamma_{sr} = \frac{P_s\lvert h_{sr}\rvert^2}{N_0}$、$\gamma_{rd} = \frac{P_r\lvert h_{rd}\rvert^2}{N_0}$，两类基础转发机制的数学本质如下：

1. **放大转发（Amplify-and-Forward, AF）**：
    中继不做基带译码，直接将接收波形乘以功率归一化模拟/数字增益因子 $G = \sqrt{\frac{P_r}{P_s\lvert h_{sr}\rvert^2 + N_0}}$ 发射出去。此时中继端的热噪声 $n_{sr}$ 也被一并放大传向 $D$：

    $$y_{rd} = h_{rd} G h_{sr} x + \underbrace{h_{rd} G n_{sr} + n_{rd}}_{\text{复合等效高斯噪声}}$$

    单独这一条 $S \to R \to D$ 级联支路的精确接收信噪比为分子信号功率除以分母总噪声功率：

    $$\gamma_{srd}^{\text{AF}} = \frac{\lvert h_{rd}\rvert^2 G^2 P_s \lvert h_{sr}\rvert^2}{\lvert h_{rd}\rvert^2 G^2 N_0 + N_0} = \frac{\gamma_{sr}\,\gamma_{rd}}{\gamma_{sr} + \gamma_{rd} + 1}$$

    目的端将第 1 时隙缓存的直达支路 $y_{sd}$ 与第 2 时隙的 $y_{rd}$ 做最大比合并（MRC）后，总信噪比为 $\gamma_{\text{tot}}^{\text{AF}} = \gamma_{sd} + \frac{\gamma_{sr}\gamma_{rd}}{\gamma_{sr} + \gamma_{rd} + 1}$。高信噪比下 $\gamma_{srd}^{\text{AF}} \approx \bigl(\gamma_{sr}^{-1} + \gamma_{rd}^{-1}\bigr)^{-1} \le \min(\gamma_{sr}, \gamma_{rd})$（受调和均值与弱跳瓶颈支配）。

2. **选择性解码转发（Selective Decode-and-Forward, DF）**：
    中继先对 $y_{sr}$ 解调并校验 CRC：
    - 若第 1 跳未达译码门限（$\gamma_{sr} < 2^{2R} - 1$），**严禁强行把错码重编码发出去**（否则会在目的端造成灾难性错误传播，把分集阶数打回 $1$ 阶！），中继保持静默或由源节点在时隙 2 重发，此时目的端仅靠直达/重传合并；
    - 若第 1 跳成功译出无误码比特（$\gamma_{sr} \ge 2^{2R} - 1$），中继重新编码调制干净波形发出，彻底洗掉第 1 跳噪声 $n_{sr}$！目的端 MRC 合并后的总信噪比为 $\gamma_{\text{tot}}^{\text{DF}} = \gamma_{sd} + \gamma_{rd}$。
    因此，选择性 DF 的精确中断事件是“第一跳中继没解出来且直达也失败”并上“第一跳解出来了但直达加第二跳合并仍不够”：

    $$P_{\text{out}}^{\text{DF}}(R) = \Pr(\gamma_{sr} < \gamma_{\text{th}})\Pr(\gamma_{sd} < \gamma_{\text{th}}) + \Pr(\gamma_{sr} \ge \gamma_{\text{th}})\Pr(\gamma_{sd} + \gamma_{rd} < \gamma_{\text{th}})$$

    在独立瑞利衰落高信噪比渐近区（$\overline{\gamma} \to \infty$），AF 与选择性 DF 的中断概率均表现为**二阶空间分集（Diversity Order $d = 2$）**：

    $$P_{\text{out}}^{\text{AF/DF}} \approx \frac{1}{2}\left(\frac{1}{\overline{\gamma}_{sd}} \cdot \frac{\overline{\gamma}_{sr} + \overline{\gamma}_{rd}}{\overline{\gamma}_{sr}\,\overline{\gamma}_{rd}}\right) \left(2^{2R} - 1\right)^2 \propto \frac{1}{\overline{\gamma}^2}$$

### 2.2 机会中继选择（Opportunistic Relay Selection）与全双工自干扰

当周围有 $K$ 个候选中继时，若让 $K$ 个中继分占 $K$ 个正交时隙依次转发，频谱效率会暴跌为 $\frac{1}{K+1}$；若让它们同一时隙同频并发，在低成本晶振无相位对齐下无法构造分布式空时码（DSTC）。Bletsas 等人（IEEE JSAC 2006）证明：**仅挑选瓶颈跳最强的一颗最佳中继 $k^*$ 单独在时隙 2 转发**，即可在只占 $2$ 个时隙的前提下拿满 **$K + 1$ 阶完整分集增益**：

$$k^* = \arg\max_{k \in \{1,\dots,K\}} \min\bigl(\gamma_{s,k},\ \gamma_{k,d}\bigr)$$

分布式实现无需全局 CSI 汇总：目的端发一帧极短 RTS/ACK 导频，已成功解出源帧的候选中继根据互易信道测得 $\gamma_{k,d}$，启动**反比退避定时器 $\tau_k = \frac{\Lambda}{\gamma_{k,d}}$**——信道最好的 $k^*$ 最先倒计时归零并抢发信号，其余候选旁听到载波后立即取消定时器继续休眠。

若进一步升级为**同频全双工中继（Full-Duplex Relay）**以挽回半双工折半的速率损失，中继在同一频点边发 $P_r = +14\ \text{dBm}$ 边收 $-96\ \text{dBm}$ 的微弱源信号，自身发射天线耦合进接收天线的**自干扰（Self-Interference, SI）高达 $110\ \text{dB}$**！必须三级串联抵消：**天线空间/极化/环形器隔离（$25\text{–}35\ \text{dB}$） + 射频模拟抽头延迟线相消（$35\text{–}45\ \text{dB}$，防 LNA/ADC 饱和） + 基带非线性数字抵消（消除功放奇次谐波失真，$30\text{–}40\ \text{dB}$）**，硬件复杂度与功耗远超普通电池传感器预算，仅适用于常供电工业汇聚网关或车载/无人机（UAV）中继。

---

## 3. 不跳步手算算例：定量验证“中点放置一颗中继为何能把中断率砍掉两个数量级”

许多初学者看到两时隙门限从 $2^R - 1$ 涨到 $2^{2R} - 1$ 会产生疑问：“速率折半门限翻了三倍，中继会不会反而不如直传？”下面用真实路损与瑞利衰落公式完整算清这笔账。

* **场景与参数设定**：
    - 源节点 $S$ 距汇聚网关 $D$ 直线距离 $L = 200\ \text{m}$，中间 $100\ \text{m}$ 处（$d_{sr} = d_{rd} = L/2 = 100\ \text{m}$）有一颗同规格传感器充当半双工选择性 DF 中继 $R$。
    - 地面近地传播路径损耗指数 $\alpha = 4$；为保证绝对公平对比，**两种方案每帧消耗的总发射能量严格相等**：直传方案源发射满功率 $P_{\text{tot}}$（在 $200\ \text{m}$ 处平均接收信噪比为 $\overline{\gamma}_{sd, \text{dir}} = 10\ \text{dB}$，即线性值 $10.0$）；协作方案将功率平分给源与中继：$P_s = P_r = \frac{1}{2}P_{\text{tot}}$（各降 $3.01\ \text{dB}$）。
    - 目标端到端频谱效率 $R = 1.0\ \text{bps/Hz}$，各跳经历独立瑞利平坦衰落（指数分布 $\Pr(\gamma < x) = 1 - e^{-x / \overline{\gamma}}$）。

1. **方案一：无中继单跳直传（总功率 $P_{\text{tot}}$）**：
    - 信噪比门限：$\gamma_{\text{th, dir}} = 2^{1.0} - 1 = 1.0$（$0\ \text{dB}$）。
    - 瑞利衰落精确中断概率：

        $$P_{\text{out, dir}} = 1 - \exp\!\left(-\frac{\gamma_{\text{th, dir}}}{\overline{\gamma}_{sd, \text{dir}}}\right) = 1 - e^{-1.0 / 10.0} = 1 - 0.90484 = \mathbf{9.52 \times 10^{-2}} \quad (9.52\%\ \text{丢包率！})$$

2. **方案二：等总能量下的中点半双工选择性 DF 协作（$P_s = P_r = 0.5 P_{\text{tot}}$）**：
    - **先算各跳平均接收信噪比**：
    - 直达支路 $\overline{\gamma}_{sd}$：发射功率减半，故 $\overline{\gamma}_{sd} = 0.5 \times 10.0 = \mathbf{5.0}$（$6.99\ \text{dB}$）。
    - 半程中继支路 $\overline{\gamma}_{sr}$ 与 $\overline{\gamma}_{rd}$：距离缩短为 $1/2$，在 $\alpha = 4$ 路损下路径增益暴涨 $(1/2)^{-4} = \mathbf{16\ \text{倍}}$（$+12.04\ \text{dB}$）！扣去发射功率减半（$\times 0.5$），净增 $8$ 倍：

        $$\overline{\gamma}_{sr} = \overline{\gamma}_{rd} = 0.5 \times 16 \times 10.0 = \mathbf{80.0} \quad (19.03\ \text{dB})$$

    - **再算两时隙抬高后的译码门限**：

        $$\gamma_{\text{th, coop}} = 2^{2 \times 1.0} - 1 = \mathbf{3.0} \quad (4.77\ \text{dB})$$

    - **精确计算两部分中断概率之和**（利用独立不同均值指数变量之和的闭式累积分布 $\Pr(X + Y < z) = 1 - \frac{\overline{\gamma}_X e^{-z/\overline{\gamma}_X} - \overline{\gamma}_Y e^{-z/\overline{\gamma}_Y}}{\overline{\gamma}_X - \overline{\gamma}_Y}$）：
    - 第一项（$S \to R$ 译码失败且 $S \to D$ 直达也失败）：
        - $\Pr(\gamma_{sr} < 3.0) = 1 - e^{-3.0 / 80.0} = 1 - 0.96319 = 0.03681$；
        - $\Pr(\gamma_{sd} < 3.0) = 1 - e^{-3.0 / 5.0} = 1 - 0.54881 = 0.45119$；
        - 乘积项 $P_1 = 0.03681 \times 0.45119 = \mathbf{0.01661}$。
        *(注：若在发现 $R$ 静默时允许 $S$ 在时隙 2 重发一份与时隙 1 合并，此项还可进一步减半！)*
    - 第二项（$S \to R$ 译码成功，但目的端 MRC 合并 $\gamma_{sd} + \gamma_{rd} < 3.0$，其中 $\overline{\gamma}_{sd}=5.0,\ \overline{\gamma}_{rd}=80.0$）：
        - $\Pr(\gamma_{sr} \ge 3.0) = 0.96319$；
        - $\Pr(\gamma_{sd} + \gamma_{rd} < 3.0) = 1 - \frac{80 e^{-3/80} - 5 e^{-3/5}}{80 - 5} = 1 - \frac{80 \times 0.963194 - 5 \times 0.548812}{75} = 1 - \frac{77.0555 - 2.7441}{75} = 1 - 0.99082 = 0.00918$；
        - 乘积项 $P_2 = 0.96319 \times 0.00918 = \mathbf{0.00884}$。
    - **合计精确中断概率**：

        $$P_{\text{out, DF}} = P_1 + P_2 = 0.01661 + 0.00884 = \mathbf{2.55 \times 10^{-2}} \quad (\text{丢包率直降 } 73.2\%！)$$

    - 若总发射预算再统一提高 $10\ \text{dB}$（直传 $\overline{\gamma}_{sd,\text{dir}} = 100$，协作 $\overline{\gamma}_{sd}=50,\ \overline{\gamma}_{sr}=\overline{\gamma}_{rd}=800$）：
    - 单跳直传一阶缓慢下降至 $P_{\text{out, dir}} = 1 - e^{-1/100} = \mathbf{9.95 \times 10^{-3}}$（约 $1\%$）；
    - 中继协作二阶平方骤降至 $P_{\text{out, DF}} \approx \frac{3}{800}\times\frac{3}{50} + \frac{3^2}{2 \times 50 \times 800} = 2.25 \times 10^{-4} + 1.13 \times 10^{-4} = \mathbf{3.38 \times 10^{-4}}$（**比直传低 $29.4$ 倍，接近两个数量级！**）。

---

## 4. 各类中继架构与 IoT 场景适配矩阵

| 中继体制 | 信号处理与存储需求 | 分集阶数与频谱效率 | 优势定位 | 关键短板 |
| --- | --- | --- | --- | --- |
| **放大转发 (AF / Repeater)** | 纯射频/中频模拟放大，无基带译码 | $2$ 阶分集，半双工速率 $\times 1/2$ | 协议完全透明（不挑调制格式），微秒级极低延迟 | 第一跳热噪声与邻道干扰被同步放大；多跳级联噪底失控 |
| **选择性解码转发 (Selective DF)** | 完整物理层解调 + CRC 校验 + 重编码 | $2$ 阶分集，消除跨跳噪声累积 | BLE Mesh / Thread / Zigbee / G3-PLC 工业标准事实路线 | 毫秒级收发包处理时延；协议紧耦合 |
| **缓冲辅助中继 (Buffer-Aided Relay)** | 配备数据包队列，动态选时隙收或发 | 突破固定单帧瓶颈，逼近联合最优吞吐 | 当 $S\text{–}R$ 好时连收多包暂存，待 $R\text{–}D$ 转好时连发 | 引入显著排队时延抖动与 RAM 缓冲区溢出丢包风险 |
| **无人机机动中继 (UAV Relay)** | 缓冲转发或悬停实时 DF | 把地面 NLOS（$\alpha \approx 4$）拉成高空 LOS（$\alpha \approx 2$） | 灾区断网应急采集、无公网大型林场巡检抄收 | 旋翼续航仅 $25\text{–}45$ 分钟，高空视距同时放大对邻网的同频干扰 |

---

## 5. 真实失效边界与工程踩坑点

1. **高信噪比短距链路强开半双工中继导致吞吐率腰斩**：
    当源到目的本身就有视距强信号（如 $\overline{\gamma}_{sd} = 25\ \text{dB}$，能直接跑 64-QAM 高码率、丢包率已低于 $10^{-5}$）时，如果路由协议死板地套用双时隙中继，不仅毫无可靠性收益，反而白白把空口频谱效率硬砍一半（Multiplexing Loss），并多耗一份中继节点电量。工程实现必须采用**增量中继（Incremental Relaying / HARQ-assisted Relaying）**：源发完第 1 时隙后，只要目的端直接解出并广播了 ACK，中继立即放弃时隙 2 转发！只有目的端发 NACK 时，旁听成功的最佳中继才介入重传。
2. **中继位置偏置造成的非对称木桶效应**：
    DF 对靠近源节点更有利（保证 $\gamma_{sr}$ 轻松过译码门限，再在目的端与直达波做 MRC），一旦中继离源节点太远（$d_{sr} \to L$），第一跳频繁 CRC 失败静默，系统直接退化回无分集直传；反之 AF 在任一跳极弱时都会被调和均值拖垮。部署固定中继器时必须实测两跳 RSSI/SNR 平衡点，切忌把中继贴在网关机柜旁边装样子（很多现场把信号放大器装在本来就没信号的地下室终端旁，第一跳收进来的全是噪底，放大发出去的全是垃圾噪声！）。
3. **无 CRC 校验的盲解码转发（Fixed/Unselective DF）比不加中继更糟**：
    若中继不做严格 CRC 检错就把软硬判决错比特重编码高功率发给网关，网关做 MRC 时给强信号的中继支路分配极高权重，反而把直达支路原本对的微弱信号给“带偏覆盖”了，理论分集阶数从 $2$ 阶直接坍塌回 $1$ 阶。

---

## 参考文献

1. J. Nicholas Laneman, David N. C. Tse, and Gregory W. Wornell, "Cooperative Diversity in Wireless Networks: Efficient Protocols and Outage Behavior," *IEEE Transactions on Information Theory*, vol. 50, no. 12, pp. 3062–3080, Dec. 2004.
2. Aggelos Bletsas, Ashish Khisti, David P. Reed, and Andrew Lippman, "A Simple Cooperative Diversity Method Based on Network Path Selection," *IEEE Journal on Selected Areas in Communications*, vol. 24, no. 3, pp. 659–672, Mar. 2006.
3. Andrew Sendonaris, Elza Erkip, and Behnaam Aazhang, "User Cooperation Diversity — Part I: System Description," *IEEE Transactions on Communications*, vol. 51, no. 11, pp. 1927–1938, Nov. 2003.
4. Ashutosh Sabharwal, Philip Schniter, Dongning Guo, Daniel W. Bliss, Sampath Rangarajan, and Risto Wichman, "In-Band Full-Duplex Wireless: Challenges and Opportunities," *IEEE Journal on Selected Areas in Communications*, vol. 32, no. 9, pp. 1637–1652, Sept. 2014.
5. Nikola Zlatanov, Aissa Ikhlef, Theodoros A. Tsiftsis, and Robert Schober, "Buffer-Aided Relaying with Adaptive Link Selection," *IEEE Transactions on Information Theory*, vol. 60, no. 9, pp. 5216–5232, Sept. 2014.
