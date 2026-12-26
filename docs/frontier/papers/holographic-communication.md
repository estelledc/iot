---
schema_version: '1.0'
id: holographic-communication
title: 全息通信：从平面视频到三维临场
layer: 8
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites: UNKNOWN
tags:
- 全息通信
- 6G
- 点云
- CGH
- 体积视频
- NeRF
- 光场显示
- 边缘渲染
---
# 全息通信：从平面视频到三维临场

在远程精密设备拆装排障、远程外科手术会诊以及复杂工业管线三维协同巡检中，传统二维平面视频丢失了深度视差与遮挡绕视关系；而佩戴式 VR/MR 头显虽然依靠双目视差伪造了立体感，但由于**人眼双目辐辏焦点（随虚拟物体远近变化）与晶状体物理调焦平面（死死锁在眼前几厘米固定光学屏上）长期冲突（Vergence-Accommodation Conflict, VAC）**，连续作业半小时就会引发明显的视觉疲劳与眩晕。

真正的**光学全息通信（Holographic-Type Communication, HTC）** 与**自由视角体积视频（Volumetric Video）** 试图在远端直接重建三维物体的真实光场或电磁复振幅波前——裸眼即可在空间中自然变焦并对焦到不同深度的零部件上，移动头部即可绕过前排管线看到后方遮挡细节。这项技术之所以常被 ITU-T Network 2030 与 6G 白皮书列为终极旗舰负载，是因为它在光学物理定律的约束下同时撞上了**“亚微米像素间距衍射极限”、“每秒万亿比特（Tbps）原始波前码率”与“每秒数百 TFLOPS 计算全息实时算力墙”**三座大山。

---

## 1. 三条三维视觉技术路线的物理本质区分

工程讨论中常把“点云/3DGS 体积视频”、“多视点光场显示”和“真计算全息（CGH）”混为一谈，其实三者传输的数学对象与带宽量级差了整整两到三个数量级：

| 技术范式 | 传输与存储的数学对象 | 是否解决人眼调焦冲突 (VAC) | 60 fps 典型未压缩/压缩码率区间 | 终端显示硬件成熟度 |
|---|---|---|---|---|
| **1. 体积视频（Volumetric Video）** | 三维显式几何点云 $(x,y,z,r,g,b)$、网格 Mesh 或 **3D 高斯椭球（3DGS）** | 戴普通头显仍存在 VAC；配光场屏可缓解 | 原始 $1 \sim 10\text{ Gbps}$；经 MPEG V-PCC/G-PCC 压缩后 **$30 \sim 300\text{ Mbps}$** | **近期可商用**（手机/头显/工控屏实时渲染） |
| **2. 光场显示（Light Field）** | 四维全光函数 $L(u,v,\theta,\phi)$（空间位置 + 多方向光线辐射度簇） | 部分解决（离散视区密集采样） | 原始数十至百 $\text{Gbps}$；多视点视频编码（MIV）后 **$0.5 \sim 5\text{ Gbps}$** | **桌面级小尺寸商用**（如柱状透镜阵列屏 Looking Glass） |
| **3. 计算全息（True CGH）** | 空间光调制器（SLM）二维平面上的**相干光波复振幅场 $U(x,y) = A(x,y)e^{j\phi(x,y)}$** | **物理彻底解决**（完全复现真实物体衍射球面波前，连续景深） | 大尺寸宽视角原始码率达 **$1 \sim 100\text{ Tbps}$**；压缩后仍需数十至百 $\text{Gbps}$ | **实验室/微视场原型**（受限于 SLM 像素间距） |

---

## 2. 光学衍射死律与计算全息（CGH）带宽/算力手算账本

为什么真全息显示的数据量会突然飙到恐怖的 **Tbps（$10^{12}\text{ bps}$）**？这不是拍脑袋编出来的远景口号，而是由可见光波长 $\lambda$ 与光栅衍射方程直接锁死的硬件铁律。

### 2.1 空间光调制器（SLM）像素间距锁死最大可视视角

计算全息显示器通过液晶硅基（LCoS）或微机电（MEMS）空间光调制器逐像素控制激光参考波的相位 $\phi(x,y)$，靠光波干涉衍射在空气中重建三维像。设照明绿光激光波长为 $\lambda = 532\text{ nm} = 0.532\,\mu\text{m}$，SLM 相邻像素中心间距（Pixel Pitch）为 $p$。根据采样定理与光栅一级衍射公式，观察者不丢失影像的最大半视场衍射角 $\theta_{\max}$ 严格受限于：

$$\theta_{\max} = \arcsin\!\left(\frac{\lambda}{2 p}\right)$$

代入两代硬件参数手算，立刻暴露真全息商用的第一道物理鸿沟：
- **拿市面上最顶尖的商用 4K LCoS 微显示芯片（像素间距 $p = 3.74\,\mu\text{m}$）**：

    $$\theta_{\max} = \arcsin\!\left(\frac{0.532}{2 \times 3.74}\right) = \arcsin(0.0711) \approx \mathbf{4.08^\circ}\quad (\text{全视场角仅 } 2\theta_{\max} \approx \mathbf{8.16^\circ}!)$$

    视场窄得像透过一根细吸管看世界，头稍微偏几厘米影像就彻底消失了！
- **要想获得多人裸眼围观桌面沙盘所需的实用宽视角（例如全视场角 $60^\circ$，即半角 $\theta_{\max} = 30^\circ$）**：
    反解上式要求像素间距必须缩小至亚微米级：

    $$p = \frac{\lambda}{2 \sin 30^\circ} = \lambda \approx \mathbf{0.532\,\mu\text{m}}$$

- **由此导出的恐怖像素总数与原始码率**：
    假设这块全息屏幕只有一台平板电脑局部大小——宽 $W = 10\text{ cm}$、高 $H = 10\text{ cm}$！在 $p = 0.532\,\mu\text{m}$ 间距下，横向与纵向像素数各为 $0.1\text{ m} / (0.532\times 10^{-6}\text{ m}) \approx 188,000$，单块 $10\text{ cm} \times 10\text{ cm}$ 面板总像素数高达：

    $$N_{\text{pix}} = 1.88\times 10^5 \times 1.88\times 10^5 \approx \mathbf{3.53 \times 10^{10}\text{ 像素}}\; (\text{约 } 353\text{ 亿像素，相当于 } 4,260 \text{ 块 4K 屏幕!})$$

    按红绿蓝三色、每像素复振幅（幅度+相位）量化为 $24\text{ bits}$、刷新率 $60\text{ fps}$ 计算，**未经压缩的原始全息波前数据率**为：

    $$R_{\text{raw}} = 3.53\times 10^{10} \times 24\text{ bits} \times 60\text{ s}^{-1} \approx \mathbf{50.8 \text{ Tbps}}$$

哪怕未来频域小波/神经全息压缩算法能达到极激进的 **$500:1$ 压缩比**，单路 $10\text{ cm}$ 全息视窗的空口持续净码率依然高达 **$100\text{ Gbps}$**——这正是全息波前直传无法跑在 5G（单小区总容量仅数 Gbps）上、必须寄望太赫兹频段或退而求其次**只传三维几何表达、在接收端本地边缘 GPU 实时算全息图**的根本原因。

### 2.2 瑞利-索末菲球面波叠加与角谱法（ASM）算力复杂度

如果不传 $50\text{ Tbps}$ 的全息面板像素，改传上游采集的 $M = 10^6$ 个三维表面点云 $\{(x_m, y_m, z_m, A_m)\}_{m=1}^M$，让接收端边缘服务器实时算出 $N_x \times N_y$ 面板的复波前 $U(x,y)$，算力账又有多重？

按惠更斯-菲涅尔球面波相干叠加公式（波数 $k = 2\pi/\lambda$）：

$$U(x, y) = \sum_{m=1}^{M} \frac{A_m}{r_m}\,\exp\!\left(j k r_m + j\phi_{0,m}\right), \qquad r_m = \sqrt{(x - x_m)^2 + (y - y_m)^2 + z_m^2}$$

- **逐点暴力光线叠加复杂度为 $\mathcal{O}(M \cdot N_{\text{pix}})$**：即便只在现成 **4K SLM（$N_{\text{pix}} \approx 8.3\times 10^6$）** 上以 $60\text{ fps}$ 实时合成 $M = 10^6$ 个三维点，每秒需执行 $10^6 \times 8.3\times 10^6 \times 60 \approx \mathbf{5.0 \times 10^{14}}$ 次平方根与三角超越函数运算（折合数千 TFLOPS，单张顶级服务器显卡也跑不到实时）；
- **分层角谱传播法（Angular Spectrum Method, ASM）与神经全息（Tensor Holography）**：将三维场景切成 $D$ 层深度平面，利用二维快速傅里叶变换（2D-FFT）在频域乘传递函数 $\exp\!\left(j z \sqrt{k^2 - k_x^2 - k_y^2}\right)$ 推进波前，复杂度降至 $\mathcal{O}(D \cdot N_{\text{pix}} \log N_{\text{pix}})$；MIT 提出的 **Tensor Holography**（Shi et al., *Nature* 2021）进一步用轻量全卷积残差网络从 RGB-D 图一步前馈回归带遮挡相位的 4K 全息图，才首次在消费级 GPU 上把 4K CGH 推入 **$60\text{ Hz}$ 实时（毫秒级）**区间。

---

## 3. 近期工程可落地路线：点云压缩（V-PCC / G-PCC）、3DGS 与视触同步

在亚微米超大像素 SLM 显示硬件突破前，未来 3–5 年工业与物联网三维远程临场**唯一工程闭环的路径是“采集端三维重建 → 压缩点云/3DGS 传输 → 边缘/终端多视角实时渲染”**：

```text
[现场多目 RGB-D / LiDAR 阵列]
        │ 相机内外参同步标定 + TSDF 体素融合 / 实时前馈 3DGS
        ▼
[发送侧边缘节点] ──► MPEG V-PCC (投成 2D 几何+纹理块走 HEVC/VVC 硬件编码) 或 G-PCC 八叉树算术编码
        │            (结合用户头部 6DoF 视锥剔除 + 注视点分层 FoV 传输，将 3 Gbps 原始流压至 30~150 Mbps)
        ▼
[5G-A / 6G 低时延确定性承载网]  ◄═══ (并行上行极低时延通道：头部姿态预测 + 1 kHz 触觉力反馈流)
        │
        ▼
[接收侧边缘/终端 GPU] ──► 实时光栅化渲染光场屏 / 空间计算头显 + 多感官时间戳对齐播放
```

1. **MPEG 标准双轨点云压缩（ISO/IEC 23090）**：
    - **V-PCC（基于视频的点云压缩，23090-5）**：把三维人体或设备表面点云法向投影拆解成若干二维“几何深度补丁（Geometry Patches）”与“纹理色彩补丁”，直接复用手机和显卡里现成的 H.265/HEVC 或 H.266/VVC 硬件视频编解码器，对稠密动态人物可实现 **$50\times \sim 100\times$ 压缩比**（百万点 $30\text{ fps}$ 压至数十 Mbps）；
    - **G-PCC（基于几何的点云压缩，23090-9）**：直接在三维空间用**八叉树（Octree）**递归划分体素（深度 $L=10\sim 12$ 层）配合算术编码，专门针对车载/巡检激光雷达那种大范围稀疏离散点云。
2. **多模态视—听—触觉异构时延死线**：
    如果远程维修包含力反馈手套（Tactile Internet，IEEE 1918.1）：人眼视觉通道结合运动预测插帧可容忍 $15 \sim 30\text{ ms}$ 延迟，空间音频可容忍 $30 \sim 50\text{ ms}$，但**人体指尖机械感受器对力反馈闭环的稳定采样率要求高达 $500 \sim 1000\text{ Hz}$、往返环路延迟一旦超过 $1 \sim 5\text{ ms}$ 不仅会产生“看得到摸着慢半拍”的割裂感，更会直接引发双向主从机械臂控制回路正反馈高频振荡失稳**！在跨城长距光纤上（光在光纤中跑 $1000\text{ km}$ 往返物理下限已达 $10\text{ ms}$），必须在操作端本地运行被接触物体的刚度/阻尼物理代理模型（Model-Mediated Teleoperation）就地闭合千赫兹力控环。

---

## 4. 真实失效边界与技术选型红线

1. **激光散斑噪声（Laser Speckle）与计算伪影**：真相干激光 CGH 显示在粗糙相位调制下会产生刺眼的颗粒状激光散斑干扰，需多帧时间平均或部分相干 LED 光源折中（这又会牺牲景深清晰度）。
2. **动态三维采集走出实验室即严重退化**：演播室级高质量体积视频动辄需要 $30 \sim 100$ 台高精度微秒级硬件触发同步相机围成绿幕穹顶；一旦放到无绿幕、强反光金属管道与油污遮挡的真实工业现场，仅靠少量便携 RGB-D 相机重建出的点云背面全是空洞伪影。
3. **端侧发热与功耗墙**：无论是解码多路 4K V-PCC 视频纹理流还是实时跑高帧率 3DGS / 神经全息推理，功耗均在数十瓦级，无法塞进无风扇轻薄眼镜或电池传感器，高度绑定本地 GPU 边缘工作站或高带宽短距无线投屏（如 60 GHz WiGig / Wi-Fi 7 多链路）。

## 参考文献

[1] L. Shi, B. Li, C. Kim, P. Kellnhofer, and W. Matusik, "Towards Real-Time Photorealistic 3D Holography with Deep Neural Networks," *Nature*, vol. 591, pp. 234–239, Mar. 2021.
[2] A. Clemm, M. T. Vega, H. K. Ravuri, T. Wauters, and F. De Turck, "Toward Truly Immersive Holographic-Type Communication: Challenges and Solutions," *IEEE Communications Magazine*, vol. 58, no. 1, pp. 93–99, Jan. 2020.
[3] S. Schwarz et al., "Emerging MPEG Standards for Point Cloud Compression," *IEEE Journal on Emerging and Selected Topics in Circuits and Systems*, vol. 9, no. 1, pp. 133–148, Mar. 2019.
[4] D. Blinder et al., "Signal Processing Challenges for Digital Holographic Video Display Systems," *Signal Processing: Image Communication*, vol. 70, pp. 114–130, Feb. 2019.
[5] B. Kerbl, G. Kopanas, T. Leimkühler, and G. Drettakis, "3D Gaussian Splatting for Real-Time Radiance Field Rendering," *ACM Transactions on Graphics*, vol. 42, no. 4, Art. 139, July 2023.
[6] ISO/IEC 23090-5 & 23090-9, *Information Technology — Coded Representation of Immersive Media — Part 5: Visual Volumetric Video-based Coding (V3C) and Video-based Point Cloud Compression (V-PCC); Part 9: Geometry-based Point Cloud Compression (G-PCC)*, ISO/IEC JTC 1/SC 29, 2021–2023.
