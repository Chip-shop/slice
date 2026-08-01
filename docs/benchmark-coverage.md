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

## PLENA_full(top = plena,82 条,11 类)——本轮不动

边界:五条 TileLink host 链 + clk/rst/system_break;译码包
`exe_stage_op`/`decode_stage_op` 以层级引用入内(plena_spec.sv 头注释)。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 20 |
| interface-handshake | 6 |
| payload-stability | 6 |
| transaction-legality | 11 |
| encoding-legality | 8 |
| build-configuration-legality | 1 |
| issue-exclusivity | 10 |
| field-dependency | 5 |
| operand-addressability | 2 |
| illegal-encoding-inertness | 2 |
| execution-state-sequencing | 11 |
| numeric-format | **理由**:芯片边界过的是 TileLink 载荷,1+6+5 标量格式在 fp_sfu 边界(已立);无带格式约定的通道以类型化形式过芯片边缘——裁定原文"chip 顶层无 numeric-format 是事实,不是遗漏" |

清点(不动):`isa_break_is_final`/`brk_sticky` 同文重复,节首注释已自陈,
待裁定(docs/PLAN.md §4.1)。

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

## coral-npu(top 边界 = decode_ari_spec,2 → 4 条)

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
| encoding-legality | 1(+待定:CLAUSES.md §4 的 30–60 条条款级战役是独立工作项,不属本轮补写) |
| build-configuration-legality | 0+1 |
| issue-exclusivity | **理由**:一进一出,无并行发射字段 |
| field-dependency | **理由**:字段间约束在此边界表现为保留编码拒收,已按 R2/R3 落账,另立即重复 |
| operand-addressability | 0+1 |
| illegal-encoding-inertness | **理由**:保留第四类 opcode(2'b11)已被 `rvv_opcode_defined` 假设排除,其惰性断言在该假设下空真,不立;funct3=OPCFG 不经此单元属路由事实而非架构惰性 |
| execution-state-sequencing | **理由**:组合单元,无执行状态 |
| numeric-format | **理由**:Zve32x 整数子集,构建内无 FP 格式(EXE_UNIT_e 无 FMA/FCVT/… 成员),无格式约定可约束 |

(另有 response-causality 1 条,12 类之外,照 TAXONOMY B 表 T-causality 记。)

## tiny-tpu(top = tpu,0 → 6 条,从零立)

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
| reset-behaviour | 4 |
| interface-handshake | **理由**:全边界无 ready;主机写与命令均 valid-only |
| payload-stability | **理由**:命令字段仅在 start 脉冲拍被采样(unified_buffer.sv:488),流每拍换数,无 hold 语义 |
| transaction-legality | **理由**:无总线协议,主机口是裸写通道 |
| encoding-legality | 1 |
| build-configuration-legality | **理由**:全设计无配置宏(netlist.sh 自陈"no configuration macros"),无配置门控编码 |
| issue-exclusivity | **理由**:vpu_data_pathway 各位是带旁路的链使能(vpu.sv:245-364),任意组合都是定义好的数据通路,无互斥可立 |
| field-dependency | **理由**:读命令字段依赖 start 是采样构造,写成条目即复述 RTL |
| operand-addressability | 1 |
| illegal-encoding-inertness | **理由+待定**:未定义 ptr_select 无 case 臂即无效果,但边界上无法排除并行活动流,$stable 式惰性断言写不干净——待定 |
| execution-state-sequencing | **理由+待定**:影子权重切换(sys_switch_in)的互锁 RTL 未自陈,写之即臆测——待定 |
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
