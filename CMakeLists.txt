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
add_subdirectory(src/frontend/hw_cbmc)
target_link_libraries(hw_cbmc_frontend PUBLIC Threads::Threads)

# --- one library per role ---------------------------------------------------
add_library(veval_frontend STATIC
    ${VEVAL_SRC}/frontend/rtl/ElaboratedDesign.cpp
    ${VEVAL_SRC}/util/verilog/ExpressionPrinter.cpp
    ${VEVAL_SRC}/frontend/input/ReplaceDontCareConstants.cpp)
target_link_libraries(veval_frontend PUBLIC hw_cbmc_frontend)
target_include_directories(veval_frontend PUBLIC ${VEVAL_SRC})

add_library(veval_sva STATIC ${VEVAL_SRC}/frontend/sva/PropertyMonitor.cpp
    ${VEVAL_SRC}/frontend/sva/LocalVariableMonitor.cpp
    ${VEVAL_SRC}/frontend/sva/ClockSampling.cpp
    ${VEVAL_SRC}/frontend/sva/SafetyMonitor.cpp)
target_link_libraries(veval_sva PUBLIC veval_frontend)

add_library(veval_lowering STATIC
    ${VEVAL_SRC}/lowering/Symbolic/BitRewriting.cpp
    ${VEVAL_SRC}/lowering/Symbolic/PropertySubstitution.cpp
    ${VEVAL_SRC}/lowering/Symbolic/CombinationalDefinitions.cpp
    ${VEVAL_SRC}/lowering/Symbolic/SignalAliases.cpp
    ${VEVAL_SRC}/lowering/connectivity/ConnectionMap.cpp
    ${VEVAL_SRC}/lowering/environment/AssumptionDependencies.cpp
    ${VEVAL_SRC}/lowering/environment/CopyPortAssumptions.cpp
    ${VEVAL_SRC}/lowering/output/WriteLocalSpecs.cpp
    ${VEVAL_SRC}/lowering/propagation/LandingEligibility.cpp
    ${VEVAL_SRC}/lowering/propagation/PropertyLowering.cpp
    ${VEVAL_SRC}/lowering/connectivity/SignalReachability.cpp
    ${VEVAL_SRC}/lowering/reports/ReachabilityReport.cpp
    ${VEVAL_SRC}/lowering/reports/ExportHierarchyGraph.cpp)
target_link_libraries(veval_lowering PUBLIC veval_frontend veval_sva Threads::Threads)

# Shared linear JSON parser for lowering records and engine receipts.
add_library(veval_json STATIC ${VEVAL_SRC}/util/database/Json.cpp)
target_link_libraries(veval_json PUBLIC hw_cbmc_frontend)
target_include_directories(veval_json PUBLIC ${VEVAL_SRC})

# Native campaign measurements; no whole-result JSON columns.
add_executable(consflow_experiment_store ${CMAKE_CURRENT_SOURCE_DIR}/tools/evaluation/StoreExperimentMeasurements.cpp)
add_executable(consflow_adaptive_pool ${CMAKE_CURRENT_SOURCE_DIR}/tools/evaluation/AdjustConcurrency.cpp)
target_link_libraries(consflow_adaptive_pool PRIVATE ${SQLite3_LIBRARIES})
target_include_directories(consflow_adaptive_pool PRIVATE ${SQLite3_INCLUDE_DIRS})
target_link_libraries(consflow_experiment_store PRIVATE veval_json ${SQLite3_LIBRARIES})
target_include_directories(consflow_experiment_store PRIVATE ${SQLite3_INCLUDE_DIRS})

# Environment and annotation support does not run a model checker.
add_library(veval_environment STATIC
    ${VEVAL_SRC}/lowering/environment/LocalEnvironment.cpp
    ${VEVAL_SRC}/util/database/SavedVerdicts.cpp
    ${VEVAL_SRC}/lowering/reports/VerdictReport.cpp)
target_link_libraries(veval_environment PUBLIC veval_frontend veval_sva
    veval_lowering veval_json)

# --- executables ------------------------------------------------------------
add_library(veval_check_inputs STATIC
    ${VEVAL_SRC}/util/database/LoweringDatabase.cpp
    ${VEVAL_SRC}/check/prepare/ReadLocalSpec.cpp)
target_link_libraries(veval_check_inputs PUBLIC hw_cbmc_frontend veval_json ${SQLite3_LIBRARIES})
target_include_directories(veval_check_inputs PUBLIC ${SQLite3_INCLUDE_DIRS} ${VEVAL_SRC})
find_package(OpenSSL REQUIRED COMPONENTS Crypto)
add_executable(veval_extract_subtree ${VEVAL_SRC}/util/verilog/ExtractModuleSubtree.cpp)
target_include_directories(veval_extract_subtree PRIVATE ${VEVAL_SRC})
target_link_libraries(veval_extract_subtree PRIVATE OpenSSL::Crypto)
add_library(veval_verification STATIC ${VEVAL_SRC}/util/task/CommandArgumentsAndFiles.cpp
    ${VEVAL_SRC}/util/process/RunWithResourceLimits.cpp ${VEVAL_SRC}/util/sby/SbyHarness.cpp
    ${VEVAL_SRC}/util/sby/SbyRunner.cpp ${VEVAL_SRC}/check/prepare/JobSchema.cpp)
target_link_libraries(veval_verification PUBLIC veval_check_inputs OpenSSL::Crypto)
add_executable(consflow_jobs ${VEVAL_SRC}/check/prepare/GenerateJobs.cpp
    ${VEVAL_SRC}/check/prepare/AuditJobEnvironment.cpp ${VEVAL_SRC}/check/prepare/ProjectEnvironment.cpp)
target_link_libraries(consflow_jobs PRIVATE veval_verification)
add_executable(consflow_sby ${VEVAL_SRC}/util/sby/SbyCommand.cpp)
target_link_libraries(consflow_sby PRIVATE veval_verification)
add_executable(consflow_engine ${VEVAL_SRC}/check/run/RunJob.cpp)
target_link_libraries(consflow_engine PRIVATE veval_verification)
add_executable(consflow_constants ${VEVAL_SRC}/check/prepare/ResolveEnumConstants.cpp)
target_link_libraries(consflow_constants PRIVATE veval_verification hw_cbmc_frontend)
add_executable(consflow_process ${VEVAL_SRC}/util/cli/ProcessSupervisorCli.cpp)
target_link_libraries(consflow_process PRIVATE veval_verification)
add_executable(consflow_batch ${VEVAL_SRC}/check/run/RunBatch.cpp ${VEVAL_SRC}/check/run/CheckMemoryAdmission.cpp)
target_link_libraries(consflow_batch PRIVATE veval_verification)
target_compile_definitions(consflow_batch PRIVATE VEVAL_VERIFICATION_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
add_executable(consflow_table ${VEVAL_SRC}/check/results/ExportResultTables.cpp)
target_link_libraries(consflow_table PRIVATE veval_verification)
target_compile_definitions(consflow_engine PRIVATE VEVAL_VERIFICATION_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
add_library(veval_cli STATIC
    ${VEVAL_SRC}/util/cli/GenerationConfig.cpp
    ${VEVAL_SRC}/util/database/LoweringDatabaseWriter.cpp
    ${VEVAL_SRC}/util/cli/ParseArguments.cpp
    ${VEVAL_SRC}/util/cli/PrintHelp.cpp
    ${VEVAL_SRC}/util/cli/SpecSelectionAndDiagnostics.cpp
    ${VEVAL_SRC}/util/cli/InspectionCommands.cpp
    ${VEVAL_SRC}/util/task/WriteGenerationMetadata.cpp
    ${VEVAL_SRC}/lowering/RunLowering.cpp
    ${VEVAL_SRC}/lowering/output/ExportLoweringResults.cpp)
target_link_libraries(veval_cli PUBLIC
    veval_lowering veval_sva veval_environment veval_check_inputs veval_verification)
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

# --- tests ------------------------------------------------------------------
enable_testing()
add_executable(database_bulk_check test/tools/database_bulk_check.cpp)
target_link_libraries(database_bulk_check PRIVATE veval_check_inputs Threads::Threads)
add_test(NAME database_bulk COMMAND database_bulk_check "${CMAKE_SOURCE_DIR}/experiment/database-bulk/check")
set_tests_properties(database_bulk PROPERTIES TIMEOUT 30)
add_executable(cli_invocation_check test/tools/cli_invocation_check.cpp)
target_link_libraries(cli_invocation_check PRIVATE veval_cli)
add_test(NAME cli_invocation COMMAND cli_invocation_check
    "${CMAKE_SOURCE_DIR}/experiment/cli-invocation")
set_tests_properties(cli_invocation PROPERTIES TIMEOUT 30)
add_library(veval_commands STATIC ${VEVAL_SRC}/util/process/RunExternalCommand.cpp)
target_include_directories(veval_commands PUBLIC ${VEVAL_SRC})
add_library(veval_workflow STATIC
    ${VEVAL_SRC}/lowering/LoweringStore.cpp
    src/util/task/TaskInputAndExecution.cpp src/util/process/SuperviseStage.cpp src/util/cli/ReadSbyTask.cpp
    src/frontend/input/PrepareSpecSources.cpp src/check/CheckSpecCommand.cpp src/check/run/RunPropertyChecks.cpp src/util/task/RunProgressLog.cpp src/check/results/CheckReport.cpp)
target_link_libraries(veval_workflow PUBLIC veval_check_inputs veval_lowering veval_commands veval_verification)
target_compile_definitions(veval_workflow PRIVATE VEVAL_WORKFLOW_ROOT="${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_options(veval_workflow PRIVATE -Wall -Wextra -Wpedantic)
target_link_libraries(veval PRIVATE veval_workflow)
add_executable(consflow_check ${VEVAL_SRC}/check/CheckSavedLowering.cpp)
target_link_libraries(consflow_check PRIVATE veval_workflow veval_verification)
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    add_executable(test_native_check_process test/workflow/NativeProcess.cpp)
    target_link_libraries(test_native_check_process PRIVATE veval_workflow)
    add_test(NAME native_check_process COMMAND test_native_check_process
        ${CMAKE_BINARY_DIR}/test-output/native-check-process)
    set_tests_properties(native_check_process PROPERTIES TIMEOUT 30)
endif()
add_executable(test_veval_check test/workflow/Check.cpp)
target_link_libraries(test_veval_check PRIVATE veval_workflow veval_lowering)
add_dependencies(test_veval_check veval)
add_test(NAME veval_check COMMAND test_veval_check "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-tests")
set_tests_properties(veval_check PROPERTIES TIMEOUT 1800 SKIP_RETURN_CODE 77)
add_executable(test_deepest_branches test/workflow/SelectDeepestBranches.cpp)
add_test(NAME deepest_branches COMMAND test_deepest_branches)
set_tests_properties(deepest_branches PROPERTIES TIMEOUT 10)
add_executable(test_veval_check_strategy test/workflow/Strategy.cpp)
target_link_libraries(test_veval_check_strategy PRIVATE veval_workflow)
add_dependencies(test_veval_check_strategy veval consflow_batch)
add_test(NAME veval_check_strategy COMMAND test_veval_check_strategy "${CMAKE_CURRENT_SOURCE_DIR}"
    "$<TARGET_FILE:veval>" "${CMAKE_CURRENT_SOURCE_DIR}/experiment/veval-check-strategy-tests")
set_tests_properties(veval_check_strategy PROPERTIES TIMEOUT 1200 SKIP_RETURN_CODE 77)
add_executable(test_veval_check_clock_events test/workflow/ClockEvents.cpp)
target_link_libraries(test_veval_check_clock_events PRIVATE veval_workflow)
add_dependencies(test_veval_check_clock_events veval)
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
veval_add_python_test(job_schema ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/native_job_schema_check.py
    $<TARGET_FILE:consflow_engine> ${CMAKE_CURRENT_SOURCE_DIR}/experiment/job-schema-tests)
set_tests_properties(job_schema PROPERTIES TIMEOUT 60)
veval_add_python_test(transport_log_format ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/log_format_check.py
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/log-format-tests)
set_tests_properties(transport_log_format PROPERTIES TIMEOUT 240)
veval_add_python_test(lowering_bundle ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/bundle_check.py
    $<TARGET_FILE:veval> $<TARGET_FILE:consflow_check> ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/bundle-tests)
set_tests_properties(lowering_bundle PROPERTIES TIMEOUT 600)
veval_add_python_test(source_input ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/source_input_check.py
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/source-input-tests)
set_tests_properties(source_input PROPERTIES TIMEOUT 120)
veval_add_python_test(subtree_extract ${CMAKE_CURRENT_SOURCE_DIR}/benchmark/plena-scaling/true-local/test_tools.py)
set_tests_properties(subtree_extract PROPERTIES TIMEOUT 60
    ENVIRONMENT "VEVAL_EXTRACT_SUBTREE=$<TARGET_FILE:veval_extract_subtree>")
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
target_link_libraries(test_run_capture PRIVATE hw_cbmc_frontend)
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


add_executable(test_adaptive_pool test/TestAdaptivePool.cpp)
target_include_directories(test_adaptive_pool PRIVATE ${VEVAL_SRC})
add_test(NAME adaptive_pool_policy COMMAND test_adaptive_pool)


add_executable(test_connection_map
    ${CMAKE_CURRENT_SOURCE_DIR}/test/lowering/test_connection_map.cpp)
target_link_libraries(test_connection_map PRIVATE veval_lowering)
add_test(NAME connection_map COMMAND test_connection_map)

add_executable(test_property_transport
    ${CMAKE_CURRENT_SOURCE_DIR}/test/lowering/test_property_transport.cpp)
target_link_libraries(test_property_transport PRIVATE veval_lowering)
# Needs Spot's ltl2tgba on PATH to build a monitor at all.
add_test(NAME property_transport COMMAND test_property_transport)
add_executable(parallel_ir_check test/tools/parallel_ir_check.cpp)
target_link_libraries(parallel_ir_check PRIVATE veval_frontend Threads::Threads)
add_test(NAME parallel_ir COMMAND parallel_ir_check)
set_tests_properties(parallel_ir PROPERTIES TIMEOUT 60)
add_test(NAME parallel_lowering COMMAND python3 "${CMAKE_SOURCE_DIR}/test/tools/parallel_lowering_check.py")
set_tests_properties(parallel_lowering PROPERTIES TIMEOUT 180)
add_executable(parallel_elaboration_check test/frontend/ParallelElaboration.cpp)
target_link_libraries(parallel_elaboration_check PRIVATE veval_frontend)
add_executable(direct_parsing_check test/frontend/DirectParsing.cpp)
target_link_libraries(direct_parsing_check PRIVATE veval_frontend)
add_test(NAME frontend_direct_parsing COMMAND direct_parsing_check "${CMAKE_SOURCE_DIR}/experiment")
add_executable(literal_ranges_check test/frontend/LiteralRanges.cpp)
target_link_libraries(literal_ranges_check PRIVATE veval_frontend)
add_test(NAME frontend_literal_ranges COMMAND literal_ranges_check)
add_test(NAME parallel_elaboration_hierarchy COMMAND parallel_elaboration_check
    handshake_pair_unit "${CMAKE_SOURCE_DIR}/test/tools/handshake_pair_unit.sv")
add_test(NAME parallel_elaboration_functions COMMAND parallel_elaboration_check
    functions "${CMAKE_SOURCE_DIR}/test/corpora/sva-language/functions.sv")
add_test(NAME parallel_elaboration_parameters COMMAND parallel_elaboration_check
    parameter_field_case "${CMAKE_SOURCE_DIR}/test/corpora/generation-field/parameter_field_case.sv")
add_test(NAME parallel_elaboration_arrays COMMAND parallel_elaboration_check
    array_spec "${CMAKE_SOURCE_DIR}/test/corpora/array-observation/array-spec.sv"
    "${CMAKE_SOURCE_DIR}/test/corpora/array-observation/array-design.sv")
add_test(NAME parallel_elaboration_writes COMMAND parallel_elaboration_check
    parallel_writes "${CMAKE_SOURCE_DIR}/test/frontend/parallel_writes.sv")

add_executable(test_assumption_dependencies test/lowering/test_assumption_dependencies.cpp)
target_link_libraries(test_assumption_dependencies PRIVATE veval_lowering)
add_test(NAME assumption_dependencies COMMAND test_assumption_dependencies)
add_executable(combinational_definitions_check test/lowering/CombinationalDefinitions.cpp)
target_link_libraries(combinational_definitions_check PRIVATE veval_lowering)
add_test(NAME combinational_definitions COMMAND combinational_definitions_check "${CMAKE_SOURCE_DIR}/experiment")
set_tests_properties(combinational_definitions PROPERTIES TIMEOUT 90)
add_test(NAME combinational_definition_runtime COMMAND python3
    "${CMAKE_SOURCE_DIR}/test/tools/combinational_definition_check.py")
set_tests_properties(combinational_definition_runtime PROPERTIES TIMEOUT 600)

add_executable(landing_admission_check test/tools/landing_admission_check.cpp)
target_link_libraries(landing_admission_check PRIVATE veval_lowering veval_json)
add_dependencies(landing_admission_check veval)
add_test(NAME landing_admission COMMAND landing_admission_check
    $<TARGET_FILE:veval> ${CMAKE_CURRENT_SOURCE_DIR}/test/tools
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(landing_admission PROPERTIES TIMEOUT 60)

add_executable(test_free_dont_care
    ${CMAKE_CURRENT_SOURCE_DIR}/test/frontend/test_free_dont_care.cpp
    ${VEVAL_SRC}/frontend/input/ReplaceDontCareConstants.cpp)
target_include_directories(test_free_dont_care PRIVATE ${VEVAL_SRC})
add_test(NAME free_dont_care COMMAND test_free_dont_care)

add_executable(test_sequence_boundary test/TestSequenceBoundary.cpp)
add_library(hw_cbmc_test_sequences STATIC EXCLUDE_FROM_ALL
    test/support/hw_cbmc_sequences/trans-word-level/sequence.cpp
    test/support/hw_cbmc_sequences/trans-word-level/instantiate_word_level.cpp)
target_include_directories(hw_cbmc_test_sequences PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/test/support/hw_cbmc_sequences)
target_link_libraries(hw_cbmc_test_sequences PUBLIC hw_cbmc_frontend)
target_link_libraries(test_sequence_boundary PRIVATE veval_frontend hw_cbmc_test_sequences)
add_test(NAME sequence_boundary COMMAND test_sequence_boundary
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_crosscheck/sequence_ops.sv
    ${CMAKE_CURRENT_SOURCE_DIR}/test/corpora/sva-language/pending_within1.sv)

add_subdirectory(test/support/cbmc_solver)
add_executable(test_parse_verilog test/frontend/ParseVerilog.cpp)
target_link_libraries(test_parse_verilog PRIVATE hw_cbmc_frontend)

add_executable(consflow_sva_crosscheck test/tools/sva_crosscheck.cpp)
target_link_libraries(consflow_sva_crosscheck PRIVATE veval_verification veval_sva cbmc_test_solver)
set(VEVAL_REFERENCE_EBMC "" CACHE FILEPATH "Optional external EBMC for differential SVA tests")
if(VEVAL_REFERENCE_EBMC)
    add_test(NAME sva_crosscheck COMMAND consflow_sva_crosscheck
        $<TARGET_FILE:veval> ${VEVAL_REFERENCE_EBMC}
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/sva_crosscheck
        ${CMAKE_CURRENT_BINARY_DIR}/test-output/sva-crosscheck 6)
    set_tests_properties(sva_crosscheck PROPERTIES TIMEOUT 180)
    add_test(NAME external_ebmc_runtime COMMAND bash
        ${CMAKE_CURRENT_SOURCE_DIR}/test/tools/external_ebmc_check.sh
        ${CMAKE_CURRENT_BINARY_DIR} ${VEVAL_REFERENCE_EBMC})
    set_tests_properties(external_ebmc_runtime PROPERTIES TIMEOUT 180)
else()
    message(STATUS "External EBMC tests disabled; set VEVAL_REFERENCE_EBMC to enable")
endif()

add_executable(test_result_writer ${CMAKE_CURRENT_SOURCE_DIR}/test/artifacts/test_result_writer.cpp)
target_link_libraries(test_result_writer PRIVATE veval_environment veval_lowering)

add_executable(test_verdict_json_roundtrip test/TestVerdictJsonRoundtrip.cpp)
target_link_libraries(test_verdict_json_roundtrip PRIVATE veval_environment veval_lowering)
add_test(NAME verdict_json_roundtrip COMMAND test_verdict_json_roundtrip)

add_executable(test_coral_cast_print ${CMAKE_CURRENT_SOURCE_DIR}/test/frontend/test_coral_cast_print.cpp)
target_link_libraries(test_coral_cast_print PRIVATE hw_cbmc_frontend)
add_test(NAME coral_cast_print COMMAND test_coral_cast_print)

# Exact identifier boundary for the legacy SBY orchestration shell.
add_executable(consflow_yosys_identifier ${VEVAL_SRC}/util/yosys/YosysIdentifier.cpp)
add_dependencies(veval consflow_yosys_identifier)
add_executable(consflow_sva_monitor ${VEVAL_SRC}/frontend/sva/CompileSvaMonitor.cpp)
target_link_libraries(consflow_sva_monitor PRIVATE veval_sva)
add_dependencies(veval consflow_sva_monitor)

add_executable(test_safety_monitors test/TestSafetyMonitors.cpp)
add_executable(test_local_monitors test/TestLocalMonitors.cpp)
target_link_libraries(test_local_monitors PRIVATE veval_sva cbmc_test_solver)
add_test(NAME local_monitors COMMAND test_local_monitors ${CMAKE_CURRENT_SOURCE_DIR}/test/corpora/sva-language)
set_tests_properties(local_monitors PROPERTIES TIMEOUT 120)
add_executable(test_local_repetitions test/TestLocalRepetitions.cpp)
target_link_libraries(test_local_repetitions PRIVATE veval_sva cbmc_test_solver)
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
target_link_libraries(test_safety_monitors PRIVATE veval_sva cbmc_test_solver)
add_dependencies(test_safety_monitors consflow_sva_monitor)
add_test(NAME safety_monitors COMMAND test_safety_monitors
    ${CMAKE_CURRENT_SOURCE_DIR}/test/tools $<TARGET_FILE:consflow_sva_monitor>
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment)
set_tests_properties(safety_monitors PROPERTIES TIMEOUT 60)
add_executable(consflow_array_observation ${VEVAL_SRC}/util/sby/ReadArrayTrace.cpp)
target_link_libraries(consflow_array_observation PRIVATE veval_check_inputs)
add_dependencies(veval consflow_array_observation)
add_executable(test_array_typed_print test/TestArrayTypedPrint.cpp)
target_link_libraries(test_array_typed_print PRIVATE veval_frontend)
add_executable(test_typed_constants test/TestTypedConstants.cpp)
target_link_libraries(test_typed_constants PRIVATE veval_frontend)
add_test(NAME typed_constants COMMAND test_typed_constants
    ${CMAKE_CURRENT_SOURCE_DIR}/experiment/typed-constants-test)
set_tests_properties(typed_constants PROPERTIES TIMEOUT 30)
add_executable(consflow_live_trace ${VEVAL_SRC}/util/sby/ReadLivenessTrace.cpp)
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
    add_library(consflow_observation MODULE ${VEVAL_SRC}/util/yosys/ExposePropertySignalsPass.cpp)
    target_include_directories(consflow_observation PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_observation PRIVATE _YOSYS_)
    set_target_properties(consflow_observation PROPERTIES PREFIX "")
    add_dependencies(veval consflow_observation)
    add_library(consflow_live2safety MODULE ${VEVAL_SRC}/util/yosys/LivenessToSafetyPass.cpp)
    target_include_directories(consflow_live2safety PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_live2safety PRIVATE _YOSYS_)
    set_target_properties(consflow_live2safety PROPERTIES PREFIX "")
    add_dependencies(veval consflow_live2safety)
    add_library(consflow_environment MODULE ${VEVAL_SRC}/util/yosys/AuditMissingEnvironmentPass.cpp)
    target_include_directories(consflow_environment PRIVATE ${VEVAL_YOSYS_INCLUDE})
    target_compile_definitions(consflow_environment PRIVATE _YOSYS_)
    set_target_properties(consflow_environment PROPERTIES PREFIX "")
    add_dependencies(consflow_jobs consflow_environment)
    add_library(consflow_relations MODULE ${VEVAL_SRC}/util/yosys/EncodeSignalRelationsPass.cpp)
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
    foreach(plugin consflow_observation consflow_live2safety consflow_environment consflow_relations)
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
                   test_atomic_output_batch)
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
    target_link_libraries(test_macos_solver_session PRIVATE veval_verification veval_environment)
    add_test(NAME macos_solver_session COMMAND test_macos_solver_session)
    set_tests_properties(macos_solver_session PROPERTIES TIMEOUT 30 SKIP_RETURN_CODE 77)
endif()
