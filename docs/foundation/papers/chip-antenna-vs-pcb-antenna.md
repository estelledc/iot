---
schema_version: '1.0'
id: chip-antenna-vs-pcb-antenna
title: 陶瓷贴片天线与PCB天线性能对比
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 15
prerequisites:
  - pcb-antenna-design-iot
  - antenna-impedance-matching-network
tags:
  - 芯片天线
  - PCB天线
  - IFA
  - PIFA
  - 天线选型
  - 净空区
  - OTA
---
# 陶瓷贴片天线与PCB天线性能对比

在定义一款新型无线物联网终端时，硬件负责人几乎每次都会遇到这场争论：结构工程师指着紧凑的外壳ID图，要求上只有米粒大小（$3.2\text{ mm}\times 1.6\text{ mm}$）的**多层低温共烧陶瓷贴片天线（LTCC Chip Antenna）**；采购与成本工程师则指着物料清单（BOM），要求模仿竞品直接用 $0\text{ USD}$ 的**板载蚀刻铜皮天线（PCB Trace Antenna，如 IFA/MIFA）**。更常见的一种致命误解是：“既然陶瓷芯片天线这么小，是不是随便往角落一贴、底下也不用留净空、小板子也能跑出数据手册上写的 $+1.5\text{ dBi}$ 峰值增益？”

这两种天线没有谁单方面碾压谁，它们共同受制于电磁场理论中最冷酷的一道铁律——**电小天线 Chu-Wheeler 物理极限**。选型的本质，是在**天线包围球体积 $k a$、工作带宽、总辐射效率 $\eta_{\text{tot}}$、主板净空面积与量产盈亏平衡点（Break-even Volume）**之间算清一笔严密的电磁与财务双账单。

---

## 1. 电小天线 Chu-Wheeler 物理极限：为什么缩体积必掉带宽或掉效率？

无论是用高介电常数陶瓷粉体（$\varepsilon_r \approx 20\text{--}60$）把电磁波慢相速盘卷在 $3.2\text{ mm}$ 方块里的芯片天线，还是用 FR-4 铜皮展开在 $15\text{ mm}$ 板边的 PCB 倒 F 天线，只要整个辐射结构的最大外接球半径 $a$ 满足 $k a < 1$（其中自由空间波数 $k = \frac{2\pi}{\lambda_0}$），它就属于**电小天线（Electrically Small Antenna, ESA）**。

根据 **Wheeler（1947）、Chu（1948）以及 McLean（1996）** 从麦克斯韦方程组严格导出的线极化全向天线辐射品质因数绝对理论下界 $Q_{\min}$，计入天线自身欧姆与介质热损耗（辐射效率 $\eta_{\text{rad}} \in (0, 1]$）后，天线能达到的最低品质因数 $Q$ 与电压驻波比 $\text{VSWR} \le s$ 下的最大相对阻抗带宽 $\text{FBW} = \frac{\Delta f}{f_0}$ 被死死锁在以下不等式内：

$$Q \ge Q_{\min} = \eta_{\text{rad}}\left[\frac{1}{(k a)^3} + \frac{1}{k a}\right], \qquad \text{FBW}_{\text{VSWR}\le s} \approx \frac{s - 1}{Q \sqrt{s}} \le \frac{s - 1}{\eta_{\text{rad}}\sqrt{s}} \cdot \frac{(k a)^3}{1 + (k a)^2}$$

盯紧公式右端残酷的三次方项 **$(k a)^3 / \eta_{\text{rad}}$**，它直接戳破了市面上一切夸大宣传的“超微宽带高增益神仙天线”：
1. **体积砍半，带宽暴跌八倍（或效率腰斩）**：在相同频率（$k$ 固定）和相同效率 $\eta_{\text{rad}}$ 下，把天线有效辐射球半径 $a$ 压缩一半，理论极限带宽就会**缩水到原来的 $\frac{1}{8}$**！高介电陶瓷虽然靠高 $\varepsilon_r$ 把谐振导体物理长度缩进了毫米级瓷块，但高 $\varepsilon_r$ 同时把电场紧紧束缚在瓷块内部难以向自由空间辐射（高储能、低辐射 $\implies$ 极高 $Q$ 值），导致微型陶瓷贴片天线的天然带宽比展开的 PCB IFA 窄得多，对外壳塑料靠近引起的频偏容忍度更窄。
2. **警惕“假宽带（Lossy Dummy Load）”陷阱**：公式分母是 $\eta_{\text{rad}}$！如果某颗极微小的 Sub-GHz 贴片天线或紧缩蛇形天线在 VNA 上竟然测出了很宽很漂亮的 $S_{11} < -12\text{ dB}$ 曲线，千万别高兴太早——一颗 $50\,\Omega$ 贴片电阻的 $S_{11}$ 从直流到 $10\text{ GHz}$ 全是 $-\infty\text{ dB}$，但它的辐射效率是 **$0\%$**！许多过度小型化天线之所以 $S_{11}$ 看起来够宽，纯粹是因为高导体损耗把 $\eta_{\text{rad}}$ 拉低到了 $10\%\text{--}20\%$，人为压低了有载 $Q$ 值，绝大部分发射电能全在陶瓷和细铜丝里烧成了热量！

---

## 2. $2.45\text{ GHz}$ 实测参数对照与 Chu 极限/总拥有成本（TCO）手算

### 2.1 代表性工业器件硬碰硬参数矩阵

我们选取工业界出货量最大的两款 $2.45\text{ GHz}$ 标杆方案，在同一块 $40\text{ mm} \times 25\text{ mm}$ 主参考地平面条件下直接摆出实测规格对比：
- **陶瓷贴片代表**：Johanson Technology `2450AT18B100`（$3.2\text{ mm} \times 1.6\text{ mm} \times 1.2\text{ mm}$ LTCC 贴片天线）；
- **PCB 铜皮代表**：TI `AN043 / SWRA117D` 标准板载倒 F 天线（IFA）与 Infineon `AN91445` 紧凑蛇形倒 F 天线（MIFA）。

| 核心工程指标（$2.40\text{--}2.4835\text{ GHz}$） | 陶瓷贴片天线（`2450AT18B100`） | PCB 蛇形 MIFA（`AN91445`） | PCB 标准展开 IFA（`AN043`） |
|---|---|---|---|
| **天线本体三维尺寸** | $3.2 \times 1.6 \times 1.2\text{ mm}^3$ | $7.5 \times 4.5 \times 0.035\text{ mm}^3$ | $15.2 \times 5.7 \times 0.035\text{ mm}^3$ |
| **强制全层无铜净空区（Keep-out）面积** | **$6.5 \times 4.0 = 26.0\text{ mm}^2$** | **$9.0 \times 5.5 = 49.5\text{ mm}^2$** | **$16.0 \times 6.2 = 99.2\text{ mm}^2$** |
| **参考地良好时总辐射效率 $\eta_{\text{tot}}$** | $55\%\text{--}68\%$（$-2.6\text{--}-1.7\text{ dB}$） | $58\%\text{--}70\%$（$-2.4\text{--}-1.5\text{ dB}$） | **$68\%\text{--}80\%$（$-1.7\text{--}-1.0\text{ dB}$）** |
| **$-10\text{ dB}$ 回波损耗阻抗带宽** | $100\text{--}140\text{ MHz}$（需精调匹配） | $140\text{--}180\text{ MHz}$ | **$220\text{--}280\text{ MHz}$（抗板材公差极强）** |
| **外壳塑料靠近频偏敏感度** | 中等（主电场部分锁在陶瓷体内，约飘 $30\text{--}60\text{ MHz}$） | 较高（飘 $60\text{--}100\text{ MHz}$） | 高（全开放场，飘 $80\text{--}130\text{ MHz}$，但原带宽宽、易覆盖） |
| **必须配套 $\pi$ 型匹配网络** | **是**（出厂多非原生 $50\,\Omega$，靠匹配调谐到本板地尺寸） | **是** | **是** |
| **单板新增物料 + 贴片成本（10k–100k 量级）** | 约 $0.09\text{--}0.16\text{ USD}$ | **$0\text{ USD}$**（仅共享 $\pi$ 匹配阻容） | **$0\text{ USD}$** |

### 2.2 不跳步手算算例 1：Sub-GHz $868\text{ MHz}$ 微型板上的 Chu 极限带宽死结

某团队想做一枚硬币大小（总板长仅 $22\text{ mm}$，外接球半径 $a = 11\text{ mm} = 0.011\text{ m}$）的 **$868\text{ MHz}$ LoRa 追踪标签**（波长 $\lambda_0 = \frac{3\times 10^8}{8.68\times 10^8} = 0.3456\text{ m}$），询问如果买一颗昂贵的 Sub-GHz 陶瓷贴片天线焊上去，能不能同时实现 $\eta_{\text{rad}} = 50\%$ 的效率和覆盖欧标+美标（$863\text{--}928\text{ MHz}$，所需带宽 $\Delta f = 65\text{ MHz}$）的免调谐性能？直接用 Chu-McLean 公式一锤定音：
1. 计算电尺寸 $k a$：

    $$k a = \frac{2\pi}{\lambda_0} \cdot a = \frac{6.2832}{0.3456\text{ m}} \times 0.011\text{ m} = \mathbf{0.200}$$

    （深度电小天线区：$k a = 0.20 \ll 1$！注意这里的 $a = 11\text{ mm}$ 已经算上了整块 $22\text{ mm}$ 主板地平面的全部贡献！）。
2. 计算 $\eta_{\text{rad}} = 0.50$ 时的理论极限最低 $Q_{\min}$：

    $$Q_{\min} = 0.50 \times \left(\frac{1}{0.200^3} + \frac{1}{0.200}\right) = 0.50 \times (125.0 + 5.0) = \mathbf{65.0}$$

3. 计算 $\text{VSWR} \le 2.0$（$s = 2$，即 $S_{11} \le -9.54\text{ dB}$）下的宇宙物理极限最大绝对带宽 $\Delta f_{\max}$：

    $$\Delta f_{\max} = f_0 \cdot \frac{2 - 1}{65.0 \times \sqrt{2}} = 895\text{ MHz} \times \frac{1}{91.92} = \mathbf{9.74\text{ MHz}}$$

    **物理判决**：哪怕把全宇宙最好的超导陶瓷材料拿来，在一块总直径 $22\text{ mm}$ 的板子上若想保住 $50\%$ 效率，$\text{VSWR} \le 2$ 的极限带宽也绝不可能超过 **$9.74\text{ MHz}$**（实际单谐振窄带贴片在 $22\text{ mm}$ 地上通常只有 $4\text{--}6\text{ MHz}$ 带宽且效率跌破 $12\%$），根本不可能无源覆盖 $65\text{ MHz}$ 的欧美双频带！工程上要么按 $868\text{ MHz}$ 与 $915\text{ MHz}$ 分两个 SKU（或用变容管/RF 开关动态切匹配电容分时调谐），要么拉长主板地平面 / 外接天线。

### 2.3 不跳步手算算例 2：芯片天线 vs PCB 天线的量产盈亏平衡点（TCO）

设某 $2.4\text{ GHz}$ BLE 传感器四层板每平方厘米裸板制造摊销价为 $0.025\text{ USD/cm}^2$（即 $0.00025\text{ USD/mm}^2$）：
- **PCB 标准 IFA 方案**：多占净空板面积 $\Delta A = 99.2 - 26.0 = 73.2\text{ mm}^2$，折合每片多花 PCB 面积成本 $73.2 \times 0.00025 = \mathbf{0.0183\text{ USD/片}}$；但由于对异形外壳敏感，研发阶段多耗费 $1$ 轮板厂改版、射频工程师仿真工时与暗室预扫，合计额外一次性工程费（NRE）约 **$3{,}600\text{ USD}$**。
- **陶瓷贴片天线方案**：天线器件采购价 $0.110\text{ USD}$ + 1 个 SMT 贴片点位费 $0.005\text{ USD} = \mathbf{0.115\text{ USD/片}}$；因本体尺寸固定，装壳失谐只需改 $\pi$ 型匹配阻容值而**无需改 PCB 铜皮重投板**（额外改板 NRE $= 0\text{ USD}$）。
- **求总成本打平的临界出货量 $N_{\text{cross}}$**：

    $$3600 + 0.0183\, N_{\text{cross}} = 0.115\, N_{\text{cross}} \implies N_{\text{cross}} = \frac{3600}{0.0967} \approx \mathbf{37{,}230\text{ 台}}$$

    **一目了然的商业决策**：年产 **$< 3\text{ 万台}$** 的工业传感/医疗器械或**寸土寸金的 TWS 耳机/手环**，直接上陶瓷贴片天线既缩面积又省一轮改板上市时间；年产 **$> 10\text{ 万}\text{--}100\text{ 万台}$** 且盒内有 $15\text{ mm} \times 6\text{ mm}$ 板边余量的智能灯泡/插座/温湿度计，前期花一周把 PCB IFA 调透，每百万台净省 **$9.6\text{ 万美元}$** 纯利润！

---

## 3. 真实失效边界与工程代价

1. **盲信数据手册“$+2.0\text{ dBi}$ 峰值增益（Peak Gain）”、忽视暗室总辐射功率（TRP）的选型巨坑**：
    天线方向性增益 $G(\theta,\phi) = \eta_{\text{tot}} \cdot D(\theta,\phi)$ 是效率与某一个最窄波束方向系数 $D$ 的乘积！许多小厂陶瓷贴片天线手册首页印着诱人的 `Peak Gain: +2.2 dBi`，其实只是它在某一个刁钻仰角上鼓出了一个窄尖刺（$D = +6.5\text{ dBi}$），而在其他 $350^\circ$ 方位全是深盲区，全向球面积分下来的平均总效率 $\eta_{\text{tot}}$ 只有可怜的 $37\%$（$-4.3\text{ dB}$）！而且芯片手册是在原厂 **$80\text{ mm} \times 40\text{ mm}$ 理想黄金尺寸评估板**上测出来的。**唯一可信验收指标**：必须在装入你自己的小主板和外壳后，进微波暗室按 **CTIA OTA 标准**实测三维球面积分的**总辐射功率（TRP）**与**总全向灵敏度（TIS）**，绝不只看某个角度的峰值增益！
2. **“贴片天线底下不用挖空铺地”的致命误操作**：
    90% 以上的标准单极耦合型陶瓷贴片天线（如 `2450AT18B100`）**绝不是自带地的贴片微带（Patch）天线**！如果在它下方保留了 L2 地平面，镜像反向电流距离瓷块仅 $0.2\text{ mm}$，会把辐射场彻底短路吸干（$S_{11}$ 跌至 $-1\text{ dB}$，效率 $< 3\%$）。除极少数明确标称“Ground-Cleared / On-Ground Metal Mount”的特殊厚腔体型号外，贴片天线也必须严格按手册图纸把下方 L1–L4 所有铜层 100% 挖空，且**天线摆放朝向（平行板边 vs 垂直板边）和馈点位置**一丝一毫都不能擅自旋转！
3. **手工电烙铁返修与热冲击导致 LTCC 陶瓷微裂**：
    多层共烧陶瓷块与硬质 MLCC 一样害怕局部剧烈温差应力。在研发调试匹配电路时，如果用 $380\,^\circ\text{C}$ 尖头烙铁长时间直接怼在陶瓷天线端电极上，或把天线贴在紧挨拼板 V-Cut 折断边 $< 3\text{ mm}$ 处，瓷体内部印刷银电极极易产生肉眼不可见的层间微裂纹，表现为晃动板子时 RSSI 忽高忽低 $20\text{ dB}$。返修贴片天线必须使用底部预热台配合热风枪均匀加热。

---

## 参考文献

[1] L. J. Chu, "Physical Limitations of Omni-Directional Antennas," *Journal of Applied Physics*, vol. 19, no. 12, pp. 1163–1175, Dec. 1948.
[2] H. A. Wheeler, "Fundamental Limitations of Small Antennas," *Proceedings of the IRE*, vol. 35, no. 12, pp. 1479–1484, Dec. 1947.
[3] J. S. McLean, "A Re-Examination of the Fundamental Limits on the Radiation Q of Electrically Small Antennas," *IEEE Transactions on Antennas and Propagation*, vol. 44, no. 5, pp. 672–676, May 1996.
[4] Johanson Technology, Inc., *2450AT18B100 2.45 GHz Mini Chip Antenna Specification & Mounting / Layout Application Note*, Rev. 2021.
[5] Texas Instruments, *Small Size 2.4 GHz PCB Antenna*, Application Note AN043 (SWRA117D), 2008.
[6] Infineon Technologies, *Antenna Design and RF Layout Guidelines*, Application Note AN91445, Rev. *J, 2021.
[7] CTIA — The Wireless Association, *Test Plan for Wireless Device Over-the-Air Performance*, Version 3.9.2, 2023.
