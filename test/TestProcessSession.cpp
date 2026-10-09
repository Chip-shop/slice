// Real process-tree regression: SBY-style setpgrp leaves PGID ownership while
// retaining SID. A session cleanup must reach those groups and spare outsiders.
#include "util/ProcessSession.h"
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <sys/prctl.h>
#include <sys/wait.h>
using namespace veval::util;
namespace {
void need(bool ok,const std::string& why) {if(!ok)throw std::runtime_error(why);}
struct Record {int role;pid_t pid,sid,group;};
void record(int fd,int role) {Record r{role,getpid(),getsid(0),getpgrp()};if(write(fd,&r,sizeof r)!=sizeof r)::_exit(80);}
[[noreturn]] void sleeper(int fd,int role) {
    if(setpgid(0,0)!=0)::_exit(81);
    if(prctl(PR_SET_NAME,"member ) weird",0,0,0)!=0)::_exit(86);
    signal(SIGTERM,SIG_IGN);
    record(fd,role);
    if(role==1) {const auto pid=fork();if(pid<0)::_exit(82);if(pid==0)sleeper(fd,2);}
    close(fd);while(true)pause();
}
void reap(pid_t pid) {int status;while(waitpid(pid,&status,0)<0&&errno==EINTR){};}
}
int main() {
    pid_t leader=-1,outside=-1;
    int descriptors[2]{-1,-1};
    // The test adopts descendants solely so its own zombie accounting/reaping
    // is deterministic; production ownership remains with the caller/session.
    try {
        alarm(10);
        need(prctl(PR_SET_CHILD_SUBREAPER,1)==0,"test subreaper failed");
        need(pipe(descriptors)==0,"test pipe failed");
        outside=fork();need(outside>=0,"outside fork failed");
        if(outside==0) {close(descriptors[0]);if(setsid()<0)::_exit(83);record(descriptors[1],3);close(descriptors[1]);while(true)pause();}
        leader=fork();need(leader>=0,"leader fork failed");
        if(leader==0) {
            close(descriptors[0]);if(setsid()<0)::_exit(84);record(descriptors[1],0);
            const auto child=fork();if(child<0)::_exit(85);if(child==0)sleeper(descriptors[1],1);
            close(descriptors[1]);::_exit(0);
        }
        close(descriptors[1]);descriptors[1]=-1;
        Record records[4]{};
        for(unsigned i=0;i<4;++i) {
            Record r{};std::size_t offset=0;
            while(offset<sizeof r) {auto size=read(descriptors[0],reinterpret_cast<char*>(&r)+offset,sizeof r-offset);if(size<0&&errno==EINTR)continue;need(size>0,"missing test process record");offset+=size;}
            need(r.role>=0&&r.role<4,"bad test role");records[r.role]=r;
        }
        close(descriptors[0]);descriptors[0]=-1;
        need(records[0].pid==leader&&records[0].sid==leader,"setsid ownership mismatch");
        need(records[1].sid==leader&&records[2].sid==leader&&
             records[1].group==records[1].pid&&records[2].group==records[2].pid&&
             records[1].group!=leader&&records[2].group!=leader,"grandchild did not change groups within owned session");
        need(records[3].pid==outside&&records[3].sid==outside&&outside!=leader,"outside session mismatch");
        siginfo_t status{};need(waitid(P_PID,leader,&status,WEXITED|WNOWAIT)==0&&status.si_pid==leader&&status.si_status==0,"leader was not retained with WNOWAIT");
        std::string error;std::size_t active=0;
        need(inspectSession(leader,active,error)&&active==2,"non-zombie inventory differs: "+error);
        need(signalSession(leader,SIGTERM,error),"session TERM sweep failed: "+error);
        usleep(20000);
        need(inspectSession(leader,active,error)&&active==2,"TERM-ignore control failed: "+error);
        need(signalSession(leader,SIGKILL,error),"session KILL sweep failed: "+error);
        const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(2);
        while(true) {
            need(inspectSession(leader,active,error),"cleanup scan failed: "+error);
            if(!active)break;
            need(std::chrono::steady_clock::now()<deadline,"session still contains non-zombie survivors");
            need(signalSession(leader,SIGKILL,error),"repeated KILL sweep failed: "+error);usleep(1000);
        }
        need(kill(outside,0)==0,"outside session was signalled");
        need(inspectSession(outside,active,error)&&active==1,"outside active inventory lost");
        need(!signalSession(-1,SIGKILL,error)&&!error.empty(),"invalid SID accepted");
        need(!signalSession(leader,NSIG,error)&&!error.empty(),"invalid signal accepted");
        reap(leader);leader=-1;
        // Original identity is gone: the helper must refuse, never signal an
        // unrelated PGID or infer ownership from a surviving numeric value.
        const auto oldSid=records[0].pid;
        need(!inspectSession(oldSid,active,error)&&!error.empty(),"reaped owner identity accepted");
        kill(outside,SIGKILL);reap(outside);outside=-1;
        reap(records[1].pid);reap(records[2].pid);
        int result;need(waitpid(-1,&result,WNOHANG)==-1&&errno==ECHILD,"test leaked owned children");
        alarm(0);std::cout<<"owned SID cleanup across child/grandchild PGIDs, retained leader and outside isolation: PASS\n";return 0;
    } catch(const std::exception& e) {
        if(descriptors[0]>=0)close(descriptors[0]);
        if(descriptors[1]>=0)close(descriptors[1]);
        if(leader>0) {std::string error;signalSession(leader,SIGKILL,error);reap(leader);}
        if(outside>0){kill(outside,SIGKILL);reap(outside);}
        std::cerr<<e.what()<<'\n';return 1;
    }
}
