// SPDX-License-Identifier: GPL-3.0-or-later
#include "Metrics.h"
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>

static int failures = 0;
#define CHECK(expression) do { if (!(expression)) { std::cerr << __LINE__ << ": " #expression "\n"; ++failures; } } while (false)

int main() {
    auto cpu = aether::parseCpu("cpu 100 20 30 400 50 5 5 10 99 30\ncpu0 3 2 1 4\n");
    CHECK(cpu && cpu->total == 620 && cpu->idle == 450);
    CHECK(!aether::parseCpu("cpu0 1 2 3 4"));
    CHECK(!aether::parseCpu("cpu 1 2 broken"));
    CHECK(!aether::parseCpu("cpu 18446744073709551615 1 1 1"));
    auto load = aether::cpuPercent({1000, 800}, {1100, 850});
    CHECK(load && std::abs(*load - 50.0) < .001);
    CHECK(!aether::cpuPercent({1000, 800}, {1000, 800}));
    CHECK(!aether::cpuPercent({1000, 800}, {500, 300}));
    CHECK(!aether::cpuPercent({1000, 800}, {1100, 1000}));

    auto ram = aether::parseMemory("MemTotal: 8192000 kB\nMemFree: 100 kB\nMemAvailable: 6000000 kB\nCached: 1000000 kB\nSwapTotal: 4000 kB\nSwapFree: 1000 kB\n");
    CHECK(ram && ram->totalKiB == 8192000 && ram->availableKiB == 6000000);
    CHECK(ram && ram->swapFreeKiB == 1000);
    auto legacy = aether::parseMemory("MemTotal: 1000 kB\nMemFree: 100 kB\nBuffers: 10 kB\nCached: 300 kB\nSReclaimable: 20 kB\nShmem: 30 kB\n");
    CHECK(legacy && legacy->availableKiB == 400);
    auto clamped = aether::parseMemory("MemTotal: 1000 kB\nMemAvailable: 1001 kB\n");
    CHECK(clamped && clamped->availableKiB == 1000);
    CHECK(!aether::parseMemory("MemTotal: invalid kB\n"));

    // The comm field may contain both spaces and ')'; do not split the whole line on spaces.
    std::string stat = "42 (worker ) with spaces) S 1 2 3 4 5 6 7 8 9 10 110 20 0 0 0 0 1 0 12345 1000000 25 0 0";
    auto process = aether::parseProcess(stat, 4096);
    CHECK(process && process->pid == 42 && process->name == "worker ) with spaces");
    CHECK(process && process->ticks == 130 && process->startTime == 12345 && process->rssBytes == 102400);
    CHECK(!aether::parseProcess("42 (short) S 1 2", 4096));
    CHECK(!aether::parseProcess(stat, 0));
    CHECK(!aether::parseProcess("0 (invalid) S 1 2", 4096));
    CHECK(aether::readText("/nonexistent-aether-test-file").empty());

    std::cout << (failures ? "FAIL " : "PASS ") << "kernel counter, memory and process parsers\n";
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
