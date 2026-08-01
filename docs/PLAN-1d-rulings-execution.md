# 计划 1d:五项裁定的落地 + 收口批次

2026-08-01 Leiqi 逐题裁定(过程见 git 历史)。执行 = 一个 Opus 5 job;
完成后 opus5-high review job;过了主会话提交。规则照 `Agent.md`。

**执行状态:六项 E 全部落地,收口批次三条命令各跑一次,实测数字见各项下的
「实测」行与文末三张表。工作树未提交(照 Agent.md 第 11 条)。**

## 裁定执行项

### ~~E1(裁定 1)coral decode 的 LMUL 两条:注记降级 + 架构版新增~~ **已完成**

- `coral_valid_lmul_supported`、`coral_vadd_group_alignment` **本体不动**,
  出处注记改:它们检查的是 coral 化简后的**有效** LMUL(inst[5:3],
  REDUCE_LMUL=1),出处从"§3.4.2 直引"降为 design-declared(引
  RvvFrontEnd.sv:250/254),§3.4.2 只作背景引用。
- **新增两条架构版**(选 inst[2:0] = lmul_orig = 架构 vtype.vlmul):
  `coral_valid_lmul_supported_arch`、`coral_vadd_group_alignment_arch`,
  引 §3.4.2,independence=true;alignment 的 vd 低位照 C0 修正后的推导
  (inst[62] / [63:62] / [64:62])。decode 19→21。

**实测**:`benchmark/coral-npu/spec/decode_ari_spec.sv` **19 → 21 条**
(抽取核对:`preserved=19 added=['coral_vadd_group_alignment_arch',
'coral_valid_lmul_supported_arch']`,既有 19 条哈希一字未变);两条既有条目
只改注释块——`evidence_origin: design-declaration`、
`evidence_locator: RvvFrontEnd.sv:250,254`、`evidence_independence: false`,
并写明"化简后是弱化"的具体形态(架构 LMUL=8 而 vl 把有效 LMUL 降到 2 时,
这里只查 vd 偶数)。架构版位段:`inst[2:0]` 选 LMUL(001/010/011),
vd/vs1/vs2 低位照 C0 推导原样搬用(`inst[62]` / `[63:62]` / `[64:62]`,
`inst[70]` / `[71:70]` / `[72:70]`,`inst[75]` / `[76:75]` / `[77:75]`)。
spec 文件头补 `arch_state` 逐位表(vill[29] / vl[28:21] / vstart[20:14] /
ma[13] / ta[12] / xrm[11:10] / xsat[9] / sew[8:6] / lmul[5:3] /
lmul_orig[2:0],合 30 = 声明宽度)与"要害一条",与 `rvvcore_spec.sv` 头注释
同文,读者可自核。分类:两条 lmul 进 `configuration-state-legality`,
alignment 两条留 `operand-addressability`。
**限度(照实报)**:decode 是次级边界,本批**未跑**(授权只含 tinytpu 一跑;
且照 config.mk 的警告,跑它会覆盖顶层的产物/日志),所以这 21 条尚未过
frontend——新增两条的形状与相邻既有条目逐字同构,风险在"未验"而非"已知有问题"。

### ~~E2(裁定 2)tinytpu 两条修正(均已获准动既有/本批文本)~~ **已完成**

- `tpu_empty_weight_cmd_quiet` **改写**:观察 `pe_enabled == 2'b00`
  ("空权重命令不得使能阵列"——设计真正承诺且可证的事);原"无脉冲"
  预期在 coverage 记为设计发现(脉冲空发,unified_buffer.sv:185)。
- `tpu_empty_input_cmd_quiet` **补守卫** `##1 !ub_rd_start_in`,与同轮
  accepted 姊妹条同形,注释引姊妹条的解释。

**实测**:两条本体改动,`tpu_spec.sv` 条数不变(20),其余 18 条哈希不变。

- `tpu_empty_weight_cmd_quiet`:观察物改为
  `u_dut.systolic_inst.pe_enabled == 2'b00`(网表里 `pe_enabled` 是
  `\systolic$tpu.systolic_inst` 内的 `reg [1:0]`,design.v:4820),命令后
  `##2` 检(缓冲第一拍寄脉冲与载荷 unified_buffer.sv:181-188,阵列第二拍寄
  使能 systolic.sv:141-153)。**前件窄化为「空间维为零」**
  (`(transpose && row==0) || (!transpose && col==0)`),与同文件
  `tpu_systolic_shape_fits` 同形:进阵列的载荷是
  `ub_rd_col_size_out = transpose ? row_size : col_size`
  (unified_buffer.sv:186-187),不窄化则 (transpose=0, row=0, col=2) 这种
  **时间维**为零的命令会让 `pe_enabled = 2'b11` 而假证否。落地:1 条
  (在 `tpu` 顶层;它同时命名 UB 的命令口与阵列内部使能,没有哪个子模块两者都有)。
- `tpu_empty_input_cmd_quiet`:前件加 `##1 !ub_rd_start_in`、后件 `##2` 改
  `##1`,**被检的拍不变**(命令后第二拍),与 `tpu_input_cmd_is_accepted` /
  `tpu_weight_cmd_is_accepted` 逐字同形。落地:2 条(`tpu`、
  `unified_buffer$tpu.ub_inst`,depth 2),与姊妹条一致。
- 验收跑 `excluded = []`——**frontend 零拒收**,两条改写后的性质都能转换。

### ~~E3(裁定 3)coral 正典边界 = 顶层;decode 降为次级~~ **已完成**

- config.mk 默认已是顶层,不动;BENCHMARK.md 写明:coral 的芯片表**只有
  顶层**;decode 是次级诊断视图(照 PLENA 子模块夹具先例),不进表、
  跑它自行归档。D1 那行维持"作废,不引用"。Makefile 不动。

**实测**:`benchmark/BENCHMARK.md` 的 "The other subjects" 表改为
top/intent/类 三列(coral-npu = `RvvCore` / 32 / 10 类,tiny-tpu = `tpu` /
20 / 6 类),并新增一段写明:芯片表只有顶层;decode(21 条)是**次级诊断
视图**,位置同三个 PLENA 子模块夹具,价值在条款可逐字段核对、不在传播;
跑它的人先自行归档产物与日志(两者按 BENCH 命名,后跑覆盖先跑);
`scripts/table.py` 只读 TOP 对应的那份 spec,机制上保证它不进表。
顺手把 Units 表里 PLENA_full 的 81 改成实测 112。
`config.mk` 与 `Makefile` **一字未动**(`git status` 可核);
PLAN-1c C1 表里 decode 那行的"作废,不引用"原样保留。
`docs/benchmark-coverage.md` 的 decode 节标题同步为 `… → 19 → 21 条`,并在
节首写明"次级诊断视图,不进芯片表"。

### ~~E4(裁定 4)新立 `configuration-state-legality`(16→17 类)~~ **已完成**

- TAXONOMY.md 加修订记录:运行时配置态合法性独立成类,对参照系 R2
  贴合度**高**;PLENA 的 `build-configuration-legality`(编译期)留原类,
  两类的区别一句话写清。
- coral 两份 spec 里所有运行时配置态条目(vill/vsew/lmul/vl 族)的
  `semantic_class` 迁到新类——**只动 semantic_class 注释行,性质本体
  一字不动**;coverage 文档的 kind 表同步。

**实测**:`benchmark/TAXONOMY.md` 加"修订 2026-08-01(二)"节:新类贴合度
**高**,一句话区别 = "前者约束设计**运行时持有并广播的一个状态值**(一条
vsetvl 就能换掉),后者约束**这份 build 编译进来了什么**(要换得重新综合)";
A 表 `build-configuration-legality` 那行加一句指向修订二,**条数与贴合度不变**
(PLENA 冻结的 157 条一字不动)。

迁移逐条(**只动/加 `semantic_class:` 注释行**,本体哈希全部保持):

| 文件 | → `configuration-state-legality` | 留 `build-configuration-legality` |
|---|---|---|
| `decode_ari_spec.sv` | `coral_vill_rejects_arithmetic`、`coral_valid_vsew_defined`、`coral_valid_lmul_supported`、`coral_valid_lmul_supported_arch`(E1 新增)、`coral_vl_within_build_max` = **5** | `coral_zve32x_no_fp_decode`、`coral_zve32x_no_sew64_decode` = **2** |
| `rvvcore_spec.sv` | `rvvcore_published_vill_zeroes_vtype`、`rvvcore_vcsr_vill_zeroes_vtype`、`rvvcore_published_vsew_defined`、`rvvcore_published_vlmul_supported`、`rvvcore_published_vl_within_vlmax` = **5** | `rvvcore_zve32x_no_sew64_published`、`rvvcore_zve32x_no_fp_writeback` = **2** |
| PLENA | — | `isa_v_ele_op_available`、`isa_decode_v_ele_op_available`(**未迁**,表里仍是 2) |

零遗漏的判据:两份 spec 的该节里 **每一条 property 都带自己的
`semantic_class:` 行**(不靠数到哪个 banner),因为 `table.py` 的读法是
"一条 `semantic_class:` 行管到下一条为止";这样人读与脚本读同一个答案。
`rvvcore_spec.sv` 节注释里"类名沿用+裁定请求未决"那段已改写成裁定结果;
`decode_ari_spec.sv` 的节 banner 保留 build 类(它的散文讲的正是 fp_decode
那条),并加一段说明"本节住着两类"。coverage 文档三处 kind 表与
c13–c17 的裁定请求段同步(请求段划掉 + 记裁定结果)。
实测分类(`table.py` 读出):coral 顶层 5 + 2、decode 5 + 2。

### ~~E5(裁定 5)两条"预知证否"性质保留~~ **已完成**

- 文本零改动;coverage 里记裁定("不成立也是成果;spec 三环节已验对")。

**实测**:`rvvcore_reset_no_inst_accept`、`rvvcore_published_vill_zeroes_vtype`
两条哈希不变(见核对输出 `rvvcore_spec.sv preserved=32`)。
`docs/benchmark-coverage.md` 的 coral 顶层归因段后加"裁定 E5"段,记两条理由:
(1) 不成立也是成果——两条各自指着 `RvvFrontEnd.sv:107-110` 与 `:236-242`
的具体行,一条对着 §3.4.4 的 shall,删掉等于把发现藏起来;(2) spec 的三个
环节(应许句 / 出处 / 绑定)都已验对,证否发生在第四环节即**证明**,证明轮
拿到反例按"实现疑似违背标准"记(PLAN.md §4 第 5 条已挂 vill 那条),不回头
改 spec。

### ~~E6(前案排队)table.py 两 bug 一并修~~ **已完成**

- `kinds()` 只读该 benchmark **config.mk 里 TOP 对应的那份 spec**
  (一举排除 ext_* 混入与嵌套边界相加两个 bug);
- 补红线:spec 里有性质而 kinds 映射不到的,报错而不是静默跳过
  (旧 constraint_table.py 的"表不再穷尽即报错"精神)。

**实测**:新增 `boundary(bench)`——读 `config.mk` 的 `TOP`,在
`spec/*.sv` 里找**唯一**声明该模块的文件(`^\s*module\s+<TOP>\b`),不唯一
即报错;`kinds(path)` 改成只读这一份,且**性质头上没有 `semantic_class:`
行就抛 `Ledger`**(`main()` 捕获、打印 `LEDGER: …`、退出码非零、不吞行)。
表头改 `# <bench> (top = <TOP>)`,表尾加一行"kinds 读自哪份 spec / 同一设计
的另一个边界是另一张表,并排,永不相加"。

两个 bug 的修前/修后(intent 列):

| benchmark | 修前 | 修后 | 原因 |
|---|---:|---:|---|
| PLENA_full | 116 | **112** | `ext_20260801_spec.sv` 的 4 条不再混入(它是独立 top、独立跑) |
| coral-npu | 51 | **32** | 顶层 32 与嵌套 decode 19 不再相加(Agent.md 第 7 条) |
| 其余四个 | 不变 | 不变 | 每个 benchmark 只有一份 spec |

红线实测(临时文件,不入库):无 `semantic_class:` 的性质 →
``LEDGER: …: property `p_orphan' carries no `semantic_class:' line; a table
that drops it is no longer exhaustive over the corpus``;缺 config.mk →
`LEDGER: …: no config.mk, so no declared boundary`。
修后 112 与 32 与两份 spec 的实际条数逐类对得上(PLENA_full 十一类
22/17/14/14/14/9/6/5/5/4/2 = 112,与 coverage 文档的 "20+2、11+6、8+6…"
逐格相符)。

## 收口批次(同一 job,授权如下)

1. ~~`make test` 一次~~ **已跑,`42 of 42 cases as expected`**(E2 改的是
   benchmark 侧,例数如预期未动)。
2. ~~**tinytpu 验收跑一次**~~ **已跑**(`make run BENCH=tiny-tpu`,0.73s):
   **52 full、2 partial、1746 blocked;54/54 round-trip**;
   24 assert + 30 assume;产物 **90 份 module spec**(52 equivalent、
   6 design-stated、2 partial、1458 notice);`excluded = []`(frontend
   零拒收)。**20 条全部落地**(逐条至少一处 full);E2 两条:
   `tpu_empty_weight_cmd_quiet` 落 1 处(`tpu`)、
   `tpu_empty_input_cmd_quiet` 落 2 处(`tpu`、`unified_buffer$tpu.ub_inst`,
   depth 2,与姊妹条一致)。
3. **coral 顶层不必重跑**:E1/E4 只改注释与 decode 文件,顶层落地不变;
   盘上 20:43 的顶层产物/日志仍有效。**已核**:`rvvcore_spec.sv` 的 32 条
   本体哈希全不变,只加了 `semantic_class:` 注释行;下表 coral 一行的
   55 equivalent / 40091 notice 与 PLAN-1c C1 记的实测完全一致。
4. ~~`make table`(修复后的)~~ **已跑一次**(6.1s,六个 benchmark 全出;
   三芯片表见下,三个 PLENA 夹具的表照出不引用)。
5. ~~全程逐字节核对纪律~~ **已核**,输出见下。

### 逐字节核对(抽取:label + assert/assume property 语句,去注释、归一空白、逐条 SHA1)

```text
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=112 current=112 preserved=112
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=19 current=21 preserved=19 added=['coral_vadd_group_alignment_arch', 'coral_valid_lmul_supported_arch']
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=32 current=32 preserved=32
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=20 current=20 preserved=18 changed=['tpu_empty_input_cmd_quiet', 'tpu_empty_weight_cmd_quiet']
TOTAL baseline=216 current=218 preserved=214 changed=2 added=2 removed=0
```

**唯二 changed 是 E2 获准改写的两条,唯二 added 是 E1 授权新增的两条;
其余 214 条(六个 benchmark 八份 spec)逐字节不变。** 基线取自本 job 开始时
的工作树(= HEAD `83b75cb`,当时工作树只多一份未跟踪的本文件)。

复现方法(review 可独立跑):对每份 `benchmark/*/spec/*.sv`,先去掉
`/* */` 与 `//` 注释,再用 `([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property`
定位,从 label 取到**括号深度为 0 的第一个 `;`**,把空白归一为单空格后
逐条 SHA1;基线一侧用 `git show 83b75cb:<path>` 取同一份文件即可。

### 三芯片第一轮表(`make table`,2026-08-01)

**三张表并排,永不相加**(Agent.md 第 7 条);equivalent/partial 数的是
**落地**(property × instance),intents 数的是 property,列间不共分母。

#### PLENA_full(top = plena_spec,112 条)

| kind | intents | equivalent | partial | notices |
|---|---:|---:|---:|---:|
| reset-behaviour | 22 | 83 | 0 | 48317 |
| transaction-legality | 17 | 61 | 0 | 66936 |
| encoding-legality | 14 | 68 | 22 | 55084 |
| execution-state-sequencing | 14 | 38 | 12 | 49901 |
| issue-exclusivity | 14 | 70 | 28 | 55076 |
| interface-handshake | 9 | 33 | 0 | 35436 |
| payload-stability | 6 | 20 | 0 | 23626 |
| field-dependency | 5 | 35 | 20 | 19650 |
| illegal-encoding-inertness | 5 | 11 | 4 | 19690 |
| operand-addressability | 4 | 23 | 5 | 15736 |
| build-configuration-legality | 2 | 11 | 3 | 7868 |
| **total** | **112** | **453** | **94** | **397320** |

(日志是 2026-08-01 20:27 那次整芯片跑,未重跑;453+94 与 547/547 round-trip
的记录一致。)

#### coral-npu(top = rvvcore_spec,32 条)

| kind | intents | equivalent | partial | notices |
|---|---:|---:|---:|---:|
| reset-behaviour | 8 | 15 | 0 | 8811 |
| interface-handshake | 6 | 11 | 0 | 7819 |
| **configuration-state-legality** | 5 | 10 | 0 | 6515 |
| payload-stability | 4 | 6 | 0 | 5214 |
| execution-state-sequencing | 3 | 3 | 0 | 3912 |
| build-configuration-legality | 2 | 3 | 0 | 2607 |
| encoding-legality | 1 | 2 | 0 | 1303 |
| field-dependency | 1 | 2 | 0 | 1303 |
| illegal-encoding-inertness | 1 | 2 | 0 | 1303 |
| port-conflict-freedom | 1 | 1 | 0 | 1304 |
| **total** | **32** | **55** | **0** | **40091** |

(日志是 20:43 那次顶层跑,未重跑;E4 的新类在这张表里第一次出现。嵌套
decode 边界**不在此表**,它是次级诊断视图。)

#### tiny-tpu(top = tpu_spec,20 条)

| kind | intents | equivalent | partial | notices |
|---|---:|---:|---:|---:|
| reset-behaviour | 6 | 15 | 0 | 237 |
| encoding-legality | 3 | 15 | 0 | 255 |
| interface-handshake | 3 | 5 | 0 | 265 |
| operand-addressability | 3 | 6 | 0 | 264 |
| payload-stability | 3 | 8 | 2 | 260 |
| illegal-encoding-inertness | 2 | 3 | 0 | 177 |
| **total** | **20** | **52** | **2** | **1458** |

(本批新跑,E2 改写后的首跑。)

三个 PLENA 子模块夹具的表也一并生成(systolic 9/111/0/555、mcu 11/17/0/12403、
fp_sfu 9/21/0/537),**它们是工具夹具、不是芯片**,与上面三张不并列、不相加。

## review(opus5-high job,执行 job 交货后)

照 PLAN.md §0 清单,外加:E1 架构版位段逐位核;E2 改写语义对
unified_buffer.sv 行为;E4 迁移零遗漏(运行时条目全迁、build 条目未迁);
E6 用 PLENA_full(112)与 coral(顶层 32)对表验证;裁定 5 两条的绑定
作正式复核记录。verdict COMMIT-READY 后主会话提交。

**留给 review 的三个已知点(执行侧自陈)**:

1. **decode 边界本批未跑**(授权外),E1 新增两条尚未过 frontend;要跑须先
   归档顶层的 `Result/coral-npuSpec` 与 `log/coral-npu`。
2. **E2 第一条的前件被窄化**为"空间维为零"。裁定原文只指定观察物
   (`pe_enabled == 2'b00`),前件是执行侧按"设计真正承诺且**可证**"的那半
   句话定的:不窄化则 (transpose=0, row=0, col=2) 会假证否。若 Leiqi 要的是
   "任一维为零"的更宽前件,那它就是**又一条预知证否**的条目,请裁。
3. **`table.py` 的 `semantic_class:` 覆写是「管到下一条为止」而不是「只管
   紧接的一条」**(代码如此,docstring 原文写的是后者;本批把 docstring 改
   成与代码一致)。为免歧义,coral 两份 spec 的相关节里每条 property 都带了
   自己的 `semantic_class:` 行,两种读法结果相同。
