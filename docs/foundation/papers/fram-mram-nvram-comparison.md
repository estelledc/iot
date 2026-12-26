---
schema_version: '1.0'
id: fram-mram-nvram-comparison
title: FRAM/MRAM/NVRAM新型非易失存储对比
layer: 1
content_type: comparison
difficulty: intermediate
reading_time: 18
prerequisites:
  - eeprom-vs-flash-data-storage
  - nor-flash-spi-qspi-xip
tags:
  - FRAM
  - MRAM
  - ReRAM
  - NVRAM
  - 非易失存储
  - 磨损均衡
  - IoT数据记录
---

# FRAM/MRAM/NVRAM新型非易失存储对比

在无电池能量收集传感器（靠射频/光能/振动断续供电，每几十毫秒就可能突然断电一次，即**间歇计算 Intermittent Computing**）、汽车事件黑匣子（EDR，碰撞断电前 $5\text{ ms}$ 内必须落盘数千字节轨迹）或高频工业 PLC 断电状态记忆中，传统 NOR Flash 与 EEPROM 的物理短板彻底暴露：Flash 擦除扇区需要 $50\text{ ms}$ 与十几毫安高压电荷泵脉冲，EEPROM 写一页也要干等 $5\text{ ms}$ 且寿命仅 $10^6$ 次——断电前根本来不及落盘，或者一年就被高频状态保存写穿报废。

**铁电存储器（FRAM）**、**磁阻存储器（MRAM / STT-MRAM）**与 **阻变存储器（ReRAM）**摆脱了传统浮栅电子隧穿的高压擦写桎梏，实现了**像 SRAM 一样的纳秒级零等待按字节直写、掉电永不丢失以及近乎无限（$10^{14}\text{–}10^{15}$ 次）的写入耐久度**。

---

## 1. 物理存储机制与核心性能硬对比

| 维度 | **FRAM（铁电存储器）** | **STT-MRAM（自旋转移矩磁阻）** | **ReRAM（阻变存储器）** | **参照基准：EEPROM / NOR Flash** |
|------|------------------------|-------------------------------|-------------------------|----------------------------------|
| **底层物理存储机制** | 锆钛酸铅（PZT）钙钛矿晶体中央离子在电场下的**双稳态极化翻转** | 磁隧道结（MTJ，铁磁层/MgO 势垒）自旋极化方向平行（低阻）与反平行（高阻） | 过渡金属氧化物绝缘层内氧空位**导电细丝的形成与熔断** | 高压电荷泵（$10\text{–}15\text{ V}$）驱动电子穿过氧化层注入浮栅 |
| **写入延迟 (Write Time)** | **无写入等待（总线满速直写，$< 60\text{–}150\text{ ns}$）** | **极快（$15\text{–}50\text{ ns}$，媲美异步 SRAM）** | 较慢（$\sim 1\text{–}100\text{ }\mu\text{s}$） | 极慢（EEPROM $3\text{–}5\text{ ms}$；Flash 擦除 $50\text{–}400\text{ ms}$） |
| **擦写耐久度 (Endurance)** | **$10^{14}\text{ 次}$（读/写合计！）** | **$> 10^{15}\text{ 次}$（实质无限，无读取磨损）** | $10^5\text{–}10^6\text{ 次}$（高于 Flash 但远低于 FRAM/MRAM） | EEPROM $10^6$；NOR Flash $10^4\text{–}10^5$ |
| **写能耗量级** | **极低（比 Flash 省 $100\times$ 以上，约 $1\text{–}5\text{ nJ/Byte}$）** | 低至中等（写电流脉冲略高于 FRAM，待机零漏电） | 极低（适合低成本替代 EEPROM） | 高（须维持高压电荷泵数毫秒，约 $0.5\text{–}2\text{ }\mu\text{J/Byte}$） |
| **片上集成与独立代表芯片** | TI **MSP430FR** 系列片上集成；Fujitsu/Infineon **MB85RS / FM25V** ($4\text{ KB–}1\text{ MB}$) | Everspin **MR25H / EMD** ($128\text{ KB–}32\text{ MB}$)；TSMC/Samsung $22\text{ nm}$ MCU 嵌入式 eMRAM | Fujitsu **MB85AS** 系列 ($512\text{ KB–}1.5\text{ MB}$) | AT24Cxx / W25Qxx |
| **单片参考价格量级** | 贵（$64\text{ KB}$ SPI FRAM 约 $1.5\text{–}3\text{ 美元}$） | 昂贵（$256\text{ KB–}4\text{ MB}$ 约 $4\text{–}15\text{ 美元}$） | 中等（接近高端 EEPROM） | 极便宜（$0.1\text{–}0.8\text{ 美元}$） |

---

## 2. 能量收集“瞬时断电检查点（Checkpoint）”能耗手算对比

假设一颗依靠室内光伏或射频能量收集的无电池传感器（如 TI MSP430FR5994），仅挂了一颗 $C_{\text{store}} = 100\text{ }\mu\text{F}$ 微型储能电容。当电压从 $V_1 = 2.6\text{ V}$ 跌至欠压关断门限 $V_2 = 2.0\text{ V}$ 时，中断触发要求立刻把 $S_{\text{ctx}} = 2{,}048\text{ Bytes}$ 的 CPU 寄存器与传感器运行状态保存进非易失存储器。

1. **储能电容在断电瞬间仅存的可支配能量**：

    $$
    E_{\text{avail}} = \frac{1}{2} C_{\text{store}} \left(V_1^2 - V_2^2\right) = 0.5 \times 100 \times 10^{-6} \times (2.6^2 - 2.0^2) = \mathbf{138\text{ }\mu\text{J}}
    $$

2. **尝试写入传统外部 SPI NOR Flash / EEPROM**：
    - 写 $2\text{ KB}$ 进 EEPROM（按 $32\text{ B}$ 页需 64 页 $\times 5\text{ ms} = \mathbf{320\text{ ms}}$，期间电荷泵 + MCU 电流约 $4\text{ mA} @ 2.3\text{ V}$）：消耗能量 $E_{\text{EEPROM}} = 2.3\text{ V} \times 4\text{ mA} \times 0.32\text{ s} = \mathbf{2{,}944\text{ }\mu\text{J}} \gg 138\text{ }\mu\text{J}$——**才写完第 3 页电容就彻底掉电死机，现场状态半毁！**
3. **写入片上/SPI FRAM**：
    - 在 $8\text{ MHz}$ 下直写 $2{,}048\text{ Bytes}$ 耗时仅 **$0.256\text{ ms}$**（无擦除、无页等待），片上写入电流仅 $1.2\text{ mA} @ 2.3\text{ V}$，消耗总能量仅为：

        $$
        E_{\text{FRAM}} = 2.3\text{ V} \times 1.2\text{ mA} \times 0.256 \times 10^{-3}\text{ s} = \mathbf{0.71\text{ }\mu\text{J}} \ll 138\text{ }\mu\text{J}!
        $$

    **能耗仅为传统 EEPROM 的 $1 / 4100$**，且即使每秒断电重启 100 次，按 $10^{14}$ 次耐久度计算也可连续工作超过 **3 万年**！

---

## 3. 容易被忽略的四大物理失效边界（选型避坑）

1. **FRAM 的“破坏性读取（Destructive Read）”物理特性**：读取铁电电容极化状态时，芯片必须施加探测脉冲翻转晶体偶极子来检测释放电荷量，随后在同一个时钟周期内由硬件自动写回原值！因此 **FRAM 的 $10^{14}$ 耐久度是“读操作 + 写操作”的总和**（在 $10\text{ MHz}$ 持续满速死循环读取同一个地址时，也要注意虽然需数百年才会触顶，但绝对不能在读取回写周期中途切断 $V_{\text{DD}}$ 供电，必须保证充足的去耦电容支撑单次存取完整结束）。
2. **FRAM 的高温数据保持退化与回流焊清零风险**：铁电晶体存在居里温度（Curie Temperature）。商用 FRAM 芯片在经过 **$260^\circ\text{C}$ 无铅回流焊炉后，出厂前预烧录在 FRAM 里的数据会被高温退极化彻底擦除！**（因此生产工艺严禁先离线烧录 FRAM 再贴片过炉，必须在回流焊冷却后执行板上在线编程 ISP！）；此外在 $85^\circ\text{C}$ 满温下部分 FRAM 标称保持期为 $10\text{ 年}$，高温 $125^\circ\text{C}$ 场景须专选车规 AEC-Q100 级 MRAM 或高温 FRAM。
3. **MRAM 的强外磁场干扰边界**：虽然现代 STT-MRAM 依靠自旋电流写入大幅提升了矫顽力，但如果在大型核磁共振（MRI）、大电流母排或强稀土永磁电机紧邻处（磁场强度 $> 10\text{–}30\text{ mT}$ / $100\text{–}300\text{ Oe}$）使用未加磁屏蔽的独立 MRAM，强外磁场仍可能导致磁隧道结翻转数据损坏；工业强磁场环境应核对数据手册的 *Maximum Stray Magnetic Field Immunity* 并选用带内部镍铁磁屏蔽层的封装。
4. **“传统带电池 NVRAM（BBSRAM）”为何正在被淘汰？**：老式工控机常用低功耗 SRAM 捆绑一颗不可充电锂电池（如 DS1245）充当 NVRAM，但在物联网场景下，电池无法过 $260^\circ\text{C}$ 回流焊、低温失效且 5–10 年后电池耗尽导致整机掉参数，如今已全面被无需电池、全固态过炉的 FRAM / MRAM 取代。

---

## 参考文献

1. Texas Instruments. (2022). *SLAA628: MSP430 FRAM Technology — How To and Best Practices* (Destructive Read, Write Energy & Reflow Retention Guidelines).
2. Everspin Technologies. (2023). *EST00409 / MR25H40 4-Mb Serial SPI MRAM Datasheet* & *STT-MRAM Technology White Paper (Magnetic Immunity & Endurance)*.
3. Fujitsu Semiconductor (RAMXEED). (2022). *FRAM & ReRAM Technical Reference Manual: Comparison with EEPROM and NOR Flash*.
4. Lucia, B., Balaji, V., Colin, A., Maeng, K., & Ruppel, E. (2017). *Intermittent Computing: Challenges and Opportunities*. SNAPL 2017 (LIPIcs Vol. 71).
