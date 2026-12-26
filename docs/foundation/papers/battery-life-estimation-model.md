---
schema_version: '1.0'
id: battery-life-estimation-model
title: IoT电池寿命估算模型与实测验证
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 14
prerequisites:
  - battery-management-bms
tags:
  - 电池寿命
  - Peukert
  - 功耗模型
  - PPK2
  - 锂亚电池
  - CR2032
  - 能量预算
---
# IoT电池寿命估算模型与实测验证

## 1. 工程痛点：为什么按数据手册“算出来能撑 5 年”的 CR2032 传感器，发给客户不到 9 个月就全部掉线？

电池寿命是无线 IoT 节点最硬的商业承诺指标之一，也是现场打脸最惨重的重灾区。工程师拿着 Excel 把 MCU 睡眠电流与无线发射电流做个简单加权平均，再用电池标称容量一除，往往高估实际寿命 **$2\text{–}5$ 倍**！真实世界吃掉其余 $60\%\text{–}80\%$ 电量的五大隐形黑洞分别是：
1. **高脉冲电流下的电池容量塌缩（Peukert 效应与内阻提前触及截止电压）**：一颗 `CR2032` 标称容量 $225\text{ mAh}$ 是在 **$0.2\text{ mA}$ 极微弱恒流**下测出的！一旦 BLE 或 LoRa 频繁发射 $15\text{–}25\text{ mA}$ 脉冲，高内阻（新电池 $15\ \Omega$，放一半电且 $-10\,^\circ\text{C}$ 时飙至 $80\ \Omega$！）导致端电压在电池还有 $40\%$ 化学电量时就跌破 MCU 的 $2.0\text{ V}$ 欠压截止门限！
2. **忽略自放电与温度降额**：把电池当成理想零漏电水桶，未扣除镍氢/锂电每年 $2\%\text{–}10\%$ 的化学自放电以及低温下可用容量折半的物理特性。
3. **漏算“非标称异常状态”功耗（弱网重传与寻网死循环）**：实验室里信号满格，NB-IoT 上报一次只要 $2.5\text{ s}$；装到地下室井盖后，模组反复重试搜索基站、爬升发射功率到 $+23\text{ dBm}$ 且触发 $32\times$ 重复发送，单次上报能耗暴涨 **$20$ 倍**！
4. **DC-DC / LDO 转换效率未按轻重载分段计入**：在睡眠期漏算稳压器 $I_q$，在发射期错按额定峰值效率而非真实压差效率换算电池侧抽取电流。

---

## 2. 四态占空比能耗分解模型与真实电池修正方程

任何周期性 IoT 节点的能耗轮廓都可以精确拆解为四个离散状态（外加非周期弱网重传期望项）：

```text
电流 I(t)
  ^
  │       ┌─┐  [State 4: 无线发射 TX] (I_tx = 25~180 mA, t_tx)
  │       │ │┌───┐  [State 3: 接收窗 RX/ACK] (I_rx = 12~40 mA, t_rx)
  │   ┌───┘ ││   │  [State 2: 唤醒+传感器采样+MCU 计算] (I_act = 3~15 mA, t_act)
  │   │     ││   │
  ├───┴─────┴┴───┴────────────────────────────────────────────────────────► 时间 t (周期 T_cycle)
  └─── [State 1: 深度休眠 Sleep] (I_sleep = 1~10 μA, 占空比 > 99%!)
```

### 2.1 计入电源效率、自放电与可用容量降额的精确寿命方程

先求单个上报周期 $T_{\text{cycle}}$ 内从**电池正极实际抽走的平均电流 $I_{\text{avg, batt}}$**（注意每一态的器件电流须除以该负载点对应的电源转换效率 $\eta_k$ 并计入稳压器静态电流 $I_q$）：

$$I_{\text{avg, batt}} = \frac{1}{T_{\text{cycle}}}\sum_{k=1}^{M} \left(\frac{V_{\text{sys}} I_k}{V_{\text{batt}}\, \eta_k} + I_q\right) t_k + I_{\text{self\_discharge}}$$

其中化学自放电等效泄漏电流按年自放电率 $r_{\text{sd}}$（如锂亚 $\text{Li-SOCl}_2$ 约 $1\%/\text{yr}$，锂锰 `CR2032` 约 $1.5\%/\text{yr}$，普通锂离子约 $3\%\text{–}5\%/\text{yr}$）折算为 $I_{\text{sd}} \approx \frac{Q_{\text{nom}} \cdot r_{\text{sd}}}{8766\text{ h}}$。

再引入温度、老化与脉冲内阻降额综合可用容量系数 $K_{\text{eff}} \in [0.55,\ 0.85]$（由实测截止电压曲线定标），并针对大电流脉冲倍率引入 **Peukert 修正**（$Q_{\text{eff}} = Q_{\text{nom}} (I_{\text{ref}} / I_{\text{pulse}})^{k_p - 1}$，锂电 $k_p \approx 1.03\text{–}1.08$，铅酸 $1.15\text{–}1.30$），最终得到工程可靠寿命 $L_{\text{years}}$：

$$L_{\text{years}} = \frac{K_{\text{eff}} \cdot Q_{\text{nom}}\ (\text{mAh})}{I_{\text{avg, batt}}\ (\text{mA}) \times 8766\ (\text{h/yr})}$$

---

## 3. 完整不跳步手算算例：LoRaWAN 户外土壤监测节点的 5 年电池寿命核算

**硬件配置**：采用单节 $3.6\text{ V}$ `ER18505`（A 型）能量型锂亚硫酰氯电池（标称容量 $Q_{\text{nom}} = 4{,}000\text{ mAh}$，年自放电率 $r_{\text{sd}} = 1.0\%/\text{yr}$，并联一颗 $100\text{ mF}$ 脉冲混合超级电容 SPC 应对发射峰值以保护电池电压不跌落，从而使综合有效可用容量系数达到 $K_{\text{eff}} = 0.80$，即有效电量 $3{,}200\text{ mAh}$）。节点每 $T_{\text{cycle}} = 900\text{ s}$（15 分钟）唤醒采样并上报一次（SF10 扩频，空口发射时长 $t_{\text{tx}} = 370\text{ ms}$，含 RX1 接收窗 $t_{\text{rx}} = 120\text{ ms}$，预期 $10\%$ 丢包重传系数 $1.10$）：

逐项计算每个 $900\text{ s}$ 周期内电池端消耗的电荷量（单位：$\text{mA}\cdot\text{s} = \text{mC}$）：
1. **深度休眠态（含 MCU Stop2 + `TPS7A02` LDO + 超级电容漏电 $1.5\ \mu\text{A}$）**：
    $I_{\text{sleep}} = 4.2\ \mu\text{A} = 0.0042\text{ mA}$，持续 $899.2\text{ s}$：

    $$Q_{\text{sleep}} = 0.0042 \times 899.2 = \mathbf{3.777\text{ mC}}$$

2. **唤醒采样与传感器上电稳态（土壤水分/温度传感器 + MCU 活跃）**：
    $I_{\text{act}} = 12.0\text{ mA}$，持续 $t_{\text{act}} = 0.25\text{ s}$：

    $$Q_{\text{act}} = 12.0 \times 0.25 = \mathbf{3.000\text{ mC}}$$

3. **LoRa $+17\text{ dBm}$ 发射（含 $10\%$ 弱网重传期望）**：
    射频 PA 电流 $I_{\text{tx}} = 85.0\text{ mA}$，持续 $0.37\text{ s} \times 1.10 = 0.407\text{ s}$：

    $$Q_{\text{tx}} = 85.0 \times 0.407 = \mathbf{34.595\text{ mC}}$$

4. **RX1 下行接收确认窗（$1.10\times$）**：
    $I_{\text{rx}} = 11.0\text{ mA}$，持续 $0.12\text{ s} \times 1.10 = 0.132\text{ s}$：

    $$Q_{\text{rx}} = 11.0 \times 0.132 = \mathbf{1.452\text{ mC}}$$

**汇总周期能耗与电池寿命**：
- 单周期工作总电荷：$Q_{\text{work}} = 3.777 + 3.000 + 34.595 + 1.452 = \mathbf{42.824\text{ mC}}$（可见 **LoRa 发射独吃 $80.8\%$ 能耗**，若盲目花两个月把休眠电流从 $4.2\ \mu\text{A}$ 抠到 $2.0\ \mu\text{A}$，整机续航仅提升 $4.6\%$；反之把发射速率从 SF10 经 ADR 调到 SF8 空口时间缩为 $1/4$，总续航直接翻倍！）；
- 折合平均工作电流：$I_{\text{work}} = \frac{42.824\text{ mC}}{900\text{ s}} = \mathbf{47.58\ \mu\text{A}}$；
- 计入电池年自放电等效电流：$I_{\text{sd}} = \frac{4000\text{ mAh} \times 0.01}{8766\text{ h}} \approx \mathbf{4.56\ \mu\text{A}}$；
- 总平均消耗电流：$I_{\text{avg, batt}} = 47.58 + 4.56 = \mathbf{52.14\ \mu\text{A}\ (0.05214\text{ mA})}$；
- 最终可靠寿命预期：

    $$L_{\text{years}} = \frac{0.80 \times 4{,}000\text{ mAh}}{0.05214\text{ mA} \times 8766\text{ h/yr}} = \frac{3200}{457.06} \approx \mathbf{7.00\text{ 年}}$$

    （相比未加 $K_{\text{eff}}$ 与自放电的朴素估算 $9.6\text{ 年}$ 挤出了 $27\%$ 水分，稳守 5 年质保底线！）。

---

## 4. 生产级实测验证闭环与自动化 Python 能量积分脚本

绝不能只靠数据手册加减法验收续航！研发收口必须用 **Nordic PPK2 / Joulescope / Otii Arc** 以 $100\text{ kSPS}$ 采样率录制至少 3 个完整业务周期（含一次弱网重传与低温 $-20\,^\circ\text{C}$ 放电脉冲测试）的真实 `.csv` 电流波形并直接数值积分：

```python
import numpy as np

def estimate_battery_life_from_ppk_trace(
    timestamps_s: np.ndarray,
    current_ma: np.ndarray,
    nom_capacity_mah: float,
    k_eff: float = 0.78,
    annual_self_discharge: float = 0.015,
) -> dict:
    """对 PPK2/Joulescope 实测高精度电流波形执行梯形积分，输出真实平均电流与保守续航年数"""
    duration_s = float(timestamps_s[-1] - timestamps_s[0])
    # 梯形数值积分计算真实抽取电荷 (mA*s)，天然捕捉所有唤醒尖峰与电容充电涌流！
    charge_mas = float(np.trapezoid(current_ma, timestamps_s))
    i_work_ma  = charge_mas / duration_s
    i_sd_ma    = (nom_capacity_mah * annual_self_discharge) / 8766.0
    i_total_ma = i_work_ma + i_sd_ma
    life_years = (k_eff * nom_capacity_mah) / (i_total_ma * 8766.0)
    return {
        "i_work_uA": round(i_work_ma * 1e3, 2),
        "i_self_discharge_uA": round(i_sd_ma * 1e3, 2),
        "i_total_uA": round(i_total_ma * 1e3, 2),
        "estimated_years": round(life_years, 2),
    }
```

---

## 5. 真实失效边界与电池选型红线

1. **能量型锂亚电池（$\text{Li-SOCl}_2$）的“钝化膜电压滞后（Voltage Delay）”**：
    锂亚电池在长期微安级静置或高温存储后，锂负极表面会生长一层氯化锂（$\text{LiCl}$）绝缘钝化膜。一旦突然抽取 $80\text{ mA}$ 蜂窝/LoRa 脉冲，前几十毫秒端电压会骤降到 $2.0\text{ V}$ 以下直接重启 MCU！**解决方案**：要么并联一颗专用的高脉冲混合层电容（HLC/SPC，漏电 $<1\ \mu\text{A}$），要么固件每周执行一次 $2\text{ mA} \times 50\text{ ms}$ 温和去钝化小脉冲。
2. **严禁用 `CR2032` 直驱峰值电流 $>15\text{ mA}$ 的无线发射（如 Wi-Fi / 蜂窝 / 高功率 Sub-GHz）**：
    `CR2032` 持续放电推荐仅 $0.2\text{ mA}$，脉冲尽量压在 $\le 10\text{ mA}$ 并紧贴电池并联 $47\text{–}100\ \mu\text{F}$ 低漏电固态/陶瓷储能电容以削平发射尖峰电流。

---

## 参考文献

[1] Texas Instruments, *Coin Cells and Peak Current Draw (CR2032 Effective Capacity Reduction Under BLE Pulsed Loads)*, White Paper SWRA349, 2010.  
[2] Tadiran Batteries, *Lithium Thionyl Chloride ($\text{Li-SOCl}_2$) Passivation, Self-Discharge and PulsesPlus Hybrid Layer Capacitor Technical Guide*, 2021.  
[3] Nordic Semiconductor, *Online Power Profiler & Power Profiler Kit II (PPK2) Measurement Methodology*, Technical Documentation, 2023.  
[4] D. Linden and T. B. Reddy, *Linden's Handbook of Batteries*, 5th ed., McGraw-Hill, 2019 (Peukert Exponent & Low-Temperature Discharge Derating).
