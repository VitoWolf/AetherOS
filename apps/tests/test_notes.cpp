// SPDX-License-Identifier: GPL-3.0-or-later
#include "Notes.h"
#include <QCoreApplication>
#include <QDir>
#include <QEventLoop>
#include <QFile>
#include <QFileInfo>
#include <QJsonDocument>
#include <QJsonObject>
#include <QTemporaryDir>
#include <QTimer>
#include <iostream>
#include <sys/stat.h>

static int failures = 0;
#define CHECK(expression) do { if (!(expression)) { std::cerr << __LINE__ << ": " #expression "\n"; ++failures; } } while (false)
static QByteArray read(const QString &path) { QFile f(path); if (!f.open(QIODevice::ReadOnly)) return {}; return f.readAll(); }
static void write(const QString &path, const QByteArray &data) { QFile f(path); CHECK(f.open(QIODevice::WriteOnly)); CHECK(f.write(data) == data.size()); }

int main(int argc, char **argv) {
    QCoreApplication app(argc, argv);
    QTemporaryDir directory; CHECK(directory.isValid());
    const auto root = directory.path() + "/private-notes";
    QString first, second;
    {
        Notes notes(nullptr, root);
        CHECK(!notes.readOnly()); CHECK(notes.items().isEmpty()); CHECK(notes.createNote());
        first = notes.currentId(); notes.setTitle("Idee per Aurora"); notes.setBody("Una nota italiana.\nPrivacy e caffè ☕");
        CHECK(notes.wordCount() == 7); CHECK(notes.dirty()); CHECK(notes.flush()); CHECK(!notes.dirty());
        const auto permissions = QFileInfo(root + "/notebook.json").permissions();
        CHECK(!(permissions & (QFile::ReadGroup | QFile::WriteGroup | QFile::ReadOther | QFile::WriteOther)));
        Notes locked(nullptr, root); CHECK(locked.readOnly()); CHECK(!locked.createNote());
        CHECK(notes.createNote()); second = notes.currentId(); notes.setTitle("Seconda nota"); notes.setBody("Un progetto di musica");
        CHECK(notes.togglePinned()); CHECK(notes.items().first().toMap().value("id") == second);
        notes.setQuery("CAFFÈ"); CHECK(notes.items().size() == 1); notes.setQuery("musica"); CHECK(notes.items().size() == 1);
        notes.setQuery("introvabile"); CHECK(notes.items().isEmpty()); notes.setQuery("");
        CHECK(notes.toggleArchived()); CHECK(notes.count() == 1); CHECK(notes.items().size() == 1); CHECK(notes.currentId() == first);
        CHECK(notes.setShowArchive(true)); CHECK(notes.items().size() == 1); CHECK(notes.currentId() == second);
        CHECK(notes.toggleArchived()); CHECK(notes.setShowArchive(false)); CHECK(notes.count() == 2);
        CHECK(!notes.openNote("../../other")); CHECK(notes.openNote(first));
        const auto exportPath = directory.path() + "/idea.md";
        CHECK(notes.exportMarkdown(QUrl::fromLocalFile(exportPath))); CHECK(read(exportPath).contains("caffè"));
        CHECK(!notes.exportMarkdown(QUrl::fromLocalFile(exportPath))); CHECK(!notes.exportMarkdown(QUrl("https://example.invalid/upload")));
        const auto source = directory.path() + "/Importata.md"; write(source, "# Appunti\nTesto importato.\n");
        CHECK(notes.importMarkdown(QUrl::fromLocalFile(source))); CHECK(notes.title() == "Importata"); CHECK(notes.body().startsWith("# Appunti"));
        const auto before = notes.count(); write(source, QByteArray("bad\xff",4)); CHECK(!notes.importMarkdown(QUrl::fromLocalFile(source))); CHECK(notes.count() == before);
        const auto pipe = directory.path() + "/stream.md"; CHECK(::mkfifo(QFile::encodeName(pipe).constData(), 0600) == 0);
        CHECK(!notes.importMarkdown(QUrl::fromLocalFile(pipe))); CHECK(notes.count() == before);
        const auto importLink = directory.path() + "/import-link.md"; CHECK(QFile::link(source, importLink));
        CHECK(!notes.importMarkdown(QUrl::fromLocalFile(importLink)));
        notes.setBody("Salvataggio automatico");
        QEventLoop loop; QTimer::singleShot(900, &loop, &QEventLoop::quit); loop.exec();
        CHECK(!notes.dirty()); CHECK(read(root + "/notebook.json").contains("Salvataggio automatico"));
        const auto oldBody = notes.body(); notes.setBody(QString(1024 * 1024 + 1, 'x')); CHECK(notes.body() == oldBody); CHECK(!notes.error().isEmpty());
        notes.setBody(QString("A") + QChar(0) + "B"); CHECK(notes.body() == oldBody);
    }
    {
        Notes notes(nullptr, root); CHECK(!notes.readOnly()); CHECK(notes.count() == 3); CHECK(notes.openNote(first));
        CHECK(notes.body().contains("caffè"));
        notes.setBody("Un testo da non perdere.");
        const auto original = read(root + "/notebook.json");
        write(root + "/notebook.json", original + "\n");
        CHECK(!notes.flush()); CHECK(notes.dirty()); CHECK(notes.body() == "Un testo da non perdere.");
        CHECK(!notes.openNote(second)); CHECK(notes.currentId() == first); CHECK(read(root + "/notebook.json") == original + "\n");
        CHECK(notes.exportMarkdown(QUrl::fromLocalFile(directory.path() + "/unsaved.md")));
        CHECK(read(directory.path() + "/unsaved.md").contains("Un testo da non perdere."));
    }
    const auto corrupt = directory.path() + "/corrupt"; QDir().mkpath(corrupt); write(corrupt + "/notebook.json", "{broken");
    { Notes notes(nullptr, corrupt); CHECK(notes.readOnly()); CHECK(!notes.createNote()); }
    CHECK(read(corrupt + "/notebook.json") == "{broken");
    const auto linked = directory.path() + "/linked"; QDir().mkpath(linked);
    const auto target = directory.path() + "/untouched"; write(target, "private");
    CHECK(QFile::link(target, linked + "/notebook.json"));
    { Notes notes(nullptr, linked); CHECK(notes.readOnly()); CHECK(!notes.createNote()); }
    CHECK(read(target) == "private");
    CHECK(QFile::link(root, directory.path() + "/root-link"));
    { Notes notes(nullptr, directory.path() + "/root-link"); CHECK(notes.readOnly()); }
    // A symlink installed after opening is rejected before the atomic commit.
    const auto late = directory.path() + "/late";
    { Notes notes(nullptr, late); CHECK(notes.createNote()); notes.setBody("still private"); CHECK(QFile::link(target, late + "/notebook.json")); CHECK(!notes.flush()); }
    CHECK(read(target) == "private");
    std::cout << "Native Notes persistence: " << (failures ? "FAIL" : "PASS") << "\n";
    return failures ? 1 : 0;
}
