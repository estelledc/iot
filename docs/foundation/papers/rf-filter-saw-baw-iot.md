---
schema_version: '1.0'
id: rf-filter-saw-baw-iot
title: SAW/BAW射频滤波器在IoT频段选择中的应用
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - rf-front-end-lna-pa-design
  - antenna-impedance-matching-network
tags:
  - SAW
  - BAW
  - 射频滤波器
  - 共存
  - Wi-Fi
  - LTE
  - IoT前端
---
# SAW/BAW射频滤波器在IoT频段选择中的应用

在一台同时集成了 4G LTE Cat.1/Cat.4 蜂窝模组、2.4 GHz Wi-Fi 6、BLE 5.3 与 GPS L1 的车载 T-Box 或工业边缘网关里，多根天线之间的空间隔离度通常只有 $12\sim 18\text{ dB}$。当 LTE Band 40（$2300\sim 2400\text{ MHz}$）或 Band 41（$2496\sim 2690\text{ MHz}$）以 $+23\text{ dBm}$（$200\text{ mW}$）满功率发射时，距离 Wi-Fi 2.4 GHz 边缘信道（Ch1 下沿 $2401\text{ MHz}$，Ch11 上沿 $2473\text{ MHz}$）的保护频带（Guard Band）最窄只有 **$1\sim 23\text{ MHz}$**（相对过渡带宽度 $< 0.5\%\sim 1\%$）！若用常规集总 LC 或多层低温共烧陶瓷（LTCC）滤波器（谐振器无载品质因数 $Q_u \approx 30\sim 150$），要想在 $20\text{ MHz}$ 外滚降出 $45\text{ dB}$ 抑制度，通带插入损耗会暴涨至 $10\text{ dB}$ 以上，把接收灵敏度彻底废掉。

声表面波（SAW）与体声波（BAW / FBAR）滤波器通过压电效应将电磁波转化为传播速度慢 **5 个数量级**的固体弹性声波，在 $1.1\text{ mm} \times 0.9\text{ mm}$ 芯片内获得了 $Q_u = 800\sim 3500$ 的陡峭滚降。本文推导 SAW 与 BAW 的声学谐振物理方程及频率温度系数（TCF）漂移边界，并用不跳步算例核算 LTE B40/B41 与 Wi-Fi 2.4 GHz 共存时的保护频带温漂吞噬账本及接收机噪声系数/阻塞链路预算。

---

## 1. 电磁波转声波：SAW 与 BAW/FBAR 物理机制推导

### 1.1 声表面波（SAW）：叉指光刻线宽极限与温漂

SAW 滤波器在单晶钽酸锂（$\text{LiTaO}_3$，常用 $42^\circ\text{ Y-X}$ 切向）或铌酸锂（$\text{LiNbO}_3$）压电晶圆表面蒸镀金属铝叉指换能器（Interdigital Transducer, IDT）。射频交变电场激发沿晶体表面 $1\sim 2$ 个波长深度内传播的瑞利波/漏声表面波，声速仅为 **$v_{\text{SAW}} \approx 3500\sim 4100\text{ m/s}$**（对比真空光速 $3\times 10^8\text{ m/s}$）。

```text
  RF IN ----+---------+---------+                    +---------+---------+---- RF OUT
            |         |         |   v_SAW ~ 3900 m/s |         |         |
         +--+  +---+  +--+  +---+   ===============> +--+  +---+  +--+  +---+
         |  |  |   |  |  |  |   |                    |  |  |   |  |  |  |   |
  =======+==+==+===+==+==+==+===+====================+==+==+===+==+==+==+===+=======
         |<p>|                   单晶压电基底 (42° Y-X LiTaO3)
       指条节距 p = lambda / 2,  单根铝指条线宽 w = p / 2 = lambda / 4
```

相邻正负电极中心间距（节距 $p$）等于半声波波长时发生相长谐振：

$$
f_0 = \frac{v_{\text{SAW}}}{\lambda} = \frac{v_{\text{SAW}}}{2 p} = \frac{v_{\text{SAW}}}{4 w}
$$

**直接算出 SAW 的两大硬物理天花板**：
1. **高频光刻与大功率电迁移极限**：取 $42^\circ\text{ Y-X LiTaO}_3$ 漏波声速 $v_{\text{SAW}} = 4020\text{ m/s}$：
    - 在 Sub-GHz LoRa $868\text{ MHz}$ 处：单指条线宽 $w = \frac{4020}{4 \times 868 \times 10^6} = 1.16\text{ }\mu\text{m}$，光刻宽松且电极截面积大；
    - 推高到 $2.45\text{ GHz}$ 时：$w = \mathbf{0.41\text{ }\mu\text{m}}$；若强推到 $5.8\text{ GHz}$ Wi-Fi，线宽缩至 **$0.17\text{ }\mu\text{m}$（$170\text{ nm}$）**！极细的纯铝/铝铜合金指条不仅欧姆损耗剧增（$Q$ 值在 $2.7\text{ GHz}$ 以上急剧劣化），而且在 $+27\sim +30\text{ dBm}$ 连续发射功率激发的高频声应力下会发生**声致电迁移（Acoustomigration）长出晶须短路烧毁**。
2. **负频率温度系数（TCF）偏大**：普通 $\text{LiTaO}_3$ 晶格在升温时变软膨胀，**$\text{TCF} = \frac{1}{f_0}\frac{\partial f_0}{\partial T} \approx -38\sim -45\text{ ppm}/^\circ\text{C}$**。温度补偿型 **TC-SAW**（在叉指上方沉积具有正弹性温度系数的二氧化硅 $\text{SiO}_2$ 覆盖层）可将 $\text{TCF}$ 压低至 $-15\sim -22\text{ ppm}/^\circ\text{C}$，但会牺牲机电耦合系数 $k^2$ 使最大可实现带宽变窄且成本上升。

### 1.2 体声波（BAW：FBAR 与 SMR）：薄膜厚度纵波谐振与梯形网络

BAW 彻底抛弃表面精细叉指，改在硅衬底上溅射 $c$ 轴择优取向的多晶氮化铝（$\text{AlN}$，或掺钪 $\text{AlScN}$ 拓宽带宽）压电薄膜，利用上下钼/钨平面电极激发沿薄膜**厚度方向垂直往返的体纵波**，声速高达 **$v_{\text{BAW}} \approx 11\,000\text{ m/s}$**！

```text
       FBAR (薄膜腔体体声波谐振器)                    SMR-BAW (固态装配布拉格反射型)
           [ 上电极 Mo/Ru ]                               [ 上电极 Mo/W ]
       ========================                       ========================
       [ 压电薄膜 AlN, 厚度 d ]                       [ 压电薄膜 AlN, 厚度 d ]
       ========================                       ========================
           [ 下电极 Mo/Ru ]                               [ 下电极 Mo/W ]
       +---+              +---+                       ------------------------
       |硅 |  空气微腔全反射 | 硅|                       [ 低声阻抗 SiO2  (lambda/4) ]
       |衬 |  (Air Cavity)| 衬|                       [ 高声阻抗 W/Ta2O5(lambda/4) ] x N层
```

半波长厚度驻波主谐振频率近似为（实际受上下高密度金属电极质量负载修正降低约 $20\%\sim 30\%$）：

$$
f_0 \approx \frac{v_{\text{BAW}}}{2 d_{\text{eff}}}
$$

- 在 $2.45\text{ GHz}$ 处，纯 $\text{AlN}$ 半波长厚度为 $\frac{11\,000}{2 \times 2.45 \times 10^9} = 2.24\text{ }\mu\text{m}$（计入钼电极质量加载后 $\text{AlN}$ 物理膜厚约 $1.1\sim 1.4\text{ }\mu\text{m}$）；即便到了 $5.5\text{ GHz}$ Wi-Fi，膜厚仍有 $0.5\sim 0.7\text{ }\mu\text{m}$，无任何亚微米横向光刻瓶颈！大面积平板电极散热优异，耐受功率高达 **$+30\sim +34\text{ dBm}$**。
- **梯形（Ladder）滤波器陡峭滚降机制**：单颗 BAW 谐振器（Butterworth-Van Dyke 模型）同时具有阻抗趋零的串联谐振点 $f_s$ 与阻抗趋无穷的并联反谐振点 $f_p$（两者间距由机电耦合系数 $k_{\text{eff}}^2 \approx \frac{\pi^2}{4}\frac{f_p - f_s}{f_p} \approx 6.5\%$ 决定）。将并联支路谐振器顶层微增几十纳米质量负载使其 $f_{p,\text{shunt}} \approx f_{s,\text{series}}$，串联支路在右阻带 $f_{p,\text{series}}$ 处断路形成上传输零点，并联支路在左阻带 $f_{s,\text{shunt}}$ 处对地短路形成下传输零点——无需极高阶数即可在通带两侧切出悬崖式滚降（$Q_u$ 高达 $2000\sim 3500$），且 $\text{AlN}$ 原生 $\text{TCF} \approx -18\sim -25\text{ ppm}/^\circ\text{C}$（内嵌薄层 $\text{SiO}_2$ 温补 BAW 可达 **$-3\sim -10\text{ ppm}/^\circ\text{C}$**）。

| 核心维度 | 普通 SAW（$\text{LiTaO}_3$） | 温补 TC-SAW | BAW / FBAR（$\text{AlN}$ / $\text{AlScN}$） | 多层陶瓷 LTCC |
| :--- | :--- | :--- | :--- | :--- |
| 黄金工作频段 | $400\text{ MHz}\sim 2.2\text{ GHz}$ | $600\text{ MHz}\sim 2.6\text{ GHz}$ | $1.7\text{ GHz}\sim 7.1\text{ GHz}$（Wi-Fi 6E/7） | $500\text{ MHz}\sim 10\text{ GHz}$ |
| 谐振器无载 $Q_u$ | $600\sim 1200$ | $800\sim 1600$ | $2000\sim 3500$ | $50\sim 180$ |
| 频率温度系数 TCF | $-38\sim -45\text{ ppm}/^\circ\text{C}$ | $-15\sim -22\text{ ppm}/^\circ\text{C}$ | $-18\sim -25\text{ ppm}/^\circ\text{C}$（温补型 $> -8$） | $\pm 10\sim 30\text{ ppm}/^\circ\text{C}$ |
| 最大连续承受功率 | $+20\sim +25\text{ dBm}$ | $+23\sim +27\text{ dBm}$ | $+30\sim +34\text{ dBm}$ | $> +35\text{ dBm}$ |
| 适用过渡带占比 | $\Delta f / f_0 > 2.5\%$ | $\Delta f / f_0 > 1.2\%$ | **极窄保护带 $\Delta f / f_0 \approx 0.3\%\sim 1.0\%$** | 仅宽过渡带谐波抑制 |

---

## 2. 不跳步手算算例：2.4 GHz Wi-Fi 与 LTE Band 40/41 极窄保护带共存核算

### 2.1 真实频谱冲突地图

考察国内及全球工业网关最严酷的三频段夹击场景：
- **下方紧邻干扰源**：4G TDD-LTE **Band 40**（$2300\sim 2400\text{ MHz}$），上界 **$2400.0\text{ MHz}$**；
- **中间受害/共存系统**：2.4 GHz **Wi-Fi（802.11n/ax 20 MHz 带宽）**：
    - **Channel 1**（中心 $2412\text{ MHz}$，99% 能量带宽 $18\text{ MHz}$ 下沿 **$2403.0\text{ MHz}$**，距 LTE B40 上沿保护带**仅 $\Delta f_{\text{low}} = 3.0\text{ MHz}$**！哪怕放弃 Ch1 退守 **Channel 2** 中心 $2417\text{ MHz}$、下沿 $2408\text{ MHz}$，保护带也仅有 **$8.0\text{ MHz}$**）；
    - **Channel 11**（中心 $2462\text{ MHz}$，上沿 **$2471.0\text{ MHz}$**；欧洲/中国 **Channel 13** 中心 $2472\text{ MHz}$，上沿更是逼近 **$2481.0\text{ MHz}$**）；
- **上方紧邻干扰源**：TDD-LTE / 5G NR **Band 41 / n41**（$2496\sim 2690\text{ MHz}$）下界 **$2496.0\text{ MHz}$**（或 FDD Band 7 上行 $2500\sim 2570\text{ MHz}$），距 Wi-Fi Ch13 上沿保护带仅 **$\Delta f_{\text{high}} = 15.0\text{ MHz}$**（距 Ch11 为 $25.0\text{ MHz}$）。

### 2.2 逐步核算一：TCF 温漂如何吞光窄保护频带

户外工业网关工作环境温度 $-40^\circ\text{C}\sim +85^\circ\text{C}$，且发射时滤波器内部声耗散自热使芯片结温升至 $T_{\max} = +100^\circ\text{C}$（全温区跨度 $\Delta T_{\text{span}} = 140^\circ\text{C}$，相对 $25^\circ\text{C}$ 常温向上漂移 $+75^\circ\text{C}$、向下漂移 $-65^\circ\text{C}$）：

1. **若误用普通 SAW（$\text{TCF} = -42\text{ ppm}/^\circ\text{C}$，$2.45\text{ GHz}$）**：
    - 高温 $+100^\circ\text{C}$ 时，整个滤波器通带与阻带台阶向低频端平移：

        $$
        \Delta f_{\text{hot}} = 2471\text{ MHz} \times \left(-42 \times 10^{-6}/^\circ\text{C}\right) \times 75^\circ\text{C} = \mathbf{-7.78\text{ MHz}}
        $$

    - 低温 $-40^\circ\text{C}$ 时，整个滤波器向高频端平移：

        $$
        \Delta f_{\text{cold}} = 2471\text{ MHz} \times \left(-42 \times 10^{-6}/^\circ\text{C}\right) \times (-65^\circ\text{C}) = \mathbf{+6.75\text{ MHz}}
        $$

    - **全温区频率摆动包络 $|\Delta f_{\text{total}}| = 14.53\text{ MHz}$**！加上晶圆制造中心频率公差 $\pm 2.5\text{ MHz}$，总不确定度达 **$19.5\text{ MHz}$**——直接把 Ch13 与 LTE B41 之间 $15.0\text{ MHz}$ 的保护带**彻底吞穿**！如果在常温设好通带保住 Ch13 插损，低温 $-40^\circ\text{C}$ 时右阻带上移 $+6.75\text{ MHz}$，对 $2496\text{ MHz}$ 的抑制度从 $40\text{ dB}$ 崩塌到不足 $12\text{ dB}$；反之若高温 $+100^\circ\text{C}$ 通带下移 $-7.78\text{ MHz}$，Wi-Fi Ch11/Ch13 高端副载波直接撞上自身右滚降悬崖，插损暴涨至 $8\text{ dB}$ 且群时延畸变导致 64-QAM/256-QAM EVM 彻底解调失败！
2. **改用高 $Q$ BAW/FBAR 共存滤波器（如 Qorvo QPQ1905 / Broadcom FBAR，$\text{TCF} = -18\text{ ppm}/^\circ\text{C}$ 或温补 BAW $-6\text{ ppm}/^\circ\text{C}$）**：
    - 全温区 $140^\circ\text{C}$ 总漂移缩减至 $2471 \times 6\times 10^{-6} \times 140 = \mathbf{2.08\text{ MHz}}$（原生 AlN BAW 为 $6.2\text{ MHz}$），配合 $Q_u > 2800$ 带来的 $< 8\text{ MHz}$ 极窄 $3\text{ dB}\to 45\text{ dB}$ 过渡裙边，才能在全温区内同时锁住通带低插损与邻带深抑制（注意：面对仅隔 $3\text{ MHz}$ 的 LTE B40 $2395\text{ MHz}$，即便顶级 BAW 滤波器为了在 $2400\text{ MHz}$ 压出 $> 45\text{ dB}$ 衰减，也会故意削掉 Wi-Fi **Ch1 甚至 Ch2** 边缘 $2\sim 4\text{ dB}$ 增益，数据手册会诚实标注 Ch1/Ch13 功率回退 Power Back-off 规范！）。

### 2.3 逐步核算二：LTE 阻塞（Blocking）与级联噪声系数（Friis）双约束链路预算

设网关板上 LTE B41 发射功率 $P_{\text{TX, LTE}} = +23.0\text{ dBm}$（$@2500\text{ MHz}$），LTE 与 Wi-Fi 双天线空间隔离度 $I_{\text{ant}} = 15.0\text{ dB}$；Wi-Fi 接收前端 LNA 增益 $G_{\text{LNA}} = 14.0\text{ dB}$，噪声系数 $\text{NF}_{\text{LNA}} = 2.0\text{ dB}$，输入 1 dB 压缩点 $\text{IP}_{1\text{dB}} = -10.0\text{ dBm}$；LTE 发射机落入 $2462\text{ MHz}$（Wi-Fi Ch11，$20\text{ MHz}$ 带宽即 $73.0\text{ dBHz}$）处的带外发射噪底谱密度为 $N_{\text{OOB, LTE}} = -132\text{ dBm/Hz}$。

1. **防 LNA 饱和阻塞硬约束（滤波器必须放在 LNA 之前！）**：
    耦合到 Wi-Fi 天线口的 LTE 强主载波功率为：

    $$
    P_{\text{in, ant}} = +23.0\text{ dBm} - 15.0\text{ dB} = +8.0\text{ dBm}
    $$

    若采用“先 LNA 后 BPF”，$+8.0\text{ dBm}$ 比 LNA 的 $\text{IP}_{1\text{dB}} = -10.0\text{ dBm}$ 高出 **$18\text{ dB}$**，LNA 第一级晶体管直接进入深度非线性削顶阻塞，整个 Wi-Fi 接收机完全致盲！
    将 **BAW 共存带通滤波器置于天线与 LNA 之间**（通带插损 $\text{IL}_{\text{BPF}} = 1.8\text{ dB}$，在 $2500\text{ MHz}$ 处带外抑制度 $R_{2500} = 48.0\text{ dB}$）：
    到达 LNA 输入端的 LTE 残余载波功率被压低至：

    $$
    P_{\text{in, LNA}} = +8.0\text{ dBm} - 48.0\text{ dB} = -40.0\text{ dBm} \ll -10.0\text{ dBm}\quad (\text{留有 } 30\text{ dB 线性裕量!})
    $$

2. **前置插损恶化接收机噪声系数与同频带外噪声抑制界限**：
    - 根据无源损耗级联 **Friis 噪声方程**，前置滤波器的插入损耗 $1:1$（以 $\text{dB}$ 计）叠加到系统总噪声系数上：

        $$
        \text{NF}_{\text{sys}} = \text{IL}_{\text{BPF}} + \text{NF}_{\text{LNA}} = 1.8\text{ dB} + 2.0\text{ dB} = 3.8\text{ dB}
        $$

        此时 Wi-Fi 接收机等效输入热噪底谱密度为 $N_{\text{th}} = -174.0\text{ dBm/Hz} + 3.8\text{ dB} = -170.2\text{ dBm/Hz}$。
    - **极其关键的物理盲区警告**：Wi-Fi 自己的接收 BAW 滤波器只能滤掉 $2500\text{ MHz}$ 的 LTE 主载波，**却完全滤不掉 LTE PA 泄漏到 $2462\text{ MHz}$（Wi-Fi 自身通带内！）的宽带带外噪声 $N_{\text{OOB, LTE}}$**！
        若 LTE 发射端没有加装在 $2462\text{ MHz}$ 处同样具备高抑制度的 **LTE B41 BAW 滤波器**：$-132\text{ dBm/Hz}$ 的 LTE 宽带底噪经 $15\text{ dB}$ 天线隔离到达 Wi-Fi 天线口仍有 **$-147\text{ dBm/Hz}$**，比 Wi-Fi 自身热噪底 $-170.2\text{ dBm/Hz}$ 高出 **$23.2\text{ dB}$**，照样把 Wi-Fi 灵敏度恶化 $23\text{ dB}$！
        **对称共存铁律**：共存滤波必须**成对部署**——LTE B41 发射出口同样必须串入在 $2462\text{ MHz}$ 处提供 $\ge 35\text{ dB}$ 抑制的 BAW 滤波器，把泄漏过来的带外发射底噪压到 $-132 - 15 - 35 = -182\text{ dBm/Hz} \ll -170.2\text{ dBm/Hz}$（灵敏度恶化 $< 0.3\text{ dB}$），共存才真正闭环！

---

## 3. 真实工程失效边界与 PCB 寄生退化

1. **同频段重叠协议（2.4 GHz Wi-Fi vs BLE / Zigbee）严禁幻想用滤波器分离**：Wi-Fi（$2412\sim 2472\text{ MHz}$）与 BLE（$2402\sim 2480\text{ MHz}$，$40$ 个信道）在频域上 100% 互相咬合，任何物理无源滤波器都不可能既放行 Wi-Fi 又挡住同一频率的 BLE。同频段多协议共存唯一可行的硬件手段是 **MAC 层硬件三线 PTA（Packet Traffic Arbiter：`WLAN_ACTIVE` / `BT_ACTIVE` / `BT_PRIORITY`）时分复用仲裁** + 双天线极化/空间隔离 $> 25\text{ dB}$。
2. **PCB 接地电感（Ground Via Inductance）把 $50\text{ dB}$ 阻带毁成 $22\text{ dB}$**：
    一颗 $1.1\times 0.9\text{ mm}$ 封装的 BAW 滤波器在手册上标称 $2500\text{ MHz}$ 抑制度 $48\text{ dB}$，意味着只有 $1.6 \times 10^{-5}$ 的功率允许漏过去。如果滤波器底部 3 个 `GND` 焊盘在 PCB 上共用了一根 $1.5\text{ mm}$ 细引线再打单个过孔下地，这颗过孔约 **$0.5\text{ nH}$** 的寄生电感在 $2.5\text{ GHz}$ 下的感抗为 $X_L = 2\pi f L = 7.85\text{ }\Omega$！梯形网络并联支路谐振器原本靠对地 $< 0.3\text{ }\Omega$ 短路来挖掘传输零点，串进 $7.85\text{ }\Omega$ 共地电感后，信号直接通过共地阻抗从输入跨步直通耦合到输出（Fly-by Feedthrough），实测 $S_{21}$ 阻带平台瞬间抬高到 **$-22\text{ dB}$**！
    - **版图硬规**：每个 `GND` 焊盘必须独立就近打双接地盲孔/通孔直连第二层完整射频参考地；`IN` 与 `OUT` $50\text{ }\Omega$ 微带线呈 $180^\circ$ 反向引出，严禁在芯片下方任何内层穿行痕迹，端口匹配电感采用垂直交叉摆放或接地共面波导（CPWG）加屏蔽缝合过孔墙（Via Fence）。
3. **群时延波动（Group Delay Ripple）引发宽带边缘信道 EVM 恶化**：BAW 梯形滤波器越靠近滚降悬崖边缘，相位非线性越剧烈，通带最外侧 $2\text{ MHz}$ 的群时延会从中心平坦区的 $3\text{ ns}$ 飙升至 $25\sim 45\text{ ns}$。对 $20\text{ MHz}/40\text{ MHz}$ OFDM 宽带信号，过大的群时延斜率会超出循环前缀均衡容限，表现为中心信道（Ch6）吞吐量满分，而边缘信道（Ch1、Ch11）高阶 MCS 掉速丢包。选型时绝不能只看 $-3\text{ dB}$ 频点，必须核查手册在边缘信道全子载波带宽内的 **Group Delay Ripple（要求 $< 15\sim 20\text{ ns}$）** 与插入损耗斜率。
4. **静电击穿（ESD）脆弱性**：$2.4\text{ GHz}$ SAW 铝叉指间隙仅 $0.4\text{ }\mu\text{m}$，耐压不足 $50\sim 100\text{ V}$ HBM（人体静电模型），天线口直接相连极易在冬季装配或外接鞭状天线时被静电瞬间击穿叉指熔断。天线馈点与 SAW/BAW 之间必须并联寄生电容 $< 0.15\text{ pF}$ 的专用射频双向 ESD 二极管或串联高 $Q$ 隔直电容 + 接地射频扼流电感（Shunt Inductor to GND，$15\sim 27\text{ nH}$）泄放静电电荷。

---

## 参考文献

1. Hashimoto, K.-Y. *RF Bulk Acoustic Wave Filters for Communications*, Artech House, 2009; *Surface Acoustic Wave Devices in Telecommunications: Modelling and Simulation*, Springer, 2000.
2. Ruby, R. "A Snapshot in Time: The Future in Filters for Cell Phones," *IEEE Microwave Magazine*, vol. 16, no. 7, pp. 46–59, Aug. 2015.
3. Aigner, R. "SAW and BAW Technologies for RF Filtering and Multiplexing: A Status Overview," *IEEE International Ultrasonics Symposium (IUS)*, pp. 582–589, 2008.
4. Qorvo Inc. *QPQ1905 2.4 GHz Wi-Fi BAW Coexistence Filter Datasheet*, Rev. D, 2021; * Wi-Fi and LTE Coexistence White Paper*, 2020.
5. 3GPP TS 36.101 V17.6.0. *Evolved Universal Terrestrial Radio Access (E-UTRA); User Equipment (UE) radio transmission and reception*, 2022; ETSI EN 300 328 V2.2.2 (2.4 GHz ISM Band Wideband Transmission Systems), 2019.
