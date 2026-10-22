#pragma once

#include "TaskSpec.h"

namespace veval::fast_refute::task {
const fs::path& repositoryRoot();
void need(bool, const std::string& why);
std::string json(const std::string&);
std::string read(const fs::path&);
void save(const fs::path&, const std::string&);
std::string env(const char* key, const std::string& fallback = {});
double elapsed(Clock::time_point);
std::string trim(std::string);
std::string array(const std::vector<std::string>&);
std::map<std::string, std::string> fields(const std::string&);
unsigned durationSeconds(const std::string&);
unsigned long long number(const std::string&, unsigned long long minimum, unsigned long long maximum);
} // namespace veval::fast_refute::task
