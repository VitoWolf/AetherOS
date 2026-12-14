// SPDX-License-Identifier: GPL-3.0-or-later
#include "Metrics.h"
#include <algorithm>
#include <charconv>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>
#include <system_error>
#include <unistd.h>

namespace aether {
namespace {
template<typename T> bool number(const std::string &text, T &value) {
    auto result = std::from_chars(text.data(), text.data() + text.size(), value);
    return result.ec == std::errc{} && result.ptr == text.data() + text.size();
}
}

std::optional<CpuCounters> parseCpu(const std::string &text) {
    std::istringstream input(text);
    std::string label;
    input >> label;
    if (label != "cpu") return std::nullopt;
    std::vector<std::uint64_t> fields;
    std::string part;
    while (input >> part && fields.size() < 10) {
        std::uint64_t value = 0;
        if (!number(part, value)) break;
        fields.push_back(value);
    }
    if (fields.size() < 4) return std::nullopt;
    CpuCounters result;
    // guest and guest_nice are already included in user/nice by the kernel.
    for (std::size_t i = 0; i < std::min<std::size_t>(8, fields.size()); ++i) {
        if (fields[i] > std::numeric_limits<std::uint64_t>::max() - result.total)
            return std::nullopt;
        result.total += fields[i];
    }
    result.idle = fields[3] + (fields.size() > 4 ? fields[4] : 0);
    return result;
}

std::optional<double> cpuPercent(const CpuCounters &before, const CpuCounters &after) {
    if (after.total <= before.total || after.idle < before.idle)
        return std::nullopt;
    const auto totalDelta = after.total - before.total;
    const auto idleDelta = after.idle - before.idle;
    if (idleDelta > totalDelta) return std::nullopt;
    return 100.0 * static_cast<double>(totalDelta - idleDelta) /
        static_cast<double>(totalDelta);
}

std::optional<Memory> parseMemory(const std::string &text) {
    Memory result;
    std::uint64_t free = 0, buffers = 0, cached = 0, reclaimable = 0, shmem = 0;
    bool hasAvailable = false;
    std::istringstream lines(text);
    std::string line;
    while (std::getline(lines, line)) {
        std::istringstream row(line);
        std::string key, valueText, unit;
        row >> key >> valueText >> unit;
        std::uint64_t value = 0;
        if (unit != "kB" || !number(valueText, value)) continue;
        if (key == "MemTotal:") result.totalKiB = value;
        else if (key == "MemAvailable:") { result.availableKiB = value; hasAvailable = true; }
        else if (key == "MemFree:") free = value;
        else if (key == "Buffers:") buffers = value;
        else if (key == "Cached:") cached = value;
        else if (key == "SReclaimable:") reclaimable = value;
        else if (key == "Shmem:") shmem = value;
        else if (key == "SwapTotal:") result.swapTotalKiB = value;
        else if (key == "SwapFree:") result.swapFreeKiB = value;
    }
    if (result.totalKiB == 0) return std::nullopt;
    if (!hasAvailable) {
        // Legacy fallback; modern Debian supplies MemAvailable.
        long double available = static_cast<long double>(free) + buffers + cached + reclaimable - shmem;
        result.availableKiB = static_cast<std::uint64_t>(std::clamp<long double>(available, 0, result.totalKiB));
    }
    result.availableKiB = std::min(result.availableKiB, result.totalKiB);
    result.swapFreeKiB = std::min(result.swapFreeKiB, result.swapTotalKiB);
    return result;
}

std::optional<Process> parseProcess(const std::string &text, std::uint64_t pageSize) {
    const auto first = text.find('('), last = text.rfind(')');
    if (first == std::string::npos || last == std::string::npos || last <= first || first < 2)
        return std::nullopt;
    Process result;
    std::string pidText = text.substr(0, first);
    while (!pidText.empty() && pidText.back() == ' ') pidText.pop_back();
    if (!number(pidText, result.pid) || result.pid == 0) return std::nullopt;
    result.name = text.substr(first + 1, last - first - 1);
    std::istringstream row(text.substr(last + 1));
    std::vector<std::string> fields;
    std::string field;
    while (row >> field) fields.push_back(field);
    if (fields.size() < 22 || pageSize == 0) return std::nullopt;
    std::uint64_t utime = 0, stime = 0;
    std::int64_t rssPages = 0;
    if (!number(fields[11], utime) || !number(fields[12], stime) ||
        !number(fields[19], result.startTime) || !number(fields[21], rssPages) ||
        stime > std::numeric_limits<std::uint64_t>::max() - utime)
        return std::nullopt;
    result.ticks = utime + stime;
    if (rssPages > 0) {
        if (static_cast<std::uint64_t>(rssPages) > std::numeric_limits<std::uint64_t>::max() / pageSize)
            return std::nullopt;
        result.rssBytes = static_cast<std::uint64_t>(rssPages) * pageSize;
    }
    return result;
}

std::string readText(const std::string &path, std::size_t limit) {
    std::ifstream input(path);
    if (!input) return {};
    std::string output;
    char buffer[4096];
    while (output.size() < limit && input) {
        input.read(buffer, std::min<std::size_t>(sizeof(buffer), limit - output.size()));
        output.append(buffer, static_cast<std::size_t>(input.gcount()));
    }
    return output;
}

std::vector<Process> readProcesses(const std::string &procRoot) {
    std::vector<Process> processes;
    std::error_code error;
    auto entries = std::filesystem::directory_iterator(procRoot, error);
    const long pageSize = sysconf(_SC_PAGESIZE);
    if (error || pageSize <= 0) return processes;
    for (const auto &entry : entries) {
        const auto name = entry.path().filename().string();
        if (name.empty() || !std::all_of(name.begin(), name.end(), [](unsigned char ch) { return ch >= '0' && ch <= '9'; }))
            continue;
        auto process = parseProcess(readText((entry.path() / "stat").string(), 65536), static_cast<std::uint64_t>(pageSize));
        if (process) processes.push_back(std::move(*process));
    }
    return processes;
}
} // namespace aether
