// SPDX-License-Identifier: GPL-3.0-or-later
#include "Backend.h"
#include "Symbols.h"
#include "FileManager.h"
#include "Previews.h"
#include <QImageReader>
#include <QCommandLineParser>
#include <QDBusConnection>
#include <QDBusMessage>
#include <QDir>
#include <QApplication>
#include <QIcon>
#include <QImage>
#include <QPainterPath>
#include <QPainter>
#include <QScreen>
#include <algorithm>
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

// A static rounded raster for native hero artwork. It is generated only for a
// requested size, with no live shader, blur pass or animation at idle.
class ArtworkProvider final : public QQuickImageProvider {
public:
    ArtworkProvider():QQuickImageProvider(QQuickImageProvider::Image){}
    QImage requestImage(const QString &id,QSize *size,const QSize &requestedSize) override {
        if(id.section('/',0,0)!="prism")return {};
        if(m_prism.isNull())m_prism=QImage(":/data/prism.svg");
        if(m_prism.isNull())return {};
        const QSize target(std::clamp(requestedSize.width(),8,3200),std::clamp(requestedSize.height(),8,1800));
        QImage result(target,QImage::Format_ARGB32_Premultiplied);result.fill(Qt::transparent);
        QPainter painter(&result);painter.setRenderHint(QPainter::Antialiasing);painter.setRenderHint(QPainter::SmoothPixmapTransform);
        const int radius=std::clamp(id.section('/',1,1).toInt(),0,120);
        QPainterPath outline;outline.addRoundedRect(QRectF(0,0,target.width(),target.height()),radius,radius);painter.setClipPath(outline);
        const qreal factor=std::max(qreal(target.width())/m_prism.width(),qreal(target.height())/m_prism.height());
        const QSizeF crop(target.width()/factor,target.height()/factor);
        painter.drawImage(QRectF(0,0,target.width(),target.height()),m_prism,QRectF((m_prism.width()-crop.width())/2,(m_prism.height()-crop.height())/2,crop.width(),crop.height()));
        if(size)*size=result.size();
        return result;
    }
private:
    QImage m_prism;
};

class Instance final : public QObject {
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.aetheros.Control")
public:
    Backend *backend = nullptr;
    QQuickWindow *window = nullptr;
    FileManager *files = nullptr;
    void present() {
        if(!window)return;
        // Opening a download location should bring the existing window forward,
        // preserving its maximized/fullscreen state instead of restoring it.
        auto state=window->windowStates();state.setFlag(Qt::WindowMinimized,false);
        window->setWindowStates(state);window->show();window->raise();window->requestActivate();
    }
public slots:
    void OpenLocations(const QStringList &uris) {
        if(files) files->openLocations(uris);
        present();
    }
    void Show(const QString &page) {
        if (files && !page.isEmpty()) files->navigate(page);
        else if (backend) backend->setPage(page);
        present();
    }
};

// Freedesktop integration used by browsers and download notifications. The
// same Aether instance handles folders, selections and properties without
// falling back to another file manager.
class FileManagerService final : public QObject {
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.freedesktop.FileManager1")
public:
    Instance *instance=nullptr;
public slots:
    void ShowFolders(const QStringList &uris,const QString &startupId) {
        Q_UNUSED(startupId)
        if(instance)instance->OpenLocations(uris);
    }
    void ShowItems(const QStringList &uris,const QString &startupId) {
        Q_UNUSED(startupId)
        if(!instance||!instance->files||uris.isEmpty())return;
        instance->files->revealItems(uris);
        instance->Show(QString());
    }
    void ShowItemProperties(const QStringList &uris,const QString &startupId) {
        Q_UNUSED(startupId)
        if(!instance||!instance->files||uris.isEmpty())return;
        instance->Show(QString());
        instance->files->showPropertiesFor(uris);
    }
};

int main(int argc, char **argv) {
    QQuickWindow::setDefaultAlphaBuffer(true);
    QImageReader::setAllocationLimit(72);
    QApplication app(argc, argv);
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
    arguments.addOption({"app", "Applicazione nativa: control, files, welcome", "application", "control"});
    arguments.addOption({"folder", "Cartella iniziale per Aether File", "directory", QDir::homePath()});
    arguments.addOption({"page", "Apri una sezione", "page", "overview"});
    arguments.addOption({"window-size", "Dimensioni iniziali (es. 1200x800)", "dimensions"});
    arguments.addOption({"smoke-test", "Carica tutte le sezioni, poi esci"});
    arguments.addOption({"screenshot", "Salva una schermata del rendering corrente, poi esci", "path"});
    arguments.addPositionalArgument("directory", "Cartelle o URI da aprire in Aether File", "[directory…]");
    arguments.process(app);

    const auto applicationMode=arguments.value("app");
    const auto requestedFolders=arguments.positionalArguments().isEmpty()?QStringList{arguments.value("folder")}:arguments.positionalArguments().mid(0,32);
    const bool explicitFolder=arguments.isSet("folder")||!arguments.positionalArguments().isEmpty();
    if(!QStringList{"control","files","welcome"}.contains(applicationMode))return 4;
    const QString desktopId=applicationMode=="files"?"org.aetheros.Files":applicationMode=="welcome"?"org.aetheros.Welcome":"org.aetheros.Control";
    QCoreApplication::setApplicationName("aether-"+applicationMode);
    QGuiApplication::setDesktopFileName(desktopId);
    QGuiApplication::setApplicationDisplayName(applicationMode=="files"?"Aether File":applicationMode=="welcome"?"Benvenuto in Aether":"Aether Control");
    const bool testing=arguments.isSet("smoke-test")||arguments.isSet("screenshot");
    auto bus=QDBusConnection::sessionBus();
    if(!testing&&bus.isConnected()&&!bus.registerService(desktopId)) {
        auto message=QDBusMessage::createMethodCall(desktopId,"/Control","org.aetheros.Control",applicationMode=="files"?"OpenLocations":"Show");
        if(applicationMode=="files")message<<QVariant::fromValue(explicitFolder?requestedFolders:QStringList());
        else message<<arguments.value("page");
        const auto reply=bus.call(message,QDBus::Block,3000);
        if(reply.type()!=QDBusMessage::ErrorMessage)return 0;
        qWarning("The existing Aether instance could not accept this request.");
        return 5;
    }
    Backend backend(nullptr,applicationMode);
    backend.setPage(arguments.value("page"));
    // QML Text inside native Controls, menus and KIO dialogs also inherits the
    // VDS family. Setting only ApplicationWindow.font leaves those controls on
    // the platform fallback and mixes typography in the same window.
    auto interfaceFont=app.font();
    interfaceFont.setFamily(backend.designSystem().value("typography").toMap().value("family","Inter").toString());
    app.setFont(interfaceFont);
    std::unique_ptr<FileManager> files;
    if(applicationMode=="files") {
        files=std::make_unique<FileManager>();
        files->openLocations(requestedFolders);
        if(files->folder().isEmpty())files->navigate(QDir::homePath());
    }
    QQmlApplicationEngine engine;
    engine.rootContext()->setContextProperty("backend", &backend);
    if(files)engine.rootContext()->setContextProperty("files",files.get());
    engine.addImageProvider("icons", new IconProvider);
    engine.addImageProvider("symbols", new SymbolProvider);
    engine.addImageProvider("previews", new PreviewProvider);
    engine.addImageProvider("artwork", new ArtworkProvider);
    bool qmlWarning = false;
    QObject::connect(&engine, &QQmlApplicationEngine::warnings, &app, [&qmlWarning](const QList<QQmlError> &) {
        qmlWarning = true;
    });
    engine.load(QUrl(applicationMode=="files"?"qrc:/qml/FilesWindow.qml":applicationMode=="welcome"?"qrc:/qml/WelcomeWindow.qml":"qrc:/qml/Main.qml"));
    if (engine.rootObjects().isEmpty()) return 1;
    auto window = qobject_cast<QQuickWindow *>(engine.rootObjects().first());
    if (!window) return 1;
    if(files)files->setWindow(window);
    if(!arguments.isSet("window-size")&&window->screen()) {
        const auto available=window->screen()->availableGeometry();
        window->resize(std::max(window->minimumWidth(),std::min(window->width(),available.width()-40)),
                       std::max(window->minimumHeight(),std::min(window->height(),available.height()-50)));
        window->setPosition(available.x()+(available.width()-window->width())/2,available.y()+(available.height()-window->height())/2);
    }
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
    instance.files=files.get();
    FileManagerService fileService;fileService.instance=&instance;
    if (!testing) {
        bus.registerObject("/Control", &instance, QDBusConnection::ExportAllSlots);
        if(files&&bus.registerService("org.freedesktop.FileManager1"))
            bus.registerObject("/org/freedesktop/FileManager1",&fileService,QDBusConnection::ExportAllSlots);
    }

#ifdef AETHER_HAVE_WINDOWEFFECTS
    auto updateBlur = [&backend, window] {
        backend.setCompositorBlurAvailable(KWindowEffects::isEffectAvailable(KWindowEffects::BlurBehind));
        QPainterPath outline;
        const auto radius = window->visibility() == QWindow::Maximized ? 0 : 22;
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

    if (arguments.isSet("smoke-test") && applicationMode=="control") {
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
    if(arguments.isSet("smoke-test")&&applicationMode!="control") {
        if(applicationMode=="welcome") {
            QTimer::singleShot(400,window,[window]{window->setProperty("step",1);});
            QTimer::singleShot(1200,window,[window]{window->setProperty("step",2);});
        } else {
            QTimer::singleShot(500,&app,[&files]{
                files->setViewMode("list");
                for(int row=0;row<files->count();++row)if(!files->data(files->index(row),FileManager::DirectoryRole).toBool()){files->select(row);break;}
            });
            QTimer::singleShot(850,window,[window]{if(auto popup=window->findChild<QObject*>("quickPreview"))QMetaObject::invokeMethod(popup,"open");});
            QTimer::singleShot(1700,window,[window]{if(auto popup=window->findChild<QObject*>("quickPreview"))QMetaObject::invokeMethod(popup,"close");});
            QTimer::singleShot(1200,&app,[&files]{files->setViewMode("grid");});
        }
        QTimer::singleShot(2200,&app,[&app,&qmlWarning]{app.exit(qmlWarning?2:0);});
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
