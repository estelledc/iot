---
schema_version: '1.0'
id: ris-intelligent-surface
title: RIS 智能超表面
layer: 8
content_type: technical_analysis
difficulty: advanced
reading_time: 30
prerequisites:
  - mimo-beamforming-iot-base-station
  - mimo-iot-applications
  - 6g-isac-iot
tags:
- RIS
- 可重构智能超表面
- 被动波束赋形
- 6G
- 毫米波
- 信道估计
- 物理层安全
- IoT覆盖
---
# RIS 智能超表面

在经典香农无线通信体系里，收发机只能优化发射波形与接收均衡，而把电磁波穿过的物理空间当成不可控的随机衰落黑盒。当 5G-Advanced 与 6G 向新中频（$7\sim 24\text{ GHz}$）、毫米波（$28/60\text{ GHz}$）演进时，绕射能力急剧恶化：一堵承重墙、一台工厂金属冲压机甚至路过的人体，都会直接切断视距（LoS）链路造出数十 dB 的覆盖盲区。若在每个厂房拐角和地下管廊都补装带全套混频器、ADC/DAC 和大功率功放的有源小基站或有源中继，硬件造价、拉电布线与散热功耗在低毛利的工业/市政 IoT 场景根本算不过账。

**可重构智能超表面（Reconfigurable Intelligent Surface, RIS）** 在一块廉价扁平印刷电路板（PCB）上排布数百至数千个亚波长无源电磁谐振单元，通过微功耗 PIN 二极管或变容管实时改写每个单元的反射相位，把原本向四面八方乱散射的电磁波相干汇聚偏折到遮挡物背后的 IoT 终端上。但阅读 RIS 文献最容易掉进一个误区——只看到“接收功率随单元数呈 $N^2$ 增长”的宣传，却忽略了**双跳乘性路径损耗 $(d_1 d_2)^{-2}$ 往往高达上百 dB**。只有把这两个公式合在一张表里手算，才能看清 RIS 在哪里真能救命、在哪里连一块普通铁皮都不如。

---

## 1. 电磁调控物理与级联基带信道模型

### 1.1 广义斯涅尔定律与单元硬件栈

每个 RIS 单元尺寸通常为载波波长的 $\lambda/5 \sim \lambda/2$，由“接地金属背板 + 介质基板 + 顶层金属贴片 + 可调电子元件（PIN 二极管/变容管）+ FPGA/MCU 偏置控制线”构成。当平面电磁波以入射角 $\theta_i$ 打在面板上时，若控制器沿面板 $x$ 方向为相邻间距 $d_x$ 的单元施加线性相位梯度 $\frac{d\phi}{dx}$，反射波不再遵循普通镜面的“反射角等于入射角”，而是按**广义斯涅尔反射定律**偏折向任意指定目标角 $\theta_r$：

$$\sin\theta_r - \sin\theta_i = \frac{\lambda}{2\pi}\,\frac{d\phi}{dx}$$

```text
入射电磁波 (角度 θ_i)           RIS 超表面面板 (N 个亚波长单元)          异常偏折反射波束 (指向盲区终端 θ_r)
         \                    ┌────┬────┬────┬─────┬────┐                  ↗
          \                   │ φ1 │ φ2 │ φ3 │ ... │ φN │                ↗
           ↘                  ├────┴────┴────┴─────┴────┤              ↗
                              │ PIN 二极管 / 变容管偏置层 │            ↗
                              ├─────────────────────────┤
                              │ FPGA/MCU 码本控制器 (DC) │ ◄── 控制面信令 (仅切换偏置电压，无 RF 变频放大链路)
                              └─────────────────────────┘
```

### 1.2 级联复基带方程与最优相干相位对齐

设单天线基站（或网关）通过 $N$ 单元无源 RIS 服务一个被障碍物遮挡的单天线 IoT 传感器。记基站到 RIS 的复信道向量为 $\mathbf{g} = [g_1, \dots, g_N]^\top \in \mathbb{C}^{N \times 1}$，RIS 到传感器的复信道向量为 $\mathbf{h}_r^H = [h_{r,1}^*, \dots, h_{r,N}^*] \in \mathbb{C}^{1 \times N}$，被严重遮挡的残留直达信道为 $h_d \in \mathbb{C}$。

RIS 面板的对角反射矩阵记为 $\mathbf{\Theta} = \text{diag}\!\left(\beta_1 e^{j\theta_1}, \dots, \beta_N e^{j\theta_N}\right)$，其中无源损耗幅度 $\beta_n \in (0, 1]$，可调相移 $\theta_n \in [0, 2\pi)$。传感器接收到的复基带信号为：

$$y = \left( \mathbf{h}_r^H \mathbf{\Theta} \mathbf{g} + h_d \right) x + w = \left( \sum_{n=1}^{N} \beta_n |h_{r,n}|\,|g_n|\, e^{j\left(\theta_n + \arg(g_n) - \arg(h_{r,n})\right)} + |h_d| e^{j\arg(h_d)} \right) x + w$$

式中 $x$ 为发射功率 $P_t = \mathbb{E}[|x|^2]$ 的调制符号，$w \sim \mathcal{CN}(0, \sigma_w^2)$ 为接收机热噪声。要想让接收信噪比 $\text{SNR}$ 最大，$N$ 条反射子径必须与直达径**同相相干叠加**，由此直接写出第 $n$ 个单元的闭式最优相移：

$$\theta_n^* = \arg(h_d) - \arg(g_n) + \arg(h_{r,n}) \pmod{2\pi}$$

当直达径完全中断（$h_d = 0$）且各子径幅度近似为 $\bar{g}\,\bar{h}_r$、反射效率为 $\beta$ 时，相干对齐后的接收信号幅度放大 $N$ 倍，**接收有用信号功率放大 $N^2$ 倍**（因为 RIS 不产生附加发射热噪声，噪声功率仍为单一 $\sigma_w^2$）：

$$P_r \propto P_t \cdot N^2 \beta^2 \bar{g}^2 \bar{h}_r^2$$

这正是文献常提“渐近 $N^2$ 无源波束赋形增益”（其中一重 $N$ 来自面板较大物理孔径截获了更多入射电磁能量，另一重 $N$ 来自反射波束向目标方向的相干聚焦）的数学来源。

---

## 2. 必须算清的物理真相：远场乘性路损与“部署位置U型法则”

### 2.1 远场自由空间路径损耗实测模型（Tang et al., 2021）

为什么很多室外试点挂一块几百单元的 RIS 却发现信号微弱？因为自由空间中从基站到 RIS（距离 $d_1$）再到终端（距离 $d_2$）的两段电磁波是独立球面扩散的，远场接收功率遵循类似双基地雷达的**距离乘积四次方衰减定律**：

$$P_r = P_t \cdot \frac{G_t G_r G_e^2 \lambda^4 \beta^2 N^2}{(4\pi)^4\, d_1^2\, d_2^2}\, F(\theta_i, \theta_r)$$

式中 $G_t, G_r, G_e$ 分别为发射天线、接收天线与单个 RIS 单元的方向性增益，$F(\theta_i, \theta_r)$ 为入射/反射角归一化辐射方向图因子。注意分母里的 **$d_1^2 \cdot d_2^2$**（而非有源再生中继或自由空间直连的 $(d_1 + d_2)^2$）！

### 2.2 最小手算算例：RIS 挂在“正中间”对比挂在“终端旁边”差多少 dB？

设厂房内 $28\text{ GHz}$ 毫米波网关（$\lambda \approx 0.0107\text{ m}$）与一台被隔墙挡死视距的工业 AGV 相距总水平距离 $D = 60\text{ m}$。网关发射功率 $P_t = 20\text{ dBm}$，收发天线增益 $G_t = G_r = 10\text{ dBi}$，单单元增益 $G_e = 3\text{ dBi}$（线值 $2$），面板反射损耗 $\beta^2 = -1\text{ dB}$（线值 $0.794$），方向因子取 $1$。我们部署一块 $32 \times 32$ 共 **$N = 1024$ 单元**的 RIS（孔径约 $17\text{ cm} \times 17\text{ cm}$，瑞利近场界 $2D_{\text{ap}}^2/\lambda \approx 5.5\text{ m}$，以下两位置均满足远场条件）：

- **错误选址 A：把 RIS 挂在网关与 AGV 正中间（$d_1 = 30\text{ m},\; d_2 = 30\text{ m}$）**：
  分母距离积 $d_1^2 d_2^2 = 30^2 \times 30^2 = \mathbf{810,000\text{ m}^4}$。
  代入公式逐项换成 dB 相加：
  - 单单元双跳基础路损：$20\log_{10}\!\left(\frac{\lambda^2}{(4\pi)^2 \cdot 30 \cdot 30}\right) = 20\log_{10}\!\left(\frac{1.145\times 10^{-4}}{157.9 \times 900}\right) \approx \mathbf{-181.9\text{ dB}}$；
  - 加上 $N=1024$ 阵列相干增益：$20\log_{10}(1024) = \mathbf{+60.2\text{ dB}}$；
  - 加上天线与单元增益扣除反射损耗：$G_t + G_r + 2G_e + \beta^2_{\text{dB}} = 10 + 10 + 6 - 1 = \mathbf{+25.0\text{ dB}}$；
  - 最终接收功率：$P_{r,\text{mid}} = 20 - 181.9 + 60.2 + 25.0 = \mathbf{-76.7\text{ dBm}}$。

- **正确选址 B：把同一块 RIS 挪到靠近 AGV 盲区头顶天花板（$d_1 = 54\text{ m},\; d_2 = 6\text{ m}$）**：
  总路程仍是 $54 + 6 = 60\text{ m}$，但分母距离积骤降为 $d_1^2 d_2^2 = 54^2 \times 6^2 = \mathbf{104,976\text{ m}^4}$（缩小了 **$7.72$ 倍**）！
  接收功率直接跃升 $10\log_{10}(810000 / 104976) = \mathbf{+8.87\text{ dB}}$，达到 **$P_{r,\text{edge}} = -67.8\text{ dBm}$**！

**硬核部署推论**：无源 RIS 的接收功率关于位置呈现典型的**两头高、中间塌陷的“U 型浴盆曲线”**（因为固定 $d_1 + d_2 = D$ 时，$d_1 = d_2 = D/2$ 恰好令分母乘积 $d_1^2 d_2^2$ 取到最大值！）。因此**无源 RIS 绝不能像传统有源中继那样架在链路正中间**，必须紧贴基站侧（当超大口径虚拟发射阵列）或紧贴受遮挡的传感器集群侧（当局部电磁聚光镜）安装！

### 2.3 1-Bit PIN 二极管离散相位量化扣分

商用低成本 RIS 面板不可能给上千个单元都配高精度连续 DAC 调压，最成熟的是每个单元焊 1 颗 PIN 二极管，只提供 $\{0, \pi\}$ **1-bit 二值相位量化**（把理想连续相位 $\theta_n^*$ 映射到最近邻的 $0$ 或 $\pi$，残余相位误差均匀分布在 $[-\pi/2, \pi/2]$）。此时每个单元沿主波束方向的平均投影幅度变为：

$$\mathbb{E}\big[\cos(\Delta\theta)\big] = \frac{1}{\pi}\int_{-\pi/2}^{\pi/2} \cos\phi\,d\phi = \frac{2}{\pi} \approx 0.6366 \implies \text{功率量化损失} = 20\log_{10}\!\left(\frac{2}{\pi}\right) \approx \mathbf{-3.92\text{ dB}}$$

升级到 **2-bit 量化**（4 种相位状态 $\{0, \frac{\pi}{2}, \pi, \frac{3\pi}{2}\}$，通常需每单元 2 颗 PIN 管及双路控制线）可将量化损失缩减至 $20\log_{10}\!\left(\frac{2\sqrt{2}}{\pi}\right) \approx \mathbf{-0.91\text{ dB}}$。工程链路预算中必须先扣掉这 $1\sim 4\text{ dB}$ 量化税与镜面量化栅瓣干扰。

---

## 3. 核心落地瓶颈与工程破局手段

### 3.1 无源级联信道估计（CSI）的导频爆炸

因为无源 RIS 没有混频器和 ADC，它自己“听”不到入射导频，接收机只能观测到耦合在一起的级联乘积信道 $\text{diag}(\mathbf{h}_r^H)\mathbf{g} \in \mathbb{C}^{N}$。如果采用最朴素的逐单元开关/正交哈达玛矩阵测信道，单天线终端至少要连续发 **$N + 1$ 个导频时隙**！
对于 $N = 1024$ 单元面板，假设单个 OFDM 导频符号 $10\,\mu\text{s}$，仅测一次完整信道就要花掉 **$10.25\text{ ms}$**——对于只发几十字节就休眠的 IoT 小包或高速移动的厂区 AGV，导频开销比数据包本身大几十倍。实用破局路径只有三条：
1. **子块分组（Element Grouping）**：相邻 $4 \times 4 = 16$ 个强空间相关单元共用一路控制线，导频数立减 $16$ 倍；
2. **双时间尺度与几何位置码本（Codebook Beam Sweeping）**：基站与固定墙面 RIS 之间的信道 $\mathbf{g}$ 几乎恒定不变，现场只需在预置的 $16 \sim 64$ 个宽/窄分层空间波束码字间做树形波束扫描，按终端上报的 RSRP 直接锁定最优码字，彻底绕开逐单元复系数估计；
3. **半无源混合超表面（Hybrid Semi-Passive RIS）**：在面板中稀疏嵌入 $4\sim 8$ 颗带低功耗射频检波/接收链路的传感单元，配合压缩感知直接恢复稀疏毫米波视距径角度。

### 3.2 四大工程红线与失效边界

1. **“近无源”绝不等于“零供电免布线”**：
   虽然反射电磁波本身不耗射频功放电力，但每颗导通态 PIN 二极管偏置电流通常需 $1\sim 5\text{ mA}$（压降约 $0.8\sim 1\text{ V}$）；一块 $1024$ 单元面板若半数二极管处于导通态，加上 FPGA 驱动板与无线控制回传模组，**整板稳态直流功耗仍在 $2 \sim 10\text{ W}$ 量级**，室内外安装依然要解决市电适配器或大面积光伏+储能电池供电（微安级静态保持电压的变容管或双稳态液晶/MEMS 可大幅降功耗，但开关响应慢或射频插损显著偏大）。
2. **宽带“波束斜视（Beam Squint）”失焦**：
   无源贴片谐振器的相移随频率强色散：针对中心载频 $28.0\text{ GHz}$ 调准的相位，在 $400\text{ MHz}$ 宽带信号边缘频点会产生相位偏斜，大孔径下导致边缘子载波波束指向偏离目标。
3. **带外与邻网盲反射污染**：
   无源谐振贴片不具备数字基带滤波器，如果同一空间内三大运营商共用相邻频段，A 运营商控制 RIS 改变反射相位服务自家终端时，会附带对 B 运营商的同频段/邻频段电磁波产生不可预测的快衰落抖动。
4. **控制面缺失统一标准与恶意反射攻击面**：
   3GPP 目前尚未冻结统一的 `gNB ↔ RIS` 标准化南向空口控制信令；且一旦 RIS 无线控制通道缺乏强双向认证与配置报文签名，攻击者篡改相位码本即可在合法传感器处制造人为相消零陷（物理层拒绝服务）或把车间机密无线流定向反射至围墙外窃听接收机。

## 参考文献

[1] Q. Wu, S. Zhang, B. Zheng, C. You, and R. Zhang, "Intelligent Reflecting Surface-Aided Wireless Communications: A Tutorial," *IEEE Transactions on Communications*, vol. 69, no. 5, pp. 3313–3351, May 2021.
[2] W. Tang et al., "Wireless Communications With Reconfigurable Intelligent Surface: Path Loss Modeling and Experimental Measurement," *IEEE Transactions on Wireless Communications*, vol. 20, no. 1, pp. 421–439, Jan. 2021.
[3] M. Di Renzo et al., "Smart Radio Environments Empowered by Reconfigurable Intelligent Surfaces: How It Works, State of Research, and The Road Ahead," *IEEE Journal on Selected Areas in Communications*, vol. 38, no. 11, pp. 2450–2525, Nov. 2020.
[4] E. Basar, M. Di Renzo, J. De Rosny, M. Debbah, M.-S. Alouini, and R. Zhang, "Wireless Communications Through Reconfigurable Intelligent Surfaces," *IEEE Access*, vol. 7, pp. 116753–116773, 2019.
[5] C. Pan et al., "An Overview of Signal Processing Techniques for RIS/IRS-Aided Wireless Systems," *IEEE Journal of Selected Topics in Signal Processing*, vol. 16, no. 5, pp. 883–917, Aug. 2022.
