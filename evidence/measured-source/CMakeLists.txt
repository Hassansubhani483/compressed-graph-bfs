cmake_minimum_required(VERSION 3.16)
project(compressed_graph_lab VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Release or Debug" FORCE)
endif()
if(NOT CMAKE_CXX_COMPILER_ID MATCHES "GNU|Clang")
  message(FATAL_ERROR "This project targets GCC/Clang on Linux or WSL2.")
endif()
find_package(OpenMP REQUIRED COMPONENTS CXX)
include(CTest)

# Future graph executables link this interface to inherit the same flags.
add_library(project_options INTERFACE)
target_link_libraries(project_options INTERFACE OpenMP::OpenMP_CXX)
target_include_directories(project_options INTERFACE ${PROJECT_SOURCE_DIR}/include)
target_compile_options(project_options INTERFACE
  -Wall -Wextra -Wpedantic -Wconversion -Wshadow
  "$<$<CONFIG:Release>:-O3;-march=native>"
  "$<$<CONFIG:Debug>:-O1;-g;-fno-omit-frame-pointer;-fsanitize=address,undefined>")
target_link_options(project_options INTERFACE
  "$<$<CONFIG:Debug>:-fsanitize=address,undefined>")

add_executable(openmp_hello src/openmp_hello.cpp)
target_link_libraries(openmp_hello PRIVATE project_options)
foreach(threads IN ITEMS 1 2 4 8)
  add_test(NAME openmp_${threads}_threads COMMAND openmp_hello ${threads})
  set_tests_properties(openmp_${threads}_threads PROPERTIES
    ENVIRONMENT "OMP_NUM_THREADS=${threads};OMP_DYNAMIC=false;OMP_PROC_BIND=true;OMP_PLACES=cores"
    TIMEOUT 30)
endforeach()

add_executable(dataset_audit src/dataset_audit.cpp)
target_link_libraries(dataset_audit PRIVATE project_options)
add_executable(generate_graph src/generate_graph.cpp)
target_link_libraries(generate_graph PRIVATE project_options)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
add_test(NAME dataset_tools
  COMMAND ${PROJECT_SOURCE_DIR}/.venv/bin/python ${PROJECT_SOURCE_DIR}/tests/check_dataset_tools.py
          $<TARGET_FILE:dataset_audit> $<TARGET_FILE:generate_graph>)
set_tests_properties(dataset_tools PROPERTIES TIMEOUT 120
  ENVIRONMENT "OPENBLAS_NUM_THREADS=1;OMP_NUM_THREADS=1;ASAN_OPTIONS=detect_leaks=1:halt_on_error=1;UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1")
add_test(NAME dataset_download_policy
  COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/check_download_policy.py)

add_library(graph_core src/graph.cpp)
target_link_libraries(graph_core PUBLIC project_options)
add_executable(graph_reference src/graph_reference.cpp)
target_link_libraries(graph_reference PRIVATE graph_core)
add_test(NAME reference_networkx COMMAND ${PROJECT_SOURCE_DIR}/.venv/bin/python ${PROJECT_SOURCE_DIR}/tests/check_reference.py $<TARGET_FILE:graph_reference>)
set_tests_properties(reference_networkx PROPERTIES TIMEOUT 180 ENVIRONMENT "OPENBLAS_NUM_THREADS=1;OMP_NUM_THREADS=1;ASAN_OPTIONS=detect_leaks=1:halt_on_error=1;UBSAN_OPTIONS=halt_on_error=1")
target_sources(graph_core PRIVATE src/codec.cpp)
add_executable(test_codec tests/test_codec.cpp)
target_link_libraries(test_codec PRIVATE graph_core)
add_test(NAME codec_and_compressed_bfs COMMAND test_codec)
set_tests_properties(codec_and_compressed_bfs PROPERTIES TIMEOUT 120)
target_sources(graph_core PRIVATE src/bfs.cpp)
add_executable(test_parallel tests/test_parallel.cpp)
target_link_libraries(test_parallel PRIVATE graph_core)
add_test(NAME parallel_bfs_and_partition COMMAND test_parallel)
set_tests_properties(parallel_bfs_and_partition PROPERTIES TIMEOUT 180 ENVIRONMENT "OMP_DYNAMIC=false;OMP_PROC_BIND=true;OMP_PLACES=cores;ASAN_OPTIONS=detect_leaks=1:halt_on_error=1;UBSAN_OPTIONS=halt_on_error=1")
add_executable(graph_bench src/graph_bench.cpp)
target_link_libraries(graph_bench PRIVATE graph_core)
add_test(NAME benchmark_harness COMMAND ${Python3_EXECUTABLE} ${PROJECT_SOURCE_DIR}/tests/check_harness.py $<TARGET_FILE:graph_bench>)
set_tests_properties(benchmark_harness PROPERTIES TIMEOUT 180 ENVIRONMENT "OMP_DYNAMIC=false;OMP_PROC_BIND=true;OMP_PLACES=cores;ASAN_OPTIONS=detect_leaks=1:halt_on_error=1;UBSAN_OPTIONS=halt_on_error=1")
add_executable(bfs_probe src/bfs_probe.cpp)
target_link_libraries(bfs_probe PRIVATE graph_core)
