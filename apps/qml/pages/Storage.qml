import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var storage: backend.storage
    property var snapshotInfo: (storage.details || {}).snapshots || ({})
    property url sourceFolder: backend.systemInfo.homeUrl
    property url destinationFolder: ""
    spacing: 22
    PageHeading { width: parent.width; title: "Al posto giusto."; subtitle: "Dischi, cartelle condivise e copie dei tuoi file."; Layout.fillWidth: true }

    Repeater {
        model: page.storage.volumes || []
        delegate: GlassCard { width: page.width;
            id: volume
            required property var modelData
            Layout.fillWidth: true
            implicitHeight: 132
            RowLayout {
                anchors.fill: parent; anchors.margins: 22; spacing: 20
                Rectangle { width: 52; height: 52; radius: 16; color: page.c.accentBg; Icon { anchors.centerIn: parent; name: "drive-harddisk"; width: 30; height: 30 } }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 10
                    RowLayout {
                        Text { text: volume.modelData.path === "/" ? "Disco di sistema" : volume.modelData.name || volume.modelData.path; color: page.c.text; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true; textFormat: Text.PlainText; elide: Text.ElideRight }
                        Text { text: volume.modelData.filesystem.toUpperCase(); color: page.c.tertiary; font.pixelSize: 11 }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        height: 7
                        radius: 4
                        color: page.c.border
                        Rectangle { width: parent.width * Math.min(1, volume.modelData.usedPercent / 100); height: parent.height; radius: 4; color: volume.modelData.usedPercent > 90 ? page.c.amber : page.c.accent }
                    }
                    RowLayout {
                        Text { text: F.number(volume.modelData.freeGiB, 1, "GB") + " liberi su " + F.number(volume.modelData.totalGiB, 1, "GB"); color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true }
                        Text { text: volume.modelData.path + (volume.modelData.readOnly ? " · Sola lettura" : ""); color: page.c.tertiary; font.pixelSize: 11; textFormat: Text.PlainText }
                    }
                }
            }
        }
    }

    RowLayout { width: parent.width;
        Layout.fillWidth: true
        spacing: 12
        AButton { text: "Apri i file"; iconName: "system-file-manager"; Layout.fillWidth: true; enabled: backend.actions.files; onClicked: backend.openAction("files") }
        AButton { text: "NAS e condivisioni"; iconName: "network-server"; Layout.fillWidth: true; enabled: backend.actions.nas; onClicked: backend.openAction("nas") }
        AButton { text: "Gestisci dischi"; iconName: "partitionmanager"; Layout.fillWidth: true; enabled: backend.actions.partitions; onClicked: backend.openAction("partitions") }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: backup.implicitHeight + 44
        ColumnLayout {
            id: backup
            x: 22; y: 22; width: parent.width - 44
            spacing: 17
            Text { text: "Una copia, per stare tranquillo."; color: page.c.text; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { text: "Copia una cartella in una nuova destinazione datata, anche su un disco esterno. Le copie precedenti restano disponibili."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.25 }
            RowLayout {
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text { text: "ORIGINE"; color: page.c.tertiary; font.pixelSize: 10; font.letterSpacing: 1.3 }
                    Text { text: String(page.sourceFolder).replace("file://", ""); color: page.c.text; font.pixelSize: 13; Layout.fillWidth: true; elide: Text.ElideMiddle; textFormat: Text.PlainText }
                }
                AButton { text: "Scegli cartella"; onClicked: sourcePicker.open(); enabled: !backend.busy }
            }
            Divider { Layout.fillWidth: true }
            RowLayout {
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Text { text: "DESTINAZIONE"; color: page.c.tertiary; font.pixelSize: 10; font.letterSpacing: 1.3 }
                    Text { text: String(page.destinationFolder) !== "" ? String(page.destinationFolder).replace("file://", "") : "Scegli una cartella su un altro disco o percorso"; color: String(page.destinationFolder) !== "" ? page.c.text : page.c.tertiary; font.pixelSize: 13; Layout.fillWidth: true; elide: Text.ElideMiddle; textFormat: Text.PlainText }
                }
                AButton { text: "Scegli destinazione"; onClicked: destinationPicker.open(); enabled: !backend.busy }
            }
            RowLayout {
                Text { text: "Copia dei file personali. Non crea un'immagine avviabile e non attraversa altri filesystem montati all'interno dell'origine."; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                AButton { text: "Crea backup"; primary: true; enabled: !backend.busy && backend.actions.backup && String(page.destinationFolder) !== ""; onClicked: backend.startBackup(page.sourceFolder, page.destinationFolder) }
            }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: snapshots.implicitHeight + 44
        ColumnLayout {
            id: snapshots
            x: 22; y: 22; width: parent.width - 44
            spacing: 15
            RowLayout {
                Text { text: "Snapshot del sistema"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Text { text: page.snapshotInfo.supported ? "Btrfs disponibile" : "Non disponibile"; color: page.snapshotInfo.supported ? page.c.green : page.c.tertiary; font.pixelSize: 12 }
            }
            Text { text: page.snapshotInfo.supported ? "Salva una vista in sola lettura del volume di sistema prima di una modifica. I volumi separati, la partizione EFI e i file personali richiedono un backup dedicato." : page.snapshotInfo.reason || "Gli snapshot richiedono un sistema installato su Btrfs. Non sono disponibili nella sessione Live."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText; lineHeight: 1.25 }
            Text { text: "Il ripristino automatico avviabile non è ancora abilitato in questa versione."; color: page.c.amber; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            RowLayout {
                Text { text: "Snapshot presenti: " + (page.snapshotInfo.count || 0); color: page.c.tertiary; font.pixelSize: 12; Layout.fillWidth: true }
                AButton { text: "Crea snapshot"; enabled: !!page.snapshotInfo.supported && !backend.busy; onClicked: backend.systemAction("snapshot") }
            }
        }
    }

    GlassCard {
        width: parent.width; implicitHeight: cacheCleanup.implicitHeight + 44
        ColumnLayout {
            id: cacheCleanup
            x: 22; y: 22; width: parent.width - 44; spacing: 15
            Text { text: "Spazio per le cose importanti"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { text: "Elimina i pacchetti già scaricati dalla cache di APT. Le applicazioni installate e i documenti restano al loro posto; eventuali installazioni future riscaricheranno i pacchetti necessari."; color: page.c.secondary; font.pixelSize: 13; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            RowLayout {
                AButton { text: "Pulisci cache pacchetti…"; iconName: "edit-delete"; enabled: !!backend.actions.system && !backend.busy && !backend.systemInfo.live; onClicked: cleanConfirm.open() }
                AButton { text: "Gestisci snapshot"; onClicked: backend.page = "recovery" }
                Item { Layout.fillWidth: true }
            }
        }
    }
    ConfirmDialog { id: cleanConfirm; heading: "Liberare la cache dei pacchetti?"; description: "Verranno rimossi solo i file di installazione scaricati da APT. Le applicazioni installate e i tuoi file rimangono disponibili."; confirmText: "Pulisci cache"; onConfirmed: backend.systemAction("clean-cache") }
    FolderDialog { id: sourcePicker; title: "Cartella da salvare"; currentFolder: backend.systemInfo.homeUrl; onAccepted: page.sourceFolder = selectedFolder }
    FolderDialog { id: destinationPicker; title: "Destinazione del backup"; currentFolder: backend.systemInfo.homeUrl; onAccepted: page.destinationFolder = selectedFolder }
}
