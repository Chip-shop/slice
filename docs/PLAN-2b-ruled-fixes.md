# 计划 2b:已裁定的收尾(R1/R2/R3 已完成)

2026-08-01 Leiqi 四项裁定的执行队列。**执行归 Leiqi 安排的 Agent**,规则
照 `Agent.md`;Leiqi 随后把 R1/R2 交给 root Agent,本文件同步交货实测。
第四项裁定(irep intern 拖到 PLAN-3 连复核器一起重建)不在此队列,已记入
PLAN.md §3。

## R1. already-local 的 JSON 导出——**已完成(2026-08-01)**

- 裁定:现在加。旧 JSON 消费者已全部删除,`--json` 字节变化已获准。
- 位置已知:`EdgeFact::Kind::AlreadyLocal`(PropertyTransport.h:159)已在
  三轴里,只差 writeJson 输出一个字段(建议 `"edge": "already-local"`,或
  逐信号 fate 上的等价标注——执行者按 JSON 现状选最小改动)。
- 验收:单元语料 JSON 里该字段可见;42 例回归全绿;PD2-015 的"31 条单独
  统计、不入分母"从此可由下游机械落地(落地本身属 PLAN-3 的 table)。

**交货实测**(commit `70567ee`):`writeJson` 只给
`EdgeFact::Kind::AlreadyLocal` 的逐信号 fate 加
`"edge":"already-local"`,其他 JSON 结构不动;层次引用单元语料同时钉住
类型层与 JSON 层;`make test` 42/42。

## R2. σ 接死合同并入 module_spec.sv——**已完成(2026-08-01)**

- 裁定:并入,单独一节。三个子决定同时定下:
  时钟用产物既有的 `clockPort` 约定;编号**按实例**(不全局);
  分母永远单列,**不入 Tier-1 计数**。
- 做法:`writeModuleSpecs` 里对每实例收 `BindingKind::Constant` 的输入
  绑定,产 `claim: design-stated` 一节(`assume property`,注释写明"设计
  自述、按构造被蕴含,不是 broadcast intent");`ModuleSpecStats` 加
  独立计数;`veval contracts` 命令保留(stdout 快速查看用)。
- 验收:新增单元语料一份(接死形状从真实网表抄——`plena` 里 836 条里挑
  一个形状);产物文件里该节与 Tier-1 隔开、计数分列;42+ 回归全绿。

**交货实测**(commit `61e9773`):新增
`test/tools/constant_contract_unit.sv`,照抄
`benchmark/PLENA_full/netlist/design.v:671230` 的 `.stall(1'h0)` 形状。
三个实例各产 `sigma_tie_0`,其中一个没有 broadcast landing 仍会得到仅含
`design-stated` 的产物;单元统计为 2 equivalent / 3 design-stated,两分母
分列。时钟取既有 `clockPort`,注释明确"entailed by construction; not
broadcast intent";`veval contracts` 入口保留。收集只逐实例单遍扫自身
bindings,未引入跨实例二次扫描;`make test` 42/42。

**最终联合验证**:`make test` 42/42;`ctest --test-dir build
--output-on-failure` 4/4(含新增的 property_transport 回归)。六 benchmark
验收不属于本任务书,未在 2b 内启动。

## R3. brk_sticky 合并(82→81)——**已完成(2026-08-01)**

- 裁定:合并。删 `brk_sticky`,保留 `isa_break_is_final`。
- 实测:82→81,removed exactly brk_sticky,其余 81 条与 HEAD 逐字节相同;
  banner 换成合并记录;BENCHMARK.md 计数 82→81;TODO §11a 关闭。
- (原时序约束已消:1b agent 已停,当时未碰任何 spec 文件。)
