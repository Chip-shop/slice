# 计划 2:修复工具

执行方式:一个 subagent(Opus 5)按本文件逐项执行,Leiqi + 主 agent 敦促
与验收。缺陷细目在 [TODO.md](TODO.md);本文件定顺序与验收,不重复描述。

## 授权范围(越界即停)

- 只动 `src/`、`test/tools/` 与本文件;**不碰** `benchmark/`、`docs/` 其余
  文件(benchmark 组在动)、`scripts/`、`Makefile`(要改先报)。
- 代码注释一律英文。
- **测试只用单元语料**:`make test`(reason_check,28 例起步)+ 本计划新增
  的语料。**不跑任何 benchmark 的 transport、不跑任何全量**——那是实验,
  须 Leiqi 点名。验收一律靠新写的最小语料。
- 产物形态已冻结,不得破坏:输入 = netlist + Spec.sv + top;产物 =
  `--out` 的 `<module>_spec.sv`(Tier-1 + Tier-2,逐条标 claim);其余皆
  log(`--log`)。
- 每项完成:回归全绿(逐项记录例数——新增语料会让 28 涨),在本文件勾选
  并补一行实测结果。报告按归因写。
- `build/` 与 benchmark 组共享;编译撞车重试即可,不要另开 build 目录。
- 语料铁律:**形状从真实 RTL 抄,不许发明**(register_shapes.sv 的教训:
  自造形状会认证一个在真实设计上找不到东西的检测器)。

## 工作项(按 docs/PLAN.md §2 的顺序)

### [x] T1. `prove` 喂 assume(TODO §5)——首位

- 现状:落地里哪些是环境约束工具已知(`Transport::isAssumptionHere`、
  monitor 的 `isAssumption`),但 `runProve` 对每个 obligation 单独证,
  同一 instance 的 assume 没有一起 splice 进转移系统。
- 做法:证某 instance 的 obligation 时,把该 instance 上所有 round-trip
  合格的 assume(两种来源都算)作为假设并入;assume 自身不作为 obligation
  证明。
- **验收(单元语料,新建)**:一个子模块,其性质**只有在环境约束下才成立**
  (形状从真实 RTL 抄——如 valid 保持性质依赖上游 handshake 假设);
  不喂 assume 时 refuted / 喂了 proved,两个方向都进回归。
- 明令禁止:用 systolic 109 条基线验证——那是实验侧的复测(PLAN.md §3.2)。

**实测(2026-08-01)**:新判据 `transport::usableAsAssumption`(两种来源
`isAssumption || isAssumptionHere`,且要求 round-trip)接进 `runProve`;
assume 自身不再作为 obligation。新语料 `test/tools/assume_unit.sv`(96 行,
形状抄自 `mx_default_pe.sv` 的 `gen_int_mac` 累加器 `if (rst ||
clear_accumulator) ... else if (mult_valid) ...`,两条性质抄自
systolic_spec 的 `sys_no_input_in_reset` / `sys_clear_not_control`)。
transport 实测:3 full / 0 partial / 0 blocked,3/3 round-trip,1 assert +
2 assume。四方向回归(`src/prove/test_monitor_proof.cpp`
`testProveFeedsBothAssumeSources`,8 个 check):不喂 = refuted、只喂 A =
refuted、只喂 B = refuted、两个都喂 = proved-with-bound。端到端
`veval prove` 实测:`1 of 1 decided properties hold; 2 landing(s) ...
assumed`。reason_check 28/28 不变;ctest 4/4 通过(monitor_proof 由 16 个
check 增至 24 个)。

### [x] T2. partial 的 SVA 打印(单一切片子集)

- 94 条 partial 现在只落注释;`claimedRebases` 里单一连续段
  (`Segment` 列表长度 1)的子集其实可打印为 rebased select。
- **验收**:partial 语料(可基于既有 reason_unit 的切片实例)打印出的
  select 位界与手算一致;多段拼接仍留注释,分界在产物注释里写明。
- 记得 expr2verilog 位选差一已修(vendored,2026-08-01);若再遇打印
  位界错,先怀疑打印器、后怀疑替换。

**实测(2026-08-01)——与本项措辞有出入,按实测执行**:切片落地并不落在
`result == partial` 桶里。读代码 + 实测:`anyPartial` 只在切片信号**没**
回代成功时才置位,所以"经单段 rebase 成功"的落地一律是 `full`,`partial`
是"有信号没carry"。真正的缺陷因此在别处,而且更重:**`sourceProperty`
(产物打印的那棵树)从来没跟着 rebase 走**——rebase 只作用于自动机的
init/trans/errorSignal/livenessSignal。实测复现:四通道 bundle 语料上,
认证的 monitor 是 `extractbits(u_lane2.elem, 4)`,而产物打印的是
`probe.bundle[23:20]`——父模块的名字、父模块的位界,且标着
`claim: equivalent`,既不可编译又指错了位。

修法:rebase 同时作用于 `sourceProperty`,单段(`segments.size()==1`)才
接受;新增 `Transport::rebasePrintable`,多段或打印树回代失败则落注释,
注释里逐段打印 `[portLo +: width] = signal[sigLo +: width]`。

新语料 `test/tools/partial_unit.sv`(89 行),两个形状都抄自真实 RTL:
单段 = `mx_mini_systolic_array.sv` 的 `.in_top_element(vert_transfer_elem
[i][j])`(packed 2-D bundle 的一条 lane,偏移 16);多段 =
`benchmark/PLENA_full/netlist/design.v:660085` 的
`.exp_a({ signed_exp_a[6], signed_exp_a })`(符号扩展,bit 6 到达两次;
RTL 侧是 `fp_cp_adder.sv:112` 的 `.exp_a(signed_exp_a)`)。

实测:3 full / 0 partial / 3 blocked,3/3 round-trip;产物
`2 equivalent, 1 partial, 0 notice`。打印位界与语料头里的手算逐条一致:
`in_top_element[23:20] -> elem[7:4]`、`in_top_element[19:16] -> elem[3:0]`
(两条一起钉死仿射映射,只钉一条则"忘了移位"和"移了两次"各有一条能过);
符号扩展那条落注释,注释打出 `[0 +: 7] = signal[0 +: 7]` 与
`[7 +: 1] = signal[6 +: 1]`。回归:`test_property_transport.cpp`
`testRebasePrintsTheRightBits`(9 个 check),该测试从 16 增至 25 个 check;
reason_check 28/28 不变;ctest 4/4。

### [x] T3. 结构清账(TODO §2 / §3 / §4)——行为不变的重构

- §2:传播那条路的函数签名在类型上够不到 `Attribution`(现在靠约定)。
- §3:拆 `transportDown`(建索引 / 判定 / 归因 / 回代 / 导出分函数)。
- §4:三轴分开的数据结构(边种类 / 无边下落 / 观察角色),替换扁平
  `reasons` + `path` 字符串。
- **验收**:纯重构,逐步回归全绿;`--json-out` 与 `--log` 输出逐字节不变
  (拿单元语料的 JSON diff)。

**实测(2026-08-01)**,分两步,每步都比对逐字节:

§3 + §2:`transportDown` 拆成五个函数——`indexEdge` / `carry` /
`attributeAll` / `roundTripsBack` / `exportClaims`。**§2 由签名保证**:
`carry(monitor, edge, aliases, index)` 不收 `Attribution`,`EdgeIndex` 里只
有 `Inverse`(invar())+ abort 原子集 + blackbox 标志,从它出发到延迟边没有
任何路径;沿途删掉 `attribute()` 一个从未使用的 `canonical` 参数。

§4:`SignalFate` 的扁平 `vector<ReasonCode> reasons` + `vector<string> path`
**已删除**,换成三轴:`EdgeFact`(invar():None / AlreadyLocal / Whole /
SliceCarried / SliceOutside / SliceRefused,外加 retyped / tiedOff /
parentComputes / shapeCodes / blackboxTarget)、`FallFact`(trans():
NotAsked / NoRelation / Registered / CrossClock)、`RoleFact`(性质语法:
Observation / AbortAtom)。`reasons()` 与 `path()` 成为三轴的**渲染函数**,
没有任何判定再去读扁平形式,也再没有地方能往 path 里塞一个三轴解释不了的
字符串。

**逐字节比对**:12 份单元语料 × 4 路输出(`--out` 产物、`--json-out`、
`--log/transport.json`、stdout 文本)= 76 个文件,`diff -r` 全等;stderr 把
路径归一化后也全等。reason_check 28/28;ctest 4/4。编译无新警告(只剩
vendored 树里原有的 deprecated 提示)。

**顺带记下一处口径**(不是本次引入,是重构把它显式化了):
BLACKBOX-INTERFACE 与 DISABLE-IFF-INCOMPATIBLE 两条前提只在
`EdgeFact::None`(sigma 对该观察没有任何绑定)时评估。黑盒那条这样是对的
——黑盒模块的**端口**落地照常认证,只有读它的内部才无从认证;abort 那条
的含义则是"guard 根本没有可走的边",若 guard 信号有绑定却因绑定形状被拒,
报的是那条绑定的码。旧代码的行为一样,只是没写下来。

### [~] T4. 证书导出体积界(TODO §6)——三件事做了两件,第三件受阻

- 闭包跳数降到 2–3、irep 类型 intern、硬体积上限;超限置
  `complete: false`(复核器记 unverified,不放过)。
- **验收**:单元语料证书尺寸有上界记录;**不跑 A6**(实验侧)。

**已做(2026-08-01)**:

1. 闭包跳数 `defaultEvidenceHops` 8 → **3**。实测:单元语料上 3 跳导出的
   合取集与 8 跳**完全相同**(reason_unit 两者都是 12 条),因为从性质自身
   原子出发的闭包在两个界之前就收敛了——这一刀在单元语料上不花任何代价。
2. **硬体积上限** `defaultEvidenceBytes = 64 MiB`,作用在 evidence 上;
   超限则截断并置 `complete: false`。证书新增字段
   `byte_limit` / `conjuncts_selected` / `evidence_bytes` / `landing_bytes`,
   全部是加字段,`format` 仍是 `veval-transport-certificate/1`——
   `scripts/check_roundtrip.py` 显式拒绝任何别的 format 串。
   **上限只管 evidence,不管 landings**,并且**一条 landing 也不丢**:丢一
   条就是分母悄悄变小,复核器会打印"600 of 600 verified"而不说少了 196
   条;截断 evidence 则每条 landing 都在、都变 unverified,方向是对的。

**实测尺寸上界(单元语料,默认界)**:

| 语料 | 文件 | evidence | landings | complete |
|---|---|---|---|---|
| reason_unit | 409,466 B | 18,214 | 390,821 | true |
| crossclock_unit | 125,846 B | 1,421 | 124,057 | true |
| assume_unit | 123,738 B | 4,943 | 118,392 | true |
| partial_unit | 113,562 B | 6,202 | 106,981 | true |
| abort_unit | 42,351 B | 5,444 | 36,523 | true |
| computed_unit | 34,769 B | 1,571 | 32,832 | true |
| register_shapes | 350 B | 0 | 0 | true |

回归:`test_property_transport.cpp` `testCertificateIsBounded`(7 个
check,含"把上限调到 2 KB 后 complete 变 false、文件变小、landing 一条不
少、format 不变");reason_check 28/28;12 份语料 4 路输出仍逐字节不变。

**受阻,须 Leiqi 裁定 —— irep 类型 intern**:

要 intern 就得把每个结点的 `type` 子树换成一张表加下标,而
`scripts/check_roundtrip.py` 是**独立复核器**,它直接读原始 irep 树,并且
**要靠结点的 type 算位宽**(concat 各段宽度、extractbits 宽度)才能自己重
算 rebase 偏移。换了表示,复核器必须同一次改动一起改;而 `scripts/` 归另一
个 agent,且该文件在当前工作树里已被 staged 删除。工具单方面改会把唯一的
独立复核器变成读不懂证书——那正好废掉证书存在的理由。

**给裁定用的数字**:单元语料上 evidence 已经只占 4–16%,**landings 占
84–96%**(reason_unit:evidence 18 KB,landings 391 KB,10 条落地 ≈ 每条
39 KB)。所以剩下的体积几乎全在每条落地的两棵 monitor irep 树里,intern
正是对着它的那把刀。要不要动、连带怎么改复核器,请 Leiqi 点名。

### [x] T5. `BLACKBOX-INTERFACE` 判据(TODO §7)

- 已测事实:黑盒实例 12 in / 2 out,"有绑定无输出"不成立;可用判据是
  "实例路径下不存在非端口符号"。把符号集接进判定。
- **验收**:新建黑盒单元语料(壳模块无体)上码能发;非黑盒不误发;进回归。

**实测(2026-08-01)**:`looksBlackboxed` 不再恒 false。新函数
`transport::blackboxInstances(system, edges)` 全run算一次,判据**三条**:

1. 实例路径下没有任何非端口符号;
2. 其下没有别的实例(壳模块只 instantiate 一个东西也是有体的);
3. 没有任何 invar()/trans() 合取式把**同一实例下的两个名字**关联起来。

第 3 条不是补丁而是必需,两次都是被实测逼出来的:

- `module passthru(...); assign a_rdata_o = a_wdata_i; endmodule` 不留下任何
  符号(两个名字都是端口)、也不实例化任何东西,**实测被误判为黑盒**;它的体
  在 invar() 里是 `u_pass.a_rdata_o = u_pass.a_wdata_i`。
- 只读 invar() 还不够:`class_handshake.sv` 的 `hs_stage` 整个体是
  `always_ff v_out <= v_in`,寄存器不往 invariant 写东西,写的是 trans() 里
  的 `next(u_stage.v_out) = u_stage.v_in`。**加第 3 条只读 invar() 时,回归
  从 28 掉到 26**(class_handshake + computed_unit 各错一条),补上 trans()
  才回到全绿。这正是"为一个码写的语料不能替代把全部语料跑一遍"。

新语料 `test/tools/blackbox_unit.sv`(形状抄自
`benchmark/PLENA_full/netlist/design.v` 里
`\prim_generic_ram_2p$plena.vector_sram.vect_storage` 的模块头——端口全声
明、无体;宽度缩小,方向与端口名照抄),**一正四反**:

| 例 | 实测 |
|---|---|
| `p_other @ u_bb`(无绑定,目标无体) | **BLACKBOX-INTERFACE** |
| `p_wdata @ u_bb`(落在黑盒自己的端口上) | carried,无码 |
| `p_wdata @ u_body`(有寄存器) | 无码 |
| `p_wdata @ u_wrap`(只有一个子实例) | 无码 |
| `p_wdata @ u_pass`(只有一条 assign) | 无码 |

回归:reason_check 由 28 增至 **42 例,全绿**(blackbox_unit 5、
select_shapes 3、assume_unit 3、partial_unit 3);
`test_property_transport.cpp` `testBlackboxCriterion`(5 个 check)直接钉
`blackboxInstances` 本身。12 份基线语料的 4 路输出仍逐字节不变。

### [~] T6. `DYNAMIC-SELECT` / `WIDTH-TYPE` 语料(TODO §8)——普查结论是两码在这四个 subject 上没有形状可抄

- 两码各一份**从真实网表抄形状**的语料(动态索引选择;零宽/隐式扩展),
  测得能发后把 TODO 状态从 `untested` 改掉。
- **验收**:两码各至少一例进回归。

**实测(2026-08-01)——两码都发不出来,而且原因在 subject 不在检测器**。
按语料铁律,没有真实形状就不许造,所以这一项交的是普查结果,不是一份编出
来的语料。TODO.md 的状态**没有改**(而且 `docs/TODO.md` 不在本 agent 的授
权范围内)。

`DYNAMIC-SELECT` 要的是"端口绑定到一个运行时索引的选择"。全普查:

- 网表侧(工具真正吃的东西)`PLENA_full` / `PLENA_fp_sfu` / `coral-npu`
  各 **0** 条——综合把动态索引降成多路选择器,轮不到端口连接;
- RTL 侧,四个 subject 里出现在端口绑定中的索引表达式全是字面量、参数或
  genvar:`[i]` 1041、`[j]` 388、`[i+1]` 78、
  `[(i+1)*BLOCK_DIM-1 : i*BLOCK_DIM]` 32、`[sub_sram_index]` 16
  (biaccess_sram.sv:65,那是个 genvar)……一路到尾,**没有一条是运行时索
  引**。

`WIDTH-TYPE` 要的是 `asSlice` 因零宽拒绝、而 `whySliceRefused` 又挑不出别
的毛病。TODO §8 点名的候选形状逐个实测:

| 真实形状 | 出处 | 实测 |
|---|---|---|
| packed 2-D lane `vert[i]` | mx_mini_systolic_array.sv | COMPUTED-COMB |
| `v1_element[i*M +: M]` | mx_systolic_mcu.sv:287 | COMPUTED-COMB |
| 隐式加宽 `.exp_a(signed_exp_a)` | fp_cp_adder.sv:112 | **carried**(typecast 被剥掉,剩一个整符号) |
| struct 成员 `.d(s.hi)` | — | COMPUTED-COMB |
| 隐式变窄 | — | carried |

新语料 `test/tools/select_shapes.sv` 把上面前三条**钉进回归**(3 例),
语料头里写明普查数字与结论。它的价值不是让某个码发出来,而是把"从没测过、
不知道会怎样"变成"测过、这些形状落在 COMPUTED-COMB / carried,并且记下了
为什么两个码没有形状可抄"。

**顺带一个可报的发现**:真实 partial 绑定里最大的一族(packed 多维 bundle
的一条 lane)现在整族落进 COMPUTED-COMB 这个兜底桶,因为 elaborator 给的是
`ID_index`,`asSlice` 不读它。per-code 表上这会显示成兜底桶偏大——是形状没
被认,不是"确实算不出来"。要不要把 `ID_index` 接进 `asSlice`,请 Leiqi 定
(不在本计划任何一项里)。

### [x] T7. 只清点、不动手(待 Leiqi 裁定)

σ 合同并入产物(TODO §1 相关)、`brk_sticky` 重复、`already-local` 拆分。
在本文件列出发现即可。

**清点结果(2026-08-01)。以下三条一个字没动,只列事实与代价。**

#### 7.1 σ 接死合同并入产物 —— 现状是"根本不在产物里"

`veval contracts`(`src/main.cpp` runContracts)只往 **stdout** 打
`sigma_tie_<n>: assume property (...)`,`--out` 一个字都不写。所以产物今天
是三种强度、四个出口:

| 出口 | 位置 | claim | 形态 |
|---|---|---|---|
| Tier-1 | ModuleSpec.cpp:281 | equivalent | 可编译 SVA |
| partial | ModuleSpec.cpp:299 | (不声称) | 注释 |
| Tier-2 notice | ModuleSpec.cpp:340 | notice | 注释 |
| σ tie-off | main.cpp:270 | 设计自述 | **stdout,不进产物** |

`claim` 现在是一个**注释字符串**,不是类型。防线只有"三个桶写在三段不同的
代码里",没有任何东西挡得住往 Tier-1 桶里塞一条 σ 合同——TODO §1 说的
"把 796 和 836 混起来是最容易犯、最伤论点的错误,而代码拦不住",指的正是
这个。

要动的话形状是清楚的:一个 `Entry { Claim claim; ... }`,`Claim` 是枚举,
写文件的函数只接受 `vector<Entry>` 并按 claim 分节;runContracts 产出
`Claim::SigmaTieOff` 的 Entry 而不是 printf。三处顺带要定:合同用哪个时钟
(现在硬写 `posedge clk`)、名字 `sigma_tie_<n>` 是全局连号(跨实例)、
以及并入产物后 836 这个数在报告里挂哪个分母。**未动,待裁定。**

#### 7.2 `brk_sticky` 重复 —— 仍在,已具名,未合并

`benchmark/PLENA_full/spec/plena_spec.sv:677` 与 `:681`:
`isa_break_is_final` 与 `brk_sticky` 逐字节同一条
(`system_break |=> system_break`,同钟同 abort)。spec 的 banner
(`:636`–`:645`)已经点名并写明未合并的理由:语料冻结、82 是已报数。

代价按 banner 自己的话:**两条独立传播,任一条的每个落点在约束总数里被数
两次**。两义仍是那两个:合并则总数变 81 并需在报告里说明;保留则每个落点
计两次。**属 benchmark 侧文件,本 agent 无授权改。待裁定。**

#### 7.3 `already-local` 拆分 —— 结构已就位,导出还没接

PD2-20260801-015 裁定它"不入候选全集、不入任何分母、单独统计";796 条里
31 条碰到它,现在还混在里面。

**实测现状**:一条 already-local 的 fate 在 JSON 里长这样——

```
{"parent": "probe_local.u_leaf.held", "reached": true,
 "child_port": "probe_local.u_leaf.held", "note": ""}
```

没有 `path`,没有码,和一条普通 Whole 落地**在 JSON 里分不开**;唯一能分的
办法是字符串比 `parent == child_port`,那不是接口。所以下游脚本要按裁定把
它剔出分母,今天做不到。

**好消息是 T3 已经把结构做出来了**:三轴里 `EdgeFact::Kind::AlreadyLocal`
是一等取值,carry() 在 `PropertyTransport.cpp:1183` 明确写下它。缺的只是
`writeJson` 里导出这一轴(比如给 fate 加 `"edge_kind"`)。那是一处改动,
但它会改 `--json` 的字节,而 T7 明令只清点不动手——**未动,待 Leiqi 点名
后一次做掉**(顺带把 `--out` 那侧要不要也标出来一起定)。
