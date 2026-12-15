// SPDX-License-Identifier: GPL-3.0-or-later
// A harmless native client used only for testing actual KWin window decoration.
#include <QApplication>
#include <QWidget>
#include <QVBoxLayout>
#include <QLabel>
#include <QLineEdit>
#include <QPushButton>
#include <QTimer>
int main(int argc, char **argv)
{
    QApplication application(argc, argv);
    const QStringList args = application.arguments();
    const int appIndex = args.indexOf(QStringLiteral("--app-id"));
    if (appIndex >= 0 && appIndex + 1 < args.size()) {
        application.setApplicationName(args.at(appIndex + 1));
        application.setDesktopFileName(args.at(appIndex + 1));
    }
    QWidget window;
    const int titleIndex = args.indexOf(QStringLiteral("--title"));
    window.setWindowTitle(titleIndex >= 0 && titleIndex + 1 < args.size() ? args.at(titleIndex + 1) : QStringLiteral("Finestra nativa · collaudo Aether"));
    window.resize(600, 350);
    window.move(420, 260);
    QVBoxLayout layout(&window);
    layout.setContentsMargins(30, 30, 30, 30);
    auto *title = new QLabel(QStringLiteral("Una finestra, un solo linguaggio."));
    QFont font = title->font(); font.setPointSize(20); title->setFont(font);
    layout.addWidget(title);
    auto *description = new QLabel(QStringLiteral("Questo client Qt verifica la decorazione KWin realmente caricata.\nÈ un componente di collaudo, non un’applicazione distribuita."));
    description->setWordWrap(true); layout.addWidget(description);
    auto *field = new QLineEdit; field->setPlaceholderText(QStringLiteral("Controllo nativo")); layout.addWidget(field);
    layout.addStretch();
    auto *close = new QPushButton(QStringLiteral("Chiudi"));
    QObject::connect(close, &QPushButton::clicked, &window, &QWidget::close);
    layout.addWidget(close);
    window.show();
    const int durationIndex = args.indexOf(QStringLiteral("--duration"));
    const int duration = durationIndex >= 0 && durationIndex + 1 < args.size() ? args.at(durationIndex + 1).toInt() : 45000;
    QTimer::singleShot(qBound(1000, duration, 300000), &application, &QApplication::quit);
    return application.exec();
}
