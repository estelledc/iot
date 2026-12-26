---
schema_version: '1.0'
id: terahertz-communication-future-iot
title: 太赫兹通信在未来IoT中的潜力与挑战
layer: 2
content_type: survey
difficulty: advanced
reading_time: 18
prerequisites:
  - thz-communication-iot
tags:
  - 太赫兹
  - 6G
  - ISAC
  - 纳米物联网
  - 毫米波
  - RIS
  - 波束管理
---
# 太赫兹通信在未来IoT中的潜力与挑战

## 1. 工程痛点：Sub-6 GHz 频谱枯竭与毫米波在“百 Gbps 级通信 + 亚毫米感知”上的上限

面向 6G 工业数字孪生、无线全息远程运维、机柜间无缆互连以及生物体内纳米传感器网，现有无线频谱在两个物理指标上触及天花板：

1. **连续绝对带宽受限**：Sub-6 GHz 单载波带宽最多 $100\ \text{MHz}$，即使 $28/60\ \text{GHz}$ 毫米波频段，单系统连续可用带宽也通常只有 $400\ \text{MHz} \sim 2\ \text{GHz}$，难以支撑单链路 $100\ \text{Gbps} \sim 1\ \text{Tbps}$ 无压缩实时交互。
2. **电磁波感知分辨率瓶颈**：依据雷达距离分辨率公式 $\Delta R = \frac{c}{2B}$，$100\ \text{MHz}$ 带宽的物理极限距离分辨率仅 $1.5\ \text{m}$，无法实现产线焊点微裂纹扫描、包装内异物透视成像或毫米级手势微动感知。

**太赫兹（Terahertz, THz）频段**泛指 **$0.1\ \text{THz} \sim 10\ \text{THz}$**（工程先行区为 **$100\ \text{GHz} \sim 300\ \text{GHz}$ Sub-THz**，波长 $3\ \text{mm} \sim 0.03\ \text{mm}$），坐拥数十至数百 $\text{GHz}$ 连续超大带宽，天然具备**超高速通信 + 亚厘米/毫米级通感一体（ISAC）**双重潜力。但极短波长也把无线传播拖进了“**分子共振吸收 + 极窄针状波束 + 脆性视距遮挡**”的极端物理区。

---

## 2. 太赫兹物理传播方程与 6G 使能架构

### 2.1 自由空间扩散损耗叠加大气分子吸收（Jornet & Akyildiz 模型）

在 Sub-6 GHz 频段，空气几乎完全透明；但在太赫兹频段，电磁波光子能量恰好与大气中水蒸气（$\text{H}_2\text{O}$）和氧气（$\text{O}_2$）分子的转动能级跃迁共振，造成剧烈的**频率选择性分子吸收损耗（Molecular Absorption Loss）**。总路径损耗（线性倍数）为扩散损耗与指数分子吸收的乘积：

$$L_{\text{tot}}(f, d) = L_{\text{spread}}(f, d) \cdot L_{\text{abs}}(f, d) = \left(\frac{4\pi f d}{c}\right)^2 \cdot e^{k(f)\,d}$$

转为工程分贝形式：

$$L_{\text{tot, dB}}(f, d) = 20\log_{10}\!\left(\frac{4\pi f d}{c}\right) + 10\log_{10}(e) \cdot k(f)\,d \approx \text{FSPL}_{\text{dB}}(f, d) + 4.343\,k(f)\,d$$

其中 $k(f)$（单位 $\text{m}^{-1}$）由 HITRAN 光谱数据库依据气压、温度与相对湿度算出：
* **低吸收“大气透明窗口”**：$140\ \text{GHz}$、$220\text{–}300\ \text{GHz}$、$340\ \text{GHz}$、$410\ \text{GHz}$ 等窗口内，$k(f)$ 仅约 $10^{-3} \sim 10^{-2}\ \text{m}^{-1}$（即每公里衰减数个至数十 $\text{dB}$），适合数米至数百米高速通信；
* **强分子吸收尖峰**：$380\ \text{GHz}$、$448\ \text{GHz}$、$557\ \text{GHz}$、$752\ \text{GHz}$ 等水蒸气强吸收峰处，衰减高达 **$100\ \text{dB/km} \sim 10{,}000\ \text{dB/km}$**——虽然对远程通信是灾难，却反而可用于**超短距物理层天然防窃听**（超出 $2\ \text{m}$ 信号自动蒸发）以及**气体成分光谱感知**！

### 2.2 面向 6G IoT 的三大核心使能架构

```text
[1. 超大规模阵列 UM-MIMO + 混合波束成形]
  由于波长 lambda <= 1 mm，10 cm x 10 cm 面积可集成上千个阵元 ──► 合成 30~45 dBi 极高定向增益抵消 FSPL！

[2. 智能超表面 (RIS) 绕开人体/金属遮挡]
  THz 基站 ════(被机柜/人体挡死的直射径, 衰减>35 dB)════X   终端
      \                                                 ▲
       +════► [墙面无源 RIS 反射阵动态调相] ═════════════+ (建立可控虚拟视距 V-LOS 旁路！)

[3. 通感一体化 (ISAC: Integrated Sensing and Communications)]
  同一套 10 GHz 宽带 THz 波形同时传 100 Gbps 数据 + 接收目标微弱回波 ──► 实现 1.5 cm 距离分辨率成像与材料识别
```

---

## 3. 不跳步手算算例：$300\ \text{GHz}$ 大气窗口 vs $557\ \text{GHz}$ 水蒸气吸收峰的 $10\ \text{m}$ 损耗与 ISAC 分辨率账本

* **场景设定**：室内智慧工厂 $d = 10\ \text{m}$ 链路，标准大气（温度 $20\ ^\circ\text{C}$，相对湿度 $50\%$）。查 ITU-R P.676 大气衰减曲线得：
    - $f_1 = 300\ \text{GHz}$（波长 $\lambda_1 = 1.0\ \text{mm}$，大气透明窗口）：比衰减 $\gamma_1 \approx \mathbf{5.0\ \text{dB/km}} = 0.005\ \text{dB/m}$；
    - $f_2 = 557\ \text{GHz}$（波长 $\lambda_2 = 0.5386\ \text{mm}$，$\text{H}_2\text{O}$ 强共振吸收峰）：比衰减高达 $\gamma_2 \approx \mathbf{15{,}000\ \text{dB/km}} = \mathbf{15.0\ \text{dB/m}}$！

1. **计算 $300\ \text{GHz}$ 透明窗口 $10\ \text{m}$ 总路径损耗**：
    - 自由空间扩散损耗：

        $$\text{FSPL}(300\ \text{GHz}, 10\ \text{m}) = 20\log_{10}\!\left(\frac{4\pi \times 10}{0.001}\right) = 20\log_{10}(1.2566 \times 10^5) = \mathbf{101.98\ \text{dB}}$$

    - 分子吸收损耗：$0.005\ \text{dB/m} \times 10\ \text{m} = \mathbf{0.05\ \text{dB}}$（短距室内几乎可忽略！）；
    - 总损耗：$L_{\text{tot}}(300\ \text{GHz}) = \mathbf{102.03\ \text{dB}}$。

2. **计算 $557\ \text{GHz}$ 吸收峰 $10\ \text{m}$ 总路径损耗**：
    - 自由空间扩散损耗：$\text{FSPL}(557\ \text{GHz}, 10\ \text{m}) = 101.98 + 20\log_{10}(557/300) = 101.98 + 5.37 = 107.35\ \text{dB}$；
    - 分子吸收损耗：$15.0\ \text{dB/m} \times 10\ \text{m} = \mathbf{150.0\ \text{dB}}$！
    - 总损耗飙升至 $L_{\text{tot}}(557\ \text{GHz}) = \mathbf{257.35\ \text{dB}}$（比 $300\ \text{GHz}$ 惨烈了 **$155\ \text{dB}$**，完全无法通信！）。

3. **核算 $300\ \text{GHz}$ 通感一体（ISAC）距离分辨率与超宽带热噪声底**：
    - 若分配连续带宽 $B = 10\ \text{GHz}$：
    - 雷达距离分辨率：$\Delta R = \frac{c}{2B} = \frac{3 \times 10^8}{2 \times 10 \times 10^9} = \mathbf{0.015\ \text{m}} = \mathbf{1.5\ \text{cm}}$（若占满 $50\ \text{GHz}$ 带宽可达 **$3\ \text{mm}$** 级缺陷定位！）；
    - 同时付出高昂的宽带热噪声底代价（设接收机 $\text{NF} = 10\ \text{dB}$）：

        $$N_{\text{floor}} = -174 + 10\log_{10}(10^{10}) + 10 = -174 + 100 + 10 = \mathbf{-64.0\ \text{dBm}}$$

    - 若发射端固态功放仅输出 $P_{\text{tx}} = 10\ \text{dBm}$（$10\ \text{mW}$），要满足 $10\ \text{m}$ 处 $\text{SNR} = 15\ \text{dB}$（需接收功率 $-49\ \text{dBm}$），则收发天线总定向增益必须至少达到：

        $$G_{\text{tx}} + G_{\text{rx}} \ge -49 - 10 + 102.03 = \mathbf{43.03\ \text{dBi}}$$

        即收发两端各需至少 **$21.5\ \text{dBi}$** 的高定向天线阵列！

---

## 4. Sub-6 GHz vs 毫米波 vs 太赫兹（Sub-THz）系统对比

| 对比维度 | Sub-6 GHz ($0.4\text{–}6\ \text{GHz}$) | 毫米波 ($24\text{–}71\ \text{GHz}$) | 太赫兹 / Sub-THz ($100\text{–}300+\ \text{GHz}$) |
| --- | --- | --- | --- |
| **典型连续带宽** | $0.1\text{–}100\ \text{MHz}$ | $0.4\text{–}2\ \text{GHz}$ | **$10\text{–}50+\ \text{GHz}$** |
| **穿墙与绕射能力** | 强（全向非视距覆盖主力） | 弱（玻璃/人体衰减 $15\text{–}25\ \text{dB}$） | **极弱（纯视距 LOS，一张湿纸板即可阻断）** |
| **CMOS 功放效率与输出功率** | 极高（$20\text{–}47\ \text{dBm}$，效率 $>40\%$） | 中（$15\text{–}25\ \text{dBm}$，相控阵补偿） | **极低（“太赫兹鸿沟”，CMOS 单管常 $< 0\text{–}10\ \text{dBm}$）** |
| **ISAC 感知分辨率** | 米级 | 厘米级（$7.5\text{–}30\ \text{cm}$） | **毫米级（$0.3\text{–}1.5\ \text{cm}$）+ 分子光谱分析** |
| **IoT 落地周期与定位** | 现网主力 | 5G FR2 / 工业专网热点 | 6G 前沿（数据中心无缆回传、近距全息、特种无损检测） |

---

## 5. 真实失效边界与工程硬瓶颈

1. **“太赫兹鸿沟（THz Gap）”半导体器件瓶颈**：
    $300\ \text{GHz}$ 已逼近甚至超过普通硅基 CMOS 晶体管的最高振荡频率 $f_{\max}$。电子学倍频链路效率极低、功放发热惊人且噪声系数高达 $10\text{–}15\ \text{dB}$；而光子学光电混频方案（UTC-PD）体积与成本难以塞进大众物联网终端。
2. **波束分裂（Beam Squint）与超窄波束对准失锁**：
    在 $300\ \text{GHz}$ 下发射 $30\ \text{GHz}$ 超宽带信号时（相对带宽高达 $10\%$），传统固定模拟移相器在不同频率子载波上会产生不同的波束指向偏角（Beam Squint），导致边缘频率信号射偏目标；同时 $25\ \text{dBi}$ 阵列半功率波束宽度（HPBW）仅约 $8^\circ \sim 10^\circ$，设备轻微震动或人走过就会瞬间断流，需要极高开销的毫秒级波束跟踪。
3. **不适合电池供电广域传感网**：
    宽带高速 ADC（$20\ \text{GSPS}$ 级别）与上百路相控阵前端功耗动辄数瓦至数十瓦。太赫兹绝不是用来替代 LoRa / NB-IoT / BLE 的，它的真实战区是**常供电超短距百 Gbps 回传、片上无线互连与特种高精度无损感知**。

---

## 参考文献

1. Ian F. Akyildiz, Chong Han, Zhiqiang Hu, Shuai Nie, and Josep Miquel Jornet, "Terahertz Band Communication: An Old Problem Revisited and Research Directions for the Next Decade," *IEEE Transactions on Communications*, vol. 70, no. 6, pp. 4250–4285, June 2022.
2. Josep Miquel Jornet and Ian F. Akyildiz, "Channel Modeling and Capacity Analysis for Electromagnetic Wireless Nanonetworks in the Terahertz Band," *IEEE Transactions on Wireless Communications*, vol. 10, no. 10, pp. 3211–3221, Oct. 2011.
3. Theodore S. Rappaport et al., "Wireless Communications and Applications Above 100 GHz: Opportunities and Challenges for 6G and Beyond," *IEEE Access*, vol. 7, pp. 78729–78757, June 2019.
4. ITU-R Recommendation P.676-13, *Attenuation by Atmospheric Gases and Related Effects*, International Telecommunication Union, Aug. 2022.
