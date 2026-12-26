---
schema_version: '1.0'
id: pcb-thermal-management
title: PCB热设计与散热管理
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - pcb-design-basics-iot
  - derating-component-reliability
  - buck-converter-design-iot
tags:
  - 热设计
  - 热阻
  - 热过孔
  - 降额
  - 散热铜皮
  - IoT可靠性
---
# PCB热设计与散热管理

在一块户外 IP67 全密封无风扇的工业网关里，一颗标称最大输出 $1.5\text{ A}$ 的低压差线性稳压器（LDO，采用 $3.5\text{ mm}\times 3.5\text{ mm}$ QFN 封装，数据手册首页赫然印着热阻 $\theta_{JA} = 42\,^\circ\text{C/W}$）负责将 $5.0\text{ V}$ 降为 $3.3\text{ V}$ 给无线模组供电（持续平均电流 $0.88\text{ A}$，热耗散 $P = 1.50\text{ W}$）。硬件工程师在表格里算了一笔账：户外气温 $45\,^\circ\text{C}$，结温 $T_J = 45 + 1.50 \times 42 = 108\,^\circ\text{C} < 125\,^\circ\text{C}$，觉得稳如泰山。结果样机挂到夏日太阳底下不到半小时，LDO 就频繁触发 $160\,^\circ\text{C}$ 过温保护切断供电，网关无限重启！

翻车源于连踩了三个经典热设计大坑：第一，盲信芯片手册在 $76\text{ mm}\times 114\text{ mm}$ 巨型四层测试板上测出来的理想 $\theta_{JA}$；第二，QFN 底部裸露散热焊盘（EPAD）下面忘了打散热过孔阵列，热量被导热率极差的 FR-4 树脂死死憋在顶层；第三，把机壳外的大气温度当成了密闭外壳内部的局部环境温度 $T_A$。在没有风扇的物联网硬件中，**PCB 本身就是唯一的散热器**，热预算必须像算欧姆定律一样逐段算清热阻网络。

---

## 1. 半导体热阻网络模型与 JEDEC 指标避坑（$\theta_{JA}$ vs $\Psi_{JT}$）

### 1.1 热欧姆定律与串并联热阻拆解

稳态导热在数学上与直流电阻电路严格同构：热耗散功率 $P$（单位 $\text{W}$）对应电流 $I$，两点间温差 $\Delta T$（单位 $^\circ\text{C}$ 或 $\text{K}$）对应电压差 $\Delta V$，**热阻 $\theta$（或 $R_{\text{th}}$，单位 $^\circ\text{C/W}$）**对应电阻 $R$。一段厚度（热流长度）为 $L$、垂直于热流横截面积为 $A$、材料导热系数为 $k$（单位 $\text{W/(m}\cdot\text{K)}$）的均匀介质导热热阻为：

$$\theta_{\text{cond}} = \frac{L}{k \cdot A}, \qquad \Delta T = P \cdot \theta_{\text{total}}$$

对比 PCB 上三种核心材料的导热系数 $k$，立刻就能看懂热量往哪儿跑：
- **电解铜箔（Cu）**：$k_{\text{Cu}} \approx \mathbf{385\text{--}398\text{ W/(m}\cdot\text{K)}}$（高速公路）；
- **锡银铜焊料（SAC305）**：$k_{\text{solder}} \approx \mathbf{50\text{--}58\text{ W/(m}\cdot\text{K)}}$；
- **标准 FR-4 环氧玻纤基材（垂直 $Z$ 轴）**：$k_{\text{FR4},z} \approx \mathbf{0.25\text{--}0.30\text{ W/(m}\cdot\text{K)}}$（比铜慢 **$1300$ 倍**以上的绝热泥潭！）；
- **静止空气**：$k_{\text{air}} \approx \mathbf{0.026\text{ W/(m}\cdot\text{K)}}$（一旦芯片与导热垫之间夹了气隙，热阻瞬间爆炸）。

对于底部带裸露焊盘（EPAD）的主流 QFN / DFN / PowerPAD 封装，$80\%\text{--}90\%$ 的热量向下经芯片背面流入 PCB：

```text
                    [ 封装顶部塑封壳 T_top ]
                              ▲  (仅 <10% 微弱热流向上自然对流)
                              │
                    ┌─────────┴─────────┐
                    │   硅片发热结 T_J   │  热功率 P (W)
                    └─────────┬─────────┘
                              │  1. 结到底部焊盘热阻 θ_JC,bot (如 3.5 °C/W)
                    ══════════╪══════════  芯片底部裸露金属盘 (EPAD)
                              │  2. 锡膏层热阻 θ_solder (如 0.6 °C/W, 忌大气泡空洞!)
   ═════[顶层散热铜皮]═════════╪═════════[顶层散热铜皮]═════
                     │   │   │   │   │     3. 散热过孔阵列并联热阻 θ_vias (生死瓶颈!)
   ═════[内层/底层大面积铺铜平面]╧════════[底层铺铜平面]═════
                              │  4. 铜皮横向扩散 + 自然对流与辐射 (或经导热硅胶垫 TIM 传至铝壳) θ_BA
                              ▼
                    [ 壳内局部环境空气 T_A ]
```

沿这条主散热通道串联相加，硅片真实结温 $T_J$ 为：

$$T_J = T_A + P \cdot \left(\theta_{JC,\text{bot}} + \theta_{\text{solder}} + \theta_{\text{vias}} + \theta_{BA}\right)$$

### 1.2 为什么绝不能直接套手册里的 $\theta_{JA}$，而测壳温必须用 $\Psi_{JT}$？

1. **$\theta_{JA}$ 的测试陷阱（JEDEC JESD51-7）**：芯片厂商标注的 $\theta_{JA} = 42\,^\circ\text{C/W}$，是在一块 **$76.2\text{ mm} \times 114.3\text{ mm}$**、内含两整层 $1\text{ oz}$ 无割裂纯铜平面的 **2s2p 标准大测试板**上、且四周无任何其他发热元件时测得的——其中超过 $75\%$ 的热阻其实是那块大测试板的 $\theta_{BA}$！一旦把同一颗芯片焊到一块只有拇指大（$20\text{ mm} \times 25\text{ mm}$）的紧凑 IoT 传感器板上，有效散热铜面积缩水 $10$ 倍，实板真实 $\theta_{JA,\text{eff}}$ 会飙升至 **$85\text{--}120\,^\circ\text{C/W}$**！
2. **用热像仪反推结温必须查 $\Psi_{JT}$ 而非 $\theta_{JC,\text{top}}$（JEDEC JESD51-12）**：
    调试样机时，工程师常拿热电偶或红外热像仪测芯片顶面黑塑封壳中心温度 $T_{\text{top}}$，然后错误地套用 $T_J = T_{\text{top}} + P \cdot \theta_{JC,\text{top}}$！错在哪里？$\theta_{JC,\text{top}}$ 是在把芯片底部死死绝热、强迫 **100% 功率 $P$ 全部从顶面硬挤出去**时测得的（对薄 QFN 常高达 $35\text{--}50\,^\circ\text{C/W}$）；而真实装板时 $90\%$ 的功率都从底下跑了，真正流经顶面塑封层的功率不到 $0.1\, P$！如果错乘整个 $P \cdot \theta_{JC,\text{top}}$，算出来的结温会比真实值虚高 $40\,^\circ\text{C}$ 以上。
    **正确公式**：JEDEC 专门定义了**结到顶面热特征参数 $\Psi_{JT}$**（对薄塑封 QFN/BGA 通常仅 **$0.3\text{--}2.5\,^\circ\text{C/W}$**），真实结温反推式为：

    $$T_J = T_{\text{top}} + P \cdot \Psi_{JT}$$

---

## 2. 散热过孔阵列并联热阻与铺铜面积不跳步手算

### 2.1 单颗空心电镀过孔 vs $4\times 4$ 阵列热阻精确手算

设四层 FR-4 板总厚 $L_{\text{via}} = 1.60\text{ mm}$，QFN 底部 EPAD 尺寸为 $3.5\text{ mm} \times 3.5\text{ mm}$（面积 $A_{\text{pad}} = 12.25\text{ mm}^2$）。我们在 EPAD 内打成品孔径 $D = 0.30\text{ mm}$（外半径 $r_o = 0.150\text{ mm}$）、孔壁平均镀铜厚度 $t_p = 25\,\mu\text{m} = 0.025\text{ mm}$（内孔半径 $r_i = r_o - t_p = 0.125\text{ mm}$）的普通空心通孔（不塞导热银浆，孔心为空气绝热），取铜导热系数 $k_{\text{Cu}} = 385\text{ W/(m}\cdot\text{K)}$，FR-4 垂直导热系数 $k_{\text{FR4},z} = 0.30\text{ W/(m}\cdot\text{K)}$：

1. **如果不打任何散热过孔（纯靠 EPAD 下方 FR-4 硬扛纵向导热）**：

    $$\theta_{\text{FR4,no-via}} = \frac{L_{\text{via}}}{k_{\text{FR4},z} \cdot A_{\text{pad}}} = \frac{1.60\times 10^{-3}\text{ m}}{0.30\text{ W/(m}\cdot\text{K)} \times 12.25\times 10^{-6}\text{ m}^2} = \mathbf{435.4\,^\circ\text{C/W}}$$

    高达 $435\,^\circ\text{C/W}$ 的纵向热墙相当于把底层和内层大铜皮完全废掉，热量根本下不去！
2. **计算单颗 $0.30\text{ mm}$ 镀铜过孔的铜环横截面积 $A_{\text{Cu,1}}$ 与单孔热阻 $\theta_{\text{via,1}}$**：
    - 圆环铜截面积：$A_{\text{Cu,1}} = \pi \left(r_o^2 - r_i^2\right) = 3.1416 \times \left(0.150^2 - 0.125^2\right) = 3.1416 \times (0.0225 - 0.015625) = \mathbf{0.02160\text{ mm}^2} = 2.160\times 10^{-8}\text{ m}^2$；
    - 单颗过孔纵向导热热阻：

        $$\theta_{\text{via,1}} = \frac{L_{\text{via}}}{k_{\text{Cu}} \cdot A_{\text{Cu,1}}} = \frac{1.60\times 10^{-3}}{385 \times 2.160\times 10^{-8}} = \frac{1.60\times 10^{-3}}{8.316\times 10^{-6}} = \mathbf{192.4\,^\circ\text{C/W}}$$

        注意这个极有启发性的数字：**区区一颗直径 $0.3\text{ mm}$ 的空心薄铜管（$192.4\,^\circ\text{C/W}$），其导热能力就已经顶得上两整块 $3.5\text{ mm}\times 3.5\text{ mm}$ 实心 FR-4（$435.4\,^\circ\text{C/W}$）！** 但如果只偷懒打 $1\text{--}2$ 颗过孔，$100\text{--}192\,^\circ\text{C/W}$ 的热阻对于 $1.5\text{ W}$ 芯片仍然会造成超百摄氏度的温升。
3. **在 $3.5\text{ mm} \times 3.5\text{ mm}$ EPAD 内排布 $4 \times 4 = 16$ 颗（间距 $0.85\text{ mm}$）散热过孔阵列**：
    - $16$ 颗过孔并联热阻：$\theta_{\text{vias,16}} = \frac{192.4\,^\circ\text{C/W}}{16} = \mathbf{12.03\,^\circ\text{C/W}}$；
    - 再与残余 FR-4（约 $440\,^\circ\text{C/W}$）并联，总纵向穿板热阻骤降至 **$\theta_{z,\text{total}} \approx 11.7\,^\circ\text{C/W}$**——相比无过孔方案砍掉了 **$97.3\%$**！

### 2.2 整机完整热账单核算（自然对流铜面积 vs 导热垫贴壳）

继续完成文章开头那颗 $P = 1.50\text{ W}$ LDO（或蜂窝射频 PA / 边缘 SoC，$\theta_{JC,\text{bot}} = 3.5\,^\circ\text{C/W}$，锡膏层 $\theta_{\text{solder}} = 0.7\,^\circ\text{C/W}$，$16$ 孔阵列直通底层与 L2 内层地平面 $\theta_{\text{vias}} = 11.7\,^\circ\text{C/W}$）在户外密闭盒子里的生死核算：

在无风静止空气中，PCB 表面的自然对流加红外热辐射综合换热系数约为 $h_{\text{total}} \approx 10\text{--}12\text{ W/(m}^2\cdot\text{K)}$。若一块双面均铺满铜的小板有效参与换热的单侧面积为 $A_{\text{eff}} = 30\text{ mm} \times 40\text{ mm} = 12\text{ cm}^2 = 1.2\times 10^{-3}\text{ m}^2$（正反两面总散热面积 $2 A_{\text{eff}} = 2.4\times 10^{-3}\text{ m}^2$，取平均换热系数 $11\text{ W/(m}^2\cdot\text{K)}$），则板面到盒内空气的对流辐射热阻为：

$$\theta_{BA,\text{air}} \approx \frac{1}{h_{\text{total}} \cdot (2 A_{\text{eff}})} = \frac{1}{11 \times 2.4\times 10^{-3}} = \mathbf{37.9\,^\circ\text{C/W}}$$

假设户外大气 $45\,^\circ\text{C}$ 叠加密闭塑料盒内整机总功耗闷热温升与日照后，**盒内局部空气温度已升至 $T_{A,\text{box}} = 65\,^\circ\text{C}$**：
- **纯靠盒内空气自然对流**：总热阻 $\theta_{JA,\text{real}} = 3.5 + 0.7 + 11.7 + 37.9 = \mathbf{53.8\,^\circ\text{C/W}}$，结温 $T_J = 65 + 1.50 \times 53.8 = \mathbf{145.7\,^\circ\text{C}} > 125\,^\circ\text{C}$（结温超标，长期服役寿命暴跌，见 [元器件降额使用与可靠性提升](derating-component-reliability.md)）！
- **工程根治一（源头砍功耗）**：把效率仅 $3.3/5.0 = 66\%$ 的 LDO 换为效率 $\eta = 92\%$ 的同步 Buck 降压芯片（输出功率 $3.3\times 0.88 = 2.90\text{ W}$，芯片自身发热骤降至 $P_{\text{Buck}} = 2.90 \times \left(\frac{1}{0.92} - 1\right) = \mathbf{0.25\text{ W}}$），结温瞬间降回 $65 + 0.25 \times 53.8 = \mathbf{78.5\,^\circ\text{C}}$！
- **工程根治二（若发热源是不可替代的 $1.5\text{ W}$ 射频 PA 或边缘 NPU，加导热硅胶垫 TIM 贴压铸铝外壳）**：在 PCB 底层过孔阵正下方贴一块厚 $1.0\text{ mm}$、面积 $10\text{ mm}\times 10\text{ mm}$（$10^{-4}\text{ m}^2$）、导热系数 $k_{\text{TIM}} = 3.0\text{ W/(m}\cdot\text{K)}$ 的柔性导热垫直抵铝壳内壁（压铸铝壳外表面积大，壳到大气热阻仅 $\sim 4.5\,^\circ\text{C/W}$）：

    $$\theta_{\text{TIM}} = \frac{1.0\times 10^{-3}}{3.0 \times 10^{-4}} = \mathbf{3.33\,^\circ\text{C/W}}$$

    此时主散热路径不走盒内闷热空气，直接经“结($3.5$) → 锡($0.7$) → 16 过孔($11.7$) → 导热垫($3.3$) → 铝壳到 $45\,^\circ\text{C}$ 室外环境($4.5$ + 日照壳温升 $10\,^\circ\text{C}$)”泻出，总热阻压至 **$23.7\,^\circ\text{C/W}$**，真实结温稳稳锁在 $55 + 1.50 \times 23.7 = \mathbf{90.6\,^\circ\text{C}} \ll 125\,^\circ\text{C}$！

---

## 3. 真实失效边界与工程代价

1. **铜皮横向扩散的“边际收益递减半径（Fin Characteristic Length）”**：
    由于 $1\text{ oz}$ 铜箔厚度仅 $35\,\mu\text{m}$，热量沿铜皮横向向外扩散时面临显著的平面内热阻。按一维肋片导热方程，铜皮横向温度衰减特征长度约为 $L_c = \sqrt{\frac{k_{\text{Cu}} \cdot t_{\text{Cu}}}{h_{\text{total}}}} \approx \sqrt{\frac{385 \times 3.5\times 10^{-5}}{11}} \approx \mathbf{35\text{ mm}}$。这意味着：**距离发热芯片中心超过 $35\text{--}45\text{ mm}$ 以外的远端铜皮几乎处于室温，对帮该芯片降温的边际贡献趋近于零！** 想进一步提升铜皮扩散半径，将外层与内层地平面从 $1\text{ oz}$ 加厚至 **$2\text{ oz}$（$70\,\mu\text{m}$）**比一味拉长细窄板边有效得多。
2. **户外深色外壳的太阳辐射热负荷（Solar Loading）盲区**：
    暴露在夏日正午阳光下的户外农业/电力 IoT 终端，地表太阳辐照度高达 $800\text{--}1000\text{ W/m}^2$！黑色吸光 PC/ABS 或阳极氧化黑铝外壳的太阳吸收率高达 $0.85\text{--}0.92$，一巴掌大（投影 $10\text{ cm}\times 10\text{ cm} = 0.01\text{ m}^2$）的顶盖凭空多吃进 **$7\text{--}9\text{ W}$** 的太阳辐射热功率——比整块电路板自身功耗还大五倍，直接把空载壳温晒到 $70\text{--}80\,^\circ\text{C}$！**零功耗降温手段**：户外直晒设备外壳一律改为**纯白/浅灰高反射涂装（吸收率降至 $0.20\text{--}0.30$）或加装双层百叶遮阳罩（Stevenson Screen）**，可直接白捡 $15\text{--}22\,^\circ\text{C}$ 的结温裕量。
3. **发热大户紧挨锂电池引发的 SEI 膜热失控与寿命雪崩**：
    液态锂离子/锂聚合物软包电池长期工作温度超过 **$45\text{--}55\,^\circ\text{C}$** 时，负极固体电解质界面膜（SEI）副反应产气鼓包速率呈指数级恶化，超过 **$60\,^\circ\text{C}$** 充电极易触发BMS NTC 保护停充甚至安全风险。**版图铁律**：严禁把锂电池贴在 PMIC、Buck 电感或蜂窝 PA 正背面的散热铜区上；散热铜平面与锂电池投影区之间必须留出热隔离缺口（不切断信号参考回流的前提下分段铺电源散热岛），并将监测电池温度的 NTC 热敏电阻紧贴电芯而非靠近发热芯片。
4. **红外热像仪直拍亮金属焊盘的发射率（Emissivity）假低温**：
    裸露沉金（ENIG）焊盘、亮锡焊点与金属屏蔽罩表面的红外发射率极低（$\varepsilon \approx 0.06\text{--}0.15$），拿默认设为 $\varepsilon = 0.95$ 的红外热像仪直拍一个真实 $115\,^\circ\text{C}$ 的金属屏蔽罩，屏幕上只会反射出天花板的室温 $28\,^\circ\text{C}$！实测验证时，必须在被测金属面贴一小块**黑色电工胶带（或喷涂可擦洗哑光黑显像漆，$\varepsilon \approx 0.95$）**，或用细线径（AWG 36/40）K 型热电偶点胶紧贴测量（避免粗铜热电偶丝本身把芯片热量导走造成读数偏低）。

---

## 参考文献

[1] JEDEC Standard JESD51-2A, *Integrated Circuits Thermal Test Method Environmental Conditions — Natural Convection (Still Air)*, JEDEC Solid State Technology Association, Jan. 2008.
[2] JEDEC Standard JESD51-7, *High Effective Thermal Conductivity Test Board for Leaded Surface Mount Packages*, JEDEC, Feb. 1999.
[3] JEDEC Standard JESD51-12, *Guidelines for Reporting and Using Electronic Package Thermal Information*, JEDEC, May 2005.
[4] Texas Instruments, *Semiconductor and IC Package Thermal Metrics*, Application Report SPRA953C, Apr. 2016.
[5] Texas Instruments, *AN-2020 Thermal Design By Insight, Not Hindsight*, Application Report SNVA419C, Apr. 2013.
[6] IPC-7093A, *Design and Assembly Process Implementation for Bottom Termination Components (BTC)*, IPC, Nov. 2020.
[7] IPC-2152, *Standard for Determining Current Carrying Capacity in Printed Board Design*, IPC, Aug. 2009.
