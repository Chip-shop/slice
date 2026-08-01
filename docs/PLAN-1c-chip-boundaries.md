# 计划 1c:三颗芯片的边界(coral 顶层为主攻)

状态:**已定稿,未执行**。执行归 Leiqi 安排的 Agent;验收由 opus5-high
subagent 做(Leiqi 2026-08-01 裁定)。规则照 `Agent.md`,方向铁律照
PLAN-1b(该有才写,三步法,前一步不完不进后一步)。

优先级裁定(Leiqi 2026-08-01):**PLENA 的三个子模块 benchmark
(systolic/mcu/fp_sfu)降为极低优先级——它们只是为快速测试工具写的。**
不再投入 spec;保留为工具冒烟夹具;它们的 numeric-format 等空格子不再
追(OCP MX / IEEE 754 入库随之降级为"有了再说")。正事是三颗芯片:
PLENA_full、coral-npu、tiny-tpu。

## C0. 返修(前置,几分钟)

`coral_vadd_group_alignment` 的 vd 位:LMUL=2/4/8 三臂应检
`inst[62]` / `inst[63:62]` / `inst[64:62]`(vd=insn[11:7]→inst[66:62],
对齐约束在低位);现文错检 `inst[66]` / `[67:66]` / `[68:66]`。
vs1/vs2 两组不动。验收:位段对 RVVCmd 布局逐位核;其余 167 条逐字节不变。

## C1. coral 顶层边界(主攻——让 coral 成为第二颗 transport 芯片)

**动机(验收实测):现 decode 边界 4 full / 0 blocked / 1 份产物——性质
全落在模块自身,零传播。** coral 目前是 provenance 展品,不是 transport
论据;PLENA_full 的 112 条沿全树广播,coral 没有对应物。

- 新 spec:`benchmark/coral-npu/spec/rvvcore_spec.sv`,top 直接包
  `RvvCore`(网表顶层,1479 模块已就位)。三步法从"RVV 核对 scalar core
  的接口该承诺什么"起步:指令供给通道(insn + valid/ready 族)、写回/
  完成接口、vector CSR 状态一致性、trap/illegal 上报——每条找 RVV 条款,
  引不到条款的按设计声明分级,照实标。
- decode 边界保留为嵌套子边界(与 PLENA_full/mcu 同构;两表并排永不相加)。
- config.mk 改双边界(照 PLENA 四边界的先例:一份 netlist,多个 SPEC/TOP
  由 Makefile 变量选)——**接口变量名不动**,动之前在 PLAN.md 记一笔。
- 验收标准里加一条硬杠:**顶层边界必须产生真实传播**——落地模块数 > 1、
  出现 blocked(说明真的在树上走了),否则边界立错了。

## C2. coral decode 第二轮(从账里捞,不另起炉灶)

PLAN-1b 应许清单里 coral 还挂着:pending-ruling 4 项(请 Leiqi 逐条裁)、
rejected 里凡"绑定后改判"可能性的复查一遍;§19 listing 的保留空格若按
"每列一个代表"先例扩,须先在清单里立应许再落笔。

## C3. tiny-tpu 补格子(适度,+5~10 量级)

诚实上限低(教学设计、无文档、全 rtl-inferred),不硬凑。可攻的格子:
T-payload(载荷在 valid 期稳定)、R1(指令/配置接口编码)、
T-handshake 未覆盖的通路。每条 file:line 出处,照 1b 现例。

## 验收(opus5-high subagent)

照 PLAN.md §0 review 清单,外加:C0 位段逐位核;C1 传播硬杠
(落地模块数、blocked 出现);新增条目条款对 PDF;168 条(C0 后 167+1)
既有文本逐字节不变。全过之后:**验收跑批次** = PLENA_full 整芯片(已批)
+ coral 双边界 + tinytpu;三个 PLENA 子模块夹具只跑冒烟。然后
`make table`,第一轮芯片级表。
