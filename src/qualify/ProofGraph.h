#pragma once
#include "Json.h"
#include "Product.h"
#include <memory>

namespace veval::qualify {
struct Node {
    J result, job, errors = list(), support = list(), dispositions = list(), rootReport,
                   environment, history;
    J d2 = object({{"eligible", boolean(false)},
                   {"tier", J()},
                   {"reasons", list({str("qualification incomplete")})},
                   {"support", list()}});
    std::string arm, entry, instance, label, attempt, jobId, proof, outcome, verdict, method,
        tier = "unconditional";
    fs::path path;
    std::shared_ptr<Product> product;
    bool local = false, eligible = false, checked = false;
};
void resolve(std::vector<Node> &nodes, Budget &budget);
} // namespace veval::qualify
