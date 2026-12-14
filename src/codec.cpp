// Original implementation inspired by independent block decoding in Ligra+
// (Shun, Dhulipala, Blelloch, DCC 2015). Our first delta uses ZigZag, and our
// headers/layout differ from the paper. No Ligra implementation was copied.
#include "codec.hpp"
#include <algorithm>
#include <limits>

namespace graphlab {
namespace {
constexpr std::uint64_t largest_delta = 2ULL * UINT32_MAX;
Offset read_offset(const std::vector<std::uint8_t> &data, Offset pos) {
    if (pos > data.size() || data.size() - pos < 8)
        throw std::runtime_error("truncated restart offset");
    Offset value = 0;
    for (unsigned i = 0; i < 8; ++i)
        value |= static_cast<Offset>(data[pos + i]) << (8 * i);
    return value;
}
void write_offset(std::vector<std::uint8_t> &data, Offset pos, Offset value) {
    for (unsigned i = 0; i < 8; ++i)
        data[pos + i] = static_cast<std::uint8_t>(value >> (8 * i));
}
} // namespace
void encode_varint(std::uint64_t value, std::vector<std::uint8_t> &out) {
    if (value > largest_delta)
        throw std::runtime_error("integer exceeds codec range");
    do {
        auto byte = static_cast<std::uint8_t>(value & 127U);
        value >>= 7;
        if (value)
            byte |= 128U;
        out.push_back(byte);
    } while (value);
}
std::uint64_t decode_varint(const std::vector<std::uint8_t> &in, Offset &cursor, Offset end,
                            std::uint64_t maximum) {
    if (end > in.size() || cursor > end)
        throw std::runtime_error("invalid stream bounds");
    std::uint64_t value = 0;
    for (unsigned i = 0; i < 5; ++i) {
        if (cursor >= end)
            throw std::runtime_error("truncated variable-byte value");
        const auto byte = in[cursor++];
        value |= static_cast<std::uint64_t>(byte & 127U) << (7 * i);
        if (!(byte & 128U)) {
            if ((i && (byte & 127U) == 0) || value > maximum)
                throw std::runtime_error("noncanonical or overflowing variable-byte value");
            return value;
        }
    }
    throw std::runtime_error("overlong variable-byte value");
}
EncodedBlock Compressed::block(Vertex v, Vertex index) const {
    if (block_limit == 0 || v >= size())
        throw std::runtime_error("invalid block request");
    const auto n = blocks(v);
    if (index >= n)
        throw std::runtime_error("block index out of range");
    const Offset header = 8ULL * (n - 1), base = offsets[v];
    const Offset relative = index ? read_offset(data, base + 8ULL * (index - 1)) : header;
    const Offset next =
        index + 1 < n ? read_offset(data, base + 8ULL * index) : offsets[v + 1] - base;
    if (relative < header || relative >= next || next > offsets[v + 1] - base)
        throw std::runtime_error("invalid block offset");
    return {base + relative, base + next,
            std::min(block_limit, static_cast<Vertex>(degrees[v] - index * block_limit))};
}
Compressed compress(const CSR &g) {
    validate_csr(g);
    Compressed c;
    c.offsets.assign(g.size() + 1, 0);
    c.degrees.resize(g.size());
    for (std::size_t source = 0; source < g.size(); ++source) {
        const auto v = static_cast<Vertex>(source);
        const auto degree = g.offsets[v + 1] - g.offsets[v];
        if (degree > UINT32_MAX)
            throw std::runtime_error("degree exceeds codec range");
        c.degrees[v] = static_cast<Vertex>(degree);
        c.offsets[v] = c.data.size();
        const auto n = c.blocks(v);
        if (n)
            c.data.resize(c.data.size() + 8ULL * (n - 1), 0);
        for (Vertex b = 0; b < n; ++b) {
            if (b)
                write_offset(c.data, c.offsets[v] + 8ULL * (b - 1), c.data.size() - c.offsets[v]);
            const auto start = g.offsets[v] + static_cast<Offset>(b) * block_size;
            const auto end = std::min(start + block_size, g.offsets[v + 1]);
            const auto first =
                static_cast<std::int64_t>(g.neighbors[start]) - static_cast<std::int64_t>(v);
            encode_varint(first < 0 ? static_cast<std::uint64_t>(-first) * 2 - 1
                                    : static_cast<std::uint64_t>(first) * 2,
                          c.data);
            for (auto j = start + 1; j < end; ++j)
                encode_varint(g.neighbors[j] - g.neighbors[j - 1], c.data);
        }
        c.offsets[v + 1] = c.data.size();
    }
    c.data.shrink_to_fit();
    return c;
}
std::vector<Vertex> decode_checked(const Compressed &c, Vertex source, Vertex index) {
    const auto b = c.block(source, index);
    Offset cursor = b.begin;
    const auto z = decode_varint(c.data, cursor, b.end, largest_delta);
    const auto delta =
        (z & 1U) ? -static_cast<std::int64_t>((z >> 1) + 1) : static_cast<std::int64_t>(z >> 1);
    const auto signed_neighbor = static_cast<std::int64_t>(source) + delta;
    if (signed_neighbor < 0 || static_cast<std::uint64_t>(signed_neighbor) >= c.size())
        throw std::runtime_error("decoded first neighbor out of range");
    std::vector<Vertex> values;
    values.reserve(b.count);
    values.push_back(static_cast<Vertex>(signed_neighbor));
    for (Vertex i = 1; i < b.count; ++i) {
        const auto gap = decode_varint(c.data, cursor, b.end, UINT32_MAX);
        const auto next = static_cast<std::uint64_t>(values.back()) + gap;
        if (gap == 0 || next >= c.size())
            throw std::runtime_error("invalid neighbor gap");
        values.push_back(static_cast<Vertex>(next));
    }
    if (cursor != b.end)
        throw std::runtime_error("trailing bytes in encoded block");
    return values;
}
void validate_compressed(const Compressed &c, const CSR *expected) {
    if (c.block_limit != block_size || c.offsets.size() != c.size() + 1 || c.offsets.front() != 0 ||
        c.offsets.back() != c.data.size())
        throw std::runtime_error("invalid compressed metadata");
    if (expected && expected->size() != c.size())
        throw std::runtime_error("round-trip vertex mismatch");
    for (std::size_t source = 0; source < c.size(); ++source) {
        const auto v = static_cast<Vertex>(source);
        if (c.offsets[v] > c.offsets[v + 1])
            throw std::runtime_error("decreasing compressed offsets");
        if (!c.degrees[v] && c.offsets[v] != c.offsets[v + 1])
            throw std::runtime_error("bytes on isolated vertex");
        if (expected && c.degrees[v] != expected->offsets[v + 1] - expected->offsets[v])
            throw std::runtime_error("round-trip degree mismatch");
        Offset count = 0;
        Vertex previous = 0;
        for (Vertex b = 0; b < c.blocks(v); ++b) {
            const auto values = decode_checked(c, v, b);
            if (count && values.front() <= previous)
                throw std::runtime_error("block restart order violation");
            for (const auto u : values) {
                if (expected && u != expected->neighbors[expected->offsets[v] + count])
                    throw std::runtime_error("round-trip adjacency mismatch");
                ++count;
            }
            previous = values.back();
            std::vector<Vertex> fast;
            decode_stream(c, v, c.block(v, b), [&](Vertex u) { fast.push_back(u); });
            if (fast != values)
                throw std::runtime_error("checked/streaming decoder disagreement");
        }
        if (count != c.degrees[v])
            throw std::runtime_error("decoded degree mismatch");
    }
}
std::vector<Vertex> serial_compressed_bfs(const Compressed &c, Vertex source) {
    if (source >= c.size())
        throw std::runtime_error("BFS source out of range");
    std::vector<Vertex> distances(c.size(), unreachable), queue;
    queue.reserve(c.size());
    distances[source] = 0;
    queue.push_back(source);
    for (std::size_t head = 0; head < queue.size(); ++head) {
        const auto v = queue[head];
        for (Vertex b = 0; b < c.blocks(v); ++b)
            decode_stream(c, v, c.block(v, b), [&](Vertex u) {
                if (distances[u] == unreachable) {
                    distances[u] = distances[v] + 1;
                    queue.push_back(u);
                }
            });
    }
    return distances;
}
} // namespace graphlab
