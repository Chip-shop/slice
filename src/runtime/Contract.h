#pragma once
#include "Support.h"
#include "qualify/Product.h"
namespace veval::runtime {
void validateShape(const J &, const std::string &schema);
void validateJob(const J &);
J jobPremises(const Product &, const std::string &label);
J verifyProduct(const J &, const Product &);
}
