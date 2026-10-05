#pragma once
#include "Json.h"
namespace veval::qualify {
struct Product {
    J head = object(), targets = object(), assumes = object(), reset;
    J derived = list(), order = list();
    fs::path path;
    Product(const fs::path &, Files &);
    J premises(const std::string &label) const;
};
bool designBinding(const J &premise, const J &landing, std::string &reason);
std::string named(const J &tree, const std::string &name);
} // namespace veval::qualify
