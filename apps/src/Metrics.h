// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace aether {
struct CpuCounters {
    std::uint64_t total = 0;
    std::uint64_t idle = 0;
};
struct Memory {
    std::uint64_t totalKiB = 0;
    std::uint64_t availableKiB = 0;
    std::uint64_t swapTotalKiB = 0;
    std::uint64_t swapFreeKiB = 0;
};
struct Process {
    unsigned long pid = 0;
    std::string name;
    std::uint64_t ticks = 0;
    std::uint64_t startTime = 0;
    std::uint64_t rssBytes = 0;
};
std::optional<CpuCounters> parseCpu(const std::string &text);
std::optional<double> cpuPercent(const CpuCounters &before, const CpuCounters &after);
std::optional<Memory> parseMemory(const std::string &text);
std::optional<Process> parseProcess(const std::string &text, std::uint64_t pageSize);
std::string readText(const std::string &path, std::size_t limit = 256 * 1024);
std::vector<Process> readProcesses(const std::string &procRoot = "/proc");
} // namespace aether
