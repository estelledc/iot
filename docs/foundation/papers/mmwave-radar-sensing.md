---
schema_version: '1.0'
id: mmwave-radar-sensing
title: 毫米波雷达感知技术：从 FMCW 原理到 4D 成像雷达
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - radar-gesture-recognition-sensor
  - radar-level-sensor-fmcw
tags:
  - 毫米波雷达
  - FMCW
  - 点云
  - 手势识别
  - 生命体征
  - 4D成像
  - IoT感知
---
# 毫米波雷达感知技术：从 FMCW 原理到 4D 成像雷达

在养老院卫生间跌倒监测、卧室无感呼吸睡眠监护、全暗/浓烟车间周界安防以及全天候辅助驾驶感知中，光学摄像头面临隐私合规红线且在浓雾、水汽与逆光下致盲，热释电红外（PIR）传感器对静止躺卧人员彻底漏检。工作在 $60\text{–}64\,\text{GHz}$（室内免许可 ISM 频段）与 $76\text{–}81\,\text{GHz}$（车载与工业频段）的单片 CMOS 调频连续波（FMCW）毫米波雷达将毫米级微带天线阵列、射频收发链路与硬件 FFT 加速器集成在指甲盖尺寸的封装内，可穿透塑料机壳、衣物与浓烟水雾，单帧同步解算目标的**距离（Range）、径向速度（Doppler）、水平方位角（Azimuth）与俯仰角（Elevation）**四维物理量（具体垂直行业手势微多普勒与工业罐体液位测量可进一步参阅 [毫米波雷达手势识别传感器](radar-gesture-recognition-sensor.md) 与 [FMCW雷达液位计原理与设计](radar-level-sensor-fmcw.md)）[1][2]。

---

## 1. 线性 FMCW 啁啾信号物理与距离/速度/角度分辨率不跳步手算

### 1.1 混频差拍频率（Beat Frequency）与三维正交 FFT 解算机制

FMCW 雷达压控振荡器（VCO）发射频率随时间线性爬升的**啁啾（Chirp）信号**：设起始载频为 $f_c$（波长 $\lambda = c / f_c$），有效扫频带宽为 $B$，单个啁啾有效采样斜坡时长为 $T_c$，则调频斜率为 $S = B / T_c$，瞬时发射频率为 $f_{\text{TX}}(t) = f_c + S t$。

```text
频率 f ▲        ╱ 发射 Chirp f_TX(t)          [FMCW 雷达数据立方体 (Radar Data Cube) 3D-FFT]
f_c+B  │      ╱   ╱ 回波 f_RX(t) (延迟 τ=2R/c)   快时间维 (单 Chirp 内 Ns 个 ADC 点) ──(1D Range FFT)──> 距离门 R
       │    ╱ ↔ ╱   纵向频率差 = 拍频 f_b = S·τ  慢时间维 (一帧 Nc 个 Chirp 序列)   ──(2D Doppler FFT)─> 径向速度 v
f_c    │  ╱   ╱                                 空间阵列维 (N_TX × N_RX 虚拟阵元)  ──(3D Angle FFT)───> 方位/俯仰角 (θ, φ)
       └──────────────> 时间 t (周期 T_c)
```

距离 $R$、径向相对速度 $v$ 处的目标反射回波延迟 $\tau = \frac{2(R + v t)}{c}$。接收机混频器将发射本振信号与回波共轭混频并经中频（IF）低通滤波，直接吐出基带复中频（Complex I/Q）**拍频信号（Beat Signal）** $s_{\text{IF}}(t) = A \exp\!\left[j\left(2\pi f_b t + \phi_0\right)\right]$[2]：

1. **快时间维（距离与距离分辨率 $\Delta R$）**：
    忽略单啁啾微秒级内微小的多普勒频移项（在 $60/77\,\text{GHz}$ 宽扫频下 $f_D \ll f_b$），拍频与目标距离严格成正比：

    $$f_b = S \tau = \frac{2 B R}{c T_c}$$

    根据傅里叶变换频率分辨瑞利极限，时长为 $T_c$ 的矩形观测窗能分辨的最小拍频间隔为 $\Delta f_b = \frac{1}{T_c}$！将其代入拍频公式消去 $T_c$，立即得到雷达物理界最核心的铁律——**距离分辨率 $\Delta R$ 仅由有效扫频带宽 $B$ 唯一决定，与载频和斜坡时长无关**：

    $$\Delta R = \frac{c}{2 B}\, (\text{导出过程: } \Delta f_b = \frac{2 B \Delta R}{c T_c} = \frac{1}{T_c} \implies \Delta R = \frac{c}{2 B})$$

    最大不模糊探测距离则受中频抗混叠带宽 $f_{\text{IF},\max}$ 与 ADC 采样率 $f_s$ 限制（复数 I/Q 基带架构如 TI IWR6843 满足 $f_{\text{IF},\max} \le 0.9 f_s$；单路实数采样如 Infineon BGT60TR13C 满足 $f_{\text{IF},\max} \le 0.5 f_s$）：

    $$R_{\max} = \frac{c \, T_c \, f_{\text{IF},\max}}{2 B}$$

2. **慢时间维（多普勒测速与微位移初相 $\phi_0$）**：
    拍频信号的初始相位为 $\phi_0 = \frac{4\pi R}{\lambda}$。在一帧内以重复周期 $T_{\text{CRI}}$ 连续发射 $N_c$ 根完全相同的啁啾（总帧驻留时间 $T_f = N_c T_{\text{CRI}}$）：哪怕目标在相邻两根啁啾间仅移动了亚毫米位移 $\Delta R = v T_{\text{CRI}}$，距离门索引几乎不动，但该距离门复数的**相位**却跨啁啾精确旋转了 $\Delta\phi_D = \frac{4\pi v T_{\text{CRI}}}{\lambda}$！跨 $N_c$ 根啁啾做第二维慢时间 FFT（最小可分辨角频率步进 $\frac{2\pi}{N_c}$），并根据奈奎斯特相位不模糊判据 $\lvert \Delta\phi_D \rvert < \pi$，可得**速度分辨率 $\Delta v$** 与**最大不模糊径向速度 $v_{\max}$**[2]：

    $$\Delta v = \frac{\lambda}{2 N_c T_{\text{CRI}}} = \frac{\lambda}{2 T_f}, \qquad v_{\max} = \pm \frac{\lambda}{4 T_{\text{CRI}}}$$

3. **MIMO 虚拟阵列与到达角（AoA）空间维**：
    若芯片配备 $N_{\text{TX}}$ 根发射天线与 $N_{\text{RX}}$ 根接收天线，通过时分复用（TDM-MIMO）依次轮流开启各根发射天线，可在数字域合成最多 **$N_{\text{virt}} = N_{\text{TX}} \cdot N_{\text{RX}}$ 个等效虚拟接收阵元**（阵元间距 $d = \lambda / 2$）。平面波以入射角 $\theta$ 到达相邻阵元的波程差为 $d \sin\theta$，阵元间相位差为 $\Delta\phi_{\text{AoA}} = \frac{2\pi d \sin\theta}{\lambda} = \pi\sin\theta$，正横方向（$\theta = 0^\circ$）的 $3\,\text{dB}$ 角度分辨率为 $\Delta\theta \approx \frac{2}{N_{\text{virt}}}\,\text{rad}$[5]。

### 1.2 TI IWR6843（$60\text{–}64\,\text{GHz}$ 3T4R MIMO）完整波形参数不跳步手算

设设计一款会议室多人体跟踪与呼吸监测 $60\,\text{GHz}$ 雷达，基于 **TI IWR6843AOP** 配置 3 发 4 收 TDM-MIMO 波形：中心载频 $f_c = 62.0\,\text{GHz}$（波长 $\lambda = \frac{2.9979\times 10^8}{62.0\times 10^9} = 4.835\,\text{mm}$），有效扫频带宽 $B = 3.75\,\text{GHz}$，ADC 有效采样斜坡时长 $T_c = 50.0\,\mu\text{s}$（调频斜率 $S = 75.0\,\text{MHz}/\mu\text{s}$），复 I/Q 基带采样率 $f_s = 6.0\,\text{Msps}$（每啁啾 $300$ 点，有效中频上限 $f_{\text{IF},\max} = 0.9 f_s = 5.4\,\text{MHz}$）；单根啁啾含空闲复位共占 $80\,\mu\text{s}$，因 **3 根 TX 天线轮流分时发射**，同一 TX 天线两次发射间隔放大 $3$ 倍至 $T_{\text{CRI}} = 3 \times 80\,\mu\text{s} = 240.0\,\mu\text{s}$，每帧循环 $N_c = 64$ 轮（活跃帧长 $T_f = 64 \times 240\,\mu\text{s} = 15.36\,\text{ms}$）：

1. **距离分辨率与 $R = 3.00\,\text{m}$ 处人体的拍频**：

    $$\Delta R = \frac{2.9979 \times 10^8}{2 \times 3.75 \times 10^9} = \mathbf{4.00\,\text{cm}}, \qquad f_b(3.00\,\text{m}) = \frac{2 \times 3.75 \times 10^9 \times 3.00}{2.9979 \times 10^8 \times 50.0 \times 10^{-6}} = \mathbf{1.501\,\text{MHz}}$$

    中频带宽允许的最大测距上限：$R_{\max} = \frac{2.9979\times 10^8 \times 50\times 10^{-6} \times 5.4\times 10^6}{2 \times 3.75\times 10^9} = \mathbf{10.79\,\text{m}}$。
2. **TDM-MIMO 下的速度分辨率与最大不模糊速度折损**：

    $$\Delta v = \frac{4.835 \times 10^{-3}\,\text{m}}{2 \times 15.36 \times 10^{-3}\,\text{s}} = \mathbf{0.157\,\text{m/s}}, \qquad v_{\max} = \pm \frac{4.835 \times 10^{-3}\,\text{m}}{4 \times 240.0 \times 10^{-6}\,\text{s}} = \mathbf{\pm 5.04\,\text{m/s}}$$

    （注意工程坑点：若不计 3-TX 分时切换而误代入单啁啾周期 $80\,\mu\text{s}$，会把最大不模糊速度高估 $3$ 倍算成 $15.1\,\text{m/s}$！）
3. **方位角度分辨率与呼吸胸腔亚毫米微动相位灵敏度**：
    - 水平方向排布 $8$ 个 $\lambda/2$ 虚拟阵元（另 $4$ 个作俯仰排布）：$\Delta\theta_{\text{azim}} \approx \frac{2}{8}\,\text{rad} \times \frac{180^\circ}{\pi} = \mathbf{14.3^\circ}$（对比 4 片级联 12T16R 共 $192$ 虚拟通道的车载 **4D 成像雷达**，水平虚拟孔径达 $86\lambda$，角分辨率锐化至 **$<1.0^\circ\text{–}1.3^\circ$**，点云密度跃升至每帧数万点[5]）；
    - 静卧老人呼吸引起胸壁起伏仅 $\Delta d = 0.30\,\text{mm}$ 时，目标距离门内的慢时间解缠相位调制幅度高达：

        $$\Delta\phi_{\text{resp}} = \frac{4\pi \, \Delta d}{\lambda} = \frac{4 \times 3.1416 \times 0.30\,\text{mm}}{4.835\,\text{mm}} = \mathbf{0.780\,\text{rad} = 44.7^\circ}$$

        在 $4.0\,\text{cm}$ 宽的距离格里依然能高信噪比提取微米级胸壁起伏曲线！

---

## 2. 毫米波雷达 SoC 硬件谱系对比（低功 IoT vs 4D 车载成像）

| 芯片型号 | 频段与带宽 | 收发通道 (虚拟阵元) | 片上计算资源 | 典型功耗 | 封装与天线形式 | 典型工程定位 |
|----------|------------|---------------------|--------------|----------|----------------|--------------|
| Infineon BGT60TR13C | $58\text{–}63.5\,\text{GHz}$ ($5.5\,\text{GHz}$) | 1T3R (3 L 形阵元, 实采样 IF) | 纯射频前端 (SPI 吐 ADC 帧给外部 MCU) | $5\,\text{mW}$ (低占空比存在检测) | $6.5\times 5.0\,\text{mm}$ AiP 封装天线 | 智能电视/空调靠近唤醒、近距手势 |
| TI IWRL6432 | $57\text{–}64\,\text{GHz}$ ($7\,\text{GHz}$) | 2T3R (6 虚拟阵元) | Cortex-M4F + 硬件雷达加速器 HWA 1.2 | **$2\text{–}15\,\text{mW}$** (帧间深度断电架构) | 外置 PCB 微带或 AOP 封装天线 | 电池/门铃级低功耗人员存在与跌倒监测 |
| TI IWR6843AOP | $60\text{–}64\,\text{GHz}$ ($4\,\text{GHz}$) | 3T4R (12 虚拟 3D 阵元) | Cortex-R4F + C674x 浮点 DSP + HWA | $1.0\text{–}1.6\,\text{W}$ | 顶盖集成天线 (免高频罗杰斯板材!) | 养老病房多人轨迹跟踪、生命体征、工业安全幕 |
| TI AWR2944 (单/级联) | $76\text{–}81\,\text{GHz}$ ($5\,\text{GHz}$) | 4T4R (16 虚拟; 双片级联达 64+) | 双核 R5F (ASIL-D) + C66x DSP + HWA 2.0 | $2.2\text{–}3.0\,\text{W}$/片 | 需 Rogers RO3003/4835 高频射频叠层 | L2+/L3 前向 4D 成像点云雷达 (含俯仰高度维分离立交桥与路牌) |

**PCB 板材成本分水岭**：普通 FR-4 环氧玻纤板在 $60/77\,\text{GHz}$ 下介质损耗角正切极高（$\tan\delta \approx 0.02$）且介电常数公差粗糙，直接蚀刻微带天线会损失 $>6\,\text{dB}$ 辐射效率；若选非 AiP/AOP 裸射频芯片，PCB 顶层必须采用昂贵的 **Rogers RO4835 / RO3003** 高频聚四氟乙烯板材混压。因此中低批量物联网产品强烈推荐直接选用 **AiP / AOP（Antenna-on-Package，天线集成在芯片封装顶面）**型号（如 IWR6843AOP、BGT60TR13C），仅用普通廉价 4 层 FR-4 板即可完成量产[3][4]！

---

## 3. 含静态杂波抑制（MTI）与 TDM-MIMO 多普勒相位补偿的处理流水线

在真实房间与道路上，钢筋墙壁、金属办公桌的反射功率比人体强 $30\text{–}50\,\text{dB}$，且在 **TDM-MIMO** 模式下，由于 TX0、TX1、TX2 相隔 $\Delta t_{\text{tx}} = T_{\text{CRI}}/3$ 分时发射，运动目标在 TX1 和 TX2 发射期间已经移动了 $v \cdot \Delta t_{\text{tx}}$，给虚拟天线额外附加了一项**运动多普勒寄生相移 $\phi_{\text{err}}(m) = m \cdot \frac{\Delta\phi_D}{N_{\text{TX}}}$**！如果不先补偿该项就直接做第三维 Angle FFT，高速运动目标的波束指向角会严重扭曲甚至分裂成假鬼影[2]：

```python
"""
FMCW TDM-MIMO 雷达标准三维信号处理核心 (复数 I/Q 基带输入)
完整覆盖: 1D 距离 FFT -> 慢时间均值静态杂波滤除 (MTI) -> 2D 多普勒 FFT -> 1D/2D CA-CFAR 寻峰
          -> TDM-MIMO 运动多普勒相位解耦合补偿 -> 空间虚拟阵列波束测角 (AoA)
"""
import numpy as np


def process_tdm_mimo_frame(
    cube_tx_rx_chirp_adc: np.ndarray,
    fc_hz: float = 62.0e9,
    bw_hz: float = 3.75e9,
    t_cri_s: float = 240.0e-6,
    enable_mti: bool = True,
) -> list[dict]:
    """
    输入张量 shape: (n_tx, n_rx, n_chirps, n_samples), dtype=complex64
    其中 n_tx 根天线在每个 t_cri_s 周期内等间隔轮流分时发射 (Δt_tx = t_cri_s / n_tx)
    """
    c = 299792458.0
    lam = c / fc_hz
    n_tx, n_rx, n_chirps, n_samples = cube_tx_rx_chirp_adc.shape
    range_res = c / (2.0 * bw_hz)
    vel_res = lam / (2.0 * n_chirps * t_cri_s)

    # 1. 快时间维加 Hann 窗抑制强墙面距离旁瓣，执行 1D Range FFT (复 I/Q 全正频有效)
    win_r = np.hanning(n_samples)[None, None, None, :]
    range_cube = np.fft.fft(cube_tx_rx_chirp_adc * win_r, axis=-1)

    # 2. 静态杂波抑制 (MTI): 扣除每个距离门在慢时间维的复数均值 (零多普勒凹口滤波器)
    #    注: 若需保留完全屏息静止人体，可改用极慢更新的背景帧指数滑动背景减除
    if enable_mti:
        range_cube = range_cube - np.mean(range_cube, axis=2, keepdims=True)

    # 3. 慢时间维加窗，执行 2D Doppler FFT 并将零速移至中心索引 n_chirps // 2
    win_d = np.hanning(n_chirps)[None, None, :, None]
    rd_cube = np.fft.fftshift(np.fft.fft(range_cube * win_d, axis=2), axes=2)

    # 4. 非相干累加所有虚拟通道能量构造高信噪比 Range-Doppler 检测矩阵 P_rd: (n_chirps, n_samples)
    power_rd = np.sum(np.abs(rd_cube) ** 2, axis=(0, 1))

    # 5. 沿距离维执行单元平均恒虚警检测 (CA-CFAR, P_fa = 1e-4)
    guard, train, pfa = 2, 8, 1.0e-4
    alpha_cfar = (2 * train) * (pfa ** (-1.0 / (2 * train)) - 1.0)
    detections = []

    for d_idx in range(n_chirps):
        doppler_bin_offset = d_idx - (n_chirps // 2)
        # 相邻同 TX 啁啾间的多普勒相移 Δφ_D ∈ [-π, π)
        delta_phi_doppler = 2.0 * np.pi * doppler_bin_offset / n_chirps

        for r_idx in range(train + guard, n_samples - train - guard):
            left_noise = np.sum(power_rd[d_idx, r_idx - guard - train : r_idx - guard])
            right_noise = np.sum(power_rd[d_idx, r_idx + guard + 1 : r_idx + guard + train + 1])
            noise_est = (left_noise + right_noise) / (2.0 * train)

            if power_rd[d_idx, r_idx] > alpha_cfar * noise_est:
                # 6. 提取该目标的 (n_tx, n_rx) 复相位快照，执行关键的 TDM-MIMO 多普勒运动相移补偿!
                #    第 m 根 TX 比 TX0 晚发射 m * (T_CRI / n_tx)，需反向乘回 exp(-j * m * Δφ_D / n_tx)
                tx_indices = np.arange(n_tx)[:, None]
                tdm_phase_comp = np.exp(-1j * tx_indices * (delta_phi_doppler / n_tx))
                virt_vec = (rd_cube[:, :, d_idx, r_idx] * tdm_phase_comp).reshape(-1)

                # 7. 假设 1D 均匀半波长线阵，64 点零填充 Angle FFT 解算水平方位角 θ = arcsin(2*k/N_fft)
                n_ang = 64
                ang_spec = np.abs(np.fft.fftshift(np.fft.fft(virt_vec, n=n_ang)))
                k_peak = int(np.argmax(ang_spec)) - (n_ang // 2)
                sin_theta = np.clip(2.0 * k_peak / n_ang, -1.0, 1.0)

                detections.append({
                    "range_m": r_idx * range_res,
                    "velocity_mps": doppler_bin_offset * vel_res,
                    "azimuth_deg": float(np.degrees(np.arcsin(sin_theta))),
                    "snr_db": float(10.0 * np.log10(power_rd[d_idx, r_idx] / (noise_est + 1e-12))),
                })
    return detections
```

---

## 4. 真实失效边界与工程避坑

1. **塑料外壳天线罩（Radome）厚度与空气间隙谐振反射毁掉波束图**：虽然 $60/77\,\text{GHz}$ 电磁波能穿透塑料外壳，但塑料在毫米波频段的相对介电常数 $\varepsilon_r \approx 2.6\text{–}3.1$（以 PC/ABS $\varepsilon_r = 2.80$ 为例，介质内波长缩短为 $\lambda_d = \frac{4.84\,\text{mm}}{\sqrt{2.80}} = 2.89\,\text{mm}$）。若结构设计师随手将外壳壁厚画成**四分之一介质波长的奇数倍**（如 $0.72\,\text{mm}$ 或 $2.17\,\text{mm}$），外壳内外壁产生同相叠加的强烈驻波反射，不但衰减往返信号 $>5\,\text{dB}$，更会在天线上方激起表面波扭曲 MIMO 阵元相位，令测角误差暴涨 $15^\circ$ 以上！**毫米波天线罩设计铁律**：无金属漆（严禁电镀漆或含碳黑导电色母！）的均匀塑料罩厚度必须取**半介质波长的整数倍**（$t_{\text{radome}} = \frac{m \lambda_0}{2\sqrt{\varepsilon_r}}$，对 $62\,\text{GHz}$ PC 外壳最优厚度为 **$1.45\,\text{mm}$ 或 $2.90\,\text{mm}$**），且芯片天线顶面与外壳内壁之间保留约 $\lambda_0 / 2 \approx 2.4\,\text{mm}$ 的空气净空[3]。
2. **室内金属镜面多径“穿墙鬼影（Multipath Ghost）”**：毫米波对白灰墙、铁柜门、玻璃窗呈强镜面反射。当人在房间内走动时，电磁波沿“雷达 $\to$ 铁皮文件柜 $\to$ 人体 $\to$ 铁皮柜 $\to$ 雷达”折返，由于路径变长且带有与人体真实运动一致的多普勒速度，点云中会在**墙壁外侧对称镜像位置凭空变出一个跟着真人同步走路的“穿墙假人”**，导致房间人数统计翻倍！算法层必须提前录入房间边界框（Boundary Box）裁剪墙外镜像点，并在跟踪器（如扩展卡尔曼群目标跟踪 GTRACK）中压制远距离低信噪比共线二次回波。
3. **非接触心率测量中的呼吸谐波掩蔽与体动淹没**：静息胸壁呼吸振幅为 $0.3\text{–}1.5\,\text{mm}$（基频 $0.15\text{–}0.35\,\text{Hz}$），而心脏搏动传导至体表的微颤振幅仅有 **$0.02\text{–}0.08\,\text{mm}$**（基频 $0.9\text{–}1.8\,\text{Hz}$），能量比呼吸弱 $20\text{–}30\,\text{dB}$！一方面非正弦呼吸波形的 $3\text{–}5$ 次谐波正好掉进心率频带假冒心跳峰值；另一方面被测者哪怕翻身、打字或空调出风口吹动被单（体动幅度 $>5\,\text{mm}$），就会彻底淹没微米级心冲击信号。产品规范必须诚实限定生命体征心率提取仅在检测到目标处于**绝对静卧/静坐无体动窗口（Motion Energy Gate）**内输出置信度有效标志。

---

## 参考文献

[1] M. A. Richards, *Fundamentals of Radar Signal Processing*, 3rd ed., New York, NY: McGraw-Hill, 2022.
[2] S. Rao, "Introduction to mmWave Sensing: FMCW Radars," Texas Instruments White Paper SPYY005A, 2017.
[3] Texas Instruments, "IWR6843 / IWR6843AOP: Single-Chip 60- to 64-GHz mmWave Sensor," Datasheet SWRS219F & *mmWave Radar Radome Design Guide* (SPRACJ7), 2023.
[4] Infineon Technologies, "BGT60TR13C: XENSIV 60GHz Radar Sensor for Advanced Sensing," Datasheet, Rev. 2.4, 2023.
[5] S. Sun, A. P. Petropulu, and H. V. Poor, "MIMO Radar for Advanced Driver-Assistance Systems and Autonomous Driving: Advantages and Challenges," *IEEE Signal Processing Magazine*, vol. 37, no. 4, pp. 98–117, Jul. 2020.
[6] Texas Instruments, "IWRL6432: Low-Power 57- to 64-GHz Industrial mmWave Radar Sensor," Datasheet SWRS289A, 2023.
