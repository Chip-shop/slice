# PLAN-3a — 环境自动导出(裁定 D1)+ 整机窄例外(裁定 D2)

裁定台账:PLAN.md §4d。审计证据:report.md §十一补(triage,2026-08-02)。
本任务书自足;执行者不需要读 triage 原始记录之外的任何讨论。

## 0. 为什么(一段话,给执行者)

隔离证明把子件从芯片里剪出来,剪完后**开机初值与输入端口完全自由**
(InstanceHarness.cpp:75 端口全不连;EBMC 复位选项在 ElaboratedDesign.cpp:87-89
声明了但无字段可达)。coral 战役 16 条 refuted 里 4 条因此是伪反例。
现实工作流是工程师证不出来就手工一点点补假设——补错了是假证明,补保守了
问不出问题。**本项目的主旨之一就是生成一定不会错的起点**:环境约束要么是
芯片边界契约的搬运,要么是从父模块真实逻辑里机器读出的事实;模块层面
永远没有人手写的假设。

## W1 复位契约条目(裁定 D1①)

**Spec 侧**:新立条目节 `reset-contract`,只写在芯片最外层边界 spec。
内容 = 该芯片对外承诺的复位协议(coral:rstn 低有效异步;开机时刻复位
处于断言态)。**记账铁律:reset-contract 条目是环境事实,不是硬件应许——
永不计入 intent 数、永不进芯片表、不参与 12/9 类分类。**

**工具侧**:reset-contract 条目按既有 assume 通道运输(usableAsAssumption
一路),证明时作为前提喂给引擎。语义要求(裁定原文):
- 要求"开机时刻复位处于断言态",**不禁止之后再次断言**——held-in-reset
  形态的问题必须仍然问得出(`rvvcore_reset_no_inst_accept` 是验金石)。
- **不采用** EBMC `--reset` 的一次性复位语义;**不做全局寄存器清零假设**
  (那是发明出来的约束)——寄存器的确定性只能经由复位逻辑自身传播
  (coral 为异步低有效,复位断言即刻清零被复位的触发器)。
- 实现自由度:可在 MonitorProof 的 init()/假设合取处落地(机制已存在,
  14 条 assume 就是这么进去的),cycle-0 约束合取到 init() 即可。

**已知边界(不许悄悄修掉)**:RvvFrontEnd 的 `config_state_q.lmul_orig`
复位分支漏赋值(RvvFrontEnd.sv:326-347),复位传播不到它。若因此某条
published_* 在 W1 后仍被驳倒,那是**真发现**(未复位触发器直达端口),
如实入账,不得为了表好看去改 RTL 或加清零假设。

## W2 父级导出输入事实(裁定 D1②)

两个子部,难度悬殊,分开验收:

- **W2a(必做)**:R2 已记录的 σ 接死常量合同(design-stated,产物里已
  按实例编号)在 --prove 时作为假设喂给该实例的证明。构造上为真
  (常量绑定读自真实实例化),零风险。
- **W2b(探索,可降级)**:钳位类范围事实。样板:RvvCore.sv:136-142 把
  `queue_capacity_i` 钳到 ≤8 再传给 frontend。允许从**父模块驱动该输入
  端口的表达式**做结构识别(min/三目钳位这类有限形状),识别出的范围
  事实喂给子件。**soundness 规则:只喂结构上必真的事实**(从驱动表达式
  语法直接得出,不需要状态推理);识别不出的形状一律不喂、不发明。
  若实现代价失控,则 W2b 记入 PLAN-3b 候选,capacity 一案在账本里维持
  "已知伪反例 + 第二反例 UNDECIDED"原状——降级要在报告里明说。

## W3 整机窄例外(裁定 D2)

`ProductProof` 的整机跳过收窄:**仅当性质存在非整机落点时**才跳过整机
实例;唯一落点是整机的,按正常预算(60s/32GB/scout 20@30s)真试一次。
proof 行原因文本相应分流:多落点的维持
`not attempted: whole-design instance …`;唯一落点的写实测结果
(多半是 unknown 带超时/内存原因——**证不出很正常,如实记账**)。
已知清单:coral 10 条(report.md §十一)、tiny-tpu 至少
`tpu_empty_weight_cmd_quiet`。

## 验收与纪律

1. **开发/测试背对背**(PLAN-2c 先例):实现 job 与测试 job 互不见对方
   产出,测试只依据本任务书写预期,裁决按任务书定义,不迁就实现。
2. **单元语料铁律**:开发与测试全程只用 test/tools/ 单元语料;语料形状
   照抄真实 RTL(复位形状抄 RvvFrontEnd.sv:326-327 一族,钳位形状抄
   RvvCore.sv:136-142),表头注明出处。
3. **判决指纹**:W1/W2 喂进证明的环境前提集合必须进 FIX-7 指纹(这正是
   悬了一轮的 assume-覆盖问题,就此了结)——环境集合变了,旧判决作废重推。
4. **预登记(写在跑之前,report.md §四 纪律)**:
   - W1 后重推 coral:4 条伪反例(published_vsew_defined /
     zve32x_no_sew64 / published_vlmul_supported / published_vl_within_vlmax)
     预期不再 refuted(变 proved 或 bounded-clean 或 unknown);
     11 条判真预言预期**依然 refuted**;
     `published_vlmul_supported` 有独立悬念:可能因 lmul_orig 未复位而
     仍倒——若发生,升格为真发现。
   - W3 后:coral 10 条唯一落点从"未尝试"变为实测结果;tinytpu 整机条目
     同理。
5. **过验收后的重推跑已批**(裁定 D1 附带):tiny-tpu、coral 各一次
   `make run BENCH=X PROVE=1`。PLENA_full 不在本批。
6. 提交归 lead;工作树留待 opus5-high 验收。

## 完成定义

- [x] W1 落地:两 spec 各立 reset-contract 节(纯增行,52→53 / 21→22,
      既有条目零字节变化);验金石三连过:held-in-reset 仍 refuted(cycle 1)、
      复位再断言可达(cycle 2,无一次性语义)、lmul_orig 缺口仍 refuted
      (无全局清零)
- [x] W2a 落地:tied proved / free refuted(known-answer 对)
- [x] W2b 落地未降级:识别 4 种钳位形状;验收员另造 6 个对抗形状
      (异号/非常量界/两臂不一致/符号扩展等)全部拒喂,soundness 无破口
- [x] W3 落地:唯一落点真尝试(语料实测 refuted 带新原因文本),多落点
      原因文本与 HEAD 逐字节一致;单趟 Tier-1 计数,无二次扫描
- [x] 环境集合入判决指纹(独立 environment 字段,见补遗 A9);退休不回放,
      老账本迁移实测:有前提处退休、无前提处逐字节回放;
      套件 4/4、72/72、282/282(207→282 逐节对账无丢失)、84/84
- [x] 背对背交叉验收过(盲测 18 PASS / 4 FAIL 全裁 test-wrong / 1 FLAG;
      验收 COMMIT-READY 零阻塞)
- [ ] 重推 tiny-tpu + coral,预登记逐条开奖,report.md 入账(进行中)


## 补遗:盲测方 A1–A8 含混点的定义裁定(lead,2026-08-02;裁定本体不变)

- **A1(复位语义的精确含义)**:reset-contract 只约束**复位端口在
  cycle 0 处于断言态**;触发器初值不受任何直接约束,其确定性经转移
  关系(设计自己的复位分支)传播。"即刻清零"一语描述的是异步硬件
  行为,不是建模要求。推论:复位守卫的性质在 cycle 0 因守卫为真而
  免疫,cycle 1 起吃到已复位的状态。
- **A2(记账边界)**:铁律约束的是 intent 数、芯片表、taxonomy;
  transport 汇总行里 assume 通道的机械计数**允许**包含环境条目,
  能单独标注更好、不强制。C9 类差异判 FLAG 非 FAIL。
- **A3(与 table.py 红线的撞车,实现必做)**:table.py 必须认识
  reset-contract 节并将其**排除在 kinds()/intent 之外且不抛红线**;
  红线对其余无 semantic_class 的性质照抛。这是 W1 的组成部分。
- **A4/A5(W3 落点定义)**:"非整机落点"按 **Tier-1 行、逐 property**
  判定;Tier-2 notice 不是落点。
- **A6(降级书面化位置)**:实现报告 + 本文件执行记录节,两处。
- **A7(tiny-tpu 极性)**:reset-contract 逐 benchmark 陈述**自己的**
  协议(tiny-tpu 为高有效 `rst`,cycle 0 断言态 = rst=1);语法必须
  自然支持两种极性(它本就是对端口的一句环境事实)。
- **A8(W3 时钟成本)**:已含在获批重推预算内(coral ~10×90s、
  tiny-tpu 至多 ~11×90s),无需另批。

- **A9(验收后追认,lead)**:环境前提集合的指纹落在判决记录的**独立
  `environment` 字段**,不并入 `content`——产物能区分"性质文本变了"与
  "环境变了"。C17 判据按字段名检查故 FAIL,裁 test-wrong;操作条款
  ("环境变了旧判决作废重推")由 C18 + §J + 迁移实测三方验真。

## 执行记录(2026-08-02,dev + 盲测 + 验收三方完账)

- 实现面:16 改 + 5 新,+802/−50;新 src/prove/Environment.{h,cpp};
  spec 侧纯增行。验收员逐文件核过均在任务面内。
- 盲测 4 FAIL 裁决:C17 = A9(见上);C16a/C14/C14b = 盲测语料
  w3_landing_unit 的多落点性质经 assign 直通,两落点全 Tier-2,
  round-trip 退化——验收员修正语料重测,W3 行为全对。
- 遗留(非阻塞,记队列):① reset_contract 前缀裸匹配会静默吞掉
  误标性质(实测 reset_contractual_* 消失且无诊断)——待加响亮告警;
  ② FIX-6 blamed 空集时空真(有 blackbox_unit 正向兜底);
  ③ landingsElsewhere 未滤 reset-contract 行(键不被读,纯化妆)。
