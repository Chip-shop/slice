#include "../src/util/files/AtomicOutput.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

static unsigned fileSyncs = 0, filesystemSyncs = 0;
static bool failSync = false;
extern "C" int __real_fsync(int);
extern "C" int __real_syncfs(int);
extern "C" int __wrap_fsync(int fd) { ++fileSyncs; return __real_fsync(fd); }
extern "C" int __wrap_syncfs(int fd) {
    ++filesystemSyncs;
    if (failSync) { errno = EIO; return -1; }
    return __real_syncfs(fd);
}
static void require(bool b, const char* reason) {
    if (!b) throw std::runtime_error(reason);
}
static std::string read(const std::string& p) {
    std::ifstream f(p, std::ios::binary);
    return {std::istreambuf_iterator<char>(f), std::istreambuf_iterator<char>()};
}
int main() {
    using namespace veval::util;
    auto pattern = (std::filesystem::temp_directory_path() / "veval-batch-XXXXXX").string();
    require(mkdtemp(pattern.data()) != nullptr, "mkdtemp");
    struct Cleanup {
        std::string path;
        ~Cleanup() { std::error_code error; std::filesystem::remove_all(path, error); }
    } cleanup{pattern};
    const auto notes = pattern + "/Tier2";
    std::filesystem::create_directory(notes);
    for (unsigned n = 0; n < 12; ++n) {
        const auto p = (n % 2 ? notes : pattern) + "/" + std::to_string(n);
        writeAtomic(p, [&](std::ostream& out) { out << n << " complete\n"; }, AtomicOutputSync::Deferred);
        require(read(p) == std::to_string(n) + " complete\n", "batch changed bytes");
    }
    require(fileSyncs == 0 && filesystemSyncs == 0, "per-file sync was not deferred");
    syncAtomicOutputDirectories({pattern, notes});
    require(filesystemSyncs == 1 && fileSyncs == 0, "shared filesystem synced more than once");
    const auto target = pattern + "/0";
    require(::chmod(target.c_str(), 0640) == 0, "chmod");
    bool refused = false;
    try {
        writeAtomic(target, [](std::ostream& out) {
            out << "partial";
            throw std::runtime_error("controlled writer error");
        }, AtomicOutputSync::Deferred);
    } catch (const std::runtime_error&) { refused = true; }
    require(refused && read(target) == "0 complete\n", "writer failure replaced complete output");
    writeAtomic(target, [](std::ostream& out) { out << "replacement\n"; }, AtomicOutputSync::Deferred);
    struct stat st{};
    require(::stat(target.c_str(), &st) == 0 && (st.st_mode & 0777) == 0640, "batch lost permissions");
    failSync = true;
    bool durableFailure = false;
    try { syncAtomicOutputDirectories({pattern}); }
    catch (const AtomicOutputError& error) {
        durableFailure = error.published() && error.code().value() == EIO;
    }
    require(durableFailure && read(target) == "replacement\n", "batch flush failure hidden");
    failSync = false;
    syncAtomicOutputDirectories({pattern});
    writeAtomic(pattern + "/report", [](std::ostream& out) { out << "ordinary report\n"; });
    require(fileSyncs == 2, "ordinary writeAtomic no longer syncs its file and directory");
    for (const auto& e : std::filesystem::recursive_directory_iterator(pattern))
        require(e.path().filename().string().find(".veval.tmp.") != 0, "temporary leaked");
    std::cout << "batch: one filesystem sync, bytes, permissions, atomic failure, retry, default durability passed\n";
}
