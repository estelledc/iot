---
schema_version: '1.0'
id: iot-security-systematic-review
title: IoT安全系统性综述：威胁分类、攻击面与纵深防御
layer: 6
content_type: survey
difficulty: beginner
reading_time: 28
prerequisites: UNKNOWN
tags:
  - IoT安全
  - 威胁分类
  - 纵深防御
  - NIST
  - CRA
  - 攻击面
  - 综述
  - 零信任
---
# IoT安全系统性综述：威胁分类、攻击面与纵深防御

物联网（Internet of Things, IoT）安全之所以不能简单照搬服务器与个人电脑的防护手段，根源在于三个刚性物理约束：**第一，终端暴露在攻击者双手可直接触碰的开放空间**（楼道电表、路侧机柜、野外农田传感器），传统机房物理隔离假设彻底失效；**第二，计算、内存与电池能量极其窘迫**（大量微控制器仅有数十 KB SRAM 与毫安时级电池，跑不动操作系统级杀毒代理或重量级密码握手）；**第三，生命周期长达 10–15 年且供应链高度碎片化**，一个底层嵌入式 TCP/IP 协议栈漏洞（如 Treck 栈的 Ripple20）会静默潜伏在数百种无法自动升级的现场设备中。

本文首先严格区分两类底层威胁模型，随后沿“**感知与硬件层 — 空口与近场链路层 — 网络与传输层 — 边缘智能与应用层**”建立定量攻击面与防御资源开销总表，通过一组电池供电节点的“安全能耗与分片可靠性账本”算清轻量密码与后量子迁移的工程代价，最后对齐 ETSI EN 303 645、NIST SP 800-232 (ASCON)、IEC 62443 与欧盟《网络弹性法案》（CRA）的硬性技术基线。

---

## 1. 两类形式化威胁模型：谁在什么位置攻击 IoT 系统？

设计任何物联网安全方案前，必须先明确防御对象究竟是**远程线上攻击者**还是**能拆机接线板的近场物理攻击者**——两者的能力边界与防御成本相差一个数量级。

```text
[威胁模型 A: Dolev-Yao 网络信道攻击者]
传感器 ═════(攻击者完全控制无线空口 / 局域网交换链路 / 公网路由)═════► 边缘网关 / 云平台
            ├─ 被动窃听 (Eavesdrop)：抓包还原明文遥测与静态口令、做加密流量指纹画像
            ├─ 主动篡改与重放 (Modify / Replay)：重放旧"开锁/合闸"帧、注入无认证功能码
            └─ 协议耗尽与僵尸编队 (DoS / Botnet)：弱口令批量接管 (如 Mirai) 发起 Tbps 级洪泛

[威胁模型 B: 物理接触与侧信道 / 故障注入攻击者]
攻击者拿到现场设备主板 ──┬─ 调试口直读：挂接未关闭的 UART Root Shell 或未熔断的 JTAG/SWD 导出 Flash 固件与根密钥
                         ├─ 被动物理侧信道：在供电引脚串联采样电阻测瞬时电流 I(t)，做差分/相关功耗分析 (DPA/CPA) 恢复 AES 密钥
                         └─ 主动故障注入：在芯片上电验签瞬间施加纳秒级电压毛刺 (Voltage Glitch) 跳过 Secure Boot 分支跳转指令
```

### 1.1 Dolev-Yao 网络信道攻击者

在经典的 Dolev-Yao 模型 [1] 下，攻击者完全掌控通信信道：可以任意窃听、丢弃、延迟、重排序、拼接重放历史报文，或以任意伪造源地址注入新报文；但**不具备破解标准密码原语的超多项式算力**（无法在无私钥时伪造合法数字签名或解开认证加密密文）。

然而在真实物联网现网中，Dolev-Yao 攻击者往往根本无需触碰密码学难题，直接利用协议明文缺陷与出厂弱配置即可打穿系统。最具代表性的一手实证是 Antonakakis 等人在 USENIX Security 2017 对 **Mirai 僵尸网络**的完整解剖 [2]：Mirai 仅凭一张包含 **62 组出厂硬编码默认弱口令**（如 `root/vizxv`、`admin/admin`、`root/xc3511`）的字典无差别扫描公网 Telnet（23/2323 端口），短短数月内便感染峰值约 **60 万台**网络摄像头、DVR 与家用路由器，并在 2016 年 9–10 月对法国主机商 OVH 与域名服务商 Dyn 发动了峰值高达 **$620\text{ Gbps}$ 至约 $1.1\text{ Tbps}$** 的分布式拒绝服务（DDoS）攻击。

### 1.2 物理接触、侧信道与故障注入攻击者

一旦设备部署在无人值守环境，攻击者就跳出了 Dolev-Yao 的纯网络边界，能够直接操作硬件电路：
- **板级接口提权**：量产主板未禁用 UART 引导控制台或未烧写读保护熔丝（Read-Out Protection, ROP），攻击者用十几元的逻辑分析仪/ST-Link 即可把整片 Flash 镜像连同硬编码的云端 TLS 客户端私钥完整拷出，进而克隆成千上万台“合法身份”假终端。
- **功耗与电磁侧信道（DPA / CPA）**[3]：微控制器执行软件 AES-128 第一轮字节代换 $v = \operatorname{SBox}(p \oplus k)$ 时，CMOS 晶体管翻转消耗的瞬态电流与中间值 $v$ 的汉明重量 $\operatorname{HW}(v)$ 呈线性正相关。攻击者在 $V_{\text{CC}}$ 引脚串联 $10\,\Omega$ 采样电阻收集 $M$ 条不同明文 $p_i$ 对应的功耗波形 $T_i(t)$，枚举单字节子密钥猜测 $k \in \{0,\dots,255\}$ 计算皮尔逊相关系数：

    $$k^* = \arg\max_{k \in \{0..255\}} \max_{t} \frac{\left\lvert \sum_{i=1}^{M} \left(H(p_i, k) - \bar{H}_k\right)\left(T_i(t) - \bar{T}(t)\right) \right\rvert}{\sqrt{\sum_{i=1}^{M}\left(H(p_i, k) - \bar{H}_k\right)^2 \sum_{i=1}^{M}\left(T_i(t) - \bar{T}(t)\right)^2}}$$

    对未加掩码（Unmasked）的裸机软件 AES，通常只需采集 **$200\text{--}2{,}000$ 条轨迹**（耗时数秒）即可逐字节还原全部 128 位密钥！
- **主动故障注入（Fault Injection）**：在 BootROM 执行安全启动签名比对后的条件跳转指令精确时刻，将核心供电电压瞬时拉低数百毫伏持续数十纳秒，诱发指令译码翻转跳过失败死循环，从而在开启签名验证的芯片上强行引导恶意固件。

---

## 2. 全栈定量攻击面与纵深防御资源开销总表

不同协议层的漏洞成因迥异，所对应的硬件物料（BOM）、内存占用与延迟开销也必须逐层算清（以下端侧基准参照主频 $64\text{ MHz}$ 的 ARM Cortex-M4 / Cortex-M33 级典型受限微控制器）：

| 栈层级 | 核心攻击面与典型手法 | 纵深防御技术手段 | 保护的安全属性 | 端侧硬件 / 内存 / 时延定量开销 |
| :--- | :--- | :--- | :--- | :--- |
| **感知与硬件层（L1）** | JTAG/UART 固件提取；CPA 功耗侧信道窃取密钥 [3]；电压毛刺跳过验签；传感器模拟信号注入（超声波/强电磁干扰） | 安全元件（SE）/ PUF 物理不可克隆根密钥；TrustZone-M（TEE）隔离；MCUboot 签名安全启动；一阶布尔掩码抗侧信道 | 硬件唯一身份、启动链完整性、运行时密钥机密性 | SE 芯片增加 BOM 约 $0.25\text{--}0.80\text{ USD}$；软件 ECDSA-P256 启动验签耗时约 $15\text{--}45\text{ ms}$（硬件加速 $< 3\text{ ms}$）；布尔掩码使对称加密耗时增加约 $2\text{--}3\times$ |
| **空口与近场链路层（L2）** | BLE Just-Works 被动窃听与降级；IEEE 802.15.4 / LoRa 重放攻击、选择性转发黑洞、窄带射频干扰阻塞（Jamming） | IEEE 802.15.4 AES-CCM* 链路层帧认证与单调帧计数器；BLE Numeric Comparison / LESC；自适应跳频（FHSS） | 单跳帧真实性、抗空口重放、抗单频窄带干扰 | 链路层 AES-CCM-8 每帧仅增加 $8\text{ B}$ MIC 标签 + $5\text{ B}$ 辅助安全头；硬件射频协处理器加密延迟 $< 50\,\mu\text{s}$ |
| **网络与传输层（L3/L4）** | 明文 MQTT / Modbus TCP 中间人篡改；嵌入式协议栈内存破坏（如 Ripple20）；伪造源地址反射/僵尸 DDoS [2] | TLS 1.3 / DTLS 1.3 [10]；受限链路采用 **EDHOC (RFC 9528)** + **OSCORE (RFC 8613)** [11] 或 **NIST SP 800-232 Ascon-AEAD128** [7]；MUD (RFC 8520) 网关白名单微分段 | 端到端机密性与完整性、前向保密、横向隔离 | MbedTLS 裁剪态约占 $45\text{--}90\text{ KB}$ Flash 与 $12\text{--}30\text{ KB}$ RAM；Ascon-AEAD128 状态仅 **320 bits（40 B）**，纯寄存器运行无需查找表 [7] |
| **边缘智能与应用层（L5–L7）** | 固件第三方组件 N-day 漏洞与供应链投毒；云端 API 越权批量控车/控锁；流量包长/时序侧信道推断家庭作息 [4]；联邦学习梯度反演与投毒 | 双分区原子安全 OTA（IETF SUIT RFC 9019）；机器可读 SBOM（SPDX / CycloneDX）；边缘流表异常检测 IDS；设备级最小权限零信任令牌 | 业务连续性与可修复性、隐私防画像、应用指令最小授权 | A/B 双槽安全 OTA 要求片上或外挂 Flash 容量**翻倍（$2\times$ 固件体积）**；边缘流级轻量 IDS 占网关数 MB 内存、单流推理数十微秒 |

---

## 3. 最小手算算例：受限无线节点的“安全能耗税”与后量子分片瓶颈

很多工程师担心“给纽扣电池传感器开加密会很快把电耗光”；也有人以为“后量子密码（PQC）只是换个库函数”。我们用一组真实的无线物理层与芯片参数手算两笔硬账，直接看清边界在哪里。

### 3.1 算例一：对称轻量 AEAD vs 频繁非对称重握手的电池寿命账

设某楼宇环境传感器采用一颗 $220\text{ mAh}$ 标称容量的 CR2032 纽扣电池（工作电压 $V = 3.0\text{ V}$，总可用电能 $E_{\text{bat}} \approx 0.22\text{ Ah} \times 3.0\text{ V} \times 3600\text{ s/h} = 2{,}376\text{ J}$，按 $80\%$ 有效放电深度计为 **$1{,}900\text{ J}$**）：
- 无线物理层为 IEEE 802.15.4（空中速率 $R = 250\text{ kbps} = 31{,}250\text{ B/s}$，即每传输 $1\text{ Byte}$ 射频开启时间为 $32\,\mu\text{s}$；最大物理帧长 MTU $= 127\text{ B}$，扣去 PHY/MAC 头后单帧最大载荷约 $102\text{ B}$）；
- 射频发射/接收工作电流 $I_{\text{RF}} = 15\text{ mA}$（功率 $P_{\text{RF}} = 45\text{ mW}$，即**每收发 $1\text{ Byte}$ 消耗射频能量 $45\text{ mW} \times 32\,\mu\text{s} = 1.44\,\mu\text{J}$**）；
- MCU 活跃运算电流 $I_{\text{CPU}} = 4\text{ mA}$（功率 $P_{\text{CPU}} = 12\text{ mW}$），休眠电流 $I_{\text{sleep}} = 2\,\mu\text{A}$（全年休眠底耗 $2\,\mu\text{A} \times 3\text{ V} \times 3.1536 \times 10^7\text{ s} \approx 189.2\text{ J}$/年）；
- 业务模型：节点每 $60\text{ s}$ 唤醒一次上报 $32\text{ B}$ 温湿度载荷（每天 $1{,}440$ 次，每年 $525{,}600$ 次）。

对比三种安全方案的年度额外能耗：
1. **方案 0（无安全明文基准）**：含 MAC/CoAP 头总帧长 $52\text{ B}$，单次发送耗时 $1.664\text{ ms}$，能耗 $52 \times 1.44\,\mu\text{J} = 74.9\,\mu\text{J}$；全年通信耗能 $525{,}600 \times 74.9\,\mu\text{J} \approx \mathbf{39.4\text{ J}}$（叠加休眠底耗共 $228.6\text{ J}$/年，电池可撑 **$8.3$ 年**）。
2. **方案 1（入网一次 EDHOC 握手 + 每包 OSCORE / Ascon-AEAD128 保护）**：
    - **NIST SP 800-232 标准化的 Ascon-AEAD128** [7] 或硬件 AES-CCM 在 $64\text{ MHz}$ MCU 上加密认证 $32\text{ B}$ 载荷耗时 $< 40\,\mu\text{s}$，CPU 运算耗能仅 $12\text{ mW} \times 40\,\mu\text{s} = \mathbf{0.48\,\mu\text{J}}$！
    - 报文侧仅增加约 $13\text{ B}$ 安全开销（$5\text{ B}$ OSCORE 压缩选项/序号 + $8\text{ B}$ 认证标签，或 Ascon $16\text{ B}$ 标签），总帧长 $65\text{ B}$ 仍远小于 $127\text{ B}$ 单帧上限无需分片！额外射频耗能为 $13 \times 1.44\,\mu\text{J} = \mathbf{18.72\,\mu\text{J}}$。
    - 单次上报总安全税仅为 $0.48 + 18.72 = 19.2\,\mu\text{J}$，全年仅多耗电 $525{,}600 \times 19.2\,\mu\text{J} \approx \mathbf{10.1\text{ J}}$！全年总能耗从 $228.6\text{ J}$ 微增至 $238.7\text{ J}$，电池寿命仍高达 **$7.96$ 年（寿命折损仅 $4.2\%$）**！
3. **方案 2（反面错误设计：每次唤醒都断开重做一次传统双向 X.509 DTLS 握手）**：
    - 一次带双端 X.509 证书链的完整握手上下行总字节数约 $2{,}500\text{ B}$（需拆成约 $26$ 个 802.15.4 帧）外加两次软件椭圆曲线运算（耗时约 $60\text{ ms}$）；
    - 单次握手能量开销高达 $2{,}500 \times 1.44\,\mu\text{J} + 12\text{ mW} \times 60\text{ ms} = 3{,}600\,\mu\text{J} + 720\,\mu\text{J} = \mathbf{4{,}320\,\mu\text{J} = 4.32\text{ mJ}}$（是轻量会话帧安全税的 **$225$ 倍**！）；
    - 若每分钟重握手一次，全年仅握手就狂吞 $525{,}600 \times 4.32\text{ mJ} = \mathbf{2{,}270.6\text{ J}}$，不到 **10 个月**就会把原本能用 8 年的电池彻底榨干！

> **工程定论**：在受限物联网中，“加密”本身一点也不费电（对称 AEAD 算力能耗不到 $1\,\mu\text{J}$，占射频总能耗不足 $1\%$）；**真正吃干电池的是冗长的证书字节空口收发与频繁的会话重协商**。会话复用 + 紧凑认证密钥交换（如仅约 $101\text{--}242\text{ B}$ 的 EDHOC [11]）才是省电生命线。

### 3.2 算例二：后量子密码（NIST FIPS 203/204）在低速有损链路上的分片可靠性崩塌

2024 年 8 月 NIST 正式发布后量子密码标准 **FIPS 203（ML-KEM）** 与 **FIPS 204（ML-DSA）**[8]，以防御未来量子计算机运行 Shor 算法攻破 ECC/RSA。但在窄带物联网（802.15.4 / LoRaWAN）上，最大的障碍不是计算速度（格密码多项式数论变换 NTT 在 Cortex-M4 上运算其实比 RSA 快），而是**密钥与签名体积膨胀引发的分片乘积丢包**：

- 传统 **ECDSA-P256**：公钥 $64\text{ B}$，签名 $64\text{ B}$（合计 $128\text{ B}$，$2$ 个 802.15.4 帧即可发完）；
- 后量子 **ML-DSA-44**（最低安全级别 Level 2）：公钥 **$1{,}312\text{ B}$**，签名 **$2{,}420\text{ B}$**！若单条带证书签名的安全消息需传输 $1{,}312 + 2{,}420 = 3{,}732\text{ B}$，按 6LoWPAN 每分片净荷 $96\text{ B}$ 计算，必须切分为 $N = \lceil 3732 / 96 \rceil = \mathbf{39\text{ 个物理帧}}$！
- 在工业车间多径干扰下，设单个 802.15.4 帧传输丢包率为 $p_f = 5\%$（单帧成功率 $95\%$）。若无分片级选择性重传（经典 6LoWPAN 任一分片丢失即整包丢弃重发）：
    - 2 帧 ECDSA 报文一次成功送达率为 $(1 - 0.05)^2 = \mathbf{90.25\%}$；
    - 39 帧 ML-DSA-44 报文一次完整送达率暴跌至 $(1 - 0.05)^{39} \approx \mathbf{13.5\%}$（约 $86.5\%$ 的握手或认证包都会因分片丢失而反复重传超时）！
    因此在低速率窄带 IoT 迈向后量子的过渡期，必须配合预置公钥指纹（省去在线传公钥）、分片级选择性确认（RFC 8931 SFR）或仅在具备高带宽的固件 OTA 验签与边缘网关上行链路率先落地 ML-KEM / ML-DSA。

---

## 4. 全球核心标准与强制监管基线对照

当前物联网安全已从“行业自愿指南”全面转向“市场准入强制法规”。产品架构师应建立一套底层控制满足多轨合规的映射矩阵：

| 标准 / 法规编号 | 发布机构与年份 | 适用对象与强制力 | 最核心的三项硬性技术红线 |
| :--- | :--- | :--- | :--- |
| **ETSI EN 303 645 V2.1.1** [5] | 欧洲电信标准化协会 (2020-06) | 消费级联网 IoT（英国 PSTI 法案与欧盟 RED 指令直接采信的市场准入基线） | **条款 5.1-1**：严禁出厂通用默认密码（须一机一密或首次强制改密）；**条款 5.2-1**：公开漏洞报告响应通道；**条款 5.3-1**：固件须经密码学验签安全更新 |
| **NISTIR 8259 / 8259A** & **SP 800-213** [6] | 美国国家标准与技术研究院 (2020 / 2021) | 美国联邦政府采购的各类 IoT 设备能力基线 | 六大核心能力：设备唯一密码学标识、安全配置变更控制、静态与传输数据保护、逻辑接口最小访问控制、安全软件更新、网络安全态势日志上报 |
| **NIST SP 800-232** [7] | NIST (2025) | 资源高度受限的嵌入式传感器、RFID 与微控制器 | 正式确立 **Ascon** 算法族（`Ascon-AEAD128`、`Ascon-Hash256`、`Ascon-XOF128`）为受限设备轻量级认证加密与哈希标准，替代资源吃紧场景下的重量级套件 |
| **IEC 62443 系列**（含 4-2:2019）[9] | 国际电工委员会 (2018–2024) | 工业自动化与控制系统（IACS / IIoT）全角色 | 以 **区域与管道（Zones & Conduits）** 切分网络边界；按对抗资源强度划分 **SL 1 至 SL 4** 四个安全等级，规定嵌入式组件（4-2）硬件信任根与确定性可用性优先原则 |
| **EU Cyber Resilience Act (CRA, Reg. 2024/2847)** [12] | 欧盟议会与理事会 (2024-10 颁布) | 所有进入欧盟市场“含数字元素的硬件与软件产品”（强制法规，违者最高罚全球营收 $2.5\%$） | ① 默认安全出厂且无已知可利用漏洞；② 机器可读 **SBOM（软件物料清单）** 与预计支持期（通常 $\ge 5$ 年）免费安全补丁；③ **在野利用严重漏洞 24 小时内向 ENISA 强制通报** |

---

## 5. 工程落地优先级与失效边界

1. **三项不可妥协的 P0 生存底线**：在预算不足以全线上马 TEE 与零信任网关的项目中，必须优先锁死三件事——**熔断量产板 JTAG/UART 调试口 + 烧写一机一密唯一设备凭证 + 部署带非对称签名校验的 A/B 双区原子安全 OTA**。没有安全 OTA 的设备一旦爆出协议栈漏洞就只能人工召回报废；而没有调试口熔断与一机一密，安全 OTA 的验签公钥或云端凭证本身就会被拆机批量提取。
2. **传统 IT 终端安全代理（EDR/杀毒）不可硬搬上 RTOS**：裸机与 FreeRTOS / Zephyr 终端没有完备的进程虚拟地址隔离，也承受不起特征库轮询扫描。必须采用**“终端极简固化（MPU 内存分区 + 签名白名单）+ 边缘网关代偿（MUD 流量白名单 + 流级异常检测 IDS）”**的非对称补偿架构。
3. **加密不能消灭流量元数据隐私泄露**：Apthorpe 等人 [4] 的实验证实，即便智能家居全流量启用了强 TLS 加密，仅凭数据包到达时间突发与上下行流量速率曲线，窃听者依然能高置信度推断出“住户何时按下了智能门锁、何时在卧室内活动”。高隐私敏感场景（如智慧医疗与安防）须在网关上行出口引入固定节拍填充（Traffic Shaping / Dummy Packet Padding）来抹平事件触发的流量尖峰。

---

## 参考文献

[1] D. Dolev and A. Yao, "On the Security of Public Key Protocols," *IEEE Transactions on Information Theory*, vol. 29, no. 2, pp. 198–208, 1983.
[2] M. Antonakakis et al., "Understanding the Mirai Botnet," in *Proc. 26th USENIX Security Symposium (USENIX Security 17)*, pp. 1093–1110, 2017.
[3] P. Kocher, J. Jaffe, and B. Jun, "Differential Power Analysis," in *Advances in Cryptology — CRYPTO '99*, LNCS, vol. 1666, pp. 388–397, Springer, 1999.
[4] N. Apthorpe, D. Reisman, and N. Feamster, "A Smart Home is No Castle: Privacy Vulnerabilities of Encrypted IoT Traffic," in *Workshop on Data and Algorithmic Transparency (DAT)*, arXiv:1705.06805, 2017.
[5] ETSI, *CYBER; Cyber Security for Consumer Internet of Things: Baseline Requirements*, ETSI EN 303 645 V2.1.1, June 2020.
[6] M. Fagan et al., *Foundational Cybersecurity Activities for IoT Device Manufacturers*, NISTIR 8259, May 2020; and *IoT Device Cybersecurity Guidance for the Federal Government: Establishing IoT Device Cybersecurity Requirements*, NIST SP 800-213, Nov. 2021.
[7] M. S. Turan, K. McKay, D. Chang, J. Kang, and L. Bassham, *Ascon-Based Lightweight Cryptography Standards for Constrained Devices*, NIST Special Publication (SP) 800-232, National Institute of Standards and Technology, 2025.
[8] NIST, *Module-Lattice-Based Key-Encapsulation Mechanism Standard* (FIPS 203), *Module-Lattice-Based Digital Signature Standard* (FIPS 204), and *Stateless Hash-Based Digital Signature Standard* (FIPS 205), Aug. 2024.
[9] IEC, *Security for Industrial Automation and Control Systems — Part 4-2: Technical Security Requirements for IACS Components*, IEC 62443-4-2:2019, 2019.
[10] E. Rescorla, H. Tschofenig, and N. Modadugu, *The Datagram Transport Layer Security (DTLS) Protocol Version 1.3*, IETF RFC 9147, Apr. 2022.
[11] G. Selander, J. Mattsson, and F. Palombini, *Ephemeral Diffie-Hellman Over COSE (EDHOC)*, IETF RFC 9528, Mar. 2024; and G. Selander et al., *Object Security for Constrained RESTful Environments (OSCORE)*, IETF RFC 8613, July 2019.
[12] European Parliament and Council, *Regulation (EU) 2024/2847 on Horizontal Cybersecurity Requirements for Products with Digital Elements (Cyber Resilience Act)*, Official Journal of the European Union, Oct. 2024.
