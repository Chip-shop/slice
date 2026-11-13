# RvvCore specification coverage

The 2026-11-01 review draft is `rvvcore_spec.sv`: **865 assertions and 50 assumptions** (49 environment clauses and one reset contract). The previous 277 assertions and all assumptions remain unchanged. This is a Zve32x / VLEN=128 RvvCore specification, not whole-Coral coverage.

[coverage-additions.csv](coverage-additions.csv) maps each of the 588 new labels to a requirement, source and scope. The count is not a coverage percentage: a width or encoding form can require another assertion, and a single assertion can check every lane.

| Rule family | Added checks | Remaining scope |
|---|---|---|
| Integer, fixed-point, mask, reduction and permutation encodings | 202 acceptance checks derived from the RVV encoding table, including unary selectors | One legal configuration per form; not all VL/SEW/LMUL, overlap or mask cases |
| Vector memory instructions | 234 acceptance checks: load/store modes, EEW, segment counts, mask, whole-register and fault-only-first forms | Memory data, addresses, exceptions and complete transfers |
| Integer arithmetic / fixed point | 69 add/subtract, min/max, saturation, averaging, logical and shift rules; 8/16/32-bit operands | Widening/narrowing arithmetic and clipping; `vxsat`; inactive elements and retirement |
| Multiply / MAC / fractional multiply | 27 result rules, one actual execution unit | Widened results, additional units and retirement |
| Divide / remainder | 12 response rules, one physical divider per width; real handshake operands stored in specification monitors | Completion, all lanes, monitor lowering and retirement |
| Mask / permutation | 8 Boolean mask, 3 VID, 3 merge, 6 sign/zero extension rules | Popcount/first-set, gather, slide, compress and other micro-ops; architectural masks |
| Integer reduction | 24 pair-combine rules on one real reduction-tree ALU | Entire vector, initial accumulator and masked reduction |
| CSR, illegal configuration, reset, interfaces and storage | Inherited source requirements | Existing clauses are not an exhaustive RVV conformance suite |

The arithmetic rules compare execution-unit data, not committed architectural state. In particular, raw `w_data` does not establish the write mask, tail/prestart handling or `w_valid`. Legal acceptance has no output-valid condition in its antecedent; checking a decoded field after acceptance remains a separate question.

The numerical reference uses RVV integer equations. Pure reference functions are assigned to combinational wires because the current veval frontend rejects function calls directly in SVA. Divider monitor registers are specification state, not new hardware assumptions. Neither source compilation nor numerical tests establish that these helpers will lower to a selected module. That must be measured separately.

Sources: fixed [RVV v1.0 specification](https://github.com/riscvarchive/riscv-v-spec/blob/v1.0/v-spec.adoc) and its [encoding table](https://github.com/riscvarchive/riscv-v-spec/blob/v1.0/inst-table.adoc). Actual hierarchy and bit layouts come from this checkout's saved full RvvCore netlist and headers.

From the repository root:

```sh
python3 test/tools/specification_source_check.py coral
python3 test/tools/specification_numeric_reference.py
build/veval automaton benchmark/coral-npu/spec/rvvcore_spec.sv \
  benchmark/coral-npu/netlist/design.v --top rvvcore_spec
```

These are source/reference checks, not a solver campaign. Keep existing experiment snapshots intact; use a new run directory when this expanded source is measured.

## 2026-11-03：独立的 assume 传播实验

原 865 /50 源不变。新 [assumption-propagation/](assumption-propagation/README.md) 将高层环境与 authored local P 分开：core 802 P /50 A（旧句复用）、decode 538 P /4 A（436 条前提分离、102 个新 SEW 实例）、MULMAC 30 P /2 A（27 旧 +3 新控制规则）。三组有重叠，不合并成新的无重复总条数。新参数覆盖 21 个普通整数助记符的 51 个形式，SEW=16/32；VL=1 与单位 LMUL 的限制保留。主 property 传播入口 `propagation/cases.tsv` 不变。

全部译码源前件可满足，538 条生成成功；仅做了六条求解消融，4 proved /2 归纳未闭合；MAC 三条新控制要求在父层证明。完整结果与未支持的数值/局部产物路径见 docs/user 当前交接，不能称为全 ISA 或全量验证完成。
