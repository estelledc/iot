---
schema_version: '1.0'
id: firmware-security
title: IoT固件安全分析：从提取到防护的全链路
layer: 6
content_type: technical_analysis
difficulty: advanced
reading_time: 30
prerequisites:
  - secure-boot-root-of-trust
  - ota-secure-update
  - sbom-software-supply-chain
tags:
- 固件安全
- 逆向工程
- 安全启动
- OTA
- Fuzzing
- SBOM
- MCUboot
- 漏洞分析
---
# IoT固件安全分析：从提取到防护的全链路

一台智能路由器、工业协议转换网关或安防 NVR 的全部软件资产——从引导加载程序（U-Boot / MCUboot）、裁剪版 Linux 内核或 RTOS、C 语言编写的嵌入式 Web/MQTT 守护进程，到出厂默认配置甚至意外遗留的云端通信私钥——全都打包在一份 **$2\text{--}64\text{ MB}$ 的 Flash 固件二进制镜像**中。

与每日自动更新的云端微服务不同，许多物联网芯片供应商提供的底层 BSP SDK（如十年未升级的旧版 Linux 内核、`uClibc` 与 `OpenSSL`）在多代下游 OEM 产品中被反复静态拷贝[2]。一旦攻击者通过 SPI 编程器拆读芯片或截获未加密升级包，在一台样机上逆向挖出一条硬编码静态密钥或未鉴权 CGI 命令注入，就能直接将其转化为横扫现网数万台同源设备的蠕虫载荷。掌握固件从**物理提取、熵扫描解包、重托管动态仿真（Rehosting）到精确外设模糊测试（Fuzzing）与量产加固**的全链路，是物联网安全攻防的基本功。

## 一、物理与网络固件提取链路及板级防御边界

拿到待测固件镜像是切入静态与动态审计的第一步，工程现场存在四级提取通道与对应的硬件封堵门槛：

```
[1. 官网/抓包 OTA] ──(若明文 HTTP 或未加密包)──► 零成本直接取得完整 .bin 升级包
[2. PCB 板载 UART] ──(115200 8N1 接 TX/RX/GND)──► 中断 U-Boot bootdelay 导出 Flash 或直接进 root shell
[3. SWD / JTAG 口] ──(ST-Link/J-Link + OpenOCD)─► 若未烧断读保护熔丝 (RDP Level 0) 直接 dump 片内 Flash
[4. 外挂 SPI Flash] ─(SOIC-8 夹具 / 热风枪吹下)─► CH341A/FT2232H 读取 8MB-32MB NOR Flash 完整原始字节流
```

- **外挂 Flash 的天然暴露面**：绝大多数跑嵌入式 Linux 的 SoC（MIPS / ARM Cortex-A）自身没有大容量片内 Flash，固件明文存储在一颗 8 引脚的 SPI NOR Flash 或 NAND 芯片中。即使彻底封死了 UART 和 JTAG，攻击者花 5 分钟夹上编程器就能把整颗芯片按字节完整拷走——**除非启用 SoC 硬件级片外闪存实时解密引擎（OTFAD / Inline Flash Encryption，且解密根密钥由片内 eFuse 或 SRAM PUF 锁定），否则任何存放在外挂 Flash 里的固件代码与静态凭证在物理接触者面前完全透明**。
- **片内 MCU Flash 的读保护与毛刺绕过**：Cortex-M 微控制器虽将代码存于片内 Flash 并提供读出保护级别（如 STM32 RDP Level 1 锁调试读但允许全片擦除降级，**RDP Level 2 永久物理熔断调试接口**），但历史多次实证表明（如 Obermaier 等针对多款 MCU 的电压毛刺研究），停留在 Level 1 的芯片常可被 Bootloader 串口读命令加微秒级电源电压毛刺逐字撬出固件，量产固件必须启用不可逆的最高锁定级别或硬件 TrustZone 读出隔离。

## 二、固件二进制解包与香农信息熵（Shannon Entropy）定量判别

从 SPI Flash 读回一团无文件扩展名的 `16 MB` 原始二进制 `dump.bin` 后，第一步是用**滑动窗口香农信息熵扫描**判断镜像究竟是明文架构代码、标准压缩文件系统，还是已被高强度分组密码全盘加密！

对长度为 $W$（常用滑动窗口 $W = 1024$ 或 $4096\text{ Bytes}$）的字节块统计 $256$ 种字节取值 $i \in \{0, \dots, 255\}$ 的经验频率 $p_i = \frac{c_i}{W}$，按以 $2$ 为底的对数计算每字节香农熵 $H(X) \in [0, 8]\text{ bits/Byte}$：

$$H(X) = -\sum_{i=0}^{255} p_i \log_2 p_i \qquad (\text{约定 } 0 \log_2 0 = 0)$$

### 算例与字节统计特征：如何一秒区分“LZMA 压缩”与“AES 密文”？
初学者常误以为“熵接近 $8.0$ 就一定是加密了无法解包”。实际上，高压缩率的 `SquashFS (XZ/LZMA)` 与 `AES-CTR/CBC` 密文在宏观滑动熵曲线上都会飙升到 **$7.95\text{--}7.999\text{ bits/Byte}$**，必须结合**魔数（Magic Bytes）头偏移与卡方均匀度检验（$\chi^2$ Test）**精确区分：

| 固件闪存分区段典型地址（以 $16\text{ MB}$ 路由器为例） | 存储内容实质 | 实测字节熵 $H(X)$ 量级 | 二进制结构识别指纹（`binwalk` / 卡方特征） |
| --- | --- | ---: | --- |
| `0x000000 – 0x03FFFF` ($256\text{ KB}$) | U-Boot 裸机指令 + 环境变量 | $5.2 \sim 6.4\text{ bits/B}$ | 大量重复寄存器序言（如 ARM 小端函数头 `0xE92D`）与 ASCII 字符串 |
| `0x040000 – 0x04FFFF` ($64\text{ KB}$) | 未写入的擦除态 NOR Flash 空区 | $\mathbf{0.00\text{ bits/B}}$ | 全 `0xFF`（$p_{255} = 1.0 \implies H = -1\log_2 1 = 0$） |
| `0x050000 – 0x24FFFF` ($2\text{ MB}$) | `uImage` + LZMA 压缩 Linux 内核 | $7.92 \sim 7.98\text{ bits/B}$ | 起始处含明文 64B `uImage` 头（魔数 `0x27051956`）及 LZMA 字典属性头 `0x5D 0x00 0x00` |
| `0x250000 – 0xEFFFFF` ($\sim 12.7\text{ MB}$) | SquashFS 只读根文件系统 | $7.94 \sim 7.99\text{ bits/B}$ | 起始魔数 `hsqs`（小端 `0x73717368`），尾部带 `0xFF` 扇区对齐填充 |
| 全分区加密固件（如 AES-128-CBC） | 真加密密文负载 | **$> 7.998\text{ bits/B}$** | **无任何压缩格式头魔数**，且 $4\text{ KB}$ 块字节频数卡方统计量 $\chi^2 = \sum_{i=0}^{255}\frac{(c_i - W/256)^2}{W/256}$ 稳定落在自由度 $255$ 均匀分布区间 $[210, 300]$ 内（压缩流因帧尾控制标记常令 $\chi^2 > 500$） |

解出 SquashFS 文件系统后，自动化静态审计流水线（如开源固件分析框架 **EMBA**[8]）首先扫描三类高危目标：① `/etc/shadow`、硬编码私钥 `.pem` 与预置 MQTT/云端 API Token；② Web 守护进程（`httpd` / `boa` / `goahead`）在 Ghidra 反编译控制流图中从网络输入函数（`getenv` / `websGetVar` / `recv`）不经净化直通危险汇点（`system()` / `popen()` / `strcpy()`）的污点路径[7]；③ 剥离符号后的第三方开源库版本指纹与安全编译标志缺失（许多老旧设备二进制连 `NX` 栈不可执行与 Stack Canary 都未开启！）。

## 三、重托管系统仿真（Rehosting）与精确 MMIO 模糊测试

静态逆向容易产生大量不可达误报，而直接在低速真实硬件板上跑覆盖率引导模糊测试（Fuzzing）既拿不到代码基本块执行反馈，每秒重启几次就会把板载 Flash 擦写弄坏。现代固件动态漏洞挖掘通过**固件重托管（Firmware Rehosting）**将嵌入式代码搬进高性能 x86 服务器上的 QEMU 虚拟环境中并发轰炸，核心难点是**外设寄存器依赖（Peripheral Dependency）**：

### 1. 嵌入式 Linux 固件系统级重托管（FirmAE）
固件内核或守护进程启动时往往去读特定硬件 GPIO 状态、NVRAM 配置键值或专用 ASIC 网络交换芯片寄存器，在标准 QEMU 上因读不到外设立即 `Kernel Panic` 挂死。Chen 等人在 **FirmAE**[3] 中通过替换为插桩通用内核、拦截并自动桩化（Stubbing）缺失的 NVRAM 默认键值、自动桥接虚拟网卡与挂载设备节点，将数千款商用路由器/摄像头 Web 服务的自动化成功启动率从早期方案的不足两成大幅拉升至近八成，使黑盒 Web API 扫描与 AFL++ 网络态灰盒 Fuzzing 得以规模化运行。

### 2. 无 OS 单片机（Bare-metal / RTOS）的 MMIO 建模与 Fuzzware
对于没有 Linux 内核抽象层的 Cortex-M / ARM 单片机裸机固件，代码直接通过固定物理地址（如 `0x40000000 – 0x5FFFFFFF`）读写内存映射外设寄存器（Memory-Mapped I/O, MMIO）：
```c
/* 典型 MCU 串口/射频外设状态轮询死卡点 */
while ((USART1->SR & (1U << 5)) == 0U) { /* 等待 RXNE 第 5 位置 1，若 QEMU 返回 0 则永远死循环! */ }
uint8_t byte = (uint8_t)(USART1->DR & 0xFFU);
```
如果简单把整个 MMIO 地址段接给模糊器当随机字节喂入，99% 的变异比特都浪费在了代码根本没检查的无用高位（上例 `SR` 寄存器其余 31 位无论怎么变都不影响分支）。Scharnowski 等人在 USENIX Security 2022 提出的 **Fuzzware**[4] 在动态符号执行辅助下实时推断每次 MMIO 读取真正影响后续条件跳转的最小位掩码（将无关的状态轮询寄存器自动收敛为常量模型，仅把真正承载外部协议载荷的 `DR` 数据寄存器暴露给 AFL++ 变异输入流），在无需手工编写任何芯片外设仿真的前提下自动在商用蓝牙/ZigBee 协议栈（如 Zephyr、Contiki-NG）中挖出多枚内存越界 0-day 漏洞。

## 四、纵深防护闭环与现实工程边界

1. **混淆加密绝不能替代安全启动与内存安全**：把固件做一层私有异或混淆或用全系共享的硬编码 AES 密钥加密升级包（“Security by Obscurity”），只要攻击者拆掉**一台**已解密加载到片内 RAM 的设备提取出那把共享密钥，全车队加密立即作废。真正的防线必须是：**每设备唯一或安全区隔离的解密根密钥 + 硬件安全启动验签[6] + 最小权限进程沙箱 + 关键协议解析器逐步向内存安全语言（如嵌入式 Rust）或严格边界检查迁移**。
2. **重托管仿真缺 DMA 与时序中断竞态盲区**：即便在 QEMU / Fuzzware 中跑了几亿次零崩溃，也不代表固件绝对无洞——真实 SoC 上的高速无线基带/以太网 DMA 控制器异步并发覆写环形缓冲区引发的中断重入竞态（Race Condition）与硬件看门狗时间窗漏洞，在单线程指令集模拟器中极难复现，高安全网关必须保留**硬件在环（HIL）实机协议压测**门禁。
3. **合规刚性约束（ETSI EN 303 645 与欧盟 CRA）**：根据 **欧盟《网络韧性法案》（Regulation (EU) 2024/2847）**[11] 与 **OWASP IoT/固件安全测试基线**[10]，联网硬件制造商不仅严禁出厂携带通用默认口令和未授权调试后门，还必须在整个标称支持周期内维护机器可读的组件清单（SBOM），并在获知被积极利用的固件漏洞后 **24 小时内**向监管机构（ENISA）提交早期预警并经由符合 **IETF SUIT (RFC 9019 / RFC 9124)**[5] 标准的签名 OTA 通道闭环修复。

## 参考文献

[1] A. Costin, J. Zaddach, A. Francillon, and D. Balzarotti, "A Large-Scale Analysis of the Security of Embedded Firmwares," Proc. 23rd USENIX Security Symp., 2014, pp. 95–110.
[2] A. Cui, M. Costello, and S. J. Stolfo, "When Firmware Modifications Attack: A Case Study of Embedded Exploitation," Proc. 20th Annu. Network and Distributed System Security Symp. (NDSS), 2013, pp. 1–13.
[3] D. Chen, M. Woo, D. Brumley, and M. Egele, "FirmAE: Towards Large-Scale Emulation of IoT Firmware for Dynamic Analysis," Proc. Annu. Computer Security Applications Conf. (ACSAC), 2020, pp. 733–745.
[4] T. Scharnowski et al., "Fuzzware: Using Precise MMIO Modeling for Effective Firmware Fuzzing," Proc. 31st USENIX Security Symp., 2022, pp. 1239–1256.
[5] B. Moran, H. Tschofenig, D. Brown, and M. Meriac, "A Firmware Update Architecture for Internet of Things," IETF RFC 9019, Apr. 2021.
[6] MCUboot Project, "MCUboot: Secure Boot for 32-bit Microcontrollers Architecture Guide," Linux Foundation Open Source Project, v2.1.0, 2024.
[7] Y. Shoshitaishvili et al., "SoK: (State of) The Art of War: Offensive Techniques in Binary Analysis," Proc. IEEE Symp. Security and Privacy (S&P), 2016, pp. 138–157.
[8] M. Messner et al., "EMBA: Open-Source Firmware Security Analyzer," Siemens Energy / Open Source Security Project, v1.4, 2024.
[9] H. J. Tay, K. Zeng, J. Vadayath, A. S. Raj, A. Dutcher, and A. Doupé, "Greenhouse: Single-Service Rehosting of Linux-Based Firmware Binaries in User-Space Emulation," Proc. 32nd USENIX Security Symp., 2023, pp. 5791–5808.
[10] OWASP Foundation, "OWASP Firmware Security Testing Methodology (FSTM)," Version 1.0, OWASP IoT Project, 2020.
[11] European Parliament and Council of the European Union, "Regulation (EU) 2024/2847 on Horizontal Cybersecurity Requirements for Products with Digital Elements (Cyber Resilience Act)," Official Journal of the European Union, L Series, Nov. 2024.
