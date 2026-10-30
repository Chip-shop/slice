// Reproducer: a TaskRun stage started after the task budget is exhausted
// receives seconds == 0, which TaskProcess::command reads as "no deadline".
#include "fast_refute/TaskRun.h"
#include "fast_refute/TaskIO.h"
#include <iostream>
using namespace veval::fast_refute::task;
int main(int, char** argv) {
    fs::path out = argv[1];
    fs::create_directories(out);
    // Budget 1 s; the task started 2 s ago, so the budget is already spent.
    TaskRun run(out, Clock::now() - std::chrono::seconds(2), 1);
    const auto begin = Clock::now();
    try {
        int code = run.stage("late", {"sleep", "3"});
        std::cout << "stage returned " << code << " after "
                  << elapsed(begin) << " s (expected: TaskTimeout at once)\n";
    } catch (const TaskTimeout& e) {
        std::cout << "TaskTimeout after " << elapsed(begin) << " s: " << e.what() << "\n";
    }
}
