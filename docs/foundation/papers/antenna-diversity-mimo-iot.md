---
schema_version: '1.0'
id: antenna-diversity-mimo-iot
title: 天线分集与MIMO在IoT设备中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites:
  - antenna-impedance-matching-network
  - chip-antenna-vs-pcb-antenna
tags:
  - MIMO
  - 天线分集
  - 多径衰落
  - 隔离度
  - Wi-Fi
  - LTE
  - ECC
---
# 天线分集与MIMO在IoT设备中的应用

在工厂车间钢筋立柱和金属货架林立的室内环境里，一台用膨胀螺丝固定在墙上的 $2.4\text{ GHz}$ 无线振动监测节点经常出现诡异死角：明明离网关直线距离才 $15\text{ m}$、发射功率开足了 $+20\text{ dBm}$，旁边相隔仅仅 **一拳宽（$6\text{ cm}$）** 的另一台同款传感器信号满格（$-58\text{ dBm}$），唯独这一台接收信号强度（RSSI）常年卡在 $-89\text{ dBm}$ 疯狂丢包。

罪魁祸首是**多径相消干涉（Multipath Rayleigh Fading）**：电磁波经厂房铁皮墙、机床表面多次反射叠加后，在空间形成明暗交替的驻波场，相邻波峰与深衰落波谷（Null）之间的空间相干距离仅约半个波长 $\frac{\lambda}{2}$（对 $2.44\text{ GHz}$ 恰好就是 **$6.15\text{ cm}$**！）。手机拿在人手里走动两步就能跨出波谷，而固定安装的物联网终端一旦不幸钉在深衰落点上，单天线就算把链路预算多堆 $15\text{ dB}$ 也难逃断连。**天线分集（Antenna Diversity）**与**多输入多输出（MIMO）**正是从空间维度破除单点衰落与吞吐瓶颈的核心武器——但在寸土寸金、靠电池续命的 IoT 终端上，必须算清分集增益、包络相关系数（ECC）与射频链路功耗的硬账本。

---

## 1. 瑞利衰落中断率与开关选择分集（SC）/最大比合并（MRC）定量手算

### 1.1 为什么一颗 $0.15\text{ USD}$ 的单刀双掷开关能赚回近 $10\text{ dB}$ 衰落余量？

在无直视径（NLOS）的丰富散射室内信道中，单根天线接收包络服从瑞利分布，瞬时接收信噪比 $\gamma$ 服从均值为 $\bar{\gamma}$ 的**指数分布**，其累积分布函数（即瞬时信噪比跌破最低解调门限 $\gamma_{\text{th}}$ 导致丢包的**中断概率 $P_{\text{out}}$**）为：

$$P_{\text{out},1} = \Pr(\gamma < \gamma_{\text{th}}) = 1 - \exp\!\left(-\frac{\gamma_{\text{th}}}{\bar{\gamma}}\right) \approx \frac{\gamma_{\text{th}}}{\bar{\gamma}} \quad (\text{当 }\bar{\gamma} \gg \gamma_{\text{th}})$$

正是这个线性的 $\gamma_{\text{th}} / \bar{\gamma}$ 尾巴害惨了单天线系统：要想把丢包中断率压到 $1\%$（$0.01$），平均信噪比 $\bar{\gamma}$ 就必须比解调门限高出 $100$ 倍（整整 **$20\text{ dB}$ 的衰落保护余量**）！

现在引入 $L$ 根衰落统计独立的接收天线，工程上有三种硬件代价截然不同的合并架构：
1. **选择合并（Selection Combining, SC — 低功耗 IoT 绝对主力）**：全板仍然**只用 $1$ 套射频收发器**，前端仅加一颗百皮秒级超低损耗单刀双掷射频开关（SPDT RF Switch，如 Skyworks `SKY13317` 或 Infineon `BGS12SN6`，单价约 $0.10\text{--}0.18\text{ USD}$，插入损耗 $L_{\text{sw}} \approx 0.40\text{ dB}$，静态控制电流 $< 1\,\mu\text{A}$）。数据包前导码（Preamble）到达瞬间，芯片硬件快速在天线 1 和天线 2 之间切一下测 RSSI，锁定信号更强的那一支收完整个包！由于只有当 $L$ 根天线**同时**掉进深衰落坑里才会丢包，中断概率直接变成指数幂次乘积：

    $$P_{\text{out,SC}}(L) = \left[1 - \exp\!\left(-\frac{\gamma_{\text{th}}}{\bar{\gamma}}\right)\right]^L \approx \left(\frac{\gamma_{\text{th}}}{\bar{\gamma}}\right)^L$$

2. **最大比合并（Maximal Ratio Combining, MRC — Wi-Fi / 4G 网关与 Cat.4 终端）**：必须同时开启 **$L$ 条完整独立的 LNA + 混频器 + ADC 接收射频链**（接收功耗与芯片面积直接乘以 $L$！），在基带把各支路相位对齐并按信噪比加权求和，合并后总瞬时信噪比严格等于各支路之和 $\gamma_{\text{MRC}} = \sum_{k=1}^{L} \gamma_k$，在挣取 $L$ 阶陡峭抗衰落斜率的同时，还额外多挣了 $10\log_{10}(L)\text{ dB}$ 的阵列信噪比增益（双天线 $+3.0\text{ dB}$）。

```text
[低功耗 IoT 终端首选：单收发链 + SPDT 开关选择分集 (SC)]
   天线 1 (水平极化，板顶边) ──► [π匹配] ──┐
                                         ├──► [SPDT RF 开关] ──► 单路 RF SoC (BLE / Zigbee / Sub-GHz)
   天线 2 (垂直极化，板侧边) ──► [π匹配] ──┘       ▲ (损 0.4 dB)       │
                                                  └── GPIO 快速切换 ◄──┘ (前导码期间各采样 4~8 μs 比对 RSSI)
```

### 1.2 不跳步手算算例：$99\%$ 可靠性（$P_{\text{out}} = 1\%$）下双天线 SC 节省的发射功率账单

设工业车间传感器采用 IEEE 802.15.4（Zigbee/Thread）或 BLE 传输关键控制帧，要求单跳一次发包成功率达到 **$99\%$（允许中断率 $P_{\text{out}} = 0.01$）**，基带解调所需最低瞬时信噪比门限为 $\gamma_{\text{th}} = 10\text{ dB}$（线性比值 $\gamma_{\text{th}} = 10.0$）：
1. **单天线方案（$L = 1$）所需的平均接收信噪比 $\bar{\gamma}_1$**：
    由 $1 - \exp(-10.0 / \bar{\gamma}_1) = 0.01 \implies \exp(-10.0 / \bar{\gamma}_1) = 0.99$，两边取自然对数：

    $$\bar{\gamma}_1 = \frac{-10.0}{\ln(0.99)} = \frac{-10.0}{-0.0100503} = \mathbf{995.0}\quad \implies \quad 10\log_{10}(995.0) = \mathbf{29.98\text{ dB}}$$

    为了扛住 $1\%$ 概率的深衰落坑，单天线链路必须留出 $29.98 - 10.0 = \mathbf{19.98\text{ dB}}$ 的巨额衰落余量！
2. **双天线 SPDT 选择合并方案（$L = 2$，计入射频开关真实插损 $L_{\text{sw}} = 0.45\text{ dB}$）**：
    由 $\left[1 - \exp(-10.0 / \bar{\gamma}_{2,\text{in}})\right]^2 = 0.01$，先开平方得单支路允许中断率放宽十倍至 $\sqrt{0.01} = 0.10$：

    $$\bar{\gamma}_{2,\text{in}} = \frac{-10.0}{\ln(1 - 0.10)} = \frac{-10.0}{-0.10536} = \mathbf{94.91}\quad \implies \quad 10\log_{10}(94.91) = \mathbf{19.77\text{ dB}}$$

    加上开关插损 $0.45\text{ dB}$ 后，天线口所需的平均信噪比仅需 $19.77 + 0.45 = \mathbf{20.22\text{ dB}}$！
3. **净收益对比**：
    在 $99\%$ 可靠性指标下，仅花 $0.15\text{ USD}$ 加一颗 SPDT 开关和一段铜皮天线，直接赚取了 **$29.98 - 20.22 = \mathbf{9.76\text{ dB}}$ 的净分集增益**——相当于在不增加丝毫电池持续接收电流、也不违反国家无线电等效全向辐射功率（EIRP）法规上限的前提下，把发射功率原地放大了 **$10^{9.76/10} = \mathbf{9.46\text{ 倍}}$**！（若可靠性要求提高到工业级 $P_{\text{out}} = 0.1\%$，双天线 SC 净增益更是飙升至 **$14.5\text{ dB}$**，合 $28$ 倍功率！）

---

## 2. 紧凑终端解耦瓶颈：隔离度 $\lvert S_{21} \rvert$、包络相关系数（ECC）与 MIMO 秩崩溃

### 2.1 隔离度吞噬效率与 ECC 三维方向图真公式（警惕无损 S 参数伪公式！）

把两根天线塞进一块 $40\text{ mm} \times 30\text{ mm}$ 的小物联网板里，它们之间必然发生近场电磁互耦，带来双重惩罚：
1. **互耦功率偷漏（隔离度 $\text{ISO} = -20\log_{10}\lvert S_{21} \rvert$）**：当天线 1 发射时，不仅有 $\lvert S_{11} \rvert^2$ 反射回自己端口，还有 **$\lvert S_{21} \rvert^2$ 的功率直接穿过空间耦合进天线 2 的 $50\,\Omega$ 终端负载被白白吸收掉**！计入互耦后的天线 1 真实总辐射效率退化为：

    $$\eta_{\text{tot},1} = \eta_{\text{rad},1}\left(1 - \lvert S_{11} \rvert^2 - \lvert S_{21} \rvert^2\right)$$

    若两根天线贴得太近导致隔离度只有 $6\text{ dB}$（$\lvert S_{21} \rvert = 0.501 \implies \lvert S_{21} \rvert^2 = \mathbf{25.1\%}$），哪怕匹配完美，也有四分之一的宝贵电能还没飞出外壳就被隔壁天线吃掉了！工程上要求双天线端口隔离度至少满足 **$\text{ISO} \ge 15\text{ dB}$（$\lvert S_{21} \rvert^2 \le 3.2\%$），优良设计 $\ge 20\text{ dB}$**。
2. **包络相关系数（Envelope Correlation Coefficient, ECC, $\rho_e$）**：衡量两根天线在三维多径来波下信号包络起伏有多“雷同”（$\rho_e = 0$ 为完全独立，$\rho_e = 1$ 为完全同步起伏、分集彻底归零；有效分集增益按 $\sqrt{1 - \rho_e}$ 折减）。均匀三维球面散射场下，ECC 的严格物理定义必须对两根天线的三维复矢量远场辐射方向图 $\vec{F}_1(\theta,\phi)$ 与 $\vec{F}_2(\theta,\phi)$ 做球面内积积分：

    $$\rho_{e,\text{3D}} = \frac{\left\lvert \iint_{4\pi} \left[F_{1\theta}(\theta,\phi) F_{2\theta}^*(\theta,\phi) + F_{1\phi}(\theta,\phi) F_{2\phi}^*(\theta,\phi)\right] \sin\theta\, d\theta\, d\phi \right\rvert^2}{\iint_{4\pi} \lvert \vec{F}_1(\theta,\phi) \rvert^2 \sin\theta\, d\theta\, d\phi \cdot \iint_{4\pi} \lvert \vec{F}_2(\theta,\phi) \rvert^2 \sin\theta\, d\theta\, d\phi}$$

    > **重要工程排雷**：许多入门论文喜欢套用 Blanch-Romeu（2003）用双端口 S 参数直接算 ECC 的简便公式 $\rho_{e,S} = \frac{\lvert S_{11}^* S_{12} + S_{21}^* S_{22} \rvert^2}{(1-\lvert S_{11}\rvert^2-\lvert S_{21}\rvert^2)(1-\lvert S_{22}\rvert^2-\lvert S_{12}\rvert^2)}$。**该公式推导的唯一前提是“两根天线 100% 无欧姆热损耗（$\eta_{\text{rad}} = 100\%$）”**！对于辐射效率只有 $45\%\text{--}65\%$ 的小型 IoT 芯片/PCB 天线，直接套用 S 参数公式算出来的 $\rho_{e,S} = 0.005$ 纯属虚假繁荣（暗室 3D 方向图实测真实 $\rho_{e,\text{3D}}$ 往往高达 $0.35\text{--}0.60$）！验收紧凑双天线 ECC（**3GPP / CTIA 合格红线 $\rho_e < 0.5$，工程设计目标 $\rho_e < 0.2\text{--}0.3$**）必须以三维全波电磁仿真远场方向图或暗室 OTA 实测为准。

在小尺寸主板上把隔离度做到 $> 18\text{ dB}$、$\rho_e < 0.2$ 的三大实战版图手法：**① 正交极化摆放**（天线 1 沿顶边水平摆放，天线 2 沿侧边垂直 $90^\circ$ 摆放，极化内积天然趋零！）；**② 对角最远拉开并共享反相地槽（Defected Ground Slit / 中和线 Neutralization Line）**阻断地平面边缘耦合表面电流；**③ 方向图互补**（两根 IFA 背靠背朝相反半空间辐射）。

### 2.2 MIMO 空间复用容量与主流 IoT 协议多天线取舍

当设备拥有 $N_t$ 发 $N_r$ 收独立射频链（信道矩阵 $\mathbf{H} \in \mathbb{C}^{N_r \times N_t}$，奇异值平方即 $\mathbf{H}\mathbf{H}^H$ 的非零特征值为 $\lambda_1, \dots, \lambda_r$，信道秩 $r = \operatorname{rank}(\mathbf{H}) \le \min(N_t, N_r)$）时，发射端等功率分配下的香农信道容量为：

$$C = B \sum_{i=1}^{r} \log_2\!\left(1 + \frac{\text{SNR}}{N_t}\,\lambda_i\right)$$

只有在多径丰富且天线低相关使得 $\mathbf{H}$ 满秩（$r = 2$，$\lambda_1 \approx \lambda_2$）且高信噪比下，$2\times 2$ 空间复用才能让吞吐翻倍；一旦处于空旷视距（LOS）无人机或野外直连场景，$\mathbf{H}$ 退化为秩 $1$ 矩阵（$\lambda_2 \to 0$），第二条空间流彻底崩溃，只能回退为空时分组码（STBC / Alamouti）分集模式。

| IoT 无线制式 | 标准天线配置 | 物理层与商业取舍根因 |
|---|---|---|
| **LTE Cat.4 / 5G eMBB 工业路由器** | **强制 $1\text{T}2\text{R}$ 或 $2\times 2$ MIMO** | **3GPP TS 36.101** 强制要求主天线（MAIN）+ 接收分集辅天线（AUX/RxD）才能跑满 $150\text{ Mbps}$ 下行并满足参考灵敏度 |
| **LTE Cat.1 bis / 5G RedCap 摄像头/POS 机** | **合法裁剪为单天线 $1\text{T}1\text{R}$** | 3GPP 专门认证了单天线终端等级，省掉整根辅天线、同轴线及双路前端，牺牲约 $3\text{--}4\text{ dB}$ 边缘覆盖换取模组 BOM 直降 $25\%\text{--}35\%$ |
| **Wi-Fi 6（802.11ax）智能家居 SoC** | 终端普遍 **$1\times 1$**；网关 AP 为 **$2\times 2 / 4\times 4$** | 端侧 MCU（如 ESP32-C6）用 $1\times 1$ $20\text{ MHz}$ 已够几十 $\text{Mbps}$，省去双射频翻倍的 $120\text{ mA}$ 电流；靠网关侧多天线做上行 MRC 与下行波束成形反哺终端！ |
| **BLE 5.x / Zigbee / Thread / LoRa** | 单收发器 $1\times 1$（高可靠工业网关配 **SPDT 双天线 SC**） | 数据率仅 $\text{kbps}\text{--}2\text{ Mbps}$，绝无必要上双射频空间复用；遇金属车间多径死角时用 SPDT 开关选择分集性价比无敌 |

---

## 3. 真实失效边界与工程代价

1. **协议前导码（Preamble）太短来不及完成 SPDT 硬件切天线驻留**：
    前文硬件实时包内选择分集（Fast Packet-by-Packet Antenna Diversity）吃一个硬时序前提：**射频芯片必须在短短一段前导码窗口内，依次切到天线 A 稳定 AGC 并积分测完 RSSI，再切到天线 B 测完 RSSI，最后拍板切回胜出天线锁死同步字（Sync Word）**！在 IEEE 802.15.4（$4\text{ byte} = 128\,\mu\text{s}$ 前导码）或长前导码 Sub-GHz FSK 下时间绰绰有余；但在标准 **BLE $1\text{M}$ PHY（前导码仅 $1\text{ byte} = \mathbf{8\,\mu\text{s}}$！）** 或 **LoRa 超低信噪比（信号淹没在热噪底以下 $-15\text{ dB}$，$8\,\mu\text{s}$ 内 RSSI 根本分不出谁有信号！）** 下，实时硬切前导码直接失灵！**替代工程实现**：BLE / LoRa 终端必须改用**连接事件级 / 重传级慢切换分集（Slow / MAC-Level Ping-Pong Diversity）**——发包未收到 ACK 或连续丢信标时，固件翻转 GPIO 切到正交备份天线重发，同样能把固定驻波死点的永久断网救活！
2. **LTE Cat.4 模组偷省 `AUX` 分集天线引发基站拉黑降速**：
    不少做工业 DTU 的新手采购了 LTE Cat.4 模组（带 `MAIN`、`DIV/AUX`、`GNSS` 三个天线座），为了省一根外置棒状天线，竟把 `DIV` 分集口直接悬空开路！由于分集口只收不发，在办公室信号极强处看似能拨号上网，一旦放到弱网基站边缘，不仅接收灵敏度直接亏掉 $3\text{--}8\text{ dB}$，模组上报的 `RI=1` 与恶化的 `CQI` 还会让运营商基站误判信道极差而拒绝分配高阶 MCS，下行吞吐暴跌 $70\%$ 以上甚至掉网（若真只需单天线，选型阶段就应直接采购原生单天线标定的 **LTE Cat.1 bis** 模组！）。
3. **双天线不对称人体遮挡下的“发射盲发”陷阱**：
    如果收发采用纯无源接收选择分集，而发射端不知道刚才哪根天线没被人的手掌捂住、固定只从天线 1 发上行包，就会出现“听得见网关广播、回过去的 ACK 却全被手掌吃掉”的单向哑巴链路。必须确保 SPDT 开关位于收发公共端口（TRX 端）之后，贯彻**TDD 信道互易性准则：“刚才哪根天线收下行帧的 RSSI 高，紧接着回上行帧就原路走哪根天线发射！”**

---

## 参考文献

[1] A. Goldsmith, *Wireless Communications*, Cambridge, U.K.: Cambridge University Press, 2005, Ch. 7 (Diversity) & Ch. 10 (MIMO).
[2] D. Tse and P. Viswanath, *Fundamentals of Wireless Communication*, Cambridge, U.K.: Cambridge University Press, 2005, Ch. 3 & Ch. 7.
[3] S. Blanch, J. Romeu, and I. Corbella, "Exact Representation of Antenna System Diversity Performance from Input Parameter Description," *Electronics Letters*, vol. 39, no. 9, pp. 705–707, May 2003.
[4] M. S. Sharawi, *Printed MIMO Antenna Engineering*, Norwood, MA, USA: Artech House, 2014.
[5] 3GPP, *Evolved Universal Terrestrial Radio Access (E-UTRA); User Equipment (UE) Radio Transmission and Reception*, Technical Specification TS 36.101, V17.6.0, 2022 (Rx Diversity & Category 1bis requirements).
[6] IEEE Standard for Information Technology—Wireless LAN MAC and PHY Specifications—Amendment 1: Enhancements for High-Efficiency WLAN, *IEEE Std 802.11ax-2021*, May 2021.
[7] Texas Instruments, *Antenna Diversity with CC25xx / SimpleLink Sub-1 GHz and 2.4 GHz Transceivers*, Design Note DN020 (SWRA297), 2010.
