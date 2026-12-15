// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Metrics.h"
#include <QObject>
#include <QProcess>
#include <QPointer>
#include <QFileSystemWatcher>
#include <QSet>
#include <QTimer>
#include <QUrl>
#include <QVariantMap>
#include <functional>
#include <map>

class Backend final : public QObject {
    Q_OBJECT
    Q_PROPERTY(QString applicationMode READ applicationMode CONSTANT)
    Q_PROPERTY(QVariantMap designSystem READ designSystem CONSTANT)
    Q_PROPERTY(QString page READ page WRITE setPage NOTIFY pageChanged)
    Q_PROPERTY(QString theme READ theme NOTIFY themeChanged)
    Q_PROPERTY(QString effects READ effects NOTIFY themeChanged)
    Q_PROPERTY(QString accent READ accent NOTIFY themeChanged)
    Q_PROPERTY(QString wallpaper READ wallpaper NOTIFY themeChanged)
    Q_PROPERTY(QVariantMap colors READ colors NOTIFY themeChanged)
    Q_PROPERTY(QVariantMap systemInfo READ systemInfo CONSTANT)
    Q_PROPERTY(QVariantMap power READ power NOTIFY powerChanged)
    Q_PROPERTY(QVariantMap monitor READ monitor NOTIFY monitorChanged)
    Q_PROPERTY(QVariantMap controls READ controls NOTIFY controlsChanged)
    Q_PROPERTY(QVariantMap storage READ storage NOTIFY storageChanged)
    Q_PROPERTY(QVariantMap updates READ updates NOTIFY updatesChanged)
    Q_PROPERTY(QVariantMap security READ security NOTIFY securityChanged)
    Q_PROPERTY(QVariantMap maintenance READ maintenance NOTIFY maintenanceChanged)
    Q_PROPERTY(QVariantMap hardware READ hardware NOTIFY hardwareChanged)
    Q_PROPERTY(QVariantMap compatibility READ compatibility NOTIFY compatibilityChanged)
    Q_PROPERTY(QVariantMap health READ health NOTIFY healthChanged)
    Q_PROPERTY(QVariantMap benchmark READ benchmark NOTIFY healthChanged)
    Q_PROPERTY(bool benchmarking READ benchmarking NOTIFY healthChanged)
    Q_PROPERTY(QVariantMap assistant READ assistant NOTIFY assistantChanged)
    Q_PROPERTY(QString assistantReply READ assistantReply NOTIFY assistantChanged)
    Q_PROPERTY(bool assistantBusy READ assistantBusy NOTIFY assistantChanged)
    Q_PROPERTY(bool glassEnabled READ glassEnabled NOTIFY themeChanged)
    Q_PROPERTY(QVariantMap actions READ actions NOTIFY actionsChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY operationChanged)
    Q_PROPERTY(bool cancellable READ cancellable NOTIFY operationChanged)
    Q_PROPERTY(QString operationTitle READ operationTitle NOTIFY operationChanged)
    Q_PROPERTY(QString operationLog READ operationLog NOTIFY operationChanged)
    Q_PROPERTY(QString notification READ notification NOTIFY notificationChanged)
    Q_PROPERTY(bool notificationError READ notificationError NOTIFY notificationChanged)
    Q_PROPERTY(bool sampling READ sampling NOTIFY samplingChanged)

public:
    explicit Backend(QObject *parent = nullptr, const QString &applicationMode = "control");
    ~Backend() override;
    QString applicationMode() const { return m_applicationMode; }
    QVariantMap designSystem() const;
    QString page() const { return m_page; }
    QString theme() const { return m_theme; }
    QString effects() const { return m_effects; }
    QString accent() const { return m_accent; }
    QString wallpaper() const { return m_wallpaper; }
    QVariantMap colors() const;
    QVariantMap systemInfo() const { return m_system; }
    QVariantMap power() const { return m_power; }
    QVariantMap monitor() const { return m_monitor; }
    QVariantMap controls() const { return m_controls; }
    QVariantMap storage() const { return m_storage; }
    QVariantMap updates() const { return m_updates; }
    QVariantMap security() const { return m_security; }
    QVariantMap maintenance() const { return m_maintenance; }
    QVariantMap hardware() const { return m_hardware; }
    QVariantMap compatibility() const { return m_compatibility; }
    QVariantMap health() const { return m_health; }
    QVariantMap benchmark() const { return m_benchmark; }
    bool benchmarking() const { return m_benchmarkProcess != nullptr; }
    QVariantMap assistant() const { return m_assistant; }
    QString assistantReply() const { return m_assistantReply; }
    bool assistantBusy() const { return m_assistantProcess != nullptr; }
    bool glassEnabled() const;
    void setCompositorBlurAvailable(bool available);
    QVariantMap actions() const { return m_actions; }
    bool busy() const { return m_operation != nullptr; }
    bool cancellable() const { return m_cancellable && busy(); }
    QString operationTitle() const { return m_operationTitle; }
    QString operationLog() const { return m_operationLog; }
    QString notification() const { return m_notification; }
    bool notificationError() const { return m_notificationError; }
    bool sampling() const { return m_monitorTimer.isActive(); }

    Q_INVOKABLE void setPage(const QString &page);
    Q_INVOKABLE void setWindowActive(bool active);
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void openControl(const QString &page);
    Q_INVOKABLE void setAutomation(const QString &mode);
    Q_INVOKABLE void openAction(const QString &action);
    Q_INVOKABLE void setProfile(const QString &profile);
    Q_INVOKABLE void setTheme(const QString &scheme);
    Q_INVOKABLE void setEffects(const QString &effects);
    Q_INVOKABLE void setAccent(const QString &accent);
    Q_INVOKABLE void setWallpaper(const QUrl &wallpaper);
    Q_INVOKABLE void setWifi(bool enabled);
    Q_INVOKABLE void setBluetooth(bool enabled);
    Q_INVOKABLE void setVolume(int percent);
    Q_INVOKABLE void toggleMute();
    Q_INVOKABLE void setBrightness(int percent);
    Q_INVOKABLE void sessionAction(const QString &action);
    Q_INVOKABLE void systemAction(const QString &action);
    Q_INVOKABLE void removeSnapshot(const QString &identifier);
    Q_INVOKABLE void migrateDesktop();
    Q_INVOKABLE void compatibilityAction(const QString &action);
    Q_INVOKABLE void startBackup(const QUrl &source, const QUrl &destination);
    Q_INVOKABLE void cancelOperation();
    Q_INVOKABLE void exportDiagnostics();
    Q_INVOKABLE void startBenchmark(int seconds);
    Q_INVOKABLE void cancelBenchmark();
    Q_INVOKABLE void askAssistant(const QString &model, const QString &prompt, bool consent);
    Q_INVOKABLE void cancelAssistant();
    Q_INVOKABLE void clearNotification();

signals:
    void pageChanged();
    void themeChanged();
    void powerChanged();
    void monitorChanged();
    void controlsChanged();
    void storageChanged();
    void updatesChanged();
    void securityChanged();
    void maintenanceChanged();
    void compatibilityChanged();
    void hardwareChanged();
    void healthChanged();
    void assistantChanged();
    void actionsChanged();
    void operationChanged();
    void notificationChanged();
    void samplingChanged();

private slots:
    void networkPropertiesChanged(const QString &interface, const QVariantMap &changed, const QStringList &invalidated);
    void bluetoothPropertiesChanged(const QString &interface, const QVariantMap &changed, const QStringList &invalidated);

private:
    friend class BackendPolicyTestAccess;
    using Completion = std::function<void(bool, const QByteArray &, const QString &)>;
    QProcess *runRead(const QString &key, const QString &program, const QStringList &args, Completion done, int timeoutMilliseconds = 10000);
    void runOperation(const QString &title, const QString &program, const QStringList &args, bool cancellable = false);
    void notify(const QString &text, bool error = false);
    void updateTimers();
    void readPower();
    void readMonitor();
    void readControls();
    void readStorage();
    void readUpdates();
    void readMaintenance();
    void readCompatibility();
    void readHardware();
    void readHealth();
    void readAssistant();
    void readBluetooth();
    void readAppearance();
    void readAppearancePolicy();
    void readSecurity();
    void applyAppearance(const QString &argument);
    void initializeSystem();
    void readBrightness();
    void readVolume();

    QString m_applicationMode;
    QString m_page = QStringLiteral("overview");
    QString m_theme = QStringLiteral("light");
    QString m_effects = QStringLiteral("auto");
    QString m_accent = QStringLiteral("scheme");
    QString m_wallpaper;
    QString m_customAccent;
    bool m_windowActive = false;
    bool m_compositorBlurAvailable = false;
    bool m_effectiveBlurAllowed = false;
    bool m_appearanceReadPending = false;
    bool m_stopping = false;
    QString m_appearanceStatusProgram = QStringLiteral("/usr/bin/aether-appearance");
    QString m_assistantProgram = QStringLiteral("/usr/bin/aether-assistant");
    QString m_rendererParentWatch;
    QPointer<QProcess> m_appearanceReadProcess;
    QString m_bluetoothAdapter;
    QVariantMap m_system, m_power, m_monitor, m_controls, m_storage, m_updates, m_security, m_actions;
    QVariantMap m_maintenance, m_compatibility, m_hardware, m_health, m_benchmark;
    QVariantMap m_assistant;
    QString m_assistantReply;
    QPointer<QProcess> m_assistantProcess;
    bool m_assistantCancelled = false;
    QPointer<QProcess> m_benchmarkProcess;
    bool m_benchmarkCancelled = false;
    QTimer m_monitorTimer, m_powerTimer;
    QFileSystemWatcher m_settingsWatch;
    QSet<QString> m_reads;
    std::optional<aether::CpuCounters> m_lastCpu;
    std::map<unsigned long, aether::Process> m_lastProcesses;
    QVariantList m_cpuHistory, m_ramHistory;
    QProcess *m_operation = nullptr;
    bool m_cancellable = false;
    QString m_operationTitle, m_operationLog, m_notification;
    bool m_notificationError = false;
};
