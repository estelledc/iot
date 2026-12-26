---
schema_version: '1.0'
id: lora-module-sx1276-register
title: LoRa模组SX1276寄存器配置与扩频参数
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 18
prerequisites:
  - lora-chip-architecture
tags:
  - SX1276
  - SX1278
  - LoRa
  - SF
  - 寄存器
  - SPI
  - FIFO
---
# LoRa模组SX1276寄存器配置与扩频参数

在存量工业水表、农业墒情监测与开源硬件节点中，Semtech **SX1276（$137\sim 1020\text{ MHz}$）** 与 **SX1278（$137\sim 525\text{ MHz}$）** 依然是装机量最庞大的寄存器直控型 LoRa 射频芯片[1]。很多开发者照搬现成库代码，一换频段、改功率或查收发卡死就束手无策——根本原因在于没摸清 SX1276 几个极易踩坑的硬件约束：**必须在 `SLEEP` 模式下才能从默认 FSK 切入 LoRa 模式、24 位分数频率寄存器 $F_{\text{rf}}$ 换算、`PA_BOOST` 与过流保护 `RegOcp` 的隐藏限流、以及 $256\text{ B}$ 共享 FIFO 指针与 `DIO0` 中断标志清除顺序**。

---

## 1. SX1276 核心寄存器映射与模式状态机

SX1276 采用标准 **SPI Mode 0（CPOL=0, CPHA=0，最高 $10\text{ MHz}$）**：首字节最高位 `Bit 7 = 0` 表示读，`Bit 7 = 1` 表示写，低 7 位为寄存器地址 `0x00~0x7F`[1]。

```text
   上电默认 (FSK/OOK 模式, RegOpMode[7]=0)
        │
        ▼ (必须先写 RegOpMode = 0x00 进入 SLEEP 态, 否则修改 LongRangeMode 位会被硬件静默忽略!)
   [LoRa SLEEP (0x80)] ──► 写 RegOpMode = 0x81 进入 [LoRa STDBY] (配置频率/SF/BW/PA/FIFO 均在此态!)
                                 │
              ┌──────────────────┼──────────────────┐
              ▼                  ▼                  ▼
        [TX (0x83)]        [RXCONT (0x85)]     [CAD (0x87)]
     发完触发 DIO0 TxDone    收到触发 DIO0 RxDone   信道活动检测
     硬件自动退回 STDBY!      保持连续接收直到干预    完后自动退回 STDBY
```

### 1.1 必查关键 LoRa 寄存器速查表（基于 SX1276 Datasheet Rev. 7[1]）

| 地址 | 寄存器名称 | 关键位域与硬件作用 |
|---|---|---|
| `0x01` | `RegOpMode` | `Bit 7`：`LongRangeMode`（`1`=LoRa，**仅在 `SLEEP` 态可改！**）；`Bit 2:0`：`Mode`（`000`=SLEEP，`001`=STDBY，`011`=TX，`101`=RXCONTINUOUS） |
| `0x06~0x08` | `RegFrfMsb/Mid/Lsb` | 24 位无符号载波频率控制字 $F_{\text{rf}}$（$f_{\text{RF}} = F_{\text{rf}} \cdot F_{\text{STEP}}$） |
| `0x09` | `RegPaConfig` | `Bit 7`：`PaSelect`（`1`=`PA_BOOST` 脚输出 $+2\sim +20\text{ dBm}$）；`Bit 6:4`：`MaxPower`；`Bit 3:0`：`OutputPower` |
| `0x0B` | `RegOcp` | 内部功放过流保护阈值（默认仅 $100\text{ mA}$！开启 $+20\text{ dBm}$ 时必须调高至 $\ge 140\text{ mA}$ 否则波形严重失真） |
| `0x0D/0x0E/0x0F` | `RegFifoAddrPtr` / `TxBase` / `RxBase` | $256\text{ B}$ 环形缓冲读写指针及发射/接收基址（`0x00` 为 FIFO 数据口 `RegFifo`） |
| `0x12` | `RegIrqFlags` | 中断标志位：`Bit 6`=`RxDone`，`Bit 5`=`PayloadCrcError`，`Bit 3`=`TxDone`（**写 `1` 清零！**） |
| `0x1D` | `RegModemConfig1` | `Bit 7:4`=`Bw`（`0111`=$125\text{ kHz}$，`1000`=$250\text{ kHz}$，`1001`=$500\text{ kHz}$）；`Bit 3:1`=`CodingRate`（`001`=4/5 ~ `100`=4/8）；`Bit 0`=`ImplicitHeaderModeOn` |
| `0x1E` | `RegModemConfig2` | `Bit 7:4`=`SpreadingFactor`（`7~12`）；`Bit 2`=`RxPayloadCrcOn`（建议强制置 `1` 开启硬件 16-bit CRC！） |
| `0x26` | `RegModemConfig3` | `Bit 3`=`LowDataRateOptimize`（当 $T_s > 16\text{ ms}$ 如 SF11/SF12 @ $125\text{ kHz}$ 时**必须置 `1`！**）；`Bit 2`=`AgcAutoOn`（置 `1` 启用自动增益） |
| `0x40` | `RegDioMapping1` | `Bit 7:6` 映射 `DIO0` 引脚功能：`00`=`RxDone`，`01`=`TxDone`（收发切换时须同步改写映射） |
| `0x4D` | `RegPaDac` | 写 `0x87` 开启 $+20\text{ dBm}$ 高功率模式（常规写 `0x84`） |

---

## 2. 最小可跟算例：频率寄存器 $F_{\text{rf}}$、PA 功率字与接收 RSSI/SNR 精确换算

SX1276 标准外部晶振频率为 **$F_{\text{XOSC}} = 32,000,000\text{ Hz}$（$32\text{ MHz}$）**，片内分数-N 锁相环步进分辨率为：

$$F_{\text{STEP}} = \frac{F_{\text{XOSC}}}{2^{19}} = \frac{32,000,000}{524,288} = \mathbf{61.03515625\text{ Hz}}$$

### 2.1 第一步：把目标频点 $470.3\text{ MHz}$（中国 CN470 频道 0）算成 3 个精确十六进制字节

$$F_{\text{rf}} = \operatorname{round}\!\left(\frac{470,300,000\text{ Hz}}{61.03515625\text{ Hz}}\right) = \operatorname{round}(7,705,395.2) = 7,705,395 = \mathbf{\text{0x759333}}$$

依次写入寄存器：
- `RegFrfMsb (0x06) = 0x75`
- `RegFrfMid (0x07) = 0x93`
- `RegFrfLsb (0x08) = 0x33`

回算实际输出载频：$7,705,395 \times 61.03515625 = 470,299,987.8\text{ Hz}$（合成器频率量化误差仅 **$-12.2\text{ Hz}$**，远小于 $1\text{ ppm}$！）。

### 2.2 第二步：配置 `PA_BOOST` 输出 $+17\text{ dBm}$ 与读取实测数据包 SNR / RSSI

1. **功率寄存器计算**：当 `PaSelect = 1`（`PA_BOOST`）且常规 `RegPaDac = 0x84` 时，输出功率公式为 $P_{\text{out}} = 2 + \text{OutputPower}\ (\text{dBm})$（范围 $+2\sim +17\text{ dBm}$）[1]。要输出 $+17\text{ dBm}$：
    - $\text{OutputPower} = 17 - 2 = 15 = \text{0x0F} \implies$ `RegPaConfig (0x09) = 0x8F`（同时设置 `RegOcp (0x0B) = 0x2B` 使能 $100\text{ mA}$ 或 `0x31` 对应 $140\text{ mA}$ 过流保护，留出余量防 PA 削顶）。
2. **解包后读取信道质量**：收到 `DIO0` `RxDone` 中断后，读出 `RegPktSnrValue (0x19)`（8-bit 有符号补码）和 `RegPktRssiValue (0x1A)`（8-bit 无符号数）。假设在 $470.3\text{ MHz}$（低频段常量偏移 $-164\text{ dBm}$；高频段 $868/915\text{ MHz}$ 偏移为 $-157\text{ dBm}$[1]）读得 `raw_snr = 0xDC`（补码即 $-36$）、`raw_rssi = 0x32`（即 $50$）：
    - **真实信噪比**：$\text{SNR} = \frac{-36}{4} = \mathbf{-9.0\text{ dB}}$（信号低于底噪 $9\text{ dB}$！）；
    - **修正后真实接收功率**（手册第 5.5.5 节指出：当 $\text{SNR} < 0$ 时，单纯读 `RegPktRssiValue` 只反映底噪能量，必须叠加 $\text{SNR}$ 修正项！）：

        $$\text{RSSI}_{\text{true}} = -164 + \text{raw\_rssi} + \text{SNR} = -164 + 50 + (-9.0) = \mathbf{-123.0\text{ dBm}}$$

---

## 3. 裸机 C 驱动核心代码：SX1276 初始化与单包 FIFO 发射

```c
#include <stdint.h>

extern void sx1276_write_reg(uint8_t addr, uint8_t val);
extern uint8_t sx1276_read_reg(uint8_t addr);
extern void sx1276_write_fifo(const uint8_t *buf, uint8_t len);

/* 配置 SX1276 工作于 470.3 MHz, SF10, BW=125 kHz, CR=4/5, +17 dBm */
void sx1276_init_lora_470m(void) {
    sx1276_write_reg(0x01, 0x00); /* 1. 先切回 SLEEP (FSK), 才能改写 Bit7 */
    sx1276_write_reg(0x01, 0x80); /* 2. 进入 LoRa SLEEP 模式 */
    sx1276_write_reg(0x01, 0x81); /* 3. 进入 LoRa STDBY 配置模式 */

    /* 4. 写入 470.3 MHz 频率字 0x759333 */
    sx1276_write_reg(0x06, 0x75);
    sx1276_write_reg(0x07, 0x93);
    sx1276_write_reg(0x08, 0x33);

    /* 5. PA_BOOST +17 dBm, 过流保护 OCP 设为 140 mA (OcpTrim=17 => 45+5*17=130~140mA) */
    sx1276_write_reg(0x0B, 0x31);
    sx1276_write_reg(0x09, 0x8F);

    /* 6. BW=125kHz(0x70) | CR=4/5(0x02) | ExplicitHeader(0x00) */
    sx1276_write_reg(0x1D, 0x72);
    /* 7. SF10(0xA0) | CRC On(0x04) */
    sx1276_write_reg(0x1E, 0xA4);
    /* 8. AGC Auto On(0x04); 若为 SF11/12@125kHz 须改写 0x0C 开启 LDRO! */
    sx1276_write_reg(0x26, 0x04);

    /* 9. 私有网络同步字 0x12 (LoRaWAN 公网必须写 0x34) */
    sx1276_write_reg(0x39, 0x12);
    /* 10. FIFO 基址初始化: TX=0x00, RX=0x00 (半双工共享全部 256B) */
    sx1276_write_reg(0x0E, 0x00);
    sx1276_write_reg(0x0F, 0x00);
}

void sx1276_transmit_packet(const uint8_t *payload, uint8_t len) {
    sx1276_write_reg(0x01, 0x81); /* 切 STDBY */
    sx1276_write_reg(0x12, 0xFF); /* 写 1 清除全部历史中断标志 */
    sx1276_write_reg(0x40, 0x40); /* 映射 DIO0 为 TxDone (01b << 6) */
    sx1276_write_reg(0x0D, 0x00); /* FifoAddrPtr 指向 TxBaseAddr */
    sx1276_write_reg(0x22, len);  /* RegPayloadLength 写入字节长度 */
    sx1276_write_fifo(payload, len);
    sx1276_write_reg(0x01, 0x83); /* 启动发射 TX, 发完触发 DIO0 上升沿并自动回 STDBY */
}
```

---

## 4. 失效边界与工程代价

1. **未按 Semtech 勘误表配置 `BW = 500 kHz` 灵敏度寄存器**：SX1276 硬件存在官方已公布的硅片勘误（Errata TN1200.24[2]）：在 `BW = 500 kHz` 模式下如果不手动修改隐藏寄存器 `0x36` 和 `0x3A`（低频写 `0x02 / 0x7F`，高频写 `0x02 / 0x64`），芯片解调灵敏度会凭空恶化 $4\sim 6\text{ dB}$。
2. **忘记拉高 `RegOcp` 或盲开 $+20\text{ dBm}$ 导致功放掉压与杂散超标**：将 `RegPaDac` 设为 `0x87` 强推 $+20\text{ dBm}$ 时，峰值发射电流突破 **$120\text{ mA}$**，手册明确规定 **$+20\text{ dBm}$ 模式下发射占空比不得超过 $1\%$ 且天线端口驻波比 $\text{VSWR} \le 3:1$**[1]，否则高反射驻波会直接击穿片内 PA 末级晶体管！
3. **同芯片 `RFO` 与 `PA_BOOST` 硬件焊盘走错导致发射功率 $-30\text{ dBm}$**：市面上 90% 的成品 SX1278/SX1276 模组（如安信可 Ra-02）只在 PCB 上把天线匹配网络焊在了 `PA_BOOST` 脚，而 `RFO` 脚悬空。如果软件误把 `RegPaConfig[7]` 留成复位默认值 `0`（选通 `RFO`），近距离 $2\text{ m}$ 内居然还能靠泄露勉强通上信，一拿到室外 $20\text{ m}$ 就彻底断联——排查测距骤降第一步永远是核对 `RegPaConfig` Bit 7！

## 参考文献

[1] Semtech Corporation, *SX1276/77/78/79: 137 MHz to 1020 MHz Low Power Long Range Transceiver Datasheet*, Rev. 7, 2020.
[2] Semtech Corporation, *SX1276/77/78 Errata Note (TN1200.24): Sensitivity Optimization with a 500 kHz Bandwidth*, Rev. 1, 2013.
[3] Semtech Corporation, *Application Note AN1200.13: SX1272/3/6/7/8 LoRa Modem Designer's Guide*, Rev. 1, 2013.
