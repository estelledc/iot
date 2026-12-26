---
schema_version: '1.0'
id: ar-vr-industrial-assistance
title: AR/VR 工业辅助系统
layer: 7
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites:
  - digital-twin-iiot
  - iiot-predictive-maintenance
  - edge-computing-survey
  - metaverse-infrastructure
tags:
  - AR
  - VR
  - 工业辅助
  - SLAM
  - 远程协助
  - 数字孪生
  - 边缘渲染
  - MRTK
---
# AR/VR 工业辅助系统

在航空复杂线束装配、变电站高压开关柜倒闸巡检与五轴机床主轴拆修现场，维修技师双手握持力矩扳手或绝缘测电笔，无法一边作业一边翻查上千页的 PDF 图纸与 SCADA 历史曲线。工业增强现实（Augmented Reality, AR）与虚拟现实（Virtual Reality, VR）辅助系统试图把三维拆装指引、扭矩目标值、实时 PLC/IoT 测点读数以及远程专家的空间标注直接投射到技师视野中。

然而，把消费级头显直接搬进车间往往不出两周就会被一线工人弃用甚至引发安全隐患，原因卡在三道硬物理门槛上：
1. **运动到光子时延（Motion-to-Photon, $\text{MTP}$）$< 20\,\text{ms}$ 硬红线** [1]：头显自身移动端 SoC（功耗受限于 $5\text{--}10\,\text{W}$ 防烫伤散热极限）算不动数千万多边形的原始工业 CAD 装配体与流体热力云图；但若把渲染简单丢给远端服务器，无线往返延迟一旦超过 $20\,\text{ms}$，技师转头瞬间虚拟箭头就会滞后漂移，迅速诱发前庭-视觉冲突眩晕。
2. **车间强反光金属表面的 6DoF 位姿漂移**：不锈钢反应釜、抛光钣金与昏暗管廊缺乏稳定视觉角点，一旦视觉跟踪短暂失锁退化为纯惯性测量单元（IMU）积分，短短 $2\,\text{s}$ 内的位姿漂移就足以超过配电柜相邻端子的物理间距，把“拧松 B 相端子”的高亮框错位叠到带电的“A 相端子”上！
3. **重工业防爆、安全帽兼容与高噪环境交互**：在 $90\,\text{dBA}$ 冲压车间或化工防爆区，手势挥舞和普通麦克风完全失效，设备形态与断网降级必须服从工业人因与本质安全规范。

---

## 1 全栈架构：本地重投影快环 × 车间边缘 MEC 分屏渲染慢环

为同时满足百万面级工业三维模型保真度与 $\text{MTP} < 20\,\text{ms}$ 零眩晕要求，现代工业 AR 系统（遵循 **3GPP TR 26.928** 扩展现实 XR 业务规范 [1] 与 **ISO/IEC 18039:2019** 混合现实参考模型 [2]）采用**边缘分屏渲染（Edge Split Rendering）+ 头显本地晚期阶段重投影（Late Stage Reprojection, LSR）**的双环架构：

```mermaid
flowchart TB
    subgraph L1Headset["L1 头显端传感器与本地硬实时快环 (< 8 ms 等效 MTP)"]
        IMU["6 轴 MEMS IMU (1 kHz 角速度 ω · 比力 a)"]
        Cam["四目全局快门灰度跟踪相机 (30~60 Hz) + ToF 深度"]
        VIO["本地 DSP 6DoF 视觉惯性里程计 (VIO)<br/>+ AprilTag / CAD 边缘特征重定位锚定"]
        Dec["超低延迟 HEVC 硬件切片解码器"]
        LSR["晚期阶段 6DoF 深度重投影核 (LSR / ATW)<br/>发光前最后 2.5 ms 按最新 IMU 位姿扭曲 RGB-D 帧"]
        Optics["光学波导双目显示 (90 Hz) / 防爆单目微显示屏"]
    end

    subgraph L2L3["L2/L3 车间无线空口"]
        Radio["5G SA 工业专网 (n78, URLLC/eMBB QoS 流)<br/>或 Wi-Fi 6E (6 GHz 免干扰频段, 漫游 802.11r)"]
    end

    subgraph L4L5MEC["L4/L5 车间边缘 MEC 服务器与工业数据融合"]
        Pred["位姿外推器 (预测 +25 ms 后的头部视锥 Pose_pred)"]
        GPU["MEC GPU 重型 CAD 装配体 / 数字孪生热图渲染<br/>输出注视点压缩 RGB 颜色帧 + 16-bit 深度缓冲"]
        Enc["硬件零帧缓冲编码 (NVENC HEVC Intra-Refresh)"]
        IoT["OPC UA / MQTT 实时测点订阅聚合<br/>(PLC 刀闸状态 · 轴承温度 · 扭矩扳手蓝牙回传)"]
        WebRTC["远程专家 WebRTC 低延迟双工音视频与三维空间锚定标注"]
    end

    subgraph L6Safe["L6 安全护栏与离线回退引擎"]
        Fallback["SLAM 置信度与 RTT 监控状态机<br/>(失锁撤除 3D 箭头 → 退回 2D 实物防错卡 + 离线工单库)"]
    end

    IMU -->|"1 kHz"| VIO
    Cam -->|"30/60 Hz"| VIO
    VIO -->|"位姿四元数 + 时间戳 (UDP)"| Radio
    Radio --> Pred --> GPU
    IoT --> GPU
    WebRTC --> GPU
    GPU --> Enc --> Radio --> Dec --> LSR
    IMU -->|"发光前最新姿态"| LSR --> Optics
    VIO --> Fallback --> LSR
```

### 工业头显两类物理形态的工程选型边界

工业现场切忌盲目追求消费级“大视场角（FoV）全息沉浸”，必须按作业环境风险选型：

| 硬件路线与代表设备 | 光学与定位能力 | 质量与防护等级 | 适用与禁用场景边界 |
|------------------|--------------|--------------|------------------|
| **双目光学透视空间计算头显**（如 Magic Leap 2、HoloLens 2） | 波导光学，对角 $\text{FoV}\ 52^\circ\text{--}70^\circ$，原生 6DoF VIO + ToF 深度网格 | $260\text{--}566\,\text{g}$，普通防尘无本安防爆（部分需改装安全帽支架） | **适用**：室内精密线束装配、无防爆要求的机床拆装培训、设计评审；**禁用**：爆炸性气体区、强阳光直射户外（$500\text{--}2000\,\text{nit}$ 对比度不足） |
| **头戴式单目工业辅助微显示终端**（如 RealWear Navigator 520 防爆版） | 视线下方 $20^\circ$ 微显示屏（不遮挡主视野），无空间三维贴合，靠四麦阵列 + 骨传导 $100\,\text{dBA}$ 抗噪语音控制 | $\approx 275\,\text{g}$，**IP66 防水防尘，可选 ATEX Zone 1 / IECEx 本安防爆认证**，原生卡扣兼容标准安全帽 [3] | **适用**：油气化工防爆区、高空风电塔筒、电力带电巡检（看 2D 图纸/红外热像仪回传 + 远程专家第一视角视频通话） |

---

## 2 L1 定位物理：6DoF 视觉惯性 SLAM 位姿漂移推演与端子错位防线

空间叠加型 AR 要把虚拟箭头钉在真实阀门上，必须实时解算头显在世界坐标系中的 6 自由度位姿 $(\mathbf{R}_{wb}(t) \in SO(3),\ \mathbf{p}_{wb}(t) \in \mathbb{R}^3)$。主流视觉惯性里程计（Visual-Inertial Odometry, VIO，如 VINS-Mono / ORB-SLAM3 [4]）用 $1\,\text{kHz}$ IMU 做高频状态传播，用 $30\text{--}60\,\text{Hz}$ 相机特征点重投影残差做紧耦合非线性优化或扩展卡尔曼更新。

### 2.1 金属强反光/纹理缺失下的 IMU 误差三次方发散定律

IMU 实测角速度 $\tilde{\boldsymbol{\omega}} = \boldsymbol{\omega} + \mathbf{b}_g + \boldsymbol{\eta}_g$ 与比力 $\tilde{\mathbf{a}} = \mathbf{R}_{bw}(\mathbf{a}_w - \mathbf{g}) + \mathbf{b}_a + \boldsymbol{\eta}_a$ 始终存在随温度慢变的加速度计残余零偏 $b_a$ 和陀螺仪残余零偏 $b_g$。当技师贴近擦得锃亮的不锈钢机柜、白漆墙面或低头钻入昏暗机舱导致**视觉特征匹配失效持续时长 $\Delta t$** 时，系统只能靠 IMU 航位推算：
1. 加速度计残余零偏 $b_a$ 经两次时间积分直接产生二次方位置漂移 $\frac{1}{2} b_a (\Delta t)^2$；
2. 更致命的是**陀螺仪零偏耦合重力投影**：在 $\Delta t$ 内姿态倾角累积误差 $\delta\theta(t) = b_g t$，导致原本指向竖直方向的重力加速度 $g = 9.81\,\text{m/s}^2$ 被错误地分解出水平伪加速度 $a_{\text{false}}(t) = g \sin\big(\delta\theta(t)\big) \approx g \cdot b_g t$；对其再做两次时间积分（$\iint g b_g t\,\mathrm{d}t^2 = \frac{1}{6} g b_g (\Delta t)^3$），总水平位置漂移为 [4]：

    $$
    \Delta p_{\text{IMU}}(\Delta t) \approx \frac{1}{2}\,\lvert b_a \rvert\,(\Delta t)^2 + \frac{1}{6}\,g\,\lvert b_g \rvert\,(\Delta t)^3
    $$

    叠加视角偏转 $\delta\theta = \lvert b_g \rvert \Delta t$ 在注视距离 $D_{\text{work}}$ 处造成的切向视线投影偏移 $D_{\text{work}} \tan(\lvert b_g \rvert \Delta t)$，虚拟标注相对物理零件的总空间错位上界为：

    $$
    \varepsilon_{\text{overlay}}(\Delta t) \approx \frac{1}{2}\,\lvert b_a \rvert\,(\Delta t)^2 + \frac{1}{6}\,g\,\lvert b_g \rvert\,(\Delta t)^3 + D_{\text{work}}\,\lvert b_g \rvert\,\Delta t
    $$

---

## 3 L2–L5 时延与带宽账本：$\text{MTP} < 20\,\text{ms}$ 逐段预算与分屏渲染算例

### 3.1 为什么“纯边缘云渲染”必超 $20\,\text{ms}$，而“边缘渲染 + 本地 LSR”能达标？

根据 **3GPP TR 26.928** 与 **5G-ACIA 工业 XR 通信白皮书** [1][5]，双目波导 AR 头显要消除转头拖影与眩晕，头部转动到新像素点亮入眼的总运动到光子时延必须满足 **$\text{MTP} < 20\,\text{ms}$**。我们逐段列出车间 5G SA 专网边缘分屏渲染的真实毫秒级预算表：

| 流水线阶段 | 纯边缘流化渲染（无本地重投影） | 边缘分屏渲染 + 本地 6DoF LSR 重投影 | 关键技术机制说明 |
|-----------|------------------------------|-----------------------------------|----------------|
| 1. IMU 采样滤波与位姿外推 | $1.5\,\text{ms}$ | $1.5\,\text{ms}$（异步慢环输入） | 卡尔曼前瞻外推 $+25\,\text{ms}$ 视锥姿态 |
| 2. 5G SA URLLC 上行位姿包（128 B） | $3.5\,\text{ms}$ | $3.5\,\text{ms}$（异步慢环） | 免调度配置授权 Configured Grant |
| 3. MEC GPU 渲染（含 CAD + IoT 热图） | $7.0\,\text{ms}$ | $7.0\,\text{ms}$（异步慢环，$60\,\text{Hz}$） | 输出注视点 RGB + 16-bit 深度图 |
| 4. 硬件超低延迟编码（HEVC Intra-refresh） | $2.5\,\text{ms}$ | $2.5\,\text{ms}$（异步慢环） | 禁用 B 帧与多帧 Lookahead 缓冲 |
| 5. 5G SA 下行视频帧切片传输 | $4.5\,\text{ms}$ | $4.5\,\text{ms}$（异步慢环） | P99 空口单向时延（金属遮挡时可达 $15\,\text{ms}$） |
| 6. 头显硬件切片解码 | $2.0\,\text{ms}$ | $2.0\,\text{ms}$（写入本地双缓冲纹理） | 边收切片边解码（Slice-based Decoding） |
| 7. **头显发光前本地 LSR 重投影** | 无（$0\,\text{ms}$） | **$1.8\,\text{ms}$（快环起点：重读最新 $1\,\text{kHz}$ IMU）** | 用最新姿态与深度图做三维网格单应性/视差扭曲 |
| 8. $90\,\text{Hz}$ 低余晖脉冲发光扫描同步 | $5.6\,\text{ms}$（半帧均值） | **$2.2\,\text{ms}$（锁相至 VSync 前触发 LSR）** | 激光束/Micro-OLED 全局脉冲点亮 $< 2\,\text{ms}$ |
| **用户实际感知的等效 $\text{MTP}$** | **$26.6\,\text{ms}$（空口抖动时 $>45\,\text{ms}$，超标眩晕）** | **快环仅步骤 7+8 + IMU 延迟 $\approx 4.5\text{--}6.0\,\text{ms} \ll 20\,\text{ms}$** | 边缘慢环（$21\,\text{ms}$）仅决定复杂光照/遮挡刷新，快环锁死旋转零拖影！ |

---

### 3.2 不跳步手算算例：分屏渲染码率压缩账本与配电柜端子错位核算

#### 算例 A：双目 $2\text{K}@60\,\text{fps}$ 边缘分屏渲染无线码率与小区并发容量手算

设车间维修班组佩戴双目高分辨率 AR 头显接入工厂 5G SA 专网（n78 频段，$3.5\,\text{GHz}$，带宽 $100\,\text{MHz}$，TDD 时隙配比 DDDSU 下单小区可用下行吞吐量约 $650\,\text{Mbps}$）：
- 单眼分辨率 $2048 \times 1536 = 3,145,728$ 像素，双目合计 $N_{\text{pix}} = 6,291,456$ 像素，边缘渲染帧率 $f_{\text{render}} = 60\,\text{fps}$；
- 每像素含 $10\text{-bit}$ RGB 颜色（$30\,\text{bit}$）+ 供本地 6DoF LSR 视差扭曲使用的 $16\text{-bit}$ 深度缓冲，合计 $46\,\text{bit/pixel}$。

1. **未压缩原始像素流速率**：

    $$
    R_{\text{raw}} = 6,291,456 \times 46\,\text{bit} \times 60\,\text{s}^{-1} = \mathbf{17.364 \times 10^9\,\text{bit/s}} = \mathbf{17.36\,\text{Gbps}}
    $$

    （远超任何无线空口极限，绝无可能裸传）。
2. **注视点渲染（Foveated Transport）+ HEVC 低延迟编码压缩**：
    - 利用眼球追踪仅在中央 $20^\circ$ 注视区保持原分辨率、外围区域做 $1/2 \sim 1/4$ 分辨率降采样拼图，传输总像素从 $6.29\,\text{M}$ 削减 $55\%$ 至 **$N_{\text{fov}} = 2.831 \times 10^6$ 像素/帧**；
    - 颜色流采用 H.265/HEVC 超低延迟编码（工业 CAD 边缘锐利、背景大面积透明黑底，平均码率效率取 $0.22\,\text{bit/pixel}$）：

        $$
        R_{\text{color}} = 2.831 \times 10^6 \times 0.22 \times 60 = 37.37\,\text{Mbps}
        $$

    - 深度流采用 $1/2$ 空间降采样（$0.708 \times 10^6$ 像素）+ 无损/近无损分块平面量化编码（每像素约 $2.2\,\text{bit}$ 以防深度边缘撕裂）：

        $$
        R_{\text{depth}} = 0.708 \times 10^6 \times 2.2 \times 60 = 9.35\,\text{Mbps}
        $$

    - 计入 RTP/UDP/IP 与 SRTP 加密封装开销（约 $4\%$），**单台 AR 头显稳态下行码率**：

        $$
        R_{\text{stream}} = (37.37 + 9.35) \times 1.04 = \mathbf{48.59\,\text{Mbps}}
        $$

        上行仅传输 $200\,\text{Hz}$ 位姿包（$128\,\text{B} \times 200 \approx 205\,\text{kbps}$）与按需开启的远程协助第一视角 $1080\text{p}@30\,\text{fps}$ 相机流（HEVC 约 $6.0\,\text{Mbps}$）。
3. **单小区并发工位数上限**：为把空口排队尾延迟控制在 $5\,\text{ms}$ 以内，无线资源块（PRB）安全负载水位上限取 $70\%$（即可用下行预算 $650 \times 0.70 = 455\,\text{Mbps}$），单座车间 5G 微站可稳定并发支撑 $\lfloor 455 / 48.59 \rfloor = \mathbf{9\text{ 台}}$ 重型分屏渲染头显同时作业。

#### 算例 B：视觉失锁 $2.0\,\text{s}$ 的虚拟箭头漂移 vs 配电柜相邻端子安全间距

设技师站在距 $400\,\text{V}$ 低压抽出式开关柜 $D_{\text{work}} = 0.75\,\text{m}$ 处核对二次回路接线排，相邻接线端子中心间距仅为 **$d_{\text{pitch}} = 18.0\,\text{mm}$**。技师低头拿万用表再抬头的 $\Delta t = 2.0\,\text{s}$ 内，柜内镀锌隔板镜面反光导致视觉特征跟踪暂时丢失，头显靠板载工业级校准 MEMS IMU（在线估计后的残余加速度零偏 $\lvert b_a \rvert = 0.012\,\text{m/s}^2$，残余陀螺零偏 $\lvert b_g \rvert = 0.0030\,\text{rad/s} \approx 0.172^\circ/\text{s}$）维持姿态：

代入第 2.1 节总错位上界公式：
- 加速度零偏二次积分项：$\frac{1}{2} \times 0.012 \times (2.0)^2 = 0.0240\,\text{m} = 24.0\,\text{mm}$；
- 陀螺零偏耦合重力三次积分项：$\frac{1}{6} \times 9.81 \times 0.0030 \times (2.0)^3 = 0.0392\,\text{m} = 39.2\,\text{mm}$；
- 视角偏转切向投影项：$0.75 \times 0.0030 \times 2.0 = 0.0045\,\text{m} = 4.5\,\text{mm}$；
- **合计空间叠加错位**：

    $$
    \varepsilon_{\text{overlay}}(2.0\,\text{s}) = 24.0 + 39.2 + 4.5 = \mathbf{67.7\,\text{mm}}
    $$

**工程安全结论**：短短 $2\,\text{s}$ 无视觉修正的漂移（$67.7\,\text{mm}$）已经跨越了 **$\lfloor 67.7 / 18.0 \rfloor = 3\text{ 个}$相邻接线端子**！如果此时系统仍然把红色虚拟高亮箭头画在三维空间坐标上，技师极易误触旁边的带电相线。因此，工业 AR 软件栈必须内置**定位精度分级显示锁**：凡目标零件物理间距 $< 50\,\text{mm}$ 的精细电气/阀门操作，必须在柜门边框张贴高对比度 **AprilTag 基准码**实时锁死局部坐标系（将重投影误差压在 $< 2.0\,\text{mm}$），一旦 AprilTag 离开相机视野或 VIO 状态掉入 `IMU_DEAD_RECKONING`，必须在 $100\,\text{ms}$ 内强制熄灭三维空间悬浮箭头！

---

## 4 L6 合规安全与断网/失锁四级降级状态机

工业现场无线覆盖永远存在行车遮挡盲区与地下管廊无网区，AR 辅助系统绝不能“一断网就黑屏卡死”，更不能在跟踪劣化时继续输出误导性三维坐标。标准四态降级与数据合规架构如下：

1. **网络与定位耦合降级状态机**：
    - `STATE_0: EDGE_SPLIT_6DOF`（空口 $\text{RTT} \le 25\,\text{ms}$、丢包 $< 0.5\%$ 且 VIO 内点数 $\ge 60$ / AprilTag 锁定）：启用边缘 MEC 高保真三维数字孪生叠加与远程专家三维空间锚定标注；
    - `STATE_1: LOCAL_WIREFRAME_6DOF`（无线抖动 $\text{RTT} > 35\,\text{ms}$ 或进入无网屏蔽区，但本地视觉 SLAM 完好）：立即切断边缘视频流防止画面卡顿眩晕，无缝切换头显本地闪存预下载的轻量化网格模型（GLB/glTF 减面至 $< 5$ 万三角面）与本地 SQLite 离线标准作业程序（SOP）数据包；
    - `STATE_2: HUD_2D_CARD_ONLY`（强反光/昏暗导致 VIO 跟踪置信度跌破门限或失去 AprilTag 局部基准）：**安全锁定——立即隐藏一切三维空间贴合箭头与高亮框**，自动切换为头显视野边角固定的 2D 实拍带编号对照照片 + 语音播报端子丝印号（由人眼核对实物丝印完成最后确认）；
    - `STATE_3: HANDS_FREE_VOICE_LOCK`（进入防爆区或接蓝牙智能扭矩扳手作业态）：禁用一切需要抬手遮挡视线的空中手势点击，所有步骤翻页、拍照留档与扭矩达标确认均由离线噪声抑制关键词语音（含高危步骤二次复诵确认）与工具蓝牙回传自动推进。
2. **第一视角视频防泄密与 OT 隔离（IEC 62443）**：
    - 技师头显第一视角摄像头会不可避免地扫过车间核心工艺参数屏、未公开模具外形与操作工面部。远程协助流必须运行在厂内私有 WebRTC 媒体中继（TURN/SFU）或端到端 DTLS-SRTP 加密隧道上，**严禁未经脱敏直连公有云 SaaS 中继**；
    - 头显端禁止明文落盘未加密录像，设备丢失或外协专家会话结束即时吊销短期 X.509 会话证书并擦除本地缓存；对 PLC/OPC UA 测点严格保持**只读订阅**（若需通过 AR 界面启停设备，必须走独立双因素工单审批并由现场人员按压物理确认按钮）。

---

## 5 失效边界与工程代价

1. **三维内容制作与工艺改型同步的隐性巨坑**：把工程设计 CAD（STEP/IGES，往往含每颗垫圈与内螺纹的数千万面曲面）减面拓扑重构、绑定拆装动画并标定现场 AprilTag 坐标变换矩阵，单台复杂装备的内容制作工时常达 $40\text{--}120$ 人时。一旦产线更换了某款阀门供应商或升级了固件拆装顺序而未同步更新 AR 内容库，旧版三维指引反而会诱导装错。规模化落地必须优先采用“老技师第一视角实景录制标注（Expert Capture）”替代全手工三维动画建模，并将 SOP 版本号与设备资产管理壳（AAS）固件号强绑定。
2. **长时间佩戴的热耗、颈椎负荷与视觉辐辏调节冲突（VAC）**：现有主流双目固定焦平面波导头显的光学虚像焦距固定在约 $1.5\text{--}2.0\,\text{m}$ 处，而维修工双手拧螺丝的真实注视距离在 $0.35\text{--}0.50\,\text{m}$ 处——人眼晶状体对焦真实近处螺丝时，固定在 $2\,\text{m}$ 焦平面的虚拟文字就会轻微重影模糊（Vergence-Accommodation Conflict, VAC），连续佩戴超过 $45\text{--}60$ 分钟极易引发眼疲劳，且 $500\,\text{g}$ 级头显加安全帽对颈椎负担显著。因此双目全息 AR 仅适合**短时复杂排故与巡检核对**，全天 8 小时连续流水线作业更适合工位固定投影式空间增强现实（Spatial AR / 投影仪直投工装台）或超轻单目微显。

---

## 参考文献

[1] 3GPP, *Extended Reality (XR) in 5G*, 3GPP Technical Report TR 26.928, Release 16 / Release 17, Dec. 2020 / Mar. 2022.

[2] ISO/IEC, *Information technology — Computer graphics, image processing and environmental data representation — Mixed and augmented reality (MAR) reference model*, ISO/IEC 18039:2019, Feb. 2019.

[3] RealWear, Inc., *RealWear Navigator 520 & Intrinsically Safe (ATEX Zone 1 / IECEx) Head-Mounted Wearable Technical Specifications*, 2023.

[4] C. Campos, R. Elvira, J. J. G. Rodríguez, J. M. M. Montiel, and J. D. Tardós, "ORB-SLAM3: An Accurate Open-Source Library for Visual, Visual–Inertial, and Multimap SLAM," *IEEE Transactions on Robotics*, vol. 37, no. 6, pp. 1874–1890, Dec. 2021.

[5] 5G-ACIA, *5G for Connected Industries and Automation (White Paper)* & *Industrial 5G XR Use Cases and Requirements*, 5G Alliance for Connected Industries and Automation, 2021 / 2023.

[6] Z. Lai, Y. C. Hu, Y. Cui, L. Sun, N. Dai, and H.-S. Lee, "Furion: Engineering High-Quality Immersive Virtual Reality on Today's Mobile Devices," *IEEE Transactions on Mobile Computing*, vol. 19, no. 7, pp. 1586–1602, Jul. 2020.
