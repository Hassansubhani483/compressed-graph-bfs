// Original streaming generators; no library/repository generator code copied.
// R-MAT quadrant recursion is the published idea of Chakrabarti, Zhan and
// Faloutsos (SDM 2004), DOI 10.1137/1.9781611972740.43. See ATTRIBUTION.md.
// This fixed-initiator variant writes edge proposals, retaining duplicates and
// loops for the shared canonicalization step. It omits the paper's noise step.
#include <charconv>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <string_view>

namespace {
std::uint64_t integer(std::string_view text) {
    std::uint64_t result = 0;
    const auto p = std::from_chars(text.data(), text.data() + text.size(), result);
    if (p.ec != std::errc{} || p.ptr != text.data() + text.size()) throw std::runtime_error("invalid integer");
    return result;
}
double probability(const std::string& text) {
    std::size_t consumed = 0;
    const double result = std::stod(text, &consumed);
    if (consumed != text.size() || !std::isfinite(result) || result < 0 || result > 1) {
        throw std::runtime_error("probability must be finite and in [0,1]");
    }
    return result;
}
}

int main(int argc, char** argv) {
    try {
        std::string model = "uniform", output;
        std::uint64_t scale = 16, edge_factor = 8, seed = 42, max_output_mib = 256;
        double a = .57, b = .19, c = .19;
        for (int i = 1; i < argc; i += 2) {
            if (i + 1 == argc) throw std::runtime_error("options require a value");
            const std::string flag(argv[i]), value(argv[i + 1]);
            if (flag == "--model") model = value;
            else if (flag == "--output") output = value;
            else if (flag == "--scale") scale = integer(value);
            else if (flag == "--edge-factor") edge_factor = integer(value);
            else if (flag == "--seed") seed = integer(value);
            else if (flag == "--max-output-mib") max_output_mib = integer(value);
            else if (flag == "--a") a = probability(value);
            else if (flag == "--b") b = probability(value);
            else if (flag == "--c") c = probability(value);
            else throw std::runtime_error("unknown option: " + flag);
        }
        if (model != "uniform" && model != "rmat") throw std::runtime_error("model must be uniform or rmat");
        if (scale > 22 || edge_factor > 1024 || max_output_mib > 1048576) {
            throw std::runtime_error("supported scale is 0..22; edge-factor <=1024; output limit <=1 TiB");
        }
        if (a + b + c > 1.0) throw std::runtime_error("a+b+c must be <=1; d is the remainder");
        if (output.empty()) throw std::runtime_error("--output is required");
        const auto n = std::uint64_t{1} << scale;
        const auto m = n * edge_factor;
        const auto digits = std::to_string(n - 1).size();
        const auto upper_bytes = m * (2 * digits + 2) + 1024;
        if (upper_bytes > max_output_mib * 1024 * 1024) {
            throw std::runtime_error("conservative output bound exceeds --max-output-mib");
        }
        const std::filesystem::path destination(output);
        const auto parent = destination.has_parent_path() ? destination.parent_path() : std::filesystem::path(".");
        if (std::filesystem::exists(destination)) throw std::runtime_error("refusing to overwrite an existing file");
        auto available = std::filesystem::space(parent).available;
        // WSL virtual-disk capacity can exceed the free space of its host SSD.
        if (std::filesystem::is_directory("/mnt/c")) {
            available = std::min(available, std::filesystem::space("/mnt/c").available);
        }
        if (available < upper_bytes + 512 * 1024 * 1024) {
            throw std::runtime_error("insufficient filesystem space after 512 MiB reserve");
        }
        const auto temporary = destination.string() + ".part";
        if (std::filesystem::exists(temporary)) throw std::runtime_error("partial file exists; inspect it before retrying");
        std::ofstream out(temporary, std::ios::binary);
        out.exceptions(std::ios::badbit | std::ios::failbit);
        out << "# Original graphlab generator; edge proposals with replacement\n"
            << "# graphlab_vertices " << n << '\n'
            << "# model " << model << " scale " << scale << " edge_factor " << edge_factor << " seed " << seed << '\n'
            << std::setprecision(17) << "# initiator " << a << ' ' << b << ' ' << c << ' ' << 1-a-b-c << '\n'
            << "# records " << m << '\n';
        std::mt19937_64 rng(seed);
        for (std::uint64_t e = 0; e < m; ++e) {
            std::uint64_t u = 0, v = 0;
            if (model == "uniform") {
                // n is a power of two: masking gives unbiased endpoint samples.
                u = rng() & (n - 1);
                v = rng() & (n - 1);
            } else {
                for (std::uint64_t level = scale; level > 0; --level) {
                    const auto bit = std::uint64_t{1} << (level - 1);
                    // Exactly specified conversion avoids implementation-defined
                    // behavior of standard distribution adapters across libraries.
                    const double r = static_cast<double>(rng() >> 11) * 0x1.0p-53;
                    if (r < a) { /* upper-left */ }
                    else if (r < a + b) v |= bit;
                    else if (r < a + b + c) u |= bit;
                    else { u |= bit; v |= bit; }
                }
            }
            out << u << '\t' << v << '\n';
        }
        out.close();
        std::filesystem::rename(temporary, destination);
        std::cout << "model=" << model << " declared_vertices=" << n
                  << " proposals=" << m << " seed=" << seed
                  << " output_bytes=" << std::filesystem::file_size(destination) << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "generate_graph: " << error.what() << '\n';
        return 1;
    }
}
