# 直接编写本地 spec 的 local proof

2026-11-12 在 gala2 运行。用户决定结束 lowering 路线，直接在各规模原始网表上检查 data_flow_control$plena.data_flow_init。

128、256、512 均为 proved-by-induction，depth=5、k=3。128 复核为 84.42 秒、54.767 GiB，256 为 193.00 秒、108.614 GiB，512 为 461.75 秒、238.722 GiB。精确数值以 results.csv 为准。

每份 local_spec.sv 仅有 m_mm__read_orientation 一条 assertion。表达式和初始 reset 前提取自已核对相同的 8 到 128 本地性质，实际端口宽度从该规模原始网表读取，原 wrapper 未连接的 m_out_ready 输出仍留空。128 的接口和生成 spec 一致，三条方法回执中的 reset contract 与原 128 local proof 完全一致。未添加其他 SVA assume。

使用 6c6fbfa 构建的原生 consflow_sby，调用形式为 consflow_sby cell --request request.json。执行和输入的绝对路径保留为实际测量值。若移至其他目录，需改请求中的 design_files、product、work_dir。没有设置 deadline 或分阶段 timeout，运行时整机 RAM 达到 95% 则停止。

backend_wall_s 为 /usr/bin/time 记录的原生后端时间，包含读取完整网表、Yosys 建模、SMT 生成和求解，排除编写 wrapper 的时间。backend_peak_gib 为每条运行整个 cgroup 的峰值，包含文件缓存和很小的 wrapper 准备开销。记录范围是本地模块证明。
