#pragma once
#include "codec.hpp"
#include <string>

namespace graphlab {
struct BlockTask {
    Vertex source, count;
    Offset csr_begin, byte_begin, byte_end;
};
// Same nearest-prefix partitioner for E and B. Each interval is [cut[t],cut[t+1]).
std::vector<std::size_t> partition_prefix(const std::vector<Offset> &prefix, int threads);
struct ThreadSample {
    unsigned level;
    std::size_t frontier, active_blocks;
    int thread;
    Offset blocks, edges, bytes;
    double worker_seconds, scheduling_seconds;
};
struct BfsResult {
    std::vector<Vertex> distances;
    std::vector<ThreadSample> samples;
    double seconds = 0;
    unsigned levels = 0;
    Offset reached = 0, examined_arcs = 0, workspace_bytes = 0;
    bool task_coverage = true;
};
BfsResult run_bfs(const CSR &graph, const Compressed &compressed, Vertex source, bool encoded,
                  char scheduler, int threads, bool diagnose = false);
std::uint64_t distance_hash(const std::vector<Vertex> &distances);
} // namespace graphlab
