---
schema_version: '1.0'
id: sbom-software-supply-chain
title: SBOM 软件物料清单在 IoT 中的实践
layer: 6
content_type: technical_analysis
difficulty: intermediate
reading_time: 18
prerequisites:
  - supply-chain-security-iot
  - firmware-security
tags:
- SBOM
- 软件物料清单
- SPDX
- CycloneDX
- 供应链安全
- VEX
- 合规
- 固件
---
# SBOM 软件物料清单在 IoT 中的实践

当上游基础开源库突发核弹级远程代码执行漏洞（如 `mbedTLS` X.509 缓冲区溢出、`lwIP` DNS 响应堆越界或 `libwebp` 哈夫曼表越界）时，物联网设备制造商面临的灵魂拷问不是“会不会写补丁”，而是：**“我们过去五年出货的 40 款网关和传感器固件里，究竟哪几款静态编译进了这个受影响版本的源码？受影响的函数路径在我们的编译宏配置下到底有没有被链接进最终烧录的 `.bin`？”**

在云原生容器环境里，扫描器只需读一眼 `/var/lib/dpkg/status` 或 `package-lock.json` 就能秒出答案；但在**无包管理器、全静态链接（Static Linking）、剥离了全部符号表（`strip --strip-all`）且夹杂芯片原厂闭源二进制 SDK（`.a` / `.blob`）**的嵌入式固件中，事后对着裸二进制盲扫几乎是一场灾难。建立**构建期确定性软件物料清单（Software Bill of Materials, SBOM）**与**漏洞可利用性交换声明（VEX）**，是现代物联网工程与法规准入（如欧盟《网络韧性法案》CRA）的强制基础设施[1][4]。

## 一、嵌入式固件事后二进制扫描的失灵与构建期 SBOM 架构

为什么不能等到产品出厂后，拿 `Syft` 或 `binwalk` 去扫最终固件镜像来补交 SBOM？对照嵌入式交叉编译工具链的物理过程即可看清三道盲区：

```
[源码与多源依赖层]                     [交叉编译与链接期 (唯一完整真相点!)]         [最终量产 Flash .bin]
 • CMake / Zephyr west.yml            • 预处理器按 Kconfig 裁剪 #ifdef 宏         • 单一扁平裸机机器码
 • Yocto BitBake recipes       ───►   • arm-none-eabi-ld --gc-sections 剔除死函数 ──► • 零包管理数据库
 • 芯片厂闭源 Wi-Fi/BLE libphy.a       • strip 剥离所有 ELF 函数名与调试段 (.debug) • 版本字符串常被优化裁掉
```

1. **静态链接与死代码消除模糊了组件边界**：RTOS 固件（如 Zephyr、FreeRTOS + lwIP + mbedTLS）将几十个 C 库合并链接为单一的 `firmware.elf` 再转为裸 `firmware.bin`。如果库作者没在只读数据段保留显式的 `"mbedTLS 3.4.0"` 版本号常量字符串（或被链接器 `--gc-sections` 当作未引用常量裁掉），基于文件系统和字符串正则的扫描器漏报率接近 $100\%$。
2. **源码内联拷贝（Vendored / Copy-Pasted Code）泛滥**：嵌入式团队极喜欢直接把某个开源协议栈的几个 `.c/.h` 文件拷进自家 `src/third_party/` 目录并手工改几行代码，既无 Git Submodule 记录，也无标准包名，只有通过构建集成（Yocto `create-spdx.bbclass`[9]、Zephyr `west spdx` 或 CMake 源码树文件级 SHA-256 树指纹匹配）才能在编译瞬间精准捕获真实参与编译的每一个 `.c` 源文件。

### 两大机器可读标准格式选型：SPDX (ISO/IEC 5962) vs CycloneDX (ECMA-424)

| 工程对比维度 | **SPDX (v2.3 / v3.0)**[2] | **CycloneDX (v1.5 / v1.6)**[3] |
| --- | --- | --- |
| **标准归属与源起** | Linux Foundation · **ISO/IEC 5962:2021** 国际标准 | OWASP · **ECMA-424** 标准，原生面向应用与固件安全运营 |
| **构建工具原生支持** | **Yocto Project / OpenEmbedded**、**Zephyr RTOS (`west spdx`)**、Linux 内核构建默认直出 | **Trivy**[7]、**Syft**[6]、商业 SCA 与漏洞响应平台（Dependency-Track）首选 |
| **嵌入式特有建模优势** | 精确到每个编译源文件（File-level SHA-256）与开源许可证传染合规（GPL/LGPL 义务核查） | 原生支持 `type: "firmware"` / `"device"` 硬软嵌套组件树、密码资产清单（**CBOM**，盘点固件内所有硬编码算法以备后量子迁移）及内联 **VEX** 状态 |

二者均满足美国 NTIA 规定的 SBOM 七项最低要素[1]（供应商名、组件名、版本号、如 **PURL / CPE** 的唯一包标识符、组件间有向依赖图、SBOM 生成作者与时间戳），工程流水线常由 Yocto/Zephyr 在编译期自动导出精确的文件级 SPDX JSON，再在制品库中同步转换为 CycloneDX 接入每日增量漏洞监控。

## 二、定量消噪算例：为什么没有 VEX 可达性裁剪的 SBOM 会把团队淹死？

直接把嵌入式 Linux 网关构建出的完整 SBOM 丢进 NVD / OSV[11] 按“包名 + 版本号”做机械匹配，立刻会触发灾难性的**告警疲劳（Alert Fatigue）**——因为一个庞大的 Linux 内核或 `OpenSSL / BusyBox` 源码包每年关联上百个 CVE，而你的物联网网关实际上只启用了其中不到 $15\%$ 的配置宏！

引入 **VEX（Vulnerability Exploitability eXchange，CISA 标准状态空间：`not_affected`、`affected`、`fixed`、`under_investigation`）**[5][12]，结合编译期配置文件（`.config`）与未剥离中间产物 `firmware.elf` 的调用图（Call Graph）做三级自动化消噪，算一笔真实的某工业边缘网关（含 Linux 6.1、OpenSSL 3.0、BusyBox、Mosquitto 等共 $142$ 个组件）漏洞工单缩减账：

$$\text{有效高危修复集 } \mathcal{V}_{\text{action}} = \mathcal{V}_{\text{raw}} \;\setminus\; \left(\mathcal{V}_{\text{kconfig\_off}} \cup \mathcal{V}_{\text{gc\_unlinked}} \cup \mathcal{V}_{\text{iface\_isolated}}\right)$$

1. **原始包版本匹配（$\mathcal{V}_{\text{raw}}$）**：按 CPE 版本号扫出 **$320$ 个历史与新增 CVE**（仅 Linux Kernel 一个组件就占了 $215$ 个，涵盖蓝牙驱动、USB 摄像头驱动、实验性文件系统 `btrfs/xfs` 等）；
2. **第一级编译配置裁剪（$\mathcal{V}_{\text{kconfig\_off}}$）**：自动解析内核与 BusyBox 构建期 `.config`——本网关根本没有蓝牙和 USB 声卡硬件，`CONFIG_BT is not set`、`CONFIG_BTRFS_FS is not set`，对应源码压根没被编译进目标文件！自动签发 VEX `not_affected`（理由码：`code_not_present`），直接砍掉 **$238$ 个（削减 $74.4\%$）**；
3. **第二级 ELF 符号与链接死代码裁剪（$\mathcal{V}_{\text{gc\_unlinked}}$）**：在 CI 构建流水线执行 `strip` **之前**，归档带完整 DWARF 调试符号表的 `firmware.elf`，检查 OpenSSL 中某报出 CVE 的 `CMS_decrypt` 函数是否在 `--gc-sections` 后的符号表与自 `main()` 出发的可达调用图中。确认未被任何守护进程调用后，签发 `not_affected`（理由码：`vulnerable_code_not_in_execute_path`），再砍掉 **$56$ 个**；
4. **第三级物理接口与沙箱缓解核查（$\mathcal{V}_{\text{iface\_isolated}}$）**：剩余 $26$ 个代码可达漏洞中，$19$ 个仅监听本地回环或已熔断物理串口，外部网络攻击者无输入受控路径（`vulnerable_code_cannot_be_controlled_by_adversary`）；最终真正需要安全团队紧急发 OTA 补丁的 `affected` 漏洞浓缩为 **$7$ 个（净信噪比提升 $45.7$ 倍）**！

```json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.5",
  "vulnerabilities": [
    {
      "id": "CVE-2023-5678",
      "source": { "name": "NVD" },
      "analysis": {
        "state": "not_affected",
        "justification": "code_not_present",
        "detail": "网关构建配置已禁用对应协议子模块，目标函数未进入最终链接 ELF (.text 符号核验通过)。"
      },
      "affects": [{ "ref": "pkg:generic/openssl@3.0.11" }]
    }
  ]
}
```

## 三、法规硬约束（欧盟 CRA 2024/2847）与真实失效边界

1. **欧盟《网络韧性法案》（EU Cyber Resilience Act, Regulation (EU) 2024/2847）的技术硬指标**[4]：
   所有进入欧盟市场的联网硬件与嵌入式软件（除医疗/汽车等另有专法豁免外），制造商必须在技术合规档案中全程留存并随版本同步更新**至少覆盖顶层及传递依赖的机器可读格式 SBOM**，在产品标称支持期（一般不少于 5 年）内免费提供安全补丁，且在发现**已被积极利用的漏洞（Actively Exploited Vulnerability）后 24 小时内**向 ENISA/CSIRT 提交早期预警、72 小时内提交漏洞影响通告。没有构建期自动化 SBOM 的团队在 24 小时大限面前根本无法完成全产品线资产摸排。
2. **芯片原厂闭源二进制 SDK（Binary Blobs）的供应链黑洞**：
   在 Wi-Fi / BLE / 蜂窝基带 SoC 中，原厂常以预编译静态库（如 `libwpa_supplicant.a`、`libble_controller.a`）形式交付底层协议栈且不附带子级 SBOM。里面往往私自塞进了十年前的老版本 `zlib` 或 `cJSON`！工程采购准入门禁必须在供应商合同中强制要求一级芯片/模组商随 SDK 交付签名的子组件 SBOM，并对无法获取源码的闭源 `.a` 库在 CI 中运行二进制函数特征哈希指纹反查（如提取常量表与版本魔数交叉核验）[8]。
3. **SBOM 自身的机密性与防篡改绑定**：
   一份详尽列出设备全部未打补丁组件精确小版本号的 SBOM 如果在官网无鉴权裸奔下载，无异于直接给 VEXAIoT 等自动化攻击脚本递上一份“精确制导菜单”（EU CRA 亦明确规定制造商无需向公众无条件公开完整原始 SBOM，而是向市场监管机构或按受控信任角色共享[4][5]）。同时，每一份构建产出的 SBOM 必须使用 **Sigstore / Cosign 或企业 HSM 私钥做数字签名**，并将其目标产物字段严格绑定至同期烧录固件镜像的 `SHA-256` 摘要，防止“清单与实际烧进芯片的二进制两张皮”。

## 参考文献

[1] National Telecommunications and Information Administration (NTIA), "The Minimum Elements For a Software Bill of Materials (SBOM)," U.S. Department of Commerce Report Pursuant to Executive Order 14028, Jul. 2021.
[2] ISO/IEC and Linux Foundation, *Information technology — SPDX Specification V2.2.1 / SPDX v2.3*, ISO/IEC 5962:2021 (and SPDX v2.3 Release, 2022).
[3] Ecma International / OWASP Foundation, *ECMA-424: Object Capabilities for Software Bill of Materials (CycloneDX v1.5 / v1.6 Specification)*, 1st ed., Jun. 2024.
[4] European Parliament and Council of the European Union, "Regulation (EU) 2024/2847 on Horizontal Cybersecurity Requirements for Products with Digital Elements (Cyber Resilience Act)," Official Journal of the European Union, Nov. 2024.
[5] Cybersecurity and Infrastructure Security Agency (CISA), "Minimum Requirements for Vulnerability Exploitability eXchange (VEX)," CISA SBOM Working Group Technical Document, Apr. 2023.
[6] Anchore Inc., "Syft: CLI Tool and Go Library for Generating a Software Bill of Materials from Container Images and Filesystems," Technical Documentation, 2024.
[7] Aqua Security, "Trivy: Comprehensive Vulnerability and SBOM Scanner," Technical Documentation, 2024.
[8] A. Dann, H. Plate, B. Hermann, S. E. Ponta, and E. Bodden, "Identifying Challenges for OSS Vulnerability Scanners -- A Study & Test Suite," IEEE Trans. Software Engineering, vol. 48, no. 9, pp. 3613–3625, Sep. 2022.
[9] The Yocto Project, "Creating Software Bill of Materials (SPDX) in OpenEmbedded / BitBake (`create-spdx.bbclass`)," *Yocto Project Development Tasks Manual* v5.0, 2024.
[10] M. Souppaya, K. Scarfone, and D. Dodson, "Secure Software Development Framework (SSDF) Version 1.1," NIST Special Publication 800-218, Feb. 2022.
[11] Google Open Source Security Team, "OSV (Open Source Vulnerabilities) Schema and Distributed Database Specification," OpenSSF Specification v1.6, 2024.
[12] OASIS Standard, "Common Security Advisory Framework (CSAF) Version 2.0 (VEX Profile)," OASIS Open, Nov. 2022.
