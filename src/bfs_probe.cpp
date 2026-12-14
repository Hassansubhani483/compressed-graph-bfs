// Auxiliary Linux probe: isolate graph residency and optionally gate perf events.
// Counter scope includes serial BFS allocation/reset; it excludes loading,
// encoding, reference construction and distance hashing. It is separate from
// the fixed headline OpenMP timing matrix.
#include "bfs.hpp"
#include <algorithm>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <malloc.h>
#include <stdexcept>
#include <string>
#include <sys/resource.h>

using namespace graphlab;
long current_rss() {
    std::ifstream status("/proc/self/status");
    std::string key, line;
    long value = 0;
    while (status >> key) {
        if (key == "VmRSS:") {
            status >> value;
            return value;
        }
        std::getline(status, line);
    }
    throw std::runtime_error("VmRSS unavailable");
}
int main(int argc, char **argv) {
    try {
        if (argc != 6 && argc != 8)
            throw std::runtime_error("usage: bfs_probe INPUT csr|compressed SOURCE REPEATS "
                                     "OUTPUT_JSON [CONTROL_FIFO ACK_FIFO]");
        const std::string format = argv[2];
        if (format != "csr" && format != "compressed")
            throw std::runtime_error("invalid format");
        const bool encoded = format == "compressed";
        const auto source = static_cast<Vertex>(std::stoul(argv[3]));
        const auto repeats = std::stoul(argv[4]);
        if (!repeats || repeats > 1000)
            throw std::runtime_error("invalid repetitions");
        auto g = load_graph(argv[1]);
        const auto vertices = g.size(), arcs = g.arcs();
        const auto expected = distance_hash(serial_csr_bfs(g, source));
        Compressed c;
        if (encoded) {
            c = compress(g);
            validate_compressed(c, &g);
            g = CSR{};
        } else {
            std::vector<Vertex>().swap(g.original_ids);
        }
        const auto graph_bytes = encoded ? c.bytes() : g.bytes();
        malloc_trim(0);
        const auto resident_graph = current_rss();
        std::ofstream control;
        std::ifstream ack;
        if (argc == 8) {
            control.open(argv[6]);
            ack.open(argv[7]);
            if (!control || !ack)
                throw std::runtime_error("perf FIFO open failed");
        }
        auto event = [&](const char *command) {
            if (argc == 8) {
                control << command << '\n' << std::flush;
                std::string answer;
                if (!std::getline(ack, answer))
                    throw std::runtime_error("perf acknowledgment stream closed");
                // Some perf versions include the string terminator after each ack line.
                answer.erase(std::remove(answer.begin(), answer.end(), '\0'), answer.end());
                if (answer != "ack")
                    throw std::runtime_error("unexpected perf acknowledgment: " + answer);
            }
        };
        double total_seconds = 0;
        long resident_with_result = resident_graph;
        for (unsigned long repeat = 0; repeat < repeats; ++repeat) {
            event("enable");
            const auto start = std::chrono::steady_clock::now();
            const auto distances =
                encoded ? serial_compressed_bfs(c, source) : serial_csr_bfs(g, source);
            total_seconds +=
                std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
            event("disable");
            if (distance_hash(distances) != expected) {
                throw std::runtime_error("probe distance mismatch");
            }
            resident_with_result = std::max(resident_with_result, current_rss());
        }
        rusage usage{};
        getrusage(RUSAGE_SELF, &usage);
        std::ofstream out(argv[5]);
        if (!out)
            throw std::runtime_error("probe output open failed");
        out << std::setprecision(12) << "{\"format\":\"" << format << "\",\"vertices\":" << vertices
            << ",\"arcs\":" << arcs << ",\"source\":" << source << ",\"repeats\":" << repeats
            << ",\"graph_bytes\":" << graph_bytes << ",\"rss_graph_only_kib\":" << resident_graph
            << ",\"rss_with_distance_result_kib\":" << resident_with_result
            << ",\"whole_process_peak_kib\":" << usage.ru_maxrss
            << ",\"wrapper_seconds_sum\":" << total_seconds << ",\"distance_hash\":" << expected
            << ",\"correct\":true,\"perf_gated\":" << (argc == 8 ? "true" : "false")
            << ",\"counter_scope\":\"serial BFS including allocation/reset, excluding "
               "preprocessing and hashing\"}\n";
        std::cout << format << ": isolated graph RSS " << resident_graph << " KiB; " << repeats
                  << " exact BFS checks passed\n";
        return 0;
    } catch (const std::exception &e) {
        std::cerr << "bfs_probe: " << e.what() << '\n';
        return 1;
    }
}
