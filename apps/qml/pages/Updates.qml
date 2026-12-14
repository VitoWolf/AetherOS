import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../Format.js" as F

Column {
    id: page
    property var c: backend.colors
    property var updates: backend.updates
    property var maintenance: backend.maintenance
    property var restart: maintenance.restart || ({})
    property var release: maintenance.release || ({})
    property var preflight: maintenance.preflight || ({})
    spacing: 20
    PageHeading { width: parent.width; eyebrow: "SEMPRE CON TE"; title: "Aether, un passo avanti."; subtitle: "Versioni installate, aggiornamenti e riavvio. Tutto visibile." }
    GlassCard {
        width: parent.width; implicitHeight: status.implicitHeight + 48
        ColumnLayout {
            id: status
            x: 24; y: 24; width: parent.width - 48; spacing: 18
            RowLayout {
                spacing: 18
                Rectangle { width: 60; height: 60; radius: 20; color: page.c.accentBg; Icon { anchors.centerIn: parent; name: "system-software-update"; tint: page.c.accent; width: 31; height: 31 } }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 7
                    Text { text: !page.updates.available ? "Verifica non disponibile" : page.updates.count > 0 ? page.updates.count + " aggiornamenti disponibili" : "Nessun aggiornamento nell'indice locale"; color: page.c.text; font.pixelSize: 23; font.letterSpacing: -0.5; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: (page.maintenance.updates || {}).last_refresh_utc ? "Ultimo controllo online · " + F.date(page.maintenance.updates.last_refresh_utc) : "Controlla online per aggiornare l'indice dei pacchetti."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
            }
            RowLayout {
                spacing: 10
                AButton { text: "Controlla online"; iconName: "view-refresh"; enabled: !backend.busy && !!backend.actions.system; onClicked: backend.systemAction("refresh") }
                AButton { text: "Installa aggiornamenti"; primary: true; enabled: !backend.busy && !!page.updates.available && page.updates.count > 0 && !backend.systemInfo.live && page.preflight.allowed !== false; onClicked: upgradeConfirm.open() }
                Item { Layout.fillWidth: true }
            }
            Text { visible: !!backend.systemInfo.live; text: "Gli aggiornamenti permanenti si installano dopo l'installazione di Aether su disco."; color: page.c.amber; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { visible: !!page.updates.error; text: page.updates.error || ""; color: page.c.amber; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
            Repeater { model: (page.preflight.blockers || []).concat(page.preflight.warnings || []); delegate: Text { required property string modelData; text: modelData; color: page.c.amber; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText } }
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: restartContent.implicitHeight + 44
        ColumnLayout {
            id: restartContent
            x: 22; y: 22; width: parent.width - 44; spacing: 14
            RowLayout {
                Icon { name: "system-reboot"; tint: page.restart.required ? page.c.amber : page.c.accent }
                Text { text: F.restart(page.restart.level); color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                AButton { text: "Riavvia…"; enabled: !backend.busy; onClicked: rebootConfirm.open() }
            }
            Text { text: page.restart.required ? "Salva i tuoi file e riavvia quando sei pronto. L'aggiornamento non riavvia il computer da solo." : page.restart.required === null || !page.restart.level ? "Nessun segnale affidabile conferma un riavvio obbligatorio. Alcune applicazioni possono richiedere di essere riaperte." : "Puoi continuare a lavorare. Il riavvio rimane una tua scelta."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            Repeater { model: page.restart.reasons || []; delegate: Text { required property string modelData; text: modelData; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText } }
            InfoRow { Layout.fillWidth: true; label: "Kernel in esecuzione"; value: page.restart.running_kernel || backend.systemInfo.kernel }
        }
    }
    GlassCard {
        width: parent.width; visible: (page.updates.packages || []).length > 0
        implicitHeight: packages.implicitHeight + 44
        ColumnLayout {
            id: packages
            x: 22; y: 22; width: parent.width - 44; spacing: 14
            Text { text: "Cosa cambia"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Repeater {
                model: (page.updates.packages || []).slice(0, 20)
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Text { text: modelData.name; color: page.c.text; font.pixelSize: 12; Layout.fillWidth: true; textFormat: Text.PlainText; elide: Text.ElideRight }
                    Text { text: (modelData.installed || "Nuovo") + " → " + modelData.candidate; color: page.c.secondary; font.pixelSize: 10; Layout.maximumWidth: page.width * 0.53; textFormat: Text.PlainText; elide: Text.ElideMiddle }
                }
            }
            Text { visible: (page.updates.count || 0) > 20; text: "E altri " + (page.updates.count - 20) + " pacchetti."; color: page.c.tertiary; font.pixelSize: 11 }
        }
    }
    GlassCard {
        width: parent.width; implicitHeight: details.implicitHeight + 44
        ColumnLayout {
            id: details
            x: 22; y: 22; width: parent.width - 44; spacing: 15
            Text { text: "La versione che stai usando"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            InfoRow { label: "Sistema"; value: (page.release.os || {}).name || backend.systemInfo.base; Layout.fillWidth: true }
            InfoRow { label: "Aether Control in esecuzione"; value: backend.systemInfo.controlVersion; Layout.fillWidth: true }
            Repeater { model: page.release.components || []; delegate: InfoRow { required property var modelData; Layout.fillWidth: true; label: modelData.name; value: modelData.version || "Non installato" } }
            Divider { Layout.fillWidth: true }
            Text { text: "Aether Update gestisce il repository Aether firmato e la migrazione dei componenti. Gli aggiornamenti elencati sopra provengono dai repository APT configurati."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            RowLayout {
                AButton { text: "Aether Update"; iconName: "system-software-update"; enabled: !!backend.actions["aether-update"]; onClicked: backend.openAction("aether-update") }
                AButton { text: "Ripristino e attività"; iconName: "document-revert"; onClicked: backend.page = "recovery" }
                Item { Layout.fillWidth: true }
            }
        }
    }
    HistoryCard { width: parent.width; history: page.maintenance.history || ({}) }
    ConfirmDialog { id: upgradeConfirm; heading: "Installare gli aggiornamenti?"; description: "Verranno verificati e aggiornati i pacchetti del sistema. Quando Btrfs è disponibile viene prima creato uno snapshot del volume di sistema. Mantieni il computer alimentato e attendi la conclusione. Non avverrà alcun riavvio automatico."; confirmText: "Installa"; onConfirmed: backend.systemAction("upgrade") }
    ConfirmDialog { id: rebootConfirm; heading: "Riavviare il computer?"; description: "Salva prima i documenti aperti. Il riavvio chiude la sessione e riavvia Aether OS."; confirmText: "Riavvia"; onConfirmed: backend.sessionAction("reboot") }
}
