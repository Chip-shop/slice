# PLAN-1b / PLAN-2b 交付报告

日期:2026-08-01  
状态:**两份任务书已完成;六 benchmark 新基线验收待独立收口**

关联文件:

- [PLAN-1b-spec-expansion.md](PLAN-1b-spec-expansion.md)
- [PLAN-2b-ruled-fixes.md](PLAN-2b-ruled-fixes.md)
- [benchmark-coverage.md](benchmark-coverage.md)
- [PLAN.md](PLAN.md)

## 1. 交付摘要

本批完成两条互不重叠的工作线:

1. 扩写 coral-npu、tiny-tpu、PLENA_full 的边界 spec,严格按“先列角色应许、
   再坐实出处、最后绑定信号”的三步法执行。
2. 落地已裁定的工具修复:R1 导出 already-local;R2 把 σ 常量输入绑定作为
   独立的 `claim: design-stated` 合同并入 module spec。

spec 总数由 **120 增至 168**,净增 48 条。工具单元回归为 **42/42**,
CTest 为 **4/4**。工作中未启动六个 benchmark 的 transport 验收;该批次
属于总计划下一阶段,不能与本报告的单元验证混称。

## 2. PLAN-1b:spec 扩写

### 2.1 数量结果

| benchmark | 执行前 | 新增 | 执行后 |
|---|---:|---:|---:|
| coral-npu | 4 | 12 | 16 |
| tiny-tpu | 6 | 5 | 11 |
| PLENA_full | 81 | 31 | 112 |
| 六 benchmark 合计 | 120 | 48 | 168 |

任务书原写“既有 121 条”;R3 已在 1b 执行前合并重复的 `brk_sticky`,故本批
实际冻结基线是 120。逐 property body 核对结果为 baseline=120、
preserved=120、mismatch=0。

### 2.2 应许清单与归因

36 个“benchmark × 类”格子全部填写。每格至少有三条角色应许,或明确说明
该角色为何没有此类承诺。coral 在绑定阶段根据 RVV §3.4.4 补入 `vill`
应许 c3b,所以最终共 **112 个应许项**,不是初始的 108 个。

| 去向 | coral | tiny-tpu | PLENA_full | 合计 |
|---|---:|---:|---:|---:|
| written | 12 | 5 | 13 | 30 项 / 48 properties |
| 已有性质覆盖 | 4 | 4 | 15 | 23 |
| rejected / 角色无此承诺 | 21 | 24 | 7 | 52 |
| pending-ruling | 0 | 2 | 2 | 4 |
| blocked-doc-missing | 0 | 1 | 2 | 3 |

完整逐项去向见 [benchmark-coverage.md](benchmark-coverage.md)。未找到出处的
承诺没有强行落为 property;OCP MX 文档缺失、tiny-tpu 影子权重互锁等仍按
blocked/pending 如实保留。

### 2.3 三个 benchmark 的主要增量

- coral-npu:补齐 vill/vsew/LMUL/vl/SEW 配置合法性、vadc/vsbc 与 vmv 字段
  依赖、寄存器组对齐、vd/v0 限制及两个保留编码惰性约束。外部依据逐条
  对照本地 RVV v1.0 PDF 的 §3.4、§5、§6、§11、§18.2、§19。
- tiny-tpu:补复位时影子权重切换与阵列结果静默、阵列空间维不越界、主机写
  指针不越界、空 weight 命令不得启动。没有为不存在的 ready 或单流事务
  语义发明合同。
- PLENA_full:补两条 scale 链复位/停机纪律、D 通道 valid 纪律、TL-UL
  A/D 合法性、decode 输出枚举/配置/互斥/地址对仗及未译码指令的其余通路
  静默约束。

三份修改 spec 均无重复 label,按去空白 property body 检查亦无重复。
PLENA_full 完成性复核另修正六处旧 `evidence_locator` 路径;只改出处注释,
全部 112 条 property body 保持不变。

## 3. PLAN-2b:已裁定工具修复

### 3.1 R1 already-local JSON

`EdgeFact::Kind::AlreadyLocal` 现在在逐信号 fate 上导出:

```json
"edge": "already-local"
```

其他 fate 的 JSON 结构不变。层次引用单元语料同时验证类型层确实产生
AlreadyLocal、导出的 JSON 可解析且该字段可机械筛选。PLAN-3 的下游因此
可以把 already-local 单列,不再通过空 `path` 猜测,也不把它放进 transport
分母。

### 3.2 R2 σ 常量合同

`writeModuleSpecs` 对每个实例收集 `BindingKind::Constant` 的输入绑定,并在
对应 `<module>_spec.sv` 中生成独立章节:

```systemverilog
// Sigma tie-off contracts. claim: design-stated.
// Design-stated and entailed by construction; these are not broadcast intent.
sigma_tie_0: assume property (@(posedge clk)
    stall == 1'b0);
```

三个已裁定子决定均落实:

- 时钟沿用该产物已有的 `clockPort` 约定;
- `sigma_tie_N` 在每个实例内从 0 重新编号;
- `ModuleSpecStats::designStated` 独立计数,不并入 `tier1`。

新增语料 `test/tools/constant_contract_unit.sv` 复刻 PLENA_full 网表中真实的
`.stall(1'h0)` 形状。实测生成三个 module spec:2 equivalent、
3 design-stated、0 partial、0 notice。第三个实例没有 broadcast landing,
仍得到只含 design-stated 的产物,没有凭空生成 equivalent intent。

`veval contracts` 命令保留作 stdout 快速查看入口。新收集路径只对每实例
自身 bindings 做一次线性扫描,没有新增“实例 × 全局绑定”二次循环。

## 4. 验证记录

| 验证 | 结果 |
|---|---|
| `make test` | 42/42 cases as expected |
| `ctest --test-dir build --output-on-failure` | 4/4 passed |
| already-local JSON 解析与筛选 | 1 个 fate 命中 |
| constant-contract 实际产物 | 3 files;2 equivalent;3 design-stated |
| per-instance 编号 | 3 个文件均为 `sigma_tie_0`,无非零编号 |
| 1b 新增 property | 48=12+5+31 |
| 既有 property body | 120/120 preserved,mismatch=0 |
| 新增 property 重复检查 | 0 duplicate labels;0 duplicate bodies |

## 5. 提交记录

| commit | 内容 |
|---|---|
| `87cfca8` | 扩写三个 boundary spec 并回填 coverage |
| `70567ee` | 导出 already-local fate |
| `61e9773` | module spec 生成 design-stated σ 合同 |
| `ea0dc92` | 同步 PLAN-1b/2b 与总 PLAN 状态 |
| `80336d2` | 完成性复核并修正 PLENA evidence locator |

## 6. 后续边界

本报告不声称六 benchmark 的新语义基线已经验收。总 PLAN 下一步仍是依次
运行五个子 benchmark 与 PLENA_full 整芯片,核对 spec 增量与实际 landing,
再执行 `make table` 形成第一轮新表。该阶段会写 Result/log/tables,应作为
独立批次执行和报告。
