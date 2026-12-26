---
schema_version: '1.0'
id: ble-direction-finding-aoa-aod
title: BLE测向技术AoA/AoD室内定位原理
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - ble-5-features-coded-phy
  - ble-periodic-advertising-sync
tags:
  - BLE
  - AoA
  - AoD
  - 室内定位
  - CTE
  - 天线阵列
  - 测向
---
# BLE测向技术AoA/AoD室内定位原理

## 1. 工程痛点：为什么基于 RSSI 三边测量的蓝牙定位总在“几米外乱跳”？

早期蓝牙室内定位普遍采集 3~4 个蓝牙信标的接收信号强度（RSSI），代入对数路径损耗经验式推算距离后做多圆交会。这套方案在实际楼宇中精度普遍只能停留在 **$3 \sim 8\text{ m}$**，根本无法满足仓储叉车防撞、医院输液泵房间级查找与智慧门店货架级导航的需求。

物理死结在于 **$2.4\text{ GHz}$ 窄带信号的多径瑞利衰落**：波长 $\lambda = \frac{3\times 10^8}{2.44\times 10^9} \approx 12.29\text{ cm}$，天花板与墙壁反射波只要走多半个波长（$6.1\text{ cm}$），就会与直达波发生反相相消干涉，令静止不动的标签 RSSI 瞬间剧烈跳变 $10 \sim 20\text{ dB}$（对应距离估计翻 $3 \sim 10$ 倍）！

**Bluetooth 5.1 核心规范**跳出了“靠幅度猜距离”的泥潭，正式引入原生的**相位干涉测向（Direction Finding）**——通过在蓝牙数据包尾部追加一段**恒定单音扩展（Constant Tone Extension, CTE）**，配合多天线电子射频开关阵列采集正交 **IQ（同相/正交）相位样本**，直接解算无线电波的**到达角（Angle of Arrival, AoA）**与**出发角（Angle of Departure, AoD）**，将蓝牙室内定位推进至 **$0.3 \sim 1.0\text{ m}$ 亚米级**。

---

## 2. AoA 与 AoD 阵列架构分工及 CTE 物理帧时序

### 2.1 AoA（资产追踪架构） vs AoD（手机自导航架构）

两者的数学测角方程完全对偶，唯一的区别是**多天线阵列装在基站上还是装在信标上**，从而指向完全相反的商业与隐私模型：

| 对比维度 | AoA（到达角模式） | AoD（出发角模式） |
|----------|-------------------|-------------------|
| **发射端（TX）硬件** | **单天线极简标签**（发 CTE，成本低至 1~2 美元、纽扣电池数年续航） | **多天线阵列信标**（边发 CTE 边按规定图案切换发射天线，广播天线拓扑元数据） |
| **接收端（RX）硬件** | **多天线阵列定位基站（Locator）**（由单套射频接收机高速轮切天线采 IQ） | **单天线普通手机/AGV**（自己采样 IQ 结合信标天线几何解算自身相对角度） |
| **位置解算位置与并发上限** | 后台定位引擎集中解算；受空口碰撞限制单区域并发数百~数千标签 | **终端本地自主解算（零上行发包！）**；类似室内 GPS，并发终端数量**理论上无上限**且零位置隐私上传 |
| **核心落地场景** | 医院高值医疗设备追踪、工厂物料托盘/工牌实时定位（RTLS） | 机场/商场室内手机导航、仓储海量 AGV 自主寻路 |

### 2.2 CTE（恒定单音扩展）结构与无白化纯正弦波产生原理

为什么不能直接在普通 BLE 载荷数据段切天线测相位？因为普通 BLE GFSK 载荷中比特 `'0'` 调制为 $f_c - \Delta f$、比特 `'1'` 调制为 $f_c + \Delta f$（$\Delta f \ge 185\text{ kHz}$），且经过白化器（Whitening）打乱——频率每微秒都在上下乱跳，根本无法分离出“由天线空间距离引起的纯粹几何相位差”与“由数据调制引起的瞬时相位跳变”！

因此 Bluetooth 5.1 在包尾 **CRC 校验字段之后**专门追加了一段时长 $16 \sim 160\ \mu\text{s}$、**关闭白化器且全填数字 `'1'` 的 CTE 字段**：由于输入调制器的比特恒为 `'1'`，发射机输出一段频率严格恒定在 $f_{\text{CTE}} = f_c + \Delta f$（1M PHY 下 $+250\text{ kHz}$）的纯净连续正弦波！

```text
|<--- 标准 BLE 链路层帧 --->|<------------------------- CTE 恒定单音扩展 (16 ~ 160 μs) ------------------------->|
+--------+----+-----+-------+-------------+--------------+---------+----------+---------+----------+---+---------+
|Preamble| AA | PDU |  CRC  | Guard (4μs) | Ref Period   | Switch  | Sample 1 | Switch  | Sample 2 |...|Sample N |
|        |    |     | (24b) | 稳定频率过渡| (8μs, 天线A0)| Slot    | Slot     | Slot    | Slot     |   | Slot    |
+--------+----+-----+-------+-------------+--------------+---------+----------+---------+----------+---+---------+
                                          │ 连续采8个IQ点│1μs 或2μs│ 1μs 或2μs│1μs 或2μs│ 1μs 或2μs│
                                          ▼ 校准本振频偏!          ▼ 采1个IQ点          ▼ 采1个IQ点
```

- **`Guard Period`（$4\ \mu\text{s}$）**：等待滤波器从数据段过渡到纯单音稳态；
- **`Reference Period`（$8\ \mu\text{s}$）**：锁死在参考天线 $A_0$ 上不切换，**以 $1\ \mu\text{s}$ 间隔连续采集 8 个 IQ 样本**——这一步至关重要！因为收发两端的晶振存在数 $\text{kHz}$ 载波频偏（CFO）外加 $+250\text{ kHz}$ 固定调制频偏，即使天线不动，相位每微秒也会自旋约 $90^\circ$（$\frac{\pi}{2}\text{ rad}$）！接收机必须先利用这 8 个参考点精确拟合出**单位时间本振相位自旋斜率 $\omega_{\text{offset}}$**，并在后续各天线的采样值中把时间自旋项精确扣掉！
- **交替 `Switch Slot` 与 `Sample Slot`（各 $1\ \mu\text{s}$ 或 $2\ \mu\text{s}$）**：单通道射频接收机通过 GaAs/CMOS SPDT/SP8T 射频开关在 $1\ \mu\text{s}$ 保护槽内切到下一根阵元天线（等待开关瞬态振铃平息），随即在 $1\ \mu\text{s}$ 采样槽内锁存一对 $(I_k, Q_k)$ 幅相值，全程**仅需 1 套低成本射频收发链路（免去多通道相干接收机高昂硬件成本）**。

---

## 3. 均匀线阵（ULA）波达方向几何推导与完整手算算例

### 3.1 相位差测角方程与半波长防栅瓣铁律

设定位基站配备间距为 $d$ 的均匀直线天线阵列（Uniform Linear Array, ULA），远场标签发射波长为 $\lambda = c / f$ 的平面电磁波，波前法线与阵列法线（Broadside）夹角为入射角 $\theta \in [-\frac{\pi}{2}, +\frac{\pi}{2}]$：

```text
          远场平行平面波前 (入射角 θ)
               \         \
                \         \  波程差 Δr = d · sin(θ)
                 \         ▼
                  \      [阵元 A_1]
                   ▼     / |
            [阵元 A_0] <---+---- 阵元物理间距 d (必须 ≤ λ/2 ≈ 6.1 cm)
```

电磁波到达相邻阵元 $A_1$ 比 $A_0$ 多走的空间波程差为 $\Delta r = d \sin\theta$，在扣除上节所述的采样时间差自旋相位 $\omega_{\text{offset}} \Delta t_{\text{slot}}$ 后，两根阵元的净空间几何相位差 $\Delta\psi = \psi_1 - \psi_0$ 为：

$$\Delta\psi = \frac{2\pi \, \Delta r}{\lambda} = \frac{2\pi d \sin\theta}{\lambda} \implies \theta = \arcsin\!\left(\frac{\lambda \, \Delta\psi}{2\pi d}\right)$$

**为什么阵元间距必须严格满足 $d \le \frac{\lambda}{2}$？**
因为反正弦相位提取的主值区间为 $\Delta\psi \in (-\pi, +\pi]$。一旦阵元间距 $d > \frac{\lambda}{2}$，当大角度斜入射（$\sin\theta \to \pm 1$）时，真实空间相位差 $|\Delta\psi| = \frac{2\pi d}{\lambda} |\sin\theta| > \pi$，发生 **$2\pi$ 空间混叠（Spatial Aliasing / 栅瓣 Grating Lobes）**——系统无法区分波是从左边 $+60^\circ$ 射来还是从右边某镜像角射来！在 $2.44\text{ GHz}$（$\lambda = 12.29\text{ cm}$）下，标准半波长间距取 $d = 0.5\lambda \approx \mathbf{6.14\text{ cm}}$（紧凑吸顶基站常取 $0.35\lambda \sim 0.45\lambda \approx 4.5 \sim 5.5\text{ cm}$），此时简化为极干净的 $\Delta\psi = \pi \sin\theta$。

### 3.2 完整手算算例：从原始 IQ 采样推算入射角与三维坐标

设天花板高度 $H = 3.00\text{ m}$ 处水平安装一台 BLE 5.1 AoA 基站（信道频率 $f = 2440\text{ MHz} \Rightarrow \lambda = 0.1229\text{ m}$，阵元间距 $d = \lambda / 2 = 0.06145\text{ m}$，采用 $2\ \mu\text{s}$ 切换槽 + $2\ \mu\text{s}$ 采样槽，即相邻天线采样时刻间隔 $\Delta t = 4\ \mu\text{s}$）：

1. **第一步（由 $8\ \mu\text{s}$ 参考期消除频率自旋）**：
    在参考天线 $A_0$ 上连续每 $1\ \mu\text{s}$ 采样测得平均每微秒相位递增率为 $\dot{\phi}_{\text{ref}} = +91.5^\circ/\mu\text{s}$（源于 $+250\text{ kHz}$ 单音频率 $360^\circ \times 0.25 = 90^\circ/\mu\text{s}$ 加上 $+4.17\text{ kHz}$ 收发晶振频偏贡献的 $+1.5^\circ/\mu\text{s}$）。
    因此跨越 $\Delta t = 4\ \mu\text{s}$ 切到天线 $A_1$ 时，本振与单音自身随时间旋转了：

    $$\Delta\phi_{\text{time}} = 4\ \mu\text{s} \times 91.5^\circ/\mu\text{s} = 366.0^\circ \equiv +6.0^\circ \pmod{360^\circ}$$

2. **第二步（提取纯空间相位差 $\Delta\psi$）**：
    设 $t_0$ 时刻 $A_0$ 测得 $(I_0, Q_0) = (0.707, 0.707) \Rightarrow \phi_0 = \text{atan2}(Q_0, I_0) = +45.0^\circ$；
    $t_0 + 4\ \mu\text{s}$ 时刻 $A_1$ 测得 $(I_1, Q_1) = (-0.1045, 0.9945) \Rightarrow \phi_1 = +96.0^\circ$。
    扣除时间自旋 $+6.0^\circ$，得到纯粹由空间波程差贡献的几何相位差：

    $$\Delta\psi = (\phi_1 - \phi_0) - \Delta\phi_{\text{time}} = (96.0^\circ - 45.0^\circ) - 6.0^\circ = +45.0^\circ = +\frac{\pi}{4}\text{ rad}$$

3. **第三步（反解入射角与地面水平投影偏移）**：
    因 $d = \lambda / 2$，代入 $\Delta\psi = \pi \sin\theta$：

    $$\sin\theta = \frac{\Delta\psi}{\pi} = \frac{\pi/4}{\pi} = 0.250 \implies \theta = \arcsin(0.250) \approx \mathbf{14.48^\circ}$$

    假设地面工人胸牌高度为 $h_{\text{tag}} = 1.20\text{ m}$（相对天花板垂直落差 $\Delta z = 3.00 - 1.20 = 1.80\text{ m}$），在单轴平面内标签距基站正下方的水平距离即为：

    $$x = \Delta z \cdot \tan\theta = 1.80\text{ m} \times \tan(14.48^\circ) = 1.80 \times 0.2582 \approx \mathbf{0.465\text{ m}}$$

    （实际二维吸顶基站采用 $3\times 3$ 或 $4\times 4$ 平面矩形/圆环面阵 URAs/UCAs，同时解算方位角 Azimuth $\phi$ 与俯仰角 Elevation $\theta$，单基站即可定出已知高度目标的 $(x, y)$ 坐标；两台以上基站三维射线交会即可同时解出未知高度 $(x, y, z)$！）

---

## 4. 抗多径超分辨算法（MUSIC）与真实物理失效边界

1. **为什么实际算法不能只做简单反正弦，而要跑 MUSIC / PDDA？**
    室内墙壁反射会让接收信号变成直达波与 $K$ 条反射波的相干矢量和 $\mathbf{x}(t) = \sum_{k=1}^{K} \mathbf{a}(\theta_k) s_k(t) + \mathbf{n}(t)$，简单相邻阵元求差会被反射波拉偏 $15^\circ \sim 40^\circ$！生产级基站（如 Silicon Labs RTL 库、u-blox XPLR-AOA）需要在 $M = 8 \sim 16$ 阵元阵列上采集协方差矩阵 $\mathbf{R}_{xx} = \mathbb{E}[\mathbf{x}\mathbf{x}^H]$，做特征值分解分离信号子空间与噪声子空间 $\mathbf{U}_N$，通过 **MUSIC（多重信号分类）空间谱峰搜索** $P_{\text{MUSIC}}(\theta) = \frac{1}{\mathbf{a}^H(\theta)\mathbf{U}_N \mathbf{U}_N^H \mathbf{a}(\theta)}$ 分辨出真实直达角。但注意：**$M$ 根天线的 MUSIC 算法最多只能分辨 $M - 1$ 个非相干信源**，且多径完全同频相干时还需先做空间平滑（Spatial Smoothing）去相干，吃掉部分阵列孔径！
2. **仰角增大引发的“杠杆误差放大”几何边界**：吸顶基站垂直向下看时，正下方（$\theta \in [0^\circ, 45^\circ]$）精度极高（$\pm 3^\circ$ 测角误差在 $\Delta z = 2\text{ m}$ 时水平误差仅 $\sim 10\text{ cm}$）；但一旦标签走到远处墙角（如仰角 $\theta = 75^\circ$，距基站水平 $6.7\text{ m}$），不仅贴片天线在大倾角处增益跌落、极化失配，而且正切导数 $\frac{\mathrm{d}(\tan\theta)}{\mathrm{d}\theta} = \sec^2\theta = \frac{1}{\cos^2 75^\circ} \approx \mathbf{14.9\times}$ 急剧膨胀——此时区区 $3^\circ$ 的多径测角偏差就会在地面放大成 **$1.56\text{ m}$ 的定位漂移**！因此吸顶 AoA 基站网格安装间距通常严格控制在安装层高的 **$1.5 \sim 2.5$ 倍**（例如 $3.5\text{ m}$ 层高每 $6 \sim 8\text{ m}$ 布一台基站）。
3. **天线互耦（Mutual Coupling）与射频开关相位校准成本**：距离仅 $5\text{ cm}$ 的多块贴片天线之间存在强烈的电磁近场互耦，加之 PCB 射频微带走线长度毫厘之差就会引入十余度固定相位偏置，量产基站必须在暗室实测并烧录阵列流形校准表（Calibration Matrix）。

---

## 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification Version 5.1 / 5.4*, Vol. 6, Part B, Section 2.5 (Constant Tone Extension and IQ Sampling), 2019–2023.  
[2] R. O. Schmidt, "Multiple Emitter Location and Signal Parameter Estimation (MUSIC)," *IEEE Transactions on Antennas and Propagation*, vol. 34, no. 3, pp. 276–280, Mar. 1986.  
[3] Silicon Labs, *AN1296: Application Development with Silicon Labs' RTL Library (Bluetooth AoA/AoD Direction Finding)*, Technical Application Note, 2023.  
[4] M. Cominelli, P. Patras, and F. Gringoli, "Dead on Arrival: An Empirical Study of The Bluetooth 5.1 Positioning System," in *Proc. ACM WiNTECH*, 2019, pp. 13–20.
