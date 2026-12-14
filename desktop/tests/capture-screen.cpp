// SPDX-License-Identifier: GPL-3.0-or-later
// A test utility for a nested X11 session; it is not installed into the image.
#include <QGuiApplication>
#include <QScreen>
#include <QPixmap>
#include <QImageReader>
#include <cstdio>

int main(int argc, char **argv)
{
    QGuiApplication app(argc, argv);
    if (argc == 5 && QString::fromLocal8Bit(argv[1]) == QStringLiteral("--render-svg")) {
        QImageReader reader(QString::fromLocal8Bit(argv[2]));
        const int edge = QString::fromLocal8Bit(argv[3]).toInt();
        if (edge < 1 || edge > 8192) return 2;
        reader.setScaledSize(QSize(edge, edge));
        const QImage image = reader.read();
        return image.isNull() || !image.save(QString::fromLocal8Bit(argv[4])) ? 1 : 0;
    }
    if (argc != 2 || !app.primaryScreen()) return 2;
    if (!app.primaryScreen()->grabWindow(0).save(QString::fromLocal8Bit(argv[1]))) {
        std::fputs("Could not capture the nested screen\n", stderr);
        return 1;
    }
    return 0;
}
