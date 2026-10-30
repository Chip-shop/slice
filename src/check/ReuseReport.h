#pragma once
#include "Support.h"
#include "qualify/Database.h"
#include <ostream>
namespace veval::check {
J reuseCommandCosts(const J &commands);
J reuseProperty(Database &, const std::string &entry, const std::string &mode, const J &costs, std::ostream &);
J reuseSummary(Database &, const std::string &mode, std::ostream &);
}
