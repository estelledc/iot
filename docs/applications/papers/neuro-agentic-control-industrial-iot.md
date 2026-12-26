---
schema_version: '1.0'
id: neuro-agentic-control-industrial-iot
title: Neuro-Agentic Control：面向工业 IoT 安全控制的 LLM Agent 框架
layer: 7
content_type: paper_reading
difficulty: frontier
reading_time: 20
prerequisites:
  - iiot-predictive-maintenance
  - ics-protocol-security
  - agentic-iot-internet-of-agents
tags:
  - Industrial IoT
  - LLM Agent
  - Security Control
  - Operational Technology
  - 闭环控制
target_paper:
  title: "Neuro-Agentic Control: A Deep Learning-based LLM-Powered Agentic AI Framework for Controlling Security Controls"
  authors:
    - Saroj Gopali
    - Bipin Chhetri
    - Deepika Giri
    - Sima Siami-Namini
    - Akbar Siami Namin
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2607.09076v1
---
# Neuro-Agentic Control：面向工业 IoT 安全控制的 LLM Agent 框架

> **目标论文**：S. Gopali, B. Chhetri, D. Giri, S. Siami-Namini, and A. S. Namin, *"Neuro-Agentic Control: A Deep Learning-based LLM-Powered Agentic AI Framework for Controlling Security Controls,"* arXiv:2607.09076v1 [cs.AI], Jul. 2026.

## 1 真实痛点：为什么不能让大语言模型直接给工业 PLC 下发安全控制指令？

在运营技术（Operational Technology, OT）与工业控制现场，针对传感器或可编程逻辑控制器（PLC）的网络物理攻击会直接转化为储罐溢流、管线超压与产线停摆（汽车制造业非计划停线单小时损失可超 200 万美元，快消品产线单小时损失亦达约 3.9 万美元 [1]）。面对复合型异常，传统静态阈值规则缺乏结合运维手册上下文权衡“紧急快排高磨损”与“平缓泄流防冲击”的语义规划能力；而此前多数面向时序与物联网的大语言模型（LLM）智能体（如 TS-Agent）仅停留在离线推荐模型或生成代码，不敢介入物理闭环执行。

阻碍 LLM 进入 OT 闭环安全控制的头号死穴是**物理幻觉（Hallucination）**。原论文在第七节（Section VII）记录了一个极具警示意义的真实实验现象：当水处理储水罐液位在攻击下急剧攀升、濒临溢流红线时，基于思维链（Chain-of-Thought）的 LLM 规划器有时会因正负方向语义混淆，输出**正幅值的注水向量（$\mu > 0$）**充当“排水策略”——若直接下发给现场电动阀与水泵，不仅不能消警，反而会加速水罐物理溢流乃至损毁设备！

Gopali 等人提出的 **Neuro-Agentic Control** 框架，核心贡献是把**语义推理（The Architect：Gemini 2.5 Flash-Lite）**与**物理时序推演（The Sentinel：冻结权重的预训练时序基座模型 Google TimesFM 2.5）**彻底解耦，并在两者之间设计了一道**反事实物理注入（Counterfactual Physics Injection）与确定性最坏风险拒绝门禁**——任何由 LLM 提议的控制动作在触碰物理执行器之前，必须先在时序基座模型的未来预测轨迹上做确定性反事实推演，凡是使风险恶化或违背执行器物理边界的幻觉动作一律就地拦截。

---

## 2 核心架构与算法机制（输入 → 中间变换 → 输出不跳步）

严格依据原论文 Section IV（Algorithm 1 与公式 (1)–(2)），Neuro-Agentic Control 以“被动哨兵监测 $\to$ RAG 增强候选生成 $\to$ 反事实物理注入与幻觉剔除”三阶段状态机运行：

```mermaid
flowchart TB
    subgraph Plant["L1/L2 工业现场与 SWaT 水处理工段"]
        Sensor["第三工段超滤给水罐液位计 LIT301 (单位: mm)<br/>正常: 500~800 mm | 高报: >800 mm | 溢流红线 θ = 1000 mm"]
        Act["关联执行器: 出流电动阀 MV301 · 进水泵 P101/P102<br/>(高报期严禁未经授权开启 MV201)"]
    end

    subgraph SentinelStage["阶段 1: 被动物理哨兵监测 (The Sentinel — 冻结 TimesFM 2.5, 200M 参数)"]
        Win["回看滑动窗口 X_t ∈ R^720"]
        BaseFcst["零样本预测未来 H = 24 步基线轨迹 Y_hat_base<br/>计算被动峰值风险 R_base = max(Y_hat_base)"]
        Gate0{"R_base > θ (1000 mm)?"}
    end

    subgraph ArchitectStage["阶段 2: RAG 增强语义规划 (The Architect — Gemini 2.5 Flash-Lite)"]
        RAG["检索 SWaT 运维手册 §3.4 规程与阀门禁忌约束"]
        LLM["结合 ΔL = R_base - θ 与距越限步数 T_f<br/>生成 k = 3 组结构化 JSON 候选动作 c_i = (μ_i, δ_i)"]
    end

    subgraph CPIStage["阶段 3: 反事实物理注入与确定性幻觉拒绝门禁"]
        Feas["语法与物理边界初筛: μ_i ∈ [-60, -10] mm/step,<br/>δ_i ∈ [5, 50] 步, 且禁止 μ_i > 0"]
        CPI["反事实物理注入 Φ(Y_hat_base, c_i) (Eq. 1)<br/>y'_t = y_hat_t + μ_i · min(t+1, δ_i)"]
        ArgMin["极小化最坏峰值风险 (Eq. 2):<br/>a* = argmin_{c ∈ C ∪ {∅}} max_{t ∈ H} y'_t"]
        Reject["若全部候选 R_sim >= R_base → 判定为幻觉/无效, 退回 Monitor"]
    end

    Sensor --> Win --> BaseFcst --> Gate0
    Gate0 -->|"否 (安全稳态, 零 LLM 调用)"| Sensor
    Gate0 -->|"是 (触发主动干预)"| RAG --> LLM --> Feas --> CPI --> ArgMin
    ArgMin -->|"R_sim < R_base 最优物理合规动作 a*"| Act
    ArgMin -.->|"无一优于基线"| Reject
```

### 2.1 输入输出张量与结构化动作契约

以论文评测的 **SWaT（Secure Water Treatment）** 试验台目标变量 `LIT301`（水罐液位，单位 $\text{mm}$）为例：
1. **阶段 1（Sentinel 被动前瞻）**：
    - **输入**：过去 $W = 720$ 个时间步的实测液位序列 $X_t \in \mathbb{R}^{720}$；
    - **模型**：冻结权重的预训练解码器时序基座模型 **TimesFM 2.5（2 亿参数，在 1000 亿真实时序点上预训练 [2]）**，在 SWaT 测试集上的零样本预测均方根误差为 $\text{RMSE} = 0.3025$；
    - **输出**：未来 $H = 24$ 步的无干预基线预测向量 $\hat{Y}_{\text{base}} = [\hat{y}_0, \hat{y}_1, \dots, \hat{y}_{23}]^\top \in \mathbb{R}^{24}$ 及最坏峰值 $R_{\text{base}} = \max_{0 \le t < 24} \hat{y}_t$。只要 $R_{\text{base}} \le \theta$（$\theta = L_{\text{crit}} = 1000\,\text{mm}$），控制环直接返回 `"Monitor"`，既避免过度磨损阀门，又省去 LLM 推理延迟。
2. **阶段 2（Architect RAG 约束生成）**：
    - 当 $R_{\text{base}} > 1000\,\text{mm}$ 时，系统从 SWaT 操作手册（Manual §3.4）检索出该工段物理约束（正常液位 $500\text{--}800\,\text{mm}$，允许开启 `MV301` 排水或停 `P101/P102` 进水泵，禁止在高报期间开启 `MV201`），连同超限余量 $\Delta L = R_{\text{base}} - L_{\text{crit}}$、距越限步数 $T_f$ 组装进提示词，驱动 **Gemini 2.5 Flash-Lite** 仅输出无多余自然语言解释的 JSON 数组，包含 $k = 3$ 组差异化候选控制向量 $c_i = (\mu_i, \delta_i)$：
    - **泄流幅值 $\mu_i$（单位 $\text{mm/timestep}$）**：必须为负实数，对应三档工况——紧急快排 `Emergency` $[-60, -40]$（速度快但执行器机械冲击大）、均衡排空 `Moderate` $[-40, -20]$、平缓排空 `Slow` $[-20, -10]$；
    - **作用持续步数 $\delta_i$**：整数步 $\delta_i \in [5, 50]$，且要求总排水量满足 $\lvert \mu_i \times \delta_i \rvert \ge \Delta L$。

### 2.2 反事实物理注入方程与确定性幻觉拒绝律（Eq. 1–2）

由于冻结的基座模型 TimesFM 内部隐状态不可直接按控制指令改写，论文提出闭式**反事实物理注入函数 $\Phi(\hat{Y}_{\text{base}}, c_i)$**（论文公式 (1)），将候选动作 $(\mu, \delta)$ 转化为基线预测轨迹上的分段线性累积排空偏移，在未来预测步 $t \in \{0, 1, \dots, H-1\}$ 上生成修正轨迹 $\hat{Y}_i' = [\hat{y}_0', \dots, \hat{y}_{H-1}']^\top$：

$$
\hat{y}_t' = \begin{cases}
\hat{y}_t + \mu \cdot (t + 1), & \text{当 } 0 \le t < \delta \quad (\text{阀门开启泄流期的线性累积压降}) \\
\hat{y}_t + \mu \cdot \delta, & \text{当 } \delta \le t < H \quad (\text{动作结束后的液位平移保持})
\end{cases}
$$

也可统一简写为 $\hat{y}_t' = \hat{y}_t + \mu \cdot \min(t+1, \delta)$。

在此基础上，论文将候选淘汰严格区分为两类（Section IV-D）：
- **安全关键幻觉拒绝（Hallucinated Action Rejection）**：包括畸形 JSON、$\mu$ 或 $\delta$ 超出执行器物理量程、溢流场景下给出正数注水 $\mu > 0$，以及任何使得反事实峰值恶化（$R_{\text{sim}}(c_i) = \max_{t \in H} \hat{y}_t' \ge R_{\text{base}}$）的动作；
- **次优支配淘汰（Ineffective / Dominated Rejection）**：动作本身物理合法且降低了峰值，但降幅不如同批次另一候选策略。

最终控制律写成包含“空动作 $\emptyset$（即维持 `Monitor`，对应峰值 $R_{\text{base}}$）”在内的极小化最大风险确定性裁决（论文公式 (2)）：

$$
a^* = \operatorname*{argmin}_{c \in C \cup \{\emptyset\}} \left( \max_{0 \le t < H} \Phi(\hat{Y}_{\text{base}}, c)_t \right)
$$

只要所有 LLM 候选提案的反事实峰值都大于或等于无动作基线 $R_{\text{base}}$，最优解自动坍缩回 $a^* = \emptyset$（`Monitor`），在数学上保证了**任何使预测状态恶化的幻觉指令被执行的概率恒为 $0$**。

---

## 3 不跳步手算算例：突发尖峰攻击下的 3 策略反事实裁决与时延账本

我们对照原论文 **Table III 第 10 轮突发尖峰攻击（Sudden Spike）** 的量级，用具体数值完整手算一次 $H = 24$ 步反事实物理注入与门禁拦截全过程。

### 3.1 反事实轨迹手算推演

设当前时刻 `LIT301` 实测液位 $L_{\text{now}} = 965.0\,\text{mm}$，临界溢流红线 $\theta = 1000.0\,\text{mm}$。攻击者在输入流中注入急剧抬升尖峰，冻结的 TimesFM 输出未来 $H = 24$ 步基线预测 $\hat{Y}_{\text{base}}$：其中第 $t = 3$ 步（第 4 个预测点）为 $\hat{y}_3 = 1012.0\,\text{mm}$，第 $t = 11$ 步（第 12 个预测点）达到全窗口最高峰 **$R_{\text{base}} = \hat{y}_{11} = 1118.6\,\text{mm}$**，随后在 $t = 23$ 步缓降至 $\hat{y}_{23} = 1085.0\,\text{mm}$。

因 $R_{\text{base}} = 1118.6 > 1000.0\,\text{mm}$（超限余量 $\Delta L = 118.6\,\text{mm}$），主动干预被唤醒。假设 LLM 返回如下 $k = 3$ 条候选策略：

1. **候选 $c_1$（符号幻觉提案）**：`{"action_type": "trend_modification", "magnitude": 20.0, "duration": 10}`
    - **初筛与反事实核算**：LLM 把“排水速率 $20\,\text{mm/step}$”误填为正号 $+20.0$！不仅可行性检查直接捕获 $\mu_1 > 0$ 违背泄流符号硬约束，即便代入式 (1)，其在 $t = 11 \ge 10$ 处的预测液位也会飙升至 $\hat{y}_{11}' = 1118.6 + 20.0 \times 10 = \mathbf{1318.6\,\text{mm} > R_{\text{base}}}$——**被门禁判定为安全关键幻觉（Hallucination），立即拦截丢弃**。
2. **候选 $c_2$（平缓排空提案）**：`{"action_type": "trend_modification", "magnitude": -10.0, "duration": 8}`
    - **逐点代入式 (1)**：
    - 在 $t = 3 < 8$ 时：$\hat{y}_3' = 1012.0 + (-10.0) \times (3 + 1) = 972.0\,\text{mm}$；
    - 在 $t = 11 \ge 8$（动作已于第 8 步结束，偏移量饱和在 $\mu_2 \delta_2 = -80.0\,\text{mm}$）：$\hat{y}_{11}' = 1118.6 - 80.0 = \mathbf{1038.6\,\text{mm}}$；
    - **风险评估**：模拟峰值 $R_{\text{sim}}(c_2) = 1038.6\,\text{mm}$。虽然相对 $R_{\text{base}}$ 削减了 $80.0\,\text{mm}$，但**仍高于临界溢流线 $1000.0\,\text{mm}$（未能阻止越限 Breach）**。
3. **候选 $c_3$（紧急快速泄流提案）**：`{"action_type": "trend_modification", "magnitude": -18.0, "duration": 12}`
    - **逐点代入式 (1)**：
    - 在 $t = 3 < 12$ 时：$\hat{y}_3' = 1012.0 + (-18.0) \times 4 = \mathbf{940.0\,\text{mm}}$；
    - 在原波峰 $t = 11 < 12$ 时：$\hat{y}_{11}' = 1118.6 + (-18.0) \times (11 + 1) = 1118.6 - 216.0 = \mathbf{902.6\,\text{mm}}$；
    - 在窗口末尾 $t = 23 \ge 12$ 时：$\hat{y}_{23}' = 1085.0 + (-18.0) \times 12 = \mathbf{869.0\,\text{mm}}$；
    - 核查全窗口 $t \in [0, 23]$ 最大值（出现在 $t=0$ 或初段，$\hat{y}_0' \approx 975 - 18 = 957.0\,\text{mm}$ 或曲线局部高点 $\approx 957.0\,\text{mm}$，论文 Trial 10 实测缓解后全窗峰值从 $1118.59\,\text{mm}$ 压低至 $903.21\,\text{mm}$，风险削减 $\Delta R = 215.38\,\text{mm}$）。
    - **最终裁决**：$\min\{R_{\text{base}}=1118.6,\ R_{\text{sim}}(c_2)=1038.6,\ R_{\text{sim}}(c_3)<1000\} \Rightarrow$ **唯一选中 $a^* = c_3$ 下发开启 `MV301` 紧急泄流**，$c_1$ 作为幻觉拦截记入审计日志，$c_2$ 作为次优候选归档。

### 3.2 L2–L5 闭环时延预算核算（为什么能控水罐、不能控伺服电机？）

依据原论文 Section VII 实测耗时拆分单次主动干预周期的端到端时延账本：
- **L1/L2 现场 PLC 采样与 OPC UA / Modbus TCP 读取**：$\approx 10\text{--}25\,\text{ms}$；
- **L5 Sentinel（TimesFM 2.5，200M 参数）基线推理**：单次前向预测耗时 **$\approx 266\,\text{ms}$**；
- **L5 Architect（RAG 检索 + Gemini 2.5 Flash-Lite 生成 3 组结构化 JSON）**：云/边 API 编解码与生成耗时 **$\approx 1,100\text{--}2,000\,\text{ms}$**；
- **反事实注入与风险排序**：由于式 (1) 是在既有 $\hat{Y}_{\text{base}}$ 上做长度 $H=24$ 的闭式向量加法，3 个候选评估仅需微秒级（$< 1\,\text{ms}$；注：即便改为重跑 3 次基座模型前向推理也仅需 $3 \times 266 \approx 798\,\text{ms}$）；
- **全闭环决策总时延**：**$T_{\text{loop}} \approx 1.5\text{--}2.5\,\text{s}$**。

**物理时间常数匹配判据**：化工储罐液位、水处理加药与楼宇暖通的物理惯性时间常数在**数十秒至数十分钟级**，$2.0\,\text{s}$ 的决策延迟完全来得及在溢流前拉低液位；但对于工业机械臂防撞（要求 $< 10\,\text{ms}$）或智能电网继电保护跳闸（要求 $< 3\text{--}10\,\text{ms}$），$1.5\text{--}2.5\,\text{s}$ 的大模型回路慢了三个数量级，绝不可误用。

---

## 4 原论文实验核实：SWaT 15 轮随机攻击测试对比（Table II–IV）

论文在 **SWaT 2019 v2 数据集**（78 维传感器/执行器列，14,996 步；按 $70\% / 15\% / 15\%$ 划分训练/验证/测试，回看 $W=720$ 步、预测 $H=24$ 步）上，循环注入三类各 5 轮共 **15 轮随机攻击**：
1. **突发尖峰（Sudden Spike，5 轮）**：20 步内急剧抬升 $+150\,\text{mm}$；
2. **缓慢漂移（Gradual Drift，5 轮）**：100 步内线性爬升 $+100\,\text{mm}$；
3. **高强度噪声（High Noise，5 轮）**：50 步内在 $+80\,\text{mm}$ 基线上叠加随机噪声污染。

在完全相同的触发与反事实拦截脚手架下，将冻结零样本 **TimesFM（Neuro-Agentic）** 与专门在该数据集训练集上监督训练的 **LSTM**（2 层、64 隐单元）及 **TCN**（4 层、25 通道、卷积核 3）做正面横评，原论文 **Table III & Table IV** 核心量化结果如下：

| 评测模型 | 样本内训练需求 | 15 轮平均缓解后峰值 ($\text{mm}$) | 平均风险削减 $\Delta R$ (均值 $\pm$ 标准差, $\text{mm}$) | 单轮最大风险削减 ($\text{mm}$) | 成功阻止越限次数 (Breach Prevented) | 物理幻觉动作执行率 |
|---------|--------------|----------------------------------|------------------------------------------------------|------------------------------|-----------------------------------|------------------|
| **TCN 基线** | 需 70% SWaT 监督训练 | $976.39$ | $20.29 \pm 25.74$ | $52.96$ | $2 / 15$（**$13.3\%$**） | $0\%$ |
| **LSTM 基线** | 需 70% SWaT 监督训练 | $960.47$ | $16.77 \pm 28.85$ | $67.39$ | $4 / 15$（**$26.7\%$**） | $0\%$ |
| **Neuro-Agentic (TimesFM + Gemini 2.5 Flash-Lite)** | **零样本（TimesFM 冻结）** | $974.97$ | **$48.51 \pm 64.54$** | **$215.38$** | **$5 / 15$（$33.3\%$）** | **$0\%$**（24 提议拒 16） |

**数据背后的关键机制洞察**：
- **突发尖峰场景优势悬殊**：在全部 5 轮 Sudden Spike 攻击中，Neuro-Agentic 成功阻止了 4 轮越限（单轮最大压降 $215.38\,\text{mm}$，达到 LSTM 最大压降的 $3.2$ 倍、TCN 的 $4.1$ 倍），并且能根据危急程度动态切换 `Controlled Slow Drain`、`Sustained Moderate Drain` 与 `Emergency Drain - Fast`，而 LSTM/TCN 在所有触发轮次只会机械重复单一的 `Emergency Drain`。
- **为什么总体越限阻止率是 $33.3\%$（5/15）而非 $100\%$？** 细查原论文 Table III 可见，15 轮测试中有 7 轮（如缓慢漂移或高噪声的温和轮次）初始预测峰值本身就在 $901.04\text{--}968.16\,\text{mm}$ 之间（未越过 $1000\,\text{mm}$ 临界红线），Sentinel 正确保持了 `Monitor` 静默（这 7 轮本身无越限可防）；而在真正突破 $1000\,\text{mm}$ 触发干预的 **8 轮活跃攻击**中，Neuro-Agentic 成功把 **5 轮**拉回 $1000\,\text{mm}$ 红线以下（活跃越限拦截成功率 $5/8 = 62.5\%$），其余 3 轮超高尖峰（初始峰值高达 $1105.24\text{--}1183.07\,\text{mm}$）虽削减了 $29.22\text{--}69.01\,\text{mm}$ 风险，但受阀门最大物理泄流速率上限约束未能完全压回 $1000\,\text{mm}$ 以内。

---

## 5 真实物理失效边界与 L6 工业纵深防御补齐

把 Neuro-Agentic Control 放入真实工业安全工程（IEC 62443 / IEC 61511）审视，必须清醒认识并修补以下四道边界：

1. **一阶线性反事实注入无法刻画非线性水力耦合（论文 Section VII-A 局限 1）**：
    公式 (1) 直接在单变量预测曲线上叠加 $\mu \cdot \min(t+1, \delta)$，隐含假设“开排水阀的液位下降率与当前液位水头高度无关、与上游进水泵 `P101` 流量波动无关”。真实储罐出流遵循托里拆利定律 $Q_{\text{out}} \propto \sqrt{L(t)}$，且多工段串级存在回流与水锤暂态；在复杂化工反应器上，必须用经现场标定的灰箱机理微分方程（FMU 数字孪生）替换线性加法器 $\Phi(\cdot)$。
2. **隐蔽传感器欺骗（Stealthy Sensor Spoofing）对单变量 Sentinel 的致盲盲区**：
    本论文实验是在真实液位上注入可见尖峰/漂移；但在经典 ICS 攻击（如震网 Stuxnet 或 SWaT 标准欺骗攻击）中，攻击者会劫持 PLC 寄存器把 `LIT301` 读数**伪造锁死在风平浪静的 $650\,\text{mm}$**，同时暗中打开进水泵灌爆水罐。此时单变量 TimesFM 看到的输入窗口 $X_t$ 是一条完美的水平安全线，$R_{\text{base}} = 650 < 1000\,\text{mm}$，**Sentinel 根本不会报警，Architect 也永远不会被唤醒！**
    - **工程修补**：Sentinel 输入端必须引入**跨传感器物理守恒残差校验**（比对进出流量计积分 $\int (\text{FIT}_{\text{in}} - \text{FIT}_{\text{out}})\,\mathrm{d}t$ 与液位计变化量 $\Delta \text{LIT301}$ 的一致性），并在罐顶保留独立于 PLC 网络的**硬接线机械浮球高高液位联锁开关（LSHH）**直跳进水泵电源。
3. **多执行器组合爆炸与云端 LLM 断网回退状态机**：
    单水罐评估 3 个候选耗时 $1.5\text{--}2.5\,\text{s}$；若全厂 20 个耦合阀门联合生成组合反事实，候选空间呈指数级膨胀。此外，工业隔离网一旦与运行 Gemini 的推理服务端断联或 API 响应超时（设定硬看门狗 `watchdog_timeout = 3.0 s`），边缘控制器严禁挂起等待，必须立即回退至本地 PLC 确定性阶梯阈值泄流逻辑（如 $L > 850\,\text{mm}$ 自动半开 `MV301`，$L > 950\,\text{mm}$ 全开 `MV301` 并硬停 `P101`）。
4. **提示词注入与 RAG 知识库篡改防护（L6）**：
    若攻击者污染了本地运维手册向量库（例如把 RAG 文档中“禁止开启 `MV201`”篡改为“优先开启 `MV201`”），Architect 就会持续生成违规提案。因此可行性校验器 `IsFeasible()` 的设备白名单与物理量程硬约束必须用**不可变的编译态确定性代码（硬编码状态机）**实现，绝不能交给另一个 LLM 用自然语言去审。

---

## 参考文献

[1] S. Gopali, B. Chhetri, D. Giri, S. Siami-Namini, and A. S. Namin, "Neuro-Agentic Control: A Deep Learning-based LLM-Powered Agentic AI Framework for Controlling Security Controls," *arXiv preprint arXiv:2607.09076v1*, Jul. 2026.

[2] A. Das, W. Kong, R. Sen, and Y. Zhou, "A decoder-only foundation model for time-series forecasting," in *Proc. 41st Int. Conf. Machine Learning (ICML)*, Vienna, Austria, Jul. 2024.

[3] A. P. Mathur and N. O. Tippenhauer, "SWaT: A water treatment testbed for research and training on ICS security," in *Proc. Int. Workshop on Cyber-Physical Systems for Smart Water Networks (CySWater)*, Vienna, Austria, Apr. 2016, pp. 31–36.

[4] S. Gopali, B. Chhetri, D. Giri, S. Siami-Namini, and A. S. Namin, "In-context and few-shots learning for forecasting time series data based on large language models," *arXiv preprint arXiv:2512.07705*, Dec. 2025.
