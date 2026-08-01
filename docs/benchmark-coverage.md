# spec 覆盖审计(B5,2026-08-01)

审计对象:六个 benchmark 的边界 spec。方法:逐边界读网表端口族 + 读 RTL
找真实依据;每条补写性质都给出出处(文件:行,或 RVV 条款号),拿不准的
不写,记入"待定"。**既有性质一个字未动**;补写只增不改,逐文件用抽取脚本
(性质文本去注释、归一空白后逐字节比对)证明旧集合不变,新集合恰为新增。

12 类(见 `benchmark/TAXONOMY.md`;plena_spec 11 节 + fp_sfu 的
numeric-format):

reset-behaviour / interface-handshake / payload-stability /
transaction-legality / encoding-legality / build-configuration-legality /
issue-exclusivity / field-dependency / operand-addressability /
illegal-encoding-inertness / execution-state-sequencing / numeric-format

---

## PLENA_full(top = plena,81 → 112 条,11 类)

边界:五条 TileLink host 链 + clk/rst/system_break;译码包
`exe_stage_op`/`decode_stage_op` 以层级引用入内(plena_spec.sv 头注释)。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 20+2 |
| interface-handshake | 6+3 |
| payload-stability | 6 |
| transaction-legality | 11+6 |
| encoding-legality | 8+6 |
| build-configuration-legality | 1+1 |
| issue-exclusivity | 10+4 |
| field-dependency | 5 |
| operand-addressability | 2+2 |
| illegal-encoding-inertness | 2+3 |
| execution-state-sequencing | 10+4 |
| numeric-format | **blocked-doc-missing**:`m_out_scale`/`v_out_scale` 确实把 MX 尺度搬过芯片边缘;OCP MX 文档不在 RelatedWork/,PLAN-1b 不臆测 |

清点:`brk_sticky` 已按裁定合并,82→81;PLAN-1b 在此基线上新增
31 条,全部是既有意图在缺失通道或 `decode_stage_op` 上的对仗。

## PLENA_systolic(top = mx_systolic_array,7 → 9 条,2 类不变)

边界信号族:模式对(control 单比特:0=GEMM 用 in_*_valid,1=GEMV 用
in_*_v_valid,mx_systolic_array.sv:82-83)、清空(clear_accumulator)、四路
操作数流(elem+scale+valid)、两路结果(m_out_fp+m_out_valid,v_out_fp)。
无 ready、无地址、无总线、无枚举编码字段。

补写 2 条(均入既有 reset-behaviour 节):

- `sys_no_mm_input_in_reset`(assume):复位中矩阵流 valid 恒低。既有
  `sys_no_input_in_reset` 只盖了向量流一对,矩阵流一对是空缺;环境侧真实
  成立——驱动方 streamer 的 valid 出自 `register_slice_wo_hs`,复位清零
  (register_slice_wo_hs.sv:18-20)。
- `sys_reset_clears_m_out`(assert):rst |=> m_out_fp == '0。结果寄存器
  复位清零是设计自己写的(mx_systolic_array.sv:174-183)。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 5+2 |
| interface-handshake | **理由**:边界无 ready/背压,valid-only 流,"不得撤回"无从谈起 |
| payload-stability | **理由**:脉动流每拍换数是设计本义,无 stall/hold 语义可陈述 |
| transaction-legality | **理由**:无总线/通道 |
| encoding-legality | **理由**:唯一控制字段 control 为单比特,无非法值可表示 |
| build-configuration-legality | **理由**:无配置门控的编码过此边界 |
| issue-exclusivity | **理由+待定**:GEMM/GEMV 互斥由单比特模式在结构上成立;"未选流 valid 恒低"作为环境假设,因驱动方 streamer 流水在模式切换后可能残留数拍,不能确立,记待定 |
| field-dependency | **理由**:操作数族无修饰字段;elem/scale 同拍同 valid 是接口形状而非字段依赖 |
| operand-addressability | **理由**:无地址过此边界 |
| illegal-encoding-inertness | **理由**:无编码字段,无非法编码可表示 |
| execution-state-sequencing | 2 |
| numeric-format | **理由+待定**:操作数是 MX 块格式(elem+scale),但 OCP MX 文档不在 RelatedWork/(TAXONOMY.md 已记此缺),设计内嵌断言(fp_ieee_partition.sv:35)只覆盖 1+6+5 标量路径,不覆盖此边界——宁缺,待文档入库 |

清点:考虑过 `v_out_fp == m_out_fp[95:0]`(GEMV 结果即 GEMM 首行,
mx_systolic_array.sv:172),因只是复述一条 assign、无鉴别力而不写。

## PLENA_mcu(top = mx_systolic_mcu,9 → 11 条,3 → 5 类)

边界信号族:命令(control,**类型为 M_OP**,mx_systolic_mcu.sv:42)、累加器
地址握手(acc_waddr[1:0] + fetch_next_acc_waddr_valid/ready)、排空/等待对
(empty_in_progress/wait_for_output)、两路操作数流、结果对
(v_result+v_result_write_req)。

补写 2 条(各立新节):

- `mcu_op_defined`(assume,encoding-legality):control ≤ 4'h9。M_OP 枚举
  末member MM_PS=4'h9(operation.svh:22-33),4 比特字段可表示 A–F,非同义
  反复;与芯片级 `isa_m_op_defined` 同据同形,落到本边界。
- `mcu_acc_waddr_in_range`(assume,operand-addressability):请求有效时
  acc_waddr < 2。累加器槽数 ACC_NUM = K/M = MLEN/BLEN = 16/8 = 2
  (block_data_buffer.sv:25,matrix_machine.sv:198-200 的 K=MLEN、M=BLEN,
  configuration.svh:10-12),而 acc_waddr 2 比特可表示 0–3:越界可表示,
  非同义反复(与 plena R3 节点名的教训一致——fps1≤7 那类按字段位宽写的
  同义反复曾被审计删除,此条不是那种)。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 5 |
| interface-handshake | **理由**:唯一 valid/ready 对的不可撤回性已由 `mcu_fetch_stable` 陈述(挂在 payload-stability 节,冻结语料不动);再立一节即同文重复计数 |
| payload-stability | 3 |
| transaction-legality | **理由**:无总线/通道 |
| encoding-legality | 0+1 |
| build-configuration-legality | **理由**:M_OP 无配置门控成员(operation.svh 中无 ifdef 臂;MAMBA 门控在 V_ELEMENT_OP) |
| issue-exclusivity | **理由**:单命令字段驱动单执行单元,无并行发射字段可互斥 |
| field-dependency | **理由**:acc_waddr 与 fetch valid 的配对已由 payload-stability 两条 assume 覆盖,再写即重复 |
| operand-addressability | 0+1 |
| illegal-encoding-inertness | **理由(发现)**:本单元对未实现的 M_OP(MV_BIC/BMV_WO/MM_BIC/BMM_WO/MM_PS)并**不**惰性——任意非 STALL 值都被锁存进执行寄存器并走 MM 数据通路(mx_systolic_mcu.sv:189-191、205-216 的 else 臂),惰性断言为假;真实契约只能是环境不发,即 encoding-legality 的 assume。此差距是关于设计的事实,照实记 |
| execution-state-sequencing | 1 |
| numeric-format | **理由+待定**:同 systolic——MX 块格式,OCP MX 文档不在库,宁缺 |

清点:`mcu_fetch_stable` 语义是握手类(valid 不得撤回)而节在
payload-stability——挂靠错位仅清点,不动。

## PLENA_fp_sfu(top = fp_sfu,9 条,6 类)——无补写

边界:operation[3:0](S_FP_OP)、data_in/out[11:0](1+6+5)、
data_out_valid、reg_waddr/stored_reg_waddr[2:0]。审计结论:六个空类各有
真实理由,无可诚实补写之条。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 2 |
| interface-handshake | **理由**:无 ready/背压,valid-only |
| payload-stability | 1 |
| transaction-legality | **理由**:无总线/通道 |
| encoding-legality | 1 |
| build-configuration-legality | **理由**:S_FP_OP 无配置门控成员;本单元三操作(EXP/RECI/SQRT)全在配置内 |
| issue-exclusivity | **理由**:单操作字段、单单元,无可互斥物 |
| field-dependency | 1 |
| operand-addressability | **理由**:本单元内无按 reg_waddr 索引的阵列——地址仅被锁存回传(fp_sfu.sv:44,50);其指向的 scalar regfile 深 1<<3,3 比特字段按构造不可越界,正是 plena R3 节自陈删除的那类同义反复 |
| illegal-encoding-inertness | **理由**:"未实现操作以沉默作答"已由 `sfu_other_op_quiet` 陈述(在 execution-state-sequencing 节),再立 R7 节即同文重复计数 |
| execution-state-sequencing | 2 |
| numeric-format | 2 |

## coral-npu(top 边界 = decode_ari_spec,2 → 4 → 16 条)

边界:inst[88:0](RVVCmd:opcode[88:87]、bits[86:62]=指令位 31:7、
rs1[61:30]、arch_state[29:0])+ inst_valid → lcmd[136:0] + lcmd_valid。
bits 内字段落位(照 rvv_backend_decode_unit_ari.sv:91-99):
funct6=[86:81]、vm=[80]、vs2=[79:75]、vs1/imm=[74:70]、funct3=[69:67]、
vd=[66:62]。参照:RVV v1.0 手册在
`Papers/MyPapers/2027_ASPLOS/RelatedWork/riscv-v-spec-1.0.pdf`,条款已逐条
对照原文;evidence_independence=true **仅**对引 RVV 条款的条目主张。

补写 2 条(各立新节,条款均已对 PDF 原文核过):

- `coral_zve32x_no_fp_decode`(assert,build-configuration-legality):
  funct3 为 OPFVV(3'b001)/OPFVF(3'b101)的指令不得译出
  (|-> !lcmd_valid)。依据:§18.2 Table 19,Zve32x 的 FP32/FP64 均为 N;
  §10.1 表给出 funct3 编码。RTL 侧:ZVE32F 关时 valid_opf 臂被编译掉、
  check_special 对该两类保持 0(rvv_backend_decode_unit_ari.sv:107-125、
  2556 起),lcmd_valid = inst_encoding_correct = 0。这正是 PLENA
  `isa_v_ele_op_available` 的同型:ISA 里合法、此构建里非法。
- `coral_masked_vadd_vd_not_v0`(assert,operand-addressability):
  vm=0 的 VADD.VV(funct3=OPIVV、funct6=6'b000000)若 vd=v0 则不得译出。
  依据:§5.3 "The destination vector register group for a masked vector
  instruction cannot overlap the source mask register (v0), unless … These
  instruction encodings are reserved."(已引原文);VADD=6'b000_000
  (rvv_backend.svh:188,与 §11.1 一致)。RTL 侧:check_vd_overlap_v0
  (…decode_unit_ari.sv:2420,对 VADD 臂 :2581);写掩码例外(compares)
  RTL 同样豁免,与条款例外吻合,故按单指令族窄写,不过宽。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | **理由**:纯组合译码单元,无复位端口(文件头已自陈,DISABLE-IFF-INCOMPATIBLE 的实例) |
| interface-handshake | **理由**:无 ready/背压,inst_valid 单向 |
| payload-stability | **理由**:组合译码同拍消费,无 stall/hold 语义 |
| transaction-legality | **理由**:无总线/通道 |
| encoding-legality | 1+1(CLAUSES.md §4 的全量条款战役仍是独立工作项) |
| build-configuration-legality | 1+5 |
| issue-exclusivity | **理由**:一进一出,无并行发射字段 |
| field-dependency | 0+2 |
| operand-addressability | 1+2 |
| illegal-encoding-inertness | 0+2(第四类 opcode 仍被 assume 排除,不重复立条) |
| execution-state-sequencing | **理由**:组合单元,无执行状态 |
| numeric-format | **理由**:Zve32x 整数子集,构建内无 FP 格式(EXE_UNIT_e 无 FMA/FCVT/… 成员),无格式约定可约束 |

(另有 response-causality 1 条,12 类之外,照 TAXONOMY B 表 T-causality 记。)

## tiny-tpu(top = tpu,0 → 6 → 11 条,从零立)

**边界清单(先立边界,后动笔)**:top `tpu` **无任何输出端口**(训练结果留在
内部 unified_buffer,上游只在仿真里层级读取)——所以边界上的 assert 只能
经层级引用入内(plena 的既有先例),约束输入的条目为 assume。输入族:

- 主机写口:ub_wr_host_data_in[31:0](2 lane×16)+ ub_wr_host_valid_in[1:0]
- UB 读命令:ub_rd_start_in(脉冲)+ ub_ptr_select[8:0] + ub_rd_addr_in[15:0]
  + ub_rd_row_size/col_size[15:0] + ub_rd_transpose
- 标量参数:learning_rate_in / vpu_leak_factor_in /
  inv_batch_size_times_two_in(各[15:0])
- 路由与相位:vpu_data_pathway[3:0](链使能,每位插入一个 VPU 模块,
  vpu.sv:245-364)、sys_switch_in(影子权重切换)

写入 `spec/tpu_spec.sv` 6 条:reset-behaviour 4(2 assume + 2 层级 assert,
出处 unified_buffer.sv:206-240、vpu.sv:369-381 的复位清零)、
encoding-legality 1(ub_ptr_select 只定义 0–6,9 比特可表示 7–511:
unified_buffer.sv:489-549 的 case 无 default)、operand-addressability 1
(ub_rd_addr_in < 128:ub_memory 深 128,unified_buffer.sv:4,59;16 比特
地址可越界)。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 4+2 |
| interface-handshake | **理由**:全边界无 ready;主机写与命令均 valid-only |
| payload-stability | **理由**:命令字段仅在 start 脉冲拍被采样(unified_buffer.sv:488),流每拍换数,无 hold 语义 |
| transaction-legality | **理由**:无总线协议,主机口是裸写通道 |
| encoding-legality | 1 |
| build-configuration-legality | **理由**:全设计无配置宏(netlist.sh 自陈"no configuration macros"),无配置门控编码 |
| issue-exclusivity | **理由**:vpu_data_pathway 各位是带旁路的链使能(vpu.sv:245-364),任意组合都是定义好的数据通路,无互斥可立 |
| field-dependency | **理由**:读命令字段依赖 start 是采样构造,写成条目即复述 RTL |
| operand-addressability | 1+2 |
| illegal-encoding-inertness | 0+1(空 weight 命令的专用 launch 脉冲;未定义 ptr_select 仍由已有 assume 排除) |
| execution-state-sequencing | **绑定后改判**:七条读通道有独立计数器,“单流引擎不得重入”的角色前提不成立;影子权重互锁仍无出处 |
| numeric-format | **理由**:16 位定点(fixedpoint.sv),每个位型都是数,无特殊编码可排除;库中亦无外部定点格式文档 |

审计中查过并排除:零尺寸读命令(row+col=0)不悬死——计数器比较
`counter+1 < row+col` 恒假,流不启动(unified_buffer.sv:301),无须假设。

---

## 待定清单(汇总,均已在各节标注)

1. systolic:GEMM/GEMV 未选流 valid 恒低(流水残留待查)。
2. systolic/mcu:MX scale/element 的 numeric-format——**堵在 OCP MX 文档
   不在 RelatedWork/**(TAXONOMY.md 2026-08-01 修订节已记,请 Leiqi 按 RVV
   先例入库)。
3. coral:CLAUSES.md §4 的 30–60 条条款级补写是独立战役,不属本轮。
4. tiny-tpu:sys_switch 影子权重互锁;未定义 ptr_select 的惰性断言。
5. mcu:matrix_machine 实际只发 {STALL_M,MV_IC,MV_WO,MM_IC,MM_WO} 的更强
   子集 assume——需查 matrix_machine 发射逻辑后再写。

---

# 计划 1b:36 格应许清单(2026-08-01,第二轮)

方法照 `docs/PLAN-1b-spec-expansion.md`:**先问"这个角色的边界该承诺
什么",不问"实现里能挖出什么"**。三步严格分离——(1) 应许清单,**不打开任何
实现文件**;(2) 出处坐实并分级;(3) 才打开 RTL/网表绑定信号名与位布局。
本清单的每一条"应许句"都通过试金石:**把实现遮住,这句话仍讲得出"为什么
该有"**。

去向取值:`写` / `rejected-no-source` / `blocked-doc-missing` /
`pending-ruling` / `角色无此承诺`。第 3 步绑定后被改判的,行末注明
"绑定后改判"。

## coral-npu — 角色:RVV Zve32x / VLEN=128 的**算术译码边界**

输入是指令位 + 已取的标量操作数 + **架构向量状态**(vl/vstart/ma/ta/xrm/
xsat/sew/lmul),输出是一条已译码命令与它的 valid。这个角色的承诺来自一份
**公开手册**:一条编码合法或保留,不由这份 RTL 决定。

**本文件的一条分工约定(新立,写进 spec 节注释)**:此边界上
`encoding-legality` 记**关于输入流良构性的 assume**,
`illegal-encoding-inertness` 记**"保留编码不得译出"的 assert**。二者在
此边界都只能落到 `lcmd_valid` 上,不这样分就会变成同一句话的两种措辞。

| 格 | # | 该承诺什么 | 依据 | 去向 |
|---|---|---|---|---|
| reset-behaviour | c1 | 复位后向量状态应是"可被单条 vsetvl 读回再恢复"的一致状态 | RVV §3.11 | rejected-no-source:状态在 CSR 侧,不过此边界 |
| | c2 | 复位期间不得译出命令 | 类定义 T-reset | rejected-no-source:**纯组合译码单元无复位端口**(DISABLE-IFF-INCOMPATIBLE 实例,文件头已自陈) |
| | c3 | 复位后 vill 置位直到一条合法 vset 写入 | RVV §3.11 Note | rejected-no-source:复位/CSR 不过此边界;绑定时纠错:`vill=inst[29]` 实际存在 |
| | c3b | **vill 置位时,依赖 vtype 的算术指令必须被拒绝** | RVV §3.4.4 | written `coral_vill_rejects_arithmetic`(绑定纠错,方向仍由外部标准决定) |
| interface-handshake | c4 | 已提供的指令在被接受前不得撤回 | AXI/TileLink 惯例 | rejected-no-source:**边界无 ready**,inst_valid 单向 |
| | c5 | 未准备好时不得接受指令 | 同上 | rejected-no-source:同上 |
| | c6 | 有输出必有输入(因果) | 类定义 T-causality | 已有 `ari_lcmd_needs_inst` |
| payload-stability | c7 | 指令位在未被接受期间不得改变 | AXI-Stream 惯例 | rejected-no-source:无 stall 窗口(同拍组合消费) |
| | c8 | arch_state 在指令有效期间不得改变 | 同上 | rejected-no-source:同上 |
| | c9 | bits/rs1/arch_state 必须属于同一条指令 | 类定义 | rejected-no-source:同一 packed struct,按构造成立 |
| encoding-legality | c10 | 主类别 opcode 必须落在标准定义的三类内 | RVV §5 | 已有 `rvv_opcode_defined` |
| | c11 | **配置指令(funct3=OPCFG=3'b111)不该进算术译码单元**——vset{i}vl{i} 写的是 vtype/vl,不是算术操作 | RVV §6、§10.1 Table 15 | written `coral_no_config_in_arithmetic`(assume) |
| | c12 | 未分配的 funct6 不得被当作合法指令 | RVV §19 | 归 R7,见 c22 |
| build-configuration-legality(此格在 coral 上是**运行时**配置状态,详见下方裁定请求) | c13 | **vsew 的 1XX 编码是保留值**,不得作为非 vill 架构状态出现 | RVV §3.4.1 Table 3 | written `coral_valid_vsew_defined`(assume) |
| | c14 | **vlmul=3'b100 是保留编码,Zve32x 的 1/8 也低于 SEWMIN/ELEN=1/4** | RVV §3.4.2 | written `coral_valid_lmul_supported`(assume) |
| | c15 | **vl 不得超过 VLMAX**;本 build VLEN=128,VLMAX ≤ LMUL_max·VLEN/SEW_min = 8·128/8 = 128 | RVV §6.3 规则 5c + §3.4.2 | written `coral_vl_within_build_max`(assume,写必要上界) |
| | c16 | **vstart 不得超过当前配置的最大元素号**;上界 = VLMAX_max−1 = VLEN−1 = 127 | RVV §3.7 | rejected-no-source(绑定后改判):`vstart` 本身仅 7 位,全局 127 上界是同义反复;当前 VLMAX 的精确上界留待独立组合化 |
| | c17 | **Zve32x 不支持 EEW=64**,携 SEW=64 的指令在本 build 不得译出 | RVV §18.2 Table 19 | written `coral_zve32x_no_sew64_decode`(assert) |
| | c18 | 浮点指令族在 ZVE32F 关时不得译出 | RVV §18.2、§10.1 | 已有 `coral_zve32x_no_fp_decode` |
| issue-exclusivity | c19 | 一条指令只命令一个执行单元 | RVV §5(一指令一操作) | rejected-no-source:**输出是单条已译码命令,执行单元由单一枚举字段命名,互斥按构造成立**——与 PLENA 相反(那里各单元字段并排,才需要 10 条) |
| | c20 | 同拍不得译出两条 uop | 类定义 | rejected-no-source:`lcmd_valid` 是单比特 |
| | c21 | 掩码写与数据写不得同拍发向同一目标 | 类定义 | rejected-no-source:此边界无写端口 |
| field-dependency | c22 | **vadc/vsbc 恒为带掩码形式,vm=1 的编码是保留的** | RVV §11.4 | written `coral_carry_requires_mask`(assert) |
| | c23 | **vmv.v.\*(与 vmerge 共享 funct6,vm=1)的 vs2 必须是 v0**,其余 vs2 保留 | RVV §11.16 | written `coral_move_requires_v0_vs2`(assert) |
| | c24 | vmadc/vmsbc 的 vm 只切换有无进位输入,两种都合法 | RVV §11.4 | rejected-no-source:**标准明说两种都合法,没有可写的约束** |
| operand-addressability | c25 | **LMUL>1 时寄存器组必须按 LMUL 对齐**(LMUL=2 偶数、4 的倍数、8 的倍数),否则编码保留 | RVV §3.4.2、§5.2 | written `coral_vadd_group_alignment`(assert,窄化到同宽 VADD.VV) |
| | c26 | **vadc/vsbc 的 vd 不得为 v0**(v0 是进位来源) | RVV §11.4 末句 | written `coral_carry_vd_not_v0`(assert) |
| | c27 | 带掩码指令的 vd 不得与 v0 重叠(写掩码值者除外) | RVV §5.3 | 已有 `coral_masked_vadd_vd_not_v0` |
| illegal-encoding-inertness | c28 | **OPIVV 下未分配的 funct6 不得译出** | RVV §19 指令清单 | written `coral_reserved_opivv_quiet`(assert,funct6=010100) |
| | c29 | **某 funct6 未分配的 funct3 变体不得译出**(如 OPIVI 无 vsub/vmin/vmax 变体) | RVV §19 | written `coral_reserved_vsub_vi_quiet`(assert) |
| | c30 | 第四类 opcode(2'b11)的惰性 | — | rejected:已被 `rvv_opcode_defined` 假设排除,断言空真(首轮已记) |
| execution-state-sequencing | c31 | 冒险互锁 | 类定义 T-pipeline | rejected-no-source:组合单元,无执行状态 |
| | c32 | uop 发射顺序 | 同上 | rejected-no-source:同上 |
| | c33 | vstart 恢复后的续跑序 | RVV §3.7 | rejected-no-source:此边界看不到执行 |
| numeric-format | c34 | 浮点格式约定 | IEEE 754 | 角色无此承诺:Zve32x 整数子集,`EXE_UNIT_e` 无 FP 成员 |
| | c35 | 定点舍入模式必须是定义值 | RVV §3.8 Table 5 | rejected-no-source:**vxrm 两比特四值(rnu/rne/rdn/rod)全部有定义,无非法值可排除** |
| | c36 | 饱和标志的格式约定 | RVV §3.9 | rejected-no-source:vxsat 是单比特,同上 |

**请 Leiqi 裁定(不阻塞本轮)**:c13–c17 是 RVV 意义上的 **R2 运行时配置状态
合法性**,而 12 类里这一格的名字是 `build-configuration-legality`。PLENA 当初
披露的是"我们只有构建期,同名不同物";coral 这里第一次真的写到了运行时状态。
本轮**沿用旧类名 + `reference_type: R2` + 节注释披露**,没有新增类名(新增会动
12 类参照系)。若要拆成两个类名,请裁定。

## tiny-tpu — 角色:一个**脉动阵列训练加速器**的顶层

主机写口、UB 读命令口、标量超参、VPU 链路选择与影子权重切换;**无输出端口**,
所以断言经层级引用落到设计自陈的两个内部接口上(先例:plena_spec 的
`exe_stage_op`,理由写在那份文件头)。上游是公开教学设计、无架构文档,
`evidence_origin` 基本是 `rtl-inferred`,`evidence_independence=false` 照实标。
**这不影响方向**:下面每一条的理由都是"一个 TPU 该怎样",不是"RTL 里有什么"。

| 格 | # | 该承诺什么 | 依据 | 去向 |
|---|---|---|---|---|
| reset-behaviour | t1 | 复位中主机不得写 / 不得发读命令 | 交付惯例 | 已有两条 assume |
| | t2 | 复位中内部两个接口不得宣告数据 | 同上 | 已有两条 assert |
| | t3 | **复位中不得脉冲影子权重切换**——切换是一次架构事件,复位中发出它没有定义的含义 | 交付惯例(与 t1 同族,换通道) | written `tpu_no_weight_switch_in_reset`(assume) |
| | t4 | **复位后阵列不得向缓冲宣告结果** | 同上 | written `tpu_reset_no_array_result`(assert,层级引用) |
| interface-handshake | t5 | 主机写口应有背压 | AXI-Stream | rejected-no-source:**全边界无 ready**;写成条目即凭空发明协议 |
| | t6 | 读命令应被确认 | 同上 | rejected-no-source:同上 |
| | t7 | 内部操作数流应有 ready | 同上 | rejected-no-source:阵列是 valid-only 流 |
| payload-stability | t8 | **学习率在一次训练步进行中不得改变**——它被广播给所有 lane,中途变化会让同一步的不同 lane 用不同学习率 | 角色(训练加速器的超参语义) | rejected-no-source(绑定后):没有唯一的训练步边界,七条读通道可重叠,强行选一个计数器会臆造交易语义 |
| | t9 | **VPU 的 leak factor / inv_batch 在一趟流进行中不得改变**——同理,同一趟的元素必须用同一组常数 | 同上 | rejected-no-source(绑定后):VPU 只有组合路由和逐级 valid,没有公开文档定义“一趟”的边界 |
| | t10 | 读命令字段在流进行中保持 | AXI-Stream | rejected-no-source:命令只在 start 拍被采样(首轮已记) |
| transaction-legality | t11–t13 | 通道/事务字段合法性、id 纪律、突发长度 | TileLink/AMBA | 角色无此承诺:**无总线协议**,主机口是裸写通道 |
| encoding-legality | t14 | 读命令必须命名一个已定义的读通道 | 设计声明(case 臂 0–6 无 default) | 已有 `tpu_ptr_select_defined` |
| | t15 | **读命令必须命名一块非空的数据**(row/col 皆非零) | 角色:命令必须命令点什么 | 归 R7 写成惰性断言(见 t28),避免与 assume 互相架空 |
| | t16 | VPU 链路选择的每个组合都该是定义好的通路 | 设计结构 | rejected-no-source:各位是带旁路的链使能,任意组合合法(首轮已记) |
| build-configuration-legality | t17–t19 | 构建期宏门控的编码 / 配置门控的操作 / 配置相关的合法性 | 设计声明 | 角色无此承诺:**全设计无配置宏**(netlist.sh 自陈);尺寸是参数但无编码被它门控 |
| issue-exclusivity | t20 | 同时只能有一个命令占用读通路 | 角色:单命令口、单流引擎 | rejected-no-source:按构造只有一个命令口,无并行发射字段可互斥;时序侧的"不得重入"归 t23 |
| | t21 | 权重载入与矩阵乘不得同时 | 角色 | rejected-no-source:**双缓冲影子权重的全部意义就是两者可以并行** |
| field-dependency | t22 | 转置修饰只对二维张量有意义 | 角色 | pending-ruling:需先确定各通道是否都按二维读;绑定时若 RTL 一律施加转置,则此承诺讲不通 |
| | t23 | 命令字段依赖 start | 采样构造 | rejected-no-source:写成条目即复述 RTL(首轮已记) |
| | t24 | 超参字段只在其消费者被使能时有意义 | 角色 | rejected-no-source:超参是常驻广播值,无使能位与之配对 |
| operand-addressability | t25 | 读命令基址必须落在缓冲深度内 | 设计常量 | 已有 `tpu_rd_addr_in_range` |
| | t26 | **读命令的形状不得超过阵列一次能接的行/列数**——超过的部分没有硬件接得住 | 设计常量(阵列尺寸) | written `tpu_systolic_shape_fits`(assume,只约束映射到 2 lane 的空间维) |
| | t27 | **主机写不得越过缓冲末端** | 设计常量 | written `tpu_host_write_in_range`(assert,层级引用内部写指针) |
| illegal-encoding-inertness | t28 | **空命令(row 或 col 为零)不得启动一趟流**——一条不搬运任何数据的命令,不该让机器动起来 | 角色 | written `tpu_empty_weight_cmd_quiet`(assert,窄化到具有专用 launch 脉冲的 weight 通道) |
| | t29 | 未定义的 ptr_select 不得有效果 | 角色 | rejected:已被 `tpu_ptr_select_defined`(assume)排除,断言空真——与 coral c30 同型 |
| | t30 | 越界地址不得写入 | 角色 | rejected:同上,已被 `tpu_rd_addr_in_range` 排除 |
| execution-state-sequencing | t31 | **一趟流进行中不得再发 start**——单流引擎,重入会截断上一趟 | 角色 | rejected-no-source(绑定后改判):实际是七条独立读流,“单流引擎”前提不成立 |
| | t32 | 影子权重切换与载入之间的互锁 | — | pending-ruling(首轮已记):RTL 未自陈互锁,写之即臆测 |
| | t33 | 结果写回必须跟在一趟流之后 | 角色(因果) | rejected-no-source:属 T-causality(12 类之外),且需要跨接口的计数器 |
| numeric-format | t34 | 定点格式的特殊值约定 | IEEE 754 / 定点惯例 | 角色无此承诺:16 位定点每个位型都是数,无保留编码 |
| | t35 | 溢出/饱和策略 | 外部文档 | blocked-doc-missing:库中无定点格式规范可引 |
| | t36 | 尺度/指数字段的合法性 | OCP MX | 角色无此承诺:非块浮点设计 |

## PLENA_full — 角色:**TileLink host 芯片 + 一套自我声明的 ISA**

五条 host 链 + 一份 `operation.svh` 声明的指令集。承诺的两个来源是
**vendored 的 TileLink 包**(声明,不是行为)与 **operation.svh**(同上);
`evidence_independence` 一律 false,措辞照既有 locator。

| 格 | # | 该承诺什么 | 依据 | 去向 |
|---|---|---|---|---|
| reset-behaviour | p1 | 复位中不得占用任一链的请求通道 | 类定义 T-reset | 已有 15 条 |
| | p2 | **复位中不得对任一链宣告"可以收响应"**——现有三条只盖了 instr/m_ele/v_ele,**两条 scale 链是缺口**;设备可以对一台正在复位的机器完成事务 | 同上,换通道 | written `rst_m_scl_d_rdy` / `rst_v_scl_d_rdy` |
| | p3 | 复位是状态不是沿 | 同上 | 已有 `rst_hold_instr` |
| interface-handshake | p4 | host 侧 A 通道 valid 不得撤回 | tl_pkg | 已有 5 条 |
| | p5 | **设备侧 D 通道 valid 同样不得撤回**——不可撤回是**每个通道的发送方**的义务,现有六条只写了 host 侧;没有这条,下游模块的环境里响应可以凭空消失 | tl_pkg(TL-UL D) | written `hs_instr_d` / `hs_m_ele_d` / `hs_v_ele_d`(assume) |
| | p6 | 请求最终会被接受 | 类定义(liveness) | 已有 `fetch_progress` |
| payload-stability | p7 | A 通道载荷在停等期间不得变 | 类定义 | 已有 5 条 |
| | p8 | 取回的指令字在未被接受期间不得变 | 同上 | 已有 `isa_instr_stable` |
| | p9 | D 通道整包载荷稳定(而非只有 opcode 位段) | 同上 | rejected-no-source:与 p8 同一意图换措辞,正是 `brk_sticky` 教训要避免的 |
| transaction-legality | p10 | **本设计是 TL-UL host:A 通道 opcode 只能是 Get/PutFullData/PutPartialData**,不得出现 Acquire\*/Intent/Arithmetic/Logical——十条 no_c/no_e 已经说明它不参与一致性,那么它也不该发一致性/扩展操作码 | tl_pkg `tl_a_op_e` | written `data_{m,v}_{ele,scl}_a_is_ul` ×4 |
| | p11 | **取指的响应只能是 AccessAckData**——A 侧全是 Get,TL-UL 里 Get 的应答就是它 | tl_pkg `tl_d_op_e` | written `fetch_response_is_data`(assume) |
| | p12 | **取指的响应不得 denied 或 corrupt**——这两位是 TileLink 的错误面,而本设计没有错误通路 | tl_pkg TL_D_STRUCT | written `fetch_response_has_no_error`(assume)+ 记为设计发现 |
| | p13 | 请求地址必须按其 size 对齐 | TileLink 惯例 | pending-ruling:绑定时若取指地址不是字节地址则此句不成立,见下方绑定记录 |
| | p14 | source/sink 纪律(响应的 source 必须是在飞请求的 source) | tl_pkg | rejected-no-source:需要在飞事务表,边界上没有计数器,写成有界形式就退化成 p11 |
| encoding-legality | p15 | 已译码包的六个操作字段都不得超出各自枚举 | operation.svh | 已有 6 条(**exe 级**) |
| | p16 | **译码器自己的输出同样不得超出枚举**——`exe_stage_op` 说的是"调度器与它之间的一切",`decode_stage_op` 说的是"译码器本身";文件头已把这对仗写成规矩("Saying a thing at both is not repetition") | operation.svh | written `isa_decode_*_op_defined` ×6 |
| | p17 | 取回的指令字 opcode 合法 | operation.svh | 已有 2 条 assume |
| build-configuration-legality | p18 | MAMBA 关时两个扩展 opcode 不得出现在已译码包 | global_define.vh:7 | 已有 `isa_v_ele_op_available`(exe 级) |
| | p19 | **同一句在译码器输出上也该成立**——否则"译码器可以译出本 build 没有的操作,只要调度器拦住"就是没被排除的实现 | 同上 | written `isa_decode_v_ele_op_available` |
| | p20 | 其它被宏门控的操作 | global_define.vh | rejected-no-source:该头文件中除 MAMBA 外无门控执行操作的宏臂 |
| issue-exclusivity | p21 | 一条指令只命令一个单元 | decoder 发射结构 | 已有 7 条(exe 级)+ 3 条(decode 级) |
| | p22 | **decode 级的对仗还缺四条**:v_reduct 独占、BREAK 独占、配置写独占、Hadamard 独占 | 同上 | written `isa_decode_{vector_red,break,config,hadamard}_alone` |
| | p23 | 已译码包内不得同时命名两个写目标 | 类定义 | rejected-no-source:与 `isa_no_dest_when_stalled`/`isa_stall_writes_nothing` 重叠 |
| field-dependency | p24 | 修饰位只在被修饰的操作出现时有效 | decoder | 已有 5 条 |
| | p25 | **步长寄存器字段是访存的修饰,没有访存时它修饰不了任何东西** | 角色 + operation.svh(gp_rstride 属 OP_BUNDLE) | pending-ruling:需绑定时核对译码器是否在无访存时清零;若不清零则是发现 |
| | p26 | fp 目标寄存器只应由标量 FP 操作命名 | operation.svh | rejected-no-source:`isa_no_dest_when_stalled` 已覆盖"全停时不得命名";更强的"只有 S_FP 能命名 fpd"没有出处支持(矩阵/向量路径是否写 fp 寄存器,声明里看不出来) |
| operand-addressability | p27 | 片上地址必须落在存储深度内 | configuration.svh | 已有 2 条(exe 级) |
| | p28 | **译码器输出的地址同样必须在范围内** | 同上 | written `isa_decode_addr{1,2}_in_range` |
| | p29 | 寄存器号合法性 | — | 角色无此承诺:`DEPTH = 1 << FIELD_WIDTH`,按构造不可越界(文件里已自陈删除过两条同义反复) |
| illegal-encoding-inertness | p30 | 未译码的九个 opcode 到达后矩阵单元必须保持停 | decoder default 臂 | 已有 `isa_undecoded_is_invalid_type` |
| | p31 | **"不理会"应当是对**所有**单元说的**——现有条目只盖了 m_op 一个字段,而"未译码指令不得动机器"显然也管向量、标量与访存通路 | 同上,换字段 | written `isa_undecoded_stalls_{vector,scalar,control}` |
| | p32 | 停机的矩阵操作不得写地址 | decoder | 已有 `isa_stall_m_means_idle` |
| execution-state-sequencing | p33 | 复位后已译码包全停 | 类定义 | written `isa_decode_reset_control_stalls`(补 c_op/h_op) |
| | p34 | 停机后不得再发射 | 类定义 | written `isa_decode_no_issue_after_break` |
| | p35 | **停机后必须停止占用**所有**链**——现有三条只盖了 instr/m_ele/v_ele,两条 scale 链是缺口 | 类定义 | written `brk_quiet_m_scl` / `brk_quiet_v_scl` |
| | p36 | 停机只能由取到的 BREAK 引起 | decoder | 已有 `isa_break_only_on_break` |
| numeric-format | p37 | 过芯片边缘的 scale 载荷应当是良构的块尺度 | **OCP MX** | **blocked-doc-missing**:`m_out_scale`/`v_out_scale` 两条链确实把 MX 尺度搬过芯片边缘,所以这一格**不是"角色无此承诺",是"承诺写不出来"**——OCP MX 文档不在 `RelatedWork/`。这是对首轮"chip 顶层无 numeric-format 是事实,不是遗漏"的**细化**,请 Leiqi 复核措辞 |
| | p38 | 过边界的元素载荷的格式约定 | IEEE 754 / OCP MX | blocked-doc-missing:同上 |
| | p39 | 标量 1+6+5 格式的特殊值排除 | IEEE 754 编码约定 | 角色无此承诺:该格式不过芯片边缘,已在 fp_sfu 边界立(首轮结论不变) |

## PLAN-1b 归因汇总

单位是“应许项”,不是 property;一个应许项可按通道或字段展开为
多条 property。coral 因绑定纠正新增 c3b,所以清单总数为 112 项
(37+36+39),不是原始 36×3 的 108。

| 去向 | coral | tiny-tpu | PLENA_full | 合计 |
|---|---:|---:|---:|---:|
| written | 12 项 / 12 properties | 5 项 / 5 properties | 13 项 / 31 properties | **30 项 / 48 properties** |
| 已有性质覆盖 | 4 | 4 | 15 | **23** |
| rejected / 角色无此承诺 | 21 | 24 | 7 | **52** |
| pending-ruling | 0 | 2 | 2 | **4** |
| blocked-doc-missing | 0 | 1 | 2 | **3** |

结果计数:coral 4→16,tiny-tpu 6→11,PLENA_full 81→112;六个 benchmark
当前共 **168** 条边界性质。`evidence_independence=true` 仍只出现在可逐条
核对 RVV 条款的 coral 新性质中;tiny-tpu 与 PLENA 的新性质均为
false。
