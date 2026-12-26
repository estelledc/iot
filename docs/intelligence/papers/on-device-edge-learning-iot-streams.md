---
schema_version: '1.0'
id: on-device-edge-learning-iot-streams
title: IoT 数据流的端侧边缘学习：持续学习与资源约束
layer: 5
content_type: paper_reading
difficulty: advanced
reading_time: 22
prerequisites:
  - tinyml-mcu-deployment
  - edge-ai-inference-optimization
tags:
  - 端侧学习
  - 持续学习
  - TinyML
  - 数据流
  - 概念漂移
  - 边缘智能
target_paper:
  title: "On-device edge learning for IoT data streams: a survey"
  authors:
    - Afonso Lourenco
    - Joao Rodrigo
    - Joao Gama
    - Goreti Marreiros
  year: 2025
  doi: 10.48550/arXiv.2502.17788
  url: https://arxiv.org/abs/2502.17788
---
# IoT 数据流的端侧边缘学习：持续学习与资源约束

## 1. 核心问题：当无限非平稳传感流撞上百 KB 内存墙，离线批处理为什么彻底失灵？

主流 TinyML 工程走的是“云端离线批量训练 $\to$ INT8 静态量化烧录 $\to$ 端侧终身只做前向推理”的单向流水线。Lourenço、Rodrigo、Gama（概念漂移经典教材与 DDM 算法提出者）与 Marreiros 在 2025 年综述 `arXiv:2502.17788`[1] 中系统剖析指出：一旦把设备放到真实连续运行的工业、农业与智能环境现场，静态推理模型会立刻撞上**流式物联网数据（IoT Data Streams）的三大刚性物理约束**：

1. **分布非平稳与概念漂移（Non-Stationarity & Concept Drift）**：现场样本生成分布随时间推移持续演变，即 $P_t(X, Y) \neq P_{t+\Delta}(X, Y)$[1, 5]。拆开条件概率看有两种截然不同的物理成因：
   - **虚拟漂移 / 协变量偏移**（$P_t(X) \neq P_{t+\Delta}(X)$ 而 $P(Y \mid X)$ 不变）：例如电化学气体传感器灵敏度随环境温湿度老化偏移，特征整体平移但物理故障机理未变；
   - **真实概念漂移**（$P_t(Y \mid X) \neq P_{t+\Delta}(Y \mid X)$）：例如家庭智能电表在住户添置电动汽车充电桩后，同样的高功率夜间负荷曲线从“异常漏电/故障”变成了“正常充电”。
2. **单遍一过即丢（One-Pass Ephemeral Stream）**：传感器以固定采样周期 $\Delta t_{\text{arrival}}$ 源源不断吐出无穷序列 $(x_1, y_1), (x_2, y_2), \dots$；MCU 既没有数百 GB 固态硬盘缓存全年历史样本，也绝无可能像云端那样把全集随机打乱（Shuffle）反复遍历 100 个 epoch——**每条样本必须在 $\Delta t_{\text{proc}} < \Delta t_{\text{arrival}}$ 时限内单遍消化，过时不候（否则 DMA 环形队列溢出丢帧）**[1]。
3. **KB~MB 级内存墙与毫瓦级电量墙**：Cortex-M0+/M4/M7 微控制器仅有 $32\text{ KB} \sim 512\text{ KB}$ SRAM，即使边缘网关也受限于散热与电池寿命；算法不仅不能存大数据集，连模型自身结构与辅助学习状态的增长也必须严格有界（Bounded Memory）[1]。

这篇综述最核心的贡献，是把过去彼此割裂的两条技术脉络——**数据流挖掘领域的增量流式决策树（Streaming Decision Trees）**与**深度学习领域的端侧持续学习神经网络（On-Device Continual Neural Networks）**——拉到同一套硬件资源与多维评价标尺下做硬核对齐[1]。

---

## 2. 双线算法机制剖析：增量流式决策树 vs 端侧流式神经网络

### 2.1 谱系一：无需反向传播的流式霍夫丁树（Hoeffding Tree / HAT / EFDT）

在温湿度、电流谐波统计量、水质电导率等**结构化表格/低维统计特征流**上，综述指出增量决策树（以 **VFDT / Hoeffding Tree**[2] 及其抗漂移变体 **HAT**[3]、**EFDT**[4] 为代表）在端侧训练内存效率上天然碾压神经网络[1]：

**输入 → 叶子充分统计量更新 → 霍夫丁不等式分裂（全程零样本留存）**：
1. **叶子只存充分统计量（Sufficient Statistics）**：当流样本 $(x_t, y_t)$（含 $D$ 个特征、$C$ 个类别）落入某个叶节点 $l$ 时，该叶子**不保存样本 $x_t$ 本身**，只原地更新每个特征在各类别下的计数（离散特征存频数表 $n_{ijk}$；连续数值特征仅存每特征每类的样本数、均值与方差递推累加量，共 $3$ 个浮点数）！
2. **用霍夫丁界（Hoeffding Bound）决定何时分裂叶子**：离线决策树（如 CART/C4.5）必须看完整个数据集才能算出哪个特征的信息增益 $G(X_i)$ 最大。而在无限流中，当叶子 $l$ 累计见过 $n_l$ 条样本时，算出当前经验信息增益最高特征 $X_a$ 与次高特征 $X_b$ 的差值 $\Delta \bar{G} = \bar{G}(X_a) - \bar{G}(X_b)$。根据**霍夫丁不等式**，只要样本数 $n_l$ 令 $\Delta \bar{G}$ 超过统计置信半径 $\epsilon_{\text{HB}}$：

$$
\Delta \bar{G} > \epsilon_{\text{HB}} = \sqrt{\frac{R^2 \ln(1 / \delta)}{2 \, n_l}}
$$

（其中 $R = \log_2 C$ 为信息增益理论极差，$\delta$ 为用户指定的误判风险，如 $\delta = 10^{-7}$），即可在数学上以至少 $1 - \delta$ 的概率保证**“在当前仅 $n_l$ 条流样本上胜出的特征 $X_a$，与看遍无穷多同分布样本选出的真实最优分裂特征完全一致”**[2]！此时立即将该叶子分裂为子节点并释放旧统计槽。
3. **综述重点警示的树内存陷阱——无限生长与抗漂移剪枝**：
   - 标准 Hoeffding Tree 在无尽数据流上叶节点数会随时间单调无限增长，最终必定把 MCU 的 $256\text{ KB}$ SRAM 撑爆[1]！
   - 工程上必须同时启用两把锁：(a) **Hoeffding Adaptive Tree (HAT)**[3] 在每个内部节点挂载 **ADWIN** 滑动统计检测器，一旦某棵子树所辖分布发生概念漂移导致错误率显著上升，立即在后台训练替换子树（Alternate Subtree）并砍掉过时旧子树（实现**结构化主动遗忘**）；(b) 设定硬内存上限 $M_{\max}$，当活跃叶节点触顶时自动冻结低频访问叶子的分裂统计表（Deactivate Leaves）[1, 2]。

### 2.2 谱系二：端侧神经网络的三类流式更新机制

当输入是原始三轴高频振动波形、麦克风声学频谱或低分辨率相机画面时，决策树表达能力不足，必须使用轻量神经网络（配合 [设备端在线训练](on-device-training.md) 的冻结主干 + 末层/Lite-Residual 更新）。针对单遍流式数据，端侧神经网络有三种截然不同的运行策略[1]：

1. **纯单样本在线梯度下降（Pure Online SGD，Batch $B = 1$，零缓冲）**：
   每到达一条样本 $(x_t, y_t)$，立刻前向+反向更新一步 $w_{t+1} = w_t - \eta \nabla \ell(x_t, y_t; w_t)$ 后丢弃样本。虽然完全不占回放内存，但在真实 IoT 流中会遭遇**强时间自相关洗刷（Temporal Correlation Washout）**——传感器流不是随机打乱的！设备往往连续几小时都处于同一种单一工况（如连续 10,000 条全是“正常空载”），单样本连续同向梯度会在几分钟内把其它所有类别的决策边界彻底推平。
2. **微型储层采样回放（Reservoir Replay / Latent Micro-Buffer）**：
   在片上 SRAM 开辟容量为 $M$ 的微型环形池（优先存冻结特征提取器输出的低维隐特征 $h_t \in \mathbb{R}^{d_h}$[7]），用时间复杂度 $O(1)$ 的 Vitter 储层采样（或类别均衡储层采样 CBRS）动态更新池中旧特征；每步拿新流样本与从池中随机抽出的 $B-1$ 条跨时段旧特征拼成小批量更新，强行在端侧重建局部 IID 小批量。
3. **漂移检测器门控按需微调（ADWIN / DDM Drift-Triggered Adaptation）**：
   既然传感器在 $95\%\sim 99\%$ 的正常运行期根本没有发生概念漂移，每来一条数据都跑反向传播纯属浪费电池！挂载极轻量漂移检测器实时盯住预测误差流 $e_t = \mathbb{I}(\hat{y}_t \neq y_t)$（或无标签置信度熵流）：
   - **DDM（Drift Detection Method, Gama et al., 2004）**[5]：仅用 **4 个浮点数**在线递推错误率均值 $p_t$ 与标准差 $s_t = \sqrt{p_t(1 - p_t)/t}$，并记录当前概念周期内的最低基准 $(p_{\min}, s_{\min})$：
     - 当 $p_t + s_t \ge p_{\min} + 2 s_{\min}$：进入**预警区（Warning Level）**，唤醒微型样本缓冲开始攒近期新分布样本；
     - 当 $p_t + s_t \ge p_{\min} + 3 s_{\min}$：确认**概念漂移（Drift Level）**，触发一次短促的端侧微调（结合旧类回放或替换分类头），更新完重置 $(p_{\min}, s_{\min})$ 回归低功耗纯推理态！
   - **ADWIN（Adaptive Windowing, Bifet & Gavaldà, SDM 2007）**[6]：无需假设伯努利分布，用指数直方图桶仅花 $O(\log W)$ 字节维护可变长窗口 $W$，当任意两个子窗口均值差 $|\hat{\mu}_{W_0} - \hat{\mu}_{W_1}| \ge \epsilon_{\text{cut}}$ 时精确切掉旧概念历史并返回漂移信号。

---

## 3. 一步不跳手算账本：Cortex-M4 传感流节点四种端侧学习策略的内存与全天功耗对决

将 Lourenço 等人综述中的多准则权衡落到一颗真实电池供电工业无线传感节点上算清硬账本。

**硬件与数据流设定**：主控为 **STM32L476**（Cortex-M4F @ $80\text{ MHz}$，**$128\text{ KB}\sim 256\text{ KB}$ SRAM**；CPU 活跃运算功耗 $10\text{ mA} \times 3.3\text{ V} = \mathbf{33.0\text{ mW}}$，休眠间隔待机功耗忽略不计，由一颗 $2,400\text{ mAh} / 3.6\text{ V} \approx 31,100\text{ J}$ 锂亚电池供电）。传感器每秒（$1\text{ Hz}$ 窗口流，全天 $86,400$ 个窗口）输出一段三轴振动片段，前端固定 DSP/冻结浅层卷积提取出 $D = 16$ 维时频特征向量（每样本提取+前向分类推理耗时 **$2.0\text{ ms}$**；若对后段 2 层网络执行一次 $B=1$ 单样本反传耗时 **$3.0\text{ ms}$**，执行一次含 $B=8$ 回放混训反传耗时 **$16.0\text{ ms}$**），共 $C = 4$ 个工况类。假设现场每天仅因昼夜温差与负载切换发生 **2 次**分布漂移（每次漂移触发 $250$ 步微调即可收敛）：

| 端侧流学习策略 | 模型+学习状态峰值 SRAM 拆解 | 全天总活跃时间与能耗（焦耳/天） | 抗时间自相关遗忘 | 概念漂移适应性 |
| --- | --- | --- | --- | --- |
| **0. 静态只读推理（无端侧学习基线）** | 模型参数 + 双缓冲激活 $\approx \mathbf{38.0\text{ KB}}$ | $86400 \times 2\text{ ms} = 172.8\text{ s} \implies \mathbf{5.70\text{ J/天}}$ | 不遗忘出厂旧类 | **完全无（漂移后精度永久跌落）** |
| **1. 每秒连续纯在线 SGD（$B=1$，零缓冲）** | 模型 + 梯度 + 单样本激活 $\approx \mathbf{42.0\text{ KB}}$ | $86400 \times (2+3)\text{ ms} = 432.0\text{ s} \implies \mathbf{14.26\text{ J/天}}$（$2.5\times$ 耗电） | **极差（连续几分钟同态流即洗白罕见故障类）** | 极快跟随当前瞬间分布，但严重过拟合短期噪声 |
| **2. 每秒连续储层回放（$M=256$ 特征缓冲，$B=8$）** | 基础 $42\text{ KB}$ + $256 \times (16\times 2 + 2)\text{ B}$ FP16 缓冲（$8.7\text{ KB}$）+ $B=8$ 激活 $\approx \mathbf{56.5\text{ KB}}$ | $86400 \times (2+16)\text{ ms} = 1555.2\text{ s} \implies \mathbf{51.32\text{ J/天}}$（**$9.0\times$ 耗电，电池寿命缩至 1.6 年**） | **强**（每步混入 7 条跨历史均衡特征） | 强，但 **99% 平稳期都在空烧反向传播电量** |
| **3. DDM/ADWIN 漂移触发 + 微型储层回放** | 基础 $56.5\text{ KB}$ + DDM（$16\text{ B}$）/ ADWIN 桶（$1.5\text{ KB}$）+ 64 条预警窗（$2.2\text{ KB}$）$\approx \mathbf{60.2\text{ KB}}$ | 推理 $5.70\text{ J}$ + 每天 2 次漂移共 $500 \times 16\text{ ms} \times 33\text{ mW} = 0.26\text{ J} \implies \mathbf{5.96\text{ J/天}}$（**比连续回放省电 $88.4\%$！**） | **强**（平稳期锁死权重零遗忘，微调期带回放） | **强**（仅在分布真变时花 $0.26\text{ J}$ 定向适应） |
| **4. 霍夫丁自适应树 HAT（限最大 $64$ 活跃叶）** | 每叶 $16\text{ 特征} \times 4\text{ 类} \times 12\text{ B} = 768\text{ B}$；$64$ 叶统计表 $48.0\text{ KB}$ + ADWIN 节点状态 $\approx \mathbf{54.0\text{ KB}}$ | 树遍历 + 叶子加减统计仅 $\approx 0.15\text{ ms}$/样本（加前端 DSP 共 $1.5\text{ ms}$）$\implies \mathbf{4.28\text{ J/天}}$ | 中（旧子树被替换后对应旧季节规则会丢失） | **强**（后台并行长出新子树无缝切换，零矩阵反传） |

**账本揭示的两条硬规律**：
1. **端侧流学习绝不等于“每收到一帧传感器数据就跑一次反向传播”**！对比第 2 行与第 3 行：用不到 $4\text{ KB}$ 内存挂一个 DDM/ADWIN 漂移门控，全天能耗从 $51.32\text{ J}$ 骤降至 **$5.96\text{ J}$**（仅比静态纯推理多花 **$4.6\%$** 电量），直接把纽扣/锂亚电池的服役寿命从不到两年拉回十年级别！
2. **霍夫丁树必须锁死最大叶节点配额**：第 4 行中单个叶子的高斯充分统计量占 $768\text{ Bytes}$；如果不设 $64$ 叶上限任由其在几个月的流数据上生长到 $400$ 个叶子，单棵树统计表就会突破 $300\text{ KB}$ 当场把 STM32L4 搞宕机[1]。

---

## 4. 原综述的多维评估标尺与三大现场失效边界

Lourenço 等人[1] 尖锐批评了许多边缘学习论文“只报一个离线测试集平均准确率”的做法，提出流式端侧学习必须同时考核**外部预测流指标**与**内部硬件驻留指标**：

- **先测后训序贯评估（Prequential / Interleaved Test-Then-Train）**：每条流样本 $x_t$ 到达时，**必须先用当前模型给出预测 $\hat{y}_t$ 计入实时误差曲线，随后才允许拿 $(x_t, y_t)$ 更新模型**——严禁先训后测偷看未来分布，同时记录漂移发生后的**恢复延迟样本数（Recovery Delay）**与**后向遗忘率（Backward Transfer）**。
- **内部资源轨迹监控**：必须画出随流样本数 $t \to \infty$ 演化的 **SRAM 峰值曲线（证明斜率为 0、严格有界）**、单步最坏更新时间 $\max_t \Delta t_{\text{proc}}$（证明不丢采样帧）以及每千条流样本累计毫焦耳能耗。

### 现场落地的三大真实失效边界

1. **真值标签滞后与缺失（Verification Latency —— 流学习头号工程盲区）**：
   DDM 和标准 Hoeffding Tree 都默认“第 $t$ 秒预测完 $\hat{y}_t$，第 $t+1$ 秒就能拿到真值标签 $y_t$ 算错没错”！但在预测性维护或水质监测现场，**真实故障标签往往要等几天后停机拆检才有，甚至终身只有极少数告警点有人工复核**[1]。在无即时真值流上，DDM 根本算不出错误率 $p_t$！此时必须将漂移哨兵切换为**无监督特征/置信度分布监控**（如用 ADWIN / Page-Hinkley 监测输入特征分位数或分类器输出熵），且只在收到延迟人工确认标签或跨多传感器交叉印证的高置信样本时才写回模型参数。
2. **循环季节性漂移下 HAT 的“切树失忆”**：
   HAT 检测到夏季向冬季漂移时，会直接砍掉夏季旧子树换成冬季新子树以节省 RAM；等到第二年夏天工况循环回来（Recurring Drift），旧子树早已灰飞烟灭，只能重新挨过一段高误报冷启动期。循环工况下应结合冻结多套微型分类头/LoRA 按环境上下文（如环境温度传感器读数）动态路由切换。
3. **离群毛刺（Outliers）与真实概念漂移混淆**：
   变频器启停瞬间的电磁干扰尖峰会产生连续几帧极端异常输入。若漂移窗口设得太短，会把瞬态电磁干扰误判为概念漂移并触发微调污染权重；因此预警窗口必须跨越物理干扰的最大持续时长。

## 参考文献

[1] A. Lourenço, J. Rodrigo, J. Gama, and G. Marreiros, "On-device edge learning for IoT data streams: a survey," *arXiv preprint arXiv:2502.17788*, 2025.

[2] P. Domingos and G. Hulten, "Mining High-Speed Data Streams," in *Proc. 6th ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining (KDD)*, pp. 71–80, 2000.

[3] A. Bifet and R. Gavaldà, "Adaptive Learning from Evolving Data Streams," in *Proc. 8th Int. Symp. Intelligent Data Analysis (IDA)*, LNCS, vol. 5772, pp. 249–260, 2009.

[4] C. Manapragada, G. I. Webb, and M. Salehi, "Extremely Fast Decision Tree," in *Proc. 24th ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining (KDD)*, pp. 1953–1962, 2018.

[5] J. Gama, P. Medas, G. Castillo, and P. Rodrigues, "Learning with Drift Detection," in *Advances in Artificial Intelligence – SBIA 2004*, LNCS, vol. 3171, pp. 286–295, 2004.

[6] A. Bifet and R. Gavaldà, "Learning from Time-Changing Data with Adaptive Windowing," in *Proc. SIAM Int. Conf. Data Mining (SDM)*, pp. 443–448, 2007.

[7] L. Pellegrini, G. Graffieti, V. Lomonaco, and D. Maltoni, "Latent Replay for Real-Time Continual Learning," in *Proc. IEEE/RSJ Int. Conf. Intelligent Robots and Systems (IROS)*, pp. 10203–10209, 2020.

[8] J. Lin, L. Zhu, W.-M. Chen, W.-C. Wang, C. Gan, and S. Han, "On-Device Training Under 256KB Memory," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, pp. 22941–22954, 2022.
