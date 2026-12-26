---
schema_version: '1.0'
id: v2x-autonomous-driving
title: V2X 与自动驾驶边缘计算
layer: 7
content_type: technical_analysis
difficulty: advanced
reading_time: 32
prerequisites:
  - v2x-security
  - smart-traffic-signal
tags:
- V2X
- C-V2X
- MEC
- 自动驾驶
- 协同感知
- 任务卸载
- ADAS
- NR-V2X
---
# V2X 与自动驾驶边缘计算

在城市无保护左转或路侧大巴停靠遮挡的十字路口，单车智能面临一道绕不开的几何物理墙：车载 128 线激光雷达与双目相机只能接收视线（Line-of-Sight, LOS）光子，毫米波雷达虽能借助底盘多径看到少量反射，却无法在车流密集的交叉口稳定分离被遮挡的横穿电动车或行人。当自车以 $72\text{ km/h}$（$20\text{ m/s}$）接近盲区路口而有效视距被压缩到 $18\text{ m}$ 以内时，即使车载 Orin 级计算平台（$254\text{ TOPS}$）实现零误检，剩余物理距离也小于轮胎摩擦极限决定的制动停车距离。

车联网（Vehicle-to-Everything, V2X）与多接入边缘计算（Multi-access Edge Computing, MEC）要解决的正是**超视距盲区补全**与**多视角时空对齐融合**：通过车车直连（V2V）和车路直连（V2I）把路侧高点传感器或前车的感知信息在数十毫秒内注入自车世界模型，同时恪守一条工程铁律——无线链路永远可能丢包抖动，车端安全制动底线必须在断网时独立闭环。

---

## 1 全栈链路与四种 V2X 通信模式

从物理传感到车载线控执行，V2X 协同自动驾驶横跨物联网六层：

1. **L1 传感与授时层**：车载/路侧激光雷达（典型帧率 $10\text{ Hz}$，单帧 $1.2\times 10^5$ 点）、相机（$30\text{ Hz}$）、毫米波雷达（$20\text{ Hz}$），配合 GNSS PPS 脉冲或 IEEE 1588v2 PTP 网络授时把各节点时钟误差压在 $< 1\text{ ms}$ 内（车速 $120\text{ km/h} = 33.33\text{ m/s}$ 时，$10\text{ ms}$ 时间偏差直接导致 $0.33\text{ m}$ 的目标空间配准错位）。
2. **L2/L3 直连与蜂窝网络层**：短距直连走 $5.9\text{ GHz}$ 频段 PC5 侧链（Sidelink）或 IEEE 802.11p/bd，无需基站中转；广域与 MEC 接入走 4G/5G Uu 空口。
3. **L4/L5 消息编码与边缘融合层**：应用层消息按 ASN.1 UPER 紧凑编码封装基本安全消息（BSM/CAM）、信号灯相位时序（SPaT）或协同感知消息（CPM），路侧 MEC 执行多源三维空间变换与特征级融合。
4. **L6 安全验签与降级层**：遵循 `IEEE Std 1609.2-2022` 对每帧广播附加椭圆曲线数字签名（ECDSA），车端按消息龄期（Age of Information, AoI）与运动学一致性实时执行采信或回退。

3GPP `TS 22.186`（Release 15/16）对增强型 V2X（eV2X）四大类场景给出了硬性空口与端到端指标门槛 [1]：

| 通信模式 / eV2X 场景 | 交互链路 | 典型载荷内容 | 端到端最大时延 | 可靠性门槛 | 数据速率需求 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **V2V 基础安全 / 编队行驶（Platooning）** | PC5 Sidelink | 位置、速度、加速度、制动踏板状态 | $10\text{–}25\text{ ms}$ | $90\%\text{–}99.99\%$ | $50\text{–}65\text{ Mbps}$（含视频共享） |
| **V2V / V2I 扩展传感（Extended Sensors）** | PC5 / Uu | 稀疏点云特征、3D 边界框集合（CPM） | $3\text{–}100\text{ ms}$（高自动化等级 $\le 10\text{ ms}$） | $99.9\%\text{–}99.999\%$ | $10\text{–}1000\text{ Mbps}$ |
| **V2I 路口管控（SPaT / MAP）** | PC5 / Uu | 车道拓扑、当前灯色、剩余绿灯秒数 | $\le 100\text{ ms}$ | $99\%$ | $10\text{–}500\text{ kbps}$ |
| **V2N 远程驾驶（Remote Driving）** | 5G Uu | 多路 H.265 车载环视视频上行 + 控制指令下行 | $\le 5\text{ ms}$（空口单向） | $99.999\%$ | 上行 $\ge 25\text{ Mbps}$，下行 $1\text{ Mbps}$ |

> **V2P（车对弱势交通参与者）定位瓶颈**：手机双频 GNSS 在城市峡谷的水平误差常达 $3\text{–}8\text{ m}$，若直接用于自动紧急制动（AEB）会导致频繁幽灵刹车；现阶段 V2P 主要作为盲区碰撞预警（提示驾驶员或预充制动液压），高精度闭环需结合路侧视觉/雷达或 UWB 测距。

---

## 2 空口竞争机制对比：C-V2X PC5 Mode 4 SPS vs IEEE 802.11bd

V2X 直连通信的核心挑战是在**无基站调度（Out-of-Coverage）**的高速移动车流中，既要避免多车同时发射撞包，又不能引入握手建链延迟。两条国际标准路线采取了截然不同的媒体访问控制（MAC）机制 [2][3][4]。

### 2.1 C-V2X PC5 Mode 4 基于感知的半持续调度（SPS）

3GPP Release 14（`TS 36.213` / `TS 36.321`, 2017）定义了 LTE-V2X PC5 Mode 4 分布式资源分配算法，车端车载单元（OBU）利用车联网安全消息**周期性广播**（如 $10\text{ Hz}$，周期 $T_{\text{rsvp}} = 100\text{ ms}$）的规律，按“过去 $1\text{ s}$ 监听预测未来占用”的四步状态机自主选资源：

1. **输入（感知窗口监听）**：终端在长度 $1000\text{ ms}$ 的历史感知窗内持续解码其他车辆侧链控制信息（SCI）中的资源预留字段，并测量每个“子帧 $\times$ 子信道”单子帧资源（CSR）上的参考信号接收功率（S-RSRP）与总接收信号强度（S-RSSI）。
2. **第一轮剔除（排除已声明占用与半双工盲区）**：在选择窗口 $[n+T_1, n+T_2]$（其中 $T_1 \le 4\text{ ms}$，$20\text{ ms} \le T_2 \le 100\text{ ms}$ 由业务时延预算决定）内，凡是被他车 SCI 声明将在该时刻继续占用且实测 S-RSRP 超过门限 $\gamma_{\text{th}}$ 的候选资源全部剔除；若剩余可用候选资源不足总候选集 $M_{\text{total}}$ 的 $20\%$，门限 $\gamma_{\text{th}}$ 每次上调 $3\text{ dB}$ 重新筛选，直至候选池占比 $\ge 20\%$。
3. **第二轮排序与随机选取**：对入围候选资源按历史窗口周期位置上的平均 S-RSSI 由低到高排序，取干扰能量最低的前 $20\%$ 组成最终清洁资源池，从中**等概率随机挑选一个资源**发射，并初始化重选计数器 $C_{\text{resel}} \in [5, 15]$（对应 $100\text{ ms}$ 周期时均匀随机生成）。
4. **输出（半持续占用与概率续约）**：此后每隔 $T_{\text{rsvp}}$ 在同一相对时频块发送，每发一帧令 $C_{\text{resel}} \leftarrow C_{\text{resel}} - 1$；归零时以保持概率 $p_{\text{keep}} \in [0, 0.8]$ 决定继续沿用原资源，或以 $1 - p_{\text{keep}}$ 触发新一轮感知重选。

3GPP Release 16 NR-V2X PC5 Mode 2（`TS 38.214`, 2020）在此基础上补齐了**非周期突发消息**（如协同感知特征帧或紧急变道请求）的短感知重评估机制（Re-evaluation / Pre-emption）以及面向单播/组播的物理侧链反馈信道（PSFCH）HARQ 重传 [2]。

### 2.2 C-V2X（LTE/NR-V2X）与 IEEE 802.11bd-2022 硬指标对照

`IEEE Std 802.11bd-2022` 是 `IEEE Std 802.11p-2010`（传统 DSRC 底层）的向下兼容增强标准 [3]：

| 对比维度 | IEEE 802.11p-2010 | IEEE 802.11bd-2022 | LTE-V2X PC5 Mode 4 (Rel-14, 2017) | NR-V2X PC5 Mode 2 (Rel-16, 2020) |
| :--- | :--- | :--- | :--- | :--- |
| **物理层波形与子载波** | OFDM, $156.25\text{ kHz}$ | OFDM, $156.25 / 312.5\text{ kHz}$ + 双载波调制（DCM） | SC-FDMA, $15\text{ kHz}$ | CP-OFDM, $15 / 30 / 60\text{ kHz}$ |
| **信道编码** | 卷积码（BCC） | **LDPC**（显著降低解调信噪比门限） | **Turbo 码** | **LDPC（数据）+ Polar（控制）** |
| **高速多普勒跟踪** | 仅帧头导频，高速快衰落易失锁 | 引入中置导频（**Midamble**），支持 $500\text{ km/h}$ 相对车速 | 每子帧 4 个 DMRS 符号，支持 $500\text{ km/h}$ | 可配置密度 DMRS，支持 $500\text{ km/h}$ |
| **信道带宽** | $10\text{ MHz}$ | $10\text{ MHz}$ 或 $20\text{ MHz}$ 信道绑定 | $10 / 20\text{ MHz}$ | $10 / 20 / 40\text{ MHz}$（FR1 最高 $100\text{ MHz}$） |
| **最高调制与峰值速率** | 64-QAM，约 $27\text{ Mbps}$ | 256-QAM，$20\text{ MHz}$ 下可达 $> 50\text{ Mbps}$ | 16-QAM（Rel-15 支持 64-QAM），$20\text{ MHz}$ 约 $28\text{ Mbps}$ | 256-QAM + 2 层 MIMO，可达百 Mbps 级 |
| **MAC 信道接入** | EDCA（CSMA/CA 载波侦听随机退避） | EDCA + 盲重传（最多 3 次突发重复） | **Sensing-based SPS**（时频格正交预留） | **Sensing-based SPS + 非周期抢占 + HARQ** |
| **典型失效模式** | 高车流密度下退避窗口拉长、隐蔽终端碰撞剧增 | 非周期突发流量延迟极低（$< 2\text{ ms}$），但重负载下 CSMA 碰撞率仍高于正交时频调度 | **半双工盲区与持续碰撞（Persistent Collision）**：两车同时重置 $C_{\text{resel}}$ 选到同一子帧资源时，会连续碰撞 $5\text{–}15$ 帧且因同子帧自发自收盲区互相听不到 | 非周期事件包对周期 SPS 预留流造成重评估开销 |

---

## 3 协同感知带宽账本：原始点云 vs 稠密特征 vs Where2comm 稀疏特征

自动驾驶协同感知不能简单喊口号“把路侧激光雷达数据发给车”，算清无线信道容量账本就能看出为什么**空间稀疏特征级融合**是唯一能在 $20\text{ MHz}$ PC5 信道落地的方案 [5][6]。

以典型车载/路侧 64 线激光雷达（采样率 $f_s = 10\text{ Hz}$，单帧有效点 $N_{\text{pts}} = 120{,}000$，检测范围 $140.8\text{ m} \times 80.0\text{ m}$）与 PointPillars 鸟瞰图（BEV）特征骨干网络（体素网格分辨率 $0.4\text{ m} \times 0.4\text{ m}$，输出 BEV 特征图网格高 $H = 200$、宽 $W = 352$、通道数 $C = 64$）为例，逐级核算单节点上传带宽：

1. **原始点云级（Early Fusion）**：
    每个三维点包含 $(x, y, z, \text{intensity})$ 四个 `float32`（$4\text{ B} \times 4 = 16\text{ B}$）：

    $$\text{Payload}_{\text{raw}} = 120{,}000 \times 16\text{ B} = 1.92\text{ MB/frame}$$

    $$R_{\text{raw}} = 1.92 \times 10^6 \times 8 \times 10\text{ Hz} = 153.6\text{ Mbps}$$

    即便采用 Draco/八叉树几何压缩压至 $1/4$（约 $38.4\text{ Mbps}$），单辆车也直接吃光 $20\text{ MHz}$ LTE-V2X PC5 整条信道（约 $28\text{ Mbps}$），多车并发立即瘫痪。

2. **稠密 BEV 特征级（Dense Intermediate Fusion）**：
    直接传输未压缩 `float16`（$2\text{ B}$）BEV 张量 $\mathbf{F} \in \mathbb{R}^{64 \times 200 \times 352}$：

    $$\text{Payload}_{\text{dense}} = 64 \times 200 \times 352 \times 2\text{ B} = 9{,}011{,}200\text{ B} \approx 9.01\text{ MB/frame} \implies R_{\text{dense}} = 720.9\text{ Mbps}$$

    这比传原始点云还要慢！工程上必须先接 $1\times 1$ 卷积瓶颈层将通道降维 $8$ 倍（$C' = 8$）并做对称 `int8` 量化（$1\text{ B}$）：

    $$\text{Payload}_{\text{quant}} = 8 \times 200 \times 352 \times 1\text{ B} = 563.2\text{ KB/frame} \implies R_{\text{quant}} = 45.06\text{ Mbps}$$

    在 NR-V2X $40\text{ MHz}$ 高阶调制下勉强单路可传，但路口有 $4\text{–}8$ 辆车加 $1$ 台 RSU 协同广播时仍严重超载。

3. **空间置信度稀疏特征级（Where2comm, Hu et al., NeurIPS 2022）** [5]：
    在十字路口 $140.8\text{ m} \times 80.0\text{ m}$ 的 BEV 平面中，超过 $98\%$ 的网格是空旷路面或静态建筑背景，真正包含车辆、骑行者、行人的前景网格占比通常仅为 $\rho = 1\%\text{–}2\%$。Where2comm 利用本地检测头的分类置信度生成空间置信度图 $\mathbf{C} \in [0,1]^{H \times W}$，并结合接收车的感知需求掩码（只传接收车盲区内的高置信度前景网格）生成二值选择矩阵 $\mathbf{M} \in \{0,1\}^{H \times W}$：
    - 取稀疏率 $\rho = 1.5\%$，非零有效网格数 $N_{\text{nz}} = 200 \times 352 \times 0.015 = 1056$ 个；
    - 每个非零网格打包 `uint16` 一维展平空间索引（$2\text{ B}$，足以寻址 $70{,}400 > 65{,}535$ 时用 `uint32` 或分块相对偏移 $2\text{ B}$ + 块头）与 $C' = 8$ 维 `int8` 特征（$8\text{ B}$），单网格占 $10\text{ B}$（若用 `uint32` 绝对索引则为 $12\text{ B}$）；
    - 按 $12\text{ B}$/网格加 $128\text{ B}$ 外参位姿与安全帧头计算：

        $$\text{Payload}_{\text{sparse}} = 1056 \times 12\text{ B} + 128\text{ B} = 12{,}800\text{ B} = 12.8\text{ KB/frame}$$

        $$R_{\text{sparse}} = 12{,}800 \times 8 \times 10\text{ Hz} = 1.024\text{ Mbps}$$

    相比原始点云带宽削减约 **$150$ 倍**，相比未稀疏稠密 BEV 特征削减 **$704$ 倍**（Where2comm 原文在 OPV2V 与 DAIR-V2X 数据集上证明，通过空间置信度动态裁剪，可在维持高于目标级融合的 3D AP@0.7 检测精度的同时，把通信开销压低 $2\text{–}3$ 个数量级 [5]）。

4. **目标级融合（Late Fusion / ETSI CPM `TR 103 562`）** [7]：
    仅传输最终识别出的 20 个 3D 目标框（中心位置、长宽高、航向角、速度、协方差矩阵共约 $35\text{ B}$/目标）加帧头与签名共约 $900\text{ B}$，10 Hz 码率仅 **$72\text{ kbps}$**，完全兼容 $10\text{ MHz}$ LTE-V2X PC5，代价是被半遮挡的弱回波目标在单侧阈值截断时已丢失，无法像特征级那样跨视角累加证据唤醒检出。

---

## 4 协同视距扩展下的端到端时延与制动安全距离手算算例

**场景设定**：自车沿主干道以初速度 $v_0 = 72\text{ km/h} = 20.0\text{ m/s}$ 驶向无信号十字路口；右侧车道停靠一辆大型公交车，将自车车载传感器对右侧支路横穿目标的几何视线距离锁死在 $d_{\text{LOS}} = 18.0\text{ m}$。雨后潮湿沥青路面可提供的稳定紧急制动减速度为 $a = 6.0\text{ m/s}^2$，线控制动系统（EHB/EMB）从发出减速度指令到液压建压至目标值的机械执行延迟为 $T_{\text{act}} = 150.0\text{ ms}$。

### 4.1 链路端到端时延拆解

路侧 RSU 架设在路口高杆（无遮挡视野覆盖支路 $60\text{ m}$），通过 NR-V2X PC5 广播稀疏特征/目标帧：

| 链路阶段 | 物理与计算过程 | 实测工程耗时（ms） |
| :--- | :--- | :--- |
| $t_1$ 路侧采集窗口 | LiDAR 路口冲突扇区流式切片输出（$10\text{ Hz}$ 旋转，扇区角 $54^\circ$） | $15.0\text{ ms}$ |
| $t_2$ RSU 边缘推理 | 路侧 MEC（Orin 平台）点云体素化 + PointPillars 特征提取 | $18.0\text{ ms}$ |
| $t_3$ 编码与安全签名 | ASN.1 序列化 + `IEEE 1609.2` HSM 硬件 ECDSA P-256 签名 | $1.5\text{ ms}$ |
| $t_4$ PC5 空口传输 | NR-V2X PC5 子帧对齐排队 + $12.8\text{ KB}$ 分片空口发射与解调 | $6.5\text{ ms}$ |
| $t_5$ 车端验签与位姿配准 | 车端 HSM 硬件验签（$1.2\text{ ms}$）+ $\text{SE}(3)$ 坐标变换与匀速运动外推补偿 | $3.2\text{ ms}$ |
| $t_6$ 车端融合与 AEB 决策 | 注入自车 BEV 栅格 + 多帧卡尔曼航迹确认 + 碰撞时间（TTC）判定 | $10.8\text{ ms}$ |
| $t_7$ 线控制动建压 $T_{\text{act}}$ | CAN-FD 下发制动请求（$2\text{ ms}$）+ 电子液压制动器消除间隙至满减速度等效死区 | $150.0\text{ ms}$ |
| **端到端总反应时间 $T_{\text{e2e}}$** | **从冲突目标进入路侧扇区到自车建立全制动减速度** | **$205.0\text{ ms}$（$0.205\text{ s}$）** |

### 4.2 制动距离与碰撞残余速度核算

物理匀减速完全刹停所需的总距离 $D_{\text{stop}}$ 由系统反应期匀速滑行距离与匀减速制动距离两部分相加：

$$D_{\text{stop}} = v_0 \cdot T_{\text{e2e}} + \frac{v_0^2}{2a}$$

1. **协同感知开启时**：

    $$D_{\text{stop, coop}} = 20.0 \times 0.205 + \frac{20.0^2}{2 \times 6.0} = 4.10\text{ m} + 33.33\text{ m} = 37.43\text{ m}$$

    路侧 RSU 在自车距冲突点 $D_{\text{warn}} = 65.0\text{ m}$ 处即将支路窜出目标广播至自车，扣除 $37.43\text{ m}$ 停车距离后，自车在冲突点前 **$27.57\text{ m}$** 即可平稳刹停（或采用 $a = 3.2\text{ m/s}^2$ 的舒适减速度平顺减速避让）。

2. **纯单车智能（无 V2X）对照**：
    即便单车省去了空口与加验签开销，本地采集+感知+建压总延迟压至 $T_{\text{local}} = 180.0\text{ ms}$，所需最短停车距离仍为：

    $$D_{\text{stop, local}} = 20.0 \times 0.180 + 33.33 = 3.60\text{ m} + 33.33\text{ m} = 36.93\text{ m}$$

    由于公交车遮挡，单车直到距冲突点 $d_{\text{LOS}} = 18.0\text{ m}$ 才首次看见目标，扣除 $3.60\text{ m}$ 反应滑行后仅剩 $d_{\text{brake}} = 18.0 - 3.60 = 14.40\text{ m}$ 可用于减速。到达冲突点时的撞击残余车速 $v_{\text{impact}}$ 为：

    $$v_{\text{impact}} = \sqrt{v_0^2 - 2 a \cdot d_{\text{brake}}} = \sqrt{400.0 - 2 \times 6.0 \times 14.40} = \sqrt{227.2} \approx 15.07\text{ m/s}\ (54.3\text{ km/h})$$

    这是一起足以致命的高能量侧面碰撞。

3. **反向导出无线时延失效边界**：
    若无线信道严重拥塞或边缘队列积压，令协同告警仍要在冲突点前刹停（$D_{\text{warn}} = 65.0\text{ m}$），系统可容忍的最大端到端总延迟上限为：

    $$T_{\text{e2e, max}} = \frac{D_{\text{warn}} - \frac{v_0^2}{2a}}{v_0} = \frac{65.0 - 33.33}{20.0} = 1.583\text{ s}$$

    但注意：传输延迟越长，对目标横穿轨迹外推预测的误差 $\Delta x \approx \frac{1}{2} a_{\text{target}} (\Delta t)^2$ 按时间平方发散——当消息龄期（AoI）超过 **$100\text{–}150\text{ ms}$** 时，横穿电动车一个加减速就会让外推位置偏离 $0.5\text{–}1.0\text{ m}$ 以上，不再具备直接触发硬制动的空间置信度。

---

## 5 L6 安全开销（IEEE 1609.2-2022）与断网降级状态机

### 5.1 IEEE Std 1609.2-2022 签名字节与验签算力账本

开放无线信道中，攻击者伪造一条“前方鬼探头”的虚假 CPM 消息即可诱发高速连环追尾。`IEEE Std 1609.2-2022` 强制使用基于假名证书（Pseudonym Certificate）公钥基础设施（PKI）的数字签名 [8]：

- **空口字节开销**：采用 NIST P-256 或 BrainpoolP256r1 椭圆曲线，ECDSA 签名 $(r, s)$ 固定占 **$64\text{ B}$**。若每帧携带完整显式假名证书（约 $120\text{–}150\text{ B}$）及 `Ieee1609Dot2Data` 头部，单帧安全封装增量高达 **$195\text{–}225\text{ B}$**（对于仅 $100\text{ B}$ 的基础 BSM 帧，安全头是有效载荷的 $2$ 倍！）。因此标准规定采用**证书摘要省略机制**：每 $500\text{ ms}$ 周期帧或遇新邻车请求时附带完整证书，其余中间帧仅携带 8 字节证书哈希（`HashedId8`），将常规帧安全开销压至约 **$80\text{ B}$**。
- **车端验签算力风暴**：在晚高峰十字路口，半径 $300\text{ m}$ 通信范围内若有 $150$ 辆车均以 $10\text{ Hz}$ 广播 BSM/CPM，自车 OBU 每秒涌入 **$1500$ 帧**待验签报文。通用车载 MCU 或单核 ARM Cortex-A53 纯软件执行一次 ECDSA P-256 验签需 $2.5\text{–}4.0\text{ ms}$（单核极限吞吐仅 $250\text{–}400\text{ 次/秒}$），软件队列会在百毫秒内溢出。量产 OBU 必须内置专用**硬件安全模块（HSM）**（硬件椭圆曲线协处理器吞吐 $\ge 2500\text{–}5000\text{ 次/秒}$，单次验签 $< 0.4\text{ ms}$），并在应用层配合**威胁驱动按需验签（Verification-on-Demand）**：优先验签与自车预计轨迹存在几何交集的目标帧。

### 5.2 车端协同感知与边缘卸载降级状态机

车端自动驾驶域控制器绝对禁止对 V2X/MEC 采用“阻塞等待（Fail-Stop Waiting）”，必须实现毫秒级超时无感回退：

```mermaid
stateDiagram-v2
    [*] --> LOCAL_ONLY: 车辆上电 / 无 RSU 与邻车信号
    LOCAL_ONLY --> COOP_ACTIVE: 连续 5 帧验签通过 & PTP 时钟同步误差 < 1 ms & AoI <= 50 ms
    COOP_ACTIVE --> COOP_DEGRADED: 50 ms < AoI <= 150 ms 或 PC5 丢包率 > 5% 或定位协方差膨胀
    COOP_DEGRADED --> COOP_ACTIVE: 连续 5 帧 AoI <= 50 ms 且多视角重叠区 IoU 校验一致
    COOP_ACTIVE --> LOCAL_FALLBACK: AoI > 150 ms 或验签失败率突增 或重叠区鬼影冲突
    COOP_DEGRADED --> LOCAL_FALLBACK: AoI > 150 ms 或连续 3 帧断联
    LOCAL_FALLBACK --> LOCAL_ONLY: 切断外部特征注入，启用盲区防御性限速
```

- **`COOP_ACTIVE`（全协同态）**：消息龄期 $\text{AoI} = t_{\text{now}} - t_{\text{sensor}} \le 50\text{ ms}$，且路侧/邻车发来的目标在自车可见重叠区内与本地感知框的三维交并比（3D IoU）一致（排除外参标定漂移或恶意篡改坐标）；允许采信盲区目标并执行远距可选计算卸载。
- **`COOP_DEGRADED`（降级预警态）**：$50\text{ ms} < \text{AoI} \le 150\text{ ms}$；立即停止将任何感知任务卸载至路侧 MEC，对外部盲区目标按最大可能加速度膨胀安全占据栅格包络，提前平顺收油备刹。
- **`LOCAL_FALLBACK` $\to$ `LOCAL_ONLY`（单车保底限速态）**：一旦 $\text{AoI} > 150\text{ ms}$ 或重叠区交叉核验报错，在 $1$ 个规划周期（$10\text{–}20\text{ ms}$）内清空外部感知缓存，同时将通过遮挡盲区路口的目标车速上限强制收紧至单车视距可刹停阈值：

    $$v_{\max} \le \sqrt{(a T_{\text{local}})^2 + 2 a \cdot d_{\text{LOS}}} - a T_{\text{local}}$$

    代入前例 $d_{\text{LOS}} = 18.0\text{ m}, a = 6.0\text{ m/s}^2, T_{\text{local}} = 0.18\text{ s}$，车端规划器自动将过路口车速从 $72\text{ km/h}$ 压降至 $v_{\max} \le 13.65\text{ m/s}$（**$49.1\text{ km/h}$**），用降低通行效率换取断网时的绝对碰撞安全。

---

## 6 真实失效边界与工程代价

1. **外参热漂移与时空失配**：路侧高杆在夏季暴晒与阵风摆动下，相机/激光雷达俯仰角偏转 $0.3^\circ$，投射到 $60\text{ m}$ 外的地面就会产生 $60 \times \tan(0.3^\circ) \approx 0.31\text{ m}$ 的横向坐标偏移，足以把车道线外的等待行人误投射进机动车道触发误刹。必须依赖重叠区域共视目标做在线自标定对齐（如 CoAlign 等位姿纠偏算法 [9]）。
2. **异构模型特征空间不通约**：A 车企与 B 路侧厂商即使统一走特征级融合，只要各自训练的 BEV 骨干网络权重不同，中间特征通道语义就完全不对齐，强行拼接只会导致检测头崩溃。跨厂商大规模互联目前只能落回标准化语义消息（ETSI CPM / 中国 `T/CSAE 53-2020` 与 `T/CSAE 157-2020` 二期合作式智能运输系统消息集 [10]），特征级协同仅限同品牌车队或统一模型底座的封闭/半封闭示范区。
3. **渗透率冷启动与基础设施高昂运维**：V2V 协同收益随装车渗透率呈平方关系（两个随机相遇车辆均装 OBU 的概率为 $p^2$，渗透率 $10\%$ 时协同相遇率仅 $1\%$）。依靠路侧 RSU 补盲虽能服务单辆联网车，但单个全息路口（4 路相机 + 2 台激光雷达 + 边缘计算柜 + RSU + 光纤市电施工）建设与五年标定维保成本高昂，决定了工程部署只能优先聚焦事故黑点盲区路口与干线货运走廊，而非全城无差别铺设。

---

## 参考文献

[1] 3GPP TS 22.186, "Service requirements for enhanced V2X scenarios (Release 16)," 3rd Generation Partnership Project, V16.2.0, Jun. 2019.
[2] M. H. C. Garcia et al., "A Tutorial on 5G NR V2X Communications," *IEEE Communications Surveys & Tutorials*, vol. 23, no. 3, pp. 1972–2026, Thirdquarter 2021.
[3] IEEE Std 802.11bd-2022, "IEEE Standard for Information Technology—Telecommunications and Information Exchange between Systems—Local and Metropolitan Area Networks—Specific Requirements—Part 11: Wireless LAN Medium Access Control (MAC) and Physical Layer (PHY) Specifications—Amendment 5: Enhancements for Next Generation V2X," IEEE, Jan. 2023.
[4] R. Molina-Masegosa and J. Gozalvez, "LTE-V for Sidelink 5G V2X Vehicular Communications: A New 5G Technology for Short-Range Vehicle-to-Everything Communications," *IEEE Vehicular Technology Magazine*, vol. 12, no. 4, pp. 30–39, Dec. 2017.
[5] Y. Hu, S. Fang, Z. Lei, Y. Zhong, and S. Chen, "Where2comm: Communication-Efficient Collaborative Perception via Spatial Confidence Maps," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, pp. 4874–4886, 2022.
[6] R. Xu et al., "OPV2V: An Open Benchmark Dataset and Fusion Pipeline for Perception with Vehicle-to-Vehicle Communication," in *Proc. IEEE International Conference on Robotics and Automation (ICRA)*, Philadelphia, PA, USA, May 2022, pp. 2583–2589.
[7] ETSI TR 103 562, "Intelligent Transport Systems (ITS); Vehicular Communications; Basic Set of Applications; Analysis of the Collective Perception Service (CPS)," V2.1.1, Dec. 2019.
[8] IEEE Std 1609.2-2022, "IEEE Standard for Wireless Access in Vehicular Environments—Security Services for Applications and Management Messages," IEEE, Jan. 2023.
[9] Y. Lu et al., "Robust Collaborative 3D Object Detection in Presence of Pose Errors," in *Proc. IEEE International Conference on Robotics and Automation (ICRA)*, London, UK, May 2023, pp. 4812–4818.
[10] 中国汽车工程学会, "合作式智能运输系统 车用通信系统应用层及应用数据交互标准（第一阶段 T/CSAE 53-2020 / 第二阶段 T/CSAE 157-2020）," 2020.
