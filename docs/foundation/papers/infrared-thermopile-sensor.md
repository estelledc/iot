---
schema_version: '1.0'
id: infrared-thermopile-sensor
title: 红外热电堆传感器非接触测温技术
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 16
prerequisites: UNKNOWN
tags:
  - 热电堆
  - 红外测温
  - 非接触温度
  - 发射率
  - MEMS传感器
  - MLX90614
---
# 红外热电堆传感器非接触测温技术

在高压开关柜母排触头过热在线预警、连续运动注塑产线表面测温、医疗体温筛查及智能空调静止人体存在感知（热释电 PIR 传感器只能响应运动温变，人静坐后即漏检）中，接触式铂电阻与热电偶因高压爬电击穿风险或运动摩擦无法部署，MEMS 红外热电堆（Infrared Thermopile）成为中长波红外（$8\text{–}14\,\mu\text{m}$）非接触绝对测温的主力器件。然而现场最惨重的漏报事故，正是工程师把默认发射率 $\varepsilon = 1.0$ 的传感器直接对准裸露铜排或铝壳——由于低发射率金属表面反射了 $75\%\text{–}95\%$ 的周围室温背景辐射，已经烧到 $100^\circ\text{C}$ 的危险触头在 I²C 寄存器里竟然只显示 $49^\circ\text{C}$！吃透斯特藩-玻尔兹曼灰体辐射与背景反射耦合方程、视场光斑距离比（$D:S$）以及封装热梯度补偿，是避免非接触测温沦为“随机数生成器”的唯一途径[1][3]。

---

## 1. 热辐射交换物理、塞贝克热电堆与发射率误差不跳步手算

### 1.1 维恩位移定律与斯特藩-玻尔兹曼净辐射传输方程

任何绝对温度 $T > 0\,\text{K}$ 的物体均向外发射黑体/灰体热辐射。根据维恩位移定律 $\lambda_{\max} = \frac{2898\,\mu\text{m}\cdot\text{K}}{T}$，室温至中温目标（$0^\circ\text{C}\text{–}200^\circ\text{C}$，即 $273\text{–}473\,\text{K}$）的辐射光谱峰值落在 $6.1\text{–}10.6\,\mu\text{m}$（其中人体 $37^\circ\text{C}=310.15\,\text{K}$ 峰值在 **$9.34\,\mu\text{m}$**），恰好处于水汽与二氧化碳吸收极弱的 **$8\text{–}14\,\mu\text{m}$ 长波红外（LWIR）大气透射窗口**。

MEMS 热电堆芯片利用体硅刻蚀在硅衬底中央悬空出一片极薄的氮化硅（$\text{Si}_3\text{N}_4$）隔热吸收膜：膜中央涂覆高吸收率黑金/黑硅红外吸收层并布置 $N$ 对（典型 $N = 60\text{–}120$ 对）多晶硅/铝（或 p 型/n 型多晶硅）微热电偶的**热端（Hot Junctions，$T_{\text{hot}}$）**，而所有热电偶的**冷端（Cold Junctions，$T_{\text{die}}$）**则锚定在导热良好的厚硅衬底边框上（由片内高精度 PTAT 或 NTC 温度计实时测出冷端绝对温度 $T_{\text{die}}$）[3][5]：

```text
           目标自身红外辐射 ε·σ·T_obj⁴  +  目标表面反射的环境辐射 (1-ε)·σ·T_env⁴
                                    ↓↓↓↓↓↓↓↓↓↓
        ┌───────────────────[ 5.5–14 μm 硅长通光学滤光窗 ]───────────────────┐
        │                                                                    │
        │         ┌───────[ 红外黑化吸收膜 (热端温度 T_hot) ]───────┐         │
        │    n-Poly / Al × N 对串联热电偶 (悬空低热导氮化硅微桥)      │         │
        │   ██████┴────────────────────────────────────────────────┴██████   │ ← 厚硅衬底热沉
        │   ██ 冷端锚定区 (T_die, 由片上 PTAT 温度计测量) + 17-bit ΣΔ ADC ██   │   (TO-39 / QFN)
        └────────────────────────────────────────────────────────────────────┘
```

根据基尔霍夫热辐射定律，不透明灰体表面的光谱反射率等于 $1 - \varepsilon$（$\varepsilon \in (0, 1]$ 为目标表面发射率）。当目标完全填满传感器视场角（FOV）时，探测器吸收面（面积 $A_d$，光学与腔体几何视角传输因子 $F_{\text{opt}}$）与目标（绝对温度 $T_{\text{obj}}$）、目标周围环境反射背景（绝对温度 $T_{\text{env}}$）以及传感器自身冷端（绝对温度 $T_{\text{die}}$）之间的净辐射热功率 $P_{\text{net}}$ 为[1][3]：

$$P_{\text{net}} = F_{\text{opt}} \sigma A_d \left[\varepsilon T_{\text{obj}}^4 + (1 - \varepsilon) T_{\text{env}}^4 - T_{\text{die}}^4\right]$$

当背景环境温度与传感器壳体温度处于热平衡（$T_{\text{env}} = T_{\text{die}} = T_{\text{amb}}$）且对准无反射黑体（或合并有效发射率后）时，净吸收辐射功率简化为经典的四次方差形式：

$$P_{\text{net}} = F_{\text{opt}} \varepsilon \sigma A_d \left(T_{\text{obj}}^4 - T_{\text{amb}}^4\right)$$

式中斯特藩-玻尔兹曼常数 $\sigma = 5.67037 \times 10^{-8}\,\text{W/(m}^2\cdot\text{K}^4)$。净辐射功率 $P_{\text{net}}$ 在热阻为 $R_{\text{th}}$ 的悬空微桥上建立微小稳态温差 $\Delta T_j = T_{\text{hot}} - T_{\text{die}} = R_{\text{th}} P_{\text{net}}$（测体温时仅约 $10\text{–}30\,\text{mK}$），经 $N$ 对塞贝克系数为 $\alpha_{\text{AB}}$ 的串联热电偶倍增后，输出微伏至毫伏级开路热电势：

$$V_{\text{tp}} = N \alpha_{\text{AB}} \Delta T_j = S_{\text{sys}} \left[\varepsilon T_{\text{obj}}^4 + (1 - \varepsilon) T_{\text{env}}^4 - T_{\text{die}}^4\right]$$

（其中 $S_{\text{sys}} = N \alpha_{\text{AB}} R_{\text{th}} F_{\text{opt}} \sigma A_d$ 为出厂黑体炉标定的系统灵敏度系数；注意热电堆直接响应稳态温差直流信号，**无需像热释电传感器那样加装机械斩波轮**！）

### 1.2 裸铜排发射率失配漏报 $+100^\circ\text{C}$ 过热故障的不跳步手算

设配电柜监测节点采用默认出厂配置（设定发射率 $\varepsilon_{\text{set}} = 1.00$）的热电堆传感器对准一根轻度氧化的裸铜母排搭接点：
- **真实物理现场**：母排接触不良已发热至危险高温 **$T_{\text{obj}} = 100.0^\circ\text{C} = 373.15\,\text{K}$**；柜内壁背景与传感器冷端温度均为 **$T_{\text{env}} = T_{\text{die}} = 25.0^\circ\text{C} = 298.15\,\text{K}$**；轻度氧化铜排在 $8\text{–}14\,\mu\text{m}$ 波段的真实发射率仅为 **$\varepsilon_{\text{true}} = 0.25$**（其余 $1 - 0.25 = 75\%$ 为反射周围 $25^\circ\text{C}$ 柜壁的冷辐射！）。

1. **计算目标与环境背景的四次方辐射项**：

    $$T_{\text{obj}}^4 = (373.15\,\text{K})^4 = 1.93880 \times 10^{10}\,\text{K}^4, \qquad T_{\text{env}}^4 = (298.15\,\text{K})^4 = 7.89966 \times 10^{9}\,\text{K}^4$$

2. **计算传感器实际收到的等效黑体四次方温度 $T_{\text{app}}^4$**（因芯片按 $\varepsilon_{\text{set}} = 1.00$ 反解 $V_{\text{tp}} / S_{\text{sys}} + T_{\text{die}}^4$）：

    $$T_{\text{app}}^4 = \varepsilon_{\text{true}} T_{\text{obj}}^4 + (1 - \varepsilon_{\text{true}}) T_{\text{env}}^4 = 0.25 \times 1.93880 \times 10^{10} + 0.75 \times 7.89966 \times 10^{9} = 1.07717 \times 10^{10}\,\text{K}^4$$

3. **开四次方根求传感器上报的表观温度**：

    $$T_{\text{app}} = \left(1.07717 \times 10^{10}\right)^{1/4} = 322.12\,\text{K} = \mathbf{48.97^\circ\text{C}}!!$$

**手算警示**：
- 真实 **$100.0^\circ\text{C}$** 的过热铜排被直接读成了温吞的 **$49.0^\circ\text{C}$**（漏报误差高达 **$-51.0^\circ\text{C}$**）！若是抛光铝排（$\varepsilon_{\text{true}} = 0.05$），读数更会跌至 **$30.3^\circ\text{C}$**！
- 更深一层的噪声放大定律：有人以为“那我把软件里的 $\varepsilon$ 改成 $0.05$ 除回去不就行了？”——查看反解公式 $T_{\text{obj}}^4 = \frac{T_{\text{app}}^4 - (1-\varepsilon)T_{\text{env}}^4}{\varepsilon}$，当分母 $\varepsilon = 0.05$ 时，热电堆前端电子噪声（NETD）与环境反射背景温度 $T_{\text{env}}$ 的任何一点估计偏差（例如柜门外阳光斜射或旁边发热变压器使反射背景偏高 $3^\circ\text{C}$）都会被**放大 $1/\varepsilon = 20$ 倍**，输出剧烈跳动毫无可用性！
- **唯一可靠的工业硬件解法**：在待测金属母排或电机铝壳表面贴一块耐高温哑光聚酰亚胺黑胶带或喷涂绝缘黑漆点（表面发射率稳定在 $\varepsilon = 0.95$），从物理源头把信噪比提升 $4\text{–}19$ 倍[3]！

---

## 2. 光学视场距离系数（$D:S$）与主流器件选型对比

### 2.1 视场角（FOV）与光斑覆盖铁律

热电堆输出的是其视场锥角（全角 $\text{FOV}$）内所有表面辐射按朗伯余弦敏感度加权后的**面积积分平均温度**。定义测量距离 $D$ 与 $90\%$ 能量接收圆光斑直径 $S_{\text{spot}}$ 之比为**距离系数（Distance-to-Spot Ratio, $D:S$）**：

$$S_{\text{spot}}(D) = 2 D \tan\!\left(\frac{\text{FOV}}{2}\right) \implies D:S = \frac{1}{2 \tan(\text{FOV}/2)}$$

- 无聚光透镜的宽视场封装（如 `MLX90614ESF-BAA`，$\text{FOV} = 90^\circ$）：$\tan 45^\circ = 1 \implies D:S = \mathbf{1 : 2}$！在距离仅 $D = 15\,\text{cm}$ 处，测量光斑直径就已经膨胀到 **$S_{\text{spot}} = 30\,\text{cm}$**——若用来测宽 $3\,\text{cm}$ 的电缆接头，目标仅占光斑面积的 $(3/30)^2 = \mathbf{1\%}$，其余 $99\%$ 全是冰冷的背景墙，升温根本看不见！
- 加长金属遮光筒与硅平凸菲涅尔聚光透镜的窄视场型号（如 `MLX90614ESF-DCI`，$\text{FOV} = 5^\circ$）：$\tan 2.5^\circ = 0.04366 \implies D:S \approx \mathbf{11.5 : 1}$，$D = 30\,\text{cm}$ 处光斑仅 $2.6\,\text{cm}$，专用于工业远距定点与医疗额温测量[1]。

| 型号 | 封装与光学配置 | 视场角 FOV ($D:S$) | 目标测温量程 | 核心温区标称精度 | 关键抗扰硬件设计 | 批量参考单价 |
|------|----------------|--------------------|--------------|------------------|------------------|--------------|
| Melexis MLX90614ESF-BAA | TO-39 金属罐 (平面硅窗) | $90^\circ$ ($1:2$) | $-70^\circ\text{C}\text{–}380^\circ\text{C}$ | $\pm 0.5^\circ\text{C}$ ($0\text{–}50^\circ\text{C}$) | 标准单区热电堆，适合极近距贴近测量 | $2.5\text{–}4.0$ 美元 |
| Melexis MLX90614ESF-DCI | TO-39 高筒硅聚光透镜 | $5^\circ$ ($11.5:1$) | $-70^\circ\text{C}\text{–}380^\circ\text{C}$ | 医疗档 $\pm 0.2^\circ\text{C}$ ($36\text{–}39^\circ\text{C}$) | **双热电堆热梯度补偿（xCx 架构）**，抑制手持温变冲击 | $6.5\text{–}10.0$ 美元 |
| Melexis MLX90632SLD-DCB | $3\times 3\times 1\,\text{mm}$ SMD QFN | $50^\circ$ ($1.07:1$) | $-20^\circ\text{C}\text{–}200^\circ\text{C}$ | 医疗版 $\pm 0.2^\circ\text{C}$ | 超薄贴片支持回流焊，待机 $<2.5\,\mu\text{A}$，适合耳温/穿戴贴片 | $4.0\text{–}7.0$ 美元 |
| Heimann HTPA32x32d | TO-39 锗透镜面阵 | $33^\circ\text{–}90^\circ$ 可选 | $-20^\circ\text{C}\text{–}300^\circ\text{C}+$ | $\text{NETD} < 70\text{–}140\,\text{mK}$ | $32 \times 32 = 1024$ 像素无快门粗热图，适合会议室人数/防火分区 | $35\text{–}65$ 美元 |

---

## 3. 带 SMBus PEC CRC-8 校验与任意发射率反射背景修正的 C 实现

驱动 MLX90614 时有两个高频软件缺陷：一是忽略了 SMBus 协议第 3 字节 **PEC（Packet Error Code，覆盖从机写地址、寄存器号、从机读地址与高低数据共 5 个字节的 CRC-8，`Poly = 0x07`）**，在工业开关柜强电磁干扰下把毛刺错当成超温跳闸指令；二是频繁改写芯片内部 EEPROM 发射率寄存器 `0x24` 导致 EEPROM 擦写耗尽或因未同步修正外部反射背景温度 $T_{\text{env}} \neq T_{\text{die}}$ 而失准。更稳健的做法是保持芯片按黑体 $\varepsilon_{\text{chip}} = 1.0$ 输出表观黑体绝对温度 $T_{\text{app}}$ 与冷端温度 $T_{\text{die}}$，在 MCU 端经 PEC 核验后用完整辐射方程实时解算真实目标温度 $T_{\text{obj}}$[1]：

```c
/**
 * Melexis MLX90614 工业级 SMBus 驱动与反射环境辐射修正算法
 * 特性: 完整 5 字节帧 SMBus PEC (CRC-8, x^8 + x^2 + x + 1 = 0x07) 校验 + 任意发射率与独立背景温度反演
 */
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

#define MLX90614_ADDR7       0x5AU
#define MLX90614_REG_TA      0x06U   /* 芯片冷端封装温度 T_die (0.02 K / LSB) */
#define MLX90614_REG_TOBJ1   0x07U   /* 通道 1 表观目标温度 (芯片 EEPROM ε=1.0 时即为 T_app) */

/* 平台 SMBus Repeated-Start 读 Word + PEC (3 字节: LSB, MSB, PEC) 接口 */
extern int smbus_read_word_pec(uint8_t addr7, uint8_t reg, uint8_t rx3[3]);

/* 标准 SMBus CRC-8 (多项式 0x07, 初值 0x00) */
static uint8_t smbus_crc8(const uint8_t *buf, uint32_t len) {
    uint8_t crc = 0x00U;
    for (uint32_t i = 0; i < len; i++) {
        crc ^= buf[i];
        for (uint8_t b = 0; b < 8U; b++) {
            crc = (crc & 0x80U) ? (uint8_t)((crc << 1U) ^ 0x07U) : (uint8_t)(crc << 1U);
        }
    }
    return crc;
}

/* 读取并核验单寄存器绝对开尔文温度 (K); 失败或芯片自检置位 bit15 错误标志时返回 <0 */
int mlx90614_read_kelvin_checked(uint8_t reg, float *out_kelvin) {
    uint8_t rx[3];
    if (smbus_read_word_pec(MLX90614_ADDR7, reg, rx) != 0) {
        return -1;
    }

    /* SMBus Read Word 完整校验序列: [Addr<<1 | 0, Reg, Addr<<1 | 1, Data_LSB, Data_MSB] */
    uint8_t frame[5] = {
        (uint8_t)(MLX90614_ADDR7 << 1U),
        reg,
        (uint8_t)((MLX90614_ADDR7 << 1U) | 0x01U),
        rx[0],
        rx[1]
    };
    if (smbus_crc8(frame, 5U) != rx[2]) {
        return -2; /* 总线电磁干扰导致 PEC CRC-8 不匹配，丢弃脏数据 */
    }

    uint16_t raw = (uint16_t)(((uint16_t)rx[1] << 8U) | rx[0]);
    if ((raw & 0x8000U) != 0U) {
        return -3; /* MLX90614 内部信号调理溢出错误位 */
    }

    *out_kelvin = (float)raw * 0.02f;
    return 0;
}

/**
 * 基于芯片在 ε_chip=1.0 下测得的表观温度 T_app (K)，结合真实表面发射率 eps ∈ [0.1, 1.0]
 * 与外部环境反射背景温度 T_env_c (°C, 若无外部独立气温计可传入冷端温度 t_die_c) 反解真实目标摄氏温度
 */
int mlx90614_measure_compensated_c(float eps_target,
                                   float t_env_c,
                                   bool  use_external_env,
                                   float *out_tobj_c,
                                   float *out_tdie_c) {
    if (eps_target < 0.10f || eps_target > 1.00f) {
        return -10; /* 低于 0.10 时噪声放大超 10 倍，禁止无涂黑裸测 */
    }

    float t_die_k = 0.0f, t_app_k = 0.0f;
    if (mlx90614_read_kelvin_checked(MLX90614_REG_TA, &t_die_k) != 0)    return -11;
    if (mlx90614_read_kelvin_checked(MLX90614_REG_TOBJ1, &t_app_k) != 0) return -12;

    float t_env_k = use_external_env ? (t_env_c + 273.15f) : t_die_k;

    /* T_app^4 = eps * T_obj^4 + (1 - eps) * T_env^4  ==>  T_obj = ((T_app^4 - (1-eps)*T_env^4) / eps)^(1/4) */
    double tapp4 = pow((double)t_app_k, 4.0);
    double tenv4 = pow((double)t_env_k, 4.0);
    double tobj4 = (tapp4 - (1.0 - (double)eps_target) * tenv4) / (double)eps_target;
    if (tobj4 <= 0.0) {
        return -13;
    }

    *out_tdie_c = t_die_k - 273.15f;
    *out_tobj_c = (float)(pow(tobj4, 0.25) - 273.15);
    return 0;
}
```

---

## 4. 真实失效边界与工程避坑

1. **普通透明玻璃与亚克力（PMMA/PC）外壳保护窗对长波红外 100% 不透明！**：这是硬件结构联合评审中最高频的翻车事故——结构工程师为了防尘防水，在红外热电堆镜头前镶了一片透明钢化玻璃或透明亚克力镜片，结果无论外面烧到几百度，传感器读数永远等于外壳室温！物理原因是普通硅酸盐玻璃与有机玻璃仅透射 $0.4\text{–}2.5\,\mu\text{m}$ 可见/近红外光，在 **$8\text{–}14\,\mu\text{m}$ 长波红外区其吸收/反射率接近 $100\%$（完全是一堵黑墙，传感器测到的是玻璃片自身的温度）**！长波红外防护窗口只能采用以下三种专用红外光学材料：镀增透膜的**单晶锗（$\text{Ge}$）/ 硫化锌（$\text{ZnS}$）/ 单晶硅（$\text{Si}$）窗口**（工业高防护场景），或厚度 $<50\,\mu\text{m}$ 的**高密度聚乙烯（HDPE）红外菲涅尔薄膜**（低成本消费电子/空调阵列场景），要么直接让传感器自带的硅滤光顶窗裸露在开孔处[3]。
2. **热冲击（Thermal Shock）与封装空间热梯度误差**：当手持测温设备从 $25^\circ\text{C}$ 室内突然拿到 $5^\circ\text{C}$ 室外，或手指紧握靠近传感器头部的外壳时，TO-39 金属管帽前端先变冷（或先被手指加热），而位于管座底部的冷端温度计 $T_{\text{die}}$ 尚未感知——此时**金属管帽内壁与底部硅片之间出现了几度的轴向温度差**，管帽内壁自身发出的寄生红外辐射直接打在热电堆吸收膜上，可在长达 $10\text{–}20$ 分钟的热弛豫期内造成 $\pm 1.5^\circ\text{C}\text{–}4.0^\circ\text{C}$ 的严重漂移！医疗额温枪与户外变温节点必须选用带**辅助盲元梯度测量通道的型号**（如 MLX90614ESF-DCC/DCI，内置第二组不看外部窗口、专门实时测金属管帽自身热梯度的补偿热电堆），并用厚铜均温套筒包裹传感器管壳以消除轴向温度梯度[1][4]。
3. **光学窗口油雾/冷凝水膜衰减**：在厨房油烟机灶温防干烧或潮湿车间里，一旦传感器硅窗表面附着一层几微米厚的水雾或油膜（水与油脂在 $8\text{–}14\,\mu\text{m}$ 具有极强的红外吸收率 $\varepsilon \approx 0.96$），它就会在光路上串联一层室温衰减毛玻璃，导致目标高温读数随服役月份持续偏低，必须在结构上设计沉孔防污挡板并制定周期性无水乙醇棉签擦拭规程。

---

## 参考文献

[1] Melexis NV, "MLX90614 Family: Single and Dual Zone Infra Red Thermometer in TO-39," Datasheet 3901090614, Rev. 013, 2019.
[2] Melexis NV, "MLX90632: Miniature Surface Mount Non-Contact FIR Sensor," Datasheet 3901090632, Rev. 012, 2021.
[3] H. Budzier and G. Gerlach, *Thermal Infrared Sensors: Theory, Optimisation and Practice*, Chichester, UK: John Wiley & Sons, 2011.
[4] ASTM E1965-98(2016), *Standard Specification for Infrared Thermometers for Intermittent Determination of Patient Temperature*, ASTM International, 2016.
[5] A. Graf, M. Arndt, M. Sauer, and G. Gerlach, "Review of Micromachined Thermopiles for Infrared Detection," *Measurement Science and Technology*, vol. 18, no. 7, pp. R59–R75, May 2007.
[6] Heimann Sensor GmbH, "HTPA32x32d: Thermopile Array Sensor with Integrated Lens and Digital SPI/I2C Interface," Datasheet, 2022.
