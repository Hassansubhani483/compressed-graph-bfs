#include "bfs.hpp"
#include <iostream>
#include <numeric>
#include <random>
#include <stdexcept>
using namespace graphlab;
void require(bool c, const char *message) {
    if (!c)
        throw std::runtime_error(message);
}
std::vector<std::size_t> partition(const std::vector<Offset> &w, int p) {
    std::vector<Offset> prefix(w.size() + 1, 0);
    std::partial_sum(w.begin(), w.end(), prefix.begin() + 1);
    return partition_prefix(prefix, p);
}
Offset maximum_load(const std::vector<Offset> &w, const std::vector<std::size_t> &cut) {
    Offset maximum = 0;
    for (std::size_t t = 0; t + 1 < cut.size(); ++t)
        maximum =
            std::max(maximum, std::accumulate(w.begin() + static_cast<std::ptrdiff_t>(cut[t]),
                                              w.begin() + static_cast<std::ptrdiff_t>(cut[t + 1]),
                                              Offset{0}));
    return maximum;
}
int main() {
    try {
        std::mt19937 rng(20261203);
        for (unsigned trial = 0; trial < 1000; ++trial) {
            std::vector<Offset> w(rng() % 200);
            for (auto &x : w)
                x = rng() % 1000;
            for (int p : std::vector<int>{1, 2, 4, 8}) {
                const auto cuts = partition(w, p);
                std::vector<unsigned> coverage(w.size(), 0);
                require(cuts.front() == 0 && cuts.back() == w.size(), "partition endpoints");
                for (int t = 0; t < p; ++t) {
                    require(cuts[t] <= cuts[t + 1], "overlapping partition");
                    for (auto j = cuts[t]; j < cuts[t + 1]; ++j)
                        ++coverage[j];
                }
                for (auto n : coverage)
                    require(n == 1, "partition coverage");
            }
        }
        for (const auto &w : std::vector<std::vector<Offset>>{
                 {}, {0, 0}, {1}, {1, 1000000, 1}, {UINT64_MAX - 100, 50, 50}})
            for (int p : std::vector<int>{1, 2, 4, 8})
                require(partition(w, p).back() == w.size(), "partition edge case");
        const std::vector<Offset> bytes = {768, 768, 256, 256, 256, 256, 256, 256}, edges(8, 256);
        const auto edge_load = maximum_load(bytes, partition(edges, 2)),
                   byte_load = maximum_load(bytes, partition(bytes, 2));
        require(edge_load == 2048 && byte_load == 1536, "heterogeneous-weight mechanism");
        std::size_t comparisons = 0;
        for (unsigned trial = 0; trial < 12; ++trial) {
            const Vertex n = trial == 0 ? 1100 : static_cast<Vertex>(1 + rng() % 300);
            std::vector<std::pair<Vertex, Vertex>> records;
            if (trial == 0)
                for (Vertex v = 1; v < 1026; ++v)
                    records.emplace_back(0, v);
            else
                for (unsigned e = 0; e < trial * 40; ++e)
                    records.emplace_back(rng() % n, rng() % n);
            const auto g = make_csr(records, n);
            const auto c = compress(g);
            validate_compressed(c, &g);
            for (unsigned source_index = 0; source_index < 3; ++source_index) {
                const auto source = trial == 0 ? Vertex{0} : static_cast<Vertex>(rng() % n);
                const auto expected = serial_csr_bfs(g, source);
                for (int threads : std::vector<int>{1, 2, 4})
                    for (char scheduler : std::string("12EDB"))
                        for (bool encoded : {false, true})
                            for (unsigned repeat = 0; repeat < 2; ++repeat) {
                                const auto result =
                                    run_bfs(g, c, source, encoded, scheduler, threads, repeat == 0);
                                require(result.distances == expected, "parallel distance mismatch");
                                require(result.task_coverage, "scheduled task coverage mismatch");
                                if (repeat == 0) {
                                    Offset examined = 0;
                                    for (const auto &sample : result.samples)
                                        examined += sample.edges;
                                    require(examined == result.examined_arcs,
                                            "diagnostic arc count mismatch");
                                }
                                ++comparisons;
                            }
            }
        }
        std::cout << "PASS: 4000 randomized partition cases; heterogeneous fixture max bytes E="
                  << edge_load << ", B=" << byte_load << " (mechanism only); " << comparisons
                  << " repeated BFS comparisons at 1/2/4 threads\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
