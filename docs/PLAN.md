# 总计划

三步走(Leiqi 定序):**1 完成 benchmark → 2 修复工具 → 3 跑实验**。
已完成的分计划(PLAN-1、PLAN-2)已删除,过程与实测数据在 git 历史
(`e6d21c9` 及之前)。

## 0. 当前批次(2026-08-01 晚,1b/2b 已交货,待验收跑收口)

顺序与分工,执行中:

**分工更新(Leiqi 2026-08-01):1b/2b 后由 Leiqi 交给 root Agent 执行;
以下提交已落 main。**

本批交付与验证汇总见 [REPORT-1b-2b.md](REPORT-1b-2b.md)。

1. ~~R3 brk_sticky 合并~~ **已完成**(裁定后、分工令前,本 session 执行:
   82→81,其余 81 条逐字节核对通过;BENCHMARK.md 计数已改,TODO §11a 关)
2. ~~**PLAN-1b 续写**~~ **已完成**(commit `87cfca8`,120→168,+48;
   既有 120 条逐字节不动)；任务书
   [PLAN-1b-spec-expansion.md](PLAN-1b-spec-expansion.md) 自足;起点是
   coverage 文档里已有的 coral 应许清单(161 行,三步法 1/2 步的样例)。
3. ~~**R1 already-local 导出 + R2 σ 合同并入产物**~~ **已完成**
   (R1 `70567ee`,R2 `61e9773`;42/42;design-stated 分母独立)。任务书
   [PLAN-2b-ruled-fixes.md](PLAN-2b-ruled-fixes.md)。
4. **下一步**:2、3 已落地并过单元 review;收口仍需 **六个验收跑**
   (五 benchmark + PLENA_full 整芯片,已批)→ `make table` 第一轮表。

**review 清单(交付时逐项过):** 既有性质逐字节核对输出;新性质出处块
完整、条款可对 PDF;方向试金石抽查(遮住实现读意图句);近重复比对;
回归例数只增不减;验收跑的落地数与 spec 增量对得上;JSON/产物字节变化
只在裁定允许的范围内。

两条纪律,贯穿全程:

- 日常测试只用单元语料(`make test`,现 42 例);全量跑动须 Leiqi 点名。
- 工具是工具,实验是实验,benchmark 是 benchmark;subagent 一律 Opus 5
  显式指定。

---

## 1. benchmark —— 结构与语料扩写已完成,待新基线验收

**完成的**(2026-08-01,已提交):六个同构单元(4×PLENA + coral-npu +
tiny-tpu),各含 rtl/ + netlist/ + spec/ + config.mk;子树网表一律从芯片
网表抽取(单独综合吃默认参数 = 另一个设计,fp_sfu 实测 16≠12 位);spec
无 tsv、按 12 类分节、出处在注释;首轮审计 +12 条,全库 121 条。
五个非芯片 benchmark 验收全绿、全部 round-trip:fp_sfu 21/21、
systolic 111/111、mcu 17/17、coral 4/4、tinytpu 13/13。

**PLAN-1b 已完成**(commit `87cfca8`):coral 4→16,tinytpu 6→11,
PLENA_full 81→112;全库 120→168(+48)。既有 120 条逐字节核对不动;
应许清单的 written/existing/rejected/pending/blocked 去向已回填 coverage。
**review 已过(本 session,独立复现)**:47/48 干净,条款对 PDF 属实;
1 条返修在案(`coral_vadd_group_alignment` 的 vd 位,见 PLAN-1c C0)。

**优先级裁定(2026-08-01 晚)**:PLENA 三个子模块 benchmark
(systolic/mcu/fp_sfu)降为**工具测试夹具**——当初就是为快速测试工具写
的,不再投入 spec,其空格子(含 numeric-format 的两份标准文档)不再追。
正事是三颗芯片:PLENA_full(112)、coral-npu(16,但零传播——边界立在
叶子模块)、tiny-tpu(11)。

**进行中 → [PLAN-1c-chip-boundaries.md](PLAN-1c-chip-boundaries.md)**:
C0 vd 返修 → C1 coral 顶层边界(主攻:RvvCore top,验收硬杠=出现真实
传播)→ C2 decode 第二轮从账里捞 → C3 tinytpu 适度补。执行归 Leiqi 的
Agent,验收归 opus5-high subagent。

**PLENA_full 整芯片验收已跑(2026-08-01 20:28,8m48s)**:112 条 →
**453 full + 94 partial,547/547 round-trip**;290 assert + 257 assume;
产物 3,941 份(453 equivalent / **199 design-stated** / 94 partial /
397,320 notice);frontend 拒收清单**空**——今天全部新性质均可转换。

**table.py 两个账目 bug(排队修;修好前 PLENA_full 与 coral 的表一律
不得引用、不得对 coral 跑 `make table`)**:
① `kinds()` 通配 `spec/*.sv`,把 ext 批 4 条混进冻结表(116≠112,
response-causality 整行幻影)——修法:排除 `ext_*`;
② coral 现有两个**嵌套**边界的 spec 文件,同一通配会把 19+32 加成一行
51 条 intent——正犯 Agent.md 第 7 条"嵌套表永不相加"。修法:表按
(benchmark, TOP) 分行,kinds 只读与该 TOP 匹配的 spec 文件。

**剩余收口**:coral 双边界 + tinytpu 验收跑(等 C1/C3 落地);三个夹具
只冒烟;`make table` 第一轮芯片级表(等 table.py 修)。

## 2. 工具 —— 本批修复已完成

**完成的**(2026-08-01,已提交,42 例回归全绿):产物形态(netlist+Spec+top
→ `Result/<bench>Spec/<module>_spec.sv`,Tier-1+Tier-2 逐条标 claim,其余
皆 log);prove 喂 assume(四方向回归);打印树跟随 rebase(修掉"认证子模块
的位、打印父模块的名");transportDown 拆五件、三轴入类型、传播签名够不到
延迟边;证书 3 跳 + 64MiB 硬上限 + complete:false、landing 一条不丢;
BLACKBOX-INTERFACE 能发;expr2verilog 位选差一已修(vendored)。

**如实记录的"没有"**:三个网表零条动态索引端口绑定——DYNAMIC-SELECT
没有可抄的真实形状,不发明语料;WIDTH-TYPE 三个真实形状已钉进语料。

**本批新增完成**:already-local 逐 fate 导出(R1);σ 常量输入合同以
`claim: design-stated` 并入 module spec、按实例编号、独立计数(R2)。

**余项**:irep intern 留 PLAN-3;claim 升为类型仍待裁定(TODO §1)。

## 3. 实验 —— 按裁定压着,入口已就绪

**完成的定义:每个 benchmark 一张表,表从 log 生成、可一键复算;论文引用
的每个数字都出自这一轮,旧数字(157/796/43 模块/519,781 口径)一律作废。**

- 入口:`make run BENCH=X` → `make table`;四个 PLENA 表并排,**永不相加**
- `scripts/run.py`(旧实验入口)已知失效:仍指向已收掉的
  `benchmark/PLENA/design/*`;重建时改指各 benchmark 自己的 `rtl/`
- `table.py` 重建时补"spec 里没分类的性质不得被静默跳过"的红线(§4.7)
- 实验清单(每项按当时冻结的裁定执行):
  1. 六个 benchmark 的 transport 表
  2. 证明侧:module_spec + assume 喂进 prove,systolic 基线复测
  3. drift 门(验收:REGISTERED 25/25、CROSS-CLOCK 0)
  4. coral 预言验证(intent 落整根/切片,computed≈0;先写死再跑)
  5. 常量绑定 assume 实验(独立批次,永不并入主数)
  6. A6 全量(等证书 intern 裁定)
  7. ext_20260801 批(独立 top、独立 run,照实报)

## 4. 裁定与执行队列

**2026-08-01 已裁定四项**(执行记录在
[PLAN-2b-ruled-fixes.md](PLAN-2b-ruled-fixes.md)):already-local 导出
(R1)已完成;σ 合同并入产物、design-stated 单独一节、按实例编号、分母
单列(R2)已完成;brk_sticky 合并 82→81(R3)已完成;irep intern 拖到 §3
连复核器一起重建(已记入 §3.6)。

**本批下一步(已批):**扩写后的五个子 benchmark + PLENA_full 整芯片验收,
随后 `make table` 形成第一轮新表。

**仍待裁定 / 待 Leiqi 动作(验收后更新):**

1. **LMUL 选择位**(验收新发现,正中 C0 那条):架构 vtype.vlmul 是
   `lmul_orig`=inst[2:0],inst[5:3] 是 coral 化简后的**有效** LMUL
   (REDUCE_LMUL=1,RvvFrontEnd.sv:250/254)。既有两条 decode 性质
   (`coral_valid_lmul_supported`、`coral_vadd_group_alignment` 的选择位)
   引的是架构条款却选在 [5:3]——化简后是弱化(架构 LMUL=8 只查 vd%2)。
   既有性质不可动,裁:改选 [2:0] / 保留并注记 / 记为发现。
2. **tinytpu 两案**:`tpu_empty_weight_cmd_quiet` 预计被证否(验收独立
   确认 unified_buffer.sv:185 与尺寸无关)——改判/保留/记发现;
   D7 守卫不对称(`tpu_empty_input_cmd_quiet`)下轮修或说明。
3. **coral 双边界的 --out/--log 覆盖**:要并排就得归档或 Makefile 加
   边界后缀(动 Makefile 需裁定);decode 边界现行数字待验收批次重测。
4. **R2 类名案**(c13–c17/k20–k26,现跨两个边界):RVV 运行时配置态
   合法性挂在 `build-configuration-legality` 名下是否改名。
5. coral 两处"实现疑似违背标准"(vill 未清零 vtype 其余位,§3.4.4
   shall;inst_ready 无复位限定)——证明轮裁决。
6. **OCP MX / IEEE 754 文档入 RelatedWork/**(已降级,夹具解封用)。
7. `table.py` 全覆盖红线是否重建(见 §3)。
