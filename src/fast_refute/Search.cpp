#include "Search.h"
#include "util/JsonEscape.h"

#include <algorithm>
#include <chrono>
#include <set>
#include <utility>

namespace veval::fast_refute {
namespace {
using Clock = std::chrono::steady_clock;
double elapsed(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}
const char* statusName(SatResult result) {
    return result == SatResult::sat ? "sat" : result == SatResult::unsat ? "unsat" : "unknown";
}
std::string json(const std::string& text) { return "\"" + util::jsonEscape(text) + "\""; }
std::string symbolIdentity(const std::string& name) {
    return name.size() >= 2 && name.front() == '|' && name.back() == '|' ? name.substr(1, name.size() - 2) : name;
}
SolverOptions solverOptions(const SearchOptions& options) {
    std::vector<std::string> command;
    if (options.solver == "z3") command = {"z3", "-smt2", "-in"};
    else if (options.solver == "cvc5") command = {"cvc5", "--incremental", "--lang", "smt2"};
    else throw std::runtime_error("Only z3 and cvc5 are supported");
    return {command, options.queryTimeout, options.cancelled, options.dump};
}
void setup(SolverSession& solver, const Model& model, const SearchOptions& options) {
    solver.write("(set-option :print-success false)");
    solver.write("(set-option :produce-models true)");
    if (options.activation == "assumptions" && options.solver == "cvc5")
        solver.write("(set-option :produce-unsat-assumptions true)");
    else
        solver.write("(set-option :produce-unsat-cores true)");
    solver.write("(set-option :global-declarations false)");
    solver.write("(set-logic " + model.logic + ")");
    solver.write("(set-option " + std::string(options.solver == "z3" ? ":timeout " : ":tlimit-per ") +
                 std::to_string(options.queryTimeout.count()) + ")");
}
void assertion(SolverSession& solver, const Expr& expr) { solver.write("(assert " + emit(expr) + ")"); }
std::set<Path> allPaths(const Model& model) {
    std::set<Path> result;
    for (const auto& [path, module] : model.instances) result.insert(path);
    return result;
}

class Definitions {
    const Model& model_;
    SolverSession& solver_;
    std::vector<std::vector<std::size_t>> dependencies_;
    std::vector<bool> loaded_;
    std::vector<std::size_t> references(const Expr& expr) const {
        std::vector<const Expr*> pending{&expr};
        std::set<std::size_t> result;
        while (!pending.empty()) {
            const auto* node = pending.back(); pending.pop_back();
            if (node->list) for (const auto& item : node->items) pending.push_back(&item);
            else {
                const auto found = model_.symbols.find(node->atom);
                if (found != model_.symbols.end()) result.insert(found->second);
            }
        }
        return {result.begin(), result.end()};
    }
public:
    std::size_t loaded = 0;
    bool queryScope = false;
    Definitions(const Model& model, SolverSession& solver) : model_(model), solver_(solver),
        dependencies_(model.forms.size()), loaded_(model.forms.size(), false) {
        for (std::size_t i = 0; i < model.forms.size(); ++i) {
            std::vector<Expr> tail(model.forms[i].items.begin() + 2, model.forms[i].items.end());
            dependencies_[i] = references(Expr::sequence(std::move(tail)));
        }
    }
    void ensure(const Expr& expr) {
        std::vector<std::pair<std::size_t, bool>> pending;
        for (auto index : references(expr)) pending.emplace_back(index, false);
        std::set<std::size_t> visiting;
        while (!pending.empty()) {
            const auto [index, ready] = pending.back(); pending.pop_back();
            if (loaded_[index]) continue;
            if (queryScope) throw std::runtime_error("Model definitions must be loaded before a query scope");
            if (ready) {
                solver_.write(emit(model_.forms[index]));
                loaded_[index] = true; ++loaded; visiting.erase(index);
            } else {
                if (!visiting.insert(index).second) throw std::runtime_error("Cyclic model definition dependency");
                pending.emplace_back(index, true);
                for (auto dependency : dependencies_[index]) pending.emplace_back(dependency, false);
            }
        }
    }
    void all() {
        for (const auto& form : model_.forms) ensure(form.items[1]);
    }
};

struct QueryContext {
    SolverSession solver;
    Definitions definitions;
    std::map<std::string, unsigned> emitted;
    std::map<std::string, std::string> coreContext;
    std::vector<Expr> queryAssumptions;
    unsigned querySerial = 0, frames = 0;

    QueryContext(const Model& model, const SearchOptions& options)
        : solver(solverOptions(options)), definitions(model, solver) {
        setup(solver, model, options);
        if (options.eager) definitions.all();
        for (const auto& [key, group] : model.groups) {
            emitted.emplace(key, 0);
            solver.write("(declare-fun " + group.guard + " () Bool)");
        }
    }
};
}

struct Search::Impl {
    const Model& model;
    SearchOptions options;
    QueryContext local;
    std::unique_ptr<QueryContext> validation;
    QueryContext* context = &local;
    Path scope;
    std::set<std::string> active, all;
    SearchResult result;
    Clock::time_point start = Clock::now();

    Impl(const Model& model, SearchOptions settings) : model(model), options(std::move(settings)),
        local(model, options), scope(options.seed) {
        for (const auto& [key, group] : model.groups) all.insert(key);
        active = options.strategy == "direct" ? all : model.activeFor(scope);
        result.depth = options.depth; result.property = model.property;
        result.activation = options.activation;
        result.validationSession = options.validationSession;
        result.fullQuery = options.fullQuery;
        result.propertyInstance = pathName(model.propertyPath);
        result.totalGroups = model.groups.size(); result.totalDefinitions = model.forms.size();
    }
    void assertExpr(const Expr& expr) {
        if (!expr.list && expr.atom == "true") return;
        context->definitions.ensure(expr); assertion(context->solver, expr);
    }
    void materialize(const std::set<std::string>& keys) {
        for (const auto& key : keys) {
            const auto& group = model.groups.at(key);
            for (unsigned step = context->emitted.at(key); step < context->frames; ++step)
                assertExpr(call("=>", {Expr::symbol(group.guard), model.at(group.fragments, step)}));
            context->emitted.at(key) = context->frames;
        }
    }
    void addFrame(const std::set<std::string>& keys) {
        context->definitions.ensure(Expr::symbol(quote(model.top + "_s")));
        context->solver.write("(declare-fun fr_s" + std::to_string(context->frames) + " () " + quote(model.top + "_s") + ")");
        const auto initial = call(quote(model.top + "_is"), {model.state({}, context->frames)});
        assertExpr(context->frames == 0 ? initial : call("not", {initial}));
        assertExpr(model.at(model.mandatory, context->frames));
        ++context->frames; materialize(keys);
    }
    void selectValidation(unsigned frame) {
        if (options.validationSession == "shared") return;
        if (!validation) {
            auto settings = options;
            // Never interleave commands from two processes in one SMT transcript.
            settings.dump = options.validationDump;
            validation = std::make_unique<QueryContext>(model, settings);
        }
        context = validation.get();
        while (context->frames <= frame) addFrame(all);
    }
    std::set<Path> projectionPaths() const {
        std::set<Path> paths{scope};
        if (options.activeProjection) {
            paths.insert(Path{}); paths.insert(model.propertyPath);
            for (const auto& [path, module] : model.instances)
                if (active.count("body:" + pathName(path))) paths.insert(path);
        }
        return paths;
    }
    using Projection = std::vector<std::pair<Expr, Expr>>;
    void begin(const std::set<std::string>& keys, unsigned frame,
               const Projection& projection = {}, bool named = false) {
        materialize(keys);
        context->definitions.ensure(model.bad(frame));
        for (const auto& net : model.nets(keys == all ? allPaths(model) : projectionPaths()))
            context->definitions.ensure(model.net(net, 0));
        if (keys == all) for (unsigned step = 0; step <= frame; ++step) context->definitions.ensure(model.original(step));
        context->solver.write("(push 1)");
        context->definitions.queryScope = true;
        context->coreContext.clear();
        context->queryAssumptions.clear();
        ++context->querySerial;
        unsigned index = 0;
        for (const auto& [key, group] : model.groups) {
            auto term = Expr::symbol(group.guard);
            if (!keys.count(key)) term = call("not", {term});
            if (options.activation == "assumptions") {
                context->queryAssumptions.push_back(term);
                if (named && keys.count(key)) context->coreContext.emplace(symbolIdentity(group.guard), key);
                continue;
            }
            if (keys.count(key) && named) {
                // Keep each named query independent of solver naming caches.
                const auto label = "fr_context_" + std::to_string(context->querySerial) + "_" + std::to_string(index);
                context->coreContext.emplace(label, key);
                term = call("!", {term, Expr::symbol(":named"), Expr::symbol(label)});
            }
            assertExpr(term); ++index;
        }
        for (const auto& [expr, value] : projection) assertExpr(call("=", {expr, value}));
        assertExpr(model.bad(frame));
    }
    SatResult check(const std::string& phase, unsigned frame, const std::set<std::string>& keys) {
        if (options.log) *options.log << "FR query-start phase=" << phase << " frame=" << frame
                                     << " groups=" << keys.size() << '/' << all.size() << '\n' << std::flush;
        const auto began = Clock::now();
        SatResult status;
        if (keys == all && options.fullQuery == "qfufbv") {
            // Reuse the submitted formulas, but preprocess the complete current
            // query afresh. Partial-context queries retain incremental solving.
            const auto answer = context->solver.request("(check-sat-using qfufbv)");
            if (!answer.list && answer.atom == "sat") status = SatResult::sat;
            else if (!answer.list && answer.atom == "unsat") status = SatResult::unsat;
            else if (!answer.list && answer.atom == "unknown") status = SatResult::unknown;
            else throw SolverFailure(FailureKind::protocol, "Unexpected tactical check response: " + emit(answer));
        } else status = options.activation == "assumptions" ?
            context->solver.checkSatAssuming(context->queryAssumptions) : context->solver.checkSat();
        result.queries.push_back({phase, statusName(status), frame, keys.size(), context->definitions.loaded, elapsed(began)});
        if (options.log) *options.log << "FR " << phase << " frame=" << frame << " " << statusName(status)
                                     << " groups=" << keys.size() << '/' << all.size() << '\n' << std::flush;
        return status;
    }
    void endQuery() {
        context->solver.write("(pop 1)");
        context->definitions.queryScope = false;
        context->queryAssumptions.clear();
    }
    std::vector<std::string> contextCore() {
        // Z3 includes assumption literals in get-unsat-core. cvc5's SMT-LIB
        // interface reports them separately from named assertions.
        if (options.activation != "assumptions" || options.solver != "cvc5") return context->solver.unsatCore();
        std::vector<std::string> labels;
        for (const auto& literal : context->solver.unsatAssumptions()) {
            if (literal.list) throw std::runtime_error("Validation core contains a non-positive context literal");
            labels.push_back(literal.atom);
        }
        return labels;
    }
    Projection snapshot(const std::set<Path>& paths, unsigned frame, Trace* trace = nullptr) {
        const auto nets = model.nets(paths);
        const auto began = Clock::now();
        if (options.log) *options.log << "FR snapshot-start nets=" << nets.size()
                                     << " frames=" << frame + 1 << '\n' << std::flush;
        Projection projection;
        for (unsigned step = 0; step <= frame; ++step) {
            std::vector<Expr> expressions;
            for (const auto& net : nets) expressions.push_back(model.net(net, step));
            const auto values = context->solver.values(expressions);
            std::map<std::string, std::string> sample;
            for (std::size_t i = 0; i < nets.size(); ++i) {
                const auto bits = bitString(values[i]);
                if (bits.size() != nets[i].width) throw std::runtime_error("Solver value has the wrong signal width");
                projection.emplace_back(expressions[i], values[i]);
                sample.emplace(pathName(nets[i].path) + ":" + nets[i].name, bits);
            }
            if (trace) trace->push_back(std::move(sample));
        }
        if (options.log) *options.log << "FR snapshot-done ms=" << elapsed(began) << '\n' << std::flush;
        return projection;
    }
    void unknown(const std::string& phase) {
        result.verdict = "unknown"; result.reason = phase + " query returned unknown";
    }
    void confirm(unsigned frame) {
        for (unsigned step = 0; step <= frame; ++step) assertExpr(model.original(step));
        const auto status = check("confirm", frame, all);
        if (status == SatResult::unsat) throw std::runtime_error("Partition disagrees with the original model");
        if (status == SatResult::unknown) unknown("Confirmation");
        else { snapshot(allPaths(model), frame, &result.trace); result.verdict = "refuted"; }
        endQuery();
    }
    void loop() {
        for (unsigned frame = 0; frame < options.depth; ++frame) {
            result.lastFrame = frame; addFrame(active);
            while (true) {
                begin(active, frame);
                const auto status = check("local", frame, active);
                if (status == SatResult::unsat) { endQuery(); result.cleanFrames = frame + 1; break; }
                if (status == SatResult::unknown) { endQuery(); unknown("Local"); return; }
                if (active == all) { confirm(frame); return; }
                const auto projection = snapshot(projectionPaths(), frame);
                endQuery();
                selectValidation(frame);
                begin(all, frame, projection, true);
                const auto validationStatus = check("validate", frame, all);
                if (validationStatus == SatResult::sat) { confirm(frame); return; }
                if (validationStatus == SatResult::unknown) { endQuery(); unknown("Validation"); return; }
                std::set<std::string> added;
                if (options.strategy == "core") {
                    const auto labels = contextCore();
                    for (const auto& rawLabel : labels) {
                        const auto label = symbolIdentity(rawLabel);
                        if (!context->coreContext.count(label)) throw std::runtime_error("Unsat core contains an unknown context label");
                        const auto& key = context->coreContext.at(label);
                        if (!active.count(key)) added.insert(key);
                    }
                } else {
                    while (added.empty() && !scope.empty()) {
                        scope.pop_back();
                        for (const auto& key : model.activeFor(scope)) if (!active.count(key)) added.insert(key);
                    }
                    if (added.empty()) for (const auto& key : all) if (!active.count(key)) added.insert(key);
                }
                endQuery();
                context = &local;
                if (added.empty()) throw std::runtime_error("Infeasible candidate has no missing context to restore");
                active.insert(added.begin(), added.end()); ++result.refinements;
                if (options.log) {
                    *options.log << "FR refine frame=" << frame << " added=" << added.size() << '\n';
                    for (const auto& key : added) *options.log << "FR restore " << key << '\n';
                    *options.log << std::flush;
                }
            }
        }
        result.verdict = "bounded-clean";
    }
    void finish() {
        local.solver.finish();
        if (validation) validation->solver.finish();
    }
    CleanupResult close() {
        auto cleanup = local.solver.close();
        if (validation) {
            const auto other = validation->solver.close();
            cleanup.complete = cleanup.complete && other.complete;
            if (!other.error.empty()) {
                if (!cleanup.error.empty()) cleanup.error += "; ";
                cleanup.error += other.error;
            }
        }
        return cleanup;
    }
};

Search::Search(const Model& model, SearchOptions options) {
    if (!options.depth) throw std::runtime_error("BMC depth must be positive");
    if (!model.instances.count(options.seed)) throw std::runtime_error("Unknown seed instance: " + pathName(options.seed));
    if (options.strategy != "core" && options.strategy != "ancestor" && options.strategy != "direct")
        throw std::runtime_error("Unknown search strategy");
    if (options.activation != "scoped" && options.activation != "assumptions")
        throw std::runtime_error("Unknown context activation mode");
    if (options.validationSession != "shared" && options.validationSession != "separate")
        throw std::runtime_error("Unknown validation session mode");
    if (options.fullQuery != "incremental" && options.fullQuery != "qfufbv")
        throw std::runtime_error("Unknown full-query mode");
    if (options.fullQuery == "qfufbv" && (options.solver != "z3" || options.activation != "scoped"))
        throw std::runtime_error("qfufbv full queries require Z3 with scoped activation");
    impl_ = std::make_unique<Impl>(model, std::move(options));
}
Search::~Search() = default;
SearchResult Search::run() {
    auto& state = *impl_;
    try {
        state.loop();
        state.finish();
        if (state.result.verdict == "refuted") {
            const auto began = Clock::now();
            if (state.options.log) *state.options.log << "FR witness-start\n" << std::flush;
            verifyWitness(state.model, state.options, state.result);
            state.result.witnessChecked = true;
            if (state.options.log) *state.options.log << "FR witness-done ms=" << elapsed(began) << '\n' << std::flush;
        }
    } catch (SolverFailure& error) {
        const auto cleanup = state.close();
        if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, std::string(error.what()) + "; " + cleanup.error);
        if (error.kind == FailureKind::timeout || error.kind == FailureKind::cancelled ||
            error.kind == FailureKind::inconclusive) {
            state.result.verdict = "unknown";
            state.result.reason = error.what();
            state.result.trace.clear();
            state.result.witnessChecked = false;
        } else {
            if (error.kind != FailureKind::cleanup) error.cleanupConfirmed = true;
            throw;
        }
    } catch (...) {
        const auto cleanup = state.close();
        if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, cleanup.error);
        throw;
    }
    state.result.activeGroups = state.active.size(); state.result.loadedDefinitions = state.local.definitions.loaded;
    if (state.validation) state.result.validationLoadedDefinitions = state.validation->definitions.loaded;
    state.result.elapsedMs = elapsed(state.start); state.result.cleanupConfirmed = true;
    return state.result;
}

void verifyWitness(const Model& model, const SearchOptions& options, const SearchResult& result) {
    if (result.trace.empty() || result.trace.size() != result.lastFrame + 1)
        throw std::runtime_error("Incomplete witness frame range");
    auto settings = options; settings.dump = nullptr;
    SolverSession solver(solverOptions(settings));
    try {
        setup(solver, model, settings);
        // Source declaration order, without the lazy dependency graph.
        for (const auto& form : model.forms) solver.write(emit(form));
        const auto nets = model.nets(allPaths(model));
        for (unsigned frame = 0; frame < result.trace.size(); ++frame) {
            solver.write("(declare-fun fr_s" + std::to_string(frame) + " () " + quote(model.top + "_s") + ")");
            const auto initial = call(quote(model.top + "_is"), {model.state({}, frame)});
            assertion(solver, frame == 0 ? initial : call("not", {initial}));
            assertion(solver, model.original(frame));
            if (result.trace[frame].size() != nets.size()) throw std::runtime_error("Witness signal inventory mismatch");
            for (const auto& net : nets) {
                const auto key = pathName(net.path) + ":" + net.name;
                const auto found = result.trace[frame].find(key);
                if (found == result.trace[frame].end() || found->second.size() != net.width ||
                    found->second.find_first_not_of("01") != std::string::npos)
                    throw std::runtime_error("Malformed witness value: " + key);
                const auto accessor = model.symbols.at(quote(model.instances.at(net.path) + "_n " + net.name));
                const bool boolean = model.forms[accessor].items[3] == Expr::symbol("Bool");
                const auto value = boolean ? (found->second == "1" ? "true" : "false") : "#b" + found->second;
                assertion(solver, call("=", {model.net(net, frame), Expr::symbol(value)}));
            }
        }
        assertion(solver, model.bad(result.lastFrame));
        const auto status = solver.checkSat();
        solver.finish();
        if (status == SatResult::unknown) throw SolverFailure(FailureKind::inconclusive, "Independent witness check returned unknown");
        if (status != SatResult::sat) throw std::runtime_error("Independent original-model witness check rejected the trace");
    } catch (SolverFailure& error) {
        const auto cleanup = solver.close();
        if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, cleanup.error);
        error.cleanupConfirmed = true;
        throw;
    } catch (...) {
        const auto cleanup = solver.close();
        if (!cleanup.complete) throw SolverFailure(FailureKind::cleanup, cleanup.error);
        throw;
    }
}

void SearchResult::writeJson(std::ostream& stream) const {
    stream << "{\n  \"verdict\": " << json(verdict) << ",\n  \"reason\": " << json(reason)
           << ",\n  \"property\": " << json(property) << ",\n  \"property_instance\": " << json(propertyInstance)
           << ",\n  \"context_activation\": " << json(activation)
           << ",\n  \"validation_session\": " << json(validationSession)
           << ",\n  \"full_query\": " << json(fullQuery)
           << ",\n  \"depth\": " << depth << ",\n  \"last_frame\": " << lastFrame
           << ",\n  \"bounded_clean_frames\": " << cleanFrames << ",\n  \"refinements\": " << refinements
           << ",\n  \"active_groups\": " << activeGroups << ",\n  \"total_groups\": " << totalGroups
           << ",\n  \"loaded_definitions\": " << loadedDefinitions << ",\n  \"total_definitions\": " << totalDefinitions
           << ",\n  \"validation_loaded_definitions\": " << validationLoadedDefinitions
           << ",\n  \"cleanup_confirmed\": " << (cleanupConfirmed ? "true" : "false")
           << ",\n  \"witness_checked\": " << (witnessChecked ? "true" : "false")
           << ",\n  \"assumption_consistency\": \"unchecked\",\n  \"elapsed_ms\": " << elapsedMs << ",\n  \"queries\": [";
    bool first = true;
    for (const auto& event : queries) {
        if (!first) stream << ',';
        first = false;
        stream << "\n    {\"phase\":" << json(event.phase) << ",\"frame\":" << event.frame
               << ",\"status\":" << json(event.status) << ",\"active_groups\":" << event.activeGroups
               << ",\"loaded_definitions\":" << event.loadedDefinitions << ",\"solver_ms\":" << event.elapsedMs << '}';
    }
    stream << "\n  ],\n  \"trace\": ";
    if (trace.empty()) stream << "null";
    else {
        stream << '['; bool firstFrame = true;
        for (const auto& sample : trace) {
            if (!firstFrame) stream << ',';
            firstFrame = false; stream << "\n    {"; first = true;
            for (const auto& [net, bits] : sample) {
                if (!first) stream << ',';
                first = false; stream << json(net) << ':' << json(bits);
            }
            stream << '}';
        }
        stream << "\n  ]";
    }
    stream << "\n}\n";
}

} // namespace veval::fast_refute
