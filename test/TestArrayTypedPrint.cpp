// Typed source/product roundtrip for the sourced PLENA array observation corpus.
#include "frontend/rtl/ElaboratedDesign.h"
#include "util/verilog/ExpressionPrinter.h"
#include <ebmc/ebmc_properties.h>
#include <temporal-logic/normalize_property.h>
#include <ebmc/transition_system.h>
#include <util/namespace.h>
#include <util/simplify_expr.h>
#include <util/std_expr.h>
#include <map>
#include <iostream>
using namespace veval;
static void need(bool ok,const std::string& s) {if(!ok)throw std::runtime_error(s);}
static std::map<std::string,exprt> props(frontend::ElaboratedDesign& d) {
    std::map<std::string,exprt> out;
    auto all=ebmc_propertiest::from_transition_system(d.transitionSystem(),d.messageHandler());
    for(const auto& p:all.properties) {const auto n=id2string(p.identifier);out[n.substr(n.rfind('.')+1)]=p.original_expr;}
    return out;
}
static void rename(exprt& e,const std::string& from,const std::string& to) {
    if(e.id()==ID_symbol) {
        auto name=id2string(to_symbol_expr(e).get_identifier());
        if(name.compare(0,from.size(),from)==0) to_symbol_expr(e).set_identifier(to+name.substr(from.size()));
    }
    for(auto& op:e.operands())rename(op,from,to);
}
static void collect(const exprt& e,std::vector<frontend::StaticArrayElement>& found) {
    if(auto a=frontend::staticArrayElement(e))found.push_back(*a);
    for(const auto& op:e.operands())collect(op,found);
}
int main(int argc,char** argv) {
    try {
        need(argc==3,"usage: test_array_typed_print CORPUS PRODUCTS");
        std::string corpus=argv[1], products=argv[2], design=corpus+"/array-design.sv";
        frontend::ElaborateOptions cfg;cfg.files={design,corpus+"/array-spec.sv"};cfg.top="array_spec";
        auto source=frontend::ElaboratedDesign::elaborate(cfg);auto original=props(source);
        namespacet ns(source.transitionSystem().symbol_table);
        size_t checks=0;
        for(const auto& branch:std::map<std::string,std::string>{{"d","array_desc"},{"a","array_asc"},{"dn","array_desc_offset"},{"an","array_asc_offset"}}) {
            cfg.files={design,products+"/"+branch.second+"_spec.sv"};cfg.top=branch.second+"_spec";
            auto generated=frontend::ElaboratedDesign::elaborate(cfg);auto actual=props(generated);
            for(const auto& [label,rightOriginal]:actual) {
                if(label=="p_dynamic" || label.rfind("sigma_tie_", 0) == 0)continue;
                const auto& left=original.at(label);auto right=rightOriginal;
                rename(right,"Verilog::$root."+cfg.top+".u_dut.","Verilog::$root.array_spec."+branch.first+".");
                std::vector<frontend::StaticArrayElement> l,r;collect(left,l);collect(right,r);
                need(l.size()==1 && r.size()==1,"static element missing from typed roundtrip: "+label);
                need(l[0].declaredIndex==r[0].declaredIndex && l[0].internalIndex==r[0].internalIndex,"typed element index reversal");
                auto ln=simplify_expr(normalize_property(left),ns),rn=simplify_expr(normalize_property(right),ns);
                need(ln==rn,"typed source/product property differs: "+label);
                ++checks;
            }
        }
        std::vector<frontend::StaticArrayElement> dynamic;collect(original.at("p_dynamic"),dynamic);
        need(dynamic.empty(),"dynamic array selector accepted as static");
        need(checks==9,"not all range/sentinel roundtrips covered");
        std::cout<<"array typed source/product roundtrip: "<<checks<<" static checks and dynamic refusal PASS\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
