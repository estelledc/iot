---
schema_version: '1.0'
id: lpwan-interference-coexistence-study
title: LPWAN技术间干扰共存研究
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 22
prerequisites:
  - lpwan-comparison
  - lpwan-capacity-planning-dense
tags:
  - LPWAN
  - 共存
  - 干扰
  - LoRaWAN
  - Sigfox
  - ISM
  - 占空比
---
# LPWAN技术间干扰共存研究

在欧洲 $868\text{ MHz}$（ETSI EN 300 220，其中最热门的 `g1` 子段 $868.0\sim 868.6\text{ MHz}$ 总宽仅 **$600\text{ kHz}$**！）与北美 $902\sim 928\text{ MHz}$ 免授权 Sub-GHz ISM 频段里，挤满了完全互不沟通、波形迥异的“邻居”：**LoRaWAN（$125\text{ kHz}$ 宽带啁啾 CSS）、Sigfox（$100\text{ Hz}$ 超窄带 UNB DBPSK）、MIOTY（电报分割）、无线 M-Bus（FSK）、Wi-Fi HaLow（$1\sim 2\text{ MHz}$ OFDM）、Z-Wave 以及大量老式 $868\text{ MHz}$ 车库门/报警器**。

早期 LPWAN 宣传常制造一种错觉：“LoRa 不同扩频因子（SF）彼此完全正交，且扩频处理增益高达 $30\text{ dB}$，因此百毒不侵。”然而大量外场实测与暗室隔离度测试揭穿了这一神话：**不仅跨技术（如 Sigfox 窄带尖峰打进 LoRa 信道，或 HaLow 宽带 OFDM 碾压 LoRa）存在严重的非对称压制，连 LoRa 自己的不同 SF 之间也并非绝对正交**！算清同/跨体制的精确信号干扰比（SIR）隔离门限矩阵，是高密度城市部署免授权 LPWAN 不翻车的前提。

---

## 1. 同频段异构波形碰撞机制：宽打窄 vs 窄打宽的非对称物理

```text
频谱功率谱密度 (PSD) 共存冲突示意 (欧洲 868.0 ~ 868.6 MHz 共用 600 kHz 频段):
功率 PSD
  ^   [Sigfox 100Hz 极高尖峰]       ┌──── LoRa 125 kHz 信道 ────┐
  |          │                      │  (平坦扩频，低于热噪底)    │
  |          │   ┌── wM-Bus FSK ──┐ │                           │
  |  ────────┴───┴────────────────┴─┴───────────────────────────┴────► 频率 f
  |<─────────────────────── Wi-Fi HaLow 1 MHz 宽带 OFDM 覆盖全场 ────►|
```

1. **同体制内部：LoRa 跨 SF “准正交”真相（Croce et al. 实测隔离矩阵）**：
    因为不同 SF 的啁啾扫频斜率 $\mu = BW^2 / 2^{SF}$ 不同，接收端对目标 SF 做去斜（Dechirp）FFT 时，另一个不同 SF 的干扰啁啾不会被压缩成单根谱峰，而是被展宽摊平在所有 FFT 仓里。理论上看似正交，但**只要跨 SF 干扰信号到达网关的功率比目标信号强出临界门限 $\text{SIR}_{\text{inter}}$（典型为 $+16\sim +25\text{ dB}$，即干扰比目标强 $40\sim 300$ 倍），展宽后的干扰底噪就会淹没目标谱峰，导致解调失败！**
    例如：一台距网关 $50\text{ m}$ 的近端 SF7 节点（到达功率 $-65\text{ dBm}$），与一台距网关 $3\text{ km}$ 的边缘 SF12 节点（到达功率 $-120\text{ dBm}$，相差 **$55\text{ dB}$**！）同时发射——哪怕它们 SF 不同，近端 SF7 也会把远端 SF12 撞死！
2. **跨体制干扰：Sigfox UNB（$100\text{ Hz}$）撞上 LoRa CSS（$125\text{ kHz}$）**：
    - **Sigfox 干扰 LoRa（窄打宽，相对温柔）**：LoRa 接收机解扩时，持续 $2\text{ s}$ 的 $100\text{ Hz}$ Sigfox 单频尖峰被本地下啁啾混频后反被展宽成一条均匀扫频斜线摊进全部 $2^{SF}$ 个 FFT 仓，LoRa 凭借扩频处理增益对同带窄带干扰具有极强耐受力（SF12 可容忍比自身强 **$+15\sim +20\text{ dB}$** 的 Sigfox 窄带干扰仍正常译码！但若 Sigfox 终端就装在 LoRa 网关旁 $10\text{ m}$ 处使干扰高出 $+35\text{ dB}$，仍会触发前端 LNA 阻塞或淹没解调）；
    - **LoRa 干扰 Sigfox（宽打窄，局部碾压）**：LoRa 的 $125\text{ kHz}$ 能量虽比 Sigfox 宽 $1250$ 倍，但当一台近端高功率 LoRa 节点在网关附近以 SF12 持续发射 $1.5\text{ s}$ 时，落入 Sigfox $100\text{ Hz}$ 接收滤波器内的部分功率谱密度依然会瞬间抬高底噪 $15\sim 30\text{ dB}$，迫使 Sigfox 只能依赖其**3 次不同随机频点重发**的频率分集逃生！
3. **宽带 OFDM（Wi-Fi HaLow $1\sim 2\text{ MHz}$）对 LoRa/Sigfox 的单向失聪碾压**：
    HaLow 遵循 LBT/CSMA-CA，但其能量检测门限约 $-90\sim -95\text{ dBm}$，根本“听不见” $-115\text{ dBm}$ 的远端 LoRa 信号，于是直接开火，一帧 $1\text{ MHz}$ OFDM 瞬间覆盖 $5\sim 8$ 个 LoRa 信道。

---

## 2. 精确干扰共存门限矩阵与不跳步手算算例

根据 Croce et al.（IEEE Comm. Lett. 2018）与 Reynders et al. 实验室实测的 **LoRa 同频 SIR 临界门限（目标信号功率 $P_{\text{sig}}$ 减去干扰信号功率 $P_{\text{int}}$ 必须大于表值才能存活，单位 $\text{dB}$）**：

| 目标接收 SF | 同 SF 干扰（捕获效应门限） | 跨 SF 干扰（例：受 SF7 干扰） | 受同带 $100\text{ Hz}$ Sigfox UNB 干扰 | 受同带 FSK（50 kbps）干扰 |
|---|---|---|---|---|
| **SF7** | **$+6\text{ dB}$** | — | $-6\text{ dB}$ | $-4\text{ dB}$ |
| **SF9** | **$+6\text{ dB}$** | $-13\text{ dB}$ | $-12\text{ dB}$ | $-10\text{ dB}$ |
| **SF10** | **$+6\text{ dB}$** | $-16\text{ dB}$ | $-15\text{ dB}$ | $-13\text{ dB}$ |
| **SF12** | **$+6\text{ dB}$** | **$-25\text{ dB}$** | $-20\text{ dB}$ | $-18\text{ dB}$ |

### 手算算例：为什么城市屋顶共享杆上的近端干扰会让边缘 SF12 丢包翻倍？

**现场排查案例**：某城市 LoRaWAN 网关（EU868，$868.1\text{ MHz}$）原本稳定接收 $2.5\text{ km}$ 外的地下室 SF12 水表（到达网关功率 $P_{\text{sig}} = -126.0\text{ dBm}$，高出灵敏度 $-137\text{ dBm}$ 整整 $11\text{ dB}$）。某天大楼物业在同一栋楼距网关仅 $d_{\text{int}} = 60\text{ m}$ 处装了一批另一家公司的 **SF7 智能路灯节点**（发射功率 $+14\text{ dBm}$，室外视距损耗 $\text{FSPL}(60\text{ m}, 868\text{ MHz}) = 20\log_{10}(0.06)+20\log_{10}(868)+32.44 = \mathbf{66.8\text{ dB}}$，加轻微遮挡总损耗 $75\text{ dB}$）。

1. **计算近端 SF7 路灯到达网关的干扰功率**：

    $$P_{\text{int}} = +14.0 - 75.0 = \mathbf{-61.0\text{ dBm}}$$

2. **核算目标 SF12 水表的真实信干比 $\text{SIR}$**：

    $$\text{SIR} = P_{\text{sig}} - P_{\text{int}} = -126.0 - (-61.0) = \mathbf{-65.0\text{ dB}}$$

3. **对照跨 SF 隔离门限（$-25.0\text{ dB}$）**：
    $-65.0\text{ dB} \ll -25.0\text{ dB}$（**超标整整 $40\text{ dB}$！**）。哪怕 SF7 路灯与 SF12 水表用了完全不同的扩频因子，只要 SF7 路灯在这 $1.48\text{ s}$ 长的 SF12 水表发包窗内哪怕只冒头发射 $50\text{ ms}$——如果该冲突恰好落入水表帧前导码同步或关键汉明码块，水表包就当场暴毙！
4. **若该 $60\text{ m}$ 处有 $N_{\text{lamp}} = 50$ 盏 SF7 路灯，每盏每 $60\text{ s}$ 在 $868.1\text{ MHz}$ 占空 $50\text{ ms}$**：
    路灯群在该频点上的总时间占空率 $\lambda_{\text{int}} \approx \frac{50 \times 0.05}{60} = 4.17\%$，而在长达 $T_{\text{SF12}} = 1.48\text{ s}$ 的脆弱窗口内遭遇至少 1 次强 SF7 撞击的概率高达：

    $$P_{\text{hit}} = 1 - e^{-\frac{50}{60}\times (1.48 + 0.05)} = 1 - e^{-1.275} = \mathbf{72.1\%}!$$

    边缘水表投递率从 $99\%$ 瞬间暴跌至 $28\%$！

---

## 3. 工程共存缓解组合拳与真实失效边界

1. **严格执行近端节点上行发射功率下调（ADR Power Control）**：
    上述算例中，若近端 $60\text{ m}$ 路灯开启 ADR 将发射功率从 $+14\text{ dBm}$ 自动压低至 $+2\text{ dBm}$（最低档），至少先削掉 $12\text{ dB}$ 近远压制；更彻底的办法是**频点硬错开**：把私有 LoRaWAN 业务迁离拥挤的 `868.1/868.3/868.5 MHz` 公共默认三信道，启用 `867.1–867.9 MHz` 扩展信道或北美 `FSB` 错频子带。
2. **网关前端加装高抑制度腔体/SAW 带通滤波器防带外阻塞（Blocking）**：
    很多城市屋顶 LoRa 网关的死因根本不是同频干扰，而是紧挨着 $3\text{ m}$ 外的 **GSM/LTE 900 MHz 蜂窝宏站发射天线（$+46\text{ dBm}$ 狂轰！）**。距离 $3\text{ m}$ 处到达 LoRa 网关口的带外蜂窝信号高达 $+10\text{ dBm}$，远超 SX1302 射频前端 $-10\text{ dBm}$ 的 $1\text{ dB}$ 压缩点（P1dB），把低噪放直接打饱和！所有与蜂窝塔共址的 Sub-GHz 网关**必须串接插损 $<1.5\text{ dB}$、$925\text{ MHz}$ 带外抑制 $>50\text{ dB}$ 的腔体滤波器**。
3. **免授权 ISM 共存没有法律追责权（最终商业边界）**：
    ETSI EN 300 220 与 FCC Part 15 明确规定免授权频段设备“不得要求免受其他合规设备的干扰”。如果隔壁新建工厂合法部署了满占空比的合法 ISM 业务把你厂里的无线传感网彻底淹没，你无权要求对方关机——凡涉及核心工业安防、消防与高额违约赔付的无线链路，必须转向**授权蜂窝频谱（NB-IoT / 私有 5G 专网）** 或具备 50% 抗毁能力的 **MIOTY 电报分割** / 跳频 TSCH。

## 参考文献

[1] D. Croce, M. Gucciardo, S. Mangione, G. Santaromita, and I. Tinnirello, "Impact of LoRa imperfect orthogonality: Analysis of link-level performance," *IEEE Communications Letters*, vol. 22, no. 4, pp. 796–799, Apr. 2018.
[2] B. Reynders, W. Meert, and S. Pollin, "Range and coexistence analysis of long range unlicensed communication," in *Proc. ICT*, Thessaloniki, Greece, May 2016, pp. 1–6.
[3] M. Lauridsen, B. Vejlgaard, I. Z. Kovacs, H. Nguyen, and P. Mogensen, "Interference measurements in the European 868 MHz ISM band with focus on LoRa and SigFox," in *Proc. IEEE WCNC*, San Francisco, CA, USA, Mar. 2017, pp. 1–6.
[4] G. Ferre, "Collision and packet loss analysis in a LoRaWAN network," in *Proc. EUSIPCO*, Kos, Greece, Aug. 2017, pp. 2586–2590.
[5] ETSI, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz; Part 2*, ETSI EN 300 220-2 V3.3.1, 2018.
