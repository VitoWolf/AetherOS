import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Window

ApplicationWindow {
    id: window
    objectName: "aetherNotesWindow"
    width: 1120; height: 780; minimumWidth: 840; minimumHeight: 620
    visible: true; color: "transparent"; flags: Qt.Window | Qt.FramelessWindowHint
    title: "Aether Note"
    font.family: (backend.designSystem.typography || {}).family || "Inter"
    font.pixelSize: 14
    readonly property var c: backend.colors
    property bool syncing: false
    palette.text: c.text; palette.windowText: c.text; palette.buttonText: c.text
    palette.highlight: c.accent; palette.highlightedText: c.light ? "#ffffff" : "#101116"
    palette.window: c.background; palette.base: c.surface; palette.button: c.surface
    palette.mid: c.border; palette.placeholderText: c.tertiary
    function syncEditor() {
        syncing = true;
        if (titleField.text !== notes.title) titleField.text = notes.title;
        if (editor.text !== notes.body) editor.text = notes.body;
        syncing = false;
    }
    function createNote() { if (notes.createNote()) { search.text = ""; titleField.forceActiveFocus(); } }
    Component.onCompleted: syncEditor()
    Connections { target: notes; function onCurrentChanged() { window.syncEditor(); } }
    onClosing: function(event) { if (!notes.flush()) event.accepted = false; }
    Shortcut { sequence: "Ctrl+N"; enabled: !notes.readOnly; onActivated: window.createNote() }
    Shortcut { sequence: "Ctrl+S"; onActivated: notes.flush() }
    Shortcut { sequence: "Ctrl+F"; onActivated: search.forceActiveFocus() }
    Shortcut { sequence: "Ctrl+Shift+E"; enabled: notes.currentId !== ""; onActivated: exportDialog.open() }
    Rectangle {
        id: shell
        anchors.fill: parent; radius: window.visibility === Window.Maximized ? 0 : 22
        color: window.c.background; border.width: 1; border.color: window.c.border
        Rectangle {
            id: sidebar
            width: 280; height: parent.height; radius: shell.radius; color: window.c.sidebar
            Rectangle { anchors.right: parent.right; width: 22; height: parent.height; color: parent.color }
            Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: window.c.border }
            MouseArea { width: parent.width; height: 66; onPressed: window.startSystemMove() }
            WindowButtons { x: 23; y: 25; targetWindow: window }
            RowLayout {
                x: 22; y: 82; width: parent.width - 44; spacing: 12
                IconBadge { name: "document-edit"; accent: window.c.violet; width: 40; height: 40 }
                Column { Layout.fillWidth: true; spacing: 4
                    Text { text: "Note"; color: window.c.text; font.pixelSize: 26; font.weight: Font.DemiBold; font.letterSpacing: -1 }
                    Text { text: "Le tue idee, qui."; color: window.c.secondary; font.pixelSize: 12 }
                }
                AButton { text: "+"; implicitWidth: 34; implicitHeight: 34; primary: true; enabled: !notes.readOnly; Accessible.name: "Nuova nota, Control N"; onClicked: window.createNote() }
            }
            TextField {
                id: search
                x: 18; y: 145; width: parent.width - 36; height: 41
                color: window.c.text; placeholderText: "Cerca nelle note…"; placeholderTextColor: window.c.tertiary
                leftPadding: 13; font.pixelSize: 13; selectByMouse: true
                background: Rectangle { radius: 11; color: window.c.search; border.width: 1; border.color: search.activeFocus ? window.c.accent : window.c.border }
                onTextChanged: notes.query = text
                Accessible.name: "Cerca nel titolo e nel testo delle note"
            }
            RowLayout {
                x: 18; y: 199; width: parent.width - 36; spacing: 7
                AButton { text: "Tutte · " + notes.count; primary: !notes.showArchive; quiet: notes.showArchive; Layout.fillWidth: true; onClicked: notes.setShowArchive(false) }
                AButton { text: "Archivio"; primary: notes.showArchive; quiet: !notes.showArchive; Layout.fillWidth: true; onClicked: notes.setShowArchive(true) }
            }
            ListView {
                id: noteList
                x: 12; y: 251; width: parent.width - 24; height: parent.height - y - 64
                clip: true; spacing: 7; boundsBehavior: Flickable.StopAtBounds
                model: notes.items
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Button {
                    id: noteRow
                    required property var modelData
                    width: noteList.width - 4; height: 100; padding: 14; hoverEnabled: true
                    Accessible.name: (modelData.pinned ? "In evidenza: " : "") + modelData.title
                    background: Rectangle {
                        radius: 13; color: notes.currentId === noteRow.modelData.id ? window.c.selection : noteRow.hovered ? window.c.hover : "transparent"
                        border.width: noteRow.activeFocus ? 2 : 0; border.color: window.c.accent
                    }
                    contentItem: ColumnLayout { spacing: 6
                        RowLayout {
                            Text { text: noteRow.modelData.title; color: window.c.text; font.pixelSize: 14; font.weight: Font.DemiBold; textFormat: Text.PlainText; Layout.fillWidth: true; elide: Text.ElideRight }
                            Text { visible: noteRow.modelData.pinned; text: "●"; color: window.c.violet; font.pixelSize: 8; Accessible.name: "In evidenza" }
                        }
                        Text { text: noteRow.modelData.preview || "Una nuova idea prende spazio."; color: window.c.secondary; font.pixelSize: 12; textFormat: Text.PlainText; Layout.fillWidth: true; elide: Text.ElideRight }
                        Text { text: new Date(noteRow.modelData.modified).toLocaleDateString(Qt.locale("it_IT"), "d MMM yyyy"); color: window.c.tertiary; font.pixelSize: 10 }
                    }
                    onClicked: notes.openNote(modelData.id)
                }
                Text { visible: noteList.count === 0; anchors.centerIn: parent; width: parent.width - 20; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: search.text ? "Nessuna nota trovata." : notes.showArchive ? "Le note archiviate appariranno qui. Puoi ripristinarle in ogni momento." : "Un pensiero, un progetto, una lista. Inizia con una nuova nota."; color: window.c.secondary; font.pixelSize: 13; lineHeight: 1.4 }
            }
            RowLayout {
                x: 22; anchors.bottom: parent.bottom; anchors.bottomMargin: 20; width: parent.width - 44
                Icon { name: "security-high"; tint: window.c.secondary; Layout.preferredWidth: 15; Layout.preferredHeight: 15 }
                Text { text: "Locale. Nessun account."; color: window.c.secondary; font.pixelSize: 11; Layout.fillWidth: true }
                AButton { text: ""; iconName: "document-open"; quiet: true; implicitHeight: 31; implicitWidth: 32; enabled: !notes.readOnly; Accessible.name: "Importa un file Markdown o testo UTF-8"; ToolTip.visible: hovered; ToolTip.text: "Importa testo o Markdown"; onClicked: importDialog.open() }
            }
        }
        Item {
            x: sidebar.width; width: parent.width - x; height: parent.height
            MouseArea { width: parent.width; height: 65; onPressed: window.startSystemMove(); onDoubleClicked: window.visibility === Window.Maximized ? window.showNormal() : window.showMaximized() }
            RowLayout {
                x: 27; y: 19; width: parent.width - 54; height: 35; spacing: 9
                Text { text: notes.showArchive ? "ARCHIVIO" : "IL TUO SPAZIO DI SCRITTURA"; color: window.c.tertiary; font.pixelSize: 10; font.letterSpacing: 1.5; Layout.fillWidth: true; elide: Text.ElideRight }
                AButton { text: notes.pinned ? "In evidenza" : "Evidenzia"; visible: notes.currentId !== ""; quiet: !notes.pinned; enabled: !notes.readOnly; onClicked: notes.togglePinned() }
                AButton { text: "Esporta"; iconName: "document-save"; visible: notes.currentId !== ""; onClicked: exportDialog.open() }
                AButton { text: notes.archived ? "Ripristina" : "Archivia"; quiet: true; visible: notes.currentId !== ""; enabled: !notes.readOnly; onClicked: notes.toggleArchived() }
            }
            Rectangle { x: 27; y: 66; width: parent.width - 54; height: 1; color: window.c.border; opacity: .65 }
            ColumnLayout {
                x: 40; y: 95; width: parent.width - 80; height: parent.height - 155
                visible: notes.currentId !== ""; spacing: 17
                TextField {
                    id: titleField
                    Layout.fillWidth: true; implicitHeight: 52; padding: 0; maximumLength: 240
                    placeholderText: "Senza titolo"; placeholderTextColor: window.c.tertiary; color: window.c.text
                    font.pixelSize: 29; font.weight: Font.DemiBold; selectByMouse: true; readOnly: notes.readOnly
                    background: Item {}
                    onTextEdited: if (!window.syncing) notes.title = text
                    Accessible.name: "Titolo della nota"
                    Keys.onReturnPressed: editor.forceActiveFocus()
                }
                ScrollView {
                    Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                    TextArea {
                        id: editor
                        objectName: "notesEditor"
                        placeholderText: "Lascia spazio alle tue idee…\n\nPuoi scrivere testo o Markdown. Tutto resta su questo computer."
                        placeholderTextColor: window.c.tertiary; color: window.c.text
                        font.pixelSize: 16; wrapMode: TextEdit.Wrap; selectByMouse: true
                        textFormat: TextEdit.PlainText; readOnly: notes.readOnly; padding: 0
                        background: Item {}
                        onTextChanged: {
                            if (!window.syncing) {
                                notes.body = text;
                                if (notes.body !== text) window.syncEditor();
                            }
                        }
                        Accessible.name: "Testo della nota, salvataggio automatico locale"
                    }
                }
            }
            Column {
                visible: notes.currentId === ""; anchors.centerIn: parent; width: Math.min(365, parent.width - 70); spacing: 17
                IconBadge { anchors.horizontalCenter: parent.horizontalCenter; name: "document-edit"; accent: window.c.violet; width: 58; height: 58 }
                Text { width: parent.width; text: "Fai spazio a un'idea."; color: window.c.text; font.pixelSize: 28; font.weight: Font.DemiBold; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap }
                Text { width: parent.width; text: "Scrivi, ritrova, riprendi. Note private nel tuo spazio locale, con esportazione in Markdown."; color: window.c.secondary; font.pixelSize: 14; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; lineHeight: 1.4 }
                AButton { anchors.horizontalCenter: parent.horizontalCenter; text: "Crea una nota"; primary: true; enabled: !notes.readOnly; onClicked: window.createNote() }
            }
            RowLayout {
                x: 29; anchors.bottom: parent.bottom; anchors.bottomMargin: 20; width: parent.width - 58; spacing: 16
                Text { text: notes.status; color: notes.error ? window.c.red : window.c.secondary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; Accessible.role: Accessible.StaticText }
                Text { text: notes.wordCount + (notes.wordCount === 1 ? " parola" : " parole"); color: window.c.tertiary; font.pixelSize: 11; visible: notes.currentId !== "" }
            }
        }
    }
    WindowResize { targetWindow: window }
    FileDialog {
        id: exportDialog
        title: "Esporta una copia Markdown · scegli un nuovo nome"
        fileMode: FileDialog.SaveFile; nameFilters: ["Markdown (*.md)"]
        currentFolder: backend.systemInfo.homeUrl; defaultSuffix: "md"
        onAccepted: notes.exportMarkdown(selectedFile)
    }
    FileDialog {
        id: importDialog
        title: "Importa testo UTF-8, massimo 1 MiB"
        fileMode: FileDialog.OpenFile; nameFilters: ["Testo e Markdown (*.md *.markdown *.txt)"]
        currentFolder: backend.systemInfo.homeUrl
        onAccepted: notes.importMarkdown(selectedFile)
    }
}
