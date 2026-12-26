---
schema_version: '1.0'
id: prototype-to-production-checklist
title: IoT硬件原型到量产的设计检查清单
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 15
prerequisites:
  - bom-cost-optimization-iot
  - testability-design-iot-hardware
  - ce-fcc-certification-iot
tags:
  - 量产
  - DFM
  - DFT
  - 认证
  - BOM
  - 检查清单
  - NPI
---
# IoT硬件原型到量产的设计检查清单

在实验室 $25\ ^\circ\mathrm{C}$ 桌面上手工焊接的 5 台物联网工程样机能够连上 MQTT 上报传感器读数，距离 10,000 台贴片产线稳定出货至少隔着四道生死关：**元器件批次公差与极端低温（$-20\ ^\circ\mathrm{C}\text{–}-40\ ^\circ\mathrm{C}$）压降边界**、**自动化 SMT 拼板与针床毫秒级节拍测试（DFM/DFT）**、**射频天线装壳失谐与法规强制认证（FCC/CE/SRRC/UN38.3）**，以及**工厂唯一身份密钥安全注入与调试口熔丝锁死**。任何在设计验证阶段（DVT）漏检的隐患，放大到万台量产（MP）现场返召回时，单台维修与物流代价往往超过硬件 BOM 成本的 20–50 倍 [1, 3]。本文按新产品导入（NPI）标准阶段门禁（EVT $\rightarrow$ DVT $\rightarrow$ PVT $\rightarrow$ MP）给出可直接用于硬件评审签核的量化计算与检查清单。

---

## 1. NPI 四阶段出口门禁与直通良率（RTY）/ 电池冷态压降手算

### 1.1 EVT → DVT → PVT → MP 阶段硬门槛

| 阶段 | 典型投产台数 | 核心工程目标 | 严禁带入下一阶段的出口硬判据（Exit Criteria） |
| :--- | :--- | :--- | :--- |
| **EVT（工程验证）** | $10\text{–}30$ 台 | 原理图与核心架构闭环 | 全功能跑通、电源纹波与时序达标、休眠底电流实测误差 $\le +15\%$、热成像最高结温有 $>15\ ^\circ\mathrm{C}$ 裕量 |
| **DVT（设计验证）** | $50\text{–}150$ 台（模具壳） | **设计冻结（Design Freeze）**与认证 | 装入正式注塑/压铸壳体完成高低温湿热循环（IEC 60068）、ESD $\pm 8\ \mathrm{kV}$ 接触 / $\pm 15\ \mathrm{kV}$ 空气放电（IEC 61000-4-2 [2]）、整机辐射杂散与 TRP/TIS 达标并送检强制认证 |
| **PVT（生产验证）** | $200\text{–}500$ 台（全产线） | 磨合夹具节拍与直通良率 | 100% 使用量产供应商正规卷带料（禁用散料）、工装针床 FCT + 密钥烧录节拍达标、**产线首次直通率 $\mathrm{RTY} \ge 97\%$**，SOP 作业指导书冻结 |
| **MP（批量量产）** | $1\,000+$ 台/批 | 一致性管控与工程变更（ECO） | 任何替代料（即使是阻容或二供 LDO）必须走正式 PCN/ECO 回归测试，严禁代工厂私自换料 |

### 1.2 不跳步算例一：产线滚动直通率（RTY）与烧录测试工位节拍账本

**（1）为什么每道工序 97% 良率合起来就是产线灾难？**
一条典型无线传感终端产线包含 4 道串联测试工序：① SMT 炉后 AOI/ICT（单站良率 $Y_1 = 98.5\%$）$\rightarrow$ ② PCBA 针床烧录与功能校准 FCT（$Y_2 = 96.5\%$）$\rightarrow$ ③ 射频综测仪传导/耦合校验（$Y_3 = 97.0\%$）$\rightarrow$ ④ 整机组装气密防水压差测试（$Y_4 = 98.0\%$）。整线**首次滚动直通率（Rolled Throughput Yield, RTY）**为各站乘积：

$$
\mathrm{RTY} = \prod_{k=1}^{4} Y_k = 0.985 \times 0.965 \times 0.970 \times 0.980 = \mathbf{90.34\%}
$$

这意味着每生产 $10\,000$ 台产品，就有 **$966$ 台不良品**堆积在维修工位等待人工拆壳排查（而拆装过一次防水密封圈的返修机现场进水失效率又比一次直通品高 $5\times$）。要把整线 $\mathrm{RTY}$ 推上 $\ge 97.0\%$，平均每道工序的单站一次通过率必须达到 $0.97^{1/4} = \mathbf{99.24\%}$ 以上！

**（2）工装烧录接口选型决定单台加工费（Tact Time 核算）**：
假设主控 Flash 固件镜像（含文件系统与无线协议栈）大小为 $2.0\ \mathrm{MB}$（$1.6 \times 10^7\ \mathrm{bits}$），月产能需求 $50\,000$ 台（单班每天有效工时 $8\ \mathrm{h} = 28\,800\ \mathrm{s}$，月工作 $22$ 天，要求节拍 $\le \frac{22 \times 28\,800}{50\,000} = \mathbf{12.67\ \mathrm{s}/\text{台}}$）：
- **错误原型做法**：只引出了 `115 200 bps` 串口 Bootloader 在线烧录——仅纯传输耗时就高达 $\frac{2.0 \times 10^6 \times 10\ \mathrm{bits/Byte}}{115\,200} = \mathbf{173.6\ \mathrm{s}}$（加上 Flash 扇区擦除超过 3 分钟/台），工厂被迫并联摆 $16$ 套工装夹具与工人才能按期交货，治具与人工摊销暴涨！
- **量产 DFT 标准做法**：① 大批量（$\ge 5\ \mathrm{k}$）主固件直接委托芯片原厂或烧录中心在贴片前**脱机预烧录卷带（Pre-Programming）**；② 产线一拖四并行弹簧针床（Pogo-Pin Jig）通过 $8\ \mathrm{MHz}$ SWD/SPI 仅注入 $4\ \mathrm{KB}$ 设备唯一证书、校准系数并跑自检指令——单板夹具压合到绿灯放行耗时仅 **$8\ \mathrm{s}$**，单套一拖四治具每小时即可吞吐 $\frac{3600}{8} \times 4 = \mathbf{1\,800\ \text{台}}$。

### 1.3 不跳步算例二：原型室温正常、冬季户外全掉线——锂亚电池低温内阻压降核算

野生环境水表、烟感与资产追踪器广泛采用标称 $V_{\mathrm{OC}} = 3.60\ \mathrm{V}$、高能量密度的**锂亚硫酰氯（$\mathrm{Li\text{-}SOCl_2}$，如 ER14505 AA 型）一次电池**。该电池因电极表面形成氯化锂钝化膜保自放电 $<1\%/\text{年}$，但钝化膜等效内阻 $R_{\mathrm{bat}}$ 在低温下急剧飙升：
- 室温 $+25\ ^\circ\mathrm{C}$ 新电池脉冲内阻 $R_{\mathrm{bat}}(25\ ^\circ\mathrm{C}) \approx 2.5\ \Omega$；
- 严冬 $-25\ ^\circ\mathrm{C}$ 且寿命中期钝化后，秒级脉冲内阻飙升至 **$R_{\mathrm{bat}}(-25\ ^\circ\mathrm{C}) \approx 16.0\ \Omega$**！

当 NB-IoT 或 Sub-GHz LoRa 功放在弱信号地下井盖内满功率（$+22\ \mathrm{dBm}$）发射瞬间，整机抽出脉冲电流 $I_{\mathrm{pulse}} = 130\ \mathrm{mA}$（持续 $200\ \mathrm{ms}$）：
- **实验室 $+25\ ^\circ\mathrm{C}$ 样机测试**：端电压 $V_{\mathrm{term}} = 3.60 - 0.130 \times 2.5 = \mathbf{3.28\ \mathrm{V}}$，完美高于 MCU 与射频最低欠压复位阈值 $V_{\mathrm{BOR}} = 2.10\ \mathrm{V}$，工程师以为万事大吉；
- **北方冬季 $-25\ ^\circ\mathrm{C}$ 现场发作**：端电压瞬间塌陷至：

    $$V_{\mathrm{term}}(-25\ ^\circ\mathrm{C}) = 3.60\ \mathrm{V} - 0.130\ \mathrm{A} \times 16.0\ \Omega = \mathbf{1.52\ \mathrm{V}} < V_{\mathrm{BOR}}\ (2.10\ \mathrm{V})\text{！}$$

    结果设备一发包就触发硬件欠压复位重启，重启后重连基站再发包又重启，数天内把电池彻底耗光！**签核铁律：凡高内阻一次锂电池搭配 $>30\ \mathrm{mA}$ 突发无线负载，BOM 必须并联一颗混合脉冲电容（HLC / 超级电容，如 $10\text{–}50\ \mathrm{F}$ 或低漏电双电层电容，低温内阻 $<0.3\ \Omega$）缓冲发射尖峰，并在 $-30\ ^\circ\mathrm{C}$ 温箱内用老化钝化电池实测最小端电压凹陷裕量 $\ge 300\ \mathrm{mV}$**。

---

## 2. 硬件 DFM / DFT / EMC 与射频装壳可执行检查表

### 2.1 原理图、PCB DFM 与针床 DFT 硬标准（对齐 IPC-A-610H / IPC-2221 [1]）

- **防呆与失效默认态**：所有 MOSFET 栅极、高阻使能脚（`EN`）、片选脚（`CS_N`）必须有明确的物理上/下拉电阻（严禁依赖 MCU 复位后未初始化前的内部弱上拉，否则启动瞬间半桥直通或外设误动作）；所有外部接线端子必须具备反接保护（理想二极管/PMOS）、过流自恢复保险丝（PPTC）与紧贴连接器入口的 TVS（走线必须“**连接器焊盘 $\rightarrow$ 先穿 TVS 焊盘 $\rightarrow$ 再进内部芯片**”，严禁留长支路 Stub [2]）。
- **SMT 拼板与光学基准**：小尺寸板拼板（Panelization）必须留 $\ge 5\ \mathrm{mm}$ 工艺夹持边（Breakaway Rail），对角放置 3 颗非对称 $\varnothing 1.0\ \mathrm{mm}$ 无阻焊裸铜光学定位点（Fiducial Marks，外围留 $\varnothing 2.0\ \mathrm{mm}$ 阻焊禁布区）；重型电感、屏蔽罩与大接插件统一布局在同一面避免二次过回流焊掉件；QFN 底部散热焊盘钢网按 $50\%\text{–}70\%$ 田字格开窗防止锡膏过多顶浮虚焊。
- **针床测试点（Test Points）几何红线**：所有测试点统一放在 PCB **同一底面（Bottom 面）**，焊盘直径 $\ge 0.8\text{–}1.0\ \mathrm{mm}$，**测试点中心间距 $\ge 1.27\ \mathrm{mm}$（50 mil，推荐 $\ge 2.0\ \mathrm{mm}$ 用粗壮耐用高寿命探针）**，距离高于 $3\ \mathrm{mm}$ 的邻近元器件边缘 $\ge 2.0\ \mathrm{mm}$；严禁把贴片元器件本身的焊盘或过孔直接充当针床顶针点（顶针压力会掩盖虚焊假象甚至顶裂 MLCC！）。

### 2.2 射频模组复用认证与锂电池运输合规防坑

1. **以为买了带 `FCC ID / CE / SRRC` 屏蔽罩认证模组整机就免测？**
    - 根据 **FCC KDB 996369** 模组集成规范 [4]，仅当完全沿用模组原厂认证时备案的**同类型且增益不高于备案值的天线**、保留规定天线净空且未与其他发射机共址并发时，方可复用模组射频传导授权（仍须补测整机 **FCC Part 15B 无意辐射 + 辐射杂散发射**）；在中国市场，若采用非独立完整受限模块或更改了板载天线形式，整机仍须申请 **SRRC 型号核准**。
    - **塑料外壳注塑混入碳黑导电色母惨案**：工业设计指定黑色 ABS/PC 外壳时，若注塑厂使用了高导电炭黑颜料或金属质感真空电镀漆，外壳在 $2.4\ \mathrm{GHz}$ 会变成高损耗电磁屏蔽罩，整机总全向辐射功率（TRP）瞬间暴跌 $10\text{–}15\ \mathrm{dB}$！DVT 必须用**真实色母量产模具壳**进微波暗室复测天线 $S_{11}$ 与有源 TRP/TIS。
2. **漏做锂电池 UN 38.3 导致货柜在海关港口被直接扣留**：
    - 任何内置锂离子或锂金属电池的 IoT 整机，无论空运还是海运出口，承运商均强制查验符合《联合国危险货物运输试验和Criteria手册》第 **38.3 节（UN 38.3：高度模拟、热冲击、振动、冲击、外短路、撞击、过充电、强制放电 8 项试验）**报告及 MSDS / $1.2\ \mathrm{m}$ 跌落报告 [5]。认证周期长达 4–6 周，必须在 EVT 选定电芯型号时直接向具备全套有效期内 UN 38.3 报告的电芯厂锁定料号。

---

## 3. 工厂自动化 FCT + 安全配给与出厂锁死流水线

量产固件绝不允许直接烧录开发期的 Debug 镜像。标准产线治具上位机与设备工厂自检模式（Factory Test Mode）必须对每台下线设备生成绑定唯一硬件 `UID` 的结构化质检日志上传 MES 数据库，并在最后一拍执行**不可逆调试口加锁** [6]：

```python
from dataclasses import dataclass, asdict
import json
import time

@dataclass
class FactoryFCTLimits:
    vdd_3v3_min_v: float = 3.234      # 3.3V +/- 2%
    vdd_3v3_max_v: float = 3.366
    sleep_current_max_ua: float = 18.0 # 深度休眠漏电硬门禁 (抓助焊剂残留或 MLCC 微裂漏电!)
    rssi_golden_min_dbm: float = -58.0 # 屏蔽箱固定衰减耦合下与金机对标 RSSI 下限
    freq_offset_max_ppm: float = 10.0  # 射频载波晶振频偏门禁

def evaluate_unit_fct(uid_hex: str, fw_ver: str, meas: dict,
                      se_cert_verified: bool, debug_port_locked: bool,
                      limits: FactoryFCTLimits = FactoryFCTLimits()) -> str:
    """
    产线单台 FCT 自动判据与 MES 追溯记录生成（任何一项超限立即阻断打包并打印不良码）
    """
    failures = []
    if not (limits.vdd_3v3_min_v <= meas["vdd_3v3_v"] <= limits.vdd_3v3_max_v):
        failures.append("E01_VDD_OUT_OF_SPEC")
    if meas["sleep_current_ua"] > limits.sleep_current_max_ua:
        failures.append("E02_HIGH_SLEEP_LEAKAGE")
    if meas["coupled_rssi_dbm"] < limits.rssi_golden_min_dbm:
        failures.append("E03_RF_PATH_LOSS_FAIL")
    if abs(meas["xtal_ppm"]) > limits.freq_offset_max_ppm:
        failures.append("E04_XTAL_FREQ_OFFSET")
    if not se_cert_verified:
        failures.append("E05_PROVISIONING_CERT_FAIL")
    if not debug_port_locked:
        failures.append("E06_SWD_JTAG_UNLOCKED")

    record = {
        "device_uid": uid_hex,
        "fw_version": fw_ver,
        "timestamp_utc": int(time.time()),
        "pass": len(failures) == 0,
        "failure_codes": failures,
        "measurements": meas,
        "limits_applied": asdict(limits),
    }
    return json.dumps(record, ensure_ascii=False)
```

> **最易被漏掉的致命一击**：**深度休眠微安电流测试（`E02_HIGH_SLEEP_LEAKAGE`）是产线最好的无损显微镜**——一颗焊接后产生肉眼不可见机械微裂纹的 $0402$ MLCC、清洗不彻底的助焊剂离子桥接，或者某颗 GPIO 虚焊悬空导致 CMOS 输入缓冲器处于半导通区，功能自检全部能过，但深度休眠电流会从正常的 $8\ \mu\mathrm{A}$ 变成 $280\ \mu\mathrm{A}$，使原本承诺 5 年续航的产品 2 个月就死在客户现场！每台下线必测休眠底电流，并在全部测试 PASS 后烧写 MCU 读保护（如 STM32 `RDP Level 1/2` 或 ESP32 `DIS_DOWNLOAD_MODE` / Flash Encryption eFuse），彻底关闭物理提取固件通道。

---

## 4. 参考文献

[1] IPC — Association Connecting Electronics Industries. *IPC-A-610H: Acceptability of Electronic Assemblies*, 2020; & *IPC-2221B: Generic Standard on Printed Board Design*.
[2] International Electrotechnical Commission. *IEC 61000-4-2:2008 Electromagnetic Compatibility (EMC) — Part 4-2: Testing and Measurement Techniques — Electrostatic Discharge Immunity Test*, 2008.
[3] International Electrotechnical Commission. *IEC 62368-1:2023 Audio/Video, Information and Communication Technology Equipment — Part 1: Safety Requirements*, 4th ed., 2023.
[4] Federal Communications Commission (FCC). *KDB 996369 D04: Modular Transmitter Integration Guide — Guidance for Host Product Manufacturers*, 2020; & *ETSI EN 300 328 V2.2.2*.
[5] United Nations Economic Commission for Europe (UNECE). *Manual of Tests and Criteria*, Part III, Sub-section 38.3 (*Lithium Metal and Lithium Ion Batteries*), Rev. 7.
[6] NIST. *NISTIR 8259A: IoT Device Cybersecurity Capability Core Baseline* (Device Identification, Configuration, and Logical Access Protection), 2020.
