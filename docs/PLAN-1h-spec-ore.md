# 计划 1h:两格已批余矿(coral 顶层指令合法族 + PLENA assigned_int_op)

Leiqi 2026-08-02/03 批准的小轮。执行 = Opus 5 job(high);验收 =
opus5-high;规则照 `Agent.md`、方向铁律照 PLAN-1b、先例照 1e/1f。
**不跑任何东西**;既有 488 条逐字节不动。

## H1. coral 顶层 instruction-legality 族(Leiqi 更正引出的正主)

- 背景裁定:coral-npu 是一个 benchmark,顶层 = RvvCore;decode 的 193 条
  指令合法性**不广播**,顶层现只有 2 条。指令合法性要立到**顶层**去。
- 对象:`rvvcore_spec.sv` 的指令供给通道(4 lane 的 `inst_valid /
  inst_data[235:0] / inst_ready`;lane 代表制已有先例)。三步法照旧:
  先应许(顶层收到的指令流该承诺什么——主类别合法、保留编码不得投喂、
  §19 五列的顶层可表述子集),出处 = RVV 条款(independence=true)或
  设计声明;绑定用 inst_data 的字段布局(先从 RvvFrontEnd 端口声明与
  RVVCmd/指令位布局推,写进族注释自检)。
- 量不设指标:decode 那 193 条里**顶层边界上可诚实重述的写多少是多少**;
  与 decode 条目的近重复规矩 = 不同边界不同条(1f 先例),但逐条注明
  decode 侧的对应条目,便于论文对照。

## H2. PLENA `assigned_int_op` 七格映射(三轮漏看的载体,验收已核实)

- 载体:`u_plena.assigned_int_op`(decoder.sv:37 输出,S_INT_OP 型,
  网表 `wire [3:0]`),层级引用先例照 exe_stage_op。
- 七条:S_ADD/ADDI/SUB/MUL/LUI/LD/ST_INT → `assigned_int_op` 等于同名
  成员(operation.svh:150-156 对 :71-77,同名判据,T1 方法照搬);
  出处 design-declaration。
- 随后按 1g 群组 (b) 模板顺带:这七个操作码的地址字段条目(LD/ST 该带、
  其余为零)——**仅当声明支撑**;1g 的"前置条目未写"处置随之更新。

## 纪律与验收

老三样:应许先行入 coverage(族表续编号)、字节核对贴本文件、六字段出处、
近重复、试金石。验收(opus5-high):H1 抽样对 PDF 条款、位布局推导复核;
H2 同名判据逐条核;计数对账。过验后主会话提交。

---

## 执行结果(2026-08-03,Opus 5 subagent;**零跑动**)

不跑任何东西:没有 transport、没有 elaborate、没有 make。只有 `pdftotext`
抽标准正文,与三支只读的静态脚本(逐字节提取核对、静态复核、跨文件碰撞)。
语法风险归收口批次的验收跑。

### H1 — coral 顶层指令合法族:**+19 条**(33 → 52)

- [x] **应许先行**:k43–k62 的应许清单、位布局派生与三道自检、逐条去向,
  已写进 `docs/benchmark-coverage.md` 新节「计划 1h(H1)」;顶层节标题与
  kind 表按新数改判(既有行原样保留,后加补注)。
- [x] **先答"decode 的 193 条能重述几条"**,而不是假定:**189 条不能**
  (§19 每个**占用格**一条)——它们的主语是 `lcmd` 的 `eew_*` 字段,顶层根本
  没有 `lcmd`(过这条边界的是 frontend 还没读 rs1、还没挂 arch_state 的
  **原始指令字**)。**其余 4 条**主语就是原始指令字,逐条有着落:**2 条本轮
  重述**(k45/k46 那对 field-dependency)、**1 条早已在本边界重述过**
  (`rvv_opcode_defined` → `rvvcore_inst_major_opcode_defined`,本轮不重复)、
  **1 条不重述**(`coral_no_config_in_arithmetic`,k61 —— 它是 config 指令在
  **译码器内部**的路由规则,属于它现在待的地方)。189+2+1+1 = 193。所以顶层
  这一族不是 193 条的子集,是这个边界自己的族。这一句写进了族注释,是本轮
  最该进论文的一句。
- [x] **位布局派生 + 自检**(1f 风格,写进族注释):
  `RvvFrontEnd.sv:38` 的 `input RVVInstruction [N-1:0] inst_data_i` →
  `RvvCore.sv:33` 外推、`N=4`(`:15`);`RVVInstruction` =
  pc(`PC_WIDTH`=32)+opcode(2)+bits(25) = **59** 位,4×59 = **236**。
  **自检一**:wrapper 端口 `inst_data[235:0]` = 236 位,相符。
  **自检二**:`bits` 两端 insn[31]→`[59k+24]`、insn[7]→`[59k]`,正是声明边界。
  **自检三**:既有 `rvvcore_inst_major_opcode_defined` 读 `[26:25]`、
  `rvvcore_scalar_operand_supplied` 读 `inst_data[7]`,两条都与派生出的表吻合
  (**既有条目一字未动**,是拿它们对表,不是改它们)。
- [x] **assume/assert 的分界写清楚了**(这一族存在的理由):decode 有拒绝位
  `lcmd_valid`,所以保留编码能写成断言;顶层**没有**这个位,`trap_valid_o`
  只在标准**明文**要求异常处才可用。所以保留编码在顶层是**对环境(scalar
  core)的义务** → assume;标准明文"raise an illegal instruction exception"
  处 → assert,而那正是**只有顶层写得出**的一批。

| 去向 | 项 | property |
|---|---:|---:|
| written(k43、k45–k49、k50–k58) | 15 | **+19**(k43 一项出五条) |
| pending-ruling(k60 浮点 funct3 列) | 1 | 0 |
| rejected-no-source(k59 vid、k62 保留编码 trap) | 2 | 0 |
| 不写:自限(k44 五列全部空格 **131** 格) | 1 | 0 |
| 非本边界的承诺(k61 OPCFG) | 1 | 0 |
| **合计**(k43–k62,应许清单全数) | **20** | **+19** |

新增分节:`encoding-legality` +5(五列各一个空格,与 decode 选同五格,
逐条注明对应标签)、`field-dependency` +2、**新开 `operand-addressability`
+3**(§11.4 vd≠v0、§5.3 掩码 vd 不重叠 v0、§5.2+§3.4.2 组对齐——最后一条
**跨两条通道**:指令通道 × `config_state` 广播的架构 `lmul_orig`,是顶层
独有的形态)、`illegal-encoding-inertness` +9(vstart≠0)。

**两条必须交代的**:

1. **九条 vstart 条目预知会被证否,而且是同一个原因。**
   `RvvFrontEnd.sv:356` 是本设计唯一的 trap 条件
   (`valid_inst_q[i] && !is_setvl[i] && vill`),`vstart` 完全不参与。
   §18.2 强制 §14.1/§14.2/§15/§16∖16.2,而这些章的 vstart 例外**一条也没实现**
   ——这是 **profile 违规发现,一个根因、九条 property、八条条款**,按
   `Agent.md` 第 8 条绝不记成"九个失败"。照 PLAN-1b 方向铁律与裁定 **E5**
   写下、文本零改动。
   为什么不缩成一条代表:decode 的空格族缩代表是因为那些格共用**同一个缺席的
   译码分支**(实现事实);这九条共用的是**被证否的原因**,不是**出处**——
   它们扎在标准的**八条不同规范句**上,而 `CLAUSES.md` §4 的交付物就是
   "能扎根的条款数",缩成一条会把**七条**条款从清单上抹掉。
   判据是**逐句穷举**:全文 `vstart is non-zero` / `non-zero vstart` 的规范句
   共 8 处(§14 前言、§15.2/15.3/15.4/15.5/15.6/15.8、§16.5),九条恰好占满
   ——**八处、九条**,因为 §14 归约前言**管两条**(§14.1/§14.2 在 §19 里落在
   不同列、编码不同)。所以"九条不同规范句"是错的:**九条 property、八条条款**。
   §15.9 的 `vid.v` 没有这一句,所以**不写**(rejected-no-source,不按类推);
   §3.7 泛指的 "will raise an illegal instruction exception as defined below"
   是承载同一规则的**第九条规范句**,**故意不计为一处**——它不点名任何指令,
   扎不到编码上。
2. **k60 留作 pending-ruling,原因是它会削弱一条既有性质。**
   "Zve32x 不得投喂浮点 funct3 列"若写成 assume,`rvvcore_zve32x_no_fp_writeback`
   就从"自证"变成"在更强环境下才成立"——那条的理由正是唯一会写 f 寄存器的
   `vfmv.f.s` 被 profile 排除,而 `vfmv.f.s` 就在 OPFVV 里。改判既有条目的
   强度照裁定 E1 的先例需要 Leiqi。写成 assert(要求 trap)则缺条款:§18.2
   没有一句说**谁**上报。两条路都记在 coverage 文档里,本轮不写。

**既有注释改动自陈(不是性质)**:spec 头注释里"TWO PROMISES THE
IMPLEMENTATION APPEARS TO CONTRADICT"那段之后,加了一条 2026-08-03 的
AMENDED 补注(数字不再是二;并说明供给通道新开了 assume 族),**原文一字未删**
——先例是 1f 改 `decode_ari_spec.sv` 那一段。

### H2 — PLENA `assigned_int_op`:**+12 条**(191 → 203)

- [x] **七格映射**(`isa_map_assigned_int_s_add` … `_s_st`,encoding-legality
  节,紧接既有七条 `isa_map_s_*_int` 之后):同名判据、T1 方法逐字照搬——
  前件同、`##[1:3]` 窗口同、`design-declaration` / `independence=false` / R1 同。
  载体三处再核实一遍:`decoder.sv:37 output S_INT_OP assigned_int_op`、
  `plena.sv:54`(与 `:53` 的 `OP_BUNDLE decode_stage_op, exe_stage_op;` 相邻
  声明——`OP_BUNDLE` 那行是 **:53**,两个变量同在一行)、
  网表 `design.v:986715 wire [3:0] assigned_int_op` 与 `:986725 wire [113:0]
  decode_stage_op` 同在 `module plena`(模块起于 `:986692`)。
  层级引用先例照 `exe_stage_op`;**不需要位选择**——网表里它就是一条 4 位线,
  没有 struct 形状要穿透,这一点写进了族注释。
- [x] **地址轴延伸(1g 群组 (b) 模板),仅当声明支撑**:written **5**
  (`isa_comb_s_{add,addi,sub,mul,lui}_int_no_addr`),**不写 2**
  (`S_LD_INT`/`S_ST_INT` —— 它们钉住的 `LD_INT`/`ST_INT` **本来就访存**,
  声明不给地址值,写"不得带地址"是把钉住反着用;与 `S_LD_FP`/`S_ST_FP` 在
  群组 (b) 的处置同型)。
- [x] **1g "前置条目未写"处置已更新**:`docs/benchmark-coverage.md` 轴 2 表里
  `S_*_INT` 那格改为"2026-08-03(1h)已解除:written 5 / 不写 2",原文保留
  删除线标注;整数操作数半边(`gp_*`)维持不变。1g 那段
  "WHY THE SCALAR-INTEGER OPCODES GET NO ADDRESS ENTRY" 的注释**一字未改**
  ——它写的条件就是本轮满足的那个条件,新块 (b2) 明说它"stands unchanged"。

### 计数对账

| 文件 | 执行前 | 新增 | 执行后 |
|---|---:|---:|---:|
| `coral-npu/spec/rvvcore_spec.sv` | 33 | **+19** | **52** |
| `PLENA_full/spec/plena_spec.sv` | 191 | **+12** | **203** |
| 全库(含三个夹具与 ext 批) | **488** | **+31** | **519** |

### 既有 488 条逐字节核对(开工前 dump / 交货后 check)

哈希取**精确字节跨度**(从标签到收尾分号,**不做空白归一**),所以连重排缩进
都会被判为 changed。

```text
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=191 current=203 preserved=191 added=12
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=210 current=210 preserved=210
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=33 current=52 preserved=33 added=19
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=21 current=21 preserved=21
TOTAL baseline=488 current=519 preserved=488 mismatch=0
```

无 `changed`、无 `LOST`。

### 静态复核(只读脚本,非跑动)

```text
rvvcore_spec.sv  properties=52  labels-unique=true  duplicate-bodies=0
                 without-semantic_class=0  paren-balance=0
                 interface-protocol 11 / illegal-encoding-inertness 10 /
                 instruction-legality 9 / reset-behaviour 8 /
                 configuration-legality 7 / operand-addressability 3 /
                 execution-state-sequencing 3 / storage-discipline 1
                 modality: assert 38 / assume 14
plena_spec.sv    properties=203 labels-unique=true  duplicate-bodies=0
                 without-semantic_class=0  paren-balance=0
                 instruction-legality 85 / interface-protocol 42 /
                 operand-addressability 33 / reset-behaviour 22 /
                 execution-state-sequencing 14 /
                 illegal-encoding-inertness 5 / configuration-legality 2
                 modality: assert 185 / assume 18
跨文件:全库 519 条标签零碰撞、去空白 body 零跨文件重复。
```

### 留给 Leiqi 的三件

1. **k60(Zve32x 浮点 funct3 列)要不要写、写成哪一种**——写成 assume 会削弱
   既有的 `rvvcore_zve32x_no_fp_writeback`(E5 保护的条目之一),按 E1 先例
   需要裁定;写成 assert 缺"谁上报"的条款。
2. **九条 vstart 条目**已按 E5 先例照写、预知会被证否;若希望它们不进证明轮的
   失败列而单独成一张"conformance finding"表,请示下——**一个根因、九条条款**
   这句话建议原样进论文。
3. **k44 的自限**(五列 **131** 个空格只写五个代表)是本轮唯一"可写而没写"的量,
   理由已入档;若论文需要"顶层可枚举 131 条环境义务"这个数,展开是机械的。
   **131 是本轮重新推导的**,不是引 1f 的旧数:5 列 × 64 个 funct6 格 = 320 格,
   占用 189 格(与 decode 映射族逐格一一对应),320 − 189 = **131**。
