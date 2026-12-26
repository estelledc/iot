---
schema_version: '1.0'
id: privacy-computing-tee-fl
title: 隐私计算：TEE 加联邦学习联合方案
layer: 5
content_type: technical_analysis
difficulty: intermediate
reading_time: 24
prerequisites:
  - federated-learning-iot
  - async-federated-learning
  - continual-learning-edge
tags:
- TEE
- 联邦学习
- 安全聚合
- 差分隐私
- TrustZone
- SGX
- 梯度泄露
---
# 隐私计算：TEE 加联邦学习联合方案

## 1. 为什么“原始数据不出设备”防不住梯度反演，纯密码学又压垮边缘？

标准联邦学习（FedAvg）[1] 只把原始传感样本留在终端，却将明文梯度或参数差值 $\Delta_k = w^t - w_k^{(t, E)} \in \mathbb{R}^d$ 直接发给聚合服务器，同时把最新全局模型明文下发给所有参与终端。在真实威胁模型下，这两条明文链路存在三个直接泄密与破坏口：

1. **半诚实服务器的梯度反演重建（Gradient Inversion）**：**DLG**（Zhu et al., NeurIPS 2019）[3] 与 **Inverting Gradients**（Geiping et al., NeurIPS 2020）[4] 证明，服务器拿到单台客户端上传的明文梯度 $g_k = \nabla_w \ell(f_w(x), y)$ 后，只需随机初始化一张虚拟输入 $\hat{x}$ 与虚拟标签 $\hat{y}$，通过 L-BFGS 最小化虚拟梯度与真实梯度的距离（$\|\nabla_w \ell(f_w(\hat{x}), \hat{y}) - g_k\|_2^2$ 或余弦距离），在小批量（$B = 1 \sim 8$）下仅需几百步迭代，就能在像素级/波形级还原出家庭摄像头的室内画面、声纹片段或医疗生理曲线。全连接层首层权重对输入 $x$ 的梯度 $\frac{\partial \mathcal{L}}{\partial W_1} = \frac{\partial \mathcal{L}}{\partial z_1} x^\top$ 甚至可以直接解析除出单样本原始输入 $x = \big(\frac{\partial \mathcal{L}}{\partial z_{1,i}}\big)^{-1} \frac{\partial \mathcal{L}}{\partial W_{1,i,:}}$！
2. **不可信端侧的白盒推理与模型窃取**：下发到野外无人值守边缘盒的明文模型可被物理拆焊 Flash 提取商业核心权重，并针对历史轮次全局模型变化发起**成员推断攻击（Membership Inference Attack, MIA）**，判断特定患者或特定故障批次是否参与过训练。
3. **恶意终端投毒与纯密码学安全聚合的死结**：若采用全同态加密（HE，如 Paillier / CKKS），密文体积膨胀 $10\times \sim 100\times$ 且单轮加解密耗时飙至数十秒，MCU 与电池网关根本跑不动；若采用轻量密码学**安全聚合（SecAgg）**[2]，虽然服务器看不见单方明文，但也因此**无法检查单个客户端梯度的范数或余弦异常**——只要混入 1 台被劫持的恶意传感器上传放大 $10^4$ 倍的垃圾数值，就会在密态求和后直接毁掉整轮全局模型！

将**硬件可信执行环境（Trusted Execution Environment, TEE）**与安全聚合、差分隐私（DP）协同组合，正是为了在**接近明文计算的开销下同时保住“个体梯度不可见”与“飞地内抗投毒检验”**[5, 7]。

---

## 2. 密码学安全聚合（SecAgg）成对掩码抵消机制与弱网瓶颈

在剖析 TEE 之前，必须先算清纯软件密码学基线 **SecAgg**（Bonawitz et al., ACM CCS 2017）[2] 是怎么在不信服务器的前提下算出精确总和的：

- **输入**：本轮在线客户端集合 $\mathcal{U}$（大小 $m = |\mathcal{U}|$），每台设备 $u \in \mathcal{U}$ 将 $d$ 维浮点更新定点量化到有限模数环，记为向量 $x_u \in \mathbb{Z}_R^d$。
- **成对伪随机掩码叠加**：任意两台设备 $(u, v)$ 通过 Diffie-Hellman 密钥交换协商出只有彼此知道的 $256\text{-bit}$ 共享种子 $s_{u,v} = s_{v,u}$（绝不需要在线传输 $d$ 维掩码！），各自在本地喂入密码学伪随机数生成器 $\text{PRG}(s_{u,v}) \in \mathbb{Z}_R^d$ 展开成 $d$ 维掩码向量；外加设备自盲化随机种子 $b_u$（防止服务器串通 $m-1$ 台设备围猎最后 1 台），设备 $u$ 上传加掩码后的密态向量 $y_u \in \mathbb{Z}_R^d$：

$$
y_u = \left( x_u + \text{PRG}(b_u) + \sum_{v \in \mathcal{U},\, u < v} \text{PRG}(s_{u,v}) - \sum_{v \in \mathcal{U},\, u > v} \text{PRG}(s_{u,v}) \right) \bmod R
$$

- **聚合态精确代数抵消**：服务器把收到的全部 $y_u$ 相加，所有成对项 $(+\text{PRG}(s_{u,v}) - \text{PRG}(s_{u,v}))$ 严格正负抵消为零：

$$
\sum_{u \in \mathcal{U}} y_u \equiv \left( \sum_{u \in \mathcal{U}} x_u + \sum_{u \in \mathcal{U}} \text{PRG}(b_u) \right) \bmod R
$$

提前在握手轮中，每台设备已将自己的 $b_u$ 与所有 $s_{u,v}$ 通过 Shamir $(t, m)$-门限秘密共享拆成 $m$ 份分片交给同伴。求和轮若设备 $u$ 正常存活，同伴交出 $b_u$ 的分片助服务器剥离 $\text{PRG}(b_u)$；若设备 $w$ **中途掉线**，$y_w$ 未送达导致其成对掩码残留在存活者总和里，同伴则改交 $s_{u,w}$ 的分片（绝不交 $b_w$ 分片！）助服务器精确扣除掉线者的残留掩码，最终输出无损聚合总和 $\sum_{u \in \mathcal{U}_{\text{alive}}} x_u \bmod R$。

**SecAgg 在 IoT 弱网中的两大硬伤**：
1. 单轮聚合需要 **4 轮严格顺序握手交互**，服务端通信复杂度 $O(m^2 + m d)$，客户端计算复杂度 $O(m^2 + m d)$（每台设备要跑 $m$ 次 $d$ 维 PRG 展开）；在频繁断连的蜂窝/无线传感网中，如果在第 3 轮恢复掩码期间又有新一批节点掉线，整轮协议直接流产。
2. 密态下服务器对单个 $x_u$ 完全失明，无法直接执行 $\ell_2$ 裁剪或拜占庭鲁棒过滤（除非引入极其昂贵的零知识范围证明 Bulletproofs / RoFL）。

---

## 3. 硬件 TEE（ARM TrustZone & Intel SGX）内存预算与分层保护架构

TEE 通过 CPU 硬件级内存访问隔离与总线加密，在同一颗物理芯片上划出一块**连宿主机 root 操作系统、Hypervisor 和机房物理内存探针都无法读取明文的飞地（Enclave / Secure World）**[6, 7]。

### 3.1 边缘与服务端主流 TEE 的真实物理内存死线

不能把 TEE 当成无限容量的黑盒——硬件安全内存极其昂贵且严受芯片架构限制：

| 硬件平台 | 隔离机制 | 安全内存物理死线与页面交换代价 | 远程证明（Remote Attestation） | 典型联邦角色 |
| --- | --- | --- | --- | --- |
| **ARM TrustZone**（Cortex-A / Cortex-M23/M33） | 物理总线 NS 位切分 Normal World (REE) 与 Secure World (TEE / OP-TEE) | 嵌入式 SoC 划给 Secure DRAM/SRAM 通常仅 **$4\text{ MB} \sim 32\text{ MB}$**，基本无安全换页，超限直接分配失败 OOM | 依赖板级 RoT / PSA 认证（缺乏统一跨厂商标准公网验证链，需配合 IETF RATS[10]） | **端侧敏感层本地训练与模型防窃取**[5] |
| **Intel SGX（第 1/2 代边缘工控/微服务器）** | 进程级用户态飞地（Enclave）+ 内存加密引擎（MEE） | SGX1 保留内存 $128\text{ MB}$，扣除元数据后**可用飞地页缓存（EPC）仅约 $93\text{ MB}$**！超出 $93\text{ MB}$ 触发 OS 受控 EPC 页面换入换出（`EWB`/`ELDU` 重算 AES-GCM 与完整性树），**吞吐暴跌 $2\times \sim 10\times$ 以上**！（仅新代 Xeon Scalable Ice Lake+ 才放宽至数十 GB 且去除了完整性防重放树） | 硬件 ECDSA / EPID 签名飞地代码度量 `MRENCLAVE`，可由客户端独立密码学校验 | **服务端/汇聚网关密态解密、抗投毒过滤与安全聚合**[5, 7] |

### 3.2 只保护聚合态与指定敏感层：把几十 MB 模型塞进几 MB 安全内存

既然端侧 TrustZone 只有几 MB ~ 十几 MB 安全内存，服务端老款边缘 SGX 只有 $93\text{ MB}$ EPC，怎么训深度网络？工程上严格采用**最小受保护状态切分**：

1. **服务端飞地“流式分块原地累加”（Chunked Streaming Aggregation）**：
   - 客户端先通过远程证明确认服务端 SGX 飞地内运行的是开源经审计的聚合代码（核对 `MRENCLAVE` 哈希），随后直接与**飞地内部生成的临时公钥**建立 TLS / ECDH 信道，上传 AES-GCM 加密的更新密文（宿主机 OS 只能看到密文）。
   - 飞地**绝不同时解密驻留全部 $m$ 台客户端的完整模型**！将 $d$ 维模型按固定块大小（如 $1\text{ MB} = 2.62 \times 10^5$ 个 FP32 参数）分块：每次只将 1 台客户端的当前密文块拷入飞地解密 $\to$ 校验数值合法性与累计范数裁剪 $\to$ 原地加进飞地内唯一的全局累加块张量 $\to$ **立刻覆写清零单客户端明文缓冲**。无论并发客户端是 $m = 20$ 还是 $m = 5,000$，飞地峰值 EPC 内存恒定为 $O(\text{ChunkSize})$！
2. **端侧 TrustZone“逐层贪心训练 / 仅保护首末敏感层”（PPFL, Mo et al., ACM MobiSys 2021）**[5]：
   - 梯度反演与成员推断的信息泄露高度集中在**直接接触原始传感器的最浅层**与**直接绑定类别语义的最末分类层**。
   - **PPFL** 在客户端 ARM TrustZone（OP-TEE）与服务端 Intel SGX 双端 TEE 架构下，针对端侧飞地装不下整网反向激活图的死结，提出**逐层贪心训练（Greedy Layer-wise Training）**：每次仅把当前待训的 1 层（附带一个微型辅助分类头）装入几 MB 的 TrustZone Secure World 训练至收敛，冻结后移出，把脱敏后的中间特征传给下一层继续在飞地内单层训练。
   - **一手实测开销（MobiSys 2021 原文实验）**[5]：在树莓派/移动 ARM TrustZone 硬件上，PPFL 成功抵御数据重建（DRA）、属性推断（PIA）与成员推断（MIA）三类攻击，达到与整网明文 FL 持平的模型精度，所需通信轮数降至 $0.54\times$，客户端仅付出最高约 **$15\%$ CPU 时间、$18\%$ 内存与 $21\%$ 额外能耗**。

---

## 4. 最小可跟手算账本：SGX EPC 内存预算与“TEE + 中心差分隐私”噪声红利

**场景设定**：50 台园区医疗/工业边缘网关（$m = 50$）协同训练 ResNet-18（参数量 $d = 11.69 \times 10^6$，FP32 单模型体积 **$46.76\text{ MB}$**），汇聚服务器为一台搭载 SGX1（可用 EPC 上限 **$93.0\text{ MB}$**）的边缘工控服务器。

### 4.1 飞地内存账本：朴素批加载 vs 4 MB 流式分块

- **错误做法（全量解密入飞地后求平均 + 算 Krum 距离）**：
  同时在飞地内驻留 50 个客户端明文更新张量 + 1 个全局张量 + Gramine/OpenEnclave 运行时开销（约 $16\text{ MB}$）：

$$
M_{\text{naive}} = (50 + 1) \times 46.76\text{ MB} + 16\text{ MB} = \mathbf{2,400.76\text{ MB}} \gg 93.0\text{ MB}
$$

超出物理 EPC 上限 **$25.8\times$**！每次跨客户端遍历都会引发数万次 4 KB EPC 页面加密换入换出，单轮原本几十毫秒的向量加法恶化至数十秒。

- **正确做法（两遍流式 $4\text{ MB}$ 分块聚合 + 飞地内 $\ell_2$ 裁剪）**：
  将 $46.76\text{ MB}$ 切分为 12 个最大 $4.0\text{ MB}$ 的密文块（每块带独立 AES-GCM Nonce 与 Tag）：
  - 第 1 遍流式扫描：逐客户端逐块拷入飞地 $4\text{ MB}$ 解密缓冲累加平方和，算出每台客户端的全局更新范数 $\|\Delta_k\|_2$（50 个标量仅占 **$200\text{ Bytes}$**！）并计算裁剪系数 $\gamma_k = \min(1.0, C_{\text{clip}} / \|\Delta_k\|_2)$；
  - 第 2 遍流式聚合：按块遍历 $b = 1 \dots 12$，飞地内仅分配 1 个 $4.0\text{ MB}$ 块累加器 + 1 个 $4.0\text{ MB}$ 单客户端解密槽，把 50 台设备的第 $b$ 块依次解密乘上 $\gamma_k$ 累加完，注入高斯噪声并输出第 $b$ 块新全局模型。
  - **峰值 EPC 物理占用**：

$$
M_{\text{stream}} = \underbrace{4.0\text{ MB}}_{\text{块累加器}} + \underbrace{4.0\text{ MB}}_{\text{单客户端解密槽}} + \underbrace{16.0\text{ MB}}_{\text{运行时与密码库}} = \mathbf{24.0\text{ MB}} < 93.0\text{ MB}
$$

**全程零 EPC 页面交换**，通信体积仅增加每块 $28\text{ Bytes}$ 的 AES-GCM 头部（膨胀率 $< 0.001\%$），且在保护个体明文不外泄的同时拦截了异常大范数投毒客户端！

### 4.2 差分隐私噪声账本：为什么“TEE 内中心加噪”比“端侧本地加噪”方差小 $m$ 倍？

仅靠 TEE 聚合虽然藏住了单台设备的 $\Delta_k$，但最终广播出去的全局新模型 $w^{t+1}$ 仍可能通过前后两轮模型差被反推统计隐私，因此仍需叠加 $(\epsilon, \delta)$-差分隐私（DP）[8]（设定裁剪阈值 $C_{\text{clip}}$，高斯噪声乘子 $\sigma$）：

- **无 TEE 时的本地差分隐私（Local DP, LDP）**：客户端不信任服务器，只能在上传前各自在本地对裁剪后的更新注入标准差为 $\sigma C_{\text{clip}}$ 的高斯噪声：$y_k = \bar{\Delta}_k + \xi_k, \; \xi_k \sim \mathcal{N}(0, \sigma^2 C_{\text{clip}}^2 I_d)$。服务器对 $m = 50$ 台设备求平均后，总均值上的残留噪声为：

$$
\bar{\xi}_{\text{LDP}} = \frac{1}{m} \sum_{k=1}^{m} \xi_k \sim \mathcal{N}\left(0, \, \frac{\sigma^2 C_{\text{clip}}^2}{m} I_d\right) \implies \text{单维噪声标准差} = \frac{\sigma C_{\text{clip}}}{\sqrt{50}} \approx \mathbf{0.1414 \, \sigma C_{\text{clip}}}
$$

- **有 TEE 时的飞地内中心差分隐私（Central DP inside TEE）**：客户端相信经远程证明的硬件飞地不会偷看单方明文，上传零加噪的密文；飞地在算出 50 台设备总和 $\sum_{k=1}^{m} \bar{\Delta}_k$ 后，只需在飞地内由硬件真随机数指令（`RDRAND`）注入**单份** $\mathcal{N}(0, \sigma^2 C_{\text{clip}}^2 I_d)$ 噪声再除以 $m$ 出飞地：

$$
\bar{\xi}_{\text{TEE-CDP}} = \frac{1}{m} \xi_{\text{enclave}} \sim \mathcal{N}\left(0, \, \frac{\sigma^2 C_{\text{clip}}^2}{m^2} I_d\right) \implies \text{单维噪声标准差} = \frac{\sigma C_{\text{clip}}}{50} = \mathbf{0.0200 \, \sigma C_{\text{clip}}}
$$

**账本结论**：在完全相同的全局 $(\epsilon, \delta)$-DP 隐私保护强度下，引入 TEE 在聚合态集中加一次噪声，使污染模型权重的噪声标准差直接降低 **$\sqrt{m} = 7.07\times$**（噪声方差降低 **$m = 50\times$**；若每轮 $m = 200$ 台设备则方差降低 **$200\times$**），彻底挽救了小样本传感器模型在严苛隐私预算下的精度崩塌！

---

## 5. 真实失效边界与侧信道工程死线

把“用了 TEE”等同于“绝对安全”是隐私计算项目最常见的致命误区。真实部署必须守住以下四条边界：

1. **微架构与页表侧信道（Side-Channel Leakages）**：恶意宿主机 OS 虽然读不到飞地密态内存内容，但能精确记录飞地每次访问了哪个 4 KB 内存页（缺页中断受控信道）、测量 L1/L3 缓存行驱逐延迟（Prime+Probe）乃至监控 CPU RAPL 功耗寄存器（PLATYPUS），甚至遭遇微架构瞬态执行漏洞（如 Foreshadow / ÆPIC Leak）[7]。
   - **硬防御要求**：飞地内处理秘密梯度的代码必须满足**数据无关执行（Data-Oblivious / Constant-Time）**——严禁写 `if grad[i] > threshold:` 这类依赖秘密梯度值的条件分支或稀疏索引寻址（否则分支预测与内存访问轨迹直接把梯度稀疏掩码暴露给宿主机 OS），必须改用无分支向量算术掩码（如 `grad * clamp(C / (norm + 1e-12), max=1.0)`），并及时修补 CPU 微码（TCB Recovery）。
2. **远程证明校验位置放错（Broken Attestation Chain）**：如果客户端只和服务端 Nginx 建普通 TLS，由服务端自己的宿主机进程去验 SGX Quote，等于“让小偷证明金库没被撬”[10]。**TLS 终结点与会话对称密钥必须严格生成并终结在 TEE 飞地内部**，客户端必须直连硬件厂商根证书（如 Intel PCS / DCAP 引用值）核验飞地二进制哈希 `MRENCLAVE` 后才允许发出第一包梯度。
3. **重放与回滚攻击（Rollback / Replay Attack）**：恶意宿主机可拦截正常客户端密文，在下一轮把同一个合法客户端的历史密文复制提交 49 份填满聚合池，使真实第 50 台目标客户端的更新可通过两次全局输出相减被完整剥离出来！飞地内必须维护绑定轮次号 $t$ 与唯一客户端公钥的防重放位图，拒绝同轮同身份重复入队及跨轮旧包重放。
4. **多轮隐私预算 $\epsilon$ 累积失控**：单轮设 $\epsilon = 2.0$ 看似严密，若连续跑 500 轮训练却不用矩会计（Moments Accountant / Rényi DP）[8] 追踪跨轮复合泄露，实际总 $\epsilon$ 早已突破数百，差分隐私保护名存实亡。

## 参考文献

[1] H. B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. Agüera y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. 20th Int. Conf. Artificial Intelligence and Statistics (AISTATS)*, PMLR, vol. 54, pp. 1273–1282, 2017.

[2] K. Bonawitz et al., "Practical Secure Aggregation for Privacy-Preserving Machine Learning," in *Proc. ACM SIGSAC Conf. Computer and Communications Security (CCS)*, pp. 1175–1191, 2017.

[3] L. Zhu, Z. Liu, and S. Han, "Deep Leakage from Gradients," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 32, pp. 14774–14784, 2019.

[4] J. Geiping, H. Bauermeister, H. Dröge, and M. Moeller, "Inverting Gradients – How Easy Is It to Break Privacy in Federated Learning?" in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 33, pp. 16937–16947, 2020.

[5] F. Mo, H. Haddadi, K. Katevas, E. Marin, D. Perino, and N. Kourtellis, "PPFL: Privacy-preserving Federated Learning with Trusted Execution Environments," in *Proc. 19th Annual Int. Conf. Mobile Systems, Applications, and Services (ACM MobiSys)*, pp. 94–108, 2021.

[6] M. Sabt, M. Achemlal, and A. Bouabdallah, "Trusted Execution Environment: What It is, and What It is Not," in *Proc. IEEE TrustCom/BigDataSE/ISPA*, vol. 1, pp. 57–64, 2015.

[7] F. Mo, Z. Tarkhani, and H. Haddadi, "Machine Learning with Confidential Computing: A Systematization of Knowledge," *ACM Computing Surveys*, vol. 56, no. 11, Art. 285, pp. 1–40, 2024.

[8] M. Abadi et al., "Deep Learning with Differential Privacy," in *Proc. ACM SIGSAC Conf. Computer and Communications Security (CCS)*, pp. 308–318, 2016.

[9] P. Kairouz et al., "Advances and Open Problems in Federated Learning," *Foundations and Trends in Machine Learning*, vol. 14, no. 1–2, pp. 1–210, 2021.

[10] H. Birkholz, D. Thaler, M. Richardson, N. Smith, and W. Pan, "Remote ATtestation procedureS (RATS) Architecture," *IETF RFC 9334*, Jan. 2023.
