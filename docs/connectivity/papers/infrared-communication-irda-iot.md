---
schema_version: '1.0'
id: infrared-communication-irda-iot
title: 红外通信IrDA在IoT遥控中的应用与局限
layer: 2
content_type: tutorial
difficulty: beginner
reading_time: 18
prerequisites:
  - ble-5-features-coded-phy
tags:
  - 红外
  - IrDA
  - NEC协议
  - 智能家居
  - 红外桥接
  - 遥控
  - 视线通信
---
# 红外通信IrDA在IoT遥控中的应用与局限

在射频芯片早已低至不足 $1\text{ USD}$ 的今天，为什么全球存量超过数十亿台的空调、电视、机顶盒与工业电能表调试口依然死守**近红外光通信（波长 $850 \sim 940\text{ nm}$）**？答案藏在三笔极致的物理与合规账里：**零无线电频谱认证（光波不受 FCC / CE RED / SRRC 射频监管）、物理隔墙天然防窃听串扰（隔壁房间的遥控器绝不会关掉你家空调），以及几美分级的极简发光二极管（IR LED）+ 一体化接收头硬件成本**。

在物联网工程中，“红外通信”实际包含两条物理机理相同但协议截然不同的分支：**家电遥控脉冲调制协议（以 $38\text{ kHz}$ 载波 NEC / RC5 协议为代表）** 与 **双向近距高速数据接口（IrDA 红外数据协会标准，常用于工业电表 IEC 62056-21 抄表口与医疗仪隔离传输）**。

---

## 1. 抗环境光干扰的物理核心：$38\text{ kHz}$ 副载波 OOK 调制与 NEC 帧字节结构

太阳光、白炽灯和荧光灯在 $940\text{ nm}$ 近红外波段都存在极强的直流与低频（$100/120\text{ Hz}$）背景辐射。如果遥控器直接用基带“亮=$1$、灭=$0$”发射，接收端光敏二极管瞬间就会被阳光直流光电流淹没饱和。

因此家电红外遥控一律采用**“$38\text{ kHz}$ 副载波通断键控（OOK）+ 接收头带通滤波”**：发射端发逻辑脉冲时让 $940\text{ nm}$ IR LED 以 $f_c = 38\text{ kHz}$（周期 $26.3\,\mu\text{s}$，典型占空比 $1/3$ 以允许脉冲峰值电流高达 $500\sim 1000\text{ mA}$ 换取远距）高速闪烁；接收端一体化红外接收头（如 Vishay TSOP38238）内置 $940\text{ nm}$ 滤光树脂、自动增益控制（AGC）、$38\text{ kHz}$ 中心带通滤波器与包络解调器，滤除直流阳光后直接输出干净的 TTL 数字脉冲。

### 1.1 NEC 协议精确脉冲距离编码（Pulse Distance Modulation）与帧格式

NEC 是全球覆盖率最高的红外遥控协议，采用**脉冲距离编码**：所有比特都以一段固定 **$562.5\,\mu\text{s}$ 的 $38\text{ kHz}$ 突发载波（Mark）** 开头，靠紧随其后的**静默间隔（Space）长短**区分 `0` 和 `1`：
- **逻辑 `0`**：$562.5\,\mu\text{s}$ 载波 + $562.5\,\mu\text{s}$ 静默 = 总时长 **$1.125\text{ ms}$**；
- **逻辑 `1`**：$562.5\,\mu\text{s}$ 载波 + $1.6875\text{ ms}$ 静默 = 总时长 **$2.250\text{ ms}$**。

```text
NEC 标准 32-bit 完整帧结构 (总帧时长恒定为 67.5 ms!):
┌────────────────┬───────────────┬──────────────┬──────────────┬──────────────┬──────────────┬────────┐
│ 引导码 Mark    │ 引导码 Space  │  Address     │  ~Address    │  Command     │  ~Command    │ 结束位 │
│ 9.0 ms (38kHz) │ 4.5 ms (静默) │ (8-bit LSB)  │ (8-bit 反码) │ (8-bit LSB)  │ (8-bit 反码) │ 562.5μs│
└────────────────┴───────────────┴──────────────┴──────────────┴──────────────┴──────────────┴────────┘
  巧妙设计: 因为每个字节都紧跟自己的按位取反校验字节 (~Address, ~Command)，32 位里必然恰好有 16 个 '1' 和 16 个 '0'！
  总时长恒定 = 9.0 + 4.5 + 16×1.125 + 16×2.25 + 0.5625 = 68.0625 ms (约 67.5~68 ms)，极大简化接收端超时状态机！
```

### 1.2 IrDA 双向协议栈（SIR / FIR）vs 家电遥控协议

| 对比维度 | 家电红外（NEC / RC5 / 空调长帧） | IrDA 1.x 标准（SIR / MIR / FIR） |
|---|---|---|
| **通信方向与闭环** | **纯单向开环广播**（无 ACK，发完不知空调开了没！） | **半双工双向闭环**（IrLAP 链路层带 CRC-16 与 ARQ 重传） |
| **物理调制与速率** | $38\text{ kHz}$ 副载波 OOK，净速率仅 **$0.4 \sim 1.0\text{ kbps}$** | SIR（$9.6\sim 115.2\text{ kbps}$，3/16 脉宽 RZI 编码）；FIR（$4\text{ Mbps}$，4PPM 脉冲位置调制） |
| **有效距离与视角** | $5 \sim 10\text{ m}$，发射半角 $\pm 20^\circ \sim \pm 35^\circ$ | $0.2 \sim 1.0\text{ m}$，严苛圆锥角 $\pm 15^\circ$（防邻台串扰） |
| **典型 IoT 落点** | 智能音箱/万能红外遥控器桥接传统空调电视 | 智能电表/水表光口本地调试（IEC 62056-21）、医疗设备电气安全隔离数据口 |

---

## 2. 光学链路预算与电池续航手算算例

无线射频用 Friis 方程，而红外光遵循**朗伯辐射体光学平方反比定律（Lambertian Optical Channel）**。设发射端 IR LED 的轴向辐射强度为 $I_e$（单位 $\text{mW/sr}$，如常见 $940\text{ nm}$ 管在峰值脉冲电流 $I_F = 100\text{ mA}$ 时 $I_e = 65\text{ mW/sr}$），发射半功率角 $\Phi_{1/2}$ 对应朗伯阶数 $m = -\frac{\ln 2}{\ln(\cos\Phi_{1/2})}$，发射偏轴角为 $\phi$，接收偏轴角为 $\psi$，传输距离为 $d$，接收端光敏面接收到的辐照度（Irradiance）为：

$$E_e(d, \phi, \psi) = \frac{I_e \cos^m(\phi) \cos(\psi)}{d^2} \qquad (\text{单位：}\text{mW/m}^2)$$

**不跳步手算**：选用 Vishay TSOP38238 一体化接收头，数据手册给出其 $38\text{ kHz}$ 最小触发灵敏辐照度门限 $E_{e,\min} = \mathbf{0.12\text{ mW/m}^2}$。设智能红外万能遥控器采用 $I_e = 65\text{ mW/sr}$（半功率角 $\Phi_{1/2} = 22^\circ \implies m \approx 9.17$）：
1. **正对直视极限距离（$\phi = 0^\circ, \psi = 0^\circ$）**：

    $$d_{\max} = \sqrt{\frac{I_e}{E_{e,\min}}} = \sqrt{\frac{65\text{ mW/sr}}{0.12\text{ mW/m}^2}} = \sqrt{541.7} \approx \mathbf{23.3\text{ m}}$$

2. **斜向 $25^\circ$ 偏轴打墙（$\phi = 25^\circ, \psi = 25^\circ$）后的急剧衰减**：
    $\cos(25^\circ) \approx 0.9063$，$\cos^{9.17}(25^\circ) \approx 0.406$，综合系数 $0.406 \times 0.9063 = 0.368$，最大直视距离骤缩至 $\sqrt{541.7 \times 0.368} \approx \mathbf{14.1\text{ m}}$；若靠白色乳胶漆墙面漫反射（典型 $940\text{ nm}$ 反射率 $\rho \approx 0.5$，二次路径按 $(d_1 d_2)^2$ 衰减），房间内反弹覆盖距离被压至 **$4 \sim 7\text{ m}$**——这就是为什么智能家居红外万能遥控器必须做成 **$360^\circ$ 环形阵列摆放 6~7 颗 IR LED** 来覆盖全屋！
3. **两节 AAA 电池（$1000\text{ mAh}$）遥控器按键耗电核算**：
    发一帧 NEC 报文总计载波亮起时长为 $9.0 + 33 \times 0.5625 = 27.56\text{ ms}$，采用 $1/3$ 占空比驱动 $I_F = 150\text{ mA}$ 脉冲，单帧消耗电荷仅为 $Q_{\text{frame}} = 150\text{ mA} \times 0.02756\text{ s} \times \frac{1}{3} = \mathbf{1.38\text{ mAs}}$！哪怕每天按 $50$ 次，一年按键发射总耗电仅 $50 \times 365 \times 1.38 / 3600 \approx \mathbf{7.0\text{ mAh}}$，电池寿命完全由 MCU 休眠漏电与电池自放电决定，轻松服役 $2 \sim 3$ 年。

---

## 3. 真实失效边界与智能家居桥接硬痛点

1. **单向开环导致智能家居的“状态不同步死结”**：
    普通 NEC 遥控器只有发没有收，当智能音箱通过万能红外桥向空调发出“电源开关 Toggle”指令时，如果此刻有人走过挡住了视线，云端 App 显示“空调已开启”，实际屋里空调根本没开；更糟的是，若用户随后随手拿实体遥控器关了空调，物联网平台对此一无所知！**工程闭环解法**：必须给空调额外加装一个 **$10\text{ A}$ 智能计量插座**（监测运行功率 $>50\text{ W}$ 判定真实开机态），并在发送空调指令时采用**全状态长帧协议**（每帧同时携带温度、风速、模式与绝对开关位，而非相对 Toggle 键）。
2. **现代高频 LED 驱动与等离子电视的带内光噪盲区**：
    老式 $100\text{ Hz}$ 日光灯已被接收头 $38\text{ kHz}$ 带通滤波器完美免疫；但现代廉价无频闪 LED 调光驱动电源的 PWM 开关频率恰恰常落在 **$30 \sim 45\text{ kHz}$** 区间，直接落入 TSOP38238 带通通带内，迫使接收头 AGC 自动大幅拉低增益，使有效遥控距离从 $10\text{ m}$ 瞬间暴跌至 $1.5\text{ m}$！
3. **空调私有长帧的“碎片化码库噩梦”**：
    不同于电视机规整的 32-bit NEC 短帧，各品牌变频空调单帧红外脉冲长达 **$100 \sim 256\text{ bits}$**（包含定时、扫风、辅热、校验和），且各家互不兼容，导致红外桥接 MCU 必须内置几百 KB 压缩码库或依赖云端红外学习匹配，无法像 Matter/Thread 那样实现免配对即插即用。

## 参考文献

[1] J. M. Kahn and J. R. Barry, "Wireless infrared communications," *Proceedings of the IEEE*, vol. 85, no. 2, pp. 265–298, Feb. 1997.
[2] Vishay Semiconductors, *Data Formats for IR Remote Control*, Application Note Document 80071, Rev. 1.7, 2020.
[3] Vishay Semiconductors, *TSOP382.. Series IR Receiver Modules for Remote Control Systems Datasheet*, Rev. 1.9, 2023.
[4] Infrared Data Association (IrDA), *Serial Infrared Physical Layer Specification (IrPHY)*, Version 1.4, May 2001.
[5] IEC, *Electricity metering—Data exchange for meter reading, tariff and load control—Part 21: Direct local data exchange*, IEC 62056-21, 2002.
