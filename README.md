# 物联网全栈技术学习站（IoT Full-Stack Learning Station）

从传感器模拟信号调理、微控制器与实时操作系统，到短距/广域无线接入、受限网络协议、边缘计算平台、端侧智能推理与全栈安全的中文技术学习站。

在线访问：<https://estelledc.github.io/iot/>

## 八层技术架构与内容分布

全站按自底向上的物理信号流与系统依赖关系划分为八层（共 **645** 篇技术专题与论文精读）：

| 层级 | 目录 | 主题范围 | 篇数 |
| --- | --- | --- | ---: |
| **Layer 1 感知与硬件** | `docs/foundation/` | 传感器物理机理、模拟前端/滤波/ADC、MCU/RISC-V、RTOS、低功耗电源与能量收集 | 262 |
| **Layer 2 无线接入** | `docs/connectivity/` | BLE 6.0/星闪/UWB/Wi-Fi HaLow/Thread、LoRaWAN/NB-IoT、5G RedCap、卫星 IoT、反向散射 | 190 |
| **Layer 3 网络协议** | `docs/network/` | 6LoWPAN/RPL、MQTT 5.0、CoAP/LwM2M、DDS、QUIC、IEEE 1588 PTP 与 TSN/DetNet 确定性网络 | 29 |
| **Layer 4 计算平台** | `docs/computing/` | 端-边-云协同与 MEC、PREEMPT_RT 实时内核、eBPF、Wasm 沙箱、KubeEdge/OpenYurt、任务卸载 | 28 |
| **Layer 5 边缘智能** | `docs/intelligence/` | 模型量化/剪枝/蒸馏、硬件感知 NAS、端边分割计算、多设备协作 LLM 推理（Jupiter）、联邦学习 | 38 |
| **Layer 6 安全与隐私** | `docs/security/` | SRAM PUF 硬件认证、安全启动、TrustZone/TEE、固件安全、后量子密码、差分隐私与对抗防御 | 36 |
| **Layer 7 综合应用** | `docs/applications/` | 工业预测性维护、C-V2X 自动驾驶协同感知、室内定位、智能电网、医疗监测与冷链溯源 | 33 |
| **Layer 8 前沿方向** | `docs/frontier/` | 6G 通感一体化（ISAC）、RIS 智能超表面、语义通信、3GPP Ambient IoT 零功耗组网、新型计算介质 | 29 |

每层均以 `docs/<layer>/index.md` 作为统一入口（包含本层原理导读与全量分类目录）；跨层选读路径见 [`docs/roadmap.md`](docs/roadmap.md)。

## 本地构建与校验

使用 Python 3.11+（与 `.python-version` / `requirements.lock` 对齐，推荐 `uv`）创建虚拟环境并安装依赖：

```bash
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python -r requirements.lock

# 本地预览
.venv/bin/mkdocs serve

# 运行全套校验、单元测试、严格构建与渲染页面断言
.venv/bin/python tools/check_all.py
```
