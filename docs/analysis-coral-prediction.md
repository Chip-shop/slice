# coral 预言验证(零新增运行)

**一句话**:预言**未被证伪**——coral 的 intent 一次也没有撞上 computed 绑定;
但这个"零"的**证据强度远低于预言当时设想的**,而且它的软肋在 PLENA 上一模一样,
所以要改写的不是"我们自己写 spec 造成假象"这条,而是**机制陈述本身**。

本文只读已完成运行的 log 与网表文本,**未跑任何 transport / make / build**。
三颗芯片的数字并排,**永不相加**(Agent.md 第 7 条)。每个数字后面跟着产出它的
那段命令,从仓库根目录一条一条复算即可。

---

## 0. 数据出处与二进制溯源

| 文件 | 落盘时间 | 行数(prop × instance) |
|---|---|---:|
| `log/coral-npu/transport.json`(top = `rvvcore_spec` → `RvvCore`) | 2026-08-01 20:43 | 41,760 |
| `log/PLENA_full/transport.json`(top = `plena_spec` → `plena`) | 2026-08-01 20:27 | 441,392 |
| `log/tiny-tpu/transport.json`(top = `tpu_spec` → `tpu`) | 2026-08-01 21:38 | 1,800 |

产出这三份 log 的二进制是 commit `83b75cb` 在 17:57 的构建
(md5 `fe98807cbce51c741330fc23a9246dcb`,出处见 `docs/PLAN-2c-concat-transport.md`
"怎么跑"一节)。当前工作树里的 `build/veval` 是 22:06 重建的
(md5 `fe5dc1be467afa3dd8f81f61cdefa911`,含未提交的 PLAN-2c 实现),**不是**产出
log 的那一个。HEAD(`766e2db`)与 `83b75cb` 之间 `src/` 一行未改,所以 HEAD 的源码
就是这三份 log 的源码:

```
git diff --stat 83b75cb 766e2db -- src/     # 空输出 = 无 src 改动
stat -c '%y  %n' log/*/transport.json build/veval
```

**因此本文的所有数字都描述 PLAN-2c 落地之前的工具。** 见 §5.6。

---

## 1. 冻结的预言(逐字)

预言写在已退休的根文档 `报告.md` 里,由 commit `27195fd`
(2026-08-01 14:23)引入,由 commit `e6d21c9`(17:17)随该文档一起退休。
**原文可完整恢复**,逐字如下:

```
git show 27195fd:报告.md | sed -n '104,111p'
```

> ### 由此得到一个可证伪的预言(建议现在写死,再去跑 coral)
>
> > 若上述结构性解释成立,则 coral 的 decode 边界 intent 也应落在整根/切片绑定上,
> > computed 接近零。
>
> coral 是别人的芯片、RVV 是别人的标准、条款由标准定而非我们挑。**那一次的数才是
> 这个论点的判据。** 若 coral 上大量撞 computed,说明是我们 spec 写法造成的,论点
> 如实改写。

它所依赖的"结构性解释"与当时的 PLENA 证据,同一文件 §四:

```
git show 27195fd:报告.md | sed -n '85,102p'
```

> 不信归因代码,拿 σ 独立核对:157 条 intent 读到的那 **34 个信号**,在整芯片的
> σ 里只出现在 **47 条绑定**上——**39 条整根、8 条切片、0 条 computed**。
>
> 架构意图写在顶层边界上,而顶层边界的信号是**总线级**的:整条译码包、整个握手对、
> 整根复位。总线级信号**被子模块整根接下去**,这是设计惯例。
>
> **软肋:34 个信号、47 条绑定,样本小,而且 spec 是我们自己写的。**

**两处必须先说明的漂移,都记在 §6 待裁定:**

1. 预言的字面主语是 coral 的 **decode 边界**。裁定 E3(2026-08-01,
   `docs/PLAN-1d-rulings-execution.md` §E3)把芯片表定为**只有顶层**,decode 降为
   次级诊断视图、**本批未跑**。本文因此测的是**顶层边界**(`RvvCore`)。
2. 预言的基线证据(157 条 intent / 34 个信号 / 47 条绑定)属于 `PLAN.md` §3 明令
   **作废、不得引用**的旧口径。本文用本轮 log 重新导出 PLENA 的对应数(112 条
   intent / 38 个信号),不引用 34/47/39/8/0。

---

## 2. 口径:什么叫一次"遭遇"

`transport.json` 的每一行是一个 `(property, instance)` 对;行内 `signals[]` 每项
是一次 **signal-occurrence**:"这条性质读的这根信号,在这个实例上落地了没有,
经过的是什么形状的边"。工具用 `path` 标记那个形状
(`src/transport/PropertyTransport.cpp:143-184`),用 `all_reason_codes` 标记失败的
前件(同文件 `:91-141`)。**`COMPUTED-COMB` 就是"父模块算出来"这条边**;
`path` 里对应的标签是 `computed`。

本文用**四个不同的分母**,每次都点名,任何两个之间不做减法:

| 分母 | 含义 | coral | PLENA_full | tiny-tpu |
|---|---|---:|---:|---:|
| **D1** signal-occurrence | 全部 `(性质, 实例, 信号)` 三元组 | 130,500 | 1,064,070 | 7,110 |
| **D2** 落地遭遇 | D1 中 `reached=true` 的 | 34,850 | 171,572 | 615 |
| **D3** 前沿遭遇 | 父实例带到了、这个子实例没带到 —— **真正被考的那一步** | 1,313 | 97,702 | 690 |
| **D4** 网表端口绑定 | σ 层面、右手边点名了 intent 信号的端口绑定 | 18 | (见 §3.5) | — |

D3 是本文的关键口径:一根信号在离它八层远的实例上写 `no-relation`,不是"考砸了",
是**根本没考到那儿**;只有"上一跳带到了、这一跳没带到"的那一步,才是绑定形状真正
被检验的地方。

---

## 3. 测量

### 3.1 先证明探测器活着(否则零毫无意义)

`COMPUTED-COMB` 不是死码。同一个二进制在语料 `test/tools/computed_unit.sv` 上
如实发出它——录在 22:02 的基线里(22:06 重建之前,即产出三份 log 的那个二进制):

```
grep -c 'COMPUTED-COMB' test/tools/baseline/computed_unit.head.txt
```

基线里那一行的原文(`test/tools/baseline/computed_unit.head.txt:20`):

```json
{"parent": "computed_unit.a", "reached": false, "note": "the parent computes what it drives into computed_unit.u_comp.p",
 "primary_reason_code": "NO-SAME-CYCLE-WITNESS",
 "all_reason_codes": ["NO-SAME-CYCLE-WITNESS", "REGISTERED", "COMPUTED-COMB"],
 "path": ["seq-registered", "computed"], "witness_kind": "computed-term", "witness": "computed_unit.u_comp.p"}
```

**注意这条同时说明:`primary_reason_code` 会低估 computed。** 优先级把
`COMPUTED-COMB` 压在最后(`PropertyTransport.cpp:186-191`),所以本文一律数
`all_reason_codes`,取的是**上界**。

### 3.2 边的形状普查(分母 D1)

```
python3 - <<'EOF'
import json, collections
for n in ['coral-npu','PLENA_full','tiny-tpu']:
    t=json.load(open('log/%s/transport.json'%n))['transports']
    c=collections.Counter(tuple(s['path']) if s.get('path') else (s.get('edge','?'),)
                          for r in t for s in r['signals'])
    print(n, len(t), sum(c.values()), sorted((' '.join(k),v) for k,v in c.items()))
EOF
```

| `path` 形状 | coral-npu | PLENA_full | tiny-tpu |
|---|---:|---:|---:|
| `whole`(整根) | **34,850** | **171,517** | **580** |
| `partial slice-runs`(切片,带得动) | 0 | 6 | 0 |
| `partial slice-runs read-outside`(切片,读出界) | 0 | 98 | 6 |
| `already-local`(信号本来就在里面) | 0 | 49 | 35 |
| `computed`(**父模块算出来**) | **0** | **0** | **0** |
| `no-relation` | 90,222 | 664,893 | 5,344 |
| `abort-atom`(含 `abort-atom seq-registered`) | 5,280 | 209,844 | 952 |
| `seq-registered` | 148 | 16,853 | 193 |
| `blackbox` 各式 | 0 | 810 | 0 |
| **合计 = D1** | **130,500** | **1,064,070** | **7,110** |

### 3.3 归因码普查(分母 D1,取 `all_reason_codes` 上界)

```
python3 - <<'EOF'
import json, collections
for n in ['coral-npu','PLENA_full','tiny-tpu']:
    t=json.load(open('log/%s/transport.json'%n))['transports']
    a=collections.Counter(c for r in t for s in r['signals'] for c in s.get('all_reason_codes',[]))
    print(n, 'COMPUTED-COMB =', a['COMPUTED-COMB'], '| all:', dict(a))
EOF
```

| 码 | coral-npu | PLENA_full | tiny-tpu |
|---|---:|---:|---:|
| `COMPUTED-COMB` | **0** | **0** | **0** |
| `DISABLE-IFF-INCOMPATIBLE` | 5,280 | 210,105 | 952 |
| `NO-SAME-CYCLE-WITNESS` | 580 | 75,566 | 473 |
| `REGISTERED` | 580 | 75,566 | 473 |
| `BLACKBOX-INTERFACE` | 0 | 810 | 0 |
| `WIDTH-TYPE/read-outside` | 0 | 98 | 6 |
| `MULTI-SIGNAL-AGGREGATE` | 0 | 0 | 0 |
| `CONSTANT` / `DYNAMIC-SELECT` / `CROSS-CLOCK` / `WIDTH-TYPE` | 0 | 0 | 0 |

`COMPUTED-COMB` = 0 / 130,500(coral)、0 / 1,064,070(PLENA)、0 / 7,110(tiny-tpu)。

### 3.4 前沿口径(分母 D3)—— 这才是被考的那一步

```
python3 - <<'EOF'
import json, collections
def tag(s): return ' '.join(s['path']) if s.get('path') else s.get('edge','?')
for n,rst in [('coral-npu','rvvcore_spec.rstn'),('PLENA_full','plena_spec.rst'),('tiny-tpu','tpu_spec.rst')]:
    t=json.load(open('log/%s/transport.json'%n))['transports']
    R=collections.defaultdict(set); A=collections.defaultdict(dict)
    for r in t:
        for s in r['signals']:
            k=(r['property'],s['parent']); A[k][r['instance']]=tag(s)
            if s['reached']: R[k].add(r['instance'])
    f=collections.Counter(); fn=collections.Counter()
    for k,i2t in A.items():
        for i,tg in i2t.items():
            if i in R[k] or '.'.join(i.split('.')[:-1]) not in R[k]: continue
            f[tg]+=1
            if k[1]!=rst: fn[tg]+=1
    print(n,'frontier',sum(f.values()),dict(f))
    print('   without',rst,'=',sum(fn.values()),dict(fn))
EOF
```

| 前沿的形状 | coral | coral(去掉 `rstn`) | PLENA | PLENA(去掉 `rst`) | tiny-tpu | tiny-tpu(去掉 `rst`) |
|---|---:|---:|---:|---:|---:|---:|
| `no-relation` | 661 | 541 | 12,512 | 2,437 | 275 | 203 |
| `abort-atom` 系 | 576 | 0 | 73,863 | 0 | 308 | 0 |
| `seq-registered` | 76 | 4 | 11,228 | 78 | 103 | 43 |
| `partial … read-outside` | 0 | 0 | 98 | 98 | 4 | 4 |
| `blackbox` 系 | 0 | 0 | 1 | 1 | 0 | 0 |
| `computed` | **0** | **0** | **0** | **0** | **0** | **0** |
| **合计 = D3** | **1,313** | **545** | **97,702** | **2,614** | **690** | **250** |

**在真正被考的那一步上,三颗芯片各自都是 0 次 computed。**

### 3.5 网表侧独立复核(不经工具,分母 D4)

不信归因代码,直接读网表文本。coral 的 26 根 intent 信号**全部是 `RvvCore` 的
端口**,所以点名它们的端口绑定只可能出现在 `module RvvCore` 的体内(名字作用域):

```
python3 - <<'EOF'
import json, re, collections
sig={s['parent'].split('.')[-1] for r in json.load(open('log/coral-npu/transport.json'))['transports'] for s in r['signals']}
src=open('benchmark/coral-npu/netlist/design.v').read().split('\n')
i=next(k for k,l in enumerate(src) if l.startswith('module RvvCore('))
j=i
while not src[j].startswith('endmodule'): j+=1
body=src[i:j+1]
def kind(e):
    e=e.strip()
    if re.fullmatch(r'\w+',e): return 'whole'
    if re.fullmatch(r"\d*'[hbdo][0-9a-fA-FxzXZ_]+",e) or re.fullmatch(r'\d+',e): return 'constant'
    if re.fullmatch(r'\w+\[[^\]]*\]',e): return 'slice'
    if e.startswith('{'): return 'concat'
    return 'computed'
b=[(m.group(1),m.group(2).rstrip(',')) for m in (re.match(r'\s*\.(\w+)\((.*)\),?$',l) for l in body) if m]
hit=[kind(e) for p,e in b if any(re.search(r'\b%s\b'%s,e) for s in sig)]
print('intent signals',len(sig),'| port bindings in module RvvCore',len(b),dict(collections.Counter(kind(e) for _,e in b)))
print('bindings whose RHS names an intent signal:',len(hit),dict(collections.Counter(hit)))
EOF
```

> `intent signals 26 | port bindings in module RvvCore 49 {'whole': 47, 'constant': 2}`
> `bindings whose RHS names an intent signal: 18 {'whole': 18}`

**这是旧证据 "34 个信号 / 47 条绑定 / 39 整根 · 8 切片 · 0 computed" 在 coral 上的
同形对照:26 个信号 / 18 条绑定 / 18 整根 · 0 切片 · 0 computed。**
(`RvvCore` 全部 49 条端口绑定本身是 47 整根 + 2 常量,连一条切片、一条拼接、一条
computed 都没有。)

第二跳同样可以离线复核。取本轮 log 里所有 depth-2 的非复位到达点,回网表数它们在
**各自模块体内**还有几条下游端口绑定点名它们:

```
python3 - <<'EOF'
import json, re, collections
def kind(e):
    e=e.strip()
    if re.fullmatch(r'\w+',e): return 'whole'
    if re.fullmatch(r"\d*'[hbdo][0-9a-fA-FxzXZ_]+",e) or re.fullmatch(r'\d+',e): return 'constant'
    if re.fullmatch(r'\w+\[[^\]]*\]',e): return 'slice'
    if e.startswith('{'): return 'concat'
    return 'computed'
for bench, rst in [('coral-npu','rvvcore_spec.rstn'), ('PLENA_full','plena_spec.rst')]:
    src=open('benchmark/%s/netlist/design.v'%bench).read().split('\n')
    bodies={}; i=0
    while i<len(src):
        m=re.match(r'^module (\S+)\s*\(', src[i])
        if m:
            j=i
            while j<len(src) and not src[j].startswith('endmodule'): j+=1
            bodies[m.group(1)]=src[i:j+1]; i=j
        i+=1
    arr={(r['module'], s['child_port'].split('.')[-1])
         for r in json.load(open('log/%s/transport.json'%bench))['transports'] if r['depth']==2
         for s in r['signals'] if s['reached'] and s['parent']!=rst}
    tot=collections.Counter(); dead=0
    for mod,nm in sorted(arr):
        body=bodies.get(mod) or bodies.get('\\'+mod)
        b=[m.group(2).rstrip(',') for m in (re.match(r'\s*\.(\w+)\((.*)\),?$',l) for l in body) if m]
        hit=[kind(e) for e in b if re.search(r'\b%s\b'%re.escape(nm), e)]
        if not hit: dead+=1
        tot.update(hit)
    print(bench,'depth-2 arrivals',len(arr),'| with ZERO onward port binding',dead,'| onward kinds',dict(tot))
EOF
```

> `coral-npu depth-2 arrivals 17 | with ZERO onward port binding 13 | onward kinds {'whole': 4}`
> `PLENA_full depth-2 arrivals 47 | with ZERO onward port binding 45 | onward kinds {'slice': 2, 'whole': 1}`

**这是本文最重要的一条测量。** coral 的 17 个第二跳到达点里,**13 个在自己模块体内
彻底没有下游端口绑定**——信号被模块体消费掉了(寄进队列、重新打包成别的名字),
不再作为端口绑定的右手边出现;剩下 4 个继续走的,4 条全是整根。PLENA 更极端:
47 个里 45 个没有下游端口绑定。

coral 的具体形状可逐行看:`RvvCore` 把 `inst_data` 整根交给
`frontend`(`design.v:1136`),`frontend` 里它进了寄存器队列
(`design.v:3309-3312`,`inst_q[k] <= inst_data_i[...]`),而 `frontend` 这个
4,649 行的模块**只有一个子实例**(`cmd_aligner`)。所以 log 上 `inst_data` 在
`cmd_aligner` 上是 `seq-registered`、在 `backend` 上是 `no-relation`——**不是撞上
computed 绑定,是没有绑定可撞。**

### 3.6 落地遭遇的构成:复位树占 99.6%(分母 D2)

```
python3 - <<'EOF'
import json, collections
for n,rst in [('coral-npu','rvvcore_spec.rstn'),('PLENA_full','plena_spec.rst'),('tiny-tpu','tpu_spec.rst')]:
    t=json.load(open('log/%s/transport.json'%n))['transports']
    w=collections.Counter(); dn=collections.Counter()
    for r in t:
        for s in r['signals']:
            if not s['reached']: continue
            w[s['parent']==rst]+=1
            if s['parent']!=rst: dn[r['depth']]+=1
    print(n,'D2',sum(w.values()),'| reset',w[True],'%.2f%%'%(100.0*w[True]/sum(w.values())),
          '| non-reset',w[False],'depths',sorted(dn.items()))
EOF
```

| | D2 落地遭遇 | 其中复位信号 | 占比 | 非复位 | 非复位到达的最深层 |
|---|---:|---:|---:|---:|---:|
| coral-npu | 34,850 | 34,720(`rstn`) | **99.63%** | **130** | **3** |
| PLENA_full | 171,572 | 170,912(`rst`) | **99.62%** | **660** | **4** |
| tiny-tpu | 615 | 440(`rst`) | 71.54% | 175 | 5 |

coral 非复位落地的深度直方图:depth 1 → 68、depth 2 → 53、depth 3 → 9。
PLENA:depth 1 → 158、2 → 291、3 → 126、4 → 85。

### 3.7 边界覆盖(分母:顶层可被点名的信号)

```
python3 - <<'EOF'
import json, re
for b,mod in [('coral-npu','RvvCore'),('PLENA_full','plena'),('tiny-tpu','tpu')]:
    src=open('benchmark/%s/netlist/design.v'%b).read().split('\n')
    i=next(k for k,l in enumerate(src) if l.startswith('module %s('%mod))
    j=i
    while not src[j].startswith('endmodule'): j+=1
    P=set(); W=set()
    for l in src[i:j+1]:
        m=re.match(r'\s*(input|output|inout)\s+(?:\[[^\]]*\]\s*)?(\S+);',l)
        if m: P.add(m.group(2))
        m=re.match(r'\s*(wire|reg)\s+(?:\[[^\]]*\]\s*)?(\S+);',l)
        if m: W.add(m.group(2))
    named={s['parent'].split('.')[-1] for r in json.load(open('log/%s/transport.json'%b))['transports'] for s in r['signals']}
    print('%-11s %-8s ports=%d internal=%d nameable=%d | named=%d in-set=%d'%(
        b,mod,len(P),len(W-P),len(P|W),len(named),len(named&(P|W))))
EOF
```

| | 顶层端口 | 顶层内部线 | 可点名合计 | intent 点名 | 覆盖 |
|---|---:|---:|---:|---:|---:|
| coral-npu(`RvvCore`,32 条 intent) | 51 | 35 | 86 | 26(26/26 在集合内) | **30.2%** |
| PLENA_full(`plena`,112 条 intent) | 78 | 189 | 267 | 38(38/38 在集合内) | **14.2%** |
| tiny-tpu(`tpu`,20 条 intent) | 15 | 28 | 43 | 25 个末段名,仅 20 个在集合内 | 不可比,见下 |

tiny-tpu 这一格**不与另外两颗并列解读**:它的 spec 直接点名
`tpu_spec.u_dut.systolic_inst.pe11.pe_enabled` 这种深层内部信号,不是一个纯边界
规范,所以它的"覆盖率"和"落地深度 5"都不是传播得远,是**起点就在里面**。
(旧口径的 268 与本文的 267 差 1,是文本正则与 σ 的口径差,不追。)

---

## 4. 判决

**预言未被证伪。** 逐条对照它说的三件事:

| 预言说的 | 测到的(coral 顶层) | 判 |
|---|---|---|
| intent 落在**整根/切片**绑定上 | 落地遭遇 34,850 次,**34,850 次是整根**(100%);切片 0;网表侧 18 条相关端口绑定 18 条整根 | ✅ 成立,且比预言更极端(纯整根) |
| **computed 接近零** | `COMPUTED-COMB` = **0**,分母 D1 = 130,500、D3 = 1,313、D4 = 18,三个分母下都是 0 | ✅ 是**严格的零**,不是"接近" |
| 反面判据:"若 coral 上大量撞 computed,说明是我们 spec 写法造成的" | 撞了 **0** 次 | ✅ 反面未触发 |

**所以"我们自己写 PLENA 的 spec 造成假象"这条假设被排除了。** coral 是别人的芯片,
条款由 RVV v1.0 定(`benchmark/coral-npu/spec/rvvcore_spec.sv` 头部逐条引 §3.4.2 /
§3.4.4 等),结果同形,而且更干净。

**但结论必须连着下面这句一起说,否则就是拿贫乏当胜利:**

> coral 的 0 次 computed,主要不是因为总线级信号一路整根接到底,而是因为**下降在
> 第 2–3 跳就结束了**。除复位外只有 130 次落地遭遇(D2 的 0.37%),最深 3 层;
> 17 个第二跳到达点里 13 个在自己模块体内根本没有下游端口绑定。信号不是撞上了
> computed 边被挡住,是**没有边可撞**——它在模块体里被寄存、被重新打包成另一个
> 名字,而 σ 只记端口绑定。

**这条软肋在 PLENA 上完全一样**(99.62% 复位、非复位 660 次、最深 4 层、47 个
第二跳到达点里 45 个无下游绑定),所以它不是 coral 特有,也不是 spec 作者造成的,
是**这类芯片顶层写法 + σ 只认端口绑定**的共同结果。

**因此论点该怎么改写(建议,待裁定)。** 原句"总线级信号被子模块整根接下去,
所以 renaming, not translation 能成立"事实上没错,但它**暗示了一个射程**,而射程
是没有的。诚实版本:

> 架构意图落在总线级信号上,这些信号在**第一跳**(有时第二跳)被整根接下去,
> 因此这一跳是纯改名而非翻译;再往下,信号在模块体内被寄存或重新打包,端口绑定
> 层面就不再有它。传播的射程因此是 **1–3 跳**,不是全树。三颗芯片上
> `COMPUTED-COMB` 一次都没遭遇,是真的零(探测器在语料上会发),但它是**射程之内**
> 的零,不是"整棵树上没有 computed"——全芯片绑定里 computed 是多数。

---

## 5. 对有效性的威胁(逐条,含反驳与残留)

### 5.1 复位树把数字撑起来了

D2 里 99.63%(coral)/ 99.62%(PLENA)是复位信号一根。复位被整根广播到全树,是
最平凡的整根绑定,**不构成"架构级总线信号被整根接下去"的证据**。
去掉它之后 coral 只剩 130 次落地遭遇。所有"整根占 100%"的说法都必须同时给出去掉
复位后的数(coral:130 次落地遭遇,仍然 100% 整根,0 computed)。

### 5.2 下降在深度 2–3 就停(PLAN-2c 已预告的那条)

`docs/PLAN-2c-concat-transport.md` §合拢与验收第 3 条写着:"若 coral 深度仍是 2,
那本身是发现(说明主干道的形状不是整员拼接),照实报。"**本文测到的正是这条**:
非复位到达最深 3 层。这改变了"遭遇"的意思——一次没走到的地方,不能算作"考过了
没撞上 computed"。§3.4 的前沿口径(D3)就是为这条设的,而在 D3 上答案仍是 0。

### 5.3 停下来的原因不是 computed 绑定,而是 σ 的收录范围

σ 只收 `port = <expr>` 形状的端口绑定(`src/transport/ConnectionMap.cpp:95-112`)。
coral 顶层的 `assign async_rd_addr = rt_rvs_rvv2rvs[36:32]`(`design.v:1165`)、
`frontend` 里的 `inst_q[k] <= inst_data_i[...]`(`design.v:3309-3312`)这类**模块体内
的重打包**,σ 一条也不收。所以本文报的 0 严格来说是:**"在端口绑定这个层面上,
intent 信号一次也没有落在 computed 绑定上"**;它不排除"在模块体内被 computed
表达式吃掉"。旧报告 §二那个 68.67% computed 的普查是**全部端口绑定**的构成,
和这个 0 **分母完全不同,不可相减**——这条纪律旧报告已经写死,本文沿用。
`PLAN-2c` 实现记录 §"公开的限度"里的输出侧拼接
(`.data_out({a,b})`,`ConnectionMap` 根本不收)是同一个限度的另一面。

### 5.4 "整根/切片"说的是绑定的形状,不是读法的形状

coral 的 spec 大量按位段读打包结构体(`vector_csr[2:0]`、`inst_data[59k+n-7]`,
出处见 `rvvcore_spec.sv` 头部的位表),但**切片发生在性质文本里,不在接线上**;
接线是整根。所以"0 条切片绑定"不等于"这些 intent 不读位段"。预言原句
"落在整根/切片绑定上"里的"切片"指的是后者,本文照后者计。

### 5.5 样本仍然小,只是不再是"我们自己写的"

coral 顶层 32 条 intent、26 根信号、18 条相关端口绑定。旧报告担心的
"34 个信号、47 条绑定,样本小"**没有被解决**,只解决了"spec 是我们自己写的"
那一半。三颗芯片的数并排后,总量仍在同一个量级。

### 5.6 log 早于 PLAN-2c 的拼接穿透

三份 log 都出自 PLAN-2c 里程碑 1 落地**之前**的二进制(§0)。那时多信号拼接绑定
一律以 `MULTI-SIGNAL-AGGREGATE` 拒绝——而三颗芯片上这个码的计数是
**0 / 0 / 0**(§3.3),说明 intent 信号在这一轮里**一次也没有碰到拼接绑定**,
所以拼接穿透落地不会把本文的 0 变成非 0(它只可能让下降走得更深,从而**创造出
新的遭遇机会**)。**PLAN-2c 落地后重跑,本文所有数字须重测**;结论方向未必变,
但"射程 1–3 跳"这个数一定会变。

### 5.7 前沿口径本身的假设

D3 的算法是"父实例带到了、本实例没带到"。它假设 log 里每个 `(property, instance)`
对都被枚举过——本轮确实如此(coral 每条性质恰好 1,305 个实例、PLENA 3,941、
tiny-tpu 90,`route_depth` 全为 0,无路由分叉),所以父子关系可以直接从实例路径
的字符串前缀读出。换一种运行方式(例如带 `--hops` 截断或路由分叉)这个口径要重算。

### 5.8 三颗芯片永不相加

本文所有表格都是并排。coral 的 0 是 coral 的,PLENA 的 0 是 PLENA 的;
"三颗芯片一共 0 次 computed / 1,201,680 次 signal-occurrence" 这种句子**不得出现**。

---

## 6. 需要 Leiqi 裁定

1. **预言的字面主语与被测对象已经分家。** 冻结原句说的是 coral 的 **decode 边界**;
   裁定 E3 之后 decode 不进表、本批未跑,而且它本身是 "4 full / 0 blocked /
   1 份产物"(`docs/PLAN-1c-chip-boundaries.md:42`)——**在那个边界上没有下降,
   预言在那里连被检验的机会都没有**。本文改测顶层,是把预言的**意图**(拿别人的
   芯片、别人的标准做判据)接了过来。请裁定:采纳"顶层边界即为该预言的判据"这一
   替换,还是把预言标记为"其原定边界已作废、结论不引用"。
2. **论点改写的措辞。** §4 末尾给了一个诚实版本("射程 1–3 跳")。这句话会进论文,
   它把原来一个**关于绑定形状**的论点改成一个**关于射程**的论点,是实质变更,请裁。
3. **要不要补一次能真正考到 computed 的实验。** 本文的零在射程之内是真的,但射程
   太短。真正能证伪原论点的实验是:**把 σ 扩到收模块体内的重打包**(至少收
   `assign` 链),再看 intent 信号是否撞 computed。这是 `ConnectionMap::record`
   层面的改动,PLAN-2c 实现记录已把它"报给裁定"。若不做,论文里"computed 0 次"
   这句必须显式带上"在端口绑定层面"这个限定语。
4. **PLAN-2c 落地后是否重跑并以新数字替换本文。** 见 §5.6。

---

## 7. 一键复算清单

从仓库根目录执行,每条对应上文一节。全部只读,不写任何文件。

| # | 目的 | 命令 |
|---|---|---|
| R0 | 二进制溯源 | `git diff --stat 83b75cb 766e2db -- src/` ;`stat -c '%y  %n' log/*/transport.json build/veval` |
| R1 | 冻结的预言逐字 | `git show 27195fd:报告.md \| sed -n '104,111p'` |
| R2 | 预言依据的旧证据 | `git show 27195fd:报告.md \| sed -n '85,102p'` |
| R3 | 探测器活着 | `grep -c 'COMPUTED-COMB' test/tools/baseline/computed_unit.head.txt` |
| R4 | 边的形状普查(§3.2) | §3.2 的 python 块 |
| R5 | 归因码普查(§3.3) | §3.3 的 python 块 |
| R6 | 前沿口径(§3.4) | §3.4 的 python 块 |
| R7 | 网表 hop-1 复核(§3.5) | §3.5 第一个 python 块 |
| R8 | 网表 hop-2 复核(§3.5) | §3.5 第二个 python 块 |
| R9 | 复位占比与深度(§3.6) | §3.6 的 python 块 |
| R10 | 边界覆盖(§3.7) | §3.7 的 python 块 |
| R11 | coral `inst_data` 的去向 | `sed -n '1136p;3254p;3309,3312p' benchmark/coral-npu/netlist/design.v` |
| R12 | E3 裁定原文 | `sed -n '67,82p' docs/PLAN-1d-rulings-execution.md` |
| R13 | decode 边界 4 full / 0 blocked | `sed -n '42,44p' docs/PLAN-1c-chip-boundaries.md` |

R4–R10 的 python 块用的都是 `json` + `re` 标准库,PLENA 的 477 MB log 一次载入约
6 秒 / 数 GB 内存。
