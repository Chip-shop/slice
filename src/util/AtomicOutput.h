#pragma once

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <ostream>
#include <streambuf>
#include <stdexcept>
#include <string>
#include <system_error>
#include <sys/stat.h>
#include <unistd.h>

namespace veval::util {
namespace atomic_output_detail {

class FileBuffer : public std::streambuf {
    int fd;
    char buffer[8192];
public:
    explicit FileBuffer(int descriptor) : fd(descriptor) {
        setp(buffer, buffer + sizeof(buffer));
    }
protected:
    int sync() override {
        auto remaining = pptr() - pbase();
        const char* next = pbase();
        while (remaining > 0) {
            const auto written = ::write(fd, next, remaining);
            if (written < 0 && errno == EINTR) continue;
            if (written <= 0) return -1;
            remaining -= written;
            next += written;
        }
        setp(buffer, buffer + sizeof(buffer));
        return 0;
    }
    int_type overflow(int_type ch) override {
        if (sync() < 0) return traits_type::eof();
        if (!traits_type::eq_int_type(ch, traits_type::eof())) {
            *pptr() = traits_type::to_char_type(ch);
            pbump(1);
        }
        return traits_type::not_eof(ch);
    }
};

struct TemporaryFile {
    std::string path;
    int fd = -1;
    bool created = false;
    ~TemporaryFile() {
        if (fd >= 0) ::close(fd);
        if (created) ::unlink(path.c_str());
    }
};

} // namespace atomic_output_detail

// Capture once at single-threaded program startup, before workers are created.
// Atomic publication preserves this ordinary 0666-and-umask creation policy;
// temporary files remain private until their final permissions are installed.
inline mode_t atomicOutputCreationMode() {
    static const mode_t mode = [] {
        const mode_t mask = ::umask(0);
        ::umask(mask);
        return static_cast<mode_t>(0666 & ~mask);
    }();
    return mode;
}

// Publish one complete file. All failures before rename preserve the old
// destination; interruption can leave a uniquely named, unused temporary.
// This is not a multi-file transaction or protection against concurrent writers.
inline void writeAtomic(const std::string& path,
                        const std::function<void(std::ostream&)>& writer) {
    using namespace atomic_output_detail;
    const mode_t creationMode = atomicOutputCreationMode();
    auto fail = [&](const char* operation) {
        throw std::system_error(errno, std::generic_category(),
                                std::string(operation) + ": " + path);
    };
    TemporaryFile temporary{path + ".tmp.XXXXXX"};
    temporary.fd = ::mkstemp(temporary.path.data());
    if (temporary.fd < 0) fail("create temporary output");
    temporary.created = true;
    struct stat previous{};
    if (::stat(path.c_str(), &previous) == 0) {
        if (::fchmod(temporary.fd, previous.st_mode & 0777) < 0)
            fail("set output permissions");
    } else {
        if (errno != ENOENT) fail("stat output");
        if (::fchmod(temporary.fd, creationMode) < 0)
            fail("set new output permissions");
    }
    FileBuffer buffer(temporary.fd);
    std::ostream output(&buffer);
    output.exceptions(std::ios::failbit | std::ios::badbit);
    writer(output);
    output.flush();
    if (!output) throw std::runtime_error("could not write output: " + path);
    int synced;
    do { synced = ::fsync(temporary.fd); } while (synced < 0 && errno == EINTR);
    if (synced < 0) fail("flush output");
    const int descriptor = temporary.fd;
    temporary.fd = -1;
    if (::close(descriptor) < 0) fail("close output");
    if (::rename(temporary.path.c_str(), path.c_str()) < 0) fail("publish output");
    temporary.created = false;
}

} // namespace veval::util
