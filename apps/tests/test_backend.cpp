// SPDX-License-Identifier: GPL-3.0-or-later
#include "Backend.h"
#include <QCoreApplication>
#include <QEventLoop>
#include <QTimer>
#include <QUrl>
#include <cstdlib>
#include <iostream>

static int failures = 0;
#define CHECK(expression) do { if (!(expression)) { std::cerr << __LINE__ << ": " #expression "\n"; ++failures; } } while (false)

static void eventsFor(int milliseconds) {
    QEventLoop loop;
    QTimer::singleShot(milliseconds, &loop, &QEventLoop::quit);
    loop.exec();
}

int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    Backend backend;
    CHECK(!backend.sampling());
    backend.setWindowActive(true);
    CHECK(!backend.sampling());
    backend.setPage("monitor");
    CHECK(backend.sampling());

    // Hidden windows must not keep the two-second resource monitor running.
    backend.setWindowActive(false);
    CHECK(!backend.sampling());
    const auto hiddenSamples = backend.monitor().value("cpuHistory").toList().size();
    eventsFor(2300);
    CHECK(backend.monitor().value("cpuHistory").toList().size() == hiddenSamples);

    // Opening the same page resumes actual /proc sampling, without a fake source.
    backend.setWindowActive(true);
    CHECK(backend.sampling());
    const auto activeSamples = backend.monitor().value("cpuHistory").toList().size();
    eventsFor(2300);
    CHECK(backend.monitor().value("cpuHistory").toList().size() > activeSamples);
    backend.setPage("apps");
    CHECK(!backend.sampling());
    const auto selected = backend.page();
    backend.setPage("not-a-page");
    CHECK(backend.page() == selected);

    // Unknown command/profile/theme values must never launch a privileged job.
    backend.setProfile("not-a-profile");
    backend.systemAction("not-an-action");
    backend.compatibilityAction("steam; reboot");
    backend.removeSnapshot("../../etc");
    backend.removeSnapshot("aether-20261214T110000Z-12345678\n");
    backend.setTheme("not-a-theme");
    backend.setEffects("not-an-effect");
    backend.setAccent("not-an-accent");
    CHECK(!backend.busy());
    backend.openAction("not-an-application");
    CHECK(backend.notificationError());
    backend.clearNotification();
    backend.startBackup(QUrl("https://invalid.example/source"), QUrl::fromLocalFile("/tmp"));
    CHECK(!backend.busy());
    CHECK(backend.notificationError());
    backend.setPage("recovery");
    CHECK(backend.page() == "recovery");
    CHECK(!backend.sampling());
    backend.setPage("gaming");
    CHECK(backend.page() == "gaming");
    CHECK(!backend.sampling());
    backend.setCompositorBlurAvailable(false);
    CHECK(!backend.glassEnabled());
    CHECK(backend.colors().value("glass").toBool() == false);
    backend.setWindowActive(false);
    eventsFor(100);

    std::cout << (failures ? "FAIL " : "PASS ")
        << "monitor lifecycle, command allowlists and local-only backup boundary\n";
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
