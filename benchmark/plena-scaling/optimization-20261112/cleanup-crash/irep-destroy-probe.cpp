#include <util/irep.h>
#include <vector>
#include <iostream>
#include <cstdlib>
static void release(irept& root) {
    std::vector<irept> pending;
    pending.push_back(std::move(root));
    while (!pending.empty()) {
        irept node = std::move(pending.back());
        pending.pop_back();
        if (node.read().ref_count != 1) continue;
        for (auto& child : node.get_sub()) pending.push_back(std::move(child));
        for (auto& entry : node.get_named_sub()) pending.push_back(std::move(entry.second));
    }
}
int main(int argc, char** argv) {
    if (argc != 3) return 2;
    {
        irept root("leaf");
        const auto depth = std::strtoul(argv[1], nullptr, 10);
        for (std::size_t i = 0; i < depth; ++i) {
            irept node("chain");
            node.get_sub().push_back(std::move(root));
            root = std::move(node);
        }
        std::cerr << "chain built; releasing\n";
        if (std::string(argv[2]) == "iterative") release(root);
    }
    std::cerr << "release completed\n";
}
