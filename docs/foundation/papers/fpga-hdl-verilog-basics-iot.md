---
schema_version: '1.0'
id: fpga-hdl-verilog-basics-iot
title: FPGA Verilog HDL基础与IoT外设实现
layer: 1
content_type: tutorial
difficulty: beginner
reading_time: 18
prerequisites:
  - fpga-iot-acceleration
  - gpio-configuration-modes
tags:
  - FPGA
  - Verilog
  - HDL
  - UART
  - SPI
  - PWM
  - 数字逻辑
---

# FPGA Verilog HDL基础与IoT外设实现

从写 MCU 的 C 语言转向写 FPGA 的 **Verilog HDL** 时，初学者栽的第一个大跟头就是把 Verilog 当成“顺序执行的脚本代码”：在 C 语言里，两行代码一前一后在同一个 CPU 核上轮流执行；而在 FPGA 里，**你写的每一块 `always` 与 `assign` 语句都会被综合工具（Vivado / Quartus / Yosys）物理翻译成硅片上独立存在的查找表（LUT）、触发器（Flip-Flop）与铜连线，所有模块在每一个时钟上升沿严格同时并行翻转**。

在物联网网关与传感器汇聚节点中，当一颗 MCU 只有 2 路硬件 SPI 或 4 路串口，但现场却需要**零抖动同步采集 16 路高速编码器、并行扩展 12 路独立硬件 UART 或合成精确纳秒级多相 PWM** 时，用低功耗小型 FPGA（如 Lattice iCE40 / Gowin GW1N / AMD Spartan-7）编写定制硬件外设往往比堆砌多颗 MCU 更简洁且确定性高出两个数量级。

---

## 1. 可综合 Verilog 的两条生死语法铁律

### 1.1 阻塞赋值（`=`）与非阻塞赋值（`<=`）的硬件映射差异

这是 Verilog 仿真正常、烧录上板却彻底乱套的头号元凶（Cummings, SNUG 2000 黄金准则）：
- **时序逻辑块（`always @(posedge clk ...)`，综合为 D 触发器寄存器）$\implies$ 100% 强制使用非阻塞赋值 `<=`**：同一时钟沿触发的所有 `<=` 右侧表达式先并行计算完毕，再在时钟沿瞬间同步更新到各寄存器输出端，确保两级移位寄存器 `q1 <= d; q2 <= q1;` 综合出真正的 2 拍流水线（若误写为阻塞赋值 `q1 = d; q2 = q1;`，`q1` 当场覆盖导致两级坍缩成同一级！）。
- **组合逻辑块（`always @(*)`，综合为无时钟 LUT 门电路）$\implies$ 100% 强制使用阻塞赋值 `=`，且必须覆盖所有 `if/else` 与 `case` 分支（含 `default`）**：一旦漏写 `else` 分支，综合器为了“在未命中时保持旧值”会偷偷插进一颗**无时钟锁存器（Latch）**，极易在毛刺下发生时序违例！

### 1.2 建立时间（Setup）与保持时间（Hold）的物理时序闭合方程

FPGA 里相邻两级触发器之间夹着一段组合逻辑传播延迟 $t_{\text{comb}}$，系统最高可稳定运行的时钟频率 $f_{\max} = 1 / T_{\text{clk,min}}$ 由静态时序分析（STA）的建立时间不等式唯一锁定：

$$
T_{\text{clk}} + t_{\text{skew}} \ge t_{\text{cq}} + t_{\text{comb,max}} + t_{\text{su}} \implies f_{\max} = \frac{1}{t_{\text{cq}} + t_{\text{comb,max}} + t_{\text{su}} - t_{\text{skew}}}
$$

其中 $t_{\text{cq}}$ 为源触发器时钟到输出延迟，$t_{\text{su}}$ 为目的触发器建立时间，$t_{\text{skew}}$ 为两级时钟到达偏斜。**手算算例**：若某中端 FPGA 器件参数为 $t_{\text{cq}} = 0.45\text{ ns}$、$t_{\text{su}} = 0.25\text{ ns}$、$t_{\text{skew}} = 0$，你在单拍内把 32 位除法和多层逻辑塞在一起导致组合路径 $t_{\text{comb,max}} = 14.5\text{ ns}$，则 $T_{\text{clk,min}} = 15.2\text{ ns} \implies f_{\max} = \mathbf{65.8\text{ MHz}}$，无法在 $100\text{ MHz}$（$10\text{ ns}$）主频下时序收敛！解法是在中间插入一级寄存器做**流水线切分（Pipelining）**，将 $t_{\text{comb}}$ 拆半为 $7.25\text{ ns}$，主频立刻翻倍至 **$125\text{ MHz}$**。

---

## 2. 实战可综合外设设计：带波特率精确分频的硬件 UART 发送器

下面给出一个可直接综合烧录到任意 $50\text{ MHz}$ FPGA 中的精简 8N1 硬件 UART 发送模块（`115200 bps`）。其波特率分频计数值计算如下：

$$
N_{\text{div}} = \left\lfloor \frac{f_{\text{clk}}}{f_{\text{baud}}} + 0.5 \right\rfloor = \left\lfloor \frac{50{,}000{,}000}{115{,}200} + 0.5 \right\rfloor = \mathbf{434}
$$

实得波特率 $50{,}000{,}000 / 434 = 115{,}207.4\text{ bps}$，相对频偏仅 **$+0.0064\%$**（远低于 UART 规范允许的 $\pm 2\%$ 容差上限！）。

```verilog
module uart_tx #(
    parameter integer CLK_HZ   = 50_000_000,
    parameter integer BAUD_HZ  = 115_200
) (
    input  wire       clk,
    input  wire       rst_n,      // 低有效同步复位
    input  wire       tx_start,   // 单周期脉冲触发发送
    input  wire [7:0] tx_data,    // 待发字节
    output reg        tx_line,    // 物理串口 TX 引脚 (空闲高电平)
    output reg        tx_busy     // 1 = 正在发送中
);
    localparam integer DIV_CNT = (CLK_HZ + BAUD_HZ/2) / BAUD_HZ;
    localparam integer DIV_W   = $clog2(DIV_CNT);

    localparam [1:0] S_IDLE  = 2'd0,
                     S_START = 2'd1,
                     S_DATA  = 2'd2,
                     S_STOP  = 2'd3;

    reg [1:0]       state;
    reg [DIV_W-1:0] baud_cnt;
    reg [2:0]       bit_idx;
    reg [7:0]       shift_reg;

    always @(posedge clk) begin
        if (!rst_n) begin
            state     <= S_IDLE;
            baud_cnt  <= {DIV_W{1'b0}};
            bit_idx   <= 3'd0;
            shift_reg <= 8'd0;
            tx_line   <= 1'b1; // 空闲态必须保持高电平
            tx_busy   <= 1'b0;
        end else begin
            case (state)
                S_IDLE: begin
                    tx_line <= 1'b1;
                    if (tx_start) begin
                        shift_reg <= tx_data;
                        tx_busy   <= 1'b1;
                        baud_cnt  <= {DIV_W{1'b0}};
                        state     <= S_START;
                    end else begin
                        tx_busy <= 1'b0;
                    end
                end

                S_START: begin
                    tx_line <= 1'b0; // 起始位: 显性低电平
                    if (baud_cnt == DIV_CNT - 1) begin
                        baud_cnt <= {DIV_W{1'b0}};
                        bit_idx  <= 3'd0;
                        state    <= S_DATA;
                    end else begin
                        baud_cnt <= baud_cnt + 1'b1;
                    end
                end

                S_DATA: begin
                    tx_line <= shift_reg[0]; // LSB 优先发出
                    if (baud_cnt == DIV_CNT - 1) begin
                        baud_cnt  <= {DIV_W{1'b0}};
                        shift_reg <= {1'b0, shift_reg[7:1]};
                        if (bit_idx == 3'd7) begin
                            state <= S_STOP;
                        end else begin
                            bit_idx <= bit_idx + 1'b1;
                        end
                    end else begin
                        baud_cnt <= baud_cnt + 1'b1;
                    end
                end

                S_STOP: begin
                    tx_line <= 1'b1; // 停止位: 高电平
                    if (baud_cnt == DIV_CNT - 1) begin
                        baud_cnt <= {DIV_W{1'b0}};
                        tx_busy  <= 1'b0;
                        state    <= S_IDLE;
                    end else begin
                        baud_cnt <= baud_cnt + 1'b1;
                    end
                end

                default: state <= S_IDLE;
            endcase
        end
    end
endmodule
```

利用 Verilog 的 **`generate for (i = 0; i < 12; i = i + 1)`**，上述区区 80 行代码只需一行实例化循环就能在单颗 $3\text{ 美元}$ FPGA 里复制出 **12 路互不干扰、零 CPU 中断延迟的并发硬件 UART**（合计仅耗约 $600\text{ 个}$ LUT4！）。

---

## 3. 物联网 FPGA 硬件接口的三大典型失效边界

1. **外部异步信号直接喂进状态机引发亚稳态（Metastability）死锁**：按键、编码器 A/B 相、外部 UART `RX` 引脚的电平跳变与 FPGA 内部 $50\text{ MHz}$ 时钟完全异步。若直接拿原始引脚做状态机跳转条件，一旦跳变沿撞上触发器的 $[t_{\text{su}}, t_{\text{h}}]$ 禁区，寄存器输出会卡在非 0 非 1 的亚稳态导致两个状态比特读到相反值，让状态机掉进非法死锁态！**硬性铁律**：所有外部异步单比特输入信号在进入逻辑前，必须串联**两级 D 触发器同步链（2-FF Synchronizer）**把亚稳态平均无故障时间（MTBF）推高至亿年量级；多比特跨时钟域数据则必须使用格雷码指针异步 FIFO（Async FIFO）。
2. **在 Verilog 中拿逻辑计数器分频产生衍生时钟（Ripple Clock）**：初学者常把分频寄存器 `reg clk_1khz` 直接塞进 `always @(posedge clk_1khz)` 里当二级时钟用——这会把信号甩出专用低偏斜全局时钟树（BUFG），走普通布线资源引发严重的时钟偏斜与保持时间违例！**唯一正确做法**：全模块统一使用主全局时钟 `posedge clk`，分频计数器只输出单周期高电平的**时钟使能脉冲 `tick_1khz`（Clock Enable）**放在 `if (tick_1khz)` 中门控逻辑更新。
3. **仿真能跑通但硬件综合不过（不可综合语法混用）**：`#10` 绝对延时、`initial` 复杂初始化、`for` 动态循环边界与浮点 `real` 运算仅用于 Testbench 仿真激励，绝不可写入待烧录的 RTL 模块中。

---

## 参考文献

1. IEEE Std 1364-2005 / IEEE Std 1800-2017. *IEEE Standard for Verilog / SystemVerilog Hardware Description Language*.
2. Cummings, C. E. (2000). *Nonblocking Assignments in Verilog Synthesis, Coding Styles That Kill!* & (2008) *Clock Domain Crossing (CDC) Design & Verification Techniques Using SystemVerilog*. SNUG Proceedings.
3. Harris, D., & Harris, S. (2021). *Digital Design and Computer Architecture: RISC-V Edition* (Chapter 4: Hardware Description Languages). Morgan Kaufmann.
4. Chu, P. P. (2017). *FPGA Prototyping by SystemVerilog Examples*. Wiley.
