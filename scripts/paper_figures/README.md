# Paper figures

2026-10-29：单 Job 采用 HWMCC 资源设置：3600 秒、120 GB
（120,000,000,000 bytes）、16 个物理核；机器的并发数和总内存池另配。
按用户裁定复用已有实测，绘图时检查记录中的耗时和内存，不因原预算不同
而重跑。历史 CPU 分配、并发和内存测量口径保持原样；这不是一批重新在
相同竞赛机器上测得的数据。执行入口见 `scripts/experiments/README-hwmcc.md`，
完整协议见 `docs/spec/SPEC-evaluation-isca.md`。

从已保存的数据一键生成论文图表，不运行 solver，也不修改实验结论。
基础输入是 2026-10-27 整理的 snapshot：修正后的 recount、Coral 两批补测、
已经完成的源性质检查，以及原始生成记录。PLENA 结果表另接入显式发布的重测快照，
更新日期与进度写在表下注释；尚在运行或排队的 Top 检查列为 Pending。

更新 PLENA 结果表（只核对保存结果，不启动 solver）：

```bash
bash scripts/experiments/refresh_plena_tables.sh
experiment/plot-env/bin/python scripts/plot_evaluation.py
```

更新采用一致的 SQLite 快照。原生检查器先核对源性质，再发布
`experiment/plena-refresh-20261028/paper-current.txt` 指向的结果。
Deepest 只替换其原有检查/replay 位置的相同 Job；不加入其他新 All depth 落点。
All depth 的证明输入严格不含 Top，Top 反例只用于单独确认同一源性质。
Top 已全部完成；最终更新同时覆盖数量、确认、耗时曲线和七例深度图。
`data/plena_confirmation_gaps.csv` 明确记录检查器尚未确认的 Top 反例，
不把求解器给出的反例直接冒充原始源性质已确认的违背。

层次对比使用 **Deepest / All depth / Top**：分别是最深可用落点、所测各深度落点、
设计顶层。这里 Deepest 和 All depth 的落点均严格在顶层以下，All depth 不含 Top。
Table 1 之后，只比较可以生成完整局部检查的性质：Tiny 17、Coral 259、PLENA 106。
Top 也只检查同一批性质，Deepest 不再计入 top fallback。时间图和消融采用明确注明
的子集；源结论仍包含可用的 replay，顶层反例确认在单独的图中说明。
原始记录的 `local-replay` / `all-depth` / `direct` 标识和数据字段保持不变。
首次反例时间图单独比较 **ConsFlow / Top**，展示工具首次反例反馈的速度。

按 **每次检查 1 小时／120 GB** 阈值重新整理：已经得到的 proof 或反例只要
记录中的实际消耗未超限，就保留结论和实测耗时。历史最大单进程 RSS 不改称
整个任务的峰值；有完整共享池峰值时，另列它给出的单任务内存上界。缺测和
提前结束的 unknown 单列，不冒充完整一小时后的结果，也不自动加入重跑队列。
assume 消融图继续注明采用首次 60 秒检查。

第一张表是 **Property propagation**：源性质数、成功下放的不同源性质数及比例、
生成的局部性质副本数、仅留在顶层的源性质数。副本按（源性质，模块实例）去重，
只数顶层以下的完整 assertion，不混入 assume 或顶层原件。这是生成数量，
不表示这些性质已经证明。表格放在 PDF 和网页预览最前面。

验证结果图和对应表将局部反例与顶层已确认的反驳合并到 **Refuted**，表示反例反馈，
不表示这些都是整设计已确认的 bug。`09_refutation_confirmation` 和对应表格
另列 Top confirmed / Top unresolved。未确认的反例留待后续调查；本轮没有测量
人工调查时间。该合并不更改已经成立的性质、unknown 或底层保存的判定。

仓库根目录直接执行（本机环境已安装）：

```bash
experiment/plot-env/bin/python scripts/plot_evaluation.py
```

换机器时的一次性安装（Python >= 3.9）：

```bash
python3 -m venv experiment/plot-env
experiment/plot-env/bin/python -m pip install -r scripts/paper_figures/requirements.txt
```

默认输出 `docs/evaluation/`（按 Leiqi 2026-10-28 的要求迁入 docs）：

- `index.html`：浏览全部图表。
- `evaluation.pdf`：合并的图表 PDF。
- `figures/`：7 张实验图及 3 张表格预览，每张都有矢量 PDF 和 PNG。
- `tables/`：5 张汇总表，每张都有 CSV、Markdown、LaTeX；资源复用表仅供核对，不加入论文图集。
- `tables/resource_reuse.*`：各臂记录的复用、未判定与缺测数量，计数单位是检查而非源性质。
- `data/resource_measurements.csv`：逐检查实际成本、原预算、内存口径和资源分类。
- `data/resource_followup.csv`：仍被未判定源性质引用的短预算或缺测记录；不是自动重跑清单。
- `experiment/paper-resources/results.sqlite`（仓库根目录下）：同一份资源重统计，原实验数据库只读。
- `tables/propagation.*`：Table 1，性质下放数量；数值数据另存 `data/propagation.csv`。
- `data/`：逐性质比较、两批补测、同预算分层、PLENA 七例、消融等 CSV。
- `data/all_depth_reuse.csv`：补测与 All depth 原任务的对应及复用记录。
- `data/historical_conclusions.csv`：原始轮次计数；主图采用 `data/conclusions.csv` 的当前计数。
- `data/proof_distribution.csv`：三条时间曲线的共同性质集合与各性质的检查时间总和。
- `data/all_depth_timing_components.csv`：All depth 每个落点的采用时间与原始 Result 引用。
- `figures/10_first_refutation_time.*`：ConsFlow / Top 每条性质首次得到反例的时间分布。
- `data/first_refutation_distribution.csv`：首次反例图的逐性质时间；
  `data/refutation_timing.csv` 给出中位数和总和。
- `data/first_refutation_components.csv`：ConsFlow 所用的检查顺序、首次反例之前
  纳入的检查、被排除的早期重试和补测复用。
- `data/paper_cohort.csv`：后续图表采用的 382 条可以局部检查的源性质。
- `data/all_depth_scope.csv`：删除顶层检查和顶层 proof 依赖后的 All depth 统计依据。
- `README.md`：统计口径和限制；`sources.txt`：所读输入的相对路径。

按 Leiqi 2026-10-28 的要求，Ports only / Full 对比图及其汇总表不再进入论文
图表集。原始测量保留在 `data/coverage.csv`、`data/placements.csv`。
Coral 同预算层次对比图也不再进入图集；对应表格保留在 `tables/` 供查阅，
不再生成 PDF/PNG 预览。逐条数据保留在 `data/depth_pairs.csv`。
Coral 补跑图以及共同 proof 耗时、assume 消融、Coral 补跑三张汇总表也已移除；
重新生成时会清掉这些指定的旧图表文件。逐条数据继续保留，补跑结果已在总结果中。
proof 时间分布图紧跟总览，首次反例时间图紧随其后。PLENA 深层反例／中间层证明
图放在最后一张实验图，位于性能和反例确认结果之后，用来讨论检查位置的选择。
它说明最深的落点不总是最合适：局部 assume 没有完整描述上层环境时，隔离检查
可能允许真实上层环境不会产生的行为。七例的中间层证明排除了更深层的反例；
目前没有逐例确定具体缺失了哪条 assume，也不把原因归到某一条传播规则。

自定义输出和 PNG 清晰度：

```bash
experiment/plot-env/bin/python scripts/plot_evaluation.py \
  --out docs/evaluation-draft --dpi 240
```

搬移完整实验目录后可用 `--experiment-root /path/to/experiment`。
`sources.txt` 列出了所需的原始/汇总文件，无需搬移 solver scratch、VCD 或 trace。
All depth 补测复用会读取对应的轻量 Job/Result 和已有源性质检查记录，核对同一任务
及顶层确认；不读取网表、波形或 solver scratch，也不重新运行求解器。
图表默认输出到 `docs/evaluation/`；自定义输出可放在 `docs/` 或指定 experiment
根目录的子目录。原始实验数据、Python 环境和字体缓存仍在 experiment 下。
这些输出可直接覆盖重建；此命令不清理任何原始实验材料。

统计口径：

- 源性质成立/反驳与局部引擎 verdict 分开；`bounded-clean` 不是 proof。
- Coral 当前局部结果纳入 16 条实际顶层以下补测：3 条 backend 反例使用已有 Top
  结果单独确认，另 13 条仍未决定。5 条复用 Top 的根检查及其余 8 条根层补测
  不属于可局部检查集合。All depth 仅复用匹配原任务的局部补测；没有新运行。
- All depth 必须同时排除顶层 proof 的间接作用：按保存的 proof 依赖图移除顶层
  节点及无法独立成立的消费者。Tiny 3 条依赖根层前提 proof 的源结论因此变为
  unknown，与 Deepest 一致；原始局部 proved 和保存的引擎记录不改。
- 散点耗时图和 proof 分布图只用三种方法都已确认成立的同一批、可局部检查的性质。
  All depth 对每条性质，把所有实际顶层以下检查的耗时相加，每个落点采用最终
  一轮检查时间；不选最快的位置，也不在找到 proof 后停止计数。顶层时间不计入。
  未判定的落点同样计时。三条曲线共同包含 Tiny 11、Coral 223、PLENA 17 条
  性质，这批性质的最终落点检查恰好均为 proved。Deepest / Top 仍各取单次检查。
  旧 60 秒调度重试单列，不加到主图；生成、qualification、replay 不在此时间轴。
  累加的是各检查耗时，不冒充并发墙钟延迟或完整流程时间。
  原始版本、预算、并发模式、重试时间均在逐条 CSV；主对比不是严格同配置实验。
- 首次反例时间图比较 **ConsFlow / Top**，采用双方都已反驳的同一批性质
  （Tiny 2、Coral 21、PLENA 80）。ConsFlow 计首次局部反例的检查时间，不加生成或
  replay/顶层确认。统一采用已保存的 All depth 检查序列，按检查起始时间排序，
  累计到首次反例为止；这批性质恰好全部在第一个、也是最深的落点得到反例。
  不是在 Deepest / All depth 两次运行中择快，也不把后续所有检查时间相加。
  每个落点仍采用最终一轮；旧 60/600 秒资源不足的尝试单列、不加进主图。
  三条 Coral backend 补测复用于 All depth，不是独立重复测量。Coral 另外两条
  顶层未确认的局部反例不进入这个共同反驳子集。PLENA 保留原 All depth 落点顺序，
  用重测后的采用时间替换对应旧检查成本；80 条均在首个位置出现反例。
  PLENA 的另外 7 条源证明由中间层排除深层反例得到，不加入单次最深层 proof 的时间子集。
  七例深度图中的浅层格子也采用最终重测结果，不再显示已被替换的旧 Unknown。
- 同预算层次数据采用同版本、同 60 秒/32 GiB 的成对样本；保留在支持材料中。
- assume 消融改用 with/without assumptions 两条柱：同一性质、同一模块、同一运行
  版本的首次 60 秒局部检查，三个子集分别是 15/45/85 条。Tiny/PLENA 不变；Coral 去掉 assume 后多一条 proved 和
  一条 bounded-clean。本样本未体现 assume 提升证明数量，不外推为 assume 普遍无用。

修改图形样式：`charts.py`。修改表头/脚注：`export.py`。
`dataset.py` 只从已有 SQLite 和小型生成摘要读取数据；没有写死表里的统计数。
若增加新实验，请先更新正式数据整理结果，再扩展这里明确列出的输入，
不要扫描整个 experiment 自动挑选所谓“最新结果”。
