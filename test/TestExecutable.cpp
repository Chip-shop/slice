#include "../src/util/process/CurrentExecutablePath.h"
#include <filesystem>
#include <iostream>
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const auto actual = veval::util::currentExecutable();
    const auto expected = std::filesystem::canonical(argv[1]);
    if (actual != expected) {
        std::cerr << "executable path differs: " << actual << " vs " << expected << '\n';
        return 1;
    }
    return 0;
}
