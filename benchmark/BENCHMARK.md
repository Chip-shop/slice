# The benchmark

Three subjects. Each is two folders and nothing else:

```
<SUBJECT>/design/rtl/       how the netlist is obtained
          design/netlist/   the netlist — the tool's input
          spec/             the intent — the tool's other input
```

**The tool's input is a netlist, not "a netlist from Yosys".** `design/rtl/`
records how we obtained ours — the patches and the synthesis recipe — so the
result is reproducible, but anyone may substitute a netlist from another
synthesiser. That separation is deliberate: it is also what makes the
"different synthesiser, same landings" check possible.

| | tracked | why |
|---|---|---|
| `design/rtl/*.patch` | yes | an experiment whose actual input is not in version control cannot be read back correctly — the drift mutation lived in a scratch directory for a week and its results were repeatedly explained with the wrong patch |
| `design/rtl/netlist.sh` | yes | the recipe is the other half of reproducibility |
| `design/rtl/src/` | **no** | borrowed, no licence to redistribute |
| `design/netlist/` | **no** | derived; rebuild it from the two above |
| `spec/` | yes | this is the artifact |

## The three

| | upstream | boundaries | spec entries |
|---|---|---|---|
| **PLENA** | borrowed, unreleased | 10 | 157 + 4 extension |
| **coral-npu** | public | 3 planned | 2 |
| **tiny-tpu** | public | — | — |

PLENA is the only one with a full specification today. coral-npu carries the
first entries whose evidence is an approved external standard rather than the
design itself, which is the gap PLENA cannot close: a rule read out of an
implementation and then proved against that implementation is close to
circular, and PLENA shipped no architecture document.

`design/rtl/drift-datapath/` and `drift-control/` are two different mutations
used by the drift experiment. They were once both called "drift", and their
results were reported with the wrong one attributed; the names now say which
is which.

Our own known-answer corpora are **not** here — they belong to the tool and
live in `test/tools/`.
