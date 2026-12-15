// SPDX-License-Identifier: GPL-3.0-or-later
#include "Previews.h"
#include <QFile>
#include <QDir>
#include <QImage>
#include <QImageReader>
#include <QUrl>
#include <QSet>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>

QImage PreviewProvider::requestImage(const QString &id,QSize *size,const QSize &requestedSize) {
    const auto path=QString::fromUtf8(QByteArray::fromBase64(id.toLatin1(),QByteArray::Base64UrlEncoding|QByteArray::AbortOnBase64DecodingErrors));
    if(!QDir::isAbsolutePath(path)||path.contains(QChar(0)))return {};
    const int fd=::open(QFile::encodeName(path).constData(),O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
    struct stat st{};
    if(fd<0)return {};
    if(::fstat(fd,&st)!=0||!S_ISREG(st.st_mode)||st.st_size>20*1024*1024){::close(fd);return {};}
    QFile file;
    if(!file.open(fd,QIODevice::ReadOnly,QFileDevice::AutoCloseHandle)){::close(fd);return {};}
    QImageReader reader(&file);
    static const QSet<QByteArray> formats={"png","jpeg","jpg","webp","bmp"};
    if(!formats.contains(reader.format()))return {};
    const auto dimensions=reader.size();
    if(!dimensions.isValid()||qint64(dimensions.width())*dimensions.height()>16000000)return {};
    const auto target=QSize(std::clamp(requestedSize.width(),1,1600),std::clamp(requestedSize.height(),1,1200));
    reader.setAutoTransform(true);
    reader.setScaledSize(dimensions.scaled(target,Qt::KeepAspectRatio));
    auto image=reader.read();
    if(image.isNull())return {};
    if(size)*size=image.size();
    return image;
}
