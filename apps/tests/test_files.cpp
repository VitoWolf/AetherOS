// SPDX-License-Identifier: GPL-3.0-or-later
#include "FileManager.h"
#include <QCoreApplication>
#include <QDateTime>
#include <QDir>
#include <QElapsedTimer>
#include <QEventLoop>
#include <QFile>
#include <QTemporaryDir>
#include <QThread>
#include <QTimer>
#include <functional>
#include <iostream>
#include <sys/stat.h>
#include <unistd.h>

static int failures=0;
#define CHECK(x) do {if(!(x)){std::cerr<<__LINE__<<": " #x "\n";++failures;}}while(false)
static bool until(const std::function<bool()> &condition,int ms=5000){QElapsedTimer t;t.start();while(!condition()&&t.elapsed()<ms){QCoreApplication::processEvents(QEventLoop::AllEvents,20);QThread::msleep(5);}return condition();}
static void write(const QString &path,const QByteArray &data){QFile f(path);CHECK(f.open(QIODevice::WriteOnly));CHECK(f.write(data)==data.size());}
static QByteArray read(const QString &path){QFile f(path);if(!f.open(QIODevice::ReadOnly))return {};return f.readAll();}
static int row(FileManager &f,const QString &name){for(int i=0;i<f.count();++i)if(f.data(f.index(i),FileManager::NameRole)==name)return i;return -1;}
int main(int argc,char **argv){
    QCoreApplication app(argc,argv);QTemporaryDir temp;CHECK(temp.isValid());
    qputenv("XDG_CONFIG_HOME",(temp.path()+"/config").toUtf8());qputenv("XDG_DATA_HOME",(temp.path()+"/data").toUtf8());
    const auto source=temp.path()+"/Source",dest=temp.path()+"/Destination";QDir().mkpath(source);QDir().mkpath(dest);
    write(source+"/hello.txt","Aether file operations\n");write(source+"/.hidden","private");write(source+"/second.txt","Do not replace\n");
    QDir().mkpath(source+"/Folder");
    FileManager f;
    CHECK(!f.navigate("https://example.test/"));CHECK(!f.navigate("relative/path"));
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));CHECK(f.count()==3);CHECK(row(f,"Folder")==0);
    f.setQuery("HELLO");CHECK(f.count()==1);f.setQuery("");
    f.setShowingHidden(true);CHECK(f.count()==4);f.setShowingHidden(false);
    CHECK(!f.createFolder("../escape"));CHECK(!f.createFolder(".."));CHECK(!f.createFolder("x/y"));CHECK(!f.createFolder("bad\nname"));
    CHECK(f.createFolder("Created"));CHECK(until([&]{return !f.loading();}));CHECK(QFileInfo::exists(source+"/Created"));
    f.select(row(f,"hello.txt"));CHECK(f.previewText()=="Aether file operations\n");
    CHECK(!f.renameSelected("second.txt"));CHECK(read(source+"/second.txt")=="Do not replace\n");
    CHECK(::symlink("missing-target",QFile::encodeName(source+"/broken-link").constData())==0);
    CHECK(!f.renameSelected("broken-link"));CHECK(QFileInfo(source+"/broken-link").isSymbolicLink());
    CHECK(f.renameSelected("renamed.txt"));CHECK(until([&]{return !f.loading();}));CHECK(!QFileInfo::exists(source+"/hello.txt"));
    f.select(row(f,"renamed.txt"));f.copySelected(false);CHECK(f.hasClipboard());
    CHECK(f.navigate(dest));CHECK(until([&]{return !f.loading();}));f.paste();CHECK(until([&]{return !f.busy()&&!f.loading();}));
    CHECK(read(dest+"/renamed.txt")=="Aether file operations\n");CHECK(QFileInfo::exists(source+"/renamed.txt"));
    write(dest+"/renamed.txt","keep this destination");f.paste();CHECK(!f.busy());CHECK(read(dest+"/renamed.txt")=="keep this destination");
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));f.select(row(f,"second.txt"));f.copySelected(true);
    CHECK(f.navigate(dest));CHECK(until([&]{return !f.loading();}));f.paste();CHECK(until([&]{return !f.busy()&&!f.loading();}));
    CHECK(read(dest+"/second.txt")=="Do not replace\n");CHECK(!QFileInfo::exists(source+"/second.txt"));CHECK(!f.hasClipboard());
    f.back();CHECK(until([&]{return !f.loading();}));CHECK(f.folder()==source);f.forward();CHECK(until([&]{return !f.loading();}));CHECK(f.folder()==dest);
    f.toggleBookmark();CHECK(f.bookmarks().size()==1);f.removeBookmark(dest);CHECK(f.bookmarks().isEmpty());
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));
    CHECK(::mkfifo(QFile::encodeName(source+"/pipe.txt").constData(),0600)==0);
    CHECK(::mkfifo(QFile::encodeName(source+"/pipe.png").constData(),0600)==0);
    f.refresh();CHECK(until([&]{return !f.loading();}));
    QElapsedTimer latency;latency.start();f.select(row(f,"pipe.txt"));CHECK(f.previewText().isEmpty());
    f.select(row(f,"pipe.png"));CHECK(!f.selection().value("image").toBool());CHECK(latency.elapsed()<500);
    // Replace a previously scanned regular file with a FIFO: preview must never block.
    write(source+"/race.txt","safe");f.refresh();CHECK(until([&]{return !f.loading();}));
    const int race=row(f,"race.txt");QFile::remove(source+"/race.txt");CHECK(::mkfifo(QFile::encodeName(source+"/race.txt").constData(),0600)==0);
    latency.restart();f.select(race);CHECK(f.previewText().isEmpty());CHECK(latency.elapsed()<500);
    // A canceled copy leaves neither a final destination nor a partial file.
    write(source+"/cancel.txt",QByteArray(2*1024*1024,'z'));f.refresh();CHECK(until([&]{return !f.loading();}));f.select(row(f,"cancel.txt"));f.copySelected(false);
    CHECK(f.navigate(dest));CHECK(until([&]{return !f.loading();}));f.paste();f.cancelOperation();CHECK(until([&]{return !f.busy()&&!f.loading();}));
    CHECK(!QFileInfo::exists(dest+"/cancel.txt"));CHECK(QFileInfo::exists(source+"/cancel.txt"));
    CHECK(QDir(dest).entryList(QStringList{".aether-copy-*"},QDir::Files|QDir::Hidden).isEmpty());
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));
    // Hidden/minimized file windows retain a dirty flag, not a rescan timer.
    f.setActive(false);const auto before=f.count();write(source+"/new-hidden.txt","watch");
    QElapsedTimer wait;wait.start();while(wait.elapsed()<350){QCoreApplication::processEvents();QThread::msleep(5);}CHECK(f.count()==before);
    f.setActive(true);CHECK(until([&]{return !f.loading()&&row(f,"new-hidden.txt")>=0;}));
    std::cout<<(failures?"FAIL ":"PASS ")<<"local navigation, hidden/filter, rename/copy no-replace, broken link guard, same-volume move, bookmarks, FIFO/TOCTOU preview and inactive watcher\n";
    return failures?1:0;
}
