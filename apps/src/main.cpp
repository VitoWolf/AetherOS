// SPDX-License-Identifier: GPL-3.0-or-later
#include "Backend.h"
#include "Symbols.h"
#include <QCommandLineParser>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDir>
#include <QGuiApplication>
#include <QIcon>
#include <QImage>
#include <QPainterPath>
#include <QRegion>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickImageProvider>
#include <QQuickStyle>
#include <QQuickWindow>
#include <QTimer>
#include <memory>
#ifdef AETHER_HAVE_WINDOWEFFECTS
#include <KWindowEffects>
#endif

class IconProvider final : public QQuickImageProvider {
public:
    IconProvider() : QQuickImageProvider(QQuickImageProvider::Pixmap) {}
    QPixmap requestPixmap(const QString &name, QSize *size, const QSize &requestedSize) override {
        const auto scheme = name.section('/', 0, 0);
        const auto iconName = name.contains('/') ? name.section('/', 1) : name;
        const auto iconTheme = scheme == "light" ? QString("breeze") : QString("breeze-dark");
        if (QIcon::themeName() != iconTheme) QIcon::setThemeName(iconTheme);
        const auto dimensions = requestedSize.isValid() ? requestedSize : QSize(64, 64);
        QPixmap result = QIcon::fromTheme(iconName).pixmap(dimensions);
        if (result.isNull()) {
            result = QPixmap(dimensions);
            result.fill(Qt::transparent);
        }
        if (size) *size = result.size();
        return result;
    }
};

class Instance final : public QObject {
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.aetheros.Control")
public:
    Backend *backend = nullptr;
    QQuickWindow *window = nullptr;
public slots:
    void Show(const QString &page) {
        if (backend) backend->setPage(page);
        if (window) { window->showNormal(); window->raise(); window->requestActivate(); }
    }
};

int main(int argc, char **argv) {
    QQuickWindow::setDefaultAlphaBuffer(true);
    QGuiApplication app(argc, argv);
    QCoreApplication::setApplicationName("aether-control");
    QCoreApplication::setApplicationVersion(AETHER_CONTROL_VERSION);
    QCoreApplication::setOrganizationName("AetherOS");
    QGuiApplication::setDesktopFileName("org.aetheros.Control");
    QGuiApplication::setApplicationDisplayName("Aether Control");
    auto iconPaths = QIcon::themeSearchPaths();
    for (const auto &path : {QDir::homePath() + "/.local/share/icons", QString("/usr/local/share/icons"), QString("/usr/share/icons")})
        if (!iconPaths.contains(path)) iconPaths.append(path);
    QIcon::setThemeSearchPaths(iconPaths);
    QIcon::setFallbackThemeName("breeze-dark");
    if (QIcon::themeName().isEmpty() || QIcon::themeName() == "hicolor") QIcon::setThemeName("breeze-dark");
    QQuickStyle::setStyle("Basic");

    QCommandLineParser arguments;
    arguments.setApplicationDescription("Centro di controllo nativo di Aether OS");
    arguments.addHelpOption();
    arguments.addVersionOption();
    arguments.addOption({"page", "Apri una sezione", "page", "overview"});
    arguments.addOption({"window-size", "Dimensioni iniziali (es. 1200x800)", "dimensions"});
    arguments.addOption({"smoke-test", "Carica tutte le sezioni, poi esci"});
    arguments.addOption({"screenshot", "Salva una schermata del rendering corrente, poi esci", "path"});
    arguments.process(app);

    const bool testing = arguments.isSet("smoke-test") || arguments.isSet("screenshot");
    auto bus = QDBusConnection::sessionBus();
    if (!testing && bus.isConnected() && !bus.registerService("org.aetheros.Control")) {
        auto message = QDBusMessage::createMethodCall("org.aetheros.Control", "/Control", "org.aetheros.Control", "Show");
        message << arguments.value("page");
        const auto reply = bus.call(message, QDBus::Block, 3000);
        if (reply.type() != QDBusMessage::ErrorMessage) return 0;
    }

    Backend backend;
    backend.setPage(arguments.value("page"));
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("backend", &backend);
    engine.addImageProvider("icons", new IconProvider);
    engine.addImageProvider("symbols", new SymbolProvider);
    bool qmlWarning = false;
    QObject::connect(&engine, &QQmlApplicationEngine::warnings, &app, [&qmlWarning](const QList<QQmlError> &) {
        qmlWarning = true;
    });
    engine.load(QUrl("qrc:/qml/Main.qml"));
    if (engine.rootObjects().isEmpty()) return 1;
    auto window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    if (!window) return 1;
    if (arguments.isSet("window-size")) {
        const auto dimensions = arguments.value("window-size").split('x');
        if (dimensions.size() != 2) return 4;
        bool widthOk = false, heightOk = false;
        const auto width = dimensions[0].toInt(&widthOk), height = dimensions[1].toInt(&heightOk);
        if (!widthOk || !heightOk || width < window->minimumWidth() || height < window->minimumHeight() || width > 7680 || height > 4320) return 4;
        window->resize(width, height);
    }

    Instance instance;
    instance.backend = &backend;
    instance.window = window;
    if (!testing) bus.registerObject("/Control", &instance, QDBusConnection::ExportAllSlots);

#ifdef AETHER_HAVE_WINDOWEFFECTS
    auto updateBlur = [&backend, window] {
        backend.setCompositorBlurAvailable(KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind));
        QPainterPath outline;
        const auto radius = window->visibility() == QWindow::Maximized ? 0 : 26;
        outline.addRoundedRect(QRectF(0, 0, window->width(), window->height()), radius, radius);
        KWindowEffects::enableBlurBehind(window, backend.glassEnabled(), QRegion(outline.toFillPolygon().toPolygon()));
    };
    QObject::connect(&backend, &Backend::themeChanged, window, updateBlur);
    QObject::connect(&backend, &Backend::powerChanged, window, updateBlur);
    QObject::connect(window, &QWindow::widthChanged, window, updateBlur);
    QObject::connect(window, &QWindow::heightChanged, window, updateBlur);
    QObject::connect(window, &QWindow::visibilityChanged, window, updateBlur);
    QTimer::singleShot(200, window, updateBlur);
#endif

    if (arguments.isSet("smoke-test")) {
        auto icons = static_cast<IconProvider *>(engine.imageProvider("icons"));
        QSize iconSize;
        const auto darkIcon = icons->requestPixmap("dark/view-refresh", &iconSize, QSize(22, 22)).toImage();
        const auto lightIcon = icons->requestPixmap("light/view-refresh", &iconSize, QSize(22, 22)).toImage();
        const bool contrastOk = !darkIcon.isNull() && !lightIcon.isNull() && darkIcon != lightIcon;
        qInfo("Smoke: theme icon contrast %s", contrastOk ? "PASS" : "FAIL");
        if (!contrastOk) qmlWarning = true;
        const QStringList pages = {"overview", "control", "power", "monitor", "storage", "updates", "apps", "appearance", "security", "about", "recovery", "gaming"};
        for (int i = 0; i < pages.size(); ++i)
            QTimer::singleShot(400 * i, &backend, [&backend, pages, i] { qInfo("Smoke: %s", qPrintable(pages.at(i))); backend.setPage(pages.at(i)); });
        QTimer::singleShot(6000, &app, [&app, &qmlWarning] { app.exit(qmlWarning ? 2 : 0); });
    }
    if (arguments.isSet("screenshot")) {
        const auto path = arguments.value("screenshot");
        QTimer::singleShot(2000, window, [window, path, &app] {
            const QImage image = window->grabWindow();
            app.exit(!image.isNull() && image.save(path) ? 0 : 3);
        });
    }
    return app.exec();
}

#include "main.moc"
