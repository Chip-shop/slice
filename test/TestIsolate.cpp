// Process/receipt regression: pipe capacity, malformed completion and budgets.
#include "evaluate/Isolate.h"
#include "evaluate/IsolateInternal.h"
#include "util/ChildProcess.h"
#include <cerrno>
#include <chrono>
#include <climits>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
using namespace veval::evaluate;
using veval::prove::Verdict;
namespace {
void need(bool ok,const char* message) { if(!ok)throw std::runtime_error(message); }
Work proved(const std::string& detail="normal") {Work w;w.verdict=Verdict::Proved;w.detail=detail;return w;}
void customChildHandler(int) {}
template<typename T> void put(std::string& s,const T& value) {s.append(reinterpret_cast<const char*>(&value),sizeof value);}
std::string frame(std::int32_t verdict=0,std::uint32_t detail=0,std::uint32_t force=0,
                  std::uint32_t dropped=0,double seconds=0,std::int32_t independent=1) {
    std::string s;put(s,verdict);put(s,seconds);put(s,independent);put(s,detail);
    std::uint32_t taint=0;put(s,taint);put(s,force);put(s,dropped);return s;
}
// The test child intentionally bypasses the ordinary writer to emulate corrupt
// or interrupted receipts. The private pipe is the only writable FIFO >=3.
[[noreturn]] void inject(const std::string& bytes,int status=0) {
    int fd=-1;
    for(int i=3;i<128;++i) {struct stat st{};const int flags=fcntl(i,F_GETFL);
        if(flags>=0&&(flags&O_ACCMODE)==O_WRONLY&&fstat(i,&st)==0&&S_ISFIFO(st.st_mode)) {fd=i;break;}}
    if(fd<0)::_exit(90);
    std::size_t pos=0;
    while(pos<bytes.size()) {auto n=write(fd,bytes.data()+pos,bytes.size()-pos);if(n<0&&errno==EINTR)continue;if(n<=0)::_exit(91);pos+=n;}
    close(fd);::_exit(status);
}
void bad(const std::string& payload,int status=0) {
    const auto r=isolate([&]() -> Work {inject(payload,status);},1);
    need(r.verdict==Verdict::Error&&!r.timedOut,"corrupt/abnormal receipt preserved verdict");
    need(r.assumptionsInForce.empty()&&r.assumptionsDropped.empty(),"partial receipt assumptions escaped");
}
}
int main() {
    // A harness timeout makes a regression of the old timeout=0 deadlock fail
    // quickly; isolate itself must retain its documented unlimited setting.
    alarm(15);
    try {
        need(veval::evaluate::detail::deadlineReached(1.0,1.0) &&
             !veval::evaluate::detail::deadlineReached(0.999999,1.0),
             "isolate deadline equality must expire (end-exclusive policy)");
        auto r=isolate([](){return proved();},1);
        need(r.verdict==Verdict::Proved&&r.detail=="normal"&&!r.timedOut,"normal answer lost");
        r=isolate([](){
            for(int fd=3;fd<128;++fd) {
                struct stat st{};
                if(fstat(fd,&st)==0&&S_ISFIFO(st.st_mode)) {
                    const int flags=fcntl(fd,F_GETFL);
                    if(flags>=0&&(flags&O_ACCMODE)==O_WRONLY) {
                        const int descriptorFlags=fcntl(fd,F_GETFD);
                        need(descriptorFlags>=0&&(descriptorFlags&FD_CLOEXEC),
                             "isolate result pipe is not close-on-exec");
                        return proved("close-on-exec");
                    }
                }
            }
            throw std::runtime_error("isolate result pipe not found");
        },1);
        need(r.verdict==Verdict::Proved&&r.detail=="close-on-exec",
             "isolate answer pipe leaked across exec");
        std::cout.flush();
        const int savedStdout=fcntl(STDOUT_FILENO,F_DUPFD_CLOEXEC,128);
        need(savedStdout>=0,"save stdout for closed-descriptor test");
        need(close(STDOUT_FILENO)==0,"close stdout for isolate test");
        r=isolate([](){return proved("closed-stdout");},1);
        need(dup2(savedStdout,STDOUT_FILENO)==STDOUT_FILENO,"restore stdout after isolate");
        close(savedStdout);
        need(r.verdict==Verdict::Proved&&r.detail=="closed-stdout",
             "isolate failed when parent stdout was closed");
        struct sigaction originalSigchld{};
        need(sigaction(SIGCHLD,nullptr,&originalSigchld)==0,"query SIGCHLD");
        struct sigaction ignored{};ignored.sa_handler=SIG_IGN;sigemptyset(&ignored.sa_mask);
        need(sigaction(SIGCHLD,&ignored,nullptr)==0,"install ignored SIGCHLD");
        r=isolate([](){return proved();},1);
        struct sigaction afterIgnored{};
        need(sigaction(SIGCHLD,nullptr,&afterIgnored)==0,"query normalized SIGCHLD");
        need(r.verdict==Verdict::Proved&&afterIgnored.sa_handler==SIG_DFL,
             "ignored SIGCHLD was not normalized before fork");
        need(sigaction(SIGCHLD,&originalSigchld,nullptr)==0,"restore SIGCHLD");
        struct sigaction custom{};custom.sa_handler=customChildHandler;sigemptyset(&custom.sa_mask);
        need(sigaction(SIGCHLD,&custom,nullptr)==0,"install custom SIGCHLD");
        r=isolate([](){return proved();},1);
        need(r.verdict==Verdict::Error&&r.detail.find("custom SIGCHLD handler")!=std::string::npos,
             "custom child-reaping policy was not rejected before fork");
        need(sigaction(SIGCHLD,&originalSigchld,nullptr)==0,"restore custom SIGCHLD");
        Work large=proved(std::string(2*1024*1024,'D'));
        large.completionTaint=std::string(1024*1024,'T');large.completionIndependent=false;
        large.elaborationSeconds=.125;
        for(unsigned i=0;i<256;++i) {
            large.assumptionsInForce.push_back(std::to_string(i)+std::string(4096,'F'));
            large.assumptionsDropped.push_back(std::to_string(i)+std::string(4096,'X'));
        }
        r=isolate([&](){usleep(20000);return large;},0);
        need(r.verdict==Verdict::Proved&&!r.timedOut,"large unlimited receipt deadlocked or failed");
        need(r.detail==large.detail&&r.completionTaint==large.completionTaint&&
             r.assumptionsInForce==large.assumptionsInForce&&r.assumptionsDropped==large.assumptionsDropped&&
             !r.completionIndependent&&r.elaborationSeconds==.125,"large receipt fields corrupted");
        r=isolate([&](){return large;},1);
        need(r.verdict==Verdict::Proved&&r.assumptionsDropped==large.assumptionsDropped,"large finite receipt failed");
        r=isolate([](){usleep(150000);return proved();},.03);
        need(r.verdict==Verdict::Timeout&&r.timedOut&&r.seconds<1,"deadline/cleanup failed");
        r=isolate([]()->Work{throw std::runtime_error("worker exception");},1);
        need(r.verdict==Verdict::Error&&!r.timedOut,"exception became a proof");
        r=isolate([]()->Work{raise(SIGKILL);return proved();},1);
        need(r.verdict==Verdict::Error&&r.detail.find("signal")!=std::string::npos,"signal became a proof");
        bad(frame(0,100)+"short"); // truncated detail
        bad(frame(0,0,1)); // truncated force list
        bad(frame(0,0,0,1)); // truncated dropped list
        auto truncatedName=frame(0,0,1);std::uint32_t length=32;put(truncatedName,length);truncatedName+="short";bad(truncatedName);
        bad(frame()+"trailing");bad(frame(42));bad(frame(0,0,0,0,-1));
        bad(frame(0,0,0,0,std::numeric_limits<double>::quiet_NaN()));bad(frame(0,0,0,0,0,2));
        bad(frame(),3); // complete proved bytes cannot override child failure
        bad("partial header");
        r=isolate([](){
            rlimit cap{};need(getrlimit(RLIMIT_AS,&cap)==0&&cap.rlim_cur==96u*1024u*1024u&&cap.rlim_max==cap.rlim_cur,"RLIMIT_AS not applied");
            void* p=mmap(nullptr,128u*1024u*1024u,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
            const bool refused=p==MAP_FAILED&&errno==ENOMEM;if(p!=MAP_FAILED)munmap(p,128u*1024u*1024u);
            need(refused,"allocation escaped RLIMIT_AS");return proved("address space limit applied");
        },1,96u*1024u);
        need(r.verdict==Verdict::Proved&&r.detail=="address space limit applied","memory cap regression");
        r=isolate([](){return proved("must not run");},1,LONG_MAX);
        need(r.verdict==Verdict::Error&&r.detail.find("RLIMIT_AS")!=std::string::npos,"invalid memory cap ignored");
        r=isolate([](){return proved();},-1);
        need(r.verdict==Verdict::Error&&!r.timedOut&&
             r.detail.find("finite and nonnegative")!=std::string::npos,
             "negative isolate timeout was treated as unlimited");
        r=isolate([](){return proved();},std::numeric_limits<double>::infinity());
        need(r.verdict==Verdict::Error&&!r.timedOut&&
             r.detail.find("finite and nonnegative")!=std::string::npos,
             "infinite isolate timeout was accepted");
        r=isolate([](){auto w=proved();w.detail.assign(64u*1024u*1024u,'L');return w;},2);
        need(r.verdict==Verdict::Error&&r.detail=="isolate answer exceeds 64 MiB transport limit",
             "oversized receipt was truncated or retained a proof");
        const auto group=getpgrp();
        r=isolate([&](){need(getpgrp()==group,"child escaped outer process group");return proved();},1);
        need(r.verdict==Verdict::Proved,"isolate changed process group");
        int status;need(waitpid(-1,&status,WNOHANG)==-1&&errno==ECHILD,"isolate failed to reap direct child");
        alarm(0);std::cout<<"isolate concurrent receipt drain, strict completion, deadline and RLIMIT_AS: PASS\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
