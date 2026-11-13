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
set(HW_CBMC_SRC ${HW_CBMC}/src)
set(CBMC_SRC ${HW_CBMC}/lib/cbmc/src)
set(MINISAT ${HW_CBMC}/lib/cbmc/minisat-2.2.1)

if(NOT EXISTS ${HW_CBMC_SRC}/verilog/verilog.a)
    message(FATAL_ERROR
        "The bundled hw-cbmc is not built: ${HW_CBMC_SRC}/verilog/verilog.a is missing.\n"
        "Run `make build` from the repository root; it builds the bundled copy first.\n"
        "The copy in third_party/hw-cbmc carries local patches, so a separate\n"
        "hw-cbmc or CBMC installation cannot be used instead. By hand:\n"
        "  make -C third_party/hw-cbmc/src -j\"$(nproc)\"")
endif()

# The archives are prebuilt by hw-cbmc's own make and linked here as files;
# nothing below recompiles them. A patched source newer than its archive
# would therefore be linked stale, which once hid a printer patch for twelve
# days. Refuse to configure until the vendored tree has been rebuilt.
foreach(_dir verilog temporal-logic trans-netlist trans-word-level aiger btor smvlang vhdl)
    file(GLOB _vendored_sources ${HW_CBMC_SRC}/${_dir}/*.cpp ${HW_CBMC_SRC}/${_dir}/*.h
         ${HW_CBMC_SRC}/${_dir}/*.y ${HW_CBMC_SRC}/${_dir}/*.l)
    foreach(_src ${_vendored_sources})
        if(${_src} IS_NEWER_THAN ${HW_CBMC_SRC}/${_dir}/${_dir}.a)
            message(FATAL_ERROR
                "${_src} is newer than ${HW_CBMC_SRC}/${_dir}/${_dir}.a: the vendored "
                "hw-cbmc tree must be rebuilt first:\n"
                "  make -C third_party/hw-cbmc/src -j\"$(nproc)\"")
        endif()
    endforeach()
endforeach()
unset(_vendored_sources)

# --- the vendored frontend, as one usage requirement --------------------------
# LOCAL_IREP_IDS is load-bearing: hw-cbmc adds its own irep ids to CBMC's
# table through it, and a translation unit compiled without it will disagree
# with the libraries about what ID_verilog_module_instance is.
add_library(hw_cbmc_frontend INTERFACE)
target_include_directories(hw_cbmc_frontend INTERFACE
    ${HW_CBMC_SRC} ${CBMC_SRC} ${MINISAT})
target_compile_definitions(hw_cbmc_frontend INTERFACE
    HAVE_MINISAT2 "LOCAL_IREP_IDS=<hw_cbmc_irep_ids.h>")

# Only parser/elaboration/property metadata. In particular, do not link
# property_checker, BMC, k-induction, BDD, IC3 or the EBMC solver factory.
set(HW_CBMC_FRONTEND_OBJECTS
    ${HW_CBMC_SRC}/ebmc/build_transition_system.o
    ${HW_CBMC_SRC}/ebmc/ebmc_language.o
    ${HW_CBMC_SRC}/ebmc/ebmc_languages.o
    ${HW_CBMC_SRC}/ebmc/transition_system.o
    ${HW_CBMC_SRC}/ebmc/transition_property.o
    ${HW_CBMC_SRC}/ebmc/ebmc_properties.o
    ${HW_CBMC_SRC}/ebmc/show_modules.o
    ${HW_CBMC_SRC}/ebmc/instrument_past.o)
foreach(_object IN LISTS HW_CBMC_FRONTEND_OBJECTS)
    string(REGEX REPLACE "\\.o$" ".cpp" _source "${_object}")
    if(NOT EXISTS "${_object}" OR "${_source}" IS_NEWER_THAN "${_object}")
        message(FATAL_ERROR "Rebuild the bundled hw-cbmc frontend first: ${_object} is missing or stale")
    endif()
endforeach()

# The archives are mutually recursive, so they need a link group.
set(HW_CBMC_FRONTEND_LIBRARIES
    ${HW_CBMC_FRONTEND_OBJECTS}
    ${HW_CBMC_SRC}/temporal-logic/temporal-logic.a
    ${HW_CBMC_SRC}/trans-netlist/trans-netlist.a
    ${HW_CBMC_SRC}/trans-word-level/trans-word-level.a
    ${HW_CBMC_SRC}/aiger/aiger.a
    ${HW_CBMC_SRC}/btor/btor.a
    ${HW_CBMC_SRC}/smvlang/smvlang.a
    ${HW_CBMC_SRC}/verilog/verilog.a
    ${HW_CBMC_SRC}/vhdl/vhdl.a
    ${CBMC_SRC}/solvers/solvers.a
    ${CBMC_SRC}/langapi/langapi.a
    ${CBMC_SRC}/goto-programs/xml_expr.o
    ${CBMC_SRC}/json/json.a
    ${CBMC_SRC}/util/util.a
    ${CBMC_SRC}/big-int/big-int.a)
if(APPLE)
    foreach(archive IN LISTS HW_CBMC_FRONTEND_LIBRARIES)
        if(archive MATCHES "\\.a$")
            target_link_libraries(hw_cbmc_frontend INTERFACE "-Wl,-force_load,${archive}")
        else()
            target_link_libraries(hw_cbmc_frontend INTERFACE "${archive}")
        endif()
    endforeach()
else()
    target_link_libraries(hw_cbmc_frontend INTERFACE -Wl,--start-group ${HW_CBMC_FRONTEND_LIBRARIES} -Wl,--end-group)
endif()

# --- one library per role ---------------------------------------------------
add_library(veval_frontend STATIC
    ${VEVAL_SRC}/frontend/ElaboratedDesign.cpp
    ${VEVAL_SRC}/frontend/ExpressionPrinter.cpp
    ${VEVAL_SRC}/frontend/ModuleHarness.cpp
    ${VEVAL_SRC}/frontend/UndrivenSignals.cpp)
target_link_libraries(veval_frontend PUBLIC hw_cbmc_frontend)
target_include_directories(veval_frontend PUBLIC ${VEVAL_SRC})

add_library(veval_sva STATIC ${VEVAL_SRC}/sva/PropertyMonitor.cpp
    ${VEVAL_SRC}/sva/LocalVariableMonitor.cpp
    ${VEVAL_SRC}/sva/ClockSampling.cpp
    ${VEVAL_SRC}/sva/SafetyMonitor.cpp)
target_link_libraries(veval_sva PUBLIC veval_frontend)

add_library(veval_lowering STATIC
    ${VEVAL_SRC}/symbolic/BitFieldLowering.cpp
    ${VEVAL_SRC}/symbolic/SymbolicEvaluator.cpp
    ${VEVAL_SRC}/lowering/CorrespondenceReport.cpp
    ${VEVAL_SRC}/lowering/ConnectionMap.cpp
    ${VEVAL_SRC}/lowering/AssumptionDependencies.cpp
    ${VEVAL_SRC}/lowering/LogicPropagation.cpp
    ${VEVAL_SRC}/lowering/GeneratedSpecs.cpp
    ${VEVAL_SRC}/lowering/LandingEligibility.cpp
    ${VEVAL_SRC}/lowering/PropertyLowering.cpp
    ${VEVAL_SRC}/lowering/SignalReachability.cpp
    ${VEVAL_SRC}/lowering/ReachabilityReport.cpp
    ${VEVAL_SRC}/lowering/HierarchyGraph.cpp)
target_link_libraries(veval_lowering PUBLIC veval_frontend veval_sva Threads::Threads)

# Shared linear JSON parser; proof ledgers do not depend on the qualification database.
add_library(veval_json STATIC ${VEVAL_SRC}/result_validation/Json.cpp)
target_link_libraries(veval_json PUBLIC hw_cbmc_frontend)
target_include_directories(veval_json PUBLIC ${VEVAL_SRC})

# Native campaign measurements; no whole-result JSON columns.
add_executable(consflow_experiment_store ${VEVAL_SRC}/experiments/MeasurementStore.cpp)
add_executable(consflow_adaptive_pool ${VEVAL_SRC}/experiments/AdaptivePool.cpp)
target_link_libraries(consflow_adaptive_pool PRIVATE ${SQLite3_LIBRARIES})
target_include_directories(consflow_adaptive_pool PRIVATE ${SQLite3_INCLUDE_DIRS})
target_link_libraries(consflow_experiment_store PRIVATE veval_json ${SQLite3_LIBRARIES})
target_include_directories(consflow_experiment_store PRIVATE ${SQLite3_INCLUDE_DIRS})

# Environment and annotation support does not run a model checker.
add_library(veval_artifacts STATIC
    ${VEVAL_SRC}/artifacts/LocalEnvironment.cpp
    ${VEVAL_SRC}/artifacts/SavedVerdicts.cpp
    ${VEVAL_SRC}/artifacts/VerdictReport.cpp)
target_link_libraries(veval_artifacts PUBLIC veval_frontend veval_sva
    veval_lowering veval_json)

# --- executables ------------------------------------------------------------
add_library(veval_result_validation STATIC
    ${VEVAL_SRC}/result_validation/LoweringDatabase.cpp
    ${VEVAL_SRC}/result_validation/ProvenGuarantee.cpp
    ${VEVAL_SRC}/result_validation/GeneratedProperty.cpp
    ${VEVAL_SRC}/result_validation/SourceCorrespondence.cpp
    ${VEVAL_SRC}/result_validation/FieldCorrespondence.cpp
    ${VEVAL_SRC}/result_validation/LegacySourceMatch.cpp
    ${VEVAL_SRC}/result_validation/ReplayRules.cpp
    ${VEVAL_SRC}/result_validation/ResultLedger.cpp
    ${VEVAL_SRC}/result_validation/ProofDependencies.cpp)
target_link_libraries(veval_result_validation PUBLIC hw_cbmc_frontend veval_json ${SQLite3_LIBRARIES})
target_include_directories(veval_result_validation PUBLIC ${SQLite3_INCLUDE_DIRS})
target_include_directories(veval_result_validation PUBLIC ${VEVAL_SRC})
add_executable(consflow_qualify ${VEVAL_SRC}/result_validation/ValidateResults.cpp)
target_link_libraries(consflow_qualify PRIVATE veval_result_validation)
find_package(OpenSSL REQUIRED COMPONENTS Crypto)
add_library(veval_verification STATIC ${VEVAL_SRC}/verification/RunnerSupport.cpp
    ${VEVAL_SRC}/verification/ProcessRunner.cpp ${VEVAL_SRC}/verification/SbyHarness.cpp
    ${VEVAL_SRC}/verification/SbyRunner.cpp ${VEVAL_SRC}/verification/JobSchema.cpp)
target_link_libraries(veval_verification PUBLIC veval_result_validation OpenSSL::Crypto)
add_executable(consflow_jobs ${VEVAL_SRC}/verification/GenerateJobs.cpp ${VEVAL_SRC}/verification/JobEnvironment.cpp)
target_link_libraries(consflow_jobs PRIVATE veval_verification)
add_executable(consflow_sby ${VEVAL_SRC}/verification/SbyCommand.cpp)
target_link_libraries(consflow_sby PRIVATE veval_verification)
add_executable(consflow_engine ${VEVAL_SRC}/verification/RunJob.cpp)
target_link_libraries(consflow_engine PRIVATE veval_verification)
add_executable(consflow_constants ${VEVAL_SRC}/verification/DesignConstants.cpp)
target_link_libraries(consflow_constants PRIVATE veval_verification hw_cbmc_frontend)
add_executable(consflow_process ${VEVAL_SRC}/verification/ProcessCommand.cpp)
target_link_libraries(consflow_process PRIVATE veval_verification)
add_executable(consflow_batch ${VEVAL_SRC}/verification/RunBatch.cpp ${VEVAL_SRC}/verification/ResourcePool.cpp)
target_link_libraries(consflow_batch PRIVATE veval_verification)
target_compile_definitions(consflow_batch PRIVATE VEVAL_VERIFICATION_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
add_executable(consflow_table ${VEVAL_SRC}/verification/ResultTables.cpp)
target_link_libraries(consflow_table PRIVATE veval_verification)
target_compile_definitions(consflow_engine PRIVATE VEVAL_VERIFICATION_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
add_executable(consflow_replay ${VEVAL_SRC}/result_validation/Replay.cpp)
target_link_libraries(consflow_replay PRIVATE veval_result_validation)
if(APPLE)
    target_link_libraries(consflow_replay PRIVATE veval_verification)
endif()
add_executable(consflow_root_readback ${VEVAL_SRC}/result_validation/RootSourceReader.cpp)
target_link_libraries(consflow_root_readback PRIVATE veval_result_validation veval_lowering)
add_dependencies(consflow_qualify consflow_root_readback)
add_executable(consflow_refresh_roots ${VEVAL_SRC}/result_validation/RefreshResults.cpp)
target_link_libraries(consflow_refresh_roots PRIVATE veval_result_validation)
add_executable(test_qualification test/TestQualification.cpp)
target_link_libraries(test_qualification PRIVATE veval_result_validation)
add_dependencies(test_qualification consflow_qualify)
add_executable(test_root_readback test/TestRootReadback.cpp)
target_link_libraries(test_root_readback PRIVATE veval_result_validation)
add_dependencies(test_root_readback consflow_root_readback)

add_library(veval_cli STATIC
    ${VEVAL_SRC}/GenerationConfig.cpp
    ${VEVAL_SRC}/result_validation/LoweringDatabaseWriter.cpp
    ${VEVAL_SRC}/cli/Arguments.cpp
    ${VEVAL_SRC}/cli/Help.cpp
    ${VEVAL_SRC}/cli/CommandSupport.cpp
    ${VEVAL_SRC}/cli/InspectionCommands.cpp
    ${VEVAL_SRC}/cli/RunMetadata.cpp
    ${VEVAL_SRC}/cli/SymbolicCommands.cpp
    ${VEVAL_SRC}/cli/SymbolicProvenance.cpp
    ${VEVAL_SRC}/cli/LoweringCommand.cpp
    ${VEVAL_SRC}/cli/LoweringOutput.cpp)
target_link_libraries(veval_cli PUBLIC
    veval_lowering veval_sva veval_artifacts veval_result_validation veval_verification)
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
add_executable(smt2_probe ${CMAKE_CURRENT_SOURCE_DIR}/tools/SmtConversionProbe.cpp)
target_link_libraries(smt2_probe PRIVATE veval_lowering)
target_include_directories(smt2_probe PRIVATE ${VEVAL_SRC})

# Re-elaborated original R versus actual supplied printed APs, for devcheck.
add_executable(field_query_probe ${CMAKE_CURRENT_SOURCE_DIR}/tools/FieldQueryProbe.cpp)
target_link_libraries(field_query_probe PRIVATE veval_lowering)
target_include_directories(field_query_probe PRIVATE ${VEVAL_SRC})

# --- tests ------------------------------------------------------------------
enable_testing()
add_executable(cli_invocation_check test/tools/cli_invocation_check.cpp)
target_link_libraries(cli_invocation_check PRIVATE veval_cli)
add_test(NAME cli_invocation COMMAND cli_invocation_check
    "${CMAKE_SOURCE_DIR}/experiment/cli-invocation")
set_tests_properties(cli_invocation PROPERTIES TIMEOUT 30)
add_subdirectory(src/bmc fast_refute)
add_library(veval_workflow STATIC
    ${VEVAL_SRC}/workflow/LoweringBundle.cpp
    src/workflow/WorkflowSupport.cpp src/workflow/CommandProcess.cpp src/workflow/SbyInput.cpp
    src/workflow/PrepareSources.cpp src/workflow/CheckCommand.cpp src/workflow/VerificationWorkflow.cpp src/workflow/RunJournal.cpp src/workflow/CheckReport.cpp
    src/workflow/ProvenAssumptions.cpp src/workflow/ModelReuse.cpp src/workflow/ReuseReport.cpp)
target_link_libraries(veval_workflow PUBLIC veval_result_validation veval_lowering veval_bmc_tasks veval_verification)
target_compile_definitions(veval_workflow PRIVATE VEVAL_WORKFLOW_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_options(veval_workflow PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(veval PRIVATE veval_workflow)
add_executable(consflow_check ${VEVAL_SRC}/verification/CheckBundle.cpp)
target_link_libraries(consflow_check PRIVATE veval_workflow veval_verification)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    add_executable(test_native_check_process test/workflow/NativeProcess.cpp)
    target_link_libraries(test_native_check_process PRIVATE veval_workflow)
    add_test(NAME native_check_process COMMAND test_native_check_process
        ${CMAKE_BINARY_DIR}/test-output/native-check-process)
    set_tests_properties(native_check_process PROPERTIES TIMEOUT 30)
endif()
add_dependencies(veval consflow_qualify consflow_replay)
add_executable(test_veval_check test/workflow/Check.cpp test/workflow/Reuse.cpp)
target_link_libraries(test_veval_check PRIVATE veval_workflow veval_lowering)
add_dependencies(test_veval_check veval)
add_test(NAME veval_check COMMAND test_veval_check "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-tests")
set_tests_properties(veval_check PROPERTIES TIMEOUT 1800 SKIP_RETURN_CODE 77)
add_executable(test_veval_check_strategy test/workflow/Strategy.cpp)
target_link_libraries(test_veval_check_strategy PRIVATE veval_workflow)
add_dependencies(test_veval_check_strategy veval)
add_test(NAME veval_check_strategy COMMAND test_veval_check_strategy "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-strategy-tests")
set_tests_properties(veval_check_strategy PROPERTIES TIMEOUT 1200 SKIP_RETURN_CODE 77)
add_executable(test_veval_check_clock_events test/workflow/ClockEvents.cpp)
target_link_libraries(test_veval_check_clock_events PRIVATE veval_workflow)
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
veval_add_python_test(sby_process_supervision
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sby_process_supervision_check.py)
veval_add_python_test(streaming_receipt
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/streaming_receipt_check.py)

add_executable(test_sby_prelude test/TestSbyPrelude.cpp)
target_link_libraries(test_sby_prelude PRIVATE veval_verification)
add_test(NAME sby_prelude COMMAND test_sby_prelude)

add_executable(test_sby_point_window test/TestSbyPointWindow.cpp)
target_link_libraries(test_sby_point_window PRIVATE veval_verification)
add_test(NAME sby_point_window COMMAND test_sby_point_window)

add_executable(test_json_escape test/TestJsonEscape.cpp)
target_include_directories(test_json_escape PRIVATE ${VEVAL_SRC})
add_test(NAME json_escape COMMAND test_json_escape)
veval_add_python_test(json_escape_roundtrip
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/json_escape_check.py $<TARGET_FILE:test_json_escape>)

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
target_link_libraries(test_frontend_sharing PRIVATE veval_sva)
add_test(NAME frontend_sharing COMMAND test_frontend_sharing
    ${CMAKE_CURRENT_BINARY_DIR}/test-output/frontend-sharing)
set_tests_properties(frontend_sharing PROPERTIES TIMEOUT 30)
set_tests_properties(sby_process_supervision json_escape
    json_escape_roundtrip streaming_receipt process_group process_session atomic_output
    PROPERTIES TIMEOUT 20)

add_test(NAME qualification COMMAND test_qualification
    ${CMAKE_CURRENT_SOURCE_DIR}/test/result_validation $<TARGET_FILE:consflow_qualify>)

add_executable(test_adaptive_pool test/TestAdaptivePool.cpp)
target_include_directories(test_adaptive_pool PRIVATE ${VEVAL_SRC})
add_test(NAME adaptive_pool_policy COMMAND test_adaptive_pool)

# Exact negative-only tie-component prefilter against the original BFS.
add_executable(test_field_products ${CMAKE_CURRENT_SOURCE_DIR}/test/symbolic/test_field_products.cpp)
target_link_libraries(test_field_products PRIVATE veval_lowering)
add_test(NAME field_products COMMAND test_field_products)

add_executable(test_field_boundary ${CMAKE_CURRENT_SOURCE_DIR}/test/symbolic/test_field_boundary.cpp)
target_link_libraries(test_field_boundary PRIVATE veval_lowering)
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
    ${CMAKE_CURRENT_SOURCE_DIR}/test/lowering/test_connection_map.cpp)
target_link_libraries(test_connection_map PRIVATE veval_lowering)
add_test(NAME connection_map COMMAND test_connection_map)

add_executable(test_property_transport
    ${CMAKE_CURRENT_SOURCE_DIR}/test/lowering/test_property_transport.cpp)
target_link_libraries(test_property_transport PRIVATE veval_lowering)
# Needs Spot's ltl2tgba on PATH to build a monitor at all.
add_test(NAME property_transport COMMAND test_property_transport)

add_executable(landing_admission_check test/tools/landing_admission_check.cpp)
target_link_libraries(landing_admission_check PRIVATE veval_lowering veval_json)
add_dependencies(landing_admission_check veval)
add_test(NAME landing_admission COMMAND landing_admission_check
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}/test/tools
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(landing_admission PROPERTIES TIMEOUT 60)

add_executable(test_free_dont_care
    ${CMAKE_CURRENT_SOURCE_DIR}/test/frontend/test_free_dont_care.cpp
    ${VEVAL_SRC}/frontend/UndrivenSignals.cpp)
target_include_directories(test_free_dont_care PRIVATE ${VEVAL_SRC})
add_test(NAME free_dont_care COMMAND test_free_dont_care)

add_executable(test_sequence_boundary test/TestSequenceBoundary.cpp)
target_link_libraries(test_sequence_boundary PRIVATE veval_frontend)
add_test(NAME sequence_boundary COMMAND test_sequence_boundary
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_crosscheck/sequence_ops.sv
    ${HW_CBMC}/regression/verilog/SVA/pending_within1.sv)

add_executable(consflow_sva_crosscheck test/tools/sva_crosscheck.cpp)
target_link_libraries(consflow_sva_crosscheck PRIVATE veval_verification veval_sva)
add_test(NAME sva_crosscheck COMMAND consflow_sva_crosscheck
    $<TARGET_FILE:veval> ${HW_CBMC_SRC}/ebmc/ebmc
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_crosscheck
    ${CMAKE_CURRENT_BINARY_DIR}/test-output/sva-crosscheck 6)
set_tests_properties(sva_crosscheck PROPERTIES TIMEOUT 180)

add_executable(test_result_writer ${CMAKE_CURRENT_SOURCE_DIR}/test/artifacts/test_result_writer.cpp)
target_link_libraries(test_result_writer PRIVATE veval_artifacts veval_lowering)

add_executable(test_verdict_json_roundtrip test/TestVerdictJsonRoundtrip.cpp)
target_link_libraries(test_verdict_json_roundtrip PRIVATE veval_artifacts veval_lowering)
add_test(NAME verdict_json_roundtrip COMMAND test_verdict_json_roundtrip)

add_executable(test_coral_cast_print ${CMAKE_CURRENT_SOURCE_DIR}/test/frontend/test_coral_cast_print.cpp)
target_link_libraries(test_coral_cast_print PRIVATE hw_cbmc_frontend)
add_test(NAME coral_cast_print COMMAND test_coral_cast_print)

# Exact identifier boundary for the legacy SBY orchestration shell.
add_executable(consflow_yosys_identifier ${VEVAL_SRC}/result_validation/YosysIdentifier.cpp)
add_dependencies(veval consflow_yosys_identifier)
add_executable(consflow_sva_monitor ${VEVAL_SRC}/frontend/CompileSvaMonitor.cpp)
target_link_libraries(consflow_sva_monitor PRIVATE veval_sva)
add_dependencies(veval consflow_sva_monitor)

add_executable(test_safety_monitors test/TestSafetyMonitors.cpp)
add_executable(test_local_monitors test/TestLocalMonitors.cpp)
target_link_libraries(test_local_monitors PRIVATE veval_sva)
add_test(NAME local_monitors COMMAND test_local_monitors ${CMAKE_CURRENT_SOURCE_DIR}/test/corpora/sva-language)
set_tests_properties(local_monitors PROPERTIES TIMEOUT 120)
add_executable(test_local_repetitions test/TestLocalRepetitions.cpp)
target_link_libraries(test_local_repetitions PRIVATE veval_sva)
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
target_link_libraries(test_safety_monitors PRIVATE veval_sva)
add_dependencies(test_safety_monitors consflow_sva_monitor)
add_test(NAME safety_monitors COMMAND test_safety_monitors
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools $<TARGET_FILE:consflow_sva_monitor>
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(safety_monitors PROPERTIES TIMEOUT 60)
add_executable(consflow_array_observation ${VEVAL_SRC}/result_validation/ArrayObservation.cpp)
target_link_libraries(consflow_array_observation PRIVATE veval_result_validation)
add_dependencies(veval consflow_array_observation)
add_executable(test_array_typed_print test/TestArrayTypedPrint.cpp)
target_link_libraries(test_array_typed_print PRIVATE veval_frontend)
add_executable(test_typed_constants test/TestTypedConstants.cpp)
target_link_libraries(test_typed_constants PRIVATE veval_frontend)
add_test(NAME typed_constants COMMAND test_typed_constants
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/typed-constants-test)
set_tests_properties(typed_constants PROPERTIES TIMEOUT 30)
add_executable(consflow_live_trace ${VEVAL_SRC}/result_validation/LivenessTrace.cpp)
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
    add_library(consflow_observation MODULE ${VEVAL_SRC}/yosys/ObservationPass.cpp)
    target_include_directories(consflow_observation PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_observation PRIVATE _YOSYS_)
    set_target_properties(consflow_observation PROPERTIES PREFIX "")
    add_dependencies(veval consflow_observation)
    add_library(consflow_live2safety MODULE ${VEVAL_SRC}/yosys/LivenessToSafetyPass.cpp)
    target_include_directories(consflow_live2safety PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_live2safety PRIVATE _YOSYS_)
    set_target_properties(consflow_live2safety PROPERTIES PREFIX "")
    add_dependencies(veval consflow_live2safety)
    add_library(consflow_context MODULE ${VEVAL_SRC}/yosys/ModuleContextPass.cpp)
    target_include_directories(consflow_context PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_context PRIVATE _YOSYS_)
    set_target_properties(consflow_context PROPERTIES PREFIX "")
    add_dependencies(veval consflow_context)
    add_library(consflow_environment MODULE ${VEVAL_SRC}/yosys/EnvironmentPass.cpp)
    target_include_directories(consflow_environment PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_environment PRIVATE _YOSYS_)
    set_target_properties(consflow_environment PROPERTIES PREFIX "")
    add_dependencies(consflow_jobs consflow_environment)
    add_library(consflow_relations MODULE ${VEVAL_SRC}/yosys/RelationsPass.cpp)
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
        ${CMAKE_CURRENT_SOURCE_DIR}/test/result_validation/escaped_module/check.sh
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
    add_executable(test_macos_check_support test/workflow/TestMacSupport.cpp)
    target_link_libraries(test_macos_check_support PRIVATE veval_workflow)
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
    target_link_libraries(test_macos_solver_session PRIVATE veval_bmc_core veval_verification veval_artifacts)
    add_test(NAME macos_solver_session COMMAND test_macos_solver_session)
    set_tests_properties(macos_solver_session PROPERTIES TIMEOUT 30 SKIP_RETURN_CODE 77)
endif()
