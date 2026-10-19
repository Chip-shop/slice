cmake_minimum_required(VERSION 3.16)
if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(veval_fast_refute LANGUAGES CXX)
    enable_testing()
endif()
find_package(Threads REQUIRED)

add_library(fast_refute_core STATIC SExpr.cpp SolverSession.cpp Model.cpp Search.cpp)
target_compile_features(fast_refute_core PUBLIC cxx_std_17)
target_include_directories(fast_refute_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
target_compile_options(fast_refute_core PRIVATE -Wall -Wextra -Wpedantic)

add_executable(veval-fast-refute main.cpp)
target_link_libraries(veval-fast-refute PRIVATE fast_refute_core)

add_executable(fast_refute_solver_peer ../../test/fast_refute/SolverPeer.cpp)
target_compile_features(fast_refute_solver_peer PRIVATE cxx_std_17)
add_executable(test_fast_refute_session ../../test/fast_refute/TestSession.cpp)
target_link_libraries(test_fast_refute_session PRIVATE fast_refute_core Threads::Threads)
add_test(NAME fast_refute_session COMMAND test_fast_refute_session
         $<TARGET_FILE:fast_refute_solver_peer>)
set_tests_properties(fast_refute_session PROPERTIES TIMEOUT 30)

add_executable(test_fast_refute_corpus ../../test/fast_refute/TestCorpus.cpp)
target_link_libraries(test_fast_refute_corpus PRIVATE fast_refute_core)
get_filename_component(FAST_REFUTE_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
add_test(NAME fast_refute_corpus COMMAND test_fast_refute_corpus
         "${FAST_REFUTE_ROOT}" "${FAST_REFUTE_ROOT}/experiment/fast-refute-native-corpus")
set_tests_properties(fast_refute_corpus PROPERTIES TIMEOUT 120)

add_executable(test_fast_refute_cli ../../test/fast_refute/TestCli.cpp)
target_compile_features(test_fast_refute_cli PRIVATE cxx_std_17)
add_test(NAME fast_refute_cli COMMAND test_fast_refute_cli
         "${FAST_REFUTE_ROOT}" "${FAST_REFUTE_ROOT}/experiment/fast-refute-native-cli"
         $<TARGET_FILE:veval-fast-refute> $<TARGET_FILE:fast_refute_solver_peer>)
set_tests_properties(fast_refute_cli PROPERTIES TIMEOUT 30)

# Explicit unit-scale timing experiment; not part of the regular regression.
add_executable(compare_fast_refute ../../test/fast_refute/CompareIncremental.cpp)
target_link_libraries(compare_fast_refute PRIVATE fast_refute_core)
