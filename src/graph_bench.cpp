#include "bfs.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <stdexcept>
#include <sys/resource.h>
#include <thread>

using namespace graphlab;
namespace {
using Clock = std::chrono::steady_clock;
double elapsed(Clock::time_point start) {
    return std::chrono::duration<double>(Clock::now() - start).count();
}
long rss() {
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage))
        throw std::runtime_error("getrusage failed");
    return usage.ru_maxrss;
}
std::ofstream output(const std::filesystem::path &path) {
    std::ofstream stream(path);
    if (!stream)
        throw std::runtime_error("cannot write " + path.string());
    stream << std::setprecision(12);
    return stream;
}
struct Config {
    bool encoded;
    char method;
    int threads;
    std::size_t source;
};
} // namespace
int main(int argc, char **argv) {
    try {
        std::string input, name, output_dir, mode = "core";
        bool smoke = false;
        for (int i = 1; i < argc; ++i) {
            const std::string key = argv[i];
            if (key == "--smoke") {
                smoke = true;
                continue;
            }
            if (i + 1 >= argc)
                throw std::runtime_error("missing argument value");
            const std::string value = argv[++i];
            if (key == "--input")
                input = value;
            else if (key == "--name")
                name = value;
            else if (key == "--output")
                output_dir = value;
            else if (key == "--mode")
                mode = value;
            else
                throw std::runtime_error("unknown option " + key);
        }
        if (input.empty() || name.empty() || output_dir.empty() ||
            name.find_first_not_of(
                "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_") !=
                std::string::npos ||
            (mode != "core" && mode != "validate"))
            throw std::runtime_error("usage: graph_bench --input FILE --name NAME --output "
                                     "NEW_DIRECTORY [--mode core|validate] [--smoke]");
        const std::filesystem::path dir(output_dir);
        if (std::filesystem::exists(dir / "metadata.json"))
            throw std::runtime_error("refusing to overwrite completed experiment");
        std::filesystem::create_directories(dir);
        auto start = Clock::now();
        const auto g = load_graph(input);
        const auto loading_seconds = elapsed(start);
        if (g.size() == 0)
            throw std::runtime_error("benchmark requires a nonempty graph");
        start = Clock::now();
        const auto c = compress(g);
        const auto encoding_seconds = elapsed(start);
        start = Clock::now();
        validate_compressed(c, &g);
        const auto validation_seconds = elapsed(start);
        std::cout << name << ": round trip passed, V=" << g.size() << ", A=" << g.arcs()
                  << ", ratio=" << static_cast<double>(g.bytes()) / static_cast<double>(c.bytes())
                  << std::endl;
        std::array<Offset, 5> first_width{}, gap_width{};
        Offset header_bytes = 0, block_count = 0;
        auto blocks = output(dir / "block-profile.csv");
        blocks << "source,block,neighbors,encoded_bytes\n";
        for (std::size_t source = 0; source < g.size(); ++source) {
            const auto v = static_cast<Vertex>(source), n = c.blocks(v);
            if (n)
                header_bytes += 8ULL * (n - 1);
            for (Vertex index = 0; index < n; ++index) {
                const auto b = c.block(v, index);
                blocks << v << ',' << index << ',' << b.count << ',' << b.end - b.begin << '\n';
                ++block_count;
                Offset cursor = b.begin;
                for (Vertex j = 0; j < b.count; ++j) {
                    const auto before = cursor;
                    decode_varint(c.data, cursor, b.end, 2ULL * UINT32_MAX);
                    auto &hist = j ? gap_width : first_width;
                    ++hist[cursor - before - 1];
                }
            }
        }
        blocks.close();
        auto component = largest_component(g);
        std::mt19937 source_rng(42);
        std::shuffle(component.begin(), component.end(), source_rng);
        const auto correctness_count = std::min<std::size_t>(smoke ? 1 : 5, component.size());
        const auto timing_count = std::min<std::size_t>(smoke ? 1 : 3, component.size());
        std::vector<Vertex> sources(
            component.begin(), component.begin() + static_cast<std::ptrdiff_t>(correctness_count));
        const auto largest_component_size = component.size();
        std::vector<Vertex>().swap(component);
        std::vector<std::vector<Vertex>> references;
        for (auto source : sources)
            references.push_back(serial_csr_bfs(g, source));
        auto correctness = output(dir / "correctness.csv");
        correctness << "dataset,source,original_source,format,method,threads,pass,distance_hash\n";
        std::size_t correct_runs = 0;
        for (std::size_t k = 0; k < sources.size(); ++k)
            for (bool encoded : {false, true}) {
                const auto serial = run_bfs(g, c, sources[k], encoded, 'S', 1);
                if (serial.distances != references[k])
                    throw std::runtime_error("serial correctness failed");
                correctness << name << ',' << sources[k] << ',' << g.original_ids[sources[k]] << ','
                            << (encoded ? "compressed" : "csr") << ",S,1,1,"
                            << distance_hash(serial.distances) << '\n';
                ++correct_runs;
                if (mode == "core")
                    for (int threads : {1, 2, 4})
                        for (char method : std::string("12EDB")) {
                            const auto result = run_bfs(g, c, sources[k], encoded, method, threads);
                            if (result.distances != references[k])
                                throw std::runtime_error("parallel correctness failed");
                            correctness
                                << name << ',' << sources[k] << ',' << g.original_ids[sources[k]]
                                << ',' << (encoded ? "compressed" : "csr") << ',' << method << ','
                                << threads << ",1," << distance_hash(result.distances) << '\n';
                            ++correct_runs;
                        }
            }
        correctness.close();
        std::cout << name << ": " << correct_runs << " full-graph correctness checks passed"
                  << std::endl;
        std::vector<Config> configs;
        for (std::size_t k = 0; k < timing_count; ++k)
            for (bool encoded : {false, true}) {
                configs.push_back({encoded, 'S', 1, k});
                for (int threads : {1, 4})
                    for (char method : std::string("12EDB"))
                        configs.push_back({encoded, method, threads, k});
            }
        std::size_t measured = 0, warmups = 0, diagnostic_runs = 0;
        Offset max_workspace = 0;
        if (mode == "core") {
            auto timings = output(dir / "timings.csv");
            timings << "dataset,format,method,threads,source,original_source,phase,round,order,"
                       "seconds,reached,examined_arcs,levels,workspace_bytes,process_peak_rss_kib,"
                       "distance_hash\n";
            std::mt19937 order_rng(20261203);
            std::size_t order = 0;
            for (int round = -1; round < (smoke ? 1 : 5); ++round) {
                std::shuffle(configs.begin(), configs.end(), order_rng);
                for (const auto &cfg : configs) {
                    const auto result =
                        run_bfs(g, c, sources[cfg.source], cfg.encoded, cfg.method, cfg.threads);
                    if (result.distances != references[cfg.source])
                        throw std::runtime_error("timed result failed correctness");
                    max_workspace = std::max(max_workspace, result.workspace_bytes);
                    timings << name << ',' << (cfg.encoded ? "compressed" : "csr") << ','
                            << cfg.method << ',' << cfg.threads << ',' << sources[cfg.source] << ','
                            << g.original_ids[sources[cfg.source]] << ','
                            << (round < 0 ? "warmup" : "measured") << ',' << round << ',' << order++
                            << ',' << result.seconds << ',' << result.reached << ','
                            << result.examined_arcs << ',' << result.levels << ','
                            << result.workspace_bytes << ',' << rss() << ','
                            << distance_hash(result.distances) << '\n';
                    if (round < 0)
                        ++warmups;
                    else
                        ++measured;
                    // Fixed cool-down outside the measured traversal. No result-based tuning.
                    if (!smoke)
                        std::this_thread::sleep_for(std::chrono::milliseconds(15));
                }
                timings.flush();
                std::cout << name << ": completed " << (round < 0 ? "warm-up" : "measurement")
                          << " round " << round + 1 << std::endl;
            }
            auto diagnostics = output(dir / "diagnostics.csv");
            diagnostics << "dataset,format,method,threads,source,level,frontier,active_blocks,"
                           "thread,blocks,edges,encoded_bytes,worker_seconds,scheduling_seconds\n";
            for (const auto &cfg : configs)
                if (cfg.method != 'S') {
                    const auto result = run_bfs(g, c, sources[cfg.source], cfg.encoded, cfg.method,
                                                cfg.threads, true);
                    if (result.distances != references[cfg.source] || !result.task_coverage)
                        throw std::runtime_error("diagnostic correctness/coverage failed");
                    for (const auto &s : result.samples)
                        diagnostics << name << ',' << (cfg.encoded ? "compressed" : "csr") << ','
                                    << cfg.method << ',' << cfg.threads << ','
                                    << sources[cfg.source] << ',' << s.level << ',' << s.frontier
                                    << ',' << s.active_blocks << ',' << s.thread << ',' << s.blocks
                                    << ',' << s.edges << ',' << s.bytes << ',' << s.worker_seconds
                                    << ',' << s.scheduling_seconds << '\n';
                    ++diagnostic_runs;
                }
        }
        auto metadata = output(dir / "metadata.json");
        metadata
            << "{\n  \"dataset\":\"" << name << "\",\n  \"mode\":\"" << mode
            << "\",\n  \"vertices\":" << g.size() << ",\n  \"arcs\":" << g.arcs()
            << ",\n  \"block_limit\":" << block_size << ",\n  \"blocks\":" << block_count
            << ",\n  \"csr_bytes\":" << g.bytes() << ",\n  \"compressed_bytes\":" << c.bytes()
            << ",\n  \"compressed_payload_bytes\":" << c.data.size() - header_bytes
            << ",\n  \"restart_header_bytes\":" << header_bytes
            << ",\n  \"compressed_vertex_offset_bytes\":" << c.offsets.size() * 8
            << ",\n  \"compressed_degree_bytes\":" << c.degrees.size() * 4
            << ",\n  \"compressed_scalar_bytes\":4,\n  \"csr_allocated_bytes_with_provenance\":"
            << g.allocated_bytes() << ",\n  \"compressed_allocated_bytes\":" << c.allocated_bytes()
            << ",\n  \"source_mapping_bytes\":" << g.original_ids.capacity() * sizeof(Vertex)
            << ",\n  \"maximum_timed_workspace_bytes\":" << max_workspace
            << ",\n  \"process_peak_rss_kib\":" << rss()
            << ",\n  \"rss_scope\":\"whole process including construction, both graph formats, "
               "references, allocator and diagnostics\",\n  \"load_seconds\":"
            << loading_seconds << ",\n  \"encode_seconds\":" << encoding_seconds
            << ",\n  \"roundtrip_validation_seconds\":" << validation_seconds
            << ",\n  \"roundtrip_pass\":true,\n  \"correctness_runs\":" << correct_runs
            << ",\n  \"measured_runs\":" << measured << ",\n  \"warmups\":" << warmups
            << ",\n  \"diagnostic_runs\":" << diagnostic_runs
            << ",\n  \"largest_component_vertices\":" << largest_component_size
            << ",\n  \"sources\":[";
        for (std::size_t k = 0; k < sources.size(); ++k) {
            metadata << (k ? "," : "") << sources[k];
        }
        metadata << "],\n  \"original_sources\":[";
        for (std::size_t k = 0; k < sources.size(); ++k) {
            metadata << (k ? "," : "") << g.original_ids[sources[k]];
        }
        metadata << "],\n  \"first_width_counts\":[";
        for (std::size_t k = 0; k < 5; ++k) {
            metadata << (k ? "," : "") << first_width[k];
        }
        metadata << "],\n  \"gap_width_counts\":[";
        for (std::size_t k = 0; k < 5; ++k) {
            metadata << (k ? "," : "") << gap_width[k];
        }
        metadata << "]\n}\n";
        std::cout << name << ": finished, " << measured << " measured runs, " << warmups
                  << " warm-ups, " << diagnostic_runs << " diagnostic traversals" << std::endl;
        return 0;
    } catch (const std::exception &error) {
        std::cerr << "graph_bench: " << error.what() << '\n';
        return 1;
    }
}
