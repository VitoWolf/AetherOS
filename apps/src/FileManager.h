// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <QAbstractListModel>
#include <QFileSystemWatcher>
#include <QThreadPool>
#include <QTimer>
#include <QUrl>
#include <QVariantMap>
#include <atomic>
#include <memory>

// A local, user-session file browser. No indexing daemon or privileged helper.
// Directory reads run on one worker; model changes always return to the GUI thread.
class FileManager final : public QAbstractListModel {
    Q_OBJECT
    Q_PROPERTY(QString folder READ folder NOTIFY folderChanged)
    Q_PROPERTY(QString title READ title NOTIFY folderChanged)
    Q_PROPERTY(QVariantList breadcrumbs READ breadcrumbs NOTIFY folderChanged)
    Q_PROPERTY(QVariantList locations READ locations NOTIFY locationsChanged)
    Q_PROPERTY(QVariantList bookmarks READ bookmarks NOTIFY locationsChanged)
    Q_PROPERTY(QVariantList volumes READ volumes NOTIFY locationsChanged)
    Q_PROPERTY(bool canBack READ canBack NOTIFY folderChanged)
    Q_PROPERTY(bool canForward READ canForward NOTIFY folderChanged)
    Q_PROPERTY(bool canUp READ canUp NOTIFY folderChanged)
    Q_PROPERTY(bool loading READ loading NOTIFY stateChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY stateChanged)
    Q_PROPERTY(bool showingHidden READ showingHidden WRITE setShowingHidden NOTIFY optionsChanged)
    Q_PROPERTY(QString query READ query WRITE setQuery NOTIFY optionsChanged)
    Q_PROPERTY(QString sortKey READ sortKey WRITE setSortKey NOTIFY optionsChanged)
    Q_PROPERTY(QString viewMode READ viewMode WRITE setViewMode NOTIFY optionsChanged)
    Q_PROPERTY(int count READ count NOTIFY stateChanged)
    Q_PROPERTY(QString message READ message NOTIFY messageChanged)
    Q_PROPERTY(bool messageError READ messageError NOTIFY messageChanged)
    Q_PROPERTY(QVariantMap selection READ selection NOTIFY selectionChanged)
    Q_PROPERTY(bool hasSelection READ hasSelection NOTIFY selectionChanged)
    Q_PROPERTY(QString clipboardName READ clipboardName NOTIFY clipboardChanged)
    Q_PROPERTY(bool clipboardCut READ clipboardCut NOTIFY clipboardChanged)
    Q_PROPERTY(bool hasClipboard READ hasClipboard NOTIFY clipboardChanged)
    Q_PROPERTY(QString operation READ operation NOTIFY stateChanged)
    Q_PROPERTY(bool cancellable READ cancellable NOTIFY stateChanged)
    Q_PROPERTY(QString previewText READ previewText NOTIFY selectionChanged)
public:
    enum Role { NameRole=Qt::UserRole+1, PathRole, UrlRole, DirectoryRole, LinkRole,
                SizeRole, SizeTextRole, KindRole, ModifiedRole, IconRole, SelectedRole };
    struct Entry { QString name, path, url, kind, icon; bool directory=false, symlink=false, regular=false; qint64 size=0, modified=0; };
    explicit FileManager(QObject *parent=nullptr);
    ~FileManager() override;
    int rowCount(const QModelIndex &parent={}) const override;
    QVariant data(const QModelIndex &index,int role) const override;
    QHash<int,QByteArray> roleNames() const override;
    QString folder() const { return m_folder; }
    QString title() const;
    QVariantList breadcrumbs() const;
    QVariantList locations() const { return m_locations; }
    QVariantList bookmarks() const { return m_bookmarks; }
    QVariantList volumes() const { return m_volumes; }
    bool canBack() const { return m_historyIndex > 0; }
    bool canForward() const { return m_historyIndex + 1 < m_history.size(); }
    bool canUp() const { return !m_folder.isEmpty() && m_folder != "/"; }
    bool loading() const { return m_loading; }
    bool busy() const { return m_busy; }
    bool showingHidden() const { return m_hidden; }
    QString query() const { return m_query; }
    QString sortKey() const { return m_sort; }
    QString viewMode() const { return m_view; }
    int count() const { return m_entries.size(); }
    QString message() const { return m_message; }
    bool messageError() const { return m_messageError; }
    QVariantMap selection() const;
    bool hasSelection() const { return m_selected >= 0 && m_selected < m_entries.size(); }
    QString clipboardName() const;
    bool clipboardCut() const { return m_clipboardCut; }
    bool hasClipboard() const { return !m_clipboard.isEmpty(); }
    QString operation() const { return m_operation; }
    bool cancellable() const { return m_busy && m_cancellable; }
    QString previewText() const { return m_previewText; }
    Q_INVOKABLE bool navigate(const QString &path);
    Q_INVOKABLE void back();
    Q_INVOKABLE void forward();
    Q_INVOKABLE void up();
    Q_INVOKABLE void refresh();
    Q_INVOKABLE void setActive(bool active);
    Q_INVOKABLE void setShowingHidden(bool value);
    Q_INVOKABLE void setQuery(const QString &query);
    Q_INVOKABLE void setSortKey(const QString &key);
    Q_INVOKABLE void setViewMode(const QString &mode);
    Q_INVOKABLE void select(int row);
    Q_INVOKABLE void open(int row);
    Q_INVOKABLE void openSelected();
    Q_INVOKABLE void showInAdvancedBrowser();
    Q_INVOKABLE bool createFolder(const QString &name);
    Q_INVOKABLE bool renameSelected(const QString &name);
    Q_INVOKABLE void trashSelected();
    Q_INVOKABLE void copySelected(bool cut=false);
    Q_INVOKABLE void paste();
    Q_INVOKABLE void cancelOperation();
    Q_INVOKABLE void toggleBookmark();
    Q_INVOKABLE void removeBookmark(const QString &path);
    Q_INVOKABLE void clearMessage();
    static bool validName(const QString &name);
    static QString humanSize(qint64 bytes);
signals:
    void folderChanged();
    void locationsChanged();
    void stateChanged();
    void optionsChanged();
    void selectionChanged();
    void messageChanged();
    void clipboardChanged();
private:
    void scan();
    void applyFilter();
    bool visit(const QString &path,bool addHistory);
    void loadLocations();
    void saveBookmarks();
    void notify(const QString &message,bool error=false);
    void updateWatch();
    void finishOperation(bool success,const QString &message);
    QVector<Entry> m_allEntries,m_entries;
    QString m_folder,m_query,m_sort="name",m_view="grid",m_message,m_clipboard,m_operation,m_previewText;
    QStringList m_history;
    QVariantList m_locations,m_bookmarks,m_volumes;
    int m_historyIndex=-1,m_selected=-1;
    bool m_loading=false,m_busy=false,m_active=true,m_hidden=false,m_messageError=false,m_clipboardCut=false,m_dirty=false;
    QThreadPool m_pool;
    QFileSystemWatcher m_watch;
    QTimer m_debounce;
    std::shared_ptr<std::atomic_bool> m_cancel, m_transferCancel;
    bool m_cancellable=false;
    quint64 m_generation=0;
};
