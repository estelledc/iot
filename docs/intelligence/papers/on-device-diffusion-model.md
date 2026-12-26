---
schema_version: '1.0'
id: on-device-diffusion-model
title: 端侧 Diffusion Model 部署
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 24
prerequisites:
  - model-compression-edge
  - knowledge-distillation-edge
  - edge-gan-generation
tags:
- 扩散模型
- DDPM
- DDIM
- LCM
- Stable Diffusion
- 端侧推理
- 量化
---
# 端侧 Diffusion Model 部署

扩散模型（Diffusion Models）在图像生成、低光照监控画质增强、工业表面缺陷样本合成及机器人视觉策略生成（Diffusion Policy）上全面取代了早期生成模型。但与“一次前向即出结果”的视觉识别网络不同，标准扩散模型需要在包含数亿至数十亿参数的 U-Net 或 Diffusion Transformer（DiT）上**串行迭代几十乃至上千个去噪时间步**。把云端原版模型直接塞进手机 SoC 或边缘智能盒，不仅几十 TFLOPs 的累计运算会把出图延迟拖到半分钟以上、导致芯片过热降频，最后一步高分辨率解码的瞬时激活张量更会直接撑爆移动端进程内存上限。端侧扩散部署的核心工程公式是：**潜在空间压缩 $\times$ 步数与引导联合蒸馏 $\times$ 时间步感知低比特激活量化 $\times$ 分阶段内存卸载**。

---

## 1 算力与峰值显存硬账本：跑一张 512×512 图到底吃多少 TFLOPs 与内存？

### 1.1 为什么端侧扩散必须在潜在空间（Latent Space）运行？

在原始像素空间直接运行 DDPM（Ho et al., NeurIPS 2020 [1]）处理 $512 \times 512 \times 3$ 图像（$786{,}432$ 个浮点维），浅层空间网格高达 $262{,}144$ 个像素，仅一层全局自注意力的 $Q K^\top$ 矩阵就含 $(2.62 \times 10^5)^2 \approx 6.87 \times 10^{10}$ 个元素，端侧根本无法驻留。

潜在扩散模型（Latent Diffusion Model, LDM / Stable Diffusion，Rombach et al., CVPR 2022 [4]）先用预训练变分自编码器（VAE）将图像空间长宽各下采样 $f = 8$ 倍，把加噪与迭代去噪过程全部搬进紧凑的潜在张量 $z_t \in \mathbb{R}^{1 \times 4 \times 64 \times 64}$（仅 $16{,}384$ 维，**张量元素数压缩 $48\times$，自注意力最高分辨率序列长从 $262{,}144$ 降至 $4{,}096$，平方项开销骤降 $4{,}096\times$**！）：

$$z_t = \sqrt{\bar{\alpha}_t}\,z_0 + \sqrt{1 - \bar{\alpha}_t}\,\epsilon, \qquad \epsilon \sim \mathcal{N}(\mathbf{0}, \mathbf{I}), \qquad \bar{\alpha}_t = \prod_{s=1}^{t}(1 - \beta_s)$$

去噪迭代全部在 $64 \times 64$ 潜空间内完成后，仅在最后执行**唯一一次** VAE Decoder 前向传播还原出 $512 \times 512 \times 3$ 像素图像。

### 1.2 最小手算算例：Stable Diffusion v1.5 在移动端 NPU 上的 TFLOPs、带宽与显存峰值分解

即便搬进了潜在空间，未经深度改造的 **Stable Diffusion v1.5** 在旗舰手机（如搭载骁龙 8 Gen 2/3 或 Apple A17 Pro，LPDDR5X 内存带宽约 $50\text{--}68\text{ GB/s}$，移动应用单进程安全可用内存上限通常为 $3.0\text{--}4.0\text{ GB}$）上依然是一头算力巨兽。我们逐模块算清其 **FP16 基准账本**：

1. **三大子模块参数量与静态 FP16 权重内存（每参数 $2\text{ B}$）**：
    - 文本编码器（CLIP ViT-L/14）：$123.1\text{ M}$ 参数 $\to$ **$246.2\text{ MB}$**（仅在首步前运行 $1$ 次）；
    - 去噪骨干（U-Net 2D Conditional）：$859.5\text{ M}$ 参数 $\to$ **$1{,}719.0\text{ MB} \approx 1.72\text{ GB}$**（循环迭代 $S$ 步）；
    - 图像解码器（VAE Decoder）：$49.5\text{ M}$ 参数 $\to$ **$99.0\text{ MB}$**（仅在末步后运行 $1$ 次）。
    - **静态权重合计**：$1{,}032.1\text{ M}$ 参数，常驻内存需 **$2.06\text{ GB}$**。

2. **单步与 50 步总 TFLOPs 及内存带宽流量（注意 CFG 翻倍效应！）**：
    - U-Net 在 $[1, 4, 64, 64]$ 输入下的单次前向计算量约为 **$339\text{ GMACs} = 0.678\text{ TFLOPs}$**（对比同级架构 DiT-XL/2，Peebles & Xie, ICCV 2023 [11]：参数 $675\text{ M}$，在 $512 \times 512$ 潜空间 Patch size=2 下单次前向为 $524.6\text{ GFLOPs} \approx 0.525\text{ TFLOPs}$）。
    - **无分类器引导（Classifier-Free Guidance, CFG）算力翻倍**：为了保证生成图像贴合条件提示 $c$，每一步去噪必须同时计算无条件噪声预测 $\epsilon_\theta(z_t, \varnothing, t)$ 与条件噪声预测 $\epsilon_\theta(z_t, c, t)$ 并外推：

        $$\tilde{\epsilon}_\theta(z_t, c, t) = \epsilon_\theta(z_t, \varnothing, t) + w_{\text{cfg}}\!\left(\epsilon_\theta(z_t, c, t) - \epsilon_\theta(z_t, \varnothing, t)\right)$$

        这迫使 U-Net 每一步都以有效 `Batch = 2` 运行两次前向！因此**单步真实计算量为 $2 \times 0.678 = \mathbf{1.356\text{ TFLOPs}}$**。
    - **50 步 DDIM 总运算量与访存账本**：
    - 50 步 U-Net 累计计算量：$50 \times 1.356 = \mathbf{67.80\text{ TFLOPs}}$；加上末步 1 次 VAE Decoder（上采样至 $512 \times 512$ 高分辨率卷积，单次高达 **$1.26\text{ TFLOPs}$**），**生一张图总运算量达 $\mathbf{69.06\text{ TFLOPs}}$**！
    - 50 步权重读取总流量（若片上缓存装不下 $1.72\text{ GB}$ 权重，每步重读一次）：$50 \times 1.72\text{ GB} = \mathbf{86.0\text{ GB}}$ DRAM 搬运。
    - 在一块持续非降频有效算力约 $8\text{ TFLOPS}$（FP16）的移动端 GPU/NPU 上，仅纯算力耗时下界就达 $69.06 / 8 \approx \mathbf{8.6\text{ s}}$，算上算子调度与访存阻塞实测耗时 **$15\text{--}25\text{ s}$**。

3. **端侧 OOM 真正的隐形刺客：不是 U-Net，而是最后一步 VAE Decoder 峰值激活！**
    很多工程师熬过了 50 步 U-Net，却在第 51 步调 `vae.decode(z_0)` 瞬间闪退。手算一下原因：
    - U-Net 在 $64 \times 64$ 层（序列长 $N = 4{,}096$，8 头，Batch=2）若未启用分块 FlashAttention，显式实例化注意力矩阵 $A \in \mathbb{R}^{2 \times 8 \times 4096 \times 4096}$ 占 $2 \times 8 \times 4{,}096^2 \times 2\text{ B} = \mathbf{536.9\text{ MB}}$；启用 FlashAttention/切片后可压至 $<150\text{ MB}$。
    - 但 **VAE Decoder** 末段需要将特征图上采样回全尺寸 $512 \times 512$ 且通道数保持 $256\text{--}512$！仅**单张** $[1, 512, 512, 512]$ FP16 特征图就占 $512 \times 512 \times 512 \times 2\text{ B} = \mathbf{268.4\text{ MB}}$；一个包含 `GroupNorm + SiLU + Conv3x3` 残差块的执行步必须同时在内存驻留输入、均值方差归一化中间张量、卷积输出与残差分支共 $4\text{--}5$ 份拷贝，**瞬时激活内存飙升至 $1.1\text{--}1.4\text{ GB}$**！若此时 $1.72\text{ GB}$ 的 U-Net 和 $0.25\text{ GB}$ 的 CLIP 还没从内存中卸载，$2.06 + 1.35 = \mathbf{3.41\text{ GB}}$ 直接撞死移动 OS 的后台杀进程红线！

---

## 2 端侧加速第一支柱：少步 ODE 求解、引导蒸馏与一致性模型

既然总耗时与迭代步数 $S$ 严格成正比，砍步数是收益最大的第一杠杆：

| 加速代际与代表算法 | 采样步数 $S$ | 是否仍需双倍 CFG 前向 | $512\times 512$ 总运算量（以 SD1.5 U-Net 计） | 核心数学机制 |
| :--- | :--- | :--- | :--- | :--- |
| **DDPM** [1] | $1{,}000$ | 是（$2\times$） | $\sim 1{,}357\text{ TFLOPs}$ | 随机马尔可夫链逐步逆扩散，端侧完全不可行 |
| **DDIM [2] / DPM-Solver [7]** | $15\text{--}25$ | 是（$2\times$） | $21.6\text{--}35.2\text{ TFLOPs}$ | 将逆扩散改写为确定性概率流常微分方程（Probability Flow ODE），用高阶指数积分器大步长跳步，**免重训直接换调度器** |
| **渐进+引导蒸馏（SnapFusion）** [5][12] | **$8$** | **否（蒸馏合二为一，$1\times$）** | **$<4.0\text{ TFLOPs}$**（叠加精简 U-Net） | 第一步**CFG 蒸馏**让学生单次前向直接拟合教师带 $w_{\text{cfg}}$ 的双次组合输出（立省 $50\%$ 算力！）；第二步每次让学生 $1$ 步拟合教师 $2$ 步 ODE 轨迹（$32\to 16\to 8$） |
| **潜在一致性模型（LCM / LCM-LoRA）** [3] | **$2\text{--}4$** | **否（内置引导 $w$，$1\times$）** | **$2.6\text{--}4.0\text{ TFLOPs}$** | 强制同一 PF-ODE 轨迹上任意相邻时间点直接映射到同一干净潜起点：$f_\theta(z_{t_{n+1}}, w, c, t_{n+1}) \approx f_{\theta^-}(\hat{z}_{t_n}^\Psi, w, c, t_n)$，较 50 步基线**削减算力逾 $20\times$** |
| **对抗扩散蒸馏（ADD / SD-Turbo）** [10] | **$1\text{--}4$** | **否（$1\times$）** | **$1.9\text{--}4.0\text{ TFLOPs}$** | 联合教师分数蒸馏损失与预训练视觉判别器对抗损失，消除 1–2 步采样下的高频模糊感 |

**标杆落地验证 — SnapFusion（Li et al., NeurIPS 2023 [5]）**：高通团队没有盲目堆步数压缩，而是先在骁龙 NPU 上逐块实测延迟敏感度，通过架构演化切掉了 U-Net 高分辨率 $64 \times 64$ 层极其耗时的跨注意力块（Cross-Attention），同时把 VAE Decoder 知识蒸馏瘦身，再结合带 CFG 正则的 **8 步蒸馏**，首次在 **Snapdragon 8 Gen 2 手机 NPU 上以 $<2\text{ 秒}$** 完成端到端 $512 \times 512$ 文本生图，且 MS-COCO 零样本 FID 与 CLIP Score 均优于跑满 50 步的原版 SD v1.5！

此外，在不允许重新蒸馏权重的存量模型上，**DeepCache**（Ma et al., CVPR 2024 [6]）利用相邻去噪步 $t$ 与 $t-1$ 之间 U-Net 深层低分辨率主干语义特征变化极慢的物理规律，每间隔 $K$ 步（如 $K=3$）才完整跑一遍深层块，中间两步只跑极轻量的浅层上下采样头并直接复用缓存的跳跃连接特征图，免训练即可换取约 $2.3\times$ 实测加速。

---

## 3 端侧加速第二支柱：时间步感知低比特量化（PTQ4DM / Q-Diffusion）

把 $1.72\text{ GB}$ 的 FP16 U-Net 压入移动端 NPU 高速运行的 **W8A8**（权重 8-bit、激活 8-bit，权重体积降至 $860\text{ MB}$）或 **W4A8**（权重体积降至 **$430\text{ MB}$**），是吃满移动端整数张量核（如 Qualcomm Hexagon HTP INT8 单元）的必经之路。但**直接拿普通图像分类 CNN 的校准代码去量化扩散模型，生成的图像会直接变成纯色噪点**！原因有两处独特物理分布陷阱（Shang et al., CVPR 2023 PTQ4DM [9]; Li et al., ICCV 2023 Q-Diffusion [13]）：

1. **激活值域随时间步 $t$ 发生剧烈漂移（Temporal Activation Drift）**：
    在去噪起点 $t = T$，输入 $z_T \sim \mathcal{N}(0, I)$ 是宽方差高斯白噪声；随着 $t \to 0$，图像高频边缘成型，U-Net 各层激活分布的动态范围 $[x_{\min}^{(t)}, x_{\max}^{(t)}]$ 在不同时间步之间可相差数倍！如果只抽某几个时间步校准静态缩放因子 $s_a$，要么在早期步截断饱和，要么在末期精修步量化噪声方差 $s_a^2/12$ 过大抹平全部纹理细节，且**前一步的量化舍入误差会被下一步作为输入迭代累积放大**。
    - *解法*：校准集必须沿整条采样轨迹 $t \in \{t_1, \dots, t_S\}$ 按正态偏置或均匀跨步抽取各步真实激活分布，并通过块级重构误差最小化（BRECQ 类逐块微调缩放因子）对齐全轨迹输出；高要求场景采用**按时间步动态索引的激活缩放表 $s_a(t)$**（仅增加几 KB 查找表，零计算负担）。
2. **U-Net 解码端跳跃连接拼接（Shortcut Concatenation）的双峰尺度冲突**：
    U-Net 解码器每一层都要执行 `Concat(x_upsampled, x_skip)` 再送入下一层卷积。Q-Diffusion [13] 实测发现，来自深层上采样的 `x_upsampled` 与来自编码器浅层直传的 `x_skip` 动态范围严重不对称（常相差 $3\text{--}8$ 倍）！若对拼接后的整张特征图共用同一个激活缩放因子 $s_a$，窄范围那一半通道的有效位宽瞬间丢掉 2–3 bit。
    - *解法（Split Shortcut Quantization）*：在拼接前对两路分支各自用独立的 $(s_1, z_1)$ 与 $(s_2, z_2)$ 量化，或将对应的卷积核权重拆为前后两半分别吸收各自的缩放比例。借此 Q-Diffusion 在无需重新训练的 PTQ 条件下首次把 Stable Diffusion 稳定压至 **W4A8**，MS-COCO FID 劣化控制在 $<1.5$ 以内。

---

## 4 端侧内存编排与架构选型（U-Net vs DiT）

要在 $3\text{--}4\text{ GB}$ 内存红线的手机或物联网网关（如工业缺陷合成增强网关、安防超分边缘盒）上稳定不闪退，必须执行以下三条系统级内存工程策略：

1. **三阶段串行卸载（Sequential Offloading）**：CLIP 编码完提示词输出 $[1, 77, 768]$ 条件张量（仅 $118\text{ KB}$！）后，立即从 RAM 彻底卸载 $246\text{ MB}$ 的 CLIP；加载 $430\text{ MB}$（W4A8）的 U-Net 跑完 $4\text{--}8$ 步得到 $[1, 4, 64, 64]$ 潜变量（仅 $32\text{ KB}$！）后，**先释放 U-Net 激活池（甚至卸载 U-Net）再加载 VAE Decoder**。
2. **VAE 分块解码（Tiled VAE Decoding）**：针对第 1.2 节算出的 VAE $512 \times 512$ 激活内存刺客，将 $[1, 4, 64, 64]$ 潜变量切分为带重叠边框（Overlap Halo，如重叠 4 个潜像素以消除拼缝伪影）的 $4$ 个 $36 \times 36$ 小块逐块解码再羽化拼接，**将 VAE 解码期的峰值激活内存直接从 $>1.2\text{ GB}$ 砍到 $<350\text{ MB}$**！
3. **NPU 友好新趋势 — 从异构 U-Net 转向规整 DiT**（Peebles & Xie, ICCV 2023 [11]; Chen et al., 2024 [8]）：U-Net 混杂了多尺度卷积、`GroupNorm`、上下采样插值与跨注意力，算子形状千变万化，极难在专用 NPU 上写出一套通吃的融合核；而 DiT 全程保持固定空间 Token 数与同构的 `AdaLN-Zero + MHA + MLP` 矩阵乘结构，编译器只需极致优化一套分块 FlashAttention 与 W4A8 GEMM 核即可跑通全网，正在成为新一代端侧生成模型的首选骨干。

---

## 5 失效边界与工程代价

1. **极少步（1–2 步）蒸馏的高频细节坍塌与条件失真**：LCM 与 Turbo 类方法压到 $1\text{--}2$ 步时，虽然自然风景照人眼观感尚可，但在**强几何结构约束的物联网下游任务**（如工业 PCB 走线缺陷合成、低清车牌超分辨率复原）上极易出现文字笔画粘连、伪造不存在的裂纹纹理或忽略负面条件约束（因为 CFG 权重在蒸馏时已被写死进固定区间，失去运行期精细调节自由度）。工业数据增强与刑侦/安防超分严禁盲目用 1 步模型，应采用 $4\text{--}8$ 步确定性求解并拿真实下游检测器做闭环召回验收。
2. **持续生图引发的移动 SoC 热节流（Thermal Throttling）**：单次冷启动“1.8 秒出图”的基准演示极具迷惑性——端侧扩散每一张图都在满负荷压榨 NPU 与 LPDDR5 带宽（整板瞬时功耗冲上 $8\text{--}12\text{ W}$）。在无风扇手机或密闭防护外壳的室外网关上连续生成 $15\text{--}20$ 张图后，结温触碰温控墙，SoC 强制降频至 $40\%\text{--}50\%$ 算力，单图耗时往往从 $1.8\text{ s}$ 劣化至 $4.5\text{ s}$ 以上。批处理合成任务必须限制占空比或放在夜间外部负载低谷期带散热器运行。
3. **训练样本记忆效应打破“合成数据绝对隐私”迷思**：Carlini et al.（USENIX Security 2023 [14]）严格证明，扩散模型在训练样本规模较小或存在重复图像时，会**逐像素记忆并原样吐出训练集中的真实人脸、医疗影像或工厂私密图纸**！在边缘侧本地微调（如 LoRA 微调医疗/工业私有缺陷库）并向外共享“合成样本”前，必须做训练去重、评估近邻像素余弦相似度或施加差分隐私梯度裁剪，绝不能默认“因为是扩散生成的假图所以天然脱敏合规”。

---

## 参考文献

[1] J. Ho, A. Jain, and P. Abbeel, "Denoising Diffusion Probabilistic Models," in *Proc. NeurIPS*, vol. 33, 2020, pp. 6840–6851. arXiv:2006.11239.

[2] J. Song, C. Meng, and S. Ermon, "Denoising Diffusion Implicit Models," in *Proc. ICLR*, 2021. arXiv:2010.02502.

[3] S. Luo, Y. Tan, L. Huang, J. Li, and H. Zhao, "Latent Consistency Models: Synthesizing High-Resolution Images with Few-Step Inference," 2023. arXiv:2310.04378.

[4] R. Rombach, A. Blattmann, D. Lorenz, P. Esser, and B. Ommer, "High-Resolution Image Synthesis with Latent Diffusion Models," in *Proc. IEEE/CVF CVPR*, 2022, pp. 10684–10695. DOI: 10.1109/CVPR52688.2022.01042.

[5] Y. Li, H. Wang, Q. Jin, J. Hu, P. Chemerys, Y. Fu, Y. Wang, S. Tulyakov, and J. Ren, "SnapFusion: Text-to-Image Diffusion Model on Mobile Devices within Two Seconds," in *Proc. NeurIPS*, vol. 36, 2023, pp. 20662–20678. arXiv:2306.00980.

[6] X. Ma, G. Fang, and X. Wang, "DeepCache: Accelerating Diffusion Models for Free," in *Proc. IEEE/CVF CVPR*, 2024, pp. 15762–15772. arXiv:2312.00858.

[7] C. Lu, Y. Zhou, F. Bao, J. Chen, C. Li, and J. Zhu, "DPM-Solver: A Fast ODE Solver for Diffusion Probabilistic Model Sampling in Around 10 Steps," in *Proc. NeurIPS*, vol. 35, 2022, pp. 5775–5787. arXiv:2206.00927.

[8] Y.-H. Chen, R. Sarokin, J. Lee, J. Tang, C.-L. Chang, A. Kulik, and M. Grundmann, "Speed Is All You Need: On-Device Acceleration of Large Diffusion Models via GPU-Aware Optimizations," in *Proc. IEEE/CVF CVPR Workshops*, 2023, pp. 4651–4655. arXiv:2304.11267.

[9] Y. Shang, Z. Yuan, B. Xie, B. Wu, and Y. Yan, "Post-Training Quantization on Diffusion Models (PTQ4DM)," in *Proc. IEEE/CVF CVPR*, 2023, pp. 1972–1981. DOI: 10.1109/CVPR52729.2023.00196.

[10] A. Sauer, D. Lorenz, A. Blattmann, and R. Rombach, "Adversarial Diffusion Distillation," in *Proc. ECCV*, 2024, pp. 87–103. arXiv:2311.17042.

[11] W. Peebles and S. Xie, "Scalable Diffusion Models with Transformers (DiT)," in *Proc. IEEE/CVF ICCV*, 2023, pp. 4195–4205. DOI: 10.1109/ICCV51070.2023.00387.

[12] C. Meng, R. Rombach, R. Gao, D. Kingma, S. Ermon, J. Ho, and T. Salimans, "On Distillation of Guided Diffusion Models," in *Proc. IEEE/CVF CVPR*, 2023, pp. 14297–14306. DOI: 10.1109/CVPR52729.2023.01374.

[13] X. Li, Y. Liu, L. Lian, H. Yang, Z. Dong, D. Kang, S. Zhang, and K. Keutzer, "Q-Diffusion: Quantizing Diffusion Models," in *Proc. IEEE/CVF ICCV*, 2023, pp. 17535–17545. DOI: 10.1109/ICCV51070.2023.01608.

[14] N. Carlini, J. Hayes, M. Nasr, M. Jagielski, V. Sehwag, F. Tramèr, B. Balle, D. Ippolito, and E. Wallace, "Extracting Training Data from Diffusion Models," in *Proc. USENIX Security*, 2023, pp. 5253–5270. arXiv:2301.13188.
