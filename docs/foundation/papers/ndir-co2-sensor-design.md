---
schema_version: '1.0'
id: ndir-co2-sensor-design
title: NDIR 红外 CO2 传感器光路设计与标定
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 15
prerequisites:
  - mox-metal-oxide-gas-sensor
  - electrochemical-gas-sensor-principle
tags:
  - NDIR
  - CO2
  - 红外传感
  - Beer-Lambert
  - 标定
  - IAQ
  - HVAC
---
# NDIR 红外 CO2 传感器光路设计与标定

在楼宇暖通空调按需新风控制（Demand-Controlled Ventilation, DCV）、现代设施农业温室二氧化碳气肥闭环调控以及地下冷库/发酵车间缺氧窒息安全监测中，金属氧化物（MOX）传感器对最高氧化态的 $\text{CO}_2$ 分子完全无化学氧化还原响应（所谓“$\text{eCO}_2$”仅是人体 VOC 的经验换算，详见 [金属氧化物半导体气体传感器选择性改进](mox-metal-oxide-gas-sensor.md)），而室温液态电化学元件（对照 [电化学气体传感器三电极原理](electrochemical-gas-sensor-principle.md)）难以稳定测量呈化学惰性的二氧化碳。非色散红外（Non-Dispersive Infrared, NDIR）与衍生的光声光谱（Photoacoustic NDIR）直接锁定 $\text{O=C=O}$ 分子的 $4.26\,\mu\text{m}$ 基频振动红外吸收谱线，实现不消耗任何化学试剂、寿命逾 $10\text{–}15$ 年的物理专一定量测量。然而在真实工程落地中，单通道光路难敌白炽灯丝老化漂移，高原低气压会导致未补偿读数系统性低估 $20\%\text{–}35\%$，而**在密闭农业温室或 24 小时有人值守机房中盲目保持出厂默认开启的 ABC（自动基线校准）功能，更会酿成读数腰斩与钢瓶过量补气中毒的严重控制事故**[1][2]。

---

## 1. 红外分子振动吸收、比尔-朗伯定律与双通道消共模手算

### 1.1 $4.26\,\mu\text{m}$ 吸收窗口与双波长光学拓扑

线性对称三原子分子 $\text{O=C=O}$ 的反对称伸缩振动模态（$\nu_3$ 基频带，波数 $2349\,\text{cm}^{-1}$）具有极强的偶极矩变化，在波长 **$\lambda_{\text{sig}} = 4.26\,\mu\text{m}$** 处呈现陡峭的红外特征吸收峰，且恰好避开了水蒸气（主吸收带位于 $2.7\,\mu\text{m}$ 与 $5.5\text{–}7.5\,\mu\text{m}$）和甲烷（$3.31\,\mu\text{m}$）的强吸收区。“非色散（Non-Dispersive）”指光路中不使用昂贵笨重的光栅或棱镜分光，而是直接在红外探测器前端贴装半高全宽（FWHM）仅 $100\text{–}180\,\text{nm}$ 的法布里-珀罗窄带干涉滤光片[1]：

```text
[双通道折叠反射镀金光腔 NDIR 架构 (如 Senseair S8 / Sensirion SCD30)]
  脉冲调制红外热光源 ──> 镀金漫反射/镜面折叠气室 (有效光程 L = 3~20 cm) ──┬──> [4.26 μm 滤光片 + 热电堆] -> V_sig (受 CO2 吸收 + 老化衰减)
  (0.5~2 Hz 方波驱动)      ↑↑ ePTFE 防尘透气扩散膜进气口 ↑↑              └──> [3.91 μm 滤光片 + 热电堆] -> V_ref (无气体吸收! 仅测光源老化与灰尘)
```

在单色平行光假设下，穿过有效光程为 $L$、体积分数浓度为 $c$（单位：$\text{ppm}$）的待测气室后，透射光强 $I$ 服从**比尔-朗伯定律（Beer-Lambert Law）**：

$$I(c) = I_0 \, e^{-\alpha c L}$$

式中 $I_0$ 为零气（纯氮气 $\text{N}_2$，$c=0$）下的初始入射光强，$\alpha$ 为该滤光片通带等效吸收系数（单位：$\text{ppm}^{-1}\cdot\text{cm}^{-1}$）。（注：由于 $4.26\,\mu\text{m}$ 带内包含数十条精细振转谱线，窄带滤光片未能完全分辨单根谱线中心饱和与翼部透射，宽量程 $0\text{–}40000\,\text{ppm}$ 精确标定常在指数上引入修正幂次 $n \approx 0.75\text{–}0.95$，即 $I = I_0 \exp(-\alpha (c L)^n)$[1]。）

### 1.2 双通道（$4.26\,\mu\text{m} / 3.91\,\mu\text{m}$）消除光源老化与灰尘共模漂移不跳步手算

为什么工业级 HVAC 与温室控制严禁选用极低价的“单通道无参考且强依赖短周期 ABC”传感器，而优先采用**双波长双通道架构**（信号通道 $\lambda_{\text{sig}} = 4.26\,\mu\text{m}$，参考通道选在旁边没有任何常见大气成分吸收的干净窗口 $\lambda_{\text{ref}} = 3.91\,\mu\text{m}$）？下面用一组具体数字手算服役两年后的漂移账本：

设折叠光腔有效光程 $L = 6.0\,\text{cm}$，通带等效吸收系数 $\alpha = 3.80 \times 10^{-5}\,\text{ppm}^{-1}\cdot\text{cm}^{-1}$（乘积 $\alpha L = 2.28 \times 10^{-4}\,\text{ppm}^{-1}$）。房间内真实二氧化碳浓度为 **$c_{\text{true}} = 1000\,\text{ppm}$**：
- 新出厂清洁状态下（共模衰减因子 $\eta_{\text{cm}} = 1.000$），$1000\,\text{ppm}$ 气体的物理红外透射率为：

    $$T_{\text{gas}}(1000\,\text{ppm}) = e^{-2.28 \times 10^{-4} \times 1000} = e^{-0.2280} = \mathbf{0.79612} \quad (\text{即被 }\text{CO}_2\text{ 吸收了 } 20.39\% \text{ 的光能量})$$

    设新机零气标定信号与参考电压分别为 $V_{\text{sig},0}$ 与 $V_{\text{ref},0}$，出厂存储双通道零气比值基准 $K_0 = V_{\text{sig},0} / V_{\text{ref},0}$。

- **服役 2 年后的物理退化**：微型白炽钨丝灯玻壳轻微发黑加上镀金光腔附着微米气溶胶薄尘，使到达终端的总红外辐射通量在 $3.9\text{–}4.3\,\mu\text{m}$ 邻近波段发生了 **$-5.0\%$ 的共模衰减**（即 $\eta_{\text{cm}} = 0.950$）：
    1. **单通道传感器的灾难性漂移**（无 $3.91\,\mu\text{m}$ 参考探头，只能拿当前实测 $V_{\text{sig}} = \eta_{\text{cm}} T_{\text{gas}} V_{\text{sig},0} = 0.950 \times 0.79612 \, V_{\text{sig},0} = 0.75631 \, V_{\text{sig},0}$ 与两年前烧在 Flash 里的固定 $V_{\text{sig},0}$ 做除法）：

        $$c_{\text{single}} = -\frac{1}{\alpha L} \ln\!\left(\frac{V_{\text{sig}}}{V_{\text{sig},0}}\right) = -\frac{\ln(0.75631)}{2.28 \times 10^{-4}} = \frac{0.27930}{2.28 \times 10^{-4}} = \mathbf{1225\,\text{ppm}}$$

        仅仅 **$5\%$ 的光源正常老化**就凭空捏造出 **$+225\,\text{ppm}$ 的永久正向误差**（若是光程更短为 $2.5\,\text{cm}$ 的微型腔体，$\alpha L = 9.5\times 10^{-5}$，同样 $5\%$ 光强衰减导致的浓度漂移更高达 **$+540\,\text{ppm}$**！）。
    2. **双通道比值运算的共模抵消**：同一壳体内的 $3.91\,\mu\text{m}$ 参考热电堆不受 $\text{CO}_2$ 吸收，同步衰减至 $V_{\text{ref}} = \eta_{\text{cm}} V_{\text{ref},0} = 0.950 \, V_{\text{ref},0}$。固件计算归一化双通道透射比：

        $$T_{\text{meas}} = \frac{V_{\text{sig}} / V_{\text{ref}}}{K_0} = \frac{(0.950 \times 0.79612 \, V_{\text{sig},0}) / (0.950 \, V_{\text{ref},0})}{V_{\text{sig},0} / V_{\text{ref},0}} = \mathbf{0.79612}$$

        共模老化与灰尘散射因子 $0.950$ 在分子分母中精确约除，反解得 $c_{\text{dual}} = -\frac{\ln(0.79612)}{2.28\times 10^{-4}} = \mathbf{1000\,\text{ppm}}$！（注意双通道仍有残余慢漂边界：若灯丝色温改变导致黑体光谱斜率微倾使 $4.26\,\mu\text{m}$ 与 $3.91\,\mu\text{m}$ 衰减差出 $0.3\%$，仍会留下约 $\pm 15\text{–}30\,\text{ppm}$/年的极慢残差。）

### 1.3 理想气体状态方程与高海拔气压低估修正

NDIR 光腔实际测量的是单位体积内的 **$\text{CO}_2$ 分子绝对数密度** $n_{\text{CO}_2} = \frac{P \cdot c}{k_B T}$（外加压力展宽谱线效应），而非摩尔混合比 $\text{ppm}$！当把在海平面（$P_0 = 1013.25\,\text{hPa}$）标定的 NDIR 传感器直接拿到海拔 $1900\,\text{m}$ 的昆明（当地大气压 $P \approx 805\,\text{hPa}$）或海拔 $3650\,\text{m}$ 的拉萨（$P \approx 652\,\text{hPa}$）而不写入当地气压补偿时，气室内总分子数变稀，红外吸收随之减弱：在一阶理想气体密度加上洛伦兹碰撞压力展宽修正下（综合气压比例系数约为 $(P / P_0)^{1.0\sim 1.4}$），昆明现场真实 $1000\,\text{ppm}$ 浓度会被直接低估为 **$730\text{–}795\,\text{ppm}$**，拉萨更会被严重低估超过 **$-35\%$**！专业方案必须外挂一颗 MEMS 气压计（如 BMP390）周期性将实时环境静压写入二氧化碳模组的压力补偿寄存器[3]。

---

## 2. ABC 自动基线校准原理与密闭温室致命误标定事故复盘

### 2.1 什么是 ABC / ASC 自动基线校准？

几乎所有商用 NDIR 与光声模组（Senseair 称 **ABC**, Sensirion 称 **ASC**）出厂默认**开启**自动基线校准：固件在连续运行 $7\text{–}8$ 天（部分廉价模组甚至设得短至 $24\,\text{h}$！）的滑动时间窗口内，追踪记录观测到的**最低浓度读数 $c_{\min}$**。算法隐含一个极强的建筑学先验假设——**“这个房间在过去一周的某个深夜或周末一定空无一人，且充分换气降到了地球大气本底浓度 $400\,\text{ppm}$（当前全球本底约 $420\,\text{ppm}$）”**，于是每隔一个周期自动将零点基线平移修正 $\Delta c = 400\,\text{ppm} - c_{\min}$[2][3]。

### 2.2 密闭温室开启 ABC 导致读数腰斩与钢瓶过量补气事故机制

在冬季保温密闭农业大棚、食用菌菇房、地下酒窖以及 24 小时三班倒调度中心里，上述“每周必降回 $400\,\text{ppm}$”的物理前提 **100% 不成立**！复盘一起真实的草莓温室气肥失控事故：
1. **真实工况**：北方冬季大棚夜间覆被密闭保温，土壤微生物与植株夜间暗呼吸持续释放 $\text{CO}_2$，全天 24 小时棚内真实浓度最低谷（出现在午后通风小窗微开时）也高达 **$c_{\min,\text{true}} = 780\,\text{ppm}$**，白天电磁阀补气目标设定为 $1000\,\text{ppm}$。
2. **ABC 触发反向篡改基线**：由于工程师直接装上了默认 `ABC = ON` 的传感器（若使用 $24\,\text{h}$ 短周期廉价模组，第二天即发病；$7$ 天周期模组一周后发病），算法把一周内见到的最低值 $780\,\text{ppm}$ 强行指认为室外清洁空气 $400\,\text{ppm}$，在内部扣除了 **$-380\,\text{ppm}$ 的虚假负偏置**！
3. **连锁闭环失控**：次日清晨棚内真实浓度已达 $1000\,\text{ppm}$ 时，传感器向 PLC 上报的读数仅为 $1000 - 380 = \mathbf{620\,\text{ppm}}$！自动补气控制器判定“严重缺气”，死锁打开液态二氧化碳钢瓶电磁阀持续狂灌，直到棚内真实浓度飙升至 **$1380\text{–}1800+\,\text{ppm}$** 才停阀（若是开启了阶段限幅渐进 ABC，几周累积更会把 $3000\,\text{ppm}$ 读成 $800\,\text{ppm}$），不仅数天耗光整瓶气肥、引发作物气孔关闭叶片焦枯，更对清晨进棚劳作的农户构成高碳酸血症头晕窒息风险！

**工程红线**：凡部署在**温室农业、养殖场、医院病房、三班倒机房、密闭冷链集装箱**的 $\text{CO}_2$ 传感器，上电初始化代码第一件事就是**发送指令永久关闭 ABC/ASC 自动校准并掉电保存**，改为双通道光学器件配合每 $6\text{–}12$ 个月一次的便携室外清风/标准氮气强制重标定（FRC）[2][3]！

---

## 3. 光腔 NDIR 与光声 PASens 器件对照及禁用 ASC + 气压补偿 C 驱动

近年以 **Sensirion SCD40 / SCD41** 为代表的**光声光谱（Photoacoustic NDIR, PASens）**把传统 $35\,\text{mm}$ 长的折叠光腔浓缩进了 **$10.1 \times 10.1 \times 6.5\,\text{mm}^3$** 的微型贴片腔体：它不再测量穿过长光路后微弱的光强衰减差（摆脱了对厘米级长光程 $L$ 的几何依赖），而是用窄带 $4.26\,\mu\text{m}$ 脉冲红外光照射仅几立方毫米密封透气声腔内的 $\text{CO}_2$ 分子——分子吸收红外光振动弛豫周期性加热周围气体产生声压波，直接由腔内一颗高灵敏 **MEMS 麦克风**听出声波幅值即可正比换算 $\text{CO}_2$ 浓度[3]！

| 型号 | 物理体制与光路 | 量程与标称精度 | 尺寸 ($\text{mm}^3$) | 供电与平均电流 | 关键工程适用性 |
|------|----------------|----------------|----------------------|----------------|----------------|
| Winsen MH-Z19C | 折叠镀金腔 NDIR | $400\text{–}5000\,\text{ppm}$, $\pm(50\,\text{ppm}+5\%)$ | $33 \times 20 \times 9$ | $5.0\,\text{V}$, $\sim 18\,\text{mA}$ | 低成本 UART 5V 家用监测（默认 24h ABC 极易在密闭屋误偏，须注意关断） |
| Senseair S8 LP | 折叠双参考思路 NDIR | $400\text{–}2000/5000\,\text{ppm}$, $\pm(40\,\text{ppm}+3\%)$ | $33.5 \times 20 \times 8.5$ | $4.5\text{–}5.25\,\text{V}$, $\sim 18\,\text{mA}$ ($4\,\text{s}$ 周期) | 楼宇 HVAC Modbus/UART 工业基准，光路稳定性极佳[2] |
| Sensirion SCD30 | 双通道直通长腔 NDIR | $400\text{–}40000\,\text{ppm}$, $\pm(30\,\text{ppm}+3\%)$ | $35 \times 23 \times 7$ | $3.3\text{–}5.5\,\text{V}$, $19\,\text{mA}$ ($2\,\text{s}$ 周期) | 宽量程工业/温室标准，板载 SHT 温湿芯片 |
| Sensirion SCD41 | 光声光谱 PASens (MEMS 麦检测) | $400\text{–}5000\,\text{ppm}$, $\pm(40\,\text{ppm}+5\%)$ | **$10.1 \times 10.1 \times 6.5$** | **$2.4\text{–}5.5\,\text{V}$**, 单次 $5\,\text{min}$ 轮询仅 **$0.45\,\text{mA}$** | 唯一可塞进紧凑 3.3V 电池/太阳能无线节点的真红外 $\text{CO}_2$ 贴片芯片[3] |

下面给出工业温室/密闭空间集成 **Sensirion SCD4x** 的完整 I²C C 驱动核心——显式包含**停止采集进入配置态、关闭 ASC 自动基线校准并持久化至 EEPROM、实时注入外部气压计静压补偿、以及通入标准气执行强制重校准（FRC）**：

```c
/**
 * Sensirion SCD40/SCD41 红外光声 CO2 传感器工业级 I2C 驱动
 * 核心防坑: 针对密闭温室/24h机房显式禁用 ASC (ABC) 自动校准、实时注入环境大气压补偿、CRC-8 完整帧校验
 */
#include <stdbool.h>
#include <stdint.h>

#define SCD4X_I2C_ADDR                  0x62U
#define SCD4X_CMD_START_PERIODIC        0x21B1U
#define SCD4X_CMD_READ_MEASUREMENT      0xEC05U
#define SCD4X_CMD_STOP_PERIODIC         0x3F86U  /* 修改 ASC 配置或执行 FRC 前必须先退回 Idle 态! */
#define SCD4X_CMD_SET_ASC_ENABLED       0x2416U
#define SCD4X_CMD_PERSIST_SETTINGS      0x3615U  /* 将禁用 ASC 状态烧入片内 EEPROM (寿命 >=2000 次, 勿循环调用) */
#define SCD4X_CMD_SET_AMBIENT_PRESSURE  0xE000U  /* 运行期可随时动态写入当地静压 (单位: hPa / mbar) */
#define SCD4X_CMD_PERFORM_FRC           0x362FU  /* 强制外部已知浓度标准气校准 */

extern int i2c_master_tx(uint8_t addr7, const uint8_t *tx, uint16_t len);
extern int i2c_master_rx(uint8_t addr7, uint8_t *rx, uint16_t len);
extern void os_delay_ms(uint32_t ms);

static uint8_t scd4x_crc8(const uint8_t two_bytes[2]) {
    uint8_t crc = 0xFFU;
    for (uint8_t i = 0U; i < 2U; i++) {
        crc ^= two_bytes[i];
        for (uint8_t b = 0U; b < 8U; b++) {
            crc = (crc & 0x80U) ? (uint8_t)((crc << 1U) ^ 0x31U) : (uint8_t)(crc << 1U);
        }
    }
    return crc;
}

static int scd4x_write_cmd_with_arg(uint16_t cmd, uint16_t arg) {
    uint8_t arg_bytes[2] = { (uint8_t)(arg >> 8U), (uint8_t)(arg & 0xFFU) };
    uint8_t buf[5] = {
        (uint8_t)(cmd >> 8U), (uint8_t)(cmd & 0xFFU),
        arg_bytes[0], arg_bytes[1], scd4x_crc8(arg_bytes)
    };
    return i2c_master_tx(SCD4X_I2C_ADDR, buf, 5U);
}

static int scd4x_write_cmd(uint16_t cmd) {
    uint8_t buf[2] = { (uint8_t)(cmd >> 8U), (uint8_t)(cmd & 0xFFU) };
    return i2c_master_tx(SCD4X_I2C_ADDR, buf, 2U);
}

/* 温室/24h值守空间安全初始化: 停周期测量 -> 禁用 ASC 自动基线 -> 持久化并启动测量 */
int scd4x_init_greenhouse_mode(bool persist_to_eeprom) {
    if (scd4x_write_cmd(SCD4X_CMD_STOP_PERIODIC) != 0) return -1;
    os_delay_ms(500U); /* 手册强制要求 stop_periodic 后等待 >= 500 ms */

    /* 参数 0x0000 = 严禁自动基线校准 ASC; 0x0001 = 仅限有夜间无人通风的普通办公室开启 */
    if (scd4x_write_cmd_with_arg(SCD4X_CMD_SET_ASC_ENABLED, 0x0000U) != 0) return -2;
    os_delay_ms(1U);

    if (persist_to_eeprom) {
        if (scd4x_write_cmd(SCD4X_CMD_PERSIST_SETTINGS) != 0) return -3;
        os_delay_ms(800U); /* EEPROM 写入耗时 <= 800 ms */
    }
    return scd4x_write_cmd(SCD4X_CMD_START_PERIODIC);
}

/* 运行期动态写入来自板载气压计 (如 BMP390) 的环境静压 (700 ~ 1200 hPa)，彻底消除高海拔与天气密度偏差 */
int scd4x_update_pressure_hpa(uint16_t pressure_hpa) {
    if (pressure_hpa < 700U || pressure_hpa > 1200U) return -1;
    return scd4x_write_cmd_with_arg(SCD4X_CMD_SET_AMBIENT_PRESSURE, pressure_hpa);
}

/* 读取并核验全部 3 组 CRC-8 的 CO2 (ppm)、温度 (°C) 与相对湿度 (%RH) */
int scd4x_read_verified(uint16_t *out_co2_ppm, float *out_temp_c, float *out_rh_pct) {
    if (scd4x_write_cmd(SCD4X_CMD_READ_MEASUREMENT) != 0) return -1;
    os_delay_ms(2U);

    uint8_t rx[9];
    if (i2c_master_rx(SCD4X_I2C_ADDR, rx, 9U) != 0) return -2;
    if (scd4x_crc8(&rx[0]) != rx[2] || scd4x_crc8(&rx[3]) != rx[5] || scd4x_crc8(&rx[6]) != rx[8]) {
        return -3;
    }

    uint16_t raw_co2 = (uint16_t)(((uint16_t)rx[0] << 8U) | rx[1]);
    uint16_t raw_t   = (uint16_t)(((uint16_t)rx[3] << 8U) | rx[4]);
    uint16_t raw_rh  = (uint16_t)(((uint16_t)rx[6] << 8U) | rx[7]);
    if (raw_co2 == 0U) return -4; /* 预热首帧尚未就绪 */

    *out_co2_ppm = raw_co2;
    *out_temp_c  = -45.0f + 175.0f * ((float)raw_t / 65535.0f);
    *out_rh_pct  = 100.0f * ((float)raw_rh / 65535.0f);
    return 0;
}
```

---

## 4. 真实失效边界与工程避坑

1. **红外光源高达 $150\text{–}250\,\text{mA}$ 的脉冲浪涌电流拉塌共享 3.3 V/5 V 电源轨**：NDIR 传感器手册上写的“平均电流 $18\,\text{mA}$”极具迷惑性——这只是 $4\,\text{s}$ 周期内点亮 $0.3\,\text{s}$ 的平均值！在红外灯丝或 MEMS 热发射体通电瞬间，**瞬态脉冲峰值电流高达 $150\text{–}300\,\text{mA}$**（例如 SCD41 峰值达 $175\text{–}205\,\text{mA}$）。如果用高内阻细排线供电，或者与模拟热敏电阻/电化学传感器共用同一个无大容量储能电容的弱 LDO，每次红外灯闪亮都会在 `VCC` 上砸出 $100\text{–}300\,\text{mV}$ 周期性电压跌落凹坑，不但导致 NDIR 自身热电堆读数跳变数百 ppm，还会让整板模拟 ADC 周期性抽风！硬件布板必须在传感器电源引脚 $5\,\text{mm}$ 内就近并联 **$\ge 22\text{–}100\,\mu\text{F}$ 低 ESR 陶瓷/钽电容**吸收脉冲边沿[2][3]。
2. **光声型（PASens）传感器的强机械振动与工业超声噪声耦合干扰**：SCD40/SCD41 等微型光声传感器内部靠一颗高灵敏度 MEMS 麦克风监听分子吸热膨胀的微弱声压。若将其直接刚性拧在大功率空调压缩机风机壳体上，或者暴露在工业加湿器、超声波驱鼠器、气动电磁阀的高强度机械振动/高频声波场中，外部声学噪声穿透透气膜混入调制解调频带，会导致二氧化碳读数出现高达 $\pm 150\text{–}500\,\text{ppm}$ 的剧烈抖动！强声振工业机柜应优先采用**传统热电堆光学检测体制的双通道 NDIR**（如 Senseair S8 或 SCD30），若使用光声贴片芯片则必须采用硅胶阻尼减振海绵做机械声学解耦[3]。
3. **高湿结露淹没镀金镜面与间歇断电未预热即抓数**：在相对湿度 $>95\%\,\text{RH}$ 且昼夜骤冷的蔬菜大棚内，一旦水汽在 NDIR 镀金折叠光腔内壁凝结出微米水膜，水对 $4.26\,\mu\text{m}$ 红外光的强吸收与散射会让读数瞬间顶满量程上限（报 $5000\,\text{ppm}$ 或 `0xFFFF`），必须保持传感器持续微功耗供电利用自身灯丝余温维持腔温略高于环境露点 $0.5^\circ\text{C}\text{–}1^\circ\text{C}$；反之，若为了省电用 MOSFET 彻底切断传统白炽灯 NDIR 模组（如 MH-Z19C / S8）的电源，重新上电后热电堆冷端与光腔热场需要 **$30\,\text{s}\text{–}180\,\text{s}$** 才能达到热平衡——上电 $2$ 秒立刻读出的第一个数字误差往往超过 $300\,\text{ppm}$，低功耗间歇采样必须选用原生支持单次触发唤醒模式（Single-Shot Mode）的光声或 MEMS 热源芯片（如 SCD41）[2][3]。

---

## 参考文献

[1] J. Hodgkinson, R. Smith, W. O. Ho, J. R. Saffell, and R. P. Tatam, "Non-Dispersive Infra-Red (NDIR) Measurement of Carbon Dioxide at 4.2 $\mu$m in a Compact and Optically Efficient Sensor," *Sensors and Actuators B: Chemical*, vol. 186, pp. 580–588, Sep. 2013.
[2] Senseair AB, "Senseair S8 Miniature Infrared CO2 Sensor Module Datasheet" & "Application Note: ABC (Automatic Baseline Correction) Algorithm and Limitations," 2021.
[3] Sensirion AG, "SCD4x: Breaking the Size Barrier in CO2 Sensing (Photoacoustic NDIR Sensor Datasheet & Design-In Guide)," Version 1.4, 2023.
[4] Sensirion AG, "SCD30: Sensor Module for HVAC and Indoor Air Quality Applications," Datasheet, Version 1.0, 2020.
[5] ASHRAE Standard 62.1-2022, *Ventilation and Acceptable Indoor Air Quality*, American Society of Heating, Refrigerating and Air-Conditioning Engineers, 2022.
