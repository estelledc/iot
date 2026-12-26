---
schema_version: '1.0'
id: dynamic-spectrum-access
title: 动态频谱接入技术：从固定车道到智能导航
layer: 2
content_type: technical_analysis
difficulty: intermediate
reading_time: 20
prerequisites:
  - cognitive-radio-spectrum
  - frequency-band-regulation-iot
  - iot-spectrum-sharing-dynamic
tags:
  - DSA
  - CBRS
  - NR-U
  - 频谱感知
  - LBT
  - 认知无线电
  - SAS
---

# 动态频谱接入技术：从固定车道到智能导航

## 1. 静态频谱分配的僵局：为什么一边频谱拥堵，一边大量频段空置？

传统无线电监管采用“静态独占划分”：每个频段在行政上永久指配给单一业务（如地面电视广播、军用雷达或某一家蜂窝运营商）。这种模式在 IoT 设备爆发后造成了严重的结构性失衡：

- **免许可 ISM 频段（2.4 GHz / 5 GHz / Sub-GHz）极度拥挤**：Wi-Fi、蓝牙、Zigbee、微波炉挤在几百 MHz 带宽内互相碰撞；
- **大量许可频段在时间与空间上长期空闲**：美国 FCC 频谱政策工作组实测指出，在任意给定时刻与地理位置，已分配的许可频段平均利用率仅 $15\%\text{–}85\%$，大量 UHF 电视频段与雷达频段处于闲置状态。

**动态频谱接入（DSA, Dynamic Spectrum Access）** 打破“一刀切独占”规则，允许次级设备或非授权系统在**不干扰授权主用户（Incumbent）**的前提下，按时间、空间与频率动态借用或公平竞争频谱资源。

---

## 2. DSA 三大工程落地范式

经过二十年演进，真正进入全球商用无线标准的 DSA 并非全靠终端盲目猜频，而是收敛为三大工程范式：

| DSA 范式 | 核心协调机制 | 典型商用标准与频段 | 主用户保护确定性 | 典型接入开销 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 基于地理位置数据库（Database-Driven）** | 终端/基站上报经纬度，向云端授权系统申请可用信道与最大发射功率 | **美国 CBRS（3.55–3.70 GHz，SAS 三层共享）**、TVWS 数据库 | **极高**（中心仲裁，支持雷达退避） | 需联网鉴权与周期心跳（分钟级） |
| **2. 基于许可共享（LSA / eLSA）** | 主用户与少数持牌运营商签商业共享合同，通过控制面接口动态交接频段 | 欧洲 2.3–2.4 GHz LSA、3.8–4.2 GHz 园区专网 | **高**（可控可追责，保障 QoS） | 仅限于持牌或园区级专网基站 |
| **3. 基于免许可竞争（LBT 先听后说）** | 发射前本地测量信道能量（CCA/ED），忙则随机退避，无需中心数据库 | **Wi-Fi (CSMA/CA)、5G NR-U (3GPP Rel-16/17)、ETSI Sub-GHz LBT** | 面向同级免许可系统公平共存 | 亚毫秒级本地检测，高密度下吞吐受碰撞制约 |

---

## 3. 核心机制剖析：5G NR-U 的 Cat-4 LBT 与 CBRS 三层共享

### 3.1 5G NR-U 与 Wi-Fi 共存的 Cat-4 LBT 状态机（3GPP TS 37.213）

当 5G 基站进入免许可 5 GHz / 6 GHz 频段（NR-U）时，如果不做退让，蜂窝的连续帧调度会彻底饿死同频的 Wi-Fi 路由器。3GPP 与 ETSI EN 301 893 强制规定 NR-U 在发起信道占用（COT）前必须执行 **Type 1（原 Cat-4）随机退避 LBT**：

```text
[有数据待发] -> [监听初始延迟期 T_d = 16 us + m_p * 9 us]
                       │
         信道全程空闲? ├── 否 -> 重新等待信道变闲并重启 T_d
                       ▼ 是
           [从 [0, CW_p] 均匀抽取随机退避计数器 N]
                       │
         每经过 1 个 9 us 空闲时隙 -> N = N - 1（若遇忙则冻结 N，待闲且过 T_d 后继续）
                       │
                    N == 0 ?
                       ▼ 是
        [抢占信道，在最大占用时间 MCOT (如 2~8 ms) 内连续发送数据]
                       │
        收端 HARQ NACK 比例 >= 80%? -> 是：竞争窗口翻倍 CW_p = min(2*(CW_p+1)-1, CW_max)
                                   -> 否：重置 CW_p = CW_min
```

### 3.2 CBRS 三层动态授权架构（3.55–3.70 GHz）

美国 FCC 将 150 MHz 带宽的 3.5 GHz 雷达频段开放为 **CBRS（Citizens Broadband Radio Service）**，由云端 **SAS（Spectrum Access System）** 与沿海环境感知网络（ESC）协同管理三层优先级：
1. **Tier 1（主用户 Incumbent）**：美国海军舰载雷达与固定卫星地面站，拥有绝对优先权；
2. **Tier 2（优先接入许可 PAL）**：通过拍卖获得特定县域内最多 4 个 $10\text{ MHz}$ 信道（总计不超过 $70\text{ MHz}$）的优先保护权；
3. **Tier 3（通用授权接入 GAA）**：类似“有秩序的免许可”，任何企业/工厂只要部署合规的 CBSD 基站向 SAS 注册，即可免费使用剩余空闲信道（至少保底 $80\text{ MHz}$）搭建工业私有 LTE/5G 专网。

---

## 4. 定量算例：Cat-4 LBT 退避时延计算与冲突概率评估

假设在工业园区 5 GHz 免许可频段中，一台 5G NR-U 接入点与多台 Wi-Fi 6 设备同频共存，NR-U 传输最高优先级控制类业务（优先级等级 $p = 1$，参考 3GPP TS 37.213 Table 4.1.1-1）：
- 初始延迟期参数 $m_p = 1$，固定间隙 $T_f = 16\ \mu\text{s}$，单次 CCA 时隙 $T_{\text{sl}} = 9\ \mu\text{s}$；
- 最小竞争窗口 $CW_{\min} = 3$，最大竞争窗口 $CW_{\max} = 7$，最大信道占用时间 $MCOT = 2\text{ ms}$。

### 4.1 首次接入的期望退避时间
1. **初始固定延迟期 $T_d$**：

    $$
    T_d = T_f + m_p \cdot T_{\text{sl}} = 16\ \mu\text{s} + 1 \times 9\ \mu\text{s} = 25\ \mu\text{s}
    $$

2. **首次接入随机退避计数器 $N \sim \text{Uniform}\{0, 1, 2, 3\}$ 的期望值**：

    $$
    \mathbb{E}[N] = \frac{0 + 3}{2} = 1.5\text{ 个时隙}
    $$

3. **空闲信道下的平均 LBT 监听总耗时**：

    $$
    \mathbb{E}[T_{\text{LBT}}] = T_d + \mathbb{E}[N] \cdot T_{\text{sl}} = 25 + 1.5 \times 9 = 38.5\ \mu\text{s}
    $$

### 4.2 双节点同时结束空闲等待时的首次碰撞概率
若同一时刻有 2 个同等优先级的节点（均为 $CW_{\min} = 3$，各有 $4$ 个离散退避值可选）同时启动退避，二者恰好抽中相同 $N$ 值并在同一微秒同时发射导致碰撞的概率为：

$$
P_{\text{coll}}(2) = \frac{4}{4 \times 4} = \frac{1}{4} = 25\%
$$

若将业务降为普通尽力而为流量（$p = 3$，$CW_{\min} = 15$，共 16 个可选值），双节点首次碰撞概率立刻降至 $1/16 = 6.25\%$，但平均随机退避时延上升至 $16 + 3\times 9 + 7.5\times 9 = 110.5\ \mu\text{s}$。这就是 LBT 在**接入时延**与**碰撞概率**之间的直接数学权衡。

---

## 5. 失效边界与工程代价

1. **LBT 无法提供硬确定性时延（URLLC 冲突）**：只要信道被邻居 Wi-Fi 节点持续占用，LBT 退避计数器就会被无限期冻结，无法像许可频段 5G 或 TSN 那样给出严格的最坏时延上界。因此安全关键的工业闭环控制仍需使用许可专网频段或受 SAS 保护的 PAL 信道。
2. **隐藏终端（Hidden Node）与暴露终端问题**：LBT 只能在**发射端**检测能量，若两个发射节点彼此听不见对方，却同时对中间同一个接收机造成同频干扰，LBT 能量检测就会失效（需付出 RTS/CTS 控制握手开销缓解）。
3. **数据库型 DSA（CBRS）的强制退避与回传依赖**：一旦沿海 ESC 传感器检测到海军雷达信号，SAS 会指令受影响区域的 GAA/PAL 基站在 **60 秒内**强制迁频或关停发射；且 CBSD 基站必须具备稳定的公网回传连接以维持与 SAS 的心跳（断联超时后基站将被迫停止射频发射）。

---

## 6. 参考资料

- 3GPP TS 37.213 V17.5.0, *Physical layer procedures for shared spectrum channel access* (NR-U Type 1 / Type 2 LBT 与竞争窗口调整规范), 2023.
- ETSI EN 301 893 V2.1.1, *5 GHz RLAN; Harmonised Standard covering the essential requirements of article 3.2 of Directive 2014/53/EU* (欧洲 5 GHz LBT 强制合规规范), 2017.
- FCC 47 CFR Part 96, *Citizens Broadband Radio Service (CBRS)* (3.55–3.70 GHz 三层动态频谱共享法规与 SAS 规范).
- Q. Zhao and B. M. Sadler, "A Survey of Dynamic Spectrum Access," *IEEE Signal Processing Magazine*, vol. 24, no. 3, pp. 79–89, May 2007.
