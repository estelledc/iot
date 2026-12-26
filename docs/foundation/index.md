# 第一层：感知与硬件

## 本层解决的核心物理矛盾：四道刚性硬件约束

物联网终端之所以不能把服务器或手机上的软件直接搬下来跑，是因为物理世界接入端受**算力/存储墙、微瓦级能量墙、混合信号噪声底、以及恶劣现场电磁与环境应力**四道硬约束同时锁死：

1. **存储与实时性约束（KB 级 SRAM + 确定性响应）**：主流 Cortex-M / RISC-V MCU 往往只有 $32\text{–}512\text{ KB}$ SRAM 与几十至数百 $\text{MHz}$ 主频；任务调度与中断响应必须满足硬实时截止期，例如单核固定优先级速率单调调度（RMS）的经典充分条件为：

    $$U = \sum_{i=1}^{n} \frac{C_i}{T_i} \le n\left(2^{1/n} - 1\right)$$

2. **信号链噪声底与量化极限**：传感器输出的微伏/纳安级模拟信号在进入数字域前，受电阻热噪声 $v_{n,\text{rms}} = \sqrt{4 k_B T R B}$ 与 $N$ 位理想 ADC 量化信噪比上限约束：

    $$\text{SNR}_{\text{ideal}} = 6.02\,N + 1.76\text{ dB}, \quad \text{ENOB} = \frac{\text{SINAD} - 1.76}{6.02}$$

3. **能量预算墙（多年续航 vs. 毫安级发射峰值）**：电池节点寿命由休眠静态电流 $I_{\text{sleep}}$、唤醒占空比与自放电共同决定——只要板级漏电或外设未关断多出 $50\,\mu\text{A}$，一颗 $2400\text{ mAh}$ 电池的理论续航就会直接从 5 年跌破 2 年。
4. **电磁兼容（EMC）与现场可靠性边界**：开关电源 $dv/dt$ 与 $di/dt$ 回路、长距离工业总线浪涌、凝露盐雾与机械振动，决定了实验室里跑通的原型能否通过 CISPR 32 / IEC 61000-4 认证并在现场稳定服役 5–10 年。

```text
物理世界 ──► [6. 传感器物理] ──► [4. 模拟前端 / ADC] ──► [1. MCU / 存储 / 中断] ──► [2. RTOS / 固件]
                                                                 │                        │
[5. 电源管理 / PCB 版图 / EMC / 封装可靠性] ◄────────────────────┴────────────────────────┘
                                                                 │
                                     [3. 板级 / 工业总线 / 无线模组硬件] ──► [7. 端侧 AI 硬件]
```

## 推荐阅读路径

```text
嵌入式入门主线：GPIO/存储器映射 → ESP32/STM32 选型 → UART/I2C/SPI → FreeRTOS 基础 → Buck/LDO 供电
混合信号与工业线：运放/仪表放大器 → SAR/Sigma-Delta ADC 与校准 → RS-485/CAN/4-20mA → EMC 滤波与 ESD 防护
低功耗与量产线：电池寿命建模/BMS → 休眠功耗优化 → PCB 叠层/去耦/接地 → 连接器/三防漆/CE-FCC 认证
端侧智能硬件线：TinyML MCU 部署 → INT8 量化与 CMSIS-NN → Coral Edge TPU / NPU 基准对比 → 神经形态感知
```

## 全层 275 篇技术专题导览

按工程链路拆分为 **7 个子方向**，覆盖本层全部 275 篇专题文章：

### 1. MCU 架构、存储、中断与硬件安全（37 篇）

聚焦 Cortex-M / RISC-V / ESP32 / STM32 / nRF / 瑞萨等主控内核、Flash/SRAM/FRAM 存储映射、时钟树与中断控制器（NVIC）、DMA 与硬件安全隔离（TrustZone/HSM/TRNG）。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [ADC+DMA连续采样实时数据采集系统设计](papers/adc-dma-continuous-sampling.md) | 中级 | ADC, DMA, 连续采样, 双缓冲 |
| 2 | [ARM Cortex-M系列架构总览与IoT选型](papers/arm-cortex-m-architecture-overview.md) | 入门 | Cortex-M, ARM, MCU选型, NVIC |
| 3 | [ARM TrustZone在IoT安全隔离中的应用](papers/arm-trustzone-iot-security.md) | 进阶 | TrustZone, TEE, ARMv8-M, SAU |
| 4 | [SoC/MCU时钟树设计与PLL/FLL配置](papers/clock-tree-design-soc-mcu.md) | 中级 | 时钟树, PLL, FLL, MCU |
| 5 | [Cortex-M0/M4/M7性能功耗对比分析](papers/cortex-m0-vs-m4-vs-m7.md) | 中级 | Cortex-M, M0, M4, M7 |
| 6 | [嵌入式数据日志环形缓冲区与Flash写入](papers/data-logging-circular-buffer-flash.md) | 入门 | 环形缓冲区, Flash日志, 磨损均衡, 断电恢复 |
| 7 | [DMA控制器在MCU数据搬运中的优化策略](papers/dma-controller-mcu-optimization.md) | 中级 | DMA, 零拷贝, Circular, Cache一致性 |
| 8 | [EEPROM与Flash在IoT配置存储中的对比](papers/eeprom-vs-flash-data-storage.md) | 入门 | EEPROM, NOR-Flash, 配置存储, 磨损均衡 |
| 9 | [ESP32 物联网开发平台深度分析](papers/esp32-iot-prototyping.md) | 入门 | ESP32, ESP-IDF, Matter, Wi-Fi |
| 10 | [ESP32-S3/C3/H2变体选型与功能对比](papers/esp32-s3-vs-c3-vs-h2.md) | 入门 | ESP32-S3, ESP32-C3, ESP32-H2, RISC-V |
| 11 | [FRAM/MRAM/NVRAM新型非易失存储对比](papers/fram-mram-nvram-comparison.md) | 中级 | FRAM, MRAM, ReRAM, NVRAM |
| 12 | [GPIO配置模式：推挽/开漏/复用功能详解](papers/gpio-configuration-modes.md) | 入门 | GPIO, 推挽, 开漏, 复用功能 |
| 13 | [硬件安全模块HSM在IoT设备中的集成](papers/hardware-security-module-hsm.md) | 进阶 | HSM, 安全元件, FIPS, 密钥管理 |
| 14 | [NVIC中断优先级配置与嵌套中断设计](papers/interrupt-priority-nvic-design.md) | 中级 | NVIC, Cortex-M, 中断优先级, 嵌套中断 |
| 15 | [Linux内核GPIO驱动开发基础](papers/linux-kernel-driver-gpio-basic.md) | 中级 | Linux驱动, GPIO, libgpiod, 设备树 |
| 16 | [MCU启动流程与安全启动链实现](papers/mcu-boot-process-secure-boot.md) | 中级 | Secure Boot, Bootloader, OTP, ECDSA |
| 17 | [MCU存储器映射：Flash/SRAM/外设地址空间](papers/mcu-memory-map-flash-ram.md) | 入门 | 存储器映射, Flash, SRAM, 外设寄存器 |
| 18 | [MCU外设引脚复用与引脚分配策略](papers/mcu-peripheral-multiplexing.md) | 入门 | 引脚复用, GPIO, AFIO, 引脚分配 |
| 19 | [MSP430超低功耗MCU架构与唤醒机制](papers/msp430-ultra-low-power-mcu.md) | 中级 | MSP430, 超低功耗, LPM, FRAM |
| 20 | [多核MCU的AMP与SMP运行模式分析](papers/multicore-mcu-amp-smp.md) | 中级 | 多核MCU, AMP, SMP, OpenAMP |
| 21 | [NAND Flash磨损均衡与FTL闪存转换层](papers/nand-flash-wear-leveling-ftl.md) | 中级 | NAND Flash, 磨损均衡, FTL, 垃圾回收 |
| 22 | [NOR Flash SPI/QSPI接口与XIP执行](papers/nor-flash-spi-qspi-xip.md) | 中级 | NOR Flash, QSPI, XIP, SPI |
| 23 | [nRF52系列BLE SoC内部架构与SoftDevice](papers/nrf52-ble-soc-internals.md) | 中级 | nRF52, SoftDevice, BLE, PPI |
| 24 | [PIC单片机在工业IoT中的延续与局限](papers/pic-microcontroller-iot-legacy.md) | 中级 | PIC, 单片机, 工业物联网, MPLAB |
| 25 | [瑞萨RA系列MCU在IoT网关中的应用](papers/renesas-ra-mcu-iot.md) | 中级 | 瑞萨, RA系列, Cortex-M, FSP |
| 26 | [RISC-V自定义指令扩展加速IoT工作负载](papers/risc-v-custom-instruction-iot.md) | 进阶 | RISC-V, 自定义指令, ISA扩展, 硬件加速 |
| 27 | [RISC-V 在物联网中的应用](papers/risc-v-iot.md) | 中级 | RISC-V, ISA, MCU, 开源硬件 |
| 28 | [RPMsg多核异构通信在IoT SoC中的应用](papers/rpmsg-multicore-communication.md) | 进阶 | RPMsg, remoteproc, 异构多核, OpenAMP |
| 29 | [MCU休眠模式层次与唤醒源设计](papers/sleep-mode-hierarchy-mcu.md) | 中级 | 休眠模式, 低功耗, 唤醒源, RTC |
| 30 | [集成MCU的智能传感器架构与应用](papers/smart-sensor-with-integrated-mcu.md) | 中级 | 智能传感器, 集成MCU, 边缘预处理, I3C |
| 31 | [SoC、MCU与MPU在物联网中的选型对比](papers/soc-vs-mcu-vs-mpu-iot.md) | 入门 | SoC, MCU, MPU, 选型 |
| 32 | [STM32 HAL驱动架构与寄存器级编程对比](papers/stm32-hal-driver-architecture.md) | 中级 | STM32, HAL, LL驱动, 寄存器 |
| 33 | [STM32 MCU家族选型指南与外设对比](papers/stm32-mcu-family-selection.md) | 入门 | STM32, 选型, Cortex-M, 低功耗 |
| 34 | [TensorFlow Lite Micro模型优化与MCU部署](papers/tflite-micro-model-optimization.md) | 中级 | TFLite Micro, 量化, TinyML, MCU |
| 35 | [定时器计数器PWM与输入捕获应用](papers/timer-counter-pwm-capture.md) | 中级 | 定时器, PWM, 输入捕获, 编码器 |
| 36 | [真随机数发生器TRNG原理与IoT安全应用](papers/true-random-number-generator-trng.md) | 进阶 | TRNG, 熵源, 密码学, IoT安全 |
| 37 | [看门狗定时器与系统可靠性设计](papers/watchdog-timer-system-reliability.md) | 中级 | 看门狗, WDT, 可靠性, 复位 |

### 2. RTOS、嵌入式固件与调试测试（31 篇）

聚焦实时操作系统调度（FreeRTOS/Zephyr/RT-Thread）、优先级反转与同步原语、Bootloader 与安全 OTA、裸机/状态机驱动架构、嵌入式文件系统、以及 SWD/JTAG/HIL 测试诊断。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [裸机编程状态机模式与事件驱动架构](papers/bare-metal-state-machine-pattern.md) | 中级 | 状态机, FSM, HSM, 事件驱动 |
| 2 | [裸机编程与RTOS：IoT项目决策框架](papers/bare-metal-vs-rtos-decision.md) | 入门 | 裸机, RTOS, FreeRTOS, 架构决策 |
| 3 | [嵌入式Bootloader设计与固件升级流程](papers/bootloader-design-embedded.md) | 中级 | Bootloader, OTA, 固件升级, 安全启动 |
| 4 | [协作式与抢占式调度在资源受限设备中的权衡](papers/cooperative-vs-preemptive-scheduling.md) | 中级 | 协作式调度, 抢占式调度, FreeRTOS, protothreads |
| 5 | [设备树Device Tree在嵌入式Linux中的硬件描述](papers/device-tree-embedded-linux.md) | 进阶 | Device-Tree, DTS, 嵌入式Linux, Overlay |
| 6 | [嵌入式FAT文件系统FatFs移植与SD卡操作](papers/embedded-fat-filesystem.md) | 中级 | FatFs, FAT32, SD卡, SPI |
| 7 | [嵌入式GUI框架LVGL在IoT设备上的移植](papers/embedded-gui-lvgl-framework.md) | 中级 | LVGL, 嵌入式GUI, 显示驱动, 帧缓冲 |
| 8 | [嵌入式Linux与RTOS在IoT设备中的选择](papers/embedded-linux-vs-rtos-iot.md) | 中级 | 嵌入式Linux, RTOS, FreeRTOS, Yocto |
| 9 | [绝对值与增量式旋转编码器在IoT中的对比](papers/encoder-rotary-absolute-incremental.md) | 入门 | 旋转编码器, 增量式, 绝对值, 磁电编码器 |
| 10 | [FreeRTOS任务调度器源码深度分析](papers/freertos-task-scheduling-deep-dive.md) | 进阶 | FreeRTOS, 调度器, TCB, PendSV |
| 11 | [霍尔效应电流传感器设计与校准](papers/hall-effect-current-sensing.md) | 中级 | 霍尔效应, 电流传感, 开环闭环, 隔离 |
| 12 | [硬件在环HIL测试在IoT系统验证中的应用](papers/hardware-in-the-loop-testing.md) | 中级 | HIL, 硬件在环, 实时仿真, 故障注入 |
| 13 | [I2C与SPI总线选型决策指南](papers/i2c-vs-spi-selection-guide.md) | 入门 | I2C, SPI, 总线选型, 引脚预算 |
| 14 | [JTAG与SWD调试接口原理与工具链](papers/jtag-swd-debug-interface.md) | 入门 | JTAG, SWD, OpenOCD, 调试探针 |
| 15 | [LittleFS文件系统在MCU Flash上的应用](papers/littlefs-filesystem-embedded.md) | 中级 | LittleFS, NOR Flash, 磨损均衡, 掉电安全 |
| 16 | [逻辑分析仪在嵌入式协议调试中的使用](papers/logic-analyzer-protocol-debug.md) | 入门 | 逻辑分析仪, I2C, SPI, UART |
| 17 | [NB-IoT模组硬件集成与AT指令调试](papers/nbiot-module-hardware-integration.md) | 中级 | NB-IoT, LPWA, AT指令, 模组集成 |
| 18 | [示波器测量技术与IoT调试实践](papers/oscilloscope-measurement-techniques.md) | 入门 | 示波器, 探头, 触发, 纹波测量 |
| 19 | [MCU OTA固件更新机制与双Bank设计](papers/ota-firmware-update-mcu.md) | 中级 | OTA, 双Bank, 引导加载程序, 固件签名 |
| 20 | [NuttX POSIX兼容RTOS在IoT中的应用](papers/posix-rtos-nuttx-iot.md) | 中级 | NuttX, POSIX, RTOS, VFS |
| 21 | [IoT 实时操作系统对比：FreeRTOS vs Zephyr vs LiteOS vs TinyOS](papers/rtos-comparison.md) | 中级 | FreeRTOS, Zephyr, LiteOS, TinyOS |
| 22 | [RTOS进程间通信机制综述](papers/rtos-ipc-mechanisms-survey.md) | 中级 | FreeRTOS, IPC, 队列, 互斥锁 |
| 23 | [RTOS内存管理：内存池与堆分配器对比](papers/rtos-memory-management-pool-heap.md) | 中级 | 内存池, 堆分配, FreeRTOS, 碎片 |
| 24 | [RTOS电源管理框架与低功耗状态转换](papers/rtos-power-management-framework.md) | 进阶 | 电源管理, Tickless, 低功耗, FreeRTOS |
| 25 | [RTOS Tickless空闲模式实现与功耗收益](papers/rtos-tick-less-idle-mode.md) | 进阶 | Tickless, SysTick, 低功耗, FreeRTOS |
| 26 | [SD/eMMC嵌入式存储接口与文件系统选择](papers/sd-emmc-storage-embedded.md) | 中级 | SD卡, eMMC, FatFs, LittleFS |
| 27 | [频谱分析仪在射频调试与EMI预测试中的应用](papers/spectrum-analyzer-rf-debug.md) | 中级 | 频谱仪, EMI, 射频调试, RBW |
| 28 | [ThreadX/Azure RTOS在物联网中的应用与生态](papers/threadx-azure-rtos-iot.md) | 中级 | ThreadX, Azure RTOS, RTOS, NetX |
| 29 | [Wi-Fi模组AT固件接口与二次开发](papers/wifi-module-esp-at-firmware.md) | 入门 | ESP-AT, Wi-Fi模组, AT命令, UART |
| 30 | [Yocto与Buildroot嵌入式Linux构建系统对比](papers/yocto-buildroot-embedded-linux.md) | 中级 | Yocto, Buildroot, 嵌入式Linux, 根文件系统 |
| 31 | [Zephyr RTOS设备驱动模型与设备树](papers/zephyr-rtos-device-driver-model.md) | 中级 | Zephyr, 设备树, 驱动模型, RTOS |

### 3. 板级接口、工业总线与无线模组硬件（29 篇）

聚焦板级总线（I²C/SPI/UART/I²S/MIPI/USB）、工业现场总线（RS-485/CAN/CAN-FD/LIN/Modbus/EtherCAT/4–20 mA/IO-Link），以及无线射频模组与天线阻抗匹配硬件设计。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [4-20mA电流环在工业IoT中的信号传输](papers/4-20ma-current-loop-industrial.md) | 入门 | 4-20mA, 电流环, 工业传感, HART |
| 2 | [天线分集与MIMO在IoT设备中的应用](papers/antenna-diversity-mimo-iot.md) | 进阶 | MIMO, 天线分集, 多径衰落, 隔离度 |
| 3 | [天线阻抗匹配网络设计与Smith圆图](papers/antenna-impedance-matching-network.md) | 进阶 | 阻抗匹配, Smith圆图, S11, PI网络 |
| 4 | [BLE模组硬件设计：天线匹配与射频前端](papers/ble-module-hardware-design.md) | 中级 | BLE, 天线匹配, RF布局, VSWR |
| 5 | [CAN/LIN 总线在 IoT 中的应用](papers/can-lin-bus-iot.md) | 中级 | CAN, LIN, 工业总线, CAN FD |
| 6 | [蜂窝Cat.1/Cat.4模组硬件选型与集成](papers/cellular-cat1-cat4-module.md) | 中级 | LTE, Cat.1, Cat.4, 蜂窝模组 |
| 7 | [陶瓷贴片天线与PCB天线性能对比](papers/chip-antenna-vs-pcb-antenna.md) | 中级 | 芯片天线, PCB天线, IFA, PIFA |
| 8 | [GPS/GNSS定位模组硬件接口与精度分析](papers/gps-gnss-module-positioning.md) | 中级 | GNSS, GPS, NMEA, TTFF |
| 9 | [I2C总线协议深度解析：地址/时序/仲裁](papers/i2c-protocol-deep-dive.md) | 入门 | I2C, 开漏, 仲裁, 时钟拉伸 |
| 10 | [I3C下一代传感器总线协议技术分析](papers/i3c-next-gen-sensor-bus.md) | 进阶 | I3C, MIPI, 动态地址, IBI |
| 11 | [LoRa 芯片架构深度解析](papers/lora-chip-architecture.md) | 中级 | LoRa, CSS, SX1262, SX1276 |
| 12 | [LoRa模组SX1276寄存器配置与扩频参数](papers/lora-module-sx1276-register.md) | 中级 | SX1276, SX1278, LoRa, SF |
| 13 | [MEMS振荡器与石英晶振时钟源对比](papers/mems-oscillator-vs-quartz.md) | 中级 | MEMS振荡器, 石英晶振, 时钟, 频率稳定度 |
| 14 | [Modbus RTU/TCP在工业IoT中的协议分析](papers/modbus-rtu-tcp-industrial-iot.md) | 中级 | Modbus, RTU, TCP, 工业物联网 |
| 15 | [1-Wire协议与DS18B20温度传感器实战](papers/one-wire-protocol-ds18b20.md) | 入门 | 1-Wire, DS18B20, 温度传感器, 单总线 |
| 16 | [IoT设备PCB板载天线设计](papers/pcb-antenna-design-iot.md) | 中级 | PCB天线, IFA, PIFA, 阻抗匹配 |
| 17 | [物理不可克隆函数PUF设备指纹技术](papers/puf-physical-unclonable-function.md) | 进阶 | PUF, 硬件安全, 设备指纹, SRAM PUF |
| 18 | [射频能量采集整流天线设计与效率分析](papers/rf-energy-harvesting-rectenna.md) | 进阶 | 整流天线, RF能量采集, 整流, 阻抗匹配 |
| 19 | [SAW/BAW射频滤波器在IoT频段选择中的应用](papers/rf-filter-saw-baw-iot.md) | 进阶 | SAW, BAW, 射频滤波器, 共存 |
| 20 | [射频前端LNA/PA设计基础与指标](papers/rf-front-end-lna-pa-design.md) | 进阶 | LNA, PA, FEM, 噪声系数 |
| 21 | [RFID 感知识别技术综述](papers/rfid-sensing-survey.md) | 入门 | RFID, NFC, EPC Gen2, 反向散射 |
| 22 | [SDIO接口在无线模组通信中的应用](papers/sdio-interface-wireless-module.md) | 中级 | SDIO, Wi-Fi模组, CMD52, 吞吐量 |
| 23 | [舵机控制协议PWM/总线式在IoT中的对比](papers/servo-motor-control-protocol.md) | 入门 | 舵机, PWM, 总线舵机, Dynamixel |
| 24 | [SPI协议四种模式与时序参数详解](papers/spi-protocol-modes-timing.md) | 中级 | SPI, CPOL, CPHA, 时序 |
| 25 | [Sub-GHz无线模组CC1310硬件设计](papers/sub-ghz-module-cc1310-design.md) | 中级 | Sub-GHz, CC1310, TI, 射频硬件 |
| 26 | [UART与RS-232/RS-485物理层对比](papers/uart-rs232-rs485-comparison.md) | 入门 | UART, RS-232, RS-485, 串口 |
| 27 | [嵌入式USB OTG设备设计与角色切换](papers/usb-otg-embedded-device.md) | 中级 | USB, OTG, 嵌入式, 设备固件 |
| 28 | [超宽带UWB模组DW1000测距原理与硬件](papers/uwb-module-dw1000-ranging.md) | 中级 | UWB, DW1000, 测距, TWR |
| 29 | [Zigbee CC2530硬件设计与射频匹配](papers/zigbee-cc2530-hardware-design.md) | 中级 | Zigbee, CC2530, 802.15.4, 射频匹配 |

### 4. 模拟前端、运放与 ADC/DAC 信号链（26 篇）

聚焦传感器微弱信号调理（仪表放大器、跨阻放大器 TIA、电荷放大器、斩波稳零、比较器）、抗混叠滤波器、参考电压源、以及 SAR / Sigma-Delta ADC 采样与噪声校准。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [有源滤波器Butterworth与Chebyshev拓扑对比](papers/active-filter-butterworth-chebyshev.md) | 中级 | 有源滤波, Butterworth, Chebyshev, Sallen-Key |
| 2 | [ADC校准：失调误差与增益误差补偿](papers/adc-calibration-offset-gain-error.md) | 中级 | ADC校准, 失调误差, 增益误差, 两点校准 |
| 3 | [ADC基准电压源设计与温漂控制](papers/adc-reference-voltage-design.md) | 中级 | 基准电压, 带隙基准, 温漂, 串联基准 |
| 4 | [ADC分辨率/SNR/ENOB有效位数深度解析](papers/adc-resolution-snr-enob.md) | 中级 | ADC, SNR, ENOB, SINAD |
| 5 | [SAR ADC与Sigma-Delta ADC架构对比与选型](papers/adc-sar-vs-sigma-delta.md) | 中级 | SAR, Sigma-Delta, ADC选型, 过采样 |
| 6 | [抗混叠滤波器设计与截止频率选择](papers/anti-aliasing-filter-design.md) | 中级 | 抗混叠, 奈奎斯特, ADC, Sallen-Key |
| 7 | [电桥电路传感器激励与零点调整](papers/bridge-circuit-sensor-excitation.md) | 中级 | 惠斯通电桥, 激励, 零点调整, 比例测量 |
| 8 | [电荷放大器在压电传感器读出电路中的设计](papers/charge-amplifier-piezo-readout.md) | 中级 | 电荷放大器, 压电, 模拟前端, 振动传感 |
| 9 | [斩波稳定放大器消除低频噪声与失调](papers/chopper-stabilized-amplifier.md) | 进阶 | 斩波放大器, 失调电压, 1/f噪声, 自动调零 |
| 10 | [比较器电路在阈值检测与报警中的应用](papers/comparator-circuit-threshold-detection.md) | 入门 | 比较器, 阈值检测, 迟滞, 开漏输出 |
| 11 | [DAC在IoT音频输出与执行器控制中的应用](papers/dac-audio-output-iot.md) | 入门 | DAC, I2S, PWM, 音频输出 |
| 12 | [功能安全SIL等级在IoT传感器中的应用](papers/functional-safety-sil-iot.md) | 进阶 | 功能安全, SIL, IEC61508, SFF |
| 13 | [惯性导航 IMU 在 IoT 中的应用](papers/imu-inertial-navigation.md) | 中级 | IMU, MEMS, 传感器融合, 航位推算 |
| 14 | [仪表放大器INA在微弱信号测量中的应用](papers/instrumentation-amplifier-ina.md) | 中级 | 仪表放大器, INA, CMRR, 电桥测量 |
| 15 | [隔离放大器与光耦隔离在高压测量中的对比](papers/isolation-amplifier-optocoupler.md) | 中级 | 隔离放大器, 光耦, 电气隔离, 高压测量 |
| 16 | [称重传感器与HX711 ADC接口设计](papers/load-cell-hx711-interface.md) | 入门 | 称重传感器, HX711, 应变片, 惠斯通电桥 |
| 17 | [运算放大器在IoT传感器前端的选型要点](papers/op-amp-selection-iot-sensor.md) | 入门 | 运算放大器, 模拟前端, 低功耗, 轨到轨 |
| 18 | [光耦与数字隔离器对比选型](papers/optocoupler-digital-isolator-comparison.md) | 中级 | 光耦, 数字隔离器, 电气隔离, CMTI |
| 19 | [过采样与噪声整形提升ADC有效位数](papers/oversampling-noise-shaping-adc.md) | 中级 | 过采样, Sigma-Delta, 噪声整形, ENOB |
| 20 | [RTD/PT100温度传感器信号调理电路设计](papers/rtd-pt100-signal-conditioning.md) | 中级 | PT100, RTD, 信号调理, 恒流源 |
| 21 | [传感器数据融合卡尔曼滤波实现详解](papers/sensor-data-fusion-kalman-filter.md) | 进阶 | 卡尔曼滤波, 数据融合, EKF, IMU |
| 22 | [Sigma-Delta调制器在高精度传感器读出中的应用](papers/sigma-delta-modulator-sensor-readout.md) | 进阶 | Sigma-Delta, ADC, 过采样, 噪声整形 |
| 23 | [传感器信号调理放大与滤波电路设计](papers/signal-conditioning-amplifier-filter.md) | 中级 | 信号调理, 仪表放大器, 抗混叠, 滤波 |
| 24 | [应变片与惠斯通电桥测量电路](papers/strain-gauge-wheatstone-bridge.md) | 中级 | 应变片, 惠斯通电桥, 称重, 仪表放大器 |
| 25 | [跨阻放大器与光电二极管读出设计](papers/transimpedance-amplifier-photodiode.md) | 进阶 | 跨阻放大器, 光电二极管, TIA, 稳定性补偿 |
| 26 | [精密电压基准源设计与噪声分析](papers/voltage-reference-precision-design.md) | 进阶 | 电压基准, 带隙, 噪声, 温漂 |

### 5. 电源管理、PCB 版图、EMC 与可靠性工程（65 篇）

聚焦 Buck/Boost/LDO 供电、电池建模与 BMS/电量计、能量收集、高速 PCB 叠层与去耦接地、传导/辐射 EMI 与 ESD/浪涌防护，以及连接器、三防漆、外壳、热设计与可靠性认证。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [3D打印传感器外壳设计与快速原型](papers/3d-printed-sensor-enclosure.md) | 入门 | 3D打印, FDM, SLA, 传感器外壳 |
| 2 | [IoT设备加速寿命试验设计与数据分析](papers/accelerated-life-testing-iot.md) | 进阶 | ALT, 加速寿命试验, Arrhenius, Weibull |
| 3 | [电池电量计库仑计法与电压法对比](papers/battery-fuel-gauge-coulomb-counter.md) | 中级 | SOC, 库仑计, 电压法, Fuel Gauge |
| 4 | [IoT电池寿命估算模型与实测验证](papers/battery-life-estimation-model.md) | 中级 | 电池寿命, Peukert, 功耗模型, PPK2 |
| 5 | [IoT 设备电池管理系统 BMS](papers/battery-management-bms.md) | 中级 | BMS, SoC, SoH, 锂离子 |
| 6 | [电化学生物传感器在IoT健康监测中的应用](papers/biosensor-electrochemical-iot.md) | 进阶 | 生物传感器, 电化学, AFE, CGM |
| 7 | [IoT设备BOM成本优化策略与替代选型](papers/bom-cost-optimization-iot.md) | 中级 | BOM, 成本优化, 供应链, DFA |
| 8 | [Boost升压转换器在能量采集中的应用](papers/boost-converter-energy-harvesting.md) | 中级 | Boost, 能量采集, 冷启动, MPPT |
| 9 | [Buck降压转换器在IoT设备中的设计要点](papers/buck-converter-design-iot.md) | 中级 | Buck, 降压转换器, 轻载效率, EMI |
| 10 | [IoT设备线束设计与连接可靠性](papers/cable-harness-design-iot.md) | 中级 | 线束, 连接器, 压接, 屏蔽 |
| 11 | [CE/FCC认证对IoT硬件设计的要求](papers/ce-fcc-certification-iot.md) | 入门 | CE, FCC, RED, EMC |
| 12 | [传导EMI滤波器设计：共模/差模抑制](papers/conducted-emi-filter-design.md) | 中级 | 传导EMI, 共模, 差模, CISPR |
| 13 | [三防漆在IoT户外设备中的防护应用](papers/conformal-coating-iot-protection.md) | 入门 | 三防漆, 共形涂层, PCB防护, 派瑞林 |
| 14 | [恶劣环境IoT设备连接器选型指南](papers/connector-selection-iot-harsh-env.md) | 入门 | 连接器, IP防护, M12, 恶劣环境 |
| 15 | [腐蚀传感器在结构健康监测IoT中的应用](papers/corrosion-sensor-structural-health.md) | 中级 | 腐蚀监测, ER传感器, LPR, 结构健康监测 |
| 16 | [晶振选型：频率精度/温度稳定性/功耗](papers/crystal-oscillator-selection-iot.md) | 中级 | 晶振, TCXO, 负载电容, RTC |
| 17 | [去耦电容选型与PCB放置策略](papers/decoupling-capacitor-placement.md) | 入门 | 去耦电容, PDN, MLCC, ESL |
| 18 | [元器件降额使用与可靠性提升](papers/derating-component-reliability.md) | 中级 | 降额, 可靠性, 结温, MLCC |
| 19 | [电化学气体传感器工作原理与寿命管理](papers/electrochemical-gas-sensor-principle.md) | 中级 | 电化学传感器, 恒电位仪, TIA, 气体检测 |
| 20 | [IoT设备EMC电磁兼容性基础与标准](papers/emc-fundamentals-iot-device.md) | 入门 | EMC, EMI, EMS, CISPR32 |
| 21 | [EMI屏蔽与机壳设计减少辐射发射](papers/emi-shielding-enclosure-design.md) | 中级 | EMI屏蔽, 法拉第笼, 屏蔽效能, 导电衬垫 |
| 22 | [IoT 能量收集技术](papers/energy-harvesting-iot.md) | 进阶 | 能量收集, 光伏, 热电, 压电 |
| 23 | [电子纸E-Paper显示在低功耗IoT中的应用](papers/epaper-display-iot-low-power.md) | 中级 | 电子纸, E-Paper, 电泳显示, 低功耗 |
| 24 | [ESD静电防护电路设计与TVS选型](papers/esd-protection-circuit-design.md) | 入门 | ESD, TVS, IEC61000-4-2, HBM |
| 25 | [事件相机DVS在IoT低功耗视觉中的应用](papers/event-camera-dvs-iot.md) | 进阶 | 事件相机, DVS, 神经形态, 低功耗视觉 |
| 26 | [柔性PCB与刚柔结合板在IoT可穿戴中的应用](papers/flexible-pcb-rigid-flex-iot.md) | 中级 | 柔性PCB, 刚柔结合, PI, 可穿戴 |
| 27 | [MEMS 热式流量传感器微结构与响应特性](papers/flow-sensor-mems-thermal.md) | 进阶 | MEMS, 热式流量, 量热式, 热电堆 |
| 28 | [红外热电堆传感器非接触测温技术](papers/infrared-thermopile-sensor.md) | 中级 | 热电堆, 红外测温, 非接触温度, 发射率 |
| 29 | [IP防护等级与IoT设备外壳设计](papers/ip-rating-enclosure-design-iot.md) | 入门 | IP防护, 外壳设计, 密封, IEC-60529 |
| 30 | [LDO与DC-DC电源转换器效率对比与选型](papers/ldo-vs-dcdc-power-supply.md) | 入门 | LDO, DC-DC, 降压转换, 电源效率 |
| 31 | [IoT设备漏电流控制与PCB设计注意事项](papers/leakage-current-reduction-iot.md) | 中级 | 漏电流, 低功耗, GPIO配置, 负载开关 |
| 32 | [锂电池CC-CV充电曲线与充电IC设计](papers/lithium-battery-charging-profile.md) | 中级 | 锂电池, CC-CV, 充电IC, NTC |
| 33 | [低噪声模拟信号PCB布局设计规则](papers/low-noise-pcb-layout-analog.md) | 进阶 | 低噪声, 模拟PCB, 地平面, 屏蔽 |
| 34 | [IoT 低功耗设计模式](papers/low-power-design-patterns.md) | 中级 | 低功耗, 休眠, 占空比, DVFS |
| 35 | [MEMS气压计高度测量原理与温度补偿](papers/mems-barometric-pressure-altimeter.md) | 中级 | 气压计, 高度计, MEMS, 温度补偿 |
| 36 | [MEMS压电能量采集器微型化设计](papers/mems-energy-harvester-piezo.md) | 进阶 | 压电, 能量采集, MEMS, 悬臂梁 |
| 37 | [MEMS器件封装技术与可靠性测试](papers/mems-packaging-reliability.md) | 进阶 | MEMS封装, 可靠性, 晶圆级封装, 气密性 |
| 38 | [微流控传感器在IoT健康检测中的前沿](papers/microfluidic-sensor-iot-health.md) | 进阶 | 微流控, 生物传感, 电化学, 可穿戴健康 |
| 39 | [MOSFET开关电路在IoT负载控制中的设计](papers/mosfet-switching-circuit-iot.md) | 中级 | MOSFET, 低边开关, 高边开关, 栅极驱动 |
| 40 | [IoT设备MTBF可靠性预测方法](papers/mtbf-reliability-prediction-iot.md) | 中级 | MTBF, 可靠性, 失效率, Arrhenius |
| 41 | [IoT设备PCB设计基础：布局布线规则](papers/pcb-design-basics-iot.md) | 入门 | PCB布局, 布线规则, 地平面, 去耦 |
| 42 | [PCB可制造性设计DFM检查清单](papers/pcb-dfm-design-for-manufacturing.md) | 入门 | DFM, 可制造性, 线宽间距, 钢网 |
| 43 | [PCB地平面分割与混合信号接地策略](papers/pcb-ground-plane-partitioning.md) | 中级 | 地平面, 混合信号, 回流路径, ADC接地 |
| 44 | [PCB高速信号布线与阻抗控制](papers/pcb-high-speed-signal-routing.md) | 中级 | 高速布线, 差分对, 阻抗控制, 端接 |
| 45 | [PCB叠层设计与阻抗控制](papers/pcb-stackup-layer-design.md) | 中级 | 叠层, 阻抗控制, 微带线, 带状线 |
| 46 | [PCB热设计与散热管理](papers/pcb-thermal-management.md) | 中级 | 热设计, 热阻, 热过孔, 降额 |
| 47 | [集成PMIC电源管理芯片选型与设计](papers/pmic-integrated-power-management.md) | 中级 | PMIC, 电源管理, Buck, LDO |
| 48 | [电源门控与时钟门控低功耗技术详解](papers/power-gating-clock-gating-techniques.md) | 进阶 | 电源门控, 时钟门控, 低功耗, UPF |
| 49 | [电源完整性PDN设计与去耦网络分析](papers/power-integrity-pdn-design.md) | 进阶 | PDN, 电源完整性, 去耦电容, 目标阻抗 |
| 50 | [功耗分析仪在IoT设备电流测量中的应用](papers/power-profiler-current-measurement.md) | 中级 | 功耗分析, 电流测量, PPK, Joulescope |
| 51 | [多路电源上电时序设计与保护](papers/power-sequencing-multi-rail.md) | 中级 | 上电时序, 多电源轨, 闩锁, 电源监控 |
| 52 | [辐射发射降低：走线/接地/屏蔽综合策略](papers/radiated-emission-reduction.md) | 进阶 | 辐射发射, EMC, 屏蔽, 接地 |
| 53 | [抗辐射加固传感器在极端环境IoT中的设计](papers/radiation-hardened-sensor-iot.md) | 进阶 | 抗辐射, TID, SEE, 加固 |
| 54 | [继电器与固态继电器在IoT控制中的选型](papers/relay-solid-state-relay-iot.md) | 入门 | 继电器, 固态继电器, SSR, 强电控制 |
| 55 | [安全芯片SE在IoT身份认证中的应用](papers/secure-element-se-iot.md) | 进阶 | Secure Element, 设备身份, 证书, SE050 |
| 56 | [传感器老化漂移补偿与在线校准策略](papers/sensor-aging-drift-compensation.md) | 进阶 | 老化, 漂移补偿, 在线校准, 电化学传感器 |
| 57 | [SoC电源域划分与低功耗架构](papers/soc-power-domain-design.md) | 进阶 | 电源域, Power Gating, SoC, 低功耗 |
| 58 | [太阳能采集MPPT算法与IoT节点集成](papers/solar-energy-harvesting-mppt.md) | 中级 | MPPT, 太阳能, 能量采集, 冷启动 |
| 59 | [超级电容在IoT能量缓冲中的应用](papers/supercapacitor-iot-energy-buffer.md) | 中级 | 超级电容, 能量缓冲, 脉冲负载, 混合储能 |
| 60 | [IoT硬件可测试性设计DFT与测试点布局](papers/testability-design-iot-hardware.md) | 中级 | DFT, 测试点, ICT, JTAG |
| 61 | [热电偶类型与测温原理及冷端补偿](papers/thermocouple-types-principles.md) | 中级 | 热电偶, 冷端补偿, 测温, K型 |
| 62 | [温差发电能量采集与IoT节点供电](papers/thermoelectric-energy-harvesting.md) | 中级 | 温差发电, TEG, 塞贝克, 能量采集 |
| 63 | [压电振动能量采集原理与IoT供电](papers/vibration-energy-harvesting-piezo.md) | 中级 | 压电, 振动能量采集, 谐振, IoT供电 |
| 64 | [无线唤醒与LPWAN低功耗接收技术](papers/wake-on-radio-lpwan.md) | 进阶 | 无线唤醒, WoR, LPWAN, 低功耗接收 |
| 65 | [物联网设备无线充电技术与线圈设计](papers/wireless-charging-iot.md) | 中级 | 无线充电, Qi, 感应耦合, 线圈设计 |

### 6. 传感器物理与执行器驱动（72 篇）

聚焦 MEMS 惯性/气压/声学、温湿度/气体/水质/光学/视觉、超声波/毫米波/LiDAR、电流/压力/应变/腐蚀等物理传感机理，以及电机、电磁阀、LED 恒流等执行器驱动电路。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [声学传感网络：从MEMS麦克风阵列到边缘音频智能](papers/acoustic-sensor-networks.md) | 中级 | MEMS麦克风, 波束成形, TDOA, 声学事件检测 |
| 2 | [环境光传感器ALS在IoT设备中的集成](papers/ambient-light-sensor-als.md) | 入门 | ALS, 环境光, 光谱匹配, lux |
| 3 | [车规级传感器技术向IoT的迁移与复用](papers/automotive-sensor-iot-crossover.md) | 中级 | 车规, AEC-Q100, 传感器迁移, MEMS |
| 4 | [电容式液位传感器原理与防腐设计](papers/capacitive-level-sensor-liquid.md) | 入门 | 电容传感, 液位, 介电常数, 防腐 |
| 5 | [电容式触摸传感器设计与抗干扰](papers/capacitive-touch-sensor-design.md) | 中级 | 电容触摸, 自电容, 互电容, 人机界面 |
| 6 | [颜色传感器TCS34725原理与光谱响应分析](papers/color-sensor-tcs34725.md) | 入门 | TCS34725, 颜色传感, RGBC, 色温 |
| 7 | [科里奥利质量流量计工作原理与精度分析](papers/coriolis-mass-flowmeter.md) | 进阶 | 科里奥利, 质量流量, 密度测量, 过程仪表 |
| 8 | [电流采样电阻与分流器精密电流测量](papers/current-sense-resistor-shunt.md) | 中级 | 电流采样, 分流器, 开尔文连接, 高侧采样 |
| 9 | [数字孪生驱动的传感器校准：从物理模型到在线自适应](papers/digital-twin-sensor-calibration.md) | 中级 | 数字孪生, 传感器校准, 漂移, PINN |
| 10 | [传感器节点占空比策略与寿命估算](papers/duty-cycling-sensor-node.md) | 中级 | 占空比, 低功耗, 电池寿命, LoRa |
| 11 | [DVFS动态电压频率调节在IoT节点中的实现](papers/dynamic-voltage-frequency-scaling.md) | 进阶 | DVFS, 动态功耗, 电压频率调节, STM32 |
| 12 | [涡流传感器接近检测与金属识别](papers/eddy-current-sensor-proximity.md) | 中级 | 涡流传感, 电感式接近开关, LDC, 金属识别 |
| 13 | [电磁超声换能器EMAT在无损检测IoT中的应用](papers/electromagnetic-acoustic-transducer.md) | 进阶 | EMAT, 无损检测, 洛伦兹力, 磁致伸缩 |
| 14 | [电磁流量计传感器原理与工业IoT集成](papers/electromagnetic-flowmeter-sensor.md) | 中级 | 电磁流量计, 法拉第定律, 脉冲直流励磁, Modbus |
| 15 | [IoT硬件环境试验：温度/湿度/振动/盐雾](papers/environmental-testing-iot-hardware.md) | 中级 | 环境试验, IEC60068, 温湿度, 振动 |
| 16 | [IoT硬件失效模式分析FMEA方法](papers/failure-mode-analysis-fmea-iot.md) | 中级 | FMEA, DFMEA, RPN, 可靠性 |
| 17 | [光纤传感器在工业IoT温度/应变测量中的应用](papers/fiber-optic-sensor-iot.md) | 进阶 | 光纤传感, FBG, DTS, 布里渊 |
| 18 | [柔性电子与 IoT 融合：从可弯曲基底到可穿戴传感贴片](papers/flexible-electronics-iot.md) | 中级 | 柔性电子, 印刷电子, 可穿戴, OTFT |
| 19 | [气体传感器阵列与电子鼻](papers/gas-sensor-arrays.md) | 中级 | 电子鼻, 气体传感器阵列, MOX, 模式识别 |
| 20 | [电容式与电阻式湿度传感器对比](papers/humidity-sensor-capacitive-resistive.md) | 入门 | 湿度传感器, 电容式, 电阻式, RH |
| 21 | [IoT系统软硬件协同设计方法论](papers/hw-sw-codesign-iot-system.md) | 中级 | 软硬件协同设计, HAL, 架构划分, SystemC |
| 22 | [CMOS图像传感器在IoT视觉应用中的选型](papers/image-sensor-cmos-iot-vision.md) | 中级 | CMOS, 图像传感器, MIPI-CSI-2, DVP |
| 23 | [倾角传感器倾斜测量原理与MEMS实现](papers/inclination-sensor-tilt-measurement.md) | 中级 | 倾角传感器, MEMS加速度计, 倾斜测量, 校准 |
| 24 | [LED恒流驱动电路设计与调光方案](papers/led-driver-circuit-constant-current.md) | 入门 | LED驱动, 恒流源, PWM调光, 开关驱动 |
| 25 | [激光雷达ToF测距原理与点云生成](papers/lidar-sensor-tof-principles.md) | 中级 | LiDAR, ToF, 点云, SPAD |
| 26 | [LVDT差动变压器位移传感器原理与应用](papers/lvdt-displacement-sensor.md) | 中级 | LVDT, 位移传感器, 差动变压器, 解调 |
| 27 | [TMR与GMR磁阻传感器技术对比](papers/magnetoresistive-sensor-tmr-gmr.md) | 进阶 | TMR, GMR, AMR, 磁阻 |
| 28 | [MEMS加速度计ADXL345原理与运动检测](papers/mems-accelerometer-adxl345.md) | 入门 | ADXL345, MEMS, 加速度计, 运动检测 |
| 29 | [MEMS传感器制造工艺：体硅与表面微加工](papers/mems-fabrication-process-survey.md) | 进阶 | MEMS, 体硅微加工, 表面微加工, DRIE |
| 30 | [MEMS 陀螺仪零偏漂移补偿算法](papers/mems-gyroscope-drift-compensation.md) | 进阶 | 陀螺仪, 零偏, 漂移补偿, 卡尔曼滤波 |
| 31 | [MEMS 麦克风芯片设计与声学性能指标](papers/mems-microphone-design.md) | 进阶 | MEMS麦克风, SNR, AOP, PDM |
| 32 | [MEMS 传感器技术综述](papers/mems-sensors-survey.md) | 中级 | MEMS, IMU, 加速度计, 陀螺仪 |
| 33 | [毫米波雷达感知技术：从 FMCW 原理到 4D 成像雷达](papers/mmwave-radar-sensing.md) | 中级 | 毫米波雷达, FMCW, 点云, 手势识别 |
| 34 | [模型压缩：剪枝与知识蒸馏在边缘部署中的对比](papers/model-compression-pruning-distillation.md) | 进阶 | 模型压缩, 剪枝, 知识蒸馏, 边缘AI |
| 35 | [金属氧化物半导体气体传感器选择性改进](papers/mox-metal-oxide-gas-sensor.md) | 中级 | MOX, 气体传感器, 电子鼻, 温度调制 |
| 36 | [多传感器融合技术综述](papers/multi-sensor-fusion.md) | 中级 | 传感器融合, 卡尔曼滤波, 互补滤波, IMU |
| 37 | [万用表高级测量：真有效值/温度/频率](papers/multimeter-advanced-measurement.md) | 入门 | 万用表, 真有效值, True RMS, 频率测量 |
| 38 | [NDIR 红外 CO2 传感器光路设计与标定](papers/ndir-co2-sensor-design.md) | 中级 | NDIR, CO2, 红外传感, Beer-Lambert |
| 39 | [NTC热敏电阻线性化方法与查表算法](papers/ntc-thermistor-linearization.md) | 中级 | NTC, 热敏电阻, Steinhart-Hart, 查表 |
| 40 | [OLED显示屏SSD1306驱动接口与图形库](papers/oled-display-ssd1306-interface.md) | 入门 | OLED, SSD1306, I2C, SPI |
| 41 | [光电传感器在 IoT 中的应用](papers/optical-sensors-iot.md) | 中级 | 光电传感器, ToF, LiDAR, PPG |
| 42 | [PM2.5颗粒物传感器原理与精度校正](papers/particulate-matter-pm25-sensor.md) | 中级 | PM2.5, 激光散射, 空气质量, 传感器校准 |
| 43 | [光电二极管与光电晶体管对比选型](papers/photodiode-phototransistor-comparison.md) | 入门 | 光电二极管, 光电晶体管, 跨阻放大器, 光谱响应 |
| 44 | [压电振动传感器与预测性维护](papers/piezoelectric-vibration-sensor.md) | 中级 | 压电, 振动传感器, IEPE, FFT |
| 45 | [灌封材料在传感器防护中的选型与工艺](papers/potting-compound-sensor-protection.md) | 中级 | 灌封, 环氧树脂, 硅胶, 聚氨酯 |
| 46 | [压阻式压力传感器工作原理与MEMS制造](papers/pressure-sensor-piezoresistive.md) | 中级 | 压阻效应, 压力传感器, MEMS, 惠斯通电桥 |
| 47 | [IoT硬件原型到量产的设计检查清单](papers/prototype-to-production-checklist.md) | 中级 | 量产, DFM, DFT, 认证 |
| 48 | [PWM电机控制在嵌入式IoT执行器中的应用](papers/pwm-motor-control-embedded.md) | 入门 | PWM, 电机控制, 占空比, H桥 |
| 49 | [雷达手势识别传感器硬件与算法概述](papers/radar-gesture-recognition-sensor.md) | 进阶 | 毫米波雷达, 手势识别, FMCW, 60GHz |
| 50 | [FMCW雷达液位传感器在工业IoT中的应用](papers/radar-level-sensor-fmcw.md) | 进阶 | FMCW, 雷达液位, 工业IoT, 拍频 |
| 51 | [电阻式触摸屏接口电路与控制器](papers/resistive-touch-panel-interface.md) | 入门 | 电阻触摸屏, ITO, ADC, 触摸控制器 |
| 52 | [反接保护与过压保护电路设计](papers/reverse-polarity-protection-circuit.md) | 入门 | 反接保护, MOSFET, TVS, 过压保护 |
| 53 | [RTC实时时钟芯片选型与时间同步](papers/rtc-real-time-clock-design.md) | 入门 | RTC, 时间同步, NTP, 低功耗 |
| 54 | [传感器校准：多项式拟合与查找表方法](papers/sensor-calibration-polynomial-fit.md) | 中级 | 校准, 多项式拟合, 查找表, NTC |
| 55 | [传感器故障检测与隔离FDI方法](papers/sensor-fault-detection-isolation.md) | 进阶 | FDI, 故障检测, 故障隔离, 冗余 |
| 56 | [传感器Hub芯片概念与架构分析](papers/sensor-hub-concept-architecture.md) | 中级 | 传感器Hub, 常开感知, IMU, FIFO |
| 57 | [传感器网络硬件级时间同步PPS/PTP](papers/sensor-network-time-sync-hardware.md) | 进阶 | 时间同步, PPS, PTP, IEEE 1588 |
| 58 | [传感器自测试与自动诊断功能实现](papers/sensor-self-test-auto-diagnosis.md) | 中级 | 自测试, BIST, 诊断覆盖率, 功能安全 |
| 59 | [高速信号完整性与串扰分析](papers/signal-integrity-crosstalk.md) | 进阶 | 信号完整性, 串扰, 阻抗控制, 高速PCB |
| 60 | [SMT与通孔装配工艺在IoT硬件中的选择](papers/smt-through-hole-assembly.md) | 入门 | SMT, 通孔, DFM, 装配工艺 |
| 61 | [土壤湿度传感器类型与农业IoT选型](papers/soil-moisture-sensor-comparison.md) | 中级 | 土壤湿度, 电容式传感器, TDR, 农业IoT |
| 62 | [电磁阀驱动电路设计与反向电动势保护](papers/solenoid-valve-driver-circuit.md) | 中级 | 电磁阀, 续流二极管, 反向电动势, PWM保持 |
| 63 | [步进电机驱动器在IoT精密控制中的应用](papers/stepper-motor-driver-iot.md) | 中级 | 步进电机, 驱动器, 细分, STEP/DIR |
| 64 | [开关电容电路在传感器接口中的应用](papers/switched-capacitor-circuit-sensor.md) | 进阶 | 开关电容, CDC, 相关双采样, MEMS读出 |
| 65 | [系统级模块SoM在IoT产品快速落地中的应用](papers/system-on-module-som-design.md) | 中级 | SoM, 载板, 快速上市, 认证 |
| 66 | [触觉传感技术与 IoT 应用](papers/tactile-sensing-iot.md) | 中级 | 触觉传感, 电子皮肤, 压阻, 电容触觉 |
| 67 | [ToF深度传感器VL53L1X原理与应用](papers/tof-depth-sensor-vl53l1x.md) | 中级 | ToF, VL53L1X, 飞行时间, 测距 |
| 68 | [磁致伸缩扭矩传感器原理与工业IoT应用](papers/torque-sensor-magnetostrictive.md) | 进阶 | 扭矩传感, 磁致伸缩, 工业IoT, 非接触 |
| 69 | [超声波测距原理与IoT应用设计](papers/ultrasonic-distance-measurement.md) | 入门 | 超声波, 测距, 液位, 回波 |
| 70 | [紫外线指数传感器原理与户外IoT应用](papers/uv-index-sensor-iot.md) | 入门 | 紫外线, UV指数, 光电传感, 可穿戴 |
| 71 | [水质传感器阵列与多参数监测系统](papers/water-quality-sensor-array.md) | 中级 | 水质监测, 多参数, pH, 电导率 |
| 72 | [可穿戴传感器系统](papers/wearable-sensors.md) | 中级 | 可穿戴, PPG, IMU, 生物传感 |

### 7. 端侧 AI 硬件与专用计算（15 篇）

聚焦 TinyML 在 KB 级 SRAM MCU 上的 INT8 量化部署、Edge TPU / 微型 NPU / FPGA / DSP 硬件加速对比，以及事件驱动的神经形态感知与计算。

| # | 专题 | 难度 | 关键词 |
| :---: | :--- | :---: | :--- |
| 1 | [Google Coral Edge TPU硬件集成与模型部署](papers/coral-edge-tpu-integration.md) | 中级 | Coral, Edge-TPU, TFLite, INT8量化 |
| 2 | [边缘AI加速器NPU芯片对比：K210/V831/BL808](papers/edge-ai-npu-comparison.md) | 中级 | NPU, K210, V831, BL808 |
| 3 | [边缘 AI 加速器对比：Edge TPU vs NPU vs GPU](papers/edge-tpu-benchmark.md) | 进阶 | Edge-TPU, NPU, Jetson, MLPerf |
| 4 | [FPGA Verilog HDL基础与IoT外设实现](papers/fpga-hdl-verilog-basics-iot.md) | 入门 | FPGA, Verilog, HDL, UART |
| 5 | [FPGA 在 IoT 边缘加速中的应用](papers/fpga-iot-acceleration.md) | 中级 | FPGA, 边缘加速, HLS, 实时处理 |
| 6 | [FPGA部分重配置在自适应IoT系统中的应用](papers/fpga-partial-reconfiguration.md) | 进阶 | 部分重配置, DFX, FPGA, 自适应系统 |
| 7 | [FPGA软核处理器Nios II/MicroBlaze对比](papers/fpga-soft-processor-nios-microblaze.md) | 进阶 | 软核, Nios, MicroBlaze, RISC-V |
| 8 | [FPGA与ASIC在IoT加速中的成本性能对比](papers/fpga-vs-asic-iot-acceleration.md) | 进阶 | FPGA, ASIC, 成本模型, NRE |
| 9 | [Lattice iCE40超低功耗FPGA在IoT中的应用](papers/lattice-ice40-low-power-fpga.md) | 中级 | iCE40, FPGA, 低功耗, IceStorm |
| 10 | [神经网络INT8量化在边缘设备上的实现](papers/neural-network-quantization-int8.md) | 进阶 | INT8量化, PTQ, QAT, TFLite |
| 11 | [神经形态感知与计算](papers/neuromorphic-sensing.md) | 进阶 | 神经形态, SNN, DVS, Loihi |
| 12 | [NVIDIA Jetson Nano/Orin在IoT边缘推理中的定位](papers/nvidia-jetson-nano-orin-iot.md) | 中级 | Jetson, 边缘AI, TensorRT, Orin |
| 13 | [TinyML振动异常检测在预测性维护中的应用](papers/tinyml-anomaly-detection-vibration.md) | 中级 | TinyML, 异常检测, 振动, 预测性维护 |
| 14 | [TinyML关键词唤醒在MCU上的实现](papers/tinyml-keyword-spotting-mcu.md) | 中级 | 关键词唤醒, TinyML, KWS, MEMS麦克风 |
| 15 | [TinyML在微控制器上的部署实践](papers/tinyml-mcu-deployment.md) | 中级 | TinyML, MCU部署, 边缘推理, 量化 |

## 与其他层的关系

- **向上连接 [第二层：无线接入](../connectivity/index.md) 与 [第三层：网络协议](../network/index.md)**：感知层采集的物理量与本地状态经由板级总线和射频前端交给 L2 无线链路与 L3 网络协议栈上报。
- **协同 [第四层：计算平台](../computing/index.md) 与 [第五层：边缘智能](../intelligence/index.md)**：端侧 TinyML、微型 NPU 与异构 SoC 在硬件层完成预处理与轻量推理，降低回传带宽与云端计算成本。
- **贯穿 [第六层：安全与隐私](../security/index.md)**：硬件信任根（TRNG、HSM、ARM TrustZone、安全启动 Bootloader）是全栈设备身份认证、密钥隔离与防篡改的物理底座。
- **支撑 [第七层：综合应用](../applications/index.md) 与 [第八层：前沿方向](../frontier/index.md)**：传感精度、供电寿命、工业总线抗干扰与防爆/防护等级直接决定了行业应用的可部署边界，也为无电池感知与神经形态计算等前沿方向提供硬件基石。
