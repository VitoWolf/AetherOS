// SPDX-License-Identifier: GPL-3.0-or-later
// Exercise the real Icon.qml, provider and Qt Quick Layouts at the process DPI.
// Device-pixel image dimensions must never feed back into logical layout size.
#include "Symbols.h"
#include <QGuiApplication>
#include <QQmlComponent>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickItem>
#include <QQuickWindow>
#include <QScreen>
#include <QTimer>
#include <QVariantMap>
#include <cmath>
#include <memory>

int main(int argc, char **argv) {
    QGuiApplication app(argc, argv);
    QQuickWindow::setGraphicsApi(QSGRendererInterface::Software);
    QQmlEngine engine;
    engine.addImageProvider("symbols", new SymbolProvider);
    engine.rootContext()->setContextProperty("backend", QVariantMap{
        {"colors", QVariantMap{{"secondary", "#a8adbf"}}}, {"theme", "dark"}});
    QQmlComponent component(&engine);
    component.setData(R"qml(
        import QtQuick
        import QtQuick.Window
        import QtQuick.Layouts
        import "."
        Window {
            width: 320; height: 140; visible: true
            RowLayout {
                width: 300; height: 30
                Icon { objectName: "defaultIcon"; name: "battery" }
                Text { text: "Alimentazione"; Layout.fillWidth: true }
            }
            RowLayout {
                y: 40; width: 300; height: 30
                Icon { objectName: "metricIcon"; name: "preferences-system-power-management"; Layout.preferredWidth: 16; Layout.preferredHeight: 16 }
                Text { text: "Assorbimento"; Layout.fillWidth: true }
            }
            RowLayout {
                y: 80; width: 300; height: 30
                Icon { objectName: "legacySizedIcon"; name: "media-flash-sd-mmc"; width: 16; height: 16 }
                Text { text: "Memoria in uso"; Layout.fillWidth: true }
            }
        }
    )qml", QUrl::fromLocalFile(QStringLiteral(AETHER_QML_DIR "/layout-regression.qml")));
    if (component.isError()) { qCritical().noquote() << component.errorString(); return 1; }
    std::unique_ptr<QObject> window(component.create());
    if (!window) { qCritical().noquote() << component.errorString(); return 1; }
    bool passed = true;
    const auto check = [&]() {
        for (const auto &name : {"defaultIcon", "metricIcon", "legacySizedIcon"}) {
            auto *item = window->findChild<QQuickItem *>(QString::fromLatin1(name));
            if (!item) { passed = false; continue; }
            const qreal expected = qstrcmp(name, "metricIcon") == 0 ? 16 : 22;
            const bool valid = std::abs(item->width() - expected) < .01 && std::abs(item->height() - expected) < .01;
            passed = passed && valid;
            qInfo("DPR %.2f %s logical %.2fx%.2f implicit %.2fx%.2f: %s",
                  app.primaryScreen()->devicePixelRatio(), name, item->width(), item->height(),
                  item->implicitWidth(), item->implicitHeight(), valid ? "PASS" : "FAIL");
        }
    };
    QTimer::singleShot(250, &app, check);
    QTimer::singleShot(500, &app, [&]() { check(); app.exit(passed ? 0 : 1); });
    return app.exec();
}
