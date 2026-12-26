---
schema_version: '1.0'
id: antenna-propagation-indoor-outdoor
title: 室内外天线传播特性与IoT部署考量
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - link-budget-calculation-lpwan
  - fading-multipath-iot-channel
tags:
  - 天线
  - 传播
  - 链路预算
  - 室内覆盖
  - Sub-GHz
  - 2.4GHz
  - IoT部署
---
# 室内外天线传播特性与IoT部署考量

## 1. 工程痛点：为什么“空旷操场测 5 公里”的模组一装进地下室和金属电箱就只剩 80 米？

物联网项目在实验室联调和室外开阔地拉距测试时往往表现惊艳，但真正批量装进写字楼弱电井、地下车库水表井、冷藏集装箱或紧贴人体佩戴时，大面积掉线接踵而至。根源在于现场同时叠加了四个实验室里根本不存在的电磁传播杀手：

1. **建筑介质穿透损耗与频率强相关**：一堵 $20\text{ cm}$ 钢筋混凝土承重墙在 $2.4\text{ GHz}$ 可吃掉 $15 \sim 25\text{ dB}$ 信号，而在 $868/915\text{ MHz}$ 损耗低 $6 \sim 10\text{ dB}$；金属防火门和低辐射镀膜玻璃（Low-E Glass）的屏蔽损耗更可高达 $20 \sim 35\text{ dB}$。
2. **第一菲涅尔区（First Fresnel Zone）被地面或建筑遮挡**：哪怕收发天线肉眼看过去是直线可视（LOS），只要地面、树冠或楼顶侵入了电磁波主能量传输的椭球通道，地面反射波与直达波反相叠加就会把路径衰减率从 $d^{-2}$ 恶化为 $d^{-4}$！
3. **天线方向图零点（Null）与极化失配**：一根标准半波偶极子天线呈“甜甜圈”状全向辐射，但在天线轴线正上方和正下方存在高达 $15 \sim 25\text{ dB}$ 的辐射盲区；楼上楼下跨层部署时如果垂直竖着插天线，正好把最深的盲区对准了网关。
4. **近场金属/人体介电失谐（Detuning）**：把未做抗金属隔离的 PCB 倒 F 天线（IFA）直接贴在铁皮配电柜内壁，天线谐振中心频率会瞬间偏移上百兆赫兹，回波损耗恶化、辐射效率从 $60\%$ 跌破 $5\%$。

---

## 2. 核心传播物理模型与关键几何方程

### 2.1 自由空间损耗（FSPL）与多墙室内损耗模型（ITU-R P.1238 / COST 231 Multi-Wall）

真空视距下的弗里斯自由空间路径损耗为：

$$\text{FSPL}(d, f) = 20\log_{10}(d) + 20\log_{10}(f) - 147.55 \quad [\text{dB}]$$

（其中距离 $d$ 单位 $\text{m}$，频率 $f$ 单位 $\text{Hz}$）。在室内跨房间/跨楼层场景下，需采用 **COST 231 Multi-Wall 模型**显式叠加穿墙与穿楼板损耗：

$$\text{PL}_{\text{indoor}}(d) = \text{FSPL}(d_0, f) + 10 n \log_{10}\!\left(\frac{d}{d_0}\right) + \sum_{i} k_{w,i} L_{w,i} + k_f^{\left(\frac{k_f + 2}{k_f + 1} - b\right)} L_f$$

其中 $n$ 为室内路径损耗指数（空旷走廊 $1.6\sim 2.0$，隔断办公区 $2.8\sim 3.5$），$k_{w,i}, L_{w,i}$ 分别为第 $i$ 类墙体的穿透面数与单面损耗，$k_f, L_f$ 为穿越楼板层数与单层楼板损耗（典型 $15\sim 22\text{ dB}$，$b \approx 0.46$ 反映多层穿透的非线性饱和效应）。

### 2.2 室外第一菲涅尔区半径 $r_1$ 与双射线折点距离 $d_b$

在室外长距离链路（如 LoRa/Wi-Fi HaLow 农田或园区骨干）中，距离发射端 $d_1$、距离接收端 $d_2$（总距 $d = d_1 + d_2$）处的第一菲涅尔区半径为：

$$r_1 = \sqrt{\frac{\lambda \, d_1 d_2}{d_1 + d_2}} \quad [\text{m}]$$

工程铁律要求**第一菲涅尔区至少保持 $60\%$ 以上无遮挡净空（$h_{\text{clear}} \ge 0.6\,r_1$）**，否则链路损耗将额外飙升 $6 \sim 20\text{ dB}$。当收发天线挂高分别为 $h_t, h_r$ 时，超过双射线地面反射折点距离 $d_b = \frac{4 h_t h_r}{\lambda}$ 后，路径损耗陡增为 $40\log_{10}(d)$（距离每翻倍，信号暴跌 **$12\text{ dB}$** 而非 $6\text{ dB}$！）。

---

## 3. 完整手算算例：室外 2 km LoRa 挂高检验 + 室内 868 MHz vs 2.4 GHz 穿墙对比

### 算例 A：为什么把农田 LoRa 网关从 2 m 拉高到 12 m 能拯救整个 2 km 链路？

设频段 $f = 868\text{ MHz}$（波长 $\lambda = 3\times 10^8 / 8.68\times 10^8 = \mathbf{0.3456\text{ m}}$），链路总距 $d = 2000\text{ m}$：
1. **链路中点（$d_1 = d_2 = 1000\text{ m}$）的第一菲涅尔区半径**：

    $$r_1 = \sqrt{\frac{0.3456 \times 1000 \times 1000}{2000}} = \sqrt{172.8} \approx \mathbf{13.15\text{ m}}$$

    保持 $60\%$ 净空所需的最小有效离地高度为 $0.6 \times 13.15 \approx \mathbf{7.89\text{ m}}$！
2. **检查双射线折点距离 $d_b$**：
    - 若网关与节点都仅架在 $h_t = h_r = 2.0\text{ m}$ 杆子上：$d_b = \frac{4 \times 2 \times 2}{0.3456} = \mathbf{46.3\text{ m}} \ll 2000\text{ m}$，整条链路几乎全程陷入 $d^{-4}$ 双射线剧烈衰减区，中点 $2\text{ m}$ 高度连菲涅尔区半径的 $15\%$ 都不到，信号额外损失高达 $15 \sim 25\text{ dB}$！
    - 若将网关升至 $h_t = 12\text{ m}$ 楼顶（节点仍 $2\text{ m}$）：中点视线离地高度提升至 $7.0\text{ m}$（逼近 $60\%$ 净空线），且双射线接收功率正比于 $(h_t h_r)^2$——**仅把网关拉高 $6$ 倍，接收信号功率就直接暴涨 $20\log_{10}(6) = +15.56\text{ dB}$（等效发射功率放大 36 倍！）**。

### 算例 B：室内穿 2 堵混凝土墙（$d = 30\text{ m}$）的 Sub-GHz vs 2.4 GHz 链路损耗账本

设室内 $d = 30\text{ m}$，穿过 2 堵 $20\text{ cm}$ 混凝土墙（$868\text{ MHz}$ 单墙损耗 $10\text{ dB}$，$2.44\text{ GHz}$ 单墙损耗 $16\text{ dB}$）：
- **$868\text{ MHz}$**：$\text{FSPL}(30\text{ m}) = 20\log_{10}(30) + 20\log_{10}(8.68\times 10^8) - 147.55 = 29.54 + 178.77 - 147.55 = 60.76\text{ dB}$；加 2 堵墙 $20\text{ dB}$ $\Rightarrow$ 总损耗 **$\mathbf{80.76\text{ dB}}$**。
- **$2.44\text{ GHz}$**：$\text{FSPL}(30\text{ m}) = 29.54 + 187.75 - 147.55 = 69.74\text{ dB}$（仅自由空间就多亏 $8.98\text{ dB}$！）；加 2 堵墙 $32\text{ dB}$ $\Rightarrow$ 总损耗 **$\mathbf{101.74\text{ dB}}$**。
- **综合差距**：同样发射 $0\text{ dBm}$，穿过两堵混凝土墙后 **$868\text{ MHz}$ 接收功率比 $2.44\text{ GHz}$ 高出整整 $21.0\text{ dB}$（功率强 125 倍）**！

---

## 4. 工程选型与部署失效边界

| 天线类型 | 典型尺寸 (@2.4GHz) | 峰值增益 / 效率 | 适用场景与核心部署红线 |
|----------|--------------------|-----------------|------------------------|
| **PCB 倒 F / 蛇形天线** | $15\times 6\text{ mm}$ | $-1 \sim +2\text{ dBi}$ / $45\sim 70\%$ | 成本为零；**必须严格留足芯片手册规定的铺铜净空区（Keep-out Area）**，严禁紧贴电池或金属外壳 |
| **陶瓷贴片天线** | $3.2\times 1.6\text{ mm}$ | $-2 \sim +1\text{ dBi}$ / $30\sim 55\%$ | 极致紧凑穿戴设备；带宽极窄，换塑料外壳厚度/介电常数即失谐，必须用矢网（VNA）重调 $\pi$ 型匹配网络 |
| **外置 SMA 胶棒/吸盘** | $10\sim 20\text{ cm}$ | $+2 \sim +5\text{ dBi}$ / $75\sim 90\%$ | 金属电箱外部引出必选；高增益全向棒（如 $+9\text{ dBi}$）是以压扁垂直波束换水平距离，**装在高楼顶反会造成楼下近处“灯下黑”盲区** |

**部署铁律**：切忌将极化方向互相垂直安装（水平线极化对垂直线极化在视距下产生高达 **$20\text{ dB}$ 交叉极化隔离损耗**，除非在多径极度丰富的室内依靠反射去极化）；金属配电柜内部节点必须通过防水射频馈线（注意 RG174 细线在 2.4 GHz 每米损耗高达 $1.5\text{ dB}$，长馈线须用 LMR-200/400 低损线）将天线引至柜外。

---

## 参考文献

[1] ITU-R Recommendation P.1238-12, *Propagation Data and Prediction Methods for the Planning of Indoor Radiocommunication Systems and Radio Local Area Networks in the Frequency Range 300 MHz to 450 GHz*, Aug. 2023.  
[2] T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2nd ed., Prentice Hall, 2002 (Chapters 3–4: Large-Scale Path Loss & Fresnel Zones).  
[3] C. A. Balanis, *Antenna Theory: Analysis and Design*, 4th ed., Wiley, 2016.  
[4] Texas Instruments, *AN058: Antenna Selection Quick Guide (SWRA161B)*, Application Note, 2020.
