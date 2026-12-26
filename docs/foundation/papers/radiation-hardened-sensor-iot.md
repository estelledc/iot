---
schema_version: '1.0'
id: radiation-hardened-sensor-iot
title: 抗辐射加固传感器在极端环境IoT中的设计
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 15
prerequisites: UNKNOWN
tags:
  - 抗辐射
  - TID
  - SEE
  - 加固
  - 极端环境
  - 核电站
  - 航天IoT
---
# 抗辐射加固传感器在极端环境IoT中的设计

将工业级或汽车级商用现货（COTS）传感器节点直接搬进核电站安全壳巡检廊道、医用直线加速器机房、乏燃料后处理池或低轨商业物联网微小卫星（LEO CubeSat）时，芯片无需高温或过压就会在几天至数月内离奇死亡：**精密运放与带隙电压基准零点漂移数百毫伏、光电耦合器电流传输比（CTR）跌穿关断、MCU 程序计数器被高能粒子击中跑飞死锁，最严重时单颗重离子诱发 CMOS 单粒子锁定（SEL）在百毫秒内把电源轨直接短路烧焦** [1, 5, 6]。由于全套宇航级抗辐射芯片（QML-V）单颗采购价动辄数千至上万美元且交期长达一年，现代极端环境 IoT 硬件的核心工程能力在于：**拆解总剂量与单粒子物理退化边界，用“无源耐辐照探头前伸 + 远端电子学分区屏蔽 + 三模冗余（TMR）周期擦洗 + 微秒级 SEL 断电自愈”的架构组合实现高可靠可控成本落地** [1, 2]。

---

## 1. 三类辐射物理损伤机制与传感器脆弱度分级

电离与粒子辐射对硅基半导体和传感元件造成三种机理截然不同的损伤（注意国际单位换算：$1\ \mathrm{Gy(Si)} = 100\ \mathrm{rad(Si)}$，$1\ \mathrm{krad(Si)} = 10\ \mathrm{Gy(Si)}$）[1, 5]：

1. **总电离剂量效应（Total Ionizing Dose, TID）——氧化层陷阱正电荷累积的“慢性中毒”**：
    $\gamma$ 射线、X 射线或捕获带质子/电子穿过 $\mathrm{SiO_2}$ 绝缘氧化层时激发出电子-空穴对；电子迁移率高被迅速扫出，而移动极慢的**空穴被永久捕获在浅沟槽隔离（STI）厚场氧及 $\mathrm{Si/SiO_2}$ 界面态中形成固定正电荷** [5]：
    - **NMOS 阈值负漂与关态漏电飙升**：固定正电荷吸引沟道边缘反型电子，使 NMOS $V_{\mathrm{th}}$ 向负方向漂移（还没加栅压就已经关不断！），商业 MCU/SRAM 常在累积 **$15\text{–}40\ \mathrm{krad(Si)}$** 时静态供电电流暴涨 $100\times$ 直至功能崩溃；同时片上 Flash 擦写电荷泵的高压厚栅氧管往往在 **$10\text{–}20\ \mathrm{krad(Si)}$** 就率先失效！
    - **双极型线性模拟电路的低剂量率增强损伤（ELDRS）** [6]：核电站等真实场景属于极低剂量率长期辐照（$<0.01\ \mathrm{rad(Si)/s}$），双极型运放（如 LM124、OP07）和带隙基准（如 TL431、REF5025）基区表面复合电流在低剂量率下比实验室高剂量率加速测试恶化 **$3\times\text{–}5\times$**，有时仅累积 **$5\text{–}15\ \mathrm{krad(Si)}$** 就会令传感器模拟前端（AFE）彻底失调！
2. **位移损伤剂量（Displacement Damage Dose, DDD）——晶格原子被撞离位的体缺陷**：
    核反应堆快中子与高能质子直接把硅晶格原子撞出原位形成复合中心，对多数 CMOS 数字逻辑影响较小，却是**少数载流子光电与双极器件的克星**：PIN/APD 光电二极管暗电流激增，**普通 LED 光耦（如 PC817）在中子注量 $>10^{12}\ \mathrm{n/cm^2}$ 下发光效率与光敏三极管 $\beta$ 双重崩塌，CTR 跌落 $80\%$ 以上导致隔离通信彻底断联**（高辐射区隔离必须改用磁隔离器或电容隔离器并核查其 TID 报告！）[1]。
3. **单粒子效应（Single-Event Effects, SEE）——单颗高 LET 重离子/中子核反应瞬态击穿**：
    高线性能量传输（$\mathrm{LET}$，单位：$\mathrm{MeV\cdot cm^2/mg}$）粒子穿过耗尽区留下一条高密度电离电荷柱 [3]：
    - **软错误（可恢复）**：**单粒子翻转（SEU）**翻转 SRAM/触发器/FPGA 配置比特；**单粒子瞬态（SET）**在模拟比较器或时钟树上打出纳秒窄脉冲；**单粒子功能中断（SEFI）**打乱 DDR 控制器或 ADC 状态机需软/硬复位。
    - **硬错误（不即时断电即永久烧毁）**：**单粒子锁定（SEL）**触发体硅 CMOS 寄生 PNPN 晶闸管（与上电过压闩锁同一物理结构，但由粒子电荷在芯片内部直接点火！），以及高压功率 MOSFET 的**单粒子烧毁（SEB）/ 单粒子栅穿（SEGR）**。

| 传感元件类型 | 探头本体耐受量级（$\mathrm{rad(Si)}$） | 最先崩溃的短板环节 | 极端环境工程分区铁律 |
| :--- | :--- | :--- | :--- |
| **铠装热电偶（K/N 型）/ 铂电阻 Pt100** | **$> 10^8\ \mathrm{rad}$（$100\ \mathrm{Mrad}$）** | 远端 $\Sigma\text{-}\Delta$ ADC 与基准电压源 | **纯无源金属探头直插高辐射核岛**，经矿物绝缘（MI）电缆引出屏蔽墙外再进电子学采集箱 |
| **纯石英/高温压电晶体（电荷型，非 IEPE！）** | $> 10^7\ \mathrm{rad}$ | **严禁用内置 MOSFET 的 IEPE 型！** | 辐射区仅放纯电荷输出压电头 + 耐辐照矿物同轴线，电荷放大器置于低剂量区 |
| **纯硅芯光纤布拉格光栅（纯 $\mathrm{SiO_2}$ FBG）** | $> 10^7\ \mathrm{rad}$（禁掺锗/磷纤芯，防辐致变暗 RIA） | 激光解调仪光源与 InGaAs 探测器 | 纯氟掺杂耐辐照单模光纤穿墙串接数十个温度/应变测点，解调仪全部放在安全控制室 |
| **CMOS 图像传感器 / 集成数字 MEMS** | 仅 $5\text{–}30\ \mathrm{krad}$ | 像素暗电流满屏雪花、片内电荷泵/基准 | 局部钨铜/铅铝复合准直屏蔽罩 + 定期更换牺牲式模组 |

---

## 2. 三模冗余（TMR）+ 周期内存擦洗失效率不跳步手算算例

### 2.1 为什么“只加三模冗余、不做周期擦洗”长任务可靠性反而比单模块更差？

在 FPGA 状态机或 MCU 关键标定/控制寄存器加固中，**三模冗余（Triple Modular Redundancy, TMR）**将同一状态存储三份 $(A, B, C)$，经多数表决器 $Y = (A \land B) \lor (B \land C) \lor (A \land C)$ 输出，能瞬时屏蔽任意单一副本的 SEU 翻转 [1, 2]。

设单个存储模块发生 SEU 翻转的泊松故障率为 $\lambda$（单位：$\mathrm{upsets/day}$），在时间 $t$ 内保持无错的可靠度为 $R(t) = e^{-\lambda t}$。

1. **错误做法（无周期擦洗 Un-scrubbed TMR）**：如果表决器只把正确结果传给下游，却**不把表决出的正确值周期性写回（Scrubbing）修复已翻转的那一份副本**，三个模块中至少有两个保持正确的系统可靠度为：

    $$R_{\mathrm{TMR,unscrub}}(T) = R(T)^3 + \binom{3}{1} R(T)^2 \bigl(1 - R(T)\bigr) = 3 R(T)^2 - 2 R(T)^3$$

    注意数学交叉点：当 $R(T) = 0.5$（即任务时长超过 $T_{\mathrm{cross}} = \frac{\ln 2}{\lambda} \approx \frac{0.693}{\lambda}$）时，$R_{\mathrm{TMR,unscrub}} = 0.5$；**一旦任务继续延长使 $R(T) < 0.5$，无擦洗 TMR 的可靠度反而低于完全不加冗余的单模块**，因为先后累积在两个不同副本上的历史翻转会联手“多数暴政”投死唯一剩下的正确副本！

2. **正确工程设计（TMR + 周期为 $\Delta t_s$ 的硬件回写擦洗）**：每隔极短周期 $\Delta t_s \ll 1/\lambda$，硬件或定时器中断读取三副本表决值并强制覆写回 $(A, B, C)$ 清零累积单错。此时系统仅在**同一个微小擦洗窗口 $\Delta t_s$ 内恰好有两个以上副本同时被粒子击穿**才会失效。单窗口失效概率 $p_{\mathrm{step}}$ 与总任务时长 $T$（共 $N = T / \Delta t_s$ 个独立窗口）的累积失效率 $P_{\mathrm{fail,TMR+scrub}}(T)$ 为：

$$
p_{\mathrm{step}} = 1 - \bigl(3 e^{-2\lambda \Delta t_s} - 2 e^{-3\lambda \Delta t_s}\bigr) \approx 3 (\lambda \, \Delta t_s)^2, \qquad P_{\mathrm{fail,TMR+scrub}}(T) \approx \frac{T}{\Delta t_s} \cdot 3 (\lambda \, \Delta t_s)^2 = 3 \lambda^2 \, T \, \Delta t_s
$$

### 2.2 不跳步算例：低轨物联网卫星（LEO）3 年在轨配置表失效率对比

设某低轨（$550\ \mathrm{km}$ 太阳同步轨道，每日穿越商业芯片重灾区——南大西洋磁异常区 SAA）传感载荷的关键 $64\ \mathrm{KB}$ 运行参数与路由表驻留在 SRAM 中。根据地面质子/重离子截面折算，单份 $64\ \mathrm{KB}$ 表在轨平均 SEU 翻转率为 **$\lambda = 2.0 \times 10^{-3}\ \mathrm{upsets/day}$**（即平均每 $500$ 天发生 $1$ 次位翻转），设计寿命 **$T = 1\,095\ \mathrm{days}$（3 年）**：

- **方案 1（裸奔单份存储）**：3 年内发生错误的概率为：

    $$P_{\mathrm{fail,single}} = 1 - e^{-2.0 \times 10^{-3} \times 1095} = 1 - e^{-2.19} = \mathbf{88.81\%} \quad (\text{几乎必挂！})$$

- **方案 2（静态 TMR，不回写擦洗）**：$R(T) = e^{-2.19} = 0.1119 < 0.5$，已越过退化交叉点！

    $$R_{\mathrm{TMR,unscrub}} = 3(0.1119)^2 - 2(0.1119)^3 = 0.0348 \implies P_{\mathrm{fail}} = \mathbf{96.52\%} \quad (\text{比裸奔死的概率还高！})$$

- **方案 3（TMR + 每 $\Delta t_s = 60\ \mathrm{s} = 6.944 \times 10^{-4}\ \mathrm{day}$ 自动擦洗回写一次）**：

    $$P_{\mathrm{fail,TMR+scrub}} \approx 3 \times (2.0 \times 10^{-3})^2 \times 1095 \times 6.944 \times 10^{-4} = \mathbf{9.12 \times 10^{-6}}\ (\mathbf{0.00091\%})$$

    **仅凭每分钟一次微秒级后台擦洗，就把 3 年任务失效率从 $88.8\%$ 直接压低了近 $10$ 万倍（$<10\ \mathrm{ppm}$）**！对于大容量缓冲区，则搭配硬件 **SEC-DED（单错纠正、双错检测，每 32 位数据附加 7 位汉明校验码）ECC SRAM** 并同样开启后台定时全地址轮询读-改-写 Scrubbing，防止单比特软错误潜伏等待第二颗粒子凑成不可纠正双错（MBU）。

---

## 3. 微秒级单粒子锁定（SEL）限流断电自愈与固件加固实现

### 3.1 防 COTS 芯片烧毁的硬件保命符：快速 SEL 脱扣重启开关

在必须采用高算力 COTS 边缘芯片（如工业级 ARM MCU 或商业 FPGA）的非宇航低成本任务中，最致命的威胁是 **SEL 大电流热烧毁**——重离子触发寄生 SCR 后，供电电流在数微秒内从正常的 $40\ \mathrm{mA}$ 飙升至 $600\ \mathrm{mA}$ 以上，若不切断电源，芯片键合线与铝金属层通常在 **$5\text{–}50\ \mathrm{ms}$** 内熔毁 [1, 3]。

```text
+3.3V 母线 ──► [R_sense = 0.25 Ω] ──► [高速 PMOS/电子保险丝 eFuse] ──┬──► COTS MCU / ADC 供电域
                 │               │                                   │
                 ▼               ▼                                  [20Ω 主动泄放管]
           [高速电流比较器 INA301: I > 150 mA 延迟 <50 μs 跳闸!] ───────┴──► 关断供电并拉地泄放 15 ms 彻底熄灭寄生 SCR，随后自动重上电!
```

硬性工程指标：① 限流切断动作时间必须 **$< 100\ \mu\mathrm{s}$**；② 关断期间**必须同步断开所有连往该芯片的通信 I/O 引脚（或置低电平）并开启主动泄放电阻将芯片 $V_{\mathrm{DD}}$ 彻底拉低至 $< 0.2\ \mathrm{V}$ 保持 $10\text{–}20\ \mathrm{ms}$**——否则残余 I/O 倒灌电流维持在晶闸管维持电流（Holding Current，约数毫安）以上，重新合闸瞬间依然死锁在 SEL 状态！

### 3.2 嵌入式 C 语言抗编译器优化 TMR 表决与原地擦洗宏

新手在 C 语言里写三份结构体变量做 TMR 时，极易被 `gcc -O2/-O3` 编译器当成“死代码/冗余赋值”直接合并优化成一份！**所有 TMR 备份分支必须声明 `volatile` 或放置在物理地址隔开的三个不同 SRAM Bank 中**（防止一颗斜入射高能重离子同时打翻物理相邻的两个比特位 MBU）：

```c
#include <stdint.h>
#include <stdbool.h>

// 分散映射至三个物理隔离地址段的 volatile 副本，阻止编译器合并并规避相邻单元多比特翻转 (MBU)
typedef struct {
    volatile uint32_t copy_a;
    uint32_t pad_ab[16];      // 64 字节物理地址隔离带
    volatile uint32_t copy_b;
    uint32_t pad_bc[16];
    volatile uint32_t copy_c;
} tmr_u32_t;

// 按位多数表决 (Bitwise Majority Voter: 可同时容忍不同副本在不同比特位上的独立 SEU!) + 立即原地回写擦洗
static inline uint32_t tmr_read_and_scrub(tmr_u32_t *reg, uint32_t *seu_counter) {
    uint32_t a = reg->copy_a;
    uint32_t b = reg->copy_b;
    uint32_t c = reg->copy_c;

    uint32_t voted = (a & b) | (b & c) | (a & c);

    // 检测任一副本发生了位翻转则立即回写修复 (Scrubbing) 并递增辐射异常遥测计数
    if ((a != voted) || (b != voted) || (c != voted)) {
        reg->copy_a = voted;
        reg->copy_b = voted;
        reg->copy_c = voted;
        if (seu_counter != 0) {
            (*seu_counter)++;
        }
    }
    return voted;
}

static inline void tmr_write(tmr_u32_t *reg, uint32_t val) {
    reg->copy_a = val;
    reg->copy_b = val;
    reg->copy_c = val;
}
```

---

## 4. 真实失效边界与屏蔽材料防坑

1. **纯铅（Pb）单层屏蔽电子束反而激发出更强韧致辐射 X 射线（Bremsstrahlung）**
    - **失效机理**：在地球辐射带高能电子环境（如中高轨或电子加速器旁）中，工程师直接用高原子序数（高 $Z$）纯铅盒包裹电路板。高能电子撞击高 $Z$ 铅原子核急剧减速，将动能大量转化为穿透力极强的**次级韧致辐射硬 X 射线**，反而使盒内芯片承受的 TID 比不加铅屏蔽更高！
    - **工程对策**：带电粒子复合场必须采用**“外层低 $Z$（铝 Al 或高密度聚乙烯吸收减速电子/快中子）+ 内层高 $Z$（钽 Ta 或钨铜吸收残余光子）+ 最内层薄铝衬里拦截特征荧光”的梯度复合屏蔽（Graded-Z Shielding）** [1]；同时牢记 $5\ \mathrm{mm}$ 铝板能挡住低能捕获电子使 TID 下降一个数量级，但对数百 $\mathrm{MeV/nucleon}$ 的银河宇宙射线重离子（SEE 元凶）几乎完全透明——**屏蔽救不了 SEU/SEL，电路与架构冗余才是底线**。
2. **功率 MOSFET 在辐射区未做高压降额引发单粒子烧毁（SEB/SEGR）**
    - **失效机理**：工业 $100\ \mathrm{V}$ 耐压电源开关 MOSFET 在地面按 $80\ \mathrm{V}$ 母线（$80\%$ 常规降额）运行极稳，进入中子/重离子场后，粒子穿过漂移区强电场直接诱发雪崩击穿（SEB），一发即炸。根据 ECSS-Q-ST-60-15C 与 NASA 降额准则 [1, 2]，高辐射场中商用功率 MOSFET 漏源工作电压 $V_{\mathrm{DS}}$ 通常必须严苛降额至标称击穿电压 $B V_{\mathrm{DSS}}$ 的 **$25\%\text{–}50\%$** 以内（或查阅对应型号的辐射安全工作区 RSOA 曲线）。
3. **非易失存储选错介质丢固件**
    - **失效机理**：高密度 TLC/QLC NAND Flash 浮栅电荷阈值窗口极窄且极度依赖片上高压电荷泵，是整板最早死于 TID 的木桶短板。辐射区启动与校准参数存储应优先评估**铁电存储器（FRAM，存储电容极化翻转无电荷泵，存储阵列本身耐受 $>100\ \mathrm{krad}$，仅受外围 CMOS 读出限制）**或磁阻存储器（MRAM）[1]。

---

## 5. 参考文献

[1] NASA Goddard Space Flight Center. *Radiation Hardness Assurance (RHA) Guidelines*, NASA/SP-20210010955, 2021.
[2] European Cooperation for Space Standardization (ECSS). *ECSS-Q-ST-60-15C: Space Product Assurance — Radiation Hardness Assurance*, 2012.
[3] JEDEC Solid State Technology Association. *JESD57A: Test Procedures for the Measurement of Single-Event Effects in Semiconductor Devices from Heavy Ion Irradiation*, 2017.
[4] U.S. Department of Defense. *MIL-STD-883L, Method 1019.9: Ionizing Radiation (Total Dose) Test Procedure*, 2019.
[5] Schwank, J. R., Shaneyfelt, M. R., Fleetwood, D. M., et al. "Radiation Effects in MOS Oxides." *IEEE Transactions on Nuclear Science*, 55(4), 1833–1853, 2008.
[6] Pease, R. L., Adell, P. C., Rax, B. G., et al. "ELDRS in Bipolar Linear Circuits: A Review." *IEEE Transactions on Nuclear Science*, 56(4), 1894–1908, 2009.
