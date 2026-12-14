#include "bfs.hpp"
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <memory>
#include <numeric>
#include <omp.h>
#include <stdexcept>

namespace graphlab {
std::vector<std::size_t> partition_prefix(const std::vector<Offset> &prefix, int threads) {
    if (threads < 1 || prefix.empty() || prefix.front() != 0)
        throw std::runtime_error("invalid partition request");
    if (!std::is_sorted(prefix.begin(), prefix.end()))
        throw std::runtime_error("nonmonotone weights");
    const auto m = prefix.size() - 1;
    const auto total = prefix.back();
    std::vector<std::size_t> cut(static_cast<std::size_t>(threads) + 1, 0);
    cut.back() = m;
    std::size_t right = 0;
    for (int t = 1; t < threads; ++t) {
        if (total == 0) {
            cut[t] = m * static_cast<std::size_t>(t) / static_cast<std::size_t>(threads);
            continue;
        }
        // Quotient/remainder form avoids overflow of total*t.
        const auto p = static_cast<Offset>(threads), k = static_cast<Offset>(t);
        const auto target = (total / p) * k + ((total % p) * k) / p;
        while (right < m && prefix[right] < target)
            ++right;
        auto chosen = right;
        if (right && target - prefix[right - 1] <= prefix[right] - target)
            chosen = right - 1;
        cut[t] = std::max(cut[t - 1], chosen);
    }
    return cut;
}
std::uint64_t distance_hash(const std::vector<Vertex> &distances) {
    std::uint64_t hash = 1469598103934665603ULL;
    for (auto d : distances) {
        for (unsigned b = 0; b < 4; ++b) {
            hash ^= (d >> (8 * b)) & 255U;
            hash *= 1099511628211ULL;
        }
    }
    return hash;
}
namespace {
struct alignas(64) Work {
    Offset blocks = 0, edges = 0, bytes = 0;
    double seconds = 0;
};
template <bool encoded> BfsResult serial(const CSR &g, const Compressed &c, Vertex source) {
    BfsResult result;
    result.distances.assign(g.size(), unreachable);
    std::vector<Vertex> queue;
    queue.reserve(g.size());
    result.distances[source] = 0;
    queue.push_back(source);
    const auto start = std::chrono::steady_clock::now();
    for (std::size_t head = 0; head < queue.size(); ++head) {
        const auto v = queue[head];
        auto visit = [&](Vertex u) {
            if (result.distances[u] == unreachable) {
                result.distances[u] = result.distances[v] + 1;
                queue.push_back(u);
            }
        };
        if constexpr (encoded) {
            for (Vertex b = 0; b < c.blocks(v); ++b)
                decode_stream(c, v, c.block(v, b), visit);
        } else
            for (Offset j = g.offsets[v]; j < g.offsets[v + 1]; ++j)
                visit(g.neighbors[j]);
    }
    result.seconds =
        std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    result.workspace_bytes = sizeof(result) + result.distances.capacity() * sizeof(Vertex) +
                             sizeof(queue) + queue.capacity() * sizeof(Vertex);
    return result;
}
template <bool encoded, bool diagnostic>
BfsResult parallel(const CSR &g, const Compressed &c, Vertex source, char scheduler, int threads) {
    BfsResult result;
    result.distances.resize(g.size());
    auto distance = std::make_unique<std::atomic<Vertex>[]>(g.size());
    for (std::size_t v = 0; v < g.size(); ++v)
        distance[v].store(unreachable, std::memory_order_relaxed);
    distance[source].store(0, std::memory_order_relaxed);
    std::vector<Vertex> frontier{source}, next;
    frontier.reserve(g.size());
    next.reserve(g.size());
    std::vector<std::vector<Vertex>> local(static_cast<std::size_t>(threads));
    for (auto &q : local)
        q.reserve(g.size() / static_cast<std::size_t>(threads) + 1);
    std::vector<BlockTask> active;
    std::vector<Offset> prefix;
    std::size_t active_block_count = 0;
    std::vector<std::size_t> cuts(static_cast<std::size_t>(threads) + 1),
        merge(static_cast<std::size_t>(threads) + 1);
    std::vector<Work> work(static_cast<std::size_t>(threads));
    std::vector<unsigned> hits;
    unsigned level = 0;
    bool stop = false;
    int actual = 0;
    double schedule_seconds = 0;
    const auto start = std::chrono::steady_clock::now();
#pragma omp parallel num_threads(threads) shared(actual, stop, level, schedule_seconds, active_block_count)
    {
        const int tid = omp_get_thread_num();
#pragma omp single
        actual = omp_get_num_threads();
        while (true) {
#pragma omp single
            {
                stop = frontier.empty() || actual != threads;
                if (!stop) {
                    double before = 0;
                    if constexpr (diagnostic)
                        before = omp_get_wtime();
                    std::sort(frontier.begin(), frontier.end());
                    active.clear();
                    active_block_count = 0;
                    const bool per_vertex = scheduler == '1' || scheduler == '2';
                    if (per_vertex) {
                        if constexpr (diagnostic)
                            for (const auto v : frontier)
                                active_block_count += c.blocks(v);
                    } else {
                        for (const auto v : frontier)
                            for (Vertex b = 0; b < c.blocks(v); ++b) {
                                const auto block = c.block(v, b);
                                active.push_back({v, block.count,
                                                  g.offsets[v] + static_cast<Offset>(b) * block_size,
                                                  block.begin, block.end});
                            }
                        active_block_count = active.size();
                    }
                    if (scheduler != 'D' && !per_vertex) {
                        prefix.resize(active.size() + 1);
                        prefix[0] = 0;
                        for (std::size_t j = 0; j < active.size(); ++j)
                            prefix[j + 1] = prefix[j] + (scheduler == 'B' ? active[j].byte_end -
                                                                                active[j].byte_begin
                                                                          : active[j].count);
                        cuts = partition_prefix(prefix, threads);
                    }
                    if constexpr (diagnostic) {
                        schedule_seconds = omp_get_wtime() - before;
                        hits.assign(per_vertex ? frontier.size() : active.size(), 0);
                    }
                }
            }
            if (stop)
                break;
            local[tid].clear();
            Work own;
            double before = 0;
            if constexpr (diagnostic)
                before = omp_get_wtime();
            auto process = [&](std::size_t index) {
                const auto &block = active[index];
                auto visit = [&](Vertex u) {
                    // A relaxed read avoids a cache-line ownership request for
                    // already discovered vertices. CAS still owns every discovery.
                    if (distance[u].load(std::memory_order_relaxed) == unreachable) {
                        Vertex expected = unreachable;
                        if (distance[u].compare_exchange_strong(expected, level + 1,
                                                                std::memory_order_relaxed,
                                                                std::memory_order_relaxed))
                            local[tid].push_back(u);
                    }
                };
                if constexpr (encoded)
                    decode_stream(c, block.source, {block.byte_begin, block.byte_end, block.count},
                                  visit);
                else
                    for (Offset j = block.csr_begin; j < block.csr_begin + block.count; ++j)
                        visit(g.neighbors[j]);
                if constexpr (diagnostic) {
                    ++own.blocks;
                    own.edges += block.count;
                    own.bytes += block.byte_end - block.byte_begin;
#pragma omp atomic update
                    hits[index] += 1;
                }
            };
            auto process_vertex = [&](std::size_t index) {
                const Vertex v = frontier[index];
                const auto degree = g.offsets[v + 1] - g.offsets[v];
                if constexpr (diagnostic) {
                    own.blocks += c.blocks(v);
                    own.edges += degree;
                    own.bytes += c.offsets[v + 1] - c.offsets[v];
#pragma omp atomic update
                    hits[index] += 1;
                }
                auto visit = [&](Vertex u) {
                    if (distance[u].load(std::memory_order_relaxed) == unreachable) {
                        Vertex expected = unreachable;
                        if (distance[u].compare_exchange_strong(expected, level + 1,
                                                                std::memory_order_relaxed,
                                                                std::memory_order_relaxed))
                            local[tid].push_back(u);
                    }
                };
                if constexpr (encoded) {
                    for (Vertex b = 0; b < c.blocks(v); ++b)
                        decode_stream(c, v, c.block(v, b), visit);
                } else {
                    for (Offset j = g.offsets[v]; j < g.offsets[v + 1]; ++j)
                        visit(g.neighbors[j]);
                }
            };
            if (scheduler == '1') {
#pragma omp for schedule(static) nowait
                for (std::size_t j = 0; j < frontier.size(); ++j)
                    process_vertex(j);
            } else if (scheduler == '2') {
#pragma omp for schedule(dynamic, 1) nowait
                for (std::size_t j = 0; j < frontier.size(); ++j)
                    process_vertex(j);
            } else if (scheduler == 'D') {
#pragma omp for schedule(dynamic, 1) nowait
                for (std::size_t j = 0; j < active.size(); ++j)
                    process(j);
            } else
                for (std::size_t j = cuts[tid]; j < cuts[tid + 1]; ++j)
                    process(j);
            if constexpr (diagnostic) {
                own.seconds = omp_get_wtime() - before;
                work[tid] = own;
            }
#pragma omp barrier
#pragma omp single
            {
                merge[0] = 0;
                for (int t = 0; t < threads; ++t)
                    merge[t + 1] = merge[t] + local[t].size();
                next.resize(merge.back());
                if constexpr (diagnostic) {
                    for (auto count : hits)
                        if (count != 1)
                            result.task_coverage = false;
                    for (int t = 0; t < threads; ++t)
                        result.samples.push_back({level, frontier.size(), active_block_count, t,
                                                  work[t].blocks, work[t].edges, work[t].bytes,
                                                  work[t].seconds, schedule_seconds});
                }
            }
            std::copy(local[tid].begin(), local[tid].end(),
                      next.begin() + static_cast<std::ptrdiff_t>(merge[tid]));
#pragma omp barrier
#pragma omp single
            {
                frontier.swap(next);
                ++level;
            }
        }
    }
    result.seconds =
        std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    if (actual != threads)
        throw std::runtime_error("OpenMP team size differs from requested threads");
    if (!result.task_coverage)
        throw std::runtime_error("scheduled task coverage failed");
    result.levels = level;
    for (std::size_t v = 0; v < g.size(); ++v)
        result.distances[v] = distance[v].load(std::memory_order_relaxed);
    result.workspace_bytes =
        sizeof(result) + g.size() * sizeof(std::atomic<Vertex>) +
        result.distances.capacity() * sizeof(Vertex) + sizeof(frontier) + sizeof(next) +
        (frontier.capacity() + next.capacity()) * sizeof(Vertex) + sizeof(local) +
        local.capacity() * sizeof(std::vector<Vertex>) + sizeof(active) +
        active.capacity() * sizeof(BlockTask) + sizeof(prefix) +
        prefix.capacity() * sizeof(Offset) + sizeof(cuts) + sizeof(merge) +
        (cuts.capacity() + merge.capacity()) * sizeof(std::size_t) + sizeof(work) +
        work.capacity() * sizeof(Work) + sizeof(hits) + hits.capacity() * sizeof(unsigned) +
        result.samples.capacity() * sizeof(ThreadSample);
    for (const auto &q : local)
        result.workspace_bytes += q.capacity() * sizeof(Vertex);
    return result;
}
} // namespace
BfsResult run_bfs(const CSR &g, const Compressed &c, Vertex source, bool encoded, char scheduler,
                  int threads, bool diagnose) {
    if (source >= g.size() || g.size() != c.size() || threads < 1 || threads > 8 ||
        std::string("S12EDB").find(scheduler) == std::string::npos)
        throw std::runtime_error("invalid BFS configuration");
    BfsResult r;
    if (scheduler == 'S')
        r = encoded ? serial<true>(g, c, source) : serial<false>(g, c, source);
    else if (encoded)
        r = diagnose ? parallel<true, true>(g, c, source, scheduler, threads)
                     : parallel<true, false>(g, c, source, scheduler, threads);
    else
        r = diagnose ? parallel<false, true>(g, c, source, scheduler, threads)
                     : parallel<false, false>(g, c, source, scheduler, threads);
    for (std::size_t v = 0; v < g.size(); ++v)
        if (r.distances[v] != unreachable) {
            ++r.reached;
            r.examined_arcs += g.offsets[v + 1] - g.offsets[v];
            r.levels = std::max(r.levels, r.distances[v] + 1);
        }
    return r;
}
} // namespace graphlab
