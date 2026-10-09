#ifndef VEVAL_PROVE_SBYADAPTERPROCESS_H
#define VEVAL_PROVE_SBYADAPTERPROCESS_H
#include <chrono>
#include <map>
#include <poll.h>
#include <signal.h>
#include <string>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/uio.h>
#include <vector>
#include <sys/wait.h>
namespace veval::prove::detail {
struct AdapterResult {
    bool ran = false;
    int exitStatus = -1;
    bool timedOut = false;
    std::map<std::string, std::string> fields;
    std::string failure;
};
struct AdapterOps {
    std::chrono::steady_clock::time_point (*now)() = nullptr;
    std::chrono::steady_clock::duration (*cleanupWindow)() = nullptr;
    int (*pollCall)(pollfd*, nfds_t, int) = nullptr;
    ssize_t (*readCall)(int, void*, size_t) = nullptr;
    int (*waitidCall)(idtype_t, id_t, siginfo_t*, int) = nullptr;
    ssize_t (*sendmsgCall)(int, const msghdr*, int) = nullptr;
    bool (*probePidfdCall)(pid_t, pid_t, std::string&) = nullptr;
    bool (*signalSessionCall)(pid_t, int, std::string&) = nullptr;
    bool (*inspectSessionCall)(pid_t, std::size_t&, std::string&) = nullptr;
};
AdapterOps systemAdapterOps();
// `deadlineSeconds` must be finite and nonnegative; zero expires immediately.
// Expiration is end-exclusive (`now >= deadline`), and huge finite values
// saturate at steady_clock::time_point::max().
AdapterResult runAdapter(const std::vector<std::string>& argv, double deadlineSeconds,
                         const AdapterOps* injectedOps = nullptr);
} // namespace veval::prove::detail
#endif
