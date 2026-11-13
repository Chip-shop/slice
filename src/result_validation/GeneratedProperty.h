#pragma once
#include "Json.h"
namespace veval::result_validation {
struct Product {
    struct PropertyRange {
        size_t begin, end;
        std::string label;
        bool assertion;
    };
    std::vector<PropertyRange> propertyRanges;
    J head = object(), targets = object(), assumes = object(), reset;
    J derived = list(), order = list();
    fs::path path;
    Product(const fs::path &, Files &);
    J premises(const std::string &label) const;
};
bool designBinding(const J &premise, const J &landing, std::string &reason);
bool sourceDesignBinding(const J &premise, const J &landing, const J &binding,
                         std::string &reason);
std::string named(const J &tree, const std::string &name);
} // namespace veval::result_validation
