#pragma once
#include "RunJournal.h"
namespace veval::workflow {
int workflow(Process &, Journal &);
void completed(const J &);
}
