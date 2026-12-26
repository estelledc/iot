---
schema_version: '1.0'
id: on-device-training
title: 设备端在线训练：让边缘模型持续进化
layer: 5
content_type: technical_analysis
difficulty: advanced
reading_time: 25
prerequisites:
  - continual-learning-edge
  - federated-learning-iot
  - model-compression-edge
tags:
- 设备端训练
- TinyTL
- LoRA
- QLoRA
- PockEngine
- 迁移学习
- PEFT
---
# 设备端在线训练：让边缘模型持续进化

## 1. 核心物理瓶颈：为什么推理只需百 KB，反向传播训练却撑爆数 MB ~ 数 GB？

很多工程师以为“只要把模型参数裁剪得足够小，能跑端侧推理（TinyML），就自然能跑端侧训练”。事实恰恰相反：一颗搭载 **$320\text{ KB}$ SRAM / $1\text{ MB}$ Flash** 的主流工业微控制器（如 STM32F746）可以流畅执行 INT8 MobileNet 级视觉推理[8]，但若直接在这颗芯片上对同一个小模型跑标准反向传播微调，**内存需求会瞬间暴涨 $20\times \sim 100\times$ 直接触发内存溢出（OOM）**[1, 2]。

要看穿这堵内存墙，必须直接写出第 $l$ 层神经网络（设预激活 $z_l = W_l a_{l-1} + b_l$，激活输出 $a_l = \sigma(z_l)$，其中权重 $W_l \in \mathbb{R}^{C_{\text{out}} \times C_{\text{in}}}$，偏置 $b_l \in \mathbb{R}^{C_{\text{out}}}$，输入特征图 $a_{l-1}$）的前向与反向链式求导公式：

$$
\frac{\partial \mathcal{L}}{\partial z_l} = \left( W_{l+1}^\top \frac{\partial \mathcal{L}}{\partial z_{l+1}} \right) \odot \sigma'(z_l)
$$

$$
\frac{\partial \mathcal{L}}{\partial W_l} = \frac{\partial \mathcal{L}}{\partial z_l} \, a_{l-1}^\top, \qquad \frac{\partial \mathcal{L}}{\partial b_l} = \frac{\partial \mathcal{L}}{\partial z_l}
$$

对比这三个式子，推理与训练在内存生命周期上的根本差异一目了然：

1. **纯前向推理（Inference）：激活内存用完即焚（$O(1)$ 层驻留）**
   前向算完 $a_l = \sigma(W_l a_{l-1} + b_l)$ 的那一刻，前一层输入特征图 $a_{l-1}$ 的历史使命彻底结束，其占用的 SRAM 地址可以**立即覆写复用**给第 $l+1$ 层输出 $a_{l+1}$（Ping-Pong 双缓冲）。因此推理峰值激活内存只等于**全网最宽的相邻两层特征图之和**：

$$
M_{\text{act, infer}} = \max_{l \in \{1 \dots L\}} \Big( \text{Bytes}(a_{l-1}) + \text{Bytes}(a_l) \Big)
$$

2. **更新卷积/全连接权重（Weight Fine-Tuning）：全网中间激活一个都不能丢（$O(L)$ 层累加）**
   观察权重梯度式 $\frac{\partial \mathcal{L}}{\partial W_l} = \frac{\partial \mathcal{L}}{\partial z_l} \, a_{l-1}^\top$！反向传播必须等前向一路算到最后第 $L$ 层损失 $\mathcal{L}$ 后，才能从第 $L$ 层倒着推回第 $1$ 层；而当倒推回第 $l$ 层求 $\frac{\partial \mathcal{L}}{\partial W_l}$ 时，**必须乘上前向阶段留下的输入特征图 $a_{l-1}$**（以及算 $\sigma'(z_l)$ 所需的激活状态，如 ReLU 的 1-bit 符号掩码）。这意味着从第 $1$ 层到第 $L$ 层的所有中间激活张量 $\{a_0, a_1, \dots, a_{L-1}\}$ 必须**同时钉死在 SRAM 里**，外加权重梯度与动量优化器状态（SGD+Momentum 需额外 $2\times$ 参数内存，Adam 需额外 $3\times$ 参数内存）：

$$
M_{\text{act, train}} = \sum_{l=0}^{L-1} \text{Bytes}(a_l) \gg M_{\text{act, infer}}
$$

3. **为什么“只调偏置 $b_l$（Bias-only）”能瞬间砍掉主干激活内存？**
   观察最右边的偏置梯度式 $\frac{\partial \mathcal{L}}{\partial b_l} = \frac{\partial \mathcal{L}}{\partial z_l}$：**求偏置 $b_l$ 的梯度根本不出现输入特征图 $a_{l-1}$**！只要冻结全部卷积权重 $W_l$，前向传播就不再需要为计算 $\frac{\partial \mathcal{L}}{\partial W_l}$ 保存高维浮点特征图 $a_{l-1}$（若激活函数为 ReLU，仅需保留每元素 $1\text{ bit}$ 的 $\mathbb{I}(z_l > 0)$ 导数掩码，体积仅为 FP32 激活的 $1/32$；若冻结的前缀层连偏置都不更，前缀更是彻底零反向图驻留）[1, 9]！这正是 **TinyTL**（Cai et al., NeurIPS 2020）[1] 题眼 **“Reduce Memory, Not Parameters”（省激活内存而非省参数量）** 的数学本质。

---

## 2. 一步不跳手算账本：把数 MB 反向传播激活压进 $< 256\text{ KB}$ MCU SRAM

以边缘视觉主力结构 **MobileNetV2 倒残差块（Inverted Residual Block）** 为例，亲手算清每一块 SRAM 到底花在哪里。

**算例硬件与网络设定**：目标芯片为 **STM32F746**（片上 **$320\text{ KB}$ SRAM**，扣除 RTOS 与相机 DMA 缓冲后留给深度学习引擎的硬上限为 **$256\text{ KB}$ SRAM**，片上只读/可擦写 Flash $1\text{ MB}$）[2]。输入分辨率 $128 \times 128 \times 3$，考察第 2 阶段一个标准倒残差块：输入特征图尺寸 $H \times W \times C_{\text{in}} = 64 \times 64 \times 24$，膨胀比 $t = 6$（内部经 $1 \times 1$ 逐点卷积膨胀到 $C_{\text{mid}} = 144$ 通道 $\to 3 \times 3$ 深度可分离卷积 $144$ 通道 $\to 1 \times 1$ 投影回 $24$ 通道）。

### 2.1 传统微调为什么必爆内存？

- **情况 A：标准小批量全量微调（FP32，Batch Size $B = 8$）**
  光在这**单个**倒残差块内部，为了反向更新 $3 \times 3$ 深度卷积与两个 $1 \times 1$ 卷积权重，就必须保留块入口激活（$64 \times 64 \times 24$）与两份膨胀后的高维中间激活（$64 \times 64 \times 144 \times 2$）：

$$
M_{\text{block, FP32}}(B=8) = 8 \times 64 \times 64 \times (24 + 144 + 144) \times 4\text{ Bytes} = \mathbf{40,894,464\text{ Bytes}} \approx \mathbf{39.0\text{ MB}}
$$

仅 1 个残差块就要 $39\text{ MB}$，整网 17 个块峰值内存突破 **$100\text{ MB}$**（Cai et al.[1] 实测 ProxylessNAS-Mobile 在 $B=8$ 全网微调峰值激活+参数内存逾 $50\text{ MB}\sim 100\text{ MB}$），超过 $256\text{ KB}$ MCU 预算 **$400\times$**！

- **情况 B：单样本 INT8 极限压缩（$B = 1$，每激活 $1\text{ Byte}$）仍做全层反传**
  把 Batch 降到极致的 $B = 1$ 且激活压成 INT8，仅这**单个**倒残差块需保留的三份特征图依然高达：

$$
M_{\text{block, INT8}}(B=1) = 1 \times 64 \times 64 \times (24 + 144 + 144) \times 1\text{ Byte} = \mathbf{1,277,952\text{ Bytes}} \approx \mathbf{1.22\text{ MB}} \gg 256\text{ KB}
$$

**哪怕只挑整个网络中这一个块做全权重反传，单块激活（$1.22\text{ MB}$）也已经把 $256\text{ KB}$ SRAM 撑爆了 $4.9\times$**！至于“只微调最后 1 层线性分类头（Last-Layer Only）”，虽然不用存前段激活（峰值内存可降到推理同级的 $< 200\text{ KB}$），但特征提取器完全锁死，在新域（如 Stanford Cars / 工业零件缺陷）上准确率相比全网微调暴跌 $15 \sim 30$ 个百分点[1]。

### 2.2 TinyTL（Lite-Residual）+ MCUNetV3（稀疏层更新）如何压进 $< 256\text{ KB}$？

1. **TinyTL 的 Lite-Residual 降维旁路（Cai et al., NeurIPS 2020）**[1]：
   - **彻底冻结倒残差主干**（不更新那两个 $144$ 通道的膨胀卷积权重，因此**无需保存那两份占 $92\%$ 体积的 $64 \times 64 \times 144$ 膨胀激活**！权重本身直接躺在只读 Flash 里执行，零占 SRAM）。
   - 为弥补 Bias-only 表达力不足，在主干旁并联一条**无通道膨胀（保持 $24$ 通道）且先做 $2 \times 2$ 平均池化降采样（分辨率缩为 $32 \times 32$）**的轻量残差旁路：

$$
y = \underbrace{F_{\text{frozen}}(x)}_{\text{主干权重锁在 Flash，不存中间激活}} + \text{Upsample}_{2\times 2}\Big( \text{GroupConv}_{3\times 3}\big(\text{AvgPool}_{2\times 2}(x)\big) \Big) + b
$$

   - 重算该块为训练 Lite-Residual 旁路所需保存的 INT8 激活（$B=1$，仅存降采样后的 $32 \times 32 \times 24$ 旁路输入与分组卷积激活）：

$$
M_{\text{lite, INT8}}(B=1) = 1 \times 32 \times 32 \times (24 + 24) \times 1\text{ Byte} = \mathbf{49,152\text{ Bytes}} = \mathbf{48.0\text{ KB}}
$$

从 $1.22\text{ MB}$ 直接砍到 **$48.0\text{ KB}$（单块激活缩减 $26\times$）**！在 Stanford Cars、Flowers、Aircraft、CUB 等跨领域迁移基准上（Cai et al., NeurIPS 2020, Table 2 & Fig. 4），TinyTL 保持与全网微调同档精度，将训练激活内存降低 **$6.5\times$**，结合预训练超网子结构适配最高降低 **$7.3\times \sim 12.9\times$**。

2. **MCUNetV3 三项协同突破 $256\text{ KB}$ 真机红线（Lin et al., NeurIPS 2022）**[2]：
   要把整网多层的累加激活、可训权重梯度与运行时全部塞进 $256\text{ KB}$ SRAM，Lin 等人进一步补齐了三块系统拼图：
   - **稀疏层与稀疏张量更新（Sparse Layer / Tensor Update）**：早期浅层空间分辨率大（激活极胖）但提取的是通用边缘纹理（微调收益极低）；而后段中深层分辨率已缩小到 $16\times 16$ 或 $8\times 8$（单层激活仅几 KB）且语义增益最高。通过离线贡献度演化剖析，**直接跳过前 $k$ 个浅层的所有反向传播（前段纯推理即释放）**，中后段也仅挑选高增益层的偏置与 $1/4 \sim 1/2$ 通道子张量更新！
   - **量化感知梯度缩放（Quantization-Aware Scaling, QAS）**：MCU 上必须全程以无 BN 的 INT8 量化图训练；由于 INT8 量化权重 $\tilde{W} = \text{round}(W / s_W)$ 与梯度的有效尺度失配（相差 $s_W^{-2}$），直接跑 SGD 极易震荡不收敛。QAS 在零浮点矩阵开销下按各张量缩放因子 $s_W^2$ 自动校准学习率，使 INT8 训练精度追平 FP32。
   - **编译期自动求导引擎（Tiny Training Engine, TTE）**：把 PyTorch 运行时消耗数百 MB 的动态 Autograd 图挪到**离线编译阶段**静态展开，对所有被冻结分支执行死代码消除（Dead-Code Elimination）与生命周期内存静态编排，最终在 **STM32F746 真机**上仅用 **$149\text{ KB}$ 峰值 SRAM（$< 256\text{ KB}$）** 完成了 Visual Wake Words 现场视觉在线训练（内存不到 PyTorch 的 $1/1000$）[2]。

---

## 3. 从 MCU 到边缘 GPU 的两级系统引擎：PockEngine 与 LoRA/QLoRA

当硬件从数百 KB SRAM 的 MCU 升级到配备 $1\text{ GB} \sim 16\text{ GB}$ 统一内存的树莓派、智能手机 SoC 或 NVIDIA Jetson 边缘盒时，训练主力转向编译优化引擎与大模型低秩微调：

### 3.1 PockEngine：编译期稀疏反向图优化

**PockEngine**（Zhu et al., ACM/IEEE MICRO 2023）[3] 将 TTE 的“编译期派生完整前向+反向+优化器静态图”推广至 ARM CPU、移动端 GPU/DSP 与 Jetson 边缘加速器：在编译期剪除稀疏更新中零梯度算子、融合反向卷积与转置布局算子。在树莓派上微调视觉模型比原生 TensorFlow 快最高 **$15\times$**，在 Jetson AGX Orin 上节省 **$5.6\times$** 反向传播内存，并支持在单台 Jetson AGX Orin 上以 **$550\text{ tokens/s}$（比 PyTorch 快 $7.9\times$）** 本地微调 LLaMA-v2-7B[3]。

### 3.2 边缘大模型微调（LoRA / QLoRA）的内存账本误区

在网关/边缘 GPU 上微调 Transformer / 时序基座模型时，**LoRA**（Hu et al., ICLR 2022）[4] 冻结预训练矩阵 $W_0 \in \mathbb{R}^{d \times k}$，仅注入并训练低秩分解旁路：

$$
W = W_0 + \Delta W = W_0 + \frac{\alpha}{r} B A, \qquad B \in \mathbb{R}^{d \times r}, \; A \in \mathbb{R}^{r \times k}, \; r \ll \min(d, k)
$$

例如 $d = k = 4096$、取秩 $r = 8$ 时，单层参数量从 $1.678 \times 10^7$ 骤降至 $2 \times 4096 \times 8 = 65,536$（**仅占原层的 $0.39\%$**）。但部署到边缘盒时千万不能算漏账：

- **LoRA 砍掉的是“优化器状态内存”，没砍掉“前向激活内存”**！
  以 7B 模型为例：全参数 FP16 微调需要 $14\text{ GB}$（权重）$+ 14\text{ GB}$（梯度）$+ 84\text{ GB}$（FP32 Adam 主权重与一二阶动量，每参数 $12\text{ B}$）$= \mathbf{112\text{ GB}}$ 静态显存；**QLoRA**（Dettmers et al., NeurIPS 2023）[5] 将冻结基座 $W_0$ 压为 **4-bit NormalFloat (NF4)**（仅占 $\approx 3.5\text{ GB}$），仅对约 $20\text{ M}$ 的 LoRA 参数维护 FP16 梯度与 Adam 状态（$< 300\text{ MB}$）。
- **然而**，因为 LoRA 挂在从第 1 层到第 32 层的所有注意力投影层上，反向传播依然要从顶层一路穿回第 1 层求 $\frac{\partial \mathcal{L}}{\partial A_l} = B_l^\top \frac{\partial \mathcal{L}}{\partial z_l} a_{l-1}^\top$，**每一层的中间激活 $a_{l-1}$ 依然必须保留**！长序列（如 $L_{\text{seq}} = 2048$）下仅激活就能吃掉 $6\text{ GB} \sim 10\text{ GB}$，撑爆 $8\text{ GB}$ Jetson Orin Nano。
- **边缘盒必配杠杆：梯度检查点（Gradient Checkpointing）**：前向时**只保留每个 Transformer 块入口的 1 份激活**，丢弃块内部所有注意力和 FFN 中间张量；反向退到该块时临时重算一次该块前向（多付出约 **$33\%$ 计算时间**），将激活显存从 $O(L)$ 压至 $O(1)$ 块级别，从而让 3B~7B 模型真正塞进 $8\text{ GB}\sim 16\text{ GB}$ 边缘设备，并可配合 **FedPETuning**[6] 仅上传几 MB 的 LoRA 权重参与跨网关联邦聚合。

| 目标硬件档位 | 可用 RAM / 显存 | 适配训练技术栈 | 主要内存节省来源 | 单步延迟量级 |
| --- | --- | --- | --- | --- |
| **超低功耗 MCU**（STM32F7 / H7） | $256\text{ KB} \sim 1\text{ MB}$ SRAM | MCUNetV3 (TTE + QAS + 稀疏后段层更新)[2] / TinyTL[1] | 编译期裁剪前段反向图 + INT8 无激活膨胀旁路 | 数十 ~ 数百 ms/样本 |
| **嵌入式 Linux SBC**（树莓派 4/5） | $2\text{ GB} \sim 8\text{ GB}$ DRAM | PockEngine[3] + Bias/Lite-Residual 或小 CNN 末段微调 | 编译期静态自动求导 + 稀疏通道反传 | 数十 ms/batch |
| **边缘 AI 盒**（Jetson Orin Nano/NX） | $8\text{ GB} \sim 16\text{ GB}$ 统一内存 | QLoRA (4-bit NF4 基座)[5] + Gradient Checkpointing / PockEngine | 砍掉 $99\%$ Adam 状态 + 重计算换块内激活 | 百 ms ~ 秒级/step |

---

## 4. 设备端在线训练的四大真实失效边界

1. **大跨域偏移下的浅层冻结失效**：无论是 TinyTL 的 Lite-Residual 还是 MCUNetV3 的“跳过浅层反传”，都建立在**预训练源域与现场传感器共享底层局部滤波特征**的前提之上。如果拿自然可见光图像（ImageNet）预训练的骨干直接部署到**工业超声相控阵 B 扫图、热成像或毫米波雷达距离-多普勒谱**上，连第一层 $3 \times 3$ 卷积核的频带响应都是错的，锁死前段浅层会导致精度天花板彻底卡死——此时必须先在云端/边缘服务器用目标模态无标签数据做一轮域自适应预训练（见 [自监督预训练在端侧的应用](self-supervised-pretraining-device.md)）。
2. **现场无可靠标签导致的自训坍塌（Confirmation Bias）**：实验室微调默认每条新样本都有干净真值标签 $y$；而真实部署现场若直接拿模型自己的高置信度伪标签（Pseudo-Label）在线微调，一旦传感器起雾或光照突变引发连续同向误判，伪标签会把错误决策迅速固化进权重，几百步内令模型彻底报废。现场无监督适应必须搭配置信度门控与保留验证集回滚机制（见 [边缘持续学习](continual-learning-edge.md)）。
3. **连续覆写引发灾难性遗忘**：只拿今天产线刚采的几十条样本更新可训旁路，会把上个月学到的历史罕见故障模式直接冲掉，必须与微型特征回放缓冲或正则约束联动。
4. **片上 Flash 擦写寿命（Wear-Out）与掉电损坏**：MCU 片上 NOR Flash 物理擦写寿命通常只有 **$10^4 \sim 10^5$ 次**！如果在每秒一次的在线更新中每次都把新权重刷回 Flash，**不到一天就会把 MCU Flash 物理写穿报废**。工程上可训权重与优化器状态必须全程驻留在 SRAM（或铁电存储器 FRAM）中迭代，仅在整轮训练收敛通过校验或掉电中断预警时采用双槽乒乓原子写（A/B Slot Atomic Commit）低频落盘。

## 参考文献

[1] H. Cai, C. Gan, L. Zhu, and S. Han, "TinyTL: Reduce Memory, Not Parameters for Efficient On-Device Learning," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 33, pp. 11285–11297, 2020.

[2] J. Lin, L. Zhu, W.-M. Chen, W.-C. Wang, C. Gan, and S. Han, "On-Device Training Under 256KB Memory," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, pp. 22941–22954, 2022.

[3] L. Zhu, L. Hu, J. Lin, W.-M. Chen, W.-C. Wang, C. Gan, and S. Han, "PockEngine: Sparse and Efficient Fine-tuning in a Pocket," in *Proc. 56th Annual IEEE/ACM Int. Symp. Microarchitecture (MICRO)*, pp. 1381–1394, 2023.

[4] E. J. Hu et al., "LoRA: Low-Rank Adaptation of Large Language Models," in *Proc. Int. Conf. Learning Representations (ICLR)*, 2022.

[5] T. Dettmers, A. Pagnoni, A. Holtzman, and L. Zettlemoyer, "QLoRA: Efficient Finetuning of Quantized LLMs," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 36, pp. 10088–10115, 2023.

[6] Z. Zhang, Y. Yang, Y. Dai, Q. Wang, Y. Yu, L. Qu, and Z. Xu, "FedPETuning: When Federated Learning Meets the Parameter-Efficient Tuning Methods of Pre-trained Language Models," in *Findings of the Association for Computational Linguistics (ACL Findings)*, pp. 9963–9977, 2023.

[7] R. Yi et al., "EdgeMoE: Fast On-Device Inference of MoE-based Large Language Models," *arXiv preprint arXiv:2308.14352*, 2023.

[8] J. Lin, W.-M. Chen, Y. Lin, J. Cohn, C. Gan, and S. Han, "MCUNet: Tiny Deep Learning on IoT Devices," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 33, pp. 11711–11722, 2020.

[9] E. Ben Zaken, Y. Goldberg, and S. Ravfogel, "BitFit: Simple Parameter-efficient Fine-tuning for Transformer-based Masked Language-models," in *Proc. 60th Annual Meeting of the Association for Computational Linguistics (ACL Short Papers)*, pp. 1–9, 2022.

[10] D. J. Beutel et al., "Flower: A Friendly Federated Learning Research Framework," *arXiv preprint arXiv:2007.14390*, 2020.
