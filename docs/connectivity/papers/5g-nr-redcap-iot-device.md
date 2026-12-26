---
schema_version: '1.0'
id: 5g-nr-redcap-iot-device
title: 5G NR RedCap 精简能力设备 IoT 应用
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 24
prerequisites:
  - cellular-iot-evolution-2g-5g
  - lte-cat-m1-vs-nbiot
  - 5g-redcap-iot
tags:
  - RedCap
  - eRedCap
  - 5G-NR
  - 可穿戴
  - 工业传感器
  - BWP
  - HD-FDD
  - IoT模组
---
# 5G NR RedCap 精简能力设备 IoT 应用

在 5G 商用初期，物联网终端选型出现了一道巨大的物理与成本断层：一端是强制要求支持 Sub-6 GHz（FR1）**$100\text{ MHz}$ 连续带宽、4 接收天线（4R）MIMO 与多频段全双工器**的标准 Rel-15/16 eMBB 模组，其单价高达 $60\sim 100$ 美元、满载功耗 $3\sim 5\text{ W}$、四天线射频布局根本塞不进智能手表与紧凑型工业传感器；另一端是带宽仅 $180\text{ kHz}$ / $1.08\text{ MHz}$ 的 NB-IoT 与 LTE-M，虽然足够便宜省电，但数十 kbps 至 $1\text{ Mbps}$ 的吞吐天花板完全带不动 1080p 工业无线摄像头、配电网毫秒级差动保护以及原生 5G 核心网（5GC）切片（演进谱系参见 [蜂窝物联网 2G–5G 演进](cellular-iot-evolution-2g-5g.md) 与 [5G RedCap 技术概览](5g-redcap-iot.md)）。

随着全球 2G/3G 退网加速及 4G LTE Cat.4 / Cat.1 频谱向 5G NR 重耕，3GPP 在 Release 17 推出 **RedCap（Reduced Capability NR，TR 38.875）** [1]，并在 Release 18 进一步推出面向 $10\text{ Mbps}$ 中低速市场的 **eRedCap（enhanced RedCap，TR 38.865）** [2]：在不破坏与现网 5G NR 基站空口兼容性的前提下，精准手术刀式砍掉宽带手机才需要的射频通道、双工器与基带软比特内存，将 5G 原生模组 BOM 成本砍掉 **$50\%\sim 65\%$**。

---

## 1. 硬件裁剪账本与宽带 NR 载波 BWP 共存机制

RedCap 能在同一张 $100\text{ MHz}$ 5G NR 宏网载波上与旗舰手机无冲突共存，核心依托 **带宽部分（Bandwidth Part, BWP）隔离** 与 **射频/基带四维硬件精简**：

```text
【硬件手术刀：标准 Rel-15 4R eMBB 模组  vs  Rel-17 1R HD-FDD RedCap 模组】
  完整 eMBB (FR1 100 MHz):  4×天线 ──► 多频段高隔离 BAW/SAW 双工器阵列 ──► 4×LNA/混频 ──► 245.76 MSps ADC ──► 4层 256-QAM 大缓存基带
  RedCap (FR1 20 MHz 1R):  1×天线 ──► 廉价 SPDT 射频开关 (省掉双工器!) ──► 1×LNA/混频 ──►  30.72 MSps ADC ──► 单流 64-QAM 轻量基带

【空口无感共存：100 MHz 基站载波内的 RedCap 20 MHz 专用 BWP 接入流】
  ┌─────────────────────────── 5G NR gNB 100 MHz 小区载波 (273 PRBs @ 30 kHz) ───────────────────────────┐
  │   普通手机宽带调度区 (Active BWP ≤ 100 MHz)   │ RedCap 专属初始/工作 BWP (≤ 20 MHz, 51 PRBs) │        │
  └──────────────────────────────────────────────┴──────────────────────▲───────────────────────┴────────┘
                                                                        │
    1. 读 SIB1 (校验 intraFreqReselectionRedCap 准入) ──► 2. Msg1(专属PRACH) 或 Msg3(专属LCID) 尽早上报 RedCap 身份
    ──► 3. 基站将其锚定在 20 MHz 窄 BWP 内调度，豁免宽带 CSI 测量并放宽异频 RRM 邻区扫描!
```

### 1.1 标准 eMBB vs Rel-17 RedCap vs Rel-18 eRedCap 精确裁剪账本

依据 **3GPP TR 38.875 Section 7.10（Table 7.10-1 官方成本削减评估）** 与 **TS 38.101-1 / TS 38.306** [1, 3, 4]，三代 5G 终端与 4G LTE Cat.1 bis 的硬指标及硅片/射频 BOM 削减贡献对比如下：

| 硬件维度 | Rel-15 标准 eMBB UE | **Rel-17 RedCap（TR 38.875）** | **Rel-18 eRedCap（TR 38.865）** | 对照：4G LTE Cat.1 bis |
| :--- | :--- | :--- | :--- | :--- |
| **FR1 最大射频带宽** | $100\text{ MHz}$ | **$20\text{ MHz}$**（基带 FFT/ADC 缩 $5\times$） | 射频仍 $20\text{ MHz}$；**PDSCH/PUSCH 数据基带限流 $5\text{ MHz}$** | $20\text{ MHz}$（单流接收） |
| **强制接收天线数** | $4\text{R}$（大部分频段强制） | **$1\text{R}$ 或 $2\text{R}$**（砍掉 $2\sim 3$ 条 RF 链） | **$1\text{R}$（主力）** 或 $2\text{R}$ | $1\text{R}$（bis 单天线版） |
| **最大下行 MIMO 层数** | $4$ 层 | **$1$ 层（$1\text{R}$）或 $2$ 层（$2\text{R}$）** | **$1$ 层** | $1$ 层 |
| **双工体制支持** | 全双工 FDD + TDD | 全双工 FDD / TDD + **可选半双工 HD-FDD** | 全双工 / TDD / **HD-FDD** | 全双工 FDD / TDD |
| **最高强制调制阶数** | 下行 256-QAM / 上行 64-QAM | **上下行均放宽为 64-QAM**（256-QAM 可选） | 64-QAM | 下行 64-QAM / 上行 16-QAM |
| **综合 Modem+RFFE BOM 降幅** | $0\%$（基准 $100\%$） | **FDD 1R HD-FDD 降 $\sim 65\%$；TDD 2R 降 $\sim 50\%$** [1] | 在 R17 基础上基带成本**再降 $\sim 15\%\sim 20\%$** [2] | 极低（成熟 4G 工艺，无 5GC） |

**为什么“半双工 HD-FDD + 1R + 20 MHz”能砍掉 $65\%$ 成本？**
1. **省掉昂贵的声表面波/体声波双工器阵列**：在全双工 FDD 中，终端必须同一微秒在 $f_{\text{UL}}$ 以 $+23\text{ dBm}$ 发射并在相隔几十 MHz 的 $f_{\text{DL}}$ 接收 $-95\text{ dBm}$ 信号，每个支持频段都必须焊接一颗高陡度、高功率耐受的 BAW/SAW 双工器（工业全球通模组需支持 $8\sim 12$ 个 FDD 频段，双工器组占射频前端 BOM 过半！）。切换为 **HD-FDD Type A** 后，终端同一时刻只发或只收，**仅用一颗几美分的宽带多掷 CMOS 射频开关（SPnT）就能替代整排双工器**，且省去了收发自干扰抑制电路 [1]；
2. **基带 SRAM 与 ADC 断崖瘦身**：带宽从 $100\text{ MHz}$ 缩至 $20\text{ MHz}$、层数从 $4$ 缩至 $1$ 后，ADC 采样率从 $245.76\text{ MSps}$ 降至 $30.72\text{ MSps}$，占据基带芯片近一半硅片面积的 **HARQ 译码软比特缓冲区（LLR Soft Buffer）直接缩小至原来的 $\frac{1}{5} \times \frac{1}{4} = \frac{1}{20}$**！Rel-18 eRedCap 之所以保留 $20\text{ MHz}$ 射频接收（为了无需修改现网基站 $20\text{ MHz}$ 同步块 SSB 与控制信道 CORESET#0）而只把数据信道 PDSCH/PUSCH 峰值速率硬件封顶在 **$10\text{ Mbps}$**，正是为了把这块 HARQ 软比特 SRAM 再砍掉四分之三 [2]。

---

## 2. 手算算例：用 3GPP TS 38.306 公式推导 RedCap 各形态真实物理峰值速率

芯片手册上常印着“RedCap 峰值下行 $220\text{ Mbps}$”，而现场实测单天线工业传感器只有 $40\sim 60\text{ Mbps}$。差距完全源自天线分支、双工时隙占比与调制选配项，可用 **3GPP TS 38.306 Section 4.1.2** 官方 NR 物理层吞吐率公式逐项手算还原 [4]：

$$R_{\max}(\text{Mbps}) = 10^{-6} \cdot v_{\text{Layers}} \cdot Q_m \cdot f \cdot R_{\max,\text{code}} \cdot \frac{N_{\text{PRB}}^{BW,\mu} \cdot 12}{T_s^{\mu}} \cdot (1 - \text{OH}) \cdot \alpha_{\text{duplex}}$$

### 2.1 参数代入（FR1 $3.5\text{ GHz}$ / $2.1\text{ GHz}$ 主流部署配置）

- **带宽与子载波网格**：取主流 $\mu = 1$（子载波间隔 $\text{SCS} = 30\text{ kHz}$），单 OFDM 符号平均周期（含常规循环前缀 CP）为：

    $$T_s^{\mu=1} = \frac{10^{-3}\text{ s}}{14 \times 2^1} = \mathbf{35.7143 \times 10^{-6}\text{ s}}$$

    查 **3GPP TS 38.101-1 Table 5.3.2-1**，$20\text{ MHz}$ 信道带宽在 $30\text{ kHz}$ SCS 下配置的最大资源块数为 **$N_{\text{PRB}}^{20\text{MHz},1} = 51\text{ PRBs}$**（每符号含 $51 \times 12 = 612$ 个数据子载波，瞬时调制符号率 $\frac{612}{35.7143\,\mu\text{s}} = \mathbf{17.136 \times 10^6\text{ symbols/s}}$）。
- **编码与调制**：缩放因子 $f = 1$，LDPC 最大码率常数 $R_{\max,\text{code}} = \frac{948}{1024} = \mathbf{0.92578}$；RedCap 基础调制 64-QAM（$Q_m = 6$，每符号净信息比特上限 $6 \times 0.92578 = 5.5547\text{ bits/sym}$）；标准开销系数（TS 38.306 FR1）：下行 $\text{OH}_{\text{DL}} = 0.14$，上行 $\text{OH}_{\text{UL}} = 0.08$。

### 2.2 四种典型硬件/双工组合速率逐步演算

1. **先算 $100\%$ 连续排满时的单流（$v_{\text{Layers}} = 1$）瞬时基底速率**：
    - 下行单流基底：$R_{\text{DL,base}} = 10^{-6} \times 1 \times 5.5547 \times 17.136 \times 10^6 \times (1 - 0.14) = \mathbf{81.86\text{ Mbps}}$；
    - 上行单流基底：$R_{\text{UL,base}} = 10^{-6} \times 1 \times 5.5547 \times 17.136 \times 10^6 \times (1 - 0.08) = \mathbf{87.57\text{ Mbps}}$。

2. **乘入真实双工占空系数 $\alpha_{\text{duplex}}$ 与天线层数 $v_{\text{Layers}}$**：
    - **配置 A（工业主流 $1\text{R}1\text{T}$ 单天线 + 公网 `DDDSU` TDD 帧结构）**：在 $2.5\text{ ms}$（70 个符号）周期内，3 个下行时隙加特殊时隙含 52 个下行符号（$\alpha_{\text{DL}} = 52/70 = 74.29\%$），1 个上行时隙加特殊时隙含 16 个上行符号（$\alpha_{\text{UL}} = 16/70 = 22.86\%$）：

        $$R_{\text{DL,A}} = 81.86 \times 0.7429 = \mathbf{60.8\text{ Mbps}}, \qquad R_{\text{UL,A}} = 87.57 \times 0.2286 = \mathbf{20.0\text{ Mbps}}$$

    - **配置 B（高阶视频 $2\text{R}1\text{T}$ 双天线 + `DDDSU` TDD）**：下行开启双流 $2\times 2$ MIMO（$v_{\text{Layers}} = 2$），上行仍为单流：

        $$R_{\text{DL,B}} = 2 \times 60.8 = \mathbf{121.6\text{ Mbps}}, \qquad R_{\text{UL,B}} = \mathbf{20.0\text{ Mbps}}$$

    - **配置 C（极简低成本可穿戴 $1\text{R}1\text{T}$ 半双工 HD-FDD）**：同一时刻只收或只发，扣除收发频点切换保护时间后按 $\alpha_{\text{DL}} = 50\%, \alpha_{\text{UL}} = 45\%$ 交替调度：

        $$R_{\text{DL,C}} = 81.86 \times 0.50 = \mathbf{40.9\text{ Mbps}}, \qquad R_{\text{UL,C}} = 87.57 \times 0.45 = \mathbf{39.4\text{ Mbps}}$$

    - **配置 D（宣传册极限值：$2\text{R}$ 全双工 FDD，$\alpha_{\text{DL}} = 100\%$，叠加可选 256-QAM $Q_m = 8$ 且切至 $15\text{ kHz}$ SCS $106\text{ PRBs}$）**：
        单流速率涨至 $81.86 \times \frac{8}{6} \times \frac{106}{102} = 113.4\text{ Mbps}$，双流全双工 FDD 下行方才触及 **$226.8\text{ Mbps}$**！选型时切忌把配置 D 的极限数字套用到配置 A/C 的单天线廉价模组上。

---

## 3. 失效边界与覆盖补偿代价

### 3.1 $4\text{R} \to 1\text{R}$ 引发的 $8\sim 10\text{ dB}$ 链路预算塌陷

裁剪天线绝不是免费的午餐。当终端从旗舰手机的 $4$ 接收天线砍为智能手表的 $1$ 接收天线（$4\text{R} \to 1\text{R}$）时，下行物理信道（PDSCH、PDCCH 与广播消息）会立刻遭受双重物理打击 [1]：
1. **阵列孔径接收功率硬损失**：直接丢失 4 路最大比合并（MRC）增益 $10\log_{10}(4) = \mathbf{6.02\text{ dB}}$；
2. **多径空间分集阶数归零**：4 根天线同时落入瑞利深衰落波谷的概率极低，而单根微型手表天线（自身辐射效率往往还比手机低 $3\text{ dB}$）一旦停在半波长驻波死点，为维持 $\text{BLER} \le 10\%$ 所需的平均信噪比门限还要额外恶化 **$2.5\sim 4.0\text{ dB}$**。

合计 **$8.5\sim 10\text{ dB}$ 的下行覆盖亏空**，意味着在手机仍有两格 5G 信号的车间角落或地下车库，未做补偿的 $1\text{R}$ RedCap 终端会率先解不出下行控制信道（PDCCH）或随机接入响应（Msg2）而脱网。**3GPP TR 38.875 Section 6** 对此规定了必选的覆盖恢复补偿手段：gNB 通过 Msg1/Msg3 识别出 $1\text{R}$ RedCap 终端后，须为其单独放大 PDCCH 聚合等级（如升至 AL8/AL16）并对 PDSCH / Msg4 启用跨时隙重复传输——代价则是边缘单终端空口时频占用翻倍、边缘吞吐率回落至 Mbps 级 [1]。

### 3.2 现网驻留硬门槛：强绑定 5G SA 且禁用 NSA

RedCap 与 eRedCap **仅定义在 5G SA（独立组网，gNB 直连 5GC）架构下，完全不支持 5G NSA（EN-DC 双连接）** [3]。在尚未完成 5G SA 升级的海外运营商网络中，RedCap 模组只能回落驻留到 4G LTE 模块；即便在已建成 5G SA 的网络中，若基站侧尚未升级至 Rel-17 软件并在 `SIB1` 中开启 `intraFreqReselectionRedCap` 准入比特及专用初始 BWP，RedCap 终端搜到 5G 信号也会被基站视为非法能力组合直接拦截（Cell Barred）。

### 3.3 省电测量放宽（Relaxed RRM）的移动越区边界

为帮助电池可穿戴设备续航数天，Rel-17 引入了长达 $10.24\text{ s}$ 的 `RRC_INACTIVE` 扩展非连续接收（eDRX）以及针对静止/低速终端的无线资源管理测量豁免（Relaxed RRM，当服务小区 RSRP 波动小于门限时成倍拉长邻区扫描间隔）[3]（与传统低速蜂窝对比参见 [LTE Cat-M1 与 NB-IoT 对比](lte-cat-m1-vs-nbiot.md)）。若工程人员将“静止传感器测量豁免配置档”误烧录到时速 $25\text{ km/h}$ 的厂区物流牵引车上，终端在驶出微基站覆盖边缘时会因邻区测量滞后而错过切换窗口，触发百毫秒级无线链路失败（RLF）重连中断。

---

## 参考文献

1. 3GPP TR 38.875, *Study on support of reduced capability NR devices*, Release 17, v17.0.0, Mar. 2021 (Section 6 Coverage recovery; Section 7.10 Complexity/cost reduction evaluation Table 7.10-1).
2. 3GPP TR 38.865, *Study on further NR RedCap UE complexity reduction*, Release 18, v18.0.0, Mar. 2023 (eRedCap 10 Mbps peak rate & baseband buffer reduction).
3. 3GPP TS 38.101-1, *NR; User Equipment (UE) radio transmission and reception; Part 1: Range 1 Standalone*, Release 17/18, 2023 (RedCap bandwidth, 1R/2R RX branches, and HD-FDD Type A specifications).
4. 3GPP TS 38.306, *NR; User Equipment (UE) radio access capabilities*, Release 17, 2023 (Section 4.1.2 Approximate maximum data rate calculation formula).
5. S. Moloudi, M. Mozaffauff, X. Lin, et al., "5G NR-Light (RedCap): Bridging the Gap Between eMBB and Massive IoT," *IEEE Wireless Communications*, vol. 28, no. 6, pp. 12–19, Dec. 2021.
6. R. Ratasuk, N. Mangalvedhe, G. Xiong, et al., "5G RedCap for IoT and Wearables," *IEEE Communications Standards Magazine*, vol. 7, no. 2, pp. 32–39, June 2023.
