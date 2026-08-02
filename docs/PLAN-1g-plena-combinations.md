# 计划 1g:PLENA 组合表第二轮(精度轴 + 地址轴)

Leiqi 2026-08-02 批准的追加小轮(benchmark 已宣布满意,此轮是**声明级
余矿**的定点回收,不重开大盘)。执行 = Opus 5 job(high);验收 =
opus5-high;规则照 `Agent.md`,方向铁律照 PLAN-1b,先例照 1e/1f。

## 对象(只这两轴,凭声明写,写不满不凑)

1. **操作码 × 精度字段**(OP_BUNDLE 的 fps1[90:88] / fps2[87:85] /
   fpd[84:82]):浮点类操作携带的精度码必须落在声明的精度枚举内;
   非浮点类操作的精度字段必须为零。**第一步先查清声明里到底有没有精度
   枚举**(precision.svh / operation.svh)——有多少声明写多少条,声明
   没说的宽度/组合一律不写。
2. **操作码 × 地址字段**(addr_1[65:34] / addr_2[33:2]):按操作码分组
   声明,不触存储的操作类地址字段必须为零(既有
   `isa_no_dest_when_stalled` 只盖了全停的情形,这里按类推广);
   触存储的类照声明写它该带什么。gp_reg/rstride 字段若声明支撑同法顺带,
   不支撑不写。

**明令不写**:译码级→执行级转发保真(声明无据)、序列组合(惰性族已覆盖)。

## 范围与纪律(全套照旧)

- 只动 `benchmark/PLENA_full/spec/plena_spec.sv`、coverage 文档 PLENA 节
  (族清单续 T24/T25,定点 Edit)、本文件。**不跑任何东西**。
- 三步法:应许清单(只看声明)→ 出处分级 → 绑定;试金石逐条。
- 既有 **464 条**逐字节不动(核对输出贴本文件);出处块
  `design-declaration` + 行号;近重复逐条比对(尤其
  `isa_no_dest_when_stalled`、field-dependency 族、映射族的字段断言——
  同一字段在映射条里已被钉为零的,不得重复立条,记"已覆盖")。
- 预计 +15~25;实际多少是多少,逐格去向交代。

## 验收(opus5-high)

声明逐条核(精度枚举、分组、位段对 OP_BUNDLE 表);"已覆盖"判定抽查
(别把映射族已说的再说一遍);字节纪律;计数对账;试金石抽样。
过验后主会话提交,回归"满意"状态,余矿清单更新。

---

## 执行记录(2026-08-02,Opus 5 job)

**第一步的结论,先说**:`precision.svh`(上游 `rtl/src/src/definitions/`,
53 行/32 个 `localparam`/**0 个 `enum`**)与 formal 镜像 `rtl/src/include/`
两份都**没有精度枚举**,只有位宽常量;`operation.svh` 的九个枚举里也没有一个
是精度。而且 `fps1`/`fps2`/`fpd` **根本不是精度字段**——它们声明在
`instruction_pkg::FP_OPERAND_WIDTH`(=3)上(operation.svh:208-210),与
`gp_reg1`/`gp_reg2`/`gp_rstride`/`gp_rd` 声明在 `INT_OPERAND_WIDTH`(=4)上
(:211-214)严格对称,是**浮点寄存器操作数选择子**;既有 `isa_no_dest_when_stalled`
早就把 `fpd` 当"目的寄存器"用。故轴 1 的字面命题
= **rejected-no-declaration(被断言的对象不存在)**,轴 1 改写成
"操作码 × 浮点寄存器操作数字段"。完整交代、位表、逐格去向、近重复比对与试金石
在 `docs/benchmark-coverage.md` 末尾的**"计划 1g"**节,族表两行加在 PLENA_full
族清单的 **T24/T25**。

**结果**:+24 条(轴 1 written 8 / 轴 2 written 16),`plena_spec.sv`
**167 → 191**,全库 **464 → 488**;类数 11 不变(新节沿用
`operand-addressability`,与 `encoding-legality`/`field-dependency` 各有两节
同例);`duplicate-bodies=0`、`labels-unique=true`、191 条全部能读出
`semantic_class`、括号配平。**零跑动**:没开 `decoder.sv` 的行为代码
(只看了 `decoder.sv:36` 的端口声明 `output OP_BUNDLE decode_stage_op`),
没有 transport / elaborate / make。

### 既有 464 条逐字节核对(开工前 dump / 交货后 check,同一支提取脚本)

```text
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=210 current=210 preserved=210
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=33 current=33 preserved=33
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=167 current=191 preserved=167 added=24
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=21 current=21 preserved=21
TOTAL baseline=464 current=488 preserved=464
```

无 `changed`、无 `LOST`。

### 两处留给裁定(已在 coverage 文档写明理由)

1. `isa_no_dest_when_stalled` 只钉了 `fpd`/`gp_rd` 两个**目的**字段;同一"全停"
   条件下的 `fps1`/`fps2`/`gp_reg*`/`addr_1`/`addr_2` 七个源与地址字段无人
   说过。补它要把前件从**四个**操作字段收紧到**六个**(否则一条 H 预取正好
   满足四字段全停却理应带地址,会写出假条)。本轮不写:那是字段维延伸,
   本轮两轴都是操作码维。
2. write-interlock 两条与 field-dependency 五条**只有 exe 级、没有 decode 级
   孪生条**,而语料在复位/独占/映射三处都是逐条配孪生的。
3. **(验收发现,2026-08-02)`assigned_int_op` 映射 7 条**:本轮把"整数操作码
   落到哪个 `S_INT_OP` 成员"判成"声明钉不住",是**错的推断**——钉住它的载体
   在包外:`decoder.sv:37 output S_INT_OP assigned_int_op`、`plena.sv:54`、
   网表 `wire [3:0] assigned_int_op`(design.v:986715),照既有层级引用先例可达,
   七个操作码与成员同名对应。该条属映射族(T1),T9/1e/1g 三轮都漏看;写下后
   本轮 B 族的地址轴模板可延伸到非 load/store 的整数操作码。
   已按验收改写 `plena_spec.sv` 的该段注释与 coverage 文档 T25/轴 2 两处措辞
   (**property 本体零改动**),余矿一格记在 coverage 文末。
