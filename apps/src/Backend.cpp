// SPDX-License-Identifier: GPL-3.0-or-later
#include "Backend.h"
#include <QCoreApplication>
#include <QColor>
#include <QDateTime>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusMetaType>
#include <QDBusObjectPath>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDBusVariant>
#include <QDesktopServices>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QProcessEnvironment>
#include <QRegularExpression>
#include <QSaveFile>
#include <QSettings>
#include <QStandardPaths>
#include <QStorageInfo>
#include <QSysInfo>
#include <QUrl>
#include <QUuid>
#include <algorithm>
#include <cmath>
#include <sys/utsname.h>
#include <unistd.h>
#include <pwd.h>

using BluezInterfaces = QMap<QString, QVariantMap>;
using BluezObjects = QMap<QDBusObjectPath, BluezInterfaces>;
Q_DECLARE_METATYPE(BluezInterfaces)
Q_DECLARE_METATYPE(BluezObjects)

#ifndef AETHER_CONTROL_VERSION
#define AETHER_CONTROL_VERSION "1.0.0-rc.4+aurora.1"
#endif

namespace {
const QString powerCommand = QStringLiteral("/usr/bin/aether-power");
const QString systemCommand = QStringLiteral("/usr/bin/aether-system");
const QString appearanceCommand = QStringLiteral("/usr/bin/aether-appearance");
const QString diagnosticsCommand = QStringLiteral("/usr/bin/aether-diagnostics");
const QString networkService = QStringLiteral("org.freedesktop.NetworkManager");
const QString networkPath = QStringLiteral("/org/freedesktop/NetworkManager");
const QString networkInterface = QStringLiteral("org.freedesktop.NetworkManager");
const QString brightnessService = QStringLiteral("org.kde.Solid.PowerManagement");
const QString brightnessPath = QStringLiteral("/org/kde/Solid/PowerManagement/Actions/BrightnessControl");
const QString brightnessInterface = QStringLiteral("org.kde.Solid.PowerManagement.Actions.BrightnessControl");

QString configRoot() {
    return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation);
}
QString appearanceStateRoot() {
    const auto fallback=QDir::homePath()+"/.local/state";
    const auto configured=qEnvironmentVariable("XDG_STATE_HOME",fallback);
    return QDir::isAbsolutePath(configured)?QDir::cleanPath(configured):fallback;
}
QString textFile(const QString &path) {
    return QString::fromStdString(aether::readText(path.toStdString())).trimmed();
}
QVariantMap jsonObject(const QByteArray &bytes) {
    const auto json = QJsonDocument::fromJson(bytes);
    return json.isObject() ? json.object().toVariantMap() : QVariantMap{};
}
bool executable(const QString &path) { return QFileInfo(path).isExecutable(); }
struct Action { QString program; QStringList args; };
const QMap<QString, Action> &launchers() {
    static const QMap<QString, Action> values = {
        {"settings", {"/usr/bin/systemsettings", {}}},
        {"network", {"/usr/bin/systemsettings", {"kcm_networkmanagement"}}},
        {"bluetooth", {"/usr/bin/systemsettings", {"kcm_bluetooth"}}},
        {"audio", {"/usr/bin/systemsettings", {"kcm_pulseaudio"}}},
        {"display", {"/usr/bin/systemsettings", {"kcm_kscreen"}}},
        {"nightlight", {"/usr/bin/systemsettings", {"kcm_nightlight"}}},
        {"sleep-settings", {"/usr/bin/systemsettings", {"kcm_powerdevilprofilesconfig"}}},
        {"lock-settings", {"/usr/bin/systemsettings", {"kcm_screenlocker"}}},
        {"users", {"/usr/bin/systemsettings", {"kcm_users"}}},
        {"licenses", {"/usr/bin/dolphin", {"/usr/share/doc"}}},
        {"files", {QCoreApplication::applicationFilePath(), {"--app", "files"}}},
        {"welcome", {QCoreApplication::applicationFilePath(), {"--app", "welcome"}}},
        {"notes", {QCoreApplication::applicationFilePath(), {"--app", "notes"}}},
        {"archive", {"/usr/bin/ark", {}}},
        {"connect", {"/usr/bin/kdeconnect-app", {}}},
        {"passwords", {"/usr/bin/kwalletmanager6", {}}},
        {"workspaces", {"/usr/bin/aether-workspaces", {}}},
        {"spotlight", {"/usr/bin/aether-workspaces", {"spotlight"}}},
        {"nas", {"/usr/bin/dolphin", {"smb://"}}},
        {"trash", {"/usr/bin/dolphin", {"trash:/"}}},
        {"gallery", {"/usr/bin/gwenview", {}}},
        {"terminal", {"/usr/bin/konsole", {}}},
        {"store", {"/usr/bin/plasma-discover", {}}},
        {"aether-update", {"/usr/bin/aether-update", {"--advanced"}}},
        {"discover-updates", {"/usr/bin/plasma-discover", {"--mode", "Update"}}},
        {"monitor", {"/usr/bin/plasma-systemmonitor", {}}},
        {"partitions", {"/usr/bin/partitionmanager", {}}},
        {"browser", {"/usr/bin/firefox-esr", {}}},
        {"editor", {"/usr/bin/kate", {}}},
        {"music", {"/usr/bin/elisa", {}}},
        {"video", {"/usr/bin/haruna", {}}},
        {"screenshot", {"/usr/bin/spectacle", {}}},
        {"steam", {"/usr/games/steam", {}}},
        {"recovery-guide", {"/usr/bin/kate", {"/usr/share/doc/aether-system/RECOVERY.md"}}},
        {"installer", {"/usr/bin/aether-installer", {}}}
    };
    return values;
}
QProcessEnvironment processEnvironment() {
    auto environment = QProcessEnvironment::systemEnvironment();
    // Machine-readable command output is parsed independently of the user's locale.
    environment.insert(QStringLiteral("LC_ALL"), QStringLiteral("C.UTF-8"));
    return environment;
}
}

Backend::Backend(QObject *parent, const QString &applicationMode) : QObject(parent), m_applicationMode(applicationMode) {
    if(applicationMode == "files" || applicationMode == "welcome" || applicationMode == "notes") m_page=applicationMode;
    qDBusRegisterMetaType<BluezInterfaces>();
    qDBusRegisterMetaType<BluezObjects>();
    initializeSystem();
    m_power = {{"available", false}, {"error", "Lettura dei dati energetici…"}, {"battery", QVariantMap{}}};
    m_controls = {{"wifiSupported", false}, {"wifiEnabled", false}, {"volumeSupported", false}, {"brightnessSupported", false}};
    m_monitorTimer.setInterval(2000);
    m_monitorTimer.setTimerType(Qt::CoarseTimer);
    m_powerTimer.setInterval(15000);
    m_powerTimer.setTimerType(Qt::VeryCoarseTimer);
    connect(&m_monitorTimer, &QTimer::timeout, this, &Backend::readMonitor);
    connect(&m_powerTimer, &QTimer::timeout, this, &Backend::readPower);
    const auto appearanceChanged = [this](const QString &path) {
        if(path.startsWith("/var/lib/aether-power")) {
            readPower();
            if(QFileInfo::exists("/var/lib/aether-power/profile")&&!m_settingsWatch.files().contains("/var/lib/aether-power/profile"))m_settingsWatch.addPath("/var/lib/aether-power/profile");
        } else readAppearance();
    };
    connect(&m_settingsWatch, &QFileSystemWatcher::fileChanged, this, appearanceChanged);
    connect(&m_settingsWatch, &QFileSystemWatcher::directoryChanged, this, appearanceChanged);
    QDBusConnection::systemBus().connect(networkService, networkPath,
        QStringLiteral("org.freedesktop.DBus.Properties"), QStringLiteral("PropertiesChanged"),
        this, SLOT(networkPropertiesChanged(QString,QVariantMap,QStringList)));
    QDBusConnection::systemBus().connect("org.bluez", QString(),
        "org.freedesktop.DBus.Properties", "PropertiesChanged",
        this, SLOT(bluetoothPropertiesChanged(QString,QVariantMap,QStringList)));
    for(const QString path:{"/var/lib/aether-power","/var/lib/aether-power/profile"}) if(QFileInfo::exists(path))m_settingsWatch.addPath(path);
    readAppearance();
    if(m_applicationMode=="control") readMonitor();
    if(m_applicationMode!="control") readPower();
    QTimer::singleShot(0, this, &Backend::refresh);
}

Backend::~Backend() {
    m_stopping=true;
    if(m_assistantProcess) {
        disconnect(m_assistantProcess,nullptr,this,nullptr);
        m_assistantProcess->kill();
        m_assistantProcess->waitForFinished(250);
    }
    if(m_benchmarkProcess) {
        disconnect(m_benchmarkProcess,nullptr,this,nullptr);
        m_benchmarkProcess->kill();
        m_benchmarkProcess->waitForFinished(250);
    }
    if(m_appearanceReadProcess) {
        disconnect(m_appearanceReadProcess,nullptr,this,nullptr);
        if(m_appearanceReadProcess->state()!=QProcess::NotRunning) {
            m_appearanceReadProcess->kill();
            m_appearanceReadProcess->waitForFinished(250);
        }
    }
}

void Backend::initializeSystem() {
    struct utsname kernel{};
    uname(&kernel);
    QString cpuModel;
    for (const auto &line : textFile("/proc/cpuinfo").split('\n')) {
        if (line.startsWith("model name")) { cpuModel = line.section(':', 1).trimmed(); break; }
    }
    QString distro = "Aether OS", osVersion;
    const auto account = getpwuid(geteuid());
    const auto displayName = account ? QString::fromLocal8Bit(account->pw_gecos).section(',', 0, 0).trimmed() : QString();
    for (const auto &line : textFile("/etc/os-release").split('\n')) {
        if (line.startsWith("PRETTY_NAME=")) distro = line.mid(12).remove('"');
        if (line.startsWith("VERSION_ID=")) osVersion = line.mid(11).remove('"');
    }
    const bool live = QFileInfo::exists("/run/live/medium") || textFile("/proc/cmdline").contains("boot=live");
    m_system = {
        {"name", "Aether OS"}, {"version", osVersion.isEmpty() ? QString("Non rilevata") : osVersion}, {"base", distro},
        {"controlVersion", AETHER_CONTROL_VERSION}, {"displayName", displayName},
        {"kernel", QString::fromLocal8Bit(kernel.release)}, {"architecture", QSysInfo::currentCpuArchitecture()},
        {"device", textFile("/sys/class/dmi/id/product_name")},
        {"cpu", cpuModel.isEmpty() ? QString("Non rilevata") : cpuModel},
        {"cores", static_cast<int>(sysconf(_SC_NPROCESSORS_ONLN))},
        {"live", live}, {"session", qEnvironmentVariable("XDG_SESSION_TYPE", "unknown")},
        {"homeUrl", QUrl::fromLocalFile(QDir::homePath()).toString()},
        {"locale", "it_IT"}, {"qtVersion", QString::fromLatin1(qVersion())}
    };
    for (auto item = launchers().cbegin(); item != launchers().cend(); ++item) {
        bool available = executable(item.value().program);
        if (item.key() == "steam") available = executable("/usr/bin/steam") || executable("/usr/games/steam");
        if (item.key() == "passwords") available = executable("/usr/bin/kwalletmanager6") || executable("/usr/bin/kwalletmanager5");
        if (item.key() == "installer") available = available && live && executable("/usr/bin/calamares");
        if (item.key() == "recovery-guide") available = available && QFileInfo("/usr/share/doc/aether-system/RECOVERY.md").isReadable();
        m_actions[item.key()] = available;
    }
    m_actions["backup"] = executable("/usr/bin/rsync");
    m_actions["power"] = executable(powerCommand);
    m_actions["system"] = executable(systemCommand);
    m_actions["appearance"] = executable(appearanceCommand);
    m_actions["desktop-migrate"] = executable("/usr/bin/aether-desktop-migrate");
    m_actions["compatibility"] = executable("/usr/bin/aether-update-admin") && !live;
    m_actions["diagnostics"] = executable(diagnosticsCommand);
    m_actions["assistant"] = executable(m_assistantProgram);
    emit actionsChanged();
}

bool Backend::glassEnabled() const {
    return m_compositorBlurAvailable && m_effectiveBlurAllowed && m_theme != "oled" && m_effects != "off" &&
        m_effects != "reduced" && m_power.value("profile").toString() != "ultra";
}

void Backend::setCompositorBlurAvailable(bool available) {
    if (m_compositorBlurAvailable == available) return;
    m_compositorBlurAvailable = available;
    emit themeChanged();
}

QVariantMap Backend::designSystem() const {
    static const QVariantMap tokens=[] {
        QFile file(":/design/vds-aether.json");
        if(file.open(QIODevice::ReadOnly))return jsonObject(file.readAll());
        // Tests can link the policy backend without the QML resource archive.
        return QVariantMap{};
    }();
    return tokens;
}

QVariantMap Backend::colors() const {
    const bool light=m_theme=="light", oled=m_theme=="oled", glass=glassEnabled();
    const auto tokens=designSystem();
    const auto palette=tokens.value("palettes").toMap().value(m_theme).toMap();
    const auto token=[&palette](const QString &name,const QString &fallback){return palette.value(name,fallback).toString();};
    const QString accent=m_customAccent.isEmpty()?tokens.value(light?"accent_action_light":"accent",light?"#2467c9":"#7bbaff").toString():m_customAccent;
    const auto alpha=[](const QString &color,int opacity){QColor c(color);c.setAlpha(opacity);return c.name(QColor::HexArgb);};
    const auto bg=token("background",light?"#f0f2f7":oled?"#000000":"#101116");
    const auto surface=token("surface",light?"#ffffff":oled?"#0c0d12":"#191b23");
    return {
        {"background",glass?alpha(bg,241):bg},
        {"sidebar",light?(glass?"#bcebf0f8":"#e8edf5"):oled?"#08090d":(glass?"#bd1c2433":"#1b202c")},
        {"surface",glass?alpha(surface,222):surface},
        {"surfaceRaised",light?"#ffffff":oled?"#191b22":"#2b3141"},
        {"border",token("line",light?"#d0d5df":"#353844")},
        {"text",token("text",light?"#171a25":"#f5f6fa")},
        {"secondary",token("muted",light?"#50586b":"#a8adbf")},
        {"tertiary",light?"#747e90":"#828da4"},
        {"accent",accent},{"accentBg",light?"#e3edff":"#23364f"},
        {"selection",light?"#cfdff3":"#33445d"},
        {"search",light?"#abffffff":oled?"#121319":"#b71a202c"},
        {"hover",light?"#7cffffff":"#50374458"},
        {"row",light?"#80ffffff":"#381e2635"},
        {"inspector",light?"#e9edf4":oled?"#08090d":"#1b2130"},
        {"green",light?"#18825f":"#83d7bd"},{"greenBg",light?"#e0f3ea":"#1c352f"},
        {"amber",light?"#9b6818":"#f1cb85"},{"red",light?"#bd3653":"#ff99ad"},
        {"violet",light?"#7b54cc":"#b9a2ef"},{"cyan",light?"#087d92":"#7dcdd9"},
        {"highlight",light?"#dfffffff":"#24ffffff"},
        {"radius",tokens.value("radius",20)},{"light",light},{"oled",oled},{"glass",glass}
    };
}

void Backend::setPage(const QString &page) {
    if(m_applicationMode!="control")return;
    static const QSet<QString> pages = {"overview", "control", "power", "monitor", "storage", "updates", "apps", "appearance", "security", "about", "gaming", "recovery", "health", "assistant"};
    if (!pages.contains(page) || m_page == page) return;
    m_page = page;
    emit pageChanged();
    updateTimers();
    refresh();
}

void Backend::setWindowActive(bool active) {
    if(m_applicationMode!="control")return;
    if (m_windowActive == active) return;
    m_windowActive = active;
    updateTimers();
    if (active) refresh();
}

void Backend::updateTimers() {
    const bool previous = sampling();
    if (m_windowActive && m_page == "monitor") m_monitorTimer.start();
    else {
        m_monitorTimer.stop();
        // Avoid attributing work done while hidden to the first visible two-second sample.
        m_lastCpu.reset();
        m_lastProcesses.clear();
    }
    if (m_windowActive && (m_page == "overview" || m_page == "power" || m_page == "control")) m_powerTimer.start();
    else m_powerTimer.stop();
    if (previous != sampling()) emit samplingChanged();
}

void Backend::refresh() {
    if(m_applicationMode!="control")return;
    if (m_page == "overview" || m_page == "power" || m_page == "control") readPower();
    if (m_page == "monitor" || m_page == "overview") readMonitor();
    if (m_page == "control") readControls();
    if (m_page == "storage") readStorage();
    if (m_page == "updates") readUpdates();
    if (m_page == "appearance") readAppearance();
    if (m_page == "security") readSecurity();
    if (m_page == "overview" || m_page == "updates" || m_page == "recovery" || m_page == "about") readMaintenance();
    if (m_page == "gaming") { readCompatibility(); readPower(); readHardware(); }
    if (m_page == "health") readHealth();
    if (m_page == "assistant") readAssistant();
}

QProcess *Backend::runRead(const QString &key, const QString &program, const QStringList &args, Completion done, int timeoutMilliseconds) {
    if (m_reads.contains(key)) return nullptr;
    m_reads.insert(key);
    auto process = new QProcess(this);
    process->setProcessEnvironment(processEnvironment());
    auto timeout = new QTimer(process);
    timeout->setSingleShot(true);
    const auto finish = [this, process, timeout, key, done](int exitCode) {
        if (process->property("finished-handled").toBool()) return;
        process->setProperty("finished-handled", true);
        timeout->stop();
        const auto output = process->readAllStandardOutput().left(1024 * 1024);
        QString error = QString::fromLocal8Bit(process->readAllStandardError()).trimmed().left(2000);
        if (process->property("timed-out").toBool()) error = "Il componente non ha risposto entro il tempo previsto.";
        if (process->error() == QProcess::FailedToStart) error = "Il componente richiesto non è disponibile. Verifica l'installazione di Aether.";
        else if (exitCode != 0 && error.isEmpty()) error = process->errorString();
        m_reads.remove(key);
        done(exitCode == 0, output, error);
        process->deleteLater();
    };
    connect(process, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
        [finish](int code, QProcess::ExitStatus state) { finish(state == QProcess::NormalExit ? code : -1); });
    connect(process, &QProcess::errorOccurred, this, [finish](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) finish(-1);
    });
    connect(timeout, &QTimer::timeout, process, [process] {
        process->setProperty("timed-out", true);
        process->kill();
    });
    timeout->start(std::clamp(timeoutMilliseconds, 1000, 90000));
    process->start(program, args);
    return process;
}

void Backend::readPower() {
    runRead("power", powerCommand, {"status", "--json"}, [this](bool ok, const QByteArray &data, const QString &error) {
        const auto result = jsonObject(data);
        const auto previousProfile = m_power.value("profile").toString();
        if (ok && result.contains("battery")) {
            m_power = result;
            m_power["available"] = true;
            m_power["error"] = "";
            m_power["sampledAt"] = QDateTime::currentDateTime().toString("HH:mm:ss");
        } else {
            m_power = {{"available", false}, {"battery", QVariantMap{}},
                {"error", error.isEmpty() ? "Dati energetici non disponibili su questo sistema." : error}};
        }
        emit powerChanged();
        if (previousProfile != m_power.value("profile").toString()) emit themeChanged();
    });
}

void Backend::readMonitor() {
    const auto cpu = aether::parseCpu(aether::readText("/proc/stat"));
    const auto ram = aether::parseMemory(aether::readText("/proc/meminfo"));
    std::optional<double> load;
    if (cpu && m_lastCpu) load = aether::cpuPercent(*m_lastCpu, *cpu);
    m_monitor["cpuPercent"] = load ? QVariant(*load) : QVariant();
    if (ram) {
        const double usedMiB = static_cast<double>(ram->totalKiB - ram->availableKiB) / 1024.0;
        m_monitor["usedMiB"] = usedMiB;
        m_monitor["totalMiB"] = static_cast<double>(ram->totalKiB) / 1024.0;
        m_monitor["ramPercent"] = 100.0 * (ram->totalKiB - ram->availableKiB) / ram->totalKiB;
        m_monitor["swapUsedMiB"] = static_cast<double>(ram->swapTotalKiB - ram->swapFreeKiB) / 1024.0;
        m_monitor["swapTotalMiB"] = static_cast<double>(ram->swapTotalKiB) / 1024.0;
    }
    m_monitor["uptimeSeconds"] = textFile("/proc/uptime").section(' ', 0, 0).toDouble();
    if (m_page == "monitor") {
        QVariantList rows;
        std::map<unsigned long, aether::Process> current;
        const auto delta = cpu && m_lastCpu && cpu->total > m_lastCpu->total ? cpu->total - m_lastCpu->total : 0;
        for (auto &process : aether::readProcesses()) {
            QVariant value;
            const auto prior = m_lastProcesses.find(process.pid);
            if (delta && prior != m_lastProcesses.end() && prior->second.startTime == process.startTime && process.ticks >= prior->second.ticks) {
                value = std::clamp(100.0 * static_cast<double>(process.ticks - prior->second.ticks) / delta, 0.0, 100.0);
            }
            rows.push_back(QVariantMap{
                {"pid", static_cast<qulonglong>(process.pid)}, {"name", QString::fromStdString(process.name)},
                {"cpu", value}, {"memoryMiB", static_cast<double>(process.rssBytes) / 1048576.0}});
            current.emplace(process.pid, std::move(process));
        }
        std::sort(rows.begin(), rows.end(), [](const QVariant &left, const QVariant &right) {
            const auto a = left.toMap(), b = right.toMap();
            if (a["cpu"].toDouble() != b["cpu"].toDouble()) return a["cpu"].toDouble() > b["cpu"].toDouble();
            return a["memoryMiB"].toDouble() > b["memoryMiB"].toDouble();
        });
        m_monitor["processCount"] = rows.size();
        rows = rows.mid(0, 12);
        m_monitor["processes"] = rows;
        m_lastProcesses = std::move(current);
        if (load) m_cpuHistory.push_back(*load);
        if (ram) m_ramHistory.push_back(m_monitor["ramPercent"]);
        while (m_cpuHistory.size() > 60) m_cpuHistory.removeFirst();
        while (m_ramHistory.size() > 60) m_ramHistory.removeFirst();
        m_monitor["cpuHistory"] = m_cpuHistory;
        m_monitor["ramHistory"] = m_ramHistory;
    }
    m_lastCpu = cpu;
    emit monitorChanged();
}

void Backend::readControls() {
    auto message = QDBusMessage::createMethodCall(networkService, networkPath,
        "org.freedesktop.DBus.Properties", "GetAll");
    message << networkInterface;
    auto watcher = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(message, 3000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<QVariantMap> reply = *watcher;
        // The global WirelessEnabled property exists even on Ethernet-only PCs.
        // Enable the switch only after finding a real Wi-Fi device.
        m_controls["wifiSupported"] = false;
        if (!reply.isError()) {
            const auto values = reply.value();
            m_controls["wifiEnabled"] = values.value("WirelessEnabled");
            m_controls["wifiHardwareEnabled"] = values.value("WirelessHardwareEnabled");
            const int state = values.value("State").toInt();
            m_controls["networkState"] = state >= 70 ? "Connesso a Internet" : state >= 50 ? "Rete locale" : "Non connesso";
            auto devicesMessage = QDBusMessage::createMethodCall(networkService, networkPath, networkInterface, "GetDevices");
            auto devices = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(devicesMessage, 3000), this);
            connect(devices, &QDBusPendingCallWatcher::finished, this, [this, devices] {
                QDBusPendingReply<QList<QDBusObjectPath>> devicesReply = *devices;
                if (!devicesReply.isError()) {
                    for (const auto &path : devicesReply.value()) {
                        auto property = QDBusMessage::createMethodCall(networkService, path.path(), "org.freedesktop.DBus.Properties", "Get");
                        property << QString("org.freedesktop.NetworkManager.Device") << QString("DeviceType");
                        auto type = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(property, 3000), this);
                        connect(type, &QDBusPendingCallWatcher::finished, this, [this, type] {
                            QDBusPendingReply<QDBusVariant> typeReply = *type;
                            if (!typeReply.isError() && typeReply.value().variant().toUInt() == 2) {
                                m_controls["wifiSupported"] = true;
                                emit controlsChanged();
                            }
                            type->deleteLater();
                        });
                    }
                }
                devices->deleteLater();
            });
        }
        emit controlsChanged();
        watcher->deleteLater();
    });
    readVolume();
    readBrightness();
    readBluetooth();
}

void Backend::networkPropertiesChanged(const QString &interface, const QVariantMap &changed, const QStringList &) {
    if (interface != networkInterface) return;
    if (changed.contains("WirelessEnabled")) m_controls["wifiEnabled"] = changed.value("WirelessEnabled");
    if (changed.contains("WirelessHardwareEnabled")) m_controls["wifiHardwareEnabled"] = changed.value("WirelessHardwareEnabled");
    if (changed.contains("State")) {
        const int state = changed.value("State").toInt();
        m_controls["networkState"] = state >= 70 ? "Connesso a Internet" : state >= 50 ? "Rete locale" : "Non connesso";
    }
    emit controlsChanged();
}

void Backend::setWifi(bool enabled) {
    auto message = QDBusMessage::createMethodCall(networkService, networkPath, "org.freedesktop.DBus.Properties", "Set");
    message << networkInterface << QString("WirelessEnabled") << QVariant::fromValue(QDBusVariant(enabled));
    auto watcher = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(message, 5000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<> reply = *watcher;
        if (reply.isError()) notify("Impossibile cambiare lo stato Wi-Fi: " + reply.error().message(), true);
        readControls();
        watcher->deleteLater();
    });
}

void Backend::readVolume() {
    runRead("volume", "/usr/bin/wpctl", {"get-volume", "@DEFAULT_AUDIO_SINK@"},
        [this](bool ok, const QByteArray &data, const QString &) {
            const QString output = QString::fromUtf8(data);
            const auto match = QRegularExpression("Volume:\\s+([0-9.]+)").match(output);
            m_controls["volumeSupported"] = ok && match.hasMatch();
            if (ok && match.hasMatch()) {
                m_controls["volume"] = qRound(match.captured(1).toDouble() * 100.0);
                m_controls["muted"] = output.contains("MUTED");
            }
            emit controlsChanged();
        });
}

void Backend::setVolume(int percent) {
    percent = std::clamp(percent, 0, 100);
    runRead("set-volume", "/usr/bin/wpctl", {"set-volume", "@DEFAULT_AUDIO_SINK@", QString::number(percent) + "%"},
        [this](bool ok, const QByteArray &, const QString &error) {
            if (!ok) notify("Volume non modificato: " + error, true);
            readVolume();
        });
}

void Backend::toggleMute() {
    runRead("mute", "/usr/bin/wpctl", {"set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"},
        [this](bool ok, const QByteArray &, const QString &error) {
            if (!ok) notify("Audio non modificato: " + error, true);
            readVolume();
        });
}

void Backend::readBrightness() {
    auto message = QDBusMessage::createMethodCall(brightnessService, brightnessPath, brightnessInterface, "brightnessMax");
    auto watcher = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(message, 2000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<int> maximum = *watcher;
        m_controls["brightnessSupported"] = !maximum.isError() && maximum.value() > 0;
        if (!maximum.isError() && maximum.value() > 0) {
            m_controls["brightnessMax"] = maximum.value();
            auto currentMessage = QDBusMessage::createMethodCall(brightnessService, brightnessPath, brightnessInterface, "brightness");
            auto current = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(currentMessage, 2000), this);
            connect(current, &QDBusPendingCallWatcher::finished, this, [this, current] {
                QDBusPendingReply<int> value = *current;
                if (!value.isError()) m_controls["brightness"] = qRound(100.0 * value.value() / m_controls.value("brightnessMax").toInt());
                else m_controls["brightnessSupported"] = false;
                emit controlsChanged();
                current->deleteLater();
            });
        }
        emit controlsChanged();
        watcher->deleteLater();
    });
}

void Backend::setBrightness(int percent) {
    if (!m_controls.value("brightnessSupported").toBool()) return;
    const int value = qRound(std::clamp(percent, 1, 100) * m_controls.value("brightnessMax").toInt() / 100.0);
    auto message = QDBusMessage::createMethodCall(brightnessService, brightnessPath, brightnessInterface, "setBrightness");
    message << value;
    auto watcher = new QDBusPendingCallWatcher(QDBusConnection::sessionBus().asyncCall(message, 3000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<> reply = *watcher;
        if (reply.isError()) notify("Luminosità non modificata: " + reply.error().message(), true);
        readBrightness();
        watcher->deleteLater();
    });
}

void Backend::readStorage() {
    QVariantList volumes;
    QSet<QString> seen;
    for (const auto &volume : QStorageInfo::mountedVolumes()) {
        if (!volume.isValid() || !volume.isReady() || volume.bytesTotal() <= 0) continue;
        const auto path = volume.rootPath();
        if (path != "/" && !path.startsWith("/home") && !path.startsWith("/media") && !path.startsWith("/mnt") && !path.startsWith("/run/media")) continue;
        if (seen.contains(path)) continue;
        seen.insert(path);
        volumes.push_back(QVariantMap{{"path", path}, {"name", volume.displayName()},
            {"filesystem", QString::fromUtf8(volume.fileSystemType())},
            {"totalGiB", volume.bytesTotal() / 1073741824.0}, {"freeGiB", volume.bytesAvailable() / 1073741824.0},
            {"usedPercent", 100.0 * (volume.bytesTotal() - volume.bytesAvailable()) / volume.bytesTotal()},
            {"readOnly", volume.isReadOnly()}});
    }
    m_storage["volumes"] = volumes;
    emit storageChanged();
    runRead("storage", systemCommand, {"status", "--json"}, [this](bool ok, const QByteArray &data, const QString &error) {
        m_storage["details"] = ok ? jsonObject(data) : QVariantMap{{"error", error}};
        m_storage["available"] = ok;
        emit storageChanged();
    });
    runRead("snapshots", systemCommand, {"snapshots", "--json"}, [this](bool ok, const QByteArray &data, const QString &error) {
        m_storage["snapshots"] = ok ? jsonObject(data) : QVariantMap{{"error", error}};
        emit storageChanged();
    });
}

void Backend::readUpdates() {
    runRead("updates", systemCommand, {"check-updates", "--json"}, [this](bool ok, const QByteArray &data, const QString &error) {
        m_updates = ok ? jsonObject(data) : QVariantMap{{"error", error}};
        m_updates["available"] = ok;
        emit updatesChanged();
    });
}

void Backend::readMaintenance() {
    runRead("maintenance", systemCommand, {"status", "--json"}, [this](bool ok, const QByteArray &data, const QString &error) {
        m_maintenance = ok ? jsonObject(data) : QVariantMap{{"error", error}};
        m_maintenance["available"] = ok;
        emit maintenanceChanged();
    });
}

void Backend::readHardware() {
    runRead("hardware",powerCommand,{"hardware","--json"},[this](bool ok,const QByteArray &data,const QString &error) {
        m_hardware=ok?jsonObject(data):QVariantMap{{"error",error}};
        m_hardware["available"]=ok;emit hardwareChanged();
    });
}

void Backend::readHealth() {
    if (m_reads.contains("health")) return;
    m_health["loading"] = true;
    emit healthChanged();
    runRead("health", diagnosticsCommand, {}, [this](bool ok, const QByteArray &data, const QString &error) {
        const auto report = jsonObject(data);
        if (ok && report.value("schema_version").toInt() == 2 && report.value("kind").toString() == "aurora-local-diagnostics") {
            m_health = report;
            m_health["available"] = true;
        } else {
            m_health = {{"available", false}, {"error", error.isEmpty() ? "Il componente diagnostico non ha restituito un rapporto valido." : error}};
        }
        m_health["loading"] = false;
        emit healthChanged();
    });
}

void Backend::startBenchmark(int seconds) {
    if (benchmarking()) return;
    if (!QSet<int>{15, 30, 60}.contains(seconds) || !m_actions.value("power").toBool()) {
        notify("Scegli una misura di 15, 30 o 60 secondi su un sistema con Aether Power.", true); return;
    }
    m_benchmarkCancelled = false;
    m_benchmarkProcess = runRead("benchmark", powerCommand, {"benchmark", "--duration", QString::number(seconds)},
        [this](bool ok, const QByteArray &data, const QString &error) {
            m_benchmarkProcess = nullptr;
            const auto result = jsonObject(data);
            if (m_benchmarkCancelled) notify("Misurazione interrotta. Il sistema non è stato modificato.");
            else if (ok && result.value("kind").toString() == "on-demand-power-benchmark" && result.value("sample_count").toInt() > 0) {
                m_benchmark = result;
                notify("Misurazione completata. Il risultato si può includere nel rapporto locale.");
            } else notify(error.isEmpty() ? "Misurazione non disponibile. Nessun valore è stato inventato." : error, true);
            emit healthChanged();
        }, (seconds + 15) * 1000);
    emit healthChanged();
}

void Backend::cancelBenchmark() {
    if (!m_benchmarkProcess) return;
    m_benchmarkCancelled = true;
    m_benchmarkProcess->kill();
}

void Backend::readAssistant() {
    if (assistantBusy() || m_reads.contains("assistant-status")) return;
    m_assistant["loading"] = true;
    emit assistantChanged();
    runRead("assistant-status", m_assistantProgram, {"status"}, [this](bool ok, const QByteArray &data, const QString &error) {
        const auto report = jsonObject(data);
        if (report.value("schema_version").toInt() == 1) m_assistant = report;
        else m_assistant = {{"available", false}, {"state", "unavailable"}, {"models", QVariantList{}},
            {"error", QVariantMap{{"message", error.isEmpty() ? "Il componente Assistant non è disponibile." : error}}}};
        if (!ok) m_assistant["available"] = false;
        m_assistant["loading"] = false;
        emit assistantChanged();
    });
}

void Backend::askAssistant(const QString &model, const QString &prompt, bool consent) {
    if (assistantBusy()) return;
    const auto bytes = prompt.toUtf8();
    if (!consent || prompt.trimmed().isEmpty() || bytes.size() > 8192 || prompt.contains(QChar(0))) {
        notify("Scrivi una domanda entro 8 KiB e autorizza l'invio al modello locale.", true); return;
    }
    const auto models = m_assistant.value("models").toList();
    const bool known = std::any_of(models.cbegin(), models.cend(), [&model](const QVariant &entry) { return entry.toMap().value("name").toString() == model; });
    if (!known || !m_assistant.value("available").toBool()) {
        notify("Scegli un modello locale disponibile. Aggiorna lo stato se hai appena configurato il motore.", true); return;
    }
    m_assistantCancelled = false;
    m_assistantReply.clear();
    m_assistant["error"] = QVariantMap{};
    m_assistantProcess = runRead("assistant-chat", m_assistantProgram, {"chat", "--model", model, "--enable", "--stdin"},
        [this](bool ok, const QByteArray &data, const QString &error) {
            m_assistantProcess = nullptr;
            const auto response = jsonObject(data);
            if (m_assistantCancelled) {
                m_assistant["error"] = QVariantMap{{"message", "Richiesta chiusa. Nessuna risposta è stata acquisita; il runtime locale gestisce l'arresto del modello."}};
            } else if (ok && response.value("state").toString() == "success" && response.value("response").typeId() == QMetaType::QString) {
                m_assistantReply = response.value("response").toString().left(65536);
                m_assistant["error"] = QVariantMap{};
            } else {
                auto details = response.value("error").toMap();
                if (details.value("message").toString().isEmpty()) details["message"] = error.isEmpty() ? "Il modello locale non ha restituito una risposta." : error;
                m_assistant["error"] = details;
            }
            emit assistantChanged();
        }, 75000);
    // Prompt text never enters argv, shell commands, diagnostics or log files.
    if (m_assistantProcess) { m_assistantProcess->write(bytes); m_assistantProcess->closeWriteChannel(); }
    emit assistantChanged();
}

void Backend::cancelAssistant() {
    if (!m_assistantProcess) return;
    m_assistantCancelled = true;
    m_assistantProcess->kill();
}

void Backend::readCompatibility() {
    if (m_reads.contains("compatibility")) return;
    QVariantList components;
    const QList<QVariantMap> definitions = {
        {{"key", "steam"}, {"name", "Steam"}, {"icon", "input-gaming"}, {"packages", QStringList{"steam-installer"}}},
        {{"key", "mesa"}, {"name", "Mesa e Vulkan a 32 bit"}, {"icon", "video-display"},
            {"packages", QStringList{"mesa-vulkan-drivers:i386", "libglx-mesa0:i386", "libgl1-mesa-dri:i386"}}},
        {{"key", "vmware"}, {"name", "Integrazione VMware"}, {"icon", "computer"}, {"packages", QStringList{"open-vm-tools-desktop"}}},
        {{"key", "flatpak"}, {"name", "Flatpak"}, {"icon", "applications-all"}, {"packages", QStringList{"flatpak"}}}
    };
    QStringList query = {"-W", "-f=${Package}\t${Architecture}\t${db:Status-Status}\t${Version}\n"};
    const auto machine = textFile("/sys/class/dmi/id/product_name") + " " + textFile("/sys/class/dmi/id/sys_vendor");
    for (auto component : definitions) {
        component["supported"] = component.value("key").toString() == "vmware"
            ? machine.contains("vmware", Qt::CaseInsensitive)
            : (component.value("key").toString() == "flatpak" || QSysInfo::currentCpuArchitecture() == "x86_64");
        component["installed"] = false;
        component["version"] = QVariant();
        query.append(component.value("packages").toStringList());
        components.push_back(component);
    }
    m_compatibility = {{"items", components}, {"checking", true}, {"helperAvailable", m_actions.value("compatibility")}, {"error", ""}};
    emit compatibilityChanged();
    runRead("compatibility", "/usr/bin/dpkg-query", query,
        [this](bool ok, const QByteArray &data, const QString &error) {
            QMap<QString, QString> installed;
            // dpkg-query exits 1 if any optional package is absent. Parse valid
            // installed rows, and require every package of a component set.
            for (const auto &line : QString::fromUtf8(data).split('\n')) {
                const auto fields = line.split('\t');
                if (fields.size() != 4 || fields[2] != "installed") continue;
                installed[fields[0]] = fields[3];
                installed[fields[0] + ":" + fields[1]] = fields[3];
            }
            auto components = m_compatibility.value("items").toList();
            for (auto &value : components) {
                auto component = value.toMap();
                const auto packages = component.value("packages").toStringList();
                bool complete = !packages.isEmpty();
                for (const auto &package : packages) complete = complete && installed.contains(package);
                component["installed"] = complete;
                component["version"] = complete ? QVariant(installed.value(packages.first())) : QVariant();
                value = component;
            }
            m_compatibility["items"] = components;
            m_compatibility["checking"] = false;
            if (!ok && data.isEmpty() && !error.contains("no packages found matching")) m_compatibility["error"] = error;
            emit compatibilityChanged();
        });
}

void Backend::compatibilityAction(const QString &action) {
    static const QMap<QString, QString> actions = {
        {"steam", "Installazione di Steam"}, {"mesa", "Installazione delle librerie grafiche a 32 bit"},
        {"vmware", "Installazione dell'integrazione VMware"}, {"flatpak", "Installazione di Flatpak e configurazione Flathub"}
    };
    if (!actions.contains(action) || !m_actions.value("compatibility").toBool()) return;
    runOperation(actions.value(action), "/usr/bin/pkexec", {"/usr/bin/aether-update-admin", action});
}

void Backend::readBluetooth() {
    auto message = QDBusMessage::createMethodCall("org.bluez", "/", "org.freedesktop.DBus.ObjectManager", "GetManagedObjects");
    auto watcher = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(message, 3000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<BluezObjects> reply = *watcher;
        m_controls["bluetoothSupported"] = false;
        m_controls["bluetoothEnabled"] = false;
        m_controls["bluetoothConnected"] = 0;
        m_bluetoothAdapter.clear();
        if (!reply.isError()) {
            const auto objects = reply.value();
            for (auto item = objects.cbegin(); item != objects.cend(); ++item) {
                if (!item.value().contains("org.bluez.Adapter1")) continue;
                const auto adapter = item.value().value("org.bluez.Adapter1");
                m_bluetoothAdapter = item.key().path();
                m_controls["bluetoothSupported"] = true;
                m_controls["bluetoothEnabled"] = adapter.value("Powered").toBool();
                m_controls["bluetoothName"] = adapter.value("Alias");
                break;
            }
            int connected = 0;
            for (auto item = objects.cbegin(); item != objects.cend(); ++item)
                if (item.value().contains("org.bluez.Device1") && item.value().value("org.bluez.Device1").value("Connected").toBool()) ++connected;
            m_controls["bluetoothConnected"] = connected;
        }
        emit controlsChanged();
        watcher->deleteLater();
    });
}

void Backend::bluetoothPropertiesChanged(const QString &interface, const QVariantMap &changed, const QStringList &) {
    if (interface == "org.bluez.Adapter1" && changed.contains("Powered")) {
        if (m_page == "control" && m_windowActive) readBluetooth();
    } else if (interface == "org.bluez.Device1" && changed.contains("Connected")) {
        if (m_page == "control" && m_windowActive) readBluetooth();
    }
}

void Backend::setBluetooth(bool enabled) {
    if (m_bluetoothAdapter.isEmpty() || !m_controls.value("bluetoothSupported").toBool()) return;
    auto message = QDBusMessage::createMethodCall("org.bluez", m_bluetoothAdapter, "org.freedesktop.DBus.Properties", "Set");
    message << QString("org.bluez.Adapter1") << QString("Powered") << QVariant::fromValue(QDBusVariant(enabled));
    auto watcher = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(message, 5000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<> reply = *watcher;
        if (reply.isError()) notify("Bluetooth non modificato: " + reply.error().message(), true);
        readBluetooth();
        watcher->deleteLater();
    });
}

void Backend::readAppearance() {
    const auto state=appearanceStateRoot();
    // Watch the nearest existing container as well: the desktop may create its
    // session-scoped renderer cache after a native application has opened.
    auto stateContainer=state+"/aether";
    while(!QFileInfo::exists(stateContainer)&&stateContainer!="/")stateContainer=QFileInfo(stateContainer).path();
    if(!m_rendererParentWatch.isEmpty()&&m_rendererParentWatch!=stateContainer&&m_rendererParentWatch!="/var/lib/aether-power")
        m_settingsWatch.removePath(m_rendererParentWatch);
    m_rendererParentWatch=stateContainer;
    const QStringList watchPaths = {configRoot(), configRoot() + "/aether",
        configRoot() + "/aether/appearance.json", configRoot() + "/kdeglobals",
        stateContainer,state+"/aether/renderer.json"};
    for (const auto &path : watchPaths)
        if (QFileInfo::exists(path) && !m_settingsWatch.files().contains(path) && !m_settingsWatch.directories().contains(path))
            m_settingsWatch.addPath(path);
    auto preferences = jsonObject(textFile(configRoot() + "/aether/appearance.json").toUtf8());
    const auto scheme = preferences.value("scheme").toString();
    if (scheme == "dark" || scheme == "light" || scheme == "oled") m_theme = scheme;
    else {
        // Respect an existing KDE appearance when migrating a user who has not
        // written Aether's own preferences. Light is only a fresh-default choice.
        QSettings desktop(configRoot()+"/kdeglobals",QSettings::IniFormat);
        // QSettings maps the INI [General] group to its root key space; KDE's
        // KConfig does not. Accept the escaped-group form as a migration fallback.
        const auto colorScheme=desktop.value("ColorScheme",desktop.value("General/ColorScheme")).toString();
        if(colorScheme.contains("OLED",Qt::CaseInsensitive))m_theme="oled";
        else if(colorScheme.contains("Dark",Qt::CaseInsensitive))m_theme="dark";
        else m_theme="light";
    }
    const auto effects = preferences.value("effects").toString();
    if (effects == "auto" || effects == "full" || effects == "reduced" || effects == "off") m_effects = effects;
    m_accent = preferences.value("accent", "scheme").toString();
    m_wallpaper = preferences.value("wallpaper").toString();
    m_customAccent.clear();
    if (m_accent == "wallpaper") {
        QSettings settings(configRoot() + "/kdeglobals", QSettings::IniFormat);
        auto components = settings.value("AccentColor",settings.value("General/AccentColor")).toStringList();
        if (components.size() == 1) components = components.first().split(',');
        if (components.size() >= 3) {
            QColor accent(components[0].toInt(), components[1].toInt(), components[2].toInt());
            if (accent.isValid()) {
                // Keep foreground controls readable on both the light and dark surfaces.
                auto hsl = accent.toHsl();
                hsl.setHslF(hsl.hslHueF() < 0 ? 0.68 : hsl.hslHueF(), std::clamp<double>(hsl.hslSaturationF(), 0.35, 0.85), m_theme == "light" ? 0.42 : 0.73);
                m_customAccent = hsl.name();
            }
        }
    }
    emit themeChanged();
    readAppearancePolicy();
}

void Backend::readAppearancePolicy() {
    if(m_stopping)return;
    // KWin's effect availability alone does not establish hardware rendering.
    // Stay opaque until the shared desktop policy confirms that blur is allowed.
    if(m_effectiveBlurAllowed){m_effectiveBlurAllowed=false;emit themeChanged();}
    if(m_reads.contains("appearance-policy")){m_appearanceReadPending=true;return;}
    m_appearanceReadPending=false;
    m_appearanceReadProcess=runRead("appearance-policy",m_appearanceStatusProgram,{"--status"},
        [this](bool ok,const QByteArray &data,const QString &) {
            m_appearanceReadProcess=nullptr;
            if(m_stopping)return;
            if(m_appearanceReadPending) {
                m_appearanceReadPending=false;
                QTimer::singleShot(0,this,&Backend::readAppearancePolicy);
                return; // A cache/configuration change made this result stale.
            }
            const auto policy=jsonObject(data);
            const auto blur=policy.value("blurEnabled"),fallback=policy.value("rendererFallback");
            const auto renderer=policy.value("renderer");
            const bool knownRenderer=renderer.metaType().id()==QMetaType::QString&&!renderer.toString().trimmed().isEmpty()&&renderer.toString()!="unknown";
            const bool allowed=ok&&knownRenderer&&blur.metaType().id()==QMetaType::Bool&&fallback.metaType().id()==QMetaType::Bool&&blur.toBool()&&!fallback.toBool();
            if(m_effectiveBlurAllowed!=allowed){m_effectiveBlurAllowed=allowed;emit themeChanged();}
        });
}

void Backend::readSecurity() {
    QSettings lock(configRoot() + "/kscreenlockerrc", QSettings::IniFormat);
    const auto account = getpwuid(geteuid());
    m_security = {{"account", account ? QString::fromLocal8Bit(account->pw_name) : QString("Non rilevato")},
        {"uid", static_cast<qulonglong>(geteuid())},
        {"live", m_system.value("live")}, {"autoLockConfigured", lock.contains("Daemon/Autolock")},
        {"autoLock", lock.contains("Daemon/Autolock") ? QVariant(lock.value("Daemon/Autolock").toBool()) : QVariant()},
        {"lockTimeoutMinutes", lock.contains("Daemon/Timeout") ? QVariant(lock.value("Daemon/Timeout").toInt()) : QVariant()},
        {"firewallVerified", false}, {"encryptionVerified", false}};
    emit securityChanged();
    runRead("security", systemCommand, {"status", "--json"}, [this](bool ok, const QByteArray &data, const QString &) {
        if (ok) {
            const auto details = jsonObject(data).value("security").toMap();
            m_security["secureBoot"] = details.value("secure_boot");
            m_security["kernelLockdown"] = details.value("kernel_lockdown");
            emit securityChanged();
        }
    });
}

void Backend::setTheme(const QString &scheme) {
    if (scheme != "dark" && scheme != "light" && scheme != "oled") return;
    applyAppearance(scheme);
}

void Backend::setEffects(const QString &effects) {
    if (effects != "auto" && effects != "full" && effects != "reduced" && effects != "off") return;
    applyAppearance("effects-" + effects);
}

void Backend::setAccent(const QString &accent) {
    if (accent != "wallpaper" && accent != "scheme") return;
    applyAppearance("accent-" + accent);
}

void Backend::setWallpaper(const QUrl &wallpaper) {
    if (!wallpaper.isLocalFile()) { notify("Scegli un'immagine locale.", true); return; }
    const QFileInfo file(wallpaper.toLocalFile());
    static const QSet<QString> suffixes = {"png", "jpg", "jpeg", "webp", "bmp", "svg"};
    if (!file.isFile() || !file.isReadable() || !suffixes.contains(file.suffix().toLower())) {
        notify("Immagine non leggibile o formato non supportato.", true); return;
    }
    runRead("appearance", appearanceCommand, {"--wallpaper", file.canonicalFilePath()},
        [this](bool ok, const QByteArray &, const QString &error) {
            if (ok) { readAppearance(); notify("Sfondo aggiornato."); }
            else notify("Sfondo non modificato: " + error, true);
        });
}

void Backend::applyAppearance(const QString &argument) {
    runRead("appearance", appearanceCommand, {argument}, [this](bool ok, const QByteArray &, const QString &error) {
        if (ok) { readAppearance(); notify("Aspetto aggiornato."); }
        else notify("Aspetto non modificato: " + error, true);
    });
}

void Backend::openAction(const QString &action) {
    if (!launchers().contains(action) || !m_actions.value(action).toBool()) {
        notify("Questa applicazione non è installata nell'immagine corrente.", true);
        return;
    }
    auto command = launchers().value(action);
    if (action == "steam") command.program = executable("/usr/games/steam") ? "/usr/games/steam" : "/usr/bin/steam";
    if (action == "passwords") command.program = executable("/usr/bin/kwalletmanager6") ? "/usr/bin/kwalletmanager6" : "/usr/bin/kwalletmanager5";
    if (!QProcess::startDetached(command.program, command.args)) notify("Impossibile avviare l'applicazione.", true);
}

void Backend::openControl(const QString &page) {
    static const QSet<QString> pages={"overview","control","power","monitor","storage","updates","apps","appearance","security","about","gaming","recovery","health","assistant"};
    if(!pages.contains(page))return;
    if(m_applicationMode=="control"){setPage(page);return;}
    if(!QProcess::startDetached(QCoreApplication::applicationFilePath(),{"--page",page}))notify("Impossibile aprire Aether Control.",true);
}

void Backend::setAutomation(const QString &mode) {
    static const QSet<QString> modes={"off","check","download","install"};
    if(!modes.contains(mode))return;
    runOperation("Preferenze degli aggiornamenti automatici", "/usr/bin/pkexec",{systemCommand,"set-automation",mode});
}

void Backend::setProfile(const QString &profile) {
    static const QSet<QString> profiles = {"ultra", "efficiency", "balanced", "performance"};
    if (!profiles.contains(profile)) return;
    runOperation("Applicazione del profilo energetico", "/usr/bin/pkexec", {powerCommand, "apply", profile});
}

void Backend::sessionAction(const QString &action) {
    QDBusMessage message;
    QDBusConnection bus = QDBusConnection::systemBus();
    if (action == "lock") {
        bus = QDBusConnection::sessionBus();
        message = QDBusMessage::createMethodCall("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "Lock");
    } else if (action == "reboot") {
        if (busy()) { notify("Attendi la conclusione dell’operazione prima di riavviare.", true); return; }
        message = QDBusMessage::createMethodCall("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "Reboot");
        message << true;
    } else if (action == "suspend" || action == "hibernate") {
        message = QDBusMessage::createMethodCall("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
            action == "suspend" ? "Suspend" : "Hibernate");
        message << true;
    } else return;
    auto watcher = new QDBusPendingCallWatcher(bus.asyncCall(message, 15000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, watcher] {
        QDBusPendingReply<> reply = *watcher;
        if (reply.isError()) notify("Operazione non disponibile: " + reply.error().message(), true);
        watcher->deleteLater();
    });
}

void Backend::systemAction(const QString &action) {
    static const QMap<QString, QString> titles = {
        {"refresh", "Aggiornamento dell'indice dei pacchetti"},
        {"upgrade", "Installazione degli aggiornamenti del sistema"},
        {"upgrade-aether", "Aggiornamento protetto di Aether"},
        {"rollback-aether", "Ripristino dei componenti Aether"},
        {"snapshot", "Creazione dello snapshot"},
        {"clean-cache", "Pulizia dei pacchetti scaricati"}
    };
    if (!titles.contains(action)) return;
    runOperation(titles.value(action), "/usr/bin/pkexec", {systemCommand, action});
}

void Backend::removeSnapshot(const QString &identifier) {
    static const QRegularExpression allowed("^aether-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{8}\\z");
    if (!allowed.match(identifier).hasMatch()) return;
    runOperation("Rimozione dello snapshot", "/usr/bin/pkexec", {systemCommand, "remove-snapshot", identifier});
}

void Backend::migrateDesktop() {
    if (!m_actions.value("desktop-migrate").toBool() || busy()) return;
    runOperation("Aggiornamento del desktop Aether", "/usr/bin/aether-desktop-migrate", {"--apply"});
}

void Backend::runOperation(const QString &title, const QString &program, const QStringList &args, bool cancellable) {
    if (busy()) { notify("Attendi il completamento dell'operazione in corso.", true); return; }
    m_operation = new QProcess(this);
    auto process = m_operation;
    process->setProcessEnvironment(processEnvironment());
    process->setProcessChannelMode(QProcess::MergedChannels);
    m_operationTitle = title;
    m_operationLog.clear();
    m_cancellable = cancellable;
    emit operationChanged();
    connect(process, &QProcess::readyReadStandardOutput, this, [this, process] {
        m_operationLog.append(QString::fromLocal8Bit(process->readAllStandardOutput()).replace('\r', '\n'));
        if (m_operationLog.size() > 32000) m_operationLog = m_operationLog.right(32000);
        emit operationChanged();
    });
    const auto finish = [this, process, program](int code, const QString &message) {
        if (process->property("finished-handled").toBool()) return;
        process->setProperty("finished-handled", true);
        m_operationLog.append(QString::fromLocal8Bit(process->readAllStandardOutput()));
        if (!message.isEmpty()) m_operationLog.append('\n' + message);
        const bool cancelled = process->property("user-cancelled").toBool();
        m_operation = nullptr;
        m_cancellable = false;
        emit operationChanged();
        if (cancelled) notify("Copia interrotta. La cartella di destinazione contiene un backup parziale.", true);
        else if (code == 0 && program == "/usr/bin/aether-desktop-migrate") {
            const auto outcome = jsonObject(m_operationLog.toUtf8());
            const auto backup = outcome.value("backup").toString();
            notify(outcome.value("message", "Desktop aggiornato.").toString() + (backup.isEmpty() ? QString() : " Copia salvata: " + backup));
            readAppearance();
        }
        else if (code == 0) notify("Operazione completata.");
        else if (code == 126 || code == 127) notify("Operazione annullata o autorizzazione non concessa.", true);
        else notify("L'operazione non è stata completata. Consulta i dettagli.", true);
        readPower();
        if (m_page == "storage") readStorage();
        if (m_page == "updates") readUpdates();
        if (m_page == "updates" || m_page == "recovery" || m_page == "overview") readMaintenance();
        if (m_page == "gaming") { initializeSystem(); readCompatibility(); }
        process->deleteLater();
    };
    connect(process, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
        [finish](int code, QProcess::ExitStatus status) { finish(status == QProcess::NormalExit ? code : -1, {}); });
    connect(process, &QProcess::errorOccurred, this, [finish, process](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) finish(-1, process->errorString());
    });
    process->start(program, args);
}

void Backend::startBackup(const QUrl &source, const QUrl &destination) {
    if (busy()) { notify("È già in corso un'operazione.", true); return; }
    if (!source.isLocalFile() || !destination.isLocalFile()) { notify("Scegli due cartelle locali; puoi usare un disco esterno montato.", true); return; }
    const QFileInfo sourceInfo(source.toLocalFile()), destinationInfo(destination.toLocalFile());
    const auto sourcePath = sourceInfo.canonicalFilePath(), destinationPath = destinationInfo.canonicalFilePath();
    if (!sourceInfo.isDir() || !destinationInfo.isDir() || sourcePath.isEmpty() || destinationPath.isEmpty()) {
        notify("Le cartelle selezionate non sono accessibili.", true); return;
    }
    if (sourcePath == "/" || destinationPath == sourcePath || destinationPath.startsWith(sourcePath + "/")) {
        notify("Scegli una destinazione esterna alla cartella di origine. Questa funzione copia i file personali, non l'intero sistema.", true); return;
    }
    const auto name = "Aether-Backup-" + QDateTime::currentDateTime().toString("yyyyMMdd-HHmmss") + "-" + QUuid::createUuid().toString(QUuid::Id128).left(6);
    QDir directory(destinationPath);
    if (!directory.mkdir(name)) { notify("Non posso creare la cartella di backup nella destinazione selezionata.", true); return; }
    const auto target = directory.filePath(name);
    runOperation("Backup dei file → " + target, "/usr/bin/rsync",
        {"--archive", "--safe-links", "--no-devices", "--no-specials", "--one-file-system", "--info=progress2", "--", sourcePath + "/", target + "/"}, true);
}

void Backend::cancelOperation() {
    if (!cancellable()) return;
    m_operation->setProperty("user-cancelled", true);
    m_operation->terminate();
}

void Backend::exportDiagnostics() {
    runRead("export-health", diagnosticsCommand, {}, [this](bool ok, const QByteArray &data, const QString &error) {
        const auto document = QJsonDocument::fromJson(data);
        if (!ok || !document.isObject() || document.object().value("kind").toString() != "aurora-local-diagnostics") {
            notify(error.isEmpty() ? "Il rapporto diagnostico non è disponibile." : error, true); return;
        }
        auto report = document.object();
        if (!m_benchmark.isEmpty()) report["benchmark"] = QJsonObject::fromVariantMap(m_benchmark);
        auto folder = QStandardPaths::writableLocation(QStandardPaths::DocumentsLocation);
        if (folder.isEmpty()) folder = QDir::homePath();
        if (!QDir().mkpath(folder)) { notify("Non posso creare la cartella dei documenti.", true); return; }
        const auto path = folder + "/Aether-report-" + QDateTime::currentDateTime().toString("yyyyMMdd-HHmmss") + "-" + QUuid::createUuid().toString(QUuid::WithoutBraces).left(8) + ".json";
        QFile file(path);
        if (!file.open(QIODevice::WriteOnly | QIODevice::NewOnly)) { notify("Impossibile creare il rapporto: " + file.errorString(), true); return; }
        const auto encoded = QJsonDocument(report).toJson();
        if (!file.setPermissions(QFile::ReadOwner | QFile::WriteOwner) || file.write(encoded) != encoded.size() || !file.flush()) {
            file.close(); file.remove(); notify("Impossibile salvare il rapporto completo.", true); return;
        }
        notify("Rapporto locale salvato: " + path + ". Controllalo prima di condividerlo.");
    });
}

void Backend::notify(const QString &text, bool error) {
    m_notification = text;
    m_notificationError = error;
    emit notificationChanged();
}

void Backend::clearNotification() {
    m_notification.clear();
    emit notificationChanged();
}
