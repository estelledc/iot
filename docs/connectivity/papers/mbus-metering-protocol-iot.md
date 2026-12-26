---
schema_version: '1.0'
id: mbus-metering-protocol-iot
title: M-Bus抄表协议在IoT智能计量中的应用
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - dlms-cosem-smart-meter-protocol
tags:
  - M-Bus
  - EN-13757
  - 智能计量
  - wM-Bus
  - 抄表
  - 总线供电
  - 物联网网关
---
# M-Bus抄表协议在IoT智能计量中的应用

给一栋 30 层住宅楼里的 $240$ 只热量表、水表和燃气表做集中远传抄表时，如果沿用工业控制最常用的 **RS-485（Modbus RTU）** 总线，施工队立刻会撞上三堵硬墙：① 每只水表都必须额外拉两根电源线或每隔几年上门换电池；② RS-485 强制要求“手拉手菊花链拓扑”且必须严格区分 A/B 极性，只要楼道里有一户装修工人接反了正负极，整栋楼总线当场瘫痪；③ 强弱电井里的树形/星形分支线缆在 RS-485 高频差分信号下会产生严重反射畸变。

**M-Bus（Meter-Bus，欧洲智能计量强制标准 EN 13757-1..7）** 专为公用事业表计远程抄读而生：它用**区区两根无极性普通双绞线**同时完成**远距离直流总线供电 + 半双工双向数字通信**，允许任意星形/树形/总线混合接线、任意正负极反接自动整流容错，单台主机最多可挂载 $250$ 只标准负载从表；其无线扩展版本 **Wireless M-Bus（wM-Bus，EN 13757-4）** 则是欧洲 $868/169\text{ MHz}$ 水热气表无线抄表的绝对主力。

---

## 1. 物理层绝技：非对称“电压下行 + 电流上行”调制机制

为什么 M-Bus 可以做到两根线既供电又抗线阻压降、还能随便星形分叉？奥秘在于 **EN 13757-2** 规定的**极度不对称主从物理调制**：

```text
【主机 Master → 从表 Slave 下行】: 高电平电压调制 (Mark = 36 V, Space = 24 V，压差 ΔV = 12 V!)
   总线电压 V_bus
     36 V ──┐       ┌───┐       ┌─────────  (逻辑 '1' Mark: 正常给全楼表计供电!)
     24 V   └───────┘   └───────┘           (逻辑 '0' Space: 电压骤降 12V，但仍高达 24V 绝不掉电!)

【从表 Slave → 主机 Master 上行】: 电流调制 (Mark = 静默基流 1.5 mA, Space = 额外拉取 +11~20 mA 脉冲!)
   总线电流 I_bus
   I_0+15mA         ┌───┐       ┌───┐       (逻辑 '0' Space: 从表内部恒流源额外吸取 11~20 mA!)
   I_0 (静态) ──────┘   └───────┘   └─────  (逻辑 '1' Mark: 仅维持 1 Unit Load ≤ 1.5 mA 静态电流!)
```

看懂这套物理设计的精妙之处：
1. **无极性接反免疫**：每只从表前端内置一颗低成本**全波桥式整流器（Diode Bridge）**，不管施工员把两根线正接还是反接，进到从表内部永远是正电压，且电流调制只看绝对流向大小、不看极性！
2. **极低波特率免疫星形分支反射**：典型波特率仅为 **$300 / 2400 / 9600\text{ bps}$**（$2400\text{ bps}$ 比特宽度达 $416\,\mu\text{s}$，对应波长几十公里！），百米级星形分支线的阻抗反射在微秒内早已衰减完毕，无需像 RS-485 那样焊 $120\,\Omega$ 终端匹配电阻。
3. **电流环天然抗长线缆压降**：从表回传数据靠电流阶跃（$+11\sim 20\text{ mA}$），根据基尔霍夫电流定律，无论线缆长达 $1\text{ km}$ 还是 $3\text{ km}$、中间接头氧化电阻有多大，串联回路里流回主机采样电阻的电流增量一毫安都不会少！

---

## 2. 链路层帧格式（IEC 60870-5-2）与总线压降不跳步手算算例

M-Bus 链路层（EN 13757-2/3）借用电力远动标准 **IEC 60870-5-2（FT 1.2 帧格式）**，所有字节采用偶校验（11 bits/Byte：1 起始 + 8 数据 + 1 偶校验 + 1 停止），长帧（Long Frame，用于传输多字段表计读数如累计热量、瞬时流量、进回水温度与状态码）结构如下：

```text
M-Bus 长帧 (Long Frame) 字节布局:
┌──────┬──────┬──────┬──────┬──────┬──────┬──────┬───────────────────┬──────┬──────┐
│ 0x68 │  L   │  L   │ 0x68 │  C   │  A   │  CI  │  User Data (DIF/  │  CS  │ 0x16 │
│ 起始 │ 长度 │ 重复 │ 起始 │ 控制 │ 地址 │ 控制 │  VIF + 计量读数)   │ 校验 │ 结束 │
└──────┴──────┴──────┴──────┴──────┴──────┴──────┴───────────────────┴──────┴──────┘
  注: 主地址 A 为 1 字节 (1~250)；若单网超 250 只或免人工设地址，用 A=0xFD 启用 8 字节全球唯一 Secondary Address 二级寻址树搜索!
```

### 手算算例：200 只热量表在 $1000\text{ m}$ 双绞线上的线阻压降与端电压极限校验

**工程场景**：某小区供热站部署 $N = 200$ 只标准 $1\text{ UL}$（每只最大静态电流 $I_{\text{UL}} = 1.5\text{ mA}$）M-Bus 热量表，主机输出标称 Mark 电压 $V_{\text{mark}} = 36.0\text{ V}$、Space 电压 $V_{\text{space}} = 24.0\text{ V}$。采用常见 $2 \times 0.75\,\text{mm}^2$ 铜芯双绞线（铜电阻率 $\rho = 0.0175\,\Omega\cdot\text{mm}^2/\text{m}$，单芯单位电阻 $\frac{0.0175}{0.75} = 0.0233\,\Omega/\text{m}$，**双芯往返回路电阻 $R_{\text{loop}} = 0.0467\,\Omega/\text{m}$**），最远末端距离主机 $L = 1,000\text{ m}$（总往返线阻 $R_{\text{total}} = 46.7\,\Omega$）。假设 $200$ 只表均匀分布在线路沿线（等效集中负载位于中点 $L/2$，等效压降系数为 $0.5$）。

1. **静态总工作电流与发 `Space` 脉冲时的峰值电流**：
   - 全线静态电流：$I_{\text{static}} = 200 \times 1.5\text{ mA} = \mathbf{300\text{ mA}}$；
   - 末端某只表回传逻辑 `0`（额外拉取 $15\text{ mA}$ 脉冲电流）时，总回路电流：$I_{\text{peak}} = 300 + 15 = \mathbf{315\text{ mA}}$。
2. **核算最远端表计在主机发 Space（$24.0\text{ V}$）瞬间的最低端电压 $V_{\text{end,min}}$**：
   - 均匀分布的 $300\text{ mA}$ 静态电流在 $1000\text{ m}$ 线上产生的累积压降：$\Delta V_{\text{static}} = 0.5 \times 0.300\text{ A} \times 46.7\,\Omega = \mathbf{7.01\text{ V}}$；
   - 末端表自身额外 $15\text{ mA}$ 经全长 $1000\text{ m}$ 产生的附加压降：$\Delta V_{\text{sig}} = 0.015\text{ A} \times 46.7\,\Omega = \mathbf{0.70\text{ V}}$；
   - 最远端表计接口处最低电压：$V_{\text{end,min}} = V_{\text{space}} - \Delta V_{\text{static}} - \Delta V_{\text{sig}} = 24.0 - 7.01 - 0.70 = \mathbf{16.29\text{ V}}$！
3. **对照 EN 13757-2 强制最低工作电压红线（$V_{\min} = 12.0\text{ V}$）**：
   $16.29\text{ V} > 12.0\text{ V}$（留有 $4.29\text{ V}$ 稳健余量，通信与供电完全正常！）。但如果施工方贪便宜把线径缩水成 $0.2\,\text{mm}^2$ 细网线（$R_{\text{total}} = 175\,\Omega$），仅静态压降就高达 $0.5 \times 0.3 \times 175 = \mathbf{26.25\text{ V}}$，末端电压直接跌成 $0\text{ V}$，后半段表计全部欠压死机！

---

## 3. 无线演进（Wireless M-Bus）与真实失效边界

1. **wM-Bus（EN 13757-4）三模式与现代 LPWAN 衔接**：
   对于老旧小区无法穿管布线的水气表，**wM-Bus** 将 M-Bus 应用层数据帧直接映射到免授权 $868\text{ MHz}$ 或 $169\text{ MHz}$ FSK 无线空口：核心模式包括 **T1/T2（频繁发送模式，表计每几秒短帧广播供抄表车路过飞抄）**、**C1/C2（紧凑高速 $100\text{ kbps}$ 省电模式，单帧仅 $2\sim 4\text{ ms}$）** 与 **$169\text{ MHz}$ N 模式（深地下室穿透）**。现代智慧水务主流架构是在楼栋弱电井装一台 **M-Bus / wM-Bus 转 NB-IoT / LoRaWAN 边缘汇聚网关**，把存量表计无缝接入云端物联网平台。
2. **总线上“单只故障表短路拖死整条母线”的物理风险**：
   由于 250 只表并联在同一对 $36\text{ V}$ 直流母线上，只要有一户地下室水表进水短路，整条母线电压会被瞬间拉垮触发主机过流保护断电，导致全部 250 只表失联。大型楼宇工程**必须在每层/每单元干线入口加装 M-Bus 短路隔离中继器（Short-Circuit Isolator）**，实现故障支路毫秒级自动切断。
3. **无加密明文裸奔与 AES-128 安全模式升级**：
   老式有线 M-Bus 帧全明文传输，而 wM-Bus 空中广播极易被路边几十美元的 RTL-SDR 软件无线电截获（暴露住户全天用水/在家作息隐私！）。欧洲 **OMS（Open Metering System v4.x）** 已强制要求 wM-Bus 启用 **Security Mode 5 / Mode 7（AES-128 CBC/CTR 加密 + CMAC 认证）**，严禁新建无线计量网明文广播。

## 参考文献

[1] CEN, *Communication systems for meters — Part 2: Wired M-Bus communication*, European Standard EN 13757-2:2018.
[2] CEN, *Communication systems for meters — Part 3: Application protocols* and *Part 4: Wireless M-Bus communication*, EN 13757-3/4:2019.
[3] Open Metering System (OMS) Group, *OMS Specification Volume 2: Primary Communication*, Issue 4.4.2, 2022.
[4] Texas Instruments, *TSS721A Meter-Bus Transceiver Datasheet & Application Note*, SLAS138, 2016.
[5] M-Bus User Group, *The M-Bus: A Documentation*, Version 4.8, University of Paderborn.
