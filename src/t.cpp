#include "frontend/ElaboratedDesign.h"
#include <ebmc/transition_system.h>
#include <iostream>
int main(){
  veval::frontend::ElaborateOptions o; o.files={"/tmp/c.sv"}; o.top="child"; o.verbosity=0;
  auto d=veval::frontend::ElaboratedDesign::elaborate(o);
  std::cout<<"top()="<<d.top()<<"\n";
  for(auto &s : d.transitionSystem().symbol_table.symbols)
    if(id2string(s.first).find("v_o")!=std::string::npos) std::cout<<"  sym="<<s.first<<"\n";
}
