#include "AuditJobEnvironment.h"
#include "../../util/process/RunWithResourceLimits.h"
#include "util/database/LoweringDatabase.h"
#include "util/MeasureGeneration.h"
#include <iostream>
#include <sstream>
#include <regex>
namespace veval::verification {
namespace {
std::string quote(const std::string &s){
    if(s.find_first_of("\r\n")!=s.npos)throw std::runtime_error("newline in Yosys identifier/path");
    std::string out="\"";for(char c:s){if(c=='\\'||c=='\"')out+='\\';out+=c;}return out+'"';
}
std::string csv(const J &j){auto s=j.is_string()?text(j):j.is_null()?"":canonical(j);std::string out="\"";for(char c:s){if(c=='"')out+='"';out+=c;}return out+'"';}
J unavailable(const J &q,const std::string &why){return object({{"property",q["property"]},{"instance",q["instance"]},
    {"environment_missing",J()},{"environment_status",str("unavailable")},{"environment_path_kind",J()},
    {"environment_ports",list()},{"environment_reason",str(why)}});}
}
void annotateEnvironment(const fs::path &log,const J &jobs,const J &inputs,const J &includes,const J &defines,bool systemVerilog,bool inheritProcessSession){
    veval::profile::Phase total("environment.audit");
    const auto database=log/"consflow.sqlite";if(!fs::exists(database))return;
    // Reuse/strategy Jobs can select a subset of the same lowered targets or
    // add proved premises. Neither changes this structural dependency query.
    // In particular, do not rewrite the immutable lowering ledger after the
    // workflow has sealed it for resume.
    const auto metadata=log/"transport-environment.json";
    J analysis=object({{"inputs",inputs},{"includes",includes},{"defines",defines},
        {"systemverilog",boolean(systemVerilog)},
        {"environment_plugin",str(fileDigest(helper("consflow_environment.so")))},
        {"relations_plugin",str(fileDigest(helper("consflow_relations.so")))}});
    std::map<std::pair<std::string,std::string>,J> targets;
    for(const auto &job:items(jobs)){
        const auto &t=job["target"];
        targets[{text(t["source_entry"]),text(t["instance"])}]=object({
            {"module",t["module"]},{"sentence",t["sentence"]}});
    }
    if(fs::exists(metadata)){
        auto saved=parse(read(metadata));
        if(equal(saved["analysis"],analysis)){
            auto pending=targets;
            for(const auto &r:items(saved["rows"])){
                auto found=pending.find({text(r["property"]),text(r["instance"])});
                if(found!=pending.end()&&equal(found->second,r["target"]))pending.erase(found);
            }
            if(pending.empty())return;
        }
    }
    Database db(database);const auto roots=db.rows("SELECT instance,module FROM instances WHERE depth=(SELECT min(depth) FROM instances) ORDER BY instance");
    auto work=log/"environment";fs::create_directories(work);J rows=list();unsigned group=0;
    for(const auto &root:roots){
        auto instance=text(root["instance"]);
        veval::profile::Phase rootPhase("environment.root",instance);
        J queries=list();std::set<std::pair<std::string,std::string>> seen;
        for(const auto &job:items(jobs)){
            auto t=job["target"];auto target=text(t["instance"]);
            if(target!=instance&&target.rfind(instance+".",0)!=0)continue;
            if(!seen.insert({text(t["source_entry"]),target}).second)continue;
            append(queries,object({{"property",t["source_entry"]},{"instance",t["instance"]},{"module",t["module"]},
                {"sentence",t["sentence"]},{"path",str(target==instance?"":target.substr(instance.size()+1))}}));
        }
        if(items(queries).empty())continue;
        auto dir=work/std::to_string(group++);fs::create_directories(dir);save(dir/"queries.json",object({{"queries",queries}}));
        try{
            std::string flags=systemVerilog?" -sv -defer":" -defer";
            for(const auto &p:items(includes))flags+=" -I"+quote(text(p));
            for(const auto &p:members(defines))flags+=" -D"+quote(p.first+(text(p.second).empty()?"":"="+text(p.second)));
            std::string script;
            for(const auto &p:items(inputs))if(text(p["role"])=="design")script+="read_verilog"+flags+" "+quote(text(p["path"]))+"\n";
            script+="plugin -i "+quote(helper("consflow_relations.so").string())+"\n";
            script+="plugin -i "+quote(helper("consflow_environment.so").string())+"\n";
            const auto module=text(root["module"]);
            if(!std::regex_match(module,std::regex("[A-Za-z_][A-Za-z_0-9.$]*(\\[[0-9]+\\][A-Za-z_0-9.$]*)*")))throw std::runtime_error("unsupported exact module identifier: "+module);
            script+="hierarchy -top "+module+"\nconsflow_proc\n";
            script+="consflow_environment "+quote((dir/"queries.json").string())+" "+quote((dir/"report.json").string())+"\n";
            write(dir/"audit.ys",script);
            std::string oss=std::getenv("OSS_CAD_BIN")?std::getenv("OSS_CAD_BIN"):"";
            if(oss.empty()&&std::getenv("HOME"))oss=std::string(std::getenv("HOME"))+"/.local/oss-cad-suite/bin";
            auto done=veval::profile::timed("environment.yosys",[&]{
                return execute({program("yosys",oss),"-Q","-T","-s",(dir/"audit.ys").string()},dir/"yosys.log",fs::current_path(),
                               std::numeric_limits<double>::infinity(),0,2,inheritProcessSession);
            });
            if(done.exitCode!=0||!done.cleanupComplete)throw std::runtime_error("Yosys environment analysis failed; see "+(dir/"yosys.log").string());
            auto report=parse(read(dir/"report.json"));
            if(items(report["rows"]).size()!=items(queries).size())throw std::runtime_error("incomplete environment analysis");
            for(const auto &r:items(report["rows"]))append(rows,r);
        }catch(const Expired&){throw;}
        catch(const std::exception &e){std::cerr<<"environment metadata unavailable: "<<e.what()<<'\n';for(const auto &q:items(queries))append(rows,unavailable(q,e.what()));}
    }
    std::map<std::pair<std::string,std::string>,J> index;
    db.exec("CREATE TABLE IF NOT EXISTS environment_dependencies(entry TEXT,instance TEXT,status TEXT,missing INTEGER,path_kind TEXT,ports TEXT,reason TEXT,PRIMARY KEY(entry,instance))");
    db.begin();
    try{
        for(const auto &r:items(rows)){
            auto key=std::make_pair(text(r["property"]),text(r["instance"]));index[key]=r;
            db.exec("INSERT OR REPLACE INTO environment_dependencies VALUES(?,?,?,?,?,?,?)",{r["property"],r["instance"],r["environment_status"],r["environment_missing"].is_null()?J():num(truth(r["environment_missing"])?1:0),r["environment_path_kind"],str(canonical(r["environment_ports"])),r["environment_reason"]});
        }db.commit();
    }catch(...){db.rollback();throw;}
    for(auto &r:rows.make_array())put(r,"target",targets.at({text(r["property"]),text(r["instance"])}));
    save(metadata,object({{"schema",str("consflow-environment/1")},{"analysis",analysis},{"rows",rows}}));
    std::ostringstream csvOut;csvOut<<"property,instance,environment_status,environment_missing,environment_path_kind,environment_ports,environment_reason\n";
    for(const auto &r:items(rows)){bool first=true;for(auto key:{"property","instance","environment_status","environment_missing","environment_path_kind","environment_ports","environment_reason"}){if(!first)csvOut<<',';first=false;csvOut<<csv(r[key]);}csvOut<<'\n';}
    write(log/"transport-environment.csv",csvOut.str());
    if(fs::exists(log/"transport.json"))rewriteObjectRows(log/"transport.json",[&](const std::string &key,J &r){
        if(key!="transports")return;auto found=index.find({text(r["property"]),text(r["instance"])});
        if(found!=index.end())for(const auto &f:members(found->second))if(f.first.rfind("environment_",0)==0)put(r,f.first,f.second);
    });
}
}
