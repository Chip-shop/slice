# 计划 2b:已裁定的收尾三件(未执行)

2026-08-01 Leiqi 四项裁定的执行队列。**只是计划,未启动**;执行时一个
Opus 5 subagent(显式 `model: opus`),规则照 `Agent.md`。第四项裁定
(irep intern 拖到 PLAN-3 连复核器一起重建)不在此队列,已记入 PLAN.md §3。

## R1. already-local 的 JSON 导出

- 裁定:现在加。旧 JSON 消费者已全部删除,`--json` 字节变化已获准。
- 位置已知:`EdgeFact::Kind::AlreadyLocal`(PropertyTransport.h:159)已在
  三轴里,只差 writeJson 输出一个字段(建议 `"edge": "already-local"`,或
  逐信号 fate 上的等价标注——执行者按 JSON 现状选最小改动)。
- 验收:单元语料 JSON 里该字段可见;42 例回归全绿;PD2-015 的"31 条单独
  统计、不入分母"从此可由下游机械落地(落地本身属 PLAN-3 的 table)。

## R2. σ 接死合同并入 module_spec.sv

- 裁定:并入,单独一节。三个子决定同时定下:
  时钟用产物既有的 `clockPort` 约定;编号**按实例**(不全局);
  分母永远单列,**不入 Tier-1 计数**。
- 做法:`writeModuleSpecs` 里对每实例收 `BindingKind::Constant` 的输入
  绑定,产 `claim: design-stated` 一节(`assume property`,注释写明"设计
  自述、按构造被蕴含,不是 broadcast intent");`ModuleSpecStats` 加
  独立计数;`veval contracts` 命令保留(stdout 快速查看用)。
- 验收:新增单元语料一份(接死形状从真实网表抄——`plena` 里 836 条里挑
  一个形状);产物文件里该节与 Tier-1 隔开、计数分列;42+ 回归全绿。

## R3. brk_sticky 合并(82→81)——**必须等 PLAN-1b agent 交货后执行**

- 裁定:合并。删 `brk_sticky`,保留 `isa_break_is_final`(带叙述那条)。
- 时序约束:PLENA_full/spec 正被 1b agent 编辑,现在动会撞它的逐字节
  核对。1b 交货、Leiqi 审完 diff 之后再动。
- 连带:execution-state-sequencing 节 banner 里"重复,待裁定"的注释段
  删掉换成一句合并记录;BENCHMARK.md 的 intent 计数改;
  docs/TODO.md §11a 关闭。
- 验收:全库性质计数 −1;除删除与注释更新外其余逐字节不变。
