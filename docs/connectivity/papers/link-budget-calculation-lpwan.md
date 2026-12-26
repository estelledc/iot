---
schema_version: '1.0'
id: link-budget-calculation-lpwan
title: LPWAN链路预算计算与覆盖估算
layer: 2
content_type: tutorial
difficulty: intermediate
reading_time: 20
prerequisites:
  - lora-vs-sigfox-vs-nbiot
  - fading-multipath-iot-channel
tags:
  - 链路预算
  - LPWAN
  - MAPL
  - LoRa
  - NB-IoT
  - 路径损耗
  - 接收灵敏度
---
# LPWAN链路预算计算与覆盖估算

在部署低功耗广域网（LPWAN）时，射频芯片宣传页上常见的“视距传输 15 公里”是现场工程翻车的头号诱因：把一台标称最大耦合损耗（MCL）超过 $155\text{ dB}$ 的 LoRa 或 NB-IoT 水表装进铸铁井盖下的混凝土水表井后，往往离楼顶网关仅 $800\text{ m}$ 就彻底失联。原因并不神秘——自由空间理想球面波扩散之外，钢筋混凝土楼板、铸铁井盖涡流屏蔽、小体积内置天线效率劣化以及多径阴影衰落会在几百米内联手吃掉 $40\sim 65\text{ dB}$ 的功率裕量。

**链路预算（Link Budget）** 就是把电磁波从发射机功放管脚到接收机解调器门限之间经历的每一分增益与损耗全部转成对数分贝（$\text{dB}$ / $\text{dBm}$）做加减清算的工程总账本。只要在动工前把**接收机热噪声底限**、**阴影衰落覆盖率分位数余量**与**上下行功率不对称性**逐项算透，就能在图纸阶段直接否决不可行的网关站址，精确锁定单站可靠覆盖半径。

---

## 1. 完整端到端链路预算方程与接收灵敏度物理推导

无线链路从发射端射频芯片引脚出发，经匹配网络、发射天线辐射进入无线信道，再由接收天线捕获、经馈线与防雷器送入接收端低噪放（LNA）。端到端信号电平流动关系如下图所示：

```text
[发射芯片 PA: P_tx (dBm)]
   │  ─ 馈线/巴伦插入损耗 L_tx (dB)
   │  + 发射天线实际增益 G_tx (dBi)  ══► 等效全向辐射功率 EIRP = P_tx - L_tx + G_tx
   ▼
════════════ 无线传播信道：大尺度路径损耗 L_path(d) + 建筑/井盖穿透 L_pen ════════════
   │  (叠加对数正态阴影衰落随机起伏 X_sigma ~ N(0, sigma^2) 与人体/极化失配 L_misc)
   ▼
[接收天线捕获: + G_rx (dBi)]
   │  ─ 同轴馈线/腔体滤波器/防雷器损耗 L_rx (dB)
   ▼
[接收机射频输入功率 P_rx (dBm)] ──► 判据：P_rx - S_rx = M_link >= M_fade + M_imp
```

### 1.1 接收功率、最大允许路径损耗（MAPL）与 MCL

在分贝域中，接收机射频端口实际收到的平均信号功率 $P_{\text{rx}}$（单位：$\text{dBm}$，以 $1\text{ mW}$ 为基准：$P_{\text{dBm}} = 10\log_{10}(P_{\text{mW}})$）为：

$$P_{\text{rx}} = \underbrace{P_{\text{tx}} - L_{\text{tx}} + G_{\text{tx}}}_{\text{EIRP}} - L_{\text{path}}(d) - L_{\text{pen}} - L_{\text{misc}} + G_{\text{rx}} - L_{\text{rx}}$$

式中各物理量含义与工程取值陷阱如下：
- $P_{\text{tx}}$：发射芯片传导输出功率（$\text{dBm}$）。注意受当地无线电法规限制的是辐射出来的 **EIRP**（相对理想点源，单位 $\text{dBm}$）或 **ERP**（相对半波偶极子，$\text{EIRP} = \text{ERP} + 2.15\text{ dB}$）；例如欧洲 ETSI EN 300 220 在 $868.0\sim 868.6\text{ MHz}$ 限制 $\text{ERP} \le +14\text{ dBm}$（即 $\text{EIRP} \le +16.15\text{ dBm}$），而 3GPP NB-IoT Power Class 3 终端允许传导功率 $P_{\text{tx}} = +23\text{ dBm}$。
- $G_{\text{tx}}, G_{\text{rx}}$：收发天线增益（$\text{dBi}$）。室外网关玻璃钢全向天线常为 $+3\sim +6\text{ dBi}$，但塞在紧凑塑料壳体且紧贴电池的物联网终端 **PCB 倒 F 天线或弹簧天线真实辐射增益往往只有 $-6\sim -2\text{ dBi}$**！把终端天线按 $+2\text{ dBi}$ 代入公式是新手最常见的虚高源头。
- $L_{\text{tx}}, L_{\text{rx}}$：射频走线、连接器、SAW/腔体带通滤波器及气体放电管防雷器的插入损耗（室外网关 $5\text{ m}$ RG-58 劣质同轴线在 $900\text{ MHz}$ 就会白白损失 $2.5\text{ dB}$，工程上应改用 LMR-400 低损馈线或网关抱杆直连 PoE 供电，将 $L_{\text{rx}}$ 压至 $0.5\sim 1.5\text{ dB}$）。
- $L_{\text{pen}}$：建筑物外墙、地下室楼板或金属井盖的附加穿透损耗（$\text{dB}$）。

记接收机在目标误包率（如 $\text{PER} \le 1\%$）下所需的最低输入信号功率为**接收灵敏度 $S_{\text{rx}}$**（单位：$\text{dBm}$，通常为 $-120\sim -148\text{ dBm}$ 的大负数）。将不扣除传播与余量前的最大链路跨度定义为系统级最大耦合损耗，再扣除阴影衰落余量 $M_{\text{fade}}$、穿透损耗 $L_{\text{pen}}$ 及干扰底噪抬升余量 $M_{\text{int}}$，即得到可用于反推覆盖半径的**净最大允许传播路径损耗 $\text{MAPL}_{\text{eff}}$**：

$$\text{MAPL}_{\text{eff}} = \left(P_{\text{tx}} - L_{\text{tx}} + G_{\text{tx}} + G_{\text{rx}} - L_{\text{rx}} - S_{\text{rx}}\right) - \left(M_{\text{fade}} + L_{\text{pen}} + M_{\text{int}} + L_{\text{misc}}\right)$$

### 1.2 接收灵敏度 $S_{\text{rx}}$ 从何而来？

任何室温无线接收机的灵敏度都不是芯片厂商凭空拍出来的，而是由热力学玻尔兹曼噪声底、信号有效带宽 $BW$（单位：$\text{Hz}$）、射频前端噪声系数 $NF$（单位：$\text{dB}$）以及基带调制解调器所需的最低信噪比门限 $\text{SNR}_{\min}$（单位：$\text{dB}$）严格决定：

$$S_{\text{rx}} = \underbrace{-174\text{ dBm/Hz}}_{10\log_{10}(k_B T_0 \cdot 1000),\ T_0=290\text{ K}} + 10\log_{10}(BW) + NF + \text{SNR}_{\min}$$

由此一眼看穿三大 LPWAN 路线将灵敏度推向 $-137\sim -148\text{ dBm}$ 的两条物理路径：
1. **压窄带宽 $BW$（超窄带/窄带路线）**：Sigfox 将上行带宽压至 $BW = 100\text{ Hz}$，仅 $10\log_{10}(100) = +20\text{ dB}$ 带宽项就把热噪底压到了 $-154\text{ dBm}$；即便 DBPSK 解调需要 $\text{SNR}_{\min} \approx +8\text{ dB}$、$NF = 4\text{ dB}$，灵敏度仍可直达 $-142\text{ dBm}$。NB-IoT 单音（Single-Tone）上行将子载波压至 $3.75\text{ kHz}$（$10\log_{10}(3750) = 35.74\text{ dB}$），再叠加最多 $128$ 次时域重传相干/非相干合并增益，将 MCL 推至 $164\text{ dB}$（3GPP TR 45.820）。
2. **扩频处理增益换取负 $\text{SNR}_{\min}$（LoRa CSS 路线）**：LoRa 保持 $BW = 125\text{ kHz}$（$10\log_{10}(125000) = 50.97\text{ dB}$，加上 Semtech SX1262 接收噪声系数 $NF \approx 6\text{ dB}$，接收机底噪为 $-117.03\text{ dBm}$），但依靠 $2^{SF}$ 啁啾扩频相关积分，在 `SF12` 时能在信号比噪声低 **$20\text{ dB}$**（$\text{SNR}_{\min} = -20\text{ dB}$）的淹没状态下完成解调，从而获得 $S_{\text{rx}} = -117.03 - 20 = \mathbf{-137.03\text{ dBm}}$（SX1262 数据手册实测典型值为 $-137\text{ dBm}$）。

---

## 2. 阴影衰落概率余量与室外城市场景传播模型

把 $\text{MAPL}_{\text{eff}}$ 换算为覆盖半径 $d$，绝不能套用理想真空自由空间公式 $\text{FSPL}(d) = 32.45 + 20\log_{10}(f_{\text{MHz}}) + 20\log_{10}(d_{\text{km}})$（距离每翻十倍仅增加 $20\text{ dB}$），而必须使用贴近地面绕射与楼群散射的经验路径损耗模型，并严格计入覆盖概率对应的阴影衰落余量。

### 2.1 对数正态阴影衰落余量 $M_{\text{fade}}$ 与边缘 vs 全区覆盖率

在相同距离 $d$ 的圆周上，由于不同方位的楼宇遮挡差异，实测路径损耗围绕均值呈标准差为 $\sigma$（单位：$\text{dB}$，城市场景通常 $\sigma = 8\sim 10\text{ dB}$，郊区 $\sigma = 6\text{ dB}$）的高斯分布 $X_\sigma \sim \mathcal{N}(0, \sigma^2)$。若要求**小区边缘（距离 $d = R$ 圆周上）**的终端连通概率达到 $P_{\text{edge}}$，则必须预留的阴影衰落余量 $M_{\text{fade}}$ 由标准正态分布上分位点给出：

$$P_{\text{edge}} = \Pr(X_\sigma \le M_{\text{fade}}) = \Phi\!\left(\frac{M_{\text{fade}}}{\sigma}\right) \implies M_{\text{fade}} = \sigma \cdot \Phi^{-1}(P_{\text{edge}})$$

工程上极易混淆**小区边缘覆盖率 $P_{\text{edge}}$** 与**小区圆面积平均覆盖率 $P_{\text{area}}$**（圆内近处终端天然拥有更高电平余量，按 Jakes 积分公式在路径损耗指数 $\gamma = 3.5$、$\sigma = 8\text{ dB}$ 下对照如下）：

| 目标边缘连通率 $P_{\text{edge}}$ | 正态分位倍数 $z = \Phi^{-1}(P_{\text{edge}})$ | $\sigma = 8\text{ dB}$ 时所需 $M_{\text{fade}}$ | 对应的圆面积整体覆盖率 $P_{\text{area}}$ | 适用业务等级 |
|---|---|---|---|---|
| $50\%$（零余量裸算） | $0.00$ | $\mathbf{0.0\text{ dB}}$ | $\approx 74\%$ | 严禁用于工程规划（边缘一半设备掉线） |
| $75\%$ | $0.674$ | $\mathbf{5.4\text{ dB}}$ | $\approx 90\%$ | 非关键环境温湿度抽样 |
| $90\%$ | $1.282$ | $\mathbf{10.3\text{ dB}}$ | $\approx 96.5\%$ | 常规智慧城市传感、共享资产定位 |
| $95\%$ | $1.645$ | $\mathbf{13.2\text{ dB}}$ | $\approx 98.4\%$ | 市政水气抄表、冷链合规监控 |
| $99\%$ | $2.326$ | $\mathbf{18.6\text{ dB}}$ | $\approx 99.7\%$ | 安防烟感告警、工业阀门控制 |

### 2.2 Okumura-Hata 城市宏站传播模型

对于工作频率 $f \in [150, 1500]\text{ MHz}$、网关天线挂高 $h_b \in [30, 200]\text{ m}$（普通 $15\sim 30\text{ m}$ 楼顶站也常以此作基准外推并辅以路测校准）、地面终端高度 $h_m \in [1, 10]\text{ m}$、距离 $d \in [1, 20]\text{ km}$ 的中大型城市，经典 **Okumura-Hata 模型**给出的中值路径损耗 $L_{\text{Hata}}(d)$（单位：$\text{dB}$）为：

$$L_{\text{Hata}}(d) = 69.55 + 26.16\log_{10}(f_{\text{MHz}}) - 13.82\log_{10}(h_b) - a(h_m) + \big(44.9 - 6.55\log_{10}(h_b)\big)\log_{10}(d_{\text{km}})$$

其中中小城市终端高度修正因子 $a(h_m) = \big(1.1\log_{10}(f_{\text{MHz}}) - 0.7\big)h_m - \big(1.56\log_{10}(f_{\text{MHz}}) - 0.8\big)$。注意最后一项斜率：当网关挂高 $h_b = 30\text{ m}$ 时，距离对数系数为 $44.9 - 6.55 \times 1.477 = \mathbf{35.22}$（对应路径损耗指数 $\gamma \approx 3.52$，意味着距离每增加一倍损耗增加 $10.6\text{ dB}$，而非自由空间的 $6\text{ dB}$）！

---

## 3. 不跳步手算算例：地下一层水表间 LoRa CN470 vs NB-IoT B8 (900 MHz) 覆盖半径对决

设某老旧城区自来水改造项目，水表安装在居民楼**半地下/地下一层设备间**（建筑外墙加一层钢筋混凝土楼板联合穿透损耗实测均值 $L_{\text{pen}} = 22\text{ dB}$），室外环境阴影标准差 $\sigma = 8\text{ dB}$，合同要求**边缘连通率 $P_{\text{edge}} = 90\%$**（查上表取 $M_{\text{fade}} = 10.3\text{ dB}$），城区同频干扰与人体/安装损耗预留 $M_{\text{int}} + L_{\text{misc}} = 3.7\text{ dB}$（三项附加损耗合计 $22 + 10.3 + 3.7 = \mathbf{36.0\text{ dB}}$）。网关/基站均架设于 $h_b = 30\text{ m}$ 楼顶，水表距地等效高度 $h_m = 1.5\text{ m}$。

### 3.1 方案 A：自建 LoRaWAN CN470 专网（上行 $f = 480\text{ MHz}$，`SF12 / BW 125 kHz`）

1. **上下行短板判定**：根据中国工信部微功率/470–510 MHz 计量频段限值及常规表计设计，水表终端发射功率 $P_{\text{tx,UL}} = +17\text{ dBm}$，表内弹簧天线真实增益 $G_{\text{tx}} = -3.0\text{ dBi}$，巴伦损耗 $L_{\text{tx}} = 0.5\text{ dB}$（终端 $\text{EIRP} = +13.5\text{ dBm}$）；楼顶网关玻璃钢天线增益 $G_{\text{rx}} = +5.0\text{ dBi}$，抱杆短馈线与腔体滤波器损耗 $L_{\text{rx}} = 1.5\text{ dB}$，SX1302 网关在 `SF12/125kHz` 下接收灵敏度 $S_{\text{rx,GW}} = -137.0\text{ dBm}$（下行网关发射 $+17\sim +20\text{ dBm}$，SX1262 终端灵敏度亦为 $-137.0\text{ dBm}$，链路基本对称，以上行为准核算）。
2. **计算上行净允许路径损耗 $\text{MAPL}_{\text{eff,A}}$**：

$$\text{MAPL}_{\text{raw,A}} = 13.5 + 5.0 - 1.5 - (-137.0) = 154.0\text{ dB}$$

$$\text{MAPL}_{\text{eff,A}} = 154.0 - 36.0 = \mathbf{118.0\text{ dB}}$$

3. **代入 Okumura-Hata 公式（$f = 480\text{ MHz}, h_b = 30\text{ m}, h_m = 1.5\text{ m}$）反推最大覆盖半径 $d_{\max,\text{A}}$**：
   - 计算 $\log_{10}(480) = 2.6812$，$\log_{10}(30) = 1.4771$；
   - 终端高度因子：$a(1.5) = (1.1 \times 2.6812 - 0.7)\times 1.5 - (1.56 \times 2.6812 - 0.8) = 3.374 - 3.383 \approx \mathbf{0.0\text{ dB}}$；
   - $1\text{ km}$ 处基准路径损耗截距：

$$L_0(1\text{ km}) = 69.55 + 26.16 \times 2.6812 - 13.82 \times 1.4771 - 0 = 69.55 + 70.14 - 20.41 = \mathbf{119.28\text{ dB}}$$

   - 斜率系数：$K_d = 44.9 - 6.55 \times 1.4771 = \mathbf{35.22}$；
   - 求解 $119.28 + 35.22 \log_{10}(d_{\text{km}}) = 118.0$：

$$\log_{10}(d_{\text{km}}) = \frac{118.0 - 119.28}{35.22} = -0.03634 \implies d_{\max,\text{A}} = 10^{-0.03634} \approx \mathbf{0.92\text{ km}} \ (920\text{ m})$$

看清这个结果：**纸面上自由空间能传几十公里的 `SF12` LoRa，在扣掉地下室穿透 $22\text{ dB}$ 与 $90\%$ 边缘阴影余量 $10.3\text{ dB}$ 后，单座 $30\text{ m}$ 楼顶网关在老城区的真实可靠覆盖半径只有 $920\text{ m}$**！如果把频段换成欧洲 `EU868`（$868\text{ MHz}$ 下 $L_0(1\text{ km})$ 上升至 $126.1\text{ dB}$，且 $\text{ERP} \le 14\text{ dBm}$），可靠地下室覆盖半径更会直接缩水至 **$520\text{ m}$** 左右。

### 3.2 方案 B：运营商 NB-IoT Band 8（上行 $f = 900\text{ MHz}$，CE Level 2 深覆盖档）

- 终端传导发射功率 $P_{\text{tx}} = +23.0\text{ dBm}$，$G_{\text{tx}} = -3.0\text{ dBi}$，$L_{\text{tx}} = 0.5\text{ dB}$（终端 $\text{EIRP} = +19.5\text{ dBm}$，比 LoRa 高出 $6\text{ dB}$）；
- 运营商宏基站三扇区定向板状天线增益高达 $G_{\text{rx}} = +15.0\text{ dBi}$，塔放（TMA）馈线损耗 $L_{\text{rx}} = 1.0\text{ dB}$，开启 CE Level 2（3.75 kHz 单音 + 重传合并）后基站等效解调灵敏度达 $S_{\text{rx}} = -141.0\text{ dBm}$（不含天线增益时 3GPP 耦合损耗达 $164\text{ dB}$）；
- 授权频谱无异构 ISM 突发噪声，干扰余量省去 $2\text{ dB}$（总附加损耗 $34.0\text{ dB}$）：

$$\text{MAPL}_{\text{raw,B}} = 19.5 + 15.0 - 1.0 - (-141.0) = 174.5\text{ dB}, \qquad \text{MAPL}_{\text{eff,B}} = 174.5 - 34.0 = \mathbf{140.5\text{ dB}}$$

- 在 $f = 900\text{ MHz}$（$\log_{10}(900) = 2.9542, a(1.5) \approx 0.06\text{ dB}$）下，$L_0(1\text{ km}) = 69.55 + 26.16\times 2.9542 - 20.41 - 0.06 = \mathbf{126.36\text{ dB}}$：

$$\log_{10}(d_{\text{km}}) = \frac{140.5 - 126.36}{35.22} = +0.4015 \implies d_{\max,\text{B}} = 10^{0.4015} \approx \mathbf{2.52\text{ km}}$$

- 对比一目了然：虽然 $900\text{ MHz}$ 比 $480\text{ MHz}$ 在路径损耗上吃亏约 $7.1\text{ dB}$，但依靠 **终端 $+23\text{ dBm}$ 授权大功率（$+6\text{ dB}$）+ 运营商高增益定向扇区天线（$+10\text{ dB}$）+ 重传合并极低灵敏度（$+4\text{ dB}$）**，NB-IoT 在地下室深覆盖半径上仍达到自建 LoRa 网关的 **$2.7\times$**（单站覆盖面积约 **$7.5\times$**）——代价则是 CE Level 2 大量重传导致单包发射耗电激增十倍以上。

---

## 4. 真实失效边界与现场勘测铁律

1. **上下行不对称陷阱（“网关听得见终端，终端听不见网关”）**：
   许多工程师只算上行链路预算，上线后却发现设备永远卡在 OTAA `JoinRequest` 循环入不了网。根源在于：**网关具备双极化分集天线、外置高线性低噪放（$NF \approx 2\sim 3\text{ dB}$）与高动态多通道 DSP，而终端芯片（如 SX1262，$NF \approx 6\text{ dB}$）挂在低效内置小天线上，且部分频段网关下行功率与上行一样被锁死在 $+14\text{ dBm}$**。此外，在高干扰城区，地面终端周围的消费电子宽带电磁底噪可能比楼顶安静环境并不乐观，或反之楼顶网关被邻近 4G LTE Band 8/Band 20 基站带外强杂散（Out-of-Band Blocking）淹没抬高底噪 $10\sim 15\text{ dB}$。因此**上下行链路预算与接收端实测底噪（Noise Floor Scan）必须分开独立核算**。
2. **金属水表井与菲涅尔区（Fresnel Zone）贴地掠射吸收**：
   全封闭球墨铸铁井盖对 Sub-GHz 信号的屏蔽衰减高达 **$25\sim 40\text{ dB}$**（带观察孔或复合树脂井盖仅为 $5\sim 10\text{ dB}$）；同时当水表天线紧贴潮湿泥土安装（距地 $< 0.1\text{ m}$）时，第一菲涅尔区半径 $r_1 = \sqrt{\frac{\lambda d_1 d_2}{d_1 + d_2}}$ 被大地强吸收切割，实际损耗比 $h_m = 1.5\text{ m}$ 的 Hata 公式再恶化 $8\sim 15\text{ dB}$。遇到全金属井盖，唯一可靠的物理手段是更换复合材料井盖或把胶棒吸盘天线引至井盖下方缝隙处。
3. **低温锂亚电池压降与晶振频偏吞噬灵敏度边界**：
   北方冬季户外 $-25\,^\circ\text{C}$ 时，锂亚硫酰氯（$\text{Li-SOCl}_2$）电池表面钝化膜与内阻飙升，一旦 NB-IoT（$+23\text{ dBm}$ 峰值电流 $220\text{ mA}$）或高功率 LoRa 发射瞬间没有并联混合脉冲电容（HPC/超级电容），电源轨跌落会触发射频功放欠压退回或 MCU 复位；同时，廉价无温补普通石英晶振（XO，$\pm 20\text{ ppm}$）在温差 $60\,^\circ\text{C}$ 下在 $915\text{ MHz}$ 会产生 $\pm 18.3\text{ kHz}$ 的频偏，直接超出窄带（如 `BW=62.5 kHz` LoRa 或 UNB）接收滤波器通带导致解调门限崩塌——窄带高灵敏度链路（`SF12/125kHz` 或 UNB）必须选用 **$\pm 0.5\sim 2\text{ ppm}$ 温补晶振（TCXO）**。

## 参考文献

[1] T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2nd ed., Upper Saddle River, NJ, USA: Prentice Hall, 2002.
[2] Semtech Corporation, *LoRa Modulation Basics*, Application Note AN1200.22, Rev. 2, May 2015.
[3] Semtech Corporation, *SX1261/2 Long Range, Low Power, sub-GHz RF Transceiver Datasheet*, Rev. 2.1, Dec. 2021.
[4] 3GPP, "Cellular System Support for Ultra-Low Complexity and Low Throughput Internet of Things (CIoT)," Technical Report TR 45.820, V13.1.0, Nov. 2015.
[5] M. Hata, "Empirical Formula for Propagation Loss in Land Mobile Radio Services," *IEEE Transactions on Vehicular Technology*, vol. 29, no. 3, pp. 317–325, Aug. 1980.
[6] ITU-R, "Effects of Building Materials and Structures on Radiowave Propagation Above About 100 MHz," Recommendation ITU-R P.2040-3, Aug. 2023.
[7] ETSI, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz; Part 2: Harmonised Standard for access to radio spectrum for non specific radio equipment*, ETSI EN 300 220-2 V3.3.1, 2023.
