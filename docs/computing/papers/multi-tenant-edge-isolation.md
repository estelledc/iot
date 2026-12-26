---
schema_version: '1.0'
id: multi-tenant-edge-isolation
title: 多租户边缘隔离技术
layer: 4
content_type: technical_analysis
difficulty: intermediate
reading_time: 22
prerequisites:
  - container-orchestration-edge
  - wasm-edge-sandbox
  - mec-5g-integration
tags:
- 多租户
- 隔离
- Kata
- TrustZone
- SGX
- Cilium
- MIG
- MEC
---
# 多租户边缘隔离技术

在运营商 5G MEC（多接入边缘计算）机房、车路协同路侧计算单元（RSU）或共享工业边缘服务器（典型配置为 8 核 ARM Cortex-A78AE 或 Intel Xeon D、16 GiB RAM、单张 NVIDIA Orin / L4 加速卡）上，往往需要同时承载多家独立企业的负载——例如车企 20 ms 闭环的 V2X 轨迹融合、园区物业的视频安防推理与第三方ISV的批量报表汇总 [1]。

边缘多租户隔离面临比云数据中心严苛得多的两重威胁：
1. **安全边界与物理暴露的双重夹击**：不仅要防恶意租户利用容器共享内核漏洞横向逃逸读取邻居数据，还要防**宿主机物理不可信**——边缘机柜常置于路侧弱电箱或客户厂房，攻击者可物理接触设备、拆下 NVMe 硬盘或通过调试接口窃取容器内高价值的专有 AI 模型权重与商业密钥。
2. **紧凑硬件上的微架构“吵闹邻居（Noisy Neighbor）”干扰**：边缘芯片容量小，即便通过 Kubernetes `limits` 划清了 CPU 核数与内存配额，多线程突发配额限流（CFS Throttling）以及共享末级缓存（LLC）/ 内存控制器带宽争用，依然能把实时租户的 P99 延迟拉高 $4\times\text{–}9\times$。

---

## 1. 计算与内存隔离光谱：从共享内核到二级页表与硬件 TEE

不同隔离技术的本质区别，在于**租户之间共享哪一层软硬件状态，以及谁担任可信计算基（TCB）**：

```text
 威胁强度低 (同企业内部门) ────────────────────────────────────────▶ 威胁强度极高 (跨企业不可信代码 + 机柜物理暴露)

 ┌──────────────────────────┐    ┌───────────────────────────┐    ┌──────────────────────────────────────────┐
 │ 1. Linux 容器 (crun/runc)│    │ 2. MicroVM (Kata/Firecrk) │    │ 3. 硬件机密计算 TEE                      │
 │ • 6 类 Namespaces 视图   │    │ • 独立精简 Guest Kernel   │    │ • ARM TrustZone (Secure/Normal 双世界)   │
 │ • cgroups v2 配额        │    │ • KVM 硬件二级页表隔离    │    │ • Intel SGX / TDX, AMD SEV-SNP, ARM CCA  │
 │ • seccomp-bpf 禁高危调用 │    │   (Intel EPT / ARM Stg-2) │    │ • CPU 内存控制器实时 AES 物理内存加密    │
 ├──────────────────────────┤    ├───────────────────────────┤    ├──────────────────────────────────────────┤
 │ 共享整个宿主机宏内核     │    │ 仅暴露 KVM 与 4~5 个极简  │    │ 宿主机 OS / Hypervisor 即使拿 root 甚至  │
 │ (~300+ syscalls 攻击面)  │    │ virtio 设备，阻断内核逃逸 │    │ 冷启动物理拔内存条，读出的也是密文       │
 └──────────────────────────┘    └───────────────────────────┘    └──────────────────────────────────────────┘
```

### 1.1 Linux Namespaces + `cgroups v2` 的能力与盲区

标准容器依靠 `CLONE_NEWPID`、`CLONE_NEWNET`、`CLONE_NEWNS`、`CLONE_NEWIPC`、`CLONE_NEWUTS`、`CLONE_NEWUSER` 过滤内核对象的可见范围，结合 `capabilities: drop: ["ALL"]` 与 `seccomp-bpf` 封堵 `kexec_load`、`bpf`、`mount` 等高危系统调用 [11]。资源限额由 **`cgroups v2`** 控制器实施：
- **内存硬边界**：`memory.max` 锁死该租户匿名页加文件页缓存（Page Cache）的物理总量；
- **CPU 带宽控制器（`cpu.max`）**：内核以周期 $T_p$（Kubelet 默认 `cfs_period_us = 100,000 μs = 100 ms`）向该控制组发放 $Q$ 微秒的总 CPU 时间片（如 `limits.cpu: "1"` 对应 `100000 100000`）。**注意**：这是跨该容器**所有运行线程累加扣减**的时间桶，而非绑定某颗物理核——后文第 3 节将定量手算它在多线程边缘推理中引发的严重尾延迟毛刺。
- **无法克服的硬伤**：第一，所有容器共用宿主机同一套内核页表与 VFS/Netfilter 代码，一旦触发内核提权漏洞（如 `CVE-2022-0847` Dirty Pipe）即可直接改写宿主机文件；第二，cgroups 完全管不到 CPU **末级共享缓存（L3 Cache / LLC）** 与 DRAM 内存总线带宽争用。

### 1.2 Kata Containers / Firecracker：硬件二级页表（EPT / Stage-2）强隔离

面对互不信任的第三方租户代码，必须切断对宿主机内核系统调用面的直接访问 [2, 7]：
- **硬件 MMU 二级地址转换**：租户容器运行在独立的轻量 MicroVM 内，拥有专属的精简 Guest Linux 内核。客户机虚拟地址（GVA）先经客户机页表转为客户机物理地址（GPA），再由 CPU 硬件虚拟化单元查询宿主机 KVM 维护的 **Intel EPT（Extended Page Tables）或 ARMv8 Stage-2 页表** 翻译为真实宿主机物理地址（HPA）。租户即使在 VM 内拿到内核 `root` 并触发任意写，硬件 Stage-2 页表也会严格将其封死在分配给该 VM 的 HPA 物理页集合内。
- **极简设备模型压缩 VMM 攻击面**：传统 QEMU 模拟上百种老旧 PCI/软驱/声卡设备，代码超百万行；**Firecracker**（Rust 编写，NSDI 2020 [7]）砍掉一切冗余总线与 BIOS，仅保留 `virtio-net`、`virtio-block`、`virtio-vsock` 和串口控制器，单实例 VMM 内存底噪 $\le 5\text{ MiB}$（含 Guest 内核常驻约 $20\text{–}55\text{ MiB}$），可通过 K8s `RuntimeClass` 对高风险租户 Pod 定向启用。

### 1.3 应对边缘物理失窃：硬件 TEE（TrustZone vs SGX vs 机密 VM）

当威胁模型升级为**“攻击者拥有边缘宿主机物理接触权与宿主机 root 权限，试图拷贝专有 AI 模型或伪造传感器签名”**时，纯虚拟化（Kata/Firecracker）失效，因为宿主机 root 可直接通过 `/dev/mem` 或 DMA 读取 Guest 明文物理页，必须启用硬件 **TEE（可信执行环境）** [5, 6]：

| 硬件 TEE 机制 | 目标边缘硬件 | 隔离粒度与内存加密机制 | 边缘真实落地方式与硬约束 |
|-------------|-------------|----------------------|-------------------------|
| **ARM TrustZone** | 几乎全系工业/车载 ARM Cortex-A | 总线 `NS` 位 + TZASC 将物理内存硬切为 **Normal World** 与**单一 Secure World**（无内存透明加密，防软件越权） | **只有 1 个安全世界**（跑 OP-TEE），内存常仅数十 MiB；**绝不能塞入完整容器**，专用于存放设备根私钥、安全启动验签与模型 AES 解密密钥 |
| **Intel SGX** | Intel Xeon E / Xeon D / Ice Lake+ | 进程内 **Enclave**（CPU 内存加密引擎 MEE 对进出 DRAM 的缓存行做实时加密与完整性校验树保护） | 早期平台 EPC 安全页缓存仅 128–256 MiB，超限换页性能暴跌；应用须拆分为受信/非受信两部分或套用 Gramine LibOS，I/O 进出 Enclave 必须加密拷贝 [5] |
| **Intel TDX / AMD SEV-SNP / ARMv9 CCA** | 新一代边缘服务器 Xeon / EPYC / ARMv9 | **机密虚拟机（Confidential VM / Realm）级**，内存控制器按每 VM 独立硬件密钥透明加密数 GiB 内存 | 无需重写业务代码，可直接结合 Kata Confidential Containers 保护整套数 GiB 的边缘大模型权重不被物理盗取 [6] |

---

## 2. 网络与边缘 GPU 多租户隔离机制

### 2.1 基于 Cilium eBPF 身份的多租户零信任网络与带宽限流

边缘多租户集群必须默认阻断跨租户东西向扫描（Default-Deny）。相比传统 `iptables` 在百条 NetworkPolicy 下线性遍历规则链，**Cilium** [3] 为每个租户命名空间的 Pod 分配安全身份 ID（Security Identity），在容器 `veth` 接口的内核 TC eBPF 钩子中通过 $O(1)$ BPF Map 查找直接丢弃越权跨租户包，并可叠加 **EDT（Earliest Departure Time，最早出发时间）** eBPF 令牌桶限制单租户出向带宽，防止某个视频上传租户打满网关仅有的 20 Mbps 4G 上行通道：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: tenant-b-untrusted-vision
  namespace: tenant-b
  annotations:
    # Cilium EDT eBPF 精确限制该租户 Pod 出向带宽不超过 5 Mbps，防挤死控制流
    kubernetes.io/egress-bandwidth: "5M"
spec:
  runtimeClassName: kata-fc          # 不可信租户强制走 Firecracker MicroVM 二级页表隔离
  containers:
    - name: analyzer
      image: registry.edge.local/tenant-b/detector:v1.4
      resources:
        requests: { cpu: "2000m", memory: "1Gi" }
        limits:   { cpu: "2000m", memory: "1Gi" } # Guaranteed QoS，配合 kubelet static CPU绑核
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: { drop: ["ALL"] }
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: tenant-b-strict-sandbox
  namespace: tenant-b
spec:
  podSelector: {}
  policyTypes: [Ingress, Egress]
  ingress:
    - from:
        - namespaceSelector:
            matchLabels: { kubernetes.io/metadata.name: tenant-b }
  egress:
    - to:
        - namespaceSelector:
            matchLabels: { kubernetes.io/metadata.name: tenant-b }
    - to:
        - namespaceSelector:
            matchLabels: { kubernetes.io/metadata.name: kube-system }
          podSelector:
            matchLabels: { k8s-app: kube-dns }
      ports: [{ protocol: UDP, port: 53 }]
```

### 2.2 边缘 GPU 共享的残酷真相：为什么边缘卡几乎没有硬隔离

在云数据中心的 NVIDIA A100 / H100 上，可以通过硬件 **MIG（Multi-Instance GPU）** [4] 将单卡从硅片层面物理切分为最多 7 个拥有独立流多处理器（SM）、独立 L2 缓存、独立显存交叉开关与独立显存带宽通道的硬件实例，互不干扰。

**但在边缘现场广泛部署的算力卡（NVIDIA Jetson Orin Nano / Orin NX / AGX Orin、Tesla T4、L4）全部不支持 MIG 硬件切分！** 边缘常用的软共享方案存在严格的安全与延迟边界：
1. **Device Plugin Time-Slicing（时间片轮转）**：多个租户容器分时抢占整张 GPU。**完全没有显存上限硬件隔离**（租户 B 申请占满显存会直接让租户 A 的 `cudaMalloc` 报错崩溃），且每次上下文切换耗时数十至数百微秒，大核函数（Long-running Kernel）在无抢占粒度保障时会卡住实时租户。
2. **CUDA MPS（Multi-Process Service）**：将多进程的 CUDA 流合并进**同一个 GPU 虚拟地址空间**并行塞满 SM，吞吐更高，但**彻底丧失地址空间内存隔离与故障隔离**——任一进程触发非法显存越界（GPU Page Fault / `Xid 31`）会导致共享该 MPS Server 的所有租户进程集体崩溃，**严禁用于互不信任的外部多租户**！

---

## 3. 最小定量算例：`cpu.max` 多线程限流尾延迟毛刺与 LLC 缓存污染推演

下面用两组精确手算，揭示为什么边缘多租户工程师只配了 K8s `limits.cpu` 却仍然在现场遭遇严重的实时任务超时。

### 3.1 算例一：`cgroups v2` `cpu.max` 多线程并发烧穿配额引发的 `82 ms` 延迟尖峰

设租户 A 的路侧毫米波+视觉融合容器在 K8s 中配置 `limits.cpu: "1000m"`（1 核预算），内核对应设置 `cpu.max = "100000 100000"`：即每个调度周期 $T_p = 100\text{ ms}$ 内，该 cgroup 所有线程累计最多消耗 $Q = 100\text{ ms}$ 的 CPU 时间。

该容器内部采用 **4 线程 OpenMP 并行** 加速矩阵特征关联：处理 1 帧传感器数据的总 CPU 工作量为 $W = 36\text{ ms}$。在 4 颗空闲物理核并行执行时，单帧理想墙钟延迟仅为：

$$t_{\text{ideal}} = \frac{W}{4} = \frac{36\text{ ms}}{4} = \mathbf{9.0\text{ ms}}\quad (\text{远低于 } 25\text{ ms }\text{控制周期红线})$$

现在考虑传感器因网络微突发，在同一个 $100\text{ ms}$ 周期内的 $t = 0\text{ ms}$、$t = 10\text{ ms}$、$t = 20\text{ ms}$ 连续到达 3 帧（平均帧率仍为正常的 30 FPS，总 CPU 负载 $3 \times 36 = 108\text{ ms}$ 仅微超 8%）：

1. **第 1 帧（$t = 0\text{ ms}$ 到达）**：4 线程并行跑 $9\text{ ms}$，在 $t = 9\text{ ms}$ 完成（**延迟 $9\text{ ms}$**）；扣减配额 $36\text{ ms}$，桶内剩余配额 $Q_{\text{rem}} = 100 - 36 = 64\text{ ms}$。
2. **第 2 帧（$t = 10\text{ ms}$ 到达）**：4 线程并行跑 $9\text{ ms}$，在 $t = 19\text{ ms}$ 完成（**延迟 $9\text{ ms}$**）；再扣配额 $36\text{ ms}$，桶内剩余配额 $Q_{\text{rem}} = 64 - 36 = 28\text{ ms}$。
3. **第 3 帧（$t = 20\text{ ms}$ 到达）**：4 线程同时启动，仅跑了 $\frac{28\text{ ms}}{4} = 7\text{ ms}$（即到达 **$t = 27\text{ ms}$** 时刻），本周期 $100\text{ ms}$ 配额归零！此时第 3 帧仅剩 $36 - 28 = 8\text{ ms}$ 的扫尾工作，但内核 CFS 带宽控制器会立即将该容器全部 4 个线程置为 **`THROTTLED`（强制冻结）**，在接下来的 **$73\text{ ms}$** 内哪怕整台机器 8 颗核全部空转，也不调度它一微秒！直到 $t = 100\text{ ms}$ 新周期配额补充后，4 个线程才被唤醒再跑 $\frac{8\text{ ms}}{4} = 2\text{ ms}$，于 $t = 102\text{ ms}$ 输出结果。

**第 3 帧真实端到端响应延迟**：

$$T_{\text{frame 3}} = 102\text{ ms} - 20\text{ ms} = \mathbf{82.0\text{ ms}}\quad (\text{比理想 } 9\text{ ms }\text{恶化 }\mathbf{9.1\times}\text{，直接触发刹车控制超时告警！})$$

**根治手段**：对边缘低延迟实时租户，不应使用多线程宽泛争抢加默认 $100\text{ ms}$ 长周期 CFS 限流，而应在 Kubelet 开启 **`--cpu-manager-policy=static`**（配合 `requests == limits` 整数核，将实时租户通过 `cpuset.cpus` 硬绑定到独占物理核并彻底绕过 CFS 配额限流），或调小 CFS 周期并启用 Linux 5.14+ 的 `cpu.max.burst` 突发时间余量桶。

### 3.2 算例二：同簇核心共享 L3 Cache（LLC）污染导致的 $4.0\times$ 算力跌落

即便给实时租户 A 硬绑了独占的 Core 0，而给批处理视频转码租户 B 硬绑了 Core 1，只要 Core 0 与 Core 1 位于同一个 CPU Cluster 内共享同一块 $2\text{ MiB}$ 末级缓存（L3 Cache）与双通道 LPDDR4 内存总线，干扰依然发生：

- 设租户 A 的控制循环每执行 $100$ 条基础算术指令（耗时约 $100\text{ cycles}$）包含 $5$ 次穿出私有 L1/L2 缓存的数据读取。已知 L3 Cache 命中延迟为 $c_{\text{L3}} = 15\text{ cycles}$，未命中穿透到外部 LPDDR4 DRAM 的访存停顿高达 $c_{\text{DRAM}} = 180\text{ cycles}$。
- **租户 B 空闲时**：租户 A 的 $1.2\text{ MiB}$ 热查找表常驻 L3，L3 命中率 $h_1 = 96\%$。每百条指令的总执行周期为：

    $$C_{\text{solo}} = 100 + 5 \times \bigl(0.96 \times 15 + 0.04 \times 180\bigr) = 100 + 5 \times 21.6 = \mathbf{208\text{ cycles}}$$

- **租户 B 全速执行大分辨率帧缓冲流式扫描时**：租户 B 每毫秒连续冲刷数十 MiB 内存，将共享 L3 中租户 A 的缓存行反复驱逐，使租户 A 的 L3 命中率暴跌至 $h_2 = 20\%$（且 DRAM 控制器排队还会进一步拉长 $c_{\text{DRAM}}$，此处保守保持 $180\text{ cycles}$）：

    $$C_{\text{noisy}} = 100 + 5 \times \bigl(0.20 \times 15 + 0.80 \times 180\bigr) = 100 + 5 \times 147 = \mathbf{835\text{ cycles}}$$

**结果**：尽管监控面板显示租户 A 始终享有 **100% 独占物理核心利用率**，其实际指令吞吐（IPC）却骤降了 $\frac{835}{208} \approx \mathbf{4.01\times}$，控制循环耗时翻了四倍！在不支持硬件缓存路分区（Intel RDT CAT / ARM MPAM）的中低端边缘 SoC 上，必须按 **CPU Cluster（簇级物理 L2/L3 边界，如大小核簇分离）** 隔离实时租户与内存密集型批处理租户。

---

## 4. 失效边界与工程代价

1. **强隔离沙箱的启动与内存密度代价**：每引入一层硬件虚拟化（Kata / Firecracker），每个租户 Pod 就要额外付出 $20\text{–}60\text{ MiB}$ 客户机内核常驻内存以及 `virtio-fs` / `virtio-blk` 跨 VM 文件系统访问开销（小文件高频元数据读写比原生 OverlayFS 慢 $2\times\text{–}5\times$）。在 $<2\text{ GiB}$ 的小边缘节点上，不可无差别全开 MicroVM，必须实施分级隔离（内部采集用 `crun` + `seccomp`，外部租户代码用 MicroVM 或 Wasm）。
2. **边缘 GPU 软共享无法签硬 SLA 合同**：在无 MIG 的 Jetson Orin 或 T4 边缘节点上使用 Time-Slicing 切分 GPU 给多个付费租户时，无法阻止单租户打满显存或因畸形 Shader 触发整卡 GPU Reset。对可靠性要求极高的车规/工业闭环推理必须**按整卡物理独占（Passthrough）**或拆到独立 NPU 核心（如 RK3588 的 3 核独立 NPU Core 物理绑核）执行。
3. **硬件 TEE 对外设 DMA 与加速器加速的割裂**：传统 CPU TEE（如经典 SGX 和 OP-TEE）的硬件内存保护只覆盖 **CPU 内部缓存与加密 DRAM**，一旦需要把解密后的图像张量通过 PCIe / SoC 总线发往外部非机密 GPU/NPU 做推理，在总线与显存上数据又会退回明文（除非采用支持机密 GPU 链路的新一代 H100 Confidential Computing，而当前边缘端侧 NPU 普遍不支持加密 DMA 会话）。

---

## 参考文献

[1] ETSI, "Multi-access Edge Computing (MEC); Study on MEC Security and Multi-Tenancy," ETSI GR MEC 046 / GS MEC 003 Architecture Specification. https://www.etsi.org/committee/mec

[2] Kata Containers Project, "Kata Containers Architecture & Hypervisor Isolation Documentation," OpenInfra Foundation. https://katacontainers.io/

[3] Cilium Authors, "Cilium Identity-Based Network Policy and eBPF Bandwidth Manager (EDT) Documentation," CNCF Graduated Project. https://docs.cilium.io/

[4] NVIDIA Corporation, "NVIDIA Multi-Instance GPU (MIG) User Guide & Supported GPU Matrix." https://docs.nvidia.com/datacenter/tesla/mig-user-guide/

[5] V. Costan and S. Devadas, "Intel SGX Explained," *IACR Cryptology ePrint Archive*, Report 2016/086, 2016. https://eprint.iacr.org/2016/086.pdf

[6] Arm Limited, "Arm Confidential Compute Architecture (CCA) and TrustZone Security Reference." https://www.arm.com/architecture/security-features/arm-confidential-compute-architecture

[7] A. Agache, M. Brooker, A. Iordache, A. Liguori, R. Neugebauer, P. Piwonka, and D.-M. Popa, "Firecracker: Lightweight Virtualization for Serverless Applications," in *Proc. 17th USENIX Symposium on Networked Systems Design and Implementation (NSDI)*, Santa Clara, CA, USA, Feb. 2020, pp. 419–434.

[8] T. Heo, "Control Group v2 (`cpu.max`, `memory.max`, and I/O Accounting) — The Linux Kernel Documentation." https://docs.kernel.org/admin-guide/cgroup-v2.html

[9] Intel Corporation, "Intel Resource Director Technology (Intel RDT) Architecture Specification — Cache Allocation Technology (CAT)." https://www.intel.com/content/www/us/en/architecture-and-technology/resource-director-technology.html

[10] Volcano Authors, "Volcano: Batch and Fair-Share Queue Scheduling for Kubernetes," CNCF Incubating Project. https://volcano.sh/en/docs/

[11] Kubernetes Authors, "Pod Security Standards & CPU Manager Static Policy Documentation." https://kubernetes.io/docs/tasks/administer-cluster/cpu-management-policies/
