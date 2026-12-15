// SPDX-License-Identifier: GPL-3.0-or-later
#include "Notes.h"
#include <QCryptographicHash>
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QRegularExpression>
#include <QSaveFile>
#include <QSet>
#include <QStandardPaths>
#include <QStringDecoder>
#include <QUuid>
#include <algorithm>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace {
constexpr qint64 maxStore = 16 * 1024 * 1024;
constexpr qint64 maxBody = 1024 * 1024;
constexpr int maxNotes = 500;
const auto ownerOnly = QFile::ReadOwner | QFile::WriteOwner;
QString now() { return QDateTime::currentDateTimeUtc().toString(Qt::ISODateWithMs); }
QByteArray digest(const QByteArray &data) { return QCryptographicHash::hash(data, QCryptographicHash::Sha256); }
bool validText(const QString &value) { return !value.contains(QChar(0)); }
bool openRegular(QFile &file, const QString &path, qint64 limit) {
    const int descriptor = ::open(QFile::encodeName(path).constData(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (descriptor < 0) return false;
    struct stat status {};
    if (::fstat(descriptor, &status) != 0 || !S_ISREG(status.st_mode) || status.st_size < 0 || status.st_size > limit) { ::close(descriptor); return false; }
    if (!file.open(descriptor, QIODevice::ReadOnly, QFileDevice::AutoCloseHandle)) { ::close(descriptor); return false; }
    return true;
}
}

Notes::Notes(QObject *parent, const QString &storageRoot) : QObject(parent) {
    m_root = storageRoot.isEmpty() ? QStandardPaths::writableLocation(QStandardPaths::GenericDataLocation) + "/aether/notes" : storageRoot;
    m_root = QDir::cleanPath(m_root);
    m_path = m_root + "/notebook.json";
    m_saveTimer.setSingleShot(true);
    m_saveTimer.setInterval(700);
    connect(&m_saveTimer, &QTimer::timeout, this, &Notes::flush);
    if (!QDir::isAbsolutePath(m_root) || QFileInfo(m_root).isSymLink() ||
        !QDir().mkpath(m_root) || !QFile::setPermissions(m_root, ownerOnly | QFile::ExeOwner) || !safeStore()) {
        m_readOnly = true; fail("Archivio non sicuro o non accessibile. Nessun file è stato sovrascritto."); return;
    }
    m_lock = std::make_unique<QLockFile>(m_root + "/notebook.lock");
    if (!m_lock->tryLock(0)) {
        m_readOnly = true; fail("Le note sono già aperte in un altro processo. Chiudilo e riapri Note."); return;
    }
    if (!load()) m_readOnly = true;
}

Notes::~Notes() { if (m_dirty && !m_readOnly) flush(); }

bool Notes::safeStore() const {
    const QFileInfo root(m_root), file(m_path);
    return root.isDir() && !root.isSymLink() && root.ownerId() == ::getuid() &&
        !file.isSymLink() && (!file.exists() || (file.isFile() && file.ownerId() == ::getuid()));
}

bool Notes::fail(const QString &message) { m_error = message; emit statusChanged(); return false; }

bool Notes::load() {
    if (!QFileInfo::exists(m_path)) return true;
    QFile file;
    if (!openRegular(file, m_path, maxStore))
        return fail("Impossibile leggere l'archivio. I dati originali restano sul disco.");
    const auto bytes = file.read(maxStore + 1);
    QJsonParseError error;
    const auto document = QJsonDocument::fromJson(bytes, &error);
    const auto root = document.object();
    const auto records = root.value("notes").toArray();
    if (bytes.size() > maxStore || error.error != QJsonParseError::NoError || !document.isObject() ||
        root.value("schema_version").toInt() != 1 || !root.value("notes").isArray() || records.size() > maxNotes)
        return fail("Formato delle note non valido. L'originale è conservato; ripristina una copia prima di continuare.");
    QSet<QString> identifiers;
    QList<Note> loaded;
    const QRegularExpression identifier("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$");
    for (const auto &entry : records) {
        const auto obj = entry.toObject();
        Note note{obj.value("id").toString(), obj.value("title").toString(), obj.value("body").toString(),
                  obj.value("created_at").toString(), obj.value("modified_at").toString(),
                  obj.value("pinned").toBool(), obj.value("archived").toBool()};
        if (!entry.isObject() || !identifier.match(note.id).hasMatch() || identifiers.contains(note.id) ||
            !obj.value("title").isString() || !obj.value("body").isString() || note.title.size() > 240 ||
            note.body.toUtf8().size() > maxBody || !validText(note.title) || !validText(note.body) ||
            !QDateTime::fromString(note.created, Qt::ISODateWithMs).isValid() ||
            !QDateTime::fromString(note.modified, Qt::ISODateWithMs).isValid() ||
            !obj.value("pinned").isBool() || !obj.value("archived").isBool())
            return fail("Una nota non può essere letta. L'archivio originale resta intatto.");
        identifiers.insert(note.id);
        loaded.append(note);
    }
    m_notes = loaded; m_savedHash = digest(bytes); m_existed = true;
    const auto visible = items();
    if (!visible.isEmpty()) m_current = visible.first().toMap().value("id").toString();
    return true;
}

Notes::Note *Notes::current() { for (auto &note : m_notes) if (note.id == m_current) return &note; return nullptr; }
const Notes::Note *Notes::current() const { for (const auto &note : m_notes) if (note.id == m_current) return &note; return nullptr; }
QString Notes::title() const { const auto *n = current(); return n ? n->title : QString(); }
QString Notes::body() const { const auto *n = current(); return n ? n->body : QString(); }
bool Notes::pinned() const { const auto *n = current(); return n && n->pinned; }
bool Notes::archived() const { const auto *n = current(); return n && n->archived; }
int Notes::wordCount() const { return body().split(QRegularExpression("\\s+"), Qt::SkipEmptyParts).size(); }
int Notes::count() const { return std::count_if(m_notes.cbegin(), m_notes.cend(), [](const Note &n) { return !n.archived; }); }
QString Notes::status() const {
    if (!m_error.isEmpty()) return m_error;
    if (m_readOnly) return "Sola lettura";
    return m_dirty ? "Modifiche da salvare…" : "Salvato su questo computer";
}

QVariantList Notes::items() const {
    QList<Note> filtered;
    for (const auto &note : m_notes)
        if (note.archived == m_showArchive && (m_query.isEmpty() || note.title.contains(m_query, Qt::CaseInsensitive) || note.body.contains(m_query, Qt::CaseInsensitive)))
            filtered.append(note);
    std::stable_sort(filtered.begin(), filtered.end(), [](const Note &a, const Note &b) {
        if (a.pinned != b.pinned) return a.pinned;
        return a.modified > b.modified;
    });
    QVariantList result;
    for (const auto &note : filtered) {
        auto preview = note.body.simplified();
        result.append(QVariantMap{{"id", note.id}, {"title", note.title.trimmed().isEmpty() ? "Senza titolo" : note.title},
            {"preview", preview.left(160)}, {"modified", note.modified}, {"pinned", note.pinned}, {"archived", note.archived}});
    }
    return result;
}

void Notes::changed() {
    if (auto *note = current()) note->modified = now();
    m_dirty = true; m_error.clear(); m_saveTimer.start();
    emit currentChanged(); emit itemsChanged(); emit statusChanged();
}

bool Notes::createNote() {
    if (m_readOnly) return fail("Archivio in sola lettura.");
    if (m_notes.size() >= maxNotes) return fail("Limite di 500 note raggiunto. Esporta una copia delle note da conservare.");
    if (!flush()) return false;
    const auto timestamp = now();
    m_current = QUuid::createUuid().toString(QUuid::WithoutBraces);
    m_notes.append(Note{m_current, {}, {}, timestamp, timestamp});
    m_query.clear(); m_showArchive = false;
    changed();
    return true;
}

bool Notes::openNote(const QString &id) {
    if (id == m_current) return true;
    if (std::none_of(m_notes.cbegin(), m_notes.cend(), [&id](const Note &n) { return n.id == id; })) return false;
    if (!flush()) return false;
    m_current = id; emit currentChanged(); return true;
}

void Notes::setTitle(const QString &value) {
    if (m_readOnly || !current() || value == title()) return;
    if (value.size() > 240 || !validText(value)) { fail("Il titolo può contenere al massimo 240 caratteri."); return; }
    current()->title = value; changed();
}

void Notes::setBody(const QString &value) {
    if (m_readOnly || !current() || value == body()) return;
    if (value.toUtf8().size() > maxBody || !validText(value)) { fail("Una nota può contenere al massimo 1 MiB di testo UTF-8, senza caratteri nulli."); return; }
    current()->body = value; changed();
}

void Notes::setQuery(const QString &value) { if (m_query != value) { m_query = value.left(512); emit itemsChanged(); } }
bool Notes::setShowArchive(bool value) {
    if (!flush()) return false;
    m_showArchive = value; emit itemsChanged();
    const auto visible = items(); m_current = visible.isEmpty() ? QString() : visible.first().toMap().value("id").toString();
    emit currentChanged(); return true;
}
bool Notes::togglePinned() { if (m_readOnly || !current()) return false; current()->pinned = !current()->pinned; changed(); return flush(); }
bool Notes::toggleArchived() {
    if (m_readOnly || !current() || !flush()) return false;
    current()->archived = !current()->archived; changed();
    if (!flush()) return false;
    const auto visible = items(); m_current = visible.isEmpty() ? QString() : visible.first().toMap().value("id").toString();
    emit currentChanged(); return true;
}

bool Notes::flush() {
    m_saveTimer.stop();
    if (!m_dirty) return true;
    if (m_readOnly || !m_lock || !m_lock->isLocked() || !safeStore()) return fail("Salvataggio bloccato: archivio non accessibile. Il testo resta aperto.");
    QFile previous;
    if (m_existed != QFileInfo::exists(m_path) || (m_existed && (!openRegular(previous, m_path, maxStore) || digest(previous.read(maxStore + 1)) != m_savedHash)))
        return fail("Il file è cambiato fuori da Note. Esporta il testo prima di riaprire l'archivio; nessuna modifica esterna verrà sovrascritta.");
    previous.close();
    QJsonArray records;
    for (const auto &n : m_notes) records.append(QJsonObject{{"id", n.id}, {"title", n.title}, {"body", n.body},
        {"created_at", n.created}, {"modified_at", n.modified}, {"pinned", n.pinned}, {"archived", n.archived}});
    const auto bytes = QJsonDocument(QJsonObject{{"schema_version", 1}, {"notes", records}}).toJson();
    if (bytes.size() > maxStore) return fail("L'archivio supera 16 MiB. Il testo resta aperto: esportalo prima di chiudere.");
    QSaveFile file(m_path);
    file.setDirectWriteFallback(false);
    if (!file.open(QIODevice::WriteOnly) || !file.setPermissions(ownerOnly) || file.write(bytes) != bytes.size() || !file.commit())
        return fail("Salvataggio non riuscito: " + file.errorString() + ". Il testo resta aperto.");
    m_savedHash = digest(bytes); m_existed = true; m_dirty = false; m_error.clear(); emit statusChanged(); return true;
}

bool Notes::exportMarkdown(const QUrl &destination) {
    if (!current() || !destination.isLocalFile()) return fail("Scegli un nuovo file locale per l'esportazione.");
    const auto path = destination.toLocalFile();
    if (!QDir::isAbsolutePath(path) || QFileInfo(path).exists() || QFileInfo(path).isSymLink()) return fail("Scegli un nuovo nome: i file esistenti non vengono sovrascritti.");
    QFile file(path);
    if (!file.open(QIODevice::WriteOnly | QIODevice::NewOnly)) return fail("Impossibile creare il file: " + file.errorString());
    const auto bytes = (title().trimmed().isEmpty() ? body() : "# " + title() + "\n\n" + body()).toUtf8();
    if (!file.setPermissions(ownerOnly) || file.write(bytes) != bytes.size() || !file.flush()) { file.close(); file.remove(); return fail("Esportazione non riuscita."); }
    m_error.clear(); emit statusChanged(); return true;
}

bool Notes::importMarkdown(const QUrl &source) {
    if (m_readOnly || !source.isLocalFile()) return fail("Scegli un file di testo locale.");
    QFile file;
    const QFileInfo info(source.toLocalFile());
    if (!openRegular(file, source.toLocalFile(), maxBody)) return fail("Il file deve essere testo UTF-8, non un collegamento, e al massimo 1 MiB.");
    const auto bytes = file.read(maxBody + 1);
    QStringDecoder decoder(QStringDecoder::Utf8);
    const QString text = decoder.decode(bytes);
    if (bytes.size() > maxBody || decoder.hasError() || !validText(text)) return fail("Il file non è testo UTF-8 valido.");
    if (!createNote()) return false;
    current()->title = info.completeBaseName().left(240);
    current()->body = text; changed(); return flush();
}
