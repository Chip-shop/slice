#include <util/run.h>

#include <cerrno>
#include <fcntl.h>
#include <sys/resource.h>
#include <unistd.h>

#include <csignal>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

static unsigned descriptors()
{
    unsigned count = 0;
    // The test sets RLIMIT_NOFILE to 64, so probing these descriptors is
    // sufficient and does not depend on procfs.
    for (int fd = 0; fd < 64; ++fd) {
        if (fcntl(fd, F_GETFD) != -1) ++count;
        else if (errno != EBADF) throw std::runtime_error("cannot inspect descriptors");
    }
    return count;
}

int main(int argc, char **argv)
{
    if (argc == 2 && std::string(argv[1]) == "--signal")
    {
        std::raise(SIGTERM);
        return 99;
    }
    if (argc == 2 && std::string(argv[1]) == "--child")
    {
        // More than a pipe buffer: the parent must drain before waitpid.
        std::cout << std::string(131072, 'x');
        return 7;
    }
    try
    {
        rlimit limit{};
        if (getrlimit(RLIMIT_NOFILE, &limit)) throw std::runtime_error("getrlimit");
        limit.rlim_cur = 64;
        if (setrlimit(RLIMIT_NOFILE, &limit)) throw std::runtime_error("setrlimit");
        const auto before = descriptors();
        for (unsigned i = 0; i != 128; ++i)
        {
            std::ostringstream output;
            const auto status = run(argv[0], {argv[0], "--child"},
                                    "/dev/null", output, "/dev/null");
            if (status != 7 || output.str() != std::string(131072, 'x'))
                throw std::runtime_error("capture/exit status failed at call " + std::to_string(i));
            if (descriptors() != before)
                throw std::runtime_error("successful capture leaked descriptors: " +
                                         std::to_string(before) + " -> " + std::to_string(descriptors()));
        }
        for (unsigned i = 0; i != 128; ++i)
        {
            std::ostringstream output;
            // Failure after the pipe and stdin redirection were opened.
            if (run(argv[0], {argv[0], "--child"}, "/dev/null", output,
                    "/dev/null/consflow-missing-directory/stderr") == 0)
                throw std::runtime_error("failed redirection accepted");
            if (descriptors() != before)
                throw std::runtime_error("failed redirection leaked descriptors");
        }
        std::ostringstream output;
        const auto captured = run(argv[0], {argv[0], "--signal"},
                                  "/dev/null", output, "/dev/null");
        const auto redirected = run(argv[0], {argv[0], "--signal"},
                                    "/dev/null", "/dev/null", "/dev/null");
        if (captured != 128 + SIGTERM || redirected != 128 + SIGTERM)
            throw std::runtime_error("terminated child reported as " +
                                     std::to_string(captured) + "/" + std::to_string(redirected));
        if (descriptors() != before) throw std::runtime_error("signal exit leaked descriptors");
        std::cout << "PASS: 256 captures, stable descriptor count under limit 64; "
                     "large output, nonzero and signaled child status preserved\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
