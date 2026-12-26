---
schema_version: '1.0'
id: lorawan-adr-algorithm-analysis
title: LoRaWAN ADR自适应速率算法深度分析
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - lora-spread-factor-optimization
tags:
  - LoRaWAN
  - ADR
  - 扩频因子
  - SNR
  - 网络容量
  - LinkADRReq
  - 移动性
---
# LoRaWAN ADR自适应速率算法深度分析

在同一个覆盖半径 $1.5\text{ km}$ 的 LoRaWAN 网关下，距离网关 $80\text{ m}$ 的路灯控制器收到的上行信噪比高达 $+10\text{ dB}$，而距离 $1.4\text{ km}$ 地下井盖下的水表信噪比为 $-17\text{ dB}$。如果所有终端都维持入网时的保守扩频因子 `SF12` 与最大发射功率 $+14\text{ dBm}$，近处那台路灯控制器不仅白白浪费了 **$23.3$ 倍** 的空口发射时间与电池电量，还会以超过 $-55\text{ dBm}$ 的强信号轰击网关射频前端，通过跨 SF 非完全正交旁瓣把远处水表的微弱信号直接淹没。

**自适应数据速率（Adaptive Data Rate, ADR）** 是 LoRaWAN MAC 层用来消除这种空口资源错配的闭环控制机制：它被严格拆分为**网络服务器侧（NS）的主动提速降功率算法**与**终端侧（End-Device）的无下行盲区自救退避状态机**两半——有趣的是，LoRa Alliance 官方规范（*TS001-1.0.4*）**只强制规定了终端侧的 MAC 命令字节协议与失联退阶状态机**，而把网络侧如何估计信噪比、如何切分步长完全留给 ChirpStack、The Things Stack 等网络服务器自行实现。看懂这两端的字节交互与裕量数学模型，是调优高密度 LoRaWAN 专网容量的核心基本功。

---

## 1. ADR 协议帧字节交互：`FCtrl` 标志位与 `LinkADRReq/Ans` 原子规则

ADR 的一切状态同步都寄生在标准数据帧头 `FHDR` 的控制字节 `FCtrl` 以及 MAC 命令字段（`FOpts` 或 `FPort = 0` 的 `FRMPayload`）中，无需专门建立控制连接。

### 1.1 `FCtrl` 控制位与 `LinkADRReq`（CID `0x03`）字节解剖

```text
上行 FHDR.FCtrl (1 Byte):
+-------+-----------+-------+--------+---------------+
| Bit 7 |   Bit 6   | Bit 5 | Bit 4  |   Bit 3..0    |
|  ADR  | ADRACKReq |  ACK  | ClassB |   FOptsLen    |
+-------+-----------+-------+--------+---------------+

网络侧下发 LinkADRReq MAC 命令 (CID = 0x03, 紧跟 4 Bytes 参数):
+----------+--------------------+------------------+------------------------+
| CID (1B) | DataRate_TXPower   | ChMask (2 Bytes) | Redundancy (1 Byte)    |
|   0x03   | [7:4] DR | [3:0]TX | Bit 0..15 信道位 | [7]RFU|[6:4]Cntl|[3:0]Nb|
+----------+--------------------+------------------+------------------------+
                                                             └─ NbTrans (1~15 次重发)

终端侧回复 LinkADRAns MAC 命令 (CID = 0x03, 紧跟 1 Byte 状态码):
+----------+----------------------------------------------------------------+
| CID (1B) | Status (1 Byte): [7:3] RFU | [2] PowerACK | [1] DR_ACK | [0] ChMaskACK |
|   0x03   | 原子生效铁律：仅当 Bit2=1 且 Bit1=1 且 Bit0=1 (0x07) 时才执行变更！ |
+----------+----------------------------------------------------------------+
```

这里藏着两条现场抓包排障最容易踩坑的协议硬约束（*TS001-1.0.4* Section 5.2）：
1. **全有或全无的原子执行铁律（All-or-Nothing Atomicity）**：`LinkADRReq` 一次性打包下发了目标数据速率 `DR`、发射功率索引 `TXPower`、可用信道掩码 `ChMask` 与每包无确认重复发送次数 `NbTrans`。终端固件收到后逐项校验硬件与区域参数合法性——**只要其中任何一项不合法（例如 NS 错误启用了未配置的信道使 `ChMaskACK = 0`，或下发了终端不支持的功率档位使 `PowerACK = 0`），终端必须拒绝整条指令的全部三项修改**，保持原参数不变并在 `LinkADRAns` 中将对应失败位置 `0` 回报给 NS！
2. **连续多条 `LinkADRReq` 块合并规则（Atomic Block）**：在 `US915` 或 `CN470` 等拥有 64～96 个上行信道的频段，单条 `LinkADRReq` 的 16 位 `ChMask` 不足以描述全部信道掩码，NS 会在**同一帧下行**中连续拼接多条 `LinkADRReq`。规范规定终端必须按序拼接所有 `ChMask` 统一做最终信道非空校验，而 `DR`、`TXPower` 与 `NbTrans` **仅提取最后一条 `LinkADRReq` 的设定值**，并针对每一条请求生成对应的 `LinkADRAns`。

---

## 2. 网络服务器侧 ADR 估计算法与不跳步手算推演

当终端将上行帧的 `FCtrl.ADR` 位置 `1`（声明自身为静止或准静止设备，允许网络接管射频速率）后，以 Semtech 标准参考实现（被 ChirpStack 与 The Things Stack 广泛继承并扩展）为代表的 NS 侧算法按以下四步循环运行：

### 2.1 20 帧滑动窗口裕量公式与步进状态转移

1. **多网关聚合与 20 帧历史收集**：对于终端发出的每一帧上行 $k$，若周围有 $G$ 台网关同时收到该帧，NS 取**所有接收网关中最高的信噪比** $\text{SNR}_k = \max_{g \in \{1\dots G\}} \text{SNR}_{k,g}$ 存入长度为 $W = 20$ 的滑动队列（一旦终端切换了 `DR` 或 `TXPower`，历史队列立即清空重采）。
2. **链路峰值/分位数信噪比估计**：
   - **经典 Semtech 峰值法**：取最近 20 帧的最大值 $\text{SNR}_{\text{est}} = \max_{k=1\dots 20} \text{SNR}_k$（假设固定节点偶发的深衰落只是瞬态干扰，取最高值能最快压低 SF，但在高波动城市信道下过于激进）；
   - **稳健改进法（ADR+，Slabicki et al., NOMS 2018）**：改取 20 帧的**算术均值**或 **P80/中位数** $\text{SNR}_{\text{est}} = \text{Median}(\text{SNR}_{1\dots 20})$，大幅抑制偶发视距反射尖峰引发的误提速丢包。
3. **计算净信噪比裕量 $\text{SNR}_{\text{margin}}$ 与可调整步数 $N_{\text{step}}$**：
   查当前数据速率对应的解调门限 $\text{SNR}_{\text{req}}(SF)$（`SF12` 为 $-20.0\text{ dB}$，每降一级 SF 门限升高 $2.5\text{ dB}$，至 `SF7` 为 $-7.5\text{ dB}$），再扣除系统级安装衰落安全裕度 $M_{\text{device}}$（ChirpStack / TTN 默认配置为 **$10.0\text{ dB}$**）：

$$\text{SNR}_{\text{margin}} = \text{SNR}_{\text{est}} - \text{SNR}_{\text{req}}(SF_{\text{cur}}) - M_{\text{device}}$$

$$N_{\text{step}} = \left\lfloor \frac{\text{SNR}_{\text{margin}}}{3.0\text{ dB}} \right\rfloor$$

   （注：每级 SF 真实灵敏度跨度为 $2.5\text{ dB}$，Semtech 参考算法除以 $3\text{ dB}$ 相当于每跳一级再多留 $0.5\text{ dB}$ 保守垫层。）
4. **“先提速率、后降功率”两阶段贪心执行**：
   - **当 $N_{\text{step}} > 0$ 时**：优先每次消耗 $1$ 个 `step` 将扩频因子下调 1 级（`SF12 -> SF11 -> ... -> SF7`，因为降 SF 直接成倍削减空口时间与碰撞概率，全网收益远大于仅降功率！）；当 $SF$ 已经触达最高速率下限 **`SF7`（EU868 `DR5`）** 后若仍有剩余正步数 $N_{\text{rem}} > 0$，再每步将发射功率 $P_{\text{tx}}$ 下调一个功率档位（EU868 `RP002` 定义每档间隔 **$2\text{ dB}$**：`TXPower 0 = 14 dBm, 1 = 12 dBm, ..., 7 = 0 dBm`；部分旧实现按 $3\text{ dB}$ 折算），直至最低功率档 $P_{\min}$。
   - **当 $N_{\text{step}} < 0$ 时**：说明当前速率下余量不足 $10\text{ dB}$；由于此时终端已经在用偏高速率发包（一旦信道再恶化连下行都收不到），NS 只做**上调发射功率**操作（每次调高功率直至 $P_{\max} = +14\text{ dBm}$），而把“降速升 SF”交给终端侧自救机制兜底。

### 2.2 不跳步手算算例：从 `SF12 @ +14 dBm` 一步收敛后的空口与功率收益

设某固定安装在距网关 $250\text{ m}$ 机房内的 `EU868` 温湿度节点刚以 `DR0 (SF12 / 125 kHz)`、默认最高发射功率 `TXPower 0 (+14 dBm)` 完成 OTAA 入网。连续上报 20 帧（每帧 `PL = 20 B`）后，ChirpStack 记录到的 20 帧网关峰值信噪比序列最高值为 $\text{SNR}_{\max} = +2.5\text{ dB}$（中位数为 $+1.0\text{ dB}$），服务器采用默认参数 $M_{\text{device}} = 10.0\text{ dB}$ 与峰值估计法：

1. **查表确定当前门限**：`SF12` 对应 $\text{SNR}_{\text{req}}(\text{SF12}) = -20.0\text{ dB}$；
2. **计算净裕量与总步数**：

$$\text{SNR}_{\text{margin}} = (+2.5) - (-20.0) - 10.0 = \mathbf{+12.5\text{ dB}}$$

$$N_{\text{step}} = \left\lfloor \frac{12.5}{3.0} \right\rfloor = \mathbf{4\text{ 步}}$$

3. **执行贪心分配**：
   - 当前为 `SF12 (DR0)`，距离上限 `SF7 (DR5)` 还有 $5$ 级可升；
   - 全部 $4$ 个步数全部用于降低扩频因子：`SF12 -> SF11 -> SF10 -> SF9 -> SF8 (DR4)`！此时步数耗尽，发射功率维持 `TXPower 0 (+14 dBm)` 不变；
   - NS 构造下行 MAC 指令 `LinkADRReq`: `0x03 | 0x40 (DR=4, TXPower=0) | 0x0007 (启用默认3信道) | 0x01 (Cntl=0, NbTrans=1)`，在终端第 20 帧上行后的 `RX1` 窗口下发。
4. **第二轮微调（再收 20 帧后）**：
   - 终端切至 `SF8 (DR4, SNR_req = -10.0 dB)` 后再发 20 帧，由于物理信号功率未变，网关实测峰值信噪比仍稳定在 $\text{SNR}_{\max} = +2.5\text{ dB}$；
   - 新一轮裕量：$\text{SNR}_{\text{margin}} = 2.5 - (-10.0) - 10.0 = +2.5\text{ dB} \implies N_{\text{step}} = \lfloor 2.5/3 \rfloor = 0$，系统稳态收敛在 **`SF8 @ +14 dBm`**（若该节点再靠近网关 $100\text{ m}$ 使 $\text{SNR}_{\max} = +10.5\text{ dB}$，则第一轮算出 $N_{\text{step}} = \lfloor 20.5/3 \rfloor = 6$ 步：前 $5$ 步直接把速率拉满到 **`SF7 (DR5)`**，剩余 $1$ 步将发射功率降至 **`TXPower 1 (+12 dBm)`**）。
5. **核算单节点空口收益**：
   仅第一轮从 `SF12` 降至 `SF8`，该节点每帧 `20 B` 报文的空口占用时间就从 **$1318.91\text{ ms}$** 骤降至 **$102.91\text{ ms}$**——单包耗电直降 **$92.2\%$**，空口碰撞暴露窗口缩小为原来的 **$1/12.8$**！

---

## 3. 终端侧盲区自救状态机（`ADR_ACK_LIMIT` 与 `ADR_ACK_DELAY`）

试想一种极常见的物理故障：上述节点被 ADR 压到 `SF7 @ +8 dBm` 后，机房门口突然停了一辆大型金属厢式货车，或者最近的那台网关断电离线，导致路径损耗瞬间恶化 $18\text{ dB}$。此时远处另一台备用网关根本解调不了微弱的 `SF7` 上行信号——**既然 NS 连一帧上行都收不到，NS 侧的 ADR 算法就永远无法得知节点已经失联，更不可能下发提功率降速指令**！

为了打破这个死锁，*TS001-1.0.4* 在终端固件内硬编码了一套纯本地计数的**无下行自动退阶状态机**：
- 终端内部维护无下行计数器 `ADR_ACK_CNT`：每发一帧上行加 $1$；**只要收到任何一帧合法下行（无论是不是确认帧），`ADR_ACK_CNT` 立即清零**。
- 标准默认阈值：`ADR_ACK_LIMIT = 64`，`ADR_ACK_DELAY = 32`。随着连续收不到下行帧数的增长，终端按精确的台阶逐步放大链路预算：

```text
连续无下行帧数 ADR_ACK_CNT 演进时间轴（初态假设：SF7, TXPower = +8 dBm, 自定义 8 信道）：

[帧 1 ~ 63]    正常发送 (FCtrl.ADRACKReq = 0)，不强制要求 NS 回包，节省网关宝贵的下行占空比
      │
[帧 64] ─────► 触达 ADR_ACK_LIMIT (64)！终端将上行头 FCtrl.ADRACKReq 置 1，
      │        请求 NS 在接下来 32 帧内任意回一包空下行证明“我还听得见你”
      │        （注：NS 无需立即在帧 64 回包，可择空闲时刻从容调度）
      ▼ (若仍无下行，再等 ADR_ACK_DELAY = 32 帧)
[帧 96] ─────► 第 1 级自救：一步将发射功率直接拉满至区域默认最大功率 (+14 dBm)！
      │
      ▼ (再等 32 帧无下行)
[帧 128] ────► 第 2 级自救：降低一级数据速率 (SF7 ──► SF8, 灵敏度 +2.5 dB)
      │
[帧 160 / 192 / 224 / 256] ──► 每隔 32 帧继续逐级升 SF (SF9 ──► SF10 ──► SF11 ──► SF12)
      │
[帧 288] ────► 终极自救（已达最低速率 SF12）：恢复区域默认全信道掩码（防止原网关特定频点故障）！
```

这套阶梯设计的精妙之处在于时间尺度解耦：**正常工况下长达 63 帧完全零下行开销**，避免网关因为给成千上万台设备回 ACK 而把自身 $1\%/10\%$ 下行占空比打爆；但代价也是致命的——**如果终端每小时只发 1 包，从 `SF7` 失联到第 96 帧拉满功率需要整整 $96\text{ 小时}$（4 天），退回到 `SF12` 更需要 $256\text{ 小时}$（10.7 天）的数据黑洞期**！

---

## 4. 真实失效边界与高密度运维调参铁律

1. **移动资产（物流车、牲畜项圈、共享单车）绝对禁止开启标准 ADR**：
   从上面的时间轴一眼就能看出：标准 ADR 后台需要 **20 帧** 建窗提速，失联后需要 **96～256 帧** 才能退回高扩频！一辆快递车停在网关铁塔下装货半小时发了 20 包被压成 `SF7 @ +4 dBm`，一脚油门开出 $2\text{ km}$ 外后，接下来几百帧数据将全部石沉大海。**移动终端必须在固件中强制置 `FCtrl.ADR = 0`**，改用**盲自适应数据速率（Blind ADR）**——例如固定每个上报周期轮询连发 2～3 帧不同扩频因子组合（如第 1 帧发省电的 `SF7`，第 2 帧发保底的 `SF10`），不依赖任何历史信道反馈即兼具近距低均值能耗与远距高送达率。
2. **多网关热区“下行半双工致盲”抵消 ADR 收益**：
   如果运维人员为了测试连通性，在 ChirpStack 后台把 `Installation Margin` 设得过低（如 $3\text{ dB}$），会导致大批处在瑞利快衰落边缘的设备在“提速 → 丢包触发 `ADRACKReq` → 网关被迫发下行 → 收到下行重新被提速”之间剧烈乒乓震荡。要知道 SX1302 网关是**半双工**的：网关在发射一帧 $200\text{ ms}$ 下行 `LinkADRReq` 的瞬间，其自身所有 8 个上行接收通道全部被本机功放闭锁失聪，直接导致该时刻全网正在发送的所有上行包集体丢包！工程上线必须监控全网 `LinkADRReq` 下发频率，室外固定节点建议将 `M_device` 设在 **$10\sim 15\text{ dB}$** 并改用均值/中位数 SNR 估计器。
3. **`NbTrans` 无确认冗余重发与法规占空比碰撞**：
   `LinkADRReq` 中的 `NbTrans`（取值 $1\sim 3$）是一个极少被充分利用却比 Confirmed 确认帧高效得多的可靠性杠杆：NS 可命令边缘弱信号终端对每一帧无确认上行自动在随机信道连发 $2$ 次（无需网关回下行 ACK），将单次随机碰撞丢包率 $p$ 直接平方压降至 $p^2$。但在 `EU868` 等 $1\%$ 占空比区域，固件底层 MAC 状态机必须将 `NbTrans` 乘入累计空口时长账本，若对 `SF12` 节点下发 `NbTrans = 3`，单次业务上报空口时间将暴涨至 $3.96\text{ s}$，发完一次后终端将陷入长达 $6.5$ 分钟的占空比静默锁死。

## 参考文献

[1] LoRa Alliance, *LoRaWAN L2 1.0.4 Specification (TS001-1.0.4)*, Section 4.3.1.1 & Section 5.2 (LinkADRReq/Ans), Oct. 2020.
[2] Semtech Corporation, *LoRaWAN Mobile Applications: Blind ADR*, Application Note AN1200.28, May 2017.
[3] M. Slabicki, G. Premsankar, and M. Di Francesco, "Adaptive Configuration of LoRa Networks for Dense IoT Deployments," in *Proc. IEEE/IFIP Network Operations and Management Symposium (NOMS)*, Taipei, Taiwan, Apr. 2018, pp. 1–9.
[4] F. Cuomo, M. Campo, A. Caponi, G. Bianchi, G. Rossini, and P. Pisani, "EXPLoRa: Extending the Performance of LoRa by Suitable Spreading Factor Allocations," in *Proc. IEEE 13th International Conference on Wireless and Mobile Computing, Networking and Communications (WiMob)*, Oct. 2017, pp. 1–8.
[5] S. Li, U. Raza, and A. Khan, "How Agile is the Adaptive Data Rate Mechanism of LoRaWAN?" in *Proc. IEEE Global Communications Conference (GLOBECOM)*, Dec. 2018, pp. 1–6.
[6] LoRa Alliance, *LoRaWAN Regional Parameters (RP002-1.0.4)*, Nov. 2022.
