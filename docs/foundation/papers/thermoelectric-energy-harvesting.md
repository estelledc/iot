---
schema_version: '1.0'
id: thermoelectric-energy-harvesting
title: 温差发电能量采集与IoT节点供电
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - energy-harvesting-iot
  - boost-converter-energy-harvesting
  - solar-energy-harvesting-mppt
tags:
  - 温差发电
  - TEG
  - 塞贝克
  - 能量采集
  - 冷启动
  - IoT供电
  - 热管理
---
# 温差发电能量采集与IoT节点供电

在无光照的地下蒸汽管廊、全封闭电机轴承座以及紧贴人体皮肤的可穿戴设备表面，只要热源与环境空气之间存在持续温度梯度，固态**热电发电机（Thermoelectric Generator, TEG）**就能利用塞贝克效应（Seebeck Effect）无运动部件、全天候安静输出直流电能 [1]。

然而温差发电也是实验室与工程现场落差最惨烈的领域之一：工程师看到管道外壁温度 $65^\circ\text{C}$、室温 $25^\circ\text{C}$，直接把 $\Delta T = 40\text{ K}$ 代入热电片手册算出能发 $200\text{ mW}$，装上板子后却发现连 $2\text{ mW}$ 都发不出来，甚至无法冷启动电源芯片。根本原因有二：一是**忽略了空气自然对流散热热阻构成的“热阻分压器”**，导致超过 $70\%$ 的温差掉在了散热器与空气的边界层上而非热电晶片两端；二是**误将光伏专用的 $80\%$ 开路电压 MPPT 配置直接套用到线性电阻源特性的 TEG（最佳工作点严格在 $50\%$ 开路电压）**，并低估了数十毫伏超低压启动门槛。本文建立**热路—电路全耦合传递方程**，推演最佳热阻匹配与电学阻抗匹配准则，并结合工业管道与人体手腕两个真实工况完成不跳步手算。

---

## 1. 塞贝克机电物理与热路—电路全耦合模型

### 1.1 热电偶串结构与优值系数 $ZT$

商用微型 TEG 由 $N$ 对（典型 $N = 71\text{--}254$ 对）重掺杂 P 型与 N 型碲化铋（$\text{Bi}_2\text{Te}_3$，室温附近性能最优的块体热电体系）晶粒在两片高导热氧化铝陶瓷基板之间呈现 **“热学并联、电学串联”** 排布：

```text
  T_source (热源, 如管道外壁 65 degC)
  ================ [ 导热垫 TIM: R_th,hot ] ================
  ---------------- [ 上氧化铝陶瓷基板 (T_h) ] ---------------
       |  P-Bi2Te3  |     |  N-Bi2Te3  |     |  P-Bi2Te3  |   <-- 热流 Q_dot 自上而下并联穿过 2N 根晶柱
       |  (空穴向冷端)|     |  (电子向冷端)|     |            |       电势差沿铜电极串联累加!
  -----+            +-----+            +-----+            +--
  ---------------- [ 下氧化铝陶瓷基板 (T_c) ] ---------------
  ================ [ 翅片散热器对流: R_th,sink ] ===========
  T_amb (环境空气 25 degC)
```

1. **塞贝克开路电势方程**：
    当上下陶瓷板内壁真正维持净温差 $\Delta T_{\text{TEG}} = T_h - T_c$ 时，$N$ 对热电偶串联产生的总开路电压 $V_{\text{OC}}$ 为：

    $$V_{\text{OC}} = N \left(\alpha_p - \alpha_n\right) \Delta T_{\text{TEG}} = S_{\text{mod}} \cdot \Delta T_{\text{TEG}}$$

    室温下商用 $\text{Bi}_2\text{Te}_3$ 的单对塞贝克系数 $\alpha_{pn} = \alpha_p - \alpha_n \approx 380\text{--}420\,\mu\text{V/K}$。例如一颗 $N = 127$ 对的标准微型模组，整片电压系数为 **$S_{\text{mod}} \approx 127 \times 0.40\text{ mV/K} = \mathbf{50.8\text{ mV/K}}$**（即每 $1\text{ K}$ 真实晶片温差仅产生约 $51\text{ mV}$ 开路电压！）。
2. **热电无量纲优值 $ZT$ 与卡诺效率上限**：
    材料将热流转化为电能的本征极限由无量纲优值 $ZT = \frac{\alpha^2 \sigma}{\kappa} T$ 决定（$\sigma$ 为电导率，$\kappa$ 为热导率；商用 $\text{Bi}_2\text{Te}_3$ 在 $300\text{ K}$ 下 $ZT \approx 0.8\text{--}1.0$）。受温差极小的卡诺热机效率 $\eta_{\text{Carnot}} = \frac{\Delta T_{\text{TEG}}}{T_h}$ 制约，在 $\Delta T_{\text{TEG}} = 10\text{ K}$、$T_h = 310\text{ K}$ 下，热转电理论最大转换效率 $\eta_{\text{TE,max}} = \frac{\Delta T_{\text{TEG}}}{T_h}\frac{\sqrt{1+ZT}-1}{\sqrt{1+ZT}+T_c/T_h}$ 仅为 **$0.55\%$ 左右**——绝大部分热流都作为傅里叶传导热直接穿片而过，但这在废热白拿的物联网供电场景中已足够驱动微功耗无线传感！

### 1.2 热阻分压方程与戴维南最大功率匹配（$k_{\text{FOCV}} = 0.50$！）

1. **热路分压铁律**：
    设热源与 TEG 热端接触界面热阻为 $R_{\theta,\text{hot}}$，TEG 自身热阻为 $R_{\theta,\text{TEG}}$，冷端散热器到环境空气的自然对流热阻为 $R_{\theta,\text{sink}}$（均以 $\text{K/W}$ 为单位）。在低转换效率近似（珀尔帖电热反作用修正 $<5\%$）下，真正落在 TEG 晶片两端的有效温差 $\Delta T_{\text{TEG}}$ 为：

    $$\Delta T_{\text{TEG}} = \left(T_{\text{source}} - T_{\text{amb}}\right) \cdot \frac{R_{\theta,\text{TEG}}}{R_{\theta,\text{hot}} + R_{\theta,\text{TEG}} + R_{\theta,\text{sink}}}$$

2. **电学戴维南线性等效与 $50\%$ 阻抗匹配定理**：
    不同于光伏电池的指数二极管特性，TEG 在固定 $\Delta T_{\text{TEG}}$ 下严格等效为**理想电压源 $V_{\text{OC}}$ 串联纯欧姆内阻 $R_{\text{TEG}}$**！当外接电源管理芯片呈现等效输入负载电阻 $R_{\text{in}}$ 时，输出电功率为：

    $$P_{\text{elec}}(R_{\text{in}}) = \left(\frac{V_{\text{OC}}}{R_{\text{TEG}} + R_{\text{in}}}\right)^2 R_{\text{in}}$$

    对 $R_{\text{in}}$ 求导令其为零，唯一极值点严格落在 **$R_{\text{in,opt}} = R_{\text{TEG}}$**（此时工作端电压 **$V_{\text{MPP}} = \frac{1}{2} V_{\text{OC}}$**，即 **$k_{\text{FOCV}} \equiv 0.50$**！），最大可提取电功率为：

    $$P_{\text{elec,max}} = \frac{V_{\text{OC}}^2}{4 R_{\text{TEG}}} = \frac{S_{\text{mod}}^2 \left(T_{\text{source}} - T_{\text{amb}}\right)^2}{4 R_{\text{TEG}}} \cdot \left(\frac{R_{\theta,\text{TEG}}}{R_{\theta,\text{ext}} + R_{\theta,\text{TEG}}}\right)^2$$

    式中 $R_{\theta,\text{ext}} = R_{\theta,\text{hot}} + R_{\theta,\text{sink}}$ 为外部寄生总热阻。由于对给定热电晶粒长宽比而言，晶柱做得越细高，热阻 $R_{\theta,\text{TEG}}$ 与电阻 $R_{\text{TEG}}$ 同步成正比增大（$R_{\text{TEG}} \propto R_{\theta,\text{TEG}}$），上式进一步导出**最佳器件选型热阻匹配定律**：**所选 TEG 芯片的热阻 $R_{\theta,\text{TEG}}$ 应当近似等于外部散热器总热阻 $R_{\theta,\text{ext}}$** [2]！这也是为什么自然风冷物联网节点绝不能买制冷用的低热阻大电流珀尔帖制冷片（$R_{\theta} \approx 1.2\text{ K/W}$），而必须选**高长径比、高热阻微型发电专用 TEG（$R_{\theta} \approx 8\text{--}25\text{ K/W}$）**！

---

## 2. 超低压冷启动拓扑对比：$20\text{ mV}$ 变压器谐振 vs $330\text{ mV}$ 纯电感 Boost

在微温差场景下，$V_{\text{OC}}$ 常仅有 $40\text{--}250\text{ mV}$，远低于常规硅增强型 CMOS 晶体管的开启阈值（$V_{\text{th}} \approx 0.5\text{--}0.7\text{ V}$）。工程上按可用最低温差分为两条硬件路线：

```text
(A) 极微温差路线 (Delta_T_TEG = 1 ~ 5 K, V_OC = 30 ~ 250 mV): ADI LTC3108 + 1:100 升压耦合变压器
TEG (+20mV~) ---+---[ N_p = 1 匝初级 ]     [ N_s = 100 匝次级 ]---+---> 内部电荷泵倍压整流 ---> V_AUX / V_STORE
                |          ||  磁芯互感耦合正反馈 ||               |
                +--- D [ 耗尽型 N-MOS (V_gs=0V 常通!) ] G <--------+ (无需任何预存电量即可在 20 mV 起振!)

(B) 中温差高效率路线 (Delta_T_TEG >= 8 K, V_OC >= 380 mV): ADI ADP5091 / TI BQ25570 (FOCV 设为 50%!)
TEG (+400mV~) -----> [ 单颗 22 uH 贴片电感 + 同步 Boost (FOCV = 0.50 * V_OC) ] ---> 效率高达 75%~85%!
```

| 维度 | `LTC3108` / `LTC3109`（变压器谐振路线）[3] | `ADP5091` / `BQ25570`（单电感 MPPT 路线）[4][5] |
| :--- | :--- | :--- |
| **冷启动最低输入电压** | **$20\text{ mV}$**（$1:100$ 匝比；`LTC3109` 支持 $\pm 30\text{ mV}$ 双极性温差反转！） | $330\text{--}380\text{ mV}$（冷启动后可维持至 $80\text{--}100\text{ mV}$） |
| **转换效率** | 偏低（$50\text{ mV}$ 输入约 **$30\%\text{--}40\%$**；输入 $>300\text{ mV}$ 反而跌至 $<20\%$） | **高（$0.4\text{--}1.5\text{ V}$ 区间达 $72\%\text{--}86\%$）** |
| **阻抗匹配能力** | 无动态 MPPT（等效输入内阻固定约 $2.5\text{--}5\,\Omega$） | **精确 $50\%$ 开路电压动态 FOCV 追踪** |
| **外围体积与成本** | 需定制高频耦合变压器（如 Coilcraft `LPR6235`，体积 $6\times 6\times 3.5\text{ mm}$） | 仅需单颗标准 `0806/1008` 功率电感 |

---

## 3. 最小可跟手算算例：工业热水管 vs 人体手腕真实净发电量对比

### 3.1 算例一：$65^\circ\text{C}$ 工业循环水管无线振动监测节点全链路核算

某化工厂循环水泵出口钢管壁温恒为 $T_{\text{source}} = 65.0^\circ\text{C}$，车间静止环境气温 $T_{\text{amb}} = 25.0^\circ\text{C}$（毛温差 $40.0\text{ K}$）。安装一颗高密度发电型微型 TEG（$N = 127$ 对，整片塞贝克系数 $S_{\text{mod}} = 50.8\text{ mV/K}$，晶片热阻 $R_{\theta,\text{TEG}} = 5.5\text{ K/W}$，电内阻 $R_{\text{TEG}} = 3.60\,\Omega$）：
- 弧形铜导热底座 + 导热硅胶垫总接触热阻：$R_{\theta,\text{hot}} = 0.7\text{ K/W}$；
- 顶部 $40\times 40\times 20\text{ mm}$ 黑色阳极氧化铝针状散热器在车间自然对流下的实测热阻：$R_{\theta,\text{sink}} = 7.8\text{ K/W}$。

**逐步手算真实入库功率（切勿跳过热阻分压！）**：
1. **第一步：计算晶片两端真实有效温差 $\Delta T_{\text{TEG}}$**：

    $$\Delta T_{\text{TEG}} = (65.0 - 25.0)\text{ K} \times \frac{5.5}{0.7 + 5.5 + 7.8} = 40.0\text{ K} \times \frac{5.5}{14.0} = \mathbf{15.71\text{ K}}$$

    （看！高达 $24.29\text{ K}$ 的温差全部耗散在空气对流散热器与接触界面上，晶片实际只拿到 $39.3\%$ 的温差！）
2. **第二步：计算开路电压、最佳匹配电压与最大输出电功率**：

    $$V_{\text{OC}} = 50.8\text{ mV/K} \times 15.71\text{ K} = \mathbf{798.1\text{ mV}} > 380\text{ mV}$$

    开路电压远超单电感 PMIC 冷启动门槛，因此果断选用高效率 **`ADP5091`（或 `BQ25570`）并将 FOCV 分压比设为 $k_{\text{FOCV}} = 0.50$**：

    $$V_{\text{MPP}} = 0.50 V_{\text{OC}} = \mathbf{399.0\text{ mV}}, \qquad P_{\text{elec,max}} = \frac{(0.7981\text{ V})^2}{4 \times 3.60\,\Omega} = \mathbf{44.23\text{ mW}}$$

3. **第三步：核算 PMIC 转换后净直流功率（并对比误配光伏 $80\%$ MPPT 的损失！）**：
    - 正确配置 $k_{\text{FOCV}} = 0.50$，查 `ADP5091` 在 $400\text{ mV} / 110\text{ mA}$ 工况转换效率 $\eta_{\text{boost}} = 80\%$（扣 $1.6\%$ 采样窗后净效率 $78.7\%$）：

        $$P_{\text{DC,net}} = 44.23\text{ mW} \times 0.787 = \mathbf{34.81\text{ mW}}$$

        **$34.8\text{ mW}$ 连续直流功率**不仅能轻松养活任何无线微控制器，甚至足以每秒做一次三轴高频加速度 $4096$ 点 FFT 诊断并通过 LoRa/BLE 实时连续推送！
    - **反例警示**：若工程师偷懒沿用了光伏开发板默认的 **$k_{\text{FOCV}} = 0.80$**（将工作电压钳在 $0.80 V_{\text{OC}} = 638.5\text{ mV}$），此时输出电流跌至 $\frac{0.20 V_{\text{OC}}}{R_{\text{TEG}}}$，TEG 输出功率瞬间退化为：

        $$P_{\text{misconfig}} = (0.80 V_{\text{OC}}) \cdot \frac{0.20 V_{\text{OC}}}{R_{\text{TEG}}} = 0.16 \frac{V_{\text{OC}}^2}{R_{\text{TEG}}} = 0.64 P_{\text{elec,max}} = \mathbf{28.31\text{ mW}}\; (\text{白白丢掉 } \mathbf{36.0\%} \text{ 功率!})$$

### 3.2 算例二：同一颗 TEG 戴在人体手腕上为什么骤降三个数量级？

将一模一样的 TEG 贴在人体手腕皮肤表面（皮下核心温度 $T_{\text{core}} = 36.5^\circ\text{C}$，室内环境 $T_{\text{amb}} = 24.5^\circ\text{C}$，毛温差 $12.0\text{ K}$）：
- 人体真皮与皮下角质层自身具有很高的生物热阻（约 $R_{\theta,\text{skin}} \approx 14.0\text{ K/W}$ for $9\text{ cm}^2$）；
- 手表表壳背面没有空间安装针翅大散热器，光滑金属表圈自然对流热阻高达 **$R_{\theta,\text{watch}} \approx 38.0\text{ K/W}$**！
重新代入热阻分压方程：

$$\Delta T_{\text{TEG,wrist}} = 12.0\text{ K} \times \frac{5.5}{14.0 + 5.5 + 38.0} = 12.0 \times \frac{5.5}{57.5} = \mathbf{1.15\text{ K}}$$

$$V_{\text{OC,wrist}} = 50.8\text{ mV/K} \times 1.15\text{ K} = \mathbf{58.4\text{ mV}}, \qquad P_{\text{elec,max}} = \frac{(0.0584\text{ V})^2}{4 \times 3.60\,\Omega} = \mathbf{236.8\,\mu\text{W}}$$

此时 `BQ25570` / `ADP5091` 因 $58.4\text{ mV} < 330\text{ mV}$ **彻底无法冷启动**，必须换用 `LTC3108` + $1:100$ 升压变压器（$58\text{ mV}$ 处转换效率约 $34\%$），最终入库净直流功率仅为 **$P_{\text{DC,wrist}} \approx 236.8\,\mu\text{W} \times 0.34 = \mathbf{80.5\,\mu\text{W}}$**——从管道上的 $34.8\text{ mW}$ 暴跌了 **$432$ 倍**！这就是脱离热阻全回路谈 TEG 功率毫无工程意义的铁证。

---

## 4. 真实失效边界与工程代价

1. **金属安装螺钉造成的“热旁路短路（Thermal Short-Circuit）”**：
    在机械固定“导热底座 — TEG — 散热器”三明治夹层时，若直接用两颗不锈钢 M3 螺钉穿过散热器拧进热端铜底座且未加尼龙/PEEK 隔热套管，不锈钢螺钉的并联导热热阻仅约 $3\text{--}5\text{ K/W}$，会把大量热流直接越过 TEG 导入冷端散热器抬高 $T_c$，实测可令 $\Delta T_{\text{TEG}}$ 暴跌 $30\%\text{--}50\%$，同时过度拧紧的不均匀剪切应力极易压碎内部脆性 $\text{Bi}_2\text{Te}_3$ 晶粒！工程装配必须采用低导热塑料隔热衬套 + 弹簧蝶形垫圈恒压浮动压紧（推荐面压强 $0.7\text{--}1.2\text{ MPa}$）。
2. **环境温度反转导致输出电压极性倒置**：
    对于户外无保温管道或建筑幕墙节点，白天太阳暴晒散热器外壳可能出现 $T_{\text{amb\_shell}} > T_{\text{pipe}}$（冷热端颠倒），此时 TEG 输出变成**负电压**！单极性芯片（如 `LTC3108` 或 `BQ25570`）不仅无法收集反向温差，负压过大还会通过内部体二极管泄放耗电。存在温差双向翻转的场景必须选用双变压器绕组自动极性识别芯片（如 ADI **`LTC3109`**，在 $+30\text{ mV}$ 或 $-30\text{ mV}$ 下均可自动升压发电）。
3. **热循环剪切疲劳与普通导热硅脂干涸（Pump-out Effect）**：
    工业设备每日启停造成的 $25^\circ\text{C} \leftrightarrow 120^\circ\text{C}$ 热胀冷缩循环，会在一两年内把普通有机硅导热膏挤出接触面并粉化干裂，使接触热阻 $R_{\theta,\text{hot}}$ 劣化 $5$ 倍以上；且普通锡铅焊料封装的制冷片在 $>130^\circ\text{C}$ 下会焊点重熔解体。长期工业热端 $>100^\circ\text{C}$ 必须选用高熔点高温焊料发电专用 TEG（耐温 $200\text{--}250^\circ\text{C}$）并配合高压缩率柔性石墨导热垫片（Graphite Foil TIM）。

---

## 5. 参考文献

1. D. M. Rowe (Ed.), *Thermoelectrics Handbook: Macro to Nano*. Boca Raton, FL, USA: CRC Press, 2006.
2. V. Leonov, "Thermoelectric Energy Harvesting of Human Body Heat for Wearable Sensors," *IEEE Sensors Journal*, vol. 13, no. 6, pp. 2284–2291, 2013.
3. Analog Devices, *LTC3108 Ultralow Voltage Step-Up Converter and Power Manager Datasheet*, Rev. D, 2019.
4. Analog Devices, *ADP5091 Ultralow Power Energy Harvester PMU with MPPT and Charge Management Datasheet*, Rev. C, 2019.
5. Texas Instruments, *BQ25570 Nano Power Boost Charger and Buck Converter for Energy Harvester Powered Applications Datasheet (SLUSBH2C)*, 2019.
6. G. J. Snyder and E. S. Toberer, "Complex Thermoelectric Materials," *Nature Materials*, vol. 7, no. 2, pp. 105–114, 2008.
