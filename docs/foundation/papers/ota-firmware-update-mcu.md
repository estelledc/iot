---
schema_version: '1.0'
id: ota-firmware-update-mcu
title: MCU OTA固件更新机制与双Bank设计
layer: 1
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - bootloader-design-embedded
  - eeprom-vs-flash-data-storage
  - arm-trustzone-iot-security
tags:
  - OTA
  - 双Bank
  - 引导加载程序
  - 固件签名
  - 差分更新
  - MCUboot
  - 回滚
---
# MCU OTA固件更新机制与双Bank设计

当十万台无线水表、冷链记录仪或智能锁已经装到全国各地的墙壁和管道井里之后，固件里一旦爆出一个低功耗死锁 Bug 或 TLS 根证书过期问题，派人挨个上门拆壳接 SWD 线刷机的现场运维成本动辄超过硬件 BOM 本身的 $10$ 倍。**空中固件升级（Over-The-Air, OTA）** 是量产 IoT 产品的生命线，但写得不够严谨的 OTA 本身比没有 OTA 更危险——如果升级下载到 $60\%$ 突然电池接触不良断电，或者推送了一版存在致命初始化崩溃的新固件，**一次失败的 OTA 就能在十分钟内把整批在线设备远程集体变砖**！

工业级零变砖 MCU OTA 的核心设计只有三大支柱：**A/B 双槽位（Dual-Bank）原子切换、首次启动健康自检确认与看门狗自动回滚（Confirm & Auto-Revert）、以及面向低带宽 LPWAN 的差分补丁（Delta OTA）与端到端非对称签名防篡改**[1][2][3]。

---

## 1. 单槽覆盖 vs A/B 双槽（Dual-Bank）Flash 分区架构对比

```text
  典型 1 MB 片内 Flash A/B 双槽零变砖分区表 (MCUboot / ESP-IDF 标准布局):
  0x0800_0000 ┌───────────────────────────────────────────────┐
              │ Bootloader (MCUboot, 48 KB, 硬件写保护只读!)   │ ◄── 永不自我擦写, 负责验签/搬运/回滚
  0x0800_C000 ├───────────────────────────────────────────────┤
              │ Slot A / Primary Slot (448 KB, 当前运行 v1.0) │ ◄── 业务正常执行, 边运行边把 v1.1 写进 Slot B!
  0x0807_C000 ├───────────────────────────────────────────────┤
              │ Slot B / Secondary Slot (448 KB, 静默下载 v1.1)│ ◄── 断电/断网? 毫无影响, Slot A 完好无损!
  0x080E_C000 ├───────────────────────────────────────────────┤
              │ Scratch / Swap 状态区 (32 KB) + NVS 配置 (48KB)│ ◄── 掉电安全交换日志 & 设备密钥/Wi-Fi 凭证
  0x0810_0000 └───────────────────────────────────────────────┘
```

| 架构方案 | 空间利用率 | 下载期断电安全性 | 新固件逻辑崩溃自愈能力 | 适用场景 |
|---|---|---|---|---|
| **单槽原地覆盖（Single-Slot）** | 极高（应用可用 $>85\%$ Flash） | **危险**：必须由 Bootloader 自己连网下载覆盖应用区，若擦除后断网则长期停在救援态 | 无自动回退旧版本，只能重刷 | 极低 Flash 容量（$<128\text{ KB}$）、带本地串口/BLE 辅助刷机的低成本节点 |
| **A/B 双槽硬件 Bank 切换（Swap-by-Bank）** | 约 $45\%$ | **极高**：后台无缝下载到非活跃槽，校验通过仅翻转硬件 Bank 映射寄存器（如 STM32 `BFB2` / ESP32 `otadata`[2]） | **极强**：新固件跑不起来自动切回旧 Bank | Flash $\ge 512\text{ KB}$ 或外挂 SPI Flash，**工业量产首选方案** |
| **A/B 双槽 MCUboot 安全交换（Swap-using-Move/Scratch）**[1] | 约 $45\%$ | **极高**：即便在搬运交换 Slot A 与 Slot B 的任意半途断电，Bootloader 依据末尾状态魔数断点续搬，绝不丢代码 | **极强**：内置 `Test -> Confirm` 状态机自动回滚 | 不支持硬件双 Bank 地址重映射的通用 Cortex-M MCU |

---

## 2. 零变砖核心状态机：“试运行（Pending Test）→ 业务确认（Confirm）→ 自动回滚”

仅仅在下载完成后检查 SHA-256 与 ECDSA 签名**远远不够**——一份签名完全合法、校验和 $100\%$ 正确的固件，完全可能因为程序员引入了一行空指针解引用或错配了 MQTT TLS 端口，导致设备重启进新固件后永远连不上云端（“逻辑变砖”）！

**MCUboot**[1] 与 **ESP-IDF OTA**[2] 通过严格的三态确认状态机彻底封死逻辑变砖：
1. **下载与标记 `PENDING_TEST`**：应用层在后台把新镜像 `v1.1` 完整写入 `Slot B`，验签通过后写入“**待试运行（Test Swap）**”标志并软复位；
2. **首次试启动 + 硬件看门狗兜底**：Bootloader 识别 `PENDING_TEST`，临时把 `v1.1` 切为运行态，但**故意不写入永久确认标志（`Image OK`）**，并开启独立硬件看门狗（IWDG，如 $30\text{ s}$）；
3. **业务级健康自检与永久确认**：`v1.1` 启动后，必须顺利完成外设自检、**成功连上无线网络并与云端完成一次心跳握手**，才主动调用 `boot_set_confirmed()`（或 `esp_ota_mark_app_valid_cancel_rollback()`）在 Flash 尾部写入永久确认魔数！
4. **崩溃自动回滚（Auto-Revert）**：如果 `v1.1` 在确认之前发生 `HardFault`、死循环触发看门狗复位，或者 $60\text{ s}$ 内连不上云端主动复位——下一次重启时，Bootloader 发现 `v1.1` 依然没有永久确认标志，立即判定新版本异常，**自动原子回滚恢复旧版本 `v1.0`** 并上报云端回滚错误码！

---

## 3. 最小可跟算例：NB-IoT / LoRa 窄带场景下全量 OTA vs 差分补丁（Delta OTA）能耗与时间账本

一台部署在郊区的电池供电 NB-IoT 节点，应用程序固件体积 $S_{\text{full}} = 240\text{ KB}$（$245,760\text{ Bytes}$）。现需修复一项传感器滤波算法 Bug（仅改动了 $3$ 个 C 文件）。通过基于 **bsdiff / heatshrink / detools** 的二进制差分引擎生成压缩补丁包，差分包体积仅 **$S_{\text{delta}} = 14.4\text{ KB}$**（压缩至全量的 **$6.0\%$**！）。

设定 NB-IoT 边缘覆盖下稳定下行有效载荷吞吐率 $R_{\text{dl}} = 2.0\text{ KB/s}$（$16\text{ kbps}$），模组持续接收功耗 $P_{\text{rx}} = 90\text{ mW}$（$25\text{ mA} @ 3.6\text{ V}$）：

1. **全量固件 OTA（Full Image）**：
   - 空中下载耗时：$t_{\text{full}} = \frac{240\text{ KB}}{2.0\text{ KB/s}} = \mathbf{120.0\text{ s}}$（若遇基站弱信号重传，往往耗时 $5\sim 10\text{ 分钟}$）；
   - 无线下载能耗：$E_{\text{full}} = 90\text{ mW} \times 120.0\text{ s} = \mathbf{10.80\text{ J}}$（约 $0.83\text{ mAh}$），若换成 LoRaWAN SF10（有效速率仅 $0.1\text{ KB/s}$），全量升级更是需要长达 **$40\text{ 分钟}$**且违反占空比法规！
2. **差分补丁 OTA（Delta Patch）**：
   - 空中下载耗时：$t_{\text{delta}} = \frac{14.4\text{ KB}}{2.0\text{ KB/s}} = \mathbf{7.2\text{ s}}$；
   - 端侧重构耗时：Bootloader 在片上按页流式读取 `Slot A` 旧固件 + `Patch` 补丁，向 `Slot B` 重构出完整的新镜像并验证目标镜像完整 ECDSA 签名，MCU 算力耗时约 $1.8\text{ s} \times 15\text{ mW} = 0.027\text{ J}$；
   - 总能耗：$E_{\text{delta}} = 90\text{ mW} \times 7.2\text{ s} + 0.027\text{ J} = \mathbf{0.675\text{ J}}$——相比全量升级**省电 $16.0$ 倍、下载窗口缩短 $94\%$**，大幅降低升级半途断网/断电风险！

---

## 4. 失效边界与工程代价

1. **忽略 Flash 擦除期间电池低电量门限引发“写一半耗尽电池”**：在电池电量只剩 $5\%$（电压跌至 $3.05\text{ V}$）时强行启动高耗电无线下载与 Flash 擦写，极易把电池拉至欠压保护死机。OTA 升级前置守卫必须硬性校验 **`V_BAT >= 3.35 V`（或剩余电量 $\ge 25\%$）**，低于阈值直接拒绝响应云端升级指令。
2. **只验传输层 TLS 而不验固件本体端到端签名**：HTTPS/MQTTS 只保护传输链路，一旦云端 CDN 存储桶或运维后台被攻破，攻击者就能直接推送恶意固件。**MCU Bootloader 必须独立验证固件二进制镜像本身的离线 HSM ECDSA-P256 / Ed25519 数字签名与安全版本号（防降级回滚）**[1][3]。
3. **跨版本 NVS 配置结构体不兼容导致回滚后崩溃**：新版本 `v1.1` 如果直接原地改写了公共 NVS 分区的配置结构体格式（新增字段导致旧版本解析越界），即便触发自动回滚退回 `v1.0`，`v1.0` 也会因为读不懂新格式配置而反复重启！配置存储必须带版本号字段与前向兼容默认值，且禁止新版本在 `Confirm` 成功之前破坏性迁移旧配置区。

## 参考文献

[1] MCUboot Project (Linaro / Trusted Firmware), *MCUboot Design Document: Image Format, Swap Algorithms, and Rollback Protection*, v2.0, 2023.
[2] Espressif Systems, *ESP-IDF Programming Guide: Over The Air Updates (OTA) and App Rollback*, v5.2, 2024.
[3] IETF RFC 9019, *A Firmware Update Architecture for Internet of Things*, B. Moran, H. Tschofenig, D. Brown, and M. Meriac, April 2021.
