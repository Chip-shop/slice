# 计划 2c:拼接穿透(必须做——Leiqi 2026-08-01 裁定)

**执行模型(Leiqi 定):双 Opus job 背对背——一个只写实现,一个只写测试;
两边都只从本文件的功能定义出发,互不看对方的产出。验收 = 测试对实现,
由 opus5-high review job 合拢。benchmark 不是验收标准:功能过了自己的
测试之后,反过来拿 benchmark 做测量,深度/落地数如实报,是结果不是靶子。**

## 功能定义(两个 job 共同的、唯一的依据)

现状:σ 认两种绑定——整根(`port = s`)与单信号切片(`port = s[h:l]` 及
同信号多段)。**多信号拼接**(`port = {s_k, …, s_1, s_0}`)被如实拒绝
(MultiSignalAggregate)。本计划让它可走。

**里程碑 1(先做):整员拼接。** 绑定形如 `port = {s_k, …, s_0}`,每个成员
是**某信号的整根**。语义:成员 `s_i` 落在 `port` 的一段固定区间
[lo_i + |s_i| − 1 : lo_i](lo_i 由右侧成员宽度累加)。一条观察读 `s_i`
的第 [a:b] 位,搬运后读 `port` 的第 [lo_i+a : lo_i+b] 位。要求:

1. **回代检查**:把 σ 代回搬运后的性质必须恢复原性质(既有 roundTrips
   机制扩展到多源段;claimedRebases 每段记源信号)。
2. **打印**:搬运后的产物 SVA 打出正确的 port 位段(rebasePrintable 扩展);
   打印不出的形状留注释并说明,claim 纪律不变。
3. **拒绝的仍要诚实**:里程碑 1 覆盖不了的形状(成员是切片、位重复如符号
   扩展、常量填充、乱序重排)**维持拒绝**,witness 说明卡在哪个成员;
   这些是里程碑 2 的定义域,本轮不做不装。
4. 既有一切行为不变:42 例回归只增不减;非拼接路径的 JSON/产物逐字节不变。

**里程碑 2(后做,另立任务书):碎员拼接**——成员为切片/重复位/常量填充的
逐段溯源。本文件只锚定其定义域,不展开。

## 分工与围栏

- **实现 job(Opus 5)**:只动 `src/transport/**`(不含 `test_*.cpp`)。
  从上面的定义实现;实现方式自选,但三条纪律(回代、打印、诚实拒绝)是
  定义的一部分不是可选项。不许写或改任何测试,不许看测试 job 的产出。
- **测试 job(Opus 5)**:只动 `src/transport/test_property_transport.cpp`、
  `test/tools/**`、`scripts/reason_check.py`(表追加)。**不许看实现**。
  从定义手算期望答案(位段逐位手算写进语料头,照
  `testRebasePrintsTheRightBits` 先例);语料形状照铁律从真实网表抄
  (coral frontend→decode 的 cmd 拼接;PLENA 普查里那 120 条罕见拼接;
  `design.v:660085` 的符号扩展作为**必须仍被拒绝**的负例)。正例、负例、
  回代、打印四类都要有。
- 两 job 并行,共用 build/ 撞车重试。均不 commit、不 spawn。

## 合拢与验收(opus5-high review job)

1. 跑测试 job 的全套测试对实现 job 的实现:全绿才算功能成立;红了逐条
   归因(实现错/测试期望错——期望错也要回到定义裁,不许对着实现改期望)。
2. 逐字节纪律:非拼接语料 4 路输出与 HEAD 全等;回归例数只增不减。
3. 功能过验之后——**测量,不是验收**:coral 顶层重跑一次、PLENA_full
   重跑一次,深度/落地模块数/拒绝码分布如实进表;数字变多少是多少,
   不设必须达到的数。若 coral 深度仍是 2,那本身是发现(说明主干道
   的形状不是整员拼接),照实报。
4. verdict COMMIT-READY 后主会话提交。

## 测试记录(测试 job,2026-08-01)

测试全部从上面的功能定义手算,未看实现。实现与测试并行,所以下面的
**期望没有一条是对着实现测出来的**;每条都标了它在 HEAD 上的当前答案:
`[flips-on-M1]` = 现在是这个、里程碑 1 之后必须变;`[unchanged]` = 现在
就是这样、里程碑 1 之后必须还是这样。审阅 job 可以机械地跑。

### 怎么跑

```
cmake --build build -j8
python3 scripts/reason_check.py          # 73 例(原 42 + 新 31)
python3 test/tools/concat_m1_check.py    # 75 项:CLI 黑盒 + 逐字节守卫
./build/test_property_transport          # 147 项(原 68 + 新 79)
```

HEAD 基线用的是 commit 83b75cb 的 `build/veval`
(md5 `fe98807cbce51c741330fc23a9246dcb`,构建于 2026-08-01 17:57;该构建
与 83b75cb 之间没有 `src/` 改动)。三个套件在 HEAD 上的成绩:
reason_check 57/73、concat_m1_check 22/75、C++ 79 项新检查里 30 项通过 ——
**所有失败项都在里程碑 1 的新检查里,原有 42 例 / 68 项 C++ 检查在 HEAD
上全绿**,所以红转绿是功能,绿转红是回归。

### 语料(形状照铁律从真实网表抄,出处写在各自文件头)

| 文件 | 抄自 | 作用 |
|---|---|---|
| `test/tools/concat_cmd_unit.sv` | coral `design.v:339743-339747`,`lcmd[19:0]` 的五个整根字段(宽度、次序、偏移逐位照抄);两级链条照 `design.v:325110` 的 de1 wrapper | 正例 |
| `test/tools/concat_refused_unit.sv` | coral `design.v:339733`(成员是切片)、PLENA_full `design.v:660085`(位重复)、coral `design.v:339726` + `:314632`(常量填充) | 负例 |
| `test/tools/baseline/*.head.txt` | HEAD 二进制录下的四路输出 | 逐字节守卫 |

正例的拼接是 coral RVVCmd 命令包的低 20 位,**不是自己编的**:coral 把这
个包写成十三条 `assign lcmd[hi:lo] = <整根>`,本语料取最低五条,宽度与偏
移一字未改,只是写成 σ 真正读的那种端口绑定。

### 铺位(手算,写在语料头里)

拼接最高位在左,所以最右的成员落在第 0 位,`lo_i` = 其右侧成员宽度之和:

| 成员 | 宽 | lo_i | 占位 |
|---|---|---|---|
| `force_vta_agnostic` | 1 | 0 | `lcmd[0]` ← 低端 |
| `force_vma_agnostic` | 1 | 1 | `lcmd[1]` |
| `evl` | 8 | 2 | `lcmd[9:2]` |
| `uop_index_max` | 5 | 10 | `lcmd[14:10]` |
| `uop_vstart` | 5 | 15 | `lcmd[19:15]` ← 高端 |

### 正例:每条性质的手算答案

读 `s_i[a:b]` → `port[lo_i+a : lo_i+b]`。两端各留了一个陷阱:把 `lo_i` 从
左往右累加的实现,会把 `force_vta_agnostic` 放到第 19 位、把 `uop_vstart`
放到 `[4:3]`,两种错都编译得过、也证得出来,只是说的是别的字段。

| 性质 | 读 | 算式 | 子模块产物 | 孙模块产物 | 现状 |
|---|---|---|---|---|---|
| `p_vstart_top` | `uop_vstart[4:3]` | 15+4 : 15+3 | `lcmd[19:18]` | `cmd_i[19:18]` | [flips-on-M1] |
| `p_vstart_whole` | `uop_vstart`(整根) | 15+4 : 15+0 | `lcmd[19:15]` | `cmd_i[19:15]` | [flips-on-M1] |
| `p_index_mid` | `uop_index_max[2:0]` | 10+2 : 10+0 | `lcmd[12:10]` | `cmd_i[12:10]` | [flips-on-M1] |
| `p_evl_mid` | `evl[7:4]` | 2+7 : 2+4 | `lcmd[9:6]` | `cmd_i[9:6]` | [flips-on-M1] |
| `p_two_members` | `uop_vstart[4:3]` 与 `evl[3:0]` | 同上 / 2+3 : 2+0 | `lcmd[19:18]` 与 `lcmd[5:2]` | 同 | [flips-on-M1] |
| `p_vma` | `force_vma_agnostic`(1 位整根) | 1+0 : 1+0 | `lcmd[1]` | `cmd_i[1]` | [flips-on-M1] |
| `p_vta_low` | `force_vta_agnostic`(1 位整根) | 0+0 : 0+0 | `lcmd[0]` | `cmd_i[0]` | [flips-on-M1] |

HEAD 现状:七条性质在 `u_lcq` 全部 MULTI-SIGNAL-AGGREGATE,在
`u_lcq.u_sink` 全部 NO-SAME-CYCLE-WITNESS(深处那条是因为浅处没走通,退
回顶层直路后只找到时序路径)。里程碑 1 之后两处都必须 `full` + 回代通过。

三件事分开钉,因为各自都会静默失败:**回代**(`round_trip` / `roundTrips`)、
**声称的算术**(`claimedRebases` 每个成员一段,`sigLo` 恒为 0 —— 成员是整
根)、**打印**(产物里的位段)。三处以同一种方式错的搬运,是一条编译得过、
证得出来、说的是别的字段的性质。

**组合**:第二跳是整根绑定,不改 `lo_i`,所以落在 `lcmd[9:6]` 的读必须原样
到 `cmd_i[9:6]`。这条已用一个纯切片的等价形状在 HEAD 上验证过机制可用
(`bundle[39:20]` + 整根下传,`bundle[29:26] → lcmd[9:6] → cmd_i[9:6]`),
所以里程碑 1 之后 depth 2 落地是可要求的,不是猜的。

### 负例:必须仍被拒绝

| 实例 | 形状 | 出处 | 期望 |
|---|---|---|---|
| `u_slicemem` | `{inst[8:5], evstart[2:0], inst[1:0]}` | coral `design.v:339733` | MULTI-SIGNAL-AGGREGATE [unchanged] + witness 点名成员 [flips-on-M1] |
| `u_signext` | `{signed_exp_a[6], signed_exp_a, evl}` | PLENA_full `design.v:660085` 的成员形状,置于 coral 包内 | 同上 |
| `u_pad` | `{1'h0, csr_vstart}` | coral `design.v:339726`;端口绑定形态见 `:314632` | 同上 |

- 拒绝的是**整条绑定**,不是坏成员。`p_evl_in_bundle` 是这条的判别例:
  `evl` 本身是 `u_signext` 端口上一个规规矩矩的整根成员,但同一端口上有
  一位有两个家,所以它照样不许过。放行坏包里的好成员 = 没有逐位证书就把
  里程碑 2 做了一半,而且任何计数都看不出来。
- 同一例还钉住 witness 的质量:它必须点 `signed_exp_a`(真正卡住的那个
  成员),而不是把被问的信号名回声一遍。
- HEAD 上五条负例的**码**已经全对(所以 `[unchanged]`),**witness 一条
  也没有**(所以 `[flips-on-M1]`);产物里的 notice 行也因此必须长出
  `[... ]` 见证块。

### 诚实说明:符号扩展这一条的处理

`design.v:660085` 的 `.exp_a({signed_exp_a[6], signed_exp_a})` 只提到**一个**
信号,HEAD 上走的是单信号多段路,结果是 **monitor 带得动、打印被扣住**
(`rebasePrintable=false`)—— 那就是它现在的"拒绝",按定义 4 必须一字不变。
四个被试里遍历所有拼接端口绑定,重复位只出现两处(`.exp_a` / `.exp_b`),
都是单信号;**多信号的重复位在真实网表里没有原样出现**。所以负例里那条是
把真实成员形状放进真实包里的**组合**,这一点在语料头和这里都写明,不冒充
是原样抄来的。两边都钉住了:

- `test/tools/partial_unit.sv` 的 `p_exp` 仍必须 `full` + `rebasePrintable=false`
  + `claimedRebases` 仍是**一个信号的两段** [unchanged];
- 该语料的四路输出进了逐字节守卫,是三个守卫里最锋利的一个 —— 里程碑 1
  若把单信号多段路一并吞掉,这里第一个炸。

### 逐字节守卫(定义 4)

`test/tools/concat_m1_check.py` 的 D 段:三个语料 × 四路输出(stdout、
stderr 摘要、`--json`、`--out` 产物、`--log transport.json`),与
`test/tools/baseline/*.head.txt` 全等 —— `computed_unit.sv`(整根,无拼接)、
`register_shapes.sv`(切片,无拼接)、`partial_unit.sv`(切片 + 单信号多段)。
三条在 HEAD 上全绿 [unchanged]。

`test/tools/reason_unit.sv` **故意不在**逐字节守卫里:它的 `u_agg` 就是拼接,
按要求 3 它的拒绝要长出 witness,字节本来就该变;它的稳定性归 reason_check
的码表管。

### 例数

| 套件 | HEAD | 里程碑 1 之后必须 |
|---|---|---|
| `scripts/reason_check.py` | 57 / 73 | 73 / 73(原 42 例只增不减,新增 31) |
| `test/tools/concat_m1_check.py` | 22 / 75 | 75 / 75 |
| `build/test_property_transport` | 98 / 147(新增 79 项里 30 项通过) | 147 / 147 |

期望错了也要回定义裁,不许对着实现改期望;`--record-baseline` 只许对 HEAD
构建重录,对着被审的实现重录会把守卫变成同义反复。

## 实现记录(实现 job,2026-08-02)

只从上面的功能定义写,未看测试 job 的语料、`scripts/reason_check.py` 与
`src/transport/test_*.cpp`(附录的"测试记录"一节是收尾追加 实现记录 时
才读到的,那时实现已冻结、未据之改一字)。改动全在 `src/transport/**`,
`src/automaton`、`src/frontend` 一行未动 —— 定义没有要求。

### 逐文件

**`PropertyTransport.cpp`**

- `bitWidth(typet)`:把原先埋在 `asSlice` 里的 `width_of` lambda 提出来,
  三处共用。语义一字未改。
- `Slice` 增 `wholeSignal`:这条 run **整根**携带该信号(整员拼接的一个
  成员)。**由铺位函数赋予,不是事后量出来的** —— 符号扩展
  `{signed_exp_a[6], signed_exp_a}` 也有一段覆盖 `signed_exp_a` 全宽,若
  按"覆盖全宽"推断,它的整根读就会被放行,而定义 3 要求它维持拒绝。
- `wholeMemberConcat(binding)`(新):`port = {s_k,…,s_0}` 的铺位。从最右
  成员起累加 `lo_i`,给每个成员一段 `{portLo=lo_i, sigLo=0, width=|s_i|}`。
  **每个成员必须是裸符号且占位宽 = 自身宽**(带宽度变化的 cast = 隐式扩展,
  拒);**符号不得重复**(位重复,拒);**至少两个不同信号**,否则交回
  `asSlice` —— 两条路由此在构造上互斥,单信号形状(切片、同信号多段、符号
  扩展)一条也没有改道。
- `asSlice`:除共用 `bitWidth` 外未动。
- `blockingMember(binding)`(新):拒绝的拼接卡在哪个成员。给出成员序号
  (从第 0 位数起)、印出来的成员表达式、它占的 port 位段,以及原因:常量
  填充 / 某信号的切片 / 动态下标 / 第二份拷贝(点名已被哪个成员携带)/
  隐式宽度变化 / 父端计算项。只对 ≥2 成员的拼接返回非空 —— 非拼接绑定没有
  "成员"可点,其输出因此一字不变。
- `Inverse.partialWitness`(新):信号 → 该证词,`attributeSlice` 把它填成
  `witnessKind="aggregate-member"` 的 witness,产物 notice 与 JSON 由此长出
  `[aggregate-member …]`。
- `invert()` 的 Partial 分支:先算一次 `asSlice`,不成再算一次
  `wholeMemberConcat`,**然后按成员取自己那条 run**。原代码对每个符号都问
  一次 `asSlice(binding)` 并把同一条 Slice 塞给每个符号 —— 单信号时无害,
  多信号时就会声称"每个成员都在别人的位段上"。
- `rebase(...)` 增 `wholeSignal` 与出参 `wholeRead`:裸读(整根读)现在**只在**
  `wholeSignal` 且单段且该段 `sigLo=0`、宽度 = 信号全宽时可改写,改写成
  `port` 上的一次 select(1 位成员用 `extractbit`,其余用 `extractbits`,索引
  类型取 `integer_typet`,与 Verilog 前端自己造部分选择时一致)。位段读走原
  有 `landing()` 算术,一字未改:读 `s_i[a:b]` → `port[lo_i+a : lo_i+b]`。
- `unrebase`:改成**按 port 索引、一趟走完全部 rebase**。整员拼接把几个信号
  放在同一个 port 上,原先"一个信号一趟"的写法,第一趟就会撞见别的成员留在
  port 上的 select、找不到自己的段而判回代失败 —— 一条完全正确的搬运会被判
  红。未被任何 run 覆盖的 port 读仍然判假(和原来一样);没被 rebase 过的
  port 仍然不碰(也和原来一样)。
- `roundTripsBack`:据此建 `port → rebases` 索引,一趟回代。

**`PropertyTransport.h`**:`Segment` 注释点明"一段属于一个信号";
`ClaimedRebase` 增两个字段 —— `wholeSignal`(**许可**:这条 run 整根携带该
信号)与 `wholeRead`(**事实**:本性质确实把一次整根读改写成了那个 select)。
两者不是一回事,回代要的是后者:`s` 与 `s[|s|-1:0]` 落到**同一个** port
select,回代该还原成哪一个,段算术里没有答案,只能记账。

**`ModuleSpec.cpp`**:打不出来时的注释分两种说法。多段 = 符号扩展那种"位本身
有歧义";整员拼接每段都是 port 上一整块,位不歧义,说不出来的是打印树本身。
判据先看多段(HEAD 上唯一可能的形状,字节因此不变),再看整员。

**`Certificate.cpp`**:`claimed_rebases` 每项在为真时追加 `"whole_signal"` /
`"whole_read"`。**只在为真时追加**,所以没有整员 run 的证书逐字节不变;
`format` 版本号不动 —— 加同级字段是既有约定允许的。

### 段算术(实现的就是定义里那条)

拼接最高位在左 ⇒ 最右成员落在 port 第 0 位,`lo_i` = 其右侧成员宽度之和。
成员 `s_i` 占 `[lo_i+|s_i|-1 : lo_i]`;读 `s_i[a:b]` ⇒ 读
`port[lo_i+a : lo_i+b]`;整根读 = 读 `[|s_i|-1:0]` ⇒ `port[lo_i+|s_i|-1 : lo_i]`。
每个成员一段,`sigLo` 恒为 0(成员是整根),源信号记在该段所属的
`ClaimedRebase.name` 上。

### 三条纪律

1. **回代**:`unrebase` 一趟走完;整根读按 `wholeRead` 还原成裸符号。自测
   探针里 depth-1、depth-2、单性质读两个成员的情形全部 round-trip。
2. **打印**:`rebasePrintable` 路径原样复用(整员每段为 1,天然满足单段
   条件);产物打出 `lcmd[19:15]`、`lcmd[9:6]`、`!lcmd[1]` 这样的 port 位段,
   深一层经整根绑定原样变成 `cmd_i[…]`。打不出的仍是注释并说明是哪一种。
3. **诚实拒绝**:成员是切片、常量填充、位重复(含多信号的重复)、动态下标、
   隐式宽度变化 —— 全部维持拒绝,码不变(MULTI-SIGNAL-AGGREGATE 等),新增
   点名成员的 witness。单信号的符号扩展 `{a[6],a}` 走的仍是 HEAD 的单信号多段
   路(带得动 monitor、扣住打印),一字未动。

### 公开的限度(不装)

- **同一成员既被整根读、又被全宽切片读**(`e != 63 and e[5:0] != 1`):两种写法
  落到同一个 select,回代只能还原成一种,于是**如实判回代失败** —— 搬运本身
  是对的,检查分不开,就报分不开。不是无声放过。
- **输出侧拼接**(`.data_out({a,b})`,PLENA 里约一半的整员拼接是这个方向):
  这类等式在细化后写成父端 `a = data_out[hi:lo]`,两侧都不是某实例的直接端口,
  `connectionMap` 因此根本不收 —— 这是 ConnectionMap 层面的既有形状,HEAD 同,
  本轮未动(定义只说绑定形如 `port = {…}`)。要收得改 `ConnectionMap::record`,
  那是另一件事,报给裁定。
- **单信号全宽切片绑定**(`.p(a[7:0])`,段覆盖 `a` 全宽)的整根读**仍然拒绝**。
  放行它是"非拼接路径的行为改变",定义 4 不许;而且同一条规则会把符号扩展
  一并放行,定义 3 不许。
- `|->` 类性质的产物打印仍是 irep 转储(`expr2verilog` 对蕴含没有 case):
  在整根绑定上同样如此,与拼接无关,本轮不在范围内。

### 自测(实现侧,非验收)

- `cmake --build build -j8` 干净。
- HEAD 版回归(`git show HEAD:scripts/reason_check.py`)**42/42**,与改前同。
- 自建探针(形状抄自 `PLENA_full/netlist/design.v` 的
  `.data_in({signed_exp_out, signed_mant_out})` / 三成员 `.data_in({sign,…})`、
  `design.v:660085` 的符号扩展、coral `design.v:314630` 的常量填充;探针只在
  scratch 目录,未入库):正例 `data_in[10:5]` / `data_in[2:1]` /
  `extractbit(data_in,11)` 位段正确,7/7 回代;两级 `lcmd → cmd_i` depth 2
  落地 4/4 回代;负例全部维持拒绝并点名成员。
