---
schema_version: '1.0'
id: lifi-visible-light-communication
title: 可见光通信 LiFi 技术：用灯光传数据
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - infrared-communication-irda-iot
  - hybrid-connectivity-multi-protocol
tags:
  - LiFi
  - VLC
  - 802.11bb
  - OFDM
  - 可见光定位
  - LED
  - 光无线通信
---
# 可见光通信 LiFi 技术：用灯光传数据

在医院核磁共振（MRI）与重症监护室、航空航天机舱、核电站控制室以及高密机密会议室中，传统射频 Wi-Fi 面临三重物理死结：**电磁干扰（EMI）危及精密医疗/航电仪器、$2.4/5\text{ GHz}$ 频谱被上百台设备挤爆、以及射频信号穿墙外泄导致物理层窃听隐患**。

**可见光通信（Visible Light Communication, VLC）与光保真无线网（LiFi，IEEE 802.11bb-2023 标准化）** 利用天花板现成的白光 LED 照明灯具（或近红外隐形光束），以肉眼完全无法察觉的数兆赫兹至数百兆赫兹速率微幅调制光强，在 $380\sim 780\text{ nm}$ 光谱（**可用光频谱宽达 $300\text{ THz}$，是全部无线电射频频谱总和的 $10,000$ 倍且完全免牌照！**）上构建高速双向无线局域网：灯光照到哪里，网络就覆到哪里；一堵不透明的墙壁就是绝对的物理防火墙与空间零干扰隔离带。

---

## 1. IM/DD 光信道物理机理与光 OFDM 改造（DCO-OFDM / ACO-OFDM）

射频通信可以任意调制电磁波的**复数幅度与相位**（双极性，可正可负）；但低成本商用 LED 发光的是非相干宽谱光，光电二极管（PD）只能检测入射光强（功率），因此 LiFi 物理层采用**强度调制与直接检测（Intensity Modulation / Direct Detection, IM/DD）**——发射驱动光强信号 $x(t)$ 必须满足两条硬物理铁律：**① 必须是纯实数（Real-Valued）；② 必须严格非负（$x(t) \ge 0$，光不可能发出“负亮度”！）**。

```text
LiFi IM/DD 双向链路架构 (典型下行可见光 + 上行近红外，防终端屏幕刺眼闪光!):
  [数据比特] ─► 厄米共轭映射 ─► N点IFFT (纯实数) ─► 加直流偏置 I_DC (非负) ─► LED 照明驱动灯
                                                                                  │ (朗伯光信道 H_0)
  [解调比特] ◄─ N点FFT ◄─ ADC采样 ◄─ 跨阻放大器 TIA (低噪) ◄─ 雪崩/PIN 光电二极管 PD ◄──┘
```

为了在不失真的前提下把高速 OFDM 塞进实数非负光强里，LiFi（含 IEEE 802.11bb）采用两项核心信号处理改造：
1. **厄米共轭对称约束（Hermitian Symmetry）保实数**：
    在做 $N$ 点 IFFT 前，强行规定后半段子载波等于前半段子载波的复共轭 $X_{N-k} = X_k^*$（且令直流 $X_0 = X_{N/2} = 0$）。傅里叶逆变换后虚部完美抵消，输出纯实数时域信号 $x[n] \in \mathbb{R}$（代价是有效独立数据子载波数减半为 $N/2 - 1$）。
2. **直流偏置光 OFDM（DCO-OFDM）保非负**：
    给双极性实信号 $x(t)$ 叠加一个正直流偏置电流 $I_{\text{DC}} = \mu \sqrt{\mathbb{E}[x^2(t)]}$（恰好就是 LED 正常照明所需的点亮工作电流！），并将极少数低于零点或高于 LED 线性饱和上限的尖峰削波（Clipping）。相比奇数子载波单极性方案（ACO-OFDM，频谱效率再减半），DCO-OFDM 在同时承担室内照明的灯具上频谱效率最高。

### 1.1 决定速率天花板的硬件瓶颈：荧光粉白光 LED 的 $3\text{ dB}$ 调制带宽墙

为什么普通几十块钱的家用 LED 灯泡直接改造成 LiFi 速率很慢？因为白光 LED 靠“蓝光芯片（$450\text{ nm}$）激发黄色 YAG 荧光粉”混合成白光：蓝光芯片本身开关速度很快（响应带宽 $\approx 20\sim 30\text{ MHz}$），但黄色荧光粉存在长达数百纳秒的**余辉弛豫时间**，导致整灯 $3\text{ dB}$ 调制带宽被死死卡在 **$2 \sim 5\text{ MHz}$**！
工程破局三招：
- **接收端加装蓝色滤光片（Blue Filter）**：直接滤掉拖泥带水的黄光成分，只收响应极快的蓝光分量，带宽瞬间拓宽至 **$15\sim 20\text{ MHz}$**（代价是损失约 $60\%$ 总接收光功率）；
- **改用 RGB 三基色 LED 或 Micro-LED / VCSEL 激光器**：彻底抛弃慢速荧光粉，Micro-LED 调制带宽突破 **$100\sim 400\text{ MHz}$**，VCSEL 激光更是可达数 GHz，支撑 IEEE 802.11bb 的 **$\mathbf{10\text{ Mbps} \sim 9.6\text{ Gbps}}$** 全档位速率！

---

## 2. 光学链路预算与香农速率不跳步手算算例

设天花板吊顶高 $h = 2.5\text{ m}$ 处装有一盏标准朗伯 LED 灯（发射半功率角 $\Phi_{1/2} = 60^\circ \implies$ 朗伯阶数 $m = -\frac{\ln 2}{\ln(\cos 60^\circ)} = \mathbf{1}$），总发射光功率 $P_t = 5.0\text{ W}$（其中可用于交流调制的有效交流光功率 $P_{\text{ac}} = 1.5\text{ W}$）。桌面（高 $0.8\text{ m}$，垂直距离 $d = 1.7\text{ m}$，正下方 $\phi = \psi = 0^\circ$）放置一台 LiFi 接收机，配备有效感光面积 $A_{\text{PD}} = 1.0\,\text{cm}^2 = 10^{-4}\,\text{m}^2$、光电响应度 $R_{\text{PD}} = 0.5\text{ A/W}$、光学聚光透镜增益 $g(\psi) = 2.0$ 的硅 PIN 光电二极管，调制带宽 $B = 20\text{ MHz}$。

1. **计算光信道直流增益 $H(0)$**：

    $$H(0) = \frac{(m+1) A_{\text{PD}}}{2\pi d^2} \cos^m(\phi)\, g(\psi) \cos(\psi) = \frac{2 \times 10^{-4}}{2\pi \times (1.7)^2} \times 1 \times 2.0 = \frac{4\times 10^{-4}}{18.158} \approx \mathbf{2.203\times 10^{-5}}$$

2. **计算接收端有效交流光功率与光电流**：
    - 到达 PD 的交流光功率：$P_{r,\text{ac}} = P_{\text{ac}} \cdot H(0) = 1.5\text{ W} \times 2.203\times 10^{-5} = \mathbf{33.04\,\mu\text{W}}$；
    - 转换出的有效信号光电流：$i_s = R_{\text{PD}} \cdot P_{r,\text{ac}} = 0.5\text{ A/W} \times 33.04\,\mu\text{W} = \mathbf{16.52\,\mu\text{A}}$；
    - 电信号功率（归一化至 $1\,\Omega$）：$S_{\text{elec}} = i_s^2 = (16.52\times 10^{-6})^2 = \mathbf{2.729\times 10^{-10}\text{ A}^2}$。
3. **计算散粒噪声（Shot Noise，由环境光与照明直流产生）+ 跨阻放大器热噪声**：
    室内强背景光下直流光电流 $I_{\text{bg}} = 500\,\mu\text{A}$，双边噪声电流谱密度 $N_0 \approx 2 q I_{\text{bg}} + \frac{4 k_B T}{R_f} \approx 2(1.6\times 10^{-19})(5\times 10^{-4}) + \frac{4(1.38\times 10^{-23})(300)}{1000} \approx 1.6\times 10^{-22} + 1.66\times 10^{-23} \approx 1.77\times 10^{-22}\text{ A}^2/\text{Hz}$。
    在 $B = 20\text{ MHz}$ 带宽内总电噪声功率为：

    $$N_{\text{elec}} = N_0 B = 1.77\times 10^{-22} \times 20\times 10^6 = \mathbf{3.54\times 10^{-15}\text{ A}^2}$$

4. **电域信噪比 $\text{SNR}_{\text{elec}}$ 与 DCO-OFDM 理论吞吐天花板**：

    $$\text{SNR}_{\text{elec}} = \frac{2.729\times 10^{-10}}{3.54\times 10^{-15}} \approx 77,090\ (\mathbf{+48.9\text{ dB}}!)$$

    计入厄米对称半带宽与高阶 64-QAM（$\text{SNR}$ 绰绰有余，实际受 LED 线性失真与削波噪声封顶在约 $+30\text{ dB}$ 有效 SINR，取 $\eta \approx 4.5\text{ bps/Hz}$）：

    $$R_{\text{LiFi}} \approx \frac{B}{2} \cdot \eta = 10\text{ MHz} \times 4.5 = \mathbf{45\text{ Mbps}}$$

    （只需一盏普通 $5\text{ W}$ 桌面台灯，在无任何射频辐射下就能跑出数十 Mbps 的洁净带宽！同时每盏天花板 LED 灯只需极低速广播自己的 ID，手机/AGV 摄像头即可借助**可见光定位 VLP** 实现 **$5 \sim 20\text{ cm}$** 的室内无射频厘米级定位。）

---

## 3. 真实失效边界与商业落地四大硬障碍

1. **视距遮挡（Shadowing）引发的“挥手即断网”**：
    可见光波长极短（$0.5\,\mu\text{m}$），**几乎没有任何绕射穿障能力**！只要用户把手机揣进口袋、或者工业车间有人走到传感器与吊顶灯之间，直射光功率瞬间暴跌 $100\%$（漫反射光功率往往比直射弱 $20\sim 30\text{ dB}$）。因此 **LiFi 绝不能单独作为通用移动终端的唯一接入网**，必须采用 **LiFi + Wi-Fi 混合异构聚合（Hybrid LiFi/Wi-Fi）**：LiFi 卸载 $90\%$ 的固定/定点大流量，遮挡瞬间 $50\text{ ms}$ 内无感切回 Wi-Fi 兜底。
2. **上行链路（Uplink）的“人眼刺眼”难题**：
    天花板灯照下来没问题，但如果要求用户手里的平板电脑或 IoT 节点朝天花板发一束高亮可见光做上行回传，强光会直接刺伤人眼且极度费电！因此 **IEEE 802.11bb 商用 LiFi 架构普遍采用非对称双波段：下行用可见光（或 $850\sim 940\text{ nm}$ 近红外），上行强制使用不可见的 $940\text{ nm}$ 近红外光或直接借道 Wi-Fi/BLE 射频上行**。
3. **强烈太阳光直射导致的 PD 饱和盲区**：
    室外阳光辐照度高达 $1000\text{ W/m}^2$，直接打在未加窄带干涉滤光片的光电二极管上会产生毫安级直流光电流，把跨阻放大器（TIA）瞬间推入饱和削顶区，通信完全中断。LiFi 天然局限于室内受控光照环境或水下蓝绿光短距特种通信。
4. **灯具回传改造与生态鸡生蛋困境**：
    普通灯具天花板里只拉了两根 $220\text{ V}$ 交流电线，根本没有网线！要让全楼百盏灯变身 LiFi 接入点，必须大规模重拉 PoE 网线或叠加电力线载波（PLC）回传，单点改造成本远超吊顶装一台 Wi-Fi 6 AP，目前商业落地仍高度聚焦于国防保密、医疗手术室、机舱与无射频工业洁净室等刚需细分赛道。

## 参考文献

[1] IEEE Standard for Information Technology—Telecommunications and Information Exchange Between Systems—Local and Metropolitan Area Networks—Part 11: Wireless LAN MAC and PHY Specifications Amendment 6: Light Communications, *IEEE Std 802.11bb-2023*, Nov. 2023.
[2] H. Haas, L. Yin, Y. Wang, and C. Chen, "What is LiFi?" *Journal of Lightwave Technology*, vol. 34, no. 6, pp. 1533–1544, Mar. 2016.
[3] P. H. Pathak, X. Feng, P. Hu, and P. Mohapatra, "Visible light communication, networking, and sensing: A survey, potential and challenges," *IEEE Communications Surveys & Tutorials*, vol. 17, no. 4, pp. 2047–2077, 4th Quart. 2015.
[4] S. Dimitrov and H. Haas, *Principles of LED Light Communications: Towards Networked Li-Fi*. Cambridge, U.K.: Cambridge Univ. Press, 2015.
[5] J. Armstrong, "OFDM for optical communications," *Journal of Lightwave Technology*, vol. 27, no. 3, pp. 189–204, Feb. 2009.
