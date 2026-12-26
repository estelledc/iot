---
schema_version: '1.0'
id: wake-up-receiver-iot-mac
title: 唤醒接收器在IoT MAC层中的超低功耗设计
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 16
prerequisites: UNKNOWN
tags:
  - WuRx
  - 唤醒接收器
  - 占空比
  - MAC
  - 超低功耗
  - IEEE-802.11ba
  - OOK
---
# 唤醒接收器在IoT MAC层中的超低功耗设计

## 1. 工程痛点：占空比（Duty-Cycling）MAC 无法打破的“功耗—延迟”铁三角死锁

在需要随时响应下行控制指令的电池供电终端（如智能门锁远程开锁、消防排烟阀应急联动、医院资产实时寻呼、低功耗 Wi-Fi 传感器）中，传统单一主射频芯片的 MAC 协议面临一个无法调和的物理死锁：

* **常开监听**：主射频收发机（Wi-Fi / BLE / 802.15.4）开启接收机等待随时可能到来的指令，接收电流高达 $15\ \text{mA} \sim 60\ \text{mA}$——一节 $2000\ \text{mAh}$ 电池不到两天就耗干；
* **周期休眠轮询（Duty-Cycling，如 Wi-Fi DTIM / ContikiMAC / eDRX）**：如果把唤醒周期拉长到 $T_w = 10\ \text{s}$ 省电，远程开锁的平均响应延迟就恶化到 $5\ \text{s}$（用户站在门外抓狂）；如果为了保证 $< 200\ \text{ms}$ 低延迟而把 $T_w$ 压到 $200\ \text{ms}$，节点哪怕一天只有 $1$ 次真实开门事件，也得白白醒来 **$432{,}000$ 次/天**做无意义的空闲信道监听（Idle Listening）！

**唤醒接收器（Wake-up Receiver, WuRx）**通过在硬件架构上引入一颗**极简、常开、功耗仅微瓦级（$1\ \mu\text{W} \sim 100\ \mu\text{W}$）的副接收机**彻底斩断了功耗与延迟的耦合：平时主 MCU 与主射频 $100\%$ 深度断电休眠（$< 1\ \mu\text{A}$），仅靠 WuRx 实时值守空口；一旦检测到携带自身专属地址码的**唤醒包（Wake-up Packet, WuP）**，WuRx 通过硬件中断引脚瞬间叫醒主芯片全速通信，实现**“零空闲监听 + 毫秒级按需响应”**。

---

## 2. 双射频 WuRx 硬件拓扑与 IEEE 802.11ba 标准架构

### 2.1 无本振包络检波 WuRx 电路流水线与寻址防误唤醒机制

为什么主射频接收机耗电几十毫瓦，而 WuRx 却能压到几微瓦？因为主射频必须运行高频锁相环（PLL）本振、低噪声放大器（LNA）和高速 ADC 才能解调 QAM/OFDM/GFSK；而超低功耗 WuRx **彻底砍掉了高频本振与有源混频器**，只保留最原始的**无源高 Q 匹配 + 肖特基二极管包络检波器 + 超低功耗基带地址相关器**：

```text
共享天线 ──► 射频开关 (或固定小耦合抽头)
                │
                ├──[平时 99.9% 断开休眠]──► 主收发机 (Wi-Fi / BLE / Sub-GHz, 灵敏度 -95 dBm, 功耗 50 mW)
                │                                ▲
                │                                │ 硬件 GPIO 唤醒中断 (仅地址 100% 匹配时拉高!)
                └──[100% 常开值守]────────► 唤醒接收器 WuRx (功耗 1~50 uW, 灵敏度 -55 ~ -75 dBm):
                                            [高 Q 声表滤波 SAW/LC] ──► [无源包络检波器 (解调 OOK)]
                                              ──► [纳米级功耗比较器] ──► [数字 16/32-bit 节点地址相关器]
```

* **单播寻址唤醒（Selective Addressing）**：如果 WuRx 只靠“检测到射频能量就唤醒主芯片”，办公室里任何路过的手机信号都会反复把主芯片叫醒（**虚假唤醒风暴 False Wake-up**）。因此唤醒帧 WuP 必须采用 **OOK + 曼彻斯特编码** 携带 $16\text{–}32\ \text{bit}$ 目标节点 ID（如经典商用芯片 AS3933 在 $125\ \text{kHz}$ 载波下仅耗 $2.7\ \mu\text{A}$，或针对 $868\ \text{MHz}/2.4\ \text{GHz}$ 的射频包络 WuRx）；只有数字相关器逐比特比对命中自身 ID，才拉高 `WAKE_INT` 引脚！

### 2.2 首个主流商用标准：IEEE 802.11ba-2021（Wi-Fi WUR）

为让标准 Wi-Fi AP 无需加装额外射频硬件就能唤醒极低功耗 IoT 终端，**IEEE 802.11ba（Wake-Up Radio）**复用了 802.11ax/ac 基带发射机来合成兼容 $20\ \text{MHz}$ 网格的 **MC-OOK（多载波开关键控）唤醒帧（WUR PPDU）**：
* 帧头前导部分用标准 $20\ \text{MHz}$ Legacy 802.11a Preamble 发送（让周围所有传统 Wi-Fi 手机看懂并自动静默避让，防止碰撞！）；
* 紧随其后的 **WUR Payload 仅占用中心 $4\ \text{MHz}$ 带宽（13 个子载波）**，利用 IFFT 合成 $62.5\ \text{kbps}$（低速远距）或 $250\ \text{kbps}$（高速）的时域 OOK 曼彻斯特脉冲，直接喂给终端侧功耗低于 **$100\ \mu\text{W}$** 的超低功耗 WUR 伴随接收机。

---

## 3. 不跳步手算算例：稀疏告警场景下 ContikiMAC 周期轮询 vs $5\ \mu\text{W}$ WuRx 能耗账本与“误唤醒盈亏平衡点”

* **场景设定**：仓库无线紧急消防联动阀门控制器，由 $3.0\ \text{V}$ 电池供电，要求远程下发关阀指令的平均响应延迟 **$\le 100\ \text{ms}$**；真实下发指令极其稀疏（平均每天仅发生 **$2$ 次**，即每小时 $\lambda_{\text{ev}} = 2 / 24 = 0.0833\ \text{次/h}$）。
* **硬件参数**：
    - 主芯片（Sub-GHz/2.4 GHz MCU + Radio）：接收功耗 $P_{\text{rx, main}} = 45\ \text{mW}$（$15\ \text{mA}$），深度休眠 $P_{\text{sleep}} = 3\ \mu\text{W}$（$1\ \mu\text{A}$）；主芯片每次冷唤醒启动并完成一次通信/检测消耗固定能量 $E_{\text{wake}} = 1.5\ \text{mJ}$（约 $50\ \text{ms} \times 30\ \text{mW}$）。
    - **方案 A（传统 ContikiMAC 周期信道评估轮询）**：为满足平均延迟 $\le 100\ \text{ms}$，唤醒周期必须设 $T_w = 200\ \text{ms}$（每秒醒来 $5$ 次！），每次快速双 CCA 扫描耗电时长 $T_{\text{cca}} = 1.2\ \text{ms}$。
    - **方案 B（外挂常开 $5\ \mu\text{W}$ WuRx）**：WuRx 持续功耗 $P_{\text{wurx}} = 5.0\ \mu\text{W}$，唤醒响应耗时仅 $T_{\text{wup}} = 10\ \text{ms} \ll 100\ \text{ms}$！

1. **计算方案 A（传统占空比轮询）的平均功耗**：
    - 周期空闲监听平均功耗：$P_{\text{idle, A}} = 45\ \text{mW} \times \frac{1.2\ \text{ms}}{200\ \text{ms}} = \mathbf{270.0\ \mu\text{W}}$；
    - 加上主芯片休眠底功耗 $3.0\ \mu\text{W}$ 与每天 2 次真实业务（$2 \times 1.5\ \text{mJ} / 86400\ \text{s} = 0.035\ \mu\text{W}$，可忽略）：

        $$P_{\text{avg, A}} = 270.0 + 3.0 + 0.035 = \mathbf{273.0\ \mu\text{W}} \quad (\text{均流 } 91.0\ \mu\text{A})$$

2. **计算方案 B（常开 WuRx，理想零误唤醒）的平均功耗**：

    $$P_{\text{avg, B}} = P_{\text{sleep}} + P_{\text{wurx}} + P_{\text{event}} = 3.0 + 5.0 + 0.035 = \mathbf{8.04\ \mu\text{W}} \quad (\text{均流 } 2.68\ \mu\text{A！})$$

    - **惊人收益**：在把响应延迟压缩 $10$ 倍（从 $100\ \text{ms}$ 压到 $10\ \text{ms}$）的同时，系统总平均功耗暴降 **$34.0$ 倍**（节省 **$97.1\%$** 电量）！一节 $1000\ \text{mAh}$ 电池续航从 $1.25$ 年跃升至超过 $10$ 年（受限于电池自放电）！

3. **致命反例核验——误唤醒率（False Wake-up Rate, $\lambda_{\text{fw}}$）多高会毁掉全部省电收益？**
    若因 WuRx 缺少地址过滤或强脉冲干扰，每小时误触发 $\lambda_{\text{fw}}$ 次，每次误唤醒白白烧掉主芯片冷启动扫描能量 $E_{\text{wake}} = 1.5\ \text{mJ}$。令 WuRx 方案总功耗追平方案 A（$273\ \mu\text{W}$），解出盈亏平衡误唤醒率 $\lambda_{\text{fw}}^*$：

    $$8.04\ \mu\text{W} + \lambda_{\text{fw}}^* \cdot \frac{1500\ \mu\text{J}}{3600\ \text{s}} = 273.0\ \mu\text{W} \implies \lambda_{\text{fw}}^* = \frac{264.96 \times 3600}{1500} \approx \mathbf{636\ \text{次/小时}} \quad (\approx 10.6\ \text{次/分钟})$$

    但若我们的设计目标是将整机均功耗控制在 $20\ \mu\text{W}$ 以内，则允许的误唤醒率上限被死死压低至 **$< 28\ \text{次/小时}$（即低于 $0.5\ \text{次/分钟}$）**！这定量说明了为什么工业级 WuRx 必须把地址相关性长度做到 $\ge 16\text{–}32\ \text{bit}$ 并严控带外干扰。

---

## 4. 主流低功耗唤醒机制工程对比

| 唤醒技术 | 接收机常开功耗 | 唤醒灵敏度 | 典型唤醒距离 | 核心局限 |
| --- | --- | --- | --- | --- |
| **无源包络检波 WuRx（无 LNA）** | **$0.1 \sim 5\ \mu\text{W}$** | **$-40 \sim -58\ \text{dBm}$** | $5\ \text{m} \sim 30\ \text{m}$ | 灵敏度比主射频差 $40\ \text{dB}$，且易受强邻道 Wi-Fi 阻塞 |
| **带亚阈值 RF 放大/超再生 WuRx** | $10 \sim 100\ \mu\text{W}$ | $-70 \sim -85\ \text{dBm}$ | $50\ \text{m} \sim 300\ \text{m}$ | 仍需窄带 SAW 滤波器抑制带外干扰，增加 BOM 成本 |
| **IEEE 802.11ba WUR (Wi-Fi)** | $< 100\ \mu\text{W}$（目标） | 约 $-75 \sim -85\ \text{dBm}$ | $20\ \text{m} \sim 80\ \text{m}$（对齐 Wi-Fi 覆盖） | 商用路由器 AP 与终端芯片生态推进缓慢 |
| **传统周期轮询 (ContikiMAC / TWT)** | $0\ \mu\text{W}$ 额外硬件（靠主射频） | **$-95 \sim -115\ \text{dBm}$** | 完整主链路距离 | 稀疏突发下行场景下延迟与空闲监听功耗刚性矛盾 |

---

## 5. 真实失效边界与硬件落地死穴

1. **“唤醒半径远小于数据通信半径”的覆盖不对称鸿沟（Range Asymmetry）**：
    这是无源 WuRx 至今未能大规模普及的核心物理瓶颈！主射频芯片（如 Sub-GHz FSK 或 BLE）灵敏度高达 $-100\ \text{dBm}$，可覆盖 $200\ \text{m}$；而一颗 $2\ \mu\text{W}$ 无源二极管包络 WuRx 灵敏度只有 **$-55\ \text{dBm}$**（整整差了 **$45\ \text{dB}$**！），实际唤醒距离只有不到 **$15\ \text{m}$**——结果节点明明能和基站高速传数据，基站却“喊不醒”它！工程上通常需靠提高基站唤醒发射功率（如 $27\text{–}30\ \text{dBm}$）、延长唤醒码片积分时间，或采用多跳近距唤醒接力（Wake-up Relay）弥合差距。
2. **宽带二极管检波器的抗邻道阻塞灾难（Out-of-Band Interference）**：
    无源包络检波二极管对频率几乎没有选择性——哪怕你工作在 $868\ \text{MHz}$，旁边有人打一通 $900\ \text{MHz}$ GSM 手机电话，强带外信号也会直接灌进二极管把直流包络顶死，淹没真实的 OOK 唤醒脉冲！因此实用 WuRx 前端必须串联一颗高 $Q$ 值窄带 **SAW（声表面波）或 BAW 滤波器**，把带外干扰先砍掉 $40\ \text{dB}$ 再送进检波器。
3. **共享天线插入损耗与安全防“电池耗尽攻击（Sleep Deprivation Attack）”**：
    若主射频与 WuRx 共用一根天线，射频开关或功分器会引入 $0.5\text{–}1.5\ \text{dB}$ 插损；更危险的是，如果唤醒地址码明文固定不变，攻击者用廉价 SDR 每秒重放 $10$ 次你的唤醒帧，就能反复叫醒主芯片在几天内把电池彻底榨干！安全关键场景的 WuP 必须使用基于滚动计数器（Rolling Counter）的一次性动态唤醒令牌。

---

## 参考文献

1. IEEE Std 802.11ba-2021, *IEEE Standard for Information Technology — Amendment 3: Wake-Up Radio Operation*, IEEE, Oct. 2021.
2. Rajeev Piyare, Amy L. Murphy, Csaba Kiraly, Pietro Tosato, and Davide Brunelli, "Ultra Low Power Wake-Up Radios: A Hardware and Networking Survey," *IEEE Communications Surveys & Tutorials*, vol. 19, no. 4, pp. 2117–2157, 2017.
3. Michele Magno, Vana Jelicic, Bruno Srbinovski, Vedran Bilas, Emanuel Popovici, and Luca Benini, "Design, Implementation, and Performance Evaluation of a Flexible Low-Latency Nanowatt Wake-Up Radio Receiver," *IEEE Transactions on Industrial Informatics*, vol. 12, no. 2, pp. 633–644, Apr. 2016.
4. Po-Han Peter Wang et al., "A Near-Zero-Power Wake-Up Receiver Achieving −69-dBm Sensitivity," *IEEE Journal of Solid-State Circuits*, vol. 53, no. 6, pp. 1640–1652, June 2018.
