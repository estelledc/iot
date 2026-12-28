---
schema_version: '1.0'
id: corrosion-sensor-structural-health
title: 腐蚀传感器在结构健康监测IoT中的应用
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
- electrochemical-gas-sensor-principle
tags:
- 传感器
- 异常检测与时序
- 工业物联网
- 医疗健康IoMT
---

# 腐蚀传感器在结构健康监测IoT中的应用

埋地油气长输管道、跨海大桥箱梁钢筋或化工厂循环水冷却管网的金属腐蚀具有极强的隐蔽性——等到外壁肉眼可见锈斑或渗漏时，管壁往往已减薄超过 $50\%$，面临非计划停产甚至爆管事故。传统人工定期停机拆取失重试片（Weight-Loss Coupon）每 3–6 个月才能拿到一个时间平均数，完全抓不到缓蚀剂断加、工艺介质 $\text{pH}$ 骤降或氯离子突增引起的短期剧烈腐蚀事件。

将**电阻法（ER）、线性极化电阻（LPR）与超声壁厚（UT）传感器**接入低功耗无线 IoT 节点，可在不中断工况的前提下连续量化金属累积损耗与瞬时腐蚀速率。但在真实工业现场，腐蚀传感最致命的坑在于**纳欧级微弱电阻的温度漂移、LPR 经验系数 $B$ 失真导致速率误判 2–3 倍，以及均匀腐蚀探头对局部点蚀（Pitting）的天然盲区**。

---

## 1. 四类主流在线腐蚀传感原理与适用边界

| 传感方法 | 直接物理观测量 | 能否用于非电解质（油/气/大气） | 响应时间 | 典型精度与核心局限 |
| :--- | :--- | :---: | :---: | :--- |
| **电阻法（ER）** | 暴露试片与参考试片电阻比 | **能**（油、气、土壤、水均可） | 小时–天级 | 分辨率可达 $0.25\text{ }\mu\text{m}$ 累积壁厚损失；对**局部点蚀不敏感** |
| **线性极化电阻（LPR）** | 小电压扰动（$\pm 10\text{ mV}$）下的极化电流 | **不能**（必须连续导电电解液） | 分钟级 | 直接给出瞬时腐蚀速率（$\text{mm/a}$）；溶液电阻大或 $B$ 值漂移时误差显著 |
| **电偶电流（ZRA）** | 异种金属间零电阻电流 | 需电解液或表面液膜 | 秒–分钟级 | 极灵敏反映环境腐蚀性突变（如结露、$\text{Cl}^-$ 侵入）；仅定性/半定量 |
| **超声测厚（UT）** | 超声纵波往返飞行时间 $\Delta t$ | **能**（非侵入式外壁贴装） | 分钟级 | 直接测真实剩余壁厚（精度 $\pm 0.02\text{–}0.05\text{ mm}$）；需耐高温耦合剂与声速温补 |

---

## 2. ER 温度自补偿公式与 LPR Stern–Geary 定量手算

### 2.1 电阻法（ER）双试片比值消温漂原理

金属导线电阻率 $\rho(T)$ 随温度变化剧烈（碳钢温度系数 $\alpha \approx 0.0045\text{ }^\circ\text{C}^{-1}$）：温度波动 $10\text{ }^\circ\text{C}$ 就会引起 $4.5\%$ 的电阻变化，足以彻底淹没微米级腐蚀引起的截面积缩小！因此工业 ER 探头必须采用**四线开尔文测量 + 同温同材质封闭参考试片**：

```text
ER 探头双试片比值测量电路（屏蔽温度漂移与引线接触电阻）
==========================================================================
               I_exc (恒流脉冲 100 mA，测完即断电防自热)
                 │
    ┌────────────┴────────────┐
    │  暴露传感试片 R_exp     │  <── 直接接触腐蚀介质，截面积 A_exp 随时间减小
    │  (初始厚 d_0, 长 L)     │      V_exp (高阻仪表放大器 + 24-bit Sigma-Delta ADC)
    ├─────────────────────────┤
    │  密封参考试片 R_ref     │  <── 封在探头内部，同材质同温度但不受腐蚀 (A_ref 恒定)
    │  (与 R_exp 紧邻热耦合)  │      V_ref
    └────────────┬────────────┘
                 ▼
                GND
```

因为 $R_{\text{exp}} = \rho(T)\frac{L}{W \cdot d_{\text{exp}}}$ 且 $R_{\text{ref}} = \rho(T)\frac{L}{W \cdot d_{\text{ref}}}$，两者取比值时 $\rho(T)$ 与激励电流 $I_{\text{exc}}$ 同时精确抵消：

$$
\frac{V_{\text{exp}}}{V_{\text{ref}}} = \frac{R_{\text{exp}}}{R_{\text{ref}}} = \frac{d_{\text{ref}}}{d_{\text{exp}}} \implies \text{累积金属损失 } \Delta d = d_0 - d_{\text{exp}} = d_0 \left(1 - \frac{R_{\text{exp},0} / R_{\text{ref},0}}{R_{\text{exp}}(t) / R_{\text{ref}}(t)}\right)
$$

### 2.2 LPR 法 Stern–Geary 方程与碳钢腐蚀速率不跳步手算

在接近开路腐蚀电位 $E_{\text{corr}}$ 的微小线性极化区（通常施加 $\Delta E = \pm 10\text{ mV}$ 阶跃或低频扫描），极化电阻 $R_p = (\Delta E / \Delta I)_{\Delta E \to 0}$ 与腐蚀电流 $I_{\text{corr}}$ 满足 **Stern–Geary 方程（ASTM G59）**：

$$
I_{\text{corr}} = \frac{B}{R_p}, \quad B = \frac{\beta_a \beta_c}{2.303 (\beta_a + \beta_c)}
$$

由法拉第电解定律，将腐蚀电流密度 $i_{\text{corr}} = I_{\text{corr}} / A$ 换算为工程常用的年平均腐蚀速率 $\text{CR}$（单位 $\text{mm/a}$）：

$$
\text{CR} = K \cdot \frac{i_{\text{corr}} \cdot \text{EW}}{\rho_{\text{metal}}}
$$

其中 $K = 3.27 \times 10^{-3}\text{ mm}\cdot\text{g}/(\mu\text{A}\cdot\text{cm}\cdot\text{yr})$，$\text{EW}$ 为金属当量，$\rho_{\text{metal}}$ 为金属密度（$\text{g/cm}^3$）。

**工程场景手算**：循环冷却水碳钢管道上安装一支三电极（工作电极 WE、辅助电极 CE、参比电极 RE）LPR 探头，工作电极暴露面积 $A = 5.0\text{ cm}^2$。碳钢（按纯铁 $\text{Fe} \to \text{Fe}^{2+} + 2e^-$ 计）当量 $\text{EW} = 55.85 / 2 = 27.925$，密度 $\rho_{\text{Fe}} = 7.87\text{ g/cm}^3$，该中性水体系标定后的 Stern–Geary 常数 $B = 26\text{ mV}$。实测施加 $\Delta E = +10\text{ mV}$ 时稳态极化电流变化 $\Delta I = 40\text{ }\mu\text{A}$。

1. **计算极化电阻 $R_p$**（假设已通过高频阻抗扣除溶液欧姆压降 $R_s$）：

    $$
    R_p = \frac{\Delta E}{\Delta I} = \frac{10 \times 10^{-3}\text{ V}}{40 \times 10^{-6}\text{ A}} = \mathbf{250\text{ }\Omega}
    $$

2. **计算腐蚀电流 $I_{\text{corr}}$ 与电流密度 $i_{\text{corr}}$**：

    $$
    I_{\text{corr}} = \frac{B}{R_p} = \frac{26 \times 10^{-3}\text{ V}}{250\text{ }\Omega} = 104\text{ }\mu\text{A}, \quad i_{\text{corr}} = \frac{104\text{ }\mu\text{A}}{5.0\text{ cm}^2} = \mathbf{20.8\text{ }\mu\text{A/cm}^2}
    $$

3. **换算为年腐蚀速率 $\text{CR}$**：

    $$
    \text{CR} = 3.27 \times 10^{-3} \times \frac{20.8 \times 27.925}{7.87} = \mathbf{0.241\text{ mm/a}} \quad (\approx \mathbf{9.5\text{ mpy}})
    $$

对照 **NACE SP0775** 管道内腐蚀严重度分级标准（$< 0.025\text{ mm/a}$ 低、$0.025\text{–}0.12\text{ mm/a}$ 中、$0.13\text{–}0.25\text{ mm/a}$ 高、$> 0.25\text{ mm/a}$ 严重），该管道已处于**高腐蚀风险边缘**，IoT 平台应立即触发缓蚀剂加注复核告警。

---

## 3. 低功耗无线 IoT 节点硬件设计与现场布点

腐蚀属于慢变物理过程，无需秒级高频采样。典型本质安全型（Ex ia）防爆无线节点采用 **“休眠 + 定时唤醒激励 + 断电上报”** 架构：

1. **采样占空比与电池预算**：每 $1\text{ h}$ 唤醒一次，恒流脉冲激励 ER 探头 $200\text{ ms}$（$100\text{ mA}$），通过 24-bit 低噪声 $\Sigma$-$\Delta$ ADC（如 ADS124S08）完成正反向电流斩波采样以消除热电偶寄生电动势，随后通过 LoRaWAN 或 NB-IoT 上报（有效发射 $1\text{ s}$、$120\text{ mA}$），其余 $3598.8\text{ s}$ 整机进入 $15\text{ }\mu\text{A}$ 深度睡眠。平均电流仅约 **$54\text{ }\mu\text{A}$**，单节 $19\text{ Ah}$ 锂亚硫酰氯（$\text{Li-SOCl}_2$）D 型电池可支撑 **$> 5$ 年**免维护运行。
2. **必须联动环境辅测**：单独看 ER/LPR 曲线很难归因。工程部署应同步采集介质温度、$\text{pH}$、电导率/氯离子浓度（管道内）或表面润湿时间 TOW（大气结构），将腐蚀速率跃升与工艺工况波动直接关联。
3. **关键安装点位**：水平管道须装在**底部 6 点钟方向**（积水与沉积物区，最易发生垢下腐蚀）以及**弯头冲刷外侧、焊缝热影响区与低洼积液盲端**，而不是水流平稳的管道顶部。

---

## 4. 工程失效边界与误判陷阱

| 失效与误判源 | 物理机理 | 工程应对边界 |
| :--- | :--- | :--- |
| **溶液欧姆压降 $I R_s$ 掩盖真实 $R_p$** | 在低电导率水或油水乳液中，溶液电阻 $R_s$ 可高达数千欧姆，LPR 实测为 $R_p + R_s$，导致计算出的腐蚀速率被严重低估 | 采用**三电极体系**（独立参比电极）并叠加 $1\text{–}10\text{ kHz}$ 高频交流阻抗（EIS）实测扣除 $R_s$ |
| **经验 $B$ 值硬编码失真** | 多数商用变送器默认 $B = 26\text{ mV}$，但钝化膜形成或含 $\text{H}_2\text{S}/\text{CO}_2$ 体系的真实 $B$ 值可在 $13\text{–}52\text{ mV}$ 间波动 | 投运初期用 90 天失重试片（ASTM G1）做现场标定修正 $B$ 值；线上重点监控速率相对倍率变化 |
| **ER 探头漏报致命点蚀（Pitting）** | ER 测量的是试片全截面平均电阻变化；若出现局部深点蚀穿孔，试片总截面积变化不足 $2\%$，ER 曲线几乎无告警 | 高风险氯离子/微生物腐蚀（MIC）段采用 **ER + 超声测厚（UT）或电化学噪声（EN）** 组合监测 |
| **探头自身消耗殆尽与结垢钝化** | ER 试片腐蚀掉 $50\%$ 有效厚度后进入非线性失效区；油泥/钙镁水垢覆盖电极会导致 LPR 读数骤降为“假安全” | 选用带可在线带压插拔（Retrievable Access Fitting）的探头；当 ER 剩余寿命 $< 20\%$ 时自动发更换工单 |

---

## 参考文献

1. NACE SP0775-2023 (AMPP), *Preparation, Installation, Analysis, and Interpretation of Corrosion Coupons in Oilfield Operations*, AMPP, 2023.
2. ASTM G59-97(2020), *Standard Test Method for Conducting Potentiodynamic Polarization Resistance Measurements*, ASTM International, 2020.
3. ASTM G96-90(2018), *Standard Guide for Online Monitoring of Corrosion in Plant Equipment (Electrical and Electrochemical Methods)*, ASTM International, 2018.
4. ISO 9223:2012, *Corrosion of metals and alloys — Corrosivity of atmospheres — Classification, determination and estimation*, ISO, 2012.
5. M. Stern and A. L. Geary, "Electrochemical Polarization: I. A Theoretical Analysis of the Shape of Polarization Curves," *Journal of the Electrochemical Society*, vol. 104, no. 1, pp. 56–63, 1957.
6. Emerson / Roxar, *CorrLog and Electrical Resistance (ER) / LPR Field Corrosion Monitoring Engineering Manual*, 2020.
