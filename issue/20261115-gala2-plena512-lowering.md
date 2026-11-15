# gala2：PLENA 512 lowering 的构建兼容性和自检问题

日期：2026-11-15（UTC）

被测源码：[`355d529a43913cdf94ab694050fb1cf438b43a2d`](https://github.com/lichye/Veval/commit/355d529a43913cdf94ab694050fb1cf438b43a2d)，当时远端 `main` 的 HEAD。

## 本次实际改了什么

运行实验前后，`git diff --quiet HEAD --` 均通过。Veval、RTL、性质和测试的受版本控制源码没有修改。本报告是应用户要求提交到 `main` 的文档；正在运行的实验仍固定使用上述源码快照。

本地处理只有以下几项：

| 项目 | 本地处理 | 状态 |
| --- | --- | --- |
| Yosys 插件的 C 库 ABI | 用 glibc 2.35 开发头文件重编相同插件源码，编译命令加 `--sysroot` | 插件加载通过 |
| 自定义构建目录 | 建立忽略目录链接 `build -> build-gcc12`，设置 `VEVAL` | 六项找不到可执行文件的测试恢复通过 |
| 旧 SBY 调用选项 | 仅在本次新生成的任务里省略已删除的 `veval_reuse off` | 新尝试已进入 `source-preparation` |
| 批处理取消 | 保留失败记录，没有改工具或测试源码 | 独立复核仍失败 |

实验是 PLENA `MLEN=VLEN=512` 的完整 lowering bundle：六份原规范合并为 123 条 assertion、9 条 assumption，使用 `veval lower ... -j32`。全部实验共享 `app.slice` 的 **1,000,000,000,000 字节**硬上限，swap 为 0，lowering 不设超时。本次没有启动 512 的性质求解。

## 1. 插件要求 GLIBC_2.38，套件运行库不提供该符号

### 环境和现象

- 主机：gala2，Ubuntu 24.04.2 LTS，glibc 2.39，Linux 6.8.0-149-generic。
- 编译器：GCC/G++ 12.4.0；Release 构建，C++17，Ninja。
- 运行工具：OSS CAD Suite 2025-06-04；Yosys 0.53+81、`c21cd300a`，其启动器使用套件自带的 glibc 2.35。
- Spot：2.15.1。

普通宿主编译成功，但套件里的 Yosys 加载新插件时失败：

```text
ERROR: Can't load module .../consflow_environment.so:
.../oss-cad-suite/lib/libc.so.6: version `GLIBC_2.38' not found
```

重编前对该插件运行 `readelf --dyn-syms --wide`，可以看到：

```text
UND __isoc23_strtol@GLIBC_2.38
```

这次是 **C 库 GLIBC** 的 ABI 不匹配。它与此前较新编译器产生的 **C++ 库 GLIBCXX** 不匹配是不同问题；单纯换成 GCC 12，或只静态链接 libstdc++，不能据此保证这个 GLIBC 符号问题消失。

### 最小复现

在上述宿主和固定套件环境里，正常编译 `355d529`，随后加载插件：

```sh
export PATH="$HOME/.local/oss-cad-suite/bin:$HOME/.local/bin:$PATH"
export CC=/usr/bin/gcc-12
export CXX=/usr/bin/g++-12
cmake -S . -B build-gcc12 -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-gcc12 -j32
yosys -Q -T -m "$PWD/build-gcc12/consflow_environment.so" -p help
```

### 已验证的本地处理

从 Ubuntu `jammy-updates` 的公开包索引取得并核验开发包，再解包到实验目录，未替换主机系统库：

```text
Package: libc6-dev
Version: 2.35-0ubuntu3.18
Bytes: 2100056
SHA256: 4f1ca098ff488496629324ffcd8a5ad2b4dc5763078f3a511a2918fca0119d74
URL: https://archive.ubuntu.com/ubuntu/pool/main/g/glibc/libc6-dev_2.35-0ubuntu3.18_amd64.deb
Index: https://archive.ubuntu.com/ubuntu/dists/jammy-updates/main/binary-amd64/Packages.xz
Index SHA256: 4138c5ce1aee794eee2826a10fad9e414a9456911649ddaba665e91250077911
```

只重编这四个插件：`consflow_environment.so`、`consflow_live2safety.so`、`consflow_observation.so`、`consflow_relations.so`。从 `ninja -t commands TARGET.so` 取得原编译和链接命令，只在每个编译步骤加入 `--sysroot=/path/to/glibc235-headers`，链接参数不变。sysroot 的 Linux UAPI 头文件通过只读链接取自主机；普通 Veval 和 helpers 保持宿主构建。`slang.so` 沿用原先固定版本，未重编。

处理后，四个插件不再引用 `__isoc23_*`/`GLIBC_2.38`，并在同一条 Yosys 命令中全部加载成功。工具源码未加兼容宏或函数替换。完整编译参数和插件 SHA 保存在下面的证据目录中。

后续可将这种宿主/套件组合纳入插件加载检查，或使用仓库 README 已给出的 Ubuntu 22.04 Docker 构建环境。这里没有提交构建系统修复。

## 2. 部分自检仍假设可执行文件在默认 build/ 下

本次使用 `BUILD_DIR=build-gcc12`。第一次完整 CTest 为 63/70 通过，以下六项因为默认 `build/` 路径不存在而失败：

| 测试 | 找不到的程序 |
| --- | --- |
| `parallel_lowering` | `build/veval` |
| `combinational_definition_runtime` | `build/veval` |
| `native_sva_vectors` | `build/consflow_sva_monitor` |
| `native_sva_guards` | `build/consflow_sva_monitor` |
| `array_observation` | `build/veval` |
| `native_backend` | `build/consflow_live_trace` |

在 `build` 不存在的前提下，建立本地链接并设置可执行文件位置：

```sh
ln -s build-gcc12 build
export VEVAL="$PWD/build-gcc12/veval"
ctest --test-dir build-gcc12 --output-on-failure -j16
```

相同完整测试命令重跑后，这六项均通过，整体变成 **69/70**；`lowering_bundle` 和 `parallel_lowering` 均通过。链接和环境变量属于本地构建配置，没有改测试。后续可统一从 CMake 的目标路径或明确的构建目录参数定位程序，避免自定义构建目录时出现这种路径假设。

## 3. scaling kit 仍生成当前 CLI 已删除的 veval_reuse 选项

`benchmark/plena-scaling/scripts/lower_once.sh` 生成的任务含有：

```ini
veval_reuse off
```

而当前 [`ReadSbyTask.cpp`](https://github.com/lichye/Veval/blob/355d529a43913cdf94ab694050fb1cf438b43a2d/src/util/cli/ReadSbyTask.cpp#L83) 不再接受该选项。本次第一次调用直接返回：

```text
veval lower: unknown veval option: veval_reuse
```

这次失败停在任务选项校验，尚未进入 `source-preparation` 或 `transport`，不能作为 512 的 lowering 性能结果。调用和失败记录已保留并推到结果分支。

本地第二次尝试选择新输出目录，仅从新生成的 `.sby` 中省略这一行，保留 `mode prove`、`depth 20`、`veval_ladder 5 10 20`、输入文件和 top。六份性质仍由原版 `merge_specs.awk` 合并；两次尝试的 `merged.sv` **逐字节相同**：

```text
SHA256: a2e88f52d6a3f331bd65700b73b18490ab6bfa1a79c98f6a8bb0e715e321bff9
```

原 kit 脚本没有修改。第二次调用已进入实际 `source-preparation`。当前源码已移除旧的 source proof reuse；这里省略的是已退役的调用选项，没有改变性质、假设、RTL、深度或 placement。后续应让 kit 生成的任务与当前 CLI 选项同步。

## 4. 批处理取消测试失败，独立复核仍复现

修正环境后的完整 CTest 为 **69 项通过、1 项失败**。失败的是 `native_runtime` 内的 [`native_batch_cancel_check.py:29`](https://github.com/lichye/Veval/blob/355d529a43913cdf94ab694050fb1cf438b43a2d/test/tools/native_batch_cancel_check.py#L29)：

```python
process.send_signal(signal.SIGTERM)
assert process.wait(timeout=10) == 130
```

实际触发该断言。外层测试脚本退出码为 1；现有断言日志没有直接打印被测子进程的返回码，所以这里不把它写成已测出的具体数值。取消日志为：

```text
local discharge_unit.p_done_needs_gnt @ discharge_unit.u_dut.u_rcv
record reading interrupted
Raw engine answers; local refutations are not source conclusions.
local  failed   1
local  pending  3
```

完整重跑仍失败，随后独立运行同一个原版测试也复现，不能仅归因于完整 CTest 的并行调度。本机隔离产物为：

```text
/home/leiqi/Veval-lower512-20261115/experiment/cancel-isolated-20261115/
```

复现可先运行原版 `test/tools/native_runtime_check.sh BUILD` 生成其真实小型 campaign，再用一个不存在且位于项目 `experiment/` 下的输出目录运行：

```sh
python3 test/tools/native_batch_cancel_check.py \
  --build "$PWD/build-gcc12" \
  --campaign /path/to/native-runtime-test-PID/batch/campaign \
  --out "$PWD/experiment/batch-cancel-repro-new"
```

这是仍未修复的取消处理问题，不是上述 ABI 或目录配置问题。可从 `src/check/run/RunBatch.cpp` 的取消、Result 读取异常和失败分类路径继续排查；本报告不将推测当成已验证根因，也不提交修复。512 的 `veval lower` 不执行该批处理检查调度器。本轮继续生成 bundle，同时明确保留这项自检失败，没有把 69/70 写成全部通过。

## 实验和证据位置

新网表已生成：2,382,027,951 bytes、81,459,809 行、167,750 个模块定义；SHA256 为 `8e95741b64d671179f88c86c5a7777f5343d8e2e140a13340e86299d3e140f75`。网表阶段完整耗时约 1634.7 秒，cgroup 峰值约 76.6 GiB；这些是网表生成开销，不能当作 lowering 的最终结果。

- [已上传的首次调用和构建证据](https://github.com/lichye/Veval/tree/f57d4d39de5bfe4ca279def85d34f669e40a6a32/benchmark/plena-scaling/latest-lowering-gala2/size512-355d529-20261115)：包括插件 sysroot 版本、编译命令、输入身份、69/70 自检记录和旧选项报错。
- 服务器本轮目录：`/home/leiqi/plena-experiment/lowering512-355d529-20261115-r2/`。
- 工作目录：`/var/tmp/plena-lower512-355d529-20261115-leiqi/work/size512/`。
- 第二次调用的输出目录：`lowered-r2/`；控制器 `status.json` 和资源回执持续更新。报告编写时还在运行，尚无最终 lowering 时间或内存结论。
- 完成后的完整测量仍由自动汇总写到 `plena-scaling-results`，与输入校验失败的首次尝试分开保存。

本次主分支提交只增加本报告。没有改动被测工具、RTL、性质或测试源码，也没有改动仍在运行的测量进程。
