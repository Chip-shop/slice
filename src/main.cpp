// veval — transport formal properties across a SystemVerilog hierarchy.
//
// Subcommands are kept deliberately thin: they parse options, call into
// frontend/ and transport/, and print. Anything worth testing lives in those
// directories, not here.

#include "util/JsonEscape.h"
#include "util/AtomicOutput.h"
#include "util/ChildProcess.h"
#include "Config.h"
#include "qualify/Export.h"
#include "profile/GenerationProfile.h"

namespace generation = veval::profile;
#include "automaton/BuechiMonitor.h"
#include <ebmc/transition_system.h>
#include <util/format_expr.h>
#include <util/namespace.h>
#include <util/message.h>
#include <util/json.h>
#include <json/json_parser.h>

#include "frontend/ElaboratedDesign.h"
#include "frontend/FreeDontCare.h"
#include "frontend/InstanceHarness.h"
#include "symbolic/SymbolicEvaluator.h"
#include "symbolic/FieldLowering.h"
#include "transport/Certificate.h"
#include "transport/ConnectionMap.h"
#include "transport/Discharge.h"
#include "transport/SymbolicEval.h"
#include "transport/ModuleSpec.h"
#include "prove/Environment.h"
#include "prove/MonitorProof.h"
#include "prove/PremiseValidation.h"
#include "prove/ProductProof.h"
#include "prove/Redemption.h"
#include "prove/ResultWriter.h"
#include "prove/SbyEngine.h"
#include "evaluate/Evaluation.h"
#include "transport/PropertyTransport.h"
#include "transport/Reach.h"
#include "transport/ReachReport.h"
#include "transport/GraphExport.h"

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <regex>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

void usage() {
    std::cout
        << "veval — property transport across a SystemVerilog hierarchy\n"
           "\n"
           "Usage: veval sigma --top MODULE [options] FILE...\n"
           "\n"
           "Commands:\n"
           "  sigma            print the connection map of the top module\n"
           "  freex            rewrite a netlist's synthesis don't-cares into\n"
           "                   free values, one undriven wire each -- the\n"
           "                   model a PROVED verdict must come from\n"
           "  automaton        print each property as a monitor automaton\n"
           "  transport        push each property down each instantiation edge\n"
           "  symeval          symbolically evaluate a standalone decoder\n"
           "  explain          show the checked symbolic-evaluation chain for\n"
           "                   one property\n"
           "  contracts        emit the environment contracts sigma already\n"
           "                   states -- tied-off inputs. Not broadcast intent\n"
           "                   and never counted with it\n"
           "  reach            which modules a specification at this boundary\n"
           "                   could ever touch, before any is written\n"
           "  prove            transport, then prove each property on the\n"
           "                   child alone\n"
           "  evaluate         decide every property twice -- monolithically\n"
           "                   at the top and transported to each child --\n"
           "                   and report the difference\n"
           "\n"
           "Options:\n"
           "  --top MODULE     top module (required)\n"
           "  --json           emit JSON instead of text\n"
           "  --certificate F  write a transport certificate to F, for the\n"
           "                   independent checker (transport only)\n"
           "  --certificate-hops N  bounded evidence closure (default 3)\n"
           "  --json-out FILE  also write the JSON report to FILE, so one run\n"
           "                   serves both a reader and the manifest\n"
           "  -I PATH          Verilog include path (repeatable)\n"
           "  -D NAME[=VALUE]  preprocessor define (repeatable)\n"
           "  --verilog        parse as Verilog rather than SystemVerilog\n"
           "  --engine NAME    k-induction, bdd or ic3; default is bounded\n"
           "  --bound N        bound for bounded model checking (default 10)\n"
           "  -v N             frontend verbosity, 0 (silent) to 10\n"
           "  --property SUBSTR keep only properties whose name contains\n"
           "                   SUBSTR (repeatable); the default is all of\n"
           "                   them, including the design's own assertions\n"
           "  --timeout S      evaluate: kill an attempt after S seconds and\n"
           "                   record it as a timeout (default: no limit)\n"
           "  --tainted FILE   evaluate: signals carrying a synthesis\n"
           "                   don't-care, one per line, as written by\n"
           "                   `freex --list'. Each verdict then reports\n"
           "                   whether one could have reached what the\n"
           "                   property observes\n"
           "  --out PATH       the tool's product. transport: a directory,\n"
           "                   one <module>_spec.sv (Tier-1 and the design's\n"
           "                   own constants) plus one\n"
           "                   Tier2/<module>_notes.md (Tier-2 pointers) per\n"
           "                   module that received anything. freex: the\n"
           "                   rewritten netlist\n"
           "  --result-layout  transport: write the unified Result layout\n"
           "                   (products/, tier2/, by-verdict/, README.md and\n"
           "                   manifest.json) below --out\n"
           "  --config FILE    transport: the run's settings file (a TOML\n"
           "                   subset: symeval, symeval_cone_cap,\n"
           "                   symeval_timeout, environment_profile, placement,\n"
           "                   and an [engine] table parsed but not yet applied).\n"
           "  --placement single-path|split  transport: single-path (default) is\n"
           "                   the paper's rule, one chain per property ending at\n"
           "                   the parent when two children share its signals or\n"
           "                   the child only reads them; split keeps every\n"
           "                   landing, assumptions by direction included\n"
           "                   The FILE WINS over the flags -- see src/Config.h\n"
           "                   -- and the merged values are written to\n"
           "                   <log>/effective_config.json\n"
           "  --generation-profile PATH  transport: flushed diagnostic phase JSONL\n"
           "  --symeval        transport: enable checked through-logic symbolic\n"
           "                   evaluation\n"
           "  --no-symeval     transport: keep binding-only transport (default)\n"
           "  --symeval-cone-cap N  maximum combinational cone cells (default 2000)\n"
           "  --symeval-timeout S  seconds for one symbolic-evaluation obligation\n"
           "                   (default 60)\n"
           "  --symeval-crosscheck  compare cvc5 with the native identity checker\n"
           "  --constraints FILE  symeval: bit-mapping constraints (`x[hi:lo] ->\n"
           "                   y[hi:lo]' or `x -> false'); no file uses the\n"
           "                   public native corpus\n"
           "  --prove          transport: decide each Tier-1 entry against the\n"
           "                   child alone, in the same run, and write the\n"
           "                   verdict into its `proof:' line and into\n"
           "                   <log>/verdicts.json. Off by default; the engine\n"
           "                   then defaults to k-induction, since a bounded\n"
           "                   one can never produce a proof\n"
           "  --prove-timeout S  transport: seconds per attempt before it is\n"
           "                   written `unknown (timeout Ns)' (default 60;\n"
           "                   0 = no limit)\n"
           "  --prove-memory G transport: gigabytes of address space per\n"
           "                   attempt; exhaustion is written `unknown (memory\n"
           "                   cap NG)' rather than deciding the run's fate\n"
           "                   (default 32; 0 = no cap)\n"
           "  --scout-bound N  transport: after an attempt that ends unknown,\n"
           "                   one bounded run of the same obligation at bound\n"
           "                   N, whose `refuted' or `bounded-clean' replaces\n"
           "                   the unknown (default 20; 0 = no scout)\n"
           "  --scout-timeout S  transport: seconds for that bounded run\n"
           "                   (default 30)\n"
           "  --environment-profile MODE  transport: `full' (default),\n"
           "                   `isolation' (no transported assumptions), or\n"
           "                   `allowlist' (entries from --environment-allowlist)\n"
           "  --environment-allowlist FILE  one transported assumption as\n"
           "                   instance<TAB>property per line for `allowlist'\n"
           "  --cover-antecedent  transport --redeem: bounded-cover each\n"
           "                   target implication's antecedent; the separate\n"
           "                   <log>/cover.json says refuted = reached\n"
           "  --cover-bound N  bound for --cover-antecedent (default 25)\n"
           "  --escalate NAME  transport --prove: after the in-process\n"
           "                   attempt AND the BMC scout have both left a\n"
           "                   landing `unknown' -- and on the whole-design\n"
           "                   landings this tool declines to attempt, where\n"
           "                   an outside monolithic engine is the whole\n"
           "                   comparison -- hand that landing to an\n"
           "                   outside engine and record its answer on the\n"
           "                   same row, with the engine named. `sby' is the\n"
           "                   only name: stock SymbiYosys + boolector, over\n"
           "                   the same instance, the same property and the\n"
           "                   same premise set. Off by default, and a run\n"
           "                   without it is byte-identical to one before the\n"
           "                   flag existed. Liveness properties are REFUSED\n"
           "                   rather than encoded, a refutation is reported\n"
           "                   only after its counterexample is audited\n"
           "                   against the premises, and nothing already\n"
           "                   decided is ever revisited\n"
           "  --escalate-timeout S  seconds per ladder stage (default 600)\n"
           "  --escalate-memory G  gigabytes of address space per stage\n"
           "                   (default 32; 0 = no cap)\n"
           "  --escalate-ladder L  the stages, `mode:depth' comma-separated\n"
           "                   (default `prove:5,prove:10,bmc:25')\n"
           "  --escalate-work DIR  where the cells go -- one directory per\n"
           "                   landing, holding the wrapper, the solver's own\n"
           "                   output and the counterexample. Defaults to\n"
           "                   <log>/sby/, and one of the two is required:\n"
           "                   evidence a verdict points at has to be written\n"
           "                   somewhere a reader can find it\n"
           "  --escalate-adapter F  scripts/sby_engine.py, when it is not\n"
           "                   beside the binary (or $VEVAL_SBY_ADAPTER)\n"
           "  --escalate-oss-cad DIR  the OSS CAD Suite's bin directory\n"
           "                   (default ~/.local/oss-cad-suite/bin)\n"
           "  --validate-premises  transport: decide a FORMAL proof\n"
           "                   obligation for every assumption the run\n"
           "                   plants -- transported assume copies, derived\n"
           "                   tie-off/clamp premises, reset-contract\n"
           "                   copies -- each asserted in the context that\n"
           "                   justifies it, under that context's own full\n"
           "                   premise set and the same budgets as --prove.\n"
           "                   Works with or without --prove and touches no\n"
           "                   existing record: the result goes to\n"
           "                   <log>/premise_validation.json (so --log is\n"
           "                   required), refutation traces to\n"
           "                   <log>/premise_cex/. Authored assumptions at\n"
           "                   the top boundary are recorded as disclosed\n"
           "                   trust -- the environment is not ours to\n"
           "                   prove. Any refutation is printed loudly: a\n"
           "                   premise the tool planted does not follow in\n"
           "                   the context that was supposed to justify it\n"
           "  --trace-signals N  transport: signals per timeframe in a\n"
           "                   refutation's counterexample trace\n"
           "                   (<log>/cex/*.txt, written only for a refuted\n"
           "                   entry). The signals the property and its\n"
           "                   premises name come first, and what the cap cut\n"
           "                   is stated in the file (default 200; 0 = no cap)\n"
           "  --log DIR        transport: write the machine-readable record\n"
           "                   to DIR -- transport.json, the verdicts\n"
           "                   `--prove' decided, and discharge.json: which\n"
           "                   instance owes each assumption the product\n"
           "                   grants, and what became of it. What\n"
           "                   experiments read\n"
           "  --list PATH      freex: where to write the generated names\n"
           "  --memory G       evaluate: cap each attempt at G gigabytes of\n"
           "                   address space; exhaustion is a recorded verdict\n"
           "                   rather than a property of the host\n"
           "  --boundary INST  reach: start from this instance rather than the\n"
           "                   top module\n"
           "  --to INST        reach: list the boundary signals that arrive at\n"
           "                   INST, which is what a property may be built of\n"
           "  --boundary-depth N  reach: try every instance down to depth N as\n"
           "                   a boundary, and report a greedy cover\n"
           "  --internal       reach: let the boundary be every signal declared\n"
           "                   in the module, not only its ports -- a decoded\n"
           "                   instruction bundle is an interface too\n"
           "  --min-signals N  reach: count a module covered only when N\n"
           "                   boundary signals arrive (default 3; two is the\n"
           "                   clock and the reset)\n"
           "  --min-depth N    evaluate: only decide properties that landed\n"
           "                   at least N levels down (1 = a direct child)\n"
           "  --no-monolithic  evaluate: skip the whole-design baseline\n"
           "  --entailment     evaluate: assume the properties a module-only\n"
           "                   author could have written and assert the ones\n"
           "                   they could not, to see whether transport\n"
           "                   delivers anything the module's own source does\n"
           "                   not already contain\n";
}

struct Invocation {
    std::string command;
    std::string program;
    veval::frontend::ElaborateOptions options;
    bool json = false;
    std::string engine;
    // Whether --engine was given at all. The bounded engine IS the empty
    // name, so "not chosen" and "chosen bounded" are otherwise the same
    // value, and transport --prove has to tell them apart.
    bool engineChosen = false;
    std::size_t bound = 10;
    bool skipMonolithic = false;
    bool entailment = false;
    bool showTrans = false;
    bool blind = false;
    // `--out': the tool's PRODUCT. For transport, a directory of per-module
    // specification files; for freex, the rewritten netlist. Everything else
    // any command prints is a log.
    std::string outPath;
    bool unifiedResultLayout = false;
    bool symEval = false;
    std::string generationProfile;
    std::size_t symEvalConeCap = 2000;
    double symEvalTimeoutSeconds = 60;
    bool symEvalCrosscheck = false;
    std::string symEvalConstraints;
    std::string explainProperty;
    // `--log': where transport writes its machine-readable record. The
    // experiment reads this; the tool's product never depends on it.
    std::string logDir;
    std::string freeXList;
    std::string taintList;
    std::string certificate;
    std::size_t certificateHops = veval::transport::defaultEvidenceHops;
    std::string jsonOut;
    double timeoutSeconds = 0;
    double memoryLimitGb = 0;
    // `--validate-premises': the pass that owes every planted assumption a
    // formal proof obligation in its justifying context. Independent of
    // `--prove' -- the obligations are about the transport and the premise
    // derivation, not about the campaign's verdicts -- and additive: it
    // writes premise_validation.json and nothing else.
    bool validatePremises = false;
    // transport --prove and its two valves. Separate from --timeout/--memory,
    // which belong to `evaluate': one command's budget is not the other's.
    bool prove = false;
    double proveTimeoutSeconds = 60;
    // Both valves are RULED (Leiqi, the proving round): 60 seconds and, since
    // the refinement round, 32 gigabytes per attempt -- raised from 8, where
    // the cap was firing on attempts a workstation could have finished and so
    // the budget rather than the module was deciding the table. The memory
    // valve defaults to a budget rather than to no cap all the same: an
    // uncapped attempt makes the verdict a property of whichever host it ran
    // on, which is not a verdict. `--prove-memory 0' still asks for no cap,
    // explicitly and on the record.
    double proveMemoryGb = 32;
    // The BMC scout, ruled in the same round: one bounded attempt after an
    // unknown, at this bound and this clock. `--scout-bound 0' turns it off.
    std::size_t scoutBound = 20;
    double scoutTimeoutSeconds = 30;
    // How many signals a counterexample trace writes per timeframe before it
    // says what it cut. A cap, not a budget: it exists so that a refutation
    // on a chip submodule leaves readable evidence rather than a megabyte of
    // every wire the engine kept, and it is on the command line because a
    // reader chasing one signal down a wide module should be able to raise it
    // without editing the tool. `0' asks for no cap, explicitly.
    std::size_t traceSignals = 200;
    // `--escalate NAME': the outside engine a landing is handed to after the
    // in-process attempt and the BMC scout have both left it unknown. Empty
    // is the default and the whole of the default behaviour -- with no name
    // here, not one line of prove/SbyEngine.cpp is reached and the run writes
    // the files it wrote before the flag existed.
    // `--redeem FILE': the redemption pass (Leiqi, 2026-08-13). Decide ONLY
    // the landings the file names -- the frozen ledgers' unknowns -- at the
    // big budget, batched per instance context, whole-design landings
    // attempted in-process. See prove/Redemption.h. Uncommitted measurement
    // driver; the production pass is untouched when the flag is absent.
    std::string redeemTargets;
    double redeemSharedMemoryGb = 0;
    double redeemDeadlineEpoch = 0;
    bool coverAntecedent = false;
    std::size_t coverBound = 25;
    std::string escalate;
    double escalateTimeoutSeconds = 600;
    double escalateMemoryGb = 32;
    std::string escalateLadder = "prove:5,prove:10,bmc:25";
    std::string escalateWork;
    std::string escalateAdapter;
    std::string escalateOssCad;
    std::size_t minDepth = 1;
    std::string boundary;
    std::string reachTo;
    std::size_t boundaryDepth = 0;
    std::size_t minSignals = 3;
    bool internalBoundary = false;
    std::vector<std::string> propertyFilters;
    std::string environmentProfile = "full";
    std::string environmentAllowlist;
    // `--placement single-path|split': see transport::singlePathPlacement.
    std::string placement = "single-path";
    // `--config FILE': the run's settings file. Parsed after the command
    // line and applied OVER it -- see Config.h for why that direction.
    std::string configPath;
    veval::Config config;
    // The command line verbatim, for the effective record. Nothing reads it
    // to decide behaviour; it exists so that `effective_config.json' can say
    // what was asked for as well as what was used.
    std::vector<std::string> argv;
};

// Hand-rolled rather than reusing the frontend's option parser, so that
// veval's own interface does not drift with hw-cbmc's.
Invocation parseArgs(int argc, char** argv) {
    Invocation invocation;
    if (argc < 2) throw std::runtime_error("expected a command");

    invocation.command = argv[1];
    // How this binary was invoked, kept for one purpose: finding
    // scripts/sby_engine.py beside it when `--escalate sby' asks for it and
    // no path was given. A tool that guessed a compiled-in path would be
    // right on one checkout and quietly wrong on the next.
    invocation.program = argv[0];
    for (int i = 0; i < argc; i++) invocation.argv.push_back(argv[i]);

    for (int i = 2; i < argc; i++) {
        std::string arg = argv[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= argc)
                throw std::runtime_error("option " + arg + " needs a value");
            return argv[++i];
        };

        if (arg == "--top" || arg == "--module") {
            invocation.options.top = next();
        } else if (arg == "--json") {
            invocation.json = true;
        } else if (arg == "-I") {
            invocation.options.includePaths.push_back(next());
        } else if (arg == "-D") {
            invocation.options.defines.push_back(next());
        } else if (arg == "--engine") {
            invocation.engine = next();
            // `--engine sby' IS REFUSED, and the refusal is the design.
            //
            // `--engine' names the engine of the in-process attempt, and its
            // value is handed to the vendored solver as a mode. sby is not
            // one of those: it is a different encoding, a different algorithm
            // and a different solver, reached by a different code path, and
            // it can only answer AFTER an in-process attempt has left the row
            // unknown -- there is nothing for it to be the first answer to.
            // Accepting the name here would let a run ask for sby and get the
            // bounded engine, which is the kind of silent substitution the
            // proof table cannot survive.
            if (invocation.engine == "sby")
                throw std::runtime_error(
                    "--engine names the in-process engine (k-induction, bdd, "
                    "ic3, bounded); sby is an escalation engine and is asked "
                    "for with `--escalate sby', which runs it only on a "
                    "landing the in-process attempt left unknown");
            // The bounded engine is the empty name internally, and `bounded'
            // is what every message in this tool calls it. Without this there
            // is no way to ASK for it -- only to omit the option -- and
            // `transport --prove' reads an omitted engine as k-induction,
            // which would leave the bounded path unreachable from the CLI.
            if (invocation.engine == "bounded") invocation.engine.clear();
            invocation.engineChosen = true;
        } else if (arg == "--bound") {
            invocation.bound = std::stoul(next());
        } else if (arg == "--property") {
            invocation.propertyFilters.push_back(next());
        } else if (arg == "--environment-profile") {
            invocation.environmentProfile = next();
        } else if (arg == "--placement") {
            invocation.placement = next();
            if (invocation.placement != "single-path" && invocation.placement != "split")
                throw std::runtime_error("--placement must be single-path or split");
        } else if (arg == "--environment-allowlist") {
            invocation.environmentAllowlist = next();
        } else if (arg == "--config") {
            invocation.configPath = next();
        } else if (arg == "--memory") {
            invocation.memoryLimitGb = std::stod(next());
        } else if (arg == "--timeout") {
            invocation.timeoutSeconds = std::stod(next());
        } else if (arg == "--boundary") {
            invocation.boundary = next();
        } else if (arg == "--boundary-depth") {
            invocation.boundaryDepth = std::stoul(next());
        } else if (arg == "--min-signals") {
            invocation.minSignals = std::stoul(next());
        } else if (arg == "--internal") {
            invocation.internalBoundary = true;
        } else if (arg == "--to") {
            invocation.reachTo = next();
        } else if (arg == "--min-depth") {
            invocation.minDepth = std::stoul(next());
        } else if (arg == "--no-monolithic") {
            invocation.skipMonolithic = true;
        } else if (arg == "--list") {
            invocation.freeXList = next();
        } else if (arg == "--tainted") {
            invocation.taintList = next();
        } else if (arg == "--certificate") {
            invocation.certificate = next();
        } else if (arg == "--certificate-hops") {
            invocation.certificateHops = std::stoul(next());
            if (invocation.certificateHops == 0)
                throw std::invalid_argument("--certificate-hops must be positive");
        } else if (arg == "--json-out") {
            invocation.jsonOut = next();
        } else if (arg == "--hops") {
            // Diagnostic only. Published runs use the frozen bound; this
            // exists so "no path within 4" and "no path at all" can be told
            // apart, which is a measurement nobody can make otherwise.
            veval::transport::sequentialHops = std::stoul(next());
        } else if (arg == "--prove") {
            invocation.prove = true;
        } else if (arg == "--validate-premises") {
            invocation.validatePremises = true;
        } else if (arg == "--prove-timeout") {
            invocation.proveTimeoutSeconds = std::stod(next());
        } else if (arg == "--prove-memory") {
            invocation.proveMemoryGb = std::stod(next());
        } else if (arg == "--redeem") {
            invocation.redeemTargets = next();
        } else if (arg == "--redeem-shared-memory") {
            invocation.redeemSharedMemoryGb = std::stod(next());
        } else if (arg == "--redeem-deadline") {
            invocation.redeemDeadlineEpoch = std::stod(next());
        } else if (arg == "--cover-antecedent") {
            invocation.coverAntecedent = true;
        } else if (arg == "--cover-bound") {
            invocation.coverBound = std::stoul(next());
        } else if (arg == "--scout-bound") {
            invocation.scoutBound = std::stoul(next());
        } else if (arg == "--scout-timeout") {
            invocation.scoutTimeoutSeconds = std::stod(next());
        } else if (arg == "--escalate") {
            invocation.escalate = next();
        } else if (arg == "--escalate-timeout") {
            invocation.escalateTimeoutSeconds = std::stod(next());
        } else if (arg == "--escalate-memory") {
            invocation.escalateMemoryGb = std::stod(next());
        } else if (arg == "--escalate-ladder") {
            invocation.escalateLadder = next();
        } else if (arg == "--escalate-work") {
            invocation.escalateWork = next();
        } else if (arg == "--escalate-adapter") {
            invocation.escalateAdapter = next();
        } else if (arg == "--escalate-oss-cad") {
            invocation.escalateOssCad = next();
        } else if (arg == "--trace-signals") {
            invocation.traceSignals = std::stoul(next());
        } else if (arg == "--out") {
            invocation.outPath = next();
        } else if (arg == "--result-layout") {
            invocation.unifiedResultLayout = true;
        } else if (arg == "--generation-profile") {
            invocation.generationProfile = next();
        } else if (arg == "--symeval") {
            invocation.symEval = true;
        } else if (arg == "--no-symeval") {
            invocation.symEval = false;
        } else if (arg == "--symeval-cone-cap") {
            invocation.symEvalConeCap = std::stoul(next());
        } else if (arg == "--symeval-timeout") {
            invocation.symEvalTimeoutSeconds = std::stod(next());
        } else if (arg == "--symeval-crosscheck") {
            invocation.symEvalCrosscheck = true;
        } else if (arg == "--constraints") {
            invocation.symEvalConstraints = next();
        } else if (arg == "--log") {
            invocation.logDir = next();
        } else if (arg == "--blind") {
            invocation.blind = true;
        } else if (arg == "--show-trans") {
            invocation.showTrans = true;
        } else if (arg == "--entailment") {
            invocation.entailment = true;
        } else if (arg == "--verilog") {
            invocation.options.systemVerilog = false;
        } else if (arg == "--systemverilog") {
            // Already the default. Accepted so that a script driving ebmc
            // and veval alike does not need to know which it is talking to.
            invocation.options.systemVerilog = true;
        } else if (arg == "-v") {
            invocation.options.verbosity =
                static_cast<unsigned>(std::stoul(next()));
        } else if (arg.rfind("-I", 0) == 0 && arg.size() > 2) {
            invocation.options.includePaths.push_back(arg.substr(2));
        } else if (arg.rfind("-D", 0) == 0 && arg.size() > 2) {
            invocation.options.defines.push_back(arg.substr(2));
        } else if (!arg.empty() && arg[0] == '-') {
            throw std::runtime_error("unknown option " + arg);
        } else if (invocation.command == "explain" &&
                   invocation.explainProperty.empty()) {
            invocation.explainProperty = arg;
        } else {
            invocation.options.files.push_back(arg);
        }
    }

    return invocation;
}

// The settings file, applied over the command line.
//
// Config wins. A driver script that still carries a flag the campaign's
// settings file has since changed must not quietly run the old value, and a
// reader who has the settings file must not have to also reconstruct the
// shell line to know what ran. Anything the file does not mention keeps
// whatever the flag, or the tool's own default, put there.
void applyConfig(Invocation& invocation) {
    if (invocation.configPath.empty()) return;

    // `--config' belongs to `transport'. Every field in the file names a
    // valve of the transport pass, and a flag silently ignored is a flag a
    // reader believes took effect.
    if (invocation.command != "transport")
        throw std::runtime_error(
            "--config belongs to `transport', whose valves it sets; `" +
            invocation.command + "' has none of them");

    invocation.config = veval::readConfig(invocation.configPath);
    const auto& config = invocation.config;

    // ONE DEFAULT PER VALVE (checkpoint 3, ruled 2026-09-05). A field the
    // file does not mention keeps whatever the flag, or the tool's own
    // default, put there -- and nothing else.
    //
    // The rejected alternative was a second default for files: `--symeval'
    // off with no file, on with a file that does not mention it. It would
    // surprise anyone writing a minimal config, and worse, the effective
    // record would have to write `config' for a field the file never named,
    // which is a false provenance in the one file whose job is provenance.
    // Production turns symeval on by SAYING SO, in config/production.toml,
    // which states every value anyway.
    if (config.symEval) invocation.symEval = *config.symEval;
    if (config.symEvalConeCap)
        invocation.symEvalConeCap =
            static_cast<std::size_t>(*config.symEvalConeCap);
    if (config.symEvalTimeoutSeconds)
        invocation.symEvalTimeoutSeconds = *config.symEvalTimeoutSeconds;
    if (config.environmentProfile)
        invocation.environmentProfile = *config.environmentProfile;
    if (config.placement) invocation.placement = *config.placement;

    // `engine' is parsed, validated and recorded, and it is NOT applied:
    // the engine adapter is a later spec. Recording it now means a settings
    // file written today survives that spec landing; applying it now would
    // mean the file's engine line decided nothing while looking as though it
    // did.
}

veval::transport::EnvironmentProfile environmentProfile(
    const Invocation& invocation) {
    using Mode = veval::transport::EnvironmentProfileMode;
    veval::transport::EnvironmentProfile profile;
    if (invocation.environmentProfile == "full") {
        profile.mode = Mode::Full;
    } else if (invocation.environmentProfile == "isolation") {
        profile.mode = Mode::Isolation;
    } else if (invocation.environmentProfile == "allowlist") {
        profile.mode = Mode::Allowlist;
        std::ifstream names(invocation.environmentAllowlist);
        if (!names)
            throw std::runtime_error(
                "--environment-profile allowlist needs a readable "
                "--environment-allowlist FILE");
        std::string line;
        while (std::getline(names, line)) {
            if (line.empty() || line.front() == '#') continue;
            const auto separator = line.find('\t');
            if (separator == std::string::npos)
                throw std::runtime_error(
                    "--environment-allowlist lines must be "
                    "instance<TAB>property");
            profile.assumptions.push_back(
                {line.substr(0, separator), line.substr(separator + 1)});
        }
    } else {
        throw std::runtime_error(
            "--environment-profile must be full, isolation, or allowlist");
    }
    return profile;
}

// Contracts the DESIGN states about itself, as opposed to intent carried down.
//
// A tied-off port is a fact sitting in sigma: `.a(4'b0101)' says that child's
// input is that constant, always. Verified on its own, the child's inputs are
// free and a great many of its own properties are then unprovable; handing it
// this one line often makes them provable. It costs nothing to extract -- the
// binding is already classified.
//
// It is NOT broadcast intent, and the paper must never merge the two. An
// intent carried down says something the module's own source does not contain
// -- that is what the entailment experiment measured, 109 not entailed. A
// tie-off is by construction entailed by the design: it is written in this
// module's own instantiation context. Useful engineering, different claim,
// separate column.
int runContracts(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto edges = veval::transport::connectionMap(design.transitionSystem());

    std::size_t emitted = 0, instances = 0;
    for (const auto& edge : edges) {
        std::size_t here = 0;
        for (const auto& binding : edge.bindings) {
            if (binding.kind != veval::transport::BindingKind::Constant)
                continue;
            if (binding.isOutput) continue;
            if (here == 0) {
                std::cout << "\n// " << edge.instance << " : " << edge.module
                          << "\n";
                instances++;
            }
            std::cout << "sigma_tie_" << emitted << ": assume property (@("
                      << "posedge clk) "
                      << veval::frontend::displayName(
                             id2string(binding.port.get_identifier()))
                      << " == " << format(binding.parentExpr) << ");\n";
            here++;
            emitted++;
        }
    }
    std::cerr << emitted << " tie-off contract(s) over " << instances
              << " instance(s)\n";
    return 0;
}

int runSigma(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);

    // `--show-trans' prints the transition relation instead of sigma.
    //
    // Sigma is read from invar(), and a register is not there: `always_ff
    // q <= d' appears in trans() as `next(q) == d' and nowhere in invar(),
    // which is why an observation naming d is reported as unrelated to a
    // child whose port is bound to q. Attribution has to read trans() to say
    // otherwise, and the shape it must read had never been looked at. This
    // is that window -- small, and worth keeping: the next person to wonder
    // what the transition relation looks like should not have to write a
    // program.
    if (invocation.showTrans) {
        std::cout << format(
                         design.transitionSystem().trans_expr.trans())
                  << "\n";
        return 0;
    }
    auto edges = veval::transport::connectionMap(design.transitionSystem());

    if (invocation.json)
        veval::transport::writeJson(edges, std::cout);
    else
        veval::transport::writeText(edges, std::cout);

    return 0;
}

int runAutomaton(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto set = veval::automaton::filter(
        veval::automaton::monitors(design.transitionSystem(),
                                   design.messageHandler()),
        invocation.propertyFilters);

    if (invocation.json)
        veval::automaton::writeJson(set, std::cout);
    else
        veval::automaton::writeText(set, std::cout);

    return set.monitors.empty() && !set.unsupported.empty() ? 1 : 0;
}

int runReach(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    // Every candidate boundary down to a given depth, in one elaboration.
    //
    // This is the measurement the coverage question turns on. A chip boundary
    // reaches only the modules its ports actually touch; everything else gets
    // the clock and the reset and nothing else, which no property can be
    // built from. Whether a design is coverable at all is therefore a
    // question about a SET of boundaries, and answering it by hand is a
    // separate elaboration per candidate.
    if (invocation.boundaryDepth != 0) {
        auto top = veval::frontend::displayName(design.topInstance());

        std::vector<std::string> candidates{top};
        for (const auto& edge : edges) {
            auto depth = static_cast<std::size_t>(
                std::count(edge.instance.begin(), edge.instance.end(), '.'));
            if (depth <= invocation.boundaryDepth)
                candidates.push_back(edge.instance);
        }

        // A module is only worth counting when enough of the boundary
        // arrives to write something. Two signals is the clock and the
        // reset.
        const std::size_t useful = invocation.minSignals;

        std::cout << "boundaries down to depth " << invocation.boundaryDepth
                  << ", counting a module covered when at least " << useful
                  << " boundary signals arrive\n\n";
        std::cout << "  MODULES  PORTS  BOUNDARY\n";

        std::vector<std::pair<std::string, std::set<std::string>>> coverage;

        for (const auto& candidate : candidates) {
            auto one = veval::transport::reach(design.transitionSystem(),
                                               candidate, edges, aliases,
                                               invocation.internalBoundary);

            std::set<std::string> modules;
            for (const auto& reached : one.reached) {
                if (reached.signals < useful) continue;
                modules.insert(
                    reached.module.substr(0, reached.module.find('$')));
            }

            if (modules.empty()) continue;

            std::cout << "  " << modules.size() << "	   "
                      << one.boundarySignals << "	  " << candidate << "\n";
            coverage.emplace_back(candidate, std::move(modules));
        }

        // Greedy set cover: the marginal value of each further boundary is
        // what a reader wants, not the total.
        std::set<std::string> union_;
        std::cout << "\ngreedy cover -- each line is the next boundary that "
                     "adds the most:\n";
        std::cout << "  TOTAL  ADDED  BOUNDARY\n";

        while (true) {
            const std::pair<std::string, std::set<std::string>>* best = nullptr;
            std::size_t bestGain = 0;

            for (const auto& entry : coverage) {
                std::size_t gain = 0;
                for (const auto& module : entry.second)
                    if (union_.count(module) == 0) gain++;
                if (gain > bestGain) bestGain = gain, best = &entry;
            }

            if (best == nullptr) break;
            union_.insert(best->second.begin(), best->second.end());
            std::cout << "  " << union_.size() << "	  +" << bestGain << "	  "
                      << best->first << "\n";
        }

        std::cout << "\n" << union_.size()
                  << " module(s) coverable from these boundaries together\n";
        return 0;
    }

    // Default boundary is the top module; --boundary names any instance.
    auto boundary = invocation.boundary.empty()
                        ? veval::frontend::displayName(design.topInstance())
                        : invocation.boundary;

    auto result =
        veval::transport::reach(design.transitionSystem(), boundary, edges,
                                aliases, invocation.internalBoundary);

    if (!invocation.reachTo.empty())
        veval::transport::writeTo(result, invocation.reachTo, std::cout);
    else if (invocation.json)
        veval::transport::writeJson(result, std::cout);
    else
        veval::transport::writeText(result, std::cout);

    return 0;
}

// Say which properties never became monitors, and why.
//
// A refusal that only happens internally is indistinguishable from a
// property that was never written. The X/Z guard makes this concrete: a
// specification using `===' is silently absent from the results unless the
// refusal is printed, and the author has no way to learn that their property
// was dropped rather than transported.
//
// Written to stderr so it cannot corrupt the stdout the analysis scripts
// parse.
void reportRefusals(const veval::automaton::MonitorSet& set) {
    for (const auto& refused : set.unsupported)
        std::cerr << "not converted -- " << refused.property << ": "
                  << refused.reason << "\n";
}

// Refuse to run when an entry claimed the reserved prefix and is an ASSERT.
//
// `reset_contract...' is a label convention, and a convention has no compiler
// behind it. An entry that begins with it and is an ASSERT is swallowed in one
// of two ways depending on which signals it names -- both measured on a
// corpus, both once silent:
//
//   over an output   it is not an obligation (reset contracts are excluded
//                    from the product and from --prove) and not a premise
//                    (its signals are not all inputs), so it disappears
//                    entirely: no verdict, no line in any file, no count.
//   over inputs only it becomes an INITIAL-STATE PREMISE. An assertion the
//                    boundary wrote as an obligation is then granted to the
//                    engine instead of being discharged, which is the one
//                    direction that can make a proof succeed.
//
// RULING 8 (Leiqi, 2026-08-04): this is a HARD ERROR and not a warning. The
// prefix has no legal `assert' use at all, so the false-positive surface is
// zero; the second direction above is the error class that puts a proof
// nobody discharged into a published table; and stderr is a weak channel in a
// run that prints for minutes. The counter-argument on file -- that one
// misspelling then stops a whole campaign -- is answered by where the check
// sits: it runs on the elaborated monitor set, before a single edge is
// transported and before any engine is started, so the run costs an
// elaboration rather than an evening.
//
// The other direction stays a warning and is deliberately not moved here: a
// genuine `assume'-labelled reset contract that feeds no premise at some
// landing (prove/Environment.cpp) is a fact about where it landed, not a
// mislabel, and it has legitimate shapes.
//
// Returns how many offenders were named. The caller stops on non-zero.
std::size_t reportReservedLabels(const veval::automaton::MonitorSet& set) {
    std::size_t offenders = 0;
    for (const auto& monitor : set.monitors) {
        if (!monitor.isResetContract || monitor.isAssumption) continue;
        offenders++;
        std::cerr
            << "error: reserved label -- " << monitor.property
            << ": `reset_contract...' is reserved for a reset-contract "
               "environment fact, which must be written `assume property'. "
               "This entry is an `assert', so it is not an obligation of any "
               "module (reset contracts are never proved) and it carries no "
               "semantic class; over inputs alone it would instead be GRANTED "
               "to the engine as an initial-state premise. Rename it, or "
               "write it as an assumption if a reset contract is what was "
               "meant.\n";
    }
    if (offenders != 0)
        std::cerr << "error: " << offenders << " entr"
                  << (offenders == 1 ? "y claims" : "ies claim")
                  << " the reserved `reset_contract' prefix on an `assert'. "
                     "Nothing was transported and nothing was proved (ruling "
                     "8, 2026-08-04).\n";
    return offenders;
}

// Rewrite a netlist's don't-cares into free values.
//
// Not part of any other command on purpose: which model a verdict came from
// is exactly the thing the two-sided protocol must keep straight, so the two
// netlists are separate files with separate hashes and separate run
// directories, and no flag can silently switch between them.
int runFreeX(const Invocation& invocation) {
    if (invocation.options.files.size() != 1) {
        std::cerr << "freex: expected exactly one netlist\n";
        return 2;
    }
    std::ifstream in(invocation.options.files.front());
    if (!in) {
        std::cerr << "freex: cannot read " << invocation.options.files.front()
                  << "\n";
        return 2;
    }
    if (invocation.outPath.empty()) {
        std::cerr << "freex: --out PATH is required\n";
        return 2;
    }
    std::ofstream out(invocation.outPath);
    auto result = veval::frontend::freeDontCares(in, out);
    std::cerr << result.literals << " don't-care literal(s) -> "
              << result.wires << " free wire(s) in " << result.modules
              << " module(s)\n";

    // The generated names, for a completion-cone check to treat as tainted.
    // Written to a companion file rather than stdout so that neither output
    // can be mistaken for the other.
    if (!invocation.freeXList.empty()) {
        std::ofstream list(invocation.freeXList);
        for (const auto& name : result.names) list << name << "\n";
        std::cerr << "wrote " << result.names.size() << " name(s) to "
                  << invocation.freeXList << "\n";
    }
    return 0;
}

// The file that DECLARES the boundary's top module.
//
// That file is the specification the properties were written in, and a Tier-2
// entry is only useful if it can say where to go and read the property in
// full. The rule is scripts/table.py's: the netlist declares the design, the
// specification declares the top the tool was pointed at. First match wins --
// the Makefile passes the specification before the netlist -- and no match is
// not an error: the pointer then names the module and the run goes on.
std::string boundarySpecPath(const veval::frontend::ElaborateOptions& options) {
    for (const auto& file : options.files) {
        std::ifstream in(file);
        if (!in) continue;
        std::string line;
        while (std::getline(in, line)) {
            auto at = line.find_first_not_of(" \t");
            if (at == std::string::npos) continue;
            if (line.compare(at, 6, "module") != 0) continue;
            at = line.find_first_not_of(" \t", at + 6);
            if (at == std::string::npos ||
                line.compare(at, options.top.size(), options.top) != 0)
                continue;
            auto after = at + options.top.size();
            if (after < line.size() &&
                (std::isalnum(static_cast<unsigned char>(line[after])) ||
                 line[after] == '_' || line[after] == '$'))
                continue;
            return file;
        }
    }
    return {};
}

std::string jsonEscape(const std::string& text) {
    return veval::util::jsonEscape(text);
}

std::string shellQuote(const std::string& text) {
    std::string quoted = "'";
    for (char ch : text)
        quoted += ch == '\'' ? "'\\''" : std::string(1, ch);
    return quoted + "'";
}

std::string commandOutput(const std::string& command) {
    std::string output;
    auto* pipe = popen(command.c_str(), "r");
    if (pipe == nullptr) return output;
    char buffer[256];
    while (fgets(buffer, sizeof(buffer), pipe) != nullptr) output += buffer;
    pclose(pipe);
    while (!output.empty() && (output.back() == '\n' || output.back() == '\r'))
        output.pop_back();
    return output;
}

std::string readText(const std::filesystem::path& path) {
    std::ifstream file(path);
    if (!file) return {};
    return {std::istreambuf_iterator<char>(file),
            std::istreambuf_iterator<char>()};
}

std::string sha256(const std::string& path) {
    if (path.empty()) return {};
    const auto output = commandOutput("sha256sum -- " + shellQuote(path));
    const auto space = output.find(' ');
    return space == std::string::npos ? output : output.substr(0, space);
}

std::string utcTimestamp() {
    const auto now = std::chrono::system_clock::to_time_t(
        std::chrono::system_clock::now());
    std::tm value{};
    gmtime_r(&now, &value);
    std::ostringstream out;
    out << std::put_time(&value, "%Y-%m-%dT%H:%M:%SZ");
    return out.str();
}

// The run's effective settings, beside its ledger.
//
// The question this answers is "what did this run actually use?", and it is
// not answerable from the shell line once a settings file can override it,
// nor from the settings file once a flag can fill in what the file omits.
// So the tool -- the only party that saw both -- writes the merged values,
// and says for each one where it came from. `scripts/consflow.py' folds this
// into `command.txt'.
void writeEffectiveConfig(const Invocation& invocation) {
    if (invocation.logDir.empty()) return;

    // Provenance, from the command line as it was given: a flag mentioned
    // there set the value unless the file overrode it. This reads the
    // recorded argv rather than a per-flag bookkeeping set, so a flag added
    // later cannot forget to register itself.
    auto flagGiven = [&invocation](const std::string& flag) {
        for (const auto& argument : invocation.argv)
            if (argument == flag) return true;
        return false;
    };
    auto from = [&](bool inConfig, bool inFlags) {
        return inConfig ? "config" : (inFlags ? "flag" : "default");
    };

    const auto& config = invocation.config;
    const auto path =
        std::filesystem::path(invocation.logDir) / "effective_config.json";
    std::filesystem::create_directories(invocation.logDir);
    veval::util::writeAtomic(path.string(), [&](std::ostream& out) {
        out << "{\n"
            << "  \"schema\": \"consflow-config/1\",\n"
            << "  \"timestamp\": \"" << utcTimestamp() << "\",\n"
            << "  \"binary\": {\"path\": \"" << jsonEscape(invocation.program)
            << "\", \"sha256\": \"" << sha256(invocation.program)
            << "\", \"revision\": \""
            << jsonEscape(commandOutput("git rev-parse HEAD 2>/dev/null"))
            << "\"},\n"
            << "  \"config\": ";
        if (invocation.configPath.empty())
            out << "null";
        else
            out << "{\"path\": \"" << jsonEscape(invocation.configPath)
                << "\", \"sha256\": \"" << sha256(invocation.configPath)
                << "\"}";
        json_objectt frontend;
        frontend["top"] = json_stringt(invocation.options.top);
        frontend["system_verilog"] = jsont::json_boolean(invocation.options.systemVerilog);
        json_arrayt files, includes, defines;
        for (const auto& file : invocation.options.files)
            files.push_back(json_stringt(std::filesystem::absolute(file).lexically_normal().string()));
        for (const auto& path : invocation.options.includePaths)
            includes.push_back(json_stringt(std::filesystem::absolute(path).lexically_normal().string()));
        for (const auto& define : invocation.options.defines) defines.push_back(json_stringt(define));
        frontend["file_order"] = files;
        frontend["include_paths"] = includes;
        frontend["defines"] = defines;
        // Bind later source-sigma audits to this invocation's input bytes. The
        // include inventory is a conservative superset of search-root files,
        // not a claim that every header was opened by the preprocessor.
        std::set<std::string> identityPaths;
        for (const auto& file : invocation.options.files)
            identityPaths.insert(std::filesystem::absolute(file).lexically_normal().string());
        for (const auto& directory : invocation.options.includePaths) {
            if (!std::filesystem::is_directory(directory)) continue;
            for (const auto& entry : std::filesystem::recursive_directory_iterator(directory))
                if (entry.is_regular_file())
                    identityPaths.insert(std::filesystem::absolute(entry.path()).lexically_normal().string());
        }
        json_arrayt identities;
        for (const auto& path : identityPaths) {
            json_objectt identity;
            identity["path"] = json_stringt(path);
            identity["sha256"] = json_stringt(sha256(path));
            identities.push_back(identity);
        }
        frontend["input_identities"] = identities;
        frontend["input_identity_scope"] = json_stringt("explicit files and all regular files under declared include search roots");
        out << ",\n  \"frontend\": "; frontend.output(out);
        out << ",\n  \"argv\": [";
        for (std::size_t i = 0; i < invocation.argv.size(); i++)
            out << (i ? ", " : "") << "\"" << jsonEscape(invocation.argv[i])
                << "\"";
        out << "],\n"
            << "  \"effective\": {\n"
            << "    \"symeval\": " << (invocation.symEval ? "true" : "false")
            << ",\n    \"symeval_cone_cap\": " << invocation.symEvalConeCap
            << ",\n    \"symeval_timeout\": "
            << invocation.symEvalTimeoutSeconds
            << ",\n    \"environment_profile\": \""
            << jsonEscape(invocation.environmentProfile)
            << "\",\n    \"placement\": \"" << jsonEscape(invocation.placement) << "\"\n  },\n"
            << "  \"from\": {\n"
            << "    \"symeval\": \""
            << from(config.symEval.has_value(),
                    flagGiven("--symeval") || flagGiven("--no-symeval"))
            << "\",\n    \"symeval_cone_cap\": \""
            << from(config.symEvalConeCap.has_value(),
                    flagGiven("--symeval-cone-cap"))
            << "\",\n    \"symeval_timeout\": \""
            << from(config.symEvalTimeoutSeconds.has_value(),
                    flagGiven("--symeval-timeout"))
            << "\",\n    \"environment_profile\": \""
            << from(config.environmentProfile.has_value(),
                    flagGiven("--environment-profile"))
            << "\",\n    \"placement\": \""
            << from(config.placement.has_value(), flagGiven("--placement"))
            << "\"\n  },\n";
        // Declared, recorded, not applied. `applied: false' is part of the
        // record: a reader who finds an engine here and no engine in the run has
        // the answer in the same file.
        out << "  \"engine\": ";
        if (!config.engineName && !config.engineTimeoutSeconds &&
            !config.engineMemoryGb && !config.engineLadder) {
            out << "null\n";
        } else {
            out << "{\"applied\": false";
            if (config.engineName)
                out << ", \"name\": \"" << jsonEscape(*config.engineName) << "\"";
            if (config.engineTimeoutSeconds)
                out << ", \"timeout\": " << *config.engineTimeoutSeconds;
            if (config.engineMemoryGb)
                out << ", \"memory\": " << *config.engineMemoryGb;
            if (config.engineLadder)
                out << ", \"ladder\": \"" << jsonEscape(*config.engineLadder)
                    << "\"";
            out << "}\n";
        }
        out << "}\n";
    });
    std::cerr << "wrote effective settings to " << path.string() << "\n";
}

void writeUnifiedResultMetadata(
    const Invocation& invocation, const std::string& boundaryFile,
    const std::map<std::string, std::size_t>& counts) {
    const auto root = std::filesystem::path(invocation.outPath);
    const auto bench = root.filename().string();
    std::filesystem::create_directories(root);

    veval::util::writeAtomic((root / "README.md").string(), [&](std::ostream& readme) {
        readme << "# " << bench << " result\n\n"
               << "- `products/` contains the Tier-1 module products.\n"
               << "- `tier2/` contains the unchanged Tier-2 notes.\n"
               << "- `by-verdict/` contains one rendered file per landing.\n"
               << "- `manifest.json` records this run's inputs and budgets.\n\n"
               << "The machine-readable ledger is under `log/" << bench
               << "/`.\n";

    });
    const auto netlist = invocation.options.files.empty()
                             ? std::string()
                             : invocation.options.files.back();
    const auto revision = commandOutput("git rev-parse HEAD 2>/dev/null");
    veval::util::writeAtomic((root / "manifest.json").string(), [&](std::ostream& manifest) {
        manifest << "{\n"
                 << "  \"schema\": \"consflow-result/1\",\n"
                 << "  \"binary_revision\": \"" << jsonEscape(revision)
                 << "\",\n"
                 << "  \"timestamp\": \"" << utcTimestamp() << "\",\n"
                 << "  \"inputs\": {\"spec\": \"" << jsonEscape(boundaryFile)
                 << "\", \"spec_sha256\": \"" << sha256(boundaryFile)
                 << "\", \"netlist\": \"" << jsonEscape(netlist)
                 << "\", \"netlist_sha256\": \"" << sha256(netlist)
                 << "\"},\n"
                 << "  \"budgets\": {\"prove_timeout_s\": "
                 << invocation.proveTimeoutSeconds << ", \"prove_memory_gb\": "
                 << invocation.proveMemoryGb << ", \"scout_bound\": "
                 << invocation.scoutBound << ", \"symeval_cone_cap\": "
                 << invocation.symEvalConeCap << ", \"symeval_timeout_s\": "
                 << invocation.symEvalTimeoutSeconds << "},\n"
                 << "  \"flags\": {\"prove\": "
                 << (invocation.prove ? "true" : "false")
                 << ", \"escalate\": \"" << jsonEscape(invocation.escalate)
                 << "\", \"validate_premises\": "
                 << (invocation.validatePremises ? "true" : "false")
                 << ", \"symeval\": " << (invocation.symEval ? "true" : "false")
                 << "},\n"
                 << "  \"counts\": {";
        bool first = true;
        for (const auto& [verdict, count] : counts) {
            if (!first) manifest << ", ";
            manifest << "\"" << jsonEscape(verdict) << "\": " << count;
            first = false;
        }
        manifest << "}\n}\n";

    });
    const auto legacy = root.parent_path() / (bench + "Spec");
    std::error_code error;
    if (std::filesystem::is_symlink(legacy, error))
        std::filesystem::remove(legacy, error);
    if (!std::filesystem::exists(legacy, error)) {
        const auto target = std::filesystem::relative(root / "products",
                                                       legacy.parent_path(), error);
        std::filesystem::create_directory_symlink(
            error ? root / "products" : target, legacy, error);
    }
}

std::filesystem::path publicSymEvalCorpus(const Invocation& invocation) {
    const std::vector<std::filesystem::path> candidates = {
        std::filesystem::current_path() / "test/corpora/symeval/public_demo.sv",
        std::filesystem::absolute(invocation.program).parent_path().parent_path() /
            "test/corpora/symeval/public_demo.sv"};
    for (const auto& candidate : candidates)
        if (std::filesystem::exists(candidate)) return candidate;
    throw std::runtime_error(
        "cannot find test/corpora/symeval/public_demo.sv from this checkout");
}

using SymEvalRecordIndex =
    std::map<std::string, const veval::symbolic::Record*>;

SymEvalRecordIndex symEvalRecordIndex(
    const std::vector<veval::symbolic::Record>& records) {
    SymEvalRecordIndex byId;
    for (const auto& record : records) byId.emplace(record.id, &record);
    return byId;
}

std::string symEvalAntecedents(
    const veval::transport::Transport& transport,
    const SymEvalRecordIndex& byId,
    const std::string& landingTier) {
    std::ostringstream out;
    bool first = true;
    for (const auto& edge : transport.flowEdges) {
        if (edge.kind != "symeval") continue;
        auto record = byId.find(edge.record);
        if (record == byId.end()) continue;
        if (!first) out << '\n';
        first = false;
        const auto& antecedent = record->second->antecedent;
        out << antecedent.status << "/" << antecedent.tier << " -> tier "
            << (landingTier.empty() ? "n/a" : landingTier) << " ("
            << edge.record << ")";
    }
    return out.str();
}

void attachSymEvalProvenance(
    const std::vector<veval::transport::Transport>& transports,
    veval::prove::VerdictMap& verdicts,
    const std::vector<veval::symbolic::Record>& records) {
    const auto byId = symEvalRecordIndex(records);
    for (const auto& transport : transports) {
        if (transport.flowEdges.empty()) continue;
        const auto key = veval::transport::proofKey(
            transport.instance, transport.property);
        auto found = verdicts.find(key);
        if (found == verdicts.end()) continue;
        found->second.route = veval::transport::symEvalRoute(transport);
        found->second.evidenceOrigin = transport.evidenceOrigin;
        for (auto edge = transport.flowEdges.rbegin();
             edge != transport.flowEdges.rend(); ++edge)
            if (edge->kind == "symeval") {
                found->second.symEvalRecord = edge->record;
                break;
            }
        const auto antecedents = symEvalAntecedents(
            transport, byId, found->second.premiseTier);
        if (!antecedents.empty()) found->second.symEvalAntecedent = antecedents;
    }
}

void attachSymEvalProvenance(
    const veval::transport::Transport& transport,
    veval::transport::ProofLine& line,
    const SymEvalRecordIndex& byId) {
    if (transport.flowEdges.empty()) return;
    line.route = veval::transport::symEvalRoute(transport);
    line.evidenceOrigin = transport.evidenceOrigin;
    for (auto edge = transport.flowEdges.rbegin();
         edge != transport.flowEdges.rend(); ++edge)
        if (edge->kind == "symeval") {
            line.symEvalRecord = edge->record;
            break;
        }
    const auto antecedents = symEvalAntecedents(transport, byId,
                                                line.premiseTier);
    if (!antecedents.empty()) line.symEvalAntecedent = antecedents;
}

// `--escalate-ladder prove:5,prove:10,bmc:25' as stages.
//
// On the command line rather than compiled in, for exactly the reason the two
// prove valves are: a ladder that cannot be moved from the entry point gets
// moved by editing the tool, and then a run's ladder is whatever the file
// said that day. The stage NAME is derived from the rung so that the cell
// directory a reader opens is labelled with what ran in it.
std::vector<veval::prove::SbyStage> parseLadder(const std::string& text) {
    std::vector<veval::prove::SbyStage> stages;
    std::size_t at = 0;
    while (at <= text.size()) {
        auto comma = text.find(',', at);
        auto rung = text.substr(at, comma == std::string::npos
                                        ? std::string::npos
                                        : comma - at);
        at = comma == std::string::npos ? text.size() + 1 : comma + 1;
        if (rung.empty()) continue;
        auto colon = rung.find(':');
        if (colon == std::string::npos)
            throw std::runtime_error("--escalate-ladder: `" + rung +
                                     "' is not `mode:depth'");
        auto mode = rung.substr(0, colon);
        if (mode != "prove" && mode != "bmc")
            throw std::runtime_error("--escalate-ladder: mode must be `prove' "
                                     "or `bmc', not `" + mode + "'");
        std::size_t depth = 0;
        try {
            depth = std::stoul(rung.substr(colon + 1));
        } catch (const std::exception&) {
            // Named, because `stoul' throws `invalid argument' and a run that
            // stops on those two words leaves a reader guessing which of the
            // rungs on the line was the bad one.
            throw std::runtime_error("--escalate-ladder: rung `" + rung +
                                     "' has no depth -- `" +
                                     rung.substr(colon + 1) +
                                     "' is not a number");
        }
        stages.push_back({mode + "_d" + std::to_string(depth), mode, depth});
    }
    if (stages.empty())
        throw std::runtime_error("--escalate-ladder: no stages");
    return stages;
}

// Everything `--escalate sby' needs, assembled and CHECKED BEFORE the run
// proves anything.
//
// Every failure here is a failure of the invocation, not of a landing, so it
// stops the run: discovering after fifty minutes of proving that the adapter
// was never on disk would waste the fifty minutes and, worse, produce a
// verdict file whose unknown rows read as "sby could not decide them".
veval::prove::SbyOptions sbyOptions(const Invocation& invocation) {
    veval::prove::SbyOptions options;
    if (invocation.escalate.empty()) return options;
    if (invocation.escalate != "sby")
        throw std::runtime_error("--escalate: the only engine is `sby', not `" +
                                 invocation.escalate + "'");
    if (!invocation.prove)
        throw std::runtime_error(
            "--escalate sby escalates what `--prove' left unknown, so it needs "
            "--prove; on its own there is nothing for it to escalate");

    options.enabled = true;
    options.adapter = invocation.escalateAdapter.empty()
                          ? veval::prove::resolveSbyAdapter(invocation.program)
                          : invocation.escalateAdapter;
    if (options.adapter.empty())
        throw std::runtime_error(
            "--escalate sby: scripts/sby_engine.py was not found beside the "
            "binary; give it with --escalate-adapter or $VEVAL_SBY_ADAPTER");
    {
        std::ifstream probe(options.adapter);
        if (!probe)
            throw std::runtime_error("--escalate sby: cannot read the adapter " +
                                     options.adapter);
    }

    // WHERE THE EVIDENCE GOES. A refuted row points at a counterexample and a
    // proved row at the solver's own transcript; both have to be written
    // somewhere a reader can find them, and inventing a directory under
    // whatever the working directory happened to be is how a run litters.
    options.workDir = invocation.escalateWork;
    if (options.workDir.empty()) {
        if (invocation.logDir.empty())
            throw std::runtime_error(
                "--escalate sby needs somewhere to put the cells: give --log "
                "DIR (they go in <log>/sby/) or --escalate-work DIR");
        options.workDir =
            (std::filesystem::path(invocation.logDir) / "sby").string();
    }
    // ABSOLUTE FROM HERE ON. The adapter changes directory to run sby, and a
    // relative cell path handed across that boundary is interpreted a second
    // time underneath the cell -- on coral every one of the 19 whole-chip
    // stages died with `/usr/bin/time: <path>: No such file or directory' and
    // exit 125 before yosys started. The adapter resolves what it is given as
    // well; both, because the paths also travel into verdicts.json as
    // pointers a reader follows from wherever they happen to be standing.
    options.workDir = std::filesystem::absolute(options.workDir).string();
    options.productDir =
        (std::filesystem::path(options.workDir) / "products").string();

    // THE DESIGN, as stock yosys must read it: this run's own inputs with the
    // boundary specification removed. The boundary file is where the SVA the
    // OSS front end cannot parse lives, and it is not part of the design --
    // the product's own wrapper takes its place.
    // ABSOLUTE, and this is not tidiness. sby copies the wrapper into its own
    // work directory and runs yosys from there, so a design path relative to
    // the directory veval was launched from resolves to nothing and the cell
    // dies with `File not found' -- which the ladder would report as `sby or
    // yosys reported an error', a diagnosis about the solver for a fact about
    // a path. Resolved here, where the run's own working directory is still
    // the right frame of reference.
    const auto boundaryFile = boundarySpecPath(invocation.options);
    for (const auto& file : invocation.options.files)
        if (file != boundaryFile)
            options.designFiles.push_back(
                std::filesystem::absolute(file).string());
    if (options.designFiles.empty())
        throw std::runtime_error(
            "--escalate sby: every input file is the boundary specification, "
            "so there is no design for yosys to read; the design and the "
            "boundary must be separate files");
    for (const auto& path : invocation.options.includePaths)
        options.includePaths.push_back(
            std::filesystem::absolute(path).string());
    options.defines = invocation.options.defines;
    options.systemVerilog = invocation.options.systemVerilog;
    options.wallLimitSeconds = invocation.escalateTimeoutSeconds;
    options.memoryGb = invocation.escalateMemoryGb;
    options.ossCadBin = invocation.escalateOssCad;
    options.stages = parseLadder(invocation.escalateLadder);
    return options;
}

int runSymEval(const Invocation& invocation) {
    const auto output = invocation.outPath.empty()
                            ? std::filesystem::path("symeval.json")
                            : std::filesystem::path(invocation.outPath);
    auto options = invocation.options;
    std::filesystem::path constraints = invocation.symEvalConstraints;
    if (options.files.empty()) {
        const auto corpus = publicSymEvalCorpus(invocation);
        options.files = {corpus.string()};
        options.top = "demo_decode";
        if (constraints.empty())
            constraints = corpus.parent_path() / "public_demo.constraints";
    }
    if (options.files.size() != 1 || options.top.empty())
        throw std::runtime_error(
            "veval symeval needs exactly one decoder file and --top MODULE");

    auto design = veval::frontend::ElaboratedDesign::elaborate(options);
    veval::symbolic::Options symbolicOptions;
    symbolicOptions.coneCap = invocation.symEvalConeCap;
    symbolicOptions.timeoutSeconds = invocation.symEvalTimeoutSeconds;
    symbolicOptions.crosscheck = invocation.symEvalCrosscheck;
    symbolicOptions.evidenceDirectory = output.parent_path() /
                                      "symeval-obligations";
    const auto constraintsToRun = veval::symbolic::readConstraints(constraints);
    std::vector<veval::symbolic::Record> records;
    for (const auto& constraint : constraintsToRun)
        records.push_back(veval::symbolic::standalone(
            design.transitionSystem(), options.top, constraint, symbolicOptions));
    std::filesystem::create_directories(output.parent_path().empty()
                                            ? std::filesystem::path(".")
                                            : output.parent_path());
    veval::util::writeAtomic(output.string(), [&](std::ostream& recordFile) {
        recordFile << veval::symbolic::writeRecords(records);
    });
    const auto full = std::count_if(records.begin(), records.end(),
                                    [](const auto& record) {
                                        return record.status == "full";
                                    });
    std::cerr << "symeval: standalone " << records.size() << " candidate edge(s) -- "
              << full << " full (obligations proved)\n";
    return 0;
}

int runExplain(const Invocation& invocation) {
    if (invocation.logDir.empty())
        throw std::runtime_error("veval explain needs --log DIR");
    if (invocation.explainProperty.empty())
        throw std::runtime_error("veval explain needs a property name");

    const auto log = std::filesystem::path(invocation.logDir);
    const auto records = readText(log / "symeval.json");
    std::cout << "source: " << invocation.explainProperty << "\n";
    if (records.empty()) {
        std::cout << "no symeval records under " << log.string() << "\n";
        return 0;
    }

    const auto quoted = jsonEscape(invocation.explainProperty);
    const auto needle = "\"source_property\": \"" + quoted + "\"";
    const auto field = [](const std::string& object, const std::string& name) {
        const std::regex expression("\\\"" + name +
                                    "\\\": \\\"([^\\\"]*)\\\"");
        std::smatch match;
        return std::regex_search(object, match, expression)
                   ? match[1].str()
                   : std::string();
    };
    jsont parsed;
    std::istringstream input(records);
    stream_message_handlert messages(std::cerr);
    if (parse_json(input, (log / "symeval.json").string(), messages, parsed) ||
        !parsed.is_array())
        throw std::runtime_error("invalid symeval JSON array");
    std::size_t found = 0;
    const auto value = [](const jsont& object, const std::string& key) {
        const auto& fields = to_json_object(object);
        const auto it = fields.find(key);
        return it == fields.end() ? std::string() : it->second.value;
    };
    for (const auto& object : to_json_array(parsed)) {
        const auto schema = value(object, "schema");
        if (schema != "consflow-symeval/2" && schema != "consflow-symeval/3")
            throw std::runtime_error("unsupported symeval schema: " + schema);
        if (value(object, "source_property") != invocation.explainProperty) continue;
        const auto& proof = object["obligation"];
        const auto& antecedent = object["antecedent"];
        std::cout << "  binding -> symeval(" << value(object, "id") << " @ "
                  << value(object, "instance") << " : " << value(object, "module")
                  << ", cvc5 " << value(proof, "status") << " "
                  << value(proof, "time_s") << " s) -> binding\n"
                  << "    antecedent: " << value(antecedent, "property") << " @ "
                  << value(antecedent, "instance") << " (" << value(antecedent, "role")
                  << ", " << value(antecedent, "status") << "/"
                  << value(antecedent, "tier") << ")\n";
        if (schema == "consflow-symeval/3")
            std::cout << "    field AP equivalence: " << value(object, "status")
                      << "; source proof remains " << value(antecedent, "status") << "\n";
        ++found;
    }
    if (found == 0) std::cout << "no checked symeval edge for this source\n";

    const auto recordNeedle = "\"evidence_origin\": \"" + quoted + "\"";
    std::ifstream transportRows(log / "transport.json");
    std::string row;
    std::size_t landings = 0;
    while (std::getline(transportRows, row)) {
        if (row.find(recordNeedle) == std::string::npos) continue;
        const auto property = field(row, "property");
        const auto instance = field(row, "instance");
        const auto module = field(row, "module");
        std::cout << "  landing: " << property << " @ " << instance
                  << " : " << module << " (role: "
                  << (row.find("\"assume_here\": true") == std::string::npos
                          ? "assert"
                          : "assume")
                  << ")\n";
        landings++;
    }
    if (landings == 0)
        std::cout << "  landing: no recovered transport record\n";

    std::ifstream verdictRows(log / "verdicts.json");
    std::size_t verdictCount = 0;
    while (std::getline(verdictRows, row)) {
        if (row.find(recordNeedle) == std::string::npos) continue;
        const auto property = field(row, "property");
        const auto instance = field(row, "instance");
        std::cout << "  verdict: " << property << " @ " << instance
                  << " = " << field(row, "status") << "\n"
                  << "    premises: " << field(row, "premise_tier") << "\n"
                  << "    detail: " << field(row, "detail") << "\n";
        const auto trace = field(row, "trace");
        std::cout << "    trace: "
                  << (trace.empty() ? "none recorded" : trace) << "\n";
        verdictCount++;
    }
    if (verdictCount == 0)
        std::cout << "  verdict: no matching proof record\n";
    return 0;
}

int runTransport(const Invocation& invocation) {
    if (!invocation.logDir.empty())
        veval::qualify::checkDatabaseDestination(invocation.logDir);
    if (!invocation.generationProfile.empty()) {
        const auto destination = std::filesystem::weakly_canonical(
            std::filesystem::absolute(invocation.generationProfile));
        const auto same = [&](const std::string& path) {
            return !path.empty() && destination == std::filesystem::weakly_canonical(
                std::filesystem::absolute(path));
        };
        const auto inside = [&](const std::string& directory) {
            if (directory.empty()) return false;
            const auto root = std::filesystem::weakly_canonical(std::filesystem::absolute(directory));
            auto d = destination.begin();
            for (auto part = root.begin(); part != root.end(); ++part, ++d)
                if (d == destination.end() || *part != *d) return false;
            return true;
        };
        if (inside(invocation.outPath) || inside(invocation.logDir) ||
            same(invocation.jsonOut) || same(invocation.certificate) ||
            std::any_of(invocation.options.files.begin(), invocation.options.files.end(), same))
            throw std::runtime_error("generation profile must be separate from input/product/log/report targets");
    }
    generation::Sink timing(invocation.generationProfile);
    generation::Phase whole("generation");
    // Checked before a single edge is walked, for the same reason ruling 8's
    // gate is: a bad escalation invocation should cost an elaboration, not an
    // evening.
    auto sby = sbyOptions(invocation);
    const auto profile = environmentProfile(invocation);
    std::vector<veval::transport::FieldProductOmission> fieldProductOmissions;
    // The premise-validation record needs a home before anything runs, for
    // the same reason the sby cells do: evidence a verdict points at has to
    // be written somewhere a reader can find it.
    if (invocation.validatePremises && invocation.logDir.empty())
        throw std::runtime_error(
            "--validate-premises writes premise_validation.json into the "
            "run's log directory; give --log DIR");
    if (invocation.symEval && invocation.logDir.empty())
        throw std::runtime_error(
            "--symeval writes symeval.json beside transport.json; give --log DIR");
    if (invocation.unifiedResultLayout && invocation.outPath.empty())
        throw std::runtime_error("--result-layout needs --out Result/<bench>");

    auto design = generation::timed("frontend.elaborate", [&] {
        return veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    });
    auto set = generation::timed("frontend.monitors", [&] {
        return veval::automaton::filter(
            veval::automaton::monitors(design.transitionSystem(), design.messageHandler()),
            invocation.propertyFilters);
    });
    reportRefusals(set);
    // Ruling 8: before a single edge is walked, so a mislabelled entry costs
    // one elaboration and never reaches a product, a log or an engine.
    if (reportReservedLabels(set) != 0) return 2;
    auto edges = generation::timed("design.connection-map", [&] {
        return veval::transport::connectionMap(design.transitionSystem());
    });
    auto aliases = generation::timed("design.aliases", [&] {
        return veval::transport::signalAliases(design.transitionSystem());
    });
    // Attribution only: see DelayedDrives. `--blind' withholds it, which is
    // how the CI check that transport cannot see it is written -- the two
    // runs must produce identical landings.
    auto attribution = generation::timed("design.attribution", [&] {
        return invocation.blind ? veval::transport::Attribution{}
            : veval::transport::attributionInputs(design.transitionSystem(), edges, aliases);
    });
    // Which instances have no body, computed once. Read from the symbol
    // table, not from trans(), so it is a sigma-side fact and `--blind' does
    // not withhold it.
    auto blackboxes = veval::transport::blackboxInstances(
        design.transitionSystem(), edges);
    // The placement switch, from the flag or the settings file (which wins).
    veval::transport::singlePathPlacement = invocation.placement == "single-path";
    std::vector<veval::transport::StoppedAbove> stoppedAbove;
    auto transports = generation::timed("transport.initial", [&] {
        return veval::transport::transportAll(set, edges, aliases, attribution, blackboxes,
                                              &stoppedAbove);
    });
    veval::transport::SymEvalSummary symEval;
    if (invocation.symEval) {
        veval::transport::SymEvalOptions symEvalOptions;
        symEvalOptions.enabled = true;
        symEvalOptions.inputFiles = invocation.options.files;
        symEvalOptions.includePaths = invocation.options.includePaths;
        symEvalOptions.defines = invocation.options.defines;
        symEvalOptions.top = invocation.options.top;
        symEvalOptions.systemVerilog = invocation.options.systemVerilog;
        symEvalOptions.coneCap = invocation.symEvalConeCap;
        symEvalOptions.timeoutSeconds = invocation.symEvalTimeoutSeconds;
        symEvalOptions.crosscheck = invocation.symEvalCrosscheck;
        const auto symEvalRoot = invocation.logDir.empty()
                                      ? std::filesystem::temp_directory_path()
                                      : std::filesystem::path(invocation.logDir);
        symEvalOptions.evidenceDirectory = std::filesystem::absolute(
            symEvalRoot / "symeval-obligations").string();
        generation::Phase symbolicPhase("symeval.fusion");
        symEval = veval::transport::fuseSymEval(
            design.transitionSystem(), set, transports, edges, aliases, attribution,
            blackboxes,
            symEvalOptions);
        std::cerr << "symeval: " << symEval.candidates
                  << " candidate edges (blocked-by-logic) -- "
                  << symEval.full << " full (obligations proved), "
                  << symEval.partial << " partial, " << symEval.failed
                  << " failed";
        if (!symEval.reasons.empty()) {
            std::vector<std::pair<std::size_t, std::string>> reasons;
            for (const auto& [reason, count] : symEval.reasons)
                reasons.emplace_back(count, reason);
            std::sort(reasons.begin(), reasons.end(),
                      [](const auto& left, const auto& right) {
                          return left.first != right.first
                                     ? left.first > right.first
                                     : left.second < right.second;
                      });
            std::cerr << " (top reasons: ";
            for (std::size_t i = 0; i < reasons.size() && i != 3; i++)
                std::cerr << (i == 0 ? "" : ", ") << reasons[i].second
                          << " (" << reasons[i].first << ")";
            std::cerr << ")";
        }
        std::cerr << "; " << symEval.recovered
                  << " landing(s) now reachable\n";
    }

    generation::Phase preparation("products.prepare");
    // THE GUARD, at transport time and before anything is written: an
    // authored `assume' over a net the design itself drives. It changes
    // nothing -- the landing stays an assumption everywhere -- and it is said
    // out loud here, and recorded in the manifest below, because an
    // assumption nobody can be asked to discharge is exactly what a reader of
    // a proof table cannot see.
    auto authoredOverDriven =
        veval::transport::authoredAssumesOverDriven(transports);
    // Whether this run writes a manifest at all: without one there is no file
    // for the block to point at, and a pointer to a file nobody wrote is
    // worse than no pointer.
    const bool manifestWritten = !invocation.logDir.empty() ||
                                 invocation.json ||
                                 !invocation.jsonOut.empty();
    veval::transport::warnAuthoredAssumesOverDriven(
        authoredOverDriven, std::cerr, manifestWritten);

    if (invocation.json)
        veval::transport::writeJson(transports, std::cout, set.unsupported,
                                    authoredOverDriven, stoppedAbove);
    else
        veval::transport::writeText(transports, std::cout);

    // THE ENVIRONMENT, computed ONCE for the run and read by three places:
    // the prover (what an attempt may stand on), the verdict record (what it
    // stood on, so a change retires the answer) and the product (what a
    // reader is told it stood on). One computation, so the three can never
    // describe different environments.
    namespacet environmentNs(design.transitionSystem().symbol_table);
    auto environment = generation::timed("environment", [&] {
        return veval::prove::environment(
            transports, edges, design.transitionSystem(), environmentNs);
    });

    std::map<std::string, std::string> environmentFingerprint;
    std::map<std::string, std::vector<std::string>> environmentShown;
    std::map<std::string, std::set<std::string>> selectedAssumptions;
    if (!profile.isFull()) {
        for (const auto& transport : transports)
            if (veval::transport::usableAsAssumption(transport) &&
                profile.usesAssumption(transport.instance, transport.property))
                selectedAssumptions[transport.instance].insert(
                    transport.property);
    }
    for (const auto& [instance, own] : environment) {
        std::string digest = own.digest;
        if (!profile.isFull()) {
            digest += "\nenvironment-profile: " + profile.name();
            for (const auto& property : selectedAssumptions[instance])
                digest += "\nassumption: " + property;
        }
        environmentFingerprint[instance] = veval::transport::fingerprintOf(digest);
        for (const auto& premise : own.premises)
            // The tie-offs are already written out as statements of the
            // module; listing them again as prose would be the same fact
            // twice in one file.
            if (premise.source != veval::prove::Premise::Source::TieOff)
                environmentShown[instance].push_back(premise.shown);
    }

    // THE VERDICTS. Loaded before the product is written and merged into it,
    // so that regenerating a product does not silently downgrade every
    // `proof:' line back to unknown: the tool's product must stay rebuildable
    // in one command, and a rebuild that loses what an engine established is
    // not a rebuild.
    veval::prove::VerdictMap verdicts;
    std::string verdictsPath;
    std::string coverPath;
    if (!invocation.logDir.empty()) {
        verdictsPath =
            (std::filesystem::path(invocation.logDir) / "verdicts.json")
                .string();
        if (invocation.coverAntecedent) {
            coverPath =
                (std::filesystem::path(invocation.logDir) / "cover.json")
                    .string();
        } else {
            std::ifstream previous(verdictsPath);
            if (previous) {
                verdicts = veval::prove::readVerdicts(previous, verdictsPath);
                std::cerr << "read " << verdicts.size() << " previous verdict(s) "
                          << "from " << verdictsPath << "\n";
            }
        }
    }

    if (invocation.prove) {
        veval::prove::ProductProofOptions proveOptions;
        proveOptions.design = invocation.options;
        proveOptions.prove.bound = invocation.bound;
        // A bounded engine can never write the line --prove exists for, so
        // the flag chooses the engine when the user has not.
        proveOptions.prove.engine =
            invocation.engineChosen ? invocation.engine : "k-induction";
        proveOptions.prove.verbosity = invocation.options.verbosity;
        proveOptions.timeoutSeconds = invocation.proveTimeoutSeconds;
        proveOptions.memoryGb = invocation.proveMemoryGb;
        proveOptions.scoutBound = invocation.coverAntecedent
                                      ? 0
                                      : invocation.scoutBound;
        proveOptions.scoutTimeoutSeconds = invocation.scoutTimeoutSeconds;
        proveOptions.verdictsPath = invocation.coverAntecedent
                                        ? coverPath
                                        : verdictsPath;
        // WHERE A REFUTATION'S COUNTEREXAMPLE GOES. Beside the record that
        // points at it, under the same `--log' directory the run was given,
        // so the evidence travels with the log rather than with whatever
        // directory the tool was launched from. Only refutations write here;
        // the directory is created by the attempt that first needs it.
        if (!invocation.logDir.empty())
            proveOptions.traceDir =
                (std::filesystem::path(invocation.logDir) /
                 (invocation.coverAntecedent ? "cover-cex" : "cex"))
                    .string();
        proveOptions.prove.trace.signalsPerTimeframe = invocation.traceSignals;
        // WHICH INSTANCE IS THE DESIGN ENTIRE, from the connection map this
        // run already built. Landings there are not attempted: that is the
        // monolithic proof, which is what this tool is measured against.
        proveOptions.wholeDesignInstance =
            veval::prove::wholeDesignInstance(edges);
        proveOptions.environment = environment;
        proveOptions.environmentProfile = profile;

        veval::prove::VerdictMap fresh;
        if (!invocation.redeemTargets.empty()) {
            // THE REDEMPTION PASS. Only the named landings are decided;
            // everything else in the record (read back above from the log
            // directory this run was pointed at) survives untouched, so the
            // written verdicts.json is frozen-union-redeemed by construction.
            veval::prove::RedemptionOptions redemption;
            redemption.base = proveOptions;
            redemption.targetsPath = invocation.redeemTargets;
            redemption.sharedMemoryGb = invocation.redeemSharedMemoryGb;
            redemption.deadlineEpoch = invocation.redeemDeadlineEpoch;
            redemption.coverAntecedent = invocation.coverAntecedent;
            redemption.coverBound = invocation.coverBound;
            if (!invocation.logDir.empty())
                redemption.ledgerPath =
                    (std::filesystem::path(invocation.logDir) /
                     (invocation.coverAntecedent ? "cover.jsonl"
                                                 : "redemption.jsonl"))
                        .string();
            fresh = veval::prove::redeemProducts(transports, redemption,
                                                 std::cerr);
        } else {
            fresh =
                veval::prove::proveProducts(transports, proveOptions, std::cerr);
        }

        // WHAT THE ENGINE WAS ASKED, stored with what it answered. The
        // fingerprint of the property text as the product prints it: on a
        // later regeneration the product replays a verdict only onto the
        // sentence it was decided against, so editing a property at the
        // boundary retires its old answer instead of inheriting it.
        namespacet proofNs(design.transitionSystem().symbol_table);
        for (const auto& transport : transports) {
            if (!veval::transport::isTier1(transport)) continue;
            auto key = veval::transport::proofKey(transport.instance,
                                                  transport.property);
            auto found = fresh.find(key);
            if (found == fresh.end()) continue;
            found->second.content =
                veval::transport::propertyFingerprint(transport, proofNs);
            // And what it was allowed to stand on. Same map the product reads
            // when it decides whether to replay this answer.
            auto environmentAt = environmentFingerprint.find(transport.instance);
            found->second.environment =
                environmentAt == environmentFingerprint.end()
                    ? std::string()
                    : environmentAt->second;
        }

        if (invocation.coverAntecedent) {
            if (!coverPath.empty()) {
                veval::util::writeAtomic(coverPath, [&](std::ostream& file) {
                    veval::prove::writeVerdicts(fresh, file);
                });
                std::cerr << "wrote " << fresh.size()
                          << " antecedent-cover result(s) to " << coverPath
                          << "\n";
            }
        } else {
            for (const auto& [key, line] : fresh) verdicts[key] = line;
        }
    }

    // THE ESCALATION, and its position in the file is the design.
    //
    // AFTER the in-process pass, so that only what an engine gave up on is
    // handed on and nothing already decided is revisited. BEFORE the
    // discharge report and before the product, so that a landing sby proves
    // licenses the assumptions discharged against it and prints its own
    // `proof:' line -- an escalated verdict is a verdict, and everything
    // downstream reads the status word without knowing which engine wrote it.
    // WHAT GENERATED THE PRODUCT, computed once and given to BOTH writers:
    // the run's own product below, and the one-instance copy the escalation
    // writes for the engine. Those two files state the same landing, and the
    // whole reason the escalation reuses this writer is that they must not
    // drift -- so this has to reach both of them.
    std::string invocationLine;
    for (std::size_t i = 0; i < invocation.argv.size(); i++)
        invocationLine += (i ? " " : "") + invocation.argv[i];
    const auto binaryDigest = sha256(invocation.program);

    veval::prove::SbyStats sbyStats;
    if (invocation.prove && sby.enabled && !invocation.coverAntecedent) {
        namespacet productNs(design.transitionSystem().symbol_table);
        // The same product options the run's own product below is written
        // with, minus the two things that do not exist yet: the discharge
        // report (computed from these verdicts) and the output directory
        // (SbyEngine renders one instance at a time, into scratch). Same
        // writer, so the sentence sby is asked is the sentence the product
        // prints -- if the two could drift, the escalation would be
        // answering a different question than the one the file states.
        veval::transport::ModuleSpecOptions escalationProduct;
        escalationProduct.boundary = invocation.options.top;
        escalationProduct.boundarySpecPath = boundarySpecPath(invocation.options);
        std::size_t statedHere = 0;
        for (const auto& monitor : set.monitors)
            if (!monitor.isResetContract) statedHere++;
        escalationProduct.boundaryProperties = statedHere;
        escalationProduct.proofs = verdicts;
        escalationProduct.environmentFingerprint = environmentFingerprint;
        escalationProduct.environmentShown = environmentShown;
        escalationProduct.environmentProfile = profile;
        escalationProduct.discharge = nullptr;
        escalationProduct.inputFiles = invocation.options.files;
        escalationProduct.includePaths = invocation.options.includePaths;
        // THE SAME HEADER THE MAIN PRODUCT CARRIES (SPEC-broadcast D5). The
        // escalation writes a one-instance copy of the same landing, and the
        // whole point of the block above is that the two files state the same
        // thing -- so the copy has to carry what generated it too. Found by
        // the engine adapter's parity check, which compares the wrapper both
        // drivers hand the engine byte for byte and saw these two lines
        // missing from one of them.
        escalationProduct.command = invocationLine;
        escalationProduct.binarySha256 = binaryDigest;

        std::filesystem::create_directories(sby.workDir);
        std::filesystem::create_directories(sby.productDir);
        std::cerr << "escalating unknown and whole-design landings to "
                  << invocation.escalate
                  << " -- adapter " << sby.adapter << ", cells in "
                  << sby.workDir << ", ladder";
        for (const auto& stage : sby.stages)
            std::cerr << " " << stage.mode << ":" << stage.depth;
        std::cerr << ", caps " << sby.wallLimitSeconds << "s / "
                  << sby.memoryGb << "G per stage\n";

        sbyStats = veval::prove::escalate(transports, aliases, productNs,
                                          escalationProduct, sby, verdicts,
                                          std::cerr);
    }

    // THE DISCHARGE REPORT: which instance owes each assumption this run
    // grants, and what became of it. Computed once, from the verdicts as they
    // now stand -- this run's, or the ones a regeneration read back -- and
    // read by three places, exactly as the environment above is: the
    // product's `proof:' line on every assumed entry, the run's own summary,
    // and log/<bench>/discharge.json. One computation, so the three can never
    // pair the same property differently.
    namespacet dischargeNs(design.transitionSystem().symbol_table);
    auto discharge = veval::transport::dischargeReport(
        transports, verdicts, environmentFingerprint, dischargeNs);
    if (invocation.symEval)
        veval::transport::foldSymEvalPremiseTiers(
            discharge, transports, verdicts, symEval.records);

    // WHAT EACH DECIDED VERDICT STOOD ON, written into the record beside it.
    // Additive: only the landings this run has a tier for are touched, so an
    // entry from an earlier run with a different property filter keeps the
    // word that run wrote rather than being blanked by this one.
    for (const auto& [key, tier] : discharge.premiseTier) {
        auto found = verdicts.find(key);
        if (found != verdicts.end()) found->second.premiseTier = tier;
    }
    attachSymEvalProvenance(transports, verdicts, symEval.records);

    if (invocation.prove && !verdictsPath.empty() &&
        !invocation.coverAntecedent) {
        std::filesystem::create_directories(invocation.logDir);
        veval::util::writeAtomic(verdictsPath, [&](std::ostream& file) {
            veval::prove::writeVerdicts(verdicts, file);
        });
        std::cerr << "wrote " << verdicts.size() << " verdict(s) to "
                  << verdictsPath << "\n";
    }

    // THE PER-ENGINE SPLIT, printed only by a run that had two engines. A run
    // with one engine has nothing to split, and printing a line about the
    // absent one would change what every existing run prints to say nothing.
    if (invocation.prove && sby.enabled)
        veval::prove::writeEngineSplit(verdicts, sbyStats, std::cerr);

    veval::transport::writeText(discharge, std::cerr,
                                !invocation.logDir.empty());

    preparation.stop();
    // The PRODUCT: two files per module that received anything -- the Tier-1
    // specification and the Tier-2 notes beside it.
    if (!invocation.outPath.empty()) {
        generation::Phase productPhase("products.export");
        namespacet ns(design.transitionSystem().symbol_table);
        veval::transport::ModuleSpecOptions productOptions;
        const auto resultRoot = std::filesystem::path(invocation.outPath);
        const auto productsDir = invocation.unifiedResultLayout
                                     ? resultRoot / "products"
                                     : resultRoot;
        productOptions.outDir = productsDir.string();
        if (invocation.unifiedResultLayout) {
            productOptions.tier2Dir = (resultRoot / "tier2").string();
            productOptions.tier2Reference = "../tier2";
            productOptions.productReferenceFromTier2 = "../products";
        }
        productOptions.boundary = invocation.options.top;
        productOptions.boundarySpecPath = boundarySpecPath(invocation.options);
        // How many properties the boundary states -- reset contracts NOT
        // among them. They are environment facts: never an intent, never a
        // row in a chip table, never a denominator (ruling D1's accounting
        // rule), so the ledger every product file opens with does not count
        // them either.
        std::size_t stated = 0;
        for (const auto& monitor : set.monitors)
            if (!monitor.isResetContract) stated++;
        productOptions.boundaryProperties = stated;
        productOptions.proofs = verdicts;
        productOptions.environmentFingerprint = environmentFingerprint;
        productOptions.environmentShown = environmentShown;
        productOptions.environmentProfile = profile;
        // What generated this product (SPEC-broadcast D5). Both facts, not
        // one: the same command on a different build is a different product.
        productOptions.command = invocationLine;
        productOptions.binarySha256 = binaryDigest;
        productOptions.discharge = &discharge;
        // RULING 6: the run's own inputs, so a product that prints a
        // package-qualified or `$unit::' name can name the file that declares
        // it. Passed as the invocation gave them -- the derivation is a
        // statement about THIS run, and a path in a product header that came
        // from anywhere else would be a guess.
        productOptions.inputFiles = invocation.options.files;
        productOptions.includePaths = invocation.options.includePaths;

        auto stats = veval::transport::writeModuleSpecs(transports, aliases, ns,
                                                        productOptions);
        fieldProductOmissions = stats.fieldOmissions;
        // THE HEADLINE STAYS RAW (ruling D3). `Tier-2 not carried' is the
        // number of (property, instance) pairs that did not carry, which is
        // what report.md's 66,152 and every chip table count; the filter
        // decides what a reader of one module is SHOWN, and shrinking the
        // headline to the listed count would silently improve a published
        // number. So the raw total leads and the split follows it, and the
        // split PARTITIONS it: written out plus counted-by-class is exactly
        // the headline, over the same population an earlier run listed.
        const auto notCarried = stats.tier2Blocked + stats.tier2Aggregated;
        std::cerr << "wrote " << stats.files << " module spec(s) and "
                  << stats.notes << " notes file(s) to " << invocation.outPath
                  << " -- " << stats.tier1 << " Tier-1, " << stats.designStated
                  << " design constant(s), " << stats.tier2Partial
                  << " Tier-2 not whole, " << notCarried
                  << " Tier-2 not carried (" << stats.tier2Blocked
                  << " written out, " << stats.tier2Aggregated
                  << " counted by class)\n";
        // AND THE THIRD NUMBER, whenever it differs. The class lines in the
        // notes files count a LARGER population than the headline: they also
        // count the pairs nothing arrived at and no premise fired on, which
        // no run has ever written out. A reader who adds up the breakdowns
        // and gets more than the headline is right, and is owed the reason
        // here rather than left to work it out.
        if (stats.tier2Counted != stats.tier2Aggregated)
            std::cerr << "the class lines in those notes files count "
                      << stats.tier2Counted << " in all -- "
                      << (stats.tier2Counted - stats.tier2Aggregated)
                      << " more pair(s) that nothing arrived at and no "
                         "premise fired on, which no earlier run listed "
                         "either\n";
        // RULING 6, said out loud rather than left in eight headers: a product
        // that names another compilation unit is not a file a reader can hand
        // to a prover on its own, and the run that wrote it is where that is
        // cheapest to learn.
        if (stats.prerequisite != 0)
            std::cerr << stats.prerequisite << " of those module spec(s) name "
                      << "another compilation unit and carry a PREREQUISITE "
                         "block: their header names the file to read first\n";
        if (stats.stale != 0)
            std::cerr << "removed " << stats.stale
                      << " file(s) left by an earlier run\n";

        if (invocation.unifiedResultLayout) {
            veval::prove::VerdictMap viewVerdicts;
            const auto symevalRecords = symEvalRecordIndex(symEval.records);
            for (const auto& transport : transports) {
                if (!veval::transport::isTier1(transport)) continue;
                const auto key = veval::transport::proofKey(
                    transport.instance, transport.property);
                if (invocation.prove) {
                    const auto found = verdicts.find(key);
                    viewVerdicts[key] = found == verdicts.end()
                                            ? veval::transport::ProofLine{
                                                  "unknown", "not attempted: no verdict record"}
                                            : found->second;
                } else {
                    viewVerdicts[key] = {"unattempted",
                                         "not attempted: --prove was not requested"};
                }
                attachSymEvalProvenance(transport, viewVerdicts[key],
                                        symevalRecords);
            }
            veval::prove::ResultWriterOptions view;
            view.resultDir = resultRoot.string();
            view.productsDir = productsDir.string();
            view.repositoryRoot = std::filesystem::current_path().string();
            view.benchmark = resultRoot.filename().string();
            view.legacyLayout = false;
            const auto counts = veval::prove::writeByVerdict(viewVerdicts, view);
            writeUnifiedResultMetadata(invocation,
                                       productOptions.boundarySpecPath, counts);
            std::cerr << "wrote native by-verdict view to "
                      << (resultRoot / "by-verdict").string() << "\n";
        }
    }

    // The LOG: the machine-readable record the experiment reads. The same
    // execution that wrote the product writes it, so the two can never
    // disagree.
    if (!invocation.logDir.empty()) {
        generation::Phase logPhase("logs.export");
        std::filesystem::create_directories(invocation.logDir);
        writeEffectiveConfig(invocation);
        if (invocation.symEval) {
            symEval.recordsJson =
                veval::symbolic::writeRecords(symEval.records);
            auto symevalPath =
                std::filesystem::path(invocation.logDir) / "symeval.json";
            veval::util::writeAtomic(symevalPath.string(), [&](std::ostream& symevalFile) {
                symevalFile << symEval.recordsJson;
            });
            if (!invocation.outPath.empty()) {
                const auto products = std::filesystem::path(invocation.outPath) /
                    (invocation.unifiedResultLayout ? "products" : "");
                veval::symbolic::writeFieldProductManifest(
                    symEval.records, products, invocation.logDir, fieldProductOmissions);
            }
            std::cerr << "wrote symeval record to " << symevalPath.string()
                      << "\n";

            // AND THE RUN'S OWN COUNTS, beside the table (D2). A run that
            // found no edge writes an empty table, and an empty table is
            // indistinguishable from a run that never looked -- which is the
            // one thing a reader of a symeval-enabled campaign most needs
            // told. `zero edges' is a measurement and is reported as one.
            //
            // Beside the table rather than inside it: `symeval.json' is an
            // ARRAY, and `veval explain' plus four scripts read it as one.
            // Wrapping it in an object to carry five integers would be a
            // schema change for every reader and buys nothing this file does
            // not.
            auto summaryPath = std::filesystem::path(invocation.logDir) /
                               "symeval_summary.json";
            veval::util::writeAtomic(summaryPath.string(), [&](std::ostream& summaryFile) {
                summaryFile << "{\n  \"schema\": \"consflow-symeval-run/1\",\n"
                            << "  \"enabled\": true,\n"
                            << "  \"cone_cap\": " << invocation.symEvalConeCap
                            << ",\n  \"timeout_s\": "
                            << invocation.symEvalTimeoutSeconds << ",\n"
                            << "  \"candidate_edges\": " << symEval.candidates
                            << ",\n  \"obligations_proved\": " << symEval.full
                            << ",\n  \"partial\": " << symEval.partial
                            << ",\n  \"failed\": " << symEval.failed
                            << ",\n  \"landings_recovered\": "
                            << symEval.recovered << ",\n  \"records\": "
                            << symEval.records.size() << ",\n  \"reasons\": {";
                bool firstReason = true;
                for (const auto& [reason, count] : symEval.reasons) {
                    summaryFile << (firstReason ? "" : ", ") << "\""
                                << jsonEscape(reason) << "\": " << count;
                    firstReason = false;
                }
                summaryFile << "}\n}\n";
            });
            std::cerr << "wrote symeval summary to " << summaryPath.string()
                      << "\n";
        }
        auto path =
            std::filesystem::path(invocation.logDir) / "transport.json";
        veval::util::writeAtomic(path.string(), [&](std::ostream& file) {
            veval::transport::writeJson(transports, file, set.unsupported, authoredOverDriven,
                                        stoppedAbove);
        });
        std::cerr << "wrote log to " << path.string() << "\n";

        // THE SAME RECORDS, PER AUTHORED ENTRY (SPEC-broadcast D3). Written
        // by the same execution that wrote the ledger, so the two can never
        // disagree, and it checks its own identity as it writes: a report
        // whose buckets do not add up throws rather than being read.
        auto reachPath =
            std::filesystem::path(invocation.logDir) / "reach.json";
        veval::util::writeAtomic(reachPath.string(), [&](std::ostream& reachFile) {
            veval::transport::writeJson(
                veval::transport::reachReport(transports), reachFile);
        });
        std::cerr << "wrote reach report to " << reachPath.string() << "\n";

        // AND THE DESIGN ITSELF (SPEC-broadcast D4). Every question about
        // why an entry stopped where it did is a question about the graph,
        // and the ledger does not contain it: a reader can see that a
        // property stopped at an instance, not that the edge into it binds
        // forty-one ports of which four are of a kind nothing transports
        // across. Later specs -- proof lifting, counterexample lifting --
        // read this rather than the ledger.
        auto graphPath =
            std::filesystem::path(invocation.logDir) / "graph.json";
        const auto graph = veval::transport::designGraph(
            edges, transports, invocation.environmentProfile);
        veval::util::writeAtomic(graphPath.string(), [&](std::ostream& graphFile) {
            veval::transport::writeGraphJson(graph, graphFile);
        });
        std::cerr << "wrote design graph to " << graphPath.string() << "\n";

        // AND THE PAIRING, beside it. Written on every run that keeps a log,
        // proving or regenerating: the assumptions a product grants are the
        // same assumptions whether or not an engine ran this time, and a
        // rebuild that dropped the record of who owes them would leave the
        // product's `proof:' lines pointing at a file that is not there.
        auto dischargePath =
            std::filesystem::path(invocation.logDir) / "discharge.json";
        veval::util::writeAtomic(dischargePath.string(), [&](std::ostream& dischargeFile) {
            veval::transport::writeJson(discharge, dischargeFile);
        });
        std::cerr << "wrote discharge report to " << dischargePath.string()
                  << "\n";
        veval::qualify::writeDatabase(invocation.logDir, graph, transports,
                                     discharge, edges, symEval.records);
        std::cerr << "wrote indexed lowering database to "
                  << (std::filesystem::path(invocation.logDir) / "consflow.sqlite") << "\n";
    }

    // THE PREMISE VALIDATION (ruling, Leiqi, 2026-08-12): a formal proof
    // obligation for every assumption this run plants, each decided in the
    // context that justifies it. AFTER the record and the product, because it
    // changes neither: verdicts.json, discharge.json and the module specs are
    // byte for byte what they were, and premise_validation.json is laid down
    // beside them. See prove/PremiseValidation.h for the obligations and the
    // soundness argument.
    if (invocation.validatePremises) {
        veval::prove::PremiseValidationOptions validation;
        validation.design = invocation.options;
        validation.prove.bound = invocation.bound;
        // The same engine rule as --prove: only an unbounded engine can
        // write `proved', which is the one word this ledger exists for.
        validation.prove.engine =
            invocation.engineChosen ? invocation.engine : "k-induction";
        validation.prove.verbosity = invocation.options.verbosity;
        validation.prove.trace.signalsPerTimeframe = invocation.traceSignals;
        validation.timeoutSeconds = invocation.proveTimeoutSeconds;
        validation.memoryGb = invocation.proveMemoryGb;
        validation.traceDir =
            (std::filesystem::path(invocation.logDir) / "premise_cex")
                .string();
        std::filesystem::create_directories(validation.traceDir);
        validation.wholeDesignInstance =
            veval::prove::wholeDesignInstance(edges);

        auto validated = veval::prove::validatePremises(
            design, transports, set, edges, environment, validation,
            std::cerr);

        auto path = std::filesystem::path(invocation.logDir) /
                    "premise_validation.json";
        veval::util::writeAtomic(path.string(), [&](std::ostream& file) {
            veval::prove::writeJson(validated, file);
        });
        veval::prove::writeSummary(validated, std::cerr, path.string());
    }

    // Both forms from one elaboration.
    //
    // The two are for different readers -- text for a person, JSON for the
    // manifest -- and running the tool twice to get them would double the
    // chip boundary's seven minutes and, worse, leave two runs that could in
    // principle disagree. The manifest's whole claim is that every candidate
    // pair is accounted for exactly once; it should not be reading a
    // different execution from the one a human checked.
    if (!invocation.jsonOut.empty()) {
        veval::util::writeAtomic(invocation.jsonOut, [&](std::ostream& file) {
            veval::transport::writeJson(transports, file, set.unsupported,
                                        authoredOverDriven, stoppedAbove);
        });
        std::cerr << "wrote JSON report to " << invocation.jsonOut << "\n";
    }

    // A separate file, and off by default. The certificate carries whole
    // expression trees plus the elaborated equalities behind them, so it is
    // much larger than the report; writing it into the ordinary output would
    // make every run pay for a check almost no run performs.
    if (!invocation.certificate.empty()) {
        veval::util::writeAtomic(invocation.certificate, [&](std::ostream& file) {
            veval::transport::writeCertificates(transports,
                                                design.transitionSystem(), file,
                                                invocation.certificateHops);
        });
        std::cerr << "wrote certificate to " << invocation.certificate << "\n";
    }

    return 0;
}

// Transport every property down every edge, then decide the ones that
// arrived -- each against the child on its own, elaborated fresh.
int runProve(const Invocation& invocation) {
    const auto profile = environmentProfile(invocation);
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto monitors = veval::automaton::filter(
        veval::automaton::monitors(design.transitionSystem(),
                                   design.messageHandler()),
        invocation.propertyFilters);
    reportRefusals(monitors);
    // Ruling 8, the same gate on the same set: nothing is proved either.
    if (reportReservedLabels(monitors) != 0) return 2;
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports = veval::transport::transportAll(
        monitors, edges, aliases, {},
        veval::transport::blackboxInstances(design.transitionSystem(), edges));

    // The same guard `transport' prints, on the same transports. This command
    // grants the same assumptions to every attempt it makes below, so it owes
    // a reader the same disclosure.
    // `prove' writes no manifest at all, so the block leaves out the line
    // that points at one.
    veval::transport::warnAuthoredAssumesOverDriven(
        veval::transport::authoredAssumesOverDriven(transports), std::cerr,
        false);

    namespacet environmentNs(design.transitionSystem().symbol_table);
    auto environment = veval::prove::environment(
        transports, edges, design.transitionSystem(), environmentNs);

    std::size_t decided = 0, held = 0, assumed = 0;

    for (const auto& transport : transports) {
        if (transport.result == veval::transport::TransportResult::Blocked ||
            !transport.placed)
            continue;
        // Not an obligation and not a landing: an environment fact, already
        // turned into a premise. See prove/Environment.h.
        if (transport.isResetContract) continue;


        // An assumption is not an obligation. A module cannot be asked to
        // establish something about signals it only receives, and asking
        // anyway produces a refutation that says nothing about the module --
        // it is the same property, assumed a few lines below, so proving it
        // here would be proving what has just been granted.
        if (veval::transport::usableAsAssumption(transport)) {
            assumed++;
            continue;
        }

        // AND A PART-ARRIVED LANDING IS NOT AN OBLIGATION EITHER (D6). Some
        // of what the property observes did not carry, so a sentence stated
        // here would name signals this module does not have -- the same test
        // `tier1' applies to the product, applied to the attempt. Before D6
        // such a record read `blocked' and the test above caught it.
        if (transport.result != veval::transport::TransportResult::Full)
            continue;

        // The child, on its own. This is the claim being tested: that the
        // property can be discharged without the parent in the picture.
        // Not `top = transport.module': a module elaborated on its own takes
        // its DEFAULT parameters, which is usually not the module the design
        // instantiated. The harness gives it the instance's own.
        auto built = veval::frontend::harness(
            invocation.options, transport.module, transport.edge.parameters,
            "/tmp");

        veval::prove::ProveOptions proveOptions;
        proveOptions.bound = invocation.bound;
        proveOptions.engine = invocation.engine;
        proveOptions.verbosity = invocation.options.verbosity;

        std::cout << transport.property << "  ->  " << transport.instance
                  << " : " << transport.module << "   ";

        try {
            auto child =
                veval::frontend::ElaboratedDesign::elaborate(built.options);
            auto childScope = child.top() + '.' + built.instancePath;

            auto mismatch = veval::transport::elaborationMismatch(
                design.transitionSystem(), transport.edge,
                child.transitionSystem(), childScope);
            if (!mismatch.empty()) {
                std::cout << "unsupported  " << mismatch << "\n";
                continue;
            }

            auto rerooted =
                veval::transport::rerootToChild(transport, childScope);

            // Everything that arrived at THIS instance as an environment
            // constraint, spliced in alongside. Without it the module is
            // elaborated with every input free, and a property whose truth
            // depends on the context it is used in -- which is most of what a
            // boundary specification says -- is refuted for a reason that has
            // nothing to do with the module. That is the whole of TODO.md 5:
            // 109 systolic landings, 109 refutations, none of them about the
            // design.
            //
            // Per INSTANCE and not per module: a constraint carried to `u_a'
            // is guaranteed by u_a's context and says nothing about u_b's,
            // even when both are the same module. Same partition as the
            // product files.
            //
            // This is assume-guarantee, and it is sound only because every
            // assumption used here is discharged as an assertion somewhere
            // else in the same run -- a property of the run, not of this
            // call.
            std::vector<veval::automaton::Monitor> given;
            for (const auto& other : transports) {
                if (other.instance != transport.instance) continue;
                if (!veval::transport::usableAsAssumption(other)) continue;
                if (!profile.usesAssumption(other.instance, other.property))
                    continue;
                given.push_back(
                    veval::transport::rerootToChild(other, childScope));
            }

            auto found = environment.find(transport.instance);
            auto premises = found == environment.end()
                                ? veval::prove::Environment{}
                                : veval::prove::forChild(
                                      found->second, transport.instance,
                                      childScope);

            auto result = veval::prove::prove(child, rerooted, proveOptions,
                                              given, premises);

            decided++;
            if (result.verdict == veval::prove::Verdict::Proved ||
                result.verdict == veval::prove::Verdict::ProvedWithBound)
                held++;

            std::cout << veval::prove::toString(result.verdict);
            if (result.bound != 0) std::cout << " (bound " << result.bound << ")";
            std::cout << "  " << result.seconds << "s";
            // How many were assumed is part of the verdict, not decoration:
            // a proof standing on nothing and a proof standing on four
            // environment constraints are different claims.
            std::cout << "  [assuming " << given.size() << "]";
            if (!result.detail.empty()) std::cout << "  " << result.detail;
        } catch (const std::exception& error) {
            std::cout << "child did not elaborate: " << error.what();
        }

        std::cout << "\n";
    }

    std::cout << "\n" << held << " of " << decided
              << " decided properties hold; " << assumed
              << " landing(s) were environment constraints and were assumed "
                 "rather than proved\n";
    return 0;
}

// The measurement the project exists to make: every property decided twice,
// once against the whole design and once against each child it reaches.
int runEvaluate(const Invocation& invocation) {
    veval::evaluate::EvaluateOptions options;
    options.design = invocation.options;
    options.prove.bound = invocation.bound;
    options.prove.engine = invocation.engine;
    options.prove.verbosity = invocation.options.verbosity;
    options.skipMonolithic = invocation.skipMonolithic;
    options.entailment = invocation.entailment;
    options.timeoutSeconds = invocation.timeoutSeconds;
    options.memoryLimitGb = invocation.memoryLimitGb;
    if (!invocation.taintList.empty()) {
        std::ifstream list(invocation.taintList);
        std::string name;
        while (std::getline(list, name))
            if (!name.empty()) options.taintedSignals.insert(name);
    }
    options.minDepth = invocation.minDepth;
    options.propertyFilters = invocation.propertyFilters;

    auto evaluation = veval::evaluate::evaluate(options);

    if (invocation.json)
        veval::evaluate::writeJson(evaluation, std::cout);
    else
        veval::evaluate::writeText(evaluation, std::cout);

    return evaluation.topElaborationError.empty() ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2 || std::strcmp(argv[1], "-h") == 0 ||
        std::strcmp(argv[1], "--help") == 0) {
        usage();
        return argc < 2 ? 1 : 0;
    }

    try {
        veval::util::atomicOutputCreationMode();
        std::string childError;
        if (!veval::util::ensureWaitableChildren(childError))
            throw std::runtime_error(childError);
        auto invocation = parseArgs(argc, argv);
        applyConfig(invocation);

        if (!invocation.generationProfile.empty() && invocation.command != "transport")
            throw std::runtime_error("--generation-profile belongs to transport");

        // `--escalate' belongs to `transport --prove' and to nothing else.
        // The separate `prove' command writes no record and no product, so an
        // escalated verdict there would have nowhere to land -- and a flag
        // that is silently ignored is a flag a reader believes took effect.
        if (!invocation.escalate.empty() && invocation.command != "transport")
            throw std::runtime_error(
                "--escalate belongs to `transport --prove', which is where the "
                "verdict record and the product it writes into are; `" +
                invocation.command + "' has neither");

        // The same rule for the premise validation: it enumerates the pairs
        // from the transport machinery and writes beside the transport's own
        // record, and a flag silently ignored is a flag a reader believes
        // took effect.
        if (invocation.validatePremises && invocation.command != "transport")
            throw std::runtime_error(
                "--validate-premises belongs to `transport', whose landings "
                "and derived premises are what it validates; `" +
                invocation.command + "' has none");

        if (invocation.symEval && invocation.command != "transport")
            throw std::runtime_error(
                "--symeval belongs to `transport'; use `veval symeval' for the "
                "standalone ConsFlow demo");
        if (!invocation.symEvalConstraints.empty() &&
            invocation.command != "symeval")
            throw std::runtime_error(
                "--constraints belongs to `symeval', whose standalone decoder "
                "mode owns those predicates");
        if (invocation.symEvalCrosscheck && invocation.command != "symeval" &&
            invocation.command != "transport")
            throw std::runtime_error(
                "--symeval-crosscheck belongs to `symeval' or `transport --symeval'");
        if (invocation.unifiedResultLayout &&
            invocation.command != "transport")
            throw std::runtime_error(
                "--result-layout belongs to `transport', which writes the "
                "result tree");

        if (invocation.command == "freex") return runFreeX(invocation);
        if (invocation.command == "sigma") return runSigma(invocation);
        if (invocation.command == "contracts") return runContracts(invocation);
        if (invocation.command == "automaton") return runAutomaton(invocation);
        if (invocation.command == "symeval") return runSymEval(invocation);
        if (invocation.command == "explain") return runExplain(invocation);
        if (invocation.command == "transport") return runTransport(invocation);
        if (invocation.command == "reach") return runReach(invocation);
        if (invocation.command == "prove") return runProve(invocation);
        if (invocation.command == "evaluate") return runEvaluate(invocation);

        std::cerr << "veval: unknown command '" << invocation.command << "'\n";
        usage();
        return 1;
    } catch (const std::exception& error) {
        std::cerr << "veval: " << error.what() << '\n';
        return 1;
    }
}
