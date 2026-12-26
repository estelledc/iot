---
schema_version: '1.0'
id: lidar-sensor-tof-principles
title: 激光雷达ToF测距原理与点云生成
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 17
prerequisites:
  - image-sensor-cmos-iot-vision
tags:
  - LiDAR
  - ToF
  - 点云
  - SPAD
  - 激光雷达
  - 眼安全
---
# 激光雷达ToF测距原理与点云生成

在扫地机器人低矮障碍物避障、智能仓储叉车托盘插取、无人配送车三维建图及智能卫浴/门锁防照片假体接近唤醒中，单目/双目被动相机（参见 [CMOS图像传感器在IoT视觉应用中的选型](image-sensor-cmos-iot-vision.md)）在纯白无纹理墙面或全黑夜环境下彻底丢失深度几何，而超声波测距波束角高达 $30^\circ\text{–}60^\circ$ 无法分辨厘米级轮廓。飞行时间（Time-of-Flight, ToF）激光测距与激光雷达（LiDAR）主动发射近红外半导体激光，通过皮秒级光子计时或高频正弦调制解相直接输出绝对三维点云。工程设计必须在 **IEC 60825-1 Class 1 人眼安全辐射上限**的铁笼内，对抗夏日 $100\,\text{klux}$ 太阳背景光子散粒淹没、解决连续波相位测距的周期卷绕模糊，并消除运动扫描帧内畸变[1][2]。

---

## 1. 直接飞行时间（dToF）与间接相位测距（iToF）解模糊手算

光在空气中的群速度约为 $c \approx 2.9979 \times 10^8\,\text{m/s}$（折算往返时间比例尺：**每 $1\,\text{ns}$ 往返延迟对应 $15.0\,\text{cm}$ 单程距离；要实现 $1.0\,\text{cm}$ 测距分辨率，时间分辨能力必须达到 $66.7\,\text{ps}$**）。工业界演化出两条截然不同的光电硬件路径：

```text
[dToF 直接脉冲光子计数路径 (如 ST VL53L8CX / 车载 SPAD LiDAR)]
VCSEL/EEL 窄脉冲 (1~5 ns, 峰值数十瓦) ──(往返 Δt = 2d/c)──> 单光子雪崩二极管 (SPAD) + 皮秒 TDC
                                                              └──> 多脉冲飞行时间直方图 (Histogram) 寻峰抗阳光背景

[iToF 连续波正交四相解调路径 (如 Sony IMX556 / TI OPT3101)]
正弦/方波强度调制光 (f_mod = 20~120 MHz) ──(往返相移 Δφ)──> 像素内双抽头电荷调制门 (0°/90°/180°/270° 积分桶)
                                                              └──> Δφ = atan2(Q90-Q270, Q0-Q180) (存在 2π 周期模糊!)
```

### 1.1 iToF 四相正交相关解调与最大不模糊距离公式

间接飞行时间（iToF）无需昂贵的数十皮秒时间数字转换器（TDC），而是以高频 $f_{\text{mod}}$ 连续调制发射光强 $s(t) = 1 + m_0 \cos(2\pi f_{\text{mod}} t)$。经目标距离 $d$ 反射后，回波相位滞后 $\Delta\phi = 2\pi f_{\text{mod}} \cdot \frac{2 d}{c} = \frac{4\pi f_{\text{mod}} d}{c}$。像素在四个相差 $90^\circ$ 的同步解调窗口内积分累积电荷 $Q_0, Q_{90}, Q_{180}, Q_{270}$：差值 $(Q_0 - Q_{180})$ 与 $(Q_{90} - Q_{270})$ 自动将恒定的环境太阳背景直流电荷 $Q_{\text{sun}}$ 相减抵消（注：太阳背景均值虽被减掉，但其泊松光子散粒噪声 $\sqrt{Q_{\text{sun}}}$ 仍残留在差分结果中，甚至在强光下直接填满像素满阱容量饱和！），由此反解相位与距离[3]：

$$\Delta\phi = \text{atan2}\!\left(Q_{90} - Q_{270},\; Q_0 - Q_{180}\right) \in [0, 2\pi), \qquad d = \frac{c \, \Delta\phi}{4\pi f_{\text{mod}}}$$

这里潜伏着 iToF 的核心矛盾——**测距精度与最大不模糊距离（Unambiguous Range, $d_{\text{unamb}}$）的反比冲突**：
- 距离噪声标准差 $\sigma_d = \frac{c}{4\pi f_{\text{mod}}}\sigma_\phi$：调制频率 $f_{\text{mod}}$ 越高，同等相位噪声对应的毫米级测距精度越高；
- 但由于 `atan2` 输出相位以 $2\pi$ 为周期折叠（$\Phi_{\text{total}} = 2\pi k + \Delta\phi$，$k \in \mathbb{N}$），当 $\Delta\phi$ 达到 $2\pi$ 时距离读数归零重绕，单频最大不模糊距离仅为：

    $$d_{\text{unamb}} = \frac{c}{2 f_{\text{mod}}}$$

### 1.2 双频调制解相位卷绕（中国剩余定理 / 游标法）不跳步手算

设一台室内叉车避障 iToF 深度相机为了在近场获得毫米级精度，采用高频调制 $f_1 = 100\,\text{MHz}$（为书写简明取 $c = 3.00 \times 10^8\,\text{m/s}$），面对距离 $d_{\text{true}} = 5.20\,\text{m}$ 处的一面货架墙：

1. **单频 $100\,\text{MHz}$ 下的严重距离折叠事故**：

    $$d_{u1} = \frac{3.00 \times 10^8}{2 \times 100 \times 10^6} = \mathbf{1.50\,\text{m}}$$

    真实墙面跨越了 $\frac{5.20}{1.50} = 3.4667$ 个调制半波长（卷绕整数圈数 $k_1 = 3$，归一化残余相位 $u_1 = \frac{\Delta\phi_1}{2\pi} = 0.4667$）。单频传感器把 $5.20\,\text{m}$ 外的货架直接错报为 $0.4667 \times 1.50\,\text{m} = \mathbf{0.70\,\text{m}}$ 贴脸障碍物，引发叉车原地急刹死锁！

2. **引入第二调制频率 $f_2 = 80\,\text{MHz}$ 交替曝光双频解模糊**：
    - 第二频率的单频不模糊距离为 $d_{u2} = \frac{3.00 \times 10^8}{2 \times 80 \times 10^6} = \mathbf{1.875\,\text{m}}$；
    - 两频率的最大公约数为 $f_{\text{GCD}} = \gcd(100\,\text{MHz}, 80\,\text{MHz}) = 20\,\text{MHz}$（等效差拍频率），合成后的**全局最大不模糊距离**扩展 $5$ 倍至：

        $$d_{\text{unamb,syn}} = \frac{c}{2 f_{\text{GCD}}} = \frac{3.00 \times 10^8}{2 \times 20 \times 10^6} = \mathbf{7.50\,\text{m}}$$

    - 在 $f_2 = 80\,\text{MHz}$ 帧上，同一面 $5.20\,\text{m}$ 货架产生的归一化残余相位为 $u_2 = \text{frac}\!\left(\frac{5.20}{1.875}\right) = \text{frac}(2.7733) = 0.7733$；
    - **差拍游标粗测锁定整数圈数 $k_1$**：计算两帧归一化相位差（取正模 $1$）$\Delta u = \text{mod}(u_1 - u_2, 1.0) = \text{mod}(0.4667 - 0.7733, 1.0) = \mathbf{0.6933}$，直接乘以合成周期得无模糊粗测距离：

        $$d_{\text{coarse}} = \Delta u \cdot d_{\text{unamb,syn}} = 0.6933 \times 7.50\,\text{m} = \mathbf{5.20\,\text{m}}$$

    - **回代高频通道保留毫米级精测低噪声**：由粗测距离唯一锁定 $100\,\text{MHz}$ 的卷绕整数 $k_1 = \text{round}\!\left(\frac{d_{\text{coarse}} - u_1 d_{u1}}{d_{u1}}\right) = \text{round}\!\left(\frac{5.20 - 0.70}{1.50}\right) = \mathbf{3}$（容许差拍粗测存在最高 $\pm 0.75\,\text{m}$ 相位噪声仍能 $100\%$ 准确锁对整数 $k_1$！），最终输出精测距离：

        $$d_{\text{final}} = (k_1 + u_1) \cdot d_{u1} = (3 + 0.4667) \times 1.50\,\text{m} = \mathbf{5.200\,\text{m}}$$

        一举兼得 $7.50\,\text{m}$ 宽不模糊量程与 $100\,\text{MHz}$ 高频毫米级测距精度[3]。

---

## 2. 激光雷达链路功率方程、眼安全波长与扫描架构

### 2.1 扩展朗伯目标 $1/R^2$ 衰减律与 $10\%$ 黑车反射率缩水手算

当激光束发散光斑完全落在车身或墙壁表面上（扩展漫反射朗伯目标，半球均匀散射立体角投影积分因子为 $\pi$）时，接收物镜孔径面积 $A_r$ 在距离 $R$ 处截获的回波峰值光功率 $P_r$ 服从**扩展目标 LiDAR 方程**（注意是按 **$1/R^2$ 衰减**，而非微波雷达远场点目标的 $1/R^4$ 衰减！）[4]：

$$P_r(R) = \frac{P_t \, \eta_{\text{tx}} \, \eta_{\text{rx}} \, A_r \, \rho \cos\theta_i}{\pi R^2} e^{-2 \alpha_{\text{atm}} R}$$

式中 $P_t$ 为发射激光峰值功率，$\eta_{\text{tx}}, \eta_{\text{rx}}$ 为收发光学透过率，$\rho \in (0, 1]$ 为目标漫反射率，$\theta_i$ 为表面入射角，$\alpha_{\text{atm}}$ 为大气雾雨消光系数。
**关键工程推论**：忽略晴天短距指数消光项（$e^{-2\alpha R} \approx 1$），当探测器最小可检测阈值功率 $P_{r,\min}$ 固定时，**最大探测距离正比于反射率的平方根（$R_{\max} \propto \sqrt{\rho}$）**！若数据手册显眼处标称“对高反白墙（$\rho = 90\%$）最大测距 $150\,\text{m}$”，那么遇到深黑车漆或黑色橡胶轮胎（$\rho \approx 10\%$）时，其物理最大测距必然硬缩水至 $150\,\text{m} \times \sqrt{10\% / 90\%} = \mathbf{50.0\,\text{m}}$（直接砍掉三分之二）！选型验收必须以 **“$@\;10\%$ 朗伯反射率 + $100\,\text{klux}$ 阳光背景”** 指标为准。

### 2.2 IEC 60825-1 人眼安全与 IoT / 机器人主流 ToF 传感器谱系

消费与工业无防护现场的所有激光雷达必须严守 **IEC 60825-1 Class 1** 级人眼绝对安全限值[1]：
- **$850 / 905 / 940\,\text{nm}$ 波段（硅基 SPAD/APD + GaAs VCSEL/EEL）**：该近红外光可穿透角膜并被晶状体聚焦在视网膜黄斑上（光强增益达 $10^5$ 倍），因此 Class 1 单脉冲最大允许辐射能量被严酷限制在纳焦耳（$\text{nJ}$）级。其中 **$940\,\text{nm}$** 恰好落在地球大气水汽对太阳光谱的强吸收谷底，室外阳光背景辐照度比 $850/905\,\text{nm}$ 低约 $3\text{–}4$ 倍，成为消费级多区 dToF 芯片（如 ST VL53L5CX/VL53L8CX）的首选波长[2]。
- **$1550\,\text{nm}$ 波段（InGaAs 探测器 + 光纤/半导体激光器）**：波长 $>1400\,\text{nm}$ 的红外光在进入眼球表层时即被角膜与房水中的水分子吸收，不会聚焦灼伤视网膜，Class 1 允许峰值功率比 $905\,\text{nm}$ 高出 $40\text{–}100$ 倍，可轻松打穿 $250\,\text{m}@10\%$ 远距，但昂贵的砷化镓铟（$\text{InGaAs}$）探测器与高功耗（$>12\,\text{W}$）限制其仅用于高阶自动驾驶主雷达。

| 器件类型与代表型号 | 测距与扫描体制 | 波长 | 有效测距 (@ $10\%\text{–}88\%$) | 空间分辨率 / 点率 | 典型功耗 | 参考成本与典型 IoT 定位 |
|--------------------|----------------|------|---------------------------------|-------------------|----------|-------------------------|
| ST VL53L8CX | 无扫描 Flash 阵列 dToF (SPAD) | $940\,\text{nm}$ | $0.02\text{–}4.0\,\text{m}$ | $8 \times 8 = 64$ 独立测距区 @ $15\text{–}60\,\text{Hz}$ | $\sim 200\,\text{mW}$ (支持低功自主唤醒) | $3\text{–}5$ 美元；扫地机沿墙、智能马桶/笔记本手势唤醒 |
| Sony IMX556 / ADI ToF | 双频连续波面阵 iToF | $850/940\,\text{nm}$ | $0.15\text{–}6.0\,\text{m}$ | $640 \times 480$ (VGA 稠密深度图) | $1.5\text{–}3.5\,\text{W}$ | $35\text{–}80$ 美元；室内 AGV 托盘对接、门禁 3D 活体人脸 |
| Livox Mid-360 | 棱镜/混固态非重复扫描 dToF | $905\,\text{nm}$ | $40\,\text{m}$ (@ $10\%$) / $70\,\text{m}$ | $360^\circ \times 59^\circ$, $200\text{k pts/s}$ | $6.5\,\text{W}$ | $500\text{–}750$ 美元；四足机器狗、园区无人配送车 SLAM |
| Hesai XT32 / Ouster OS1 | 多线束 $360^\circ$ 旋转 dToF | $865/905\,\text{nm}$ | $80\text{–}120\,\text{m}$ (@ $10\%$) | $32\text{–}128$ 线, $640\text{k–}2.6\text{M pts/s}$ | $10\text{–}18\,\text{W}$ | $1500\text{–}4500$ 美元；高速无人车、露天矿卡与高精测绘 |

---

## 3. 双频 iToF 解卷绕与点云球坐标转换 + 运动去畸变 C 实现

机械旋转或棱镜扫描激光雷达采集一圈 $360^\circ$ 点云耗时 $\Delta T_{\text{frame}} = 100\,\text{ms}$（$10\,\text{Hz}$）。若机器人在这 $100\,\text{ms}$ 内以角速度 $\omega_z = 90^\circ/\text{s}$ 原地转向，帧末采集到的激光点相对于帧首坐标系已经偏转了 **$9.0^\circ$**（走廊直墙在未补偿点云里会弯折裂开）！因此在将每个测量点 $(r_i, \alpha_i, \epsilon_i, t_i)$（斜距、水平方位角、俯仰角、微秒级硬件时间戳）转为三维笛卡尔点 $(x_i, y_i, z_i)$ 后，必须利用时间同步的 IMU 位姿做逐点刚体反向投影（Motion Deskewing）[5]：

```c
/**
 * 模块 1: 双频 iToF 连续波相位解卷绕算法 (対応第 1.2 节游标差拍解模糊)
 * 模块 2: 球坐标转三维点云 + 基于帧内 IMU 角速度/线速度线性插值的扫描运动去畸变 (Deskewing)
 */
#include <math.h>
#include <stdint.h>

#define C_LIGHT_MPS  299792458.0f
#define TWO_PI_F     6.28318530718f

/* 双频四桶正交积分值解算无模糊精测距离 (单位: m) */
float itof_dual_freq_unwrapped_range_m(const float q_f1[4], float f1_hz,
                                       const float q_f2[4], float f2_hz,
                                       float f_gcd_hz) {
    /* 1. 提取两个调制频率下的归一化包裹相位 u1, u2 ∈ [0.0, 1.0) */
    float phi1 = atan2f(q_f1[1] - q_f1[3], q_f1[0] - q_f1[2]);
    if (phi1 < 0.0f) phi1 += TWO_PI_F;
    float phi2 = atan2f(q_f2[1] - q_f2[3], q_f2[0] - q_f2[2]);
    if (phi2 < 0.0f) phi2 += TWO_PI_F;

    float u1 = phi1 / TWO_PI_F;
    float u2 = phi2 / TWO_PI_F;

    float du1   = C_LIGHT_MPS / (2.0f * f1_hz);
    float d_syn = C_LIGHT_MPS / (2.0f * f_gcd_hz);

    /* 2. 假定 f1 > f2: 差拍归一化相位 Δu = mod(u1*(f_gcd/...) ) -> 当 (f1-f2) == f_gcd 时直接取 mod(u1 - u2, 1) */
    float beat_ratio = f_gcd_hz / (f1_hz - f2_hz);
    float du_beat = fmodf((u1 - u2) * beat_ratio, 1.0f);
    if (du_beat < 0.0f) du_beat += 1.0f;

    float d_coarse = du_beat * d_syn;

    /* 3. 四舍五入锁定高频通道整数周期数 k1，回代低噪高频相位 */
    int32_t k1 = (int32_t)roundf((d_coarse - u1 * du1) / du1);
    if (k1 < 0) k1 = 0;
    return ((float)k1 + u1) * du1;
}

typedef struct {
    float x, y, z;
    float intensity;
} lidar_pt3d_t;

/**
 * 将单点激光极坐标 (range_m, azim_rad, elev_rad, dt_from_end_s <= 0) 转换为对齐到帧末时刻 t_end 的三维点
 * vel_body[3]: 帧内机器人本体线速度 [vx, vy, vz] (m/s); omega_body[3]: 本体角速度 [wx, wy, wz] (rad/s)
 */
lidar_pt3d_t lidar_polar_to_deskewed_xyz(float range_m,
                                         float azim_rad,
                                         float elev_rad,
                                         float intensity,
                                         float dt_to_frame_end_s, /* t_end - t_pt >= 0 */
                                         const float vel_body[3],
                                         const float omega_body[3]) {
    /* 1. 发射瞬间的本体局部球坐标 -> 笛卡尔坐标 p_raw */
    float r_xy = range_m * cosf(elev_rad);
    float px = r_xy * cosf(azim_rad);
    float py = r_xy * sinf(azim_rad);
    float pz = range_m * sinf(elev_rad);

    /* 2. 小角度刚体运动反向补偿: p_end ≈ R(-ω·Δt) * p_raw - v·Δt  (将旧时刻采到的点变换到帧末车体坐标系) */
    float rx = -omega_body[0] * dt_to_frame_end_s;
    float ry = -omega_body[1] * dt_to_frame_end_s;
    float rz = -omega_body[2] * dt_to_frame_end_s;

    lidar_pt3d_t out;
    /* 一阶反对称叉积近似旋转 (I + [r]_x) * p - v*dt */
    out.x = px + (ry * pz - rz * py) - vel_body[0] * dt_to_frame_end_s;
    out.y = py + (rz * px - rx * pz) - vel_body[1] * dt_to_frame_end_s;
    out.z = pz + (rx * py - ry * px) - vel_body[2] * dt_to_frame_end_s;
    out.intensity = intensity;
    return out;
}
```

---

## 4. 真实失效边界与工程避坑

1. **盖板玻璃串扰（Cover-Glass Crosstalk）盲死近场 dToF**：在扫地机保险杠或手机面板内部集成微型 dToF（如 VL53L8CX）时，器件上方通常盖有一层深色有机玻璃外罩。若外罩距离芯片超过 $0.5\,\text{mm}$ 且中间未塞入双孔物理隔光海绵垫（แยก隔离 VCSEL 发射孔与 SPAD 接收孔），约 $4\%\text{–}8\%$ 的发射激光会在盖板内壁发生菲涅尔反射直接灌进隔壁 SPAD 阵列——在时间直方图 $t \approx 0\,\text{ns}$ 处形成一个比远处真实低反障碍物回波强几十倍的寄生强峰，不仅吃光 SPAD 死区恢复时间（Photon Pile-up），还会把 $20\,\text{cm}$ 外的地毯暗色电线拉偏成贴脸误碰撞！集成微型 ToF 必须严格执行产线**偏移标定（Offset）与盖板串扰标定（Xtalk Calibration）**，且盖板气隙必须用不透红外的黑色双孔泡棉彻底物理隔断[2]！
2. **高反光交通标志牌膨胀（Blooming）与飞点（Flying Pixels）伪影**：公路逆反射交通路牌或工人反光背心的回波强度比普通柏油路面高出 **$10^4\text{–}10^5$ 倍**！过强的回波光子流一方面使 TDC 触发前沿急剧前移产生距离走离误差（Walk Error），另一方面光学镜头内散射光晕会同时点亮邻近数十个角度通道，在点云里把一块扁平路牌膨胀成一团直径 $1\text{–}2\,\text{m}$ 的刺猬状虚假障碍云；而在物体边缘（光斑一半打在 $1\,\text{m}$ 桌角、一半打在 $4\,\text{m}$ 后墙），iToF 与单回波 dToF 会把两束回波平均合成在半空中根本不存在的 **$2.2\,\text{m}$ 悬空“飞点”**，下游占用栅格算法必须配置多回波分离或深度梯度边缘飞点剔除算子[4]。
3. **玻璃幕墙、积水镜面与蒸汽浓雾致命漏检/误检**：干净落地玻璃门在斜入射下发生镜面反射，既可能令激光穿透击中玻璃后的走廊（导致机器人全速撞碎玻璃门），又可能把天花板灯光倒影反射成地下深坑；而冬季汽车尾气白雾、浴室水蒸气团的微米液滴具有极强的米氏（Mie）后向散射截面，会在点云前方 $0.5\,\text{m}$ 处生成一堵密不透风的假墙。因此商用服务机器人与无人车必须将 ToF/LiDAR 与不受水汽和玻璃透射欺骗的超声波或 $60/77\,\text{GHz}$ 毫米波雷达做异构代价地图融合。

---

## 参考文献

[1] IEC 60825-1:2014, *Safety of Laser Products — Part 1: Equipment Classification and Requirements*, 3rd ed., International Electrotechnical Commission, 2014.
[2] STMicroelectronics, "VL53L8CX: Low-Power High-Performance Time-of-Flight 8x8 Multizone Ranging Sensor," Datasheet DS14113, Rev. 3, 2023.
[3] Texas Instruments, "SBAA296: Introduction to Time-of-Flight Long Range Proximity and Distance Sensor System Design (De-aliasing & Quadrature Demodulation)," Application Report, 2018.
[4] P. F. McManamon, *LiDAR Technologies and Systems*, Bellingham, WA: SPIE Press, 2019.
[5] W. Xu, Y. Cai, D. He, J. Lin, and F. Zhang, "FAST-LIO2: Fast Direct LiDAR-Inertial Odometry," *IEEE Transactions on Robotics*, vol. 38, no. 4, pp. 2053–2073, Aug. 2022.
[6] Livox Technology, "Livox Mid-360 User Manual & Datasheet," Rev. 1.2, 2023.
