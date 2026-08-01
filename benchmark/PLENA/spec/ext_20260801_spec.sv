// 扩展批 taxonomy-ext-20260801 —— taxonomy 审计驱动的冻结后新增条目。
//
// 记账红线(PD2-20260801-031 §2):本文件的条目**永不并入冻结的 157/796**。
// 独立批次、独立跑、独立表。论文若引用,单列一栏并注明"taxonomy 审计驱动的
// 冻结后扩展"。Leiqi 原话精神:这是做个实验,**结果真实就好**——证不出来、
// 被拒、空洞,都照实报。
//
// 来源:`TAXONOMY.md` 的 C 缺口表。两处缺口,Leiqi 裁定补写:
//   R4 掩码语义      1 条,按"该编码不应被发出"的缺陷形写
//   R8 内存一致性    3 条(裁定给的是 3–5)
//
// 边界与冻结语料同为 `plena`,但走独立的 top 与独立的 run id。

module ext_20260801_spec(
    input logic clk,
    input logic rst,
    input logic [5:0] issued_c_op,
    input logic       issued_c_valid,
    input logic       instr_mem_tl_a_valid_o,
    input logic       instr_mem_tl_a_ready_i,
    input logic       instr_mem_tl_d_valid_i,
    input logic       instr_mem_tl_d_ready_o
);

    // ---- R4 掩码语义:一条关于设计缺陷的 intent ----------------------
    //
    // `operation.svh:167` 把 C_SET_V_MASK_REG = 6'h2E 声明为一个合法的主类别
    // 编码,而整个 RTL 里对它零引用——没有任何单元实现它。
    //
    // 这一格正是 RVV 审计当初记为 `MASK_VM_BAD -> 0, 空` 的那一格。当时只知道
    // 是空;查明后的原因是:编码声明了,RTL 没实现。
    //
    // 按 Leiqi 裁定写成"该编码不应被发出"而不是"该编码合法"。后者会与
    // isa_v_ele_op_available 同型地空洞或过宽——那条恰恰是因为承认了两个无
    // 实现的操作码才被补写出来的。
    //
    // evidence_origin:       design-declaration-without-implementation(新值,
    //                        五字段 schema 的第一次扩值,PD2-029 §1 批准)
    // evidence_locator:      benchmark/plena/src/definitions/operation.svh:167
    //                        以及"全 RTL 零引用"这一事实本身
    // evidence_independence: false
    //
    // 预期风险,先写下来再跑:若前端从不产生该编码,这条会**平凡为真**。
    // 那不是成功,那是一条空洞属性,照实报。
    ext_r4_mask_op_not_issued: assert property (@(posedge clk) disable iff (rst)
        issued_c_valid |-> issued_c_op != 6'h2E);

    // ---- R8 内存一致性:三条跨通道的序 -------------------------------
    //
    // 先确定设计承诺了什么:冻结语料里已有 10 条 no_c_* / no_e_*,它们说明
    // PLENA 只用 TileLink-UL 的 A/D 两通道,不用 B/C/E,也就是**不承诺任何
    // 一致性协议**。所以这一类在 PLENA 上能说的序,只剩取指通道自身的
    // 请求-响应序,而不是多核一致性。这个收窄本身要披露。
    //
    // evidence_origin:       local-protocol-package
    // evidence_locator:      src/memory/HBM/TileLink_Lib/tl_pkg.svh(TL-UL)
    // evidence_independence: false —— TileLink 是外部规范,但我们引的是设计
    //                        自带的那份副本,不是可独立核对的发行版

    // 1. 未发请求就不该收到响应。写成有界形式:复位后第一拍不可能有响应。
    //    有界是诚实的:无界的"总有一个先前的请求"需要计数器,而边界上没有。
    ext_r8_no_unsolicited_first: assume property (@(posedge clk)
        $rose(rst) |=> !instr_mem_tl_d_valid_i);

    // 2. 响应通道的接收端在有请求在途时不得永久拒收——写成:发出请求的那一拍
    //    就必须已准备好接收响应。这是设计承诺的一部分还是我们的推断?
    //    **是推断**,故此条最可能被证否,照实报。
    ext_r8_ready_when_requesting: assert property (@(posedge clk) disable iff (rst)
        instr_mem_tl_a_valid_o |-> instr_mem_tl_d_ready_o);

    // 3. 请求握手成立之后,请求方不得在同一拍撤销 valid。与 hs_instr_a 的
    //    区别:那条管"未被接收时不得撤销",这条管"被接收当拍的原子性"。
    ext_r8_accept_atomic: assert property (@(posedge clk) disable iff (rst)
        instr_mem_tl_a_valid_o && instr_mem_tl_a_ready_i |-> instr_mem_tl_a_valid_o);

endmodule
