---
schema_version: '1.0'
id: device-tree-embedded-linux
title: 设备树Device Tree在嵌入式Linux中的硬件描述
layer: 1
content_type: technical_analysis
difficulty: advanced
reading_time: 14
prerequisites:
  - embedded-linux-vs-rtos-iot
  - zephyr-rtos-device-driver-model
tags:
  - Device-Tree
  - DTS
  - 嵌入式Linux
  - Overlay
  - pinctrl
  - 硬件描述
  - Bootloader
---

# 设备树Device Tree在嵌入式Linux中的硬件描述

在 Linux 3.x 之前，ARM 生态充斥着数千份 `arch/arm/mach-*/board-*.c` 硬编码板级文件——哪怕两块工业网关主板用的是同一颗 NXP i.MX6ULL 或 Rockchip RK3568 SoC，仅仅把一颗 I²C 温湿度传感器的中断脚从 `GPIO1_IO04` 改焊到 `GPIO1_IO09`，就必须修改 C 源码、重新编译整颗几兆字节的内核镜像并维护一条独立分支。

**设备树（Device Tree）**将“**板卡上实际焊了哪些不可自动枚举的外设、它们的寄存器地址/引脚复用/中断号/电源域怎么连**”从 Linux 内核驱动 C 代码中彻底剥离出来，变成一份独立的层次化声明文件（`.dts`），编译为紧凑的二进制扁平设备树（`.dtb`, Flattened Device Tree）由 Bootloader（如 U-Boot）在启动瞬间传入内核。同一个通用 ARM64 内核镜像配上不同的 `.dtb`，即可无缝驱动成百上千款异构物联网主板。

---

## 1. 启动期全链路：从 `.dts` 源码到内核 `platform_device` 绑定

与 Zephyr RTOS 在编译期把设备树折叠成 C 宏不同，嵌入式 Linux 的设备树在**系统开机运行时被动态解析**：

```text
SoC 级共性定义 (.dtsi) + 主板定制 (.dts)
        │  1. C 预处理器 (cpp) 展开 #include 与宏定义 (如 GPIO_ACTIVE_LOW)
        ▼
设备树编译器 dtc (-I dts -O dtb) ──► 二进制扁平设备树 board.dtb (典型 30~120 KB)
        │  2. 存放于 eMMC/Flash 的 boot 分区，独立于内核 zImage / Image
        ▼
U-Boot 启动阶段: 加载内核至 DDR，加载 board.dtb 至 DDR (可动态合入 .dtbo Overlay 并修正 /memory、/chosen)
        │  3. 跳转内核入口，通过寄存器传递 DTB 物理地址 (ARM32: r2, ARM64: x0)
        ▼
Linux 内核启动: unflatten_device_tree() 展开为内存 struct device_node 树
        │  4. 遍历节点创建 platform_device / i2c_client，按 compatible 字符串匹配驱动 of_match_table
        ▼
调用驱动 probe(dev) ──► 通过 devm_gpiod_get / of_property_read_u32 读取硬件资源并激活外设
```

---

## 2. 核心语法要素与一份真实工业网关传感器节点解析

下面以一块基于 ARM SoC 的网关在 `i2c2` 总线上外挂一颗地址 `0x48` 的温度报警芯片（如 TI TMP102）并连接一根低有效报警中断脚 `GPIO3_12` 为例，逐行拆解设备树五大语法契约：

```dts
/dts-v1/;
#include "soc-base.dtsi"
#include <dt-bindings/gpio/gpio.h>
#include <dt-bindings/interrupt-controller/irq.h>

&iomuxc {
    /* 1. pinctrl 引脚复用与电气属性（驱动强度/上下拉）声明 */
    pinctrl_tmp102_irq: tmp102irqgrp {
        fsl,pins = <0x120 0x3A8 0x000 0x5 0x0 0x1B0B0>; /* 复用为 GPIO3_12，内部上拉 */
    };
};

&i2c2 {
    status = "okay";
    clock-frequency = <400000>; /* 400 kHz Fast-Mode */
    #address-cells = <1>;       /* 子节点 reg 地址字段占 1 个 32-bit cell */
    #size-cells = <0>;          /* I2C 从机无地址长度字段，故占 0 个 cell */

    board_temp: temp-sensor@48 {
        compatible = "ti,tmp102";              /* 驱动匹配黄金主键: "<厂商>,<型号>" */
        reg = <0x48>;                          /* 7-bit I2C 从机地址，须与 @48 一致 */
        pinctrl-names = "default";
        pinctrl-0 = <&pinctrl_tmp102_irq>;     /* phandle 引用引脚复用节点 */
        interrupt-parent = <&gpio3>;           /* 声明中断控制器归属 */
        interrupts = <12 IRQ_TYPE_EDGE_FALLING>; /* 12 号引脚，下降沿触发 */
        vcc-supply = <&reg_3v3_sensor>;        /* 电源域依赖：probe 前内核自动使能该 LDO */
    };
};
```

### 关键属性解析与地址单元计算规则
1. **`compatible` 匹配优先级**：可以写成字符串列表（如 `compatible = "bosch,bme280", "bosch,bmp280"`），内核按从左到右的顺序匹配 `of_match_table`，优先加载更精确的新型号驱动，找不到则优雅回退到兼容旧型号驱动。
2. **`#address-cells` 与 `#size-cells`**：规定直接子节点的 `reg = <addr1 size1 addr2 size2 ...>` 中每个地址和长度各占几个 32 位整数（cell）。在 64 位 ARM64 内存映射总线（`/soc`）下通常设 `#address-cells = <2>; #size-cells = <2>;`，因此一段起始物理地址 `0x00000000_40003000`、长度 `0x1000` 的外设寄存器须写成 `reg = <0x0 0x40003000 0x0 0x1000>;`；若漏写高位 `0x0`，驱动 `of_iomap()` 会读出完全错乱的 64 位地址导致内核 `Oops` 崩溃！
3. **`phandle` 引用（`&label`）**：`dtc` 编译器为每个被引用的标签节点分配唯一 32 位整数字段 `phandle`，把树状结构扩展为有向无环图，表达时钟（`clocks`）、复位（`resets`）、供电（`*-supply`）、DMA 通道与引脚复用之间的跨子树依赖。

---

## 3. 驱动侧 `OF` API 与运行期动态叠加层（Device Tree Overlay, `.dtbo`）

### 3.1 驱动侧如何零硬编码接管设备树资源

现代 Linux 驱动通过 `devm_*`（设备托管资源，卸载或出错自动释放防内存泄漏）与 `of_*` API 透明获取节点属性，无需关心底层具体是哪个 SoC：

```c
static int tmp102_probe(struct i2c_client *client) {
    struct device *dev = &client->dev;
    /* 1. 内核已自动按 pinctrl-0 配好引脚，并将 interrupts 解析为 client->irq */
    int irq = client->irq;
    /* 2. 读取可选自定义属性（若 DTS 未写则使用默认值） */
    u32 sample_ms = 500;
    device_property_read_u32(dev, "sample-interval-ms", &sample_ms);

    /* 3. 请求并使能 DTS 中 vcc-supply 指向的稳压器 */
    int ret = devm_regulator_get_enable(dev, "vcc");
    if (ret) return dev_err_probe(dev, ret, "failed to enable vcc supply\n");

    return devm_request_threaded_irq(dev, irq, NULL, tmp102_alert_isr,
                                     IRQF_ONESHOT, "tmp102", client);
}

static const struct of_device_id tmp102_of_match[] = {
    { .compatible = "ti,tmp102" },
    { /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, tmp102_of_match);
```

### 3.2 模块化扩展板利器：Device Tree Overlay（`.dtbo`）

在树莓派 HAT、BeagleBone Cape 或可插拔工业 IO 模块化网关上，主板底板固定，但客户现场会插拔不同的 LoRa / RS-485 / ADC 扩展子卡。**Device Tree Overlay** 允许把扩展子卡的硬件描述单独编译成几百字节的增量补丁 `lora-hat.dtbo`（编译时基础 `.dtb` 与补丁 `.dtbo` 均须加 `-@` 开关保留符号表 `__symbols__`）：
- **启动期叠加（U-Boot `fdt apply` 或树莓派 `config.txt` 的 `dtoverlay=`）**：最稳妥，在进内核前把补丁合并进内存中的 DTB；
- **运行期热叠加（ConfigFS `/sys/kernel/config/device-tree/overlays/`）**：适合带 FPGA 部分重配置或热插拔底板的系统，支持不重启 Linux 动态挂载新外设节点并触发 `probe()`。

---

## 4. 真实工程排查技巧与常见失效边界

1. **驱动 `probe()` 死活不执行的三步秒查法**：
   - 登录目标板检查 `/proc/device-tree`（即 `/sys/firmware/devicetree/base`），确认目标节点确实存在且 `cat status` 为 `okay`（很多 SoC 的 `.dtsi` 默认把所有外设标成 `status = "disabled"`，忘改 `okay` 是头号乌龙！）；
   - 核对 `/sys/kernel/debug/devices_deferred`：若设备卡在 **Deferred Probe（延迟探测）** 列表里，往往是因为 `vcc-supply` 对应的 PMIC 驱动或 `clocks` 节点未就绪，内核正无限等待依赖项；
   - 运行 `dtc -I fs /sys/firmware/devicetree/base` 可将当前内核实际生效的完整设备树反编译回可读文本，一眼揪出 U-Boot 动态改写或 Overlay 覆盖冲突。
2. **禁止在设备树里塞入“业务策略或易变用户参数”**：设备树规范（Devicetree Specification）与 Linux 上游社区严格规定：DTS **只描述物理硬件连接事实**（如接了哪颗传感器、最大支持 $400\text{ kHz}$），绝不应把 MQTT 服务器 IP、报警阈值温度 `85°C` 或云端 Token 写死在 `.dts` 里——业务配置必须放在用户态文件系统（`/etc/`）中管理。
3. **跨内核版本 Binding 破坏性变更与 YAML Schema 校验**：随着 Linux 5.x/6.x 全面转向 `Documentation/devicetree/bindings/*.yaml` 强校验，修改 `.dts` 后务必在内核源码树运行 `make dtbs_check` 提前捕获属性拼写错误或废弃字段，避免静默忽略导致引脚配置失效。

---

## 参考文献

1. Devicetree.org. (2023). *Devicetree Specification* (Release v0.4). Linaro / Devicetree Organization.
2. Linux Kernel Documentation. (2024). *Devicetree Usage Model* (`Documentation/devicetree/usage-model.rst`), *Dynamic Resolution / Overlays* (`overlay-notes.rst`) & *YAML Bindings* (`writing-schema.rst`).
3. Bootlin (Petazzoni, T.). (2023). *Device Tree for Dummies & Mastering Embedded Linux Device Trees*. Embedded Linux Conference (ELC).
4. Vasquez, F., & Simmonds, C. (2021). *Mastering Embedded Linux Programming* (3rd ed., Chapter 3: All About Bootloaders & Device Trees). Packt Publishing.
