---
schema_version: '1.0'
id: ambient-iot-zero-energy
title: 零能耗通信（Ambient IoT）：无电池时代的万亿连接
layer: 8
content_type: technical_analysis
difficulty: intermediate
reading_time: 28
prerequisites:
  - backscatter-communication-ambient-iot
tags:
- Ambient IoT
- 反向散射
- 零能耗
- 能量采集
- 3GPP
- RFID
- 无电池
- Backscatter
---
# 零能耗通信（Ambient IoT）：无电池时代的万亿连接

现有蜂窝窄带物联网（NB-IoT）和低功耗蓝牙（BLE）把物联网连接推向了数十亿规模，但始终跨不过单连接 **$2\sim 5$ 美元模组成本、厘米级电池体积以及 3–10 年后人工换电池运维代价** 这三道坎。对于冷链生鲜包装盒、跨境快递包裹、医院一次性耗材、变电站母排测温贴片等生命周期内单品毛利极低或严禁开盖维护的万亿级物品，任何带化学电池的方案在经济账和环保回收上都无法闭环。

传统超高频无源射频识别（UHF RFID，ISO/IEC 18000-63）虽然做到了无电池与每枚 $0.05\sim 0.15$ 美元低成本，但必须由人工手持或固定门禁专用读写器贴近到 $1 \sim 10\text{ m}$ 逐一扫读，无法接入广域蜂窝网实现“无人值守实时在网盘点与连续环境传感”。**3GPP 环境物联网（Ambient IoT, A-IoT，始于 Rel-18 TR 38.848 研究立项，Rel-19/20 推进核心规范）** 的核心工程目标，就是把**微瓦级（$\mu\text{W}$）能量采集与反向散射通信**原生纳入蜂窝移动通信空口与运营商核心网管理。要判断这项技术在哪能替代 RFID 或 BLE，必须先算穿它的**双瓶颈链路预算：下行射频整流开启死区与上行双程四次方衰减**。

---

## 1. 3GPP TR 38.848 设备分级与四种蜂窝组网拓扑

### 1.1 Device A / B / C 三档硬件能力包络

3GPP 没有用单一无源电路硬套所有场景，而是按“有无储能缓冲、有无本振与主动放大”定义了三档严格递进的终端（TR 38.848 Section 4–6）：

| 3GPP 设备类别 | 储能与能量来源 | 上行发射物理机制 | 峰值活跃功耗量级 | 复杂度与参考成本 | 典型室内/室外覆盖目标 |
|---|---|---|---|---|---|
| **Device A**（纯无源） | **无能量存储**（仅飞法/纳法级瞬时滤波电容），纯靠实时入射载波 | **纯被动反向散射**（无放大、无独立高稳本振） | **$\le 1 \sim 10\,\mu\text{W}$** | 数千逻辑门，对标 UHF RFID（$< 0.1\sim 0.2$ 美元） | 读写器近距覆盖：$5 \sim 15\text{ m}$ |
| **Device B**（储能增强反射） | **具备储能单元**（微法级电容/微型固态薄膜储能），可采 RF/光/热/振动环境能 | **反向散射 + 可选低功耗反射放大器**（如隧道二极管/亚毫瓦放大） | 数十 $\mu\text{W} \sim$ 数百 $\mu\text{W}$ | 支持离线周期传感缓存与轻量对称认证（$< 0.3\sim 0.5$ 美元） | 室内 $15 \sim 50\text{ m}$，开阔视距更远 |
| **Device C**（极低功耗主动） | **具备储能单元**（环境能量采集充电），免换电池 | **具备极简主动射频发射机**（如 OOK/FSK 突发直发，不依赖外部连续载波照射） | **$\approx 1\text{ mW}$ 量级**（仍比 NB-IoT 的 $100\sim 200\text{ mW}$ 低两个数量级） | 含独立频综与轻量 AEAD 加密（$< 1.0$ 美元） | 宏站/微站直连：$50 \sim 200+\text{ m}$ |

### 1.2 四种标准连接拓扑与单/双站解耦

为解决宏基站距离标签太远供不上电的问题，3GPP 定义了四种网络拓扑：
- **Topology 1（基站直连）**：`gNB ⇄ A-IoT Device`（单站或发收分置基站直接供能并读取，对 Device A 距离极受限，主要服务 Device C 或近距微基站）；
- **Topology 2（中间节点放大转发/中继）**：`gNB ⇄ 中间节点（如室内中继/CPE/商超网关）⇄ A-IoT Device`——**这是室内仓配与商超大规模落地的绝对主力拓扑**，中间节点就近提供高密度射频激励波并汇聚反射信号回传蜂窝网；
- **Topology 3（辅助节点上行/下行分担）** 与 **Topology 4（空闲智能手机 UE 充当移动读写器）**：利用用户兜里的 5G/6G 手机作为近场移动激励与读取终端，把物流包裹或智能家居标签漫游接入运营商网络。

---

## 2. 反向散射物理原理与“供能死区 vs 反射回波”完整链路预算

### 2.1 天线阻抗调制与单/双站电路架构

Device A/B 不配备耗电高达数十毫瓦的压控振荡器（VCO）、锁相环（PLL）和功率放大器（PA），而是在天线上并联两个（或多个）可由数字基带开关切换的复负载阻抗 $Z_0, Z_1$：

```text
  激励源 (gNB / 专用 CW 节点)          无源标签芯片前端 (功耗 < 10 uW)                接收机 (同址单站 或 异址双站)
        │                                ┌───────────────────────────┐                      ▲
        ├── 发射载波 P_tx (频率 f_c) ───►│ 1. 肖特基/CMOS 电荷泵整流 ├──► V_dd 供电         │
        │   (路径 d_1)                   │ 2. 包络检波解调下行 OOK   ├──► 基带逻辑/ID        │
        │                                │ 3. FET 开关切换负载 Z0/Z1 ├──► 改变反射系数 Γ(t) ─┴── 散射调制边带 (路径 d_2)
        │                                └───────────────────────────┘
        └─────────────────── [强直达载波泄漏 P_DLI (单站与双站的核心接收瓶颈!)] ─────────────────┘
```

设标签天线复阻抗为 $Z_a = R_a + j X_a$，当 FET 开关切换到负载 $Z_k$（$k \in \{0, 1\}$）时，天线端口复电压反射系数为 $\Gamma_k = \frac{Z_k - Z_a^*}{Z_k + Z_a}$。调制出的有效差分散射功率由**调制损耗因子 $\eta_{\text{mod}}$** 决定：

$$\eta_{\text{mod}} = \frac{1}{4}\left|\Gamma_1 - \Gamma_0\right|^2$$

- 若在“全开路（$\Gamma_1 = +1$）”与“全短路（$\Gamma_0 = -1$）”间等概率做 BPSK 切换，$\eta_{\text{mod}} = 1$（$0\text{ dB}$ 调制效率最高），但此时天线全反射、芯片内部整流器分不到能量；
- 工程上必须在“共轭匹配吸能态（$Z_1 = Z_a^* \implies \Gamma_1 = 0$）”与“全反射短路态（$Z_0 = 0 \implies \Gamma_0 = -1$）”间做 OOK 切换：此时 $\eta_{\text{mod}} = \frac{1}{4}|0 - (-1)|^2 = \frac{1}{4}$（即 **$-6.02\text{ dB}$ 固有调制损耗**），另一半周期吸收电磁能维持芯片存活。

### 2.2 双约束链路预算方程与 $900\text{ MHz}$ 手算算例

一条无源反向散射链路要打通，必须**同时跨过两道不等式门限**（Griffin & Durgin 经典链路预算模型）：

1. **下行芯片唤醒供能约束（Forward Power-Up Constraint）**：
    到达标签天线并送入整流器的射频功率 $P_{\text{tag,rx}}$ 必须高于芯片整流冷启动灵敏度门限 $P_{\text{th,rect}}$（受 CMOS 晶体管亚阈值导通压降限制，无电池纯射频整流灵敏度极限通常卡在 **$-20\text{ dBm}\sim -27\text{ dBm}$**，即 $2 \sim 10\,\mu\text{W}$）：

    $$P_{\text{tag,rx}}(d_1) = P_{\text{tx}}\,G_t\,G_{\text{tag}}\left(\frac{\lambda}{4\pi d_1}\right)^2 L_{\text{pol}} \ge P_{\text{th,rect}}$$

2. **上行反射解调灵敏度约束（Backscatter Detection Constraint）**：
    经标签散射后再走过距离 $d_2$ 到达接收机的微弱调制边带功率 $P_{\text{rx}}(d_1, d_2)$ 必须高于读写器接收灵敏度 $P_{\text{th,reader}}$（窄带相干接收机灵敏度通常可达 $-95 \sim -110\text{ dBm}$）：

    $$P_{\text{rx}}(d_1, d_2) = P_{\text{tag,rx}}(d_1) \cdot \eta_{\text{mod}}\,G_{\text{tag}}\,G_r\left(\frac{\lambda}{4\pi d_2}\right)^2$$

**带入真实工程参数手算一遍（单站同址 $d_1 = d_2 = d$，$f_c = 900\text{ MHz}$，$\lambda = 0.333\text{ m}$）**：
设室内读写器按法规等效全向辐射功率上限发射 $\text{EIRP} = P_{\text{tx}} + G_t = \mathbf{36\text{ dBm}}$（$4\text{ W}$），收发同天线（$G_r = 6\text{ dBi}$），柔性偶极子标签天线增益 $G_{\text{tag}} = 0\text{ dBi}$，极化与贴附失配损耗 $L_{\text{pol}} = -3\text{ dB}$，OOK 调制损耗 $\eta_{\text{mod}} = -6\text{ dB}$。设芯片为先进的无电池 Type A 设计，射频整流启动灵敏度 $P_{\text{th,rect}} = \mathbf{-24\text{ dBm}}$（约 $4\,\mu\text{W}$），读写器解调灵敏度为 $-100\text{ dBm}$：

- **第一步：算下行供能死线 $d_{\max,\text{power}}$**
    $900\text{ MHz}$ 在 $1\text{ m}$ 处的自由空间损耗为 $20\log_{10}(4\pi \times 1 / 0.333) = \mathbf{31.53\text{ dB}}$。
    令 $P_{\text{tag,rx}}(d) = 36 + 0 - 3 - (31.53 + 20\log_{10} d) \ge -24\text{ dBm}$：

    $$20\log_{10} d \le 36 - 3 - 31.53 + 24 = 25.47\text{ dB} \implies d_{\max,\text{power}} = 10^{25.47/20} \approx \mathbf{18.8\text{ m}}$$

    （若现场存在多径衰落余量 $6\text{ dB}$，可靠唤醒半径立刻缩水对半至 **$9.4\text{ m}$**！）

- **第二步：算在 $d = 18.8\text{ m}$ 极限唤醒处，读写器收到的反射功率 $P_{\text{rx}}$**
    此时 $P_{\text{tag,rx}} = -24\text{ dBm}$，再扣掉调制损耗 $-6\text{ dB}$、回程 $18.8\text{ m}$ 路损 $-(31.53 + 25.47) = -57.0\text{ dB}$，加上读写器接收天线增益 $+6\text{ dBi}$：

    $$P_{\text{rx}} = -24 - 6 + 0 + 6 - 57.0 = \mathbf{-81.0\text{ dBm}}$$

**手算一眼看穿核心物理矛盾**：
1. 在 $18.8\text{ m}$ 处，回波功率 $-81.0\text{ dBm}$ 其实比读写器灵敏度 $-100\text{ dBm}$ **还富余整整 $19\text{ dB}$**！限制纯无源 Device A 覆盖距离的罪魁祸首根本不是反向散射信号太弱听不见，而是**下行射频功率跨不过二极管整流器的 $-24\text{ dBm}$ 物理导通死区（Forward-Link Limited）**！这正是 Device B 引入储能电容/光伏辅助（把瞬时开启功率解耦成慢速涓流积分充电）就能把通信距离一举推到 $50\text{ m}$ 开外的底层物理原因。
2. 别被 $-81\text{ dBm} \gg -100\text{ dBm}$ 骗了——在单站读写器接收端口，同时还灌入了自身 $+30\text{ dBm}$ 发射机经环形器泄漏（典型隔离度仅 $25\sim 30\text{ dB}$，即 **$0 \sim +5\text{ dBm}$ 强载波**）以及货架金属面反射的同频载波！在 $+5\text{ dBm}$ 强载波相位噪声裙边底下抠出 $-81\text{ dBm}$ 的低速调制边带（信干比 $-86\text{ dB}$），必须把标签副载波调制移出直流中心数百 kHz（异频副载波频移，Frequency-Shifted Backscatter）并做载波对消。

---

## 3. 大规模并发盘点、轻量安全与商用落地边界

### 3.1 空口并发与物理载体死穴

1. **贴附金属与含水介质的天线严重失谐**：
    前文算例假设自由空间标签天线增益 $0\text{ dBi}$。一旦把亚毫米薄贴纸直接贴在金属轮毂（镜像反向电流抵消辐射电阻）或生鲜冻肉/输液袋（水分子在微波频段强烈吸收电磁能并改写介电常数）表面，天线谐振点会偏移上百 MHz，增益暴跌 **$-10 \sim -20\text{ dB}$**，唤醒距离从 $10\text{ m}$ 缩成不到 $1\text{ m}$；抗金属吸波泡棉则会直接把标签成本推高数倍。
2. **极简门电路下的安全鉴权上限**：
    Device A 仅有数千等效逻辑门与几微瓦预算，根本跑不动任何椭圆曲线公钥或后量子密码，甚至标准 AES-128 也显得沉重。目前 3GPP A-IoT 安全研究针对极简标签只能依赖轻量级流密码/置换认证加密（如 NIST 轻量密码标准 **ASCON** 或 PRESENT/GIFT 变体，约 $2000\sim 3000$ 门）或基于预共享根密钥的滚动伪随机匿名临时 ID，防克隆与防重放能力弱于标准 USIM 卡蜂窝终端。
3. **跨标准标识互通与基站投资回报（ROI）困境**：
    全球零售与仓储供应链已深耕 GS1 EPC 编码与现有固定式 UHF RFID 读写器二十年。如果蜂窝 A-IoT 需要运营商大规模新建室内专用激励节点（Topology 2），其单仓改造 CAPEX 与按连接收费模式很难直接打赢一次性买断的本地 RFID 门禁；最具爆发力的差异化切口在于**“户外/在途广域免基础设施盲区（借用存量 5G/6G 手机充当 Topology 4 众包读写器）”**以及**带温度/冲击连续记录的 Device B 冷链高值资产闭环**。

## 参考文献

[1] 3GPP, "Study on Ambient IoT (Internet of Things) in NR," Technical Report TR 38.848, V18.0.0, Sept. 2023.
[2] J. D. Griffin and G. D. Durgin, "Complete Link Budgets for Backscatter-Radio and RFID Systems," *IEEE Antennas and Propagation Magazine*, vol. 51, no. 2, pp. 11–25, Apr. 2009.
[3] V. Liu, A. Parks, V. Talla, S. Gollakota, D. Wetherall, and J. R. Smith, "Ambient Backscatter: Wireless Communication Out of Thin Air," in *Proc. ACM SIGCOMM*, pp. 39–50, 2013.
[4] C. Boyer and S. Roy, "Backscatter Communication and RFID: Coding, Energy, and MIMO Analysis," *IEEE Transactions on Communications*, vol. 62, no. 3, pp. 770–785, Mar. 2014.
[5] N. Van Huynh, D. T. Hoang, X. Lu, D. Niyato, P. Wang, and D. I. Kim, "Ambient Backscatter Communications: A Contemporary Survey," *IEEE Communications Surveys & Tutorials*, vol. 20, no. 4, pp. 2889–2922, 2018.
[6] K. Finkenzeller, *RFID Handbook: Fundamentals and Applications in Contactless Smart Cards, Radio Frequency Identification and Near-Field Communication*, 3rd ed., Wiley, 2010.
