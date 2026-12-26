---
schema_version: '1.0'
id: nfc-ndef-data-exchange
title: NFC NDEF数据交换格式与标签类型
layer: 2
content_type: tutorial
difficulty: beginner
reading_time: 18
prerequisites:
  - rfid-vs-nfc-vs-barcode
tags:
  - NFC
  - NDEF
  - 标签类型
  - Type 2
  - 配网
  - URI
  - NTAG
---
# NFC NDEF数据交换格式与标签类型

给一台无屏幕、无按键的智能灯泡或工业传感器配网（Provisioning）时，传统方案要求用户先在手机蓝牙列表里从十几个长相雷同的 `Device_A3F2` 中大海捞针，再手动抄写 Wi-Fi SSID 和 16 位复杂密码。引入 **NFC（近场通信，工作于 $13.56\text{ MHz}$ 磁感应近场，距离 $< 4\text{ cm}$）** “碰一碰配网”后，手机一贴近设备外壳，无需点开任何配对界面就能在 $100\text{ ms}$ 内自动读出设备证书、Wi-Fi/BLE 连接凭证甚至唤起专属 App。

让安卓、iOS 手机以及五花八门的工业读卡器无需安装私有驱动就能互相读懂这张芯片里存的到底是一个网址、一段 Wi-Fi 密码还是蓝牙 MAC 地址的通用语言，正是 NFC Forum 标准化的 **NDEF（NFC Data Exchange Format，NFC 数据交换格式）** 与五大标准标签映射规范（Type 1 ~ Type 5）。

---

## 1. NDEF 二进制帧结构逐字节拆解与最小手算编码示例

一条 **NDEF Message** 由一个或多个连续排列的 **NDEF Record（记录）** 组成。每条 Record 的二进制字节布局极其紧凑，首字节是一个 8-bit 状态标志位字节（Flags + TNF），紧随其后是类型长度、载荷长度、可选 ID 长度以及载荷本体：

```text
单条 NDEF Record 精确二进制字节布局 (NFC Forum NDEF Technical Specification v1.0):
 Bit:   7     6     5     4     3     2     1     0
      ┌────┬────┬────┬────┬────┬───────────────────┐
 Byte0│ MB │ ME │ CF │ SR │ IL │     TNF (3-bit)   │  ◄── 标志字节 (Flags + Type Name Format)
      ├────┴────┴────┴────┴────┴───────────────────┤
 Byte1│           TYPE LENGTH (1 Byte)             │  ◄── Type 字段字节数
      ├────────────────────────────────────────────┤
 Byte2│   PAYLOAD LENGTH (SR=1占1B; SR=0占4B大端)  │  ◄── Payload 字段字节数
      ├────────────────────────────────────────────┤
 [opt]│           ID LENGTH (仅 IL=1 时存在, 1B)   │
      ├────────────────────────────────────────────┤
      │           TYPE (长度 = TYPE LENGTH)        │  ◄── 如 0x55 ('U' URI), 0x54 ('T' Text), MIME 字符串
      ├────────────────────────────────────────────┤
      │           PAYLOAD (长度 = PAYLOAD LENGTH)  │  ◄── 真正数据 (URI 前缀压缩码 + 内容 / Wi-Fi 凭证)
      └────────────────────────────────────────────┘
```

各标志位物理含义：
- **`MB` (Message Begin)** 与 **`ME` (Message End)**：标定一条 Message 的首条和尾条 Record（单条 Record 消息两者同为 `1`）；
- **`CF` (Chunk Flag)**：`1` 表示超长载荷被分块拆到下一条 Record；
- **`SR` (Short Record)**：`1` 表示载荷长度 $\le 255\text{ B}$，此时 `PAYLOAD LENGTH` 仅占 $1\text{ Byte}$（省掉 $3\text{ Bytes}$ 宝贵 EEPROM 空间！）；
- **`TNF` (3-bit 类型名格式)**：`0x01` = NFC Forum 知名短类型（Well-Known，如 `'U'` URI、`'T'` 文本、`'Sp'` 智能海报）；`0x02` = RFC 2046 MIME 媒体类型（如 `application/vnd.wfa.wsc` 用于 Wi-Fi 碰一碰配网，`application/vnd.bluetooth.ep.oob` 用于蓝牙 OOB 带外快速配对！）。

### 1.1 不跳步手算：亲手将网址 `https://iot.example.com` 编成原始 Hex 字节

按 NFC Forum URI Record 规范（RTD-URI）：`https://` 无需占用 8 字节 ASCII，直接压缩为 **1 字节前缀缩写码 `0x04`**！剩余字符串 `iot.example.com` 共 $15$ 个 ASCII 字符（`15 Bytes`），因此载荷总长 $1 + 15 = \mathbf{16\text{ Bytes} = \text{0x10}}$（短记录 `SR=1`）：
1. **首字节 Flags + TNF**：单条短记录且无 ID $\implies \text{MB}=1, \text{ME}=1, \text{CF}=0, \text{SR}=1, \text{IL}=0, \text{TNF}=001_2 \implies \text{二进制 } \texttt{1101\_0001}_2 = \mathbf{\texttt{0xD1}}$；
2. **Type Length**：类型 `'U'` 占 $1\text{ B} \implies \mathbf{\texttt{0x01}}$；
3. **Payload Length**：$16\text{ B} \implies \mathbf{\texttt{0x10}}$；
4. **Type**：ASCII `'U'` $\implies \mathbf{\texttt{0x55}}$；
5. **Payload**：前缀码 `0x04`（代表 `https://`）+ `iot.example.com` 的 15 字节 ASCII；
6. **在 Type 2 标签（如 NTAG213）EEPROM 中写入时还需包一层 TLV（Tag-Length-Value）外壳**：`0x03`（NDEF TLV 标识）+ `0x14`（本条 Record 总长 $4 + 16 = 20\text{ B}$）+ 上述 20 字节 Record + `0xFE`（结束符）= **总计仅占 $22\text{ Bytes}$**！

```text
最终写入 NTAG213 用户区 (Page 4 起) 的完整 22 字节 Hex 序列:
03 14  D1 01 10 55  04 69 6F 74 2E 65 78 61 6D 70 6C 65 2E 63 6F 6D  FE
└─TLV─┘ └─Record头─┘ └'https://' + "iot.example.com"───────────────┘ └END
```

---

## 2. NFC Forum 五大标签类型（Type 1 ~ Type 5）工程选型矩阵

NDEF 只是逻辑数据格式，底层物理芯片分为五类（目前物联网 95% 集中在 **Type 2、Type 4 与 Type 5**）：

| NFC 标签类型 | 底层空口协议 | 典型商用芯片与容量 | 读写速度与距离 | 物联网典型定位与单价量级 |
|---|---|---|---|---|
| **Type 1** | ISO/IEC 14443-3A（无防碰撞） | Topaz 512（$96\text{ B}\sim 2\text{ KB}$） | $106\text{ kbps}$，$<4\text{ cm}$ | 早期低端标签，已基本被 Type 2 淘汰 |
| **Type 2** | **ISO/IEC 14443-3A**（4 字节页结构） | **NXP NTAG213 ($144\text{ B}$) / NTAG215 ($504\text{ B}$) / NTAG216 ($888\text{ B}$)** | $106\text{ kbps}$，$2\sim 5\text{ cm}$ | **IoT 消费级绝对王者**：极低单价（$0.05\sim 0.15\text{ USD}$），完美承担 URI、BLE/Wi-Fi 静态配网与防伪 |
| **Type 3** | JIS X 6319-4（Sony FeliCa） | FeliCa Lite-S（$2\text{ KB}\sim 1\text{ MB}$） | $212 / 424\text{ kbps}$ | 日本交通卡（Suica）与日本家电生态专属 |
| **Type 4** | **ISO/IEC 14443-4A/B (ISO-DEP APDU)** | **NXP DESFire EV3 / NTAG 424 DNA / ST25TA**（$2\sim 32\text{ KB}$） | 最高 **$424\sim 848\text{ kbps}$** | **高安全与大证书首选**：支持硬件 AES-128 双向鉴权、动态一次性防克隆 URL（SUN 消息认证） |
| **Type 5** | **ISO/IEC 15693（邻近卡 Vicinity）** | **ST ST25DV04K/64K（动态双接口：RF + I²C！）** | $26.48 / 53\text{ kbps}$，距离最远（$5\sim 10\text{ cm}$ 手机，专用读写器可达 $1\text{ m}$） | **工业设备动态配网神器**：一侧接 NFC 线圈供手机无源读写，另一侧经 **I²C 连主板 MCU**，甚至自带 Energy Harvesting 引脚靠手机磁场唤醒休眠 MCU！ |

---

## 3. 真实失效边界与无源配网工程避坑

1. **静态 NDEF 标签的“明文克隆与 Wi-Fi 密码裸奔”漏洞**：
   很多人把家用路由器的 SSID 和明文 Wi-Fi 密码用 `application/vnd.wfa.wsc` 写进一张普通 NTAG213 贴在设备上。任何路人拿手机一贴就能把整张 NDEF 明文读走甚至复制成一百张克隆卡！在商业设备防伪与安全入网中，**严禁在无保护的 Type 2 标签里存静态私钥或长期明文密码**——应改用 **Type 4（如 NTAG 424 DNA）** 在每次手机靠近时动态递增计数器并生成 AES-128 CMAC 一次性签名 URL，或采用 **Type 5 双接口芯片（ST25DV）** 由主控 MCU 动态写入有效期仅 $60\text{ s}$ 的临时配网 Token。
2. **iOS 与 Android 对背景自动读取（Background Tag Reading）的严苛限制**：
   虽然两家都支持 NDEF，但苹果 iOS 后台熄屏/亮屏免开 App 自动弹窗扫描**仅自动识别 `URI`（`TNF=0x01, 'U'`）与 Universal Link 网址记录**，**不会在后台自动触发自定义 MIME 类型或 Wi-Fi 凭证自动入网**（必须先由 App 调用 `CoreNFC` 前台会话读取）！跨平台消费级产品常采用“1 条 Universal Link URI 记录 + 1 条私有配网载荷记录”双 Record 组合设计。
3. **金属外壳涡流屏蔽导致标签“彻底变哑”**：
   将普通 NTAG213 贴纸直接粘在铝制电表箱、不锈钢工业电机外壳或锂电池金属铝壳上时，$13.56\text{ MHz}$ 交变磁场在金属表面激发出反相涡流，彻底抵消感应电动势并把线圈谐振频率拉偏，手机贴死也扫不出来！贴金属表面**必须选用背面带 $0.1\sim 0.3\text{ mm}$ 铁氧体吸波磁片（Ferrite Anti-Metal Sheet）的抗金属专用 NFC 标签**。

## 参考文献

[1] NFC Forum, *NFC Data Exchange Format (NDEF) Technical Specification*, Version 1.0, July 2006.
[2] NFC Forum, *URI Record Type Definition (RTD-URI) Technical Specification*, Version 1.0, July 2006.
[3] NFC Forum, *Type 2 Tag Technical Specification* (Version 1.1) and *Type 5 Tag Technical Specification* (Version 1.1), 2021.
[4] NXP Semiconductors, *NTAG213/215/216 NFC Forum Type 2 Tag Compliant IC Datasheet*, Rev. 3.2, 2015.
[5] STMicroelectronics, *ST25DV04K/16K/64K Dynamic NFC/RFID Tag IC with Dual Interface (ISO 15693 + I²C) Datasheet*, DS10925, 2023.
