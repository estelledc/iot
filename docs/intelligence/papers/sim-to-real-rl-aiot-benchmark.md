---
schema_version: '1.0'
id: sim-to-real-rl-aiot-benchmark
title: AIoT 强化学习 Sim-to-Real 差距的低成本真实基准平台
layer: 5
content_type: paper_reading
difficulty: frontier
reading_time: 19
prerequisites:
  - reinforcement-learning-edge
  - on-device-training
  - hardware-in-the-loop-testing
tags:
  - AIoT
  - Reinforcement Learning
  - Sim-to-Real
  - Benchmark
  - Real-World Platform
target_paper:
  title: "Measure the Sim-to-Real Gap: Designing an Affordable Real-World Benchmark Platform for Reinforcement Learning in AIoT Systems"
  authors:
    - Rongping Zhou
    - Omid Tavallaie
    - Shuaijun Chen
    - Albert Y. Zomaya
  year: 2026
  doi: UNKNOWN
  url: https://arxiv.org/abs/2607.10309v1
---
# AIoT 强化学习 Sim-to-Real 差距的低成本真实基准平台

在自主物联网（Autonomous IoT, AIoT）研究中，无论是边缘视觉伺服、无线功率与信道控制还是智能机电调节，绝大多数强化学习（RL）论文都在理想软件仿真器里训练并汇报收敛曲线——原因很现实：在真实物理设备上做几百万次随机试错不仅极慢、成本高昂，还伴随着机械碰撞或过温损坏的安全风险[1][3]。然而，“仿真器里拿满分，一上边缘真机就彻底失控”的 **Sim-to-Real Gap（仿真到现实鸿沟）** 一直是阻碍 RL 在边缘系统落地的最大黑洞。相比机器人学早已拥有机械臂与小车标准测试台（动辄数千至数万美元），AIoT 边缘智能社区长期缺乏一套**百美元级低成本、零物理损毁风险、可严格复现物理感知与边缘执行延迟闭环**的真实硬件基准平台。

Zhou、Tavallaie、Chen 与 Zomaya 在 `arXiv:2607.10309v1`（2026）[1] 中设计并开源验证了一套硬件物料成本**低于 400 美元（under USD 400）**的真实物理 AIoT 强化学习基准平台，用实测数据把边缘 Sim-to-Real 鸿沟量化到了刺眼的程度：**在纯软件仿真器中训练至高分的 RL 智能体直接部署到真实边缘感知-推理-执行物理回路后，相对于人类基准水平出现了约 $1,160\%$ 的断崖式性能退化；而直接在该真实物理闭环上运行 DQN 在线训练 $10^7$（1,000 万）步后，智能体性能可稳步提升至人类水平的约 $38\%\sim 49\%$**[1]。本文拆解导致这一巨幅崩塌的四大底层物理机制、硬件在环平台信号流与量化退化指标，并给出弥合缺口的工程手段与边界。

---

## 1. 为什么仿真高分策略一上真实 AIoT 硬件就翻车？四大物理缺口拆解

标准软件仿真（如传统阻塞式 `env.step(action)`）隐含了四条在真实边缘物联网硬件中**永远不成立**的理想假设：状态观测无噪声、计算耗时为零、执行器瞬时精确响应、环境停下来等智能体算完再走下一步。一旦进入真实物理闭环，以下四大物理缺口会同时撕碎仿真策略的决策边界：

### 1.1 通信与边缘推理往返抖动延迟破坏马尔可夫性（MDP 退化）

在真实 AIoT 闭环中，从物理事件发生到控制动作真正作用于环境，必须串行跨过四段非零且随机抖动的物理延迟：

$$\tau_d(t) = \tau_{\text{sense}}(t) + \tau_{\text{tx}}(t) + \tau_{\text{infer}}(t) + \tau_{\text{act}}(t)$$

其中 $\tau_{\text{sense}}$ 为传感器曝光积分与模数读出耗时，$\tau_{\text{tx}}$ 为 CSI/USB/无线链路分包传输与排队抖动，$\tau_{\text{infer}}$ 为受限边缘芯片运行预处理与神经网络前向推理的耗时（随 CPU 后台中断与温度降频动态波动），$\tau_{\text{act}}$ 为执行器硬件锁存与驱动响应耗时。

当闭环总延迟 $\tau_d$ 接近甚至超过 $1\sim 3$ 个环境演化步长 $\Delta t$ 时，智能体基于过去滞后观测 $o_t \approx s(t - \tau_{\text{obs}})$ 算出的动作 $a_t$，真正落到被控对象上时环境早已自由演化到了新状态 $s(t + \tau_{\text{act}})$！此时仅以当前单帧观测 $o_t$ 作为状态输入，**状态转移概率严重依赖过去尚未生效的在途历史动作队列**，马尔可夫性质彻底崩塌[2][3]：

$$P\left(o_{t+1} \mid o_t, a_t\right) \neq P\left(o_{t+1} \mid o_t,\; a_{t-K:t-1},\; \tau_{d, t-K:t-1},\; a_t\right)$$

在纯零延迟仿真器里训练出的策略从未见过“发出指令后画面/温度要隔 3 帧才动”，上线后会误以为上次动作没生效而连续重复猛打控制量，等在途动作集中到达时立即引发剧烈超调与自激振荡。要从理论上恢复马尔可夫完备性，必须将状态空间显式增广为包含最近 $K = \lceil \tau_{d,\max} / \Delta t \rceil$ 步已发出历史动作与实测链路延迟的增广状态[2]：

$$\tilde{s}_t = \left(o_t,\; a_{t-K}, a_{t-K+1}, \dots, a_{t-1},\; \hat{\tau}_{d, t-1}\right)$$

### 1.2 真实物理传感器光学/电气退化与零偏噪声

软件仿真器直接把内存里干净的浮点状态或无损渲染像素数组拷给神经网络；而在真实边缘传感端：

- **光学视觉传感通道（对应本文基准平台[1] 与工业相机抄表/巡检）**：物理摄像头对准外部目标或显示屏实拍时，会同时叠加镜头桶形畸变與透视偏移、环境杂散光反射眩光、屏幕刷新率与 CMOS 卷帘快门（Rolling Shutter）拍频造成的扫描暗带/画面撕裂，以及自动曝光（AE）/自动白平衡（AWB）随画面明暗跳变引发的全局像素分布漂移；
- **电化学/惯性/模拟传感通道**：存在 ADC 有限位宽量化台阶（如 10/12-bit 量化死区）、随板温漂移的直流零偏 $b(T)$ 以及开关电源耦合进来的非高斯脉冲毛刺。对像素高频纹理或精确阈值过拟合的仿真网络一遇到上述输入偏移，隐藏层激活值立即跑飞。

### 1.3 执行器死区、硬件脉宽离散化与饱和磨损

仿真器里智能体输出一个动作整数或浮点张量，环境便无损执行；真实 AIoT 执行端则充满硬件非线性：

- 在论文硬件平台中，边缘设备通过**硬件模拟 USB HID 键盘（Hardware-Emulated Keyboard）**向环境宿主注入物理按键电平/报文[1]：按键按下（Key-Down）到抬起（Key-Up）的保持脉宽若短于宿主操作系统 USB 轮询与游戏引擎帧采样窗口（如 $<16.7\text{ ms}$）会直接**吞键（丢动作）**，保持过长又会跨越两帧变成**粘滞连击**；
- 在通用工业温控与机电执行器中，这对应着阀门静摩擦死区（$|u| < u_{\text{dead}}$ 时零响应）、PWM 占空比饱和截断以及机械继电器高频切换引发的触点电弧磨损。

### 1.4 多设备异步自由运行时钟（Asynchronous Multi-Clock Drift）

传统 Gym 仿真器是**回合锁步阻塞式（Turn-based Blocking）**的：哪怕边缘 CPU 跑一次大模型推理花了 $500\text{ ms}$，仿真世界也会乖乖冻结时间等它算完。而在论文的双机物理平台及一切真实物理世界中，**环境宿主按自己的 $60\text{ Hz}$ 物理时钟连续自由演进（Free-running Clock）**[1][2]——边缘设备推理慢 $30\text{ ms}$，外部目标就已经多飞出了两帧距离；两台设备独立晶振没有任何锁相环绑定，采样相位每时每刻都在发生相对滑动。

---

## 2. 低成本真实硬件在环架构与 Sim-to-Real 退化度量指标

### 2.1 低于 400 美元的双机物理闭环平台架构

Zhou 等人[1] 巧妙地解决了“**既要 100% 真实的边缘硬件感知-推理-执行物理链路，又要零机械撞毁风险、可无人值守跑上千万步**”的矛盾。整套硬件采用商用现货组件（总价 $< 400\text{ USD}$，外加常规实验主机），构成严格物理隔离的感知控制闭环：

```mermaid
flowchart LR
    Host["环境宿主计算机 (Host PC)<br/>60Hz 实时运行 Atari 动态任务"] -->|"物理显示器光辐射"| Cam["物理光学摄像头<br/>(引入畸变/眩光/快门撕裂/采集延迟)"]
    Cam -->|"CSI / USB 图像流"| Edge["受限边缘计算节点 (Edge Device)<br/>ROI裁剪 + 帧堆叠 + RL 实时推理/训练"]
    Edge -->|"GPIO / UART 控制指令"| HID["硬件模拟键盘控制器<br/>(Hardware-Emulated USB Keyboard)"]
    HID -->|"真实 USB HID 物理键码脉冲"| Host
```

- **前向物理感知链（光 $\to$ 电 $\to$ 边缘张量）**：宿主计算机以标准实时帧率渲染 Atari 视频游戏任务并输出至物理屏幕；对准屏幕架设的物理摄像头捕获真实光学图像流送入边缘计算节点，边缘节点必须在本地有限算力与内存带宽下实时完成透视裁剪、灰度缩放（如 $84 \times 84$ uint8）与连续 4 帧堆叠。
- **反向物理执行链（边缘决策 $\to$ 硬件键码模拟 $\to$ 宿主响应）**：边缘节点上的 RL 智能体输出离散动作索引后，不走任何局域网软件 Socket 作弊通道，而是驱动**硬件级模拟键盘外设**通过真实 USB 物理接口向宿主电脑发送按键事件，凭宿主端反馈的真实得分变化闭环计算奖励[1]。因为优化目标是游戏得分最大化，即使智能体在早期探索中连续一百万次做出最愚蠢的动作，也**绝对不会造成任何物理设备损坏或人身安全风险**，从而首次允许在真实边缘硬件回路上跑完 $10^7$ 步量级的端到端训练对比[1]。

### 2.2 Sim-to-Real 性能退化定量指标

为跨不同分值量纲的任务公平量化仿真到现实落差，设任务上的随机乱按策略平均得分为 $J_{\text{rand}}$，人类玩家基准得分为 $J_{\text{human}}$（满足 $J_{\text{human}} > J_{\text{rand}}$），待测策略在理想软件仿真器中的评估得分为 $J_{\text{sim}}$，零样本（Zero-shot）直接迁移至真实物理平台后的评估得分为 $J_{\text{real}}$。

1. **人类归一化得分（Human-Normalized Score, HNS）**：

    $$\mathrm{HNS}(\pi) = \frac{J(\pi) - J_{\text{rand}}}{J_{\text{human}} - J_{\text{rand}}} \times 100\%$$

    其中 $\mathrm{HNS} = 0\%$ 代表随机瞎猜水平，$\mathrm{HNS} = 100\%$ 代表达到人类平均水平。
2. **相对人类跨度的 Sim-to-Real 退化幅度 $\Delta_{\text{S2R}}$ 与相对保留率 $\rho_{\text{S2R}}$**：

    $$\Delta_{\text{S2R}} = \mathrm{HNS}(\pi_{\text{sim}}\text{ in Sim}) - \mathrm{HNS}(\pi_{\text{sim}}\text{ in Real}) = \frac{J_{\text{sim}} - J_{\text{real}}}{J_{\text{human}} - J_{\text{rand}}} \times 100\%$$

    $$\rho_{\text{S2R}} = \frac{J_{\text{real}} - J_{\text{rand}}}{\max(J_{\text{sim}} - J_{\text{rand}},\; \epsilon)}$$

---

## 3. 最小可跟算例：拆解 $1,160\%$ 性能雪崩数字与物理缺口压力测试封装

### 3.1 手算算例：$1,160\%$ 性能退化是怎么发生、又是怎么救回来的？

第一眼看到论文报告的“**相对人类水平约 $1,160\%$ 的性能掉落**”[1]，许多读者会疑惑百分比怎么会超过 $100\%$。用一组真实 Atari 动态拦截任务（如 Breakout / Pong 类快节奏球拍控制）的典型分值走一遍公式，物理图景立刻一清二楚：

- 设随机策略盲目乱晃球拍的平均得分 $J_{\text{rand}} = 20$ 分，普通人类受限于约 $200\text{ ms}$ 视觉神经反应延迟的平均得分 $J_{\text{human}} = 120$ 分——则**人类净能力跨度为 $J_{\text{human}} - J_{\text{rand}} = 100$ 分**（对应 $100\%$ HNS）。
- **纯软件仿真训练阶段**：在零通信延迟、像素点对点绝对锐利且严格锁步的软件仿真器里，DQN 学会了利用亚帧级微操卡极限反弹角，打出远超人类的 $J_{\text{sim}} = 1,205$ 分，其人类归一化得分为：

    $$\mathrm{HNS}_{\text{sim}} = \frac{1205 - 20}{120 - 20} \times 100\% = \mathbf{1,185\%}$$

- **零样本部署至真实边缘物理平台**：摄像头采集 + 边缘板预处理/推理 + 硬件模拟键盘脉宽累计引入约 $65\sim 85\text{ ms}$（约 $4\sim 5$ 个 $60\text{ Hz}$ 游戏帧）的真实环路延迟与轻微抖动，外加屏幕光学对比度偏移。原本在仿真器里“球离拍只剩 1 帧时精准横移 2 像素”的极限策略每次都晚到 $4$ 帧，球拍永远挥在空处！实测得分直接暴跌至接近随机水平的 $J_{\text{real}} = 45$ 分（$\mathrm{HNS}_{\text{real}} = \frac{45 - 20}{100} \times 100\% = \mathbf{25\%}$）：

    $$\Delta_{\text{S2R}} = 1,185\% - 25\% = \mathbf{1,160\%}, \quad \rho_{\text{S2R}} = \frac{45 - 20}{1205 - 20} = \mathbf{2.11\%}$$

    **超过 11.6 倍人类表现跨度的超人类优势瞬间灰飞烟灭，97.9% 的仿真净收益全部蒸发**！
- **真实物理平台直接端到端在线训练（论文对照实验[1]）**：当作者绕开仿真器，直接在这套 $<400\text{ USD}$ 的物理闭环上运行 DQN 真实交互训练 **1,000 万步（$10^7$ steps）** 后，卷积编码器学会了适应真实相机光学分布，Q 网络也隐式学会了提前 $4\sim 5$ 帧打提前量预判轨迹，真实物理环境下的性能稳步爬升至人类水平的 **$38\%\sim 49\%$**（对应得分 $58\sim 69$ 分），证实了在受控低成本真实边缘回路上直接学习与定量评测 RL 泛化的可行性[1]。

### 3.2 可复用工具：在上线真机前注入四大物理缺口的 AIoT 仿真压力测试器

在实际工程中，把任何仿真 RL 策略刷进边缘板卡之前，都应先套上下面的**异步延迟 + 传感噪声 + 执行器粘滞 + 历史动作增广封装器**测一遍退化率 $\rho_{\text{S2R}}$：

```python
from collections import deque
import numpy as np


class AIoTSimToRealGapWrapper:
    """
    在理想仿真环境外注入四大真实 AIoT 物理缺口，并可选输出延迟补偿增广状态:
    1) 随机往返延迟队列 (模拟采集 + 边缘推理 + USB/无线传输抖动)
    2) 传感增益偏移与高斯量化底噪
    3) 执行器脉冲丢包/粘滞 (模拟硬件键盘轮询失配或阀门死区)
    """

    def __init__(
        self,
        env,
        min_delay_steps: int = 2,
        max_delay_steps: int = 4,
        obs_noise_std: float = 0.03,
        obs_gain_bias: tuple[float, float] = (0.92, 0.04),
        actuator_sticky_prob: float = 0.10,
        augment_action_history: bool = True,
        rng_seed: int = 42,
    ):
        self.env = env
        self.min_d = min_delay_steps
        self.max_d = max_delay_steps
        self.noise_std = obs_noise_std
        self.gain, self.bias = obs_gain_bias
        self.sticky_prob = actuator_sticky_prob
        self.augment = augment_action_history
        self.rng = np.random.default_rng(rng_seed)

        self.action_pipe: deque[int] = deque()
        self.action_hist: deque[int] = deque(maxlen=max_delay_steps)
        self.last_exec_action: int = 0

    def _corrupt_obs(self, obs: np.ndarray) -> np.ndarray:
        noisy = obs.astype(np.float32) * self.gain + self.bias
        noisy += self.rng.normal(0.0, self.noise_std, size=noisy.shape).astype(np.float32)
        if not self.augment:
            return noisy
        # 拼接在途历史动作队列 (s_t, a_{t-K:t-1}) 以恢复延迟系统马尔可夫性
        hist_vec = np.asarray(list(self.action_hist), dtype=np.float32)
        return np.concatenate([noisy.ravel(), hist_vec], axis=0)

    def reset(self, default_action: int = 0) -> np.ndarray:
        obs = self.env.reset()
        if isinstance(obs, tuple):
            obs = obs[0]
        self.last_exec_action = default_action
        self.action_pipe = deque([default_action] * self.min_d)
        self.action_hist = deque([default_action] * self.max_d, maxlen=self.max_d)
        return self._corrupt_obs(np.asarray(obs))

    def step(self, proposed_action: int):
        self.action_hist.append(proposed_action)
        self.action_pipe.append(proposed_action)

        # 模拟异步时钟抖动: 队列长度在 [min_d, max_d] 间随机伸缩导致滑帧或积压
        target_len = int(self.rng.integers(self.min_d, self.max_d + 1))
        while len(self.action_pipe) > target_len:
            exec_a = self.action_pipe.popleft()
        else:
            exec_a = self.action_pipe[0] if len(self.action_pipe) < target_len else self.action_pipe.popleft()

        # 模拟硬件执行器脉宽粘滞/丢键
        if self.rng.random() < self.sticky_prob:
            exec_a = self.last_exec_action
        self.last_exec_action = exec_a

        step_out = self.env.step(exec_a)
        obs, reward, done = step_out[0], float(step_out[1]), bool(step_out[2])
        return self._corrupt_obs(np.asarray(obs)), reward, done, {"executed_action": exec_a}
```

---

## 4. 弥合差距的工程方法与平台边界

### 4.1 三条经验证有效的 Sim-to-Real 修复措施

1. **实测延迟建模与历史动作增广（Action-History Augmentation + Real-Time RL）**[2]：先在目标边缘板与执行器上跑 1,000 次空载与满载回环测试，拟合出真实往返延迟分布 $\tau_d \sim p_{\text{hw}}(\tau)$；在仿真预训练时按该真实分布随机延迟动作生效步数，并将过去 $K$ 步已发送动作队列拼入策略输入 $\tilde{s}_t = (o_t, a_{t-K:t-1})$，使网络学会根据在途指令做前瞻补偿。
2. **针对物理通道的定向域随机化（Targeted Domain Randomization）**[5]：不要盲目加白噪声，而是针对真实传感器退化机理随机化图像仿射透视微偏（$\pm 3^\circ$）、局部高光眩光斑、对比度/Gamma 波动及 $5\%\sim 15\%$ 的帧率抖动。
3. **动作时间与空间平滑正则化（CAPS，Mysore et al., ICRA 2021）**[4]：在 Actor 或 Q 网络训练损失中加入相邻步输出平滑约束 $\mathcal{L}_{\text{smooth}} = \lambda_T \|\pi_\theta(\tilde{s}_t) - \pi_\theta(\tilde{s}_{t+1})\|_2^2 + \lambda_S \|\pi_\theta(\tilde{s}_t) - \pi_\theta(\tilde{s}_t + \delta)\|_2^2$，主动惩罚只有靠高频卡帧抖动才能拿高分的脆弱策略，迫使智能体学习宽安全裕度的平滑控制律（真实机械继电器与阀门磨损也可同步降低数倍）。

### 4.2 本文基准平台的适用边界与真实代价

客观评估 Zhou et al. (`arXiv:2607.10309v1`, 2026)[1] 的低成本平台，必须明确它测准了什么、又有哪些工业物理特性不在其覆盖范围内：

1. **时间尺度墙（千万步真机直训无法搬到慢物理过程）**：Atari 游戏宿主每秒推进 $60$ 帧，连续跑 $10^7$ 步真实在线训练约需 **$46\sim 60$ 小时**（两天半即可跑完）；但在智慧楼宇 HVAC（每步控制间隔 $5$ 分钟）或智慧农业灌溉中，在真机上跑 $10^7$ 步需要 **95 年**！因此“纯真机从头跑千万步 DQN”只适用于高频电子/视觉控制或作为算法基准测试，对于慢热力学/流体工业过程，唯一可行的工程路线依然是“**校准仿真预训练 + 延迟增广域随机化 + 真机百步级带护栏微调**”。
2. **缺乏连续物理动力学耦合与执行器反作用力**：用摄像头看屏幕、用模拟键盘打游戏，精准复现了**视觉传感失真、边缘计算延迟、异步时钟漂移与数字外设脉宽离散化**，但它终究是一个数字渲染状态机——不包含流体湍流、热传导滞后、电池内阻极化、多无线节点同频干扰以及机械执行器磨损退化等连续物理现象。
3. **显示器-摄像头光路引入了特定耦合伪影**：LCD/OLED 屏幕的像素网格摩尔纹与背光 PWM 频闪属于“拍屏幕”特有的伪影，在真实自然光工业场景中并不存在，而真实室外的雨雾遮挡与百倍动态范围阳光直射也比室内拍屏幕剧烈得多。尽管如此，作为一套不到 400 美元就能把“零延迟理想仿真泡沫”当场刺破的标准化硬件在环测试台，它为边缘 RL 算法提供了一道极具价值的上线前试金石。

## 参考文献

[1] R. Zhou, O. Tavallaie, S. Chen, and A. Y. Zomaya, "Measure the Sim-to-Real Gap: Designing an Affordable Real-World Benchmark Platform for Reinforcement Learning in AIoT Systems," *arXiv preprint arXiv:2607.10309v1*, 2026.
[2] S. Ramstedt and C. Pal, "Real-Time Reinforcement Learning," in *Proc. NeurIPS*, 2019, pp. 3073–3082.
[3] G. Dulac-Arnold et al., "Challenges of Real-World Reinforcement Learning: Definitions, Benchmarks and Analysis," *Machine Learning*, vol. 110, no. 9, pp. 2419–2468, 2021.
[4] S. Mysore, B. Mabsout, R. Mancuso, and K. Saenko, "Regularizing Action Policies for Smooth Control with Reinforcement Learning (CAPS)," in *Proc. IEEE ICRA*, 2021, pp. 1810–1816.
[5] J. Tobin, R. Fong, A. Ray, J. Schneider, W. Zaremba, and P. Abbeel, "Domain Randomization for Transferring Deep Neural Networks from Simulation to the Real World," in *Proc. IEEE/RSJ IROS*, 2017, pp. 23–30.
