#pragma once
#include <cstdint>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace graphlab {
using Vertex = std::uint32_t;
using Offset = std::uint64_t;
constexpr Vertex unreachable = UINT32_MAX;
struct CSR {
    std::vector<Offset> offsets{0};
    std::vector<Vertex> neighbors;
    std::vector<Vertex> original_ids; // loader provenance, not required for traversal
    std::size_t size() const {
        return offsets.size() - 1;
    }
    Offset arcs() const {
        return neighbors.size();
    }
    Offset bytes() const {
        return offsets.size() * sizeof(Offset) + neighbors.size() * sizeof(Vertex);
    }
    Offset allocated_bytes() const {
        return sizeof(CSR) + offsets.capacity() * sizeof(Offset) +
               neighbors.capacity() * sizeof(Vertex) + original_ids.capacity() * sizeof(Vertex);
    }
};
CSR make_csr(std::vector<std::pair<Vertex, Vertex>> records,
             std::optional<Vertex> declared = std::nullopt);
CSR load_graph(const std::string &path);
void validate_csr(const CSR &graph);
std::vector<Vertex> serial_csr_bfs(const CSR &graph, Vertex source);
std::vector<Vertex> largest_component(const CSR &graph);
} // namespace graphlab
