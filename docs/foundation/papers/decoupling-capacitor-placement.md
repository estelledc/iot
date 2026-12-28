---
schema_version: '1.0'
id: decoupling-capacitor-placement
title: 去耦电容选型与PCB放置策略
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 14
prerequisites:
- signal-integrity-crosstalk
tags:
- 电源管理
---
# 去耦电容选型与PCB放置策略

审查许多新手画的物联网主板原理图，会看到电源网络左上角整齐地画着一排 $10\,\mu\text{F} + 1\,\mu\text{F} + 100\text{ nF} \times 6$ 去耦电容；可一打开 PCB 版图，这排电容为了“摆得整齐好看”，被集体堆在距离主控 SoC $15\text{ mm}$ 外的角落里，通过细走线和单颗远端过孔连到电源脚。结果板子一跑边缘 AI 推理或 Wi-Fi 突发发射，内核 $1.2\text{ V}$ 电源轨就跌出 $180\text{ mV}$ 尖峰，PLL 锁相环失锁死机。

在百兆赫兹开关瞬态下，“原理图上挂在同一个 `VDD` 网络标签”毫无意义——**决定一颗去耦电容在高频下到底是“储能水库”还是“开路摆设”的，不是它的标称容值 $C$，而是电容本体加焊盘、走线和过孔围成的总安装寄生电感 $L_{\text{total}}$**。电源完整性（Power Integrity, PI）设计的核心，就是用目标阻抗法把从直流到数百 $\text{MHz}$ 的电源分配网络（PDN）阻抗压死在红线之下。

---

## 1. 目标阻抗 $Z_{\text{target}}$、实际 RLC 模型与安装电感账本

### 1.1 目标阻抗法则（Target Impedance Methodology）

数字芯片或射频功放在时钟翻转瞬间，在纳秒级时间内抽吸瞬态电流 $\Delta I_{\text{transient}}$。设供电标称电压为 $V_{DD}$，允许的最大交流电压纹波比例为 $\text{ripple}$（通常内核电源要求 $\pm 3\%\text{--}\pm 5\%$），则从芯片电源焊盘向板级 PDN 看进去的阻抗模值 $\lvert Z_{\text{PDN}}(f) \rvert$ 在直至转折频率 $f_{\text{knee}} \approx \frac{0.35}{t_r}$ 的整个频段内，绝不能超过**目标阻抗 $Z_{\text{target}}$**：

$$Z_{\text{target}} = \frac{V_{DD} \cdot \text{ripple}}{I_{\text{transient}}}$$

### 1.2 实际 MLCC 的自谐振频率 $f_{\text{SRF}}$ 与板级安装电感主导效应

真实的多层陶瓷电容器（MLCC）不是纯电容，而是标称电容 $C$、等效串联电阻 $R_{\text{ESR}}$ 与等效串联电感 $L_{\text{ESL}}$ 的串联谐振支路。当它被焊接到 PCB 上后，还必须串上**焊盘引出走线与过孔围成的板级安装回路电感 $L_{\text{mount}}$**（令总回路电感 $L_{\text{total}} = L_{\text{ESL}} + L_{\text{mount}}$）：

$$\lvert Z_{\text{cap}}(f) \rvert = \sqrt{R_{\text{ESR}}^2 + \left(2\pi f L_{\text{total}} - \frac{1}{2\pi f C}\right)^2}, \qquad f_{\text{SRF}} = \frac{1}{2\pi\sqrt{L_{\text{total}}\, C}}$$

看清分界点 $f_{\text{SRF}}$ 前后的物理反转：
- 当 $f < f_{\text{SRF}}$ 时，容抗占优，$\lvert Z \rvert \approx \frac{1}{2\pi f C}$，容值越大阻抗越低；
- 当 $f = f_{\text{SRF}}$ 时，感抗与容抗完全抵消，$\lvert Z \rvert_{\min} = R_{\text{ESR}}$（对优质 0402 X7R MLCC 仅约 $10\text{--}30\text{ m}\Omega$）；
- **当 $f > f_{\text{SRF}}$ 时，电容彻底蜕变为纯电感！** 此时阻抗 $\lvert Z(f) \rvert \approx 2\pi f L_{\text{total}}$ 随频率线性爬升，**跟电容容值是 $100\text{ nF}$ 还是 $10\,\mu\text{F}$ 已经毫无关系，100% 取决于总回路电感 $L_{\text{total}}$ 有多小！**

```text
劣质放置（长引线在焊盘两端打孔：L_mount ≈ 2.8 nH，彻底毁掉 0402 低 ESL 优势）：
   (Via VDD) ●──────[ 0402 焊盘 ]──[ 电容本体 ]──[ 0402 焊盘 ]──────● (Via GND)
              ◄────────────────── 电流环路长 ~6 mm ──────────────────►

优质放置（紧贴芯片引脚、焊盘侧面反向紧挨成对打孔：互感抵消，L_mount ≈ 0.40 nH）：
                    ● (Via VDD)   ● (Via GND)   <-- 正负过孔紧靠，反向电流磁通互消!
                    │             │
                   [焊盘]─[0402]─[焊盘]
```

### 1.3 不跳步手算算例：劣质放置 vs 紧耦合并联的百兆赫兹阻抗生死线

设某边缘 AI 协处理器内核电压 $V_{DD} = 1.2\text{ V}$，允许动态压降 $\text{ripple} = 5\%$（即 $\Delta V_{\max} = 60\text{ mV}$），突发算子启动时瞬态电流阶跃 $I_{\text{transient}} = 0.60\text{ A}$（边沿 $t_r = 2.5\text{ ns}$，要求直达 $f = 100\text{ MHz}$ 均受控）。选用常见 0402 封装 $100\text{ nF}$ X7R MLCC（参考 Murata `GRM155R71C104KA88` S 参数手册：本体 $L_{\text{ESL}} = 0.45\text{ nH}$，$R_{\text{ESR}} = 22\text{ m}\Omega$）。

1. **计算目标阻抗红线**：

    $$Z_{\text{target}} = \frac{1.2\text{ V} \times 0.05}{0.60\text{ A}} = \mathbf{0.100\,\Omega} = \mathbf{100\text{ m}\Omega}$$

2. **数据手册自由空间理想谐振点（未计 PCB 走线过孔）**：

    $$f_{\text{SRF,body}} = \frac{1}{2\pi\sqrt{0.45\times 10^{-9} \times 100\times 10^{-9}}} = \frac{1}{2\pi \times 6.708\times 10^{-9}} = \mathbf{23.73\text{ MHz}}$$

3. **情景 A：错误摆放（离芯片 $5\text{ mm}$ 细线连接 + 远端过孔，附加 $L_{\text{mount}} = 3.55\text{ nH}$）**：
    - 总回路电感暴增近 9 倍：$L_{\text{total,A}} = 0.45 + 3.55 = \mathbf{4.00\text{ nH}}$；
    - 装板后真实自谐振频率骤降至：$f_{\text{SRF,A}} = \frac{1}{2\pi\sqrt{4.00\times 10^{-9} \times 10^{-7}}} = \mathbf{7.96\text{ MHz}}$；
    - 在 $f = 100\text{ MHz}$ 处的单颗阻抗：

        $$\lvert Z_A(100\text{ MHz}) \rvert \approx 2\pi \times 10^8 \times 4.00\times 10^{-9} - \frac{1}{2\pi \times 10^8 \times 10^{-7}} = 2.513 - 0.016 = \mathbf{2.50\,\Omega}$$

        高出目标阻抗 $100\text{ m}\Omega$ 整整 **$25$ 倍**！哪怕你在这个 $5\text{ mm}$ 外的角落并联 $4$ 颗，共用那根 $5\text{ mm}$ 走线脖子后总阻抗依然超过 $2\,\Omega$，$0.6\text{ A}$ 高频分量瞬间砸出数百毫伏塌陷。
4. **情景 B：正确摆放（紧贴 BGA/QFN 电源脚，L1 到 L2 地平面距离 $H = 0.20\text{ mm}$，采用侧面紧邻反向双过孔将单颗板级安装电感压至 $L_{\text{mount}} = 0.45\text{ nH}$）**：
    - 单颗装板总电感：$L_{\text{total,B}} = 0.45 + 0.45 = \mathbf{0.90\text{ nH}}$，装板实测 $f_{\text{SRF,B}} = \mathbf{16.78\text{ MHz}}$；
    - 围绕芯片 6 对 `VDD/GND` 引脚**独立就近分散摆放 $N = 6$ 颗**（各走各的独立过孔对，互不共用过孔，再加上 $2$ 颗同样 0402 封装的 $10\text{ nF}$ 电容把中高频谐振谷推高至 $53\text{ MHz}$）：
    - $8$ 条独立低感支路在 $100\text{ MHz}$ 处并联等效电感降至 $L_{\text{eq}} = \frac{0.90\text{ nH}}{8} = \mathbf{0.1125\text{ nH}}$，总阻抗：

        $$\lvert Z_B(100\text{ MHz}) \rvert \approx 2\pi \times 10^8 \times 0.1125\times 10^{-9} = \mathbf{0.0707\,\Omega} = \mathbf{70.7\text{ m}\Omega} < 100\text{ m}\Omega$$

        实打实达标！这组数字揭示了去耦的最高铁律：**在高频感性区，多颗小封装电容各自打独立过孔并联，赚取的从来不是总容值相加，而是总安装寄生电感除以 $N$！**

---

## 2. 并联反谐振尖峰（Anti-Resonance）与 MLCC 直流偏压衰减

### 2.1 为什么“$10\,\mu\text{F} + 100\text{ pF}$ 跨四个数量级直接并联”会造出阻抗尖峰？

当一颗大容量电容 $C_1$（其 $f_{\text{SRF},1}$ 较低，越过谐振点后已呈电感 $L_1$）与一颗小容量电容 $C_2$（其 $f_{\text{SRF},2}$ 较高，在中间频段仍呈纯电容 $C_2$）并联在同一个电源平面上时，在 $f_{\text{SRF},1} < f < f_{\text{SRF},2}$ 之间的某个频率 $f_{\text{anti}}$，**大电容的寄生电感 $L_1$ 会与小电容的容值 $C_2$ 发生并联 LC 谐振（反谐振）**！

在 $C_1 \gg C_2$ 时，反谐振频率与峰值阻抗近似为：

$$f_{\text{anti}} \approx \frac{1}{2\pi\sqrt{L_1\, C_2}}, \qquad Z_{\text{anti,peak}} \approx \frac{L_1 / C_2}{R_{\text{ESR},1} + R_{\text{ESR},2}}$$

注意峰值公式的分母是两颗电容的 ESR 之和，分子正比于 $L_1 / C_2$！如果跳过中间的 $1\,\mu\text{F} / 100\text{ nF} / 10\text{ nF}$，直接拿一颗 0805 封装 $10\,\mu\text{F}$（装板 $L_1 = 1.6\text{ nH}, R_{\text{ESR},1} = 5\text{ m}\Omega$）并联一颗 0402 $100\text{ pF}$（$C_2 = 10^{-10}\text{ F}, R_{\text{ESR},2} = 45\text{ m}\Omega$），在 $f_{\text{anti}} \approx \frac{1}{2\pi\sqrt{1.6\times 10^{-9}\times 10^{-10}}} = \mathbf{398\text{ MHz}}$ 处，反谐振阻抗尖峰竟然飙升到 $Z_{\text{anti,peak}} \approx \frac{1.6\times 10^{-9} / 10^{-10}}{0.050} = \mathbf{320\,\Omega}$！如果芯片时钟某次谐波恰好撞在这个尖峰上，纹波会被急剧放大。

**工程压峰法则**：要么按十倍频程温和递进选值（如 $10\,\mu\text{F} \to 1\,\mu\text{F} \to 100\text{ nF}$，限制 $L_1/C_2$ 比值），要么统一大量并联**同封装、同容值（如 0402 $100\text{ nF}$ 或 $1\,\mu\text{F}$）**——同参数电容自谐振点重合，绝不会产生相互之间的反谐振峰！

### 2.2 二类陶瓷介质（X5R/X7R）的直流偏压（DC Bias）容值腰斩陷阱

高介电常数铁电陶瓷（$\text{BaTiO}_3$ 钛酸钡，Class II：X5R、X7R）靠晶畴极化获得小体积大容量；一旦加上直流工作电压，电场会把铁电晶畴强行“钉死（Pinning）”，使交流小信号可翻转极化率急剧萎缩——**封装越小、额定耐压越贴近工作电压，容值缩水越惨烈**！

| 介质类别 | 代表型号与耐压规格 | 温漂范围 | 加 $3.3\text{ V}$ 直流偏压后真实剩余容值 | 加 $5.0\text{ V}$ 直流偏压后真实剩余容值 | 适用位置 |
|---|---|---|---|---|---|
| **Class I：C0G / NP0** | 0402 $100\text{ pF}\text{--}1\text{ nF}$ $50\text{ V}$ | $\pm 30\text{ ppm/}^\circ\text{C}$（$-55\text{--}+125\,^\circ\text{C}$） | **$100\%$**（零偏压衰减、零压电啸叫） | **$100\%$** | 晶振负载、RF 匹配、PLL 环路滤波、精密积分器 |
| **Class II：X7R** | 0402 $100\text{ nF}$ $16\text{ V}$ | $\pm 15\%$（$-55\text{--}+125\,^\circ\text{C}$） | 约 **$82\%\text{--}88\%$**（剩 $\sim 85\text{ nF}$） | 约 **$68\%\text{--}75\%$** | MCU 数字局部去耦主力 |
| **Class II：X5R（小封装高容）** | **0402 $10\,\mu\text{F}$ $6.3\text{ V}$** | $\pm 15\%$（$-55\text{--}+85\,^\circ\text{C}$） | **仅剩 $28\%\text{--}38\%$（约 $3.2\,\mu\text{F}$！）** | **仅剩 $15\%\text{--}22\%$（约 $1.8\,\mu\text{F}$！）** | 严禁按标称 $10\,\mu\text{F}$ 算 Buck 输出LC 稳压环路（须升至 0603/0805 $16\text{ V}/25\text{ V}$ 档） |
| **Class II：Y5V / Z5U** | 各类廉价高容 | $+22\% / -82\%$（$-30\text{--}+85\,^\circ\text{C}$） | 常跌破 **$15\%$** | 常跌破 **$10\%$** | **户外与工业 IoT 严禁采用** |

---

## 3. 过孔连接拓扑：先过电容还是直接连平面？

对于双面板（无电源/地内平面）与四层以上多层板，去耦电容的局部走线优先级完全不同：
- **双面板（走线供电）**：电源干线必须**“先流经去耦电容焊盘，再进入芯片电源引脚”**，让高频纹波在进入/离开芯片的第一站就被电容旁路截留，切忌把电容画在一段 T 型死胡同分支（Stub）末端；
- **四层/六层板（完整内层地平面 L2）**：决定性能的第一要素是**“电容焊盘和芯片引脚各自用最短路径立刻打过孔直达内层平面”**——只要电容和芯片都在极近距离（$\le 1.5\text{--}2.0\text{ mm}$）内直接扎进低电感平面腔体，过孔与平面的总环路电感远低于在表层绕一圈长铜线串联。

---

## 4. 真实失效边界与工程代价

1. **板级分立 MLCC 的 $200\text{--}300\text{ MHz}$ 物理硬天花板**：
    即便采用昂贵的反向宽扁封装（如 0204 LICC，宽边做电极，本体 $L_{\text{ESL}} \approx 0.15\text{ nH}$）配合盘中孔（VIPPO），单颗贴装在板面再经芯片封装引脚（QFN/BGA 焊球与基板过孔电感约 $0.3\text{--}1.5\text{ nH}$）到达硅片内核，总回路电感也无法突破物理下限。在 **$> 250\text{ MHz}$** 频段，PCB 上的分立贴片电容全部失效，只能靠 **PCB 紧耦合电源-地平面对（间距 $\le 0.1\text{ mm}$）+ BGA 封装基板电容 + 硅片片上 MIM/MOS 电容** 接力完成去耦。在 PCB 上盲目堆砌几十颗 $10\text{ pF}/22\text{ pF}$ 试图去耦 $1\text{ GHz}$ 内核噪声纯属浪费贴片工时（注：射频 PA 电源脚挂 $18\text{--}33\text{ pF}$ C0G 电容除外，那是特意利用其串联谐振点精确落在 $2.4\text{ GHz}$ 处打造针对载波的窄带射频短路点！）。
2. **MLCC 逆压电效应（听诊器效应 / 啸叫）污染传感器与 VCO**：
    $\text{BaTiO}_3$（X5R/X7R）既具有压电性也具有电致伸缩性：一方面电源轨上音频段（$20\text{ Hz}\text{--}20\text{ kHz}$，如轻载 PFM 模式的 Buck 转换器）纹波会让大容量 MLCC 带动 PCB 机械振动发出刺耳“滋滋”啸叫；反过来，工业现场电机振动或敲击机壳，也会让模拟基准源/PLL 压控振荡器（VCO）引脚上的 X5R 电容产生数毫伏压电杂散电压，直接调频射频载波引发相位噪声恶化！**工程边界**：MEMS 麦克风偏置、高增益传感器前端与 RF SoC 的 VCO/DEC 稳压脚若手册指定 C0G/NP0 或薄膜/钽聚合物电容，严禁擅自替换为廉价 X5R MLCC。
3. **超低 ESR 陶瓷电容直接接老式 LDO 引发自激振荡**：
    部分传统低压差线性稳压器（如经典 AMS1117 等双极型老架构 LDO）在环路相位补偿上依赖输出电解/钽电容自带的 **$0.3\,\Omega\text{--}2.0\,\Omega$ ESR 零点** 来抵消极点相移。若直接换成 $10\,\mu\text{F}$ 超低 ESR（$< 10\text{ m}\Omega$）MLCC，相位裕度跌破 $0^\circ$ 会使 LDO 输出产生数百毫伏持续正弦自激振荡！选型必须核对 LDO 手册的 `ESR Tunnel / Ceramic Capacitor Stable` 图表，或改用原生支持 `0 Ω ESR MLCC` 的现代 CMOS LDO。

---

## 5. 频域复阻抗扫频核算脚本与双端口 VNA 实测法

在投板前无需昂贵全波电磁软件，先用 Python 跑一遍包含直流偏置降额容值与实装过孔电感的复导纳合成脚本，即可一眼抓出所有超过 $Z_{\mathrm{target}}$ 的反谐振盲区：

```python
import numpy as np

def simulate_pdn_impedance(caps: list[tuple[float, float, float, int]],
                           freqs_hz: np.ndarray) -> np.ndarray:
    """
    计算多组并联去耦电容阵列的合成驱动点阻抗 |Z_pdn(f)|
    caps: 列表，每项为 (C_eff_F, ESR_Ohm, L_tot_H, count_parallel)
          注意: C_eff_F 必须填入查阅厂商 DC Bias 曲线后的偏置有效容值，L_tot_H 含过孔安装电感!
    """
    w = 2.0 * np.pi * freqs_hz
    y_total = np.zeros_like(w, dtype=np.complex128)
    for c_eff, esr, l_tot, n_par in caps:
        z_single = esr + 1j * (w * l_tot - 1.0 / (w * c_eff))
        y_total += n_par / z_single
    return np.abs(1.0 / y_total)

# 示例核验: 目标 50 mOhm (1kHz ~ 200MHz)
f_grid = np.logspace(5, 8.3, 1000)
# 优化后平滑阶梯网络: 1x 22uF 聚合物阻尼电容 + 2x 2.2uF(有效1.2uF) + 4x 220nF(有效180nF) + 6x 22nF 0402
optimized_network = [
    (22e-6,  0.035, 1.8e-9, 1),  # 聚合物钽电容: ESR=35mOhm 强力阻尼低频谐振
    (1.2e-6, 0.008, 0.8e-9, 2),  # 0402 2.2uF @ 1.0V 偏置后
    (180e-9, 0.012, 0.7e-9, 4),  # 0402 220nF x4 并联压低 ESL
    (22e-9,  0.018, 0.65e-9, 6), # 0402/0201 高频阵列
]
z_mag_mohm = simulate_pdn_impedance(optimized_network, f_grid) * 1e3
print(f"100kHz~100MHz 最大阻抗峰值: {z_mag_mohm[(f_grid>=1e5)&(f_grid<=1e8)].max():.1f} mOhm")
```

**板级毫欧级阻抗怎么实测？** 普通单端口 $S_{11}$ 反射法测 $50\ \mathrm{m\Omega}$ 时反射系数 $\Gamma = \frac{0.05 - 50}{0.05 + 50} = -0.998$ 与理想短路 $-1.000$ 仅差 $0.2\%$，完全被夹具校准误差淹没。工业标准采用 **Keysight 双端口并联直通法（2-Port Shunt-Through）**：VNA 端口 1 与端口 2（均为 $Z_0 = 50\ \Omega$）通过两根极短同轴探针分别接在同一对电源/地焊盘两侧以消除探针接触串联电感，由正向传输系数 $S_{21}$ 直接解算被测毫欧阻抗（低频需串入电缆铁氧体磁环隔离同轴屏蔽层共模地环路）：

$$
Z_{\mathrm{PDN}} = \frac{Z_0}{2} \cdot \frac{S_{21}}{1 - S_{21}} = 25\ \Omega \cdot \frac{S_{21}}{1 - S_{21}}
$$

## 参考文献

[1] L. D. Smith, R. E. Anderson, D. W. Forehand, T. J. Pelc, and T. Roy, "Power Distribution System Design Methodology and Capacitor Selection for Modern CMOS Technology," *IEEE Transactions on Advanced Packaging*, vol. 22, no. 3, pp. 284–291, Aug. 1999.
[2] I. Novak and J. R. Miller, *Frequency-Domain Characterization of Power Distribution Networks*, Norwood, MA, USA: Artech House, 2007.
[3] E. Bogatin, *Signal and Power Integrity — Simplified*, 3rd ed., Boston, MA, USA: Prentice Hall, 2018, Ch. 11 (PDN and Decoupling).
[4] Murata Manufacturing Co., Ltd., *Chip Monolithic Ceramic Capacitors — SimSurfing S-Parameter Data & Impedance/ESR Frequency Characteristics Manual (GRM155R71C104KA88)*, Cat. No. C02E, 2023.
[5] KEMET Electronics (Yageo Group), *Ceramic Capacitors: What Happens to Capacitance When DC Bias Voltage Is Applied?*, Technical Application Bulletin, 2021.
[6] STMicroelectronics, *Getting Started with STM32F4xxxx MCU Hardware Development*, Application Note AN4488, Rev. 9, 2022.
[7] Nordic Semiconductor, *nRF52840 Product Specification — Reference Circuitry and DEC Pin Capacitor Dielectric Requirements*, v1.8, 2023.
