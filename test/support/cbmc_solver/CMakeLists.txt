# Reference encoder used only by SVA semantic tests, never by tool binaries.
include(${CMAKE_CURRENT_SOURCE_DIR}/Sources.cmake)
add_library(cbmc_test_solver STATIC EXCLUDE_FROM_ALL ${CBMC_TEST_SOLVER_SOURCES})
target_include_directories(cbmc_test_solver PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR} ${CMAKE_CURRENT_SOURCE_DIR}/minisat)
target_compile_definitions(cbmc_test_solver PUBLIC HAVE_MINISAT2)
target_link_libraries(cbmc_test_solver PUBLIC hw_cbmc_frontend)
