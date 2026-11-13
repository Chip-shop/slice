# The veval build.
#
# Only src/ is built here. third_party/hw-cbmc keeps its own upstream make
# build, on purpose: not one upstream build file is modified, so the tree
# builds the way its own project says it does. Its SOURCES are locally
# patched -- every patch enumerated, with a standalone diff, in
# third_party/hw-cbmc/PROVENANCE.md -- which is why editing them means
# running that make first (see Agent.md): cmake links the prebuilt archives
# and will not recompile them. Build it once first:
#
#   make -C third_party/hw-cbmc/src -j"$(nproc)"
# (or `make build` from the repository root, which does both steps).
#
# This file then links against the libraries that produced.

cmake_minimum_required(VERSION 3.16)
project(veval CXX)
find_package(SQLite3 REQUIRED)
find_package(Threads REQUIRED)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

set(VEVAL_SRC ${CMAKE_CURRENT_SOURCE_DIR}/src)
set(HW_CBMC ${CMAKE_CURRENT_SOURCE_DIR}/third_party/hw-cbmc CACHE PATH
    "Built hw-cbmc dependency tree (may be shared read-only by worktrees)")
set(EBMC_SRC ${HW_CBMC}/src)
set(CBMC_SRC ${HW_CBMC}/lib/cbmc/src)
set(MINISAT ${HW_CBMC}/lib/cbmc/minisat-2.2.1)

if(NOT EXISTS ${EBMC_SRC}/verilog/verilog.a)
    message(FATAL_ERROR
        "The bundled hw-cbmc is not built: ${EBMC_SRC}/verilog/verilog.a is missing.\n"
        "Run `make build` from the repository root; it builds the bundled copy first.\n"
        "The copy in third_party/hw-cbmc carries local patches, so a separate\n"
        "hw-cbmc or CBMC installation cannot be used instead. By hand:\n"
        "  make -C third_party/hw-cbmc/src -j\"$(nproc)\"")
endif()

# The archives are prebuilt by hw-cbmc's own make and linked here as files;
# nothing below recompiles them. A patched source newer than its archive
# would therefore be linked stale, which once hid a printer patch for twelve
# days. Refuse to configure until the vendored tree has been rebuilt.
foreach(_dir verilog temporal-logic trans-netlist trans-word-level aiger btor smvlang vhdl new-ic3)
    file(GLOB _vendored_sources ${EBMC_SRC}/${_dir}/*.cpp ${EBMC_SRC}/${_dir}/*.h
         ${EBMC_SRC}/${_dir}/*.y ${EBMC_SRC}/${_dir}/*.l)
    foreach(_src ${_vendored_sources})
        if(${_src} IS_NEWER_THAN ${EBMC_SRC}/${_dir}/${_dir}.a)
            message(FATAL_ERROR
                "${_src} is newer than ${EBMC_SRC}/${_dir}/${_dir}.a: the vendored "
                "hw-cbmc tree must be rebuilt first:\n"
                "  make -C third_party/hw-cbmc/src -j\"$(nproc)\"")
        endif()
    endforeach()
endforeach()
file(GLOB _vendored_sources ${EBMC_SRC}/ebmc/*.cpp ${EBMC_SRC}/ebmc/*.h ${EBMC_SRC}/ebmc/cegar/*.cpp ${EBMC_SRC}/ebmc/cegar/*.h)
foreach(_src ${_vendored_sources})
    if(${_src} IS_NEWER_THAN ${EBMC_SRC}/ebmc/ebmc)
        message(FATAL_ERROR
            "${_src} is newer than the vendored ebmc binary: rebuild the vendored tree first:\n"
            "  make -C third_party/hw-cbmc/src -j\"$(nproc)\"")
    endif()
endforeach()
unset(_vendored_sources)

# --- the vendored engine, as one usage requirement --------------------------
# LOCAL_IREP_IDS is load-bearing: hw-cbmc adds its own irep ids to CBMC's
# table through it, and a translation unit compiled without it will disagree
# with the libraries about what ID_verilog_module_instance is.
add_library(ebmc_engine INTERFACE)
target_include_directories(ebmc_engine INTERFACE
    ${EBMC_SRC} ${CBMC_SRC} ${MINISAT})
target_compile_definitions(ebmc_engine INTERFACE
    HAVE_MINISAT2 "LOCAL_IREP_IDS=<hw_cbmc_irep_ids.h>")

# Everything of ebmc except its own entry point.
file(GLOB EBMC_OBJECTS ${EBMC_SRC}/ebmc/*.o ${EBMC_SRC}/ebmc/cegar/*.o)
list(REMOVE_ITEM EBMC_OBJECTS ${EBMC_SRC}/ebmc/main.o)

# The archives are mutually recursive, so they need a link group.
set(EBMC_ARCHIVES
    ${EBMC_OBJECTS}
    ${EBMC_SRC}/temporal-logic/temporal-logic.a
    ${EBMC_SRC}/trans-netlist/trans-netlist.a
    ${EBMC_SRC}/trans-word-level/trans-word-level.a
    ${EBMC_SRC}/aiger/aiger.a
    ${EBMC_SRC}/btor/btor.a
    ${EBMC_SRC}/smvlang/smvlang.a
    ${EBMC_SRC}/verilog/verilog.a
    ${EBMC_SRC}/vhdl/vhdl.a
    ${EBMC_SRC}/new-ic3/new-ic3.a
    ${EBMC_SRC}/ic3/libic3.a
    ${EBMC_SRC}/ic3/minisat/build/release/lib/libminisat.a
    ${CBMC_SRC}/solvers/solvers.a
    ${CBMC_SRC}/langapi/langapi.a
    ${CBMC_SRC}/goto-programs/xml_expr.o
    ${CBMC_SRC}/json/json.a
    ${CBMC_SRC}/util/util.a
    ${CBMC_SRC}/big-int/big-int.a)
if(APPLE)
    foreach(archive IN LISTS EBMC_ARCHIVES)
        if(archive MATCHES "\\.a$")
            target_link_libraries(ebmc_engine INTERFACE "-Wl,-force_load,${archive}")
        else()
            target_link_libraries(ebmc_engine INTERFACE "${archive}")
        endif()
    endforeach()
else()
    target_link_libraries(ebmc_engine INTERFACE -Wl,--start-group ${EBMC_ARCHIVES} -Wl,--end-group)
endif()

# --- one library per role ---------------------------------------------------
add_library(veval_frontend STATIC
    ${VEVAL_SRC}/frontend/ElaboratedDesign.cpp
    ${VEVAL_SRC}/frontend/TypedPrint.cpp
    ${VEVAL_SRC}/frontend/InstanceHarness.cpp
    ${VEVAL_SRC}/frontend/FreeDontCare.cpp)
target_link_libraries(veval_frontend PUBLIC ebmc_engine)
target_include_directories(veval_frontend PUBLIC ${VEVAL_SRC})

add_library(veval_automaton STATIC ${VEVAL_SRC}/automaton/BuechiMonitor.cpp
    ${VEVAL_SRC}/automaton/LocalMonitor.cpp
    ${VEVAL_SRC}/automaton/Sampling.cpp
    ${VEVAL_SRC}/automaton/SafetyMonitor.cpp)
target_link_libraries(veval_automaton PUBLIC veval_frontend)

add_library(veval_transport STATIC
    ${VEVAL_SRC}/symbolic/FieldLowering.cpp
    ${VEVAL_SRC}/symbolic/SymbolicEvaluator.cpp
    ${VEVAL_SRC}/transport/Certificate.cpp
    ${VEVAL_SRC}/transport/ConnectionMap.cpp
    ${VEVAL_SRC}/transport/Discharge.cpp
    ${VEVAL_SRC}/transport/SymbolicEval.cpp
    ${VEVAL_SRC}/transport/ModuleSpec.cpp
    ${VEVAL_SRC}/transport/Landing.cpp
    ${VEVAL_SRC}/transport/PropertyTransport.cpp
    ${VEVAL_SRC}/transport/Reach.cpp
    ${VEVAL_SRC}/transport/ReachReport.cpp
    ${VEVAL_SRC}/transport/GraphExport.cpp)
target_link_libraries(veval_transport PUBLIC veval_frontend veval_automaton Threads::Threads)

# Shared linear JSON parser; proof ledgers do not depend on the qualification database.
add_library(veval_json STATIC ${VEVAL_SRC}/qualify/Json.cpp)
target_link_libraries(veval_json PUBLIC ebmc_engine)
target_include_directories(veval_json PUBLIC ${VEVAL_SRC})

# Native campaign measurements; no whole-result JSON columns.
add_executable(consflow_experiment_store ${VEVAL_SRC}/experiment/Store.cpp)
add_executable(consflow_adaptive_pool ${VEVAL_SRC}/experiment/AdaptivePool.cpp)
target_link_libraries(consflow_adaptive_pool PRIVATE ${SQLite3_LIBRARIES})
target_include_directories(consflow_adaptive_pool PRIVATE ${SQLite3_INCLUDE_DIRS})
target_link_libraries(consflow_experiment_store PRIVATE veval_json ${SQLite3_LIBRARIES})
target_include_directories(consflow_experiment_store PRIVATE ${SQLite3_INCLUDE_DIRS})

# Isolate.cpp lives under evaluate/ and is built here: running one attempt in
# a forked child with a clock and a memory cap is a proving concern, and the
# product's --prove pass needs it as much as `evaluate' does. Moving the file
# would rename its namespace and every caller with it; building it in the
# library that needs it lowest costs nothing and keeps the dependency going
# one way (evaluate -> prove -> transport).
add_library(veval_prove STATIC
    ${VEVAL_SRC}/prove/Environment.cpp
    ${VEVAL_SRC}/prove/MonitorProof.cpp
    ${VEVAL_SRC}/prove/CompletionCone.cpp
    ${VEVAL_SRC}/prove/ProductProof.cpp
    ${VEVAL_SRC}/prove/ResultWriter.cpp
    ${VEVAL_SRC}/prove/PremiseValidation.cpp
    ${VEVAL_SRC}/prove/Redemption.cpp
    # The sby engine adapter. It drives an OUTSIDE process, so it links
    # nothing new; it lives beside ProductProof because it answers the same
    # question about the same landings, one budget later.
    ${VEVAL_SRC}/prove/SbyEngine.cpp
    ${VEVAL_SRC}/prove/SbyAdapterProcess.cpp
    ${VEVAL_SRC}/evaluate/Isolate.cpp)
target_link_libraries(veval_prove PUBLIC veval_frontend veval_automaton
                                         veval_transport veval_json)

add_library(veval_evaluate STATIC
    ${VEVAL_SRC}/evaluate/Evaluation.cpp)
target_link_libraries(veval_evaluate PUBLIC veval_transport veval_prove)

# --- executables ------------------------------------------------------------
add_library(veval_qualification STATIC
    ${VEVAL_SRC}/qualify/Database.cpp
    ${VEVAL_SRC}/qualify/Guarantee.cpp
    ${VEVAL_SRC}/qualify/Product.cpp
    ${VEVAL_SRC}/qualify/Source.cpp
    ${VEVAL_SRC}/qualify/Field.cpp
    ${VEVAL_SRC}/qualify/Legacy.cpp
    ${VEVAL_SRC}/qualify/ReplayRules.cpp
    ${VEVAL_SRC}/qualify/Ledger.cpp
    ${VEVAL_SRC}/qualify/ProofGraph.cpp)
target_link_libraries(veval_qualification PUBLIC ebmc_engine veval_json ${SQLite3_LIBRARIES})
target_include_directories(veval_qualification PUBLIC ${SQLite3_INCLUDE_DIRS})
target_include_directories(veval_qualification PUBLIC ${VEVAL_SRC})
add_executable(consflow_qualify ${VEVAL_SRC}/qualify/Qualification.cpp)
target_link_libraries(consflow_qualify PRIVATE veval_qualification)
find_package(OpenSSL REQUIRED COMPONENTS Crypto)
add_library(veval_runtime STATIC ${VEVAL_SRC}/runtime/Support.cpp
    ${VEVAL_SRC}/runtime/Process.cpp ${VEVAL_SRC}/runtime/SbyEncoding.cpp
    ${VEVAL_SRC}/runtime/Sby.cpp ${VEVAL_SRC}/runtime/Contract.cpp)
target_link_libraries(veval_runtime PUBLIC veval_qualification OpenSSL::Crypto)
add_executable(consflow_jobs ${VEVAL_SRC}/runtime/Jobs.cpp ${VEVAL_SRC}/runtime/Environment.cpp)
target_link_libraries(consflow_jobs PRIVATE veval_runtime)
add_executable(consflow_sby ${VEVAL_SRC}/runtime/SbyMain.cpp)
target_link_libraries(consflow_sby PRIVATE veval_runtime)
add_executable(consflow_engine ${VEVAL_SRC}/runtime/Adapter.cpp)
target_link_libraries(consflow_engine PRIVATE veval_runtime)
add_executable(consflow_constants ${VEVAL_SRC}/runtime/Constants.cpp)
target_link_libraries(consflow_constants PRIVATE veval_runtime ebmc_engine)
add_executable(consflow_process ${VEVAL_SRC}/runtime/ProcessMain.cpp)
target_link_libraries(consflow_process PRIVATE veval_runtime)
add_executable(consflow_batch ${VEVAL_SRC}/runtime/Batch.cpp ${VEVAL_SRC}/runtime/Pool.cpp)
target_link_libraries(consflow_batch PRIVATE veval_runtime)
target_compile_definitions(consflow_batch PRIVATE VEVAL_RUNTIME_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
add_executable(consflow_table ${VEVAL_SRC}/runtime/Table.cpp)
target_link_libraries(consflow_table PRIVATE veval_runtime)
target_compile_definitions(consflow_engine PRIVATE VEVAL_RUNTIME_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
add_executable(consflow_replay ${VEVAL_SRC}/qualify/Replay.cpp)
target_link_libraries(consflow_replay PRIVATE veval_qualification)
if(APPLE)
    target_link_libraries(consflow_replay PRIVATE veval_runtime)
endif()
add_executable(consflow_root_readback ${VEVAL_SRC}/qualify/RootReadback.cpp)
target_link_libraries(consflow_root_readback PRIVATE veval_qualification veval_transport)
add_dependencies(consflow_qualify consflow_root_readback)
add_executable(consflow_refresh_roots ${VEVAL_SRC}/qualify/Refresh.cpp)
target_link_libraries(consflow_refresh_roots PRIVATE veval_qualification)
add_executable(test_qualification test/TestQualification.cpp)
target_link_libraries(test_qualification PRIVATE veval_qualification)
add_dependencies(test_qualification consflow_qualify)
add_executable(test_root_readback test/TestRootReadback.cpp)
target_link_libraries(test_root_readback PRIVATE veval_qualification)
add_dependencies(test_root_readback consflow_root_readback)

add_library(veval_cli STATIC
    ${VEVAL_SRC}/Config.cpp
    ${VEVAL_SRC}/qualify/Export.cpp
    ${VEVAL_SRC}/cli/Invocation.cpp
    ${VEVAL_SRC}/cli/Usage.cpp
    ${VEVAL_SRC}/cli/CommandSupport.cpp
    ${VEVAL_SRC}/cli/InspectCommands.cpp
    ${VEVAL_SRC}/cli/RunMetadata.cpp
    ${VEVAL_SRC}/cli/SymEvalCommands.cpp
    ${VEVAL_SRC}/cli/SymEvalProvenance.cpp
    ${VEVAL_SRC}/cli/TransportCommand.cpp
    ${VEVAL_SRC}/cli/TransportOutput.cpp
    ${VEVAL_SRC}/cli/VerificationCommands.cpp)
target_link_libraries(veval_cli PUBLIC
    veval_transport veval_automaton veval_prove veval_evaluate veval_qualification veval_runtime)
add_executable(veval ${VEVAL_SRC}/main.cpp)
add_dependencies(veval consflow_jobs consflow_engine consflow_sby consflow_constants consflow_process)
add_dependencies(veval consflow_experiment_store)
target_link_libraries(veval PRIVATE veval_cli)

# Large elaborated designs allocate many small immutable expression nodes.
# Opt in explicitly; only the veval executable uses this allocator. In
# particular, do not preload it into external solvers or Yosys plugins.
option(VEVAL_USE_JEMALLOC "Link veval with jemalloc for large designs" OFF)
if(VEVAL_USE_JEMALLOC)
    find_library(VEVAL_JEMALLOC_LIBRARY NAMES jemalloc)
    if(NOT VEVAL_JEMALLOC_LIBRARY)
        message(FATAL_ERROR "VEVAL_USE_JEMALLOC requires libjemalloc (development package)")
    endif()
    target_link_libraries(veval PRIVATE ${VEVAL_JEMALLOC_LIBRARY})
endif()

# --- the smt2_convt reuse probe ---------------------------------------------
#
# An INVESTIGATION for SPEC-generation-baseline D1: can CBMC's converter
# encode the shapes the bit-field task will need. It is built, and it is
# deliberately NOT given an `add_test': `make test' asks a fixed set of
# questions, this asks a new one, and it belongs to `make devcheck'.
add_executable(smt2_probe ${VEVAL_SRC}/symbolic/smt2_probe.cpp)
target_link_libraries(smt2_probe PRIVATE veval_transport)
target_include_directories(smt2_probe PRIVATE ${VEVAL_SRC})

# Re-elaborated original R versus actual supplied printed APs, for devcheck.
add_executable(field_query_probe ${VEVAL_SRC}/symbolic/field_query_probe.cpp)
target_link_libraries(field_query_probe PRIVATE veval_transport)
target_include_directories(field_query_probe PRIVATE ${VEVAL_SRC})

# --- tests ------------------------------------------------------------------
enable_testing()
add_executable(cli_invocation_check test/tools/cli_invocation_check.cpp)
target_link_libraries(cli_invocation_check PRIVATE veval_cli)
add_test(NAME cli_invocation COMMAND cli_invocation_check
    "${CMAKE_SOURCE_DIR}/experiment/cli-invocation")
set_tests_properties(cli_invocation PROPERTIES TIMEOUT 30)
add_subdirectory(src/fast_refute)
add_library(veval_check_driver STATIC
    ${VEVAL_SRC}/check/Lowering.cpp
    src/check/Support.cpp src/check/Process.cpp src/check/Input.cpp
    src/check/Source.cpp src/check/Run.cpp src/check/Workflow.cpp src/check/Journal.cpp src/check/Report.cpp
    src/check/Guarantee.cpp src/check/Reuse.cpp src/check/ReuseReport.cpp)
target_link_libraries(veval_check_driver PUBLIC veval_qualification veval_transport fast_refute_tasks veval_runtime)
target_compile_definitions(veval_check_driver PRIVATE VEVAL_CHECK_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_options(veval_check_driver PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(veval PRIVATE veval_check_driver)
add_executable(consflow_check ${VEVAL_SRC}/runtime/CheckBundle.cpp)
target_link_libraries(consflow_check PRIVATE veval_check_driver veval_runtime)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    add_executable(test_native_check_process test/check/NativeProcess.cpp)
    target_link_libraries(test_native_check_process PRIVATE veval_check_driver)
    add_test(NAME native_check_process COMMAND test_native_check_process
        ${CMAKE_BINARY_DIR}/test-output/native-check-process)
    set_tests_properties(native_check_process PROPERTIES TIMEOUT 30)
endif()
add_dependencies(veval consflow_qualify consflow_replay)
add_executable(test_veval_check test/check/Check.cpp test/check/Reuse.cpp)
target_link_libraries(test_veval_check PRIVATE veval_check_driver veval_transport)
add_dependencies(test_veval_check veval)
add_test(NAME veval_check COMMAND test_veval_check "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-tests")
set_tests_properties(veval_check PROPERTIES TIMEOUT 1800 SKIP_RETURN_CODE 77)
add_executable(test_veval_check_strategy test/check/Strategy.cpp)
target_link_libraries(test_veval_check_strategy PRIVATE veval_check_driver)
add_dependencies(test_veval_check_strategy veval)
add_test(NAME veval_check_strategy COMMAND test_veval_check_strategy "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-strategy-tests")
set_tests_properties(veval_check_strategy PROPERTIES TIMEOUT 1200 SKIP_RETURN_CODE 77)
add_executable(test_veval_check_clock_events test/check/ClockEvents.cpp)
target_link_libraries(test_veval_check_clock_events PRIVATE veval_check_driver)
add_dependencies(test_veval_check_clock_events veval consflow_root_readback)
add_test(NAME veval_check_clock_events COMMAND test_veval_check_clock_events "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-clock-events-tests")
set_tests_properties(veval_check_clock_events PROPERTIES TIMEOUT 1200 SKIP_RETURN_CODE 77)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    # Ordinary verification must work without a login session/user manager.
    set_tests_properties(veval_check veval_check_strategy veval_check_clock_events
        PROPERTIES ENVIRONMENT "DBUS_SESSION_BUS_ADDRESS=unix:path=/nonexistent-veval-test-bus")
endif()
find_package(Python3 COMPONENTS Interpreter QUIET)
if(NOT Python3_Interpreter_FOUND)
    message(STATUS "Python3 not found: native targets remain buildable; Python tests will report the missing dependency")
endif()
function(veval_add_missing_test name dependency)
    add_test(NAME ${name} COMMAND ${CMAKE_COMMAND}
        "-DVEVAL_MISSING_TEST=${name}"
        "-DVEVAL_MISSING_DEPENDENCY=${dependency}"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/test/RequireTestDependency.cmake")
endfunction()
add_test(NAME native_runtime COMMAND bash
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_runtime_check.sh
    ${CMAKE_CURRENT_BINARY_DIR})
set_tests_properties(native_runtime PROPERTIES TIMEOUT 300)
function(veval_add_python_test name)
    if(Python3_Interpreter_FOUND)
        add_test(NAME ${name} COMMAND ${Python3_EXECUTABLE} ${ARGN})
    else()
        # Keep the test inventory honest instead of silently reporting fewer passes.
        veval_add_missing_test(${name} "a Python3 interpreter")
    endif()
endfunction()
veval_add_python_test(root_sampling ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/root_sampling_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR})
set_tests_properties(root_sampling PROPERTIES TIMEOUT 120)
veval_add_python_test(native_sby_cancellation
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_sby_cancel_check.py --build ${CMAKE_CURRENT_BINARY_DIR})
set_tests_properties(native_sby_cancellation PROPERTIES TIMEOUT 45)
veval_add_python_test(tier2_notes ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/tier2_notes_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR})
set_tests_properties(tier2_notes PROPERTIES TIMEOUT 180)
veval_add_python_test(jobs_store ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/jobs_store_check.py
    $<TARGET_FILE:veval> $<TARGET_FILE:consflow_jobs> ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/jobs-store-tests)
set_tests_properties(jobs_store PROPERTIES TIMEOUT 180)
veval_add_python_test(transport_log_format ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/log_format_check.py
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/log-format-tests)
set_tests_properties(transport_log_format PROPERTIES TIMEOUT 240)
veval_add_python_test(lowering_bundle ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/bundle_check.py
    $<TARGET_FILE:veval> $<TARGET_FILE:consflow_check> ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/bundle-tests)
set_tests_properties(lowering_bundle PROPERTIES TIMEOUT 600)
# The HWMCC route of evaluate.sh: cgroup Jobs in per-Job containers, and replay
# from their measured Results. Skipped (77) without podman or a user systemd.
veval_add_python_test(hwmcc_route ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/hwmcc_replay_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR})
if(TEST hwmcc_route)
    set_tests_properties(hwmcc_route PROPERTIES TIMEOUT 1800 SKIP_RETURN_CODE 77)
endif()
add_executable(sby_process_lifecycle_check test/tools/sby_process_lifecycle_check.cpp)
target_link_libraries(sby_process_lifecycle_check PRIVATE veval_prove)
add_test(NAME sby_process_lifecycle COMMAND sby_process_lifecycle_check)
veval_add_python_test(sby_process_supervision
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sby_process_supervision_check.py)
veval_add_python_test(streaming_receipt
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/streaming_receipt_check.py)

add_executable(test_sby_prelude test/TestSbyPrelude.cpp)
target_link_libraries(test_sby_prelude PRIVATE veval_runtime)
add_test(NAME sby_prelude COMMAND test_sby_prelude)

add_executable(test_sby_point_window test/TestSbyPointWindow.cpp)
target_link_libraries(test_sby_point_window PRIVATE veval_runtime)
add_test(NAME sby_point_window COMMAND test_sby_point_window)

add_executable(test_json_escape test/TestJsonEscape.cpp)
target_include_directories(test_json_escape PRIVATE ${VEVAL_SRC})
add_test(NAME json_escape COMMAND test_json_escape)
veval_add_python_test(json_escape_roundtrip
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/json_escape_check.py $<TARGET_FILE:test_json_escape>)

add_executable(test_isolate test/TestIsolate.cpp ${VEVAL_SRC}/evaluate/Isolate.cpp)
target_include_directories(test_isolate PRIVATE ${VEVAL_SRC} ${EBMC_SRC} ${CBMC_SRC})
target_compile_definitions(test_isolate PRIVATE "LOCAL_IREP_IDS=<hw_cbmc_irep_ids.h>")
target_link_libraries(test_isolate PRIVATE ${CBMC_SRC}/util/util.a ${CBMC_SRC}/big-int/big-int.a)
add_test(NAME isolate COMMAND test_isolate)

add_executable(test_run_capture test/TestRunCapture.cpp)
target_include_directories(test_run_capture PRIVATE ${CBMC_SRC})
target_link_libraries(test_run_capture PRIVATE ${CBMC_SRC}/util/util.a ${CBMC_SRC}/big-int/big-int.a)
add_test(NAME run_capture COMMAND test_run_capture)

add_executable(test_process_group test/TestProcessGroup.cpp)
target_include_directories(test_process_group PRIVATE ${VEVAL_SRC})
add_test(NAME process_group COMMAND test_process_group)
add_executable(test_process_session test/TestProcessSession.cpp)
target_include_directories(test_process_session PRIVATE ${VEVAL_SRC})
add_test(NAME process_session COMMAND test_process_session)

add_executable(test_group_receipt test/TestGroupReceipt.cpp)
target_include_directories(test_group_receipt PRIVATE ${VEVAL_SRC})
add_test(NAME group_receipt COMMAND test_group_receipt)

add_executable(test_atomic_output test/TestAtomicOutput.cpp)
target_include_directories(test_atomic_output PRIVATE ${VEVAL_SRC})
add_test(NAME atomic_output COMMAND test_atomic_output)
add_executable(test_atomic_output_batch test/TestAtomicOutputBatch.cpp)
target_include_directories(test_atomic_output_batch PRIVATE ${VEVAL_SRC})
target_link_options(test_atomic_output_batch PRIVATE -Wl,--wrap=fsync -Wl,--wrap=syncfs)
add_test(NAME atomic_output_batch COMMAND test_atomic_output_batch)
add_executable(test_display_name test/TestDisplayName.cpp)
target_link_libraries(test_display_name PRIVATE veval_frontend)
add_test(NAME display_name COMMAND test_display_name)
add_executable(test_frontend_sharing test/TestFrontendSharing.cpp)
target_link_libraries(test_frontend_sharing PRIVATE veval_automaton)
add_test(NAME frontend_sharing COMMAND test_frontend_sharing
    ${CMAKE_CURRENT_BINARY_DIR}/test-output/frontend-sharing)
set_tests_properties(frontend_sharing PROPERTIES TIMEOUT 30)
set_tests_properties(sby_process_lifecycle sby_process_supervision json_escape
    json_escape_roundtrip streaming_receipt isolate process_group process_session group_receipt atomic_output
    PROPERTIES TIMEOUT 20)

add_test(NAME qualification COMMAND test_qualification
    ${CMAKE_CURRENT_SOURCE_DIR}/test/qualify $<TARGET_FILE:consflow_qualify>)

add_executable(test_adaptive_pool test/TestAdaptivePool.cpp)
target_include_directories(test_adaptive_pool PRIVATE ${VEVAL_SRC})
add_test(NAME adaptive_pool_policy COMMAND test_adaptive_pool)

# Exact negative-only tie-component prefilter against the original BFS.
add_executable(test_field_products ${VEVAL_SRC}/symbolic/test_field_products.cpp)
target_link_libraries(test_field_products PRIVATE veval_transport)
add_test(NAME field_products COMMAND test_field_products)

add_executable(test_field_boundary ${VEVAL_SRC}/symbolic/test_field_boundary.cpp)
target_link_libraries(test_field_boundary PRIVATE veval_transport)
add_test(NAME field_boundary COMMAND test_field_boundary)

veval_add_python_test(sampled_field
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sampled_field_check.py
    $<TARGET_FILE:veval>
    ${CMAKE_CURRENT_SOURCE_DIR}/test/corpora/generation-field/sampled_field_case.sv
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(sampled_field PROPERTIES TIMEOUT 60)

veval_add_python_test(frontend_storage
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/frontend_storage_check.py
    $<TARGET_FILE:veval> $<TARGET_FILE:test_qualification>
    ${CMAKE_CURRENT_SOURCE_DIR}/test/corpora/generation-field/sampled_field_case.sv
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(frontend_storage PROPERTIES TIMEOUT 120)

add_executable(test_connection_map
    ${VEVAL_SRC}/transport/test_connection_map.cpp)
target_link_libraries(test_connection_map PRIVATE veval_transport)
add_test(NAME connection_map COMMAND test_connection_map)

add_executable(test_property_transport
    ${VEVAL_SRC}/transport/test_property_transport.cpp)
target_link_libraries(test_property_transport PRIVATE veval_transport)
# Needs Spot's ltl2tgba on PATH to build a monitor at all.
add_test(NAME property_transport COMMAND test_property_transport)

add_executable(landing_admission_check test/tools/landing_admission_check.cpp)
target_link_libraries(landing_admission_check PRIVATE veval_transport veval_json)
add_dependencies(landing_admission_check veval)
add_test(NAME landing_admission COMMAND landing_admission_check
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}/test/tools
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(landing_admission PROPERTIES TIMEOUT 60)

add_executable(test_evaluation test/TestEvaluation.cpp)
target_link_libraries(test_evaluation PRIVATE veval_evaluate veval_json)
add_dependencies(test_evaluation veval)
add_test(NAME evaluation COMMAND test_evaluation
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}/test/tools
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(evaluation PROPERTIES TIMEOUT 60)

add_executable(test_free_dont_care
    ${VEVAL_SRC}/frontend/test_free_dont_care.cpp
    ${VEVAL_SRC}/frontend/FreeDontCare.cpp)
target_include_directories(test_free_dont_care PRIVATE ${VEVAL_SRC})
add_test(NAME free_dont_care COMMAND test_free_dont_care)

add_executable(test_monitor_proof ${VEVAL_SRC}/prove/test_monitor_proof.cpp)
target_link_libraries(test_monitor_proof PRIVATE veval_transport veval_prove)
add_test(NAME monitor_proof COMMAND test_monitor_proof)

add_executable(test_sequence_boundary test/TestSequenceBoundary.cpp)
target_link_libraries(test_sequence_boundary PRIVATE veval_frontend)
add_test(NAME sequence_boundary COMMAND test_sequence_boundary
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_crosscheck/sequence_ops.sv
    ${HW_CBMC}/regression/verilog/SVA/pending_within1.sv)

add_executable(consflow_sva_crosscheck test/tools/sva_crosscheck.cpp)
target_link_libraries(consflow_sva_crosscheck PRIVATE veval_runtime)
add_test(NAME sva_crosscheck COMMAND consflow_sva_crosscheck
    $<TARGET_FILE:veval> ${EBMC_SRC}/ebmc/ebmc
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_crosscheck
    ${CMAKE_CURRENT_BINARY_DIR}/test-output/sva-crosscheck 6)
set_tests_properties(sva_crosscheck PROPERTIES TIMEOUT 180)

add_executable(test_result_writer ${VEVAL_SRC}/prove/test_result_writer.cpp)
target_link_libraries(test_result_writer PRIVATE veval_prove veval_transport)

add_executable(test_verdict_json_roundtrip test/TestVerdictJsonRoundtrip.cpp)
target_link_libraries(test_verdict_json_roundtrip PRIVATE veval_prove veval_transport)
add_test(NAME verdict_json_roundtrip COMMAND test_verdict_json_roundtrip)

# The broken-transport fixture for the premise validation: hand-built at the
# validation layer's input format (the transports vector), because the
# transport machinery refuses to create a copy whose claim does not follow --
# see the file's own header.
add_executable(test_premise_validation
    ${VEVAL_SRC}/prove/test_premise_validation.cpp)
target_link_libraries(test_premise_validation PRIVATE veval_transport
                                                      veval_prove)
add_test(NAME premise_validation COMMAND test_premise_validation)

add_executable(test_coral_cast_print ${VEVAL_SRC}/frontend/test_coral_cast_print.cpp)
target_link_libraries(test_coral_cast_print PRIVATE ebmc_engine)
add_test(NAME coral_cast_print COMMAND test_coral_cast_print)

# Exact identifier boundary for the legacy SBY orchestration shell.
add_executable(consflow_yosys_identifier ${VEVAL_SRC}/qualify/YosysIdentifier.cpp)
add_dependencies(veval consflow_yosys_identifier)
add_executable(consflow_sva_monitor ${VEVAL_SRC}/frontend/SvaMonitor.cpp)
target_link_libraries(consflow_sva_monitor PRIVATE veval_automaton)
add_dependencies(veval consflow_sva_monitor)

add_executable(test_safety_monitors test/TestSafetyMonitors.cpp)
add_executable(test_local_monitors test/TestLocalMonitors.cpp)
target_link_libraries(test_local_monitors PRIVATE veval_automaton)
add_test(NAME local_monitors COMMAND test_local_monitors ${CMAKE_CURRENT_SOURCE_DIR}/test/corpora/sva-language)
set_tests_properties(local_monitors PROPERTIES TIMEOUT 120)
add_executable(test_local_repetitions test/TestLocalRepetitions.cpp)
target_link_libraries(test_local_repetitions PRIVATE veval_automaton)
add_test(NAME local_repetitions COMMAND test_local_repetitions ${CMAKE_CURRENT_BINARY_DIR}/test-output/local-repetitions)
set_tests_properties(local_repetitions PROPERTIES TIMEOUT 240)
veval_add_python_test(sva_language ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_language_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/sva-language-test)
set_tests_properties(sva_language PROPERTIES TIMEOUT 300)
veval_add_python_test(tieoff_sampled_function ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/tieoff_sampled_function_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/tieoff-sampled-function-test)
set_tests_properties(tieoff_sampled_function PROPERTIES TIMEOUT 300)
veval_add_python_test(unary_cast ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/unary_cast_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/unary-cast-test)
set_tests_properties(unary_cast PROPERTIES TIMEOUT 300)
veval_add_python_test(concat_width ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/concat_width_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/concat-width-test)
set_tests_properties(concat_width PROPERTIES TIMEOUT 300)
veval_add_python_test(local_repeat_pipeline ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/local_repeat_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/local-repeat-test)
set_tests_properties(local_repeat_pipeline PROPERTIES TIMEOUT 180)
veval_add_python_test(environment_mark ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/environment_mark_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/environment-mark-test)
set_tests_properties(environment_mark PROPERTIES TIMEOUT 180)
veval_add_python_test(abort_fixed_delay ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/abort_fixed_delay_check.py
    --build ${CMAKE_CURRENT_BINARY_DIR} --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/abort-fixed-delay-test)
set_tests_properties(abort_fixed_delay PROPERTIES TIMEOUT 300)
target_link_libraries(test_safety_monitors PRIVATE veval_prove)
add_dependencies(test_safety_monitors consflow_sva_monitor)
add_test(NAME safety_monitors COMMAND test_safety_monitors
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools $<TARGET_FILE:consflow_sva_monitor>
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(safety_monitors PROPERTIES TIMEOUT 60)
add_executable(consflow_array_observation ${VEVAL_SRC}/qualify/ArrayObservation.cpp)
target_link_libraries(consflow_array_observation PRIVATE veval_qualification)
add_dependencies(veval consflow_array_observation)
add_executable(test_array_typed_print test/TestArrayTypedPrint.cpp)
target_link_libraries(test_array_typed_print PRIVATE veval_frontend)
add_executable(test_typed_constants test/TestTypedConstants.cpp)
target_link_libraries(test_typed_constants PRIVATE veval_frontend)
add_test(NAME typed_constants COMMAND test_typed_constants
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/typed-constants-test)
set_tests_properties(typed_constants PROPERTIES TIMEOUT 30)
add_executable(consflow_live_trace ${VEVAL_SRC}/qualify/LiveTrace.cpp)
add_dependencies(veval consflow_live_trace)
find_program(VEVAL_YOSYS_CONFIG yosys-config
    PATHS "$ENV{HOME}/.local/oss-cad-suite/bin")
if(VEVAL_YOSYS_CONFIG)
    execute_process(COMMAND "${VEVAL_YOSYS_CONFIG}" --datdir
        OUTPUT_VARIABLE VEVAL_YOSYS_DATDIR OUTPUT_STRIP_TRAILING_WHITESPACE
        RESULT_VARIABLE VEVAL_YOSYS_CONFIG_STATUS)
    if(NOT VEVAL_YOSYS_CONFIG_STATUS EQUAL 0)
        message(FATAL_ERROR "Cannot query ${VEVAL_YOSYS_CONFIG} --datdir. Use yosys-config from the Yosys installation that will run veval's plugins.")
    endif()
endif()
find_path(VEVAL_YOSYS_INCLUDE kernel/yosys.h
    HINTS "${VEVAL_YOSYS_DATDIR}/include" "$ENV{HOME}/.local/oss-cad-suite/share/yosys/include")
if(NOT VEVAL_YOSYS_INCLUDE OR NOT EXISTS "${VEVAL_YOSYS_INCLUDE}/kernel/yosys.h")
    message(FATAL_ERROR
        "Yosys development headers are required to build veval's runtime plugins. "
        "Install the development headers matching your Yosys executable and put yosys-config on PATH, "
        "or configure with -DVEVAL_YOSYS_INCLUDE=/path/to/yosys/include. "
        "A Yosys executable alone is not enough; no complete veval build was produced.")
endif()
message(STATUS "Yosys plugin headers: ${VEVAL_YOSYS_INCLUDE}")
if(VEVAL_YOSYS_INCLUDE)
    add_library(consflow_observation MODULE ${VEVAL_SRC}/yosys/Observation.cpp)
    target_include_directories(consflow_observation PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_observation PRIVATE _YOSYS_)
    set_target_properties(consflow_observation PROPERTIES PREFIX "")
    add_dependencies(veval consflow_observation)
    add_library(consflow_live2safety MODULE ${VEVAL_SRC}/yosys/LiveToSafety.cpp)
    target_include_directories(consflow_live2safety PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_live2safety PRIVATE _YOSYS_)
    set_target_properties(consflow_live2safety PROPERTIES PREFIX "")
    add_dependencies(veval consflow_live2safety)
    add_library(consflow_context MODULE ${VEVAL_SRC}/yosys/ModuleContext.cpp)
    target_include_directories(consflow_context PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_context PRIVATE _YOSYS_)
    set_target_properties(consflow_context PROPERTIES PREFIX "")
    add_dependencies(veval consflow_context)
    add_library(consflow_environment MODULE ${VEVAL_SRC}/yosys/Environment.cpp)
    target_include_directories(consflow_environment PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_environment PRIVATE _YOSYS_)
    set_target_properties(consflow_environment PROPERTIES PREFIX "")
    add_dependencies(consflow_jobs consflow_environment)
    add_library(consflow_relations MODULE ${VEVAL_SRC}/yosys/Relations.cpp)
    target_include_directories(consflow_relations PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_relations PRIVATE _YOSYS_)
    set_target_properties(consflow_relations PROPERTIES PREFIX "")
    add_dependencies(veval consflow_relations)
    # The C++20 requirement arrived before the Twine API. Check the selected
    # headers so older Linux Yosys installations can still build with C++17.
    set(VEVAL_YOSYS_REQUIRES_CXX20 "")
    if(EXISTS "${VEVAL_YOSYS_INCLUDE}/kernel/yosys_common.h")
        file(STRINGS "${VEVAL_YOSYS_INCLUDE}/kernel/yosys_common.h" VEVAL_YOSYS_REQUIRES_CXX20
            REGEX "C[+][+]20 or later compatible compiler is required")
    endif()
    foreach(plugin consflow_observation consflow_live2safety consflow_context consflow_environment consflow_relations)
        if(VEVAL_YOSYS_REQUIRES_CXX20 OR EXISTS "${VEVAL_YOSYS_INCLUDE}/kernel/twine.h")
            set_target_properties(${plugin} PROPERTIES CXX_STANDARD 20)
        endif()
        if(EXISTS "${VEVAL_YOSYS_INCLUDE}/kernel/twine.h")
            target_compile_definitions(${plugin} PRIVATE VEVAL_YOSYS_TWINE)
        endif()
        if(APPLE)
            set_target_properties(${plugin} PROPERTIES SUFFIX ".so")
            target_link_options(${plugin} PRIVATE -undefined dynamic_lookup)
        endif()
    endforeach()
endif()
find_program(YOSYS_IDENTIFIER_TEST_YOSYS yosys
    HINTS "$ENV{HOME}/.local/oss-cad-suite/bin")
if(YOSYS_IDENTIFIER_TEST_YOSYS)
    if(TARGET consflow_context)
        add_test(NAME module_context COMMAND bash
            ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/module_context_check.sh
            ${YOSYS_IDENTIFIER_TEST_YOSYS} $<TARGET_FILE:consflow_context>
            ${CMAKE_CURRENT_BINARY_DIR}/test-output/module-context)
    endif()
    if(TARGET consflow_observation)
        if(APPLE)
            set(VEVAL_OBSERVATION_TEST_NATIVE --native)
        endif()
        veval_add_python_test(observation_runtime
            ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/observation_runtime_check.py
            --build ${CMAKE_CURRENT_BINARY_DIR}
            --out ${CMAKE_CURRENT_BINARY_DIR}/test-output/observation-runtime
            ${VEVAL_OBSERVATION_TEST_NATIVE})
        set_tests_properties(observation_runtime PROPERTIES TIMEOUT 600)
    endif()
    veval_add_python_test(native_sva_vectors
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_sva_check.py)
    veval_add_python_test(native_sva_guards
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_sva_guard_check.py
        --out ${CMAKE_CURRENT_BINARY_DIR}/test-output/native-sva-guards)
    veval_add_python_test(liveness_trace_consumer
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/liveness_trace_check.py)
    add_test(NAME array_observation COMMAND bash
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/array_observation_check.sh
        ${CMAKE_CURRENT_SOURCE_DIR} ${CMAKE_CURRENT_BINARY_DIR}/test-output/array-observation
        ${YOSYS_IDENTIFIER_TEST_YOSYS})
    set_tests_properties(native_sva_vectors native_sva_guards liveness_trace_consumer
        array_observation PROPERTIES TIMEOUT 90)
    add_test(NAME coral_cast_backend COMMAND bash
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/coral_cast_backend_check.sh
        $<TARGET_FILE:test_coral_cast_print> ${YOSYS_IDENTIFIER_TEST_YOSYS}
        ${CMAKE_CURRENT_BINARY_DIR}/test-output/coral-cast-backend)
    add_test(NAME yosys_exact_identifier COMMAND bash
        ${CMAKE_CURRENT_SOURCE_DIR}/test/qualify/escaped_module/check.sh
        $<TARGET_FILE:consflow_yosys_identifier> ${YOSYS_IDENTIFIER_TEST_YOSYS}
        ${CMAKE_CURRENT_BINARY_DIR}/test-output/yosys-exact-identifier)
    find_program(CORAL_SCC_TEST_SBY sby HINTS "$ENV{HOME}/.local/oss-cad-suite/bin")
    if(CORAL_SCC_TEST_SBY)
        if(TARGET consflow_live2safety)
            veval_add_python_test(native_backend
                ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_backend_check.py
                ${CMAKE_CURRENT_BINARY_DIR}/test-output/native-backend)
            set_tests_properties(native_backend PROPERTIES TIMEOUT 180)
        else()
            veval_add_missing_test(native_backend "Yosys development headers for consflow_live2safety")
        endif()
        add_test(NAME coral_word_scc COMMAND bash
            ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/coral_word_scc_check.sh
            ${YOSYS_IDENTIFIER_TEST_YOSYS} ${CORAL_SCC_TEST_SBY}
            ${CMAKE_CURRENT_BINARY_DIR}/test-output/coral-word-scc)
        set_tests_properties(coral_word_scc PROPERTIES TIMEOUT 90)
    else()
        veval_add_missing_test(native_backend "sby")
        veval_add_missing_test(coral_word_scc "sby")
    endif()
else()
    foreach(name native_sva_vectors native_sva_guards liveness_trace_consumer
                 array_observation coral_cast_backend yosys_exact_identifier
                 native_backend coral_word_scc)
        veval_add_missing_test(${name} "yosys")
    endforeach()
endif()

# These tests exercise Linux-only syscalls or GNU ld wrappers. The core tests
# remain available on macOS; skipped coverage must not be mistaken for parity.
if(APPLE)
    foreach(target test_process_group test_process_session
                   test_atomic_output_batch
                   test_fast_refute_cli)
        set_target_properties(${target} PROPERTIES EXCLUDE_FROM_ALL TRUE)
    endforeach()
    set_tests_properties(process_group process_session
        atomic_output_batch PROPERTIES DISABLED TRUE)
endif()
if(APPLE AND Python3_Interpreter_FOUND)
    add_test(NAME macos_native COMMAND ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/macos_native_check.py
        $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR})
    set_tests_properties(macos_native PROPERTIES TIMEOUT 60 SKIP_RETURN_CODE 77)
    add_test(NAME macos_native_process COMMAND ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_process_check.py
        --build ${CMAKE_CURRENT_BINARY_DIR}
        --out ${CMAKE_CURRENT_SOURCE_DIR}/experiment/macos-process-tests)
    set_tests_properties(macos_native_process PROPERTIES TIMEOUT 60)
    if(TARGET consflow_relations)
        add_test(NAME macos_native_batch COMMAND ${Python3_EXECUTABLE}
            ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/macos_native_batch_check.py
            ${CMAKE_CURRENT_SOURCE_DIR} ${CMAKE_CURRENT_BINARY_DIR})
        set_tests_properties(macos_native_batch PROPERTIES TIMEOUT 120 SKIP_RETURN_CODE 77)
    endif()
endif()
if(APPLE AND Python3_Interpreter_FOUND)
    add_test(NAME macos_yosys_integration COMMAND ${Python3_EXECUTABLE}
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/macos_yosys_integration.py
        $<TARGET_FILE:veval> $<TARGET_FILE:consflow_sva_monitor> ${CMAKE_CURRENT_SOURCE_DIR})
    set_tests_properties(macos_yosys_integration PROPERTIES TIMEOUT 120 SKIP_RETURN_CODE 77)
    if(TARGET consflow_relations)
        add_test(NAME macos_sby_toolchain COMMAND ${Python3_EXECUTABLE}
            ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/macos_sby_toolchain.py
            $<TARGET_FILE:veval> $<TARGET_FILE:consflow_sby>)
        set_tests_properties(macos_sby_toolchain PROPERTIES TIMEOUT 120 SKIP_RETURN_CODE 77)
    endif()
endif()
add_executable(test_current_executable test/TestExecutable.cpp)
target_include_directories(test_current_executable PRIVATE ${VEVAL_SRC})
add_test(NAME current_executable COMMAND test_current_executable $<TARGET_FILE:test_current_executable>)
if(APPLE)
    add_executable(test_macos_check_support test/check/TestMacSupport.cpp)
    target_link_libraries(test_macos_check_support PRIVATE veval_check_driver)
    add_test(NAME macos_check_support COMMAND test_macos_check_support)
endif()
if(APPLE)
    add_executable(test_macos_process_session test/TestMacProcessSession.cpp)
    target_include_directories(test_macos_process_session PRIVATE ${VEVAL_SRC})
    add_test(NAME macos_process_session COMMAND test_macos_process_session)
    set_tests_properties(macos_process_session PROPERTIES TIMEOUT 15)
endif()
if(APPLE)
    add_executable(test_macos_solver_session test/TestMacSolverSession.cpp)
    target_link_libraries(test_macos_solver_session PRIVATE fast_refute_core veval_runtime veval_prove)
    add_test(NAME macos_solver_session COMMAND test_macos_solver_session)
    set_tests_properties(macos_solver_session PROPERTIES TIMEOUT 30 SKIP_RETURN_CODE 77)
endif()
