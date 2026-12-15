// SPDX-License-Identifier: GPL-3.0-or-later
// Regression test: stretched KSVG frame edges must not contain transparent seams.
#include <QGuiApplication>
#include <QImage>
#include <QDebug>
#include <KSvg/FrameSvg>
#include <cmath>

int main(int argc, char **argv)
{
    QGuiApplication application(argc, argv);
    if (argc < 2) {
        qCritical() << "Usage: frame-render /absolute/path/to/frame.svg [...]";
        return 2;
    }
    int cases = 0;
    for (int argument = 1; argument < argc; ++argument) {
        for (const QString &prefix : {QString(), QStringLiteral("floating"), QStringLiteral("north"), QStringLiteral("south"), QStringLiteral("east"), QStringLiteral("west")}) {
            for (const qreal ratio : {1.0, 1.05, 1.25, 2.0}) {
                for (const QSizeF size : {QSizeF(500, 84), QSizeF(1440, 84)}) {
                    KSvg::FrameSvg frame;
                    frame.setImagePath(QString::fromLocal8Bit(argv[argument]));
                    frame.setElementPrefix(prefix);
                    frame.setDevicePixelRatio(ratio);
                    frame.resizeFrame(size);
                    const QImage image = frame.framePixmap().toImage();
                    if (image.isNull()) {
                        qCritical() << "Empty frame" << argv[argument];
                        return 1;
                    }
                    const int innerStart = std::ceil(18 * ratio);
                    const int inset = std::ceil(3 * ratio);
                    auto opaqueEnough = [&](int x, int y) {
                        if (qAlpha(image.pixel(x, y)) < 120) {
                            qCritical() << "Transparent seam" << argv[argument] << prefix
                                        << "DPR" << ratio << "size" << size << "pixel" << x << y;
                            return false;
                        }
                        return true;
                    };
                    for (int x = innerStart; x < std::floor((size.width() - 18) * ratio); ++x) {
                        if (!opaqueEnough(x, inset) || !opaqueEnough(x, image.height() - inset - 1)) return 1;
                    }
                    for (int y = innerStart; y < std::floor((size.height() - 18) * ratio); ++y) {
                        if (!opaqueEnough(inset, y) || !opaqueEnough(image.width() - inset - 1, y)) return 1;
                    }
                    ++cases;
                }
            }
        }
    }
    qInfo() << "PASS:" << cases << "real KSVG frame renders without transparent edge seams";
    return 0;
}
