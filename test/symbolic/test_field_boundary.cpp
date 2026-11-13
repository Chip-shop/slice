// Synthetic graph mechanism checks only, not new source hardware claims.
// Including the implementation keeps private Relations under direct test
// without exposing a new production API or a second reachability reader.
#include "../../src/symbolic/BitFieldLowering.cpp"
#include <iostream>

namespace {
using namespace veval::symbolic;
int failures = 0;
void check(bool value, const std::string& name) {
    std::cout << (value ? "ok  " : "FAIL ") << name << '\n';
    failures += !value;
}

std::optional<irep_idt> originalBoundary(const Relations& index,
    const irep_idt& start, const std::set<irep_idt>& stops, Projection& p) {
    // The G1 BFS, without diagnostic-only counters. No component data read.
    std::deque<irep_idt> todo{start};
    std::map<irep_idt, std::pair<irep_idt, std::size_t>> parents;
    std::set<irep_idt> seen{start};
    while (!todo.empty()) {
        const auto id = todo.front(); todo.pop_front();
        if (stops.count(id)) {
            auto at = id;
            while (at != start) {
                const auto& parent = parents.at(at);
                p.equations.insert(parent.second); at = parent.first;
            }
            return id;
        }
        const auto found = index.ties.find(id);
        if (found == index.ties.end()) continue;
        for (const auto& next : found->second)
            if (seen.insert(next.first).second) {
                parents.emplace(next.first, std::make_pair(id, next.second));
                todo.push_back(next.first);
            }
    }
    return {};
}

transition_systemt graph(const std::vector<std::pair<std::string,std::string>>& links) {
    transition_systemt system;
    system.main_symbol = nullptr;
    for (const auto& name : {"A", "B", "C", "D", "isolated"}) {
        symbolt symbol; symbol.name = name; symbol.type = bool_typet();
        system.symbol_table.add(symbol);
    }
    std::vector<exprt> equations;
    for (const auto& link : links)
        equations.push_back(equal_exprt(symbol_exprt(link.first,bool_typet()),
                                        symbol_exprt(link.second,bool_typet())));
    system.trans_expr.invar() = conjunction(equations);
    return system;
}

void verify(const transition_systemt& system, const std::string& name) {
    Relations index(system, Options{});
    for (const auto& stop : std::vector<std::set<irep_idt>>{
             {}, {"B"}, {"C"}, {"B","C"}, {"isolated"}, {"ghost"}, {"A","ghost"}}) {
        auto context = index.boundaryContext(stop);
        for (const auto& start : {"A","B","C","D","isolated","ghost"}) {
            Projection before, after;
            before.equations.insert(99); before.active.insert("preserved");
            before.visited = 7; before.complete = false;
            after = before;
            const auto a = originalBoundary(index,start,stop,before);
            const auto b = index.boundary(start,context,after);
            check(a == b && before.equations == after.equations &&
                  before.active == after.active && before.visited == after.visited &&
                  before.complete == after.complete,
                  name+" start="+start+" stops="+std::to_string(stop.size())+
                  ": exact endpoint/equations/visited/complete match original BFS");
        }
    }
    Projection p;
    check(index.boundary("isolated", index.boundaryContext({"isolated"}),p) ==
          std::optional<irep_idt>{"isolated"} && p.equations.empty(),
          name+": unknown-to-ties start==stop is a zero-length positive");
    auto context = index.boundaryContext({"B"});
    for (const auto& pair : std::vector<std::pair<std::size_t,std::size_t>>{{0,0},{1,1}}) {
        Projection capped; capped.visited = pair.second;
        const auto bits = index.expand(symbol_exprt("A",bool_typet()),context,capped,pair.first);
        check(bits.empty() && !capped.complete &&
              capped.visited == pair.second+(pair.first != 0),
              name+": width/visited cap still fires before any boundary search");
    }
}
} // namespace

int main() {
    auto first = graph({{"A","B"},{"A","C"},{"B","D"},{"C","D"}});
    auto second = graph({{"A","C"},{"C","D"}});
    verify(first,"graph1"); verify(second,"graph2 same names/different bindings");
    Relations index(first,Options{}); Projection p;
    check(index.boundary("A",index.boundaryContext({"B","C"}),p) ==
          std::optional<irep_idt>{"B"} && p.equations == std::set<std::size_t>{0},
          "positive tie chooses original first neighbor/equation, not component order");
    std::cout << (failures ? "FAIL" : "PASS") << " -- " << failures << " failure(s)\n";
    return failures ? 1 : 0;
}
