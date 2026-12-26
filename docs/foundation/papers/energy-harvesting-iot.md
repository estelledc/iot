---
schema_version: '1.0'
id: energy-harvesting-iot
title: IoT 能量收集技术
layer: 1
content_type: survey
difficulty: advanced
reading_time: 28
prerequisites:
  - boost-converter-energy-harvesting
  - supercapacitor-iot-energy-buffer
  - duty-cycling-sensor-node
tags:
  - 能量收集
  - 光伏
  - 热电
  - 压电
  - RF收集
  - PMIC
  - 间歇计算
---
# IoT 能量收集技术

当数千枚无线传感器被浇筑进混凝土桥墩、贴附于炼化厂高温蒸汽管网或部署在商超电子价签货架上时，一颗单价不到 1 美元的纽扣电池，其全生命周期上门更换的停机与高空作业人工成本往往高达 **50 至 200 美元/点位**。能量收集（Energy Harvesting, EH）通过换能器件将环境中的光辐射、温度梯度、机械振动或射频电磁波转化为微瓦至毫瓦级电能，试图彻底消解电池寿命上限与危废处置负担 [1]。

然而“无电池自供电”绝不等于“无限能量”。环境能源天然具有**低功率密度（$\mu\text{W/cm}^2$ 级）、高源内阻或极低开路电压（低至 $20\text{ mV}$）以及强烈的时空非平稳性（昼夜交替、设备启停、多径衰落）**三大硬约束，与无线射频突发发射所需的数十毫瓦瞬时功率之间横亘着 3 到 4 个数量级的鸿沟。本文横向对比四大环境能量源的物理机理与实测功率边界，剖析能量收集专用电源管理芯片（EH-PMIC）的冷启动与阻抗追踪架构，推导 **24 小时能量中性运行（Energy-Neutral Operation, ENO）积分不等式**，并深入拆解掉电常态下的**间歇计算（Intermittent Computing）**非易失检查点代价。

---

## 1. 四大环境能量源物理机理与功率密度横向对比

在立项选型阶段，首要任务不是挑芯片，而是核对**目标部署现场最恶劣工况下的可提取电功率密度**是否与节点的占空比平均功耗处于同一数量级 [1][2]：

| 换能类别 | 核心物理效应与输出电特征 | 真实部署工况锚点 | 换能后可用电功率密度 | 核心瓶颈与阻抗特性 |
| :--- | :--- | :--- | :--- | :--- |
| **光伏（PV）** | 光生伏特效应；准恒流源并联指数二极管（单节 $V_{\text{OC}} \approx 0.6\text{--}0.9\text{ V}$） | 户外正午直射（AM1.5G, $100\text{ mW/cm}^2$）<br>室内办公白光 LED（$200\text{ lux} \approx 65\,\mu\text{W/cm}^2$） | **$15\text{--}22\text{ mW/cm}^2$**（晶硅）<br>**$8\text{--}18\,\mu\text{W/cm}^2$**（非晶硅/砷化镓/染料敏化） | 夜间归零；室内外跨越 $3$ 个数量级；弱光下受并联漏阻 $R_{\text{sh}}$ 钳制 |
| **热电（TEG）** | 塞贝克效应（$V_{\text{OC}} = N\alpha_{pn}\Delta T$）；**极低直流电压 + 低欧姆内阻**（$1\text{--}15\,\Omega$） | 人体手腕—空气自然对流（表面 $\Delta T_{\text{gross}} \approx 5\text{ K}$）<br>工业热水/蒸汽管外壁（$\Delta T_{\text{gross}} \approx 30\text{--}50\text{ K}$） | **$10\text{--}35\,\mu\text{W/cm}^2$**<br>**$0.8\text{--}3.5\text{ mW/cm}^2$** | 空气自然对流热阻远大于 TEG 热阻，实际落在硅片上的 $\Delta T_{\text{TEG}}$ 仅占总温差的 $10\%\text{--}35\%$ |
| **压电/电磁振动** | 正压电效应或法拉第电磁感应；**交流输出**，压电呈**高交流电压 + 百千欧容抗** | 工业异步电机外壳（$50/100\text{ Hz}$, $0.3\text{--}1.0g$）<br>桥梁/楼板微振（$2\text{--}15\text{ Hz}$, $<0.05g$） | **$100\text{--}800\,\mu\text{W/cm}^3$**<br>**$0.5\text{--}15\,\mu\text{W/cm}^3$** | 高 $Q$ 悬臂梁谐振带宽极窄（$\Delta f / f_0 < 3\%$），转速/频偏即断崖失配；需低损有源整流 |
| **远场射频（RF）** | 天线捕获 + 零偏置肖特基倍压整流；**微伏至百毫伏非线性复阻抗** | 专用合规 $915\text{ MHz}$ 发射器（$4\text{ W}$ EIRP @ $5\text{ m}$）<br>城市环境蜂窝/Wi-Fi 杂散场（$10\text{--}50\text{ m}$） | 总收功率 **$15\text{--}180\,\mu\text{W}$**（天线口）<br>**$0.005\text{--}0.5\,\mu\text{W/cm}^2$** | 自由空间按 $d^{-2}$ 衰减；输入 $<-20\text{ dBm}$ 时肖特基势垒阈值使整流效率暴跌至 $<15\%$ |

---

## 2. 能量收集电源链路（EH-PMIC）架构与器件对比

普通电池升压芯片（如最低 $0.8\text{ V}$ 启动、不带输入阻抗调节的常规 Boost）直接连到能量收集器上会瞬间把微弱换能源拉死在 $0\text{ V}$ 短路态。专用 **EH-PMIC** 必须在纳瓦级自身功耗预算下同时解决**超低压冷启动（Cold Start）、最大功率点跟踪（MPPT）与储能过压/欠压门控**三大难题：

```text
+-------------+     +-------------------------------------------------------+     +---------------+
| 换能器      |     |                  专用 EH-PMIC (如 BQ25570 / AEM10941) |     | 无线传感节点  |
| PV / TEG /  |---->| 1. 被动冷启动辅助升压 ---> V_STOR >= 1.8V 唤醒主转换器 |     |               |
| Rectenna /  |     | 2. 主同步 Boost + FOCV MPPT (按 k*V_OC 钳位输入阻抗)   |---->| V_OUT 稳压轨  |
| Piezo+AC/DC |     | 3. 储能充放保护 (V_OV 防过充, V_OK 滞回门控负载上电!)  |     | (MCU + Radio) |
+-------------+     +---------------------------+---------------------------+     +-------+-------+
                                                |                                         ^
                                         [ 超级电容 / 固态薄膜锂电 ]                        |
                                         (攒够原子事务能量才置高 VBAT_OK 唤醒 MCU!) ---------+
```

四款工程界标杆级量产 EH-PMIC 的实测硬指标与适用换能源对照如下：

| 芯片型号 | 适用换能源 | 最低冷启动电压 / 功率 | 稳态最低维持电压 | MPPT 机制与比例系数 | 静态电流 $I_q$ | 集成后级稳压与特点 |
| :--- | :--- | :---: | :---: | :--- | :---: | :--- |
| **TI `BQ25570`** [3] | 光伏、中高温差 TEG | $330\text{ mV}$（典型需 $15\,\mu\text{W}$） | $100\text{ mV}$ | 周期采样开路电压 FOCV（可设 $50\% / 80\%$） | **$488\text{ nA}$** | 内置高效纳米功率同步 Buck（最高 $110\text{ mA}$ 输出） |
| **ADI `ADP5091`** [4] | 光伏、TEG | $380\text{ mV}$（最低 $16\,\mu\text{W}$） | $80\text{ mV}$ | 动态 FOCV 或外部设定点 | **$450\text{ nA}$** | 支持备用一次电池无缝切换（防长夜死机）与 $150\text{ mA}$ LDO |
| **e-peas `AEM10941`** [5] | 室内弱光 PV、微型 TEG | **$380\text{ mV}$ @ 仅 $3\,\mu\text{W}$！** | $50\text{ mV}$ | 固定多档 FOCV（$70\%\text{--}90\%$） | **$400\text{ nA}$** | **$3\,\mu\text{W}$ 极微功率冷启动王牌**，内置双路 LDO（$1.2\text{ V}/1.8\text{--}3.3\text{ V}$） |
| **ADI `LTC3108`** [6] | **极小温差 TEG**（手腕/温水管） | **$20\text{ mV}$**（配 $1:100$ 升压变压器） | $20\text{ mV}$ | 固定低输入阻抗（无动态追踪） | $6\,\mu\text{A}$（由收集侧供） | 耗尽型 MOSFET + 变压器谐振自激，突破硅 CMOS 开启阈值极限 |

---

## 3. 最小可跟手算算例：24 小时能量中性运行（ENO）与间歇计算检查点账本

### 3.1 算例一：室内 $200\text{ lux}$ 无电池 BLE 信标的昼夜能量中性平衡校核

按 Kansal 等人提出的**能量中性运行（Energy-Neutral Operation, ENO）准则** [7]，无电池节点若要实现永续稳态运行，在任意完整环境周期 $T = 24\text{ h} = 86{,}400\text{ s}$ 内，经 PMIC 转换入库的总电能量 $E_{\text{in}}$ 必须覆盖系统负载总能耗 $E_{\text{load}}$ 与储能元件自放电损耗 $E_{\text{leak}}$，且储能缓冲容量 $E_{\text{buf}}$ 必须足以横跨最长连续黑夜 $T_{\text{dark}}$：

$$\int_{0}^{T} \eta_{\text{PMIC}}(t)\,P_{\text{harv}}(t)\,\mathrm{d}t \ge \int_{0}^{T} P_{\text{load}}(t)\,\mathrm{d}t + \int_{0}^{T} V_{\text{cap}}(t) I_{\text{leak}}\,\mathrm{d}t$$

**设定真实工程参数**：
- **收集端**：无窗办公走廊天花板白光 LED 每日照明 $T_{\text{light}} = 10\text{ h}$（照度 $200\text{ lux}$），夜间熄灯全黑 $T_{\text{dark}} = 14\text{ h}$。选用面积 $A = 5.0\text{ cm}^2$ 的室内非晶硅光伏片（在 $200\text{ lux}$ LED 下实测最大功率点输出密度 $p_{\text{PV}} = 13.0\,\mu\text{W/cm}^2$），搭配 e-peas `AEM10941`（在数十微瓦输入档总充电转换效率 $\eta_{\text{in}} = 74\%$，内部高压侧 LDO 供 $1.8\text{ V}$ 轨效率折算入负载侧）；
- **储能端**：选用一颗 $3.8\text{ V} / 0.47\text{ F}$ 低漏电锂离子超级电容（工作电压窗口 $V_{\max} = 3.80\text{ V}$ 至 $V_{\min} = 2.50\text{ V}$，稳态漏电流 $I_{\text{leak}} = 0.80\,\mu\text{A}$，`AEM10941` 自身静态电流 $I_{q,\text{PMIC}} = 0.40\,\mu\text{A}$）；
- **负载端**：Nordic `nRF52840`（内部 DC-DC 开启）挂接温湿度传感器，在 $3.2\text{ V}$ 均值电容轨上休眠底电流 $I_{\text{MCU,sleep}} = 1.50\,\mu\text{A}$，每间隔 $T_{\text{adv}}$ 唤醒广播一帧三信道 $0\text{ dBm}$ BLE 遥测包，单次广播+采样消耗总能量 **$E_{\text{event}} = 48.0\,\mu\text{J}$**。

**逐步核算可持续的最快广播周期 $T_{\text{adv,min}}$ 与夜间过冬裕度**：
1. **计算单日（$10\text{ h} = 36{,}000\text{ s}$）光伏净入库总能量 $E_{\text{in,day}}$**：

    $$P_{\text{PV}} = 5.0\text{ cm}^2 \times 13.0\,\mu\text{W/cm}^2 = 65.0\,\mu\text{W}$$

    $$P_{\text{chg,net}} = \eta_{\text{in}} P_{\text{PV}} = 0.74 \times 65.0\,\mu\text{W} = \mathbf{48.1\,\mu\text{W}}$$

    $$E_{\text{in,day}} = 48.1\,\mu\text{W} \times 36{,}000\text{ s} = \mathbf{1.7316\text{ J}}$$

2. **扣除 24 小时刚性静态底耗 $E_{\text{static,24h}}$**（按储能平均电压 $\bar{V}_{\text{cap}} = 3.20\text{ V}$ 计算）：

    $$I_{\text{static,tot}} = I_{\text{MCU,sleep}} + I_{q,\text{PMIC}} + I_{\text{leak}} = 1.50 + 0.40 + 0.80 = \mathbf{2.70\,\mu\text{A}}$$

    $$P_{\text{static}} = 3.20\text{ V} \times 2.70\,\mu\text{A} = \mathbf{8.64\,\mu\text{W}}$$

    $$E_{\text{static,24h}} = 8.64\,\mu\text{W} \times 86{,}400\text{ s} = \mathbf{0.7465\text{ J}}\; (\text{占去全日总收入的 } 43.1\%!)$$

3. **求解留给无线广播的日净预算与最快可持续周期 $T_{\text{adv}}$**（预留 $20\%$ 安全裕度系数，即只动用 $0.80 E_{\text{in,day}} = 1.385\text{ J}$）：

    $$E_{\text{adv,budget}} = 1.385\text{ J} - 0.7465\text{ J} = \mathbf{0.6388\text{ J}}$$

    每日最多允许广播次数 $N_{\text{max}} = \frac{0.6388\text{ J}}{48.0 \times 10^{-6}\text{ J}} = \mathbf{13{,}308\text{ 次/天}}$，对应最快可持续广播间隔：

    $$T_{\text{adv,min}} = \frac{86{,}400\text{ s}}{13{,}308} = \mathbf{6.49\text{ s}}$$

4. **校核 $14\text{ h}$（$50{,}400\text{ s}$）黑夜超级电容储能是否跌穿 $2.50\text{ V}$**：
    - 若夜间保持每 $6.5\text{ s}$ 广播一次，全夜总耗能：$E_{\text{night}} = \left(8.64\,\mu\text{W} + \frac{48.0\,\mu\text{J}}{6.5\text{ s}}\right) \times 50{,}400\text{ s} = 16.02\,\mu\text{W} \times 50{,}400\text{ s} = \mathbf{0.8076\text{ J}}$；
    - $0.47\text{ F}$ 电容在 $[2.50\text{ V}, 3.80\text{ V}]$ 窗口内的可用总储能为：

        $$E_{\text{cap,usable}} = \frac{1}{2} \times 0.47\text{ F} \times \left(3.80^2 - 2.50^2\right) = 0.235 \times (14.44 - 6.25) = \mathbf{1.925\text{ J}} > 0.8076\text{ J}$$

    不仅轻松撑过 $14\text{ h}$ 长夜，还能连续扛住 **$33.4\text{ h}$** 的周末全天关灯停工而不掉线！

---

### 3.2 算例二：间歇计算（Intermittent Computing）中 FRAM vs Flash 检查点能量与寿命对比

当设备体积受限无法塞下 $0.47\text{ F}$ 大超级电容（例如仅能贴一颗 $47\,\mu\text{F}$ 陶瓷电容的无源 RFID/环境传感标签，单次满充可用能量仅 $\frac{1}{2}\times 47\,\mu\text{F}\times (3.0^2 - 1.8^2) = \mathbf{135\,\mu\text{J}}$）时，一次稍长的边缘卷积推理或加密签名就会中途耗尽电容电量导致 MCU 硬复位。**间歇计算** [8][9] 通过在电压跌至欠压警告线 $V_{\text{warn}}$（即时检查点 Just-In-Time Checkpointing）或任务边界处将程序计数器、寄存器与工作 RAM 冻结进非易失存储器（NVM），下次来电后无缝接续执行。

为什么间歇计算节点**必须采用铁电随机存储器（FRAM，如 TI `MSP430FR5994` [10]）而绝不能用常规片上 NOR Flash**？我们手算保存一次 $2\text{ KB}$（$2048\text{ Bytes}$）运行上下文的真实物理账单：
- **片上 NOR Flash 方案**：写前必须先擦除整页（$2\text{ KB}$ 页擦除耗时 $\approx 12\text{ ms}$，编程耗时 $\approx 10\text{ ms}$，擦写电流 $\approx 4.5\text{ mA}$ @ $3.0\text{ V}$）：

    $$E_{\text{ckpt,Flash}} = 3.0\text{ V} \times 4.5\text{ mA} \times 22\text{ ms} = \mathbf{297\,\mu\text{J}} > 135\,\mu\text{J}\; (\text{还没存完检查点电容就已经死机损坏数据!})$$

    更致命的是 NOR Flash 擦写寿命上限仅 **$10^5$ 次**：若节点在弱能量下每秒充放掉电 $1$ 次，**不到 $28$ 小时（$100{,}000\text{ s}$）Flash 就会彻底磨损报废**！
- **铁电 FRAM（`MSP430FR5994`）方案**：铁电晶体锆钛酸铅（PZT）极化翻转无需擦除、支持按字节线速写入（$8\text{ MHz}$ 总线写 $2048\text{ Bytes}$ 仅耗时 **$0.51\text{ ms}$**，工作电流仅 $1.1\text{ mA}$ @ $3.0\text{ V}$）：

    $$E_{\text{ckpt,FRAM}} = 3.0\text{ V} \times 1.1\text{ mA} \times 0.51\text{ ms} = \mathbf{1.68\,\mu\text{J}}\; (\text{仅为 Flash 的 } \mathbf{1/177}\text{，仅占 } 135\,\mu\text{J} \text{ 电容预算的 } 1.2\%!)$$

    且 FRAM 擦写耐久度高达 **$10^{15}$ 次**，每秒掉电保存 $1$ 次可连续写 **3100 万年**！

---

## 4. 真实失效边界与工程代价

1. **冷启动死锁陷阱（Cold-Start Hysteresis Trap）**：
    几乎所有单电感升压型 EH-PMIC 都存在巨大的**“冷启动功率门槛 vs 稳态维持门槛”落差**。例如 `BQ25570` 一旦储能电容高于 $1.8\text{ V}$，输入只需 $100\text{ mV} / 1\,\mu\text{W}$ 就能高效维持充电；但在储能电容彻底放空（$V_{\text{STOR}} = 0\text{ V}$）的冷启动阶段，内部主控制逻辑无电工作，只能靠极低效率的无源辅助自激电路硬拉，**要求输入端至少提供 $\ge 330\text{ mV}$ 且 $\ge 15\,\mu\text{W}$ 连续功率** [3]。更危险的是：若设计者未用 PMIC 的 `VBAT_OK` 开漏信号配合外部负载开关彻底隔离后级 MCU，MCU 就会在电压刚爬到 $1.6\text{ V}$（上电复位临界区）时提前抢抽几毫安启动电流，把储能轨永远钉死在 $1.6\text{ V}$ 无法越过 $1.8\text{ V}$ 主升压唤醒线！
2. **间歇计算的“写后读幂等性违例（WAR Idempotency Hazard）”与外设状态撕裂**：
    若在非易失 FRAM 中直接原地更新全局变量（如 `acc = acc + 5; flag = 1;`），当代码执行完第一句、`flag = 1` 尚未执行时突然断电，下次来电从最近的检查点重放（Replay）时 `acc = acc + 5` 会被**重复累加第二次**，算出完全错误的物理结果 [8]！此外，虽然 CPU 内存可通过检查点完美恢复，但外部 SPI 加速度计或 LoRa 芯片的内部挥发性状态机已经随断电清零——恢复执行时若不重跑外设寄存器重配置事务，总线上将全是死锁超时。
3. **跨断电期的绝对墙钟时间丢失（Timekeeping Blindness）**：
    一旦储能电容掉穿 RTC 保持电压（$<1.0\text{ V}$），节点彻底丧失对“刚才那次断电究竟持续了 $200\text{ ms}$ 还是 $3$ 个晚上”的感知，导致传感器采样序列失去有效时间戳，甚至重用旧的加密计数器（Nonce Reuse）引发安全漏洞。前沿无电池系统常利用独立高阻小电容的指数衰减残余电压（Remanence Timekeeping，测量区间约 $1\text{--}60\text{ s}$）或上电后向网关请求签名时间同步帧校准。
4. **多源盲目二极管硬并联引发高压源钳死低压源**：
    若将开路电压 $2.5\text{ V}$ 的室内光伏板与开路电压仅 $180\text{ mV}$ 的温差发电片简单通过肖特基二极管并联送入同一颗单通道 PMIC，只要有一丝微光把母线抬高到 $1.8\text{ V}$，温差支路的二极管就永远处于反向截止态，哪怕管道温差能发 $2\text{ mW}$ 也一微瓦都送不进来。异构多源收集必须采用双独立 MPPT 输入通道芯片（如热光双源 PMIC）或分时复用独立升压级 [9]。

---

## 5. 参考文献

1. S. Sudevalayam and P. Kulkarni, "Energy Harvesting Sensor Nodes: Survey and Implications," *IEEE Communications Surveys & Tutorials*, vol. 13, no. 3, pp. 443–461, 2011.
2. F. K. Shaikh and S. Zeadally, "Energy Harvesting in Wireless Sensor Networks: A Comprehensive Review," *Renewable and Sustainable Energy Reviews*, vol. 55, pp. 1041–1054, 2016.
3. Texas Instruments, *BQ25570 Nano Power Boost Charger and Buck Converter for Energy Harvester Powered Applications Datasheet (SLUSBH2C)*, 2019.
4. Analog Devices, *ADP5091/ADP5092 Ultralow Power Energy Harvester PMUs with MPPT and Charge Management Datasheet*, Rev. C, 2019.
5. e-peas Semiconductors, *AEM10941 Solar Energy Harvesting Power Management IC with Ultra-Low Power Cold-Start Datasheet*, Rev. 1.5, 2022.
6. Analog Devices, *LTC3108 Ultralow Voltage Step-Up Converter and Power Manager Datasheet*, Rev. D, 2019.
7. A. Kansal, J. Hsu, S. Zahedi, and M. B. Srivastava, "Power Management in Energy Harvesting Sensor Networks," *ACM Transactions on Embedded Computing Systems (TECS)*, vol. 6, no. 4, Art. 32, 2007.
8. J. Hester and J. Sorber, "The Future of Sensing is Batteryless, Intermittent, and Awesome," in *Proc. 15th ACM Conference on Embedded Network Sensor Systems (SenSys)*, 2017, pp. 1–6.
9. A. Colin, E. Ruppel, and B. Lucia, "A Reconfigurable Energy Storage Architecture for Energy-Harvesting Devices (Capybara)," in *Proc. 23rd ACM International Conference on Architectural Support for Programming Languages and Operating Systems (ASPLOS)*, 2018, pp. 767–781.
10. Texas Instruments, *MSP430FR599x Mixed-Signal Microcontrollers with up to 256 KB FRAM Datasheet (SLASE54D)*, 2021.
