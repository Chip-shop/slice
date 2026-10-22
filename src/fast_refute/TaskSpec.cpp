#include "TaskSpec.h"
#include "TaskIO.h"
#include "TaskProcess.h"
namespace veval::fast_refute::task {

std::string Task::normalized() const {
    return "{\"source\":" + json(source.string()) + ",\"cwd\":" + json(directory.string()) +
        ",\"name\":" + json(name) + ",\"action\":" + json(action) +
        ",\"time_limit_s\":" + std::to_string(seconds) + ",\"memory_limit_bytes\":" + std::to_string(memory) +
        ",\"context\":" + json(context) + ",\"consflow\":" + (consflow ? "true" : "false") +
        ",\"consflow_context\":" + json(consflowContext) + ",\"consflow_plugin\":" + json(consflowPlugin) + "}\n";
}

Task loadTask(const fs::path& source, const fs::path& log) {
    const auto text = query({"jq", "-jr", "[.source,.cwd,.name,.action,(.time_limit_s|tostring),"
        "(.memory_limit_bytes|tostring),(.context // \"\"),((.consflow // false)|tostring),"
        "(.consflow_context // \"\"),(.consflow_plugin // \"\")] | .[] + \"\\u0000\"", source.string()}, log);
    std::vector<std::string> values;
    for (size_t pos = 0; pos < text.size();) {
        const auto end = text.find('\0', pos); need(end != text.npos, "Invalid internal task receipt");
        values.push_back(text.substr(pos, end - pos)); pos = end + 1;
    }
    need(values.size() == 10, "Invalid internal task receipt");
    Task task;
    task.source = values[0]; task.directory = values[1]; task.name = values[2]; task.action = values[3];
    task.seconds = static_cast<unsigned>(number(values[4], 1, 1190)); task.memory = number(values[5], 67108864, 64000000000ULL);
    task.context = values[6];
    task.consflow = values[7] == "true"; task.consflowContext = values[8]; task.consflowPlugin = values[9];
    return task;
}

} // namespace veval::fast_refute::task
