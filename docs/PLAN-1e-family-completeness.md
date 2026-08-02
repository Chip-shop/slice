# 计划 1e:族完备扩充——映射族打头(Leiqi 2026-08-01 裁定的"满意数量"定义)

执行 = Opus 5 job;验收 = opus5-high;规则照 `Agent.md` 与 PLAN-1b 方向
铁律(该有才写,三步法,遮住实现的试金石)。**不跑任何东西**——语义验收
归之后的批次。与 PLAN-2c(src/ 侧)无文件交集,可并行。

## 裁定回放(本任务书的法源)

- "满意的数量" = **族完备**:每一类背后的真实联动表(操作码表、保留格、
  单元对、通道表)都被完整处理——全枚举,或写明挑代表的理由。
- 枚举/挑代表的判据:**族成员在实现里是否走同一段逻辑**。走不同 case 分支
  的(如逐操作码译码)→ 全枚举;同一电路复制 N 份的(如对称通道)→
  挑代表 + 一句说明。
- **映射族是第一张表**(Leiqi 的例子:`opcode==3 → type==double`):
  每个操作码,译出来的东西必须是表里规定的那一个。这是译码器的正面契约,
  比"范围合法"“互斥”"惰性"都强。

## 工作项

### F1. 族清单先行(交 Leiqi 过目的第一件产物)

逐芯片逐类列出**联动表清单**写进 `docs/benchmark-coverage.md` 新节:
表名、成员数、全枚举还是挑代表(附判据结论)、预计条数。先有这张清单,
再动笔——清单本身就是"族完备"的验收基准。

### F2. 映射族:PLENA_full

- 表源(声明,不是译码器代码):`operation.svh` 的 CUSTOM_ISA_OPCODE ×
  各单元 op 枚举——操作码的**名字与分组就是设计的声明**(M_* 属矩阵、
  V_* 属向量……)。53 个声明中 44 个有实现(9 个惰性族已覆盖)。
- 形状:`取指字 opcode == <X>` → 译码包对应单元字段非停、其余单元字段
  全停(照 `isa_undecoded_is_invalid_type` 的既有措辞习语;字段位置用
  文件头已有的 OP_BUNDLE 表)。走不同 case 分支 → **全枚举**。
- 预计 +40 上下;逐条出处 `design-declaration`(operation.svh 行号)。

### F3. 映射族:coral(decode 次级边界的价值所在)

- 表源:RVV §19 listing 的非空格 × `LCMD_t` 声明字段——每行一条
  "该编码 → 译出命令的类别/宽度字段必须是表里那个"。independence=true。
- decode 是次级视图不进芯片表,但它正是逐字段核对条款的地方(E3 裁定
  原文);数量以 CLAUSES.md 范围为界,全枚举。
- 预计 +25~35。

### F4. 其余族补完(映射族之后,同法)

按 F1 清单逐张处理剩余表(PLENA D 通道字段族、tinytpu 配置表等),
每张表要么枚举完要么写明代表理由。tinytpu 的表小,预计 +5 内。

### 纪律

既有性质逐字节不动(核对输出贴本文件);新条完整出处块;近重复逐条比对;
不跑 transport/make;coverage 文档只用定点 Edit。**顺手带回**:coverage
文档里 coral 仍挂着的 pending-ruling 应许项**原文**(除已裁的类名案),
列进最终报告供 Leiqi 逐条裁。

## 验收(opus5-high,交货后)

族清单每格有判据结论;新条抽查过试金石与条款/声明核对;计数对账;
字节纪律;验收跑动与表更新归收口批次,不在本计划内。

---

## 执行结果(2026-08-02,Opus 5 subagent;未跑任何东西)

- [x] **F1 族清单先行** —— 23 张联动表逐张列进 `docs/benchmark-coverage.md`
  新节"计划 1e F1:族清单":PLENA_full 9 张(T1–T9)、coral decode 5 张
  (T10–T14)、coral 顶层 4 张(T15–T18)、tiny-tpu 5 张(T19–T23)。每格
  带成员数、全枚举/代表的**判据结论**与去向;判据一律回到裁定的那一句
  (走不同 case 臂 → 全枚举;同一电路复制 N 份 → 代表)。
- [x] **F2 映射族:PLENA_full** —— **+40 条**(`isa_map_*`),进
  `encoding-legality` 节。表源是 `operation.svh` 的操作码声明 ×
  各单元 op 枚举,**decoder.sv 的 case 臂一行未读**;字段位置用文件头已有的
  OP_BUNDLE 表;三拍窗口照 `isa_undecoded_is_invalid_type` 的习语。
  53 个声明成员的去向逐格有交代:40 written、9 由既有 R7 四条覆盖(同一张表的
  负面半边)、1 由既有 assume 排除(INVALID_OPCODE)、2
  inapplicable-by-configuration(MAMBA 关的 `V_PS_V`/`V_SHFT_V`)、1 不写并记
  原因(`C_HADAMARD_TRANSFORM`:前缀声明属控制类,而唯一的 Hadamard 操作声明在
  `V_ELEMENT_OP` 里,两个声明打架)。
- [x] **F3 映射族:coral decode** —— **+38 条**(`coral_map_*`),进
  `encoding-legality` 节,`evidence_independence: true`。表 = RVV §19 整数清单
  **OPIVV 列的 38 个非空格** × `LCMD_t` 声明的宽度字段;逐条注明 §19 行号
  (funct6)与定宽度的条款(§5.2 + §11/§12/§14.2/§16.4)。`lcmd[136:0]` 的逐位
  推导写进族注释并以"和为 137"自检。其余四列(OPIVX/OPIVI/OPMVV/OPMVX)按
  "**另一张表**"记录在案(逐列 `eew_vs1` 不同、出处要回到各条款正文),不当作
  本表的漏格。
- [x] **F4 其余族补完** —— PLENA_full D 通道族 **+10**(两条 scale 链的不可撤回
  ×2、四条数据链的 TL-UL 响应操作码 ×4 与 denied/corrupt ×4)、PLENA_full
  修饰位映射族 **+5**、coral 顶层 LSU 载荷稳定 **+1**(两条物理通路只写了 0 号)、
  tiny-tpu 复位静默 **+1**(launch 脉冲)。tiny-tpu 的 7 条读通道族**没有凑数**:
  只有 input/weight 两条在边界上有 valid 可观察,其余五条记原因留在清单里。
- **顺手带回(纪律要求逐条列原文)**:coral 仍挂着的 pending-ruling 应许项
  **原文 = 无**——`docs/benchmark-coverage.md` 的 PLAN-1b 去向表里 coral 一列
  记的是 **pending-ruling 0 项 / blocked-doc-missing 0 项**(该表 4 项
  pending-ruling 全在 tiny-tpu(2)与 PLENA_full(2),3 项 blocked-doc-missing
  在 tiny-tpu(1)与 PLENA_full(2))。故本轮没有 coral 的待裁条目交给 Leiqi。

| 文件 | 执行前 | 新增 | 执行后 | 类数 |
|---|---:|---:|---:|---:|
| `PLENA_full/spec/plena_spec.sv` | 112 | +55 | **167** | 11(不变) |
| `coral-npu/spec/decode_ari_spec.sv` | 21 | +38 | **59** | 7(不变) |
| `coral-npu/spec/rvvcore_spec.sv` | 32 | +1 | **33** | 10(不变) |
| `tiny-tpu/spec/tpu_spec.sv` | 20 | +1 | **21** | 6(不变) |
| 全库(含三个夹具与 ext 批) | 218 | +95 | **313** | — |

### 既有性质逐字节核对(开工前 dump,交货后 check;标签清单折成条数)

```text
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=112 current=167 preserved=112 added=55
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=21 current=59 preserved=21 added=38
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=32 current=33 preserved=32 added=1
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=20 current=21 preserved=20 added=1
TOTAL baseline=218 current=313 preserved=218 changed=0 added=95 removed=0
```

**changed=0 / removed=0**:既有 218 条 property 本体逐字节未动。方法同前几轮
(去注释、归一空白、逐条 sha1)。

### 近重复与分类静态复核(不跑 transport,只读文件)

```text
plena_spec.sv:      properties=167 duplicate-bodies=0
decode_ari_spec.sv: properties=59  duplicate-bodies=0
rvvcore_spec.sv:    properties=33  duplicate-bodies=0
tpu_spec.sv:        properties=21  duplicate-bodies=0
labels unique: 167/59/33/21;每条 property 都能读出 semantic_class
(用 scripts/table.py 的 kinds() 复核,若有一条读不出它会抛 Ledger)
括号配平:四份 spec 逐条 property 与全文件均配平,module/endmodule 成对
```

### 交货时自陈的三点

1. **改了一句既有注释**(不是性质):`plena_spec.sv` 里 `hs_instr_d` 上方那句
   "environment assumption on **the three** response-bearing links",在两条 scale
   链补齐后不再成立,改为 "on every link's D channel" 并在原处注明改期与原因。
   先例是 PLAN-1c C3 改 `tpu_spec.sv` 文件头那一句;**property 本体零改动**。
2. **映射族是正面契约,天然比负面条目更容易被证否**——写它的理由是应许
   (声明说这个操作码就是这个操作),不是实现里挖出来的;若证明轮给出反例,
   按 E5 的规矩记为发现,不回头改 spec。已知的两处风险面写在族注释里:
   三拍窗口的选择(照既有习语)与 `lcmd_valid` 条件化(coral 侧)。
3. **本计划零跑动**:没有 transport、没有 elaborate、没有 make;语法风险由收口
   批次的验收跑吸收。

---

## 预注册预测(验收跑动前冻结)

写在**任何验收跑动之前**并冻结于此:静态阅读 `decoder.sv` 预计 PLENA 映射族有
**约 11 条**会被证否。逐条先写下来再去跑,不是跑完回填的;按**成因**分组。

**(a)声明了转置形式却被静默丢弃——2 条(本轮的头号发现)**
`isa_map_m_tmm`、`isa_map_m_tmv`。`decoder.sv:263-266` 的 `m_op` 三元链只映射
`M_MM`/`M_MM_WO`/`M_MV`/`M_MV_WO` 四个,`M_TMM` 与 `M_TMV` 落到链尾的
`STALL_M`。两个操作码进得了矩阵类型臂(`decoder.sv:115` 把它们归为 `M`),却
译不出任何矩阵操作——`operation.svh` 声明的转置形式在译码里被**静默丢弃**。

**(b)转置修饰位只认一个操作码——1 条**
`isa_map_m_tmv_transposed`。`decoder.sv:252` 写的是
`(opcode == M_TMM) ? 1'b1 : 1'b0`,只对 `M_TMM` 置 `m_transposed_read`;
`M_TMV` 同样被声明为转置形式,却拿不到这个修饰位。

**(c)`_VF` 与规约条目断言 `s_fp_op == 0`,而译码器会置 `LD_OUT_FP`——5 条**
`isa_map_v_add_vf`、`isa_map_v_sub_vf`、`isa_map_v_mul_vf`、`isa_map_v_red_sum`、
`isa_map_v_red_max`。这五条按声明写作"只命令向量单元、其余执行单元字段全停",
即 `decode_stage_op[102:99] == 4'h0`(`STALL_S_FP`);但 `decoder.sv:301-302` 对三个
`_VF` 操作码、`decoder.sv:320-321` 对两个规约操作码都置 `s_fp_op <= LD_OUT_FP`。
这是**既有暴露面**,与既有的 `isa_decode_vector_alone` 同一处成因,不是本轮新引入的。

**(d)`h_op` 被 `funct1` 把门,而 `funct1` 无约束——3 条**
`isa_map_h_prefetch_m`、`isa_map_h_prefetch_v`、`isa_map_h_store_v`。
`decoder.sv:484-510` 对三个 `H_*` 操作码都再看一层 `funct1`:只有
`funct1 ∈ {4'h0, 4'h1}` 才译出 H/L 两个半边,否则 `STALL_H`。取指字的 `funct1`
字段在本 spec 里没有任何 assume 约束,所以反例只需一个 `funct1 ≥ 2` 的取指字。

**E5 规矩(以上四组一体适用)**:被证否的是**发现,不是缺陷回填的借口**。
spec 文本**不因跑动结果事后放宽**——不补 `funct1` 的 assume、不删 `s_fp_op` 的
合取、不把 `M_TMM`/`M_TMV` 改写成 `STALL_M`。按 frame-outcomes 规矩,验收报告
一律以"**N 条预注册预测被证实 / 被推翻**"呈现,**绝不**写成一个光秃秃的失败条数。

**另有一条长期挂着的预测(不计入上面的 11 条)**:
`isa_decode_v_ele_op_available`(`decode_stage_op[109:106] <= 4'h6`)预计对
`V_PS_V`/`V_SHFT_V` **被证否**——译码器**无条件**译出这两个操作
(`decoder.sv:292-293`),而执行单元在本 build 里被 `ifdef MAMBA_EXTENSION_EN`
编译掉(`global_define.vh:7` 该 define 被注释)。此条**待 Leiqi 的 D3 裁定**。
