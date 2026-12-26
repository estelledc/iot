---
schema_version: '1.0'
id: iot-radio-certification-process
title: IoT无线设备射频认证流程与测试
layer: 2
content_type: tutorial
difficulty: intermediate
reading_time: 20
prerequisites:
  - frequency-band-regulation-iot
  - antenna-testing-ota-measurement
tags:
  - 射频认证
  - FCC
  - CE RED
  - SRRC
  - EMC
  - 预认证模组
  - 杂散辐射
---
# IoT无线设备射频认证流程与测试

无数物联网硬件创业团队都有过相同的惨痛教训：样机在实验室跑通了所有功能、App 界面丝滑、模具也开好了，结果量产前一周送到认证实验室做暗室摸底测试——**$3\text{ m}$ 法辐射杂散（Radiated Spurious Emissions）在二次谐波处直接超标 $+11\text{ dB}$ 亮红灯**！为了把这 $11\text{ dB}$ 压下去，不得不推翻整版 PCB 重新加屏蔽罩、改 $\pi$ 型滤波器和换开关电源芯片，不仅多烧掉数万美元暗室复测费，更错过了整个季度的客户交付窗口。

无线电频谱是国家强制管制的公共资源，任何带发射机的 IoT 产品上市销售前都必须通过目标市场的**强制性射频合规认证（FCC / CE RED / SRRC / TELEC）**。吃透核心测试指标的物理换算公式、“预认证模组”的真正豁免边界与认证周期预算，是硬件架构师在画第一张原理图前就必须掌握的生存课。

---

## 1. 全球四大主力市场强制射频认证体系对照

| 市场区域 | 强制认证与法规锚点 | 监管机构 / 发证路径 | 核心测试大项 | 典型周期与直接测试费区间（单频段） |
|---|---|---|---|---|
| **中国大陆** | **SRRC**（无线电发射设备型号核准）+ 3C（部分品类的安全/EMC） | 工信部无线电管理局（国家指定检测机构实测） | 发射功率、频率容限、占用带宽、带外杂散辐射 | $6 \sim 10\text{ 周}$；约 $3,000 \sim 8,000\text{ USD}$ |
| **美国** | **FCC ID**（47 CFR Part 15C 免授权 / Part 22/24/27 蜂窝）+ Part 15B（无意辐射体 EMC） | FCC 授权发证机构（TCB）审核，公开可查 | 传导/辐射功率、6 dB/20 dB 带宽、限制频段杂散、SAR/MPE 电磁暴露 | 预认证模组整机 $2\sim 4\text{ 周}$（$3,000\sim 6,000\text{ USD}$）；芯片级自研 $6\sim 10\text{ 周}$（$10,000\sim 20,000\text{ USD}$） |
| **欧盟** | **CE RED**（无线电设备指令 2014/53/EU，含 2025 年起强制的 **RED DA 网络安全条款 EN 18031**） | 厂商自我声明（DoC，遵循协调标准如 ETSI EN 300 328 / 300 220）或公告机构（NB） | 射频（Art. 3.2）+ 电磁兼容（Art. 3.1b，EN 301 489）+ 安规（Art. 3.1a，EN 62368-1）+ **网络安全（Art. 3.3 d/e/f）** | $4 \sim 8\text{ 周}$；约 $8,000 \sim 18,000\text{ USD}$ |
| **日本** | **TELEC / MIC**（电波法技术基准适合证明，Giteki 技适标志） | 日本总务省认可注册认证机构（RCB） | 射频指标 + 强制 **920 MHz LBT 载波侦听时长**与防修改封装审查 | $4 \sim 8\text{ 周}$；约 $4,000 \sim 9,000\text{ USD}$ |

---

## 2. 射频暗室必考硬核指标与单位换算手算算例

实验室里最容易把硬件工程师绕晕的是两套不同单位体系：**FCC 限值用 $3\text{ m}$ 距离处的电场强度 $E$（单位 $\text{dB}\mu\text{V/m}$）**，而**射频芯片手册与欧洲 ETSI 用等效全向辐射功率 $\text{EIRP}$（单位 $\text{dBm}$）**。

### 2.1 场强（$\text{dB}\mu\text{V/m}$）与辐射功率（$\text{dBm}$）的精确物理换算公式

在自由空间距离 $d$（米）处，功率密度 $S = \frac{\text{EIRP}_{\text{W}}}{4\pi d^2} = \frac{E_{\text{V/m}}^2}{Z_0}$（其中自由空间波阻抗 $Z_0 = 120\pi \approx 377\,\Omega$）。消去 $S$ 得 $E_{\text{V/m}} = \frac{\sqrt{30 \cdot \text{EIRP}_{\text{W}}}}{d}$。两边取分贝并换算至 $\text{dB}\mu\text{V/m}$ 与 $\text{dBm}$（$1\text{ W} = 10^3\text{ mW}$，$1\text{ V} = 10^6\,\mu\text{V}$）：

$$E(\text{dB}\mu\text{V/m}) = \text{EIRP}(\text{dBm}) + 104.77 - 20\log_{10}(d_{\text{m}})$$

在标准 **$d = 3\text{ m}$ 电波暗室**中，$20\log_{10}(3) = 9.54\text{ dB}$，因此记住这条射频工程师保命恒等式：

$$E_{3\text{m}}(\text{dB}\mu\text{V/m}) = \text{EIRP}(\text{dBm}) + \mathbf{95.23}$$

### 2.2 不跳步手算：为什么 $2.4\text{ GHz}$ BLE/Wi-Fi 节点极易栽在 FCC 限制频段二次谐波？

**工程场景**：一款 $2.4\text{ GHz}$ BLE/Wi-Fi 物联网传感器工作在信道 $f_0 = 2440\text{ MHz}$，基波发射功率 $\text{EIRP}_0 = +10\text{ dBm}$。
1. **查 FCC 47 CFR §15.205 & §15.209 限制频段硬红线**：
    二次谐波频率 $2 f_0 = \mathbf{4880\text{ MHz}}$，恰好掉进了美国航空导航与射电天文保护的 **Restricted Band（$4500\sim 5150\text{ MHz}$）**！FCC §15.209 规定 $960\text{ MHz}$ 以上限制频段的 $3\text{ m}$ 平均电场强度绝对上限为 **$500\,\mu\text{V/m}$**：

    $$E_{\text{limit,avg}} = 20\log_{10}(500) = \mathbf{53.98\text{ dB}\mu\text{V/m}}\quad (\text{峰值上限再放宽 }+20\text{ dB} = 73.98\text{ dB}\mu\text{V/m})$$

2. **折算成允许的最大二次谐波辐射功率 $\text{EIRP}_{2f_0,\max}$**：

    $$\text{EIRP}_{2f_0,\max} = 53.98 - 95.23 = \mathbf{-41.25\text{ dBm}}$$

3. **核对芯片输出与滤波余量**：
    假如你选用的低成本 SoC 功放二次谐波抑制度仅为 $-35\text{ dBc}$（即 $4880\text{ MHz}$ 处功放引脚输出杂散功率高达 $+10 - 35 = \mathbf{-25.0\text{ dBm}}$），外接 PCB 天线在 $4.88\text{ GHz}$ 处仍有 $-2\text{ dBi}$ 寄生辐射（净输出 $-27.0\text{ dBm}$），距离 $-41.25\text{ dBm}$ 红线整整**超标 $+14.25\text{ dB}$**！
    因此必须在功放输出端串入一级 $2.45\text{ GHz}$ 陶瓷低通滤波器（LPF）或 $\pi$ 型匹配滤波网络（在 $4.88\text{ GHz}$ 处提供 $\ge 25\text{ dB}$ 衰减），把二次谐波压低至 $-52.0\text{ dBm}$（留足 $10.7\text{ dB}$ 产线器件公差余量），才能一次过暗室！

---

## 3. “预认证模组（Pre-Certified Module）”到底省了什么、绝不能省什么？

很多团队为了省钱省时间，选用带 FCC ID / CE / SRRC 证书的屏蔽罩成品模组（如 ESP32-WROOM、nRF52840 模组、移远蜂窝模组），却误以为“贴了预认证模组，整机就不用做任何认证测试了”——这是极易导致海关扣货的严重误解！

```text
整机上市合规边界拆解 (采用预认证无线模组时):
  ✅ 可直接继承复用 (免重测): 模组自身的传导射频测试 (发射功率, 占用带宽, 频率容限, 调制特性)
  ⚠️ 必须整机复测 (绝不可省!):
     1. 整机无意辐射体 EMC (FCC Part 15B / EN 55032): 主控 MCU、DC-DC 降压电感、屏幕排线照样会超标辐射!
     2. 整机辐射杂散抽查 (Spot-check RSE): 尤其是更换了不同型号/更高增益天线，或外壳含金属镀层时!
     3. 电气安全 (EN 62368-1 / UL) 与 电磁暴露评估 (SAR/MPE，距离人体 <20 cm 的穿戴设备必测 SAR!)
     4. 多模共址发射 (Co-location): 若板上同时贴了 4G 模组 + Wi-Fi 模组且可能同时发射，必须测互调杂散!
```

**预认证模组 vs 芯片级自研（Chip-Down）的经济盈亏点**：
芯片级自研（COB/SoC 直贴主 PCB）每片 BOM 比预认证模组便宜约 $0.8 \sim 1.8\text{ USD}$，但单区多出 $10,000 \sim 25,000\text{ USD}$ 的全项射频认证与暗室整改费（且全球 3 大区叠加可达 $50,000\text{ USD}$ 以上）。简单一算便知：**年出货量低于 $30,000 \sim 50,000$ 台的物联网硬件，无脑优先选用带屏蔽罩的预认证模组**；只有年出货十万台级以上的消费爆款或极端微型穿戴设备，才值得投入团队做芯片级自研射频认证。

---

## 4. 真实失效边界与暗室一次通过的工程铁律

1. **认证必须烧录专用“射频定频测试固件（RF Test Firmware）”**：
    正常业务固件里的传感器每小时才醒来发 $50\text{ ms}$ 包，在暗室里频谱仪根本抓不到连续稳定包络！送测前必须提前准备好串口指令可控的定频测试固件，支持将芯片一键切换至**低/中/高三个频点、最大发射功率、100% 连续调制波（Modulated CW）及单音未调制载波（Unmodulated CW）模式**，并能锁定最低/最高速率与跳频开关。
2. **FCC 标识与“禁止换更大增益天线”的法律红线**：
    使用预认证模组沿用其 FCC ID 时，必须在产品外壳显眼处丝印 `Contains FCC ID: XXXXX`，且外接天线的实测峰值增益**绝对不得超过该模组原始认证报告里批准的最大天线增益**（例如原报告仅批准 $2.0\text{ dBi}$ 全向天线，你私自换成 $5.0\text{ dBi}$ 高增益天线会使 EIRP 暴涨 $+3\text{ dB}$ 直接导致原 FCC ID 失效，必须走 Class II Permissive Change 重新报备测试！）。
3. **欧盟 CE RED 网络安全强制红线（EN 18031，2025 年 8 月起强制执行）**：
    过去很多团队只关心射频和 EMC，但欧盟已正式强制实施 RED Delegated Act（Article 3.3 d/e/f，对应 **EN 18031-1/2/3** 协调标准）：凡联网无线设备出厂**严禁使用硬编码通用默认密码**、必须提供加密安全固件升级机制与网络防滥用保护，否则即使射频暗室全绿也无法加贴 CE 标志进入欧洲市场。

## 参考文献

[1] Federal Communications Commission (FCC), *Code of Federal Regulations, Title 47, Part 15 — Radio Frequency Devices* (§15.205, §15.209, §15.247), 2024.
[2] European Parliament and Council, *Directive 2014/53/EU on Radio Equipment (RED)* and Delegated Regulation (EU) 2022/30 (Cybersecurity), Official Journal of the European Union.
[3] ETSI, *Wideband transmission systems; Data transmission equipment operating in the 2,4 GHz band; Harmonised Standard for access to radio spectrum*, ETSI EN 300 328 V2.2.2, July 2019.
[4] ETSI, *Short Range Devices (SRD) operating in the frequency range 25 MHz to 1 000 MHz*, ETSI EN 300 220-2 V3.3.1, 2018.
[5] CEN/CENELEC, *Common security requirements for radio equipment — Part 1: Internet connected radio equipment*, EN 18031-1:2024, Aug. 2024.
[6] H. W. Ott, *Electromagnetic Compatibility Engineering*. Hoboken, NJ, USA: Wiley, 2009.
