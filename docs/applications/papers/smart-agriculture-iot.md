---
schema_version: '1.0'
id: smart-agriculture-iot
title: 智慧农业物联网
layer: 7
content_type: technical_analysis
difficulty: beginner
reading_time: 25
prerequisites:
- soil-moisture-sensor-comparison
- lpwan-comparison
tags:
- 传感器
- LoRaWAN
- 边缘AI
- 无人机与机器人
---
# 智慧农业物联网

同一块百亩农田里，沙壤高坡区的根系层水分可能在烈日下两天就跌破凋萎临界点，而低洼黏土区此时仍接近田间持水量——传统按固定日历“全田统一开阀漫灌”，要么让高坡作物受旱减产，要么让低洼区根系缺氧烂根并把硝态氮淋溶进地下水。要把“凭经验统一浇水施肥”改成“按分区水平衡精准滴灌”，系统必须在无市电、无光纤的野外田间同时解决三件事：**准确测出根区真实体积含水量与大气蒸散需水量、用毫瓦级无线链路跨越数公里作物冠层回传数据、以及在无线下行丢包时绝不发生电磁阀常开跑水事故**。

---

## 1 田间传感物理与空间布站（L1）

农田物联网的核心观测量围绕**土壤—植物—大气连续体（SPAC）**展开：

| 监测参数 | 主流物理测量原理 | 典型量程与标定精度 | 采样周期 | 核心控制用途与物理陷阱 |
| :--- | :--- | :--- | :--- | :--- |
| **土壤体积含水量 $\theta_v$** | 频域反射法（FDR，$70\text{–}150\text{ MHz}$ 测介电常数）/ 时域反射法（TDR） | $0\text{–}0.60\text{ m}^3/\text{m}^3$，标定后 $\pm 0.02\text{ m}^3/\text{m}^3$ | $15\text{–}60\text{ min}$ | 驱动灌溉启停；利用水的相对介电常数（$\varepsilon_w \approx 80$）远高于干土基质（$\varepsilon_s \approx 3\text{–}5$）的差异 [2] |
| **土壤体积电导率 $\text{EC}_b$** | 四极/双极交流阻抗或 TDR 脉冲幅值衰减 | $0\text{–}20\text{ dS/m}$，$\pm 5\%$ | $1\text{–}6\text{ h}$ | 评估盐渍化与水肥离子浓度；高电导率会反向干扰低频电容水分探头 |
| **田间微气象六要素** | 总辐射热电堆/硅光电池、通风防辐射罩温湿度、超声波风速风向、翻斗雨量计（$0.2\text{ mm}$/斗） | 辐射 $0\text{–}1500\text{ W/m}^2$，气温 $\pm 0.2\,^\circ\text{C}$ | $5\text{–}15\text{ min}$ 积分 | 代入 **FAO-56 Penman-Monteith 方程**计算参考作物蒸散量 $\text{ET}_0$ [1] |
| **冠层多光谱反射率** | 无人机多光谱相机（绿 $560\text{ nm}$、红 $650\text{ nm}$、红边 $730\text{ nm}$、近红外 $840\text{ nm}$ + 下行光强传感器 DLS） | 反射率标定误差 $<3\%$ | 生育关键期每 $7\text{–}14\text{ 天}$ | 计算 $\text{NDVI}$ 与红边指数 $\text{NDRE}$，生成变量追肥处方图 [3] |

### 介电水分传感的 Topp 方程与分层埋设

TDR/高频 FDR 探针测量电磁波在探针周围土体中的表观相对介电常数 $\varepsilon_a$，经典 **Topp 三阶经验方程**（1980）将其映射为土壤体积含水量 $\theta_v$（单位 $\text{m}^3/\text{m}^3$）[2]：

$$
\theta_v = -5.3 \times 10^{-2} + 2.92 \times 10^{-2}\varepsilon_a - 5.5 \times 10^{-4}\varepsilon_a^2 + 4.3 \times 10^{-6}\varepsilon_a^3
$$

例如实测砂壤土 $\varepsilon_a = 12.0$，代入得 $\theta_v = -0.053 + 0.3504 - 0.0792 + 0.0074 \approx 0.226\text{ m}^3/\text{m}^3$（即 $22.6\%$）。工程布设时单点绝不能只插一根浅表探头：通常在同一剖面按 **$15\text{ cm}$（浅根吸收活跃层）、$30\text{ cm}$（主根区）、$60\text{ cm}$（深层渗漏监测层）** 三层埋设——若灌溉后 $60\text{ cm}$ 探头读数陡升，说明灌水量过大已穿透有效根区造成水肥深层淋失。

---

## 2 跨层通信与水肥一体化闭环架构（L1→L6）

大田传感节点高度分散、报文极短（每次十余字节），而无人机多光谱影像单架次高达数 GB，必须采用**窄带传感控制网 + 宽带遥感回传网**异构解耦架构：

```text
┌───────────────────────────── 大田低功耗窄带网 ──────────────────────────────┐
│ [分层土壤探头 SDI-12/RS-485] ──► STM32WL 低功耗节点 (ER18505 锂亚电池)      │
│    │ LoRaWAN Class A (CN470/EU868, SF7-SF10, 16B 二进制载荷, 30min/次)      │
│    ▼                                                                        │
│ [田间太阳能 LoRaWAN 网关 (杆高 6-10m 越过玉米/果树冠层)] ◄──► 4G Cat.1 回传 │
│    │ LoRaWAN Class C / 定时唤醒窗口 下发灌溉任务 {valve_id, target_m3, max_min}│
│    ▼                                                                        │
│ [田间电磁阀控制器 (脉冲磁保持阀 + 霍尔脉冲水表本地闭环计量与超时硬切断)]    │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                ▼
┌───────────────────────────── 农事边缘/云决策层 ─────────────────────────────┐
│  1. FAO-56 Penman-Monteith 日蒸散量 ET0 × 作物系数 Kc + 未来48h降雨预报扣减 │
│  2. 文丘里/比例注肥泵 EC & pH 双闭环PID混肥 (目标灌溉液 EC=1.8 dS/m, pH=6.0)│
│  3. 无人机多光谱正射拼接 ──► NDRE 氮素亏缺分区图 ──► ISO 11783 农机处方图   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 为什么田间阀门必须用“磁保持电磁阀 + 本地定量闭环”？

普通电磁阀通电期间需持续消耗 $3\text{–}10\text{ W}$ 电功率维持吸合，太阳能小电池根本撑不住数小时轮灌。农业现场一律采用**双稳态脉冲磁保持阀（Latching Solenoid Valve）**：仅在开阀瞬间施加 $20\text{–}50\text{ ms}$ 正向电容放电脉冲（约 $0.3\text{ J}$），永磁体即锁死保持常开、维持期功耗为 **$0\text{ W}$**；关阀时施加反向脉冲即可复位。

这也带来致命风险：**一旦云端下发“开阀”指令成功，而 2 小时后下发“关阀”指令因无线干扰丢包，或者电池欠压无法放出反向关阀脉冲，阀门就会永远敞开把整片农田淹毁！** 因此 L4/L6 安全铁律规定：
1. 云端严禁分开下发裸 `OPEN` 和 `CLOSE` 指令，必须原子下发带水表脉冲定额与最长开启时限的事务包 `{open: true, quota_liters: 42000, max_duration_sec: 7200}`；
2. 阀控器开阀前先自检超级电容储能电压 $V_{\text{cap}} \ge V_{\text{close\_min}}$（保证手里攒够了关阀的那一发能量才允许开阀），开阀后由本地 MCU 读取管道脉冲水表，达到定额或超时立即**自主断水**，完全不依赖云端二次来信。

---

## 3 核心机制与不跳步手算算例

### 3.1 算例一：FAO-56 Penman-Monteith 蒸散量与精准滴灌水量手算

联合国粮农组织 **FAO-56 标准方法**（Allen et al., 1998 [1]）根据微气象站实测物理量计算每日参考作物蒸散量 $\text{ET}_0$（单位 $\text{mm/d}$）：

$$
\text{ET}_0 = \frac{0.408\,\Delta\,(R_n - G) + \gamma\,\dfrac{900}{T + 273}\,u_2\,(e_s - e_a)}{\Delta + \gamma\,(1 + 0.34\,u_2)}
$$

其中各项物理意义与某盛夏晴日实测值如下：
- $R_n = 16.5\text{ MJ/(m}^2\cdot\text{d)}$ 为冠层表面净辐射，$G \approx 0\text{ MJ/(m}^2\cdot\text{d)}$ 为日尺度土壤热通量；
- $T = 28.0\,^\circ\text{C}$ 为 $2\text{ m}$ 高日平均气温，$u_2 = 2.0\text{ m/s}$ 为 $2\text{ m}$ 高平均风速；
- $e_s - e_a = 1.40\text{ kPa}$ 为饱和水汽压差（VPD，衡量空气“抽水干燥度”）；
- $\Delta = 0.220\text{ kPa/}^\circ\text{C}$ 为 $28\,^\circ\text{C}$ 时饱和水汽压曲线斜率，$\gamma = 0.066\text{ kPa/}^\circ\text{C}$ 为干湿表常数。

**第一步：逐项手算当日 $\text{ET}_0$**
- 分子辐射项：$0.408 \times 0.220 \times (16.5 - 0) = 1.4810$；
- 分子空气动力学项：$0.066 \times \dfrac{900}{28.0 + 273} \times 2.0 \times 1.40 = 0.066 \times 2.990 \times 2.80 = 0.5526$；
- 分母：$0.220 + 0.066 \times (1 + 0.34 \times 2.0) = 0.220 + 0.1109 = 0.3309$；

$$
\text{ET}_0 = \frac{1.4810 + 0.5526}{0.3309} = \frac{2.0336}{0.3309} \approx 6.15\text{ mm/d}
$$

**第二步：由土壤水分阈值反推分区滴灌定额**
设该分区种植抽雄期夏玉米，生育中期作物系数 $K_c = 1.20$，则当日作物实际耗水速率 $\text{ET}_c = K_c \cdot \text{ET}_0 = 1.20 \times 6.15 = 7.38\text{ mm/d}$。
已知该壤土有效根系层深度 $Z_r = 0.60\text{ m} = 600\text{ mm}$，田间持水量 $\theta_{\text{FC}} = 0.320\text{ m}^3/\text{m}^3$，永久凋萎点 $\theta_{\text{WP}} = 0.140\text{ m}^3/\text{m}^3$，玉米允许水分消耗比例（MAD）取 $p = 0.50$：
- **灌溉触发下限含水量**：

$$
\theta_{\text{trig}} = \theta_{\text{FC}} - p\left(\theta_{\text{FC}} - \theta_{\text{WP}}\right) = 0.320 - 0.50 \times (0.320 - 0.140) = 0.230\text{ m}^3/\text{m}^3
$$

- 当主根区 FDR 传感器实测降至 $\theta_v = 0.225\text{ m}^3/\text{m}^3 < 0.230$，且未来 $24\text{ h}$ 数值天气预报有效降雨 $P_{\text{eff}} = 0\text{ mm}$ 时，回补至田间持水量所需的净灌水深度 $I_{\text{net}}$ 与考虑地表滴灌水利用系数 $\eta = 0.90$ 后的毛灌水深度 $I_{\text{gross}}$ 为：

$$
I_{\text{net}} = (0.320 - 0.225) \times 600\text{ mm} = 57.0\text{ mm}, \qquad I_{\text{gross}} = \frac{57.0\text{ mm}}{0.90} \approx 63.3\text{ mm}
$$

折算到 $10\text{ 亩}$（$6666.7\text{ m}^2$）独立电磁阀轮灌小区，控制器应向本地脉冲水表下发的精确灌溉总体积为：

$$
V_{\text{quota}} = 6666.7\text{ m}^2 \times 0.0633\text{ m} \approx 422.0\text{ m}^3
$$

### 3.2 算例二：大田 LoRaWAN 土壤节点电池寿命核对

设每个土壤监测站配备一颗一次性 `ER18505` 锂亚硫酰氯电池（标称容量 $3600\text{ mAh}$，$3.6\text{ V}$，扣除 5 年年均自放电与高温钝化损耗后按 $75\%$ 可用容量计，即 $2700\text{ mAh}$），每 $30\text{ 分钟}$ 唤醒采集三层 FDR 水分温盐并经 LoRaWAN `CN470` 频段（SF10，带宽 $125\text{ kHz}$，$16\text{ B}$ 紧凑载荷，空口发射时长 $T_{\text{air}} \approx 0.37\text{ s}$）上报一次（每日 $48$ 帧）：
1. **传感器上电激励与采样**：3 支低功耗 FDR 探头顺序通电稳定各 $120\text{ ms}$（总计 $0.36\text{ s}$ @ $35\text{ mA}$），单次电荷 $12.60\text{ mA}\cdot\text{s}$；
2. **LoRa 射频收发**：$+20\text{ dBm}$ 发射 $0.37\text{ s}$ @ $118\text{ mA}$（$43.66\text{ mA}\cdot\text{s}$）+ RX1/RX2 接收窗口监听 $0.08\text{ s}$ @ $10\text{ mA}$（$0.80\text{ mA}\cdot\text{s}$）；
3. **MCU 处理与深度休眠**：单周期唤醒合计耗电 $57.5\text{ mA}\cdot\text{s}$，折算到 $1800\text{ s}$ 周期的动态均摊电流为 $57.5 / 1800 = 31.9\,\mu\text{A}$，加上深度休眠底电流 $3.5\,\mu\text{A}$，总平均电流 $I_{\text{avg}} = 35.4\,\mu\text{A}$：

$$
T_{\text{life}} = \frac{2700\text{ mAh}}{0.0354\text{ mA}} \approx 76{,}271\text{ h} \approx 8.7\text{ 年}
$$

无需拉任何田间低压电缆或配易被泥土遮挡的小太阳能板，单颗柱式锂电即可覆盖 5–8 个完整耕作年。

---

## 4 无人机多光谱遥感与红边氮素诊断（L5）

固定土壤站点只能代表探针周围几十厘米的土体，全田冠层长势空间分布靠多旋翼无人机搭载多光谱相机补齐。利用叶绿素对红光（$\rho_{\text{Red}}$）强吸收、健康叶肉海绵组织对近红外（$\rho_{\text{NIR}}$）强反射的机理构造归一化植被指数 **NDVI**（Tucker, 1979 [3]）：

$$
\text{NDVI} = \frac{\rho_{\text{NIR}} - \rho_{\text{Red}}}{\rho_{\text{NIR}} + \rho_{\text{Red}}}
$$

**工程陷阱（NDVI 封顶饱和效应）**：在玉米大喇叭口期或小麦拔节孕穗期等封垄高叶面积指数（$\text{LAI} > 3.5$）阶段，红光吸收早已达到极限，$\text{NDVI}$ 普遍挤在 $0.85\text{–}0.92$ 之间失去区分度。此时必须改用将红光替换为 $730\text{ nm}$ 红边波段（$\rho_{\text{RedEdge}}$）的**归一化红边指数 NDRE**：

$$
\text{NDRE} = \frac{\rho_{\text{NIR}} - \rho_{\text{RedEdge}}}{\rho_{\text{NIR}} + \rho_{\text{RedEdge}}}
$$

红边光子能穿透上层叶片进入中下层冠层，对追肥期的叶片叶绿素与氮素亏缺依旧保持线性敏感，可直接转换生成符合 **ISO 11783（ISOBUS）** 标准的网格变量施肥处方图导入拖拉机施肥机执行。

---

## 5 真实失效边界与田间工程代价

1. **土壤盐渍化与气隙导致 FDR 水分读数严重失真**：
   在西北/滨海盐碱地或刚完成高浓度水肥滴灌时，土壤孔隙水离子电导率（$\text{EC}_b > 2.5\text{ dS/m}$）急剧升高，低频电容探头的介电损耗虚部会污染实部测量，使表观含水量虚高 $0.05\text{–}0.12\text{ m}^3/\text{m}^3$（土明明缺水，传感器却报高湿拒不开阀！）；反之，安装时若探针与孔壁留有毫米级空气隙，或黏土干缩开裂脱离探针，读数会断崖跌至接近干土。高盐农田必须选用 $\ge 100\text{ MHz}$ 带电导率温度补偿的 FDR/TDR 探头，并严格打泥浆回填密实。
2. **作物生长季冠层抬升引发无线链路“夏季断网”**：
   播种期地面裸露时 LoRaWAN 网关在 $5\text{ km}$ 外接收信噪比极佳；但等到 7 月高秆玉米长到 $2.5\text{ m}$ 高且叶片饱含水分时，密集湿冠层对 $470/868\text{ MHz}$ 电磁波产生 **$15\text{–}25\text{ dB}$ 额外植被吸收衰落**，贴地天线的节点会成片掉线。工程规范要求田间节点天线延长杆必须高出成熟期最高冠层顶端 $0.3\text{–}0.5\text{ m}$（或避开农机作业带立于田埂），网关立杆高度 $\ge 8\text{ m}$ 并预留至少 $20\text{ dB}$ 衰落裕量。
3. **滴灌毛管堵塞与施肥酸碱失控**：
   河渠水源若未经叠片/砂石过滤器（$\ge 120\text{ 目}$）过滤，泥沙与藻类会在两周内堵死滴头；文丘里注肥环若 pH 探头失准注入过量浓酸，会烧伤作物根系。水肥机必须配置双冗余 pH/EC 电极差值比对（两支 pH 读数偏差 $>0.4$ 立即停注肥泵，仅供清水并报修校准）。

---

## 参考文献

[1] R. G. Allen, L. S. Pereira, D. Raes, and M. Smith, *Crop Evapotranspiration — Guidelines for Computing Crop Water Requirements*, FAO Irrigation and Drainage Paper 56, Food and Agriculture Organization of the United Nations, Rome, 1998.
[2] G. C. Topp, J. L. Davis, and A. P. Annan, "Electromagnetic determination of soil water content: Measurements in coaxial transmission lines," *Water Resources Research*, vol. 16, no. 3, pp. 574–582, Jun. 1980.
[3] C. J. Tucker, "Red and photographic infrared linear combinations for monitoring vegetation," *Remote Sensing of Environment*, vol. 8, no. 2, pp. 127–150, May 1979.
[4] LoRa Alliance, *LoRaWAN Regional Parameters RP002-1.0.4*, Technical Specification, 2022.
[5] A. Tzounis, N. Katsoulas, T. Bartzanas, and C. Kittas, "Internet of Things in agriculture, recent advances and future challenges," *Biosystems Engineering*, vol. 164, pp. 31–48, Dec. 2017.
[6] ISO 11783-10:2015, *Tractors and machinery for agriculture and forestry — Serial control and communications data network — Part 10: Task controller and management information system data interchange*, ISO, 2015.
