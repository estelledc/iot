---
schema_version: '1.0'
id: smart-parking-system
title: 智慧停车系统
layer: 7
content_type: technical_analysis
difficulty: intermediate
reading_time: 26
prerequisites:
  - lora-vs-sigfox-vs-nbiot
  - nb-iot-deployment
  - edge-ai-video-analytics
tags:
- 智慧停车
- 地磁传感器
- NB-IoT
- LoRaWAN
- 动态定价
- 占用预测
- 车牌识别
---
# 智慧停车系统

室内商业综合体停车场有顶棚、有桥架供电和千兆局域网，吊装超声波探头或高位车牌识别（LPR）相机即可低成本实现 $99\%$ 以上的车位检测；真正的工程硬骨头在**城市露天路侧泊位**——头顶无遮蔽支架、地下无强电管网，只能把碗口大小的无线车检器钻孔埋入沥青路面下 $3\text{–}5\text{ cm}$。

路侧埋地传感器一落地就要同时扛住三道物理关卡：第一，黑色沥青路面夏季暴晒达 $+65^\circ\text{C}$、冬季跌至 $-20^\circ\text{C}$，剧烈温差引发的磁敏元件零点漂移甚至大于高底盘纯电 SUV 带来的弱磁扰动；第二，车辆一旦驶入泊位，两吨重的钢铁底盘直接盖在天线正上方，瞬间吃掉 $10\text{–}15\text{ dB}$ 射频辐射功率；第三，封道破路更换一次传感器的人工与市政审批成本往往高于硬件本身，要求内置一次锂电池必须在不换电的前提下连续工作 **$5\text{–}8\text{ 年}$**。

---

## 1 L1 车位传感物理层与三轴 AMR 地磁检测机制

### 1.1 主流车位传感路线对比

| 传感路线 | 物理测量量与典型采样率 | 供电与安装方式 | 恶劣工况主要失效源 | 最佳适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| **三轴 AMR 地磁** | 地球磁场三维微扰 $\Delta \mathbf{B}$（分辨率 $\le 0.1\ \mu\text{T}$，空闲 $1\text{ Hz}$ / 瞬态 $10\text{ Hz}$） | 钻孔嵌地（IP68），一次锂亚电池 | 铝底盘高悬电动车弱磁漏检、邻道大巴磁串扰、地铁直流杂散电流 | 路侧无市电分散泊位（常配雷达双模） |
| **地磁 + 79 GHz 雷达/ToF 双模** | 地磁常开触发 + 微功耗毫米波/红外测距（$0.1\text{–}1.5\text{ m}$）脉冲二次复核 | 钻孔嵌地（IP68），一次锂亚电池 | 厚重积雪/淤泥完全糊死光学窗（毫米波可穿透薄泥水与积雪） | 路侧主力量产方案 |
| **超声波测距** | $40\text{ kHz}$ 声脉冲飞行时间 ToF（测车顶高度差），周期 $0.5\text{–}2\text{ Hz}$ | 车位正上方桥架吊装，$12/24\text{ V}$ 总线供电 | 室外大风吹偏声束、露天无吊装支点 | 室内地下车库车位级红绿灯引导 |
| **高位视频 + 边缘 AI** | 400–800 万像素枪机/球机（1 机看 $6\text{–}12$ 泊位）+ NPU 目标检测与 LPR | 路侧 $4.5\text{–}6\text{ m}$ 立杆，市电 + 光纤/4G | 行道树枝叶遮挡、暴雨夜逆光车牌污损 | 高周转收费严管路段（兼做电子取证计费） |

### 1.2 三轴各向异性磁阻（AMR）铁磁扰动与温漂门控状态机

地球在中纬度地区的背景磁场模长 $\|\mathbf{B}_0\|$ 约为 $45\text{–}55\ \mu\text{T}$。当机动车驶入泊位时，车桥、悬架、电机壳体等铁磁构件被地磁场磁化，等效为高度 $r$ 处的诱导磁偶极矩 $\mathbf{m}$，在埋地 AMR 传感器（如 Honeywell HMC5883L 或 MEMSIC MMC5983MA）处叠加偶极扰动场：

$$\Delta \mathbf{B}(\mathbf{r}) = \frac{\mu_0}{4\pi r^3} \left[ 3(\mathbf{m}\cdot\hat{\mathbf{r}})\hat{\mathbf{r}} - \mathbf{m} \right]$$

注意分母的 **$r^3$ 三次方衰减律**：传统燃油轿车底盘铸铁件离地仅 $r_1 = 0.20\text{ m}$，可产生 $15\text{–}60\ \mu\text{T}$ 的强扰动；而纯电动 SUV 底盘平铺铝合金外壳电池包（相对磁导率 $\mu_r \approx 1$，几乎不扰动磁场），铁磁电机偏置在前后轴且有效距离升至 $r_2 = 0.55\text{ m}$，磁扰动骤降至原来的 $(0.20/0.55)^3 \approx \mathbf{4.8\%}$（仅剩 $2\text{–}5\ \mu\text{T}$）！

与此同时，AMR 惠斯通电桥受沥青路面昼夜 $40^\circ\text{C}$ 温差与强磁剩磁影响，未补偿零点可漂移 $3\text{–}8\ \mu\text{T}$。工程固件绝不能用简单的“静态阈值减固定初值”，必须同时运行三项机制：

1. **Set/Reset 脉冲电流带消磁（Degaussing）**：大型重载卡车碾过传感器后会使坡莫合金磁畴极化饱和失调；每次进入确认重校准前，向芯片片上翻转电流带打一发微秒级正负大电流脉冲，重置磁畴方向并做差分抵消电桥热零点偏置。
2. **邻道串扰的垂直轴主导比判据**：相邻车道大型公交车擦身驶过时，磁力线以近似水平方向扫过本车位，主要抬高水平分量 $\Delta B_x, \Delta B_y$；而正上方泊车底盘强烈汇聚垂直磁通，$\Delta B_z$ 占比显著提高。引入总扰动模长 $M(t) = \|\mathbf{B}(t) - \mathbf{B}_{\text{base}}(t)\|_2$ 与垂直比 $\eta_z = \frac{|\Delta B_z(t)|}{M(t) + \epsilon}$，抑制邻车擦边虚警。
3. **状态门控基线跟踪（State-Gated Baseline Tracking）与雷达复核状态机**：
    如果无论有车无车都对背景基线做滑动平均，停放过夜的车辆会在几小时内被“同化”进背景基线 $\mathbf{B}_{\text{base}}$，第二天车开走时 $\mathbf{B}(t) - \mathbf{B}_{\text{base}}$ 反而跳大，造成永久性的“空满状态反转锁死”！正确状态机只在**确认无车稳态**下慢速更新环境基线，在**确认驻车态**完全冻结基线（仅按片上温度计 $T$ 施加出厂标定线性温度系数补偿 $\mathbf{k}_T$）：

```mermaid
stateDiagram-v2
    [*] --> VACANT: 上电空位标定 B_base(T0)
    VACANT --> ARRIVING_CONFIRM: M(t) > Th_high (如 4.5 uT) → 冻结基线更新, 升采样至 10 Hz
    ARRIVING_CONFIRM --> VACANT: 连续波动 < 6 s 跌回 Th_low (摩托车/邻车瞬态掠过)
    ARRIVING_CONFIRM --> OCCUPIED: 稳定驻留 >= 6 s 且 (eta_z >= 0.45 或 79GHz雷达回波距离 < 0.8 m)
    OCCUPIED --> DEPARTING_CONFIRM: 温度补偿后 M_comp(t) < Th_low 或 变化率突跳 → 触发雷达复核
    DEPARTING_CONFIRM --> OCCUPIED: 雷达仍检出上方 0.15-0.8 m 车底反射面 (抑制铝底盘电动车磁弱区假驶离)
    DEPARTING_CONFIRM --> VACANT: 雷达无底盘回波且磁场平稳 >= 10 s → Set/Reset消磁并重锚 B_base
```

核心嵌入式状态门控伪代码（输入单位：三轴磁场 $\mu\text{T}$，片上温度 $^\circ\text{C}$）：

```python
import numpy as np

class DualModeParkingDetector:
    def __init__(self, temp_coeff_ut_per_c: np.ndarray):
        self.state = "VACANT"
        self.b_base = np.zeros(3, dtype=float)
        self.t_ref = 25.0
        self.k_temp = temp_coeff_ut_per_c  # 3轴温漂斜率 [uT/°C]
        self.th_high = 4.5                 # 驶入触发上门限 [uT]
        self.th_low = 2.8                  # 驶离释放下门限(施密特迟滞) [uT]
        self.alpha_ema = 5.5e-4            # 空位慢跟踪系数 (1 Hz 下时间常数约 30 min)
        self.hold_ticks = 0

    def step(self, b_raw: np.ndarray, temp_c: float, radar_dist_m: float | None) -> str:
        # 按当前温度补偿冻结期间的热零点偏移
        b_expected = self.b_base + self.k_temp * (temp_c - self.t_ref)
        delta_b = b_raw - b_expected
        mag = float(np.linalg.norm(delta_b))
        eta_z = abs(float(delta_b[2])) / (mag + 1e-6)

        if self.state == "VACANT":
            if mag > self.th_high:
                self.state = "ARRIVING_CONFIRM"
                self.hold_ticks = 1
            else:
                # 仅在确认无车且波动平稳时慢速吸收环境背景漂移
                self.b_base = (1.0 - self.alpha_ema) * self.b_base + self.alpha_ema * (
                    b_raw - self.k_temp * (temp_c - self.t_ref)
                )
        elif self.state == "ARRIVING_CONFIRM":
            if mag < self.th_low:
                self.state = "VACANT"
                self.hold_ticks = 0
            else:
                self.hold_ticks += 1
                # 驻留满 6 秒，触发单次毫秒级雷达测距二次确认
                if self.hold_ticks >= 6 and radar_dist_m is not None:
                    if radar_dist_m < 0.85 or (mag > 8.0 and eta_z >= 0.45):
                        self.state = "OCCUPIED"
                        self.hold_ticks = 0
                    elif radar_dist_m > 1.5:
                        self.state = "VACANT"
        elif self.state == "OCCUPIED":
            # 驻车期间严禁更新 self.b_base！
            if mag < self.th_low:
                self.state = "DEPARTING_CONFIRM"
                self.hold_ticks = 1
        elif self.state == "DEPARTING_CONFIRM":
            if radar_dist_m is not None and radar_dist_m < 0.85:
                self.state = "OCCUPIED"  # 车底仍在，拒绝假释放
            elif mag < self.th_low:
                self.hold_ticks += 1
                if self.hold_ticks >= 10:
                    # 车已彻底驶离，重锚当前温度下的干净空位基线
                    self.b_base = b_raw.copy()
                    self.t_ref = temp_c
                    self.state = "VACANT"
        return self.state
```

---

## 2 L2/L3 埋地射频链路预算与锂亚电池多年寿命手算账本

### 2.1 LoRaWAN 埋地压车工况链路预算手算

宣传手册常标榜 LoRa 空旷视距可传 $10\text{ km}$，但路侧埋地地磁必须按**最恶劣的“有车压顶上报驶入包”工况**做链路预算（以中国 `CN470` 频段 $470\text{ MHz}$、`SF10 / BW 125 kHz / CR 4/5` 为例） [1]：

- **发射端有效输出**：发射功率 $P_{\text{TX}} = +17.0\text{ dBm}$；埋地紧凑螺旋天线效率受介电环境失谐影响，增益 $G_{\text{TX}} = -3.0\text{ dBi}$；
- **双重近场附加衰减**：湿润沥青混凝土覆盖层吸收与地面掠射角损耗 $L_{\text{burial}} = 12.0\text{ dB}$；正上方驻车金属底盘遮蔽绕射损耗 $L_{\text{chassis}} = 13.0\text{ dB}$；
- **接收端与衰落余量**：街角高杆 LoRa 网关全向玻璃钢天线净增益（扣馈线）$G_{\text{RX}} = +5.0\text{ dBi}$；网关基带芯片（SX1302）在 `SF10 / 125 kHz` 下的解调灵敏度 $S_{\text{RX}} = -132.0\text{ dBm}$；城市街道多径阴影慢衰落余量 $M_{\text{fade}} = 10.0\text{ dB}$。

最大允许街道空间传播路径损耗 $L_{\text{path, max}}$ 为：

$$L_{\text{path, max}} = P_{\text{TX}} + G_{\text{TX}} - L_{\text{burial}} - L_{\text{chassis}} + G_{\text{RX}} - S_{\text{RX}} - M_{\text{fade}}$$

$$L_{\text{path, max}} = 17.0 - 3.0 - 12.0 - 13.0 + 5.0 - (-132.0) - 10.0 = \mathbf{116.0\text{ dB}}$$

代入城市街道实测对数距离路径损耗 $L_{\text{path}}(d) = L_0(100\text{ m}) + 10 n \log_{10}(d / 100\text{ m})$（取 $470\text{ MHz}$ 低天线高度下 $100\text{ m}$ 基准损耗 $L_0 = 82.0\text{ dB}$、城市遮挡衰减指数 $n = 3.5$）：

$$d_{\max} = 100\text{ m} \times 10^{\frac{116.0 - 82.0}{35.0}} = 100 \times 10^{0.9714} \approx \mathbf{936\text{ m}}$$

**工程结论**：埋地压车吃掉了足足 **$25\text{ dB}$** 链路预算，使单网关可靠覆盖半径从数公里收缩至 **$600\text{–}900\text{ m}$**。若盲目按 $3\text{ km}$ 间距规划网关，传感器被迫经自适应速率（ADR）退化到 `SF12`（空口发射时间暴涨 $4$ 倍至 $1.48\text{ s}$），不仅信道碰撞激增，还会把电池寿命直接腰斩。

### 2.2 锂亚硫酰氯电池（$\text{Li-SOCl}_2$）7 年库仑电量手算账本

路侧埋地传感器普遍采用 $3.6\text{ V}$ 锂亚硫酰氯一次电池（如 A 型 **ER18505**，标称容量 $4000\text{ mAh}$；或 D 型 **ER34615**，标称容量 $19{,}000\text{ mAh}$），并**必须并联一颗混合脉冲电容（SPC/HLC）**——因为 $\text{Li-SOCl}_2$ 化学体系靠负极氯化锂钝化膜维持超低自放电，在 $-15^\circ\text{C}$ 冬夜直接拉取百毫安射频脉冲电流会把端电压瞬间拽跌至 $2.2\text{ V}$ 以下导致 MCU 掉电重启，必须靠脉冲电容缓冲射频尖峰。

我们对一颗采用 **ER18505（$4000\text{ mAh}$）+ SPC** 的 LoRaWAN 双模车检器做逐项日耗电核算：

1. **单帧无线通信电荷消耗 $Q_{\text{msg}}$**：
    应用层状态帧净荷 $12\text{ B}$（泊位序号 $2\text{ B}$、事件状态 $1\text{ B}$、三轴 $\Delta \mathbf{B}$ 压缩值 $5\text{ B}$、雷达距离 $1\text{ B}$、电池电压与温度 $2\text{ B}$、驻留时长 $1\text{ B}$），加 LoRaWAN MAC 帧头 $13\text{ B}$ 共 $25\text{ B}$。在 `SF10 / 125 kHz` 下空口发射时长 $T_{\text{TX}} = 0.412\text{ s}$（$+17\text{ dBm}$ 发射电流 $I_{\text{TX}} = 95\text{ mA}$），Class A 下行确认接收窗监听均摊 $T_{\text{RX}} = 0.080\text{ s}$（$I_{\text{RX}} = 12\text{ mA}$），计入 $15\%$ 城市丢包重传系数（$\times 1.15$）：

    $$Q_{\text{msg}} = 1.15 \times (95 \times 0.412 + 12 \times 0.080) = 1.15 \times 40.10 = 46.12\text{ mA}\cdot\text{s} = \mathbf{0.01281\text{ mAh/帧}}$$

2. **日均通信耗电 $Q_{\text{comm/day}}$**：
    商业区高周转泊位日均停车 $10$ 车次（$10$ 次驶入 + $10$ 次驶离 = $20$ 帧事件上报）+ 每 $4\text{ h}$ 一次保活心跳（$6$ 帧/天）= 共 **$26\text{ 帧/天}$**：

    $$Q_{\text{comm/day}} = 26 \times 0.01281 = \mathbf{0.333\text{ mAh/day}}$$

3. **传感、MCU 休眠与 SPC 电容漏电日耗电**：
    - 超低功耗 MCU（STM32WL / nRF52）深度休眠 + RTC：$I_{\text{sleep}} = 4.0\ \mu\text{A}$；
    - AMR 磁阻芯片 $1\text{ Hz}$ 周期采样（含瞬态升频均摊）：$I_{\text{AMR}} = 12.0\ \mu\text{A}$；
    - 79 GHz 微功耗雷达仅在磁突变状态跳变时开启 $30\text{ ms}$（$80\text{ mA}$），每天触发约 $30$ 次，日均摊电流 $\frac{30 \times 0.030 \times 80}{86400} = 0.83\ \mu\text{A}$；
    - SPC 脉冲电容直流漏电流（高温老炼均摊）：$I_{\text{leak}} = 3.5\ \mu\text{A}$；
    - 静态与传感总平均电流 $I_{\text{base}} = 4.0 + 12.0 + 0.83 + 3.5 = 20.33\ \mu\text{A} = 0.02033\text{ mA}$：

        $$Q_{\text{base/day}} = 0.02033\text{ mA} \times 24\text{ h} = \mathbf{0.488\text{ mAh/day}}$$

4. **总日耗电与实际寿命折算**：

    $$Q_{\text{total/day}} = 0.333 + 0.488 = \mathbf{0.821\text{ mAh/day}} \implies Q_{\text{year}} = \mathbf{299.7\text{ mAh/年}}$$

    ER18505 标称 $4000\text{ mAh}$，扣除高低温放电截止压降折损（有效提取率取 $72\%$，即可用净容量 $2880\text{ mAh}$）以及电池本体年自放电约 $2\%$（约 $80\text{ mAh/年}$）：

    $$T_{\text{life}} = \frac{2880\text{ mAh}}{299.7 + 80.0\text{ mAh/年}} \approx \mathbf{7.58\text{ 年}}$$

> **横向对比——为什么 NB-IoT 路侧地磁必须换大号电池**：在中国城市公网直连方案中，NB-IoT 省去了自建网关，但在埋地压车的极端弱覆盖等级（ECL2，最大耦合损耗 $164\text{ dB}$）下，单次 PSM 唤醒附着加最高 $128$ 次物理层盲重传可长达 $3\text{–}8\text{ s}$（发射电流 $180\text{–}220\text{ mA}$），单包耗电飙升至 **$0.18\text{–}0.35\text{ mAh}$**（是 LoRa `SF10` 的 $15\text{–}25$ 倍）！每天 $26$ 包就要吃掉约 $6.5\text{ mAh/day}$（年耗 $2372\text{ mAh}$），$4000\text{ mAh}$ 的 ER18505 撑不过 $1.2$ 年，因此量产 NB-IoT 埋地车检器普遍配置 **$19{,}000\text{–}38{,}000\text{ mAh}$**（单节或双节 ER34615）大容量仓体。

---

## 3 L5 平台数据标准、短时占用预测与需求响应式动态定价

1. **跨场库数据互通标准锚点**：
    城市级诱导最怕各商场道闸与路侧系统字段不兼容。国际标准 **`ISO/TS 5206-1:2023`**（*Intelligent transport systems — Parking — Part 1: Core data model*，吸纳 APDS 停车数据标准联盟模型）统一定义了路内/路外停车场所、费率规则、泊位配额与实时占用状态的核心实体关系 [2]；国内空间配建与信息服务则分别对齐 **`GB/T 51149-2016`《城市停车规划规范》** 与 **`GB/T 29745-2013`《公共停车场（库）信息联网通用技术要求》** [3][4]。
2. **到达时刻余位预测（Occupancy at ETA）**：
    导航车机展示“当前剩 3 个车位”对距离目的地还有 $20\text{ min}$ 车程的驾驶员毫无意义。平台基于历史同期周模式（Day-of-Week / Hour）、前 $15/30/60\text{ min}$ 净流入率 $\Delta N$、周边天气与大型活动日历训练轻量梯度提升树（LightGBM）或时空图卷积模型，输出到达时刻（ETA）空位概率 $P(N_{\text{free}}(t + \Delta t) \ge 1)$，当概率低于 $30\%$ 时提前诱导分流至次近场库。
3. **Shoupian 目标占用率闭环动态定价（SFpark 机制）**：
    依据 Donald Shoup（2011）停车经济学原理与旧金山交通局 **SFpark** 试点实证（2014）[5][6]，路内泊位的最优目标占用率区间为 **$60\%\text{–}80\%$**（即每条街区始终保留 $1\text{–}2$ 个立即可停空位，既不闲置浪费市政空间，又彻底消灭低速绕圈寻位巡游车流）：
    - 周期反馈控制律：按月/双周统计各时段街区平均实测占用率 $\bar{\rho}_k$——若 $\bar{\rho}_k > 80\%$，该时段费率小步上调 $+0.25\text{ USD/h}$（或对应人民币阶梯）；若 $60\% \le \bar{\rho}_k \le 80\%$，保持不变；若 $\bar{\rho}_k < 60\%$，下调 $-0.25\text{–}0.50\text{ USD/h}$，并设定民生封顶上限与低谷保底下限。SFpark 试点期实测表明，把价格作为负反馈调节变量后，目标占用达标时长占比显著提升，街区寻位巡游里程明显下降 [6]。

---

## 4 L6 计费合规边界与断网/幽灵占用自愈机制

1. **地磁严禁单源直接触发无人值守法定扣费**：
    无论双模车检器把实验室准确率做到 $99\%$，在开放街面仍会遇到环卫手推铁皮垃圾车、外卖铁架三轮车或市政铁板施工临时覆盖泊位触发 `OCCUPIED`。若仅凭地磁跳变直接向上一位绑定车牌自动计费或开具违停罚单，必然引发大量行政复议与投诉。**合规闭环必须执行“多源证据链互锁”**：地磁/雷达负责高精度捕获驶入驶离时间戳（$t_{\text{in}}, t_{\text{out}}$），高位视频桩、巡检车移动 LPR 或收费员手持 PDA 负责抓拍含泊位线与车牌号的四张带时间戳取证照片（驶入、停稳、驶离），仅当几何泊位号与时间窗匹配一致才出账计费。
2. **弱网丢包下的幂等序号与“幽灵死占”自愈**：
    若一辆车驶离时的 `DEPARTED` 上行包因路口大型洒水车遮挡恰好连续重传失败，云端状态会一直卡死在“已占用”，导致该空车位在全市诱导屏上消失一整天。协议层必须在每条心跳包与下一次状态包中携带**单调递增事件计数器 `event_seq`** 与**当前实时状态快照 `curr_state`**——哪怕驶离包彻底丢失，最迟在下一个周期心跳（或下一辆车驶入携带奇数转偶数序号跳变）到达时，云端即可识别出中间漏掉了一次释放事件，自动补齐状态并标记该笔订单转人工视频复核结算。

---

## 参考文献

[1] Semtech Corporation, "SX1302 LoRa Core Digital Baseband Chip Datasheet," Rev. 2.1, 2021.
[2] ISO/TS 5206-1:2023, "Intelligent transport systems — Parking — Part 1: Core data model," International Organization for Standardization, Apr. 2023.
[3] 中华人民共和国住房和城乡建设部, 国家质量监督检验检疫总局, "城市停车规划规范（GB/T 51149-2016）," 中国计划出版社, 2016.
[4] 国家质量监督检验检疫总局, 国家标准化管理委员会, "公共停车场（库）信息联网通用技术要求（GB/T 29745-2013）," 中国标准出版社, 2013.
[5] D. Shoup, *The High Cost of Free Parking*, Updated Edition. Chicago, IL, USA: Routledge / APA Planners Press, 2011.
[6] San Francisco Municipal Transportation Agency (SFMTA), *SFpark Pilot Project Evaluation: Technical Report*, Jun. 2014.
[7] G. Revathi and V. R. S. Dhulipala, "Smart parking systems and sensors: A survey," in *Proc. International Conference on Computing, Communication and Applications (ICCCA)*, Dindigul, India, Feb. 2012, pp. 1–5.
[8] Z. Zhang, M. Tao, and H. Yuan, "A Parking Occupancy Detection Algorithm Based on AMR Sensor," *IEEE Sensors Journal*, vol. 15, no. 2, pp. 1261–1269, Feb. 2015.
