# srcProof — veval 判定逻辑的 Coq 证明

这里用 Coq（Rocq 9.3，只用 Stdlib）把 `src/` 里**做判断的那部分代码**照原样写成模型，
再证明它们应当满足的性质。证不出来的地方，就用一个具体输入把反例证出来，
这就是 bug。每个模型定义旁边都注明它对应的 C++ 行号（`models src/...:LINE`）。

```
make -C srcProof          # 编译全部 34 个 .v 文件
make -C srcProof check    # 编译 + 检查：没有 Admitted/Axiom，533 条定理全部 "Closed under the global context"
make -C srcProof clean
```

规则见 `CONVENTIONS.md`。每个目录有自己的 `FINDINGS.md`：Bug（带 Coq 反例和具体输入）、
Hazard（今天没出错，只是因为调用方碰巧满足某个没人检查的前提）、Optimization、Proved（已证明的定理名）。

| 目录 | 对应代码 | 文件 | 定理数 |
|---|---|---|---|
| `Qualify/` | `src/result_validation/`：证明依赖图、premise tier、replay 规则、ledger 状态 | 5 | 69 |
| `Check/` | `src/workflow/`：`veval check` 的 guarantee 复用、reuse、report、journal | 5 | 84 |
| `Transport/` | `src/lowering/`：PackedBits、signal alias、Reach、4 跳时序搜索、去重、landing | 9 | 163 |
| `Verdict/` | `src/artifacts/`、`src/verification/Sby*`：引擎状态 → verdict 词，汇总计数 | 7 | 104 |
| `Runtime/` | `src/verification/`：并行准入、重试/续跑、job_id、预算解析 | 4 | 62 |
| `Automaton/` | `src/automaton/`、`src/yosys/LivenessToSafetyPass.cpp`：safety monitor、`disable iff`、liveness→safety | 4 | 51 |

## 修复状态（2026-10-26）

除下面两项待裁决外，所有 bug 都已在代码里修好（均未 commit）。每处修复都有复现用例，修复前答错、修复后答对：

- `veval check` 的两个 soundness bug（guarantee 错位、`true` 端口）：已修复，复现用例见 `Check/repro/`。
- 修复中新发现两个打印 bug，同样会印出“指向别的位”的属性：
  - 内部信号带非零起点或升序范围时，`u_dut.w[2]` 被印成 `u_dut.w[2 - 1]`（`src/lowering/GeneratedSpecs.cpp`）；
  - 打印器漏掉右侧同级运算的括号，`7 - (1 - 1)` 印成 `7 - 1 - 1`（vendored `expr2verilog.cpp`，记为本地 patch `0033`）。
  两个都已修复，复现用例和反例对照见 `Transport/repro/`。
- Transport 4 个、Verdict 4 个（B1/B2/B4/B5）、Runtime 5 个 bug：已修复。并行准入的新规则已在 Coq 里证明安全（`Runtime/Pool.v` 的 `admit_fixed_sound`）。
- **待裁决**：`disable iff` 提前报错（`Automaton/` B1），以及不受支持的 liveness 行算不算待定（`Verdict/` B3）。

回归测试：ctest 42/42 通过，19 个 Python 套件和 native runtime 检查全部通过。只有 `sby_check.py` 有 4 项失败，修复前就已存在：测试仍按旧 Python adapter 的措辞检查（"temporal induction"、"depth 5"），而现在的 native adapter 写的是 "complete proof receipt"。

对 ConsFlow 论文实验的影响（只读检查，没有重跑）：
- 两个打印 bug：三个设计、三个 arm 的全部产物（3×(14+216+20) 个）里都没有出现受影响的写法。270 条 observation 记录都是从 0 起的降序范围，下标里也没有连减；
- `veval check` 的两个 bug：campaign 的 Result 里没有任何 lifted-guarantee，不受影响；
- Runtime 的 bug 都在 native C++ runtime 里，而 campaign 用的是冻结镜像里的旧 adapter，不受影响；
- `disable iff` 的问题尚未排查，见待裁决项。

## 第二轮：对照检查（2026-10-27）

第一轮只覆盖“做判断”的代码。这一轮检查“生成交给求解器的东西”的那一层，方法是对照：同一个问题用两条互相独立的路去回答，答案不一致就是 bug。独立的那条路是 yosys-slang + SBY 跑整个设计，或者按 1800-2017 Annex F 手写的参考求值器。同时把第一轮已修的 bug 全部同步进 Coq 模型。

每个目录的 `FINDINGS.md` 开头都有 "Repair status"。复现用例在各自的 `repro/` 下：
- transport 那组可以用 `Differential/Transport/run.sh` 一次重放；
- 其余各组每个用例有自己的 `run.sh`，`Cli/` 里也有直接写在 FINDINGS 里的单行命令。

| 目录 | 检查对象 | 发现 | 处理 |
|---|---|---|---|
| `Automaton/IMPACT-disable-iff.md` | `disable iff` 提前报错对 campaign 的影响（只读，没跑求解器） | 走有问题编码器的 98 条属性全部不会提前报错 | 没有假反例，也没有可疑证明；修法仍待裁决 |
| `Differential/Transport/` | transport 改写和打印 | 13 个，其中 5 个让 `veval check` 对假属性报 `verified` | 9 个已修，2 个改为报错拒绝，2 个未修（见下） |
| `Differential/Sva/` | SVA → monitor 的编译 | 8 个 | 4 个已修，3 个改为按名拒绝，1 个未修（见下） |
| `Symbolic/` | symbolic evaluator、`freex`、Yosys pass | 3 个，都会给出错误结论 | 已修 |
| `Prove/` | premise、environment、product 的构造 | 5 个，另确认了 8 条已列隐患能否触发 | 4 个已修，1 个需定规格 |
| `Cli/` | 命令行、`evaluate`、experiment store、fast_refute | 13 个 | 12 个已修，1 个是有意的设计 |

**会给出错误结论的（都已修好或改为拒绝）**：
- 内部数组元素、struct 字段上的位选择打错了位；
- packed 数组端口被声明成 1 位，其余位被绑成 0；
- 嵌套的 `?:` 少了括号；
- product 丢掉了实例的参数覆盖；
- 用到 `$past` 的属性不检查第 0 拍；
- 旧 SBY 编码器的 `always [k:k]` 窗口一律从第 1 拍开始；
- 位宽不符的 tie-off 变成没有解的 assumption，结果所有断言都空洞成立；
- 无符号上下文里的 `>>>` 仍按算术右移；
- `dist` 被解析成 `x != 0`；
- `accept_on`/`reject_on` 被改写成另一个意思；
- 带门控的 `$past` 丢了门控；
- SBY wrapper 靠端口名猜 reset 端口和极性；
- in-process prove 用了默认 type 参数的子模块；
- RTL 改动后旧 verdict 仍被重用；
- symbolic evaluator 把截断位宽的嵌套 cast 当成不存在；
- `freex` 把部分为 x 的常量读成 0；
- 单独 elaborate 时丢掉 `real` 参数；
- liveness assumption 实际上没生效，却被列为“生效中”；
- `evaluate` 跳过了第 8 条裁决的检查；
- 旧版 root reader 不区分位宽。

**最后两项**：
- Verdict B3 按已有裁决（docs/agent.md 工作边界第 7 条）处理：translator 拒绝的 liveness 行保持 `unsupported`，不再算成待定；这一分支自己的注释也是这么说的。
- `disable iff`（Automaton B1）先加了一道只拒绝、不改语义的保护：body 形状能保证 monitor 只在窗口结束时报错的才编译，其余拒绝。两个反例被拒绝，基准 spec 里全部 426 条 `disable iff` 属性都在允许范围内。是否换成能接受更多形状的精确编码，留在 `docs/archive/context-20261030/PLAN.md` §4。

**原先列为未修、后来补上的**：
- 属性时钟事件（Transport 9 / Sva S7）：按 `SPEC-generation-field-lowering` 的要求，拒绝 negedge、没有边沿、多个事件、宏写的事件，以及时钟不驱动任何 flop 的属性；
- 混入别的设计版本的 Result（Prove B2）：qualification 现在核对 Result 的设计输入是否就是 lowering 的输入（campaign 数据上只读核对过，不受影响）；
- packed 数组上 `always_comb` 与连续赋值混用（Transport 13）：改为 elaboration 报错，普通向量同样会错，一并拒绝；
- `sby_check.py` 的 4 项失败：native adapter 补回了旧 adapter 写的证明方法、深度和 k，测试 162/162 通过。

**修 vendored hw-cbmc 的部分**：记为本地 patch `0034`，历史记录现位于 `src/frontend/hw_cbmc/PATCH-HISTORY.md`。

**新增的 Coq 证明**：
- `Transport/ReachFixed.v`：修复后的 Reach 一定会结束；报告的实例和 `from` 名单正好是能到达的集合，与顺序无关。
- `Transport/SequentialFixed.v`：记录的级数正好是 4 跳内跨时钟沿最少的那条路径的级数，也就是 `PropertyTransport.h` 注释所承诺的。
- 已修 bug 对应的模型都加了修复后的版本，并证明了相应性质，例如：
  - `usable_fixed_index_preserved`：可用的 binding 不改变位编号；
  - `fixed_refuted_needs_audits`；
  - `fixed_refusal_only_untranslatable`；
  - `fixed_clean_cancellation_retried`。
- 另有对照组写的 `Automaton/LegacyWindow.v`，证明修复后的 k 拍窗口守卫对任意 k 都精确。

**对 ConsFlow campaign 结果的影响**（都是只读核查，没有重跑）：
- `disable iff`：不受影响。
- 这一轮的 symbolic、`freex`、real 参数三个 bug：各组都在 campaign 输入上确认过，相关写法没有出现。
- 其余大多是 RTL 源码路径或 SBY 新 runtime 上的问题，campaign 用的是 Yosys netlist 和冻结镜像。

**reset 端口猜测**：3362 个带 reset 前提的 product 都只有一个名字与极性相符的 reset 端口，所以 campaign 很可能猜对了；但这只按名字查过，没有逐个端口核对。

## 已经证明成立的核心性质

- **证明依赖图（`ProofGraph.cpp` resolve）**：一条证明可用，当且仅当它自己通过本地检查、
  并且它依赖的所有证明（递归地）都可用。结果与队列顺序、重复引用无关。处在依赖环上的证明
  永远不可用，依赖这种证明的也一样（`resolve_correct`、`cycle_never_eligible`）。
  也就是说，循环 assume-guarantee 被正确拒绝了。
- **docs/agent.md 工作边界第 7 条（verdict 用词）**：bounded 请求永远得不到 `proved`；smtbmc 的 `proved`
  需要 basecase 和 induction 都通过；只有 induction 失败永远不会变成 `refuted`；被切过的设计
  只有在原模型上确认后才说 `refuted`；汇总时 bounded-clean 从不并进 proved（`Verdict/`）。
- **Replay**：源属性的最终状态与 chain 的执行顺序无关，同一条 chain 重跑也不改变结果（续跑安全）。
  `verified` 只能来自某个祖先完成的、合格的证明；`refuted` 只能来自 root 本身的反例并且 root
  上下文已确认（`Qualify/ReplayRules.v`）。
- **Transport 的基础部件**：`packedSlices` 拼回来正好是原来的位序列，而且切片数最少；
  signal alias 的结果是正确的等价类，与遍历顺序无关；每个 (property, instance) 只保留一行，
  留下的是最浅的路线（`Transport/`）。
- **Monitor**：safety monitor 的报错信号恰好对应坏前缀；liveness→safety 的转换既 sound
  又（对有限状态）complete，`phase` 位是必需的，不加它会在第一个周期出假 loop（`Automaton/`）。
- **并行准入**：在每个 worker 不超过估计内存的前提下，准入不会超出 pool 上限，也不会超过 worker 数（`Runtime/Pool.v`）。

## 发现的 bug（按严重程度）

**会给出错误结论的（soundness）**

1. **guarantee 被改写到错误的位上**：`src/workflow/ProvenAssumptions.cpp:97,107,160`。
   类型检查只看位宽，不看下标起点和方向，`[7:0]` 和 `[8:1]` 被当成同一类型。
   子模块输出接到父模块内部的 `wire [8:1]` 时，`y[1]` 被改写成 `wint[1]`（实际应为 `wint[2]`）。
   结果：开着 reuse（默认就是开的）时，一条**错误**的属性被报成 `verified`；关掉 reuse 则是 `refuted`。
   已用 `build/veval` 端到端复现，输入见 `Check/repro/wrong-bit/`。
2. **名叫 `true`/`false` 的端口没有被改写**：`src/workflow/ProvenAssumptions.cpp:25-29,150`。
   这两个词在 SystemVerilog 和 hw-cbmc 里都不是保留字，可以当端口名用。现在它们被原样保留，
   改写后指向了父模块自己的同名信号。同样是**错误**属性被报 `verified`，已复现，见 `Check/repro/true-port/`。
3. **`disable iff` 的 reset 只检查到 Spot 发现失败的那个周期**：`src/automaton/BuechiMonitor.cpp:427-440`
   （`src/frontend/CompileSvaMonitor.cpp:234,237` 也是同样的写法）。Spot 化简后的自动机可能比 SVA attempt
   结束得更早就报失败。例如 `disable iff (rst) a |=> 1'b0`：a=1 且下一拍 rst=1 时，SVA 中该 attempt
   被 reset 取消，但 monitor 在第 0 拍就报错。对 assert，这是假反例；对 assume，这会把环境约束得过紧，
   于是一个证明可能依赖了 SVA 原本允许的行为被排除（`Automaton/FINDINGS.md` B1，用 Spot 2.15.1 的真实自动机）。
4. **escalation 自己的 liveness lasso 检查永远不会执行**：`src/artifacts/SbyEngine.cpp:514` 先于 `:523` 判断，
   `:493-494` 的条件成了死代码。现在随工具发布的 `consflow_sby` 自己做了这项检查，所以只有换用别的 adapter
   时才会触发（`Verdict/FINDINGS.md` B1）。

**会让数字或覆盖率不对的**

5. Reach 会漏掉能到达的实例，并且漏不漏取决于实例名的字典序（`Reach.cpp:86-128`）；
   `from` 列表丢掉了经过 alias 才连上的边界信号名（`Reach.cpp:71`）。已复现。
6. 子模块输出端口的类型和父模块的 net 不同时（例如 `signed` 对 unsigned），这个端口完全没有 binding，
   属性被报告为“到不了这个实例”（`ConnectionMap.cpp:267,303-304`）。已复现。
7. 4 跳时序搜索报告的寄存器级数不是最少的，和 `PropertyTransport.h:772` 的注释不符
   （`PropertyTransport.cpp:2182,2190`）。原因是 visited 按先到先得，先到的路径不一定级数最少。
8. SBY 运行中的运行时故障（例如 FAIL 了但 trace 文件打不开）最后变成 `unsupported`，
   于是没有算进 undecided（`Sby.cpp:160` → `Adapter.cpp:52`）；`ProductProof.cpp:544` 和
   `Redemption.cpp:637` 两份 `classify` 对同一个引擎回答给出不同的词；`SbyEngine.cpp:151`
   用子串 `"timeout"` 判断，导致本应原样保留的报错行被 escalate。
9. 有一处需要 Leiqi 裁决：`unsupported` 的 liveness 行在 `SbyEngine.cpp:561` 变成了 `unknown`，
   也就是被算成待定；而头文件又写着不确定的 liveness 尝试应当是 `unknown`。两处说法需要统一。

**运行时 / 实验管理**

10. 并行准入低估了占用：`Pool.cpp:59-61` 用 `max(used, estimate*active)` 计算，只要有一个 worker
    超出估计就会多放人进来。按实验的实际配置（8 worker、22 GiB、192 GiB、30 GiB reserve），
    可以构造出总需求 232 GiB 仍被准入的情况。改法：按 worker 逐个取 `max(used_k, estimate)` 再求和。
11. 在 hash product 时按 Ctrl-C，结果记成 `error/product-mismatch`，batch 认为它已完成，续跑时
    也不会重试（`Support.cpp:52`、`Adapter.cpp:164-165`）。
12. Result 里的 `verified_inputs` 直接抄 Job 中的 sha256，设计文件除 product 外不会重新计算哈希
    （`Adapter.cpp:138-141`）。在 `consflow_jobs` 之后改过的 design.sv 也会照常求解，并带着旧的哈希上报。
13. `prepare --timeout 3600 --memory 192` 覆盖了预算，但 Job 和每个 Result 里仍写着
    `memory_gb=32.0`、`timeout_s=null`（`Batch.cpp:113-116`）。这正好是 PLAN 中 supplement 的流程。
14. `--memory 1e-10` 截断成 0 字节，结果变成不限内存（`Adapter.cpp:135`）。

## 值得做的优化（证明过程中看出来的）

- **Agent.md 第 9 条说的那种嵌套循环**：`Qualification.cpp:311-316` 为每个 premise 扫描整个
  `stat.ownership`；`PropertyTransport.cpp:2466-2482` 为每次到达扫描所有 edge。两处都可以改成对 map 做
  `lower_bound` 前缀查询。
- `job_id` 里包含了 `defaults_applied` 这类只记录来源的字段，所以“默认 32 GiB”和“显式写 `--memory 32`”
  得到不同的 id，明明是同一次求解，却不能复用（`Runtime/FINDINGS.md`）。
- `ProductProof` 和 `Redemption` 共用一个 classifier，就能消除上面第 8 条里的不一致。
- 死代码：`PropertyTransport.cpp:2190` 的 `stages < seen->second` 永远不成立（已证明）；
  `Jobs.cpp:40` 的 `live` 模式永远过不了 schema 检查；`LiveToSafety.cpp:93` 的 `bad` 项不需要。

## 这些证明不覆盖什么

模型是对 C++ 判断逻辑的忠实抽象，并不是对 C++ 源码本身的验证：字符串变成枚举，JSON 变成记录，
SBY、EBMC、Spot、文件系统和 SHA-256 都当作输入（哈希假定不碰撞）。各个 `FINDINGS.md` 都写明了
哪些地方建模得比较粗。这些证明说明的是：**如果**外部工具的行为如假设所述，那么判断逻辑就有上面这些性质，或者就会出上面这些错。
