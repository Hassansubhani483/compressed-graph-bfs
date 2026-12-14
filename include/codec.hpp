#pragma once
#include "graph.hpp"
#include <stdexcept>

namespace graphlab {
constexpr Vertex block_size = 256;
void encode_varint(std::uint64_t value, std::vector<std::uint8_t> &out);
std::uint64_t decode_varint(const std::vector<std::uint8_t> &in, Offset &cursor, Offset end,
                            std::uint64_t maximum);
struct EncodedBlock {
    Offset begin, end;
    Vertex count;
};
struct Compressed {
    Vertex block_limit = block_size;
    std::vector<Offset> offsets{0};
    std::vector<Vertex> degrees;
    // High-degree lists begin with uint64 little-endian restart offsets for
    // blocks 1..k-1. Low-degree lists have no restart header. Offsets are relative
    // to the start of this vertex's stream. Every block has its own first delta.
    std::vector<std::uint8_t> data;
    std::size_t size() const {
        return degrees.size();
    }
    Offset bytes() const {
        return sizeof(block_limit) + offsets.size() * sizeof(Offset) +
               degrees.size() * sizeof(Vertex) + data.size();
    }
    Offset allocated_bytes() const {
        return sizeof(Compressed) + offsets.capacity() * sizeof(Offset) +
               degrees.capacity() * sizeof(Vertex) + data.capacity();
    }
    Vertex blocks(Vertex v) const {
        return degrees[v] / block_limit + (degrees[v] % block_limit != 0);
    }
    EncodedBlock block(Vertex v, Vertex index) const;
};
Compressed compress(const CSR &graph);
void validate_compressed(const Compressed &graph, const CSR *expected = nullptr);
std::vector<Vertex> decode_checked(const Compressed &graph, Vertex source, Vertex index);
std::vector<Vertex> serial_compressed_bfs(const Compressed &graph, Vertex source);

// Streaming hot path. Only called for immutable graphs that passed complete
// validation. We never allocate a decompressed adjacency list during BFS.
template <class Visit>
inline void decode_stream(const Compressed &graph, Vertex source, const EncodedBlock &block,
                          Visit &&visit) {
    const auto *cursor = graph.data.data() + block.begin;
    auto read = [&]() {
        std::uint64_t value = 0;
        unsigned shift = 0;
        std::uint8_t byte;
        do {
            byte = *cursor++;
            value |= static_cast<std::uint64_t>(byte & 127U) << shift;
            shift += 7;
        } while (byte & 128U);
        return value;
    };
    const auto first = read();
    const auto delta = (first & 1U) ? -static_cast<std::int64_t>((first >> 1) + 1)
                                    : static_cast<std::int64_t>(first >> 1);
    Vertex neighbor = static_cast<Vertex>(static_cast<std::int64_t>(source) + delta);
    visit(neighbor);
    for (Vertex i = 1; i < block.count; ++i) {
        neighbor += static_cast<Vertex>(read());
        visit(neighbor);
    }
}
} // namespace graphlab
