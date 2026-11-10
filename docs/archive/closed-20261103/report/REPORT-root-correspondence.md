# Root correspondence：保存结果读回修复

2026-10-06。实现 commit：`f154939`，工作树 `veval-qualification-cpp`。
范围是用户选定的第 1 项：Tiny 3 条、PLENA 14 条已得到根层反驳、
但被旧表达式读取器挡住的结果。复用保存的 Result，不启动新的求解器。

## 1. 修复内容

旧的 root reader 只覆盖很小的表达式子集，不能准确读入层级引用、
带位宽的比较、索引位段和 `$stable` 展开。

新增 C++ `consflow_root_readback`，调用现有 SystemVerilog 前端，读入原
source 和实际 attempt 保存的 product，比较带完整作用域和类型的表达式。
同一 source/product 在一次 qualification 中只读一遍，结果存入 SQLite。
没有运行时哈希，也不调用 Spot、SMT 求解器或 EBMC verification。

保留原 source label、clock/edge、环境、reset 和 Result/Product 一致性检查。
增加的等价化范围为：

- unsigned 零扩展与范围内常数比较；符号转换和截断不套用该规则。
- `$stable` 展开的隐式整数 tick 与显式 `$past(x, 1)` 的相同 tick 值。
- 固定非负位移与完全落在原位宽内的 unsigned 位段；保留位宽和位置。
- 根实例的真实端口连接逐项核对，单比特 `logic` 与 unsigned `[0:0]`
  仅在连线核对中按同一位布局处理。

读回副本移除 assume 语句，仅用于 P 的表达式比较；A 的资格仍单独核对。
不拼接原 source 的 include/宏前缀；需要 `$unit` 常量桥接的目标仍明确拒绝。
disable-iff guard 和时序层次保留，X/Z-sensitive 操作符拒绝。

新增 C++ `consflow_refresh_roots`，按 terminal attempt、Job、Result 路径、
source entry 与根实例精确关联新资格判定，仅刷新原来未确认的 root 链。
生成新文件，保留原链、求解计数、历史墙钟及已经得到的 excluded 结论。
新 qualification 成本单独记在 `root_refresh`。

## 2. 验证与独立审阅

- 原 native qualification 回归：1086 条通过。
- Tiny 保存输入：65 条检查通过，包括 4 个正例、批量缓存，以及改错
  阈值、层级、位段、signed cast、reset guard、clock edge、past depth、
  delay、端口连接和 X/Z-sensitive 操作符后的拒绝。
- PLENA 保存输入：目标 14 条全部匹配；同一 product 副本中改坏 4 条
  （位段、past depth、阈值、mask 位移），4 条均拒绝，余下 10 条仍匹配。
- refresh 检查：错误 attempt、Job、Result 引用和失败的 qualification
  被拒；未确认保持 below；既有 verified 与新 refuted 合并为 conflict；
  原求解成本、candidate 和 ladder 逐字段保持。
- 独立审阅发现并修正了两个问题：不能用 target 自己的 alias 证明连接
  相同；不能把 source prefix 注入 product 当作实际编译环境。最终复核
  未发现新增规则的必修问题。

检查入口：

```text
ctest --test-dir build -R '^qualification$' --output-on-failure
build/test_root_readback JOB PRODUCT FRESH_WORK
bash test/tools/root_readback_plena_check.sh HELPER JOB PRODUCT BASELINE_DB FRESH_WORK
bash test/tools/root_refresh_check.sh HELPER OLD_REPLAY NEW_LEDGER FRESH_WORK
```

专项证据：`test-output/qualification/root-controls-v3.txt`、
`plena-root-controls-v1.txt`、`root-refresh-controls-v1.txt`。
它们位于上述实现工作树，controlled 副本从未提交给 solver。

## 3. 最终保存输入核查

最终运行位于原 tmux `cons-exp:astra-eval`，使用数据库副本。
运行目录：

```text
/home/magna/Projects/research/veval-runs/isca-20261004-01/operator/native-root-readback-v1/
```

`run.sh` 保存完整步骤，`workflow.log` 保存执行输出，`consumer-commit.txt`
固定消费者版本；原 `operator/tmux-workflow.txt` 已追加操作记录。
两个设计分别输出 `inputs.json`、`consflow.sqlite`、`lift.json`、
`lift.json.qualification.json`、`replay.json`。

2026-10-06 10:52:56 BST 正常结束，EXIT=0。

- Tiny：24 份保存的 Result 重新核查；原来被 reader 挡住的 3 条全部确认。
  source 状态为 9 verified、3 refuted、9 unknown。
  qualification 总墙钟 **0.814 s**，typed readback 1 次，缓存命中 2 次。
- PLENA：443 份保存的 Result 重新核查；被 reader 挡住的 14 条全部确认。
  source 状态由 11 verified / 24 refuted / 63 refuted-below / 105 unknown
  更新为 **11 verified / 38 refuted / 49 refuted-below / 105 unknown**。
  qualification 总墙钟 **105.749 s**，其中一次 typed readback **103.669 s**，
  后续 13 次复用该批次答案。
- 两边 qualification audit 的 reason 均为 null；17 条旧阻塞全部关闭。
  新增确认的 source refutation 是 **Tiny 3 + PLENA 14**；没有新增 solver Job。
- PLENA 原 7 条 excluded-at、38 条 root-reached、49 条 undecided-at 的
  停止位置保持。原祖先求解墙钟 **38695.291508 s**（包括此前中断成本）
  保留，新资格核查成本单列，不计成新的 solver 成本。

这 17 条确认来自已有根 Result 和完整上下文核查。不能将它们记作本轮
新运行发现的 17 个硬件 bug，也不能把原已有 24 条 PLENA refuted 记作新增。

## 4. 范围

本轮只补根表达式读回；不覆盖任意跨作用域内部信号改名、任意语法或
带动态/越界位移的等价判定。所有受限分支保留明确的拒绝原因。
Coral 的关系编码问题、49 条 PLENA ancestor undecided，以及 E5/direct
均不属于本轮。本轮不修改任何 benchmark、源性质、solver verdict 或预算协议。
