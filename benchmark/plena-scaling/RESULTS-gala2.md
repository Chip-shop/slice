# gala2 实验数据（2026-11-14 更新）

所有时间和内存都来自同一台 gala2。双路 AMD EPYC 9355，共 64 物理核、128 逻辑线程，物理内存约 1511.4 GiB。

## 文件和口径

- `results.csv` 是冻结版收集脚本生成的 86 条旧流程记录。8、16、32 各有 28 条，64 有同一条性质的 Deepest 和 baseline 共 2 条。CSV 的 `strategy=top` 即 baseline。
- `sizes.csv` 有 8、16、32、64、128 五种规模的网表生成记录。
- `baseline-direct-results.csv` 是 128、256、512 的最新直接 baseline 结果；512 先前的 OOM 记录另存于恢复证据目录。`backend_wall_s` 从启动包装验证和原生 SBY 后端开始计时，包含 Yosys 建模和实际求解，跳过 Veval lowering。`backend_peak_gib` 是该任务整个 cgroup 的峰值，包含文件缓存。该文件保留自己的字段，原 CSV 不回填推算值。
- `results-evidence/` 保存原始方法回执、生成包装和输入约束校验、实际请求、工具版本与哈希、诊断摘录。

## 主图性质

性质是 `plena_isa_chip_matrix.m_mm__read_orientation`。方法为 k-induction，`smtbmc boolector`，深度阶梯 5、10、20。以下各规模的求解器均证明成功。

| 规模 | 记录口径 | 后端时间（秒） | 后端/直接任务峰值（GiB） |
| --- | --- | ---: | ---: |
| 8 | 原 CSV `engine_s` / `engine_peak_gb` | 435.0 | 19.34 |
| 16 | 原 CSV `engine_s` / `engine_peak_gb` | 915.6 | 30.15 |
| 32 | 原 CSV `engine_s` / `engine_peak_gb` | 929.7 | 57.04 |
| 64 | 原 CSV `engine_s` / `engine_peak_gb` | 1961.0 | 109.97 |
| 128 | 直接 baseline 全程 | 3762.4 | 198.245 |
| 256 | 直接 baseline 全程 | 17329.9 | 384.571 |
| 512 | 直接 baseline 恢复运行全程 | 127315.603 | 805.315 |

128、256 的回执均为 `proved-by-induction`，depth=5、k=3。128 实际求解从 10:45:17 到 10:48:06 UTC，约 169 秒。256 实际求解从 15:33:32 到 15:36:55 UTC，约 203 秒。其余时间主要在模型准备。512 网表生成成功；先前一次 baseline 在 Yosys FLATTEN 阶段被内核 OOM killer 终止，系统服务结果为 `oom-kill`，用时 8038.3 秒、已观测峰值 801.378 GiB，求解器尚未启动。该峰值不能解释成机器的固定容量上限。95% 监控没有记录触发，原始 systemd 日志已保存在 evidence 中。

原流程的 16、32、64 baseline 求解器报 `proved`，但最终 `status=unknown`。这是 Veval 的常量绑定匹配 bug，原始字段保留，未修工具。64 的 lowering 额外用了 4197.8 秒、峰值 156.83 GiB，未加到表中后端时间。

## 异常和未完成运行

原流程 128 曾在 `transport` 阶段运行约 9 小时，服务峰值 351.12 GiB，后因改为直接 baseline 而停止。这个停止的运行没有完整 DONE，未混入完成结果。先前另一次 256 内存探测也被用户停止，后端当时尚未启动求解器；这里的 256 行来自随后完整跑完的新运行。

128/256 直接包装从冻结版规模 8 的生成包装构建，按实际 DUT 端口宽度扩展，并加入原工具相同的高位常量输入约束。已与原工具生成的 16、32、64、128 包装逐项核对端口、常量约束和目标 assertion。所有原始 RTL 和性质文件保持原样。

Yosys 的 CHECK 确实报告过 HBM 通路的 `found logic loop`。128 base 的三个 CHECK 累计 1270 CPU 秒，FLATTEN 723 CPU 秒；后续 SCC 报告 0，最终证明通过。未保存逐 pass 内存历史，无法把 198.245 GiB 精确归因到某一个 pass。

原批处理末尾打印摘要出现过 SIGPIPE，收集脚本成功提取全部完成记录。规模 8 有一条超时缺峰值回执，CSV 中的内存 0 代表缺失。各规模 8 条 decode baseline 按旧 README 的 `engine_s>=3600` 口径计超时。

## 工具和运行设置

运行时为原 `build-gcc12`，Veval 工具源码来自 `865eb76`，实验脚本后来更新到 `b19465b`。OSS CAD Suite 2025-06-04，Yosys 0.53+81 (`c21cd300a`)，SBY v0.53-1-gb47d282，Boolector 3.2.4，Spot 2.15.1，cvc5 1.4.2，GCC 12.4。Slang 为 `9c274f5` 加仓库配套补丁。具体二进制哈希在 evidence 中。

当前大规模 baseline 串行运行，无时间上限，整机 RAM 使用率达到 95% 时停止当前任务，磁盘剩余不足 10 GiB 时也停止。此次完整的 128、256 没触发这些停止条件。

新版 `6c6fbfa` lowering bundle 在独立目录构建，用户要求按 8、16、32、64、128、256 逐个生成。该工作尚无完成数据，并且合并 wrapper 使用全部假设的并集，后续数据会记录其 bundle/context 身份。


## 新版 bundle 和 local proof（18:21 UTC 更新）

工具为今天的 `6c6fbfa`，在独立工作目录编译。每种规模合并 123 条 assertion 和 9 条 assumption，一次生成 bundle。完成的各 bundle 均有 234 个 check template，合并输入上下文身份保存在各自 manifest。

| 规模 | bundle 全流程时间（秒） | bundle 峰值（GiB） | local proof 后端时间（秒） | local proof 峰值（GiB） |
| --- | ---: | ---: | ---: | ---: |
| 8 | 191.2 | 11.729 | 7.5 | 4.7 |
| 16 | 313.2 | 20.879 | 12.1 | 8.2 |
| 32 | 626.5 | 39.538 | 21.0 | 14.8 |
| 64 | 1336.9 | 69.147 | 39.8 | 28.5 |
| 128 | 4137.9 | 174.546 | 88.1 | 56.9 |

local proof 均选择同一性质 `m_mm__read_orientation` 的最深落点 `plena_scaling_spec.u_dut.data_flow_init`，在各自规模的 bundle 输入上运行 kind，全部 `proved`，depth=5、k=3。记录的是 local engine answer。预算为每条 31536000 秒，单条 cgroup 内存上限等于整机物理内存的 95%，另有整机 95% 使用率监控。保留了工作目录，没有重复 lowering。

`bundle-results-gala2/` 保存生成成本、带 bundle_key/result_scope 的本地证明 CSV、manifest 和原始证明回执。256 lowering 仍在运行，本地证明在等待该 bundle。


## 2026-11-12 更新

256 lowering 的 transport 运行 18787.6 秒后以 139 退出，已记录服务峰值 398.146 GiB。stderr 显示在 22:56 UTC 已写出 indexed lowering database，23:02 退出；没有成功发布 bundle，jobs 阶段未运行。512 lowering 在 transport 阶段被 OOM killer 终止，服务峰值 439.947 GiB，也没有完整 bundle。这两次 local proof 尚未通过 bundle 入口运行。原始命令和停止时资源信息在 bundle-results-gala2 中。

调度脚本曾取名 queue.py，与 Python 标准库同名。系统异常报告程序导入它时触发了意外重跑，8 到 128 的缓存复用耗时一度覆盖运行展示。现已将调度脚本改名为 campaign.py，恢复 Git 快照中首次生成的成本数据，缓存复用耗时没有混入本表。

用户决定结束 lowering 路线，直接编写本地 spec 跑 local proof。新 spec 使用之前 8 到 128 已核对相同的 m_mm__read_orientation 表达式和初始 reset 前提，并按实际端口调整 v_sram_mask 等宽度。正在先复核 128，再跑 256 和 512；原有 bundle 数据保留。


## 手写本地 spec 完成（2026-11-12 08:55 UTC）

用户改为直接编写本地 spec，128 复核及 256、512 local proof 均完成，全部 proved-by-induction（depth=5、k=3）。后端时间分别为 84.42、193.00、461.75 秒，运行峰值分别为 54.767、108.614、238.722 GiB。手写 spec 保留相同的目标性质和初始 reset 前提，按实际端口调整宽度；三条回执的 reset contract 与原 128 local proof 一致。精确 CSV、spec、请求及原始回执在 manual-local-gala2/。这次入口直接调用原生后端，计时口径在该目录 README 中说明。


## 512 baseline 完成（2026-11-14 04:23 UTC）

512 恢复运行成功，性质 `m_mm__read_orientation` 得到 `proved-by-induction`，depth=5、k=3。直接后端全程 127315.603 秒（35 小时 22 分钟），cgroup 峰值 805.315 GiB；没有 OOM 或超时。三个 CHECK 在模型生成的 Yosys 进程中累计 114129 CPU 秒，占该进程报告 CPU 时间的 92%；求解器 basecase 日志为 3 分 55 秒，induction 为 1 分 18 秒，两者并行。`cell.json` 的 `solving_s` 包括整个 SBY 阶段，不能当作求解器净时间。

SMT2 模型为 811992315 字节，原文件及 SHA256 核验过的压缩档案均保留。完整成功回执、时间分解和原始压缩日志在 `results-evidence/size512-recovery-20261112/`。先前失败仍留在旧 evidence 中，并备份旧 CSV 行；最新逐规模表更新为本次成功数据。
