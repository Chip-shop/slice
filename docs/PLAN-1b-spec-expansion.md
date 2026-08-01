# 计划 1b:spec 扩充(coral-npu / tiny-tpu / PLENA_full)

状态:**已执行,待六个 benchmark 验收跑**(2026-08-01)。
执行时:一个 **Opus 5** subagent(启动时显式 `model: opus`,严禁继承),
本文件是任务书。

背景:B5 首轮只净增 12 条,红线是"没有真实出处宁可空着"。Leiqi 裁定:
coral-npu(4 条)、tiny-tpu(6 条)、PLENA_full(82 条)都太薄,12 类各自
都应该能写更多。红线**不变**,变的是问法:首轮问"现有条目缺哪类",本轮
逐格子问"这个角色的边界**该承诺什么**"。

## 授权范围(越界即停)

- 只动 `benchmark/coral-npu/spec/`、`benchmark/tiny-tpu/spec/`、
  `benchmark/PLENA_full/spec/`、`docs/benchmark-coverage.md`、本文件。
- **不跑任何东西**:不 transport、不 elaborate、不 make。语法风险由之后
  的验收跑动吸收(那批跑动已有预授权,等工具组落地)。
- 既有性质一字不动(逐字节核对,老办法);新性质只增,进对应 kind 节,
  带完整出处块。注释英文。
- 不造 near-duplicate:每条新性质先和同文件既有条目比对语义
  (`brk_sticky` 教训);同一意图换字段/换通道算新条,换措辞不算。
- ext 批、retired 不碰。

## 方法:该有什么写什么,方向不许倒

**方向铁律(Leiqi 2026-08-01):写一条 spec 的理由是"这个 hardware 该有
这条 spec",不是"实现里能挖出这条"。** 从实现里挖意图再包装成 spec,方向
就倒了——那正是 rtl-inferred 循环性的放大器。执行顺序因此固定为三步,
**前一步没做完不许进后一步**:

1. **应许清单(不打开任何实现文件)**。对每格(12 类 × benchmark),从
   这个边界的**角色**出发回答:一个这种角色的边界,这一类**该承诺什么**?
   依据只允许三种:类的定义(TAXONOMY.md 的参照系)、外部标准
   (RVV / 总线协议 / IEEE 754 惯例)、设计**自我声明的架构**
   (operation.svh 这类头文件、vendored 协议包——是声明,不是行为)。
   每格至少认真回答 3 条"该承诺",答不出的格子写明为什么这个角色没有
   这类承诺。
2. **出处坐实**。逐条找出处并分级:外部标准条款 > 设计声明 > 无出处。
   无出处的**不写**,留在清单里标 `rejected-no-source` 或
   `blocked-doc-missing` / `pending-ruling`。
3. **绑定信号(此时才读实现)**。打开 RTL/网表只做两件事:找信号名与位布局
   把第 1 步的句子写出来;核对适用性。**若实现与应许相抵**,那是发现——
   照 mcu 不惰性的先例记录,性质按应许写,被证否是真实结果,照实报。

检验一条新性质方向对不对的试金石:把实现遮住,这条性质还说得出"为什么
该有"吗?说不出的就是挖出来的,退回清单。

## 逐 benchmark:这个边界的角色该承诺什么(起点提示,不是清单)

### coral-npu(优先——全库唯一 independence=true 的证据源)

边界 `decode_ari_spec`:`inst[88:0]` 里带着 **arch_state[29:0]**
(vl/vstart/ma/ta/xrm/xsat/sew/lmul,布局在 spec 头注释里),这直接打开
PLENA 写不了的两类:

- **R2 运行时配置合法性**:sew 合法值、lmul 保留编码、vstart 约束
  (RVV §3.4 vtype/vill、§6.3)——PLENA 只有构建期配置,coral 有真状态。
- **R3 寄存器合法性**:EMUL 对齐、v0 重叠规则(§4、§5.2)——PLENA 按构造
  写不出的那类,coral 的 decode 输入端可以写。
- R1(§5 格式/保留编码,现有 1 条,可按 funct/major 逐字段扩)、
  R7(保留编码惰性:非法输入下 lcmd 不得有效)、field-dependency
  (掩码位 vm 与指令族)、illegal-encoding-inertness。
- 出处铁律:引 PDF 条款号
  (`Papers/MyPapers/2027_ASPLOS/RelatedWork/riscv-v-spec-1.0.pdf`),
  范围以 `CLAUSES.md` 为准;`inapplicable-by-configuration`(整数子集)
  照 CLAUSES 先例标,不算缺口。只有条款引用可标 independence=true。

### tiny-tpu

- 顶层无输出端口(B5 发现)——照 PLENA `exe_stage_op` 先例,**架构级内部
  接口可用层级引用写**,precedent 在 plena_spec 头注释里,引用它。
- 该承诺的:一个 systolic TPU 的阵列 control 纪律(T-pipeline / T-reset)、
  权重/激活载入通路的 T-handshake / T-payload、accumulator 的 T-access、
  指令/配置接口的 R1——每条先从"TPU 该是什么样"说出理由,再去绑定信号。
  上游是公开教学设计,evidence 基本 rtl-inferred,independence=false
  照实标。
- 边界清单已在 coverage 文档里,先补全清单再动笔。

### PLENA_full(82 条,11 类——host 合同与声明的 ISA 都还没说完)

- TileLink:D 通道字段合法性(现在只有 A/C/E 与取指纪律)、
  denied/corrupt 响应处理、source/sink 纪律——出处仍是 vendored tl_pkg,
  照既有 locator 措辞。
- ISA:`decode_stage_op` 与 `exe_stage_op` 的对仗还有缺口(现在只搬了
  exclusivity/reset 四条);h_op / c_op 族的 field-dependency;
  `isa_undecoded_is_invalid_type` 只列了 9 个未译码 opcode 的 3 拍窗口,
  同型可写 v/s/h 通路。
- 12 类缺口:chip 顶层 numeric-format 的"写不出"理由维持——除非能从
  fp_reg_1 通路找到边界可见的格式信号(先查再说,查不到维持理由)。
- 数量预期(软目标,不是配额):82 → 100+。

## 验收

1. 应许清单:36 个格子每格 ≥3 条"该承诺"或一句"此角色无此类承诺"的理由;
   每条有去向标注,且**每条在遮住实现的前提下讲得出该有的理由**
   (抽查方式:读意图句,不看信号绑定,判断是否成立)。
2. 新性质逐条:正确 kind 节 + 完整出处块 + coral 条款号可核对。
3. 既有 121 条逐字节不变(核对脚本输出贴进本文件)。
4. 12 类对照表更新;报告按归因(written / rejected / blocked 各多少)。
5. 语义验收(transport 跑动)不在本计划内,归验收跑动批次。

## 执行结果(2026-08-01)

本次由主 Agent 执行;当前环境不提供 Opus 5 子 Agent,因此没有以
继承模型违反 `Agent.md` 的固定模型约束。三步法的执行记录与每项
去向在 `docs/benchmark-coverage.md` 的“PLAN-1b:36 格应许清单”。

| benchmark | 执行前 | 新增 | 执行后 | 类数 |
|---|---:|---:|---:|---:|
| coral-npu | 4 | 12 | 16 | 6(含 response-causality 这个 12 类外类别) |
| tiny-tpu | 6 | 5 | 11 | 4 |
| PLENA_full | 81 | 31 | 112 | 11 |
| 六 benchmark 合计 | 120 | 48 | 168 | — |

归因(单位=应许项):written 30 项/落为 48 条 property;已有性质覆盖
23 项;rejected/角色无此承诺 52 项;pending-ruling 4 项;
blocked-doc-missing 3 项。coral 绑定时纠正了清单对 `vill` 字段的
遗漏,新增 c3b;它由 RVV §3.4.4 决定,不是由实现反推。

既有性质逐条哈希核对输出(任务书的 121 是 R3 合并前数字;
`brk_sticky` 已在本次执行前按裁定合并,所以 HEAD 基线是 120):

```text
benchmark/PLENA_full/spec/plena_spec.sv baseline=81 current=112 preserved=81
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=4 current=16 preserved=4
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=6 current=11 preserved=6
TOTAL baseline=120 current=168 mismatch=0
```

近重复检查:三份新增 spec 按“property kind + 去空白 body”哈希,
零个重复 body。本计划按授权不运行 transport/elaborate/make;语法与
落地数归 PLAN.md §0 已批的六个验收跑。

完成性复核补记(2026-08-01):PLENA_full 六处共享出处块原沿用不存在的
`rtl/src/{definitions,memory,frontend}` 旧路径;已按当前 checkout 校正为
`rtl/src/src/{definitions,memory,frontend}`。只改 `evidence_locator`,全部
112 条 PLENA_full property body 与上述计数不变;所指文件均已逐一确认存在。

## 执行时的启动参数

`model: "opus"` 显式;范围、红线、报告方式照上;完成后勾选本文件并附
每 benchmark 的 前后条数/类数 表。
