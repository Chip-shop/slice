# gala 任务（2026-11-16，Leiqi）：用规模统计的同一套流程量 Coral 基准的 RvvCore

## 为什么

论文 5.1 给出验证基准的规模。PLENA 的门数已经用 Figure 1(a) 的量法（gala2 规模统计：映射成 AIG 之后的二输入 AND 节点数）；Coral 的 `RvvCore` 还是旧的粗估（对字级单元的估算，5.43 million gates、30,263 flip-flop bits）。两种口径差得不小：PLENA 8×8 上旧估算是 4.68 M，规模统计是 2.69 M。需要用同一套流程量一次 `RvvCore`。

上次规模统计里的 Coral 样本是整个 `VmeCoreMiniAxi`（METHODS.txt 里写明不是 RvvCore），所以不能直接用。

## 量什么

1. `RvvCore`：验证基准用的设计（RVV 整数子集，`VLEN_128`，不含浮点单元）。这是主要的。
2. `rvv_backend`：`RvvCore` 的子模块 `backend`。顺带量；如果单独做顶层有困难，只交第 1 项并说明原因。

## 源码

- 上游公开仓库 `https://github.com/google-coral/coralnpu`，commit `7b4acab5c574859e715af07923e2cab7565d4270`（2026-04-23），只需要 `hdl/verilog/rvv` 子树。
- 打一个补丁：本分支的 `benchmark/coral-npu/rtl/0001-rvv_backend_mul_unit.patch`（在 checkout 根目录 `patch -p1`）。
- 文件清单、宏、包含目录照本分支的 `benchmark/coral-npu/rtl/netlist.sh`：
  - `hdl/verilog/rvv/design` 和 `hdl/verilog/rvv/common` 下的 `*.sv`，去掉 `*_tb.sv`、`openFifo*`、`fifo_flopped*`、`*fma*`、`*fdiv*`、`*freduction*`、`*sqrt7*`；
  - 宏只有 `VLEN_128`（不定义 `ZVE32F_ON`）；
  - 包含目录 `hdl/verilog/rvv/inc`；
  - 顶层 `RvvCore`。
- **先核对再量**：同目录的 `rvvcore-sources.sha256` 是 craftm 上实际使用的文件（打补丁之后，共 70 个：61 个 `.sv` 和 9 个 `.svh`）的 SHA256，路径相对 checkout 根目录。在 checkout 根目录执行 `sha256sum -c rvvcore-sources.sha256`。有任何一个不同就停下回报，不要自己换版本或改文件。

## 流程

和 `plena-scaling-results` 分支 `benchmark/ai-hardware-sizing/gala2-20261114-171926/METHODS.txt` 完全相同，直接复用 `coral-vme-core-fbc6d2d` 那次运行的 `driver.py` 和 `measure.ys`，只换源文件清单、宏和顶层：

```
read_slang（同样的前端和选项）
hierarchy -check; proc; flatten; hierarchy -check
synth -noabc -nofsm -noshare -run coarse:coarse
techmap; opt -fast; aigmap; opt_clean; hierarchy -check
stat -json; check
```

- 工具版本、前端和内存策略不变（推断出的存储器保持为 memory cell，不展开成触发器）。
- 不改 RTL，不做任何针对性质的裁剪，不跑求解器。
- 另外请数一下 `flatten` 之前层次结构里的模块实例总数，并写明数法（是否含根）。论文现在写 `RvvCore` 有 1,479 个模块实例，用来对照；对不上不影响交付，如实写。

## 交付

提交到 `plena-scaling-results` 分支的 `benchmark/ai-hardware-sizing/<新的快照目录>/`，格式和以前一样，然后 push：

- `sizes.csv` 新增行：`design` 填 `Coral NPU RvvCore`（和 `Coral NPU rvv_backend`），`run` 名带上游 commit，`boundary` 和 `config` 照实写；
- 每次运行的 evidence 目录（`command.json`、`measure.ys`、`sources.f`、`stat.json`、`result.json`、`resources.json`、日志）；
- 更新 `LATEST.txt`。

完成后回报一行：两个顶层各自的 `and2`、`inverters`、`flipflop_bits`、`latch_bits`、`memory_bits`、模块实例数，以及结构检查是否通过。

## 资源和时间

- 设计比上次的整个 Coral NPU（10.2 M AND）小，预计很快。遵守 gala 上现有的共享内存上限和排队规则，不要打断别的任务。
- 论文 2026-11-17 12:00 UTC 截稿。请在 **2026-11-16 22:00 UTC 前**交付；做不到就先回报卡在哪里。
- 只做上面这些：不碰论文，不改其他分支，不动已有的结果。
