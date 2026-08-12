# 总计划

三步走(Leiqi 定序):**1 完成 benchmark → 2 修复工具 → 3 跑实验**。
已完成的分计划(PLAN-1、PLAN-2)已删除,过程与实测数据在 git 历史
(`e6d21c9` 及之前)。

## 0. 当前批次(2026-08-02:证明战役中段,环境导出立项)

- **TinyTPU 试刀已收官**(v1+v2,三项炼刀裁定落地,`2e498b7`;终表
  report.md §十/§十一前置)。**coral 已开奖**(§十一):预登记 11 条预言
  **全部命中且经 triage 审计判真**;4 条伪反例暴露"自由初值"根因。
- **两项新裁定(2026-08-02,见 §4d)已全链落地**:PLAN-3a(环境自动导出
  2+3 + 整机窄例外)双盲开发、验收 COMMIT-READY、入库 `48f3062`;
  **重推开奖全兑现**(report.md §十二:4 伪反例→bounded-clean,11 真预言
  仍驳且反例加深为复位可达轨迹,11 条唯一落点如实尝试超时)。
- **证明战役已收摊(2026-08-03,report.md §十六)**:四个边界全部跑完并
  对表零偏差。PLENA_full 15/117/0/438、coral 3/12/4/75、tinytpu 6/0/0/49、
  decode 202/2/0/6;合计 226 proved / 131 refuted / 4 bounded-clean,
  unknown 逐格有因。**论文只引 §十六**,旧节为历史。
- **工具已冻结**(只修 bug 不加功能):M1.5/M2 按卷宗+memo 建议本篇不做,
  写测量与 future work(§十三/§十三补2)。
- **2026-08-04 裁定四连(Leiqi)**:①时间表归 Leiqi 本人管,撤出本席
  清单;②**M1.5/M2 终拍:不做**(工具正式冻结,论文写 §十三 测量 +
  future work);③**decoder 类边界立为支撑性 benchmark**(论文主叙事仍
  是四颗芯片)——PLENA decoder 边界立项 job 已发;④17vs9 上本周组会,
  slides 由 Leiqi 做,mailbox 已通知 laptop-agent(PD2-20260804-001)。
- **⑤–⑨ 已全部裁定(2026-08-04,详见 report.md 各裁定条)**:
  ⑤缺失假设轮:写,但不为凑证明发明约束,证不动留 unknown(job 在跑,
  含 PLENA 重推);⑥包引用:不强求单文件,产物头注声明前置文件;
  ⑦LD_OUT_FP:8 原文保留 + 8 改准孪生 = 16 条,立 spec-调试器 case
  study;⑧误标 assert:硬错误;⑨decoder 边界 52/52 refuted:可能性
  清单入账,论文诚实陈述,禁"11/11 命中"。
  **实施批次**:⑥⑦⑧ 合一个 job,排在 ⑤ 工作树落地提交之后;
  另有 519,781 旧轶闻处置(建议删,待顺手拍)。
- 打印器嵌套一元缺陷已修并入库(`97a6210`,vendored 补丁纪律 0024–0026
  一并补档;`make test` 现在全跑四套件)。
- 一切实验数字只认 [report.md](report.md);讨论在 Papers 仓
  `2027_ASPLOS/DISCUSSION.md`。

---

## 0-旧. 上一批次存档(2026-08-01 晚,已全部收口)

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
4. ~~**下一步**:2、3 已落地并过单元 review;收口仍需 **六个验收跑**
   (五 benchmark + PLENA_full 整芯片,已批)→ `make table` 第一轮表。~~
   **验收跑已全部跑完**(PLENA_full 20:28、coral 顶层 20:43、tinytpu 在
   PLAN-1d E2 后重跑;三个 PLENA 子模块已降为夹具)。
5. **PLAN-1d(五项裁定 + table.py 两 bug)已执行完毕**,任务书
   [PLAN-1d-rulings-execution.md](PLAN-1d-rulings-execution.md) 带逐项实测、
   逐字节核对与三芯片第一轮表;**工作树未提交,等 opus5-high review**。

**review 清单(交付时逐项过):** 既有性质逐字节核对输出;新性质出处块
完整、条款可对 PDF;方向试金石抽查(遮住实现读意图句);近重复比对;
回归例数只增不减;验收跑的落地数与 spec 增量对得上;JSON/产物字节变化
只在裁定允许的范围内。

两条纪律,贯穿全程:

- 日常测试只用单元语料(`make test`,现 42 例);全量跑动须 Leiqi 点名。
- 工具是工具,实验是实验,benchmark 是 benchmark;subagent 一律 Opus 5
  显式指定。

---

## 1. benchmark —— **宣布满意(Leiqi 2026-08-02,1f 过验后生效)**

**终态**:全库 **464 条**——PLENA_full 167(12 类立 11,联动表 T1–T9 处理完);
coral **243**(decode 210 + 顶层 33;§19 整数清单**五列全部枚举**,189 条映射
逐条条款号、independence=true,两次验收逐格重派生全对);tiny-tpu 21
(诚实天花板);三个夹具 29 + ext 批 4(均不进芯片表)。
spec 侧不再投入;剩余矿(加宽合法性缺口、CLAUSES §4 条款批)记入 §4 队列。

**测量跑新基线(2026-08-02,零拒收)**:PLENA_full 534 full + 94 partial,
**628/628 round-trip,22 个落地模块、最深 4 层**(12m32s);coral 顶层
56/56,3 模块、深 2(1m55s)——"M1 不动 coral"预测相符。
**悬案备案**:PLENA +81 落地中 +45 归映射族,**+36 未拆分**(工具与语料同批
上车、旧逐条快照未存);钉死需一次对照跑(旧语料×新工具,~12 分钟,待批),
不批则论文如实写"合并效应"。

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
正事是三颗芯片:PLENA_full(112)、coral-npu(顶层 32,已有真实传播;
decode 21 为次级视图)、tiny-tpu(20)。

**进行中 → [PLAN-1c-chip-boundaries.md](PLAN-1c-chip-boundaries.md)**:
C0 vd 返修 → C1 coral 顶层边界(主攻:RvvCore top,验收硬杠=出现真实
传播)→ C2 decode 第二轮从账里捞 → C3 tinytpu 适度补。执行归 Leiqi 的
Agent,验收归 opus5-high subagent。

**PLENA_full 整芯片验收已跑(2026-08-01 20:28,8m48s)**:112 条 →
**453 full + 94 partial,547/547 round-trip**;290 assert + 257 assume;
产物 3,941 份(453 equivalent / **199 design-stated** / 94 partial /
397,320 notice);frontend 拒收清单**空**——今天全部新性质均可转换。

~~**table.py 两个账目 bug(排队修;修好前 PLENA_full 与 coral 的表一律
不得引用、不得对 coral 跑 `make table`)**~~ **已修(PLAN-1d E6)**:
① `kinds()` 通配 `spec/*.sv`,把 ext 批 4 条混进冻结表(116≠112,
response-causality 整行幻影);
② coral 两个**嵌套**边界被同一通配加成一行 51 条 intent(正犯 Agent.md
第 7 条)。修法比原设想更彻底:**kinds 只读 `config.mk` 里 TOP 对应的
那一份 spec**,两个 bug 一并没了;另补红线——性质头上没有
`semantic_class:` 行就报错,不静默跳过。实测 116→**112**、51→**32**,
三芯片第一轮表见 `docs/PLAN-1d-rulings-execution.md`。

**剩余收口** → **已收(PLAN-1d,2026-08-01)**:coral 顶层已跑(32 条,
55 落地,20:43);tinytpu 已在 E2 改写后重跑(20 条,52 full + 2 partial,
54/54 round-trip);coral decode 作为**次级边界**按裁定 E3 不进表、本批不跑;
`make table` 已出**三芯片第一轮表**(PLENA_full 112 / coral 32 / tinytpu 20,
三个 PLENA 夹具的表照出不引用),全部贴在
[PLAN-1d-rulings-execution.md](PLAN-1d-rulings-execution.md)。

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

## 3. 实验 —— 持久账本已立:**一切实验数字只认 [report.md](report.md)**
(Leiqi 2026-08-02 设立;下文清单保留作队列,数字以账本为准)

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

## 4d. 2026-08-02:环境导出两裁定(coral triage 审计后,Leiqi 逐题裁定)

背景(report.md §十一补):隔离证明的子件初始态与输入完全自由,coral 16 条
refuted 里 4 条被审计判为**自由初值伪反例**;EBMC 内置 `--reset` 为一次性
复位语义,会废掉 held-in-reset 形态的真发现。项目主旨重申(Leiqi 原话):
现实工作流是工程师证不出来就手工一点点加起点/环境约束;**本项目的一大
动机就是生成一定不会错的起点**。

- **裁定 D1(欠约束修复 = 方案 2+3,方案 1 淘汰)**:
  ① 复位契约作为**环境事实条目**写在芯片最外层边界的 spec 里、只写一次,
  工具当假设搬运下去(允许复位再断言,不采用一次性复位语义);
  ② 父模块**真实驱动逻辑里读出的**输入事实(接死常量、钳位类)自动喂给
  子件证明——机器导出、构造上不会错,不许人工在模块层面添加假设。
- **裁定 D2(整机唯一落点开窄例外)**:唯一落点是整机实例的性质,允许
  按正常预算(60s/32GB/scout)对整机试一次;证不出很正常,如实记
  "试了,预算内没搞定"进 report 乃至论文。多落点性质维持整机跳过。
- **附带授权**:PLAN-3a 落地过验收后,tiny-tpu 与 coral 两个**判决重推跑
  已批**(coral 现有 16 条 refuted 在重推前不得进论文);PLENA_full 证明跑
  仍待届时点名。

## 4e. 2026-08-03:Tier-2 筛选 + decode 路线(Leiqi 当场裁定/背书)

- **裁定 D3(Tier-2 筛选,Leiqi:「总的筛选一下」)**:coral 6.6 万条
  notice 是 (性质×实例) 笛卡尔积,绝大多数为零关系行。执行标准(lead
  提案,待 Leiqi 反对即改):**保留非零 σ 关系的 notice**(assign 链上
  被断、切片越界、拼接被拒等——工具能力边界的证据),零关系行压缩为
  每模块一行计数。**优先级更正(Leiqi 追加:「我先完成工具本身对于
  Tier-2 的处理」):立即动工,不等战役**——并发风险评估:战役进程已
  exec,换盘上二进制无影响;编译限并发、测试只用单元语料,战役耗时
  画像(证明 ~9s、超时饱和 91s)离 60s 线余量充足;账本披露并发事实。
  筛选后 PLENA 产物用一次免证明的 transport 重生成(FIX-7 判决回放)。
- **论文结构裁定(Leiqi)**:decode/「只有本地写得出的 spec」这条线在
  **evaluation 单独占一章**(与三芯片主表分开)。写入 report.md §七。
- **裁定 D4(decode 路线)**:整体上移否决(顶层词汇没有译码输出;
  "写在顶层靠运输下去"已被 §二 实验证死 computed=0)。**映射族留在
  decode 次级边界直接证**——Leiqi 背书叙事:「很多 spec 也只有本地能
  写出来,我们的故事会更好看」= ConsFlow 主旨(内层 spec 好写不好证,
  导出环境让它第一次独立可证)。decode 诊断跑已发(E3 口径:不进表、
  独立归档)。**上移子集**(输入编码保留格→顶层 inertness 族)维持
  §4b 待立项。
- **时间表倒排(lead 草案,待 Leiqi 裁定;截稿 2026-09-09 AOE):**
  - **本周(–08-09)**:战役三站收官 + 开奖 triage;M1.5 做/不做拍板
    (侦察 dossier 今日出);Tier-2 筛选落地;decode 表入账。
  - **08-10–08-23**:论文初稿(写作侧);实验/工具侧只修不加;
    17-vs-9 随导师会定稿。**M1.5 若做,08-15 前必须落地**,否则数字
    后期翻炒。
  - **08-24–08-30**:全文成稿;红线审计(§七);**数字冻结跑**
    (全部表一键复算,自此 src/spec 冻结,只改文字)。
  - **08-31–09-07**:打磨 + 导师过 + buffer;09-09 AOE 交。

## 4f. 2026-08-03:M2 候选立案(穿逻辑锥吸收;Leiqi 定向)

Leiqi:「穿过真逻辑需要更多工程量,我们需要去研究 automaton 里面有什么
东西」。方向:把父侧组合锥编译进 Büchi 监视器的原子表达式(语义=内联
定义,精确非篡改),证书声明"锥逐位取自网表",锥深设上限、支持集必须
全部子件可见,跨父模块即拒绝。已知甜点:coral rvv_idle 三条的拦路逻辑
仅一个与门。侦察 memo 在做(自动机层现状 + 浅锥分布 + 领域坐标 +
S/M/L)。**时机:本篇只写 future work + §十三 测量;动手在交稿后。**
M1.5(纯改名链)按卷宗建议倾向不做,待 Leiqi 终拍。

## 4c. 2026-08-03:证明轮口径全齐(Leiqi 逐题裁定)

- **标准**:k-induction = proved 的唯一来源;BMC 当侦察(默认查 20 拍),
  两者都戴表;**BMC 干净是独立结果**(裁定追加 2026-08-03):proof 行四值
  proved / refuted / **bounded-clean (k=N)** / unknown,bounded-clean 如实
  进 Result 与表,永不冒充 proved;占比不猜、跑出来入表。
- **预算**:每次尝试 k-induction 60s / BMC 30s / 内存硬顶 8GB(进程级
  RLIMIT),超即记 unknown(带原因);全部命令行可调(2d 的 --prove-*)。
- **调度**:串行一次一个,不造调度器;首轮实测分布后再调。
- **顺序 + 新立标准作业**:**快速实验一律 TinyTPU 先行**(最快出表)——
  证明轮:TinyTPU 试刀 → coral(预言开奖)→ PLENA_full(通宵档)。
- 开跑条件:PLAN-2d 的 --prove 落地并过验收。

## 4b. 2026-08-02 深夜:讨论迁址 + 两个新工作项

**讨论迁址**:实验/工具/论文的一切讨论移至 Papers 仓
`2027_ASPLOS/DISCUSSION.md`(远端 agent 已并档,单文件,英文;更新写成
带日期的节,commit 并 push)。veval 数字仍以本仓 `docs/report.md` 为准。

**类合并 17→9 已落地**(`3ffc3de`;17 类状态在 `fc8236c`),审核档
report.md §九,Leiqi 读审待回。

**新工作项(待立任务书):**
1. **coral 顶层立 instruction-legality 族**——Leiqi 更正:coral-npu 是
   一个 benchmark、顶层是 RvvCore;decode 的 193 条指令合法性不广播,
   顶层现只有 2 条。下一份 coral spec 任务书的对象。
2. **Trainium2 第四 benchmark**——Leiqi 宣布;来源/边界/证据等级三问
   待答,答完按标准布局(rtl/netlist/spec/config.mk)立项。

## 4a. 2026-08-01 深夜追加裁定(逐题过完的后半场)

- **拼接穿透必须做**(PLAN-2c):双 Opus job 背对背(实现/测试互不可见),
  benchmark 只做事后测量、不做验收标准。执行中。
- **实验顺序**:coral 预言分析 → 证明轮(**单模块级**:约束在单个模块上
  成立即算)→ 破坏实验最后。当前主攻仍是语料扩充。
- **"满意的数量" = 族完备**:逐类找出联动表(操作码表、保留格、单元对、
  通道表),全枚举或注明挑代表理由;**映射族(opcode→译码结果)是第一张
  表**。不拍全局数字。
- **时间表暂不定**(截稿 2026-09-09 AOE 记录在案,届时再倒排)。
- **产物三项**(PLAN-2d,等 2c 落地):词汇表回到 Tier-1/Tier-2 +
  `proof: proved/refuted/unknown` + "Should read spec from …",黑话退场;
  **两文件分家**(.sv 只放 Tier-1+接死常量,notes 承接 Tier-2);
  **--prove 开关**(默认关,超时/内存双阀,k-induction 才写 proved)。
- **claim 内部类型化拖到交稿后**;E2 前件收窄(空间维为零)已追认。

## 4. 裁定与执行队列

**2026-08-01 已裁定四项**(执行记录在
[PLAN-2b-ruled-fixes.md](PLAN-2b-ruled-fixes.md)):already-local 导出
(R1)已完成;σ 合同并入产物、design-stated 单独一节、按实例编号、分母
单列(R2)已完成;brk_sticky 合并 82→81(R3)已完成;irep intern 拖到 §3
连复核器一起重建(已记入 §3.6)。

**本批下一步(已批):**扩写后的五个子 benchmark + PLENA_full 整芯片验收,
随后 `make table` 形成第一轮新表。

**2026-08-01 晚已逐题裁定并落地**(执行记录、逐字节核对与三芯片第一轮表在
[PLAN-1d-rulings-execution.md](PLAN-1d-rulings-execution.md);工作树待 review
后提交):

1. ~~**LMUL 选择位**~~ **裁定 E1**:既有两条**本体不动**,出处降为
   design-declared(引 RvvFrontEnd.sv:250/254,§3.4.2 只作背景);另
   **新增两条架构版**选 inst[2:0],引 §3.4.2、independence=true。
   decode 19→**21**。
2. ~~**tinytpu 两案**~~ **裁定 E2**:`tpu_empty_weight_cmd_quiet` **改写**
   为观察 `pe_enabled == 2'b00`(空权重命令不得使能阵列),原"无脉冲"
   预期记为设计发现(unified_buffer.sv:185 脉冲空发);
   `tpu_empty_input_cmd_quiet` 补 `##1 !ub_rd_start_in` 守卫,D7 了结。
3. ~~**coral 双边界的 --out/--log 覆盖**~~ **裁定 E3**:芯片表**只有顶层**,
   decode 降为次级诊断视图(照 PLENA 子模块夹具先例),不进表、跑它的人
   自行归档;**Makefile 与 config.mk 不动**。decode 边界的旧数字维持
   "作废,不引用"。
4. ~~**R2 类名案**~~ **裁定 E4**:新立 `configuration-state-legality`
   (16→17 类,对 R2 贴合度高),coral 两份 spec 的运行时条目迁入(各 5 条),
   Zve32x profile 条目与 PLENA 的 `isa_v_ele_op_available` 留原类。
5. coral 两处"实现疑似违背标准"(vill 未清零 vtype 其余位,§3.4.4
   shall;inst_ready 无复位限定)——证明轮裁决。**裁定 E5 已定**:这两条
   性质**保留、文本零改动**,理由记在 coverage("不成立也是成果;spec 三
   环节已验对,证否发生在证明环节")。
6. **OCP MX / IEEE 754 文档入 RelatedWork/**(已降级,夹具解封用)。
7. ~~`table.py` 全覆盖红线是否重建~~ **裁定 E6 并已修**:见 §1 与 §3。

**仍待 Leiqi 的**:第 5 条的证明轮裁决、第 6 条的文档入库;另有 PLAN-1d
文末执行侧自陈的三点(decode 未跑、E2 第一条前件窄化的选择、
`semantic_class` 覆写作用域)。

**新增待裁(2026-08-02,trace 轮验收提出):**误标为 `reset_contract*`
前缀的 **assert** 若只涉及输入,会被当作环境前提**授予**证明器(断言变
假设,方向反转)。现状 = 响亮警告 + 产物披露 + 进环境指纹(判决可退休),
行为不变。问题:是否升级为**硬错误**?理由:该前缀没有任何合法的 assert
用法,而 stderr 在芯片跑里是弱通道;反对理由:硬错误会让一个拼写失误
中断整场战役。

**新增待裁(2026-08-03,PLENA triage 打印修复后暴露):**产物里的**带作用域
常量名**(`tl_pkg::Get` 等 5 个、`$unit::C_BREAK` / `$unit::INVALID_OPCODE`)
使 8 份 PLENA_full 产物无法单独过 `ebmc <product> <netlist> --top ...`:
包名不在编译单元里,`tl_pkg::` 连**语法**都过不去(需 `TOK_PACKAGE_IDENTIFIER`),
`$unit::X` 语法可过、类型检查报 `identifier X not found in package $unit`。
两条路都已在 vendored ebmc 上验通(scratch 实测):

- **路 A(产物自带声明)**:产物开头补一段"边界点名的常量,按已细化值
  重述,使本文件可独立读入"——包名一个 `package tl_pkg; localparam ...
  endpackage`,`$unit::` 名一条编译单元级 `localparam`。风险:若有人把
  产物和设计真正的 `tl_pkg.sv` 一起喂给 ebmc,包重复声明会报错。
- **路 B(印数值)**:`expr2verilog` 的 enum 分支改为印数值(可带
  `/* tl_pkg::Get */` 注释)。改的是 vendored 打印器,ebmc 自己的
  `--show-properties` 可读性一并降级。

两条都改变**产物词汇/格式**(PLAN-2d D1/D2 管辖),按 Agent.md 不擅自改,
留裁定。现状:三个印刷缺陷(patch 0027)已修,这 8 份产物的下一个报错
就是 `::`;其余 207 份 PLENA_full 产物不受影响。

**已实测的旁证(2026-08-03,scratch,未改产物)**:把打印修复后的产物
与 `netlist/tl_pkg.sv` + 一段三行 `$unit::` localparam 一起喂给 vendored
ebmc,`tl_master_..._spec` **整芯片网表下 7 秒内 parse+typecheck+synthesis
全过**,性质印回来正是
`host_a_o[180:178] == tl_pkg::Get` / `host_d_i[5:0] <= $unit::C_BREAK`。
注意**文件顺序**:包文件必须排在用它的文件之前,否则 `tl_pkg::` 仍是语法
错误。也就是说路 A 只差产物自己写出那几行声明。

## 下一步实验预列(2026-08-05 口头裁定,未排期,待 Leiqi 发令)

1. **单模块起步、逐层传递(封闭性 demo)**:在一个模块上跑,产物 spec 作为
   下一层输入再跑——验证"products are valid inputs"。分层算子架构本身是
   下一阶段工作(讨论.md 2026-08-05 节),本条只做最小实证。
2. **refuted 深挖为 case study**:105/19/3 裁定表已是素材库,从 14 根因里
   选案例扩写(R5/R9/R12/LD_OUT_FP 已成链,其余待选)。
当前状态:**不跑任何东西**——服务器有其他任务(Leiqi, 2026-08-05)。

## 队列追加(2026-08-06,组会讨论裁定:设计上需要,暂缓补上)

3. **讨账报告(discharge report)**:run 结束后按性质同名连接 assert↔assume
   两侧,输出两张表:①每条被使用的 assume ← 在哪个实例被 assert、判决如何;
   ②每个模块判决分三档——无条件成立(所用担保全部 proved)/条件于被驳担保
   (即 R2 类波及圈)/条件于未决担保。纯 verdicts.json 后处理,不涉证明引擎;
   实现前可先用脚本按需出数。

4. **作者 assume 内部驱动守卫**:作者写的 assume 若其信号在芯片内部有驱动者,
   现状是各落点静默保持 assume 且可作前提(自我担保陷阱,ModuleSpec.cpp:1432)。
   语料 18 条均只读芯片输入,未受影响。待裁定:警告 or 在驱动者处翻 assert。

## 施工单定形(2026-08-06 晚,Leiqi 裁定)

1. **工具修好(独立,先行)**:讨账两件套(run 级 discharge report + 产物
   assume 行回填 discharged at <driver>: proved/REFUTED/trusted)、判决三档
   分类入汇总、作者 assume 内部驱动响亮警告(翻 assert 与否另行裁定)。
2/3/4 → **实验做 solid(一件事)**:finish coral(12 条裁定+trace 补采)与
   tiny-tpu(超时重试/补 spec)、顶层性质下落卷积表、可查证 Appendix
   (盘点→rationale 裁定→补注→装配脚本)。
5. **case study 与后续工作**:Local_P case study 具体形态待 Leiqi 定义
   (留洞,勿按博后2号 2026-08-06 的猜测施工);引理反哺整机归此。
6. **冻结跑:再看**。

## 压轴项标记(2026-08-06,导师要求)

**不一致深挖 = 前置全部完成后的论文极重要部分**。依赖链:工具修好 →
coral 重判(新二进制一趟出 trace+discharge+产物)→ coral 12 条按 PLENA
规格裁定 → 全部根因写成调查级档案(现象→波形→定位→波及圈→修复建议)→
外部确认文本(coral 上游 issue 草稿先备,提报时机 Leiqi 定;PLENA 内部渠道)。

## 状态更新(2026-08-07 晨)

施工单 1 号(工具修好)✅ 完成并提交:讨账两件套+premise_tier+守卫(48d3005)、
W2b 深度错配修复(4cf4fd3)。2/3/4 号(实验 solid)进行中:coral 重判×2 ✅
(trace 缺口关闭→修复后重判,提案 12 GENUINE/C1-C5)、tpu 600s 重试 ✅
(零转化,如实入账)、五份 spec 目录 ✅、spec-gaps.md ✅(补种范围待裁)。
待 Leiqi:coral 终裁、C4 措辞、补种范围、motivation example。
待排期:PLENA 新二进制重跑(并入冻结)、EBMC |=> 假设静默丢弃守卫、
mailbox(按 2026-08-06 指示押后)。

## 裁定(2026-08-07 晨,Leiqi)

mailbox 项从清单删除(需要时 Leiqi 主动叫)。PLENA/全家重跑:**等全部
benchmark 补种完工后总跑一次**(实验总时长不大,不分批烧)。EBMC |=>
假设静默丢弃守卫:批准,即刻施工。spec 补种(coral+10/tpu+11):**即刻
起草,当日下午 Leiqi 审整份清单**——写入 spec 文件但不提交,审后落地。

## 裁定(2026-08-07 午,Leiqi):decode 条目上浮至芯片顶层——推翻 D4

原 D4(2026-08-03)"decode 整批上浮否决"作废。新裁定:coral decode 边界
的 210 条以层级引用形式在 rvvcore_spec.sv 重述(PLENA 先例:顶层 spec
读内部总线),由搬运机制沉回 decode 模块落地。执行分两步:①试点验证
(网表层级路径真名 + 单条端到端:重述→搬运→落 decode→判决);
②试点通过后机械重述全批。decode_ari_spec.sv 保留为历史/诊断视图,
论文引用哪份待后裁。

## PLAN-4 立项(2026-08-07 夜,Leiqi 裁定:冻结前做)

sby 升级通道:整机唯一落点+模块超时名单的外挂引擎重试(前提对齐 gadget、
独立账本、引擎标签、反例前提审计、冲突即停)。任务书 docs/PLAN-4-sby-
escalation.md 自足。证据:sby 在整机上 20s 证掉我们表中 unknown 的
reset_no_async_writeback;地板价~110s 是整机 timeout 真因。引擎工程项
(同实例摊销模型构建)与单一编码多引擎归投稿后。

## SVA 支持矩阵后续(2026-08-08,来源 sva-support.md,冻结前必修①)

① **活性空真断层(CRITICAL)**:纯活性监视器 error 恒假→AG(true) 空证。
  PLENA fetch_progress 的 proved 判决作废待撤(全语料唯一活性条目)。
  修法:isSafetyOnly 为假的性质拒绝出 proved(记 unsupported-liveness),
  最终跑前落地并重判该条。② cover 被倒置为反向 assume→改为拒绝。
  ③ $past 门控参数被吞→拒绝。④ until_with 归一化改名漏洞(产物不编译
  却过回译)→修替换键。⑤ L5 白名单漏 s_always。⑥ 时钟事件丢弃/负沿
  改正沿:论文披露(语料单时钟不受影响)。

## 裁定(2026-08-08 午后,Leiqi):sby 内嵌工具本体,冻结前交付

外挂脚本升格为正式引擎适配器:--escalate sby(unknown 自动升级)/引擎标
签入 verdicts.json(additive)/前提对齐与反例审计与活性拒证全套规矩随行/
无旗标时逐字节不变。开发 job 已派,背对背+验收后由 lead 提交。单一编码
btor2 导出仍归投稿后。

## 队列(2026-08-09):--prove 增量(跳过已判)选项

现状:--prove 无条件全量重判(记录在案,ModuleSpec.cpp:841),故"只补升级"
无法只跑 unknown,补跑=全量重烧。PLENA 跑前值得加:环境指纹未变的已判
行从账本回放、仅 unknown 行重试+升级。soundness:回放前校环境指纹(变了
必重判);--property 过滤不可代替(会削同实例 sibling 前提,已验)。

## 队列(2026-08-12):产物独立 elaborate 缺陷

发现于 motivation 表格补测:generated product 中引用 generate 块内部信号的
属性(如 `DECODE_UNIT[0].u_decode_unit...`)缺实例前缀(`u_dut.`),单独
elaborate 报 unknown identifier ——产物在 campaign 内可证(campaign 用的是
整机 elaboration,不走产物文件),但**作为独立工件交给工程师就编不过**。
这打脸"可复用工件"主张,必须修:产物打印层次引用时统一加实例前缀(叶子
模块产物无此类引用故正常,d4 验证通过;补丁 sed 验证前缀修法有效,d2/d3
补丁后待验)。同根源:sby 白名单拒收的 dotted-name 形状。修复后产物应
全部通过独立 elaborate 冒烟(新增单测:每个产物 slang-parse 一遍)。
