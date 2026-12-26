---
schema_version: '1.0'
id: ble-gatt-profile-custom-service
title: BLE GATT自定义服务与特征值设计
layer: 2
content_type: tutorial
difficulty: beginner
reading_time: 18
prerequisites:
  - ble-security-pairing-bonding
tags:
  - BLE
  - GATT
  - 特征值
  - UUID
  - CCCD
  - Zephyr
  - 自定义服务
---
# BLE GATT自定义服务与特征值设计

## 1. GATT 在 BLE 协议栈中的真实物理形态：一张 16 位句柄索引的扁平属性表

几乎所有 BLE 非音频点对点业务（温湿度遥测、门锁指令下发、OTA 固件升级块传输）都运行在 **GATT（Generic Attribute Profile，通用属性配置文件）** 之上。初学者常把“Profile → Service → Characteristic → Descriptor”误以为是空中传输的嵌套 JSON/TLV 树；但在嵌入式 MCU 的 SRAM/Flash 以及空中数据包里，底层 **ATT（Attribute Protocol，属性协议，固定占用 L2CAP 通道 CID `0x0004`）根本没有树结构，只有一张按 16 位句柄（`Handle`, `0x0001`–`0xFFFF`）严格递增排列的一维扁平属性表**[1]。

所谓“服务（Service）”和“特征值（Characteristic）”，只是在这张扁平表里插入了特殊标准 UUID（`0x2800` 主服务声明、`0x2803` 特征值声明）作为分段边界标记。如果在设计自定义服务时不懂这张表与底层链路层分片的对齐关系，极易写出**每次只传 20 字节导致射频功耗翻 3 倍、128-bit UUID 塞满发现包拖慢重连、或在中断里高频调用 `Notify` 把协议栈 TX 缓冲直接打爆（`-ENOMEM`）**的脆弱固件。

---

## 2. 属性表内存布局与 128-bit 自定义 UUID 设计规范

### 2.1 服务端属性表（Attribute Table）精确内存行结构

以一个工业三轴振动与温度采集外设（GATT Server）为例，定义一个自定义主服务，内含 1 个支持 `Read + Notify` 的传感数据特征值和 1 个支持 `Read + Write` 的采样率配置特征值。该服务在 MCU 属性表中实际占据 **6 行连续属性**[1][2]：

| Handle | Attribute Type (UUID) | Permissions | Attribute Value 内存字节布局（全部采用 Little-Endian 小端序） |
|--------|-----------------------|-------------|---------------------------------------------------------------|
| `0x0010` | `0x2800`（主服务声明） | 只读（无需加密） | 自定义服务 128-bit UUID（$16\text{ B}$） |
| `0x0011` | `0x2803`（特征声明 1） | 只读 | `Props = 0x12` (`Read\|Notify`, $1\text{ B}$) + `ValHandle = 0x0012` ($2\text{ B}$) + 特征 1 UUID ($16\text{ B}$) |
| `0x0012` | 特征 1 128-bit UUID | 只读（需加密） | **传感采样结构体实际数据字节**（如时间戳 + 温度 + 加速度块） |
| `0x0013` | `0x2902`（CCCD 描述符） | 读 / 写（需加密） | `uint16_t`：`0x0000` 关闭，`0x0001` 开启 Notify，`0x0002` 开启 Indicate |
| `0x0014` | `0x2803`（特征声明 2） | 只读 | `Props = 0x0A` (`Read\|Write`, $1\text{ B}$) + `ValHandle = 0x0015` ($2\text{ B}$) + 特征 2 UUID ($16\text{ B}$) |
| `0x0015` | 特征 2 128-bit UUID | 读 / 写（需认证加密） | **采样率与量程配置寄存器字节**（如 `uint16_t odr_hz` + `uint8_t fs_g`） |

> **客户端-服务端与主从角色正交性**：链路层 `Central / Peripheral` 决定谁发起射频连接和定时锚点；GATT 层 `Client / Server` 仅决定**谁在内存里持有这张属性表**。外设传感器通常是 `Peripheral + GATT Server`，但当外设需要主动读取手机系统时间（Current Time Service `0x1805`）或订阅 iOS 通知中心（ANCS）时，同一条 BLE 连接上外设同时扮演 `GATT Client`，手机同时扮演 `GATT Server`[1]。

### 2.2 128-bit 自定义 UUID 的内存与发现包开销控制

蓝牙技术联盟（SIG）保留了基础 UUID `0000XXXX-0000-1000-8000-00805F9B34FB`，所有标准 16-bit UUID（如电池服务 `0x180F`、心率服务 `0x180D`、CCCD `0x2902`）在空中仅传 **2 字节**[2]。

- **严禁借用 SIG 基础 UUID 造私有服务**：自定义服务**绝不能**只修改 `0000XXXX-...` 中的 16 位编号（违反 Core Spec Vol 3 Part B §2.5.1，极易与未来标准服务冲突导致手机系统级误解析）。
- **单一厂商基础 UUID 分段编码法**：应当用密码学随机数（UUIDv4）生成**唯一一个项目/企业 128-bit 基底**，并将第 12–13 字节（对应标准字符串第 1 段低 16 位）留作服务与特征子编号：
  - 厂商基底：`9E5D0000-6352-4D9B-A740-38E4C1B208A1`
  - 振动采集主服务：`9E5D0001-6352-4D9B-A740-38E4C1B208A1`
  - 波形通知特征值：`9E5D0002-6352-4D9B-A740-38E4C1B208A1`
  - 采样率配置特征：`9E5D0003-6352-4D9B-A740-38E4C1B208A1`
- **服务发现空口代价**：在默认 `ATT_MTU = 23 B` 下，`ATT_READ_BY_TYPE_RSP` 响应包除去 $1\text{ B}$ Opcode 和 $1\text{ B}$ 项长后仅剩 $21\text{ B}$：若为 16-bit 标准特征声明（每项 $2+1+2+2 = 7\text{ B}$），一包可一次返回 **3 个特征**；而 128-bit 自定义特征声明每项长达 $2+1+2+16 = 21\text{ B}$，**一包只能装 1 个特征**！若把温度、湿度、气压、X/Y/Z 轴拆成 12 个独立 128-bit 特征，仅服务发现就要多交互十几个连接事件（在 $30\text{ ms}$ 连接间隔下白白拖慢 $400\text{ ms}+$ 握手时间）。高频相关物理量应当打包进同一个紧凑二进制结构体特征中一次性 `Notify`。

---

## 3. ATT 协议帧字节布局与 `ATT_MTU = 23 B` vs `247 B` 有效载荷占比算例

### 3.1 `ATT_HANDLE_VALUE_NTF`（`0x1B`）全栈逐层字节拆解

当服务端向已写 `CCCD = 0x0001` 的客户端主动推送一帧通知（Notification, Opcode `0x1B`）时，从物理层到应用净荷的完整字节封装如下（以 BLE 1M PHY、开启 AES-CCM 链路层加密为例）[1]：

```text
|<----------------------------------- 空中完整物理帧 (最大 265 B @ DLE=251) ---------------------------------->|
+----------+----------------+-----------+-----------------------+-------------------+-------+-------+---------+
| Preamble | Access Address | LL Header | L2CAP Basic Header    | ATT Header        |  App  |  MIC  |   CRC   |
|   1 B    |      4 B       |    2 B    | Length(2B) + CID(2B)  | Op(1B)+Handle(2B) |Payload|  4 B  |   3 B   |
|          |                |           |       0x0004          |  0x1B + 0x0012    | (N B) |       |         |
+----------+----------------+-----------+-----------------------+-------------------+-------+-------+---------+
                                        |<------------- LL Data Payload (最大 27 B 或 251 B) -------->|
                                                                |<---- ATT PDU (最大 ATT_MTU) ----->|
```

每一层的硬开销：
- **PHY + Link Layer 外壳开销**：前导码（$1\text{ B}$，2M PHY 为 $2\text{ B}$）+ 访问地址（$4\text{ B}$）+ LL 数据头（$2\text{ B}$）+ 加密消息完整性校验码 MIC（$4\text{ B}$）+ CRC（$3\text{ B}$）$= \mathbf{14\text{ B}}$。
- **L2CAP 头开销**：长度（$2\text{ B}$）+ 固定 ATT 信道号 `0x0004`（$2\text{ B}$）$= \mathbf{4\text{ B}}$。
- **ATT 头开销**：`Opcode`（$1\text{ B}$：`0x1B` 为 Notify，`0x1D` 为需应用层 `0x1E` 确认的 Indicate，`0x52` 为无响应写 Write Command）+ `Attribute Handle`（$2\text{ B}$）$= \mathbf{3\text{ B}}$。

由此得到两条核心对齐等式：
1. 单条 Notification 最大应用净荷字节数：

$$
L_{\text{app,max}} = \text{ATT\_MTU} - 3
$$

2. 链路层在 BLE 4.2+ 数据长度扩展（DLE, Data Length Extension）中允许的最大单包 `LL Data Payload` 为 `connMaxTxOctets = 251 B`。扣除 $4\text{ B}$ L2CAP 头，**恰好装进 1 个链路层整包而不发生 L2CAP 分片的黄金 `ATT_MTU` 值正是**：

$$
\text{ATT\_MTU}_{\text{opt}} = 251 - 4 = 247\text{ B} \implies L_{\text{app,opt}} = 247 - 3 = 244\text{ B}
$$

### 3.2 手算算例：传输 240 字节传感器数据块在三种 MTU/DLE 配置下的效率与功耗对比

设外设需上传一块 $240\text{ B}$ 的三轴加速度采样窗口（60 个采样点 $\times$ `int16_t` $\times 2$ 或带时间戳帧），运行在 **BLE 1M PHY**（$1\text{ Mbps} = 1\ \mu\text{s/bit}$），开启加密（外壳开销 $14\text{ B}$），帧间间隔 $T_{\text{IFS}} = 150\ \mu\text{s}$，客户端每次收到一个 LL 数据包后必须回传一个空链路层确认包（Empty LL Data PDU，无 MIC：$1 + 4 + 2 + 0 + 3 = 10\text{ B} = 80\ \mu\text{s}$）：

#### 配置 A：未协商 MTU（默认 `ATT_MTU = 23 B`，未开 DLE `LL Payload = 27 B`）
- 单包最大净荷 $L_{\text{app}} = 23 - 3 = 20\text{ B}$，$240\text{ B}$ 数据被迫拆成 **$12$ 条独立 Notification**。
- 每条 Notification 空中总字节：$14\text{ (PHY/LL/MIC/CRC)} + 4\text{ (L2CAP)} + 3\text{ (ATT)} + 20\text{ (App)} = 41\text{ B} = 328\ \mu\text{s}$。
- 单包双向完整空口事务时长（发包 $+ T_{\text{IFS}} + \text{Empty ACK} + T_{\text{IFS}}$）：

$$
T_{\text{pkt,A}} = 328 + 150 + 80 + 150 = 708\ \mu\text{s}
$$

- 传完 $240\text{ B}$ 的射频总活跃时间、单向字节占比与有效空口吞吐率：

$$
T_{\text{total,A}} = 12 \times 708\ \mu\text{s} = \mathbf{8496\ \mu\text{s}}, \qquad \eta_{\text{byte,A}} = \frac{20}{41} = \mathbf{48.8\%}, \qquad R_{\text{eff,A}} = \frac{240 \times 8}{8496\ \mu\text{s}} = \mathbf{226.0\text{ kbps}}
$$

#### 配置 B：对齐协商（`ATT_MTU = 247 B` + 开启 DLE `LL Payload = 251 B`）
- 单包最大净荷 $L_{\text{app}} = 247 - 3 = 244\text{ B} \ge 240\text{ B}$，$240\text{ B}$ 数据在 **1 条 Notification、1 个 LL 整包**内一次发完！
- 单包空中总字节：$14 + 4 + 3 + 240 = 261\text{ B} = 2088\ \mu\text{s}$（若装满 $244\text{ B}$ 则为 $265\text{ B} = 2120\ \mu\text{s}$）。
- 完整双向空口事务时长：

$$
T_{\text{total,B}} = 2088 + 150 + 80 + 150 = \mathbf{2468\ \mu\text{s}}, \qquad \eta_{\text{byte,B}} = \frac{240}{261} = \mathbf{92.0\%}, \qquad R_{\text{eff,B}} = \frac{240 \times 8}{2468\ \mu\text{s}} = \mathbf{778.0\text{ kbps}}
$$

（装满 $244\text{ B}$ 时 $\eta_{\text{byte}} = \frac{244}{265} = \mathbf{92.1\%}$，$R_{\text{eff}} = \mathbf{780.8\text{ kbps}}$）。相比默认配置，**有效吞吐率提升 $3.44$ 倍，射频收发机开启时长直接砍掉 $71.0\%$**！

#### 配置 C（常见踩坑）：只调了 `ATT_MTU = 247 B`，忘了在控制器开 DLE（`LL Payload` 仍卡在 $27\text{ B}$）
- 应用层发出的 $1$ 条 $240\text{ B}$ Notification（L2CAP 帧总长 $4 + 3 + 240 = 247\text{ B}$）在链路层被强制切成 $\lceil 247 / 27 \rceil = \mathbf{10}$ 个 LL 分片（$9 \times 27\text{ B} + 1 \times 4\text{ B}$）。
- 空中必须付出 $10$ 次物理帧头（$10 \times 14 = 140\text{ B}$）与 $10$ 次 $T_{\text{IFS}} + \text{ACK} + T_{\text{IFS}}$（$10 \times 380 = 3800\ \mu\text{s}$），总耗时退化至 $(247 + 140)\times 8 + 3800 = \mathbf{6896\ \mu\text{s}}$（仅 $278.4\text{ kbps}$）。这证明**不配合 `LL_LENGTH_REQ`（DLE）的纯上层大 MTU 只是省掉了 $11 \times 7 = 77\text{ B}$ 的 L2CAP/ATT 软开销，根本没有消除空口帧间等待大头**。

---

## 4. Zephyr RTOS 自定义服务紧凑实现范式

在 Zephyr（nRF Connect SDK）中注册上述服务时，应将静态属性表放入只读 Flash（`BT_GATT_SERVICE_DEFINE` 宏自动放进 `.rodata` 段），使用 `__packed` 小端定点结构体，并在**工作线程上下文**结合发送完成回调流控推送通知[3]：

```c
#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/sys/byteorder.h>

/* 厂商单一 Base UUID: 9e5dXXXX-6352-4d9b-a740-38e4c1b208a1 */
#define VIB_UUID_SVC_VAL  BT_UUID_128_ENCODE(0x9e5d0001, 0x6352, 0x4d9b, 0xa740, 0x38e4c1b208a1)
#define VIB_UUID_DATA_VAL BT_UUID_128_ENCODE(0x9e5d0002, 0x6352, 0x4d9b, 0xa740, 0x38e4c1b208a1)
#define VIB_UUID_CFG_VAL  BT_UUID_128_ENCODE(0x9e5d0003, 0x6352, 0x4d9b, 0xa740, 0x38e4c1b208a1)

static const struct bt_uuid_128 vib_svc_uuid  = BT_UUID_INIT_128(VIB_UUID_SVC_VAL);
static const struct bt_uuid_128 vib_data_uuid = BT_UUID_INIT_128(VIB_UUID_DATA_VAL);
static const struct bt_uuid_128 vib_cfg_uuid  = BT_UUID_INIT_128(VIB_UUID_CFG_VAL);

/* 紧凑小端定点载荷：1 B 协议版本 + 1 B 序列号 + int16 温度(0.01 °C) + 39 组三轴 int16 = 238 B <= 244 B */
struct __packed vib_packet_v1 {
    uint8_t  schema_ver;
    uint8_t  seq;
    int16_t  temp_centi_c;
    int16_t  accel_mg[39][3];
};

static bool notify_enabled;
static uint16_t sample_odr_hz = 400;

static void vib_ccc_changed(const struct bt_gatt_attr *attr, uint16_t value)
{
    notify_enabled = (value == BT_GATT_CCC_NOTIFY);
}

static ssize_t write_cfg(struct bt_conn *conn, const struct bt_gatt_attr *attr,
                         const void *buf, uint16_t len, uint16_t offset, uint8_t flags)
{
    if (offset != 0 || len != sizeof(uint16_t)) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    }
    uint16_t req_hz = sys_get_le16(buf);
    if (req_hz < 25 || req_hz > 1600) {
        return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED); /* 0x13 越界拒绝 */
    }
    sample_odr_hz = req_hz;
    return len;
}

BT_GATT_SERVICE_DEFINE(vib_svc,
    BT_GATT_PRIMARY_SERVICE(&vib_svc_uuid),
    BT_GATT_CHARACTERISTIC(&vib_data_uuid.uuid,
                           BT_GATT_CHRC_NOTIFY,
                           BT_GATT_PERM_NONE, NULL, NULL, NULL),
    BT_GATT_CCC(vib_ccc_changed, BT_GATT_PERM_READ_ENCRYPT | BT_GATT_PERM_WRITE_ENCRYPT),
    BT_GATT_CHARACTERISTIC(&vib_cfg_uuid.uuid,
                           BT_GATT_CHRC_READ | BT_GATT_CHRC_WRITE,
                           BT_GATT_PERM_READ_ENCRYPT | BT_GATT_PERM_WRITE_AUTHEN,
                           NULL, write_cfg, NULL)
);
```

同时必须在 `prj.conf` 中同步拉齐 L2CAP MTU 与控制器 DLE 缓冲区：`CONFIG_BT_L2CAP_TX_MTU=247`、`CONFIG_BT_BUF_ACL_TX_SIZE=251`、`CONFIG_BT_BUF_ACL_RX_SIZE=251`。

---

## 5. 失效边界与工程代价

1. **误把 `Notify` 当作端到端可靠传输，以及 TX 缓冲池耗尽（`-ENOMEM`）**：`Notify`（`0x1B`）虽受链路层硬件 CRC + NESN/SN 无限重传保护（一旦发出，空中不会静默丢包，除非整条连接断连），但**没有应用层流控回压**。当外设在定时器中断里以高于当前连接间隔可排空速率调用 `bt_gatt_notify()` 时，协议栈 ACL TX Buffer 池满后会直接在本地返回 `-ENOMEM` 丢弃数据！高频流传输必须注册 `bt_gatt_notify_cb()` 完成回调释放信号量，并在有效载荷首字节嵌入单调 `seq` 序号检测本地溢出；需要状态机强确认的关键指令响应则必须改用 **Indicate（`0x1D`）**（每次等待客户端回 `ATT_HANDLE_VALUE_CFM 0x1E` 后才允许发下一条，代价是每个连接间隔最多交互 1 条，吞吐跌至 $\frac{244\text{ B}}{T_{\text{conn}}}$）。
2. **iOS 与 Android 的 `ATT_MTU` 非对称上限**：Android 允许通过 `BluetoothGatt.requestMtu(517)` 协商最高 $517\text{ B}$（拆成 3 个 DLE 包），但 **iOS / iPadOS `CoreBluetooth` 在多数版本中将中心设备侧最大协商 `ATT_MTU` 固定限制在 $185\text{ B}$（或新版约 $247/517\text{ B}$ 依芯片与系统版本而异，历史存量大量锁定 $185\text{ B}$，即单帧最大净荷 $182\text{ B}$）**，且 iOS 不开放手动 `requestMtu` API，由系统在连接建立后自动发起一次 `ATT_EXCHANGE_MTU_REQ`。若固件写死“收到 `< 240 B` MTU 就拒绝发送”，在存量 iPhone 上会彻底哑火；固件发送层必须动态查询 `bt_gatt_get_mtu(conn) - 3` 自适应分块。
3. **OTA 升级修改属性表后未触发 `Service Changed (0x2A05)` 导致手机读写错位崩溃**：为加速重连，iOS 与 Android 对已绑定（Bonded）设备的 `(UUID ↔ Handle)` 映射表做永久持久化缓存。如果设备固件 OTA 新增了一个特征值导致后续特征 `Handle` 顺延 $+2$，而固件既没有开启 Generic Attribute Service（`0x1801`）的 **Service Changed 特征（`0x2A05`）Indicate**，也没有支持 BLE 5.1 **Database Hash（`0x2B2A`）**，手机重连后会直接往旧 `Handle` 写配置字节，造成跨特征静默内存踩踏！工程铁律：一是始终开启 `CONFIG_BT_GATT_DYNAMIC_DB` / `CONFIG_BT_GATT_CACHING` 自动计算 128-bit AES-CMAC `Database Hash`；二是新增特征永远追加在属性表末尾，不改动存量特征的相对顺序。

---

## 6. 参考文献

[1] Bluetooth SIG, *Bluetooth Core Specification*, Version 5.4, Vol. 3, Part F (Attribute Protocol - ATT) & Part G (Generic Attribute Profile - GATT), and Vol. 6, Part B, Sec. 4.5.10 (Data Length Update Procedure), Jan. 2023.
[2] Bluetooth SIG, *Assigned Numbers Document*, Sec. 3 (GATT Services, Declarations, Descriptors, and Characteristic Types 16-bit UUIDs), 2023.
[3] Zephyr Project, *Bluetooth Stack Architecture — Generic Attribute Profile (GATT) Server & Buffer Configuration Guide*, v3.6 Documentation, Linux Foundation, 2024.
[4] Apple Inc., *Accessory Design Guidelines for Apple Devices*, Release R21, Sec. 40–41 (Bluetooth Low Energy ATT MTU, Connection Parameters, and Service Caching), 2023.
