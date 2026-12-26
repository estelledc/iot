---
schema_version: '1.0'
id: linux-kernel-driver-gpio-basic
title: Linux内核GPIO驱动开发基础
layer: 1
content_type: tutorial
difficulty: intermediate
reading_time: 16
prerequisites:
  - device-tree-embedded-linux
tags:
  - Linux驱动
  - GPIO
  - libgpiod
  - 设备树
  - 平台驱动
  - 嵌入式Linux
---
# Linux内核GPIO驱动开发基础

在基于嵌入式 Linux 的工业物联网网关（如 Raspberry Pi CM4、NXP i.MX8M、Rockchip RK3568）中，控制继电器、读取急停按键、触发外部传感器硬件复位或响应中断是最高频的底层交互。许多老教程还在教开发者往 `/sys/class/gpio/export` 写全局整数编号——这套遗留的 **sysfs GPIO 接口早在 Linux 4.8 就已被正式标记废弃（Deprecated）**，因为它不仅存在致命的“进程异常崩溃后引脚永久泄露锁死”“无法原子操作多根引脚”以及“硬件换板后全局编号漂移”四大缺陷，而且每次读写触发多次内核态/用户态字符串解析，翻转速率与中断实时性极差[1][4]。

现代 Linux（LTS 5.10 / 6.1 / 6.6+）全面转向**描述符驱动的 GPIO 子系统（`gpiod`）**：用户空间通过字符设备 `/dev/gpiochipN` 与 **`libgpiod` v2** 库进行带所有权回收与硬件防抖的原子操作；内核空间则通过**设备树（Device Tree）+ `devm_gpiod_get()` + 线程化中断（Threaded IRQ）**实现零硬编码、自动防资源泄露的高可靠外设驱动[1][2][3]。

---

## 1. 现代 Linux GPIO 软硬件分层与“逻辑有效电平”抽象

```text
  用户空间:   应用程序 ──► libgpiod (ioctl /dev/gpiochip0) ──► 进程退出时内核自动释放引脚归还所有权!
                                     │
  ===================================╪=========== 系统调用边界 ===================================
                                     ▼
  内核空间:   外设平台驱动 (platform_driver) ──► gpiod_* API (逻辑值 0/1, 自动反转 ACTIVE_LOW!)
                                     │
                              [gpiolib 核心框架] ◄── Device Tree (.dts) 绑定物理控制器 + 极性 + 上下拉
                                     │
                              [gpio_chip 芯片控制器驱动] (读写 SoC 寄存器 / I2C GPIO 扩展芯片如 PCA9555)
```

### 1.1 为什么现代内核强制淘汰整数编号，改用逻辑极性（`ACTIVE_LOW`）？

在旧版 `gpio_set_value(42, 0)` 代码中，如果硬件改版把一颗低电平点亮的 LED 改成了高电平点亮（或换用另一颗 SoC 导致引脚号改变），C 代码里散落各处的 `0` 和 `1` 必须全线返工。
在现代 **`gpiod` + 设备树（Device Tree）** 体系下[1][2]：
- 设备树负责声明**物理连线与硬件有效极性**（如 `GPIO_ACTIVE_LOW`）；
- 内核 C 驱动只读写**逻辑语义值**（`gpiod_set_value(led, 1)` 永远表示“点亮 LED”，至于底层引脚输出 $0\text{ V}$ 还是 $3.3\text{ V}$，由 `gpiolib` 依据设备树标志自动取反！）。

### 1.2 用户空间 `libgpiod` vs 内核 `platform_driver` 边界划分

| 维度 | 用户空间 `libgpiod` (`/dev/gpiochipN`) | 内核空间驱动 (`gpiod_*` + `request_threaded_irq`) |
|---|---|---|
| **中断响应延迟（非 RT 内核典型）** | 数百微秒～数十毫秒（受用户进程调度与页换出抖动影响） | **$10\sim 80\,\mu\text{s}$**（硬中断上半部可微秒级打精确硬件时间戳 `ktime_get_ns()`） |
| **翻转带宽上限** | 单引脚翻转约 $50\sim 300\text{ kHz}$（每次系统调用约 $1\sim 3\,\mu\text{s}$ 开销） | 内存映射 MMIO 寄存器翻转可达数 $\text{MHz}$（不建议用软件死循环模拟高速协议，应交硬件 SPI/PWM） |
| **多芯片统一性** | 自动通过 `gpiochip` 兼容挂在 I²C/SPI 上的外部 IO 扩展芯片 | 通过 `gpiod_set_value_cansleep()` 显式区分是否允许休眠（I²C 扩展芯片必须用 `_cansleep` 版本！） |
| **最佳工程场景** | 指示灯、慢速继电器开关、产线自检测试脚本、状态查询 | 传感器硬件 `DRDY/INT` 实时中断采集、编码器/PPS 捕获、需接入 `IIO`/`Input` 标准内核子系统的设备 |

---

## 2. 实战闭环：设备树绑定 + 带资源托管的内核线程化中断驱动

### 2.1 设备树（`.dts`）硬件契约声明

```dts
/ {
    iot_door_sensor {
        compatible = "acme,iot-door-sensor";
        /* 门磁干簧管接在 gpio1 第 17 脚，低电平有效，由芯片 pinmux 使能内部上拉 */
        detect-gpios = <&gpio1 17 GPIO_ACTIVE_LOW>;
        /* 告警蜂鸣器控制脚接在 gpio1 第 18 脚，高电平驱动 */
        alarm-gpios = <&gpio1 18 GPIO_ACTIVE_HIGH>;
        /* 声明硬件/软件防抖时间 20 ms (20000 us) */
        debounce-interval-us = <20000>;
    };
};
```

### 2.2 极简完备的内核平台驱动骨架（遵循 Linux 6.x `devm_*` 零泄露规范[1]）

```c
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/gpio/consumer.h>
#include <linux/interrupt.h>
#include <linux/of.h>
#include <linux/ktime.h>

struct door_sensor_ctx {
    struct gpio_desc *detect_gpio;
    struct gpio_desc *alarm_gpio;
    int irq;
    ktime_t last_edge_ns;
};

/* 上半部 (Hard IRQ): 极短执行, 仅在关中断上下文抓取精确纳秒级时间戳 */
static irqreturn_t door_hard_isr(int irq, void *dev_id)
{
    struct door_sensor_ctx *ctx = dev_id;
    ctx->last_edge_ns = ktime_get_ns();
    return IRQ_WAKE_THREAD; /* 唤醒下半部内核线程处理慢速业务逻辑 */
}

/* 下半部 (Threaded IRQ): 进程上下文, 允许调用 _cansleep 与 I2C/SPI 通信 */
static irqreturn_t door_thread_fn(int irq, void *dev_id)
{
    struct door_sensor_ctx *ctx = dev_id;
    /* 返回逻辑状态: 1 表示干簧管触发 (底层物理低电平已由 gpiolib 自动反转!) */
    int triggered = gpiod_get_value_cansleep(ctx->detect_gpio);

    gpiod_set_value_cansleep(ctx->alarm_gpio, triggered);
    pr_info("door_sensor: state=%d at %lld ns\n",
            triggered, ktime_to_ns(ctx->last_edge_ns));
    return IRQ_HANDLED;
}

static int door_sensor_probe(struct platform_device *pdev)
{
    struct device *dev = &pdev->dev;
    struct door_sensor_ctx *ctx;
    int ret;

    ctx = devm_kzalloc(dev, sizeof(*ctx), GFP_KERNEL);
    if (!ctx)
        return -ENOMEM;

    /* devm_gpiod_get 会自动拼接 "-gpios" 后缀去设备树查找 "detect-gpios" */
    ctx->detect_gpio = devm_gpiod_get(dev, "detect", GPIOD_IN);
    if (IS_ERR(ctx->detect_gpio))
        return dev_err_probe(dev, PTR_ERR(ctx->detect_gpio), "get detect gpio failed\n");

    ctx->alarm_gpio = devm_gpiod_get(dev, "alarm", GPIOD_OUT_LOW);
    if (IS_ERR(ctx->alarm_gpio))
        return dev_err_probe(dev, PTR_ERR(ctx->alarm_gpio), "get alarm gpio failed\n");

    gpiod_set_debounce(ctx->detect_gpio, 20000); /* 请求 20 ms 硬件防抖 (若支持) */

    ctx->irq = gpiod_to_irq(ctx->detect_gpio);
    if (ctx->irq < 0)
        return ctx->irq;

    ret = devm_request_threaded_irq(dev, ctx->irq,
                                    door_hard_isr, door_thread_fn,
                                    IRQF_TRIGGER_RISING | IRQF_TRIGGER_FALLING | IRQF_ONESHOT,
                                    "iot-door-sensor", ctx);
    if (ret)
        return dev_err_probe(dev, ret, "request irq failed\n");

    platform_set_drvdata(pdev, ctx);
    return 0;
}

static const struct of_device_id door_of_match[] = {
    { .compatible = "acme,iot-door-sensor" },
    { /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, door_of_match);

static struct platform_driver door_sensor_driver = {
    .probe = door_sensor_probe,
    .driver = {
        .name = "iot-door-sensor",
        .of_match_table = door_of_match,
    },
};
module_platform_driver(door_sensor_driver);
MODULE_LICENSE("GPL");
```

---

## 3. 最小可跟算例：中断延迟与防抖窗口时间账本

假设一台工业网关（ARM Cortex-A53 @ $1.2\text{ GHz}$，运行标准主线 Linux 6.6）使用上述驱动采集电表脉冲（最高频率 $f_{\text{pulse}} = 500\text{ Hz}$，周期 $T = 2.0\text{ ms}$，脉宽 $t_w = 500\,\mu\text{s}$）：

1. **硬件/软件防抖参数错误导致的脉冲全吞灾难**：
   如果照搬机械按键的 $20\text{ ms}$ 防抖窗口（`debounce = 20000 us`），由于 $500\,\mu\text{s} \ll 20,000\,\mu\text{s}$，所有合法电表脉冲都会被防抖滤波器当成毛刺**100% 吞掉丢零**！光耦隔离脉冲输入防抖必须设为脉宽的 $1/10\sim 1/5$（此处取 $50\,\mu\text{s}$）。
2. **中断吞吐 CPU 占用率核算**：
   一次硬中断上下文切换 + `door_hard_isr` + 唤醒内核线程总耗时在 $1.2\text{ GHz}$ A53 上约 $t_{\text{irq}} \approx 18\,\mu\text{s}$。在 $500\text{ Hz}$ 脉冲率下，单核 CPU 占用率为 $500 \times 18\times 10^{-6} = \mathbf{0.90\%}$（完全宽裕）；但若接入 $100\text{ kHz}$ 高速编码器脉冲，$100,000 \times 18\times 10^{-6} = \mathbf{180\% > 100\%}$，CPU 会陷入中断风暴彻底死机——超过 **$5\sim 10\text{ kHz}$** 的连续脉冲必须交给 SoC 片上硬件定时器计数器（Counter 子系统）或协处理器 MCU 处理！

---

## 4. 失效边界与工程代价

1. **在原子中断上下文中误调 `_cansleep()` 引发内核 Oops 崩溃**：当 GPIO 挂在通过 I²C/SPI 连接的外部扩展芯片（如 TCA9539 / PCA9555）上时，读写引脚需要发起 I²C 总线传输并等待睡眠调度。若在硬中断 `door_hard_isr` 或持有自旋锁（`spin_lock`）时调用 `gpiod_set_value()`，内核会立即报 `BUG: scheduling while atomic` 崩溃！涉及慢速总线扩展 GPIO 时必须全部放在线程化下半部并显式使用 `gpiod_get/set_value_cansleep()`[1]。
2. **忘记配置 `pinctrl` 复用导致引脚“软件写高、实测零伏”**：Linux SoC 的每根物理焊盘默认可能复用为 UART、JTAG 或处于高阻未上拉状态。仅在驱动里调用 `devm_gpiod_get()` 而不通过设备树 `pinctrl-0` 节点将该引脚切换到 GPIO 功能并配置正确的 `bias-pull-up` / 驱动强度（Drive Strength），万用表测量引脚往往纹丝不动。
3. **非实时 Linux 的毫秒级调度抖动边界**：即使使用内核线程化中断，普通通用 Linux 内核在发生密集 eMMC 刷盘或大页内存回收时，线程调度延迟仍可能偶发飙升到 **$5\sim 20\text{ ms}$**。需要严格 $<100\,\mu\text{s}$ 确定性响应的工业控制环路，必须打上 **`PREEMPT_RT`** 实时补丁并将中断线程绑定独立隔离核（`isolcpus`），或者直接下沉到异构 SoC 内的 Cortex-M 实时辅核（如 i.MX8M 的 M4/M7 核）。

## 参考文献

[1] The Linux Kernel Organization, *GPIO Consumer Interface (`gpiod_*`) and Driver Subsystem Documentation*, Linux Kernel v6.6 Documentation, 2023.
[2] Devicetree.org, *Devicetree Specification*, Release v0.4, 2023.
[3] B. Golaszewski, *libgpiod: C library and tools for interacting with the Linux GPIO character device (v2 API)*, kernel.org, 2023.
[4] J. Corbet, A. Rubini, and G. Kroah-Hartman, *Linux Device Drivers*, 3rd ed., Sebastopol, CA: O'Reilly Media, 2005 (and LWN.net modern GPIO subsystem updates).
