#include "util/process/ParallelFor.h"
#include <util/irep.h>
#include <atomic>
#include <iostream>
#include <stdexcept>

int main() {
    using veval::util::parallelFor;
    parallelFor(128, 16, [](std::size_t, std::size_t) {
        if (!get_nil_irep().is_nil()) throw std::runtime_error("shared nil initialization");
    });
    irept original("parallel-root");
    original.add("shared").id("initial");
    original.get_sub().resize(128, original.find("shared"));
    const auto before = original.hash();
    std::vector<irept> copies(5000);
    std::vector<std::atomic<unsigned>> visits(copies.size());
    parallelFor(copies.size(), 16, [&](std::size_t i, std::size_t) {
        ++visits[i];
        for (int n = 0; n < 20; ++n) {
            irept copy = original;
            if (copy.hash() != before) throw std::runtime_error("concurrent hash");
            const auto name = "parallel-name-" + std::to_string(i);
            copy.add("shared").id(name);
            copy.get_sub().front().id(name);
            if (as_string(copy.find("shared").id()) != name || copy.hash() == before)
                throw std::runtime_error("copy-on-write/interner corruption");
            copies[i] = std::move(copy);
        }
    });
    for (std::size_t i = 0; i < copies.size(); ++i)
        if (visits[i] != 1 || as_string(copies[i].find("shared").id()) != "parallel-name-" + std::to_string(i))
            throw std::runtime_error("incorrect scheduling or result");
    if (original.hash() != before || original.find("shared").id() != "initial")
        throw std::runtime_error("shared source was mutated");
    bool caught = false;
    try {
        parallelFor(1000, 8, [](std::size_t i, std::size_t) {
            if (i == 7) throw std::runtime_error("expected worker failure");
        });
    } catch (const std::runtime_error&) { caught = true; }
    if (!caught) throw std::runtime_error("lost worker exception");
    parallelFor(0, 16, [](std::size_t, std::size_t) { throw std::runtime_error("empty work"); });
    std::cout << "parallel IR, isolated rewrites, ordered output slots, worker failure: passed\n";
}
