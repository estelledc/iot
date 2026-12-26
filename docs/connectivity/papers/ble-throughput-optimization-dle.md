---
schema_version: '1.0'
id: ble-throughput-optimization-dle
title: BLE数据长度扩展DLE与吞吐量优化
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - ble-gatt-profile-custom-service
  - ble-connection-parameter-optimization
tags:
  - BLE
  - DLE
  - MTU
  - 吞吐量
  - 2M PHY
  - L2CAP
  - OTA
---
# BLE数据长度扩展DLE与吞吐量优化

## 1. 工程痛点：明明物理层标称 2 Mbps，为什么你的 BLE 实测只有 2 KB/s？

做心电/脑电多导联波形回传、工业振动高频频谱导出或 512 KB 蓝牙 OTA 固件升级时，最常见的工程惨案是：芯片选了支持 Bluetooth 5.x `2M PHY` 的新型号，结果一测应用层传输速率只有 **$1.5 \sim 3.0\text{ KB/s}$（$12 \sim 24\text{ kbps}$）**，不到物理层标称速率的 $1.5\%$，传一份固件要等三四分钟！

造成近百倍吞吐坍塌的罪魁祸首有三个：
1. **误用带应用层确认的 `GATT Indication / Write With Response`**：每发一包就停下来苦等**下一个**连接间隔（如 $30\text{ ms}$）对端回 ATT `Confirmation/Response`，硬生生把高速流水线退化成了“每 $60\text{ ms}$ 只传 20 字节”的停等协议（$20\text{ B} / 0.06\text{ s} = 333\text{ B/s}$！）。
2. **只调大了上层 `ATT_MTU`，却没开启底层链路层 `DLE`（Data Length Extension）**：很多开发者调了 `gatt_exchange_mtu(247)` 就以为万事大吉，殊不知如果底层 Link Layer 仍卡在 BLE 4.0 默认的 **$27\text{ B}$ PDU 上限**，一个 $247\text{ B}$ 的大 ATT 包在空中依然会被大卸十块切成 $10$ 个碎帧，每帧都要白交一遍前导码、同步字、CRC 和两次 $150\ \mu\text{s}$ 帧间隙（`T_IFS`）过路费！
3. **未拉满连接事件长度（`Connection Event Length`）**：导致每个连接间隔内发完 1~2 包就提前收工睡觉，剩余几十毫秒信道全部闲置。

---

## 2. 从 GATT 载荷到空中比特流：四层协议封装与 DLE 拆包对比

看清 `ATT_MTU`（属性层最大传输单元）、`L2CAP` 与 `LL Data PDU`（链路层物理帧，由 **BLE 4.2 引入的 DLE 将上限从 $27\text{ B}$ 一次性扩至 $251\text{ B}$**）的精确嵌套字节账本，是一切吞吐优化的基础：

```text
[应用层有效载荷: 244 Bytes (使用 Write Without Response 或 Handle Value Notification)]
   │  + 3 Bytes ATT Header (1B Opcode: 0x52 或 0x1B + 2B Attribute Handle)
   ▼
[ATT PDU = 247 Bytes (即协商 ATT_MTU = 247)]
   │  + 4 Bytes L2CAP Basic Header (2B Payload Length + 2B Channel ID = 0x0004)
   ▼
[L2CAP PDU = 251 Bytes] ──► 恰好 1:1 严丝合缝塞进 1 个开启 DLE 后的最大 LL Data PDU (251 Bytes)!
   │
   ▼  外层包裹 BLE Link Layer 空中帧 (LE 2M PHY, 未加密明文示例; 若开启 AES-CCM 加密则 LL 尾部多 4B MIC,
      此时为不跨帧切出 4B 小尾巴，最佳 ATT_MTU 应设为 251 - 4(MIC) - 4(L2CAP) = 243 B ? 错!
      注: BLE 规范中 251B 是净 Data Payload 上限，4B MIC 是额外追加在 251B 之后的 (总 LL Payload+MIC=255B)!
      因此无论是否开启链路层加密，ATT_MTU = 247 (有效净荷 244 B) 永远是 1:1 装满单帧 DLE 的黄金尺寸!)

+---------------+-------------------+---------------+-----------------------+---------------+
| Preamble (2B) | Access Addr (4B)  | LL Header(2B) | LL Data Payload(251B) |   CRC (3B)    |
|  16b (@2M:8us)|  32b (@2M: 16us)  | 16b (@2M:8us) | 2008b (@2M: 1004us)   | 24b (@2M:12us)|
+---------------+-------------------+---------------+-----------------------+---------------+
|<----------------------------- 单向满载大包空中时长 = 1048 μs ----------------------------->|
```

> **核心规范细节核正**：Bluetooth Core Spec Vol. 6, Part B §2.4 明确规定，开启加密时 `LL Data PDU` 的 `Payload` 字段最大仍为 **$251\text{ octets}$**，$4\text{ octets}$ 的 `MIC` 紧随其后（使 8-bit `Length` 字段达到 $251 + 4 = 255$）。因此**无论加密与否，`ATT_MTU = 247`（单包净业务数据 $244\text{ B}$）都能精确装入单个最大 DLE 链路帧而不产生任何碎片帧**！

---

## 3. 极限吞吐量严格推导与逐档手算算例

在 BLE 单向持续流式传输（如外设连续通过 `GATT Notification` 向上推送数据，主机每次仅回复 $0\text{ B}$ 载荷的空确认包 Empty LL ACK PDU）中，每一次完整的**“外设发数据帧 + `T_IFS` + 主机回空包 + `T_IFS`”微事务循环周期 $T_{\text{tx\_cycle}}$** 完全由比特数与固定的 **$T_{\text{IFS}} = 150\ \mu\text{s}$** 决定：

$$T_{\text{tx\_cycle}} = T_{\text{data\_pkt}} + T_{\text{IFS}} + T_{\text{empty\_ack}} + T_{\text{IFS}}$$

下面我们在未加密（若加密每帧数据多 $4\text{ B MIC} = 32\text{ bits}$，在 2M 下仅多 $16\ \mu\text{s}$）条件下，手算四种典型配置的**理论物理天花板净吞吐率** $R_{\text{app}} = \frac{L_{\text{app}} \times 8}{T_{\text{tx\_cycle}}}$：

### 3.1 情形 A：BLE 4.0 传统默认（`1M PHY`，无 DLE `LL=27B`，`ATT_MTU=23` $\Rightarrow$ 净荷 $L_{\text{app}} = 20\text{ B}$）

- 数据帧比特数 $= (1\text{B 前导} + 4\text{B AA} + 2\text{B LL头} + 27\text{B 载荷} + 3\text{B CRC}) \times 8 = 37 \times 8 = 296\text{ bits} \xrightarrow{@1\text{Mbps}} 296\ \mu\text{s}$；
- 主机空确认帧 $= (1 + 4 + 2 + 0 + 3) \times 8 = 80\text{ bits} \xrightarrow{@1\text{Mbps}} 80\ \mu\text{s}$；
- 单事务总耗时：$T_{\text{cycle, A}} = 296 + 150 + 80 + 150 = \mathbf{676\ \mu\text{s}}$；
- **连续满填极限吞吐**（假设一个连接事件内允许无限连发 `MD=1`）：

    $$R_{\text{app, A}} = \frac{20 \times 8\text{ bits}}{676 \times 10^{-6}\text{ s}} = \mathbf{236.7\text{ kbps}}\ (29.6\text{ KB/s})$$

    *（注：而在早期手机限制每个 $30\text{ ms}$ 连接间隔最多只收 4 个小包时，实际吞吐更是跌到 $\frac{4 \times 20\text{ B}}{0.03\text{ s}} = \mathbf{2.67\text{ KB/s}} = 21.3\text{ kbps}$！）*

### 3.2 情形 B：仅开 DLE 满包（`1M PHY`，`LL=251B`，`ATT_MTU=247` $\Rightarrow$ 净荷 $L_{\text{app}} = 244\text{ B}$）

- 数据帧耗时 $= (1 + 4 + 2 + 251 + 3) \times 8 \times 1\ \mu\text{s} = 261 \times 8 = \mathbf{2{,}088\ \mu\text{s}}$；
- 空确认帧耗时 $= 80\ \mu\text{s}$；
- 单事务总耗时：$T_{\text{cycle, B}} = 2088 + 150 + 80 + 150 = \mathbf{2{,}468\ \mu\text{s}}$；
- **净应用层吞吐率**：

    $$R_{\text{app, B}} = \frac{244 \times 8\text{ bits}}{2468 \times 10^{-6}\text{ s}} = \frac{1952}{0.002468} = \mathbf{790.9\text{ kbps}}\ (98.9\text{ KB/s})$$

    **仅打开 DLE 一项（没换 2M 物理层），吞吐率就直接暴涨了 $3.34$ 倍**，因为原本发 $244\text{ B}$ 要浪费 $13 \times 300\ \mu\text{s} = 3900\ \mu\text{s}$ 在帧间隙上，现在只交 $1$ 次 $300\ \mu\text{s}$ 帧间隙！

### 3.3 情形 C：BLE 5.0 黄金满配（`2M PHY` + `DLE=251B` + `ATT_MTU=247`）

- 在 `2M PHY`（$0.5\ \mu\text{s/bit}$，注意 2M 前导码为 **2 Bytes**）下：
    - 数据帧耗时 $= (2 + 4 + 2 + 251 + 3) \times 8 \times 0.5\ \mu\text{s} = 262 \times 4 = \mathbf{1{,}048\ \mu\text{s}}$；
    - 空确认帧耗时 $= (2 + 4 + 2 + 0 + 3) \times 8 \times 0.5\ \mu\text{s} = 11 \times 4 = \mathbf{44\ \mu\text{s}}$；
    - **关键瓶颈**：规范中 $T_{\text{IFS}}$ **并未减半，依然固定为 $150\ \mu\text{s}$**！
- 单事务总耗时：$T_{\text{cycle, C}} = 1048 + 150 + 44 + 150 = \mathbf{1{,}392\ \mu\text{s}}$（若开启 AES-CCM +4B MIC 则为 $1408\ \mu\text{s}$）；
- **理论天花板净吞吐率**：

    $$R_{\text{app, C}} = \frac{244 \times 8\text{ bits}}{1392 \times 10^{-6}\text{ s}} = \mathbf{1{,}402.3\text{ kbps} \approx 1.40\text{ Mbps}}\ (175.3\text{ KB/s}；\text{加密态为 } \mathbf{1.386\text{ Mbps}})$$

    （注：计入每连接事件末尾如果余下不足 $1392\ \mu\text{s}$ 无法塞入整帧的边角时间损失，真机在 $50\text{ ms}$ 连接间隔且拉满事件长度时的实测极限稳定在 **$1.32 \sim 1.37\text{ Mbps}$**，一份 $256\text{ KB}$ 固件 **不到 1.6 秒**即可传完！）

| 配置组合 | 单帧有效载荷 | 单轮事务空中耗时 | 理论极限净吞吐 | 256 KiB 固件传输理论时间 |
|----------|--------------|------------------|----------------|--------------------------|
| BLE 4.0 默认（1M, MTU=23, 4包/30ms） | $20\text{ B}$ | 受间隔卡死 | $21.3\text{ kbps}$ | $98.3\text{ s}$ |
| BLE 4.0 满填（1M, MTU=23, 连续 MD） | $20\text{ B}$ | $676\ \mu\text{s}$ | $236.7\text{ kbps}$ | $8.86\text{ s}$ |
| BLE 4.2 DLE（1M, DLE=251, MTU=247） | $244\text{ B}$ | $2{,}468\ \mu\text{s}$ | $790.9\text{ kbps}$ | $2.65\text{ s}$ |
| **BLE 5.0 满血（2M, DLE=251, MTU=247）** | **$244\text{ B}$** | **$1{,}392\ \mu\text{s}$** | **$1{,}402.3\text{ kbps}$** | **$1.50\text{ s}$** |

---

## 4. 榨干 1.35+ Mbps 的五步必做代码检查单与失效边界

1. **四项握手缺一不可**：建连后必须依次确保完成 ① `HCI_LE_Set_PHY(2M)`、② `LL_LENGTH_REQ(tx_octets=251, tx_time=2120us)`（注意：若只改 `tx_octets=251` 忘了把 `tx_time` 从默认 $328\ \mu\text{s}$ 放宽到 $2120\ \mu\text{s}$，1M PHY 下照样发不出大包！）、③ `ATT Exchange MTU (247)`（或开启 L2CAP CoC 面向连接信用通道传更大 SDU）、④ 扩大协议栈连接事件窗口（如 Zephyr `CONFIG_BT_CTLR_SDC_MAX_CONN_EVENT_LEN_DEFAULT`）与 TX 环形队列深度（至少缓存 $6 \sim 8$ 包防 CPU 喂包断流使 `MD` 标志掉为 `0` 提前结束本轮连接事件）。
2. **绝不在高速流上用 GATT Indication，改用 Notification + 应用层滑窗校验**：`GATT Notification` 并非“不可靠会静默丢包”！**BLE 链路层自带 1-bit `SN` / `NESN`（序列号/期望下一序列号）与 24-bit CRC 无限重传机制**——只要连接没断，LL 层绝对保证所有已入队包不丢、不重、严格按序送达对端！应用层只需每传完 $32\text{ KB}$ 固件块做一次应用层 SHA256/CRC32 确认即可。
3. **远距弱信号与 Wi-Fi 共存抢占失效边界**：`2M PHY` 灵敏度比 `1M PHY` 低约 $3\text{ dB}$，且 $251\text{ B}$ 长包在恶劣误码率 $p_b = 10^{-4}$ 下的整帧误包率 $\text{PER} = 1 - (1 - p_b)^{2096} \approx 18.9\%$ 远高于 $27\text{ B}$ 短包（$2.9\%$）。当距离拉远导致频繁重传（每次重传直接浪费整个剩余连接事件！）时，吞吐会断崖下跌；同时手机同时播放 Wi-Fi 高清流媒体或连着蓝牙耳机时，手机控制器只分给 BLE 数据连接 $20\% \sim 40\%$ 的时间片，实测吞吐会按占空比等比例回落至 $350 \sim 600\text{ kbps}$。

---

## 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification Version 5.4*, Vol. 6, Part B, Section 2.4 (Data Channel PDU), Section 4.1 (Inter Frame Space `T_IFS`), and Section 4.5.10 (Data Length Update Procedure), 2023.  
[2] Nordic Semiconductor, *Bluetooth Low Energy Data Throughput Guide (nRF Connect SDK / SoftDevice Controller Benchmarks)*, Technical White Paper, 2023.  
[3] M. Gomez, J. Oller, and J. Paradells, "Overview and Evaluation of Bluetooth Low Energy: An Emerging Low-Power Wireless Technology," *Sensors*, vol. 12, no. 9, pp. 11734–11753, 2012 (Updated with BLE 5 DLE/2M extensions in *IEEE Access* benchmarks).
