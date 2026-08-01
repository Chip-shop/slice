# 总计划

三步走(Leiqi 2026-08-01 定序):**1 完成 benchmark → 2 修复工具 → 3 跑实验**。
工具缺陷的细目在 [TODO.md](TODO.md),本文件排顺序、定完成标准,不重复描述。

两条纪律,贯穿全程:

- 日常测试只用单元语料(`make test`,28 例);全量跑动须 Leiqi 点名。
- 工具是工具,实验是实验,benchmark 是 benchmark:工具不读实验记账,
  实验只读 log,benchmark 自足。

---

## 1. 完成 benchmark

**完成的定义:每个 benchmark 一个文件夹,拿走就能用——`rtl/`(补丁+一键
netlist 脚本)、`netlist/`(工具的干净输入)、`spec/`(按 12 类分节、出处
在注释)、`config.mk`(入口参数);spec 的每一条都有真实出处,数字不求多,
求真实。**

- [x] 四个 PLENA benchmark 立起来(full / systolic / mcu / fp_sfu)
- [x] spec 去 tsv,按类分节,出处随注释
- [x] 子树网表改抽取式——单独综合吃默认参数是**另一个设计**
      (fp_sfu 实测 16 位 vs 芯片 12 位);抽取后 fp_sfu 21/21 round-trip
- [x] **systolic / mcu 网表按抽取脚本重生成**(2026-08-01 实测:systolic
      75/3941 模块、19/19 端口同芯片专门化模块;mcu 1450/3941、20/20)
- [x] `PLENA/design/` 收掉(四个 benchmark 各持 3.2M 独立拷贝,逐字节核对
      后删除);`PLENA_retired/` 维持排除
- [x] coral-npu、tiny-tpu 迁到同一结构(rtl/netlist/spec + config.mk;
      coral 网表 1479 模块 top=RvvCore,tinytpu 90 模块 top=tpu)
- [x] spec 质量过一遍(B5 审计,docs/benchmark-coverage.md):systolic 7→9、
      mcu 9→11、coral 2→4(新增两条引 RVV 条款,independence=true)、
      tinytpu 0→6;fp_sfu/full 无可诚实补写之条,空类逐格给了理由;
      既有性质逐字节核对未动
- [ ] **spec 扩充第二轮**(Leiqi 2026-08-01:coral/tinytpu/full 太薄,
      12 类都应能写更多)——任务书已定稿
      [PLAN-1b-spec-expansion.md](PLAN-1b-spec-expansion.md),**未执行**;
      启动时 Opus 5 显式指定
- [ ] 验收:`make run BENCH=X` 对每个 benchmark 都能从零(仅缺借来的 src)
      跑到 Result/ + log/——**受阻(2026-08-01)**:工具组重构中
      `make build` 链接失败(writeCertificates 签名未定义),等工具落地;
      PLENA_full 属整芯片边界另请示

## 2. 修复工具

**完成的定义:TODO.md 的 13 项逐项要么修掉、要么写明"本轮不修+理由";
产物形态不再变(输入 netlist+Spec+top,产物 module_spec.sv,其余皆 log);
每一步 28 例回归全绿。**

先后有序:

1. **`prove` 喂 assume**(TODO §5)——systolic 109/109 refuted 的最可能
   原因;`isAssumptionHere` 已有,prove 没用。修完在单元语料上验证。
2. **partial 的 SVA 打印**——94 条 partial 现在只落注释,单一切片子集
   其实可打印;打印不出的留注释,分界写清。
3. **结构清账**(TODO §2/§3/§4)——传播签名够不到延迟边、拆
   `transportDown`、三轴分开。行为不变,逐步过回归。
4. **证书导出体积界**(TODO §6)——修完 A6 才能重跑,措辞限制才解除。
5. **BLACKBOX 判据**(§7)、**DYNAMIC-SELECT / WIDTH-TYPE 语料**(§8)。
6. 顺手账:`expr2verilog` 位选差一已修(vendored);log 字段已加
   round_trip/depth/route_depth/assume_here。

## 3. 跑实验

**完成的定义:每个 benchmark 一张表,表从 log 生成、可一键复算;论文引用
的每个数字都出自这一轮,旧数字(157/796/43 模块/519,781 口径)一律作废。**

- 入口:`make run BENCH=X` → `make table`;四个 PLENA 表并排,**永不相加**
- 分析脚本按需重建(旧的已删,git 可考古);先把 `table.py` 补上
  "spec 里没分类的性质不得被静默跳过"的红线检查
- 记一笔(2026-08-01,B2):`scripts/run.py`(实验侧、已冻结)引用的
  `benchmark/PLENA/design/*` 已随 PLENA/ 收掉而失效;重建实验脚本时改指
  各 benchmark 自己的 `rtl/`(四份独立拷贝)。
- 实验清单(每项按当时冻结的裁定执行):
  1. 六个 benchmark 的 transport 表(4×PLENA + coral + tinytpu)
  2. 证明侧:module_spec + assume 喂进 prove,systolic 基线复测
  3. drift 门(验收标准:REGISTERED 25/25、CROSS-CLOCK 0)
  4. coral 预言验证(intent 落整根/切片,computed≈0——可证伪,先写死再跑)
  5. 常量绑定 assume 实验(独立批次,永不并入主数)
  6. A6 全量(等 2.4 证书体积界)
  7. ext_20260801 批(独立 top、独立 run,结果照实报)

## 4. 待裁定(问 Leiqi)

1. `isa_break_is_final` 与 `brk_sticky` 同文重复:合并则 82→81 并更正已报数;
   保留则每个落点计两次。
2. σ 接死合同(836 条,design-stated)是否并入 `module_spec.sv` 单独一节。
3. `already-local` 拆分记账(PD2-015:单独统计;31 条未拆)。
4. `table.py` 是否重建"强制全覆盖"红线(见 3)。
