// Original environment smoke test, authored with OpenAI Codex assistance.
// This verifies the OpenMP toolchain; it is not a graph performance benchmark.
#include <omp.h>

#include <charconv>
#include <cstdint>
#include <iostream>
#include <string_view>
#include <system_error>
#include <vector>

int main(int argc, char** argv) {
    int expected_threads = 0;
    if (argc > 2) {
        std::cerr << "Usage: openmp_hello [expected_threads]\n";
        return 2;
    }
    if (argc == 2) {
        const std::string_view arg(argv[1]);
        const auto result = std::from_chars(arg.data(), arg.data() + arg.size(), expected_threads);
        if (result.ec != std::errc{} || result.ptr != arg.data() + arg.size() || expected_threads < 1) {
            std::cerr << "expected_threads must be a positive integer\n";
            return 2;
        }
    }
    const int max_threads = omp_get_max_threads();
    const int num_procs = omp_get_num_procs();
    std::cout << "_OPENMP=" << _OPENMP << '\n'
              << "omp_get_max_threads()=" << max_threads << '\n'
              << "omp_get_num_procs()=" << num_procs << '\n'
              << "omp_get_num_places()=" << omp_get_num_places() << '\n';

    // Separate byte objects are safe for concurrent writes; avoid vector<bool>.
    std::vector<unsigned char> visited(static_cast<std::size_t>(max_threads), 0);
    int observed_threads = 0;
    std::int64_t sum = 0;
    constexpr std::int64_t n = 100000;
#pragma omp parallel reduction(+:sum)
    {
        const int tid = omp_get_thread_num();
        visited[static_cast<std::size_t>(tid)] = 1;
#pragma omp single
        observed_threads = omp_get_num_threads();
#pragma omp for schedule(static)
        for (std::int64_t i = 1; i <= n; ++i) {
            sum += i;
        }
    }
    std::cout << "observed_threads=" << observed_threads << '\n';
    for (int tid = 0; tid < observed_threads; ++tid) {
        if (visited[static_cast<std::size_t>(tid)] != 1) {
            std::cerr << "Missing thread " << tid << '\n';
            return 1;
        }
        std::cout << "Hello from OpenMP thread " << tid << " of " << observed_threads << '\n';
    }
    if (expected_threads != 0 && observed_threads != expected_threads) {
        std::cerr << "Expected " << expected_threads << " threads, observed " << observed_threads << '\n';
        return 1;
    }
    if (sum != n * (n + 1) / 2) {
        std::cerr << "Incorrect reduction result\n";
        return 1;
    }
    std::cout << "reduction_sum=" << sum << "\nOpenMP smoke test: PASS\n";
    return 0;
}
