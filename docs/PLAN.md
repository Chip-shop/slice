# 总计划

三步走(Leiqi 定序):**1 完成 benchmark → 2 修复工具 → 3 跑实验**。
已完成的分计划(PLAN-1、PLAN-2)已删除,过程与实测数据在 git 历史
(`e6d21c9` 及之前)。当前唯一在执行的分计划:
[PLAN-1b-spec-expansion.md](PLAN-1b-spec-expansion.md)。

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

## 4. 待裁定(问 Leiqi,按急缓排)

1. **PLENA_full 整芯片验收跑**(~7 分钟)——批了 §1 就收口。
2. **irep 类型 intern**:证书体积 84–96% 在 landing 的 monitor 树上,
   intern 是对的刀;但动它必须连独立复核器一起改,复核器已随 scripts
   清空。裁:现在动(连复核器一起重建)还是等 §3 时代。
3. **σ 接死合同并入产物**:836 条 design-stated assume 现只打 stdout;
   并入 `module_spec.sv` 需定三件事——用哪个时钟、`sigma_tie_<n>` 全局
   编号还是按实例、836 挂在哪个分母上。
4. **`brk_sticky` 与 `isa_break_is_final` 同文重复**:合并则 82→81 并
   更正已报数;保留则每个落点计两次。
5. **already-local 的 JSON 导出**:三轴重构后只差一行,但会变 `--json`
   字节;PD2-015 裁定的"单独统计"才能落地。
6. **OCP MX / IEEE 754 文档入 RelatedWork/**:systolic/mcu 的
   numeric-format 格子解封靠它。
7. `table.py` 全覆盖红线是否重建(见 §3)。
