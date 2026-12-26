---
schema_version: '1.0'
id: humidity-sensor-capacitive-resistive
title: 电容式与电阻式湿度传感器对比
layer: 1
content_type: comparison
difficulty: beginner
reading_time: 15
prerequisites:
  - mems-sensors-survey
  - adc-sar-vs-sigma-delta
tags:
  - 湿度传感器
  - 电容式
  - 电阻式
  - RH
  - SHT
  - 冷凝
  - 温湿度
---
# 电容式与电阻式湿度传感器对比

在冷链物流追踪、温室大棚环控、智能楼宇新风以及锂电池储能柜防凝露节点中，湿度测量最常出现的工程事故并非芯片本身的 ADC 位数不够（参见 [SAR 与 Sigma-Delta ADC 架构对比](adc-sar-vs-sigma-delta.md)），而是两类物理失控：一是主控 MCU 或 LDO 稳压器向 PCB 传导微弱热量，使湿敏芯片局部温度仅比周围空气高出 $2^\circ\text{C}$，就造成相对湿度读数凭空偏低 $6\%\text{–}7\%\,\text{RH}$；二是高湿结露后电阻式感湿盐膜发生离子溶脱或电容式高分子膜出现吸湿蠕变，导致读数卡死在 $100\%\,\text{RH}$ 或基准永久正漂。厘清相对湿度的热力学耦合公式，以及电容式介电极化与电阻式离子导电的材料物理差异，是正确选型与设计腔体结构的前提[1][2]。

---

## 1. 相对湿度热力学与 PCB 热耦合误差手算

### 1.1 饱和水汽压 Magnus 公式与露点关系

物联网传感器普遍直接输出**相对湿度（Relative Humidity, RH）**，其严格热力学定义为同一温度 $T$（单位：$^\circ\text{C}$）下空气中实际水汽分压 $p_w$ 与水面饱和水汽压 $p_{\text{sat}}(T)$ 的百分比：

$$\text{RH}(T) = \frac{p_w}{p_{\text{sat}}(T)} \times 100\%$$

在 $-40^\circ\text{C} \le T \le +50^\circ\text{C}$ 范围内，根据世界气象组织（WMO）与 Alduchov-Eskridge 修正的 Magnus-Tetens 经验方程，饱和水汽压随温度呈陡峭的指数增长[6]：

$$p_{\text{sat}}(T) = 6.1094 \exp\!\left(\frac{17.625\, T}{T + 243.04}\right)\,\text{hPa}$$

若已知测得的 $(T, \text{RH})$，令中间量 $\gamma(T, \text{RH}) = \ln\!\left(\frac{\text{RH}}{100}\right) + \frac{17.625\, T}{T + 243.04}$，可直接反解出空气开始结露的**露点温度（Dew Point）** $T_d$：

$$T_d = \frac{243.04\, \gamma(T, \text{RH})}{17.625 - \gamma(T, \text{RH})}\;(^\circ\text{C})$$

### 1.2 PCB 局部温升 $2.0^\circ\text{C}$ 毁掉传感器精度的不跳步手算

许多硬件工程师花费更高BOM成本采购标称精度 $\pm 1.8\%\,\text{RH}$ 的 Sensirion SHT40，却将其摆放在距离 Wi-Fi SoC 或 DC-DC 芯片 $15\,\text{mm}$ 的同一块完整覆铜板上。下面手算仅 $+2.0^\circ\text{C}$ 板级热传导带来的读数崩塌：

1. **真实环境空气状态**：设房间真实空气温度 $T_{\text{amb}} = 25.0^\circ\text{C}$，真实相对湿度 $\text{RH}_{\text{amb}} = 60.0\%\,\text{RH}$。
    - 环境饱和水汽压：

        $$p_{\text{sat}}(25.0^\circ\text{C}) = 6.1094 \times \exp\!\left(\frac{17.625 \times 25.0}{25.0 + 243.04}\right) = 6.1094 \times \exp(1.64388) = 31.67\,\text{hPa}$$

    - 空气中的实际水汽分压（在开放通风外壳内，水分子扩散平衡使传感器表面的 $p_w$ 与室内空气一致）：

        $$p_w = 0.600 \times 31.67\,\text{hPa} = 19.00\,\text{hPa}$$

2. **传感器焊盘被加热至 $T_{\text{sens}} = 27.0^\circ\text{C}$ 时的测量值**：
    - 芯片表面微气层的饱和水汽压上升至：

        $$p_{\text{sat}}(27.0^\circ\text{C}) = 6.1094 \times \exp\!\left(\frac{17.625 \times 27.0}{27.0 + 243.04}\right) = 6.1094 \times \exp(1.76224) = 35.65\,\text{hPa}$$

    - 传感器基于自身局部温度测得的相对湿度变为：

        $$\text{RH}_{\text{read}} = \frac{p_w}{p_{\text{sat}}(27.0^\circ\text{C})} \times 100\% = \frac{19.00}{35.65} \times 100\% = 53.3\%\,\text{RH}$$

**手算结论**：在 $25^\circ\text{C}$、$60\%\,\text{RH}$ 工况下，传感器焊盘每高出环境空气 $1.0^\circ\text{C}$，相对湿度读数就系统性偏低约 **$3.35\%\,\text{RH}$**；仅仅 $+2.0^\circ\text{C}$ 的 PCB 自发热就会引入 **$-6.7\%\,\text{RH}$ 的负向偏差**，达到芯片标称误差限（$\pm 1.8\%\,\text{RH}$）的 $3.7$ 倍！注意片内“温度补偿”只能补偿聚合物介电常数本身的温度系数，**绝对无法替你消除外壳内部温度高于外壳外部空气的物理温差**（除非独立测得外壳外部真实气温再按上述 $p_w$ 守恒公式折算）[1][5]。

---

## 2. 电容式与电阻式感湿物理机制对比

### 2.1 电容式：高分子聚合物介电常数混合效应

主流 CMOS-MEMS 湿度芯片（参见 [MEMS 传感器技术综述](mems-sensors-survey.md)）在硅衬底 CMOS 读出电路上方沉积厚度 $d \approx 0.5\text{–}1.5\,\mu\text{m}$ 的微孔交联聚酰亚胺（Polyimide）感湿介质层，顶层覆盖水分子可自由穿透的多孔金属上电极（或采用平面叉指电极 + 多孔钝化层）：

```text
[电容式 CMOSens 叠层结构]                      [电阻式叉指电解质结构]
  水分子 H2O  ↓↓↓↓↓  水分子 H2O                  水分子 H2O  ↓↓↓↓↓  (必须用交流激励!)
┌───────────────────────────────┐              ┌───────────────────────────────────┐
│ ▒▒▒ 多孔透气上电极 / 保护层 ▒▒▒ │              │ ▓▓ 聚电解质/导电聚合物感湿涂层 ▓▓ │
├───────────────────────────────┤              ├───┬───┬───┬───┬───┬───┬───┬───┬───┤
│   微孔聚酰亚胺介质 (εr: 3.2→4.2) │  ΔC ~ pF     │ A │   │ B │   │ A │   │ B │   │ A │ ← 金/铂叉指电极
├───────────────────────────────┤              └───┴───┴───┴───┴───┴───┴───┴───┴───┘
│ ████████ 下电极金属层 ████████ │              │       氧化铝陶瓷绝缘基板           │
├───────────────────────────────┤              └───────────────────────────────────┘
│  硅衬底: ΣΔ CDC + PTAT 温度计 │
└───────────────────────────────┘
```

干燥聚酰亚胺的相对介电常数仅为 $\varepsilon_{r,\text{dry}} \approx 3.1\text{–}3.4$，而偶极矩极强的水分子在 $25^\circ\text{C}$ 下的静态相对介电常数高达 $\varepsilon_{r,\text{water}} \approx 78.4$。当环境相对湿度上升时，水分子通过氢键可逆吸附进聚合物微孔，按 Looyenga 有效介质混合规律使薄膜等效介电常数 $\varepsilon_{\text{eff}}(\text{RH})$ 近似随 $\text{RH}$ **线性增大**：

$$C(\text{RH}) = \frac{\varepsilon_0 \varepsilon_{\text{eff}}(\text{RH}) A}{d} \approx C_0 \left(1 + \alpha_C \cdot \text{RH}\right)$$

典型单片微电容基值 $C_0 \approx 2\text{–}10\,\text{pF}$，$0\text{–}100\%\,\text{RH}$ 全程电容变化量 $\Delta C \approx 0.4\text{–}2.0\,\text{pF}$（即每 $1\%\,\text{RH}$ 变化仅 $4\text{–}20\,\text{fF}$）。因此分立电容湿敏探头若拉长引线极易被数十皮法的杂散电容淹没；现代主流器件均采用 CMOS 单片集成架构，在距离电容极板几十微米处直接用开关电容 $\Sigma\Delta$ 电容数字转换器（CDC）与带隙温度传感器同步数字化，彻底消除了外部寄生电容[1][3]。

### 2.2 电阻式：离子跳跃导电与直流极化禁忌

电阻式湿敏元件（如经典高分子电阻探头 HR202L 以及低成本 DHT11 内部的湿敏电阻单元）在氧化铝陶瓷基板上印刷贵金属叉指电极，表面涂覆季铵盐聚电解质或磺化聚苯乙烯薄膜。水分子吸附后电离并促进水合氢离子（$\text{H}_3\text{O}^+$）按 Grotthuss 链式机制跳跃迁移，使电极间阻抗随 $\text{RH}$ 上升呈**跨越 $3\text{–}4$ 个数量级的指数暴跌**：

$$\log_{10}\!\left(\frac{R(\text{RH}, T)}{R_{\text{ref}}}\right) \approx a(T) - b(T)\cdot \text{RH}$$

例如在 $25^\circ\text{C}$ 下，同一颗电阻湿敏片在 $20\%\,\text{RH}$ 时阻值高达 $5\text{–}10\,\text{M}\Omega$，而在 $90\%\,\text{RH}$ 时骤降至 $1\text{–}3\,\text{k}\Omega$。这一机制带来两个严苛的电路与环境限制：
1. **严禁施加任何直流偏置（必须采用零均值交流激励）**：若像测 NTC 热敏电阻那样直接用直流电源串联分压电阻测电阻式湿敏片，持续单向电场会使感湿膜内的可动导电离子向单侧电极定向迁移堆积并发生水电解（电化学极化），数小时内阻值即发生不可逆剧烈漂移甚至剥落失效。硬件上必须用对称 $50\%$ 占空比、$1\,\text{kHz}$ 正负交替方波（或通过隔直电容耦合的 H 桥反转引脚）驱动测量[2]！
2. **低湿断路与高湿溶脱**：低于 $15\%\text{–}20\%\,\text{RH}$ 时水分子无法形成连续导电水膜，阻抗超过百兆欧，普通 MCU 引脚漏电流即可淹没信号；而发生液态水凝露时，未充分化学交联的离子盐组分会被液滴局部溶解重分布，干燥后校准曲线永久跑偏。

### 2.3 技术路线与主流器件定量对照

| 维度 / 代表型号 | 电容式 CMOS 单片 (Sensirion SHT40 / SHT45) | 电容式超低功耗 (TI HDC3020 / HDC1080) | 多合一电容环境芯片 (Bosch BME280) | 电阻式低成本模组 (DHT11 / HR202L 分立) |
|-----------------|--------------------------------------------|---------------------------------------|-----------------------------------|----------------------------------------|
| 测量量程 | $0\text{–}100\%\,\text{RH}$ | $0\text{–}100\%\,\text{RH}$ | $0\text{–}100\%\,\text{RH}$ | $20\text{–}90\%\,\text{RH}$（低湿高阻死区） |
| 标称相对湿度精度 | $\pm 1.8\%\,\text{RH}$ (SHT45 达 $\pm 1.0\%$) | $\pm 0.5\%\,\text{RH}$ (HDC3020) / $\pm 2\%$ | $\pm 3.0\%\,\text{RH}$ | $\pm 5.0\%\,\text{RH}$（温变下常超 $\pm 8\%$） |
| 响应时间 $\tau_{63\%}$ (微风) | $4\,\text{s}$ | $4\text{–}15\,\text{s}$ | $1\,\text{s}$ | $15\text{–}45\,\text{s}$ |
| 长期年漂移率 | $<0.2\%\,\text{RH}/\text{年}$ | $<0.2\%\text{–}0.25\%\,\text{RH}/\text{年}$ | $<0.5\%\,\text{RH}/\text{年}$ | $>1\%\text{–}2\%\,\text{RH}/\text{年}$ |
| 1 Hz 周期采样平均电流 | $0.4\,\mu\text{A}$ (低精度) / $2.2\,\mu\text{A}$ (高精度) | $0.4\text{–}1.3\,\mu\text{A}$ | $3.6\,\mu\text{A}$ (温+湿+压) | 数百微安至毫安级 |
| 片内除凝露/蠕变加热器 | 内置 $20\,\text{mW}/110\,\text{mW}/200\,\text{mW}$ 脉冲加热 | 内置可编程加热器 | 无独立高功率除露模式 | 无（液态水浸泡易损） |
| 批量参考单价 | $0.8\text{–}2.5$ 美元 | $0.9\text{–}2.2$ 美元 | $1.8\text{–}3.2$ 美元 | $0.3\text{–}0.7$ 美元 |

---

## 3. 带 CRC-8 校验、露点解算与防蠕变脉冲加热的固件实现

工业现场 I²C 总线易受继电器吸合毛刺干扰，驱动电容式数字温湿度芯片（以 Sensirion SHT4x 为例）时**必须校验温度与湿度各自的 8 位 CRC**（生成多项式 $x^8 + x^5 + x^4 + 1$，即 `0x31`，初值 `0xFF`）；同时针对长期 $>85\%\,\text{RH}$ 的农业大棚/冷库环境，需支持周期性触发片上微加热器命令（如 `0x39`：$200\,\text{mW}$ 加热 $1\,\text{s}$）驱除凝露并消除聚酰亚胺高湿蠕变（注意加热后的数秒内芯片余温未散，不能将加热瞬间的读数当作环境温湿度上报！）[1]：

```c
/**
 * Sensirion SHT40/SHT45 工业级 I2C 驱动片段
 * 包含: SHT4x CRC-8 完整性校验 (Poly=0x31, Init=0xFF)、Magnus 露点温度解算与高湿防蠕变脉冲烘烤
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

#define SHT4X_I2C_ADDR            0x44U
#define SHT4X_CMD_MEAS_HIGH_PREC  0xFDU  /* 高重复性测量 (转换耗时 <= 8.3 ms) */
#define SHT4X_CMD_HEATER_200MW_1S 0x39U  /* 200 mW 脉冲加热 1s 并附带一次诊断读数 */

/* 平台抽象 I2C 读写与毫秒延时接口 (由具体 MCU HAL 提供) */
extern int i2c_write_byte(uint8_t addr7, uint8_t cmd);
extern int i2c_read_bytes(uint8_t addr7, uint8_t *buf, uint16_t len);
extern void os_delay_ms(uint32_t ms);

typedef struct {
    float temp_c;
    float rh_percent;
    float dew_point_c;
} sht4x_sample_t;

/* Sensirion 标准 CRC-8 校验: 多项式 0x31 (x^8 + x^5 + x^4 + 1), 初始值 0xFF */
static uint8_t sht4x_crc8(const uint8_t *data, uint16_t len) {
    uint8_t crc = 0xFFU;
    for (uint16_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (uint8_t bit = 0; bit < 8U; bit++) {
            crc = (crc & 0x80U) ? (uint8_t)((crc << 1U) ^ 0x31U) : (uint8_t)(crc << 1U);
        }
    }
    return crc;
}

/* 基于 Alduchov-Eskridge Magnus 公式计算露点温度 (°C) */
static float compute_dew_point_c(float t_c, float rh_pct) {
    float rh_clamped = (rh_pct < 0.1f) ? 0.1f : ((rh_pct > 100.0f) ? 100.0f : rh_pct);
    float gamma = logf(rh_clamped / 100.0f) + (17.625f * t_c) / (t_c + 243.04f);
    return (243.04f * gamma) / (17.625f - gamma);
}

/* 读取一次经 CRC 核验的温湿度与露点; 返回 0 表示成功, <0 表示通信或 CRC 错误 */
int sht4x_read_verified(sht4x_sample_t *out) {
    uint8_t rx[6];
    if (i2c_write_byte(SHT4X_I2C_ADDR, SHT4X_CMD_MEAS_HIGH_PREC) != 0) {
        return -1;
    }
    os_delay_ms(10U); /* 等待内部 ΣΔ CDC 与温度转换完成 (手册最大值 8.3 ms) */

    if (i2c_read_bytes(SHT4X_I2C_ADDR, rx, 6U) != 0) {
        return -2;
    }
    /* 独立核验温度双字节与湿度双字节的 CRC-8 */
    if (sht4x_crc8(&rx[0], 2U) != rx[2] || sht4x_crc8(&rx[3], 2U) != rx[5]) {
        return -3;
    }

    uint16_t raw_t  = (uint16_t)(((uint16_t)rx[0] << 8U) | rx[1]);
    uint16_t raw_rh = (uint16_t)(((uint16_t)rx[3] << 8U) | rx[4]);

    float t_c = -45.0f + 175.0f * ((float)raw_t / 65535.0f);
    float rh  = -6.0f  + 125.0f * ((float)raw_rh / 65535.0f);
    if (rh > 100.0f) rh = 100.0f;
    if (rh < 0.0f)   rh = 0.0f;

    out->temp_c      = t_c;
    out->rh_percent  = rh;
    out->dew_point_c = compute_dew_point_c(t_c, rh);
    return 0;
}

/* 高湿蠕变恢复脉冲: 当连续 24 小时 RH > 85% 时低频调用 (占空比必须 < 5%), 调用后需静置冷却 >= 30s 再正式采样 */
int sht4x_run_creep_recovery_pulse(void) {
    uint8_t dummy[6];
    if (i2c_write_byte(SHT4X_I2C_ADDR, SHT4X_CMD_HEATER_200MW_1S) != 0) {
        return -1;
    }
    os_delay_ms(1100U);
    return i2c_read_bytes(SHT4X_I2C_ADDR, dummy, 6U); /* 丢弃高温烘烤瞬间的自热读数 */
}
```

---

## 4. 真实失效边界与工程避坑

1. **回流焊脱水负偏与免洗助焊剂/有机挥发物（VOC）化学中毒**：
    - **回流焊假故障**：经历 $260^\circ\text{C}$ 无铅回流焊后，聚酰亚胺薄膜被极度烘干脱水，刚下线通电测试时读数往往比标准湿度箱偏低 $3\%\text{–}5\%\,\text{RH}$。这并非器件损坏——严禁在刚下产线时盲目写入软件偏置！在环境空气（$>40\%\,\text{RH}$）中自然再水合 $24\text{–}72$ 小时（或在 $75\%\,\text{RH}$ 湿箱放置 $5$ 小时）即可自动恢复出厂精度[5]。
    - **VOC 与三防漆污染**：板面喷涂三防漆（Conformal Coating）、使用乙醇/洗板水超声清洗未贴保护膜的 PCB，或者外壳密封胶释放小分子硅氧烷/溶剂蒸汽时，有机分子会抢占聚酰亚胺微孔内的水分子氢键结合位点，造成不可逆灵敏度衰减或持续漂移。必须选购出厂自带聚四氟乙烯（ePTFE）过滤膜与防喷涂可撕胶带（Kapton Tape）的封装变体（如 SHT40I-AD1B-R3），待刷漆烘烤彻底挥发后再撕除保护膜[5]。
2. **长期高湿聚合物可逆蠕变（High-Humidity Creep）**：当电容式湿度传感器在 $>80\%\text{–}90\%\,\text{RH}$ 高湿环境下连续暴露数周（如蘑菇房、地下管廊），聚酰亚胺高分子链发生轻微溶胀松弛，会使湿度读数向上正漂 $+1.5\%\text{–}3.0\%\,\text{RH}$。启用芯片内置脉冲微加热器将该片区瞬间升温 $+40^\circ\text{C}\text{–}60^\circ\text{C}$ 持续 $1\,\text{s}$ 驱水退火，即可在不拆卸传感器的前提下消除蠕变（注意片上加热器长期平均导通占空比严禁超过 $5\%\text{–}10\%$，否则会加速高分子热老化）[1]。
3. **热隔离与气室死体积设计失误**：正如第 1.2 节手算所示，为了防止主控板发热毁掉湿度测量，PCB 布局上必须将温湿度芯片推至板边进风口最外端，挖空芯片四周接地铜皮并铣出 $1\text{–}1.5\,\text{mm}$ 宽的 U 形隔热铣槽；同时用泡棉密封圈将传感器开窗腔体与外壳内部发热主板气道物理隔绝，直接与外壳透气防尘窗耦合，否则测到的永远是“机壳内部电子元件烘烤后的微气候”，响应时间 $\tau_{63\%}$ 也会从芯片标称的 $4\,\text{s}$ 恶化至 $3\text{–}10$ 分钟[5]。

---

## 参考文献

[1] Sensirion AG, "SHT4x: 4th Gen. Relative Humidity and Temperature Sensor IC," Datasheet, Version 6, 2023.
[2] H. Farahani, R. Wagiran, and M. N. Hamidon, "Humidity Sensors Principle, Mechanism, and Fabrication Technologies: A Comprehensive Review," *Sensors*, vol. 14, no. 5, pp. 7881–7939, 2014.
[3] Texas Instruments, "HDC302x: ±0.5% RH Digital Relative Humidity and Temperature Sensor With Integrated Heater," Datasheet SNAS807C, 2023.
[4] Bosch Sensortec, "BME280: Combined Humidity and Pressure Sensor," Datasheet BST-BME280-DS002-15, 2022.
[5] Sensirion AG, "Design-In Guide and Handling Instructions for SHTxx Humidity and Temperature Sensors," Application Note, 2022.
[6] O. A. Alduchov and R. E. Eskridge, "Improved Magnus Form Approximation of Saturation Vapor Pressure," *Journal of Applied Meteorology*, vol. 35, no. 4, pp. 601–609, 1996.
