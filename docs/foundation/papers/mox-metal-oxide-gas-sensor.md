---
schema_version: '1.0'
id: mox-metal-oxide-gas-sensor
title: 金属氧化物半导体气体传感器选择性改进
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - electrochemical-gas-sensor-principle
  - gas-sensor-arrays
tags:
  - MOX
  - 气体传感器
  - 电子鼻
  - 温度调制
  - 交叉敏感
  - IAQ
  - 模式识别
---
# 金属氧化物半导体气体传感器选择性改进

在智能新风总挥发性有机物（TVOC）联动、厨房燃气/一氧化碳初筛报警、冷链生鲜腐败电子鼻及锂电池热失控早期电解液蒸汽预警中，金属氧化物半导体（Metal-Oxide-Semiconductor, MOX，以 $\text{SnO}_2$、$\text{WO}_3$、$\text{ZnO}$ 为主流）凭借全固态超长寿命（$>5\text{–}10$ 年，无液态电解质干涸问题，可对比 [电化学气体传感器三电极原理](electrochemical-gas-sensor-principle.md)）、十亿分之一（$\text{ppb}$）级超高灵敏度与 $1\text{–}3$ 美元的低廉 CMOS-MEMS 单价占据了最大出货份额。但 MOX 的阿喀琉斯之踵同样源自其物理本质：**它测量的不是特定分子的光谱指纹，而是加热表面化学吸附氧离子被还原或氧化引起的晶界肖特基势垒变化**——喷一下酒精免洗洗手液或洗个热水澡升高的水汽，在未经选择性解耦的单颗 MOX 眼里与致命的一氧化碳泄漏几乎一模一样。剖析晶界势垒幂律导电方程、水分子竞争解离湿度干扰，并通过 MEMS 微热板脉冲温度调制与多维阵列特征分类（参见 [气体传感器阵列与电子鼻](gas-sensor-arrays.md)）提取反应动力学指纹，是 MOX 走向定量可用的工程主线[1][2]。

---

## 1. 氧离子化学吸附、晶界势垒幂律方程与湿度交叉干扰手算

### 1.1 表面氧离子态的温度依赖与双肖特基晶界势垒

多孔纳米晶 n 型金属氧化物（如二氧化锡 $\text{SnO}_2$，靠氧空位施主提供导带自由电子）在室温下表面反应呈惰性，必须由微加热器升温至 $150^\circ\text{C}\text{–}450^\circ\text{C}$ 激活氧化学吸附。空气中的 $\text{O}_2$ 分子抽走晶粒表层导带电子，在晶粒外围形成厚为德拜长度 $L_D$（$\text{SnO}_2$ 中约 $3\text{–}10\,\text{nm}$）的**电子耗尽层**，并在相邻晶粒接触颈部建立高度为 $q V_s$ 的**双肖特基晶界势垒（Double-Schottky Grain-Boundary Barrier）**[1]：

```text
  工作温区与主导吸附氧物种:                   [多孔 SnO2 纳米晶粒接触界面与能带弯曲]
  · < 150°C      : O2(ads) + e⁻ -> O2⁻         [晶粒 1]  耗尽层 │◄─ 2·LD ─►│ 耗尽层  [晶粒 2]
  · 150°C–400°C  : O2⁻ + e⁻     -> 2 O⁻ (主力!)   导带 Ec ───────╲   ▲ qVs  ╱───────  (电子热发射翻越晶界势垒)
  · > 400°C      : O⁻ + e⁻      -> O²⁻                          ╲──┼──────╱
```

宏观敏感膜电阻 $R_s$ 由电子热电子发射跨越晶界势垒的概率主导，随势垒高度呈**指数放大**：

$$R_s = R_0 \exp\!\left(\frac{q V_s}{k_B T}\right)$$

当还原性气体（如 $\text{CO}$、$\text{H}_2$、乙醇 $\text{C}_2\text{H}_5\text{OH}$）扩散接触热表面时，与高活性 $\text{O}^-$ 发生表面催化氧化（例如 $\text{CO} + \text{O}^-_{\text{ads}} \to \text{CO}_2\uparrow + e^-$），将捕获的电子释放回导带，削薄耗尽层并压低 $q V_s$，令 n 型电阻 $R_s$ 急剧下降（反之，遇到二氧化氮 $\text{NO}_2$ 或臭氧 $\text{O}_3$ 等强氧化性气体则进一步夺取导带电子，令 n 型 $R_s$ 飙升；而以空穴为多数载流子的 p 型氧化物如 $\text{CuO}/\text{NiO}$ 极性恰好相反）[1]。

### 1.2 幂律响应方程（Power Law）与湿度及酒精交叉敏感不跳步手算

根据 Yamazoe-Shimanoe 表面电荷质量作用定律严格推导，在目标还原性气体浓度 $[C]$（单位：$\text{ppm}$）显著高于本底极限的实用区间内，n 型 MOX 稳态电阻遵循经典的**幂律关系（Clifford-Tuma / Yamazoe Power Law）**[2]：

$$R_s([C]) = R_{\text{air}} \left(1 + K_g [C]\right)^{-\beta} \approx A \cdot [C]^{-\beta} \qquad (K_g [C] \gg 1)$$

式中幂指数 $\beta$ 由主导氧离子电荷态与晶粒几何决定（在 $250^\circ\text{C}\text{–}380^\circ\text{C}$ 的 $\text{O}^-$ 主导区，理论与实测 $\beta \approx 0.45\text{–}0.65$）。注意幂律带来的两个硬件设计约束：
1. **双对数线性与高浓度灵敏度钝化**：两边取对数得 $\log_{10} R_s = \log_{10} A - \beta \log_{10}[C]$，微分斜率 $\lvert dR_s / d[C] \rvert \propto [C]^{-\beta-1}$——传感器在 $1\text{–}10\,\text{ppm}$ 低浓度段电阻跳变剧烈，到 $1000\,\text{ppm}$ 以上曲线趋平，且全量程电阻跨度高达 **$1\,\text{k}\Omega\text{ 至 }50\,\text{M}\Omega$**（普通固定分压电阻接 12-bit ADC 会在两端彻底丢失分辨率，微热板 ASIC 内部必须采用多档自动量程切换跨阻或对数放大器！）；
2. **水蒸气解离的同向电子注入（致命湿度交叉敏感）**：空气中的水分子（$\text{H}_2\text{O}$）在 $200^\circ\text{C}\text{–}400^\circ\text{C}$ 的 $\text{SnO}_2$ 表面发生解离化学吸附，消耗吸附氧 $\text{O}^-$ 生成表面羟基（$-\text{OH}$）并**同样向导带释放自由电子**：

    $$\text{H}_2\text{O}_{\text{gas}} + \text{O}^-_{\text{ads}} + 2\,\text{Sn}_{\text{lat}} \rightleftharpoons 2\,(\text{Sn}-\text{OH}) + e^-$$

**未做绝对湿度补偿引发的虚假超标报警手算算例**：
设一颗用于车库一氧化碳监测的 $\text{SnO}_2$ 传感器在干燥冬季标定室（$25^\circ\text{C}, 30\%\,\text{RH}$，折算**绝对湿度** $AH_0 = 6.91\,\text{g/m}^3$）标定得幂律参数：$A_0 = 200\,\text{k}\Omega\cdot\text{ppm}^{0.55}$，$\beta = 0.55$，即 $R_{s,\text{dry}}([\text{CO}]) = 200\,\text{k}\Omega \cdot [\text{CO}]^{-0.55}$，报警阈值设为 $35\,\text{ppm}$。
1. **干燥基准下的正常读数**：当现场真实背景浓度为安全的 $[\text{CO}]_{\text{true}} = 15.0\,\text{ppm}$ 时，干燥空气下传感器电阻为：

    $$R_s(15.0\,\text{ppm}, AH_0) = 200\,\text{k}\Omega \times (15.0)^{-0.55} = \frac{200\,\text{k}\Omega}{4.4349} = \mathbf{45.10\,\text{k}\Omega}$$

2. **夏季雷雨天高湿入侵后的电阻跌落**：车库环境变为 $30^\circ\text{C}, 80\%\,\text{RH}$（绝对湿度飙升 $3.52$ 倍至 $AH_1 = 24.3\,\text{g/m}^3$），实测水汽解离使该膜层电阻按湿度因子 $(AH_1 / AH_0)^{-\gamma_H}$（典型 $\gamma_H = 0.42$）同比例下降至原来的 $(3.517)^{-0.42} = 0.589$：

    $$R_s(15.0\,\text{ppm}, AH_1) = 45.10\,\text{k}\Omega \times 0.589 = \mathbf{26.56\,\text{k}\Omega}$$

3. **不带温湿度协测补偿时的荒谬反演浓度**：若固件直接套用出厂干标定曲线反解 $[\text{CO}]_{\text{est}} = (200 / R_s)^{1/0.55}$：

    $$[\text{CO}]_{\text{est}} = \left(\frac{200}{26.56}\right)^{1.8182} = (7.530)^{1.8182} = \mathbf{39.3\,\text{ppm}} \; (>35\,\text{ppm}\;\text{误拉响声光警报!})$$

    更严重的是，若有人在传感器旁使用含乙醇喷雾（$1$ 分子乙醇与 $6$ 个 $\text{O}^-$ 反应释放 $6\,e^-$），仅 $5\,\text{ppm}$ 无害酒精蒸汽就能把 $R_s$ 砸穿至 $10\,\text{k}\Omega$ 以下，伪造出 $>230\,\text{ppm}$ 的恶性误报！**结论：任何脱离原位温湿度传感器做绝对湿度归一化补偿的单点恒温 MOX 读数，绝不可用于安全阈值闭环控制**。

---

## 2. 突破交叉敏感的四大技术路径与 MEMS 微热板器件对比

### 2.1 四层选择性增强手段

| 改进维度 | 物理/化学作用机制 | 代表工程实现 | 收益与工程代价 |
|----------|-------------------|--------------|----------------|
| **微热板动态温度调制** | 不同气体分子的表面氧化活化能 $E_a$ 与脱附温度截然不同（如 $\text{CO}$ 在 $150\text{–}220^\circ\text{C}$ 达响应峰，而甲烷 $\text{CH}_4$ 需 $>380^\circ\text{C}$ 才断键反应） | **Bosch BME688** $10$ 步自定义毫秒级加热曲线（$150^\circ\text{C}\to 400^\circ\text{C}$ 阶梯采样瞬态弛豫电阻轨线） | 单颗裸片虚拟化出 $8\text{–}10$ 维正交动力学特征，大幅压制酒精/一氧化碳混淆；需等待数百毫秒热循环周期[3] |
| **贵金属催化溢流掺杂** | $\text{Pd}/\text{Pt}$ 纳米团簇解离 $\text{H}_2/\text{CO}$ 溢流至氧化物降低工作温度；$\text{WO}_3$ 酸碱位点专一增强 $\text{NO}_2/\text{H}_2\text{S}$ 吸附 | **Sensirion SGP41 / ScioSense ENS160** 同片集成 $2\text{–}4$ 个不同掺杂配方微热板像素 | 从硬件源头将还原性 VOC 与氧化性 $\text{NO}_x$ 正交拆离[4] |
| **晶粒尺寸与微孔分子筛** | 控制纳米晶粒直径 $D \le 2 L_D$（全晶粒耗尽放大增益）；敏感层顶面覆盖沸石（Zeolite）或活性炭过滤帽 | 工业甲烷/CO 探头顶盖活性炭滤芯物理拦截大分子乙醇与硅氧烷 | 物理阻断乙醇误报最彻底，但高浓度有机溶剂长期暴露存在滤芯穿透寿命 |
| **阵列动力学特征 + TinyML** | 提取升温跃迁斜率 $\frac{d\ln R}{dt}$、高低温对数电阻比（消去浓度绝对幅值因子！）输入 LDA / 决策树 | BME688 BSEC AI Studio 端侧气体分类模型 ($<15\,\text{KB}$ Flash) | 可区分咖啡、腐肉（三甲胺）、锂电电解液（DMC/EMC）气味指纹；依赖目标场景真气标定集 |

### 2.2 传统陶瓷管与现代 CMOS-MEMS 微热板芯片参数对照

传统烧结陶瓷管传感器（如 MQ-2 / MQ-7）靠镍铬电阻丝加热毫米级氧化铝瓷管，热容极大，连续耗电高达 $350\text{–}850\,\text{mW}$，完全无法装进电池供电节点；现代 **MEMS 微热板（Micro-Hotplate）**在硅片上掏空悬吊起厚度仅 $1\,\mu\text{m}$、直径 $100\text{–}300\,\mu\text{m}$ 的氮化硅隔热薄膜，热时间常数缩短至 **$5\text{–}15\,\text{ms}$**，允许以毫秒脉冲占空比加热将平均功耗砍低两个数量级[3][4]：

| 器件型号 | 结构与微热板通道数 | 加热温控能力 | 连续与间歇占空比平均功耗 | 输出接口与内置补偿 | 批量参考单价 |
|----------|--------------------|--------------|--------------------------|--------------------|--------------|
| Winsen MQ-7 | 陶瓷管单通道模拟电阻 | 需外部电路手搭 $1.4\,\text{V}(90\,\text{s}) / 5\,\text{V}(60\,\text{s})$ 高低温交替 | $\sim 350\,\text{mW}$ (不可用纽扣/锂电直驱) | 裸模拟电阻，无温湿补偿，批次离散极大 | $0.6\text{–}1.2$ 美元 |
| Sensirion SGP41 | CMOSens 双异质微热板像素 | 片内闭环恒温控制 + 防硅氧烷老化设计 | 连续 $11\,\text{mW}$；低占空比模式 $<0.3\,\text{mW}$ | I²C 输出原始对数刻度 + `VOC Index` & `NOx Index` | $2.5\text{–}4.0$ 美元 |
| ScioSense ENS160 | 4 独立微热板 MOX 阵列 | 片上多温区并行工作 | 连续 $24\,\text{mW}$；低功模式 $\sim 1.2\,\text{mW}$ | I²C/SPI，内置湿度补偿接口与四通道原始阻值输出 | $2.2\text{–}3.5$ 美元 |
| Bosch BME688 | 单热板 $10$ 步可编程热调制 + 温湿压四合一 | $100^\circ\text{C}\text{–}400^\circ\text{C}$ 任意毫秒温度扫描序列 | 超低功 IAQ ($300\,\text{s}$ 周期) **$<0.3\,\text{mW}$**；全热扫约 $12\,\text{mW}$ | I²C/SPI，**自带高精度温湿度/气压传感器实现原位湿度解耦** | $3.5\text{–}5.5$ 美元 |

---

## 3. 绝对湿度归一化与多温阶无量纲动力学指纹提取代码

在基于多温度阶梯微热板（如 BME688 配置 $T_0=200^\circ\text{C}, T_1=280^\circ\text{C}, T_2=360^\circ\text{C}, T_3=400^\circ\text{C}$ 四个台阶）做端侧气体种类判别时，核心特征工程技巧是：**用同一循环内不同温度点的对数电阻差 $\ln(R(T_i)/R(T_3))$ 构造无量纲特征向量**——因为在幂律模型 $R(T_i) \approx A_i [C]^{-\beta_i}$ 下，比值消除了传感器长年基线老化乘数，凸显只与气体化学键活化能相关的相对斜率指纹；同时必须先利用片上 $(T_{\text{amb}}, \text{RH})$ 算出绝对湿度 $AH$（$\text{g/m}^3$）修正水汽电子注入偏移：

```c
/**
 * MEMS MOX 4 阶脉冲温度调制特征提取与绝对湿度基线补偿 (适配 Bosch BME688 + Cortex-M4 TinyML/LDA 推理)
 * 输入: 4 个加热温度台阶 [200°C, 280°C, 360°C, 400°C] 采集的敏感层电阻 r_step_ohm[4] 及环境温湿度
 */
#include <math.h>
#include <stdint.h>

#define NUM_TEMP_STEPS  4U
#define NUM_CLASSES     3U   /* 示例 3 分类: 0=洁净背景空气, 1=CO/H2还原泄漏, 2=乙醇/清洁剂VOC干扰 */
#define FEAT_DIM        5U

/* 由环境温度 (°C) 与相对湿度 (%RH) 计算水蒸气绝对质量浓度 AH (单位: g/m^3) */
float mox_calc_absolute_humidity_gm3(float temp_c, float rh_pct) {
    /* Magnus 饱和水汽压 (hPa) * 100 -> Pa, 乘以水摩尔质量 18.015 g/mol / (R * T_K) */
    float p_sat_hpa = 6.112f * expf((17.67f * temp_c) / (temp_c + 243.5f));
    float p_vap_pa  = (rh_pct / 100.0f) * p_sat_hpa * 100.0f;
    return (p_vap_pa * 18.01528f) / (8.31446f * (temp_c + 273.15f));
}

typedef struct {
    float ah_ref_gm3;                   /* 标定基准绝对湿度 (例如 25°C, 40%RH 对应 9.22 g/m^3) */
    float hum_gamma[NUM_TEMP_STEPS];    /* 各温度台阶实测的湿度幂指数 γ_H (典型 0.25 ~ 0.45) */
    float feat_mean[FEAT_DIM];          /* 离线训练集 StandardScaler 均值 */
    float feat_inv_std[FEAT_DIM];       /* 离线训练集 1 / 标准差 */
    float lda_w[NUM_CLASSES][FEAT_DIM]; /* 线性判别分析 LDA 投影权重矩阵 */
    float lda_b[NUM_CLASSES];           /* LDA 各类截距偏置 */
} mox_classifier_model_t;

/**
 * 执行湿度去耦合 + 提取 5 维热调制动力学特征 + 端侧定点/浮点 LDA 气体分类
 * 返回最高后验得分的气体类别索引 [0 .. NUM_CLASSES-1]
 */
uint8_t mox_classify_thermal_profile(const float r_step_ohm[NUM_TEMP_STEPS],
                                     float amb_temp_c,
                                     float amb_rh_pct,
                                     const mox_classifier_model_t *mdl,
                                     float out_features[FEAT_DIM]) {
    float ah = mox_calc_absolute_humidity_gm3(amb_temp_c, amb_rh_pct);
    if (ah < 0.5f) ah = 0.5f;

    /* 1. 将各加热温度台阶的实测电阻归一化回基准绝对湿度 ah_ref: R_norm = R_raw * (AH / AH_ref)^(+γ_H) */
    float ln_r[NUM_TEMP_STEPS];
    for (uint32_t i = 0; i < NUM_TEMP_STEPS; i++) {
        float r_safe = (r_step_ohm[i] > 10.0f) ? r_step_ohm[i] : 10.0f;
        float r_hum_corr = r_safe * powf(ah / mdl->ah_ref_gm3, mdl->hum_gamma[i]);
        ln_r[i] = logf(r_hum_corr);
    }

    /* 2. 构造消除老化乘数的无量纲跨温区对数比值特征 + 高温总响应度 */
    out_features[0] = ln_r[0] - ln_r[3];  /* ln(R_200C / R_400C): 区分低温活化的 CO 与高温断键的烷烃 */
    out_features[1] = ln_r[1] - ln_r[3];  /* ln(R_280C / R_400C): 中温催化氧化拐点斜率 */
    out_features[2] = ln_r[2] - ln_r[3];  /* ln(R_360C / R_400C): 高温脱附区曲率 */
    out_features[3] = (ln_r[0] - 2.0f * ln_r[1] + ln_r[2]); /* 温度响应二阶差分曲率指纹 */
    out_features[4] = ln_r[3];            /* 400°C 绝对对数电导强度锚点 */

    /* 3. 特征标准化与 LDA 线性分类打分 */
    float z[FEAT_DIM];
    for (uint32_t j = 0; j < FEAT_DIM; j++) {
        z[j] = (out_features[j] - mdl->feat_mean[j]) * mdl->feat_inv_std[j];
    }

    uint8_t best_cls = 0U;
    float best_score = -1.0e30f;
    for (uint8_t c = 0U; c < NUM_CLASSES; c++) {
        float score = mdl->lda_b[c];
        for (uint32_t j = 0; j < FEAT_DIM; j++) {
            score += mdl->lda_w[c][j] * z[j];
        }
        if (score > best_score) {
            best_score = score;
            best_cls = c;
        }
    }
    return best_cls;
}
```

---

## 4. 真实失效边界与工程避坑

1. **挥发性硅氧烷（Siloxanes，$\text{D}_4/\text{D}_5$）永久玻璃化致盲中毒**：这是智能家居与可穿戴 MOX 传感器返修率第一的致命毒药！日常洗发水、护手霜、除臭喷雾以及**电子厂组装机壳常用的普通单组分室温硫化硅橡胶（RTV Silicone）与导热硅脂垫**会持续挥发环状甲基硅氧烷蒸汽。硅氧烷分子一旦扩散接触 $300^\circ\text{C}\text{–}400^\circ\text{C}$ 的 MOX 微热板，会瞬间在氧化物催化表面热裂解并不可逆沉积出一层致密的**非晶二氧化硅（$\text{SiO}_2$）石英玻璃硬壳**，彻底堵死氧气与目标气体的催化位点，使传感器响应斜率永久归零且**任何高温烘烤都无法再生恢复**[5]！硬件制造铁律：含 MOX 传感器的整机BOM严禁使用非低挥发有机硅结构胶/导热硅胶垫，产线车间严禁硅油脱模剂污染，高化妆品暴露场景须选购耐硅氧烷强化表面工艺芯片（如 Sensirion SGP4x）或加装微孔活性炭/沸石硅氧烷捕集垫[4][5]。
2. **把 MOX 输出的“等效二氧化碳（$\text{eCO}_2$）”拿去控制通风或温室**：许多低价空气盒子用一颗 MOX 传感器输出所谓的 $\text{eCO}_2$（$400\text{–}5000\,\text{ppm}$），让不明真相的开发者误以为省掉了 NDIR 红外传感器成本。**物理事实是：$\text{CO}_2$ 中的碳已处于最高 $+4$ 氧化态，在 $200^\circ\text{C}\text{–}450^\circ\text{C}$ 的金属氧化物表面根本不发生任何氧化还原电子转移——MOX 对纯二氧化碳钢瓶气体是 100% 彻底失明的！** 芯片固件里的 $\text{eCO}_2$ 只是把检测到的人体呼气伴生氢气（$\text{H}_2$）和体表 VOC 强行乘以经验比例系数“猜”出来的；只要房间里有人擦了酒精、剥了个橘子或放了一盆绿植，MOX $\text{eCO}_2$ 瞬间飙到 $3000\,\text{ppm}$ 令新风机狂转，而温室里烧完液化气注入纯 $\text{CO}_2$ 时它却毫无反应！凡需真实 $\text{CO}_2$ 物理浓度的场景，必须改用光学非色散红外或光声传感器（详见 [NDIR 红外 CO2 传感器光路设计与标定](ndir-co2-sensor-design.md)）。
3. **长期断电仓储后的表面羟基化与“上电预热老化（Burn-in）”窗口**：MOX 芯片在仓库不通电存放数月后，纳米多孔表面吸满了深层化学键合水与环境碳氢分子。首次通电加热的前 $30\,\text{min}\text{–}24\,\text{h}$ 内，基线电阻 $R_{\text{air}}$ 会发生数倍的单向剧烈漂移（称为 Initial Stabilization / Run-in）。固件设计绝不能在刚通电第 $10$ 秒就锁死清洁空气基准 $R_0$，而必须运行24小时滑动分位数动态基线追踪（如 Sensirion Gas Index 算法或 BSEC 状态持久化，每次休眠前将收敛的基线参数存入 MCU NVS Flash）[3][4]。

---

## 参考文献

[1] N. Barsan and U. Weimar, "Understanding the Fundamental Principles of Metal Oxide Based Gas Sensors; the Example of CO Sensing with $\text{SnO}_2$ Sensors in the Presence of Humidity," *Journal of Physics: Condensed Matter*, vol. 15, no. 20, pp. R813–R839, May 2003.
[2] N. Yamazoe and K. Shimanoe, "Theory of Power Laws for Semiconductor Gas Sensors," *Sensors and Actuators B: Chemical*, vol. 128, no. 2, pp. 566–573, Jan. 2008.
[3] Bosch Sensortec, "BME688: Digital Low Power Gas, Pressure, Temperature & Humidity Sensor with AI," Datasheet BST-BME688-DS000-08, 2022.
[4] Sensirion AG, "SGP41: CMOSens Smart Gas Sensor for Indoor Air Quality (VOC and NOx)," Datasheet, Version 1.1, 2022.
[5] C. Schüler, T. Sauerwald, and A. Schütze, "Siloxane Poisoning of Metal Oxide Gas Sensors: Mechanisms and Mitigation by Temperature Cycled Operation," *Sensors and Actuators B: Chemical*, vol. 330, p. 129315, 2021.
[6] G. Korotcenkov, "Metal Oxides for Solid-State Gas Sensors: What Determines Our Choice?" *Materials Science and Engineering: B*, vol. 139, no. 1, pp. 1–23, Apr. 2007.
