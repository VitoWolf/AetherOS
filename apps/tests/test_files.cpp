// SPDX-License-Identifier: GPL-3.0-or-later
#include "FileManager.h"
#include <QApplication>
#include <QClipboard>
#include <QMimeData>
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
    QApplication app(argc,argv);QTemporaryDir temp;CHECK(temp.isValid());
    qputenv("XDG_CONFIG_HOME",(temp.path()+"/config").toUtf8());qputenv("XDG_DATA_HOME",(temp.path()+"/data").toUtf8());
    const auto source=temp.path()+"/Source",dest=temp.path()+"/Destination";QDir().mkpath(source);QDir().mkpath(dest);
    write(source+"/hello.txt","Aether file operations\n");write(source+"/.hidden","private");write(source+"/second.txt","Do not replace\n");
    QDir().mkpath(source+"/Folder");
    FileManager f;f.setInteractive(false);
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
    CHECK(read(dest+"/second.txt")=="Do not replace\n");CHECK(!QFileInfo::exists(source+"/second.txt"));
    // KIO follows the completed move, converts cut into copy, and keeps the
    // destination URL available for another paste. The source must not linger.
    CHECK(f.hasClipboard());CHECK(!f.clipboardCut());
    CHECK(QApplication::clipboard()->mimeData()->urls()==QList<QUrl>{QUrl::fromLocalFile(dest+"/second.txt")});
    f.back();CHECK(until([&]{return !f.loading();}));CHECK(f.folder()==source);f.forward();CHECK(until([&]{return !f.loading();}));CHECK(f.folder()==dest);
    f.toggleBookmark();CHECK(f.bookmarks().size()==1);f.removeBookmark(dest);CHECK(f.bookmarks().isEmpty());
    // A copy in another application while our move runs must survive.
    write(source+"/clipboard-move.txt","move while clipboard changes");
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));f.select(row(f,"clipboard-move.txt"));f.copySelected(true);
    CHECK(f.navigate(dest));CHECK(until([&]{return !f.loading();}));f.paste();
    auto *newerClipboard=new QMimeData;newerClipboard->setUrls({QUrl::fromLocalFile(dest+"/renamed.txt")});newerClipboard->setText("A new unrelated selection");
    QApplication::clipboard()->setMimeData(newerClipboard);
    CHECK(until([&]{return !f.busy()&&!f.loading();}));
    CHECK(!QFileInfo::exists(source+"/clipboard-move.txt"));CHECK(read(dest+"/clipboard-move.txt")=="move while clipboard changes");
    CHECK(QApplication::clipboard()->mimeData()->text()=="A new unrelated selection");
    CHECK(QApplication::clipboard()->mimeData()->urls()==QList<QUrl>{QUrl::fromLocalFile(dest+"/renamed.txt")});
    // Duplication preserves the extension and never replaces an existing copy.
    f.select(row(f,"second.txt"));f.duplicateSelected();CHECK(until([&]{return !f.busy()&&!f.loading();}));
    CHECK(read(dest+"/second — copia.txt")=="Do not replace\n");
    f.select(row(f,"second.txt"));f.duplicateSelected();CHECK(until([&]{return !f.busy()&&!f.loading();}));
    CHECK(read(dest+"/second — copia 2.txt")=="Do not replace\n");CHECK(read(dest+"/second — copia.txt")=="Do not replace\n");
    // A mixed/oversized external clipboard cannot silently copy only a subset.
    auto *mixed=new QMimeData;mixed->setUrls({QUrl::fromLocalFile(source+"/renamed.txt"),QUrl("https://example.test/unsupported")});
    QApplication::clipboard()->setMimeData(mixed);CHECK(!f.hasClipboard());
    const QList<QUrl> tooMany(10001,QUrl::fromLocalFile(source+"/renamed.txt"));
    auto *oversized=new QMimeData;oversized->setUrls(tooMany);QApplication::clipboard()->setMimeData(oversized);CHECK(!f.hasClipboard());
    f.transferUrls(QStringList(10001,QUrl::fromLocalFile(source+"/renamed.txt").toString()),false,dest);
    CHECK(!f.busy());CHECK(f.messageError());CHECK(read(dest+"/renamed.txt")=="keep this destination");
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
    // A single native browser validates network locations without ever keeping
    // passwords in bookmarks, command arguments or window titles.
    CHECK(FileManager::validatedUrl("smb://nas/share").scheme()=="smb");
    CHECK(FileManager::validatedUrl("sftp://vito@nas/data").scheme()=="sftp");
    CHECK(!FileManager::validatedUrl("smb://vito:password@nas/private").isValid());
    CHECK(!FileManager::validatedUrl("file://untrusted-server/tmp").isValid());
    CHECK(!FileManager::validatedUrl("smb://nas/share?command=x").isValid());
    CHECK(!FileManager::validatedUrl("file:///tmp/bad%00name").isValid());
    CHECK(!FileManager::validatedUrl("smb://vito%0Aevil@nas/share").isValid());
    CHECK(!FileManager::validatedUrl("smb://nas/share\nother").isValid());
    CHECK(!FileManager::validatedUrl("javascript:alert(1)").isValid());
    // Recursive folder copies preserve symlinks as links and do not walk a cycle.
    QDir().mkpath(source+"/Tree/Sub");write(source+"/Tree/Sub/deep.txt","deep content");
    CHECK(::symlink("..",QFile::encodeName(source+"/Tree/Sub/loop").constData())==0);
    CHECK(::symlink("missing",QFile::encodeName(source+"/Tree/broken").constData())==0);
    f.refresh();CHECK(until([&]{return !f.loading();}));f.select(row(f,"Tree"));f.copySelected(false);
    CHECK(f.navigate(dest));CHECK(until([&]{return !f.loading();}));f.paste();CHECK(until([&]{return !f.busy()&&!f.loading();},15000));
    CHECK(read(dest+"/Tree/Sub/deep.txt")=="deep content");
    CHECK(QFileInfo(dest+"/Tree/Sub/loop").isSymbolicLink());CHECK(QFileInfo(dest+"/Tree/broken").isSymbolicLink());
    CHECK(QFileInfo::exists(source+"/Tree/Sub/deep.txt"));
    // Parent-inside-descendant transfers are rejected before any bytes move.
    f.transferUrls({QUrl::fromLocalFile(source+"/Tree").toString()},true,source+"/Tree/Sub");CHECK(!f.busy());CHECK(QFileInfo::exists(source+"/Tree/Sub/deep.txt"));
    // FileManager1 selection accepts trailing directory slashes and symlinked
    // parent paths without opening the wrong folder or losing the selection.
    f.reveal(QUrl::fromLocalFile(source+"/Tree/").toString());CHECK(until([&]{return !f.loading();}));CHECK(f.folder()==source);CHECK(f.selection().value("name")=="Tree");
    CHECK(::symlink(QFile::encodeName(source).constData(),QFile::encodeName(temp.path()+"/Alias").constData())==0);
    f.reveal(QUrl::fromLocalFile(temp.path()+"/Alias/renamed.txt").toString());CHECK(until([&]{return !f.loading();}));CHECK(f.selection().value("name")=="renamed.txt");
    // Clipboard selection interoperates with other applications (URLs + cut flag).
    write(source+"/multi-a.txt","one");write(source+"/multi-b.txt","two");
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));
    f.select(row(f,"multi-a.txt"));f.select(row(f,"multi-b.txt"),false,true);CHECK(f.selectedCount()==2);f.copySelected(false);
    CHECK(QApplication::clipboard()->mimeData()->urls().size()==2);
    CHECK(f.navigate(dest));CHECK(until([&]{return !f.loading();}));f.paste();CHECK(until([&]{return !f.busy()&&!f.loading();},15000));
    CHECK(read(dest+"/multi-a.txt")=="one");CHECK(read(dest+"/multi-b.txt")=="two");
    // Recursive searches are bounded and never follow a directory symlink loop.
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));f.setRecursiveSearch(true);f.setQuery("deep.txt");
    CHECK(until([&]{return !f.loading()&&f.count()==1&&row(f,"deep.txt")==0;},10000));f.setQuery("");
    CHECK(until([&]{return !f.loading()&&row(f,"Tree")>=0;}));f.setRecursiveSearch(false);
    f.addTab(dest);CHECK(f.tabs().size()==2);CHECK(f.folder()==dest);CHECK(!f.canBack());f.selectTab(0);CHECK(f.folder()==source);f.closeTab(1);CHECK(f.tabs().size()==1);
    // Cross-volume move is implemented by KIO's copy/delete transaction. The
    // source disappears only after successful destination transfer.
    QTemporaryDir otherVolume("/dev/shm/aether-files-XXXXXX");struct stat firstDevice{},secondDevice{};
    if(otherVolume.isValid()&&::stat(QFile::encodeName(source).constData(),&firstDevice)==0&&::stat(QFile::encodeName(otherVolume.path()).constData(),&secondDevice)==0&&firstDevice.st_dev!=secondDevice.st_dev){
        write(source+"/cross-volume.txt","across devices");
        f.transferUrls({QUrl::fromLocalFile(source+"/cross-volume.txt").toString()},true,otherVolume.path());
        CHECK(until([&]{return !f.busy()&&!f.loading();},15000));CHECK(read(otherVolume.path()+"/cross-volume.txt")=="across devices");CHECK(!QFileInfo::exists(source+"/cross-volume.txt"));
    }
    // Trash round-trip uses the same native listing and restore path. Nothing
    // outside this disposable file is touched, even in a pre-existing Trash.
    const auto restoreName="aether-restore-"+QString::number(QDateTime::currentMSecsSinceEpoch())+".txt";
    write(source+"/"+restoreName,"restore safely");f.refresh();CHECK(until([&]{return !f.loading();}));f.select(row(f,restoreName));f.trashSelected();
    CHECK(until([&]{return !f.busy()&&!f.loading();},15000));CHECK(!QFileInfo::exists(source+"/"+restoreName));
    CHECK(f.navigate("trash:/"));CHECK(until([&]{return !f.loading();},15000));CHECK(row(f,restoreName)>=0);
    f.select(row(f,restoreName));f.restoreSelected();CHECK(until([&]{return !f.busy()&&!f.loading();},15000));CHECK(read(source+"/"+restoreName)=="restore safely");
    CHECK(f.navigate(source));CHECK(until([&]{return !f.loading();}));
    // Permanent delete is a separate API, only called by its explicit UI confirm.
    f.refresh();CHECK(until([&]{return !f.loading();}));f.select(row(f,"Tree"));f.deleteSelected();CHECK(until([&]{return !f.busy()&&!f.loading();},15000));
    CHECK(!QFileInfo::exists(source+"/Tree"));CHECK(QFileInfo::exists(dest+"/Tree/Sub/deep.txt"));
    std::cout<<(failures?"FAIL ":"PASS ")<<"local and KIO file operations: navigation, no-replace, recursion, symlink cycles, clipboard, multiselection, cross-volume move, search, tabs, URI credentials, bounded FIFO-safe previews and inactive watcher\n";
    return failures?1:0;
}
