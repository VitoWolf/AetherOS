// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <QQuickImageProvider>
class PreviewProvider final: public QQuickImageProvider {
public:
    PreviewProvider():QQuickImageProvider(QQuickImageProvider::Image,QQuickImageProvider::ForceAsynchronousImageLoading){}
    QImage requestImage(const QString &id,QSize *size,const QSize &requestedSize) override;
};
