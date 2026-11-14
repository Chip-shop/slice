#include "../../src/util/task/RunProgressLog.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unistd.h>

int main() {
    using namespace veval::workflow;
    auto pattern = (fs::temp_directory_path() / "veval-check-platform-XXXXXX").string();
    auto directory = ::mkdtemp(pattern.data());
    if (!directory) return 1;
    struct Cleanup { fs::path path; ~Cleanup() { std::error_code e; fs::remove_all(path, e); } } cleanup{directory};
    try {
        auto path = cleanup.path / "large";
        {
            std::ofstream out(path, std::ios::binary);
            std::string chunk(1024 * 1024, 'x');
            for (int i = 0; i < 9; ++i) out << chunk;
            if (!out) throw std::runtime_error("write failed");
        }
        if (hashFile(path, cleanup.path) != "47a10d91750e6c27cef2d266a8234c21dae0144235a636c228821572d02584b7")
            throw std::runtime_error("large file SHA256 differs");
        Process process;
        process.out = cleanup.path / "journal";
        fs::create_directories(process.out);
        Journal first(process, object(), false);
        if (text(first.value["boot_id"]).empty()) throw std::runtime_error("empty boot identity");
        Journal resumed(process, object(), true);
        if (text(first.value["boot_id"]) != text(resumed.value["boot_id"]) ||
            !resumed.value["timing_incomplete"].is_true())
            throw std::runtime_error("journal resume lost boot identity or incomplete timing");
        std::cout << "large-file hashing and journal resume passed\n";
    } catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
}
