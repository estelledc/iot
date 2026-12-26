---
schema_version: '1.0'
id: elderly-home-care
title: 老年人居家看护物联网
layer: 7
content_type: technical_analysis
difficulty: intermediate
reading_time: 25
prerequisites:
  - wearable-sensors
  - mmwave-radar-sensing
tags:
  - 智慧养老
  - 跌倒检测
  - ADL
  - 毫米波雷达
  - 隐私保护
  - 边缘计算
  - 非侵入监测
---
# 老年人居家看护物联网

独居老人跌倒后最致命的风险往往不是撞击瞬间的骨折，而是**倒地无法自行爬起（Long Lie）**：Tinetti 等人在《JAMA》队列研究中发现，社区老人非致命跌倒后有近半数无法独立起身，倒地滞留超过 $1\text{ 小时}$ 会迅速引发横纹肌溶解、失温、脱水与吸入性肺炎，半年内死亡率显著飙升 [1]。然而传统看护方案在真实家庭中面临双重失效：卫生间湿滑地面是跌倒最高发区，但老人在洗澡和夜间起夜时恰恰会摘掉智能手环（穿戴依从性断裂），而拉绳报警器在晕厥或髋部骨折无法挪动时够不着；若在卧室与卫生间安装 RGB 摄像头做视觉跌倒识别，又会因裸露隐私遭遇强烈抵触而被遮挡或拔电。

老年人居家看护物联网的核心工程目标，是在**不采集可见光图像、不强迫 24 小时佩戴充电设备**的隐私与依从性硬约束下，利用 $60\text{ GHz}$ 毫米波调频连续波（FMCW）雷达与低侵入环境传感网实现被动式跌倒判别、微动呼吸心率提取及日常活动能力（Activities of Daily Living, ADL）退化预警。

---

## 1 感知模态选型与物理分辨率边界（L1）

按隐私侵入度从低到高，居家看护采用三级互补传感架构（遵循“能用环境开关量就不采轨迹，能用毫米波点云就不上摄像头”的最小侵入准则 [2]）：

| 隐私层级 | 传感器硬件与安装位置 | 物理观测量与采样率 | 覆盖能力与固有盲区 |
| :--- | :--- | :--- | :--- |
| **L1 极低侵入（二值/标量）** | 门磁干簧管（入户门/冰箱/药盒）、红外热释电 PIR（走廊）、智能插座功率计（电饭煲/水壶）、流量开关 | 开关跳变事件、有功功率（$1\text{ Hz}$） | 纽扣电池续航 $2\text{–}5\text{ 年}$，可刻画作息节律（ADL），但**无法识别原地跌倒**（PIR 对静止倒地人体无输出） |
| **L2 非接触微动（中低侵入）** | **$60\text{ GHz}$ FMCW 毫米波雷达**（卫生间/卧室顶装或壁装，如 TI IWR6843）；床垫下 **PVDF 压电薄膜带** | 雷达距离-多普勒-角度三维点云（$10\text{–}20\text{ fps}$）与胸腔微位移相位；压电心冲击图 BCG（$100\text{ Hz}$） | 穿透衣物与水汽、全黑可用、零可见光图像；雷达有效半径 $4\text{–}6\text{ m}$，受金属镜面多径与大型宠物干扰 |
| **L2 穿戴惯性（中等侵入）** | 腕带或胸前吊坠（6 轴 MEMS IMU + BLE 5.x + 紧急按键） | 三轴加速度/角速度（$50\text{–}100\text{ Hz}$） | 覆盖户外散步与跨房间连续追踪；短板是**洗澡摘除与忘记充电** |

---

## 2 端到端跨层系统架构与隐私边缘闭环（L1→L6）

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ L1/L2 房间级非接触与环境传感网                                               │
│  ├── 卫生间/卧室: 60 GHz FMCW 雷达 (片上 DSP 跑 3D-FFT + CFAR 点云聚类, UART)│
│  ├── 床垫下: PVDF 压电带 ──► IIR 分离 0.1-0.5Hz 呼吸波与 0.8-15Hz 心冲击 BCG │
│  └── 厨房/走廊/入户门: Zigbee 3.0 / Thread 门磁、水表脉冲、计量插座          │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ 本地局域总线 (雷达原始 ADC 绝不出房间，仅传点云/状态)
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ L4 家庭看护边缘主机 (ARM Cortex-A53 + 本地 SQLite 环形库 + UPS 锂电备电 12h) │
│  1. 雷达跌倒运动学状态机: 质心高度 z_c 骤降 + 垂直多普勒峰值 + 15s 地面静止  │
│  2. 14 天滚动个性化 ADL 基线: 起床延迟、如厕超时(>30min)、厨房零开火异常检测 │
│  3. 30 秒本地语音/蜂鸣交互确认窗 ("检测到异常，若无需救助请按任意键或应答") │
└───────────────────────────────┬──────────────────────────────────────────────┘
                                │ L3/L6 双通道高可用上行 (家庭宽带 Wi-Fi 主路 + 4G Cat.1 备份)
                                │ TLS 1.3 加密 JSON 事件 + 每 5 分钟设备链路存活心跳
                                ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ L6 分级响应闭环：家属 App 强提醒 ──(超时2min未接)──► 自动语音外呼 ──► 社区网格/120│
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 3 核心机制与不跳步手算算例

### 3.1 算例一：$60\text{ GHz}$ FMCW 毫米波雷达的测距分辨率、呼吸心率相位与跌倒判据

设卫生间壁装一颗工作在 $f_0 = 60\text{ GHz}$ 免许可频段的 3 发 4 收（3T4R，虚拟 12 天线阵）FMCW 雷达（如 TI IWR6843 [4]），调频带宽 $B = 3.75\text{ GHz}$，电磁波真空传播速度 $c = 3.0 \times 10^8\text{ m/s}$：

1. **物理波长与距离分辨率**：

$$
\lambda = \frac{c}{f_0} = \frac{3.0 \times 10^8\text{ m/s}}{60 \times 10^9\text{ Hz}} = 5.0 \times 10^{-3}\text{ m} = 5.0\text{ mm}
$$

$$
\Delta R = \frac{c}{2B} = \frac{3.0 \times 10^8\text{ m/s}}{2 \times 3.75 \times 10^9\text{ Hz}} = 0.04\text{ m} = 4.0\text{ cm}
$$

   $4.0\text{ cm}$ 的距离单元分辨率足以在三维空间中将老人躯干散射点云与地板、马桶等静态背景杂波（经静态杂波滤除 MTI 后）清晰剥离。

2. **非接触呼吸与心率提取的相位灵敏度手算**：
   当老人静卧或倒地静止时，胸壁随呼吸与心跳发生微小径向位移 $\Delta d(t)$，中频差拍信号（Beat Signal）在同一距离门上的相位变化为：

$$
\Delta\phi(t) = \frac{4\pi}{\lambda}\Delta d(t)
$$

   - **平静呼吸**：胸廓起伏典型幅值 $\Delta d_{\text{resp}} = 3.0\text{ mm}$，对应相位摆幅：

$$
\Delta\phi_{\text{resp}} = \frac{4\pi}{5.0\text{ mm}} \times 3.0\text{ mm} = 2.4\pi\text{ rad} = 432^\circ
$$

     超过整整一个圆周（需做 $\pm\pi$ 相位解缠绕 Phase Unwrapping），经 $0.1\text{–}0.5\text{ Hz}$（对应 $6\text{–}30\text{ 次/分钟}$）带通滤波即可极高信噪比提取呼吸率，并直接区分“倒地后仍有自主呼吸”与“呼吸骤停” [5]。
   - **心脏搏动**：胸壁微动幅值仅 $\Delta d_{\text{hr}} = 0.25\text{ mm}$，对应相位摆幅：

$$
\Delta\phi_{\text{hr}} = \frac{4\pi}{5.0\text{ mm}} \times 0.25\text{ mm} = 0.2\pi\text{ rad} = 36^\circ
$$

     在 $5.0\text{ mm}$ 短波长放大下，$0.25\text{ mm}$ 微位移仍能产生 $36^\circ$ 的显著相位调制（若改用 $2.4\text{ GHz}$ Wi-Fi 信号，$\lambda = 125\text{ mm}$，同样心跳仅产生 $1.44^\circ$ 相位变化，极易淹没在相位噪声中），经 $0.8\text{–}2.0\text{ Hz}$ 带通滤波与呼吸谐波抑制即可估计静息心率 [5]。

3. **真实跌倒 vs “猛坐沙发/弯腰捡物”的三阶段运动学判别**：
   单靠穿戴加速度计峰值（如 $\|\mathbf{a}\| > 3.5g$）会把猛坐硬木沙发误判为跌倒 [3]。雷达点云跟踪躯干能量加权质心高度 $z_c(t)$ 与垂直多普勒速度 $v_z(t)$ 构造联合判据：
   - **真实滑倒**：直立态 $z_c(0) \approx 1.05\text{ m}$ $\to$ 失衡下落 $0.45\text{ s}$ 内垂直峰值速度 $v_z = -2.6\text{ m/s}$ $\to$ 触地后质心稳定在地板层 **$z_c < 0.28\text{ m}$** 且水平包围盒长宽比变为扁平态，持续 **$15\text{ s}$** 未恢复至 $>0.55\text{ m}$ $\implies$ 判定为一级跌倒事件；
   - **猛坐沙发**：虽然下落瞬时速度可达 $v_z = -1.2\text{ m/s}$，但质心最终停留在坐姿高度 **$z_c \approx 0.62\text{–}0.70\text{ m}$**（远高于地面阈值 $0.28\text{ m}$）；
   - **蹲下系鞋带/捡东西**：质心降至 $0.35\text{–}0.45\text{ m}$，但垂直下落速度平缓（$|v_z| < 0.9\text{ m/s}$），且伴随持续上肢微多普勒活动并在十余秒内起身恢复。

### 3.2 算例二：基于泊松过程与个人基线的 ADL 早期退化检测

医学 Katz ADL 量表关注进食、洗漱、如厕、移动等基础自理能力 [6]。不同老人的作息差异极大（有人凌晨 05:00 起床做早饭，有人 08:30 起床），硬写全国统一报警时间必遭弃用。

边缘主机在部署前 14 天统计个体每日首次离床时刻 $\mu_{\text{wake}} \pm \sigma_{\text{wake}}$、日均厨房有功功率（$>300\text{ W}$ 持续 $>5\text{ min}$ 记为一次热食准备）计数及夜间如厕次数 $\lambda_{\text{night}}$：
- **急性滞留告警（分钟级）**：老人夜间触发卫生间门磁与雷达入室事件后，若在卫生间内驻留超过 $\max(30\text{ min},\; \mu_{\text{bath}} + 4\sigma_{\text{bath}})$ 且微动量持续低迷（如厕晕厥、脑卒中或马桶起身无力），无需满足跌倒落体速度阈值，同样触发二级本地语音询问与家属告警。
- **亚急性功能退化提示（周级）**：若夜间起夜次数从个人 14 天基线均值 $\lambda_0 = 1.2\text{ 次/夜}$ 连续 5 夜攀升至 $\ge 4\text{ 次/夜}$，泊松尾概率：

$$
P(K \ge 4 \mid \lambda_0 = 1.2) = 1 - e^{-1.2}\sum_{k=0}^{3}\frac{1.2^k}{k!} = 1 - 0.3012 \times (1 + 1.2 + 0.72 + 0.288) \approx 0.0338
$$

连续 5 夜独立发生的概率低于 $0.0338^5 \approx 4.4 \times 10^{-8}$，系统向子女推送低优先级慢病关注提示（提示排查尿路感染、前列腺增生或心衰夜尿增多，而非半夜拉响急救警报）。

---

## 4 真实失效边界与部署工程代价

1. **淋浴水幕与卫生间瓷砖镜面多径鬼影（Multipath Ghosting）**：
   花洒喷出的密集水滴在 $60\text{ GHz}$ 下会产生强多普勒散射簇，同时狭小卫生间的湿瓷砖墙面与玻璃隔断形成二次镜面反射，在墙外虚像位置生成“幽灵点云（Ghost Target）”。安装时必须将雷达置于淋浴喷头直接喷射锥区之外的斜上方顶角，并在固件内写入房间静态三维边界框（Bounding Box ROI）裁掉墙外镜像点。
2. **宠物干扰与双人同住身份混叠**：
   地面跑动的大型犬质心高度恰好处于 $z_c < 0.35\text{ m}$ 的跌倒判定区——若仅看地面点云高度会频繁误报，必须强制绑定“**状态转移因果链**”（必须先跟踪到 $z_c > 0.85\text{ m}$ 的成人直立航迹，并在同一航迹 ID 上观测到连续高速下坠，绝不对凭空出现在地面的低矮目标报警）。当老两口同住或保姆在场时，纯环境传感器无法区分“谁没去厨房、谁夜间起夜 5 次”，需辅以超低功耗 BLE 胸牌/腕带 RSSI 或雷达多航迹分离。
3. **停电断网与告警链路单点断裂（救命系统的阿喀琉斯之踵）**：
   许多火灾、台风或冬季取暖跳闸场景下，市电中断会导致光猫、Wi-Fi 路由器与顶装雷达同时断电失效。合格的居家看护主机**必须内置 4G Cat.1 / NB-IoT 独立蜂窝模组（不依赖家庭路由器）与至少 $8\text{–}12\text{ 小时}$ 锂电池 UPS 备电**，云端对主机执行 $5\text{ 分钟}$ 周期存活心跳监控——连续丢失 3 次心跳即向家属推送“设备离线/疑似停电”运维告警，严禁静默失联。

---

## 参考文献

[1] M. E. Tinetti, W.-L. Liu, and E. B. Claus, "Predictors and Prognosis of Inability to Get Up After Falls Among Elderly Persons," *JAMA*, vol. 269, no. 1, pp. 65–70, Jan. 1993.
[2] P. Rashidi and A. Mihailidis, "A Survey on Ambient-Assisted Living Tools for Older Adults," *IEEE Journal of Biomedical and Health Informatics*, vol. 17, no. 3, pp. 579–590, May 2013.
[3] A. Sucerquia, J. D. López, and J. F. Vargas-Bonilla, "SisFall: A Fall and Movement Dataset," *Sensors*, vol. 17, no. 1, Art. no. 198, Jan. 2017.
[4] Texas Instruments, *IWR6843 Single-Chip 60- to 64-GHz mmWave Sensor Datasheet (SWRS219F)* & *Vital Signs 68xx Developer's Guide*, 2022.
[5] M. Alizadeh, G. Shaker, J. C. M. De Almeida, P. P. Morita, and S. Safavi-Naeini, "Remote Monitoring of Human Vital Signs Using mm-Wave FMCW Radar," *IEEE Access*, vol. 7, pp. 54958–54967, 2019.
[6] S. Katz, A. B. Ford, R. W. Moskowitz, B. A. Jackson, and M. W. Jaffe, "Studies of Illness in the Aged: The Index of ADL: A Standardized Measure of Biological and Psychosocial Function," *JAMA*, vol. 185, no. 12, pp. 914–919, Sep. 1963.
[7] J. A. Kaye et al., "Intelligent Systems for Assessing Aging Changes: Home-Based, Unobtrusive, and Continuous Assessment of Aging," *Journals of Gerontology Series B*, vol. 66B, suppl. 1, pp. i180–i190, Jul. 2011.
