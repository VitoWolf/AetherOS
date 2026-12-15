// SPDX-License-Identifier: GPL-3.0-or-later
#include "FileManager.h"
#include <QApplication>
#include <QClipboard>
#include <QMimeData>
#include <QDateTime>
#include <QDir>
#include <QDirIterator>
#include <QFile>
#include <QFileInfo>
#include <QMimeDatabase>
#include <QSettings>
#include <QStandardPaths>
#include <QStorageInfo>
#include <QCollator>
#include <QMetaObject>
#include <QWindow>
#include <KJobWindows>
#include <KIO/CopyJob>
#include <KIO/DeleteJob>
#include <KIO/ListJob>
#include <KIO/MkdirJob>
#include <KIO/RestoreJob>
#include <KIO/OpenUrlJob>
#include <KIO/JobUiDelegate>
#include <KIO/JobUiDelegateFactory>
#include <KPropertiesDialog>
#include <KFileItem>
#include <Solid/DeviceNotifier>
#include <Solid/StorageAccess>
#include <algorithm>
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace {
QString settingsPath() { return QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)+"/aether/files.ini"; }
QString pathFor(const QUrl &url) { return url.isLocalFile()?url.toLocalFile():url.toString(QUrl::FullyEncoded); }
QString titleFor(const QString &path) {
    const auto url=FileManager::validatedUrl(path);
    if(url.scheme()=="trash"&&url.path()=="/")return "Cestino";
    if(url.scheme()=="smb"&&(url.path().isEmpty()||url.path()=="/"))return url.host().isEmpty()?QString("Rete e NAS"):url.host();
    if(url.isLocalFile())return path==QDir::homePath()?QString("Personale"):path=="/"?QString("Computer"):QFileInfo(path).fileName();
    return url.fileName().isEmpty()?(url.host().isEmpty()?url.scheme():url.host()):url.fileName();
}
QUrl childUrl(const QUrl &directory,const QString &name) {
    auto url=directory;url.setPath(directory.path().endsWith('/')?directory.path()+name:directory.path()+"/"+name);return url;
}
QUrl parentUrl(const QUrl &url) {
    auto result=url.adjusted(QUrl::StripTrailingSlash).adjusted(QUrl::RemoveFilename|QUrl::StripTrailingSlash);
    if(result.path().isEmpty())result.setPath("/");
    return result;
}
int openRegular(const QString &path,qint64 maximum) {
    const int fd=::open(QFile::encodeName(path).constData(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    struct stat st{};
    if(fd<0)return -1;
    if(::fstat(fd,&st)!=0||!S_ISREG(st.st_mode)||st.st_size>maximum){::close(fd);return -1;}
    return fd;
}
QString iconFor(const QString &mime,bool directory) {
    if(directory)return "folder";
    if(mime.startsWith("image/"))return "image-x-generic";
    if(mime.startsWith("audio/"))return "audio-x-generic";
    if(mime.startsWith("video/"))return "video-x-generic";
    if(mime=="application/pdf")return "application-pdf";
    if(mime.contains("zip")||mime.contains("compressed")||mime.contains("tar"))return "package-x-generic";
    if(mime.startsWith("text/"))return "text-x-generic";
    return "application-octet-stream";
}
// renameat2 never replaces an existing destination, including broken symlinks.
bool renameNoReplace(const QString &from,const QString &to) {
    return syscall(SYS_renameat2,AT_FDCWD,QFile::encodeName(from).constData(),
                   AT_FDCWD,QFile::encodeName(to).constData(),1 /* RENAME_NOREPLACE */)==0;
}
}

QUrl FileManager::validatedUrl(const QString &value) {
    if(value.isEmpty()||value.size()>16384)return {};
    for(const auto c:value)if(c.unicode()<32||c.unicode()==127)return {};
    QString input=value;
    if(input=="~")input=QDir::homePath();
    else if(input.startsWith("~/"))input=QDir::homePath()+input.mid(1);
    if(QDir::isAbsolutePath(input))return QUrl::fromLocalFile(QDir::cleanPath(input));
    QUrl url(input,QUrl::StrictMode);
    const QStringList protocols={"file","smb","sftp","ftp","trash","network","remote","mtp"};
    if(!url.isValid()||!protocols.contains(url.scheme())||url.hasQuery()||url.hasFragment()||!url.password().isEmpty())return {};
    if(url.isLocalFile()&&(!url.host().isEmpty()&&url.host()!="localhost"))return {};
    if(url.isLocalFile()&&!QDir::isAbsolutePath(url.toLocalFile()))return {};
    if((url.scheme()=="sftp"||url.scheme()=="ftp")&&url.host().isEmpty())return {};
    for(const auto &part:{url.path(),url.userName(),url.host()})for(const auto c:part)if(c.unicode()<32||c.unicode()==127)return {};
    if(url.path().isEmpty())url.setPath("/");
    url=url.adjusted(QUrl::NormalizePathSegments);
    auto path=url.path();while(path.size()>1&&path.endsWith('/'))path.chop(1);url.setPath(path);
    return url;
}
FileManager::FileManager(QObject *parent):QAbstractListModel(parent) {
    m_pool.setMaxThreadCount(1);m_pool.setExpiryTimeout(1500);
    QSettings settings(settingsPath(),QSettings::IniFormat);
    m_hidden=settings.value("view/hidden",false).toBool();
    if(settings.value("view/mode")=="list")m_view="list";
    m_debounce.setInterval(180);m_debounce.setSingleShot(true);
    m_searchDebounce.setInterval(320);m_searchDebounce.setSingleShot(true);
    connect(&m_watch,&QFileSystemWatcher::directoryChanged,this,[this](const QString &){m_dirty=true;if(m_active&&!m_busy)m_debounce.start();});
    connect(&m_debounce,&QTimer::timeout,this,[this]{if(m_active&&!m_busy)scan();});
    connect(&m_searchDebounce,&QTimer::timeout,this,[this]{if(m_active&&!m_busy)scan();else m_dirty=true;});
    if(auto *clipboard=QApplication::clipboard()) {connect(clipboard,&QClipboard::dataChanged,this,&FileManager::readClipboard);readClipboard();}
    connect(Solid::DeviceNotifier::instance(),&Solid::DeviceNotifier::deviceAdded,this,[this](const QString &){loadVolumes();});
    connect(Solid::DeviceNotifier::instance(),&Solid::DeviceNotifier::deviceRemoved,this,[this](const QString &){loadVolumes();});
    loadLocations();
}
FileManager::~FileManager() {
    if(m_cancel)m_cancel->store(true);
    if(m_listing){m_listing->disconnect(this);m_listing->kill();}
    if(m_job){m_job->disconnect(this);m_job->kill();}
    m_pool.clear();m_pool.waitForDone();
}
void FileManager::setWindow(QWindow *window) {
    m_window=window;
    if(m_listing)KJobWindows::setWindow(m_listing,window);
    if(m_job)KJobWindows::setWindow(m_job,window);
}
int FileManager::rowCount(const QModelIndex &parent)const{return parent.isValid()?0:m_entries.size();}
QHash<int,QByteArray> FileManager::roleNames()const{return {{NameRole,"fileName"},{PathRole,"filePath"},{UrlRole,"fileUrl"},{DirectoryRole,"isDirectory"},{LinkRole,"isLink"},{SizeRole,"fileSize"},{SizeTextRole,"sizeText"},{KindRole,"fileKind"},{ModifiedRole,"modifiedText"},{IconRole,"fileIcon"},{SelectedRole,"isSelected"},{PreviewRole,"filePreview"}};}
QVariant FileManager::data(const QModelIndex &index,int role)const{
    if(!index.isValid()||index.row()<0||index.row()>=m_entries.size())return {};
    const auto &e=m_entries[index.row()];
    switch(role){case NameRole:return e.name;case PathRole:return e.path;case UrlRole:return e.url;
    case DirectoryRole:return e.directory;case LinkRole:return e.symlink;case SizeRole:return e.size;
    case SizeTextRole:return e.directory?QString("—"):humanSize(e.size);case KindRole:return e.kind;
    case ModifiedRole:return e.modified>0?QDateTime::fromMSecsSinceEpoch(e.modified).toString("dd MMM yyyy, HH:mm"):QString("—");
    case IconRole:return e.icon;case SelectedRole:return m_selection.contains(e.path);
    case PreviewRole:
        if(QUrl(e.url).isLocalFile()&&e.regular&&!e.symlink&&e.size<=20*1024*1024&&QStringList{"image/png","image/jpeg","image/webp","image/bmp"}.contains(e.mime))
            return "image://previews/"+QString::fromLatin1(e.path.toUtf8().toBase64(QByteArray::Base64UrlEncoding|QByteArray::OmitTrailingEquals));
        return QString();
    default:return {};}
}
QString FileManager::title()const{return titleFor(m_folder);}
bool FileManager::canUp()const{const auto url=validatedUrl(m_folder);return url.isValid()&&url.path()!="/"&&!url.path().isEmpty();}
QVariantList FileManager::breadcrumbs()const{
    QVariantList result;const auto url=validatedUrl(m_folder);
    if(!url.isValid())return result;
    auto current=url;current.setPath("/");
    result.append(QVariantMap{{"name",url.isLocalFile()?QString("Computer"):titleFor(pathFor(current))},{"path",pathFor(current)}});
    QString path;
    for(const auto &part:url.path().split('/',Qt::SkipEmptyParts)){path+="/"+part;current.setPath(path);result.append(QVariantMap{{"name",part},{"path",pathFor(current)}});}
    return result;
}
QVariantList FileManager::tabs()const{QVariantList result;for(const auto &tab:m_tabs)result.append(QVariantMap{{"path",tab.folder},{"title",titleFor(tab.folder)}});return result;}
void FileManager::addTab(const QString &path){
    if(m_busy)return;
    const auto target=path.isEmpty()?m_folder:path;if(!validatedUrl(target).isValid())return;
    const auto history=m_history;const int oldIndex=m_historyIndex,oldTab=m_currentTab;
    m_tabs.append(Tab{target,{},-1});m_currentTab=m_tabs.size()-1;m_history.clear();m_historyIndex=-1;
    if(!navigate(target)){m_tabs.removeLast();m_currentTab=oldTab;m_history=history;m_historyIndex=oldIndex;}
    emit tabsChanged();
}
void FileManager::closeTab(int tab){
    if(m_busy||m_tabs.size()<2||tab<0||tab>=m_tabs.size())return;
    if(tab==m_currentTab){selectTab(tab==0?1:tab-1);if(m_currentTab==tab)return;}
    m_tabs.removeAt(tab);if(tab<m_currentTab)--m_currentTab;emit tabsChanged();
}
void FileManager::selectTab(int tab){
    if(m_busy||tab<0||tab>=m_tabs.size()||tab==m_currentTab)return;
    const int oldTab=m_currentTab,oldIndex=m_historyIndex;const auto history=m_history;
    m_currentTab=tab;m_history=m_tabs[tab].history;m_historyIndex=m_tabs[tab].historyIndex;
    if(!visit(m_tabs[tab].folder,false)){m_currentTab=oldTab;m_history=history;m_historyIndex=oldIndex;}
    emit tabsChanged();
}
void FileManager::openLocations(const QStringList &paths){
    if(paths.isEmpty())return;
    bool first=true;
    for(const auto &path:paths.mid(0,32)){
        const auto url=validatedUrl(path);if(!url.isValid())continue;
        if(first){if(url.isLocalFile()&&!QFileInfo(url.toLocalFile()).isDir())reveal(path);else navigate(path);first=false;}
        else{const auto target=url.isLocalFile()&&!QFileInfo(url.toLocalFile()).isDir()?pathFor(parentUrl(url)):pathFor(url);m_tabs.append(Tab{target,{target},0});}
    }
    emit tabsChanged();
}
void FileManager::reveal(const QString &uri){revealItems({uri});}
void FileManager::revealItems(const QStringList &uris){
    if(m_busy||uris.isEmpty())return;
    const auto first=validatedUrl(uris.first());if(!first.isValid())return;
    const auto firstParent=parentUrl(first);
    if(!navigate(pathFor(firstParent)))return;
    const auto visibleParent=validatedUrl(m_folder);
    m_reveals={pathFor(first.isLocalFile()?childUrl(visibleParent,first.fileName()):first)};
    QSet<QString> parents{pathFor(firstParent)};
    for(const auto &value:uris.mid(1,31)){
        const auto uri=validatedUrl(value);if(!uri.isValid())continue;const auto parent=parentUrl(uri);
        const bool sameParent=parent==firstParent||(parent.isLocalFile()&&QFileInfo(parent.toLocalFile()).canonicalFilePath()==m_folder);
        if(sameParent)m_reveals.insert(pathFor(uri.isLocalFile()?childUrl(visibleParent,uri.fileName()):uri));
        else if(!parents.contains(pathFor(parent))){m_tabs.append(Tab{pathFor(parent),{pathFor(parent)},0});parents.insert(pathFor(parent));}
    }
    emit tabsChanged();
}
void FileManager::loadLocations(){
    m_locations.clear();m_bookmarks.clear();
    const QList<QPair<QStandardPaths::StandardLocation,QPair<QString,QString>>> places={
        {QStandardPaths::HomeLocation,{"Personale","user-home"}},{QStandardPaths::DesktopLocation,{"Scrivania","user-desktop"}},
        {QStandardPaths::DownloadLocation,{"Download","folder-download"}},{QStandardPaths::DocumentsLocation,{"Documenti","folder-documents"}},
        {QStandardPaths::PicturesLocation,{"Immagini","folder-pictures"}},{QStandardPaths::MusicLocation,{"Musica","folder-music"}},
        {QStandardPaths::MoviesLocation,{"Video","folder-videos"}}};
    QSet<QString> seen;
    for(const auto &p:places){const auto path=QStandardPaths::writableLocation(p.first);if(path.isEmpty()||seen.contains(path))continue;seen.insert(path);m_locations.append(QVariantMap{{"name",p.second.first},{"icon",p.second.second},{"path",path}});}
    QSettings settings(settingsPath(),QSettings::IniFormat);
    for(const auto &path:settings.value("places/bookmarks").toStringList().mid(0,40)){if(!validatedUrl(path).isValid())continue;m_bookmarks.append(QVariantMap{{"path",path},{"name",titleFor(path)},{"icon","folder"}});}
    loadVolumes();
}
void FileManager::loadVolumes(){
    m_volumes.clear();QSet<QString> seen;QSet<QString> present;
    for(const auto &device:Solid::Device::listFromType(Solid::DeviceInterface::StorageAccess)){
        auto *access=device.as<Solid::StorageAccess>();if(!access||access->isIgnored())continue;
        const auto udi=device.udi();present.insert(udi);const auto path=access->filePath();
        if(access->isAccessible()&&path=="/")continue;
        if(!m_devices.contains(udi)){
            m_devices.insert(udi,device);
            connect(access,&Solid::StorageAccess::accessibilityChanged,this,[this](bool,const QString &){loadVolumes();});
            connect(access,&Solid::StorageAccess::setupDone,this,[this](Solid::ErrorType error,const QVariant &data,const QString &id){
                if(error!=Solid::NoError){notify("Impossibile aprire il volume: "+data.toString(),true);return;}
                auto *mounted=m_devices.value(id).as<Solid::StorageAccess>();loadVolumes();if(mounted&&mounted->isAccessible())navigate(mounted->filePath());
            });
            connect(access,&Solid::StorageAccess::teardownDone,this,[this](Solid::ErrorType error,const QVariant &data,const QString &){if(error!=Solid::NoError)notify("Impossibile espellere il volume: "+data.toString(),true);else notify("Volume smontato. Puoi scollegarlo.");loadVolumes();});
        }
        if(!path.isEmpty())seen.insert(path);
        m_volumes.append(QVariantMap{{"path",path},{"name",device.description().isEmpty()?QString("Volume"):device.description()},{"icon","drive-removable-media"},{"udi",udi},{"mounted",access->isAccessible()},{"ejectable",access->isAccessible()&&(path.startsWith("/media/")||path.startsWith("/run/media/")||path.startsWith("/mnt/"))}});
    }
    for(auto it=m_devices.begin();it!=m_devices.end();)if(!present.contains(it.key()))it=m_devices.erase(it);else ++it;
    for(const auto &storage:QStorageInfo::mountedVolumes()){
        if(!storage.isReady()||!storage.isValid()||storage.bytesTotal()<=0)continue;
        const auto path=storage.rootPath();
        if(seen.contains(path)||(path!="/"&&!path.startsWith("/media/")&&!path.startsWith("/mnt/")&&!path.startsWith("/run/media/")))continue;
        m_volumes.append(QVariantMap{{"path",path},{"name",path=="/"?QString("Computer"):storage.displayName()},{"icon",path=="/"?QString("computer"):QString("drive-removable-media")},{"free",humanSize(storage.bytesAvailable())},{"readOnly",storage.isReadOnly()},{"udi",""},{"mounted",true},{"ejectable",false}});
    }
    bool hasRoot=false;for(const auto &item:m_volumes)if(item.toMap().value("path")=="/"){hasRoot=true;break;}
    if(!hasRoot)m_volumes.prepend(QVariantMap{{"path","/"},{"name","Computer"},{"icon","computer"},{"udi",""},{"mounted",true},{"ejectable",false}});
    emit locationsChanged();
}
void FileManager::activateVolume(const QString &udi,const QString &path){if(!path.isEmpty()){navigate(path);return;}auto *access=m_devices.value(udi).as<Solid::StorageAccess>();if(!access||!access->setup())notify("Il volume non può essere montato adesso.",true);}
void FileManager::ejectVolume(const QString &udi){
    if(m_busy){notify("Attendi il completamento del trasferimento prima di espellere il volume.",true);return;}
    auto *access=m_devices.value(udi).as<Solid::StorageAccess>();
    const auto path=access?access->filePath():QString();
    if(!access||!(path.startsWith("/media/")||path.startsWith("/run/media/")||path.startsWith("/mnt/"))){notify("Questo volume di sistema non può essere espulso da File.",true);return;}
    if(m_folder==path||m_folder.startsWith(path+"/"))navigate(QDir::homePath());
    if(!access->teardown())notify("Il volume non può essere espulso adesso.",true);
}
bool FileManager::visit(const QString &input,bool addHistory){
    auto url=validatedUrl(input);if(!url.isValid()){notify("Scegli una cartella o un indirizzo SMB, SFTP o FTP. Inserisci le credenziali nella richiesta di connessione, non nell'indirizzo.",true);return false;}
    if(m_busy){notify("Attendi la conclusione dell'operazione sui file.",true);return false;}
    if(url.isLocalFile()){
        const QFileInfo info(url.toLocalFile());if(!info.isDir()||!info.isReadable()){notify("La cartella non è disponibile o non hai il permesso di leggerla.",true);return false;}
        const auto canonical=info.canonicalFilePath();if(canonical.isEmpty()){notify("La cartella non è più disponibile.",true);return false;}url=QUrl::fromLocalFile(canonical);
    }
    m_searchDebounce.stop();m_folder=pathFor(url);m_query.clear();m_selected=-1;m_anchor=-1;m_selection.clear();m_reveals.clear();m_previewText.clear();
    if(addHistory&&(m_historyIndex<0||m_history.value(m_historyIndex)!=m_folder)){m_history=m_history.mid(0,m_historyIndex+1);m_history.append(m_folder);if(m_history.size()>80)m_history.removeFirst();m_historyIndex=m_history.size()-1;}
    if(m_currentTab<0){m_tabs.append(Tab{m_folder,m_history,m_historyIndex});m_currentTab=0;}else m_tabs[m_currentTab]=Tab{m_folder,m_history,m_historyIndex};
    beginResetModel();m_allEntries.clear();m_entries.clear();endResetModel();clearMessage();
    emit folderChanged();emit tabsChanged();emit optionsChanged();emit selectionChanged();updateWatch();scan();return true;
}
bool FileManager::navigate(const QString &path){return visit(path,true);}
void FileManager::back(){if(canBack()){const int previous=m_historyIndex;--m_historyIndex;if(!visit(m_history[m_historyIndex],false))m_historyIndex=previous;}}
void FileManager::forward(){if(canForward()){const int previous=m_historyIndex;++m_historyIndex;if(!visit(m_history[m_historyIndex],false))m_historyIndex=previous;}}
void FileManager::up(){if(canUp()){auto url=validatedUrl(m_folder);url.setPath(url.path().endsWith('/')?url.path().chopped(1):url.path());navigate(pathFor(parentUrl(url)));}}
void FileManager::refresh(){if(!m_busy){loadLocations();scan();}}
void FileManager::setActive(bool active){m_active=active;if(!active){m_debounce.stop();m_searchDebounce.stop();}else if(m_dirty)scan();}
void FileManager::updateWatch(){if(!m_watch.directories().isEmpty())m_watch.removePaths(m_watch.directories());const auto url=validatedUrl(m_folder);if(url.isLocalFile())m_watch.addPath(url.toLocalFile());}
void FileManager::scan(){
    if(m_folder.isEmpty()||m_busy)return;
    if(m_cancel)m_cancel->store(true);
    if(m_listing){m_listing->disconnect(this);m_listing->kill();m_listing=nullptr;}
    m_cancel=std::make_shared<std::atomic_bool>(false);
    const auto cancel=m_cancel;const auto path=m_folder;const auto generation=++m_generation;
    m_loading=true;m_dirty=false;emit stateChanged();
    const auto url=validatedUrl(path);if(!url.isLocalFile()){scanRemote(url,generation);return;}
    const bool deep=m_recursive&&!m_query.isEmpty();const auto query=m_query;const bool hidden=m_hidden;
    m_pool.start([this,path,generation,cancel,deep,query,hidden]{
        QVector<Entry> rows;QMimeDatabase mime;
        QDirIterator it(path,QDir::AllEntries|QDir::NoDotAndDotDot|QDir::System|((!deep||hidden)?QDir::Hidden:QDir::Filter(0)),deep?QDirIterator::Subdirectories:QDirIterator::NoIteratorFlags);
        bool truncated=false;int visited=0;
        while(it.hasNext()&&!cancel->load()){
            it.next();const auto f=it.fileInfo();
            if(++visited>50000){truncated=true;break;}
            if(deep&&!f.fileName().contains(query,Qt::CaseInsensitive))continue;
            const auto type=mime.mimeTypeForFile(f,QMimeDatabase::MatchExtension);
            Entry e;e.name=f.fileName();e.path=f.absoluteFilePath();e.url=QUrl::fromLocalFile(e.path).toString(QUrl::FullyEncoded);
            e.directory=f.isDir();e.symlink=f.isSymbolicLink();e.regular=f.isFile();e.hidden=f.isHidden();e.size=f.size();e.modified=f.lastModified().toMSecsSinceEpoch();
            e.mime=type.name();e.kind=e.directory?QString("Cartella"):type.comment();e.icon=iconFor(e.mime,e.directory);rows.append(e);
        }
        if(cancel->load())return;
        QMetaObject::invokeMethod(this,[this,generation,rows=std::move(rows),truncated]()mutable{
            if(generation!=m_generation)return;
            m_allEntries=std::move(rows);m_loading=false;applyFilter();
            if(truncated)notify("Ricerca limitata a 50.000 elementi. Scegli una sottocartella per restringere l'ambito.");
            emit stateChanged();
        },Qt::QueuedConnection);
    });
}
void FileManager::configureJob(KIO::Job *job){
    if(m_interactive){auto *delegate=KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingDisabled,nullptr);job->setUiDelegate(delegate);job->setUiDelegateExtension(dynamic_cast<KIO::JobUiDelegateExtension *>(delegate));}
    else{job->setUiDelegate(nullptr);job->setUiDelegateExtension(nullptr);}
    if(m_window)KJobWindows::setWindow(job,m_window);
}
void FileManager::scanRemote(const QUrl &url,quint64 generation){
    const bool deep=m_recursive&&!m_query.isEmpty();
    const auto flags=(!deep||m_hidden)?KIO::ListJob::ListFlags(KIO::ListJob::ListFlag::IncludeHidden):KIO::ListJob::ListFlags{};
    auto *job=deep?KIO::listRecursive(url,KIO::HideProgressInfo,flags):KIO::listDir(url,KIO::HideProgressInfo,flags);
    configureJob(job);m_listing=job;auto rows=std::make_shared<QVector<Entry>>();auto truncated=std::make_shared<bool>(false);
    connect(job,&KIO::ListJob::entries,this,[this,generation,rows,truncated,job](KIO::Job *,const KIO::UDSEntryList &entries){
        if(generation!=m_generation)return;
        QMimeDatabase mime;
        for(const auto &item:entries){
            const auto name=item.stringValue(KIO::UDSEntry::UDS_NAME);if(name=="."||name==".."||name.isEmpty())continue;
            if(rows->size()>=50000){*truncated=true;job->kill(KJob::EmitResult);return;}
            auto address=item.stringValue(KIO::UDSEntry::UDS_URL);if(address.isEmpty())address=item.stringValue(KIO::UDSEntry::UDS_TARGET_URL);
            const auto entryUrl=address.isEmpty()?childUrl(validatedUrl(m_folder),name):validatedUrl(address);if(!entryUrl.isValid())continue;
            Entry e;e.name=item.stringValue(KIO::UDSEntry::UDS_DISPLAY_NAME).section('/',-1);if(e.name.isEmpty())e.name=name.section('/',-1);
            e.path=pathFor(entryUrl);e.url=entryUrl.toString(QUrl::FullyEncoded);e.directory=item.isDir();e.symlink=item.isLink();e.hidden=item.numberValue(KIO::UDSEntry::UDS_HIDDEN,0)||e.name.startsWith('.');
            e.regular=S_ISREG(item.numberValue(KIO::UDSEntry::UDS_FILE_TYPE,S_IFREG));e.size=item.numberValue(KIO::UDSEntry::UDS_SIZE,0);e.modified=item.numberValue(KIO::UDSEntry::UDS_MODIFICATION_TIME,0)*1000;
            e.mime=item.stringValue(KIO::UDSEntry::UDS_MIME_TYPE);if(e.mime.isEmpty())e.mime=mime.mimeTypeForFile(e.name,QMimeDatabase::MatchExtension).name();
            e.kind=e.directory?QString("Cartella"):mime.mimeTypeForName(e.mime).comment();e.icon=iconFor(e.mime,e.directory);rows->append(e);
        }
    });
    connect(job,&KIO::ListJob::subError,this,[this,generation](KIO::ListJob *,KIO::ListJob *failed){if(generation==m_generation)notify("Alcune sottocartelle non sono leggibili: "+failed->errorString(),true);});
    connect(job,&KIO::ListJob::redirection,this,[this,generation](KIO::Job *,const QUrl &target){if(generation==m_generation&&validatedUrl(target.toString()).isValid()){m_folder=pathFor(target);m_tabs[m_currentTab].folder=m_folder;emit folderChanged();emit tabsChanged();}});
    connect(job,&KJob::result,this,[this,generation,rows,truncated](KJob *finished){
        if(generation!=m_generation)return;
        m_listing=nullptr;m_loading=false;m_allEntries=*rows;applyFilter();
        if(*truncated)notify("Sono visualizzati i primi 50.000 elementi. Restringi la ricerca a una sottocartella.");
        else if(finished->error())notify("Connessione o lettura non completata: "+finished->errorString(),true);
        emit stateChanged();
    });
}
void FileManager::applyFilter(){
    const auto old=hasSelection()?m_entries[m_selected].path:QString();beginResetModel();m_entries.clear();
    QSet<QString> available;
    for(const auto &e:m_allEntries){if(!m_hidden&&(e.hidden||e.name.startsWith('.')))continue;if(!m_query.isEmpty()&&!e.name.contains(m_query,Qt::CaseInsensitive))continue;m_entries.append(e);available.insert(e.path);}
    QCollator collator;collator.setNumericMode(true);collator.setCaseSensitivity(Qt::CaseInsensitive);
    std::sort(m_entries.begin(),m_entries.end(),[this,&collator](const Entry &a,const Entry &b){if(a.directory!=b.directory)return a.directory;if(m_sort=="modified"&&a.modified!=b.modified)return a.modified>b.modified;if(m_sort=="size"&&a.size!=b.size)return a.size>b.size;if(m_sort=="kind"&&a.kind!=b.kind)return collator.compare(a.kind,b.kind)<0;return collator.compare(a.name,b.name)<0;});
    m_selection.intersect(available);m_selected=-1;
    for(int i=0;i<m_entries.size();++i){if(m_entries[i].path==old)m_selected=i;if(m_reveals.contains(m_entries[i].path)){m_selection.insert(m_entries[i].path);if(m_selected<0)m_selected=i;}}
    m_reveals.clear();
    if(m_selected<0&&!m_selection.isEmpty())for(int i=0;i<m_entries.size();++i)if(m_selection.contains(m_entries[i].path)){m_selected=i;break;}
    endResetModel();updatePreview();emit selectionChanged();emit stateChanged();
}
void FileManager::setShowingHidden(bool value){if(m_hidden==value)return;m_hidden=value;QSettings(settingsPath(),QSettings::IniFormat).setValue("view/hidden",value);if(m_recursive&&!m_query.isEmpty())scan();else applyFilter();emit optionsChanged();}
void FileManager::setRecursiveSearch(bool value){if(m_recursive==value)return;m_recursive=value;if(!m_query.isEmpty())scan();emit optionsChanged();}
void FileManager::setQuery(const QString &value){const auto text=value.left(200);if(m_query==text)return;const bool wasDeep=m_recursive&&!m_query.isEmpty();m_query=text;if(m_recursive||wasDeep){m_dirty=true;m_searchDebounce.start();}else applyFilter();emit optionsChanged();}
void FileManager::setSortKey(const QString &key){if(!QStringList{"name","modified","size","kind"}.contains(key)||key==m_sort)return;m_sort=key;applyFilter();emit optionsChanged();}
void FileManager::setViewMode(const QString &mode){if(!QStringList{"grid","list"}.contains(mode)||mode==m_view)return;m_view=mode;QSettings(settingsPath(),QSettings::IniFormat).setValue("view/mode",mode);emit optionsChanged();}
QVariantMap FileManager::selection()const{
    if(!hasSelection())return {};
    const auto &e=m_entries[m_selected];const bool local=QUrl(e.url).isLocalFile();
    const bool raster=QStringList{"image/png","image/jpeg","image/webp","image/bmp"}.contains(e.mime);
    const bool image=local&&raster&&e.regular&&!e.symlink&&e.size<=20*1024*1024&&m_selection.size()==1;
    const auto preview="image://previews/"+QString::fromLatin1(e.path.toUtf8().toBase64(QByteArray::Base64UrlEncoding|QByteArray::OmitTrailingEquals));
    return {{"name",e.name},{"path",e.path},{"url",e.url},{"directory",e.directory},{"symlink",e.symlink},{"size",humanSize(e.size)},{"kind",e.kind},{"icon",e.icon},{"image",image},{"previewUrl",preview},{"local",local},
        {"modified",e.modified>0?QDateTime::fromMSecsSinceEpoch(e.modified).toString("dd MMMM yyyy · HH:mm"):QString("—")},{"mime",e.mime},{"canMutate",!local||QFileInfo(QFileInfo(e.path).absolutePath()).isWritable()},{"index",m_selected}};
}
void FileManager::select(int row,bool extend,bool toggle){
    if(row<0||row>=m_entries.size()){clearSelection();return;}
    if(extend&&m_anchor>=0&&m_anchor<m_entries.size()){m_selection.clear();for(int i=std::min(row,m_anchor);i<=std::max(row,m_anchor);++i)m_selection.insert(m_entries[i].path);}
    else if(toggle){if(m_selection.contains(m_entries[row].path))m_selection.remove(m_entries[row].path);else m_selection.insert(m_entries[row].path);m_anchor=row;}
    else{m_selection={m_entries[row].path};m_anchor=row;}
    m_selected=row;
    if(!m_selection.contains(m_entries[row].path)){m_selected=-1;for(int i=0;i<m_entries.size();++i)if(m_selection.contains(m_entries[i].path)){m_selected=i;break;}}
    if(!m_entries.isEmpty())emit dataChanged(index(0),index(m_entries.size()-1),{SelectedRole});
    updatePreview();emit selectionChanged();
}
void FileManager::clearSelection(){m_selection.clear();m_selected=-1;m_anchor=-1;m_previewText.clear();if(!m_entries.isEmpty())emit dataChanged(index(0),index(m_entries.size()-1),{SelectedRole});emit selectionChanged();}
void FileManager::selectAll(){m_selection.clear();for(const auto &e:m_entries)m_selection.insert(e.path);m_selected=m_entries.isEmpty()?-1:0;m_anchor=m_selected;if(!m_entries.isEmpty())emit dataChanged(index(0),index(m_entries.size()-1),{SelectedRole});updatePreview();emit selectionChanged();}
void FileManager::updatePreview(){
    m_previewText.clear();if(!hasSelection()||m_selection.size()!=1)return;const auto &e=m_entries[m_selected];
    if(QUrl(e.url).isLocalFile()&&e.regular&&!e.directory&&!e.symlink&&e.size<=1024*1024&&(e.mime.startsWith("text/")||e.mime=="application/json")){
        const int fd=openRegular(e.path,1024*1024);if(fd>=0){QFile file;if(file.open(fd,QIODevice::ReadOnly,QFileDevice::AutoCloseHandle)){auto bytes=file.read(32768);if(!bytes.contains('\0'))m_previewText=QString::fromUtf8(bytes);if(file.size()>32768)m_previewText+="\n\n… Anteprima limitata ai primi 32 KiB.";}else ::close(fd);}
    }
}
QList<QUrl> FileManager::selectionUrls()const{QList<QUrl> result;for(const auto &e:m_entries)if(m_selection.contains(e.path))result.append(QUrl(e.url));return result;}
QStringList FileManager::selectedUrls()const{QStringList result;for(const auto &url:selectionUrls())result.append(url.toString(QUrl::FullyEncoded));return result;}
void FileManager::open(int row){
    if(row<0||row>=m_entries.size())return;
    const auto e=m_entries[row];
    if(e.directory){navigate(e.path);return;}
    if(QUrl(e.url).isLocalFile()&&!QFileInfo(e.path).isFile()){notify("Il file non è più disponibile come documento. Aggiorna la cartella e controlla la destinazione del collegamento.",true);return;}
    if(!e.regular&&!e.symlink){notify("Questo elemento speciale non può essere aperto come un documento.",true);return;}
    auto *job=new KIO::OpenUrlJob(QUrl(e.url),e.mime,this);
    // KIO asks before launching executable/desktop files; remote code never runs.
    job->setRunExecutables(false);job->setShowOpenOrExecuteDialog(true);
    if(m_interactive)job->setUiDelegate(KIO::createDefaultJobUiDelegate(KJobUiDelegate::AutoHandlingDisabled,nullptr));
    if(m_window)KJobWindows::setWindow(job,m_window);
    connect(job,&KJob::result,this,[this](KJob *finished){if(finished->error())notify(finished->errorString(),true);});job->start();
}
void FileManager::openSelected(){open(m_selected);}
void FileManager::showProperties(){showPropertiesFor(hasSelection()?selectedUrls():QStringList{m_folder});}
void FileManager::showPropertiesFor(const QStringList &uris){
    KFileItemList items;
    for(const auto &value:uris.mid(0,10000)){const auto url=validatedUrl(value);if(url.isValid())items.append(KFileItem(url));}
    if(items.isEmpty())return;
    auto *dialog=new KPropertiesDialog(items);dialog->setAttribute(Qt::WA_DeleteOnClose);dialog->setWindowTitle("Informazioni — Aether File");
    // The browser is a QQuickWindow rather than a QWidget. Attach the native
    // properties surface explicitly so it stays with File on X11 and Wayland.
    dialog->winId();
    if(m_window&&dialog->windowHandle())dialog->windowHandle()->setTransientParent(m_window);
    dialog->show();
}
bool FileManager::validName(const QString &name){if(name.isEmpty()||name=="."||name==".."||name.contains('/')||name.toUtf8().size()>255)return false;for(const auto c:name)if(c.unicode()<32||c.unicode()==127)return false;return true;}
bool FileManager::createFolder(const QString &name){
    if(m_busy||m_folder.isEmpty()||inTrash())return false;
    if(!validName(name)){notify("Usa un nome senza barre, a capo o caratteri non validi.",true);return false;}
    const auto target=childUrl(validatedUrl(m_folder),name);
    if(target.isLocalFile()){
        if(::mkdir(QFile::encodeName(target.toLocalFile()).constData(),0777)!=0){notify("Cartella non creata: "+QString::fromLocal8Bit(strerror(errno)),true);return false;}
        notify("Cartella creata.");scan();return true;
    }
    startOperation(KIO::mkdir(target),"Creazione cartella…","Cartella creata.");return true;
}
bool FileManager::renameSelected(const QString &name){
    if(m_busy||!hasSelection()||selectedCount()!=1||inTrash())return false;
    if(!validName(name)){notify("Il nome non è valido.",true);return false;}
    const auto current=m_entries[m_selected];if(current.name==name)return true;
    const auto source=QUrl(current.url);const auto target=childUrl(parentUrl(source),name);
    if(source.isLocalFile()){
        if(!renameNoReplace(source.toLocalFile(),target.toLocalFile())){notify(errno==EEXIST?"Esiste già un elemento con questo nome.":"Rinomina non eseguita: "+QString::fromLocal8Bit(strerror(errno)),true);return false;}
        notify("Nome aggiornato.");scan();return true;
    }
    startOperation(KIO::moveAs(source,target,KIO::HideProgressInfo),"Rinomina…","Nome aggiornato.");return true;
}
void FileManager::duplicateSelected(){
    if(m_busy||selectedCount()!=1||inTrash())return;
    const auto &entry=m_entries[m_selected];const auto source=QUrl(entry.url);const auto name=entry.name;
    // Keep the extension so the duplicate opens in the same application and
    // retains its thumbnail. Dotfiles and folder names are kept as a whole.
    const auto dot=name.lastIndexOf('.');
    const bool extension=!entry.directory&&dot>0&&dot<name.size()-1;
    const auto stem=extension?name.left(dot):name;
    const auto suffix=extension?name.mid(dot):QString();
    QString destination=stem+" — copia"+suffix;const auto parent=parentUrl(source);
    if(source.isLocalFile()){int n=2;while(QFileInfo::exists(childUrl(parent,destination).toLocalFile())||QFileInfo(childUrl(parent,destination).toLocalFile()).isSymbolicLink())destination=stem+" — copia "+QString::number(n++)+suffix;}
    startOperation(KIO::copyAs(source,childUrl(parent,destination),KIO::HideProgressInfo),"Duplicazione…","Elemento duplicato.");
}
void FileManager::trashSelected(){if(m_busy||!hasSelection()||inTrash())return;startOperation(KIO::trash(selectionUrls(),KIO::HideProgressInfo),"Spostamento nel Cestino…","Elementi spostati nel Cestino. Nessuna eliminazione definitiva.");}
void FileManager::deleteSelected(){if(m_busy||!hasSelection())return;startOperation(KIO::del(selectionUrls(),KIO::HideProgressInfo),"Eliminazione…","Elementi eliminati definitivamente.");}
void FileManager::restoreSelected(){if(m_busy||!hasSelection()||!inTrash())return;startOperation(KIO::restoreFromTrash(selectionUrls(),KIO::HideProgressInfo),"Ripristino…","Elementi ripristinati nella posizione originale.");}
QString FileManager::clipboardName()const{return m_clipboard.size()==1?m_clipboard.first().fileName():QString::number(m_clipboard.size())+" elementi";}
void FileManager::readClipboard(){
    auto *clipboard=QApplication::clipboard();if(!clipboard)return;const auto *data=clipboard->mimeData();m_clipboard.clear();
    if(data){
        const auto urls=data->urls();
        if(urls.size()<=10000)for(const auto &url:urls){
            const auto validated=validatedUrl(url.toString(QUrl::FullyEncoded));
            // Never silently paste a subset of a mixed or oversized selection.
            if(!validated.isValid()){m_clipboard.clear();break;}
            m_clipboard.append(validated);
        }
        m_clipboardCut=!m_clipboard.isEmpty()&&data->data("application/x-kde-cutselection")=="1";
    }
    else m_clipboardCut=false;
    emit clipboardChanged();
}
void FileManager::copySelected(bool cut){
    if(!hasSelection()||m_busy||inTrash())return;
    if(selectedCount()>10000){notify("Seleziona al massimo 10.000 elementi per operazione oppure copia la cartella che li contiene.",true);return;}
    for(const auto &e:m_entries)if(m_selection.contains(e.path)&&!e.directory&&!e.regular&&!e.symlink){notify("La selezione contiene un dispositivo o un file speciale. Scegli file, cartelle o collegamenti.",true);return;}
    const auto urls=selectionUrls();auto *data=new QMimeData;data->setUrls(urls);data->setData("application/x-kde-cutselection",cut?"1":"0");
    QApplication::clipboard()->setMimeData(data);m_clipboard=urls;m_clipboardCut=cut;emit clipboardChanged();notify(cut?"Scegli la destinazione e premi Incolla.":"Selezione copiata negli appunti.");
}
void FileManager::paste(){if(m_busy||m_clipboard.isEmpty())return;QStringList urls;for(const auto &url:m_clipboard)urls.append(url.toString(QUrl::FullyEncoded));transferUrls(urls,m_clipboardCut);}
void FileManager::transferUrls(const QStringList &values,bool move,const QString &destination){
    if(m_busy||inTrash())return;
    if(values.size()>10000){notify("Il trasferimento contiene più di 10.000 elementi. Seleziona un gruppo più piccolo oppure la cartella che li contiene.",true);return;}
    const auto target=validatedUrl(destination.isEmpty()?m_folder:destination);if(!target.isValid()||target.scheme()=="trash")return;
    QList<QUrl> urls;
    for(const auto &value:values.mid(0,10000)){
        const auto source=validatedUrl(value);if(!source.isValid()){notify("Il trasferimento contiene un indirizzo non supportato.",true);return;}
        if(source==childUrl(target,source.fileName())||source==target){notify("L'elemento è già nella cartella di destinazione.",true);return;}
        if(source.isLocalFile()){
            struct stat state{};if(::lstat(QFile::encodeName(source.toLocalFile()).constData(),&state)!=0||(!S_ISREG(state.st_mode)&&!S_ISDIR(state.st_mode)&&!S_ISLNK(state.st_mode))){notify("Il trasferimento contiene un file speciale o non più disponibile.",true);return;}
            if(S_ISDIR(state.st_mode)&&target.isLocalFile()){
                const auto sourcePath=QFileInfo(source.toLocalFile()).canonicalFilePath();const auto targetPath=QFileInfo(target.toLocalFile()).canonicalFilePath();
                if(!sourcePath.isEmpty()&&(targetPath==sourcePath||targetPath.startsWith(sourcePath+"/"))){notify("Una cartella non può essere trasferita dentro sé stessa.",true);return;}
            }
        }
        // Tests reject conflicts without invoking a dialog or choosing overwrite.
        if(!m_interactive&&target.isLocalFile()){const QFileInfo existing(childUrl(target,source.fileName()).toLocalFile());if(existing.exists()||existing.isSymbolicLink()){notify("La destinazione contiene già un elemento con questo nome.",true);return;}}
        if(!urls.contains(source))urls.append(source);
    }
    if(urls.isEmpty())return;
    auto *job=move?KIO::move(urls,target,KIO::HideProgressInfo):KIO::copy(urls,target,KIO::HideProgressInfo);
    startOperation(job,move?"Spostamento…":"Copia…",move?"Trasferimento completato.":"Copia completata.");
}
void FileManager::startOperation(KIO::Job *job,const QString &label,const QString &success){
    configureJob(job);m_job=job;m_busy=true;m_progress=0;m_operation=label;emit stateChanged();
    connect(job,&KJob::percentChanged,this,[this,label](KJob *,unsigned long percent){m_progress=std::clamp(int(percent),0,100);m_operation=label+" "+QString::number(m_progress)+"%";emit stateChanged();});
    connect(job,&KJob::result,this,[this,success](KJob *finished){
        const bool ok=!finished->error();
        // KIO's ClipboardUpdater follows successful moves and clears the cut
        // flag. Keep that cross-application behavior: the destination can be
        // copied again, while a newly copied unrelated selection is preserved.
        // Competing with it by clearing a snapshot loses newer clipboard data.
        const auto text=ok?success:finished->error()==KJob::KilledJobError?QString("Operazione interrotta. Gli elementi già trasferiti restano nella destinazione; verifica entrambe le cartelle prima di riprovare."):QString("Operazione non completata: ")+finished->errorString();
        m_job=nullptr;finishOperation(ok,text);
    });
}
void FileManager::cancelOperation(){
    if(m_job){m_job->kill(KJob::EmitResult);return;}
    if(m_loading){
        if(m_cancel)m_cancel->store(true);
        ++m_generation;
        if(m_listing){m_listing->disconnect(this);m_listing->kill();m_listing=nullptr;}
        m_loading=false;notify("Lettura interrotta. Premi Aggiorna per riprovare.");emit stateChanged();
    }
}
void FileManager::finishOperation(bool ok,const QString &text){m_busy=false;m_progress=0;m_operation.clear();notify(text,!ok);emit stateChanged();scan();}
void FileManager::saveBookmarks(){QStringList paths;for(const auto &bookmark:m_bookmarks)paths.append(bookmark.toMap().value("path").toString());QSettings(settingsPath(),QSettings::IniFormat).setValue("places/bookmarks",paths);emit locationsChanged();}
void FileManager::toggleBookmark(){if(m_folder.isEmpty())return;for(const auto &bookmark:m_bookmarks)if(bookmark.toMap().value("path")==m_folder){removeBookmark(m_folder);return;}if(m_bookmarks.size()>=40){notify("Puoi conservare fino a 40 cartelle preferite.",true);return;}m_bookmarks.append(QVariantMap{{"path",m_folder},{"name",title()},{"icon","folder"}});saveBookmarks();}
void FileManager::removeBookmark(const QString &path){for(int i=0;i<m_bookmarks.size();++i)if(m_bookmarks[i].toMap().value("path")==path){m_bookmarks.removeAt(i);saveBookmarks();return;}}
void FileManager::notify(const QString &text,bool error){m_message=text;m_messageError=error;emit messageChanged();}
void FileManager::clearMessage(){m_message.clear();emit messageChanged();}
QString FileManager::humanSize(qint64 bytes){static const QStringList units={"B","KiB","MiB","GiB","TiB"};double size=std::max(qint64(0),bytes);int unit=0;while(size>=1024&&unit<4){size/=1024;++unit;}return QString::number(size,'f',unit?1:0)+" "+units[unit];}
