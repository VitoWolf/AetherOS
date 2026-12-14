import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."

Column {
    id: page
    property var c: backend.colors
    property var updates: backend.updates
    spacing: 22
    PageHeading { width: parent.width; title: "Il sistema, aggiornato."; subtitle: "Pacchetti Debian dai repository configurati. Decidi tu quando installarli."; Layout.fillWidth: true }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: status.implicitHeight + 52
        ColumnLayout {
            id: status
            x: 26; y: 26; width: parent.width - 52
            spacing: 20
            RowLayout {
                spacing: 20
                Rectangle { width: 62; height: 62; radius: 19; color: page.c.greenBg; Icon { anchors.centerIn: parent; name: "system-software-update"; width: 34; height: 34 } }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text { text: !page.updates.available ? "Controllo non disponibile" : page.updates.count > 0 ? page.updates.count + " aggiornamenti disponibili" : "Nessun aggiornamento nell'indice locale"; color: page.c.text; font.pixelSize: 24; font.weight: Font.DemiBold; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                    Text { text: "Aggiorna l'indice per verificare le versioni più recenti online."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap }
                }
            }
            RowLayout {
                AButton { text: "Controlla online"; iconName: "view-refresh"; enabled: !backend.busy && backend.actions.system; onClicked: backend.systemAction("refresh") }
                AButton { text: "Installa aggiornamenti"; primary: true; enabled: !backend.busy && !!page.updates.available && page.updates.count > 0 && !backend.systemInfo.live; onClicked: backend.systemAction("upgrade") }
                Item { Layout.fillWidth: true }
            }
            Text { visible: !!backend.systemInfo.live; text: "La sessione Live serve a provare e installare il sistema. Gli aggiornamenti permanenti si installano dopo l'installazione su disco."; color: page.c.amber; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            Text { visible: !!page.updates.error; text: page.updates.error || ""; color: page.c.amber; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap; textFormat: Text.PlainText }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        visible: !!page.updates.packages && page.updates.packages.length > 0
        implicitHeight: packages.implicitHeight + 44
        ColumnLayout {
            id: packages
            x: 22; y: 22; width: parent.width - 44
            spacing: 13
            Text { text: "Pacchetti in attesa"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Repeater {
                model: (page.updates.packages || []).slice(0, 20)
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Text { text: modelData.name; color: page.c.text; font.pixelSize: 12; Layout.fillWidth: true; textFormat: Text.PlainText; elide: Text.ElideRight }
                    Text { text: modelData.candidate; color: page.c.secondary; font.pixelSize: 11; Layout.maximumWidth: 260; textFormat: Text.PlainText; elide: Text.ElideMiddle }
                }
            }
            Text { visible: (page.updates.count || 0) > 20; text: "E altri " + (page.updates.count - 20) + " pacchetti."; color: page.c.tertiary; font.pixelSize: 11 }
        }
    }

    GlassCard { width: parent.width;
        Layout.fillWidth: true
        implicitHeight: details.implicitHeight + 44
        ColumnLayout {
            id: details
            x: 22; y: 22; width: parent.width - 44
            spacing: 17
            Text { text: "Aggiornamenti con cura"; color: page.c.text; font.pixelSize: 17; font.weight: Font.DemiBold }
            Text { text: "L'aggiornamento mantiene le configurazioni locali e non riavvia automaticamente il computer. Se il volume installato supporta gli snapshot Btrfs, viene creata una copia prima dell'operazione."; color: page.c.secondary; font.pixelSize: 12; Layout.fillWidth: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
            Divider { Layout.fillWidth: true }
            InfoRow { label: "Versione Aether"; value: backend.systemInfo.version; Layout.fillWidth: true }
            InfoRow { label: "Kernel in esecuzione"; value: backend.systemInfo.kernel; Layout.fillWidth: true }
            Text { text: "Aether Update gestisce i canali di rilascio quando viene configurato un repository firmato. Gli aggiornamenti Debian rimangono separati dalle immagini ISO."; color: page.c.tertiary; font.pixelSize: 11; Layout.fillWidth: true; wrapMode: Text.WordWrap }
            AButton { text: "Apri Aether Update"; iconName: "system-software-update"; enabled: !!backend.actions["aether-update"]; onClicked: backend.openAction("aether-update") }
            AButton { text: "Gestisci applicazioni con Discover"; iconName: "system-software-install"; enabled: backend.actions.store; onClicked: backend.openAction("store") }
        }
    }
}
