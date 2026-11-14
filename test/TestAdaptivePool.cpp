#include "../tools/evaluation/AdjustConcurrency.h"
#include <iostream>
#include <stdexcept>
using namespace adaptive_pool;
void check(bool condition, const char *message) {
  if(!condition) throw std::runtime_error(message);
}
int main() {
  State s; s.available=220*GiB; s.active=6; s.current=6; s.initial=6;
  s.used=22*GiB; s.committed=40*GiB; s.next=7*GiB; s.cpu=6; s.hostCpu=8; s.nextKnown=true;
  check(decide(s).workers==7,"light measured jobs should ramp up one slot");
  s.current=20; check(decide(s).workers<=15,"CPU reserve must limit idle slots too");
  s.current=6; s.nextKnown=false;
  check(decide(s).workers==6,"unknown target must retain warm-up cap");
  s.nextKnown=true; s.committed=180*GiB; s.next=30*GiB;
  check(decide(s).workers==6,"reserve future memory growth despite low current RSS");
  s.committed=210*GiB; check(decide(s).workers<6,"overcommitted memory drains admissions");
  s.committed=40*GiB; s.available=40*GiB;
  check(decide(s).workers<6,"host reserve includes unmaterialized job growth");
  s.available=220*GiB; s.hostCpu=30; s.cpu=6;
  check(decide(s).workers==6,"other users' CPU load must stop growth");
  s.hostCpu=8; s.cpu=26; check(decide(s).workers<6,"busy CPU must drain admissions");
  s.cpu=6; s.startupCpu=18; check(decide(s).workers==6,"startup reservations prevent a burst");
  s.exclusive=true; check(decide(s).workers==1,"pool OOM retries remain exclusive");
  s.exclusive=false; s.pending=false; check(decide(s).workers==6,"no cross-priority speculation");
  s.pending=true; s.active=0; s.current=1; s.startupCpu=0; s.cpu=0; s.hostCpu=0;
  check(decide(s).workers==2,"empty pool ramps gradually");
  std::cout << "PASS: adaptive admission, memory growth, CPU sharing, warm-up and exclusive retries\n";
}
