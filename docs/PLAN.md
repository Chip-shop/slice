# 总计划

三步走(Leiqi 定序):**1 完成 benchmark → 2 修复工具 → 3 跑实验**。
已完成的分计划(PLAN-1、PLAN-2)已删除,过程与实测数据在 git 历史
(`e6d21c9` 及之前)。

## 0. 当前批次(2026-08-01 晚,Leiqi:停 1b agent,做 plan,继续干完)

顺序与分工,执行中:

**分工(Leiqi 2026-08-01 裁定):本 session 只写 plan、只做 review;
一切执行由 Leiqi 安排给其他 Agent。**

1. ~~R3 brk_sticky 合并~~ **已完成**(裁定后、分工令前,本 session 执行:
   82→81,其余 81 条逐字节核对通过;BENCHMARK.md 计数已改,TODO §11a 关)
2. **PLAN-1b 续写** → 其他 Agent。任务书
   [PLAN-1b-spec-expansion.md](PLAN-1b-spec-expansion.md) 自足;起点是
   coverage 文档里已有的 coral 应许清单(161 行,三步法 1/2 步的样例)。
3. **R1 already-local 导出 + R2 σ 合同并入产物** → 其他 Agent。任务书
   [PLAN-2b-ruled-fixes.md](PLAN-2b-ruled-fixes.md)(R3 一节已标完成)。
   与 2 无文件交集,可并行。
4. 2、3 落地并 review 通过后收口:语料 + 回归 → **六个验收跑**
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

## 1. benchmark —— 结构完成,语料扩写进行中

**完成的**(2026-08-01,已提交):六个同构单元(4×PLENA + coral-npu +
tiny-tpu),各含 rtl/ + netlist/ + spec/ + config.mk;子树网表一律从芯片
网表抽取(单独综合吃默认参数 = 另一个设计,fp_sfu 实测 16≠12 位);spec
无 tsv、按 12 类分节、出处在注释;首轮审计 +12 条,全库 121 条。
五个非芯片 benchmark 验收全绿、全部 round-trip:fp_sfu 21/21、
systolic 111/111、mcu 17/17、coral 4/4、tinytpu 13/13。

**进行中**:PLAN-1b spec 扩写(coral / tinytpu / PLENA_full;方向铁律:
因为该有才写,三步法,配额压在应许清单上)。

**未做**:PLENA_full 整芯片验收跑(~7 分钟,待 Leiqi 点名)。

## 2. 工具 —— 可做的已做完,余项全部卡裁定

**完成的**(2026-08-01,已提交,42 例回归全绿):产物形态(netlist+Spec+top
→ `Result/<bench>Spec/<module>_spec.sv`,Tier-1+Tier-2 逐条标 claim,其余
皆 log);prove 喂 assume(四方向回归);打印树跟随 rebase(修掉"认证子模块
的位、打印父模块的名");transportDown 拆五件、三轴入类型、传播签名够不到
延迟边;证书 3 跳 + 64MiB 硬上限 + complete:false、landing 一条不丢;
BLACKBOX-INTERFACE 能发;expr2verilog 位选差一已修(vendored)。

**如实记录的"没有"**:三个网表零条动态索引端口绑定——DYNAMIC-SELECT
没有可抄的真实形状,不发明语料;WIDTH-TYPE 三个真实形状已钉进语料。

**余项 = 待裁定**(见 §4):irep intern、σ 合同并入产物、already-local
导出、claim 升为类型(TODO §1)。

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

**2026-08-01 已裁定四项**(执行队列在
[PLAN-2b-ruled-fixes.md](PLAN-2b-ruled-fixes.md),**未启动**):
already-local 现在加(R1);σ 合同并入产物、design-stated 单独一节、
按实例编号、分母单列(R2);brk_sticky 合并 82→81,**等 1b 交货后执行**
(R3);irep intern 拖到 §3 连复核器一起重建(已记入 §3.6)。

**仍待裁定 / 待 Leiqi 动作:**

1. **PLENA_full 整芯片验收跑**(~7 分钟)——1b 交货后连同五个 benchmark
   重跑一并批。
2. **OCP MX / IEEE 754 文档入 RelatedWork/**:systolic/mcu 的
   numeric-format 格子解封靠它。
3. `table.py` 全覆盖红线是否重建(见 §3)。
