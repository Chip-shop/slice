// Machine-level admission control. No Job, Result or solver configuration edits.
#include "AdjustConcurrency.h"
#include <sqlite3.h>
#include <csignal>
#include <chrono>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <stdexcept>
#include <thread>
#include <vector>
#include <unistd.h>

namespace fs = std::filesystem;
using namespace adaptive_pool;
namespace {
volatile std::sig_atomic_t stopped = 0;
void stop(int) { stopped = 1; }
struct DB {
  sqlite3 *db = nullptr;
  explicit DB(const fs::path &p) {
    if(sqlite3_open_v2(p.c_str(), &db, SQLITE_OPEN_READWRITE, nullptr) != SQLITE_OK)
      throw std::runtime_error("cannot open matrix database");
    sqlite3_busy_timeout(db, 10000);
  }
  ~DB() { sqlite3_close(db); }
  using Rows = std::vector<std::vector<std::string>>;
  Rows query(const std::string &sql) {
    Rows rows;
    char *error = nullptr;
    int rc = sqlite3_exec(db, sql.c_str(), [](void *out, int n, char **v, char **) {
      std::vector<std::string> row;
      for(int i=0; i<n; ++i) row.emplace_back(v[i] ? v[i] : "");
      static_cast<Rows *>(out)->push_back(std::move(row));
      return 0;
    }, &rows, &error);
    if(rc != SQLITE_OK) {
      std::string message = error ? error : "database error";
      sqlite3_free(error);
      throw std::runtime_error(message);
    }
    return rows;
  }
  std::string scalar(const std::string &sql) {
    auto rows = query(sql);
    return rows.empty() || rows[0].empty() ? "" : rows[0][0];
  }
};
std::string quote(const std::string &s) {
  std::string r = "'";
  for(char c : s) { r += c; if(c=='\'') r += c; }
  return r + "'";
}
std::string contents(const fs::path &p) {
  std::ifstream in(p);
  if(!in) throw std::runtime_error("cannot read " + p.string());
  std::ostringstream out; out << in.rdbuf(); return out.str();
}
double number(const fs::path &p) { return std::stod(contents(p)); }
double named(const fs::path &p, const std::string &name) {
  std::istringstream in(contents(p)); std::string key, tail; double value;
  while(in >> key >> value) { std::getline(in, tail); if(key==name) return value; }
  throw std::runtime_error("missing " + name + " in " + p.string());
}
double busyTicks() {
  std::istringstream in(contents("/proc/stat")); std::string cpu; in >> cpu;
  double user, nice, system, idle, wait, irq, soft, steal;
  if(!(in >> user >> nice >> system >> idle >> wait >> irq >> soft >> steal))
    throw std::runtime_error("cannot read CPU counters");
  return user + nice + system + irq + soft + steal;
}
std::string processIdentity(pid_t pid) {
  std::ifstream in("/proc/" + std::to_string(pid) + "/stat"); std::string line;
  if(!std::getline(in, line)) return {};
  auto pos = line.rfind(')'); if(pos==std::string::npos) return {};
  std::istringstream fields(line.substr(pos+2)); std::string value;
  for(int f=3; f<=22; ++f) {
    if(!(fields >> value) || (f==3 && (value=="Z" || value=="X"))) return {};
  }
  return value;
}
int physicalCpus() {
  std::map<std::string, bool> cores;
  for(const auto &dir : fs::directory_iterator("/sys/devices/system/cpu")) {
    auto topology = dir.path()/"topology";
    if(!fs::exists(topology/"core_id")) continue;
    auto online = dir.path()/"online";
    if(fs::exists(online) && number(online)==0) continue;
    cores[contents(topology/"physical_package_id") + ":" + contents(topology/"core_id")] = true;
  }
  if(cores.empty()) throw std::runtime_error("cannot discover physical CPU count");
  return cores.size();
}
struct History { double peak = 0; int samples = 0; };
struct Active { std::string key, instance; double current=0, peak=0; };
}

int main(int argc, char **argv) {
  fs::path study; std::string entry;
  pid_t parent = 0; int initial = 4, maximum = 24, interval = 5;
  double targetCpus = 24; bool primary = false;
  try {
    for(int i=1; i<argc; ++i) {
      std::string arg = argv[i];
      if(arg=="--main-only") { primary=true; continue; }
      if(i+1==argc) throw std::runtime_error("missing option value");
      std::string value = argv[++i];
      if(arg=="--study") study=value;
      else if(arg=="--entry") entry=value;
      else if(arg=="--parent") parent=std::stoi(value);
      else if(arg=="--initial") initial=std::stoi(value);
      else if(arg=="--maximum") maximum=std::stoi(value);
      else if(arg=="--cpu-target") targetCpus=std::stod(value);
      else if(arg=="--interval") interval=std::stoi(value);
      else throw std::runtime_error("unknown option " + arg);
    }
    if(study.empty() || parent<=0 || initial<1 || maximum<initial || maximum>64 ||
       interval<1 || interval>60 || !std::isfinite(targetCpus) || targetCpus<1 || targetCpus>64)
      throw std::runtime_error("invalid adaptive pool settings");
    const auto identity = processIdentity(parent);
    if(identity.empty()) return 0;
    std::signal(SIGTERM, stop); std::signal(SIGINT, stop);
    DB db(study/"results.sqlite");
    db.query("CREATE TABLE IF NOT EXISTS adaptive_samples(at TEXT,entry TEXT,active INTEGER,"
             "workers INTEGER,pool_gib REAL,reserved_gib REAL,next_gib REAL,cpu REAL,"
             "host_cpu REAL,available_gib REAL,reason TEXT)");
    db.query("INSERT OR REPLACE INTO metadata VALUES ('adaptive_policy','peak-reservation-v1'),"
             "('adaptive_max_workers'," + quote(std::to_string(maximum)) + "),"
             "('adaptive_cpu_target'," + quote(std::to_string(targetCpus)) + ")");
    std::string filter;
    if(!entry.empty()) filter += " AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id="+quote(entry)+")";
    if(primary) filter += " AND job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))";
    std::map<std::string,History> history;
    std::map<std::string,std::chrono::steady_clock::time_point> firstSeen;
    long long lastRow = 0;
    const int cores=physicalCpus();
    auto before=std::chrono::steady_clock::now();
    double oldBusy=busyTicks(), oldCpu=0; bool sampled=false;
    std::string oldGroup; int failures=0;
    while(!stopped && processIdentity(parent)==identity) {
      try {
        // Incremental ingestion: do not scan every old attempt on each tick.
        for(const auto &r : db.query("SELECT r.rowid,j.instance,r.peak_tree_bytes FROM job_resources r "
             "JOIN jobs j USING(case_id) WHERE r.rowid>"+std::to_string(lastRow)+" ORDER BY r.rowid")) {
          lastRow=std::stoll(r[0]); auto &h=history[r[1]];
          if(!r[2].empty()) { h.peak=std::max(h.peak,std::stod(r[2])); ++h.samples; }
        }
        std::string groupText=contents(study/"cgroup.txt");
        while(!groupText.empty() && std::isspace(groupText.back())) groupText.pop_back();
        fs::path group=groupText;
        auto now=std::chrono::steady_clock::now();
        double seconds=std::chrono::duration<double>(now-before).count();
        double cpu=named(group/"cpu.stat","usage_usec"), busy=busyTicks();
        if(!sampled || groupText!=oldGroup || cpu<oldCpu) {
          before=now; oldCpu=cpu; oldBusy=busy; oldGroup=groupText; sampled=true;
        } else {
          State s; s.initial=initial; s.maximum=maximum; s.physicalCpus=cores; s.targetCpus=targetCpus;
          s.cpu=(cpu-oldCpu)/1e6/seconds;
          s.hostCpu=std::max(0.0,(busy-oldBusy)/sysconf(_SC_CLK_TCK)/seconds);
          before=now; oldCpu=cpu; oldBusy=busy;
          auto meta=[&](const char *key) {return std::stod(db.scalar("SELECT value FROM metadata WHERE key="+quote(key)));};
          s.current=meta("max_workers"); s.pool=meta("pool_memory_gib")*GiB;
          s.reserve=meta("reserve_gib")*GiB; double unknown=meta("admission_gib")*GiB;
          s.available=named("/proc/meminfo","MemAvailable:")*1024;
          s.used=number(group/"memory.current");
          const double jobMax=meta("job_memory_bytes");
          std::vector<Active> active;
          for(const auto &r : db.query("SELECT case_id,attempt,instance FROM jobs WHERE status='running'"+filter)) {
            Active a; a.key=r[0]+":"+r[1]; a.instance=r[2];
            std::ostringstream n; n << std::setw(4) << std::setfill('0') << r[0];
            fs::path id=study/"work"/n.str()/("try-"+r[1])/"container.id";
            if(fs::exists(id)) {
              std::string container; std::ifstream(id) >> container;
              if(!container.empty()) {
                fs::path cg=group/("libpod-"+container+".scope");
                // A Job can finish between the DB read and the cgroup read.
                if(fs::exists(cg/"memory.peak")) {
                  try { a.peak=number(cg/"memory.peak"); a.current=number(cg/"memory.current"); }
                  catch(const std::exception &) { /* keep its history reservation */ }
                }
              }
            }
            auto &h=history[a.instance]; h.peak=std::max(h.peak,a.peak);
            active.push_back(a);
          }
          auto estimate=[&](const std::string &instance) {
            const auto &h=history[instance];
            // A running low-memory startup is not evidence for a cheap Job.
            double base=h.samples ? std::max(.25*GiB,h.peak) : std::max(unknown,h.peak);
            return std::min(jobMax,base*1.15);
          };
          s.active=active.size(); double accounted=0;
          std::map<std::string,std::chrono::steady_clock::time_point> seen;
          for(const auto &a : active) {
            auto it=firstSeen.find(a.key);
            auto started=it==firstSeen.end() ? now : it->second;
            seen[a.key]=started;
            if(std::chrono::duration<double>(now-started).count()<interval)
              s.startupCpu+=std::max(0.0,2-s.cpu/std::max(1,s.active));
            s.committed+=std::max(a.current,estimate(a.instance)); accounted+=a.current;
          }
          firstSeen.swap(seen);
          s.committed+=std::max(0.0,s.used-accounted);
          auto next=db.query("SELECT instance FROM jobs WHERE status='pending'"+filter+
            " AND priority<=(SELECT min(priority) FROM jobs WHERE status IN ('pending','running')"+filter+
            ") ORDER BY exclusive DESC,priority,source_entry,instance LIMIT 1");
          s.pending=!next.empty();
          if(s.pending) { s.next=estimate(next[0][0]); s.nextKnown=history[next[0][0]].samples>0; }
          s.exclusive=db.scalar("SELECT count(*) FROM jobs WHERE exclusive=1 AND status IN ('pending','running')"+filter)!="0";
          Decision d=decide(s);
          if(fs::exists(study/"PAUSE")) d={std::max(1,s.active),"operator pause"};
          std::ostringstream row;
          row << "INSERT INTO adaptive_samples VALUES (strftime('%Y-%m-%dT%H:%M:%fZ','now'),"
              <<quote(entry)<<','<<s.active<<','<<d.workers<<','<<s.used/GiB<<','<<s.committed/GiB
              <<','<<s.next/GiB<<','<<s.cpu<<','<<s.hostCpu<<','<<s.available/GiB<<','<<quote(d.reason)<<')';
          db.query(row.str());
          if(d.workers!=s.current) {
            db.query("UPDATE metadata SET value="+quote(std::to_string(d.workers))+" WHERE key='max_workers'");
            std::cout << "Adaptive workers " << s.current << " -> " << d.workers
                      << "; active=" << s.active << ", CPU=" << std::fixed << std::setprecision(1)
                      << s.cpu << ", memory=" << s.used/GiB << " GiB, reserved=" << s.committed/GiB
                      << " GiB: " << d.reason << std::endl;
          }
        }
        failures=0;
      } catch(const std::exception &e) {
        if(++failures==3) {
          db.query("UPDATE metadata SET value='1' WHERE key='max_workers'");
          std::cerr << "Adaptive sampling unavailable; drain to one worker: " << e.what() << std::endl;
        }
      }
      for(int i=0;i<interval*10 && !stopped;++i) std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
  } catch(const std::exception &e) {
    // A controller failure must not leave a formerly high admission ceiling.
    if(!study.empty() && fs::exists(study/"results.sqlite")) {
      try { DB db(study/"results.sqlite"); db.query("UPDATE metadata SET value='1' WHERE key='max_workers'"); }
      catch(...) { /* the wrapper and original runner still own cleanup */ }
    }
    std::cerr << "adaptive pool: " << e.what() << '\n'; return 1;
  }
  return 0;
}
