// Original dataset auditor. This counts canonical adjacencies and computes the
// exact CSR array payload; it does not yet implement the Part F CSR loader.
#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
#include <sys/resource.h>
#include <vector>

namespace {
std::uint64_t number(std::string_view text) {
    std::uint64_t value = 0;
    const auto p = std::from_chars(text.data(), text.data() + text.size(), value);
    if (p.ec != std::errc{} || p.ptr != text.data() + text.size()) {
        throw std::runtime_error("invalid unsigned integer: " + std::string(text));
    }
    return value;
}
std::string_view token(std::string_view& line) {
    const auto first = line.find_first_not_of(" \t\r");
    if (first == std::string_view::npos) { line = {}; return {}; }
    line.remove_prefix(first);
    const auto end = line.find_first_of(" \t\r");
    if (end == std::string_view::npos) { const auto result = line; line = {}; return result; }
    const auto result = line.substr(0, end);
    line.remove_prefix(end);
    return result;
}
}

int main(int argc, char** argv) {
    try {
        std::uint64_t max_records = 6000000, max_vertices = 4194304;
        std::uint64_t declared_vertices = 0, budget_mib = 192;
        bool has_declaration = false;
        for (int i = 1; i < argc; i += 2) {
            if (i + 1 == argc) throw std::runtime_error("options require a value");
            const std::string flag(argv[i]);
            const auto value = number(argv[i + 1]);
            if (flag == "--max-records") max_records = value;
            else if (flag == "--max-vertices") max_vertices = value;
            else if (flag == "--vertices") { declared_vertices = value; has_declaration = true; }
            else if (flag == "--budget-mib") budget_mib = value;
            else throw std::runtime_error("unknown option: " + flag);
        }
        if (max_vertices > (std::uint64_t{1} << 32) || max_records > 1000000000 ||
            budget_mib > 1048576 || max_vertices == 0) {
            throw std::runtime_error("requested limit is outside supported bounds");
        }
        // One reserved packed-pair array, one byte/vertex seen array, and one
        // uint64 degree array. Sorting is in place. Leave an 8 MiB allowance.
        const auto planned_bytes = 8 * max_records + 9 * max_vertices + 8 * 1024 * 1024;
        if (planned_bytes > budget_mib * 1024 * 1024) {
            throw std::runtime_error("planned auditor storage exceeds --budget-mib");
        }
        if (declared_vertices > max_vertices) throw std::runtime_error("vertex declaration exceeds limit");
        std::vector<std::uint64_t> pairs;
        pairs.reserve(static_cast<std::size_t>(max_records));
        std::vector<unsigned char> seen(static_cast<std::size_t>(max_vertices), 0);
        std::uint64_t line_number = 0, raw_self_loops = 0, required_vertices = 0;
        std::string line;
        while (std::getline(std::cin, line)) {
            ++line_number;
            std::string_view rest(line);
            const auto first = token(rest);
            if (first.empty()) continue;
            if (first.front() == '#') {
                if (first == "#" && token(rest) == "graphlab_vertices") {
                    const auto n = number(token(rest));
                    if (n > max_vertices || (has_declaration && n != declared_vertices)) {
                        throw std::runtime_error("conflicting or excessive vertex declaration");
                    }
                    declared_vertices = n;
                    has_declaration = true;
                }
                continue;
            }
            const auto u = number(first);
            const auto v = number(token(rest));
            if (!token(rest).empty()) throw std::runtime_error("expected exactly two edge columns");
            if (u >= max_vertices || v >= max_vertices) throw std::runtime_error("vertex ID exceeds limit");
            if (pairs.size() >= max_records) throw std::runtime_error("edge record limit exceeded");
            required_vertices = std::max(required_vertices, std::max(u, v) + 1);
            seen[static_cast<std::size_t>(u)] = seen[static_cast<std::size_t>(v)] = 1;
            raw_self_loops += (u == v ? 1U : 0U);
            // Canonical undirected pair: reverse records and duplicates collapse.
            pairs.push_back((std::min(u, v) << 32) | std::max(u, v));
        }
        if (std::cin.bad()) throw std::runtime_error("input read failed");
        if (has_declaration && declared_vertices < required_vertices) {
            throw std::runtime_error("an edge lies outside the declared vertex universe");
        }
        const auto vertices = has_declaration ? declared_vertices : required_vertices;
        const auto present = static_cast<std::uint64_t>(std::count(seen.begin(), seen.end(), 1));
        const auto records = static_cast<std::uint64_t>(pairs.size());
        std::sort(pairs.begin(), pairs.end());
        pairs.erase(std::unique(pairs.begin(), pairs.end()), pairs.end());
        std::vector<std::uint64_t> degree(static_cast<std::size_t>(vertices), 0);
        std::uint64_t unique_loops = 0;
        for (const auto pair : pairs) {
            const auto u = static_cast<std::uint32_t>(pair >> 32);
            const auto v = static_cast<std::uint32_t>(pair);
            ++degree[u];
            if (u == v) ++unique_loops;
            else ++degree[v];
        }
        const auto unique_pairs = static_cast<std::uint64_t>(pairs.size());
        const auto arcs = 2 * unique_pairs - unique_loops;
        const auto csr_bytes = 8 * (vertices + 1) + 4 * arcs;
        const auto compact_csr_bytes = 8 * (present + 1) + 4 * arcs;
        std::uint64_t max_degree = 0, isolated = 0, checked_arcs = 0;
        long double sum_squares = 0;
        for (const auto d : degree) {
            max_degree = std::max(max_degree, d);
            isolated += (d == 0 ? 1U : 0U);
            checked_arcs += d;
            sum_squares += static_cast<long double>(d) * d;
        }
        if (checked_arcs != arcs) throw std::runtime_error("internal degree sum mismatch");
        const long double mean = vertices ? static_cast<long double>(arcs) / vertices : 0;
        const long double variance = vertices ? std::max(0.0L, sum_squares / vertices - mean * mean) : 0;
        const long double cv = mean > 0 ? std::sqrt(variance) / mean : 0;
        rusage usage{};
        if (getrusage(RUSAGE_SELF, &usage) != 0) throw std::runtime_error("getrusage failed");
        std::cout << "{\n"
            << "  \"raw_records\": " << records << ",\n"
            << "  \"present_vertices\": " << present << ",\n"
            << "  \"csr_vertices\": " << vertices << ",\n"
            << "  \"id_space_vertices\": " << required_vertices << ",\n"
            << "  \"unique_undirected_pairs\": " << unique_pairs << ",\n"
            << "  \"canonical_records_collapsed\": " << records - unique_pairs << ",\n"
            << "  \"raw_self_loops\": " << raw_self_loops << ",\n"
            << "  \"unique_self_loops\": " << unique_loops << ",\n"
            << "  \"symmetric_arcs\": " << arcs << ",\n"
            << "  \"csr_payload_bytes\": " << csr_bytes << ",\n"
            << "  \"compact_present_only_csr_payload_bytes\": " << compact_csr_bytes << ",\n"
            << "  \"isolated_csr_vertices\": " << isolated << ",\n"
            << "  \"max_adjacency_degree\": " << max_degree << ",\n"
            << "  \"mean_adjacency_degree\": " << mean << ",\n"
            << "  \"adjacency_degree_cv\": " << cv << ",\n"
            << "  \"planned_auditor_bytes\": " << planned_bytes << ",\n"
            << "  \"audit_peak_rss_kib\": " << usage.ru_maxrss << "\n}\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "dataset_audit: " << error.what() << '\n';
        return 1;
    }
}
