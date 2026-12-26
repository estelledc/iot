---
schema_version: '1.0'
id: continual-learning-edge
title: 边缘持续学习：学新知识不忘旧知识
layer: 5
content_type: technical_analysis
difficulty: advanced
reading_time: 28
prerequisites:
  - on-device-training
tags:
- 持续学习
- 灾难性遗忘
- EWC
- 经验回放
- 概念漂移
- PackNet
- 边缘AI
---
# 边缘持续学习：学新知识不忘旧知识

## 1. 现场真问题：为什么在边缘端微调新工况会瞬间洗白旧能力？

设一台部署在数控机床上的边缘质检终端，出厂或春季投产时在工况数据集 $\mathcal{D}_A$（正常 + 主轴不平衡 + 内圈点蚀）上训练收敛到了最优参数 $\theta_A^* \in \mathbb{R}^d$。到了冬季，环境温度下降且产线新增了一种刀具崩刃故障（新数据集 $\mathcal{D}_B$），由于边缘存储空间与隐私策略限制，春季的原始样本 $\mathcal{D}_A$ 早已滚动覆盖删除。

如果直接在设备上用新采集的 $\mathcal{D}_B$ 对模型跑标准随机梯度下降 $\theta \leftarrow \theta - \eta \nabla \mathcal{L}_B(\theta)$：优化器对已丢失的 $\mathcal{D}_A$ 完全失明，参数向量会沿着仅降低 $\mathcal{L}_B$ 的最速方向移动，把原本编码“内圈点蚀”判别边界的卷积核与分类头权重无差别覆写。结果新故障刚学会，旧工况识别准确率从 $95\%$ 暴跌至随机水平——这就是**灾难性遗忘（Catastrophic Forgetting）**[1, 14]。

在资源受限的边缘与 MCU 硬件上，**持续学习（Continual Learning, CL）** 必须在**不保存全量历史数据、不突破百 KB ~ 数十 MB 内存预算、且单次更新能耗可控**的前提下，平衡**可塑性（Plasticity，学得会新分布）**与**稳定性（Stability，忘不掉旧本领）**。

---

## 2. 三大技术路线与核心数学机制

### 2.1 参数正则化路线：EWC 费雪信息矩阵惩罚项

**弹性权重固化（Elastic Weight Consolidation, EWC）**（Kirkpatrick et al., PNAS 2017）[1] 完全不保存任何历史样本，而是从贝叶斯增量推断出发找出“哪些参数是旧任务动不得的承重墙”。

利用条件独立假设展开两个任务下的参数对数后验概率：

$$
\log p(\theta \mid \mathcal{D}_A, \mathcal{D}_B) = \log p(\mathcal{D}_B \mid \theta) + \log p(\theta \mid \mathcal{D}_A) - \log p(\mathcal{D}_B)
$$

其中第一项 $-\log p(\mathcal{D}_B \mid \theta)$ 正是当前新任务的经验损失 $\mathcal{L}_B(\theta)$；第二项 $\log p(\theta \mid \mathcal{D}_A)$ 浓缩了旧任务 $\mathcal{D}_A$ 的全部历史约束。由于 $\mathcal{D}_A$ 已不可访问，EWC 在旧任务收敛极小点 $\theta_A^*$（此处一阶梯度 $\nabla \mathcal{L}_A(\theta_A^*) \approx 0$）附近对 $\log p(\theta \mid \mathcal{D}_A)$ 做二阶泰勒展开（拉普拉斯高斯近似），并用对角经验**费雪信息矩阵（Fisher Information Matrix, FIM）**近似海森矩阵曲率，导出任务 B 的联合训练损失：

$$
\mathcal{L}(\theta) = \mathcal{L}_B(\theta) + \sum_{i=1}^{d} \frac{\lambda}{2} F_i \big(\theta_i - \theta_{A,i}^*\big)^2
$$

其中第 $i$ 个参数的费雪重要性得分 $F_i$ 在旧任务结束、丢弃 $\mathcal{D}_A$ 之前计算并固化保存：

$$
F_i = \frac{1}{|\mathcal{D}_A|} \sum_{(x, y) \in \mathcal{D}_A} \left( \frac{\partial \log p_\theta(y \mid x)}{\partial \theta_i} \Bigg|_{\theta = \theta_A^*} \right)^2 \ge 0
$$

**公式每一项的计算图物理意义**：
- $\theta_{A,i}^*$：旧任务训练完成时第 $i$ 个参数的锚点数值；
- $F_i$：旧任务对数似然对参数 $\theta_i$ 偏导数的平方均值，度量**旧任务输出分布对 $\theta_i$ 微小扰动的敏感度（局部曲率）**。若 $F_i$ 很大，微改 $\theta_i$ 就会令任务 A 损失剧增，二次惩罚项相当于挂上刚度为 $\lambda F_i$ 的硬弹簧把 $\theta_i$ 钉死在 $\theta_{A,i}^*$ 附近；若 $F_i \approx 0$，说明 $\theta_i$ 对旧任务属于冗余平坦方向，新任务 B 可以自由修改它学习新特征；
- $\lambda > 0$：稳定性-可塑性折中系数。

**同族演进与 MCU 隐藏内存代价**：
- **SI（Synaptic Intelligence）**[2] 省去了任务结束时单独扫一遍数据算 Fisher 的步骤，改为在训练路径上在线积分参数改动对损失下降的贡献 $\int g_i(\theta(t)) \dot{\theta}_i(t) dt$；**MAS（Memory Aware Synapses）**[3] 改算模型输出向量平方范数对权重的梯度 $\big|\frac{\partial \|f_\theta(x)\|_2^2}{\partial \theta_i}\big|$，**无需真实类别标签即可在现场无标注传感器流上评估参数重要性**。
- **容易被忽视的存储膨胀陷阱**：EWC 虽不存样本，但每记忆一个旧任务都必须常驻一份 $d$ 维锚点 $\theta_A^*$ 与一份 $d$ 维重要性 $F$。即便采用 **Online EWC**（滑动融合历史费雪矩阵 $\tilde{F}^{(t)} = \gamma \tilde{F}^{(t-1)} + F^{(t)}$，只保留最近锚点），也必须在内存中**额外常驻 $2d$ 个参数量级的状态**（相当于模型体积原地膨胀 $+200\%$）！更重要的是，在**类增量学习（Class-Incremental Learning，推理时不知道当前样本来自春季还是冬季任务）**下，纯正则化方法无法同时校准新旧类别分类头之间的激活尺度偏置，准确率显著落后于微型回放方案[5, 6]。

### 2.2 结构隔离路线：PackNet 与正交低秩子空间（O-LoRA）

- **PackNet**（Mallya & Lazebnik, CVPR 2018）[4]：任务 A 训完后剪枝掉 $50\%\sim 75\%$ 不重要权重，将保留权重永久硬冻结（附带 1-bit/2-bit 任务掩码），只用被剪空的空闲槽位训练任务 B。优点是**对已知任务 ID 的旧任务严格零遗忘**；死穴是推理时必须知道当前任务 ID 以切换掩码，且经历 $4\sim 6$ 次增量后网络剩余容量即告枯竭。
- **O-LoRA**（Wang et al., EMNLP Findings 2023）[12] 与 **L2P / DualPrompt**[7, 8]：面向边缘预训练 Transformer 基座，冻结共享主干，为每个新工况分配一组极小的专属 LoRA 低秩矩阵 $(B_t, A_t)$ 并施加正交子空间约束 $A_t A_{t'}^\top = 0 \; (t' < t)$，使新任务梯度严格落在旧任务特征零空间内，仅以 $< 1\%$ 额外参数开销隔离遗忘。

### 2.3 经验回放路线：储层采样（ER）、暗知识蒸馏（DER++）与隐特征回放（Latent Replay）

在类增量现场实测中，**保留极小容量的历史代表性缓冲并与新数据混合训练**，依然是抗遗忘性价比最高的主力基线[5, 6]：

1. **储层采样经验回放（ER + Reservoir Sampling）**：维护固定槽位数为 $M$ 的环形缓冲区 $\mathcal{M}$。当数据流第 $n$ 条样本到达时（$n > M$），以概率 $M / n$ 随机替换缓冲中某一条旧样本，无需预知数据流总长度即可严格保证流过的所有历史样本以等概率 $M / n$ 留在缓冲内。
2. **DER++（Dark Experience Replay, Buzzega et al., NeurIPS 2020）**[5]：存入缓冲的不仅是旧样本 $(x', y')$，还一并存下它当年被模型预测出的**未归一化软输出向量（Logits $z' = f_{\theta_{\text{old}}}(x') \in \mathbb{R}^C$）**。新步更新时同时匹配当前流样本交叉熵、回放样本软 Logits 欧氏距离与回放硬标签交叉熵：

$$
\mathcal{L}_{\text{DER++}}(\theta) = \mathcal{L}_{\text{CE}}\big(f_\theta(x_t), y_t\big) + \alpha \big\|f_\theta(x') - z'\big\|_2^2 + \beta \mathcal{L}_{\text{CE}}\big(f_\theta(x''), y''\big)
$$

保留软 Logits $z'$ 把旧模型学到的类间相似性几何结构（暗知识）一并锚定，在小缓冲下显著优于纯硬标签回放。
3. **隐空间特征回放（Latent Replay, Pellegrini et al., IROS 2020）**[9]：针对 MCU 装不下高分辨率原图的痛点，结合 [设备端在线训练](on-device-training.md) 的浅层冻结策略——**前 $k$ 层主干 $g_{\text{frozen}}$ 永久冻结，回放缓冲区根本不存原始图像或长时序波形，只存第 $k$ 层吐出的低维压缩特征向量 $h = g_{\text{frozen}}(x)$（还可量化为 INT8）**！不仅缓冲体积骤降两个数量级，回放混训时还跳过了前 $k$ 层全部前向与反向计算。

---

## 3. 一步不跳手算账本：STM32H7（$1\text{ MB}$ SRAM）上三种持续学习方案的内存对决

**现场算例设定**：在一颗高端工业微控制器 **STM32H743**（片上 **$1,024\text{ KB}$ SRAM**，$2\text{ MB}$ Flash）上部署轻量视觉缺陷分类器 MobileNetV2-0.5（共 10 个缺陷类，总参数量 $d = 7.0 \times 10^5$，INT8 冻结推理权重 $700\text{ KB}$ 驻留 Flash；仅解冻末段分类块与最后一层倒残差共 $d_{\text{train}} = 1.2 \times 10^5$ 个参数用于增量学习，FP16 权重占 $240\text{ KB}$）。相机输入为 $128 \times 128 \times 3$ RGB 图像，要求跨越 5 个产线批次持续记住 **$M = 200$ 个**历史代表样本：

1. **方案一：原始图像回放缓冲（Raw Image DER++）**
   - 单张 $128 \times 128 \times 3$ UINT8 原图体积 $= 49,152\text{ Bytes} = 48.0\text{ KB}$，外加 10 类 FP16 Logits（$20\text{ B}$）与标签（$1\text{ B}$）；
   - 存 $M = 200$ 张原图所需缓冲内存：

$$
M_{\text{raw\_buf}} = 200 \times 49,173\text{ Bytes} = \mathbf{9,834,600\text{ Bytes}} \approx \mathbf{9.38\text{ MB}} \gg 1,024\text{ KB}
$$

**超标 $9.4\times$，在无外扩 SDRAM 的单芯片 MCU 上彻底不可行**，且在车间本地明文持久化 200 张现场原图存在严重隐私与商业泄密风险。

2. **方案二：末段可训层 Online EWC（零回放缓冲）**
   - 无需任何样本缓冲（$0\text{ KB}$），但需为 $d_{\text{train}} = 1.2 \times 10^5$ 个可训参数在 SRAM/Flash 中额外保存旧最优锚点 $\theta^*$（FP16，$240\text{ KB}$）与滑动费雪对角向量 $\tilde{F}$（FP16，$240\text{ KB}$）：

$$
M_{\text{ewc\_state}} = 2 \times 1.2 \times 10^5 \times 2\text{ Bytes} = \mathbf{480,000\text{ Bytes}} \approx \mathbf{468.8\text{ KB}}
$$

加上可训层自身权重、梯度与末段激活（约 $320\text{ KB}$），总占用约 **$789\text{ KB} < 1,024\text{ KB}$**，勉强塞进 STM32H7；**但一旦遇到类增量场景（新增第 7、第 8 种缺陷类且推理无任务 ID），新旧分类头缺乏同批数据对比校准，旧缺陷漏报率依然明显升高**。

3. **方案三：隐特征量化回放（INT8 Latent Replay + DER++）**[9]
   - 冻结前段所有卷积层，仅在全局平均池化后的瓶颈层截取 **$160$ 维特征向量** $h \in \mathbb{R}^{160}$，量化为 INT8（$160\text{ Bytes}$ + $4\text{ Bytes}$ FP32 缩放因子），连同 10 类 FP16 软 Logits（$20\text{ Bytes}$）与标签（$1\text{ Byte}$），**单条历史记忆仅占 $185\text{ Bytes}$**！
   - 存满 $M = 200$ 条跨批次历史记忆的缓冲区总大小：

$$
M_{\text{latent\_buf}} = 200 \times 185\text{ Bytes} = \mathbf{37,000\text{ Bytes}} \approx \mathbf{36.1\text{ KB}}
$$

相比原图回放（$9.38\text{ MB}$）**内存暴降 $266\times$**，相比 Online EWC 状态（$468.8\text{ KB}$）还省 **$13\times$**！连同末段可训权重与小批量（$B=8$）全连接反传激活，**总 SRAM 占用不到 $380\text{ KB}$**，同时保留了 DER++ 在类增量场景下的跨类分类头校准能力，且不可逆的池化特征天然剥离了原始背景画面隐私！

---

## 4. 无任务边界现场：概念漂移检测闭环与失效边界

实验室持续学习基准（如 Split-CIFAR-100）会人工告诉算法“现在任务 1 结束、任务 2 开始”；真实 IoT 传感流没有任务切换铃声，分布漂移往往是昼夜温差、刀具磨损引起的**无边界渐进或突发概念漂移（Concept Drift）**[10]（流式更新与能耗账本详见 [IoT 数据流的端侧边缘学习](on-device-edge-learning-iot-streams.md)）。

工程部署必须构建**“监控 $\to$ 触发 $\to$ 沙箱微调 $\to$ 回归门禁”**四步安全闭环：

1. **平时只读推理 + 轻量漂移哨兵**：99% 平稳运行期冻结全部参数，仅用几十字节状态的 **ADWIN**[11] 或 **Page-Hinkley** 统计检验监控模型预测置信度熵 $-\sum_c p_c \log p_c$ 或瓶颈特征马氏距离；
2. **确认漂移且拿到可信监督才唤醒更新**：检出统计显著偏移后，将高不确定性关键帧缓存并请求质检员/云端大模型做少量高置信标注（主动学习），拒绝盲目吞入全量未校验伪标签；
3. **保留验证集防退化回滚（Regression Gate）**：微调后的候选权重 $\theta_{\text{cand}}$ 上线前，必须在本地固化的黄金验收微集（Golden Holdout Set，如各核心故障类精选 10 条隐特征，仅占几 KB）上跑一次前向校验——**一旦旧核心故障召回率跌破红线，立即丢弃 $\theta_{\text{cand}}$ 回滚至上一稳定检查点**。

### 三大真实失效边界

1. **隐特征回放的“主干解冻失效死穴”（Representation Drift）**：Latent Replay 之所以只需 $36\text{ KB}$，全靠冻结了前段特征提取器 $g_{\text{frozen}}$。一旦新工况底层信号形态变化极大（例如更换了镜头焦距或采样频段），迫使你不得不解冻微调前段卷积层 $g_{\text{new}}$，缓冲区里存的所有旧特征 $h = g_{\text{old}}(x')$ 与新主干空间瞬间错位作废，强行混训会直接破坏分类器！
2. **类别不平衡下的储层缓冲洗刷**：标准均匀储层采样按到达频率等概率留存样本。如果产线 $99.9\%$ 的样本都是“正常件”，故障件仅占 $0.1\%$，跑几天后 $M=200$ 的缓冲区会被清一色“正常件”占满！**工程上必须改用类别均衡储层采样（Class-Balanced Reservoir / CBRS）**，为每个已见类别独立配额保底槽位（如 10 类各锁定 20 个槽位）。
3. **传感器硬件故障伪装成概念漂移**：热电偶断路跳零、镜头糊上油污都会触发 ADWIN 剧烈报警；若不先过物理量程与信噪比自检（Plausibility Check）就启动持续学习，模型会把“断线白噪声”当成新工况学进去，彻底摧毁正常判别力。

## 参考文献

[1] J. Kirkpatrick et al., "Overcoming catastrophic forgetting in neural networks," *Proceedings of the National Academy of Sciences (PNAS)*, vol. 114, no. 13, pp. 3521–3526, 2017.

[2] F. Zenke, B. Poole, and S. Ganguli, "Continual Learning Through Synaptic Intelligence," in *Proc. 34th Int. Conf. Machine Learning (ICML)*, PMLR, vol. 70, pp. 3987–3995, 2017.

[3] R. Aljundi, F. Babiloni, M. Elhoseiny, M. Rohrbach, and T. Tuytelaars, "Memory Aware Synapses: Learning what (not) to forget," in *Proc. European Conf. Computer Vision (ECCV)*, pp. 139–154, 2018.

[4] A. Mallya and S. Lazebnik, "PackNet: Adding Multiple Tasks to a Single Network by Iterative Pruning," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, pp. 7765–7773, 2018.

[5] P. Buzzega, M. Boschini, A. Porrello, D. Abati, and S. Calderara, "Dark Experience for General Continual Learning: a Strong, Simple Baseline," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 33, pp. 15920–15930, 2020.

[6] A. Prabhu, P. H. S. Torr, and P. K. Dokania, "GDumb: A Simple Approach that Questions Our Progress in Continual Learning," in *Proc. European Conf. Computer Vision (ECCV)*, pp. 524–540, 2020.

[7] Z. Wang et al., "Learning to Prompt for Continual Learning," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, pp. 139–149, 2022.

[8] Z. Wang et al., "DualPrompt: Complementary Prompting for Rehearsal-free Continual Learning," in *Proc. European Conf. Computer Vision (ECCV)*, pp. 631–648, 2022.

[9] L. Pellegrini, G. Graffieti, V. Lomonaco, and D. Maltoni, "Latent Replay for Real-Time Continual Learning," in *Proc. IEEE/RSJ Int. Conf. Intelligent Robots and Systems (IROS)*, pp. 10203–10209, 2020.

[10] J. Gama, I. Žliobaitė, A. Bifet, M. Pechenizkiy, and A. Bouchachia, "A Survey on Concept Drift Adaptation," *ACM Computing Surveys*, vol. 46, no. 4, Art. 44, pp. 1–37, 2014.

[11] A. Bifet and R. Gavaldà, "Learning from Time-Changing Data with Adaptive Windowing," in *Proc. SIAM Int. Conf. Data Mining (SDM)*, pp. 443–448, 2007.

[12] X. Wang et al., "Orthogonal Subspace Learning for Language Model Continual Learning," in *Findings of the Association for Computational Linguistics: EMNLP 2023*, pp. 10658–10671, 2023.

[13] J. Dong, L. Wang, Z. Fang, G. Sun, S. Xu, X. Wang, and Q. Zhu, "Federated Class-Incremental Learning," in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, pp. 10164–10173, 2022.

[14] G. I. Parisi, R. Kemker, J. L. Part, C. Kanan, and S. Wermter, "Continual lifelong learning with neural networks: A review," *Neural Networks*, vol. 113, pp. 54–71, 2019.
