#define _GNU_SOURCE
#include <signal.h>
#include <execinfo.h>
#include <fcntl.h>
#include <ucontext.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
static char alternate_stack[2 * 1024 * 1024];
static int trace_fd = -1;
static void crash(int sig, siginfo_t *info, void *context) {
    (void)info;
    const ucontext_t *u = context;
    dprintf(trace_fd, "signal=%d pc=%p sp=%p fault=%p\n", sig,
            (void *)u->uc_mcontext.gregs[REG_RIP],
            (void *)u->uc_mcontext.gregs[REG_RSP], info->si_addr);
    void *frames[256];
    int n = backtrace(frames, 256);
    backtrace_symbols_fd(frames, n, trace_fd);
    _exit(128 + sig);
}
__attribute__((constructor)) static void setup(void) {
    const char *dir = getenv("VEVAL_CRASH_DIR");
    if (!dir) return;
    char path[4096];
    snprintf(path, sizeof(path), "%s/crash-%d.txt", dir, getpid());
    trace_fd = open(path, O_CREAT | O_WRONLY | O_TRUNC, 0600);
    if (trace_fd < 0) return;
    int src = open("/proc/self/maps", O_RDONLY);
    char buf[16384]; ssize_t n;
    while ((n = read(src, buf, sizeof(buf))) > 0) (void)write(trace_fd, buf, n);
    close(src);
    void *warm[1]; (void)backtrace(warm, 1);
    stack_t stack = {.ss_sp=alternate_stack, .ss_size=sizeof(alternate_stack)};
    if (sigaltstack(&stack, NULL)) return;
    struct sigaction sa = {0};
    sa.sa_sigaction = crash;
    sa.sa_flags = SA_SIGINFO | SA_ONSTACK | SA_RESETHAND;
    sigaction(SIGSEGV, &sa, NULL);
}
