---
schema_version: '1.0'
id: radio-propagation-model-iot
title: 无线电传播模型在IoT覆盖规划中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - antenna-propagation-indoor-outdoor
  - fading-multipath-iot-channel
tags:
  - 传播模型
  - 路径损耗
  - Okumura-Hata
  - FSPL
  - 覆盖规划
  - LoRaWAN
  - 链路预算
---
# 无线电传播模型在IoT覆盖规划中的应用

把射频模组数据手册里的“发射功率 $+14\text{ dBm}$、接收灵敏度 $-137\text{ dBm}$（允许最大路径损耗 $151\text{ dB}$）”直接代入自由空间传播公式，会算出单台网关能覆盖半径 **$1000\text{ km}$** 的荒谬结论；而在真实的钢筋混凝土城区里，贴地安装的井盖传感器往往在 **$1.2\text{ km}$** 外就频繁掉线。两者之间相差将近 $60\text{ dB}$（一百万倍功率落差），正是地面反射相消、建筑绕射吸收与对数正态阴影衰落吃掉的物理账。

无线电传播模型将复杂的电磁波麦克斯韦边界条件浓缩为工程可算的路径损耗函数 $\text{PL}(d, f, h_b, h_m)$。做物联网基站/网关选址规划，核心就是选对传播模型、算准满足边缘连通率（如 $95\%$）所需的**阴影衰落余量 $M_{\text{fade}}$**，避免“按自由空间少建网关导致大面积盲区”或“盲目拍脑袋堆十倍网关烧穿预算”。

---

## 1. 大尺度路径损耗三大基石模型与物理推导

### 1.1 自由空间路径损耗（FSPL）：仅作绝对物理下界

在真空或完全无遮挡且第一菲涅耳区（First Fresnel Zone）净空的理想视距（LOS）下，发射功率 $P_t$ 沿半径为 $d$ 的球面均匀摊薄，能流密度为 $S = \frac{P_t G_t}{4\pi d^2}$；接收天线以有效孔径 $A_e = \frac{\lambda^2}{4\pi} G_r$（其中 $\lambda = c/f$）截取功率，得到 **Friis 传输方程** $P_r = P_t G_t G_r \left(\frac{c}{4\pi d f}\right)^2$。取对数并分离收发天线增益，即得自由空间路径损耗：

$$\text{FSPL(dB)} = 20\log_{10}\!\left(\frac{4\pi d f}{c}\right) = 20\log_{10}(d_{\text{km}}) + 20\log_{10}(f_{\text{MHz}}) + 32.44$$

每当距离 $d$ 翻一倍或频率 $f$ 翻一倍，$\text{FSPL}$ 严格增加 **$6.02\text{ dB}$**。它给出了没有任何反射与吸收时的损耗理论下限，**严禁直接用于贴地传感器覆盖半径预测**。

### 1.2 双径地面反射模型（Two-Ray Ground）：揭秘贴地传感器的 $d^{-4}$ 暴跌墙

为什么智能停车地磁、土壤墒情探头与井盖终端（天线离地高度仅 $h_r = 0.05 \sim 0.3\text{ m}$）实测距离远远不如手持终端（$h_r = 1.5\text{ m}$）？**双径地面反射模型**给出了精确数学解释：

```text
网关天线 (高 h_t) ●─────────────────────── 直射径 d_los ───────────────────────►
                  \                                                             ● 贴地传感器 (高 h_r << d)
                   \────────── 地面镜面反射径 d_ref (掠射反射系数 Γ ≈ -1) ──────↗
  ════════════════════════▲════════════════════════════════════════════════════════ 地面
```

当水平距离 $d \gg h_t, h_r$ 时，直射径与地面反射径的路程差为 $\Delta d = \sqrt{d^2 + (h_t+h_r)^2} - \sqrt{d^2 + (h_t-h_r)^2} \approx \frac{2 h_t h_r}{d}$。因为掠射角极小，地面反射系数趋近 $\Gamma \approx -1$（附加 $\pi$ 反相翻转），两路电场矢量叠加的模近似为 $\lvert 1 - e^{-j \frac{2\pi}{\lambda}\frac{2 h_t h_r}{d}} \rvert \approx \frac{4\pi h_t h_r}{\lambda d}$。跨过**临界转折距离（Crossover Distance）** $d_c = \frac{4\pi h_t h_r}{\lambda}$ 后，接收功率不再按 $d^{-2}$ 衰减，而是与**频率无关、按距离的四次方 $d^{-4}$ 断崖式暴跌**：

$$\text{PL}_{\text{Two-Ray}}(\text{dB}) \approx 40\log_{10}(d_{\text{m}}) - 20\log_{10}(h_{t,\text{m}}) - 20\log_{10}(h_{r,\text{m}}) \qquad (d \gg d_c)$$

看清后两项的杀伤力：在 $868\text{ MHz}$（$\lambda = 0.345\text{ m}$）、网关高 $h_t = 15\text{ m}$ 时，把传感器从 $h_r = 1.5\text{ m}$ 的立杆挪到 $h_r = 0.05\text{ m}$ 的地面车位上，转折距离从 $820\text{ m}$ 缩到 $27\text{ m}$，且远场路径损耗直接**凭空恶化 $20\log_{10}(1.5/0.05) = +29.5\text{ dB}$**！

### 1.3 对数距离阴影衰落模型与边缘覆盖概率 $Q$ 函数换算

在真实多障碍环境中，工程上普遍采用以参考距离 $d_0$（室内常取 $1\text{ m}$，宏站取 $100\text{ m}$ 或 $1\text{ km}$）锚定的**对数距离 + 对数正态阴影（Log-Normal Shadowing）统计模型**：

$$\text{PL}(d)\text{ [dB]} = \overline{\text{PL}}(d_0) + 10 n \log_{10}\!\left(\frac{d}{d_0}\right) + X_\sigma, \qquad X_\sigma \sim \mathcal{N}(0, \sigma^2)$$

其中 $n$ 为路径损耗指数（自由空间 $2.0$，郊区视距 $2.2\sim 2.7$，密集城区 NLOS $3.2\sim 4.5$，跨水泥楼板室内 $4.0\sim 6.0$），$X_\sigma$ 为楼宇树木遮挡引起的零均值高斯随机变量（单位 $\text{dB}$，标准差 $\sigma$ 通常在 $6 \sim 12\text{ dB}$）。

若模型算出的中值损耗 $\overline{\text{PL}}(R)$ 恰好等于链路预算的最大允许损耗 $\text{MAPL}$，那么处在小区边缘半径 $R$ 处的传感器有 $50\%$ 的概率因 $X_\sigma > 0$ 而掉线！为了保证边缘半径 $R$ 处的连通概率达到 $P_{\text{edge}}$（如工业抄表要求 $P_{\text{edge}} = 95\%$），必须在链路预算中预留**阴影衰落余量 $M_{\text{fade}}$**：

$$P_{\text{edge}}(R) = \Pr\!\big(X_\sigma \le M_{\text{fade}}\big) = 1 - Q\!\left(\frac{M_{\text{fade}}}{\sigma}\right) \implies M_{\text{fade}} = \sigma \cdot Q^{-1}(1 - P_{\text{edge}})$$

例如在城区 $\sigma = 8\text{ dB}$ 时：
- 要求边缘连通率 $P_{\text{edge}} = 90\%$（$Q^{-1}(0.10) = 1.282$）$\implies$ 需扣减余量 **$M_{\text{fade}} = 8 \times 1.282 = 10.25\text{ dB}$**；
- 要求边缘连通率 $P_{\text{edge}} = 95\%$（$Q^{-1}(0.05) = 1.645$）$\implies$ 需扣减余量 **$M_{\text{fade}} = 8 \times 1.645 = 13.16\text{ dB}$**；
（注：按 Jakes 小区面积积分公式，边缘连通率达 $90\%$ 时，整个圆形覆盖区内部平均面积覆盖率 $P_{\text{area}}$ 已高达 $\approx 96\%\sim 98\%$。）

---

## 2. 宏站与室内经验公式：Okumura-Hata 与 COST-231 多墙模型

### 2.1 Okumura-Hata 城区/郊区宏覆盖精确公式（Sub-GHz LPWAN 主力）

对于架设在铁塔或高层楼顶的 LoRaWAN / NB-IoT 宏基站，**Okumura-Hata 模型**（严格适用参数域：载频 $f \in [150, 1500]\text{ MHz}$，基站有效挂高 $h_b \in [30, 200]\text{ m}$，终端高度 $h_m \in [1, 10]\text{ m}$，水平距离 $d \in [1, 20]\text{ km}$；若载频升至 $1500\sim 2000\text{ MHz}$ 如 LTE Band 3，则改用 **COST-231 Hata** 扩展式）给出城区中值路径损耗（单位 $\text{dB}$）：

$$L_{\text{urban}}(\text{dB}) = 69.55 + 26.16\log_{10}(f_{\text{MHz}}) - 13.82\log_{10}(h_{b,\text{m}}) - a(h_m) + \big[44.9 - 6.55\log_{10}(h_{b,\text{m}})\big]\log_{10}(d_{\text{km}})$$

其中中小城市终端高度修正因子为：

$$a(h_m) = \big[1.1\log_{10}(f_{\text{MHz}}) - 0.7\big] h_{m,\text{m}} - \big[1.56\log_{10}(f_{\text{MHz}}) - 0.8\big]$$

郊区修正则在城区基础上减去环境开阔增益：$L_{\text{suburban}} = L_{\text{urban}} - 2\big[\log_{10}(f_{\text{MHz}}/28)\big]^2 - 5.4$。注意距离项系数 $44.9 - 6.55\log_{10}(h_b)$：当基站高 $h_b = 30\text{ m}$ 时，该系数为 $44.9 - 9.68 = \mathbf{35.22}$，完美对应等效路径损耗指数 **$n = 3.522$**！

### 2.2 COST-231 多墙室内模型（Multi-Wall Model，智能楼宇 Wi-Fi/Zigbee）

室内办公楼或医院切忌套用宏站 Hata 公式，而应使用 **COST-231 多墙模型**（或 ITU-R P.1238）：

$$L_{\text{indoor}}(\text{dB}) = \text{FSPL}(d_{\text{m}}, f) + L_c + \sum_{i=1}^{W} k_{wi} L_{wi} + k_f^{\left(\frac{k_f + 2}{k_f + 1} - b\right)} L_f$$

其中 $k_{wi}$ 为射线穿过的第 $i$ 类墙体扇数（$2.4\text{ GHz}$ 下石膏板隔断墙 $L_{w1} \approx 3.5\text{ dB}$，实心砖混承重墙 $L_{w2} \approx 10 \sim 15\text{ dB}$，双层镀膜 Low-E 玻璃幕墙高达 $18\sim 25\text{ dB}$），$k_f$ 为穿透钢筋混凝土楼板层数（单层 $L_f \approx 18\text{ dB}$，经验指数 $b \approx 0.46$ 体现跨多层后沿窗外衍射绕行的次线性饱和）。

---

## 3. 不跳步手算算例：某主城区 $100\,\text{km}^2$ 水表网究竟要建几台网关？

**工程任务**：某水务集团需在面积 $A_{\text{total}} = 100\,\text{km}^2$ 的中等主城区部署 LoRaWAN 远传水表网（工作频点 $f = 868\text{ MHz}$，终端安装在一楼表箱高 $h_m = 1.2\text{ m}$，网关架设在 $h_b = 30\text{ m}$ 楼顶）。
**链路预算参数**：终端 $P_{\text{TX}} = +14\text{ dBm}$，终端内置弹簧天线净增益 $G_m = -2\text{ dBi}$，网关玻璃钢全向天线增益扣除馈线损耗后净增益 $G_b = +4\text{ dBi}$；为预留 ADR 容量、避免全网锁死在最慢的 SF12，规划基准采用 **SF10**（$BW=125\text{ kHz}$，网关 SX1302 灵敏度 $S_{\text{rx}} = -132.0\text{ dBm}$）。
**遮挡与可靠性要求**：一楼金属/水泥表箱穿透损耗 $L_{\text{in}} = 15.0\text{ dB}$，城区阴影标准差 $\sigma = 8.0\text{ dB}$，要求小区边缘一次连通率 $P_{\text{edge}} = 95\%$（前文已算得阴影余量 $M_{\text{fade}} = 13.16\text{ dB}$）。

我们来逐步手算室外传播可支配的最大中值路径损耗 $L_{\text{urban,max}}$ 及网关数量：
1. **计算可用室外中值路径损耗预算**：

    $$\text{MAPL}_{\text{gross}} = P_{\text{TX}} + G_m + G_b - S_{\text{rx}} = 14 - 2 + 4 - (-132.0) = 148.0\text{ dB}$$

    扣除室内表箱穿透损耗与 $95\%$ 边缘阴影余量：

    $$L_{\text{urban,max}} = 148.0 - L_{\text{in}} - M_{\text{fade}} = 148.0 - 15.0 - 13.16 = \mathbf{119.84\text{ dB}}$$

2. **代入 Okumura-Hata 公式反解单站覆盖半径 $R$**：
    已知 $\log_{10}(868) \approx 2.9385$，$\log_{10}(30) \approx 1.4771$：
    - 终端高度修正项：$a(1.2) = (1.1 \times 2.9385 - 0.7) \times 1.2 - (1.56 \times 2.9385 - 0.8) = 3.039 - 3.784 = \mathbf{-0.745\text{ dB}}$；
    - $1\text{ km}$ 基准截距损耗：$L_0 = 69.55 + 26.16(2.9385) - 13.82(1.4771) - (-0.745) = 69.55 + 76.87 - 20.41 + 0.745 = \mathbf{126.76\text{ dB}}$；
    - 距离斜率项：$K_d = 44.9 - 6.55(1.4771) = \mathbf{35.22}$；
    令 $126.76 + 35.22 \log_{10}(R_{\text{km}}) = 119.84$：

    $$\log_{10}(R_{\text{km}}) = \frac{119.84 - 126.76}{35.22} = -0.1965 \implies R = 10^{-0.1965} \approx \mathbf{0.636\text{ km}}$$

3. **正六边形蜂窝无缝拼接计算总网关台数**：
    单个正六边形站点有效不重叠覆盖面积为 $A_{\text{cell}} = \frac{3\sqrt{3}}{2} R^2 \approx 2.598 \times (0.636)^2 \approx \mathbf{1.051\,\text{km}^2}$。
    覆盖 $100\,\text{km}^2$ 主城区至少需要：

    $$N_{\text{gw}} = \left\lceil \frac{100\,\text{km}^2}{1.051\,\text{km}^2} \right\rceil = \mathbf{96\text{ 台网关}}$$

    （若菜鸟工程师忘了扣阴影余量和表箱损耗，或误套自由空间 FSPL，算出会以为“2~4 台网关盖全城”，一上线至少 $85\%$ 的水表彻底失联！）

---

## 4. 真实失效边界与现网勘测铁律

1. **经验模型的“参数越界失真”**：
    很多开源规划脚本不管网关装在多矮的位置都硬套 Okumura-Hata 公式。一旦把网关装在 $h_b = 4\text{ m}$ 的路灯杆上（远低于 Hata 规定的 $30\text{ m}$ 下限，低于周边建筑屋顶高度），电磁波从“屋顶上方绕射下沉”突变为“街道峡谷波导与拐角急剧遮挡（ITU-R P.1411 机制）”，直接代 Hata 公式会比真实路损乐观 $15 \sim 25\text{ dB}$！微站/灯杆站必须改用 **Walfisch-Ikegami（COST-231 WI）** 或基于三维建筑矢量的射线追踪（Ray Tracing）。
2. **第一菲涅耳区（Fresnel Zone）净空被忽视**：
    即使两座山头之间肉眼能互相看见（几何 LOS），在距离 $d = 4\text{ km}$、载频 $868\text{ MHz}$（$\lambda = 0.345\text{ m}$）时，链路中点的第一菲涅耳椭球半径高达 $r_1 = \frac{1}{2}\sqrt{\lambda d} = 0.5\sqrt{0.345 \times 4000} \approx \mathbf{18.6\text{ m}}$！只要中间的树梢、铁皮厂房屋脊或水面侵入这 $18.6\text{ m}$ 半径空间的 $40\%$ 以上，绕射相消就会凭空产生 $6\sim 16\text{ dB}$ 的附加损耗；跨水面还会遭遇潮汐涨落引起的周期性双径镜面深零陷。
3. **季节性植被含水率与金属货架动态遮挡**：
    冬季落叶期验收合格的农业/林业网关，到了盛夏阔叶林树液充盈期，$900\text{ MHz}\sim 2.4\text{ GHz}$ 穿过 $50\text{ m}$ 湿树冠会新增 $8\sim 18\text{ dB}$ 衰减（ITU-R P.833 植被衰减）；立体仓库空仓调测全绿，堆满金属托盘货物后多径阴影标准差 $\sigma$ 直接从 $5\text{ dB}$ 跳到 $12\text{ dB}$。因此**传播模型只能给出首轮站址初筛，终验必须以“满载/盛夏工况下边缘第 5 百分位（P5）RSSI 与包成功率路测回归校准 $n, \sigma$”为准**。

## 参考文献

[1] T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2nd ed. Upper Saddle River, NJ, USA: Prentice Hall, 2002.
[2] M. Hata, "Empirical formula for propagation loss in land mobile radio services," *IEEE Transactions on Vehicular Technology*, vol. 29, no. 3, pp. 317–325, Aug. 1980.
[3] Y. Okumura, E. Ohmori, T. Kawano, and K. Fukuda, "Field strength and its variability in VHF and UHF land-mobile radio service," *Review of the Electrical Communication Laboratory*, vol. 16, no. 9–10, pp. 825–873, Sept.–Oct. 1968.
[4] European Commission, *Digital Mobile Radio Towards Future Generation Systems (COST 231 Final Report)*, EUR 18957, Brussels, Belgium, 1999.
[5] ITU-R, *Propagation data and prediction methods for the planning of indoor radiocommunication systems and radio local area networks in the frequency range 300 MHz to 450 GHz*, Recommendation ITU-R P.1238-12, Aug. 2023.
[6] J. Petäjäjärvi, K. Mikhaylov, A. Roivainen, T. Hänninen, and M. Pettissalo, "On the coverage of LPWANs: Range evaluation and channel attenuation model for LoRa technology," in *Proc. ITST*, Copenhagen, Denmark, Dec. 2015, pp. 55–59.
