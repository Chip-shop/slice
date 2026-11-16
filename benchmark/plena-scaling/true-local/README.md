# 只读模块子树的局部检查与门数统计

## 2026-11-16 gala 任务 4（Leiqi）：Coral 基准 RvvCore 的门数

用规模统计（Figure 1(a)）的同一套流程量 `RvvCore` 和 `rvv_backend`，论文 5.1 要用。任务书和源文件校验清单在 `benchmark/ai-hardware-sizing/TASK-rvvcore-20261116.md` 和 `benchmark/ai-hardware-sizing/rvvcore-sources.sha256`。希望 2026-11-16 22:00 UTC 前交付到 `plena-scaling-results` 分支。

## 2026-11-14 gala 任务 3（Leiqi）：只读子树的局部检查，N = 8 到 512

**为什么：** 论文 Figure 1(b)(c) 比较同一条性质 `m_mm__read_orientation` 在 baseline（整芯片）和 SpecLadder（只检查 `data_flow_control$plena.data_flow_init`）下的时间和内存。现在 SpecLadder 那条线读的是整个网表，所以内存随 N 上涨（512 时 238.7 GiB）。改成只读这棵子树以后，craftm 上 N=8 到 128 都是约 1.2–2.1 s、65–70 MiB，不随 N 变。gala 上的 baseline 已经跑到 512（127,315.6 s，805.3 GiB）。现在缺 gala 上的只读子树检查，尤其是 256 和 512（这两个规模的网表只在 gala 上）。两条线最好来自同一台机器，所以请在 gala 上把能跑的规模都跑一遍。

**只跑子树检查，不数门。** 不要用 `run_all.sh`：它在检查之后还会数各规模整芯片的门，512 很重，这次不要。只用 `run_checks.py`：

```sh
for t in 1 2 3; do
  python3 benchmark/plena-scaling/true-local/run_checks.py \
    --netlist-root "$BUNDLE/work" \
    --requests "$REQUESTS" \
    --consflow-sby "$CONSFLOW_BUILD_DIR/consflow_sby" \
    --out "$BUNDLE/work/true-local-gala/checks-20261114/trial-$t" \
    --sizes 8 16 32 64 128 256 512
done
```

- `REQUESTS` 用原始 request，不要重写 request 或 `local_spec.sv`。`manual-local-gala2` 里只有 128、256、512 的 request；8 到 64 的原始 request 在 `bundle-results-gala2` 的局部证明目录里，用 `{size}` 文件名模式指过去。如果 8 到 64 找不到唯一的原始 request，就先只跑 `--sizes 128 256 512`（128 正好和 craftm 对照），并在报告里写清楚。
- 每个规模跑三次（上面的三个 trial 目录），报三次的值和中位数，和 craftm 的做法一样。
- 网表用 `$BUNDLE/work/sizeN/netlist/design.v`。如果某个规模的网表已经删了，用当初生成网表的同一套脚本重新生成，记下 commit，不改 RTL。
- 资源：一次只跑一个，nice 10；子树检查只用几十 MiB，可以和正在跑的 RedMulE、DnnWeaver 同时跑，但不要动它们。遵守共享的 1 TB 内存上限。
- 不做 lowering，不跑 baseline，不改工具和 RTL，不碰论文。

**交付：** 提交到 `plena-scaling-results` 分支的 `benchmark/plena-scaling/true-local-gala/checks-20261114/`，然后 push：

1. `results.csv`：每次检查一行，再每个规模一行中位数。列至少有 size、trial、verdict、check_wall_s（含读子树和建模）、peak_cgroup_gib（整个进程树的 cgroup memory.peak）、solver 时间、module_count、module_lines、extraction_wall_s、extraction_maxrss（提取单独一列，不混进检查时间）。
2. `REPORT.txt`：开头一张表，每个规模一行：只读子树的时间和内存（中位数），以及同一规模 baseline 的时间和内存，方便对照。
3. 每次检查的 request 差异、规范 SHA256、SBY 日志和资源回执；不要提交大网表。

## 2026-11-12 gala 任务（Leiqi）：只做 N=64 整芯片门数

这次只要 **N=64（MLEN=VLEN=64，PLENA RTL 的默认配置）整个芯片的门数**，用于论文 Table 1。本目录下面描述的七个规模的子树检查和其他门数统计**这次不跑**，等另行通知。

在仓库根目录执行（`$BUNDLE` 是 gala 上 plena-scaling 实验的根目录，`work/size64/netlist/design.v` 已在那里）：

```sh
python3 benchmark/plena-scaling/true-local/run_gates.py \
  --netlist-root "$BUNDLE/work" --out "$BUNDLE/work/true-local-gala" --sizes 64 \
  --yosys "$OSS_CAD_SUITE/bin/yosys" \
  --relations-plugin "$CONSFLOW_BUILD_DIR/consflow_relations.so"
```

`run_gates.py` 对每个规模会先数 `data_flow_init` 子树（几秒），再数整个芯片。本机 N=8 整芯片：360 s，峰值 13.7 GiB；N=64 网表约 970 万行，估计要几十 GiB。

完成后把 `$BUNDLE/work/true-local-gala/results.csv` 和 `size64/gates-*/` 里的 `stat.json`、`result.json`（不要日志以外的大文件）提交到 `plena-scaling-results` 分支的 `benchmark/plena-scaling/true-local-gala/`，然后 push。需要的数是 `size=64, object=full_chip` 那一行的 AND、NOT、flipflop_bits、memory_bits 和 residual_cells。

本机已有的对照（`docs/tasks/RESULTS-gates-20261112.md`）：Coral RvvCore 5,428,254 AND；PLENA N=8 整芯片 4,676,861 AND。

## 2026-11-12 gala 任务 2（Leiqi）：求解器拿到的查询有多大

问题：每次检查交给 Boolector 的 SAT/SMT 查询有多大？要 baseline（整个芯片）和 SpecLadder 局部检查两组，各个规模都要。

**不跑新的求解器。** 只从 gala 上已有的检查目录里读：
- baseline：`baseline-direct-results.csv` 对应的 8、16、32、64、128、256 的检查目录（512 在 Yosys 展平时内存耗尽，没有模型，记 "no model"）。
- 局部检查：`bundle-results-gala2` 里 8 到 128 的局部证明，和 `manual-local-gala2` 里 128、256、512 的局部证明。

每个检查目录记录：
1. SMT2 模型文件（SBY 工作目录下 `model/design_smt2.smt2`）的字节数和行数；
2. `model/design_prep.log` 最后一次 `stat` 里的单元数（Number of cells）和触发器位数（各种 dff/ff 的位宽之和）；
3. 如果引擎日志里有 smtbmc 打印的变量或断言数量，也一并记下；
4. 文件已经被清理的，记 "missing"，不要为补数去重跑。

输出：`plena-scaling-results` 分支的 `benchmark/plena-scaling/true-local-gala/query-size.csv`，列为 `size,side,smt2_bytes,smt2_lines,cells,ff_bits,source_dir,note`，`side` 取 `baseline` 或 `local`。完成后 push。


用于 Figure 1 的 `m_mm__read_orientation`。规模为 8、16、32、64、128、256、512。
脚本只复用网表和 manual-local-gala2 的原 request、原 `local_spec.sv`；不做
lowering，不编译/替换工具，不启动 baseline PDR，不推送仓库。

## gala 上运行

先按 `manual-local-gala2/README.md` 设置同一套工具环境。指定原始 request 的
文件名模式（用 `{size}` 表示规模），不要重新写 request 或规范。网表目录
`NETLIST_ROOT` 下应有 `size8/netlist/design.v` 等七份文件。

若原目录位于 `$BUNDLE/work/manual-local-gala2` 或 `$BUNDLE/manual-local-gala2`，
在仓库根目录执行一条命令：

```sh
bash benchmark/plena-scaling/true-local/run_all.sh "$BUNDLE"
```

脚本从原 request 的 `design_files` 识别 size，要求每个规模只有一份匹配的
原始 request；找不到或有歧义就退出，不自动生成替代规范。默认网表是
`$BUNDLE/work/sizeN/netlist/design.v`，输出到 `$BUNDLE/work/true-local-gala`。
其他目录布局使用显式参数：

```sh
bash benchmark/plena-scaling/true-local/run_all.sh "$NETLIST_ROOT" "$REQUESTS" "$CONSFLOW_BUILD_DIR/consflow_sby" "$OUTPUT_DIR" "$OSS_CAD_SUITE/bin/yosys"
```

`REQUESTS` 是 manual-local-gala2 原目录，或者原 request 的实际路径模式，例如
`/原实验目录/size{size}/request.json`；`OUTPUT_DIR` 必须是新的可写目录，不能
指向原实验。原始 request 和 `local_spec.sv` 不随本目录复制或改写。

先完成七个子树检查，再逐规模数子树和整个芯片的门。一次只跑一个，nice 10，
可用内存低于 40 GiB 时等待。`flock` 防止同一输出目录重复启动。没有另外加
超时或内存限制；check 的参数全部沿用原 request。所有结果和日志留在输出目录。

数门不放宽栈限制。PLENA 整芯片有已知 mux-function/反馈问题，原生 proc 在
proc_dlatch 中 SIGSEGV；放宽栈会导致异常内存增长，因此不这样重试。
整芯片改用冻结 `consflow_relations.so` 的 `consflow_proc; opt_expr`，其余
pass 不变；它只保护完整的组合 mux 函数，真实 latch/FF 仍交由原生 pass 处理，
不加状态或假设。data_flow 子树仍用原生 proc。CSV 的 process_lowering 和
result.json 明确区分两条流程，插件 SHA256 也单列。本机在 data_flow_init 上
对照过四项计数完全一致。插件默认取 consflow_sby 所在目录，可用第六参数覆盖。
禁用数门子进程 core dump，避免产生大二进制文件。

也可单独执行 `run_checks.py` 或 `run_gates.py`，均支持 `--sizes 8 128` 之类的
规模子集。已有成功结果会跳过；遇到未完成的检查目录会报错，不覆盖原数据。

## 检查与输出

- `extract_subtree.py SOURCE 'data_flow_control$plena.data_flow_init' OUTPUT`：
  流式索引整份生成网表，再原样复制目标模块及全部传递子模块；不把整芯片文本
  放进内存。对应 Claude 的提取语法。每个规模记录是否仍为 3 个模块、5359 行。
  行数变化和模块数变化都会打印 NOTICE、保存在 JSON/CSV，不静默忽略。
- `run_checks.py` 调用 `consflow_sby cell --request request.json`。唯一语义输入
  变化是 `design_files` 换成子树；`work_dir` 仅改为新的输出目录。其他字段、
  同一份原 `local_spec.sv` 和工具环境均不变，保存 request 差异和规范 SHA256。
  沿用 backend 的 flatten 设置；不使用手写的另一套 wrapper/SBY 试点替代原调用。
- `run_gates.py`：`read_verilog -sv; hierarchy -top TOP; proc; opt_clean;
  memory_collect; aigmap; opt_clean; stat -json -top TOP`，不展平。AND/NOT
  用 hierarchy 的实例数相加。触发器用各种 dff/ff 的 WIDTH，存储用 `$mem`
  的 WIDTH × SIZE，递归按实例加权；位宽和容量通过最终 opt_clean 后的状态单元导出。
  加权后的单元数量与最终 stat 交叉核对。
- `results.csv`：`size,object,AND,NOT,flipflop_bits,memory_bits,check_s,peak_gb`
  为主要列；另有 gate 时间/内存、提取时间、模块数、行数、行数变化、残留单元。
  `object` 为 `data_flow_init` 或 `full_chip`。本任务不重跑整芯片检查，所以
  full_chip 的 check_s/peak_gb 留空，门数统计资源记在 gate_s/gate_peak_gb。
- check_s/peak_gb 来自 `/usr/bin/time` 包围的完整 `consflow_sby cell` 调用，
  包含读子树及求解；峰值为后代单进程最大 RSS，单位 GiB，不是进程树 RSS 之和。
  提取与数门是准备步骤，不计入 check_s，另列 extraction_s/gate_s。
- `sizeN/subtree/design.v.json` 保存模块名单、行数、源网表/子树 SHA256、
  源文件大小与 mtime、提取时间。`check/` 保留原/新 request、差异、cell.json、
  引擎日志和资源。`gates-*/` 保留 count.ys、状态单元、stat.json 和 Yosys 日志。

AND/NOT 只指该流程实际转换出的二输入与门和非门。`aigmap` 不转换的算术、
选择或黑盒单元在 residual_cells 中单列，不能把两项之和称为完整的标准单元
等价面积。proc 展开的数组计入触发器；保留的 `$mem` 单列存储位；黑盒 RAM 的
内部容量不会凭空补进 `$mem` 位数。

本机只完成 A 的指定统计；gala 的七规模检查和统计只准备，没有在本机启动。
本目录只提交脚本、测试和说明，不提交网表、日志、二进制或大文件。

## 轻量验证

`python3 benchmark/plena-scaling/true-local/test_tools.py` 只测试流式提取与
实例加权统计，不启动求解器。实际 Yosys 流程通过本机 A 的指定对象验证。
