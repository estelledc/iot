---
schema_version: '1.0'
id: aigc-edge-generation
title: AIGC 边缘生成
layer: 8
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites: UNKNOWN
tags:
- AIGC
- 边缘计算
- 扩散模型
- LLM
- 模型蒸馏
- 端侧推理
- 生成式AI
- IoT
---
# AIGC 边缘生成

在工业质检产线、无网车载座舱与本地隐私网关上部署生成式模型（扩散图像生成、自回归语言模型与端侧神经语音合成），直接撞上两道硬件墙：**迭代去噪的算力乘法墙**与**自回归解码的内存带宽墙**。标准潜在扩散模型（Latent Diffusion Model, LDM）生成一张 $512 \times 512$ 图像需要连续执行 $25\sim 50$ 步双路 UNet 前向推理，总计算量超过 $30\text{ TFLOPs}$；而 $3\text{B}\sim 8\text{B}$ 语言模型每吐出一个 token 都必须把全部权重从 LPDDR 内存搬进 NPU/GPU 寄存器，生成速率被 $50\sim 102\text{ GB/s}$ 的物理内存带宽死死锁住。更棘手的是，无风扇密封工业边缘盒的持续散热能力往往只有 $5\sim 15\text{ W}$，连续生成几十秒就会触发芯片动态调频降压（DVFS），推理时延翻倍。

要把 AIGC 真正塞进边缘 SoC（如 NVIDIA Jetson Orin NX、高通骁龙 8 Gen 3 / QCS8550），核心不是堆峰值 TOPS，而是通过**一致性轨迹蒸馏把数十步去噪折叠到 1–4 步**、通过**分块注意力与混合精度量化消掉峰值激活显存**，并在热预算与下游分布偏移边界内限定它的工程职责。

---

## 1. 扩散去噪与一致性蒸馏的数学机制

### 1.1 潜空间前向加噪与多步去噪代价

直接在像素空间 $x \in \mathbb{R}^{3 \times 512 \times 512}$（共 $786,432$ 维）上做扩散计算代价极高。Rombach 等提出的 LDM 先用预训练变分自编码器（VAE）编码器 $\mathcal{E}$ 将图像下采样 $8$ 倍压缩到潜空间张量 $z_0 = \mathcal{E}(x) \in \mathbb{R}^{4 \times 64 \times 64}$（仅 $16,384$ 维，空间序列长度缩减 $64$ 倍）[2]。

按照 Ho 等的去噪扩散概率模型（DDPM）[1]，前向过程按预设噪声调度 $\alpha_t \in (0, 1)$（累积乘积 $\bar{\alpha}_t = \prod_{s=1}^t \alpha_s$）向 $z_0$ 注入高斯噪声 $\epsilon \sim \mathcal{N}(0, I)$：

$$
q(z_t \mid z_0) = \mathcal{N}\!\left(z_t;\, \sqrt{\bar{\alpha}_t}\, z_0,\, (1 - \bar{\alpha}_t) I\right), \quad z_t = \sqrt{\bar{\alpha}_t}\, z_0 + \sqrt{1 - \bar{\alpha}_t}\, \epsilon
$$

反向生成过程从纯高斯噪声 $z_T \sim \mathcal{N}(0, I)$ 出发，训练参数为 $\theta$ 的噪声预测网络（通常为带交叉注意力的 UNet）$\epsilon_\theta(z_t, t, c)$ 拟合真实噪声 $\epsilon$，其中 $c \in \mathbb{R}^{77 \times d_c}$ 是文本或传感器工况条件嵌入向量。为了保证生成图像严格服从条件 $c$，推理阶段普遍采用无分类器引导（Classifier-Free Guidance, CFG），引导强度为 $\omega > 1$：

$$
\hat{\epsilon}_\theta(z_t, t, c) = \epsilon_\theta(z_t, t, \varnothing) + \omega \big(\epsilon_\theta(z_t, t, c) - \epsilon_\theta(z_t, t, \varnothing)\big)
$$

这里暴露出边缘侧无法承受的算力倍增因子：**每走一个去噪时间步，UNet 必须分别以有条件 $c$ 和空条件 $\varnothing$ 执行两次完整前向传播**。即便采用 DDIM 确定性采样器把步数从 $1000$ 步压到 $25$ 步，单张图像仍需调用 **$25 \times 2 = 50$ 次 UNet**，最后再执行 $1$ 次高分辨率 VAE 解码器 $\hat{x} = \mathcal{D}(z_0)$。

### 1.2 概率流 ODE 与潜在一致性蒸馏（LCM 1–4 步采样）

扩散过程可以等价改写为连续时间概率流常微分方程（Probability Flow ODE, PF-ODE）[4]：在确定性初值 $z_T$ 下，沿积分轨迹的每一点 $(z_t, t)$ 都唯一对应同一个干净潜变量起点 $z_0$。Song 等提出的一致性模型（Consistency Models）[4] 与 Luo 等扩展到潜空间的潜在一致性模型（Latent Consistency Models, LCM）[5] 直接学习一个从任意时刻一步跳回起点的映射函数 $f_\theta(z_t, \omega, c, t) \mapsto z_0$，强制轨迹上任意相邻两点 $t_{n+1} > t_n$ 输出严格一致：

$$
f_\theta(z_{t_{n+1}}, \omega, c, t_{n+1}) = f_{\theta^-}(\hat{z}_{t_n}^{\Psi}, \omega, c, t_n)
$$

式中每一项的物理与计算含义如下：

- $\hat{z}_{t_n}^{\Psi}$：由冻结的教师扩散模型在引导强度 $\omega$ 下，用 ODE 求解器 $\Psi$（如 DDIM）从 $z_{t_{n+1}}$ 向前单步积分得到的精确轨迹点；
- $f_{\theta^-}$：学生参数 $\theta$ 的指数移动平均（EMA）目标网络，用于稳定自举训练；
- 边界条件：$t = 0$ 时恒满足 $f_\theta(z_0, \omega, c, 0) = z_0$，工程上通过跳连参数化 $f_\theta(z, \omega, c, t) = c_{\text{skip}}(t)\, z + c_{\text{out}}(t)\, F_\theta(z, \omega, c, t)$ 硬编码实现（$c_{\text{skip}}(0)=1, c_{\text{out}}(0)=0$）。

```
传统 DDIM + CFG (25 步 = 50 次 UNet 评估):
z_T ─(2x UNet)─> z_{24} ─(2x UNet)─> ... ─(2x UNet)─> z_0 ─(VAE Decoder)─> x_0

LCM / SD-Turbo 蒸馏后 (4 步 = 4 次单路 UNet 评估，CFG 已内化至权重):
z_T ─(1x UNet)─> z_0^(1) ─(+噪)─> z_{t2} ─(1x UNet)─> ... ─> z_0^(4) ─(VAE)─> x_0
```

这一变换在端侧一次砍掉了两层开销：第一，引导系数 $\omega$ 在蒸馏时已被吸收进网络输入嵌入，推理时**不再需要计算空条件分支 $\epsilon_\theta(z_t, t, \varnothing)$**，单步计算量立减 $50\%$；第二，通过“预测 $\hat{z}_0 \to$ 重新加噪到下一离散时刻 $\tau_k \to$ 再预测 $\hat{z}_0$”的交替多步修正，仅需 **$2\sim 4$ 次单路 UNet 调用**（若结合 Sauer 等的对抗扩散蒸馏 ADD / SD-Turbo [6] 甚至可压至 $1$ 步），就把原本 $50$ 次 UNet 评估缩减了 **$12.5\sim 50$ 倍**。

---

## 2. 端侧 NPU/SoC 算力、显存与热降频账本

只看参数量极易误判边缘设备能否跑通生成模型。下面以工业视觉网关常用的 **NVIDIA Jetson Orin NX 16GB**（共享 16 GB LPDDR5 内存，带宽 $102.4\text{ GB/s}$，功耗墙 $15\sim 25\text{ W}$）与移动端旗舰 NPU（功耗墙 $5\sim 8\text{ W}$）为基准，逐项核算一张 $512 \times 512$ 图像生成的真实显存与时延账本。

### 2.1 权重体积与交叉/自注意力峰值激活显存手算

对比标准 **Stable Diffusion 1.5** 与结构剪枝蒸馏后的轻量模型 **BK-SDM-Tiny**（Kim 等通过移除冗余残差与注意力块并做特征蒸馏得到的轻量架构 [7]）：

1. **静态权重内存占用**
   - **SD 1.5 全套管线**：CLIP ViT-L/14 文本编码器（$123\text{M}$）+ UNet 主干（$860\text{M}$）+ VAE 解码器（$49.5\text{M}$），合计 $1.032\text{B}$ 参数。以 FP16（$2\text{ Bytes}$/参数）加载需 $1.032 \times 10^9 \times 2 \approx \mathbf{2.06\text{ GB}}$；对 UNet 做 W8A16（权重 INT8、激活 FP16）量化后，总权重降至 **$1.20\text{ GB}$**。
   - **BK-SDM-Tiny 管线**：UNet 压缩至 $323\text{M}$ 参数，配合 INT8 权重与按需卸载的文本编码器，常驻 UNet + VAE 权重仅需 **$323\text{ MB} + 99\text{ MB} = 422\text{ MB}$**。

2. **最容易撑爆端侧 SRAM/DRAM 的两处激活峰值**
   - **UNet 高分辨率层自注意力矩阵 $Q K^\top$**：在潜空间最高分辨率层 $64 \times 64$（通道数 $C = 320$，注意力头数 $H = 8$，单头维度 $d_h = 40$），空间展平后的 token 序列长度 $N = 64 \times 64 = 4096$。
     - **交叉注意力（图像查询文本，$M = 77$ 个文本 token）**：注意力分数张量形状为 $(1, 8, 4096, 77)$，元素数 $2,523,136$，FP16 仅占 **$5.05\text{ MB}$**——非常轻量。
     - **自注意力（图像查询图像，$N = 4096$）**：若未做算子融合，直接实例化注意力分数矩阵 $S = Q K^\top / \sqrt{d_h} \in \mathbb{R}^{1 \times 8 \times 4096 \times 4096}$，元素数为 $8 \times 16,777,216 = 134,217,728$。单张 FP16 分数矩阵占 $268.4\text{ MB}$，加上 Softmax 输出矩阵同占 $268.4\text{ MB}$，仅这一层瞬时内存峰值就高达 **$536.8\text{ MB}$**（若分辨率升至 $1024 \times 1024$，即 $N = 16384$，该项暴涨 $16$ 倍至 **$8.59\text{ GB}$**，直接触发 OOM！）。
     - **工程解法**：端侧推理引擎必须启用分块融合注意力（FlashAttention [8] 或 NPU 片上 SRAM Tiled Attention），按 $B_r = 128$ 分块在线更新局部 Softmax 统计量，避免把 $N \times N$ 矩阵写回主存，将该层注意力工作内存压到 **$<8\text{ MB}$**。
   - **VAE 解码器末端上采样特征图**：潜变量从 $64 \times 64$ 经 3 级上采样恢复到 $512 \times 512$ 时，末端卷积块特征图形状为 $(1, 128, 512, 512)$，单个 FP16 张量占 $128 \times 262,144 \times 2\text{ B} = \mathbf{67.1\text{ MB}}$；GroupNorm + SiLU + 残差分支同时存活 $6\sim 8$ 个中间缓冲区，峰值激活高达 **$450\sim 550\text{ MB}$**。在 $<4\text{ GB}$ 内存的网关上，必须启用 **Tiled VAE**（切成 $256 \times 256$ 带重叠块逐块解码拼接），把 VAE 激活峰值压至 $120\text{ MB}$ 以内。

### 2.2 端侧推理时延对比（扩散图像 vs 自回归 LLM vs 神经语音合成）

| 生成任务与模型配置 | 核心算力 / 访存瓶颈类型 | 单次请求计算量或搬运量 | Jetson Orin NX (25W) 实测级时延 | 手机/平板 SoC NPU (6W 瞬时) 时延 |
|---|---|---|---|---|
| SD 1.5 (DDIM 25 步 + CFG, FP16) | **计算受限**（50 次 UNet） | $50 \times 676\text{ GFLOPs} + 1.2\text{ TFLOPs (VAE)} \approx 35.0\text{ TFLOPs}$ | $3.5\sim 4.2\text{ s}$ | $12\sim 18\text{ s}$ |
| SD 1.5 + LCM (4 步无额外 CFG, W8A16) | **计算受限**（4 次 UNet + VAE） | $4 \times 676\text{ GFLOPs} + 1.2\text{ TFLOPs} \approx 3.9\text{ TFLOPs}$ | $380\sim 480\text{ ms}$ | $1.3\sim 2.0\text{ s}$ |
| BK-SDM-Tiny + LCM (4 步, W8A16) | **计算与 VAE 均衡** | $4 \times 220\text{ GFLOPs} + 1.2\text{ TFLOPs} \approx 2.1\text{ TFLOPs}$ | $190\sim 260\text{ ms}$ | $650\sim 950\text{ ms}$ |
| 端侧 3B LLM (INT4 权重量化解码) | **内存带宽受限**（每 token 读全量权重） | 权重体积 $1.5\text{ GB/token}$；Orin 有效带宽 $\approx 75\text{ GB/s}$ | $\approx 20\text{ ms/token}$ ($50\text{ tok/s}$) | $\approx 32\text{ ms/token}$ ($31\text{ tok/s}$) |
| 端侧非自回归 TTS (VITS / 流式声码器, INT8) | **轻量卷积/流匹配计算** | 合成 $3\text{ s}$ 语音约 $15\sim 35\text{ GFLOPs}$ | 首包 $<45\text{ ms}$ (RTF $\approx 0.03$) | 首包 $<80\text{ ms}$ (RTF $\approx 0.06$) |

!!! note "为什么端侧 LLM 解码只看带宽，而扩散生成主要看计算吞吐？"
    自回归 LLM 在 `batch=1` 逐 token 生成阶段，算术强度（Arithmetic Intensity）仅为 $\approx 2\text{ FLOPs/Byte}$（读入 $0.5\text{ Byte}$ 的 INT4 参数只做 1 次乘加），远低于现代 NPU $100+\text{ FLOPs/Byte}$ 的计算访存平衡点，因此速度上限近似等于 $\frac{\text{有效内存带宽}}{\text{量化权重总字节数}}$。相反，扩散 UNet 一次并行处理 $64 \times 64 = 4096$ 个空间位置，大特征图卷积与矩阵乘法的算术强度高达 $80\sim 200\text{ FLOPs/Byte}$，把张量核心喂满，时延直接由有效 MAC 吞吐率决定。

### 2.3 连续负载下的发热降频（Thermal Throttling）硬边界

端侧基准测试最大的陷阱是“冷机跑第一张图”。设无风扇铝壳工业网关的热阻为 $R_{\theta\text{JA}} = 2.8\,^\circ\text{C/W}$，车间环境温度 $T_{\text{amb}} = 40\,^\circ\text{C}$，SoC 结温保护阈值 $T_{j,\max} = 85\,^\circ\text{C}$。稳态下外壳能散出的最大持续功率仅为：

$$
P_{\text{steady}} = \frac{T_{j,\max} - T_{\text{amb}}}{R_{\theta\text{JA}}} = \frac{85 - 40}{2.8} \approx 16.1\text{ W}
$$

扣除基础系统、以太网 PHY、工业相机采集与 LPDDR5 刷新功耗（约 $6.5\text{ W}$）后，留给 NPU/GPU 的持续散热预算只有 **$9.6\text{ W}$**（被动散热手持终端更是只有 **$3.5\sim 5\text{ W}$**）。如果后台任务以 $22\text{ W}$ 满功耗不间断合成工业缺陷增强样本，芯片热容在 **$30\sim 50\text{ s}$** 内吸满，结温触顶触发固件热节流，NPU 频率被强制砍半，单图生成时延从 $380\text{ ms}$ 劣化到 **$850\text{ ms}$ 以上**，同时连累同芯片上正在运行的实时目标检测流水线丢帧。

---

## 3. 可核对实现：4 步潜在一致性采样与端侧显存账本核算

下面的 Python 代码给出两块可直接运行核对的核心逻辑：（1）把 CFG 内化后的 LCM 4 步迭代去噪调度循环（输入输出张量形状严格对应潜空间 $(B, 4, 64, 64)$）；（2）端侧部署前必须算清的静态权重、未融合/融合自注意力峰值激活与内存带宽约束核算器。

```python
from dataclasses import dataclass
import torch
import torch.nn as nn


def lcm_four_step_sample(
    unet: nn.Module,
    vae_decoder: nn.Module,
    cond_embed: torch.Tensor,
    alphas_cumprod: torch.Tensor,
    timesteps: tuple[int, ...] = (999, 759, 499, 259),
    latent_hw: tuple[int, int] = (64, 64),
    c_skip_sigma_data: float = 0.5,
) -> torch.Tensor:
    """
    潜在一致性模型 (LCM) 4 步端侧推理主循环。
    输入:
      - cond_embed: 条件嵌入张量, shape = (B, 77, 768), dtype = float16
      - alphas_cumprod: 长度为 1000 的累积噪声系数 \bar{\alpha}_t
      - timesteps: 4 个离散采样步 (单调递减)
    输出:
      - rgb_image: 解码后的图像张量, shape = (B, 3, 512, 512), 范围 [-1, 1]
    """
    batch_size = cond_embed.shape[0]
    device, dtype = cond_embed.device, cond_embed.dtype
    h, w = latent_hw

    # 1. 初始化潜空间纯高斯噪声 z_T: shape = (B, 4, 64, 64)
    z_t = torch.randn((batch_size, 4, h, w), device=device, dtype=dtype)
    z_0_pred = z_t

    with torch.no_grad():
        for idx, t in enumerate(timesteps):
            alpha_bar_t = alphas_cumprod[t].to(device=device, dtype=dtype)
            sqrt_alpha = torch.sqrt(alpha_bar_t)
            sqrt_one_minus_alpha = torch.sqrt(1.0 - alpha_bar_t)

            # 单路 UNet 前向 (CFG 已在蒸馏期固化进模型，无需双倍 batch!)
            t_tensor = torch.full((batch_size,), t, device=device, dtype=torch.long)
            eps_pred = unet(z_t, t_tensor, cond_embed)  # shape = (B, 4, 64, 64)

            # 由预测噪声反推 x_0 估计，并施加一致性边界系数
            x0_est = (z_t - sqrt_one_minus_alpha * eps_pred) / sqrt_alpha
            sigma_t = sqrt_one_minus_alpha / sqrt_alpha
            c_skip = (c_skip_sigma_data ** 2) / (sigma_t ** 2 + c_skip_sigma_data ** 2)
            c_out = (sigma_t * c_skip_sigma_data) / torch.sqrt(
                sigma_t ** 2 + c_skip_sigma_data ** 2
            )
            z_0_pred = c_skip * z_t + c_out * x0_est

            # 若不是最后一步，按下一时刻 t_{next} 重新注入高斯噪声回到轨迹
            if idx < len(timesteps) - 1:
                t_next = timesteps[idx + 1]
                alpha_bar_next = alphas_cumprod[t_next].to(device=device, dtype=dtype)
                noise = torch.randn_like(z_0_pred)
                z_t = (
                    torch.sqrt(alpha_bar_next) * z_0_pred
                    + torch.sqrt(1.0 - alpha_bar_next) * noise
                )

        # 2. 潜空间 -> 像素空间 (B, 4, 64, 64) -> (B, 3, 512, 512)
        # 端侧内存 < 4GB 时应在此处替换为 256x256 重叠分块 Tiled VAE
        rgb_image = vae_decoder(z_0_pred / 0.18215)

    return rgb_image.clamp(-1.0, 1.0)


@dataclass
class EdgeAIGCBudget:
    unet_params_m: float = 323.0        # BK-SDM-Tiny 323M (SD1.5 为 860M)
    vae_params_m: float = 49.5
    weight_bits: int = 8                # W8A16 权重量化位数
    image_size: int = 512               # 输出边长 (潜空间为 image_size // 8)
    attn_heads: int = 8
    mem_bw_gbps: float = 75.0           # 边缘 SoC 实际可持续内存带宽 (GB/s)

    def audit(self) -> dict[str, float]:
        latent_seq_len = (self.image_size // 8) ** 2  # 512 -> 64x64 = 4096
        weight_mb = (
            (self.unet_params_m + self.vae_params_m) * 1e6 * (self.weight_bits / 8)
        ) / (1024 ** 2)

        # 未融合自注意力: FP16 下同时保留 QK^T 与 Softmax 两个 (H, N, N) 矩阵
        unfused_attn_mb = (
            2 * self.attn_heads * (latent_seq_len ** 2) * 2
        ) / (1024 ** 2)
        # FlashAttention 分块 (block=128) 片上缓冲
        tiled_attn_mb = (2 * self.attn_heads * 128 * 128 * 2) / (1024 ** 2)
        # VAE 末端 128 通道全尺寸多缓冲峰值 (约 7 个并发中间张量, FP16)
        unfused_vae_mb = (7 * 128 * (self.image_size ** 2) * 2) / (1024 ** 2)

        return {
            "weights_mb": round(weight_mb, 1),
            "unfused_self_attn_peak_mb": round(unfused_attn_mb, 1),
            "tiled_self_attn_peak_mb": round(tiled_attn_mb, 2),
            "unfused_vae_peak_mb": round(unfused_vae_mb, 1),
        }


if __name__ == "__main__":
    report = EdgeAIGCBudget(unet_params_m=860.0, weight_bits=8, image_size=512).audit()
    # 输出: {'weights_mb': 867.4, 'unfused_self_attn_peak_mb': 512.0,
    #        'tiled_self_attn_peak_mb': 0.5, 'unfused_vae_peak_mb': 448.0}
    print(report)
```

---

## 4. 商业落地鸿沟与工程失效边界

把论文里的少步蒸馏模型搬上真实 IoT 产线或终端时，真正导致项目失败的往往是以下四条工程红线：

### 4.1 工业缺陷合成样本的“物理失真污染”

许多团队试图在工厂边缘盒上用 LoRA 微调扩散模型，就地合成罕见的晶圆裂纹、PCB 虚焊或铸件气孔图像以缓解样本匮乏。**致命陷阱在于：1–4 步极限蒸馏模型会高频产生违反物理光学规律的伪纹理**（例如裂纹边缘没有真实的漫反射高光阴影，或焊点金属光泽模糊）。如果直接把这些合成样本混入下游 YOLOv8/分割模型的训练集，检测器极易学到“靠扩散高频伪影分类”的捷径——在掺有合成图的验证集上 mAP 虚高，一上真实产线漏检率反而恶化。

- **硬门禁**：测试集与验证集必须 **100% 为真实传感器采集样本**，严禁混入任何一张合成图；合成管线必须采用“控制网（ControlNet 几何掩码约束）+ 20 步慢速高质量采样”，并放在产线夜间空闲窗口离线生成，绝不能为了省几秒钟在样本合成任务上强上 1 步蒸馏模型。

### 4.2 统一内存（UMA）争用击穿实时控制环

Jetson Orin 与绝大多数边缘 AI 盒子采用 CPU、GPU、NPU **共享同一块物理 LPDDR 内存（Unified Memory Architecture）**，没有独立显存隔离。当边缘盒同时跑着 $30\text{ fps}$ 的多路工业相机检测、PLC Modbus/OPC-UA 通信守护进程以及一个占用 $3\sim 5\text{ GB}$ 的 AIGC 模型时：

1. AIGC 突发占满 $80\%$ 以上内存带宽，会导致视觉检测与系统线程的 L3/DRAM 访存排队，尾延迟（P99）飙升 $3\sim 5$ 倍；
2. 一旦总内存触及 Linux `kswapd` 水位触发页回收或 Swap，实时进程会出现数百毫秒卡顿。

- **硬门禁**：在边缘网关上必须用 `cgroups v2` 锁死 AIGC 容器的 `memory.max`（完全禁用 Swap），并将生成任务绑定到低优先级 NPU/GPU 时间片或独立加速卡上，与实时控制进程物理隔离。

### 4.3 端侧 NPU 算子回退（CPU Fallback）陷阱

芯片手册标称的 $40\sim 100\text{ TOPS}$ 往往只对规整的 `INT8 Conv2d` 和 `MatMul` 生效。扩散模型与现代 LLM 中大量包含 `GroupNorm`、`SiLU`、`Rotary Embedding (RoPE)` 与动态形状插值算子：只要其中某一个算子不被厂商 NPU 编译器支持，推理图就会在该层切碎，把几十 MB 的 FP16 特征图拷回 ARM CPU 执行完再拷回 NPU。**仅 3–5 次跨总线张量拷贝与量化/反量化开销，就会让实际帧率跌到标称算力的 $1/10$ 以下**。选型验收时，必须跑通完整的端到端板级算子驻留率（NPU Delegation Rate $>98\%$），绝不看峰值 TOPS 下单。

### 4.4 端侧量化对生成质量的非线性塌缩

判别式分类网络（如 ResNet）压到 INT4 往往只掉点 $1\%$ 以内，但扩散模型的迭代去噪是一个**误差逐轮累积的动力系统**：激活张量在不同时间步 $t$ 的动态范围剧烈跳变（早期时间步方差大、末期细节步集中在窄区间）。如果对激活值强行施加静态对称 INT8 量化，在 4 步采样中会出现明显的色彩断层、人脸/文字崩坏或网格伪影。工程上底线配置为 **W8A16（权重 INT8，激活保持 FP16）** 或针对时间步动态校准缩放因子的 **W4A8 / SmoothQuant**，不可盲目套用视觉分类器的静态全 INT8 流水线。

---

## 参考文献

[1] J. Ho, A. Jain, and P. Abbeel, "Denoising Diffusion Probabilistic Models," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 33, pp. 6840–6851, 2020.

[2] R. Rombach, A. Blattmann, D. Lorenz, P. Esser, and B. Ommer, "High-Resolution Image Synthesis with Latent Diffusion Models," in *Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)*, pp. 10684–10695, 2022.

[3] T. Salimans and J. Ho, "Progressive Distillation for Fast Sampling of Diffusion Models," in *International Conference on Learning Representations (ICLR)*, 2022.

[4] Y. Song, P. Dhariwal, M. Chen, and I. Sutskever, "Consistency Models," in *Proceedings of the 40th International Conference on Machine Learning (ICML)*, PMLR, vol. 202, pp. 32211–32252, 2023.

[5] S. Luo, Y. Tan, L. Huang, J. Li, and H. Zhao, "Latent Consistency Models: Synthesizing High-Resolution Images with Few-Step Inference," *arXiv preprint arXiv:2310.04378*, 2023.

[6] A. Sauer, D. Lorenz, A. Blattmann, and R. Rombach, "Adversarial Diffusion Distillation," in *European Conference on Computer Vision (ECCV)*, pp. 87–103, 2024.

[7] B.-K. Kim, H.-K. Song, T. Castells, and S. Choi, "BK-SDM: A Lightweight, Fast, and Cheap Version of Stable Diffusion," in *European Conference on Computer Vision (ECCV)*, pp. 381–399, 2024.

[8] T. Dao, D. Y. Fu, S. Ermon, A. Rudra, and C. Ré, "FlashAttention: Fast and Memory-Efficient Exact Attention with IO-Awareness," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, pp. 16344–16359, 2022.
