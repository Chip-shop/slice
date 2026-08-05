# 计划 2d:产物词汇表 + 分家 + --prove 开关(已执行 2026-08-02,待验收)

Leiqi 2026-08-01 晚三项裁定的落地任务书。**前置依赖:PLAN-2c(拼接穿透)
先落地**——两者都动产物打印路径。执行 = Opus 5 job;验收 = opus5-high;
规则照 `Agent.md`。

## D1. 词汇表:黑话退场,说人话

产物注释里 `claim: equivalent / partial / notice / design-stated` 全部退场,
换为(Leiqi 定):

- 结构区分回到 **Tier-1 / Tier-2**;
- 每条 Tier-1 带一行 `proof: proved (...) | refuted -- <cex 指路> | unknown`
  (transport 写 unknown,证明回填);
- 搬不全/没搬到的一律一句指路:
  `Should read spec from <boundary spec 路径> (<property>)`;
- 接死常量白话一句("The design itself ties this input to a constant;
  stated so the module can be verified alone. Not carried intent."),
  不造新术语。

内部代码的四容器类型化加固**拖到交稿后**(另立项),本计划只改对外词汇。

## D2. 分家:两个文件(Leiqi 裁定)

- `Result/<bench>Spec/<module>_spec.sv`:**只放 Tier-1 + 接死常量**——
  干净、可编译、可直接喂证明器;文件头一行总账
  ("boundary states M properties; N arrive here; the rest: see notes")。
- `Result/<bench>Spec/<module>_notes.md`(同名 notes 文件):Tier-2 指路
  条目(逐条 "Should read spec from …" + 卡在哪个信号/哪个码),每模块
  信息自足。
- 计数照旧分列;`ModuleSpecStats` 语义不变,字段名可随词汇表换。

## D3. `--prove` 开关(Leiqi 裁定采纳)

- `veval transport … --out DIR --prove`:生成后**当场逐模块证明**,proof 行
  直接写 proved/refuted;不开则全部 unknown。默认关。
- **双阀**(定义的一部分):`--prove-timeout S`(默认建议 60s)与
  `--prove-memory G`(RLIMIT,老账:单模块峰值实测 110GB),超阀如实写
  `proof: unknown (timeout Ns / memory cap)`,绝不吊死整跑。
- 判决同时落 `log/<bench>/verdicts.json`;产物重生成时合并回填——
  "产物永远可一键重造"不破。
- k-induction 结果才许写 `proved`;bounded 只许写
  `proof: unknown (bounded k=N clean)`——旧红线 `proved-with-bound 不是
  证明` 原样执行。
- `make run BENCH=X PROVE=1` 透传。

## D3 修订(Leiqi 2026-08-03):proof 行四值,不是三值

BMC 跑干净是**自己的一档**,不并进 unknown:

- `proof: proved (k-induction, k=N)` —— 只有归纳;
- `proof: refuted -- <cex 指路>`;
- `proof: bounded-clean (k=N)` —— BMC 跑到 N 无反例。不是证明,也不是
  没结论;verdicts.json 里也用这个 status;
- `proof: unknown (<reason>)` —— reason ∈ timeout Ns / memory cap /
  not attempted。

验收随之改为**四种 proof 行各至少一例真实产生**。

## 验收(opus5-high)

1. 词汇表:产物里旧术语零残留(grep);Tier-1 文件可独立编译喂证明器。
2. 分家:.sv 内容 = Tier-1+常量,notes 承接全部 Tier-2;两文件合起来与
   旧单文件信息等价(逐条对账,不许静默丢)。
3. --prove:单元语料上四种 proof 行(proved/refuted/bounded-clean/
   unknown)各至少一例真实产生;k-induction/bounded 红线抽查;判决可从
   verdicts.json 重放回填。
4. 回归只增不减;非本计划路径字节不变。

## 执行记录(Opus 5,2026-08-02;实测数字,未验收)

改动:`src/transport/ModuleSpec.{h,cpp}`(重写产物)、
`src/prove/ProductProof.{h,cpp}`(新增,--prove 驱动 + verdicts.json)、
`src/main.cpp`(三个开关 + 回填 + boundary spec 路径发现)、`CMakeLists.txt`、
`Makefile`(仅加 PROVE 透传)、`scripts/table.py`(零重叠护栏)、
`test/tools/{product_check.py,prove_verdicts_unit.sv,concat_m1_check.py,
baseline/*}`。

- [x] **D1 词汇表**。`claim:` / equivalent / partial / notice / design-stated
  全部退场;换 Tier-1 / Tier-2、每条 Tier-1 一行 `proof:`、Tier-2 一行
  `Should read spec from <spec 路径> (<property>)`、接死常量白话一句。
  实测:十个单元语料的全部产物文件 grep 旧词 = 0 命中
  (product_check.py A 段)。
- [x] **D1 附带修复(未在任务书内,但验收 1 要求"可编译喂证明器")**。
  旧产物打印的是规范化后的时序式,两种形状不是 SystemVerilog:
  `ID_implies` 根本没有 expr2verilog 分支,直接把 irep 树倒进文件
  (冻结产物里 **379 条**);属性之间用 `||`/`&&` 而不是 `or`/`and`
  (**232 条** `|| (always`,另 8 条 `|| ((… |-> …)`)。新打印器只在这两处
  改写,其余仍走 expr2verilog(所以本来能打印的条目逐字节不变),写不出
  SVA 的形状**不当 Tier-1**,改落 Tier-2 指路——文件宁可少一条,不可不
  能解析。实测:十个语料的每个 `_spec.sv` 都能被 `veval automaton` 连同
  设计一起 elaborate,且转出的属性条数 = 文件里声明的条数
  (product_check.py B 段)。
- [x] **D2 分家**。`<module>_spec.sv` = Tier-1 + 接死常量 + 一行总账
  (`// ledger: boundary states M properties; N arrive here; the rest: see
  <module>_notes.md`);`<module>_notes.md` = 全部 Tier-2 指路,首行写明
  本文件不断言不假设,并把"另有 K 条与本模块无关"一并记账。只有 Tier-2
  的模块不再产 .sv(空壳 wrapper 什么也不说)。计数分列照旧,
  `ModuleSpecStats` 字段改名(tier1 / designStated / tier2Partial /
  tier2Blocked / files / notes / stale)。
  实测:十个语料逐条对账,旧单文件的**每一条信息原子**(条目+标签+关键字、
  属性正文、`from:`、拒绝码+witness、arrived、未搬到的信号、rebase runs、
  接死常量)都在新的两文件里找得到,零丢失(product_check.py C 段,基线
  `test/tools/baseline/*.pre2d.txt` 由 2d 之前的二进制录制);三个 PLAN-2c
  护栏语料的摘要四个计数 2d 前后完全相同(computed_unit 1/0/0/1、
  register_shapes 0/0/0/3、partial_unit 2/0/1/0)——分家搬了文件,没搬动
  任何一条的档位。
- [x] **D3 --prove**。`--prove` + `--prove-timeout S`(默认 60)+
  `--prove-memory G`(RLIMIT_AS),逐 instance 喂同 instance 的可用假设
  (T1 的 `usableAsAssumption`),每次尝试进 fork 子进程,超阀如实写行、
  绝不吊死整跑。判决落 `log/<bench>/verdicts.json`,产物重生成时先读回再
  合并——不带 `--prove` 重跑,产物与带 `--prove` 那次**逐字节相同**。
  `--prove` 未指定引擎时默认 k-induction(有界引擎写不出这条线);
  `--engine bounded` 显式要有界。
  实测(test/tools/prove_verdicts_unit.sv,新语料,形状抄自
  PLENA_systolic 的 mx_default_pe 累加器,与 assume_unit 同源):
  - `proof: proved (k-induction, k=10; assuming 2 environment constraint(s))`
  - `proof: refuted -- counterexample at cycle 1, from k-induction; … ;
    recorded in <log>/verdicts.json`
  - `proof: bounded-clean (k=8; assuming 2 environment constraint(s))`
    (`--engine bounded --bound 8`;同一跑里 `proved` 一条都不出现)
  - `proof: unknown (timeout 0.001s)` / `unknown (memory cap 0.005G -- …)` /
    `unknown (not attempted: assumed here, …)` / `unknown (not attempted:
    no engine has been asked; run with --prove)`
  四种值各有真实一例;verdicts.json 里 `bounded-clean` 是 status 本身。
- [x] **table.py 零重叠护栏**。日志里的属性标签与 config.mk 声明的 spec
  标签交集为空 → 抛 Ledger 而不是渲染一张全零表。六个现有 log 全部照常
  出表(护栏不误伤)。
- [x] **回归只增不减**(本机实测,前 → 后):
  reason_check 72 → 72;concat_m1_check 74 → **84**;
  C++ test_property_transport 146 → **155**,test_connection_map 21 → 21,
  test_monitor_proof 24 → 24,test_free_dont_care 15 → 15;
  新增 `test/tools/product_check.py` **167**(A 词汇 / B 可编译 /
  C 信息等价 / D 四种 proof 行 / E 一键重造)。合计 352 → 538,零失败。
- [x] **非本计划路径字节不变**:三个护栏语料的 stdout、`--json`、
  `log/transport.json` 与 HEAD 录制逐字节相同(concat_m1_check D 段;
  产物段按本计划裁定改了形状,其对账移到 product_check.py C 段,
  基线 README 已写明为什么不能就地重录)。

留给 Leiqi 的两件事:

1. `Agent.md` 硬规则 7 仍写着 "equivalent / partial / notice / design-stated
   是不同强度",与 D1 冲突。Agent.md 不在本任务书授权范围内,未改。
2. `Result/*Spec/` 与 `log/*/table.md` 是旧格式产物,需要一次 `make run`
   重造(本任务只跑单元语料,未跑任何 benchmark)。重造时产物目录会自动
   清掉上一轮遗留的 `_spec.sv`(会在 stderr 报数)。

## 复审整改(Fable 5,2026-08-02;开跑前的七个口子)

PLAN-2d 复审列出的运行期缺陷,在证明轮武装之前逐条修掉。只跑单元语料
(build + 三个 py 套件 + 四个 C++ 套件 + `--prove` 跑 test/tools 语料),
没跑任何 benchmark。

- **FIX-1(复审 D2)harness 泄漏**。`ProductProof.cpp` 原来在 fork 出来的
  子进程里生成 `/tmp/veval_harness_*.sv`,文件名随子进程一起死掉,父进程
  永远学不到它 —— 每个 Tier-1 尝试漏一个文件(复审在一次会话里数到 1017
  个)。改成父进程生成、`HarnessFile` 析构删除,子进程只继承文件名:
  答完、超时、被杀、抛异常,四条路都清理。兄弟写法见
  `evaluate/Evaluation.cpp`(那里出错时故意留档,这里不留:泄漏是本条要修
  的东西)。父进程写不出 harness 时新增一条
  `unknown (the harness could not be written: ...)`,不再假装是子进程的错。
  实测:`--prove` 两个语料前后 `/tmp/veval_harness_*` 计数 10 → 10,
  超时(`--prove-timeout 0.001`)与内存阀(`--prove-memory 0.005`)两条
  杀进程的路也是 10 → 10。修之前同一命令一次漏 2 个。
- **FIX-2(复审 D3)缺开关**。Makefile 现在转发 `PROVE_TIMEOUT` /
  `PROVE_MEMORY`(`--prove-timeout` / `--prove-memory`),`SPEC/TOP/INCLUDES/
  PRELUDE` 一字未动;引擎不做成 make 变量(仍是工具自己的 `--engine`)。
  内存阀的默认值搬进工具:60s 早就是默认,内存改成默认 **8 GB**
  (Leiqi 裁定的 60s/8GB),`--prove-memory 0` 才是不封顶。实测
  `strace -e prlimit64` 看到每个子进程 `RLIMIT_AS = 8388608*1024`;
  `--prove-memory 0` 时一次 `RLIMIT_AS` 都不设。
- **FIX-3(复审 D6)清扫护栏**。`--out` 是要被删文件的目录,写错一个路径
  (`--out benchmark/X/spec`)就会清掉手写语料。现在写任何东西之前先查:
  目录里只要有一个 `.sv` 不带 `GENERATED by veval transport` 头,整个运行
  报错退出(退出码 1),不写不删;清扫本身也只删带这个标记的文件。实测:
  放一个手写 `hand_written_spec.sv` 进去 → 拒绝,目录原封不动;放一个带
  标记的陈旧 `stale_spec.sv` 和一个手写 `hand_notes.md` → 前者被扫掉
  (stderr 报 `removed 1 file(s)`),后者留下。
- **FIX-4(复审 D11)空日志**。零重叠护栏原来被空的 transports 列表绕过去
  ——一个空日志照样渲染出一张全零表。现在空日志自己就是 Ledger。实测:把
  `log/tiny-tpu/transport.json` 的 transports 清空,HEAD 的 table.py 输出
  一张 21 行全零表并 exit 0,改后 `LEDGER: ... has no transports at all`
  且 exit 1;还原后照常出表。
- **FIX-5(复审 D7)表头词汇**。渲染出来的列名换成 D1 之后的说法
  `Tier-1 exact | Tier-1 partial | Tier-2 notices`(脚注同步),**计数逻辑
  和 counter/JSON 字段名一个字没改**(内部标识符 D1 明确允许留名)。六个
  现有 log 全部照常出表,逐行 diff 只有表头行和脚注行变化。
  (`log/PLENA_full/table.md` 的 intents 191 → 203 不是本次改动:HEAD 的
  table.py 跑出来也是 203,是 spec ore 那次提交之后表没重生成。)
- **FIX-6(复审 D5)便宜的诚实**。内存阀在场时,子进程随便怎么死都被写成
  `memory cap NG`。现在只有失败签名真的说了分配失败(`bad_alloc` /
  `Cannot allocate memory` / OOM killer 的 signal 9)才归因于内存阀,否则
  照抄引擎自己的话:`unknown (error: ...)`。实测(临时注入一个通用失败,
  验完即还原):同一个失败,HEAD 写
  `unknown (memory cap 8G -- the attempt threw out of the isolate)`,
  改后写 `unknown (error: the attempt threw out of the isolate)`;真正的
  `bad_alloc` 仍写 `memory cap 0.005G -- ...`(product_check D 段照常过)。
- **FIX-7(Leiqi 裁定,最小版)裁决对应的是问题本身**。`verdicts.json` 每条
  记录多一个 `content` 字段:产物打印出来的那句 property 文本的指纹
  (FNV-1a 64 位,十六进制;不用 `std::hash`,因为这个值要写进文件、下个月
  在别的机器上还得是同一个意思)。重生成时合并:文本一致 → 照旧回放;
  文本变了 → 不回放,该条写
  `unknown (not attempted: property text changed since last verdict)`。
  旧的没有 `content` 的记录一律算不匹配(这就是全部的迁移处理),不追踪
  引擎参数,不加警告。指纹由 `transport::propertyFingerprint` 一处算出,
  产物打印和记录落盘共用同一个函数,两边不可能算成两个文本。实测:证一次
  → 改掉 `p_clear_zeroes` 的属性体 → 不带 `--prove` 重生成,该条退回
  `property text changed`,其余三条(含 refuted)原样回放 → 还原属性体再
  重生成,产物与当初 proved 的那份逐字节相同。
- **回归只增不减**(本机实测,前 → 后):reason_check 72 → 72;
  concat_m1_check 84 → 84;product_check 167 → **174**(新增 F 段:
  FIX-7 的退休/回放/还原三条 + `--out` 护栏两条);C++
  test_property_transport 155 → 155,test_connection_map 21 → 21,
  test_monitor_proof 24 → 24,test_free_dont_care 15 → 15。零失败。
  product_check C 段(逐项对账 pre-2d 字节)照常通过,说明把打印属性文本
  抽成 `printedProperty()` 供指纹复用没有改动任何产物字节。

## 精修三条(Fable 5,2026-08-02;读完第一张证明表之后的裁定)

第一张证明表交上去之后,Leiqi 裁定三条精修,只动 `--prove` 这条通路:
`src/prove/ProductProof.{h,cpp}`、`src/main.cpp`(默认值 + 两个新开关)、
`Makefile`(仅注释)、`test/tools/{prove_verdicts_unit.sv,product_check.py}`、
`src/prove/test_monitor_proof.cpp`。没跑任何 benchmark,只跑单元语料。

- [x] **R1 整机 instance 不再尝试**。落在"规范壳的那一个孩子"上的义务
  就是整机义务——单体证明是本工具的**对照组**,不是本工具该花一小时去失败
  的活。该条现在写
  `proof: unknown (not attempted: whole-design instance; monolithic proof is
  out of scope)`,`verdicts.json` 里同一句。
  **结构判定,不认名字**:`prove::wholeDesignInstance(edges)` 取"顶层之下
  唯一的那一个 instance"(层数 = 实例全名里的点数,与
  `Transport::depth` 同一个算法);顶层挂着两个孩子就不是规范壳,返回空,
  一条都不跳。仓库里每个 `spec/*.sv` 都把它叫 `u_dut`(同一个
  `spec_skeleton.py` 生成的),正因为如此才不能按名字判——手写一次壳就漏。
  实测(`test/tools/prove_verdicts_unit.sv`,已扩成三层):
  - `acc_array_spec.sv`(u_dut = 整机)两条义务:
    `// proof: unknown (not attempted: whole-design instance; monolithic
    proof is out of scope)`,该跑里 u_dut 上一次引擎都没起(stderr 里没有
    对应的 `prove ...` 行);
  - 同样两条属性落到 `u_dut.u_pe` 上照常判决(proved / refuted)——**跳的是
    instance,不是 property**;
  - `verdicts.json` 里带这句 detail 的 instance 集合 =
    `{prove_verdicts_unit.u_dut}`,不多不少。
  C++ 三条(`test_monitor_proof`):壳→dut→leaf 认出
  `wrapper_spec.u_dut`;里面的 `wrapper_spec.u_dut.u_leaf` 不算整机;顶层
  挂两个孩子(其中一个照样叫 `u_dut`)时返回空。
- [x] **R2 内存阀默认 8 → 32 GB**。8 GB 在真跑里砸到了工作站本来能跑完的
  尝试,于是决定表的是预算而不是模块。`--prove-memory 0` 仍是"不封顶",
  仍要显式写出来。usage 文本与 Makefile 抬头注释同步。实测
  `strace -e prlimit64`:每个子进程
  `prlimit64(0, RLIMIT_AS, {rlim_cur=33554432*1024, ...})`(= 32 GiB);
  `--prove-memory 0` 时 `RLIMIT_AS` 出现次数 = 0。
- [x] **R3 BMC 侦察兵(scout)**。归纳跑成 unknown(超时 / 内存 / 报错)时
  自动补一发 BMC:同一条义务、同一个子进程配方、同一个内存阀,bound 20、
  30 秒(`--scout-bound` / `--scout-timeout`,`--scout-bound 0` 关掉)。
  refuted 与 proved 不追问,`not attempted`(assumed / 整机)更不追问。
  三种归宿实测:
  - 侦察兵找到反例 → `proof: refuted -- counterexample at cycle 1, from
    bounded; assuming 2 environment constraint(s); by the BMC scout, after
    the first attempt returned unknown; recorded in <log>/verdicts.json`
  - 侦察兵跑干净 → `proof: bounded-clean (k=20; assuming 2 environment
    constraint(s); by the BMC scout, after the first attempt returned
    unknown)`
    (两条都出自同一跑:`--prove --prove-timeout 0.001`,归纳 1 毫秒必输,
    侦察兵拿自己的 30 秒把两条都答了)
  - 侦察兵也倒 → 归纳的失败仍是正文,侦察兵的下场缀在后面:
    `proof: unknown (memory cap 0.005G -- the child did not elaborate:
    std::bad_alloc; BMC scout also failed: memory cap)`;
    `unknown (timeout 0.001s; BMC scout also failed: timeout)`
    (`--prove-timeout 0.001 --scout-timeout 0.001`)。
  - `--scout-bound 0`:`unknown (timeout 0.001s)`,整份产物里 `scout` 一个
    字都不出现。
  FIX-7 对侦察兵判决一视同仁:scout 那跑的 `verdicts.json` 每条都有
  `content`,不带 `--prove` 重生成后产物与那跑**逐字节相同**。
- [x] **语料扩成三层**(`test/tools/prove_verdicts_unit.sv`)。R1 之后两层
  语料自己就是整机,四种 proof 行一条也产不出来,所以按 benchmark 的真实
  形状补一层:`prove_verdicts_unit`(规范壳,即
  `scripts/spec_skeleton.py` 那种壳)→ `acc_array u_dut`(整机,形状抄
  `mx_mini_systolic_array`——`mx_default_pe` 的那个阵列外壳)→ `acc_pe u_pe`
  (叶子,原样未动)。四种 proof 行照旧全在 `acc_pe_spec.sv` 上产生,与
  benchmark 里的位置一致;`verdicts.json` 从 4 条变 8 条(叶子 4 + u_dut
  4,整机那 4 条如实记为 not attempted 而不是从记录里消失)。
- [x] **内存阀那条检查换了语料**,原因写在测试注释里:三层语料的子进程在
  5 MB 下死在一个**没说 allocation** 的地方,FIX-6 明令这种不许算到阀门
  头上,所以它现在验的是 FIX-6 的另一半(`unknown (error: ...)`),而
  `unknown (memory cap NG)` 改由 `blackbox_unit.sv` 验(它的子进程确实抛
  `std::bad_alloc`)。两条都在,一条没少。
- [x] **回归只增不减**(本机实测,前 → 后):reason_check 72 → 72;
  concat_m1_check 84 → 84;product_check 174 → **187**;C++
  test_property_transport 155 → 155,test_connection_map 21 → 21,
  test_monitor_proof 24 → **27**,test_free_dont_care 15 → 15。零失败。
- [x] **非本次改动路径字节不变**:十个语料的产物、stdout、
  `log/transport.json` 与改前二进制(HEAD 源码重新编译得到)**逐字节相同**
  (`diff -r`,67 个文件,只有 stderr 里的绝对路径按目录名不同);
  concat_m1_check D 段(对 HEAD 录制的基线)照常全过。

## 布局修订(2026-08-05,裁定:Leiqi)

本文正文描述的平铺布局(`Result/<bench>Spec/` 下 spec.sv 与 notes.md 混放)
已修订:notes 文件全部改写到 `Result/<bench>Spec/Tier2/` 子目录,根目录只放
`*_spec.sv`。指针相应改写(spec.sv 头部指 `Tier2/<stem>_notes.md`,notes 指
`../<stem>_spec.sv`);陈旧清扫扫两层,根目录残留的旧 notes 当 stale 删除
(老产物目录下次 run 自我迁移);refuseUnlessOurs 认识且只认识 Tier2/ 子目录。
计数口径零变化(与 HEAD 二进制在全部 20 个单元语料上逐字节对账,62/62 产物
仅指针差异)。正文行(28/96/177 一带)不改写,以本节为准。
