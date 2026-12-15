// SPDX-License-Identifier: GPL-3.0-or-later
#include "Previews.h"
#include <QCoreApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QImage>
#include <QImageReader>
#include <QTemporaryDir>
#include <QUrl>
#include <iostream>
#include <sys/stat.h>
#include <unistd.h>
static int failures=0;
#define CHECK(x) do{if(!(x)){std::cerr<<__LINE__<<": " #x "\n";++failures;}}while(false)
int main(int argc,char **argv){
    QCoreApplication app(argc,argv);QTemporaryDir temp;PreviewProvider preview;QImageReader::setAllocationLimit(72);
    const auto normal=temp.path()+"/photo.png";QImage input(100,80,QImage::Format_RGB32);input.fill(Qt::blue);CHECK(input.save(normal));
    const auto id=[](const QString &p){return QString::fromLatin1(p.toUtf8().toBase64(QByteArray::Base64UrlEncoding|QByteArray::OmitTrailingEquals));};
    QSize out;auto image=preview.requestImage(id(normal),&out,QSize(60,60));CHECK(!image.isNull());CHECK(image.width()<=60&&image.height()<=60);
    const auto pipe=temp.path()+"/pipe.png";CHECK(::mkfifo(QFile::encodeName(pipe).constData(),0600)==0);
    QElapsedTimer latency;latency.start();CHECK(preview.requestImage(id(pipe),&out,QSize(60,60)).isNull());CHECK(latency.elapsed()<500);
    const auto link=temp.path()+"/link.png";CHECK(::symlink(QFile::encodeName(normal).constData(),QFile::encodeName(link).constData())==0);
    CHECK(preview.requestImage(id(link),&out,QSize(60,60)).isNull());
    const auto large=temp.path()+"/huge.png";QFile huge(large);CHECK(huge.open(QIODevice::WriteOnly));CHECK(huge.resize(21*1024*1024));huge.close();CHECK(preview.requestImage(id(large),&out,QSize(60,60)).isNull());
    const auto svg=temp.path()+"/vector.svg";QFile vector(svg);CHECK(vector.open(QIODevice::WriteOnly));vector.write("<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"100\" height=\"100\"><rect width=\"100\" height=\"100\"/></svg>");vector.close();CHECK(preview.requestImage(id(svg),&out,QSize(60,60)).isNull());
    std::cout<<(failures?"FAIL ":"PASS ")<<"scaled raster preview, nonblocking FIFO rejection, symlink rejection, file-size cap and raster-only format boundary\n";
    return failures?1:0;
}
