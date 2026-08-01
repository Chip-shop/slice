# 计划 1:完成 benchmark

执行方式:一个 subagent 按本文件逐项执行,Leiqi + 主 agent 敦促与验收。
本文件就是给它的任务书;每项都有**验收标准**,做不到就报阻塞,不得静默降级。

## 授权范围(越界即停)

- 只动 `benchmark/` 与 `docs/`;**不碰** `src/`(工具组在改)、`scripts/`、
  `Makefile`(要改先报)。
- 代码注释一律英文;docs 中文。
- **不跑全量**:默认验证手段是机械核对(网表 diff、宽度比对、格式脚本)。
  **已预授权**:每个 benchmark 完成时限一次 `make run BENCH=X` 作验收;
  超出一次、或整芯片边界,另行请示。
- 不改任何既有性质的**语义**。纯格式搬动必须逐字节核对性质文本
  (照 2026-08-01 tsv 迁移那次的 verify 脚本方式)。
- 每完成一项在本文件勾选并在句末补一行实测结果;报告按归因写
  (多少验证过/多少被外部阻塞),不写裸数字。

## 完成的定义

每个 benchmark 一个文件夹,拿走就能用:`rtl/`(补丁 + 一键 `netlist.sh`)、
`netlist/`(工具的干净输入)、`spec/`(按 12 类分节、出处在注释)、
`config.mk`;spec 每条有真实出处,数字不求多,求真实。

## 工作项

### B1. systolic / mcu 网表重生成(抽取式)——首位,脚本已就绪

- 跑 `benchmark/PLENA_systolic/rtl/netlist.sh` 与 `PLENA_mcu` 的;
  两者各产 `netlist/chip.v`(中间件)+ `netlist/design.v`。
- **验收**:① `design.v` 顶层是素名(`mx_systolic_array` / `mx_systolic_mcu`);
  ② 顶层端口位宽与芯片网表里对应专门化模块**逐条相同**(awk 抽出来 diff,
  这是 fp_sfu 抓到 16≠12 的那个检查,必须做);③ 模块数与 subtree.py 报告
  一致;④ 尺寸记录进本文件(预期远小于 31.9MB——那个数是默认参数的病)。
- 不跑 transport;那属于验收跑动,另行请示。
- [x] 实测(2026-08-01):两脚本各约 10 秒跑完。systolic:top=`mx_systolic_array`,
  75/3941 模块,design.v 441,878 B(旧 33.4MB 是默认参数病);19/19 端口与
  chip.v 专门化模块逐条 IDENTICAL。mcu:top=`mx_systolic_mcu`,1450/3941 模块,
  design.v 8,085,815 B;20/20 端口 IDENTICAL。chip.v 各 32,351,548 B。
  发现:systolic 的 chip.v 与 fp_sfu/mcu 的 md5 差一处——同一模块内两行相邻
  `assign` 的发射顺序互换(yosys 非确定性),语义等价,记录不修。

### B2. 收掉 `benchmark/PLENA/`

- 先量:`grep -rn "PLENA/design"` 找出所有引用(已知 `scripts/run.py`
  引用它——run.py 属实验侧、已冻结,**允许失效**,在 docs/PLAN.md §3 记一笔)。
- **裁定(2026-08-01):每个 benchmark 独立拷贝。** 先查清四个 `rtl/src`
  现状(拷贝还是链接);是链接的物化为拷贝,记录各自大小;然后删除
  `benchmark/PLENA/`。
- **验收**:`git status` 干净、四个 benchmark 的 `netlist.sh` 在 src 缺失时
  仍给出正确的借用说明;`.gitignore` 规则数不增。
- [x] 实测(2026-08-01):四个 `rtl/src` 原皆为符号链接,已物化为独立拷贝,
  各 3.2M,`diff -r` 与源逐字节相同后才删 `benchmark/PLENA/`(git 记 16 个
  受控文件删除,drift-control/drift-datapath 随之入史,仅冻结的 run.py 引用)。
  缺 src 时借用说明照旧(exit 2 实测);`.gitignore` 未动;untracked 无新增。
  run.py 失效已在 docs/PLAN.md §3 记一笔。

### B3. coral-npu 迁入统一结构

- `design/rtl` → `rtl/`(补丁 + 零参 `netlist.sh`,top=RvvCore,上游路径
  缺失时打印借用说明);`design/netlist` → `netlist/`;spec 留在 `spec/`。
- `spec/decode_ari_spec.sv` 改成与 PLENA 相同的分类格式:按 kind 分节,
  节首 `// field: value` 出处块(coral 已逐条带出处注释,只是没分节);
  `CLAUSES.md` 不动。**逐字节核对性质文本不变。**
- 写 `config.mk`(SPEC/TOP/INCLUDES/PRELUDE)。
- **验收**:结构与 PLENA_* 完全同构;`make run BENCH=coral-npu` 的命令行
  能被 Makefile 组装出来(不真跑)。
- [x] 实测(2026-08-01):`git mv design/rtl→rtl`,netlist/ 上提;rtl/src 置入
  上游 hdl/verilog/rvv 拷贝(12M,补丁已 `patch -p1`,上游 Consflow 处未打);
  零参 netlist.sh 实跑约 6 秒,design.v 21,179,191 B、1479 模块、top=RvvCore,
  spec 引用的专门化 decode 模块在网表中存在且 inst[88:0]/lcmd[136:0] 同宽。
  spec 分节(encoding-legality / response-causality),性质抽取前后 diff 为空
  (2 条,逐字节等价);`make -n run BENCH=coral-npu` 组装出完整命令行。

### B4. tiny-tpu 迁入统一结构

- 同 B3;tinytpu 无 spec(还没写过边界 spec),本项只迁 rtl/netlist 结构 +
  config.mk 骨架,spec 缺口记入 B5 的清单,**不擅自写**。
- **验收**:同构;`BENCHMARK.md` 如实写明"暂无 spec"。
- [x] 实测(2026-08-01):`git mv design/rtl→rtl`,rtl/src 置入上游 src 拷贝
  (140K,补丁已打);零参 netlist.sh 实跑约 1 秒,design.v 575,266 B、
  90 模块、top=`tpu`。config.mk 骨架 SPEC/TOP 留空并注明缘由(make run 会
  响亮失败而非无 spec 空跑);BENCHMARK.md 已写明暂无 spec、不进任何数。
  spec 缺口记入 B5。

### B5. spec 覆盖审计 + 补写(裁定 2026-08-01:审计后直接补写)

- 逐 benchmark 审计:边界上有哪些信号族、12 类中哪些类在此边界该有而没有、
  现有条目哪几条偏薄或重复(`brk_sticky` 那类重复只清点、不动——那是
  冻结语料的待裁定项)。
- 审计结果写 `docs/benchmark-coverage.md`(每 benchmark 一节:缺口、出处、
  为什么该有),**然后直接补写性质**:进对应 kind 节、带完整出处注释、
  一条一个真实依据;拿不准出处的宁缺毋写,留在清单里标"待定"。
- Leiqi 事后以 git diff 统一审;补写只增不改——**既有性质一个字不动**。
- fp_sfu 9 / systolic 7 / mcu 9 偏薄是已知起点;coral 的缺口以 RVV 条款
  为参照(CLAUSES.md 范围内);tinytpu 从零写,先在清单里立边界再动笔。
- **覆盖目标(Leiqi 2026-08-01):每个 top 尽可能把 12 种 type 都立起来。**
  逐 benchmark 做一张 12 类对照表:有=条数,没有=一句为什么这个边界
  写不出这一类(如 chip 顶层无 numeric-format 是事实,不是遗漏)。
  "尽可能"的边界是真实性:能从边界信号 + 真实出处写出的类必须写,
  写不出的类必须给出理由,**不许硬凑**。
- **验收**:每条新性质都有出处注释且落在正确的 kind 节;12 类对照表
  每格非空(条数或理由);清单与 diff 一致。
- [x] 实测(2026-08-01):审计写入 docs/benchmark-coverage.md(六节,12 类
  对照表每格条数或理由)。补写:systolic +2(reset 节)、mcu +2(新立
  encoding-legality、operand-addressability 节)、coral +2(新立 R2、R3 节,
  条款已对 RVV PDF 原文核过,independence=true)、tinytpu 从零 6 条
  (spec/tpu_spec.sv,3 类)、fp_sfu +0(六个空类各有理由)、full +0。
  逐文件抽取比对:旧集合 0 改 0 删,新增恰为上述条数(systolic 7→9、
  mcu 9→11、coral 2→4、fp_sfu 9、full 82 不变)。发现两则照实记:mcu 对
  未实现 M_OP 不惰性(锁存进 MM 通路);tinytpu 顶层无任何输出端口。
  待定 5 项汇总在 coverage 文末(OCP MX 文档入库一项需 Leiqi)。
- **验收跑动受阻(外因,2026-08-01)**:`make run` 先行 `make build`,当前
  src/ 在工具组重构中链接失败(main.cpp 引用的
  `transport::writeCertificates(...)` 签名未定义),五个可跑 benchmark 的
  验收跑动全部等工具组落地后补;src/veval 旧二进制(07-28)不用——不是
  `make run` 口径,数字归因不清。PLENA_full 属整芯片边界,另行请示 Leiqi。

### B6. 文档收尾

- `BENCHMARK.md` 与实际结构逐字对齐(布局、抽取式网表的理由、
  "表并排永不相加"的红线)。
- 每个 `netlist.sh` 头注释与行为一致(B1 之后复查)。
- **验收**:文档里的每个路径 `ls` 得到。
- [x] 实测(2026-08-01):BENCHMARK.md 重对齐(六个单元、intent 数
  82/9/11/9/4/6、抽取式理由整段、tracked 表由 design/* 改 rtl|netlist、
  layout 加 config.mk、"永不相加"红线保留);PLENA_full/rtl/netlist.sh 头
  注释两处失实已修(usage 行残留 [top] 参数、`plena'.'.` 笔误);其余五个
  netlist.sh 头注释复查一致。路径扫描:文档中相对路径逐一存在,唯一的
  `PLENA/design/` 是注明"已收掉"的史实引用。六个 benchmark 结构同构
  (rtl/netlist/spec/config.mk 全查),四个已配 SPEC 的 `make -n run` 命令行
  均组装成功。

## 与工具组的边界

工具组只动 `src/` 与 `test/tools/`;本组只动 `benchmark/` 与 `docs/`。
`Makefile` 与 `config.mk` 的接口(SPEC/TOP/INCLUDES/PRELUDE 四个变量)是
两组的合同,谁要改变量名,先在 docs/PLAN.md 记一笔并知会另一组。
