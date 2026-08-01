# 计划 2d:产物词汇表 + 分家 + --prove 开关(未执行,等 2c 落地)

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

## 验收(opus5-high)

1. 词汇表:产物里旧术语零残留(grep);Tier-1 文件可独立编译喂证明器。
2. 分家:.sv 内容 = Tier-1+常量,notes 承接全部 Tier-2;两文件合起来与
   旧单文件信息等价(逐条对账,不许静默丢)。
3. --prove:单元语料上三种 proof 行(proved/refuted/unknown-超时)各至少
   一例真实产生;k-induction/bounded 红线抽查;判决可从 verdicts.json
   重放回填。
4. 回归只增不减;非本计划路径字节不变。
