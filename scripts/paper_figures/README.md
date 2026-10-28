# Paper figures

从已保存的数据一键生成论文图表，不运行 solver，也不修改实验结论。
当前输入固定为 2026-10-27 整理的 snapshot：修正后的 recount、Coral 两批补测、
已经完成的源性质检查，以及原始生成记录。PLENA Top 在这份快照中显示为未运行。

图表统一使用 **Deepest / All depth / Top**：分别是最深可用落点、全部可用落点、
设计顶层。Deepest 无法下沉时保留 top fallback；源结论仍包含 replay。
原始记录的 `local-replay` / `all-depth` / `direct` 标识和数据字段保持不变。

主图和主表将局部反例与顶层已确认的反驳合并到 **Refuted**，表示反例反馈，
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
- `figures/`：8 张实验图及 6 张表格预览，每张都有矢量 PDF 和 PNG。
- `tables/`：6 张汇总表，每张都有 CSV、Markdown、LaTeX。
- `data/`：逐性质比较、两批补测、同预算分层、PLENA 七例、消融等 CSV。
- `data/all_depth_reuse.csv`：补测与 All depth 原任务的对应及复用记录。
- `data/historical_conclusions.csv`：原始轮次计数；主图采用 `data/conclusions.csv` 的当前计数。
- `README.md`：统计口径和限制；`sources.txt`：所读输入的相对路径。

按 Leiqi 2026-10-28 的要求，Ports only / Full 对比图及其汇总表不再进入论文
图表集。原始测量保留在 `data/coverage.csv`、`data/placements.csv`。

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
- Coral 当前 Deepest 包含 replay 和补测，明确标出 5 条复用 Top 的根检查，以及
  3 条实际 backend 补测复用 Top 进行根确认。All depth 也纳入这两批补测：逐项
  检查其 Job 与原 All depth 任务只差预算和派生 ID，8 条决定性结果复用已有的
  源性质检查和顶层确认。其余 21 条仍未决定。原始测量保留，未伪造新的运行或耗时。
- Tiny 的 3 条局部 proved、源结论 unknown 保持原样，不在画图时修正 checker。
- 耗时图只用两边均已确认成立的同一批源性质，保留没有下沉的 top fallback。
  画单次采用的检查时间，不冒充完整流程时间，也不计入旧的 60 秒调度重试。
  原始版本、预算、并发模式、重试时间均在逐条 CSV；主对比不是严格同配置实验。
- 同预算层次图另用同版本、同 60 秒/32 GiB 的成对样本；保留版本分层和家族说明。
- assume 消融仅画版本一致的 first attempt，包含无收益及反方向变化。

修改图形样式：`charts.py`。修改表头/脚注：`export.py`。
`dataset.py` 只从已有 SQLite 和小型生成摘要读取数据；没有写死表里的统计数。
若增加新实验，请先更新正式数据整理结果，再扩展这里明确列出的输入，
不要扫描整个 experiment 自动挑选所谓“最新结果”。
