# spec 覆盖审计(B5,2026-08-01)

> **2026-08-02 注(类合并 17 → 9)。** 本文件以下**全部小节的类名都是合并前的
> 17 类口径**,作为该次审计的历史记录**原样保留、不改写**。现行权威是 9 类:
> R 侧 `instruction-legality` / `configuration-legality` /
> `operand-addressability` / `illegal-encoding-inertness` / `numeric-format`,
> T 侧 `interface-protocol` / `storage-discipline` / `reset-behaviour` /
> `execution-state-sequencing`。**完整 17 → 9 映射表、永不跨 R/T 边界的规则、
> subclass 约定**见 `benchmark/TAXONOMY.md` 修订 2026-08-02(三);合并后的
> 逐文件逐类计数与逐字节核对见 `docs/report.md` 第九节。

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

**2026-08-01 裁定新增第 13 格 `configuration-state-legality`**(TAXONOMY.md
修订二):运行时携带并广播的架构配置态(vill/vsew/vlmul/vl 族)与编译期的
`build-configuration-legality` 分开。本文件下面 coral 两个边界的 kind 表已按
新类分行;**只迁 `semantic_class` 注释行,性质本体一字未动**。PLENA 的
`isa_v_ele_op_available` 与 coral 的 Zve32x profile 条目留在原类。

---

## PLENA_full(top = plena,81 → 112 → 167 → 191 → 203 条,11 类)

> **2026-08-03 补记(计划 1h H2)**:再增 12 条 —— `assigned_int_op` 映射 7 条
> (encoding-legality)+ 整数类地址轴 5 条(operand-addressability)。载体是
> 三轮漏看的包外输出 `u_plena.assigned_int_op`;详见文末"计划 1h(H2)"节。

边界:五条 TileLink host 链 + clk/rst/system_break;译码包
`exe_stage_op`/`decode_stage_op` 以层级引用入内(plena_spec.sv 头注释)。

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 20+2 |
| interface-handshake | 6+3**+2**(1e T3:D 通道不可撤回补齐两条 scale 链) |
| payload-stability | 6 |
| transaction-legality | 11+6**+8**(1e T3:四条数据链的 D 响应操作码与 denied/corrupt 各 4) |
| encoding-legality | 8+6**+40**(1e T1:映射族全枚举)**+7**(1h H2:`assigned_int_op` 映射七格) |
| build-configuration-legality | 1+1 |
| issue-exclusivity | 10+4 |
| field-dependency | 5**+5**(1e T2:修饰位映射族) |
| operand-addressability | 2+2**+24**(1g T24/T25:操作数空间族)= **28** **+5**(1h H2:整数类地址轴,前置条目就位后解除)= **33** |
| illegal-encoding-inertness | 2+3 |
| execution-state-sequencing | 10+4 |
| numeric-format | **blocked-doc-missing**:`m_out_scale`/`v_out_scale` 确实把 MX 尺度搬过芯片边缘;OCP MX 文档不在 RelatedWork/,PLAN-1b 不臆测 |

清点:`brk_sticky` 已按裁定合并,82→81;PLAN-1b 在此基线上新增
31 条,全部是既有意图在缺失通道或 `decode_stage_op` 上的对仗。
**PLAN-1e(2026-08-02)再增 55 条**:映射族 40 + 修饰位映射族 5 +
D 通道族 10;既有 112 条逐字节不动(核对输出在任务书)。
**PLAN-1g(2026-08-02)再增 24 条**:操作数空间族 8 + 地址/整数操作数族 16
(T24/T25,见文末"计划 1g"节),既有 167 条逐字节不动,类数仍 11。
本轮**唯一改动的既有文字**是 `hs_instr_d` 上方那句注释里的"the three
response-bearing links"——两条 scale 链补上后它就不成立了,改成"every
link's D channel"并在原处注明改期,**property 本体零改动**(先例:
PLAN-1c C3 改 tpu_spec 文件头那一句)。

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

## coral-npu 嵌套 decode 边界(= decode_ari_spec,2 → 4 → 16 → 19 → 21 → 59 → 210 条)

**这个边界是次级诊断视图,不进芯片表**(2026-08-01 裁定 E3):coral 的芯片
表只有顶层 `RvvCore`(下一节),decode 与它是**嵌套的两个视图**,两表并排、
永不相加,规矩与 PLENA 的四刀完全一样。位置也和三个 PLENA 子模块夹具相同:
它的价值在于 RVV 条款能在这里逐字段核对(19 条里 evidence_independence=true
的密度全库最高),不在于传播。`config.mk` 写了怎么把工具指向它,跑它的人
**自己先归档产物与日志**(两者都按 BENCH 命名,后跑的覆盖先跑的);
`scripts/table.py` 只读 `config.mk` 里 TOP 对应的那份 spec,所以它不会
混进芯片表。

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
| encoding-legality | 1+1**+38**(1e T10:§19 整数清单 OPIVV 列 38 行 × `LCMD_t` 宽度字段,全枚举)**+151**(1f T10b:OPIVX 40 / OPIVI 29 / OPMVV 48 / OPMVX 34,逐列派生见本文末"计划 1f"节;CLAUSES.md §4 的全量条款战役仍是独立工作项)= **191** |
| build-configuration-legality | 1+5 **→ 裁定 E4 后拆为 2**(`coral_zve32x_no_fp_decode`、`coral_zve32x_no_sew64_decode`:本 build 编译进了什么) |
| configuration-state-legality(新类) | **4 + 裁定 E1 新增 1 = 5**(`coral_vill_rejects_arithmetic`、`coral_valid_vsew_defined`、`coral_valid_lmul_supported`、`coral_valid_lmul_supported_arch`、`coral_vl_within_build_max`:运行时 vtype/vl 状态) |
| issue-exclusivity | **理由**:一进一出,无并行发射字段 |
| field-dependency | 0+2 |
| operand-addressability | 1+2 **+ 裁定 E1 新增 1 = 4**(`coral_vadd_group_alignment_arch`) |
| illegal-encoding-inertness | 0+2+3(PLAN-1c C2 按"每列一个代表"补齐 OPIVX/OPMVV/OPMVX 三列;第四类 opcode 仍被 assume 排除,不重复立条) |
| execution-state-sequencing | **理由**:组合单元,无执行状态 |
| numeric-format | **理由**:Zve32x 整数子集,构建内无 FP 格式(EXE_UNIT_e 无 FMA/FCVT/… 成员),无格式约定可约束 |

(另有 response-causality 1 条,12 类之外,照 TAXONOMY B 表 T-causality 记。)

### 裁定 E1(2026-08-01):LMUL 两条的注记降级 + 架构版新增(19 → 21 条)

验收发现:`coral_valid_lmul_supported` 与 `coral_vadd_group_alignment` 的
选择位是 `inst[5:3]`,而 RVV 的架构字段 `vtype.vlmul` 是 `lmul_orig` =
`inst[2:0]`;`[5:3]` 是 coral 由 `vl` 反推的**有效** LMUL(`REDUCE_LMUL=1`,
`RvvFrontEnd.sv:250` 先 `lmul := lmul_orig`,`:254` 起再按 vl 下调)。裁定:

- **本体一字不动**,两条的出处**从"§3.4.2 直引"降为 design-declared**
  (`evidence_origin: design-declaration`、`evidence_locator:
  RvvFrontEnd.sv:250,254`、`evidence_independence: false`),§3.4.2/§5.2 只
  作背景引用。理由写进各自注释:化简后的 LMUL 是**这个译码器真的会照着做**
  的值,设计自陈会算它,所以条目留着有意义;但它比条款**弱**——架构
  LMUL=8 而 vl 把有效 LMUL 降到 2 时,这里只查 vd 偶数。
- **新增两条架构版**,选 `inst[2:0]`,引 §3.4.2,`evidence_independence=true`:
  `coral_valid_lmul_supported_arch`(configuration-state-legality)、
  `coral_vadd_group_alignment_arch`(operand-addressability)。后者的 vd/vs1/vs2
  低位照 C0 修正后的推导原样搬用(`vd[j]=inst[62+j]`、`vs1[j]=inst[70+j]`、
  `vs2[j]=inst[75+j]`;LMUL=2 查 [0] 位、4 查 [1:0]、8 查 [2:0]),因为对齐
  是**寄存器号**的性质,与用哪个字段选 LMUL 无关。
- 新旧两条不是重复:它们约束同一条命令的**两个不同的值**(架构配置的
  与译码器将要执行的),约束其一不蕴含其二。
- spec 文件头补上 `arch_state` 的逐位表与"要害一条"(与 `rvvcore_spec.sv`
  头注释同文),读者可以自己核 `[2:0]` 与 `[5:3]` 的位置。

## coral-npu 顶层边界(top = `RvvCore`,新立,0 → 32 → 33 → 52 条)

> **2026-08-03 补记(计划 1h H1)**:本节的应许清单 k1–k42 是 2026-08-01 那轮的
> 记录,**原样保留**。指令供给通道上新增的应许 k43–k62 与其去向、位布局派生的
> 三道自检、九条 vstart 条目"预知会被证否、同一根因"的交代,见本文件末尾的
> **"计划 1h(H1)"**节。

**为什么开这个边界(动机是实测)**:decode 边界的验收跑给出 4 full /
0 blocked / **1 个落地模块**(2026-08-01 按扩到 19 条后重跑,数字变成
19 full / 0 blocked / 仍是 **1 个**落地模块——条数变了,结论没变)——性质
全停在被包的那一个模块里,零传播。coral
因此只是 provenance 展品,不是 transport 论据。RVV 核**对 scalar core 的
接口**才是架构意图住的地方,顶层边界把它打开。decode 边界保留为嵌套子边界,
两张表并排,**永不相加**(与 PLENA 四边界同规矩)。

**边界(网表 `RvvCore` 端口族,`netlist/design.v:950`;声明见
`rtl/src/hdl/verilog/rvv/design/RvvCore.sv:15-102`)**:

- 时钟/复位:`clk`、`rstn`(**低有效**)
- scalar 侧 CSR 输入:`vstart[6:0]`、`vxrm[1:0]`、`vxsat`、`frm[2:0]`
- 指令供给(N=4 lane):`inst_valid[3:0]` + `inst_data[235:0]`
  (4×`RVVInstruction`,每 lane 59 位)+ `inst_ready[3:0]`
- 标量操作数供给:`reg_read_valid[7:0]`、`reg_read_data[255:0]`(每 lane 2 口)、
  `freg_read_data[127:0]`
- 配置类写回:`reg_write_valid[3:0]` + `reg_write_addr[19:0]` + `reg_write_data[127:0]`
- 非配置类写回:`async_rd_valid/addr[4:0]/data[31:0]` + `async_rd_ready`;
  浮点写回 `async_frd_*` 同形
- LSU 旁路(`NUM_LSU=2`):`uop_lsu_*_rvv2lsu` / `uop_lsu_*_lsu2rvv`
- 向量 CSR 回写:`vcsr_valid` + `vector_csr[29:0]` + `vcsr_ready`
- 架构状态广播:`config_state_valid` + `config_state[29:0]`
- 其余:`rvv_idle`、`queue_capacity[3:0]`、`rd_rob2rt_o[855:0]` +
  `rd_valid_rob2rt_o[3:0]`、`trap_valid_o` + `trap_data_o[58:0]`、
  `wr_vxsat_valid_o` + `wr_vxsat_o`

**位布局**(逐位从 `inc/rvv_backend.svh` 的 packed struct 推出,推导写进 spec
头注释):`RVVConfigState`(30 位,:65-80)= vill[29] / vl[28:21] /
vstart[20:14] / ma[13] / ta[12] / xrm[11:10] / xsat[9] / sew[8:6] / lmul[5:3] /
lmul_orig[2:0];`RVVInstruction`(59 位/lane,:90-95)= pc[58:27] /
opcode[26:25] / bits[24:0]=指令位 31:7,lane k 占 `inst_data[59k+58:59k]`。
**要害一条**:RVV 的 `vtype.vlmul` 是 `lmul_orig`(=`config_state[2:0]`);
`lmul`(=[5:3])是 coral 由 vl 反推的**等效** LMUL(`REDUCE_LMUL=1`,
`RvvFrontEnd.sv:254`),不是架构字段——本边界所有 vtype 条目一律用 [2:0]。

### 应许清单(三步法:1 应许 → 2 出处分级 → 3 才绑信号)

角色:**一颗 RVV v1.0 Zve32x / VLEN=128 的向量协处理器,挂在标量 RISC-V 核
旁边。** 它欠 scalar core 四件事:指令供给通道的纪律、写回/完成的纪律、
向量 CSR 架构状态的合法性、非法指令的上报。

| 格 | # | 该承诺什么 | 依据 | 去向 |
|---|---|---|---|---|
| reset-behaviour | k1 | **复位期间不得接受指令**(接受即丢指令) | 类定义 T-reset | written `rvvcore_reset_no_inst_accept`。**绑定后发现实现相抵**:`inst_ready_o` 是 `inst_valid_i` 的纯组合函数,无复位限定(RvvFrontEnd.sv:107-110)。照应许写,被证否是真实结果 |
| | k2 | 复位期间不得走配置类通路写标量寄存器堆 | 同上 | written `rvvcore_reset_no_config_writeback` |
| | k3 | 复位期间不得走非配置类通路写标量寄存器堆 | 同上 | written `rvvcore_reset_no_async_writeback` |
| | k4 | 复位期间不得上报 trap | 同上 | written `rvvcore_reset_no_trap` |
| | k5 | 复位期间不得向 LSU 发请求 | 同上 | written `rvvcore_reset_no_lsu_request` |
| | k6 | 复位期间不得回写向量 CSR | 同上 | written `rvvcore_reset_no_vcsr_update` |
| | k7 | 复位期间不得从 ROB 退休 uop | 同上 | written `rvvcore_reset_no_retire` |
| | k8 | 复位期间不得写 vxsat | 同上 | written `rvvcore_reset_no_vxsat_write` |
| | k9 | 复位后 vtype/vl 应是"单条 vsetvl 可读回再恢复"的一致状态 | RVV §3.11 | rejected-no-source:§3.11 的规范句只要求**可恢复**,其可检内容恰是 §3.4.4 的合法性(已由 k20/k21 承诺);"复位时 vill=1"是 Note(非规范),不据 Note 立条 |
| interface-handshake | k10 | 已提供的指令在被接受前不得撤回 | 类定义 T-handshake + AXI-Stream 惯例 | written `rvvcore_inst_offer_persists`(assume;取 lane 0 为代表——四 lane 是**同一发射口的复制**,不写四遍) |
| | k11 | 本核发出的向量 CSR 请求在被接受前不得撤回 | 同上 | written `rvvcore_vcsr_request_persists` |
| | k12 | 非配置写回请求在被接受前不得撤回 | 同上 | written `rvvcore_async_rd_request_persists` |
| | k13 | 两个 LSU 口的请求在被接受前不得撤回(`NUM_LSU=2` 是**两条物理通路**,不是复制) | 同上 | written `rvvcore_lsu_request_persists_0` / `_1` |
| | k14 | 向上游广播的空槽数不得超过接口能容纳的条数 | 设计声明:端口宽度自陈 `$clog2(2*N+1)`(RvvCore.sv:90),即声明取值 0–8;4 比特可表 9–15,**非同义反复** | written `rvvcore_capacity_within_interface` |
| payload-stability | k15 | 未被接受的向量 CSR 请求其载荷不得改变 | 类定义 T-payload + AXI-Stream 惯例 | written `rvvcore_vcsr_payload_stable` |
| | k16 | 未被接受的非配置写回其地址/数据不得改变 | 同上 | written `rvvcore_async_rd_payload_stable` |
| | k17 | 未被接受的 LSU 请求其向量寄存器地址/数据不得改变 | 同上 | written `rvvcore_lsu_payload_stable_0` |
| | k18 | 未被接受的指令其指令字不得改变 | 同上 | written `rvvcore_inst_payload_stable`(assume) |
| encoding-legality | k19 | **交给向量协处理器的指令必须落在标准指派给向量扩展的三个主 opcode 内** | RVV §5(LOAD-FP / STORE-FP / OP-V) | written `rvvcore_inst_major_opcode_defined`(assume,四 lane 合一条) |
| configuration-state-legality(**裁定 E4 新类**;k25/k26 是 profile 决定的,留 `build-configuration-legality`) | k20 | **vill 置位时 vtype 其余位必须为零** | RVV §3.4.4 末句 "When the vill bit is set, the other XLEN-1 bits in vtype shall be zero." | written `rvvcore_published_vill_zeroes_vtype`。**绑定后发现实现相抵**:置 vill 时只把 vl 清零(RvvFrontEnd.sv:240-242),sew/lmul_orig/ta/ma 保留被拒的值 |
| | k21 | 同一条款,落在**向量 CSR 回写通道**(真正写进架构 CSR 的那个值) | RVV §3.4.4 | written `rvvcore_vcsr_vill_zeroes_vtype`(换通道算新条,照清单约定) |
| | k22 | 广播的 vsew 不得是保留编码 1XX | RVV §3.4.1 Table 3 | written `rvvcore_published_vsew_defined` |
| | k23 | 广播的 vlmul 不得是保留编码;Zve32x(ELEN=32)下 1/8 亦保留 | RVV §3.4.2 | written `rvvcore_published_vlmul_supported` |
| | k24 | 广播的 vl 不得超过本 build 的 VLMAX 上界 128 | RVV §6.3 规则 5c + §3.4.2 | written `rvvcore_published_vl_within_vlmax` |
| | k25 | Zve32x 无 EEW=64,广播的合法状态不得携 SEW=64 | RVV §18.2 Table 19 | written `rvvcore_zve32x_no_sew64_published` |
| | k26 | **Zve32x 不实现浮点标量搬移,本核不得写标量浮点寄存器堆** | RVV §18.2 Table 19(FP32=N/FP64=N)+ §18.2 对 §16.2 的明文排除 | written `rvvcore_zve32x_no_fp_writeback` |
| field-dependency | k27 | 需要标量源操作数的指令(funct3[2]=1)被接受时,上游必须同拍给出该操作数 | RVV §10.1(funct3 编码)+ **设计内嵌断言** RvvFrontEnd.sv:449-454 | written `rvvcore_scalar_operand_supplied`(assume) |
| | k28 | 分数 LMUL 下的 SEW 上界(SEW ≤ LMUL·ELEN) | RVV §3.4.2 | rejected-no-source:该句是**支持下限**("implementations must support …"),不是合法性上限——实现多支持并不违规,故无可承诺 |
| | k29 | trap_data 只在 trap_valid 时有意义 | 类定义 | rejected-no-source:采样构造,写成条目即复述 RTL |
| operand-addressability | k30–k32 | 过边界的寄存器号必须可寻址 | RVV §4/§5.2 | **角色无此承诺**:过此边界的每个寄存器号都恰好是其寄存器堆的深度位宽(标量 5 位/32 条、向量 5 位/32 条),越界在编码上不可发生——正是 plena R3 节自陈删掉的那类同义反复 |
| issue-exclusivity | k33 | 同拍不得发两类执行操作 | 类定义 | **角色无此承诺**:边界上没有并排的执行单元字段(与 decode 边界 c19 同理)。两条写回通路的**端口冲突**另立一格,见 k34 |
| port-conflict-freedom(12 类之外,照 TAXONOMY B 表 T-portconflict 记) | k34 | **两条标量写回通路不得同拍写同一个架构寄存器** | 设计声明:端口注释自陈"配置类"/"非配置类"两条按功能互斥的通路(RvvCore.sv:43,48) | written `rvvcore_writeback_paths_disjoint` |
| execution-state-sequencing | k35 | 报 idle 时不得同拍仍在发 LSU 请求 | 类定义 T-pipeline + 端口自陈用途(RvvCore.sv:88-89) | written `rvvcore_idle_excludes_lsu_request` |
| | k36 | 报 idle 时不得同拍仍在退休 uop | 同上 | written `rvvcore_idle_excludes_retire` |
| | k37 | 报 idle 时不得同拍仍在写标量寄存器堆 | 同上 | written `rvvcore_idle_excludes_config_writeback` |
| illegal-encoding-inertness | k38 | **vill 置位时,依赖 vtype 的指令必须被上报为非法而不是执行** | RVV §3.4.4 | written `rvvcore_vill_traps_vtype_dependent`(窄化到 VADD.VV:§3.4.4 的 Note 明说 vset{i}vl{i} 与整寄存器 load/store/move **不**依赖 vtype,写宽就越过条款) |
| | k39 | 第四类 opcode(2'b11)的惰性 | — | rejected:已被 k19 的 assume 排除,断言空真(与 c30 同型) |
| transaction-legality | k40 | 总线事务字段合法性 | 类定义 T-transaction | **角色无此承诺**:此边界无总线协议——scalar 侧与 LSU 侧都是设计私有的点对点 valid/ready 通道,库里没有可引的协议包(与 PLENA 的 vendored `tl_pkg` 正相反) |
| numeric-format | k41 | 浮点/定点格式约定 | IEEE 754 | **角色无此承诺**:Zve32x 整数子集,本 build 无浮点格式过边界;"浮点写回通道必须静默"按**构建配置**立在 k26 |
| response-causality | k42 | 有输出必有输入 | 类定义 T-causality | rejected-no-source:顶层的每个响应都被命令队列与 ROB 同它的请求隔开,不编造一个延迟就写不出**有界的**因果句;该类条目留在嵌套的 decode 边界(`ari_lcmd_needs_inst`) |

| 类 | 条数/理由 |
|---|---|
| reset-behaviour | 8 |
| interface-handshake | 6 |
| payload-stability | 4**+1**(1e T15:`rvvcore_lsu_payload_stable_1`——两条物理 LSU 通路的载荷稳定只写了 0 号) |
| transaction-legality | **理由**:无总线协议过此边界(k40) |
| encoding-legality | 1**+5**(1h k43:§19 五列空格,每列一个代表,assume) |
| build-configuration-legality | **裁定 E4 后 2**(k25 无 SEW=64、k26 无 FP 写回:profile 决定的) |
| configuration-state-legality(新类) | **5**(k20/k21 vill 两通道、k22 vsew、k23 vlmul、k24 vl:运行时 vtype/vl 状态) |
| issue-exclusivity | **理由**:无并排执行单元字段(k33) |
| field-dependency | 1**+2**(1h k45/k46:vadc/vsbc 的 vm、vmv 的 vs2) |
| operand-addressability | **理由**:寄存器号位宽=寄存器堆深度,同义反复(k30–k32)。**2026-08-03(1h)部分改判**:该理由只否掉**范围**一类,没有否掉 §5.2/§5.3/§11.4 的**保留重叠与对齐**一类;原理由保留,本边界因此首开此节 **3 条**(k47–k49) |
| illegal-encoding-inertness | 1**+9**(1h k50–k58:vstart≠0 的八条规范句,九条 property) |
| execution-state-sequencing | 3 |
| numeric-format | **理由**:整数子集,无格式过边界(k41) |

(另有 port-conflict-freedom 1 条,12 类之外,照 TAXONOMY B 表 T-portconflict 记。)

归因(验收改正后):应许 42 项 → written 31 项/32 条 property(k13 出 _0/_1)、rejected-no-source 4 项(k9,k28,k29,k42)、
rejected(空真)1 项(k39)、角色无此承诺 6 项/4 行(k30–k33,k40,k41)。其中 **2 项在第 3 步绑定时发现实现
与应许相抵**(k1 复位期间仍接受指令;k20 置 vill 时不清零 vtype 其余位),
按 PLAN-1b 的规矩**照应许写**,被证否即是真实结果。

**裁定 E5(2026-08-01):这两条"预知会被证否"的性质保留,文本零改动。**
理由记在这里,以后不必再问一次:(1)**不成立也是成果**——
`rvvcore_reset_no_inst_accept` 指着 `RvvFrontEnd.sv:107-110` 的
`inst_ready_o` 无复位限定,`rvvcore_published_vill_zeroes_vtype` 指着
`RvvFrontEnd.sv:236-242` 只清 vl 不清 vtype 其余位、正对 §3.4.4 的 shall,
两条都是**可核对的、指向具体行号的、由外部标准或交付惯例支撑的**结论,
删掉它们等于把发现藏起来;(2)**spec 的三个环节已各自验对**——应许句
(遮住实现仍讲得出为什么该有)、出处(一条引 RVV §3.4.4 原文,一条引类
定义 T-reset)、绑定(信号与位段逐位核过),证否发生在第四个环节即
**证明**,不是 spec 的错。证明轮拿到反例后按"实现疑似违背标准"记
(PLAN.md §4 第 5 条已挂 vill 这一条),不回头改 spec。

**跑动实测(2026-08-01,PLAN-1c 授权的两次跑动之一)**:41760 行 /
**55 full、0 partial、41705 blocked**,55/55 round-trip;**落地模块 3 个**
(`RvvCore`、`RvvFrontEnd$RvvCore.frontend`、`rvv_backend$RvvCore.backend`),
触及 1305 个模块,产物 **1305 份 module spec**(55 equivalent、
15 design-stated、0 partial、40091 notice)。32 条**全部**落地。硬杠
(落地模块数 > 1、出现 blocked)两条都过;传播为真但浅(最深 depth=2),
限度与诊断记在 `docs/PLAN-1c-chip-boundaries.md` 的 C1 节。
**与 decode 边界的两张表并排,永不相加。**

## tiny-tpu(top = tpu,0 → 6 → 11 → 20 → 21 条,从零立)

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
| reset-behaviour | 4+2**+1**(1e T20:launch 脉冲是缓冲发给阵列的第五个宣告物) |
| interface-handshake | 0+0+3(**第三轮改判**:"无 ready"不等于"无握手承诺"——义务只是换了边。收方欠的:valid-only 口宣告即必须收下,而同 lane 上写回赢、主机字被丢弃,所以这条落回主机为 assume;发方欠的:没有 ready 时"命令被接受"唯一可观察的形式是机器开始干活,故 input/weight 两条通道各一条 assert) |
| payload-stability | 0+0+3(**第三轮改判**:命令字段确实无 hold 窗口,但这一类的另一半是"机器**还在用**的值不得在它脚下变"——阵列握着的那组权重(双缓冲两半各一条 assert)与广播给累加中的学习率(assume)) |
| transaction-legality | **理由**:无总线协议,主机口是裸写通道 |
| encoding-legality | 1+0+2(第三轮把 R1 读作"指令**或配置接口**编码":leak factor 与 inv_batch 两个 Q8.8 字段的合法区间由各自自陈的含义定死) |
| build-configuration-legality | **理由**:全设计无配置宏(netlist.sh 自陈"no configuration macros"),无配置门控编码 |
| issue-exclusivity | **理由**:vpu_data_pathway 各位是带旁路的链使能(vpu.sv:245-364),任意组合都是定义好的数据通路,无互斥可立 |
| field-dependency | **理由**:读命令字段依赖 start 是采样构造,写成条目即复述 RTL |
| operand-addressability | 1+2 |
| illegal-encoding-inertness | 0+1+1(空 weight 命令;第三轮补 input 通道的同型——那里没有 launch 脉冲,落在流本身。未定义 ptr_select 仍由已有 assume 排除)。**两条均按裁定 E2 改过,见文末「裁定 E2」节** |
| execution-state-sequencing | **绑定后改判**:七条读通道有独立计数器,“单流引擎不得重入”的角色前提不成立;影子权重互锁仍无出处 |
| numeric-format | **理由**:16 位定点(fixedpoint.sv),每个位型都是数,无特殊编码可排除;库中亦无外部定点格式文档 |

审计中查过并排除:零尺寸读命令(row+col=0)不悬死——计数器比较
`counter+1 < row+col` 恒假,流不启动(unified_buffer.sv:301),无须假设。

**第三轮(PLAN-1c C3,+9 → 20 条,4 → 6 类)**:应许清单与逐项去向在本文件
末尾的"计划 1c C3"节;新增两节(payload-stability、interface-handshake)
按 PLENA 的节注释格式带完整出处块。既有 11 条逐字节不动。spec 文件头有
一处**必须**同步的改写:原句"所以此边界不存在 payload-stability 这一类"
是按"命令字段无 hold 窗口"讲的,新节讲的是这一类的另一半,故把该句改写为
"没有**命令字段**能带这一类",事实与语气均未变,性质文本零改动。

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
| | c12 | 未分配的 funct6 不得被当作合法指令 | RVV §19 | 归 R7,见 c28/c29(原文误写 c22,2026-08-01 更正) |
| configuration-state-legality(**裁定 E4 新类**;c17/c18 是 profile 决定的,留 `build-configuration-legality`) | c13 | **vsew 的 1XX 编码是保留值**,不得作为非 vill 架构状态出现 | RVV §3.4.1 Table 3 | written `coral_valid_vsew_defined`(assume) |
| | c14 | **vlmul=3'b100 是保留编码,Zve32x 的 1/8 也低于 SEWMIN/ELEN=1/4** | RVV §3.4.2 | written `coral_valid_lmul_supported`(assume)。**裁定 E1 后**:本条选的是 `inst[5:3]` = coral 的有效 LMUL,出处降为 design-declared;架构版另立 `coral_valid_lmul_supported_arch`(选 `inst[2:0]`,引 §3.4.2,independence=true) |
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
| operand-addressability | c25 | **LMUL>1 时寄存器组必须按 LMUL 对齐**(LMUL=2 偶数、4 的倍数、8 的倍数),否则编码保留 | RVV §3.4.2、§5.2 | written `coral_vadd_group_alignment`(assert,窄化到同宽 VADD.VV)。**裁定 E1 后**:同上,本条选 `inst[5:3]`(有效 LMUL)、出处降为 design-declared;架构版另立 `coral_vadd_group_alignment_arch`(选 `inst[2:0]`) |
| | c26 | **vadc/vsbc 的 vd 不得为 v0**(v0 是进位来源) | RVV §11.4 末句 | written `coral_carry_vd_not_v0`(assert) |
| | c27 | 带掩码指令的 vd 不得与 v0 重叠(写掩码值者除外) | RVV §5.3 | 已有 `coral_masked_vadd_vd_not_v0` |
| illegal-encoding-inertness | c28 | **OPIVV 下未分配的 funct6 不得译出** | RVV §19 指令清单 | written `coral_reserved_opivv_quiet`(assert,funct6=010100) |
| | c29 | **某 funct6 未分配的 funct3 变体不得译出**(如 OPIVI 无 vsub/vmin/vmax 变体) | RVV §19 | written `coral_reserved_vsub_vi_quiet`(assert) |
| | c30 | 第四类 opcode(2'b11)的惰性 | — | rejected:已被 `rvv_opcode_defined` 假设排除,断言空真(首轮已记) |
| | c43 | **OPIVX 列的一个具体空格不得译出**——§19 整数表 110000 行只在 V 列有 vwredsumu | RVV §19(funct6=110000 行 × OPIVX 列) | written `coral_reserved_opivx_quiet`(PLAN-1c C2,"每列一个代表"先例) |
| | c44 | **OPMVV 列的一个具体空格不得译出**——001110 行只在 X 列有 vslide1up | RVV §19(001110 行 × OPMVV 列) | written `coral_reserved_opmvv_quiet` |
| | c45 | **OPMVX 列的一个具体空格不得译出**——000000 行只在 V 列有 vredsum | RVV §19(000000 行 × OPMVX 列) | written `coral_reserved_opmvx_quiet` |
| execution-state-sequencing | c31 | 冒险互锁 | 类定义 T-pipeline | rejected-no-source:组合单元,无执行状态 |
| | c32 | uop 发射顺序 | 同上 | rejected-no-source:同上 |
| | c33 | vstart 恢复后的续跑序 | RVV §3.7 | rejected-no-source:此边界看不到执行 |
| numeric-format | c34 | 浮点格式约定 | IEEE 754 | 角色无此承诺:Zve32x 整数子集,`EXE_UNIT_e` 无 FP 成员 |
| | c35 | 定点舍入模式必须是定义值 | RVV §3.8 Table 5 | rejected-no-source:**vxrm 两比特四值(rnu/rne/rdn/rod)全部有定义,无非法值可排除** |
| | c36 | 饱和标志的格式约定 | RVV §3.9 | rejected-no-source:vxsat 是单比特,同上 |

~~**请 Leiqi 裁定(不阻塞本轮)**:c13–c17 是 RVV 意义上的 **R2 运行时配置状态
合法性**,而 12 类里这一格的名字是 `build-configuration-legality`。PLENA 当初
披露的是"我们只有构建期,同名不同物";coral 这里第一次真的写到了运行时状态。
本轮**沿用旧类名 + `reference_type: R2` + 节注释披露**,没有新增类名(新增会动
12 类参照系)。若要拆成两个类名,请裁定。~~

**已裁定(2026-08-01,E4):拆。** 新立 `configuration-state-legality`(12 →
13 格,对 TAXONOMY 的 16 → 17 类),运行时那一半迁过去,编译期的留原名。
落到 c13–c17:c13(vsew)、c14(vlmul)、c15(vl)迁新类,c17(Zve32x 无
EEW=64)是 profile 决定的,**留** `build-configuration-legality`;c18
(ZVE32F 关时不译 FP)同理留。两类的一句话区别与 PLENA 侧的影响见
`benchmark/TAXONOMY.md` 修订二。

### PLAN-1c C2:decode 边界第二轮(2026-08-01,从账里捞)

**只做两件事**:复查"绑定后可能改判"的 rejected 项;按"每列一个代表"先例补
§19 保留空格,且**先立应许(c43–c45)后落笔**。pending-ruling 项一律不动,
等 Leiqi 逐条裁。

复查结论(逐条,**全部维持原判**,故无"绑定后改判"标记):

| # | 复查用到的绑定知识 | 结论 |
|---|---|---|
| c16 vstart | `vstart` = `arch_state[20:14]`,恰 7 位;VLEN=128 ⇒ 元素号上界 127 = 该字段的满量程 | 维持 rejected:全局上界是同义反复;RVV §3.7 对 `vstart ≥ vl` 定义的是**空操作**而非非法,所以也写不出"vstart < vl"这类合法性条目 |
| c19 issue-exclusivity | 输出 `lcmd` 的类型是 `LCMD_t` 单条命令(rvv_backend_decode_unit_ari.sv:22),无并排的逐单元 valid 字段 | 维持 rejected:互斥按构造成立 |
| c24 vmadc/vmsbc 的 vm | §11.4 明说两种形式都合法 | 维持 rejected:无可约束物 |
| c30 第四类 opcode | 已被 `rvv_opcode_defined`(assume)排除 | 维持 rejected:断言空真 |
| c35/c36 vxrm/vxsat | `xrm` = `arch_state[11:10]`(RVVXRM 四值全定义)、`xsat` = `[9]` 单比特 | 维持 rejected:无非法值可排除 |
| c1/c2/c3、c4/c5、c7–c9、c31–c33 | 边界形状未变(纯组合、无 ready、无执行状态) | 维持 rejected |

补写 3 条(c43–c45,全部进既有 `illegal-encoding-inertness` 节,节注释同步
扩为"每列一个代表"):`coral_reserved_opivx_quiet`(110000×OPIVX)、
`coral_reserved_opmvv_quiet`(001110×OPMVV)、`coral_reserved_opmvx_quiet`
(000000×OPMVX)。三个空格均按 §19 原表逐格核过(funct6 行 × funct3 列),
`evidence_independence=true` 照旧只因引条款而主张。

归因:复查 6 组/14 项 → 改判 0;新立应许 3 项 → written 3 条。
decode 边界 16 → 19 条,既有 16 条逐字节不变。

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
| illegal-encoding-inertness | t28 | **空命令(row 或 col 为零)不得启动一趟流**——一条不搬运任何数据的命令,不该让机器动起来 | 角色 | written `tpu_empty_weight_cmd_quiet`(assert)。**裁定 E2 改写**:观察物从 launch 脉冲改为阵列的列使能 `pe_enabled == 2'b00`,前件窄化到**空间维**为零(见文末「裁定 E2」节) |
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

---

# 计划 1c C3:tiny-tpu 第三轮应许清单(2026-08-01)

范围照 `docs/PLAN-1c-chip-boundaries.md` C3(适度补,+5~10 量级,不硬凑),
目标格子:**T-payload**、**R1(指令/配置接口编码)**、**T-handshake
尚未覆盖的通路**。方法仍是 PLAN-1b 的三步法,本清单是第 1 步的产物:
**写下这些"该承诺什么"时没有打开任何 tiny-tpu 实现文件**,依据只取
类定义(`benchmark/TAXONOMY.md`)、角色(一个脉动阵列训练加速器该是
什么样)、端口自陈的含义。第 2 步(出处分级)与第 3 步(绑定信号)的
结果回填在"去向"列,绑定后被改判的行末注明"绑定后改判"。

上游仍是无架构文档的公开教学设计:新条目的 `evidence_origin` 只会是
`rtl-inferred` 或 `design-header-constant`,`evidence_independence=false`,
照实标;断言仍经层级引用落到设计自陈的内部接口(先例:plena_spec 的
`exe_stage_op`,理由在那份文件头)。编号从 t37 接第二轮的 t1–t36。

| 格 | # | 该承诺什么 | 依据 | 去向 |
|---|---|---|---|---|
| payload-stability | t37 | **阵列正在乘的那组权重,在一趟矩阵流进行中不得改变**——脉动阵列的定义就是把 W 钉在阵列里、让 X 流过它;中途换 W,算出来的东西不是任何一个矩阵的积。唯一被定义的改变事件是主机命令的影子切换 | 角色(weight-stationary 阵列的定义)+ 设计声明(存在 `sys_switch_in` 这一专用切换端口,即自陈权重是双缓冲、切换是显式架构事件) | written `tpu_active_weight_stable_without_switch`(assert,层级引用 pe11;前件用边界端口 `sys_switch_in`,让传播真的走 tpu→systolic→pe 这条 σ 链) |
| | t37b | **双缓冲的另一半:影子寄存器只在权重流正往这一列装载时才可以动**——否则下一次切换装进阵列的,是没有人载入过的权重(绑定第 3 步才浮现的应许,理由仍不看实现也成立) | 角色(双缓冲的定义) | written `tpu_shadow_weight_stable_without_load`(assert) |
| | t38 | **广播型超参在其消费流水线还持有在飞元素时不得改变**——learning_rate / leak_factor / inv_batch 是一份值广播给所有 lane 与所有级;中途改一次,同一批元素里就有的用旧值、有的用新值 | 角色(超参是一趟的常数)。与第二轮 t8/t9 的差别:不再需要"训练步"这个交易边界,前件改成边界上可观察的"流水线里还有 valid" | written(**绑定后窄化**)`tpu_learning_rate_stable_while_updating`(assume):只有学习率真有跨拍状态——bias 梯度更新是累加,`value_updated_out` 回馈成下一次减法的操作数(gradient_descent.sv:50-64),一步被摊在多拍上;leak/inv_batch 每个元素同拍消费完,"一趟"仍无可观察边界,那两个维持第二轮 t9 的 rejected |
| | t39 | 流的载荷在 valid 期间保持不变(AXI 原型) | 类定义 T-payload | rejected-no-source:脉动喂数每拍换一个元素,hold 语义不存在(维持第二轮结论) |
| | t40 | 读命令的字段在这条命令执行期间保持不变 | 类定义 T-payload | rejected-no-source:命令只在 start 拍被采样,边界上没有"执行期间"这个窗口(spec 文件头已改写说明这一点) |
| | t41 | 已宣告给写回口的结果,在被写入之前不得被改写 | 类定义 T-payload | rejected-no-source:写回同拍即被捕获,"宣告之后"在这个设计里没有可观察的窗口 |
| encoding-legality (R1) | t42 | **主机写口的 lane 使能不得留空洞**——两个 lane 共享一个单向前进的写指针,`2'b10` 这种带洞的掩码没有定义"上半 lane 落在哪一格" | 角色 + 设计声明(共享写指针) | rejected-no-source(**绑定后改判**):写口不按 index 定位——两个 lane 依前进指针**压实**写入(unified_buffer.sv:271-279),指针只前进被宣告的个数,`2'b10` 因此有定义好的含义,"空洞"不存在 |
| | t43 | **leak factor 必须编码一个严格小于 1 的分数**——leaky ReLU 的定义就是 0<α<1;α≥1 不是"泄漏"而是放大器,那就不是这个单元 | 角色(该激活函数的定义)+ 设计声明的定点格式常量 | written `tpu_leak_factor_is_a_fraction`(assume,< 16'd256):格式常量坐实为 **Q8.8**——设计里每个 `fxp_*` 实例都不带参数覆盖,库默认 WII=8/WIF=8 全域生效(fixedpoint.sv:278-284) |
| | t44 | **inv_batch_size_times_two 必须编码 2/N(N≥1 的整数批大小)**——即非零且不大于 2.0:零 = 无穷大批(更新被抹平),大于 2 = 批比一个样本还小 | 端口自陈的含义 + 设计声明的定点格式常量 | written `tpu_inv_batch_size_in_range`(assume,非零且 ≤ 16'd512):含义是 RTL 自己写下的——`2/N as fixed-point input`(loss_child.sv:13) |
| | t45 | 学习率必须落在某个合法区间 | 角色 | rejected-no-source:任何正分数都是合法选择,角色不给区间(第 1 步即判) |
| | t46 | **"空命令不得启动一趟流"该对每条有专用 launch 脉冲的通道说**——第二轮只窄化到 weight 一条;"同一意图换通道算新条"照 PLENA p31 先例(落到 R7 节) | 角色 + 第二轮 t28 同型 | written `tpu_empty_input_cmd_quiet`(assert,R7 节):input 通道没有专用 launch 脉冲,所以"不得启动"落在流本身——任一维为零时逐 lane 窗口 `c >= i && c < row + i` 对每拍每 lane 都空,通道必须不上线(命令的寄存器第一拍才锁存,故在第二拍后检)。**裁定 E2 补守卫** `##1 !ub_rd_start_in`,与姊妹条同形(了结 D7) |
| | t47 | 转置修饰只对按二维读的通道有意义(第二轮 t22 挂 pending-ruling,本轮绑定时了结) | 角色 | rejected-no-source(**了结 t22,不需裁定**):`ub_rd_transpose` 只被 ptr_select 的 0/1 两臂读取,2–6 通道根本不看它(unified_buffer.sv:489-549)。"其余通道必须置零"是凭空发明的规矩,不是欠下的承诺 |
| interface-handshake | t48 | **valid-only 的接收方必须无条件接收:边界上宣告的一次主机写必须在当拍落进缓冲**——没有 ready 线,接收方那一侧的合同就是"我永远收得下";若这一拍可能被别的写方挤掉而静默丢弃,那这个口就不该做成 valid-only | 类定义 T-handshake + 边界事实(全边界无 ready) | written `tpu_host_write_not_dropped`(assume,与 t52 合为一条)+ **设计发现**:同一 lane 上写回赢、主机的字**被丢弃而不是被推迟**(`if (ub_wr_valid_in[i]) … else if (ub_wr_host_valid_in[i])`,unified_buffer.sv:271-279);没有 ready 就说不出"现在别发",义务只能落回主机 |
| | t49 | **命令口是脉冲口:start 不得被拉成电平**——被采样的是脉冲,拉住电平等于每拍重发一条命令,机器永远走不出第一个元素 | 设计声明(端口名 `_start_`;命令只在脉冲拍被采样,已写进 spec 文件头) | rejected-no-source(**绑定后改判**):七条通道各有独立寄存器组,"start 不得连着抬"会连坐禁掉给**不同**通道背靠背发命令,而那是设计支持的;这一格真正欠下的是"命令必须被接受",即 t50 |
| | t50 | **一条非空的读命令最终必须让被点名的通道宣告数据**——只收命令不干活的机器,在纯安全性质下永远是"对的" | 类定义(liveness;先例 plena_spec 的 `fetch_progress`) | written `tpu_input_cmd_is_accepted` + `tpu_weight_cmd_is_accepted`(assert ×2,换通道算新条)。**没有 ready 的口上,"被接受"唯一可观察的形式就是机器开始干活**;两拍窗口(第一拍锁存命令寄存器,第二拍流上线),前件带"未被后一条命令顶掉" |
| | t51 | **并行 lane 的宣告必须一致**:上 lane 不得在下 lane 不宣告的拍单独宣告——两个 lane 是一个空间向量的两行 | 角色(2 宽阵列的空间维) | rejected-no-source(**绑定后改判,是关于设计的事实**):两个 lane 被**刻意错开一拍**(逐 lane 窗口 `c >= i && c < row + i`,unified_buffer.sv:306,318),脉动波前的斜切是在 UB 里做的、不在阵列里;"并行宣告"这个前提因此不成立 |
| | t52 | **共享的写口不得被超额认购**:主机写与写回 lane 不得在同一拍都要求写同一格 | 类定义(无背压的汇合点)+ 角色 | 并入 t48 的 `tpu_host_write_not_dropped`:同一个汇合点的同一句话,分写就是近重复 |

**第三轮归因(单位=应许项)**:written 8 项 / 落为 9 条 property
(t37 / t37b / t38 / t43 / t44 / t46 / t48+t52 / t50——t50 一项落两条,
t48 与 t52 合为一条);rejected-no-source 8 项(t39/t40/t41/t42/t45/t47/
t49/t51),其中 5 项是**绑定后改判**;pending-ruling 0 项,
blocked-doc-missing 0 项。第二轮遗留的 pending-ruling t22(转置修饰)
本轮了结,**不必再请裁定**;t32(影子权重互锁)仍无出处,维持挂起。

三条落在报告里的设计事实(都不是本轮性质的前提,是绑定时查明的):

1. **主机写会被静默丢弃**:同 lane 上写回赢,主机的字既不排队也不重发
   (unified_buffer.sv:271-279)。`tpu_host_write_not_dropped` 就是替它
   补上的那根 ready 线。
2. **两个 lane 的斜切在 UB 里**,不在阵列里(见 t51)。
3. **既有条目 `tpu_empty_weight_cmd_quiet` 预计会被证否**:
   `ub_rd_col_size_valid_out <= (ub_rd_start_in && ub_ptr_select == 9'd1)`
   与尺寸无关(unified_buffer.sv:185),空 weight 命令**照样**抬那一拍
   launch 脉冲(其效果是 `pe_enabled <= 2'b00`,把阵列关掉)。既有性质
   逐字节不动是铁律,故本轮**不改它**,只把这件事记在这里,留给验收跑
   的归因表和 Leiqi 裁定(改判/保留/记为发现)。**已裁定,见下。**

## 裁定 E2(2026-08-01):tinytpu 两条修正(唯二获准改动既有性质本体的条目)

**1. `tpu_empty_weight_cmd_quiet` 改写。** 原条目观察的是 launch 脉冲
`ub_rd_col_size_valid_out`,而那个脉冲**与尺寸无关**——
`ub_rd_col_size_valid_out <= (ub_rd_start_in && ub_ptr_select == 9'd1)`
(unified_buffer.sv:185),空命令照抬。**这件事记为设计发现**(脉冲空发,
出处 unified_buffer.sv:185),不再是这条性质的预期。

改写后观察**设计真正承诺、且可证的那件事**:脉冲带着载荷
`ub_rd_col_size_out = ub_rd_transpose ? ub_rd_row_size : ub_rd_col_size`
(unified_buffer.sv:186-187)进阵列,阵列把它译成列使能——1 → `2'b01`、
2 → `2'b11`、**其余一律 `2'b00`**(systolic.sv:141-153)。所以"空权重命令
不得使能阵列"落在 `u_dut.systolic_inst.pe_enabled == 2'b00` 上,两拍后检
(缓冲第一拍寄脉冲与载荷,阵列第二拍寄使能)。

前件由"任一维为零"窄化为"**空间维**为零",与同文件的
`tpu_systolic_shape_fits` 同形、同理由:哪一维是空间维由 `ub_rd_transpose`
选,另一维是时间维,列使能根本看不见它。不窄化的话
(transpose=0、row=0、col=2)这种命令会让 `pe_enabled` 变成 `2'b11` 而假
证否——那是**时间维**为零的另一件事,不是这一条要说的。

**2. `tpu_empty_input_cmd_quiet` 补守卫**(了结 PLAN-1c 的验收记录 D7):
加 `##1 !ub_rd_start_in`,与同轮 accepted 的两条姊妹条
(`tpu_input_cmd_is_accepted` / `tpu_weight_cmd_is_accepted`)**逐字同形**,
注释引姊妹条已经写下的解释("比承诺需要的更强——只有针对**本通道**的第二条
命令才谈得上顶掉;这么选是因为它不需要任何状态就能说")。没有它,空命令
后一拍来一条非空命令会造成假证否,而那一拍上线是**那条**命令的正确行为。
被检的拍不变,仍是命令后第二拍。

**逐字节纪律**:本批只有这两条 property 本体被改,其余 214 条(含 coral 两份
spec、PLENA 四份)哈希不变;E1 只新增两条。核对输出贴在
`docs/PLAN-1d-rulings-execution.md`。

---

# 计划 1e F1:族清单(family-completeness inventory,2026-08-02)

任务书 `docs/PLAN-1e-family-completeness.md`。**这张清单是族完备的验收基准**:
每一类背后的真实联动表逐张列出——表名、成员数、全枚举还是挑代表、判据结论、
去向。判据照裁定:**族成员在实现里走不同 case 分支的全枚举;同一电路复制 N 份
的挑代表 + 一句说明**。写不出出处的格子留在表里带理由,不补齐、不凑数。

三个 benchmark 之外的三个 PLENA 夹具(systolic/mcu/fp_sfu)按 2026-08-01 的
优先级裁定不再投入,故不列族表。

## PLENA_full(top = plena)

| # | 联动表 | 成员数 | 全枚举/代表 | 判据结论 | 去向 |
|---|---|---:|---|---|---|
| T1 | **映射族**:`CUSTOM_ISA_OPCODE` → 已译码包的单元字段(operation.svh:107-176 声明的名字与分组就是表) | 53 | **全枚举** | **不是"逐操作码各有一条 case 臂"**——decoder.sv:113-148 的第一层 case 只按 opcode 把全集分进**六个类型分组臂 + 一个 default**;具体是哪个操作,由第二层(按 type 的)case 里的**三元链**逐 opcode 选出(矩阵组见 decoder.sv:263-266,其余组同理)。判据结论仍是全枚举:三元链本身就是逐操作码的逻辑,成员之间不互相蕴含,取一个代表证不出其余 | **+40 新写**;9 个未译码成员由既有 `isa_undecoded_*` 四条(负面半边)覆盖;`INVALID_OPCODE` 由既有 assume `isa_opcode_not_invalid` 排除;`V_PS_V`/`V_SHFT_V` **inapplicable-by-configuration**(MAMBA 关,实现不在这份 build 里,正面映射无从承诺,由 `isa_v_ele_op_available` 兜);`C_HADAMARD_TRANSFORM` **不写并记原因**(声明自相矛盾:前缀 `C_` 属控制类,而全设计唯一的 Hadamard 操作 `INNER_HADAMARD_TRANSFORM` 声明在 `V_ELEMENT_OP` 里;两个声明打架时按红线宁缺) |
| T2 | **修饰位映射族**:两个修饰位 × 声明里带修饰语义的操作码(`M_TMM`/`M_TMV` 的转置、`V_*_VF` 的广播) | 5 | **全枚举** | 同上,逐操作码 | **+5 新写**(既有 5 条修饰依赖说的是反方向:修饰位出现时操作必须在;这五条说正方向) |
| T3 | **TileLink D 通道族**:5 条链 × 3 项(valid 不可撤回 / 响应操作码属 TL-UL / 不得 denied+corrupt) | 15 | **全枚举** | 五条链是五个物理端口、接五个不同设备,数据位宽有**三种**分布在这五条链上(`instr_mem` = `INSTRUCTION_LENGTH`;`m_out_element`/`v_out_element` = `HBM_ELE_WIDTH`;`m_out_scale`/`v_out_scale` = `HBM_SCALE_WIDTH`),不是同一电路的复制——与已经 5/5 满的 `rst_*_a/c/e`、`no_c/no_e_*`、`pay_*_a`、`brk_quiet_*` 四族同处置 | 已有 5(`hs_{instr,m_ele,v_ele}_d`、`fetch_response_is_data`、`fetch_response_has_no_error`)→ **+10 新写** |
| T4 | 单元字段枚举上界族:6 个操作字段 × 2 级(exe/decode) | 12 | 全枚举 | 逐字段不同枚举 | ✅ 12/12 已满 |
| T5 | 独占族:7 个独占句 × 2 级 | 14 | 全枚举 | 逐单元字段 | ✅ 14/14 已满 |
| T6 | 复位/停机静默族:A/C/E×5 链、d_ready×5、brk_quiet×5 | 25 | 全枚举 | 逐链逐通道 | ✅ 25/25 已满(两条 scale 链的缺口 PLAN-1b 已补) |
| T7 | 片上地址范围族:addr_1/addr_2 × 2 级 | 4 | 全枚举 | 逐字段 | ✅ 4/4 已满 |
| T8 | 未译码惰性族:9 个未译码 opcode × 4 个字段组(m / v_ele+v_reduct / s_fp / c+h) | 4 组 | **不适用挑代表:组内 9 个 opcode 汇合在同一条 default 臂,写成一条析取** | 九个操作码走的是**同一条** `default: INVALID_TYPE`(decoder.sv:144),是一段共用逻辑,故 9 个成员写成一条的析取、按字段组分四条 | ✅ 4/4 已满(既有形状不动) |
| T9 | scalar-INT 族在包里的落位 | 7 | 全枚举 | 同 T1 | 并入 T1 的 40 条:`OP_BUNDLE` **没有 s_int_op 字段**(operation.svh:199-219),所以这七个操作码的映射承诺是"包里四个执行单元字段全停" |
| T24 | **操作数空间族**:操作码 × `OP_BUNDLE` 的浮点寄存器操作数字段(`fps1`/`fps2`/`fpd`,operation.svh:208-210) | 8 占用格 | **全枚举(声明可判定的那部分)** | 与 T1 同判据(逐操作码的三元链);占用格由**声明的操作数空间不相交**定出:`instruction_pkg` 分别声明 `INT_OPERAND_WIDTH`(=4,configuration.svh:47)与 `FP_OPERAND_WIDTH`(=3,:48)两套操作数 | **+8 新写**(7 个 `S_*_INT` + `C_BREAK`);其余各类为什么不占格,逐格理由见文末"计划 1g"节 |
| T25 | **地址/整数操作数族**:操作码 × `addr_1`/`addr_2`(operation.svh:215,216)与 `gp_reg1`/`gp_reg2`/`gp_rstride`/`gp_rd`(:211-214) | 8 + 8 占用格 | **全枚举(声明可判定的那部分)** | 同上;`S_INT` 整类**本轮没有地址格**——`S_INT_OP` 声明了四个生成地址的成员(`PASS_ADDR`/`PASS_ADDR_2`/`COMP_ADDR`/`COMP_ADDR_2`,operation.svh:78-81)而**没有任何操作码命名它们**,所以在"整数操作码落到哪个成员"被钉住之前,无法把任何整数操作码排除在"可能带地址"之外。**注意这不是"声明排除不了"**:钉住它的载体是有的——`assigned_int_op`(decoder.sv:37 `output S_INT_OP assigned_int_op`、plena.sv:54、网表 `wire [3:0] assigned_int_op` 与 `decode_stage_op` 并排,design.v:986715/986725),照 `plena_spec.sv` 既有的层级引用先例可达,七个整数操作码与 `S_INT_OP` 成员**同名对应**;那条钉住的性质**只是还没写**(它属映射族 T1 的对象,T9/1e/1g 三轮都只盯 `OP_BUNDLE` 而漏看)。余矿一格见文末"计划 1g"节 | **+16 新写**(7 个 `S_*_FP` 算术 + `C_BREAK`,各两格);逐格理由见文末"计划 1g"节 |

**T1 清点的两处声明侧发现**(不是性质,是查表时查明的事实,记在这里):
`S_FP_OP::MV_FP`(4'hC)与 `M_OP::MM_PS`(4'h9)**被声明为操作,却没有任何
`CUSTOM_ISA_OPCODE` 成员命名它们**——与 `C_SET_V_MASK_REG` 那格(声明了编码
没有实现)方向相反:这里是声明了操作没有编码。两者都不写性质。

## coral-npu decode 边界(= decode_ari_spec,次级视图)

| # | 联动表 | 成员数 | 全枚举/代表 | 判据结论 | 去向 |
|---|---|---:|---|---|---|
| T10 | **映射族**:RVV §19 整数清单 OPIVV 列的非空格 × `LCMD_t` 声明的宽度字段(`eew_vd`/`eew_vs2`/`eew_vs1`) | 38 行 | **全枚举** | 逐 funct6 在译码器里走各自的 case 臂 | **+38 新写**;每条一个 §19 行号(funct6)与决定宽度的条款号,`evidence_independence=true` |
| T11 | §19 空格族(保留编码惰性) | 5 列约 150 个空格 | **挑代表:5 个代表覆盖 5 列** | 一列里的空格由同一段"没有臂就落 default"的逻辑处理;每列取一个具体空格,理由已写在 spec 的节注释里 | ✅ 5 条已写(每列一条,PLAN-1c C2);**不是 5/5 的"满",是 150 格里挑了 5 个代表** |
| T12 | 运行时配置态族:vill / vsew / vlmul(有效+架构两版) / vl | 5 | 全枚举 | 逐字段 | ✅ 5/5 已满 |
| T13 | Zve32x profile 族:无 FP 译码 / 无 SEW=64 | 2 | 全枚举 | 逐 profile 条款 | ✅ 2/2 已满 |
| T14 | 保留 vm/vs2/vd 组合族(vadc/vsbc/vmv/掩码 vd 重叠/LMUL 对齐) | 6 | 挑代表(窄写到具体指令族) | 条款自带例外(compares 写掩码值者豁免),写宽即越过条款——理由已在文件里 | ✅ 已满,不扩 |

**OPIVX/OPIVI/OPMVV/OPMVX 四列的映射族**:成员数与 OPIVV 列同量级(共约 150
格),本轮**不动**并记原因——列与列之间的差别是**源操作数形态**(vs1 是向量 /
标量 / 立即数),`eew_vs1` 的取值因此逐列不同,而 §19 只给助记符不给宽度,逐列
的宽度出处要回到 §11/§12 各自的正文句;这是一张**独立的表**,不是本轮这张表的
剩余格子。列出在此以免它被当成"漏了"。

> **2026-08-02 补记(计划 1f)**:上面这张"独立的表"已经做完,实测 **153 格**
> (不是"约 150"),written 151 / 留在清单里不写 2。逐列占用行清单、逐格去向与
> 不写的两格的理由,见本文件末尾的**"计划 1f:coral 另外四列"**节。上面这段
> 保留原文不改,因为它写的判断(四列是另一张表、宽度出处必须回条款正文)正是
> 1f 必须遵守的那条,做完之后它依然成立。

## coral-npu 顶层(top = `RvvCore`)

| # | 联动表 | 成员数 | 全枚举/代表 | 判据结论 | 去向 |
|---|---|---:|---|---|---|
| T15 | LSU 两口族 × 3 项(不可撤回 / 载荷稳定 / 复位静默) | 6 | **全枚举** | `NUM_LSU=2` 是**两条物理通路**不是复制——文件自己已经这么写并据此写了两条不可撤回 | 载荷稳定只写了 `_0`,**+1 新写** `rvvcore_lsu_payload_stable_1`;复位静默一条覆盖两位 ✅ |
| T16 | 指令供给 4 lane 族 | 4 | **挑代表** | 四 lane 是同一发射口的 N=4 复制,理由已写在 spec 里 | ✅ 已满(lane 0 代表) |
| T17 | 运行时配置态族 × 两条广播通道(config_state / vector_csr) | 5+1 | 全枚举 | 逐字段;vill 一条按通道各写一条 | ✅ 已满 |
| T18 | idle 排除族(LSU / retire / 配置写回) | 3 | 全枚举 | 逐通道 | ✅ 3/3 已满 |

## tiny-tpu(top = `tpu`)

| # | 联动表 | 成员数 | 全枚举/代表 | 判据结论 | 去向 |
|---|---|---:|---|---|---|
| T19 | **7 条读通道族** × (空命令惰性 / 命令必须被接受) | 7 | **全枚举(能观察的部分)** | 七条通道在 `ub_ptr_select` 的 case 里各有一臂(unified_buffer.sv:489-549),不是复制 | 2/7 已写(input、weight);**其余五条不写并记原因**:bias/Y/H 三条在缓冲的接口上**只有 data 没有 valid**(unified_buffer.sv:43-52),grad_bias/grad_weight 两条根本没有读侧输出端口(它们喂内部的 gradient_descent),"命令被接受"在边界上**没有可观察形式**——不是漏写,是这三/两格没有观察物 |
| T20 | 复位静默族:输入流 / 权重流 / VPU 写回 / 阵列结果 / **launch 脉冲** | 5 | 全枚举 | 逐接口,各自的复位臂 | 4/5 已写 → **+1 新写**(`ub_rd_col_size_valid_out` 是缓冲发给阵列的第五个宣告物,复位臂 unified_buffer.sv:181-185) |
| T21 | 2×2 阵列的权重双缓冲族(4 个 PE × 2 个半边) | 8 | **挑代表** | 四个 PE 是**同一个 `pe` 模块实例化四份**,同一电路复制 → 取 pe11 一个代表 | ✅ 已满(两条,active/shadow 各一) |
| T22 | 超参族(learning_rate / leak_factor / inv_batch) | 3 | 全枚举 | 逐端口各自的含义 | ✅ 已满:2 written + learning_rate 无区间的理由已在案 |
| T23 | 主机写 2 lane 族 | 2 | 一条覆盖两位 | 两 lane 是空间维的复制,一条按位与写完 | ✅ 已满 |

## 实测回填(执行后,2026-08-02)

| 文件 | 执行前 | 新增 | 执行后 | 类数 |
|---|---:|---:|---:|---:|
| `PLENA_full/spec/plena_spec.sv` | 112 | **+55**(T1 40 / T2 5 / T3 10) | **167** | 11(不变) |
| `coral-npu/spec/decode_ari_spec.sv` | 21 | **+38**(T10) | **59** | 7(不变) |
| `coral-npu/spec/rvvcore_spec.sv` | 32 | **+1**(T15) | **33** | 10(不变) |
| `tiny-tpu/spec/tpu_spec.sv` | 20 | **+1**(T20) | **21** | 6(不变) |
| 全库(含 3 个夹具与 ext 批) | 218 | +95 | **313** | — |

**归因(单位=族的格子)**:written 95 格;
**inapplicable-by-configuration 2 格**(T1 的 `V_PS_V`/`V_SHFT_V`);
**声明自相矛盾、不写 1 格**(T1 的 `C_HADAMARD_TRANSFORM`);
**边界上无观察物、不写 5 格**(T19 的 bias/Y/H/grad_bias/grad_weight 五条读通道);
**另立一张表、本轮不动**(coral decode 的 OPIVX/OPIVI/OPMVV/OPMVX 四列,理由已写进
spec 的族注释与上表);既有 218 条逐字节不动,零重复 body,每条都能读出
`semantic_class`(用 `scripts/table.py` 的 `kinds()` 静态复核过,未跑任何 transport)。

**没有跑动**:语法与落地数归收口批次的验收跑,本计划按授权不 transport、不 make。

## 计划 1f:coral 另外四列(OPIVX / OPIVI / OPMVV / OPMVX)的逐列派生与去向

**派生方法(验收可独立重做)**:`pdftotext -layout` 抽 `Papers/MyPapers/2027_ASPLOS/RelatedWork/riscv-v-spec-1.0.pdf` 的 §19 整数清单,按页块内 funct6 三簇列位切块,逐行读 V/X/I 标记。**自检**:同一支脚本对 OPIVV 列给出的占用行是 **38 行且与 1e 已写的 38 条逐格相同**——脚本先在已知答案上对过表,再用于四个新列。四列占用格合计 **153**(不是任务书里估的“约 150”)。

**逐列宽度规则(为什么四列不是同一张表)**:§5 决定第二源操作数的形态,形态决定条款能定住什么。OPIVX/OPMVX 的 vs1 字段是 `rs1`(标量,值经 `inst[61:30]` 到达边界),OPIVI 的是 5 位立即数——§5.2 只给**向量**操作数分配 EEW,§11/§12/§14/§15/§16 也没有任何一句给标量或立即数定宽度,故这三列**一律不写 `eew_vs1`**(`LCMD_t` 声明了该字段也提供 `EEW_NONE`,但那是**设计**对一个标准没问过的问题的回答,按方向铁律“无外部出处则不写”)。只有 OPMVV 的 vs1 是向量寄存器,该列逐条写满三个字段。

### OPIVX 列(funct3 = 3'b100,§10.1 Table 15):占用 40 格,written 40,留清单不写 0

| §19 行(funct6) | 助记符 | 定宽度的条款 | 写进 lcmd 的字段 | 标签 |
|---|---|---|---|---|
| `000000` | vadd | §11.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vadd_vx` |
| `000010` | vsub | §11.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsub_vx` |
| `000011` | vrsub | §11.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vrsub_vx` |
| `000100` | vminu | §11.9; §5.2 | vd=SEW / vs2=SEW | `coral_map_vminu_vx` |
| `000101` | vmin | §11.9; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmin_vx` |
| `000110` | vmaxu | §11.9; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmaxu_vx` |
| `000111` | vmax | §11.9; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmax_vx` |
| `001001` | vand | §11.5; §5.2 | vd=SEW / vs2=SEW | `coral_map_vand_vx` |
| `001010` | vor | §11.5; §5.2 | vd=SEW / vs2=SEW | `coral_map_vor_vx` |
| `001011` | vxor | §11.5; §5.2 | vd=SEW / vs2=SEW | `coral_map_vxor_vx` |
| `001100` | vrgather | §16.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vrgather_vx` |
| `001110` | vslideup | §16.3.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vslideup_vx` |
| `001111` | vslidedown | §16.3.2; §5.2 | vd=SEW / vs2=SEW | `coral_map_vslidedown_vx` |
| `010000` | vadc | §11.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vadc_vx` |
| `010001` | vmadc | §11.4; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmadc_vx` |
| `010010` | vsbc | §11.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsbc_vx` |
| `010011` | vmsbc | §11.4; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsbc_vx` |
| `010111` | vmerge/vmv | §11.15; §11.16; §5.2 | vd=SEW | `coral_map_vmerge_vmv_vx` |
| `011000` | vmseq | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmseq_vx` |
| `011001` | vmsne | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsne_vx` |
| `011010` | vmsltu | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsltu_vx` |
| `011011` | vmslt | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmslt_vx` |
| `011100` | vmsleu | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsleu_vx` |
| `011101` | vmsle | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsle_vx` |
| `011110` | vmsgtu | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsgtu_vx` |
| `011111` | vmsgt | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsgt_vx` |
| `100000` | vsaddu | §12.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsaddu_vx` |
| `100001` | vsadd | §12.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsadd_vx` |
| `100010` | vssubu | §12.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vssubu_vx` |
| `100011` | vssub | §12.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vssub_vx` |
| `100101` | vsll | §11.6; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsll_vx` |
| `100111` | vsmul | §12.3; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsmul_vx` |
| `101000` | vsrl | §11.6; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsrl_vx` |
| `101001` | vsra | §11.6; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsra_vx` |
| `101010` | vssrl | §12.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vssrl_vx` |
| `101011` | vssra | §12.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vssra_vx` |
| `101100` | vnsrl | §11.7; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnsrl_vx` |
| `101101` | vnsra | §11.7; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnsra_vx` |
| `101110` | vnclipu | §12.5; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnclipu_vx` |
| `101111` | vnclip | §12.5; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnclip_vx` |

### OPIVI 列(funct3 = 3'b011,§10.1 Table 15):占用 29 格,written 29,留清单不写 0

| §19 行(funct6) | 助记符 | 定宽度的条款 | 写进 lcmd 的字段 | 标签 |
|---|---|---|---|---|
| `000000` | vadd | §11.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vadd_vi` |
| `000011` | vrsub | §11.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vrsub_vi` |
| `001001` | vand | §11.5; §5.2 | vd=SEW / vs2=SEW | `coral_map_vand_vi` |
| `001010` | vor | §11.5; §5.2 | vd=SEW / vs2=SEW | `coral_map_vor_vi` |
| `001011` | vxor | §11.5; §5.2 | vd=SEW / vs2=SEW | `coral_map_vxor_vi` |
| `001100` | vrgather | §16.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vrgather_vi` |
| `001110` | vslideup | §16.3.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vslideup_vi` |
| `001111` | vslidedown | §16.3.2; §5.2 | vd=SEW / vs2=SEW | `coral_map_vslidedown_vi` |
| `010000` | vadc | §11.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vadc_vi` |
| `010001` | vmadc | §11.4; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmadc_vi` |
| `010111` | vmerge/vmv | §11.15; §11.16; §5.2 | vd=SEW | `coral_map_vmerge_vmv_vi` |
| `011000` | vmseq | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmseq_vi` |
| `011001` | vmsne | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsne_vi` |
| `011100` | vmsleu | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsleu_vi` |
| `011101` | vmsle | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsle_vi` |
| `011110` | vmsgtu | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsgtu_vi` |
| `011111` | vmsgt | §11.8; §5.2 | vd=EEW1 / vs2=SEW | `coral_map_vmsgt_vi` |
| `100000` | vsaddu | §12.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsaddu_vi` |
| `100001` | vsadd | §12.1; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsadd_vi` |
| `100101` | vsll | §11.6; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsll_vi` |
| `100111` | vmv<nr>r | §16.6 | vd=SEW / vs2=SEW | `coral_map_vmvnrr_vi` |
| `101000` | vsrl | §11.6; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsrl_vi` |
| `101001` | vsra | §11.6; §5.2 | vd=SEW / vs2=SEW | `coral_map_vsra_vi` |
| `101010` | vssrl | §12.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vssrl_vi` |
| `101011` | vssra | §12.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vssra_vi` |
| `101100` | vnsrl | §11.7; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnsrl_vi` |
| `101101` | vnsra | §11.7; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnsra_vi` |
| `101110` | vnclipu | §12.5; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnclipu_vi` |
| `101111` | vnclip | §12.5; §5.2 | vd=SEW / vs2=2*SEW | `coral_map_vnclip_vi` |

### OPMVV 列(funct3 = 3'b010,§10.1 Table 15):占用 50 格,written 48,留清单不写 2

| §19 行(funct6) | 助记符 | 定宽度的条款 | 写进 lcmd 的字段 | 标签 |
|---|---|---|---|---|
| `000000` | vredsum | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredsum_mvv` |
| `000001` | vredand | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredand_mvv` |
| `000010` | vredor | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredor_mvv` |
| `000011` | vredxor | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredxor_mvv` |
| `000100` | vredminu | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredminu_mvv` |
| `000101` | vredmin | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredmin_mvv` |
| `000110` | vredmaxu | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredmaxu_mvv` |
| `000111` | vredmax | §14.1; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vredmax_mvv` |
| `001000` | vaaddu | §12.2; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vaaddu_mvv` |
| `001001` | vaadd | §12.2; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vaadd_mvv` |
| `001010` | vasubu | §12.2; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vasubu_mvv` |
| `001011` | vasub | §12.2; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vasub_mvv` |
| `010000` | VWXUNARY0 | — | — | **不写**:§19 Table 21 三个成员(vmv.x.s / vcpop.m / vfirst.m)都写标量 x 寄存器,`eew_vd` 无条款可依;vs2 的宽度三者不一致(§16.1 是 SEW,§15.2/§15.3 是掩码即 EEW=1)。整格没有共同字段,按“不许照列内其他行类推”留在清单 |
| `010010` | VXUNARY0 | §11.3; §5.2 | vd=SEW | `coral_map_vxunary0_mvv` |
| `010100` | VMUNARY0 | — | — | **不写**:§19 Table 27 五个成员,vd 与 vs2 **两个字段都打架**——vmsbf/vmsof/vmsif(§15.4-§15.6)vd/vs2 皆掩码,viota.m(§15.8)vs2 掩码而 vd 是 SEW,vid.v(§15.9)vd 是 SEW 且**根本没有 vs2 操作数**(该字段必须为 v0 否则编码保留)。整格无共同字段,留在清单 |
| `010111` | vcompress | §16.5; §5.2 | vd=SEW / vs2=SEW / vs1=EEW1 | `coral_map_vcompress_mvv` |
| `011000` | vmandnot | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmandnot_mvv` |
| `011001` | vmand | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmand_mvv` |
| `011010` | vmor | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmor_mvv` |
| `011011` | vmxor | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmxor_mvv` |
| `011100` | vmornot | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmornot_mvv` |
| `011101` | vmnand | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmnand_mvv` |
| `011110` | vmnor | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmnor_mvv` |
| `011111` | vmxnor | §15.1; §5.2 | vd=EEW1 / vs2=EEW1 / vs1=EEW1 | `coral_map_vmxnor_mvv` |
| `100000` | vdivu | §11.11; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vdivu_mvv` |
| `100001` | vdiv | §11.11; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vdiv_mvv` |
| `100010` | vremu | §11.11; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vremu_mvv` |
| `100011` | vrem | §11.11; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vrem_mvv` |
| `100100` | vmulhu | §11.10; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vmulhu_mvv` |
| `100101` | vmul | §11.10; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vmul_mvv` |
| `100110` | vmulhsu | §11.10; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vmulhsu_mvv` |
| `100111` | vmulh | §11.10; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vmulh_mvv` |
| `101001` | vmadd | §11.13; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vmadd_mvv` |
| `101011` | vnmsub | §11.13; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vnmsub_mvv` |
| `101101` | vmacc | §11.13; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vmacc_mvv` |
| `101111` | vnmsac | §11.13; §5.2 | vd=SEW / vs2=SEW / vs1=SEW | `coral_map_vnmsac_mvv` |
| `110000` | vwaddu | §11.2; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwaddu_mvv` |
| `110001` | vwadd | §11.2; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwadd_mvv` |
| `110010` | vwsubu | §11.2; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwsubu_mvv` |
| `110011` | vwsub | §11.2; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwsub_mvv` |
| `110100` | vwaddu.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW / vs1=SEW | `coral_map_vwaddu_w_mvv` |
| `110101` | vwadd.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW / vs1=SEW | `coral_map_vwadd_w_mvv` |
| `110110` | vwsubu.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW / vs1=SEW | `coral_map_vwsubu_w_mvv` |
| `110111` | vwsub.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW / vs1=SEW | `coral_map_vwsub_w_mvv` |
| `111000` | vwmulu | §11.12; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwmulu_mvv` |
| `111010` | vwmulsu | §11.12; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwmulsu_mvv` |
| `111011` | vwmul | §11.12; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwmul_mvv` |
| `111100` | vwmaccu | §11.14; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwmaccu_mvv` |
| `111101` | vwmacc | §11.14; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwmacc_mvv` |
| `111111` | vwmaccsu | §11.14; §5.2 | vd=2*SEW / vs2=SEW / vs1=SEW | `coral_map_vwmaccsu_mvv` |

### OPMVX 列(funct3 = 3'b110,§10.1 Table 15):占用 34 格,written 34,留清单不写 0

| §19 行(funct6) | 助记符 | 定宽度的条款 | 写进 lcmd 的字段 | 标签 |
|---|---|---|---|---|
| `001000` | vaaddu | §12.2; §5.2 | vd=SEW / vs2=SEW | `coral_map_vaaddu_mvx` |
| `001001` | vaadd | §12.2; §5.2 | vd=SEW / vs2=SEW | `coral_map_vaadd_mvx` |
| `001010` | vasubu | §12.2; §5.2 | vd=SEW / vs2=SEW | `coral_map_vasubu_mvx` |
| `001011` | vasub | §12.2; §5.2 | vd=SEW / vs2=SEW | `coral_map_vasub_mvx` |
| `001110` | vslide1up | §16.3.3; §5.2 | vd=SEW / vs2=SEW | `coral_map_vslide1up_mvx` |
| `001111` | vslide1down | §16.3.4; §5.2 | vd=SEW / vs2=SEW | `coral_map_vslide1down_mvx` |
| `010000` | VRXUNARY0 | §16.1; §5.2 | vd=SEW | `coral_map_vmv_s_x_mvx` |
| `100000` | vdivu | §11.11; §5.2 | vd=SEW / vs2=SEW | `coral_map_vdivu_mvx` |
| `100001` | vdiv | §11.11; §5.2 | vd=SEW / vs2=SEW | `coral_map_vdiv_mvx` |
| `100010` | vremu | §11.11; §5.2 | vd=SEW / vs2=SEW | `coral_map_vremu_mvx` |
| `100011` | vrem | §11.11; §5.2 | vd=SEW / vs2=SEW | `coral_map_vrem_mvx` |
| `100100` | vmulhu | §11.10; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmulhu_mvx` |
| `100101` | vmul | §11.10; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmul_mvx` |
| `100110` | vmulhsu | §11.10; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmulhsu_mvx` |
| `100111` | vmulh | §11.10; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmulh_mvx` |
| `101001` | vmadd | §11.13; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmadd_mvx` |
| `101011` | vnmsub | §11.13; §5.2 | vd=SEW / vs2=SEW | `coral_map_vnmsub_mvx` |
| `101101` | vmacc | §11.13; §5.2 | vd=SEW / vs2=SEW | `coral_map_vmacc_mvx` |
| `101111` | vnmsac | §11.13; §5.2 | vd=SEW / vs2=SEW | `coral_map_vnmsac_mvx` |
| `110000` | vwaddu | §11.2; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwaddu_mvx` |
| `110001` | vwadd | §11.2; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwadd_mvx` |
| `110010` | vwsubu | §11.2; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwsubu_mvx` |
| `110011` | vwsub | §11.2; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwsub_mvx` |
| `110100` | vwaddu.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW | `coral_map_vwaddu_w_mvx` |
| `110101` | vwadd.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW | `coral_map_vwadd_w_mvx` |
| `110110` | vwsubu.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW | `coral_map_vwsubu_w_mvx` |
| `110111` | vwsub.w | §11.2; §5.2 | vd=2*SEW / vs2=2*SEW | `coral_map_vwsub_w_mvx` |
| `111000` | vwmulu | §11.12; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmulu_mvx` |
| `111010` | vwmulsu | §11.12; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmulsu_mvx` |
| `111011` | vwmul | §11.12; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmul_mvx` |
| `111100` | vwmaccu | §11.14; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmaccu_mvx` |
| `111101` | vwmacc | §11.14; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmacc_mvx` |
| `111110` | vwmaccus | §11.14; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmaccus_mvx` |
| `111111` | vwmaccsu | §11.14; §5.2 | vd=2*SEW / vs2=SEW | `coral_map_vwmaccsu_mvx` |
### 归因与对账(计划 1f)

| 列 | funct3 | 占用格 | written | 留清单不写 | inapplicable-by-configuration |
|---|---|---:|---:|---:|---:|
| OPIVX | `3'b100` | 40 | 40 | 0 | 0 |
| OPIVI | `3'b011` | 29 | 29 | 0 | 0 |
| OPMVV | `3'b010` | 50 | 48 | **2** | 0 |
| OPMVX | `3'b110` | 34 | 34 | 0 | 0 |
| **合计** | | **153** | **151** | **2** | **0** |

**为什么 inapplicable-by-configuration 是 0 格**:CLAUSES.md §2 逐句引了 §18.2——
Zve32x 强制**全部** §11 整数、§12 定点、§14.1/§14.2 整数归约、§15 掩码、
§16∖§16.2 置换。这四列的每一格都落在这些章里,没有一格是被 profile 划走的
(被划走的是 §13、§14.3/§14.4、§16.2 与 EEW=64,它们全在 OPFVV/OPFVF 两列,
已由既有的 `coral_zve32x_no_fp_decode` 一条覆盖)。所以本轮**没有** inapplicable
去向可记——这是查过条款得出的 0,不是没查。

**近重复**:同 funct6 不同列 = 不同指令 = 另立一条(最典型的是 funct6 `100111`:
V/X 列是 vsmul(§12.3),I 列是 vmv<nr>r.v(§16.6),两条不同条款、两套不同宽度
规则);同列同 funct6 全库零出现(逐条读 funct3/funct6 常量核过)。标签按列加
后缀 `_vx`/`_vi`/`_mvv`/`_mvx`,无后缀的 `coral_map_*` 是 1e 的 OPIVV 列。
静态复核:`decode_ari_spec.sv` **properties=210 / duplicate-bodies=0 /
labels-unique=true**,210 条全部能读出 `semantic_class`(`scripts/table.py` 的
`kinds()`),括号逐条与全文件均配平。

**与既有保留格族的交叉自检**(顺手做的,五条全对):本轮派生出的占用集合说
`010100 × OPIVV`、`000010 × OPIVI`、`110000 × OPIVX`、`001110 × OPMVV`、
`000000 × OPMVX` 五格**都是空的**,与 PLAN-1c C2 写的五条
`coral_reserved_*_quiet` 逐格吻合;`coral_carry_requires_mask` /
`coral_move_requires_v0_vs2` 里列的 funct3 组合也与派生表一致。

**一处如实写下的风险面**:加宽族要求 `eew_vd` = 2*SEW,SEW=32 时即 EEW=64,
而 Zve32x 没有这个宽度(§18.2 Table 19)。这些条目都条件在 `lcmd_valid` 上,
只说“被接受的命令必须携带什么宽度”,不说“该不该被接受”——后者是另一类
(legality)的事,本轮不越界去写。若证明轮把其中某条变成反例,按 E5 记为发现,
不回头放宽本文。

| 文件 | 执行前 | 新增 | 执行后 | 类数 |
|---|---:|---:|---:|---:|
| `coral-npu/spec/decode_ari_spec.sv` | 59 | **+151** | **210** | 7(不变) |
| 全库(含 3 个夹具与 ext 批) | 313 | +151 | **464** | — |

**既有 313 条逐字节核对**(开工前 dump / 交货后 check,同一支提取脚本):

```text
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=167 current=167 preserved=167
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=59 current=210 preserved=59 added=151
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=33 current=33 preserved=33
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=21 current=21 preserved=21
TOTAL baseline=313 current=464 preserved=313
```

无 `changed`、无 `LOST`:既有 313 条 property 本体逐字节未动。**本轮零跑动**:
没有 transport、没有 elaborate、没有 make;只有 `pdftotext` 抽标准正文与两支
只读的静态核对脚本。

---

# 计划 1g:PLENA 组合表第二轮(精度轴 + 地址轴,2026-08-02)

任务书 `docs/PLAN-1g-plena-combinations.md`。只这两轴,凭声明写,写不满不凑。
**本轮零跑动**:没有 transport、没有 elaborate、没有 make;只读了四个声明文件
(`precision.svh` 两份、`operation.svh`、`configuration.svh`)与既有 spec,
外加一支只读的提取核对脚本。**没有打开 `decoder.sv`**——本轮的两条轴按任务书
明令都不得从译码器行为里读出来。

## 第一步的结论:声明里没有精度枚举,而 `fps*`/`fpd` 不是精度字段

任务书要求"第一步先查清声明里到底有没有精度枚举"。查了,**没有**:

- `rtl/src/src/definitions/precision.svh` 全文 **53 行、32 个 `localparam`、
  0 个 `enum`**。它声明的全是**位宽常量**(`V_FP_EXP_WIDTH=6`、
  `S_FP_MANT_WIDTH=5`、`ROUND_FP_MANT_WIDTH=3`、`INT_DATA_WIDTH=32` …),
  没有任何"精度码"的编码值可供指令字段携带。formal 流用的镜像
  `rtl/src/include/precision.svh` 同样(两份只差注释与空白)。
- `operation.svh` 里也没有精度枚举:全文九个枚举是 `M_OP`、`V_ELEMENT_OP`、
  `V_REDUCT_OP`、`S_FP_OP`、`S_INT_OP`、`C_OP`、`H_OP`、`CUSTOM_ISA_OPCODE`
  与 `CUSTOM_ISA_TYPE`,没有一个是精度。
- 更要紧的一条:**`fps1`/`fps2`/`fpd` 不是精度字段**。它们声明在
  `instruction_pkg::FP_OPERAND_WIDTH`(=3,configuration.svh:48)上
  (operation.svh:208-210),与 `gp_reg1`/`gp_reg2`/`gp_rstride`/`gp_rd`
  声明在 `INT_OPERAND_WIDTH`(=4,configuration.svh:47)上
  (operation.svh:211-214)**严格对称**——它们是**浮点寄存器操作数选择子**
  (fp source 1 / fp source 2 / fp destination),不是精度码。

既有语料自己早就这么读:`isa_no_dest_when_stalled` 把 `fpd` 与 `gp_rd` 并列
当"目的寄存器"(plena_spec.sv:1474-1481,注释原文 "A destination is named
only by an operation that produces a result");operand-addressability 节的
节注释直接引了 `regfile_2p1w #(.DEPTH(1 << FP_OPERAND_WIDTH))`
(plena_spec.sv:1243),并据此判定寄存器号合法性按构造成立、删掉了两条同义反复。

**去向**:任务书轴 1 的字面命题("浮点类操作携带的精度码必须落在声明的精度
枚举内;非浮点类操作的精度字段必须为零")= **rejected-no-declaration**。
而且不是"声明没说清楚"那种拒绝,是**被断言的对象在这份设计里不存在**:没有
精度枚举,也没有精度字段。这是本轮最该交代清楚的一条。轴 1 因此改按声明真正
支撑的那一半走——**操作码 × 浮点寄存器操作数字段**(T24),命题从"精度码合法"
变成"整数类指令不得命名浮点寄存器",出处从"精度枚举"换成"两套互不相交的
操作数空间声明"。

## OP_BUNDLE 位表(逐成员宽度累加,共 114 位)

`OP_BUNDLE` 上游声明在 `rtl/src/src/definitions/operation.svh:199-219`,是
**unpacked** 的 `typedef struct`;**packed** 的那份是 formal 侧的镜像
`rtl/src/include/operation.svh:201-221`(`typedef struct packed`),其文件头
自陈"struct layouts stay bit-compatible with the upstream unpacked form"
(include/operation.svh:5-9),故位段按 packed 那一份算;下表"声明行"列引的仍是
**上游**行号(镜像整体后移 2 行)。MSB 在前。位段是逐成员
宽度累加算出来的,**两端都能对上既有性质**(下表"既有引用"列):19 个成员里
有 14 个的位段被既有条目直接用过,剩下 5 个(`fps1`/`fps2`/`gp_reg1`/
`gp_reg2`/`gp_rstride`)夹在被证实的邻居之间——`v_broadcast_en[91]` 在
`fps1` 之上、`fpd[84:82]` 在 `fps2` 之下、`gp_rd[69:66]` 在 `gp_rstride`
之下,连续段两头都被钉住,所以推出来的位段不是孤证。

| 成员 | 声明行 | 宽度 | 位段 | 既有引用 |
|---|---|---:|---|---|
| `m_op` | :200 | 4 | `[113:110]` | `isa_matrix_alone` 等 |
| `v_ele_op` | :201 | 4 | `[109:106]` | `isa_vector_ele_alone` 等 |
| `v_reduct_op` | :202 | 3 | `[105:103]` | `isa_vector_red_alone` 等 |
| `s_fp_op` | :203 | 4 | `[102:99]` | `isa_scalar_alone` 等 |
| `c_op` | :204 | 3 | `[98:96]` | `isa_break_alone`、`isa_config_alone` |
| `h_op` | :205 | 3 | `[95:93]` | `isa_hadamard_alone` |
| `m_transposed_read` | :206 | 1 | `[92]` | `isa_transpose_needs_matrix` |
| `v_broadcast_en` | :207 | 1 | `[91]` | `isa_broadcast_is_vf` |
| `fps1` | :208 | 3 | `[90:88]` | 无(本轮 T24 首次) |
| `fps2` | :209 | 3 | `[87:85]` | 无(本轮 T24 首次) |
| `fpd` | :210 | 3 | `[84:82]` | `isa_no_dest_when_stalled` |
| `gp_reg1` | :211 | 4 | `[81:78]` | 无(本轮 T25 首次) |
| `gp_reg2` | :212 | 4 | `[77:74]` | 无(本轮 T25 首次) |
| `gp_rstride` | :213 | 4 | `[73:70]` | 无(本轮 T25 首次) |
| `gp_rd` | :214 | 4 | `[69:66]` | `isa_no_dest_when_stalled` |
| `addr_1` | :215 | 32 | `[65:34]` | `isa_addr1_in_range` |
| `addr_2` | :216 | 32 | `[33:2]` | `isa_addr2_in_range` |
| `update_m_waddr` | :217 | 1 | `[1]` | `isa_stall_writes_nothing` |
| `update_v_waddr` | :218 | 1 | `[0]` | `isa_stall_writes_nothing` |

## 应许清单(三步法:1 应许 → 2 出处分级 → 3 才绑信号)

三族共 **24 条**,全部落在 decode 级、用映射族同一个 `##[1:3]` 窗口和同一个
`instr_mem_tl_d_valid_i` 前件——因为它们的前件是**取回来的操作码**,和 T1/T2
是同一张表的另外几列。类别取 `operand-addressability`(**不是** encoding-legality):
映射族说的是"哪个单元执行",这三族说的是"这条指令可以命名哪些操作数、哪些
地址",后者正是 operand-addressability 这一类的主语。文件里已经有两处
`encoding-legality`、两处 `field-dependency` 的先例,`scripts/table.py` 的
`kinds()` 按"最近的 banner 生效"处理,故本轮**类数仍是 11**。

**出处分级**:三族全部 `design-declaration`(次于外部标准、优于 rtl-inferred),
`evidence_independence: false`,`reference_type: R1`。

### A 族(T24):整数类与停机类不得命名浮点寄存器 —— 8 条

前件 `opcode == X`,后件 `decode_stage_op[90:88] == 0 && [87:85] == 0 && [84:82] == 0`。

| # | 标签 | 操作码 | 出处 |
|---|---|---|---|
| 1 | `isa_comb_s_add_int_no_fp_operand` | `S_ADD_INT` 6'h21 | operation.svh:150; :70-83; :208-210 |
| 2 | `isa_comb_s_addi_int_no_fp_operand` | `S_ADDI_INT` 6'h22 | :151; :70-83; :208-210 |
| 3 | `isa_comb_s_sub_int_no_fp_operand` | `S_SUB_INT` 6'h23 | :152; :70-83; :208-210 |
| 4 | `isa_comb_s_mul_int_no_fp_operand` | `S_MUL_INT` 6'h24 | :153; :70-83; :208-210 |
| 5 | `isa_comb_s_lui_int_no_fp_operand` | `S_LUI_INT` 6'h25 | :154; :70-83; :208-210 |
| 6 | `isa_comb_s_ld_int_no_fp_operand` | `S_LD_INT` 6'h26 | :155; :70-83; :208-210 |
| 7 | `isa_comb_s_st_int_no_fp_operand` | `S_ST_INT` 6'h27 | :156; :70-83; :208-210 |
| 8 | `isa_comb_c_break_no_fp_operand` | `C_BREAK` 6'h34 | :175 → :90 (BREAK); :208-210 |

**为什么这七个整数操作码能写而地址格不能写**(同一组操作码在两轴上去向相反,
这是本轮最需要说清的一处):`OP_BUNDLE` 没有 `s_int_op` 字段,而**语料里也
还没有任何一条**把整数操作码钉到某个 `S_INT_OP` 成员上——地址轴因此死在这里
(下见 B 族)。**这个"死"是暂时的、不是原则性的**:钉住它的载体存在,只是在
包外——`assigned_int_op`(decoder.sv:37、plena.sv:54、网表 design.v:986715),
那条钉住的性质属映射族(T1)的对象,本轮未写,记在文末余矿。但浮点轴不死:`S_INT_OP` 的**全部十二个成员**(operation.svh:70-83)
逐个看下来——`ADD_INT`/`ADDI_INT`/`SUB_INT`/`MUL_INT`/`LUI_INT`/`LD_INT`/
`ST_INT`/`PASS_ADDR`/`PASS_ADDR_2`/`COMP_ADDR`/`COMP_ADDR_2`/`STALL_S_INT`
——**没有一个碰浮点寄存器**。所以不管整数操作码落到哪个成员,浮点操作数字段
都不该被命名。这是**穷举成员**得出的结论,不是类比。

### B 族(T25 地址半边):寄存器内算术与停机不得携带片上地址 —— 8 条

前件 `opcode == X`,后件 `decode_stage_op[65:34] == 0 && [33:2] == 0`。

| # | 标签 | 操作码 | 映射族已钉的操作 | 出处 |
|---|---|---|---|---|
| 9 | `isa_comb_s_add_fp_no_addr` | `S_ADD_FP` 6'h17 | `ADD_FP` | operation.svh:138 → :55; :215,216 |
| 10 | `isa_comb_s_sub_fp_no_addr` | `S_SUB_FP` 6'h18 | `SUB_FP` | :139 → :56; :215,216 |
| 11 | `isa_comb_s_max_fp_no_addr` | `S_MAX_FP` 6'h19 | `MAX_FP` | :140 → :57; :215,216 |
| 12 | `isa_comb_s_mul_fp_no_addr` | `S_MUL_FP` 6'h1A | `MUL_FP` | :141 → :58; :215,216 |
| 13 | `isa_comb_s_exp_fp_no_addr` | `S_EXP_FP` 6'h1B | `EXP_FP` | :142 → :59; :215,216 |
| 14 | `isa_comb_s_reci_fp_no_addr` | `S_RECI_FP` 6'h1C | `RECI_FP` | :143 → :60; :215,216 |
| 15 | `isa_comb_s_sqrt_fp_no_addr` | `S_SQRT_FP` 6'h1D | `SQRT_FP` | :144 → :61; :215,216 |
| 16 | `isa_comb_c_break_no_addr` | `C_BREAK` 6'h34 | `BREAK` | :175 → :90; :215,216 |

这八格能站住,靠的是**映射族已经把操作钉成单个成员**:七条 FP 算术的
`s_fp_op` 被 `isa_map_s_add_fp` … `isa_map_s_sqrt_fp` 钉在 `ADD_FP` …
`SQRT_FP` 上,而 `S_FP_OP` 里碰存储的成员是另外四个(`LD_REG_FP`/`LD_OUT_FP`/
`ST_REG_FP`/`ST_IN_FP`,:62-65),被这七条钉死排除;`C_BREAK` 的 `c_op` 被
`isa_map_c_break` 钉在 `BREAK` 上,而停机不命名任何东西。`addr_1`/`addr_2`
是 `ON_CHIP_ADDR_WIDTH` 宽的**片上地址**(configuration.svh:15),寄存器内的
算术不访问片上存储,所以不该带。

### C 族(T25 整数操作数半边):浮点类算术与停机不得命名整数寄存器 —— 8 条

A 族的镜像。前件 `opcode == X`,后件
`decode_stage_op[81:78] == 0 && [77:74] == 0 && [73:70] == 0 && [69:66] == 0`。

| # | 标签 | 操作码 | 出处 |
|---|---|---|---|
| 17 | `isa_comb_s_add_fp_no_gp_operand` | `S_ADD_FP` 6'h17 | operation.svh:138 → :55; :211-214 |
| 18 | `isa_comb_s_sub_fp_no_gp_operand` | `S_SUB_FP` 6'h18 | :139 → :56; :211-214 |
| 19 | `isa_comb_s_max_fp_no_gp_operand` | `S_MAX_FP` 6'h19 | :140 → :57; :211-214 |
| 20 | `isa_comb_s_mul_fp_no_gp_operand` | `S_MUL_FP` 6'h1A | :141 → :58; :211-214 |
| 21 | `isa_comb_s_exp_fp_no_gp_operand` | `S_EXP_FP` 6'h1B | :142 → :59; :211-214 |
| 22 | `isa_comb_s_reci_fp_no_gp_operand` | `S_RECI_FP` 6'h1C | :143 → :60; :211-214 |
| 23 | `isa_comb_s_sqrt_fp_no_gp_operand` | `S_SQRT_FP` 6'h1D | :144 → :61; :211-214 |
| 24 | `isa_comb_c_break_no_gp_operand` | `C_BREAK` 6'h34 | :175 → :90; :211-214 |

`S_LD_FP`/`S_ST_FP` **不占这一格**:访存的浮点指令地址可能来自整数寄存器,
声明没有排除它,所以不写(下表有记)。

### 试金石(遮住实现,这句话还说得出"为什么该有"吗)

- A 族:遮住 `decoder.sv`——"一条整数指令的译码结果里出现了一个非零的浮点
  寄存器号"是**指令集层面的错**:它意味着这条整数指令悄悄命名了另一个寄存器
  文件里的一个位置。指令集声明了两套互不相交的操作数空间,跨空间的命名是
  静默的语义改写。**过**。
- B 族:"一条寄存器到寄存器的浮点加法的译码结果里带着一个非零的片上地址"
  ——它意味着一条不访存的指令向存储子系统递了一个地址。**过**。
- C 族:同 A 族反向。**过**。
- 三族共同的一条:它们说的都是"这条指令**不得**命名什么",不是"实现里恰好
  是零"。方向对。

## 逐格去向(两轴的完整交代)

### 轴 1(操作码 × 浮点寄存器操作数字段)

| 操作码类 | 去向 | 理由 |
|---|---|---|
| `S_*_INT`(7 个) | **written 7**(A 族 1-7) | `S_INT_OP` 十二个成员穷举下来无一碰浮点寄存器 |
| `C_BREAK` | **written 1**(A 族 8) | 映射族把 `c_op` 钉在 `BREAK`;停机不命名操作数 |
| `S_*_FP`(10 个) | **不写:声明不给值** | 它们**要用** `fps*`/`fpd`,而声明只给字段宽度,不给"该是哪个寄存器号";写"合法"是同义反复(operand-addressability 节注释已记的那个坑,plena_spec.sv:1238-1251) |
| `M_*`(6 个已译码) | **不写:无排除依据** | 矩阵单元是否可以取一个标量浮点操作数(偏置一类),声明没说;`OP_BUNDLE` 把 `fps*` 与 `m_op` 并排放着,不构成排除 |
| `V_*`(12 个) | **不写:声明反着指** | `.VF` 三个形态**就是**向量-标量形式,那个标量极可能就从浮点寄存器来;写"向量指令不得命名浮点寄存器"会与 `isa_map_v_add_vf_broadcast` 这一族打架 |
| `H_*`(3 个) | **不写:无排除依据** | 搬运指令用地址和整数寄存器,但声明没有把浮点操作数排除 |
| `C_SET_*`(3 个) | **不写:无排除依据** | `C_SET_SCALE_REG` 设的是 scale 寄存器,scale 是浮点相关的量,声明没排除它从浮点寄存器取值 |
| 精度码合法性 | **rejected-no-declaration** | 见本节开头:没有精度枚举,也没有精度字段 |
| `fpd` 在全停时为零 | **已覆盖** | `isa_no_dest_when_stalled`(前件更弱 ⇒ 结论更强),不得重复立条 |

### 轴 2(操作码 × 地址字段,及声明同法支撑的 `gp_*` 尾巴)

| 操作码类 | 地址格 | 整数操作数格 | 理由 |
|---|---|---|---|
| `S_*_FP` 算术(7 个) | **written 7**(B 族) | **written 7**(C 族) | 映射族已把 `s_fp_op` 钉成单个算术成员,访存的四个成员被排除 |
| `C_BREAK` | **written 1** | **written 1** | 停机不命名任何东西 |
| `S_LD_FP`/`S_ST_FP` | **不写:本来就访存** | **不写:地址可能来自整数寄存器** | 声明给的是"一个操作码两个成员"(`LD_REG_FP`/`LD_OUT_FP`),不给地址值 |
| `S_MAP_V_FP` | **不写:去向不明** | 同左 | "把标量映射进向量"要不要片上地址,声明没说 |
| `S_*_INT`(7 个) | ~~**不写:前置条目未写**~~ → **2026-08-03(1h)已解除:written 5 / 不写 2**(原记 rejected-no-declaration,2026-08-02 验收改判为"前置条目未写";本轮把前置的七条 `assigned_int_op` 映射写了,`S_ADD/ADDI/SUB/MUL/LUI_INT` 五条地址条随即成立,`S_LD_INT`/`S_ST_INT` 仍不写——**它们本来就访存**。见文末"计划 1h(H2)"节) | **不写:整数指令本来就用整数寄存器**(不变) | `S_INT_OP` 声明了四个生成地址的成员 `PASS_ADDR`/`PASS_ADDR_2`/`COMP_ADDR`/`COMP_ADDR_2`(operation.svh:78-81,上游还带注释 "addr_port_2: rd and addr_port_1: rs1 + imm"),而 `CUSTOM_ISA_OPCODE` **没有任何成员命名这四个操作**;`OP_BUNDLE` 里也没有 `s_int_op` 字段。**但由此推出"声明钉不住"是错的**:设计另有专用载体 `assigned_int_op`(decoder.sv:37 `output S_INT_OP assigned_int_op`、plena.sv:54、网表 `wire [3:0] assigned_int_op`,design.v:986715),照 `plena_spec.sv` 既有先例可层级引用,且七个整数操作码与 `S_INT_OP` 成员同名对应(`S_ADD_INT`↔`ADD_INT` …),映射按声明**可判定**。所以此格的真实去向是:钉住的那条属映射族(T1),**尚未写**,一写就有;在它写出来之前,任何整数操作码都可能是生成地址的那个,连 `S_LUI_INT` 也不能单独排除。余矿见下节 |
| `M_*` / `V_*` / `H_*` | **不写:触存储的类,声明不给值** | 同左 | 任务书说"触存储的类照声明写它该带什么"——声明**只给了宽度和范围**(`ON_CHIP_ADDR_WIDTH`、各 SRAM 深度),范围那一格既有 `isa_addr{1,2}_in_range` 四条已占;"哪条指令该带哪个地址"没有任何声明 |
| `C_SET_ADDR_REG` / `C_SET_STRIDE_REG` / `C_SET_SCALE_REG` | **不写:声明反着指** | 同左 | 名字本身就说它们是**寻址状态**的设置指令,把它们判成"不碰地址"是拿名字反着用 |
| 按存储深度细化地址上界(FP_SRAM_DEPTH=512、INT_SRAM_DEPTH=32) | **rejected-no-declaration** | — | 想写"浮点访存的地址 < 512"就得先知道**哪个** `addr_` 字段承载浮点访存的地址,声明没有这条绑定;而且它会去修既有 `isa_addr*_in_range` 的强度,那要裁定 |
| `gp_rd` 在全停时为零 | — | **已覆盖** | `isa_no_dest_when_stalled` |
| `update_m_waddr`/`update_v_waddr` 在全停时为零 | — | **已覆盖** | `isa_stall_writes_nothing`(前件只要三个字段,更弱更强) |
| 两个修饰位在全停时为零 | — | **已覆盖** | `isa_transpose_needs_matrix` / `isa_broadcast_needs_vector` 的逆否即是 |

### 余矿:**没写但记下**的几格,留给 Leiqi 裁定

`isa_no_dest_when_stalled` 只钉了 `fpd` 与 `gp_rd` 两个**目的**字段;同一个
"全停"条件下的 `fps1`/`fps2`/`gp_reg1`/`gp_reg2`/`gp_rstride`/`addr_1`/
`addr_2` 七个**源与地址**字段没有任何条目说过。把它补上是同一条按构造论证的
自然延伸,但要注意前件必须收紧到**六个**操作字段全停(既有那条只用四个,
`c_op`/`h_op` 不在里面——一条 H 预取正好满足那四个字段全停却理应带地址,
用四字段前件写地址会写出一条假的)。本轮**不写**,理由是:任务书把全停情形
明确划给了既有那条,本轮的两轴都是**操作码**索引的;这一格是字段维的延伸,
不是操作码维的。同类还有一格:write-interlock 族(`isa_no_dest_when_stalled`、
`isa_stall_writes_nothing`)与 field-dependency 五条**都只有 exe 级、没有
decode 级孪生条**,而语料在别处(复位、独占、映射)是逐条配 decode 孪生的。

**第三格(2026-08-02 验收发现,最实):`assigned_int_op` 映射 7 条。**
七个 `S_*_INT` 操作码 → `S_INT_OP` 的同名成员(`S_ADD_INT`↔`ADD_INT`、
`S_ADDI_INT`↔`ADDI_INT`、`S_SUB_INT`↔`SUB_INT`、`S_MUL_INT`↔`MUL_INT`、
`S_LUI_INT`↔`LUI_INT`、`S_LD_INT`↔`LD_INT`、`S_ST_INT`↔`ST_INT`;
operation.svh:150-156 对 :71-77),落到 `u_plena.assigned_int_op` 上,与映射族
(T1)同前件、同 `##[1:3]` 窗口、同 `design-declaration` 出处分级。载体是设计
自己声明的:`decoder.sv:37 output S_INT_OP assigned_int_op`、`plena.sv:54`、
网表 `wire [3:0] assigned_int_op` 与 `wire [113:0] decode_stage_op` 并排在
`module plena` 内(design.v:986715/986725),照 `plena_spec.sv` 既有的层级引用先例可达。
**T9、1e、1g 三轮都漏了它**——三轮都只盯 `OP_BUNDLE` 的字段表,而这个值是
放在包外的一条独立输出。**后续**:这 7 条一旦写下,本轮 B 族的地址轴模板即可
延伸到**非 load/store 的整数操作码**(ADD/ADDI/SUB/MUL/LUI 的钉住成员都不是
`PASS_ADDR`/`PASS_ADDR_2`/`COMP_ADDR`/`COMP_ADDR_2` 四个生成地址的成员),
上面轴 2 表里 `S_*_INT` 那格的"不写"也随之解除。

三格都请 Leiqi 定夺是否单开一小轮。

## 近重复比对(逐条比过)

- **对 `isa_map_*`(T1,40 条)**:同一个操作码、同一个前件、同一个窗口,
  但**后件字段互不相交**——映射族只碰六个操作字段
  (`[113:110]`/`[109:106]`/`[105:103]`/`[102:99]`/`[98:96]`/`[95:93]`),
  本轮三族只碰操作数与地址字段(`[90:82]`/`[81:66]`/`[65:2]`)。**零重叠**,
  逐条核过。这正是 T2 修饰位映射族与 T1 之间已经用过的关系(同操作码、另一列)。
- **对 `isa_no_dest_when_stalled`**:该条前件是**包的状态**(四字段全停),
  本轮前件是**取回的操作码**;该条钉 `fpd`+`gp_rd` 两格,本轮 A 族钉
  `fps1`+`fps2`+`fpd`、C 族钉四个 `gp_*`。**在"全停"这一格上不重复立条**
  ——A/C 两族的前件都不是全停,而是具体操作码;全停那一格已记"已覆盖"。
- **对 field-dependency 五条**:那五条读修饰位问操作,本轮读操作码问操作数
  字段,主语与方向都不同。
- **对 `isa_addr{1,2}_in_range` 四条**:那四条说**范围**(< 1024),无前件;
  B 族说**特定操作码下必须为零**,有前件。零蕴含范围但范围不蕴含零,互不
  取代。类别同为 `operand-addressability`,故本轮新节紧挨着它们放,便于复核。
- **对 `isa_undecoded_*` 四条**:那四条的九个操作码与本轮的十六个操作码
  **交集为空**(那九个是未译码的 `M_B*` 与 `C_LOOP_*`/`C_SET_V_MASK_REG`)。
- **同轮内部**:A 族 8 条各自操作码不同;B/C 两族共用同八个操作码但后件字段
  不相交(地址 vs 整数寄存器),按语料既有做法**分立**而不合并——每条一个
  单一论证、一个单一出处、可被单独反驳。

## 计数对账与字节核对

| 文件 | 执行前 | 新增 | 执行后 | 类数 |
|---|---:|---:|---:|---:|
| `PLENA_full/spec/plena_spec.sv` | 167 | **+24**(A 8 / B 8 / C 8) | **191** | 11(不变) |
| 全库(含 3 个夹具与 ext 批) | 464 | +24 | **488** | — |

**既有 464 条逐字节核对**(开工前 dump / 交货后 check,同一支提取脚本,
对 `git show HEAD:` 比 SHA-1):

```text
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=210 current=210 preserved=210
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=33 current=33 preserved=33
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=167 current=191 preserved=167 added=24
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=21 current=21 preserved=21
TOTAL baseline=464 current=488 preserved=464 added=24
```

无 `changed`、无 `LOST`:既有 464 条 property 本体逐字节未动。

**归因小结(按两轴)**:轴 1 应许 9 类格 → written 8 条(占 2 格:`S_*_INT`
7 条 + `C_BREAK` 1 条)、covered-by-existing 1 格、rejected-no-declaration
1 格(**精度枚举整个命题**)、**不写:声明不给值 1 格**(`S_*_FP` 10 个——
它们要用 `fps*`/`fpd`,声明只给宽度不给值)、无排除依据/声明反指 4 类
(`M_*`/`V_*`/`H_*`/`C_SET_*`),9 格对齐;
轴 2 应许 11 类格 → written 16 条、covered-by-existing 3 格、
rejected-no-declaration 1 格(按深度细化上界)、**不写:前置条目未写 1 格**
(整数类地址——钉住 `assigned_int_op` 的映射条未写,2026-08-02 验收改判,
见上节余矿第三格)、其余按"触存储/声明反指/去向不明"逐格记。
预计 +15~25,实得 **+24**。

---

## 计划 1h(H1):coral 顶层指令合法族 —— 应许清单与逐条去向

**裁定背景(Leiqi 2026-08-02/03)**:coral-npu 是一个 benchmark,顶层 =
`RvvCore`;decode 边界的 **193 条 instruction-legality 不广播**(实测 19 full /
0 blocked / 仍只有 1 个落地模块),指令合法性要立到顶层去。对象是顶层的
**指令供给通道**(`inst_valid[3:0]` / `inst_data[235:0]` / `inst_ready[3:0]`)。

### 先问一句:decode 的 193 条里,顶层能诚实重述几条

| decode 侧 | 条数 | 顶层能否重述 | 理由 |
|---|---:|---|---|
| 映射族(§19 五列 × `LCMD_t` 的 `eew_*` 字段) | **189**(§19 每个**占用格**一条) | **不能** | 主语是 `lcmd`——**顶层没有 lcmd**。过这条边界的是 scalar core 递过来的**原始指令字**,frontend 还没读 rs1、还没挂 arch_state。不是"没写",是这个边界上没有这个主语 |
| field-dependency 两条(`coral_carry_requires_mask`、`coral_move_requires_v0_vs2`) | **2** | **能** | 主语是指令字里两个字段的关系,顶层看得见同样的字段;**本轮重述**(k45/k46) |
| `rvv_opcode_defined` | **1** | **能,且已重述** | 主语是原始指令字的主 opcode;顶层早先已有 `rvvcore_inst_major_opcode_defined`,本轮不重复 |
| `coral_no_config_in_arithmetic`(k61) | **1** | **不重述** | 它说的是 config 指令在**译码器内部**的走向(路由规则),不是供给方欠核的义务,**属于它现在待的地方** |

**189 + 2 + 1 + 1 = 193**,逐条有着落。所以顶层这一族**不是 193 条的子集**,
而是这个边界自己的族:它由 decode 侧本轮可重述的 2 条、decode 的
illegal-encoding-inertness 5 条、operand-addressability 2 条、外加两条
**只有顶层写得出**的(架构 vlmul 跨通道、vstart 例外)组成。

### 位布局派生(先派生再动笔,自检写进族注释)

- `RvvFrontEnd` 声明 `input RVVInstruction [N-1:0] inst_data_i`
  (`RvvFrontEnd.sv:38`),`RvvCore` 原样外推(`RvvCore.sv:33`),`N=4`
  (`RvvCore.sv:15`)。
- `RVVInstruction` = `{pc[`PC_WIDTH-1:0], opcode[1:0], bits[24:0]}`
  (`rvv_backend.svh:90-95`),`PC_WIDTH=32`(`rvv_backend_define.svh:100`)
  → 单 lane 32+2+25 = **59** 位,四 lane = **236** 位。
- **自检一**:wrapper 端口声明是 `inst_data[235:0]`,即 236 位。两数相符。
- packed array 元素 0 在低位 → lane k 占 `inst_data[59k+58 : 59k]`;
  `bits` = insn[31:7](结构体自带注释)→ `insn[n] = inst_data[59k+n-7]`:

| 字段 | insn 位 | lane k | lane 0 |
|---|---|---|---|
| funct6 | [31:26] | `[59k+24 : 59k+19]` | `[24:19]` |
| vm | [25] | `[59k+18]` | `[18]` |
| vs2 | [24:20] | `[59k+17 : 59k+13]` | `[17:13]` |
| vs1 / rs1 / imm | [19:15] | `[59k+12 : 59k+8]` | `[12:8]` |
| funct3 | [14:12] | `[59k+7 : 59k+5]` | `[7:5]` |
| vd / rd | [11:7] | `[59k+4 : 59k]` | `[4:0]` |

- **自检二**:`bits` 两端必须落在字段两端 —— insn[31] → `inst_data[59k+24]`、
  insn[7] → `inst_data[59k]`,正是 `bits` 的声明边界。
- **自检三(与既有条目对表,既有条目一字未改)**:
  `rvvcore_inst_major_opcode_defined` 读 lane 0 的 `[26:25]` 当 opcode、
  `rvvcore_scalar_operand_supplied` 读 `inst_data[7]` 当 funct3[2] —— 两条都与
  上表吻合。

**lane 代表制**:照本文件既有约定与 spec 头注释的自陈(四 lane 是**同一发射口
复制 N=4 次**),本轮新条一律写 lane 0。既有 `rvvcore_inst_major_opcode_defined`
是唯一写满四 lane 的一条(它没有前件、是一条平铺合取),不改、不照抄。

### 为什么顶层是 assume,decode 是 assert(这一族存在的全部理由)

decode 有**拒绝位**:`lcmd_valid` 就是译码器的合法性总判决,所以
"保留编码 → `!lcmd_valid`" 是对**设计**的断言。**顶层没有这个位**。
`trap_valid_o` 不是:标准只在**明文写出**的地方要求非法指令异常(vill,§3.4.4;
vstart≠0 的那批指令,见下),对**单纯保留**的编码它不规定机器必须做什么——
在那里断言 trap 等于自造条款。顶层能说的是同一条款的另一面:**递给 RVV 核的
指令流欠这颗核"不投喂标准未指派的编码"**,那是对**环境(scalar core)**的义务,
写作 assume——正是既有 `rvvcore_inst_major_opcode_defined` 用的形式。
因此每条与 decode 侧的对应条**不是重述**:不同边界、不同主语、不同模态,按
1f 规矩算新条,但逐条注明对应标签。

**反过来,标准明文要求异常的地方,顶层比 decode 强**:decode 上唯一的拒绝
表现是 `!lcmd_valid`,顶层有 `trap_valid_o`,所以 vstart 那一批只有顶层写得出。

### 应许清单(续 k 编号;k1–k42 见上文顶层节)

| 格 | # | 该承诺什么 | 依据 | 去向 |
|---|---|---|---|---|
| encoding-legality | k43 | **不得投喂 §19 整数清单的空格**(五列各取一个具体空格作代表) | RVV §19 指令清单 | written ×5(assume):`rvvcore_inst_no_reserved_opivv/_opivi/_opivx/_opmvv/_opmvx`;对应 decode 的 `coral_reserved_opivv_quiet` / `coral_reserved_vsub_vi_quiet` / `coral_reserved_opivx_quiet` / `coral_reserved_opmvv_quiet` / `coral_reserved_opmvx_quiet`(**同五格**,便于成对读) |
| | k44 | 五列的**全部**空格逐格写 | RVV §19 | **不写(自限)**:1f 已派生出五列完整占用集合;空格数**本轮重新推导**(不引 1f 的旧数):五列 × 64 个 funct6 格 = **320** 格,占用 **189** 格(与 decode 映射族逐格一一对应),故空格 **131** 个。全枚举等于把**一条**环境义务写 131 遍;照 decode 该族自陈的理由"每列一个代表就已经是可核对的清单引用"。全集在本文件"计划 1f"节,可随时展开 |
| field-dependency | k45 | **vadc/vsbc 的 vm=1 编码是保留的**,不得投喂 | RVV §11.4:"Encodings corresponding to the unmasked versions (vm=1) are reserved." | written `rvvcore_inst_carry_requires_mask`(assume);对应 `coral_carry_requires_mask` |
| | k46 | **vmv.v.\*(funct6=010111,vm=1)的 vs2 必须是 v0** | RVV §11.16:"The first operand specifier (vs2) must contain v0, and any other vector register number in vs2 is reserved." | written `rvvcore_inst_move_requires_v0_vs2`(assume);对应 `coral_move_requires_v0_vs2` |
| operand-addressability(**本边界首次开节**,见下方"改判") | k47 | **vadc/vsbc 的 vd 不得为 v0** | RVV §11.4 末句:"For vadc and vsbc, the instruction encoding is reserved if the destination vector register is v0." | written `rvvcore_inst_carry_vd_not_v0`(assume);对应 `coral_carry_vd_not_v0` |
| | k48 | **带掩码指令的 vd 不得与掩码源 v0 重叠** | RVV §5.3:"The destination vector register group for a masked vector instruction cannot overlap the source mask register (v0) … These instruction encodings are reserved." | written `rvvcore_inst_masked_vadd_vd_not_v0`(assume,照 decode 先例窄化到 VADD.VV) |
| | k49 | **LMUL>1 时寄存器组必须按 LMUL 对齐** | RVV §5.2:"Using other than the lowest-numbered vector register to specify a vector register group is a reserved encoding.";§3.4.2 vlmul 编码 | written `rvvcore_inst_vadd_group_alignment_arch`(assume)。**这一条只有顶层写得出这个形态**:它把**指令通道**与**架构状态广播通道**交叉——vlmul 取 `config_state[2:0]`(架构 `lmul_orig`,不是 [5:3] 的等效 LMUL),前件带 `config_state_valid`(无在飞指令能改它)。对应 `coral_vadd_group_alignment_arch`,那条在 decode 侧读的是同一指令里捎带的 arch_state |
| illegal-encoding-inertness | k50 | **vstart≠0 时,单宽整数归约必须上报非法指令异常** | RVV §14 归约前言:"Vector reduction operations raise an illegal instruction exception if vstart is non-zero.";§14.1 占用行 | written `rvvcore_vstart_traps_int_reduction`(assert,OPMVV 的 000000–000111 八行) |
| | k51 | 同上,**加宽整数归约** | 同上句 + §14.2(OPIVV 的 110000/110001) | written `rvvcore_vstart_traps_widening_reduction` |
| | k52 | vstart≠0 时 **vcpop.m** 必须上报 | RVV §15.2 | written `rvvcore_vstart_traps_vcpop`(OPMVV 010000 × vs1=10000,Table 21) |
| | k53 | vstart≠0 时 **vfirst.m** 必须上报 | RVV §15.3 | written `rvvcore_vstart_traps_vfirst`(vs1=10001,Table 21) |
| | k54 | vstart≠0 时 **vmsbf.m** 必须上报 | RVV §15.4 | written `rvvcore_vstart_traps_vmsbf`(OPMVV 010100 × vs1=00001,Table 27) |
| | k55 | vstart≠0 时 **vmsif.m** 必须上报 | RVV §15.5 | written `rvvcore_vstart_traps_vmsif`(vs1=00011) |
| | k56 | vstart≠0 时 **vmsof.m** 必须上报 | RVV §15.6 | written `rvvcore_vstart_traps_vmsof`(vs1=00010) |
| | k57 | vstart≠0 时 **viota.m** 必须上报 | RVV §15.8 | written `rvvcore_vstart_traps_viota`(vs1=10000) |
| | k58 | vstart≠0 时 **vcompress** 必须上报 | RVV §16.5 | written `rvvcore_vstart_traps_vcompress`(OPMVV 010111) |
| | k59 | vstart≠0 时 **vid.v** 是否也要上报 | — | **rejected-no-source**:§15.9 没有这一句。判据是**逐句穷举**而不是类推——全文 `vstart is non-zero`/`non-zero vstart` 的规范句只有 8 处(§14 前言、§15.2/15.3/15.4/15.5/15.6/15.8、§16.5),k50–k58 恰好把这 8 处占满,vid 不在其中 |
| build-configuration-legality | k60 | **Zve32x 无浮点指令,浮点 funct3 列(OPFVV=001 / OPFVF=101)不得投喂** | RVV §18.2 Table 19(FP32=N/FP64=N)+ §18.2 对 §16.2 的明文排除 | **pending-ruling**:写成 assume 会**削弱既有条目** `rvvcore_zve32x_no_fp_writeback`——那条断言浮点写回口终生静默,理由正是"唯一会写 f 寄存器的 vfmv.f.s 被 profile 排除",而 vfmv.f.s 就在 OPFVV 里;一旦把整列 assume 掉,那条断言就从"自证"变成"在更强环境下才成立"。改判既有条目的强度按裁定 E1 的先例需要 Leiqi 裁定。写成 assert(要求 trap)则缺条款:§18.2 没有一句说**谁**上报。两条路都摆在这里,本轮不写 |
| encoding-legality | k61 | OPCFG(funct3=3'b111)不得进算术译码 | RVV §6、§10.1 | **非本边界的承诺**:vset{i}vl{i} **本来就该**递到顶层来(frontend 自己处理它),"不得进算术译码单元"是芯片内部的路由规矩,留在 decode 的 `coral_no_config_in_arithmetic` |
| illegal-encoding-inertness | k62 | 保留编码本身必须惰性/必须 trap | — | **rejected-no-source**:标准不规定保留编码必须 trap;顶层没有 `lcmd_valid` 那样的拒绝位。这一格由 k43 的 assume 承担(与 k39"assume 掉之后断言空真"同一处置) |

### 试金石(遮住实现,这句话还说得出"为什么该有"吗)

- k43:"一颗 RVV 核收到一个标准根本没指派的编码"——那是取指/译码链路已经错了,
  这颗核没有任何定义好的行为可依。**过**。
- k45/k46:vadc 的进位**只能**来自 v0,所以它的编码天生是 masked;vmv 与 vmerge
  共享 funct6,vm=1 那一支若允许任意 vs2,同一编码就有两种读法。**过**。
- k47/k48:v0 同时是掩码源和候选目的时,一条指令会一边读一边毁掉自己的掩码。
  **过**。
- k49:寄存器组用非最低号寄存器指定,等于同一条指令有多种读法。**过**。
- k50–k58:标准明文"will raise an illegal instruction exception"。这类指令
  **无法从中途重启**(归约的累加器、mask 扫描的前缀语义),所以带着非零 vstart
  执行会静默算错,而不是慢一点。**过**。

### 绑定时的发现:九条 vstart 条目预知会被证否,而且是**同一个**原因

`RvvFrontEnd.sv:356` 是本设计**唯一**的 trap 条件:

```systemverilog
unaligned_trap_valid[i] = valid_inst_q[i] && !is_setvl[i] &&
    inst_config_state[i+1].vill;
```

即 `trap_valid_o` 只由 **vill** 触发,`vstart` 完全不参与。所以 k50–k58 九条
按应许写下去、**九条都会被证否**——这是 profile 违规(§18.2 强制 §14.1/§14.2/
§15/§16∖16.2,而这些章的 vstart 例外一条也没实现),不是九个 bug:
**九条 property,一个根因**,按 `Agent.md` 第 8 条归因报告,绝不记成"九个失败"。
处置照 PLAN-1b 方向铁律与裁定 **E5**(预知会被证否的性质保留、文本零改动)。

**为什么仍然写九条而不是一条代表**:decode 的保留空格族选"每列一个代表",
理由是那 131 格**共用同一个缺席的译码分支**;这里九条共用的是**被证否的原因**,
不是**出处**——它们扎在标准的**八条不同规范句**上(逐句 grep 得到的 8 处规范句
恰好被九条占满,§14 归约前言**管两条**,所以是**八处、九条**),
而 `CLAUSES.md` §4 的交付物本来就是"能在边界上扎根的条款数"。一条代表会把
**七条**条款从清单上抹掉。一句话:**一个根因、九条 property、八条条款**。

(§3.7 那句泛指的 "will raise an illegal instruction exception as defined
below" 是承载同一规则的**第九条规范句**,**故意不计为一处**:它不点名任何
指令,扎不到编码上。)

### 近重复比对(逐条比过)

- **对顶层既有 2 条指令条目**:`rvvcore_inst_major_opcode_defined` 说的是
  **主 opcode 类别**(`inst_data[26:25]`),本轮无一条碰这两位当结论;
  `rvvcore_scalar_operand_supplied` 说的是 funct3[2] 与 `reg_read_valid` 的
  **跨通道**依赖,本轮 k45/k46 读 funct3 只当**前件**,结论落在 vm/vs2。零重叠。
- **对 decode 侧同名意图的 9 条**:不同边界(顶层供给通道 vs 译码单元输入)、
  不同模态(assume vs assert)、不同主语(供给方 vs 译码器),按 1f"不同边界不同条"
  算新条;逐条在注释里写出对应标签。
- **本轮内部对 k43 五条**:五个 (funct6, funct3) 格互不相同。
- **k49 对 decode 的两条 alignment**:decode 有 effective/arch 两版,本轮只写
  **arch 版**(`config_state[2:0]`);顶层的 `[5:3]` 等效 LMUL 版**不写**——
  顶层没有"这颗译码器将据以行动的值"这个论证,那是 decode 内部的事。
- **k50–k58 对 `rvvcore_vill_traps_vtype_dependent`**:同一个 `trap_valid_o`,
  但前件是 **vstart≠0** 而不是 **vill**,条款也不同(§14/§15/§16.5 vs §3.4.4)。
  两者可同时成立也可同时被证否,互不蕴含。
- **k60 若将来写**:与 `rvvcore_zve32x_no_fp_writeback` 的关系已在上表交代,
  正是它被留作 pending-ruling 的原因。

### 归因与计数

| 去向 | 项数 | 落为 property |
|---|---:|---:|
| written | **15 项**(k43、k45–k49、k50–k58) | **+19 条**(k43 一项出五条,k50 一条覆盖八行) |
| pending-ruling | 1 项(k60) | 0 |
| rejected-no-source | 2 项(k59,k62) | 0 |
| 不写(自限,理由在表内) | 1 项(k44) | 0 |
| 非本边界的承诺 | 1 项(k61) | 0 |
| **合计** | **20 项**(k43–k62,应许清单全数) | **+19** |

### 本边界 kind 表的改判(既有行原样保留,后加补注)

- `encoding-legality`:1 → **1+5**(k43)。
- `field-dependency`:1 → **1+2**(k45/k46)。
- `illegal-encoding-inertness`:1 → **1+9**(k50–k58)。
- `operand-addressability`:原记 **"角色无此承诺"(k30–k32:寄存器号位宽=寄存器堆
  深度,同义反复)**。**2026-08-03 改判为部分成立**:那条理由只否掉了**范围**
  一类(可寻址性同义反复),没有否掉 §5.2/§5.3/§11.4 的**保留重叠与对齐**一类
  ——后者说的不是"号码越界",是"这个号码在这条指令里被标准保留"。原理由**一字
  不删**,本边界因此首次开 `operand-addressability` 节,**3 条**(k47–k49)。

## 计划 1h(H2):PLENA `assigned_int_op` 映射七格 + 地址轴延伸

**载体(验收已核实,本轮再核一遍)**:`decoder.sv:37 output S_INT_OP
assigned_int_op`;`plena.sv:54` 在父模块里与 `OP_BUNDLE decode_stage_op,
exe_stage_op;` 并排声明 `S_INT_OP assigned_int_op;`;网表
`design.v:986715 wire [3:0] assigned_int_op` 与 `:986725 wire [113:0]
decode_stage_op` 同在 `module plena`(模块起于 `:986692`)。层级引用先例照
`exe_stage_op` / `decode_stage_op`(plena_spec.sv 头注释)。

### 七格映射(同名判据,T1 方法照搬)

判据与 T1 完全同型:**操作码枚举里的名字**对**该单元操作枚举里的同名成员**,
只读声明、不读 case 分支。

| # | 操作码 | 值 | `S_INT_OP` 同名成员 | 值 | 出处 | 标签 |
|---:|---|---|---|---|---|---|
| 1 | `S_ADD_INT` | 6'h21 | `ADD_INT` | 4'h1 | operation.svh:150 → :71 | `isa_map_assigned_int_s_add` |
| 2 | `S_ADDI_INT` | 6'h22 | `ADDI_INT` | 4'h2 | :151 → :72 | `isa_map_assigned_int_s_addi` |
| 3 | `S_SUB_INT` | 6'h23 | `SUB_INT` | 4'h3 | :152 → :73 | `isa_map_assigned_int_s_sub` |
| 4 | `S_MUL_INT` | 6'h24 | `MUL_INT` | 4'h4 | :153 → :74 | `isa_map_assigned_int_s_mul` |
| 5 | `S_LUI_INT` | 6'h25 | `LUI_INT` | 4'h5 | :154 → :75 | `isa_map_assigned_int_s_lui` |
| 6 | `S_LD_INT` | 6'h26 | `LD_INT` | 4'h6 | :155 → :76 | `isa_map_assigned_int_s_ld` |
| 7 | `S_ST_INT` | 6'h27 | `ST_INT` | 4'h7 | :156 → :77 | `isa_map_assigned_int_s_st` |

前件、窗口(`##[1:3]`)、出处分级(design-declaration,independence=false)、
kind 节(encoding-legality)全部与 T1 一致;位选择不需要——网表里它就是
一条 4 位线,没有 struct 形状要穿透。

### 地址轴延伸(1g 群组 (b) 模板,**仅当声明支撑**)

模板:前件 `opcode == X`,后件 `decode_stage_op[65:34] == 0 && [33:2] == 0`
(`addr_1`/`addr_2`,operation.svh:215,216,宽度 `ON_CHIP_ADDR_WIDTH`,
configuration.svh:15)。支撑它的是**映射族已把操作钉成单个成员**,而
`S_INT_OP` 里生成地址的成员是另外四个(`PASS_ADDR`/`PASS_ADDR_2`/
`COMP_ADDR`/`COMP_ADDR_2`,:78-81,上游还自带注释
"addr_port_2: rd and addr_port_1: rs1 + imm")。

| 操作码 | 钉住的成员 | 去向 | 理由 |
|---|---|---|---|
| `S_ADD_INT` | `ADD_INT` | **written** `isa_comb_s_add_int_no_addr` | 寄存器到寄存器的整数加,不是四个生成地址的成员之一 |
| `S_ADDI_INT` | `ADDI_INT` | **written** `isa_comb_s_addi_int_no_addr` | 同上 |
| `S_SUB_INT` | `SUB_INT` | **written** `isa_comb_s_sub_int_no_addr` | 同上 |
| `S_MUL_INT` | `MUL_INT` | **written** `isa_comb_s_mul_int_no_addr` | 同上 |
| `S_LUI_INT` | `LUI_INT` | **written** `isa_comb_s_lui_int_no_addr` | 立即数装载,不访存 |
| `S_LD_INT` | `LD_INT` | **不写** | **它本来就访存**——载入要地址,声明没有给"该是哪个地址",写"不得带地址"是反着写 |
| `S_ST_INT` | `ST_INT` | **不写** | 同上 |

**为什么这五条现在站得住而 1g 时站不住**:1g 记的理由是"钉住成员的那条性质
**尚未写**,所以任何整数操作码都可能是生成地址的那一个,连 `S_LUI_INT` 也不能
单独排除"。本轮把那七条写了,前提就位,五条随即成立;两条访存的仍不写,理由
换成"本来就该带地址",不是"钉不住"。

### 1g "轴 2 · `S_*_INT` 格"处置的更新

1g 的逐格表把这一格记作 **"不写:前置条目未写"**(2026-08-02 验收由
`rejected-no-declaration` 改判而来)。**2026-08-03 再更新**:前置条目已写
(本节七条),该格转为 **written 5 / 不写 2(访存,理由另立)**;整数操作数
半边(`gp_*`)维持"不写:整数指令本来就用整数寄存器",不变。原文一字不删,
以本节为准。

### 近重复比对

- **对 `isa_map_s_*_int` 七条(T1 既有)**:同操作码、同前件、同窗口,但
  **后件字段完全不相交**——既有那七条说的是 `decode_stage_op` 的四个执行单元
  字段全为零(`[113:110]`/`[109:106]`/`[105:103]`/`[102:99]`),本轮七条说的是
  **另一条信号** `assigned_int_op`。既有那七条的注释自陈"`OP_BUNDLE` 里没有
  s_int_op",本轮补的正是它遗漏的那个包外载体。零重叠。
- **对 1g A 族 `isa_comb_s_*_int_no_fp_operand`**:同操作码,后件是
  `[90:88]/[87:85]/[84:82]`(浮点操作数),与本轮地址五条的 `[65:34]/[33:2]`
  不相交。
- **对 1g B 族八条**:操作码集合与本轮五条**交集为空**(那八个是七个 `S_*_FP`
  算术加 `C_BREAK`)。
- **对 `isa_addr{1,2}_in_range` 四条**:那四条无前件说**范围**,本轮五条有前件
  说**必须为零**,互不取代(同 1g 已记的关系)。
- **对 `isa_no_dest_when_stalled` / `isa_stall_writes_nothing`**:那两条的前件是
  **包的全停状态**,本轮前件是**取回的操作码**;且那两条都不碰 `addr_*` 与
  `assigned_int_op`。

### 试金石

- 七条映射:遮住 `decoder.sv`——指令集把七个整数操作码与 `S_INT_OP` 的七个成员
  **同名成对**声明出来,一条 `S_MUL_INT` 译出 `LUI_INT` 就是把程序里的乘法悄悄
  换成了装载。这正是 T1 全族的论证,只是换了一条载体。**过**。
- 五条地址:一条寄存器到寄存器的整数加,其译码结果里带着一个非零的片上地址,
  意味着一条不访存的指令向存储子系统递了地址。**过**。

### 计数

| 文件 | 执行前 | 新增 | 执行后 |
|---|---:|---:|---:|
| `PLENA_full/spec/plena_spec.sv` | 191 | **+12**(映射 7 / 地址 5) | **203** |
| `coral-npu/spec/rvvcore_spec.sv` | 33 | **+19**(H1) | **52** |
| 全库(含三个夹具与 ext 批) | 488 | **+31** | **519** |
