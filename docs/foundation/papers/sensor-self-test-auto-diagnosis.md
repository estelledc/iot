---
schema_version: '1.0'
id: sensor-self-test-auto-diagnosis
title: 传感器自测试与自动诊断功能实现
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - sensor-fault-detection-isolation
  - functional-safety-sil-iot
  - mems-accelerometer-adxl345
tags:
  - 自测试
  - BIST
  - 诊断覆盖率
  - 功能安全
  - WHO_AM_I
  - 传感器健康
  - SIL
---
# 传感器自测试与自动诊断功能实现

在无人值守的水利大坝监测、冷链药品储运或工业防爆阀控制节点中，最危险的故障从来不是传感器彻底断连（总线超时会立刻触发离线告警），而是**静默失效（Silent Failure）**：MEMS 悬臂梁因跌落冲击发生微粘连、采样寄存器卡死在上一帧合法数值，或者温湿度探头因结露腐蚀缓慢漂移。此时 I2C/SPI 通信完全正常、校验和全部通过，控制系统却在依据虚假的“正常读数”关闭泄洪闸或停止制冷。

传感器自测试（Built-In Self-Test, BIST）与自动诊断架构的目标，是在不依赖人工现场标定的前提下，通过物理层激励响应、总线完整性校验、信号合理性约束与异构冗余比对，将“危险未检出故障（Dangerous Undetected Failure, $\lambda_{\text{DU}}$）”转化为可定位、可安全降级的“危险已检出故障（Dangerous Detected Failure, $\lambda_{\text{DD}}$）”。

---

## 1. 故障分类与功能安全诊断覆盖率模型

### 1.1 传感器全链路典型故障模式

从敏感物理结构到 MCU 应用层变量，故障可能发生在四个层级：

```
[物理敏感结构] ──► [模拟前端 AFE / ADC] ──► [数字寄存器与总线] ──► [应用层物理量]
     │                     │                       │                    │
  悬臂梁断裂/粘连       基准源漂移/放大器饱和    焊接虚焊/位翻转/卡死   标定系数损坏/溢出
  加热器断路/中毒       多路复用器串扰           I2C 总线锁死(SDA拉低)  量纲与采样周期失配
```

单一检查手段只能覆盖局部层级：例如读取 `WHO_AM_I` 只能验证数字接口与芯片供电正常，对前端 MEMS 质量块卡死完全盲视；反之，上电执行一次静电自测试能确认机械结构完好，却无法捕获运行期焊接裂纹引起的间歇性总线位翻转。

### 1.2 诊断覆盖率（DC）与安全失效分数（SFF）

在 IEC 61508-2 与 ISO 26262-5 功能安全标准中，硬件随机失效按影响分为安全失效（$\lambda_{\text{S}}$）和危险失效（$\lambda_{\text{D}}$）。引入在线自动诊断后，危险失效进一步拆分为**已检出（$\lambda_{\text{DD}}$）**与**未检出（$\lambda_{\text{DU}}$）**两部分，失效效率单位通常采用 $\text{FIT}$（Failures In Time，$1\text{ FIT} = 10^{-9}\text{ h}^{-1}$，即每 $10^9$ 工作小时发生 1 次失效）。

**诊断覆盖率（Diagnostic Coverage, $\text{DC}$）**定义为可被自动诊断机制在故障容错时间间隔（FTTI）内检出的危险失效率占总危险失效率的比例：

$$
\text{DC} = \frac{\sum \lambda_{\text{DD}}}{\sum \lambda_{\text{D}}} = \frac{\sum \lambda_{\text{DD}}}{\sum \lambda_{\text{DD}} + \sum \lambda_{\text{DU}}}
$$

**安全失效分数（Safe Failure Fraction, $\text{SFF}$）**则衡量所有不会导致无预警危险输出的失效占比：

$$
\text{SFF} = \frac{\sum \lambda_{\text{S}} + \sum \lambda_{\text{DD}}}{\sum \lambda_{\text{S}} + \sum \lambda_{\text{DD}} + \sum \lambda_{\text{DU}}}
$$

IEC 61508-2 按诊断能力将 $\text{DC}$ 划分为四档，并与硬件故障裕度（Hardware Fault Tolerance, $\text{HFT}$）共同决定子系统可申报的最高安全完整性等级（SIL）：

| 诊断覆盖率等级 | $\text{DC}$ 范围 | 典型单通道传感器（$\text{HFT}=0$，Type B 复杂器件）可支撑上限 | 典型组合手段 |
| :--- | :--- | :--- | :--- |
| 无诊断（None） | $\text{DC} < 60\%$ | 仅非安全监控，不满足 SIL 1（若 $\text{SFF}<60\%$） | 仅依靠超时判断 |
| 低（Low） | $60\% \le \text{DC} < 90\%$ | SIL 1（要求 $60\% \le \text{SFF} < 90\%$） | `WHO_AM_I` + 边界检查 + 变化率卡死检测 |
| 中（Medium） | $90\% \le \text{DC} < 99\%$ | SIL 2（要求 $90\% \le \text{SFF} < 99\%$） | 周期物理 BIST + 帧 CRC + 电源电压监控 + 异构互校 |
| 高（High） | $\text{DC} \ge 99\%$ | SIL 3（通常需 $\text{HFT} \ge 1$ 双通道独立冗余比较） | 双异构通道交叉表决 + 连续在线激励 BIST |

---

## 2. 芯片内建物理自测试（BIST）原理与陷阱

真正的物理 BIST 不局限于数字逻辑扫描，而是在芯片内部直接对敏感结构施加已知物理或电学激励，验证**“物理微结构 → 换能器 → 电荷/电压放大器 → ADC → 数据寄存器”**整条信号链是否畅通。

### 2.1 MEMS 加速度计静电驱动自测试

电容式 MEMS 加速度计包含由弹性折叠梁（刚度系数为 $k$）悬挂的可动质量块（质量为 $m$）。除了差分检测电容极板外，芯片内部还集成了一组独立的**自测试驱动电极（Self-Test Actuation Electrodes）**。

```
      固定检测极板 (+)
   ───────────────────────
          ▲  电容间隙 d0 - Δx
   ┌──────┴──────────────┐
~~~┤  可动质量块 m (弹性梁 k)  ├───◄── 静电自测试极板施加 V_ST
   └──────┬──────────────┘          产生静电力 F_e = k · Δx
          ▼  电容间隙 d0 + Δx
   ───────────────────────
      固定检测极板 (-)
```

当自测试控制位置位时，芯片向自测试电极施加直流偏置电压 $V_{\text{ST}}$，平板电容极板间产生静电吸引力 $F_e$：

$$
F_e = \frac{1}{2} \left\lvert \frac{\partial C_{\text{ST}}}{\partial x} \right\rvert V_{\text{ST}}^2 = \frac{\varepsilon_0 A_{\text{ST}} V_{\text{ST}}^2}{2 d_{\text{ST}}^2}
$$

在静力平衡下，静电力克服折叠梁弹性恢复力 $k \Delta x$，使质量块产生确定性位移 $\Delta x = F_e / k$，等效于在敏感轴上叠加了一个虚拟加速度增量 $\Delta a_{\text{ST}}$：

$$
\Delta a_{\text{ST}} = \frac{F_e}{m} = \frac{\varepsilon_0 A_{\text{ST}}}{2 m d_{\text{ST}}^2} V_{\text{ST}}^2
$$

从上式可以直接推导出两条关键工程约束：

1. **自测试响应与供电电压平方成正比（$\Delta a_{\text{ST}} \propto V_{\text{DD}}^2$）**：以 Analog Devices ADXL345 为例，数据手册基准自测试限值在 $V_S = 2.5\text{ V}$ 下标定；当系统采用 $V_S = 3.3\text{ V}$ 供电时，静电力放大至 $(3.3 / 2.5)^2 \approx 1.74$ 倍（手册实测修正系数为 $1.77$），固件必须乘以对应的电压比例因子，否则会把完好芯片误判为超上限故障。
2. **严禁使用对称零均值区间判定（`abs(delta) < limit` 致命漏洞）**：若悬臂梁发生粘连（Stiction）或信号链断路，开启自测试前后的读数差值 $\Delta = x_{\text{ST\_ON}} - x_{\text{ST\_OFF}} \approx 0$。若代码写成 `delta > -105 && delta < 105`，$\Delta = 0$ 会直接通过测试！正确的判定区间必须是**严格非零的单侧有界窗口** $[\Delta_{\min}, \Delta_{\max}]$。

### 2.2 热学与气体传感器的电热激励 BIST

对于没有可动机械结构的传感器，BIST 通常通过片上微加热器（Micro-hotplate）注入热脉冲来检验敏感层活性：

- **温湿度传感器（如 Sensirion SHT3x / SHT4x）**：开启内置数十毫瓦加热器 $0.5\sim 1\text{ s}$。正常情况下，片上温度读数应上升 $\Delta T \ge +1.5\,^\circ\text{C}$，同时相对湿度读数因饱和水汽压升高而反向下降 $\Delta \text{RH} < -3\%$。若温度不升，说明加热器或测温二极管损坏；若温度上升但湿度毫不动弹，说明高分子感湿电容层已完全失效或被油污封死。
- **MOX 金属氧化物气体传感器（如 Bosch BME680）**：在加热步进切换期间监测微热板电阻 $R_{\text{heat}}$ 与敏感层基线阻值变化率，可在 $50\text{ ms}$ 内识别加热丝断路、微热板悬浮膜破裂或硅氧烷中毒引起的灵敏度丧失。

---

## 3. 数字链路、信号合理性与异构冗余诊断

物理 BIST 执行期间会污染正常测量输出（需挂起控制环路数十毫秒），不宜每个采样周期都运行。工程上采用**高频轻量级在线校验 + 低频侵入式物理 BIST** 的分层架构。

### 3.1 总线与寄存器级健康校验

1. **身份与配置回读校验（Register Readback）**：不仅上电检查 `WHO_AM_I`（如 Bosch BME280 寄存器 `0xD0` 固定为 `0x60`），在强电磁干扰（EMI）现场还应周期回读量程、滤波带宽与中断使能寄存器，防止静电放电（ESD）软复位导致传感器悄然退回默认睡眠态或默认 $\pm 2\,g$ 量程。
2. **转换状态机监控**：以 BME280 为例，状态寄存器 `0xF3` 的 `bit 3`（`measuring`）在温压湿 ADC 转换期间置 `1`，`bit 0`（`im_update`）在 NVM 校准补偿系数拷贝至映像寄存器期间置 `1`。若连续轮询超过最大转换时间上限（如 $t_{\text{meas,max}} = 112.8\text{ ms}$ @ $16\times$ 过采样）后 `measuring` 仍卡在 `1`，或 `im_update` 异常置位，即可判定内部状态机死锁。
3. **传输层 CRC 校验**：Sensirion SHT3x/SCD4x 等传感器每 2 字节数据附带 1 字节 CRC-8（多项式 $0x31$，初值 $0x\text{FF}$），可将 I2C 总线毛刺引起的单字节/双字节错码漏检率压低至 $2^{-8} \approx 0.39\%$ 以下。

### 3.2 时间序列信号级合理性检验（Plausibility Check）

| 检验算子 | 数学判据 | 可捕获的故障模式 | 参数整定边界与误报风险 |
| :--- | :--- | :--- | :--- |
| **物理硬量程与轨饱和** | $x_k \notin [X_{\text{phy,min}}, X_{\text{phy,max}}]$ 或 $\text{ADC}_k \in \{0, 2^N-1\}$ | 断线开路、对地/对电源短路、放大器削顶 | 阈值须留出正常极限裕量；12-bit ADC 通常将 $\le 4$ 与 $\ge 4091$ 划为轨饱和区 |
| **转换速率限制（Rate-of-Change）** | $\lvert x_k - x_{k-1} \rvert / \Delta t > R_{\max}$ | 电源尖峰耦合、EMI 脉冲跳变、多路切换残余电荷 | $R_{\max}$ 由被测对象热容/机械惯性决定（如大体积水箱水温 $\lvert dT/dt \rvert < 0.5\,^\circ\text{C/s}$） |
| **零方差卡死检测（Stuck-at）** | 连续 $M$ 帧 $\sigma^2(x_{k-M+1:k}) = 0$ | 数字输出锁存器死锁、FIFO 指针停滞、总线读回缓存旧值 | 高分辨率传感器总有 $\ge 1\text{ LSB}$ 热噪声抖动；若低分辨率量化步长过大，稳态易误报卡死 |
| **异构解析冗余（Analytical Redundancy）** | $\lvert x^{(A)}_k - f(x^{(B)}_k) \rvert > \varepsilon_{\text{tol}}$ | 共因温度漂移、催化剂老化、缓慢零点偏移 | 例：NTC 热敏电阻与 MCU 内部硅带隙温度计比对；气压计高度变化率与 IMU 垂向积分交叉校验 |

---

## 4. 最小手算算例：覆盖率核算与 ADXL345 自测试阈值推导

### 4.1 算例一：单通道工业压力监测节点 SIL 2 诊断覆盖率核算

设某水库闸门静水压力变送前端的硬件随机失效率经 FMEDA（失效模式、影响及诊断分析）拆解如下：

- 安全失效率 $\sum \lambda_{\text{S}} = 120\text{ FIT}$；
- 危险总失效率 $\sum \lambda_{\text{D}} = 250\text{ FIT}$，分布于四类互不重叠的危险失效子集：
    1. 压阻惠斯通电桥开路/断桥：$\lambda_{\text{D1}} = 90\text{ FIT}$；
    2. 仪表放大器基准源偏移与增益温漂超差：$\lambda_{\text{D2}} = 70\text{ FIT}$；
    3. SPI 接口与寄存器配置软错误/卡死：$\lambda_{\text{D3}} = 50\text{ FIT}$；
    4. 导压膜片塑性变形引起的缓慢零点漂移：$\lambda_{\text{D4}} = 40\text{ FIT}$。

**方案 A（无主动诊断，仅靠 SPI 通信超时）**：只能检出 $\lambda_{\text{D3}}$ 中彻底无响应的 $30\text{ FIT}$，则 $\sum \lambda_{\text{DD}} = 30\text{ FIT}$，$\sum \lambda_{\text{DU}} = 220\text{ FIT}$：

$$
\text{DC}_A = \frac{30}{250} = 12.0\%, \quad \text{SFF}_A = \frac{120 + 30}{120 + 250} = 40.5\% \quad (\text{不满足 SIL 1})
$$

**方案 B（引入组合自动诊断）**：
1. 电桥偏置电流脉冲 BIST + ADC 轨饱和检测：检出 $\lambda_{\text{D1}}$ 的 $98\%$（$\lambda_{\text{DD1}} = 88.2\text{ FIT}$）；
2. 片上已知精密分压基准切入 AFE 校准通道：检出 $\lambda_{\text{D2}}$ 的 $92\%$（$\lambda_{\text{DD2}} = 64.4\text{ FIT}$）；
3. SPI CRC-8 + 寄存器周期回读 + 零方差卡死检测：检出 $\lambda_{\text{D3}}$ 的 $98\%$（$\lambda_{\text{DD3}} = 49.0\text{ FIT}$）；
4. 与辅通道低成本电容液位开关在高低水位锚点交叉比对：检出 $\lambda_{\text{D4}}$ 的 $66\%$（$\lambda_{\text{DD4}} = 26.4\text{ FIT}$）。

汇总已检出与未检出危险失效率：

$$
\sum \lambda_{\text{DD}} = 88.2 + 64.4 + 49.0 + 26.4 = 228.0\text{ FIT}
$$

$$
\sum \lambda_{\text{DU}} = 250 - 228.0 = 22.0\text{ FIT}
$$

计算组合诊断覆盖率与安全失效分数：

$$
\text{DC}_B = \frac{228.0}{250} = 91.2\% \in [90\%, 99\%) \quad (\text{中等诊断覆盖率 Medium})
$$

$$
\text{SFF}_B = \frac{120 + 228.0}{120 + 250} = \frac{348.0}{370} = 94.1\% \in [90\%, 99\%)
$$

同时每小时危险失效概率 $\text{PFH} \approx \lambda_{\text{DU}} = 2.2 \times 10^{-8}\text{ h}^{-1} < 10^{-7}\text{ h}^{-1}$，满足 IEC 61508 高需求模式下 SIL 2 的硬件随机失效指标要求。

### 4.2 算例二：ADXL345 在 $3.3\text{ V}$ 供电下的三维静电自测试窗口手算

查阅 ADXL345 数据手册（Rev. G, Table 1 与 Table 15），在全分辨率模式（`FULL_RES = 1`，比例因子约 $3.9\text{ mg/LSB}$，即 $256\text{ LSB}/g$）且基准供电 $V_S = 2.5\text{ V}$ 时，开启 `SELF_TEST` 前后的输出变化量合格范围为：

- X 轴：$+50 \le \Delta X_{2.5\text{V}} \le +540\text{ LSB}$
- Y 轴：$-540 \le \Delta Y_{2.5\text{V}} \le -50\text{ LSB}$（注意 Y 轴静电力方向为负！）
- Z 轴：$+75 \le \Delta Z_{2.5\text{V}} \le +875\text{ LSB}$

当目标电路板采用 $V_S = 3.3\text{ V}$ 给 ADXL345 供电时，查阅手册 Table 15 给定 $3.3\text{ V}$ 对应的静电自测试电压比例系数 $K_V = 1.77$（Z 轴为 $1.47$）：

1. **X 轴 $3.3\text{ V}$ 合格窗口**：

    $$\Delta X_{\min} = \lfloor 50 \times 1.77 \rfloor = +88\text{ LSB}, \quad \Delta X_{\max} = \lceil 540 \times 1.77 \rceil = +956\text{ LSB}$$

2. **Y 轴 $3.3\text{ V}$ 合格窗口**：

    $$\Delta Y_{\min} = \lfloor -540 \times 1.77 \rfloor = -956\text{ LSB}, \quad \Delta Y_{\max} = \lceil -50 \times 1.77 \rceil = -88\text{ LSB}$$

3. **Z 轴 $3.3\text{ V}$ 合格窗口**：

    $$\Delta Z_{\min} = \lfloor 75 \times 1.47 \rfloor = +110\text{ LSB}, \quad \Delta Z_{\max} = \lceil 875 \times 1.47 \rceil = +1286\text{ LSB}$$

若某次跌落冲击后实测 $\Delta X = +12\text{ LSB}$（质量块被微粒卡住），由于 $+12 \notin [+88, +956]$，固件将立即捕获机械卡滞故障。

---

## 5. 参考固件实现：ADXL345 物理自测试与在线诊断状态机

以下 C 代码给出了修正后的 ADXL345 三轴静电 BIST（严格适配 $3.3\text{ V}$ 全分辨率单侧非零窗口与建立时间）及带去抖计数器的周期诊断逻辑：

```c
#include <stdint.h>
#include <stdbool.h>
#include <stdlib.h>

#define ADXL345_I2C_ADDR       0x53
#define ADXL345_REG_DEVID      0x00  /* 固定返回 0xE5 */
#define ADXL345_REG_BW_RATE    0x2C
#define ADXL345_REG_POWER_CTL  0x2D
#define ADXL345_REG_DATA_FMT   0x31
#define ADXL345_REG_DATAX0     0x32

/* 3.3V 供电、FULL_RES=1 (3.9 mg/LSB) 下的自测试合格窗口 (ADXL345 Rev.G Table 1 & 15) */
#define ST_X_MIN_LSB   (88)
#define ST_X_MAX_LSB   (956)
#define ST_Y_MIN_LSB   (-956)
#define ST_Y_MAX_LSB   (-88)
#define ST_Z_MIN_LSB   (110)
#define ST_Z_MAX_LSB   (1286)

typedef enum {
    DIAG_OK              = 0x00,
    DIAG_ERR_BUS_DEVID   = 0x01,
    DIAG_ERR_BIST_MECH   = 0x02,
    DIAG_ERR_RANGE_SAT   = 0x04,
    DIAG_ERR_STUCK_AT    = 0x08,
    DIAG_ERR_SLEW_RATE   = 0x10
} sensor_diag_flags_t;

typedef struct {
    int16_t  prev_sample;
    uint16_t stuck_counter;
    uint16_t fault_debounce;
    uint8_t  active_flags;
} diag_monitor_t;

/* 外部平台提供的硬件抽象接口 */
extern bool i2c_read_regs(uint8_t addr, uint8_t reg, uint8_t *buf, uint16_t len);
extern bool i2c_write_reg(uint8_t addr, uint8_t reg, uint8_t val);
extern void platform_delay_ms(uint32_t ms);

static bool adxl345_sample_avg(int32_t *avg_x, int32_t *avg_y, int32_t *avg_z, uint16_t n) {
    int64_t sx = 0, sy = 0, sz = 0;
    uint8_t raw[6];
    for (uint16_t i = 0; i < n; i++) {
        if (!i2c_read_regs(ADXL345_I2C_ADDR, ADXL345_REG_DATAX0, raw, 6)) {
            return false;
        }
        sx += (int16_t)((uint16_t)raw[1] << 8 | raw[0]);
        sy += (int16_t)((uint16_t)raw[3] << 8 | raw[2]);
        sz += (int16_t)((uint16_t)raw[5] << 8 | raw[4]);
        platform_delay_ms(3); /* ODR=400Hz 时采样周期 2.5ms */
    }
    *avg_x = (int32_t)(sx / n);
    *avg_y = (int32_t)(sy / n);
    *avg_z = (int32_t)(sz / n);
    return true;
}

/* 侵入式三轴静电 BIST：仅在系统上电或控制环路挂起窗口调用 */
uint8_t adxl345_run_bist_3v3(void) {
    uint8_t devid = 0;
    if (!i2c_read_regs(ADXL345_I2C_ADDR, ADXL345_REG_DEVID, &devid, 1) || devid != 0xE5) {
        return DIAG_ERR_BUS_DEVID;
    }

    /* 手册要求自测试在 ODR >= 100Hz (此处设 400Hz: 0x0C)、FULL_RES=1、+/-16g (0x0B) 下执行 */
    i2c_write_reg(ADXL345_I2C_ADDR, ADXL345_REG_BW_RATE, 0x0C);
    i2c_write_reg(ADXL345_I2C_ADDR, ADXL345_REG_DATA_FMT, 0x0B);
    i2c_write_reg(ADXL345_I2C_ADDR, ADXL345_REG_POWER_CTL, 0x08);
    platform_delay_ms(10);

    int32_t x_off, y_off, z_off, x_on, y_on, z_on;
    if (!adxl345_sample_avg(&x_off, &y_off, &z_off, 32)) {
        return DIAG_ERR_BUS_DEVID;
    }

    /* 置位 DATA_FORMAT bit7 (SELF_TEST = 1)，等待至少 4 个采样周期建立机械稳态 */
    i2c_write_reg(ADXL345_I2C_ADDR, ADXL345_REG_DATA_FMT, 0x8B);
    platform_delay_ms(15);

    if (!adxl345_sample_avg(&x_on, &y_on, &z_on, 32)) {
        i2c_write_reg(ADXL345_I2C_ADDR, ADXL345_REG_DATA_FMT, 0x0B);
        return DIAG_ERR_BUS_DEVID;
    }

    /* 恢复正常测量模式并等待静电释放 */
    i2c_write_reg(ADXL345_I2C_ADDR, ADXL345_REG_DATA_FMT, 0x0B);
    platform_delay_ms(15);

    int32_t dx = x_on - x_off;
    int32_t dy = y_on - y_off;
    int32_t dz = z_on - z_off;

    bool x_ok = (dx >= ST_X_MIN_LSB) && (dx <= ST_X_MAX_LSB);
    bool y_ok = (dy >= ST_Y_MIN_LSB) && (dy <= ST_Y_MAX_LSB);
    bool z_ok = (dz >= ST_Z_MIN_LSB) && (dz <= ST_Z_MAX_LSB);

    return (x_ok && y_ok && z_ok) ? DIAG_OK : DIAG_ERR_BIST_MECH;
}

/* 非侵入式逐帧信号合理性监控 */
uint8_t sensor_online_plausibility_step(diag_monitor_t *mon, int16_t sample,
                                        int16_t min_lim, int16_t max_lim,
                                        int16_t max_step_delta, uint16_t stuck_limit) {
    uint8_t step_flags = DIAG_OK;

    if (sample <= min_lim || sample >= max_lim) {
        step_flags |= DIAG_ERR_RANGE_SAT;
    }
    if (abs((int32_t)sample - (int32_t)mon->prev_sample) > max_step_delta) {
        step_flags |= DIAG_ERR_SLEW_RATE;
    }
    if (sample == mon->prev_sample) {
        if (++mon->stuck_counter >= stuck_limit) {
            step_flags |= DIAG_ERR_STUCK_AT;
        }
    } else {
        mon->stuck_counter = 0;
    }

    mon->prev_sample = sample;

    /* 连续 3 帧异常才置位外部故障输出，抑制单次射频耦合毛刺误跳闸 */
    if (step_flags != DIAG_OK) {
        if (mon->fault_debounce < 3) mon->fault_debounce++;
        if (mon->fault_debounce >= 3) mon->active_flags |= step_flags;
    } else if (mon->fault_debounce > 0) {
        mon->fault_debounce--;
    }
    return mon->active_flags;
}
```

---

## 6. 失效边界与工程代价

1. **BIST 期间的动态振动混叠失效**：MEMS 静电自测试本质上是做差分测量 $\Delta = (a_{\text{ext}}(t_2) + a_{\text{ST}}) - a_{\text{ext}}(t_1)$。如果传感器安装在正在剧烈振动的电机外壳上，外部加速度 $a_{\text{ext}}$ 在前后两次 $96\text{ ms}$ 平均窗口内的均值漂移可能超过 $\pm 0.5\,g$，直接导致正常传感器 BIST 误报失败。因此物理 BIST 只能在设备停机稳态窗口运行，或先判断采样方差 $\sigma^2 < \sigma_{\text{quiet}}^2$ 再启动。
2. **模拟前端与封装耦合盲区**：气压计、湿度计或麦克风即使片上电学自测试 100% 通过，若防水透气膜（ePTFE）被泥浆彻底糊死，传感器内部腔体与外界大气压/水汽隔离，输出依然连续、平滑且噪声正常，单传感器任何自测试都无法发现**导压/透气通道堵塞**，必须依赖多传感器空间相关性或动态事件响应特征诊断。
3. **共因失效（Common-Cause Failure, CCF）击穿同构冗余**：两颗同型号传感器共用同一路 LDO 供电和同一条 I2C 总线时，一旦 LDO 输出电压跌落至欠压边缘（如 $1.65\text{ V}$）或 PCB 局部凝露漏电，两颗芯片会向同一方向产生高度一致的偏移，差值校验 $|x_A - x_B| \le \varepsilon$ 完全失效。高安全等级系统必须采用独立电源轨与不同物理原理的**异构冗余**（IEC 61508-6 $\beta$-factor 模型）。
4. **功耗与响应盲区开销**：SHT3x 开启微加热器自检期间瞬时电流高达 $10\sim 15\text{ mA}$，且加热后芯片热容需要 $30\sim 60\text{ s}$ 冷却才能恢复真实环境温度测量。纽扣电池供电节点不能高频触发加热 BIST，通常仅在结露告警或每周定时维护窗口执行。

---

## 参考文献

1. IEC 61508-2:2010, *Functional Safety of Electrical/Electronic/Programmable Electronic Safety-Related Systems — Part 2: Requirements for E/E/PE Safety-Related Systems* (Annex A, Table A.1–A.14 Diagnostic Coverage).
2. ISO 26262-5:2018, *Road Vehicles — Functional Safety — Part 5: Product Development at the Hardware Level*.
3. Analog Devices, *ADXL345: 3-Axis, ±2 g/±4 g/±8 g/±16 g Digital Accelerometer Data Sheet*, Rev. G, 2022 (Self-Test Section & Table 15 Self-Test Scale Factors).
4. Bosch Sensortec, *BME280: Combined Humidity and Pressure Sensor Data Sheet*, Document BST-BME280-DS002-15, Rev. 1.23, 2022 (Section 5.4.4 Register `0xF3` Status).
5. Sensirion AG, *SHT3x-DIS Humidity and Temperature Sensor Datasheet*, Version 7, 2022 (Heater Plausibility Test & CRC-8 Checksum Specification).
