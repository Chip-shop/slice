// Small launcher for frozen images without taskset or cpuset delegation.
// All backend descendants inherit the selected logical CPUs.
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <sched.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) {
        std::fprintf(stderr, "usage: affinity-exec CPU,CPU,... COMMAND [ARGS...]\n");
        return 2;
    }
    cpu_set_t mask;
    CPU_ZERO(&mask);
    const char *p = argv[1];
    if (!*p) return 2;
    while (*p) {
        char *end = nullptr;
        errno = 0;
        long cpu = std::strtol(p, &end, 10);
        if (errno || end == p || cpu < 0 || cpu >= CPU_SETSIZE ||
            (*end && *end != ',') || (*end == ',' && !end[1])) return 2;
        CPU_SET(cpu, &mask);
        p = *end ? end + 1 : end;
    }
    if (::sched_setaffinity(0, sizeof(mask), &mask)) {
        std::perror("sched_setaffinity");
        return 2;
    }
    ::execvp(argv[2], argv + 2);
    std::perror("execvp");
    return 127;
}
