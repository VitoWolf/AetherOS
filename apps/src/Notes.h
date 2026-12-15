// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <QObject>
#include <QTimer>
#include <QVariantList>
#include <QUrl>
#include <memory>
#include <QLockFile>

// A local notebook, deliberately independent of a cloud account or service.
// A single private JSON document is committed atomically. Failed saves leave the
// text in memory; callers must flush before closing or switching notes.
class Notes final : public QObject {
    Q_OBJECT
    Q_PROPERTY(QVariantList items READ items NOTIFY itemsChanged)
    Q_PROPERTY(QString currentId READ currentId NOTIFY currentChanged)
    Q_PROPERTY(QString title READ title WRITE setTitle NOTIFY currentChanged)
    Q_PROPERTY(QString body READ body WRITE setBody NOTIFY currentChanged)
    Q_PROPERTY(bool pinned READ pinned NOTIFY currentChanged)
    Q_PROPERTY(bool archived READ archived NOTIFY currentChanged)
    Q_PROPERTY(bool dirty READ dirty NOTIFY statusChanged)
    Q_PROPERTY(bool readOnly READ readOnly NOTIFY statusChanged)
    Q_PROPERTY(QString status READ status NOTIFY statusChanged)
    Q_PROPERTY(QString error READ error NOTIFY statusChanged)
    Q_PROPERTY(QString query READ query WRITE setQuery NOTIFY itemsChanged)
    Q_PROPERTY(bool showArchive READ showArchive WRITE setShowArchive NOTIFY itemsChanged)
    Q_PROPERTY(int count READ count NOTIFY itemsChanged)
    Q_PROPERTY(int wordCount READ wordCount NOTIFY currentChanged)
public:
    explicit Notes(QObject *parent = nullptr, const QString &storageRoot = {});
    ~Notes() override;
    QVariantList items() const;
    QString currentId() const { return m_current; }
    QString title() const;
    QString body() const;
    bool pinned() const;
    bool archived() const;
    bool dirty() const { return m_dirty; }
    bool readOnly() const { return m_readOnly; }
    QString status() const;
    QString error() const { return m_error; }
    QString query() const { return m_query; }
    bool showArchive() const { return m_showArchive; }
    int count() const;
    int wordCount() const;
    Q_INVOKABLE bool createNote();
    Q_INVOKABLE bool openNote(const QString &id);
    Q_INVOKABLE void setTitle(const QString &title);
    Q_INVOKABLE void setBody(const QString &body);
    Q_INVOKABLE void setQuery(const QString &query);
    Q_INVOKABLE bool setShowArchive(bool enabled);
    Q_INVOKABLE bool togglePinned();
    Q_INVOKABLE bool toggleArchived();
    Q_INVOKABLE bool flush();
    Q_INVOKABLE bool exportMarkdown(const QUrl &destination);
    Q_INVOKABLE bool importMarkdown(const QUrl &source);
signals:
    void itemsChanged();
    void currentChanged();
    void statusChanged();
private:
    struct Note { QString id, title, body, created, modified; bool pinned = false, archived = false; };
    Note *current();
    const Note *current() const;
    void changed();
    bool fail(const QString &message);
    bool load();
    bool safeStore() const;
    QString m_root, m_path, m_current, m_query, m_error;
    QByteArray m_savedHash;
    QList<Note> m_notes;
    std::unique_ptr<QLockFile> m_lock;
    QTimer m_saveTimer;
    bool m_dirty = false, m_readOnly = false, m_showArchive = false, m_existed = false;
};
