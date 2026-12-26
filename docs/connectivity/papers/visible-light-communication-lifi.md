---
schema_version: '1.0'
id: visible-light-communication-lifi
title: 可见光通信LiFi在IoT室内定位中的应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - lifi-visible-light-communication
tags:
  - LiFi
  - VLC
  - 可见光通信
  - 室内定位
  - LED
  - IEEE-802.15.7
  - OWC
---
# 可见光通信LiFi在IoT室内定位中的应用

在商超地下空间、自动化立体仓库与精密电子车间中，卫星导航（GNSS）信号被混凝土屋顶彻底屏蔽；传统蓝牙（BLE）RSSI 指纹定位受 $2.4\text{ GHz}$ 多径驻波与货架反射干扰，中位误差通常停留在 $1.5\sim 3\text{ m}$；超宽带（UWB）虽能把测距精度推进到 $10\sim 20\text{ cm}$，却要求在现场额外拉电施工部署高密度专用射频基站。

基于可见光通信的室内定位（Visible Light Positioning, VLP，组网接入层机制参见 [LiFi 可见光通信](lifi-visible-light-communication.md)）直接把天花板上早已按 $2\sim 4\text{ m}$ 网格铺设好的既有 LED 照明灯具改造为已知三维世界坐标 $(X_i, Y_i, Z_i)$ 的光学锚点 [1, 2]。由于可见光波长（$380\sim 780\text{ nm}$）远小于环境物体尺寸，直达视距径（LOS）的光功率比墙壁二次漫反射高出 $15\sim 25\text{ dB}$ 以上，彻底消除了射频多径相消伪影，使终端仅凭单颗光电二极管（PD）或普通工业/手机 CMOS 摄像头即可解算出分米至厘米级的三维位置 [3, 4]。

---

## 1. 多灯正交寻址与双路线 VLP 解算架构

要实现连续定位，视野内的多盏天花板 LED 必须在不引起人眼可察觉闪烁（调制基频高于临界闪烁融合频率 $> 200\text{ Hz}$，工程上均工作在 $2\sim 100\text{ kHz}$）且互不串扰的前提下同时广播各自唯一身份标识 `Lamp_ID`。灯具间常用**频分多址（FDMA，每盏灯分配互不谐波重叠的特征频率 $f_i$）** 或**同步时分/码分多址（TDMA/CDMA）** 隔离，终端侧演化出两条硬件成本与误差特性截然不同的解算路线：

```text
  天花板 LED 锚点阵列: 灯 L1(X1,Y1,Z1) @ f1 | 灯 L2(X2,Y2,Z2) @ f2 | 灯 L3(X3,Y3,Z3) @ f3
                               │                       │                       │
             ┌─────────────────┴───────────────────────┼───────────────────────┴─────────────────┐
             ▼                                                                                   ▼
【路线 A：光电二极管接收光强三边测量 (PD-RSS)】                     【路线 B：光学相机卷帘快门测角定位 (OCC-AoA)】
 微型标签 PIN 光电二极管 + 跨阻放大器 TIA                            AGV/手机 CMOS 图像传感器 (短曝光 ≤ 1/4000 s)
             │                                                                                   │
             ▼                                                                                   ▼
 离散傅里叶变换 (FFT) 分离各灯频点幅值 P_RX,i                       卷帘快门逐行读出 ──► 灯斑表面呈现特征宽度明暗条纹
             │                                                                                   │
             ▼                                                                                   ▼
 朗伯辐射衰减模型反演斜距 d_i (极度依赖终端倾角余弦!)                条纹像素宽度解码 f_i (Lamp_ID) + 提取光斑质心 (u_i, v_i)
             │                                                                                   │
             ▼                                                                                   ▼
 三圆交汇最小二乘解算 (x, y) [微型微瓦标签，精度 10~30 cm]          针孔相机共线方程 PnP 解算 (x, y, z, yaw) [免疫光衰，精度 3~8 cm]
```

---

## 2. 物理定位数学模型推导

### 2.1 路线 A：PD-RSS 朗伯余弦斜距反演与倾角耦合误差

设第 $i$ 盏天花板 LED 坐标为 $(X_i, Y_i, Z_{\text{LED}})$，光轴垂直向下（单位法向量 $\mathbf{n}_T = [0, 0, -1]^T$），朗伯辐射阶数为 $m = -\frac{\ln 2}{\ln(\cos\Phi_{1/2})}$，有效调制光功率为 $P_{\text{TX},i}$。地面资产标签高度固定为 $Z_{\text{RX}}$（垂直高度差 $h = Z_{\text{LED}} - Z_{\text{RX}}$），斜距 $d_i = \sqrt{(x - X_i)^2 + (y - Y_i)^2 + h^2}$。

当接收器表面**严格水平朝上**（法向量 $\mathbf{n}_R = [0, 0, 1]^T$）时，出射角 $\phi_i$ 与入射角 $\psi_i$ 严格相等，且 $\cos\phi_i = \cos\psi_i = \frac{h}{d_i}$。代入朗伯直流信道方程 [2]：

$$P_{\text{RX},i} = P_{\text{TX},i} \cdot \frac{(m + 1) A_{\text{PD}} T_s g}{2\pi d_i^2} \cos^m(\phi_i) \cos(\psi_i) = \frac{K_i \cdot h^{m+1}}{d_i^{m+3}}$$

其中设备标定常数 $K_i = \frac{(m+1) A_{\text{PD}} T_s g \, P_{\text{TX},i}}{2\pi}$。从实测频点幅值 $P_{\text{RX},i}$ 可直接闭式反演出斜距 $d_i$ 与水平圆半径 $r_i$：

$$d_i = \left( \frac{K_i \cdot h^{m+1}}{P_{\text{RX},i}} \right)^{\frac{1}{m+3}}, \qquad r_i = \sqrt{d_i^2 - h^2} = \sqrt{(x - X_i)^2 + (y - Y_i)^2}$$

集齐至少 3 盏非共线顶灯的水平半径 $\{r_1, r_2, r_3\}$，消去二次项即可通过线性最小二乘求得平面坐标 $(x, y)$。

**倾角耦合误差机理**：若移动标签并未水平放置，而是发生了未知的俯仰/横滚倾角 $\alpha$，使实际入射角由 $\psi_i$ 变为 $\psi_i'$（例如背向灯具倾斜使 $\psi_i' = \psi_i + \alpha$），接收光功率会额外乘以因子 $\frac{\cos(\psi_i + \alpha)}{\cos\psi_i}$。若算法仍按水平假设套用上式，表观斜距 $\hat{d}_i$ 将被系统性扭曲为：

$$\hat{d}_i = d_i \cdot \left( \frac{\cos\psi_i}{\cos(\psi_i + \alpha)} \right)^{\frac{1}{m+3}}$$

### 2.2 路线 B：CMOS 卷帘快门（Rolling Shutter）条纹解码与针孔几何定位

普通工业或智能手机相机帧率仅 $30\sim 60\text{ fps}$，看似不可能采样千赫兹级光信号；但绝大多数 CMOS 图像传感器采用**卷帘快门（Rolling Shutter）逐行顺序曝光读出**机制 [3]：第 $k$ 行像素与第 $k+1$ 行像素的采样时刻固定相差一个行读出周期 $T_{\text{row}}$（典型 1080p/4K 传感器 $T_{\text{row}} \approx 10\sim 25\,\mu\text{s}$）。

只要将曝光时间压短至远小于闪烁周期（如 $\le 200\,\mu\text{s}$），将时间轴上的高频亮灭开关键控（OOK，方波频率 $f_i$）直接映射为**灯具成像光斑内部沿行扫描方向交替排列的明暗像素条纹** [3]。单个亮条纹（或单个暗条纹）跨越的像素行数 $W_{\text{stripe},i}$ 为：

$$W_{\text{stripe},i} = \frac{1}{2 f_i \cdot T_{\text{row}}} \quad (\text{pixels})$$

解出视野内至少两盏灯的条纹频率获得其世界坐标 $(X_1, Y_1, Z_{\text{LED}})$ 与 $(X_2, Y_2, Z_{\text{LED}})$（空间基线间距 $B_{\text{LED}} = \sqrt{(X_2 - X_1)^2 + (Y_2 - Y_1)^2}$），并提取两个光斑在像平面上的质心像素坐标 $(u_1, v_1)$、$(u_2, v_2)$。对光轴垂直向上的针孔相机（焦距 $f_{\text{cam}}$，单像素物理尺寸 $p_{\text{px}}$，主点像素 $(u_0, v_0)$），两光斑在传感器芯片上的物理像距为 $\Delta x_{\text{img}} = p_{\text{px}} \sqrt{(u_2 - u_1)^2 + (v_2 - v_1)^2}$。根据相似三角形投影几何（完全不依赖灯具发光瓦数或老化程度！）可直接解出垂直高度差 $h$ 与终端平面位置 [3]：

$$h = B_{\text{LED}} \cdot \frac{f_{\text{cam}}}{\Delta x_{\text{img}}}, \qquad x = X_1 + \frac{h}{f_{\text{cam}}} (u_0 - u_1) p_{\text{px}}$$

（当相机存在任意三维旋转姿态时，捕获 $\ge 3$ 盏灯质心即可用标准 Perspective-n-Point, PnP 算法同步解出 6-DoF 位置与姿态角）。

---

## 3. 手算算例：厘米级卷帘快门定位 vs $10^\circ$ 倾角 RSS 漂移对决

在同一座层高 $Z_{\text{LED}} = 3.00\text{ m}$ 的智能立库巷道内，定量核算两条定位路线的数值精度与误差敏感度：

### 3.1 算例 1：CMOS 卷帘快门条纹分辨与几何误差传递

- **场景与硬件参数**：天花板相邻两盏灯位于 $L_1(0, 0, 3.00\text{ m})$ 与 $L_2(2.00\text{ m}, 0, 3.00\text{ m})$（基线 $B_{\text{LED}} = 2.000\text{ m}$），分别以 $f_1 = 2.0\text{ kHz}$ 与 $f_2 = 3.0\text{ kHz}$ 发送 50% 占空比方波；AGV 顶置朝上广角 CMOS 相机高 $Z_{\text{RX}} = 0.500\text{ m}$（真实高度差 $h = 2.500\text{ m}$），真实位置位于 $(x = 0.400\text{ m}, y = 0)$；相机焦距 $f_{\text{cam}} = 3.60\text{ mm}$，像素尺寸 $p_{\text{px}} = 1.4\,\mu\text{m}$，主点 $u_0 = 2000\text{ px}$，行读出周期 $T_{\text{row}} = 20\,\mu\text{s}$。
1. **条纹像素宽度验算**：

    $$W_{\text{stripe},1} = \frac{1}{2 \times 2000\text{ Hz} \times 20 \times 10^{-6}\text{ s}} = \mathbf{12.50\text{ px}}, \qquad W_{\text{stripe},2} = \frac{1}{2 \times 3000\text{ Hz} \times 20 \times 10^{-6}\text{ s}} = \mathbf{8.33\text{ px}}$$

    两灯条纹周期相差 $4.17\text{ px}$；只要天花板条形灯罩在画面上的投影长度 $\ge 50\text{ px}$（对应真实灯长 $\ge \frac{2.50\text{ m}}{3.60\text{ mm}} \times 50 \times 1.4\,\mu\text{m} = 4.86\text{ cm}$，所有商用 LED 面板灯 $30\sim 60\text{ cm}$ 均远超此阈值），光斑内即可完整容纳 $4\sim 6$ 根条纹，$100\%$ 无歧义识别灯 ID。
2. **像面坐标与定位误差灵敏度**：
    - $L_1$ 相对相机水平偏移 $\Delta X_1 = -0.400\text{ m}$，成像位置 $u_1 = 2000 - \frac{3.60\text{ mm} \times 0.400\text{ m}}{2.500\text{ m} \times 1.4\,\mu\text{m}} = 2000 - 411.4 = 1588.6\text{ px}$；
    - $L_2$ 相对相机偏移 $\Delta X_2 = +1.600\text{ m}$，成像位置 $u_2 = 2000 + \frac{3.60 \times 1.600}{2.500 \times 0.0014} = 2000 + 1645.7 = 3645.7\text{ px}$；
    - 两灯像素间距 $\Delta u = 2057.1\text{ px}$，物理像距 $\Delta x_{\text{img}} = 2057.1 \times 1.4\,\mu\text{m} = \mathbf{2.880\text{ mm}}$，反演高度 $\hat{h} = 2.000 \times \frac{3.60}{2.880} = \mathbf{2.500\text{ m}}$。
    - **像素质心噪声传递**：单像素对应地面空间分辨率为 $\frac{h \cdot p_{\text{px}}}{f_{\text{cam}}} = \frac{2.500\text{ m} \times 1.4\,\mu\text{m}}{3.60\text{ mm}} = \mathbf{0.97\text{ mm/px}}$。即便光斑边缘模糊导致质心提取存在 $2\text{ px}$ 偏差，几何测量误差仅约 **$1.9\text{ mm}$**；计入广角镜头径向畸变标定残差与灯具安装施工偏差后，实测三维定位中位误差稳定在 **$3\sim 7\text{ cm}$** [3]。

### 3.2 算例 2：单 PD-RSS 定位遭遇 $10^\circ$ 意外倾角的误差放大

现在将相机换为贴在周转箱上的超低功耗单光电二极管标签（路线 A），同样位于 $h = 2.50\text{ m}$、距灯 $L_1$ 水平真值半径 $r = 1.500\text{ m}$ 处（真实斜距 $d = \sqrt{2.50^2 + 1.50^2} = \mathbf{2.9155\text{ m}}$，真实入射角 $\psi = \arctan(1.50 / 2.50) = \mathbf{30.96^\circ}$，取标准朗伯光源 $m = 1$）：
- 由于叉车货叉微倾或箱体堆叠不平，标签表面背向灯 $L_1$ 倾斜了 **$\alpha = 10^\circ$**（未配陀螺仪/加速度计补偿），实际入射角增大为 $\psi' = 30.96^\circ + 10^\circ = \mathbf{40.96^\circ}$；
- 接收光功率相对水平态缩水比例为：

    $$\frac{P_{\text{RX}}'}{P_{\text{RX}}} = \frac{\cos(40.96^\circ)}{\cos(30.96^\circ)} = \frac{0.7552}{0.8575} = \mathbf{0.8807} \quad (\text{下降 } 11.9\%)$$

- 水平三边测量公式按 $d \propto P_{\text{RX}}^{-1/(m+3)} = P_{\text{RX}}^{-1/4}$ 将功率下降全部归咎于“距离变远”，反演出虚高斜距：

    $$\hat{d} = 2.9155 \times (0.8807)^{-1/4} = 2.9155 \times 1.0323 = \mathbf{3.0097\text{ m}}$$

- 折算回水平投影圆半径：

    $$\hat{r} = \sqrt{3.0097^2 - 2.500^2} = \mathbf{1.6758\text{ m}}$$

- **误差结论**：仅仅 **$10^\circ$ 的微小倾角**就使单灯水平测距凭空产生 $1.6758 - 1.5000 = \mathbf{+17.6\text{ cm}}$ 的系统性偏差（若手持终端倾角达 $20^\circ$，$\cos(50.96^\circ)/\cos(30.96^\circ) = 0.7346$，$\hat{r}$ 飙升至 $1.884\text{ m}$，单径偏差高达 **$38.4\text{ cm}$**）！因此所有实用 PD-RSS 标签必须共板焊接毫瓦级三轴 MEMS 加速度计测量重力倾角做实时余弦校正，或采用四面倾角光电二极管阵列联合比幅解耦姿态 [4]。

---

## 4. 失效边界与工程落地代价

1. **LED 光衰与结温漂移毁掉 RSS 标定常数 $K_i$**：商用白光 LED 运行 20,000 小时后光通量自然衰减 $15\%\sim 30\%$，且灯具点亮半小时后芯片结温从 $25^\circ\text{C}$ 升至 $85^\circ\text{C}$ 会使发光效率即时下跌 $8\%\sim 12\%$。这对依赖绝对功率标定常数 $K_i$ 的 PD-RSS 路线是慢性毒药（$12\%$ 发光功率下跌等价于前例 $17.6\text{ cm}$ 测距漂移），而只提取几何质心与条纹频率的 **OCC 相机测角路线对此完全免疫**。
2. **远距小光斑下的条纹欠采样上限**：OCC 卷帘快门法要求灯具成像跨度至少覆盖 $3\sim 4$ 个明暗周期。若顶棚高达 $12\text{ m}$（重型机加工厂房）且使用点状小射灯，光斑在像面上缩成直径仅 $6\text{ px}$ 的圆点，装不下一条 $8.3\text{ px}$ 的条纹，卷帘快门解码立刻失效；高顶厂房必须选用长条形线性灯带做发光锚点。
3. **调光驱动改造与 BIM 坐标测绘成本**：既有普通照明开关电源内部含有大容量电解滤波电容，会把数千赫兹调制电流全部旁路滤平，上马 VLP 必须将灯具恒流驱动器更换为高频调制驱动模块；同时数百盏顶灯的 `(Lamp_ID, X, Y, Z)` 映射表一旦在维修换灯时登记错位，直接导致该区域导航指鹿为马，必须配套手持扫码自动标定运维流程。
4. **局部遮挡失锁与异构融合**：货架底层阴影或工人身体俯身遮挡会瞬间切断视野内不足 3 盏灯的几何约束。工业 AGV 严禁单靠 VLP 裸跑，标准做法是以轮式编码器 + IMU 扩展卡尔曼滤波（EKF）做 $100\text{ Hz}$ 高频航位推算，每当顶部相机扫过一盏已知坐标 LED 灯（哪怕单盏灯！）即做一次紧耦合观测更新清零累计漂移。

---

## 参考文献

1. J. Armstrong, Y. A. Sekercioglu, and A. Neild, "Visible Light Positioning: A Roadmap for International Standardization," *IEEE Communications Magazine*, vol. 51, no. 12, pp. 68–73, Dec. 2013.
2. T. Komine and M. Nakagawa, "Fundamental Analysis for Visible-Light Communication System Using LED Lights," *IEEE Transactions on Consumer Electronics*, vol. 50, no. 1, pp. 100–107, Feb. 2004.
3. Y.-S. Kuo, P. Pannuto, K.-J. Hsiao, and P. Dutta, "Luxapose: Indoor Positioning with Mobile Phones and Visible Light," in *Proc. ACM MobiCom*, Maui, HI, USA, Sept. 2014, pp. 447–458.
4. Y. Zhuang, L. Hua, L. Qi, J. Yang, P. Cao, Y. Cao, Y. Wu, J. Thompson, and H. Haas, "A Survey of Positioning Systems Using Visible LED Lights," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 3, pp. 1963–1988, 3rd Quart. 2018.
5. IEEE Std 802.15.7-2018, *IEEE Standard for Local and Metropolitan Area Networks — Part 15.7: Short-Range Optical Wireless Communications*, Apr. 2019 (Optical Camera Communications PHY IV–VI).
