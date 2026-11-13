cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(veval_fast_refute LANGUAGES CXX)
    enable_testing()
endif()
find_package(Threads REQUIRED)

add_library(fast_refute_core STATIC SExpr.cpp SolverSession.cpp Model.cpp Search.cpp Context.cpp)
target_compile_features(fast_refute_core PUBLIC cxx_std_17)
target_include_directories(fast_refute_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_compile_options(fast_refute_core PRIVATE -Wall -Wextra -Wpedantic)

get_filename_component(FAST_REFUTE_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
add_library(fast_refute_tasks STATIC
    Task.cpp TaskSpec.cpp TaskIO.cpp TaskProcess.cpp TaskRun.cpp
    SbyConfig.cpp TaskBackend.cpp TaskContext.cpp TaskWorker.cpp
    TaskSupervisor.cpp TaskReport.cpp)
target_link_libraries(fast_refute_tasks PUBLIC fast_refute_core)
target_compile_options(fast_refute_tasks PRIVATE -Wall -Wextra -Wpedantic)
target_compile_definitions(fast_refute_tasks PRIVATE FAST_REFUTE_ROOT="${FAST_REFUTE_ROOT}")
add_executable(veval-fast-refute main.cpp)
target_link_libraries(veval-fast-refute PRIVATE fast_refute_tasks)
target_compile_options(veval-fast-refute PRIVATE -Wall -Wextra -Wpedantic)

add_executable(test_fast_refute_task_contracts ../../test/fast_refute/TestTaskContracts.cpp)
target_link_libraries(test_fast_refute_task_contracts PRIVATE fast_refute_tasks)
target_compile_options(test_fast_refute_task_contracts PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME fast_refute_task_contracts COMMAND test_fast_refute_task_contracts
         "${FAST_REFUTE_ROOT}" "${FAST_REFUTE_ROOT}/experiment/task-contracts")
set_tests_properties(fast_refute_task_contracts PROPERTIES TIMEOUT 30 SKIP_RETURN_CODE 77)

add_executable(fast_refute_solver_peer ../../test/fast_refute/SolverPeer.cpp)
target_compile_features(fast_refute_solver_peer PRIVATE cxx_std_17)
add_executable(test_fast_refute_session ../../test/fast_refute/TestSession.cpp)
target_link_libraries(test_fast_refute_session PRIVATE fast_refute_core Threads::Threads)
add_test(NAME fast_refute_session COMMAND test_fast_refute_session
         $<TARGET_FILE:fast_refute_solver_peer>)
set_tests_properties(fast_refute_session PROPERTIES TIMEOUT 30)

add_executable(test_fast_refute_corpus ../../test/fast_refute/TestCorpus.cpp)
target_link_libraries(test_fast_refute_corpus PRIVATE fast_refute_tasks)
add_test(NAME fast_refute_corpus COMMAND test_fast_refute_corpus
         "${FAST_REFUTE_ROOT}" "${FAST_REFUTE_ROOT}/experiment/fast-refute-native-corpus")
set_tests_properties(fast_refute_corpus PROPERTIES TIMEOUT 120)

add_executable(test_fast_refute_cli ../../test/fast_refute/TestCli.cpp)
target_compile_features(test_fast_refute_cli PRIVATE cxx_std_17)
add_test(NAME fast_refute_cli COMMAND test_fast_refute_cli
         "${FAST_REFUTE_ROOT}" "${FAST_REFUTE_ROOT}/experiment/fast-refute-native-cli"
         $<TARGET_FILE:veval-fast-refute> $<TARGET_FILE:fast_refute_solver_peer>)
set_tests_properties(fast_refute_cli PROPERTIES TIMEOUT 30)

add_executable(test_fast_refute_task ../../test/fast_refute/TestTask.cpp)
target_compile_features(test_fast_refute_task PRIVATE cxx_std_17)
target_include_directories(test_fast_refute_task PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_compile_options(test_fast_refute_task PRIVATE -Wall -Wextra -Wpedantic)
option(FAST_REFUTE_TASK_TESTS "Register SBY task tests requiring OSS CAD Suite and a systemd user manager" OFF)
if(FAST_REFUTE_TASK_TESTS)
    add_test(NAME fast_refute_task COMMAND test_fast_refute_task
             "${FAST_REFUTE_ROOT}" $<TARGET_FILE:veval-fast-refute>
             "${FAST_REFUTE_ROOT}/experiment/sby-interface-tests")
    set_tests_properties(fast_refute_task PROPERTIES TIMEOUT 600 RUN_SERIAL TRUE)
endif()

# Explicit unit-scale timing experiment; not part of the regular regression.
add_executable(compare_fast_refute ../../test/fast_refute/CompareIncremental.cpp)
target_link_libraries(compare_fast_refute PRIVATE fast_refute_core)

if(APPLE)
    set_tests_properties(fast_refute_cli PROPERTIES DISABLED TRUE)
endif()
