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
