---
schema_version: '1.0'
id: knx-smart-building-protocol
title: KNX智能建筑协议在IoT中的定位
layer: 2
content_type: comparison
difficulty: beginner
reading_time: 18
prerequisites:
  - bacnet-building-automation-iot
tags:
  - KNX
  - 楼宇自动化
  - 组地址
  - ETS
  - KNXnet/IP
  - HVAC
  - 智能建筑
---
# KNX智能建筑协议在IoT中的定位

在一栋拥有 3000 盏调光筒灯、800 幅电动遮阳百叶帘与 400 台风机盘管（FCU）的甲级写字楼或机场航站楼中，建筑电气寿命长达 20 至 30 年。若沿用传统强电点对点拉线（每只墙壁面板开关必须与配电箱内的灯具回路硬连一根 $220\,\text{V}$ 火线），一旦租户重新划分办公隔断或想把“单灯开关”改成“下班一键全关 + 联动关窗帘调高空调设定温度”，就必须砸墙重穿强电管线；而若照搬消费级智能家居常用的无线 Zigbee/BLE Mesh，钢筋混凝土防火分区隔墙不仅严重阻断 $2.4\,\text{GHz}$ 信号，几千只无线面板每两年一次的纽扣电池更换风暴以及云厂商停服风险更是商业物业不可承受的运维灾难。

作为全球唯一同时获批为国际标准（**ISO/IEC 14543-3**）、欧洲标准（**EN 50090**）与中国国家标准（**GB/T 20965**）的开放式住宅与楼宇控制标准，**KNX** [1][2] 采用**无中心控制器的全分布式双绞线同缆供电总线（KNX TP1）+ 物理地址与组地址（Group Address）彻底解耦 + KNXnet/IP 主干路由**架构：所有强电执行器集中装在配电箱导轨上，墙面面板只穿一根细双绞安全特低电压（SELV）绿皮总线——**即使整栋楼的服务器、网关与外网全部断电瘫痪，本地任意面板开关照样毫秒级可靠控灯，单台设备损坏绝不牵连全网**。

---

## 1 KNX TP1 物理层无损位仲裁与报文帧字节拆解

### 1.1 TP1 双绞线供电解耦波形与 CSMA/CA 零冲突逐位仲裁物理机理

最核心的物理介质 **KNX TP1（Twisted Pair 1，ISO/IEC 14543-3-2）** 使用一对屏蔽双绞线（标准绿色护套 `YCYM 2×2×0.8 mm`）同时传输 **$29\text{--}30\,\text{V}$ DC 安全特低电压供电** 与 **$9600\,\text{bps}$**（单比特周期 $T_{\text{bit}} = \frac{1}{9600} = \mathbf{104.17\,\mu\text{s}}$）对称基带信号 [1][2]：
- **专用总线扼流电源（KNX Bus Power Supply + Choke）**：不同于普通开关电源（极低内阻会直接把交流信号短路掉！），KNX 电源输出端串联了专用储能扼流电感网络，使其对直流负载提供稳压电流，同时在 $10\,\text{kHz}$ 脉冲频段呈现高交流阻抗，并负责在每个逻辑 `'0'` 脉冲后释放反向磁能完成总线电平均衡恢复。
- **反逻辑显性脉冲编码与零直流偏置**：
    - **逻辑 `'1'`（隐性态 Recessive）**：收发器不吸流，总线上交流差分电压为 **$0\,\text{V}$**（仅维持约 $29\,\text{V}$ 直流基准），发送 `'1'` 几乎**零额外功耗**；
    - **逻辑 `'0'`（显性态 Dominant）**：收发器在前 **$35\,\mu\text{s}$（$\approx \frac{1}{3}\,T_{\text{bit}}$）** 主动拉低总线产生 $-5\text{--}-9\,\text{V}$ 负向电流脉冲，随后在后 **$69\,\mu\text{s}$** 释放，由电源扼流圈产生等面积的正向过冲（$+5\text{--}+9\,\text{V}$）使单比特积分交流均值为严格 $0\,\text{V}$，彻底消除长线变压器磁饱和与电化学腐蚀！

```text
KNX TP1 单比特波形 (T_bit = 104.17 us @ 9600 bps) 与 CSMA/CA 零破坏逐位仲裁：

V_bus
 +35V |         /\  (扼流圈自动磁复位均衡过冲, 69 us)
 +29V |--------/  \----------------====================---------------- (直流供电基线 29V)
 +22V |  \____/ (显性拉低 35 us)      (隐性静默 104.17 us)
      |<-- 35us -->|<--- 69.17us --->|<--------- 104.17 us --------->|
      |<======= Logic '0' =========>|<========= Logic '1' ==========>|

为什么两只开关同时按下绝不会撞坏报文？（类似 CAN 总线的线与非破坏性仲裁）：
  若面板 A (高优先级/小地址, 发 '0') 与面板 B (低优先级/大地址, 发 '1') 在总线空闲 50*T_bit 后同一微秒起发:
  -> 在首个差异比特位，A 拉低总线呈显性 '0'，B 发隐性 '1' 的同时实时回读总线电平；
  -> B 发现“我发的是 '1'，总线上却出现了 '0'”，当场静默退避等待下轮！
  -> 面板 A 毫发无损地一气呵成发完当前帧，信道冲突浪费时间为严格的 0 ms！
```

### 1.2 KNX TP1 标准数据帧（`L_Data`）与群组叠加应答字节解剖

TP1 每个字节采用 **11 bits 偶校验串口字符 + 2 bits 字符间空闲间隔 = 13 bit-times/Byte**（即单字节固定耗时 $13 \times 104.17\,\mu\text{s} = \mathbf{1.3542\,\text{ms}}$）。一条标准群组控制报文（如一键开关灯 `DPT 1.001`，总长仅 **9 Bytes**）的字节级解剖如下 [1]：

```text
|<- 50 T_bit 空闲 ->|<======================= KNX TP1 标准帧 (9 ~ 23 Bytes) =======================>|<- 15 T_bit ->|<- 11 T_bit ->|
+-------------------+------+-----------+-----------+-------------+-----------+----------+----------+--------------+--------------+
| Bus Free Wait     | Ctrl | Src Addr  | Dest Addr | AT+HC+Len   | TPCI/APCI | Data/DPT | Checksum | ACK TurnWait | LL-ACK (1 B) |
| (5.21 ms 优先级窗) | (1B) |   (2 B)   |   (2 B)   |    (1 B)    |  (2 B)*   | (0~14 B) |  (1 B)   |  (1.56 ms)   | 0xCC = ACK   |
+-------------------+------+-----------+-----------+-------------+-----------+----------+----------+--------------+--------------+
                      |      |           |           |             |                      |                         0x0C = NAK
                      |      |           |           |             |                      +-> 纵向逐字节奇校验取反    0xC0 = BUSY
                      |      |           |           |             +-> GroupValue_Write (0x0080): <=6 bit 短数据直接嵌在低6位!
                      |      |           |           +-> Bit7=1(组地址) | Bit6..4=HopCount(默认6) | Bit3..0=额外Data字节数
                      |      |           +-> 三级逻辑组地址 [5b 主组 / 3b 中组 / 8b 子组], 如 1/1/10 = "二层会议室全部筒灯"
                      |      +-> 唯一物理地址 [4b Area . 4b Line . 8b Device], 如 1.2.15 (仅用于 ETS 下载配置与定位故障硬件!)
                      +-> 优先级与重传标志 (System / Alarm / High / Low; 优先帧仅需等 50 T_bit, 重传/低优等 53 T_bit)
```

- **物理地址 vs 组地址（Group Address）硬解耦**：运行期墙面开关根本不知道也无需关心配电箱里继电器的物理地址 `1.2.40`，它只往逻辑组地址 `1/1/10` 广播一条 `GroupValue_Write (1)`；总线上凡是在 **ETS（Engineering Tool Software）** 工程表中订阅了 `1/1/10` 的 20 路调光执行器在同一毫秒收到动作，并在 `15 T_bit` 后**同步在总线上叠加发出同一个 `0xCC` 确认字节**（只要有任意 1 台订阅者因校验失败回发含更多显性 `'0'` 的 `0x0C NAK`，其显性脉冲就会覆盖 `0xCC` 的隐性位，通知发送方立即自动重传最多 3 次！）。
- **标准化数据点类型（Datapoint Types, DPT）**：KNX 在应用层严格钉死了物理量二进制编码（如 `DPT 1.001` 1 位开关、`DPT 5.001` $0\text{--}100\%$ 无符号百分比、`DPT 9.001` 16 位浮点摄氏温度 $\text{Val} = 0.01 M \cdot 2^E$），确保西门子的温控面板直控施耐德或 ABB 的阀门执行器时**零字节序或量纲歧义**。

---

## 2 核心电气与容量公式 + 支线压降与晨间场景风暴手算账本

### 2.1 TP1 支线供电压降限制与单线吞吐容量边界

设计一条 KNX TP1 支线（Line Segment，标准上限挂接 **64 台设备**，通过线路放大器最多扩至 256 台）必须遵守两条硬公式 [1][2]：
1. **总线最低端电压方程**：标准 KNX 电源额定输出 $V_{\text{PSU}} = 29.0\,\text{V}\text{--}30.0\,\text{V}$（常用 $640\,\text{mA}$ 规格），规定线上**任何一台设备端子处的最低直流电压必须 $V_{\text{dev,min}} \ge 21.0\,\text{V}$**（即电源内阻与电缆总允许压降 $\Delta V_{\max} \le 8.0\,\text{V}$），且电源到最远单台设备的电缆长度 **$L_{\text{PSU-dev}} \le 350\,\text{m}$**、任意两台通信设备间电缆长度 **$L_{\text{dev-dev}} \le 700\,\text{m}$**（控制传播延迟 $< 4.5\,\mu\text{s} \ll 35\,\mu\text{s}$ 显性脉宽，保证位仲裁与叠加 `LL-ACK` 相位严格对齐！）、单段总缆长 **$\sum L \le 1000\,\text{m}$**。
2. **单帧总线占用时长 $T_{\text{frame}}$**（含帧前等待、$N_{\text{B}}$ 字节报文、应答间隙与 1 字节 `LL-ACK`）：

    $$
    T_{\text{frame}}(N_{\text{B}}) = \left(50 + 13 \cdot N_{\text{B}} + 15 + 11\right) \times T_{\text{bit}} = (76 + 13 N_{\text{B}}) \times 104.167\,\mu\text{s}
    $$

### 2.2 不跳步手算算例：64 节点 $350\,\text{m}$ 末端压降校核与“单播轮询 vs 组地址多播”延迟天壤之别

某办公楼单层部署 1 条满编 **64 台设备** 的 KNX TP1 支线（每台设备按标准总线耦合器最大静态吸流 $I_u = 10\,\text{mA}$ 计，总电流 $I_{\text{tot}} = 640\,\text{mA}$），采用标准 `YCYM 2×2×0.8 mm` 电缆（直径 $0.8\,\text{mm}$ 实心铜芯截面积 $0.503\,\text{mm}^2$，单芯直流电阻 $r_w = 36.0\,\Omega/\text{km}$，双线回路电阻 **$R_{\text{loop,km}} = 72.0\,\Omega/\text{km}$**）。

1. **核算极端集中末端负载（64 台执行器全部集中在距 $29.0\,\text{V}$ 电源 $L = 350\,\text{m}$ 的末端弱电井内）**：
    - $350\,\text{m}$ 回路总铜阻：$R_{\text{line}} = 72.0\,\Omega/\text{km} \times 0.35\,\text{km} = \mathbf{25.20\,\Omega}$；
    - 若 64 台设备全挤在 $350\,\text{m}$ 最末端：$\Delta V = 0.64\,\text{A} \times 25.20\,\Omega = \mathbf{16.13\,\text{V}} \implies V_{\text{end}} = 29.0 - 16.13 = \mathbf{12.87\,\text{V}} < 21.0\,\text{V}$（**严重欠压瘫痪！**）；
    - 若按规范将 **总线电源居中放置在走廊中段**（左右两翼各长 $350\,\text{m}$、各均匀分布 32 台设备，单翼总流 $320\,\text{mA}$，均匀分布负载等效压降为末端集中负载的一半）：

        $$
        \Delta V_{\text{wing}} = \frac{1}{2} \times 0.32\,\text{A} \times 25.20\,\Omega = \mathbf{4.03\,\text{V}} \implies V_{\text{end}} = 29.0 - 4.03 - 1.0\text{ (扼流圈压降)} = \mathbf{23.97\,\text{V}} \ge 21.0\,\text{V}\ (\text{稳过！})
        $$

        这就是为什么大型配电柜内集中安装数十台导轨式继电器时，必须将 KNX 电源直接装在该配电柜内，绝不能从 $350\,\text{m}$ 外拉一根细线供整柜满载！

2. **核算“早上 9:00 上班模式同时开启全层 60 路灯光与窗帘”的响应延迟账本**：
    - 单条 1-bit 开关报文（$N_{\text{B}} = 9\,\text{Bytes}$，数据直接嵌在 APCI 低 6 位，无额外字节）总物理耗时：

        $$
        T_{\text{frame}}(9) = (76 + 13 \times 9) \times 104.167\,\mu\text{s} = 193 \times 104.167\,\mu\text{s} = \mathbf{20.10\,\text{ms}}
        $$

        （若是 2-Byte 温度/调光浮点报文 $N_{\text{B}} = 11\,\text{B}$，耗时 $219 \times 104.167\,\mu\text{s} = \mathbf{22.81\,\text{ms}}$。可见 $9600\,\text{bps}$ 支线理论极限吞吐仅约 **$45\text{--}49\,\text{帧/秒}$**，工程设计红线要求稳态总线负载率 **$\le 30\%\text{--}50\%$（即 $\le 15\text{--}22\,\text{帧/秒}$）**！）
    - **正确做法（KNX 组地址多播）**：60 路继电器通道共同订阅“晨间上班场景组地址 `0/0/1`”（各自在本地 Flash 预设该场景对应的目标亮度与百叶角度）。IoT 网关只需往总线上发 **1 帧** 场景号报文，耗时仅 **$20.1\,\text{ms}$**，全层 60 盏灯整齐划一瞬间齐亮！
    - **错误反例（云端 Home Assistant / Node-RED 逐通道循环发 60 条独立组地址命令 + 每路执行器立刻回传状态反馈帧共 120 帧）**：

        $$
        T_{\text{storm}} = 120 \times 20.10\,\text{ms} = \mathbf{2\,412\,\text{ms}} = \mathbf{2.41\,\text{秒}}
        $$

        整层灯光像多米诺骨牌一样慢吞吞亮起长达 $2.4$ 秒，期间墙壁开关按键还会因缓冲区溢出丢失事件！

---

## 3 楼宇与家居自控主流协议硬指标横向对比

在现代智能建筑架构中，通常采用 **“房间末端层 KNX TP1（照明/遮阳/温控面板）+ 区域主干层 KNXnet/IP（千兆以太网）+ 冷热源机房层 [BACnet/IP](bacnet-building-automation-iot.md)（冷水机组/新风空调箱 AHU）”** 的黄金分工组合 [3]：

| 对比维度 | KNX TP1 / KNXnet/IP (ISO/IEC 14543-3) | KNX IoT Point API (3rd Party / Thread) | BACnet MS/TP & BACnet/IP (ISO 16484-5) | Matter over Thread (IEEE 802.15.4) |
| :--- | :--- | :--- | :--- | :--- |
| **主导物理介质与速率** | 1 对 SELV 双绞线 **$9.6\,\text{kbps}$**（同缆供电）+ 千兆 IP 主干 | IPv6 / Thread ($250\,\text{kbps}$) / Wi-Fi | RS-485 ($9.6\text{--}115.2\,\text{kbps}$) / 以太网 IP | $2.4\,\text{GHz}$ 802.15.4 Mesh ($250\,\text{kbps}$) |
| **控制拓扑与单点容错** | **无主站全分布式对等总线（断服务器照常开关灯）** | IPv6 原生点对点 CoAP + OSCORE | 控制器 DDC 为主，偏向冷站与机电设备对象 | 依赖边界路由器（Border Router）与织网 |
| **跨厂商工程配置工具** | **全球唯一统一官方软件 ETS**（500+ 厂商通用 `.knxproj`） | ETS 6 直接混合编排 TP1 与 IPv6 节点 | 各厂商自研 DDC 编程软件 + EDE 点表导入 | 手机 App 扫码配网（适合单户家庭，难管万点大楼） |
| **原生安全机制** | **KNX Data Secure**（端到端 AES-128-CCM）+ **KNX IP Secure** | **CoAP over DTLS / OSCORE (AES-CCM)** | BACnet/SC（TLS 1.3 + WebSocket 集中星型） | PASE/CASE 椭圆曲线证书 + AES-128-CCM |
| **典型生命周期与主战场** | **20–30 年**；公建、酒店、医院、高端住宅房间群控 | 既有 KNX 楼宇免拉线扩展无线传感与云集成 | **15–25 年**；大型中央空调冷站、楼宇 BA 主站 | 消费级零售智能家居单品生态 |

---

## 4 真实失效边界与工程踩坑点

1. **线路耦合器（Line Coupler）误开“全放行模式”引发跨区广播雪崩**：一栋大楼用以太网 `KNXnet/IP Router` 连接 30 条 `9600 bps` 的 TP1 支线。每台 `KNXnet/IP Router` 内部都有一张由 ETS 自动编译下载的 **组地址过滤表（Filter Table）**，默认严格拦截仅属于本楼层内部的灯光与温湿度周期报文。如果调试员图省事在 ETS 中把耦合器设成 **`Route all Group Telegrams`（不过滤全透传）**，全楼 30 个楼层每秒总共产生的 300 条温湿度/电表周期广播会被同时灌进每一条最大容量仅 $45\,\text{帧/秒}$ 的 TP1 铜线，导致全楼总线 100% 拥塞瘫痪！
2. **传统无加密 KNXnet/IP 端口裸露公网与墙外面板物理撬线风险**：
    - 早期 `KNXnet/IP Tunneling / Routing`（默认 **UDP 端口 `3671`**）完全无身份认证，互联网扫描器（Shodan）历史上曾扫出上万台被物业直接做端口映射暴露在公网的楼宇网关，任何人发一条 UDP 包就能关停整栋大楼照明；对外远程运维必须启用 **KNX IP Secure（ISO 22510，AES-128 加密会话）** 或严格收敛在零信任 VPN 内；
    - 室外花园或公共门厅外的刷卡器/感应器若直接引出室内同一根 TP1 绿线，入侵者撬开面板短接总线可瘫痪整条支线供电，或插上 USB 接口伪造开锁组地址——室外防区必须通过**线路耦合器电气隔离**并对门禁回路启用 **KNX Data Secure** 端到端加密签名（仅增加 $6\text{--}8\,\text{Bytes}$ 安全头与 48-bit 防重放序列号）。
3. **ETS `.knxproj` 工程源文件丢失导致“死楼”无法扩改**：KNX 设备的组地址绑定表是经 ETS 编译成二进制映像直接刷入各执行器芯片 EEPROM 的，**不支持从现场总线完整反编译还原出带房间命名与注释的原始工程拓扑**。业主验收交付时，必须将最新版本的 `.knxproj` 工程文件、设备主密码（BDA Key / Tool Key）与 KNX Data Secure 证书清单作为核心数字资产强制归档！

---

## 参考文献

1. ISO / IEC, *Information technology — Home electronic system (HES) architecture — Part 3-1: Communication layers — Application layer for network based control of HES Class 1 (ISO/IEC 14543-3-1) & Part 3-2: Medium specification — Twisted pair TP1 (ISO/IEC 14543-3-2)*, International Organization for Standardization, 2006 / 2016.
2. KNX Association, *KNX System Specifications — Volume 3: System Specifications (Part 2/2: Communication Medium TP1, Part 3/2: Data Link Layer, Part 3/7: Interworking Datapoint Types, Part 3/8: KNXnet/IP, Part 7: KNX Security)*, Version 3.0, Brussels, Belgium, 2022.
3. H. Merz, T. Hansemann, and C. Hübner, *Building Automation: Communication Systems with EIB/KNX, LON and BACnet*, 2nd ed., Cham, Switzerland: Springer, 2018.
4. ISO, *Open data communication in building automation, controls and building management — Home and building electronic systems — KNXnet/IP secure*, ISO 22510:2019, Nov. 2019.
5. KNX Association, *KNX IoT Point API Specification (3/10/5)*, Version 1.0, 2022.
