---
schema_version: '1.0'
id: thermocouple-types-principles
title: 热电偶类型与测温原理及冷端补偿
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites:
  - signal-conditioning-amplifier-filter
  - adc-reference-voltage-design
tags:
  - 热电偶
  - 冷端补偿
  - 测温
  - K型
  - 工业传感
  - 塞贝克效应
  - IoT
---
# 热电偶类型与测温原理及冷端补偿

在超过 $600\,^\circ\text{C}$ 的燃气轮机排气管、热处理工业窑炉、回流焊炉温跟踪仪，以及低至 $-196\,^\circ\text{C}$ 的液氮生物样本冷链罐中，半导体温度传感器（上限 $150\,^\circ\text{C}$）与 NTC 热敏电阻（上限约 $250\,^\circ\text{C}$）早已物理失效，铂电阻（PT100）在强振动高温冲击下也容易发生铂丝应力漂移。**热电偶（Thermocouple）**仅由两根异种金属丝在尖端熔焊而成，无源、耐冲击、响应时间可低至毫秒级，覆盖 $-270\,^\circ\text{C}$ 至 $+1820\,^\circ\text{C}$ 的超宽温区。

但热电偶也是工业物联网采集板上最容易被测错的传感器：灵敏度仅有几十微伏每摄氏度（$10\sim 60\,\mu\text{V/}^\circ\text{C}$），极易被变频器共模噪声淹没；固件若误在“温度域”直接线性相加冷端温度，在深冷或高温区会产生十几摄氏度的原理性偏差；甚至只要 PCB 电源芯片离接线端子太近造成 $2\,^\circ\text{C}$ 的板面热梯度，或者错用了接地型探头引发地环路，整套高精度 24-bit ADC 前端就会形同虚设。

---

## 1. 塞贝克效应的真实物理本质与中间金属定律

### 1.1 电压产生在“有温度梯度的导线体内部”，而非焊点上！

许多教材误称“热电势是在两种金属的热端焊点接触面上产生的”——这是违背热力学的常见误解。塞贝克效应（Seebeck Effect）的真实微观机制是：当同一根金属导体两端存在温度梯度 $\nabla T$ 时，热端高能自由电子向冷端扩散的通量大于冷端向热端的通量，在导体内部建立起与材质电子态密度相关的电场 $\mathbf{E} = S(T) \nabla T$（$S(T)$ 为该材料的绝对塞贝克系数）。

如果两根引线用同一种金属制成，去程与回程积分完全对称抵消，回路净开路电压为零；只有采用**两种塞贝克系数不同的金属导体 A（正极）与 B（负极）**在测量端（温度 $T_{\text{hot}}$）焊接闭合，而在测量仪表接线端子（参考端/冷端，温度 $T_{\text{cj}}$）断开接入高阻抗电压表时，沿整条路径的线积分才不会抵消：

```
                        导体 A (如 K型正极: 镍铬 Chromel)
            ┌─────────────────────── ∇T ───────────────────────┐
 (冷端 T_cj) ● 接线端子 +                                        │
            │  ↕ 仪表测得净开路电动势 V_meas                      ● 测量热端焊点 (T_hot)
 (冷端 T_cj) ● 接线端子 -                                        │
            └─────────────────────── ∇T ───────────────────────┘
                        导体 B (如 K型负极: 镍铝/镍硅 Alumel)
```

严格的热电回路积分方程为：

$$
V_{\text{meas}} = \int_{T_{\text{cj}}}^{T_{\text{hot}}} \left[ S_A(T) - S_B(T) \right] dT = \int_{0\,^\circ\text{C}}^{T_{\text{hot}}} S_{AB}(T)\,dT - \int_{0\,^\circ\text{C}}^{T_{\text{cj}}} S_{AB}(T)\,dT = E_{AB}(T_{\text{hot}}) - E_{AB}(T_{\text{cj}})
$$

式中 $S_{AB}(T) = S_A(T) - S_B(T)$ 为热电偶对的相对塞贝克系数，$E_{AB}(T)$ 即国际标准 **IEC 60584-1:2013**（及美国 **NIST ITS-90** 热电偶分度表）定义的“冷端固定在 $0\,^\circ\text{C}$ 冰点时的标准热电动势函数”。

从该积分方程可直接导出两条工程推论：
1. **延长线铁律**：从现场探头引到采集箱之间的几十米延长线，**绝对不能用普通铜导线**！一旦在 $80\,^\circ\text{C}$ 的炉壁接线盒里改用铜线引回 $25\,^\circ\text{C}$ 的电控柜，冷端 $T_{\text{cj}}$ 实际上就停在了 $80\,^\circ\text{C}$ 的炉壁接线盒处，电控柜里的冷端温度计测得再准也白费，凭空漏掉 $55\,^\circ\text{C}$！必须全程使用与该热电偶在 $0\sim 200\,^\circ\text{C}$ 热电特性匹配的专用**延伸线/补偿导线（Extension / Compensating Cable）**。
2. **中间金属定律（Law of Intermediate Metals）**：在采集板螺钉端子上，导体 A 和导体 B 分别压接在 PCB 镀金铜焊盘上，形成了 `A-Cu` 和 `B-Cu` **两个异种金属结**。只要这两个端子铜焊盘在空间上紧挨在一起、共享同一个**等温区（Isothermal Block，温度严格同为 $T_{\text{cj}}$）**，铜引线引入的两个附加电势就精确对消，不会引入任何第三金属误差。

### 1.2 IEC 60584 八种标准化热电偶参数与冶金失效边界

| 分度号 | 正极 (+) / 负极 (-) 合金 | 连续工作温区（极限上限） | $25\,^\circ\text{C}$ 处 $S_{AB}$ | IEC 60584-1 Class 1 允差 | 工程适用气氛与冶金禁忌 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **K** | 镍铬（Ni-10Cr）/ 镍硅（Ni-5AlSi） | $-200\sim +1100\,^\circ\text{C}$（$1372\,^\circ\text{C}$） | $40.6\,\mu\text{V/}^\circ\text{C}$ | $\pm 1.5\,^\circ\text{C}$ 或 $\pm 0.004\lvert T \rvert$ | 工业氧化/惰性气氛通用；**禁忌 1**：还原性/含硫气氛下铬选择性氧化发生“绿蚀（Green Rot）”崩溃；**禁忌 2**：在 $250\sim 550\,^\circ\text{C}$ 长期停留发生晶格短程有序化，产生 $+2\sim +5\,^\circ\text{C}$ 不可逆正漂移 |
| **N** | 镍铬硅（Nicrosil）/ 镍硅镁（Nisil） | $-200\sim +1200\,^\circ\text{C}$（$1300\,^\circ\text{C}$） | $26.5\,\mu\text{V/}^\circ\text{C}$ | $\pm 1.5\,^\circ\text{C}$ 或 $\pm 0.004\lvert T \rvert$ | 专为克服 K 型绿蚀与短程有序漂移设计的高温高稳升级替代品 |
| **T** | 高纯无氧铜 / 铜镍康铜（Constantan） | $-200\sim +350\,^\circ\text{C}$（$400\,^\circ\text{C}$） | $40.9\,\mu\text{V/}^\circ\text{C}$ | **$\pm 0.5\,^\circ\text{C}$** 或 $\pm 0.004\lvert T \rvert$ | 材质均匀性极高、耐潮湿防锈；**医药冷链、液氮深冷与食品灭菌首选**（$>370\,^\circ\text{C}$ 铜极急剧氧化） |
| **J** | 纯铁 / 铜镍康铜 | $-40\sim +750\,^\circ\text{C}$ | $51.7\,\mu\text{V/}^\circ\text{C}$ | $\pm 1.5\,^\circ\text{C}$ 或 $\pm 0.004\lvert T \rvert$ | 注塑机老设备常用；潮湿环境铁极极易生锈断丝 |
| **E** | 镍铬 / 铜镍康铜 | $-200\sim +800\,^\circ\text{C}$ | **$60.9\,\mu\text{V/}^\circ\text{C}$** | $\pm 1.5\,^\circ\text{C}$ 或 $\pm 0.004\lvert T \rvert$ | 贱金属中塞贝克灵敏度最高、无磁性，适合微温差热流测量 |
| **S / R** | 铂铑 10%（或 13%）/ 高纯铂 | $0\sim +1600\,^\circ\text{C}$（$1768\,^\circ\text{C}$） | $6.0\,\mu\text{V/}^\circ\text{C}$ | $\pm 1.0\,^\circ\text{C}$ | 半导体扩散炉、玻璃窑炉标准传递级；**严禁接触金属蒸汽、氢气或硅还原气氛（铂中毒脆断）** |
| **B** | 铂铑 30% / 铂铑 6% | $+600\sim +1700\,^\circ\text{C}$（$1820\,^\circ\text{C}$） | $\approx 0.2\,\mu\text{V/}^\circ\text{C}$（室温） | $\pm 0.0025\lvert T \rvert$ | $0\sim 50\,^\circ\text{C}$ 内热电势极小（$< 2.5\,\mu\text{V}$），高温工业测温甚至无需冷端补偿！ |

---

## 2. 正确的电压域冷端补偿（CJC）与模拟前端防护设计

### 2.1 为什么“测出温差温度再加冷端温度”是原理性错误？

因为几乎所有热电偶的塞贝克系数 $S_{AB}(T) = \frac{dE_{AB}}{dT}$ 都随温度显著非线性变化！以 K 型热电偶为例，其在 $+30\,^\circ\text{C}$ 附近的灵敏度为 $40.8\,\mu\text{V/}^\circ\text{C}$，而在 $-150\,^\circ\text{C}$ 深冷区跌至仅 $22.0\,\mu\text{V/}^\circ\text{C}$。如果直接把 ADC 测得的负电压按 $0\,^\circ\text{C}$ 附近斜率查成温度，再简单加上 $+30\,^\circ\text{C}$ 冷端室温（即错用 $f_{E\to T}(V_{\text{ADC}}) + T_{\text{cj}}$），斜率失配会被直接放大为十几至二十几摄氏度的荒谬误差。

**唯一物理严密的冷端补偿（Cold-Junction Compensation, CJC）必须在毫伏电压域执行四步变换**：

```
[热电偶探头] ──► 差分EMI滤波 + 仪表放大/24-bit ΣΔ ADC ──► 测得电压 V_meas (mV) ────────► ( + ) ──► E_total (mV)
                                                                                         ▲         │
[紧贴端子的冷端传感器(PT100/数字硅温计)] ──► 测得冷端温度 T_cj (°C) ──► ITS-90 正向多项式 ──┘         ▼
                                                                   E_cj = f_{T->E}(T_cj)    ITS-90 逆向多项式
                                                                                           T_hot = f_{E->T}(E_total)
```

即严格依据热力学可加性恢复相对于 $0\,^\circ\text{C}$ 冰点的总电动势：

$$
E_{\text{total}} = V_{\text{meas}} + E_{AB}(T_{\text{cj}}), \qquad T_{\text{hot}} = E_{AB}^{-1}\left( E_{\text{total}} \right)
$$

### 2.2 抗工频干扰、断偶检测（Burnout Detection）与接地环路陷阱

工业现场长距离敷设的不锈钢铠装热电偶紧贴大功率加热丝与变频电机，模拟前端（AFE，如 TI `ADS1118` / `ADS1220` 或 ADI `MAX31856` / `AD7124`）必须解决三大硬件问题：

```
                     VDD (3.3V)
                         │
                    [ R_pull = 10 MΩ ] (微弱断偶上拉偏置, 或片上 100nA 断偶电流源)
                         │
TC+ o────[ R_f = 1kΩ ]───┼───┬───────────► ADC AIN_P
                         │   │
                      [C_cm] │ [C_diff = 100nF] (差分截止频率 f_diff ≈ 1/(2π·2kΩ·100nF) = 796 Hz,
                      (10nF) │                   比共模电容大 10 倍以上, 防止 C_cm 失配转差模!)
                        GND  │
                      [C_cm] │
                         │   │
TC- o────[ R_f = 1kΩ ]───┼───┴───────────► ADC AIN_N
                         │
                 [ R_bias = 1 MΩ ] ──► V_REF / 2 (为浮空探头提供输入共模偏置回归路径!)
```

1. **$C_{\text{diff}} \ge 10 \, C_{\text{cm}}$ 抗共模转差模滤波法则**：若两颗对地共模滤波电容 $C_{\text{cm}}$ 存在 $\pm 5\%$ 容差，线上 $50\text{ Hz}$ 共模干扰会被不对称分压直接转换成差模误差电压！并联一颗比 $C_{\text{cm}}$ 大 $10$ 倍以上的 C0G/X7R 跨接差分电容 $C_{\text{diff}}$（如 $100\text{ nF}$），可将容差不对称转化的差模工频纹波压低 $20$ 倍以上，再配合 $\Sigma\Delta$ ADC 内部数字滤波器在 $50\text{ Hz}/60\text{ Hz}$ 处的同步陷波（$-80\text{ dB}$ 抑制）。
2. **浮空热电偶必须提供共模偏置路径**：绝缘型（Ungrounded）热电偶与大地完全悬空；若直接连入仪表放大器或差分 ADC 而不给直流偏置回路，输入端静电累积会瞬间飘出运放共模输入电压范围导致读数锁死。必须通过高阻分压或芯片内置 `VBIAS`（$V_{\text{DD}}/2$）锚定共模电位。
3. **接地型探头（Grounded-Tip）与 `MAX31855` 的短路误报大坑**：为了追求毫秒级热响应，部分铠装探头将热电偶丝直接焊在不锈钢金属外壳尖端（外壳在设备上又接了保护地 PE）。若采集板电源地 `GND` 也连到了 PE，同时选用了内部将 `T-` 引脚接地的早期芯片（或地电位存在 $1.5\text{ V}$ 压差），就会形成强大的工频地环路电流烧毁引线，并在 `MAX31855` 上持续报 `SCG`（对地短路故障）！**现场使用接地型热电偶时，模拟前端必须采用带数字隔离器（如 `ISO7741`）加隔离 DC-DC 的全浮地隔离采集架构**。

---

## 3. 最小手算算例：深冷温区电压域 vs 温度域 CJC 误差对比与全链路精度预算

### 3.1 算例一：液氮冷链罐（$-150.0\,^\circ\text{C}$）下错误线性补偿造成的 $+16.6\,^\circ\text{C}$ 灾难

设某生物样本冷链监控节点采用 **K 型热电偶**监测深冷腔体，真实热端温度为 **$T_{\text{hot}} = -150.0\,^\circ\text{C}$**，而采集盒位于室内环境，接线端子等温块实测温度为 **$T_{\text{cj}} = +30.0\,^\circ\text{C}$**。

查阅 NIST ITS-90 K 型热电偶标准分度表：
- $E_K(-150.0\,^\circ\text{C}) = -4.913\text{ mV}$；
- $E_K(+30.0\,^\circ\text{C}) = +1.203\text{ mV}$。

因此无误差的 24-bit ADC 在端子处实际测得的物理差分电压为：

$$
V_{\text{meas}} = E_K(-150.0\,^\circ\text{C}) - E_K(+30.0\,^\circ\text{C}) = -4.913 - 1.203 = \mathbf{-6.116\text{ mV}}
$$

现在对比两种固件算法：
1. **错误做法 A（按室温灵敏度 $40.6\,\mu\text{V/}^\circ\text{C}$ 线性折算，或先对 $V_{\text{meas}}$ 查表再直接加 $+30.0\,^\circ\text{C}$）**：
   - 若直接用线性系数：$T_{\text{bad1}} = \frac{-6116\,\mu\text{V}}{40.6\,\mu\text{V/}^\circ\text{C}} + 30.0\,^\circ\text{C} = -150.64 + 30.0 = \mathbf{-120.6\,^\circ\text{C}}$（**严重偏高 $+29.4\,^\circ\text{C}$**！）；
   - 即便先将 $-6.116\text{ mV}$ 查 NIST 负温表（注：K 型在 $-218.2\,^\circ\text{C}$ 时输出 $-6.116\text{ mV}$！）再加上 $+30.0\,^\circ\text{C}$：$T_{\text{bad2}} = -218.2 + 30.0 = \mathbf{-188.2\,^\circ\text{C}}$（因为 $-200\,^\circ\text{C}$ 处斜率仅 $15.3\,\mu\text{V/}^\circ\text{C}$，反而**反向超调偏低 $-38.2\,^\circ\text{C}$**！）。
2. **正确做法 B（电压域四步 ITS-90 冷端补偿）**：
   - 第一步：由 $T_{\text{cj}} = +30.0\,^\circ\text{C}$ 代入正向多项式得 $E_{\text{cj}} = +1.203\text{ mV}$；
   - 第二步：电压域求和 $E_{\text{total}} = V_{\text{meas}} + E_{\text{cj}} = -6.116 + 1.203 = \mathbf{-4.913\text{ mV}}$；
   - 第三步：将 $-4.913\text{ mV}$ 代入 NIST ITS-90 负温区（$-200\sim 0\,^\circ\text{C}$）逆向八阶多项式，解出 **$T_{\text{hot}} = -150.02\,^\circ\text{C}$**（原理截断误差仅 $0.02\,^\circ\text{C}$！）。

### 3.2 算例二：PCB 热布局失误对整机测温误差的支配效应

对总热电势方程求偏导，可得冷端测温误差 $\Delta T_{\text{cj}}$ 传递到热端输出温度的放大系数：

$$
\Delta T_{\text{hot,CJC}} \approx \frac{S_{AB}(T_{\text{cj}})}{S_{AB}(T_{\text{hot}})} \Delta T_{\text{cj}}
$$

在常温至中高温区（$S_{AB}(T_{\text{cj}}) \approx S_{AB}(T_{\text{hot}})$），**冷端每测偏 $1\,^\circ\text{C}$，最终输出温度就至少偏 $1\,^\circ\text{C}$**（在 $-150\,^\circ\text{C}$ 深冷区放大比更是高达 $\frac{40.8}{22.0} = 1.85$ 倍！）。
如果工程师选用了失调仅 $5\,\mu\text{V}$（折合 $0.12\,^\circ\text{C}$）的顶级零漂移 ADC，却把一颗发热 $0.4\text{ W}$ 的 Wi-Fi 模组或 LDO 摆在距离热电偶芯片（如 `MAX31855` / `MAX31856`）仅 $12\text{ mm}$ 处，芯片内部硅温度计比外侧螺钉接线端子高出 $\Delta T_{\text{cj}} = +2.8\,^\circ\text{C}$，整机的真实测温误差立刻劣化至 **$> 3.0\,^\circ\text{C}$**！
- **PCB 布局铁律**：冷端传感器必须紧贴螺钉端子焊盘（间距 $< 3\text{ mm}$）并共享同一块双面实心孤岛铺铜（Isothermal Copper Island），且在这块等温铜岛与主板主发热区之间**铣出宽度 $1.5\sim 2.0\text{ mm}$ 的物理隔热槽（Thermal Relief Slot）**切断 FR-4 导热路径。

---

## 4. 参考固件实现：NIST ITS-90 全温区分段多项式 CJC 与 MAX31855 完整故障解码

以下 C 代码同时修正了开源社区在 `MAX31855` 驱动中最常犯的两个错误（未正确符号扩展 14-bit 负温度补码、只看 `D2` 开路位而漏检 `SCG`/`SCV` 短路故障位），并给出了完整的 NIST ITS-90 K 型电压域双向转换函数供高精度 24-bit ADC（如 `ADS1220`）直接调用：

```c
#include <stdint.h>
#include <stdbool.h>
#include <math.h>

/* 1. MAX31855 32-bit SPI 帧完整解析 (含 14-bit 有符号负温补码符号扩展与全部 3 类硬件故障标志) */
typedef enum {
    TC_OK         = 0x00,
    TC_ERR_OPEN   = 0x01, /* Bit 0 (OC):  热电偶断偶开路 */
    TC_ERR_SHORT_GND = 0x02, /* Bit 1 (SCG): 热电偶对 GND 短路 */
    TC_ERR_SHORT_VCC = 0x04  /* Bit 2 (SCV): 热电偶对 VCC 短路 */
} tc_fault_t;

uint8_t max31855_decode_frame(uint32_t spi_word32, float *out_hot_c, float *out_cj_c) {
    /* Bit 16 为总故障汇总位, 低 3 位为具体故障原因 */
    if (spi_word32 & 0x00010000UL) {
        return (uint8_t)(spi_word32 & 0x07UL);
    }

    /* 提取 D[15:4] 12-bit 有符号冷端温度 (0.0625 °C/LSB) */
    int16_t raw_cj = (int16_t)((spi_word32 >> 4) & 0x0FFFU);
    if (raw_cj & 0x0800) {
        raw_cj |= (int16_t)0xF000; /* 12-bit 二进制补码负数符号扩展! */
    }
    if (out_cj_c) *out_cj_c = (float)raw_cj * 0.0625f;

    /* 提取 D[31:18] 14-bit 有符号热端温度 (0.25 °C/LSB) */
    int16_t raw_hot = (int16_t)((spi_word32 >> 18) & 0x3FFFU);
    if (raw_hot & 0x2000) {
        raw_hot |= (int16_t)0xC000; /* 14-bit 负数符号扩展, 否则零下温度会变成 +3900°C! */
    }
    if (out_hot_c) *out_hot_c = (float)raw_hot * 0.25f;

    return TC_OK;
}

/* 2. NIST ITS-90 K型热电偶正向函数: 冷端温度 T_cj (-50 ~ +150 °C) -> 等效电动势 E_cj (mV) */
double type_k_temp_to_mv_its90(double t_c) {
    if (t_c >= 0.0) {
        /* NIST ITS-90 正温段 (0 ~ 1372 °C) 含指数修正项 a0*exp(a1*(T - a2)^2) */
        static const double c[10] = {
            -1.7600413686e-02,  3.8921204975e-02,  1.8558770032e-05, -9.9457592874e-08,
             3.1840945719e-10, -5.6072844889e-13,  5.6075059059e-16, -3.2020720003e-19,
             9.7151147152e-23, -1.2104721275e-26
        };
        double poly = c[9];
        for (int i = 8; i >= 0; i--) poly = poly * t_c + c[i];
        double exp_term = 0.118597600000 * exp(-1.1834320000e-04 * (t_c - 126.9686) * (t_c - 126.9686));
        return poly + exp_term;
    } else {
        /* NIST ITS-90 负温段 (-270 ~ 0 °C) */
        static const double cn[11] = {
             0.0000000000e+00,  3.9450128025e-02,  2.3622373598e-05, -3.2858906784e-07,
            -4.9904828777e-09, -6.7509059173e-11, -5.7410327428e-13, -3.1088872894e-15,
            -1.0451609365e-17, -1.9889266878e-20, -1.6322697486e-23
        };
        double poly = cn[10];
        for (int i = 9; i >= 0; i--) poly = poly * t_c + cn[i];
        return poly;
    }
}

/* 3. NIST ITS-90 K型逆向多项式: 补偿后总电动势 E_total (mV) -> 热端温度 (°C)
 * 覆盖 -200 °C (-5.891 mV) ~ +500 °C (20.644 mV), 原理逆向拟合误差 <= +/-0.05 °C
 */
double type_k_mv_to_temp_its90(double e_mv) {
    if (e_mv < 0.0) {
        /* -200 ~ 0 °C (-5.891 ~ 0.000 mV) */
        static const double d_neg[9] = {
            0.0000000e+00,  2.5173462e+01, -1.1662878e+00, -1.0833638e+00,
           -8.9773540e-01, -3.7342377e-01, -8.6632643e-02, -1.0450598e-02, -5.1920577e-04
        };
        double t = d_neg[8];
        for (int i = 7; i >= 0; i--) t = t * e_mv + d_neg[i];
        return t;
    } else {
        /* 0 ~ 500 °C (0.000 ~ 20.644 mV) */
        static const double d_pos[10] = {
            0.000000e+00,  2.508355e+01,  7.860106e-02, -2.503131e-01,  8.315270e-02,
           -1.228034e-02,  9.804036e-04, -4.413030e-05,  1.057734e-06, -1.052755e-08
        };
        double t = d_pos[9];
        for (int i = 8; i >= 0; i--) t = t * e_mv + d_pos[i];
        return t;
    }
}

double thermocouple_k_compensate(double adc_measured_mv, double cj_temp_c) {
    double e_total_mv = adc_measured_mv + type_k_temp_to_mv_its90(cj_temp_c);
    return type_k_mv_to_temp_its90(e_total_mv);
}
```

---

## 5. 参考文献

1. IEC 60584-1:2013, *Thermocouples — Part 1: EMF Specifications and Tolerances*, International Electrotechnical Commission, 2013.
2. Burns, G. W., Scroger, M. G., Strouse, G. F., et al., *Temperature-Electromotive Force Reference Functions and Tables for the Letter-Designated Thermocouple Types Based on the ITS-90*, NIST Monograph 175, National Institute of Standards and Technology, 1993.
3. Pollock, D. D., *Thermocouples: Theory and Properties*, CRC Press, 1991 (Thermodynamic Derivation of Seebeck Gradient Integral & Green-Rot / Short-Range Ordering Drift).
4. Analog Devices / Maxim Integrated, *MAX31855 Cold-Junction Compensated Thermocouple-to-Digital Converter Datasheet*, Rev. 4, 2015; & *MAX31856 Precision Thermocouple to Digital Converter with Linearization Datasheet*, Rev. 0, 2015.
5. Texas Instruments, *A Basic Guide to Thermocouple Measurements*, Application Report SBAA274A, 2018 (Differential RC Filter Sizing & Open-Thermocouple Burnout Bias Design).
