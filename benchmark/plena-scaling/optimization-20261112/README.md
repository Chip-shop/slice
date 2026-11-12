# gala2 上的 Veval 内存与速度优化

本次从 `6c6fbfa` 开始，在独立分支 `veval-opt-gala2-20261112`
上修改 Veval。原来的实验 checkout、RTL、性质、工具安装和论文实验结果保持原样。

这里测的是 **`veval transport` 生成阶段**，使用原有 lowering bundle
中的两份输入和全部 126 个 monitor。时间不包括 `consflow_jobs`、网表生成或
local proof，也不是论文中称为 baseline 的 Top 验证时间。

## 改动

- 前端读取表达式时保留共享节点，只在需要修改时复制；单个顶层模块完成递归
  typecheck 后，在 synthesis 前释放解析树和 `module_source` 模板。
  保留端口、参数、性质、类型和展开后的设计；普通 EBMC 路径不启用提前释放。
- 空 monitor 共享只读初始值；性质传递时及时合并重复拒绝记录，保持原来的
  路径选择、稳定排序、统计分母和输出。
- 直接建立正向依赖图，用有序去重数组保存邻居；不再同时保留反向树形容器。
  表达式依赖按 DAG 遍历，小型完整结果使用有固定容量的缓存。
- 黑盒识别发现当前公共作用域及其祖先都已知有实现时，结束当前扫描。
  仍要求两个不同名字属于同一最终作用域，不能把父模块的连线当成子模块的实现。
- 时钟声明先找关键词位置，再应用原有正则；跨时钟路径搜索用哈希表保存已访问
  状态，遍历顺序和证据路径仍由原有 frontier 和有序邻居决定。
- 端口表达式只缓存“过滤实例内部信号后没有结果”的共享子图，避免反复展开
  空分支；外部信号的出现顺序和重复次数保持原样。
- 增加可选的 `VEVAL_USE_JEMALLOC` 构建选项。本次优化版启用它，默认构建关闭。
  只给 Veval 链接 jemalloc，不改外部 Yosys、SBY 或求解器。

## 已完成的小规模对照

下面是同一轮连续运行的 `release-*` 对照，优化版为 `4298e38`（R17）。
执行顺序为旧 8、新 8、新 32、旧 32，没有并行运行这四项。

| 规模 | 旧版耗时（秒） | 优化后耗时（秒） | 旧版峰值 RSS（GiB） | 优化后峰值 RSS（GiB） |
|---|---:|---:|---:|---:|
| 8 | 136.98 | 77.71 | 8.166 | 4.931 |
| 32 | 370.02 | 226.23 | 27.446 | 15.828 |

最新 `1986621`（R18）增加端口空分支缓存：单次 8 为 58.46 秒、4.909 GiB，
32 为 208.62 秒、15.847 GiB。这两个运行与上表不属于同一轮顺序对照，
不混用它们计算加速比。两个版本的 8、32 完整输出均与旧版一致。
128 的 R18 运行已完整结束：1147.05 秒（19.12 分钟），峰值 RSS 64.615 GiB。
历史旧版同输入 transport 为 3158.38 秒（52.64 分钟），也是这台机器，
但不是相邻轮次的对照，历史旧命令也没有开启 generation profile。
旧记录只有 cgroup 峰值 171.314 GiB，没有相同口径的
RSS，因此不能把 171.314 和 64.615 直接算成内存下降比例。
新 128 的 cgroup 峰值采样为 115.567 GiB，包含文件缓存；采样方法和局限在
`cgroup-peaks.json`。128 的 1443 个生成文件和 22 张可比业务表均与旧 bundle 一致。
256 的 R18 运行在 4590 秒后因 SIGSEGV 退出，峰值 RSS 138.681 GiB，
最终 cgroup 峰值 244.648 GiB。四份 JSON、24 张表和 2852 个生成文件都与
同样失败的旧 256 运行一致，但最后只有 `logs.export end`，没有
`generation end`，所以仍记为失败，不能算完整 lowering 成功。
GNU time 在信号退出后也打印了 `Exit status: 0`；汇总脚本以 signal 11 为准，
记录退出码 139。旧 256 的失败详情和时间口径见 `provenance.json`。

## 多线程试验

`76b2cd8`（R20）增加 `transport --generation-threads N`，默认 1。
它只并行构建依赖图，前端展开、性质 transport 和导出仍顺序执行。
线程数受硬件线程数和任务块数限制；线程只读共享 IR，各自保存缓存和依赖图，
合并后仍使用排序去重的邻居列表。线程中不复制引用计数非原子的表达式，
不创建 interned 名字，也不写共享计时器；调用方必须保证期间没有其他 IR 修改。

同一二进制连续运行的顺序是 1 线程 8、8 线程 8、8 线程 32、1 线程 32。
共享服务器上仍有其他任务，以下均为单次数据。

| 规模 | 线程 | 组合依赖图（秒） | 整轮（秒） | 峰值 RSS（GiB） |
|---|---:|---:|---:|---:|
| 8 | 1 | 2.012 | 61.75 | 4.896 |
| 8 | 8 | 0.494 | 64.91 | 4.940 |
| 32 | 1 | 5.829 | 172.43 | 15.848 |
| 32 | 8 | 1.619 | 175.35 | 16.025 |

并行阶段约快 3.6–4.1 倍；这两种小规模的整轮时间没有改善，不能把阶段
加速比当成总加速比。8、32 的四份 JSON、全部生成文件和 24 张表均与旧版
一致，32 的同二进制单线程和多线程输出也逐项一致。
128 的多线程组合依赖图为 33.068 秒；此前 R18 单线程为 126.597 秒，
两次不属于相邻轮次。R20 的 128 整轮正常结束，880.37 秒（14 分 40 秒），
峰值 RSS 66.165 GiB；1443 个生成文件和 22 张可比业务表均与旧 bundle 一致。
R18 单线程对应为 1147.05 秒、64.615 GiB。其他顺序阶段的时间也有波动，
不能把整轮时间差全部归因于多线程。

扩大端口空分支缓存的 R19 试验没有采用：128 第一条性质的 transport 从
R18 的 155.986 秒增加到 430.029 秒。该试验的 8、32 输出仍一致，128 正常
退出；256 在中途主动停止，原因保存在运行记录中。这不是 timeout 或 OOM。
R20 使用 R18 的端口缓存实现，保留 R19 补丁和测量记录供复核。

多线程针对测试 4/4 通过；完整 CTest 仍为 64 通过、3 个旧版已复现的失败、
1 跳过。另尝试了 ThreadSanitizer，但本机 PIE 和非 PIE 两种方式都因
`unexpected memory mapping` 无法启动，因此没有把它记为通过的竞争检测。

## 256 退出崩溃的复现与后续修复

用同一份 256 输入，只做展开再销毁设计，单独复现了退出 139。
备用信号栈捕获的回溯反复出现 IR 的 `remove_ref`，故障时栈指针恰好位于
8 MiB 栈的下边界，访问地址再低 8 字节。该诊断的原始回溯、源代码、
二进制哈希和运行记录在 `cleanup-crash/`；它没有跑 transport，不纳入性能表。
这定位了设计释放时的栈溢出，并与完整 transport 导出后崩溃的时机吻合；
完整 transport 本身没有回溯，仍需正常完成一次来确认整条路径。

`b13ee61` 在 Veval 的设计所有者析构中逐个释放 IR，只有最后一个持有者
才把子节点移入工作列表，仍被其他对象使用的节点保持完整。不修改 vendored
CBMC 的核心库。测试用 1 MiB 栈释放 65536 层表达式、深层命名子节点，
并检查外部共享对象未被改变；完整 CTest 仍为 64 通过、3 个旧失败、1 跳过。

同批 R22 还让 computed binding 的集合查询只遍历一次共享子图；该处只构建
名字到端口的映射，重复出现不会改变结果。布局、时钟匹配和日志仍保留原有
出现次数及顺序。8、32 的完整输出均与旧版一致；128、256 的完整运行正在进行。

## 测量方法

机器是 gala2：两颗 AMD EPYC 9355，64 个物理核、128 个逻辑线程，
内存 1511.4 GiB，Ubuntu 24.04.2。所有对照均在这一台机器上运行。
这是一台共享服务器；测量期间其他任务造成明显的 CPU 负载变化，耗时应视为
单次实测值，不是稳定的加速比。`measurements.csv` 保留不同轮次，不能只挑最快一轮。

`peak_rss_kib` 来自 `/usr/bin/time -v`，`peak_rss_gib` 为其除以 1048576。
RSS 与包含文件缓存、子进程的 systemd cgroup MemoryPeak 口径不同，不能直接混比。
没有结束的运行标为 `incomplete`，不当作完成时间。各阶段时间在 `phases.csv`；
它们是包含子阶段的时间，不能把父子阶段再次相加。

运行使用不可变的二进制目录；每次版本变化另建目录，避免重链接正在运行的
可执行文件。输入文件的内容不变，命令如下（`N` 为规模）：

```sh
export CONSFLOW_ROOT=/path/to/Veval
export CONSFLOW_BUILD_DIR=/path/to/immutable-build
/usr/bin/time -v -o RUN/time.txt "$CONSFLOW_BUILD_DIR/veval" transport \
  INPUT/sizeN/lowered/inputs/wrapper-0.sv \
  INPUT/sizeN/lowered/inputs/design-1.sv \
  --top plena_scaling_spec --placement single-path \
  --out RUN/products --log RUN/log --generation-profile RUN/profile.jsonl \
  >RUN/stdout.log 2>RUN/stderr.log
```

本机工具：OSS CAD Suite 2025-06-04，Yosys 0.53+81（c21cd300a），
SBY v0.53-1-gb47d282，Spot 2.15.1，cvc5 1.4.2，Boolector 3.2.4，
jemalloc 5.3.0，CMake 3.28.3。根项目用 GCC 12.4，vendored hw-cbmc
用 GCC 13.3，旧版和新版保持这一组合；Yosys 插件仍使用兼容套件的 GCC 12。
本次 transport 不调用 proof solver。

编译按顶层 README 的 Building 一节执行，先重编 hw-cbmc，再编根项目；
本次额外启用 `-DVEVAL_USE_JEMALLOC=ON`。本机为适配套件的 glibc，延用已有
构建环境中的 `oss-glibc-compat.h`。它不是本次优化的源码改动。

## 验证及边界

对照内容包括完整的 `transport.json`、`graph.json`、`reach.json`、
`discharge.json`，全部生成的 product 文件，以及 SQLite 的 24 张表。
只归一化输出目录前缀；不忽略性质、理由、路径、角色或结果字段。
R18 的完整 CTest 为 64 个通过、3 个失败、1 个跳过；失败项的旧版复现见下文。

完整回归中，`array_observation` 的 `map::at` 和 `native_runtime` 的
取消返回码断言失败，均已用未修改的旧版二进制复现。
`veval_check` 的取消/恢复测试偶发失败，也在旧版复现；有些完整轮次通过。
`hwmcc_route` 缺少可选依赖，报告跳过。
19 个 CLI 检查中，18 个通过；`symeval_check` 的“系统没有 cvc5”检查失败，
因为这台机器的 `/usr/bin` 已安装 cvc5，旧版也失败。
没有为使这些测试变绿而修改测试预期或功能。

另一个已有比较脚本直接比较了包含输出目录的 frontend identity 摘要，
即使同一二进制的 profile 开/关运行也会不同。额外检查先核实原始 SHA256，
再对 identity 内容的输出目录进行归一化；没有修改生产代码的摘要或放宽验证逻辑。
检查时单独保留、排除实测 `wall_s` 和 `obligation.time_s`；后者在一例中为
0.1 秒和 0.0 秒。性质、证明状态和其余证据字段仍完整比较。

之前发现的常量绑定 qualification 问题不在本次修改范围内，仍按原样记录。
采样器运行、主动停止的中间版本及未结束的大规模运行只用于定位，不算完成的
性能数据。完整原始诊断在本机保留；重复的大日志压缩后校验成功才删除未压缩副本。

`summarize.py RUN_ROOT LANE...` 可从本机保留的计时文件及 profile 重新导出
CSV。最终数字和检查记录随本分支的后续数据提交更新。
`run-records/` 保存完整运行的 `/usr/bin/time` 输出和压缩 profile；
`regression-logs/` 保存回归日志及旧版失败复现。

`verify_outputs.py OLD_RUN NEW_RUN --output checks.json` 流式比较原始报告、
生成文件和数据库，出现差异返回非零。旧 128 的成功 bundle 已删除临时 JSON，
可加 `--old-bundle` 对比其 `lowering.sqlite` 保存的文件和 22 张共同业务表。
此模式明确排除包装元数据及 bundle 独有表；`environment_dependencies` 由后续
`consflow_jobs` 填充（`Jobs.cpp` 调用 `annotateEnvironment`），单独保留其行数和
摘要差异，要求纯 transport 一侧为空。这个对照不能当成四份原始 JSON 的比较。
