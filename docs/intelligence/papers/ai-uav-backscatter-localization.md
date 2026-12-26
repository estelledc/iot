---
schema_version: '1.0'
id: ai-uav-backscatter-localization
title: 零能耗 IoT 中 UAV 辅助反向散射定位与 ISAC 综述
layer: 5
content_type: paper_reading
difficulty: frontier
reading_time: 22
prerequisites:
  - backscatter-communication
  - 6g-isac-iot
  - reinforcement-learning-edge
tags:
  - Zero-Energy IoT
  - UAV
  - Backscatter
  - ISAC
  - AI优化
target_paper:
  title: "AI-Empowered UAV-Assisted Backscatter Localization and ISAC for Zero-Energy IoT: A Comprehensive Survey"
  authors:
    - Ruhul Amin Khalil
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2606.23125v1
---
# 零能耗 IoT 中 UAV 辅助反向散射定位与 ISAC 综述

在大型立体仓储万级货品盘点、广域农田微环境传感、桥梁隐蔽构件监测以及灾后废墟物资搜寻中，给数万个微型节点定期更换电池或铺设供电线在工程上完全不可行。迈向 6G 与 3GPP Release 19 **环境物联网（Ambient IoT / Zero-Energy IoT）**[6] 的核心硬件载体是**无电池反向散射标签（Battery-free Backscatter Tag）**：标签彻底砍掉了耗电数十毫瓦的主动射频本地振荡器（LO）与功率放大器（PA），仅靠微瓦级 CMOS 开关在两种负载阻抗 $Z_0, Z_1$ 之间切换天线反射系数 $\Gamma(t)$，把外部入射射频波同时当作**无线供能源**和**调制反射载波**[1][2]。

然而，一旦尝试用地面固定基站对无源反向散射标签做大范围通信与高精度定位，就会立刻撞上两堵严苛的电磁物理学硬墙：**双程级联信道四次方路径损耗**与**整流器冷启动自举电压死区**。Khalil 在 `arXiv:2606.23125v1`（2026）[1] 中采用 PRISMA 系统综述方法，全面梳理了如何引入**无人机（UAV）三维机动抵近充能/读取**、**通感一体化（ISAC）共享频谱波形**与**人工智能（DRL / 深度信道参数估计）**协同破解无源定位瓶颈。本文从级联链路预算出发，推演单/双基地几何观测模型、通感联合轨迹波束优化公式、克拉美-罗下界（CRLB）决定机制及真实物理边界。

---

## 1. 为什么无源反向散射定位迫使引入 UAV？双程四次方衰减与冷启动门限

### 1.1 级联信道双程路径损耗公式（雷达方程效应）

设射频激励发射机（Carrier Emitter, CE）位于 $\mathbf{q}_{\text{tx}}$，发射功率为 $P_t$，发射天线增益为 $G_t$；无源标签位于未知地面坐标 $\mathbf{p}_{\text{tag}}$，天线增益为 $G_{\text{tag}}$；接收读写器（Reader）位于 $\mathbf{q}_{\text{rx}}$，接收天线增益为 $G_r$，载波波长为 $\lambda = c / f_c$。令前向激励距离为 $d_1 = \|\mathbf{q}_{\text{tx}} - \mathbf{p}_{\text{tag}}\|_2$，反向反射距离为 $d_2 = \|\mathbf{q}_{\text{rx}} - \mathbf{p}_{\text{tag}}\|_2$。

无源标签必须同时完成两件事：将一部分入射能量送入肖特基二极管整流倍压电路自举供电，同时以差分雷达散射效率（调制反射损耗因子）$\eta_{\text{tag}} \in (0, 1)$ 将基带信息调制到反射波上。在视距（LoS）自由空间模型下：

1. **标签芯片端口捕获的前向入射功率**：

    $$P_{\text{inc}}(d_1) = P_t G_t G_{\text{tag}} \left(\frac{\lambda}{4\pi d_1}\right)^2 \propto d_1^{-2}$$

2. **经历“前向传播 $d_1 \to$ 标签阻抗调制损耗 $\eta_{\text{tag}} \to$ 反向传播 $d_2$”级联信道后，到达接收机的有效散射回波功率**[1][2]：

    $$P_r(d_1, d_2) = P_t G_t G_{\text{tag}}^2 G_r \, \eta_{\text{tag}} \left(\frac{\lambda}{4\pi}\right)^4 \frac{1}{d_1^2 \, d_2^2} \propto d_1^{-2} d_2^{-2}$$

当系统采用收发合一的**单基地架构（Monostatic，$d_1 = d_2 = d$）**时，回波功率随距离呈**残酷的四次方衰减 $P_r \propto d^{-4}$**（对数域每拉远 $10$ 倍距离，单程主动无线电仅衰减 $20\text{ dB}$，而反向散射回波暴跌 **$40\text{ dB}$** 即衰减一万倍！）。更致命的是，无源整流电路存在非线性的**冷启动电压门限（Cold-Start Sensitivity Threshold）** $P_{\text{th}}$（商用无源 UHF/Sub-1GHz 标签典型值为 **$-18\text{ dBm} \sim -22\text{ dBm}$，即 $6.3\,\mu\text{W} \sim 15.8\,\mu\text{W}$**）：一旦 $P_{\text{inc}}(d_1) < P_{\text{th}}$，整流二极管无法导通自举，标签状态机彻底断电静默，无论接收机底噪多低、积分时间多长都收不到半个比特！

### 1.2 UAV 机动引入的三重物理增益

地面固定读写器隔着货架或植被遮挡（非视距 NLoS 路径损耗指数升至 $n \approx 3.5$，双程衰减变成 $d^{-7}$！）在十几米外就彻底掉进冷启动死区。引入 UAV 带来了不可替代的三重物理收益[1]：

1. **抵近压缩 $d_1$（或 $d_2$）并恢复高仰角 LoS 信道**：UAV 飞抵目标区域上方数米至十余米处，将级联损耗指数从地面遮挡 NLoS 拉回自由空间 LoS，把入射功率直接推过 $P_{\text{th}}$ 激活休眠标签；
2. **灵活切换单基地 / 双基地拓扑（Monostatic vs. Bistatic）**：UAV 既可单机挂载全双工 ISAC 收发机（单基地），也可与地面环境射频源（蜂窝基站/Wi-Fi AP）或第二架伴飞 UAV 构成**双基地分离架构**——让大功率激励源紧贴标签充能（$d_1$ 极小），接收 UAV 在空中免受同频自干扰（Direct-Link Interference）巡航测向测相；
3. **动态飞行轨迹合成宽基线虚拟天线孔径（Synthetic Aperture）**：单架小尺寸无人机物理天线阵列孔径有限（仅十余厘米），但沿航迹在多个空间坐标点 $\{\mathbf{q}_1, \dots, \mathbf{q}_K\}$ 连续采样相干反向散射回波，等效在空中拉出了一条长达数米至数十米的**三维虚拟锚点阵列**，彻底改善几何定位条件[3][4]。

---

## 2. 几何定位观测模型、ISAC 联合优化公式与 CRLB 物理杠杆

### 2.1 相位、多子载波测距、RSS 与 AoA 联合观测模型

设待定位无源标签静止于 $\mathbf{p} = [x, y, z]^\top$。在第 $k \in \{1, \dots, K\}$ 个航迹采样时刻，激励源位于 $\mathbf{q}_{\text{tx}, k}$，配备 $M_a$ 元天线阵列的 UAV 接收机位于 $\mathbf{q}_{\text{rx}, k}$（单基地时 $\mathbf{q}_{\text{tx}, k} = \mathbf{q}_{\text{rx}, k} = \mathbf{q}_k$）。级联双程几何路径总长为：

$$R_k(\mathbf{p}) = \|\mathbf{q}_{\text{tx}, k} - \mathbf{p}\|_2 + \|\mathbf{q}_{\text{rx}, k} - \mathbf{p}\|_2$$

在搭载 OFDM 通信感知一体化（ISAC）波形的系统中（含 $M_f$ 个正交子载波，第 $m$ 个子载波频率为 $f_m = f_c + m \Delta f$），剥离标签已知前导调制码后，接收端可同时提取三类互补几何观测量[1][3][4]：

1. **多频载波相位与双程传播时延（ToF / Phase）**：

    $$\phi_{k, m} = \left(-\frac{2\pi f_m}{c} R_k(\mathbf{p}) + \phi_{\text{tag}}(P_{\text{inc}, k}) + \phi_{\text{offset}} + w_{\phi}\right) \bmod 2\pi$$

    单频载波相位对距离极度敏感（$915\text{ MHz}$ 下距离变化 $1\text{ cm}$ 相位就转约 $22^\circ$），但存在半波长（$\lambda/2 \approx 16.4\text{ cm}$）的 $2\pi$ 整周模糊；利用跨子载波相位差 $\frac{\partial \phi_{k,m}}{\partial f_m} = -\frac{2\pi}{c} R_k(\mathbf{p})$ 先解出无模糊粗距离，再用载波相位联合多航迹点 SAR 相干聚焦，即可锁定厘米~分米级精确坐标。
2. **阵列到达角（Angle of Arrival, AoA）**：UAV 机载半波长间距（$d_a = \lambda/2$）天线阵列接收导向矢量 $\mathbf{a}(\theta_k, \varphi_k)$ 提取标签相对机体的俯仰角 $\theta_k$ 与方位角 $\varphi_k$（通过 MUSIC、ESPRIT 或轻量复数 CNN 估计）。
3. **接收信号强度（RSS）**：由 $P_{r, k} \propto d_{1,k}^{-2} d_{2,k}^{-2}$ 提供无需相位同步的初始搜索区域边界。

### 2.2 厘米~分米级定位克拉美-罗下界（CRLB）的三大决定因素

对于未知标签位置参数向量 $\boldsymbol{\eta} = [\mathbf{p}^\top, \phi_{\text{offset}}]^\top$，任何无偏位置估计器 $\hat{\mathbf{p}}$ 的均方误差（MSE）下界受费雪信息矩阵（Fisher Information Matrix, FIM）$\mathbf{J}(\boldsymbol{\eta})$ 逆矩阵约束：

$$\mathbb{E}\left[\|\hat{\mathbf{p}} - \mathbf{p}\|_2^2\right] \ge \mathrm{CRLB}(\mathbf{p}) = \mathrm{Tr}\left(\left[\mathbf{J}^{-1}(\boldsymbol{\eta})\right]_{1:3,\, 1:3}\right)$$

在加性高斯白噪声信道下，跨 $K$ 个航迹点的等效位置信息矩阵可写为各观测点几何方向张量与测距信息强度 $\xi_k$ 的叠加：$\mathbf{J}_{\mathbf{p}} = \sum_{k=1}^{K} \xi_k \, \mathbf{u}_k \mathbf{u}_k^\top$（其中 $\mathbf{u}_k = \frac{1}{2}\nabla_{\mathbf{p}} R_k(\mathbf{p})$ 为双程梯度方向向量）。该式直接揭示了决定定位下界能否打进厘米~分米级的三大物理杠杆[1][5]：

1. **回波信噪比（四次方距离杠杆）与有效均方根带宽 $\beta_{\text{rms}}$**：单点测距信息强度满足 $\xi_k \propto \mathrm{SNR}_k \cdot \beta_{\text{rms}}^2 \propto \frac{P_t \beta_{\text{rms}}^2}{d_{1,k}^2 d_{2,k}^2 N_0}$。ISAC 波形有效带宽 $\beta_{\text{rms}}$ 越宽、UAV 抵近使 $d_1 d_2$ 越小，$\xi_k$ 按四次方急剧放大；
2. **航迹空间几何精度衰减因子（GDOP，张角决定矩阵满秩性）**：**哪怕信噪比再高，如果 UAV 悬停在空中某一点不动，或者沿着正对标签的径向直线飞，所有时刻的梯度向量 $\mathbf{u}_k$ 全部平行共线，$\sum_k \xi_k \mathbf{u}_k \mathbf{u}_k^\top$ 是一个秩为 $1$ 的奇异矩阵，垂直于视线方向的横向定位 CRLB 等于无穷大**！UAV 必须围绕标签飞出具有足够角度跨度（理想张角接近 $90^\circ\sim 120^\circ$ 圆弧）的三维轨迹，让 $\mathbf{J}_{\mathbf{p}}$ 的最小特征值最大化；
3. **机载自定位基准不确定度传导**：上述理想 CRLB 假设锚点坐标 $\mathbf{q}_k$ 绝对精确；真实情况下机载导航误差协方差 $\boldsymbol{\Sigma}_{\text{uav}}$ 会直接叠加进标签定位误差下界（$\mathrm{MSE}_{\text{total}} \gtrsim \mathrm{CRLB}_{\text{ideal}} + c_{\text{geom}}\mathrm{Tr}(\boldsymbol{\Sigma}_{\text{uav}})$）。

### 2.3 ISAC 联合轨迹、波束赋形与资源分配优化问题（AI 介入点）

在通感一体（ISAC）框架下，多天线 UAV 在离散飞行时隙 $k \in \{1, \dots, K\}$ 同时优化三维航迹 $\mathbf{q}[k]$ 与发射波束赋形矩阵 $\mathbf{W}[k]$：同一无线帧既要维持地面通信用户的吞吐率、推开无源标签的冷启动整流门限 $P_{\text{th}}$，又要在无人机有限电池推进能量 $E_{\max}$ 内最小化目标标签群 $\mathcal{U}$ 的总定位 CRLB[1][5]：

$$\min_{\{\mathbf{q}[k],\, \mathbf{W}[k]\}_{k=1}^{K}} \sum_{u \in \mathcal{U}} \mathrm{Tr}\left(\left[\mathbf{J}_u^{-1}\left(\{\mathbf{q}[k], \mathbf{W}[k]\}\right)\right]_{1:3, 1:3}\right) - \lambda_c \sum_{k=1}^{K} R_{\text{comm}}[k]$$

$$\text{s.t.} \quad \text{(C1 冷启动唤醒门限): } P_{\text{inc}, u}\left(\mathbf{q}[k], \mathbf{W}[k]\right) \ge P_{\text{th}}, \quad \forall u \in \mathcal{U}_{\text{active}}[k]$$

$$\text{(C2 通信与感知解调门限): } \mathrm{SINR}_{\text{comm}}[k] \ge \gamma_c, \quad \mathrm{SINR}_{\text{back}, u}[k] \ge \gamma_b$$

$$\text{(C3 无人机运动学与推进总能量预算): } \|\mathbf{q}[k+1] - \mathbf{q}[k]\|_2 \le v_{\max}\Delta t, \quad \sum_{k=1}^{K} \left(P_{\text{prop}}(\|\mathbf{v}[k]\|) + \|\mathbf{W}[k]\|_F^2\right)\Delta t \le E_{\max}$$

该问题因目标函数含矩阵求逆 $\mathbf{J}_u^{-1}$、约束 (C1)/(C2) 含 $d_1^{-2}d_2^{-2}$ 强非凸耦合，且事先不知道未知标签的精确位置（必须边飞、边粗估位置、边调整下一步飞往信息增益最大的视角——即**主动感知 Active Sensing POMDP**），传统离线凸近似（SCA/SDR）每次迭代需数秒且依赖先验坐标，无法机载实时运行。综述总结了 AI 在该闭环中的三大实质分工[1]：

- **深度强化学习（PPO / SAC / 多无人机协同 MADDPG）在线航迹与波束控制**：以当前位置后验协方差（信念地图 Belief Map）、瞬时回波 RSS/CSI 与剩余推进电量为状态，实时输出下一时隙无人机速度矢量 $\mathbf{v}[k]$ 与波束指向角，在未知遮挡环境下自主飞出高 FIM 增益的环绕充能航迹；
- **深度学习抗多径信道参数提取**：用轻量复数 CNN / ResNet 从室内或林区多径混叠的 OFDM 信道频率响应（CFR）中剥离首达视距径（LoS Path）的真实相位与 AoA；
- **无源标签碰撞分离与弱信号盲检测**：大规模盘点时利用神经网络解混并发反射标签信号。

---

## 3. 最小可跟算例：双程链路预算死区突破与航迹几何 CRLB 对比

### 3.1 手算链路预算：$30\text{ m}$ 地面读写器死区 vs $5\text{ m}$ UAV 抵近激活

取 Sub-1GHz 物联网免许可频段 $f_c = 915\text{ MHz}$（波长 $\lambda = \frac{3\times 10^8}{9.15\times 10^8} = 0.3279\text{ m}$，$1\text{ m}$ 自由空间基准损耗 $L_0 = 20\log_{10}\left(\frac{4\pi}{0.3279}\right) = \mathbf{31.67\text{ dB}}$）。设定硬件参数：

- 发射功率 $P_t = 30.0\text{ dBm}$（$1\text{ W}$），收发定向天线增益 $G_t = G_r = 6.0\text{ dBi}$；
- 无源标签偶极子天线增益 $G_{\text{tag}} = 2.0\text{ dBi}$，阻抗调制与整流分流反射损耗 $\eta_{\text{tag}} = -6.0\text{ dB}$；
- 标签整流器**冷启动门限 $P_{\text{th}} = -20.0\text{ dBm}$**，接收机解调频带底噪 $N_0 = -100.0\text{ dBm}$。

1. **方案 A：地面固定单基地读写器（距离 $d_1 = d_2 = 30\text{ m}$，距离项 $20\log_{10}(30) = 29.54\text{ dB}$）**：
   - 单程路径损耗：$L(30\text{ m}) = 31.67 + 29.54 = \mathbf{61.21\text{ dB}}$（若计入货架遮挡 NLoS 损耗更超 $75\text{ dB}$）；
   - 到达标签芯片的前向入射功率：

        $$P_{\text{inc}}(30\text{ m}) = P_t + G_t + G_{\text{tag}} - L(30\text{ m}) = 30.0 + 6.0 + 2.0 - 61.21 = \mathbf{-23.21\text{ dBm}}$$

        由于 **$-23.21\text{ dBm} < P_{\text{th}}\,(-20.0\text{ dBm})$**，整流倍压器无法开启，**标签死在冷启动盲区内，回波严格为 $0$**！（即便换成电池辅助半无源标签强行反射，双程回波也跌至 $-23.21 + 2.0 - 6.0 + 6.0 - 61.21 = -82.42\text{ dBm}$）。
2. **方案 B：UAV 飞抵标签斜上方（视距 $d_1 = d_2 = 5\text{ m}$，距离项 $20\log_{10}(5) = 13.98\text{ dB}$）**：
   - 单程路径损耗：$L(5\text{ m}) = 31.67 + 13.98 = \mathbf{45.65\text{ dB}}$；
   - 标签入射功率：

        $$P_{\text{inc}}(5\text{ m}) = 30.0 + 6.0 + 2.0 - 45.65 = \mathbf{-7.65\text{ dBm}} \gg -20.0\text{ dBm}$$

        **高出冷启动门限整整 $+12.35\text{ dB}$，标签瞬间可靠自举上电！**
   - 返回 UAV 接收机的反向散射回波功率：

        $$P_r(5\text{ m}) = -7.65 + G_{\text{tag}} + \eta_{\text{tag}} + G_r - L(5\text{ m}) = -7.65 + 2.0 - 6.0 + 6.0 - 45.65 = \mathbf{-51.30\text{ dBm}}$$

        距离从 $30\text{ m}$ 拉近到 $5\text{ m}$（缩短 $6$ 倍），双程回波功率暴涨 $40\log_{10}(6) = \mathbf{31.13\text{ dB}}$（增强 **$1,297$ 倍**！），接收信噪比高达 $\mathrm{SNR} = -51.30 - (-100.0) = \mathbf{48.7\text{ dB}}$，为多频相位测距提供了极高信噪比基底。

```python
import numpy as np


def backscatter_link_and_2d_crlb(
    uav_waypoints_xyz: np.ndarray,
    tag_xyz: np.ndarray,
    pt_dbm: float = 30.0,
    fc_hz: float = 915e6,
    bw_rms_hz: float = 10e6,
    p_th_dbm: float = -20.0,
    noise_dbm: float = -100.0,
) -> dict[str, float]:
    """
    核算单基地 UAV 航迹各采样点能否推开无源标签冷启动门限，并计算有效激活点的二维水平定位 CRLB (单位: 米)
    uav_waypoints_xyz: [K, 3], tag_xyz: [3]
    """
    c = 299_792_458.0
    lam = c / fc_hz
    gt_dbi, gr_dbi, gtag_dbi, eta_db = 6.0, 6.0, 2.0, -6.0

    diff = uav_waypoints_xyz - tag_xyz[None, :]            # [K, 3]
    dist = np.linalg.norm(diff, axis=1)                    # d_k: [K]
    pl_1way_db = 20.0 * np.log10(4.0 * np.pi * dist / lam)

    p_inc_dbm = pt_dbm + gt_dbi + gtag_dbi - pl_1way_db
    awake = p_inc_dbm >= p_th_dbm                          # 冷启动电压死区硬门控
    p_rx_dbm = p_inc_dbm + gtag_dbi + eta_db + gr_dbi - pl_1way_db
    snr_lin = np.where(awake, 10.0 ** ((p_rx_dbm - noise_dbm) / 10.0), 0.0)

    # 单基地双程距离 R_k = 2 * d_k, 测距信息强度 xi_k = (32 * pi^2 * bw_rms^2 / c^2) * SNR_k
    u_xy = diff[:, :2] / dist[:, None]                     # 水平投影方向梯度 [K, 2]
    xi = (32.0 * (np.pi ** 2) * (bw_rms_hz ** 2) / (c ** 2)) * snr_lin
    fim_2d = (u_xy.T * xi) @ u_xy                          # [2, 2] Fisher 信息矩阵

    if np.linalg.matrix_rank(fim_2d) < 2 or np.linalg.cond(fim_2d) > 1e12:
        crlb_rmse_m = float("inf")                         # 悬停或共线飞行导致 FIM 奇异
    else:
        crlb_rmse_m = float(np.sqrt(np.trace(np.linalg.inv(fim_2d))))

    return {
        "awake_waypoints": int(awake.sum()),
        "max_p_inc_dbm": round(float(p_inc_dbm.max()), 2),
        "max_snr_db": round(float(10.0 * np.log10(max(snr_lin.max(), 1e-12))), 2),
        "crlb_2d_rmse_cm": round(crlb_rmse_m * 100.0, 3) if np.isfinite(crlb_rmse_m) else float("inf"),
    }
```

用上方函数即可直接验证航迹几何效应：在 $H=5\text{ m}$ 高度下，若 UAV 在正上方单点悬停 10 次，`fim_2d` 奇异，水平 `crlb_2d_rmse_cm = inf`；而绕标签飞一个半径 $4\text{ m}$ 的半圆弧（10 个激活采样点，带宽 $10\text{ MHz}$），理论相位/时延下界立即收敛至亚厘米级（实际精度由下文四大物理非理想误差主导）。

---

## 4. 真实物理失效边界与工程代价

阅读该领域综述与仿真论文时，必须保持清醒的硬件工程审视——许多理论模型把标签当成理想线性点散射体、把 UAV 当成无抖动的刚体质点，在现场落地上会撞上下列四道硬边界：

1. **冷启动死区硬截断与标签芯片功率依赖型相位漂移 $\phi_{\text{tag}}(P_{\text{inc}})$**：
   - 低于冷启动门限（如 $-20\text{ dBm}$）时，标签并不是“渐进式降低信噪比”，而是整流器截止导致**硬零响应死区**；
   - 更隐蔽的是，无源标签前端肖特基二极管的结电容随入射射频功率 $P_{\text{inc}}$ 非线性剧烈变化！当 UAV 从 $8\text{ m}$ 飞近到 $3\text{ m}$ 时，$P_{\text{inc}}$ 增大 $8.5\text{ dB}$，标签芯片反射系数的附加相移 $\phi_{\text{tag}}(P_{\text{inc}})$ 会凭空漂移 **$20^\circ \sim 50^\circ$**（在 $915\text{ MHz}$ 下折算成 **$1\sim 2.3\text{ cm}$ 的虚假距离漂移**），不建芯片功率-相位查找表补偿，合成孔径相位聚焦就会散焦。
2. **单基地全双工同频直达链路自干扰（Self-Interference / DLI）**：
   回到上面的手算算例：单基地 UAV 天线一边发射 $+30\text{ dBm}$ 连续载波，一边接收 $-51.3\text{ dBm}$ 的微弱标签反射波——**自身泄漏信号比目标回波强 $81.3\text{ dB}$（一亿三千万倍）**！普通射频环行器只有 $20\sim 25\text{ dB}$ 隔离度，如果不加高复杂度模拟+数字射频自干扰抵消电路，接收机低噪放（LNA）和 ADC 会直接被自身载波顶死饱和。工程上要么让标签用内部微瓦级环形振荡器把反射副载波频移出去 $\Delta f_{\text{sub}} = 200\text{ kHz}\sim 2\text{ MHz}$ 用带通滤波器切掉载波泄漏[2]，要么改用“地面信标发射激励 + 空中 UAV 静默接收”的双基地分离架构[1]。
3. **旋翼微多普勒杂波（Rotor Micro-Doppler）与机载自身位姿误差反噬**：
   - 四旋翼高速旋转的碳纤维/塑料桨叶处于机载天线近场区，每秒数百次周期性遮挡反射电磁波，在回波频谱上激发出数十至数百 Hz 的**旋翼微多普勒调制边带**，极易污染低速调制的无源标签基带与相位测量；
   - 任何厘米级 SAR 反向散射定位都有一条铁前提：**空中锚点自身每一步的坐标误差必须远小于载波四分之一波长（$915\text{ MHz}$ 下 $< 4\text{ cm}$，$2.4\text{ GHz}$ 下 $< 1.5\text{ cm}$）**。如果无人机只挂了普通单点 GPS（自身漂移 $1.5\sim 3\text{ m}$）且迎风悬停机身晃动数厘米，却未配备双频 RTK-GNSS + 高频 IMU 紧耦合位姿解算，算出来的标签“厘米级精度”纯属仿真幻觉。
4. **百瓦级飞行推进能耗碾压毫瓦级射频收益**：
   小型旋翼无人机悬停与机动推进机械功率高达 $100\sim 300\text{ W}$，而机载射频发射与边缘 AI 芯片总功耗仅 $3\sim 8\text{ W}$。如果 AI 轨迹规划器为了让标签定位精度从 $15\text{ cm}$ 提升到 $8\text{ cm}$ 而命令无人机多盘旋一圈（多耗 $30\text{ s} \times 200\text{ W} = 6,000\text{ J}$ 能量），整机巡检覆盖面积就会缩水一大截——工程奖励函数必须把**无人机推进机械能耗模型**置于最高权重，切忌为了局部射频指标牺牲续航。

## 参考文献

[1] R. A. Khalil, "AI-Empowered UAV-Assisted Backscatter Localization and ISAC for Zero-Energy IoT: A Comprehensive Survey," *arXiv preprint arXiv:2606.23125v1*, 2026.
[2] N. Van Huynh, D. T. Hoang, X. Lu, D. Niyato, P. Wang, and D. I. Kim, "Ambient Backscatter Communications: A Contemporary Survey," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 4, pp. 2889–2922, 2018.
[3] J. Wang and D. Katabi, "Dude, Where's My Card? RFID Positioning That Works with Multipath and Non-Line of Sight (PinIt)," in *Proc. ACM SIGCOMM*, 2013, pp. 51–62.
[4] Y. Ma, N. Selby, and F. Adib, "Drone Relays for Battery-Free Networks," in *Proc. ACM SIGCOMM*, 2017, pp. 335–347.
[5] F. Liu et al., "Integrated Sensing and Communications: Toward Dual-Functional Wireless Networks for 6G and Beyond," *IEEE Journal on Selected Areas in Communications*, vol. 40, no. 6, pp. 1728–1767, 2022.
[6] 3GPP TR 38.848, "Study on Ambient IoT (Internet of Things) in RAN," *3rd Generation Partnership Project Technical Report*, Release 19, 2023.
