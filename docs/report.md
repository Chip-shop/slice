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
- **悬案已结(2026-08-03 对照跑,旧 112 条语料 × 新工具,8m49s,
  暂存区跑动、正典未动)**:逐位复现旧基线 453/94、547/547;547 个落地对
  与现役 log 互比 0 增 0 减 0 分歧。**结论:+81 全部来自语料**(+45 映射族
  + 36 其余新条目);**M1 在 PLENA 现有语料上的芯片级效应为零**——路由
  不经过那 103 条可搬拼接。未测:55 条新性质自身是否受益于 M1;输出向
  102 条仍是独立悬案。论文措辞从"合并效应"改为已拆分归因。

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

---

## 七、论文意见(主会话智囊侧,2026-08-02;供论文 Agent 起草时对表)

### 7.1 论点的脊柱,别写歪

**核心价值主张是"验证的可行性/效率":顶层广播一次意图,每个模块拿到
自己的义务,从此模块可以单独验证——不必展开整芯片。** 不是 bug 检出率、
不是 mutant 杀伤率;发现的 bug 是副产品和佐证,不是论点本身。写作时
一切段落服务于这句话。

### 7.2 现在就有证据支撑、可以放心主张的

1. **端到端产物**:netlist + 顶层 spec + top 名 → 每模块一份可编译
   spec 文件,四种声称强度逐条标注、永不混加(628/628 回代认证)。
2. **语料的出处纪律**:464 条,三档证据成色逐条标明;coral 189 条映射
   逐条 RVV 条款号、任何审稿人可独立核对——据我们所知,条款级可核引用
   做到这个粒度的 spec 语料是第一份(这句可以谨慎地写)。
3. **方向方法论**:"该有才写"三步法 + 遮实现试金石 + **预注册预测**
   (13 条先于跑动冻结)——评审最吃这套,因为可证伪、可复查。
4. **写 spec 本身就是发现过程**:三种"声明/实现脱钩"镜像(声明了编码无
   实现 / 声明了操作无编码 / 译码了却被编译剔除)全是**写作过程**抓出来
   的,支撑"spec 写作有独立价值"这个次级论点。
5. **诚实机制刻画**:computed=0(三芯片三分母)+ 传播半径 1–3 跳。
   两个必须**成对出现**——只报零不报半径就是误导。

### 7.3 措辞地雷(写作红线,逐条硬性)

- `proved-with-bound` **永远不是证明**;只有无界归纳结果许写 proved。
- 嵌套视图的表**永不相加**;每个比例写分母;数字只从本账本取。
- "renaming, not translation" 这句老话**必须带半径限定**再用。
- +36 已拆分归因(2026-08-03 对照跑):写"语料增长",并如实写
  "M1 在两颗芯片现有语料上测得芯片级效应为零,原因各自量化"。
- coral 深度 2 是 **limitation 不是失败**:成因(体内重打包)、量
  (输出向拼接 102/205 σ 不可见)、future work 名字(体内 assign 链
  溯源)都是现成的——写满这三样,弱点就变成了深刻。
- 证书/A6 相关措辞维持限制(intern+复核器未重建)。
- 网表复现性只许写"至独立连续赋值的顺序为止",不许写逐字节。
- coral 标量宽度那处最大判断(103 条不写 eew_vs1)的**反方论证已备案**
  (§16.3.1),threats 里主动披露比被审稿人问到强。
- 2026-08-01 之前的一切旧数字作废,一个都不许出现。

### 7.4 结构建议

- **评估章以预注册台账开场**:先亮"我们赌了什么",再亮开奖——这个叙事
  顺序把诚实变成卖点。
- 三芯片表并排一页;PLENA 讲深度与规模,coral 讲证据独立性与标准符合,
  tinytpu 讲第三方旁证(篇幅最小)。
- 案例研究留两个坑位,证明轮开奖后填:**coral vill(shall 级违规)**和
  **PLENA M_TMM(声明的转置形式被静默丢弃)**——若坐实,这两个就是
  全文最响的段落。
- threats to validity 现成四条:作者威胁(已被 coral 杀死,写成正面)、
  半径威胁(7.3 第五条)、单工具威胁(yosys 解耦:任何综合器的网表都
  能喂)、语料规模威胁(464 条 + 族完备方法论作为回应)。
- 工具章值得写的战争故事(选用):默认参数事故(子树单独综合 = 另一个
  设计,被回代检查抓获)、双盲开发+按定义裁决的流程本身。

### 7.5 还欠什么(写作时留占位,别提前编数)

证明轮全部数字(verdict 列、13 条开奖、两案例);+36 对照跑(若批);
破坏实验重跑数;tinytpu 21 条语料的重跑表。占位一律写 `\todo{}`,
冻结日后统一回填,严禁手填预期值。

---

## 八、概念框架速查(现行权威版,2026-08-02;论文方法章的骨架)

### 8.1 Intent 的类型学:12 → 16 → 17 → **9 类**(演化要在论文里交代)

**演化线,论文里必须原样交代:** 最初对外说 **12 种**(PLENA 一颗芯片的
11 节 + fp_sfu 的 numeric-format);B5 覆盖审计细化成 **16 class**;E4 裁定
(2026-08-01)把运行时配置态从编译期配置里拆出、新立
`configuration-state-legality`,成 **17 类**;Leiqi 裁定(2026-08-02)判定
17 格里多数细分是同一个参照系答案的不同粒度切片,**合并为 9 类**。

**合并的硬约束:永不跨 R/T 边界。** R 侧 = 合法性由外部 ISA/标准手册定;
T 侧 = 合法性由行业 RTL 交付惯例定。这条边界正是本类型学的论点所在
(哪些 intent 有手册可依、哪些没有),任何合并都不得跨越。9 类 =
**R 侧 5 + T 侧 4**。

**R 侧 5 类(参照系 = ISA / 标准手册):**

| 类 | 参照系 | 合并自 |
|---|---|---|
| `instruction-legality` | **R1** | encoding-legality、field-dependency、issue-exclusivity |
| `configuration-legality` | **R2** | build-configuration-legality、configuration-state-legality(构建期/运行期之分降为 subclass,继续逐条可读) |
| `operand-addressability` | R3 | (不变) |
| `illegal-encoding-inertness` | R7 | (不变;否定式陈述,不并入 R1) |
| `numeric-format` | I1 | (不变;权威在 IEEE 754 / OCP MX) |

**T 侧 4 类(参照系 = 行业惯例,ISA 手册天然不含):**

| 类 | 参照系 | 合并自 |
|---|---|---|
| `interface-protocol` | T-handshake / T-payload / T-transaction / T-causality | interface-handshake、payload-stability、transaction-legality、response-causality |
| `storage-discipline` | T-access / T-portconflict / T-writeback | access-well-formedness、port-conflict-freedom、writeback-consistency |
| `reset-behaviour` | T-reset | (不变) |
| `execution-state-sequencing` | T-pipeline | (不变) |

**两个正交维度仍然是两个:** 类型学(9 个 class)与参照系归属
(R1–R8 / I1 / T-\*)。**`reference_type` 一行未改**——类型学变粗了,逐条的
参照系归属没有。合并后的 12 个旧类名降级为 `semantic_subclass`,不作废。

映射表与规则的权威副本在 `benchmark/TAXONOMY.md` 修订 2026-08-02(三);
执行档案(逐文件逐类计数、逐字节核对、改了哪些文件)在下方第九节。

### 8.2 Edge 上的绑定形状:σ 视角,**M1 后有一格从"不可搬"翻成"可搬"**

一条端口绑定按右侧表达式形状分,搬运性如下(旧普查口径的六行,更新后):

| 形状 | 例 | 可搬? |
|---|---|---|
| 整根 | `.p(sig)` | ✓(改名即等价) |
| 单一信号切片/同信号多段 | `.p(sig[7:0])`、`{s[6],s}` 同源 | ✓(位段重定基;重复位打印扣住) |
| **整员多信号拼接** | `.p({a,b,c})` 每员整根 | **✓(M1 新增,`20ab8c4`)** |
| 碎员拼接 | 成员是切片/重复位跨信号/常量填充 | ✗(诚实拒绝,见证点名卡住的成员;M2 定义域) |
| 接死常量 | `.p(4'b0101)` | 不搬运,但进产物为 design-stated 合同 |
| 父计算 | `.p(a & b)` | ✗(不可逆;三芯片实测 intent 遭遇数为零) |

**已知盲区(论文 limitation 素材):** 输出向拼接 σ 不可见
(PLENA 102/205);体内连续赋值拼装 σ 不读(coral 主干道,=M1.5 候选)。

**逐观察的三轴记录**(每个 (性质,实例,信号) 三元组):①边的种类
(invar():无/已在本地/整根/切片命中/切片外读/切片拒)②无边时的下落
(trans():无关/隔拍寄存/跨时钟)③观察角色(语法:普通/abort 守卫)。
三轴正交、可同时出现——这是拒绝码表的结构基础。

### 8.3 生成的 spec(产物)的几种情况:四种声称强度,永不混加

| 强度 | 语义 | 计数处置 |
|---|---|---|
| **equivalent**(Tier-1) | 全信号整搬 + 回代认证:在模块上证它 = 边界性质在此边成立 | 主计数 |
| **partial** | 只对搬到的位成立(monitor 级认证;单段可打印为 SVA) | 独立列 |
| **design-stated** | σ 接死常量,按构造为真——设计自述,**不是**广播意图 | 独立分母,永不并入 |
| **notice**(Tier-2) | 未搬到,零声称,纯指路注释 | 不入任何证明分母 |

**词汇表改名已裁定**(PLAN-2d,待 2c 后实施,语义不变):对外注释回到
Tier-1/Tier-2;每条 Tier-1 带 `proof: proved / refuted / unknown` 行
(严格归纳才许 proved);未搬全一律 "Should read spec from <边界 spec>";
黑话(equivalent/partial/notice/design-stated)退回代码内部。

---

## 九、类合并档案(17 → 9,2026-08-02)

本节是**为「只读本节即可审计」而写的**:裁定、映射与理由、逐文件逐类的
合并前后计数、约定的实例、逐字节核对输出、改了哪些文件、以及**明确没有碰
什么**,全在这一节里,不需要看 diff。

### 9.1 裁定与硬约束

Leiqi 2026-08-02 裁定:17 个 semantic class 合并为 **9 类**。

**硬约束(优先于一切合并收益):永不跨 R 侧 / T 侧边界合并。**
R 侧 = 这条 intent 的合法性由**外部 ISA / 标准手册**(参照系 R1–R8、I1)定;
T 侧 = 由**行业 RTL 交付惯例**(T-\*)定。这条边界就是本类型学要论证的东西
——"哪些架构师意图有手册可依、哪些天然没有"——**跨过它的合并会直接抹掉论点**。
因此 9 = **R 侧 5 + T 侧 4**,两侧的条目在任何一次合并中都不曾相遇。

第二条约束:**`reference_type` 一行未改。** 类型学粒度变粗,逐条的参照系
归属没有变。合并前的 12 个旧类名不作废,降级为 `semantic_subclass` 逐条保留,
所以任何按旧口径做过的统计都能在新语料上原样复现。

### 9.2 完整映射表与逐条合并理由

**R 侧 5 类**

| 新类 | 合并自(旧类) | 参照系 | 为什么可以合、合了不丢什么 |
|---|---|---|---|
| `instruction-legality` | `encoding-legality`、`field-dependency`、`issue-exclusivity` | **R1** | 三者在参照系里落的是同一格:R1「指令编码合法性」。区别只是**在编码的哪一层说话**——字段取值必须落在已定义枚举内 / 字段之间的依赖 / 已译码包上同拍不得双发。RVV 把后两者都当作 §5 格式与保留编码的推论,`issue-exclusivity` 更是 R1 在**译码后形态**上的表达(TAXONOMY A 表原话)。三层粒度全部由 subclass 保留,一条不丢 |
| `configuration-legality` | `build-configuration-legality`、`configuration-state-legality` | **R2** | 同为 R2「配置状态合法性」。**构建期 / 运行期的区分是本项目 2026-08-01 的真发现,不作废**:它降级为 subclass,逐条仍可读,A 表两行的贴合度(编译期=低、运行时=高)照旧成立。合并的理由是:一条 intent 的**合法性由谁定**这个问题上两者答案相同(都由 ISA 手册的 vtype/profile 条款定),差的是那个值什么时候固定下来——这是 subclass 该管的粒度 |
| `operand-addressability` | (不变) | R3 | 独占 R3,无可并者 |
| `illegal-encoding-inertness` | (不变) | R7 | 独占 R7。**刻意不并入 `instruction-legality`**:R1 是肯定式(合法编码必须被这样解释),R7 是否定式(非法编码不得产生任何副作用),两者的失效模式与写法都不同,合并会让"这颗芯片对非法编码惰性做了多少承诺"这个可单独回答的问题消失 |
| `numeric-format` | (不变) | I1 | 权威在另一份手册(IEEE 754 编码约定 / OCP MX),见 TAXONOMY 修订 2026-08-01。它与 R 侧其余四类的参照系不是同一本书,不能并 |

**T 侧 4 类**

| 新类 | 合并自(旧类) | 参照系 | 为什么可以合、合了不丢什么 |
|---|---|---|---|
| `interface-protocol` | `interface-handshake`、`payload-stability`、`transaction-legality`、`response-causality` | T-handshake / T-payload / T-transaction / T-causality | 四者是**同一条链路上同一份总线契约的四个条款**:何时可以发起(valid 不得撤回)、发起后载荷不得变、事务字段必须合法、响应必有请求在先。任何一份总线规范(AMBA AXI、TileLink)都把这四件事写在同一章里,分成四个 class 是我们自己切的,不是规范切的 |
| `storage-discipline` | `access-well-formedness`、`port-conflict-freedom`、`writeback-consistency` | T-access / T-portconflict / T-writeback | 三者是**存储阵列端口的使用纪律**:请求组合良构、多口不冲突、写回一致。三格在全部语料里分别只有 5 / 1 / 1 条(且前后两格的住户全在已退役的 PLENA_retired 里),单独成类只制造一行 1 的表格,不带信息 |
| `reset-behaviour` | (不变) | T-reset | T 侧最大的族(live 语料 51 条),自成一格;它还是唯一不带 `disable iff (rst)` 的族,与其它 T 类在写法上就不能混 |
| `execution-state-sequencing` | (不变) | T-pipeline | 流水线冒险互锁是**实现必须自证**的东西,与接口契约(对外)和存储纪律(对内存)都不是一回事 |

**两个旧类名在 live 语料里零住户**:`access-well-formedness`(5 条)与
`writeback-consistency`(1 条)只存在于 `benchmark/PLENA_retired/constraints.tsv`。
映射照样立,理由是退役语料与历史文档要能按新框架读回来;但**它们对本次
live spec 的改写没有产生任何一行改动**,下表里也不会出现。

### 9.3 逐 benchmark、逐 spec 文件的合并前后计数

计数口径 = `scripts/table.py` 的 `kinds()`(banner 管辖 + 逐条覆盖),
对每份 live spec 文件独立计算。**四个 PLENA benchmark 是同一设计的嵌套视图,
下面各表并排、永不相加**(Agent.md 规则 7);coral 两份是两个嵌套边界,同理。

#### PLENA_full / `plena_spec.sv` —— 合并前 11 类 → 合并后 7 类,**191 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `instruction-legality` | **78** | encoding-legality 54 + issue-exclusivity 14 + field-dependency 10 |
| `interface-protocol` | **42** | transaction-legality 25 + interface-handshake 11 + payload-stability 6 |
| `operand-addressability` | **28** | operand-addressability 28 |
| `reset-behaviour` | **22** | reset-behaviour 22 |
| `execution-state-sequencing` | **14** | execution-state-sequencing 14 |
| `illegal-encoding-inertness` | **5** | illegal-encoding-inertness 5 |
| `configuration-legality` | **2** | build-configuration-legality 2 |
| 合计 | **191** | 54+14+10+25+11+6+28+22+14+5+2 = 191 |

#### PLENA_full / `ext_20260801_spec.sv`(扩展批,自带 top)—— 3 类 → 2 类,**4 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `interface-protocol` | **3** | response-causality 2 + interface-handshake 1 |
| `illegal-encoding-inertness` | **1** | illegal-encoding-inertness 1 |
| 合计 | **4** | 2+1+1 = 4 |

#### PLENA_systolic / `systolic_spec.sv` —— 2 类 → 2 类(无合并发生),**9 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `reset-behaviour` | **7** | reset-behaviour 7 |
| `execution-state-sequencing` | **2** | execution-state-sequencing 2 |
| 合计 | **9** | 7+2 = 9 |

#### PLENA_mcu / `mcu_spec.sv` —— 5 类 → 5 类,**11 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `reset-behaviour` | **5** | reset-behaviour 5 |
| `interface-protocol` | **3** | payload-stability 3 |
| `execution-state-sequencing` | **1** | execution-state-sequencing 1 |
| `instruction-legality` | **1** | encoding-legality 1 |
| `operand-addressability` | **1** | operand-addressability 1 |
| 合计 | **11** | 5+3+1+1+1 = 11 |

#### PLENA_fp_sfu / `fp_sfu_spec.sv` —— 6 类 → 5 类,**9 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `execution-state-sequencing` | **2** | execution-state-sequencing 2 |
| `instruction-legality` | **2** | encoding-legality 1 + field-dependency 1 |
| `numeric-format` | **2** | numeric-format 2 |
| `reset-behaviour` | **2** | reset-behaviour 2 |
| `interface-protocol` | **1** | payload-stability 1 |
| 合计 | **9** | 2+1+1+2+2+1 = 9 |

#### coral-npu / `decode_ari_spec.sv`(译码边界)—— 7 类 → 5 类,**210 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `instruction-legality` | **193** | encoding-legality 191 + field-dependency 2 |
| `configuration-legality` | **7** | configuration-state-legality 5 + build-configuration-legality 2 |
| `illegal-encoding-inertness` | **5** | illegal-encoding-inertness 5 |
| `operand-addressability` | **4** | operand-addressability 4 |
| `interface-protocol` | **1** | response-causality 1 |
| 合计 | **210** | 191+2+5+2+5+4+1 = 210 |

#### coral-npu / `rvvcore_spec.sv`(顶层边界)—— 10 类 → 7 类,**33 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `interface-protocol` | **11** | interface-handshake 6 + payload-stability 5 |
| `reset-behaviour` | **8** | reset-behaviour 8 |
| `configuration-legality` | **7** | configuration-state-legality 5 + build-configuration-legality 2 |
| `execution-state-sequencing` | **3** | execution-state-sequencing 3 |
| `instruction-legality` | **2** | encoding-legality 1 + field-dependency 1 |
| `illegal-encoding-inertness` | **1** | illegal-encoding-inertness 1 |
| `storage-discipline` | **1** | port-conflict-freedom 1 |
| 合计 | **33** | 6+5+8+5+2+3+1+1+1+1 = 33 |

#### tiny-tpu / `tpu_spec.sv` —— 6 类 → 5 类,**21 条**

| 新类(后) | 条数 | 由哪些旧类(前)构成 |
|---|---:|---|
| `reset-behaviour` | **7** | reset-behaviour 7 |
| `interface-protocol` | **6** | payload-stability 3 + interface-handshake 3 |
| `instruction-legality` | **3** | encoding-legality 3 |
| `operand-addressability` | **3** | operand-addressability 3 |
| `illegal-encoding-inertness` | **2** | illegal-encoding-inertness 2 |
| 合计 | **21** | 7+3+3+3+3+2 = 21 |

**逐文件合计核对(每一格都是各自的分母,不相加):**
191 / 210 / 33 / 21 / 9 / 11 / 9 / 4 —— 合并前后**每一份文件的总条数都一字不差**,
只是类内的分布变粗了。

**九类的 kinds() 扫描结论:** 全部 live spec 的 class 名去重后**恰为 9 个**,
无第十个,无残留旧名:`configuration-legality`、
`execution-state-sequencing`、`illegal-encoding-inertness`、
`instruction-legality`、`interface-protocol`、`numeric-format`、
`operand-addressability`、`reset-behaviour`、`storage-discipline`。

### 9.4 subclass 约定与两个实例

**约定。** 属于四个**合并类**之一的条目,其 `semantic_class:` 行**正下方**跟
一行 `semantic_subclass:`,值必须是该类合并前的旧类名之一;**未合并的五类
不写 subclass 行**(写了会暗示存在一个并不存在的细分)。subclass 的管辖规则
与 `semantic_class` 完全一致:**banner 管辖处写在 banner 上,存在逐条覆盖处
写在逐条上**。`scripts/table.py` 的 `kinds()` 只认 `semantic_class:`,不读
subclass 行,所以表按 9 类出,subclass 只服务于读者与按旧口径的复算。

**实例一(banner 级)** —— `benchmark/PLENA_full/spec/plena_spec.sv`,
原 `interface-handshake` 节的字段块:

```
  // MERGED 2026-08-02 (17 -> 9): this section's class is now `interface-protocol'; the pre-merge name is kept as `semantic_subclass'.
  // semantic_class:        interface-protocol
  // semantic_subclass:     interface-handshake
  // semantic_domain:       interface
  // evidence_origin:       local-protocol-package
  // evidence_locator:      rtl/src/src/memory/HBM/TileLink_Lib/tl_pkg.svh (NOT an external TileLink clause)
  // evidence_independence: false
  // reference_type:        T-handshake
  // =====================================================================
```

注意 `reference_type: T-handshake` **原样未动**——参照系归属仍是逐条的。
banner 上方的那一行 `MERGED 2026-08-02` 是本次唯一允许加进 banner 散文的东西
(每个发生了合并的 banner 恰好一行,共 30 行)。

**实例二(逐条覆盖级)** —— `benchmark/coral-npu/spec/rvvcore_spec.sv`,
该节因为一个 banner 下坐着两个旧类,**每条性质都自带 `semantic_class` 行**,
所以 subclass 也逐条写:

```
    // semantic_class:        configuration-legality
    // semantic_subclass:     configuration-state-legality
    // evidence_locator:      RVV v1.0 §3.4.4 (vill: remaining vtype bits shall be zero)
    rvvcore_published_vill_zeroes_vtype: assert property (@(posedge clk) disable iff (!rstn)
        config_state_valid && config_state[29]
            |-> config_state[13:12] == 2'b00 && config_state[8:6] == 3'b000
             && config_state[2:0]   == 3'b000);
```

同一节里紧随其后的 `rvvcore_zve32x_no_sew64_published` 写的是
`semantic_subclass: build-configuration-legality`——**合并前"两个类共处一个
banner"的那件事,合并后原封不动地活在 subclass 层**,这正是 9.2 里说的
"构建期/运行期之分不作废"的落地形态。

**subclass 扫描结论(全部 live spec,488 条逐条检查):**

| 新类 | subclass | 条数 |
|---|---|---:|
| `configuration-legality` | build-configuration-legality | 6 |
| `configuration-legality` | configuration-state-legality | 10 |
| `instruction-legality` | encoding-legality | 251 |
| `instruction-legality` | field-dependency | 14 |
| `instruction-legality` | issue-exclusivity | 14 |
| `interface-protocol` | interface-handshake | 21 |
| `interface-protocol` | payload-stability | 18 |
| `interface-protocol` | response-causality | 3 |
| `interface-protocol` | transaction-legality | 25 |
| `storage-discipline` | port-conflict-freedom | 1 |
| `execution-state-sequencing` | (未合并,无 subclass) | 22 |
| `illegal-encoding-inertness` | (未合并,无 subclass) | 14 |
| `numeric-format` | (未合并,无 subclass) | 2 |
| `operand-addressability` | (未合并,无 subclass) | 36 |
| `reset-behaviour` | (未合并,无 subclass) | 51 |

违例 **0**:没有一条合并类条目缺 subclass,没有一条 subclass 值不属于其新类的
合法旧名,也没有一条未合并类被错加了 subclass。
(这张表把八份 spec 竖着加了起来,**只是为了核对本次改写的覆盖性**,不是任何
芯片结论;跨芯片的条数永不并列比较。)

### 9.5 逐字节核对输出

抽取脚本按 `^\s*(label)\s*:\s*(assert|assume)\s+property` 取每条性质,从标签行
起按括号配平取到语句结尾,**连同缩进与换行原样**存为 label → bytes 的映射,
合并前后各跑一次逐字节比对:

```
1. PROPERTY-STATEMENT BYTE CHECK (all live spec files)
  benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv        9 identical  0 changed  0 lost  0 added
  benchmark/PLENA_full/spec/ext_20260801_spec.sv    4 identical  0 changed  0 lost  0 added
  benchmark/PLENA_full/spec/plena_spec.sv         191 identical  0 changed  0 lost  0 added
  benchmark/PLENA_mcu/spec/mcu_spec.sv             11 identical  0 changed  0 lost  0 added
  benchmark/PLENA_systolic/spec/systolic_spec.sv    9 identical  0 changed  0 lost  0 added
  benchmark/coral-npu/spec/decode_ari_spec.sv     210 identical  0 changed  0 lost  0 added
  benchmark/coral-npu/spec/rvvcore_spec.sv         33 identical  0 changed  0 lost  0 added
  benchmark/tiny-tpu/spec/tpu_spec.sv              21 identical  0 changed  0 lost  0 added
  TOTAL: 488 properties, 488 byte-identical, 0 changed, 0 lost, 0 added
```

**488 条性质本体一个字节没动;没有条目消失,也没有条目凭空出现。**
(488 是本次改写覆盖的性质总数,**不是任何芯片的语料规模**——它把嵌套视图
竖着加了起来,只在"改写覆盖性"这一个意义上有效。)

### 9.6 本次动过的文件,逐个一行

| 文件 | 改了什么 |
|---|---|
| `benchmark/PLENA_full/spec/plena_spec.sv` | 14 处 `semantic_class` 改写(9 处发生合并)、9 行 `semantic_subclass`、9 行 banner 合并注记 |
| `benchmark/PLENA_full/spec/ext_20260801_spec.sv` | 3 处 `semantic_class`(2 处合并)、2 行 subclass、1 行 banner 注记(另 1 处是逐条覆盖,不加注记) |
| `benchmark/PLENA_systolic/spec/systolic_spec.sv` | 2 处 `semantic_class` 全属未合并类,**内容实际无变化**(reset-behaviour / execution-state-sequencing) |
| `benchmark/PLENA_mcu/spec/mcu_spec.sv` | 5 处 `semantic_class`(2 处合并)、2 行 subclass、2 行 banner 注记 |
| `benchmark/PLENA_fp_sfu/spec/fp_sfu_spec.sv` | 6 处 `semantic_class`(3 处合并)、3 行 subclass、3 行 banner 注记 |
| `benchmark/coral-npu/spec/decode_ari_spec.sv` | 15 处 `semantic_class`(13 处合并)、13 行 subclass、6 行 banner 注记(7 处是逐条覆盖) |
| `benchmark/coral-npu/spec/rvvcore_spec.sv` | 16 处 `semantic_class`(13 处合并)、13 行 subclass、6 行 banner 注记(7 处是逐条覆盖) |
| `benchmark/tiny-tpu/spec/tpu_spec.sv` | 6 处 `semantic_class`(3 处合并)、3 行 subclass、3 行 banner 注记 |
| `benchmark/TAXONOMY.md` | 新增「修订 2026-08-02(三)」:17 → 9、完整映射表、永不跨 R/T 边界的硬约束、subclass 约定、历史文档保留旧名的声明 |
| `docs/benchmark-coverage.md` | **历史小节一字未改**;仅在文件顶部加一条 2026-08-02 注,声明本文件全部类名是合并前口径并给出映射表位置 |
| `docs/report.md` | §8.1 改写为 9 类口径(含 12→16→17→9 演化线与不跨界规则);新增本第九节 |

全语料合计:**67 处 `semantic_class` 行**(45 处发生合并、22 处属未合并类),
**45 行 `semantic_subclass`**(30 行在 banner、15 行在逐条覆盖),
**30 行 banner 合并注记**(逐条覆盖处按约定不加)。

### 9.7 明确没有碰的东西

1. **性质本体。** 488 条 `assert/assume property` 语句逐字节未动,见 9.5。
   任何一条的时序、蕴含、位选、`disable iff` 子句都没有被顺手"顺一下"。
2. **`reference_type` 行。** 一行未改。R1–R8 / I1 / T-\* 的逐条归属与合并
   无关,合并只动 class 这一列。
3. **其余三个 provenance 字段。** `semantic_domain`、`evidence_origin`、
   `evidence_locator`、`evidence_independence` 全部原样。
4. **`benchmark/PLENA_retired/`。** 8 份退役 spec 与 `constraints.tsv`
   完全未动,仍是合并前的 17 类口径——退役语料是历史记录。这也是
   `access-well-formedness` / `writeback-consistency` 两个旧名在 live 语料里
   零住户的原因。
5. **历史文档。** `docs/benchmark-coverage.md` 的全部审计小节、
   `docs/PLAN-*.md`、`docs/REPORT-1b-2b.md`、`docs/report.md` 第八节以前的
   各节,**保留合并前的类名不改写**。改写它们会让"当时按什么口径审的"这件事
   不可复原;要换算就查 TAXONOMY 修订三的映射表。
6. **`benchmark/TAXONOMY.md` 的 A / B / C 三张表。** 原样保留 17 类口径,
   作为参照系归类工作的历史记录;新映射写在它们上方的修订段里。
7. **工具与实验代码。** `src/`、`scripts/table.py`、`test/` 一行未改——
   `kinds()` 读什么它就报什么,9 类是语料改出来的,不是脚本改出来的。
8. **任何跑动。** 本次没有 transport、没有 make、没有构建;只做静态改写与
   静态核对。合并不改变任何已测得的搬运数字(它们按 kind 分组的表需要在
   下一轮重出时按 9 类重排,那是重跑时的事,不在此处预填)。

---

## 十、证明轮:TinyTPU 试刀(第一张证明表,2026-08-03)

`make run BENCH=tiny-tpu PROVE=1`,3m27s,60s/8GB 默认阀,k-induction 单引擎。
55 个 Tier-1 落地:**proved 6**(k=10,单条 0.3–1.5s,assume 实喂)/
refuted 0 / bounded-clean 0(本轮未跑 BMC)/ unknown 49
(17 撞 8GB 阀——其中 **11 个是整设计顶实例**;32 为 assume 不证)。
零超时;管线(产物 proof 行、verdicts.json、表)三方对账一致。

**试刀引出的三项裁定(Leiqi 2026-08-03):** ①顶实例义务一律跳过
(整机证明正是本项目要避免的),记 unknown(整机实例);②战役内存阀
默认 8→**32GB**(主机 250GB、串行);③归纳 unknown 后自动补 BMC 侦察
(20 拍、30s)——填 bounded-clean 列、抓浅反例。实现后 TinyTPU 重跑出
第二版表,再进 coral。

**试刀 v2(2026-08-03,三项裁定落地后重跑,9m17s)**:proved 6(判决缓存
回放,仅 12 次真尝试)/ refuted 0 / bounded-clean 0 / unknown 49 =
**整机跳过 11**(零尝试)+ 诚实超时 6(unified_buffer:60s 归纳 + 30s
scout k=20 双超时,32GB 下零 bad_alloc)+ assumed 32。内存不再是约束,
墙钟是;unified_buffer 量级两引擎现行预算均啃不动——中型模块成本画像
入档。TinyTPU 终表定格,下一站 coral。


## 十一、coral 开奖(2026-08-02,`make run BENCH=coral-npu PROVE=1`,17m57s,exit 0)

**运输侧**(spec 已从 56 条基线增长):52 intents → 94 Tier-1 落点(0 partial),
94/94 round-trip;66152 Tier-2 not carried(coral 体内 assign 链问题的规模写照,
M1.5 悬案的量化背书)。落点 module:frontend / backend / 整机。

**证明侧四路表**(对 verdicts.json 逐条核对):

| 判决 | 条数 | 备注 |
|---|---:|---|
| proved (k-induction, k=10) | 3 | 每次 ~8.8s |
| refuted | 16 | 全部落在 frontend,每次 ~6.6s |
| bounded-clean | 0 | |
| unknown | 75 | 整机跳过 38 + assumed 28 + 诚实超时 9(~90.4s 各,归纳+scout 双超时) |

**预言开奖 —— 预登记 11 条全部命中,无一被结构跳过:**
- `rvvcore_reset_no_inst_accept`:refuted(cycle 1)——落 frontend,真尝试。
- `rvvcore_published_vill_zeroes_vtype`:refuted(cycle 0)。
- vstart 九条家族(int_reduction / widening_reduction / vcpop / vfirst / vmsbf /
  vmsif / vmsof / viota / vcompress):**九条全 refuted**(均 cycle 1),与
  "一个根因(RvvFrontEnd.sv:356 唯一 trap 条件)、九条性质"的预登记一致。

**未预登记的 5 条 refuted(待 triage,先不算 design finding):**
`capacity_within_interface` / `published_vl_within_vlmax` / `published_vlmul_supported`
/ `published_vsew_defined` / `zve32x_no_sew64_published`,全部 cycle 0。
cycle-0 反例 + 14 条环境假设在场,高度疑似**初始状态欠约束**(隔离子件自由
初值)而非真实设计行为——triage 未定前不得写进论文叙事。

**政策事实(需 Leiqi 裁定):**10 条性质唯一落点是整机实例,被"整机跳过"
规则吞掉,全程零尝试:async_rd_payload_stable、async_rd_request_persists、
idle_excludes_config_writeback、idle_excludes_lsu_request、idle_excludes_retire、
lsu_payload_stable_0/1、reset_no_async_writeback、writeback_paths_disjoint、
zve32x_no_fp_writeback。52 条 intent 里 10 条在现行政策下不可测。

**工具缺口(记录,不阻塞):**16 条 refuted 的反例摘要是同一句模板
("counterexample at cycle N")——没有区分性 trace。要把 refutation 写成
design finding,反例细节输出是前置条件。

耗时画像:28 次真尝试合计 946s;墙钟 1076s,差值为运输图构建(94/67766)。
零 bad_alloc、零崩溃。


### §十一补:triage 审计裁定(opus5-high,2026-08-02;方法:vendored EBMC 直驱产物文件,run A 与战役 19/19 一致后方可代言)

**工具语义(决定性事实):`--prove` 尝试里子件初始状态完全自由。**
harness 端口全不连(InstanceHarness.cpp:75,含 rstn);EBMC 的
`--reset/--initial-zero` 在 ElaboratedDesign.cpp:87-89 已声明但无字段可达,
从未生效;netlist 只有 12 个 ROM initial 块,寄存器无复位值。故 k-induction
base-case 反例起点是任意状态+任意 rstn。14 条环境假设全部只约束
inst_data_i/inst_valid_i,不碰初始态。

**16 条 refuted 的裁定:**
- **11 条预登记预言:全部 GENUINE**,加复位+零初始化重查后依然 refuted。
  - vstart 九条:根因逐字命中——全模块 vstart 仅现身 3 处,唯一 trap 条件
    (RvvFrontEnd.sv:356-357)只测 vill 从不测 vstart;复位后确定态 cycle 7→8
    重现。
  - reset_no_inst_accept:held-in-reset + 合法容量 + 确定态下,frontend 仍在
    复位期间 claim 指令(inst_ready_o 组合逻辑无任何 rstn 项)。对照组:同
    实例结构相同的 reset_no_trap / reset_no_config_writeback 走被复位的
    valid_inst_q,战役里双双 proved——harness 并非无差别打烂复位性质,
    打烂的恰是 RTL 真没守卫的那条。
  - vill_zeroes_vtype:复位+零初始化下 cycle 8 仍违背(非法 vsetvli 置
    vill=1 但保留指令编码的 sew/ta/ma/lmul_orig)。
- **4 条 ARTIFACT**(published_vsew_defined / zve32x_no_sew64 /
  published_vlmul_supported / published_vl_within_vlmax):自由初始寄存器
  伪反例;有复位即 bounded-clean(k=8)。**不得作为 finding,现有
  verdicts.json 的 refuted 记录属于过声明。**
- **capacity_within_interface:记录在案的反例是 ARTIFACT**(自由输入
  queue_capacity_i=9,芯片侧 RvvCore.sv:136-142 有钳位但该事实未被运输为
  假设);加范围约束后浮出**第二反例**:RvvFrontEnd.sv:101-103 的 4 位无守卫
  减法下溢到 15——真实 backend 能否产生该输入序列 **UNDECIDED**,缺一条
  remaining_count_cq2rvs 行为约束。

**顺带的真实 RTL 事实:**config_state_q.lmul_orig 复位分支从未赋值
(RvvFrontEnd.sv:326-347 赋了其余全部字段),未复位触发器直达 config_state
端口 [2:0]——复位完备性缺口,候选 design finding。

**产物缺陷(工具 bug):**RvvFrontEnd 产物第 181 行打印出 `(!!rstn)`,
EBMC 解析失败——产物号称 compilable 实际不可。修复 job 已发。

**待裁定(三个可分离的欠约束修复方向,便宜优先):**
1. 复位假设走 config.mk → EBMC `--reset`;注意其语义是"cycle 0 为真以后
   永假"的一次性复位,会让 held-in-reset 形态的复位性质问不出——更忠实的
   形状是"只要求 cycle 0 在复位,不禁止再断言"的复位假设类。
2. spec 里立 reset-state assumption 类,复位契约随 spec 一起运输(重,但守
   "spec 自带家底"纪律)。
3. σ 侧接口事实(如 queue_capacity_i≤8 这类 design-stated 钳位)进假设——
   与复位独立的第二类欠约束。
**任一方向选定后 coral 判决须重推;现 16 条不可作为单一数字进论文。**


## 十二、环境导出后的重推开奖(2026-08-02,PLAN-3a 落地版,tiny-tpu 10m49s + coral 34m07s,双零错误)

**预登记(§十一补/任务书 §验收4)逐条开奖,全部兑现:**

| 预登记 | 开奖 |
|---|---|
| 4 条伪反例停止被驳 | **兑现**:四条全部 bounded-clean (k=20, BMC scout)——含悬念条 `published_vlmul_supported`(未因 lmul_orig 继续倒;注意 k=20 有界干净≠证明,lmul_orig 复位缺口是**潜伏未触发**,不是已关闭) |
| 11 条真预言继续被驳 | **兑现**:11/11 依然 refuted,且**反例周期从 0/1 加深到 4–9**——环境钉住 cycle 0 后,反例成为从确定复位态出发的真实可达轨迹(论文可用的质变) |
| capacity(悬案) | 仍 refuted,反例移到 cycle 1(复位释放后即刻)——与 §十一补的 4 位减法下溢猜想一致但**未经 trace 确证**,维持 UNDECIDED |
| coral 10 条整机唯一落点 | 全部真尝试:10×90.5s,归纳+scout 双超时,如实 `unknown (…attempted; timeout…)` |
| tiny-tpu 整机唯一落点 | 仅 `tpu_empty_weight_cmd_quiet` 一条(其余 10 条整机行皆有别处落点,维持跳过),真尝试后同样诚实超时 |

**终表 coral(94 Tier-1)**:proved 3 / **refuted 12**(11 真 + capacity)/
**bounded-clean 4** / unknown 75(assumed 28 + 整机跳过 28 + 唯一落点超时 10 +
frontend/backend 超时 9)。对照组三条 reset 性质依然 proved。
**终表 tiny-tpu(55 Tier-1)**:proved 6 / unknown 49(assumed 32 + 跳过 10 +
唯一落点超时 1 + unified_buffer 超时 6——量级依旧啃不动,与 v2 同类)。

**机制面**:环境指纹 149/149 条判决非空;旧判决退休/回放行为与设计一致
(凡曾尝试的全部因环境变更退休重推:coral 28、tinytpu 12;未尝试类原样
回放)。汇总行单独标注 reset-contract 落点(coral 1085、tinytpu 22),
intent 计数不动(52/21)。运输侧 coral 79→1179 full 为 reset-contract 条目
的落点(环境事实,不入表)。

**遗留(排队,不阻塞)**:① 反例 trace 细节输出(capacity 确证、以及把
11 条真驳写成 design finding 都等它);② capacity 第二反例 UNDECIDED;
③ lmul_orig 潜伏缺口(候选 finding,需更深 bound 或专项性质);
④ reset_contract 前缀误标静默吞条目待加告警。

**下一站**:PLENA_full 证明跑(通宵档),待 Leiqi 点名。

**队列追加(2026-08-02 快审发现):**benchmark/BENCHMARK.md 的 PLENA_full
行仍写 112 条/11 类,实测 203 条/7 类(kinds() 逐标签核对);其余行未核,
整表需一次对账后统一改,改前不得作为论文数字来源。

**队列追加(2026-08-03 凌晨,BENCHMARK.md 对账后)**:①
docs/benchmark-coverage.md 的类数同样陈旧(:33 PLENA_full "11 类"、
:820-822 decode/rvvcore/tpu 类数),entry 数全对,择日一并改;②
BENCHMARK.md 里 1,027,652 vs 519,781 绑定普查轶闻——后者属 2026-08-01
前作废数字,需重测或改写(待裁);③ §7.2 "语料 464 条"与任何求和
不吻合(六边界 305,含 decode 515),来源待查。

**论文指引追加(§七续,Leiqi 裁定 2026-08-03):**evaluation 里为
"只有本地边界才写得出的 spec"单独立一章(decode 193 条映射族为主展品:
内层 spec 好写、以前不好证,导出环境使其独立可证)。与三芯片主表分开,
分母永不混。


## 十三、M1.5 侦察卷宗(2026-08-03,只读测量;全文 scratchpad/m15_scoping/DOSSIER.md)

**方法可信度**:Python 独立重建位级 σ,与工具 transport.json 的 reached
标志 262,303/262,305 吻合;Tier-2 分母独立复算=66,152 逐位相同;coral 为
全体测量非抽样。

**核心事实——§十一的一处归因错误就此更正:**"6.6 万 Tier-2 是 coral
体内 assign 链问题的规模写照"**不成立**。实测拦截分类:

| 拦截类 | 行数 | 占比 |
|---|---:|---:|
| 跨时序边(always) | 32,970 | 49.8% |
| 穿逻辑赋值(改写=改性质,原则性不可覆盖) | 29,245 | 44.2% |
| 结构不连 | 3,932 | 5.9% |
| **位恒等 assign 边界(=M1.5 定义域)** | **5** | **0.01%** |

**M1.5 能买到的**:coral +5 Tier-1(94→99,全落已有 rvv_backend,零新
模块、零新深度;整机唯一落点 10→5);tiny-tpu +2;PLENA +8(但 9 跳,
超 3 跳证据界,只能以 complete:false 出)。三芯片的整机唯一落点困局
都没有实质翻盘;§二"1–3 跳半径"结论不会被改写。

**实现面**:σ 数据模型从名字等价类扩为带 run 的别名关系,牵
ConnectionMap/invert/attribution 三处 + 证书声明形状;规模 M 带 L 尾巴,
且落地后三芯片全部重跑、§十一/§十二 开奖表作废重来。

**卷宗给出的替代方案(lead 附议,待 Leiqi 裁定):不做 M1.5,把这份
测量写进论文**——"体内 assign 链只占未搬运的 0.02%,拦路的是逻辑
(44%)与时序(50%)"比 +5 条落地更能支撑机制主张,今天就有数、零代码
风险、不作废任何已出表。

**顺带设计发现(入 §五 候选)**:coral `zve32x_no_fp_writeback` 相关的
`async_frd_*` 是悬空网(dangling)——侦察中实测,待专项确认。

**对 D3 筛选的影响**:原"非零关系全保留"标准会保留 ~3.3 万条时序边行,
已当场修正为"**逐条保留 σ 形状证据行**(切片越界/拼接被拒/位恒等断点),
其余按 (模块,类) 聚合计数"——修正令已发给在跑的筛选 job。


## 十四、decode 次级边界诊断跑(2026-08-03,E3 口径:不进芯片表、独立归档
docs/diagnostics/decode-20260803/;31m38s,零错误)

**运输**:210/210 full,210/210 round-trip,零 blocked——decode 是自己的
边界,无需搬运,这正是"本地 spec"的定义。

**证明表(210 Tier-1)**:**proved 202 / refuted 2** / bounded-clean 0 /
unknown 6(全部是假设型条目,按口径不尝试)。

**映射族 189/189 全部证明**(k-induction k=10,每条 7.2–9.6s,平均 9.15s,
合计 31 分钟)——"映射族表 + 证明列"成立:189 条 opcode→译码结果的
条款级映射,在 decode 本地边界上逐条机器证明,预算(60s/32GB)只用了
~15%。

**两条 refuted(带 trace,均为组合锥、无时序状态,自由初值伪反例结构性
排除,判真):**
1. `coral_vadd_group_alignment_arch`(cycle 0)——**spec 作者预登记的缺口
   兑现**(decode_ari_spec.sv:2199-2201 注释原文预言):对齐检查用的是
   设计内部**约减后的有效 LMUL**(inst[5:3]),对**架构 vtype.vlmul**
   (inst[2:0])的同一条款存在背离反例(架构 LMUL=8 被 vl 约减到 2 时
   只检查了偶数 vd)。孪生条 `coral_vadd_group_alignment`(按有效 LMUL)
   proved——一对孪生把"设计检查的"和"标准要求的"分开了。
2. `coral_vill_rejects_arithmetic`(cycle 0)——decode 本地不拒 vill 下的
   算术指令。**语境注记(写作时必须带)**:系统级该承诺可能由 frontend
   的 vill trap 条件(RvvFrontEnd.sv:356)承接——"本地驳倒 + 承诺在别处
   discharge"本身就是本地边界验证揭示承诺归属的例子,不得直接写成 bug。

**环境**:decode 无 reset-contract(premises: 0),六条假设型条目作环境
约束——两条 refuted 都在这 6 条假设在场下成立。

**对论文该章的供词**:210 条本地 spec,只有本地写得出(66 万级词表在顶层
不存在);本地边界 + 导出环境使其以秒级/条独立可证;两条真发现其一为
预登记兑现。分母独立,永不并入芯片表。


### §十三补:两张拦截分类表的对账(验收员列联表,2026-08-03)

同一 66,152 行,工具词表(行)×网表物理分类(列),逐行交叉:

| 工具 \ 网表 | assign-1跳 | 穿逻辑 | 仅时序 | 不连 | 行合计 |
|---|---:|---:|---:|---:|---:|
| no port-binding relation | 3 | 29,237 | 23,826 | 3,250 | 56,316 |
| DISABLE-IFF-INCOMPATIBLE | 0 | 0 | 8,998 | 682 | 9,680 |
| NO-SAME-CYCLE-WITNESS | 0 | 0 | 144 | 0 | 144 |
| part arrived | 2 | 4 | 2 | 0 | 8 |
| **列合计** | **5** | **29,241** | **32,970** | **3,932** | **66,152** |

两个来源即此表的两个边际分布,分毫不差——**无冲突,层次不同**:工具的
σ 停在端口绑定,查无绑定即记"no port-binding relation",不问网表为何
送不到;卷宗把这团质量在物理层细分。

**引用规则(§七 红线追加):**
- 产物聚合行、每模块分解、分母 → 只引**工具词表**(transport.json +
  冻结优先级表可复算);
- 论文机制主张("为什么运输在此停下") → 只引**卷宗物理分类**(附其
  方法与 262,303/262,305 校验锚);
- 两表**永不相加、永不并列成一张表**。
- **引用陷阱(红线)**:工具的 COMPUTED-COMB=0 **不**意味着"组合逻辑
  从不拦截"——44.2% 的行被模块体内的穿逻辑拦下,只是 σ 从不往体内看,
  这些都落在 no-port-binding-relation 里。禁止任何"combinational
  rewriting never blocks us"式句子。
- 比例口径:按行 85.1%(56,316/66,152)、按被拒观察 95.2%——引用时
  必须带分母;"94.7%"一说无出处,作废。


### §十三补2:M2(锥吸收)侦察 memo(2026-08-03,只读;全文
scratchpad/through_logic_memo/MEMO.md)

**机制可行性**:自动机层几乎现成——substituteAtoms 的原子可替换为任意
表达式(BuechiMonitor.cpp:245-275),证书已导出完整表达式树;插入点在
carry() 的 fall-through(PropertyTransport.cpp:1612-1618)。真正的墙:
① round-trip 检查拒绝非符号替换(f 无逆,不能简单放宽)——吸收后的
性质是"重表达"不是"搬运",须新立 claim 类,不得混入 Tier-1 分母
(Agent.md 第 7 条);② 证书契约要从"位同一"改为"invar() 蕴含
S==f(x…)",推荐句法重派生(免解算器);③ 顺带发现自动机一处真 bug:
非符号替换时 next(S) 被映到当拍锥(M2 第一行要修的)。

**浅锥分布(coral 全体 29,245 条穿逻辑行,重建全网 270 万位后测):**

| 锥判定 | 行数 | 占比 |
|---|---:|---:|
| 可吸收,≤3 门 | **4** | 0.014% |
| 4–12 门可吸收 | 0 | — |
| 锥闭合于父侧时序状态(拒) | 17,324 | 59.2% |
| 锥触底于无驱动网(拒) | 11,916 | 40.7% |

甜点近乎为空:M2 全部收益 = coral Tier-1 94→98(整机唯一落点 10→7;
与 M1.5 并做 10→3)。rvv_idle 实为 2 门(归约+与),非卷宗所记 1 门,
已更正。

**论文机制主张就此定稿(§七 红线):**"拦住搬运的 44% 组合逻辑里,
59% 闭合于父侧寄存器状态"——**墙的本质是状态,不是改名**;搬运停下的
位置正是隔离验证该停的位置。禁写"组合改写可收复那 44%"(实测天花板
4/29,245=0.014%)。

**遗留追查(队列)**:40.7% "无驱动网触底"(11,916 行,1,014 模块)
成分未定——疑与 blackbox 原语/yosys 处理有关,也可能藏真悬空网
(async_frd_* 同类)。表征一次再定性。

**M1.5/M2 合并结论(供终拍)**:两者收益合计 coral +9、整机困局 10→3,
代价同源(证书形状、claim 词汇、三芯片重跑)。若做,交稿后一起做,
且**先拍证书契约裁定**(零代码、现在就可拍)。


## 十五、PLENA_full 通宵档开奖(2026-08-03,251m50s,exit 0,零崩溃)

**终表(570 Tier-1,对 verdicts.json 逐条核对):**

| 判决 | 条数 | 备注 |
|---|---:|---|
| proved | 15 | 均值 16.9s |
| refuted | 117 | 全带 trace,1:1 对号零孤儿 |
| bounded-clean | 0 | |
| unknown | 438 | assumed 213 + 整机跳过 93 + **唯一落点尝试全超时 92** + **内存爆 36**(全在 hbm_interface_init,32GB 不够)+ 子模块超时 4 |

**预言开奖——政策性结果:11 条冻结映射预言全部未获裁决。**
它们的唯一落点都是整机实例(σ 送不到任何子模块),W3 例外让它们都被
真尝试了,92 秒双引擎超时——"试了,预算内没搞定",无一证无一驳。
**站着的老预言兑现**:`isa_decode_v_ele_op_available` 在 decoder_init
**refuted**(cycle 1,复位前提在场,trace 在档)——V_PS_V/V_SHFT_V
被无条件译码,预测命中。

**116 条未预登记 refuted(待 triage,不得称 finding):**按实例聚族:
pipeline_control 25、decoder 18、两个 HBM 控制器 28、两个 tl_selector 18、
tl_master 7、instr_mem 6、scale_master 12、scale_buffer 2。78%(91/117)
倒在 cycle 1。**与 coral 伪反例类的结构差异**:复位契约确认到达全部 13
个涉事实例(trace 头逐一可见),tl_master 还吃到 5 条接死常量——所以
"完全自由初值"那类伪反例不该再是主因;主要嫌疑改为**子实例输入端无行为
假设**(PLENA 各实例除复位+接死外零条 usable assume,接口握手类性质的
对端行为无人担保)——即 coral capacity 案的同类。逐族机制裁定进行中。

**环境机制面全绿**:570/570 指纹非空;复位前提达 13 实例;tl_master
6 前提(复位+5 接死);trace 117 文件 3.1MB 双向对号。耗时:264 次真
尝试合计 235.7 分钟,墙钟 251.8 分钟,残差 ~16 分钟(启动/精化/写盘,
未逐项归因,如实记)。

**政策问题(待 Leiqi):**映射族 11 条在 PLENA 顶层结构性不可判
(σ 够不到 decoder,整机又太大)。选项:(a) 接受 unknown 如实写;
(b) 照 coral-decode 先例给 PLENA 立 **decoder 次级诊断边界**(译码器
局部 spec,预计秒级/条,映射预言在那里开奖)——decode 章的第二个
展品位,工作量=一份小 spec + 一次诊断跑。


### §十五补:PLENA 117 条驳倒的 triage 裁定(opus5-high,2026-08-03;
方法先过校准:vendored EBMC 直驱产物,decoder 19/19、pipeline 25/25、
tl_master 7/7、instr_mem 6/6 复现,反例逐位一致;23 次单条实验,全在预算内)

**总裁定:GENUINE 69 / ARTIFACT 31 / SPEC-ERROR 3 / UNDECIDED 14。**
69 条真驳倒收敛为 **8 个根因**(论文引用 8,不引 69):

| # | 根因 | 行数 | 置信 |
|---|---|---:|---|
| R1 | decoder.sv:224 时序块**无复位臂**,decode_stage_op 上电任意且任意长复位不清 | 14 | 高(双向实验:钉住 bundle 后 12 条转干净) |
| R2 | pipeline_control.sv:178-226 复位臂漏五个 OP_BUNDLE 寄存器 | 15 | 高(同法,钉住后 15 条全干净) |
| R3 | tl_master 从不驱动 host_c_valid/host_e_valid,无驱动网一路穿到**芯片全部五个 TileLink C/E 通道 valid 引脚** | 32 | 高 |
| R4 | tl_master 从不驱动 host_a.corrupt——每个 A 载荷一位空洞 | 2 | 高 |
| **R5** | **取指发的是 PutFullData(写)不是 Get(读)**:next_a_opcode 组合默认值在 SEND_RREQ 态被采用(tl_master.sv:149-150/176),复位按住+钉起点下确定性复现,cycle 4 发 opcode=000、地址=0 的写请求 | 2 | 高(实测) |
| R6 | V_PS_V/V_SHFT_V 无条件译码(单元被 ifdef 掉)——**预登记预言在反事实下重立**:战役 trace 实为 R1 伪证,§十五"预测命中"当时证据不支持,已由"2 拍复位+钉 bundle 仍驳,t6 V_PS_V→t8 v_ele_op=7"补上 | 1 | 高 |
| R7 | system_stall 晚锁一拍,BREAK 后在途指令仍发射 | 1 | 中高 |
| R8 | register_slice.sv:87 data_in_ready 无复位项 | 2 | 高 |

**SPEC-ERROR 3 条**(isa_decode_{scalar,vector,vector_red}_alone):RTL
**带注释地故意**共发 LD_OUT_FP(decoder.sv:301-302/320-321,归约结果落
标量 FP 寄存器)——"alone"族过度声明。建议:豁免 LD_OUT_FP 伴随而非
记 finding,**待 Leiqi 裁定**。

**ARTIFACT 31 条的缺失假设清单**(未来裁定的输入,全文见 triage 报告):
pipeline 10(八条 decode 侧孪生 spec 从未写 + fixed_addr_1/2 范围事实——
后者是**真正的新接口事实**,标量地址通路零 spec);tl_selector 18(零
状态 mux,九条边界事实需在 device 侧重述,兄弟 tl_adapter/tl_master
担保——对照组:同性质在父级 proved、在子级驳,教科书级伪证);
tl_master/scale_master 3(fetch_data_ready 复位期为低,父 FSM 已担保:
同条在父级 proved 到 k=12)。

**UNDECIDED 14**:2 条 scale_master 握手(一次 write_en 稳定性 assume
即决,若仍驳=R9 真 TileLink 违例);12 条 HBM 控制器行(36 次内存爆
所在地,triage 拒烧 32GB,各一次有界观测 adapter A 载荷即决)。

**initial 块问题:零牵涉**(两个 regfile 上电块无反例经过;第三个是
综合 ROM 常量)。D1/A1 之辨本轮未被触发。

**顺带两个产物缺陷(工具 bug,(!!rstn) 同类,修复 job 已发):**
① `(expr >> N)[2:0]` 位选加括号表达式,EBMC 拒收——应打印
`host_a_o[180:178]`;② `32'hs121` 非法字面量(tl_selector 产物);
③ 次要:tl_pkg::* 与 $unit:: 引用共存无法单趟解析。decoder 与
pipeline_control 产物无需修补即可编译。


## 十六(前置)、免证明重生成 ×3(2026-08-03,新二进制:过滤+打印修复)

- **tinytpu(0.7s)/coral(2m12s):判决 100% 回放,零退休**;抽查三处
  campaign 判决(coral reset 驳倒、tinytpu 六证明)原样在档。
- **过滤首秀全绿**:coral 66,152(0 逐列)、tinytpu 1,497(4 逐列)、
  PLENA 755,834(4 逐列)——汇总行三段式数字逐一自洽。
- **打印修复生效**:三类非法形态(`32'hs121`、`)[`、`$past()[0]`)在
  245 个现格式产物中**零残留**;唯一解析失败类 = 8 个包引用产物
  (`tl_pkg::`,待词汇裁定)。
- **诚实的连带(指纹履职,非 bug)**:那 8 个实例的打印文本变化令
  **72 条旧判决(13 proved + 59 refuted)按 FIX-7 退休**,产物如实标
  "环境/文本已变,不回放"。**补跑一次 PLENA PROVE 以重判这 72 条**
  (其余 498 回放)已发车;补跑对表后 §十五 数字方为现行产物数字。


## 十六、证明战役汇总(2026-08-03 收摊;下列数字为现行产物数字,论文只引本节)

**补跑对表(253m25s,exit 0):**570 条判决与战役表**逐格零偏差**
(15/117/0/438,unknown 五类子项 213/93/92/36/4 全同);产物 proof 行
与判决库计数**相等**(15/117/438,此前重生成的 2/58/510 缺口消失);
trace 117 双向 1:1;解析扫描 245 个现格式产物**仅剩 8 个包引用失败**
(待词汇裁定),coral/tinytpu 100% 干净。**诚实限制**:那 72 条被退休
判决的**逐条旧文本不可复原**(log/Result 不入版本库,旧 verdicts.json
已就地覆盖),只能核到族级与总量——已全部核对相等。

### 三芯片主表(分母独立,永不相加)

| | intents | Tier-1 落点 | proved | refuted | bounded-clean | unknown |
|---|---:|---:|---:|---:|---:|---:|
| PLENA_full | 203 | 570 | 15 | 117 | 0 | 438 |
| coral-npu | 52 | 94 | 3 | 12 | 4 | 75 |
| tiny-tpu | 21 | 55 | 6 | 0 | 0 | 49 |

**unknown 逐格有因**(三芯片合计 562):assumed-elsewhere 273、整机跳过
131、整机唯一落点真尝试超时 103、内存上限 36、子模块超时 19。

### 本地边界表(独立分母,evaluation 单独一章)

| | intents | Tier-1 | proved | refuted | unknown |
|---|---:|---:|---:|---:|---:|
| coral decode(次级诊断) | 210 | 210 | 202 | 2 | 6 |

映射族 **189/189 全证**(k=10,7.2–9.6s/条)。

### 结果侧的三句话(论文可引)

1. **搬得动**:边界 spec 机器搬到各模块(203→570、52→94、21→55),
   搬不动处逐条给出停因;停因分布(§十三 列联表)显示墙是**闭合于
   状态的逻辑**(44% 中的 59%)与时序边(50%),即隔离验证应停之处。
2. **判得出**:合计 **226 proved / 131 refuted / 4 bounded-clean**
   (含 decode 边界);refuted 全部带从复位可达的反例 trace。
3. **站得住**:环境由边界复位契约 + 父级逻辑**机器导出**(构造上不会
   错),伪反例经 triage 清零或归因;PLENA 117 条 refuted 经审计收敛为
   **8 个根因**(GENUINE 69 / ARTIFACT 31 / SPEC-ERROR 3 / UNDECIDED 14),
   其中"取指发写不发读"为重磅设计发现。

### 战役成本画像(论文可引的可行性证据)

TinyTPU 10m49s、coral 34m07s、PLENA_full 253m25s(串行,单机);
每次尝试预算 60s 归纳 + 30s BMC 侦察 + 32GB。证明类均值:decode 9.2s、
coral 9.1s、PLENA 16.9s;驳倒类更快(6.9–18.0s)。**贵的是查不出来的
那些**(超时档 90.5s 饱和),而非判得出的那些。


### §十六补:14 条 UNDECIDED 全部了结(2026-08-03,21 次 EBMC,≤15s/≤2.6GB,零 OOM)

**结果:GENUINE 12 / ARTIFACT 2**;新增 R9/R10/R11 三个根因,R8 由 2 行
扩到 6 行,R5 范围更正(不止操作码与地址,**每次写的首拍数据也是 0**),
另收两个无行缺陷。校准先行:两个 HBM 控制器各 24/24 行复现战役判决。

| # | 新增/变更根因 | 行 |
|---|---|---:|
| R9 | tl_master.sv:189 `host_a_valid = write_en`:**已发出的 A 请求在握手前被撤回**(write_en 掉)。生产者(fp_2_mx_* 转换流水)**根本没有反压端口**,控制器的 hbm_write_ready 也从未接回去 | 2 |
| R10 | `hbm_scale_write_mask` 在两个双精度控制器里**声明后从未赋值** → scale A 通道 mask 字段悬空(单精度版本有赋值) | 2 |
| R11 | 零状态 tl_selector 被 `recorded_precision_select` **在 A 事务进行中切换**;hbm_sys.sv:141-197 逐指令解码 precision_select,与未完成握手**零联锁** | 2 |
| R8 | register_slice.sv:87 data_in_ready 无复位项(复位期为高) | 2→**6** |
| R5 | next_a_opcode/next_addr/**next_wdata** 皆为组合默认值 | 范围更正 |

**判别力示例(为何算真)**:R9 的判定只靠一条假设开关——加
`write_en && !ready |=> write_en` 即 bounded-clean(双胞胎皆然),不加即
确定性反例;而该假设**在父 RTL 里无人担保**。R4 的老问题也有了答案:
**tl_adapter 不修复 corrupt 位**(元素路 upsizer 是 `a_corrupt_q | host_a.corrupt`,
悬空位照样穿过);pay_* 反例逐位定位到 corrupt(bit16)、mask[1](bit18)、
data[121]。

**两个无行设计缺陷**:(D-a) 矩阵 HBM 控制器整条写通路
(hbm_write_en/waddr/write_ready/write_*)在 hbm_sys.sv **完全未连接**
(netlist 端口表亦无)——实例化了但是死的;(D-b) 双精度控制器的
hbm_high/low_precision_write_en **无复位臂**(R1 族,潜伏)。

**对 §十五补的更正**:那里把两条 `rst_*_scl_d_rdy` 判为 ARTIFACT(理由:
父 FSM 担保、父级 proved 到 k=12)。证据不支持——**同一性质在父级(两个
HBM 控制器)与兄弟 register_slice 上均被驳**,链条终点是 register_slice.sv:87
无复位。此二行改判 **R8/GENUINE**。第三条 `rst_instr_d_rdy` 的父级是
60s 超时而非证明,该理由同样需重核(本轮未测)。

**诚实限制**:本轮"干净"皆为**有界**(bound 8/12),非归纳证明(EBMC 对
该性质形状拒绝 k-induction 且会丢弃假设);反事实复位钉在 0–1 拍;
a_psel/a_addr_pin 是诊断用强钉,非提议的环境事实;GENUINE 裁定在**模块
边界**上确定性成立并证明父 RTL 缺该接口事实,**未**证明整芯片可达
(相应整机落点正是 36 条 32GB 内存爆之列,本轮未碰)。


## 十七、PLENA decoder 支撑边界(2026-08-04,52 条映射全数重述;诊断跑
8m03s,产物/账目独立于芯片表)

**可行性主张落地**:同样的 11 条预言性质,芯片顶层 92s 双引擎超时无判决;
decoder 边界上每条 **9 秒出判**(52 次尝试均值 9.07s,峰值内存 3.6GB,
预算用量 15%/11%)。运输 55/55 round-trip 零阻塞(本地边界的定义)。

**开奖的诚实结论:11 条未按字面获裁**。对照组(41 条静态阅读认为映射
正确的条目)与预言组**一起全驳**——说明忠实边界下驳倒不具区分度。
反事实阶梯(复位脉冲/禁停顿/修 R1,五档)后仍 45 条驳:残余机制是
**丢指令冒险**(decoder.sv:190-196 前一 bundle 为向量时插入第三操作数
停顿,:225 在 read_instr 低时覆写 bundle——已锁存的指令被丢弃),而
边界上没有"instruction_from_imem 是 pc 处的字、被接受前保持"这条
**取指侧环境契约**;该契约是父级事实、**无设计声明**,按铁律§3 与
「不为凑证明发明约束」裁定,**不写**,于是驳倒不可归因于映射本身。

**但 trace 内容逐条机器见证了 11 条预言的机制**(反事实 E 档下,原始
114 位 bundle 逐字段解码):M_TMM/M_TMV 被接受、标转置、**m_op=0 什么
都不命令**(同 trace 中 M_MM→5、M_MV→1 对照);转置位仅 M_TMM 置位;
五条 _VF/归约全部 **s_fp=9=LD_OUT_FP**(条目要求 0);H_* 三条 funct1
不被编码约束(5→h_op=0、1→2、0→1)。**预言机制全部坐实,裁决方式待
Leiqi(新增待裁 ⑨)**:(a) 论文按"trace 级机制见证"表述,不称
refuted;(b) 授权一类**披露的诊断假设**(不入 benchmark,表内标明
"诊断环境下");(c) 全部留 unknown。

**⑦ 的新证据**:§四(c) 五条与 §十五补 三条 SPEC-ERROR 是**同一现象**
(RTL 带注释共发 LD_OUT_FP)——一次裁定应覆盖八条,不算五个新发现。

**并发说明**:⑤ 缺失假设轮在同一时段向 plena_spec.sv 添加 10 条
(其重推将修复 table.md 的临时不一致);decoder 文件与之不相交。
decode_spec.sv + config.mk(注释段,非注释字节不变)未提交,待审。


### §十七补:decoder 边界 52/52 refuted 的可能性清单(裁定 ⑨,Leiqi
2026-08-04:「refuted 也是好结果,几种可能性都列进 report,论文诚实就好」)

对"忠实边界下 52 条(含对照组)全驳"这一事实,以下读法**同时为真或
互不排斥**,论文按此诚实陈述、不选边:

1. **模块单体的真实陈述**:驳倒忠实刻画了"译码器自身不担保映射"——
   它依赖取指侧保持指令字稳定;字被换即丢弃在途指令(decoder.sv:190-196
   + :225 的覆写路径是真实可达行为)。此读法下 refuted 是**承诺归属
   发现**:映射承诺由译码器与取指环境**共同**兑现,与 coral 的
   vill-由-frontend-承接同型。
2. **环境契约存在但无文档**:物理上指令存储器可能确实保持该字,但
   设计任何声明都没写这句话;按铁律与「不为凑证明发明约束」裁定,
   我们不写它,于是"契约在场时 41 条对照转 proved、11 条预言按机制
   倒下"只是**未运行的预期**,不作断言。
3. **11 条预言的机制独立于读法成立**:诊断环境下的反例波形逐条比特级
   见证(m_op=0 静默丢弃、s_fp=LD_OUT_FP 伴随、funct1 不受约束),
   写作时以"机制经反例波形见证"表述,证据为 trace 存档
   (scratchpad/plena_decode_diag/,择要归档入 docs/diagnostics/)。
4. **诚实余量**:不排除取指契约之外还有未识别的环境缺口参与其中;
   本轮反事实只钉了复位/停顿/R1 三因素。

**论文写法(§七 红线追加)**:decoder 边界表照实给 52/52 refuted,配
上述四条读法;禁止"11/11 预言命中"式表述;"9 秒/条 vs 顶层 92 秒
超时"的可行性对照不受本裁定影响,照常引用。


### 裁定 ⑦(Leiqi 2026-08-04):LD_OUT_FP 八条 = 保留 + 增孪生,立为 case study

8 条过严原文**一字不动保留**(refuted 判决留档),**另增 8 条改准孪生**
(豁免 LD_OUT_FP 法定伴随,预期 proved)。论文以成对形式立 case study:
**工具作为 spec 调试器**——驳倒过严 spec → 循反例波形查 RTL → 发现带
注释的设计意图 → 改准后证过。与 coral 的 vadd_group_alignment 孪生对
(架构 vs 有效 LMUL)构成同型的第二例。实施排在 ⑤ 缺失假设轮落地之后
(同文件,避免并发编辑);孪生的出处块引 decoder.sv:301-302/320-321
的设计注释,semantic_subclass 与原条目同,restatement 注记。


### 裁定 ⑧(Leiqi 2026-08-04):reset_contract* 前缀的 assert = 硬错误

保留前缀出现在 assert 上直接拒跑(该前缀无任何合法 assert 用法,零误伤
面);"断言被授予为前提"是能让假证明入表的错误类,配最硬闸门。原
响亮警告升级为 error + 非零退出;单元语料补两向已知答案(误标拒跑、
正常 assume 照常)。实施与 ⑥(包引用头注)、⑦(八条孪生)并批,排在
⑤ 落地后。


## 十八、缺失假设轮(裁定 ⑤ 执行,2026-08-04;spec +10 条,PLENA 重推
255m18s,零错误;基线已存档后对比)

**写了什么**:8 条 decode 孪生(各承袭其 exe 级兄弟的承诺与出处,重述
注记 + 预登记"decoder 处被驳是关于硬件的回答");2 条标量地址范围
(出处 = configuration.svh:23/25 声明的 SRAM 深度 1024;生产者与消费者
同一网,**一网一条**,避免 brk_sticky 式重复)。**没写什么(机制发现
替代)**:tl_selector 的 18 条——记录不支持"兄弟断言可搬"前提(六个
tl_adapter 因 rst_ni 极性 DISABLE-IFF 全拒,元素 tl_master 零到达;
选择器输出是寄存 mux,真逻辑,归 M2 锥吸收议题);rst_instr_d_rdy(即 fetch_data_ready 一案)——其"父级已证"依据在记录里站不住(instr_mem 处实为 60s 超时),且分类
本身正确(tl_master 无门控直驱,R8 同形)。

**重推开奖:**
- **31 条旧"伪证"零换类**;其中 **10 条 pipeline_control 在 28 条假设
  (缺失事实全部到位)下依然被驳**,反例位置变动但不消失(5 后移、4 不动、1 前移;实测)
  ——**§十五补 对这十条的 ARTIFACT 裁定不成立**,残余真凶 = R2(五个
  OP_BUNDLE 寄存器无复位臂)。待 triage 正式改判。
- **10 条新驳,全部来自新条目**:8 条 decode 孪生(cycle 1,R1 族,
  预登记内);**2 条标量地址(cycle 4/9,25 条环境约束在场)——
  scalar_machine 首次被驳,新候选根因:标量地址通路对声明的 1024 深度
  零执行**。待 triage。
- 表:PLENA **213 intents / 600 Tier-1 / 15 proved / 127 refuted /
  458 unknown**(coral/tinytpu 未重跑不变);127 traces 1:1。
- 诚实限制:与 decoder 诊断同机并发,255m18s 非独占计时;campaign 基线
  已先存档(assume_round/baseline/)后对比。


### §十八补:验收确认(2026-08-04)

- A(假设轮 10 条)COMMIT-READY:插入唯一、8 条孪生逐字节精确重述、
  1024 声明属实、"一网一条"论证被 plena.sv:218-219 坐实;基线对比
  **比声称更强**:570 条共享行**零换类零改动**,+30 行全部新增。
  一处如实缺口:两条标量地址条目未带预登记注记——而它们恰是产出新
  嫌疑的两条(§四 纪律上不完美,§十八 未作反向声称,记录在案)。
- **§十五补 的 ARTIFACT-31 三条腿全部被记录否定**(验收独立复核):
  ① tl_adapter 六实例 1284 行全 blocked(rst_ni 极性致 DISABLE-IFF,
  188/214 条),"兄弟担保"无据;② hs_m_ele_a 在选择器落的是它**驱动**
  的输出,义务不可转前提;③ "父级 proved 到 k=12"实为 60s 超时。
  待 triage_r2 出对应改判后,GENUINE/ARTIFACT 总量正式重算。


## 十九、triage_r2:三问全决(2026-08-04;20 次 EBMC,BMC 逐条交叉验证,
校准先行,快照留档 scratchpad/triage_r2/)

**问1 —— 10 条 pipeline 改判确认:GENUINE/R2。**单一反事实(五个无复位
OP_BUNDLE 寄存器钉安静包)使十条**全部**转 bounded-clean(bound 12 逐条,
bound 20 联合基例干净);非空性探针确认钉住的环境仍在跑真指令。
**R2 行数 15→25**,覆盖 pipeline_control 全部驳倒。**双重归因披露**
(引用 R2 改判时必须携带):其环境中 28 条假设有 10 条在各自实例被驳
(8→R13/R14、2→R12),故这十条在边界上归 R2、在芯片层还叠加上游缺陷;
isa_addr1/2_in_range 双重归因(边界 R2、上游 R12)。

**问2 —— 8 条 decode 孪生:非 R1,两个新根因。**R1 修复反事实
(rst 及次拍钉安静)下八条**全部仍驳**:
- **R13(4 行)**:decoder.sv:252-259 在指令类型守卫**之外**解码
  v_broadcast_en/m_transposed_read/gp_* 选择子,INVALID_TYPE 臂
  (:520-534)只清六个 op 字段从不清它们——陈旧/不可归类的字仍发出
  广播旗、转置旗、目的寄存器。注:C_SET_V_MASK_REG/C_LOOP_START/
  C_LOOP_END 三个已声明 opcode 未列入类型 case,构造性落入 INVALID_TYPE。
- **R14(4 行)**:第三操作数停顿包停掉全部 op 字段却把
  update_m/v_waddr 放行(:243-244)——全停包携带写回请求;m 侧另有
  :190-196 不完整 always_comb 推断出的**无复位锁存器**(trace 出现
  任何显式赋值都给不出的值;netlist 级确认待一次 grep,中高置信)。
- **⑦ 重叠清单:空**——八条孪生无一搭 LD_OUT_FP 便车(逐谓词核对),
  case study 维持原 8 条。
- 方法披露:首轮反事实因 EBMC 对 `|=>` 假设报 UNSUPPORTED **静默丢弃**
  而作废重做(§十六补 隐患复现);**工具侧待办**:UNSUPPORTED 假设应
  中止而非继续(对驳倒方向是能造假反例的坑);连带核查我们监视器
  合取路径无同类丢弃。
**問3 —— 标量地址:GENUINE/R12 确认,高置信。**决定性反事实禁掉唯一
自由内存路径(LD_INT),从全零复位态出发,LUI/ADD/SUB/ADDI 纯算术
搭出 0x800 与 0xFF02F3E8,PASS_ADDR_2 直接交付流水线——地址算术与
声明的 1024 深度之间**零钳位**;下游按截位消费(scalar_machine.sv:
121-122 取低位),即地址混叠。"程序保证地址在界内"是软件/编译器
契约、无设计声明,按铁律不写——驳倒作为设计发现成立。如实披露:
同端口还馈 512 深 FP SRAM 与 32 深 INT SRAM,1024 是诸界中最松者,
条目取最弱必要条件,保守无误。

**根因表 11→14(R12/R13/R14 新增,R2 扩容);总量重算(分母 127):
GENUINE 103 / ARTIFACT 21 / SPEC-ERROR 3 / UNDECIDED 0。**
**发表前置(队列)**:①根因行合计 99 vs GENUINE 103 的 4 行缺口
(继承自 §十六补 家族级记账),一次对账关闭前**两数不得并排发表**;
②rst_instr_d_rdy 一条(现挂 ARTIFACT,证据倾向 GENUINE/R8)欠一次
反事实;③R14 锁存器的 netlist 级确认(一次 grep)。


### §十九补:三件清账(triage_r3,2026-08-04;6 次 EBMC,最长 42s)

**① 4 行缺口关闭**:§十六补 家族级 12 行逐行归因完成(A 通道字段图从
端口宽度解出,首败位判主因):R4 2→**3**、R9 2→**4**、R11 2→**3**;
根因行合计 = GENUINE = **103**,127 分母程序化验证为精确划分。R13/R14
的 4+4 划分由位图导出(bit1/bit0 = update_m/v_waddr)非推测。
**② rst_instr_d_rdy:维持 ARTIFACT,论据更换**——tl_master 边界上该
义务落在自由输入端口,模块内无物可兑现,反事实退化(如实披露);
决定性的是父级:instr_mem 状态机复位归 IDLE、fetch_data_ready 默认 0
仅 FETCH_WAIT 拉高,**自由复位下 bound 8 有界干净(42s)**——"父级
proved 到 k=12"一说全账本作废,以此代之。副产品:campaign 该行的
60s 超时属预算假象,朴素 BMC bound 8 即决。
**同一检验翻出对面两行**:矩阵控制器的 rst_m_ele/scl_d_rdy 两行,链条
端点(prefetch_scale_buffer 即 register_slice)在钉死复位下**确定性
被驳**(data_in_ready 复位期为 1)——同一根网在端点与兄弟处 GENUINE、
中间却挂 ARTIFACT,不自洽。**待 Leiqi 拍**:两行改判 GENUINE/R8
(R8→8,总量变 105/19/3);拍前账本维持 103/21/3。
**③ R14 措辞修正(netlist 已证)**:非 $dlatch——yosys 把 RTL 锁存器
渲染成**自馈组合 mux**(`x = cond ? x : 0` 的 wire 环),保持窗内值仅由
x=x 方程"固定",这正是 trace 出现任何显式赋值都给不出的值的原因。
**④ 图示纪律**:14 份存档 trace 有 6 份 rst 在后果拍升高(产物的
disable iff 编码按前件拍采样,严格 SVA 会中止之)——论文配图从其余
8 份里选;所有裁定不依赖这 6 帧。


## 二十、2026-08-04 收官记(裁定九连全部执行完毕)

- ⑥⑦⑧ 批入库:前置声明块(推导式,含加载顺序法理)、16 条 LD_OUT_FP
  对(孪生豁免精确到一字符)、保留前缀硬错误(双子命令、零残留拒跑)。
  检查套件 626 项全绿。
- **⑦ 案例研究的账本口径(验收员逐位核定)**:五条 decoder 孪生仍驳,
  伴随模式本身在各 trace 早期帧**独立见证为正确**;败因是丢指令冒险
  (5 条中 3 条清空包、2 条他人包——同一冒险两种面相),边界在此非
  判决性(§十七 可能性清单口径)。顶层 3 条孪生待下次战役开奖。
- **队列(小,不急)**:⑥ 两个语料缺口(packages-first 顺序的解析
  见证、.svh 分支);campaign 中 instr_mem 超时行属预算假象(BMC
  bound 8 即决)的口径修正随下次跑;矩阵控制器两条 d_rdy 改判待
  Leiqi(103/21/3 → 105/19/3);519,781 轶闻处置待拍。
- 当前 PLENA 终态:213 intents / 600 Tier-1;127 refuted =
  **GENUINE 103 / ARTIFACT 21 / SPEC-ERROR 3 / UNDECIDED 0**,根因 14;
  下次战役跑(数字冻结跑)将吸收:16 条对的开奖、127→? 的孪生效应、
  d_rdy 改判(若批)。


### 终拍三件(Leiqi 2026-08-04)

1. **d_rdy 两行改判获批**:rst_m_ele_d_rdy / rst_m_scl_d_rdy @
   matrix_hbm_controller_init → **GENUINE/R8**(链条端点与兄弟一致)。
   **R8:6→8;PLENA 总账定格 GENUINE 105 / ARTIFACT 19 / SPEC-ERROR 3
   / UNDECIDED 0(分母 127);根因 14。**§十九/§十九补 的 103/21/3
   自本条起被本表取代。剩余 ARTIFACT 19 = tl_selector 18 +
   rst_instr_d_rdy 1。
2. **519,781 轶闻删除**:BENCHMARK.md 改写为不引作废数字的教训句。
3. **17vs9 移出实验侧**:纯论文措辞问题,不影响任何实验数字;归
   Leiqi 与导师,本账本不再跟踪。

**至此实验侧决定清单清零。**下一次动数字 = 数字冻结跑(吸收 16 条对
开奖、d_rdy 改判入判决库、若干口径修正)。

## Thirty-six. Unified result writer and fused lowering (2026-08-23)

The transport command now writes the unified Result/<bench>/ layout when
given --result-layout: products/, tier2/, native by-verdict/, README.md, and
a consflow-result/1 manifest. On a clean target, the legacy
Result/<bench>Spec path is a one-release symlink to products/; an existing
frozen legacy directory is preserved under the read-only rule. The by-verdict writer receives the
in-memory verdict map; a run without --prove renders unattempted rather than
unknown. The A3 test loads the reference source at commit `3d6d5ce` directly
from Git, materializes it only under `build/`, and passes `diff -r` against
the native view for all three frozen ledgers without changing their watched
products or verdict records.

Semantic lowering is fused as an opt-in transport edge. With --lower, a
blocked downstream route can be resumed only through a supported
combinational identity cone after the vendored ConsFlow Python driver obtains
the relation from ConsFlow's symbolic evaluator and records a cvc5-proved
consflow-lowering/2 obligation. The C++ seam captures driver stderr under
`log/<bench>/.lowering-work/` and includes its first line in a refused
route's reason. The generated property remains
subject to ordinary ownership, premise, round-trip, and proof rules. Failed,
partial, sequential, over-cap, unchecked, and refuted lowerings remain
blocked. The seam evidence is log/<bench>/lowering.json plus lowered edge
records in transport.json; verdict records and rendered views carry route
and evidence-origin provenance. The public ConsFlow demo is available as
veval lower; `veval lower --top MODULE DECODER.sv` checks a standalone direct
decoder cone and emits the same null-instance record. `veval explain
<property>` prints its lowering chain.

The vendored upstream unit suite retains its missing-fixture baseline (20
failed, 75 passed, 18 skipped, 58 errors); lower-test prints and pins that
baseline separately before the seam checks. The negative control injects a
false emitted target rather than a false source predicate: under the stated
implication, a false source antecedent would be vacuous and cannot refute the
obligation. No frozen benchmark campaign was run for B3/B4: the campaign
byte-comparison and recovery measurement remain lead-scheduled under L4.

**冻结窗清单追加(2026-08-04,四案证据链核对时发现)**:coral 12 条
refuted 无 trace 文件(判决早于 trace 功能,FIX-7 回放不重试故永不补)。
补法二选一:一次 coral 强制重判(~35 min,新 --log)或工具加"驳倒判决
缺 trace 即重试"规则。列冻结跑同批;案例①的唯一缺口。

## 二十一、产物目录分层(2026-08-05)

裁定(Leiqi):Tier-1 与 Tier-2 不再混放——`Result/<bench>Spec/` 根目录只放
`*_spec.sv`,全部 `*_notes.md` 移入 `Tier2/` 子目录(实测混放时 PLENA_full
215 个 spec 淹在 3940 个 notes 里)。纯布局改动:三类 tier2 计数、headline
口径逐字节不变(验收员用 HEAD 与新二进制在 20 个单元语料上对账,62/62 产物
除约定指针改写外零差异)。陈旧清扫扫两层且根目录残留旧 notes 计入 stale 自动
迁移;二次运行逐字节一致且 stale=0;对抗检查(外来文件入 Tier2/、外来子目录、
模块名恰为 Tier2)全部拒绝或无冲突。现有六个 Result 目录已机械搬移
(coral 1304 / PLENA_full 3940 / tiny-tpu 89,逐一核数)。开发与验收背对背
(dev + 独立验收 COMMIT-READY);验收顺手把 concat_m1_check.py:23-25 与
test_property_transport.cpp:1064 的历史中文注释按"触碰即转英文"转换。
非阻塞遗留:根目录若有恰名为 `Tier2` 的普通文件,守卫容忍后在 create_directories
处以原始 filesystem 错误退出(非零退出、无静默错产物)——记队列待加一行拒绝文案。

## 二十二、讨账机制落地(2026-08-06)

施工单 1 号完工。三件:①`log/<BENCH>/discharge.json`——每条被用作前提的
assume 副本一条记录(消费实例、同名 assert 落点及判决、四分类
host-promise/proved/refuted/undecided,优先级 refuted>proved>undecided,
bounded-clean 不升格);②产物 assume 行回填四种句式(trusted host promise /
trusted author's assumption / undecided at X / discharged at X: proved|REFUTED
(+N more sites));③判决新增 additive 字段 premise_tier 三档
(unconditional / conditional-refuted / conditional-undecided),指纹与退休
零接触。守卫:内部驱动的作者 assume 响亮披露(裁定 2026-08-06:工具完全
信任用户 spec——不报错不翻转,仅把信任对象写对)。

验收(独立,盲测对抗):COMMIT-READY 零阻塞。要点:与 HEAD 二进制在
29 语料×两模式全 diff,唯一变化=新文件+additive 字段+88 行 assume 句式;
伪造判决重生成跟随 verdicts.json 无缓存;多消费者同担保三处齐印 REFUTED
(blackbox_unit 现成例:被驳担保正被三实例享用——机制第一天即见效);
套件 4/4、72/72、823/823(+83)、84/84。非阻塞已知项:plain 重生成后
verdicts.json 内 premise_tier 可能陈旧于 discharge.json(discharge.json
恒新鲜,--prove 时二者一致)——文档事项,记此为准。

### §二十二补:coral 重判预登记(2026-08-06,写于开跑之前)

目的:补采 12 条 refuted 的 trace(冻结清单项)+ 首次产出 coral 的
discharge.json/premise_tier。方法:旧 log 与产物整目录归档,全新 --log
从零重判(新二进制 48d3005)。预期:①94 落地逐条状态与归档战役零差
(3 proved / 4 bounded-clean / 12 refuted / 75 unknown);②12 条 refuted
全部带 trace 文件;③discharge.json 与 premise_tier 首次生成;
④耗时 ~35 分钟量级。任何偏差如实入账,不得迁就预期。

### §二十二补·开奖(2026-08-06 17:4x,run 后即记)

预登记 4/4 全中:94 落地与归档逐条零差(3/4/12/75);**12/12 refuted 带
trace——coral trace 缺口关闭**;discharge.json/premise_tier 首次产出,
19 条已决全部 unconditional。耗时约 35 分钟,DONE-EXIT=0。

**守卫首日发现**:coral 4 条作者 assume(offer_persists / payload_stable /
vadd_group_alignment_arch / scalar_operand_supplied,各 2 落点共 8 记录)
被标 internally_driven——它们是以核心可见状态为条件的主机承诺(ready、
vlmul 等核心驱动信号入了读集)。合法惯用形态、信任不变、产物句式已按裁定
印 trusted (author's assumption);但"作者 assume 只读芯片输入"的旧说法
不成立,以本记录为准。PLENA 侧同类核查待其下次重跑(其 discharge.json
尚未生成)。

## 二十三、coral 12 条裁定提案(2026-08-06,triage_coral_r1,待 Leiqi 终裁)

分割:**GENUINE 11 / ARTIFACT 1 / SPEC-ERROR 0 / UNDECIDED 0**(=12,
预登记 11 条全数确认)。根因四个(C 系列,与 PLENA R 系列独立):
- **C1** trap 只看 vill 不看 vstart(RvvFrontEnd.sv:356-357;vstart 全文件
  仅 :144 一处读、不门控任何东西;后端 trap 输入接 0,RvvCore.sv:231-235
  堵死"以后再 trap"读法)→ 9 条 vstart 家族;
- **C2** vill 路径只清 vl(RvvFrontEnd.sv:240-242),vtype 其余字段保留
  被拒编码 → vill_zeroes_vtype(与 C3 双重归因,已披露);
- **C3** lmul_orig 无复位臂(RvvFrontEnd.sv:326-347;网表 design.v:3687
  仅 if(rstn) 无 else)——未复位触发器直达芯片输出;CF-3 钉初值后仍驳,
  证 C2 独立成立;
- **C4** inst_ready_o 纯组合无 rstn 项(RvvFrontEnd.sv:107-111,直连
  RvvCore.sv:116)而 valid_inst_q 有复位 → 复位期指令被丢弃非延迟
  → reset_no_inst_accept。
反事实 8 个全部先预登记后开跑,全中;**CF-1 把 §十一补 的 4 位下溢猜想
trace 级坐实**(queue_capacity_i=0 时 valid_inst_count_q=4 → 
queue_capacity_o=12;§十二悬案可关)。

**两件待办**:①reset_no_inst_accept 的归档 trace 是弱证据(复位在后件拍
已释放,即 §十九补④ 在 PLENA 图表中排除的形态);判 GENUINE 依据的是
CF-2(两拍 rstn=0 的实测反例)。|=> 后件越过 held-in-reset 一拍的措辞
问题提请 Leiqi 按 E5 口径定夺,论文引用暂用 CF-2 证据。
②**W2b 本次 run 未向任何 coral 实例喂钳位前提**(trace 头/run log/产物
三方确认),而 RvvCore.sv:136-142 的钳位在网表中呈已识别形状、单元语料
同形状通过——capacity 之为 ARTIFACT 全系于此。工具侧疑点,列队调查
(真实网表上的 W2b 识别为何未触发);注意归档旧 run 状态与本次零差,
故旧 run 同样未喂——非本次二进制的回归。

### §二十三补:tiny-tpu 加预算重试预登记(2026-08-06,写于开跑之前)

目的:6 条模块级超时(60s)换 600s 预算重试。方法:旧 log/产物归档,
全新 --log 从零重判(PROVE_TIMEOUT=600)。预期:①非超时条目状态与
归档零差(6 proved 副本/0 refuted 不变);②6 条超时各自三种可能——转
proved(收获)/转 refuted(更大收获,tpu 首次发现)/仍超时(如实入账);
③整机唯一落点条目同样 600s 真试一次;④discharge.json/premise_tier
首次产出。偏差如实入账。

## 二十四、W2b 钳位识别深度错配修复(2026-08-06 夜)

§二十三 待办②的答案。病根:clampBound 对钳位另一臂做全深度解析
(resolved,穿过兄弟实例输出端口与内部位选),而比较操作数在最后一个
名字处停(canonicalSignal)——两个代表永不相等,真钳位被拒。旧单元语料
抄了网表字句、没抄出身(自由输入无定义可追),故一直全绿。修法:信号臂
不再解析,与比较操作数同深度规范化;常数臂照旧解析。soundness 论证由
验收员独立复核(canonicalSignal 只走符号→符号的无条件恒等,同代表=
同一根线),另造 4 个"网别攻击"对抗形状(同名异域端口/双别名异网/
位选/同字异段)全部正确拒喂;既有 6 形状照拒。新语料
derived_premise_netlist_unit.sv 抄真网表出身,旧二进制必失败。
套件 4/4、72/72、847/847(+24)、84/84;166 对(语料×顶×模式)与旧
二进制逐字节零差。诊断性单条重证(scratch,不动活账本):钳位前提喂入
("2 fed at this instance"),capacity 仍驳——反例 queue_capacity_i 全程
在钳位内,输出 14 = 4 位减法下溢(RvvFrontEnd.sv:101-103),即 CF-1
预言机制。**待办:tpu 重试完成后 coral 全轮重判(新前提集),capacity
的 ARTIFACT 预期升格为 GENUINE/C5(下溢),分割变 12/0/0/0,报 Leiqi
终裁。**本日 tpu 重试用的是修复前二进制,其前提集差异按指纹规则在该轮
重判中自然清算。

### §二十三补·开奖(2026-08-06 夜)

600s 重试:6 条模块超时**无一转化**(60s→600s 十倍预算,全部仍超时;
预登记可能性③),整机唯一落点同样超时。状态与归档 55 落地逐条零差,
0 refuted、0 新 trace。新机制看点:6 份 proved 副本中 3 份
premise_tier=conditional-undecided(所赖担保的讨账方自身超时未决)——
tpu 证明成色弱于 coral(彼处 19/19 unconditional),旧账不可见,如实入账。
另 driven_elsewhere=5:tpu 亦有耦合核心状态的作者 assume,同 coral 情形。
结论:tpu 的墙不是预算问题,是模块规模问题(ub_inst 等大件);候补路径
为 spec-gaps.md 的 T 系新条目(更小落点)而非继续加时。

### §二十五预登记:coral 全轮重判(修复后二进制 4cf4fd3,写于开跑之前)

目的:W2b 修复后的正式重判,capacity 假警报按 §二十四 诊断预期升格。
预期:①frontend 各判决新增钳位前提("2 fed at this instance"),环境
指纹变化属预期(全新 --log 从零判);②capacity refuted 且反例
queue_capacity_i 全程 ≤8、机制为 4 位减法下溢(→提案改判 GENUINE/C5,
分割 12/0/0/0,待 Leiqi 终裁);③其余 11 条 refuted 结论不变;3 proved
/4 bounded-clean 结论不变;④12/12 trace、discharge.json、premise_tier
齐备。偏差如实入账。

### §二十五开奖(2026-08-06 深夜,~35 分钟,DONE-EXIT=0)

预登记 4/4 全中:①94 落地状态与修复前逐条零差(3/4/12/75);
②capacity 的判决记录 "2 derived premise(s)",trace 头列明钳位前提
`queue_capacity_i <= 4'b1000`,反例中 queue_capacity_i 逐拍 0/8/4/2/6
全程在钳位内,输出下溢——机制与 §二十四 诊断一致(本轮 k-induction 反例
深度 cycle 7,诊断轮为 cycle 4,同类不同深,属正常);③其余 11 refuted
/3 proved/4 bounded-clean 结论不变;④12/12 trace、discharge.json、
premise_tier 19/19 unconditional 齐备。

**裁定提案更新(待 Leiqi 终裁)**:capacity_within_interface 由 ARTIFACT
改判提案 **GENUINE / 根因 C5**——无守卫的 4 位减法下溢
(RvvFrontEnd.sv:101-103,queue_capacity_o = queue_capacity_i −
valid_inst_count_q 无借位保护)。coral 分割提案:**12 GENUINE / 0 / 0 / 0,
根因 C1-C5 共五个**。原 §二十三 的 ARTIFACT 判定及其"工具未喂前提"
归因保留为历史记录(其病根即 §二十四,已修)。芯片可达性一问(后端能否
真把 valid_inst_count_q 抬过 queue_capacity_i)维持 §1.1 的诚实边界:
整机边界 bounded-clean 至深度 8,bounded 非 proved,写论文照此措辞。

## 二十六、引擎假设丢弃守卫(2026-08-07)

老队列项(2026-08-04 反事实轮踩坑)落地,暴露面摸查多抓两洞:①主管线
结构性免疫(假设走自动机拼接进转移系统,引擎只见一条 AG 性质——唯一
引擎入口 MonitorProof.cpp:631);②真暴露一:--engine ic3 会在持前提时
返回**无波形驳倒**(实测不读 invar 约束),比已知的 k-induction 情形更险;
③真暴露二:产物 .sv 直连 ebmc 的下游路线,k-induction 静默丢 |=> 形假设、
BDD 只认 sva_always 却照印 ASSUMED。守卫(引擎无关,不解析引擎诊断):
**凡持前提的驳倒必逐拍审计反例**——任一前提在波形上为假 ⇒ 判决改
Inconclusive、trace 不落盘、stderr 响亮告警(单侧判定:仅字面 false 计,
部分波形永不误伤);持前提而无波形的驳倒一律不采信记 unknown;产物侧
对引擎会丢的假设形状逐条 stderr 预警(产物字节零变化)。故障注入开关
VEVAL_INJECT_DROPPED_PREMISE(仅环境变量)使审计可测。验收(独立,含
自造对抗:后件拍之后为假的前提不触发、cycle 0 驳倒、缺信号前提、
跨引擎 0 误伤):COMMIT-READY,两处一行修正(证明永不被动改为结构保证;
一句注释纠偏)已落。披露 D1:非默认 new-ic3 下守卫同样生效,两个语料的
无波形驳倒改判 bounded-clean(按设计);默认引擎 94 组零变化。套件
4/4、72/72、847/847、84/84。真阳性:discharge_unit 产物里一条 |=> 形
assume 获预警——下游用户第一次被告知这份文件里有 ebmc 会丢的假设。

## 二十七、batch 基线开奖(2026-08-07 深夜,PLAN-4 修正案格)

coral 全部性质单次 sby 批测,整机顶层:**214/327 无法编码**(yosys 前端
不解析层级引用,转义路径直接语法错——升顶 decode 家族对单体基线不可见);
可跑的 112 条 17 轮剥离 49.7 分钟**未收敛**(剥离串行~1条/轮×~120s建模费;
第17轮转入归纳失败后无法靠摘除收敛)。19 条基例驳倒:11 条与我们零冲突
吻合;capacity 幸存(反例第7拍>深度5);2 条对我们 timeout 行给出无导出
前提编码下的 refuted——按 PLAN-4 冲突协议待审计,不自动采信。对照:我们
34 分钟全覆盖收敛、驳倒带模块本地反例。摊销效应承认(112 条共享一次建模),
被剥离与覆盖上限抵消。论文效率论点照 PLAN-4 修正案措辞落笔。

## 二十八预登记:coral 顶层单性质 sby 归纳(2026-08-08,写于开跑之前)

**授权与目的:**Leiqi 点名要求把表中本组 reset 性质与**全部
`interface-handshake` 类**放到 coral 整机顶层,每条单独做 sby
k-induction,测量联合归纳是否掩盖了可单独收敛的性质。本轮是诊断性
精选跑,不改 `verdicts.json`,不并入 in-process 四值计数。

**固定输入:**netlist SHA-256
`00fb5a8133f0e217f053191826bdecf0160750ba6ac94294ae3ce637e27b03b0`;
当前待审 coral spec SHA-256
`b4e84611a73c23931468c4111a06550b65c346eb603f6f64369b5e2886d47e3e`;
SBY `v0.53-1-gb47d282`,Yosys `0.53+81`,Boolector `3.2.4`。包装器保留
当前 spec 中全部可编码的同实例 assume,只摘除其他 assert;整机无
父侧 clamp/tie-off 前提。复位初值合同显式恢复为已验证的
`veval_started || !rstn` gadget。每格串行,`smtbmc boolector`,
600s/32GiB 硬顶;`mode prove depth 5`先行,未收敛才依次升到 prove
depth 10/25 与 BMC depth 25。

**新跑目标(9 条 assert):**`reset_no_lsu_request`,
`reset_no_vcsr_update`,`reset_no_retire`,`reset_no_vxsat_write`;
`vcsr_request_persists`,`async_rd_request_persists`,
`lsu_request_persists_0`,`lsu_request_persists_1`,
`capacity_within_interface`。`reset_no_trap` 已有 2026-08-07 的单条档案:
prove-d5 PASS,temporal induction,wall 130.45s,peak RSS 3,820,428 KiB;
其当时未带 host assumes,因此是对本轮有前提问题的更强证明,不重烧。
`inst_offer_persists` 是 host-side assume,`discharge.json` 无设计内 assert
担保方;它在本轮作前提,但不翻成 assert 制造“证明”,表中应记
N/A/used-as-assume。

**跑前预期:**九条在同一批包装中均已 base-case clean to K=5,因此
预期单条 d5 基例仍干净;若 K≤5 驳倒,视为编码/前提冲突并立即停查。
个体归纳能否收敛**unknown in advance**:既不因 frontend/module 上的
proved 猜 top 也 proved,也不因联合归纳失败猜个体失败。capacity 在
frontend 的 refuted 与 top 这一格是不同实例,不互相覆盖;顶层若仍只有
bounded-clean/unknown,便如实保留。任何驳倒必须先审计全部 assume 在 VCD
上未被丢弃,再采信。

**开跑后范围修订(同日 13:43 BST):**在前五条 d5 已归纳闭合、
`async_rd_request_persists` 的 d5 basecase clean to K=5 但归纳达到 600s
上限之后,Leiqi 明确说明“不一定要证明,浅尝辄止”。因此立即终止刚启动且
尚无判决的 async-RD d10 cell;该部分只记 `CANCELLED-BY-USER-SCOPE-CHANGE`,
不产生 verdict。余下目标各只做一次 prove-d5,不再升级 d10/d25/BMC。
这是授权范围的收缩,最终报告按实际执行口径开奖,不按原预登记梯子补跑。

## 二十八、sby 内嵌引擎(2026-08-08,裁定当日交付)

--escalate sby:unknown 落点自动升级到 SymbiYosys 阶梯(prove d5/d10 +
bmc d25,可配),判决带 additive engine/escalated_from 字段回写,指纹退休
不动,讨账/premise_tier 对 sby 证明一视同仁。soundness 全套:仅 unknown
可升、证明不可降、活性预先拒证(不空真)、驳倒必须携带"前提审计全过"凭证
否则扣发(缺 audit 字段=不可信,验收后加固)、无波形驳倒不采信、前提/assume
编码不了则整格拒跑(绝无弱前提偷跑)。副产捕获两个真 bug:外挂通道静默丢
导出钳位前提(在跑的 coral 通道受影响,收官 reaudit 补);readVerdicts 遇
值内花括号截断致判决静默退休(已修+回归)。无旗标时 194 对语料逐字节等同
HEAD。套件 4/4、72/72、847/847、84/84、sby_check 83/83。背对背+独立
对抗验收 COMMIT-READY;三条观察项(适配器凭证、阶梯报错措辞、缺装提示)
均已落。

## 二十九、sby 内嵌引擎实战修复(2026-08-09)

预备跑暴露 248 格零判决(单元全绿、实战翻车)。修四缺陷:产物文件名
由写方登记引擎查询(不再重构);工作/产物路径两端绝对化;审计只读基例
反例波形(归纳波形自由初态误伤合法驳倒);未声明层级名按名拒绝(yosys
会静默造自由线出权威假判决)+点分名一律拒绝(评审员构造 rst.elem 漏网
案例后加固)。回归:sby_paths 语料(双实例反答案+异地相对路径启动——
正是旧套件缺的两种真实形状)+适配器相对路径独立钉,两者均经变异测试
验证非装饰。真格验证:reset_no_async_writeback 整机 unknown→escalate
proved(k=4,132.5s),与 PLAN-4 独立地面真值吻合,引擎分列打印实锤。
规划结论:backend 格产物含深层引用,适配器如实拒绝(其性质多在 decode
层已有判决);真实升级候选=19 格整机。套件 122/122、27/27、其余不变。
短验收 COMMIT-READY,加固全落。

## 三十、撤条裁定:PLENA C/E 静默十条(2026-08-09)

裁定(Leiqi):no_c_*/no_e_* 十条 assert 撤下——"永远沉默"这一义务无任何
文档背书(source 自认 NOT an external clause),为收便宜反例而写的条目
属于"为实验结果好看定制 spec",违反立 spec 的诚实原则。执行:spec 内
注释封存(撤下须可披露,不删文本);表格去行(216→206);**发现侧后果
如实重述:R3(32 行)整族改判 withdrawn-with-its-spec,PLENA 驳倒
127→95、GENUINE 105→73、根因 14→13**。撤自己的发现以保 spec 纯度,
数字缩水照登——这就是 GENUINE 不掺水的证明方式。coral 对照条目
(reset_no_inst_accept 等)不受影响:它们护真实语义、有明确受害方。

## 三十一、活性空真断层修复(2026-08-09,fail-closed)

prove() 把否定式监视自动机的 AG(!error) 交给引擎;否定式非 co-safety 时
error 恒假,引擎"证明"AG(true)。修复:在 prove() 顶部与 proveProducts()
预派发处双重拒收,判据为语义级(Spot 自动机类别:否定式 Büchi 每个接受态
均为无条件自环陷阱 ⇔ 有限迹可见证违例;ltl_to_buechi 的 is_safety_only,
经 transport 替换保持,由 test_property_transport 钉住)。拒收记为独立
status "unsupported"(非 unknown,escalation 规则1不可见)。算子清扫:
s_eventually/s_until/s_until_with 拒;弱 until/until_with/nexttime/有界
s_always·s_eventually 均为安全片段照常裁决(关键词过滤会误伤后三者,
语义判据不会)。全语料唯一活性条目 = plena_spec.fetch_progress:重跑时
两处假 proved(instr_mem_inst 及其 tl_master_inst)翻为 unsupported,
PLENA proved 15→13 + 2 unsupported(新可引用类别);coral/tpu 零活性
形状,PLENA 新 rc_* 弱 until 族验证不受影响。测试:ctest 4/4、
product_check 847/847、新 liveness_check 21 项、sby_check 124/124。
E3(PLENA final run)前置条件就此解除。

## 三十二、两条记账裁定(2026-08-10,Leiqi)

**裁定一:assume 落点不算 unknown。** 因假设而存在的落点(detail "assumed
here, discharged where it is asserted")从来不是证明义务,记为独立状态
`assume-only`(沿用三张表 fate 列已有的家规词),自成摘要一档,escalation
规则1 不可见。副作用清查抓到一处真隐患:writeEngineSplit 原会把它计入
"decided in-process",等于把污染搬家而非清除,已修。discharge 站点从不
含 assume-only,无重复计数(新测试钉住)。**账面影响**:undecided 列不再
被非义务条目稀释(coral 569→472、tpu 64→29、PLENA 471→264 量级)。

**裁定二:整芯片落点也要送 sby。** 属性在深层有落点时,顶层那份原记
"monolithic proof out of scope"且永不升级;现纳入候选(reason
`whole-design-not-attempted`),因为深层由我们证成、芯片层正是外部整机
引擎该上场之处——这是更好的对照实验。进程内行为逐字节不变(仍不做整机
证明),仅 escalation 增加候选;白名单 fail-closed、前提集一致、复位
gadget、反例需 all-premises-hold、点名拒收、活性拒收全部保持。摘要新增
"whole-design 子集"一行单独计数。两裁定交互:整芯片上的 assume 落点由
裁定一优先(usableAsAssumption 先判),故为 assume-only 且不被升级;整芯片
上的活性落点现在会被提交然后按规则4 明确拒收(旧行为是静默跳过)。

论文口径(Leiqi):对外部引擎编不出来/跑不完的属性,如实说编不出来、
跑不完,不美化。测试:ctest 4/4、reason 72/72、product 847/847、
concat 84/84、liveness 19、**新 obligation_check 36/36**、sby 151/151
(原 124)。E4 三 benchmark 重跑待 Leiqi 收工后发车。

## 三十三、两个自查 bug 及修复(2026-08-10)

### (1) disable iff 多周期语义:假反例/假证明

vendored hw-cbmc(normalize_property.cpp:112-146)把 `disable iff (C) BODY`
改写成 `C || BODY`,**只在尝试的第一拍采样 C**;正确 SVA 要求 C 在尝试的
任一拍成立即中止。改写严格更强(Φ_rewrite ⇒ Φ_sva),故 assert 侧证明可信、
**驳倒可能为假**;assume 侧环境被过约束,**证明可能为假**。

实测暴露面(三份冻结账本,逐条读 trace):coral 44 条驳倒中 8 条、PLENA 116
条中 3 条;proved 落点前提集含暴露形状 assume 者上限 coral 6 / tpu 2 /
PLENA 18。已裁 12 条 GENUINE 中 4 条(vstart 族 int_reduction/vcpop/vfirst/
vmsif)**展品受损但结论不受损**(机理论证从不依赖 trace,各自在某账本有干净
帧)。**C4 反而澄清**:改 `|->` 后无 disable iff,r1/r2 的"弱帧"警告作废。

**我们自己的探针为何没抓到**:63 项探针中 `prp_disable_iff` 用单周期 body
(`a |-> q`),恰是改写精确的情形。教训写入 threats to validity:探针套件的
强度取决于最宽的那个探针。Papers `sva-support.md` 已加勘误(`bacc65f`)。

修复在**我们自己前端**(original_expr 仍保有 disable_iff 节点):body 单独建
监视器,再 `errorSignal &&= !C` 且 `trans := C ? (state'=init) : trans`——
仅遮蔽错误线不够,ltl_to_buechi 的错误线只在窗口末拍触发,重置才覆盖窗口
内部。sby 导出器同步:C 按窗口逐拍 OR,depth-0 逐字符不变;非头部 abort 仍
拒收。形状 fail-closed(嵌套/多重/时序条件一律拒)。执行者另纠正了影响模型:
纯同步叶模块不会中招,守卫须触及后件拍——这正解释了为何暴露族集中在
handshake/payload。

### (2) discharge 按标签配对:假保证洗白

复用传输产物文本但换标签,discharge 认不出是同一义务(Discharge.cpp:159 按
property 名配对),归为 host-promise 并计 unconditional。实测:注入一条在驱动
处**被驳倒**的保证,可把 coral 真发现 `decode_map_vcpop_mvv` 从"cycle 0
驳倒"翻成"proved / unconditional"。修法 A(按内容配对)实测**无效**——同一
次运行内换标签的副本同样落在驱动处并被 granted,配对时那份 assert 已是
proved;A 只修正措辞,保留作卫生。修法 B 有效:**在自身驱动处被 granted 的
前提永不产出 unconditional**,新分档 `conditional-granted`(最低优先级,
仅顶替 unconditional),采"承认并披露"而非拒收(拒收会丢前提改判决,违背
"工具照单全收 spec"裁定)。**不改任何判决,只改分层**。

账面代价(据冻结账本推算):coral 705 uncond → 657 + 48;tpu 15 → 13 + 2;
PLENA 91 → 2 + 89。根因已核实**非误报**:如 coral
`rvvcore_inst_extension_source_supported` 同时引用 `inst_data`(输入)与
`config_state`(**输出**,RvvCore.sv:85-86)——ISA 合法性约束天然依赖芯片
发布的架构状态,故不可能是纯主机承诺。**传递闭包**未实现(做了 tpu 15→0,
会抹掉 case study 两条组合证明的头条),留待 Leiqi 裁定。

测试:ctest 4/4、reason 72/72、product 851/851、concat 84/84、liveness 全绿、
obligation 36/36、**relabel 37/37(新)**、**abort 40/40(新)**、sby 151/151。
两处 known answer 变更均有解释,且 product_check 基线折叠方向为"新→旧",
不倒过来。E4 已停(跑在缺陷引擎上),三 benchmark 待修复后重跑。

## 三十四、前提忠实性验证(实验二)收官(2026-08-13)

裁定落实("我们只接受 formal method proof"):每条种下的前提配一个 formal
义务——assume→assume 副本在其父语境 assert 证明、派生前提在读出处证明、
顶层 host promise 记披露信任、活性形状 fail-closed 记不可构造。批跑架构
(按语境分组摊平 elaboration;初版逐义务逐进程需三周,重构后各家分钟-小时
级)。终账:tpu 66(32/0/34)、coral 1187(1020/0/167,50 披露)、PLENA
2001(1549/0/433,19 不可构造,24 披露)——**合计 3254 义务、2601 证明、
零失败**。追加账本 premise_validation.json,冻结判决未触碰(mtime 验证)。
措辞纪律(Leiqi):此层证**传输忠实**非**前提为真**;真伪归 discharge。
论文体量:trust-base 一句话。ctest 5/5、全套件绿后入库。

## 三十五、赎回战役与 PLENA 整机测量(2026-08-13~15)

裁定(Leiqi):给 unknown 更多内存与时间,量出各死因的可赎回率。生产预算
60s/32GiB vs 赎回预算 600s/~185-205GiB,按语境批跑,独立账本
log/redemption-20260813/*(冻结账本 mtime 三次验证未变)。

**赎回率(725 目标,总 57.9%)**:coral 超时 80.4%(172/214,峰值 75GB——
证实是时间墙非内存墙);coral 整机 85.3%(186/218,**全部 proved、零驳倒**——
外部引擎编不出来的那批,进程内大预算下大半可判);PLENA 内存墙 100%
(56/56,26 proved/30 refuted——30 条经逐条交叉验证均为已编目更深层驳倒的
上层印证,按 E5 不增发现);PLENA 超时 5.9%(且实攻的 21/27 死于 bad_alloc,
是被误标的内存墙);tiny-tpu 0%(峰值仅 17.5/200GB = **纯求解难度墙**)。
方法学副产品:**BMC scout 全程零成功**,bounded-clean 恒为 0。

**PLENA 整机(最后未测格,2026-08-15 单独测量)**:模型构建 47.6s/16.85GB
(便宜);三条不同性质的证明尝试全部 std::bad_alloc,峰值 159.357/159.359/
159.36GB(彼此相差 2MB ⇒ 天花板由整机模型决定,与性质无关),上限
180→205GB 失败点不动;同一条 cfg_hbm_addr0 在下一层 45GB 证成。
措辞纪律:不可写"模型建不起来"(17GB 就建起来了),不可写"需要>215GB"
(暗示加钱可解,而 +14% 上限位移≈0);正确写法见 Papers
table/redemption_table.md 附录。规模梯度:coral(63万行)整机可赎 85.3%,
PLENA(106万行)整机 0%。
