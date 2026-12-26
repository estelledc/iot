---
schema_version: '1.0'
id: time-series-transformer
title: 时序预测 Transformer 模型
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - transformer-edge-deployment
tags:
- 时序预测
- Transformer
- Informer
- PatchTST
- Autoformer
- iTransformer
- DLinear
- 边缘部署
---
# 时序预测 Transformer 模型

在电力变压器油温预警、冷链园区负荷调度与微气象站光伏功率预测中，边缘网关需要根据过去长度 $L$ 的多通道传感器观测窗口 $X = [x_1, \dots, x_L]^\top \in \mathbb{R}^{L \times M}$（$M$ 为传感器变量数），预测未来长度 $H$ 的多步走势 $\hat{Y} = [\hat{x}_{L+1}, \dots, \hat{x}_{L+H}]^\top \in \mathbb{R}^{H \times M}$。

早期研究者直接把自然语言处理的逐时间步（Point-wise）Transformer[6] 搬过来替代易梯度衰减的 LSTM，结果在工业传感时序上撞上了三个根本矛盾：

1. **单时间点无局部物理语义，且跨通道混叠引入严重噪声**：自然语言的一个单词自带明确语义；而传感器在单一时刻的一组瞬时读数 $x_t \in \mathbb{R}^M$ 连一阶导数（升温还是降温）和局部频率都看不出来。更糟的是，原版模型把同一时刻的油温、负载电流、环境湿度线性投影混成同一个时间 token，不同采样噪声与物理量纲互相干扰，小样本下极易学到伪相关。
2. **$\mathcal{O}(L^2)$ 注意力内存与算力爆炸**：回看窗拉长到 $L = 512$ 或 $1024$ 步以覆盖日/周周期时，逐点自注意力矩阵膨胀至 $10^5\sim 10^6$ 量级，树莓派或工业网关 CPU 延迟飙升。
3. **自注意力排列不变性（Permutation Invariance）削弱时间顺序感**：Zeng 等人（AAAI 2023）[5] 提出仅由季节-趋势分解加**单层全连接线性映射**组成的 **DLinear**，在 ETT、Weather、Electricity 等全套公开基准上一举击败了 Informer[1]、Autoformer[2] 等早期稀疏/频域 Transformer，直接戳破了“逐点复杂注意力”的泡沫。

这场反思催生了真正契合传感器物理结构的两条现代路线：**沿时间轴分块降维的 PatchTST**[3] 与**把变量当 token 做倒置注意力的 iTransformer**[4]。本文算清这三类代表模型的张量变换、注意力复杂度账本与公开基准实测数据，并给出边缘侧何时该果断退回 DLinear 的工程判据。

---

## 1. 三种核心机制：从 DLinear 基线到 PatchTST 与 iTransformer

### 1.1 强线性基线 DLinear：为什么一层矩阵乘能赢早期 Transformer？

给定输入序列 $X \in \mathbb{R}^{L \times M}$，DLinear[5] 首先用核宽为 $k$（如 $k=25$）的一维移动平均池化提取平滑趋势项 $X_{\text{trend}} = \mathrm{AvgPool}(X) \in \mathbb{R}^{L \times M}$，残差即为季节周期项 $X_{\text{rem}} = X - X_{\text{trend}}$。随后对每个通道 $m \in \{1, \dots, M\}$ 直接沿时间轴做单层线性投影：

$$\hat{Y}_{:, m} = W_{\text{trend}}\, X_{\text{trend}, :, m} + W_{\text{rem}}\, X_{\text{rem}, :, m}, \quad W_{\text{trend}}, W_{\text{rem}} \in \mathbb{R}^{H \times L}$$

DLinear 没有自注意力、没有激活函数，却直接用位置绑定的权重矩阵 $W[h, l]$ 显式锁定了“过去第 $l$ 步对未来第 $h$ 步的滞后线性贡献”（如 $24$ 小时周期对角带权重自动凸显）。反观早期 Informer（ProbSparse 采样 top-$u$ 活跃 query 降复杂度至 $\mathcal{O}(L\log L)$）[1] 和 Autoformer（FFT 频域自相关周期延迟聚合）[2]，在打乱或弱化逐点时间位置编码后连单调线性趋势都会预测失真[5]。

### 1.2 PatchTST：时间分块（Patching）+ 通道独立（Channel-Independence）

Nie 等人（ICLR 2023）[3] 指出了时序 Transformer 翻身的正确姿势——**不要把单个采样点当 token，要把一小段连续波形（Patch）当 token**，且各传感器通道独立共享同一个骨干编码器：

1. **可逆实例归一化（RevIN）抑制非平稳均值漂移**[3][9]：工业传感器随季节环境温度存在显著基线漂移。输入网络前，先对每个窗口的每个通道独立计算局部均值 $\mu_m = \frac{1}{L}\sum_{t=1}^L X_{t,m}$ 与标准差 $\sigma_m$ 做零均值单位方差标准化 $\tilde{X}_{:, m} = \frac{X_{:, m} - \mu_m}{\sigma_m + \epsilon}$；网络输出预测值后再逆变换乘回 $\sigma_m$ 加回 $\mu_m$。
2. **滑动分块（Patching）让注意力开销骤降 $P^2$ 倍**：对单通道归一化序列 $\tilde{x}^{(m)} \in \mathbb{R}^L$，按块长度（Patch Length）$P$ 与滑动步长（Stride）$S$ 切分为局部连续子序列矩阵 $X_p^{(m)} \in \mathbb{R}^{N_p \times P}$，生成的时间块 token 总数为：

    $$N_p = \left\lfloor \frac{L - P}{S} \right\rfloor + 1$$

    （常见实现先在序列末尾复制填充 $S$ 个值，则 $N_p = \lfloor (L - P)/S \rfloor + 2$；若取**非重叠分块 $S = P$** 且 $P \mid L$，则 token 数严格缩减为 **$N_p = \frac{L}{P}$**）。
    每个长度为 $P$ 的小块经线性投影 $W_p \in \mathbb{R}^{P \times d}$ 加可学习位置编码 $E_{\text{pos}} \in \mathbb{R}^{N_p \times d}$ 变成局部波形 token：

    $$Z_0^{(m)} = X_p^{(m)} W_p + E_{\text{pos}} \in \mathbb{R}^{N_p \times d}$$

    此时单通道自注意力矩阵尺寸从 $L \times L$ 缩减为 $(L/P) \times (L/P)$，**注意力时间与内存复杂度从 $\mathcal{O}(L^2 d)$ 锐减至 $\mathcal{O}\left(\left(\frac{L}{P}\right)^2 d\right)$，整整下降 $P^2$ 倍**！同时每个 token 天然保留了块内斜率、拐点与高频能量信息。
3. **通道独立（Channel-Independence, CI）**：把 $M$ 个通道拆进 Batch 维 $(B \cdot M, N_p, d)$，共用同一套 Transformer 编码器提取高层表示 $Z_{\text{out}}^{(m)} \in \mathbb{R}^{N_p \times d}$，展平后经线性预测头 $W_{\text{head}} \in \mathbb{R}^{(N_p \cdot d) \times H}$ 输出 $\hat{Y}_{:, m}$。通道独立相当于把训练样本量扩充了 $M$ 倍，彻底阻断了跨通道噪声过拟合。

### 1.3 iTransformer：把两个维度倒置过来做变量间注意力

PatchTST 放弃了跨传感器交互，但在“阀门开度变化 $\to 10$ 分钟后下游流量变化”这类强因果多传感器系统中会丢失先导信息。Liu 等人（ICLR 2024）[4] 提出 **iTransformer（Inverted Transformer）**，对标准架构做了一次干净的**维度转置**：

1. **整条单通道历史波形映射为 1 个变量 Token**：不对同一时刻的 $M$ 个变量做投影，而是直接把第 $m$ 个传感器整段长度 $L$ 的归一化历史序列 $\tilde{X}_{:, m} \in \mathbb{R}^L$ 喂给线性层（或浅层 MLP）编码成单一向量：

    $$h_m^{(0)} = \mathrm{Linear}_{L \to d}\left(\tilde{X}_{:, m}\right) \in \mathbb{R}^d, \quad H^{(0)} = \left[h_1^{(0)}, \dots, h_M^{(0)}\right]^\top \in \mathbb{R}^{M \times d}$$

2. **变量维多头自注意力（Variate-wise Self-Attention）**：令 $Q = H^{(l)} W_Q,\; K = H^{(l)} W_K,\; V = H^{(l)} W_V \in \mathbb{R}^{M \times d_k}$，注意力矩阵在 **$M$ 个传感器变量之间**计算：

    $$A = \mathrm{Softmax}\left(\frac{Q K^\top}{\sqrt{d_k}}\right) \in \mathbb{R}^{M \times M}, \quad \hat{H}^{(l)} = \mathrm{LayerNorm}\left(H^{(l)} + A V W_O\right)$$

    由于每个向量 $h_m$ 已经过整段窗口归一化，$q_i^\top k_j$ 在几何上直接度量第 $i$ 路与第 $j$ 路传感器历史波形的全局相关性（包括相位滞后特征），注意力复杂度变为 **$\mathcal{O}(M^2 d)$**，与回看窗长 $L$ 的平方彻底解耦！
3. **逐变量前馈网络（FFN）负责时间维演化**：$\mathrm{FFN}: \mathbb{R}^d \to \mathbb{R}^{d_{\text{ff}}} \to \mathbb{R}^d$ 独立作用在每个变量 token 上提取非线性时间表征，最后由输出投影层 $\mathrm{Linear}_{d \to H}$ 一次性吐出未来 $H$ 步预测并执行 RevIN 反归一化。

---

## 2. 最小可跟算例：网关推理 MACs 与注意力内存硬账本

设某变电站边缘网关监控 $M = 7$ 路变压器运行参数（对应公开基准 **ETTh1**：6 路高低压有功/无功功率负荷 + 1 路顶层油温，每小时或每 15 分钟采样），设定长回看窗 $L = 512$，预测地平线 $H = 96$，编码器层数 $N_{\text{layer}} = 2$，隐藏维 $d = 64$，FFN 中间维 $d_{\text{ff}} = 128$。逐项手算单次前向推理（Batch $=1$）的注意力开销与总乘加数（MACs）：

1. **原版逐点 Transformer（Point-wise，$512$ 个时间 token）**：
   - 单层注意力矩阵元素数：$L^2 = 512 \times 512 = \mathbf{262,144}$ 项（单头 FP32 占 $1.05\text{ MB}$）；
   - 单层 $QK^\top + AV$ 矩阵乘加：$2 \times 512^2 \times 64 = 33.55\text{ M MACs}$；两层含 QKV/FFN 总计算量约 **$\mathbf{77.6\text{ M MACs}}$**。
2. **PatchTST（取非重叠分块 $P = S = 16$，通道独立 $M = 7$）**：
   - 单通道 token 数：$N_p = 512 / 16 = \mathbf{32}$（缩短 $16$ 倍）；
   - 单通道注意力矩阵：$32 \times 32 = \mathbf{1,024}$ 项（相比原版缩小 $P^2 = 16^2 = \mathbf{256\text{ 倍}}$！$7$ 个通道合计仅 $7,168$ 项，占 $28\text{ KB}$）；
   - 两层编码器（$7$ 通道合计）：QKV 投影 + $QK^\top$ + $AV$ + FFN 共 $7 \times 2 \times \left(4 \times 32 \times 64^2 + 2 \times 32^2 \times 64 + 2 \times 32 \times 64 \times 128\right) \approx 16.5\text{ M MACs}$，加上线性预测头 $7 \times (32 \times 64) \times 96 \approx 1.38\text{ M MACs}$，**全模型总计约 $\mathbf{17.9\text{ M MACs}}$**（比逐点原版快 $4.3\times$，注意力峰值内存降 $36.6\times$）。
3. **iTransformer（$M = 7$ 个变量 token）**：
   - 注意力矩阵尺寸：$M \times M = 7 \times 7 = \mathbf{49}$ 项（不到 $200\text{ Bytes}$！）；
   - 两层编码器 + 输入投影（$7 \times 512 \times 64$）+ 输出投影（$7 \times 64 \times 96$）：**全模型总计仅约 $\mathbf{0.56\text{ M MACs}}$**（当 $M$ 很小时算力极省；但若换到智慧工厂 $M = 500$ 路测点，$M^2 = 250,000$ 又会反过来涨回千万级 MACs）。
4. **DLinear（通道共享分解线性层）**：
   - 移动平均滤波（约 $7 \times 512 \times 2 = 7\text{ K}$ 次加减）+ 两块 $512 \times 96$ 线性乘加 $7 \times 2 \times 512 \times 96 = \mathbf{0.69\text{ M MACs}}$，无任何 Softmax / LayerNorm 超越函数，即使在无操作系统 MCU 上用纯定点 INT8 也能在 **$1\sim 3\text{ ms}$** 内跑完。

下面给出精确标注每一步张量形状的 `PatchTST` 与 `iTransformer` 最小核心代码：

```python
import torch
import torch.nn as nn


class RevIN(nn.Module):
    """可逆实例归一化: 消除每个时间窗内的非平稳均值与幅值漂移"""

    def __init__(self, eps: float = 1e-5):
        super().__init__()
        self.eps = eps

    def normalize(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        # x: [B, L, M]
        mean = x.mean(dim=1, keepdim=True)
        std = torch.sqrt(x.var(dim=1, keepdim=True, unbiased=False) + self.eps)
        return (x - mean) / std, mean, std

    def denormalize(self, y: torch.Tensor, mean: torch.Tensor, std: torch.Tensor) -> torch.Tensor:
        # y: [B, H, M]
        return y * std + mean


class TinyPatchTST(nn.Module):
    """边缘轻量配置 PatchTST: 输入 [B, L, M] -> 输出 [B, H, M]"""

    def __init__(self, seq_len: int = 512, pred_len: int = 96, patch_len: int = 16, stride: int = 16, d_model: int = 64):
        super().__init__()
        self.patch_len, self.stride = patch_len, stride
        self.num_patches = (seq_len - patch_len) // stride + 1
        self.revin = RevIN()
        self.patch_proj = nn.Linear(patch_len, d_model)
        self.pos_embed = nn.Parameter(torch.randn(1, self.num_patches, d_model) * 0.02)
        layer = nn.TransformerEncoderLayer(d_model=d_model, nhead=4, dim_feedforward=d_model * 2, batch_first=True)
        self.encoder = nn.TransformerEncoder(layer, num_layers=2)
        self.head = nn.Linear(self.num_patches * d_model, pred_len)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, _, m = x.shape
        x_norm, mean, std = self.revin.normalize(x)               # [B, L, M]
        ci = x_norm.permute(0, 2, 1).reshape(b * m, -1)           # 通道独立展开: [B*M, L]
        patches = ci.unfold(dimension=1, size=self.patch_len, step=self.stride)  # [B*M, N_p, P]
        tokens = self.patch_proj(patches) + self.pos_embed        # [B*M, N_p, d]
        encoded = self.encoder(tokens).reshape(b * m, -1)         # [B*M, N_p * d]
        out = self.head(encoded).reshape(b, m, -1).permute(0, 2, 1)  # [B, H, M]
        return self.revin.denormalize(out, mean, std)


class TinyiTransformer(nn.Module):
    """变量维倒置 Transformer: 每个传感器整段历史作为一个 Token"""

    def __init__(self, seq_len: int = 512, pred_len: int = 96, d_model: int = 64):
        super().__init__()
        self.revin = RevIN()
        self.variate_embed = nn.Linear(seq_len, d_model)
        layer = nn.TransformerEncoderLayer(d_model=d_model, nhead=4, dim_feedforward=d_model * 2, batch_first=True)
        self.encoder = nn.TransformerEncoder(layer, num_layers=2)
        self.projector = nn.Linear(d_model, pred_len)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x_norm, mean, std = self.revin.normalize(x)               # [B, L, M]
        v_tokens = self.variate_embed(x_norm.permute(0, 2, 1))    # 转置后嵌入: [B, M, d]
        v_out = self.encoder(v_tokens)                            # M×M 变量间注意力: [B, M, d]
        out = self.projector(v_out).permute(0, 2, 1)              # 投回未来步: [B, H, M]
        return self.revin.denormalize(out, mean, std)
```

---

## 3. 一手基准证据：ETTh1 电力变压器温度多步预测实测对照

以下数据直接引自 **PatchTST 原论文（Nie et al., ICLR 2023, Table 1）**[3] 与 **DLinear 原论文（Zeng et al., AAAI 2023, Table 2）**[5] 在真实变电站 **ETTh1** 7 变量数据集上的标准归一化均方误差（MSE，越小越准）：

| 预测地平线 $H$（小时） | PatchTST/64 [3] | DLinear [5] | Autoformer [2] | Informer [1] | 实证结论解读 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **$H = 96$** | **0.370** | 0.375 | 0.449 | 0.865 | DLinear 与 PatchTST 差距仅 $1.3\%$，但两者均把 Informer 误差砍半以上 |
| **$H = 192$** | 0.413 | **0.405** | 0.500 | 1.008 | 中短期强周期负荷上，极简单层 DLinear 甚至小幅反超 PatchTST |
| **$H = 336$** | **0.422** | 0.439 | 0.521 | 1.107 | 跨越多日长预测地平线时，分块注意力的非线性表征优势开始拉开 |
| **$H = 720$** | **0.447** | 0.472 | 0.514 | 1.181 | 超长视野下 PatchTST 比 DLinear 降低约 $5.3\%$ MSE |

而在传感器数量多且物理空间滞后耦合强的 **Traffic**（862 个高速路传感器）和 **Electricity**（321 个用户电表）基准上，显式建模变量维注意力的 **iTransformer**[4] 又进一步反超通道独立的 PatchTST。这组对照清楚地证明：**不存在通吃所有传感器数据的单一架构**。

---

## 4. 适用边界与工程代价：何时坚决不用 Transformer？

在边缘设备上做技术选型时，**必须把 DLinear（及带季节滞后特征的 Ridge / LightGBM）设为第一道必跑基线**。以下四类真实 IoT 场景中，简单线性/统计模型不仅推理快几十倍，准确率也经常直接反超复杂 Transformer：

1. **强周期 + 弱非线性 + 小样本冷启动（DLinear 绝对占优区）**：楼宇昼夜温湿度、固定节拍工厂能耗或新投运不足一个月的传感器节点（有效训练窗口仅几千条），高容量 Transformer 极易记住局部环境噪声而过拟合，参数量少一个数量级的 DLinear 在测试集上更稳[5]。
2. **PatchTST 的跨通道因果失明边界**：由于 PatchTST 采用彻底的通道独立（CI），预测第 $m$ 路信号时完全看不见其他 $M-1$ 路信号。如果预测目标是“受控反应釜温度”，而关键先导输入是另一通道上的“加热器阀门开度突变”或“天气预报辐照度”，纯 CI 架构会变成瞎子，必须混入外生控制量融合层或改用 iTransformer / TFT[8]。
3. **iTransformer 的多测点内存墙与局部瞬态模糊**：当网关汇聚的变量数 $M$ 从十几个增长到上千个（如全厂 $M=1024$ 路监测点）时，iTransformer 的 $\mathcal{O}(M^2)$ 注意力矩阵会反过来成为内存瓶颈；同时它把整段长度 $L=512$ 的波形一把塞进单层 Linear，容易平滑掉持续仅几个采样点的窄脉冲先兆。
4. **突发阶跃与非平稳体制切换（Regime Shift）**：无论是 DLinear 还是带 RevIN 的 PatchTST / iTransformer，本质上都假设未来窗口 $H$ 与回看窗口 $L$ 处于相同的物理动力学体制下。一旦电网发生拉闸限电、产线更换生产品种或传感器零点突变，RevIN 虽能对齐历史均值，却救不了斜率与周期结构的突变——线上部署必须并行挂载预测残差漂移监控器（如 Page-Hinkley / EWMA 告警），在残差突增时自动降级为短期自回归或触发增量重训。

## 参考文献

[1] H. Zhou et al., "Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting," in *Proc. AAAI*, 2021, pp. 11106–11115.
[2] H. Wu, J. Xu, J. Wang, and M. Long, "Autoformer: Decomposition Transformers with Auto-Correlation for Long-Term Series Forecasting," in *Proc. NeurIPS*, 2021, pp. 22419–22430.
[3] Y. Nie, N. H. Nguyen, P. Sinthong, and J. Kalagnanam, "A Time Series is Worth 64 Words: Long-term Forecasting with Transformers (PatchTST)," in *Proc. ICLR*, 2023.
[4] Y. Liu et al., "iTransformer: Inverted Transformers Are Effective for Time Series Forecasting," in *Proc. ICLR*, 2024.
[5] A. Zeng, M. Chen, L. Zhang, and Q. Xu, "Are Transformers Effective for Time Series Forecasting?," in *Proc. AAAI*, 2023, pp. 11121–11128.
[6] A. Vaswani et al., "Attention Is All You Need," in *Proc. NeurIPS*, 2017, pp. 5998–6008.
[7] H. Wu, T. Hu, Y. Liu, H. Zhou, J. Wang, and M. Long, "TimesNet: Temporal 2D-Variation Modeling for General Time Series Analysis," in *Proc. ICLR*, 2023.
[8] B. Lim, S. Ö. Arık, N. Loeff, and T. Pfister, "Temporal Fusion Transformers for Interpretable Multi-horizon Time Series Forecasting," *International Journal of Forecasting*, vol. 37, no. 4, pp. 1748–1764, 2021.
[9] T. Kim et al., "Reversible Instance Normalization for Accurate Time-Series Forecasting against Distribution Shift (RevIN)," in *Proc. ICLR*, 2022.
