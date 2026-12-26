---
schema_version: '1.0'
id: smt-through-hole-assembly
title: SMT与通孔装配工艺在IoT硬件中的选择
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 16
prerequisites:
  - pcb-dfm-design-for-manufacturing
  - prototype-to-production-checklist
tags:
  - SMT
  - 通孔
  - DFM
  - 装配工艺
  - 回流焊
  - IoT硬件
  - 可制造性
---
# SMT与通孔装配工艺在IoT硬件中的选择

IoT 硬件电路板极少是纯粹的单一工艺产物：一颗采用 $0.4\text{ mm}$ 引脚间距 QFN 封装的无线 SoC 与 `0402` 射频匹配阻容，只能通过表面贴装技术（Surface Mount Technology, SMT）焊接在 PCB 表层焊盘上；而同一块板边缘承受野外电缆反复拔插和工程机械振动的 M12 工业连接器、$5\text{ mm}$ 间距螺钉接线端子以及大容量铝电解电容，一旦改用纯表贴焊盘，往往在现场几次侧向拉扯后就会连同 PCB 铜箔一起从基材上撕裂剥离，必须依赖通孔插装技术（Through-Hole Technology, THT）提供穿透板厚的机械锚固。

在原理图选型与 PCB 布局阶段决定每个器件采用 SMT、传统 THT 还是通孔回流（Pin-in-Paste / THR），直接决定了射频电路的高频寄生参数、钢网开口良率、回流与波峰工序次数，以及从 10 片手焊样板过渡到 10,000 片代工量产时的单板组装成本。

---

## 1. 机械锚固、热阻与高频寄生参数的物理差异

SMT 与 THT 的根本分界不在于“新旧程度”，而在于焊点连接界面的力学、热学与电磁寄生特性。

```
【SMT 表贴焊点】                         【THT 镀通孔焊点】
      ┌───────────┐                             ┌───────────┐
      │  元件本体  │                             │  元件本体  │
   ┌──┴─┐       ┌─┴──┐                          └──┬─────┬──┘
 ══╪════╪══   ══╪════╪══  ◄─ 仅靠约 35um 铜箔     ══╪═╗ ╔═╪══  ◄─ 顶层焊环
 ─────────────────────────   与树脂剥离强度承受应力  ───║─║─║─║───
   FR-4 玻璃纤维环氧基材 (1.6 mm)                     ║ ║ ║ ║  ◄─ 孔壁镀铜桶身锡柱锚固
 ─────────────────────────                        ───║─║─║─║───
                                                   ══╩═╝ ╚═╩══  ◄─ 底层焊点弯月面
```

### 1.1 力学剥离强度 vs 穿透剪切锚固

- **SMT 焊盘的薄弱面不在焊锡本身，而在铜箔与 FR-4 基材的粘接层**：标准 $1\text{ oz}$（厚度 $35\,\mu\text{m}$）电解铜箔在室温下与 FR-4 环氧基材的剥离强度（Peel Strength）约为 $1.0\sim 1.4\text{ N/mm}$。一个焊盘尺寸为 $1.0\text{ mm} \times 1.5\text{ mm}$ 的表贴 Micro-USB 或传感器插座，单个焊盘抗法向掀起的极限拉力仅约 $10\sim 15\text{ N}$；遇到斜向撬动弯矩时，极易发生“焊盘连根掀起（Pad Cratering / Pad Lift）”。
- **THT 镀通孔（Plated Through-Hole, PTH）的桶壁锚固**：元件引脚穿过直径 $0.8\sim 1.2\text{ mm}$ 的镀铜孔并被熔融焊锡完全填充后，任何拉拔力或侧向剪力都必须克服整个 $1.6\text{ mm}$ 板厚玻璃纤维孔壁的机械锁死与锡柱抗剪强度，单引脚抗拔力通常超过 $80\sim 150\text{ N}$，高出表贴焊盘一个数量级。

### 1.2 引脚寄生电感对 $2.4\text{ GHz}$ 射频与高速去耦的限制

在直流或工频控制下，几毫米长的金属引脚可视为理想导线；但在 Sub-GHz 与 $2.4\text{ GHz}$（BLE / Wi-Fi / Zigbee）射频前端以及高速数字电源网络（PDN）中，直导线的自感经验公式为：

$$
L_{\text{lead}} \approx 0.2 \, l \left[ \ln\left(\frac{4 l}{d}\right) - 0.75 \right] \quad (\text{单位：nH，其中 } l \text{ 为引脚长 mm，} d \text{ 为线径 mm})
$$

对于线径 $d = 0.5\text{ mm}$ 的 THT 引脚，每毫米引脚长度约引入 **$0.7\sim 0.9\text{ nH}$** 的串联等效电感（ESL）。一颗电容在角频率 $\omega = 2\pi f$ 下的总复阻抗为：

$$
Z(f) = \text{ESR} + j \left( 2\pi f L_{\text{ESL}} - \frac{1}{2\pi f C} \right)
$$

当工作频率超过自谐振频率 $f_{\text{SRF}} = \frac{1}{2\pi\sqrt{L_{\text{ESL}} C}}$ 后，电容器彻底丧失容性旁路作用，蜕变为高阻抗电感。这就是为什么无线模组的电源去耦和 $\pi$ 型巴伦匹配网络**绝对禁止使用任何通孔阻容元件**，且普遍指定 `0402`（英制，公制 `1005`，$1.0\times 0.5\text{ mm}$，$L_{\text{ESL}} \approx 0.35\sim 0.45\text{ nH}$）甚至 `0201` 封装。

### 1.3 SMT 与 THT 工程选型对照

| 评估维度 | SMT 表面贴装 | THT 通孔插装 | IoT 硬件工程选型边界 |
| :--- | :--- | :--- | :--- |
| **封装密度与双面布板** | 极高，支持正反双面高密度贴装 | 低，引脚穿透全板阻塞内层走线与背面空间 | 穿戴设备、无线传感器节点主控与阻容 100% 选 SMT |
| **射频与信号完整性** | 优异（`0402` ESL $\approx 0.4\text{ nH}$） | 差（双引脚 ESL 常达 $6\sim 12\text{ nH}$） | $>50\text{ MHz}$ 时钟、晶振负载电容、RF 匹配必须用 SMT |
| **抗插拔与抗冲击振动** | 弱（受限于铜箔与基材剥离强度） | 极强（PTH 锡柱全板厚机械锚固） | 外部线缆接口、工业继电器、重型变压器优先选 THT 或带通孔定位柱的混合连接器 |
| **连续大电流承载** | 受表层铜厚与散热过孔限制（通常 $<10\sim 15\text{ A}$） | 粗铜脚可直连双面厚铜或汇流排（可达 $30\sim 60\text{ A}$） | 交流市电输入端子、大功率电机驱动母线电容常用 THT |
| **量产工序单价** | 极低（高速贴片机每秒贴放 $5\sim 20$ 点，约 $0.006\sim 0.015$ 元/焊点） | 较高（人工插件或异形插件 + 选择性波峰焊，约 $0.08\sim 0.25$ 元/引脚） | 每增加 1 个 THT 器件都可能迫使整板增加一道波峰焊或手焊工序 |

---

## 2. SMT 核心制程链路与 IPC 钢网/回流焊规范

标准单面或双面 SMT 产线包含四个串联控制环节：**钢网焊膏印刷（Stencil Printing） → 视觉对位贴片（Pick-and-Place） → 多温区对流回流焊（Reflow Soldering） → 自动光学/X 射线检测（AOI / AXI）**。其中超过 $60\%$ 的焊接缺陷（桥连、少锡、立碑、空洞）源自焊膏印刷与回流温度曲线失配。

### 2.1 钢网开口面积比（IPC-7525C）与 QFN 散热盘网格化

激光切割不锈钢钢网（厚度 $T$ 通常为 $0.10\sim 0.15\text{ mm}$）在刮刀压力下将锡膏（金属锡粉颗粒 + 助焊剂载体）填入开口，脱模瞬间锡膏必须克服开口四壁的摩擦粘附力而完整转移到 PCB 铜焊盘上。

根据 **IPC-7525C** 钢网设计规范，定义矩形开口的**宽厚比（Aspect Ratio）**与**面积比（Area Ratio, $\text{AR}$）**：

$$
\text{Aspect Ratio} = \frac{W}{T}, \qquad \text{AR} = \frac{\text{焊盘贴附面积}}{\text{钢网孔壁侧面积}} = \frac{W \cdot L}{2(W + L) T}
$$

其中 $W$ 为开口短边宽度，$L$ 为开口长边长度，$T$ 为钢网厚度。IPC-7525C 给出确保锡膏转移效率（Transfer Efficiency）$\ge 75\%$ 的硬门限：

$$
\text{AR} > 0.66 \quad (\text{且对于细间距引脚 } \text{Aspect Ratio} > 1.5)
$$

此外，QFN（如 nRF52840 aQFN / QFN-48、CC1310 RGZ）底部都有一块大面积裸露接地散热焊盘（Exposed Thermal Pad）。若钢网按 $1:1$ 整块镂空开窗，回流时过量锡膏会将轻巧的 QFN 芯片“顶浮”起来导致周边信号引脚全部虚焊开路，且助焊剂挥发气体无法排出会形成巨大气泡。**工程铁律是将 QFN 中心散热焊盘分割为“田”字或“九宫格”小窗，总开孔面积压缩至铜盘面积的 $50\%\sim 70\%$**，留出十字排气通道。

### 2.2 无铅 SAC305 回流焊四温区热力学机制

主流 RoHS 无铅焊膏采用 **SAC305** 合金（$96.5\%\text{ Sn} / 3.0\%\text{ Ag} / 0.5\%\text{ Cu}$，共晶熔点/液相线 $T_L = 217\,^\circ\text{C}$）。依据 **IPC/JEDEC J-STD-020E**，PCB 板面实测热电偶必须满足四段温控约束：

```
板面温度 (°C)
 260 ┤                          ╭───╮  ◄─ 3. 回流峰值区: 235~250°C (不得超器件耐温上限)
 217 ┤- - - - - - - - - - - - - ╱- -╲ - - 液相线 217°C (TAL = 30~60 s, 形成 Cu6Sn5 IMC)
 200 ┤                   ╭─────╯     ╲
 150 ┤            ╭──────╯            ╲  ◄─ 4. 冷却区: 降温斜率 -1.5 ~ -4.0 °C/s
     ┤         ╱──╯  2. 恒温浸润区      ╲
     ┤      ╱──╯     150~200°C, 60~120s  ╲
  25 ┼─────╯──────────────────────────────╲────────► 时间 (s)
        1. 预热升温区 (1.0 ~ 3.0 °C/s)
```

1. **预热升温区（室温 $\to 150\,^\circ\text{C}$，斜率 $1.0\sim 3.0\,^\circ\text{C/s}$）**：让助焊剂溶剂平缓挥发。升温若超过 $3.5\,^\circ\text{C/s}$，内部溶剂沸腾飞溅会炸出游离锡珠（Solder Balls），并导致 MLCC 多层陶瓷电容因热膨胀应力开裂。
2. **恒温浸润区（Soak Zone，$150\sim 200\,^\circ\text{C}$，持续 $60\sim 120\text{ s}$）**：一方面激活松香/有机酸助焊剂清除焊盘和引脚表面氧化膜；另一方面消除大热容器件（屏蔽罩、大电感）与微小 `0402` 阻容之间的板面温差 $\Delta T$。
3. **回流区（Reflow Zone，液相线 $217\,^\circ\text{C}$ 以上时间 $\text{TAL} = 30\sim 60\text{ s}$，峰值 $235\sim 250\,^\circ\text{C}$）**：焊锡完全熔融润湿铜面，反应生成厚度 $1\sim 3\,\mu\text{m}$ 的 $\text{Cu}_6\text{Sn}_5$ 金属间化合物（IMC）冶金结合层。峰值温度不足或 $\text{TAL} < 30\text{ s}$ 会产生冷焊/虚焊；$\text{TAL} > 90\text{ s}$ 则导致脆性 IMC 层过厚，跌落冲击时极易脆断，同时可能热损伤驻极体麦克风、温湿度感湿高分子膜（如 SHT4x 回流后需水合恢复）或纽扣电池座塑胶。
4. **冷却区（斜率 $-1.5\sim -4.0\,^\circ\text{C/s}$）**：较快且受控的凝固速率可细化焊点晶粒，提高抗热疲劳寿命。

### 2.3 立碑缺陷（Tombstoning）的力矩平衡本质

`0402` / `0201` 两端片式阻容最典型的失效是**立碑（曼哈顿效应）**：元件一端脱离焊盘高高翘起。其物理根源是两端锡膏不同时熔化引起表面张力力矩失衡：

- 当右端焊盘直接连在大面积铺地铜皮上（散热极快），而左端焊盘只连一根细信号线（升温极快）时，左端锡膏提前跨越 $217\,^\circ\text{C}$ 熔化；
- 左端液态焊锡爬升到元件端电极立面上，向下的表面张力分力对元件左底边支点产生顺时针翻转力矩 $M_{\text{lift}} = \gamma_{\text{LV}} W_{\text{comp}} h_{\text{comp}} \cos\theta$；而此时右端锡膏尚未熔化，毫无润湿拉拽力矩，仅靠微克级的元件自重力矩 $m g (L_{\text{comp}}/2)$ 根本无法抗衡表面张力，元件瞬间竖立断路。
- **DFM 根治措施**：两端焊盘尺寸与出线宽度必须严格对称；任何连接到大面积 GND 铜皮的 `0402`/`0603` 焊盘，**必须通过十字花焊盘（Thermal Relief Spoke，线宽 $0.20\sim 0.30\text{ mm}$）隔离热扩散**，严禁全铜直连（Direct Flood）。

---

## 3. 混合装配工艺路线与通孔回流（THR / Pin-in-Paste）

当一块 IoT 主板同时包含双面 SMT 元件与若干 THT 连接器时，生产工序必须遵循**“热容与耐温从高到低、先表贴后通孔”**的顺序：

1. **常规混合路线（SMT 回流 + 选择性波峰焊 / 治具波峰焊）**：
    - 先印刷 A 面（必要时含 B 面）SMT 焊膏并完成回流焊；
    - 插入 THT 元件；若 B 面已有回流焊好的 SMT 阻容，不能直接整板裸过 $255\,^\circ\text{C}$ 锡炉波峰，必须制作合成石**过炉托盘治具（Selective Wave Pallet）**遮蔽所有 B 面 SMT 器件、仅露出 THT 焊盘窗口，或使用数控喷嘴**选择性波峰焊（Selective Soldering）**逐点焊接。
2. **通孔回流工艺（Pin-in-Paste, PiP / Through-Hole Reflow, THR）**：
    - 若板上仅有 1～2 个对外连接器（如 Type-C 带通孔插脚或板端排母），单独开波峰焊治具成本高、节拍慢。
    - 改选耐 $260\,^\circ\text{C}$ 高温液晶高分子（LCP）或 PA9T 塑胶材质的 **THR 专用连接器**（绝对不能用普通耐温仅 $105\,^\circ\text{C}$ 的 PVC/PBT 接插件，否则进回流炉即熔化变形！）；在 SMT 印刷工序直接通过钢网扩孔向镀通孔内超量挤入锡膏，随后插上 THR 连接器，与全板 SMT 元件**一次进回流炉同步完成焊接**，彻底砍掉波峰焊与手焊后焊工序。

---

## 4. 最小手算算例：射频寄生阻抗、钢网面积比与量产成本拐点

### 4.1 算例一：$2.4\text{ GHz}$ 下 THT 瓷片电容 vs `0402` MLCC 去耦阻抗对比

设我们需要在 $2.40\text{ GHz}$ 蓝牙芯片电源脚旁放置一颗 $C = 100\text{ pF}$ 的高频退耦电容：

- **方案 1（THT 径向引线瓷片电容）**：两根引脚残余总长 $2 \times 5\text{ mm} = 10\text{ mm}$，总等效串联电感 $L_{\text{THT}} \approx 8.0\text{ nH}$，$\text{ESR} \approx 0.15\,\Omega$。
    1. 自谐振频率：

        $$f_{\text{SRF,THT}} = \frac{1}{2\pi\sqrt{8.0\times 10^{-9} \times 100\times 10^{-12}}} = 177.9\text{ MHz}$$

    2. 在 $f = 2.40\text{ GHz}$ 下的电抗分量：

        $$X_L = 2\pi (2.40\times 10^9)(8.0\times 10^{-9}) = +120.64\,\Omega, \quad X_C = -\frac{1}{2\pi (2.40\times 10^9)(100\times 10^{-12})} = -0.66\,\Omega$$

    3. 总阻抗模值：$\lvert Z_{\text{THT}}(2.4\text{ GHz}) \rvert \approx 120.0\,\Omega$ —— **不仅毫无旁路滤波效果，反而相当于开路电感**。

- **方案 2（`0402` 表贴 C0G MLCC）**：封装加紧贴过孔总回路电感 $L_{0402} \approx 0.40\text{ nH}$，$\text{ESR} \approx 0.08\,\Omega$。
    1. 在 $f = 2.40\text{ GHz}$ 下：$X_L = 2\pi (2.40\times 10^9)(0.40\times 10^{-9}) = +6.03\,\Omega$，$\lvert Z_{0402} \rvert \approx 5.37\,\Omega$，阻抗降低至 THT 方案的 **$1/22$**；若进一步按谐振点选 `0402` $C = 12\text{ pF}$（$f_{\text{SRF}} = \frac{1}{2\pi\sqrt{0.40\text{ nH}\times 12\text{ pF}}} = 2.29\text{ GHz}$），在 $2.40\text{ GHz}$ 处的总阻抗直接压低至 **$< 0.6\,\Omega$**。

### 4.2 算例二：$0.4\text{ mm}$ 间距 QFN 钢网厚度面积比校验

某低功耗蓝牙 SoC 采用 $0.40\text{ mm}$ 引脚间距 QFN 封装，钢网引脚开孔宽度 $W = 0.20\text{ mm}$、长度 $L = 0.60\text{ mm}$。

1. 若为照顾板上大电感而统一采用 **$T_1 = 0.13\text{ mm}$** 厚钢网：

    $$\text{AR}_1 = \frac{0.20 \times 0.60}{2 \times (0.20 + 0.60) \times 0.13} = \frac{0.12}{0.208} = 0.577 < 0.66 \quad (\text{不合格！脱模堵塞少锡})$$

2. 改用 **$T_2 = 0.10\text{ mm}$** 激光电抛光纳米钢网：

    $$\text{AR}_2 = \frac{0.20 \times 0.60}{2 \times (0.20 + 0.60) \times 0.10} = \frac{0.12}{0.160} = 0.750 > 0.66 \quad (\text{合格，且 }\frac{W}{T_2} = 2.0 > 1.5)$$

### 4.3 算例三：手工焊接 vs EMS 代工 SMT+后焊的批量盈亏平衡点

设一块工业传感器节点板包含 $120$ 个 SMT 焊点（约 $50$ 颗阻容 IC）和 $6$ 个 THT 接线端子引脚：

- **方案 A（工程师/技工手工台焊 + 热风台）**：无开机工程费（$\text{NRE}_A = 0$ 元），熟练人员单板平均耗时 $35\text{ min}$（含锡膏点涂、镊子摆件、热板回流、显微镜补焊与 THT 手焊），按综合工时与返修损耗折算单板组装成本 $c_A = 45.0$ 元/片。
- **方案 B（PCBA 贴片厂自动化代工）**：激光钢网与贴片机编程开机一次性工程费 $\text{NRE}_B = 600$ 元；SMT 焊点费 $120 \times 0.012 = 1.44$ 元/片，6 个 THT 焊点后焊费 $6 \times 0.18 = 1.08$ 元/片，AOI 检测分摊 $0.48$ 元/片，合计单板变动加工费 $c_B = 3.00$ 元/片。

令两者总成本相等求批量拐点 $N^*$：

$$
0 + 45.0 \, N^* = 600 + 3.00 \, N^* \implies N^* = \frac{600}{42.0} \approx 14.3\text{ 片}
$$

即只要单次打样/试产数量达到 **$15$ 片及以上**，委托快板 SMT 贴片厂不仅总花费更低，而且彻底消除了手工热风枪局部过热吹坏 MEMS/QFN 芯片的隐性报废率。

---

## 5. PCB 可制造性（DFM）自检与失效边界

在向代工厂输出 Gerber、钻孔文件、BOM 与坐标文件（Pick-and-Place Centroid CSV）前，须逐项核查以下工艺边界：

1. **光学基准点（Fiducial Marks）缺失**：自动贴片机不能靠板框机械边缘对位（铣边公差达 $\pm 0.15\text{ mm}$）。必须在 PCB 对角边缘至少布置 **3 个防呆不对称的全局光学基准点**（直径 $1.0\text{ mm}$ 裸铜实心圆，外围半径 $2.0\text{ mm}$ 内严格禁止阻焊绿油和任何走线/丝印）；若有 $0.4\text{ mm}$ 细间距 QFN/BGA，还需在芯片对角增设局部基准点。
2. **传送工艺边（Rail / Breakaway Tab）碰撞**：贴片机与回流炉导轨需要夹持 PCB 两侧各 $3.0\sim 5.0\text{ mm}$ 的板边。若 IoT 小板将贴片元件或天线馈点一直摆到距离板边 $< 3\text{ mm}$ 处，必须做拼板（Panelization）并外加 $5\text{ mm}$ 邮票孔/V-Cut 工艺边，否则轨道夹爪会直接撞飞边沿器件。
3. **盘中孔（Via-in-Pad）偷锡虚焊**：在 `0402` 焊盘或 QFN 周边引脚焊盘上直接打未塞孔的普通导通孔，回流时液态焊锡会顺着毛细作用全部漏进过孔孔洞里（Solder Wicking），造成表面焊点严重少锡开路。普通成本工艺下过孔必须移出焊盘外并加至少 $0.15\text{ mm}$ 阻焊桥（Solder Mask Dam）；高密度 BGA 必须盘中打孔时，须在制板说明中明确指定 **树脂塞孔加电镀盖帽（VIPPO, IPC-4761 Type VII）**。
4. **敏感传感器严禁水洗与超声波清洗**：MEMS 麦克风（带拾音孔）、气压计（如 BMP388/BME280 带腔体通气孔）和蜂鸣器在 SMT 回流或 THT 后焊之后，**严禁进入水洗机或超声波清洗槽**——清洗液渗入微腔会毁坏振膜，超声波高频空化共振会直接震碎 MEMS 硅悬臂梁，生产工艺卡上必须注明采用免洗焊膏（No-Clean Flux）或对带孔传感器做贴胶遮蔽/后装处理。

---

## 参考文献

1. IPC-7525C, *Stencil Design Guidelines*, Association Connecting Electronics Industries (IPC), 2021.
2. IPC/JEDEC J-STD-020E, *Moisture/Reflow Sensitivity Classification for Nonhermetic Surface Mount Devices*, 2014.
3. IPC-A-610H, *Acceptability of Electronic Assemblies* (Class 1, 2, and 3 Solder Joint & Voiding Criteria), 2020.
4. IPC-7351B, *Generic Requirements for Surface Mount Design and Land Pattern Standard*, 2010.
5. Ott, H. W., *Electromagnetic Compatibility Engineering*, John Wiley & Sons, 2009 (Chapter 5: Decoupling Capacitor ESL and Self-Resonant Frequency).
