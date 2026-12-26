---
schema_version: '1.0'
id: radar-gesture-recognition-sensor
title: 雷达手势识别传感器硬件与算法概述
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - radar-level-sensor-fmcw
tags:
  - 毫米波雷达
  - 手势识别
  - FMCW
  - 60GHz
  - 多普勒
  - 边缘AI
  - 隐私感知
---
# 雷达手势识别传感器硬件与算法概述

在厨房油污湿手控屏、卫浴/卧室无摄像头隐私交互、汽车座舱中控盲操以及智能穿戴微动控制中，光学摄像头与红外飞行时间（ToF）方案长期受困于三大痛点：**必须在整机面板上开透光黑孔破坏一体化防水外观、暗光或蒸汽水雾下信噪比骤降、以及卧室卫浴场景的隐私合规红线**。工作在 **$57\text{–}64\ \mathrm{GHz}$ 免许可频段的毫米波调频连续波（FMCW）微多普勒雷达**（如 Google Project Soli 芯片及商用主力 Infineon XENSIV BGT60TR13C [1, 2]）可直接隐藏在数毫米厚的不透明工程塑料外壳背面，利用高达 $5\text{–}7\ \mathrm{GHz}$ 的扫频带宽与 $\lambda \approx 5\ \mathrm{mm}$ 的短波长，在数十毫瓦功耗预算下同步解算手掌与手指的厘米级距离、每秒数厘米级径向微多普勒速度以及二维到达角（AoA）。

---

## 1. 60 GHz FMCW 距离-多普勒与天线相位中心 AoA 物理推导

### 1.1 快时间拍频测距与慢时间微多普勒测速

单帧（Frame）雷达观测由 $N_c$ 个等间隔发射的线性调频脉冲（Chirp）组成。单个 Chirp 在扫频时长 $T_c$ 内频率从 $f_0$ 线性爬升至 $f_0 + B$（调频斜率 $S = B / T_c$），相邻两个 Chirp 起始时刻间隔为脉冲重复周期 $T_{\mathrm{PRT}}$（$T_{\mathrm{PRT}} \ge T_c + T_{\mathrm{idle}}$）[1, 3]。

1. **快时间维（Fast-Time，单 Chirp 内采样）距离解算**：
    距离为 $R$、径向速度为 $v$ 的手部散射点回波延时 $\tau = \frac{2R}{c}$，与本振发射信号混频并经低通抗混叠滤波后，基带中频（拍频 Beat Frequency）信号频率 $f_b$ 与理论距离分辨率 $\Delta R$ 为：

$$
f_b = \frac{2 S R}{c} + \frac{2 v}{\lambda} \approx \frac{2 B R}{c \, T_c}, \qquad \Delta R = \frac{c}{2 B}
$$

2. **慢时间维（Slow-Time，跨 Chirp 同一距离单元相参累积）速度解算**：
    手部在相邻两个 Chirp 间隔 $T_{\mathrm{PRT}}$ 内产生的微小径向位移 $\Delta R_v = v \cdot T_{\mathrm{PRT}}$（毫米级，远小于距离分辨单元 $\Delta R$，故仍停留在同一个 Range Bin 内），却会在 $\lambda \approx 5\ \mathrm{mm}$ 载波上引起显著的**跨 Chirp 相位旋转 $\Delta\phi_D$** [1, 5]：

$$
\Delta\phi_D = \frac{4\pi \, v \, T_{\mathrm{PRT}}}{\lambda}
$$

   对同一距离门在 $N_c$ 个 Chirp 上做第二次慢时间 FFT（Doppler-FFT），无模糊最大可测径向速度 $v_{\max}$（对应奈奎斯特相移 $\lvert \Delta\phi_D \rvert = \pi$）与速度分辨率 $\Delta v$ 为：

$$
v_{\max} = \pm \frac{\lambda}{4 \, T_{\mathrm{PRT}}}, \qquad \Delta v = \frac{\lambda}{2 \, N_c \, T_{\mathrm{PRT}}}
$$

### 1.2 天线相位中心到达角（AoA）与半波长阵元间距约束

单发多收（SIMO，如 BGT60TR13C 封装内集成 L 型排列的 1 发 3 收微带贴片天线 AiP [2]）或虚拟孔径 MIMO（如 TI IWR6843AOP 3 发 4 收合成 12 个虚拟通道 [3]）依靠平面波到达相邻接收天线相位中心（间距 $d$）的路程差 $d \sin\theta$ 提取方位角 $\theta_{\mathrm{az}}$ 与俯仰角 $\theta_{\mathrm{el}}$：

$$
\Delta\phi_{\mathrm{AoA}} = \frac{2\pi \, d \sin\theta}{\lambda}, \qquad \theta = \arcsin\!\left(\frac{\lambda \, \Delta\phi_{\mathrm{AoA}}}{2\pi \, d}\right)
$$

为确保在整个前半球视场 $\theta \in (-90^\circ, +90^\circ)$ 内相位差 $\Delta\phi_{\mathrm{AoA}}$ 不超过 $[-\pi, +\pi)$ 发生**栅瓣角度混叠（Grating Lobes）**，接收天线相位中心物理间距必须严格设定为 $d = \frac{\lambda}{2}$（在 $60\ \mathrm{GHz}$ 下 $\frac{\lambda}{2} \approx \mathbf{2.5\ \mathrm{mm}}$，恰好允许把整组收发阵列封装进一颗 $6.5 \times 5.0\ \mathrm{mm}$ 的 BGA 塑封体内！）[2]。

```text
BGT60TR13C 片上 L 型 3Rx 相位中心布局 (俯视):
   [Rx1 (基准 0,0)] ◄── d = λ/2 ≈ 2.5 mm ──► [Rx3 (水平相位差 Δφ_x ──► 解算左右挥手方位角 θ_az)]
          ▲
          │ d = λ/2 ≈ 2.5 mm
          ▼
   [Rx2 (垂直相位差 Δφ_y ──► 解算上下挥手俯仰角 θ_el)]
```

---

## 2. 不跳步手算算例：60 GHz 手势帧参数全链路核算

**硬件配置**（对齐 Infineon BGT60TR13C 典型嵌入式手势寄存器配置 [2]）：扫频起点 $f_{\min} = 58.0\ \mathrm{GHz}$，终点 $f_{\max} = 63.0\ \mathrm{GHz}$（有效带宽 $B = 5.0\ \mathrm{GHz}$，中心载频 $f_c = 60.5\ \mathrm{GHz} \implies \lambda = \frac{2.998 \times 10^8}{60.5 \times 10^9} = \mathbf{4.955\ \mathrm{mm}}$）。基带实数/单通道 ADC 采样率 $f_s = 2.0\ \mathrm{MSPS}$，单 Chirp 采样点数 $N_s = 64$，Chirp 重复周期 $T_{\mathrm{PRT}} = 400\ \mu\mathrm{s}$，每帧发射 $N_c = 32$ 个 Chirp，帧率 $f_{\mathrm{frame}} = 25\ \mathrm{fps}$（帧周期 $40\ \mathrm{ms}$）：

1. **核算单 Chirp 持续时长、调频斜率与最大无混叠距离**：
    - 有效采样窗长 $T_c = \frac{N_s}{f_s} = \frac{64}{2.0 \times 10^6} = \mathbf{32.0\ \mu\mathrm{s}}$；调频斜率 $S = \frac{5.0 \times 10^9}{32.0 \times 10^{-6}} = \mathbf{1.5625 \times 10^{14}\ \mathrm{Hz/s}}$（$156.25\ \mathrm{MHz/\mu s}$）。
    - 物理距离分辨率 $\Delta R = \frac{2.998 \times 10^8}{2 \times 5.0 \times 10^9} = \mathbf{3.00\ \mathrm{cm}}$（足以区分手掌主体与前伸手指的径向层次）。
    - 实数 ADC 奈奎斯特最高拍频 $f_{b,\max} = \frac{f_s}{2} = 1.0\ \mathrm{MHz}$（产生 $N_s / 2 = 32$ 个正频率距离门），最大探测距离：

        $$R_{\max} = \frac{c \, f_{b,\max}}{2 S} = \frac{2.998 \times 10^8 \times 1.0 \times 10^6}{2 \times 1.5625 \times 10^{14}} = \mathbf{0.959\ \mathrm{m}} \quad (= 32 \times 3.00\ \mathrm{cm})$$

2. **核算慢时间微多普勒速度范围与挥手落点**：
    - 最大无混叠径向速度：$v_{\max} = \pm \frac{4.955 \times 10^{-3}\ \mathrm{m}}{4 \times 400 \times 10^{-6}\ \mathrm{s}} = \mathbf{\pm 3.10\ \mathrm{m/s}}$（完全覆盖快速挥手峰值速度 $1.5\text{–}2.5\ \mathrm{m/s}$ 而不发生速度折叠）。
    - 帧驻留相参积分时间 $T_{\mathrm{CPI}} = N_c \cdot T_{\mathrm{PRT}} = 32 \times 0.4\ \mathrm{ms} = 12.8\ \mathrm{ms}$，速度分辨率 $\Delta v = \frac{4.955 \times 10^{-3}}{2 \times 0.0128} = \mathbf{0.194\ \mathrm{m/s}}$。
    - 当手掌在 $R = 0.30\ \mathrm{m}$（第 $10$ 号距离门）、方位偏右 $\theta_{\mathrm{az}} = +30^\circ$ 处以径向分量 $v = -1.16\ \mathrm{m/s}$ 靠近面板推按时：多普勒频移 $f_D = \frac{2 \times 1.16}{4.955 \times 10^{-3}} = +468.2\ \mathrm{Hz}$，精准落在多普勒第 $-6$ 号速度单元；同时水平天线对 `Rx1` 与 `Rx3`（间距 $d = \lambda/2$）在该 `(Range=10, Doppler=-6)` 复数峰值点上的相位差为 $\Delta\phi_x = \pi \sin(30^\circ) = \mathbf{+\frac{\pi}{2}\ \mathrm{rad}}\ (+90^\circ)$！
3. **核算占空比功耗账本**：
    每 $40\ \mathrm{ms}$ 帧周期内，射频发射与 PLL 仅开启约 $32 \times 55\ \mu\mathrm{s} = 1.76\ \mathrm{ms}$（其余时间处于 Chirp 间浅休眠与帧间 $27.2\ \mathrm{ms}$ 深度断电 Deep Sleep）。即便射频开启瞬态功耗为 $210\ \mathrm{mW}$，帧平均射频功耗也被占空比压低至 $210 \times \frac{1.76}{40} + P_{\mathrm{idle}} \approx \mathbf{12\text{–}18\ \mathrm{mW}}$；若平时无人时降入 $2\ \mathrm{fps}$ 单 Chirp 存在唤醒模式（Presence Detection），待机平均功耗更可压至 **$< 1.5\ \mathrm{mW}$** [2]。

---

## 3. 嵌入式二维 RDM 杂波抑制 + 单脉冲测角流水线实现

近距室内环境中，静止外壳内反射、桌面与人体躯干回波比手指动态散射强 **$30\text{–}50\ \mathrm{dB}$**。在做 Doppler-FFT 前，**必须先沿慢时间维减去帧内均值（或一阶动目标显示 MTI 高通滤波）剥离零多普勒静态杂波**，否则强静止峰的旁瓣会淹没微动手指。以下为可直接移植至 Cortex-M4F/M7（CMSIS-DSP）的紧凑三维数据立方体（Data Cube）特征提取算法：

```python
import numpy as np

def extract_gesture_features_1tx3rx(raw_cube: np.ndarray, range_res_m: float = 0.03,
                                    vel_res_ms: float = 0.194) -> dict:
    """
    输入 raw_cube: shape = (3, N_c=32, N_s=64), 3 通道实数 ADC 帧 (Rx0=基准, Rx1=垂直偏移, Rx2=水平偏移)
    输出: 去除静态杂波后的主散射体 (距离 R, 径向速度 v, 水平方位角 az_deg, 垂直俯仰角 el_deg, 峰值信噪比)
    """
    num_rx, n_c, n_s = raw_cube.shape
    # 1. 快时间加 Hann 窗 + 实数 Range-FFT -> shape: (3, 32, 33), 截取前 32 个有效距离门
    win_fast = np.hanning(n_s)[None, None, :]
    # 先减去单 Chirp 直流偏置，再做快时间 FFT
    cube_zero_dc = raw_cube - np.mean(raw_cube, axis=2, keepdims=True)
    range_profiles = np.fft.rfft(cube_zero_dc * win_fast, axis=2)[:, :, : (n_s // 2)]

    # 2. MTI 静态杂波剔除: 沿慢时间轴减去各距离门的复数均值 (彻底抹除外壳盖板、墙壁与静止躯干!)
    mti_profiles = range_profiles - np.mean(range_profiles, axis=1, keepdims=True)

    # 3. 慢时间加 Hann 窗 + Doppler-FFT -> 复数 Range-Doppler 张量 shape: (3, 32, 32)
    win_slow = np.hanning(n_c)[None, :, None]
    rdm_complex = np.fft.fftshift(np.fft.fft(mti_profiles * win_slow, axis=1), axes=1)

    # 4. 三天线非相干功率累加提高检测信噪比，屏蔽最近第 0~1 号天线耦合盲区 bin
    power_rdm = np.sum(np.abs(rdm_complex) ** 2, axis=0)
    power_rdm[:, :2] = 0.0

    # 寻找动态主峰并与本底中位数对比做恒虚警门限保护 (简易鲁棒 CFAR, 门限 +13 dB = 20x 功率)
    noise_floor = float(np.median(power_rdm[:, 2:]) + 1e-12)
    dop_idx, rng_idx = np.unravel_index(np.argmax(power_rdm), power_rdm.shape)
    peak_snr_db = 10.0 * np.log10(float(power_rdm[dop_idx, rng_idx]) / noise_floor)
    if peak_snr_db < 13.0:
        return {"detected": False}

    # 5. 相位比较单脉冲测角 (Phase-Comparison Monopulse AoA, d = lambda / 2)
    c0 = rdm_complex[0, dop_idx, rng_idx]
    c_el = rdm_complex[1, dop_idx, rng_idx]
    c_az = rdm_complex[2, dop_idx, rng_idx]
    dphi_az = np.angle(c_az * np.conj(c0))  # [-pi, pi]
    dphi_el = np.angle(c_el * np.conj(c0))

    az_deg = float(np.degrees(np.arcsin(np.clip(dphi_az / np.pi, -1.0, 1.0))))
    el_deg = float(np.degrees(np.arcsin(np.clip(dphi_el / np.pi, -1.0, 1.0))))
    vel_ms = (dop_idx - (n_c // 2)) * vel_res_ms
    rng_m  = rng_idx * range_res_m

    return {
        "detected": True,
        "range_m": round(rng_m, 3),
        "velocity_m_s": round(vel_ms, 3),
        "azimuth_deg": round(az_deg, 1),
        "elevation_deg": round(el_deg, 1),
        "snr_db": round(peak_snr_db, 1),
    }
```

把连续 $15\text{–}25$ 帧（约 $0.6\text{–}1.0\ \mathrm{s}$ 手势窗口）提取出的五维轨迹时间序列 $[R(t), v(t), \theta_{\mathrm{az}}(t), \theta_{\mathrm{el}}(t), \mathrm{SNR}(t)]$ 送入一个仅 **12 KB 参数量的 INT8 一维时序卷积网络（1D-TCN）或 GRU**，在 STM32L4/H7 上每帧推理耗时不足 $0.4\ \mathrm{ms}$，即可稳健分类左滑、右滑、上滑、下滑、推按点击与空中顺/逆时针旋钮调音 [1, 2]。

---

## 4. 真实失效边界与天线罩（Radome）结构防坑

1. **塑料外壳厚度与空气隙选错造成 $60\ \mathrm{GHz}$ 驻波相消与测角畸变**
    - **失效机理**：$60\ \mathrm{GHz}$ 自由空间波长仅 $5.0\ \mathrm{mm}$，在聚碳酸酯（PC，$\varepsilon_r \approx 2.9$）塑料壳体内的介质波长缩短至 $\lambda_d = \frac{\lambda_0}{\sqrt{\varepsilon_r}} \approx 2.94\ \mathrm{mm}$。若工业设计随意开模做成 $\frac{\lambda_d}{4} \approx 0.73\ \mathrm{mm}$ 或 $\frac{3\lambda_d}{4} \approx 2.20\ \mathrm{mm}$ 厚的外壳，上下表面反射波同相叠加产生最强驻波反射，双程插损恶化 $4\text{–}6\ \mathrm{dB}$ 且严重扭曲 3Rx 通道间的相位一致性（测出的左右挥手角度直接反相跳变！）[2]。更严禁在外壳表面喷涂含铝粉的金属银漆或电镀装饰圈。
    - **工程对策**：依据 Infineon AN597 天线罩设计规范 [2]，无损透波谐振窗口厚度应取介质半波长的整数倍 **$t_{\mathrm{radome}} = k \frac{\lambda_0}{2\sqrt{\varepsilon_r}}$**（对 PC/ABS 首选 **$1.45\text{–}1.50\ \mathrm{mm}$** 或 $2.95\ \mathrm{mm}$ 均匀壁厚，且芯片顶面到外壳内壁保留 $\ge \lambda_0 / 2 \approx 2.5\ \mathrm{mm}$ 空气隙避开反应近场区）。
2. **窗帘微晃、吊扇与路过行人引发“隔空误触发”**
    - **失效机理**：微多普勒对任何进入视场的运动散射体一视同仁——距离开关面板 $1.2\ \mathrm{m}$ 处走过的人或空调吹动的窗帘，径向速度同样落在 $0.3\text{–}1.5\ \mathrm{m/s}$，若无严格空间门控会导致电灯半夜自动乱开。
    - **工程对策**：必须在快时间距离维施加**硬距离门控（Range Gating，例如仅锁定 $R \in [0.06\ \mathrm{m}, 0.40\ \mathrm{m}]$ 的近场交互球壳，直接丢弃 $>0.45\ \mathrm{m}$ 距离门）**，并要求手势起始与结束具有明确的进出边界与连续轨迹置信度门限。
3. **3Rx 小孔径对双指精细并拢动作的物理衍射极限**
    - **失效边界**：单发三收在水平/垂直方向各只有 2 个阵元孔径（瑞利角分辨率约为 $\Delta\theta \approx \frac{\lambda}{N_{\mathrm{ant}} d} \approx 57^\circ$；单脉冲测角虽能精确追踪**单一主散射质心**从 $-30^\circ$ 移到 $+30^\circ$，却无法在**同一距离门和同一瞬时速度**下分辨张开距离仅 $3\ \mathrm{cm}$ 的两根静止手指）。若需区分细粒度手指姿态，必须依赖手指搓动时的**时频微多普勒包络差异**（Soli 路线 [1]）或升级至 12 虚拟通道以上的 MIMO 阵列。

---

## 5. 参考文献

[1] Lien, J., Gillian, N., Karagozler, M. E., et al. "Soli: Ubiquitous Gesture Sensing with Millimeter Wave Radar." *ACM Transactions on Graphics (SIGGRAPH)*, 35(4), Article 142, 2016.
[2] Infineon Technologies AG. *XENSIV BGT60TR13C 60 GHz Radar Sensor for Advanced Sensing Datasheet*, v2.4, 2023; & *AN597: Radome Design Guide for 60 GHz Radar Sensors*.
[3] Texas Instruments. *IWR6843AOP Single-Chip 60- to 64-GHz mmWave Sensor Antenna-on-Package (AoP) Datasheet* (SWRS237) & *The Fundamentals of Millimeter Wave Radar Sensors* (SPYY005), 2020.
[4] ETSI. *EN 305 550 V2.1.0: Short Range Devices (SRD); Radio Equipment to Be Used in the 40 GHz to 246 GHz Frequency Range*; & *FCC 47 CFR § 15.255 (57–71 GHz Operation)*.
[5] Chen, V. C. *The Micro-Doppler Effect in Radar*, 2nd ed., Artech House, 2019.
