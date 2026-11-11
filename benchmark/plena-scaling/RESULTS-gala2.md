# gala2 实验数据（2026-11-11，中间快照）

所有时间和内存都来自同一台 gala2。双路 AMD EPYC 9355，共 64 物理核、128 逻辑线程，物理内存约 1511.4 GiB。

## 文件和口径

- `results.csv` 是冻结版收集脚本生成的 86 条旧流程记录。8、16、32 各有 28 条，64 有同一条性质的 Deepest 和 baseline 共 2 条。CSV 的 `strategy=top` 即 baseline。
- `sizes.csv` 有 8、16、32、64、128 五种规模的网表生成记录。
- `baseline-direct-results.csv` 是 128、256 的直接 baseline 结果。`backend_wall_s` 从启动包装验证和原生 SBY 后端开始计时，包含 Yosys 建模和实际求解，跳过 Veval lowering。`backend_peak_gib` 是该任务整个 cgroup 的峰值，包含文件缓存。该文件保留自己的字段，原 CSV 不回填推算值。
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

128、256 的回执均为 `proved-by-induction`，depth=5、k=3。128 实际求解从 10:45:17 到 10:48:06 UTC，约 169 秒。256 实际求解从 15:33:32 到 15:36:55 UTC，约 203 秒。其余时间主要在模型准备。512 当前正在生成网表，完整结果待补。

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
