// smt2_probe: can CBMC's `smt2_convt' encode the shapes the bit-field task
// will need, one shape at a time, against answers written down first?
//
// SPEC-generation-baseline D1.  This is an INVESTIGATION, not a delivery.
// It changes no generation path.  It is built but deliberately NOT
// registered with ctest: `make test' asks a fixed set of questions and this
// asks a new one, so it belongs to `make devcheck'.
//
// The path is fixed: a real front-end expression and its real type ->
// `smt2_convt' -> an SMT2 file -> the external cvc5.  Nothing is solved in
// process, and nothing is copied out of `SymbolicEvaluator' -- its `term'
// and `bv()' are private for a reason, and a probe that reimplemented them
// would be measuring itself.
//
// For every shape the corpus holds two modules: `s_<shape>', whose `assign'
// right-hand side IS the shape, and `w_<shape>', the same ports with a
// right-hand side that does not follow.  Two questions per shape:
//
//   self   assert the relation and the negation of the same relation.
//          Must be UNSAT.  A shape that comes back `sat' here was encoded
//          into something that does not even agree with itself.
//   wrong  assert the relation and the negation of the WRONG one.  Must be
//          SAT, and the model is the input that tells them apart.  Without
//          this half a converter that emitted `true' for everything would
//          pass.
//
// A shape the converter refuses is recorded with the exception, the
// expression and the type.  It is a result, not a crash.
//
//   ./build/smt2_probe --corpus test/corpora/probe/shapes.sv --out DIR
//                      [--cvc5 PATH]

#include "frontend/ElaboratedDesign.h"

#include <ebmc/transition_system.h>
#include <solvers/smt2/smt2_conv.h>
#include <util/cmdline.h>
#include <functional>
#include <util/namespace.h>
#include <util/std_expr.h>
#include <util/symbol_table.h>

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace {

// `write_footer' is protected, which is the one thing a caller outside the
// class needs to close a file it has been writing into. The spec allows
// either a thin subclass that exposes it or the `smt2_dect' driver; this is
// the subclass, and it adds nothing else.
class probe_convt : public smt2_convt
{
public:
    using smt2_convt::smt2_convt;
    void finish() { write_footer(); }
};

struct Shape
{
    std::string name;       // s_extract
    std::string wrong;      // w_extract
};

// Every assignment the transition system states, as (lhs, rhs).
void collect(const exprt &expr, std::vector<equal_exprt> &out)
{
    if(expr.id() == ID_equal && expr.operands().size() == 2)
    {
        const auto &equality = to_equal_expr(expr);
        if(equality.lhs().id() == ID_symbol)
            out.push_back(equality);
    }
    for(const auto &operand : expr.operands())
        collect(operand, out);
}

// The assignment whose left-hand side ends in `.<name>'.
bool find_output(const transition_systemt &system, const std::string &port,
                 equal_exprt &found)
{
    std::vector<equal_exprt> all;
    collect(system.trans_expr.invar(), all);
    collect(system.trans_expr.trans(), all);
    collect(system.trans_expr.init(), all);
    const std::string suffix = "." + port;
    for(const auto &one : all)
    {
        const std::string name =
            id2string(to_symbol_expr(one.lhs()).get_identifier());
        if(name.size() >= suffix.size() &&
           name.compare(name.size() - suffix.size(), suffix.size(), suffix) == 0)
        {
            found = one;
            return true;
        }
    }
    return false;
}

std::string json_escape(const std::string &text)
{
    std::string out;
    for(char c : text)
    {
        if(c == '"' || c == '\\') { out += '\\'; out += c; }
        else if(c == '\n') out += "\\n";
        else out += c;
    }
    return out;
}

}  // namespace

int main(int argc, const char **argv)
{
    cmdlinet cmdline;
    if(cmdline.parse(argc, argv, "(corpus):(out):(cvc5):(shape):"))
    {
        std::cerr << "usage: smt2_probe --corpus FILE --out DIR [--cvc5 PATH]\n";
        return 2;
    }
    if(!cmdline.isset("corpus") || !cmdline.isset("out"))
    {
        std::cerr << "smt2_probe: --corpus and --out are both required\n";
        return 2;
    }
    const std::string corpus = cmdline.get_value("corpus");
    const std::string out = cmdline.get_value("out");
    const std::string cvc5 =
        cmdline.isset("cvc5") ? cmdline.get_value("cvc5") : "cvc5";
    const std::string only =
        cmdline.isset("shape") ? cmdline.get_value("shape") : "";

    // THE OUTPUT DIRECTORY, MADE HERE. Writing into a directory that is not
    // there fails silently on an ofstream, and every shape then comes back
    // `no output' from a solver handed a file that was never written.
    // Through the filesystem library, not a shell: a path with a quote in
    // it would break a shell command, and a command line built from an
    // argument is a way in (review, minor 2).
    {
        std::error_code code;
        std::filesystem::create_directories(out, code);
        if(code && !std::filesystem::is_directory(out))
        {
            std::cerr << "smt2_probe: cannot create " << out << ": "
                      << code.message() << "\n";
            return 2;
        }
    }

    const std::vector<Shape> shapes = {
        {"s_symbol", "w_symbol"},         {"s_const0", "w_const0"},
        {"s_const1", "w_const1"},         {"s_const_wide", "w_const_wide"},
        {"s_extract", "w_extract"},       {"s_concat", "w_concat"},
        {"s_zext", "w_zext"},             {"s_sext", "w_sext"},
        {"s_trunc", "w_trunc"},           {"s_ite1", "w_ite1"},
        {"s_ite_wide", "w_ite_wide"},     {"s_not", "w_not"},
        {"s_eq", "w_eq"},                 {"s_neq", "w_neq"},
        {"s_and", "w_and"},               {"s_or", "w_or"},
        {"s_rst_inv", "w_rst_inv"},
    };

    std::ostringstream report;
    report << "[\n";
    bool first = true;
    int failures = 0;

    for(const auto &shape : shapes)
    {
        if(!only.empty() && only != shape.name)
            continue;

        std::string note, expression, type_id;
        std::string self_verdict = "not-run", wrong_verdict = "not-run";

        try
        {
            veval::frontend::ElaborateOptions options;
            options.files = {corpus};
            options.top = shape.name;
            auto right = veval::frontend::ElaboratedDesign::elaborate(options);

            veval::frontend::ElaborateOptions other = options;
            other.top = shape.wrong;
            auto bad = veval::frontend::ElaboratedDesign::elaborate(other);

            // The port the shape drives. Every module in the corpus names it
            // `y', except the reset one, which keeps the RTL's own name.
            const std::string port =
                shape.name == "s_rst_inv" ? "rst_ni" : "y";

            equal_exprt good_eq{nil_exprt{}, nil_exprt{}};
            equal_exprt bad_eq{nil_exprt{}, nil_exprt{}};
            if(!find_output(right.transitionSystem(), port, good_eq))
                throw std::runtime_error("no assignment to `" + port +
                                         "' in " + shape.name);
            if(!find_output(bad.transitionSystem(), port, bad_eq))
                throw std::runtime_error("no assignment to `" + port +
                                         "' in " + shape.wrong);

            expression = good_eq.rhs().pretty(0, 0);
            type_id = id2string(good_eq.rhs().type().id());

            namespacet ns(right.transitionSystem().symbol_table);

            // -- self: the relation and its own negation. Must be unsat. ---
            {
                std::ofstream file(out + "/" + shape.name + ".self.smt2");
                probe_convt convert(ns, "veval smt2_probe",
                                    "shape " + shape.name + ", self",
                                    "QF_BV", smt2_convt::solvert::CVC5, file);
                convert.set_to(good_eq, true);
                convert.set_to(good_eq, false);
                convert.finish();
            }
            // -- wrong: the relation and the negation of the wrong one. ----
            {
                // The wrong module's right-hand side, rewritten over THIS
                // module's symbols: the two elaborations name the same ports
                // under different module prefixes, so the expression is
                // taken and its symbols renamed by suffix.
                std::ofstream file(out + "/" + shape.name + ".wrong.smt2");
                probe_convt convert(ns, "veval smt2_probe",
                                    "shape " + shape.name + ", wrong variant",
                                    "QF_BV", smt2_convt::solvert::CVC5, file);
                convert.set_to(good_eq, true);
                exprt rewritten = bad_eq;
                std::function<void(exprt &)> rename = [&](exprt &node) {
                    if(node.id() == ID_symbol)
                    {
                        std::string name = id2string(
                            to_symbol_expr(node).get_identifier());
                        const auto dot = name.rfind('.');
                        if(dot != std::string::npos)
                        {
                            const std::string bare = name.substr(dot);
                            std::string prefix = id2string(
                                to_symbol_expr(good_eq.lhs()).get_identifier());
                            prefix = prefix.substr(0, prefix.rfind('.'));
                            to_symbol_expr(node).set_identifier(prefix + bare);
                        }
                    }
                    for(auto &child : node.operands())
                        rename(child);
                };
                rename(rewritten);
                convert.set_to(rewritten, false);
                convert.finish();
            }
        }
        catch(const std::exception &failure)
        {
            note = failure.what();
        }
        catch(...)
        {
            note = "an exception with no message";
        }

        auto ask = [&](const std::string &which) {
            const std::string file = out + "/" + shape.name + "." + which;
            if(!note.empty())
                return std::string("not-run");
            const std::string command = cvc5 + " " + file + ".smt2 > " +
                                        file + ".result 2>&1";
            std::system(command.c_str());
            std::ifstream result(file + ".result");
            std::string word;
            std::getline(result, word);
            while(!word.empty() && (word.back() == '\n' || word.back() == '\r'))
                word.pop_back();
            return word.empty() ? std::string("no output") : word;
        };
        self_verdict = ask("self");
        wrong_verdict = ask("wrong");

        const bool ok = note.empty() && self_verdict == "unsat" &&
                        wrong_verdict == "sat";
        if(!ok)
            failures++;

        if(!first) report << ",\n";
        first = false;
        report << "  {\"shape\": \"" << shape.name << "\", "
               << "\"wrong_module\": \"" << shape.wrong << "\", "
               << "\"type\": \"" << json_escape(type_id) << "\", "
               << "\"expr\": \"" << json_escape(expression) << "\", "
               << "\"self\": \"" << json_escape(self_verdict) << "\", "
               << "\"wrong\": \"" << json_escape(wrong_verdict) << "\", "
               << "\"error\": \"" << json_escape(note) << "\"}";

        std::cout << (ok ? "ok   " : "FAIL ") << shape.name
                  << "  self=" << self_verdict
                  << " wrong=" << wrong_verdict
                  << (note.empty() ? "" : "  " + note) << "\n";
    }
    report << "\n]\n";

    std::ofstream summary(out + "/probe.json");
    summary << report.str();
    std::cout << "\n" << shapes.size() << " shape(s), " << failures
              << " that did not match the written answer\n";
    return failures == 0 ? 0 : 1;
}
