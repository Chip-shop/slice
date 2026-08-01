# TODO

工具本身的问题。实验欠账不记在这里(见 docs/PLAN.md §3)。

**状态账(2026-08-01,PLAN-2 一轮之后)**:§2/§3/§4 已修(三轴入类型、
transportDown 拆分、传播签名隔离);§5 已修(prove 喂 assume);§6 已修
2/3(跳数界+体积界,irep intern 待裁定);§7 已修(判据接进符号集);
§8 已普查(DYNAMIC-SELECT 零真实形状,不发明;WIDTH-TYPE 语料已钉);
§9 已被 Makefile 入口取代;§10/§11 已执行。§11a 已关(2026-08-01 裁定:合并,82→81)。**仍开着的:§1(claim 仍是
注释不是类型)、§12、§13(已裁定现在加,PLAN-2b R1)。**

按严重程度排,不按发现顺序。

---

## 1. 产物的"声称强度"在结构里没有位置

四种产物,四种强度,而结构上区分不了:

| 产物 | 声称 |
|---|---|
| Tier-1 constraint | **等价** —— 子模块证了 = 父模块那条成立 |
| Tier-2 notice | 不声称 —— 注释形态,不可编译 |
| σ 接死合同 | 设计自述 —— 按构造被设计蕴含 |
| 延迟合同(未做) | 推论 —— 更弱,不等价 |

现在靠四个不同的出口函数拼出来,强度只写在注释和文档里。
**把 796 和 836 混起来是最容易犯、最伤论点的错误,而代码拦不住。**
写 `veval contracts` 时只能在注释里写一句 "different claim, separate
column",那不是防线。

需要:一个共同的产物模型,`claim` 是其中的一等字段;混合两种强度的输出
在类型上不可能构造出来。

## 2. 归因与传播的隔离靠约定,不靠类型

传播绝不能读 `trans()`——否则会把"隔一拍到达"当成"同一根线"。现在的
保证是两条**约定**:传播那条路不传 `Attribution` 参数;`--blind` CI 对比
带与不带时落地是否逐条相同。

**类型上它是拿得到的**,只是我们没传。加 `--hops` 时差点传错。

需要:传播的函数签名在类型上就够不到延迟边。

## 3. `transportDown` 什么都干

建索引、逐信号判定、归因、回代检查、证书导出全在一个函数里,签名六个
参数。今天为加 `--hops`、路由打点、abort 原子改了它三次,每次都要小心
不碰到别的路径。

## 4. 三根轴挤在一个 `SignalFate` 里

今天才把它们分清楚:

| 轴 | 数据来源 |
|---|---|
| 边的种类(whole / 切片 / 常量 / computed) | `invar()` |
| 没有边时的下落(no-relation / seq-registered) | `trans()` |
| 观察的角色(普通 / abort-atom) | 属性语法 |

数据结构还是一个扁平的 `reasons` 数组加几个字符串;`path` 是今天临时加的
`vector<string>`。

## 5. `prove` 不把 assume 一起喂进去

`systolic` 边界实测:**109 条落地,109 条 refuted,0 条成立**。几乎可以
肯定是模块单独展开时输入全自由,而本该约束它们的 assume 没进去。

工具**知道**哪些 landing 是 assume(`Transport::isAssumptionHere`),
但 `prove` 那条路没用它。

这是功能缺口不是结构问题,而且能立刻验证:挑一个模块,手动把它的 assume
加进去再证一次,看 verdict 变不变。

## 6. 证书导出没有体积界

闭包按 8 跳导出,而 8 跳可达约 67,000 结点;irep 序列化又把共享的类型
子树逐份展开。整芯片边界写到 **189 GB** 还在长,已终止删除。

**给搜索定了跳数界却没给导出定体积界。** 修法:闭包跳数降到 2–3、类型
intern、硬体积上限(超了置 `complete: false`,复核器记 unverified 而不是
放过)。**修完才能重跑 A6 全量**,在那之前论文措辞限定不解除。

## 7. `BLACKBOX-INTERFACE` 发不出来

`looksBlackboxed()` 恒返回 false。测得的事实:PLENA 网表 3,941 个模块里
有 3 个无体(两块标量 SRAM + 向量 SRAM,`plena_netlist.sh` 故意黑盒),
coral 0,tinytpu 0;黑盒实例**在**连接图里
(`vector_sram_spec.u_dut.vect_storage`),10 条传播在它上面被拒。
**目标是真的。**

试过的判据"有绑定、无输出"**不成立**:那个实例是 12 in / 2 out,端口方向
来自模块头,黑盒照样有;该边界 508 个实例里零个只有输入。

可用的判据:黑盒不贡献任何内部信号,故测"实例路径下是否存在非端口符号"。
需要把符号集接进这个判定,不在原工期估计里。状态维持 `cannot-fire`。

## 8. `DYNAMIC-SELECT` / `WIDTH-TYPE` 从未测过

代码在,任何语料上都没触发过。各需一份**从真实网表抄形状**的语料才能
标"能发"。在那之前状态列写 `untested`。

## 9. 九个分析脚本不在 runner 里

`manifest` / `notice_render` / `check_roundtrip` / `drift_gate` /
`reach_depth` / `path_census` / `sentence_census` / `reason_check` /
`constraint_table` 全部手动跑。

"跑一次完整实验"现在是:runner 跑到 `out.json` 就停,后面接六七条命令,
数字散在终端里,报告靠手抄。

## 10. 目录布局 —— 已执行(2026-08-01)

四个自足 benchmark(`PLENA_full/systolic/mcu/fp_sfu`,各含
`rtl/ netlist/ spec/` 与一键 `netlist.sh`),回归语料在 `test/tools/`。
遗留:`plena-drift` / `plena-drift2` 两个名字仍要改成说人话的;
runner key 因搬家全变,重跑后冻结记录里的 key 要跟着改。

## 11. 出处标注 —— benchmark 侧已完成,实验脚本侧未接(2026-08-01)

tsv 已删。出处在 spec 内按 kind 分 section,banner 里 `// field: value`
为该类默认值,单条属性上方同形行覆盖之。已核对:107 条的五字段与被删
tsv 逐条一致,性质文本与 HEAD 逐字节相同。

**未接的一头:`constraint_table.py` 仍指向已删除的
`benchmark/PLENA/spec/constraints.tsv`,现在必然报错。** 要改成扫 spec
注释;属实验脚本,按"工具/实验分界"待 Leiqi 点头后动。

## 11a. 分 kind 相邻后暴露的一个重复,待裁定

`isa_break_is_final` 与 `brk_sticky` 是同一条性质的两个名字
(`system_break |=> system_break`,同钟同 abort)。原文件里相隔 200 行,
按 kind 排到一起才看见。语料已冻结、82 是已报数,**未合并**,已在
spec 注释里点名。两义:合并则总数变 81 并需说明;保留则每个落点计两次。

## 12. 分母不跟着数字走

796 / 424 / 836 三个数三个分母(候选对 / concerned 对 / 端口绑定),现在
靠报告的文字说明,格式里没有字段。并排出现时读者会默认同一个分母。

同理"覆盖"有三种单位:源模块 43/86、实例 190/3,941、合同实例 500/3,941。

## 13. `already-local` 的记账不合规

PD2-20260801-015 裁定它"不入候选全集、不入任何分母、单独统计"。796 条里
有 31 条碰到它,现在还混在里面,未拆。
