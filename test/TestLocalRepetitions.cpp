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
#include <filesystem>
#include <fstream>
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
  namespace fs=std::filesystem;
  fs::create_directories(argv[1]); const auto file=fs::path(argv[1])/"repeats.sv";
  std::ofstream sv(file); sv<<"module repeats(input clk,rst,req,b,accept,input [3:0] data,result);\n";
  std::vector<std::string> pairs;
  auto prop=[&](const std::string& label,const std::string& body,bool init=false,bool abort=false){
    sv<<"property "<<label<<"; bit [3:0] v"<<(init?"=data":"")<<"; "<<body<<"; endproperty\n"
      <<label<<"_p: assert property (@(posedge clk) "<<(abort?"disable iff(rst) ":"")<<label<<");\n";
  };
  auto pair=[&](const std::string& name,const std::string& a,const std::string& b,bool init=false){
    pairs.push_back(name);prop(name+"_repeat",a,init);prop(name+"_manual",b,init);
  };
  for(auto bounds:std::vector<std::pair<int,int>>{{0,0},{0,1},{0,3},{1,1},{1,3},{2,3},{0,-1},{2,-1}}){
    auto [lo,hi]=bounds;auto n="r"+std::to_string(lo)+"_"+(hi<0?"inf":std::to_string(hi));
    std::string manual;
    for(int k=lo;k<=(hi<0?6:hi);++k){
      std::string term="(req,v=data)";for(int i=0;i<k;++i)term+=" ##1 (b && data==v)";
      term+=" ##1 accept";manual+=(manual.empty()?"":" or ")+std::string("(")+term+")";
    }
    pair(n,"(req,v=data) ##1 (b && data==v)[*"+std::to_string(lo)+":"+(hi<0?"$":std::to_string(hi))+"] ##1 accept |-> result==v",
         "("+manual+") |-> result==v");
  }
  pair("zero_delay","(req,v=data) ##0 b[*0:1] ##1 accept |-> result==v",
       "(req && b,v=data) ##1 accept |-> result==v");
  pair("end_empty","(req,v=data) ##1 b[*0] |-> result==v","(req,v=data) |-> result==v");
  pair("start_empty","b[*0:2] ##1 accept |-> result==v",
       "(accept or (b ##1 accept) or (b ##1 b ##1 accept)) |-> result==v",true);
  pair("both_empty","b[*0:1] ##1 b[*0:1] ##1 accept |-> result==v",
       "(accept or (b ##1 accept) or (b ##1 b ##1 accept)) |-> result==v",true);
  pair("empty_nonoverlap","b[*0] |=> result==v","1 |-> result==v",true);
  pair("empty_overlap","b[*0] |-> result==v","0 |-> result==v",true);
  prop("bad_sequence","(req,v=data) ##1 (b ##1 accept)[*1:2] |-> result==v");
  prop("bad_assignment","(req,v=data) ##1 ((b,v=data) ##0 1)[*1:2] |-> result==v");
  prop("bad_consequent","(req,v=data) |=> (result==v)[*1:2]");
  sv<<"endmodule\n";sv.close();
  veval::frontend::ElaborateOptions opts;opts.files={file.string()};opts.top="repeats";opts.verbosity=0;
  auto design=veval::frontend::ElaboratedDesign::elaborate(opts);
  auto set=veval::sva::monitors(design.transitionSystem(),design.messageHandler());
  std::map<std::string,Monitor> monitors;
  for(auto& m:set.monitors)monitors.emplace(m.property.substr(8),m);
  for(auto& r:set.unsupported)std::cout<<r.property<<": "<<r.reason<<'\n';
  for(auto& name:pairs)for(auto suffix:{"_repeat_p","_manual_p"})check(monitors.count(name+suffix),"missing "+name+suffix);
  for(auto name:{"bad_sequence_p","bad_assignment_p","bad_consequent_p"})check(!monitors.count(name),std::string("accepted ")+name);
  std::mt19937 rng(91108);
  for(unsigned test=0;test<128;++test){
    Trace trace;
    for(unsigned t=0;t<6;++t){
      Sample s{{"req",unsigned(rng()%2)},{"b",unsigned(rng()%2)},{"accept",unsigned(rng()%2)},
        {"data",unsigned(rng()%4)},{"result",unsigned(rng()%4)},{"rst",0}};
      if(test<64){s["b"]=(test>>t)&1;s["data"]=1;s["result"]=test%2;s["req"]=1;s["accept"]=1;}
      trace.push_back(s);
      for(auto& name:pairs){
        auto a=violates(monitors.at(name+"_repeat_p"),trace,design.messageHandler());
        auto b=violates(monitors.at(name+"_manual_p"),trace,design.messageHandler());
        check(a==b,name+" differs at trace="+std::to_string(test)+" prefix="+std::to_string(t+1));
      }
    }
  }
  std::cout<<checks<<" repetition differential checks passed (all trace prefixes)\n";return 0;
 }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
