---
schema_version: '1.0'
id: rfid-sensing-survey
title: RFID 感知识别技术综述
layer: 1
content_type: survey
difficulty: beginner
reading_time: 20
prerequisites:
  - rf-energy-harvesting-rectenna
  - ble-module-hardware-design
tags:
  - RFID
  - NFC
  - EPC Gen2
  - 反向散射
  - 感知
  - RAIN
  - 物联网
---
# RFID 感知识别技术综述

当单件商品、冷链血袋、浇筑进混凝土的钢筋应变计或一次性医用耗材的物料成本预算被压低到 **5 至 15 美分** 且要求长达十余年免更换电池时，任何自带锂电池、晶振与主动功率放大器的蓝牙（BLE）或 Zigbee 节点在体积与经济账上都彻底出局。**无源射频识别（Passive RFID）与反向散射感知（Backscatter Sensing）**把沉重的射频载波发生器、高稳本振与电源全部剥离到固定读写器（Reader）一侧：远端标签仅由一张蚀刻铝箔偶极子天线与一颗面积不足 $0.5\ \mathrm{mm}^2$ 的亚毫瓦 CMOS 裸片组成，靠整流读写器辐射的连续电磁波当场取电，并通过切换片内负载阻抗将身份编码（EPC）连同**环境温湿度、结构裂纹形变引起的天线复阻抗失谐与往返相位变化**反射回读写器 [1, 2, 5]。

---

## 1. 近场电感耦合（LF/HF/NFC）与远场反向散射（UHF）物理分界

无源 RFID 并非单一物理机制，工作频段与电磁波长 $\lambda = c / f$ 的尺度关系将其划分为近场磁耦合与远场辐射散射两大阵营（分界线位于瑞利无功近场边界 $r \approx \frac{\lambda}{2\pi}$）[1]：

| 频段与核心标准 | 工作频率与波长 $\lambda$ | 能量与信号耦合机理 | 典型无源读距 | 金属/水体耐受度 | 主力工程应用与单签成本量级 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **低频 LF** (ISO 11784/11785) | $125\text{–}134.2\ \mathrm{kHz}$ ($\lambda \approx 2.3\ \mathrm{km}$) | 近场变压器磁感应耦合（负载调制） | $2\text{–}15\ \mathrm{cm}$ | **极优**（低频磁场穿透动物组织与薄非铁磁层） | 牲畜耳标/皮下玻璃管芯片、汽车防盗钥匙（约 $0.3\text{–}1.5$ 美元） |
| **高频 HF / NFC** (ISO 14443 / 15693) | **$13.56\ \mathrm{MHz}$** ($\lambda = 22.1\ \mathrm{m}$) | 近场线圈电感耦合（$\frac{\lambda}{2\pi} = 3.5\ \mathrm{m}$ 内） | NFC $< 5\ \mathrm{cm}$；工业 HF 达 $0.8\ \mathrm{m}$ | 良（贴铁氧体隔磁片即可贴金属面） | 金融门禁卡、智能手机碰一碰配网、试剂耗材防伪（约 $0.1\text{–}0.5$ 美元） |
| **超高频 UHF / RAIN** (ISO/IEC 18000-63 [3]) | **$860\text{–}960\ \mathrm{MHz}$** ($\lambda \approx 0.33\ \mathrm{m}$) | **远场电磁波辐射整流 + 雷达截面反向散射** | **$3\text{–}12\ \mathrm{m}$**（半有源 BAP 可达 $25\ \mathrm{m}$） | **极敏感**（普通纸质 Inlay 贴水瓶或铁板立即失谐致盲！） | 服装零售整箱秒级盘点、航空行李、无源环境传感（约 **$0.04\text{–}0.10$ 美元**） |

### 1.1 UHF 无源标签前向取电瓶颈（为什么读距由标签唤醒门限决定，而非读写器灵敏度？）

在 UHF（中国 $920\text{–}925\ \mathrm{MHz}$、北美 FCC $902\text{–}928\ \mathrm{MHz}$、欧洲 ETSI $865\text{–}868\ \mathrm{MHz}$）远场链路中，假设读写器等效全向辐射功率为 $P_{\mathrm{EIRP}}$（典型合法上限 $+36\ \mathrm{dBm} = 4\ \mathrm{W}$），标签天线增益为 $G_{\mathrm{tag}}$（半波偶极子约 $+2.1\ \mathrm{dBi}$）：
- **前向唤醒能量链（Reader $\rightarrow$ Tag）**：自由空间距离 $d = 10\ \mathrm{m}$ 处单程路径损耗 $L_{\mathrm{FS}} = 20\log_{10}\!\left(\frac{4\pi d}{\lambda}\right) = 20\log_{10}\!\left(\frac{4\pi \times 10}{0.326}\right) = \mathbf{51.7\ \mathrm{dB}}$。标签天线收到的射频功率仅为 $+36 - 51.7 + 2.1 = \mathbf{-13.6\ \mathrm{dBm}}$（$43.7\ \mu\mathrm{W}$），扣除迪克森多级电荷泵倍压整流效率（约 $30\%\text{–}45\%$）与极化/多径损耗后，刚好跨过现代 RAIN RFID 芯片（如 Impinj M700 / Monza R6、NXP UCODE 8 [7]）的**冷启动唤醒灵敏度门槛 $P_{\mathrm{th,chip}} \approx -18\text{ 至 }-23\ \mathrm{dBm}$（约 $5\text{–}15\ \mu\mathrm{W}$）**！
- **反向散射回波链（Tag $\rightarrow$ Reader）**：标签苏醒后在芯片内部两个阻抗态 $Z_{c,1}, Z_{c,2}$ 之间翻转调制反射系数，反射回读写器的功率虽经历双程衰减跌至 $-65\text{ 至 }-75\ \mathrm{dBm}$，但商用读写器同相正交（I/Q）零中频接收机在抵消自身发射载波泄漏（Self-Jammer Cancellation）后，解调灵敏度高达 **$-80\text{ 至 }-85\ \mathrm{dBm}$** [2, 7]。因此，**无源 UHF 系统是典型的前向能量受限（Forward-Link Power-Limited）系统：标签能不能亮起来决定了最大读距**。

### 1.2 ISO/IEC 18000-63（EPC Gen2v2）时隙 ALOHA 动态 `Q` 防碰撞与密码防克隆

当货架叉车瞬间扫过 $N = 300$ 枚标签时，所有标签在同一载波上被动反射。EPC Gen2 标准采用**动态帧时隙 ALOHA（Dynamic Framed Slotted ALOHA，即 `Q` 算法）** [3]：
1. 读写器下发 `Query(Q)` 指令（帧长 $L = 2^Q$ 个时隙，$Q \in [0, 15]$）；每枚标签在 $[0, 2^Q - 1]$ 内生成伪随机数装入时隙计数器，抽中 `0` 的标签立即反向散射一个 16-bit 随机数 `RN16`；
2. 若仅 1 枚回复（成功握手），读写器回传 `ACK(RN16)` 令其吐出完整 `96/128-bit EPC` 编码并翻转会话标志位（Session Flag）静默退出本轮竞争；
3. 若多枚同时回复发生碰撞（读写器根据步进调整浮点寄存器 $Q_{\mathrm{fp}} \leftarrow Q_{\mathrm{fp}} + c$，典型步长 $c \approx 0.2\text{–}0.5$）或空时隙无回复（$Q_{\mathrm{fp}} \leftarrow Q_{\mathrm{fp}} - c$），自动令时隙总数 $2^{\lfloor Q_{\mathrm{fp}} \rceil}$ 实时逼近剩余未读标签数 $N_{\mathrm{rem}}$，维持理论最优信道利用率 **$S_{\max} = \left(1 - \frac{1}{L}\right)^{L-1} \to e^{-1} \approx \mathbf{36.8\%}$**（实测每秒稳定清点 $400\text{–}1\,100$ 枚标签）。
4. **安全边界升级**：早期 Gen2 芯片的 `EPC` 与只读唯一芯片号 `TID` 均明文广播，攻击者用百元读写器扫一遍即可复制克隆出完全相同的“影子白卡”；高价值医药防伪与供应链必须选用支持 **Gen2v2（ISO/IEC 18000-63 `Authenticate` 指令，如 NXP UCODE DNA [7]）** 的芯片，在约 $5\ \mathrm{m}$ 远场供电预算内硬件执行 **AES-128 挑战-响应双向认证**，彻底杜绝静态 ID 克隆。

---

## 2. 从 ID 识别走向无源物理感知：阻抗失谐与相位测微手算算例

无需在标签上焊接任何微控制器或 ADC（也可如可编程无源传感先驱 WISP [6] 或内置温度 ADC 的芯片用采集到的微瓦电能驱动片上温度计），仅利用**普通几美分商用标签天线与周围媒质的电磁场耦合**，商用读写器就能从底层物理量（最小唤醒功率曲线、RSSI 与载波相位 $\theta$）中反演出环境状态 [4, 5, 8]。

### 2.1 不跳步算例一：衬底吸湿介电常数变化导致共轭阻抗失谐（$\Delta f_{\mathrm{res}}$ 传感）

UHF 标签芯片整流器输入端因肖特基/CMOS 倍压电容存在，呈现强容性复阻抗 $Z_c = R_c - j X_c$（例如在 $915\ \mathrm{MHz}$ 唤醒门限功率下 $Z_c = 15 - j 135\ \Omega$）。因此标签弯折偶极子天线通过 T-Match 短路环特意设计为**感性共轭阻抗 $Z_a(f) = R_a(f) + j X_a(f)$**（在干燥基准状态 $f_0 = 915\ \mathrm{MHz}$ 时满足完美共轭匹配 $Z_a(f_0) = Z_c^* = 15 + j 135\ \Omega$）。

天线向芯片传递实功的**功率传输系数 $\tau(f) \in [0, 1]$** 由 Kurokawa 广义复阻抗匹配方程给出 [2, 8]：

$$
\tau(f) = \frac{4 \, R_a(f) \, R_c}{\lvert Z_a(f) + Z_c \rvert^2} = \frac{4 R_a R_c}{(R_a + R_c)^2 + (X_a - X_c)^2}
$$

以及唤醒距离为 $d$ 的该标签所需的**读写器最小临界发射功率 $P_{\mathrm{TX,min}}(f)$** 与 $\tau(f)$ 成严格反比：

$$
P_{\mathrm{TX,min}}(f) = \frac{P_{\mathrm{th,chip}}}{G_{\mathrm{TX}} \, G_{\mathrm{tag}} \, \left(\frac{\lambda}{4\pi d}\right)^2 \cdot \tau(f)}
$$

**手算推演（混凝土养护/纸箱受潮无源湿度传感标签）**：
将标签天线印刷在聚酰亚胺/PVA 感湿薄膜衬底上。干燥状态（$\mathrm{RH} = 30\%$）下天线局部等效介电常数 $\varepsilon_{\mathrm{eff},0} = 2.20$，在 $f_0 = 915.0\ \mathrm{MHz}$ 达到共轭匹配 $\tau(915\ \mathrm{MHz}) = 1.00$。当环境受潮升至 $\mathrm{RH} = 85\%$ 时，薄膜吸附极性水分子（水 $\varepsilon_r \approx 80$）使天线近场等效介电常数升至 $\varepsilon_{\mathrm{eff},1} = 2.52$：

1. **计算天线谐振匹配频点漂移量 $\Delta f_{\mathrm{res}}$**：

    $$f_{\mathrm{res},1} \approx f_0 \sqrt{\frac{\varepsilon_{\mathrm{eff},0}}{\varepsilon_{\mathrm{eff},1}}} = 915.0 \times \sqrt{\frac{2.20}{2.52}} = 915.0 \times 0.93435 = \mathbf{854.9\ \mathrm{MHz}} \implies \Delta f_{\mathrm{res}} = \mathbf{-60.1\ \mathrm{MHz}}$$

2. **计算在原固定频点 $915.0\ \mathrm{MHz}$ 处的阻抗失谐损耗**：
    频点下移后，天线在 $915.0\ \mathrm{MHz}$ 处感抗过冲上升至 $X_a = +180\ \Omega$（辐射电阻近似 $R_a \approx 16\ \Omega$），代入共轭功率传输系数：

    $$\tau_{\mathrm{wet}}(915\ \mathrm{MHz}) = \frac{4 \times 16 \times 15}{(16 + 15)^2 + (180 - 135)^2} = \frac{960}{961 + 2025} = \mathbf{0.3215} \quad (\mathbf{-4.93\ \mathrm{dB}}\text{ 失配惩罚！})$$

    在固定 $915\ \mathrm{MHz}$ 下，唤醒该标签所需的读写器最小发射功率突然抬升了 $+4.93\ \mathrm{dB}$（最大可读距离缩短为原来的 $10^{-4.93/20} = \mathbf{56.7\%}$）。
3. **如何消除标签距离 $d$ 未知的干扰？**
    如果只看单频点 $915\ \mathrm{MHz}$ 的 RSSI 或唤醒功率，读写器根本分不清“标签受潮了”还是“货物被搬远了 1.7 倍”！工程标准解法是：**让读写器在 $860\text{–}960\ \mathrm{MHz}$ 宽带跳频（或同贴一枚涂覆疏水硅胶封死的紧邻参考标签 Reference Tag 做差分），扫出整条 $P_{\mathrm{TX,min}}(f)$ 谷值曲线——距离 $d$ 只会整体上下平移整条曲线，而曲线最低谷所处的频率位置 $f_{\mathrm{min}} = 854.9\ \mathrm{MHz}$（或双签唤醒功率差 $\Delta P_{\mathrm{TX,min}}$）仅与介质湿度/结冰厚度一一绑定，彻底对距离与遮挡免疫** [5, 8]！

### 2.2 不跳步算例二：反向散射双程载波相位（Phase）亚毫米微位移传感

商用高品质读写器（如 Impinj Speedway R420 / R700 底层 LLRP 协议接口 [7]）在每次成功读取 `EPC` 时，不仅返回字节码，还会同步上报 $12\text{-bit}$ 精度的接收载波相位角 $\theta \in [0, 2\pi)$：

$$
\theta = \left( \frac{4\pi \, d}{\lambda} + \theta_{\mathrm{TX}} + \theta_{\mathrm{tag}} + \theta_{\mathrm{RX}} \right) \bmod 2\pi
$$

注意系数是 **$4\pi$ 而非单程通信的 $2\pi$**（因为电磁波走过了读写器 $\rightarrow$ 标签 $\rightarrow$ 读写器的双程 $2d$ 路径）！
- 在 $f = 922.5\ \mathrm{MHz}$（$\lambda = \frac{2.998 \times 10^8}{922.5 \times 10^6} = \mathbf{325.0\ \mathrm{mm}}$）下，标签每发生 **$\frac{\lambda}{2} = \mathbf{162.5\ \mathrm{mm}}$** 的径向位移，相位就会完整卷绕一圈 $2\pi\ \mathrm{rad}$（$360^\circ$）；
- 商用读写器在中等信噪比下实测单次相位标准差约为 $\sigma_\theta \approx 0.02\ \mathrm{rad}$（$1.15^\circ$），对应的**单点相对微位移分辨本领**高达：

    $$\delta d = \frac{\lambda}{4\pi} \, \sigma_\theta = \frac{325.0\ \mathrm{mm}}{12.566} \times 0.02 = \mathbf{0.517\ \mathrm{mm}}$$

    这意味着：把一枚 5 美分的无源贴纸贴在睡眠者睡衣胸口（呼吸起伏 $4\text{–}8\ \mathrm{mm}$，产生 $\Delta\theta \approx 0.15\text{–}0.31\ \mathrm{rad}$ 周期正弦调相）或桥梁伸缩缝两侧，完全无需电池即可实现亚毫米级相对位移与呼吸率非接触监测 [4]！

---

## 3. 真实失效边界与现场部署防坑

1. **混淆“亚毫米相对微动分辨率”与“多径仓库绝对定位精度”**
    - **失效机理**：学术论文（如 Tagoram 合成孔径全息追踪 [4]）在已知导轨运动轨迹或受控视距（LoS）消声环境中能报出毫米至厘米级追踪误差；但在堆满金属货架的真实立体仓库里，① 单频点相位每 $16.25\ \mathrm{cm}$ 就发生一次 $2\pi$ 整周模糊（而中国 SRRC 允许的 $920\text{–}925\ \mathrm{MHz}$ 窄带带宽仅 $5\ \mathrm{MHz}$，双频相位差合成波长高达 $\frac{c}{2 \Delta f} = 30\ \mathrm{m}$，对相位噪声放大 $185\times$ 根本解不开整周数）；② 货架多径反射与直达波矢量叠加把相位彻底拧乱。**单台固定单天线商用读写器在复杂仓库里只能做“门禁防区级（$1\text{–}3\ \mathrm{m}$）”粗定位，厘米级定位必须依赖移动机器人携带天线做大孔径合成（SAR）或多相控阵天线到达角交汇**。
2. **普通纸质偶极子标签直接贴上金属铁箱或矿泉水瓶立刻“全盲”**
    - **失效机理**：① 理想导体金属表面强制切向电场恒为零（反射波产生 $180^\circ$ 相移），紧贴金属面的平面偶极子天线辐射波与镜像电流辐射波在空间完全反向抵消，辐射电阻跌向 $0\ \Omega$ 彻底失谐；② 矿泉水、药液与人体皮肤在 $900\ \mathrm{MHz}$ 具有巨大的复介电常数虚部（电导与偶极弛豫损耗），把近场射频能量全部变成微热吃干抹净 [1, 2]。
    - **工程对策**：金属资产必须选带 $1\text{–}3\ \mathrm{mm}$ 发泡/陶瓷介质基板与金属接地板构成的**抗金属微带贴片/倒 F（PIFA）标签**（单价升至 $0.3\text{–}1.2$ 美元）；密集液体周转箱应利用折立旗状标签（Flag Tag，让天线翼片垂直支离瓶身 $10\ \mathrm{mm}$ 以上）或改用穿透液膜更稳的 $13.56\ \mathrm{MHz}$ HF 方案。
3. **线极化盲区与无源传感长期标定漂移**
    - **失效机理**：UHF 偶极子标签是纯线极化的；若读写器也用线极化天线，当纸箱横放使两者极化正交（$90^\circ$）时极化失配损耗高达 $>20\ \mathrm{dB}$ 直接漏读（物流门禁读写器必须统一配**圆极化平板天线**，用固定的 $3\ \mathrm{dB}$ 极化损失换取 $360^\circ$ 任意姿态零盲区 [1]）。同时，基于胶膜吸湿失谐的无源传感标签暴露在灰尘与紫外老化下一年后介电基线必然漂移，工业现场必须采用**“同基材密封参考签 + 暴露敏感签”双标签原位差分**架构才能维持长期可信告警 [5, 8]。

---

## 4. 参考文献

[1] Finkenzeller, K. *RFID Handbook: Fundamentals and Applications in Contactless Smart Cards, Radio Frequency Identification and Near-Field Communication*, 3rd ed., John Wiley & Sons, 2010.
[2] Nikitin, P. V., & Rao, K. V. S. "Theory and Measurement of Backscattering from RFID Tags." *IEEE Antennas and Propagation Magazine*, 48(6), 212–218, 2006.
[3] ISO/IEC & GS1. *ISO/IEC 18000-63:2021 Information Technology — Radio Frequency Identification for Item Management — Part 63: Parameters for Air Interface Communications at 860 MHz to 960 MHz Type C (EPC Gen2v2)*.
[4] Yang, L., Chen, Y., Xiang, X.-Y., Ding, C., & Liu, Y. "Tagoram: Real-Time Tracking of Mobile RFID Tags to High Precision Using COTS Devices." *Proceedings of the 20th Annual International Conference on Mobile Computing and Networking (ACM MobiCom)*, pp. 237–248, 2014.
[5] Bhattacharyya, R., Floerkemeier, C., & Sarma, S. "Low-Cost, Ubiquitous RFID-Tag-Antenna-Based Sensing." *Proceedings of the IEEE*, 98(9), 1593–1600, 2010.
[6] Sample, A. P., Yeager, D. J., Powledge, P. S., Mamishev, A. V., & Smith, J. R. "Design of an RFID-Based Battery-Free Programmable Sensing Platform (WISP)." *IEEE Transactions on Instrumentation and Measurement*, 57(11), 2608–2615, 2008.
[7] Impinj, Inc. *Impinj M700 / Monza R6 Tag Chip & Speedway Reader Low-Level User Data Support (Phase and RSSI) Application Note*; & NXP Semiconductors *UCODE DNA Product Data Sheet*.
[8] Marrocco, G. "Pervasive Electromagnetics: Sensing Paradigms by Passive RFID Technology." *IEEE Wireless Communications*, 17(6), 10–17, 2010.
