# 计划 1c:三颗芯片的边界(coral 顶层为主攻)

状态:**已定稿,未执行**。执行归 Leiqi 安排的 Agent;验收由 opus5-high
subagent 做(Leiqi 2026-08-01 裁定)。规则照 `Agent.md`,方向铁律照
PLAN-1b(该有才写,三步法,前一步不完不进后一步)。

优先级裁定(Leiqi 2026-08-01):**PLENA 的三个子模块 benchmark
(systolic/mcu/fp_sfu)降为极低优先级——它们只是为快速测试工具写的。**
不再投入 spec;保留为工具冒烟夹具;它们的 numeric-format 等空格子不再
追(OCP MX / IEEE 754 入库随之降级为"有了再说")。正事是三颗芯片:
PLENA_full、coral-npu、tiny-tpu。

## C0. 返修(前置,几分钟)—— **已完成 2026-08-01**

`coral_vadd_group_alignment` 的 vd 位:LMUL=2/4/8 三臂应检
`inst[62]` / `inst[63:62]` / `inst[64:62]`(vd=insn[11:7]→inst[66:62],
对齐约束在低位);现文错检 `inst[66]` / `[67:66]` / `[68:66]`。
vs1/vs2 两组不动。验收:位段对 RVVCmd 布局逐位核;其余 167 条逐字节不变。

**结果**:三臂已改为 `inst[62]` / `inst[63:62]` / `inst[64:62]`,vs1/vs2 未动。
逐位推导写进了该性质的注释:`bits` 占 `inst[86:62]` 且携 `insn[31:7]`,故
`insn[n] = inst[n+55]`(两端自校:`insn[31]→inst[86]`、`insn[7]→inst[62]`),
于是 `vd[j]=inst[62+j]`、`vs1[j]=inst[70+j]`、`vs2[j]=inst[75+j]`;
LMUL 组对齐约束寄存器号的**低** log2(LMUL) 位,违例即低位非零。

既有性质逐条哈希核对(抽取脚本:去注释、归一空白、逐条 SHA1):

```text
benchmark/PLENA_full/spec/plena_spec.sv baseline=112 current=112 preserved=112
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=16 current=16 preserved=15 changed=['coral_vadd_group_alignment']
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=11 current=11 preserved=11
TOTAL baseline=168 current=168 preserved=167 mismatch=1
```

唯一变动项即本次授权返修的那一条,其余 **167 条逐字节不变**。

## ~~C1. coral 顶层边界(主攻——让 coral 成为第二颗 transport 芯片)~~ **已完成(2026-08-01),硬杠已过**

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

### 实测结果(两次授权跑动,各边界一次,再无第三次)

新建 `benchmark/coral-npu/spec/rvvcore_spec.sv`(**32 条**,9 个 kind 节),
`config.mk` 改双边界但**四个接口变量名 SPEC/TOP/INCLUDES/PRELUDE 未动**,
Makefile 未碰。应许清单 42 项、逐项去向与位布局推导在
`docs/benchmark-coverage.md` 的"coral-npu 顶层边界"节。

| 边界 | 命令 | 行数 | full | partial | blocked | **落地模块数** | 触及模块 | 最深落地 | 产物 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 嵌套 decode | —(实测不可复现:decode 重跑的产物被随后顶层跑覆盖,未先归档;config.mk 自己的注释警告过这一点。decode 边界现行数字待验收批次重测,不引用)|—|—|—|—|—|—|—|—|
| **顶层 `RvvCore`(32 条)** | 默认 | 41760 | 55 | 0 | **41705** | **3** | 1305 | 2 | **1305 份** |

**硬杠两条都过**:落地模块数 3 > 1;blocked 41705 条、遍布 1304 个模块。
32 条**全部**落地(55 个 (property, instance) 行,55/55 round-trip),
产物 1305 份 module spec(55 equivalent、15 design-stated、0 partial、
40091 notice)。对照 decode 边界的 1 份产物 / 0 blocked:coral 从此有了
transport 论据,不再只是 provenance 展品。

**照实报一条限度:传播是真的,但浅。** 落地的三个模块是 `RvvCore` 自身、
`RvvFrontEnd$RvvCore.frontend`、`rvv_backend$RvvCore.backend`,最深 depth=2;
PLENA_full 同口径是 22 个落地模块、depth=4。诊断(读 blocked 行的 signal
轨迹得到,不需再跑):`RvvCore` 只有两个孩子,而这两个孩子把每一路边界信号
都**重新打包进内部 packed struct**(`frontend_cmd_data`、`uop_lsu_rvv2lsu`、
`rt_rvs_rvv2rvs`),所以除 `clk`/`rstn` 外没有边界信号以**孙子的端口**形式
继续存在——`rstn` 单独能走到 depth 8(blocked 行里可见
`rvvcore_spec.rstn -> …pmt_info_reg.valid_reg.rst_n`),但一条性质要全部
信号都到才算落地。这不是边界立错(边界正是芯片边缘,信号形状已按
plena_spec 头注释的规矩全用过边界信号的 part-select),是**这颗设计的层次
形状**:再往下要靠 σ 对 packed struct 的字段级追踪,属工具侧工作项,不属
本轮。两次授权跑动已用尽,不另开跑。

## ~~C2. coral decode 第二轮(从账里捞,不另起炉灶)~~ **已完成(2026-08-01)**

PLAN-1b 应许清单里 coral 还挂着:pending-ruling 4 项(请 Leiqi 逐条裁)、
rejected 里凡"绑定后改判"可能性的复查一遍;§19 listing 的保留空格若按
"每列一个代表"先例扩,须先在清单里立应许再落笔。

**实测结果**:`16 → 19 条(+3)`,类数不变(6)。逐项去向在
`docs/benchmark-coverage.md` 的"PLAN-1c C2"节。

- **pending-ruling**:一项未动(c13–c17 的类名裁定请求原样留给 Leiqi)。
- **rejected 复查**:6 组共 17 个 c-id(交付原记 14,验收改正);c20/c21 首轮漏查,验收 subagent 已独立补查,两条均维持 rejected
  (`vstart`=arch_state[20:14] 恰 7 位;`lcmd` 的类型是 `LCMD_t` 单条命令,
  无逐单元 valid 字段;`xrm` 四值全定义、`xsat` 单比特)。
  **改判 0 项**,故全文无"绑定后改判"标记——复查本身按归因记账,不因
  "查了没改"就不记。
- **§19 补写**:先在清单立 c43–c45 三项应许(每列一个代表),再落笔三条
  property:`coral_reserved_opivx_quiet`(110000×OPIVX)、
  `coral_reserved_opmvv_quiet`(001110×OPMVV)、
  `coral_reserved_opmvx_quiet`(000000×OPMVX)。三个空格逐格对过 §19 原表的
  funct6 行 × funct3 列;`evidence_independence=true` 仍只因引条款而主张。
  节注释同步从"两列"扩为"每列一个代表",出处块五行未动。
- 顺手更正清单里 c12 的交叉引用(原写"见 c22",应为"见 c28/c29")。

既有 16 条逐字节核对(含 C0 返修那一条的新基线):

```text
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=16 current=19 preserved=16 added=3
```

## ~~C3. tiny-tpu 补格子(适度,+5~10 量级)~~ **已完成(2026-08-01)**

诚实上限低(教学设计、无文档、全 rtl-inferred),不硬凑。可攻的格子:
T-payload(载荷在 valid 期稳定)、R1(指令/配置接口编码)、
T-handshake 未覆盖的通路。每条 file:line 出处,照 1b 现例。

**实测结果**:`11 → 20 条(+9),4 → 6 类`。三步法照 PLAN-1b:16 条应许
先写进 `docs/benchmark-coverage.md`(未打开任何实现文件),再分级出处,
最后才绑定信号(绑定时新起 t37b,共 17 项);逐项去向在该文件
"计划 1c C3"节。

| 目标格 | 应许项 | written(项 → property) | rejected-no-source |
|---|---:|---:|---:|
| T-payload | 6(含绑定时新起的 t37b) | 3 → 3 | 3 |
| R1(含落到 R7 的一条) | 6 | 3 → 3 | 3 |
| T-handshake | 5 | 2 → 3(t52 并入 t48) | 2 |
| 合计 | **17 项** | **8 项 → 9 条 property** | **8 项** |

`evidence_origin` 只有 `rtl-inferred` 与 `design-header-constant` 两种,
`evidence_independence` 全 false(教学设计、无外部文档),照实标。
新增两节(payload-stability、interface-handshake)带完整出处块;R1 的两条
落在既有 encoding-legality 节、R7 的一条落在既有 illegal-encoding-inertness
节,均带逐条出处覆盖行。

既有 11 条逐字节核对(去注释、归一空白后逐条哈希):

```text
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=11 current=20 preserved=11 mismatch=0
```

近重复检查:20 条 body 哈希两两不同;新条与既有 11 条逐条比对语义,
`tpu_empty_input_cmd_quiet` 与既有 `tpu_empty_weight_cmd_quiet` 是**换通道**
(且观察物不同:一个是专用 launch 脉冲,一个是流本身),照 PLENA p31 先例
算新条。本轮按授权**不跑任何东西**,语法与落地数归验收跑批次。

**验收记录(D7)**:`tpu_empty_input_cmd_quiet` 缺 `##1 !ub_rd_start_in`"未被接替"守卫(同轮的 accepted 对写了并解释了),空命令后一拍来非空命令会造成假证否——留给下轮修或说明,先记账。

**三件留给验收/裁定的事**(详见 coverage 文档同节):
1. 既有 `tpu_empty_weight_cmd_quiet` **预计会被证否**——
   `ub_rd_col_size_valid_out` 与尺寸无关(unified_buffer.sv:185)。既有性质
   不动是铁律,本轮不改,请 Leiqi 裁(改判/保留/记为发现)。
2. 设计发现:同 lane 上 VPU 写回赢、主机的字**被丢弃而非推迟**
   (unified_buffer.sv:271-279)——新 assume `tpu_host_write_not_dropped`
   就是替它补的那根 ready 线。
3. 第二轮遗留的 pending-ruling **t22(转置修饰)本轮已了结**,不需裁定;
   t32(影子权重互锁)仍无出处,维持挂起。

## 验收(opus5-high subagent)

照 PLAN.md §0 review 清单,外加:C0 位段逐位核;C1 传播硬杠
(落地模块数、blocked 出现);新增条目条款对 PDF;168 条(C0 后 167+1)
既有文本逐字节不变。全过之后:**验收跑批次** = PLENA_full 整芯片(已批)
+ coral 双边界 + tinytpu;三个 PLENA 子模块夹具只跑冒烟。然后
`make table`,第一轮芯片级表。
