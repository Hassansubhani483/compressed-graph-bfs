#include "graph.hpp"
#include <algorithm>
#include <charconv>
#include <fstream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string_view>

namespace graphlab {
namespace {
constexpr std::size_t max_vertices = 4194304, max_records = 6000000;
Vertex number(const std::string &word) {
    std::uint64_t value = 0;
    const auto parsed = std::from_chars(word.data(), word.data() + word.size(), value);
    if (parsed.ec != std::errc{} || parsed.ptr != word.data() + word.size() || value > max_vertices)
        throw std::runtime_error("invalid or excessive vertex ID/declaration: " + word);
    return static_cast<Vertex>(value);
}
} // namespace
CSR make_csr(std::vector<std::pair<Vertex, Vertex>> records, std::optional<Vertex> declared) {
    if (records.size() > max_records || (declared && *declared > max_vertices))
        throw std::runtime_error("graph exceeds laptop input limits");
    Vertex largest = 0;
    for (auto &edge : records) {
        if (edge.first >= max_vertices || edge.second >= max_vertices)
            throw std::runtime_error("vertex ID exceeds loader limit");
        largest = std::max(largest, std::max(edge.first, edge.second));
        if (edge.second < edge.first)
            std::swap(edge.first, edge.second);
    }
    if (declared && !records.empty() && largest >= *declared)
        throw std::runtime_error("edge outside declared vertex universe");
    std::sort(records.begin(), records.end());
    records.erase(std::unique(records.begin(), records.end()), records.end());
    CSR g;
    if (declared) {
        g.original_ids.resize(*declared);
        for (std::size_t i = 0; i < g.original_ids.size(); ++i)
            g.original_ids[i] = static_cast<Vertex>(i);
    } else if (!records.empty()) {
        std::vector<unsigned char> seen(static_cast<std::size_t>(largest) + 1, 0);
        for (const auto &e : records)
            seen[e.first] = seen[e.second] = 1;
        for (std::size_t i = 0; i < seen.size(); ++i)
            if (seen[i])
                g.original_ids.push_back(static_cast<Vertex>(i));
    }
    std::vector<Vertex> mapping(records.empty() ? 0 : static_cast<std::size_t>(largest) + 1,
                                unreachable);
    for (std::size_t i = 0; i < g.original_ids.size(); ++i)
        if (g.original_ids[i] < mapping.size())
            mapping[g.original_ids[i]] = static_cast<Vertex>(i);
    g.offsets.assign(g.original_ids.size() + 1, 0);
    for (auto &e : records) {
        e.first = mapping[e.first];
        e.second = mapping[e.second];
        ++g.offsets[static_cast<std::size_t>(e.first) + 1];
        if (e.first != e.second)
            ++g.offsets[static_cast<std::size_t>(e.second) + 1];
    }
    for (std::size_t i = 1; i < g.offsets.size(); ++i)
        g.offsets[i] += g.offsets[i - 1];
    g.neighbors.resize(g.offsets.back());
    auto cursor = g.offsets;
    for (const auto &e : records) {
        g.neighbors[cursor[e.first]++] = e.second;
        if (e.first != e.second)
            g.neighbors[cursor[e.second]++] = e.first;
    }
    for (std::size_t v = 0; v < g.size(); ++v)
        std::sort(g.neighbors.begin() + static_cast<std::ptrdiff_t>(g.offsets[v]),
                  g.neighbors.begin() + static_cast<std::ptrdiff_t>(g.offsets[v + 1]));
    validate_csr(g);
    return g;
}
CSR load_graph(const std::string &path) {
    std::ifstream in(path);
    if (!in)
        throw std::runtime_error("cannot open " + path);
    std::optional<Vertex> declared;
    std::vector<std::pair<Vertex, Vertex>> records;
    std::string line;
    std::size_t line_no = 0;
    while (std::getline(in, line)) {
        ++line_no;
        std::istringstream row(line);
        std::string a, b, extra;
        if (!(row >> a))
            continue;
        if (a.front() == '#') {
            if (a == "#" && (row >> b) && b == "graphlab_vertices") {
                if (!(row >> extra))
                    throw std::runtime_error("missing declared vertex count");
                const auto n = number(extra);
                if (declared && *declared != n)
                    throw std::runtime_error("conflicting vertex declarations");
                declared = n;
            }
            continue;
        }
        if (!(row >> b) || (row >> extra))
            throw std::runtime_error("expected two edge columns at line " +
                                     std::to_string(line_no));
        if (records.size() >= max_records)
            throw std::runtime_error("input record limit exceeded");
        records.emplace_back(number(a), number(b));
    }
    if (in.bad())
        throw std::runtime_error("input read failure");
    return make_csr(std::move(records), declared);
}
void validate_csr(const CSR &g) {
    if (g.offsets.empty() || g.offsets.front() != 0 || g.offsets.back() != g.neighbors.size())
        throw std::runtime_error("invalid CSR offsets");
    for (std::size_t v = 0; v < g.size(); ++v) {
        if (g.offsets[v] > g.offsets[v + 1])
            throw std::runtime_error("decreasing CSR offset");
        for (Offset j = g.offsets[v]; j < g.offsets[v + 1]; ++j) {
            if (g.neighbors[j] >= g.size())
                throw std::runtime_error("invalid CSR neighbor");
            if (j > g.offsets[v] && g.neighbors[j] <= g.neighbors[j - 1])
                throw std::runtime_error("CSR list not sorted and unique");
        }
    }
}
std::vector<Vertex> serial_csr_bfs(const CSR &g, Vertex source) {
    if (source >= g.size())
        throw std::runtime_error("BFS source out of range");
    std::vector<Vertex> distance(g.size(), unreachable), queue;
    queue.reserve(g.size());
    distance[source] = 0;
    queue.push_back(source);
    for (std::size_t head = 0; head < queue.size(); ++head) {
        const auto v = queue[head];
        for (Offset j = g.offsets[v]; j < g.offsets[v + 1]; ++j) {
            const auto u = g.neighbors[j];
            if (distance[u] == unreachable) {
                distance[u] = distance[v] + 1;
                queue.push_back(u);
            }
        }
    }
    return distance;
}
std::vector<Vertex> largest_component(const CSR &g) {
    std::vector<unsigned char> seen(g.size(), 0);
    std::vector<Vertex> largest, queue;
    for (std::size_t v = 0; v < g.size(); ++v)
        if (!seen[v]) {
            queue.clear();
            queue.push_back(static_cast<Vertex>(v));
            seen[v] = 1;
            for (std::size_t h = 0; h < queue.size(); ++h)
                for (Offset j = g.offsets[queue[h]]; j < g.offsets[queue[h] + 1]; ++j) {
                    const auto u = g.neighbors[j];
                    if (!seen[u]) {
                        seen[u] = 1;
                        queue.push_back(u);
                    }
                }
            if (queue.size() > largest.size())
                largest = queue;
        }
    std::sort(largest.begin(), largest.end());
    return largest;
}
} // namespace graphlab
