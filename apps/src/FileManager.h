// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <QAbstractListModel>
#include <QFileSystemWatcher>
#include <QThreadPool>
#include <QTimer>
#include <QUrl>
#include <QVariantMap>
#include <QPointer>
#include <QSet>
#include <Solid/Device>
#include <KJob>
#include <atomic>
#include <memory>
class KJob;
class QWindow;
namespace KIO { class Job; class ListJob; }

// A user-session browser: bounded local scans, KIO transactions and network
// workers. No indexer or polling daemon runs when the window is inactive.
class FileManager final : public QAbstractListModel {
    Q_OBJECT
    Q_PROPERTY(QString folder READ folder NOTIFY folderChanged)
    Q_PROPERTY(QString title READ title NOTIFY folderChanged)
    Q_PROPERTY(QVariantList breadcrumbs READ breadcrumbs NOTIFY folderChanged)
    Q_PROPERTY(QVariantList locations READ locations NOTIFY locationsChanged)
    Q_PROPERTY(QVariantList bookmarks READ bookmarks NOTIFY locationsChanged)
    Q_PROPERTY(QVariantList volumes READ volumes NOTIFY locationsChanged)
    Q_PROPERTY(QVariantList tabs READ tabs NOTIFY tabsChanged)
    Q_PROPERTY(int currentTab READ currentTab NOTIFY tabsChanged)
    Q_PROPERTY(bool canBack READ canBack NOTIFY folderChanged)
    Q_PROPERTY(bool canForward READ canForward NOTIFY folderChanged)
    Q_PROPERTY(bool canUp READ canUp NOTIFY folderChanged)
    Q_PROPERTY(bool inTrash READ inTrash NOTIFY folderChanged)
    Q_PROPERTY(bool loading READ loading NOTIFY stateChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY stateChanged)
    Q_PROPERTY(bool showingHidden READ showingHidden WRITE setShowingHidden NOTIFY optionsChanged)
    Q_PROPERTY(bool recursiveSearch READ recursiveSearch WRITE setRecursiveSearch NOTIFY optionsChanged)
    Q_PROPERTY(QString query READ query WRITE setQuery NOTIFY optionsChanged)
    Q_PROPERTY(QString sortKey READ sortKey WRITE setSortKey NOTIFY optionsChanged)
    Q_PROPERTY(QString viewMode READ viewMode WRITE setViewMode NOTIFY optionsChanged)
    Q_PROPERTY(int count READ count NOTIFY stateChanged)
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(bool messageError READ messageError NOTIFY messageChanged)
    Q_PROPERTY(QVariantMap selection READ selection NOTIFY selectionChanged)
    Q_PROPERTY(bool hasSelection READ hasSelection NOTIFY selectionChanged)
    Q_PROPERTY(int selectedCount READ selectedCount NOTIFY selectionChanged)
    Q_PROPERTY(QStringList selectedUrls READ selectedUrls NOTIFY selectionChanged)
    Q_PROPERTY(QString clipboardName READ clipboardName NOTIFY clipboardChanged)
    Q_PROPERTY(bool clipboardCut READ clipboardCut NOTIFY clipboardChanged)
    Q_PROPERTY(bool hasClipboard READ hasClipboard NOTIFY clipboardChanged)
    Q_PROPERTY(QString operation READ operation NOTIFY stateChanged)
    Q_PROPERTY(int progress READ progress NOTIFY stateChanged)
    Q_PROPERTY(bool cancellable READ cancellable NOTIFY stateChanged)
    Q_PROPERTY(QString previewText READ previewText NOTIFY selectionChanged)
public:
    enum Role { NameRole=Qt::UserRole+1, PathRole, UrlRole, DirectoryRole, LinkRole,
                SizeRole, SizeTextRole, KindRole, ModifiedRole, IconRole, SelectedRole, PreviewRole };
    struct Entry { QString name,path,url,kind,icon,mime; bool directory=false,symlink=false,regular=false,hidden=false; qint64 size=0,modified=0; };
    explicit FileManager(QObject *parent=nullptr);
    ~FileManager() override;
    void setWindow(QWindow *window);
    int rowCount(const QModelIndex &parent={}) const override;
    QVariant data(const QModelIndex &index,int role) const override;
    QHash<int,QByteArray> roleNames() const override;
    QString folder() const { return m_folder; }
    QString title() const;
    QVariantList breadcrumbs() const;
    QVariantList locations() const { return m_locations; }
    QVariantList bookmarks() const { return m_bookmarks; }
    QVariantList volumes() const { return m_volumes; }
    QVariantList tabs() const;
    int currentTab() const { return m_currentTab; }
    bool canBack() const { return m_historyIndex>0; }
    bool canForward() const { return m_historyIndex+1<m_history.size(); }
    bool canUp() const;
    bool inTrash() const { return QUrl(m_folder).scheme()=="trash"; }
    bool loading() const { return m_loading; }
    bool busy() const { return m_busy; }
    bool showingHidden() const { return m_hidden; }
    bool recursiveSearch() const { return m_recursive; }
    QString query() const { return m_query; }
    QString sortKey() const { return m_sort; }
    QString viewMode() const { return m_view; }
    int count() const { return m_entries.size(); }
    QString message() const { return m_message; }
    bool messageError() const { return m_messageError; }
    QVariantMap selection() const;
    bool hasSelection() const { return m_selected>=0&&m_selected<m_entries.size()&&!m_selection.isEmpty(); }
    int selectedCount() const { return m_selection.size(); }
    QStringList selectedUrls() const;
    QString clipboardName() const;
    bool clipboardCut() const { return m_clipboardCut; }
    bool hasClipboard() const { return !m_clipboard.isEmpty(); }
    QString operation() const { return m_operation; }
    int progress() const { return m_progress; }
    bool cancellable() const { return (m_busy&&m_job)||m_loading; }
    QString previewText() const { return m_previewText; }
    Q_INVOKABLE bool navigate(const QString &path);
    Q_INVOKABLE void openLocations(const QStringList &paths);
    Q_INVOKABLE void reveal(const QString &uri);
    Q_INVOKABLE void revealItems(const QStringList &uris);
    Q_INVOKABLE void addTab(const QString &path=QString());
    Q_INVOKABLE void closeTab(int tab);
    Q_INVOKABLE void selectTab(int tab);
    Q_INVOKABLE void back();
    Q_INVOKABLE void forward();
    Q_INVOKABLE void up();
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void setActive(bool active);
    Q_INVOKABLE void setShowingHidden(bool value);
    Q_INVOKABLE void setRecursiveSearch(bool value);
    Q_INVOKABLE void setQuery(const QString &query);
    Q_INVOKABLE void setSortKey(const QString &key);
    Q_INVOKABLE void setViewMode(const QString &mode);
    Q_INVOKABLE void select(int row,bool extend=false,bool toggle=false);
    Q_INVOKABLE void selectAll();
    Q_INVOKABLE void clearSelection();
    Q_INVOKABLE void open(int row);
    Q_INVOKABLE void openSelected();
    Q_INVOKABLE void showProperties();
    void showPropertiesFor(const QStringList &uris);
    Q_INVOKABLE bool createFolder(const QString &name);
    Q_INVOKABLE bool renameSelected(const QString &name);
    Q_INVOKABLE void duplicateSelected();
    Q_INVOKABLE void trashSelected();
    Q_INVOKABLE void deleteSelected();
    Q_INVOKABLE void restoreSelected();
    Q_INVOKABLE void copySelected(bool cut=false);
    Q_INVOKABLE void paste();
    Q_INVOKABLE void transferUrls(const QStringList &urls,bool move=false,const QString &destination=QString());
    Q_INVOKABLE void cancelOperation();
    Q_INVOKABLE void activateVolume(const QString &udi,const QString &path);
    Q_INVOKABLE void ejectVolume(const QString &udi);
    Q_INVOKABLE void toggleBookmark();
    Q_INVOKABLE void removeBookmark(const QString &path);
    Q_INVOKABLE void clearMessage();
    // Tests have no interactive dialogs. Normal UI always asks about conflicts.
    void setInteractive(bool enabled) { m_interactive=enabled; }
    static QUrl validatedUrl(const QString &value);
    static bool validName(const QString &name);
    static QString humanSize(qint64 bytes);
signals:
    void folderChanged(); void locationsChanged(); void tabsChanged();
    void stateChanged(); void optionsChanged(); void selectionChanged();
    void messageChanged(); void clipboardChanged();
private:
    void scan();
    void scanRemote(const QUrl &url,quint64 generation);
    void applyFilter();
    bool visit(const QString &path,bool addHistory);
    void loadLocations();
    void loadVolumes();
    void saveBookmarks();
    void notify(const QString &message,bool error=false);
    void updateWatch();
    void readClipboard();
    void configureJob(KIO::Job *job);
    void startOperation(KIO::Job *job,const QString &title,const QString &success);
    void finishOperation(bool success,const QString &message);
    QList<QUrl> selectionUrls() const;
    void updatePreview();
    QVector<Entry> m_allEntries,m_entries;
    QString m_folder,m_query,m_sort="name",m_view="grid",m_message,m_operation,m_previewText;
    QStringList m_history;
    struct Tab { QString folder; QStringList history; int historyIndex=-1; };
    QVector<Tab> m_tabs;
    QList<QUrl> m_clipboard;
    QSet<QString> m_selection,m_reveals;
    QVariantList m_locations,m_bookmarks,m_volumes;
    QHash<QString,Solid::Device> m_devices;
    int m_historyIndex=-1,m_selected=-1,m_anchor=-1,m_currentTab=-1,m_progress=0;
    bool m_loading=false,m_busy=false,m_active=true,m_hidden=false,m_recursive=false,m_messageError=false,m_clipboardCut=false,m_dirty=false,m_interactive=true;
    QThreadPool m_pool;
    QFileSystemWatcher m_watch;
    QTimer m_debounce,m_searchDebounce;
    std::shared_ptr<std::atomic_bool> m_cancel;
    QPointer<KIO::ListJob> m_listing;
    QPointer<KJob> m_job;
    QPointer<QWindow> m_window;
    quint64 m_generation=0;
};
