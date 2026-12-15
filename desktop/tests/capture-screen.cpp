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
    if (argc == 3 && QString::fromLocal8Bit(argv[1]) == QStringLiteral("--verify-traffic-lights")) {
        const QImage image(QString::fromLocal8Bit(argv[2]));
        if (image.isNull()) return 2;
        int red = 0, amber = 0, green = 0;
        // The isolated fixture has a black desktop, a white native client and
        // only Aurorae's real buttons in these three colours. Plugin metadata
        // alone cannot establish that its QSG renderer actually drew the SVGs.
        for (int y = 0; y < image.height(); ++y) {
            for (int x = 0; x < image.width(); ++x) {
                const QColor c = image.pixelColor(x, y);
                if (c.red() > 160 && c.red() > c.green() + 55 && c.red() > c.blue() + 40) ++red;
                if (c.red() > 170 && c.green() > 140 && c.red() > c.blue() + 70 && c.green() > c.blue() + 45) ++amber;
                if (c.green() > 135 && c.green() > c.red() + 40 && c.green() > c.blue() + 25) ++green;
            }
        }
        std::printf("Rendered traffic-light pixels: red=%d amber=%d green=%d\n", red, amber, green);
        return red >= 30 && amber >= 30 && green >= 30 ? 0 : 1;
    }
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
