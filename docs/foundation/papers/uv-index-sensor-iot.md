---
schema_version: '1.0'
id: uv-index-sensor-iot
title: 紫外线指数传感器原理与户外IoT应用
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 14
prerequisites:
  - ambient-light-sensor-als
  - optical-sensors-iot
tags:
  - 紫外线
  - UV指数
  - 光电传感
  - 可穿戴
  - 户外IoT
  - 光学滤波
  - 健康监测
---
# 紫外线指数传感器原理与户外IoT应用

在户外穿戴手环防晒提醒、城市自动气象微站、温室大棚农膜抗紫外老化监测以及工业 UV-LED 固化炉光强闭环中，工程上常出现一个致命设计错误：用一颗普通硅光电二极管配廉价透明玻璃外壳去测“紫外线强弱”，结果大晴天在室内隔着窗玻璃都能读出很高的数值，拿到户外正午却偏差 $40\%$ 以上。

根本原因在于两点物理事实：① 地表太阳光中可见光与近红外的总辐照能量是紫外波段的数十倍，而普通硅（Si，禁带宽度 $1.12\text{ eV}$）对可见光极其敏感，微弱的带外漏光就会彻底淹没微弱的紫外信号；② 国际气象与医疗通用的**紫外线指数（UV Index, UVI）**并不是紫外总辐射能量，而是按人体皮肤红斑损伤敏感度强烈偏重短波 **UVB（$280\sim 315\text{ nm}$）** 的光谱加权积分。造出一台读数靠谱的 IoT 紫外监测节点，必须在宽禁带/双通道光学探测、余弦漫射采光、防紫外吸收石英视窗以及可见光串扰矩阵扣除上全部过关。

---

## 1. 太阳紫外波段与 WHO/CIE 红斑加权紫外线指数（UVI）

到达地球表面的太阳紫外辐射（$280\sim 400\text{ nm}$，低于 $280\text{ nm}$ 的 UVC 几乎被平流层臭氧完全吸收）分为两个生物效应天差地别的波段：
- **UVA（$315\sim 400\text{ nm}$）**：占地表太阳紫外总辐照能量的约 **$95\%$**，穿透力强（可穿透普通窗玻璃与真皮层），主要导致皮肤光老化；
- **UVB（$280\sim 315\text{ nm}$）**：仅占地表紫外能量的约 **$5\%$**，但单光子能量极高，直接引发 DNA 嘧啶二聚体光损伤与晒伤红斑。

世界卫生组织（WHO）、世界气象组织（WMO）与国际照明委员会（CIE S 007/E-1998，源自 McKinlay-Diffey 模型）严格定义**无量纲紫外线指数 $\text{UVI}$** 为太阳光谱辐照度 $E(\lambda)$（单位：$\text{W}/(\text{m}^2\cdot\text{nm})$）与归一化**红斑作用光谱 $s_{\text{er}}(\lambda)$** 的加权积分再除以标准步长 $25\text{ mW/m}^2$（即乘以常数 $40\text{ m}^2/\text{W}$）：

$$
\text{UVI} = 40 \int_{250\text{ nm}}^{400\text{ nm}} E(\lambda) \, s_{\text{er}}(\lambda) \, d\lambda
$$

CIE 分段解析权重函数 $s_{\text{er}}(\lambda)$ 揭示了 UVI 的极端短波敏感性：

$$
s_{\text{er}}(\lambda) = \begin{cases}
1.0, & 250\text{ nm} \le \lambda \le 298\text{ nm} \\
10^{\,0.094 (298 - \lambda)}, & 298\text{ nm} < \lambda \le 328\text{ nm} \\
10^{\,0.015 (139 - \lambda)}, & 328\text{ nm} < \lambda \le 400\text{ nm}
\end{cases}
$$

将典型波长代入可见：$\lambda = 298\text{ nm}$（UVB）的权重为 **$1.000$**，$\lambda = 310\text{ nm}$ 跌至 **$0.0745$**，而进入 UVA 主峰 $\lambda = 360\text{ nm}$ 时权重已骤降至 **$0.000484$**——**同能量下 $298\text{ nm}$ UVB 对 UVI 的贡献是 $360\text{ nm}$ UVA 的 $2066$ 倍**！因此地表太阳光中仅占 $5\%$ 能量的 UVB 实际上主导了总 UVI 数值的 **$80\%\sim 85\%$**。如果传感器响应曲线与 $s_{\text{er}}(\lambda)$ 严重失配（如只对 UVA 敏感），清晨、正午或高海拔臭氧变化时测出的 UVI 就会全线失真。

---

## 2. 三类半导体紫外探测机理与主流 IoT 芯片对比

```text
【宽禁带本征日盲探测器 (SiC / AlGaN)】          【滤波双通道硅探测器 (如 Vishay VEML6075)】
   太阳光 (UV + 强可见光 + 红外)                      太阳光 (UV + 强可见光 + 红外)
        │                                             ┌──────┬──────┬──────────┬──────────┐
        ▼                                             ▼      ▼      ▼          ▼          ▼
  禁带 Eg = 3.26 eV (SiC) ──► 可见光光子能量     [UVA滤光] [UVB滤光] [可见光补偿] [红外补偿]
  hν < 3.26 eV 直接穿透不激发电子!                 通道      通道     UVcomp1    UVcomp2
  天然可见光抑制比 > 10^4 (无需复杂镀膜)              └──────┴──────┴──────────┴──────────┘
        │                                                       │
        ▼                                            16-bit ADC + 矩阵消去带外可见/红外漏光
  微弱皮安/纳安光电流 -> 跨阻运放 (TIA) 放大                     ▼
                                                          I2C 输出补偿后 UVI
```

1. **碳化硅（4H-SiC）与氮化铝镓（AlGaN）宽禁带光电二极管**：
    根据光电效应截止波长公式 $\lambda_c = \frac{h c}{E_g} \approx \frac{1240\text{ nm}\cdot\text{eV}}{E_g(\text{eV})}$：
    - **4H-SiC**（$E_g = 3.26\text{ eV}$）物理截止波长约 **$380\text{ nm}$**，对 $400\sim 1100\text{ nm}$ 强可见光与红外线天然不响应（日盲抑制比 $> 10^4$），暗电流低至飞安（fA）级，长期暴晒无滤光膜老化漂移，是工业 UV 固化监测与高可靠气象站的首选（代表器件：GenUV `GUVA-S12SD` 肖特基 InGaN/GaN 管、sglux / Infineon SiC 管）。
    - **$\text{Al}_x\text{Ga}_{1-x}\text{N}$** 可通过调节铝组分 $x$ 精确裁剪截止波长（$365\text{ nm}$ 至 $200\text{ nm}$），直接实现只看 UVB/UVC 的物理带通。
2. **硅光电二极管 + 片上光学干涉滤光片 + 补偿通道（消费级数字芯片）**：
    代表芯片如 Vishay **VEML6075**（UVA $365\text{ nm}$ + UVB $330\text{ nm}$ + `UVcomp1` 可见光 + `UVcomp2` 红外四通道 16-bit I2C）与 Lite-On **LTR-390UV**（I2C 20-bit UVS + ALS）。由于硅片上集成的低成本介电滤光片总存在 $10^{-3}$ 量级的可见光与近红外带外泄露，因此**绝不能直接拿裸 UVA/UVB 寄存器乘系数算 UVI**，必须同步读取可见光与红外辅助补偿通道，在数字域按厂商标定的线性消光矩阵扣除带外串扰！

| 器件型号 | 探测器材质与机制 | 光谱响应主峰 | 输出接口与分辨率 | 休眠/工作电流 | 选型与失效注意 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Vishay VEML6075** | 硅光电二极管 + 4 通道片上滤光 | UVA $365\text{ nm}$、UVB $330\text{ nm}$ + 双补偿 | I2C（地址 `0x10`），16-bit | $0.8\,\mu\text{A}$ / $480\,\mu\text{A}$ | 必须代入 `UVcomp1`/`UVcomp2` 四系数消光公式；原厂已进入停产周期，新设计注意替代 |
| **Lite-On LTR-390UV** | 硅光电二极管 + UV/ALS 双通道 | UV $300\sim 350\text{ nm}$（峰 $330\text{ nm}$） | I2C（地址 `0x53`），13–20 bit | $1.0\,\mu\text{A}$ / $110\,\mu\text{A}$ | 体积超小（$2\times 2\text{ mm}$），但缺独立可见光补偿通道，需避免纯白炽灯/强红外误触发 |
| **GenUV GUVA-S12SD** | 肖特基氮化镓（GaN）宽禁带 | $240\sim 370\text{ nm}$（峰 $350\text{ nm}$） | 模拟光电流（约 $100\sim 130\text{ nA/mW/cm}^2$） | 无源（配微功耗跨阻运放约 $20\,\mu\text{A}$） | 天然抑制可见光，耐高温暴晒，需外接高精度高阻反馈 TIA（如 $1\sim 10\text{ M}\Omega$） |
| **Silicon Labs SI1145** | 可见光 + 红外硅光敏（**无真实 UV 探测器!**） | 仅靠可见/红外比值查表估算 | I2C（地址 `0x60`） | $0.5\,\mu\text{A}$ / $500\,\mu\text{A}$ | **避坑警示**：SI1145 内部并非真实紫外探测器，室内强日光灯或阴天云层下估算误差极大，严禁用于真实 UV 计量！ |

---

## 3. 最小手算算例：红斑积分权重对比与 VEML6075 可见光/红外串扰扣除

### 3.1 算例一：为何隔着普通玻璃测不出 UVI（UVB 与 UVA 贡献核算）

设晴朗夏至正午室外地表测得两个窄带简化平均辐照度：
- UVB 波段（$295\sim 315\text{ nm}$，带宽 $20\text{ nm}$）：等效均值 $E_{\text{UVB}} = 0.090\text{ W/(m}^2\cdot\text{nm)}$，该段红斑平均权重 $\bar{s}_{\text{UVB}} = 0.115$；
- UVA 波段（$315\sim 400\text{ nm}$，带宽 $85\text{ nm}$）：等效均值 $E_{\text{UVA}} = 0.620\text{ W/(m}^2\cdot\text{nm)}$，该段红斑平均权重 $\bar{s}_{\text{UVA}} = 0.00075$。

1. **室外空旷环境真实 UVI**：
    - UVB 贡献的红斑加权辐照度：$E_{\text{er,UVB}} = 0.090 \times 20 \times 0.115 = 0.2070\text{ W/m}^2$；
    - UVA 贡献的红斑加权辐照度：$E_{\text{er,UVA}} = 0.620 \times 85 \times 0.00075 = 0.0395\text{ W/m}^2$；
    - 总紫外线指数：

        $$\text{UVI}_{\text{out}} = 40 \times (0.2070 + 0.0395) = 40 \times 0.2465 = \mathbf{9.86} \quad (\text{高危 10 级，UVB 占比 } 84.0\%)$$

2. **装入 $3\text{ mm}$ 普通钠钙窗玻璃外壳后**：
    普通钠钙玻璃含氧化铁杂质，对 $300\text{ nm}$ 以下 UVB 透过率 **$< 1\%$**（平均 UVB 透过率 $\approx 4\%$），而对 $360\text{ nm}$ UVA 透过率仍有约 $75\%$：
    - 穿透玻璃后的真实有效 UVI 暴跌至 $40 \times (0.2070\times 0.04 + 0.0395\times 0.75) = \mathbf{1.52}$！
    - **硬件外壳铁律**：户外 UV 监测站顶部保护视窗**严禁使用普通光学玻璃、亚克力（PMMA）或聚碳酸酯（PC）**（PC 为了防自身黄化专门添加了强紫外吸收剂，连 UVA 都会全吞掉！），**必须使用熔融石英玻璃（Fused Silica / JGS1）、蓝宝石或微薄紫外级 PTFE 漫射片**。

### 3.2 算例二：Vishay VEML6075 四通道真实可见光/红外消光扣除手算

依据 Vishay 官方应用笔记 *Designing the VEML6075 into an Application*（Rev. 1.2，无保护盖板空气标定系数：$a = 2.22, b = 1.33, c = 2.95, d = 1.74$；响应度因子 $\text{UVA}_{\text{resp}} = 0.001461$，$\text{UVB}_{\text{resp}} = 0.002591$），在 $100\text{ ms}$ 积分时间下读回四通道原始计数：
- $\text{UVA}_{\text{raw}} = 4120$，$\text{UVB}_{\text{raw}} = 3890$，$\text{UV}_{\text{comp1}}（\text{可见光}） = 1050$，$\text{UV}_{\text{comp2}}（\text{近红外}） = 620$。

1. **扣除可见光与红外带外泄露**：

    $$\text{UVA}_{\text{comp}} = \text{UVA}_{\text{raw}} - a \cdot \text{UV}_{\text{comp1}} - b \cdot \text{UV}_{\text{comp2}} = 4120 - 2.22(1050) - 1.33(620) = 4120 - 2331.0 - 824.6 = \mathbf{964.4}$$

    $$\text{UVB}_{\text{comp}} = \text{UVB}_{\text{raw}} - c \cdot \text{UV}_{\text{comp1}} - d \cdot \text{UV}_{\text{comp2}} = 3890 - 2.95(1050) - 1.74(620) = 3890 - 3097.5 - 1078.8 = \mathbf{-286.3 \to 0.0}$$

    （若在室内强卤素灯照射下，原始读数高达 $4000$，但经 `UVcomp1`/`UVcomp2` 矩阵扣除后净紫外归零，成功避免了把室内强可见光/红外误报成“烈日晒伤 8 级”！）
2. **若在户外晴天读回 $\text{UVA}_{\text{raw}} = 6850, \text{UVB}_{\text{raw}} = 6120, \text{UV}_{\text{comp1}} = 1200, \text{UV}_{\text{comp2}} = 750$**：

    $$\text{UVA}_{\text{comp}} = 6850 - 2.22(1200) - 1.33(750) = 3188.5, \qquad \text{UVB}_{\text{comp}} = 6120 - 2.95(1200) - 1.74(750) = 1275.0$$

    $$\text{UVI} = \frac{\text{UVA}_{\text{comp}} \cdot 0.001461 + \text{UVB}_{\text{comp}} \cdot 0.002591}{2} = \frac{4.658 + 3.304}{2} = \mathbf{3.98} \quad (\text{中等 4 级})$$

---

## 4. 参考固件实现：VEML6075 精确四通道补偿与防饱和动态积分控制

以下 C 代码实现符合 Vishay 官方应用笔记的 VEML6075 驱动，包含 `0x0C` 芯片 ID 校验（`0x0026`）、四通道真实矩阵消光以及强光防 16-bit 溢出保护：

```c
#include <stdint.h>
#include <stdbool.h>

#define VEML6075_I2C_ADDR    0x10
#define VEML6075_REG_CONF    0x00
#define VEML6075_REG_UVA     0x07
#define VEML6075_REG_UVB     0x09
#define VEML6075_REG_COMP1   0x0A
#define VEML6075_REG_COMP2   0x0B
#define VEML6075_REG_ID      0x0C  /* 固定返回 0x0026 */

/* Vishay 官方开放空气标定消光矩阵与响应度系数 (100ms 积分时间, HD=0) */
#define VEML_COEFF_A         2.22f
#define VEML_COEFF_B         1.33f
#define VEML_COEFF_C         2.95f
#define VEML_COEFF_D         1.74f
#define VEML_UVA_RESP        0.001461f
#define VEML_UVB_RESP        0.002591f

extern bool i2c_read_u16_le(uint8_t addr7, uint8_t reg, uint16_t *out_val);
extern bool i2c_write_u16_le(uint8_t addr7, uint8_t reg, uint16_t val);

bool veml6075_init_100ms(void) {
    uint16_t dev_id = 0;
    if (!i2c_read_u16_le(VEML6075_I2C_ADDR, VEML6075_REG_ID, &dev_id)) return false;
    if ((dev_id & 0x00FFU) != 0x26U) return false;

    /* UV_IT = 001b (100 ms), HD = 0 (正常动态), UV_TRIG = 0, UV_AF = 0 (连续), SD = 0 (上电) */
    uint16_t conf = (1U << 4);
    return i2c_write_u16_le(VEML6075_I2C_ADDR, VEML6075_REG_CONF, conf);
}

bool veml6075_read_uvi(float *out_uvi) {
    uint16_t uva_raw = 0, uvb_raw = 0, comp1 = 0, comp2 = 0;
    if (!i2c_read_u16_le(VEML6075_I2C_ADDR, VEML6075_REG_UVA,   &uva_raw)) return false;
    if (!i2c_read_u16_le(VEML6075_I2C_ADDR, VEML6075_REG_UVB,   &uvb_raw)) return false;
    if (!i2c_read_u16_le(VEML6075_I2C_ADDR, VEML6075_REG_COMP1, &comp1))   return false;
    if (!i2c_read_u16_le(VEML6075_I2C_ADDR, VEML6075_REG_COMP2, &comp2))   return false;

    /* 若任一通道触及 16-bit 饱和上限 (65535), 说明强光过曝, 应切换至 50ms 积分时间 */
    if (uva_raw == 0xFFFFU || uvb_raw == 0xFFFFU || comp1 == 0xFFFFU) {
        return false;
    }

    float uva_comp = (float)uva_raw - VEML_COEFF_A * (float)comp1 - VEML_COEFF_B * (float)comp2;
    float uvb_comp = (float)uvb_raw - VEML_COEFF_C * (float)comp1 - VEML_COEFF_D * (float)comp2;

    if (uva_comp < 0.0f) uva_comp = 0.0f;
    if (uvb_comp < 0.0f) uvb_comp = 0.0f;

    *out_uvi = 0.5f * (uva_comp * VEML_UVA_RESP + uvb_comp * VEML_UVB_RESP);
    return true;
}
```

---

## 5. 户外光学封装与真实失效边界

1. **余弦角度响应（Cosine Response）偏离与 PTFE 漫射器**：气象标准要求水平放置的紫外传感器对天顶角 $\theta$ 入射阳光的响应严格遵循朗伯余弦律 $R(\theta) = R(0)\cos\theta$。然而带介电干涉滤光片的贴片硅传感器，当斜射角 $\theta > 35^\circ$ 时滤光片中心波长发生蓝移且封装边缘遮挡采光，早晚低太阳高度角下实测偏差高达 $25\%\sim 40\%$。气象站级节点必须在石英视窗下方加装一块厚度约 $0.5\sim 1.0\text{ mm}$ 的**聚四氟乙烯（PTFE / Teflon）乳白漫射片**，把斜射太阳光均匀散射后再送入探测器（代价是透光衰减 $60\%\sim 80\%$，需要用标准紫外辐射计重新标定整机比例因子）。
2. **手腕穿戴姿态随机误差**：智能手表上的 UV 传感器在步行摆臂或插兜时法线方向剧烈偏离天顶，单点瞬时读数毫无气象意义。穿戴产品必须联动三轴加速度计，仅在检测到手腕水平朝上且处于户外光照强度阈值以上时采样，或按连续多分钟上包络统计估算累积日晒剂量（Standard Erythema Dose, $1\text{ SED} = 100\text{ J/m}^2$）。
3. **沙尘鸟粪遮蔽与滤光膜光老化**：户外光伏电站与气象站光学窗口每积累一层薄灰尘就会使 UVB 透过率骤降 $20\%\sim 50\%$；且长期高剂量紫外照射会引起廉价有机树脂封装胶黄变。工业部署须采用防积尘微凸弧形石英罩、无黄变金属陶瓷气密封装（TO-46/SMD 金属壳），并每年在晴空正午与二级标准紫外辐射表比对重校。

---

## 参考文献

1. World Health Organization (WHO), World Meteorological Organization (WMO), UNEP, & ICNIRP, *Global Solar UV Index: A Practical Guide*, WHO, 2002.
2. CIE S 007/E-1998 (ISO 17166:1999), *Erythema Reference Action Spectrum and Standard Erythema Dose*, Commission Internationale de l'Éclairage, 1998.
3. Vishay Semiconductors, *VEML6075: UVA and UVB Light Sensor with I2C Interface Datasheet* (Rev. 1.2) & *Designing the VEML6075 into an Application* (Document 84339, Rev. 1.2), 2016.
4. Lite-On Technology, *LTR-390UV-01: Digital UV and Ambient Light Sensor Datasheet*, Rev. 1.0, 2019.
5. Seckmeyer, G., Bais, A., Bernhard, G., et al., *Instruments to Measure Solar Ultraviolet Radiation — Part 1: Spectral Instruments*, WMO Global Atmosphere Watch (GAW) Report No. 125, 2001.
