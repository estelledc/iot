---
schema_version: '1.0'
id: dlms-cosem-smart-meter-protocol
title: DLMS/COSEM智能电表通信协议标准
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - iot-connectivity-selection-framework
tags:
- DLMS
- COSEM
- OBIS
- 智能电表
- AMI
- IEC 62056
- PLC
---

# DLMS/COSEM智能电表通信协议标准

## 1. 电力/水气集抄的痛点：为什么不能只用 Modbus 读智能电表？

一个城市电网往往挂着数百万块来自十多家不同厂商的电表、水表与燃气表，且底层通信介质五花八门——老小区用电力线载波（G3-PLC / HPLC），新小区用 NB-IoT / 4G，工业配电房用 RS-485 或以太网。如果用传统 Modbus 协议去抄表，立刻会撞上三堵墙：

1. **寄存器地址全靠私有表格**：A 厂商把“正向有功总电能”放在寄存器 `0x0010`，B 厂商放在 `0x1024`，而且单位（Wh 还是 kWh）、小数点缩放比例都不在协议里说明，主站每接入一款新电表就要重写驱动；
2. **缺乏复杂费率与负荷曲线对象**：智能电表不仅要报当前度数，还要支持分时电价（尖/峰/平/谷）、按月冻结账单、15 分钟间隔负荷曲线（Load Profile）、远程拉合闸与窃电事件日志；
3. **无原生端到端加密与防重放**：远程拉闸（断电）指令若被伪造或重放，会引发大面积停电事故。

**DLMS/COSEM（国际标准 IEC 62056 系列）** 将**“表计内部数据长什么样（COSEM 对象模型）”**与**“报文怎么打包、走什么物理通道（DLMS 应用层 + 通信配置）”**彻底解耦，成为全球高级量测体系（AMI）的事实统一标准。

---

## 2. 核心架构：COSEM 接口类、OBIS 编码与通信解耦

DLMS/COSEM 的三层核心抽象如下：

1. **COSEM（Companion Specification for Energy Metering，IEC 62056-6-2）**：用面向对象的方式把电表内部所有功能抽象为标准**接口类（Interface Classes，IC）**，例如：
    - `Class ID = 1`（Data）：静态标量，如表号、固件版本；
    - `Class ID = 3`（Register）：带物理单位与缩放因子的读数（属性 2 是数值 `value`，属性 3 是 `scaler_unit`）；
    - `Class ID = 7`（Profile Generic）：历史曲线/事件记录缓存表；
    - `Class ID = 70`（Disconnect Control）：远程拉合闸继电器控制对象。
2. **OBIS（Object Identification System，IEC 62056-6-1）**：为每个 COSEM 对象分配全球唯一的 **6 字节数字身份证**，格式固定为 `A-B:C.D.E*F`，主站无需看厂商手册，按 OBIS 码即可直接读写任意品牌电表的同类数据。
3. **DLMS（Device Language Message Specification，IEC 62056-5-3）**：定义 `GET`（读）、`SET`（写）、`ACTION`（调用方法，如拉闸）服务与 A-XDR 紧凑二进制编码，且**传输介质无关**——同一套应用层报文可以无缝跑在 RS-485（HDLC）、电力线载波（G3-PLC / 6LoWPAN）、NB-IoT（UDP/IP Wrapper）或光口上。

```text
+-------------------------------------------------------------------+
|  COSEM 数据模型 (Interface Classes + 6字节 OBIS 唯一对象编码)       |
+-------------------------------------------------------------------+
|  DLMS 应用层 (xDLMS: GET / SET / ACTION + AES-GCM-128 安全封装)    |
+--------------------+----------------------+-----------------------+
|  3-Layer HDLC      |  TCP/UDP Wrapper     |  6LoWPAN / IPv6       |
|  (RS-485 / 光口)    |  (NB-IoT / 4G / 以太网)|  (G3-PLC / Wi-SUN)    |
+--------------------+----------------------+-----------------------+
```

---

## 3. OBIS 6 字节编码解剖与抄表算例

### 3.1 OBIS 六段含义（`A-B:C.D.E*F`）

| 字节组 | 物理意义 | 常见取值示例 |
| :--- | :--- | :--- |
| **A** | 能源介质类型 | `0`=通用/抽象对象，`1`=电能，`7`=燃气，`8`=冷水，`9`=热水 |
| **B** | 通信/测量通道号 | `0`=无指定通道，`1..64`=具体通道编号 |
| **C** | 物理量（抽象或电气量） | `1`=正向有功功率/电能，`2`=反向有功，`31`=A 相电流，`32`=A 相电压 |
| **D** | 测量处理方式 | `7`=瞬时值，`8`=累计积分值（总电量），`6`=最大需量 |
| **E** | 费率时段或谐波次数 | `0`=总费率，`1`=费率 1（尖/峰），`2`=费率 2（平/谷） |
| **F** | 历史结算周期 | `255`=当前实时值，`0`=最近一次月冻结值，`1`=上上月冻结值 |

### 3.2 手算算例：解析 `1-0:1.8.0*255` 读数与 A-XDR 响应字节

假设主站通过 NB-IoT（UDP Wrapper，8 字节头）向电表发送 `GET-Request-Normal` 读取正向有功总电能（Class ID = 3，OBIS = `1-0:1.8.0*255`，即十六进制 `01 00 01 08 00 FF`）：

1. **解读 OBIS 码 `1-0:1.8.0*255`**：
    - `A=1`（电能）、`B=0`（默认通道）、`C=1`（正向有功）、`D=8`（累计积分电能）、`E=0`（全部费率总和）、`F=255`（当前值）。
2. **电表返回 Register 对象属性 2（value）与属性 3（scaler_unit）**：
    - 属性 2 返回 32 位无符号整数（A-XDR 类型标签 `0x06`）：`value = 125438`；
    - 属性 3 返回结构体 `scaler = -2`（即乘以 $10^{-2}$），`unit = 30`（IEC 62056-6-2 枚举表 `30` 代表瓦时 $\text{Wh}$）。
3. **计算真实物理电量**：

    $$
    E_{\text{actual}} = \text{value} \times 10^{\text{scaler}}\ \text{Wh} = 125{,}438 \times 10^{-2}\ \text{Wh} = 1254.38\ \text{Wh} = 1.25438\ \text{kWh}
    $$

借助 `scaler_unit` 自描述属性，主站彻底摆脱了“猜小数点位数和单位”的私有协议噩梦。

---

## 4. 安全套件（Security Suites 0/1/2）与 HLS 双向认证

电表部署在用户楼道甚至野外，极易遭受物理窃听与中间人攻击。DLMS/COSEM 规范（Blue Book / Green Book）定义了分级的认证与加密机制：

- **认证等级**：
    - **LLS（低级安全）**：明文口令，仅限本地只读维护，严禁用于远程控制；
    - **HLS-GMAC（高级安全，双向挑战-应答）**：主站与电表互发随机挑战数（StoC / CtoS），双方使用预置认证密钥（AK）计算 AES-GCM-128 认证标签（GMAC）并互相核验，防止伪造主站下发恶意拉闸指令。
- **数据保护（Security Suite 0 / 1 / 2）**：
    - **Suite 0**：AES-GCM-128 认证加密 + AES-128 Key Wrap 密钥更新，适配 8/32 位低算力表计 MCU；
    - **Suite 1 / 2**：引入椭圆曲线数字签名（ECDSA P-256 / P-384）与 ECDH 密钥协商，支持非对称证书体系下的端到端不可否认性。
- **防重放机制**：每条加密报文强制携带 32 位单调递增的**帧计数器（Invocation Counter, IC）**作为 AES-GCM Nonce 的一部分，旧报文被截获重放会被电表直接丢弃。

---

## 5. 失效边界与工程代价

1. **协议栈 ROM/RAM 占用远高于 Modbus**：完整的 DLMS/COSEM（含 HLS-GMAC、分段传输、A-XDR 编解码与多套 Profile 对象）在电表 MCU 上通常需要 $64\text{–}128\text{ KB}$ Flash 与 $16\text{–}32\text{ KB}$ RAM，开发与一致性认证（DLMS User Association CTT 测试工具）门槛显著高于简单串口协议。
2. **AARQ 建链握手在 NB-IoT 下的流量放大**：传统 DLMS 每次读数前需要完成 `AARQ/AARE`（应用关联建立）与 4 次 HLS 握手才能发 `GET`，在 NB-IoT 按字节计费且 PSM 频繁休眠的场景下开销过大。工程实践必须启用 **预建立应用关联（Pre-established Association）** 或 **无连接推送（Push Setup, Class ID 40）**，让电表唤醒后直接加密推送 1 个 UDP 包即回睡。
3. **跨厂商私有扩展仍需联调**：尽管核心电能计量 OBIS 码全球统一，但各国电网（如中国国网、欧洲 ESMIG、印度 IS 15959）在特定事件代码、冻结策略和加密密钥管理系统（KMS）上仍有区域性 Companion Specification，跨国出货前必须针对目标国规范做专项适配。

---

## 6. 参考资料

- IEC 62056-5-3:2023, *Electricity metering data exchange – The DLMS/COSEM suite – Part 5-3: DLMS/COSEM application layer*.
- IEC 62056-6-1:2024, *Part 6-1: Object Identification System (OBIS)*.
- IEC 62056-6-2:2023, *Part 6-2: COSEM interface classes*.
- DLMS User Association, *Blue Book (COSEM Interface Classes and OBIS Object Identification System)* & *Green Book (DLMS/COSEM Architecture and Protocols)*, Ed. 15 / Ed. 11, 2023–2024.
