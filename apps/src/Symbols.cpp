// SPDX-License-Identifier: GPL-3.0-or-later
#include "Symbols.h"
#include <QColor>
#include <QImage>
#include <QPainter>
#include <QPainterPath>
#include <QRegularExpression>
#include <algorithm>

QImage SymbolProvider::requestImage(const QString &id, QSize *size, const QSize &requestedSize) {
    const auto code = id.section('/', 0, 0);
    QColor color("#" + code);
    if (!QRegularExpression("^[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?$").match(code).hasMatch() || !color.isValid()) color = QColor("#a8adbf");
    const auto name = id.section('/', 1);
    const QSize dimensions(std::clamp(requestedSize.width() > 0 ? requestedSize.width() : 24, 8, 256),
                           std::clamp(requestedSize.height() > 0 ? requestedSize.height() : 24, 8, 256));
    QImage result(dimensions, QImage::Format_ARGB32_Premultiplied);
    result.fill(Qt::transparent);
    QPainter p(&result);
    p.setRenderHint(QPainter::Antialiasing);
    p.scale(dimensions.width() / 24.0, dimensions.height() / 24.0);
    p.setPen(QPen(color, 1.65, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin));
    p.setBrush(Qt::NoBrush);
    const auto line = [&p](qreal x1, qreal y1, qreal x2, qreal y2) { p.drawLine(QPointF(x1, y1), QPointF(x2, y2)); };
    const auto dot = [&p, &color](qreal x, qreal y, qreal r = .85) { p.setPen(Qt::NoPen); p.setBrush(color); p.drawEllipse(QPointF(x, y), r, r); p.setBrush(Qt::NoBrush); p.setPen(QPen(color, 1.65, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin)); };
    const auto path = [&p](std::initializer_list<QPointF> points) { QPainterPath q; bool first = true; for (const auto &point : points) { if (first) q.moveTo(point); else q.lineTo(point); first = false; } p.drawPath(q); };
    if (name == "view-grid" || name == "applications-all" || name == "system-software-install") {
        for (int x : {4, 14}) for (int y : {4, 14}) p.drawRoundedRect(QRectF(x, y, 6, 6), 1.6, 1.6);
    } else if (name == "preferences-system") {
        line(5, 3, 5, 7); line(5, 13, 5, 21); line(12, 3, 12, 13); line(12, 19, 12, 21); line(19, 3, 19, 6); line(19, 12, 19, 21);
        p.drawEllipse(QPointF(5, 10), 2.7, 2.7); p.drawEllipse(QPointF(12, 16), 2.7, 2.7); p.drawEllipse(QPointF(19, 9), 2.7, 2.7);
    } else if (name == "battery" || name == "preferences-system-power-management") {
        p.drawRoundedRect(QRectF(2.5, 6.5, 17, 11), 2.2, 2.2); line(22, 10, 22, 14);
        path({{11.3, 8.5}, {8.5, 12}, {12.5, 12}, {10.5, 15.5}});
    } else if (name == "utilities-system-monitor") {
        p.drawRoundedRect(QRectF(3, 3, 18, 18), 4, 4); path({{5.5, 13}, {9, 13}, {11, 7}, {14, 17}, {16, 11}, {19, 11}});
    } else if (name == "drive-harddisk" || name == "media-flash-sd-mmc") {
        p.drawRoundedRect(QRectF(4, 3, 16, 18), 3, 3); line(4, 15, 20, 15); dot(8, 18); line(12, 18, 16.5, 18); p.drawEllipse(QPointF(12, 9), 2.4, 2.4);
    } else if (name == "system-software-update" || name == "view-refresh") {
        p.drawArc(QRectF(4, 4, 16, 16), 28 * 16, 144 * 16); p.drawArc(QRectF(4, 4, 16, 16), 208 * 16, 144 * 16);
        path({{16, 5}, {20, 5}, {20, 1.5}}); path({{8, 19}, {4, 19}, {4, 22}});
    } else if (name == "preferences-desktop-theme") {
        QPainterPath q; q.moveTo(20, 14); q.cubicTo(23, 8, 17, 2.3, 11, 3); q.cubicTo(4, 3, 1, 10, 4, 16); q.cubicTo(6, 21, 14, 23, 14, 19); q.cubicTo(14, 16, 18, 18, 20, 14); p.drawPath(q);
        dot(7, 9); dot(11, 6.5); dot(16, 7.5); dot(18, 11.5);
    } else if (name == "security-high" || name == "security-medium") {
        QPainterPath q; q.moveTo(12, 2.5); q.lineTo(20, 6); q.lineTo(19, 13); q.quadTo(18, 18, 12, 21.5); q.quadTo(6, 18, 5, 13); q.lineTo(4, 6); q.closeSubpath(); p.drawPath(q); path({{8.5, 12}, {11, 14.5}, {16, 9.5}});
    } else if (name == "help-about" || name == "help-contents") {
        p.drawEllipse(QPointF(12, 12), 9, 9); dot(12, 7.5); line(12, 11, 12, 17);
    } else if (name == "input-gaming") {
        QPainterPath q; q.moveTo(7, 6); q.cubicTo(3, 6, 2.5, 12, 2, 17); q.cubicTo(2, 21, 6, 19, 8, 16); q.lineTo(16, 16); q.cubicTo(18, 19, 22, 21, 22, 17); q.cubicTo(21.5, 12, 21, 6, 17, 6); q.closeSubpath(); p.drawPath(q); line(5, 11, 10, 11); line(7.5, 8.5, 7.5, 13.5); dot(16, 10); dot(19, 12.5);
    } else if (name == "document-revert" || name == "recovery") {
        p.drawArc(QRectF(4, 4, 16, 16), 150 * 16, -310 * 16); path({{3, 3}, {3, 8}, {8, 8}}); path({{12, 7}, {12, 12}, {15, 14}});
    } else if (name == "edit-find") {
        p.drawEllipse(QPointF(10.5, 10.5), 6.6, 6.6); line(15.4, 15.4, 21, 21);
    } else if (name == "network-wireless") {
        QPainterPath q; q.moveTo(3, 8); q.quadTo(12, 1, 21, 8); q.moveTo(6, 12); q.quadTo(12, 7, 18, 12); q.moveTo(9, 16); q.quadTo(12, 13.6, 15, 16); p.drawPath(q); dot(12, 20, 1);
    } else if (name == "preferences-system-bluetooth") {
        path({{12, 2}, {18, 7}, {6, 17}, {12, 22}, {12, 2}}); path({{6, 7}, {18, 17}, {12, 22}});
    } else if (name == "audio-volume-high" || name == "audio-volume-muted") {
        path({{3, 9}, {7, 9}, {12, 5}, {12, 19}, {7, 15}, {3, 15}, {3, 9}});
        if (name == "audio-volume-muted") { line(16, 9, 22, 15); line(16, 15, 22, 9); }
        else { p.drawArc(QRectF(9, 6, 12, 12), -55 * 16, 110 * 16); p.drawArc(QRectF(12, 3, 12, 18), -55 * 16, 110 * 16); }
    } else if (name == "brightness-high" || name == "brightness-low") {
        p.drawEllipse(QPointF(12, 12), 4, 4);
        for (int i = 0; i < 8; ++i) { p.save(); p.translate(12, 12); p.rotate(i * 45); line(0, -8, 0, -10); p.restore(); }
    } else if (name == "weather-clear-night" || name == "system-suspend") {
        QPainterPath q; q.moveTo(20, 15); q.cubicTo(13, 19, 6, 12, 10, 4); q.cubicTo(1, 6, 3, 21, 13, 21); q.cubicTo(17, 21, 19, 18, 20, 15); p.drawPath(q);
    } else if (name == "system-lock-screen") {
        p.drawRoundedRect(QRectF(5, 10, 14, 11), 3, 3); p.drawArc(QRectF(8, 2, 8, 14), 0, 180 * 16); dot(12, 15); line(12, 15, 12, 17);
    } else if (name == "system-reboot" || name == "system-shutdown") {
        p.drawArc(QRectF(4, 4, 16, 16), 130 * 16, 280 * 16); line(12, 2, 12, 11);
    } else if (name == "system-file-manager" || name == "folder") {
        QPainterPath q; q.moveTo(3, 8); q.lineTo(3, 5); q.quadTo(3, 3, 5, 3); q.lineTo(9, 3); q.lineTo(12, 6); q.lineTo(19, 6); q.quadTo(21, 6, 21, 8); q.lineTo(21, 18); q.quadTo(21, 20, 19, 20); q.lineTo(5, 20); q.quadTo(3, 20, 3, 18); q.closeSubpath(); p.drawPath(q); line(3, 9, 21, 9);
    } else if (name == "document-save" || name == "download") {
        path({{12, 3}, {12, 15}}); path({{7, 11}, {12, 16}, {17, 11}}); path({{4, 16}, {4, 21}, {20, 21}, {20, 16}});
    } else if (name == "check" || name == "dialog-ok") {
        path({{4, 12}, {9, 17}, {20, 6}});
    } else if (name == "go-previous") {
        path({{15, 5}, {8, 12}, {15, 19}});
    } else if (name == "view-list-details") {
        for (int y : {5, 12, 19}) { dot(4, y, .75); line(8, y, 21, y); }
    } else if (name == "sidebar-show") {
        p.drawRoundedRect(QRectF(3, 4, 18, 16), 3, 3); line(15, 4, 15, 20);
    } else if (name == "view-more") {
        dot(5, 12, 1.3); dot(12, 12, 1.3); dot(19, 12, 1.3);
    } else if (name == "media-eject") {
        path({{4,15},{12,5},{20,15},{4,15}});line(4,20,20,20);
    } else if (name == "edit-undo") {
        path({{9,3},{3,9},{9,15}});QPainterPath q;q.moveTo(3,9);q.lineTo(13,9);q.cubicTo(23,9,23,21,13,21);p.drawPath(q);
    } else if (name == "list-add") {
        line(12,4,12,20);line(4,12,20,12);
    } else if (name == "edit-copy") {
        p.drawRoundedRect(QRectF(8, 8, 13, 13), 2, 2); path({{16, 5}, {16, 3}, {3, 3}, {3, 16}, {5, 16}});
    } else if (name == "edit-cut") {
        p.drawEllipse(QPointF(6, 6), 3, 3); p.drawEllipse(QPointF(6, 18), 3, 3); line(8, 8, 21, 21); line(8, 16, 21, 3);
    } else if (name == "edit-paste") {
        p.drawRoundedRect(QRectF(5, 5, 15, 17), 2, 2); p.drawRoundedRect(QRectF(8, 2, 9, 5), 1.5, 1.5); line(9, 12, 16, 12); line(9, 16, 16, 16);
    } else if (name == "folder-new") {
        path({{3, 9}, {3, 5}, {10, 5}, {13, 8}, {21, 8}, {21, 20}, {3, 20}, {3, 9}}); line(9, 14, 15, 14); line(12, 11, 12, 17);
    } else if (name == "user-home") {
        path({{3, 10}, {12, 3}, {21, 10}, {20, 10}, {20, 21}, {14, 21}, {14, 14}, {10, 14}, {10, 21}, {4, 21}, {4, 10}});
    } else if (name == "user-desktop") {
        p.drawRoundedRect(QRectF(3, 3, 18, 13), 2, 2); line(12, 16, 12, 21); line(8, 21, 16, 21); line(3, 12, 21, 12);
    } else if (name == "folder-download") {
        path({{3, 9}, {3, 5}, {9, 5}, {12, 8}, {21, 8}, {21, 20}, {3, 20}, {3, 9}}); line(12, 10, 12, 17); path({{9,14},{12,17},{15,14}});
    } else if (name == "folder-documents") {
        p.drawRoundedRect(QRectF(5, 3, 14, 18), 2, 2); line(8, 8, 16, 8); line(8, 12, 16, 12); line(8, 16, 14, 16);
    } else if (name == "folder-pictures" || name == "gwenview" || name == "preferences-desktop-wallpaper") {
        p.drawRoundedRect(QRectF(3, 4, 18, 16), 2, 2); p.drawEllipse(QPointF(8, 9), 2, 2); path({{4,18},{10,12},{14,16},{17,12},{21,16}});
    } else if (name == "folder-music" || name == "elisa") {
        p.drawEllipse(QPointF(6.5, 18), 3, 2.3); p.drawEllipse(QPointF(17.5, 16), 3, 2.3); path({{9.5,18},{9.5,5},{20.5,3},{20.5,16}}); line(9.5,9,20.5,7);
    } else if (name == "folder-videos" || name == "haruna") {
        p.drawRoundedRect(QRectF(3, 5, 18, 15), 2, 2); path({{10,9},{16,12.5},{10,16},{10,9}});
    } else if (name == "drive-removable-media") {
        p.drawRoundedRect(QRectF(5, 6, 14, 16), 3, 3); path({{8,6},{8,2},{16,2},{16,6}}); line(8,17,16,17);dot(12,19.5,.6);
    } else if (name == "utilities-terminal") {
        p.drawRoundedRect(QRectF(3, 4, 18, 16), 3, 3);path({{6,8},{10,12},{6,16}});line(13,16,18,16);
    } else if (name == "go-next") {
        path({{9, 5}, {16, 12}, {9, 19}});
    } else if (name == "go-up") {
        path({{5, 15}, {12, 8}, {19, 15}});
    } else if (name == "computer" || name == "video-display") {
        p.drawRoundedRect(QRectF(2.5, 3.5, 19, 13), 2, 2); line(9, 21, 15, 21); line(12, 16.5, 12, 21);
    } else if (name == "edit-delete") {
        path({{5, 7}, {7, 21}, {17, 21}, {19, 7}}); line(3, 6, 21, 6); line(9, 3, 15, 3); line(10, 10, 10, 17); line(14, 10, 14, 17);
    } else if (name == "dialog-warning") {
        path({{12, 3}, {22, 21}, {2, 21}, {12, 3}}); line(12, 8, 12, 14); dot(12, 17);
    } else if (name == "network-server") {
        p.drawRoundedRect(QRectF(4, 2, 16, 7), 2, 2); p.drawRoundedRect(QRectF(4, 15, 16, 7), 2, 2); dot(8, 5.5); dot(8, 18.5); line(12, 9, 12, 15);
    } else if (name == "window-close") {
        line(6, 6, 18, 18); line(6, 18, 18, 6);
    } else {
        p.drawRoundedRect(QRectF(4, 4, 16, 16), 4, 4); line(8, 12, 16, 12); line(12, 8, 12, 16);
    }
    if (size) *size = result.size();
    return result;
}
