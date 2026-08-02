# 实验报告(持久账本)

本文件是实验数据的唯一持久归宿(Leiqi 2026-08-02 设立;取代已废的
报告.md)。规则:

- **2026-08-01 之前的一切数字作废**(157/796/519,781 口径等),不得引用。
- 三颗芯片的表**并排,永不相加**;每个比例必须带分母;每张表标注它出自
  哪次跑动、语料处于哪个 commit。
- 结论按归因写:测得的 / 静态推得的 / 预注册待开奖的,三种不混。

---

## 一、搬运测量:三芯片现行基线

### PLENA_full(2026-08-02 测量跑,语料 167 条 @ `94548e7`,工具含拼接 M1)

`534 full + 94 partial,628/628 round-trip;22 个落地模块,最深 4 层;
frontend 拒收 0;12m32s`。产物 3,941 份(534 equivalent / 199
design-stated / 94 partial / 613,994 notice)。

| kind | intents | equivalent | partial | notices |
|---|---:|---:|---:|---:|
| encoding-legality | 54 | 108 | 22 | 212,684 |
| transaction-legality | 25 | 89 | 0 | 98,436 |
| reset-behaviour | 22 | 83 | 0 | 48,317 |
| execution-state-sequencing | 14 | 38 | 12 | 49,901 |
| issue-exclusivity | 14 | 70 | 28 | 55,076 |
| interface-handshake | 11 | 41 | 0 | 43,310 |
| field-dependency | 10 | 40 | 20 | 39,350 |
| payload-stability | 6 | 20 | 0 | 23,626 |
| illegal-encoding-inertness | 5 | 11 | 4 | 19,690 |
| operand-addressability | 4 | 23 | 5 | 15,736 |
| build-configuration-legality | 2 | 11 | 3 | 7,868 |
| **合计** | **167** | **534** | **94** | **613,994** |

### coral-npu 顶层 RvvCore(2026-08-02 测量跑,语料 33 条 @ `94548e7`)

`56 full,56/56 round-trip;3 个落地模块(RvvCore / frontend / backend),
最深 2 层;拒收 0;1m55s`。产物 1,305 份(56 equivalent / 15
design-stated / 41,395 notice)。深度止于 2 的原因见 §三。
**decode 边界(210 条 @ `be9cb87`)从未跑过**——次级诊断视图,不进芯片表。

### tiny-tpu(2026-08-01 验收跑,语料 20 条;其后 +1 未重跑)

`52 full + 2 partial,54/54 round-trip;拒收 0;0.73s`。产物 90 份
(52 equivalent / 6 design-stated / 2 partial / 1,458 notice)。

### 三个 PLENA 夹具(工具测试用,不是芯片结论)

systolic 9 条 → 111 落地;mcu 11 → 17;fp_sfu 9 → 21(2026-08-01 状态)。

---

## 二、实验 #1(已完成):coral 预言分析

全文与逐数复算命令:`docs/analysis-coral-prediction.md`(2026-08-02)。

**判决**:预言**未被证伪**——computed 绑定遭遇数在三颗芯片、三种分母下
全为零(coral 0/130,500;PLENA 0/1,064,070;tinytpu 0/7,110 信号次),
"我们自己写 PLENA spec 挑了好搬信号"的作者威胁被排除。**但零的含义比冻结
时假设的弱**:下行止于 1–3 跳,停因是 σ 无端口绑定可走(信号被寄存或在
模块体内重打包),不是 computed 拦路;PLENA 同病(99.62% 落地是复位族,
非复位落地 660 条、最深 4 跳)。**论文的机制主张须改写:从"接线形状友好"
改为"端口绑定级传播半径 1–3 跳"。**

待裁定 4 项:顶层替测追认(冻结原文点名 decode)/改写措辞/σ 扩到体内
assign 链(=M1.5)/2c 落地后重跑。

---

## 三、工具能力测量:拼接 M1 与传播半径

- **M1(整员拼接端口绑定可搬运)已落地**(`20ab8c4`),背对背双盲开发
  + 合拢裁决,回归 146/146、72/72、74/74;非拼接路径 15/16 语料 × 5 路
  输出与旧版逐字节相同。
- **形状普查**(合拢验收测得):PLENA_full 有 324 条多员拼接端口绑定,
  其中 103 条输入向整员(M1 定义域)、**102 条输出向——σ 不可见,且拒得
  没有任何码**(待裁定);**coral 整员拼接端口绑定为零**——它的拼装在
  连续赋值里(`assign lcmd[19:15]=uop_vstart` 式),σ 不读,故 M1 预测
  不动 coral,**实测相符**(深度仍 2、模块仍 3)。
- **悬案(备案)**:PLENA 落地 +81 中 +45 归映射族,**+36 未拆分**
  (工具与语料同批变更、旧逐条快照未存)。钉死需一次对照跑(旧语料 ×
  新工具,~12 分钟,待批);不跑则论文写"合并效应,未拆分"。

---

## 四、预注册预测台账(证明轮开奖清单;全部先于跑动冻结)

**PLENA(11 条,冻结于 `94548e7` 前,静态读 decoder 推得):**
(a) `isa_map_m_tmm` / `isa_map_m_tmv`——译码器映射臂缺失,声明的转置
形式**被静默丢弃**(decoder.sv:263-266);(b) `isa_map_m_tmv_transposed`
(转置位只为 M_TMM 置位,:252);(c) 5 条 `_VF`/归约条目断言 s_fp==0
而实现置 LD_OUT_FP(:301-302,320-321);(d) 3 条 `isa_map_h_*`
(funct1 门控未被约束,:484-510)。
**站着的老预测**:`isa_decode_v_ele_op_available` 预计证否
(V_PS_V/V_SHFT_V 被无条件译码)——连带 D3 裁定未决。

**coral(2 条,E5 裁定保留):** `rvvcore_reset_no_inst_accept`(复位中
照拉 ready,RvvFrontEnd.sv:107-110)、`rvvcore_published_vill_zeroes_vtype`
(vill 置位只清 vl,§3.4.4 是 shall 级,:236-242;vcsr 通道孪生条同险)。

**1f 风险面(备案,非预测):** 加宽族在 SEW=32 时要求 EEW=64(Zve32x
无此宽度);条目条件在 lcmd_valid 上——设计拒收则空真,接受则 E5 发现。
加宽合法性缺口本身是余矿(裁定候选)。

**规矩(E5 + 归因铁律):** 证否即发现,spec 不回头放宽;开奖报告只许写
"N 条预注册预测,confirmed X / denied Y",不许出现裸失败数。

---

## 五、设计发现台账

**已坐实(静态核实或实测,多方独立复核):**
1. PLENA:M_TMM/M_TMV 声明的转置矩阵乘在译码器映射中缺席(待证明轮
   实锤);`HADAMARD_EN` 编译剔除而译码无条件照译;`MV_FP`/`MM_PS`
   声明了操作、无 opcode 指向;`C_SET_V_MASK_REG` 声明了编码、无实现
   (三种"声明/实现脱钩"的镜像,论文素材)。
2. PLENA mcu(夹具):对未实现 M_OP 不惰性,会锁进 GEMM 通路。
3. tiny-tpu:共享 lane 上主机写被**丢弃而非推迟**(unified_buffer.sv:
   271-279);空权重命令照发 launch 脉冲(:185,使能不空发)。
4. coral:RVVCmd 体内重打包造成传播 2 层顶棚(实测);复位中拉 ready
   与 vill 未清全 vtype(静态,待证明轮)。

**机制发现:** 传播半径 1–3 跳(§二);输出向拼接 σ 不可见(§三);
computed=0 的真实边界是"σ 只看端口绑定"。

---

## 六、剩余实验队列(裁定顺序)

1. ~~coral 预言分析~~(完,§二)
2. **证明轮**(单模块级,coral 先行)——开工前待定三口径:证明标准
   (严格归纳才算)、超时/内存预算(旧账:单模块峰值 110GB)、调度机制
3. 破坏实验(最后;重跑既有 25 例门)
4. 悬案对照跑(+36 拆分,待批)
5. 常量绑定 assume 批 / A6(等 intern)/ ext 批——按旧裁定独立记账

数据文件:`log/<bench>/transport.json`、`log/<bench>/table.md`、
`Result/<bench>Spec/`(均 gitignored、可一键重造);分析全文
`docs/analysis-coral-prediction.md`。
