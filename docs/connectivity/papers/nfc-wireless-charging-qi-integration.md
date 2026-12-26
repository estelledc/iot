---
schema_version: '1.0'
id: nfc-wireless-charging-qi-integration
title: NFC与Qi无线充电集成方案
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - nfc-ndef-data-exchange
tags:
  - NFC
  - Qi
  - WLC
  - 无线充电
  - 能量收集
  - 电磁感应
  - 天线共存
---
# NFC与Qi无线充电集成方案

智能手表、TWS 蓝牙耳机、手写笔、AR 眼镜以及全密封防水医疗贴片正在全面消灭金属 USB 充电触点（防水防汗、省去插拔孔位）。在消费电子与微型 IoT 中，无线充电与近场通信分别由两大体系主导：**WPC Qi（$87\sim 360\text{ kHz}$ 电磁感应，主打 $5 \sim 15\text{ W}$ 中高功率充电）** 与 **NFC（$13.56\text{ MHz}$ 近场通信）**。

当工程师把两者放进同一个微型外壳时，立刻会撞上两类截然不同的硬件工程命题：
1. **微型 IoT 配件（$<1\text{ W}$）用不起笨重昂贵的 Qi 线圈**——能否直接用一根几毫米大小的 **NFC 天线一边传数据一边给电池充电（NFC Forum WLC 无线充电标准）**？
2. **手机/车载无线充面板上同时塞进 Qi 大功率发射线圈与 NFC 读卡线圈**——如何防止 $15\text{ W}$ 强交变磁场瞬间烧毁旁边的 NFC 芯片，或把金属异物/NFC 门禁卡烤化起火？

---

## 1. NFC WLC（无线充电）vs WPC Qi 物理机理与参数硬对账

| 核心维度 | NFC Forum WLC 2.0（无线充电规范） | WPC Qi 1.3 / Qi2 (MPP) |
|---|---|---|
| **载波频率** | **$13.56\text{ MHz}$**（比 Qi 高约 $100$ 倍！） | $87\sim 205\text{ kHz}$（Qi2 磁吸拓展至 **$360\text{ kHz}$**） |
| **输出功率档位** | **$250\text{ mW} \sim 1.0\text{ W}$（最新 WLC 2.1 探至 $1.5\sim 3\text{ W}$）** | **$5\text{ W} \sim 15\text{ W}$**（私有协议可达 $50\text{ W}$） |
| **接收线圈物理尺寸** | **极小（直径可缩至 $6\sim 12\text{ mm}$ PCB 走线/FPC，零磁芯）** | 较大（直径 $25\sim 45\text{ mm}$ 多股利兹线 + 厚铁氧体磁片） |
| **硬件复用与 BOM** | **单一芯片 + 单一天线**时分复用 NFC 通信与无线充电，BOM 降 $>50\%$ | 需独立 Qi 接收 IC + 专用整流桥 + 独立大线圈，与 NFC 分立 |
| **典型整机传输效率** | 约 **$30\% \sim 50\%$**（高耦合微距下，受限于极小线圈 $Q$ 值与高频开关损耗） | **$65\% \sim 80\%$**（紧耦合磁芯引导） |
| **黄金落点设备** | 触控笔、TWS 耳机、智能戒指、防水电子标签、微型医疗贴片 | 智能手机、大电量平板、工业巡检手持终端、车载充电板 |

### 1.1 NFC WLC 状态机：静态与协商时分充电（Static / Negotiated Mode）

因为 $13.56\text{ MHz}$ 通信与能量传输共用同一副线圈，NFC WLC 定义了精确的**时分复用（TDM）“充电—通信”交替周期**：

```text
NFC WLC 无线充电单周期时序 (例如总周期 T_slot = 500 ms):
┌──────────────────────────────┬───────────────────────────────────────┐
│  能量传输相 (WPT Phase)       │ 极短 NFC 通信控制相 (WLC_CTL, ~15 ms) │
│  发射端 Poller 持续输出高功率 │ Listener 负载调制回报: 电池电压 V_bat、 │
│  13.56 MHz 纯正弦载波 (~485ms)│ 充电电流 I_chg、芯片结温 T_j 与调功请求 │
└──────────────────────────────┴───────────────────────────────────────┘
  闭环安全保护: 若 Listener 电池充满 (100%)、温度 > 45°C 或移开失联，Poller 毫秒内切断大功率载波!
```

---

## 2. 耦合效率与充电时长不跳步手算算例

### 算例 A：智能戒指/手写笔采用 NFC WLC 充电时长与温升核算

某智能手写笔内置微型锂电池容量 $C_{\text{bat}} = 45\text{ mAh}$（标称 $3.8\text{ V}$，总能量 $E_{\text{bat}} = 0.171\text{ Wh}$），通过平板侧边内置的 **NFC WLC 2.0 发射器**以射频发射功率 $P_{\text{TX}} = 1.0\text{ W}$ 贴合充电。
在极紧凑的 $10\text{ mm}\times 15\text{ mm}$ 线圈下，设线圈间耦合系数 $k = 0.25$，品质因数 $Q_1 = 35, Q_2 = 25$。按感应耦合最大理论链路效率公式（品质因子 $U = k\sqrt{Q_1 Q_2} = 0.25\sqrt{875} \approx \mathbf{7.395}$）：

$$\eta_{\text{link,max}} = \frac{U^2}{\left(1 + \sqrt{1 + U^2}\right)^2} = \frac{54.69}{(1 + 7.462)^2} = \frac{54.69}{71.61} \approx \mathbf{76.4\%}$$

再乘以发射机 D/E 类功放效率 $\eta_{\text{PA}} = 78\%$、接收端全波同步整流与线性充电 IC（LDO 降压 $5\text{ V}\to 4.0\text{ V}$）综合效率 $\eta_{\text{RX}} = 72\%$ 以及时分通信占空比 $97\%$，系统端到端真实充电效率为：

$$\eta_{\text{total}} = 0.78 \times 0.764 \times 0.72 \times 0.97 \approx \mathbf{41.6\%}$$

1. **到达电池端的实际净充电功率**：$P_{\text{bat}} = 1.0\text{ W} \times 41.6\% = \mathbf{416\text{ mW}}$（恒流段 $4.0\text{ V}$ 下充电电流约 $104\text{ mA}$，约 $2.3\text{ C}$ 速率，实测限流至 $1.5\text{ C} \approx 67.5\text{ mA}$ 保护微型电芯）；
2. **从 $10\%$ 充至 $90\%$（补电 $36\text{ mAh}$）耗时**：$t = \frac{36\text{ mAh}}{67.5\text{ mA}} \approx \mathbf{32\text{ 分钟}}$；
3. **热损耗警告**：在 $1.0\text{ W}$ 发射功率下，未进入电池的 **$584\text{ mW}$** 能量会在发射端功放、线圈铜损与接收端整流器上转化为热量——对于密闭无散热片的塑料智能戒指，必须依靠 WLC 周期回传 NTC 温度实时降功率，防止表面温升超过皮肤安全红线 $43^\circ\text{C}$！

---

## 3. Qi 与 NFC 共存集成的三大硬件电磁难题（手机/车载面板必考）

在手机背面或新能源汽车中控无线充（同时支持 $15\text{ W}$ Qi 手机快充 + NFC 数字车钥匙刷卡启动）中，两大线圈紧贴在一起，必须解决三个致命冲突：

1. **大功率 $120\text{ kHz}$ Qi 磁场灌入 NFC 芯片引发的过压击穿（Overvoltage Damage）**：
   虽然 Qi 频率（$120\text{ kHz}$）比 NFC（$13.56\text{ MHz}$）低百倍，但 $15\text{ W}$ 强磁场在紧挨着的 NFC 线圈上依然能感应出高达 **$15 \sim 30\text{ V}_{\text{pp}}$** 的低频感应电压，直接击穿耐压仅 $5\sim 8\text{ V}$ 的 NFC 射频前端引脚！
   **标准电路防护**：在 NFC 线圈与芯片之间必须串联高压 **高通隔直耦合电容（如 $100\text{ pF}\sim 470\text{ pF}$）**——对 $13.56\text{ MHz}$ 呈现极低阻抗，而对 $120\text{ kHz}$ 呈现高达数千欧姆的高阻挡墙，并并联低结电容（$<3\text{ pF}$）钳位保护二极管。
2. **双频复合铁氧体隔磁片（Composite Ferrite Sheet）**：
   无线充电与 NFC 线圈背后就是手机的金属电池壳/主板铜箔，必须贴一层**复合磁导率隔磁片**把磁力线兜在表面防止在电池壳里产生涡流发热：Qi 需要低频高磁导率纳米晶/铁氧体（$100\text{ kHz}$ 下 $\mu' > 1000$，低磁损），而 NFC 需要高频低损耗 NiZn 铁氧体（$13.56\text{ MHz}$ 下 $\mu' \approx 100\sim 150$ 且虚部损耗 $\mu'' \approx 0$）。贴错单频磁片会直接让 NFC 刷卡距离缩水为零！
3. **车载“NFC 卡片被 Qi 烤焦”事故与强制异物检测（FOD）+ NFC 卡保护状态机**：
   如果车主随手把带金属线圈的实体公交卡/银行卡丢在车载 $15\text{ W}$ Qi 充电板上，再把手机压在上面，Qi 强磁场会在卡片闭合线圈里感应出大电流，几分钟内把 PVC 卡片烤化变形甚至熔毁芯片！因此车规级无线充（WPC Qi 1.3+）**强制要求在每次开启 Qi 功率传输前，先由集成的 NFC 读卡器执行一次全协议寻卡扫描（NFC Card Protection）**：一旦扫出下方压着一张 NFC 卡片，立即拒绝启动 Qi 充电并向车机大屏弹窗报警“请移走充电板上的卡片”。

## 参考文献

[1] NFC Forum, *Wireless Charging (WLC) Technical Specification*, Version 2.0, May 2021.
[2] Wireless Power Consortium (WPC), *Qi Wireless Power Transfer System Specification*, Version 1.3.2 / Qi2 (MPP), 2023.
[3] S. Y. R. Hui, W. Zhong, and C. K. Lee, "A critical review of recent progress in mid-range wireless power transfer," *IEEE Transactions on Power Electronics*, vol. 29, no. 9, pp. 4500–4511, Sept. 2014.
[4] STMicroelectronics, *AN5578: NFC Wireless Charging (WLC) Implementation with ST25R3916 & ST25DV*, Rev. 2, 2022.
[5] NXP Semiconductors, *AN12649: Automotive Wireless Charging with NFC Card Protection (NCx3321)*, 2021.
