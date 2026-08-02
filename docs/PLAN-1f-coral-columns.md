# 计划 1f:coral 另外四列——spec 侧的收官之战

Leiqi 2026-08-02 裁定:此役之后 benchmark 宣布"令人满意",全力转证明轮。
执行 = Opus 5 job(high);验收 = opus5-high;规则照 `Agent.md`、方向铁律
照 PLAN-1b、先例照 PLAN-1e 的 F3(38 条 OPIVV 的做法就是模板)。

## 范围与对象

- 只动 `benchmark/coral-npu/spec/decode_ari_spec.sv`、coverage 文档 coral
  节(定点 Edit)、本文件。**不跑任何东西**。
- 对象:RVV §19 整数清单的 **OPIVX / OPIVI / OPMVV / OPMVX 四列**的全部
  非空格。1e 已记录在案:这是"另一张表"——逐列 `eew_vs1` 不同
  (X 列 rs1 是标量、I 列是立即数、M 列另有宽度规则),宽度证据要回到
  §11/§12/§14/§15/§16 各条款正文,不能照抄 OPIVV 列的推导。

## 方法(照 F3 模板,逐列走)

1. 先逐列从 PDF 派生占用行清单写进 coverage 文档(验收会独立重派生对表,
   1e 那次是逐格全对——照那个标准);
2. 每格一条映射:`该编码 → lcmd 的类别/宽度字段必须是条款说的那个`;
   逐条 §19 行号 + 定宽度条款号;`independence=true`;
3. OPMVV 列里藏着掩码逻辑族、归约族、`vmv.x.s` 这类特例——特例宽度的
   条款要逐个坐实,坐不实的留在清单里标原因,**不许照列内其他行类推**;
4. 与既有 38 条 OPIVV 的近重复判据:同 funct6 不同列 = 不同指令 = 新条;
   同列同 funct6 绝不允许出现两次。

## 纪律(全套照旧)

既有 313 条逐字节不动(核对输出贴本文件);完整出处块;试金石;
可写不满的格子逐格给原因;交货报告按归因(written / rejected / blocked
逐列计数)。**这是收官之战,宁缺毋滥的红线在最后一役里最重要**——
验收会拿 PDF 逐格对,凑数必被抓。

## 验收(opus5-high)

逐列重派生占用行集合对表(1e 标准);抽样 ≥15 条对条款正文;
`independence=true` 边界;近重复;字节纪律;计数对账。
过验后:主会话提交,**benchmark 宣布满意**,PLAN.md §1 收口。

---

## 执行结果(2026-08-02,Opus 5 subagent;未跑任何东西)

- [x] **逐列派生先行** —— `pdftotext -layout` 抽 §19 整数清单,按页块内 funct6
  三簇列位切块逐行读 V/X/I 标记。**脚本先在已知答案上验过**:它对 OPIVV 列给出
  38 行,与 1e 已写的 38 条逐格相同,然后才用于四个新列。四列占用格
  **OPIVX 40 / OPIVI 29 / OPMVV 50 / OPMVX 34 = 153**(任务书估的“约 150”偏低 3)。
  逐列占用行清单(funct6 × 助记符 × 定宽条款 × 写进的字段 × 标签)已写进
  `docs/benchmark-coverage.md` 新节“计划 1f”,验收可独立重派生对表。
- [x] **逐格写映射** —— **+151 条**(`coral_map_*_vx` / `_vi` / `_mvv` / `_mvx`),
  进 `encoding-legality` 节,六字段出处块一份(governs to end of section),
  `evidence_independence: true`;每条一行 §19 行号 + 定宽度条款。
- [x] **逐列的宽度规则回条款正文,不照抄 OPIVV 列**:
  - OPIVX / OPIVI / OPMVX 的 vs1 是标量/立即数,§5.2 只给**向量**操作数分配
    EEW,§11/§12/§14/§15/§16 无一句给标量或立即数定宽度 → 三列**一律不写
    `eew_vs1`**(`LCMD_t` 有该字段也有 `EEW_NONE`,但那是设计对标准没问过的
    问题的回答,按方向铁律不写)。
  - OPMVV 的 vs1 是向量寄存器 → 该列逐条写满三个字段,是五列里唯一能把
    `eew_vs1` 写错的一列。
  - 特例逐个坐实:归约 §14.1 首句(三个操作数同 SEW)、掩码逻辑 §15.1
    (三个操作数皆掩码 → EEW=1)、vcompress §16.5(vs1 是掩码而 vd/vs2 是 SEW,
    全表唯一三个操作数三种角色的一格)、vmv.s.x §16.1、vmv<nr>r.v §16.6
    (“operate as if EEW=SEW”,与同 funct6 的 vsmul **不是同一条指令**)、
    加宽 §11.2 的 `.w` 形式(vs2 已是 2*SEW)、§11.12/§11.14、扩展 §11.3。
- [x] **坐不实的留在清单,不照类推** —— **2 格不写**,都在 OPMVV:
  - `010000 × OPMVV = VWXUNARY0`:Table 21 三成员都写标量 x 寄存器(`eew_vd`
    无条款可依),vs2 宽度三者不一致(§16.1 是 SEW,§15.2/§15.3 是掩码)。
    整格无共同字段;按本族“一格一条”的近重复规矩也不许按 vs1 拆条。
  - `010100 × OPMVV = VMUNARY0`:Table 27 五成员 vd 与 vs2 **两个字段都打架**
    (§15.4-§15.6 皆掩码;§15.8 viota vd 是 SEW;§15.9 vid vd 是 SEW 且没有 vs2)。
- [x] **inapplicable-by-configuration = 0 格**,且是查过条款的 0:CLAUSES.md §2
  引的 §18.2 让 Zve32x 强制全部 §11/§12/§14.1-2/§15/§16∖16.2,四列每一格都在
  这些章里;被 profile 划走的 §13/§14.3-4/§16.2/EEW=64 全在 OPFVV/OPFVF 两列。
- **交叉自检(五条全对)**:派生出的占用集合说 `010100×OPIVV`、`000010×OPIVI`、
  `110000×OPIVX`、`001110×OPMVV`、`000000×OPMVX` 五格都空,与 PLAN-1c C2 的五条
  `coral_reserved_*_quiet` 逐格吻合。
- **自陈改了一句既有注释**(不是性质):OPIVV 族注释里“其余四列是另一张表、
  本轮不写”那段,加了一条 2026-08-02 的 AMENDED 补注说明那张表已经写了,
  **原文一字未删**——先例是 1e 改 `plena_spec.sv` 那一句。

| 列 | funct3 | 占用格 | written | rejected-with-reason | inapplicable |
|---|---|---:|---:|---:|---:|
| OPIVX | `3'b100` | 40 | 40 | 0 | 0 |
| OPIVI | `3'b011` | 29 | 29 | 0 | 0 |
| OPMVV | `3'b010` | 50 | 48 | 2 | 0 |
| OPMVX | `3'b110` | 34 | 34 | 0 | 0 |
| **合计** | | **153** | **151** | **2** | **0** |

| 文件 | 执行前 | 新增 | 执行后 | 类数 |
|---|---:|---:|---:|---:|
| `coral-npu/spec/decode_ari_spec.sv` | 59 | +151 | **210** | 7(不变) |
| 全库(含三个夹具与 ext 批) | 313 | +151 | **464** | — |

### 既有性质逐字节核对(开工前 dump,交货后 check)

```text
benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv baseline=9 current=9 preserved=9
benchmark/PLENA_full/spec/ext_20260801_spec.sv baseline=4 current=4 preserved=4
benchmark/PLENA_full/spec/plena_spec.sv baseline=167 current=167 preserved=167
benchmark/PLENA_mcu/spec/mcu_spec.sv baseline=11 current=11 preserved=11
benchmark/PLENA_systolic/spec/systolic_spec.sv baseline=9 current=9 preserved=9
benchmark/coral-npu/spec/decode_ari_spec.sv baseline=59 current=210 preserved=59 added=151
benchmark/coral-npu/spec/rvvcore_spec.sv baseline=33 current=33 preserved=33
benchmark/tiny-tpu/spec/tpu_spec.sv baseline=21 current=21 preserved=21
TOTAL baseline=313 current=464 preserved=313
```

无 `changed`、无 `LOST`。静态复核:`decode_ari_spec.sv` properties=210 /
duplicate-bodies=0 / labels-unique=true;210 条全部能读出 `semantic_class`
(`scripts/table.py` 的 `kinds()`:encoding-legality 191、
configuration-state-legality 5、illegal-encoding-inertness 5、
operand-addressability 4、build-configuration-legality 2、field-dependency 2、
response-causality 1);括号逐条与全文件均配平。

### 交货时自陈的三点

1. **一处风险面写进族注释**:加宽族要求 `eew_vd` = 2*SEW,SEW=32 时即 EEW=64,
   而 Zve32x 没这个宽度。条目条件在 `lcmd_valid` 上,只说“被接受的命令必须携带
   什么宽度”;“该不该被接受”是 legality 类的事,本轮不越界补写。若证明轮出反例,
   按 E5 记为发现,不回头放宽 spec。
2. **顺序上的一点如实交代**:逐列派生(含脚本自检)确实在动笔之前完成,但
   coverage 文档的那一节是在 spec 写完之后才落盘的——先后差在“记录时刻”,
   不在“派生时刻”。
3. **本轮零跑动**:没有 transport、没有 elaborate、没有 make;只有 `pdftotext`
   抽标准正文,与两支只读的静态核对脚本。语法风险由收口批次的验收跑吸收。
