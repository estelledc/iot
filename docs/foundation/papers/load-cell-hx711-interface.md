---
schema_version: '1.0'
id: load-cell-hx711-interface
title: 称重传感器与HX711 ADC接口设计
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 15
prerequisites:
  - bridge-circuit-sensor-excitation
  - adc-sar-vs-sigma-delta
tags:
  - 称重传感器
  - HX711
  - 应变片
  - 惠斯通电桥
  - 24位ADC
  - 校准
  - PGA
---
# 称重传感器与HX711 ADC接口设计

拿一只常见的 $5\text{ kg}$ 铝合金悬臂梁称重传感器（额定灵敏度 $2.0\text{ mV/V}$）接上 $3.3\text{ V}$ 电源，满载放上 $5\text{ kg}$ 重物时，电桥正负信号线之间一共才输出 **$6.6\text{ mV}$** 差分电压；如果想分辨 $1\text{ g}$ 的重量变化（$1/5000$ 量程），对应的电压增量只有 **$1.32\text{ }\mu\text{V}$**。如果直接接进 MCU 片内 12-bit ADC（$1\text{ LSB} = 806\text{ }\mu\text{V}$），要放上 **$610\text{ g}$** 重物 ADC 读数才会跳动 1 个字！

海芯科技（Avia Semiconductor）推出的 **HX711** 之所以成为低成本电子秤、智能货架与蜂箱料斗监测的工业常青树，是因为它在一颗 SOP-16 小芯片里同时塞进了**电桥稳压激励控制器**、**128 倍低噪可编程增益放大器（PGA）**和**24-bit $\Sigma\Delta$ ADC**[1]。但把 HX711 真正做到长期零点不乱漂、1 克级稳定不跳字，必须吃透三件事：**比例测量（Ratiometric）抵消电源漂移的电路条件**、**24 位标称码字背后的真实无闪烁有效分辨率手算**，以及**`PD_SCK` 超过 $60\text{ }\mu\text{s}$ 意外休眠的时序陷阱**。

---

## 1. 应变全桥力学—电学转换与比例测量（Ratiometric）核心电路

### 1.1 惠斯通四臂全桥输出方程与四线/六线制损耗

悬臂梁称重传感器在弹性体上下表面各粘贴两枚金属箔式应变片（电阻 $R_0 = 350\text{ }\Omega$ 或 $1000\text{ }\Omega$，应变灵敏度系数 $\text{GF} \approx 2.0$），对角臂受拉（$+\Delta R$）、相邻臂受压（$-\Delta R$）组成四臂全桥[4]：

$$V_{\text{SIG}+} - V_{\text{SIG}-} = V_{\text{EX}} \left(\frac{R_0 + \Delta R}{2 R_0} - \frac{R_0 - \Delta R}{2 R_0}\right) = V_{\text{EX}} \cdot \frac{\Delta R}{R_0} = V_{\text{EX}} \cdot S \cdot \frac{m}{m_{\text{FS}}}$$

其中 $S$ 为铭牌额定输出灵敏度（通常为 **$2.0\text{ mV/V} = 2 \times 10^{-3}\text{ V/V}$**，小量程桌面秤也有 $1.0\text{ mV/V}$），$m / m_{\text{FS}}$ 为当前载荷占满量程比例。

**为什么不能用独立电源激励电桥，而必须让电桥激励 `E+` 与 ADC 基准同源？**
看上面公式：电桥输出严格正比于激励电压 $V_{\text{EX}}$！如果电桥接不稳的 $5\text{ V}$ 电源，而 ADC 用自己独立的 $2.5\text{ V}$ 基准，只要 $5\text{ V}$ 随温度漂移 $0.5\%$（$25\text{ mV}$），$5\text{ kg}$ 满载读数就会凭空漂移 **$25\text{ g}$**！
HX711 采用经典的**同源比例测量架构**[1]：

```text
VCC (5.0V) ──+──────────────────────────────> VCC (数字与调制器主供电, 2.6~5.5V)
             | (Emitter)
        [S8550 PNP] <── BASE (HX711 片内误差放大器驱动外置三极管稳压!)
             | (Collector)
             +───+───[ R1: 20k ]───+───> VBG (片内 1.25V 带隙基准反馈脚)
                 |                 |
                 |            [ R2: 8.2k ]  ==> V_AVDD = 1.25V * (20 + 8.2)/8.2 = 4.30 V!
                 |                 |
                 +──[10uF]── GND   GND   (必须满足压差: VCC >= V_AVDD + 0.7V!)
                 |
                 +──────> AVDD (同时作为 HX711 片内 ADC 参考电压 V_REF!)
                 +──────> E+ (红线: 电桥激励正)
      Load Cell  |        A+ (绿线) ──[100R]──+──> INPA (通道 A 差分正, G=128/64)
     (350 Ohm)   |                        [100nF C0G] (差分抗混叠/抗RFI电容!)
                 |        A- (白线) ──[100R]──+──> INNA (通道 A 差分负)
                 +──────  E- (黑线: 必须直连 HX711 的 AGND 模拟地单点!)
```

在此比例电路下，电桥输出 $V_d = V_{\text{AVDD}} \cdot S \cdot \frac{m}{m_{\text{FS}}}$，而 HX711 满量程参考正比于 $\frac{0.5 \cdot V_{\text{AVDD}}}{G}$，相除后数字输出码字为：

$$\text{Code} = 2^{23} \cdot \frac{V_d}{0.5 \cdot V_{\text{AVDD}} / G} = 2^{24} \cdot G \cdot S \cdot \frac{m}{m_{\text{FS}}}$$

**激励电压 $V_{\text{AVDD}}$ 在分子分母中被 $100\%$ 约掉**！哪怕片内 $1.25\text{ V}$ 基准随温度漂移了 $1\%$，只要外置 PNP 稳压管不退出线性区，称重读数也稳如泰山！

**市售廉价绿板模块的最大硬件大坑**：市面很多几元钱的 HX711 模块默认按 $5\text{ V}$ 供电焊死了 $R_1 = 20\text{ k}\Omega, R_2 = 8.2\text{ k}\Omega$（目标 $V_{\text{AVDD}} = 4.30\text{ V}$）。如果你直接拿 **$3.3\text{ V}$**（ESP32 / STM32 系统）给这个模块的 `VCC` 供电，由于 $3.3\text{ V} < 4.3\text{ V}$，外置 S8550 三极管彻底进入直通饱和态，**稳压环路完全失效**，锂电池或 Wi-Fi 发射在 $3.3\text{ V}$ 上打出的所有高频纹波都会毫无遮拦灌进 `AVDD` 和电桥，导致读数乱跳几百字！**在 $3.3\text{ V}$ 系统中，必须修改分压电阻使 $V_{\text{AVDD}} \approx 2.6\text{–}2.8\text{ V}$（例如将 $R_2$ 换为 $18\text{ k}\Omega$ 得 $V_{\text{AVDD}} = 2.64\text{ V}$）**[1]！

---

## 2. 不跳步手算算例：“24 位 ADC”到底能测准到零点几克？

很多初学者看到“24-bit（$16\,777\,216$ 级）”就以为 $5\text{ kg}$ 传感器能测出 $0.3\text{ }\mu\text{g}$。**千万别把 ADC 输出寄存器位宽当成真实物理有效分辨率**！下面用 Avia HX711 官方手册实测噪声参数走一遍严谨手算[1]：

设系统参数：$V_{\text{AVDD}} = 4.30\text{ V}$，通道 A 设增益 $G = 128$，输出速率设低速档 **$10\text{ SPS}$（`RATE` 引脚接 `GND`，片内同时具备 $50\text{ Hz}/60\text{ Hz}$ 工频同步陷波！）**，配 $m_{\text{FS}} = 5000\text{ g}$、灵敏度 $S = 2.0\text{ mV/V}$ 的单向受压悬臂梁传感器：

1. **HX711 真实满幅输入量程与传感器实际占用率**：
    通道 A 在 $G = 128$ 下的双极性满量程差分输入范围为：

    $$V_{\text{IN,FS}} = \pm \frac{0.5 \times V_{\text{AVDD}}}{128} = \pm \frac{2.15\text{ V}}{128} = \mathbf{\pm 16.80\text{ mV}} \quad (\text{总跨度 } 33.59\text{ mV} \leftrightarrow 2^{24}\text{ 码})$$

    而 $0 \to 5000\text{ g}$ 单向加载时，电桥满载最大输出电压仅为：

    $$V_{\text{bridge,max}} = 4.30\text{ V} \times 2.0\text{ mV/V} = \mathbf{8.60\text{ mV}}$$

    也就是说，传感器从空载到 $5\text{ kg}$ 满载，只用到了 HX711 总码字跨度的 $\frac{8.60\text{ mV}}{33.59\text{ mV}} = \mathbf{25.6\%}$，对应有效码字增量：

    $$\Delta\text{Code}_{\text{5kg}} = 16\,777\,216 \times 0.256 \approx \mathbf{4\,295\,000\text{ LSB}} \quad (\text{即每克对应约 } 859\text{ 个原始计数})$$

2. **折算输入热噪声与无闪烁分辨率（Noise-Free Resolution）**：
    查 HX711 数据手册电气表：在 $G = 128, 10\text{ SPS}$ 档下，等效输入均方根噪声为 **$e_{n,\text{rms}} = 50\text{ nV}_{\text{rms}}$**（若把 `RATE` 脚拉高切到 $80\text{ SPS}$ 快档，噪声恶化至 $90\text{ nV}_{\text{rms}}$ 且失去工频陷波）[1]。
    按高斯白噪声 $99.9\%$ 置信度（$6.6\times \text{RMS}$）换算**峰峰值无跳字噪声电压**：

    $$V_{n,\text{pp}} = 6.6 \times 50\text{ nV}_{\text{rms}} = \mathbf{330\text{ nV}_{\text{pp}}}$$

    由此算出单次未平均采样在 $0\text{–}5000\text{ g}$ 实用区间内的**真实无闪烁分度数（Noise-Free Counts）**：

    $$N_{\text{NF}} = \frac{V_{\text{bridge,max}}}{V_{n,\text{pp}}} = \frac{8.60 \times 10^{-3}\text{ V}}{330 \times 10^{-9}\text{ V}} \approx \mathbf{26\,060\text{ 格}} \quad (\log_2 26060 \approx \mathbf{14.67\text{ bits}}\text{ 实用无跳字精度})$$

    折合成物理质量最小不跳字步进：$\Delta m_{\text{pp}} = \frac{5000\text{ g}}{26\,060} \approx \mathbf{0.19\text{ g}}$！
    再经固件 8 点滑动中值/均值滤波（噪声再降 $\sqrt{8} \approx 2.8\times$）并扣除传感器金属弹性体自身的非线性与滞后误差（商用 C3 级铝梁综合误差约 $\pm 0.02\%\text{ FS} = \pm 1.0\text{ g}$），整套系统完全可稳定输出 **$0.5\text{ g}\text{–}1.0\text{ g}$** 检定分度值！

---

## 3. 非标两线同步时序、24 位补码符号扩展与关中断 C 驱动

HX711 的 `DOUT` 和 `PD_SCK` 既不是 I2C 也不是标准字节对齐 SPI，而是依靠**脉冲总个数（25、26 或 27 个脉冲）**在取走本次 24-bit 转换结果的同时，顺带预约**下一次**转换所使用的通道与增益[1]：

| 单次读取发送的 `PD_SCK` 脉冲总数 | 前 24 个脉冲动作 | 第 25~27 个附加脉冲设定的**下一次转换**模式 |
|----------------------------------|------------------|---------------------------------------------|
| **25 个脉冲** | 移出 24-bit 有符号补码（MSB first） | **通道 A，增益 $G = 128$**（称重主通道首选） |
| **26 个脉冲** | 同上 | 通道 B，固定增益 $G = 32$（辅通道，可用于电池/NTC 监控） |
| **27 个脉冲** | 同上 | 通道 A，增益 $G = 64$ |

### 固件实现的两大必防 Bug
1. **`PD_SCK` 高电平超过 $60\text{ }\mu\text{s}$ 误入掉电休眠**：HX711 没有独立休眠命令字，它的硬件规则是**“只要 `PD_SCK` 保持高电平超过 $60\text{ }\mu\text{s}$，芯片立刻关断内部稳压三极管进入 $< 1.5\text{ }\mu\text{A}$ 深度掉电态”**！如果在拉高 `PD_SCK` 后恰好来了一个耗时 $100\text{ }\mu\text{s}$ 的串口或无线中断，不仅本次读回废码，连电桥激励电源 `AVDD` 都被瞬间掐断，恢复上电还得重新稳定 $400\text{ ms}$！因此**每一个脉冲的高电平脉宽（典型 $1\text{ }\mu\text{s}$）内必须关中断保护**！
2. **24 位有符号二进制补码的符号位扩展**：空载电桥如果存在微弱负零偏（`A+ < A-`），HX711 输出的是负数补码（如 `-1` 对应 24-bit `0xFFFFFF`）。若直接存进 `uint32_t` 不做第 23 位向高 8 位的符号扩展，`-1` 会瞬间跳变成 `+16777215`，空载读数在 `0` 附近发生灾难性的千万级翻转！

```c
#include <stdint.h>
#include "stm32f4xx_hal.h"

/* 读取一次 24-bit 有符号原始码字，并设定下次转换模式 (next_pulses: 1->A128, 2->B32, 3->A64) */
int hx711_read_raw(int32_t *out_code, uint8_t next_pulses) {
    if (next_pulses < 1 || next_pulses > 3) return -1;
    /* DOUT 为高表示转换尚未完成，非阻塞立即返回或设超时等待 */
    if (HAL_GPIO_ReadPin(HX_DOUT_Port, HX_DOUT_Pin) == GPIO_PIN_SET) {
        return -2; /* BUSY */
    }

    uint32_t raw = 0;
    for (uint8_t i = 0; i < 24; i++) {
        uint32_t primask = __get_PRIMASK();
        __disable_irq(); /* 严防中断卡在 SCK=1 超过 60us 导致芯片意外掉电! */
        HAL_GPIO_WritePin(HX_SCK_Port, HX_SCK_Pin, GPIO_PIN_SET);
        delay_us(1);     /* t_HIGH: 手册要求 0.2 ~ 50 us (典型 1 us) */
        raw = (raw << 1) | (HAL_GPIO_ReadPin(HX_DOUT_Port, HX_DOUT_Pin) ? 1U : 0U);
        HAL_GPIO_WritePin(HX_SCK_Port, HX_SCK_Pin, GPIO_PIN_RESET);
        __set_PRIMASK(primask);
        delay_us(1);     /* t_LOW >= 0.2 us */
    }

    /* 补发第 25~27 个通道/增益选择脉冲，结束时 PD_SCK 必须停在低电平! */
    for (uint8_t i = 0; i < next_pulses; i++) {
        uint32_t primask = __get_PRIMASK();
        __disable_irq();
        HAL_GPIO_WritePin(HX_SCK_Port, HX_SCK_Pin, GPIO_PIN_SET);
        delay_us(1);
        HAL_GPIO_WritePin(HX_SCK_Port, HX_SCK_Pin, GPIO_PIN_RESET);
        __set_PRIMASK(primask);
        delay_us(1);
    }

    /* 关键：24-bit 有符号二进制补码向 int32_t 符号位扩展 (Bit 23 扩展至 Bit 31..24) */
    if (raw & 0x00800000UL) {
        raw |= 0xFF000000UL;
    }
    *out_code = (int32_t)raw;
    return 0;
}
```
*(注意：刚切换通道或从 `PD_SCK > 60 us` 休眠唤醒后，HX711 片内三阶 $\Sigma\Delta$ 数字抽取滤波器需要 **4 个完整数据周期（$10\text{ SPS}$ 档下为 $400\text{ ms}$）** 建立稳态，前 4 次转换结果必须丢弃！)*[1]

---

## 4. 失效边界、蠕变温漂与升级替代选型

1. **长导线压降（四线制 vs 六线制）**：普通四线制传感器电缆铜线温度系数高达 $+0.393\%/^\circ\text{C}$。当 $350\text{ }\Omega$ 传感器拖了 $15\text{ m}$ 细线（往返线阻 $4\text{ }\Omega$）置于户外昼夜温差 $30\text{ }^\circ\text{C}$ 下时，线阻压降与温度变化会吃掉超过 $1.1\%$ 的激励电压并引入增益温漂。长距离工业料斗必须用**六线制称重传感器（将远端 `+Sense/-Sense` 直接引回 ADC 的 `REFP/REFN` 脚采样真实桥端电压）**——注意 HX711 没有独立外接差分参考脚，六线制精密称重须升级至 **TI ADS1232**（$17\text{ nV}_{\text{rms}}$ 超低噪、自带独立差分 `REFP/REFN` 引脚）或 **ADI AD7190**[3]。
2. **机械蠕变（Creep）对静态长期监测的致命误导**：在智能货架、蜂箱或储罐常年不卸空的静态载荷下，铝合金弹性体与贴片胶层会发生缓慢塑性松弛蠕变（30 分钟蠕变约 $0.03\%\text{–}0.05\%\text{ FS}$，昼夜循环更会累积零点漂移），不能简单用开机一次 `Tare` 去皮用一年！常载静态物联网秤必须选不锈钢激光焊接密封传感器、利用通道 B 或板载温度计做**零点—温度二元多项式补偿**，并在业务层改用“短时取放阶跃变化量 $\Delta m$”识别商品拿取事件。
3. **需要标准 I2C 总线与片内校准时**：若 MCU 引脚极度紧缺希望与温湿度计共用一条标准 I2C 总线，可换用新唐 **NAU7802**（原生标准 I2C 接口 `0x2A`，内置可调 LDO、片上温度传感器及寄存器级PGA失调/增益自动校准）[2]。

---

## 参考文献

1. Avia Semiconductor, *HX711 24-Bit Analog-to-Digital Converter (ADC) for Weigh Scales*, Datasheet V1.1 / V2.0, 2014.
2. Nuvoton Technology, *NAU7802 24-Bit Dual-Channel ADC For Bridge Sensors*, Datasheet Rev. 1.7, 2019.
3. Texas Instruments, *ADS1232, ADS1234 24-Bit Analog-to-Digital Converter for Bridge Sensors*, Datasheet SBAS350F, Rev. F, Feb. 2015.
4. K. Hoffmann, *An Introduction to Stress Analysis and Transducer Design Using Strain Gauges*, HBM (Hottinger Baldwin Messtechnik), 2012.
