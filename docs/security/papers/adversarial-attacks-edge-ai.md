---
schema_version: '1.0'
id: adversarial-attacks-edge-ai
title: 边缘AI对抗攻击与防御：当智能模型遭遇恶意对手
layer: 6
content_type: survey
difficulty: advanced
reading_time: 30
prerequisites:
  - tee-edge-computing
  - federated-learning-privacy
  - intrusion-detection-edge
tags:
  - 对抗样本
  - 边缘AI
  - 模型窃取
  - 后门攻击
  - 认证鲁棒性
  - RobustBench
  - 物理世界攻击
---
# 边缘AI对抗攻击与防御：当智能模型遭遇恶意对手

## 1. 为什么边缘端 AI 的安全处境比云端恶劣一个量级

云端机器学习服务躲在企业网关之后：攻击者拿不到模型权重文件，只能通过受限速、受审计的 HTTP API 做黑盒查询，且每次输入都是干净标准的数字张量。一旦把神经网络下沉到物联网边缘设备（车载视觉相机、智能门锁人脸模组、语音网关、工业异常听诊盒），安全假设瞬间反转：

1. **物理拆机直接把黑盒降维成白盒（Model Extraction $\to$ White-Box Adversarial）**：大量低成本边缘计算盒把编译好的 `.tflite`、`.onnx` 或 NPU 权重明文存放在板载 SPI Nor Flash 或 eMMC 分区里。攻击者买一台同款设备，用编程器夹住芯片引脚读出固件解包，就能拿到完整网络结构与浮点/INT8 权重，在本地 GPU 上精确求导生成 $100\%$ 迁移命中的白盒对抗样本！
2. **物理模拟前端成为跨层信号注入通道**：边缘模型直接连接麦克风、CMOS 图像传感器、毫米波雷达等物理换能器。攻击者不仅能贴打印图案，还能利用模拟放大器的非线性失真或快门曝光时序，把人眼、人耳完全无感的超声波与调制激光直接转换成数字张量里的致命扰动。
3. **端侧算力与功耗锁死了重型防御空间**：为了塞进几 MB 内存做毫秒级实时推理，边缘模型经过重度剪枝与量化，决策边界本就比百亿参数大模型更脆弱；而要求在几瓦功耗的边缘 NPU 上每帧跑上百次蒙特卡洛前向采样，又会直接撞上实时帧率红线。

---

## 2. 数字域与物理世界对抗样本：从 PGD 投影梯度到传感器物理注入

### 2.1 白盒一阶最强基线：PGD 投影梯度攻击与极小极大对抗训练
设边缘分类模型为 $f_\theta: [0, 1]^d \to \mathbb{R}^K$，损失函数为交叉熵 $\mathcal{L}(f_\theta(x), y)$。早期单步攻击 FGSM（Goodfellow et al., ICLR 2015）[1] 仅沿输入梯度符号走一步 $x_{\text{adv}} = x + \epsilon \cdot \text{sign}(\nabla_x \mathcal{L})$，容易卡在局部非凸曲面上。Madry 等人（ICLR 2018）[2] 将寻找 $\ell_\infty$ 范数球 $\mathcal{B}_\infty(x, \epsilon) = \{x' \in [0,1]^d : \lVert x' - x \rVert_\infty \le \epsilon\}$ 内最强扰动的过程形式化为多步**投影梯度下降（Projected Gradient Descent, PGD）**：

从球内均匀随机起点 $x^0 \sim \text{Unif}(\mathcal{B}_\infty(x, \epsilon))$ 出发，以步长 $\alpha$（常取 $\alpha \approx \epsilon / 4$，如图像像素归一化下 $\epsilon = 8/255 \approx 0.0314, \alpha = 2/255$）迭代 $T$ 步：

$$
x^{t+1} = \Pi_{\mathcal{B}_\infty(x, \epsilon) \cap [0,1]^d}\Big(x^t + \alpha \cdot \text{sign}\big(\nabla_{x^t} \mathcal{L}(f_\theta(x^t), y)\big)\Big)
$$

其中投影算子 $\Pi$ 对每个输入维度 $i$ 执行确定性逐元素双边裁剪：

$$
\big[\Pi_{\mathcal{B}_\infty(x, \epsilon) \cap [0,1]^d}(u)\big]_i = \min\big(1, \; \max(0, \; \min(x_i + \epsilon, \; \max(x_i - \epsilon, u_i)))\big)
$$

与之对应的经验防御标准基线是求解**鞍点极小极大优化（Adversarial Training）**[2]：

$$
\min_\theta \mathbb{E}_{(x,y) \sim \mathcal{D}} \left[ \max_{\lVert \delta \rVert_\infty \le \epsilon} \mathcal{L}\big(f_\theta(x + \delta), y\big) \right]
$$

即训练期每步先在内部跑 $7\text{–}10$ 步 PGD 造出最毒对抗样本，再在外层更新权重 $\theta$。

- **警惕“伪鲁棒防御（Obfuscated Gradients）”**：很多边缘轻量方案试图不重训模型，只在摄像头输入前加一道 JPEG 有损压缩、位深截断或不可微随机离散变换，宣称把 PGD 攻击成功率压到了 $5\%$ 以下。Athalye 等人（ICLR/ICML 2018 BPDA）[3] 与 Croce & Hein（ICML 2020 AutoAttack）[4] 早已证明：这类预处理只是打断了朴素反向传播导数链（梯度掩盖），只要攻击者在前向保留 JPEG、反向传播用恒等函数近似雅可比矩阵（BPDA），一秒钟就能将其鲁棒精度重新打穿到 $0\%$！任何经验防御声明必须通过 **AutoAttack（含无梯度黑盒 Square Attack 组合）** 自适应测试才算有效。

### 2.2 物理世界传感器跨层注入机理（不碰固件直接改张量）
在真实物理空间中，攻击者无法逐像素修改内存里的 `uint8_t` 数组，扰动必须经受空气信道衰减、视角畸变和传感器模拟电路变换：

1. **视觉对抗贴片与变换期望优化（EOT / RP$^2$, Eykholt et al., CVPR 2018）**[5]：
    为了让贴在停车标志（STOP Sign）或安全帽上的彩色贴纸 $\delta_{\text{patch}}$ 在任意拍摄距离、水平倾角（$\pm 30^\circ$）、阴晴色温及打印机色域误差下都不失效，攻击者在优化贴片图案时对物理几何与光度变换分布 $\mathcal{T}$ 取数学期望（Expectation Over Transformation, EOT）：

    $$
    \delta_{\text{patch}}^* = \arg\max_{\delta_{\text{patch}}} \; \mathbb{E}_{t \sim \mathcal{T}}\Big[\mathcal{L}\big(f_\theta(A(x, \delta_{\text{patch}}, t)), y\big) - \lambda \cdot \text{NPS}(\delta_{\text{patch}})\Big]
    $$

    其中 $A(\cdot)$ 为带掩码的透视投影贴合算子，$\text{NPS}$（Non-Printability Score）惩罚普通喷墨打印机印不出来的超色域 RGB 值。

2. **MEMS 麦克风超声波非线性解调注入（DolphinAttack, Zhang et al., ACM CCS 2017）**[6]：
    人耳听觉上限约为 $20\text{ kHz}$，而智能门锁、车机与家庭语音网关普遍采用的微型 MEMS 麦克风振膜及前置模拟放大器在超声频段（$25\text{–}40\text{ kHz}$）存在固有的**二阶非线性失真**。
    - **信号变换全链路**：攻击者把频率为 $0.3\text{–}4\text{ kHz}$ 的恶意开锁语音基带信号 $m(t)$ 幅度调制到 $f_c = 30\text{ kHz}$ 的超声波载波上发射：$s(t) = \big(1 + m(t)\big)\cos(2\pi f_c t)$（房间里的人听不见任何声音）；
    - 声波打在 MEMS 振膜上，非线性传递函数输出 $v_{\text{out}}(t) = A_1 s(t) + A_2 s^2(t) + \dots$。展开平方项：

        $$
        A_2 s^2(t) = A_2 \big(1 + 2m(t) + m^2(t)\big) \cdot \frac{1 + \cos(4\pi f_c t)}{2}
        $$

    - 后级 ADC 前的 $8\text{ kHz}$ 抗混叠低通滤波器滤除了 $30\text{ kHz}$ 载波和 $60\text{ kHz}$ 倍频分量，却把落回基带频段的差频包络 **$A_2 m(t)$** 原封不动放进了数字音频缓冲区，直接唤醒端侧语音识别模型执行静默开锁！
3. **CMOS 卷帘快门激光条纹注入与强光致盲（Light Commands / Rolling Shutter Injection）**[7]：
    绝大多数边缘低功耗 CMOS 相机采用**逐行曝光卷帘快门（Rolling Shutter）**而非昂贵的全局快门（Global Shutter）。攻击者在数十米外用几毫瓦激光笔按行读出频率（如几 kHz）精确调制激光脉冲闪烁，即可在单帧图像特定行区域叠加出高对比度彩色水平条纹对抗扰动，误导交通标志分类器或条码识别器。

---

## 3. 模型窃取与预训练供应链后门

### 3.1 边缘模型窃取（Model Stealing）的四条通道与硬件隔离
除了前文所述的**拆焊 Flash 直接拷贝权重文件**，当模型被基础文件系统加密保护时，本地攻击者还会利用两类边缘侧信道窃取知识产权（Tramèr et al., USENIX Security 2016）[8]：

- **功耗与电磁侧信道逆向结构（CSI / EM Side-Channel）**：在 MCU 或边缘开发板供电电阻两端挂示波器采集推理功耗波形，不同算子（$3\times 3$ Depthwise Conv vs 全连接层 vs ReLU）的内存访存周期与电流包络截然不同，可先扒出精确层数与通道维度，再训练高保真替代模型（Surrogate Model），充当白盒对抗样本跳板。
- **工程硬防御**：模型文件在 Flash 上必须使用由芯片 OTP 唯一硬件根密钥（HUK）派生的 AES-GCM 密钥静态加密；推理期仅在 **ARM TrustZone / OP-TEE 安全世界内存（Secure RAM）**或支持总线加密的隔离 NPU 内部动态解密执行，禁止向普通富操作系统（Rich OS）暴露中间层 logits 概率向量（对外仅返回硬分类标签或带温度平滑截断的粗粒度置信度）。

### 3.2 供应链后门（Backdoor）与推理期轻量 STRIP 熵检测
边缘团队极少从零训练视觉/语音骨干网，普遍从公开模型仓库下载预训练权重再微调量化。若上游权重被植入后门（BadNets, Gu et al.）[9]，平时在干净测试集上 mAP 丝毫不降，一旦画面角落出现特定颜色几何触发贴纸（Trigger），输出即强制锁定为攻击者预设类别（如人脸门禁无条件识别为管理员）。

离线部署前可用 Neural Cleanse（Wang et al., IEEE S&P 2019）[10] 逆向优化每个类别所需的最小触发掩码 $\ell_1$ 范数排查离群异常类；而在边缘在线运行期，资源消耗最低的防线是 **STRIP（STRong Intentional Perturbation，Gao et al., ACSAC 2019）**[11]：

- **机制**：当门禁相机收到一帧高权限放行请求图像 $x$ 时，网关从本地安全存储随机抽出 $M$ 张（如 $M = 8$）已知干净的不同背景锚点图 $\{x^{(m)}_{\text{clean}}\}$，构造线性叠加混合图 $\tilde{x}^{(m)} = 0.5 x + 0.5 x^{(m)}_{\text{clean}}$ 送入模型，计算平均预测香农熵：

    $$
    \bar{H}(x) = -\frac{1}{M}\sum_{m=1}^M \sum_{k=1}^K p_k\big(\tilde{x}^{(m)}\big) \log_2 p_k\big(\tilde{x}^{(m)}\big)
    $$

- **判别物理直觉**：正常人脸被强行叠加上另一张不同背景图片后，特征严重混杂，分类输出概率分布趋于平坦，平均熵 $\bar{H}$ **显著偏高**；而携带强后门触发器的输入即便叠加上任意背景图，后门神经元依然被触发器死死锁死在目标管理员类别上（$p_{c^*} \approx 0.99$），导致平均预测熵 **接近 $0$**，一旦检测到超低熵即可当场拦截告警。

---

## 4. 认证鲁棒性（Certified Robustness）：随机平滑半径手算与边缘时延账单

经验对抗训练只能防已知的 PGD 迭代步数，无法从数学上排除存在某种尚未被发现的新优化算法把模型打穿。**认证鲁棒性**则追求严格的可证明保证：对当前输入 $x$，给出一个确定性的范数半径 $R > 0$，数学证明球 $\mathcal{B}_2(x, R)$ 内**绝对不存在任何对抗样本**。

### 4.1 随机平滑（Randomized Smoothing）闭式半径公式
目前唯一能无缝扩展到高分辨率视觉网络（无需拆解网络内部激活层做昂贵的线性规划松弛）的认证技术是 Cohen 等人（ICML 2019）[12] 提出的**随机平滑**。

给定任意基础分类器 $f: \mathbb{R}^d \to \{1, \dots, K\}$，构造加噪投票平滑分类器 $g(x)$，它返回当输入叠加各向同性高斯噪声 $\varepsilon \sim \mathcal{N}(\mathbf{0}, \sigma^2 \mathbf{I}_d)$ 时出现概率最高的类别：

$$
g(x) = \arg\max_{c \in \{1,\dots,K\}} \Pr_{\varepsilon \sim \mathcal{N}(\mathbf{0}, \sigma^2 \mathbf{I}_d)}\big(f(x + \varepsilon) = c\big)
$$

设在点 $x$ 处，平滑分类器头号胜出类别 $c_A$ 的真实命中概率下界为 $\underline{p_A} \in (0.5, 1]$，次高竞争类别 $c_B$ 的命中概率上界为 $\overline{p_B} \le 1 - \underline{p_A}$（满足 $\underline{p_A} > \overline{p_B}$）。Cohen 等人利用高斯分布平移下的 Neyman-Pearson 最优似然比引理，严格推导出只要攻击扰动满足 $\lVert \delta \rVert_2 < R$，必有 $g(x + \delta) = c_A$，其中 $\ell_2$ 认证鲁棒半径 $R$ 为：

$$
R = \frac{\sigma}{2}\Big(\Phi^{-1}(\underline{p_A}) - \Phi^{-1}(\overline{p_B})\Big)
$$

式中 $\Phi^{-1}: (0, 1) \to \mathbb{R}$ 为标准正态分布 $\mathcal{N}(0,1)$ 的逆累积分布函数（分位数函数）。若在多分类中仅估计头号类别概率下界、对次高类取最保守上界 $\overline{p_B} = 1 - \underline{p_A}$，利用反对称性 $\Phi^{-1}(1 - p) = -\Phi^{-1}(p)$，公式直接化简为单参数形式：$R = \sigma \cdot \Phi^{-1}(\underline{p_A})$。

### 4.2 最小可跟手算算例：认证半径核算与边缘 NPU 帧率崩塌账本
设某智能变电站巡检边缘盒使用平滑噪声标准差 **$\sigma = 0.25$**（输入像素归一化至 $[0,1]$）对刀闸分合状态图像分类：

1. **认证半径手算**：
    对同一帧图像采样高斯噪声统计投票，经 Clopper-Pearson 二项置信区间校准（置信水平 $1 - \alpha = 99.9\%$）后，得到头号类“刀闸断开”的概率下界 **$\underline{p_A} = 0.90$**，次高类“刀闸闭合”的概率上界 **$\overline{p_B} = 0.06$**（其余 $0.04$ 落在“遮挡未知”类）。
    查标准正态分布分位数表：$\Phi^{-1}(0.90) \approx +1.2816$，$\Phi^{-1}(0.06) \approx -1.5548$。代入公式：

    $$
    R = \frac{0.25}{2}\big(1.2816 - (-1.5548)\big) = 0.125 \times 2.8364 \approx 0.3546
    $$

    （若用保守单侧公式不区分第三类，则 $R_{\text{conservative}} = 0.25 \times 1.2816 \approx 0.3204$）。这意味着无论攻击者用什么自适应白盒算法，只要总扰动 $\ell_2$ 能量小于 $0.3546$，在 $99.9\%$ 统计保证下绝对无法翻转该判定！

2. **边缘算力与时延致命代价核算**：
    注意 $\Phi^{-1}(p)$ 依赖的是通过蒙特卡洛采样估算出的**置信下界 $\underline{p_A}$**，而不是样本频率均值 $\hat{p}_A$！
    - 如果为了省算力只跑 $N_{\text{mc}} = 10$ 次前向推理，哪怕 $10$ 次全中（$10/10$），在显著性 $\alpha = 0.001$ 下的单侧 Clopper-Pearson 概率下界也只有 $\underline{p_A} = 0.001^{1/10} = 0.5012$！代入 $\Phi^{-1}(0.5012) \approx 0.0030$，算出来的认证半径只有 $R \approx 0.00075$，几乎等于零！
    - 要让 $100\%$ 命中的采样拿到 $\underline{p_A} \ge 0.95$ 的紧致下界，最少需要连续采样 $N_{\text{mc}} \ge \frac{\ln(0.001)}{\ln(0.95)} \approx 135$ 次（工业与学术标准认证通常取 $N_{\text{mc}} = 500\text{–}10{,}000$ 次）！
    - **放在边缘硬件上看后果**：假设一颗 $2\text{ TOPS}$ 边缘 NPU 跑单次轻量 ResNet-18 / MobileNetV3 前向推理耗时 $6.5\text{ ms}$（原本可跑 $153\text{ FPS}$ 高速视频流）；一旦开启 $N_{\text{mc}} = 150$ 次随机平滑认证，单帧处理延迟立刻暴涨 $150$ 倍至 **$150 \times 6.5\text{ ms} = 975\text{ ms}$（帧率跌至 $1.0\text{ FPS}$）**，芯片持续满载发热功耗翻数倍！

---

## 5. 边缘 AI 纵深防御工程规范与失效边界

由于没有任何单一算法能在几瓦功耗下同时挡住白盒扰动、物理声光注入和模型拆机，生产级边缘 AI 系统必须依靠**硬件前端滤波 + 跨模态物理不变量交叉核验 + 安全降级状态机**：

| 防护层级 | 具体工程落地手段 | 针对性阻断的攻击面 | 额外资源代价 |
| --- | --- | --- | --- |
| **L1 传感器硬件模拟前端** | 麦克风前置放大器前串联截止频率 $20\text{ kHz}$ 的无源 RC 模拟低通滤波器（或在差分结构上做超声能量检测告警）；关键视觉场景改用全局快门 + 红外滤光片 | 从物理根源彻底废掉 DolphinAttack 超声调制注入与部分带外激光干扰 | 几美分无源器件，零软件推理延迟 |
| **L2 固件与内存硬件隔离** | 安全启动校验模型签名 + Flash 权重由硬件 HUK 加密存储 + TrustZone/TEE 内在线解密供 NPU DMA 直读 | 阻断拆机读 Flash 白盒化模型窃取与恶意后门权重篡改替换 | 启动加载耗时增加数十毫秒 |
| **L3 模型训练与按需抽检** | 针对核心高危类别做轻量 PGD/TRADES 对抗微调（推理期零额外开销）；仅在门禁放行、刀闸确认等低频静态关键帧触发 $N_{\text{mc}}=64\text{–}150$ 次自适应随机平滑与 STRIP 混合检测 | 抬高白盒/迁移对抗攻击门槛，拦截供应链强触发器后门 | 平时高速流零损耗，关键确认帧增加 $0.3\text{–}0.8\text{ s}$ 延迟 |
| **L4 跨模态物理不变量与安全降级** | 异构传感器物理交叉校验（如车载视觉分类“前方空旷”，但毫米波雷达回波与超声波测距报 $8\text{ m}$ 实体反射，物理矛盾立即触发保守制动降级）；工控置信度异常切回传统 PID / 人工复核 | 兜底未知自适应物理贴片与单模态致盲攻击（攻击者极难同时伪造光学纹理与 $77\text{ GHz}$ 雷达多普勒回波） | 需异构传感器融合逻辑，牺牲极端误报下的自动化吞吐换取生命安全 |

**核心失效底线**：在模型参数量压缩到 $1\text{ MB}$ 以下的 TinyML 微控制器节点（如 MCUNet 级）上，网络容量（Capacity）本身不足以在记住正常分类流形的同时撑开宽阔的对抗分类间隔（RobustBench 基准一致印证参数量越小的轻量网在同等 $\epsilon = 8/255$ 下的 AutoAttack 鲁棒精度越低[13]）——**绝对禁止在无多传感器物理冗余的情况下，让百万参数以下的纯端侧单模态小模型独立裁决致命级物理执行动作**。

## 参考文献

[1] I. J. Goodfellow, J. Shlens, and C. Szegedy, "Explaining and Harnessing Adversarial Examples," in *Proc. International Conference on Learning Representations (ICLR)*, San Diego, CA, USA, May 2015.
[2] A. Madry, A. Makelov, L. Schmidt, D. Tsipras, and A. Vladu, "Towards Deep Learning Models Resistant to Adversarial Attacks," in *Proc. International Conference on Learning Representations (ICLR)*, Vancouver, BC, Canada, Apr. 2018.
[3] A. Athalye, N. Carlini, and D. Wagner, "Obfuscated Gradients Give a False Sense of Security: Circumventing Defenses to Adversarial Examples," in *Proc. 35th International Conference on Machine Learning (ICML)*, Stockholm, Sweden, Jul. 2018, pp. 274–283.
[4] F. Croce and M. Hein, "Reliable Evaluation of Adversarial Robustness with an Ensemble of Attacks," in *Proc. 37th International Conference on Machine Learning (ICML)*, Jul. 2020, pp. 2206–2216.
[5] K. Eykholt et al., "Robust Physical-World Attacks on Deep Learning Visual Classification," in *Proc. IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, Salt Lake City, UT, USA, Jun. 2018, pp. 1625–1634.
[6] G. Zhang, C. Yan, X. Ji, T. Zhang, T. Zhang, and W. Xu, "DolphinAttack: Inaudible Voice Commands," in *Proc. ACM SIGSAC Conference on Computer and Communications Security (CCS)*, Dallas, TX, USA, Oct. 2017, pp. 103–117.
[7] T. Sugawara, B. Cyr, S. Rampazzi, D. Genkin, and K. Fu, "Light Commands: Laser-Based Audio Injection Attacks on Voice-Controllable Systems," in *Proc. 29th USENIX Security Symposium*, Aug. 2020, pp. 2631–2648.
[8] F. Tramèr, F. Zhang, A. Juels, M. K. Reiter, and T. Ristenpart, "Stealing Machine Learning Models via Prediction APIs," in *Proc. 25th USENIX Security Symposium*, Austin, TX, USA, Aug. 2016, pp. 601–618.
[9] T. Gu, K. Liu, B. Dolan-Gavitt, and S. Garg, "BadNets: Evaluating Backdooring Attacks on Deep Neural Networks," *IEEE Access*, vol. 7, pp. 47230–47244, Apr. 2019.
[10] B. Wang et al., "Neural Cleanse: Identifying and Mitigating Backdoor Attacks in Neural Networks," in *Proc. IEEE Symposium on Security and Privacy (SP)*, San Francisco, CA, USA, May 2019, pp. 707–723.
[11] Y. Gao, C. Xu, D. Wang, S. Chen, D. C. Ranasinghe, and S. Nepal, "STRIP: A Defence Against Trojan Attacks on Deep Neural Networks," in *Proc. 35th Annual Computer Security Applications Conference (ACSAC)*, San Juan, PR, USA, Dec. 2019, pp. 113–125.
[12] J. Cohen, E. Rosenfeld, and Z. Kolter, "Certified Adversarial Robustness via Randomized Smoothing," in *Proc. 36th International Conference on Machine Learning (ICML)*, Long Beach, CA, USA, Jun. 2019, pp. 1310–1320.
[13] F. Croce et al., "RobustBench: A Standardized Adversarial Robustness Benchmark," in *Proc. NeurIPS Datasets and Benchmarks Track*, Dec. 2021.
