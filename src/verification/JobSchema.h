#pragma once
#include "RunnerSupport.h"
#include "result_validation/GeneratedProperty.h"
namespace veval::verification {
void validateShape(const J &, const std::string &schema);
void validateJob(const J &);
J jobPremises(const Product &, const std::string &label);
J verifyProduct(const J &, const Product &);
}
