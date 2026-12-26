---
schema_version: '1.0'
id: spread-spectrum-dsss-fhss-iot
title: 扩频技术DSSS/FHSS在IoT抗干扰中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - spread-spectrum-dsss-fhss
tags:
  - DSSS
  - FHSS
  - 扩频
  - 抗干扰
  - Zigbee
  - Bluetooth
  - 处理增益
---
# 扩频技术DSSS/FHSS在IoT抗干扰中的应用

2.4 GHz 与 Sub-GHz 免授权工业、科学与医疗（ISM）频段是物联网冲突最剧烈的电磁空域：单台 Wi-Fi 接入点以 $+20\text{ dBm}$ 功率占据 $20\text{ MHz}$ 乃至 $40\text{ MHz}$ 带宽，工业微波加热器与变频电机在 $2.45\text{ GHz}$ 附近持续辐射脉冲电磁噪声，而纽扣电池供电的传感器发射功率常被限制在 $0\sim +10\text{ dBm}$。在无法靠抬高发射功率压制干扰的前提下，物联网物理层依靠扩频技术（基础波形定义参见 [扩频通信原理](spread-spectrum-dsss-fhss.md)）将窄带信息速率 $R_b$ 展宽至远大于自身的射频带宽 $W$，在强同频干扰下换取确定性的生存余量 [1, 2]。

这一机制的理论根基是香农信道容量公式在低信干噪比区间的渐近性质：当输入信干比 $S/I \ll 1$ 时，$\ln(1 + S/I) \approx S/I$，信道容量近似为 $C = W \log_2(1 + S/I) \approx 1.44 \cdot W \cdot \frac{S}{I}$。只要把传输带宽 $W$ 扩展为信息速率 $R_b$ 的数十倍，接收机就能在净输入信干比为负分贝（信号淹没在干扰功率之下）时无差错恢复原始比特。直接序列扩频（DSSS）与跳频扩频（FHSS）正是物联网实现这一带宽—抗扰转换的两条主力工程路线。

---

## 1. DSSS 与 FHSS 抗干扰信号链路

两条路线处理窄带干扰的物理动作截然相反：**DSSS 在频域正面硬扛并通过相关积分摊薄干扰功率谱密度，FHSS 在时频二维平面上主动闪避被污染的频点**。

```text
【路线 A：直接序列扩频 DSSS（如 IEEE 802.15.4 / Zigbee / Thread）】
 数据符号 d(t) ──► 伪随机码片映射 c(t) ──► O-QPSK 调制 ──► 信道叠加窄带干扰 j(t) (功率 J)
  (速率 Rb)         (码片率 Rc ≫ Rb, 带宽 W)                        │
                                                                    ▼
 恢复比特 d̂(t) ◄── 窄带积分低通滤波 (带宽 Rb) ◄── 同步本地伪码乘积解扩 × c(t - τ̂)
                   [有用信号能量相干汇聚为 S；窄带干扰 J 被二次展宽至 W，仅漏入 J·(Rb/W)]

【路线 B：自适应跳频扩频 FHSS/AFH（如 Bluetooth LE / WirelessHART）】
 基带调制包 s(t) ──► 伪随机信道选择器 f_k ∈ {f_1..f_N} ──► 瞬时窄带发射 (带宽 B_ch)
  (单跳驻留 T_hop)          ▲                                       │
                            │ LL_CHANNEL_MAP_IND 剔除高 PER 频点    ▼
                      [信道质量统计表] ◄═══ 接收端同步跳频本振去跳 + 窄带中频滤波 (滤除邻道干扰)
```

---

## 2. DSSS 处理增益推导与 IEEE 802.15.4 手算算例

### 2.1 处理增益（Processing Gain）与干扰容限方程

设接收天线解扩前的期望扩频信号功率为 $S$（占用射频等效噪声带宽 $W$），落入通带内的窄带阻塞干扰总功率为 $J$，接收机热噪声单边功率谱密度为 $N_0$。解扩前宽带输入信干噪比为：

$$\text{SINR}_{\text{in}} = \frac{S}{J + N_0 W}$$

接收端用相位严格对齐的本地伪随机码序列 $c(t)$（$c^2(t) = 1$）与接收波形相乘：期望信号脱去伪码恢复为带宽 $R_b$ 的窄带基带信号；而与伪码不相关的窄带干扰 $j(t)$ 则被伪码调制，其功率 $J$ 被均匀摊平到整个扩频带宽 $W$ 上，等效干扰功率谱密度变为 $J_0 = J / W$。通过后端等效带宽为 $R_b$ 的比特积分器后，漏入解调器的残余干扰功率仅为 $J_{\text{out}} = J_0 R_b = J \cdot \frac{R_b}{W}$。解调器输入端的等效比特能量与噪声干扰谱密度之比为 [1]：

$$\frac{E_b}{N_0 + J_0} = \frac{S / R_b}{N_0 + J / W} = \left(\frac{W}{R_b}\right) \cdot \frac{S}{J + N_0 W}$$

在强干扰主导场景（$J \gg N_0 W$）下，输出与输入信干比之比定义为**扩频处理增益 $G_p$**：

$$G_p = 10 \log_{10}\left(\frac{W}{R_b}\right) \quad (\text{dB})$$

实际接收机要维持目标误包率（如 $\text{PER} \le 1\%$），解调器要求输出 $\frac{E_b}{I_0} \ge \left(\frac{E_b}{I_0}\right)_{\min}$，且射频滤波器失配与码跟踪抖动会引入硬件实现损耗 $L_{\text{imp}}$（典型 $1.5\sim 2.5\text{ dB}$）。因此接收机真正能承受的干扰高出有用信号的最大分贝数——**干扰容限（Jamming Margin, $M_J$）** 为：

$$M_J = G_p - \left(\frac{E_b}{I_0}\right)_{\min} - L_{\text{imp}} \quad (\text{dB})$$

### 2.2 手算算例 1：IEEE 802.15.4（2.4 GHz Zigbee/Thread）抗干极限核算

依据 **IEEE Std 802.15.4-2020 Clause 12（2450 MHz O-QPSK PHY）** 标准参数 [3]，逐步手算其物理层处理增益与面对同频 Wi-Fi 时的失效点：

1. **比特率、符号率与码片率变换链**：
    - 物理层原始净数据速率 $R_b = 250\text{ kbps}$；
    - 每 $4\text{ bits}$ 组成 1 个十六进制数据符号，符号速率 $R_s = \frac{250\text{ kbps}}{4\text{ bits/symbol}} = 62.5\text{ ksymbol/s}$（符号周期 $T_s = 16\,\mu\text{s}$）；
    - 每个数据符号查表映射为一条长 $L_c = 32\text{ chips}$ 的准正交伪随机序列，码片速率为：

        $$R_c = R_s \times L_c = 62.5\times 10^3 \times 32 = 2.0\text{ Mcps}$$

    - 采用半正弦脉冲成形偏移四相相移键控（Half-Sine O-QPSK），I/Q 两路各承载 $1.0\text{ Mcps}$，信号等效主瓣噪声带宽 $W \approx R_c = 2.0\text{ MHz}$（信道中心频率间隔设为 $5\text{ MHz}$，共 16 个信道 Ch 11–26）。
2. **处理增益 $G_p$ 核算**：

    $$G_p = 10 \log_{10}\left(\frac{W}{R_b}\right) = 10 \log_{10}\left(\frac{2.0\times 10^6\text{ Hz}}{250\times 10^3\text{ bps}}\right) = 10 \log_{10}(8) = \mathbf{9.03\text{ dB}}$$

    *交叉校验*：若从符号级看，32 码片相对 1 个符号提供 $10\log_{10}(32) = 15.05\text{ dB}$ 扩频比，但每个符号承载 4 个信息比特摊薄了能量 $10\log_{10}(4) = 6.02\text{ dB}$，净比特级处理增益同样严格为 $15.05 - 6.02 = \mathbf{9.03\text{ dB}}$。
3. **同频干扰击穿门限手算**：
    准正交 16 进制检测器达到 $\text{PER} \le 1\%$（20 字节 PSDU）所需的最低比特信干噪比约为 $(E_b/I_0)_{\min} \approx 5.5\text{ dB}$，取低成本 CMOS 收发机实现损耗 $L_{\text{imp}} = 1.5\text{ dB}$，则实际干扰容限为：

    $$M_J = 9.03 - 5.5 - 1.5 = \mathbf{2.03\text{ dB}}$$

    设智能门锁与网关间距离 $10\text{ m}$，期望 Zigbee 接收信号功率 $S = -75\text{ dBm}$，则解扩器最多只能容忍 $J_{\max} = -75 + 2.03 = \mathbf{-72.97\text{ dBm}}$ 的同频带内干扰。若网关旁 $3\text{ m}$ 处有一台同频段 Wi-Fi 路由器以 $+20\text{ dBm}$ 发射 $20\text{ MHz}$ OFDM 帧（自由空间加隔墙损耗约 $50\text{ dB}$，到达总功率 $-30\text{ dBm}$；切入 Zigbee $2\text{ MHz}$ 通带内的功率为 $-30 - 10\log_{10}(20/2) = \mathbf{-40\text{ dBm}}$），干扰功率超出极限门限近 $33\text{ dB}$，$9\text{ dB}$ 处理增益被彻底击穿——只要 Wi-Fi 空口占空比高，Zigbee 只能靠 CSMA-CA 退避等待 Wi-Fi 帧间隙抢发 [7]。

---

## 3. FHSS 碰撞概率模型与自适应跳频（AFH）手算算例

### 3.1 跳频窄带碰撞与重传丢包率模型

设跳频系统共有 $N_{\text{ch}}$ 个正交跳频信道，环境中存在若干静态干扰源，共计污染了其中 $K_{\text{bad}}$ 个信道（落入即导致当前驻留包 CRC 校验失败）。在无信道感知的伪随机均匀盲跳频下，单跳碰撞概率为：

$$P_{\text{hit}} = \frac{K_{\text{bad}}}{N_{\text{ch}}}$$

若协议栈对单条应用报文允许最多 $M_{\text{tx}}$ 次不同频点的独立跳频传输（初传 + $M_{\text{tx}}-1$ 次跳频重传），则所有尝试全部撞上受扰信道的残余丢包率为：

$$P_{\text{loss}} = \left(\frac{K_{\text{bad}}}{N_{\text{ch}}}\right)^{M_{\text{tx}}}$$

### 3.2 手算算例 2：BLE 37 数据信道与 Wi-Fi 共存下的 AFH 收益

依据 **Bluetooth Core Specification v5.4 Vol. 6 Part B Section 4.5.8** [4]，BLE 将 $2400\sim 2483.5\text{ MHz}$ 划分为 40 个间隔 $2\text{ MHz}$ 的物理信道：3 个固定广播信道（Ch 37/38/39，特意避开 Wi-Fi Ch 1/6/11 主能量区）与 $N_{\text{ch}} = 37$ 个连接态数据跳频信道（Ch 0–36）。

- **干扰场景**：办公室内有 1 个满载视频流的 $20\text{ MHz}$ Wi-Fi 接入点工作在 Wi-Fi Ch 6（中心 $2437\text{ MHz}$，主瓣覆盖 $2426\sim 2448\text{ MHz}$），淹没了落在该区间内的 $11$ 个 BLE 数据信道；另有 1 台定频 $2460\text{ MHz}$ 无线工控手柄污染 $1$ 个信道，合计受扰信道 $K_{\text{bad}} = 12$ 个。
- **未开启 AFH（盲跳频）**：
    单次连接事件撞车概率 $P_{\text{hit}} = \frac{12}{37} = \mathbf{32.43\%}$。意味着平均每发 3 包就有 1 包重传，射频重传功耗上升 $\frac{1}{1 - 0.3243} - 1 = \mathbf{48.0\%}$。若工业实时传感器受时延预算限制最多允许 $M_{\text{tx}} = 3$ 次跳频尝试，残余应用层丢包率为：

    $$P_{\text{loss,blind}} = (0.3243)^3 = \mathbf{3.41\%}$$

    远劣于工业无线控制要求的 $\text{PER} \le 10^{-4}$。
- **开启自适应跳频（AFH）**：
    BLE 主设备统计各信道误包率，通过链路层控制帧 `LL_CHANNEL_MAP_IND` 下发 37-bit 信道掩码，将这 12 个受扰信道标记为 `Unused`，并通过模运算重映射函数 `remappingIndex` 把跳频序列压缩至剩余 $N_{\text{used}} = 37 - 12 = 25$ 个洁净信道上（同时满足 BLE 规范 $N_{\text{used}} \ge 2$ 与 FCC Part 15.247 跳频频谱分散法规 [6]）。收敛后主瓣重叠碰撞概率直接归零，仅剩邻道带外杂散导致的本底误包率（典型 $p_0 \approx 10^{-3}$），3 次跳频传输后的残余丢包率骤降至 $p_0^3 = \mathbf{10^{-9}}$。

---

## 4. 主流 IoT 扩频协议横向对照

除 DSSS 与 FHSS 外，远距低功耗广域网（LPWAN）广泛采用线性调频啁啾扩频（Chirp Spread Spectrum, CSS），三者的物理取舍对比如下：

| 技术指标 | DSSS（IEEE 802.15.4） | FHSS / AFH（BLE / WirelessHART） | CSS（LoRa Sub-GHz） |
| :--- | :--- | :--- | :--- |
| **物理扩频载体** | 高速伪随机码片相乘（$2\text{ Mcps}$） | 载频按伪随机序列跳变（$2\text{ MHz}$ 槽） | 频率随时间线性扫频的 Chirp 符号 |
| **典型处理增益 $G_p$** | $\mathbf{9.0\text{ dB}}$（$2\text{ MHz} / 250\text{ kbps}$） | 单跳无频谱扩展增益；靠分集规避 | $\mathbf{21\sim 36\text{ dB}}$（$\text{SF}7\sim \text{SF}12$，$125\text{ kHz}$） |
| **负信噪比解调能力** | 弱（需解扩前 $\text{SINR} \gtrsim -2\text{ dB}$） | 无（单跳 GFSK 需 $\text{SINR} \gtrsim +8\sim 12\text{ dB}$） | 极强（SF12 可在 $\text{SNR} = -20\text{ dB}$ 解调） |
| **瞬时接收机带宽** | 宽（$2\text{ MHz}$ ADC 采样） | 窄（$1\sim 2\text{ MHz}$ 单信道中频） | 极窄（$125\text{ kHz}$，热噪声底极低） |
| **同步锁定复杂度** | 需码片相位捕获（精度 $\le \pm 0.25\,\mu\text{s}$） | 需全网时隙与跳频序列对齐（ms 级） | 前导码上/下扫频共轭相乘，容忍大频偏 |
| **代表标准** | IEEE 802.15.4 (Zigbee / Thread) [3] | Bluetooth v5.4 [4], IEC 62591 [5] | LoRaWAN Regional Parameters |

---

## 5. 失效边界与工程代价

1. **宽带全频段饱和使两类扩频同时失效**：当现场同时密集部署 Wi-Fi Ch 1（$2412\text{ MHz}$）、Ch 6（$2437\text{ MHz}$）与 Ch 11（$2462\text{ MHz}$）且高负载并发时，三个 $22\text{ MHz}$ 信道吞噬了 $2.4\text{ GHz}$ 频段近 $80\%$ 频谱。此时 802.15.4 仅剩频段缝隙与尾部的 Ch 15、Ch 20、Ch 25、Ch 26 四个信道可用；BLE AFH 可用洁净信道被挤压至十余个，多台蓝牙设备被迫挤在同一窄窗内自相碰撞。高密工业车间必须锁死 Wi-Fi 2.4 GHz 信道宽度为 $20\text{ MHz}$（严禁 $40\text{ MHz}$）或将控制传感网迁往 $5\text{ GHz}$ / Sub-GHz。
2. **模拟前端远近效应（Near-Far Blocking）先于数字解扩崩溃**：$G_p = 9\text{ dB}$ 的相关增益发生在混频与模数转换**之后**。若同一网关机壳内共板的 Wi-Fi 或 4G 天线隔离度仅 $15\text{ dB}$，$+20\text{ dBm}$ 发射信号灌入 Zigbee 低噪声放大器（LNA）达 $+5\text{ dBm}$，远超 LNA 的 $1\text{ dB}$ 压缩点（典型 $\text{P}_{1\text{dB}} \approx -15\text{ dBm}$），模拟前端直接削顶饱和，后端 32 码片相关器完全无法工作。同板多射频必须部署硬件包络仲裁（PTA 三线握手机制）实现微秒级时分避让。
3. **休眠晶振漂移引发跳频失锁（Synchronization Drift）**：在工业时隙跳频网（如 IEC 62591 WirelessHART，$10\text{ ms}$ 时隙 [5]）中，收发双方必须同一毫秒跳到同一频点。若传感器采用 $\pm 20\text{ ppm}$ 普通石英晶振，双方相对最大频偏为 $40\text{ ppm}$（每秒漂移 $40\,\mu\text{s}$）。若节点连续深度休眠 $60\text{ s}$ 不对时，累计时钟偏差达 $60 \times 40\,\mu\text{s} = \mathbf{2.4\text{ ms}}$，直接超出典型 $1\text{ ms}$ 接收保护窗（Guard Time）导致整链失锁重搜，因此 FHSS 节点必须付出周期性唤醒收听信标对时的固定能耗代价。

---

## 参考文献

1. R. L. Peterson, R. E. Ziemer, and D. E. Borth, *Introduction to Spread-Spectrum Communications*, Prentice Hall, 1995, Ch. 2–3.
2. D. Torrieri, *Principles of Spread-Spectrum Communication Systems*, 4th ed., Springer, 2018.
3. IEEE Std 802.15.4-2020, *IEEE Standard for Low-Rate Wireless Networks*, May 2020 (Clause 12: O-QPSK PHY, 2450 MHz band).
4. Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Jan. 2023 (Vol. 6, Part B, Section 4.5.8 Data Channel Index Selection & Adaptive Frequency Hopping).
5. IEC 62591:2016, *Industrial networks — Wireless communication network and communication profiles — WirelessHART*, 2nd ed., 2016.
6. FCC 47 CFR Part 15.247, *Operation within the bands 902–928 MHz, 2400–2483.5 MHz, and 5725–5850 MHz*, Code of Federal Regulations.
7. L. Angrisani, M. Bertocco, D. Fortin, and A. Sona, "Experimental Study of Coexistence Issues Between IEEE 802.11b and IEEE 802.15.4 Wireless Networks," *IEEE Transactions on Instrumentation and Measurement*, vol. 57, no. 8, pp. 1514–1523, Aug. 2008.
