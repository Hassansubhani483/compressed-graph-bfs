#include "codec.hpp"
#include <iostream>
#include <random>
#include <stdexcept>
using namespace graphlab;
void require(bool condition, const char *label) {
    if (!condition)
        throw std::runtime_error(label);
}
template <class F> void rejects(F f) {
    bool failed = false;
    try {
        f();
    } catch (const std::exception &) {
        failed = true;
    }
    require(failed, "malformed input was accepted");
}
int main() {
    try {
        const std::vector<std::uint64_t> values = {
            0,       1,       127,       128,       16383,      16384,
            2097151, 2097152, 268435455, 268435456, UINT32_MAX, 2ULL * UINT32_MAX};
        for (auto value : values) {
            std::vector<std::uint8_t> bytes;
            encode_varint(value, bytes);
            Offset at = 0;
            require(decode_varint(bytes, at, bytes.size(), 2ULL * UINT32_MAX) == value &&
                        at == bytes.size(),
                    "variable-byte round trip");
        }
        for (const auto &bytes :
             std::vector<std::vector<std::uint8_t>>{{},
                                                    {128},
                                                    {128, 0},
                                                    {129, 128, 0},
                                                    {255, 255, 255, 255, 255, 0},
                                                    {255, 255, 255, 255, 127}})
            rejects([&] {
                Offset at = 0;
                decode_varint(bytes, at, bytes.size(), 2ULL * UINT32_MAX);
            });
        rejects([&] {
            std::vector<std::uint8_t> out;
            encode_varint(2ULL * UINT32_MAX + 1, out);
        });
        std::size_t sources = 0;
        for (Vertex degree : std::vector<Vertex>{0, 1, 2, 255, 256, 257, 511, 512, 513, 4097}) {
            std::vector<std::pair<Vertex, Vertex>> edges;
            for (Vertex u = 1; u <= degree; ++u)
                edges.emplace_back(0, u);
            if (degree)
                edges.emplace_back(degree, degree);
            const auto g = make_csr(edges, degree + 3);
            const auto c = compress(g);
            validate_compressed(c, &g);
            for (auto source : std::vector<Vertex>{0, degree, degree + 2}) {
                require(serial_csr_bfs(g, source) == serial_compressed_bfs(c, source),
                        "compressed BFS mismatch");
                ++sources;
            }
            if (!c.data.empty()) {
                auto bad = c;
                bad.data.pop_back();
                rejects([&] { validate_compressed(bad); });
                bad = c;
                bad.offsets[0] = 1;
                rejects([&] { validate_compressed(bad); });
            }
        }
        std::mt19937 rng(42);
        for (unsigned trial = 0; trial < 30; ++trial) {
            Vertex n = static_cast<Vertex>(1 + rng() % 150);
            std::vector<std::pair<Vertex, Vertex>> edges;
            for (unsigned e = 0; e < 600; ++e)
                edges.emplace_back(rng() % n, rng() % n);
            const auto g = make_csr(edges, n);
            const auto c = compress(g);
            validate_compressed(c, &g);
            for (unsigned k = 0; k < 5; ++k) {
                const auto v = static_cast<Vertex>(rng() % n);
                require(serial_csr_bfs(g, v) == serial_compressed_bfs(c, v),
                        "random compressed BFS mismatch");
                ++sources;
            }
        }
        const auto empty = make_csr({}, 0);
        validate_compressed(compress(empty), &empty);
        std::cout
            << "PASS: 1-5 byte boundaries, signed restarts, malformed streams, block boundaries, "
            << sources << " compressed BFS comparisons\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "FAIL: " << e.what() << '\n';
        return 1;
    }
}
