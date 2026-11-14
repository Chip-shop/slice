#include "JobSchema.h"
#include <algorithm>
#include <cmath>
#include <regex>
#include <set>
#include "JobSchema.inc"

namespace veval::verification {
static const J &at(const J &a,size_t index) {
    auto it=items(a).begin();if(index>=items(a).size())throw std::runtime_error("array index out of bounds");std::advance(it,index);return *it;
}
static void require(bool ok,const std::string &why) {if(!ok)throw std::runtime_error(why);}
static J tree(const J &table) {
    J result=object({{"spec",J()},{"children",object()}});
    for(const auto &entry:items(table)) {
        auto path=text(at(entry,0));size_t start=0;J *node=&result;
        while(true) {
            auto end=path.find('.',start);auto part=path.substr(start,end==path.npos?end:end-start);
            auto &child=node->make_object()["children"].make_object()[part];
            if(child.is_null())child=object({{"spec",J()},{"children",object()}});
            node=&child;if(end==path.npos)break;start=end+1;
        }
        put(*node,"spec",list({at(entry,1),at(entry,2),at(entry,3)}));
    }
    return result;
}
static void check(const J &,const J &,const std::string &);
static void scalar(const std::string &kind,const J &value,const J &options,const std::string &path) {
    if(kind=="bool")require(value.is_boolean(),path+": expected bool");
    else if(kind=="str")require(value.is_string(),path+": expected string");
    else {
        require(value.is_number(),path+": expected number");auto n=std::stod(value.value);
        require(std::isfinite(n),path+": nonfinite number");
        if(kind=="int")require(value.value.find_first_of(".eE")==std::string::npos,path+": expected integer");
        if(truth(options["positive"]))require(n>0,path+": expected positive number");
        if(!options["minimum"].is_null())require(n>=std::stod(text(options["minimum"])),path+": below minimum");
    }
    if(truth(options["nonempty"]))require(!trim(text(value)).empty(),path+": empty string");
    if(!options["enum"].is_null())require(std::any_of(items(options["enum"]).begin(),items(options["enum"]).end(),[&](const J &v){return equal(v,value);}),path+": value outside enum");
    if(!options["hex_len"].is_null())require(value.value.size()==std::stoul(text(options["hex_len"]))&&value.value.find_first_not_of("0123456789abcdef")==std::string::npos,path+": invalid hex digest");
}
static void check(const J &node,const J &value,const std::string &path) {
    auto spec=node["spec"];std::string kind=spec.is_null()?"object":text(at(spec,0));J options=spec.is_null()?object():at(spec,2);
    if(value.is_null()){require(!spec.is_null()&&truth(at(spec,1)),path+": must not be null");return;}
    if(kind=="object") {
        require(value.is_object(),path+": expected object");
        if(truth(options["free"])) {
            if(truth(options["value_kind"]))for(const auto &[key,v]:members(value))if(!v.is_null())scalar(text(options["value_kind"]),v,object(),path+'.'+key);
            return;
        }
        const auto &children=node["children"];
        for(const auto &[key,v]:members(value))require(members(children).find(key)!=members(children).end(),path+'.'+key+": field outside schema");
        for(const auto &[key,sub]:members(children)){require(members(value).find(key)!=members(value).end(),path+'.'+key+": required field missing");check(sub,value[key],path+'.'+key);}
    } else if(kind=="array") {
        require(value.is_array(),path+": expected array");
        if(!options["min_len"].is_null())require(items(value).size()>=std::stoul(text(options["min_len"])),path+": array too short");
        if(truth(options["free_items"]))return;
        size_t index=0;
        for(const auto &v:items(value)) {
            auto here=path+'['+std::to_string(index++)+']';
            if(!options["shape"].is_null()) {
                require(v.is_array()&&items(v).size()==items(options["shape"]).size(),here+": invalid tuple shape");size_t i=0;
                for(const auto &slot:items(options["shape"])) {
                    const auto &item=at(v,i++);auto field=here+'.'+text(at(slot,0));
                    if(item.is_null())require(truth(at(slot,2)),field+": must not be null");else scalar(text(at(slot,1)),item,at(slot,3),field);
                }
            }else if(!options["items"].is_null())check(tree(options["items"]),v,here);
            else if(truth(options["item_kind"]))scalar(text(options["item_kind"]),v,object(),here);
        }
    } else scalar(kind,value,options,path);
}
void validateShape(const J &j,const std::string &schema) {
    static const auto tables=parse(schemaText);
    require(schema=="job"||schema=="result","unsupported schema table");check(tables[schema],j,"");
}
void validateJob(const J &job) {
    validateShape(job,"job");
    const auto &setup=job["setup"];
    require(setup["clock"].is_null()==(text(setup["clock_edge"])=="not-provided"),"clock/edge mismatch");
    if(text(setup["reset"]["kind"])=="reset-contract")require(truth(setup["reset"]["text"]),"reset contract lacks text");
    std::set<std::string> dirs;std::vector<std::string> order;
    auto pathCheck=[](const std::string &path){require(fs::path(path).is_absolute()&&fs::path(path).lexically_normal()==fs::path(path),"unnormalized absolute path: "+path);};
    for(const auto &p:items(job["frontend"]["include_order"])) {auto path=text(p);pathCheck(path);require(dirs.insert(path).second,"duplicate include directory");order.push_back(path);}
    size_t products=0;
    for(const auto &input:items(job["inputs"])) {
        auto path=text(input["path"]),role=text(input["role"]);pathCheck(path);if(role=="product")++products;
        if(!input["include_dir_index"].is_null()) {
            auto i=std::stoul(text(input["include_dir_index"]));require(role=="include"&&i<order.size()&&path.rfind(order[i]+"/",0)==0,"include file outside its search directory");
        }
    }
    require(products==1,"expected exactly one product");
    for(const auto &premise:items(job["premises"])) {
        auto kind=text(premise["kind"]);
        if(kind=="lifted-guarantee")require(text(premise["scope"])=="compiled-with-product"&&text(premise["discharge_status"])=="proved"&&truth(premise["source_entry"])&&truth(premise["text"])&&std::regex_match(text(premise["evidence_ref"]),std::regex("lift:[a-f0-9]{64}")),"invalid lifted guarantee");
        if(kind=="environment-relation")require(text(premise["scope"])=="compiled-with-product"&&truth(premise["text"])&&std::regex_match(text(premise["evidence_ref"]),std::regex("env:[a-f0-9]{64}"))&&(text(premise["discharge_status"])=="checked-conditional"||text(premise["discharge_status"])=="assumed-conditional"),"invalid environment relation");
    }
    std::set<std::string> rungs;for(const auto &r:items(job["engine"]["ladder"]))require(rungs.insert(text(at(r,0))).second,"duplicate rung");
}
J jobPremises(const Product &p,const std::string &label) {
    J out=list();const auto source=p.premises(label);
    for(const auto &value:items(source)) {
        J row=object();
        for(const auto &key:{"label","text","source_entry","route","arrival","clock","clock_edge","discharge_status","evidence_ref","kind","scope"})put(row,key,value[key]);
        auto kind=text(value["kind"]);
        if(kind=="derived")put(row,"discharge_status",str("derived-from-design"));
        if(kind=="lifted-guarantee")put(row,"discharge_status",str("proved"));
        if(kind=="design-binding") {
            for(const auto &key:{"source_entry","route","arrival"})put(row,key,J());
            put(row,"discharge_status",str("design-fixed"));put(row,"evidence_ref",str("design-binding:"+digest(canonical(value["design_binding"]))));
        }
        append(out,row);
    }
    return out;
}
J verifyProduct(const J &job,const Product &p) {
    const auto &target=job["target"];auto label=text(target["label"]);const auto &entry=p.targets[label];
    require(!entry.is_null(),"target absent from product");
    for(const auto &key:{"source_entry","sentence"})require(equal(target[key],entry[key]),std::string("product mismatch: target.")+key);
    for(const auto &key:{"instance","module"})require(equal(target[key],p.head[key]),std::string("product mismatch: target.")+key);
    require(equal(target["top"],p.head["wrapper"]),"product wrapper mismatch");
    require(text(target["sentence_sha256"])==digest(text(entry["sentence"])),"sentence digest mismatch");
    for(const auto &key:{"clock","clock_edge","clock_model"})require(equal(job["setup"][key],entry[key]),std::string("product mismatch: setup.")+key);
    require(equal(job["setup"]["reset"],p.reset),"reset setup differs from product");
    const auto expected=jobPremises(p,label);require(equal(expected,job["premises"]),"compiled premises differ from Job");
    J verified=object({{"verified",boolean(true)},{"path",str(p.path.string())},{"sha256",str(fileDigest(p.path))},
        {"instance",p.head["instance"]},{"module",p.head["module"]},{"top",p.head["wrapper"]},{"reset",p.reset},
        {"targets",p.targets},{"assumes",p.assumes},{"compiled_assumes",p.order},{"derived_premises",p.derived},
        {"verified_target",entry},{"verified_premises",expected}});
    for(const auto &key:{"label","source_entry","clock","clock_edge","clock_model","premises"})put(verified,key,entry[key]);
    put(verified,"sentence_sha256",str(digest(text(entry["sentence"]))));
    put(verified,"reset_kind",p.reset["kind"]);put(verified,"initial_state",p.reset["initial_state"]);
    return verified;
}
} // namespace veval::verification
