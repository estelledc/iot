# 第七层：综合应用 (Integrated Applications)

## 本层解决的核心工程矛盾

前六层分别解决传感器采集（L1）、空口调制连接（L2）、协议帧与路由（L3）、边缘与云算力调度（L4）、时序与机器学习建模（L5）以及认证加密合规（L6）；到了真实物理世界落地（L7），**没有任何一个行业允许只优化单层指标**，系统架构师必须同时配平四本互相掣肘的跨层硬账本：

1. **高采样原始物理流与极端受限信道/电池预算的矛盾**：旋转机械轴承冲击包络需要 $25.6\text{ kHz}$ 连续采样，环境噪声计权需要 $32\text{ kHz}$ 音频流，医疗穿戴需要多通道 $200\text{–}250\text{ Hz}$ 生理波形；但终端要么靠几百毫安时电池工作数年，要么挂在按字节计费的铱星短报文、窄带 LoRaWAN 或 $1.65\text{ dB/km}$ 衰减的水声信道上——**必须在边缘端用领域物理公式或轻量化模型把 GB/MB 级原始波形压成几十字节的状态摘要或事件帧**。
2. **闭环控制物理稳定性与网络传输延迟/抖动的矛盾**：智能电网 IEC 61850 继电保护跳闸要求 $<3\text{ ms}$，工业 AR 头显防眩晕运动到光子时延要求 $<20\text{ ms}$，远程手术 $1\text{ kHz}$ 力反馈环在 $24\text{ ms}$ 光纤往返延迟下就会注入等效负阻尼诱发机械臂自激振荡，车路协同在 $100\text{ km/h}$ 高速下每增加 $50\text{ ms}$ 时延就多滑行 $1.39\text{ m}$ 盲区。
3. **恶劣现场物理退化与长期免维护可信度的矛盾**：矿井瓦斯催化探头中毒、河道光学溶解氧视窗 14 天长满藻膜、奶牛一次饮入 $20\text{ L}$ 冷水拉崩瘤胃测温基线、全钢集装箱 8 层堆垛形成法拉第屏蔽死区——如果不把传感器自校准、多物理量耦合交叉验证写进系统主流程，后台大模型吃进去的全是漂移脏数据。
4. **任何无线链路都会断联时的本地安全兜底（Fail-Safe）铁律**：大田灌溉电磁阀若因下行丢包关不上会淹毁庄稼，矿井甲烷超限若等云端批复会引发爆炸，远程手术断网若维持末次速度会灼穿脏器——**一切控制类物联网应用必须在最靠近执行器的本地控制器上保留独立硬件看门狗与断网安全状态机**。

本层共收录 **34 篇**端到端领域技术解析与前沿论文精读，按物理场景与跨层约束划分为四大工程板块。

---

## 全层四大应用板块与 34 篇卡片导览

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ 一、工业制造、智能电网与智慧建筑（11 篇）                                    │
│     预测性维护 · 工业数字孪生 · 5G 切片孪生 FL · Neuro-Agentic 安全控制      │
│     CPS 物理结构归因 · 工业 AR/VR · 仓储机器人协同 · 矿山本安监测            │
│     智能电网 GOOSE/PMU · 楼宇 HVAC 热力学控制 · TopoBrick 拓扑零样本预测     │
├──────────────────────────────────────────────────────────────────────────────┤
│ 二、车路协同、低空无人机、智慧城市与供应链物流（12 篇）                      │
│     V2X 协同感知 · 无人机巡检 · 能量感知 MARL 无人机网 · 交通信号优化        │
│     地磁智慧停车 · 室内定位综述 · 6G 智能家居框架 · IoT-Zoo 流量复现         │
│     多传感智慧消防 · UHF RFID 供应链 · 冷链动力学溯源 · 跨境海运双模追踪     │
├──────────────────────────────────────────────────────────────────────────────┤
│ 三、医疗健康（IoMT）与无感居家看护（5 篇）                                   │
│     可穿戴心律与血氧监测 · PVS 形式化验证 FHIR 翻译代码生成                  │
│     可穿戴 EEG 非对称量化与导联压缩 · 远程手术与触觉互联网 · 毫米波居家养老  │
├──────────────────────────────────────────────────────────────────────────────┤
│ 四、农牧生态、城市环境与深远海水下系统（6 篇）                               │
│     FAO-56 智慧农业水肥闭环 · 畜牧颈圈/瘤胃丸精准管理 · 流域在线水质监测     │
│     边缘隐私环境噪声地图 · Argo/DART 海洋浮标网 · 水声与蓝绿光水下通信       │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 一、工业制造、智能电网与智慧建筑（11 篇）

聚焦微秒级同步相量与毫秒级安全联锁、旋转机械高频振动特征解调、物理机理（ODE/RC 热网/图拓扑）与数据驱动融合的数字孪生及闭环能效控制。

| 技术卡片 | 类型 / 难度 | 解决的具体工程问题与跨层核心机制 |
| :--- | :--- | :--- |
| [工业 IoT 预测性维护](papers/iiot-predictive-maintenance.md) | 解析 · 🟠 深入 | 滚动轴承故障特征频率（$\text{BPFO}/\text{BPFI}$）与包络解调、$25.6\text{ kHz}$ 原始流 vs 边缘 FFT/峭度压缩账本、RUL 剩余寿命预测与 ISO 20816/13373 标准锚点 |
| [数字孪生与工业 IoT](papers/digital-twin-iiot.md) | 综述 · 🟠 深入 | ISO 23247 数字孪生四域架构、OPC UA PubSub/TSN 确定性状态同步、物理机理 ODE 降阶模型与实测残差漂移手算账本 |
| [面向 5G IoT 的自适应数字孪生与联邦学习网络切片](papers/adaptive-digital-twin-fl-slicing-iot.md) | 论文 · 🟠 深入 | 用自适应数字孪生映射 eMBB/URLLC/mMTC 切片动态状态，结合通信高效联邦学习削减跨切片控制面梯度同步开销（arXiv:2407.10987） |
| [Neuro-Agentic Control：面向工业 IoT 安全控制的 LLM Agent 框架](papers/neuro-agentic-control-industrial-iot.md) | 论文 · 🔴 前沿 | 结合深度学习异常检测与多智能体 LLM 策略编排，在工业物联网攻击面下实现安全控制规则的生成、校验与响应闭环（arXiv:2607.09076） |
| [Cyber-Physical IoT 系统中的物理启发结构归因](papers/structural-attribution-cyber-physical-iot.md) | 论文 · 🔴 前沿 | 将工业 CPS 物理拓扑图约束注入梯度归因，解决纯黑盒异常检测在多传感器级联故障下“报得出异常、定不准故障源组件”的难题（arXiv:2607.05563） |
| [AR/VR 工业辅助系统](papers/ar-vr-industrial-assistance.md) | 解析 · 🟡 进阶 | 防眩晕运动到光子时延 $\text{MTP} < 20\text{ ms}$ 逐段拆解、6DoF 视觉惯性 SLAM 位姿跟踪、边缘分屏异步时间扭曲（ATW）渲染码率预算 |
| [仓储机器人协同系统](papers/warehouse-robot-coordination.md) | 解析 · 🟡 进阶 | 多智能体路径规划 MAPF（冲突搜索 CBS / 时空网格预约）、运动学制动安全包络公式、Wi-Fi/5G 漫游丢包下的本地激光雷达硬件急停状态机 |
| [矿山安全监测物联网](papers/mine-safety-monitoring.md) | 解析 · 🟡 进阶 | 甲烷爆炸下限（$\text{LEL}=5\%\,\text{CH}_4$）催化燃烧与 NDIR 红外双模检测、井下漏泄同轴电缆/UWB 巷道传播衰减、Ex ia 本安防爆毫瓦级功率红线与断网2秒本地断电闭锁 |
| [智能电网边缘计算](papers/smart-grid-edge.md) | 解析 · 🟠 深入 | IEC 61850 GOOSE $<3\text{ ms}$ 变电站跳闸与 SV 采样值带宽账本、IEEE C37.118.1 同步相量 PMU $1\,\mu\text{s}$ 授时偏差对应相角误差 $\Delta\phi=2\pi f\Delta t$ 与 $\text{TVE}<1\%$ 手算 |
| [智慧建筑能耗优化](papers/smart-building-hvac.md) | 解析 · 🟠 深入 | 建筑围护结构 RC 热动力学微分方程、Fanger PMV/PPD 热舒适度约束、模型预测控制（MPC）/强化学习结合 ASHRAE 135 BACnet 的冷机与新风节能账本 |
| [TopoBrick：建筑 IoT 预测中的 Agentic 拓扑采样](papers/topobrick-building-iot-forecasting.md) | 论文 · 🔴 前沿 | 利用 Brick Schema 本体知识图谱执行智能体拓扑采样，自动筛选高因果相关外生传感变量赋能建筑能耗/负荷零样本时序预测（arXiv:2607.06349） |

### 二、车路协同、低空无人机、智慧城市与供应链物流（12 篇）

覆盖高速移动信道下的协同感知与制动安全裕度、旋翼气动能耗约束下的机载视觉与多机强化学习、城市低功耗基础设施传感及跨洲际多式联运溯源。

| 技术卡片 | 类型 / 难度 | 解决的具体工程问题与跨层核心机制 |
| :--- | :--- | :--- |
| [V2X 与自动驾驶边缘计算](papers/v2x-autonomous-driving.md) | 解析 · 🟠 深入 | 3GPP C-V2X PC5 Mode 4 半持续调度（SPS）vs IEEE 802.11bd、原始激光雷达点云 vs 特征级稀疏协同感知带宽账本、盲区超视距制动安全距离手算与 IEEE 1609.2 验签开销 |
| [无人机 IoT 巡检系统](papers/drone-iot-inspection.md) | 解析 · 🟠 深入 | 多旋翼悬停/前飞推进功率模型、云台相机地面采样距离 $\text{GSD}=\frac{H\cdot p}{f}$ 缺陷像素手算、机载边缘 NPU 实时检出 vs 5G 原图回传链路与航时折算 |
| [面向任务型无人机网络的能量感知多智能体强化学习](papers/energy-aware-marl-drone-networks.md) | 论文 · 🔴 前沿 | 设计个体奖励分解机制与能量感知策略网络，解决多无人机协同通信/覆盖任务中全局奖励稀疏性及规模扩展时的维度爆炸（IEEE IoT-J 2024） |
| [智慧城市交通信号优化](papers/smart-traffic-signal.md) | 解析 · 🟡 进阶 | Webster 最优信号周期公式 $C_0=\frac{1.5L+5}{1-Y}$ 手算、Max-Pressure 排队稳定性证明与深度强化学习相位控制、检测器断联回退黄闪/绿波固定配时机制 |
| [智慧停车系统](papers/smart-parking-system.md) | 解析 · 🟡 进阶 | 三轴 AMR 地磁传感器铁磁扰动状态机与环境温漂基线自适应跟踪、地埋路面射频衰减预算与 LoRaWAN/NB-IoT 锂亚电池多年续航核算 |
| [室内定位技术综述](papers/indoor-positioning-survey.md) | 综述 · 🟢 入门 | RSSI 对数损耗指纹、Wi-Fi 802.11mc FTM 往返测距、BLE 5.1 AoA 天线阵相位差 $\Delta\psi=\frac{2\pi d\sin\theta}{\lambda}$ 与 UWB DS-TWR 消除晶振频偏误差推导及选型账本 |
| [6G 智慧城市时代的智能家居自动化框架再思考](papers/smart-home-automation-6g-cities.md) | 论文 · 🟡 进阶 | 面向 6G 智慧城市融合场景重构家庭网关边缘自治、异构协议互操作（Matter/Thread）与城市电网/安防协同框架（arXiv:2605.16599） |
| [IoT-Zoo：异构设备画像与可复现流量采集框架](papers/iot-zoo-reproducible-traffic-capture.md) | 论文 · 🟠 深入 | 基于轻量级容器编排构建异构物联网设备行为画像与多协议（MQTT/CoAP/HTTP）流量发生器，解决安全评测数据集缺乏确定性可复现实验底座的痛点（arXiv:2606.15653） |
| [智慧消防预警系统](papers/smart-fire-prevention.md) | 解析 · 🟡 进阶 | 双波长光电米氏散射感烟（剔除水汽油烟粒径误报）+ 电化学 CO + 温升速率多模态融合、NB-IoT PSM 休眠唤醒功耗账本与 GB 4715 本地声光硬联动 |
| [智慧供应链 IoT](papers/supply-chain-iot.md) | 解析 · 🟢 入门 | EPCglobal UHF RFID（ISO/IEC 18000-63）反向散射弗里斯链路预算、帧时隙 ALOHA $Q$ 算法防碰撞最优吞吐率 $e^{-1}\approx 36.8\%$ 推导与 EPCIS 事件流追踪 |
| [食品冷链溯源物联网](papers/cold-chain-traceability.md) | 解析 · 🟡 进阶 | 阿伦尼乌斯腐败反应速率方程 $k=A\exp(-E_a/RT)$ 与平均动力学温度 $T_{\text{MKT}}$ 货架期折损手算、GSP/FDA 21 CFR Part 11 防篡改温控审计与冷箱断网环形缓存 |
| [跨境物流 IoT 系统](papers/cross-border-logistics-iot.md) | 解析 · 🟡 进阶 | 钢制集装箱法拉第屏蔽跨门缝天线架构、Magnus 露点方程预警“集装箱雨”结露手算、陆地蜂窝 $\leftrightarrow$ 远洋铱星 SBD/IoT-NTN 22B 位打包 35 天航次能耗账本与 DCSA eBL / IATA 锂电危规边界 |

### 三、医疗健康（IoMT）与无感居家看护（5 篇）

处理微伏级生物电与光学脉搏信号在运动伪影下的提取、低患病率人群贝叶斯假阳性爆炸、医疗协议转换的数学形式化证明，以及非接触隐私监护与双边力反馈稳定性。

| 技术卡片 | 类型 / 难度 | 解决的具体工程问题与跨层核心机制 |
| :--- | :--- | :--- |
| [IoMT 实时健康监测](papers/iomt-health-monitoring.md) | 解析 · 🟠 深入 | 反射式 PPG 双波长比值 $R$ 与深肤色吸收偏差、端侧 SQI 门控削减 $90\%+$ 功耗账本、序贯确认将低患病率人群房颤 $\text{PPV}$ 从 $32.3\%$ 拉回 $89.5\%$ 的贝叶斯推导及 HL7 FHIR R4 合规映射 |
| [医疗 IoT 中结构化数据翻译的形式化验证代码生成](papers/medical-iot-formally-verified-translation.md) | 论文 · 🔴 前沿 | 将 ShinkaEvolve 多岛进化 LLM 循环与 PVS 定理证明器耦合，对脉搏血氧仪 JSON 到 HL7 FHIR 转换代码做全量输入域数学正确性证明，拦截 $62.6\%$ 未验证 LLM 缺陷候选（arXiv:2606.20776） |
| [可穿戴设备 EEG 深度学习模型复杂度压缩](papers/wearable-eeg-compression-iot.md) | 论文 · 🟠 深入 | 基于 TUSZ 癫痫脑电库揭示 ResNet-LSTM 中前端 CNN（13-bit 精度悬崖）与后端 LSTM（8-bit 无损）的非对称量化敏感性，结合 $20\to 8$ 通道导联裁剪实现 $59\%$ 内存缩减与 $5\times$ 加速（arXiv:2606.12742） |
| [远程手术与触觉互联网](papers/remote-surgery-tactile-internet.md) | 解析 · 🟠 深入 | 光纤群速度 $204.4\text{ km/ms}$ 决定的跨省 $24\text{ ms}$ RTT 物理下界、Weber 死区触觉感知编码、5G URLLC 双连接包复制，以及消除延迟等效负阻尼自激振荡的时域无源性控制（TDPA）阻尼手算 |
| [老年人居家看护物联网](papers/elderly-home-care.md) | 解析 · 🟡 进阶 | $60\text{ GHz}$ FMCW 毫米波雷达 $4.0\text{ cm}$ 测距分辨率与胸壁微动相位 $\Delta\phi=\frac{4\pi}{\lambda}\Delta d$ 呼吸心率提取、质心高度+多普勒速度区分真滑倒与猛坐沙发、14 天个人基线泊松 ADL 退化检测 |

### 四、农牧生态、城市环境与深远海水下系统（6 篇）

面向无市电、无光纤、强腐蚀、生物污损乃至水下射频彻底失效的野外与海洋极端物理环境，建立能量自持与物理机理驱动的感知控制网络。

| 技术卡片 | 类型 / 难度 | 解决的具体工程问题与跨层核心机制 |
| :--- | :--- | :--- |
| [智慧农业物联网](papers/smart-agriculture-iot.md) | 解析 · 🟢 入门 | TDR/FDR 土壤介电常数 Topp 方程、FAO-56 Penman-Monteith 日蒸散量 $\text{ET}_0$ 与分区滴灌定额手算、磁保持电磁阀本地脉冲水表硬闭环防丢包跑水、封垄期无人机红边指数 $\text{NDRE}$ 变量追肥 |
| [畜牧养殖精准管理](papers/livestock-precision-management.md) | 解析 · 🟡 进阶 | 颈圈加速度 $1\text{ Hz}$ 反刍频谱熵特征、个体 14 天滚动双变量 Z-score 解耦夜间发情与急性疾病、瘤胃丸饮水骤冷剥离与 $433\text{ MHz}$ 穿体通信、$12.16\,\mu\text{A}$ 耳标多年续航 vs GNSS 功耗陷阱手算 |
| [水质监测物联网系统](papers/water-quality-monitoring.md) | 解析 · 🟡 进阶 | pH 能斯特方程冬季低温斜率漂移与 $<85\%$ 效率报废门限手算、荧光猝灭法溶解氧 Stern-Volmer 机理、冬季 10 天连阴雨太阳能+磷酸铁锂低温防析锂供电核算、多参数协变区分真污染团与单探头污损 |
| [环境噪声监测物联网](papers/environmental-noise-monitoring.md) | 解析 · 🟡 进阶 | I2S 数字 MEMS 麦克风 dBFS 到物理 dB SPL 定标、IEC 61672 A/C 计权与声能量积分 $L_{\text{Aeq}, T}$ 手算（纠偏相差 $26\text{ dB}$ 的分贝算术平均错误）、边缘毫秒销毁语音压降 $160{,}000\times$ 流量及 ISO 9613-2 峡谷地图 |
| [海洋浮标传感网络](papers/ocean-buoy-sensor-network.md) | 解析 · 🟡 进阶 | Argo 剖面浮标在 $2000\text{ m}$ 深海顶着 $20.25\text{ MPa}$ 静水压排油做功（占全周期能耗 $66\%$）与 $4.4\text{ 年}$ 一次锂电账本、海冰规避 ISA 算法，以及 DART $5000\text{ m}$ 海底石英测压分辨 $1\text{ mm}$ 海啸长波与 3 分钟水声-铱星链路 |
| [水下通信与探测技术](papers/underwater-communication.md) | 解析 · 🟡 进阶 | 海水 $\sigma=4\text{ S/m}$ 下 $2.4\text{ GHz}$ 射频 $1690\text{ dB/m}$ 趋肤深度死局、Thorp 声吸收公式证明 $12\text{ kHz}$ vs $50\text{ kHz}$ 的距离—带宽乘积天花板、宽带多普勒时间伸缩与 $0.67\text{ s/km}$ 传播延迟对 OFDM/CSMA 的改造及蓝绿光 AUV 数据骡子 |

---

## 典型极端场景的跨层（L1→L6）定量约束横评

把不同行业的代表性系统摆在同一张工程账本上，能直观看到应用场景如何反向锁死每一层的技术选型：

| 应用系统 | L1 采样率与物理观测量 | L2/L3 空口协议与净荷预算 | 端到端时延天花板 | L4/L5 边缘核心算法 | 供电硬约束 | L6 安全合规与断网兜底（Fail-Safe） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **智能电网保护与相量（[`smart-grid-edge`](papers/smart-grid-edge.md)）** | 互感器波形 $4\text{–}12.8\text{ kHz}$，GPS/PTP 授时偏差 $<1\,\mu\text{s}$ | IEC 61850-9-2 SV / GOOSE 二层组播直通（跳开 IP/TCP） | **GOOSE 跳闸 $<3\text{ ms}$**；PMU 相量 $20\text{–}50\text{ ms}$ | 离散傅里叶同步相量（$\text{TVE}<1\%$）与行波故障测距 | 变电站直流屏常供 + 蓄电池组 | IEC 62351 报文认证；通道中断由本地微机继电保护装置独立完成差动/过流跳闸 |
| **远程手术力控（[`remote-surgery-tactile-internet`](papers/remote-surgery-tactile-internet.md)）** | 6 轴力/位姿 **$1\text{ kHz}$** + 双路 1080p60 3D 内窥镜 | 5G URLLC 免授权 CG + PDCP 双路包复制，$64\text{ B}$ 触觉帧（Weber 压缩 $>80\%$） | 同城毫秒级；跨省千公里光纤受限于 **$20\text{–}30\text{ ms}$ RTT** | 时域无源性控制（TDPA）动态阻尼注入防自激振荡 | 手术室双路市电 + 在线式医疗 UPS | 医疗器械专网切片隔离；连续丢包 $>5\text{–}10\text{ ms}$ 从端 PLC 立即锁死夹钳并切断高频电刀，床旁主刀接管 |
| **车路协同感知（[`v2x-autonomous-driving`](papers/v2x-autonomous-driving.md)）** | 64/128 线激光雷达 $10\text{ Hz}$ + 多目相机 + 毫米波雷达 | C-V2X PC5 Mode 4 SPS 直连或 5G-V2X，稀疏 BEV 特征帧替代原始点云 | 碰撞预警与协同感知 **$<20\text{–}50\text{ ms}$** | 置信度引导空间稀疏特征融合（如 Where2comm） | 车载高压/低压电瓶常供（算力受热功耗百瓦约束） | IEEE 1609.2 ECDSA 硬件加速验签与假名证书轮换；RSU 失联或高延迟时无缝退回单车传感器安全包络 |
| **可穿戴医疗（[`iomt-health-monitoring`](papers/iomt-health-monitoring.md)）** | 多波长 PPG $25\text{–}100\text{ Hz}$、干电极单导 ECG $250\text{ Hz}$、EEG $200\text{ Hz}$ | BLE 5.x GATT（每 5 分钟 $64\text{ B}$ 摘要，异常补传 $15\text{ KB}$ 波形）$\to$ HTTPS FHIR R4 | 危急跌倒/室速秒至数十秒级；房颤序贯确认分钟级 | 端侧 SQI 信号质量门控 + 非对称混合精度量化（如 16-bit CNN + 8-bit LSTM） | **$300\text{ mAh}$ 穿戴锂电**（传感通信均摊须压至 $1\text{–}2\text{ mW}$） | HIPAA/个保法最小必要留存与 FDA PCCP 模型变更锁；手机断连回退手表 eSIM 直呼与本地 $85\text{ dBA}$ 求救报警 |
| **大田水肥闭环（[`smart-agriculture-iot`](papers/smart-agriculture-iot.md)）** | 分层 FDR 土壤介电水分与微气象站（$15\text{–}30\text{ min}$/次） | LoRaWAN Class A/C（`CN470`/`EU868`，$16\text{ B}$ 载荷，空口 $0.37\text{ s}$） | 分钟至小时级延迟不敏感 | FAO-56 Penman-Monteith 蒸散水平衡与 NDRE 红边处方图 | 单节 `ER18505` 锂亚电池自持 **$5\text{–}8\text{ 年}$**（均摊 $\approx 35\,\mu\text{A}$） | 下发 `{定额水量, 最大时长}` 原子事务包；开阀前先校核关阀电容电压，本地脉冲水表计满即硬关阀防跑水 |
| **Argo 深海剖面浮标（[`ocean-buoy-sensor-network`](papers/ocean-buoy-sensor-network.md)）** | $0\text{–}2000\text{ m}$ 泵控 CTD（$\pm 0.002\,^\circ\text{C}$）每 $10\text{ 天}$ 一条千层剖面 | Iridium SBD / RUDICS 极轨卫星（海面仅暴露 $<20\text{ min}$ 传完 $8\text{ KB}$） | 实时气象同化 $<12\text{–}24\text{ h}$（DART 海啸告警 **$<3\text{ min}$**） | 海冰冰点温度规避（ISA）与 OW 深海恒温盐水团延迟漂移校准 | **$900\text{ Wh}$ 一次锂亚电池包支撑 $4.4\text{ 年}$**（$20\text{ MPa}$ 排油占 $66\%$ 能耗） | 全球 GDAC 19 项实时自动质控标记；头顶检测到海冰立即中止冲顶反向下潜缓存数据，待融冰期补发 |

---

## 按工程诉求选读路线

- **硬实时控制与毫秒级确定性闭环主线**：
  [智能电网边缘计算](papers/smart-grid-edge.md) → [V2X 与自动驾驶边缘计算](papers/v2x-autonomous-driving.md) → [远程手术与触觉互联网](papers/remote-surgery-tactile-internet.md) → [AR/VR 工业辅助系统](papers/ar-vr-industrial-assistance.md) → [仓储机器人协同系统](papers/warehouse-robot-coordination.md)
- **毫瓦级电池数年续航与野外/极端物理信道主线**：
  [智慧农业物联网](papers/smart-agriculture-iot.md) → [畜牧养殖精准管理](papers/livestock-precision-management.md) → [跨境物流 IoT 系统](papers/cross-border-logistics-iot.md) → [海洋浮标传感网络](papers/ocean-buoy-sensor-network.md) → [水下通信与探测技术](papers/underwater-communication.md)
- **高噪弱信号边缘特征压缩与端侧 AI 落地主线**：
  [工业 IoT 预测性维护](papers/iiot-predictive-maintenance.md) → [环境噪声监测物联网](papers/environmental-noise-monitoring.md) → [IoMT 实时健康监测](papers/iomt-health-monitoring.md) → [可穿戴设备 EEG 深度学习模型复杂度压缩](papers/wearable-eeg-compression-iot.md) → [老年人居家看护物联网](papers/elderly-home-care.md)
- **高可信数字孪生、LLM/Agent 安全编排与形式化验证前沿主线**：
  [数字孪生与工业 IoT](papers/digital-twin-iiot.md) → [自适应数字孪生与联邦学习网络切片](papers/adaptive-digital-twin-fl-slicing-iot.md) → [Cyber-Physical IoT 物理启发结构归因](papers/structural-attribution-cyber-physical-iot.md) → [TopoBrick 建筑拓扑零样本预测](papers/topobrick-building-iot-forecasting.md) → [Neuro-Agentic 工业安全控制](papers/neuro-agentic-control-industrial-iot.md) → [医疗数据翻译的形式化验证代码生成](papers/medical-iot-formally-verified-translation.md)

---

## 与上下游各层的接口关系

- **向下游全栈（[第一层：感知硬件](../foundation/index.md) · [第二层：无线接入](../connectivity/index.md) · [第三层：网络协议](../network/index.md)）提出定量边界**：传感器采样位宽、电极老化特性、电磁趋肤深度、空口占空比以及帧头字节税，只有放到具体行业场景的物理方程（如能斯特方程、Thorp 水声吸收公式、FAO-56 蒸散方程）里才能算出真实合格线。
- **调用并约束中台算力与算法（[第四层：计算平台](../computing/index.md) · [第五层：边缘智能](../intelligence/index.md) · [第六层：安全与隐私](../security/index.md)）**：解释了为什么端侧不能无脑套全网 INT8 量化（EEG 浅层卷积 13-bit 悬崖）、为什么低基础患病率人群单窗 99% 特异度仍会产生 67% 假警报、以及为什么 LLM 生成的网关协议转换脚本必须套上定理证明器才能进医院。
- **向 [第八层：前沿探索](../frontier/index.md) 延伸开放问题**：无源反向散射环境供能、6G 空天地海一体化直连、具身智能物理交互与高风险信息物理系统的可验证 AI 控制，均脱胎于本层尚未完全闭环的工程痛点。
