// SPDX-License-Identifier: GPL-3.0-or-later
#include "Backend.h"
#include <QCoreApplication>
#include <QEventLoop>
#include <QTemporaryDir>
#include <QFile>
#include <QDir>
#include <QTimer>
#include <QUrl>
#include <QSaveFile>
#include <QJsonDocument>
#include <QJsonObject>
#include <signal.h>
#include <cerrno>
#include <cstdlib>
#include <iostream>

static int failures = 0;
#define CHECK(expression) do { if (!(expression)) { std::cerr << __LINE__ << ": " #expression "\n"; ++failures; } } while (false)

static void eventsFor(int milliseconds) {
    QEventLoop loop;
    QTimer::singleShot(milliseconds, &loop, &QEventLoop::quit);
    loop.exec();
}

class BackendPolicyTestAccess {
public:
    static void useReader(Backend &backend,const QString &path) {
        backend.m_appearanceStatusProgram=path;
        backend.readAppearancePolicy();
    }
    static void request(Backend &backend){backend.readAppearancePolicy();}
    static void useAssistant(Backend &backend, const QString &path) { backend.m_assistantProgram = path; backend.readAssistant(); }
    static bool watches(const Backend &backend,const QString &path){return backend.m_settingsWatch.directories().contains(path);}
};

static void checkAssistantBoundary() {
    QTemporaryDir fixture;
    QFile helper(fixture.path()+"/assistant-fixture");CHECK(helper.open(QIODevice::WriteOnly));
    helper.write("#!/usr/bin/python3 -I\nimport json,pathlib,sys,time\np=pathlib.Path(__file__).parent\n"
                 "if sys.argv[1:]==['status']:\n print(json.dumps({'schema_version':1,'state':'success','available':True,'models':[{'name':'fixture-local'}]}));sys.exit(0)\n"
                 "(p/'argv.json').write_text(json.dumps(sys.argv[1:]))\n"
                 "text=sys.stdin.read();(p/'received.txt').write_text(text)\n"
                 "if (p/'slow').exists():time.sleep(3)\n"
                 "print(json.dumps({'schema_version':1,'state':'success','response':'Plain <b>text</b> from fixture'}))\n");
    helper.close();CHECK(helper.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    Backend local(nullptr,"notes");
    BackendPolicyTestAccess::useAssistant(local,helper.fileName());eventsFor(150);
    CHECK(local.assistant().value("available").toBool());
    const QString prompt="Private prompt with ; $(touch /not-executed) and apostrophe '";
    local.askAssistant("fixture-local",prompt,false);eventsFor(20);
    CHECK(!local.assistantBusy());CHECK(!QFileInfo::exists(fixture.path()+"/argv.json"));
    local.askAssistant("unknown",prompt,true);CHECK(!local.assistantBusy());
    local.askAssistant("fixture-local",QString(8193,'x'),true);CHECK(!local.assistantBusy());
    local.askAssistant("fixture-local",prompt,true);eventsFor(170);
    CHECK(!local.assistantBusy());CHECK(local.assistantReply()=="Plain <b>text</b> from fixture");
    QFile args(fixture.path()+"/argv.json");CHECK(args.open(QIODevice::ReadOnly));
    const auto argv=args.readAll();CHECK(!argv.contains("Private prompt"));CHECK(argv.contains("--stdin"));CHECK(argv.contains("--enable"));
    QFile received(fixture.path()+"/received.txt");CHECK(received.open(QIODevice::ReadOnly));CHECK(QString::fromUtf8(received.readAll())==prompt);
    QFile slow(fixture.path()+"/slow");CHECK(slow.open(QIODevice::WriteOnly));slow.close();
    local.askAssistant("fixture-local",prompt,true);eventsFor(80);CHECK(local.assistantBusy());local.cancelAssistant();eventsFor(100);
    CHECK(!local.assistantBusy());CHECK(local.assistantReply().isEmpty());CHECK(!local.assistant().value("error").toMap().isEmpty());
}

static void checkAppearancePolicy() {
    QTemporaryDir preferences, state, helper;
    qputenv("XDG_CONFIG_HOME",preferences.path().toUtf8());
    qputenv("XDG_STATE_HOME",(state.path()+"/created-later").toUtf8());
    QDir().mkpath(preferences.path()+"/aether");
    QFile pref(preferences.path()+"/aether/appearance.json");CHECK(pref.open(QIODevice::WriteOnly));
    pref.write("{\"scheme\":\"light\",\"effects\":\"full\"}");pref.close();
    QFile script(helper.path()+"/status-reader");CHECK(script.open(QIODevice::WriteOnly));
    script.write("#!/usr/bin/python3\nimport pathlib,sys,time,os\np=pathlib.Path(__file__).parent\n"
                 "assert sys.argv[1:]==['--status']\n"
                 "with (p/'calls').open('a') as f:f.write('call\\n')\n"
                 "(p/'pid').write_text(str(os.getpid()))\n"
                 "if (p/'active').exists():(p/'overlap').write_text('overlap')\n"
                 "(p/'active').touch()\ndata=(p/'response').read_text()\n"
                 "time.sleep(float((p/'delay').read_text()))\n"
                 "print(data)\n(p/'active').unlink(missing_ok=True)\n");script.close();
    CHECK(script.setPermissions(QFile::ReadOwner|QFile::WriteOwner|QFile::ExeOwner));
    const auto write=[&](const QString &name,const QByteArray &data){QFile f(helper.path()+"/"+name);CHECK(f.open(QIODevice::WriteOnly|QIODevice::Truncate));f.write(data);};
    const auto calls=[&](){QFile f(helper.path()+"/calls");if(!f.open(QIODevice::ReadOnly))return 0;return int(f.readAll().count('\n'));};
    const QByteArray yes="{\"blurEnabled\":true,\"rendererFallback\":false,\"renderer\":\"Mesa Intel Graphics\"}";
    const QByteArray no="{\"blurEnabled\":false,\"rendererFallback\":false}";
    write("delay","0");write("response","{}");
    Backend policy(nullptr,"files");policy.setCompositorBlurAvailable(true);
    CHECK(!policy.glassEnabled());
    BackendPolicyTestAccess::useReader(policy,script.fileName());eventsFor(170);CHECK(!policy.glassEnabled());
    write("response",no);BackendPolicyTestAccess::request(policy);eventsFor(170);CHECK(!policy.glassEnabled());
    write("response","{\"blurEnabled\":true,\"rendererFallback\":false,\"renderer\":\"unknown\"}");
    BackendPolicyTestAccess::request(policy);eventsFor(170);CHECK(!policy.glassEnabled());
    write("response",yes);BackendPolicyTestAccess::request(policy);CHECK(!policy.glassEnabled());eventsFor(170);CHECK(policy.glassEnabled());
    write("response","{\"blurEnabled\":true,\"rendererFallback\":true,\"renderer\":\"llvmpipe\"}");
    BackendPolicyTestAccess::request(policy);eventsFor(170);CHECK(!policy.glassEnabled());
    write("response","{\"blurEnabled\":\"true\",\"rendererFallback\":false}");
    BackendPolicyTestAccess::request(policy);eventsFor(170);CHECK(!policy.glassEnabled());
    const auto cache=qEnvironmentVariable("XDG_STATE_HOME")+"/aether/renderer.json";
    write("response",yes);const auto beforeCreation=calls();QDir().mkpath(QFileInfo(cache).path());
    {QFile f(cache);CHECK(f.open(QIODevice::WriteOnly));f.write("{}\n");}
    eventsFor(250);CHECK(calls()>beforeCreation);CHECK(policy.glassEnabled());
    CHECK(!BackendPolicyTestAccess::watches(policy,state.path()));
    CHECK(BackendPolicyTestAccess::watches(policy,QFileInfo(cache).path()));
    write("response",no);
    {QSaveFile f(cache);CHECK(f.open(QIODevice::WriteOnly));f.write("{\"software\":true}\n");CHECK(f.commit());}
    eventsFor(250);CHECK(!policy.glassEnabled());
    const auto beforeUnrelated=calls();
    {QFile unrelated(state.path()+"/unrelated");CHECK(unrelated.open(QIODevice::WriteOnly));unrelated.write("no read expected\n");}
    eventsFor(180);CHECK(calls()==beforeUnrelated);
    // A changed cache during a slow read must be queued, not lost or parallel.
    write("delay","0.15");write("response",yes);BackendPolicyTestAccess::request(policy);eventsFor(40);
    write("response",no);
    {QSaveFile f(cache);CHECK(f.open(QIODevice::WriteOnly));f.write("{\"software\":true,\"changed\":true}\n");CHECK(f.commit());}
    eventsFor(450);CHECK(!policy.glassEnabled());CHECK(!QFileInfo::exists(helper.path()+"/overlap"));
    const auto settled=calls();eventsFor(260);CHECK(calls()==settled);CHECK(!policy.sampling());
    // Closing a native window terminates its pending read-only status helper.
    write("delay","2");
    qint64 child=0;
    {Backend closing(nullptr,"files");BackendPolicyTestAccess::useReader(closing,script.fileName());eventsFor(100);
     QFile pid(helper.path()+"/pid");CHECK(pid.open(QIODevice::ReadOnly));child=pid.readAll().trimmed().toLongLong();}
    CHECK(child>0);errno=0;CHECK(::kill(pid_t(child),0)==-1&&errno==ESRCH);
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
    backend.setAutomation("install; reboot");
    backend.setAutomation("install\n");
    backend.openControl("--help");
    backend.systemAction("not-an-action");
    backend.startBenchmark(-1);
    backend.startBenchmark(3600000);
    CHECK(!backend.benchmarking());
    backend.askAssistant("unknown", "Question", false);
    backend.askAssistant("unknown", "Question", true);
    CHECK(!backend.assistantBusy());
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
    backend.openControl("health");
    CHECK(backend.page() == "health");
    CHECK(!backend.sampling());
    backend.openControl("assistant");
    CHECK(backend.page() == "assistant");
    CHECK(!backend.sampling());
    backend.setCompositorBlurAvailable(false);
    CHECK(!backend.glassEnabled());
    CHECK(backend.colors().value("glass").toBool() == false);
    backend.setWindowActive(false);
    eventsFor(100);

    QTemporaryDir preferences;
    qputenv("XDG_CONFIG_HOME",preferences.path().toUtf8());
    QFile kde(preferences.path()+"/kdeglobals");CHECK(kde.open(QIODevice::WriteOnly));kde.write("[General]\nColorScheme=AetherDark\n");kde.close();
    Backend inherited(nullptr,"files");CHECK(inherited.theme()=="dark");inherited.setWindowActive(true);inherited.setPage("monitor");CHECK(!inherited.sampling());
    QDir().mkpath(preferences.path()+"/aether");QFile explicitChoice(preferences.path()+"/aether/appearance.json");CHECK(explicitChoice.open(QIODevice::WriteOnly));explicitChoice.write("{\"scheme\":\"oled\"}");explicitChoice.close();
    Backend configured(nullptr,"files");CHECK(configured.theme()=="oled");CHECK(!configured.sampling());
    Backend notebook(nullptr,"notes");notebook.setWindowActive(true);notebook.setPage("monitor");CHECK(!notebook.sampling());CHECK(notebook.page()=="notes");
    eventsFor(100); // Let the one-shot capability probes complete before teardown.
    checkAppearancePolicy();
    checkAssistantBoundary();

    std::cout << (failures ? "FAIL " : "PASS ")
        << "monitor lifecycle, command allowlists and local-only backup boundary\n";
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
