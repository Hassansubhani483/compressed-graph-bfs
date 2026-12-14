#include "graph.hpp"
#include <iostream>
#include <stdexcept>
int main(int argc, char **argv) {
    try {
        if (argc != 3)
            throw std::runtime_error("usage: graph_reference EDGE_FILE SOURCE");
        const auto g = graphlab::load_graph(argv[1]);
        const auto d =
            graphlab::serial_csr_bfs(g, static_cast<graphlab::Vertex>(std::stoul(argv[2])));
        std::cout << "{\"vertices\":" << g.size() << ",\"arcs\":" << g.arcs()
                  << ",\"csr_bytes\":" << g.bytes() << ",\"original_ids\":[";
        for (std::size_t i = 0; i < g.size(); ++i)
            std::cout << (i ? "," : "") << g.original_ids[i];
        std::cout << "],\"distances\":[";
        for (std::size_t i = 0; i < d.size(); ++i)
            std::cout << (i ? "," : "")
                      << (d[i] == graphlab::unreachable ? -1 : static_cast<std::int64_t>(d[i]));
        std::cout << "]}\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
