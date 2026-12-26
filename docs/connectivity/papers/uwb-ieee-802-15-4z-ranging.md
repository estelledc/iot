---
schema_version: '1.0'
id: uwb-ieee-802-15-4z-ranging
title: UWB IEEE 802.15.4z精密测距协议
layer: 2
content_type: technical_analysis
difficulty: advanced
reading_time: 18
prerequisites:
  - uwb-positioning
tags:
  - UWB
  - IEEE-802.15.4z
  - STS
  - TWR
  - DS-TWR
  - TDoA
  - 测距
---
# UWB IEEE 802.15.4z精密测距协议

## 1. 工程痛点：为什么 10 ppm 晶振频偏会让单程往返测距偏出“好几米”？

光在空气中的传播速度高达 $c \approx 2.9970 \times 10^8\text{ m/s}$——**时间测量每错 $1\text{ ns}$，距离就错 $30\text{ cm}$；要测准 $5\text{ cm}$，飞行时间（Time of Flight, ToF）误差必须压在 $167\text{ ps}$ 以内！**

在无外部原子钟同步的两个嵌入式节点（设备 A 与设备 B）之间做双向飞行时间测距（Two-Way Ranging, TWR）时，最大的物理拦路虎不是收发时刻打不准，而是**设备 B 收到请求后组装回复包那几百微秒到几毫秒的内部处理延迟 $T_{\text{reply}}$ 期间，两颗独立石英晶振的走时快慢不一致（Clock Frequency Offset）**！

假设采用最朴素的**单边双向测距（SS-TWR，Single-Sided TWR：A 发 Poll $\to$ B 等 $T_{\text{reply}}$ 后回 Resp）**：
- 真实空中单向飞行时间其实只有 $t_p = 10\text{ m} / c \approx \mathbf{33.37\text{ ns}}$；
- 但设备 B 的 MCU 从收完中断、SPI 读取、组装加密响应到预约发射，回复周转时间长达 $T_{\text{reply}} = 1.000\text{ ms} = \mathbf{1{,}000{,}000\text{ ns}}$（是真实飞行时间的 **30,000 倍**！）；
- 即使两台设备都用了高品质 $\pm 10\text{ ppm}$ 工业晶振（设 A 偏快 $e_A = +10\times 10^{-6}$，B 偏慢 $e_B = -10\times 10^{-6}$）：
    - A 测得的往返总时间 $\hat{T}_{\text{round}} = (1 + e_A)(2 t_p + T_{\text{reply}})$；
    - B 填在报文里告诉 A 的等待时间 $\hat{T}_{\text{reply}} = (1 + e_B) T_{\text{reply}}$；
    - A 按朴素公式 $\hat{t}_p = \frac{1}{2}(\hat{T}_{\text{round}} - \hat{T}_{\text{reply}})$ 一减，飞行时间测量误差高达：

        $$\Delta t_p = \hat{t}_p - t_p \approx \frac{1}{2}(e_A - e_B) T_{\text{reply}} = \frac{1}{2}(20 \times 10^{-6}) \times 10^6\text{ ns} = \mathbf{+10.0\text{ ns}}$$

    - 折算距离误差 $\Delta d = c \cdot \Delta t_p \approx \mathbf{+3.00\text{ m}}$！**明明相距 10 米，单靠 SS-TWR 直接算成了 13 米！**

**IEEE 802.15.4z-2020** 标准通过标准化增强型 HRP/LRP 脉冲帧结构、时间戳基准面（RMARKER）以及**非对称双边双向测距（Asymmetric DS-TWR）**协议，在完全无需强制两端等待时间对称的条件下，从代数上把 ppm 级晶振频偏误差消减了三个数量级（压至毫米级）！

---

## 2. IEEE 802.15.4z 物理帧结构与 RMARKER 时间戳基准面

IEEE 802.15.4z 在前代 802.15.4a 基础上重构了高脉冲重复频率（**HRP UWB**，脉冲速率 $62.4 \sim 249.6\text{ MHz}$，手机、车钥匙与 FiRa 生态主力）和低脉冲重复频率（**LRP UWB**）帧格式，新增了专门用于加密安全测距的 **STS（Scrambled Timestamp Sequence）** 段，并提供了 4 种灵活的 STS 包配置（`STS Packet Configuration 0~3`）：

```text
[Config 0: 传统兼容帧 (无 STS, 易受物理层前导码注入攻击)]
+-----------------------+-----------+-------------+---------------------------+
| SYNC Preamble (Ipatov)| SFD (定界)| PHR (物理头)| PSDU (MAC 头 + 数据载荷)  |
+-----------------------+-----------+▲------------+---------------------------+
                                    RMARKER (帧起始定界符 SFD 结束边沿作为测距打戳基准点)

[Config 1: FiRa / 车钥匙主流标准安全测距帧 (STS 紧跟 SFD, 带数据载荷)]
+-----------------------+-----------+▲--------------------+--------+----------+
| SYNC Preamble (AGC/锁)| SFD (4~8B)|  STS (32~512us 伪随机)| PHR    |   PSDU   |
+-----------------------+-----------+▲--------------------+--------+----------+

[Config 3: 无载荷极速纯测距帧 (No PHR / No PSDU, 省电且将空口时长压到 ~150 μs 级!)]
+-----------------------+-----------+▲-----------------------------+
| SYNC Preamble         | SFD       |  STS (AES-128 DRBG 加密脉冲) |
+-----------------------+-----------+▲-----------------------------+
                                    RMARKER (严格定义为离开/到达天线端口的 SFD 末尾首个 STS 脉冲时刻)
```

- **RMARKER（Ranging Marker）**：IEEE 802.15.4z 严格规定所有发射时间戳 $t_{\text{TX}}$ 与接收时间戳 $t_{\text{RX}}$ 全部对齐到 **RMARKER 穿过物理天线参考面**的那一瞬间（芯片在数字基带测出 CIR 首达径相对于 SFD 的亚采样偏移后，减去预标定的 `TX/RX Antenna Delay` 得到物理天线口时刻）。
- **Config 3 无载荷帧的工程红利**：当两个节点已经通过高层建立好测距会话（Ranging Session ID 与预协商时间槽），测距帧里甚至不需要再带 MAC 地址与数据（省掉 PHR 和 PSDU），只靠“前导码同步 + STS 加密相关核验身份并提取 CIR 首达时间戳”，单帧空中时长从近毫秒压至 **$120 \sim 200\ \mu\text{s}$**，大幅降低了电池功耗与同信道碰撞率。

---

## 3. 非对称双边双向测距（Asymmetric DS-TWR）严格推导与手算算例

### 3.1 只需 3 条消息的非对称 DS-TWR 闭式抵消公式

为了彻底干掉第 1 节中的 $\frac{1}{2}(e_A - e_B)T_{\text{reply}}$ 频偏巨坑，早期对称 DS-TWR 要求设备 A 的回复等待时间 $T_{\text{reply2}}$ 必须微秒不差地等于设备 B 的等待时间 $T_{\text{reply1}}$——这在多中断嵌入式固件和一对多广播测距中极难保证。

现代 IEEE 802.15.4z / FiRa 系统普遍采用**三消息非对称 DS-TWR（Asymmetric Double-Sided TWR）**（Neirynck et al. 推导）：仅需 **Poll $\to$ Response $\to$ Final** 三帧交互，**允许 $T_{\text{reply1}}$ 与 $T_{\text{reply2}}$ 任意不等（哪怕相差 10 倍！）**，依然能精确抵消两端晶振频偏！

```text
Initiator (设备 A, 晶振速率倍率 k_A = 1 + e_A)        Responder (设备 B, 晶振速率倍率 k_B = 1 + e_B)
      │                                                           │
  t_1 ┼─── [Msg 1: Poll] ──────────(真实飞行 t_p)────────────────►┼ t_2
      │       ▲                                                   │  │ T_reply1 = k_B(t_3 - t_2)_true
      │       │ T_round1 = k_A(t_4 - t_1)_true                    │  ▼
  t_4 ┼◄── [Msg 2: Response] ──────(真实飞行 t_p)─────────────────┼ t_3
      │  │                                                        │       ▲
      │  │ T_reply2 = k_A(t_5 - t_4)_true                         │       │ T_round2 = k_B(t_6 - t_3)_true
      │  ▼                                                        │       ▼
  t_5 ┼─── [Msg 3: Final (载荷捎带 t_1, t_4, t_5 或 T_round1, T_reply2)] ►┼ t_6 (B 集齐四段本地时长解算 t_p!)
```

**三步不跳步代数推导**：
设四段测量值对应的理想真值关系为：$\hat{T}_{\text{round1}} = k_A (2 t_p + T_{\text{reply1}})$，$\hat{T}_{\text{reply2}} = k_A T_{\text{reply2}}$，$\hat{T}_{\text{reply1}} = k_B T_{\text{reply1}}$，$\hat{T}_{\text{round2}} = k_B (2 t_p + T_{\text{reply2}})$。
1. 计算交叉乘积之差（注意 $k_A k_B T_{\text{reply1}} T_{\text{reply2}}$ 这项高达百万纳秒平方的大误差项**一正一负完美同归于尽**！）：

    $$\hat{T}_{\text{round1}} \hat{T}_{\text{round2}} - \hat{T}_{\text{reply1}} \hat{T}_{\text{reply2}} = k_A k_B \big[(2 t_p + T_{\text{reply1}})(2 t_p + T_{\text{reply2}}) - T_{\text{reply1}} T_{\text{reply2}}\big] = k_A k_B \cdot t_p \big(4 t_p + 2 T_{\text{reply1}} + 2 T_{\text{reply2}}\big)$$

2. 计算四段测量值之和：

    $$\hat{T}_{\text{round1}} + \hat{T}_{\text{round2}} + \hat{T}_{\text{reply1}} + \hat{T}_{\text{reply2}} = k_A (2 t_p + T_{\text{reply1}} + T_{\text{reply2}}) + k_B (2 t_p + T_{\text{reply1}} + T_{\text{reply2}}) = \frac{k_A + k_B}{2}\big(4 t_p + 2 T_{\text{reply1}} + 2 T_{\text{reply2}}\big)$$

3. **两式相除，括号内整个大时间因子 $(4 t_p + 2 T_{\text{reply1}} + 2 T_{\text{reply2}})$ 被彻底约分消去**！得到著名的**非对称 DS-TWR 闭式估计公式**：

$$\hat{t}_p = \frac{\hat{T}_{\text{round1}} \cdot \hat{T}_{\text{round2}} - \hat{T}_{\text{reply1}} \cdot \hat{T}_{\text{reply2}}}{\hat{T}_{\text{round1}} + \hat{T}_{\text{round2}} + \hat{T}_{\text{reply1}} + \hat{T}_{\text{reply2}}}$$

残余理论比值仅为：

$$\frac{\hat{t}_p}{t_p} = \frac{2 k_A k_B}{k_A + k_B} = \frac{2(1+e_A)(1+e_B)}{2 + e_A + e_B} \approx 1 + \frac{e_A + e_B}{2}$$

**奇迹出现了**：原本乘在毫秒级 $T_{\text{reply}}$（$10^6\text{ ns}$）上的频偏误差，现在**只乘在几十纳秒的真实飞行时间 $t_p$（$33\text{ ns}$）上**，完全与 $T_{\text{reply1}}, T_{\text{reply2}}$ 多大或多不对称脱钩！

### 3.2 纳秒/毫米级手算复核（对比第 1 节偏出 3 米的 SS-TWR！）

沿用第 1 节完全相同的恶劣条件：真实距离 $d = 10.000\text{ m}$（真实 $t_p = 33.3564\text{ ns}$），A 晶振偏快 $e_A = +10\text{ ppm}$（$k_A = 1.000010$），B 晶振偏慢 $e_B = -10\text{ ppm}$（$k_B = 0.999990$），且故意让两边等待时间**严重不对称**：B 等待 $T_{\text{reply1}} = 1{,}000{,}000\text{ ns}$（$1\text{ ms}$），A 等待 $T_{\text{reply2}} = 2{,}500{,}000\text{ ns}$（$2.5\text{ ms}$）：

1. 两端定时器实际读出的四个计数值：
    - $\hat{T}_{\text{round1}} = 1.000010 \times (66.7128 + 1{,}000{,}000) = 1{,}000{,}076.7135\text{ ns}$
    - $\hat{T}_{\text{reply1}} = 0.999990 \times 1{,}000{,}000 = 999{,}990.0000\text{ ns}$
    - $\hat{T}_{\text{reply2}} = 1.000010 \times 2{,}500{,}000 = 2{,}500{,}025.0000\text{ ns}$
    - $\hat{T}_{\text{round2}} = 0.999990 \times (66.7128 + 2{,}500{,}000) = 2{,}500{,}041.7121\text{ ns}$
2. 代入非对称 DS-TWR 公式：
    - 分子 $= (1{,}000{,}076.7135 \times 2{,}500{,}041.7121) - (999{,}990.0000 \times 2{,}500{,}025.0000)$
        $= 2.50023344335 \times 10^{12} - 2.50000000225 \times 10^{12} = \mathbf{233{,}441{,}100\text{ ns}^2}$
    - 分母 $= 1{,}000{,}076.7135 + 2{,}500{,}041.7121 + 999{,}990.0000 + 2{,}500{,}025.0000 = \mathbf{7{,}000{,}133.4256\text{ ns}}$
    - 解出飞行时间：

        $$\hat{t}_p = \frac{233{,}441{,}100}{7{,}000{,}133.4256} = \mathbf{33.3481\text{ ns}} \quad (\text{甚至在 } e_A = +20\text{ ppm}, e_B = +20\text{ ppm 同向偏快时误差也仅 } 0.67\text{ ps!})$$

3. **残余测距误差**：从 SS-TWR 的 **$+3.00\text{ m}$** 直接坍缩至 **$< 0.2\text{ mm}$（亚毫米级）**！（工程代码实现注意：分子 $\hat{T}_{\text{round1}} \hat{T}_{\text{round2}}$ 以 $15.65\text{ ps}$ 芯片计数 Tick 表示时高达 $10^{16} \sim 10^{18}$，**C 语言代码中必须使用 `int64_t` / `__int128` 64 位以上定点数或双精度 `double` 计算分子，严禁用 32 位整型或单精度 `float`（24 位有效尾数直接损失精度爆出几米截断噪声！）**）。

---

## 4. 失效边界与一对多扩展优化

1. **高速相对运动引起的多普勒/位移走偏边界**：DS-TWR 的推导前提是**在 Poll $\to$ Resp $\to$ Final 这 $3.5\text{ ms}$ 交互窗口内，目标真实距离 $t_p$ 保持近似静止**。如果测量对象是相对时速 $120\text{ km/h}$（$33.3\text{ m/s}$）迎面交会的车辆，在 $3.5\text{ ms}$ 窗口内两车距离已经缩短了 $33.3 \times 0.0035 \approx \mathbf{11.7\text{ cm}}$，导致 $t_{p1} \neq t_{p2} \neq t_{p3}$ 产生动态运动偏置——高速场景必须把 `T_reply` 压到 $200 \sim 400\ \mu\text{s}$ 以内！
2. **一对多广播 DS-TWR（One-to-Many Ranging）减包设计**：如果 1 枚标签分别跟 4 个基站单独跑三帧握手，需要 $4 \times 3 = 12$ 帧。FiRa MAC（IEEE 802.15.4z 多节点模式）将它压缩为 **$2 + N$ 帧**：标签发 **1 帧广播 Poll** $\to$ 4 个基站按预设微时隙依次回复 4 帧 **Resp 1..4** $\to$ 标签最后发 **1 帧广播 Final**（内含发给全部 4 个基站的各自 $T_{\text{round1}, i}$ 与 $T_{\text{reply2}, i}$ 列表），仅用 **6 帧**一次性算完 4 条无频偏 DS-TWR 距离！

---

## 参考文献

[1] IEEE Std 802.15.4z-2020, *IEEE Standard for Low-Rate Wireless Networks—Amendment 1: Enhanced Ultra Wideband (UWB) PHYs and Associated Ranging Techniques*, Aug. 2020.  
[2] D. Neirynck, E. Luk, and M. McLaughlin, "An Alternative Double-Sided Two-Way Ranging Method," in *Proc. 13th Workshop on Positioning, Navigation and Communications (WPNC)*, Bremen, Germany, Oct. 2016, pp. 1–4.  
[3] FiRa Consortium, *FiRa MAC & PHY Technical Requirements Specification*, v2.0, 2023.
