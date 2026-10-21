#pragma once

namespace veval::fast_refute {
// Task commands wrap existing preparation and checking tools without changing
// their property semantics. The legacy prepared-SMT entry remains available.
int taskMain(int argc, char** argv);
}
