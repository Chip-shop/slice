# PLENA 的 arch intent 对行业参照系的归类

PD2-20260801-028 §2。术语按 结论.md 修订 #8:**intent** = 工具输入(架构师层
SVA),**constraint** = 逐模块生成物。冻结的 157 条是 PLENA 的 **arch intent
条目**,分 16 个 class;class 与 semantic_domain 是两回事,本文只用 class。

**类型学用章级,例证用条款级。** 参照系 v0 取 RVV v1.0 的章级类型八种
(PD2-028 §2 所列),下文称 R1–R8:

| | 参照系类型 | RVV 章 |
|---|---|---|
| R1 | 指令编码合法性 | §5 格式 / 保留编码 |
| R2 | 配置状态合法性 | §3.4 vtype/vill、§6.3 vl 约束 |
| R3 | 寄存器/操作数合法性 | §4 LMUL 对齐、§5.2、重叠规则 |
| R4 | 掩码语义 | §5.3、§15 |
| R5 | 访存寻址与对齐 | §7、§8 |
| R6 | 逐操作数值语义 | §10–§16 |
| R7 | 非法/保留编码行为 | vill、reserved |
| R8 | 内存一致性 | §9 |

157 条在三段表里各出现一次:**A 表 53 条、B 表 104 条**,合计 157。

### 修订 2026-08-01(Leiqi 裁定,结论.md 修订 #9)

**参照系扩为多手册:RVV v1.0 + IEEE 754 + OCP MX。** `numeric-format` 12 条
自 B 表迁入 A 表,`reference_type = I1`。

**迁移时发现的一处必须披露的精度问题。** 这 12 条的形状是
`data_a[10:5] != 6'h3F`(指数全 1 → 排除 Inf/NaN)与
`exp != 0 || mant == 0`(排除次正规)。**约定来自 IEEE 754 的编码方案**
(指数全 1 编码 Inf/NaN;指数为零而尾数非零为次正规),**但格式本身是设计
自定义的 1+6+5**(`precision.svh:36-37`,`V_FP_EXP_WIDTH=6`、
`V_FP_MANT_WIDTH=5`),既不是 IEEE 交换格式,也不是 MX 块格式。

所以 I1 的权威覆盖的是**编码约定**,不是格式。把这 12 条整批标成
"IEEE754 + OCP MX" 会不准确:它们与 MX 块结构无关(MX 在 PLENA 里另有
`mx_fp_*` 一族,不在这 12 条内)。

**未决:条款号无法核对。** `RelatedWork/` 只有 `riscv-v-spec-1.0.pdf`,
**没有 IEEE 754 与 OCP MX 文档**。RVV 的 §18.2 之所以能逐字引用,正因为手册
在库里。在这两份文档入库之前,I1 的 `evidence_locator` 只能写到"IEEE 754
特殊值与次正规编码约定"这一层,**条款号留空而不是凭记忆填**——凭记忆的条款号
是不可核引用,与本项目 provenance 的全部主张相抵触。**请按 RVV 的先例把两份
文档放进 `RelatedWork/`。**

`constraints.tsv` 已加 `reference_type` 列,逐条落位,脚本照旧强制全覆盖。
(2026-08-01 后续:tsv 已废,`reference_type` 与其余四字段随迁至各 spec 的
kind section 注释,见 `BENCHMARK.md`。)

### 修订 2026-08-01(二,Leiqi 裁定):新立 `configuration-state-legality`(16 → 17 类)

**运行时配置态合法性独立成一类,对参照系 R2 的贴合度是「高」。** R2
(§3.4 vtype/vill、§6.3 vl 约束)说的是**机器在运行中携带、并且会重新发布
出去的架构状态**是否合法。此前 12 类里没有这一格,只有 PLENA 那格**编译期**
的 `build-configuration-legality`;当时的处置是"同名不同物,归入但必须披露
差异",贴合度按下方 A 表记为**低**。coral-npu 是第一颗真的携带运行时向量
状态的芯片(vill/vsew/vlmul/vl 经 `config_state` 与 `vector_csr` 两条通道
广播过芯片边缘),这一格因此有了真实住户,不再是借住。

**两类的区别一句话**:`configuration-state-legality` 约束的是设计**在运行中
持有并广播的一个状态值**(一条 vsetvl 就能换掉它);
`build-configuration-legality` 约束的是**这份 build 编译进来了什么**(要换它
得重新综合)。前者的合法性由 ISA 手册的 vtype 条款定,后者由 profile 或宏
定义定。

| 类 | 对 R2 贴合度 | 谁在里面 |
|---|---|---|
| `configuration-state-legality`(新) | **高** | coral 顶层 5 条(k20–k24:vill×2 通道 / vsew / vlmul / vl)+ coral decode 边界 5 条(c3b vill、c13 vsew、c14 与新增的 c14-arch lmul、c15 vl) |
| `build-configuration-legality`(原) | 低(对 R2) | PLENA 的 `isa_v_ele_op_available` 与 `isa_decode_v_ele_op_available`(MAMBA 宏门控)+ coral 两边界各 2 条 Zve32x profile 条目(无 FP 译码/写回、无 SEW=64) |

**PLENA 冻结的 157 条不因此改动一个字**:它那一条仍在
`build-configuration-legality`,A 表该行的条数与贴合度按当时口径原样保留。
新类只影响 2026-08-01 之后写的 coral 两份 spec——**只迁 `semantic_class`
注释行,性质本体一字未动**,逐字节核对输出在
`docs/PLAN-1d-rulings-execution.md`。

### 修订 2026-08-02(三,Leiqi 裁定):**17 类合并为 9 类**

17 格里有若干格是同一个参照系答案的不同粒度切片(R1 一格被切成三份,R2 一格
被切成两份,T 侧的接口惯例被切成四份、存储惯例被切成三份)。切得越细,读者
越要靠背表才能读懂一张 kind 表,而**类型学本身要回答的问题只有一个:这条
intent 的合法性由谁定**。故合并到 **9 类**。

#### 硬约束:**永不跨 R/T 边界合并**

R 侧 = 合法性由**外部 ISA / 标准手册的参照系**定(R1–R8、I1);
T 侧 = 合法性由**行业 RTL 交付惯例**定(T-\*)。这条边界是整个类型学的论点
所在——"哪些 intent 有手册可依、哪些没有"——**任何合并都不得跨越它**,否则
A 表 / B 表的划分就失去意义。9 类因此是 **R 侧 5 类 + T 侧 4 类**。

#### 完整映射表(17 → 9)

| 侧 | 新类(9) | 由哪些旧类合并(17) | 参照系 | 合并理由 |
|---|---|---|---|---|
| R | `instruction-legality` | `encoding-legality`、`field-dependency`、`issue-exclusivity` | **R1** | 三者的参照系答案完全同一格(R1 指令编码合法性),区别只是**在编码的哪一层**说:整字段枚举 / 字段间依赖 / 已译码包上的互斥。粒度差异保留为 subclass |
| R | `configuration-legality` | `build-configuration-legality`、`configuration-state-legality` | **R2** | 同为 R2。**构建期 / 运行期的区分是本项目的真发现,不作废**——它降级为 subclass 继续逐条可读,A 表两行的贴合度(低 / 高)照旧成立 |
| R | `operand-addressability` | (不变) | R3 | 独占 R3,无可并者 |
| R | `illegal-encoding-inertness` | (不变) | R7 | 独占 R7,且它是**否定式**陈述(非法编码不得有副作用),与 R1 的肯定式陈述不是一回事,不并入 `instruction-legality` |
| R | `numeric-format` | (不变) | I1 | 权威在另一份手册(IEEE 754 编码约定 / OCP MX),见修订 2026-08-01 |
| T | `interface-protocol` | `interface-handshake`、`payload-stability`、`transaction-legality`、`response-causality` | T-handshake / T-payload / T-transaction / T-causality | 四者都是**同一条链路上的总线契约**:何时可发、发出后载荷不得变、事务字段合法、响应必有请求。任一条总线规范(AXI / TileLink)都把它们写在同一章 |
| T | `storage-discipline` | `access-well-formedness`、`port-conflict-freedom`、`writeback-consistency` | T-access / T-portconflict / T-writeback | 三者都是**存储阵列端口的使用纪律**:请求良构、多口不冲突、写回一致。旧三格各只有 1–5 条,单独成类无信息量 |
| T | `reset-behaviour` | (不变) | T-reset | 现存最大的 T 侧族,自成一格 |
| T | `execution-state-sequencing` | (不变) | T-pipeline | 流水线冒险互锁,与接口契约、存储纪律都不是一回事 |

**`reference_type` 一行未改**:9 类之下,每条 intent 仍逐条带自己的
R1–R8 / I1 / T-\* 归属。类型学变粗了,参照系归属没有。

#### subclass 约定

merge 掉的 12 个旧类名**不作废,降级为 subclass**。凡属四个合并类之一的条目,
其 `semantic_class:` 行下方紧跟一行

```
    // semantic_subclass:     <合并前的旧类名>
```

写法与其余 `// field: value` 行同列对齐;**未合并的五类不写 subclass 行**
(没有可写的东西,写了反而暗示存在一个不存在的细分)。banner 管辖处写在
banner 上,存在逐条覆盖处写在逐条上——与 `semantic_class` 的管辖规则完全一致,
`scripts/table.py` 的 `kinds()` 不读 subclass 行,故表按 9 类出。

合并当天(2026-08-02)对全部 live spec 执行,**性质本体逐字节未动**:488 条
性质全部 byte-identical,0 changed / 0 lost / 0 added。核对输出与逐文件计数在
`docs/report.md` 第九节。`benchmark/PLENA_retired/` 未动。

#### 历史记录一律保留旧名

本文件下方的 A / B / C 三张表,以及 `docs/benchmark-coverage.md`、
`docs/PLAN-*.md`、`docs/report.md` 第八节以前的各节,**全部保留合并前的 17 类
名称,作为历史记录不改写**。读这些文档时按上表换算。唯一的现行权威口径是
上表与 `docs/report.md` §8.1。

---

## A 归入表 —— 能归进参照系的 6 类,41 条

| class | 条数 | 归入 | 贴合度 | 代表 intent 条目 |
|---|---|---|---|---|
| `encoding-legality` | 10 | **R1** | 高 | `isa_opcode_defined`:主类别字段必须落在已定义枚举内 |
| `field-dependency` | 11 | **R1** | 高 | `isa_update_v_needs_vector`:修饰字段只在它所修饰的操作出现时有效 |
| `illegal-encoding-inertness` | 2 | **R7** | 高 | 非法编码不得产生副作用 |
| `issue-exclusivity` | 10 | **R1** | 中 | `isa_matrix_alone`:同一拍不得同时发两类执行操作。RVV 由"一条指令一个操作"的格式隐含,PLENA 写在**已译码包**上,故是 R1 在译码后形态上的表达 |
| `operand-addressability` | 7 | **R3** | 高 | `msram_raddr_in_range`:地址落在 `MATRIX_SRAM_DEPTH` 内,对应 RVV 的寄存器号合法 |
| `build-configuration-legality` | 1 | **R2** | **低** | RVV 的 vtype/vill 是**运行时**配置状态;PLENA 只有**构建期**参数合法性。同名不同物,归入但必须披露此差异。**2026-08-01 裁定**:运行时那一半已独立成 `configuration-state-legality`(见上方修订二),本行仍是编译期的那一半,条数与贴合度不变 |

`access-well-formedness`(5 条)一度考虑归 R5。**未归入**:R5 是"向量访存的
寻址模式与对齐",PLENA 这 5 条是 SRAM 端口请求的良构性(req/we/addr 的组合
合法),属接口惯例而非寻址模式,见 B 表。

---

## B 新类型表 —— 归不进的 10 类,116 条

每类一句"为什么 ISA 手册不含此类"。共同的根由是:**ISA 手册规定的是
指令的意义,不是模块之间怎么接线、怎么复位、怎么互锁**。

| 建议类型名 | class(条数) | 前人基础 | 为什么 ISA 手册不含 |
|---|---|---|---|
| **T-reset** 复位行为 | `reset-behaviour`(45) | 经典同步复位惯例;设计自身 header | ISA 定义的是复位后的**架构状态**(如 RVV 的 vill=1),不定义复位期间各模块输出该是什么。后者是 RTL 交付约定 |
| **T-handshake** 握手协议 | `interface-handshake`(6) | AMBA AXI-Stream;OCP MX | 手册假定指令已到达;valid/ready 的时序是总线规范的事 |
| **T-payload** 载荷稳定性 | `payload-stability`(13) | AXI-Stream:VALID 期间 payload 不得改变 | 同上,且这是**信号级**约定,ISA 的粒度是指令 |
| **T-transaction** 事务合法性 | `transaction-legality`(11) | TileLink(设计自带 `TileLink_Lib`);AMBA | 手册的 §9 只管**一致性语义**,不管某一具体总线的事务字段合法性 |
| **T-access** 访问良构性 | `access-well-formedness`(5) | SRAM 访问惯例 | 存储阵列端口的请求组合合法性,在 ISA 之下一层 |
| **T-pipeline** 执行状态时序 | `execution-state-sequencing`(21) | 经典 in-order 流水线冒险互锁 | ISA 定义**顺序语义**,流水线是实现选择;冒险互锁是实现必须自证的东西 |
| **T-portconflict** 端口冲突自由 | `port-conflict-freedom`(1) | 经典多口存储冲突 | 同上 |
| **T-causality** 响应因果 | `response-causality`(1) | 经典请求-响应因果 | 同上 |
| **T-writeback** 写回一致 | `writeback-consistency`(1) | 经典写回 | 同上 |
| **T-numformat** 数格式语义 | `numeric-format`(12) | IEEE 754;**OCP MX**(microscaling) | RVV 有 §13 浮点,但 **Zve32x profile 明确不含浮点**;而 MX 块浮点根本不在 RVV 里,它的权威是 OCP MX 规范。故此类的参照系不是 RVV 而是另外两份标准 |

**T-numformat 的定位值得单独说**:它不是"手册没有这类",而是"**这一类的权威
在另一份手册**"。若参照系将来扩成多手册(RVV + IEEE 754 + OCP MX),它应从 B
表迁入 A 表。这是参照系 v0 的一个已知边界,建议记入修订。

---

## C 缺口表 —— 参照系有、PLENA intent 未覆盖

**这些数字是清单,不是承诺,不进任何论文表。**

| 参照系类型 | PLENA 架构里有对应物吗 | 现状 | 候选条目数 | 工作量 |
|---|---|---|---|---|
| **R4 掩码语义** | **有,但只在编码里** | `operation.svh:167` 声明 `C_SET_V_MASK_REG = 6'h2E`,而**整个 RTL 里零引用**。`vector_sram_spec` 里的 mask 是 SRAM 字节写掩码,不是向量谓词掩码 | **0** | 见下 |
| **R8 内存一致性** | **有** | HBM + TileLink 双通道;现有 11 条 `transaction-legality` 覆盖事务字段合法性,**不覆盖跨通道的序** | 3–5 | 中(需先确定设计承诺什么序) |
| **R6 逐操作数值语义** | 有 | 12 条 `numeric-format` 只管**格式**,不管"某操作算出什么" | — | **标不适用**:数值语义在执行单元里,超出 ISA-合法性边界(PD2-003 红线) |
| **R2 配置状态合法性(运行时)** | **无** | PLENA 无运行时 vtype/vill 等价物,配置在构建期定死 | — | **标不适用**,理由:架构里没有这个状态 |
| **R3 寄存器重叠规则** | **无** | `DEPTH = 1 << FIELD_WIDTH`,寄存器号在编码上不可能越界;RVV 的 LMUL 对齐/重叠约束无对应物 | — | **标不适用**,理由:编码上不可发生 |
| **R5 访存寻址模式** | 部分 | 无 RVV 式 unit-stride/strided/indexed 模式族 | — | **标不适用**:寻址模式族是 RVV 的向量访存设计,PLENA 用的是直址 SRAM |
| **R1 / R7** | 有 | 已覆盖,见 A 表 | — | — |

### R4 是本表唯一的真缺口,而且它本身是一个发现

`C_SET_V_MASK_REG` 被声明为合法主类别编码之一,却在 RTL 里没有任何实现。为它
写 intent 条目会落进两种结局之一,**两种都要报**:

- 写"该操作码合法" → 与 `isa_v_ele_op_available` 同型的**空洞/过宽**问题
  (那一条正是因为承认了两个无实现的操作码才被补写出来的);
- 写"该操作码不应被发出" → 这是一条**关于设计缺陷的 intent**,即声明了不实现
  的编码。

这与 RVV 审计当初查出的 `MASK_VM_BAD → 0 ← 空` 是同一格。当时记为"空",现在
查明了空的原因:**编码声明了,RTL 没实现。** 建议按后者写 1 条,并在
`evidence_origin` 标 `design-declaration-without-implementation`(新值,需裁定)。

---

## 每类的测试案例(PD2-028 §2 追加)

现有 5 份语料按新类型学重新挂靠,缺的补齐。形状一律从真实网表抄。

| 类型 | 语料 | 状态 |
|---|---|---|
| R1 编码合法性 | `benchmark/reason_unit.sv`(`p_whole` 控制项) | 有,需补一条真正的编码合法性用例 |
| R7 非法编码惰性 | — | **缺** |
| R3 操作数可寻址 | `benchmark/reason_unit.sv`(`p_outside`,读出片外) | 有 |
| T-reset 复位行为 | `benchmark/abort_unit.sv` | **有**(本轮新建,DISABLE-IFF) |
| T-pipeline 执行状态时序 | `benchmark/register_shapes.sv` | **有**(三种寄存器形状) |
| T-numformat 数格式 | `benchmark/sva/xz_sensitive.sv` | 有(X/Z 敏感构造的拒收) |
| T-handshake 握手 | — | **缺** |
| T-payload 载荷稳定 | — | **缺** |
| T-transaction 事务 | — | **缺** |
| T-access 访问良构 | — | **缺** |
| 跨时钟(不是一个 spec 类型,是传播侧) | `benchmark/crossclock_unit.sv` | 有 |
| 计算绑定(同上) | `benchmark/computed_unit.sv` | 有 |

**缺 5 类。** 每类一份最小设计 + 该类一条 intent 条目,估计半天/类含回归接线。

### runner 按类切片

机制建议:`constraints.tsv` 已有 `semantic_class` 列,`--class C` 让
`transport_jobs` 只保留其 intent 条目落在该 class 的边界集合。这样"改一类只
重跑一类";整芯片边界 405s 是全量的大头,按类切片后多数类只需跑 2–3 个小边界
(8–17s)。**代价与必须披露的一点**:切片跑的分母不是全量分母,按类报的比例
不得与全量比例并列,须分表。
