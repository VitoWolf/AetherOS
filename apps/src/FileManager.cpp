// SPDX-License-Identifier: GPL-3.0-or-later
#include "FileManager.h"
#include <QDateTime>
#include <QElapsedTimer>
#include <QDesktopServices>
#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFileInfo>
#include <QMimeDatabase>
#include <QProcess>
#include <QSettings>
#include <QStandardPaths>
#include <QTemporaryFile>
#include <QSet>
#include <QStorageInfo>
#include <QCollator>
#include <QImageReader>
#include <QMetaObject>
#include <algorithm>
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace {
QString settingsPath() { return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)+"/aether/files.ini"; }
QString localPath(const QString &value) {
    if (value.startsWith("file:")) return QUrl(value).isLocalFile() ? QUrl(value).toLocalFile() : QString();
    if (value.contains("://") || value.contains(QChar(0))) return {};
    if (value=="~") return QDir::homePath();
    if (value.startsWith("~/")) return QDir::homePath()+value.mid(1);
    return value;
}
int openRegular(const QString &path,qint64 maximum) {
    const int fd=::open(QFile::encodeName(path).constData(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    struct stat st{};
    if(fd<0)return -1;
    if(::fstat(fd,&st)!=0||!S_ISREG(st.st_mode)||st.st_size>maximum){::close(fd);return -1;}
    return fd;
}
QString iconFor(const QString &mime,bool directory) {
    if (directory) return "folder";
    if (mime.startsWith("image/")) return "image-x-generic";
    if (mime.startsWith("audio/")) return "audio-x-generic";
    if (mime.startsWith("video/")) return "video-x-generic";
    if (mime=="application/pdf") return "application-pdf";
    if (mime.contains("zip") || mime.contains("compressed") || mime.contains("tar")) return "package-x-generic";
    if (mime.startsWith("text/")) return "text-x-generic";
    return "application-octet-stream";
}
// renameat2 never replaces an existing destination, including broken symlinks.
// If the filesystem/kernel cannot guarantee this, leave the original intact.
bool renameNoReplace(const QString &from,const QString &to) {
    return syscall(SYS_renameat2,AT_FDCWD,QFile::encodeName(from).constData(),
                   AT_FDCWD,QFile::encodeName(to).constData(),1 /* RENAME_NOREPLACE */)==0;
}
}

FileManager::FileManager(QObject *parent):QAbstractListModel(parent) {
    m_pool.setMaxThreadCount(1);
    m_pool.setExpiryTimeout(1500);
    QSettings settings(settingsPath(),QSettings::IniFormat);
    m_hidden=settings.value("view/hidden",false).toBool();
    if (settings.value("view/mode")=="list") m_view="list";
    m_debounce.setInterval(180); m_debounce.setSingleShot(true);
    connect(&m_watch,&QFileSystemWatcher::directoryChanged,this,[this](const QString &){
        m_dirty=true; if(m_active && !m_busy) m_debounce.start();
    });
    connect(&m_debounce,&QTimer::timeout,this,[this]{if(m_active && !m_busy) scan();});
    loadLocations();
}
FileManager::~FileManager() {
    if(m_cancel) m_cancel->store(true);
    if(m_transferCancel) m_transferCancel->store(true);
    m_pool.clear();
    m_pool.waitForDone();
}
int FileManager::rowCount(const QModelIndex &parent) const { return parent.isValid()?0:m_entries.size(); }
QHash<int,QByteArray> FileManager::roleNames() const {
    return {{NameRole,"fileName"},{PathRole,"filePath"},{UrlRole,"fileUrl"},{DirectoryRole,"isDirectory"},
        {LinkRole,"isLink"},{SizeRole,"fileSize"},{SizeTextRole,"sizeText"},{KindRole,"fileKind"},
        {ModifiedRole,"modifiedText"},{IconRole,"fileIcon"},{SelectedRole,"isSelected"}};
}
QVariant FileManager::data(const QModelIndex &index,int role) const {
    if(!index.isValid()||index.row()<0||index.row()>=m_entries.size()) return {};
    const auto &e=m_entries[index.row()];
    switch(role) {
    case NameRole: return e.name; case PathRole: return e.path; case UrlRole: return e.url;
    case DirectoryRole:return e.directory;case LinkRole:return e.symlink;case SizeRole:return e.size;
    case SizeTextRole:return e.directory?QString("—"):humanSize(e.size);
    case KindRole:return e.kind;case ModifiedRole:return QDateTime::fromMSecsSinceEpoch(e.modified).toString("dd MMM yyyy, HH:mm");
    case IconRole:return e.icon;case SelectedRole:return index.row()==m_selected;default:return {};
    }
}
QString FileManager::title() const {
    return m_folder==QDir::homePath()?"La tua cartella":m_folder=="/"?"Computer":QFileInfo(m_folder).fileName();
}
QVariantList FileManager::breadcrumbs() const {
    QVariantList result;
    result.append(QVariantMap{{"name","Computer"},{"path","/"}});
    QString path;
    for(const auto &part:m_folder.split('/',Qt::SkipEmptyParts)) {
        path+="/"+part; result.append(QVariantMap{{"name",part},{"path",path}});
    }
    return result;
}
void FileManager::loadLocations() {
    m_locations.clear();m_bookmarks.clear();m_volumes.clear();
    const QList<QPair<QStandardPaths::StandardLocation,QPair<QString,QString>>> places={
        {QStandardPaths::HomeLocation,{"Personale","user-home"}},
        {QStandardPaths::DesktopLocation,{"Scrivania","user-desktop"}},
        {QStandardPaths::DownloadLocation,{"Download","folder-download"}},
        {QStandardPaths::DocumentsLocation,{"Documenti","folder-documents"}},
        {QStandardPaths::PicturesLocation,{"Immagini","folder-pictures"}},
        {QStandardPaths::MusicLocation,{"Musica","folder-music"}},
        {QStandardPaths::MoviesLocation,{"Video","folder-videos"}}
    };
    QSet<QString> seen;
    for(const auto &p:places) {
        const auto path=QStandardPaths::writableLocation(p.first);
        if(path.isEmpty() || seen.contains(path)) continue;
        seen.insert(path);
        m_locations.append(QVariantMap{{"name",p.second.first},{"icon",p.second.second},{"path",path}});
    }
    QSettings settings(settingsPath(),QSettings::IniFormat);
    for(const auto &path:settings.value("places/bookmarks").toStringList().mid(0,40)) {
        if(!QDir::isAbsolutePath(path) || path.contains(QChar(0))) continue;
        m_bookmarks.append(QVariantMap{{"path",path},{"name",QFileInfo(path).fileName()},{"icon","folder"}});
    }
    for(const auto &s:QStorageInfo::mountedVolumes()) {
        if(!s.isReady() || !s.isValid() || s.bytesTotal()<=0) continue;
        const auto path=s.rootPath();
        if(path!="/" && !path.startsWith("/media/") && !path.startsWith("/mnt/") && !path.startsWith("/run/media/")) continue;
        m_volumes.append(QVariantMap{{"path",path},{"name",path=="/"?QString("Computer"):s.displayName()},
            {"icon",path=="/"?QString("computer"):QString("drive-removable-media")},
            {"free",humanSize(s.bytesAvailable())},{"readOnly",s.isReadOnly()}});
    }
    emit locationsChanged();
}
bool FileManager::visit(const QString &input,bool addHistory) {
    const auto path=localPath(input);
    if(path.isEmpty() || !QDir::isAbsolutePath(path)) {notify("Scegli una cartella locale con percorso completo.",true);return false;}
    const QFileInfo info(QDir::cleanPath(path));
    if(!info.isDir() || !info.isReadable()) {notify("La cartella non è disponibile o non hai il permesso di leggerla.",true);return false;}
    const auto canonical=info.canonicalFilePath();
    if(canonical.isEmpty()) {notify("La cartella non è più disponibile.",true);return false;}
    if(m_busy) {notify("Attendi la conclusione dell'operazione sui file.",true);return false;}
    m_folder=canonical;m_query.clear();m_selected=-1;m_previewText.clear();
    if(addHistory && (m_historyIndex<0 || m_history.value(m_historyIndex)!=m_folder)) {
        m_history=m_history.mid(0,m_historyIndex+1);m_history.append(m_folder);
        if(m_history.size()>80)m_history.removeFirst();
        m_historyIndex=m_history.size()-1;
    }
    emit folderChanged();emit optionsChanged();emit selectionChanged();
    updateWatch();scan();return true;
}
bool FileManager::navigate(const QString &path) {return visit(path,true);}
void FileManager::back(){if(canBack()){const int next=m_historyIndex-1;if(visit(m_history[next],false)){m_historyIndex=next;emit folderChanged();}}}
void FileManager::forward(){if(canForward()){const int next=m_historyIndex+1;if(visit(m_history[next],false)){m_historyIndex=next;emit folderChanged();}}}
void FileManager::up(){if(canUp())navigate(QFileInfo(m_folder).dir().absolutePath());}
void FileManager::refresh(){if(!m_busy){loadLocations();scan();}}
void FileManager::setActive(bool active){m_active=active;if(!active)m_debounce.stop();else if(m_dirty)scan();}
void FileManager::updateWatch(){if(!m_watch.directories().isEmpty())m_watch.removePaths(m_watch.directories());if(!m_folder.isEmpty())m_watch.addPath(m_folder);}
void FileManager::scan() {
    if(m_folder.isEmpty()||m_busy)return;
    if(m_cancel)m_cancel->store(true);
    m_cancel=std::make_shared<std::atomic_bool>(false);
    const auto cancel=m_cancel;const auto path=m_folder;const auto generation=++m_generation;
    m_loading=true;m_dirty=false;emit stateChanged();
    m_pool.start([this,path,generation,cancel]{
        QVector<Entry> rows;
        QMimeDatabase mime;
        QDirIterator it(path,QDir::AllEntries|QDir::NoDotAndDotDot|QDir::Hidden|QDir::System,QDirIterator::NoIteratorFlags);
        bool truncated=false;
        while(it.hasNext()&&!cancel->load()) {
            it.next();const auto f=it.fileInfo();
            if(rows.size()>=50000){truncated=true;break;}
            const auto type=mime.mimeTypeForFile(f,QMimeDatabase::MatchExtension);
            Entry e; e.name=f.fileName();e.path=f.absoluteFilePath();e.url=QUrl::fromLocalFile(e.path).toString();
            e.directory=f.isDir();e.symlink=f.isSymbolicLink();e.regular=f.isFile();e.size=f.size();e.modified=f.lastModified().toMSecsSinceEpoch();
            e.kind=e.directory?QString("Cartella"):type.comment();e.icon=iconFor(type.name(),e.directory);
            rows.append(e);
        }
        if(cancel->load())return;
        QMetaObject::invokeMethod(this,[this,generation,rows=std::move(rows),truncated]() mutable {
            if(generation!=m_generation)return;
            m_allEntries=std::move(rows);m_loading=false;applyFilter();
            if(truncated)notify("Sono visualizzati i primi 50.000 elementi. Apri una sottocartella o usa il gestore avanzato.");
            emit stateChanged();
        },Qt::QueuedConnection);
    });
}
void FileManager::applyFilter(){
    const auto old=hasSelection()?m_entries[m_selected].path:QString();
    beginResetModel();m_entries.clear();
    for(const auto &e:m_allEntries){
        if(!m_hidden&&e.name.startsWith('.'))continue;
        if(!m_query.isEmpty()&&!e.name.contains(m_query,Qt::CaseInsensitive))continue;
        m_entries.append(e);
    }
    QCollator collator;collator.setNumericMode(true);collator.setCaseSensitivity(Qt::CaseInsensitive);
    std::sort(m_entries.begin(),m_entries.end(),[this,&collator](const Entry &a,const Entry &b){
        if(a.directory!=b.directory)return a.directory;
        if(m_sort=="modified"&&a.modified!=b.modified)return a.modified>b.modified;
        if(m_sort=="size"&&a.size!=b.size)return a.size>b.size;
        if(m_sort=="kind"&&a.kind!=b.kind)return collator.compare(a.kind,b.kind)<0;
        return collator.compare(a.name,b.name)<0;
    });
    m_selected=-1;for(int i=0;i<m_entries.size();++i)if(m_entries[i].path==old){m_selected=i;break;}
    if(m_selected<0)m_previewText.clear();
    endResetModel();emit selectionChanged();emit stateChanged();
}
void FileManager::setShowingHidden(bool v){if(m_hidden==v)return;m_hidden=v;QSettings(settingsPath(),QSettings::IniFormat).setValue("view/hidden",v);applyFilter();emit optionsChanged();}
void FileManager::setQuery(const QString &q){const auto text=q.left(200);if(m_query==text)return;m_query=text;applyFilter();emit optionsChanged();}
void FileManager::setSortKey(const QString &key){if(!QStringList{"name","modified","size","kind"}.contains(key)||key==m_sort)return;m_sort=key;applyFilter();emit optionsChanged();}
void FileManager::setViewMode(const QString &mode){if(!QStringList{"grid","list"}.contains(mode)||mode==m_view)return;m_view=mode;QSettings(settingsPath(),QSettings::IniFormat).setValue("view/mode",mode);emit optionsChanged();}
QVariantMap FileManager::selection() const {
    if(!hasSelection())return {};
    const auto &e=m_entries[m_selected];const auto mime=QMimeDatabase().mimeTypeForFile(e.path,QMimeDatabase::MatchExtension).name();
    const bool raster=QStringList{"image/png","image/jpeg","image/webp","image/bmp"}.contains(mime);
    const bool image=raster&&e.regular&&!e.symlink&&e.size<=20*1024*1024;
    const QString preview="image://previews/"+QString::fromLatin1(e.path.toUtf8().toBase64(QByteArray::Base64UrlEncoding|QByteArray::OmitTrailingEquals));
    return {{"name",e.name},{"path",e.path},{"url",e.url},{"directory",e.directory},{"symlink",e.symlink},
        {"size",humanSize(e.size)},{"kind",e.kind},{"icon",e.icon},{"image",image},{"previewUrl",preview},
        {"modified",QDateTime::fromMSecsSinceEpoch(e.modified).toString("dd MMMM yyyy · HH:mm")},
        {"mime",mime},{"canMutate",QFileInfo(m_folder).isWritable()},{"index",m_selected}};
}
void FileManager::select(int row){
    if(row<0||row>=m_entries.size())row=-1;
    const int old=m_selected;m_selected=row;m_previewText.clear();
    if(old>=0&&old<m_entries.size())emit dataChanged(index(old),index(old),{SelectedRole});
    if(hasSelection()){
        emit dataChanged(index(row),index(row),{SelectedRole});
        const auto &e=m_entries[row];
        const auto mime=QMimeDatabase().mimeTypeForFile(e.path,QMimeDatabase::MatchExtension).name();
        if(e.regular&&!e.directory&&!e.symlink&&e.size<=1024*1024&&(mime.startsWith("text/")||mime=="application/json")){
            const int fd=openRegular(e.path,1024*1024);
            if(fd>=0){QFile file;if(file.open(fd,QIODevice::ReadOnly,QFileDevice::AutoCloseHandle)){auto data=file.read(32768);if(!data.contains('\0'))m_previewText=QString::fromUtf8(data);if(file.size()>32768)m_previewText+="\n\n… Anteprima limitata ai primi 32 KiB.";}else ::close(fd);}
        }
    }
    emit selectionChanged();
}
void FileManager::open(int row){
    if(row<0||row>=m_entries.size())return;
    const auto e=m_entries[row];
    if(e.directory){navigate(e.path);return;}
    const auto type=QMimeDatabase().mimeTypeForFile(e.path,QMimeDatabase::MatchExtension).name();
    if(type=="application/x-desktop"||type=="application/x-executable"||type=="application/x-sharedlib"||type=="application/x-shellscript"||QFileInfo(e.path).isExecutable()){
        notify("Per avviare programmi e script usa il Terminale o il gestore avanzato. File non esegue codice con un doppio clic.",true);return;
    }
    if(!QDesktopServices::openUrl(QUrl::fromLocalFile(e.path)))notify("Nessuna applicazione disponibile per aprire il file.",true);
}
void FileManager::openSelected(){open(m_selected);}
void FileManager::showInAdvancedBrowser(){if(!QProcess::startDetached("/usr/bin/dolphin",QStringList{"--",m_folder}))notify("Il gestore avanzato non è disponibile.",true);}
bool FileManager::validName(const QString &name){return !name.isEmpty()&&name!="."&&name!=".."&&!name.contains('/')&&!name.contains(QChar(0))&&name.toUtf8().size()<=255&&!name.contains('\n')&&!name.contains('\r');}
bool FileManager::createFolder(const QString &name){
    if(m_busy||m_folder.isEmpty())return false;
    if(!validName(name)){notify("Usa un nome senza barre, a capo o caratteri non validi.",true);return false;}
    const auto target=QDir(m_folder).filePath(name);
    if(QFileInfo::exists(target)||QFileInfo(target).isSymbolicLink()){notify("Esiste già un elemento con questo nome.",true);return false;}
    if(::mkdir(QFile::encodeName(target).constData(),0777)!=0){notify("Cartella non creata: "+QString::fromLocal8Bit(strerror(errno)),true);return false;}
    notify("Cartella creata.");scan();return true;
}
bool FileManager::renameSelected(const QString &name){
    if(m_busy||!hasSelection())return false;
    if(!validName(name)){notify("Il nome non è valido.",true);return false;}
    const auto current=m_entries[m_selected];
    if(current.name==name)return true;
    const auto target=QDir(m_folder).filePath(name);
    if(!renameNoReplace(current.path,target)){notify(errno==EEXIST?"Esiste già un elemento con questo nome.":"Rinomina non eseguita: "+QString::fromLocal8Bit(strerror(errno)),true);return false;}
    notify("Nome aggiornato.");scan();return true;
}
void FileManager::trashSelected(){
    if(m_busy||!hasSelection())return;
    const auto path=m_entries[m_selected].path;
    // UI confirms this action. Never fall back to permanent deletion.
    m_busy=true;m_operation="Spostamento nel Cestino…";emit stateChanged();
    m_pool.start([this,path]{QString trashPath;const bool ok=QFile::moveToTrash(path,&trashPath);
        QMetaObject::invokeMethod(this,[this,ok]{finishOperation(ok,ok?"Elemento spostato nel Cestino.":"Impossibile usare il Cestino. L'elemento è rimasto al suo posto.");},Qt::QueuedConnection);});
}
QString FileManager::clipboardName()const{return QFileInfo(m_clipboard).fileName();}
void FileManager::copySelected(bool cut){
    if(!hasSelection()||m_busy)return;
    const auto &e=m_entries[m_selected];
    if(!e.directory&&!e.regular){notify("Questo elemento speciale non può essere trasferito da File.",true);return;}
    if(e.symlink){notify("Per trasferire collegamenti simbolici usa il gestore avanzato.",true);return;}
    if(!cut&&e.directory){notify("Per copiare intere cartelle usa il gestore avanzato. File può copiare singoli file e spostare cartelle sullo stesso volume.",true);return;}
    m_clipboard=e.path;m_clipboardCut=cut;emit clipboardChanged();notify(cut?"Scegli la cartella di destinazione e premi Incolla.":"File copiato negli appunti di Aether File.");
}
void FileManager::paste(){
    if(m_busy||m_clipboard.isEmpty()||m_folder.isEmpty())return;
    const auto source=m_clipboard;const auto target=QDir(m_folder).filePath(QFileInfo(source).fileName());const bool cut=m_clipboardCut;
    if(source==target){notify("L'elemento è già in questa cartella.",true);return;}
    if(QFileInfo(target).exists()||QFileInfo(target).isSymbolicLink()){notify("La destinazione contiene già un elemento con questo nome. Nessun file è stato sostituito.",true);return;}
    m_transferCancel=std::make_shared<std::atomic_bool>(false);const auto cancel=m_transferCancel;
    m_busy=true;m_cancellable=!cut;m_operation=cut?"Spostamento…":"Copia…";emit stateChanged();
    m_pool.start([this,source,target,cut,cancel]{
        bool ok=false;QString result;
        if(cut){ok=renameNoReplace(source,target);result=ok?"Elemento spostato.":errno==EXDEV?"Lo spostamento tra volumi richiede il gestore avanzato. Il file originale è intatto.":"Spostamento non eseguito: "+QString::fromLocal8Bit(strerror(errno));}
        else{
            // Keep incomplete bytes in a private temporary file on the same
            // destination volume. Commit uses an atomic no-replace rename.
            const int in=::open(QFile::encodeName(source).constData(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
            struct stat st{};
            QTemporaryFile output(QFileInfo(target).dir().filePath(".aether-copy-XXXXXX"));
            if(in>=0&&::fstat(in,&st)==0&&S_ISREG(st.st_mode)&&output.open()) {
                ok=true;char buffer[1024*1024];ssize_t n=0;qint64 copied=0;QElapsedTimer progressClock;progressClock.start();
                while(true) {
                    if(cancel->load()){ok=false;break;}
                    n=::read(in,buffer,sizeof(buffer));
                    if(n<0&&errno==EINTR)continue;
                    if(n<=0)break;
                    if(output.write(buffer,n)!=n){ok=false;break;}
                    copied+=n;
                    if(progressClock.elapsed()>180) {
                        const auto label="Copia · "+humanSize(copied)+" / "+humanSize(st.st_size);
                        QMetaObject::invokeMethod(this,[this,label]{m_operation=label;emit stateChanged();},Qt::QueuedConnection);
                        progressClock.restart();
                    }
                }
                if(n<0||cancel->load()||!output.flush()||::fsync(output.handle())!=0)ok=false;
                if(ok) {
                    ::fchmod(output.handle(),st.st_mode&0666);
                    ok=renameNoReplace(output.fileName(),target);
                    if(ok)output.setAutoRemove(false);
                }
            }
            if(in>=0)::close(in);
            result=ok?"File copiato.":cancel->load()?"Copia annullata. L'originale è intatto e la copia incompleta è stata rimossa.":"Copia non completata. Nessun file esistente è stato sostituito; l'originale è intatto.";
        }
        QMetaObject::invokeMethod(this,[this,ok,result,cut]{if(ok&&cut){m_clipboard.clear();emit clipboardChanged();}finishOperation(ok,result);},Qt::QueuedConnection);
    });
}
void FileManager::cancelOperation(){if(cancellable()&&m_transferCancel)m_transferCancel->store(true);}
void FileManager::finishOperation(bool ok,const QString &text){m_busy=false;m_cancellable=false;m_operation.clear();notify(text,!ok);emit stateChanged();scan();}
void FileManager::saveBookmarks(){QStringList paths;for(const auto &b:m_bookmarks)paths.append(b.toMap().value("path").toString());QSettings(settingsPath(),QSettings::IniFormat).setValue("places/bookmarks",paths);emit locationsChanged();}
void FileManager::toggleBookmark(){if(m_folder.isEmpty())return;for(const auto &b:m_bookmarks)if(b.toMap().value("path")==m_folder){removeBookmark(m_folder);return;}if(m_bookmarks.size()>=40){notify("Puoi conservare fino a 40 cartelle preferite.",true);return;}m_bookmarks.append(QVariantMap{{"path",m_folder},{"name",title()},{"icon","folder"}});saveBookmarks();}
void FileManager::removeBookmark(const QString &path){for(int i=0;i<m_bookmarks.size();++i)if(m_bookmarks[i].toMap().value("path")==path){m_bookmarks.removeAt(i);saveBookmarks();return;}}
void FileManager::notify(const QString &text,bool error){m_message=text;m_messageError=error;emit messageChanged();}
void FileManager::clearMessage(){m_message.clear();emit messageChanged();}
QString FileManager::humanSize(qint64 bytes){static const QStringList units={"B","KiB","MiB","GiB","TiB"};double size=bytes;int unit=0;while(size>=1024&&unit<4){size/=1024;++unit;}return QString::number(size,'f',unit?1:0)+" "+units[unit];}
