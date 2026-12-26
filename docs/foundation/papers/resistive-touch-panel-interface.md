---
schema_version: '1.0'
id: resistive-touch-panel-interface
title: 电阻式触摸屏接口电路与控制器
layer: 1
content_type: technical_analysis
difficulty: beginner
reading_time: 14
prerequisites:
  - capacitive-touch-sensor-design
tags:
  - 电阻触摸屏
  - ITO
  - ADC
  - 触摸控制器
  - 四线
  - 工业HMI
  - 校准
---
# 电阻式触摸屏接口电路与控制器

在消费电子全面转向投射式电容屏（PCAP）的今天，工业机床数控面板（CNC HMI）、冷库手持终端、手术室监护仪与高湿油污车间仪表仍然大量保留四线与五线电阻式触摸屏。原因很直接：当操作工戴着厚丁腈绝缘手套、棉纱防割手套，或者屏幕表面溅满切削液与冷凝水珠时，依赖微弱互电容耦合（皮法级电场变化）的电容屏极易失灵或水滴误触发；而电阻屏完全靠机械正压力（通常 $0.2\sim 0.8\text{ N}$）使上下两层氧化铟锡（ITO）导电膜发生真实欧姆接触，任何绝缘硬物均可精准点击，且对变频器空间强电场具备天然的低阻分压抗扰性。

本文建立四线与五线电阻屏的比例分压电路模型，推导基于 $Z_1 / Z_2$ 跨层分压的接触电阻（按压力度）手算判据以剔除抬笔飞点，补齐完整的三点仿射变换矩阵（Affine Transform）C 语言求解代码，并剖析 LCD VCOM 寄生电容耦合与多点按压“中点鬼影”失效边界。

---

## 1. 四线与五线 ITO 面板物理构造及比例分压推导

### 1.1 四线制（4-Wire）正交轮换分压模型与开关导通内阻消除

四线电阻屏由上层柔性聚酯（PET）薄膜与下层刚性钠钙玻璃贴合而成，两层内表面均溅射均匀方阻（典型 $200\sim 900\text{ }\Omega/\square$）的透明 ITO 导电层，层间印有直径约 $30\text{ }\mu\text{m}$、间距 $1\sim 2\text{ mm}$ 的透明环氧绝缘微隔点（Spacer Dots）防止平时短路。上层左右边缘印刷银浆汇流条引出 `X+`、`X-`（两端总电阻 $R_{\text{XP}} \approx 300\sim 800\text{ }\Omega$）；下层上下边缘引出 `Y+`、`Y-`（总电阻 $R_{\text{YP}} \approx 300\sim 800\text{ }\Omega$）。

控制器内部通过 4 只 CMOS 模拟开关分时切换激励与高阻采样状态：

```text
  [阶段 A: 测 X 归一化坐标 x in (0, 1)]
  VCC ----[S_XP: R_on]----> (X+) =====[ R_X1 = (1-x)*R_XP ]=====*=====[ R_X2 = x*R_XP ]===== (X-) <---[S_XM: R_on]---- GND
                                                                |
                                                          [ R_touch ]  (两层触点接触电阻: 100 Ohm ~ 2 kOhm)
                                                                |
  Hi-Z ---[S_YP: OFF ]----- (Y+) =====[   I_ADC ~ 0 (高阻)  ]===*============================ (Y-) ---> SAR ADC AIN
```

**为什么必须采用内部开尔文比例基准（Differential Ratiometric Mode）**：
设驱动上层导电膜的上下桥臂 PMOS/NMOS 开关存在导通内阻 $R_{\text{on}} \approx 5\sim 15\text{ }\Omega$（且随温度变化 $+0.4\%/^\circ\text{C}$）。若 ADC 直接以芯片供电 $V_{\text{CC}}$ 作为参考基准（单端模式 SER），触点处的实际电压被上下两颗开关内阻压缩在 $[V_{\min}, V_{\max}]$ 之间：

$$
V_{\text{ADC}}(x) = V_{\text{CC}} \cdot \frac{R_{\text{on}} + x \, R_{\text{XP}}}{R_{\text{XP}} + 2 R_{\text{on}}}
$$

以 $R_{\text{XP}} = 300\text{ }\Omega$、$R_{\text{on}} = 10\text{ }\Omega$ 为例，两端各损失 $\frac{10}{320} = 3.125\%$ 量程（在 12-bit $4096$ 码中吃掉首尾各 $128$ 码），且温度升高 $40^\circ\text{C}$ 时 $R_{\text{on}}$ 增大 $1.6\text{ }\Omega$ 会导致屏幕边缘坐标漂移 $2\sim 3$ 个像素！
专用电阻屏控制器（TI ADS7846 / TSC2046、XPT2046，发送控制字令 `SER/DFR = 0` 开启**差分比例模式**）通过内部独立的高阻采样开关直接跨接在面板引脚 `X+` 与 `X-` 内侧，将 `V(X+) - V(X-)` 实时接入 12-bit SAR ADC 的正负参考端 $V_{\text{REF+}}, V_{\text{REF-}}$：

$$
D_X = 4096 \cdot \frac{V_{\text{Y-}} - V_{\text{X-}}}{V_{\text{X+}} - V_{\text{X-}}} = 4096 \cdot \frac{I_{\text{drive}} \cdot x R_{\text{XP}}}{I_{\text{drive}} \cdot R_{\text{XP}}} = 4096 \cdot x
$$

同时由于采样期 `Y` 层无稳态直流流过（SAR 采样电容充满后电流归零），触点接触电阻 $R_{\text{touch}}$ 上零压降——**激励电源纹波、MOS 管导通电阻 $R_{\text{on}}$ 温漂以及面板 ITO 整体阻值老化，在这一比值中全部精确约消**！

### 1.2 五线制（5-Wire）为什么把点击寿命提升 30 倍

四线制的致命短板是**上层柔性 PET 薄膜既要反复承受局部弯曲形变，又要充当精密 X 轴均匀分压电阻**。同一按钮位置被点击 $100$ 万次后，PET 内侧脆性的 ITO 晶粒出现微裂纹，局部方阻变大，整条 X 轴电场发生永久性非线性扭曲。

五线制将 X、Y 两个方向的均匀电场生成电极（四角 `UL`、`UR`、`LL`、`LR` 加周边线性化修正银浆电阻弓）**100% 转移到绝不弯曲的底层刚性玻璃 ITO 上**：
- 测 X 时：`UR`、`LR` 接 `VCC`，`UL`、`LL` 接 `GND`；
- 测 Y 时：`UL`、`UR` 接 `VCC`，`LL`、`LR` 接 `GND`；
- 上层柔性 PET 薄膜仅引出一根第 5 线 `SENSE`，全程**只充当高输入阻抗电压探针**！哪怕上层 PET 膜因千万次敲击导致局部方阻从 $300\text{ }\Omega$ 裂化涨到 $3\text{ k}\Omega$，只要还没彻底断路，对输入阻抗 $> 10\text{ M}\Omega$ 的 ADC 探针仍不产生分压误差，故工业五线屏单点机械寿命高达 **$3500$ 万次**。

---

## 2. 接触电阻 $R_{\text{touch}}$（压力 $Z_1 / Z_2$）推导与飞点剔除手算算例

### 2.1 为什么抬笔瞬间必出“飞线（Pen-Up Tail Spike）”

手指刚接触或即将离开屏幕的几毫秒内，上下两层处于微弱虚接状态，接触电阻 $R_{\text{touch}}$ 从正常按压时的 $200\sim 600\text{ }\Omega$ 急剧拉升至 $50\text{ k}\Omega\sim \text{M}\Omega$ 级。此时高阻触点在微秒级采样窗口内根本来不及给面板寄生电容与 ADC 采样电容充满电，读回的 $(D_X, D_Y)$ 会向原点或上一轴残留电位剧烈漂移——表现在画图板上就是每次抬笔末尾都甩出一条斜飞刺线！

硬件中断引脚 $\overline{\text{PENIRQ}}$（通过约 $50\text{ k}\Omega$ 上拉电阻检测两层是否导通）在 $R_{\text{touch}} = 30\text{ k}\Omega$ 时依然判定为“按下”，根本拦不住虚接飞点。**唯一可靠的拦截方法是在每次读完 X、Y 后，紧接着测一组跨层分压 $Z_1, Z_2$，实时算出真实接触电阻 $R_{\text{touch}}$**！

### 2.2 $Z_1 / Z_2$ 接触电阻精确推导与算例

在 TSC2046 / ADS7846 的压力测量阶段，芯片将 **`X-` 接地（GND）、`Y+` 接电源（VCC）**，使激励电流斜穿：$\text{VCC (Y+)} \to R_{Y1} \to R_{\text{touch}} \to R_{X2} \to \text{GND (X-)}$，然后分别用无电流开尔文端 `X+` 测触点下侧电位码 $Z_1$，用 `Y-` 测触点上侧电位码 $Z_2$：

```text
  VCC (Y+) ----[ R_Y1 ]----+----(Y- 高阻测得码值 Z2)
                           |
                      [ R_touch ]   <--- 待求触点接触电阻 (电流 I_z 贯穿三段串联支路)
                           |
  GND (X-) ----[ R_X2 ]----+----(X+ 高阻测得码值 Z1)
```

由于同一股串联电流 $I_z$ 同时流过下段 $R_{X2} = R_{\text{XP}} \cdot \frac{D_X}{4096}$ 与中间的 $R_{\text{touch}}$：
- 下段压降对应码值：$Z_1 = 4096 \cdot \frac{I_z R_{X2}}{V_{\text{REF}}}$；
- 触点两端压降对应码值差：$Z_2 - Z_1 = 4096 \cdot \frac{I_z R_{\text{touch}}}{V_{\text{REF}}}$。

两式相除瞬间消去未知电流 $I_z$ 与上层 $R_{Y1}$，得到经典的 **TI SBAA036 接触电阻公式**：

$$
\frac{R_{\text{touch}}}{R_{X2}} = \frac{Z_2 - Z_1}{Z_1} \implies R_{\text{touch}} = R_{\text{XP}} \cdot \frac{D_X}{4096} \left(\frac{Z_2}{Z_1} - 1\right)
$$

**不跳步手算算例**：已知 2.8 英寸四线屏 X 板实测端到端电阻 $R_{\text{XP}} = 400\text{ }\Omega$，设定有效按压门限为 $R_{\text{touch, max}} = 1200\text{ }\Omega$：
- **情况 1（扎实按压在屏幕中右部）**：ADC 采回 $D_X = 2560$，$Z_1 = 1100$，$Z_2 = 3080$（确认 $Z_1 > 50$ 防除零）：

    $$
    R_{\text{touch}} = 400\text{ }\Omega \times \frac{2560}{4096} \times \left(\frac{3080}{1100} - 1\right) = 400 \times 0.625 \times (2.800 - 1) = \mathbf{450.0\text{ }\Omega} < 1200\text{ }\Omega \implies \text{有效触点!}
    $$

- **情况 2（手指即将抬起的虚接瞬间）**：$\overline{\text{PENIRQ}}$ 仍为低，ADC 采回漂移坐标 $D_X = 1800$，但 $Z_1$ 跌至 $180$，$Z_2$ 升至 $3960$：

    $$
    R_{\text{touch}} = 400\text{ }\Omega \times \frac{1800}{4096} \times \left(\frac{3960}{180} - 1\right) = 175.78 \times 21.0 = \mathbf{3691.4\text{ }\Omega} > 1200\text{ }\Omega \implies \text{立即丢弃飞点!}
    $$

---

## 3. 完整三点仿射校准矩阵推导与嵌入式 C 实现

### 3.1 为什么两点对角缩放校准在装配微歪时必偏

电阻屏手工或治具贴合到 LCD 模组上时，不仅存在平移（Offset）和缩放（Scale），还不可避免存在 $0.5^\circ\sim 1.5^\circ$ 的平面旋转与剪切倾角（Shear），导致触摸屏的 $X_T$ 轴同时混入屏幕像素 $Y_D$ 分量。完整的二维平面线性映射需要 **6 参数仿射变换（Affine Transformation）**：

$$
\begin{bmatrix} X_D \\ Y_D \end{bmatrix} = \begin{bmatrix} A & B \\ D & E \end{bmatrix} \begin{bmatrix} X_T \\ Y_T \end{bmatrix} + \begin{bmatrix} C \\ F \end{bmatrix}
$$

在 LCD 互不共线的三个角落/边缘已知像素坐标 $(X_{D0}, Y_{D0}), (X_{D1}, Y_{D1}), (X_{D2}, Y_{D2})$（通常选屏幕宽高 $15\%/85\%$ 处构成大三角形，避开四边银浆非线性区）依次采集原始稳定 ADC 均值 $(X_{T0}, Y_{T0}), (X_{T1}, Y_{T1}), (X_{T2}, Y_{T2})$，由克莱姆法则（Cramer's Rule）令公共行列式：

$$
K = (X_{T0} - X_{T2})(Y_{T1} - Y_{T2}) - (X_{T1} - X_{T2})(Y_{T0} - Y_{T2})
$$

即可一次性闭合解出全部 6 个系数。

### 3.2 工业级 C 固件实现：中值滤波 + $R_{\text{touch}}$ 门限 + 仿射变换解算

```c
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    float x;
    float y;
} touch_pt_t;

typedef struct {
    float a, b, c;
    float d, e, f;
    bool  valid;
} touch_affine_t;

/**
 * @brief 3 点中值滤波: O(1) 彻底剔除单次 SPI 毛刺或变频器脉冲尖峰
 */
static uint16_t median3_u16(uint16_t p0, uint16_t p1, uint16_t p2) {
    if (p0 > p1) { uint16_t t = p0; p0 = p1; p1 = t; }
    if (p1 > p2) { uint16_t t = p1; p1 = p2; p2 = t; }
    if (p0 > p1) { uint16_t t = p0; p0 = p1; p1 = t; }
    return p1;
}

/**
 * @brief 校验 TSC2046/XPT2046 12-bit 采样压力并输出中值滤波后的原始 ADC 坐标
 * @param rx_plate_ohm  面板 X 轴端到端标称电阻 (例如 400.0f Ohm)
 * @param max_rtouch    允许的最大有效接触电阻门限 (例如 1200.0f Ohm)
 */
bool resistive_eval_sample(const uint16_t raw_x[3],
                           const uint16_t raw_y[3],
                           uint16_t z1,
                           uint16_t z2,
                           float rx_plate_ohm,
                           float max_rtouch,
                           touch_pt_t *out_adc) {
    /* 1. Z1 过小代表两层已断开或悬空, 直接拒绝防除零 */
    if (z1 < 60u || z2 <= z1 || z2 > 4090u) {
        return false;
    }

    uint16_t mx = median3_u16(raw_x[0], raw_x[1], raw_x[2]);
    uint16_t my = median3_u16(raw_y[0], raw_y[1], raw_y[2]);
    if (mx < 32u || mx > 4064u || my < 32u || my > 4064u) {
        return false;
    }

    /* 2. 计算真实接触电阻 R_touch = R_XP * (X / 4096) * (Z2 / Z1 - 1) */
    float r_touch = rx_plate_ohm * ((float)mx / 4096.0f) * (((float)z2 / (float)z1) - 1.0f);
    if (r_touch <= 0.0f || r_touch > max_rtouch) {
        return false;
    }

    out_adc->x = (float)mx;
    out_adc->y = (float)my;
    return true;
}

/**
 * @brief 三点仿射校准矩阵精确求解 (Carlos Vidales / TI SLYT277 算法)
 * @param disp 3 个已知屏幕像素十字靶心坐标
 * @param adc  对应的 3 个实测 ADC 原始坐标
 */
bool resistive_compute_affine(const touch_pt_t disp[3],
                              const touch_pt_t adc[3],
                              touch_affine_t *cal) {
    float k = (adc[0].x - adc[2].x) * (adc[1].y - adc[2].y)
            - (adc[1].x - adc[2].x) * (adc[0].y - adc[2].y);

    /* 防呆检查: 若用户三次误点在同一位置或共线, 行列式 |K| 过小, 拒绝保存错误参数! */
    if (fabsf(k) < 10000.0f) {
        cal->valid = false;
        return false;
    }

    cal->a = ((disp[0].x - disp[2].x) * (adc[1].y - adc[2].y)
            - (disp[1].x - disp[2].x) * (adc[0].y - adc[2].y)) / k;
    cal->b = ((adc[0].x - adc[2].x) * (disp[1].x - disp[2].x)
            - (disp[0].x - disp[2].x) * (adc[1].x - adc[2].x)) / k;
    cal->c = (adc[0].y * (adc[2].x * disp[1].x - adc[1].x * disp[2].x)
            + adc[1].y * (adc[0].x * disp[2].x - adc[2].x * disp[0].x)
            + adc[2].y * (adc[1].x * disp[0].x - adc[0].x * disp[1].x)) / k;

    cal->d = ((disp[0].y - disp[2].y) * (adc[1].y - adc[2].y)
            - (disp[1].y - disp[2].y) * (adc[0].y - adc[2].y)) / k;
    cal->e = ((adc[0].x - adc[2].x) * (disp[1].y - disp[2].y)
            - (disp[0].y - disp[2].y) * (adc[1].x - adc[2].x)) / k;
    cal->f = (adc[0].y * (adc[2].x * disp[1].y - adc[1].x * disp[2].y)
            + adc[1].y * (adc[0].x * disp[2].y - adc[2].x * disp[0].y)
            + adc[2].y * (adc[1].x * disp[0].y - adc[0].x * disp[1].y)) / k;

    cal->valid = true;
    return true;
}

touch_pt_t resistive_map_to_pixel(touch_pt_t raw, const touch_affine_t *cal) {
    touch_pt_t px = {
        .x = cal->a * raw.x + cal->b * raw.y + cal->c,
        .y = cal->d * raw.x + cal->e * raw.y + cal->f
    };
    return px;
}
```

---

## 4. 真实硬件与结构失效边界

1. **TFT-LCD 公共电极（VCOM）翻转纹波耦合导致坐标狂抖（Settling Time 不足）**：
    下层触摸玻璃与紧贴其后的 TFT-LCD 上玻璃之间仅隔一层 $0.1\sim 0.3\text{ mm}$ 空气或光学胶（OCA），形成高达 **$5\text{ nF}\sim 25\text{ nF}$ 的大平板寄生电容**！LCD 驱动芯片为了防止液晶极化降解，会以 $15\sim 60\text{ kHz}$ 行翻转频率在公共电极 `VCOM` 上施加 $3\sim 5\text{ V}_{\text{PP}}$ 方波，直接通过这颗纳法级电容把几十毫伏尖峰灌入处于高阻态的采样 ITO 层！
    - **对策**：在 `X+`/`X-`/`Y+`/`Y-` 排线根部对模拟地各并一颗 **$1\text{ nF}\sim 10\text{ nF}$ C0G 滤波电容**分压吸收 VCOM 耦合电荷；同时必须计入开关切换后的 **RC 建立死区时间**：以 $R_{\text{ITO}} \approx 500\text{ }\Omega$、总电容 $C_{\text{total}} = 20\text{ nF}$ 计，时间常数 $\tau = 10\text{ }\mu\text{s}$，12-bit 建立至 $< 0.5\text{ LSB}$（$\ln(8192) = 9.0\tau$）**至少需在导通激励开关后延时 $100\sim 500\text{ }\mu\text{s}$ 再触发 ADC 采样**！在 XPT2046 无延时的单字节连续爆破 SPI 读取中，必须在发送通道切换命令字节后拉长 `DCLK` 空闲等待窗口并丢弃切通道后的第 1 次废转换。
2. **双指同时按压的“几何中点鬼影（Ghost Midpoint）”致命误触发**：
    传统四线/五线整面连续 ITO 电阻屏**不支持真正的多点独立坐标定位**。当两根手指同时按在左上角 $(x_1, y_1)$“取消”键和右下角 $(x_2, y_2)$“确认”键时，两处触点通过另一层导电膜把上层分压网并联短接，控制器读回的电压**恒落在两指连线的中点附近**——如果屏幕正中央恰好有一个“紧急启动主轴”按钮，就会发生灾难性误点击！
    - **双指拦截机制**：双指并联短接不仅把接触电阻 $R_{\text{touch}}$ 砍半，还会使激励回路总电流暴增（在带总电流监测或测完 `X+` 到 `X-` 面板视在总电阻骤降 $> 15\%$ 时，如 TI TSC2004/TSC2013 内置双触点短路检测），工业安全界面严禁在高频双键连线中点布置高危动作按钮。
3. **外壳前框（Bezel）热胀压边死锁**：很多结构工程师把金属或注塑前框密封压条设计得过窄，高温 $+70^\circ\text{C}$ 膨胀或拧紧面板螺丝后，前框边缘长期压塌电阻屏四周边缘的顶层 PET 膜，造成一条边永久短路（整块屏始终处于按下状态且所有点击都被拉向该边缘，连重新校准菜单都点不进去）。结构设计必须遵守屏厂 **Active Area / Viewing Area / Bezel Opening 至少 $1.0\sim 1.5\text{ mm}$ 悬空避让间隙**，采用回弹泡棉双面胶在绝缘银浆区外侧粘接。
4. **FPC 排线缝隙 $\pm 15\text{ kV}$ 空气静电击穿控制器模拟开关**：用户手指指尖携带的静电会沿上层 PET 边缘微缝直接打进 `X+/X-/Y+/Y-` 排线并击穿 XPT2046 输入 MUX（内部仅耐受 $2\text{ kV}$ HBM）。四条模拟线上必须就近布置低漏电（$< 50\text{ nA}$）双向 TVS 阵列（满足 IEC 61000-4-2 接触 $\pm 8\text{ kV}$ / 空气 $\pm 15\text{ kV}$）并串入 $51\sim 100\text{ }\Omega$ 脉冲限流电阻。

---

## 参考文献

1. Downs, R. *Touch Screen Controller Tips*, Texas Instruments Application Report SBAA036, 1999; *Reducing Analog Input Noise in Touch Screen Systems*, TI Application Report SBAA155A, 2007.
2. Vidales, C. E. *How To Calibrate Touch Screens*, Embedded.com / Texas Instruments Analog Applications Journal (SLYT277: *Calibration in touch-screen systems* by W. Fang & T. Chang), 2007.
3. Texas Instruments. *TSC2046 Low-Voltage I/O Touch Screen Controller Datasheet* (SBAS265G), 2016; *TSC2007 I2C Nanopower Touch Screen Controller Datasheet* (SBAS405D), 2016.
4. Shenzhen XPTEK Technology. *XPT2046 Touch Screen Controller Datasheet*, Rev. 2.4, 2007.
5. Walker, G. "A review of technologies for sensing contact location on the surface of a display," *Journal of the Society for Information Display*, vol. 20, no. 8, pp. 413–440, 2012.
