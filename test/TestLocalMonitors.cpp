#include "frontend/sva/PropertyMonitor.h"
#include "frontend/sva/LocalVariableMonitor.h"
#include "frontend/rtl/ElaboratedDesign.h"
#include <ebmc/transition_system.h>
#include <trans-word-level/next_symbol.h>
#include <solvers/flattening/bv_pointers.h>
#include <solvers/sat/satcheck.h>
#include <util/arith_tools.h>
#include <util/namespace.h>
#include <util/replace_expr.h>
#include <iostream>
#include <random>
#include <stdexcept>

using veval::sva::Monitor;
using Sample=std::map<std::string,unsigned>;
using Trace=std::vector<Sample>;
static unsigned checks=0;
static void check(bool pass,const std::string& why) {
    if (!pass) throw std::runtime_error(why); ++checks;
}
static bool violates(const Monitor& m,const Trace& trace,message_handlert& messages) {
    symbol_tablet symbols; namespacet ns{symbols}; satcheckt sat{messages};
    bv_pointerst solver{ns,sat,messages};
    const auto atoms=m.atomSymbols();
    auto frame=[&](exprt e,unsigned tick) {
        replace_mapt map{{m.stateSymbol,symbol_exprt{"state"+std::to_string(tick),m.stateSymbol.type()}},
            {next_symbol_exprt{m.stateSymbol.identifier(),m.stateSymbol.type()},
             symbol_exprt{"state"+std::to_string(tick+1),m.stateSymbol.type()}}};
        for (const auto& atom:atoms) {
            auto name=id2string(atom.identifier()); name=name.substr(name.find_last_of('.')+1);
            map.emplace(atom,from_integer(trace.at(tick).at(name),atom.type()));
        }
        replace_expr(map,e); return e;
    };
    solver.set_to_true(frame(m.init,0)); std::vector<exprt> failures;
    for (unsigned t=0;t<trace.size();++t) {
        solver.set_to_true(frame(m.trans,t)); failures.push_back(frame(m.errorSignal,t));
    }
    solver.set_to_true(disjunction(failures)); auto status=solver();
    check(status!=decision_proceduret::resultt::D_ERROR,"SAT query failed");
    return status==decision_proceduret::resultt::D_SATISFIABLE;
}
int main(int argc,char** argv) {
  try {
    veval::frontend::ElaborateOptions opts;
    opts.files={std::string(argv[1])+"/locals.sv"}; opts.top="locals"; opts.verbosity=0;
    auto design=veval::frontend::ElaboratedDesign::elaborate(opts);
    auto set=veval::sva::monitors(design.transitionSystem(),design.messageHandler());
    std::map<std::string,Monitor> monitors;
    for (const auto& m:set.monitors) monitors.emplace(m.property.substr(7),m);
    bool refusedAssumption = false;
    for (const auto& r:set.unsupported) {
        std::cout<<r.property<<": "<<r.reason<<'\n';
        if (r.property == "locals.assumed") {
            check(r.isAssumption && !r.isResetContract,
                  "local-variable refusal retains the source assumption role");
            refusedAssumption = true;
        } else {
            check(!r.isAssumption && !r.isResetContract,
                  "unsupported assertions retain their source role");
        }
    }
    check(refusedAssumption, "the local-variable assumption must be explicitly refused");
    for (const auto& name:{"fixed_p","past_p","ranged_p","branches_p","held_p","assembled_p","sequence_p","initialized_p"})
        check(monitors.count(name),std::string("missing ")+name);
    check(!monitors.count("alternative_p")&&!monitors.count("assumed")&&
          !monitors.count("unassigned_p")&&!monitors.count("two_p"),"unsupported semantic shape accepted");
    std::mt19937 rng(771107);
    for (unsigned test=0;test<640;++test) {
        Trace trace;
        for (unsigned t=0;t<5;++t) {
            Sample s;
            for (auto key:{"req","accept","a","b","stop"}) s[key]=rng()%2;
            s["rst"]=test<512?0:rng()%2;
            s["data"]=test<512?((test>>(t%3))&1):rng()%16;
            s["result"]=test<512?((test>>(3+t%3))&1):rng()%16;
            if(test<512) s["req"]=(test>>(6+t%3))&1;
            trace.push_back(s);
        }
        std::map<std::string,bool> expected;
        for(unsigned i=0;i<trace.size();++i) {
            if (!trace[i]["req"]) continue;
            auto captured=trace[i]["data"];
            if (i+1<trace.size()&&!trace[i]["rst"]&&!trace[i+1]["rst"])
                expected["fixed_p"] |= trace[i+1]["result"]!=captured;
            for(unsigned j=i+1;j+1<trace.size();++j)
                if(trace[j]["accept"])
                    expected["ranged_p"] |= trace[j+1]["result"]!=((captured+trace[j]["data"])&15);
            if (i+2<trace.size()) {
                if(trace[i+1]["accept"]&&trace[i+1]["result"]==captured)
                    expected["sequence_p"] |= !trace[i+2]["a"];
                if(trace[i+1]["a"]) expected["branches_p"] |= trace[i+2]["result"]!=((captured+1)&15);
                if(trace[i+1]["b"]) expected["branches_p"] |= trace[i+2]["result"]!=((captured+2)&15);
            }
            if(!trace[i]["rst"]) for(unsigned j=i+1;j<trace.size();++j) {
                if(trace[j]["rst"]||trace[j]["stop"]) break;
                expected["held_p"] |= trace[j]["result"]!=captured;
            }
            if(i+3<trace.size()) {
                bool abort=false; for(unsigned j=i;j<=i+3;++j) abort|=trace[j]["rst"];
                if(!abort) expected["assembled_p"] |= trace[i+3]["result"]!=
                    ((trace[i+1]["data"]&3)|((trace[i+2]["data"]&3)<<2));
            }
        }
        expected["initialized_p"]=expected["fixed_p"];
        for(auto name:{"fixed_p","ranged_p","branches_p","held_p","assembled_p","sequence_p","initialized_p"})
            check(violates(monitors.at(name),trace,design.messageHandler())==expected[name],
                  std::string(name)+" disagrees with launch/match oracle, trace "+std::to_string(test));
    }
    // The fixed-delay $past version is also compared using the real native
    // SBY path in sva_language_check.py; this oracle never reads monitor PC.
    std::cout<<checks<<" local monitor semantic checks passed\n"; return 0;
  } catch(const std::exception& e) { std::cerr<<e.what()<<'\n'; return 1; }
}
