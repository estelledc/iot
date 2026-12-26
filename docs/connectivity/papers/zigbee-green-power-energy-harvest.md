---
schema_version: '1.0'
id: zigbee-green-power-energy-harvest
title: Zigbee Green Power能量采集设备协议
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 17
prerequisites:
  - zigbee-3-0-protocol-stack
tags:
  - Zigbee
  - Green Power
  - 能量采集
  - GPD
  - 无电池
  - 压电
  - ZGP
---
# Zigbee Green Power能量采集设备协议

## 1. 工程痛点：为什么指尖按一下产生的 $180\ \mu\text{J}$ 电能根本跑不动标准 Zigbee

在大型酒店客房、装配式办公隔断（玻璃墙无法开槽走 $220\text{ V}$ 电线）以及上千点位的商业照明改造中，“免布线、终身免换电池”的自发电无线墙壁开关是极具吸引力的刚需硬件。其内部没有电池，只装有一个微型电磁感应切割线圈或压电陶瓷换能器（Harvester）：人手指按压翘板并松开的几毫秒内，将指尖机械动能转化为一簇瞬态电能充入几十微法的储能电容中。

然而，哪怕这颗开关采用的是与普通 Zigbee 完全相同的 IEEE 802.15.4 射频芯片，**如果给它刷入标准 Zigbee End Device（`ZED`）固件，按一万次也发不出哪怕一包有效开关灯指令**！原因看一眼能量账本就清楚：
- 标准 `ZED` 冷启动后必须先在空口执行 CSMA-CA 载波侦听、查找/重连父节点（`Rejoin`）、发出长达 $55 \sim 80\text{ B}$ 的完整四层协议头帧，并保持接收机常开等待父节点回复 `MAC ACK` 与 `APS ACK`——这一套标准动作下来持续工作 $30 \sim 120\text{ ms}$，累计耗能高达 **$600 \sim 2{,}500\ \mu\text{J}$**；
- 而单次手指按压经微型发电机整流稳压后，真正能供芯片提取的净电能总共只有 **$120 \sim 300\ \mu\text{J}$**！芯片刚做完信道侦听还没来得及发正文，电容电压就已跌穿 $1.8\text{ V}$ 欠压复位线死机了。

为此，Zigbee 3.0 将 **Zigbee Green Power（ZGP v1.1.2）** 纳入核心规范，专门打造了一套**彻底砍掉握手关联、砍掉接收等待、极度压缩帧长，并由全网常电节点在固定 `Endpoint 242` 接力代译**的超轻量无源通信架构。

---

## 2. 微焦耳（$\mu\text{J}$）级极限能量账本：反推为什么一次按压最多只能盲发 3 帧 GPDF

我们把一次真实的无源动能开关按压过程从牛顿力学一直手算到 2.4 GHz 射频焦耳消耗，看清每一微焦耳花在了哪里。

### 2.1 从手指机械功到储能电容可用净电能 $E_{\text{avail}}$

1. **手指机械输入功**：成年人拇指按压机械自发电模块，典型触发力 $F \approx 7.0\text{ N}$，有效行程 $\Delta x = 1.5\text{ mm}$，输入机械功为：

    $$W_{\text{mech}} = F \cdot \Delta x = 7.0\text{ N} \times 1.5 \times 10^{-3}\text{ m} = 10.5\text{ mJ} = \mathbf{10{,}500\ \mu\text{J}}$$

2. **机—电转换与整流稳压损耗**：弹簧储能弹片瞬间拨动微磁芯线圈（机电转换效率约 $3\% \sim 5\%$，产出约 $350 \sim 500\ \mu\text{J}$ 原始交流脉冲），再经低导通压降有源整流桥充入 $C = 47\ \mu\text{F}$ 陶瓷电容并通过高效同步降压 DC/DC 稳压输出 $V_{\text{DD}} = 2.4 \sim 3.0\text{ V}$（扣除电容跌落至芯片最低工作电压 $V_{\text{min}} = 1.8\text{ V}$ 以下无法抽出的残余底能 $\frac{1}{2} C V_{\text{min}}^2$）。在低温或慢速轻按的严苛设计基线下，可供 MCU+射频挥霍的**保底可用净电能取 $E_{\text{budget}} = \mathbf{180\ \mu\text{J}}$**。

### 2.2 极简 GPDF（Green Power Device Frame）字节瘦身与 $0.96\text{ ms}$ 空口发射时长

为把单帧发射时间压到 $1\text{ ms}$ 以内，ZGP 定义了专用的 **GPDF 极简帧格式**，一刀砍掉了标准 Zigbee 的完整 NWK 路由头、APS 端点头与 ZCL 头：

```text
单向无源开关 GPDF 空中完整物理帧逐字节解剖 (总长仅 30 Bytes = 240 bits!):
┌───────────────┬──────────────────────┬─────────────────────────┬────────────┬─────────┬─────────┐
│ PHY 前导+定界 │ 极简 802.15.4 MAC 头 │ GP Stub NWK 头 + SrcID  │ 安全帧计数 │ GP 命令 │ AES MIC │
│ SHR+PHR (6 B) │  FC+Seq+PAN+0xFFFF   │ FC(2B) + 32-bit GPD ID  │   4 Bytes  │ 1 Byte  │ +MAC FCS│
│               │       (7 Bytes)      │       (6 Bytes)         │ (防重放!)  │(0x22开关│ (4B+2B) │
└───────────────┴──────────────────────┴─────────────────────────┴────────────┴─────────┴─────────┘
  ◀────────────────────────── 空中总比特数 = 30 B × 8 = 240 bits ──────────────────────────────▶
                      在 250 kbps 速率下，单帧纯射频发射时长 T_TX = 0.96 ms!
```

对比标准 Zigbee 开关命令帧（含 SHR 共约 $60 \sim 75\text{ B}$，耗时 $2.2\text{ ms}$），GPDF 靠省略 MAC 层源地址（直接用 GP 头里的 32-bit `GPD SrcID` 唯一标识自身）与合并上层头，将整帧空中时长直接腰斩至 **$T_{\text{TX,1}} = \frac{240\text{ bit}}{250{,}000\text{ bit/s}} = \mathbf{0.96\text{ ms}}$**！

### 2.3 冷启动 + 非易失安全计数 + 连发帧数上限 $N_{\max}$ 逐项手算

以主流超低功耗 802.15.4 Green Power SoC（如 EFR32MG22 / NXP JN5189 / TLSR8258，@$3.0\text{ V}$ 供电，$0\text{ dBm}$ 发射电流 $6.2\text{ mA} \Rightarrow P_{\text{TX}} = 18.6\text{ mW}$）逐阶段扣减 $180\ \mu\text{J}$ 预算：

1. **阶段一：上电冷启动、$32\text{ MHz}$ 晶振起振与硬件 AES-128-CCM* 签名**（耗时 $1.2\text{ ms}$，均流 $3.5\text{ mA} \Rightarrow 10.5\text{ mW}$）：

    $$E_{\text{boot+crypto}} = 10.5\text{ mW} \times 1.2\text{ ms} = \mathbf{12.6\ \mu\text{J}}$$

2. **阶段二：32-bit 安全防重放计数器（`Security Frame Counter`）掉电非易失写回**：
    每次按压开关，计数器**必须**严格递增 $+1$ 并赶在电容彻底没电前写进非易失存储器（否则下次按压发出相同计数器会被全屋灯具当重放攻击直接拒收！）。专用低功耗 NVM 单字快速编程或铁电/步进块写耗时约 $2.5\text{ ms}$ @ $14\text{ mW}$：

    $$E_{\text{NVM}} = \mathbf{35.0\ \mu\text{J}}$$

3. **阶段三：单帧 $0\text{ dBm}$ 盲发（不做 CSMA 侦听、绝不开接收机等 ACK！）与帧间休眠间隙**：
    - 单帧射频锁相预热（$0.25\text{ ms} \times 10\text{ mW} = 2.5\ \mu\text{J}$）+ 发射 $0.96\text{ ms}$（$0.96\text{ ms} \times 18.6\text{ mW} = 17.86\ \mu\text{J}$）：**单帧发射净耗能 $E_{\text{TX,1}} \approx \mathbf{20.4\ \mu\text{J}}$**；
    - 两帧之间为了躲避突发的 Wi-Fi 同频窄脉冲干扰，芯片切回低功耗浅睡拉开约 $1.5 \sim 3.0\text{ ms}$ 帧间隔，外加稳压器静态损耗折合每帧附加约 $E_{\text{gap}} \approx \mathbf{4.6\ \mu\text{J}}$（即每多发一帧总计消耗 $\Delta E_{\text{frame}} = 20.4 + 4.6 = \mathbf{25.0\ \mu\text{J}}$）；
    - 再预留电源轨建立与电容低温等效串联电阻（ESR）不可用裕量 $E_{\text{margin}} \approx \mathbf{55.0\ \mu\text{J}}$。
4. **求解单次按压最大可连发帧数 $N_{\max}$**：

    $$N_{\max} = \left\lfloor \frac{E_{\text{budget}} - E_{\text{boot+crypto}} - E_{\text{NVM}} - E_{\text{margin}}}{\Delta E_{\text{frame}}} \right\rfloor = \left\lfloor \frac{180 - 12.6 - 35.0 - 55.0}{25.0} \right\rfloor = \left\lfloor \frac{77.4}{25.0} \right\rfloor = \mathbf{3\text{ 帧}}$$

**为什么这“盲发 3 帧”刚好够用且缺一不可？**
因为无源 GPD 根本没电做 CSMA 侦听也收不到 ACK，单发 1 帧若恰好撞上一包 Wi-Fi 信标（设繁忙家庭环境单帧盲发冲突丢包率 $p_{\text{loss}} = 12\%$），用户按十次开关就有一次灯不亮，体验完全不可接受；而在几毫秒内错峰**连续盲射 3 帧完全相同的 GPDF**，三帧全军覆没的复合丢包率瞬间从 $12\%$ 暴降至 $0.12^3 = \mathbf{0.17\%}$（单次按压可靠率达 **$99.83\%$**），恰好把 $180\ \mu\text{J}$ 物理预算榨干到最后一滴！

---

## 3. `GPD → Proxy (GPP) → Sink (GPS)` 代理翻译架构（保留端点 `242`）

无源开关发出的 1 跳极简 `GPDF` 不是标准 Zigbee 路由帧，它怎样跨过三层楼去控制远端的灯或上报给网关？Zigbee 3.0 做了一个极其硬核的生态强制规定：**世界上每一台通过 Zigbee 3.0 认证的常电路由设备（`ZR` 灯泡、插座、网关），出厂固件必须在保留端点 `Endpoint 242 (0xF2)` 上强制内置基础绿色电力代理（Basic Green Power Proxy, `GPPB`，Cluster `0x0021`）！**

```mermaid
sequenceDiagram
    participant GPD as 无电池动能开关 (GPD)<br/>(仅 180 μJ，单向盲射 3 帧)
    participant P1 as 近端筒灯 1 (ZR + GP Proxy)<br/>Endpoint 242 (RSSI = -48 dBm)
    participant P2 as 隔壁插座 2 (ZR + GP Proxy)<br/>Endpoint 242 (RSSI = -75 dBm)
    participant Sink as 目标主灯 / 网关 (GP Sink)<br/>存有配对翻译表

    GPD-->>P1: 1-hop 广播极简 GPDF (帧 #1/#2/#3, SrcID=0x018A2209, Counter=105, Cmd=0x22)
    GPD-->>P2: (同时被隔壁插座收到)
    Note over P1,P2: 1. 去重与防重放: 校验 Counter=105 > 历史值 104 且 AES-128 MIC 合法 (后两帧重复包直接丢弃!)
    Note over P1: 2. 按接收信号质量计算防风暴转发延迟:<br/>信号越强延迟越短! P1 仅等 ~8 ms，P2 需等 ~32 ms
    P1->>Sink: 封装为标准 Zigbee ZCL GP Notification 命令 (走多跳 Mesh / 群播送达 Sink)
    Note over P2: 若走广播/别名组播模式，P2 听到 P1 已替该 GPD 转发过，直接取消自身发送省空口!
    Note over Sink: 3. 查 GP Translation Table:<br/>将 [SrcID=0x018A2209, Cmd=0x22] 翻译为本地标准 ZCL OnOff::Toggle (0x0006) ──▶ 灯亮!
```

这套“无源终端极度偷懒、常电网格集体兜底”的设计有两处工程巧思：
- **所有常电灯自动化身无源信号放大器**：哪怕无源开关装在离网关隔了三堵墙的浴室门口，只要浴室吊顶上有一盏任意品牌的合规 Zigbee 3.0 智能灯（内置 `GPPB`），这盏灯在 `Endpoint 242` 收到那 $0.96\text{ ms}$ 的微弱 GPDF 后，立刻校验防重放计数并将其包装成标准加密多跳 Zigbee 报文可靠接力送到全屋任何角落；
- **LQI 加权退避防风暴**：当客厅吊顶有 15 盏灯同时听到了这一下按键时，各 `Proxy` 根据自己收到的 `RSSI/LQI` 计算退避延迟（信号最强的最近灯最先发出 `GP Notification`，周围其余灯在广播监听模式下听到同序号通知已发出便自动闭嘴抑制重复包）。

---

## 4. 现场配对（Commissioning）与三大失效边界

1. **单向无源开关无法接收网络下发的信道号——网关切信道即全体失联！**
    这是单向（Unidirectional）自发电开关最大的运维死穴！因为开关彻底没有接收电路（或按一下的电根本不够扫 16 个信道收回复），它的工作信道是在安装时靠用户特定按键序列（如“在信道 11、15、20、25 上轮流盲发配对帧，哪次看到头顶灯闪烁就按停锁定在该固定信道”）机械/固化锁死的！**一旦日后网关因为躲避 Wi-Fi 干扰自动把全网从信道 15 切到了信道 25，全屋所有的单向自发电无电池开关将瞬间 100% 永久脱网失灵，必须人工逐一把所有墙贴抠下来重做物理配对！**（高端双向能量采集模块靠增加更大发电行程在配对瞬间攒出 $\sim 450\ \mu\text{J}$ 开一次极短接收窗 `rxAfterTx` 听网关下发信道与密钥，但仍无法被动跟随日后的后台静默切信道。因此**凡含无源开关的网络，严禁开启网关自动动态跳信道功能**！）
2. **第三方老旧非标路由器阉割 `Endpoint 242` 导致局部盲区**：虽然 Zigbee 3.0 认证强制要求所有 `ZR` 支持 `GPPB`，但现网混入的部分早期 `ZHA 1.2` 老插座或未过认证的廉价白牌灯固件裁剪掉了 `Endpoint 242` 代码。如果无源开关周围一跳范围内恰好只有这类“假 3.0 路由”，开关按烂了也没人替它翻译转发。
3. **玩具式反复空按导致安全计数器跨度超窗或机械疲劳**：虽然 32-bit `Security Frame Counter` 上限达 42 亿次（远超机械微动发电机约 $10\text{ 万}\sim 20\text{ 万次}$ 的弹簧疲劳寿命），但如果小孩把尚未装进房间（不在任何 Proxy 覆盖范围内）的已配对开关连续空按几千次，再拿回房间按时，必须确保 `Sink` 侧未设置过窄的计数器跳跃拒绝窗口（规范接受严格大于历史值的任意正向递增 32-bit 计数并重新校验 MIC）。

---

## 参考文献

[1] Connectivity Standards Alliance (CSA), *Zigbee Green Power Specification Version 1.1.2*, Document 14-0563-19 (GPDF Frame Format, Security Levels, Basic Green Power Proxy `GPPB` & Sink `GPSB` on Endpoint `242`), 2021–2023.  
[2] Silicon Labs, *UG103.15: Silicon Labs Green Power Fundamentals & AN1323: Configuring Green Power Devices in EmberZNet PRO*, Technical Documentation, 2023.  
[3] ZF Friedrichshafen / EnOcean GmbH, *Electrodynamic Energy Harvesting Switch Modules (ECO 200 / AFI Series) Mechanical-to-Electrical Energy Output Datasheets*, Component Specifications, 2020–2023.
